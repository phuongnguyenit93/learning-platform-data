# Kiểm thử đường truyền cảnh báo tới người tiếp nhận thực tế

Một alert rule có thể chuyển sang trạng thái `firing` nhưng người trực vẫn không nhận được thông báo. Alert có thể bị route nhầm team, bị silence, lỗi tích hợp với notification provider, gửi đến lịch trực đã hết hiệu lực hoặc bị đánh dấu resolved trước khi người nhận nhìn thấy. Một email test gửi thành công từ tài khoản quản trị cũng chưa chứng minh cảnh báo production đi qua đúng routing, đúng kênh và đến đúng người đang trực.

Kiểm thử đường truyền cảnh báo (alert delivery path test) xác minh toàn bộ chuỗi từ lúc điều kiện cảnh báo được tạo đến khi người nhận thực tế nhận, acknowledge và escalation hoạt động theo policy. Phạm vi kiểm thử gồm rule evaluation, alert routing, grouping/deduplication, contact point, notification provider, on-call schedule, acknowledgement, timeout, escalation và ghi nhận trạng thái. Mục tiêu là chứng minh cảnh báo quan trọng có thể đến đúng người trong thời gian yêu cầu và có bằng chứng để điều tra khi một mắt xích thất bại.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, khả năng phát hiện và thông báo sự cố là một phần của mức sẵn sàng vận hành trước production. Module tập trung vào ownership, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; vì vậy ORR cần xác nhận alert không chỉ được cấu hình mà còn được nhận và xử lý bởi người có trách nhiệm. Bài học này trình bày cách kiểm thử end-to-end có kiểm soát, đo thời gian giao nhận, xác nhận escalation và lưu bằng chứng bàn giao.

## 1. Phạm vi của đường truyền cảnh báo

Một đường truyền điển hình có các thành phần sau:

```mermaid
flowchart TD
    A[Service telemetry] --> B[Alert rule evaluation]
    B --> C[Alert manager / event router]
    C --> D[Grouping, dedup, inhibition, silence]
    D --> E[Routing policy]
    E --> F[Contact point / notification integration]
    F --> G[Email, chat, SMS, push or paging provider]
    G --> H[Actual on-call recipient]
    H --> I[Acknowledge]
    I --> J[Incident / alert state update]
    I -->|No acknowledgement before timeout| K[Escalation policy]
    K --> L[Backup on-call / incident commander]
```

Mỗi mắt xích có thể lỗi độc lập. Ví dụ, rule đánh giá đúng nhưng label `team` sai khiến alert bị route vào queue không có người nhận; contact point đúng nhưng token tích hợp hết hạn; notification provider trả thành công nhưng số điện thoại hoặc thiết bị của người trực không còn hoạt động; hoặc on-call schedule chưa cập nhật người thay ca.

### 1.1. Phân biệt các trạng thái

| Trạng thái | Ý nghĩa | Bằng chứng cần có |
|---|---|---|
| Rule evaluated | Điều kiện được đánh giá | Evaluation result, query và timestamp |
| Alert firing | Alert được tạo hoặc chuyển sang firing | Alert ID/fingerprint và labels |
| Routed | Alert được gán vào route/receiver | Routing decision và receiver ID |
| Notification attempted | Hệ thống bắt đầu gửi thông báo | Attempt timestamp và provider request/reference |
| Provider accepted | Provider xác nhận tiếp nhận yêu cầu gửi | Provider response hoặc delivery reference |
| Delivered | Kênh/thiết bị xác nhận đã giao, nếu provider hỗ trợ | Delivery receipt/status |
| Received | Người nhận thực tế nhìn thấy thông báo | Xác nhận từ người thử hoặc test recipient |
| Acknowledged | Người nhận nhận trách nhiệm xử lý | Acknowledgement event và actor |
| Escalated | Không ack đúng hạn hoặc cần thêm thẩm quyền | Escalation event và recipient tiếp theo |
| Resolved/closed | Điều kiện alert đã clear và incident được xử lý theo quy trình | Recovery evidence và closure record |

Không đánh đồng `provider accepted` với `delivered`, hoặc `delivered` với `acknowledged`. Một provider có thể nhận yêu cầu gửi nhưng thiết bị offline; một thiết bị có thể hiển thị thông báo nhưng người trực chưa nhận trách nhiệm. Hãy dùng đúng trạng thái mà nền tảng thực sự cung cấp và bổ sung xác nhận của người nhận trong bài kiểm thử.

### 1.2. Xác định ranh giới kiểm thử

Kiểm thử cần nói rõ bắt đầu và kết thúc ở đâu. Một test chỉ xác nhận rule firing không kiểm tra notification delivery. Một test chỉ gửi email trực tiếp không đi qua routing. Với alert Critical/High, nên kiểm tra đến acknowledgement và escalation theo policy.

Ghi rõ những phần không thể quan sát tự động, ví dụ provider không cung cấp delivery receipt hoặc không có API xác nhận người nhận đã xem. Dùng test recipient xác nhận thủ công và lưu thời gian thực tế.

## 2. Xác định mục tiêu và tiêu chí pass/fail

Trước khi chạy test, định nghĩa câu hỏi cần trả lời:

- Alert có được tạo khi điều kiện test xảy ra không?
- Alert có đi qua đúng routing policy theo service, environment và severity không?
- Notification có đến đúng contact point và người đang trực không?
- Nội dung có đủ thông tin để nhận diện sự cố và mở dashboard/runbook không?
- Người nhận có thể acknowledge bằng kênh được hỗ trợ không?
- Nếu không acknowledge, escalation có đến đúng người tiếp theo đúng thời hạn không?
- Trạng thái resolved có được truyền đến các hệ thống liên quan không?
- Toàn bộ thời gian và kết quả có thể truy vết bằng ID không?

### 2.1. Tiêu chí kiểm thử tối thiểu

| Tiêu chí | Pass khi | Fail khi |
|---|---|---|
| Rule | Test condition tạo đúng alert | Không firing, firing sai rule hoặc sai labels |
| Routing | Alert được route đến đúng receiver/team | Sai team, rơi vào default route không có owner hoặc bị loại ngoài dự kiến |
| Delivery | Người thử nhận thông báo qua kênh được chỉ định trong thời hạn | Không nhận, nhận trễ hoặc provider báo lỗi |
| Content | Service, severity, scope, summary và links chính xác | Thiếu context, sai môi trường hoặc link không truy cập được |
| Acknowledgement | Ack được ghi nhận với đúng actor và thời điểm | Người nhận không ack được hoặc state không cập nhật |
| Escalation | Khi không ack, recipient tiếp theo nhận đúng alert | Không escalate, escalate sai nhóm hoặc quá thời hạn |
| Resolution | Resolved được đồng bộ và incident đóng theo điều kiện | Alert vẫn active, duplicate notification hoặc đóng nhầm |
| Audit | Có log/event để tái dựng đường truyền | Thiếu timestamp, ID, routing decision hoặc kết quả provider |

### 2.2. Đặt mục tiêu thời gian

Định nghĩa các mốc thời gian riêng:

- `T_detect`: từ khi test condition bắt đầu đến khi rule tạo alert.
- `T_route`: từ lúc alert được tạo đến khi có routing decision.
- `T_notify`: từ lúc route thành công đến lúc provider được gọi.
- `T_deliver`: từ lúc gửi đến lúc provider xác nhận delivered hoặc người thử xác nhận nhận.
- `T_ack`: từ lúc nhận đến lúc acknowledgement được ghi nhận.
- `T_escalate`: từ lúc hết acknowledgement timeout đến lúc recipient kế tiếp được thông báo.

Thời gian end-to-end đến người nhận có thể tính từ mốc tạo test event đến lúc recipient xác nhận nhận. Không cộng các khoảng đo bị chồng lấp; lưu timestamp gốc để tính lại. Mục tiêu thời gian phải theo severity và policy nội bộ, không lấy một SLA chung cho mọi alert.

## 3. Chuẩn bị test an toàn

Kiểm thử notification có thể đánh thức người thật hoặc tạo incident giả. Cần thiết kế để test được đường truyền thực tế nhưng tránh nhầm với sự cố production.

### 3.1. Chọn loại test

| Loại test | Cách thực hiện | Phạm vi chứng minh |
|---|---|---|
| Unit/rule test | Kiểm tra biểu thức và label bằng fixture hoặc test rule | Rule logic và nội dung alert |
| Routing test | Gửi alert test qua router với label đại diện | Route, grouping, inhibition và receiver |
| Integration test | Gọi contact point hoặc notification provider trong môi trường test | Credential, endpoint và provider integration |
| End-to-end test | Tạo alert test qua pipeline, gửi đến test recipient và ack | Chuỗi từ rule đến người nhận |
| On-call drill | Thực hiện trong khung giờ đã thống nhất với người trực | Lịch trực, thiết bị, ack, escalation và handoff thực tế |

Unit/routing test nhanh và ít ảnh hưởng, nhưng không thay thế end-to-end test. On-call drill là bằng chứng mạnh về người nhận thực tế, nhưng phải được lên lịch và thông báo theo quy trình tổ chức.

### 3.2. Tạo test identity và test alert rõ ràng

Dùng alert name hoặc label dễ nhận biết, ví dụ:

- `AlertDeliveryPathTest`.
- `test_run_id` duy nhất.
- `environment=test` hoặc một scope test đã được định nghĩa.
- `severity=test` nếu routing policy có nhánh test riêng.
- `service` và `team` trỏ đến service/route cần kiểm tra.

Nếu cần xác minh route production thực tế, dùng test alert có đánh dấu rõ và chỉ định test recipient/on-call đã đồng ý tham gia. Không giả mạo một sự cố Critical thật hoặc tạo metric bất thường ảnh hưởng dashboard/SLO.

### 3.3. Thỏa thuận với người nhận

Trước on-call drill, xác nhận:

- Ngày giờ và khoảng thời gian test.
- Primary recipient và backup recipient tham gia.
- Kênh notification được kiểm tra.
- Nội dung test alert và cách nhận diện.
- Ai điều phối và ai ghi nhận thời gian.
- Điều kiện dừng test nếu có notification thật hoặc incident thật xảy ra.
- Cách kết thúc test và xác nhận mọi alert test đã resolved.

Không gửi thông báo test bất ngờ đến toàn bộ lịch trực. Nếu tổ chức có test schedule hoặc contact point riêng, ưu tiên dùng chúng; khi cần xác minh lịch production, giới hạn người nhận và thời gian theo phê duyệt.

### 3.4. Bảo vệ môi trường và dữ liệu

- Không dùng dữ liệu cá nhân, payment data hoặc secret trong payload test.
- Không tạo giao dịch nghiệp vụ thật nếu chỉ cần test notification.
- Dùng test tenant, synthetic event hoặc alert generator an toàn.
- Đánh dấu test để dashboard và incident reporting phân biệt với sự cố thật.
- Không để test label vô tình bypass các bước routing cần kiểm tra.
- Xóa/resolve test alert sau khi hoàn tất theo quy trình.

## 4. Kiểm tra lịch trực và recipient thực tế

Routing đến một team không chứng minh có người đang nhận trách nhiệm. Cần kiểm tra lịch trực tại thời điểm test và các quy tắc thay ca.

### 4.1. Kiểm tra on-call schedule

Xác minh:

- Primary on-call hiện tại và khoảng thời gian hiệu lực.
- Backup/escalation recipient.
- Time zone, ngày nghỉ, ngày lễ và lịch thay ca.
- Override hoặc temporary substitution đang hoạt động.
- Không có khoảng trống giữa hai ca.
- Contact details hoặc thiết bị đã được cập nhật và xác minh.
- Team/service mapping đúng với alert labels.

Không sao chép danh sách số điện thoại hoặc địa chỉ cá nhân vào tài liệu lesson. Lịch trực nên được quản lý trong hệ thống có RBAC và audit; alert chỉ cần tham chiếu đến team/schedule phù hợp.

### 4.2. Xác nhận đúng người nhận

Trong on-call drill, người tham gia xác nhận:

- Thông báo đến đúng thiết bị/tài khoản/kênh.
- Alert ID và test run ID khớp với test đang thực hiện.
- Nội dung hiển thị đầy đủ, không bị cắt mất severity hoặc link quan trọng.
- Người nhận biết đây là test, không nhầm incident thật.
- Ack được ghi nhận bằng đúng tài khoản của người nhận.

Nếu người đang trực thay đổi trong lúc test, ghi lại recipient tại thời điểm alert được route. Không suy luận recipient từ lịch hiện tại sau khi test kết thúc.

### 4.3. Kiểm tra các kênh notification

Với mỗi kênh được policy sử dụng, xác minh:

- Email: địa chỉ nhóm hoặc contact đúng, message không vào spam/quarantine, link có thể mở.
- Chat: bot/integration có quyền gửi vào đúng channel, message không bị policy chặn.
- Paging/mobile push: thiết bị đăng ký còn hoạt động, notification permission và do-not-disturb policy phù hợp với mức độ khẩn cấp.
- SMS/voice: provider, số nhận, quốc gia/region và quy định gửi tin hỗ trợ; kiểm tra receipt nếu có.
- Incident management tool: alert tạo hoặc cập nhật incident đúng service, severity và owner.

Không mặc định mọi tổ chức dùng tất cả các kênh. Chỉ kiểm tra kênh đã được chọn trong policy cho từng severity.

## 5. Kiểm thử routing policy

Routing thường dựa trên labels như service, team, environment, severity hoặc alert class. Một label thiếu hoặc sai có thể làm alert rơi vào default route.

### 5.1. Lập ma trận routing

| Test case | Labels đầu vào | Recipient mong đợi |
|---|---|---|
| Production critical | `environment=production`, `severity=critical`, `team=orders` | Orders primary on-call và incident path theo policy |
| Production high | `environment=production`, `severity=high`, `team=orders` | Orders on-call |
| Dependency-owned | `dependency=database`, `team=orders` | Orders on-call và database owner theo policy |
| Non-production | `environment=staging` | Staging/test channel, không paging production |
| Unknown team | Team label không hợp lệ | Default route có owner hoặc reject rõ ràng theo policy |
| Missing severity | Thiếu severity | Default handling an toàn, không âm thầm bỏ alert |
| Test alert | `test_run_id` và test marker | Test recipient hoặc route đã thỏa thuận |

Ma trận phải phản ánh policy thật. Test cả trường hợp hợp lệ và bất thường; đừng chỉ kiểm tra một alert mẫu với đầy đủ labels.

### 5.2. Kiểm tra thứ tự route và fallback

Xác minh:

- Route cụ thể được đánh giá trước hay sau default route theo semantics của nền tảng.
- Điều kiện match có đúng kiểu dữ liệu và label name không.
- Một alert có thể match nhiều route hay chỉ một route.
- Fallback có gửi đến owner có thể tiếp nhận không.
- Nếu receiver không tồn tại hoặc provider lỗi, có retry hoặc fallback không.
- Có trường hợp silence/inhibition làm mất alert ngoài dự kiến không.

Fallback không nên gửi mọi alert vào một kênh đông người mà không có owner. Nếu không thể định tuyến, cần phát sinh tín hiệu về lỗi routing hoặc delivery pipeline để team vận hành biết.

### 5.3. Grouping và deduplication

Gửi nhiều alert cùng fingerprint để kiểm tra grouping/deduplication có hoạt động đúng. Kiểm tra một alert mới có được gắn vào notification group hiện có hay bị gửi lặp. Đồng thời kiểm tra alert có owner/action khác nhau không bị gộp quá mức.

Đối với alert Critical hoặc correctness, bảo đảm grouping không làm mất chi tiết cần hành động. Test cả trường hợp alert resolved và firing lại để xác nhận notification update đúng.

### 5.4. Silence và inhibition

Kiểm tra alert test không bị silence ngoài dự kiến. Với test case cần xác minh silence/inhibition, tạo scope test riêng và xác nhận:

- Rule nào đang suppress alert.
- Lý do, owner và thời hạn silence.
- Alert nào vẫn được phép đi qua.
- Khi silence hết hạn, notification có hoạt động lại.
- Symptom hoặc security/correctness alert quan trọng không bị che khuất.

Không xóa hoặc sửa silence production chỉ để làm test pass nếu chưa có change approval.

## 6. Kiểm tra notification provider và tích hợp

Sau khi routing chọn đúng contact point, notification cần đi qua provider thành công.

### 6.1. Kiểm tra credential và quyền tích hợp

- API token, webhook secret hoặc OAuth credential còn hiệu lực.
- Credential có scope tối thiểu cần thiết.
- Bot/app có quyền gửi vào đúng workspace/channel.
- Secret rotation không làm integration dùng credential cũ.
- TLS certificate, endpoint allowlist và DNS hoạt động.
- Provider quota/rate limit đủ cho burst trong incident.
- Credential expiry có alert owner và quy trình rotation.

Không in credential hoặc secret ra log khi test. Chỉ ghi trạng thái kiểm tra, secret version/reference và lỗi đã được mask.

### 6.2. Xử lý provider failure

Kiểm thử hoặc tabletop các tình huống:

- Provider timeout hoặc trả 5xx.
- Provider rate limit/429.
- Webhook endpoint không truy cập được.
- Token hết hạn hoặc bị thu hồi.
- DNS/TLS failure.
- Provider nhận request nhưng delivery receipt không đến.
- Notification được gửi nhưng callback/ack webhook thất bại.

Xác minh retry có backoff/jitter, giới hạn số lần thử và không tạo notification storm. Nếu provider chính lỗi, fallback channel cần hoạt động theo policy và có log về đường gửi thay thế.

### 6.3. Idempotency và duplicate delivery

Provider hoặc webhook có thể gửi lại callback. Hệ thống tiếp nhận cần xử lý event trùng an toàn. Dùng notification ID/event ID hoặc idempotency key để tránh tạo nhiều incident hoặc ghi nhiều acknowledgement cho cùng một sự kiện.

Một alert có thể được gửi qua nhiều kênh dự phòng; phân biệt duplicate có chủ ý với duplicate ngoài ý muốn. Nội dung nên thể hiện cùng alert ID để người trực nhận ra các thông báo thuộc một incident.

## 7. Kiểm thử acknowledgement

Nhận notification mới chỉ là một phần. Cần xác nhận người nhận có thể nhận trách nhiệm xử lý và trạng thái được cập nhật đúng.

### 7.1. Kênh acknowledgement

Kiểm tra các cách ack được cấu hình:

- Nút acknowledge trong incident/paging application.
- Lệnh hoặc action trong chat integration.
- Link ack an toàn từ notification.
- Giao diện alert manager nếu đó là quy trình chính thức.

Xác minh thao tác ack yêu cầu đúng identity, không cho phép người không có quyền nhận trách nhiệm thay team và không làm mất lịch sử alert.

### 7.2. Các trường cần ghi nhận

- Alert/incident ID.
- Người acknowledge và team.
- Timestamp.
- Kênh ack.
- Trạng thái trước và sau ack.
- Correlation/test run ID.

Kiểm tra ack event xuất hiện trong incident tool hoặc alert manager, không chỉ dựa vào việc người thử nhấn nút. Nếu ack thành công ở một hệ thống nhưng không đồng bộ sang hệ thống khác, ghi nhận đây là lỗi tích hợp.

### 7.3. Kiểm tra acknowledgement timeout

Xác minh timeout bắt đầu từ mốc nào, có tạm dừng khi người nhận mở notification hay chỉ khi ack được ghi nhận, và hành vi khi alert resolved trước timeout. Không để một notification đã resolved tiếp tục escalation như incident đang active, trừ khi policy yêu cầu thông báo kết quả.

## 8. Kiểm thử escalation

Escalation bảo đảm cảnh báo không bị bỏ quên khi primary recipient không phản hồi hoặc cần thẩm quyền khác.

### 8.1. Escalation path

Một policy có thể gồm:

1. Gửi primary on-call.
2. Nếu không ack trong thời gian quy định, gửi backup on-call.
3. Nếu vẫn không ack hoặc tác động tăng, gửi service owner/incident commander.
4. Nếu incident ảnh hưởng dependency hoặc nghiệp vụ, thông báo owner tương ứng.

Thời hạn và thứ tự phải theo severity và quy định tổ chức. Không dùng một thời gian escalation cho mọi loại alert.

### 8.2. Test không acknowledgement

Trong test window đã thỏa thuận:

1. Tạo alert test qua routing path.
2. Xác nhận primary recipient nhận được notification.
3. Không acknowledge trong khoảng test được định nghĩa.
4. Quan sát escalation event và notification đến backup.
5. Xác nhận backup nhận đúng alert ID, context và link.
6. Acknowledge từ backup và kiểm tra state update.
7. Xác nhận escalation dừng hoặc chuyển trạng thái đúng policy.
8. Resolve test alert và kiểm tra không còn notification tiếp diễn ngoài dự kiến.

Không dùng cách bỏ mặc một alert production thật để kiểm tra escalation. Dùng test alert có đánh dấu và người tham gia đã đồng ý.

### 8.3. Test recipient không khả dụng

Kiểm tra khi primary on-call không có lịch, contact point bị lỗi hoặc recipient đã rời team. Hệ thống cần có fallback xác định và alert cho chính lỗi cấu hình này. Không để notification bị bỏ đi chỉ vì lookup recipient trả về rỗng.

## 9. Kiểm tra nội dung notification và link

Notification phải giúp người nhận hiểu điều gì xảy ra mà không cần mở nhiều hệ thống trước.

Kiểm tra:

- Alert name/ID và severity đúng.
- Service, environment, region và operation chính xác.
- Summary mô tả triệu chứng, không suy đoán nguyên nhân chưa xác nhận.
- Observed value, threshold, cửa sổ và thời điểm có đơn vị rõ.
- Dashboard link mở đúng filter/time range.
- Runbook link mở đúng tài liệu và có quyền truy cập.
- Release/config revision hoặc dependency context có mặt khi hữu ích.
- Test marker nổi bật để không nhầm sự cố thật.
- Không có token, secret, user ID hoặc payload nhạy cảm.

Kiểm tra cả notification trên màn hình nhỏ và nội dung bị cắt. Những trường quan trọng như severity, service và test marker nên nằm ở phần đầu.

## 10. Đo thời gian và độ tin cậy giao nhận

Một test có thể thành công nhưng chậm đến mức không đáp ứng yêu cầu vận hành. Vì vậy, lưu timestamp của từng chặng.

| Chặng | Timestamp bắt đầu | Timestamp kết thúc | Metric |
|---|---|---|---|
| Detection | Test condition start | Alert created | Detection latency |
| Routing | Alert created | Receiver selected | Routing latency |
| Provider | Notification queued | Provider accepted | Provider submission latency |
| Delivery | Provider accepted | Delivery receipt/recipient received | Delivery latency |
| Acknowledgement | Recipient received | Ack recorded | Acknowledgement latency |
| Escalation | Ack timeout reached | Backup notified | Escalation latency |

Có thể tổng hợp:

\[
Delivery\ success\ rate=\frac{Successful\ end\text{-}to\text{-}end\ tests}{Total\ valid\ end\text{-}to\text{-}end\ tests}\times100\%
\]

\[
P95\ delivery\ latency=P95(T_{recipient\ received}-T_{alert\ created})
\]

Chỉ tính test hợp lệ theo tiêu chí đã định nghĩa. Test bị hủy có chủ đích, recipient không tham gia hoặc môi trường test không khả dụng cần được phân loại riêng, không âm thầm loại khỏi báo cáo.

### 10.1. Theo dõi độ tin cậy theo kênh

Tách kết quả theo email, chat, push, SMS/voice hoặc incident platform. Một kênh có thể thành công trong khi kênh khác lỗi. Nếu policy yêu cầu ít nhất một kênh khẩn cấp và một kênh dự phòng, cần chứng minh cả hai hoạt động độc lập theo thiết kế.

### 10.2. Không đo bằng timestamp của máy không đồng bộ

Đồng hồ giữa alert manager, provider và thiết bị người nhận có thể lệch. Ưu tiên server-side timestamp có đồng bộ thời gian; nếu cần recipient xác nhận thủ công, ghi cách đo và độ không chắc chắn. Không kết luận vi phạm SLA vài giây nếu clock skew chưa được kiểm tra.

## 11. Kiểm tra các tình huống lỗi của đường truyền

Ngoài happy path, kiểm thử các tình huống lỗi phổ biến:

| Tình huống | Kết quả mong đợi |
|---|---|
| Sai/missing team label | Fallback có owner hoặc lỗi routing được phát hiện; alert không biến mất |
| On-call schedule trống | Escalation/default owner được kích hoạt và có audit |
| Primary không ack | Backup được thông báo đúng timeout |
| Provider timeout/5xx | Retry có giới hạn, có trạng thái pending và fallback nếu được cấu hình |
| Provider rate limit | Backoff, queue và alert delivery backlog được theo dõi |
| Credential hết hạn | Lỗi integration được phát hiện; không log secret |
| Webhook callback trùng | Deduplication tránh incident/ack duplicate |
| Alert bị group | Nội dung group vẫn giữ service, severity và số lượng/nguồn liên quan |
| Alert bị silence/inhibit | Lý do và scope có thể truy vết; alert critical không bị che ngoài policy |
| Resolved trước khi gửi | Không tạo paging không cần thiết; trạng thái được cập nhật đúng |
| Recipient đổi ca | Notification đi đến người đang trực theo semantics đã định nghĩa |
| Notification channel unavailable | Kênh fallback hoặc escalation hoạt động |

Không cần gây lỗi thật trên production để kiểm tra mọi tình huống. Dùng unit/integration test, sandbox provider, fault injection trong môi trường an toàn hoặc tabletop cho nhánh không thể mô phỏng.

## 12. Quan sát chính đường truyền cảnh báo

Alert pipeline cũng là một hệ thống production cần được giám sát. Nếu nó lỗi, tổ chức có thể mất khả năng phát hiện sự cố ở các service khác.

Các metric nên xem xét:

- Alert rule evaluation errors và evaluation delay.
- Số alert firing, pending, resolved và dropped.
- Routing failure hoặc unmatched receiver count.
- Notification queue depth và oldest pending age.
- Provider request success/error/timeout/rate limit.
- Retry count và fallback channel usage.
- Delivery receipt rate nếu có.
- Acknowledgement latency và unacknowledged alert age.
- Escalation success/failure.
- Integration credential expiry và webhook health.

Alert delivery pipeline cần có owner, dashboard và runbook riêng. Cần một cơ chế phát hiện khi notification system không thể tự gửi alert về chính nó; có thể dùng synthetic probe độc lập, health check từ bên ngoài hoặc kiểm tra định kỳ đến một test endpoint/recipient.

### 12.1. Synthetic delivery probe

Một synthetic probe có thể định kỳ tạo alert test, gửi qua route và kiểm tra receipt ở test endpoint hoặc test recipient. Probe phải được phân biệt rõ với incident thật, có giới hạn tần suất, có timeout và không paging toàn bộ on-call ngoài lịch kiểm thử.

Nếu probe thất bại, alert về delivery pipeline cần đi qua một kênh độc lập với chính pipeline đang kiểm tra. Nếu cả hai phụ thuộc cùng một provider, lỗi provider có thể làm mất cả cảnh báo kiểm tra; cần xác định failure domain và fallback.

## 13. Runbook khi alert không đến người nhận

Khi phát hiện notification không đến đúng recipient, điều tra theo từng chặng:

1. Lấy alert ID, fingerprint, test run ID và timestamp.
2. Xác nhận rule đã đánh giá và alert đã chuyển sang firing.
3. Kiểm tra labels, annotations và routing decision.
4. Kiểm tra grouping, deduplication, inhibition và silence.
5. Xác nhận receiver/contact point được chọn.
6. Kiểm tra notification queue, retry và provider response.
7. Kiểm tra credential, webhook endpoint, DNS/TLS và provider quota.
8. Xác nhận on-call schedule và recipient tại thời điểm alert firing.
9. Kiểm tra delivery receipt hoặc hỏi test recipient theo quy trình.
10. Kiểm tra acknowledgement callback và escalation state.
11. Nếu đường truyền chính lỗi, dùng kênh fallback đã được phê duyệt để thông báo incident thật.
12. Ghi lại mắt xích lỗi, phạm vi alert bị ảnh hưởng, mitigation và người chịu trách nhiệm.

### 13.1. Không phụ thuộc vào kênh đang lỗi

Nếu chat provider là kênh duy nhất và nó đang lỗi, không dùng chính chat đó để thông báo lỗi delivery. Runbook cần xác định kênh dự phòng độc lập, ví dụ paging provider, phone tree hoặc quy trình vận hành ngoài băng tần đã được tổ chức phê duyệt.

### 13.2. Bảo toàn bằng chứng

Giữ alert payload đã mask, routing trace, provider request ID, response code, retry history, schedule snapshot và acknowledgement event. Không lưu API token hoặc secret. Dữ liệu cần đủ để phân biệt lỗi rule, route, provider, recipient hay callback.

## 14. Mẫu kế hoạch kiểm thử end-to-end

Một test plan cần có mục tiêu, phạm vi, người tham gia, thời gian, expected result và cách kết thúc.

```yaml
alert_delivery_test:
  test_run_id: "ADT-2026-001"
  purpose: "Verify production alert route reaches the scheduled test on-call recipient"
  environment: "approved-test-scope"
  alert:
    name: AlertDeliveryPathTest
    severity: test
    service: order-api
    team: order-platform
    marker: true
  recipients:
    primary: "[test recipient or approved on-call participant]"
    backup: "[approved backup participant]"
  channels:
    - "[configured primary channel]"
    - "[configured fallback channel]"
  expected:
    route: "order-platform test route"
    delivery_deadline: "[approved duration]"
    acknowledgement_deadline: "[approved duration]"
    escalation_target: "[approved backup target]"
  checks:
    - rule_fires
    - correct_receiver_selected
    - recipient_confirms_receipt
    - dashboard_and_runbook_accessible
    - acknowledgement_recorded
    - escalation_works_when_unacknowledged
    - resolved_state_propagates
  safety:
    coordinated_test_window: true
    stop_if_real_incident_starts: true
    no_sensitive_payload: true
  evidence:
    alert_id: null
    provider_reference: null
    received_at: null
    acknowledged_at: null
    escalation_at: null
    result: NOT_STARTED
```

Các giá trị trong mẫu là placeholder. Không ghi thông tin liên hệ cá nhân hoặc secret vào file test plan; dùng tham chiếu đến lịch trực và hệ thống quản lý quyền.

## 15. Mẫu test report

Sau khi chạy, ghi kết quả theo từng bước:

| Trường | Giá trị cần ghi |
|---|---|
| Test run ID | ID duy nhất |
| Date/time | Timestamp và timezone |
| Scope | Environment, service, route và channel |
| Recipient | Team/schedule reference và người xác nhận theo policy |
| Alert ID | ID/fingerprint thực tế |
| Routing result | Receiver được chọn và rule match |
| Provider result | Attempt, response và delivery reference đã mask |
| Received time | Thời điểm recipient xác nhận |
| Ack result | Actor, channel và timestamp |
| Escalation result | Recipient tiếp theo và timestamp hoặc N/A theo test case |
| Resolution | Alert/incident test đã resolved và cleanup hoàn tất |
| Outcome | PASS/FAIL/PARTIAL và lý do |
| Action items | Owner, deadline và liên kết ticket |

Không đánh dấu PASS chỉ vì notification provider trả HTTP 200. Nếu mục tiêu là kiểm tra recipient thực tế, phải có receipt hoặc xác nhận người nhận. Nếu không thể xác nhận một chặng, ghi `PARTIAL` và nêu rõ giới hạn.

## 16. Ví dụ diễn tập cho alert Critical

Giả sử dịch vụ order có alert Critical khi tỷ lệ giao dịch sai được xác nhận. Tổ chức muốn kiểm tra primary on-call, backup và incident commander path.

1. Điều phối viên đặt test window và xác nhận primary/backup tham gia.
2. Tạo alert test có `test_run_id`, route qua cùng policy Critical nhưng đến test recipient đã thỏa thuận.
3. Xác nhận rule firing và routing decision.
4. Primary xác nhận notification trên thiết bị thực tế và acknowledge.
5. Kiểm tra incident tool ghi actor, alert ID và timestamp.
6. Resolve alert test và xác nhận không còn escalation pending.
7. Chạy test thứ hai với primary không ack trong khoảng thời gian diễn tập.
8. Xác nhận backup nhận alert và acknowledge.
9. Nếu policy yêu cầu, kiểm tra escalation tiếp theo tới incident commander bằng test recipient.
10. Kết thúc test, xác nhận tất cả alert test đã resolved, không còn silence/override tạm thời và lịch trực trở lại trạng thái ban đầu.

Trong diễn tập này, test recipient được chọn để kiểm tra đường truyền thực tế mà không đánh thức người không tham gia. Nếu cần xác nhận lịch production đang hoạt động, có thể thực hiện với người đang trực sau khi họ đã được thông báo và đồng ý theo quy trình.

## 17. Quản lý thay đổi và kiểm thử lại

Đường truyền cảnh báo thay đổi khi team ownership, lịch trực, provider, token, routing label hoặc notification channel thay đổi. Cần kiểm thử lại khi:

- Thêm service hoặc alert severity mới.
- Đổi team owner hoặc escalation policy.
- Thay đổi on-call schedule integration.
- Rotate API token, webhook secret hoặc OAuth credential.
- Đổi contact point, provider hoặc notification channel.
- Thay đổi grouping, inhibition, silence hoặc default route.
- Chuyển alert manager/incident management platform.
- Thay đổi cách acknowledgement hoặc resolve đồng bộ.

Với thay đổi nhỏ, unit/routing test có thể đủ cho phần logic. Với thay đổi provider, recipient hoặc escalation, cần integration hoặc end-to-end test tương ứng. Không cần chạy toàn bộ on-call drill sau mỗi thay đổi nội dung không ảnh hưởng routing, nhưng phải có quy tắc xác định phạm vi retest.

## 18. Checklist ORR

Reviewer cần xác nhận:

1. Alert rule và routing policy có thể tạo alert test với labels đúng.
2. Alert được route đến đúng team/contact point theo service và severity.
3. On-call schedule, primary, backup và escalation target có hiệu lực.
4. Notification provider credential, permission, quota và endpoint được kiểm tra.
5. Người nhận thực tế xác nhận nhận được notification trong mục tiêu thời gian.
6. Nội dung có alert ID, severity, service, scope, dashboard và runbook link chính xác.
7. Người nhận có thể acknowledge và acknowledgement được ghi nhận đúng actor.
8. Test không acknowledgement chứng minh escalation đến recipient kế tiếp.
9. Grouping, deduplication, inhibition và silence không làm mất alert quan trọng ngoài policy.
10. Provider failure, recipient unavailable và fallback đã được kiểm tra hoặc diễn tập.
11. Alert delivery pipeline có metric, dashboard, owner và runbook riêng.
12. Test alert được đánh dấu, không chứa dữ liệu nhạy cảm và được cleanup sau test.
13. Có test report với timestamp, routing result, receipt, ack, escalation và action item.
14. Có trigger kiểm thử lại khi thay đổi owner, schedule, credential, provider hoặc routing.

Các thiếu sót có thể chặn phát hành gồm: alert Critical/High không có recipient thực tế; lịch trực hoặc escalation chưa được xác minh; provider integration không có fallback phù hợp; acknowledgement không được ghi nhận; hoặc không có bằng chứng end-to-end. Ngoại lệ cần người chấp nhận rủi ro đúng thẩm quyền, biện pháp giảm thiểu và thời hạn.

## 19. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ test rule firing | Không phát hiện lỗi routing/provider/recipient | Test toàn bộ đường truyền đến người nhận |
| Gửi email trực tiếp để thay thế end-to-end test | Bỏ qua routing và lịch trực | Tạo alert qua pipeline thực tế với test recipient |
| Chỉ tin provider HTTP 200 | Không biết thiết bị/người nhận có nhận không | Kiểm tra receipt hoặc xác nhận thực tế |
| Không kiểm tra on-call schedule | Alert đến người cũ hoặc ca trống | Xác minh primary/backup tại thời điểm test |
| Không test acknowledgement | Alert đến nhưng không ai nhận trách nhiệm | Kiểm tra ack event và actor |
| Không test no-ack escalation | Incident có thể bị bỏ quên | Diễn tập không ack với recipient đã thỏa thuận |
| Test alert bị silence | Kết quả giả rằng delivery hoạt động | Kiểm tra silence/inhibition và routing trace |
| Test bất ngờ đánh thức cả đội | Gây gián đoạn và giảm niềm tin | Test window, marker và recipient giới hạn |
| Không có fallback độc lập | Provider lỗi làm mất mọi notification | Xác định kênh ngoài failure domain chính |
| Không resolve/cleanup test | Alert giả tiếp tục tồn tại hoặc escalate | Có bước cleanup và kiểm tra trạng thái cuối |
| Không lưu timestamp từng chặng | Không đo được delivery latency | Lưu event time, provider reference và ack time |

## 20. Tiêu chí hoàn thành

Đường truyền cảnh báo sẵn sàng cho ORR khi:

1. Phạm vi test bao phủ rule, routing, provider, recipient, acknowledgement và escalation theo severity.
2. Test alert có marker/ID riêng, được tạo trong scope an toàn và không mang dữ liệu nhạy cảm.
3. Routing matrix bao gồm trường hợp đúng, thiếu label, unknown team và non-production.
4. On-call schedule và recipient thực tế được xác minh tại thời điểm test.
5. Provider delivery có bằng chứng phù hợp; giới hạn của delivery receipt được ghi rõ.
6. Người nhận thực tế acknowledge và state được đồng bộ.
7. No-ack test chứng minh escalation/fallback hoạt động.
8. Notification có nội dung và link dashboard/runbook đúng.
9. Có quan sát cho chính alert delivery pipeline và cách báo lỗi qua failure domain độc lập.
10. Test report ghi timestamp, routing decision, provider result, recipient receipt, ack, escalation và action item.
11. Alert test được resolve/cleanup và không để lại override hoặc silence ngoài dự kiến.
12. Có lịch kiểm thử lại sau các thay đổi ảnh hưởng đường truyền.

Khi kiểm thử đến người nhận thực tế, nhóm chứng minh được cảnh báo có thể vượt qua toàn bộ chuỗi kỹ thuật và quy trình để đến đúng người chịu trách nhiệm. Bằng chứng về delivery, acknowledgement và escalation giúp ORR đánh giá khả năng phát hiện và ứng phó sự cố trong production, thay vì chỉ dựa vào cấu hình alert đã được lưu.
