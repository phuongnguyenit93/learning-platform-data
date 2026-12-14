# Điều kiện tiếp tục, tạm dừng hoặc chặn pipeline

Security gate là điểm kiểm soát quyết định một pipeline có được chuyển sang bước tiếp theo hay không. Gate có thể đánh giá kết quả kiểm thử, lỗ hổng, secret, license, cấu hình hạ tầng, provenance, chữ ký, quyền truy cập hoặc điều kiện phê duyệt. Kết quả phải có ý nghĩa rõ ràng: **tiếp tục** khi mọi điều kiện bắt buộc đạt; **tạm dừng** khi còn thiếu bằng chứng hoặc cần quyết định có thẩm quyền; **chặn** khi vi phạm policy hoặc không thể chứng minh điều kiện an toàn.

Nếu các trạng thái này bị trộn lẫn, pipeline dễ gặp hai tình huống nguy hiểm. Lỗi scanner, timeout hoặc thiếu dữ liệu có thể bị xem như cảnh báo và pipeline vẫn phát hành. Hoặc mọi lỗi đều bị chặn cứng, khiến đội vận hành tạo bypass không được kiểm soát để duy trì tiến độ. Thiết kế gate tốt cần phân loại kết quả, xác định hành vi khi hệ thống phụ trợ gặp sự cố, quy định ai được phê duyệt ngoại lệ và bảo đảm mọi quyết định gắn với đúng source revision và artifact digest.

Gate không chỉ là một lệnh điều kiện trong workflow. Nó là policy được thực thi tại ranh giới tin cậy, có đầu vào xác định, quyết định có thể giải thích, quyền vượt qua được kiểm soát và audit record bền vững. Các job phía sau chỉ được nhận artifact và quyền tương ứng sau khi gate cho phép.

Bài học này hướng dẫn xác định điều kiện tiếp tục, tạm dừng hoặc chặn pipeline. Nội dung bao gồm mô hình trạng thái, đầu vào và chất lượng bằng chứng, fail-closed, ngưỡng bảo mật, manual approval, exception/waiver, timeout/resume, enforcement trên DAG, audit và kiểm thử policy.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt trạng thái tiếp tục, tạm dừng, chặn, retry và bỏ qua có điều kiện.
- Thiết kế gate với đầu vào, policy, chủ sở hữu và kết quả xác định.
- Phân biệt lỗi kỹ thuật của công cụ với vi phạm security policy.
- Xác định khi nào cần fail closed và khi nào có thể tạm dừng để xử lý.
- Gắn quyết định gate với source revision, artifact digest, workflow và policy version.
- Thiết kế ngưỡng cho vulnerability, secret, license, test, IaC và provenance.
- Kiểm soát manual approval, exception và waiver theo phạm vi, thời hạn và người chịu trách nhiệm.
- Ngăn bypass qua nhánh workflow khác, retry hoặc thay đổi artifact sau gate.
- Ghi audit log và kiểm thử các đường pass, pause, block và lỗi dịch vụ.

## 1. Vai trò của security gate trong pipeline

### Gate bảo vệ một ranh giới cụ thể

Một gate nên được đặt trước khi pipeline chuyển sang bước có mức tin cậy hoặc tác động cao hơn. Ví dụ:

- Trước khi artifact được đưa từ candidate sang release registry.
- Trước khi cấp signing identity hoặc publish credential.
- Trước khi deploy vào staging, pre-production hoặc production.
- Trước khi chạy migration có thể thay đổi dữ liệu.
- Trước khi mở quyền truy cập cho workload hoặc môi trường.
- Trước khi chấp nhận cache hoặc artifact do job khác tạo ra.

Gate cần trả lời ba câu hỏi:

1. **Đang đánh giá đối tượng nào?** Source revision, artifact digest, image manifest, deployment configuration hay thay đổi policy cụ thể.
2. **Bằng chứng nào cần có?** Test result, scan report, provenance, signature, approval, change record hoặc trạng thái môi trường.
3. **Quyết định nào được phép?** Tiếp tục, tạm dừng để chờ xử lý, hay chặn và yêu cầu tạo candidate mới.

Nếu không xác định rõ đối tượng và bằng chứng, kết quả pass có thể áp dụng nhầm cho build khác hoặc phiên bản artifact đã thay đổi.

### Gate khác với cảnh báo

Một cảnh báo thông tin giúp con người quan sát rủi ro nhưng không nhất thiết thay đổi luồng thực thi. Security gate là enforcement point: kết quả của nó quyết định hành động tiếp theo.

Có thể phân loại:

- **Informational:** chỉ ghi nhận, không ảnh hưởng quyết định.
- **Advisory:** hiển thị khuyến nghị, cần owner theo dõi.
- **Required gate:** phải đạt mới được đi tiếp.
- **Approval gate:** cần người hoặc policy engine có thẩm quyền quyết định.
- **Emergency block:** dừng ngay khi có dấu hiệu compromise hoặc vi phạm nghiêm trọng.

Không gắn nhãn warning cho một điều kiện bắt buộc rồi cho phép job tiếp tục. Cần khai báo rõ gate nào bắt buộc, gate nào chỉ cung cấp thông tin.

### Đặt gate tại điểm có thể thực thi policy

Một scanner có thể chạy ở đầu pipeline, nhưng nếu deploy job không kiểm tra kết quả scanner thì việc scan không tạo ra ranh giới bảo mật. Gate phải nằm tại điểm cấp quyền hoặc chuyển trạng thái.

Ví dụ, release gate cần được kiểm tra trước khi release principal nhận quyền push; production gate cần được kiểm tra trước khi deploy principal nhận quyền truy cập production. Việc chỉ kiểm tra một điều kiện trong workflow file không đủ nếu người gửi pull request có thể sửa workflow đó.

## 2. Ba quyết định chính: tiếp tục, tạm dừng và chặn

### Tiếp tục (CONTINUE)

Cho phép pipeline đi tiếp khi tất cả điều kiện bắt buộc đã đạt và bằng chứng thuộc đúng đối tượng đang xử lý.

Điều kiện thường gồm:

- Artifact digest khớp với digest được build ghi nhận.
- Provenance và signature hợp lệ theo trust policy.
- Required tests và scans có kết quả đạt, còn hiệu lực.
- Không có finding vượt ngưỡng chặn.
- Dependency/materials đáp ứng policy.
- Approval hoặc change record cần thiết đã có.
- Artifact chưa bị quarantine hoặc revoke.
- Policy version và context của job vẫn hợp lệ.

CONTINUE cần ghi rõ bước tiếp theo được phép thực hiện và quyền nào có thể được cấp. Kết quả pass của một gate không nên tự động cấp mọi quyền của toàn pipeline.

### Tạm dừng (PAUSE)

Tạm dừng khi chưa đủ cơ sở để tiếp tục nhưng tình huống có thể được xử lý bằng cách bổ sung bằng chứng, chờ dịch vụ phục hồi hoặc nhận quyết định từ người có thẩm quyền.

Ví dụ:

- Chờ manual approval cho production.
- Scanner đang quá tải và chưa trả kết quả.
- Kết quả scan không đầy đủ do một nguồn dữ liệu tạm thời không truy cập được.
- Cần owner xác nhận một finding đã được phân loại đúng.
- Chờ change window hoặc maintenance window.
- Chờ một điều kiện phụ thuộc bên ngoài như deployment freeze được gỡ bỏ.

PAUSE phải giữ nguyên đối tượng đang đánh giá và không cấp quyền downstream trong lúc chờ. Khi resume, pipeline phải kiểm tra lại freshness, digest, policy version và trạng thái approval. Không mặc định rằng quyết định trước khi pause vẫn còn hợp lệ.

### Chặn (BLOCK)

Chặn khi có vi phạm policy, bằng chứng không hợp lệ hoặc không thể bảo đảm ranh giới an toàn. Pipeline không được tự động đi tiếp.

Ví dụ:

- Artifact digest không khớp provenance hoặc scan report.
- Signature không hợp lệ hoặc signer không được tin cậy.
- Source revision/workflow không được phép tạo release.
- Có secret bị phát hiện trong artifact hoặc repository theo policy bắt buộc.
- Finding vượt ngưỡng chặn và không có waiver hợp lệ.
- Job không có approval bắt buộc hoặc cố vượt environment protection.
- Artifact bị revoke/quarantine.
- Có dấu hiệu credential hoặc runner bị compromise.

BLOCK nên yêu cầu sửa nguyên nhân và tạo lại bằng chứng. Với thay đổi nội dung artifact, thông thường cần build candidate mới, scan lại và xin approval mới. Không xóa finding khỏi report hoặc sửa trạng thái thủ công để biến artifact đã bị chặn thành artifact được phép phát hành.

### Retry và skip không phải kết quả thay thế

- **RETRY:** thử lại thao tác kỹ thuật có thể phục hồi, theo giới hạn và chính sách idempotency.
- **SKIP:** chỉ dùng khi gate được đánh dấu không áp dụng theo điều kiện đã định và có audit; không dùng để bỏ qua gate bắt buộc vì công cụ lỗi.
- **UNKNOWN/ERROR:** trạng thái chưa có quyết định an toàn; với gate bắt buộc, giữ pipeline ở trạng thái pause hoặc block theo policy, không tự chuyển thành continue.

Không gộp timeout, lỗi xác thực, scanner crash và kết quả có finding vào cùng một giá trị boolean.

## 3. Mô hình trạng thái và chuyển tiếp

### Trạng thái cần có ý nghĩa xác định

Một mô hình thực tế có thể dùng:

| Trạng thái | Ý nghĩa | Quyền downstream |
|---|---|---|
| PENDING | Chưa đánh giá | Không cấp |
| RUNNING | Đang thu thập bằng chứng/đánh giá | Không cấp |
| CONTINUE | Tất cả điều kiện bắt buộc đạt | Chỉ cấp quyền đã định |
| PAUSE | Chờ bằng chứng hoặc quyết định hợp lệ | Không cấp |
| BLOCK | Vi phạm policy hoặc bằng chứng không hợp lệ | Không cấp |
| ERROR | Gate không thể đưa ra quyết định đáng tin cậy | Không cấp nếu gate bắt buộc |
| EXPIRED | Kết quả hoặc approval đã hết hiệu lực | Không cấp; đánh giá lại |
| SKIPPED | Gate không áp dụng theo policy | Chỉ đi tiếp nếu điều kiện skip đã được xác minh |

Một số nền tảng chỉ hỗ trợ pass/fail hoặc success/failure. Có thể ánh xạ PAUSE vào trạng thái chờ approval hoặc pending job, nhưng phải giữ được ngữ nghĩa và audit tương đương.

### Sơ đồ chuyển trạng thái

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING
    RUNNING --> CONTINUE: Evidence and policy pass
    RUNNING --> PAUSE: Approval or evidence pending
    RUNNING --> BLOCK: Policy violation
    RUNNING --> ERROR: Evaluator unavailable
    PAUSE --> RUNNING: Resume and re-evaluate
    PAUSE --> EXPIRED: Timeout or evidence stale
    ERROR --> RUNNING: Controlled retry
    ERROR --> BLOCK: Required gate cannot be satisfied
    EXPIRED --> RUNNING: Refresh evidence
    CONTINUE --> [*]
    BLOCK --> [*]
    SKIPPED --> [*]: Explicit not-applicable policy
```

Mỗi transition cần có actor hoặc service identity, thời gian, lý do và reference đến evidence. Không cho phép một job tự ghi trạng thái CONTINUE vào nơi lưu kết quả mà không qua evaluator được tin cậy.

### Không dùng boolean mơ hồ

Một giá trị success=true không cho biết gate đã chạy hay chưa, có bị skip không, scanner có trả đủ kết quả không hoặc approval có hết hạn không. Dùng decision object có trường rõ ràng:

- decision: CONTINUE, PAUSE, BLOCK, ERROR hoặc SKIPPED.
- subject: artifact digest/source revision/deployment config.
- policy_id và policy_version.
- evidence_refs: các report/attestation đã kiểm tra.
- reason_codes: mã lý do pass/pause/block.
- evaluated_at và expires_at.
- evaluator_identity.
- approval_ref nếu có.

Schema thực tế tùy nền tảng, nhưng các thuộc tính này giúp downstream và auditor hiểu quyết định.

## 4. Đầu vào của gate và chất lượng bằng chứng

### Xác định subject trước khi đánh giá

Gate phải xác định subject bằng immutable identifier:

- Source commit hoặc revision.
- Artifact/package digest.
- Container manifest/index digest.
- Deployment configuration revision/digest.
- Workflow definition revision.
- Environment đích và release candidate ID.

Không chỉ dựa vào branch name, package version hoặc tag mutable. Nếu subject thay đổi sau khi gate chạy, kết quả cũ không tự động áp dụng cho subject mới.

### Xác định evidence bắt buộc

Tùy loại gate, bằng chứng có thể gồm:

| Nhóm bằng chứng | Ví dụ |
|---|---|
| Source | Commit, review status, branch protection, workflow revision |
| Build | Builder identity, provenance, materials, build parameters |
| Integrity | Artifact digest, signature, SBOM, attestation |
| Security scan | SAST, SCA, secret scan, container/IaC scan, malware scan |
| Quality | Unit, integration, regression, coverage, quality threshold |
| Compliance | License, policy, exception/waiver, required approval |
| Environment | Deployment config revision, freeze state, capacity/health |
| Change | Change ticket, approver, maintenance window, rollback plan |

Mỗi evidence reference cần có nguồn, subject digest, thời gian tạo, trạng thái và cách xác minh. Report không có subject hoặc không thể xác định artifact được quét thì không đủ làm bằng chứng cho release.

### Kiểm tra freshness và completeness

Bằng chứng có thể hợp lệ về chữ ký nhưng đã cũ hoặc không bao phủ artifact hiện tại. Gate cần kiểm tra:

- Report có tham chiếu đúng digest không?
- Report có được tạo theo scanner/policy version còn được chấp nhận không?
- Có bước scan bắt buộc nào thất bại hoặc chưa chạy không?
- Có dependency mới được thêm sau thời điểm scan không?
- Approval có còn hiệu lực và đúng environment không?
- Finding/waiver có hết hạn hoặc bị revoke không?
- Artifact có bị thay đổi kể từ lúc scan không?

Thiếu report bắt buộc không tương đương với không có finding. Đó là trạng thái chưa đủ bằng chứng.

## 5. Xây dựng policy quyết định

### Deny-by-default cho gate bắt buộc

Policy cần nêu rõ điều kiện cho phép và từ chối. Nếu một điều kiện bắt buộc không được chứng minh, pipeline không được tự suy ra là đạt.

Ví dụ:

- Có kết quả scan hợp lệ và không vượt threshold: có thể continue.
- Có finding cần review nhưng chưa có owner decision: pause.
- Finding bị policy cấm hoặc artifact signature sai: block.
- Scanner không truy cập được và gate là bắt buộc: pause hoặc block theo SLA; không continue.
- Scanner được policy đánh dấu advisory: ghi cảnh báo và tiếp tục theo đúng phạm vi advisory đã phê duyệt.

### Phân loại finding theo mức độ và ngữ cảnh

Không nên quyết định chỉ bằng một con số severity. Cần xem:

- Mức độ nghiêm trọng.
- Khả năng khai thác và exploit maturity.
- Artifact có chứa thành phần bị ảnh hưởng không.
- Thành phần có reachable/exposed trong runtime không.
- Môi trường và quyền mà ứng dụng có.
- Có bản vá hoặc biện pháp giảm thiểu không.
- Policy, quy định hoặc SLA của tổ chức.

Ví dụ ma trận:

| Finding/context | Quyết định tham khảo |
|---|---|
| Critical có exploit được xác nhận, ảnh hưởng artifact production | BLOCK |
| High có thể khai thác, chưa có biện pháp giảm thiểu | BLOCK hoặc PAUSE theo policy |
| Medium cần owner đánh giá khả năng ảnh hưởng | PAUSE |
| Low đã có kế hoạch xử lý trong SLA | CONTINUE có tracking nếu policy cho phép |
| Finding false positive có bằng chứng và waiver hợp lệ | CONTINUE trong phạm vi waiver |
| Scanner không hoàn thành trên gate bắt buộc | PAUSE hoặc BLOCK, không coi là clean |
| Scan report thuộc digest khác | BLOCK |
| Kết quả advisory của gate không bắt buộc | CONTINUE kèm cảnh báo |

Đây là ví dụ thiết kế; threshold thực tế cần theo risk appetite và yêu cầu tổ chức. Không để mỗi team tự hạ threshold cho release production mà không có governance.

### Policy phải có version và owner

Mỗi policy cần có:

- ID và version.
- Owner chịu trách nhiệm.
- Phạm vi áp dụng: repository, workflow, artifact type và environment.
- Required evidence.
- Threshold và reason code.
- Hành vi khi lỗi, timeout hoặc thiếu dữ liệu.
- Quy tắc approval/waiver.
- Ngày hiệu lực và review date.
- Test case cho các quyết định mong đợi.

Policy thay đổi cần review và kiểm thử trước khi áp dụng. Ghi policy version trong mỗi decision record để giải thích vì sao một artifact được phép hoặc bị chặn tại thời điểm đó.

## 6. Hành vi khi scanner hoặc dịch vụ phụ trợ lỗi

### Phân biệt lỗi evaluator với finding

Các lỗi kỹ thuật có thể gồm:

- Scanner không khởi động hoặc crash.
- API registry không truy cập được.
- Credential của scanner hết hạn.
- Kết quả trả về bị lỗi schema.
- Queue quá tải hoặc job timeout.
- Một nguồn advisory/database không cập nhật được.
- Policy service hoặc identity provider không khả dụng.

Các tình huống này không chứng minh artifact sạch. Gate cần xác định từng dependency là bắt buộc hay advisory và hành vi khi dependency lỗi.

### Fail closed có kiểm soát

Với gate bắt buộc trước release hoặc production, lỗi evaluator không được chuyển thành CONTINUE. Tùy khả năng phục hồi, có thể:

- PAUSE để retry trong giới hạn hoặc chờ service phục hồi.
- BLOCK nếu SLA hết, bằng chứng không thể lấy hoặc integrity của evaluator bị nghi ngờ.
- Dùng evidence đã cache chỉ khi policy cho phép, còn hiệu lực và subject digest khớp.

Fail closed không có nghĩa mọi lỗi đều block ngay lập tức. Có thể tạm dừng để khôi phục dịch vụ, nhưng không cấp quyền downstream trong thời gian đó.

### Retry phải có giới hạn và idempotency

Retry chỉ phù hợp với lỗi có khả năng tạm thời. Cần:

- Số lần thử và backoff có giới hạn.
- Correlation ID để nối các lần thử.
- Idempotency key cho thao tác có side effect.
- Không tạo nhiều approval request hoặc release event trùng.
- Không thay subject giữa các lần retry.
- Sau retry phải kiểm tra freshness và digest lại.

Không retry vô hạn khiến pipeline treo hoặc làm quá tải scanner. Khi hết retry budget, chuyển sang PAUSE hoặc BLOCK theo policy.

### Khi nào có thể dùng evidence gần nhất

Dùng evidence trước đó chỉ khi policy xác định rõ:

- Evidence gắn với đúng digest.
- Scanner và policy version còn được chấp nhận.
- Thời hạn freshness chưa hết.
- Không có advisory update hoặc sự kiện mới buộc rescan.
- Không có thay đổi trong source/materials hoặc trạng thái revoke.
- Evidence được lưu từ nguồn có integrity và audit.

Không dùng kết quả scan của version trước cho artifact mới chỉ vì package name giống nhau.

## 7. Điều kiện tiếp tục (CONTINUE)

### Chỉ continue khi mọi gate bắt buộc đã đạt

Trước khi cho downstream job chạy, kiểm tra:

1. Subject identity còn đúng với artifact đang xử lý.
2. Tất cả evidence bắt buộc tồn tại và có thể xác minh.
3. Policy version áp dụng đúng repository, workflow và environment.
4. Không có finding chặn chưa được xử lý.
5. Waiver/exception nếu có còn hiệu lực và đúng phạm vi.
6. Approval cần thiết gắn với subject hiện tại.
7. Artifact chưa bị quarantine, revoke hoặc thay đổi.
8. Downstream action chỉ nhận quyền tối thiểu cần thiết.

Một gate pass không đồng nghĩa mọi rủi ro đã biến mất. Nó chỉ chứng minh các điều kiện được policy định nghĩa đã đạt tại thời điểm đánh giá.

### Continue có điều kiện và advisory

Nếu tổ chức cho phép tiếp tục với finding thấp hoặc advisory, cần ghi rõ:

- Finding ID và severity.
- Owner xử lý.
- Deadline/SLA.
- Biện pháp giảm thiểu.
- Policy clause cho phép.
- Gate/environment được phép tiếp tục.

Không dùng một trạng thái pass chung để che giấu finding còn mở. Downstream consumer và release record cần truy xuất được các điều kiện đi kèm.

### Cấp quyền sát thời điểm sử dụng

Sau CONTINUE, cấp token hoặc permission cho bước tiếp theo trong scope hẹp và thời hạn ngắn. Ví dụ release gate pass chỉ cho phép promotion service đọc candidate và ghi release repository; nó không cần cấp quyền xóa package hoặc sửa registry policy.

Nếu pipeline bị pause sau continue nhưng trước khi deploy, credential không nên tồn tại vô thời hạn. Cấp lại sau khi resume và xác minh decision còn hiệu lực.

## 8. Điều kiện tạm dừng (PAUSE)

### Các lý do pause hợp lệ

- Chờ người phê duyệt production.
- Chờ scan hoặc test bắt buộc hoàn tất.
- Chờ hệ thống phụ trợ phục hồi.
- Chờ owner xác nhận finding hoặc exception.
- Chờ change window, freeze hoặc maintenance window.
- Chờ môi trường đáp ứng health/capacity prerequisite.
- Chờ bằng chứng được ký hoặc replicate đầy đủ.

Mỗi pause cần reason code, owner, deadline và hành động tiếp theo. Không dùng pause vô thời hạn mà không có người chịu trách nhiệm.

### Manual approval phải gắn với subject

Approval request nên hiển thị:

- Artifact digest và package/version.
- Source revision và workflow run.
- Scan/provenance summary.
- Finding và waiver đang áp dụng.
- Environment đích.
- Deployment configuration revision.
- Change ticket và rollback plan.
- Policy version và thời hạn approval.

Approver cần biết chính xác nội dung nào được phép triển khai. Không phê duyệt chung một branch hoặc tag mà không khóa digest.

### Resume phải đánh giá lại

Khi pipeline được resume:

- Xác minh artifact digest không thay đổi.
- Kiểm tra evidence chưa hết hạn.
- Kiểm tra approval còn hiệu lực, đúng environment và đúng approver scope.
- Kiểm tra policy version và trạng thái revoke/quarantine.
- Kiểm tra change window/freeze/health condition hiện tại.
- Re-run các evaluator mà policy yêu cầu.

Nếu một điều kiện đã thay đổi, quay lại trạng thái RUNNING để đánh giá lại hoặc BLOCK. Không tự động chuyển PAUSE thành CONTINUE chỉ vì người dùng bấm resume.

### Timeout và hết hạn

Đặt thời hạn cho:

- Approval request.
- Scan/evidence wait.
- Change window.
- Exception/waiver.
- Gate decision.
- Token được cấp sau gate.

Khi timeout, chuyển sang EXPIRED hoặc BLOCK/PAUSE theo policy và ghi lý do. Không xem timeout là pass. Nếu cần tiếp tục sau thời hạn, tạo request mới và xác minh lại bằng chứng.

## 9. Điều kiện chặn (BLOCK)

### Chặn khi vi phạm policy hoặc mất tính toàn vẹn

Các điều kiện thường phải block:

- Artifact digest khác với subject của provenance, signature, SBOM hoặc scan.
- Provenance thiếu hoặc ghi builder/source/workflow không được tin cậy.
- Signature sai, signer không được phép hoặc trust root bị revoke.
- Finding vượt threshold bắt buộc.
- Secret bị phát hiện trong artifact hoặc output phát hành.
- License vi phạm policy không có waiver.
- Artifact bị quarantine/revoke.
- Source hoặc workflow không đáp ứng điều kiện release.
- Approval thiếu, sai subject hoặc hết hạn.
- Có dấu hiệu runner, signing service hoặc credential bị compromise.
- Deployment target hoặc action vượt phạm vi cho phép.

### Block cần có lý do và cách khắc phục

Một kết quả block cần cung cấp:

- Reason code và policy clause.
- Subject digest/revision.
- Evidence gây ra quyết định.
- Thời gian và evaluator identity.
- Owner nhận xử lý.
- Điều kiện cần đạt để chạy lại.
- Có cần build candidate mới hay chỉ cần bổ sung evidence.

Không hiển thị thông tin secret hoặc dữ liệu nhạy cảm trong thông báo lỗi. Cung cấp đủ thông tin để sửa lỗi nhưng giữ an toàn cho log và UI.

### Không tự mở lại gate đã block

Nếu block vì artifact bị thay đổi, không xóa trạng thái block rồi tiếp tục với cùng tag. Tạo candidate mới hoặc xác minh lại đúng subject theo quy trình. Nếu block nhầm do false positive, xử lý bằng waiver có thẩm quyền, có thời hạn và audit; không sửa trực tiếp report của scanner.

## 10. Exception và waiver có kiểm soát

### Waiver không phải bypass chung

Waiver cho phép một finding hoặc điều kiện cụ thể được xử lý khác policy trong phạm vi xác định. Nó không nên vô hiệu hóa toàn bộ security gate.

Một waiver cần có:

- Finding/policy ID cụ thể.
- Artifact digest hoặc source revision.
- Repository, workflow và environment.
- Lý do nghiệp vụ và đánh giá rủi ro.
- Biện pháp giảm thiểu.
- Owner chấp nhận rủi ro.
- Người phê duyệt độc lập nếu yêu cầu.
- Thời điểm tạo và hết hạn.
- Điều kiện thu hồi hoặc đóng waiver.

Không tạo waiver chỉ theo package name hoặc branch nếu nội dung có thể thay đổi. Digest mới cần đánh giá lại.

### Tách người yêu cầu và người phê duyệt

Người phát triển có thể yêu cầu waiver nhưng không nên tự phê duyệt ngoại lệ cho production nếu policy yêu cầu separation of duties. Approver cần có quyền phù hợp và không nên là chính principal đã tạo artifact hoặc sửa policy.

Với ngoại lệ khẩn cấp, dùng quy trình break-glass có MFA, thời hạn ngắn, audit riêng và review hậu kiểm bắt buộc.

### Waiver hết hạn hoặc bị revoke

Gate cần kiểm tra waiver tại thời điểm đánh giá, không chỉ lúc tạo. Nếu waiver hết hạn, bị thu hồi hoặc không còn khớp digest/environment, finding quay lại trạng thái chặn. Lưu lịch sử waiver và quyết định liên quan để auditor biết ngoại lệ đã được áp dụng ở lần triển khai nào.

## 11. Gate theo giai đoạn và loại rủi ro

### Source gate

Trước khi build:

- Source revision phải xác định bằng commit.
- Workflow definition và reusable workflow phải được tin cậy.
- Required review và branch protection phải đạt.
- Pull request từ fork không được nhận release credential.
- Secret scanning và policy kiểm tra source phải đạt.
- Submodule/action/dependency source phải được pin theo policy.

### Build gate

Trước khi publish candidate:

- Builder identity nằm trong allowlist.
- Runner image và toolchain đáp ứng baseline.
- Materials và dependency có nguồn rõ ràng.
- Build không sử dụng credential ngoài scope.
- Artifact digest được tính và xác minh sau upload.
- Provenance và SBOM gắn với đúng digest.

### Artifact/release gate

Trước khi promotion:

- Signature và provenance hợp lệ.
- Scan và test evidence còn mới, đúng digest.
- Không có finding chặn.
- License/compliance đạt.
- Artifact chưa bị revoke/quarantine.
- Approval gắn với digest và release context.

### Deployment gate

Trước khi deploy:

- Artifact digest đúng release record.
- Environment approval và change window hợp lệ.
- Deployment configuration đã review.
- Workload identity có quyền đúng environment.
- Rollback plan và health check sẵn sàng.
- Target cluster/account/namespace đúng allowlist.

### Post-deployment gate

Sau deploy:

- Health check, smoke test và rollout status đạt.
- Runtime digest được đối chiếu với digest đã phê duyệt.
- Drift hoặc image substitution được phát hiện.
- Audit record được cập nhật.
- Nếu post-deploy check thất bại, dừng rollout, pause hoặc rollback theo policy.

Không chỉ có gate trước deploy. Một deployment thành công về mặt API không chứng minh runtime đang chạy đúng digest hoặc đáp ứng health policy.

## 12. Enforce gate trong workflow và control plane

### Không để workflow tự phê duyệt chính nó

Workflow file có thể bị thay đổi bởi source revision chưa tin cậy. Gate quan trọng cần enforcement tại control plane hoặc service độc lập:

- Runner group authorization.
- Environment protection.
- Required status/check từ service được tin cậy.
- Policy engine kiểm tra identity và artifact digest.
- Secret broker chỉ cấp credential sau gate.
- Registry chỉ nhận publish từ release principal.
- Admission controller xác minh image digest/provenance trước khi chạy.

Điều kiện trong workflow có thể hỗ trợ điều phối, nhưng không nên là lớp duy nhất bảo vệ production secret hoặc quyền deploy.

### Kiểm soát mọi đường vào cùng tài nguyên

Một ứng dụng có thể được deploy qua nhiều workflow, repository hoặc công cụ. Nếu chỉ một pipeline có gate, một đường deploy khác có thể bỏ qua policy.

Lập inventory các entry point:

- CI workflow chính.
- Manual workflow/dispatch.
- Release automation.
- GitOps controller.
- Deployment API/CLI.
- Scheduled job.
- Break-glass process.
- External integration hoặc service account.

Áp dụng cùng policy ở nơi cấp quyền hoặc admission boundary. Không cho một service account phụ có thể deploy trực tiếp mà không có cùng điều kiện.

### Gate phải bảo vệ DAG và fan-in

Trong pipeline có nhiều nhánh song song, release gate cần chờ tất cả kết quả bắt buộc. Không cho một nhánh pass làm pipeline tiếp tục khi nhánh scan hoặc test còn pending/failed.

Nếu một stage có nhiều artifact, mỗi subject cần có evidence riêng. Nếu một deployment gồm nhiều image hoặc chart, gate phải kiểm tra toàn bộ danh sách digest được triển khai.

### Tránh TOCTOU sau gate

Một race condition có thể xảy ra khi gate kiểm tra tag, sau đó tag bị thay trước khi deploy. Cách giảm rủi ro:

- Pin digest trước khi gate chạy.
- Decision record lưu digest.
- Deploy job pull bằng digest đó.
- Registry release không cho overwrite hoặc di chuyển alias tùy tiện.
- Revalidate digest ngay trước khi thực thi hành động đặc quyền.
- Không lấy lại subject từ biến mutable sau gate.

Nếu artifact thay đổi, gate result hết hiệu lực.

## 13. Ví dụ policy quyết định

### Decision table

| Điều kiện | Quyết định | Hành động tiếp theo |
|---|---|---|
| Tất cả scan bắt buộc đạt, provenance hợp lệ, approval đủ | CONTINUE | Cấp quyền cho stage kế tiếp |
| Chờ production approver | PAUSE | Giữ candidate, chờ approval |
| Scanner bắt buộc timeout, còn retry budget | PAUSE | Retry có giới hạn, không cấp quyền |
| Scanner bắt buộc hết retry budget | BLOCK hoặc PAUSE theo SLA | Ghi lỗi, chờ xử lý hoặc đóng gate |
| Artifact digest không khớp provenance | BLOCK | Quarantine, điều tra và tạo candidate hợp lệ |
| Finding vượt threshold không có waiver | BLOCK | Sửa finding, scan lại |
| Finding có waiver hợp lệ và đúng digest | CONTINUE có điều kiện | Ghi waiver và theo dõi SLA |
| Advisory scanner không bắt buộc lỗi | CONTINUE kèm cảnh báo | Ghi rõ thiếu dữ liệu advisory |
| Approval hết hạn | PAUSE/EXPIRED | Yêu cầu approval mới |
| Artifact bị revoke sau khi pass | BLOCK | Ngăn promotion/deploy và xử lý incident |

### Policy pseudocode

```text
decision = BLOCK

if subject_digest is missing:
    decision = BLOCK
elif required_evidence is incomplete:
    decision = PAUSE
elif evaluator_error and gate_is_required:
    decision = PAUSE
elif signature_invalid or provenance_subject_mismatch:
    decision = BLOCK
elif artifact_is_revoked or quarantined:
    decision = BLOCK
elif blocking_findings_exist and no_valid_waiver:
    decision = BLOCK
elif required_approval_missing:
    decision = PAUSE
elif evidence_is_stale:
    decision = PAUSE
else:
    decision = CONTINUE

record(decision, subject_digest, policy_version, evidence_refs, reason_codes)
```

Đây là ví dụ logic. Policy thực tế cần xác định rõ ưu tiên khi có nhiều điều kiện cùng lúc, ví dụ một artifact vừa thiếu approval vừa có signature sai thì kết quả cuối phải là BLOCK, không chỉ PAUSE. Việc phân loại reason code cần giữ lại mọi finding quan trọng dù decision cuối có một trạng thái duy nhất.

### Ưu tiên quyết định

Một thứ tự ưu tiên hữu ích:

1. BLOCK nếu có vi phạm integrity, revoke hoặc policy cấm.
2. PAUSE nếu thiếu evidence, chờ approval hoặc evaluator tạm thời không khả dụng.
3. CONTINUE chỉ khi tất cả điều kiện bắt buộc đã đạt.
4. SKIPPED chỉ khi policy xác định gate không áp dụng.
5. ERROR không được tự chuyển thành pass; ánh xạ theo fail behavior đã định.

Nếu có nhiều lỗi, lưu danh sách reason code đầy đủ. Quyết định cuối không được che mất nguyên nhân có mức rủi ro cao hơn.

## 14. Audit, quan sát và báo cáo gate

### Decision record cần có

Mỗi lần đánh giá cần lưu:

- Gate ID và policy ID/version.
- Pipeline run, job và workflow definition.
- Repository, source revision và actor.
- Artifact/deployment subject digest.
- Evidence reference, digest và timestamp.
- Evaluator identity và phiên bản công cụ.
- Decision: CONTINUE, PAUSE, BLOCK, ERROR hoặc SKIPPED.
- Reason code và policy clause.
- Approval/waiver reference và thời hạn.
- Thời gian bắt đầu/kết thúc và correlation ID.
- Hành động downstream được cấp hoặc bị từ chối.

Lưu record ngoài runner và bảo vệ khỏi sửa/xóa bởi job đang được đánh giá. Không ghi token, private key hoặc secret value vào log.

### Metrics vận hành

Theo dõi:

- Tỷ lệ pass/pause/block theo gate và repository.
- Thời gian chờ approval.
- Scanner timeout/error và retry count.
- Finding theo severity và tuổi.
- Số waiver đang mở, sắp hết hạn và quá hạn.
- Số lần bypass/break-glass.
- Artifact bị revoke sau khi pass.
- Tỷ lệ promotion/deployment dùng digest đã pin.
- Tỷ lệ gate bị skip và lý do.

Metrics giúp phát hiện gate quá chậm, policy quá rộng hoặc quy trình waiver bị lạm dụng. Không tối ưu chỉ theo tỷ lệ pass; mục tiêu là quyết định chính xác và có thể kiểm toán.

### Cảnh báo cần thiết

- Gate bắt buộc bị skip hoặc evaluator không chạy.
- ERROR/timeout bị ánh xạ thành CONTINUE.
- Approval được tạo bởi principal không hợp lệ.
- Waiver vượt hạn hoặc áp dụng sai digest.
- Artifact thay đổi sau gate.
- Có đường deploy không đi qua required gate.
- Gate policy bị sửa mà không có review.
- Break-glass được sử dụng hoặc quyền production được cấp ngoài luồng.

## 15. Xử lý sự cố khi gate quyết định sai

### Khi pipeline tiếp tục sai

Nếu artifact đã được cho phép dù lẽ ra phải block:

1. Dừng promotion và deployment tiếp theo.
2. Xác định digest, môi trường và các consumer đã nhận artifact.
3. Thu hồi credential downstream nếu vẫn còn hiệu lực.
4. Quarantine artifact và bằng chứng liên quan.
5. Kiểm tra policy version, evaluator output và decision record.
6. Xác định lỗi do evidence thiếu, threshold sai, bypass hay race condition.
7. Đánh giá deployment đã chạy; rollback hoặc redeploy theo incident policy.
8. Sửa policy và thêm test regression.
9. Xác minh mọi đường deploy khác áp dụng policy mới.
10. Ghi nhận phạm vi ảnh hưởng và phê duyệt đóng incident.

### Khi pipeline bị block sai

False positive hoặc lỗi evaluator có thể gây gián đoạn. Xử lý bằng:

- Giữ nguyên evidence và decision record.
- Xác minh subject digest và kết quả công cụ.
- Để owner/approver có thẩm quyền xác nhận finding hoặc exception.
- Dùng waiver có scope và thời hạn nếu policy cho phép.
- Không sửa trực tiếp scan report hoặc xóa audit event.
- Cập nhật rule/test nếu policy thực sự sai.
- Chạy lại gate với policy version đã được phê duyệt.

Không tạo bypass lâu dài để xử lý một lỗi scanner đơn lẻ.

### Khi gate service bị xâm nhập

Nếu policy engine, scanner service, signing service hoặc approval system có dấu hiệu bị compromise:

- Tạm dừng gate/deploy phụ thuộc vào dịch vụ đó.
- Thu hồi identity/token liên quan.
- Bảo toàn log và bằng chứng ngoài hệ thống bị ảnh hưởng.
- Xác định khoảng thời gian decision có thể không đáng tin.
- Rà soát artifact đã được cho phép trong khoảng thời gian đó.
- Xác minh lại bằng verifier hoặc trust root độc lập.
- Khôi phục service từ cấu hình/image đã xác minh.
- Cập nhật policy và quy trình kiểm soát thay đổi.

## 16. Ví dụ: release gate trước khi cấp quyền production

Giả sử một image candidate đã được build và scan. Pipeline cần quyết định có cho phép promotion và deploy production hay không.

Quy trình:

1. Lấy artifact theo digest, không dùng tag mutable.
2. Xác minh signature và provenance subject digest.
3. Kiểm tra builder identity, source revision và workflow definition.
4. Xác minh SBOM và scan report đều tham chiếu cùng digest.
5. Kiểm tra finding theo threshold và waiver còn hiệu lực.
6. Kiểm tra artifact chưa bị revoke/quarantine.
7. Kiểm tra production approval, change record và maintenance window.
8. Nếu thiếu approval, chuyển PAUSE và không cấp production credential.
9. Khi approval đến, xác minh approver, thời hạn, environment và digest rồi đánh giá lại gate.
10. Nếu mọi điều kiện đạt, ghi CONTINUE và cấp workload identity production ngắn hạn.
11. Deploy job sử dụng digest đã được phê duyệt.
12. Ghi deployment record và chạy post-deployment health gate.
13. Nếu digest hoặc evidence thay đổi trước deploy, BLOCK và yêu cầu đánh giá lại.

Mô hình luồng:

```mermaid
flowchart TD
    START["Candidate artifact + digest"] --> EVID["Collect provenance, signature, scan and test evidence"]
    EVID --> CHECK{"Evidence complete and valid?"}
    CHECK -->|No, can be obtained| PAUSE["PAUSE: wait or retry"]
    CHECK -->|Integrity/policy violation| BLOCK["BLOCK: quarantine and remediate"]
    CHECK -->|Yes| FIND{"Blocking finding?"}
    FIND -->|Yes, no valid waiver| BLOCK
    FIND -->|Needs owner decision| PAUSE
    FIND -->|No| APPROVAL{"Required approval present?"}
    APPROVAL -->|No| PAUSE
    APPROVAL -->|Yes| RECHECK["Revalidate digest, freshness and policy"]
    RECHECK -->|Changed or expired| BLOCK
    RECHECK -->|Still valid| CONTINUE["CONTINUE: issue scoped production identity"]
    CONTINUE --> DEPLOY["Deploy pinned digest"]
    DEPLOY --> POST["Post-deployment health gate"]
```

Nếu approval không đến trước timeout, gate hết hạn và không tự triển khai. Nếu cần tiếp tục sau đó, tạo approval mới và đánh giá lại evidence theo policy hiện hành.

## 17. Kiểm thử security gate

Kiểm thử policy như kiểm thử mã nguồn. Mỗi rule cần có case pass, pause, block, error và expiration tương ứng.

| Tình huống kiểm thử | Kết quả mong đợi |
|---|---|
| Tất cả evidence bắt buộc hợp lệ và đúng digest | CONTINUE |
| Thiếu scan report bắt buộc | PAUSE hoặc BLOCK theo policy, không CONTINUE |
| Scanner timeout | PAUSE/retry có giới hạn hoặc BLOCK khi hết SLA |
| Scanner advisory lỗi | CONTINUE kèm cảnh báo nếu policy cho phép |
| Signature không hợp lệ | BLOCK |
| Signer không nằm trong allowlist | BLOCK |
| Provenance subject digest khác artifact | BLOCK |
| Finding vượt threshold không có waiver | BLOCK |
| Finding có waiver hợp lệ, đúng digest và chưa hết hạn | CONTINUE có điều kiện |
| Waiver hết hạn | BLOCK hoặc PAUSE để xin quyết định mới |
| Approval thiếu | PAUSE |
| Approval sai environment hoặc sai digest | BLOCK |
| Artifact bị revoke sau khi gate pass | BLOCK và thu hồi quyền downstream |
| Tag di chuyển sau khi scan | Digest revalidation phát hiện, BLOCK |
| Policy engine không khả dụng | Không cấp quyền; PAUSE/BLOCK theo policy |
| Retry tạo duplicate promotion request | Idempotency ngăn side effect trùng |
| Gate bị skip qua nhánh workflow khác | Control plane/admission policy từ chối |
| Job cố tự ghi decision CONTINUE | Service identity/policy chặn |
| Evidence stale khi resume | Đánh giá lại, không tự CONTINUE |
| Post-deployment health check thất bại | Dừng rollout hoặc rollback theo policy |

### Tiêu chí chấp nhận

- Ba quyết định CONTINUE, PAUSE và BLOCK có semantics rõ ràng.
- Gate bắt buộc không fail open khi evaluator lỗi hoặc thiếu evidence.
- Subject được xác định bằng immutable digest/revision.
- Evidence có nguồn, freshness, signature và subject liên kết rõ ràng.
- Policy có owner, version, scope và test case.
- Timeout, retry và resume có giới hạn, idempotency và revalidation.
- Approval/waiver gắn với digest, environment, owner và expiry.
- Downstream credential chỉ được cấp sau CONTINUE và có scope tối thiểu.
- Mọi đường deploy hoặc promotion đều đi qua enforcement point.
- Decision record và audit log có thể truy xuất độc lập.
- Các case pass, pause, block, error, stale và bypass đều được kiểm thử.

## 18. Checklist review điều kiện tiếp tục, tạm dừng hoặc chặn

- [ ] Đã xác định subject của gate bằng commit, digest hoặc deployment config revision.
- [ ] Đã liệt kê evidence bắt buộc và nguồn phát hành evidence.
- [ ] CONTINUE chỉ xảy ra khi tất cả điều kiện bắt buộc đạt.
- [ ] PAUSE giữ nguyên subject và không cấp quyền downstream.
- [ ] BLOCK có reason code, owner và hướng xử lý.
- [ ] ERROR/timeout/thiếu dữ liệu không bị ánh xạ thành pass.
- [ ] Retry có giới hạn, backoff và idempotency.
- [ ] Resume kiểm tra lại digest, freshness, policy và approval.
- [ ] Gate policy có version, owner, scope và review date.
- [ ] Threshold theo rủi ro và waiver có scope/thời hạn rõ ràng.
- [ ] Manual approval gắn với digest và environment cụ thể.
- [ ] Waiver được phê duyệt độc lập và có thể revoke.
- [ ] Control plane/admission boundary thực thi gate ngoài workflow chưa tin cậy.
- [ ] Mọi nhánh DAG và đường deploy đều phải qua gate tương ứng.
- [ ] Artifact được pin bằng digest để tránh TOCTOU sau gate.
- [ ] Downstream identity chỉ được cấp sau decision hợp lệ.
- [ ] Audit record lưu evidence, policy version, decision, principal và timestamp.
- [ ] Có cảnh báo cho bypass, fail-open, waiver quá hạn và artifact thay đổi.
- [ ] Đã kiểm thử pass, pause, block, error, timeout, stale evidence và recovery.

Điều kiện tiếp tục, tạm dừng hoặc chặn pipeline phải được định nghĩa thành policy có thể thực thi và kiểm toán. CONTINUE chỉ cấp quyền khi bằng chứng hợp lệ gắn với đúng subject; PAUSE giữ pipeline ở ranh giới an toàn trong lúc chờ xử lý; BLOCK ngăn artifact hoặc thay đổi vi phạm policy đi tiếp. Khi evaluator có hành vi fail-closed, approval/waiver được giới hạn, mọi đường triển khai đều qua enforcement point và decision record được lưu bền vững, security gate trở thành cơ chế kiểm soát đáng tin cậy xuyên suốt CI/CD.
