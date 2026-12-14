# Thông tin tối thiểu về người kích hoạt, nguồn mã, quyền và kết quả

Nhật ký pipeline chỉ có giá trị kiểm toán khi người đọc có thể trả lời bốn câu hỏi cơ bản: **ai hoặc workload nào đã kích hoạt**, **yêu cầu đến từ nguồn mã và phiên bản nào**, **principal đó được cấp những quyền gì tại thời điểm thực thi**, và **pipeline thực sự đã làm gì, kết thúc ra sao**. Một dòng log chỉ ghi `build succeeded` hoặc tên người commit không đủ để chứng minh nguồn gốc, quyền hạn hay kết quả của một lần chạy.

Trong `DEVSECOPS_PIPELINE_SECURITY`, mỗi lần chạy cần có một bản ghi sự kiện tối thiểu nhưng có thể liên kết xuyên suốt SCM, identity provider, CI runner, artifact registry, security gate và deployment controller. Bản ghi phải phân biệt người khởi tạo với tài khoản thực thi, commit metadata với danh tính đã xác thực, quyền được yêu cầu với quyền thực tế, và trạng thái job với quyết định bảo mật. Ghi đủ dữ liệu để điều tra nhưng không ghi token, secret hoặc dữ liệu cá nhân không cần thiết.

## 1. Bốn nhóm thông tin bắt buộc

Một record kiểm toán pipeline nên có bốn nhóm dữ liệu cốt lõi:

| Nhóm | Câu hỏi cần trả lời | Trường thông tin chính |
|---|---|---|
| Người kích hoạt | Ai hoặc hệ thống nào khởi tạo sự kiện? | Actor ID, actor type, provider, event ID, initiator và approver nếu có |
| Nguồn mã | Mã và workflow nào được dùng? | Repository ID, commit SHA, ref, pull request/merge request, workflow revision |
| Quyền | Hành động được phép bởi cơ chế nào và quyền hiệu lực là gì? | Workload identity, token/session reference, permission scope, authorization decision, policy version |
| Kết quả | Job đã chạy và tạo ra điều gì? | Run/job/attempt ID, runner ID, start/end, status, exit code, artifact digest, gate decision |

Các nhóm này cần gắn với cùng một `run_id` hoặc `correlation_id`. Nếu mỗi hệ thống dùng ID riêng, record cần lưu mapping giữa các ID để có thể truy vấn từ một sự kiện SCM đến job, artifact và deployment tương ứng.

## 2. Phân biệt người kích hoạt, người phê duyệt và principal thực thi

Một pipeline có thể được khởi tạo bởi người dùng nhưng chạy dưới workload identity. Ví dụ, kỹ sư release bấm nút deploy; CI platform xác thực người đó; sau đó job assume một role tạm thời để gọi deployment API. Ba danh tính này có ý nghĩa khác nhau và không nên gộp thành một trường `user`.

Nên ghi riêng:

- **Initiator:** người hoặc hệ thống tạo yêu cầu ban đầu.
- **Approver:** người hoặc policy authority phê duyệt hành động nếu quy trình yêu cầu.
- **Authenticated caller:** principal mà SCM/CI/API xác minh ở ranh giới nhận sự kiện.
- **Effective principal:** identity thực sự được dùng để truy cập tài nguyên hoặc gọi API.
- **Runner identity:** máy/agent thực thi job, gồm runner ID và trust pool.
- **Delegator/delegate:** quan hệ ủy quyền nếu pipeline A kích hoạt pipeline B hoặc assume role.

Không lấy tên trong commit author, email commit hoặc trường `actor` do payload tự gửi làm bằng chứng duy nhất về initiator. Những trường đó có thể do người commit tự khai báo. Danh tính kiểm toán phải đến từ identity provider hoặc audit event của nền tảng đã xác thực.

## 3. Chuẩn hóa loại actor

Actor nên có loại rõ ràng để hệ thống truy vấn không nhầm người dùng với automation:

| `actor_type` | Ví dụ | Thông tin định danh nên lưu |
|---|---|---|
| `human` | Developer, release operator, approver | User ID ổn định, identity provider, tenant/org |
| `service_account` | Bot quản lý release hoặc repository | Service principal ID, owner team, purpose |
| `workload` | CI job dùng OIDC hoặc managed identity | Issuer, subject, audience, workflow/repository claims |
| `webhook_provider` | SCM gửi push/pull request event | Provider ID, installation/app ID, delivery ID |
| `scheduler` | Cron hoặc pipeline schedule | Schedule ID, owning project, configured job |
| `deployment_controller` | GitOps hoặc release controller | Controller identity, cluster/account và policy scope |
| `system` | Platform event hoặc automated retry | Service/component ID và event source |

Không dùng display name làm khóa chính. Display name có thể đổi hoặc trùng; giữ ID ổn định và thông tin provider để tra cứu. Nếu hệ thống không cung cấp ID ổn định, ghi rõ giới hạn và dùng reference có phạm vi, ví dụ tenant + subject.

## 4. Thông tin về sự kiện kích hoạt

Mỗi lần chạy nên ghi rõ điều gì đã làm pipeline bắt đầu:

- `trigger_type`: push, pull request, merge, tag, release, schedule, manual dispatch, webhook hoặc upstream pipeline.
- `event_id`/`delivery_id`: định danh duy nhất của sự kiện nguồn nếu provider cung cấp.
- `event_action`: opened, synchronize, merged, published hoặc hành động tương ứng.
- `event_time`: thời điểm provider tạo sự kiện.
- `received_time`: thời điểm CI receiver nhận sự kiện.
- `accepted_time`: thời điểm policy cho phép enqueue hoặc bắt đầu xử lý.
- `trigger_source`: SCM provider, scheduler, upstream pipeline hoặc hệ thống tích hợp.
- `requested_target`: pipeline/project/environment được yêu cầu, trước khi authorization quyết định.
- `idempotency_key`: khóa chống tạo hành động trùng nếu hệ thống hỗ trợ.

Giữ riêng thời điểm sự kiện và thời điểm hệ thống nhận/ingest. Webhook có thể đến trễ, được retry hoặc đến sai thứ tự; chỉ có một timestamp sẽ làm khó dựng timeline.

## 5. Nhận diện nguồn mã bằng ID ổn định

Tên repository có thể đổi, được chuyển organization hoặc trùng ở nhiều host. Record nên lưu ID của provider cùng tên dễ đọc:

- SCM provider/host, organization hoặc namespace.
- Repository/project numeric ID hoặc immutable ID do provider cấp.
- Repository canonical URL đã chuẩn hóa, không chứa credential.
- Repository name tại thời điểm chạy để người đọc dễ hiểu.
- Source ref: branch, tag hoặc pull request ref.
- Commit SHA đầy đủ, không rút gọn nếu dùng làm định danh bằng chứng.
- Merge commit hoặc synthetic merge revision nếu CI build từ kết quả merge.
- Pull request/merge request ID và source/target branch khi phù hợp.

Không dùng URL clone có embedded token hoặc credential trong log. Repository URL phải được loại bỏ userinfo/query nhạy cảm trước khi lưu.

## 6. Ghi commit và ref đúng với nội dung thực sự được build

Một workflow có thể build commit của branch, merge commit tổng hợp, tag hoặc source snapshot. Ghi `branch=main` mà không có commit SHA không đủ để tái tạo build.

Nên lưu:

- `source_commit`: commit SHA mà checkout thực tế sử dụng.
- `source_ref`: ref kích hoạt hoặc ref được resolve.
- `target_ref`: branch/tag đích của pull request nếu có.
- `merge_commit`: commit merge/synthetic merge được build nếu khác source commit.
- `checkout_depth` hoặc trạng thái shallow clone nếu ảnh hưởng provenance.
- Submodule commit và LFS object reference khi chúng là đầu vào build.
- Source snapshot digest nếu build system tạo source archive riêng.

Không mặc định commit trong webhook chính là commit được build. CI có thể checkout merge ref hoặc resolve ref ở thời điểm khác. Ghi cả event reference và actual checkout revision.

## 7. Ghi nguồn và revision của workflow

Nguồn mã ứng dụng và định nghĩa workflow là hai đầu vào khác nhau. Một pull request có thể build source mới bằng workflow được lấy từ branch tin cậy, hoặc chạy workflow candidate trong chính pull request. Record cần cho biết workflow nào đã điều khiển job.

Các trường nên có:

- Workflow file/path hoặc pipeline definition ID.
- Workflow repository/project nếu workflow nằm ở nơi khác.
- Workflow commit/revision đã được thực thi.
- Reusable workflow, template hoặc composite action được tham chiếu.
- Action/plugin/tool version và commit SHA/digest khi có.
- Pipeline configuration/profile và policy version.
- Workflow trust mode: protected revision, pull request candidate hoặc centrally managed.

Không chỉ ghi tên workflow như `release.yml`; cùng tên file có thể có nội dung khác theo commit. Nếu reusable workflow đến từ repository khác, lưu source identity và revision của nó.

## 8. Ghi quyền hiệu lực, không chỉ tên role

Tên role như `deploy-role` hoặc `ci-bot` không cho biết quyền thực tế tại thời điểm chạy. Policy hoặc attachment có thể thay đổi; role có thể được assume với session policy; token có thể có scope riêng.

Record quyền nên mô tả:

- Principal/workload identity đã xác thực.
- Issuer, audience, subject và claim liên quan nếu dùng OIDC.
- Role/service account được assume và session ID/reference.
- Permission scope hoặc capability hiệu lực cần thiết để hiểu hành động.
- Target account/project/cluster/namespace/environment.
- Permission được yêu cầu và permission được cấp nếu có thể phân biệt.
- Authorization result: allow, deny, partial, not evaluated hoặc unknown.
- Policy/ruleset revision đã đưa ra quyết định.
- Session start/expiry hoặc token lifetime metadata.

Không cần ghi toàn bộ access token, credential hoặc policy document có thể chứa secret. Có thể ghi permission summary, policy ID/version và link/reference đến audit system có kiểm soát. Với quyền lớn, lưu snapshot đã chuẩn hóa hoặc hash của policy effective state theo quy trình.

## 9. Phân biệt quyền được yêu cầu với quyền được cấp

Một job có thể yêu cầu `write` permission nhưng platform policy chỉ cấp `read`; hoặc job có thể được cấp role rộng hơn do cấu hình organization. Nếu chỉ ghi requested scope, reviewer sẽ hiểu sai quyền mà process thực sự có.

Nên lưu riêng:

| Trường | Ý nghĩa |
|---|---|
| `requested_permissions` | Quyền workflow/job khai báo cần |
| `granted_permissions` | Quyền token/session hoặc principal thực tế nhận |
| `effective_permissions` | Quyền sau khi áp dụng role, policy, condition và session restriction |
| `authorization_decision` | Quyết định cho action cụ thể trên target |
| `authorization_policy` | Policy ID/revision hoặc ruleset tạo ra quyết định |

Nếu platform không cung cấp effective permission snapshot, ghi rõ trường nào không có và giữ audit reference để điều tra. Không suy luận quyền thực tế chỉ từ file workflow.

## 10. Ghi nhận quyết định authorization

Mỗi hành động nhạy cảm nên có authorization event riêng, thay vì chỉ ghi một lần xác thực đầu pipeline. Ví dụ, pipeline có thể được phép build nhưng không được phép ký hoặc deploy.

Authorization record nên có:

- Actor/effective principal.
- Action được yêu cầu, chẳng hạn `artifact.push`, `artifact.sign`, `environment.deploy`.
- Resource/target cụ thể.
- Policy ID và revision.
- Decision: allow, deny, require_approval, not_applicable hoặc unknown.
- Reason code/rule ID có thể chia sẻ an toàn.
- Approval/change reference nếu quyết định phụ thuộc phê duyệt.
- Event/request ID và timestamp.

Không ghi lý do chứa secret hoặc thông tin nhạy cảm không cần thiết. Với deny, vẫn lưu sự kiện; request bị từ chối có thể quan trọng để phát hiện hành vi thử vượt quyền.

## 11. Ghi approval và separation of duties

Nếu release/deploy cần approval, record phải liên kết approval với đúng artifact và target. Một trường `approved=true` trong payload không đủ chứng minh ai đã phê duyệt.

Lưu:

- Approval ID và hệ thống nguồn.
- Approver ID/type và vai trò tại thời điểm duyệt.
- Thời điểm yêu cầu, duyệt, từ chối hoặc thu hồi.
- Change/ticket reference.
- Artifact digest/source revision được duyệt.
- Environment/target được duyệt.
- Policy yêu cầu approval và số lượng approver cần thiết.
- Có đáp ứng separation of duties hay không.

Nếu artifact digest hoặc target thay đổi sau approval, cần ghi approval cũ không còn áp dụng và lưu lần phê duyệt mới. Không chuyển approval của staging sang production nếu policy yêu cầu phê duyệt riêng.

## 12. Thông tin thực thi pipeline và job

Để tái dựng lần chạy, cần nhận diện run, job, attempt và máy thực thi:

- CI provider/instance và project ID.
- Pipeline/run ID, job ID, step/task ID và attempt number.
- Parent/upstream run ID nếu được kích hoạt từ pipeline khác.
- Runner/agent ID, pool/group, host/instance ID và runner image/version.
- Workflow/job name và stage.
- Start/end timestamp, queue duration và execution duration.
- Retry, cancellation, timeout và dependency status.
- Workspace/cache identity hoặc reference nếu liên quan đến trust boundary.

Không lưu toàn bộ environment dump để mô tả execution context. Ghi những biến không nhạy cảm có ảnh hưởng đến quyết định, và lưu reference đến secret/config version thay cho giá trị.

## 13. Phân biệt trạng thái job với kết quả bảo mật

Job thành công không đồng nghĩa security gate pass. Ngược lại, job có thể kết thúc non-zero vì finding đã được phát hiện, trong khi scanner vẫn chạy hoàn tất và report hợp lệ.

Nên ghi riêng hai lớp:

| Trường | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| `execution_status` | succeeded, failed, cancelled, timed_out, partial, skipped | Trạng thái thực thi của job/pipeline |
| `security_decision` | allow, deny, hold, allow_with_exception, unknown | Quyết định policy đối với artifact/action |
| `scan_status` | completed, partial, failed, no_target, invalid_report | Trạng thái scanner và bằng chứng |
| `release_status` | candidate, published, quarantined, promoted, revoked | Trạng thái vòng đời artifact |
| `deployment_status` | requested, accepted, running, verified, failed, rolled_back | Trạng thái triển khai |

Không dùng một trường `status=success` để thay thế tất cả trạng thái trên. Nếu job thành công nhưng policy decision là `deny`, pipeline phải thể hiện rõ việc build hoàn tất nhưng artifact không được phép publish/deploy.

## 14. Ghi exit code và lỗi có thể điều tra

Exit code giúp hiểu bước chạy kết thúc như thế nào nhưng không tự mô tả nguyên nhân. Ghi raw exit code cùng trạng thái chuẩn hóa, tool name/version và error code.

Thông tin nên có:

- `exit_code` và signal/cancellation reason nếu có.
- Step/job đã thất bại.
- Error category: source, authentication, authorization, network, scanner, artifact, policy hoặc deployment.
- Error code từ provider/tool và message đã redact.
- Retry count và attempt IDs.
- Timeout threshold và actual duration.
- Report/log reference.

Không ghi token, secret, private key, full command có chứa credential hoặc request body nhạy cảm. Nếu log gốc cần giữ để điều tra, bảo vệ ở evidence store riêng và tạo bản hiển thị đã redact.

## 15. Gắn artifact và output với lần chạy

Kết quả build cần được nối với đúng source, workflow và run. Với artifact dạng container/package, digest là định danh quan trọng hơn tag.

Record nên có:

- Artifact type, registry/repository và immutable digest.
- Tag/version hiển thị, nhưng không dùng tag làm định danh duy nhất.
- Producer run/job ID và builder identity.
- Source commit và workflow revision.
- SBOM/report/signature/provenance references.
- Scan status và security decision.
- Upload/publish time và registry event ID.
- Promotion/deployment target nếu có.

Nếu một run tạo nhiều artifact, lưu từng artifact trong danh sách riêng. Không ghi một digest chung cho tất cả output. Nếu downstream transform artifact, ghi input digest, output digest, transform job identity và provenance liên kết.

## 16. Thời gian và thứ tự sự kiện

Để điều tra chính xác, timestamp cần có timezone và nguồn. Pipeline, SCM, identity provider, registry và cloud control plane có thể dùng đồng hồ khác nhau hoặc ingest log với độ trễ.

Thực hành:

- Chuẩn hóa thời gian lưu trữ thành UTC theo định dạng ISO 8601.
- Giữ source timestamp và ingest timestamp riêng.
- Ghi event time, receive time, processing time và completion time khi có ý nghĩa.
- Đồng bộ đồng hồ runner/host bằng cơ chế thời gian được quản trị.
- Ghi clock skew hoặc timestamp quality nếu nguồn không đáng tin.
- Dùng event ID, request ID và resource version để bổ trợ thứ tự.
- Không suy luận thứ tự tuyệt đối chỉ từ timestamp khi có clock skew hoặc event đến trễ.

## 17. Correlation ID xuyên suốt pipeline

Một pipeline có thể tạo nhiều job, gọi nhiều service và triển khai qua nhiều controller. Correlation ID giúp kết nối các record mà không phải dựa vào tên hoặc timestamp gần nhau.

Thiết kế:

- Tạo `correlation_id` khi nhận trigger hợp lệ.
- Gắn `parent_event_id` hoặc `parent_run_id` khi có upstream.
- Truyền correlation context qua API/queue bằng field có schema.
- Mỗi downstream run/job có ID riêng và tham chiếu parent.
- Registry, signing và deployment controller lưu correlation ID hoặc mapping ID.
- Không để payload không tin cậy tự ghi đè correlation ID của hệ thống.
- Nếu hệ thống đích tạo trace ID riêng, lưu mapping giữa các ID.

Correlation ID không phải credential và không được dùng làm cơ chế authorization. Nó chỉ hỗ trợ truy vết; người biết ID không được quyền đọc log hoặc gọi API chỉ nhờ giá trị đó.

## 18. Ví dụ schema sự kiện pipeline tối thiểu

Ví dụ JSON dưới đây minh họa một run được kích hoạt từ pull request, build trên commit cụ thể và kết thúc với security gate allow:

```json
{
  "schema_version": "1.0",
  "event_type": "pipeline.run.completed",
  "event_id": "evt-<unique-id>",
  "correlation_id": "corr-<unique-id>",
  "timestamps": {
    "event_time": "2026-12-14T10:00:00Z",
    "received_at": "2026-12-14T10:00:02Z",
    "started_at": "2026-12-14T10:00:05Z",
    "finished_at": "2026-12-14T10:04:30Z"
  },
  "actor": {
    "initiator": {
      "type": "human",
      "id": "idp:user-123",
      "provider": "corp-idp"
    },
    "authenticated_caller": {
      "type": "scm_webhook",
      "id": "scm-app-17",
      "delivery_id": "delivery-<id>"
    },
    "effective_principal": {
      "type": "workload",
      "issuer": "https://ci.example.internal",
      "subject": "repo:team/service-api:workflow:ci.yml",
      "audience": "artifact-registry"
    }
  },
  "source": {
    "provider": "scm.example.internal",
    "repository_id": "repo-4821",
    "repository": "team/service-api",
    "event_type": "pull_request",
    "ref": "refs/pull/81/merge",
    "source_commit": "<full-commit-sha>",
    "workflow_path": ".ci/pipeline.yml",
    "workflow_revision": "<workflow-commit-sha>"
  },
  "authorization": {
    "requested_permissions": ["contents:read"],
    "granted_permissions": ["contents:read"],
    "decision": "allow",
    "policy_id": "ci-pr-policy",
    "policy_revision": "v12"
  },
  "execution": {
    "provider": "ci.example.internal",
    "run_id": "run-9912",
    "job_id": "job-9912-build",
    "attempt": 1,
    "runner_id": "runner-ephemeral-51",
    "status": "succeeded",
    "exit_code": 0
  },
  "artifacts": [
    {
      "type": "container-image",
      "repository": "registry.example.internal/team/service-api",
      "digest": "sha256:<full-artifact-digest>",
      "provenance_ref": "attestation://run-9912"
    }
  ],
  "security": {
    "scan_status": "completed",
    "finding_count": 0,
    "decision": "allow",
    "policy_revision": "release-policy-v8"
  }
}
```

Các ID, host, digest và timestamp là placeholder minh họa, không phải dữ liệu thật. Schema production cần quy định kiểu dữ liệu, trường bắt buộc, cách biểu diễn giá trị thiếu và giới hạn kích thước. Không cho job tự khai `granted_permissions` hoặc `decision` nếu chưa có bằng chứng từ control plane/policy engine; adapter phải lấy từ nguồn authoritative.

## 19. Ví dụ record khi authorization bị từ chối

Sự kiện bị từ chối cũng cần được ghi để kiểm tra việc bảo vệ ranh giới tin cậy:

```json
{
  "schema_version": "1.0",
  "event_type": "pipeline.trigger.denied",
  "event_id": "evt-<unique-id>",
  "correlation_id": "corr-<unique-id>",
  "actor": {
    "type": "workload",
    "id": "repo:team/sandbox:workflow:test.yml"
  },
  "source": {
    "repository_id": "repo-991",
    "ref": "refs/heads/feature/test"
  },
  "request": {
    "action": "environment.deploy",
    "target": "production/service-api"
  },
  "authorization": {
    "decision": "deny",
    "reason_code": "SOURCE_NOT_ALLOWED_FOR_TARGET",
    "policy_id": "production-deploy-policy",
    "policy_revision": "v8"
  },
  "execution": {
    "status": "not_started"
  }
}
```

Không ghi secret hoặc toàn bộ token claim nếu có dữ liệu nhạy cảm. Record này cần phân biệt `not_started` với `failed`: pipeline không chạy vì policy từ chối, không phải do lỗi thực thi.

## 20. Xác định nguồn authoritative cho từng trường

Không nên để một hệ thống tự khai toàn bộ record về chính nó. Chọn nguồn authoritative theo loại dữ liệu:

| Trường | Nguồn ưu tiên |
|---|---|
| Initiator/authenticated user | SCM/CI identity audit hoặc identity provider |
| Webhook provider/delivery ID | Webhook receiver/provider metadata sau xác minh |
| Repository ID, event, ref | SCM API/audit event đã xác thực |
| Actual checkout commit | CI checkout step hoặc source acquisition metadata |
| Workflow revision | CI platform hoặc source repository revision được checkout |
| Effective permissions/session | CI token service, identity provider, cloud/IAM audit |
| Approval | Environment protection/change management system |
| Runner identity | CI control plane và host/cloud inventory |
| Job status/exit code | CI execution engine |
| Artifact digest | Registry/content store sau upload và digest verification |
| Security decision | Policy engine/gate service đã xác thực |
| Deployment result | Deployment controller/control plane và runtime observation |

Nếu một trường được tổng hợp từ nhiều nguồn, lưu source reference và mức tin cậy. Khi nguồn không có dữ liệu, dùng `unknown` hoặc `not_available` thay vì điền giá trị suy đoán.

## 21. Kiểm tra tính nhất quán giữa các nguồn

Một event có thể bị giả mạo hoặc ghi sai ở một lớp. Kiểm tra chéo giúp phát hiện mismatch:

- Initiator trong CI run có khớp actor của SCM event không?
- Repository/ref trong webhook có khớp actual checkout không?
- Commit trong provenance có khớp commit được ghi ở run không?
- Workflow revision có thuộc protected source hay candidate PR không?
- Effective principal có khớp workload identity được cấp không?
- Requested target có khớp target mà deployment controller thực sự thay đổi không?
- Artifact digest trong run có khớp registry và deployment runtime không?
- Security decision có dùng đúng report và policy revision không?
- Timestamps/IDs có tạo thành chuỗi sự kiện hợp lý không?

Mismatch không phải lúc nào cũng là tấn công: merge queue, generated merge commit, retry hoặc promotion có thể tạo ID khác. Nhưng phải có mapping giải thích được. Nếu không thể giải thích, giữ trạng thái `UNKNOWN` và điều tra trước khi dùng record làm bằng chứng release.

## 22. Bảo vệ tính toàn vẹn của log

Job không tin cậy không được tự sửa record authoritative hoặc ghi đè kết quả gate. Log nên được phát hành bởi CI control plane, trusted runner agent, policy service hoặc collector có identity riêng.

Biện pháp:

- Tách log của job khỏi audit event do control plane phát hành.
- Chuyển log về hệ thống tập trung bằng transport xác thực.
- Giới hạn quyền append/write và tách quyền delete/retention administration.
- Dùng immutable retention/WORM hoặc cơ chế tương đương cho audit quan trọng.
- Gắn event ID, source ID và checksum/digest khi phù hợp.
- Ký record/batch hoặc dùng authenticated transport để bảo vệ integrity.
- Audit việc export, truy cập, thay đổi retention và xóa log.
- Theo dõi log gap, collector outage và ingestion delay.

Hash chỉ chứng minh dữ liệu không đổi kể từ thời điểm hash được tạo. Nó không chứng minh log gốc chưa bị sửa trước đó. Cần tin cậy nguồn phát sinh và bảo vệ đường chuyển tiếp.

## 23. Không ghi token, secret hoặc dữ liệu nhạy cảm vào record

Record cần đủ để truy nguyên credential nhưng không được trở thành nơi lưu credential. Tránh ghi:

- Bearer token, PAT, OIDC token nguyên vẹn hoặc refresh token.
- HMAC webhook secret, private key, password, cookie hoặc connection string.
- Toàn bộ environment dump hoặc request header chứa Authorization.
- Nội dung secret manager value hoặc file `.env`.
- Source code hoặc payload khách hàng không cần cho audit.
- PII không liên quan đến mục tiêu kiểm toán.

Thay bằng token ID/fingerprint, issuer, audience, subject, session ID, secret version hoặc secret reference. Nếu cần phân tích một claim, chỉ lưu các claim không nhạy cảm cần thiết theo policy. Redaction phải được kiểm thử; tốt nhất là không đưa secret vào log từ đầu.

## 24. Tối thiểu hóa dữ liệu cá nhân và giới hạn quyền đọc

Danh tính người kích hoạt là dữ liệu cá nhân trong nhiều môi trường. Chỉ lưu thông tin cần thiết để xác thực trách nhiệm và truy nguyên sự kiện.

Thực hành:

- Ưu tiên stable user ID và identity provider thay cho tên đầy đủ/email nếu không cần.
- Không lưu IP, vị trí hoặc thiết bị cá nhân trừ khi có mục đích bảo mật rõ và được policy cho phép.
- Giới hạn truy cập log theo vai trò security, platform, audit và service owner.
- Ghi audit cho việc tìm kiếm/export dữ liệu người dùng.
- Đặt retention theo mục đích, quy định và yêu cầu incident/legal hold.
- Redact hoặc pseudonymize dữ liệu khi dùng cho analytics không cần danh tính trực tiếp.
- Không đưa log chứa identity/permission vào dashboard công khai.

Tối thiểu hóa không được làm mất khả năng điều tra. Cần xác định trường nào bắt buộc, trường nào tùy chọn và cách tra cứu identity qua hệ thống được bảo vệ.

## 25. Chuẩn hóa schema và version hóa event

Nhiều team tự đặt tên trường và trạng thái khác nhau sẽ khiến dữ liệu khó tổng hợp. Nên có schema version, field definition và quy tắc tương thích.

Schema cần định nghĩa:

- Event type và event version.
- Required/optional fields và kiểu dữ liệu.
- Enum cho actor type, trigger type, execution status và security decision.
- Timestamp format/timezone.
- Identifier format và trường correlation.
- Quy tắc biểu diễn `unknown`, `null`, `not_applicable`.
- Giới hạn payload và dữ liệu nhạy cảm bị cấm.
- Nguồn authoritative của từng trường.
- Chính sách backward/forward compatibility.

Khi thay đổi schema, không âm thầm đổi ý nghĩa trường cũ. Phát hành version mới, cập nhật parser/consumer và kiểm thử event từ cả producer cũ lẫn mới trong thời gian chuyển tiếp.

## 26. Phân biệt unknown, absent và not applicable

Giá trị thiếu có nhiều nguyên nhân và không nên gộp thành chuỗi rỗng:

- `unknown`: trường cần có nhưng nguồn không xác định được.
- `not_available`: nguồn authoritative không cung cấp trường.
- `not_applicable`: trường không áp dụng theo loại trigger/job và policy xác nhận.
- `redacted`: giá trị tồn tại nhưng đã được loại bỏ vì nhạy cảm.
- `null`: chỉ dùng khi schema định nghĩa rõ ý nghĩa.

Ví dụ, scheduled job có thể không có human initiator nên `initiator=not_applicable`, nhưng vẫn phải có scheduler identity. Nếu job được kích hoạt bởi user nhưng identity provider không trả ID, đó là `unknown` và cần điều tra; không được đổi thành `not_applicable` để làm report trông đầy đủ.

## 27. Ghi trạng thái của toàn bộ chuỗi pipeline

Một run cấp cao có thể có nhiều job và downstream run. Chỉ ghi trạng thái cuối của pipeline tổng thể sẽ che mất bước nào thất bại hoặc bị bỏ qua.

Ghi theo từng đơn vị:

- Pipeline run: queued, running, succeeded, failed, cancelled, partial.
- Job/step: started, succeeded, failed, skipped, timed_out, cancelled.
- Scanner: completed, partial, failed, invalid_report, no_target.
- Gate: allow, deny, hold, allow_with_exception, unknown.
- Artifact: created, uploaded, verified, quarantined, published, revoked.
- Deployment: requested, accepted, running, verified, failed, rolled_back.

Mỗi trạng thái cần có timestamp và producer identity. Nếu một job optional bị skip, record lý do và policy xác nhận nó không bắt buộc. Không biến skipped thành succeeded trong báo cáo tổng hợp.

## 28. Ghi nhận retry và hành động một phần

Retry có thể tạo nhiều attempt cho cùng một pipeline run. Cần giữ attempt history để điều tra hành động đã xảy ra ở lần thất bại trước.

Thông tin nên có:

- Attempt number và parent run/job ID.
- Thời gian từng attempt.
- Nguyên nhân retry và actor/policy cho phép retry.
- Exit code/status từng attempt.
- Artifact digest được tạo ở từng attempt.
- Side effect đã xảy ra trước khi thất bại.
- Credential/session được cấp cho từng attempt.
- Attempt nào được chọn làm kết quả authoritative và lý do.

Không chỉ lưu attempt cuối. Một lần deploy thất bại có thể đã tạo resource hoặc cấp role trước khi job retry thành công. Cần ghi partial side effect và compensating action.

## 29. Log kết quả security gate và ngoại lệ

Security gate cần record cả findings và policy decision. Nếu finding được miễn theo exception, không ghi đơn giản `passed`.

Record nên có:

- Scanner name/version và scan report reference.
- Target: commit, artifact digest hoặc resource snapshot.
- Scan execution status, coverage và data freshness.
- Finding count theo severity/category.
- Policy ID/revision và threshold profile.
- Decision: allow, deny, hold hoặc allow_with_exception.
- Exception ID, approver, scope và expiry nếu có.
- Reason code/rule ID và timestamp.

Không đưa toàn bộ report hoặc source snippet nhạy cảm vào event tổng hợp. Lưu reference tới report có quyền truy cập phù hợp. Nếu scanner lỗi hoặc report không hợp lệ, decision cần là unknown/hold theo policy chứ không phải zero findings.

## 30. Log kết quả deployment và hậu kiểm

Với pipeline có deploy, record cần liên kết run với target và trạng thái quan sát sau khi triển khai:

- Change/deployment ID và environment.
- Approver/change reference.
- Effective deployment principal và role/session.
- Artifact digest và source revision.
- Resource/cluster/namespace/account đã thay đổi.
- Control-plane operation IDs và API audit references.
- Rollout/health result và post-deployment verification status.
- Runtime artifact/identity/security posture khi có thể xác minh.
- Rollback/compensating action và trạng thái cuối.

Phân biệt `accepted` với `verified`. API nhận request không chứng minh workload đã hội tụ hoặc đang chạy đúng artifact. Nếu hậu kiểm không chạy hoặc nguồn dữ liệu không truy cập được, trạng thái phải thể hiện `unknown`/`not_verified`.

## 31. Lập chỉ mục và truy vấn điều tra

Schema tốt cần hỗ trợ câu hỏi điều tra phổ biến:

- Tất cả pipeline run do một actor hoặc workload identity kích hoạt.
- Tất cả job dùng một runner ID hoặc runner image version.
- Mọi run build từ một commit hoặc workflow revision.
- Các lần sử dụng một token/session ID (không cần token value).
- Tất cả authorization deny hoặc bypass trong một khoảng thời gian.
- Artifact digest được tạo bởi runner/job nào.
- Các release/deployment tiêu thụ digest đó.
- Các run dùng policy revision hoặc scanner version cụ thể.
- Các job có trạng thái partial/unknown hoặc thiếu audit evidence.

Đánh index trên ID ổn định, timestamp, repository ID, commit SHA, runner ID, artifact digest, policy revision và correlation ID. Tránh index toàn bộ payload hoặc secret. Kiểm soát quyền query theo tenant/project và vai trò.

## 32. Ví dụ câu truy vấn điều tra

Truy vấn dưới đây là pseudocode SQL trên schema log đã chuẩn hóa, không gắn với một SIEM cụ thể.

Tìm các run dùng một runner:

```sql
SELECT run_id, job_id, repository_id, source_commit,
       actor_id, started_at, execution_status
FROM pipeline_execution
WHERE runner_id = 'runner-ephemeral-51'
  AND started_at >= TIMESTAMP '2026-12-14 00:00:00 UTC'
  AND started_at <  TIMESTAMP '2026-12-15 00:00:00 UTC'
ORDER BY started_at;
```

Truy nguyên một artifact digest:

```sql
SELECT a.digest, a.producer_run_id, p.repository_id,
       p.source_commit, d.environment, d.deployment_status
FROM artifacts a
JOIN pipeline_execution p ON p.run_id = a.producer_run_id
LEFT JOIN deployments d ON d.artifact_digest = a.digest
WHERE a.digest = 'sha256:<full-digest>';
```

Tên bảng/cột chỉ minh họa. Trong hệ thống thực tế, xác định cardinality, partition, timezone và quyền truy cập. Không chạy truy vấn broad scan trên log production nếu có thể gây tải; giới hạn time range và tenant/project.

## 33. Dashboard và cảnh báo về chất lượng evidence

Dashboard nên thể hiện mức đầy đủ của evidence chứ không chỉ số lần chạy và tỷ lệ success.

Chỉ số gợi ý:

- Tỷ lệ run có actor/authenticated caller/effective principal đầy đủ.
- Tỷ lệ run có repository ID, actual commit và workflow revision.
- Tỷ lệ job có permission/authorization record.
- Tỷ lệ artifact có digest và producer run mapping.
- Tỷ lệ deployment có approval, target và post-deploy result.
- Số event có `unknown`, `not_available` hoặc schema validation failure.
- Độ trễ ingest log từ SCM, CI, identity, registry và deployment control plane.
- Số correlation chain bị đứt hoặc ID không khớp.
- Số lần bypass/exception và các quyền hiệu lực vượt baseline.
- Số log gap, collector outage hoặc integrity verification failure.

Cảnh báo khi một trường bắt buộc biến mất đột ngột, workflow revision không thể truy nguyên, runner ID không nằm trong inventory hoặc deployment thiếu control-plane audit. Không dùng tỷ lệ field đầy đủ như KPI để ép producer điền giá trị giả; unknown phải được giữ rõ.

## 34. Ví dụ luồng tạo và phát hành audit event

Một thiết kế có thể phát hành các event riêng tại từng ranh giới:

```mermaid
flowchart TD
    A[SCM event] --> B[Verify provider and actor]
    B --> C[Record trigger and source revision]
    C --> D[Authorize requested action]
    D --> E[Record granted identity and policy]
    E --> F[Run pipeline jobs]
    F --> G[Record runner, job and outcome]
    G --> H[Record artifact digest and scan evidence]
    H --> I[Record gate decision]
    I --> J[Deploy or publish if allowed]
    J --> K[Record target and observed result]
    K --> L[Correlate events in evidence store]
```

Mỗi producer phát hành event theo schema và dùng authenticated transport. Collector xác thực producer, kiểm tra schema, gắn ingest metadata và lưu record theo retention policy. Nếu event bắt buộc bị thiếu, chuỗi evidence phải đánh dấu incomplete thay vì tự tổng hợp một trạng thái thành công.

## 35. Kiểm tra chất lượng record trước khi lưu

Collector hoặc adapter nên validate:

- Schema version được hỗ trợ.
- Event ID và correlation ID có định dạng hợp lệ.
- Timestamp có timezone và không vượt giới hạn clock skew bất hợp lý mà không có cảnh báo.
- Actor type/ID/provider phù hợp với event source.
- Repository/commit/workflow revision có nguồn authoritative.
- Permission decision có policy reference.
- Execution status và exit code không mâu thuẫn.
- Artifact digest đúng định dạng và có producer mapping.
- Secret/credential pattern không xuất hiện trong trường bị cấm.
- Payload size và field count nằm trong giới hạn.

Record không hợp lệ nên được đưa vào quarantine/dead-letter để xử lý, đồng thời phát cảnh báo. Không âm thầm drop event hoặc tự sửa field quan trọng để làm cho schema pass. Lưu validation error và nguồn producer.

## 36. Bảo vệ đường truyền và nơi lưu log

Log có thể chứa thông tin về source, permission, artifact và môi trường production. Bảo vệ từ producer đến collector và từ collector đến người đọc:

- Xác thực producer bằng workload identity hoặc certificate phù hợp.
- Mã hóa transport và xác minh endpoint collector.
- Phân tách quyền ingest, query, export và retention administration.
- Dùng append-only/immutable storage cho audit quan trọng.
- Mã hóa at rest và quản lý key độc lập với runner.
- Audit việc đọc/export log và thay đổi policy retention.
- Bảo vệ backup và kiểm tra khả năng phục hồi.
- Có queue/buffer chống mất log khi collector tạm unavailable.
- Theo dõi event drop, retry, duplicate và dead-letter.

Nếu collector không khả dụng, producer có thể giữ buffer có integrity và retry theo giới hạn. Không cho pipeline production coi audit event đã được ghi nếu nó chỉ còn trong workspace runner có thể bị xóa.

## 37. Retention và legal/incident hold

Không phải mọi log cần giữ cùng thời hạn. Xác định retention theo mục đích: vận hành, kiểm toán, điều tra sự cố, quy định hoặc hợp đồng.

Retention policy nên quy định:

- Thời hạn theo loại event và mức độ nhạy cảm.
- Nguồn authoritative và bản sao lưu.
- Ai được xem, export, xóa hoặc thay đổi retention.
- Cách xử lý incident/legal hold để ngăn xóa tự động.
- Cách redact/pseudonymize sau thời hạn cần định danh trực tiếp.
- Quy trình xóa an toàn khi hết hạn và audit việc xóa.
- Cách giữ liên kết giữa event và artifact/report khi artifact được lưu lâu hơn log.

Không giữ dữ liệu cá nhân vô thời hạn chỉ vì storage rẻ. Ngược lại, không đặt retention quá ngắn khiến không thể truy nguyên release đã triển khai hoặc điều tra sự cố phát hiện muộn.

## 38. Các lỗi thiết kế thường gặp

Những lỗi sau làm mất khả năng truy nguyên:

- Chỉ ghi tên người commit thay vì authenticated initiator.
- Chỉ ghi branch/tag mà không ghi commit thực tế được checkout.
- Không lưu revision của workflow/reusable workflow.
- Chỉ ghi tên role mà không có effective permission hoặc policy reference.
- Dùng một `status=success` cho execution, scan, gate và deployment.
- Không ghi attempt/retry và side effect trước khi thất bại.
- Dùng artifact tag thay cho digest.
- Không có correlation ID giữa SCM, CI, registry và deployment.
- Tin actor/decision do payload hoặc job untrusted tự khai.
- Ghi token/secret vào log để “hỗ trợ debug”.
- Gộp unknown, absent và not applicable thành chuỗi rỗng.
- Chỉ lưu dashboard summary mà không giữ raw event hoặc source reference.
- Cho runner/job quyền sửa hoặc xóa audit record authoritative.

Sửa các lỗi này bằng schema thống nhất, source of truth theo trường, producer identity rõ, event correlation và kiểm tra integrity ở collector.

## 39. Checklist thông tin tối thiểu cho mỗi pipeline run

Trước khi coi một run có đủ evidence, hãy xác nhận:

- [ ] Có event/run ID và correlation ID duy nhất.
- [ ] Trigger type, event ID, source provider và thời điểm sự kiện được ghi.
- [ ] Initiator, authenticated caller, effective principal và runner identity được phân biệt.
- [ ] Repository ID/provider, ref và actual commit SHA được lưu.
- [ ] Pull request/merge context và merge commit được ghi nếu có.
- [ ] Workflow path và workflow revision được xác định.
- [ ] Requested, granted/effective permissions và authorization policy reference được lưu.
- [ ] Approval/change reference được gắn với đúng action/target nếu cần.
- [ ] Pipeline/run/job/attempt ID và runner ID được lưu.
- [ ] Start/end time, execution status, exit code và error category được ghi.
- [ ] Artifact digest, producer mapping và provenance/report reference được lưu.
- [ ] Scan status, finding summary và security gate decision được tách riêng.
- [ ] Deployment target, deployment status và hậu kiểm được ghi nếu có.
- [ ] Giá trị unknown/not available/not applicable được phân biệt.
- [ ] Không có token, secret hoặc dữ liệu cá nhân không cần thiết.

## 40. Checklist kiểm toán và điều tra

Khi điều tra một run hoặc release, xác nhận:

- [ ] Actor trong SCM/CI/identity provider khớp nhau hoặc có giải thích rõ.
- [ ] Actual checkout commit khớp source/provenance record.
- [ ] Workflow revision và reusable dependencies có thể truy nguyên.
- [ ] Effective principal và permission scope khớp authorization audit.
- [ ] Policy decision được phát hành bởi nguồn tin cậy và đúng revision.
- [ ] Artifact digest khớp registry, release và runtime deployment.
- [ ] Retry/partial action và side effect được giữ đầy đủ.
- [ ] Event timestamps, ingest times và correlation IDs đủ để dựng timeline.
- [ ] Log source/integrity/retention được xác minh.
- [ ] Log đã redact credential và quyền đọc được giới hạn.
- [ ] Mọi event bắt buộc bị thiếu được đánh dấu evidence gap.
- [ ] Có thể truy vấn từ actor, commit, runner, digest hoặc deployment ID đến toàn bộ chuỗi liên quan.

## 41. Nguyên tắc áp dụng

Mỗi pipeline run cần lưu đủ thông tin để xác định ai hoặc workload nào đã kích hoạt, mã nguồn và workflow revision nào được thực thi, quyền nào được yêu cầu/cấp/sử dụng, và kết quả thực tế của từng bước. Phân biệt initiator, approver, authenticated caller, effective principal và runner; ghi repository ID, actual commit SHA, ref, workflow revision, run/job/attempt ID, policy reference, artifact digest và deployment outcome.

Gắn sự kiện bằng correlation ID, lấy dữ liệu từ nguồn authoritative, giữ trạng thái execution riêng với scan/gate/deployment decision, và biểu diễn rõ unknown hoặc not applicable. Bảo vệ log bằng authenticated transport, quyền append/query tách biệt, integrity verification và retention phù hợp. Không ghi token/secret hoặc dữ liệu cá nhân không cần thiết. Khi các trường bắt buộc thiếu hoặc mâu thuẫn, đánh dấu evidence incomplete và điều tra; không tự điền giá trị suy đoán để tạo một báo cáo có vẻ hoàn chỉnh.
