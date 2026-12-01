# Liên kết mỗi tiêu chí với bằng chứng và người chịu trách nhiệm

Một Operational Readiness Review (ORR) có thể có hàng chục tiêu chí: ownership, SLI/SLO, capacity, alert, runbook, backup/restore, security, incident response và release readiness. Nếu mỗi tiêu chí chỉ có một ô đánh dấu “đã hoàn thành”, reviewer không thể biết kết luận dựa trên dữ liệu nào, dữ liệu có đúng service production hay không, ai xác nhận và ai chịu trách nhiệm khi bằng chứng thiếu hoặc đã cũ. Một thư mục chứa nhiều dashboard, ảnh chụp và ticket cũng chưa tạo thành một hồ sơ có thể kiểm tra nếu không có liên kết rõ ràng giữa yêu cầu, kết quả và người sở hữu.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, tài liệu và evidence là cơ sở để quyết định một dịch vụ có đủ khả năng được vận hành an toàn hay chưa. Bài học này hướng dẫn cách chuyển yêu cầu thành tiêu chí có thể kiểm chứng, liên kết tiêu chí với risk và phương pháp xác minh, xây dựng evidence register, phân công producer/owner/reviewer/approver, đánh giá chất lượng và độ mới của bằng chứng, bảo vệ tính toàn vẹn và quyền truy cập, xử lý gap/exception, rồi tổng hợp hồ sơ phục vụ ORR. Mục tiêu là để mỗi kết luận có thể truy ngược đến bằng chứng cụ thể và người chịu trách nhiệm, đồng thời có thể cập nhật khi service thay đổi.

## 1. Vì sao phải liên kết tiêu chí, bằng chứng và owner?

Tiêu chí cho biết điều kiện nào cần đạt. Bằng chứng cho biết điều kiện đó đã được kiểm tra như thế nào và kết quả ra sao. Owner chịu trách nhiệm bảo đảm tiêu chí và bằng chứng luôn đúng với service trong phạm vi của họ. Ba thành phần này phải được liên kết trực tiếp.

Ví dụ, tiêu chí “có thể khôi phục database trong RTO đã cam kết” không được chứng minh chỉ bằng một policy ghi rằng backup chạy hằng ngày. Cần có bằng chứng backup phù hợp, restore exercise trong môi trường đại diện, thời gian thực tế, kết quả integrity check và người chịu trách nhiệm xác nhận. Nếu bằng chứng chỉ thuộc staging hoặc đã cũ so với kiến trúc production hiện tại, tiêu chí vẫn chưa được chứng minh.

Liên kết rõ giúp:

- Reviewer biết chính xác cần xem gì để đánh giá một tiêu chí.
- Owner biết bằng chứng nào phải duy trì và khi nào cần cập nhật.
- Nhóm phát hiện sớm tiêu chí chưa có test hoặc evidence chưa đủ.
- Tránh dùng một artifact chung để đánh dấu đạt cho nhiều điều kiện khác nhau.
- Theo dõi thay đổi của service và biết kết luận nào cần đánh giá lại.
- Giảm thời gian tìm kiếm trong ORR, audit, incident review và handover.
- Tách bạch kết quả đã xác minh với giả định, kế hoạch hoặc lời cam kết.

### 1.1. Ba câu hỏi cần trả lời cho từng tiêu chí

1. **Điều kiện nào phải đúng?** Viết tiêu chí cụ thể, có phạm vi và ngưỡng nếu cần.
2. **Bằng chứng nào chứng minh điều đó?** Nêu nguồn, cách kiểm tra, thời điểm và kết quả mong đợi.
3. **Ai chịu trách nhiệm?** Chỉ định owner, người thu thập, reviewer và approver theo authority matrix.

Nếu thiếu một trong ba câu trả lời, tiêu chí chưa sẵn sàng để đưa ra kết luận ORR.

### 1.2. Phân biệt tài liệu, evidence và assertion

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Requirement | Điều tổ chức hoặc service phải đáp ứng. | Database phải có khả năng phục hồi trong RTO đã duyệt. |
| Criterion | Điều kiện có thể kiểm tra để xác nhận requirement. | Restore test đạt trong RTO và data integrity check pass. |
| Method/test | Cách thu thập và đánh giá kết quả. | Thực hiện restore từ backup production-equivalent vào môi trường cô lập. |
| Evidence | Artifact hoặc record ghi lại kết quả thực tế. | Restore report, timestamps, integrity result và run ID. |
| Assertion | Nhận định của một người hoặc nhóm. | “Nhóm database xác nhận restore hoạt động.” |
| Decision | Kết luận theo thẩm quyền dựa trên evidence và risk. | Tiêu chí đạt; service owner và ORR approver chấp nhận. |

Assertion có thể là một phần của evidence nếu được ghi nhận có nguồn và người xác nhận, nhưng không nên thay thế test result khi có thể kiểm tra trực tiếp. Kế hoạch test hoặc runbook mô tả cách làm, không chứng minh test đã chạy thành công.

## 2. Xây dựng chuỗi truy vết từ yêu cầu đến quyết định

Mỗi tiêu chí nên nằm trong một chuỗi có thể truy ngược. Chuỗi này giúp phát hiện requirement chưa có tiêu chí, tiêu chí chưa có test, test không tạo evidence hoặc evidence không có người review.

```mermaid
flowchart TD
    A[Requirement / Policy] --> B[Risk và phạm vi service]
    B --> C[Acceptance criterion có ID]
    C --> D[Verification method / Test]
    D --> E[Evidence artifact / Record]
    E --> F[Owner và reviewer xác nhận]
    F --> G[ORR decision]
    G --> H[Gap / Exception / Action]
    H --> I[Retest và cập nhật evidence]
    I --> E
```

### 2.1. Requirement

Requirement có thể đến từ:

- Business impact analysis và critical user journey.
- Service policy, security baseline và architecture standard.
- SLI/SLO, RTO/RPO và capacity objective.
- Contract, regulatory obligation hoặc vendor requirement.
- Incident/postmortem và risk register.
- Change/release policy và support model.
- Operational Readiness Review checklist.

Ghi nguồn, version, phạm vi áp dụng và owner của requirement. Không sao chép yêu cầu vào checklist mà bỏ mất liên kết đến policy hoặc quyết định gốc.

### 2.2. Risk và phạm vi

Giải thích vì sao requirement quan trọng đối với service. Nêu component, region, tenant, data flow, user journey hoặc operation chịu tác động. Phạm vi giúp reviewer biết evidence nào phải bao phủ.

### 2.3. Acceptance criterion

Viết điều kiện có thể quan sát, đo hoặc kiểm tra. Tránh câu mơ hồ như “monitoring tốt”, “backup đầy đủ”, “security ổn” hoặc “đã có runbook”. Một tiêu chí tốt nêu trạng thái cần đạt, đối tượng, điều kiện và bằng chứng được chấp nhận.

Ví dụ:

- Chưa rõ: “Có alert cho API quan trọng.”
- Rõ hơn: “Các critical journey đã có alert theo SLI đã duyệt; alert route tới primary on-call, có runbook link và đã kiểm thử notification trong môi trường được phê duyệt.”

### 2.4. Verification method

Chỉ rõ cách kiểm tra: inspection, demonstration, test, query, sampling, review hoặc xác nhận từ owner có thẩm quyền. Nêu environment, data set, thời điểm, expected result và điều kiện pass/fail.

### 2.5. Evidence và decision

Evidence phải trỏ đến artifact cụ thể và ghi kết quả. Reviewer đánh giá evidence theo tiêu chí; approver đưa ra quyết định theo authority matrix. Nếu có gap, decision phải ghi trạng thái, risk, owner, deadline và điều kiện retest.

## 3. Viết tiêu chí có thể kiểm chứng

Tiêu chí tốt cần đủ cụ thể để hai reviewer độc lập có thể hiểu và đánh giá gần như cùng một cách.

### 3.1. Cấu trúc tiêu chí

Một cấu trúc thực dụng:

> Với **đối tượng/phạm vi**, khi **điều kiện kiểm tra**, hệ thống phải **đạt trạng thái/ngưỡng**; kết quả được chứng minh bằng **loại evidence** và được **vai trò có thẩm quyền** xác nhận.

Ví dụ:

| Chủ đề | Tiêu chí mơ hồ | Tiêu chí có thể kiểm chứng |
|---|---|---|
| Ownership | Có owner. | Mỗi critical component có service/technical owner, backup contact và escalation path được xác nhận trong service catalog. |
| SLO | Có SLO. | Critical user journey có SLI definition, SLO target, measurement window, dashboard và owner đã review. |
| Alert | Alert hoạt động. | Alert critical đã được test end-to-end, tới đúng rotation và mở được runbook liên quan. |
| Capacity | Đủ tải. | Load test ở profile đã duyệt đạt throughput/latency target và còn headroom theo capacity policy. |
| Backup | Có backup. | Backup nằm trong retention scope và restore exercise gần nhất đạt RTO/RPO cùng integrity check. |
| Security | Đã review security. | Threat/risk findings có disposition; critical finding được đóng hoặc có exception hợp lệ. |
| Runbook | Có runbook. | On-call khác người viết thực hiện được procedure trong rehearsal và đạt expected result. |

### 3.2. Gán ID duy nhất

Mỗi criterion cần ID ổn định để liên kết ticket, evidence và decision. Ví dụ:

- `OWN-01`: ownership và escalation.
- `SLO-02`: SLI/SLO definition.
- `OBS-03`: alert routing và runbook.
- `CAP-04`: capacity test.
- `REC-05`: backup/restore validation.
- `SEC-06`: security findings.

Không tái sử dụng ID cho tiêu chí khác sau khi đã có evidence hoặc audit history. Nếu nội dung thay đổi đáng kể, tạo version hoặc ID mới theo quy tắc quản lý tài liệu.

### 3.3. Phân loại criticality

Có thể dùng các mức:

- **Blocking/Critical:** không đạt thì không được go-live hoặc không được thực hiện operation tương ứng.
- **High:** cần hoàn thành trước mốc đã định hoặc có exception được phê duyệt rõ ràng.
- **Medium:** có thể theo dõi bằng action plan nếu không làm tăng risk vượt tolerance.
- **Informational:** cần ghi nhận để tham khảo hoặc cải tiến.

Phân loại phải theo policy và risk appetite của tổ chức. Không tự ý hạ mức critical để đạt điều kiện go-live.

### 3.4. Tiêu chí định lượng và định tính

Tiêu chí định lượng cần ghi đơn vị, nguồn, cửa sổ đo, percentile/aggregation, threshold và điều kiện sample đủ tin cậy. Tiêu chí định tính cần có rubric hoặc câu hỏi review để tránh đánh giá cảm tính.

Ví dụ capacity criterion cần nói rõ request profile, concurrency, data size, duration, environment, latency percentile và saturation limit. Một con số throughput không có test profile không đủ để so sánh.

### 3.5. Tránh tiêu chí không thể kiểm tra

Các từ như “đầy đủ”, “tốt”, “mạnh”, “sẵn sàng”, “phù hợp” cần được giải thích bằng điều kiện cụ thể. Nếu một yêu cầu không thể đo trực tiếp, xác định phương pháp review, reviewer có chuyên môn và bằng chứng cho thấy các câu hỏi bắt buộc đã được giải quyết.

## 4. Xác định loại evidence phù hợp

Evidence phải phù hợp với điều kiện cần chứng minh. Một screenshot có thể chứng minh giao diện dashboard tồn tại, nhưng không nhất thiết chứng minh alert được gửi đến người trực. Một policy có thể chứng minh quy trình được định nghĩa, nhưng không chứng minh người trực đã thực hành.

| Loại evidence | Dùng để chứng minh | Ví dụ |
|---|---|---|
| Configuration/state | Cấu hình hoặc trạng thái đã được áp dụng. | Alert rule, IAM policy, retention config, replica count. |
| Test result | Hành vi thực tế dưới điều kiện kiểm tra. | Load test, restore test, synthetic journey, failover exercise. |
| Operational record | Hoạt động đã diễn ra. | Incident timeline, maintenance log, on-call handover. |
| Monitoring data | Trạng thái đo được trong một khoảng thời gian. | SLI dashboard, capacity trend, queue age. |
| Document/runbook | Quy trình, design hoặc trách nhiệm được mô tả. | Service overview, runbook, escalation matrix. |
| Approval/decision | Quyết định được đưa ra đúng thẩm quyền. | Change approval, risk acceptance, ORR sign-off. |
| Inventory/manifest | Đối tượng và phiên bản trong phạm vi. | Asset inventory, deployment manifest, SBOM. |
| External/vendor record | Thông tin xác nhận từ bên thứ ba. | Vendor case, support policy, maintenance notice. |
| Interview/walkthrough | Người thực hiện hiểu quy trình và có thể giải thích. | On-call walkthrough có reviewer và kết quả ghi nhận. |

### 4.1. Dùng nhiều evidence khi một artifact chưa đủ

Một criterion có thể cần nhiều loại bằng chứng. Ví dụ, backup readiness có thể cần backup policy, job history, restore test, integrity result và RTO measurement. Mỗi artifact chứng minh một phần; reviewer cần kiểm tra sự liên kết giữa chúng.

### 4.2. Phân biệt evidence trực tiếp và gián tiếp

Evidence trực tiếp ghi nhận kết quả của phép kiểm tra tiêu chí. Evidence gián tiếp cung cấp ngữ cảnh hoặc hỗ trợ kết luận. Ví dụ, runbook là bằng chứng gián tiếp cho khả năng on-call xử lý; rehearsal record là bằng chứng trực tiếp hơn cho việc người trực có thể thực hiện.

### 4.3. Không thay evidence bằng cam kết

“Sẽ hoàn thành trước go-live”, “vendor đã hứa”, “nhóm đã kiểm tra” hoặc “không có issue” là các nhận định cần được làm rõ. Nếu chưa có artifact, ghi trạng thái `pending` hoặc `not_verified`; không đánh dấu `pass`.

## 5. Đánh giá chất lượng bằng chứng

Một artifact có tồn tại vẫn có thể không đủ tin cậy. Reviewer cần kiểm tra evidence có liên quan, đầy đủ, xác thực, toàn vẹn, mới và có thể truy vết hay không.

### 5.1. Các thuộc tính chất lượng

| Thuộc tính | Câu hỏi kiểm tra |
|---|---|
| Relevance | Artifact có trực tiếp hỗ trợ criterion đang đánh giá không? |
| Scope | Đúng service, environment, region, tenant, version và component không? |
| Completeness | Có đủ bước, kết quả, sample, exception và limitation không? |
| Authenticity | Nguồn có đáng tin cậy và xác định được người/hệ thống tạo không? |
| Integrity | Artifact có bị sửa hoặc mất nội dung sau khi tạo không? |
| Timeliness | Evidence còn mới so với trạng thái hiện tại và yêu cầu không? |
| Reproducibility | Có thể lặp lại phương pháp hoặc truy vấn để kiểm tra kết quả không? |
| Traceability | Có ID, timestamp, source và liên kết tới criterion/decision không? |
| Readability | Reviewer có thể hiểu artifact và kết quả mà không cần người tạo giải thích riêng không? |
| Independence | Người review có đủ độc lập với người thực hiện để phát hiện sai sót không? |

### 5.2. Xác minh nguồn và provenance

Ghi nguồn gốc evidence: hệ thống tạo, query/report, actor hoặc workload identity, workflow/test version, timestamp/timezone, environment và cách thu thập. Nếu evidence được export hoặc chụp màn hình, giữ reference đến nguồn gốc khi có thể.

### 5.3. Tính toàn vẹn

Với artifact quan trọng, dùng storage có access control, version history và audit. Có thể lưu checksum/hash để phát hiện thay đổi sau khi thu thập. Hash chỉ chứng minh nội dung không thay đổi so với digest đã lưu; nó không tự chứng minh dữ liệu ban đầu đúng hoặc nguồn tạo đáng tin cậy.

### 5.4. Độ mới và thời hạn hiệu lực

Evidence cần có `captured_at` và, khi phù hợp, `valid_until` hoặc freshness policy. Không có một thời hạn chung cho mọi loại bằng chứng.

| Loại evidence | Yếu tố quyết định độ mới |
|---|---|
| Ownership/contact | Thay đổi nhân sự, rotation, team hoặc escalation path. |
| SLI/SLO/dashboard | Thay đổi metric definition, traffic profile, instrumentation hoặc target. |
| Capacity/load test | Thay đổi code, topology, instance size, data volume hoặc traffic forecast. |
| Backup/restore | Thay đổi database, retention, encryption key, backup pipeline hoặc RPO/RTO. |
| Security review | Thay đổi attack surface, dependency, privilege, threat hoặc policy. |
| Vendor support | Contract, product edition, version hoặc lifecycle notice thay đổi. |
| Runbook/rehearsal | Thay đổi quy trình, tool, quyền hoặc kiến trúc. |

Evidence quá cũ so với change hiện tại phải được đánh giá lại. Không chỉ dựa vào ngày tháng; một artifact mới tạo vẫn có thể sai scope hoặc dùng test profile không đại diện.

### 5.5. Evidence không đạt chất lượng

Phân loại lý do:

- `missing`: chưa có artifact.
- `stale`: đã quá thời hạn hoặc không phản ánh cấu hình hiện tại.
- `wrong_scope`: sai service/environment/region/version.
- `incomplete`: thiếu kết quả, sample hoặc phần quan trọng.
- `unverified_source`: không xác minh được nguồn.
- `integrity_failed`: hash/version/audit cho thấy nội dung không đáng tin.
- `ambiguous`: không thể xác định trạng thái hoặc kết luận.

Mỗi trạng thái cần action, owner và due date. Không tự động chuyển sang `pass` khi có link file.

## 6. Phân công người chịu trách nhiệm

Một criterion có thể liên quan đến nhiều vai trò. Cần phân biệt người chịu trách nhiệm cuối cùng với người tạo artifact và người đánh giá artifact.

### 6.1. Các vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Criterion owner | Đảm bảo criterion rõ, đúng phạm vi và được duy trì. |
| Evidence producer | Thực hiện test/inspection và tạo artifact. |
| Evidence custodian | Quản lý vị trí lưu, quyền truy cập, version và retention. |
| Reviewer | Đánh giá relevance, scope, completeness, freshness và kết quả. |
| Approver/decision owner | Chấp nhận kết quả, risk hoặc exception trong thẩm quyền. |
| Service owner | Chịu trách nhiệm readiness tổng thể của service. |
| ORR coordinator | Theo dõi coverage, gap, deadline và tổng hợp review package. |

Một người có thể giữ nhiều vai trò ở tiêu chí rủi ro thấp nếu policy cho phép. Với tiêu chí critical hoặc quyết định risk acceptance, nên tách producer và approver để giảm xung đột lợi ích.

### 6.2. Owner phải cụ thể

Tránh ghi owner là “DevOps”, “Platform” hoặc “Team” mà không có nhóm chịu trách nhiệm và contact path. Record nên có:

- Role/team chịu trách nhiệm.
- Primary contact hoặc queue có thể nhận việc.
- Backup/escalation contact.
- Phạm vi service/component.
- Trách nhiệm duy trì evidence.
- Thời hạn phản hồi hoặc review nếu policy quy định.

Không nhất thiết đưa thông tin cá nhân nhạy cảm vào hồ sơ ORR. Dùng team alias, service catalog reference hoặc contact group được quản lý.

### 6.3. RACI cho evidence lifecycle

| Hoạt động | Criterion owner | Producer | Reviewer | Approver | ORR coordinator |
|---|---|---|---|---|---|
| Viết criterion | A/R | C | C | I | C |
| Thiết kế test | A | R | C | I | I |
| Thu thập evidence | A | R | I | I | I |
| Lưu và bảo vệ artifact | A | R | C | I | I |
| Review chất lượng | C | C | A/R | I | I |
| Chấp nhận exception | C | I | C | A/R | I |
| Tổng hợp ORR | C | I | C | A | R |
| Theo dõi gap | A/R | C | C | I | R |

RACI phải được điều chỉnh theo governance thực tế. Không gán A cho nhiều vai trò nếu policy yêu cầu một accountable owner duy nhất.

### 6.4. Người chịu trách nhiệm duy trì sau ORR

Evidence không chỉ phục vụ ngày review. Mỗi criterion cần owner tiếp tục duy trì khi release, dependency, staffing, SLO hoặc security posture thay đổi. Ghi rõ event nào khiến evidence phải được làm mới.

## 7. Thiết kế Evidence Register

Evidence register là danh mục liên kết criterion với artifact và trách nhiệm. Có thể triển khai bằng ticketing system, spreadsheet được kiểm soát, service catalog hoặc evidence management platform. Công cụ không quan trọng bằng schema và cách vận hành thống nhất.

### 7.1. Trường tối thiểu

| Trường | Nội dung |
|---|---|
| Criterion ID | ID ổn định của tiêu chí. |
| Requirement/risk reference | Nguồn yêu cầu và risk liên quan. |
| Criterion statement | Điều kiện cần đạt. |
| Criticality | Blocking, high, medium hoặc informational theo policy. |
| Verification method | Test, inspection, demonstration, query hoặc review. |
| Evidence ID | ID của artifact/record. |
| Evidence link/location | Vị trí lưu có access control. |
| Evidence type/source | Loại artifact và hệ thống tạo. |
| Scope | Service, environment, region, tenant, version/component. |
| Captured at / valid until | Thời điểm thu thập và hạn hiệu lực nếu có. |
| Producer | Người/nhóm tạo bằng chứng. |
| Criterion owner | Người/nhóm duy trì tiêu chí. |
| Reviewer | Người đánh giá chất lượng và kết quả. |
| Result/status | Pass, fail, partial, pending, not applicable hoặc exception. |
| Finding/action | Gap, owner, due date và retest. |
| Decision reference | ORR decision hoặc risk acceptance liên quan. |

### 7.2. Một criterion có thể cần nhiều evidence

Cho phép liên kết nhiều evidence ID với một criterion và một evidence có thể hỗ trợ nhiều criterion nếu phạm vi và nội dung thực sự phù hợp. Khi dùng chung, ghi rõ phần nào của artifact hỗ trợ từng tiêu chí. Không đánh dấu đạt hàng loạt chỉ vì cùng trỏ đến một dashboard tổng.

### 7.3. Một evidence không tự quyết định status

Evidence register phải phân biệt:

- Artifact đã được thu thập.
- Artifact đã được reviewer kiểm tra.
- Criterion đã đạt.
- Exception đã được phê duyệt.
- ORR đã đưa ra quyết định tổng thể.

Các trạng thái này không thể thay thế cho nhau. Link tồn tại không đồng nghĩa evidence hợp lệ; evidence hợp lệ không nhất thiết chứng minh toàn bộ criterion; criterion đạt không tự động có nghĩa ORR đã go.

### 7.4. Ví dụ ma trận truy vết

| Criterion | Verification | Evidence | Owner | Reviewer | Trạng thái ví dụ |
|---|---|---|---|---|---|
| OWN-01: ownership | Kiểm tra service catalog và escalation test. | Owner record + test notification. | Service owner | Operations lead | Pass |
| SLO-02: SLO | Review definition và query dashboard. | SLI/SLO spec + dashboard query. | SRE owner | SLO reviewer | Pass |
| OBS-03: alert | Trigger alert test trong scope được duyệt. | Alert event + page acknowledgement. | Observability owner | On-call lead | Pending |
| CAP-04: capacity | Load test theo profile đã duyệt. | Test report + resource metrics. | Platform owner | Performance reviewer | Pass |
| REC-05: restore | Restore exercise và integrity check. | Restore report + timing. | Data owner | Recovery reviewer | Fail |

Trạng thái trong bảng chỉ là ví dụ. Trong hồ sơ thật, phải liên kết evidence ID và record cụ thể.

## 8. Quản lý vị trí lưu, quyền truy cập và tính toàn vẹn

Evidence thường chứa thông tin kiến trúc, log, cấu hình, dữ liệu vận hành hoặc security finding. Cần bảo vệ artifact trong suốt vòng đời, từ lúc tạo đến lúc archive hoặc hết retention.

### 8.1. Chọn evidence repository

Repository nên hỗ trợ:

- Access control theo role/team và service scope.
- Version history hoặc immutable record cho evidence cần audit.
- Audit log cho read/write/share/delete.
- Search theo criterion ID, evidence ID, service và date.
- Link ổn định hoặc reference có thể truy cập trong ORR.
- Backup và retention policy.
- Export có kiểm soát khi audit hoặc review.
- Phân loại dữ liệu và hạn chế chia sẻ.

Không để evidence critical chỉ tồn tại trong máy cá nhân, chat riêng hoặc thư mục tạm không có backup.

### 8.2. Least privilege

- Producer được ghi vào khu vực evidence theo scope được giao.
- Reviewer có quyền đọc artifact cần review.
- Approver có quyền xem decision package và evidence liên quan.
- Chỉ custodian/administrator được thay đổi retention hoặc quyền chia sẻ theo policy.
- External vendor chỉ nhận phần evidence đã được phê duyệt và masking.

### 8.3. Bảo vệ dữ liệu nhạy cảm

Trước khi đưa log, trace, screenshot hoặc export vào ORR:

- Mask token, password, secret, private key và session identifier.
- Loại bỏ personal data hoặc customer payload không cần thiết.
- Giới hạn account, tenant, IP hoặc topology detail theo classification.
- Dùng secure reference thay vì đính kèm secret.
- Kiểm tra screenshot có vô tình hiển thị tab, notification hoặc dữ liệu khác không.
- Ghi rõ nếu evidence đã được redacted và ai thực hiện.

Redaction không được làm mất thông tin cần thiết để xác minh criterion. Nếu che một trường quan trọng, cung cấp cách reviewer được ủy quyền kiểm tra bản gốc.

### 8.4. Versioning và immutable evidence

Với evidence cần giữ lịch sử, tạo version mới thay vì âm thầm ghi đè. Lưu hash hoặc immutable timestamp nếu phù hợp. Nếu artifact phải được cập nhật do test lại, giữ cả bản cũ và bản mới cùng lý do thay đổi.

### 8.5. Retention và disposal

Retention phải theo policy, hợp đồng, pháp lý và audit requirement. Khi hết thời hạn, disposal phải được kiểm soát và ghi nhận; không xóa evidence đang liên quan đến incident, legal hold hoặc audit đang mở.

## 9. Quản lý độ mới và trigger cập nhật evidence

Evidence chỉ chứng minh trạng thái trong phạm vi và thời điểm đã ghi. Một thay đổi có thể làm mất hiệu lực của nhiều tiêu chí cùng lúc.

### 9.1. Trigger làm mới

- Release mới hoặc thay đổi cấu hình production.
- Thay đổi topology, region, network hoặc dependency.
- Thay đổi SLI/SLO, traffic profile hoặc capacity assumption.
- Thay đổi database schema, retention, backup hoặc encryption key.
- Thay đổi owner, on-call rotation hoặc support contract.
- Thay đổi security policy, identity, privilege hoặc threat model.
- Incident nghiêm trọng hoặc postmortem có finding liên quan.
- Vendor maintenance, deprecation, EOL/EOS hoặc API version change.
- Runbook/alert/automation thay đổi.
- Evidence vượt freshness window đã quy định.

### 9.2. Impact analysis khi evidence stale

Không phải mọi evidence đều cần làm mới sau mọi release. Xác định change có ảnh hưởng đến assumption, scope hoặc test result nào. Ghi mapping giữa change và criteria/evidence cần review lại.

### 9.3. Freshness policy

Freshness policy nên quy định:

- Loại evidence và criticality.
- Tuổi tối đa hoặc trigger làm mới.
- Người/nhóm xác định evidence còn hợp lệ.
- Cách xử lý khi quá hạn.
- Cần chạy lại test hay chỉ review thay đổi.
- Cách lưu lịch sử và liên kết bản mới.

Không tự đặt một chu kỳ chung như 30 hoặc 90 ngày cho mọi loại artifact. Chu kỳ phải theo volatility, risk và policy.

## 10. Review evidence và kết luận criterion

Reviewer cần thực hiện một đánh giá có cấu trúc. Không nên chỉ xem link và nhấn approve.

### 10.1. Checklist review

1. Criterion có rõ, đúng version và đúng phạm vi không?
2. Evidence có đúng service/environment/region/tenant/component không?
3. Nguồn và người tạo có xác định được không?
4. Phương pháp thu thập có phù hợp với criterion không?
5. Có đủ sample, result, timestamp và limitation không?
6. Evidence còn mới và phản ánh cấu hình hiện tại không?
7. Kết quả có đạt threshold/expected behavior không?
8. Có exception, skipped step hoặc failure bị che khuất không?
9. Có cần independent review hoặc retest không?
10. Kết luận, reviewer và thời điểm đã được ghi chưa?

### 10.2. Trạng thái criterion

| Trạng thái | Ý nghĩa |
|---|---|
| `not_started` | Chưa bắt đầu xác minh. |
| `in_progress` | Đang thu thập hoặc chạy test. |
| `pending_review` | Evidence đã có, chờ reviewer. |
| `pass` | Evidence phù hợp và criterion đạt. |
| `fail` | Test/evidence cho thấy criterion không đạt. |
| `partial` | Một phần scope đạt, phần khác chưa đạt hoặc chưa kiểm tra. |
| `not_applicable` | Có căn cứ cho thấy criterion không áp dụng và được reviewer chấp nhận. |
| `exception` | Chưa đạt hoặc chưa chứng minh, nhưng risk được chấp nhận có thời hạn đúng thẩm quyền. |
| `stale` | Evidence không còn đủ mới để hỗ trợ kết luận. |

Không dùng `not_applicable` để che thiếu evidence. Lý do N/A phải nêu phạm vi, căn cứ và người review. `exception` không tương đương `pass`.

### 10.3. Reviewer comment

Comment nên nêu:

- Evidence ID đã xem.
- Phạm vi và thời điểm được xác minh.
- Điều kiện đạt/chưa đạt.
- Limitation hoặc assumption.
- Finding/action cần xử lý.
- Tên role/team reviewer và timestamp.

### 10.4. Retest và closure

Khi criterion fail, tạo action có owner và due date. Sau khi sửa, thu thập evidence mới, liên kết với finding cũ và yêu cầu retest. Không sửa kết quả cũ thành pass mà xóa mất lịch sử.

## 11. Xử lý gap, exception và risk acceptance

Không phải mọi gap đều có thể xử lý trước cùng một mốc, nhưng mọi gap phải được nhìn thấy và quyết định theo thẩm quyền.

### 11.1. Finding record

Ghi:

- Finding ID và criterion liên quan.
- Mô tả gap, evidence hiện có và phần còn thiếu.
- Risk/impact nếu không xử lý.
- Criticality và priority.
- Owner, due date và milestone.
- Temporary control hoặc mitigation.
- Retest method và evidence cần có.
- Status, escalation và decision reference.

### 11.2. Risk acceptance

Risk acceptance cần mô tả residual risk, lý do chấp nhận, phạm vi, thời hạn, compensating control và người phê duyệt. Approver phải có authority theo policy. Acceptance không làm cho criterion kỹ thuật trở thành đạt; nó ghi nhận tổ chức chấp nhận risk trong một giới hạn.

### 11.3. Điều kiện exception

- Có lý do cụ thể và không chỉ là “chưa kịp làm”.
- Không vi phạm điều cấm pháp lý hoặc policy không thể waiver.
- Có owner chịu trách nhiệm và approver đúng cấp.
- Có expiry, review date và trigger thu hồi.
- Có compensating control được kiểm chứng.
- Có kế hoạch khắc phục và evidence để đóng exception.

### 11.4. Blocker và no-go

Các vấn đề về data integrity, security exposure, quyền kiểm soát, recovery critical hoặc khả năng phản ứng sự cố có thể là blocker theo policy. Nếu chưa có evidence đủ tin cậy, không nên mặc định criterion đạt. ORR decision owner phải ghi go/no-go hoặc điều kiện rõ ràng.

## 12. Tổng hợp hồ sơ phục vụ Operational Readiness Review

ORR package cần giúp reviewer đánh giá nhanh nhưng vẫn truy cập được chi tiết. Nên có summary và đường dẫn đến register/evidence gốc.

### 12.1. Thành phần ORR package

- Service overview, architecture và critical user journey.
- Scope, release/version và environment được review.
- Criteria register và requirement/risk traceability.
- Evidence register với owner, producer, reviewer và status.
- SLI/SLO, dashboard, alert routing và on-call readiness.
- Capacity/performance, backup/restore và continuity evidence.
- Security, access, vendor dependency và change readiness.
- Incident response, runbook, escalation và communication.
- Open finding, exception, residual risk và action plan.
- Decision log, approver và điều kiện go-live/hold.

### 12.2. Coverage summary

Tổng hợp số lượng criterion theo status, criticality và owner. Nêu riêng:

- Blocking criteria chưa đạt.
- Evidence missing/stale/wrong scope.
- Exception sắp hết hạn.
- Finding quá hạn.
- Tiêu chí chưa có reviewer.
- Tiêu chí cần retest sau change.

Không chỉ đưa một tỷ lệ “95% complete” nếu 5% còn lại chứa blocker critical. Coverage phải được đọc cùng criticality và risk.

### 12.3. Decision record

Ghi rõ:

- Quyết định: go, no-go, conditional go hoặc defer theo policy.
- Service/release/environment và thời điểm áp dụng.
- Criteria đạt, fail, partial và exception.
- Risk được chấp nhận và authority.
- Điều kiện phải hoàn tất trước go-live hoặc sau go-live.
- Owner, due date, monitoring và rollback/stop condition.
- Người tham dự, approver và timestamp.

### 12.4. Conditional go

Conditional go chỉ phù hợp khi policy cho phép và điều kiện còn lại không thuộc nhóm blocker không thể waiver. Điều kiện phải cụ thể, có owner, deadline, guardrail và hậu quả nếu không hoàn thành. Không dùng conditional go như cách trì hoãn việc quyết định risk.

## 13. Ví dụ xuyên suốt: Evidence cho backup và restore readiness

Một service xử lý đơn hàng cần chứng minh có thể khôi phục dữ liệu trong mục tiêu RTO/RPO đã duyệt.

### 13.1. Requirement và criterion

- Requirement: dữ liệu đơn hàng có thể phục hồi sau sự cố database.
- Risk: mất dữ liệu hoặc thời gian gián đoạn vượt tolerance.
- Criterion `REC-05`: restore từ backup thuộc scope production-equivalent hoàn thành trong RTO, đạt RPO và integrity checks đã định nghĩa.
- Method: restore exercise trong môi trường cô lập, đo thời gian và đối chiếu invariant.

### 13.2. Evidence cần liên kết

| Evidence ID | Artifact | Vai trò trong kết luận |
|---|---|---|
| `EV-REC-001` | Backup policy và retention configuration. | Chứng minh policy và scope được định nghĩa. |
| `EV-REC-002` | Backup catalog/job record. | Chứng minh backup cụ thể đã được tạo. |
| `EV-REC-003` | Restore exercise log và timestamps. | Chứng minh quy trình restore thực tế đã chạy. |
| `EV-REC-004` | Integrity/reconciliation report. | Chứng minh dữ liệu sau restore đáp ứng invariant. |
| `EV-REC-005` | Reviewer sign-off. | Ghi nhận kết luận và limitation. |

### 13.3. Owner và reviewer

Data platform team tạo backup/restore evidence; database owner chịu trách nhiệm criterion; recovery reviewer đánh giá kết quả và scope; service owner xác nhận tác động nghiệp vụ; ORR approver đưa ra quyết định tổng thể.

### 13.4. Khi test fail

Nếu restore vượt RTO hoặc integrity check không đạt, criterion là `fail`. Nhóm tạo finding, xác định nguyên nhân, owner và retest date. Không dùng backup job success để thay thế restore test. Nếu policy cho phép exception, ghi residual risk và compensating control; exception không biến criterion thành pass.

## 14. Ví dụ ma trận evidence cho Operational Readiness

| Domain | Criterion | Evidence mẫu | Owner chính |
|---|---|---|---|
| Ownership | Có owner và escalation path. | Service catalog, RACI, contact test. | Service owner |
| SLI/SLO | Critical journey có SLI/SLO đo được. | SLO spec, query, dashboard. | SRE/service owner |
| Observability | Alert tới đúng người và có runbook. | Alert test, routing record, runbook. | Observability owner |
| Capacity | Đủ capacity và headroom. | Load test, capacity model, forecast. | Platform owner |
| Resilience | Dependency failure được xử lý có kiểm soát. | Failover/game day report. | Reliability owner |
| Backup/restore | Restore đạt RTO/RPO và integrity. | Backup record, restore report. | Data owner |
| Security | Access và findings được xử lý. | IAM review, scan, threat/risk disposition. | Security owner |
| Change/release | Có rollout và recovery plan. | Change approval, canary metrics. | Release owner |
| Incident response | Người trực đã thực hành và biết escalation. | Training record, simulation report. | Operations/on-call lead |
| Continuity | Degraded mode/manual workaround an toàn. | Mode spec, rehearsal, reconciliation. | Service/business owner |
| Vendor | Dependency còn support và notice được theo dõi. | Vendor inventory, lifecycle register. | Vendor relationship owner |
| Documentation | Tài liệu có owner, version và freshness. | Document register, review history. | Documentation owner |

Đây là ma trận khởi đầu. Service owner phải chọn criterion theo architecture, business impact và policy thực tế; không phải mọi service đều có cùng phạm vi hoặc cùng evidence.

## 15. Mẫu dữ liệu và cách tổ chức hồ sơ

### 15.1. Mẫu criterion record

```yaml
criterion:
  id: REC-05
  title: Restore meets approved RTO/RPO and integrity objective
  requirement_ref: POLICY-DATA-RECOVERY-02
  risk_ref: RISK-DATA-LOSS-01
  scope:
    service: order-service
    environment: production-equivalent
    component: orders-database
  criticality: blocking
  statement: >-
    A restore exercise using an approved recovery point completes within
    the approved RTO/RPO and passes the defined integrity checks.
  verification:
    method: restore_exercise
    expected_result: pass
  ownership:
    criterion_owner: data-platform-owner
    producer: database-operations
    reviewer: recovery-reviewer
    approver: service-owner
  evidence_ids:
    - EV-REC-001
    - EV-REC-002
    - EV-REC-003
    - EV-REC-004
  status: pending_review
```

### 15.2. Mẫu evidence record

```yaml
evidence:
  id: EV-REC-003
  title: Order database restore exercise
  type: test_result
  source:
    system: recovery-test-platform
    run_id: RESTORE-2026-1201-014
    workflow_version: "3.2.1"
  scope:
    service: order-service
    environment: recovery-test
    database_version: "approved-version"
    recovery_point: "2026-12-01T08:00:00Z"
  captured_at: "2026-12-01T10:30:00Z"
  valid_until: null
  producer: database-operations
  artifact_ref: evidence-store/EV-REC-003
  integrity:
    checksum: "sha256:<digest-reference>"
    versioned: true
  result:
    status: pass
    measured_rto: "42m"
    measured_rpo: "5m"
    integrity_check: pass
  reviewer:
    role: recovery-reviewer
    status: approved
    reviewed_at: "2026-12-01T11:00:00Z"
```

Đây là cấu trúc minh họa. Timestamp, version, threshold, checksum và kết quả phải đến từ phép thử thực tế. Không dùng placeholder hoặc dữ liệu mẫu làm evidence production.

### 15.3. Mẫu finding/action record

```yaml
finding:
  id: FIND-REC-012
  criterion_id: REC-05
  severity: high
  description: Restore exercise exceeded the approved RTO.
  evidence_refs:
    - EV-REC-003
  risk: Recovery may exceed business downtime tolerance.
  owner: database-operations
  due_date: "2026-12-15"
  mitigation: retain an approved alternate recovery path
  retest:
    method: repeat_restore_exercise
    required_evidence:
      - restore_timing
      - integrity_report
  status: open
```

### 15.4. Cách tổ chức thư mục hoặc repository

Một cách tổ chức tham khảo:

```text
service-readiness/
  service-overview/
  criteria/
    criteria-register.yml
  evidence/
    ownership/
    slo-observability/
    capacity/
    recovery/
    security/
    incident-response/
  findings/
  exceptions/
  decisions/
  orr-summary/
```

Đường dẫn thực tế cần theo repository và access policy của tổ chức. Dùng ID ổn định để liên kết thay vì phụ thuộc vào tên file có thể thay đổi.

## 16. Quản lý thay đổi và lịch sử quyết định

ORR là một kết luận tại một thời điểm với một release/scope cụ thể. Khi service thay đổi, cần biết phần nào của hồ sơ vẫn còn hiệu lực và phần nào phải review lại.

### 16.1. Version criteria và evidence

- Ghi version hoặc revision của criterion set.
- Giữ lịch sử thay đổi nội dung và người phê duyệt.
- Không sửa artifact cũ để phản ánh kết quả mới.
- Liên kết evidence mới với test run và change reference.
- Ghi criterion nào bị ảnh hưởng bởi change.

### 16.2. Decision log

Decision log cần giữ:

- Decision ID, date/time và scope.
- Câu hỏi hoặc lựa chọn được xem xét.
- Evidence và finding liên quan.
- Các phương án và trade-off.
- Risk/residual risk.
- Người đề xuất, reviewer và approver.
- Kết quả và điều kiện kèm theo.
- Ngày review lại hoặc expiry.

### 16.3. Re-review trigger

Re-review khi có release lớn, thay đổi architecture, region, dependency, data flow, SLO, security control, ownership, incident nghiêm trọng hoặc evidence critical hết hiệu lực. Có thể chỉ re-review các criterion bị ảnh hưởng nếu traceability đủ tốt.

## 17. Tổ chức buổi ORR dựa trên evidence

### 17.1. Trước buổi review

- Chốt scope, release, environment và decision deadline.
- Gửi criteria register và coverage summary trước.
- Đảm bảo reviewer truy cập được evidence.
- Đánh dấu missing/stale/failed/exception.
- Chỉ định người trình bày theo domain và người ghi decision.
- Chuẩn bị câu hỏi cho blocker và risk acceptance.

### 17.2. Trong buổi review

1. Xác nhận scope và thay đổi kể từ lần review trước.
2. Review blocker/critical criteria trước.
3. Chọn evidence đại diện và kiểm tra nguồn/scope/freshness.
4. Hỏi owner giải thích limitation, assumption và exception.
5. Ghi finding, action, approver và deadline.
6. Đưa ra decision theo policy; không để kết luận mơ hồ.

### 17.3. Sau buổi review

- Phát hành decision record và action register.
- Gán owner và due date cho finding.
- Cập nhật criterion/evidence status.
- Theo dõi condition trước go-live hoặc sau go-live.
- Lên lịch retest/review khi cần.
- Archive package theo retention policy.

### 17.4. Lấy mẫu evidence

Reviewer có thể lấy mẫu để kiểm tra độ tin cậy của quy trình, nhưng sampling không thay thế yêu cầu kiểm tra toàn bộ các critical item nếu policy yêu cầu. Ghi rõ sample method, sample size, population và limitation. Không suy rộng từ một vài mẫu thành kết luận cho toàn bộ scope nếu không có cơ sở.

## 18. Những lỗi thường gặp

**Chỉ có checklist tick-box.** Không có artifact hoặc owner nên reviewer không thể truy vết. Liên kết mỗi criterion với evidence ID và trách nhiệm.

**Dùng link chung cho nhiều tiêu chí.** Không rõ phần nào chứng minh điều gì. Chỉ rõ section, query, run ID hoặc kết quả liên quan.

**Dùng kế hoạch thay cho kết quả.** Test plan không chứng minh test đã chạy. Ghi `pending` cho đến khi có result.

**Evidence sai environment hoặc version.** Staging cũ không chứng minh production hiện tại. Ghi scope đầy đủ và đối chiếu deployment.

**Evidence quá cũ.** Architecture hoặc ownership đã đổi nhưng hồ sơ vẫn giữ kết luận cũ. Đặt freshness policy và re-review trigger.

**Owner chỉ là tên team chung chung.** Không ai nhận action hoặc duy trì artifact. Chỉ định role/team cụ thể và contact path.

**Producer tự phê duyệt mọi thứ.** Thiếu góc nhìn độc lập cho tiêu chí critical. Phân tách reviewer/approver theo risk.

**Screenshot thiếu nguồn gốc.** Không xác định được thời điểm, environment hoặc query. Giữ source reference và metadata.

**Hash được xem là bằng chứng dữ liệu đúng.** Hash chỉ hỗ trợ kiểm tra integrity sau khi tạo. Vẫn phải xác minh nguồn và nội dung.

**Exception được ghi như pass.** Residual risk bị che khuất. Giữ status exception và ghi authority/expiry.

**Coverage percentage che blocker.** Tỷ lệ cao không nói lên mức độ critical. Báo cáo theo criticality và status.

**Không cập nhật sau change.** ORR package mất hiệu lực khi service thay đổi. Liên kết change với criterion cần re-review.

## 19. Điều kiện nghiệm thu cho evidence traceability

| ID | Điều kiện nghiệm thu | Bằng chứng |
|---|---|---|
| DOC-TRACE-01 | Requirement và risk có nguồn, owner và scope. | Requirement/risk register. |
| DOC-CRIT-02 | Mỗi criterion có ID ổn định, statement và criticality. | Criteria register/version. |
| DOC-METHOD-03 | Criterion có verification method và expected result. | Test/inspection plan. |
| DOC-LINK-04 | Mỗi criterion liên kết tới evidence ID hoặc gap được ghi rõ. | Evidence traceability matrix. |
| DOC-SCOPE-05 | Evidence có service/environment/region/version scope phù hợp. | Evidence metadata và source. |
| DOC-QUAL-06 | Evidence được review về relevance, completeness, authenticity, integrity và freshness. | Reviewer checklist/approval. |
| DOC-OWNER-07 | Criterion owner, producer, reviewer và approver được phân công. | Ownership/RACI record. |
| DOC-ACCESS-08 | Repository có access control, audit và retention. | Repository policy/access review. |
| DOC-PRIV-09 | Secret và dữ liệu nhạy cảm được bảo vệ/masking. | Redaction review/security check. |
| DOC-GAP-10 | Finding/exception có risk, owner, due date và expiry. | Finding/exception register. |
| DOC-DEC-11 | ORR decision có evidence reference và authority. | Decision log/sign-off. |
| DOC-CHANGE-12 | Change/review trigger cập nhật evidence liên quan. | Change-to-criterion mapping. |
| DOC-ORR-13 | ORR package có coverage, blocker và residual risk summary. | ORR summary/package. |

Chỉ đánh dấu đạt khi reviewer kiểm tra được liên kết thực tế và metadata cần thiết. Một link bị khóa, sai scope hoặc không có owner không đáp ứng tiêu chí traceability.

## 20. Checklist trước khi trình ORR

- [ ] Requirement, policy và risk có nguồn tham chiếu rõ.
- [ ] Mỗi criterion có ID, statement, scope và criticality.
- [ ] Tiêu chí có thể kiểm tra, có expected result và threshold khi cần.
- [ ] Verification method phù hợp với điều kiện cần chứng minh.
- [ ] Evidence ID liên kết trực tiếp tới criterion.
- [ ] Artifact có source, timestamp/timezone, environment và version.
- [ ] Evidence được đánh giá relevance, completeness, authenticity và integrity.
- [ ] Freshness policy và trigger cập nhật đã được xác định.
- [ ] Criterion owner, producer, custodian, reviewer và approver rõ ràng.
- [ ] Repository có access control, versioning/audit và retention.
- [ ] Secret và personal/customer data được masking hoặc bảo vệ.
- [ ] Finding và exception có risk, owner, due date, expiry và approval.
- [ ] Criterion `not_applicable` có căn cứ và reviewer chấp nhận.
- [ ] Coverage summary tách blocker, fail, partial, stale và exception.
- [ ] Decision record liên kết evidence và đúng authority.
- [ ] Change trigger cho biết criterion nào cần re-review.
- [ ] ORR package có service/release/environment scope và thời điểm.
- [ ] Reviewer truy cập được evidence trước buổi review.
- [ ] Có kế hoạch retest và theo dõi action sau ORR.

Một hồ sơ ORR đáng tin cậy không được đánh giá bằng số lượng file hay tỷ lệ checkbox đã tick. Mỗi tiêu chí cần có điều kiện kiểm chứng rõ, bằng chứng đúng phạm vi và còn hiệu lực, cùng người chịu trách nhiệm tạo, duy trì và review. Khi chuỗi requirement–risk–criterion–test–evidence–decision được liên kết và lưu lịch sử, reviewer có thể truy vết kết luận, owner có thể cập nhật hồ sơ sau thay đổi và service owner có cơ sở đưa ra quyết định readiness minh bạch.
