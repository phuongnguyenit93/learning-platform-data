# Truy vết chuỗi thực thi xuyên kho mã và xuyên nền tảng

Một thay đổi phần mềm thường đi qua nhiều kho mã và nhiều hệ thống CI/CD trước khi trở thành artifact được triển khai. Repository ứng dụng có thể gọi reusable workflow từ repository nền tảng; pipeline build có thể gửi artifact sang registry; pipeline release ở repository khác xác minh provenance rồi yêu cầu deployment broker triển khai lên cloud hoặc Kubernetes. Khi có sự cố, một run ID đơn lẻ hoặc tên workflow không đủ để trả lời toàn bộ chuỗi: ai khởi tạo thay đổi, pipeline nào đã xử lý, artifact nào được tạo, ai đã ký/phê duyệt và digest nào đang chạy.

Trong phần **Bàn giao giữa pipeline** của module `DEVSECOPS_PIPELINE_SECURITY`, bài học này tập trung vào **truy vết chuỗi thực thi xuyên kho mã và xuyên nền tảng**. Mục tiêu là liên kết các sự kiện qua repository, CI provider, registry, identity provider và môi trường triển khai bằng định danh ổn định cùng quan hệ nhân quả có thể kiểm chứng. Trace phải giúp điều tra và kiểm toán, đồng thời không biến metadata do caller tự khai thành bằng chứng tin cậy hoặc làm lộ token/secret.

## 1. Vì sao cần truy vết xuyên repository và nền tảng?

Một chuỗi phát hành có thể có các thành phần do nhiều nhóm quản lý:

- Repository ứng dụng chứa source và dependency manifest.
- Repository pipeline dùng reusable workflow, action hoặc build template.
- CI provider chạy job và cấp workload identity.
- Builder tạo image/package và provenance.
- Registry lưu artifact, tag và audit record.
- Signing service hoặc KMS ký digest.
- Release orchestrator kiểm tra gate và yêu cầu approval.
- Deployment platform cập nhật cloud resource hoặc cluster.
- Runtime platform ghi nhận image digest thực tế đang chạy.

Mỗi hệ thống có ID riêng. Run ID của provider A không nhất thiết có ý nghĩa ở provider B; tên workflow có thể trùng; repository có thể đổi tên; branch/tag có thể di chuyển; artifact name có thể được tái sử dụng. Nếu chỉ nối sự kiện bằng tên hoặc timestamp, điều tra dễ ghép nhầm hai lần chạy hoặc bỏ sót bước trung gian.

Truy vết xuyên hệ thống cần trả lời được:

1. **Nguồn thay đổi:** Repository ID, commit SHA, ref, PR/review và actor nào tạo đầu vào?
2. **Chuỗi thực thi:** Workflow/run/job nào đã chạy ở từng nền tảng? Run nào gọi run nào?
3. **Đầu vào và đầu ra:** Dependency, reusable workflow, toolchain và artifact digest nào được dùng/tạo?
4. **Danh tính và quyền:** Workload identity nào truy cập secret, ký, publish hoặc deploy?
5. **Quyết định:** Policy version, security gate, approval và exception nào cho phép tiến trình tiếp tục?
6. **Kết quả:** Registry ghi nhận digest nào, deployment controller áp dụng gì và runtime đang chạy digest nào?

Một trace hữu ích không chỉ là danh sách log. Nó là đồ thị sự kiện có quan hệ nguồn gốc, parent-child, input-output và decision-evidence.

## 2. Phân biệt định danh ổn định với tên hiển thị

Tên hiển thị hữu ích cho con người nhưng không đủ làm khóa liên kết. Dùng ID ổn định trong phạm vi provider/tenant, kết hợp namespace để tránh trùng.

| Đối tượng | Tham chiếu nên lưu | Không nên dùng làm khóa duy nhất |
|---|---|---|
| Repository | Provider, organization/tenant ID, repository ID | Repository name đơn lẻ |
| Workflow | Repository ID, workflow ID/path, workflow revision/SHA | Tên workflow |
| Run | Provider, tenant/repository ID, run ID, attempt | Run number hoặc URL rút gọn |
| Job/step | Run ID, job ID, attempt, step index/name | Tên job đơn lẻ |
| Source | Repository ID, full commit SHA, ref và event | Branch name hoặc commit message |
| Artifact | Registry/repository, immutable digest, media type | Filename, tag hoặc package display name |
| Identity | Issuer, subject, audience, identity/provider ID | Username, display name hoặc IP |
| Approval | Approval/deployment record ID, actor ID, target, digest và timestamp | Label/comment “approved” |
| Deployment | Provider/account/cluster, deployment ID, target resource, artifact digest | Tên service hoặc environment đơn lẻ |

Một số ID chỉ duy nhất trong một repository hoặc organization. Vì vậy, khóa tổng hợp có thể gồm provider + tenant ID + repository ID + run ID + attempt. Lưu cả tên hiển thị để tìm kiếm, nhưng dùng ID để nối dữ liệu.

Nếu repository được chuyển organization hoặc CI provider được di chuyển, giữ mapping lịch sử giữa ID cũ và ID mới. Không viết lại record lịch sử để thay tên mới; thêm alias/migration event có thời điểm hiệu lực.

## 3. Mô hình sự kiện và quan hệ nhân quả

Một event nên mô tả một sự kiện đã xảy ra, nguồn ghi, thời điểm, đối tượng liên quan và quan hệ với sự kiện khác. Một schema tối thiểu có thể gồm:

- Event ID duy nhất.
- Event type và schema version.
- Provider/platform và tenant namespace.
- Source identity: repository, workflow, run, job, actor/workload.
- Correlation/trace ID và parent event/handoff ID.
- Source commit/ref/event và artifact digest nếu liên quan.
- Action, target resource và decision.
- Policy, gate, approval hoặc exception reference.
- Source timestamp, provider timestamp và collector receipt time.
- Event sequence/attempt và trạng thái xác minh.
- Evidence reference và payload digest.

Phân biệt các loại quan hệ:

- **Parent-child:** workflow A khởi chạy workflow B; run B thuộc request/handoff nào.
- **Input-output:** build run tiêu thụ source/dependency và tạo artifact digest nào.
- **Authorization:** identity nào được policy cho phép thực hiện hành động.
- **Approval:** ai phê duyệt target/digest nào và khi nào.
- **Promotion:** artifact digest nào được chuyển từ registry/environment này sang nơi khác.
- **Deployment:** deployment ID nào áp dụng digest nào vào target.
- **Supersedes/revokes:** event mới thay đổi trạng thái tin cậy của artifact hoặc approval cũ.

Không suy ra quan hệ chỉ từ hai timestamp gần nhau. Caller và receiver cần truyền một correlation/handoff ID, còn receiver phải xác minh parent request qua API hoặc chữ ký phù hợp. Nếu thiếu liên kết, ghi event là orphan/unresolved thay vì tự ghép theo thời gian.

## 4. Dùng correlation ID, trace ID và request ID đúng phạm vi

Một trace xuyên nhiều nền tảng có thể dùng các ID riêng:

- **Trace ID:** gom các hoạt động thuộc cùng một luồng nghiệp vụ lớn, ví dụ một release.
- **Span ID:** định danh một đoạn xử lý trong trace.
- **Event ID:** định danh một bản ghi cụ thể, không tái sử dụng.
- **Handoff/request ID:** liên kết request caller gửi với quyết định/response receiver trả về.
- **Parent run reference:** chỉ ra run hoặc job upstream đã tạo yêu cầu.
- **Idempotency key:** ngăn một request có side effect bị thực hiện nhiều lần.

Tạo trace ID tại ranh giới tin cậy đầu tiên hoặc nhận ID upstream sau khi xác thực nguồn. Không cho caller không tin cậy tự chọn trace ID rồi dùng nó làm bằng chứng authorization. Nếu cần giữ trace context từ W3C Trace Context hoặc header tương tự, xem nó là metadata để correlation; không dùng traceparent/tracestate làm credential hoặc quyết định quyền.

Mỗi nền tảng có thể có trace/span ID riêng. Duy trì một mapping rõ ràng giữa global trace ID và provider-native run/job IDs. Nếu một luồng được retry, giữ correlation với request gốc nhưng tạo attempt/event ID mới để không ghi đè lịch sử.

## 5. Liên kết run giữa các repository và CI provider

Một workflow có thể gọi workflow tái sử dụng, trigger repository dispatch, gọi API provider khác hoặc chuyển sang hệ thống build bên ngoài. Mỗi handoff cần tạo một bản ghi liên kết hai đầu:

- Caller provider/tenant/repository/workflow/run/attempt/job.
- Receiver provider/tenant/repository/workflow/run/attempt/job.
- Request ID, trace ID, parent event ID và thời điểm.
- Caller workload identity và audience đã xác minh.
- Event type, action và target được yêu cầu.
- Source repository ID, commit SHA và ref.
- Artifact digest/provenance reference nếu handoff liên quan artifact.
- Receiver decision: allow/deny, policy version và lý do.
- Response/child run ID và trạng thái cuối.

Không chỉ lưu URL tới run; URL có thể thay đổi hoặc yêu cầu quyền truy cập. Lưu provider-native identifiers và URL như trường tiện ích. Receiver nên trả lại một receipt có request ID và child run reference để caller lưu vào trace.

Khi gọi provider khác, dùng API credential hoặc workload identity có scope chỉ đủ tạo/đọc workflow cần thiết. Không dùng token quản trị chung cho mọi repository. Ghi rõ service principal/installation identity đã thực hiện API call.

## 6. Truy vết source và dependency qua nhiều kho mã

Một artifact có thể phụ thuộc vào nhiều repository:

- Source repository của ứng dụng.
- Repository chứa reusable workflow/action.
- Repository chứa build scripts hoặc container base image.
- Repository chứa IaC/deployment chart.
- Repository chứa shared library hoặc generated code.
- Repository policy/trust bundle được dùng để đánh giá release.

Trace cần ghi từng đầu vào có ảnh hưởng tới artifact:

| Đầu vào | Bằng chứng nên lưu |
|---|---|
| Source repository | Repository ID, commit SHA, ref, PR/review reference |
| Reusable workflow | Repository ID, workflow path, pinned revision/SHA |
| Action/plugin | Publisher/repository, immutable commit SHA hoặc digest |
| Dependency | Package URL/name/version, resolved digest/checksum, lockfile reference |
| Base image | Registry/repository và image digest |
| Build toolchain | Builder image/version, tool version và configuration digest |
| Policy | Policy repository/revision, rule set/version |
| IaC/deploy manifest | Repository ID, commit SHA, module/chart digest |

Không dùng tag mutable như `latest` làm bằng chứng duy nhất cho base image, action hoặc dependency. Nếu nền tảng không cung cấp digest, ghi rõ giới hạn và bổ sung xác minh bằng checksum hoặc nguồn tin cậy khác.

Với submodule, reusable workflow và remote module, truy vết cả repository và revision được resolve thực tế. Một source commit được bảo vệ vẫn có thể gọi action tag mutable hoặc image tag thay đổi; trust policy phải bao gồm các đầu vào này khi chúng ảnh hưởng artifact.

## 7. Gắn artifact, signature và provenance vào execution trace

Artifact là điểm nối quan trọng giữa build pipeline và release/deploy pipeline. Mỗi lần tạo artifact cần ghi:

- Build run ID/attempt và builder identity.
- Source repository ID, commit SHA và ref.
- Materials/dependencies và resolved digests.
- Build definition/workflow revision.
- Artifact URI, media type, digest và thời điểm publish.
- SBOM, scan result và provenance/attestation reference.
- Signer identity, signature/certificate reference và verification result.
- Registry publish actor, repository và audit event.

Pipeline downstream phải xác minh artifact digest và provenance độc lập. Không chỉ nhận artifact name hoặc tag do upstream gửi. Nếu artifact được copy giữa registry, ghi digest trước/sau và xác minh nội dung không đổi. Nếu package được repack hoặc manifest được tạo lại, coi đó là artifact mới với digest mới và liên kết tới parent artifact.

Trace cần cho biết security gate chạy trên digest nào. Một SCA report của source commit không tự chứng minh image cuối cùng đã được scan; một signature hợp lệ không chứng minh signer có quyền ký artifact đó nếu trust policy không được kiểm tra.

## 8. Liên kết identity, secret access và approval

Để điều tra một hành động đặc quyền, cần biết workload nào đã nhận quyền và dựa trên quyết định nào.

Lưu reference tới:

- OIDC issuer, subject, audience và token/session ID nếu được phép ghi.
- Repository/workflow/ref/environment claims đã xác minh.
- Cloud role/session name và session ID.
- Secret manager lease ID, path/resource identifier và issue/revoke timestamps; không lưu secret value.
- KMS/HSM key ID, signing request ID và audit event.
- Approval record ID, reviewer actor ID, target environment và artifact digest.
- Exception/break-glass ID, owner, approver và expiry.

Không ghi token OIDC, password, private key, authorization header hoặc response body chứa secret vào trace. Dùng opaque IDs/fingerprints có policy để liên kết tới hệ thống quản lý identity/secret. Nếu claim chứa thông tin cá nhân, giảm thiểu hoặc pseudonymize theo retention policy.

Approval phải gắn với digest/target và trạng thái còn hiệu lực tại thời điểm side effect. Nếu approval bị thu hồi hoặc artifact bị quarantine sau khi request tạo, receiver cần kiểm tra lại trước khi deploy.

## 9. Thời gian, sequence và thứ tự nhân quả

Các nền tảng có clock, timezone và độ trễ khác nhau. Không sắp xếp toàn bộ trace chỉ bằng source timestamp.

Nên lưu riêng:

- Source time: thời gian do event source ghi.
- Provider time: thời gian do CI/control plane ghi.
- Received at: thời điểm collector nhận event.
- Sequence: thứ tự trong cùng một source/instance/attempt nếu có.
- Caused by: event/request ID tạo ra hành động tiếp theo.

Dùng UTC và định dạng timestamp chuẩn; đồng bộ clock bằng nguồn được quản lý. Ghi nhận clock skew và latency. Quan hệ caused-by, parent run và handoff ID thường hữu ích hơn timestamp để tái dựng thứ tự nhân quả.

Nếu event đến muộn hoặc out-of-order, collector có thể cập nhật đồ thị sau khi xác minh reference. Không sửa bản ghi gốc; tạo link/correction event. Nếu source clock bị nghi ngờ thao túng, ưu tiên provider timestamp, collector receipt time và audit độc lập, đồng thời ghi rõ độ bất định.

## 10. Chuẩn hóa trace schema xuyên nền tảng

Một schema chung giúp truy vấn mà không làm mất trường riêng của provider. Ví dụ:

```json
{
  "schema": "pipeline-execution-event/v1",
  "event_id": "evt-8a41",
  "trace_id": "trc-2026-00418",
  "parent_event_id": "evt-8a40",
  "handoff_id": "handoff-52d1",
  "event_type": "artifact.promoted",
  "platform": {
    "provider": "ci-provider-b",
    "tenant_id": "tenant-12",
    "native_run_id": "run-99182",
    "attempt": 2,
    "job_id": "promote-release"
  },
  "source": {
    "repository_id": "repo-98765",
    "workflow_ref": "org/release/.github/workflows/promote.yml@<COMMIT_SHA>",
    "commit_sha": "<FULL_COMMIT_SHA>",
    "ref": "refs/tags/v4.8.2"
  },
  "artifact": {
    "uri": "registry.example/team/service",
    "digest": "sha256:<DIGEST>",
    "provenance_ref": "attestation://build/run-48152"
  },
  "decision": {
    "result": "allow",
    "policy_version": "release-policy-17",
    "approval_ref": "approval-2026-0142"
  },
  "time": {
    "source_time": "2026-12-14T10:24:12Z",
    "received_at": "2026-12-14T10:24:14Z"
  }
}
```

Đây là schema minh họa. Trong triển khai thực tế:

1. Tạo event ID duy nhất ở producer hoặc collector; chống trùng bằng idempotency key.
2. Namespace native IDs bằng provider, tenant và repository để tránh collision.
3. Giữ raw provider payload trong vùng lưu trữ hạn chế nếu cần, nhưng chuẩn hóa các trường dùng cho truy vấn.
4. Đánh dấu trường verified, unverified, derived hoặc missing; không làm mất provenance của dữ liệu.
5. Version hóa schema và hỗ trợ backward compatibility.
6. Validate kiểu, độ dài, enum và kích thước payload; reject field có thể làm thay đổi quyền nếu không được định nghĩa.
7. Ghi policy/verification version để giải thích quyết định tại thời điểm xảy ra.
8. Không đưa secret/token vào event; dùng reference tới secret manager/identity audit.

## 11. Kiến trúc thu thập và lưu trữ trace

Một kiến trúc tham khảo:

```mermaid
flowchart LR
    A["Repo app / CI A"] --> C["Event collector"]
    B["Repo pipeline / CI B"] --> C
    D["Registry / signer / KMS"] --> C
    E["Identity / approval service"] --> C
    F["Cloud / cluster control plane"] --> C
    C --> G["Schema validation and identity mapping"]
    G --> H["Append-only event store"]
    H --> I["Trace graph / query index"]
    I --> J["Audit and incident investigation"]
```

Các nguyên tắc triển khai:

- Producer gửi event qua authenticated channel như mTLS hoặc workload identity.
- Collector ghi receipt time, xác thực source, kiểm tra schema và giới hạn payload.
- Event store append-only; quyền append, query, export, retention và delete được tách biệt.
- Query index có thể tái tạo từ event store; index không phải bằng chứng gốc.
- Raw payload nhạy cảm được mã hóa và giới hạn quyền đọc.
- Audit truy vấn/export và thay đổi collector/schema cũng được gửi tới hệ thống độc lập.
- Giám sát event drop, queue backlog, source heartbeat, sequence gap và collector outage.
- Có retention, backup, restore và legal hold phù hợp với yêu cầu điều tra.

Nếu collector không thể xác minh source identity hoặc event schema, đưa record vào quarantine/dead-letter để xử lý; không tự gán trust. Với event quan trọng bị mất, đánh dấu trace incomplete.

## 12. Phát hiện trace bị đứt hoặc liên kết sai

Một chuỗi có vẻ đầy đủ vẫn có thể ghép nhầm nếu chỉ dựa vào tên. Cần phát hiện:

- Parent run không tồn tại hoặc thuộc repository/tenant khác.
- Child run không có handoff/request ID hợp lệ.
- Handoff ID được dùng cho nhiều side effect không idempotent.
- Source SHA trong run khác commit được approval.
- Artifact digest không khớp provenance hoặc registry audit.
- Signer identity không nằm trong trust policy.
- Approval record gắn với target/digest khác.
- Deployment runtime digest khác digest đã được duyệt.
- Event sequence bị thiếu, lặp hoặc xuất hiện sau khi source instance đã bị hủy.
- Provider timestamp/collector receipt time có độ lệch bất thường.
- Run bị retry nhưng trace ghi đè attempt cũ.
- Một repository/workflow name trùng nhưng native IDs khác.

Không tự nối các record thiếu parent chỉ vì chúng có timestamp gần nhau. Tạo trạng thái unresolved hoặc trace_incomplete, yêu cầu điều tra và giữ nguyên bằng chứng gốc.

## 13. Truy vấn trace để điều tra một release

Khi cần tái dựng release, bắt đầu từ artifact digest hoặc deployment ID rồi đi ngược:

1. Từ runtime/deployment record, lấy image/package digest thực tế.
2. Từ registry audit, lấy publisher identity, push event và package metadata.
3. Từ provenance, lấy build run, builder identity, source commit và materials.
4. Từ CI control plane, lấy repository/workflow/run/attempt, event và actor.
5. Từ source-control API, lấy PR, review, required checks và protected ref state.
6. Từ policy service, lấy gate results, policy version và exception.
7. Từ identity/secret audit, lấy role/session/lease và thời điểm cấp/thu hồi.
8. Từ approval service, lấy reviewer, target, digest và decision.
9. Nối các handoff ID và parent-child run references để tạo timeline/graph.
10. Đánh dấu các event thiếu, mâu thuẫn hoặc chỉ có nguồn từ host có thể bị compromise.

Nếu bắt đầu từ một commit, truy vấn tất cả build run tạo artifact từ commit đó, rồi tìm promotion/deploy của từng digest. Nếu bắt đầu từ identity bị lộ, truy vấn mọi session, signing request, registry push và deployment trong khoảng thời gian rủi ro.

## 14. Ví dụ handoff giữa hai nền tảng

Giả sử CI provider A build image từ repository ứng dụng; CI provider B nhận yêu cầu promotion và deploy. Handoff nên truyền reference có thể kiểm tra, không truyền lời khẳng định chung như “build thành công”.

```yaml
handoff:
  id: "handoff-52d1"
  trace_id: "trc-2026-00418"
  parent:
    provider: "ci-provider-a"
    tenant_id: "tenant-12"
    repository_id: "repo-98765"
    workflow_id: "build.yml"
    run_id: "run-48152"
    attempt: 1
  source:
    commit_sha: "<FULL_COMMIT_SHA>"
    ref: "refs/heads/main"
  artifact:
    registry: "registry.example"
    repository: "team/service"
    digest: "sha256:<DIGEST>"
    provenance_ref: "attestation://build/run-48152"
  requested_action: "promote-to-staging"
  target: "staging/service-a"
  expires_at: "2026-12-14T10:30:00Z"
```

Receiver ở provider B phải tự xác minh run A qua API hoặc signed attestation, kiểm tra repository/workflow/ref/commit, xác minh digest/provenance, kiểm tra target allowlist và approval, rồi tạo child run với link về handoff ID. Không tin requested_action hoặc target chỉ vì chúng nằm trong YAML. Receiver ánh xạ action/target sang policy được bảo vệ và trả lại child run ID cùng decision receipt.

Nếu provider B không thể truy vấn provider A, dùng attestation được ký bởi builder identity tin cậy và verifier policy độc lập. Không dùng một shared secret rộng để biến mọi request từ provider A thành hợp lệ.

## 15. Bảo vệ dữ liệu trace và quyền truy vấn

Trace có thể chứa thông tin về repository nội bộ, tên service, actor, cấu hình hạ tầng và lịch sử deployment. Bảo vệ trace như dữ liệu vận hành nhạy cảm:

- Tách quyền xem theo organization, repository, environment và incident role.
- Không hiển thị token, secret, private key hoặc authorization header.
- Pseudonymize actor nếu truy vấn thông thường không cần danh tính trực tiếp.
- Giới hạn export; ghi actor, query, time range và hash của export.
- Mã hóa event store và backup; quản lý key riêng.
- Thiết lập retention theo loại evidence và legal/incident policy.
- Giữ immutable record cho audit quan trọng; correction được ghi thành event mới.
- Không cho CI job có quyền sửa hoặc xóa trace đã gửi.

Không gom toàn bộ log thô vào một dashboard có quyền truy cập rộng. Query index nên chỉ hiển thị trường cần thiết; investigator được cấp quyền tạm thời để xem raw evidence khi có incident.

## 16. Kiểm thử khả năng truy vết và tình huống sự cố

Kiểm thử trace pipeline như một khả năng bảo mật:

- Repository A gọi workflow ở repository B; parent-child link có chính xác?
- CI provider A gửi handoff sang provider B; request ID và receipt có được lưu ở cả hai đầu?
- Run bị retry; attempt mới có tạo record riêng và giữ liên kết trace gốc?
- Artifact được copy sang registry khác; digest trước/sau có khớp?
- Tag bị di chuyển; trace vẫn xác định digest đã được duyệt?
- Approval bị thu hồi sau khi request tạo; receiver có kiểm tra lại trước side effect?
- Event bị gửi trùng hoặc replay; collector/receiver có chống duplicate?
- Event đến sai thứ tự; hệ thống có giữ source time, receipt time và causal link?
- Một producer ngừng gửi log; heartbeat/sequence gap có cảnh báo?
- Provider API không khả dụng; trace đánh dấu incomplete thay vì tự ghép theo tên?
- Identity/runner bị compromise; có thể tìm mọi artifact/sign/deploy event liên quan?
- Một artifact bị quarantine; trace có tìm được mọi consumer và deployment?

Định kỳ chạy truy vấn mẫu từ commit tới runtime digest và ngược lại. Đo tỷ lệ event có parent link, artifact digest, verified identity, policy decision và approval reference. Mọi gap trong chuỗi đặc quyền cần owner và thời hạn xử lý.

## 17. Audit và checklist truy vết xuyên nền tảng

Audit record cần trả lời ai, ở đâu, bằng identity nào, dùng source/artifact nào, theo policy nào và tạo side effect gì.

Checklist:

- **Stable IDs:** Repository/workflow/run/job/attempt có provider và tenant namespace?
- **Correlation:** Có trace ID, event ID, handoff ID và parent-child references?
- **Source:** Commit SHA, ref, event và dependency revisions có được xác minh?
- **Cross-platform:** Có mapping caller/receiver và native IDs ở cả hai provider?
- **Artifact:** Digest, provenance, signature, SBOM và registry audit có liên kết?
- **Identity:** OIDC/role/session/lease references được lưu mà không lưu secret?
- **Approval:** Reviewer, policy version, target và digest có được liên kết?
- **Time:** Source/provider/collector timestamps và sequence có được phân biệt?
- **Integrity:** Event source được xác thực; event store append-only; correction không ghi đè bản gốc?
- **Completeness:** Có heartbeat, sequence gap, orphan event và trace-incomplete detection?
- **Privacy:** Quyền truy vấn/export và retention có được kiểm soát?
- **Investigation:** Có thể truy từ deployment digest về source commit và từ commit tới mọi deployment?

Security gate cho publish/deploy nên từ chối nếu trace thiếu source identity, artifact digest, provenance, approval hoặc parent run reference bắt buộc. Với log/collector outage, đánh dấu evidence incomplete và yêu cầu xác minh độc lập; không coi việc thiếu event là bằng chứng hành động không xảy ra.

## Kết luận

Truy vết xuyên repository và CI platform cần một đồ thị sự kiện liên kết bằng ID ổn định, handoff/parent-child references, source commit, artifact digest, identity, policy và approval. Hãy giữ native IDs theo namespace, tạo correlation ID tại ranh giới tin cậy, xác minh metadata qua control plane, gắn provenance với đúng digest, phân biệt source time với receipt time và phát hiện trace gap. Khi mỗi pipeline ghi receipt cho handoff và receiver xác minh lại trước side effect, tổ chức có thể tái dựng đường đi từ thay đổi source đến artifact và runtime mà không phải đoán dựa trên tên hoặc timestamp.
