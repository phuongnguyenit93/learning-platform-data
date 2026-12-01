# Khách hàng báo lỗi nhưng dashboard tổng hợp vẫn bình thường

Một khách hàng báo không thể hoàn tất thanh toán. Dashboard tổng hợp của dịch vụ vẫn xanh: availability 99,99%, error rate thấp, latency p95 trong ngưỡng. On-call xem dashboard và chưa thấy dấu hiệu bất thường. Support tiếp tục nhận thêm phản ánh tương tự từ một nhóm khách hàng, nhưng số lượng chưa đủ lớn để làm thay đổi metric toàn hệ thống.

Nếu đội vận hành kết luận “dashboard bình thường nên dịch vụ không lỗi”, họ có thể bỏ qua một sự cố đang ảnh hưởng nghiêm trọng tới một tenant, region, client version, payment method hoặc một bước cụ thể trong user journey. Nếu lập tức declare incident diện rộng chỉ dựa trên một báo cáo chưa xác minh, đội có thể huy động quá mức và gây nhiễu. Năng lực cần có là phối hợp để xác minh nhanh, bảo vệ khách hàng, tìm đúng phạm vi và điều chỉnh mức ứng phó theo bằng chứng.

Bài **“Khách hàng báo lỗi nhưng dashboard tổng hợp vẫn bình thường”** thuộc chương **Tình huống phối hợp**, module **DEVOPS_INCIDENT_MANAGEMENT**. Bài mô phỏng cách Support, On-call, SRE, Product, Data, Security và Incident Command làm việc cùng nhau khi customer signal mâu thuẫn với aggregate dashboard. Người học thực hành tiếp nhận báo cáo, kiểm tra tín hiệu theo cohort, bảo toàn evidence, phân cấp ảnh hưởng, tổ chức workstream, truyền thông có trách nhiệm và xác nhận phục hồi.

**Nguyên tắc cốt lõi:** Dashboard tổng hợp bình thường là một evidence point, không phải bằng chứng rằng mọi khách hàng đều hoạt động bình thường. Trải nghiệm của khách hàng là một tín hiệu cần được kiểm tra bằng dữ liệu có phân đoạn, không phải điều cần bác bỏ hoặc mặc định chấp nhận nguyên nhân.

Các tên service, ngưỡng, số liệu và mốc thời gian trong tình huống là giả định đào tạo. Áp dụng severity policy, privacy/security controls và customer communication policy thực tế của tổ chức.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Tiếp nhận customer report mà không kết luận sớm dựa trên dashboard tổng hợp.
2. Phân biệt aggregate health với trải nghiệm theo cohort và user journey.
3. Xây dựng giả thuyết có thể kiểm tra từ symptom cụ thể.
4. Phối hợp Support, On-call, Product, SRE, Data và Security theo vai trò rõ ràng.
5. Thu thập evidence có timestamp, scope và provenance mà không lộ dữ liệu nhạy cảm.
6. Quyết định khi nào cần declare incident hoặc mở investigation có timebox.
7. Phân cấp severity theo impact, breadth, criticality và risk.
8. Dùng workstream song song để xác minh customer impact và technical cause.
9. Cập nhật khách hàng và stakeholder khi root cause chưa rõ.
10. Xác nhận mitigation và recovery bằng customer outcome cùng telemetry.
11. Tránh các anti-pattern như dismiss report, overreact hoặc cherry-pick metric.
12. Chuyển phát hiện thành action cải thiện monitoring, support intake và runbook.

## 2. Bối cảnh tình huống

### 2.1. Dịch vụ và triệu chứng

Công ty vận hành một nền tảng thương mại điện tử. Khách hàng doanh nghiệp A báo rằng một số người mua không hoàn tất được checkout. Thông báo hiển thị là “Không thể xử lý yêu cầu, vui lòng thử lại”. Khách hàng cho biết vấn đề bắt đầu khoảng 09:10 và tập trung ở người dùng mobile.

Thông tin ban đầu:
- Một khách hàng doanh nghiệp báo lỗi.
- Có 7 ticket từ 5 người dùng trong 12 phút.
- Tất cả báo cáo liên quan tới mobile app version 8.4.2.
- Web checkout vẫn có vẻ bình thường.
- Dashboard aggregate cho thấy availability 99,99%.
- Error rate toàn hệ thống vẫn dưới alert threshold.
- p95 latency tổng thể không thay đổi đáng kể.
- Chưa rõ payment provider, app release hay cấu hình tenant có liên quan.

### 2.2. Những gì đã biết và chưa biết

| Loại | Nội dung |
|---|---|
| Fact | Có báo cáo checkout thất bại từ khách hàng A |
| Fact | Ticket được ghi nhận trong một time window ngắn |
| Fact | Các báo cáo hiện có nhắc tới mobile app 8.4.2 |
| Fact | Aggregate dashboard chưa vượt threshold |
| Unknown | Tỷ lệ người dùng bị ảnh hưởng trong cohort |
| Unknown | Các tenant khác có cùng symptom không |
| Unknown | Request có tới backend/payment provider không |
| Unknown | Có giao dịch bị charge nhưng app báo thất bại không |
| Hypothesis | Một thay đổi ở app version hoặc API compatibility gây lỗi |
| Hypothesis | Một payment method hoặc region cụ thể bị ảnh hưởng |

Không nâng hypothesis thành fact chỉ vì nhiều người cùng nhắc một nguyên nhân. Không xem số ticket là số người dùng duy nhất nếu chưa deduplicate.

### 2.3. Vì sao aggregate dashboard có thể vẫn xanh?

- Một cohort nhỏ bị lỗi nhưng traffic tổng thể rất lớn.
- Một region hoặc tenant có impact, các region khác vẫn khỏe.
- Một payment method hoặc client version bị lỗi.
- Chỉ một bước trong journey thất bại, nhưng health check và endpoint availability vẫn xanh.
- Request thất bại trước khi tới backend nên server-side error rate không tăng.
- Retry che giấu lỗi đầu tiên nhưng làm tăng latency hoặc tạo duplicate risk.
- Metric được tổng hợp theo service, không theo tenant, app version hoặc journey step.
- Alert threshold được đặt theo volume tuyệt đối, không theo tỷ lệ cohort.

Dashboard có thể chính xác trong phạm vi nó đo. Khoảng trống nằm ở phạm vi đo và cách phân đoạn.

## 3. Tiếp nhận customer signal

### 3.1. Không tranh luận về tính hợp lệ của trải nghiệm

Câu trả lời ban đầu nên ghi nhận trải nghiệm và bắt đầu thu thập thông tin:
- Cảm ơn khách hàng đã báo cáo.
- Xác nhận symptom và khoảng thời gian.
- Hỏi phạm vi ảnh hưởng một cách tôn trọng.
- Cho biết đội đang kiểm tra.
- Đưa ra thời điểm cập nhật tiếp theo.
- Không hứa ETA hoặc nguyên nhân khi chưa có evidence.

Tránh các phản hồi như:
- “Dashboard vẫn xanh nên hệ thống không có lỗi.”
- “Chắc do mạng của khách hàng.”
- “Chưa có nhiều ticket nên không phải incident.”
- “Hãy thử lại nhiều lần” khi chưa kiểm tra side effect.

### 3.2. Intake data tối thiểu

Support hoặc người tiếp nhận cần thu thập, theo policy:
- Thời điểm xảy ra và timezone.
- User journey/step gặp lỗi.
- Service, tenant hoặc account reference phù hợp.
- Region/country nếu liên quan.
- Client platform, app version, browser version.
- Request/correlation ID nếu có.
- Error code/message và screenshot đã loại bỏ dữ liệu nhạy cảm.
- Hành động trước khi lỗi xuất hiện.
- Kết quả khi thử một phương thức hoặc kênh khác, nếu an toàn.
- Số lần thử và kết quả mỗi lần.
- Giao dịch có bị charge, tạo order hoặc thay đổi trạng thái không?

Không yêu cầu khách hàng gửi password, OTP, token, full card number, secret hoặc raw personal data qua ticket/chat. Dùng secure channel và data minimization.

### 3.3. Phân biệt symptom với cause

Ví dụ:
- Symptom: app báo checkout failed.
- Observation: request không xuất hiện trong backend access log.
- Hypothesis: client validation hoặc network path ngăn request.
- Cause: chỉ được kết luận sau khi evidence xác nhận.

Support không cần tự chẩn đoán root cause. Giá trị của intake là ghi symptom chính xác và cung cấp reference để kỹ thuật truy vết.

### 3.4. Deduplicate nhưng không làm mất breadth

Gộp các ticket có cùng incident reference để giảm nhiễu, nhưng vẫn giữ:
- Số khách hàng/tenant duy nhất.
- Số user/session duy nhất nếu có thể đo an toàn.
- Cohort và region.
- First seen/last seen.
- Các symptom khác nhau.
- Customer tier hoặc business criticality theo policy.

Một ticket có thể đại diện hàng nghìn người dùng; nhiều ticket có thể chỉ là một người thử lại nhiều lần. Đếm ticket không thay thế impact assessment.

## 4. Đọc dashboard theo cohort và user journey

### 4.1. Bắt đầu từ journey

Vẽ đường đi mà khách hàng thực hiện:

~~~mermaid
flowchart LR
    A[Open mobile app] --> B[Load cart]
    B --> C[Validate address]
    C --> D[Calculate shipping]
    D --> E[Create payment intent]
    E --> F[Authorize payment]
    F --> G[Create order]
    G --> H[Show confirmation]
~~~

Xác định chính xác bước nào thất bại. Một dashboard chỉ đo API availability có thể bỏ qua lỗi ở app, SDK, validation, provider callback hoặc confirmation UI.

### 4.2. Phân đoạn metric

Kiểm tra các chiều có ý nghĩa:
- Tenant/account.
- Region/country/availability zone.
- Client platform và app version.
- Browser/device class.
- User journey step.
- Payment method/provider.
- API route/endpoint.
- Feature flag/config version.
- Release/build.
- New versus returning session.
- Customer tier nếu policy cho phép.

Không tạo quá nhiều dimension tùy tiện. Chọn dimension dựa trên symptom và giả thuyết có thể kiểm tra.

### 4.3. So sánh cohort bị ảnh hưởng và cohort đối chứng

Ví dụ:
- App 8.4.2 so với 8.4.1.
- Region A so với region B.
- Tenant A so với tenant B.
- Payment method X so với Y.
- Mobile so với web.
- Trước và sau thời điểm release.

So sánh cần cùng time window và định nghĩa event. Kiểm tra sample size để tránh kết luận từ một cohort quá nhỏ.

### 4.4. Kiểm tra numerator và denominator

Tỷ lệ lỗi phải có denominator đúng:

Cohort failure rate = failed eligible attempts / all eligible attempts × 100%

Ví dụ: 12 lần thất bại trên 40 lần checkout đủ điều kiện trong cohort là 30%. Nếu toàn hệ thống có 20.000 attempt và 12 lỗi, aggregate failure rate chỉ 0,06%. Cả hai con số đều đúng nhưng trả lời câu hỏi khác nhau.

Ghi rõ:
- Eligible attempt là gì?
- Retry có được tính riêng không?
- User/session có được deduplicate không?
- Timeout, cancel và unknown outcome được phân loại thế nào?
- Client-side failure có xuất hiện trong backend telemetry không?

### 4.5. Kiểm tra các tín hiệu ngoài error rate

- Conversion/drop-off theo journey step.
- Payment authorization success.
- Order creation success.
- Client crash/exception.
- API request volume và status.
- Queue age, callback delay và provider latency.
- Transaction UNKNOWN hoặc pending.
- Support contact rate.
- Synthetic journey theo region/client version.

Một service có thể trả HTTP 200 nhưng vẫn không hoàn tất business outcome. Dùng business invariant để kiểm tra kết quả cuối cùng.

## 5. Đặt giả thuyết và phân công kiểm tra

### 5.1. Hypothesis register

Mỗi giả thuyết cần:
- ID.
- Statement có thể bác bỏ hoặc xác nhận.
- Evidence hiện có.
- Evidence còn thiếu.
- Owner.
- Test/next step.
- Kết quả và confidence.
- Thời điểm review.

Không để nhiều nhóm kiểm tra cùng một giả thuyết mà không biết nhau. Không coi hypothesis chưa kiểm chứng là quyết định triển khai.

### 5.2. Ví dụ hypothesis register

| ID | Giả thuyết | Cách kiểm tra | Owner |
|---|---|---|---|
| H1 | App 8.4.2 gửi payload không tương thích | So sánh request schema giữa 8.4.1 và 8.4.2 | Mobile Engineering |
| H2 | Một payment provider suy giảm | Đối chiếu provider response và payment method | Payments |
| H3 | Feature flag chỉ bật cho tenant A | Kiểm tra effective config theo tenant | Platform |
| H4 | Lỗi nằm ở client trước backend | So sánh client telemetry với backend correlation ID | SRE + Mobile |
| H5 | Order đã tạo nhưng confirmation bị lỗi | Đối soát payment/order state | Data + Payments |

### 5.3. Chọn test ít rủi ro

Ưu tiên:
1. Đọc log/metric có sẵn.
2. Truy vấn dữ liệu đã được phê duyệt.
3. So sánh cohort và release.
4. Tạo synthetic test trong môi trường an toàn.
5. Reproduce có kiểm soát.
6. Thay đổi production chỉ khi có approval, scope và rollback plan.

Không yêu cầu khách hàng lặp lại thao tác có thể tạo charge/order trùng lặp.

## 6. Quyết định incident hay investigation

### 6.1. Không dùng dashboard xanh làm điều kiện từ chối declare

Có thể declare incident hoặc kích hoạt quy trình triage khi:
- Có evidence về business journey quan trọng bị lỗi.
- Có nguy cơ charge/order/data inconsistency.
- Nhiều khách hàng độc lập báo cùng symptom.
- Một cohort có failure rate vượt threshold.
- Security, privacy hoặc safety risk xuất hiện.
- Impact chưa rõ nhưng hậu quả tiềm năng nghiêm trọng.

Tùy severity policy, có thể mở incident với severity tạm thời và tiếp tục xác minh.

### 6.2. Khi nào dùng investigation có timebox?

Nếu tín hiệu còn yếu, chưa có impact rõ và không có risk nghiêm trọng:
- Chỉ định một triage owner.
- Đặt timebox ngắn theo policy.
- Xác định evidence cần thu thập.
- Ghi rõ trigger để declare/escalate.
- Giữ đường liên hệ với Support.
- Không để investigation kéo dài vô hạn khi báo cáo tiếp tục tăng.

### 6.3. Decision tree

~~~mermaid
flowchart TD
    A[Customer reports failure] --> B[Capture symptom and safe references]
    B --> C{Potential critical data, payment or security risk?}
    C -- Yes --> D[Declare or escalate immediately]
    C -- No --> E[Segment telemetry by journey and cohort]
    E --> F{Evidence of material customer impact?}
    F -- Yes --> D
    F -- No --> G[Time-boxed investigation]
    G --> H{New reports, risk or threshold breach?}
    H -- Yes --> D
    H -- No --> I[Track, communicate and close triage with rationale]
    D --> J[Assign IC and parallel workstreams]
~~~

### 6.4. Severity provisional

Ghi rõ severity là provisional nếu impact chưa đầy đủ. Đánh giá theo:
- Business/customer impact.
- Criticality của journey.
- Breadth: số tenant, user, region và cohort.
- Duration và trend.
- Data/payment/security risk.
- Workaround availability.
- Khả năng mở rộng ảnh hưởng.

Tăng hoặc giảm severity theo evidence và ghi lại rationale. Không hạ severity chỉ vì aggregate dashboard vẫn xanh.

## 7. Tổ chức Incident Command

### 7.1. Khi nào cần IC?

Khi có nhiều nhóm cùng điều tra hoặc cần quyết định ảnh hưởng khách hàng, chỉ định Incident Commander (IC) để:
- Duy trì mục tiêu và situational awareness chung.
- Xác định severity và phạm vi đang biết.
- Chỉ định owner cho workstream.
- Giải quyết xung đột ưu tiên và dependency.
- Đưa ra hoặc điều phối quyết định theo authority.
- Đặt nhịp cập nhật nội bộ và bên ngoài.
- Theo dõi risk, next checkpoint và điều kiện stand down.

IC không cần tự điều tra mọi giả thuyết. IC bảo đảm mỗi câu hỏi quan trọng có owner, evidence và thời hạn.

### 7.2. Vai trò gợi ý

| Vai trò | Trách nhiệm trong tình huống |
|---|---|
| Incident Commander | Điều phối, severity, quyết định và escalation |
| Technical Lead | Tổng hợp technical findings, điều phối engineering |
| Customer/Support Lead | Thu thập report, deduplicate và duy trì customer contact |
| Mobile Engineering | Kiểm tra app version, client telemetry và release |
| SRE/Platform | Telemetry, backend, config, routing và mitigation |
| Payments | Provider status, authorization, idempotency và transaction state |
| Data/Analytics | Cohort analysis, denominator và business outcome |
| Product Owner | Journey priority, customer impact và trade-off |
| Communications Lead | Internal/customer update theo audience |
| Scribe | Timeline, decisions, actions, evidence và next checkpoints |
| Security/Privacy | Tham gia khi có data exposure, abuse hoặc privacy concern |

Trong incident nhỏ, một người có thể kiêm nhiều vai trò. Các trách nhiệm vẫn phải được nêu rõ.

### 7.3. Mẫu phân công workstream

| Workstream | Câu hỏi chính | Owner | Deliverable |
|---|---|---|---|
| Customer impact | Ai bị ảnh hưởng, bắt đầu khi nào, mức độ ra sao? | Support Lead | Deduplicated cohort/ticket summary |
| Client/release | Có liên quan app version/build không? | Mobile Lead | Version comparison và reproduction |
| Backend/API | Request có tới backend? Route nào lỗi? | SRE/Platform | Correlated traces và segmented metrics |
| Payment/data | Có charge/order/UNKNOWN state không? | Payments + Data | Transaction reconciliation evidence |
| Configuration | Tenant/feature flag có khác biệt? | Platform | Effective config comparison |
| Communications | Ai cần biết, update kế tiếp khi nào? | Comms Lead | Approved update và distribution record |

### 7.4. Single source of truth

Tạo incident record chung chứa:
- Incident ID, severity và status.
- Summary symptom và customer impact.
- Timeline và source.
- Workstream owners.
- Hypothesis register.
- Decisions và rationale.
- Actions, owners và checkpoints.
- Customer/stakeholder updates.
- Risks, unknowns và next update time.

Không để mỗi nhóm duy trì một kết luận riêng mà IC không nhìn thấy. Nếu công cụ incident chính không sẵn sàng, dùng phương án ghi nhận dự phòng đã được phê duyệt.

## 8. Điều phối điều tra song song

### 8.1. Không để mọi nhóm cùng đào một dashboard

IC phân câu hỏi thành workstream độc lập nhưng có điểm giao:
- Support xác định breadth và customer evidence.
- Data xác định cohort failure rate và funnel drop-off.
- Mobile kiểm tra release/client-side event.
- SRE kiểm tra backend correlation và service health.
- Payments đối soát provider response và transaction outcome.
- Platform kiểm tra effective config và feature flag.

Mỗi workstream cần owner, hypothesis, test, expected evidence và checkpoint.

### 8.2. Đồng bộ bằng timeline

Ghi một timeline thống nhất:
- First customer report.
- First observed failure.
- App/config/release change.
- Alert evaluation.
- Incident declared.
- Workstream activated.
- Mitigation proposed/approved/applied.
- Customer update published.
- Recovery verification.
- Incident stood down.

Ghi timezone và nguồn của mỗi mốc. Phân biệt event time với lúc ticket/log được nhập.

### 8.3. Correlation theo request và journey

Nếu có request ID hoặc correlation ID:
- Nối client event với API gateway.
- Nối API call với backend trace.
- Nối payment intent với provider reference theo access policy.
- Nối order state với confirmation response.
- Kiểm tra các bước có missing telemetry.

Nếu request không tới backend, điều đó không chứng minh khách hàng không gặp lỗi. Kiểm tra client-side event, network path và SDK telemetry.

### 8.4. Phân biệt sự cố theo cohort với lỗi riêng lẻ

Tìm:
- Cùng app version nhưng nhiều tenant?
- Cùng tenant nhưng mọi app version?
- Chỉ một region hoặc payment method?
- Chỉ người dùng mới hay session cũ?
- Chỉ sau release/config change?
- Có user journey khác cũng bị ảnh hưởng?

Cohort có thể giao nhau. Tránh chọn một chiều duy nhất rồi bỏ qua các pattern khác.

### 8.5. Chốt giả thuyết bằng evidence

Mỗi workstream báo cáo theo cấu trúc:
- Hypothesis.
- Evidence supporting.
- Evidence contradicting.
- Scope tested.
- Limitations.
- Confidence.
- Recommendation/next step.

IC tổng hợp, không chọn kết luận chỉ vì một nhóm báo cáo trước.

## 9. Quản lý quyết định và mitigation

### 9.1. Các quyết định cần có authority

Ví dụ:
- Pause rollout app hoặc config.
- Tắt feature flag cho một cohort.
- Chuyển traffic sang provider/route khác.
- Hạn chế một payment method.
- Revert client/API contract.
- Bật workaround cho một tenant.
- Ngừng retry/replay nếu transaction state chưa rõ.

Ghi decision owner, approver, scope, expected effect, risk, rollback condition và verification.

### 9.2. Mitigation theo phạm vi nhỏ nhất an toàn

Nếu chỉ app 8.4.2 bị ảnh hưởng:
- Cân nhắc pause rollout hoặc ngăn thêm adoption.
- Xác minh rollback compatibility.
- Có thể đưa hướng dẫn workaround đã được phê duyệt.
- Không tắt toàn bộ checkout nếu chỉ một cohort lỗi và có cách cô lập an toàn.

Nếu payment outcome UNKNOWN:
- Không yêu cầu khách hàng thử lại liên tục.
- Không replay giao dịch khi chưa reconcile.
- Kiểm tra idempotency và provider final state.
- Có quy trình hỗ trợ khách hàng theo policy.

### 9.3. Canary và stop condition

Trước khi triển khai mitigation:
- Chọn cohort/tenant/region thử nghiệm.
- Xác định baseline và target.
- Theo dõi customer outcome và technical signals.
- Đặt stop condition.
- Có rollback plan.
- Ghi người phê duyệt và người quan sát.

### 9.4. Không tối ưu một metric đơn lẻ

Một workaround có thể làm giảm app error nhưng tăng abandoned checkout hoặc payment UNKNOWN. Đánh giá:
- Checkout success.
- Payment authorization.
- Order creation.
- Duplicate/unknown transaction.
- Latency và support contact.
- Customer experience.

Mitigation chỉ được xem là có hiệu quả khi mục tiêu và side effects được kiểm tra.

## 10. Phối hợp truyền thông với khách hàng và stakeholder

### 10.1. Customer update khi chưa rõ nguyên nhân

Thông điệp nên:
- Ghi nhận symptom đã nhận.
- Mô tả scope hiện đã xác minh.
- Nói rõ điều gì chưa biết.
- Cho biết đội đang làm gì.
- Nêu workaround an toàn nếu có.
- Cam kết thời điểm cập nhật tiếp theo.
- Tránh đổ lỗi hoặc suy đoán.

Không nói “toàn hệ thống bình thường” khi chỉ aggregate dashboard bình thường.

### 10.2. Mẫu customer update ban đầu

~~~text
Chúng tôi đã nhận được báo cáo rằng một số người dùng gặp lỗi khi hoàn tất checkout trên ứng dụng di động. Đội kỹ thuật đang kiểm tra phạm vi ảnh hưởng theo phiên bản ứng dụng và hành trình thanh toán.

Hiện tại, chúng tôi chưa xác nhận được nguyên nhân hoặc mức độ ảnh hưởng đầy đủ. Nếu có giao dịch đang ở trạng thái chưa rõ kết quả, vui lòng không thực hiện lại nhiều lần cho tới khi trạng thái được xác minh.

Chúng tôi sẽ cập nhật tiếp theo trước [thời điểm, múi giờ] hoặc sớm hơn nếu có thay đổi đáng kể.
~~~

### 10.3. Internal update cho Support

~~~text
INCIDENT SUPPORT BRIEF

Incident ID / severity:
Known customer symptom:
Confirmed affected cohort:
Not yet confirmed:
Safe questions to ask:
Actions customers should avoid:
Approved workaround:
Escalation path:
Next update due:
Customer-facing wording:
~~~

### 10.4. Executive update

Tập trung vào:
- Customer/business impact.
- Severity và confidence.
- Phạm vi đã xác minh.
- Mitigation và risk.
- Quyết định cần hỗ trợ.
- Next checkpoint.

Không đưa raw trace, customer identifier hoặc giả thuyết kỹ thuật chưa kiểm chứng vào executive summary.

### 10.5. Nhịp cập nhật

Đặt cadence theo severity và audience. Ngoài update định kỳ, phát update khi:
- Phạm vi ảnh hưởng tăng hoặc giảm đáng kể.
- Có nguy cơ payment/data inconsistency.
- Mitigation được áp dụng hoặc rollback.
- Có thay đổi về workaround.
- Recovery được xác minh.
- ETA/next checkpoint thay đổi.

### 10.6. Khi phải sửa thông tin đã gửi

- Nêu rõ nội dung nào được correction/supersede.
- Giải thích evidence mới ở mức phù hợp.
- Gửi tới audience đã nhận thông tin cũ.
- Giữ lịch sử communication.
- Không âm thầm sửa status page hoặc xóa message cũ nếu policy yêu cầu audit.

## 11. Xác nhận recovery theo customer outcome

### 11.1. Technical health chưa đủ

Không chỉ xác nhận:
- API availability xanh.
- Error rate giảm.
- p95 latency trở lại bình thường.

Cần xác nhận:
- Cohort bị ảnh hưởng có checkout thành công lại không?
- Payment authorization và order creation khớp nhau?
- Transaction UNKNOWN đã được reconcile?
- Confirmation UI hiển thị đúng?
- Support ticket mới có giảm?
- Không phát sinh duplicate charge/order?

### 11.2. Recovery verification matrix

| Lớp | Evidence cần có |
|---|---|
| Client | Error/crash rate theo app version trở về baseline |
| API | Request success theo route/cohort |
| Payment | Authorization/capture state được xác minh |
| Order | Order creation và idempotency không tạo duplicate |
| Journey | Synthetic và real-user checkout thành công |
| Customer | Support xác nhận symptom ngừng tăng và case được xử lý |
| Data | UNKNOWN/pending state được reconcile |
| Operations | Alert/monitoring và owner trở về trạng thái bình thường |

### 11.3. Chỉ tuyên bố recovered khi điều kiện đạt

Phân biệt:
- **Mitigated:** tác động đã giảm hoặc được giới hạn.
- **Service restored:** service path hoạt động lại.
- **Business outcome verified:** giao dịch/order/customer journey đạt yêu cầu.
- **Incident resolved:** các điều kiện resolution theo policy đã đạt.
- **Follow-up open:** còn action hoặc residual risk sau incident.

Không tuyên bố “fully recovered” chỉ vì aggregate dashboard đã xanh trở lại.

### 11.4. Theo dõi sau mitigation

Tiếp tục quan sát trong window phù hợp:
- Cohort failure rate.
- New customer reports.
- Payment/order reconciliation.
- Rollback/feature flag state.
- Delayed callback/queue.
- Side effects của workaround.

IC ghi rõ điều kiện stand down và người tiếp nhận follow-up.

## 12. Diễn biến mô phỏng theo thời gian

### 12.1. 09:12 — Support tiếp nhận báo cáo đầu tiên

Support nhận ticket từ khách hàng A. Người dùng mobile không hoàn tất checkout.

Hành động:
- Ghi symptom, timestamp và app version.
- Xin request/correlation ID qua kênh an toàn.
- Kiểm tra giao dịch có thể đã tạo order/charge không.
- Tạo incident candidate và báo On-call.
- Hẹn customer update tiếp theo.

Không kết luận đây là lỗi phía khách hàng.

### 12.2. 09:18 — Có thêm báo cáo, dashboard vẫn xanh

Support deduplicate 7 ticket thành 5 user report. On-call xác nhận aggregate metrics bình thường.

Quyết định:
- Không dismiss customer signal.
- Mở triage có timebox.
- Data/SRE phân đoạn theo app version và journey.
- Mobile Engineering kiểm tra release 8.4.2.
- Payments kiểm tra transaction outcome.
- Support tiếp tục thu thập report mới.

### 12.3. 09:24 — Cohort analysis tìm thấy tín hiệu

Data phát hiện 12/40 checkout attempt trên app 8.4.2 trong tenant A thất bại ở bước tạo payment intent. Cohort app 8.4.1 có 1/120 failure trong cùng time window. Backend aggregate error rate vẫn dưới alert threshold vì tenant A chiếm tỷ lệ traffic nhỏ.

Đây là evidence về cohort impact, chưa đủ kết luận root cause.

Quyết định:
- Declare incident theo policy, severity provisional.
- Chỉ định IC và workstream owners.
- Ghi rõ phạm vi hiện đã xác minh.
- Cập nhật customer rằng đội đã xác định một cohort bị ảnh hưởng và đang kiểm tra.

### 12.4. 09:31 — Các nhóm đưa ra evidence khác nhau

Mobile Engineering thấy app 8.4.2 thay đổi request field. SRE không thấy backend 5xx. Payments không thấy provider decline tăng. Data cho thấy request từ cohort lỗi thường không có payment intent ID.

IC yêu cầu:
- Mobile kiểm tra client validation và payload.
- SRE xác minh request có tới gateway không.
- Payments kiểm tra transaction state và duplicate risk.
- Support xác định thêm tenant/app version.
- Scribe ghi các giả thuyết chưa được xác nhận.

Không nhóm nào tự tuyên bố cause đã được xác định.

### 12.5. 09:40 — Tìm được phạm vi và mitigation

Reproduction trong môi trường an toàn cho thấy một nhánh client gửi field không tương thích khi feature flag bật. Chỉ app 8.4.2 của tenant A đang nhận flag này.

Platform xác minh effective config. Product và IC đánh giá workaround: tắt flag cho cohort bị ảnh hưởng trong khi Mobile chuẩn bị fix.

Quyết định ghi rõ:
- Scope: tenant A, app 8.4.2, checkout path cụ thể.
- Approval: người có quyền theo change policy.
- Expected effect: client dùng flow tương thích.
- Risk: cohort khác có thể chịu side effect nếu flag scope sai.
- Stop condition: checkout success giảm hoặc payment state bất thường.
- Verification: synthetic và real-user outcome.

### 12.6. 09:52 — Mitigation được áp dụng

Feature flag được tắt đúng cohort. Synthetic test thành công; Data theo dõi checkout success; Payments đối soát các attempt trước đó. Support nhận talking points mới.

IC không tuyên bố resolved ngay. Trạng thái là mitigated, đang theo dõi.

### 12.7. 10:20 — Customer outcome được xác minh

- Checkout success của cohort trở về baseline.
- Không có duplicate charge được phát hiện trong reconciliation window.
- Transaction UNKNOWN đã được xử lý theo quy trình.
- Ticket mới giảm, nhưng Support vẫn theo dõi các case đã mở.
- Mobile fix dài hạn vẫn là follow-up.

IC thông báo recovery theo policy, ghi residual action và chuyển incident sang resolved/monitoring tùy tiêu chí tổ chức.

## 13. Timeline và decision log

### 13.1. Mẫu timeline

| Time (UTC) | Event | Source | Owner | Confidence |
|---|---|---|---|---|
| 09:12 | First customer report | Support ticket | Support | High |
| 09:18 | 5 unique user reports identified | Ticket review | Support | Medium |
| 09:24 | Cohort failure 12/40 | Analytics query | Data | High |
| 09:26 | Incident declared, provisional SEV2 | Incident record | IC | High |
| 09:31 | Client payload hypothesis opened | Release diff | Mobile | Medium |
| 09:40 | Feature flag scope confirmed | Config audit | Platform | High |
| 09:52 | Flag disabled for affected cohort | Change record | Platform | High |
| 10:20 | Customer outcome verified | Journey metrics/reconciliation | Data + Payments | High |

Các mốc trong bảng là ví dụ giả định. Ghi nguồn và timezone thật khi thực hiện.

### 13.2. Mẫu decision record

~~~yaml
incident_decision:
  decision_id: DEC-EXAMPLE-07
  incident_id: INC-EXAMPLE-004
  decided_at: 2026-12-01T09:45:00Z
  decision_owner: incident_commander
  approver_role: change_authority
  summary: disable-feature-flag-for-affected-cohort
  scope:
    tenant: tenant-a
    client_version: 8.4.2
    journey: checkout-create-payment-intent
  evidence:
    - cohort-failure-analysis
    - effective-flag-audit
    - safe-reproduction
  expected_effect: restore-compatible-client-flow
  risks:
    - unintended-impact-if-cohort-selector-is-wrong
  stop_conditions:
    - checkout-success-regresses
    - payment-unknown-count-increases
  verification:
    owner: data-and-payments
    criteria:
      - cohort-checkout-success-returns-to-baseline
      - payment-state-reconciliation-passes
  status: approved
~~~

### 13.3. Mẫu hypothesis register

~~~yaml
hypotheses:
  - id: H1
    statement: "App 8.4.2 payload is incompatible with current API contract"
    owner: mobile-engineering
    evidence_for:
      - client-release-diff
    evidence_against:
      - none-yet
    test: "reproduce against approved test environment"
    status: investigating
    confidence: medium
    next_checkpoint: 2026-12-01T09:35:00Z
  - id: H2
    statement: "Payment provider is rejecting requests"
    owner: payments
    evidence_for:
      - none-yet
    evidence_against:
      - provider-decline-rate-normal
    test: "correlate provider references for affected attempts"
    status: weakened
    confidence: low
~~~

Hypothesis status có thể là investigating, supported, weakened, rejected hoặc confirmed. Chỉ dùng confirmed khi evidence đủ theo tiêu chuẩn review của nhóm.

## 14. Kịch bản phối hợp khi các nhóm không đồng ý

### 14.1. Mobile nói không phải app; SRE nói backend bình thường

IC không yêu cầu hai nhóm chọn một kết luận. Chia câu hỏi:
- Request có được tạo ở client không?
- Request có đi qua network/gateway không?
- Payload có hợp lệ theo contract không?
- Backend có nhận và xử lý request không?
- Business outcome có hoàn tất không?

Mỗi nhóm cung cấp evidence ở ranh giới mình sở hữu.

### 14.2. Support nói nhiều khách hàng bị ảnh hưởng; Data chỉ thấy ít event

Kiểm tra:
- Ticket có trùng user/session?
- Event telemetry có bị mất ở client?
- Khách hàng có dùng nhiều account/tenant?
- Denominator có bao gồm attempt không đi tới backend?
- Timezone/time window có khớp?
- Support report có symptom giống nhau hay đang gộp nhiều lỗi?

Không chọn nguồn dữ liệu chỉ vì nó dễ truy vấn. Ghi limitation và confidence.

### 14.3. Product muốn giữ feature; Operations muốn tắt

IC điều phối quyết định theo:
- Severity và customer impact.
- Evidence về failure mode.
- Risk nếu tiếp tục.
- Blast radius của disable/rollback.
- Workaround và recovery options.
- Authority/approval.
- Stop condition và verification.

Ghi trade-off và approver. Không để tranh luận kéo dài trong khi impact tiếp tục tăng.

### 14.4. Executive muốn ETA trước khi có evidence

Communications Lead đưa:
- Trạng thái hiện tại.
- Việc đang được kiểm tra.
- Decision checkpoint kế tiếp.
- Thời điểm cập nhật tiếp theo.

Không bịa ETA. Có thể nêu estimate range nếu có cơ sở, gắn confidence và giả định.

### 14.5. Vendor khẳng định không có lỗi

Ghi nhận statement của vendor như một input, rồi kiểm tra:
- Provider reference/trace.
- Contractual status signal.
- Regional behavior.
- Timeout/retry pattern.
- Customer journey outcome.

Không chuyển trách nhiệm cho vendor chỉ vì provider dashboard xanh.

## 15. Ranh giới và quyền quyết định

### 15.1. Ai quyết định điều gì?

| Quyết định | Người/role chịu trách nhiệm | Tham vấn |
|---|---|---|
| Declare incident và severity | IC hoặc authority theo policy | On-call, Support, SRE |
| Xác nhận customer impact | IC tổng hợp | Support, Data, Product |
| Kết luận technical finding | Technical owner | Các workstream liên quan |
| Production mitigation | Change authority/service owner theo policy | IC, Technical Lead, Security khi cần |
| Customer-facing update | Communications/authorized owner | IC, Support, Legal nếu cần |
| Payment/data reconciliation | Payments/Data owner | IC, Finance/Support nếu cần |
| Stand down/resolution | IC theo exit criteria | Service owner và workstream owners |

### 15.2. Không nhầm IC với technical approver

IC điều phối và giữ situational awareness. Người có authority theo change/security/data policy vẫn phê duyệt hành động tương ứng. Khi cần quyết định khẩn cấp, escalation path phải rõ và có audit.

### 15.3. Escalation khi authority vắng mặt

- Dùng fallback approver đã được chỉ định.
- Ghi thời điểm yêu cầu và thời hạn cần quyết định.
- Escalate theo severity.
- Dùng safe containment đã được phê duyệt nếu có.
- Không tự tạo quyền hoặc bypass control.

## 16. Runbook: customer report nhưng aggregate dashboard bình thường

~~~text
RUNBOOK — Customer-reported failure with green aggregate dashboard

TRIGGER
  A credible customer report indicates a business journey failure,
  while aggregate service metrics remain within normal thresholds.

1. ACKNOWLEDGE THE REPORT
   - Confirm symptom, time window, journey step and safe references.
   - Do not dismiss the report based on aggregate health.
   - Do not request secrets or repeated risky transactions.

2. CREATE A TRIAGE RECORD
   - Deduplicate tickets without losing customer/cohort breadth.
   - Record facts, unknowns and hypotheses separately.
   - Assign a triage owner and next checkpoint.

3. SEGMENT THE SIGNAL
   - Compare tenant, region, client version, route and journey step.
   - Inspect business outcomes and client-side telemetry.
   - Validate numerator, denominator and sample size.

4. ASSESS RISK
   - Check payment/data/security implications.
   - Declare/escalate if material impact or critical risk is evident.
   - Otherwise run a bounded investigation with clear declare triggers.

5. ESTABLISH INCIDENT COMMAND
   - Assign IC, Technical Lead, Scribe and Communications Lead.
   - Create parallel workstreams with owners and deliverables.
   - Maintain one timeline, decision log and hypothesis register.

6. INVESTIGATE IN PARALLEL
   - Support: customer breadth and symptom.
   - Data: cohort and journey analysis.
   - Mobile/Product: client release and feature behavior.
   - SRE/Platform: backend, config and routing.
   - Payments: provider and transaction state.
   - Security: join if abuse, exposure or privacy risk is suspected.

7. MITIGATE SAFELY
   - Choose the narrowest safe scope.
   - Obtain required approval.
   - Record expected effect, risks, stop conditions and rollback.
   - Verify both technical and customer outcomes.

8. COMMUNICATE
   - State known facts, unknowns, action and next update time.
   - Tailor detail to customer, support and executive audiences.
   - Correct or supersede inaccurate statements transparently.

9. VERIFY RECOVERY
   - Check affected cohort and complete user journey.
   - Reconcile payment/order/data state.
   - Monitor support reports and side effects.
   - Distinguish mitigated, restored and resolved.

10. CLOSE AND LEARN
    - Record resolution evidence and residual actions.
    - Update monitoring, intake, runbooks and release checks.
    - Review why aggregate metrics missed the cohort signal.
~~~

Runbook này là khung phối hợp; áp dụng severity, change, privacy, security và customer communication policy của tổ chức.

## 17. Bản đồ thông tin và nhịp điều phối

### 17.1. Những gì IC cần biết ở mọi thời điểm

- Impact hiện tại và trend theo cohort.
- Fact, hypothesis và unknown đang mở.
- Workstream owner và checkpoint kế tiếp.
- Mitigation state: proposed, approved, applied hay verified.
- Risk về payment, data, security và customer experience.
- Quyết định đang chờ authority.
- Customer/support/executive update gần nhất.
- Thời điểm update kế tiếp.
- Exit criteria và residual follow-up.

### 17.2. Nhịp điều phối gợi ý

| Hoạt động | Khi nào | Nội dung |
|---|---|---|
| IC sync ngắn | Theo cadence severity | Impact, evidence mới, blocker, decision |
| Workstream update | Theo checkpoint | Hypothesis, test, finding, next step |
| Support sync | Theo lượng report hoặc cadence | Ticket breadth, customer concern, safe wording |
| Communications review | Trước update trọng yếu | Accuracy, audience, next update |
| Decision checkpoint | Khi có mitigation/approval | Option, risk, owner, stop condition |
| Recovery check | Sau mitigation | Cohort outcome, data reconciliation, side effects |

Không biến mọi sync thành cuộc họp dài. Dùng update async khi phù hợp; gọi live sync khi cần quyết định liên nhóm.

### 17.3. Handoff giữa IC

Handoff cần:
- Severity và customer impact hiện tại.
- Vì sao incident được declare dù aggregate dashboard xanh.
- Cohort đã xác minh và giới hạn của phân tích.
- Hypothesis đã supported/weakened/rejected.
- Mitigation, approval và verification.
- Payment/data/security risk.
- Pending decisions và owner.
- Customer update đã gửi và cam kết tiếp theo.
- Điều kiện escalate/stand down.

Người nhận phải read-back các risk và action critical, rồi explicit accept ownership.

## 18. Các metric giúp cải thiện tình huống này

### 18.1. Customer signal to triage

Time to triage = triage_owner_assigned_at − first_customer_report_at

Đo thời gian từ report đầu tiên tới khi có người sở hữu triage. Cần ghi report channel và timezone.

### 18.2. Time to cohort identification

Time to cohort identification = cohort_scope_confirmed_at − first_customer_report_at

Cần định nghĩa “confirmed” là có evidence đủ dùng để mô tả cohort, không phải root cause đã biết.

### 18.3. Cohort detection coverage

Đo tỷ lệ user journey quan trọng có telemetry đủ để phân tích theo dimension phù hợp.

Coverage = critical journeys with required cohort signals / critical journeys in scope × 100%

Không chỉ đo có dashboard; phải kiểm tra metric có numerator, denominator và event completeness.

### 18.4. Customer impact estimation latency

Đo thời gian từ report đầu tiên tới estimate có scope và confidence. Ghi rõ estimate được cập nhật khi có evidence mới.

### 18.5. Communication timeliness

Đo tỷ lệ update phát hành đúng cadence và tỷ lệ update cần correction trọng yếu. Tách timeliness khỏi accuracy.

### 18.6. Recovery verification coverage

Đo tỷ lệ cohort bị ảnh hưởng có recovery evidence ở business journey và data/payment state trước khi declare resolved.

### 18.7. Tránh metric gaming

Không dùng “time to declare” để khuyến khích declare càng sớm càng tốt mà không đánh giá evidence; không dùng “ticket count” để đo breadth; không dùng “dashboard green time” thay customer recovery. Kết hợp timeline, cohort outcome, quality review và decision rationale.

## 19. Những lỗi phối hợp thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
|---|---|---|
| Bác bỏ report vì dashboard xanh | Bỏ sót cohort failure | Xác minh theo journey và cohort |
| Chỉ đếm ticket | Đánh giá sai số user/impact | Deduplicate nhưng giữ unique customer/session |
| Support tự kết luận root cause | Tạo narrative không có evidence | Support ghi symptom, kỹ thuật xác minh cause |
| Mỗi team dùng time window khác | Kết quả mâu thuẫn | Thống nhất incident window/timezone |
| Nhiều nhóm truy vấn cùng dữ liệu không phối hợp | Lãng phí và kết luận lệch | Workstream owner, query scope và shared timeline |
| Chỉ nhìn backend 5xx | Bỏ sót client/business failure | Đo client event và business outcome |
| Mitigation quá rộng | Tạo impact mới | Chọn cohort nhỏ nhất an toàn và canary |
| Replay giao dịch UNKNOWN | Duplicate charge/order | Reconcile trước khi retry/replay |
| Customer update nói chắc root cause | Mất niềm tin khi phải sửa | Nêu fact, unknown, action và next update |
| Declared resolved khi API xanh | Journey/data còn lỗi | Verify end-to-end customer outcome |
| Không có decision owner | Tranh luận kéo dài | IC điều phối và authority rõ |
| Handoff không explicit accept | Ownership gap | Read-back và acceptance |

## 20. Checklist cho IC và các workstream

### 20.1. Intake và triage

- [ ] Customer report được ghi nhận và có response owner.
- [ ] Symptom, timestamp, journey step và safe references được lưu.
- [ ] Sensitive data không bị yêu cầu qua kênh không an toàn.
- [ ] Ticket được deduplicate mà không làm mất breadth.
- [ ] Fact, unknown và hypothesis được tách.
- [ ] Dashboard được phân đoạn theo cohort liên quan.
- [ ] Business/payment/data/security risk được xem xét.
- [ ] Có timebox và declare trigger rõ nếu chưa declare.

### 20.2. Incident coordination

- [ ] IC và severity provisional/confirmed rõ.
- [ ] Technical Lead, Scribe, Communications Lead được chỉ định.
- [ ] Workstream có owner, question, deliverable và checkpoint.
- [ ] Timeline và decision log dùng chung.
- [ ] Authority cho production change được xác định.
- [ ] Conflict được giải quyết bằng evidence và risk.
- [ ] Customer/support update có owner và cadence.

### 20.3. Mitigation và recovery

- [ ] Mitigation có scope nhỏ nhất an toàn.
- [ ] Approval, risk, stop condition và rollback rõ.
- [ ] Customer outcome được kiểm tra theo cohort.
- [ ] Payment/order/data state được reconcile.
- [ ] Side effects và support reports được theo dõi.
- [ ] Recovery claim chỉ đưa ra khi evidence đạt.
- [ ] Residual action có owner và checkpoint.

### 20.4. Sau incident

- [ ] Timeline, hypotheses và decisions được hoàn chỉnh.
- [ ] Vì sao aggregate dashboard không phát hiện cohort được phân tích.
- [ ] Monitoring/alert gap có action.
- [ ] Support intake và customer wording được cập nhật.
- [ ] Release/config guardrail được review.
- [ ] Action có owner, priority, due date và effectiveness test.

## 21. Bài tập áp dụng có lời giải

### Bài A — Một report, dashboard xanh

Một khách hàng báo lỗi checkout; aggregate availability là 99,99%.

**Câu hỏi:** Phản ứng đầu tiên?

**Gợi ý:** Ghi nhận report, lấy symptom/time window/journey step và safe reference; phân công triage owner. Không bác bỏ dựa trên aggregate dashboard.

### Bài B — Bảy ticket, một người dùng

Support thấy 7 ticket nhưng cùng một user/session retry.

**Câu hỏi:** Báo cáo breadth thế nào?

**Gợi ý:** Deduplicate thành một user/session, giữ 7 attempt và kết quả từng lần. Không đếm ticket như 7 khách hàng độc lập.

### Bài C — Một tenant bị ảnh hưởng

Cohort tenant A có 30% failure, toàn hệ thống 0,05%.

**Câu hỏi:** Có thể mở incident?

**Gợi ý:** Đánh giá business criticality, scope và risk theo policy. Aggregate thấp không loại trừ incident ở tenant trọng yếu.

### Bài D — Request không có trong backend log

Customer report lỗi nhưng backend không có request.

**Câu hỏi:** Kết luận gì?

**Gợi ý:** Chỉ kết luận request chưa được quan sát ở backend log trong phạm vi/time window đã kiểm tra. Kiểm tra client telemetry, gateway, DNS/network và logging completeness.

### Bài E — Payments nói provider bình thường

Provider status page xanh, khách hàng vẫn không checkout được.

**Câu hỏi:** Cần kiểm tra gì?

**Gợi ý:** Correlate provider reference, authorization outcome, payment method, tenant, region và transaction state. Status page aggregate không đại diện mọi request.

### Bài F — App release và feature flag

Chỉ app 8.4.2 với flag bật bị lỗi.

**Câu hỏi:** Workstream nào phối hợp?

**Gợi ý:** Mobile xác minh payload/release; Platform xác minh effective flag; Data đo cohort; Product/IC đánh giá scope mitigation; Payments kiểm tra side effects.

### Bài G — Một giao dịch UNKNOWN

App báo thất bại nhưng khách hàng có thể đã bị charge.

**Câu hỏi:** Có hướng dẫn thử lại?

**Gợi ý:** Không. Reconcile provider/payment/order state trước; dùng idempotency và support procedure phù hợp.

### Bài H — Hai nhóm bất đồng

Mobile cho rằng backend lỗi; SRE cho rằng client không gửi request.

**Câu hỏi:** IC nên làm gì?

**Gợi ý:** Chia trace boundary: client creation, network, gateway, API contract, backend processing và business outcome. Giao owner cho từng evidence.

### Bài I — Không biết severity

Có báo cáo nhưng chưa biết số user bị ảnh hưởng.

**Câu hỏi:** Chờ biết đủ mới declare?

**Gợi ý:** Dùng severity provisional theo risk/criticality; đặt timebox và trigger escalation. Không để uncertainty làm trì hoãn ứng phó với payment/data/security risk.

### Bài J — Product phản đối tắt flag

Product lo mất conversion; Operations muốn disable flag.

**Câu hỏi:** Cách ra quyết định?

**Gợi ý:** So sánh impact tiếp tục, blast radius, workaround, scope disable, stop condition và approval. Ghi rationale và verification.

### Bài K — Customer muốn ETA

Root cause chưa xác định nhưng khách hàng yêu cầu thời điểm sửa.

**Câu hỏi:** Trả lời thế nào?

**Gợi ý:** Nêu trạng thái đã xác minh, việc đang làm, checkpoint tiếp theo và thời điểm update. Không bịa ETA; chỉ đưa estimate có confidence và giả định.

### Bài L — Dashboard xanh sau mitigation

Aggregate metrics xanh, nhưng cohort app 8.4.2 vẫn fail.

**Câu hỏi:** Đã recovered?

**Gợi ý:** Chưa. Theo dõi cohort outcome và journey end-to-end; không dùng aggregate recovery thay cho affected cohort recovery.

### Bài M — Ticket mới giảm

Support không nhận ticket mới trong 10 phút.

**Câu hỏi:** Đủ bằng chứng stand down?

**Gợi ý:** Chưa đủ nếu không có telemetry, synthetic/customer outcome và reconciliation. Xem window phù hợp và delayed reports.

### Bài N — Workstream không có owner

Data và Support đều nghĩ nhóm kia đang phân tích cohort.

**Câu hỏi:** Xử lý?

**Gợi ý:** IC chỉ định một accountable owner, deliverable và checkpoint; ghi vào incident record.

### Bài O — Update nói đã fix

Feature flag đã tắt nhưng chưa kiểm tra payment reconciliation.

**Câu hỏi:** Cần sửa wording?

**Gợi ý:** Nói mitigation đã áp dụng và đang xác minh business/data outcome; không tuyên bố fully recovered.

### Bài P — Customer gửi screenshot chứa dữ liệu nhạy cảm

Ticket có card data hoặc PII.

**Câu hỏi:** Làm gì?

**Gợi ý:** Hạn chế truy cập, xử lý theo privacy/security policy, không sao chép sang incident chat; xin reference đã redacted và secure evidence handling.

### Bài Q — Hai tenant có symptom khác nhau

Một tenant gặp timeout, tenant khác gặp order confirmation missing.

**Câu hỏi:** Có nên gộp một incident?

**Gợi ý:** Dùng shared incident khi có dependency/failure mode chung được nghi ngờ, nhưng giữ symptom/cohort/workstream riêng. Tách incident nếu nguyên nhân/phạm vi độc lập theo policy.

### Bài R — Sau incident chỉ tăng alert threshold coverage

Đội thêm alert aggregate nhưng không thêm cohort signal.

**Câu hỏi:** Gap còn lại?

**Gợi ý:** Cần business journey metrics, dimension phù hợp, denominator, client-side telemetry và synthetic journey. Test bằng cohort nhỏ để chứng minh alert phát hiện được.

## 22. Debrief: điều gì làm phối hợp hiệu quả?

Sau tabletop hoặc incident thật, hỏi:
- Customer report đầu tiên có được ghi nhận đúng và nhanh?
- Team có nhầm aggregate health với universal health?
- Cohort nào được xác định và cohort nào chưa quan sát được?
- Có điểm mù telemetry ở client hoặc business journey?
- Ai chịu trách nhiệm customer impact assessment?
- Workstream có bị trùng hoặc bỏ sót?
- IC có authority và situational awareness đầy đủ?
- Mitigation có quá rộng hoặc tạo side effect?
- Customer update có trung thực về uncertainty?
- Recovery có được xác nhận bằng customer outcome?
- Action nào giảm khả năng lặp lại?

## 23. Chỉ số theo dõi cải tiến

| Chỉ số | Ý nghĩa |
|---|---|
| Time to triage owner | Từ customer report tới owner triage |
| Time to cohort identification | Từ report tới scope cohort có evidence |
| Customer report acknowledgement | Tỷ lệ report được phản hồi theo target |
| Cohort telemetry coverage | Journey/cohort có signal đủ để phân tích |
| Time to incident declaration | Từ trigger đủ điều kiện tới declare |
| Workstream ownership coverage | Tỷ lệ workstream có owner accept |
| Hypothesis checkpoint adherence | Tỷ lệ giả thuyết được review đúng checkpoint |
| Customer update timeliness | Tỷ lệ update đúng cadence |
| Recovery verification coverage | Tỷ lệ cohort có business outcome verification |
| Post-incident action completion | Action cải thiện có owner và effectiveness evidence |

Không dùng một chỉ số để xếp hạng Support hoặc On-call. Kết hợp metric, sample review, customer feedback và incident context.

## 24. Những điều không nên làm

- Không bác bỏ report chỉ vì dashboard aggregate xanh.
- Không khẳng định mọi report là cùng một incident khi chưa kiểm tra symptom.
- Không dùng số ticket thay cho số user/attempt.
- Không đòi khách hàng lặp lại giao dịch có thể tạo charge/order.
- Không gửi raw customer data qua kênh không an toàn.
- Không để mỗi team tự tuyên bố root cause.
- Không thay đổi production khi chưa có scope, authority và rollback.
- Không tuyên bố resolved chỉ dựa trên API health.
- Không che giấu uncertainty hoặc sửa customer update âm thầm.
- Không đóng incident khi transaction/data state còn chưa rõ.

## 25. Kết luận thực hành

Customer report là một tín hiệu vận hành có giá trị, kể cả khi dashboard tổng hợp chưa thay đổi. Việc cần làm là chuyển trải nghiệm thành evidence có thể kiểm tra: symptom, time window, journey step, cohort, denominator và business outcome. Sau đó tổ chức các workstream để xác minh ở từng ranh giới client, network, backend, provider, configuration và data.

Incident Command giúp các nhóm cùng làm việc trên một timeline, hypothesis register và decision log. Support bảo đảm tiếng nói khách hàng không bị mất; Data làm rõ cohort; Engineering và SRE xác minh technical path; Product cân nhắc customer trade-off; Payments/Data bảo vệ transaction integrity; Communications duy trì thông tin chính xác. Mọi mitigation cần scope, authority, risk, stop condition và verification.

**Một dashboard xanh không thể thay thế việc xác minh trải nghiệm khách hàng. Một incident được phối hợp tốt là incident mà tín hiệu nhỏ được lắng nghe, bằng chứng được kiểm tra, trách nhiệm được phân công và recovery được xác nhận ở đúng hành trình đã bị ảnh hưởng.**
