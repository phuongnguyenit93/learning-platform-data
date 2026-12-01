# Xử lý webhook trùng, đến muộn và sai thứ tự

Webhook giúp hệ thống cảnh báo gửi sự kiện tới paging provider, chat, ticketing hoặc incident management. Tuy nhiên, mạng có thể timeout sau khi bên nhận đã xử lý xong; nhà cung cấp có thể gửi lại cùng một sự kiện; các lần retry có thể đến muộn; và hai sự kiện của cùng một incident có thể đến không đúng thứ tự phát sinh. Nếu consumer xử lý mọi request như một sự kiện mới, một page có thể tạo nhiều incident, một ticket có thể bị nhân bản hoặc trạng thái resolved cũ có thể ghi đè trạng thái firing mới.

Trong `DEVOPS_ALERTING_STRATEGY`, webhook receiver phải chịu được giao nhận lặp, trễ và không theo thứ tự. Bài học này trình bày cách xác định danh tính sự kiện, xử lý idempotent, xác nhận giao nhận an toàn, áp dụng version/sequence để kiểm soát thứ tự, xử lý late event và replay, cùng cách quan sát và kiểm thử toàn bộ đường truyền.

## 1. Không giả định webhook chỉ được gửi đúng một lần

Nhiều hệ thống webhook sử dụng mô hình giao nhận ít nhất một lần (at-least-once) hoặc retry khi không nhận được phản hồi mà chúng xem là thành công. Điều đó có nghĩa consumer có thể nhận cùng một event nhiều lần.

Một tình huống phổ biến:

1. Nhà cung cấp gửi webhook `incident.created`.
2. Consumer nhận request, tạo incident trong database.
3. Consumer gửi phản hồi HTTP nhưng kết nối bị đứt trước khi nhà cung cấp nhận được response.
4. Nhà cung cấp cho rằng lần gửi thất bại và retry cùng event.
5. Consumer nhận lại event và có nguy cơ tạo incident thứ hai.

Consumer không thể suy ra rằng “request đã được gửi lại” đồng nghĩa “lần trước chưa xử lý”. Ngược lại, một request đến hai lần không nhất thiết đại diện cho hai sự kiện nghiệp vụ khác nhau.

Hãy thiết kế theo giả định:

- Một event có thể được gửi nhiều lần.
- Event có thể đến sau một khoảng trễ đáng kể.
- Event của cùng một incident có thể đến sai thứ tự.
- Sender có thể retry sau timeout dù consumer đã commit dữ liệu.
- Replay thủ công có thể gửi lại event cũ nhiều giờ hoặc nhiều ngày sau.
- Response HTTP và kết quả xử lý nghiệp vụ là hai việc khác nhau.

Một số provider có cơ chế hoặc cam kết riêng về thứ tự, retry window và mã HTTP được retry. Hãy đọc hợp đồng của provider cụ thể; không áp đặt một giả định chung cho mọi webhook.

## 2. Phân biệt event, delivery attempt và notification

Ba khái niệm cần được tách riêng:

- **Event:** sự kiện nghiệp vụ đã xảy ra, chẳng hạn `alert.firing`, `alert.resolved` hoặc `incident.acknowledged`.
- **Delivery attempt:** một lần sender cố gắng chuyển event tới endpoint. Một event có thể có nhiều attempt.
- **Notification:** thông báo con người nhận được qua page, SMS, email hoặc chat. Một event có thể tạo nhiều notification theo chính sách, hoặc nhiều event có thể được gom vào một notification.

Ví dụ một webhook `alert.firing` có thể được gửi ba lần vì hai lần đầu timeout. Đó vẫn là một event với ba delivery attempt. Nếu mỗi attempt đều tạo page mới, consumer đã nhầm lẫn giữa event và lần giao nhận.

Ngược lại, hai event có payload giống nhau không chắc là duplicate. Hai alert khác nhau có thể cùng có `status="firing"`, cùng service và cùng severity nhưng khác fingerprint hoặc khác incident generation. Không deduplicate chỉ bằng cách hash toàn bộ payload hoặc so sánh nội dung thông báo.

## 3. Thiết kế event envelope có danh tính ổn định

Một event envelope nên có các trường đủ để xác định event và đặt nó vào đúng luồng:

```json
{
  "event_id": "evt_01J9X7K8M2",
  "event_type": "alert.firing",
  "aggregate_id": "incident_checkout_ap-southeast-1_42",
  "aggregate_version": 7,
  "occurred_at": "2026-12-01T10:24:31.842Z",
  "sent_at": "2026-12-01T10:24:32.010Z",
  "schema_version": "1.0",
  "data": {
    "service": "checkout",
    "region": "ap-southeast-1",
    "severity": "critical",
    "fingerprint": "f4b7..."
  }
}
```

Ý nghĩa:

- `event_id`: định danh duy nhất, ổn định qua các lần retry của cùng event.
- `event_type`: loại sự kiện và ý nghĩa chuyển trạng thái.
- `aggregate_id`: đối tượng có thứ tự riêng, ví dụ incident, alert fingerprint hoặc ticket.
- `aggregate_version`: số thứ tự tăng dần trong phạm vi một aggregate nếu sender hỗ trợ.
- `occurred_at`: thời điểm sự kiện thực sự xảy ra theo sender.
- `sent_at`: thời điểm sender phát delivery attempt hoặc event ra ngoài.
- `schema_version`: phiên bản cấu trúc payload.
- `data`: nội dung nghiệp vụ.

Tên trường và cấu trúc trên là mẫu thiết kế, không phải schema bắt buộc của Alertmanager hoặc mọi paging provider. Khi nhận webhook từ provider, hãy ánh xạ payload gốc vào envelope nội bộ mà không làm mất event ID, fingerprint, thời điểm và version do nguồn cung cấp.

Nếu provider không có `event_id`, cần tìm một khóa ổn định theo hợp đồng của họ, chẳng hạn delivery ID, incident ID kết hợp sequence, hoặc alert fingerprint cùng trạng thái/generation. Không dùng thời điểm consumer nhận request làm event ID vì mỗi lần retry sẽ có thời gian nhận khác nhau.

## 4. Xây dựng idempotency key đúng phạm vi

Idempotency có nghĩa xử lý cùng một event nhiều lần vẫn tạo ra một kết quả nghiệp vụ tương đương với xử lý một lần. Khóa idempotency phải nhận diện đúng một event, không gộp nhầm hai event khác nhau.

Ưu tiên theo thứ tự:

1. Event ID bất biến do sender cấp và giữ nguyên qua retry.
2. Delivery/event ID được quy định trong hợp đồng webhook của provider.
3. Khóa tổng hợp từ aggregate ID và sequence/version duy nhất.
4. Khóa nghiệp vụ được thiết kế rõ ràng khi provider không cung cấp ID đáng tin cậy.

Ví dụ khóa tổng hợp:

```text
idempotency_key = provider + event_id
```

Hoặc nếu nguồn có sequence theo incident:

```text
idempotency_key = provider + aggregate_id + aggregate_version
```

Không dùng riêng `alertname + service + status` nếu một incident có thể firing nhiều lần theo các generation khác nhau. Một alert có thể resolved rồi firing trở lại; hai chu kỳ đó cần được phân biệt.

Không dùng hash payload làm khóa mặc định. Payload có thể chứa timestamp gửi, thứ tự thuộc tính JSON hoặc metadata thay đổi giữa retry. Ngược lại, hai event độc lập có thể có nội dung giống hệt nhau. Chỉ dùng payload hash nếu hợp đồng nguồn bảo đảm các trường được hash là bất biến và phân biệt event.

## 5. Lưu idempotency bền vững và xử lý đồng thời

Deduplication chỉ trong bộ nhớ của một process không đủ tin cậy. Khi process restart, chạy nhiều replica hoặc nhận hai retry đồng thời, cả hai request có thể cùng nghĩ rằng event chưa được xử lý.

Một bảng inbox có thể lưu event đã tiếp nhận:

```sql
CREATE TABLE webhook_inbox (
    provider          VARCHAR(80)  NOT NULL,
    event_id          VARCHAR(200) NOT NULL,
    aggregate_id      VARCHAR(200),
    aggregate_version BIGINT,
    event_type        VARCHAR(120) NOT NULL,
    payload_hash      VARCHAR(128) NOT NULL,
    received_at       TIMESTAMP NOT NULL,
    processed_at      TIMESTAMP,
    processing_status VARCHAR(24) NOT NULL,
    PRIMARY KEY (provider, event_id)
);
```

Khóa chính duy nhất giúp hai request đồng thời không cùng đăng ký một event. Quy trình xử lý nên có transaction:

1. Xác thực chữ ký và kiểm tra payload.
2. Bắt đầu transaction.
3. Insert `(provider, event_id)` vào inbox.
4. Nếu khóa đã tồn tại, ghi nhận duplicate delivery và không lặp lại side effect.
5. Nếu insert thành công, ghi event vào queue nội bộ hoặc cập nhật trạng thái nghiệp vụ trong cùng transaction.
6. Commit transaction.
7. Trả response thành công sau khi event đã được lưu bền vững theo hợp đồng của receiver.

Nếu insert trùng khóa nhưng payload hash khác, không nên im lặng coi đó là duplicate bình thường. Đây có thể là lỗi sender tái sử dụng event ID, lỗi mapping hoặc sự cố dữ liệu. Ghi nhận bất thường, giữ bằng chứng và đưa vào luồng điều tra.

## 6. ACK sau khi đã lưu bền vững

HTTP 2xx thường báo cho sender rằng receiver đã chấp nhận request, nhưng ý nghĩa cụ thể phụ thuộc hợp đồng tích hợp. Nếu receiver trả 2xx trước khi lưu event và process crash ngay sau đó, sender có thể không retry nữa trong khi event đã mất.

Một nguyên tắc an toàn là:

- Trả 2xx sau khi event đã được lưu bền vững hoặc được đưa vào durable queue.
- Không giữ request mở trong lúc thực hiện công việc chậm như gửi SMS, tạo nhiều ticket hoặc gọi nhiều dependency.
- Xử lý side effect bất đồng bộ từ inbox/queue và có retry nội bộ.
- Nếu không thể lưu bền vững, trả mã lỗi phù hợp với chính sách retry của provider.

Mã HTTP không có ý nghĩa retry giống nhau ở mọi provider. Nhiều sender retry khi gặp timeout hoặc 5xx; 4xx thường được xem là lỗi không thể retry, nhưng 408, 409, 425 hoặc 429 có thể có quy tắc riêng. Hãy xác nhận tài liệu provider trước khi chọn response code. Nếu trả 429 hoặc 503, kiểm tra provider có tôn trọng `Retry-After` hay không.

Không trả 2xx chỉ vì JSON hợp lệ nếu event chưa được lưu và receiver chưa có cơ chế phục hồi. Cũng không trả 500 cho một duplicate đã được xử lý thành công: điều đó chỉ khiến sender tiếp tục retry vô ích.

## 7. Phân biệt duplicate delivery với duplicate nghiệp vụ

Duplicate delivery là cùng một event được gửi lại. Duplicate nghiệp vụ là hai event khác nhau nhưng cùng yêu cầu một hành động có thể tạo kết quả trùng, ví dụ hai event `incident.created` khác ID nhưng cùng incident key do sender lỗi.

Hai lớp cần được xử lý riêng:

- Inbox idempotency chặn cùng event ID được xử lý nhiều lần.
- Unique constraint hoặc business key ngăn tạo hai incident/ticket cho cùng đối tượng nghiệp vụ.
- Reconciliation phát hiện dữ liệu đã bị nhân bản trước khi chính sách dedup được áp dụng.

Ví dụ, event ID khác nhau nhưng cùng `provider_incident_id` có thể là hai thông báo cập nhật hợp lệ của một incident. Không loại bỏ event thứ hai chỉ vì incident ID giống nhau; hãy cập nhật trạng thái theo version hoặc sequence.

## 8. Xử lý event đến sai thứ tự bằng version hoặc sequence

Thời điểm đến không đảm bảo thứ tự phát sinh. Ví dụ:

1. `alert.firing`, version 10 xảy ra lúc 10:00:00.
2. `alert.resolved`, version 11 xảy ra lúc 10:05:00.
3. Network trì hoãn event version 10; receiver nhận version 11 trước.
4. Event version 10 đến muộn sau đó.

Nếu consumer chỉ áp dụng event cuối cùng vừa nhận, trạng thái có thể bị ghi ngược từ resolved về firing. Hãy so sánh version trong cùng aggregate:

```text
if incoming.version <= stored.version:
    mark as stale_or_duplicate
    do not overwrite current state
else:
    apply transition
    stored.version = incoming.version
```

Quy tắc này giả định version tăng đơn điệu và không bị tái sử dụng trong cùng aggregate. Nếu version bị nhảy, ví dụ stored là 10 và incoming là 13, có thể đã thiếu event 11 và 12. Consumer cần quyết định có thể áp dụng snapshot version 13 ngay hay phải chờ/reconcile để khôi phục các chuyển đổi còn thiếu.

Nếu provider không cung cấp sequence/version, có thể dùng timestamp nguồn kết hợp quy tắc chuyển trạng thái, nhưng timestamp không phải khóa thứ tự hoàn hảo. Đồng hồ sender có thể lệch, độ phân giải timestamp có thể thấp và hai event có thể cùng timestamp. Khi có thể, hãy yêu cầu provider cung cấp sequence hoặc lấy trạng thái hiện tại qua API nguồn.

## 9. Không dùng timestamp nhận làm thứ tự nghiệp vụ

Consumer thường có ít nhất ba mốc thời gian:

- `occurred_at`: thời điểm event phát sinh tại nguồn.
- `sent_at`: thời điểm sender phát event hoặc attempt.
- `received_at`: thời điểm receiver nhận request.

`received_at` hữu ích để đo network delay và processing lag, nhưng không phản ánh thứ tự phát sinh. Event cũ có thể được retry sau event mới nên nhận muộn hơn. `occurred_at` có ích cho timeline nhưng vẫn có thể sai do clock skew.

Hãy lưu các mốc riêng biệt và ghi rõ timezone/offset. Không ghi đè `occurred_at` bằng thời điểm nhận request. Khi hiển thị timeline incident, có thể sắp xếp theo sequence nếu nguồn có sequence đáng tin cậy; dùng timestamp để trình bày và điều tra, đồng thời giữ metadata về nguồn thời gian.

## 10. Xây dựng state machine chống chuyển trạng thái ngược

Với alert/incident, không phải event nào đến cũng được phép ghi đè trạng thái hiện tại. Hãy mô hình hóa trạng thái và các chuyển đổi hợp lệ.

Ví dụ state machine đơn giản:

```text
                 +-----------+
                 |  FIRING   |
                 +-----------+
                   |       ^
          resolved |       | new generation fires
                   v       |
                 +-----------+
                 | RESOLVED  |
                 +-----------+
```

Trong thực tế, một alert có thể resolved rồi firing lại. Vì vậy, cần có generation/incident ID hoặc một sequence mới để phân biệt chu kỳ mới. Event `resolved` cũ đến muộn không được đóng generation mới.

Một mô hình dữ liệu có thể giữ:

- `fingerprint`: danh tính alert ổn định theo label set.
- `generation_id`: một chu kỳ firing/resolved cụ thể.
- `version`: thứ tự event trong generation hoặc aggregate.
- `state`: pending, firing, resolved hoặc trạng thái incident riêng.
- `last_event_id`: event cuối đã áp dụng.
- `last_occurred_at`: thời điểm event nguồn cuối đã áp dụng.

Không gộp trạng thái alert với trạng thái incident. Alert có thể resolved trong khi incident vẫn mở để theo dõi hậu kiểm. Ngược lại, incident có thể được đóng theo quyết định của người điều phối dù một alert phụ chưa được xử lý do dữ liệu telemetry lỗi; trường hợp này cần chính sách rõ ràng và audit trail.

## 11. Xử lý event đến muộn

Một event đến muộn không nhất thiết là vô ích. Nó có thể bổ sung timeline, chứng minh sự cố bắt đầu sớm hơn hoặc cho biết một thành viên đã phục hồi trước khi receiver biết điều đó.

Hãy phân loại:

- **Late nhưng mới:** event có version cao hơn trạng thái hiện tại, chỉ đến muộn do network/retry. Có thể áp dụng nếu chuyển trạng thái còn hợp lệ.
- **Stale:** event có version thấp hơn hoặc bằng version đã áp dụng. Lưu dấu vết nhưng không ghi đè state mới.
- **Out-of-order có khoảng trống:** version mới hơn nhưng thiếu một hoặc nhiều version ở giữa. Buffer trong thời gian ngắn hoặc lấy snapshot từ nguồn.
- **Quá hạn replay:** event cũ được gửi lại sau khi dedup record đã hết retention. Cần kiểm tra business key và trạng thái hiện tại trước side effect.
- **Event không thể áp dụng:** aggregate đã bị xóa, đóng hoặc chuyển sang generation mới. Lưu audit và đưa vào reconciliation/dead-letter theo chính sách.

Không bỏ mọi event đến muộn chỉ dựa trên tuổi timestamp. Một event cũ có thể là bằng chứng cần thiết cho audit hoặc post-incident review. Tách việc lưu lịch sử khỏi việc thay đổi trạng thái hiện tại.

## 12. Buffer và xử lý theo từng aggregate

Nếu thứ tự event quan trọng, hãy xử lý tuần tự trong phạm vi một aggregate, ví dụ một incident ID hoặc alert fingerprint/generation. Có thể dùng partition key của queue là `aggregate_id` để các event cùng aggregate vào cùng partition và được xử lý theo thứ tự enqueue.

Tuy nhiên, partition chỉ giữ thứ tự enqueue tại queue; nếu sender đã gửi event sai thứ tự thì queue không thể tự khôi phục thứ tự nguồn. Consumer vẫn cần version/sequence để phát hiện stale event và khoảng trống.

Khi nhận version 13 trong khi stored version là 10:

1. Ghi event 13 vào inbox.
2. Đánh dấu aggregate có version gap.
3. Nếu chính sách yêu cầu thứ tự tuyệt đối, giữ event trong buffer chờ version 11 và 12 trong một khoảng giới hạn.
4. Nếu hết thời gian chờ, gọi API nguồn lấy snapshot mới hoặc replay event còn thiếu.
5. Áp dụng snapshot/version 13 theo quy tắc nhất quán.
6. Ghi nhận gap đã được reconcile và tiếp tục xử lý.

Không buffer vô thời hạn. Cần timeout, giới hạn dung lượng và dead-letter/reconciliation path để một event thiếu không chặn toàn bộ aggregate mãi mãi.

## 13. Retry, backoff và dead-letter queue

Retry giúp phục hồi lỗi tạm thời nhưng cũng có thể tạo burst hoặc kéo dài độ trễ. Receiver và sender cần phối hợp chính sách:

- Retry lỗi tạm thời như timeout, lỗi kết nối và một số 5xx.
- Dùng exponential backoff với jitter để tránh nhiều retry cùng lúc.
- Giới hạn số lần retry hoặc thời gian retry theo hợp đồng.
- Tôn trọng `Retry-After` nếu provider hỗ trợ.
- Không retry vô hạn lỗi schema hoặc chữ ký không hợp lệ.
- Đưa event không xử lý được vào dead-letter queue (DLQ) kèm nguyên nhân và metadata.
- Có quy trình replay DLQ sau khi sửa lỗi, với idempotency vẫn được bật.

Ví dụ lịch backoff minh họa: 1 giây, 2 giây, 4 giây, 8 giây, 16 giây, cộng jitter ngẫu nhiên và giới hạn tối đa. Đây không phải lịch bắt buộc; sender/provider có thể dùng thuật toán khác. Không tự retry trong receiver rồi đồng thời yêu cầu sender retry nếu chưa có cơ chế phối hợp, vì có thể nhân số lần thực thi.

## 14. Replay an toàn và giữ deduplication record

Replay hữu ích khi consumer bị lỗi hoặc cần khôi phục event đã vào DLQ. Tuy nhiên, replay có thể diễn ra sau thời gian dedup record ban đầu bị xóa.

Hãy xác định retention của inbox/dedup record dựa trên:

- Retry window tối đa của provider.
- Khoảng thời gian operator có thể replay event.
- Yêu cầu audit và thời gian lưu incident.
- Khả năng một event cũ tạo side effect không thể đảo ngược.

Nếu phải xóa inbox record sau một thời hạn, vẫn cần business-level idempotency hoặc kiểm tra trạng thái trước khi tạo side effect. Có thể lưu tombstone nhỏ hơn cho event ID đã xử lý lâu dài nếu chi phí cho phép.

Replay cần có actor, lý do, event range, môi trường và kết quả. Tránh replay trực tiếp vào production từ một file tùy ý mà không xác minh chữ ký/nguồn và không giới hạn phạm vi.

## 15. Transactional inbox và outbox cho side effect

Nếu xử lý webhook cần cập nhật database rồi gửi tiếp một event hoặc tạo notification, có thể dùng mô hình inbox/outbox:

1. Ghi event vào inbox với unique key.
2. Trong cùng transaction, cập nhật trạng thái nghiệp vụ và ghi một outbox record cho side effect cần phát.
3. Commit transaction.
4. Worker đọc outbox, gửi side effect và đánh dấu đã gửi.
5. Nếu worker crash sau khi gửi nhưng trước khi đánh dấu, lần retry có thể gửi lại; downstream cũng cần idempotency key.

Mô hình này không tạo exactly-once delivery xuyên suốt nhiều hệ thống. Nó tạo khả năng xử lý bền vững và idempotent tại từng ranh giới. Mỗi downstream cần có event ID hoặc idempotency key riêng để ngăn side effect trùng.

## 16. Bảo mật webhook trước khi xử lý

Không xử lý event chỉ vì request tới đúng URL. Trước khi ghi inbox hoặc thực hiện side effect:

- Xác minh chữ ký HMAC hoặc cơ chế xác thực do provider quy định trên raw request body.
- So sánh chữ ký theo cách constant-time nếu thư viện hỗ trợ.
- Kiểm tra timestamp ký và giới hạn replay window theo hợp đồng.
- Dùng TLS và quản lý secret có rotation.
- Kiểm tra content type, kích thước body, schema và version.
- Áp dụng rate limit và giới hạn concurrency.
- Không ghi secret, token hoặc payload nhạy cảm đầy đủ vào log.
- Tách lỗi xác thực khỏi lỗi xử lý tạm thời để không tạo retry vô ích.

Chữ ký hợp lệ chứng minh nguồn gửi theo cơ chế đã thống nhất, nhưng không tự ngăn duplicate hoặc event cũ được replay hợp lệ. Idempotency và kiểm tra freshness/sequence vẫn cần thiết.

## 17. Quan sát duplicate, late event và out-of-order

Receiver cần có metric và log để biết chất lượng giao nhận. Một số chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| `webhook_delivery_attempts_total` | Tổng số request nhận được, phân loại theo provider và kết quả |
| `webhook_duplicate_events_total` | Số event ID đã được xử lý trước đó |
| `webhook_stale_events_total` | Số event có version cũ hơn state hiện tại |
| `webhook_late_events_total` | Số event đến muộn hơn ngưỡng vận hành đã định nghĩa |
| `webhook_version_gap_total` | Số lần phát hiện thiếu sequence/version |
| `webhook_processing_duration_seconds` | Thời gian xử lý event |
| `webhook_ack_failures_total` | Số request không thể được chấp nhận bền vững |
| `webhook_dlq_events` | Số event đang chờ điều tra hoặc replay trong DLQ |

Các metric labels chỉ nên dùng các chiều có cardinality giới hạn như `provider`, `event_type`, `result` và `environment`. Không dùng `event_id`, `aggregate_id` hoặc request ID làm metric label. Những ID đó có thể nằm trong structured log hoặc trace.

Log nên có `event_id`, `aggregate_id`, `aggregate_version`, `delivery_attempt`, `occurred_at`, `received_at`, `processing_status` và correlation ID. Che hoặc loại bỏ dữ liệu nhạy cảm trước khi ghi.

## 18. Kiểm thử các tình huống giao nhận

Bộ kiểm thử cần bao gồm ít nhất:

1. **Duplicate tuần tự:** gửi cùng event ID hai lần; chỉ một side effect nghiệp vụ được tạo.
2. **Duplicate đồng thời:** gửi hai request cùng event ID cùng lúc tới hai replica; unique constraint chỉ cho một lần đăng ký xử lý.
3. **Timeout sau commit:** consumer đã lưu event nhưng response bị mất; retry không tạo incident hoặc ticket thứ hai.
4. **Event đến sai thứ tự:** gửi resolved version 11 trước firing version 10; state cuối không bị ghi ngược.
5. **Event đến muộn hợp lệ:** event version mới đến sau retry delay; state được cập nhật nếu chuyển đổi còn hợp lệ.
6. **Version gap:** nhận version 13 sau version 10; hệ thống buffer hoặc reconcile theo chính sách.
7. **Replay sau retention:** gửi lại event cũ sau khi inbox record hết hạn; business key ngăn side effect trùng.
8. **Payload ID xung đột:** cùng event ID nhưng payload hash khác; hệ thống phát hiện và đưa vào điều tra.
9. **Schema version mới:** payload thêm trường hoặc đổi schema; consumer xử lý tương thích hoặc từ chối có kiểm soát.
10. **Chữ ký sai hoặc timestamp quá cũ:** request bị từ chối và không tạo side effect.
11. **DLQ replay:** sau khi sửa lỗi, event được replay an toàn và có audit trail.
12. **Resolved và firing generation mới:** event resolved cũ không đóng generation mới của cùng fingerprint.

Kiểm thử cả response HTTP, inbox state, business state, outbox, notification thực tế và metric quan sát. Chỉ thấy HTTP 2xx không chứng minh side effect đã xảy ra đúng một lần.

## 19. Quy trình điều tra khi webhook bị trùng hoặc đến sai thứ tự

Khi phát hiện incident/ticket trùng hoặc trạng thái sai:

1. Thu thập event ID, aggregate ID, sequence/version và delivery attempt từ log.
2. So sánh `occurred_at`, `sent_at` và `received_at` để xác định event đến muộn hay sender retry.
3. Kiểm tra inbox unique key và trạng thái xử lý.
4. Xem consumer có commit trước khi trả 2xx không.
5. Kiểm tra worker concurrency, queue partition và transaction boundary.
6. So sánh state hiện tại với version cuối đã áp dụng.
7. Kiểm tra DLQ, replay job và retention của dedup record.
8. Đối chiếu trạng thái nguồn qua API provider nếu có.
9. Reconcile dữ liệu sai, đóng incident/ticket trùng theo quy trình và giữ audit trail.
10. Thêm test tái hiện đúng failure mode trước khi triển khai sửa đổi.

Không xóa event log hoặc inbox record để “làm sạch” dữ liệu trước khi xác định nguyên nhân. Chúng có thể là bằng chứng duy nhất để hiểu retry, thứ tự và side effect đã xảy ra.

## 20. Những lỗi thường gặp

- **Giả định mỗi webhook chỉ tới một lần:** retry sau timeout có thể tạo side effect trùng.
- **Dedup bằng payload hash:** payload có trường biến động hoặc hai event hợp lệ có thể giống nhau.
- **Chỉ lưu event ID trong memory:** restart hoặc nhiều replica làm mất bảo vệ.
- **ACK trước durable write:** sender dừng retry trong khi receiver chưa lưu event.
- **Trả lỗi cho duplicate đã xử lý:** tạo retry storm mà không cải thiện kết quả.
- **Dùng received time làm thứ tự:** event cũ retry có thể tới sau event mới.
- **Không có version/generation:** resolved cũ có thể ghi đè firing mới.
- **Dùng queue partition như bảo đảm ordering tuyệt đối:** partition giữ thứ tự enqueue, không sửa thứ tự nguồn đã sai.
- **Retry vô hạn:** event độc hại hoặc schema sai có thể chiếm tài nguyên; cần giới hạn và DLQ.
- **Replay sau khi dedup record hết hạn:** có thể tạo side effect không thể đảo ngược lần nữa.
- **Coi HTTP 2xx là exactly-once:** response thành công chỉ xác nhận theo hợp đồng receiver, không bảo đảm toàn bộ downstream xử lý đúng một lần.
- **Đưa event ID vào metric label:** tạo cardinality cao; dùng log/trace cho định danh chi tiết.

## 21. Danh sách kiểm tra trước khi phát hành webhook consumer

Với mỗi webhook integration, hãy xác nhận:

- Provider có event ID, delivery ID, retry policy và quy tắc ordering nào?
- Idempotency key có ổn định qua retry và phân biệt được generation không?
- Inbox có unique constraint bền vững và xử lý duplicate đồng thời không?
- Receiver chỉ trả 2xx sau khi event được lưu bền vững theo hợp đồng không?
- Side effect có idempotency hoặc outbox/dedup riêng không?
- Event version/sequence có được kiểm tra trước khi cập nhật state không?
- Late, stale, version gap và replay được xử lý theo chính sách rõ ràng không?
- Timestamp nguồn, thời điểm gửi và thời điểm nhận được lưu riêng không?
- Retention dedup đủ dài cho retry/replay window không?
- Chữ ký, TLS, schema, payload size và replay protection đã được kiểm tra chưa?
- DLQ có owner, cảnh báo và quy trình replay không?
- Duplicate, timeout-after-commit, out-of-order và resolved-generation tests đã chạy chưa?
- Metric/log theo dõi giao nhận có tránh label cardinality cao và dữ liệu nhạy cảm không?

Xử lý webhook trùng, đến muộn và sai thứ tự đòi hỏi consumer coi delivery là không đáng tin cậy về số lần và thời điểm đến. Khi event có danh tính ổn định, inbox được lưu bền vững, side effect idempotent và state transition được bảo vệ bằng version/generation, hệ thống có thể tiếp nhận retry và replay mà không tạo incident trùng hoặc làm lùi trạng thái. Quan sát đầy đủ cùng kiểm thử lỗi mạng và concurrency giúp đường notification đáng tin cậy ngay cả khi các hệ thống trung gian hoạt động không hoàn hảo.
