# Crash consumer tại điểm ghi dữ liệu và xác nhận message

## Mục tiêu bài học

Một message consumer thường thực hiện nhiều bước: nhận message, kiểm tra nội dung, ghi dữ liệu vào database hoặc hệ thống đích, rồi xác nhận message với broker. Nếu consumer crash giữa các bước này, broker có thể gửi lại message trong khi dữ liệu đã được ghi, hoặc message có thể được xác nhận trước khi dữ liệu được lưu bền vững. Hai trường hợp đều có thể làm sai kết quả nghiệp vụ.

Kiểm thử cần tập trung vào các crash window quanh ranh giới ghi dữ liệu và acknowledgement (ACK). Mục tiêu là chứng minh message không bị mất khi chưa xử lý bền vững, việc gửi lại không tạo side effect trùng, và trạng thái cuối có thể đối soát sau restart hoặc rebalance.

Sau bài học, bạn có thể:

- Giải thích delivery semantics: at-most-once, at-least-once và giới hạn của exactly-once.
- Vẽ timeline từ lúc nhận message đến khi commit dữ liệu và ACK.
- Phân tích các điểm consumer có thể crash và hệ quả của từng điểm.
- Thiết kế idempotent consumer, inbox/deduplication record và transaction boundary.
- Kiểm thử crash trước commit, sau commit nhưng trước ACK, và trong quá trình ACK.
- Xác minh redelivery, offset/ack behavior, retry, dead-letter và dữ liệu cuối.
- Thu thập bằng chứng về message identity, transaction commit và trạng thái xử lý.

## 1. Vấn đề cốt lõi: dữ liệu và ACK là hai hành động khác nhau

Consumer thường ghi kết quả vào một kho dữ liệu rồi báo cho broker rằng message đã được xử lý. Database và broker thường là hai hệ thống riêng, có transaction và failure domain riêng. Nếu không có một giao thức phối hợp được hỗ trợ, không thể mặc định hai hành động commit cùng lúc.

Hai thứ tự phổ biến:

1. **Ghi dữ liệu rồi ACK:** nếu crash sau khi database commit nhưng trước khi broker nhận ACK, broker có thể redeliver. Consumer có thể xử lý cùng message lần nữa.
2. **ACK rồi ghi dữ liệu:** nếu broker nhận ACK nhưng consumer crash trước khi database commit, message có thể không được gửi lại dù kết quả nghiệp vụ chưa tồn tại.

Vì vậy, thứ tự thao tác và cách xử lý redelivery quyết định message có bị mất hoặc tạo side effect trùng hay không.

### 1.1. Timeline xử lý điển hình

```mermaid
sequenceDiagram
    autonumber
    participant B as Broker
    participant C as Consumer
    participant D as Database
    B->>C: Deliver message M
    C->>C: Validate and process
    C->>D: Write business data
    D-->>C: Commit success
    C->>B: ACK M
    B-->>C: ACK accepted
```

Crash có thể xảy ra giữa bất kỳ hai bước nào. Test phải xác định trạng thái của message và dữ liệu ở từng ranh giới, không chỉ kiểm tra consumer có restart thành công.

### 1.2. Hai invariant cần bảo vệ

- **Không ACK trước khi xử lý bền vững:** nếu message được xác nhận, kết quả cần được commit hoặc được lưu vào một cơ chế bền vững chịu trách nhiệm xử lý tiếp.
- **Redelivery không tạo side effect trùng:** nếu message được giao lại, consumer phải nhận diện cùng logical message/operation và trả về kết quả an toàn.

Invariant cụ thể phụ thuộc nghiệp vụ. Với message chỉ tạo cache có thể tái tạo, yêu cầu khác với message tạo thanh toán, cấp quyền hoặc ghi nhận đơn hàng.

## 2. Delivery semantics và ý nghĩa của ACK

### 2.1. At-most-once

At-most-once ưu tiên không xử lý message nhiều lần. Consumer có thể ACK hoặc commit offset trước khi xử lý xong. Nếu crash sau ACK nhưng trước khi ghi dữ liệu, message có thể bị mất khỏi luồng xử lý.

Semantics này có thể chấp nhận cho một số telemetry hoặc dữ liệu có thể mất, nhưng không phù hợp nếu mỗi message đại diện cho một giao dịch bắt buộc phải ghi.

### 2.2. At-least-once

At-least-once giữ message chưa ACK để broker có thể giao lại. Nếu consumer ghi dữ liệu xong rồi crash trước ACK, message sẽ được redeliver. Điều này giảm nguy cơ mất message nhưng yêu cầu consumer xử lý idempotent hoặc có deduplication bền vững.

At-least-once thường là lựa chọn thực tế cho consumer ghi database, nhưng chỉ an toàn khi duplicate được xử lý có chủ đích.

### 2.3. Exactly-once và phạm vi của lời hứa

Một số broker hoặc framework cung cấp transaction, idempotent producer, transactional offset hoặc exactly-once processing trong một phạm vi nhất định. Phạm vi đó thường phụ thuộc vào broker, connector, storage và cấu hình.

Không suy ra rằng “exactly-once” của broker tự động bao phủ một database bên ngoài, HTTP API, email hoặc payment provider. Nếu transaction không bao trùm cả nơi ghi dữ liệu và ACK/offset, vẫn có crash window cần xử lý bằng idempotency, inbox/outbox hoặc reconciliation.

### 2.4. ACK không đồng nghĩa với business success

ACK thường có nghĩa broker có thể ngừng giao message đó theo semantics của broker. ACK không tự chứng minh:

- Database đã commit đúng dữ liệu.
- Mọi side effect downstream đã hoàn tất.
- Message không bị xử lý trùng ở một hệ thống khác.
- Consumer đã thực hiện đúng invariant nghiệp vụ.

Test cần đối chiếu ACK/offset với transaction và kết quả nghiệp vụ.

## 3. Các crash window quan trọng

Giả sử consumer xử lý message M và ghi một bản ghi nghiệp vụ vào database. Các cửa sổ lỗi chính:

| Điểm crash | Trạng thái có thể có | Rủi ro | Hành vi mong đợi khi phục hồi |
|---|---|---|---|
| Trước khi nhận message | Chưa có xử lý | Không có | Broker tiếp tục giao message |
| Sau khi nhận, trước khi xử lý | Chưa có side effect | Message đang in-flight | Broker redeliver sau timeout/rebalance |
| Trong lúc validate/compute | Chưa commit dữ liệu | Consumer dừng giữa xử lý | Redelivery bắt đầu lại an toàn |
| Sau khi gửi write, trước khi biết commit | Kết quả commit chưa rõ | Có thể commit hoặc rollback | Tra cứu theo message/operation ID trước khi ghi lại |
| Sau DB commit, trước ACK | Dữ liệu đã có, message chưa ACK | Redelivery và duplicate write | Dedup trả lại kết quả đã commit |
| Trong lúc gửi ACK | Broker có thể đã nhận hoặc chưa | Consumer không biết trạng thái ACK | Broker/consumer reconcile qua redelivery/offset semantics |
| Sau ACK, trước khi DB commit | Message đã được xác nhận nhưng dữ liệu chưa có | Mất message hoặc mất kết quả | Thiết kế phải ngăn thứ tự này hoặc dùng transaction bao phủ |
| Sau ACK và commit | Kết quả hoàn tất | Cần bảo đảm dữ liệu bền vững | Không xử lý lại ngoài policy |

Crash test cần đặt fault ở ranh giới cụ thể, có cách xác nhận điểm đã đạt trước khi kill process. Chỉ gửi SIGKILL ngẫu nhiên không đủ để chứng minh đã tái hiện đúng crash window.

## 4. Vì sao crash sau commit nhưng trước ACK gây duplicate?

Giả sử consumer thực hiện:

1. Nhận message có ID `M-42`.
2. Ghi một đơn hàng vào database.
3. Database commit thành công.
4. Consumer crash trước khi gửi ACK.

Broker chưa nhận ACK nên sau visibility timeout, session recovery hoặc consumer restart, broker giao lại `M-42`. Nếu consumer chỉ thực hiện `INSERT` mới, đơn hàng thứ hai có thể được tạo.

### 4.1. Điều gì cần được giữ bền vững?

Consumer cần một định danh ổn định của logical message hoặc operation. Có thể dùng broker message ID, event ID hoặc business operation ID. Không dùng delivery attempt ID làm khóa dedup vì mỗi lần redelivery có thể có attempt ID mới.

### 4.2. Idempotent processing

Một consumer idempotent có thể nhận cùng message nhiều lần mà kết quả nghiệp vụ cuối vẫn như xử lý một lần. Cách thực hiện phổ biến:

- Unique constraint theo message/event ID.
- Inbox table lưu message đã xử lý trong cùng transaction với business write.
- Upsert hoặc conditional update dựa trên operation ID/version.
- Idempotency key được lưu ở nguồn bền vững.
- Transactional consumer API nếu broker và storage hỗ trợ chung transaction.

Chỉ kiểm tra “message đã từng thấy” trong memory không đủ sau process restart. Deduplication state cần tồn tại qua crash và có retention phù hợp với cửa sổ redelivery.

## 5. Inbox pattern và transaction boundary

Inbox pattern lưu dấu message đã nhận/xử lý trong cùng transaction với dữ liệu nghiệp vụ. Khi redelivery xảy ra, consumer tra cứu inbox và không lặp side effect đã commit.

### 5.1. Mô hình bảng minh họa

```sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    message_id VARCHAR(200) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    result_ref VARCHAR(200),
    PRIMARY KEY (consumer_name, message_id)
);

CREATE TABLE orders (
    order_id VARCHAR(100) PRIMARY KEY,
    source_message_id VARCHAR(200) NOT NULL UNIQUE,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
```

Tên bảng và kiểu dữ liệu chỉ là ví dụ. Khóa dedup thường cần bao gồm consumer hoặc handler identity nếu cùng message được xử lý hợp lệ bởi nhiều consumer khác nhau.

### 5.2. Xử lý trong một transaction

```text
BEGIN TRANSACTION

  try INSERT processed_messages(consumer_name, message_id, ...)

  if unique conflict:
      read existing result_ref
      COMMIT or end transaction without new side effect
      return ALREADY_PROCESSED

  apply business data change
  store result reference

COMMIT

ACK message to broker
```

Điểm quan trọng là inbox record và business write phải commit nguyên tử trong cùng database transaction. Nếu inbox commit trước rồi business write thất bại, lần redelivery có thể bị bỏ qua dù nghiệp vụ chưa hoàn tất. Nếu business write commit trước rồi inbox thất bại, redelivery có thể lặp side effect.

### 5.3. Xử lý unique conflict

Khi message được giao lại, insert inbox có thể gặp unique conflict. Consumer cần phân biệt conflict vì message đã xử lý với lỗi database khác. Nếu đã xử lý, trả ACK theo contract và không thực hiện side effect lần nữa.

Không bắt mọi lỗi SQL rồi coi như duplicate. Chỉ xử lý đúng constraint/key được thiết kế cho deduplication.

### 5.4. Side effect ngoài transaction

Nếu consumer ghi database rồi gọi HTTP API, gửi email hoặc phát message khác, transaction database không bao phủ side effect bên ngoài. Crash sau khi external call thành công nhưng trước khi lưu kết quả vẫn có thể tạo duplicate khi retry.

Giải pháp có thể gồm:

- External API hỗ trợ idempotency key.
- Transactional outbox để phát event sau commit.
- Saga/compensation cho quy trình nhiều bước.
- Reconciliation với hệ thống đích.

Không khẳng định inbox đơn lẻ tạo exactly-once cho toàn bộ side effect phân tán.

## 6. ACK, offset và visibility timeout theo loại broker

Các broker có mô hình xác nhận khác nhau. Test cần dùng đúng semantics của sản phẩm đang triển khai.

### 6.1. Queue có ACK riêng cho từng message

Với queue hỗ trợ ACK/NACK, message có thể ở trạng thái in-flight cho đến khi ACK hoặc hết visibility/lease timeout. Nếu consumer crash, broker có thể đưa message trở lại queue.

Kiểm tra:

- ACK chỉ được gửi sau khi business transaction commit.
- Message chưa ACK được redeliver sau crash.
- Visibility timeout đủ dài hoặc có cơ chế extend khi xử lý lâu.
- NACK/requeue không tạo vòng lặp vô hạn.
- Dead-letter policy hoạt động khi message lỗi vĩnh viễn.

### 6.2. Log-based broker với offset

Với broker dựa trên partition/offset, consumer có thể commit offset theo batch hoặc theo từng record. Nếu commit offset vượt qua message chưa ghi bền vững, message đó có thể bị bỏ qua sau restart.

Kiểm tra:

- Offset chỉ commit đến vị trí có kết quả xử lý bền vững.
- Xử lý song song không làm commit offset vượt qua record chưa hoàn tất.
- Rebalance không làm mất trạng thái in-flight.
- Consumer restart tiếp tục từ offset phù hợp.
- Duplicate sau commit DB nhưng trước offset commit được dedup.

### 6.3. Manual ACK và auto-commit

Auto-commit có thể đơn giản hóa vận hành nhưng không tự bảo đảm offset phản ánh transaction DB. Nếu offset được commit theo timer trong khi xử lý chưa xong, crash có thể làm mất message chưa được ghi.

Với thao tác ghi dữ liệu quan trọng, dùng manual acknowledgement/offset control hoặc một integration pattern có transaction rõ ràng. Đọc tài liệu broker và client library để hiểu chính xác thời điểm commit.

### 6.4. Batch processing

Nếu consumer nhận một batch gồm nhiều message, crash giữa batch có thể khiến một phần đã commit và phần còn lại chưa xử lý. Cần xác định:

- ACK/offset được commit theo từng message hay cả batch.
- Có thể replay toàn batch hay chỉ phần chưa xử lý.
- Dedup có hoạt động cho từng message không.
- Thứ tự và tính phụ thuộc giữa message được bảo toàn thế nào.

Test phải kiểm tra partial batch commit và redelivery, không chỉ batch thành công hoàn toàn.

## 7. Thiết kế crash injection có thể tái hiện

Một crash scenario đáng tin cậy cần điểm dừng xác định, marker quan sát được và cách thu thập trạng thái sau khi process dừng.

### 7.1. Các failpoint hữu ích

Đặt test hook hoặc failpoint tại các ranh giới:

1. Sau khi message được nhận và xác định ID.
2. Sau khi validate nhưng trước transaction.
3. Sau khi gửi lệnh ghi nhưng trước khi biết kết quả commit.
4. Ngay sau database commit.
5. Sau commit nhưng trước khi gọi ACK.
6. Sau khi gửi ACK nhưng trước khi nhận phản hồi ACK (nếu API có phản hồi).
7. Sau khi ACK hoàn tất.

Failpoint chỉ bật trong môi trường test và phải có guard để không kích hoạt nhầm ở production.

### 7.2. Phân biệt crash và exception

Exception thường cho phép `finally`, `close()` và shutdown hook chạy. Process kill hoặc node loss có thể dừng ngay mà không chạy cleanup. Cần kiểm tra cả hai loại:

- Inject exception để xác minh error handling và cleanup.
- Kill process tại failpoint để xác minh durability, broker redelivery và recovery sau crash thật.

Không dùng graceful shutdown làm đại diện cho crash đột ngột.

### 7.3. Xác nhận failpoint đã đạt

Trước khi kill, ghi marker vào test controller hoặc event log: `message_received`, `db_commit_confirmed`, `before_ack`. Controller chỉ gửi lệnh kill khi nhận marker đúng `run_id` và `message_id`.

Nếu không xác nhận được marker, đánh dấu run invalid/inconclusive thay vì tuyên bố đã kiểm tra crash window.

## 8. Ma trận kiểm thử crash và redelivery

| Kịch bản | Điểm dừng | Hành vi broker dự kiến | Kiểm tra dữ liệu |
|---|---|---|---|
| Crash trước khi nhận | Trước delivery | Message vẫn được giao | Không có side effect |
| Crash sau nhận | Sau marker received | Redelivery sau timeout/rebalance | Không có ghi dở dang |
| Crash trước DB commit | Sau xử lý, trước commit | Redelivery | Chỉ có một kết quả sau lần xử lý lại |
| DB transaction rollback | Trong transaction | Redelivery hoặc retry theo policy | Không có partial write |
| Crash ngay sau DB commit | Sau commit confirmed | Redelivery nếu chưa ACK | Inbox/unique key ngăn duplicate |
| Crash trước ACK | Sau commit, trước ACK call | Redelivery | Một business result, một logical effect |
| ACK outcome unknown | Sau gửi ACK, trước khi biết kết quả | Có thể ACK hoặc redeliver tùy broker | Duplicate được xử lý an toàn |
| Crash sau ACK | Sau ACK confirmed | Không redeliver trong luồng bình thường | Dữ liệu đã commit và bền vững |
| Rebalance khi xử lý | Trong khi message in-flight | Message có thể giao lại cho consumer khác | Dedup và ownership an toàn |
| Batch crash | Giữa batch | Phần chưa commit được replay theo semantics | Mọi message có một kết quả hợp lệ |
| Poison message | Lỗi không thể retry | Retry limit rồi DLQ/quarantine | Không chặn partition/queue vô hạn |
| DB unavailable | Trước hoặc trong write | Không ACK khi chưa commit | Message được retry sau phục hồi |

## 9. Quy trình thực hiện một bài crash test

### 9.1. Chuẩn bị

1. Chọn consumer, topic/queue và database test cô lập.
2. Tạo message ID duy nhất và payload có thể đối soát.
3. Ghi baseline về consumer lag, delivery count, DB state và goodput.
4. Xác định ACK/offset semantics của broker và cấu hình client.
5. Bật failpoint cụ thể và xác minh failpoint chỉ áp dụng cho test run.
6. Chuẩn bị cách restart consumer, theo dõi redelivery và dừng run.

### 9.2. Thực hiện crash sau commit trước ACK

1. Publish message M với `message_id` duy nhất.
2. Chờ consumer xác nhận đã nhận M.
3. Chờ marker xác nhận business transaction đã commit.
4. Chặn consumer tại failpoint trước ACK.
5. Kill process đột ngột.
6. Xác minh broker chưa nhận ACK/offset commit theo semantics.
7. Khởi động consumer mới.
8. Xác minh M được redeliver hoặc được phục hồi theo cơ chế broker.
9. Kiểm tra inbox/unique constraint nhận diện M đã xử lý.
10. Xác minh consumer không tạo business record/side effect thứ hai.
11. Chờ consumer ACK lần giao lại theo policy.
12. Đối soát dữ liệu, broker state và consumer lag.

### 9.3. Thực hiện crash trước commit

1. Publish message M và chờ marker `message_received`.
2. Dừng consumer sau khi bắt đầu xử lý nhưng trước commit.
3. Xác minh transaction rollback hoặc chưa có record bền vững.
4. Restart consumer và xác nhận message được giao lại.
5. Xác minh lần xử lý mới tạo đúng một kết quả.

### 9.4. Thực hiện ACK outcome unknown

1. Cho consumer commit dữ liệu.
2. Cho phép gửi ACK nhưng làm gián đoạn đường phản hồi/connection ở thời điểm đã định.
3. Xác minh consumer không tự kết luận ACK thất bại hay thành công nếu trạng thái chưa rõ.
4. Quan sát broker quyết định redelivery hay giữ message đã ACK.
5. Nếu redelivery, dedup phải ngăn duplicate.
6. Nếu không redelivery, dữ liệu đã commit phải tồn tại và có thể truy vết.

## 10. Xác minh dữ liệu và side effect

Không chỉ đếm số lần consumer log “processed”. Cần đối chiếu nguồn dữ liệu có thẩm quyền.

### 10.1. Các assertion cơ bản

- Có đúng một business result cho message ID/operation ID.
- Inbox/dedup record tồn tại khi business write đã commit.
- Không có partial transaction sau crash trước commit.
- ACK/offset chỉ tiến sau khi kết quả bền vững theo contract.
- Redelivery count phù hợp với crash window.
- Consumer cuối cùng xử lý hết backlog sau phục hồi.
- Message không bị mất khỏi broker khi chưa có kết quả hợp lệ.

### 10.2. Side effect nhiều bước

Nếu consumer cập nhật database rồi phát event tiếp theo, cần xác minh event chỉ được phát một lần về mặt logical. Transactional outbox có thể ghi business data và outbox row trong cùng transaction; publisher phát event và consumer downstream cũng cần idempotency.

Nếu consumer gọi external API, dùng idempotency key ở external API nếu được hỗ trợ. Nếu không, cần reconciliation để phát hiện trạng thái không rõ sau crash.

### 10.3. Invariant nghiệp vụ

Ví dụ với consumer tạo đơn:

- Tổng số đơn cho `source_message_id` bằng một.
- Tổng tiền và line item khớp payload đã validate.
- Inventory reservation không bị tạo hai lần.
- Event `OrderCreated` có một logical identity.
- Trạng thái đơn không quay lùi sau redelivery.

Với consumer thanh toán, cần đối soát transaction ID, idempotency key và ledger; không chỉ kiểm tra một row đơn hàng.

## 11. Retry, backoff, DLQ và poison message

Crash có thể làm message được giao lại nhiều lần. Cần phân biệt retry do lỗi tạm thời với lỗi dữ liệu không thể xử lý.

### 11.1. Retry tạm thời

Database unavailable hoặc network reset có thể được retry với giới hạn và backoff. Consumer không nên giữ message in-flight vô hạn nếu broker có visibility timeout; cần extend lease nếu được hỗ trợ và xử lý đúng khi lease hết.

### 11.2. Poison message

Message sai schema hoặc vi phạm invariant có thể thất bại liên tục. Cần retry limit, quarantine hoặc dead-letter queue (DLQ), kèm lý do và metadata để điều tra. Không để một message độc hại chặn toàn bộ partition/queue nếu hệ thống có thể cô lập nó an toàn.

### 11.3. DLQ không phải nơi bỏ quên dữ liệu

Theo dõi DLQ depth, age, reason và owner. Quy trình redrive cần giữ message identity hoặc tạo một operation mới có liên kết, tránh xóa dấu dedup làm side effect chạy lại không kiểm soát.

### 11.4. Retry amplification

Khi database chậm, consumer retry nhanh có thể làm backend quá tải hơn. Dùng backoff, jitter, concurrency limit, pause/resume hoặc circuit breaker theo khả năng broker. Theo dõi retry rate cùng DB latency và consumer lag.

## 12. Rebalance, lease và shutdown

Với consumer group, rebalance có thể xảy ra khi instance chết, heartbeat timeout, deploy hoặc thay đổi partition assignment. Message đang xử lý có thể được giao lại cho consumer khác.

Kiểm tra:

- Consumer dừng nhận message mới khi bắt đầu shutdown.
- In-flight processing được drain trong thời hạn cho phép hoặc được redeliver an toàn.
- Offset/ACK không commit vượt qua công việc chưa hoàn tất.
- Consumer mới có thể xử lý message đã giao lại.
- Hai consumer không tạo side effect trùng khi ownership chuyển tiếp.
- Session timeout, heartbeat và processing duration tương thích.

Graceful shutdown test và abrupt crash test là hai trường hợp riêng. Graceful shutdown thường cố hoàn tất hoặc từ chối công việc đang chạy; crash test xác minh broker và storage phục hồi khi cleanup không được thực hiện.

## 13. Đo SLI/SLO và goodput của consumer

Một consumer có thể có throughput cao nhưng xử lý trùng, hoặc consumer lag thấp vì ACK sớm dù dữ liệu bị mất. Do đó, không dùng một metric đơn lẻ để kết luận reliability.

Theo dõi:

- **Goodput:** số logical message được xử lý đúng và tạo kết quả hợp lệ.
- **Delivery/attempt count:** số lần broker giao message, phân biệt với logical message count.
- **Duplicate suppression rate:** số lần dedup phát hiện redelivery đã xử lý.
- **Consumer lag/backlog:** lượng message chưa xử lý và tuổi message cũ nhất.
- **Processing latency:** thời gian từ nhận đến commit dữ liệu.
- **ACK/offset latency:** thời gian từ commit đến acknowledgement.
- **Retry/DLQ rate:** message phải retry hoặc chuyển quarantine.
- **Data integrity:** duplicate, missing result, partial write và invariant violation.
- **Recovery time:** thời gian consumer ổn định sau restart và backlog trở về mức mục tiêu.

SLI nghiệp vụ nên tính theo logical message hoặc operation, không đếm mỗi delivery attempt như một công việc riêng.

### 13.1. Tiêu chí đạt tham khảo

- Không có message bị mất khi consumer crash trước commit.
- Không có business side effect trùng khi crash sau commit trước ACK.
- ACK/offset không vượt qua dữ liệu chưa commit.
- Message được redeliver theo broker semantics.
- Consumer phục hồi và drain backlog trong mục tiêu.
- Retry/DLQ nằm trong ngưỡng đã định.
- Goodput và latency trở về baseline sau phục hồi.

Ngưỡng cụ thể cần lấy từ SLO và workload thực tế.

## 14. Bằng chứng cần thu thập

Mỗi run cần liên kết các mốc broker, consumer và database bằng một định danh chung.

### 14.1. Định danh

- `run_id`: định danh test run.
- `message_id` hoặc `event_id`: định danh message ổn định qua redelivery.
- `operation_id`: định danh logical operation nghiệp vụ.
- `delivery_attempt`: số lần broker giao message nếu có.
- `consumer_instance_id`: instance xử lý ở từng attempt.
- `transaction_id` hoặc commit marker: tham chiếu transaction dữ liệu.
- `partition` và `offset` hoặc queue/delivery tag theo broker.

Không dùng delivery tag/attempt ID làm message identity vì chúng có thể thay đổi giữa các lần giao.

### 14.2. Timestamp

Ghi các mốc:

- Message published.
- Message delivered/received.
- Processing started.
- Database transaction started.
- Database commit confirmed.
- ACK/offset commit requested.
- ACK/offset commit confirmed nếu broker/client cung cấp.
- Consumer crash/restart.
- Redelivery received.
- Final processing completed.

Ghi timezone và nguồn timestamp. Dùng monotonic clock để đo duration trong một process; dùng timestamp đồng bộ để đối chiếu giữa broker, consumer và database.

### 14.3. Artifact

Lưu:

- Test configuration và failpoint location.
- Broker configuration/version và ACK/offset mode.
- Consumer build/version và database schema version.
- Consumer logs, broker metrics và DB query/transaction evidence.
- Inbox/dedup record và business result.
- Consumer lag, retry, DLQ và goodput chart.
- Crash/restart timeline và kết quả reconciliation.

Không ghi secret, token hoặc payload nhạy cảm không cần thiết vào artifact.

## 15. Ví dụ test plan dạng YAML

```yaml
experiment:
  id: CONSUMER-CRASH-004
  run_id: RUN-20261210-004
  environment: isolated-reliability-test
  consumer: order-event-consumer
  broker: test-broker
  database: orders_test
message:
  message_id: evt-order-00042
  operation_id: op-order-00042
  expected_business_effects: 1
crash_window:
  failpoint: after_db_commit_before_ack
  require_commit_marker: true
  kill_mode: abrupt_process_termination
expected:
  redelivery: true
  duplicate_business_effects: 0
  inbox_record_count: 1
  final_message_state: acknowledged
  data_integrity: PASS
evidence:
  - broker_delivery_timeline
  - consumer_crash_and_restart_logs
  - database_commit_reference
  - inbox_record
  - business_result_query
  - consumer_lag_and_goodput
```

Đây là cấu hình minh họa. Một số broker có thể không cung cấp ACK confirmation riêng hoặc có transaction semantics khác. Điều chỉnh expected redelivery theo đúng broker/client contract đã xác minh.

## 16. Ví dụ kết quả đối soát

| Assertion | Kết quả kỳ vọng sau crash sau commit trước ACK |
|---|---|
| Broker delivery | Message được giao lại hoặc trạng thái được xác định theo ACK semantics |
| Database business row | Một row cho logical operation |
| Inbox/dedup row | Một record cho consumer + message ID |
| Duplicate side effect | 0 |
| Final ACK/offset | Chỉ tiến sau khi kết quả bền vững |
| Consumer lag | Tăng trong crash window rồi giảm sau restart |
| Goodput | Trở lại baseline sau khi backlog được xử lý |
| Data invariant | PASS |

Nếu broker không redeliver vì ACK đã được nhận trước khi client crash, test vẫn có thể đạt nếu database commit đã bền vững và message được xử lý đúng. Cần dựa trên evidence của broker thay vì giả định mọi crash đều dẫn đến redelivery.

## 17. Những sai lầm thường gặp

- **ACK trước khi commit dữ liệu:** crash làm message mất dù nghiệp vụ chưa hoàn tất.
- **Ghi dữ liệu rồi ACK nhưng không dedup:** crash giữa hai bước tạo duplicate khi redelivery.
- **Dùng in-memory set để dedup:** restart làm mất dấu message đã xử lý.
- **Dùng attempt ID làm idempotency key:** mỗi redelivery có thể được xem là operation mới.
- **Commit offset theo timer không gắn với xử lý:** offset có thể vượt qua record chưa ghi.
- **Cho rằng exactly-once của broker bao phủ database ngoài:** transaction boundary thực tế có thể không bao gồm database.
- **Chỉ test graceful shutdown:** bỏ sót crash đột ngột không chạy cleanup.
- **Kill process không có failpoint marker:** không chứng minh được crash đúng thời điểm cần test.
- **Bắt mọi unique violation như duplicate:** có thể che giấu lỗi dữ liệu khác.
- **Không kiểm tra external side effect:** email, payment hoặc API call có thể bị lặp dù DB row không trùng.
- **Không test partial batch:** bỏ sót trường hợp một phần message đã commit.
- **Không đo backlog sau restart:** consumer có thể sống lại nhưng không theo kịp tải.
- **Không kiểm tra DLQ/redrive:** message lỗi bị bỏ quên hoặc chạy lại không kiểm soát.

## 18. Checklist hoàn thành

- [ ] Đã xác định delivery semantics và ACK/offset behavior của broker/client.
- [ ] Đã vẽ các crash window từ receive đến commit và ACK.
- [ ] Không ACK/commit offset trước khi kết quả bền vững theo contract.
- [ ] Có message ID/operation ID ổn định qua redelivery.
- [ ] Inbox/dedup state được lưu bền vững và cùng transaction với business write khi phù hợp.
- [ ] Duplicate side effect được ngăn ở cả database và external API boundary.
- [ ] Đã test crash trước commit, sau commit trước ACK và ACK outcome unknown.
- [ ] Đã test exception, abrupt kill, restart và consumer rebalance riêng biệt.
- [ ] Đã kiểm tra partial batch, retry, visibility timeout và DLQ.
- [ ] Đã đối soát broker state, offset, inbox record và business data.
- [ ] Goodput, consumer lag, retry và recovery time đạt mục tiêu.
- [ ] Bằng chứng liên kết run ID, message ID, transaction và consumer instance.
- [ ] Không có message bị mất hoặc side effect trùng ngoài policy.

Consumer crash tại điểm ghi dữ liệu và xác nhận message tạo ra hai rủi ro đối nghịch: ACK quá sớm có thể làm mất công việc chưa commit; ACK quá muộn có thể khiến broker redeliver sau khi dữ liệu đã commit. Kiểm thử các crash window có thể tái hiện, kết hợp transaction boundary, inbox/idempotency và đối soát broker với database, giúp chứng minh message được xử lý bền vững và an toàn qua restart, retry và rebalance.
