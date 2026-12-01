# Quản lý gửi lại, giới hạn tần suất và lỗi từ nhà cung cấp

Một cảnh báo đã được phát hiện và định tuyến đúng vẫn có thể không tới được người trực. Webhook có thể timeout, nhà cung cấp paging trả HTTP 429 vì vượt giới hạn, dịch vụ email tạm thời không khả dụng hoặc một endpoint từ chối thông tin xác thực. Nếu hệ thống gửi lại quá nhanh, nó có thể làm tình trạng quá tải nặng hơn; nếu không gửi lại, một page quan trọng có thể bị mất. Nếu gửi lại mà không kiểm soát trùng lặp, người trực có thể nhận nhiều bản sao của cùng một sự cố.

Trong `DEVOPS_ALERTING_STRATEGY`, cần thiết kế chính sách delivery có giới hạn và có thể quan sát: phân loại lỗi, chọn thời điểm thử lại, tôn trọng giới hạn của nhà cung cấp, bảo đảm deduplication, và có đường dự phòng khi provider không phục hồi. Cần phân biệt ba cơ chế thường bị nhầm: retry do lỗi gửi notification, repeat notification khi alert vẫn firing, và escalation khi chưa có người acknowledge.

## 1. Phân biệt retry, repeat và escalation

Ba cơ chế có mục tiêu và điểm bắt đầu khác nhau:

| Cơ chế | Khi nào xảy ra | Mục tiêu | Ví dụ |
| --- | --- | --- | --- |
| Delivery retry | Lần gửi tới receiver/provider gặp lỗi hoặc kết quả chưa xác định | Thử giao lại cùng một notification/event | Webhook trả 503 hoặc kết nối bị reset |
| Repeat notification | Alert vẫn firing và tới thời điểm nhắc lại theo chính sách group | Nhắc người nhận rằng sự cố chưa được giải quyết | Alertmanager gửi lại notification sau `repeat_interval` |
| No-ack escalation | Page đã được giao tới paging platform nhưng không có người acknowledge đúng hạn | Chuyển trách nhiệm tới người trực tiếp theo | Primary không acknowledge, platform gọi secondary |

Không dùng `repeat_interval` để thay cho retry. Nếu provider đang lỗi, chờ tới lần repeat tiếp theo có thể quá muộn. Ngược lại, retry liên tục một notification đã được provider nhận có thể tạo nhiều page trùng. Escalation cũng không phải retry: nó thay đổi người nhận hoặc cấp chịu trách nhiệm, thường dựa trên trạng thái acknowledgement.

Alertmanager có cơ chế quản lý notification và thử gửi lại khi integration gặp lỗi theo hành vi của phiên bản và receiver được dùng. Các tham số route như `group_wait`, `group_interval` và `repeat_interval` điều khiển thời điểm gom nhóm, cập nhật và nhắc lại notification; chúng không phải cấu hình retry policy chung cho mọi nhà cung cấp. Nếu cần kiểm soát chi tiết retry, rate limit, idempotency hoặc fallback, có thể cần notification gateway hoặc paging platform đứng giữa.

## 2. Xác định trạng thái của một lần gửi

Trước khi thiết kế retry, hãy xác định hệ thống biết gì sau mỗi lần gọi provider. Có thể phân loại kết quả thành:

| Kết quả | Ví dụ | Cách hiểu |
| --- | --- | --- |
| Accepted | Provider trả phản hồi thành công và xác nhận đã nhận event | Provider đã nhận yêu cầu; chưa chắc người trực đã nhận hoặc acknowledge |
| Transient failure | HTTP 429, 502, 503, 504; kết nối tạm thời lỗi | Có thể thử lại sau một khoảng chờ |
| Permanent/configuration failure | HTTP 400 do payload sai, 401/403 do credential/quyền, endpoint 404 | Thử lại cùng request thường không giải quyết được; cần sửa cấu hình hoặc payload |
| Ambiguous outcome | Client timeout sau khi gửi body, kết nối đứt trước khi nhận response | Không biết provider đã nhận event hay chưa; retry có thể tạo bản sao |
| Delivery failure downstream | Provider nhận event nhưng không gửi được page tới thiết bị/người nhận | Cần xem trạng thái delivery của provider hoặc chuyển cấp theo chính sách của provider |

HTTP status chỉ là một phần bằng chứng. Một số provider dùng mã hoặc response body riêng; cần theo tài liệu tích hợp để xác định chính xác điều kiện retry. Ví dụ, 429 thường đi kèm `Retry-After`; một số lỗi 4xx có thể tạm thời tùy provider, còn 5xx thường biểu thị lỗi phía server nhưng không bảo đảm request chưa được xử lý.

Đặc biệt, timeout không đồng nghĩa provider chưa nhận event. Server có thể đã lưu event rồi nhưng response bị mất trên đường về. Nếu client gửi lại mà không có idempotency, cùng một sự cố có thể tạo hai page hoặc hai incident.

## 3. Phân loại lỗi trước khi thử lại

Một retry policy an toàn cần phân loại lỗi theo khả năng phục hồi:

### Lỗi có thể thử lại

- Kết nối bị reset hoặc tạm thời không phân giải được DNS.
- Connect/read timeout trong điều kiện mạng chập chờn.
- HTTP 408 hoặc một số mã 5xx theo hợp đồng của provider.
- HTTP 429 khi provider yêu cầu giảm tốc độ hoặc chờ theo `Retry-After`.
- Provider đang bảo trì hoặc trả trạng thái quá tải có thời hạn.

### Lỗi cần sửa cấu hình trước

- Payload không đúng schema hoặc thiếu trường bắt buộc.
- API key/token hết hạn, sai hoặc thiếu quyền.
- Endpoint sai, route không tồn tại hoặc receiver đã bị xóa.
- Giá trị label/template làm request không hợp lệ.
- Kích thước payload vượt giới hạn cố định.

Với lỗi cấu hình, retry cùng payload và credential sẽ tiếp tục thất bại, làm tăng tải và che khuất lỗi gốc. Hệ thống nên đánh dấu permanent failure, phát cảnh báo cho đội sở hữu tích hợp và giữ event trong vùng lưu trữ có kiểm soát nếu cần gửi lại sau khi sửa.

### Kết quả không xác định

Nếu timeout xảy ra sau khi request có thể đã tới provider, hãy xem kết quả là ambiguous. Ưu tiên tra trạng thái event bằng event ID hoặc idempotency key trước khi gửi lại. Nếu provider không hỗ trợ tra cứu hoặc idempotency, cần thiết kế dedup ở gateway/receiver và chấp nhận rằng không thể bảo đảm exactly-once delivery qua một mạng không tin cậy. Mục tiêu thực tế thường là at-least-once delivery có deduplication để giảm tác động của bản sao.

## 4. Dùng exponential backoff và jitter

Không nên retry liên tục theo chu kỳ cố định ngắn. Nhiều client cùng retry sau một khoảng giống nhau có thể tạo retry storm, khiến provider vừa phục hồi lại bị quá tải lần nữa.

Một cách phổ biến là exponential backoff có giới hạn:

\[
delay_n = \min(delay_{max}, delay_{base} \times 2^n)
\]

Sau đó thêm jitter để các client không gửi lại cùng lúc. Với full jitter, có thể chọn ngẫu nhiên:

\[
actualDelay_n \sim Uniform(0, delay_n)
\]

Ví dụ minh họa với `delay_base = 1s`, `delay_max = 60s`:

| Lần thử | Backoff tối đa trước jitter | Khoảng delay với full jitter |
| ---: | ---: | ---: |
| 1 | 1 giây | 0–1 giây |
| 2 | 2 giây | 0–2 giây |
| 3 | 4 giây | 0–4 giây |
| 4 | 8 giây | 0–8 giây |
| 5 | 16 giây | 0–16 giây |
| 6 | 32 giây | 0–32 giây |
| 7 trở đi | 60 giây | 0–60 giây |

Các con số chỉ minh họa; page critical có thể cần base delay ngắn và retry budget khác với cảnh báo warning. Không dùng backoff tối đa dài đến mức vượt quá thời gian mà cảnh báo còn có ích. Một retry policy phải có deadline hoặc tổng thời gian tối đa, số lần thử tối đa và hành vi sau khi hết ngân sách retry.

Nếu provider trả `Retry-After`, hãy tôn trọng giá trị đó theo hợp đồng của provider, có giới hạn an toàn của hệ thống và không retry sớm hơn thời điểm được yêu cầu. Header có thể biểu diễn số giây hoặc một thời điểm HTTP-date; client cần parse đúng định dạng.

## 5. Đặt retry budget và deadline

Không phải notification nào cũng cần retry vô hạn. Hãy xác định ngân sách thử lại theo mức độ và tuổi của event:

- Số lần thử tối đa.
- Thời gian tối đa từ lần gửi đầu tiên tới lần thử cuối.
- Backoff cơ sở, backoff tối đa và jitter.
- Timeout cho từng request.
- Thời hạn mà notification còn hữu ích đối với người trực.
- Hành động khi hết retry budget: fallback, queue/DLQ, cảnh báo delivery failure hoặc chuyển cấp qua kênh khác.

Ví dụ chính sách tham khảo:

| Loại notification | Retry budget minh họa | Khi hết budget |
| --- | --- | --- |
| Critical page | Thử lại trong thời gian ngắn, ví dụ tối đa 2–3 phút tùy SLO | Kích hoạt kênh paging dự phòng và báo lỗi delivery độc lập |
| High priority | Retry trong vài phút với backoff | Đưa vào queue có giám sát và thông báo đội trực/central operations |
| Warning/ticket | Có thể retry lâu hơn nếu deadline nghiệp vụ cho phép | Giữ trong queue/DLQ, tạo tín hiệu lỗi tích hợp |
| Info/event | Có thể batch hoặc bỏ theo chính sách lưu trữ nếu hết hạn | Ghi nhận số lượng bị drop và lý do |

Không được drop critical notification âm thầm. Nếu hết retry budget, phải có trạng thái rõ ràng và một con đường khác để người có trách nhiệm biết rằng kênh chính không giao được page. Với warning hoặc info, có thể ưu tiên lưu trữ/batch thay vì tiếp tục retry làm tắc queue page.

## 6. Tôn trọng rate limit của provider

Nhà cung cấp có thể giới hạn số request theo token, account, endpoint, team hoặc cửa sổ thời gian. Khi vượt giới hạn, provider có thể trả 429 hoặc response riêng. Nếu hệ thống tiếp tục gửi với tốc độ cũ, nó có thể kéo dài thời gian bị giới hạn.

Hãy xác định từ hợp đồng provider:

- Giới hạn request theo giây/phút và phạm vi áp dụng.
- Có giới hạn burst hay không.
- Rate limit dùng chung cho toàn account hay riêng từng endpoint/API key.
- Header hoặc metadata nào cho biết quota còn lại và thời gian reset.
- Cách provider xử lý batch, duplicate event và retry.
- Giới hạn kích thước payload, số alert trong một request và số kết nối đồng thời.

Không giả định một provider có cùng quota cho mọi tenant hoặc mọi API. Khi nhiều service cùng dùng một credential, một service noisy có thể tiêu hết quota và chặn page của service quan trọng khác.

## 7. Dùng token bucket và hàng đợi có ưu tiên

Một notification gateway có thể áp dụng token bucket để kiểm soát tốc độ gửi:

- Bucket có dung lượng `B` token, cho phép burst tối đa `B` request.
- Token được nạp lại với tốc độ `r` token mỗi giây.
- Mỗi request cần một token; nếu không còn token, request phải chờ hoặc bị xử lý theo chính sách ưu tiên.

Ví dụ bucket có dung lượng 20 và tốc độ nạp 5 token/giây cho phép burst tối đa 20 request, sau đó tốc độ dài hạn xấp xỉ 5 request/giây. Các giá trị phải nằm dưới giới hạn provider và cần dành headroom cho lưu lượng đột biến.

Nên tách hàng đợi theo severity hoặc ít nhất có cơ chế ưu tiên để warning/info không chiếm hết slot khi có sự cố lớn. Một thiết kế có thể dùng:

1. Queue ưu tiên cao cho critical page.
2. Queue cho high priority.
3. Queue riêng hoặc batch cho warning/ticket.
4. Queue thấp ưu tiên cho info/event.

Khi provider bị rate limit, scheduler cần xử lý theo quota chung nhưng vẫn dành capacity cho page quan trọng. Cần tránh starvation: cảnh báo warning không nên bị giữ vô hạn, nhưng không được để warning làm trễ critical. Theo dõi tuổi event lâu nhất trong từng queue và đặt deadline rõ ràng.

Token bucket ở gateway là một thiết kế triển khai, không phải một tham số cấu hình chung có sẵn trong mọi Alertmanager. Nếu dùng provider hoặc paging platform đã có rate limiter, cần hiểu quota và hành vi retry của nó để tránh hai lớp limiter xung đột.

## 8. Kết hợp grouping và deduplication để giảm tải

Trước khi giới hạn tần suất, cần loại bỏ các notification trùng không mang thêm thông tin. Alertmanager grouping có thể gom nhiều alert liên quan thành một notification; deduplication giúp tránh gửi lại cùng một trạng thái không cần thiết. Đây là cách giảm số request tới provider mà vẫn giữ thông tin về nhiều alert trong một group.

Một event key ổn định có thể dựa trên các chiều như:

```text
alertname + service + environment + region
```

Không thêm timestamp, giá trị metric hoặc pod vào key nếu mục tiêu là nhận diện cùng một sự cố service-level. Nếu các region cần được xử lý độc lập, giữ `region` trong key. Nội dung notification có thể cập nhật danh sách alert và giá trị mới mà không nhất thiết tạo một event độc lập cho mỗi pod.

Grouping không thay thế rate limiting. Một sự cố có thể tạo nhiều group khác nhau, hoặc một alert có thể lặp do repeat policy. Rate limiter vẫn cần bảo vệ provider trong tình huống fan-out bất thường.

Không gộp các page critical không liên quan chỉ để giảm số request. Mỗi notification group cần giữ đủ alert name, service, region, severity và liên kết dashboard/runbook để người nhận hiểu phạm vi.

## 9. Xử lý timeout và bảo đảm idempotency

Timeout là trường hợp khó vì client không biết provider đã xử lý request hay chưa. Nếu provider hỗ trợ idempotency key, hãy tạo key ổn định cho một event và một loại thao tác gửi, rồi gửi lại cùng key trong mọi lần retry của thao tác đó.

Ví dụ khái niệm:

```text
Idempotency-Key: alert-event-<stable-event-id>-<notification-stage>
```

Không tạo key mới cho mỗi lần retry; làm vậy sẽ vô hiệu hóa deduplication. Cũng không dùng cùng key cho hai sự cố khác nhau. Nếu provider không hỗ trợ idempotency, gateway có thể lưu event ID, fingerprint, trạng thái gửi và kết quả provider trong một kho dữ liệu bền vững để nhận diện bản sao ở phía mình. Cách này giảm duplicate nhưng không thể bảo đảm tuyệt đối rằng provider không tạo hai page nếu response bị mất sau khi đã nhận.

Một bản ghi delivery có thể chứa:

```yaml
event_id: evt-2026-000123
fingerprint: 8b7f...
receiver: primary-paging-provider
status: retry_scheduled
attempt: 3
first_attempt_at: 2026-12-01T10:00:00Z
next_attempt_at: 2026-12-01T10:00:08Z
last_http_status: 503
idempotency_key: evt-2026-000123-page
```

Đây là ví dụ schema dữ liệu nội bộ, không phải cấu hình Alertmanager. Tránh lưu payload có dữ liệu cá nhân hoặc credential trong log delivery. Cần có retention policy, quyền truy cập và mã hóa phù hợp.

## 10. Circuit breaker và cách xử lý provider không khả dụng

Khi provider liên tục lỗi, tiếp tục gọi nó có thể làm tăng tải và kéo dài sự cố. Circuit breaker có thể tạm ngừng request tới provider sau khi tỷ lệ lỗi hoặc số lần lỗi vượt ngưỡng:

- **Closed:** request được gửi bình thường; hệ thống theo dõi lỗi.
- **Open:** tạm ngừng gửi tới provider chính, xếp event vào queue hoặc chuyển sang fallback theo chính sách.
- **Half-open:** sau thời gian chờ, gửi một số request thử để xác nhận provider đã phục hồi.

Circuit breaker cần giới hạn thời gian open, có cách kiểm tra phục hồi và không được làm event critical biến mất. Trong thời gian provider chính open, cần quyết định rõ event nào chuyển sang provider dự phòng, event nào được queue, và cách deduplicate nếu cả provider chính lẫn dự phòng cùng nhận một event.

Provider dự phòng nên độc lập ở mức phù hợp: khác endpoint hoặc dịch vụ, có quota riêng và không phụ thuộc hoàn toàn vào cùng một network path hoặc credential. Nếu cả hai provider dùng cùng một gateway đang lỗi, fallback không tạo thêm khả năng phục hồi thực tế.

Không nên chuyển tất cả notification sang fallback ngay khi có một lỗi đơn lẻ. Có thể dùng threshold, rolling window và thời gian giữ trạng thái để tránh circuit breaker mở/đóng liên tục. Các tham số cần được thử nghiệm với lỗi ngắn, lỗi kéo dài và lỗi chỉ ảnh hưởng một endpoint.

## 11. Queue, dead-letter và phục hồi sau sự cố

Khi retry budget hết hoặc lỗi là permanent, event cần có trạng thái kết thúc rõ ràng. Một dead-letter queue (DLQ) hoặc kho lưu lỗi có thể giữ các event không thể gửi tự động để đội vận hành điều tra và phát lại sau khi sửa cấu hình.

DLQ nên lưu tối thiểu:

- Event ID/fingerprint và receiver đích.
- Thời điểm nhận, số lần thử và thời điểm thử cuối.
- Phân loại lỗi, HTTP status hoặc mã lỗi provider.
- Thời điểm retry kế tiếp nếu còn retry.
- Lý do chuyển DLQ và người/đội sở hữu xử lý.
- Trạng thái đã phát lại, đã loại bỏ có chủ đích hoặc vẫn đang chờ.

Không tự động replay toàn bộ DLQ cùng lúc khi provider vừa phục hồi; việc đó có thể tạo burst lớn và lại bị rate limit. Replay cần giới hạn tốc độ, ưu tiên event còn hữu ích và tránh gửi page đã resolved hoặc hết hạn. Với alert đã resolved, chính sách có thể chỉ phát một thông báo sự cố đã kết thúc hoặc bỏ page cũ theo quy tắc được phê duyệt; không được gửi một page cũ như thể sự cố vẫn đang diễn ra.

DLQ không phải nơi lưu vĩnh viễn mà không có owner. Cần cảnh báo khi DLQ tăng, event cũ vượt retention hoặc không có người xử lý. Có thể có quy trình re-drive sau khi credential/endpoint được sửa, kèm xác nhận deduplication.

## 12. Phân biệt lỗi gửi với lỗi người nhận không acknowledge

Một notification có thể đã được provider giao tới thiết bị nhưng người trực không acknowledge. Đây là bài toán escalation. Một notification khác có thể chưa tới provider vì webhook lỗi. Đây là bài toán delivery retry.

| Tình huống | Bằng chứng cần xem | Hành động |
| --- | --- | --- |
| Webhook không kết nối được | Timeout, DNS/TLS/connect error ở integration | Retry theo backoff, kiểm tra network và fallback nếu hết budget |
| Provider trả 429 | HTTP status và `Retry-After`/quota metadata | Giảm tốc độ, queue và retry sau thời gian yêu cầu |
| Provider trả 5xx | Response, provider status và correlation ID | Retry có giới hạn, theo dõi lỗi diện rộng và circuit breaker |
| Provider nhận event nhưng không giao page | Delivery status phía provider | Escalate qua provider/kênh khác; không tạo event mới thiếu dedup |
| Page đã tới primary nhưng không acknowledge | Page delivery timestamp và ack state | Escalate secondary theo on-call policy |
| Primary acknowledge nhưng không xử lý | Incident activity/progress timestamp | Gọi incident commander hoặc service owner theo progress policy |

Không dùng retry delivery để xử lý no-ack: gửi lại cùng webhook có thể chỉ tạo thêm event trong provider mà không gọi người tiếp theo. Không dùng escalation để che lỗi delivery: nếu provider chưa nhận event, không có người nào để acknowledge.

## 13. Ví dụ chính sách gửi notification

Một policy mô tả có thể thể hiện các quyết định chính:

```yaml
notification_delivery:
  critical:
    max_attempts: 6
    base_delay: 1s
    max_delay: 30s
    jitter: full
    total_deadline: 3m
    on_exhausted: fallback_provider_and_raise_delivery_alert
  warning:
    max_attempts: 8
    base_delay: 5s
    max_delay: 5m
    jitter: full
    total_deadline: 30m
    on_exhausted: dead_letter_and_create_ticket
  provider_limits:
    honor_retry_after: true
    token_bucket:
      capacity: 20
      refill_per_second: 5
  deduplication:
    stable_event_key: alert_fingerprint_and_notification_stage
```

Đây là YAML mô tả ý tưởng, không phải schema native của Prometheus, Alertmanager hay một provider cụ thể. Các giá trị chỉ minh họa cách ghi rõ retry budget, deadline, rate limit và deduplication. Khi triển khai cần đối chiếu API provider, chính sách nội bộ và mục tiêu phản ứng của từng severity.

Với critical, deadline ngắn phản ánh việc page mất giá trị nếu gửi quá muộn. Khi provider chính lỗi, hệ thống chuyển sang kênh dự phòng hoặc central operations và phát cảnh báo về chính đường delivery. Với warning, queue và DLQ có thể phù hợp hơn để tránh làm tắc page.

## 14. Quan sát và vận hành chính sách retry

Hệ thống cần có metric và log để trả lời liệu notification đang được giao đúng hạn hay chỉ đang nằm trong hàng đợi. Theo dõi:

- Số notification được nhận, gửi thành công, retry, thất bại permanent và chuyển DLQ.
- Tỷ lệ lỗi theo provider, endpoint, receiver, team và severity.
- Số response 429 và thời gian chờ theo `Retry-After`.
- Số attempt trung bình, p95 số attempt và thời gian từ event tới accepted.
- Queue depth, tuổi event cũ nhất và tỷ lệ event hết deadline.
- Circuit breaker state, số lần open/half-open và kết quả probe phục hồi.
- Duplicate event/page được phát hiện và tỷ lệ deduplication.
- Delivery accepted tới provider so với acknowledgement từ người trực.
- Số event critical chuyển fallback hoặc bị DLQ.

Đặt alert cho chính pipeline notification. Ví dụ: provider chính trả 5xx kéo dài, queue critical tăng, DLQ có event critical, hoặc không có synthetic notification tới receiver thử nghiệm trong thời hạn. Cảnh báo về delivery nên có đường gửi độc lập với provider đang được giám sát; nếu cùng một kênh, sự cố có thể làm mất cả cảnh báo lẫn thông tin về lỗi.

## 15. Kiểm thử retry, rate limit và provider failure

Trước khi bật chính sách trong production, cần kiểm thử ít nhất:

1. **Transient 5xx:** request được retry theo backoff, không tạo notification mới cho mỗi attempt.
2. **429 với Retry-After:** client tôn trọng thời gian chờ và không vượt quota sau khi retry.
3. **Permanent 4xx:** không retry vô hạn; lỗi được ghi nhận và chuyển tới owner cấu hình.
4. **Timeout sau khi gửi:** mô phỏng provider đã nhận event nhưng response bị mất; xác nhận idempotency/dedup giảm duplicate.
5. **Connection failure trước khi gửi:** retry hoạt động và event vẫn giữ nguyên identity.
6. **Provider unavailable kéo dài:** circuit breaker mở, event critical chuyển fallback hoặc queue theo policy.
7. **Rate burst:** token bucket giới hạn tốc độ, page critical không bị warning chiếm hết capacity.
8. **Queue backlog:** tuổi event và deadline được theo dõi; event hết hạn được xử lý rõ ràng.
9. **DLQ replay:** replay có giới hạn, không gửi page cũ đã resolved hoặc duplicate.
10. **Provider phục hồi:** half-open probe thành công, traffic quay lại từ từ và queue được xả có kiểm soát.
11. **No-ack:** provider đã giao page nhưng người trực không acknowledge; escalation diễn ra độc lập với delivery retry.
12. **Resolved event:** thông báo resolved được gửi theo chính sách và không bị retry như một page firing mới.

Kiểm thử nên dùng mock server hoặc sandbox của provider có thể trả status code, header và delay theo kịch bản. Không tạo rate burst hoặc cố tình làm provider production quá tải để thử limiter. Ghi lại thời gian, event ID, số lần thử và kết quả cuối để xác minh hành vi.

## 16. Ví dụ tổng hợp: provider paging trả 429 rồi 503

Giả sử Alertmanager gửi một critical notification tới notification gateway. Gateway chuyển event tới provider paging chính. Provider trả 429 kèm `Retry-After: 10`, sau đó trả 503 ở lần thử kế tiếp.

1. Gateway ghi event ID và idempotency key ổn định cho page này.
2. Khi nhận 429, gateway đưa event trở lại queue và không gửi trước thời điểm `Retry-After`.
3. Sau 10 giây, gateway thử lại; provider trả 503.
4. Gateway áp dụng exponential backoff với jitter, đồng thời tăng metric lỗi provider.
5. Nếu provider tiếp tục lỗi và retry budget critical sắp hết, gateway mở circuit breaker theo ngưỡng đã cấu hình.
6. Event được chuyển sang provider dự phòng hoặc central operations theo chính sách; cùng event key được giữ để hạn chế duplicate incident.
7. Gateway phát cảnh báo độc lập về lỗi delivery provider chính.
8. Khi provider chính phục hồi, half-open probe xác nhận khả năng nhận event; queue được xử lý lại có giới hạn và bỏ qua các event đã resolved/hết hạn theo policy.
9. Delivery accepted được ghi nhận riêng với acknowledgement của người trực. Nếu không có ack, paging platform mới thực hiện escalation tới secondary.

Quy trình này tránh retry storm, tôn trọng quota, giữ event quan trọng và không nhầm việc provider nhận event với việc người trực đã tiếp nhận sự cố.

## 17. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Retry liên tục không backoff | Retry storm làm provider quá tải hơn | Exponential backoff, jitter và retry budget |
| Bỏ qua `Retry-After` | Tiếp tục bị 429 hoặc khóa quota lâu hơn | Parse và tôn trọng thời gian provider yêu cầu |
| Retry lỗi cấu hình 401/403/400 vô hạn | Tăng tải nhưng không thể gửi thành công | Phân loại permanent failure, báo owner sửa cấu hình |
| Tạo idempotency key mới mỗi lần thử | Provider xem retry là event mới, tạo page trùng | Giữ key ổn định cho cùng event và thao tác |
| Coi timeout là chắc chắn chưa nhận | Gửi lại tạo duplicate nếu provider đã xử lý | Xem là ambiguous, tra event hoặc dùng idempotency/dedup |
| Dùng `repeat_interval` làm retry | Delivery failure có thể chờ quá lâu hoặc bị lặp sai mục tiêu | Tách retry delivery khỏi repeat notification |
| Để warning chiếm hết quota | Critical page bị chậm | Queue ưu tiên và rate limit theo severity |
| Không có DLQ/owner | Event thất bại biến mất hoặc nằm chờ vô hạn | DLQ có cảnh báo, owner và quy trình replay |
| Fallback dùng chung provider/network đang lỗi | Đường dự phòng cũng thất bại | Tạo dependency độc lập phù hợp với mức quan trọng |
| Nhầm delivery accepted với acknowledgement | Tưởng người trực đã nhận trong khi page chưa được xác nhận | Theo dõi delivery và ack riêng |

## 18. Nguyên tắc cần ghi nhớ

- Phân biệt delivery retry, repeat notification và no-ack escalation.
- Phân loại lỗi transient, permanent và ambiguous trước khi quyết định retry.
- Dùng exponential backoff, jitter, timeout, retry budget và deadline; không retry vô hạn.
- Tôn trọng `Retry-After` và quota thực tế của từng provider.
- Dùng idempotency key hoặc deduplication ổn định để hạn chế page/incident trùng khi timeout.
- Dùng token bucket, queue có ưu tiên và circuit breaker để bảo vệ provider nhưng vẫn ưu tiên critical.
- Khi hết retry budget, không drop critical âm thầm; chuyển fallback hoặc phát cảnh báo delivery độc lập.
- Dùng DLQ có owner và replay có kiểm soát; không phát lại page đã resolved hoặc hết hạn như sự cố mới.
- Đo delivery accepted, acknowledgement và escalation như các trạng thái riêng.
- Kiểm thử 429, 5xx, timeout, lỗi cấu hình, provider outage, fallback, replay và phục hồi trước khi triển khai.
