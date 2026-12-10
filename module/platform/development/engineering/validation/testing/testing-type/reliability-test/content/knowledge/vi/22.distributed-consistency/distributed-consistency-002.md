# Transactional outbox và thời điểm sự kiện được phát

Trong một hệ thống phân tán, một thao tác nghiệp vụ thường vừa cập nhật dữ liệu trong database vừa cần phát sự kiện để các dịch vụ khác tiếp tục xử lý. Ví dụ, Order service tạo đơn hàng rồi phát OrderCreated để Inventory giữ hàng, Payment khởi tạo thanh toán và Notification gửi xác nhận. Nếu ứng dụng commit database thành công nhưng dừng trước khi gửi message, dữ liệu đơn hàng đã tồn tại nhưng các dịch vụ phụ thuộc không nhận được sự kiện. Nếu gửi message trước rồi transaction database rollback, consumer có thể xử lý một sự kiện mô tả thay đổi chưa từng được commit.

Transactional outbox giải quyết khoảng trống này bằng cách ghi thay đổi nghiệp vụ và bản ghi sự kiện vào cùng một database transaction. Một tiến trình relay đọc outbox sau commit rồi phát sự kiện tới message broker. Cách làm này không tạo một transaction nguyên tử xuyên database và broker, nhưng bảo đảm dữ liệu nghiệp vụ và ý định phát sự kiện được lưu cùng nhau. Relay có thể thử lại khi broker lỗi; consumer cần xử lý message lặp an toàn vì publish và xác nhận trạng thái outbox có thể không cùng một thời điểm.

Để kiểm thử độ tin cậy, cần đo và phân biệt các mốc: nghiệp vụ commit, outbox record được commit, relay lấy record, broker xác nhận publish, consumer nhận message và consumer hoàn tất tác động. Mỗi mốc có latency và failure mode riêng. Bài học này trình bày cách thiết kế outbox, kiểm soát thứ tự và trùng lặp, kiểm thử crash/failover, đo độ trễ phát sự kiện và xác minh tính nhất quán sau phục hồi.

## 1. Vấn đề dual write

Dual write xảy ra khi một service cần ghi vào hai hệ thống độc lập cho cùng một nghiệp vụ, thường là database và message broker. Hai hệ thống không cùng tham gia một transaction nguyên tử nên luôn có một khoảng thời gian mà một bên đã thành công còn bên kia chưa thành công.

Hai thứ tự ghi phổ biến đều có rủi ro:

**Ghi database trước, rồi publish:**

1. Service commit thay đổi nghiệp vụ.
2. Process crash trước khi publish.
3. Database chứa trạng thái mới nhưng broker không có event.
4. Consumer không biết thay đổi đã xảy ra.

**Publish trước, rồi ghi database:**

1. Service publish event.
2. Broker xác nhận message.
3. Database transaction rollback hoặc process lỗi trước commit.
4. Consumer nhìn thấy event cho một thay đổi chưa tồn tại trong database.

Cố gắng bọc cả hai thao tác bằng một transaction cục bộ không làm chúng trở thành atomic nếu database và broker không hỗ trợ cùng một distributed transaction protocol. Dùng distributed transaction có thể phù hợp ở một số hệ thống, nhưng kéo theo chi phí điều phối, coupling và giới hạn vận hành riêng.

Transactional outbox biến dual write thành một transaction ghi database duy nhất: cập nhật nghiệp vụ và ghi ý định phát event cùng commit. Việc chuyển event từ outbox sang broker được thực hiện bất đồng bộ và có thể retry.

## 2. Transactional outbox bảo đảm điều gì?

Một thiết kế outbox đúng thường bảo đảm:

- Nếu thay đổi nghiệp vụ commit, bản ghi outbox tương ứng cũng commit trong cùng transaction.
- Nếu transaction rollback, cả thay đổi nghiệp vụ và bản ghi outbox đều không xuất hiện.
- Relay có thể tìm lại bản ghi chưa được phát sau khi process restart.
- Việc publish có thể được retry khi broker tạm thời không khả dụng.
- Event có định danh ổn định để consumer nhận diện bản sao.
- Trạng thái phát và thời điểm phát có thể được quan sát.

Outbox không tự bảo đảm:
- Event được publish đúng một lần.
- Consumer xử lý đúng một lần.
- Event đến mọi consumer theo đúng thứ tự nếu không có thiết kế ordering.
- Broker và database cùng commit trong một transaction.
- Consumer hoàn tất nghiệp vụ ngay khi broker xác nhận publish.
- Event luôn được phát trong một thời gian cố định nếu relay, broker hoặc hạ tầng liên tục lỗi.

Mô hình thường hướng tới **at-least-once delivery**: event đã commit vào outbox sẽ tiếp tục được thử phát cho tới khi relay xác nhận theo chính sách. Vì một crash có thể xảy ra sau khi broker nhận message nhưng trước khi relay đánh dấu record đã gửi, cùng event có thể được publish lại. Consumer cần idempotency hoặc deduplication.

## 3. Phân biệt các mốc thời gian của một event

Cụm từ “event đã được phát” có thể được hiểu theo nhiều cách. Khi đo reliability, phải đặt tên riêng cho từng mốc:

| Mốc | Ý nghĩa | Nguồn bằng chứng |
|---|---|---|
| T_business_start | Bắt đầu thao tác nghiệp vụ | Application trace/log |
| T_db_commit | Database commit transaction nghiệp vụ | DB transaction/commit metadata hoặc ứng dụng ghi nhận sau commit |
| T_outbox_commit | Outbox row trở nên bền vững cùng transaction | Database record và commit boundary |
| T_relay_claim | Relay nhận quyền xử lý row | Lease/lock event hoặc trạng thái claim |
| T_publish_start | Relay bắt đầu gửi message | Relay log/trace |
| T_broker_ack | Broker xác nhận nhận publish theo semantics của nó | Producer confirmation/ack |
| T_outbox_marked | Outbox record được đánh dấu đã publish | Database update |
| T_consumer_received | Consumer nhận message | Consumer log/trace |
| T_consumer_committed | Consumer hoàn tất tác động nghiệp vụ | Consumer transaction/ledger |
| T_end_to_end | Hành trình phụ thuộc đạt kết quả cuối | Business state và synthetic check |

Hai khoảng latency quan trọng:

- **Outbox publish latency:** T_broker_ack trừ T_outbox_commit.
- **End-to-end event processing latency:** T_consumer_committed trừ T_outbox_commit.

Có thể đo thêm thời gian chờ relay, thời gian publish tới broker, thời gian nằm trong broker và thời gian consumer xử lý. Không dùng một timestamp published_at để đại diện tất cả các mốc.

Thời điểm database commit chính xác thường do database quản lý. Timestamp do ứng dụng ghi trước commit chỉ là thời điểm dự kiến; transaction có thể commit muộn hơn hoặc rollback. Khi cần đo chính xác, kết hợp thời điểm ứng dụng nhận commit thành công với metadata database, broker và trace; nêu rõ sai số đồng hồ và cách đồng bộ thời gian.

## 4. Luồng xử lý tổng thể

Một luồng outbox điển hình:

~~~text
Client
  |
  v
Business Service
  |
  | BEGIN TRANSACTION
  | update business tables
  | insert outbox event
  | COMMIT
  v
Database
  |                         |
  | business state          | outbox row
  |                         v
  |                    Outbox Relay
  |                         |
  |                         | publish
  |                         v
  |                    Message Broker
  |                         |
  |                         v
  |                      Consumer
  |                         |
  |                         | process + commit
  |                         v
  |                  Downstream State
~~~

Ranh giới quan trọng là transaction database. Business state và outbox row phải cùng commit hoặc cùng rollback. Relay chỉ nên đọc những row đã commit. Consumer chỉ nên đánh dấu hoàn tất sau khi tác động nghiệp vụ của nó đã được lưu bền vững theo semantics của consumer.

Một API có thể trả thành công ngay sau database commit nếu hợp đồng chỉ yêu cầu ghi nhận nghiệp vụ và event đã được lưu trong outbox. API không nên tuyên bố mọi downstream đã xử lý xong trừ khi nó chờ và xác minh các kết quả đó.

## 5. Thiết kế bảng outbox

Một bảng outbox thường có các trường tương tự:

~~~sql
CREATE TABLE outbox_event (
    event_id         VARCHAR(100) PRIMARY KEY,
    aggregate_type   VARCHAR(100) NOT NULL,
    aggregate_id     VARCHAR(150) NOT NULL,
    aggregate_seq    BIGINT,
    event_type       VARCHAR(150) NOT NULL,
    payload          TEXT NOT NULL,
    schema_version   INTEGER NOT NULL,
    occurred_at      TIMESTAMP NOT NULL,
    created_at       TIMESTAMP NOT NULL,
    published_at     TIMESTAMP NULL,
    status           VARCHAR(20) NOT NULL,
    attempts         INTEGER NOT NULL DEFAULT 0,
    next_attempt_at  TIMESTAMP NULL,
    last_error_code  VARCHAR(100) NULL
);
~~~

Đây là cấu trúc minh họa. Kiểu dữ liệu, index, partitioning và trạng thái cần được điều chỉnh theo database và throughput. Payload có thể dùng JSON/JSONB hoặc binary schema phù hợp.

Các trường quan trọng:
- event_id: định danh duy nhất, ổn định qua mọi lần retry.
- aggregate_id: định danh thực thể nghiệp vụ phát sinh event.
- aggregate_seq: số thứ tự trong một aggregate nếu cần ordering.
- event_type: loại sự kiện.
- payload: dữ liệu event hoặc reference tới dữ liệu.
- schema_version: phiên bản schema event.
- occurred_at: thời điểm nghiệp vụ xảy ra theo định nghĩa ứng dụng.
- created_at: thời điểm tạo outbox record.
- published_at: thời điểm relay ghi nhận broker đã xác nhận publish.
- status: trạng thái relay.
- attempts: số lần thử phát.
- next_attempt_at: thời điểm retry tiếp theo.
- last_error_code: mã lỗi đã chuẩn hóa, tránh lưu dữ liệu nhạy cảm.

Không nhất thiết cần tất cả trường trong mọi hệ thống. Nhưng phải có đủ thông tin để retry, ordering, deduplication, quan sát độ trễ và điều tra record bị kẹt.

## 6. Ghi business state và outbox trong cùng transaction

Ví dụ với Spring/JDBC ở mức khái niệm:

~~~java
@Transactional
public Order createOrder(CreateOrderCommand command) {
    Order order = orderRepository.insert(command);

    OutboxEvent event = OutboxEvent.orderCreated(
        eventIdGenerator.newId(),
        order.getId(),
        order.getVersion(),
        order.toEventPayload()
    );

    outboxRepository.insert(event);
    return order;
}
~~~

Điều kiện quan trọng:
- Hai repository phải tham gia cùng transaction manager và cùng transaction database.
- Không publish trực tiếp lên broker trước khi transaction commit.
- Nếu insert outbox thất bại, business transaction phải rollback.
- Nếu business update thất bại, outbox row không được tồn tại.
- Event payload cần phản ánh trạng thái nghiệp vụ đã commit theo contract.

Nếu business table và outbox nằm ở hai database khác nhau, chỉ đánh dấu hai hàm cùng có @Transactional không tự làm chúng atomic. Cần xác minh transaction manager, datasource và propagation thực tế. Một lỗi cấu hình khiến outbox ghi ở transaction khác có thể tái tạo dual-write gap.

Nếu event payload được tạo từ entity sau update, cần chắc chắn entity đã có version và dữ liệu cuối cùng cần phát. Tránh phát event chứa trạng thái trước commit hoặc giá trị chưa được database tính toán xong.

## 7. Transaction rollback và tính nguyên tử của outbox

Các ca cần kiểm thử ở ranh giới transaction:

| Tình huống | Business state | Outbox row | Kết quả mong đợi |
|---|---|---|---|
| Business update thành công, outbox insert thành công, commit thành công | Có | Có | Relay có thể phát event |
| Business update lỗi trước outbox | Không commit | Không | Không phát event |
| Outbox insert lỗi | Rollback | Không | Không có business state mới |
| Lỗi trước commit | Rollback | Không | Không có event |
| Commit thành công, response API bị mất | Có | Có | Client retry không tạo nghiệp vụ/event trùng |
| Process crash sau commit | Có | Có | Relay phát event sau khi phục hồi |

Kiểm thử rollback phải xác minh trực tiếp database state và outbox table. Chỉ kiểm tra HTTP 500 không đủ vì một lỗi có thể xảy ra sau khi transaction đã commit nhưng trước khi response được gửi.

Đối với API retry sau response bị mất, dùng idempotency key hoặc unique business command ID để bảo đảm request lặp không tạo hai order và hai event khác nhau cho cùng một thao tác nghiệp vụ.

## 8. Polling relay và cách claim record

Một polling relay định kỳ truy vấn các outbox row chưa publish, claim một nhóm record, gửi lên broker rồi cập nhật trạng thái. Cách này dễ triển khai nhưng cần xử lý cạnh tranh khi có nhiều relay instance.

Một truy vấn đơn giản chỉ chọn các row chưa publish có thể khiến nhiều worker cùng đọc một row. Cần một cơ chế claim an toàn, ví dụ row-level lock, lease hoặc trạng thái claim với token.

Pseudo SQL minh họa:

~~~sql
SELECT event_id, aggregate_id, event_type, payload
FROM outbox_event
WHERE status = 'PENDING'
  AND (next_attempt_at IS NULL OR next_attempt_at <= CURRENT_TIMESTAMP)
ORDER BY created_at
FOR UPDATE SKIP LOCKED
LIMIT 100;
~~~

Cú pháp và semantics phụ thuộc database. SKIP LOCKED không có cùng hành vi trên mọi hệ quản trị. Một thiết kế khác có thể cập nhật claimed_by, lease_until và claim_token trong transaction ngắn rồi publish ngoài transaction.

Không giữ database row lock trong lúc chờ network publish lâu nếu điều đó gây lock contention hoặc transaction kéo dài. Một mô hình thường dùng:
1. Claim một batch trong transaction ngắn.
2. Commit trạng thái claim/lease.
3. Publish ngoài transaction.
4. Khi broker xác nhận, cập nhật trạng thái published.
5. Nếu worker chết, lease hết hạn để worker khác claim lại.

Claim lease cần có expiry và token thế hệ để worker cũ không ghi đè trạng thái của worker mới sau khi lease được cấp lại. Đây là fencing problem tương tự điều phối tài nguyên phân tán.

## 9. Publish, broker acknowledgement và trạng thái published

Relay chỉ nên đánh dấu row đã publish sau khi nhận acknowledgement theo semantics đã chọn từ broker. “Gửi request publish” và “broker đã nhận message bền vững” là hai điều khác nhau.

Cần xác định:
- Producer dùng chế độ acknowledgement nào.
- Broker xác nhận khi message được nhận vào memory hay đã được replicate/persist.
- Có bật producer idempotence hoặc transaction không.
- Timeout có nghĩa broker chưa nhận hay kết quả chưa rõ.
- Message key và partition được chọn như thế nào.
- Broker có thể xác nhận rồi relay mất kết nối trước khi cập nhật database không.

Nếu broker đã nhận message nhưng acknowledgement bị mất, relay có thể retry và publish bản sao. Nếu broker xác nhận nhưng relay crash trước khi cập nhật published_at, row vẫn được xem là pending và có thể được phát lại. Đây là lý do outbox thường cung cấp at-least-once chứ không exactly-once end-to-end.

Không đánh dấu published chỉ vì producer API trả về một future hoặc callback đã được đăng ký. Phải chờ kết quả xác nhận thực tế theo client library.

## 10. CDC relay và transaction log

Một cách khác là dùng Change Data Capture (CDC) để đọc thay đổi outbox từ transaction log của database, ví dụ thông qua connector tương thích. CDC có thể giảm polling và tận dụng thứ tự commit trong log, nhưng bổ sung phụ thuộc vào connector, replication slot/binlog/WAL retention và checkpoint.

Các điểm cần kiểm thử:
- Connector chỉ phát row đã commit.
- Offset/checkpoint được lưu và khôi phục đúng.
- Connector restart không bỏ qua event.
- Replay từ offset cũ có thể tạo duplicate và consumer xử lý an toàn.
- Transaction log không bị giữ vô hạn khi connector lag.
- Schema change không làm connector mất khả năng đọc.
- Snapshot ban đầu không phát lại hoặc bỏ sót dữ liệu ngoài ý muốn.
- Failover database không làm mất hoặc lặp event ngoài semantics đã định.

CDC không loại bỏ bài toán at-least-once. Nếu connector phát message rồi crash trước khi checkpoint, nó có thể phát lại. Cần dùng event ID ổn định và consumer idempotency.

Khi database failover, cần xác minh replication mode và durability của commit. Nếu transaction đã được client xác nhận nhưng failover làm mất dữ liệu trong giới hạn RPO, outbox row cũng có thể mất cùng business update. Đó là rủi ro của database durability, không phải lỗi relay đơn thuần.

## 11. Thứ tự sự kiện theo aggregate

Broker thường bảo đảm thứ tự trong phạm vi partition hoặc key nhất định, không tự bảo đảm thứ tự toàn cục giữa mọi event. Nếu nhiều relay worker xử lý song song, event của cùng một aggregate có thể được publish sai thứ tự nếu không có cơ chế phối hợp.

Ví dụ:
- Order version 1: OrderCreated.
- Order version 2: AddressChanged.
- Order version 3: OrderCancelled.

Nếu OrderCancelled đến trước AddressChanged, consumer có thể cập nhật trạng thái không đúng hoặc từ chối event hợp lệ.

Các cách giữ thứ tự:
- Dùng aggregate_id làm message key để event cùng aggregate vào cùng partition.
- Ghi aggregate_seq tăng đơn điệu trong cùng transaction.
- Relay chỉ publish event kế tiếp của aggregate sau khi event trước được xác nhận.
- Chia partition theo aggregate và dùng một consumer order phù hợp.
- Consumer kiểm tra sequence và xử lý gap hoặc duplicate theo policy.

Không cần thứ tự toàn cục nếu nghiệp vụ chỉ yêu cầu thứ tự theo từng aggregate. Giữ thứ tự toàn cục làm giảm concurrency và throughput. Xác định ordering contract trước khi chọn kiến trúc.

## 12. Idempotency và deduplication ở consumer

Consumer có thể nhận cùng event nhiều lần do retry, replay hoặc failover. Xử lý idempotent nghĩa là áp dụng event lặp không làm thay đổi kết quả nghiệp vụ ngoài ý muốn.

Một bảng inbox/deduplication có thể lưu event đã xử lý:

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(100) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Consumer xử lý trong một transaction database:
1. Thử insert (consumer_name, event_id).
2. Nếu unique conflict, event đã được xử lý; bỏ qua tác động lặp.
3. Nếu insert mới, áp dụng business update.
4. Commit cả deduplication record và business update cùng transaction.
5. Chỉ ACK message sau khi transaction commit theo semantics của broker.

Nếu deduplication record commit tách khỏi business update, crash có thể tạo một trong hai trạng thái nguy hiểm: event bị đánh dấu đã xử lý nhưng business update chưa commit; hoặc business update commit nhưng deduplication record chưa có và event replay gây tác động trùng.

Nếu consumer gọi tiếp một hệ thống ngoài, transaction local không bao phủ side effect đó. Cần idempotency key ở downstream, một outbox thứ hai hoặc cơ chế reconciliation phù hợp.

## 13. Event schema và tương thích khi triển khai

Outbox record có thể tồn tại lâu hơn một phiên bản ứng dụng. Relay hoặc consumer có thể xử lý event được tạo bởi phiên bản cũ sau khi deployment mới hoàn tất.

Cần quản lý:
- Event type và schema version.
- Quy tắc thêm field tương thích.
- Cách xử lý field thiếu hoặc enum mới.
- Consumer hỗ trợ đồng thời schema cũ và mới trong giai đoạn rolling.
- Phiên bản serializer và content type.
- Cách xử lý event không thể parse.
- Retention của schema registry nếu có.

Không thay đổi semantics của một event type mà không có versioning hoặc migration plan. Một consumer không hiểu event không nên ACK như đã xử lý. Có thể đưa message vào retry hoặc dead-letter theo policy, nhưng phải cảnh báo và giữ bằng chứng.

## 14. Backlog, retry và poison event

Khi broker hoặc consumer chậm, outbox backlog tăng. Relay có thể retry các lỗi tạm thời, nhưng một record luôn lỗi (poison event) có thể chiếm slot hoặc làm chặn thứ tự của aggregate.

Chính sách cần xác định:
- Retryable error và permanent error.
- Backoff, jitter và max attempts.
- Next attempt time.
- Dead-letter hoặc quarantine state.
- Cách sửa dữ liệu/schema và replay an toàn.
- Có cho phép bỏ qua event lỗi để tiếp tục aggregate hay không.
- Cách giữ thứ tự khi một event bị quarantine.
- Cảnh báo theo tuổi record cũ nhất và backlog growth.

Không xóa record lỗi chỉ để backlog giảm. Một event bị bỏ có thể làm mất thay đổi nghiệp vụ ở consumer. Nếu có thao tác skip hoặc tombstone, phải ghi audit và xác định cách consumer hội tụ lại.

Backlog age thường hữu ích hơn chỉ đếm số row. Một hàng đợi 10.000 event được xử lý trong vài giây có thể ít nghiêm trọng hơn 20 event quan trọng đã chờ hàng giờ.

## 15. Đo thời điểm phát và độ trễ outbox

Để kiểm thử event publication timing, cần ghi các timestamp và đo từng khoảng:

- Outbox age: thời gian từ outbox commit tới thời điểm relay claim.
- Publish duration: thời gian từ publish start tới broker acknowledgement.
- Marking delay: thời gian từ broker acknowledgement tới cập nhật published state.
- Consumer lag: thời gian từ broker publish/record timestamp tới consumer receive.
- Processing duration: thời gian từ consumer receive tới consumer commit.
- End-to-end lag: thời gian từ business commit tới business effect ở consumer.

Ví dụ event có:
- occurred_at: 10:00:00.000.
- outbox_committed_at: 10:00:00.025.
- broker_acked_at: 10:00:00.180.
- consumer_received_at: 10:00:00.240.
- consumer_committed_at: 10:00:00.310.

Trong ví dụ, outbox-to-broker lag là 155 ms; end-to-end từ outbox commit tới consumer commit là 285 ms. Chỉ số phải dùng timestamp đáng tin và đồng bộ. Nếu database, relay, broker và consumer có clock skew, phép trừ timestamp có thể sai hoặc âm. Ưu tiên đo elapsed time trong cùng tiến trình khi có thể, đồng thời giám sát clock synchronization.

Không nhầm occurred_at với commit time. Event có thể được tạo trong transaction trước khi commit; nếu transaction bị giữ lâu, khoảng cách giữa occurred_at và commit lớn. Đặt tên trường theo ý nghĩa rõ ràng.

## 16. SLI/SLO cho outbox và event pipeline

Có thể định nghĩa các SLI riêng:

| SLI | Cách đo | Ý nghĩa |
|---|---|---|
| Outbox persistence success | Tỷ lệ business transaction cần event có outbox row cùng commit | Không mất ý định phát |
| Publish completion ratio | Tỷ lệ event đã commit được broker xác nhận trong cửa sổ | Năng lực relay |
| Outbox age | Tuổi record pending lâu nhất hoặc phân vị | Backlog và chậm phát |
| Publish latency | Outbox commit đến broker ack | Độ trễ phát |
| Consumer processing latency | Broker publish/receive đến consumer commit | Độ trễ tác động |
| Duplicate rate | Tỷ lệ event ID được nhận lặp | Retry/replay behavior |
| Ordering violation | Số aggregate sequence bị đảo hoặc gap không giải quyết | Tính đúng thứ tự |
| End-to-end completion | Tỷ lệ nghiệp vụ downstream hoàn tất đúng hạn | Kết quả người dùng/nghiệp vụ |

SLO cần nêu rõ cửa sổ, mẫu số, phạm vi event type và cách xử lý event bị quarantine. Ví dụ, “99% event được consumer commit trong 30 giây” phải nói rõ bắt đầu tính từ outbox commit hay broker ack.

Không dùng average latency một mình. p95/p99 và oldest pending age giúp phát hiện đuôi dài. Tách metric theo event type hoặc priority khi cần, nhưng tránh nhãn không giới hạn như event ID.

## 17. Kịch bản fault injection: crash tại các ranh giới quan trọng

Fault injection nên nhắm đúng các khoảng thời gian có thể tạo trạng thái không chắc chắn.

| Điểm crash | Trạng thái có thể xảy ra | Kết quả mong đợi sau phục hồi |
|---|---|---|
| Trước business commit | Không có business update, không có outbox | Không phát event |
| Sau outbox insert nhưng trước commit | Transaction chưa commit | Không relay event |
| Ngay sau commit | Business state và outbox tồn tại | Relay phát event sau restart |
| Sau claim, trước publish | Row đang leased/claimed | Lease hết hạn hoặc claim được phục hồi |
| Trong lúc publish, chưa rõ broker nhận chưa | Kết quả publish không xác định | Retry có thể tạo duplicate; consumer idempotent |
| Sau broker ack, trước mark published | Broker có event, row vẫn pending | Relay có thể phát lại; dedup xử lý |
| Sau mark published | Row đã ghi nhận publish | Không phát lại trừ replay có chủ đích |
| Consumer nhận, trước business commit | Message chưa được ACK đúng thời điểm | Broker redelivery; consumer xử lý lại an toàn |
| Consumer commit, trước ACK | Business state đã đổi, broker có thể giao lại | Inbox/dedup ngăn tác động lặp |

Mỗi lần thử cần dùng run ID, event ID và aggregate ID riêng. Ghi rõ fault requested, fault confirmed, process restart và fault removed. Không chỉ kill process rồi nhìn log; phải đối chiếu database, broker và consumer state.

## 18. Kiểm thử broker outage và relay recovery

Một kịch bản cơ bản:
1. Tạo workload tạo nghiệp vụ và outbox event ổn định.
2. Ghi baseline của outbox age, publish latency và consumer lag.
3. Chặn kết nối relay tới broker hoặc làm broker từ chối publish trong môi trường thử.
4. Xác minh business transaction vẫn commit cùng outbox row nếu contract cho phép tiếp nhận.
5. Quan sát retry, backoff, attempts và backlog age.
6. Xác minh relay không đánh dấu published khi chưa có broker acknowledgement.
7. Khôi phục broker.
8. Theo dõi relay drain backlog có kiểm soát.
9. Xác minh consumer hoàn tất và không mất event.
10. Đối chiếu business state với event và downstream state.

Điều kiện đạt:
- Business state và outbox row vẫn nhất quán.
- Pending rows không bị xóa hoặc đánh dấu sai.
- Retry có giới hạn và không tạo request storm.
- Backlog được xử lý trong recovery objective đã định.
- Duplicate được consumer xử lý an toàn.
- Event ordering theo aggregate được giữ.
- Không có event bị mất hoặc downstream state sai.

Nếu broker outage kéo dài hơn retention hoặc disk capacity, cần kiểm thử admission control. Hệ thống có thể phải từ chối một số nghiệp vụ khi không còn khả năng lưu outbox an toàn hoặc database sắp đầy.

## 19. Kiểm thử database failover và RPO

Outbox phụ thuộc vào durability của database chứa business state. Khi database failover, cần xác minh các transaction đã được xác nhận có còn tồn tại theo RPO và replication policy.

Kịch bản:
1. Ghi một tập giao dịch có event ID và commit marker.
2. Xác nhận client nhận commit thành công.
3. Kích hoạt failover database theo quy trình thử nghiệm.
4. Kết nối relay với primary mới.
5. Đối chiếu business rows và outbox rows theo cùng transaction.
6. Xác minh không có trạng thái business tồn tại mà thiếu outbox, hoặc outbox tồn tại mà business state không có.
7. Đo số transaction mất trong giới hạn RPO đã định.
8. Khởi động relay và xác minh event được phát.
9. Đối chiếu consumer state và duplicate.

Nếu database replication bất đồng bộ, một transaction đã được primary xác nhận có thể chưa có trên replica khi failover. Mức mất dữ liệu phụ thuộc durability mode và RPO. Outbox không thể phục hồi một transaction mà database đã mất; business update và outbox row thường mất cùng nhau nếu chúng ở cùng transaction. Kết luận phải ghi rõ RPO thực tế và các commit được xác nhận có bị mất hay không.

## 20. Kiểm thử relay failover và nhiều worker

Nếu có nhiều relay instance, cần tránh hai worker cùng xử lý một row theo cách không kiểm soát. Tuy nhiên, ngay cả khi claim đúng, duplicate vẫn có thể xảy ra ở ranh giới broker ack/database update.

Các ca:
- Hai relay khởi động cùng lúc và claim cùng batch.
- Relay owner crash khi lease còn hiệu lực.
- Lease hết hạn trong khi worker cũ vẫn đang chạy.
- Worker cũ publish sau khi worker mới đã claim.
- Database connection mất sau broker ack.
- Relay restart với batch đang xử lý.
- Một worker chậm giữ claim lâu làm backlog tăng.
- Autoscaling tăng/giảm số relay trong lúc tải cao.

Điều kiện đạt:
- Claim/lease ngăn xử lý đồng thời không hợp lệ.
- Fencing token hoặc cơ chế owner validation ngăn worker cũ cập nhật trạng thái sau khi mất quyền.
- Duplicate publish được xử lý ở consumer.
- Không mất record khi relay restart.
- Throughput và backlog ổn định khi số worker thay đổi.
- Event ordering theo aggregate không bị phá vỡ.

Không dùng database lock dài trong lúc publish nếu điều đó làm transaction và lock contention tăng. Cần kiểm tra cơ chế claim đúng theo database cụ thể.

## 21. Consumer lag, redelivery và xử lý poison event

Một event đã được broker xác nhận vẫn có thể chờ lâu trước khi consumer xử lý. Theo dõi consumer lag, partition lag, queue depth và tuổi message cũ nhất.

Kiểm thử:
- Consumer dừng trong lúc relay vẫn publish.
- Consumer restart khi đang xử lý message.
- Consumer xử lý lâu hơn visibility/ack deadline.
- Một event có schema không hợp lệ.
- Downstream dependency của consumer bị lỗi.
- Consumer commit database thành công nhưng ACK bị mất.
- Consumer nhận duplicate sau replay.

Điều kiện đạt:
- Message chưa xử lý được giao lại theo semantics.
- Consumer không ACK trước khi tác động bền vững.
- Inbox/dedup bảo vệ side effect khỏi duplicate.
- Poison event được quarantine/dead-letter có audit.
- Event bị giữ lại không làm mất thứ tự quan trọng mà không có policy.
- Sau phục hồi, consumer lag trở về ngưỡng và downstream state hội tụ.

## 22. Retention, cleanup và vận hành outbox lớn

Outbox có thể tăng liên tục nếu relay chậm hoặc cleanup không hoạt động. Bảng lớn làm tăng index, backup, replication lag và thời gian truy vấn. Cần có retention policy phù hợp với yêu cầu audit, replay và điều tra.

Các điểm cần định nghĩa:
- Giữ record đã publish trong bao lâu.
- Giữ record failed/quarantined bao lâu.
- Có archive trước khi xóa không.
- Cleanup theo batch hay partition drop.
- Cleanup có tranh chấp với relay không.
- Có giữ payload đầy đủ hay chỉ metadata sau publish.
- Cần replay từ outbox hay từ broker/archive.
- Quy trình xóa tuân thủ retention và privacy policy thế nào.

Không xóa pending event chỉ vì quá tuổi. Pending có thể là bằng chứng duy nhất cho một thay đổi nghiệp vụ cần phát. Với record lỗi vĩnh viễn, cần quarantine và quy trình xử lý có audit.

Kiểm thử cleanup dưới tải:
- Relay đang đọc trong khi cleanup chạy.
- Record vừa được publish chuyển trạng thái đồng thời với cleanup.
- Batch cleanup bị crash giữa chừng.
- Partition archive và retention không làm mất record chưa publish.
- Index và query plan vẫn đáp ứng khi bảng lớn.

## 23. Ví dụ end-to-end: tạo đơn và phát OrderCreated

Giả sử Order service lưu đơn hàng trong database và cần phát OrderCreated cho Inventory và Notification.

### Khi tạo đơn

1. Client gửi CreateOrder với idempotency key.
2. Service mở transaction.
3. Insert order với trạng thái CREATED.
4. Insert outbox row với event ID, aggregate ID và sequence.
5. Commit transaction.
6. API trả order ID và trạng thái đã ghi nhận.

Tại bước 5, order và outbox phải cùng bền vững. API có thể trả thành công nếu hợp đồng chỉ yêu cầu tạo đơn và lưu ý định phát event.

### Khi relay phát event

1. Relay claim outbox row.
2. Serialize event theo schema version.
3. Publish với message key là order ID.
4. Chờ broker acknowledgement.
5. Cập nhật published status và timestamp.
6. Ghi metric publish latency và attempts.

### Khi consumer xử lý

1. Inventory consumer nhận OrderCreated.
2. Kiểm tra event ID trong inbox/dedup table.
3. Giữ hàng theo order ID.
4. Commit inventory update và processed event trong cùng transaction.
5. ACK message.
6. Notification consumer xử lý độc lập theo idempotency policy.

### Khi lỗi

Nếu relay crash sau broker ack nhưng trước khi mark published, event có thể được phát lại. Consumer phải không giữ hàng hai lần. Nếu broker outage, outbox backlog tăng nhưng order đã commit vẫn có event bền vững để phát sau. Nếu database failover làm mất commit ngoài RPO, cần ghi nhận business transaction và outbox cùng bị ảnh hưởng theo durability semantics.

### Điều kiện đạt

- Mỗi order commit có đúng event cần thiết trong outbox.
- Không có event cho transaction rollback.
- Mọi event pending được phát sau phục hồi.
- Duplicate không tạo reservation hoặc notification ngoài ý muốn.
- Thứ tự event theo order được giữ.
- Publish và consumer latency nằm trong SLO.
- Order, inventory và event ledger hội tụ sau recovery.

## 24. Bộ bằng chứng và báo cáo kiểm thử

Một báo cáo cần nối business transaction, outbox, broker và consumer bằng định danh ổn định.

Thu thập:
- Run ID, event ID, aggregate ID và aggregate sequence.
- Business transaction ID hoặc command ID.
- Thời điểm transaction start/commit/rollback.
- Outbox row status, attempts, claim owner và lease.
- Publish start, broker ack và published update.
- Broker partition/offset hoặc message reference.
- Consumer receive, dedup result và commit.
- Downstream business state sau xử lý.
- Outbox backlog count, oldest age và publish latency.
- Consumer lag, retry và dead-letter count.
- Database failover timeline, replication lag và RPO evidence.
- Fault requested/confirmed/removed.
- Log, trace và metric có cùng time window.

Báo cáo cần phân biệt:
- **Persisted:** business state và outbox đã commit.
- **Published:** broker đã xác nhận theo cấu hình producer.
- **Consumed:** consumer đã nhận.
- **Applied:** tác động nghiệp vụ của consumer đã commit.
- **Reconciled:** trạng thái cuối giữa các hệ thống đã được đối chiếu.

Không gọi một event là hoàn tất end-to-end chỉ vì nó có published_at. Cũng không coi consumer nhận message là đã áp dụng nghiệp vụ.

## 25. Checklist hoàn tất kiểm thử transactional outbox

- [ ] Business update và outbox insert cùng một database transaction.
- [ ] Transaction rollback không để lại business state hoặc event nửa vời.
- [ ] Event ID ổn định qua mọi lần retry.
- [ ] Relay chỉ claim record đã commit.
- [ ] Claim/lease và nhiều worker không tạo cập nhật trạng thái cạnh tranh.
- [ ] Relay chỉ mark published sau broker acknowledgement hợp lệ.
- [ ] Crash sau broker ack được kiểm thử và duplicate được xử lý.
- [ ] Consumer dedup và business update cùng transaction khi có thể.
- [ ] ACK chỉ sau khi tác động bền vững theo contract.
- [ ] Ordering theo aggregate và sequence được xác minh.
- [ ] Broker outage tạo backlog có giới hạn và phục hồi được.
- [ ] Database failover được đánh giá theo durability và RPO.
- [ ] Relay failover và lease expiry không làm mất event.
- [ ] Consumer lag, poison event và dead-letter được quan sát.
- [ ] Retention/cleanup không xóa pending event.
- [ ] Publish latency và end-to-end processing latency đáp ứng SLO.
- [ ] Bằng chứng phân biệt persisted, published, consumed và applied.

Transactional outbox bảo vệ mối liên hệ giữa thay đổi nghiệp vụ và ý định phát sự kiện bằng cách lưu chúng trong cùng transaction database. Relay và broker xử lý việc truyền event sau commit, nên phải chấp nhận retry và thiết kế duplicate handling. Khi các mốc commit, publish, consume và apply được đo riêng; khi crash, broker outage, database failover và relay failover được kiểm thử; và khi consumer state được đối soát sau phục hồi, nhóm có thể chứng minh event không bị mất trong phạm vi durability đã cam kết và độ trễ phát nằm trong SLO.
