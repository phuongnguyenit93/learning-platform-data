# Chọn kênh gọi điện, ứng dụng trực, trò chuyện hoặc thư điện tử

Một cảnh báo chỉ có ích khi đến được người có trách nhiệm vào thời điểm họ cần hành động. Cùng một nội dung có thể được gửi qua cuộc gọi điện thoại, thông báo đẩy của ứng dụng trực, kênh trò chuyện hoặc thư điện tử, nhưng mỗi kênh có mức độ khẩn cấp, độ tin cậy và khả năng xác nhận khác nhau. Chọn sai kênh có thể khiến một sự cố nghiêm trọng bị bỏ lỡ trong hộp thư, hoặc khiến đội trực bị đánh thức liên tục bởi những việc chỉ cần xem trong giờ làm việc.

Trong `DEVOPS_ALERTING_STRATEGY`, lựa chọn kênh phải bắt đầu từ mức độ ảnh hưởng tới người dùng, thời gian cần phản hồi và hành động mong đợi. Bài học này so sánh bốn kênh phổ biến — gọi điện, ứng dụng trực, trò chuyện và thư điện tử — rồi kết hợp chúng thành một chính sách định tuyến và chuyển cấp có thể kiểm thử. Mục tiêu là đưa thông báo tới đúng người, xác nhận được người nhận đã tiếp nhận và có phương án dự phòng khi kênh chính thất bại.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Chọn kênh thông báo dựa trên mức độ khẩn cấp, thời gian phản hồi và khả năng xác nhận.
- Phân biệt việc gửi thành công, thiết bị nhận được, người trực nhìn thấy và người trực xác nhận xử lý.
- Dùng gọi điện, ứng dụng trực, chat và email đúng mục đích.
- Thiết kế chuỗi escalation có thời hạn, người nhận dự phòng và điều kiện dừng.
- Kết hợp nhiều kênh mà không tạo notification trùng hoặc gây alert fatigue.
- Xử lý tình huống không có người acknowledge, lịch trực sai, thiết bị offline hoặc nhà cung cấp kênh gián đoạn.
- Kiểm thử toàn bộ đường truyền từ alert rule đến người trực và xác minh việc chuyển cấp.

## 1. Bắt đầu từ yêu cầu phản ứng

### Kênh là một phần của chính sách phản ứng

Trước khi chọn công cụ, hãy xác định alert yêu cầu người nhận làm gì và trong bao lâu. Một cảnh báo SLO fast burn có thể cần người trực xác nhận ngay; một cảnh báo dung lượng có xu hướng tăng trong vài ngày có thể chỉ cần ticket; một bản tổng kết chất lượng dịch vụ có thể gửi email theo lịch.

Với mỗi loại cảnh báo, xác định:

- **Mức độ ảnh hưởng:** hành trình nào bị suy giảm, bao nhiêu người dùng hoặc giao dịch bị tác động?
- **Độ khẩn cấp:** nếu không ai hành động trong 5, 15 hay 60 phút thì hậu quả sẽ thay đổi thế nào?
- **Hành động cần làm:** điều tra, giảm thiểu, phê duyệt, theo dõi hay chỉ đọc thông tin?
- **Người chịu trách nhiệm:** đội trực chính, đội phụ thuộc, incident commander hay chủ sở hữu dịch vụ?
- **Bằng chứng tiếp nhận:** cần biết notification đã được gửi, đã được nhìn thấy hay đã được acknowledge?
- **Dự phòng:** nếu kênh chính không hoạt động hoặc không có người phản hồi thì chuyển tới ai và qua kênh nào?

Kênh thông báo không tự xác định severity của sự cố. Một alert `page` thường yêu cầu phản ứng đồng bộ và xác nhận; một alert `ticket` có thể đi qua hệ thống quản lý công việc; một thông báo `info` có thể được tổng hợp trong chat hoặc email. Quy ước cụ thể cần nhất quán với chính sách incident của tổ chức.

### Phân biệt bốn mốc trong quá trình giao thông báo

1. **Sent:** hệ thống gửi yêu cầu tới nhà cung cấp hoặc integration.
2. **Delivered:** nhà cung cấp xác nhận đã chuyển tới thiết bị hoặc đích nhận theo khả năng của họ.
3. **Seen:** người nhận thực sự nhìn thấy nội dung.
4. **Acknowledged:** người trực xác nhận chịu trách nhiệm hoặc bắt đầu xử lý theo quy trình.

Các mốc này không tương đương. Email server nhận thư không có nghĩa người trực đã đọc; push được gửi tới điện thoại không chứng minh người trực đã nhìn thấy; chat bot đăng tin thành công không có nghĩa có người nhận việc. Với cảnh báo cần phản ứng ngay, chính sách phải có acknowledgement rõ ràng và escalation nếu không có phản hồi.

## 2. So sánh bốn kênh

| Kênh | Điểm mạnh | Giới hạn thường gặp | Phù hợp nhất với |
|---|---|---|---|
| Gọi điện thoại | Có tính ngắt quãng cao, thu hút chú ý; có thể dùng giọng nói và yêu cầu xác nhận | Có thể không kết nối, người nhận không nghe máy, số điện thoại sai, cuộc gọi bị chặn hoặc làm gián đoạn ngoài giờ | Page nghiêm trọng, không có acknowledgement qua kênh trước, escalation tới người trực dự phòng |
| Ứng dụng trực / push | Có lịch trực, phân công, acknowledge, escalation và trạng thái on-call trong cùng hệ thống | Phụ thuộc thiết bị, quyền notification, mạng, pin, tài khoản và dịch vụ push | Page cho đội trực, xác nhận tiếp nhận, chuyển cấp theo lịch và theo dõi incident |
| Trò chuyện (chat) | Dễ chia sẻ ngữ cảnh, phối hợp nhiều đội, trao đổi và cập nhật tiến độ | Tin nhắn dễ trôi, kênh có thể quá nhiều, mention không bảo đảm người nhận hành động, DND và membership thay đổi | Cảnh báo warning, phối hợp incident, cập nhật trạng thái và thông báo nhóm |
| Thư điện tử (email) | Phù hợp nội dung dài, báo cáo, ticket summary và lưu trữ; dễ gửi cho danh sách liên quan | Độ trễ đọc không xác định, inbox có thể quá tải, bộ lọc spam hoặc quy tắc hộp thư | Ticket, báo cáo, tổng kết, thông báo không cần phản hồi tức thời |

Không có kênh nào đáng tin cậy tuyệt đối. Với cảnh báo quan trọng, hãy thiết kế nhiều lớp: kênh chính để thu hút chú ý, cơ chế acknowledgement để xác nhận và kênh dự phòng để chuyển cấp khi không có phản hồi.

## 3. Khi nào nên gọi điện thoại?

### Dùng cuộc gọi cho tình huống cần chú ý ngay

Cuộc gọi phù hợp khi thời gian chờ có thể làm hậu quả tăng nhanh, ví dụ:

- Hành trình thanh toán hoặc đăng nhập ngừng hoạt động trên diện rộng.
- SLO burn rate rất cao và sự cố vẫn đang tiếp diễn.
- Có nguy cơ mất dữ liệu, ghi sai dữ liệu hoặc ảnh hưởng bảo mật cần phản ứng khẩn cấp.
- Alert đã được gửi qua ứng dụng trực nhưng không được acknowledge trong thời hạn.
- Người trực chính không phản hồi và chính sách yêu cầu gọi người dự phòng.

Cuộc gọi nên chứa thông tin ngắn: tên incident hoặc alert, dịch vụ, triệu chứng, mức độ, thời điểm, và cách xác nhận. Không đọc một đoạn log dài qua điện thoại. Người nhận cần có đường dẫn hoặc mã incident để mở chi tiết.

### Xác nhận qua cuộc gọi

Nếu hệ thống hỗ trợ IVR hoặc phím xác nhận, hãy phân biệt “đã nghe” với “nhận xử lý”. Một lựa chọn như “press 1 to acknowledge” chỉ nên được coi là acknowledgement nếu quy trình và người nhận hiểu rõ trách nhiệm đi kèm. Nếu người nhận không thể xử lý, cần có lựa chọn chuyển cho người khác hoặc báo không khả dụng.

Không coi voicemail hoặc trạng thái cuộc gọi đã kết nối là acknowledgement. Nếu không có xác nhận, tiếp tục escalation theo lịch đã định.

### Tránh lạm dụng cuộc gọi

Gọi điện có chi phí gián đoạn cao. Nếu mọi warning đều gọi điện, người trực sẽ khó phân biệt sự cố khẩn cấp và có thể mất niềm tin vào hệ thống. Chỉ dùng cho mức phản ứng đã định nghĩa rõ, có ngưỡng và điều kiện dừng. Gộp các alert cùng một incident thành một cuộc gọi hoặc một page khi có thể.

## 4. Khi nào nên dùng ứng dụng trực và push notification?

### Dùng ứng dụng trực làm điểm vào cho page

Ứng dụng on-call thường tích hợp lịch trực, team routing, acknowledgement, escalation policy và lịch sử sự cố. Nó phù hợp làm kênh chính cho page nếu tổ chức đã cấu hình lịch trực và xác minh độ tin cậy của ứng dụng.

Một page tốt cần:

- Gắn với lịch trực hiện tại và đội sở hữu đúng.
- Hiển thị severity, dịch vụ, triệu chứng và mức ảnh hưởng.
- Có liên kết tới dashboard, runbook và incident channel.
- Cho phép acknowledge, reassign hoặc escalate theo chính sách.
- Ghi lại thời điểm gửi, nhận, acknowledge và các lần chuyển cấp.

### Push notification không bảo đảm người trực đã nhận

Push phụ thuộc vào điện thoại hoặc thiết bị, quyền thông báo, chế độ tiết kiệm pin, kết nối mạng, trạng thái ứng dụng và dịch vụ push của nền tảng. Người trực có thể tắt thông báo, đổi thiết bị hoặc đăng xuất. Vì vậy, cần kiểm tra thiết bị và kênh dự phòng trong onboarding và định kỳ.

Đừng coi một HTTP success từ API gửi push là bằng chứng người trực đã nhìn thấy cảnh báo. Dùng acknowledgement trong ứng dụng hoặc một tín hiệu xác nhận tương đương để quyết định có cần escalation.

### Quản lý lịch trực và bàn giao

Ứng dụng trực chỉ định tuyến chính xác nếu lịch trực đúng. Cần:

- Xác định primary, secondary và escalation contact.
- Cấu hình múi giờ, ngày nghỉ, lịch luân phiên và thời gian bàn giao.
- Có người thay thế khi primary nghỉ hoặc không khả dụng.
- Kiểm tra người trực mới đã cài ứng dụng, đăng nhập và bật quyền cần thiết.
- Thử page có kiểm soát khi bắt đầu ca hoặc theo lịch kiểm tra.
- Cập nhật lịch ngay khi thay đổi nhân sự hoặc lịch nghỉ.

Một lịch trực cũ có thể khiến page gửi tới người không còn chịu trách nhiệm. Hãy giám sát tuổi dữ liệu lịch trực hoặc yêu cầu owner xác nhận lịch trước mỗi kỳ trực.

## 5. Khi nào nên dùng chat?

### Chat hỗ trợ phối hợp và chia sẻ ngữ cảnh

Kênh chat hữu ích khi nhiều người cần cùng xem một sự cố. Nó có thể chứa:

- Alert summary và mức độ.
- Link dashboard, trace, runbook và incident record.
- Người đang điều phối và đội tham gia.
- Cập nhật tác động, giả thuyết, hành động giảm thiểu và kết quả.
- Thông báo khi severity hoặc trạng thái incident thay đổi.

Chat đặc biệt phù hợp cho warning cần theo dõi trong giờ làm việc, hoặc làm kênh phối hợp song song với page. Khi page được gửi, hệ thống có thể tự tạo incident channel hoặc đăng thông tin vào kênh có sẵn.

### Chat không phải cơ chế acknowledgement mặc định

Mention `@team` hoặc đăng vào channel không bảo đảm một người cụ thể chịu trách nhiệm. Tin nhắn có thể bị trôi giữa các trao đổi khác, người dùng có thể tắt thông báo hoặc không tham gia channel. Nếu alert yêu cầu phản ứng trong một thời hạn, hãy dùng on-call application hoặc cơ chế acknowledgement rõ ràng; chat đóng vai trò cung cấp ngữ cảnh và phối hợp.

Nếu dùng chat làm kênh chính cho một loại cảnh báo, phải có cách đo acknowledgement, người nhận được chỉ định, thời gian phản hồi và fallback khi channel hoặc bot không hoạt động.

### Giữ nội dung chat có cấu trúc

Một message cảnh báo trong chat nên đặt thông tin quan trọng ở đầu:

```text
[PAGE] Checkout availability SLO fast burn
Impact: valid checkout transactions are failing in production
Current: 14.4x burn rate (1h and 5m windows)
Owner: Commerce On-call
Action: acknowledge in on-call app, then inspect the SLO dashboard
Runbook: <runbook-link>
Incident: <incident-link>
```

Không gửi token, thông tin xác thực, dữ liệu cá nhân hoặc nội dung nhạy cảm vào channel rộng. Nếu cần chi tiết, liên kết tới hệ thống có kiểm soát truy cập.

## 6. Khi nào nên dùng email?

### Email cho nội dung không cần phản hồi tức thời

Email phù hợp với:

- Báo cáo hằng ngày hoặc hằng tuần về SLO và error budget.
- Ticket hoặc yêu cầu điều tra có thời hạn rõ nhưng không cần page.
- Tóm tắt sự cố sau khi đã giảm thiểu.
- Thông báo thay đổi lịch trực, bảo trì hoặc chính sách.
- Danh sách cảnh báo warning được tổng hợp cho owner.

Email cho phép nội dung dài hơn chat và dễ lưu trữ, nhưng thời gian người nhận đọc không thể dự đoán. Không dùng email làm kênh duy nhất cho sự cố nghiêm trọng cần hành động trong vài phút.

### Làm email dễ xử lý

Subject nên có severity, service và triệu chứng, ví dụ:

```text
[ACTION REQUIRED][P2] catalog — p95 latency above 800 ms
```

Phần đầu email cần ghi rõ lý do gửi, người sở hữu, deadline, link ticket và hành động cần làm. Nếu chỉ là báo cáo, ghi rõ “for information” để người nhận không nhầm với page.

Danh sách người nhận phải được quản lý theo vai trò hoặc nhóm hiện hành. Tránh gửi tới alias cũ hoặc danh sách rộng không còn owner. Cần có cơ chế xử lý bounce, mailbox quota, spam filtering và thay đổi địa chỉ.

## 7. Ma trận chọn kênh theo mức độ phản ứng

Bảng sau là gợi ý thiết kế; hãy hiệu chỉnh theo chính sách severity, lịch trực và khả năng của công cụ đang dùng.

| Loại thông báo | Kênh chính | Kênh bổ sung | Acknowledgement | Phản ứng mong đợi |
|---|---|---|---|---|
| Critical / SEV1 page | On-call app push, sau đó gọi điện nếu không xác nhận | Incident chat để phối hợp | Bắt buộc, thời hạn ngắn | Người trực xác nhận ngay và kích hoạt incident response |
| High / SEV2 page | On-call app push | Gọi điện khi quá hạn; chat cập nhật | Bắt buộc theo response target | Đội sở hữu bắt đầu điều tra khẩn |
| Warning / SEV3 | Chat hoặc ticket | Email digest | Theo dõi ticket hoặc xác nhận theo giờ làm việc | Owner xử lý theo thời hạn đã giao |
| Informational / SEV4 | Email hoặc chat digest | Dashboard | Không cần acknowledgement tức thời | Đọc trong kỳ rà soát |
| SLO burn chậm | Ticket ưu tiên hoặc chat có owner | Email summary | Xác nhận ticket theo SLA nội bộ | Điều tra trước khi ngân sách bị tiêu thụ quá mức |
| Thay đổi incident | Incident chat / on-call app | Email cho stakeholder phù hợp | Người điều phối xác nhận cập nhật | Cập nhật kế hoạch và phối hợp |

Severity không nên là tiêu chí duy nhất. Hãy xét thời gian còn lại trước khi hậu quả tăng, khả năng workaround và loại hành động cần thiết. Một cảnh báo dữ liệu có nguy cơ mất không thể phục hồi có thể cần page ngay dù số request lỗi thấp.

## 8. Thiết kế chuỗi escalation

### Escalation cần có thời hạn và điều kiện dừng

Một escalation policy xác định ai nhận cảnh báo đầu tiên, chờ bao lâu, rồi chuyển cho ai nếu không có acknowledgement. Ví dụ minh họa:

1. Gửi page tới primary on-call qua ứng dụng trực.
2. Nếu chưa acknowledge sau 5 phút, gửi lại và gọi điện cho primary.
3. Nếu vẫn chưa có acknowledgement sau 5 phút tiếp theo, page secondary on-call và gửi chat tới đội sở hữu.
4. Nếu quá thời hạn tiếp theo hoặc sự cố đạt tiêu chí nghiêm trọng, gọi engineering manager hoặc incident commander theo chính sách.
5. Khi một người có trách nhiệm acknowledge, dừng escalation tự động theo cấu hình; các cập nhật sự cố tiếp tục đi tới người tham gia.

Thời gian trong ví dụ cần được điều chỉnh theo response target. Sự cố SEV1 có thể cần escalation nhanh hơn; warning có thể không cần escalation ngoài giờ.

### Phân biệt acknowledgement với resolution

Acknowledgement chỉ xác nhận có người nhận trách nhiệm. Nó không chứng minh dịch vụ đã phục hồi. Khi một người acknowledge, hệ thống có thể dừng việc gọi người dự phòng, nhưng alert vẫn phải tiếp tục được theo dõi cho đến khi resolved hoặc incident được đóng theo quy trình.

Nếu người nhận acknowledge nhưng không cập nhật hoặc không hành động, quy trình có thể cần escalation tiếp theo tới incident commander hoặc người quản lý. Không nên để một lần nhấn nút acknowledge làm mất tín hiệu về sự cố đang kéo dài.

### Xử lý khi người trực không khả dụng

Chính sách cần xác định:

- Không có primary được lập lịch thì gửi tới ai?
- Primary đã nghỉ hoặc không có thiết bị hoạt động thì sao?
- Người nhận báo “không thể xử lý” thì chuyển tới ai?
- Kênh app hoặc voice provider gặp sự cố thì dùng fallback nào?
- Hai người cùng acknowledge thì ai là incident lead?
- Người trực đổi ca khi incident vẫn đang mở thì trách nhiệm được bàn giao ra sao?

Đừng chỉ định tuyến tới một cá nhân duy nhất mà không có secondary hoặc nhóm dự phòng. Đối với hệ thống quan trọng, hãy có fallback receiver độc lập với nhà cung cấp kênh chính.

## 9. Luồng định tuyến và chuyển cấp tham khảo

```mermaid
flowchart TD
    A[Alert firing] --> B{Severity / response target?}
    B -->|Critical or High| C[On-call app push]
    C --> D{Acknowledged in time?}
    D -->|Yes| E[Stop auto-escalation; continue incident updates]
    D -->|No| F[Voice call to primary]
    F --> G{Acknowledged?}
    G -->|Yes| E
    G -->|No| H[Page secondary / escalation contact]
    H --> I[Notify incident chat]
    B -->|Warning| J[Team chat or ticket]
    B -->|Informational| K[Email or digest]
    E --> L[Track mitigation and resolution]
    I --> L
    J --> M[Owner handles within agreed window]
    K --> N[Review in scheduled cycle]
```

Sơ đồ chỉ thể hiện logic tổng quát. Cấu hình thực tế cần định nghĩa response target, fallback khi provider lỗi, và điều kiện dừng escalation theo từng severity.

## 10. Tránh gửi trùng và gây alert fatigue

### Grouping trước khi phát nhiều thông báo

Một incident có thể tạo hàng chục alert instance từ cùng dịch vụ. Grouping theo `service`, `alertname`, `environment` hoặc `incident_id` có thể giảm số notification. Hãy chọn group key sao cho những alert trong cùng nhóm có chung đội sở hữu và hành động. Nếu group quá rộng, một page quan trọng có thể bị chìm giữa nhiều alert không liên quan.

### Deduplication và nhắc lại

Deduplication giúp tránh gửi cùng một notification nhiều lần khi trạng thái không thay đổi. Repeat notification cần có chu kỳ hợp lý và có thể bổ sung tiến độ hoặc nhắc owner chưa acknowledge. Không gửi lại mọi vài chục giây chỉ vì chưa có phản hồi; điều đó tạo nhiễu mà không đảm bảo người nhận sẽ xử lý nhanh hơn.

### Inhibition và silence

Inhibition có thể chặn thông báo thứ cấp khi alert gốc đang firing, còn silence chặn notification theo matcher và thời gian. Cả hai cần được thiết kế để không che cảnh báo độc lập quan trọng. Nếu page của service unavailable đang hoạt động, có thể inhibition một số latency warning cùng service; không nên chặn cảnh báo mất dữ liệu hoặc bảo mật nếu chúng cần phản ứng riêng.

### Chỉ page khi cần người hành động ngay

Trước khi chọn voice hoặc push, hãy hỏi: nếu không ai làm gì trong 15 phút, tác động có tăng đáng kể không? Nếu câu trả lời là không, có thể dùng ticket, chat hoặc email. Nếu câu trả lời là có, page và acknowledgement có thể phù hợp.

## 11. Khả năng phục hồi của notification pipeline

### Theo dõi từng chặng

Đường truyền có thể gồm alert rule, Alertmanager, integration, provider, thiết bị và người nhận. Cần có khả năng quan sát cho từng chặng:

- Rule có firing đúng không?
- Alertmanager có nhận và route alert không?
- Notification integration có gửi thành công không?
- Provider có xác nhận delivery hay báo lỗi không?
- Ứng dụng trực có ghi nhận acknowledgement không?
- Nếu không có acknowledgement, escalation có chạy không?

Nếu chỉ theo dõi “HTTP 200” từ webhook, bạn mới xác nhận được một bước trong pipeline. Hãy kiểm tra kết quả ở phía receiver và trạng thái acknowledgement.

### Fallback khi kênh chính gặp lỗi

Ví dụ, nếu on-call app không phản hồi do provider hoặc mạng gặp sự cố, có thể chuyển sang gọi điện thoại. Nếu voice provider cũng lỗi, fallback có thể là một provider độc lập hoặc quy trình khẩn cấp được xác định trước. Không nên dùng cùng một phụ thuộc hạ tầng cho cả kênh chính và dự phòng nếu một sự cố ở phụ thuộc đó có thể làm cả hai cùng hỏng.

Với chat và email, cần theo dõi webhook failure, rate limit, authentication expiry, bounce và queue backlog. Một kênh phụ không cần page có thể được retry hoặc ghi ticket, nhưng không nên âm thầm bỏ thông báo.

### Chống vòng lặp escalation

Khi gửi page qua nhiều kênh, cần một trạng thái acknowledgement dùng chung. Nếu người trực acknowledge trên ứng dụng, hệ thống không nên tiếp tục gọi điện theo một nhánh độc lập chưa được đồng bộ. Tương tự, nếu một incident được đóng, notification repeat và escalation phải dừng theo đúng trạng thái.

Hãy kiểm tra idempotency, correlation ID và trạng thái incident giữa các integration. Nếu không, một alert có thể tạo nhiều incident hoặc nhiều chuỗi gọi song song.

## 12. Nội dung thông báo theo kênh

Không nên gửi nguyên một payload dài qua mọi kênh. Hãy giữ cùng một định danh và thông tin cốt lõi, sau đó điều chỉnh độ dài.

| Thành phần | Voice call | Push / on-call app | Chat | Email |
|---|---|---|---|---|
| Alert / incident ID | Đọc ngắn, dễ nhận diện | Hiển thị nổi bật | Có link | Có subject và link |
| Severity | Đọc rõ mức | Badge hoặc trường rõ | Đặt đầu message | Đặt trong subject |
| Service / symptom | Một câu ngắn | Summary | Summary và chi tiết | Tóm tắt và bối cảnh |
| Current value / threshold | Chỉ số quan trọng nhất | Giá trị và ngưỡng | Có thể có bảng | Có thể có bảng/biểu đồ |
| Acknowledge action | Phím hoặc xác nhận theo quy trình | Nút acknowledge | Link tới incident/on-call app | Link ticket nếu cần |
| Runbook | Không đọc URL dài | Deep link | Link | Link và hướng dẫn |
| Logs / traces | Không | Link có kiểm soát | Link | Link |

Voice message nên ngắn và lặp lại alert ID nếu cần. Push cần summary dễ đọc trên màn hình khóa nhưng không chứa bí mật. Chat và email có thể chứa nhiều ngữ cảnh hơn, nhưng vẫn nên đặt hành động đầu tiên ở phần trên.

## 13. Ví dụ cấu hình routing và escalation

Ví dụ YAML dưới đây mô tả chính sách logic, không phải schema chung của mọi sản phẩm on-call. Cần chuyển đổi theo công cụ đang triển khai.

```yaml
notification_policy:
  service: checkout
  owner_team: commerce

  channels:
    critical:
      primary: on_call_app
      fallback: voice_call
      collaboration: incident_chat
      acknowledgement_required: true
    high:
      primary: on_call_app
      fallback: voice_call
      collaboration: team_chat
      acknowledgement_required: true
    warning:
      primary: team_chat
      secondary: ticket
      acknowledgement_required: ticket_owner
    informational:
      primary: email_digest
      acknowledgement_required: false

  escalation:
    critical:
      - after: 0m
        target: primary_oncall
        channel: on_call_app
      - after: 3m
        target: primary_oncall
        channel: voice_call
      - after: 6m
        target: secondary_oncall
        channel: on_call_app_and_voice
      - after: 10m
        target: incident_commander
        channel: voice_call
    high:
      - after: 0m
        target: primary_oncall
        channel: on_call_app
      - after: 5m
        target: secondary_oncall
        channel: on_call_app

  stop_escalation_when:
    - acknowledged_by_responsible_responder
    - incident_cancelled_or_resolved

  fallback_on_provider_failure:
    on_call_app: voice_provider
    voice_provider: independent_emergency_contact
```

Trong ví dụ, `after` là thời gian tính từ lúc gửi bước trước hoặc từ lúc alert bắt đầu tùy semantics của nền tảng; phải xác minh trước khi triển khai. Hãy định nghĩa rõ thời điểm bắt đầu đếm, cách xử lý retry và điều kiện dừng. Fallback voice cần độc lập đủ mức để không cùng thất bại với kênh chính.

## 14. Kiểm thử kênh và escalation

Kiểm thử không chỉ dừng ở việc notification xuất hiện trong chat. Hãy kiểm tra toàn bộ đường truyền và phản ứng của người nhận.

| Kịch bản | Cách kiểm thử | Kết quả mong đợi |
|---|---|---|
| Push bình thường | Tạo test page tới primary | Thiết bị nhận và người trực acknowledge được |
| Không acknowledge | Để page quá response target | Hệ thống chuyển sang voice hoặc secondary đúng lịch |
| Primary không khả dụng | Đánh dấu unavailable theo test mode | Secondary nhận page; không mất alert |
| Voice không kết nối | Dùng số kiểm thử không trả lời | Escalation tiếp tục tới người dự phòng |
| Chat webhook lỗi | Làm integration test thất bại có kiểm soát | Có log/retry và fallback phù hợp; page chính không phụ thuộc chat |
| Email bounce | Dùng mailbox kiểm thử không nhận | Bounce được ghi nhận; ticket/report không bị coi là đã đọc |
| Lịch trực sai | Kiểm tra ngày đổi ca và múi giờ | Alert tới đúng primary/secondary tại thời điểm đó |
| Acknowledge trên một kênh | Acknowledge trong ứng dụng sau khi voice đã được lên lịch | Các bước escalation còn lại dừng theo chính sách |
| Alert được resolve | Resolve alert trong khi đang escalation | Repeat và escalation dừng; trạng thái kết thúc được ghi nhận |
| Provider gián đoạn | Mô phỏng lỗi provider hoặc endpoint | Kênh dự phòng độc lập được kích hoạt |
| Nhiều alert cùng incident | Tạo nhiều alert instance liên quan | Grouping/dedup tạo thông báo dễ hiểu, không tạo nhiều incident trùng |

Thử nghiệm cần dùng test receiver, số điện thoại và channel được phê duyệt. Không tạo page thử vào lịch trực production ngoài cửa sổ diễn tập đã thống nhất.

## 15. Chỉ số đánh giá chất lượng kênh

Để biết chính sách có hoạt động, hãy theo dõi:

- Tỷ lệ notification gửi thành công theo từng kênh.
- Thời gian từ alert firing đến delivery.
- Thời gian từ delivery đến acknowledgement.
- Tỷ lệ page không được acknowledge trong response target.
- Số lần escalation tới secondary hoặc incident commander.
- Tỷ lệ false page và số notification trên mỗi incident.
- Tỷ lệ lỗi provider, webhook, push, voice và email bounce.
- Tỷ lệ incident có owner đúng và lịch trực hợp lệ.
- Số alert bị gửi tới người đã rời lịch trực hoặc sai nhóm.

Phân tích theo severity và service. Một kênh có delivery rate cao nhưng acknowledgement thấp có thể gửi được nhưng nội dung, lịch trực hoặc thiết bị chưa phù hợp. Một kênh chat có nhiều reaction không nhất thiết chứng minh có người nhận trách nhiệm.

## 16. Bài tập thực hành

Chọn ba loại alert trong một dịch vụ: một page nghiêm trọng, một warning cần xử lý trong ngày và một thông báo thông tin.

1. Xác định mức ảnh hưởng, thời gian phản hồi và hành động mong đợi cho từng alert.
2. Chọn kênh chính và kênh dự phòng; giải thích vì sao kênh đó phù hợp.
3. Xác định bằng chứng cần có để coi notification đã được tiếp nhận.
4. Thiết kế escalation nếu primary không acknowledge; ghi rõ thời gian, người nhận và điều kiện dừng.
5. Viết nội dung ngắn cho voice/push và nội dung đầy đủ cho chat/email.
6. Mô phỏng provider chính lỗi, lịch trực sai và người nhận không phản hồi.
7. Đo delivery time, acknowledgement time và số lần chuyển cấp; điều chỉnh chính sách nếu kết quả không đạt mục tiêu.

Nhờ một người khác đóng vai người trực nhận page. Họ có thể hiểu triệu chứng, mức độ, dịch vụ, hành động đầu tiên và cách acknowledge chỉ từ nội dung nhận được không? Nếu không, hãy sửa payload và runbook trước khi triển khai.

## Checklist trước khi đưa kênh vào production

- [ ] Mỗi severity có kênh chính, response target và người sở hữu.
- [ ] Page có acknowledgement rõ ràng; delivery không bị coi là acknowledgement.
- [ ] Có primary, secondary và fallback contact.
- [ ] Lịch trực, múi giờ, ngày nghỉ và bàn giao được kiểm tra.
- [ ] Push, voice, chat và email có integration health monitoring.
- [ ] Kênh dự phòng không phụ thuộc hoàn toàn vào cùng nhà cung cấp với kênh chính.
- [ ] Acknowledge trên một kênh đồng bộ với các kênh khác để dừng escalation trùng.
- [ ] Grouping, deduplication và inhibition được kiểm thử.
- [ ] Nội dung không chứa bí mật hoặc dữ liệu nhạy cảm ngoài phạm vi cho phép.
- [ ] Có test receiver và diễn tập định kỳ.
- [ ] Có dashboard đo delivery, acknowledgement, escalation và provider failure.

Chọn kênh đúng là quyết định về thời gian phản ứng và trách nhiệm, không chỉ là lựa chọn nơi gửi tin nhắn. Cuộc gọi và ứng dụng trực phù hợp với cảnh báo cần người hành động ngay; chat hỗ trợ phối hợp; email phù hợp với thông tin có thể xử lý bất đồng bộ. Khi mỗi kênh có mục đích, owner, acknowledgement và fallback rõ ràng, hệ thống cảnh báo có thể đưa sự cố tới đúng người mà không làm đội trực quá tải.
