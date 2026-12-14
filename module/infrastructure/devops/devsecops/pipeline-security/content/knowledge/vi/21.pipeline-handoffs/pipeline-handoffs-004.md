# Kiểm tra sự kiện hoàn tất không đồng nghĩa tin toàn bộ đầu ra

Một pipeline có thể phát sự kiện `completed`, `success` hoặc `finished` để thông báo rằng workflow đã kết thúc. Sự kiện này hữu ích để điều phối bước tiếp theo, nhưng chỉ mô tả trạng thái thực thi mà nền tảng CI ghi nhận. Nó không chứng minh mã nguồn đáng tin, workflow được phép chạy, artifact không bị thay đổi, kết quả kiểm tra đầy đủ hoặc đầu ra an toàn để thực thi. Một workflow chạy thành công từ pull request không đáng tin vẫn có thể tạo binary độc hại; một job có thể bị cấu hình bỏ qua security gate rồi kết thúc với trạng thái thành công; một artifact có thể bị thay thế sau khi upload.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, pipeline nhận phải xem sự kiện hoàn tất là tín hiệu để bắt đầu xác minh. Trước khi dùng output, cần xác thực nguồn sự kiện, producer identity, repository/workflow/run/attempt, trigger và source revision; sau đó tải đúng artifact, kiểm tra digest, chữ ký, provenance, SBOM và security gate theo policy. Output do job tạo, kể cả JSON, dotenv, manifest hoặc report, cần được xem là dữ liệu chưa tin cậy cho đến khi được xác minh. Pipeline nhận phải đưa ra quyết định độc lập dựa trên bằng chứng và quyền của chính nó.

## 1. Sự kiện hoàn tất chứng minh điều gì?

Sự kiện hoàn tất thường cho biết một workflow hoặc pipeline đã kết thúc và nền tảng ghi nhận một conclusion. Nó không tự chứng minh chất lượng hay độ tin cậy của nội dung được tạo ra.

| Thông tin từ sự kiện | Có thể kết luận | Không thể kết luận chỉ từ thông tin đó |
|---|---|---|
| Run đã kết thúc | Orchestration đã chuyển sang trạng thái cuối | Mọi step bảo mật đã chạy và hoàn tất đúng |
| Conclusion là success | Điều kiện kết thúc theo nền tảng được xem là thành công | Source, workflow, runner hoặc artifact an toàn |
| Workflow có tên mong đợi | Event chứa tên workflow đó | Workflow ID, repository và revision đúng allowlist |
| Artifact được upload | Có một đối tượng được lưu trong kho | Nội dung thuộc đúng commit/run và chưa bị thay đổi |
| Job báo scan pass | Job phát ra kết quả pass | Scanner đã quét đủ phạm vi, dùng policy đúng hoặc không bị giả mạo |
| Event đến từ CI platform | Có một nguồn phát sự kiện | Payload không bị replay, nhầm project hoặc giả mạo qua đường tích hợp khác |

`completed` là trạng thái điều phối; `trusted` là kết luận bảo mật cần bằng chứng riêng. Không dùng một field `success: true` hoặc một webhook hoàn tất làm điều kiện duy nhất để ký, promote hay deploy.

## 2. Phân biệt trạng thái run, trạng thái job và kết quả policy

Các nền tảng CI có cách biểu diễn trạng thái khác nhau. Một workflow có thể hoàn tất thành công dù một job không bắt buộc bị bỏ qua, một step được đánh dấu continue-on-error hoặc một security check không nằm trong dependency graph.

Pipeline nhận cần xác định rõ:

- **Run status:** workflow đã queued, in progress, completed, canceled hay timed out.
- **Run conclusion:** success, failure, canceled, neutral, skipped hoặc trạng thái tương đương theo nền tảng.
- **Job/step status:** từng job bắt buộc có thực sự chạy và kết thúc đúng không.
- **Required checks:** các kiểm tra bảo mật cần thiết có mặt và được policy đánh giá không.
- **Policy decision:** bộ điều khiển bảo mật kết luận allow, block, exception-approved hay incomplete.
- **Artifact state:** output đã được tạo, upload, xác minh và gắn với digest nào.

Không suy luận rằng run success đồng nghĩa mọi job đều pass. Kiểm tra danh sách job/step bắt buộc, dependency condition, skipped job, retry và trạng thái scanner. Nếu một kiểm tra bắt buộc không chạy hoặc không có bằng chứng, kết quả nên là incomplete/indeterminate theo policy.

## 3. Xác thực nguồn phát sự kiện

Sự kiện hoàn tất có thể đến từ webhook, event bus, CI API, queue hoặc workflow trigger. Pipeline nhận cần xác minh nguồn và tính toàn vẹn của event trước khi dùng các trường bên trong.

- Xác minh chữ ký webhook hoặc cơ chế xác thực chính thức của nền tảng.
- Kiểm tra issuer, audience, tenant/organization và project/repository.
- Xác minh event type và schema version được hỗ trợ.
- Kiểm tra timestamp, expiry và request/event ID.
- Dùng nonce hoặc cơ chế idempotency để ngăn replay khi event có thể gây tác động.
- Không tin `repository`, `workflow_name`, `actor` hoặc `conclusion` do một nguồn không xác thực tự khai.
- Đối chiếu event với API/control plane của CI khi cần xác nhận run thật và trạng thái cuối.
- Từ chối event sai chữ ký, quá hạn, thiếu trường quan trọng hoặc không khớp project được phép.

Không ghi webhook secret hoặc bearer token vào log. Nếu nền tảng cung cấp event delivery ID và request ID, lưu chúng để điều tra duplicate delivery và retry.

## 4. Xác minh producer run, workflow và revision

Sau khi xác thực event, xác minh chính xác workflow đã tạo output. Tên workflow hoặc branch name không đủ vì có thể trùng, thay đổi hoặc bị giả mạo trong payload.

Các trường cần kiểm tra:

- CI platform, organization/project và repository ID.
- Workflow/pipeline ID, workflow path và revision của định nghĩa workflow.
- Run ID, attempt, job ID và producer step tạo output.
- Trigger type: push, pull request, schedule, dispatch, tag hoặc event khác.
- Head repository, head branch/ref và source commit SHA đầy đủ.
- Với pull request: head SHA, base SHA, merge SHA và nguồn fork nếu có.
- Protected branch/tag status, review/required checks và caller trust policy.
- Run conclusion và trạng thái của từng job/step bắt buộc.

Một workflow có tên `release` chạy từ fork hoặc branch không được bảo vệ không tự động trở thành producer phát hành hợp lệ. Một run success cũng không hợp lệ nếu workflow revision khác với phiên bản đã phê duyệt hoặc trigger không nằm trong allowlist.

## 5. Kiểm tra run ID và attempt chính xác

Một workflow có thể được chạy lại nhiều lần. Run ID, attempt và job ID cần được liên kết với artifact cụ thể.

- Lấy run ID từ event đã xác thực, không tìm run mới nhất theo branch.
- Xác minh attempt cụ thể đã tạo artifact.
- Không dùng artifact từ attempt thất bại, canceled hoặc không được chọn.
- Ghi quan hệ giữa run gốc và các attempt được retry.
- Nếu attempt mới tạo output khác, tạo event/manifest mới thay vì ghi đè kết quả cũ.
- Khi có nhiều job hoặc matrix target, xác định job/target nào tạo từng artifact.
- Không gộp output từ nhiều run nếu chưa có manifest và policy cho phép.

Nếu event bị gửi lại, consumer cần idempotency key hoặc trạng thái đã xử lý để tránh chạy deploy hai lần. Nếu cùng một event ID nhưng payload khác nhau, từ chối và điều tra.

## 6. Xác minh source revision và nguồn kích hoạt

Artifact chỉ có thể được đánh giá trong ngữ cảnh source đã tạo ra nó. Pipeline nhận phải so sánh commit SHA của producer với revision được downstream yêu cầu.

- Dùng commit SHA đầy đủ, không chỉ branch hoặc tag.
- Xác minh tag release trỏ đến commit đã được duyệt.
- Với pull request, phân biệt head commit và merge commit thực tế được build.
- Kiểm tra head repository có phải fork không và trust level của contributor.
- Xác minh workflow file/reusable workflow revision độc lập với source revision.
- Kiểm tra thay đổi workflow có được review theo code owner/policy không.
- Xác minh source commit trong provenance trùng với event và release record.

Một event hoàn tất có thể mô tả run hợp lệ nhưng source đã thay đổi sau thời điểm đó. Downstream phải dùng revision bất biến được event xác định, không checkout lại branch hiện tại rồi giả định đó là mã đã build.

## 7. Kiểm tra các job bắt buộc và điều kiện bỏ qua

Một pipeline có thể có job bảo mật nhưng cấu hình dependency hoặc condition khiến job không chạy. Vì vậy, consumer cần kiểm tra policy graph và kết quả của từng kiểm soát bắt buộc.

Các tình huống cần phát hiện:

- SAST/SCA/secret scan bị skipped do điều kiện branch hoặc event không dự kiến.
- Security job bị `continue-on-error` hoặc được cấu hình không chặn release.
- Required check bị đổi tên, xóa hoặc thay bằng job không thực hiện kiểm tra tương đương.
- Job scan chạy trên commit khác với commit build.
- Báo cáo scan cũ được tái sử dụng cho source/artifact mới.
- Workflow success do job cuối cùng thành công dù job quan trọng bị bỏ qua.
- Một matrix target hoặc platform bị thiếu trong kết quả tổng hợp.
- Scanner timeout, thiếu quyền hoặc không đọc được source nhưng pipeline vẫn phát event hoàn tất.

Policy nên liệt kê required jobs/checks theo ID hoặc định danh ổn định, không chỉ tên hiển thị. Lưu phiên bản policy và graph workflow đã đánh giá để có thể tái dựng quyết định.

## 8. Output và artifact là dữ liệu chưa tin cậy

Output do workflow tạo có thể bị ảnh hưởng bởi source code, build script, dependency, plugin hoặc runner. Một file manifest có cú pháp hợp lệ vẫn có thể chỉ đến image sai; một dotenv report có thể ghi đè biến; một archive có thể chứa script hoặc symlink độc hại.

Trước khi sử dụng:

- Tải artifact từ đúng repository, workflow, run ID, attempt và artifact ID.
- Xác minh artifact thuộc producer job được phép.
- Tính lại digest và so sánh với handoff manifest/provenance.
- Kiểm tra chữ ký và attestation theo trust root độc lập.
- Validate schema, loại file, kích thước và số lượng thành phần.
- Giải nén trong sandbox; chống path traversal, symlink escape và archive bomb.
- Không thực thi script, binary hoặc plugin chỉ vì nó đến từ run success.
- Không dùng output để chọn role, cluster, namespace hoặc deploy command nếu chưa authorize.
- Giữ output gốc và digest để điều tra khi có mismatch.

Nếu output được sinh từ mã PR/fork, coi nó là dữ liệu không tin cậy ngay cả khi consumer chạy trong workflow protected. Không chạy file thực thi từ artifact trong job có secret hoặc quyền deploy.

## 9. Xác minh digest, chữ ký và provenance

Một artifact được lấy từ đúng run vẫn có thể bị thay đổi trong registry, cache hoặc quá trình truyền. Digest giúp xác định nội dung; chữ ký và provenance giúp xác định ai tạo và theo quy trình nào.

Quy trình xác minh:

1. Xác định artifact ID và vị trí lưu theo event đã xác thực.
2. Tải đúng artifact từ run/attempt đã xác minh.
3. Tính digest của nội dung nhận được.
4. So sánh digest với event/manifest và metadata registry.
5. Xác minh chữ ký bằng trust root được quản trị độc lập.
6. Kiểm tra provenance subject digest, source repository/commit, workflow revision và builder identity.
7. Kiểm tra SBOM, scan result và policy decision tham chiếu cùng digest.
8. Từ chối nếu chữ ký sai, provenance thiếu hoặc subject không khớp.

Không lấy public key hoặc trust root từ chính artifact không tin cậy. Nếu artifact được copy hoặc đóng gói lại, lưu digest nguồn và digest đích cùng bằng chứng biến đổi.

## 10. Đánh giá provenance và builder identity

Provenance cần chỉ ra artifact được tạo bởi builder nào, từ source/material nào và theo workflow nào. Consumer nên kiểm tra claims theo policy chứ không chỉ xác minh chữ ký kỹ thuật.

Các claim quan trọng:

- Subject digest trùng artifact vừa tải.
- Source repository và commit nằm trong allowlist.
- Workflow identity/path và revision được phê duyệt.
- Builder identity/issuer thuộc nền tảng tin cậy.
- Run ID/attempt khớp event và producer record.
- Materials/dependencies được mô tả hoặc liên kết với SBOM.
- Build parameters và môi trường phù hợp policy.
- Attestation được tạo trong thời gian hợp lý và không bị thu hồi.

Chữ ký hợp lệ chỉ chứng minh signer tương ứng với key/trust policy. Nếu signer identity quá rộng hoặc builder bị compromise, artifact vẫn có thể không an toàn. Cần ràng buộc identity và source claims với trust policy.

## 11. Kiểm tra kết quả scanner và security gate độc lập

Không tin một output `security_passed=true` do producer tự tạo nếu không có bằng chứng xác thực. Consumer nên truy xuất hoặc xác minh kết quả gate theo record có định danh bất biến.

- Scanner/version và rule pack đã dùng.
- Commit hoặc artifact digest được quét.
- Phạm vi quét và các job/check bắt buộc.
- Finding, triage, suppression và exception có thời hạn.
- Kết quả passed/failed/incomplete.
- Policy ID/revision, threshold và thời điểm đánh giá.
- Run ID/attempt và identity của scanner/builder.

Nếu downstream policy yêu cầu scan mới, chạy lại scanner trên artifact digest đã nhận. Không tái sử dụng báo cáo từ commit hoặc digest khác. Nếu scanner không chạy hoặc report không truy xuất được, trạng thái là incomplete thay vì pass.

## 12. Bảo vệ workflow nhận sự kiện hoàn tất

Workflow downstream có thể chạy trong context tin cậy hơn workflow nguồn. Đây là điểm thường tạo rủi ro khi workflow nhận có secret hoặc quyền ghi.

- Không checkout và thực thi mã từ pull request/fork trong job có secret production.
- Không truyền token của workflow nguồn sang workflow nhận.
- Cấp identity mới qua OIDC/secret manager sau khi xác minh event và source.
- Giới hạn permission ở mức read-only cho bước tải/kiểm tra artifact.
- Tách job xác minh dữ liệu khỏi job ký/publish/deploy.
- Dùng runner tạm thời cho xử lý artifact chưa tin cậy.
- Không cho output từ workflow nguồn điều khiển shell hoặc chọn credential.
- Bảo vệ workflow definition của consumer bằng review, pinning và code owner.

Với GitHub Actions `workflow_run`, workflow nhận có thể có quyền và secret của repository đích. Cần coi artifact từ workflow nguồn là untrusted, xác minh `workflow_id`, repository, event, head SHA, conclusion và run ID; không chạy script được đóng gói trong artifact trước khi kiểm tra.

## 13. Các lưu ý theo nền tảng CI

### GitHub Actions

- `workflow_run` phát sinh khi workflow nguồn hoàn tất; consumer cần xác minh workflow ID, repository, event, head repository/ref/SHA, conclusion và run ID.
- Dùng run ID cụ thể để tải artifact; không truy vấn artifact mới nhất theo tên.
- Phân biệt `workflow_run` với `workflow_call`: reusable workflow chia sẻ execution context theo semantics riêng, còn workflow nhận từ `workflow_run` là một run khác.
- Hạn chế `permissions` của workflow nhận; không cấp `contents: write`, `actions: write` hoặc `id-token: write` nếu không cần.
- Không thực thi script hoặc binary từ artifact của workflow PR/fork.
- Nếu cần upload report, validate dữ liệu rồi mới gửi bằng token có scope hẹp.

### GitLab CI

- Pipeline completion webhook hoặc downstream trigger cần được xác thực và đối chiếu project ID, pipeline ID, source, ref, SHA và status qua API/control plane.
- Không tin chỉ các biến được forward từ upstream hoặc dotenv report.
- Xác minh job/artifact cần thiết đã hoàn tất và artifact gắn với đúng pipeline/job.
- Giới hạn `CI_JOB_TOKEN` và quyền cross-project; không cấp token rộng cho mọi downstream.
- Kiểm tra merge request pipeline và protected ref trước khi cho phép deploy.

### Jenkins

- `post { success }` hoặc downstream `build` step chỉ mô tả kết quả của job theo cấu hình Jenkins.
- Kiểm tra build number, job path, SCM revision, parameters và artifact fingerprint/digest.
- Không dùng parameter hoặc environment do upstream truyền làm bằng chứng duy nhất.
- Xác minh quyền `Job/Build`, credential binding và folder/job ownership.
- Lưu quan hệ upstream/downstream build number và artifact fingerprint.

Tên trường/API thay đổi theo phiên bản nền tảng. Dùng API chính thức và xác minh semantics thực tế trước khi triển khai policy.

## 14. Ngăn replay và xử lý sự kiện đến trễ

Webhook hoặc event queue có thể gửi lại một event khi retry, timeout hoặc consumer không xác nhận kịp. Một event hợp lệ bị replay có thể gây deploy lặp hoặc dùng lại approval cũ.

- Dùng event delivery ID/request ID duy nhất và lưu trạng thái đã xử lý.
- Ràng buộc event với run ID, attempt, source SHA, artifact digest và target.
- Kiểm tra timestamp/expiry và chữ ký.
- Dùng idempotency key cho promotion/deployment.
- Không dùng lại approval nếu digest hoặc environment thay đổi.
- Xử lý event đến trễ bằng cách kiểm tra trạng thái hiện tại và release record; không tự chuyển sang artifact mới nhất.
- Nếu event cũ bị superseded bởi run mới, giữ record cũ nhưng không tự động dùng output mới thay thế.
- Phát hiện cùng event ID được gửi với payload khác nhau.

Consumer cần xử lý trạng thái cuối có tính nhất quán. Nếu API trả trạng thái đang chạy trong khi event nói completed, hoặc dữ liệu run không đồng bộ, chờ/đánh giá lại theo policy thay vì tiếp tục với dữ liệu chưa ổn định.

## 15. Race condition giữa completion event và artifact availability

Một số nền tảng phát event hoàn tất gần thời điểm artifact được lưu hoặc metadata được cập nhật. Consumer có thể nhận event trước khi artifact có thể tải hoặc provenance được publish.

- Xác minh run đã thực sự ở trạng thái cuối qua API.
- Kiểm tra artifact ID xuất hiện trong danh sách của đúng run/attempt.
- Xác minh upload hoàn tất và digest/metadata đã sẵn sàng.
- Nếu dữ liệu chưa sẵn sàng, retry có giới hạn và backoff; không dùng artifact khác làm fallback.
- Đặt timeout tổng thể và ghi trạng thái incomplete nếu hết thời hạn.
- Chỉ phát event handoff sau khi producer hoàn tất upload và tạo manifest/attestation theo thứ tự đã định.
- Dùng manifest có version và digest để tránh consumer đọc tập artifact chưa đầy đủ.

Retry tải artifact không được làm mất liên kết với run nguồn. Mỗi lần retry cần giữ cùng event/run/artifact ID và log correlation ID.

## 16. Xử lý mismatch và kết quả không đủ bằng chứng

Pipeline nhận phải có hành vi rõ ràng khi dữ liệu mâu thuẫn hoặc thiếu.

| Tình huống | Hành động an toàn |
|---|---|
| Event signature không hợp lệ | Từ chối event, ghi audit và điều tra nguồn |
| Repository/workflow không nằm allowlist | Từ chối handoff |
| Run chưa completed hoặc conclusion không đạt | Không tải/không dùng output cho phát hành |
| Required job bị skipped | Đánh dấu incomplete hoặc block theo policy |
| Source SHA không khớp release record | Từ chối artifact và yêu cầu đánh giá lại |
| Artifact không thuộc run/attempt | Cách ly và điều tra |
| Digest không khớp | Dừng pipeline, giữ bằng chứng và kiểm tra registry/transport |
| Provenance/chữ ký thiếu hoặc sai | Không promote/deploy |
| Scan report thiếu hoặc stale | Chạy lại scan hoặc block theo policy |
| Event bị replay | Trả kết quả idempotent hoặc từ chối tác động lặp |
| Artifact chưa sẵn sàng | Retry có giới hạn trên cùng artifact ID; không fallback |
| Output schema không hợp lệ | Từ chối trước khi parse hoặc thực thi |

Không tự sửa dữ liệu hoặc chọn một output “gần đúng” để pipeline tiếp tục. Nếu cần ngoại lệ khẩn cấp, yêu cầu phê duyệt gắn với digest, target, lý do, thời hạn và biện pháp bù.

## 17. Ví dụ decision record cho completion event

JSON sau minh họa record để consumer chứng minh event đã được xác minh trước khi sử dụng artifact. Đây không phải schema bắt buộc của một CI platform:

```json
{
  "event_id": "<delivery-id>",
  "event_type": "workflow.completed",
  "received_at": "<UTC-timestamp>",
  "producer": {
    "platform": "ci.example.invalid",
    "repository_id": "<repository-id>",
    "workflow_id": "<workflow-id>",
    "workflow_revision": "<workflow-commit-sha>",
    "run_id": "<run-id>",
    "attempt": 1,
    "conclusion": "success"
  },
  "source": {
    "commit": "<full-source-sha>",
    "ref": "refs/heads/main",
    "trigger": "push"
  },
  "artifact": {
    "artifact_id": "<artifact-id>",
    "digest": "sha256:<artifact-digest>"
  },
  "verification": {
    "required_jobs_complete": true,
    "provenance_verified": true,
    "scan_policy_revision": "<policy-revision>",
    "decision": "allow"
  },
  "consumer": {
    "workflow_run_id": "<consumer-run-id>",
    "identity": "<verified-workload-identity>"
  }
}
```

Các trường boolean trong record là kết quả của bước xác minh, không phải dữ liệu được tin chỉ vì producer gửi. Consumer phải lưu reference và digest của bằng chứng hỗ trợ từng kết luận. Không đưa token, secret hoặc raw environment vào record.

## 18. Ví dụ luồng xác minh trước khi dùng output

```mermaid
flowchart TD
    A[Receive completion event] --> B[Verify event signature, issuer and freshness]
    B --> C[Fetch producer run from CI control plane]
    C --> D[Check repository, workflow, revision, trigger and attempt]
    D --> E[Verify required jobs and policy result]
    E --> F[Download artifact by exact run and artifact ID]
    F --> G[Validate schema, digest, signature and provenance]
    G --> H{All trust checks pass?}
    H -->|No| I[Reject/quarantine and preserve evidence]
    H -->|Yes| J[Consumer applies its own authorization and policy]
    J --> K[Use exact verified output]
    K --> L[Record consumer decision and deployment linkage]
```

Consumer authorization vẫn cần được thực hiện sau khi xác minh producer. Artifact hợp lệ không tự cấp quyền deploy; pipeline nhận phải kiểm tra caller, environment, approval và quyền identity của chính nó.

## 19. Checklist kiểm tra completion event và output

- [ ] Event signature/issuer/audience/schema được xác minh.
- [ ] Event ID, timestamp, expiry và replay/idempotency được kiểm tra.
- [ ] Repository/project ID và workflow ID/path thuộc allowlist.
- [ ] Workflow revision và source commit SHA được ghi và xác minh.
- [ ] Run ID, attempt, job ID và trigger khớp event/control plane.
- [ ] Run conclusion và từng required job/check được kiểm tra riêng.
- [ ] Skipped, canceled, continue-on-error và incomplete scan được xử lý theo policy.
- [ ] Artifact được tải theo run/attempt/artifact ID cụ thể, không theo `latest`.
- [ ] Digest được tính lại; chữ ký/provenance subject khớp nội dung.
- [ ] SBOM, scan report và gate decision tham chiếu đúng digest/revision.
- [ ] Output/manifest/dotenv được validate schema và coi là untrusted trước xác minh.
- [ ] Không thực thi script/binary từ PR/fork trong job có secret hoặc quyền deploy.
- [ ] Consumer dùng identity riêng và thực hiện authorization độc lập.
- [ ] Race condition/artifact availability có retry giới hạn trên cùng artifact ID.
- [ ] Mismatch hoặc thiếu bằng chứng dẫn đến reject/incomplete, không fallback.
- [ ] Audit record liên kết event, producer run, artifact digest, consumer run và deployment.

## 20. Hồ sơ cần lưu để kiểm toán

Với mỗi completion event và lần sử dụng output, lưu:

1. **Event:** event/delivery ID, loại event, chữ ký/issuer, thời điểm nhận, timestamp nguồn, schema version và correlation ID.
2. **Producer:** platform, repository/project ID, workflow ID/revision, run ID, attempt, job, trigger, ref và conclusion.
3. **Source:** commit SHA, PR/head/base/merge SHA nếu có, fork status, protected ref và review evidence.
4. **Required checks:** job/step ID, status/conclusion, scanner version, policy revision, skipped/incomplete reason và result.
5. **Artifact:** artifact ID, repository, digest tính lại, thời điểm upload, manifest và retention.
6. **Trust evidence:** signature, provenance, builder identity, SBOM, scan report và digest của từng bằng chứng.
7. **Consumer:** consumer workflow/run/attempt, identity, authorization decision, input validation và output sử dụng.
8. **Response:** reject/quarantine, retry, mismatch, exception, approver và hành động khắc phục.
9. **Deployment:** release ID, environment, approved digest, deployment ID và runtime digest.
10. **Integrity/retention:** nơi lưu, quyền truy cập, audit log, hold, thời hạn và sự kiện xóa.

Rà soát lại khi thay event trigger, CI platform, artifact API, workflow dependency hoặc policy phát hành. Sự kiện hoàn tất chỉ nên khởi động bước xác minh tiếp theo. Chỉ sử dụng output sau khi đã chứng minh nguồn, lần chạy, revision, digest, provenance và điều kiện policy phù hợp; pipeline nhận vẫn phải tự quyết định quyền và hành động được phép.
