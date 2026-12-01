# Phân biệt gửi thành công, nhận thành công và đã có người xử lý

Một hệ thống cảnh báo có thể báo “gửi thành công” trong khi người trực chưa hề nhìn thấy thông báo. Webhook có thể trả HTTP 200 nhưng chỉ mới ghi request vào hàng đợi; email relay có thể nhận thư nhưng thư chưa vào hộp thư; nền tảng chat có thể tạo message nhưng không ai đọc; dịch vụ paging có thể tạo incident nhưng chưa có người acknowledge. Nếu xem tất cả các kết quả này là “đã nhận và đang xử lý”, tổ chức sẽ đánh giá sai độ tin cậy của đường truyền cảnh báo.

Trong DEVOPS_ALERTING_STRATEGY, cần phân biệt rõ từng mốc từ khi alert được phát sinh tới khi con người bắt đầu hành động. Mỗi kênh có mức xác nhận khác nhau, vì vậy notification pipeline phải ghi lại bằng chứng cụ thể, đặt thời hạn cho các bước quan trọng, chuyển cấp khi chưa có người nhận trách nhiệm và kiểm thử toàn bộ hành trình. Một cảnh báo chỉ hoàn tất mục tiêu vận hành khi nó đến đúng nơi, có người nhận trách nhiệm và hành động cần thiết bắt đầu.

## 1. Bốn khái niệm không được đánh đồng

Trong vận hành, thường gặp bốn cụm từ:

- **Gửi thành công (sent):** hệ thống gửi đã thực hiện thao tác chuyển thông báo và nhận được phản hồi mà giao thức coi là thành công. Phản hồi này thường chỉ xác nhận một thành phần trung gian đã nhận request.
- **Nhận thành công (delivered/received):** thông báo đã tới đích được định nghĩa trong hợp đồng kênh, ví dụ message xuất hiện trong workspace, push tới thiết bị hoặc incident được tạo trong nền tảng on-call. Phải nêu rõ đích nào được xác nhận.
- **Đã xem/đọc (seen/read):** người nhận đã mở hoặc xem thông báo, nếu nền tảng có cung cấp tín hiệu đó. Không phải kênh nào cũng có bằng chứng đọc đáng tin cậy.
- **Đã có người xử lý (acknowledged/engaged):** một người trực xác nhận nhận trách nhiệm, và có thể có thêm sự kiện chứng minh họ bắt đầu hành động.

Các trạng thái này tạo thành những mốc khác nhau. Không phải mọi integration đều cung cấp đủ các mốc; khi không có bằng chứng, trạng thái phải được ghi là chưa biết thay vì tự nâng thành thành công.

| Mốc | Bằng chứng thường có | Điều chưa thể kết luận |
|---|---|---|
| Notification được tạo | Alert/event đã được chuyển thành notification | Chưa có bằng chứng gửi ra kênh |
| Send attempt thành công | API trả mã thành công hoặc thư viện gửi không báo lỗi | Chưa chắc provider đã chuyển tới đích cuối |
| Receiver/provider chấp nhận | HTTP 2xx, message ID hoặc provider response | Chưa chắc người dùng nhìn thấy hoặc có người xử lý |
| Delivered tới đích | Delivery receipt hoặc trạng thái do nền tảng đích cung cấp | Chưa chắc người trực đã đọc hay nhận trách nhiệm |
| Seen/read | Read receipt hoặc sự kiện mở thông báo, nếu được hỗ trợ | Chưa chắc người đọc đang xử lý incident |
| Acknowledged | Incident/on-call ghi nhận actor và thời điểm acknowledge | Chưa chắc đã có hành động kỹ thuật hoặc tác động đã giảm |
| Engaged/action started | Người xử lý ghi nhận hành động hoặc incident timeline có event bắt đầu xử lý | Chưa chắc dịch vụ đã phục hồi |
| Resolved/closed | Alert condition phục hồi và/hoặc incident được đóng theo quy trình | Hai trạng thái này không nhất thiết xảy ra cùng lúc |

## 2. Theo dõi đường truyền theo từng chặng

Một notification có thể đi qua nhiều hệ thống trước khi đến người trực:

```mermaid
flowchart LR
    A[Alert firing] --> B[Notification được tạo]
    B --> C[Sender gửi request]
    C --> D[Gateway/Provider chấp nhận]
    D --> E[Đích nhận: mailbox, chat, thiết bị hoặc incident]
    E --> F[Người trực nhìn thấy]
    F --> G[Acknowledge]
    G --> H[Bắt đầu hành động]
    H --> I[Giảm thiểu và phục hồi]
```

Ở mỗi chặng, hệ thống cần biết ai chịu trách nhiệm, loại phản hồi nào được xem là thành công và thời hạn tối đa là bao lâu. Ví dụ, sender có thể chịu trách nhiệm tới khi provider chấp nhận request; provider chịu trách nhiệm chuyển tới mailbox hoặc thiết bị; nền tảng on-call chịu trách nhiệm tạo incident, phân công và theo dõi acknowledge; người trực chịu trách nhiệm bắt đầu xử lý.

Không nên gom mọi lỗi thành `notification_failed`. Hãy xác định chặng thất bại: không tạo được notification, không kết nối được provider, provider từ chối, delivery receipt không đến, incident không được tạo, không có người acknowledge hay người đã acknowledge nhưng chưa bắt đầu hành động.

## 3. HTTP 2xx chỉ xác nhận điều gì?

Với webhook, HTTP 2xx thường cho biết endpoint đã nhận và xử lý request ở mức giao thức. Ý nghĩa chính xác phụ thuộc hợp đồng API của receiver:

- Nếu receiver trả 200 sau khi ghi message vào hàng đợi, điều đó xác nhận request đã được nhận vào hàng đợi.
- Nếu receiver trả 202 Accepted, điều đó thường biểu thị công việc được chấp nhận để xử lý bất đồng bộ; chưa có nghĩa xử lý đã hoàn tất.
- Nếu receiver trả 201 Created và trả về incident ID, có thể kết luận incident đã được tạo theo hợp đồng endpoint; vẫn chưa chứng minh người trực đã được thông báo.
- Nếu receiver trả 204, request đã được xử lý theo quy ước của endpoint nhưng không có payload phản hồi; cần dựa vào hợp đồng API để hiểu kết quả.

HTTP status code một mình không đủ. Cần ghi lại response body hoặc identifier có ý nghĩa, request ID, thời gian phản hồi và trạng thái xử lý sau đó nếu provider có API truy vấn. Một endpoint có thể trả 200 rồi xử lý thất bại ở bước downstream; nếu hệ thống chỉ lưu mã HTTP, lỗi đó sẽ bị che khuất.

### Ví dụ webhook bất đồng bộ

```text
10:00:00.000 Alertmanager gửi POST /alerts
10:00:00.040 Notification gateway trả 202 Accepted
10:00:00.050 Gateway ghi message vào queue
10:00:02.000 Worker gọi on-call API
10:00:02.300 On-call API tạo incident INC-8421
10:00:03.000 Provider bắt đầu gửi push
10:00:20.000 Thiết bị nhận push receipt (nếu có)
10:02:00.000 Người trực acknowledge INC-8421
10:02:30.000 Người trực bắt đầu rollback
```

Ở thời điểm 10:00:00.040, chỉ có thể nói gateway chấp nhận request. Không thể báo “người trực đã nhận cảnh báo” hoặc “incident đang được xử lý”. Những kết luận đó chỉ có bằng chứng ở các mốc sau.

## 4. Mỗi kênh có mức xác nhận khác nhau

| Kênh | Phản hồi gửi thường chứng minh | Bằng chứng nhận/đọc có thể có | Giới hạn cần hiểu |
|---|---|---|---|
| Email | SMTP relay hoặc API email chấp nhận message | Delivery/bounce event; read/open tracking nếu bật | SMTP 250 không chứng minh thư vào inbox hoặc được đọc; open tracking có thể sai do proxy ảnh |
| SMS | SMS gateway chấp nhận yêu cầu gửi | Delivery receipt từ nhà mạng/provider nếu hỗ trợ | Gateway accepted không đồng nghĩa điện thoại đã nhận; receipt có thể chậm hoặc không có |
| Push notification | Push provider chấp nhận payload | Provider/device delivery status tùy nền tảng | Provider accepted thường chỉ là đã xếp hàng; thiết bị offline, token hết hạn hoặc OS hạn chế có thể làm mất thông báo |
| Chat/workspace | API chấp nhận tạo message và có thể trả message ID | Message ID, trạng thái channel hoặc read receipt nếu hỗ trợ | Message tồn tại trong channel không chứng minh người trực đã xem |
| Webhook | Endpoint trả response theo hợp đồng | Callback/status API hoặc event downstream | 2xx có thể chỉ là enqueue; receiver có thể lỗi sau khi trả response |
| Nền tảng on-call | API chấp nhận hoặc tạo incident | Incident ID, assigned user, delivered, acknowledged, escalated | Tạo incident không chứng minh page đã tới thiết bị hoặc có người bắt đầu xử lý |
| Cuộc gọi tự động | Voice provider chấp nhận cuộc gọi | Answered, keypad confirmation hoặc provider call status | Cuộc gọi được trả lời có thể là voicemail hoặc người không có trách nhiệm |

Khi chọn kênh cho page, hãy xem loại bằng chứng kênh cung cấp, thời gian delivery, khả năng retry, khả năng acknowledge, hỗ trợ escalation và phương án dự phòng. Kênh có tỷ lệ gửi thành công cao nhưng không có bằng chứng người trực nhận trách nhiệm có thể không phù hợp làm kênh paging duy nhất.

## 5. Định nghĩa hợp đồng xác nhận cho từng receiver

Mỗi receiver cần một hợp đồng rõ ràng:

1. **Request accepted:** điều kiện nào để sender coi request đã được nhận? Ví dụ HTTP 202 với request ID hợp lệ.
2. **Message/incident created:** provider có trả về ID của đối tượng đã tạo không? Có thể truy vấn lại bằng ID đó không?
3. **Delivery status:** provider có phát callback hoặc API status không? `delivered`, `failed`, `unknown` có nghĩa chính xác thế nào?
4. **Acknowledgment:** ai có quyền acknowledge, thao tác diễn ra trong hệ thống nào và event nào được phát ra?
5. **Action started:** tổ chức có cần ghi nhận mốc bắt đầu hành động riêng không, ví dụ `investigating`, `mitigating` hoặc cập nhật timeline?
6. **Timeout và retry:** chờ bao lâu trước khi coi một bước là quá hạn; retry với loại lỗi nào; giới hạn số lần và khoảng cách giữa các lần thử ra sao?
7. **Escalation:** khi không có acknowledgment, hệ thống chuyển tới ai và sau bao lâu?
8. **Resolution:** trạng thái nào đóng notification, trạng thái nào đóng incident và ai chịu trách nhiệm xác nhận?

Không nên để mỗi integration tự dùng các nhãn `success` hoặc `delivered` với ý nghĩa khác nhau. Có thể ánh xạ về mô hình chuẩn nội bộ nhưng phải giữ raw provider status để điều tra khi có tranh chấp.

## 6. Mô hình trạng thái notification và incident

Một mô hình đơn giản có thể theo dõi riêng trạng thái delivery và trạng thái xử lý:

| Nhóm | Trạng thái gợi ý | Ý nghĩa |
|---|---|---|
| Notification | `created` | Notification đã được tạo từ alert/event |
| Notification | `queued` | Đã đưa vào hàng đợi gửi |
| Notification | `send_attempted` | Sender đã gọi receiver/provider |
| Notification | `provider_accepted` | Provider chấp nhận request theo hợp đồng |
| Notification | `delivered` | Có bằng chứng delivery tới đích đã định nghĩa |
| Notification | `delivery_failed` | Provider xác nhận không thể chuyển hoặc attempt thất bại |
| Notification | `delivery_unknown` | Không đủ bằng chứng để kết luận, ví dụ timeout sau khi gửi request |
| Incident | `created` / `assigned` | Incident đã được tạo và gán người/đội sở hữu |
| Incident | `acknowledged` | Người trực nhận trách nhiệm |
| Incident | `investigating` / `mitigating` | Đã bắt đầu điều tra hoặc giảm thiểu |
| Incident | `resolved` / `closed` | Sự cố được đánh dấu phục hồi/đóng theo quy trình |

Đây là mô hình nội bộ tham khảo; không phải mọi provider có đủ trạng thái. Không ép provider phát ra trạng thái không có bằng chứng. Nếu không có delivery receipt, giữ `delivery_status=unknown` hoặc `provider_accepted` thay vì đặt `delivered`.

Một incident có thể được tạo từ nhiều notification. Một notification có thể có nhiều delivery attempt qua các kênh khác nhau. Vì vậy, lưu `notification_id`, `attempt_id`, `provider_message_id` và `incident_id` riêng biệt. Không dùng một trường status để diễn đạt đồng thời trạng thái gửi và trạng thái xử lý của con người.

## 7. Retry, timeout và trạng thái không xác định

Retry cần được thiết kế cẩn thận vì timeout không chứng minh request chưa được xử lý. Ví dụ sender gửi POST, receiver đã tạo incident nhưng response bị mất trên mạng. Sender thấy timeout và gửi lại; nếu receiver không idempotent, hệ thống có thể tạo hai incident và hai page.

Các nguyên tắc quan trọng:

- Dùng `notification_id` ổn định và `idempotency_key` cho mọi lần gửi lại cùng một notification.
- Dùng `attempt_id` riêng cho từng lần thử để phân tích delivery.
- Receiver phải xử lý idempotent: cùng idempotency key chỉ tạo/cập nhật một đối tượng logic.
- Phân biệt lỗi có thể retry (timeout, kết nối tạm thời, một số lỗi 5xx hoặc rate limit theo hợp đồng) với lỗi không thể retry (payload sai, quyền bị từ chối, schema không hỗ trợ).
- Dùng exponential backoff có jitter và giới hạn số lần thử; tránh retry đồng loạt làm tăng tải khi provider đang lỗi.
- Đưa message quá số lần thử vào dead-letter queue hoặc trạng thái cần xử lý thủ công; phát cảnh báo về chính pipeline gửi.
- Nếu timeout khiến kết quả không xác định, truy vấn provider bằng idempotency key hoặc request ID trước khi tạo một đối tượng mới.

Không coi việc hết retry là notification đã được nhận. Kết quả phải là `delivery_failed` hoặc `delivery_unknown` kèm nguyên nhân và hành động tiếp theo.

### Ví dụ logic retry

```text
notification_id = notif-8421
idempotency_key = alert-group-checkout-prod-20261201

Attempt 1: timeout sau khi gửi request
  -> tra cứu provider theo idempotency_key
  -> nếu incident đã tồn tại: gắn provider_message_id/incident_id
  -> nếu chưa tồn tại và lỗi có thể retry: lên lịch attempt 2

Attempt 2: provider trả 429
  -> tôn trọng Retry-After nếu có
  -> backoff và thử lại trong giới hạn policy

Attempt cuối: vẫn thất bại
  -> ghi delivery_failed
  -> chuyển sang kênh dự phòng và cảnh báo notification pipeline
```

Các mã lỗi và chính sách cụ thể phụ thuộc provider. Không retry vô hạn và không bỏ qua rate limit của đích nhận.

## 8. Acknowledge là cam kết nhận trách nhiệm, không phải phục hồi

Acknowledgment (ACK) là sự kiện người trực xác nhận đã nhận trách nhiệm với incident hoặc page. ACK thường giúp dừng escalation hoặc nhắc người nhận khác theo policy. Nó không có nghĩa:

- Dịch vụ đã hết lỗi.
- Người dùng không còn bị ảnh hưởng.
- Người trực đã xác định được nguyên nhân.
- Hành động khắc phục đã hoàn tất.
- Alert rule đã chuyển từ firing sang resolved.

Để biết có người thực sự bắt đầu xử lý, có thể theo dõi thêm trạng thái như `investigating`, `mitigating`, `rollback_started` hoặc event timeline có mô tả hành động. Không phải tổ chức nào cũng cần workflow nhiều trạng thái; tối thiểu phải phân biệt ACK với resolved.

Ví dụ timeline:

```text
10:00:00 Alert firing
10:00:02 Provider accepted page
10:00:05 Incident INC-8421 created
10:00:18 Push delivered to device
10:01:10 On-call engineer acknowledged
10:02:00 Engineer started investigation
10:07:00 Rollback started
10:14:00 SLI recovered
10:18:00 Incident closed
```

Ở đây, thời gian gửi, delivery, ACK, bắt đầu hành động và phục hồi đều khác nhau. Nếu dashboard chỉ hiển thị `sent_at` và `resolved_at`, đội vận hành sẽ không biết thời gian chờ người nhận có đang là nút thắt hay không.

## 9. Escalation khi không có người acknowledge

Một page cần có thời hạn xác nhận và đường chuyển cấp. Ví dụ:

1. Page tới primary on-call.
2. Nếu chưa ACK sau thời gian mục tiêu, page tới secondary on-call.
3. Nếu vẫn chưa ACK, thông báo team lead hoặc incident commander.
4. Nếu provider paging lỗi, chuyển sang kênh dự phòng và cảnh báo đội sở hữu notification platform.

Thời hạn cụ thể phải theo chính sách trực đã được tổ chức phê duyệt. Không đặt escalation chỉ dựa trên HTTP response: provider chấp nhận request không có nghĩa primary on-call đã ACK. Điều kiện escalation nên dựa trên trạng thái incident hoặc ACK event từ nền tảng on-call.

### Escalation khác repeat notification

Repeat notification gửi lại cùng một thông báo theo chu kỳ. Escalation thay đổi người nhận hoặc trách nhiệm khi chưa có ACK. Có thể dùng cả hai, nhưng cần tránh gửi lặp tới primary trong khi secondary chưa được gọi. Khi đã ACK, escalation thường dừng theo policy; nếu alert vẫn firing, incident tiếp tục mở và người xử lý vẫn chịu trách nhiệm cho tới khi phục hồi.

## 10. Kênh dự phòng và xử lý lỗi theo mức độ

Không phải mọi alert đều cần nhiều kênh. Với page quan trọng, cần xác định kênh chính và phương án dự phòng dựa trên khả năng xác nhận:

| Kênh chính | Tình huống lỗi | Phương án dự phòng gợi ý |
|---|---|---|
| Push qua ứng dụng on-call | Provider từ chối, token không hợp lệ hoặc không có ACK đúng hạn | SMS/voice hoặc route tới secondary on-call |
| SMS | Gateway lỗi hoặc delivery receipt thất bại | Voice call, push hoặc nhà cung cấp thứ hai |
| Email | Bounce, relay lỗi hoặc không có phản hồi trong thời gian yêu cầu | Chat/push cho cảnh báo cần phản ứng nhanh |
| Chat channel | API lỗi hoặc message không được xác nhận | Paging integration hoặc ticket/on-call platform |
| Webhook tới on-call platform | Timeout, 5xx hoặc không tìm thấy incident sau thời hạn | Retry idempotent, provider dự phòng và cảnh báo pipeline |

Kênh dự phòng cần độc lập đủ mức để không cùng thất bại vì một nguyên nhân. Ví dụ, SMS và voice dùng chung một nhà cung cấp viễn thông có thể vẫn cùng bị ảnh hưởng. Kênh dự phòng cũng phải có recipient, lịch trực, quyền truy cập và quy trình kiểm thử rõ ràng.

Không gửi mọi cảnh báo đồng thời qua tất cả kênh. Điều đó có thể gây page fatigue và tạo nhiều incident trùng. Dùng fallback theo lỗi delivery hoặc thiếu ACK, dựa trên severity/urgency và policy.

## 11. Thiết kế payload và định danh xuyên suốt

Để liên kết các mốc, notification payload nên có định danh ổn định:

```json
{
  "notification_id": "notif-8421",
  "alert_fingerprint": "checkout-prod-error-ratio",
  "group_key": "checkout|production|page",
  "incident_id": null,
  "idempotency_key": "checkout-prod-20261201-100000",
  "attempt_id": "attempt-1",
  "service": "checkout",
  "severity": "high",
  "urgency": "immediate",
  "created_at": "2026-12-01T10:00:00Z",
  "summary": "Tỷ lệ thanh toán thất bại vượt ngưỡng",
  "owner_team": "checkout-oncall",
  "runbook_url": "https://runbooks.example/checkout"
}
```

Ví dụ event delivery:

```json
{
  "event_id": "evt-delivery-001",
  "notification_id": "notif-8421",
  "attempt_id": "attempt-1",
  "event_type": "notification.provider_accepted",
  "provider": "oncall-provider",
  "provider_message_id": "msg-9918",
  "occurred_at": "2026-12-01T10:00:02Z",
  "recorded_at": "2026-12-01T10:00:02.080Z",
  "raw_status": "accepted",
  "normalized_status": "provider_accepted"
}
```

Khi incident được tạo, ghi thêm `incident_id` và event `incident.created`; khi người trực ACK, ghi actor, thời gian và event `incident.acknowledged`. Giữ raw status của provider cùng normalized status để khi provider đổi API hoặc mapping có thể điều tra lại.

Không đưa token, thông tin cá nhân hoặc payload nhạy cảm vào notification chỉ để tăng khả năng correlation. ID nên không chứa bí mật và cần tuân thủ chính sách dữ liệu của tổ chức.

## 12. Đo chất lượng đường truyền từ đầu tới cuối

Đừng chỉ đo số request gửi thành công. Theo dõi thời gian và tỷ lệ thành công của từng chặng:

| Chỉ số | Cách đo khái quát | Câu hỏi |
|---|---|---|
| Notification creation latency | `notification_created_at - alert_fired_at` | Alert có được chuyển thành notification kịp không? |
| Provider acceptance latency | `provider_accepted_at - send_attempt_at` | Provider phản hồi nhanh không? |
| Delivery latency | `delivered_at - provider_accepted_at` hoặc từ send attempt theo định nghĩa | Thông báo tới đích mất bao lâu? |
| Acknowledgment latency (MTTA) | `acknowledged_at - page_created_at` hoặc mốc đã chuẩn hóa | Bao lâu có người nhận trách nhiệm? |
| Engagement latency | `action_started_at - acknowledged_at` hoặc từ page time theo định nghĩa | Sau ACK, bao lâu người trực bắt đầu hành động? |
| Escalation rate | Số page phải escalation / tổng page thuộc phạm vi | Có thường xuyên không có người ACK đúng hạn? |
| Delivery failure rate | Số notification delivery thất bại / tổng attempt | Kênh có đáng tin cậy không? |
| Unknown delivery rate | Số attempt không có kết quả cuối / tổng attempt | Có bao nhiêu lần không thể xác định thông báo đã tới đâu? |

Đo p50, p90 và p95 thay vì chỉ mean; các đuôi phân bố dài có thể khiến một số page quan trọng đến rất muộn. Phân đoạn theo urgency, channel, provider, region, thời gian trực và service. Khi tính tỷ lệ, xác định mẫu số rõ ràng: notification, attempt, incident hay recipient là các đơn vị khác nhau.

Một pipeline có 99,99% HTTP request thành công vẫn có thể vận hành kém nếu 10% page không được ACK trong thời gian mục tiêu. Ngược lại, delivery receipt không có ở một kênh không nhất thiết nghĩa là kênh thất bại; cần đánh giá theo hợp đồng bằng chứng của kênh.

## 13. Xử lý trạng thái không xác định và dữ liệu thiếu

Có những tình huống không thể biết chắc thông báo đã đến hay chưa:

- Sender gửi request nhưng timeout trước khi nhận response.
- Provider chấp nhận request nhưng callback delivery bị mất.
- Thiết bị không gửi receipt dù notification đã hiển thị.
- Chat API tạo message nhưng webhook sự kiện đọc không được cấu hình.
- Nền tảng on-call tạo incident nhưng đồng bộ ACK bị trễ.

Trong những trường hợp này, trạng thái đúng là `unknown` hoặc “chưa có xác nhận”, không phải `failed` cũng không phải `delivered`. Quy trình cần truy vấn trạng thái từ provider, retry idempotent khi phù hợp, hoặc chuyển cấp nếu không thể xác nhận trong thời gian mục tiêu.

Không dùng im lặng của provider làm bằng chứng thất bại nếu kênh không hỗ trợ receipt. Hãy dùng tín hiệu thay thế như incident ID, ACK event hoặc kiểm tra định kỳ. Nếu toàn bộ đường quan sát trạng thái cũng hỏng, phát cảnh báo về chính notification pipeline qua một kênh độc lập.

## 14. Bảo mật và quyền riêng tư trong delivery tracking

Delivery receipt và ACK event có thể chứa số điện thoại, địa chỉ email, user ID, thiết bị hoặc lịch trực. Chỉ lưu thông tin cần thiết để vận hành và kiểm toán:

- Giới hạn người có quyền xem actor, recipient và delivery details.
- Không ghi token push, credential, nội dung bí mật hoặc dữ liệu cá nhân không cần thiết vào log.
- Dùng ID nội bộ để liên kết event; chỉ giải mã sang thông tin người nhận ở hệ thống có quyền phù hợp.
- Bảo vệ webhook bằng xác thực, TLS, xác minh chữ ký nếu provider hỗ trợ và chống replay.
- Đặt retention cho delivery event và audit theo chính sách tổ chức.
- Ghi lại thay đổi receiver, lịch trực và cấu hình escalation để giải thích vì sao thông báo đi tới người nhận cụ thể.

## 15. Kiểm thử toàn bộ hành trình thông báo

Kiểm thử phải xác minh từng mốc và cách hệ thống phản ứng khi một mốc không xảy ra:

1. **Request accepted:** gửi notification thử; xác nhận sender ghi đúng response code, request ID và provider message ID.
2. **Provider xử lý bất đồng bộ:** mô phỏng HTTP 202; xác nhận hệ thống không hiển thị thành delivered ngay khi mới accepted.
3. **Delivery receipt:** gửi callback delivered/failed từ môi trường thử; xác nhận mapping đúng notification và attempt.
4. **Receipt bị thiếu:** giữ provider accepted nhưng không gửi receipt; xác nhận trạng thái chuyển thành unknown sau timeout và được truy vấn/reconcile.
5. **Webhook timeout sau khi tạo incident:** làm response bị mất; xác nhận retry không tạo incident trùng nhờ idempotency.
6. **Provider từ chối:** thử lỗi xác thực, payload sai, rate limit và 5xx; xác nhận lỗi được phân loại và retry đúng policy.
7. **Người trực không ACK:** xác nhận escalation tới secondary hoặc incident commander theo thời hạn.
8. **ACK nhưng chưa xử lý:** acknowledge incident nhưng không cập nhật action started; xác nhận dashboard không đánh đồng ACK với đang khắc phục nếu workflow theo dõi mốc này.
9. **Bắt đầu hành động:** ghi event investigating/mitigating; xác nhận timeline và engagement latency được cập nhật.
10. **Resolved:** alert condition phục hồi; xác nhận incident được cập nhật theo tích hợp nhưng không tự đóng nếu còn việc tồn đọng.
11. **Kênh dự phòng:** làm kênh chính thất bại; xác nhận fallback độc lập hoạt động và không tạo page trùng.
12. **Nhiều người nhận:** xác nhận một người ACK có thể dừng escalation theo policy mà vẫn giữ lịch sử những recipient đã được gửi.
13. **Delivery storm:** mô phỏng nhiều alert; xác nhận rate limit, grouping và queue không làm mất page quan trọng.
14. **Audit và correlation:** truy vấn từ alert fingerprint tới notification, attempt, provider message, incident, ACK và action event.

Sau kiểm thử, đo tỷ lệ notification accepted, delivered nếu có receipt, ACK đúng hạn, action started đúng hạn, số incident trùng, số trạng thái unknown và thời gian fallback. Đưa các ngưỡng theo urgency vào SLO nội bộ của notification pipeline.

## 16. Mẫu hợp đồng xác nhận cho một kênh

Mẫu dưới đây giúp chủ sở hữu tích hợp và đội trực thống nhất chính xác ý nghĩa từng phản hồi:

```text
Tên channel / provider:
Loại thông báo: page / ticket / chat / email / SMS / push
Receiver endpoint và owner:
Định danh notification và idempotency key:
Điều kiện request được xem là accepted:
HTTP/provider status được xem là thành công:
Response ID cần lưu:
Provider có delivery receipt không:
Ý nghĩa chính xác của delivered/failed/unknown:
Có read receipt không và giới hạn của nó:
Hệ thống nào tạo incident:
Điều kiện incident được xem là acknowledged:
Ai được phép acknowledge:
Có ghi nhận action started không:
Timeout cho từng chặng:
Retry policy và lỗi không retry:
Dead-letter/reconciliation procedure:
Escalation khi chưa ACK:
Fallback channel:
Resolved/close behavior:
Metric, dashboard và audit event:
Kịch bản kiểm thử end-to-end:
Chủ sở hữu và ngày xem xét lại:
```

Trước khi đưa một kênh vào paging production, hãy xác nhận mọi người hiểu cùng một ý nghĩa của “thành công”: sender biết request đã được nhận, provider có thể chứng minh delivery tới đích ở mức nào, nền tảng on-call ghi nhận ACK ra sao và tổ chức biết khi nào người trực thực sự bắt đầu xử lý. Khi các mốc được tách riêng, trạng thái không xác định được xử lý rõ ràng và escalation dựa trên ACK thật, đội vận hành sẽ biết cảnh báo đang dừng ở đâu và có thể khắc phục đúng điểm nghẽn.
