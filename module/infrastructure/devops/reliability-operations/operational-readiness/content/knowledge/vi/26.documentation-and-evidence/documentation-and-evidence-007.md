# Quản lý điểm chưa đạt, rủi ro còn lại và kế hoạch xử lý

Operational Readiness Review (ORR), kiểm thử, audit, diễn tập và vận hành thử thường phát hiện những điều kiện chưa đáp ứng: thiếu runbook, cảnh báo chưa được kiểm chứng, quyền truy cập chưa đúng, dependency chưa có phương án dự phòng hoặc đội trực chưa chứng minh được khả năng phục hồi. Phát hiện chỉ có ích khi được ghi nhận bằng bằng chứng, đánh giá đúng mức độ, giao cho người có trách nhiệm và theo dõi đến khi có kết quả được xác minh.

Quản lý điểm chưa đạt và rủi ro còn lại là quy trình xuyên suốt từ lúc phát hiện đến khi đóng hành động hoặc có quyết định chấp nhận rủi ro hợp lệ. Quy trình phải giữ được mối liên hệ giữa yêu cầu readiness, điều kiện thực tế, bằng chứng, tác động, quyết định, hành động khắc phục và kết quả kiểm tra lại. Một ticket ở trạng thái Done chưa chứng minh rủi ro đã được xử lý; một rủi ro được ghi trong register cũng chưa có nghĩa là tổ chức đã chấp nhận nó.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, hồ sơ này hỗ trợ quyết định triển khai và bàn giao dịch vụ. Service owner, technical owner và người có thẩm quyền cần nhìn thấy rõ điều gì đã đạt, điều gì chưa đạt, điều gì chưa được xác minh, tác động nếu đưa vào production, biện pháp kiểm soát tạm thời và điều kiện phải hoàn tất trước hoặc sau go-live.

## 1. Phân biệt finding, gap, risk, issue và exception

Các thuật ngữ thường được dùng thay thế nhau nhưng biểu thị trạng thái khác nhau. Dùng đúng khái niệm giúp nhóm không nhầm giữa một quan sát, một điều kiện không đáp ứng, một hậu quả tiềm tàng và một quyết định chấp nhận sai lệch.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Observation / finding | Điều được quan sát hoặc phát hiện từ review/test/audit | Alert không có link runbook |
| Gap / nonconformity | Chênh lệch giữa yêu cầu/tiêu chí và trạng thái thực tế | Yêu cầu phải có secondary on-call nhưng lịch trực chưa cấu hình |
| Issue / defect | Vấn đề đã xảy ra hoặc đang tồn tại cần xử lý | Certificate production hết hạn làm API handshake thất bại |
| Risk | Khả năng một sự kiện gây tác động trong tương lai hoặc khi điều kiện xảy ra | Nếu primary không phản hồi, incident có thể không được tiếp nhận kịp thời |
| Residual risk | Phần rủi ro còn lại sau khi đã áp dụng kiểm soát hoặc khắc phục | Secondary đã được cấu hình nhưng chưa diễn tập ngoài giờ |
| Exception | Sai lệch so với policy/standard được yêu cầu xem xét và phê duyệt theo quy trình | Tạm thời dùng manual recovery thay cho automation bắt buộc |
| Assumption | Điều được giả định đúng nhưng chưa có bằng chứng đầy đủ | Vendor sẽ hỗ trợ 24x7 theo gói hiện tại |
| Dependency/blocker | Điều kiện phụ thuộc đang ngăn tiến độ hoặc khả năng xác minh | Chưa có quyền truy cập staging để thực hiện restore drill |
| Corrective action | Công việc cụ thể để loại bỏ nguyên nhân hoặc giảm gap/risk | Cập nhật role và kiểm thử negative access |

Một finding có thể tạo ra nhiều gap hoặc risk. Một issue đã xảy ra có thể được khắc phục nhưng vẫn để lại risk tái diễn. Một exception là quyết định quản trị có phạm vi và thời hạn, không phải cách đổi tên một gap để tránh xử lý.

### Ví dụ phân biệt

- Quan sát: dashboard không hiển thị queue age.
- Gap: tiêu chí readiness yêu cầu queue age được giám sát nhưng dashboard và alert chưa có tín hiệu này.
- Risk: backlog có thể tăng trong thời gian dài mà on-call không phát hiện.
- Action: thêm metric, dashboard và alert; kiểm thử bằng synthetic backlog.
- Residual risk: alert đã hoạt động nhưng chưa được kiểm chứng trong giờ ngoài hành chính.
- Exception: nếu tổ chức cho phép tạm dùng kiểm tra thủ công, phải ghi owner, cadence, thời hạn và approver.

## 2. Nguồn phát hiện và phạm vi quản lý

Điểm chưa đạt có thể xuất hiện ở nhiều giai đoạn, không chỉ trong ORR cuối cùng.

Nguồn thường gặp:

- Architecture, design và dependency review.
- Security/privacy assessment và access review.
- Load, performance, capacity và resilience test.
- Startup/shutdown/restart và end-to-end validation.
- Backup/restore, failover và disaster recovery drill.
- Incident tabletop, game day và post-incident review.
- Runbook walkthrough và independent operator validation.
- Monitoring/alert review và SLI/SLO assessment.
- Vendor due diligence, contract/support review.
- Change/release rehearsal và rollback test.
- Production pilot, canary và post-deployment monitoring.
- Audit, compliance assessment và internal control review.
- Support/on-call exercise và shift handoff.
- Incident, problem, support ticket và customer feedback.

Mỗi phát hiện cần được nối với nguồn gốc và phiên bản liên quan. Ví dụ, finding từ test cần có test run ID, service version, environment và scenario; finding từ audit cần có control reference và evidence source.

### Xác định phạm vi

Một register có thể quản lý theo module, service, release hoặc chương trình. Dù chọn cách nào, cần tránh hai vấn đề:

- Một finding bị tạo nhiều lần ở nhiều nơi mà không có liên kết hoặc trạng thái đồng bộ.
- Một finding có tác động đến nhiều service bị giới hạn trong ticket của một nhóm và không được các owner liên quan nhìn thấy.

Dùng ID duy nhất và liên kết giữa record gốc với các action/incident/change phụ thuộc. Không tạo một bản ghi mới cho cùng một phát hiện chỉ vì nó xuất hiện trong lần review khác; cập nhật occurrence mới hoặc liên kết evidence mới vào finding hiện có.

## 3. Quy trình quản lý từ phát hiện đến đóng

Một vòng đời chuẩn có thể mô tả như sau:

~~~mermaid
flowchart TD
    A[Phát hiện từ review, test, audit hoặc incident] --> B[Ghi finding và bảo toàn evidence]
    B --> C[Kiểm tra tính hợp lệ và trùng lặp]
    C --> D[Đánh giá gap, impact và risk]
    D --> E[Phân loại severity và readiness effect]
    E --> F[Chọn cách xử lý và giao owner]
    F --> G[Remediation / mitigation / exception request]
    G --> H[Review và phê duyệt khi cần]
    H --> I[Thực hiện action và lưu evidence]
    I --> J[Independent verification / retest]
    J --> K{Acceptance criteria đạt?}
    K -->|Có| L[Đóng action và cập nhật residual risk]
    K -->|Không| M[Mở lại hoặc bổ sung action]
    M --> F
    L --> N[ORR decision và theo dõi sau go-live]
~~~

Các bước cần có:

1. Ghi nhận phát hiện ngay khi có đủ thông tin ban đầu.
2. Xác minh finding có thật, thuộc phạm vi và chưa bị ghi trùng.
3. Gắn yêu cầu readiness/control bị ảnh hưởng.
4. Đánh giá impact, likelihood, severity và uncertainty.
5. Chọn cách xử lý: remediate, mitigate, transfer/share, avoid hoặc accept theo policy.
6. Giao accountable owner, contributors, deadline và dependency.
7. Xác định acceptance criteria và cách kiểm chứng trước khi thực hiện.
8. Thực hiện thay đổi qua quy trình change/access/security phù hợp.
9. Kiểm chứng kết quả bằng người hoặc cơ chế độc lập khi rủi ro yêu cầu.
10. Cập nhật residual risk, evidence, trạng thái và quyết định.
11. Escalate action quá hạn hoặc risk vượt tolerance.
12. Đưa các mục còn mở vào ORR và theo dõi sau go-live nếu được phép.

## 4. Ghi nhận finding có thể hành động

Một finding tốt mô tả điều kiện thực tế và tiêu chí chưa đáp ứng. Tránh câu chung chung như “monitoring chưa tốt”, “runbook cần cải thiện” hoặc “team cần đào tạo”.

### Cấu trúc mô tả

Có thể dùng cấu trúc:

- **Expected:** tiêu chí, policy hoặc outcome cần đạt.
- **Observed:** trạng thái thực tế được quan sát.
- **Evidence:** nguồn, thời điểm, phiên bản và phạm vi.
- **Impact:** hệ quả nếu điều kiện tiếp tục tồn tại.
- **Scope:** service, environment, region, tenant hoặc workflow bị ảnh hưởng.
- **Cause/hypothesis:** nguyên nhân đã xác minh hoặc giả thuyết cần kiểm tra.
- **Action needed:** thay đổi hoặc quyết định cần có.

Ví dụ tốt:

“Tiêu chí ORR yêu cầu primary và secondary on-call nhận paging khi incident SEV-1. Trong exercise run EX-2026-014 tại staging, primary nhận alert lúc 09:02 nhưng secondary không được gọi khi primary không acknowledge sau thời hạn cấu hình. Pager event log không có delivery attempt cho secondary. Nếu primary mất liên lạc trong production, incident có thể không được tiếp nhận. Cần kiểm tra escalation policy và xác minh lại bằng bài test primary-unavailable.”

Ví dụ yếu:

“Paging chưa ổn, cần kiểm tra.”

### Ghi điều chưa biết

Không biến giả thuyết thành dữ kiện. Nếu chưa rõ do policy, cấu hình hay test harness, ghi nguyên nhân là đang điều tra và giao action xác minh. Không tự khẳng định “do con người quên” khi chưa có evidence.

## 5. Bảo toàn và liên kết bằng chứng

Bằng chứng phải giúp reviewer tái dựng phát hiện và xác minh kết quả. Evidence không nhất thiết là bản sao dữ liệu; link có kiểm soát đến nguồn gốc thường an toàn và dễ cập nhật hơn.

### Metadata bằng chứng

- Evidence ID và loại artifact.
- Nguồn tạo: test, log, audit, dashboard, ticket, document hoặc approval.
- Timestamp và timezone.
- Service, environment, region và version.
- Người thu thập hoặc hệ thống tạo.
- Scenario/control/requirement liên quan.
- Phạm vi và giới hạn.
- Classification và quyền truy cập.
- Link hoặc storage reference.
- Checksum/version nếu cần bảo đảm tính toàn vẹn.
- Retention và legal hold nếu áp dụng.

### Chất lượng evidence

Bằng chứng mạnh thường có timestamp, nguồn tự động, phiên bản và dữ liệu đủ để xác minh. Observer note cũng có giá trị nếu ghi cụ thể hành vi, người quan sát và thời điểm. Một câu nhận xét không có nguồn hoặc ghi chú sau nhiều ngày có độ tin cậy thấp hơn.

Phân biệt:

- **Evidence of condition:** chứng minh gap đã tồn tại.
- **Evidence of action:** chứng minh thay đổi đã được thực hiện.
- **Evidence of effectiveness:** chứng minh thay đổi đã đạt outcome và giảm risk.
- **Evidence of approval:** chứng minh người có thẩm quyền đã quyết định.
- **Evidence of ongoing control:** chứng minh kiểm soát tiếp tục hoạt động sau khi đóng action.

Một screenshot cấu hình mới chỉ chứng minh action đã được thực hiện; nó chưa chứng minh alert đến đúng người hoặc backup được gọi khi primary unavailable.

### Bảo vệ evidence

- Redact secret, token, private key và dữ liệu cá nhân không cần thiết.
- Không chỉnh sửa log gốc; nếu cần làm sạch, giữ bản nguồn theo policy và ghi rõ bản derivative.
- Hạn chế quyền theo classification.
- Không đưa raw production payload vào ORR pack.
- Giữ link ổn định và kiểm tra người review có quyền truy cập.
- Tuân thủ retention và incident/legal hold.

## 6. Xác minh tính hợp lệ và tránh finding trùng

Trước khi đánh giá severity, xác định phát hiện có đúng và còn hiện hữu hay không.

Kiểm tra:

- Tiêu chí được trích dẫn có đúng phiên bản và áp dụng cho service không?
- Evidence có đúng environment, version và thời điểm không?
- Kết quả có bị ảnh hưởng bởi lỗi của test harness hoặc môi trường không?
- Finding đã có ID trong register chưa?
- Có finding liên quan cùng root cause không?
- Gap đã được khắc phục nhưng chưa cập nhật trạng thái hay chưa?
- Có thay đổi kiến trúc khiến finding không còn áp dụng không?

### Finding trùng và finding liên quan

Nếu nhiều test phát hiện cùng một nguyên nhân, có thể có một parent finding và nhiều occurrence/evidence. Nếu cùng triệu chứng nhưng nguyên nhân khác nhau, giữ các finding riêng và liên kết chúng. Không gộp quá rộng khiến action không có owner hoặc acceptance criteria rõ.

Ví dụ, ba service đều thiếu secondary paging có thể là một systemic gap ở shared notification platform, kèm ba service impact record. Nhưng nếu mỗi service có escalation policy sai khác nhau, cần các action riêng cho từng policy.

## 7. Đánh giá impact và mức độ nghiêm trọng

Severity phản ánh hậu quả nếu gap tồn tại trong điều kiện production, không chỉ mức độ khó chịu trong buổi test.

Các chiều đánh giá:

- **Availability:** service hoặc chức năng có thể bị gián đoạn đến mức nào?
- **Integrity:** dữ liệu có thể mất, trùng, sai thứ tự hoặc không đối soát được không?
- **Confidentiality/privacy:** có nguy cơ lộ dữ liệu, secret hoặc truy cập vượt quyền không?
- **Safety/security:** có thể dẫn đến hành động không an toàn hoặc compromise không?
- **Recovery:** có thể vượt RTO/RPO hoặc không khôi phục được không?
- **Scope:** một instance, tenant, region hay toàn bộ service?
- **Duration:** tác động kéo dài bao lâu trước khi phát hiện/khắc phục?
- **Detectability:** monitoring có phát hiện kịp thời không?
- **Workaround:** có phương án thay thế đã kiểm chứng không?
- **Dependency/concentration:** gap ảnh hưởng nhiều service hay chỉ một thành phần?
- **Uncertainty:** bằng chứng có đủ để tin cậy đánh giá không?

### Mức severity tham khảo

| Mức | Ý nghĩa | Ví dụ |
|---|---|---|
| Critical | Có thể gây mất dữ liệu nghiêm trọng, compromise, gián đoạn diện rộng hoặc không thể phục hồi | Không có khả năng restore dữ liệu critical; credential production bị lộ và chưa revoke |
| High | Có thể làm hỏng capability quan trọng, kéo dài incident hoặc vượt mục tiêu phục hồi | Không có paging fallback; rollback quan trọng chưa được kiểm chứng |
| Medium | Gây chậm, phạm vi hạn chế hoặc cần workaround có kiểm soát | Dashboard thiếu một dimension nhưng có query thay thế đã xác minh |
| Low | Tác động nhỏ, không ảnh hưởng đáng kể đến capability trọng yếu | Tài liệu có nhãn chưa nhất quán nhưng bước thao tác rõ |

Mức cụ thể phải phù hợp risk taxonomy của tổ chức. Không dùng bảng này thay policy chính thức.

### Không hạ severity để đạt go-live

Severity dựa trên impact và khả năng xảy ra, không dựa trên thời gian còn lại hoặc áp lực lịch phát hành. Nếu thiếu thời gian sửa, đó là lý do cần escalation hoặc quyết định rủi ro có thẩm quyền, không phải lý do đổi Critical thành Medium.

## 8. Đánh giá likelihood, exposure và uncertainty

Likelihood không phải lúc nào cũng có dữ liệu thống kê. Có thể đánh giá định tính dựa trên lịch sử incident, tần suất thay đổi, mức độ phức tạp, điều kiện kích hoạt và độ tin cậy của kiểm soát.

Một mô hình tham khảo:

| Mức | Diễn giải |
|---|---|
| Rare | Điều kiện hiếm, có nhiều lớp kiểm soát đã được xác minh |
| Unlikely | Có thể xảy ra nhưng ít gặp trong điều kiện đã quan sát |
| Possible | Điều kiện có thể xuất hiện trong vận hành bình thường |
| Likely | Có dấu hiệu lặp lại hoặc dễ kích hoạt |
| Frequent | Đã xảy ra nhiều lần hoặc đang diễn ra |

Cần ghi căn cứ cho đánh giá: incident history, test frequency, change rate, exposure window hoặc chuyên gia xác nhận.

### Uncertainty là một chiều riêng

Nếu chưa có bằng chứng đủ, không mặc định likelihood thấp. Ví dụ, chưa từng thử restore không có nghĩa restore failure hiếm; nó có nghĩa khả năng phục hồi chưa được xác minh. Với capability critical, uncertainty cao có thể tự nó là một vấn đề readiness.

Ghi riêng:

- Mức độ chắc chắn của evidence.
- Giả định chưa kiểm chứng.
- Phần môi trường chưa đại diện.
- Nhánh failure chưa thử.
- Dependency chưa được xác nhận.
- Dữ liệu hoặc telemetry còn thiếu.

## 9. Xếp hạng rủi ro và xác định ưu tiên

Có thể dùng ma trận impact × likelihood để hỗ trợ sắp xếp, nhưng không để điểm số thay thế judgment hoặc policy.

Ví dụ ma trận định tính:

| Impact \ Likelihood | Rare | Unlikely | Possible | Likely | Frequent |
|---|---|---|---|---|---|
| Critical | High | High | Critical | Critical | Critical |
| High | Medium | High | High | Critical | Critical |
| Medium | Low | Medium | High | High | Critical |
| Low | Low | Low | Medium | Medium | High |

Đây chỉ là ví dụ. Tổ chức cần định nghĩa cách tính, risk appetite và ngưỡng escalation. Một gap về confidentiality có thể cần xử lý khác với availability dù điểm tổng tương tự.

### Ưu tiên theo readiness

Ưu tiên cao thường là:

1. Rủi ro an toàn, security/privacy hoặc mất dữ liệu.
2. Capability critical chưa được chứng minh: paging, incident ownership, rollback, backup/restore, recovery.
3. Gap có blast radius lớn hoặc ảnh hưởng nhiều service.
4. Gap không có workaround an toàn.
5. Gap có cửa sổ phơi nhiễm tăng nhanh hoặc deadline gần.
6. Gap phụ thuộc vendor/approval có lead time dài.
7. Cải tiến usability và tài liệu không ảnh hưởng ngay đến safety/capability trọng yếu.

Không dùng severity đơn lẻ để xếp lịch nếu một action cần nhiều tuần mua entitlement hoặc thay đổi kiến trúc. Cần xem lead time và dependency để bắt đầu sớm.

## 10. Chọn chiến lược xử lý rủi ro

Mỗi risk cần một chiến lược rõ. Có thể kết hợp nhiều phương án.

- **Avoid:** thay đổi thiết kế hoặc loại bỏ hoạt động tạo rủi ro.
- **Mitigate/reduce:** giảm likelihood hoặc impact bằng control, automation, redundancy, training hoặc runbook.
- **Transfer/share:** chuyển một phần trách nhiệm hoặc tổn thất qua hợp đồng/bảo hiểm/managed service; tổ chức vẫn giữ accountability với service của mình.
- **Accept:** chấp nhận phần risk còn lại theo thẩm quyền, scope và thời hạn.
- **Defer:** trì hoãn action có chủ đích; cần ghi rõ đây không phải cách xử lý rủi ro và phải có owner/approval.

Ví dụ:

- Không có fallback cho payment provider: có thể thiết kế queue/degraded mode hoặc alternate provider.
- Một thao tác restore có nguy cơ ghi đè dữ liệu: tránh bằng cách thay quy trình restore vào target cô lập trước khi promote.
- Vendor không có support 24x7: giảm impact bằng internal runbook, alternate route và escalation plan; hoặc đổi support tier.
- Dashboard thiếu metric: thêm instrumentation và alert.
- Chưa đủ nhân lực on-call: cross-train, thêm coverage hoặc giới hạn rollout.

### Chọn biện pháp theo nguyên nhân

Không dùng training để sửa lỗi công cụ; không cấp quyền admin để sửa lỗi role design; không viết thêm tài liệu nếu thiếu capability kỹ thuật. Action cần xử lý nguyên nhân và có tiêu chí kiểm chứng.

## 11. Thiết kế corrective action có thể xác minh

Một action tốt mô tả thay đổi, phạm vi, kết quả mong đợi và cách chứng minh.

Cấu trúc:

- Động từ cụ thể: tạo, cập nhật, cấu hình, kiểm thử, thu hồi, đối chiếu, diễn tập.
- Đối tượng: service, role, dashboard, runbook, dependency hoặc workflow.
- Phạm vi: environment, region, tenant, consumer hoặc vai trò.
- Kết quả: trạng thái nào phải đạt.
- Acceptance criteria: điều kiện đo/quan sát được.
- Evidence: log, test report, audit, approval hoặc record.
- Verification: ai xác minh và cách nào.

Ví dụ:

- Mơ hồ: “Cải thiện restore readiness.”
- Cụ thể: “Database owner tạo restore drill cho bản backup gần nhất vào môi trường cô lập, xác minh RPO thực tế, kiểm tra row count và business reconciliation, ghi thời gian restore so với RTO, sau đó để reviewer độc lập xác nhận kết quả.”

### Một action, một accountable owner

Có thể có nhiều contributor, nhưng cần một owner chịu trách nhiệm cuối cùng. Owner phải có khả năng huy động người và quyền cần thiết. Nếu action phụ thuộc nhóm khác, ghi dependency owner và mốc cần hoàn thành; không để mọi trách nhiệm nằm trong một ticket không có người quyết định.

## 12. Thiết lập deadline và milestone

Deadline cần dựa trên severity, exposure window, lead time, go-live date và khả năng kiểm chứng.

Một kế hoạch có thể gồm:

- **Due date:** ngày hoàn tất action.
- **Milestones:** các mốc trung gian như design approval, procurement, implementation, staging validation và retest.
- **Go-live gate:** điều kiện phải đạt trước production.
- **Expiry/review date:** ngày phải xem lại nếu risk được chấp nhận.
- **Escalation date:** mốc chuyển cấp khi action không tiến triển.

### Gắn deadline với mốc phát hành

Nếu action cần thiết trước go-live, ghi rõ gate. Không đặt deadline sau go-live rồi để ORR hiểu nhầm là điều kiện đã đáp ứng. Nếu action được phép hoàn tất sau go-live, phải có risk decision và guardrail cụ thể.

### Quá hạn và thay đổi deadline

Khi action trễ:

1. Ghi nguyên nhân và tác động đến readiness.
2. Đánh giá risk trong khoảng thời gian kéo dài.
3. Xác định workaround/guardrail tạm thời.
4. Giao lại nguồn lực hoặc điều chỉnh phạm vi nếu hợp lý.
5. Escalate theo severity và governance.
6. Chỉ thay deadline khi owner/approver phù hợp chấp thuận.
7. Cập nhật ORR và các bên phụ thuộc.

Không gia hạn deadline liên tục mà không xem lại risk acceptance.

## 13. Quản lý dependency và blocker

Một action có thể không hoàn thành vì cần thay đổi từ platform, security, procurement, vendor hoặc nhóm sở hữu dependency.

Ghi:

- Action đang bị chặn bởi điều gì.
- Nhóm/owner có thể gỡ blocker.
- Ngày yêu cầu và ngày cần phản hồi.
- Tác động nếu blocker kéo dài.
- Phương án thay thế.
- Quyết định cần từ service owner hoặc steering authority.
- Mốc escalation.

Phân biệt blocker thực sự với việc chưa được ưu tiên. Nếu một nhóm chưa phản hồi, ghi nhận thời gian chờ và escalation; không để trạng thái Blocked che khuất việc không có owner.

### Dependency chain

Với action nhiều bước, thể hiện quan hệ trước/sau. Ví dụ:

- Procurement xác nhận support tier.
- Vendor cấp entitlement.
- Platform cấu hình integration.
- On-call test mở case.
- ORR reviewer xác nhận evidence.

Nếu bước đầu trễ, cần cập nhật các milestone phía sau và readiness impact.

## 14. Quản lý rủi ro còn lại sau khắc phục

Sau khi action hoàn thành, risk có thể giảm nhưng không nhất thiết về zero.

Ví dụ:
- Đã có secondary on-call nhưng coverage vẫn phụ thuộc một timezone.
- Đã có backup nhưng restore chưa được thử với dữ liệu lớn nhất.
- Đã có dashboard nhưng một số dependency ngoài không cung cấp telemetry.
- Đã rotate credential nhưng một legacy consumer chưa được loại bỏ.
- Đã có vendor support nhưng response target không bảo đảm resolution time.

### Cập nhật residual risk

Ghi lại:

- Risk ban đầu và severity ban đầu.
- Control/action đã triển khai.
- Evidence chứng minh control hoạt động.
- Likelihood/impact sau kiểm soát.
- Phần uncertainty còn lại.
- Workaround và giới hạn.
- Owner và review date.
- Risk approver nếu cần chấp nhận.
- Trigger để đánh giá lại.

Không xóa risk register record sau khi action đóng. Giữ lịch sử trước/sau để chứng minh vì sao risk được hạ mức hoặc vẫn còn.

### Inherent và residual risk

- **Inherent risk:** rủi ro trước khi tính đến các kiểm soát.
- **Residual risk:** rủi ro còn lại sau các kiểm soát hiện có.
- **Target risk:** mức dự kiến sau khi hoàn tất các action đã lên kế hoạch.

Không ghi target risk như thể nó đã đạt. Chỉ cập nhật residual risk khi control được triển khai và có evidence về effectiveness.

## 15. Quy trình chấp nhận rủi ro

Risk acceptance là quyết định có ý thức của người có thẩm quyền rằng phần rủi ro còn lại được chấp nhận trong một phạm vi và thời hạn cụ thể. Người thực hiện action hoặc người phát hiện finding không mặc nhiên có quyền chấp nhận.

### Hồ sơ acceptance cần có

- Risk ID và mô tả rõ ràng.
- Service, environment, feature, tenant hoặc region áp dụng.
- Inherent và residual risk.
- Hậu quả và kịch bản có thể xảy ra.
- Evidence và uncertainty.
- Lý do chưa khắc phục hoàn toàn.
- Controls hiện có và workaround.
- Trigger/stop condition.
- Thời hạn acceptance và review date.
- Owner chịu trách nhiệm theo dõi.
- Approver theo risk authority.
- Các điều kiện kèm theo và thông báo cần thiết.

### Thẩm quyền

Tổ chức nên định nghĩa ai được chấp nhận risk theo severity và loại rủi ro. Ví dụ, service owner có thể chấp nhận một risk vận hành thấp trong phạm vi ngân sách; security/privacy/legal hoặc executive risk owner có thể cần tham gia khi liên quan dữ liệu, regulatory obligation hoặc rủi ro diện rộng.

Không để người có lợi ích trực tiếp trong việc phát hành tự phê duyệt mọi risk. Cần separation of duties phù hợp với mức độ.

### Acceptance có thời hạn

Risk acceptance cần ngày hết hạn hoặc trigger review. Trước ngày đó, owner phải:
- Hoàn tất remediation.
- Gia hạn acceptance qua phê duyệt mới với bằng chứng cập nhật.
- Giảm phạm vi/feature.
- Dừng rollout hoặc vô hiệu hóa chức năng.
- Chuyển sang phương án thay thế.

Không dùng acceptance vô thời hạn để biến một gap thành trạng thái bình thường.

## 16. Phân biệt risk acceptance với exception và waiver

Các tổ chức có thể dùng thuật ngữ khác nhau, nhưng nên ghi rõ quyết định:

- **Risk acceptance:** chấp nhận hậu quả tiềm tàng còn lại.
- **Policy exception:** cho phép sai lệch khỏi một policy/standard trong phạm vi xác định.
- **Waiver:** miễn một yêu cầu cụ thể theo cơ chế chính thức, thường có điều kiện và thời hạn.
- **Temporary workaround:** biện pháp tạm thời để duy trì hoạt động.
- **Compensating control:** kiểm soát khác giảm rủi ro khi control chuẩn chưa thể áp dụng.

Một exception có thể cần risk acceptance đi kèm. Một workaround không tự động là compensating control; cần chứng minh nó giảm impact/likelihood. Một waiver không miễn nghĩa vụ pháp lý hoặc hợp đồng nếu người phê duyệt không có thẩm quyền.

### Hồ sơ exception

Ghi yêu cầu bị ngoại lệ, lý do, phạm vi, duration, control thay thế, owner, approver, expiry và cách đưa hệ thống trở lại chuẩn. Khi hết hạn, exception phải được đóng, gia hạn có review hoặc chuyển thành remediation bắt buộc.

## 17. Quyết định go/no-go và điều kiện triển khai

ORR sử dụng danh sách gap/risk để đưa ra khuyến nghị và quyết định theo governance. Không chỉ đếm số finding còn mở.

### Các kết quả có thể dùng

- **Go:** các capability trọng yếu đạt; risk còn lại trong tolerance và có owner.
- **Conditional go:** cho phép triển khai có giới hạn, guardrail, rollout scope và deadline cụ thể.
- **No-go:** có gap/risk vượt tolerance hoặc capability critical chưa được chứng minh.
- **Defer/hold:** thiếu evidence hoặc dependency quyết định chưa được xác minh; cần bổ sung trước khi quyết định.

Tên trạng thái và authority phải theo policy của tổ chức.

### Điều kiện go-live cần định nghĩa

Ví dụ:

- Không có risk Critical chưa được xử lý hoặc chấp nhận đúng thẩm quyền.
- Gap High ảnh hưởng capability critical đã đóng hoặc có quyết định được phép theo policy.
- Backup/restore, rollback, paging và incident ownership đã được kiểm chứng theo yêu cầu.
- Các exception có scope, expiry, approver và guardrail.
- Monitoring/alert/runbook có owner và route.
- Action sau go-live có deadline, owner và checkpoint.
- Rollout scope có thể giảm hoặc dừng khi guardrail vi phạm.

### Conditional go phải cụ thể

Không ghi “go-live có điều kiện, theo dõi thêm”. Phải nêu:

- Phạm vi release/tenant/region được phép.
- Feature nào bị tắt hoặc giới hạn.
- SLI/threshold cần theo dõi.
- Người trực và người có quyền dừng rollout.
- Thời gian hoặc số giao dịch/traffic để đánh giá.
- Trigger rollback/stop.
- Action còn mở và deadline.
- Approver và ngày review.

## 18. Escalation và quản trị action quá hạn

Action register cần có cadence review. Critical/High không nên chờ đến buổi ORR tiếp theo mới được chú ý.

Escalate khi:

- Owner chưa được chỉ định hoặc không chấp nhận ownership.
- Action Critical/High không có kế hoạch.
- Deadline có nguy cơ trễ hoặc đã quá hạn.
- Dependency/vendor không đáp ứng mốc cần thiết.
- Evidence không thể thu thập.
- Residual risk vượt tolerance.
- Workaround mất hiệu lực.
- Scope/impact tăng sau thay đổi.
- Có incident mới chứng minh risk đã xảy ra.
- Approver không phản hồi trước decision gate.

### Nhịp review tham khảo

- Critical: theo dõi liên tục đến khi có containment và quyết định.
- High: review thường xuyên theo mốc remediation và go-live.
- Medium: review theo cadence của chương trình.
- Low: theo backlog và chu kỳ cải tiến.

Cadence cụ thể cần theo policy, release timeline và exposure. Escalation cần nêu quyết định cần có, không chỉ gửi lại một email nhắc việc.

## 19. Quản lý trạng thái và lịch sử thay đổi

Trạng thái cần phản ánh đúng vị trí của finding/action trong vòng đời.

Một tập trạng thái tham khảo:

| Trạng thái | Ý nghĩa |
|---|---|
| New | Mới ghi nhận, chưa triage |
| Validating | Đang xác minh finding và evidence |
| Open | Đã xác nhận, chưa có action hoàn chỉnh |
| Planned | Có owner, kế hoạch và deadline |
| In progress | Đang thực hiện |
| Blocked | Bị chặn bởi dependency cụ thể |
| Ready for verification | Action đã hoàn tất, chờ kiểm chứng |
| Verified | Acceptance criteria đạt, evidence được duyệt |
| Accepted risk | Có quyết định risk acceptance hợp lệ |
| Reopened | Kiểm chứng thất bại hoặc gap tái xuất hiện |
| Closed | Record kết thúc theo quy trình, lịch sử vẫn được giữ |

Không dùng Closed chỉ vì task implementation hoàn tất. Nếu action được verify nhưng residual risk vẫn còn, finding có thể đóng với liên kết risk record đang mở. Nếu risk được chấp nhận, trạng thái phải thể hiện rõ approval và expiry.

### Audit trail

Ghi ai thay đổi:
- Severity và risk rating.
- Owner/deadline.
- Scope và acceptance criteria.
- Evidence link.
- Status.
- Risk acceptance/exception.
- ORR recommendation/decision.

Giữ giá trị trước/sau, timestamp và lý do. Không xóa lịch sử finding chỉ để làm báo cáo sạch.

## 20. Mẫu finding và risk record

Có thể dùng YAML hoặc trường tương đương trong ticketing/risk tool.

~~~yaml
finding:
  id: ORR-2026-014
  title: "Secondary paging không được kích hoạt khi primary không acknowledge"
  source:
    type: incident-exercise
    reference: "EX-2026-014"
    environment: staging
    tested_at: "2026-11-28T09:02:00+07:00"
  requirement:
    reference: "ONCALL-ESCALATION-01"
    expected: "Secondary nhận paging khi primary không acknowledge đúng thời hạn"
  observed: "Không có delivery event cho secondary"
  evidence:
    - "evidence://pager-test/EX-2026-014"
  category:
    - tooling
    - process
  severity: high
  status: planned
  impact: "Incident có thể không được tiếp nhận ngoài giờ"
  owner: platform-oncall-owner
  due_date: "2026-12-10"
  acceptance_criteria:
    - "Secondary được page khi primary không acknowledge"
    - "Delivery event được ghi và có thể truy vết"
    - "Test được lặp lại khi primary unavailable"
  verification_owner: sre-reviewer
  linked_risk: RISK-ONCALL-004

risk:
  id: RISK-ONCALL-004
  statement: "Nếu primary không liên lạc được và secondary không được page, incident critical có thể bị chậm xử lý"
  inherent:
    impact: critical
    likelihood: possible
  controls:
    - "Manual escalation qua incident manager"
  residual:
    impact: critical
    likelihood: possible
    confidence: low
  treatment: mitigate
  owner: service-operations-owner
  review_date: "2026-12-08"
  acceptance:
    status: not-accepted
~~~

Ví dụ chỉ minh họa cấu trúc. Reference cần trỏ đến hệ thống thật; không đưa secret, dữ liệu cá nhân hoặc link chứa token vào record.

## 21. Ví dụ: restore drill không đạt RTO

Một dịch vụ lưu dữ liệu đơn hàng có mục tiêu phục hồi đã được phê duyệt. Trong restore drill, đội vận hành khôi phục được database backup nhưng tổng thời gian vượt RTO. Nhóm cũng chưa chứng minh được reconciliation với các event được phát sinh sau thời điểm backup.

### Finding và risk

- Expected: restore hoàn tất trong RTO và dữ liệu đáp ứng RPO; business state được đối soát.
- Observed: restore kéo dài hơn RTO; chưa có report xác định số transaction thiếu hoặc cần replay.
- Evidence: restore job timeline, database logs, backup metadata và reconciliation test.
- Gap: năng lực restore và data reconciliation chưa đáp ứng tiêu chí.
- Risk: khi disaster xảy ra, service có thể gián đoạn lâu hơn mục tiêu và dữ liệu có thể không nhất quán.

### Phân tích nguyên nhân

Điều tra cho thấy:
- Backup nằm ở storage tier có thời gian retrieval dài.
- Runbook không tính thời gian provisioning target database.
- Restore operator phải chờ quyền tạm thời được cấp.
- Reconciliation script chưa có acceptance report tự động.
- Chưa có secondary operator thực hiện độc lập.

Không chỉ ghi “restore chậm”. Cần tách các nguyên nhân về storage, capacity, access, runbook và skill.

### Kế hoạch xử lý

1. Storage owner đánh giá backup tier và recovery retrieval time.
2. Database owner chuẩn bị target capacity và automation.
3. IAM owner xây dựng JIT workflow đáp ứng thời gian response.
4. Service owner bổ sung runbook và checkpoint.
5. Data owner định nghĩa reconciliation invariant và report.
6. Operations lead cross-train secondary operator.
7. Thực hiện restore drill lại và đo RTO/RPO thực tế.
8. Reviewer độc lập xác nhận dữ liệu và bằng chứng.

### Quyết định readiness

Cho đến khi retest đạt, restore capability chưa được verified. Nếu backup/restore là control critical, ORR cần hold go-live hoặc giới hạn phạm vi theo risk policy. Không được đánh dấu đạt chỉ vì backup job chạy thành công.

## 22. Ví dụ: chấp nhận rủi ro tạm thời cho dashboard thiếu tín hiệu phụ

Một dashboard thiếu metric chi tiết cho một chức năng phụ. Monitoring chính vẫn phát hiện lỗi ở SLI cấp service và runbook có query thay thế đã được kiểm chứng.

Risk assessment cho thấy:
- Impact giới hạn ở một feature phụ.
- Có workaround để xác định trạng thái.
- Không ảnh hưởng data integrity hoặc security.
- Thời gian điều tra có thể dài hơn mục tiêu nội bộ nhưng vẫn nằm trong tolerance đã phê duyệt.

Tổ chức có thể cân nhắc conditional go nếu policy cho phép. Hồ sơ acceptance cần:
- Feature và environment áp dụng.
- Query thay thế và cadence kiểm tra.
- Owner trực theo dõi.
- Deadline bổ sung metric.
- Trigger dừng rollout nếu SLI cấp service suy giảm hoặc query thay thế không hoạt động.
- Approver và expiry date.
- Retest sau khi dashboard cập nhật.

Nếu query thay thế chưa được thử hoặc không có người trực thực hiện, đây không phải compensating control đã xác minh. Risk cần được đánh giá lại.

## 23. Báo cáo trạng thái cho ORR và quản lý

Báo cáo cần giúp người ra quyết định nhìn thấy risk thực tế, không chỉ số lượng ticket.

### Nội dung dashboard/report

- Tổng finding theo severity và trạng thái.
- Finding mới trong kỳ và finding tái mở.
- Critical/High chưa xử lý.
- Risk chưa được chấp nhận hoặc acceptance sắp hết hạn.
- Action quá hạn và blocker.
- Action ready for verification và tỷ lệ retest đạt.
- Finding theo service, capability, owner và nguồn phát hiện.
- Root cause lặp lại.
- Mục chưa xác minh và giới hạn evidence.
- Quyết định ORR và điều kiện go-live.
- Residual risk theo risk owner.
- Action sau go-live và checkpoint.

### Chỉ số nên theo dõi

- Time to triage: thời gian từ finding đến khi xác nhận và phân loại.
- Time to assign: thời gian đến khi có owner.
- Time to remediate: thời gian từ open đến action complete.
- Verification pass rate: tỷ lệ action đạt khi retest.
- Reopen rate: tỷ lệ finding tái mở.
- Overdue rate: tỷ lệ action quá hạn theo severity.
- Risk acceptance age: thời gian risk ở trạng thái accepted.
- Evidence completeness: tỷ lệ record có nguồn, owner, criteria và verification.
- Recurrence rate: gap cùng root cause tái xuất hiện.
- Exception expiry compliance: tỷ lệ exception được review/đóng đúng hạn.

Không tối ưu số lượng finding đóng bằng cách hạ severity hoặc đóng trước khi verify. Chỉ số cần hỗ trợ cải thiện hệ thống, không trở thành mục tiêu khiến người dùng che giấu phát hiện.

## 24. Kiểm tra hiệu lực sau go-live

Một số action được phép hoàn tất sau go-live theo quyết định có thẩm quyền. Các mục này cần theo dõi chặt vì điều kiện production có thể khác staging.

Thiết lập:

- Owner theo dõi và người thay thế.
- Monitoring/alert guardrail.
- Rollout scope và giới hạn traffic/tenant.
- Review checkpoint và deadline.
- Trigger rollback, disable feature hoặc stop rollout.
- Cách thu thập evidence trong production.
- Kênh escalation và communication.
- Điều kiện đóng residual risk.

### Trigger đánh giá lại

Mở lại risk/finding khi:
- SLI/SLO vượt ngưỡng hoặc error budget burn tăng.
- Incident thực tế chứng minh assumption sai.
- Dependency/vendor thay đổi.
- Service architecture, data flow hoặc traffic profile thay đổi.
- Workaround không còn hoạt động.
- Owner/coverage thay đổi.
- Acceptance hết hạn.
- Control bị disable hoặc alert không còn delivery.

Go-live không phải điểm kết thúc quản lý rủi ro. Các control phải được duy trì và đánh giá lại khi điều kiện thay đổi.

## 25. Vai trò và governance

Một mô hình trách nhiệm rõ ràng giúp finding không bị mắc kẹt giữa các nhóm.

| Vai trò | Trách nhiệm |
|---|---|
| Finding reporter | Ghi phát hiện và evidence ban đầu |
| Triage owner | Xác minh, phân loại, chống trùng và liên kết requirement |
| Service owner | Chịu trách nhiệm readiness và ưu tiên remediation |
| Technical/action owner | Thực hiện thay đổi và cung cấp evidence |
| Risk owner | Theo dõi risk và đề xuất treatment |
| Risk approver | Chấp nhận residual risk/exception trong thẩm quyền |
| Verification owner | Kiểm tra acceptance criteria và retest |
| Security/privacy/legal | Review risk thuộc chuyên môn và nghĩa vụ liên quan |
| ORR chair/reviewer | Đánh giá bằng chứng và ghi khuyến nghị/quyết định theo quyền |
| Program/release manager | Theo dõi gate, dependency và lịch phát hành |

Một người có thể giữ nhiều vai trò tùy quy mô, nhưng với risk cao nên tách người thực hiện và người xác minh hoặc approver. Người có thẩm quyền phải được xác định trong governance trước khi phát sinh tình huống khẩn cấp.

### Cadence quản trị

- Review finding/risk Critical theo nhu cầu và cho đến khi containment.
- Review High theo lịch ngắn, gắn với release gate.
- Review Medium/Low theo backlog governance.
- Review toàn bộ residual risk tại ORR.
- Review exception trước expiry.
- Review action sau go-live theo checkpoint đã định.

## 26. Những sai lầm thường gặp

- **Ghi finding chung chung:** không xác định expected, observed, evidence hoặc impact.
- **Đánh đồng finding với risk:** không mô tả hậu quả nếu gap tồn tại.
- **Coi ticket Done là đã đóng:** chưa có verification và evidence effectiveness.
- **Hạ severity vì gần ngày go-live:** làm sai lệch risk picture.
- **Chỉ dùng điểm số tổng:** che lấp capability critical chưa đạt.
- **Không ghi uncertainty:** chưa thử bị hiểu nhầm là ít rủi ro.
- **Giao owner là cả một team:** không ai accountable.
- **Đặt deadline không có dependency:** kế hoạch không thực tế và action dễ quá hạn.
- **Dùng training cho mọi gap:** không xử lý lỗi công cụ, quyền hoặc quy trình.
- **Chấp nhận risk không thời hạn:** ngoại lệ tạm thời trở thành vĩnh viễn.
- **Người thực hiện tự phê duyệt risk:** thiếu separation of duties.
- **Không giữ evidence gốc:** khó kiểm tra lại kết luận.
- **Xóa finding sau khi action đóng:** mất lịch sử và không phát hiện recurrence.
- **Không retest regression:** sửa một vấn đề có thể làm hỏng capability khác.
- **Conditional go không có guardrail:** không có điều kiện rõ để dừng rollout.
- **Không review sau go-live:** risk thay đổi nhưng register không cập nhật.

## 27. Bằng chứng cần có trong Operational Readiness Review

ORR cần kiểm tra cả trạng thái phát hiện, action và risk còn lại.

| Nhóm bằng chứng | Nội dung | Câu hỏi review |
|---|---|---|
| Finding register | ID, source, expected/observed, evidence và scope | Các điểm chưa đạt có được mô tả rõ và truy vết không? |
| Risk register | Inherent/residual risk, likelihood, impact và uncertainty | Có hiểu hậu quả nếu gap chưa được xử lý không? |
| Severity rationale | Risk taxonomy, impact assessment và lý do xếp hạng | Mức độ có dựa trên bằng chứng và policy không? |
| Action plan | Treatment, owner, contributor, deadline và dependency | Có người chịu trách nhiệm và kế hoạch khả thi không? |
| Acceptance criteria | Outcome, test method và evidence cần thiết | Biết chính xác khi nào action được xem là hoàn tất không? |
| Verification | Retest report, reviewer và effectiveness evidence | Thay đổi đã được kiểm chứng độc lập chưa? |
| Residual risk | Controls, remaining uncertainty, owner và review date | Rủi ro còn lại có nằm trong tolerance không? |
| Exception/waiver | Scope, reason, approver, compensating control và expiry | Sai lệch có được phê duyệt đúng thẩm quyền và có thời hạn không? |
| Escalation | Overdue, blocked action và decision log | Vấn đề quan trọng có được chuyển cấp kịp thời không? |
| Go-live decision | Go/no-go/conditional go và điều kiện | Quyết định có phản ánh gap và giới hạn evidence không? |
| Post-go-live follow-up | Owner, due date, monitoring và checkpoint | Action sau triển khai có được theo dõi đến khi đóng không? |

Bằng chứng có thể gồm finding/risk register, test report, audit evidence, action tickets, change records, approvals, retest report, exception record và ORR decision log. Tài liệu cần có quyền truy cập phù hợp; không đưa secret hoặc dữ liệu nhạy cảm không cần thiết vào báo cáo.

### Câu hỏi review trước go-live

- Finding có expected, observed, evidence, impact và scope rõ ràng không?
- Finding đã được xác minh và kiểm tra trùng lặp chưa?
- Risk được mô tả theo hậu quả và kịch bản cụ thể chưa?
- Severity/likelihood có căn cứ và thể hiện uncertainty không?
- Capability critical nào chưa được xác minh?
- Mỗi action có một accountable owner, deadline, dependency và acceptance criteria không?
- Action đã thực hiện có evidence of effectiveness và retest không?
- Residual risk có owner, control, review date và trigger không?
- Risk acceptance/exception có đúng thẩm quyền, scope và expiry không?
- Gap Critical/High có được xử lý hoặc quyết định theo policy trước gate không?
- Conditional go có scope, guardrail, stop trigger và người quyết định không?
- Action sau go-live có checkpoint và cơ chế escalation không?
- Có lưu lịch sử và evidence đủ để audit quyết định không?

## 28. Checklist quản lý điểm chưa đạt và rủi ro còn lại

1. Finding được ghi bằng expected/observed/evidence/impact/scope rõ ràng chưa?
2. Đã phân biệt observation, gap, issue, risk, residual risk, exception, assumption và blocker chưa?
3. Nguồn, thời gian, service version, environment và scenario có được ghi lại không?
4. Evidence có đủ tin cậy, được bảo vệ và truy cập được bởi reviewer không?
5. Finding đã được xác minh, liên kết requirement và kiểm tra trùng lặp chưa?
6. Risk có impact, likelihood, exposure, workaround và uncertainty không?
7. Severity có dựa trên risk taxonomy và không bị điều chỉnh vì áp lực release không?
8. Treatment strategy có phù hợp nguyên nhân: avoid, mitigate, transfer/share hoặc accept không?
9. Mỗi action có một owner, contributor, deadline, milestone và dependency không?
10. Acceptance criteria và verification method được định nghĩa trước khi triển khai action chưa?
11. Action có được thực hiện qua change/access/security process phù hợp không?
12. Retest có kiểm tra effectiveness và regression không?
13. Residual risk có được đánh giá lại sau control và có review date không?
14. Risk acceptance có scope, approver, expiry, guardrail và trigger không?
15. Exception/waiver có policy reference và compensating control được xác minh không?
16. Action quá hạn hoặc blocker có escalation và decision log không?
17. Go/no-go/conditional go có phản ánh gap Critical/High và mục chưa xác minh không?
18. Conditional go có rollout scope, monitoring, stop condition và owner không?
19. Action sau go-live có checkpoint, deadline và cơ chế mở lại risk không?
20. Hồ sơ có giữ lịch sử, bằng chứng và quyết định để audit về sau không?

Quản lý điểm chưa đạt, rủi ro còn lại và kế hoạch xử lý giúp ORR chuyển từ danh sách nhận xét thành một quyết định vận hành có trách nhiệm. Khi mỗi finding được gắn bằng chứng và tiêu chí, risk được đánh giá theo impact cùng uncertainty, action có owner và deadline, kết quả được retest, còn ngoại lệ được chấp nhận đúng thẩm quyền và có thời hạn, tổ chức có thể quyết định triển khai dựa trên trạng thái thực tế và kiểm soát được phần rủi ro còn lại sau go-live.

