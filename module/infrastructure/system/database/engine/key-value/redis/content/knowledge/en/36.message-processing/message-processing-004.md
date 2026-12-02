# Xử lý ít nhất một lần và khử xử lý trùng

## Mục tiêu và tình huống

Trong chương **Xử lý thông điệp**, bài này giải thích cách xây consumer Redis có thể phục hồi sau lỗi mà không nhân đôi tác động nghiệp vụ. Trọng tâm là Redis Streams, consumer group, định danh sự kiện và thiết kế idempotency; List và Pub/Sub được dùng để làm rõ giới hạn của từng cơ chế.

Giả sử một dịch vụ Java nhận sự kiện `OrderConfirmed` để cập nhật bảng tổng hợp đơn hàng. Worker đã cập nhật database nhưng chết trước khi xác nhận với Redis. Worker khác nhận lại sự kiện. Nếu mỗi lần nhận đều tăng bộ đếm, một đơn bị tính hai lần. Nếu xác nhận trước khi cập nhật, một lần crash có thể làm đơn không được tính.

Hai yêu cầu phải cùng được giải quyết:

- **Không bỏ quên công việc chưa hoàn tất:** cho phép nhận lại sau lỗi.
- **Không lặp tác động đã hoàn tất:** nhận diện sự kiện và áp dụng thay đổi an toàn khi thử lại.

Sau bài học, bạn có thể xác định các cửa sổ lỗi, tổ chức vòng đọc và phục hồi Streams, đặt phạm vi khóa khử trùng, kết hợp inbox với transaction và thiết kế thời gian giữ dấu đã xử lý.

Các ví dụ Redis dùng tập lệnh có trên Redis 6.2 trở lên để sử dụng `XAUTOCLAIM`. Lệnh CLI dành cho môi trường thử nghiệm, nhập trong phiên tương tác `redis-cli`. ID entry hiển thị là ví dụ; khi chạy hãy dùng ID thật Redis trả về.

## 1. “Ít nhất một lần” nói về điều gì?

### 1.1. Giao nhận khác xử lý

Một message có thể đi qua nhiều mốc:

```text
Producer tạo sự kiện
    -> Redis nhận dữ liệu
    -> Redis giao entry cho worker
    -> worker thực hiện tác động nghiệp vụ
    -> worker xác nhận hoàn tất với Redis
```

**At-least-once delivery** là hướng thiết kế cho phép giao lại message khi chưa có xác nhận hoàn tất. Consumer vì vậy có thể chạy nhiều lần cho cùng sự kiện. **At-least-once processing** còn cần ứng dụng tiếp tục retry đúng cách và có khả năng hoàn tất tác vụ; chỉ nhận được payload không chứng minh đã xử lý thành công.

Bảo đảm này có điều kiện: message phải còn tồn tại, có chính sách phục hồi, không bị bỏ bởi retention, và hệ thống đủ khả năng tiếp tục làm việc. Một sự kiện luôn gây lỗi không tự thành công chỉ nhờ retry vô hạn.

**Idempotency** nghĩa là áp dụng lại cùng một yêu cầu không tạo thêm tác động nghiệp vụ ngoài kết quả đã có. **Deduplication**, hay khử trùng, thường là cơ chế nhận diện lần lặp để bỏ qua việc tạo tác động mới. Khử trùng có thể giúp triển khai idempotency, nhưng một bộ nhớ tạm chứa ID không tự tạo ra bảo đảm đầu cuối.

### 1.2. Phạm vi của từng cơ chế Redis

| Cơ chế | Điều xảy ra sau khi đọc | Muốn phục hồi thì cần gì? |
|---|---|---|
| List với `BLPOP` | Phần tử bị lấy khỏi List | Nguồn tái tạo hoặc cơ chế ứng dụng khác; không có ack sẵn |
| List với `BLMOVE` sang processing List | Job vẫn nằm trong danh sách đang xử lý | Metadata sở hữu, reaper, retry và xác nhận do ứng dụng xây |
| Pub/Sub | Gửi tới subscriber đang lắng nghe | Không có lịch sử phát lại của channel |
| Streams với consumer group | Entry có thể được ghi nhận là pending | Ack sau thành công, đọc pending và claim phần việc bị bỏ lại |

Mẫu processing List được mô tả tại [LMOVE](https://redis.io/docs/latest/commands/lmove/). Pub/Sub có ngữ nghĩa at-most-once và không cung cấp phát lại khi subscriber bỏ lỡ; xem [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/). Streams cung cấp thông tin cần thiết để xây cơ chế giao lại, không tự làm cho tác động bên ngoài Redis trở nên nguyên tử.

## 2. Vì sao xử lý trùng là tình huống bình thường?

### 2.1. Producer không biết enqueue đã thành công hay chưa

```text
Producer       Redis
   | XADD        |
   |------------>|
   |             | đã thêm entry
   |   mất phản hồi
   X<------------|
```

Producer thấy timeout nhưng entry có thể đã tồn tại. Nếu retry bằng `XADD ... *`, Redis có thể tạo entry mới với ID khác. Vì vậy, hai ID Stream khác nhau vẫn có thể mang cùng một sự kiện nghiệp vụ.

### 2.2. Consumer chết sau tác động nhưng trước ack

```text
Worker A           Database           Redis
   | cập nhật          |                 |
   |------------------>|                 |
   |<------ commit ----|                 |
   X chết trước XACK                     |
                                         |
Worker B claim cùng entry <--------------|
   | áp dụng lại?                        |
```

Redis chỉ biết entry chưa được ack; Redis không thể tự biết database đã commit. Giao lại là hành vi cần thiết để tránh bỏ quên công việc, nhưng gây trùng nếu consumer không được thiết kế để xử lý lại.

### 2.3. Worker chậm và worker phục hồi chạy đồng thời

Worker A bị dừng lâu do GC hoặc lời gọi phụ thuộc chậm. Worker B thấy entry quá idle và claim. A sau đó tiếp tục chạy. Claim thay đổi ownership trong Redis nhưng không hủy được đoạn mã hoặc lời gọi từ xa A đang thực hiện.

`XAUTOCLAIM` dùng thời gian idle để chuyển pending phù hợp sang consumer khác; đây không phải bằng chứng tiến trình cũ đã chết. Xem [XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/).

### 2.4. Ack cũng có thể có kết quả chưa rõ

`XACK` đã được Redis thực hiện nhưng phản hồi về client bị mất. Worker thử ack lại có thể nhận `0` vì entry không còn pending. Giá trị đó không tự chứng minh tác động nghiệp vụ đã thành công; ứng dụng phải biết từ kết quả xử lý của chính mình. `XACK` loại ID khỏi Pending Entries List của group, không phải giao dịch với hệ thống bên ngoài. Xem [XACK](https://redis.io/docs/latest/commands/xack/).

## 3. Mô hình trạng thái và thứ tự thao tác

Có thể mô hình hóa một lần xử lý như sau:

```mermaid
stateDiagram-v2
    [*] --> ChuaGiao
    ChuaGiao --> Pending: XREADGROUP
    Pending --> DangXuLy: worker bắt đầu
    DangXuLy --> DaCommit: tác động và dấu xử lý commit
    DaCommit --> DaAck: XACK
    DangXuLy --> Pending: lỗi hoặc worker chết
    DaCommit --> Pending: worker chết trước ack
    Pending --> DangXuLy: đọc lại hoặc claim
    DaAck --> [*]
```

`DaCommit` là trạng thái trong mô hình ứng dụng, không phải trạng thái Redis tự quan sát. Khi một entry quay lại sau commit, consumer tra dấu bền để kết luận tác động đã hoàn tất rồi ack entry đó.

Thứ tự chuẩn cho tác động lưu trong một database có transaction:

```text
nhận message
    -> xác minh định danh và payload
    -> trong cùng transaction:
           ghi dấu sự kiện chưa từng xử lý
           áp dụng thay đổi nghiệp vụ nếu là lần đầu
    -> commit
    -> XACK
```

| Điểm lỗi | Kết quả mong muốn khi nhận lại |
|---|---|
| Trước transaction | Chưa có tác động; xử lý bình thường |
| Sau ghi dấu nhưng trước commit | Transaction rollback; được phép thử lại |
| Sau thay đổi nghiệp vụ nhưng trước commit | Cả dấu và thay đổi cùng rollback |
| Sau commit nhưng trước ack | Nhận diện đã xử lý, không tạo tác động mới, rồi ack |
| Sau ack nhưng mất phản hồi | Retry ack an toàn theo hợp đồng; không chạy lại nghiệp vụ chỉ vì ack timeout |

Nếu commit timeout, kết quả có thể chưa rõ. Không được suy từ exception rằng database chắc chắn rollback. Lần xử lý sau dùng cùng định danh và ràng buộc duy nhất để xác định kết quả, thay vì tạo một event ID mới.

## 4. Định danh đúng trước khi chọn nơi lưu dấu

Một envelope có thể gồm:

```json
{
  "eventId": "evt-8f0f2c",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "aggregateId": "order-42",
  "aggregateVersion": 7,
  "occurredAt": "2026-11-29T08:30:00Z",
  "traceId": "trace-a93b",
  "data": {
    "customerId": "customer-17"
  }
}
```

Các trường có vai trò khác nhau:

| Trường | Vai trò |
|---|---|
| `eventId` | Nhận diện cùng một sự kiện qua retry, giao lại và chuyển tiếp |
| Stream entry ID | Nhận diện một entry trong một Stream; dùng để đọc và ack |
| `aggregateId` | Nhận diện đối tượng nghiệp vụ liên quan |
| `aggregateVersion` | Hỗ trợ kiểm tra thứ tự hoặc phiên bản của đối tượng |
| `traceId` | Theo dõi một luồng thực thi; không mặc định dùng để khử trùng |
| `schemaVersion` | Chọn cách giải mã payload |

Producer phải giữ nguyên `eventId` khi gửi lại cùng một sự kiện. Sinh ID mới ở mỗi lần retry làm consumer hiểu đó là các sự kiện độc lập. Định danh nên được lưu cùng bản ghi nguồn hoặc outbox để còn dùng được sau khi producer restart.

Không khử trùng chỉ bằng hash của toàn bộ payload: hai sự kiện hợp lệ có thể có nội dung giống nhau, còn cùng sự kiện có thể đổi cách biểu diễn JSON. Hash có thể hỗ trợ phát hiện trường hợp cùng ID nhưng payload mâu thuẫn, với quy tắc chuẩn hóa được định nghĩa rõ.

### Phạm vi khử trùng

Nếu dịch vụ tổng hợp và dịch vụ gửi thông báo đều cần xử lý `evt-8f0f2c`, chúng không nên chặn nhau bằng một marker toàn cục “event này đã xử lý”. Khóa logic thường là:

```text
(handler hoặc mục đích tác động, eventId)
```

Ví dụ `order-summary + evt-8f0f2c` độc lập với `customer-notification + evt-8f0f2c`. Tránh đưa consumer name tạm thời vào phạm vi: hai worker của cùng handler phải chia sẻ cùng hàng rào khử trùng.

Khi thay đổi phiên bản handler hoặc replay lịch sử, cần quyết định rõ giữ cùng tác động hay tạo một kết quả mới. Tự đổi prefix marker để “chạy lại cho sạch” có thể lặp tác động ra ngoài.

## 5. Tổ chức giao lại với Redis Streams

### 5.1. Đọc mới và giữ pending

Khởi tạo trên namespace thử nghiệm mới:

```text
XGROUP CREATE demo:{orders}:events order-summary 0 MKSTREAM
XADD demo:{orders}:events * eventId evt-501 orderId order-42 eventType OrderConfirmed
XREADGROUP GROUP order-summary worker-a COUNT 10 BLOCK 5000 STREAMS demo:{orders}:events >
```

`>` đọc entry chưa từng được giao cho group. Theo cách đọc thông thường, Redis thêm entry được giao vào **Pending Entries List**, viết tắt **PEL**. Không dùng `NOACK` nếu cần theo dõi công việc chưa hoàn tất. `BLOCK 5000` chờ tối đa 5.000 mili giây khi phù hợp; timeout đọc không đồng nghĩa có lỗi nghiệp vụ. Xem [XREADGROUP](https://redis.io/docs/latest/commands/xreadgroup/).

Sau commit thành công, ack ID thật nhận được:

```text
XACK demo:{orders}:events order-summary 1730000000000-0
```

Ack chỉ tác động PEL của group này. Payload vẫn có thể nằm trong Stream để phục vụ group khác hoặc đọc lại; xem [XACK](https://redis.io/docs/latest/commands/xack/).

### 5.2. Đọc pending và phục hồi worker khác

Kiểm tra:

```text
XPENDING demo:{orders}:events order-summary
XPENDING demo:{orders}:events order-summary - + 10
```

Dạng chi tiết hỗ trợ quan sát consumer sở hữu, idle và delivery count; xem [XPENDING](https://redis.io/docs/latest/commands/xpending/).

Đọc pending của cùng tên consumer:

```text
XREADGROUP GROUP order-summary worker-a COUNT 10 STREAMS demo:{orders}:events 0
```

Để nhận phần việc quá idle do consumer khác để lại:

```text
XAUTOCLAIM demo:{orders}:events order-summary worker-b 60000 0-0 COUNT 10
```

Ứng dụng phải xử lý các entry trả về, rồi tiếp tục scan bằng cursor được trả về. Khi cursor là `0-0`, một lượt scan kết thúc; điều đó không có nghĩa mọi pending đã được xử lý. Sau một khoảng thời gian, lại scan để phát hiện entry mới quá hạn. Cấu trúc phản hồi có khác biệt theo phiên bản; hãy dùng client tương thích. Xem [XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/).

Ngưỡng 60 giây chỉ là số minh họa. Chọn ngưỡng dựa trên thời gian xử lý, timeout của phụ thuộc và độ gián đoạn có thể xảy ra. Reclaim quá sớm làm tăng xử lý đồng thời; reclaim quá muộn kéo dài phục hồi.

### 5.3. Đừng chỉ viết vòng đọc `>`

Một worker hoàn chỉnh cần ba đường vào cùng hàm xử lý idempotent:

```text
entry mới từ > --------------------\
                                    -> handle(event) -> commit hoặc nhận diện trùng -> ack
pending của consumer hiện tại ------/
entry nhận lại bằng claim ----------/
```

Nếu chỉ đọc mới, entry pending của worker đã chết có thể nằm lại dù worker mới vẫn xử lý bình thường. Nếu chỉ reclaim mà không quản lý retry/backoff, một message luôn lỗi có thể bị thử lại liên tục.

## 6. Inbox trong cùng database với tác động nghiệp vụ

### 6.1. Vì sao dùng chung transaction?

Một bảng **inbox** ghi những sự kiện handler đã áp dụng. Ràng buộc duy nhất là hàng rào chống hai worker cùng tạo tác động cho một định danh.

Ví dụ PostgreSQL:

```sql
CREATE TABLE processed_event (
    handler_name varchar(100) NOT NULL,
    event_id varchar(200) NOT NULL,
    payload_hash varchar(64) NOT NULL,
    processed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (handler_name, event_id)
);

CREATE TABLE order_summary (
    order_id varchar(200) PRIMARY KEY,
    observed_events bigint NOT NULL
);
```

`payload_hash` trong ví dụ là SHA-256 dạng hex của nội dung chuẩn hóa theo hợp đồng. Nó dùng để phát hiện ID bị tái sử dụng cho nội dung khác; định danh chính vẫn là cặp handler và event ID.

Trong một transaction:

```sql
INSERT INTO processed_event (handler_name, event_id, payload_hash)
VALUES ('order-summary', 'evt-501', 'HASH_DA_TINH')
ON CONFLICT (handler_name, event_id) DO NOTHING;
```

Nếu đã thêm một hàng, thực hiện thay đổi nghiệp vụ. Nếu không thêm hàng vì xung đột, đọc dấu hiện có, xác minh hash rồi coi là lần giao lại. `ON CONFLICT DO NOTHING` và ràng buộc mục tiêu được mô tả trong [PostgreSQL INSERT](https://www.postgresql.org/docs/current/sql-insert.html).

Dấu xử lý và thay đổi nghiệp vụ phải commit cùng nhau. Transaction bao gói các thay đổi theo nguyên tắc hoàn tất cùng nhau hoặc không áp dụng; xem [PostgreSQL Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html).

Không dùng quy trình `SELECT chưa có -> xử lý -> INSERT marker` nếu thiếu ràng buộc duy nhất và transaction phù hợp. Hai worker có thể cùng đọc “chưa có”, rồi cùng tạo tác động.

### 6.2. Ví dụ JDBC cho PostgreSQL

Đoạn Java sau minh họa phần tác động trong database. Nó dùng `DataSource` đã được cấu hình, transaction isolation `READ_COMMITTED` hoặc một cấu hình tương thích với luồng xử lý, và cú pháp PostgreSQL. Các lớp Redis client được đặt ở ngoài hàm để ranh giới transaction rõ ràng.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLTransientException;

public final class OrderSummaryHandler {
    private static final String HANDLER = "order-summary";

    public record Event(String eventId, String orderId, String payloadHash) {}

    public enum Outcome { APPLIED, ALREADY_APPLIED }

    public static Outcome applyOnce(DataSource dataSource, Event event)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int inserted;
                try (PreparedStatement statement = connection.prepareStatement("""
                    INSERT INTO processed_event
                        (handler_name, event_id, payload_hash)
                    VALUES (?, ?, ?)
                    ON CONFLICT (handler_name, event_id) DO NOTHING
                    """)) {
                    statement.setString(1, HANDLER);
                    statement.setString(2, event.eventId());
                    statement.setString(3, event.payloadHash());
                    inserted = statement.executeUpdate();
                }

                if (inserted == 0) {
                    verifyExistingHash(connection, event);
                    connection.commit();
                    return Outcome.ALREADY_APPLIED;
                }

                try (PreparedStatement statement = connection.prepareStatement("""
                    INSERT INTO order_summary (order_id, observed_events)
                    VALUES (?, 1)
                    ON CONFLICT (order_id) DO UPDATE
                    SET observed_events = order_summary.observed_events + 1
                    """)) {
                    statement.setString(1, event.orderId());
                    statement.executeUpdate();
                }

                connection.commit();
                return Outcome.APPLIED;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static void verifyExistingHash(Connection connection, Event event)
            throws SQLException {
        try (PreparedStatement statement = connection.prepareStatement("""
            SELECT payload_hash FROM processed_event
            WHERE handler_name = ? AND event_id = ?
            """)) {
            statement.setString(1, HANDLER);
            statement.setString(2, event.eventId());
            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    throw new SQLTransientException("Retry inbox transaction");
                }
                if (!event.payloadHash().equals(result.getString(1))) {
                    throw new IllegalArgumentException(
                        "Same eventId with different payload");
                }
            }
        }
    }
}
```

Đầu vào cần được xác thực trước khi gọi hàm: ID không rỗng, hash được tính theo hợp đồng và loại sự kiện được hỗ trợ. Ví dụ dùng text block và record, phù hợp Java 17 trở lên. Đây là phần minh họa xử lý database, chưa phải chương trình Redis consumer chạy độc lập.

Vòng xử lý Redis gọi `applyOnce`, sau đó mới gọi `XACK`. Cả `APPLIED` và `ALREADY_APPLIED` đều cho phép ack entry hiện tại. Nếu cùng `eventId` được publish thành hai entry khác nhau, phải ack từng entry sau khi xử lý, dù tác động chỉ xảy ra một lần.

Nếu `applyOnce` ném lỗi vì commit chưa rõ, giữ quyền retry với cùng ID. Đừng đánh dấu thành công chỉ vì đã cố rollback. Lỗi hash mâu thuẫn cần cách ly hoặc điều tra, không nên lặng lẽ coi là duplicate hợp lệ.

JDBC điều khiển transaction bằng `setAutoCommit(false)`, `commit` và `rollback`; xem [JDBC Transactions](https://docs.oracle.com/javase/tutorial/jdbc/basics/transactions.html). Khi dùng connection pool hay framework transaction, phải tuân theo cách quản lý connection và trạng thái của công cụ đó; không trộn transaction tự quản với transaction framework mà không xác định ownership.

## 7. Tại sao `SET NX EX` chưa đủ?

Một cách thường gặp:

```text
SET demo:done:order-summary:evt-501 1 NX EX 86400
```

Nếu trả về thành công, worker thực hiện nghiệp vụ; nếu không, bỏ qua. `NX` chỉ tạo khi khóa chưa tồn tại, `EX` đặt TTL theo giây; xem [SET](https://redis.io/docs/latest/commands/set/).

### Ghi marker trước tác động

```text
SET marker thành công
    -> worker chết
    -> tác động chưa xảy ra
    -> lần giao sau thấy marker và bỏ qua
```

Kết quả là mất tác động dù có giao lại. Marker lúc này chỉ chứng minh “ai đó đã bắt đầu”, không chứng minh “đã hoàn tất”.

### Ghi marker sau tác động

```text
Tác động thành công
    -> worker chết
    -> marker chưa có
    -> lần giao sau chạy tác động lần nữa
```

Kết quả là lặp tác động. Đổi vị trí hai thao tác không đóng được cửa sổ lỗi giữa hai hệ thống độc lập.

### Dùng marker như khóa đang xử lý

Có thể dùng lease để giảm số worker xử lý đồng thời, nhưng cần phân biệt:

| Trạng thái | Ý nghĩa |
|---|---|
| `PROCESSING` | Một worker có quyền thử trong thời gian quy ước |
| `COMPLETED` | Tác động đã commit và có bằng chứng để nhận diện lại |
| Lease hết hạn | Có thể cho phép thử lại; không chứng minh tác động cũ chưa xảy ra |

Worker đang bận có thể sống lâu hơn lease. Worker mới nhận lease rồi cả hai cùng tác động. Owner token và giải phóng đúng chủ giúp quản lý khóa, nhưng tác động ngoài Redis vẫn cần idempotency, kiểm tra phiên bản hoặc fencing được chính nơi nhận tác động thực thi.

### Khi tác động hoàn toàn nằm trong Redis

Nếu cả dữ liệu nghiệp vụ và marker ở cùng Redis, có thể thiết kế script hoặc Redis Function để kiểm tra marker và cập nhật trạng thái như một thao tác không xen kẽ với client khác. Trong cluster, các khóa liên quan phải đáp ứng ràng buộc slot.

Tuy nhiên, atomic execution không có nghĩa script lỗi sẽ rollback mọi lệnh đã ghi trước đó. Cần kiểm tra kiểu dữ liệu, tham số và thiết kế đường lỗi; tránh hiểu Lua như transaction của relational database. Script cũng không được dùng để thực hiện một lời gọi HTTP rồi kỳ vọng lời gọi đó cùng nguyên tử với Redis. Xem [Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/) và [Redis transactions về lỗi và rollback](https://redis.io/docs/latest/develop/using-commands/transactions/).

Khi marker Redis chỉ dùng như cache tăng tốc cho inbox bền, cache miss phải quay về nguồn chuẩn. Marker cache không được quyết định bỏ qua một tác động chưa được chứng minh đã hoàn tất. Cần tính cả tình huống database khôi phục về bản cũ trong khi cache vẫn chứa marker mới.

## 8. Tác động ra ngoài: email, HTTP và hệ thống đối tác

Một transaction database không bao gồm được mọi tác động từ xa. Ví dụ:

```text
BEGIN
    ghi inbox
    gọi API tạo vận đơn
COMMIT
```

Nếu API thành công nhưng transaction rollback, lần retry vẫn có thể tạo thêm vận đơn. Giữ transaction mở trong thời gian gọi API còn tăng thời gian giữ khóa và kết nối database.

Có thể chọn một trong các hướng, tùy hợp đồng của hệ thống nhận:

1. **Idempotency key ở nơi nhận:** dùng `eventId` hoặc ID của tác động ổn định. Nơi nhận phải lưu kết quả và áp dụng quy tắc khi cùng key nhưng payload khác.
2. **Outbox cho ý định tác động:** consumer ghi inbox, thay đổi trạng thái và một bản ghi yêu cầu gửi trong cùng transaction. Dispatcher đọc outbox và gọi bên ngoài với retry. Dispatcher vẫn cần idempotency hoặc đối soát vì cũng có cửa sổ “gửi xong nhưng chưa đánh dấu”.
3. **Đối soát bằng ID nghiệp vụ:** khi response mất, tra cứu vận đơn theo ID yêu cầu trước khi tạo mới, nếu API hỗ trợ và quy tắc nhất quán cho phép.

Đây là các mẫu thiết kế ứng dụng, không phải lệnh Redis tự bật lên. Cần kiểm tra thời hạn giữ idempotency key, khả năng truy vấn kết quả và phạm vi tác động của hệ thống đối tác.

Nếu bên nhận không hỗ trợ một cơ chế phù hợp, phải mô tả mức trùng có thể xảy ra và cách sửa sai. Đừng tuyên bố exactly-once effect chỉ vì Redis consumer đã dùng `XACK` đúng chỗ.

## 9. Thời gian giữ dấu khử trùng là một phần của tính đúng

TTL một ngày không tự an toàn chỉ vì message thường được xử lý trong vài giây. Cùng một event có thể quay lại do:

- Worker nằm pending lâu.
- Retry producer kéo dài sau gián đoạn.
- Một bản backup hoặc kho sự kiện được replay.
- DLQ được xử lý lại sau nhiều ngày.
- Một công cụ vận hành publish lại sự kiện cũ.

Cần xác định **thời hạn sự kiện còn có thể được nhận lại**. Trong một hệ thống có giới hạn rõ, có thể đặt thời gian giữ marker lớn hơn thời hạn đó cộng biên dự phòng. Không cộng các con số một cách máy móc nếu một quy trình replay đã vượt ngoài giới hạn ban đầu.

Nếu cho phép replay sự kiện cũ vô thời hạn, một TTL hữu hạn không thể tự bảo đảm khử trùng mãi mãi. Có thể cần giữ ledger bền, ràng buộc duy nhất ngay trên đối tượng nghiệp vụ, hoặc quy tắc rằng sự kiện ngoài cửa sổ được kiểm tra riêng.

| Cách giữ dấu | Ưu điểm | Điều phải thiết kế |
|---|---|---|
| String có TTL trong Redis | Nhỏ gọn, hết hạn tự động | Cửa sổ TTL, eviction, mất dữ liệu và tính nguyên tử với tác động |
| Set các event ID | Kiểm tra membership thuận tiện | Tăng dung lượng; TTL thường áp dụng cả key thay vì mỗi member |
| Hash lưu trạng thái xử lý | Có thể kèm owner, trạng thái, thời gian | Chuyển trạng thái, lỗi giữa thao tác và chính sách dọn |
| Inbox trong database nghiệp vụ | Có thể cùng transaction với tác động | Dung lượng, chỉ mục và quy tắc lưu trữ/dọn dữ liệu |
| Ràng buộc duy nhất của tác động | Gắn trực tiếp với đối tượng nghiệp vụ | Phải chọn đúng khóa logic và quy tắc khi payload khác |

Không dọn inbox chỉ vì entry đã ack: một bản sao khác cùng `eventId` vẫn có thể được publish sau đó. Khi xóa marker, phải chứng minh sự kiện cũ không còn được phép quay lại hoặc có lớp bảo vệ khác tiếp nhận trách nhiệm.

## 10. Lưu bền Redis và giới hạn của bảo đảm

PEL, payload và marker Redis đều phụ thuộc khả năng giữ dữ liệu của hệ thống. Cần phân biệt:

- **Lỗi worker:** pending và claim có thể giúp phục hồi.
- **Mất dữ liệu Redis:** không còn payload thì pending không thể tái tạo nội dung đã mất.
- **Failover:** replication bất đồng bộ có thể để lại cửa sổ mất một số cập nhật đã trả lời thành công.
- **Retention:** trim hoặc xóa Stream có thể loại payload còn cần xử lý.
- **Eviction/TTL:** một marker hoặc queue có thể biến mất theo chính sách bộ nhớ và thời hạn.

Thiết kế RDB/AOF theo mức mất dữ liệu chấp nhận được và kiểm tra phục hồi; xem [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/). Đánh giá riêng cửa sổ replication và failover; xem [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

Không dùng chính sách trim chỉ theo độ dài mà mặc định mọi group đã xử lý xong các entry bị bỏ. `XTRIM MAXLEN` giới hạn số entry, không tự chứng minh tuổi dữ liệu hay mức hoàn tất của tất cả consumer; xem [XTRIM](https://redis.io/docs/latest/commands/xtrim/). Các tính năng retention theo xác nhận phụ thuộc phiên bản, cần đối chiếu bản Redis đang chạy.

Với Redis Cluster, một script hoặc giao dịch nhiều khóa phải được thiết kế theo hash slot phù hợp. Ví dụ Stream gốc `demo:{orders}:events` và DLQ `demo:{orders}:dlq` dùng cùng hash tag nếu cần cập nhật liên quan trong cùng slot; xem [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

Dùng inbox ở database để chống trùng không tự khôi phục sự kiện đã mất trước lần xử lý đầu tiên. Phải đánh giá cả đường producer, lưu bền và khả năng tái tạo từ nguồn.

## 11. Retry có giới hạn và message không xử lý được

Không coi mọi exception là cùng một loại:

| Nhóm lỗi | Phản ứng đề xuất |
|---|---|
| Database tạm mất kết nối | Retry cùng event ID, có backoff và giới hạn tải |
| Deadlock hoặc serialization failure | Retry toàn transaction theo chính sách database |
| Ack timeout sau commit | Retry ack; nếu giao lại thì inbox nhận diện trùng |
| Payload sai schema | Cách ly, ghi lý do và cảnh báo |
| Cùng event ID nhưng payload khác | Dừng tác động cho message đó và điều tra xung đột |
| Lỗi nghiệp vụ cần dữ liệu đến trước | Áp dụng chính sách chờ hoặc thứ tự riêng, tránh retry quá nhanh |
| Message vượt số lần thử | Chuyển DLQ theo chính sách, giữ đầy đủ định danh |

Delivery count của Streams là thông tin giao nhận, không luôn trùng số lần tác động nghiệp vụ thực sự được thử. Một lần đọc lại pending hoặc claim có thể ảnh hưởng số lần giao. Không dùng một con số này làm toàn bộ hồ sơ retry nghiệp vụ; xem [Streams và delivery counter](https://redis.io/docs/latest/develop/data-types/streams/).

Chuyển DLQ cũng có cửa sổ lỗi. Cần ghi được message và lý do trước khi bỏ trách nhiệm tại group gốc, đồng thời chống trùng DLQ khi crash giữa ghi và ack. Khi xử lý lại DLQ, giữ `eventId` để khử trùng tác động cũ; tạo một yêu cầu mới chỉ khi nghiệp vụ thực sự coi đó là tác động mới.

## 12. Quan sát và thử nghiệm các cửa sổ lỗi

Các chỉ số cần tách riêng:

- Số entry nhận mới, nhận lại và claim.
- Số tác động mới thực sự commit.
- Số duplicate hợp lệ được bỏ qua nhờ inbox.
- Số xung đột ID/payload.
- Tuổi pending lớn nhất, lag từng group và thời gian hoàn tất.
- Lỗi transaction, lỗi ack, DLQ và tốc độ tăng inbox.

Duplicate tăng có thể do phụ thuộc chậm hoặc reclaim quá sớm. Nó không tự chứng minh producer hỏng. Cần log đủ `eventId`, Stream key, entry ID, handler và kết quả, đồng thời tránh ghi payload nhạy cảm không cần thiết.

### Bài thực hành có kiểm soát

Dùng namespace riêng và tác động mô phỏng bằng bảng `order_summary`:

1. Publish một sự kiện, xử lý và ack. Kiểm tra `observed_events = 1`.
2. Publish lại cùng `eventId` trong entry mới. Kiểm tra bộ đếm vẫn bằng 1 và cả hai entry được ack.
3. Dừng worker trước commit. Nhận lại và kiểm tra tác động chỉ xuất hiện sau transaction thành công.
4. Dừng worker sau commit nhưng trước ack. Claim bằng consumer khác; kiểm tra kết quả là `ALREADY_APPLIED`.
5. Cho hai worker xử lý cùng sự kiện đồng thời. Kiểm tra ràng buộc duy nhất ngăn bộ đếm tăng hai lần.
6. Dùng cùng `eventId` nhưng payload hash khác. Kiểm tra message không được âm thầm bỏ qua như duplicate hợp lệ.
7. Mô phỏng ack timeout. Kiểm tra consumer không tạo event ID mới hoặc chạy lại tác động thiếu kiểm soát.
8. Thử kịch bản dọn marker rồi replay trên dữ liệu thử nghiệm để thấy phạm vi thời gian khử trùng.

Mục tiêu kiểm chứng là trạng thái nghiệp vụ sau lỗi và phục hồi, không chỉ số lần hàm handler được gọi. Với ví dụ đếm, bất biến cần giữ là:

```text
observed_events = số eventId hợp lệ khác nhau đã commit cho handler và order tương ứng
```

Một hàm có thể được gọi nhiều lần nhưng chỉ tạo một tác động đã commit. Thiết kế hoàn chỉnh cần mô tả rõ nơi giữ bằng chứng đó, thời gian giữ, cách phục hồi entry và cách xử lý khi kết quả gửi hoặc commit chưa rõ.