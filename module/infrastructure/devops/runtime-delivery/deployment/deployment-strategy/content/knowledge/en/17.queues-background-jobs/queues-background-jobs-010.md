# Quay lui consumer mà không làm mất khả năng xử lý thông điệp đã được tạo

## 1. Vì sao rollback consumer khác rollback một API thông thường?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Với hệ thống hàng đợi và tác vụ nền, producer và consumer thường được triển khai độc lập. Một consumer có thể được quay về phiên bản cũ trong khi queue vẫn chứa thông điệp được tạo bởi producer mới.

Đó là khác biệt quan trọng: **rollback binary consumer không đưa message broker trở lại trạng thái trước đó**. Message đã publish vẫn có thể nằm trong queue, log hoặc dead-letter queue; message đang được xử lý có thể chưa ack/commit; offset đã commit có thể không được tự động quay lại. Nếu consumer N không hiểu payload hoặc semantics do producer N+1 tạo ra, rollback consumer có thể khiến backlog không xử lý được, message bị retry liên tục hoặc bị loại bỏ sai cách.

Ví dụ, producer N+1 thêm enum `AWAITING_PAYMENT` vào event `OrderUpdated`. Consumer N chỉ biết `PENDING`, `PAID`, `FAILED`. Khi consumer N+1 gặp lỗi và nhóm rollback về N, các message mới vẫn còn trong queue. Consumer N có thể crash khi deserialize, đưa message vào DLQ hoặc xử lý sai trạng thái. Dừng consumer mới và khởi động consumer cũ không giải quyết được vấn đề tương thích của message đã được tạo.

Sau bài học, bạn có thể:

- Phân biệt rollback code consumer với rollback trạng thái message và tiến độ xử lý.
- Lập ma trận tương thích producer/consumer cho message đã tồn tại trong queue.
- Bảo toàn message, offset/ack, ordering và trạng thái xử lý khi dừng hoặc thay consumer.
- Thiết kế consumer tương thích ngược, idempotent và có khả năng replay.
- Xây dựng quy trình rollback, pause, retry, DLQ và phục hồi backlog an toàn.
- Kiểm thử kịch bản consumer N xử lý message do producer N+1 đã tạo.

## 2. Ba trạng thái độc lập cần bảo vệ

Khi rollback consumer, hãy xem hệ thống có ba phần trạng thái khác nhau:

1. **Phiên bản code:** consumer đang chạy binary N hay N+1, cấu hình nào được bật và worker nào đang nhận message.
2. **Trạng thái broker:** message đang chờ, message đang được giao/in-flight, ack/commit, retry, offset, partition assignment và DLQ.
3. **Trạng thái nghiệp vụ:** database đã được cập nhật hay chưa, side effect đã gọi hay chưa, event đã phát tiếp hay chưa, idempotency record đã lưu hay chưa.

Rollback code chỉ thay đổi phần thứ nhất. Broker và database không tự quay về. Vì vậy, trước khi chuyển consumer về N, cần xác định message nào đã được tạo bởi N+1, message nào đang xử lý và side effect nào đã xảy ra.

```mermaid
flowchart TD
    P[Producer N / N+1] -->|Publish| B[(Broker / Queue / Log)]
    B -->|Deliver| C[Consumer N+1]
    C -->|Commit / Ack| B
    C -->|Write / side effect| D[(Database / external service)]
    R[Rollback code về N] --> C2[Consumer N]
    B -->|Message đã tồn tại vẫn còn| C2
    C2 -->|Phải hiểu schema và semantics| D
```

Một rollback an toàn phải bảo đảm message không bị mất, không bị xác nhận trước khi xử lý bền vững và vẫn có consumer hiểu được message. Đồng thời, xử lý lại message không được tạo side effect trùng ngoài semantics nghiệp vụ.

## 3. Phân biệt delivery, acknowledgment và processing progress

Các broker có cơ chế khác nhau, nhưng cần hiểu những khái niệm chung.

- **Ready/pending:** message đã được publish nhưng chưa được consumer xử lý.
- **In-flight/unacked:** broker đã giao message cho consumer nhưng chưa nhận acknowledgment cuối cùng.
- **Ack:** consumer xác nhận message đã được xử lý theo semantics của broker.
- **Offset/commit:** trong log broker như Kafka, consumer lưu vị trí đã xử lý; offset là tiến độ đọc, không phải bản thân message.
- **Retry:** message được giao lại sau lỗi hoặc theo chính sách retry.
- **Dead-letter queue (DLQ):** nơi giữ message không thể xử lý theo chính sách sau một số lần thử hoặc điều kiện nhất định.
- **Replay:** xử lý lại message từ queue, log, archive hoặc DLQ.

Không nên dùng từ “ack” và “commit offset” như thể mọi broker có cùng semantics. RabbitMQ thường dùng acknowledgment cho từng delivery; Kafka quản lý tiến độ bằng offset theo partition. Một số queue managed có visibility timeout hoặc receipt handle. Runbook phải theo đúng broker và client library đang dùng.

### 3.1. Ack/commit quá sớm có thể làm mất khả năng xử lý

Nếu consumer xác nhận message trước khi ghi database hoặc hoàn tất side effect bền vững, process có thể crash sau ack nhưng trước khi xử lý xong. Broker coi message đã hoàn tất và không giao lại; nghiệp vụ bị mất.

Với cơ chế at-least-once, thường nên xác nhận sau khi xử lý thành công và ghi trạng thái bền vững. Nhưng nếu crash sau khi ghi DB mà trước ack/commit, message có thể được giao lại. Vì vậy, consumer phải idempotent hoặc dùng inbox/deduplication để tránh xử lý trùng.

### 3.2. Commit offset quá muộn cũng có hệ quả

Nếu consumer xử lý xong nhưng không commit offset/ack, message có thể được giao lại sau restart hoặc rebalance. Đây là hành vi bình thường của at-least-once; cần thiết kế side effect chịu được duplicate.

### 3.3. Không commit bỏ qua message chỉ để giảm backlog

Khi N không hiểu message mới, commit/ack để bỏ qua message có thể làm mất sự kiện nghiệp vụ. Nếu cần cách ly, hãy pause partition/queue, retry có giới hạn, chuyển message sang vùng parking/DLQ có lưu payload và metadata theo chính sách, hoặc triển khai compatibility consumer. Chỉ bỏ message khi có quyết định nghiệp vụ rõ, bằng chứng và audit.

## 4. Tương thích message qua thời gian tồn tại của queue

Consumer có thể nhận message cũ hơn nhiều so với phiên bản producer hiện tại. Queue retention, retry delay, DLQ retention, archive và replay khiến contract phải tồn tại lâu hơn thời gian rollout.

| Nguồn message | Có thể xuất hiện khi nào? | Điều consumer rollback cần hỗ trợ |
| --- | --- | --- |
| Producer N trước rollout | Còn trong queue hoặc retry | Đọc schema cũ và giá trị legacy |
| Producer N+1 trong Canary | Đã được tạo trước khi rollback | N đọc được message mới hoặc có adapter/consumer tương thích |
| Consumer N+1 retry | Có thể quay lại sau rollback | Xử lý message đã thử một phần và tránh side effect trùng |
| DLQ từ trước release | Có thể được replay sau nhiều ngày | Đọc các schema lịch sử vẫn được hỗ trợ |
| Scheduled/delayed message | Chỉ đến hạn sau khi rollback | Tương thích với payload và version tại thời điểm publish |
| Event archive/replay | Có thể được phát lại theo yêu cầu điều tra | Consumer hoặc upcaster hiểu các schema version được lưu |

Một nguyên tắc hữu ích là: **consumer mới nên đọc được message cũ; message mới chỉ được phát khi mọi consumer có thể nhận nó đã hiểu format và semantics mới**. Nếu muốn rollback consumer về N, N phải hiểu mọi message N+1 có thể đã phát trong cửa sổ rollback, hoặc hệ thống phải có cơ chế giữ/chuyển đổi message mới.

## 5. Thiết kế event schema để consumer cũ không bị bất ngờ

### 5.1. Ưu tiên thay đổi bổ sung

Các thay đổi thường dễ tương thích hơn:

- Thêm field optional có default rõ ràng.
- Thêm metadata không làm thay đổi ý nghĩa field hiện có.
- Giữ nguyên event type và semantics cũ trong giai đoạn overlap.
- Dùng event version mới hoặc topic mới khi semantics thay đổi lớn.
- Cho consumer bỏ qua field không biết nếu field đó không ảnh hưởng quyết định nghiệp vụ.

Các thay đổi dễ phá consumer cũ:

- Đổi tên/xóa field đang được đọc.
- Đổi type hoặc đơn vị của field.
- Thêm enum value mà consumer cũ không có fallback.
- Đổi ý nghĩa của event nhưng giữ nguyên event type.
- Đổi partition key hoặc ordering semantics.
- Đánh dấu field optional thành bắt buộc khi producer cũ chưa gửi.

Thêm field không tự động an toàn. Nếu field mới làm thay đổi cách tính số tiền, quyền hoặc trạng thái, consumer cũ bỏ qua field có thể xử lý sai. Cần phân loại field theo mức độ ảnh hưởng.

### 5.2. Ví dụ event có field bổ sung

Event N:

```json
{
  "event_type": "OrderUpdated",
  "schema_version": 1,
  "event_id": "evt-1001",
  "order_id": "ORD-1001",
  "status": "PENDING"
}
```

Event N+1 thêm field optional:

```json
{
  "event_type": "OrderUpdated",
  "schema_version": 2,
  "event_id": "evt-1002",
  "order_id": "ORD-1001",
  "status": "PENDING",
  "delivery_window": null
}
```

Nếu consumer N bỏ qua field `delivery_window` và status semantics không đổi, message mới có thể vẫn được xử lý. Nhưng phải kiểm tra parser thực tế: một số consumer dùng schema strict và reject unknown field.

### 5.3. Enum mới cần kế hoạch riêng

Nếu N+1 thêm `AWAITING_PAYMENT`, consumer N có thể:

- Từ chối message vì enum không hợp lệ.
- Rơi vào nhánh mặc định sai.
- Gán trạng thái không đúng hoặc bỏ qua giao dịch.
- Retry liên tục và làm nghẽn partition/queue.

Giải pháp:

1. Nâng cấp consumer để hiểu enum mới trước khi producer phát giá trị đó.
2. Giữ producer phát giá trị cũ tương thích trong thời gian overlap.
3. Dùng event type/version hoặc topic riêng nếu semantics không thể tương thích.
4. Chuyển message qua adapter/upcaster có kiểm thử nếu cần hỗ trợ consumer cũ.

Không ánh xạ enum lạ về `FAILED`, `PENDING` hoặc giá trị mặc định khác nếu không có quy tắc nghiệp vụ. Fallback sai có thể làm sai trạng thái tiền hoặc đơn hàng.

## 6. Ma trận producer/consumer trước khi cho phép rollback

Giả sử producer và consumer có N/N+1. Lập ma trận cho các tổ hợp có thể tồn tại:

| Producer | Consumer | Yêu cầu |
| --- | --- | --- |
| N | N | Hành vi hiện tại đạt |
| N | N+1 | Consumer mới đọc được message cũ |
| N+1 | N | Consumer cũ đọc được message mới, hoặc producer chưa phát format/semantics mới |
| N+1 | N+1 | Hành vi mới đạt và xử lý đúng nghiệp vụ |

Nếu N+1 đã publish message mới, rollback consumer về N chỉ an toàn khi ô N+1 → N đạt hoặc có cơ chế thay thế được kiểm chứng. Không thể xóa message khỏi broker chỉ vì consumer mới gặp lỗi.

### 6.1. Mở rộng ma trận theo vòng đời message

Thêm các tình huống:

| Trạng thái message | Consumer N | Consumer N+1 | Kiểm tra |
| --- | --- | --- | --- |
| Message chưa được giao | Có đọc được không? | Có đọc được không? | Deserialize và validation |
| Message đang in-flight | Có tiếp tục sau restart không? | Có thể hoàn tất trước shutdown không? | Ack/commit và graceful shutdown |
| Message đã retry | Có xử lý được attempt metadata không? | Có giữ idempotency không? | Retry count, backoff, deduplication |
| Message trong DLQ | Có thể đọc/replay không? | Có thể đọc/replay không? | Schema lịch sử và replay policy |
| Message đã được xử lý nhưng chưa commit | Có chịu được redelivery không? | Có chịu được redelivery không? | Idempotent side effect |

## 7. Dừng consumer an toàn trước khi rollback

Không nên kill process ngay khi nó đang xử lý message, trừ khi sự cố yêu cầu dừng khẩn cấp và hệ thống có thể phục hồi trạng thái in-flight. Dùng graceful shutdown để giới hạn rủi ro.

Trình tự tham khảo:

1. Ngừng nhận message mới hoặc pause consumer/partition.
2. Ngừng poll/fetch thêm message và dừng tăng concurrency.
3. Chờ các handler đang chạy hoàn tất trong thời gian drain đã cấu hình.
4. Với handler hoàn tất, ghi side effect bền vững rồi ack/commit theo semantics broker.
5. Với handler chưa hoàn tất, không ack/commit; để broker giao lại hoặc đưa vào trạng thái retry theo policy.
6. Đóng connection/session và xác nhận consumer group/queue không còn instance cũ nhận message.
7. Kiểm tra in-flight/unacked, lag, offset và trạng thái transaction trước khi deploy binary N.

Nếu drain timeout, dừng process có kiểm soát. Các message chưa được xác nhận cần được giao lại theo cơ chế broker. Tuy nhiên, phải kiểm tra side effect đã xảy ra trước crash; nếu DB commit xong nhưng ack chưa thực hiện, redelivery có thể tạo duplicate nếu không có idempotency.

### 7.1. Không scale consumer về 0 một cách mù quáng

Scale về 0 có thể hữu ích để pause xử lý, nhưng cần biết broker giữ message thế nào, visibility timeout ra sao và có consumer khác đang nhận cùng queue/partition không. Nếu scale toàn bộ consumer trong khi queue có SLA xử lý, backlog sẽ tăng. Đặt giới hạn thời gian pause và theo dõi tuổi message cũ nhất.

### 7.2. Tránh hai phiên bản tranh cùng một message

Nếu N và N+1 cùng chạy trong một consumer group/queue, broker có thể phân phối message cho cả hai phiên bản. Chỉ làm vậy khi cả hai tương thích và có thể xử lý cùng semantics. Nếu cần kiểm soát, dùng consumer group/queue riêng hoặc routing theo version, nhưng phải tránh cùng một event bị xử lý hai lần không có chủ đích.

## 8. Bảo toàn offset, acknowledgment và trạng thái in-flight

### 8.1. Với Kafka hoặc broker dựa trên log/offset

Consumer group lưu offset theo partition. Khi rollback binary trong cùng group, thông thường cần giữ nguyên group ID và offset đã commit để consumer N tiếp tục từ tiến độ đã lưu. Không reset offset chỉ để “bắt đầu lại” nếu chưa có kế hoạch replay và idempotency.

Các điểm cần kiểm tra:

- Offset đã commit có phản ánh message đã xử lý bền vững không?
- Auto-commit có thể commit trước khi handler hoàn tất không?
- Consumer shutdown có commit offset cuối đúng thời điểm không?
- Rebalance có thể giao lại record đang xử lý không?
- Consumer N có hiểu record schema mới ở các offset sau điểm commit không?
- Có cần pause partition cụ thể để tránh một partition poison message chặn toàn nhóm không?

Nếu commit offset trước khi ghi DB, crash có thể làm mất xử lý. Nếu ghi DB rồi crash trước commit, record có thể được xử lý lại. Cần idempotency/inbox hoặc transaction phù hợp với kiến trúc để xử lý cửa sổ này.

### 8.2. Với RabbitMQ hoặc broker dùng acknowledgment

Consumer thường ack từng delivery sau khi xử lý thành công. Khi channel/connection đóng mà delivery chưa ack, broker có thể requeue và giao lại. Cần kiểm tra:

- Ack có được gửi sau khi side effect bền vững không?
- Consumer có dùng manual ack hay auto-ack?
- Prefetch có giới hạn số message in-flight không?
- Nack/requeue có thể tạo vòng lặp nóng không?
- DLX/DLQ và retry queue có giữ message cùng metadata cần thiết không?

Auto-ack có thể khiến broker coi message hoàn tất ngay khi giao, trước khi ứng dụng xử lý xong. Với công việc cần độ tin cậy, cân nhắc manual acknowledgment và idempotency.

### 8.3. Với queue managed có visibility timeout

Một số dịch vụ giao message trong một visibility window. Nếu consumer không delete/ack trước timeout, message có thể xuất hiện lại. Thời gian xử lý dài hơn visibility timeout có thể tạo concurrent duplicate. Cần gia hạn visibility phù hợp hoặc chia nhỏ tác vụ, đồng thời bảo vệ side effect bằng idempotency.

Các cơ chế broker khác nhau; không sao chép nguyên một runbook offset/ack từ Kafka sang RabbitMQ hoặc queue managed. Hãy ghi rõ semantics của broker đang sử dụng.

## 9. Idempotency và chống xử lý trùng

Rollback và restart làm tăng khả năng redelivery. Consumer cần bảo đảm xử lý lại cùng một message không tạo thêm giao dịch hoặc thay đổi trạng thái sai.

Các cách thường dùng:

- Mỗi message có `event_id` ổn định.
- Lưu inbox/deduplication record trong cùng transaction với cập nhật nghiệp vụ.
- Dùng unique constraint trên `(consumer_name, event_id)` hoặc khóa nghiệp vụ tương đương.
- External API nhận idempotency key nếu provider hỗ trợ.
- Dùng state transition có điều kiện, ví dụ chỉ chuyển từ `PENDING` sang `PAID` một lần.
- Với side effect ngoài DB, dùng outbox/saga/compensation và reconciliation.

Ví dụ transaction khái niệm:

```sql
BEGIN;

INSERT INTO consumer_inbox (consumer_name, event_id, processed_at)
VALUES ('billing-worker', 'evt-1002', CURRENT_TIMESTAMP)
ON CONFLICT (consumer_name, event_id) DO NOTHING;

-- Chỉ áp dụng cập nhật nghiệp vụ nếu inbox insert vừa tạo một record mới.
-- Cách kiểm tra row count / RETURNING phụ thuộc database và driver.

COMMIT;
```

Đoạn SQL là minh họa. Trong triển khai thực tế, phải kiểm tra kết quả insert trong cùng transaction trước khi thực hiện side effect; nếu event đã tồn tại thì bỏ qua cập nhật trùng. Không thực hiện payment/email bên ngoài transaction rồi mới ghi inbox, vì crash giữa hai bước có thể tạo duplicate.

Idempotency không có nghĩa có thể bỏ qua ordering. Hai event khác nhau cho cùng order vẫn cần được áp dụng theo đúng thứ tự hoặc theo version/state transition.

## 10. Ordering, partition và consumer group

Một số nghiệp vụ yêu cầu message theo cùng aggregate được xử lý đúng thứ tự, ví dụ `OrderCreated` trước `PaymentCaptured`, rồi mới `OrderShipped`.

Khi rollback:

- Giữ partition key hoặc routing key phù hợp với aggregate.
- Không chuyển message đang chờ sang queue khác làm thay đổi thứ tự mà không có kế hoạch.
- Xử lý in-flight message trước khi đổi consumer assignment.
- Không chạy hai consumer group cùng thực hiện side effect trên cùng event trừ khi đó là subscriber độc lập có chủ đích.
- Nếu có message lỗi, cân nhắc pause partition hoặc parking lot để các partition khác tiếp tục, nhưng không làm mất thứ tự của aggregate liên quan.

Kafka đảm bảo thứ tự trong một partition, không bảo đảm thứ tự toàn topic. RabbitMQ queue giữ thứ tự giao theo cơ chế queue nhưng retry/requeue, nhiều consumer và priority có thể làm thay đổi thứ tự xử lý thực tế. Các broker managed cũng có giới hạn ordering riêng. Cần xác minh đúng semantics trước khi chọn cách retry.

## 11. Retry, backoff, DLQ và parking lot

Không phải lỗi nào cũng nên retry vô hạn. Một lỗi schema không tương thích thường không tự hết khi thử lại cùng binary N. Retry nóng có thể làm tăng tải và chặn các message hợp lệ phía sau.

Phân loại lỗi:

| Loại lỗi | Ví dụ | Hành động thường phù hợp |
| --- | --- | --- |
| Transient | Timeout DB, network reset, rate limit | Retry có backoff/jitter, giới hạn attempt |
| Permanent data | Field bắt buộc thiếu, payload sai format | Cách ly, DLQ/parking lot, điều tra producer hoặc adapter |
| Version incompatibility | Enum/schema mới consumer N không hiểu | Pause/route tới consumer tương thích; không retry nóng bằng N |
| Business rejection | Trạng thái không cho phép chuyển tiếp | Ghi nhận kết quả nghiệp vụ theo policy; không retry vô hạn |
| Poison message | Một record luôn crash handler | Cách ly message, giữ metadata, tránh chặn cả queue |

### 11.1. DLQ phải giữ đủ khả năng replay

Một DLQ hữu ích cần giữ:

- Payload gốc hoặc tham chiếu payload an toàn.
- Event ID, schema version, event type và partition/key.
- Thời điểm tạo, lần nhận, số lần retry và lỗi cuối.
- Consumer version, build ID và trace/correlation ID.
- Metadata nguồn, topic/queue và offset/sequence nếu có.
- Lý do chuyển DLQ và trạng thái điều tra.

DLQ cũng cần retention, access control, encryption và giới hạn kích thước. Không ghi dữ liệu nhạy cảm vào log mở chỉ để debug.

### 11.2. Replay có kiểm soát

Trước replay:

1. Xác định consumer version có thể hiểu schema và semantics của message.
2. Kiểm tra message đã tạo side effect một phần hay chưa.
3. Dùng idempotency key hoặc trạng thái xử lý để tránh duplicate.
4. Chọn phạm vi message, tốc độ replay và thứ tự.
5. Ghi nhận số message thành công, lỗi và còn lại.
6. Đảm bảo replay không gửi payment/email/webhook production ngoài ý muốn.

Không replay toàn bộ DLQ vào queue chính ngay khi deploy xong binary mới. Hãy thử trên tập nhỏ, xác minh invariant rồi tăng dần tốc độ.

## 12. Chiến lược rollback consumer an toàn

Chọn chiến lược theo nguyên nhân lỗi và mức tương thích của message đã được tạo.

### 12.1. Rollback binary, giữ nguyên broker state

Áp dụng khi N tương thích với mọi message còn trong queue và các side effect đã được bảo vệ. Dừng N+1 graceful, giữ group/queue identity và offset/ack state, deploy N, sau đó quan sát redelivery và backlog.

### 12.2. Rollback code nhưng giữ compatibility adapter

Nếu N không đọc trực tiếp schema N+1, có thể dùng adapter/upcaster chuyển payload mới về representation mà N hiểu. Adapter phải bảo toàn semantics, không chỉ đổi tên field. Test cả trường hợp field thiếu, enum mới và dữ liệu không thể chuyển đổi. Adapter có thể chạy ở ingress của consumer hoặc một bước transform trước queue, tùy kiến trúc.

### 12.3. Pause message mới và giữ backlog

Nếu producer N+1 đã phát message mà N không hiểu, pause consumer hoặc route message mới sang queue/version riêng. Giữ message bền vững và tiếp tục xử lý các message cũ tương thích nếu có thể tách an toàn. Sau đó deploy compatibility consumer hoặc sửa producer. Cần giới hạn thời gian pause, theo dõi retention và tuổi message.

### 12.4. Roll forward consumer thay vì rollback

Nếu N+1 đã tạo nhiều message không tương thích và N không thể xử lý an toàn, có thể giữ broker state, sửa N+1 thành bản hotfix tương thích rồi tiếp tục xử lý. Đây thường an toàn hơn việc đưa consumer cũ vào vòng crash/retry. Quyết định phụ thuộc khả năng khắc phục và mức độ nghiêm trọng của lỗi.

### 12.5. Tách topic/queue theo schema version

Với thay đổi semantics lớn, dùng topic/queue version mới hoặc event type mới. Consumer N tiếp tục đọc queue cũ; consumer tương thích đọc queue mới. Một bridge/adapter có thể chuyển đổi nếu cần. Cần xác định routing, ordering, deduplication và thời điểm ngừng queue cũ.

Không có chiến lược nào phù hợp mọi tình huống. Điều bắt buộc là không ack bỏ message chưa xử lý, không làm mất offset/progress ngoài kế hoạch và không để consumer không tương thích nhận message mới liên tục.

## 13. Runbook rollback consumer theo từng bước

Một runbook tham khảo:

1. **Kích hoạt incident/release hold:** dừng tăng producer/consumer rollout và thông báo owner.
2. **Đánh giá phạm vi:** xác định topic/queue, producer version, consumer version, schema version, partition và thời điểm message đầu tiên bị ảnh hưởng.
3. **Bảo toàn message:** không purge queue, không ack bỏ qua, không reset offset tùy tiện; lưu metadata và trạng thái broker.
4. **Ngừng nhận thêm message không tương thích:** pause producer emission, route sang versioned topic hoặc pause consumer tùy nguyên nhân.
5. **Drain consumer N+1:** dừng poll, chờ handler hoàn tất, ack/commit đúng semantics; message chưa hoàn tất để broker giao lại.
6. **Kiểm tra nghiệp vụ:** đối chiếu event đã xử lý, inbox/dedup record, DB transaction và side effect ngoài.
7. **Đánh giá N có tương thích không:** chạy compatibility test trên mẫu message thực đã được bảo vệ.
8. **Chọn rollback hoặc hotfix:** rollback N nếu tương thích; nếu không, dùng adapter/consumer compatibility hoặc roll forward.
9. **Khởi động với concurrency thấp:** xác nhận message được parse và xử lý đúng trước khi tăng worker.
10. **Theo dõi backlog và lỗi:** queue depth, oldest message age, lag, retry, DLQ, processing rate và business invariant.
11. **Replay/catch up:** xử lý message đã cách ly theo batch, có idempotency và kiểm soát ordering.
12. **Đóng incident:** lưu root cause, message schema, version matrix và hành động ngăn tái diễn.

### 13.1. Những việc không được làm khi chưa đánh giá

- Purge queue hoặc xóa DLQ để giảm backlog.
- Reset offset về đầu hoặc nhảy offset qua message lỗi.
- Bật auto-ack để consumer không bị kẹt.
- Requeue liên tục một poison message mà không có backoff.
- Chạy consumer N và N+1 đồng thời trên cùng side effect mà không có ownership/idempotency.
- Replay toàn bộ message vào production mà không kiểm tra duplicate và schema.

## 14. Ví dụ rollout trên Kubernetes

Giả sử `billing-worker` chạy N+1 với 4 replica, consume topic `order-events`. Khi phát hiện lỗi, nhóm muốn quay về image N.

Trước tiên, xác nhận context và trạng thái workload:

```bash
kubectl config current-context
kubectl -n billing get deployment billing-worker -o wide
kubectl -n billing get pods -l app=billing-worker -L version -o wide
kubectl -n billing rollout history deployment/billing-worker
```

Quy trình shutdown phụ thuộc cách worker được viết. Ứng dụng nên xử lý SIGTERM để ngừng poll, drain handler, commit/ack các message hoàn tất và đóng client broker. Kubernetes `terminationGracePeriodSeconds` cần đủ thời gian cho drain; nếu quá ngắn, Pod bị kill trước khi xử lý xong.

Ví dụ fragment cấu hình:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-worker
  namespace: billing
spec:
  replicas: 4
  selector:
    matchLabels:
      app: billing-worker
  template:
    metadata:
      labels:
        app: billing-worker
        version: n-plus-1
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: worker
          image: registry.example.com/billing-worker@sha256:REPLACE_WITH_IMMUTABLE_DIGEST
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 10"]
```

Đây chỉ là fragment minh họa. `preStop` sleep không tự drain message và không thay thế shutdown handler trong ứng dụng. Giá trị grace period phải dựa trên thời gian xử lý tối đa, timeout broker và cách client đóng consumer. Không copy cấu hình này mà chưa thử nghiệm.

Khi đã xác nhận N tương thích với message đang chờ, có thể rollback Deployment:

```bash
kubectl -n billing rollout undo deployment/billing-worker
kubectl -n billing rollout status deployment/billing-worker --timeout=180s
kubectl -n billing get pods -l app=billing-worker -L version -o wide
```

Lệnh `rollout undo` chỉ khôi phục Pod template. Nó không khôi phục queue, offset, DLQ hoặc side effect. Trước khi chạy, phải xác nhận consumer N đọc được schema và semantics của message hiện có.

## 15. Ví dụ tình huống: producer đã phát event mới trước khi consumer rollback

Một hệ thống order có:

- Producer N+1 bắt đầu phát `OrderStatusChanged` schema version 2.
- Consumer N+1 đang xử lý queue nhưng gặp lỗi memory leak.
- Consumer N chỉ hiểu schema version 1 và enum `PENDING`, `PAID`, `FAILED`.
- Trong 20 phút, producer N+1 đã publish 12.000 message, trong đó 800 message có enum `AWAITING_PAYMENT`.
- Queue có at-least-once delivery và consumer ghi DB trước khi ack.

Không thể đơn giản rollback consumer về N. Trước hết cần dừng producer phát enum mới hoặc route message v2 sang nơi được giữ bền vững. Drain consumer N+1; đối chiếu event đã ghi DB nhưng chưa ack để tránh xử lý trùng. Kiểm tra xem 800 message mới có thể chuyển thành trạng thái tương thích hay cần consumer hotfix. Nếu semantics `AWAITING_PAYMENT` không thể ánh xạ an toàn sang enum cũ, không được tự chuyển thành `PENDING` nếu điều đó làm sai nghiệp vụ.

Các lựa chọn:

1. Nâng consumer N thành compatibility build hiểu cả schema 1/2 và enum mới, rồi dùng build đó thay N.
2. Giữ message schema 2 trong topic/parking queue, tiếp tục xử lý message schema 1 bằng N, sau đó xử lý message mới bằng consumer tương thích.
3. Roll forward N+1 bằng hotfix xử lý memory leak và giữ consumer tương thích.
4. Dùng adapter đã kiểm chứng để chuyển schema 2 về schema 1 nếu mapping bảo toàn semantics.

Sau khi khởi động consumer, tăng concurrency từ từ, theo dõi lag, retry, DLQ, oldest message age, DB writes và số giao dịch trùng. Chỉ resume producer emission khi consumer hiện hành hỗ trợ schema và enum mới.

## 16. Kiểm thử rollback trước production

Một bài test rollback có giá trị cần tái tạo message được tạo bởi phiên bản mới và chạy chúng qua consumer cũ.

### 16.1. Bộ fixture message

Chuẩn bị tập fixture gồm:

- Message schema N hợp lệ.
- Message schema N+1 có field mới optional.
- Message N+1 có enum mới.
- Message thiếu field, null, unknown field hoặc dữ liệu biên.
- Message duplicate cùng event ID.
- Message cũ nằm trong DLQ hoặc đã retry nhiều lần.
- Message có ordering liên quan đến cùng aggregate.
- Message có side effect đã thực hiện một phần.

Ẩn/mask dữ liệu nhạy cảm và dùng dependency sandbox. Fixture cần có schema version, producer version và expected behavior.

### 16.2. Kịch bản test

1. Chạy producer N+1 tạo message mới.
2. Dừng consumer N+1 khi có message pending và in-flight.
3. Chạy consumer N trên tập message đó.
4. Xác minh message tương thích được xử lý đúng.
5. Xác minh message không tương thích được giữ/cách ly, không bị ack bỏ.
6. Crash consumer sau DB commit nhưng trước ack/offset commit; khởi động lại và xác minh idempotency.
7. Replay message từ DLQ và xác minh ordering/duplicate.
8. Đo queue lag, processing rate và thời gian catch-up.
9. Kiểm tra business invariant và side effect ngoài.

### 16.3. Cổng chấp nhận

Rollback test chỉ đạt khi:

- Không có message bị mất do ack/commit sai.
- Consumer cũ xử lý đúng mọi schema/semantics được phép.
- Message không hỗ trợ được cách ly có thể phục hồi.
- Duplicate delivery không tạo side effect trùng ngoài dự kiến.
- Ordering và partition ownership đáp ứng yêu cầu nghiệp vụ.
- Backlog có thể catch up trong giới hạn vận hành.
- Có bằng chứng cho các message đã xử lý, còn pending và DLQ.

## 17. Monitoring trong và sau rollback

Theo dõi cả broker, consumer và kết quả nghiệp vụ.

| Nhóm | Chỉ báo | Câu hỏi cần trả lời |
| --- | --- | --- |
| Queue health | Queue depth, partition lag, oldest message age | Backlog có tăng và message cũ nhất đang chờ bao lâu? |
| Delivery | In-flight/unacked, redelivery, visibility timeout | Có message đang bị giao lặp hoặc mắc kẹt không? |
| Consumer | Processing rate, error rate, restart, concurrency | N có xử lý ổn định không? |
| Offset/ack | Commit progress, ack/nack, rebalance | Tiến độ có được lưu sau xử lý bền vững không? |
| Retry/DLQ | Retry count, DLQ inflow/outflow, poison message | Lỗi schema hoặc message độc hại có tích tụ không? |
| Data | Inbox duplicate, transaction failure, invariant | Có mất hoặc xử lý trùng nghiệp vụ không? |
| Dependency | DB latency/lock, API quota, cache, storage | Consumer rollback có làm dependency quá tải không? |
| Version | Producer version, consumer version, schema version | Tổ hợp phiên bản nào đang giao tiếp? |

Dashboard cần phân biệt message theo schema version và producer version. Nếu chỉ theo dõi consumer error tổng, khó xác định lỗi chỉ xảy ra với một loại message mới.

Đặt alert cho oldest message age, lag tăng liên tục, DLQ tăng, retry loop, consumer restart và mismatch schema. Ngưỡng phải dựa trên SLA, retention, tốc độ xử lý và độ trễ nghiệp vụ.

## 18. Bài thực hành: rollback consumer sau khi producer đã phát message N+1

Một dịch vụ `invoice-worker` có consumer N+1 đã chạy 30 phút. Producer N+1 phát event `InvoiceIssued` schema version 2, thêm field `tax_breakdown` và enum `PARTIALLY_SETTLED`. Consumer N+1 bắt đầu tăng memory và cần rollback. Queue còn:

| Loại message | Số lượng | Trạng thái |
| --- | ---: | --- |
| Schema v1 | 7.000 | Pending |
| Schema v2 chỉ có field optional mới | 2.200 | Pending |
| Schema v2 có enum `PARTIALLY_SETTLED` | 300 | Pending |
| In-flight | 40 | Đã giao, chưa ack |
| DLQ | 12 | Lỗi trước release |

Consumer N chỉ biết schema v1 và các enum `ISSUED`, `PAID`, `CANCELLED`. Consumer ghi DB rồi mới ack. Producer có thể tiếp tục phát message v2 nếu không được thay đổi.

Hãy lập kế hoạch:

1. Xác định có thể rollback trực tiếp về N hay không.
2. Phân loại 2.200 message chỉ thêm field và 300 message có enum mới.
3. Xử lý 40 message in-flight khi dừng N+1.
4. Đảm bảo message đã ghi DB nhưng chưa ack không tạo invoice duplicate.
5. Chọn cách giữ hoặc xử lý message N+1 mà N không hiểu.
6. Xác định producer cần dừng phát schema/enum mới vào thời điểm nào.
7. Đặt monitoring và điều kiện resume queue.
8. Thiết kế test để chứng minh rollback không làm mất message.

### Hướng xử lý tham khảo

Không rollback trực tiếp về consumer N trước khi xác minh parser và enum behavior. 2.200 message chỉ thêm field có thể tương thích nếu parser N bỏ qua unknown field; cần chạy fixture bằng binary N thực tế. 300 message có enum `PARTIALLY_SETTLED` không tương thích nếu N reject hoặc xử lý sai enum. Không được ánh xạ enum về `PAID` hoặc `ISSUED` nếu semantics không tương đương.

Pause producer emission của schema/enum mới hoặc route message v2 vào queue/parking area bền vững. Drain consumer N+1: dừng poll, chờ handler hoàn tất, xác nhận những message đã ghi DB được ack/commit đúng; các message chưa hoàn tất để broker redeliver. Dùng inbox keyed theo event ID để chống duplicate ở cửa sổ DB commit nhưng chưa ack.

Sau đó deploy compatibility consumer hiểu cả schema v1/v2 và enum mới, hoặc giữ message v2 để xử lý bằng hotfix N+1. Chạy với concurrency thấp, kiểm tra queue lag, oldest age, retry, DLQ, invoice count và tổng tiền. Chỉ resume producer khi consumer đang hoạt động hỗ trợ schema mới. Replay 12 message DLQ theo quy trình riêng sau khi xác định lỗi cũ và kiểm tra idempotency.

## 19. Checklist trước khi rollback consumer

### Tương thích message

- [ ] Đã xác định producer version và schema/event version của message còn trong queue.
- [ ] Consumer N đã được kiểm thử với message do producer N+1 tạo.
- [ ] Enum, field mới, null/default và semantics đã được xác minh.
- [ ] Message lịch sử, delayed message, retry và DLQ đều nằm trong phạm vi kiểm tra.
- [ ] Nếu N không tương thích, đã có adapter, compatibility consumer hoặc parking queue.

### Broker và tiến độ

- [ ] Đã biết semantics ack/commit/offset/visibility timeout của broker.
- [ ] Consumer đã ngừng poll/fetch trước khi shutdown.
- [ ] In-flight message đã drain hoặc được để broker giao lại an toàn.
- [ ] Không purge queue, ack bỏ hoặc reset offset tùy tiện.
- [ ] Consumer group/queue identity và partition assignment được giữ theo kế hoạch.

### Dữ liệu và side effect

- [ ] DB commit và ack/offset commit có thứ tự an toàn.
- [ ] Idempotency/inbox chống xử lý trùng đã được kiểm thử.
- [ ] Payment/email/webhook và side effect ngoài có idempotency hoặc reconciliation.
- [ ] Ordering và aggregate ownership được giữ.
- [ ] Có kế hoạch retry, DLQ, parking và replay.

### Vận hành

- [ ] Producer đã dừng hoặc giới hạn phát schema/semantics không tương thích.
- [ ] Rollback/hotfix đã được chọn theo ma trận tương thích.
- [ ] Dashboard theo dõi lag, oldest age, retry, DLQ, version và schema.
- [ ] Có người phụ trách, cửa sổ pause và điều kiện resume.
- [ ] Có bằng chứng message không mất, không bị ack sai và business invariant đạt.

## 20. Nguyên tắc vận hành cần nhớ

Rollback consumer không làm message đã publish biến mất và không tự khôi phục offset, ack hay side effect. Trước khi quay về N, hãy xác định producer version, schema version và trạng thái của message pending/in-flight/retry/DLQ; sau đó chứng minh N có thể xử lý message mới hoặc cung cấp adapter/consumer tương thích. Khi chưa thể xử lý an toàn, giữ message bền vững và pause/route có kiểm soát thay vì ack bỏ hoặc retry nóng.

Hãy thiết kế consumer idempotent, giữ ordering cần thiết, drain graceful và kiểm thử cửa sổ DB commit nhưng chưa ack. Chỉ resume producer và backlog khi compatibility, dữ liệu, dependency cùng các guardrail đạt. Một rollback thành công là quay lại phiên bản code có thể tiếp tục xử lý toàn bộ message còn hiệu lực mà không mất sự kiện hoặc tạo side effect sai.
