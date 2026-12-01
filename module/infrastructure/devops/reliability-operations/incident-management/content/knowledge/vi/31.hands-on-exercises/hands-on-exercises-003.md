# Tạo ma trận phân cấp sự cố theo tác động người dùng

> **Chương:** Bài thực hành  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Mục tiêu:** Xây dựng và kiểm thử một ma trận severity dựa trên tác động thực tế tới người dùng và hoạt động nghiệp vụ. Người học xác định cohort bị ảnh hưởng, hành trình quan trọng, phạm vi, thời gian, khả năng workaround, rủi ro dữ liệu/bảo mật và độ chắc chắn của bằng chứng; sau đó chọn mức SEV, ghi lý do, đặt ngưỡng escalation và cập nhật severity khi tình hình thay đổi.

Bài thực hành sử dụng doanh nghiệp giả định **Northstar Tickets**, một nền tảng tìm sự kiện, đặt vé, thanh toán và gửi xác nhận. Mọi số liệu, tenant, region, người dùng và ngưỡng trong bài đều là dữ liệu đào tạo. Ngưỡng minh họa phải được điều chỉnh theo SLO, risk appetite, nghĩa vụ hợp đồng/pháp lý và chính sách của tổ chức trước khi áp dụng thực tế.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

1. Phân biệt severity, priority, urgency và alert severity.
2. Xác định user impact theo cohort, critical journey, tỷ lệ lỗi, số người/giao dịch, phạm vi và thời lượng.
3. Phân biệt lỗi hạ tầng với tác động mà người dùng thực sự trải nghiệm.
4. Định nghĩa SEV1–SEV4 bằng tiêu chí đo được và ví dụ có thể kiểm tra.
5. Áp dụng security/data integrity override khi tác động không thể đo bằng số người dùng.
6. Đánh giá mức độ tin cậy của bằng chứng và xử lý unknowns mà không hạ severity quá sớm.
7. Ghi decision record với dữ kiện, giả định, lý do, owner, thời điểm review và trigger nâng/hạ mức.
8. Thiết kế escalation và communication cadence tương ứng với severity.
9. Reassess severity khi blast radius, duration, workaround hoặc threat evidence thay đổi.
10. Diễn tập phân cấp nhiều sự cố và giải thích quyết định trước Incident Commander, Service Owner và Security Lead.

## 2. Severity là gì?

Severity mô tả **mức nghiêm trọng của tác động hiện tại hoặc có căn cứ hợp lý tới người dùng, dữ liệu và hoạt động dịch vụ**. Severity giúp tổ chức xác định tốc độ phản ứng, năng lực cần huy động, cấp điều phối và tần suất cập nhật.

Severity không chỉ là số lượng alert, CPU, pod restart hay HTTP 5xx. Một service có CPU cao nhưng user journey vẫn thành công có thể chưa phải incident nghiêm trọng. Ngược lại, một lỗi authorization chỉ ảnh hưởng một số ít người nhưng cho phép đọc dữ liệu của tenant khác có thể cần mức phản ứng rất cao.

### 2.1. Phân biệt bốn khái niệm

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Severity** | Tác động nghiêm trọng tới mức nào? | Checkout diện rộng thất bại; dữ liệu bị truy cập sai quyền |
| **Priority** | Công việc này cần được xử lý trước việc nào? | Một SEV-2 cần nguồn lực ngay; một lỗi SEV-3 có deadline hợp đồng gần |
| **Urgency** | Cần hành động nhanh đến mức nào trước khi hậu quả tăng? | Batch thanh toán sẽ chạy sau 10 phút |
| **Alert severity** | Rule/monitor đang báo tín hiệu ở mức nào? | Alert p95 warning hoặc audit source critical |

Alert severity là thuộc tính của rule. Incident severity là đánh giá tổng hợp của người điều phối dựa trên tác động và bằng chứng. Không tự động coi alert critical là SEV-1, cũng không bỏ qua tác động nghiêm trọng chỉ vì alert được gắn warning.

### 2.2. Severity có thể khác nhau giữa các workstream

Một incident có thể có:

- Service state: checkout đang degraded.
- Data state: một số giao dịch ở trạng thái unknown.
- Security state: có tín hiệu truy cập trái phép đang được xác minh.
- Customer state: một cohort cần hướng dẫn và đối soát.

Incident Commander ghi một severity chung để điều phối, đồng thời giữ trạng thái và owner riêng cho từng workstream. Khi một domain có rủi ro cao hơn, domain lead phải yêu cầu reassessment ngay.

## 3. Bối cảnh dịch vụ và user journeys

Northstar Tickets có các hành trình chính:

| Journey | Mô tả | Tầm quan trọng |
| --- | --- | --- |
| **Browse events** | Tìm kiếm và xem sự kiện | Hỗ trợ khám phá, có thể có workaround |
| **Login** | Đăng nhập và xác thực | Cần cho hành động cá nhân hóa/đặt vé |
| **Checkout** | Giữ chỗ, thanh toán và tạo booking | Hành trình kinh doanh cốt lõi |
| **Payment status** | Xác định thanh toán thành công/thất bại | Quan trọng với correctness và tránh double charge |
| **Confirmation** | Gửi xác nhận qua email/app | Quan trọng nhưng có thể trễ nếu booking đã được lưu |
| **Refund** | Xử lý hoàn tiền | Tác động tài chính và nghĩa vụ khách hàng |
| **Daily export** | Xuất báo cáo đối soát | Có thể có deadline và workaround theo quy trình |

Không đánh giá mọi endpoint ngang nhau. Cần biết người dùng đang cố hoàn thành việc gì, bước nào bị chặn, có mất dữ liệu hay tiền không, và liệu có con đường thay thế an toàn.

### 3.1. Sơ đồ journey

```mermaid
flowchart TD
    A[Browse event] --> B[Login]
    B --> C[Select seats]
    C --> D[Checkout]
    D --> E[Payment authorization]
    E --> F[Booking committed]
    F --> G[Confirmation notification]
    F --> H[Payment status and reconciliation]
    H --> I[Refund if required]
```

Một lỗi ở bước G có thể làm notification trễ nhưng booking vẫn tồn tại. Một lỗi ở bước E/F có thể khiến khách bị trừ tiền nhưng không có booking. Hai trường hợp không nên nhận cùng severity chỉ vì đều được mô tả là “checkout issue”.

## 4. Xác định cohort và mẫu số trước khi tính tác động

User impact cần có mẫu số rõ. Tỷ lệ phần trăm không có ý nghĩa nếu không biết nhóm người dùng nào đủ điều kiện thực hiện hành trình trong khoảng thời gian đó.

### 4.1. Các cohort có thể dùng

- Tất cả người dùng đủ điều kiện trong một region.
- Người dùng của một tenant/enterprise customer.
- Người dùng trên một app version.
- Người dùng dùng một payment method.
- Giao dịch trong một time window.
- Người dùng ở một hành trình hoặc bước cụ thể.
- Người dùng có booking/payment ở trạng thái cần đối soát.

### 4.2. Công thức tham khảo

Tỷ lệ request nghiệp vụ bị ảnh hưởng:

\[
\text{Affected attempt rate} =
\frac{\text{Số attempt hợp lệ không hoàn thành đúng hạn}}
{\text{Tổng attempt hợp lệ trong cùng cohort và time window}}
\times 100\%.
\]

Tỷ lệ người dùng bị ảnh hưởng:

\[
\text{Affected user rate} =
\frac{\text{Số user duy nhất có ít nhất một journey bị ảnh hưởng}}
{\text{Số user duy nhất đủ điều kiện trong cohort}}
\times 100\%.
\]

Hai tỷ lệ này không giống nhau. Một người retry 10 lần có thể tạo 10 failed attempts nhưng chỉ là một affected user. Báo cáo cần nêu rõ đang dùng user, session, attempt hay transaction làm đơn vị.

### 4.3. Ví dụ tính toán

Trong 15 phút:

- 8.000 checkout attempts hợp lệ.
- 1.200 attempts không hoàn thành đúng hạn.
- 900 người dùng duy nhất có ít nhất một checkout bị ảnh hưởng.
- 6.500 người dùng duy nhất đủ điều kiện checkout.

\[
\text{Affected attempt rate} = \frac{1200}{8000}\times100\%=15\%.
\]

\[
\text{Affected user rate} = \frac{900}{6500}\times100\%\approx13.85\%.
\]

Báo cáo tốt: “Trong region-a, 15% checkout attempts và khoảng 13,9% người dùng đủ điều kiện bị ảnh hưởng trong cửa sổ 15 phút.” Báo cáo yếu: “Checkout lỗi 15%” mà không nêu cohort, mẫu số và cửa sổ.

### 4.4. Tránh mẫu số gây hiểu nhầm

- Không dùng toàn bộ traffic làm mẫu số nếu chỉ một payment method bị ảnh hưởng.
- Không loại các request fail khỏi denominator sau khi sự cố xảy ra.
- Không cộng số user duy nhất giữa nhiều cohort nếu cùng user xuất hiện ở nhiều nơi.
- Không coi retry là giao dịch mới nếu nghiệp vụ dùng idempotency.
- Không suy rộng từ một region sang toàn cầu khi chưa có dữ liệu.
- Khi denominator không đáng tin, ghi estimate/range và confidence.

## 5. Các chiều đánh giá user impact

Ma trận cần xem nhiều chiều. Không có một metric đơn lẻ nào đủ để mô tả mọi incident.

| Chiều | Câu hỏi | Tín hiệu/bằng chứng |
| --- | --- | --- |
| **User breadth** | Bao nhiêu user/tenant/region bị ảnh hưởng? | Unique users, tenant count, region count |
| **Journey criticality** | Hành trình nào bị chặn? | Checkout, payment, login, refund, reporting |
| **Failure magnitude** | Mức lỗi/latency/partial completion ra sao? | Error ratio, p95/p99, completion rate |
| **Duration** | Tác động kéo dài bao lâu và có xu hướng tăng? | Start time, current duration, burn rate |
| **Data correctness** | Có mất, sai, trùng hoặc lộ dữ liệu không? | Reconciliation, integrity checks, audit |
| **Security/privacy** | Có truy cập trái phép hoặc mất kiểm soát? | IAM/audit events, scope, confirmed exposure |
| **Workaround** | Người dùng có cách thay thế an toàn không? | Manual process, alternate route, support |
| **Financial/contractual** | Có double charge, refund, deadline hoặc SLA breach? | Ledger, transaction states, contract |
| **Dependency fan-out** | Có nhiều service/journey downstream? | Service map, queue, dependency health |
| **Confidence** | Dữ liệu đã xác minh tới đâu? | Source freshness, corroboration, known gaps |

### 5.1. Breadth không chỉ là phần trăm toàn hệ thống

Một tenant lớn có 30% người dùng bị ảnh hưởng có thể nghiêm trọng hơn 2% traffic toàn cầu. Một region nhỏ có thể chứa hành trình thanh toán duy nhất cho một thị trường. Ghi cả tỷ lệ và nhóm cụ thể.

### 5.2. Criticality không chỉ dựa vào doanh thu

Một hành trình ít traffic có thể liên quan tới quyền truy cập, dữ liệu cá nhân, refund, safety hoặc nghĩa vụ hợp đồng. Tác động cần xét loại hậu quả, không chỉ số tiền hoặc lượt truy cập.

### 5.3. Duration và xu hướng

Một lỗi kéo dài 2 phút với workaround tự phục hồi khác với lỗi kéo dài 2 giờ trong ngày cao điểm. Nhưng không chờ đủ thời gian mới nâng severity nếu hiện tại đã có tác động nghiêm trọng. Duration là một chiều tăng mức, không phải điều kiện trì hoãn phản ứng trước tác động rõ ràng.

## 6. Severity matrix minh họa SEV-1 đến SEV-4

Bảng dưới đây là baseline cho bài tập. Tổ chức phải hiệu chỉnh ngưỡng theo service tier, SLO, business calendar, customer commitments và risk policy.

| Mức | Tác động người dùng/nghiệp vụ | Phạm vi và thời lượng tham khảo | Hướng phản ứng |
| --- | --- | --- | --- |
| **SEV-1 Critical** | Hành trình cốt lõi diện rộng không thể hoàn thành; nguy cơ mất/sai tiền hoặc dữ liệu đáng kể; confirmed unauthorized access nghiêm trọng; nhiều dịch vụ trọng yếu ngừng | Nhiều region/tenant hoặc cohort lớn; tác động đang lan rộng/không có workaround an toàn | Incident Command ngay, page primary/IC và domain leads; Security/Privacy khi phù hợp; cập nhật thường xuyên |
| **SEV-2 High** | Hành trình quan trọng bị suy giảm rõ; cohort lớn hoặc một khách hàng/tenant trọng yếu bị chặn; backlog ảnh hưởng deadline; có rủi ro data correctness cần containment | Một region/segment lớn hoặc một tenant trọng yếu; kéo dài qua ngưỡng policy hay có xu hướng xấu | IC hoặc incident lead điều phối; page service/dependency owners; mitigation ưu tiên |
| **SEV-3 Moderate** | Tác động giới hạn, một phần tính năng suy giảm; có workaround đã xác minh; tác động dữ liệu/financial được kiểm soát | Cohort nhỏ, một vùng/tính năng hoặc gián đoạn ngắn | Service on-call xử lý; thông báo owner liên quan; nâng mức nếu vượt trigger |
| **SEV-4 Low** | Tác động nhỏ, chủ yếu cosmetic/nội bộ hoặc non-production; không chặn journey quan trọng | Phạm vi hẹp, không có customer harm đáng kể | Xử lý theo backlog/support window; theo dõi và sửa theo kế hoạch |

### 6.1. Ngưỡng định lượng minh họa cho Northstar Tickets

| Mức | Affected attempt rate trong critical journey | Ví dụ phạm vi | Gợi ý thời lượng |
| --- | ---: | --- | --- |
| SEV-1 | Từ 20% trở lên hoặc journey gần như không thể dùng | Nhiều region hoặc nhiều tenant trọng yếu | Có thể nâng ngay khi xác nhận; không cần đợi hết cửa sổ |
| SEV-2 | Từ 5% đến dưới 20% | Một region/cohort lớn hoặc một tenant trọng yếu | Vượt 10 phút hoặc xu hướng tiếp tục tăng |
| SEV-3 | Trên 1% đến dưới 5%, hoặc feature phụ bị ảnh hưởng | Cohort nhỏ, workaround an toàn | Có thể giới hạn trong support/on-call window |
| SEV-4 | Từ 1% trở xuống, không ảnh hưởng critical journey | Lỗi cosmetic hoặc non-production | Không có tác động đáng kể kéo dài |

Các ngưỡng này không phải tiêu chuẩn ngành. Không áp dụng máy móc nếu denominator nhỏ, cohort đặc biệt quan trọng, data/security override xuất hiện hoặc service có SLO khác. Nếu impact đã rõ là SEV-1, không đợi 10 phút chỉ để đạt duration threshold.

### 6.2. Quy tắc chọn mức

- Chọn mức phản ánh **tác động nghiêm trọng nhất đã xác minh hoặc có cơ sở đáng tin**.
- Một chiều có thể nâng mức dù các chiều khác thấp.
- Không cộng điểm rồi lấy trung bình các chiều. Hãy chọn mức cao nhất mà một tiêu chí impact/override có căn cứ kích hoạt; các chiều còn lại dùng để giải thích phạm vi và quyết định response.
- Workaround chỉ được tính khi đã kiểm tra an toàn, khả dụng và năng lực xử lý.
- Không giảm mức chỉ vì traffic đang thấp vào ban đêm.
- Không dùng số lượng alert để thay thế user impact.
- Khi thiếu dữ liệu, ghi uncertainty và dùng mức phản ứng thận trọng tương xứng với plausible harm.
- Severity phải có owner, lý do và thời điểm review.

## 7. Security và data integrity override

Một số rủi ro không thể được đánh giá chỉ bằng tỷ lệ người dùng. Áp dụng override theo security/privacy/data policy của tổ chức.

| Dấu hiệu | Cách xử lý severity |
| --- | --- |
| Confirmed cross-tenant data access | Escalate ngay theo security incident policy; đánh giá SEV-1/SEV-2 theo data class và scope |
| Credential privileged bị compromise và đang active | Security-led response, containment khẩn; severity theo quyền và blast radius |
| PII/payment data exposure được xác nhận | Security + Privacy/Legal assessment; không chờ user count |
| Giao dịch có khả năng double charge hoặc mất trạng thái tài chính | Data/Payment Owner xác minh; severity theo số tiền, cohort, deadline và khả năng đảo ngược |
| Audit/telemetry bị mất trong thời gian nghi compromise | Ghi evidence gap; không coi không có alert là không có tác động |
| Một user không thể xem một trang cosmetic | Thường không phải security override nếu không có evidence khác |

### 7.1. Confirmed, suspected và unverified

- **Confirmed:** có bằng chứng đáng tin cậy trực tiếp hoặc được corroborate.
- **Suspected/credible:** có tín hiệu hợp lý nhưng chưa xác định đầy đủ actor, scope hoặc outcome.
- **Unverified:** một báo cáo chưa được kiểm tra hoặc một alert chưa được corroborate.

Không cần đợi confirmed mới kích hoạt Security Incident Lead. Với plausible high-impact risk, phản ứng và containment có thể bắt đầu khi còn suspected. Tuy nhiên, truyền thông phải phân biệt rõ sự kiện đã xác minh và giả thuyết.

## 8. Workaround có làm giảm severity không?

Workaround chỉ làm giảm tác động nếu người dùng thực sự có thể dùng nó và không tạo rủi ro lớn hơn.

Kiểm tra:

1. Người dùng có biết workaround và có quyền sử dụng không?
2. Workaround có áp dụng cho toàn bộ cohort bị ảnh hưởng không?
3. Có giới hạn capacity hoặc SLA không?
4. Có tạo double charge, duplicate booking hoặc data divergence không?
5. Có yêu cầu chia sẻ dữ liệu nhạy cảm qua kênh khác không?
6. Support có đủ nhân lực và hướng dẫn để thực hiện không?
7. Workaround có được thử nghiệm và xác nhận bởi owner không?
8. Có thể duy trì trong khoảng thời gian cần thiết không?

Ví dụ: chuyển khách sang một payment method khác có thể giảm checkout impact nếu provider thay thế hoạt động và không tạo double charge. Yêu cầu khách gửi ảnh thẻ hoặc thông tin cá nhân qua email không phải workaround an toàn.

## 9. Severity decision workflow

```mermaid
flowchart TD
    A[Alert or user report] --> B[Identify affected journey and cohort]
    B --> C[Measure breadth, failure, duration and trend]
    C --> D[Check data, security and financial harm]
    D --> E[Assess workaround and confidence]
    E --> F{Override or high plausible harm?}
    F -- Yes --> G[Escalate to security/data/business leads]
    F -- No --> H[Compare with severity matrix]
    G --> I[Choose initial incident severity]
    H --> I
    I --> J[Record evidence, assumptions and owner]
    J --> K[Page and communicate by policy]
    K --> L[Reassess when evidence/impact changes]
    L --> M{Exit criteria met?}
    M -- No --> L
    M -- Yes --> N[Downgrade or resolve with approval]
```

### 9.1. Quy trình 7 bước

1. **Xác định journey:** người dùng đang cố làm gì?
2. **Khoanh cohort:** region, tenant, app version, payment method, time window.
3. **Đo tác động:** failed attempts, unique users, latency, duration, backlog.
4. **Kiểm tra harm đặc biệt:** data, security, financial, legal/contractual.
5. **Đánh giá workaround và confidence:** có thể tiếp tục an toàn không, dữ liệu có đủ mới không?
6. **Chọn severity và hành động:** owner, paging, IC, cadence, next review.
7. **Reassess:** khi có bằng chứng mới, thay đổi phạm vi hoặc mitigation.

Không biến quy trình thành cuộc họp dài trước khi phản ứng. Responder có thể đặt initial severity tạm thời theo policy rồi cập nhật khi IC/SIL và domain owners có mặt.

## 10. Mẫu decision record cho severity

```yaml
incident_id: "INC-TRAINING-001"
service: "booking-api"
environment: "production-simulation"
initial_severity: "SEV-2"
current_severity: "SEV-2"
decision_owner_role: "incident-commander"
decided_at_utc: "2026-12-01T09:20:00Z"
impact:
  journey: "checkout"
  cohort: "region-a / eligible checkout attempts"
  time_window: "09:05-09:20 UTC"
  eligible_attempts: 8000
  affected_attempts: 960
  affected_attempt_rate_percent: 12
  unique_affected_users: 740
  regions_affected: 1
  duration_minutes: 15
  workaround: "approved alternate payment route; capacity limited"
risk:
  data_integrity: "pending transactions require reconciliation"
  security: "no confirmed unauthorized access; review ongoing"
  financial: "payment outcome may be unknown for a subset"
confidence:
  level: "medium"
  evidence_refs:
    - "dashboard/checkout-region-a"
    - "synthetic/checkout-results"
    - "payment/reconciliation-window"
  gaps:
    - "partner-side authorization log not yet received"
rationale:
  - "Affected attempt rate is within the illustrative SEV-2 band"
  - "Checkout is a critical business journey"
  - "A limited workaround exists but does not cover all users"
next_review_utc: "2026-12-01T09:30:00Z"
upgrade_triggers:
  - "Affected attempt rate reaches the SEV-1 threshold"
  - "A second region becomes affected"
  - "Confirmed data exposure or material financial harm"
downgrade_conditions:
  - "Completion rate remains within target for the agreed window"
  - "Pending payment outcomes are reconciled"
  - "No new affected cohort is detected"
```

Mẫu là dữ liệu giả. Trong thực tế, không ghi raw PII, credential hoặc customer payload vào decision record. Dùng aggregate và evidence reference có phân quyền.

## 11. Escalation gắn với severity

| Mức | Phản ứng điều phối minh họa | Vai trò cần gọi | Cadence status minh họa |
| --- | --- | --- | --- |
| **SEV-1** | Declare ngay; mở incident bridge; IC điều phối | Primary + secondary theo policy, IC, Service Owner, Security/Data/Comms theo domain | 10–15 phút hoặc theo policy |
| **SEV-2** | Incident lead/IC điều phối; ưu tiên mitigation | Primary service, dependency owner, Data/Security nếu liên quan | 20–30 phút |
| **SEV-3** | Service on-call xử lý; escalation khi trigger xảy ra | Primary và owner liên quan | Theo milestone hoặc mỗi giờ nếu kéo dài |
| **SEV-4** | Backlog/support workflow | Service team queue | Theo ticket SLA |

Thời gian là ví dụ cho bài tập. Severity policy và support contract thực tế có quyền ưu tiên cao hơn. Nếu một SEV-3 có dấu hiệu lan rộng hoặc data harm, escalate ngay, không đợi tới lần status tiếp theo.

### 11.1. Không nhầm no-ACK với impact escalation

- **No-ACK:** người được page không xác nhận trong thời hạn; gọi secondary/duty manager.
- **Impact escalation:** user harm tăng; nâng severity và bổ sung vai trò dù responder đã ACK.
- **Specialist escalation:** cần Security, Data, Privacy/Legal hoặc vendor do loại rủi ro.
- **Executive escalation:** cần quyết định business/financial hoặc nguồn lực vượt authority của IC.

## 12. Reassess và downgrade severity

Severity là đánh giá theo trạng thái hiện tại, không phải nhãn cố định từ lúc declare.

### 12.1. Trigger nâng mức

- Affected cohort tăng hoặc region/tenant mới bị ảnh hưởng.
- Critical journey chuyển từ degraded sang unavailable.
- Error/latency vượt threshold hoặc SLO burn tăng nhanh.
- Workaround thất bại, hết capacity hoặc tạo side effect.
- Pending/unknown financial transaction tăng.
- Data integrity hoặc security evidence nghiêm trọng hơn.
- Telemetry mất làm confidence giảm trong khi plausible harm cao.
- Duration vượt ngưỡng policy hoặc tiến gần business deadline.

### 12.2. Điều kiện hạ mức

- Impact giảm và được đo bằng cùng cohort/denominator.
- Critical journey thành công ổn định qua cửa sổ phù hợp.
- Workaround đã được kiểm tra và đủ capacity.
- Data/financial reconciliation đạt hoặc residual có owner/approval.
- Security containment đạt tiêu chí tương ứng; investigation còn mở phải ghi riêng.
- Không có cohort mới trong nguồn quan sát đủ coverage.
- IC và các domain owner cần thiết đồng ý theo policy.
- Next review và reopen trigger vẫn được giữ.

Không downgrade chỉ vì alert đã clear hoặc traffic giảm ngoài giờ. Không đóng security workstream chỉ vì service restored.

## 13. Case study có lời giải: cùng một tỷ lệ lỗi, severity khác nhau

### 13.1. Tình huống A — Browse event lỗi 8%

- 8% request tìm kiếm bị timeout trong 5 phút.
- Checkout và payment bình thường.
- Cache/search fallback hoạt động.
- Người dùng vẫn có thể mở sự kiện bằng link trực tiếp.

Đánh giá gợi ý: SEV-3 hoặc SEV-4 tùy SLO, cohort và duration. Lỗi có tác động nhưng critical journey vẫn có workaround an toàn.

### 13.2. Tình huống B — Checkout lỗi 8%

- 8% checkout attempts không hoàn thành.
- Một region bị ảnh hưởng trong 15 phút.
- Không có workaround cho một payment method phổ biến.
- Một số giao dịch có trạng thái unknown.

Đánh giá gợi ý: SEV-2. Tỷ lệ lỗi giống tình huống A nhưng journey critical, workaround hạn chế và có rủi ro financial correctness.

### 13.3. Tình huống C — Cross-tenant access một lần

- Một request có vẻ đọc record thuộc tenant khác.
- Chưa xác định có bao nhiêu record hoặc actor.
- User impact đo bằng số lượng nhỏ.

Đánh giá gợi ý: kích hoạt Security Incident Lead ngay; severity theo security policy và data class, có thể SEV-1/SEV-2 dù user count thấp. Giữ unknowns và scope investigation.

### 13.4. Tình huống D — Notification chậm 40 phút

- Booking đã được commit.
- Confirmation email chậm.
- Người dùng vẫn xem booking trong app.
- Queue đang tăng nhưng chưa mất event.

Đánh giá gợi ý: SEV-2 hoặc SEV-3 tùy volume, business deadline, khả năng gửi lại và customer impact. Xác minh không có booking/payment mismatch trước khi downgrade.

Bài học: severity phụ thuộc **loại hành trình và hậu quả**, không phải chỉ phần trăm lỗi.

## 14. Bài thực hành A — Phân loại sự cố theo ma trận

Dùng baseline SEV-1 đến SEV-4 ở phần 6. Với mỗi tình huống, ghi:

1. Journey và cohort.
2. Denominator, numerator, affected user/attempt rate.
3. Duration và xu hướng.
4. Data/security/financial risk.
5. Workaround đã xác minh hay chưa.
6. Confidence và evidence gaps.
7. Severity ban đầu, lý do và owner.
8. Trigger nâng/hạ mức.
9. Vai trò cần page và cadence.
10. Câu status update đầu tiên.

### 14.1. Scenario 1 — Search latency

- Region-a có 12.000 search attempts trong 10 phút.
- 1.080 attempts vượt timeout.
- 700 user duy nhất bị ảnh hưởng trong cohort 9.000 user.
- Cache fallback thành công với 90% request.
- Checkout không bị ảnh hưởng.

Câu hỏi: tỷ lệ attempt và user là bao nhiêu? Chọn SEV nào? Cần thêm dữ liệu gì trước khi downgrade?

### 14.2. Scenario 2 — Checkout một payment method

- 4.000 checkout attempts hợp lệ trong 12 phút.
- 520 attempts với payment method P không hoàn thành.
- Payment method P chiếm 25% eligible checkout attempts.
- Các phương thức khác bình thường.
- Không có fallback đã xác minh.
- Provider chưa trả trạng thái cuối cho một phần giao dịch.

Câu hỏi: mẫu số nào phù hợp cho cohort payment method P? Tỷ lệ lỗi toàn bộ checkout có thể che khuất điều gì? Ai phải xác nhận pending financial state?

### 14.3. Scenario 3 — Tenant quan trọng bị chặn

- Một enterprise tenant chiếm 18% booking volume.
- 100% user của tenant không thể login trong 20 phút.
- Các tenant khác bình thường.
- Không có workaround vì SSO federation lỗi.
- Contract có service commitment riêng.

Câu hỏi: có nên dùng global user rate để hạ severity? Cần gọi Business Owner/Partner Liaison nào? Trigger nào khiến incident trở thành SEV-1?

### 14.4. Scenario 4 — Refund duplicate

- Một batch retry có thể gửi lặp refund request.
- 35 transaction IDs cần đối soát.
- Chưa xác định có refund trùng thực tế hay không.
- Customer-facing API vẫn hoạt động bình thường.

Câu hỏi: user count có phản ánh đủ financial harm? Ai cần giữ batch, kiểm tra idempotency và đối chiếu ledger? Có cần security escalation không?

### 14.5. Scenario 5 — Confirmation queue

- Booking success bình thường.
- Confirmation backlog tăng từ 100 lên 18.000.
- Người dùng vẫn xem booking trong app.
- Một số confirmation cần gửi trước giờ sự kiện 2 tiếng.
- Queue age lớn nhất 35 phút.

Câu hỏi: urgency có tăng trước deadline không? Mức severity phụ thuộc vào event schedule, backlog throughput và alternate communication thế nào?

### 14.6. Gợi ý tính toán và hướng đánh giá

**Scenario 1 — Search latency:** affected attempt rate là 1.080 / 12.000 = **9%**. Affected user rate là 700 / 9.000 ≈ **7,78%**. Tuy vậy checkout không bị ảnh hưởng và cache fallback thành công với phần lớn request, nên có thể bắt đầu ở SEV-3; xác minh cache correctness, thời gian tải thực tế, cohort còn lại và SLO trước khi quyết định SEV-4.

**Scenario 2 — Payment method P:** cohort P chiếm 25% × 4.000 = **1.000 attempts**. Tỷ lệ lỗi trong cohort P là 520 / 1.000 = **52%**; tỷ lệ lỗi trên toàn bộ checkout là 520 / 4.000 = **13%**. Con số toàn hệ thống làm giảm cảm nhận tác động tập trung. Không có workaround và có transaction unknown khiến SEV-2 là mức khởi đầu hợp lý theo ma trận minh họa; Payment/Data Owner phải xác định kết quả giao dịch trước khi retry hoặc downgrade.

**Scenario 3 — Enterprise tenant:** tỷ lệ toàn hệ thống có thể chỉ là 18% booking volume, nhưng trong cohort tenant này, 100% user bị chặn và không có workaround trong 20 phút. Bắt đầu ở SEV-2 với Business Owner/SSO owner và Partner Liaison; nâng SEV-1 nếu business criticality, cam kết hợp đồng, thời gian gián đoạn hoặc blast radius đạt tiêu chí SEV-1 của tổ chức.

**Scenario 4 — Refund duplicate:** 35 transaction IDs đang ở trạng thái cần đối soát không chứng minh đã có 35 refund trùng. Giữ trạng thái unknown, dừng/restrict retry theo authority, kiểm tra idempotency và ledger. Severity phụ thuộc số tiền tối đa có thể bị hoàn trùng, khả năng đảo ngược, deadline và cohort; Data/Payment Owner phải xác nhận trước khi tuyên bố không có financial harm.

**Scenario 5 — Confirmation queue:** tính drain rate thực tế và số confirmation cần gửi trước deadline hai giờ. Nếu queue có thể xử lý an toàn trước deadline và app vẫn hiển thị booking chính xác, SEV-3 có thể phù hợp. Nếu throughput không đủ, cohort lớn sẽ lỡ thông tin quan trọng hoặc alternate communication không khả dụng, nâng SEV-2 và page Messaging/Booking/Communications.

## 15. Bài thực hành B — Điền decision record

Dùng template ở phần 10 cho mỗi scenario. Người học cần ghi rõ:

- Số liệu quan sát và timestamp.
- Cohort và denominator.
- Điều gì đã xác minh, điều gì chỉ là giả thuyết.
- Lý do chọn severity.
- Ai có quyền quyết định và ai được tham vấn.
- Next review time.
- Trigger nâng/hạ mức.
- Evidence reference.

### 15.1. Tiêu chí review chéo

Một nhóm khác đọc decision record mà không nghe phần giải thích miệng. Họ phải xác định được:

- Vì sao mức severity này được chọn?
- Người dùng nào đang bị ảnh hưởng?
- Tác động có thể tăng theo hướng nào?
- Có workaround nào và giới hạn ra sao?
- Dữ liệu nào còn thiếu?
- Khi nào cần nâng mức?
- Ai chịu trách nhiệm cập nhật quyết định?

Nếu reviewer không trả lời được, record chưa đủ rõ.

## 16. Bài thực hành C — Severity thay đổi theo thời gian

Tình huống ban đầu được declare SEV-2 vì 12% checkout attempts ở một region bị ảnh hưởng. Sau đó xuất hiện các inject:

| Mốc | Bằng chứng mới | Hành động cần cân nhắc |
| --- | --- | --- |
| T+5 | Tỷ lệ affected attempts tăng lên 19% | Reassess trend và ngưỡng SEV-1 |
| T+8 | Region thứ hai bắt đầu lỗi | Đánh giá blast radius |
| T+10 | Payment status có 250 giao dịch unknown | Data/Payment Owner vào response |
| T+14 | Workaround provider dự phòng chỉ có 30% capacity | Không coi workaround đủ cho toàn cohort |
| T+18 | Một cohort enterprise bị chặn hoàn toàn | Business impact có thể tăng |
| T+22 | Một giao dịch cross-tenant bị xác nhận | Security override |
| T+30 | Traffic phục hồi nhưng reconciliation chưa xong | Không downgrade/close chỉ dựa trên SLI |
| T+45 | Checkout ổn định; pending đã được phân loại | Đánh giá downgrade có điều kiện |
| T+60 | Data Owner ký xác nhận; security investigation vẫn mở | Tách service state và security state |

Yêu cầu: mỗi inject ghi severity mới, lý do, người quyết định, role được page, communication cadence và điều kiện review tiếp.

## 17. Communication theo severity

Status update phải nói về tác động đã xác minh, hành động, unknowns và thời điểm cập nhật tiếp theo.

### 17.1. Mẫu SEV-1

```text
SEV-1 — Critical
Service/journey: checkout
Impact: checkout completion unavailable for the affected regions
Scope: region-a and region-b; scope validation ongoing
Data/security: financial transaction states under review
Mitigation: traffic and payment paths being assessed by service owners
Incident Commander: assigned
Next update: 09:30 UTC
Unknowns: partner-side transaction outcomes
```

### 17.2. Mẫu SEV-2

```text
SEV-2 — High
Service/journey: booking-api / checkout
Impact: 12% of eligible attempts affected in region-a over 15 minutes
Workaround: alternate payment path available to a limited cohort
Actions: Payments and SRE are validating provider health and pending outcomes
Next update: 09:40 UTC
Upgrade trigger: second region affected or rate reaches approved SEV-1 threshold
```

### 17.3. Mẫu SEV-3

```text
SEV-3 — Moderate
Service/journey: event search
Impact: elevated search timeout in one region
Workaround: cached results and direct event links remain available
Checkout: no observed impact
Owner: search service on-call
Next update: at the next investigation milestone
Upgrade trigger: checkout impact, workaround failure or cohort expansion
```

### 17.4. Nội dung không nên viết

- “Tất cả khách hàng bị ảnh hưởng” khi chỉ có một cohort.
- “Không có rò rỉ dữ liệu” khi audit chưa đầy đủ.
- “Đã khôi phục” khi chỉ health endpoint xanh.
- “Vendor là nguyên nhân” khi chưa có bằng chứng.
- “SEV-1 vì alert đỏ” mà không có impact rationale.

## 18. Severity và customer communication

Severity nội bộ không tự động quyết định câu chữ công khai. Communications/Legal/Privacy và owner liên quan cần xét:

- Ai thực sự bị ảnh hưởng và có thể xác định họ bằng nguồn nào?
- Người dùng cần làm gì để tránh retry, double charge hoặc mất trạng thái?
- Có workaround an toàn đã kiểm chứng không?
- Điều gì đã xác minh và điều gì đang điều tra?
- Có nghĩa vụ thông báo theo policy, hợp đồng hoặc luật áp dụng?
- Khi nào cập nhật tiếp và qua kênh nào?

Không công bố raw security details, IOC hoặc customer records trong status page. Không hứa thời gian phục hồi nếu chưa có cơ sở.

## 19. Reopen, downgrade và closure checklist

Trước khi downgrade:

- [ ] Affected user/attempt rate giảm trong đúng cohort và denominator.
- [ ] Critical journeys thành công qua cửa sổ quan sát phù hợp.
- [ ] Workaround đã được kiểm tra và đủ capacity.
- [ ] Không có region/tenant mới bị ảnh hưởng.
- [ ] Data/financial state có kết quả hoặc residual owner.
- [ ] Security scope/containment được xác nhận theo policy.
- [ ] Telemetry đủ presence, freshness và coverage.
- [ ] IC và domain owner thống nhất severity mới.
- [ ] Status update phản ánh thay đổi và next review.
- [ ] Reopen trigger được giữ.

Trước khi đóng incident, thêm các tiêu chí closure và handoff theo policy. Service restored không có nghĩa security investigation, customer remediation hoặc reconciliation đã hoàn tất.

## 20. Lỗi phân cấp thường gặp

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Chỉ nhìn CPU/memory | Không phản ánh user journey | Kết hợp SLI, synthetic và domain outcomes |
| Dùng global denominator cho cohort nhỏ | Che khuất tác động tập trung | Báo cáo theo cohort và toàn hệ thống |
| Chờ đủ duration mới declare | Trì hoãn phản ứng trước harm rõ | Dùng duration như một chiều, không là điều kiện bắt buộc |
| Tính retry là user mới | Thổi phồng affected user | Tách attempts, sessions, unique users |
| Dùng alert label thay incident severity | Rule không biết đầy đủ business context | IC đánh giá theo impact matrix |
| Hạ severity vì workaround chưa thử | Giả định sai khả năng phục hồi | Xác minh capacity và correctness |
| Bỏ qua một tenant lớn | Tỷ lệ toàn cầu có thể nhỏ | Đưa customer criticality/contract vào matrix |
| Bỏ qua financial unknowns | User-facing API có thể xanh trong khi tiền sai | Payment/Data Owner reconciliation |
| Hạ severity khi alert clear | Alert có thể mất do telemetry | Kiểm tra source health và outcome |
| Đợi xác nhận compromise mới gọi Security | Mất thời gian containment | Escalate khi có credible signal |
| Không ghi confidence | Người đọc tưởng estimate là fact | Gắn source, freshness, confidence và gaps |
| Downgrade không có approval | Không rõ ai chịu trách nhiệm rủi ro | Ghi decision owner và policy |
| Một incident, một nhãn cho mọi workstream | Che khuất trạng thái khác nhau | Theo dõi service/data/security states riêng |

## 21. Đo chất lượng ma trận severity

| Chỉ số | Cách đo | Dùng để cải thiện |
| --- | --- | --- |
| Time to initial severity | Declare đến quyết định severity đầu tiên | Tốc độ phân loại |
| Time to impact estimate | Alert đến cohort/denominator đầu tiên | Chất lượng telemetry |
| Severity change rate | Tỷ lệ incident được nâng/hạ | Xem initial rubric có thiếu dữ liệu |
| Under-classification review | Sự cố có impact cao hơn severity ban đầu | Tìm ngưỡng/override bị thiếu |
| Over-escalation review | Incident huy động vượt mức cần thiết | Tinh chỉnh threshold, giảm noise |
| Impact estimate accuracy | Estimate so với reconciliation/retrospective | Cải thiện cohort và denominator |
| Customer update accuracy | Claim được xác minh / claim đã phát hành | Cải thiện communication review |
| Reopen after downgrade | Incident mở lại do impact chưa ổn định | Cải thiện downgrade gates |
| Security/data escalation timeliness | Thời điểm gọi domain lead sau credible signal | Giảm trễ response |

Không thưởng/phạt cá nhân dựa trên số lần severity bị thay đổi. Việc cập nhật severity khi có bằng chứng mới là hành vi đúng. Mục tiêu là quyết định kịp thời, có căn cứ và có thể xem lại.

## 22. Bài nộp và rubric

### 22.1. Artifact cần nộp

1. Ma trận SEV-1 đến SEV-4 đã hiệu chỉnh cho Northstar Tickets.
2. Định nghĩa cohort và denominator cho ít nhất ba critical journeys.
3. Quy tắc security/data integrity override.
4. Decision records cho năm scenario ở phần 14.
5. Severity timeline cho scenario ở phần 16.
6. Ba mẫu status update và một customer communication draft.
7. Escalation/cadence matrix.
8. Downgrade/closure checklist.
9. Post-incident review về ít nhất một quyết định phân cấp.
10. Danh sách cải tiến telemetry, catalog hoặc policy có owner.

### 22.2. Rubric

| Năng lực | Trọng số | Đạt khi |
| --- | ---: | --- |
| Cohort và measurement | 20% | Có numerator, denominator, unique users/attempts và time window rõ |
| Severity matrix | 20% | SEV-1–4 có tiêu chí, scope, journey và duration |
| Special risk override | 15% | Data/security/financial harm không bị che bởi user count |
| Decision quality | 15% | Lý do, confidence, evidence, owner và reassessment trigger rõ |
| Escalation/communication | 15% | Vai trò, cadence và status phù hợp severity |
| Recovery/downgrade | 15% | Có điều kiện đo được, approvals và reopen triggers |

Điều kiện bắt buộc: không đưa PII/credential vào bài nộp; không dùng ngưỡng minh họa như policy production khi chưa phê duyệt; không tuyên bố “không có tác động” khi nguồn dữ liệu thiếu.

## 23. Troubleshooting khi phân cấp

| Vấn đề | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Không biết denominator | Dashboard không gắn cohort | Dùng source of truth và ghi estimate |
| User rate khác attempt rate | Retry và multi-session | Báo cả hai, giải thích đơn vị |
| Một tenant lớn bị ảnh hưởng nhưng global rate thấp | Global aggregation che khuất cohort | Severity xét tenant criticality |
| Không rõ giao dịch đã thành công chưa | Async provider/queue | Giữ trạng thái unknown, Data Owner reconciliation |
| Alert critical nhưng user impact thấp | Threshold kỹ thuật quá nhạy | Triage, không tự nâng incident |
| Alert warning nhưng data exposure nghiêm trọng | Rule chưa hiểu business/security risk | Security override và reassessment |
| Workaround không đủ capacity | Chưa tính throughput | Đo backlog và thời gian xử lý |
| Nguồn telemetry mất | Collector/permission/retention | Ghi confidence thấp và dùng nguồn độc lập |
| Các nhóm bất đồng severity | Không có decision owner | IC quyết định theo policy, ghi dissent/evidence |
| Severity bị đổi nhiều lần | Impact thay đổi hoặc dữ liệu chưa ổn | Giữ decision history và lý do mỗi lần đổi |

## 24. Ghi nhớ

Ma trận severity có giá trị khi nó mô tả được **người dùng nào không thể hoàn thành hành trình nào, trong phạm vi và thời gian bao lâu, với hậu quả gì**. Hãy xác định cohort và denominator trước khi tính tỷ lệ; tách unique users khỏi attempts; đánh giá journey criticality, duration, workaround, financial/data/security harm và confidence. Dùng SEV-1 đến SEV-4 như ngôn ngữ điều phối có tiêu chí, không coi ngưỡng minh họa là chuẩn chung. Một tín hiệu security hoặc data integrity nghiêm trọng có thể nâng severity dù user count thấp. Severity cần decision owner, evidence, unknowns, next review và trigger nâng/hạ mức. Khi tác động thay đổi, reassess; khi service phục hồi, vẫn kiểm tra dữ liệu, security workstream và residual risk trước downgrade/closure. Mục tiêu là huy động đúng năng lực đúng lúc, truyền thông trung thực và giảm thiểu harm cho người dùng.
