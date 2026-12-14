# Lưu lý do quyết định và bằng chứng liên quan đến đúng lần chạy

Một security gate có thể chặn hoặc cho phép merge, publish, promote hay deploy. Khi cần giải thích vì sao pipeline đã cho phép một artifact đi tiếp, chỉ lưu trạng thái `passed` là chưa đủ. Nhóm cần biết chính xác lần chạy nào đã đánh giá, mã nguồn và artifact nào được xét, policy phiên bản nào được áp dụng, những bằng chứng nào đã được đọc, ai hoặc workload nào đưa ra quyết định, và có ngoại lệ hay phê duyệt nào liên quan.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, mỗi quyết định gate phải được ghi thành một hồ sơ có thể truy vết đến đúng workflow run và attempt, revision nguồn, artifact digest và môi trường. Hồ sơ cần lưu cả kết quả lẫn lý do, dữ liệu đầu vào, policy, danh tính và thời điểm. Khi có retry, thay đổi policy hoặc cập nhật artifact, phải phân biệt rõ các lần đánh giá. Mục tiêu là để người kiểm toán hoặc nhóm ứng phó sự cố có thể tái dựng quyết định dựa trên bằng chứng, thay vì suy đoán từ trạng thái hiện tại của dashboard.

## 1. Vì sao trạng thái pass/fail không đủ?

Trạng thái tổng hợp cho biết kết quả cuối cùng nhưng thường bỏ qua ngữ cảnh quyết định. Hai lần chạy có thể cùng `passed` nhưng được tạo từ commit, artifact, policy hoặc bằng chứng khác nhau. Một lần chạy `failed` cũng có thể thất bại do finding vượt ngưỡng, scanner không hoạt động, thiếu attestation hoặc lỗi kết nối.

Nếu chỉ lưu trạng thái, tổ chức khó trả lời các câu hỏi:

- Lần chạy nào đã đánh giá artifact đang được triển khai?
- Workflow thực thi có đúng revision đã được review không?
- Gate đã dùng policy và rule set phiên bản nào?
- Scanner đã quét đầy đủ hay chỉ trả về một phần kết quả?
- Finding nào làm gate fail, hoặc vì sao finding được chấp nhận?
- Có ai bypass gate, phê duyệt ngoại lệ hoặc thay đổi policy không?
- Bằng chứng được dùng khi quyết định còn nguyên vẹn và có thể xác minh không?
- Artifact có thay đổi sau khi gate pass không?

Một quyết định chỉ đáng tin khi kết quả gắn với đúng đối tượng được đánh giá và dữ liệu hỗ trợ quyết định vẫn có thể truy cập, kiểm tra sau này.

## 2. Xác định danh tính chính xác của lần chạy

Không dùng tên workflow hoặc số run đơn lẻ làm định danh đầy đủ. Pipeline có thể chạy nhiều lần cho cùng commit, retry một job, chạy lại sau khi thay đổi tham số hoặc thực thi workflow khác nhau trong cùng repository.

Hồ sơ cần liên kết tối thiểu:

- Nền tảng CI, tổ chức/project và repository.
- Workflow/pipeline ID, đường dẫn định nghĩa và revision của file workflow.
- Workflow run ID, attempt, job ID và step/gate ID.
- Trigger: pull request, push, tag, schedule, dispatch hoặc sự kiện khác.
- Commit SHA đầy đủ được checkout; với pull request cần phân biệt head commit và merge commit.
- Nhánh/tag, pull request ID và trạng thái review nếu có liên quan.
- Thời điểm bắt đầu, kết thúc và timezone chuẩn, ưu tiên UTC.
- Kết quả và trạng thái hoàn tất của từng job phụ thuộc vào gate.

Run ID cần được ghép với nền tảng và repository vì cùng một giá trị có thể xuất hiện ở nhiều project. Attempt cũng cần được lưu: lần retry có thể dùng runner, cache, dependency hoặc trạng thái bên ngoài khác lần chạy đầu.

## 3. Gắn quyết định với artifact và môi trường cụ thể

Gate có thể đánh giá source trước khi build, artifact sau build hoặc cấu hình trước khi deploy. Hồ sơ phải cho biết gate đã đánh giá đối tượng nào.

Đối với source:

- Repository và commit SHA.
- Pull request/review reference và trạng thái working tree.
- Submodule, dependency hoặc source bổ sung có ảnh hưởng đến kết quả.

Đối với artifact:

- Tên, loại, version và registry repository.
- Digest bất biến của image/package/binary được xét.
- SBOM, provenance, chữ ký và attestation tham chiếu đúng digest.
- Quan hệ giữa artifact được scan, artifact được publish và artifact được deploy.

Đối với triển khai:

- Environment ID, cluster/project/account/namespace hoặc target tương ứng.
- Digest artifact và revision cấu hình được triển khai.
- Workflow deploy, danh tính deployer và approval liên quan.
- Kết quả rollout, health check hoặc trạng thái thực tế nếu gate dựa vào các dữ liệu này.

Không chỉ ghi tag như `stable` hoặc `production`. Tag có thể thay đổi; quyết định phải liên kết với digest cụ thể. Nếu artifact đổi sau khi gate pass, quyết định cũ không tự động áp dụng cho nội dung mới.

## 4. Ghi rõ policy và cấu hình đã được áp dụng

Kết quả gate phụ thuộc vào policy. Nếu policy thay đổi sau lần chạy, chỉ lưu tên policy hiện tại sẽ không giúp tái dựng quyết định cũ.

Lưu các thông tin:

- Policy ID và phiên bản hoặc commit SHA của policy-as-code.
- Rule set, threshold, severity mapping và điều kiện bắt buộc.
- Phiên bản scanner, plugin, rule pack và cấu hình scan.
- Các nguồn dữ liệu được policy tham chiếu, ví dụ vulnerability database hoặc allowlist.
- Tham số gate và lựa chọn môi trường có ảnh hưởng đến quyết định.
- Ngoại lệ, suppression, baseline hoặc override được áp dụng tại thời điểm đánh giá.
- Thời điểm policy có hiệu lực và người/nhóm phê duyệt thay đổi policy.

Nếu policy được lấy từ một repository hoặc dịch vụ riêng, lưu revision bất biến hoặc digest nội dung policy. Tránh chỉ lưu tên nhánh như `main`, vì nội dung có thể thay đổi sau khi run hoàn tất.

## 5. Lưu bằng chứng đầu vào của quyết định

Hồ sơ cần chứa đủ thông tin để hiểu gate đã dựa vào điều gì. Không nhất thiết phải nhúng mọi tệp lớn vào một record; có thể lưu tham chiếu bất biến đến báo cáo hoặc kho bằng chứng, nhưng tham chiếu phải còn truy cập được trong thời hạn lưu.

Ví dụ bằng chứng theo loại gate:

| Loại gate | Bằng chứng cần liên kết |
|---|---|
| SAST | Báo cáo SARIF, scanner/rule version, phạm vi file, finding và trạng thái triage |
| SCA | SBOM, dependency tree, advisory snapshot, package/version và kết quả policy |
| Secret scanning | Finding ID, loại secret đã khử giá trị, vị trí, trạng thái thu hồi và kết quả rescan |
| IaC/policy | Plan hoặc manifest được đánh giá, policy version, resource và violation |
| Container/image | Image digest, SBOM, scan report, base image và kết quả xác minh chữ ký |
| Provenance | Attestation, subject digest, builder identity, source/materials và chữ ký |
| Deploy approval | Deployment request, environment, approver, ticket và digest được triển khai |

Lưu digest của từng báo cáo hoặc tệp bằng chứng để phát hiện thay đổi. Nếu báo cáo chứa source code, secret hoặc chi tiết lỗ hổng nhạy cảm, đặt quyền đọc và retention phù hợp. Hồ sơ quyết định không được sao chép giá trị secret vào phần giải thích.

## 6. Phân biệt kết quả, lý do và trạng thái thực thi

Một gate nên phân biệt ít nhất ba trạng thái thực thi:

- **Passed:** mọi kiểm tra bắt buộc đã chạy thành công và điều kiện policy được đáp ứng.
- **Failed:** có điều kiện policy không đạt hoặc có rủi ro vượt ngưỡng đã xác định.
- **Incomplete/Indeterminate:** không đủ dữ liệu để quyết định, ví dụ scanner timeout, thiếu quyền, report không tải được hoặc phạm vi scan không đầy đủ.

Sau đó ghi quyết định nghiệp vụ tương ứng: allow, block, allow with approved exception hoặc cần review thủ công. Không gộp `incomplete` vào `passed`. Nếu tổ chức chọn fail-open cho một loại lỗi vận hành cụ thể, phải ghi policy, lý do, phạm vi và approver; không để hành vi đó diễn ra ngầm.

Lý do cần cụ thể. Ví dụ: “pass vì không có finding Critical/High mới trong phạm vi source đã quét và tất cả job bắt buộc hoàn tất” hữu ích hơn “security passed”. Với kết quả fail, chỉ rõ finding/policy rule nào làm gate thất bại và bước tiếp theo cần thực hiện.

## 7. Ghi nhận người hoặc workload đưa ra quyết định

CI có thể tự động đánh giá, nhưng vẫn cần xác định danh tính đã thực hiện hành động. Phân biệt danh tính builder, scanner, policy evaluator, người phê duyệt và người bypass.

Lưu:

- Workload identity/service account, issuer và audience khi dùng OIDC/federation.
- Repository, workflow, job và environment mà identity được phép đại diện.
- Người phê duyệt hoặc người thực hiện thao tác thủ công, theo ID nội bộ phù hợp.
- Vai trò và phạm vi thẩm quyền tại thời điểm quyết định.
- Nguồn xác thực và request/correlation ID liên quan.
- Thời điểm và hành động cụ thể: approve, reject, override, suppress, retry hoặc change policy.

Không chỉ ghi tên hiển thị vì tên có thể thay đổi hoặc trùng nhau. Dùng định danh ổn định của nền tảng và giữ dữ liệu cá nhân ở mức tối thiểu cần thiết cho kiểm toán.

## 8. Lưu lý do phê duyệt và ngoại lệ

Khi gate không đạt nhưng vẫn cần cho phép phát hành, quyết định phải được quản lý như một ngoại lệ có kiểm soát. Không dùng comment tự do hoặc nhãn “approved” không có ngữ cảnh.

Một hồ sơ ngoại lệ cần có:

- Gate/finding/policy rule cụ thể và artifact/source/environment bị ảnh hưởng.
- Lý do nghiệp vụ và lý do kỹ thuật không thể sửa trước thời điểm phát hành.
- Mức rủi ro còn lại, khả năng khai thác và tác động.
- Biện pháp giảm thiểu, ví dụ giới hạn exposure, tắt chức năng, thu hẹp quyền hoặc tăng giám sát.
- Người yêu cầu, người phê duyệt và căn cứ thẩm quyền.
- Thời điểm phê duyệt, ngày hết hạn và lịch đánh giá lại.
- Điều kiện thu hồi sớm, như exploit mới, thay đổi môi trường hoặc xuất hiện bản vá.
- Ticket/incident/change request liên quan.

Người yêu cầu ngoại lệ không nên tự phê duyệt rủi ro của chính mình nếu policy yêu cầu tách nhiệm vụ. Ngoại lệ phải gắn với đúng digest hoặc revision; không tự động áp dụng cho artifact mới được build từ cùng tag.

## 9. Quản lý bypass và thao tác thủ công

Bypass có thể cần thiết trong sự cố vận hành hoặc tình huống khẩn cấp, nhưng là một hành động đặc quyền. Ghi lại cả lần bypass thành công lẫn lần thử thất bại.

- Gate nào bị bypass và điều kiện nào bị bỏ qua?
- Ai thực hiện, bằng danh tính nào và dựa trên approval nào?
- Lý do, incident/change ticket và phạm vi áp dụng?
- Artifact digest, commit, run ID/attempt và môi trường nào được tác động?
- Thời điểm bắt đầu/kết thúc và hạn hiệu lực?
- Biện pháp bù và kế hoạch chạy lại kiểm tra?
- Ai review sau sự kiện và khi nào?

Không cho phép một biến môi trường hoặc input tùy ý tắt gate mà không tạo audit event. Quyền bypass nên tách khỏi quyền sửa code và quyền deploy thông thường; cần alert khi sử dụng và rà soát định kỳ các bypass lặp lại.

## 10. Đảm bảo bằng chứng không bị thay đổi

Một record quyết định có thể bị mất giá trị nếu người có quyền publish artifact cũng có thể sửa báo cáo, policy snapshot hoặc audit log sau đó.

Các kiểm soát nên có:

- Lưu record ở hệ thống có audit và quyền ghi hạn chế.
- Gắn digest cho báo cáo, policy snapshot và artifact được tham chiếu.
- Dùng chữ ký/attestation cho bằng chứng quan trọng khi nền tảng hỗ trợ.
- Tách quyền tạo, đọc, sửa, xóa và quản trị retention.
- Lưu bản sao audit ở hệ thống độc lập với runner và registry thông thường.
- Bật immutable storage/retention lock cho hồ sơ phát hành hoặc sự cố quan trọng khi phù hợp.
- Đồng bộ thời gian và ghi timestamp theo UTC; giữ nguồn thời gian đáng tin cậy.
- Theo dõi việc sửa/xóa metadata, thay đổi policy và thay đổi quyền truy cập.

Không chỉnh sửa record lịch sử để phản ánh policy mới hoặc kết quả scan mới. Nếu cần đánh giá lại, tạo một record mới và liên kết nó với quyết định cũ bằng quan hệ supersedes/reassesses.

## 11. Liên kết retry, re-run và đánh giá lại

Retry không phải lúc nào cũng tương đương với lần chạy trước. Một lần chạy lại có thể dùng scanner mới, policy mới, dependency khác hoặc dữ liệu vulnerability database mới.

- Mỗi attempt có định danh riêng và liên kết với run gốc.
- Ghi nguyên nhân retry: lỗi hạ tầng, timeout, thay đổi đầu vào hay yêu cầu thủ công.
- Ghi rõ những đầu vào thay đổi giữa các attempt.
- Không ghi đè kết quả attempt trước; giữ lịch sử và chỉ định attempt tạo artifact cuối cùng.
- Nếu policy hoặc rule pack thay đổi, tạo lần đánh giá mới với revision tương ứng.
- Nếu artifact digest thay đổi, phải đánh giá lại artifact mới dù commit nguồn giống nhau.
- Nếu chỉ một scanner được chạy lại, record tổng hợp phải chỉ rõ bằng chứng nào đến từ attempt nào.

Một quyết định gate phải tham chiếu chính xác tập bằng chứng được dùng để đưa ra quyết định đó. Không ghép kết quả từ nhiều lần chạy mà không lưu nguồn gốc từng kết quả.

## 12. Gắn thời hạn lưu và khả năng truy xuất

Quyết định gate là bằng chứng phát hành. Thời hạn lưu cần tương ứng với thời hạn giữ artifact và các yêu cầu điều tra/kiểm toán.

- Giữ record gate ít nhất trong thời gian artifact có thể được triển khai hoặc rollback.
- Giữ lâu hơn khi có incident hold, legal hold hoặc yêu cầu kiểm toán.
- Đảm bảo liên kết đến log, SARIF, SBOM, provenance và approval vẫn truy cập được.
- Kiểm tra link/reference không bị xóa khi registry dọn artifact hoặc hệ thống scanner hết retention.
- Ghi lại lý do và người phê duyệt khi xóa hồ sơ hết hạn.
- Không giữ secret hoặc nội dung nhạy cảm không cần thiết chỉ vì muốn lưu bằng chứng lâu dài.

Nếu bằng chứng được lưu ở nhiều hệ thống, duy trì ID và mapping ổn định. Có thể lưu một manifest quyết định nhỏ trong hệ thống kiểm toán, trỏ đến các tệp lớn trong kho bảo mật.

## 13. Ví dụ cấu trúc decision record

JSON dưới đây minh họa hồ sơ quyết định cho một artifact. Đây là cấu trúc tham khảo, không phải schema bắt buộc của một nền tảng CI:

```json
{
  "decision_id": "gate-decision-<unique-id>",
  "subject": {
    "repository": "platform/service-api",
    "commit": "<full-commit-sha>",
    "artifact": "registry.example.invalid/platform/service-api",
    "digest": "sha256:<artifact-digest>",
    "environment": "production"
  },
  "execution": {
    "ci_platform": "ci.example.invalid",
    "workflow_id": "release",
    "workflow_revision": "<workflow-commit-sha>",
    "run_id": "<run-id>",
    "attempt": 2,
    "job_id": "security-gate",
    "started_at": "<UTC-timestamp>",
    "completed_at": "<UTC-timestamp>"
  },
  "policy": {
    "policy_id": "production-release",
    "revision": "<policy-commit-sha>",
    "scanner_versions": ["sast:<version>", "sca:<version>"],
    "rule_pack_revision": "<rule-pack-revision>"
  },
  "result": {
    "execution_status": "passed",
    "decision": "allow",
    "reason": "Required scans completed and policy thresholds were met",
    "evidence": [
      {"type": "sarif", "reference": "<report-reference>", "digest": "sha256:<report-digest>"},
      {"type": "sbom", "reference": "<sbom-reference>", "digest": "sha256:<sbom-digest>"},
      {"type": "provenance", "reference": "<attestation-reference>", "digest": "sha256:<attestation-digest>"}
    ]
  },
  "actor": {
    "workload_identity": "<verified-workload-subject>",
    "approver": null
  },
  "exception": null
}
```

Không đưa secret, token hoặc dữ liệu nhạy cảm vào record. Giá trị trong dấu ngoặc nhọn là placeholder. Trong triển khai thật, cần dùng ID ổn định, digest thực tế và liên kết đến hệ thống audit. Nếu có approval hoặc exception, ghi rõ danh tính, thời điểm, lý do và hạn hiệu lực thay vì chỉ điền một chuỗi mô tả.

## 14. Ví dụ luồng ra quyết định và lưu bằng chứng

```mermaid
flowchart TD
    A[Workflow run and attempt identified] --> B[Bind source revision and artifact digest]
    B --> C[Load immutable policy revision]
    C --> D[Collect scanner, provenance and approval evidence]
    D --> E[Evaluate required controls]
    E --> F{Result}
    F -->|Pass| G[Record allow decision and rationale]
    F -->|Fail| H[Record block decision and failing evidence]
    F -->|Incomplete| I[Record missing evidence and stop or apply explicit policy]
    H --> J{Approved exception?}
    J -->|Yes| K[Record approver, scope, mitigation and expiry]
    J -->|No| L[Remediate and create a new evaluation]
    G --> M[Sign/store decision record]
    K --> M
    I --> N[Resolve missing evidence and rerun]
    L --> N
    M --> O[Link decision to promotion/deployment event]
```

Sơ đồ nhấn mạnh rằng quyết định và bằng chứng cần được lưu trước khi promotion/deploy. Nếu có thay đổi source, artifact, policy hoặc bằng chứng, tạo đánh giá mới thay vì sửa lịch sử cũ.

## 15. Checklist lưu lý do và bằng chứng theo lần chạy

- [ ] Record có CI platform, project/repository, workflow ID/revision, run ID, attempt, job và trigger.
- [ ] Source commit SHA, pull request/review và workflow revision được ghi chính xác.
- [ ] Artifact được xét có digest bất biến; tag chỉ là nhãn bổ sung.
- [ ] Environment/target và cấu hình liên quan được ghi nhận.
- [ ] Policy ID/revision, scanner version, rule pack và threshold được lưu.
- [ ] Bằng chứng đầu vào có reference ổn định và digest để kiểm tra toàn vẹn.
- [ ] Trạng thái thực thi phân biệt passed, failed và incomplete.
- [ ] Lý do quyết định nêu rõ điều kiện đạt/không đạt và finding liên quan.
- [ ] Workload identity, approver và người bypass được xác định bằng ID ổn định.
- [ ] Exception có phạm vi, lý do, biện pháp bù, approver và ngày hết hạn.
- [ ] Retry/attempt và thay đổi đầu vào được lưu riêng; không ghi đè lịch sử.
- [ ] Record và bằng chứng được bảo vệ khỏi sửa/xóa trái phép.
- [ ] Quyền đọc, retention, legal/incident hold và quy trình xóa được xác định.
- [ ] Quyết định liên kết được với digest được promote và digest thực tế triển khai.
- [ ] Có thể tái dựng quyết định từ record và bằng chứng mà không cần suy đoán từ trạng thái hiện tại.

## 16. Hồ sơ cần lưu để kiểm toán

Với mỗi quyết định gate, duy trì:

1. **Danh tính lần chạy:** CI platform, repository, workflow revision, run ID, attempt, job, trigger và thời gian.
2. **Đối tượng:** commit, pull request, artifact digest, environment và target.
3. **Policy:** policy ID/revision, rule pack, scanner version, threshold và nguồn dữ liệu.
4. **Bằng chứng:** scan report, SBOM, provenance, chữ ký, approval, deployment plan và digest của từng tệp.
5. **Kết quả:** execution status, decision, lý do, finding ảnh hưởng và điều kiện chưa đáp ứng.
6. **Danh tính:** workload actor, approver, bypass actor, vai trò và request/correlation ID.
7. **Ngoại lệ:** lý do, phạm vi, rủi ro còn lại, biện pháp bù, approver và expiry.
8. **Lịch sử:** retry, đánh giá lại, thay đổi policy, thay đổi artifact và quan hệ với quyết định trước.
9. **Bảo toàn:** vị trí lưu, chữ ký/digest, retention, hold, access log và sự kiện xóa.
10. **Kết quả sau gate:** promotion/deployment event, digest thực tế và trạng thái môi trường.

Rà soát lại khi thay đổi nền tảng CI, policy engine, scanner, registry hoặc quy trình phê duyệt. Hồ sơ quyết định tốt phải chứng minh được ai hoặc workload nào đã quyết định điều gì, dựa trên bằng chứng và policy phiên bản nào, cho đúng lần chạy và artifact nào, vào thời điểm nào.
