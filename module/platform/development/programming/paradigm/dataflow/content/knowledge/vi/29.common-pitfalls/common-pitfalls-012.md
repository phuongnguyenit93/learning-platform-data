# Tuyên bố đúng một lần mà chưa xét nguồn và đầu ra bên ngoài

Một pipeline có thể phục hồi state chính xác sau checkpoint nhưng vẫn ghi cùng một đơn hàng hai lần vào database, gửi hai email hoặc gọi API đối tác lặp lại. Điều này xảy ra khi nhóm phát triển hiểu “exactly-once” như một bảo đảm áp dụng cho toàn bộ hệ thống mà không xét ranh giới giữa source, runtime state và sink.

Trong dataflow, một event thường đi qua nhiều bước: source phát event, operator cập nhật state, runtime chụp checkpoint, sink ghi kết quả rồi source xác nhận offset. Các bước này có thể nằm ở nhiều process và nhiều hệ thống độc lập. Nếu một thành phần lỗi giữa hai bước, hệ thống phải quyết định replay, retry hoặc phục hồi. Một lần xử lý trong runtime không đồng nghĩa với một lần hiệu ứng bên ngoài.

Bài thuộc chương **Lỗi thường gặp** của module DATAFLOW_PROGRAMMING. Nội dung phân biệt delivery guarantee, processing guarantee và external effect; phân tích failure window giữa source offset, state/checkpoint, sink commit và acknowledgment; trình bày transaction, idempotency, deduplication, inbox/outbox, retry ambiguity, reconciliation và giới hạn của cam kết exactly-once.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt at-most-once, at-least-once, exactly-once processing và effectively-once effect.
2. Xác định phạm vi mà một framework thực sự bảo đảm exactly-once.
3. Giải thích vì sao replay có thể tạo duplicate side effect.
4. Phân tích thứ tự ghi sink và commit source offset khi xảy ra crash.
5. Hiểu vai trò của checkpoint, source position, operator state và sink transaction.
6. Phân biệt transactional sink với sink chỉ hỗ trợ retry.
7. Thiết kế idempotency key ổn định qua retry và replay.
8. Dùng inbox/deduplication để chống xử lý lặp.
9. Dùng transactional outbox để nối cập nhật database với phát event.
10. Nhận diện kết quả không xác định khi HTTP request timeout.
11. Xử lý late event, update/retraction và window result.
12. Thiết kế crash test và reconciliation cho hệ thống nhiều dịch vụ.

## 2. Ba phạm vi thường bị đánh đồng

Cần hỏi “exactly once ở đâu?” trước khi đánh giá một tuyên bố về guarantee.

| Phạm vi | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Delivery | Source có thể phát cùng event bao nhiêu lần? | Broker redelivery sau khi consumer chưa ack |
| Processing | Runtime có thể chạy lại operator cho cùng event không? | Worker restore checkpoint rồi replay |
| Effect | Hệ thống đích có thể quan sát cùng thay đổi bao nhiêu lần? | Cùng order bị insert hoặc cùng payment request được gửi hai lần |

At-most-once nghĩa là hệ thống không thử lại sau một số lỗi; event hoặc hiệu ứng có thể bị mất nhưng không bị lặp do retry.

At-least-once nghĩa là hệ thống tiếp tục retry cho đến khi có xác nhận theo contract; event hoặc thao tác có thể được thực hiện nhiều lần.

Exactly-once processing thường mô tả việc runtime phục hồi state và tiến độ xử lý nhất quán trong một phạm vi được hỗ trợ. Nó không tự động chứng minh email, HTTP request, database write hay thao tác thiết bị chỉ xảy ra một lần.

Effectively-once là cách mô tả kết quả quan sát được tương đương một lần nhờ transaction, idempotency, deduplication hoặc cơ chế phối hợp ở hệ thống đích. Cần nêu rõ phạm vi và giả định của cơ chế đó.

## 3. Vì sao một lần xử lý không đồng nghĩa một lần hiệu ứng?

Giả sử pipeline nhận OrderCreated, cập nhật tổng doanh thu và gọi API đối tác để tạo hóa đơn.

- Runtime có thể đã xử lý event và cập nhật state trong bộ nhớ.
- Worker có thể đã gửi request tới đối tác.
- Đối tác có thể đã tạo hóa đơn.
- Worker có thể crash trước khi checkpoint hoặc source acknowledgment hoàn tất.

Khi phục hồi, runtime không biết chắc đối tác đã tạo hóa đơn hay chưa nếu không có transaction hoặc idempotency protocol chung. Replay là hành vi đúng để tránh mất event, nhưng có thể tạo hiệu ứng trùng.

~~~mermaid
flowchart LR
    A["Source event"] --> B["Dataflow operator"]
    B --> C["Runtime state / checkpoint"]
    B --> D["External API or database"]
    C --> E["Restore and replay"]
    E --> D
    D --> F["Duplicate side effect risk"]
~~~

Guarantee chỉ có ý nghĩa khi xác định:
- Đơn vị logic: event, record, transaction hay business command.
- Ranh giới: một operator, một job, một database hay nhiều dịch vụ.
- Điểm commit: khi nào hệ thống coi kết quả đã bền vững.
- Hành vi khi crash: replay, retry, rollback hay reconcile.
- Hệ thống đích có hỗ trợ transaction hoặc idempotency không.

## 4. Failure window giữa source và sink

Một lỗi phổ biến là ghi sink và commit source offset như hai hành động độc lập.

### 4.1. Ghi sink trước, commit offset sau

Trình tự:
1. Consumer đọc event E.
2. Sink ghi E thành công.
3. Worker crash trước khi source offset được commit.
4. Source phát lại E.
5. Sink nhận E lần nữa.

Nếu sink không deduplicate hoặc không idempotent, kết quả có thể bị nhân đôi.

### 4.2. Commit offset trước, ghi sink sau

Trình tự:
1. Consumer đọc event E.
2. Source offset được commit.
3. Worker crash trước khi sink ghi E.
4. Source không phát lại E vì offset đã tiến lên.

Kết quả là event có thể bị mất ở sink.

~~~mermaid
sequenceDiagram
    participant S as Source
    participant W as Worker
    participant K as Sink
    S->>W: Read event E
    W->>K: Write E
    K-->>W: Write committed
    Note over W: Crash before source offset commit
    S->>W: Replay event E
    W->>K: Write E again
    K-->>W: Duplicate effect possible
~~~

Đổi thứ tự hai bước chỉ đổi loại lỗi. Muốn vừa tránh mất vừa tránh lặp, phải phối hợp tiến độ source với kết quả sink hoặc làm sink chịu được replay.

## 5. Exactly-once processing trong runtime

Một runtime có thể lưu cùng nhau:
- Source position hoặc offset.
- Operator state.
- Timer và window state.
- Tiến độ checkpoint.
- Metadata cần thiết để khôi phục.

Khi worker lỗi, runtime khôi phục snapshot nhất quán rồi replay phần input chưa được tính vào snapshot. Điều này có thể giúp state sau phục hồi tương đương với một lần xử lý liên tục theo semantics của framework.

### 5.1. Checkpoint không phải transaction toàn hệ thống

Checkpoint thường bảo vệ state mà runtime quản lý. Nó không tự động bao gồm:
- Một HTTP request đã gửi.
- Một email đã được SMTP server nhận.
- Một file đã ghi vào hệ thống không hỗ trợ commit protocol.
- Một thao tác trên thiết bị vật lý.
- Một database transaction độc lập không được phối hợp với checkpoint.

Nếu connector hỗ trợ checkpoint-aware transaction, nó có thể giữ output ở trạng thái pending cho tới khi checkpoint hoàn tất. Nếu connector chỉ gọi API rồi trả về, runtime không thể tự rollback hiệu ứng đó.

### 5.2. Source replay là một phần của recovery

Replay không phải bug. Nó là cơ chế giúp khôi phục event khi runtime chưa thể xác nhận tiến độ bền vững. Thiết kế sink phải chấp nhận khả năng cùng logical event được gửi lại.

## 6. Checkpoint barrier và nhất quán state

Trong một số engine streaming, checkpoint barrier đi qua graph để xác định ranh giới snapshot. Với graph có nhiều input, runtime cần phối hợp tiến độ để snapshot không kết hợp state từ những thời điểm không tương thích.

Các yếu tố quan trọng:
- Barrier alignment hoặc cơ chế snapshot tương ứng.
- Source offset được chụp cùng operator state.
- In-flight record và channel state nếu engine hỗ trợ.
- Timer, watermark và window state.
- Sink transaction gắn với checkpoint.
- Recovery metadata đủ để commit hoặc abort transaction đang chờ.

Unaligned checkpoint có thể lưu channel state thay vì chờ mọi input căn chỉnh; điều đó thay đổi cách snapshot in-flight data nhưng không tự tạo transaction với hệ thống bên ngoài.

## 7. Sink transaction và commit protocol

Một sink có thể cung cấp nhiều mức bảo đảm:

| Loại sink | Hành vi khi retry | Rủi ro |
| --- | --- | --- |
| Append-only, không dedupe | Ghi thêm bản ghi mới | Duplicate row/event |
| Upsert theo business key | Ghi đè cùng key | Có thể mất update nếu key không đủ phân biệt |
| Idempotent write | Cùng request lặp lại cho cùng kết quả | Cần định nghĩa key và payload |
| Transactional sink | Commit/abort theo transaction | Cần phối hợp transaction và recovery |
| External API không hỗ trợ idempotency | Request lặp có thể tạo hiệu ứng mới | Kết quả timeout có thể không xác định |

### 7.1. Two-phase commit ở mức khái niệm

Một sink transaction có thể:
1. Mở transaction cho checkpoint hiện tại.
2. Ghi output vào transaction pending.
3. Khi checkpoint thành công, commit transaction.
4. Khi checkpoint thất bại, abort transaction.
5. Khi restore, xác định transaction pending nào cần commit hoặc abort.

~~~mermaid
sequenceDiagram
    participant R as Runtime checkpoint
    participant S as Transactional sink
    R->>S: Begin transaction for checkpoint N
    R->>S: Write records
    S-->>R: Prepared / pending
    R->>R: Snapshot succeeds
    R->>S: Commit transaction N
    S-->>R: Commit acknowledged
~~~

Đây là mô hình tổng quát. Protocol cụ thể phụ thuộc connector, runner và sink. Một số hệ thống cần coordinator và transaction log để xử lý trường hợp worker crash sau prepare hoặc sau commit nhưng trước acknowledgment.

### 7.2. Giới hạn của two-phase commit

Two-phase commit không biến mọi API thành transactional:
- Sink phải hỗ trợ prepare/commit hoặc cơ chế tương đương.
- Coordinator cần lưu trạng thái transaction bền vững.
- Transaction có thể giữ resource trong thời gian dài.
- Timeout và network partition có thể khiến participant chờ quyết định.
- Recovery phải biết transaction nào đã commit.

Không thể áp dụng 2PC chỉ bằng cách bọc một HTTP call trong try/catch.

## 8. Side effect bên ngoài transaction

Các thao tác sau thường không thể rollback đơn giản:
- Gửi email hoặc SMS.
- Tạo hóa đơn qua API đối tác.
- Gửi webhook.
- Phát lệnh điều khiển thiết bị.
- Gửi thông báo push.
- Tạo shipment hoặc booking.
- Gọi dịch vụ thanh toán.
- Ghi file vào storage không có commit protocol tương thích.

Ngay cả khi API trả HTTP 200, worker vẫn có thể crash trước khi lưu kết quả vào state hoặc ack source. Khi replay, cùng request có thể được gửi lại.

Đối với các thao tác này, hãy tìm một trong các cơ chế:
- Idempotency key do client cung cấp.
- API upsert/put có semantics xác định.
- Inbox/deduplication ở phía nhận.
- Outbox bền vững và consumer idempotent.
- Query/reconciliation để xác định kết quả sau timeout.
- Compensation nếu nghiệp vụ cho phép đảo ngược.

## 9. Retry và kết quả không xác định

Timeout không chứng minh request thất bại. Nó chỉ cho biết caller không nhận được kết quả trong thời gian chờ.

Có ít nhất ba tình huống:
1. Request chưa tới server.
2. Server nhận nhưng chưa thực hiện.
3. Server đã thực hiện, response bị mất hoặc caller timeout.

~~~mermaid
flowchart TD
    A["Send request"] --> B{"Did caller receive response?"}
    B -->|Yes| C["Handle known result"]
    B -->|No / timeout| D["Outcome is unknown"]
    D --> E["Query by operation ID"]
    D --> F["Retry with same idempotency key"]
    E --> G["Reconcile state"]
    F --> H["Provider returns original result or applies once"]
~~~

Không retry một thao tác không idempotent bằng một request ID mới sau timeout. Điều đó có thể tạo thao tác thứ hai trong khi thao tác đầu đã thành công.

### 9.1. Phân loại lỗi trước khi retry

- Validation error: thường không retry.
- Authentication/authorization error: refresh credential hoặc sửa quyền theo policy; không retry vô hạn.
- Rate limit: retry theo Retry-After/backoff.
- Network timeout: kết quả có thể không xác định; cần idempotency key hoặc query status.
- Server 5xx: chỉ retry theo contract của API.
- Conflict: đọc trạng thái và xử lý theo business rule.

## 10. Idempotency: lặp request nhưng giữ cùng hiệu ứng

Một thao tác idempotent thỏa mãn: thực hiện một lần hoặc nhiều lần với cùng logical input cho cùng trạng thái cuối.

Ví dụ:
- PUT trạng thái đơn hàng về một giá trị xác định có thể idempotent.
- SET balance thành một giá trị xác định có thể idempotent nếu versioning đúng.
- INCREMENT balance không idempotent.
- POST tạo hóa đơn thường không idempotent nếu không có idempotency key.

Idempotency không có nghĩa request không được gửi nhiều lần. Nó có nghĩa hệ thống đích nhận diện cùng logical operation và không áp dụng hiệu ứng nghiệp vụ lặp lại.

### 10.1. Thiết kế idempotency key

Key cần:
- Ổn định qua retry và replay.
- Đại diện một logical operation.
- Có scope rõ theo tenant/account/API.
- Không phụ thuộc worker ID hoặc retry attempt.
- Không chứa secret hoặc dữ liệu cá nhân trực tiếp.
- Có thời gian lưu giữ phù hợp với replay window.

Có thể tạo từ event ID cộng operation type và tenant scope. Nếu một event tạo nhiều hiệu ứng khác nhau, cần key riêng cho từng effect.

Không tạo key bằng random UUID mới ở mỗi lần retry; mỗi lần sẽ được hệ thống đích xem là thao tác khác.

### 10.2. Payload conflict

Nếu cùng idempotency key nhưng payload khác nhau, API nên trả conflict hoặc lỗi rõ ràng. Không âm thầm trả kết quả cũ cho một request khác nội dung.

Hệ thống đích nên lưu hash hoặc fingerprint payload cùng key để phát hiện reuse sai.

## 11. Database: deduplication và business update trong cùng transaction

Một pattern phổ biến là lưu event ID đã xử lý và cập nhật dữ liệu nghiệp vụ trong cùng một database transaction.

Ví dụ dưới đây dùng PostgreSQL. Bảng processed_events cần unique constraint trên event_id; thao tác insert và cập nhật aggregate phải nằm trong cùng transaction.

~~~sql
CREATE TABLE processed_events (
    event_id TEXT PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE customer_totals (
    customer_id TEXT PRIMARY KEY,
    total_cents BIGINT NOT NULL
);
~~~

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

final class IdempotentOrderWriter {
    private final DataSource dataSource;

    IdempotentOrderWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    boolean apply(
            String eventId,
            String customerId,
            long amountCents) throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                int inserted;
                try (PreparedStatement statement = connection.prepareStatement(
                        "INSERT INTO processed_events(event_id) VALUES (?) " +
                        "ON CONFLICT (event_id) DO NOTHING")) {
                    statement.setString(1, eventId);
                    inserted = statement.executeUpdate();
                }

                if (inserted == 0) {
                    connection.rollback();
                    return false; // Duplicate logical event.
                }

                try (PreparedStatement statement = connection.prepareStatement(
                        "INSERT INTO customer_totals(customer_id, total_cents) " +
                        "VALUES (?, ?) " +
                        "ON CONFLICT (customer_id) DO UPDATE SET " +
                        "total_cents = customer_totals.total_cents + EXCLUDED.total_cents")) {
                    statement.setString(1, customerId);
                    statement.setLong(2, amountCents);
                    statement.executeUpdate();
                }

                connection.commit();
                return true;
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
}
~~~

Nếu transaction commit thành công nhưng response về worker bị mất, replay sẽ thử insert cùng eventId. Unique constraint khiến insert không tạo row mới; business update cũng không chạy lần nữa.

Nếu insert processed_events và business update nằm ở hai transaction khác nhau, crash có thể tạo trạng thái dedupe đã ghi nhưng business effect chưa có, hoặc ngược lại. Hai thay đổi phải atomic trong cùng transaction.

### 11.1. Giới hạn của ví dụ

- Đây là PostgreSQL-specific SQL.
- Event ID phải duy nhất trong đúng phạm vi nghiệp vụ.
- Aggregate cộng dồn có thể overflow; cần policy số học.
- Transaction isolation và retry serialization/deadlock phải được xử lý.
- Bảng dedup phải giữ record đủ lâu để bao phủ replay window.
- Nếu business effect là gọi API bên ngoài, database transaction không thể tự rollback API đó.

## 12. Transactional outbox: ghi dữ liệu và ý định phát event cùng nhau

Một service có thể cập nhật business row và ghi một outbox row trong cùng database transaction. Một relay riêng đọc outbox rồi gửi event tới broker hoặc API.

~~~mermaid
flowchart LR
    A["Business command"] --> T["One DB transaction"]
    T --> B["Update business tables"]
    T --> O["Insert outbox row"]
    O --> R["Outbox relay"]
    R --> Q["Broker / downstream"]
    Q --> C["Idempotent consumer"]
~~~

Nếu transaction commit, cả business update và outbox row đều tồn tại. Nếu transaction rollback, cả hai cùng bị rollback. Relay có thể gửi lại outbox record khi crash; vì vậy consumer vẫn cần deduplication hoặc idempotent processing.

Outbox giải quyết khoảng trống giữa “ghi database” và “phát event” trong cùng một service. Nó không tự bảo đảm broker, mọi consumer và mọi API downstream chỉ nhìn thấy một lần.

### 12.1. Outbox schema

Một bảng thường có:
- outbox_id hoặc event_id duy nhất.
- aggregate/business key.
- event type.
- payload.
- created_at.
- published_at hoặc delivery state.
- attempt count và next_attempt_at nếu cần.

Payload không nên chứa credential. Nếu có dữ liệu nhạy cảm, áp dụng schema, encryption và retention phù hợp.

### 12.2. Relay phải chịu được crash

Nếu relay gửi event thành công rồi crash trước khi đánh dấu published, nó sẽ gửi lại. Đây là at-least-once delivery. Consumer dùng event ID làm inbox key và commit dedup cùng business effect để đạt hiệu ứng không lặp trong transaction của consumer.

## 13. Inbox pattern ở consumer

Inbox là bảng lưu message/event ID đã được consumer áp dụng. Consumer thực hiện trong một transaction:
1. Insert event ID vào inbox với unique constraint.
2. Nếu đã tồn tại, bỏ qua business effect.
3. Nếu insert mới, cập nhật business state.
4. Commit cả hai thay đổi.

Cơ chế này tương tự ví dụ processed_events ở trên nhưng áp dụng ở ranh giới nhận message. Nó đặc biệt hữu ích khi broker giao message at-least-once.

### 13.1. Deduplication retention

Nếu xóa inbox record quá sớm, một replay cũ có thể được xem như event mới và tạo side effect lần nữa. Retention cần dài hơn thời gian có thể replay, redrive DLQ hoặc phục hồi backup.

Nếu replay lịch sử không có giới hạn, cần version/epoch hoặc namespace replay riêng để kiểm soát việc áp dụng lại.

## 14. Idempotency key với API bên ngoài

Nếu đối tác hỗ trợ idempotency key:
- Tạo key ổn định từ logical operation.
- Gửi cùng key cho mọi retry.
- Gửi payload giống nhau.
- Lưu provider operation ID và kết quả.
- Khi timeout, query theo key/operation ID nếu API hỗ trợ.
- Tuân thủ thời gian lưu key của provider.

Không giả định mọi API giữ idempotency key vĩnh viễn. Nếu provider chỉ lưu key 24 giờ nhưng pipeline có thể replay sau 7 ngày, retry cũ có thể tạo hiệu ứng mới.

### 14.1. API không hỗ trợ idempotency

Khi API không có idempotency hoặc query status:
- Dùng một gateway/proxy nội bộ có database dedup nếu có thể kiểm soát effect.
- Tạo operation record bền vững trước khi gọi.
- Lưu request fingerprint và trạng thái pending/confirmed/unknown.
- Dùng reconciliation với dữ liệu provider.
- Thiết kế quy trình xử lý thủ công cho trạng thái không xác định.
- Tránh tự động retry các lệnh có tác động không thể đảo ngược.

Không có cách tổng quát để caller phân biệt “server chưa thực hiện” với “server đã thực hiện nhưng response bị mất” chỉ từ một timeout.

Ví dụ sau minh họa việc gắn cùng một key ổn định vào request. Khi retry, caller phải dùng lại payment command ID và payload ban đầu; không tạo key mới cho từng attempt.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

final class IdempotentPaymentClient {
    private final HttpClient httpClient;

    IdempotentPaymentClient(HttpClient httpClient) {
        this.httpClient = httpClient;
    }

    HttpResponse<String> submit(
            URI endpoint,
            String paymentCommandId,
            String jsonBody) throws IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder(endpoint)
            .header("Content-Type", "application/json")
            .header("Idempotency-Key", paymentCommandId)
            .POST(HttpRequest.BodyPublishers.ofString(jsonBody))
            .build();

        return httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );
    }
}
~~~

Đây là ví dụ Java 17 về phía client; tên header Idempotency-Key chỉ là quy ước minh họa, cần dùng đúng header/API contract của provider. Provider phải thực sự hỗ trợ idempotency, ràng buộc key với payload và lưu key đủ lâu. Nếu send ném timeout, không suy ra payment thất bại. Query operation status hoặc gọi lại cùng key theo contract của provider; nếu provider không có status query và key đã hết retention, đưa operation vào reconciliation thay vì tự tạo key mới.

## 15. Window, late event và update result

Exactly-once của record không đồng nghĩa một window chỉ phát một kết quả. Streaming window có thể phát nhiều pane:
- Early firing.
- On-time firing.
- Late firing.
- Retraction hoặc update tùy framework/sink.

Nếu sink append mọi pane như một row mới, dashboard có thể cộng cùng tổng nhiều lần. Cần xác định sink nhận:
- Delta: chỉ phần thay đổi.
- Snapshot: giá trị mới nhất cho key/window.
- Upsert: ghi đè theo key/window.
- Retraction: bản ghi hủy hoặc điều chỉnh kết quả trước.

### 15.1. Khóa output của window

Một khóa thường gồm:
- Business key.
- Window start/end.
- Pane/version nếu sink cần lưu lịch sử pane.
- Output revision hoặc sequence.

Nếu sink chỉ cần trạng thái cuối, upsert theo business key + window có thể phù hợp. Nếu cần audit mọi lần cập nhật, lưu revision riêng và xác định cách consumer tính trạng thái cuối.

### 15.2. Late data

Event đến trễ có thể làm kết quả window thay đổi sau khi đã phát. Đây là update hợp lệ theo semantics, không nhất thiết là duplicate. Phải phân biệt:
- Cùng event được replay.
- Event mới nhưng timestamp cũ.
- Pane update cho cùng window.
- Retraction/correction.

Dedup event ID không thay thế logic cập nhật window.

## 16. Replay, backfill và chạy lại pipeline

Replay có thể xảy ra khi:
- Restore checkpoint.
- Reset source offset.
- Backfill lịch sử.
- Reprocess sau khi sửa bug.
- Redrive dead-letter queue.
- Chạy lại job cho cùng khoảng thời gian.

Không phải mọi replay đều phải bị dedupe. Backfill có thể cần tạo phiên bản kết quả mới hoặc cập nhật dữ liệu đã có.

Hãy phân biệt:
- Operational retry: cùng logical operation đang phục hồi.
- Source replay: đọc lại event chưa được commit.
- Historical backfill: chủ động xử lý lại một khoảng dữ liệu.
- Correction/reprocessing: tính lại kết quả theo logic mới.

Có thể dùng pipeline version, replay epoch hoặc output namespace để tách kết quả backfill khỏi kết quả production. Không tạo event ID mới tùy tiện nếu mục tiêu là idempotency; hãy định nghĩa rõ business identity và run identity.

## 17. Exactly-once và distributed transaction

Để atomically commit nhiều hệ thống độc lập, cần protocol có sự tham gia của các participant. Nếu một API hoặc broker không hỗ trợ transaction chung, runtime không thể tự mở rộng database transaction sang hệ thống đó.

### 17.1. Những giới hạn thực tế

- Database transaction không bao trùm HTTP API thông thường.
- Broker transaction không tự commit database transaction.
- Checkpoint không tự commit email provider.
- Transactional sink chỉ bảo vệ sink nằm trong protocol đó.
- Một workflow nhiều service có thể cần outbox/inbox hoặc saga.

Đừng viết tài liệu vận hành rằng pipeline “exactly once end-to-end” nếu chỉ source và state được checkpoint, còn side effect bên ngoài không có dedup/transaction.

## 18. Saga và compensation

Khi không thể có transaction toàn cục, một workflow có thể dùng saga:
1. Thực hiện bước nghiệp vụ.
2. Ghi nhận kết quả.
3. Nếu bước sau thất bại, chạy compensation đã định nghĩa.
4. Tiếp tục hoặc đưa workflow vào trạng thái cần can thiệp.

Compensation không phải rollback vật lý. Ví dụ hủy shipment không xóa sự kiện shipment đã từng được tạo; nó tạo một hành động nghiệp vụ mới để đảo trạng thái.

Mỗi compensation cũng có thể được retry, nên cần idempotency key riêng và state machine rõ ràng.

## 19. Observability cho duplicate và hiệu ứng không xác định

Nên theo dõi:
- Duplicate event count theo consumer/stage.
- Dedup hit rate.
- Idempotency conflict count.
- Outbox pending age và retry count.
- Inbox insert conflict count.
- Sink transaction commit/abort/recovery.
- Unknown outcome count sau timeout.
- Reconciliation mismatch.
- DLQ redrive count.
- Source replay volume.
- Window pane/update/retraction count.

Không đưa raw secret hoặc dữ liệu cá nhân vào label. Dùng event type, connector, outcome category và stage với cardinality có kiểm soát.

Correlation ID giúp truy vết một event qua source, operator, outbox, broker và sink. Event ID và idempotency key là identity nghiệp vụ; trace ID là identity quan sát. Không dùng chúng thay thế cho nhau nếu semantics khác nhau.

## 20. Kiểm thử failure window

Test bình thường chỉ xác minh happy path. Exactly-once design phải thử crash tại từng ranh giới.

| Điểm lỗi | Điều cần xác minh |
| --- | --- |
| Sau khi đọc source, trước xử lý | Event được replay |
| Sau khi cập nhật state, trước checkpoint | State phục hồi không tính thiếu hoặc thừa |
| Sau khi ghi sink, trước source ack | Replay không tạo effect trùng |
| Sau khi commit sink, trước khi worker nhận response | Retry xác định được kết quả hoặc idempotent |
| Sau prepare, trước commit transaction | Recovery quyết định commit/abort đúng |
| Sau outbox publish, trước đánh dấu published | Relay gửi lại nhưng consumer dedup |
| Sau inbox insert, trước business update | Cả hai rollback cùng transaction |
| Sau business update, trước commit | Không để business update tách khỏi inbox |
| Khi API timeout | Trạng thái unknown được reconcile |
| Khi replay late event | Window update đúng semantics |

### 20.1. Fault injection

Dùng test hook hoặc proxy để tạo lỗi có kiểm soát:
- Drop response sau khi server đã commit.
- Kill worker sau sink write.
- Restart worker giữa checkpoint.
- Làm broker redeliver.
- Làm relay crash trước khi cập nhật published state.
- Tạo hai consumer xử lý cùng event đồng thời.

Không chỉ ném exception trước khi side effect xảy ra; trường hợp khó nhất là side effect đã xảy ra nhưng caller không biết.

### 20.2. Kiểm tra concurrency

Hai worker có thể nhận cùng event đồng thời. Deduplication cần unique constraint hoặc atomic compare-and-set ở nơi có thẩm quyền. Mẫu “SELECT xem đã tồn tại chưa, nếu chưa thì INSERT” không an toàn nếu hai transaction chạy đồng thời mà không có constraint hoặc isolation phù hợp.

## 21. Checklist thiết kế guarantee

Trước khi tuyên bố exactly-once, hãy trả lời:

1. Logical event được định danh bằng gì?
2. Guarantee áp dụng ở source, runtime, state, sink hay toàn bộ workflow?
3. Source offset được commit cùng checkpoint như thế nào?
4. Sink có transaction gắn với checkpoint không?
5. Nếu sink commit nhưng acknowledgment bị mất thì sao?
6. Nếu source replay event thì sink làm gì?
7. External API có idempotency key hoặc query operation status không?
8. Idempotency key ổn định qua worker restart và replay không?
9. Deduplication record được lưu bao lâu?
10. Window pane, late event và retraction được biểu diễn thế nào?
11. Outbox/inbox có atomic với business update không?
12. Backfill và replay lịch sử có semantics riêng không?
13. Có reconciliation cho unknown outcome không?
14. Crash test đã bao phủ các failure window chưa?

Nếu không trả lời được các câu hỏi về sink và external effect, chỉ nên tuyên bố guarantee ở phạm vi runtime/state đã được kiểm chứng.

## 22. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế | Cách sửa |
| --- | --- | --- |
| Runtime exactly-once nghĩa API chỉ được gọi một lần | API có thể nhận request lặp sau replay | Idempotency key hoặc transactional boundary |
| Checkpoint thành công nghĩa sink đã commit | Checkpoint và sink có thể là hai hệ thống độc lập | Dùng checkpoint-aware transactional sink |
| Timeout nghĩa request thất bại | Server có thể đã commit và response bị mất | Query status hoặc retry cùng key |
| Retry làm hệ thống tin cậy hơn mà không có điều kiện | Retry có thể nhân đôi side effect | Phân loại lỗi và idempotency |
| Dedup theo worker ID | Replay có thể chạy trên worker khác | Dùng logical event ID ổn định |
| Dedup chỉ cần cache trong memory | Restart làm cache mất | Lưu dedup bền vững và atomic |
| Outbox bảo đảm downstream chỉ nhận một lần | Relay có thể publish lại | Consumer inbox/dedup |
| Upsert luôn idempotent | Update dạng increment hoặc key không đúng vẫn nhân đôi | Xác định business key và operation semantics |
| Window phát một kết quả duy nhất | Trigger/late event có thể phát nhiều pane | Dùng snapshot/upsert/revision |
| 2PC áp dụng được cho mọi API | API thường không hỗ trợ prepare/commit | Outbox, idempotency hoặc saga |
| Xóa duplicate ở dashboard là đủ | Side effect bên ngoài vẫn đã xảy ra | Reconcile và sửa dữ liệu nguồn/đích |

## 23. Bài tập thực hành

Một pipeline nhận PaymentRequested từ broker. Nó kiểm tra fraud, cập nhật trạng thái đơn hàng trong PostgreSQL và gọi API payment provider để thu tiền. Provider có hỗ trợ idempotency key nhưng chỉ giữ key trong một khoảng thời gian giới hạn. Worker có thể restart và source có thể replay.

Hiện tại pipeline:
- Lưu source offset sau khi gọi payment API.
- Dùng random UUID mới cho mỗi lần gọi API.
- Cập nhật order status trong transaction riêng.
- Không lưu provider operation ID.
- Retry mọi timeout như lỗi thất bại.
- Không có reconciliation job.

Yêu cầu:

1. Xác định guarantee hiện tại của source, processing và external effect.
2. Vẽ failure window nếu provider đã thu tiền nhưng response timeout.
3. Thiết kế idempotency key ổn định theo payment command.
4. Định nghĩa cách xử lý cùng key nhưng payload khác.
5. Thiết kế transaction cập nhật order state và ghi outbox.
6. Thiết kế relay publish payment command và consumer inbox.
7. Xác định ranh giới nào có thể transactionally commit và ranh giới nào không.
8. Thiết kế retry/backoff cho timeout, 429, 5xx, 401 và conflict.
9. Lưu provider operation ID và cách query trạng thái khi outcome unknown.
10. Thiết kế reconciliation để so sánh order, outbox và provider records.
11. Xác định retention của dedup record so với replay/backfill window.
12. Viết fault-injection test cho crash sau API success nhưng trước source ack.
13. Giải thích vì sao saga compensation không xóa được lịch sử thu tiền.
14. Viết lại tuyên bố guarantee chính xác cho từng boundary.

### Gợi ý đối chiếu

- Runtime có thể replay PaymentRequested; random UUID mỗi lần retry khiến provider xem request là thao tác mới.
- Dùng payment command ID ổn định làm idempotency key, có scope theo merchant/account.
- Cùng key nhưng payload khác cần conflict và audit.
- Order update và outbox insert nằm trong một PostgreSQL transaction.
- Relay có thể publish at-least-once; consumer dùng inbox/unique key để chống xử lý lặp trong transaction của nó.
- API payment là external boundary; idempotency key giúp provider trả lại cùng operation result trong thời gian provider lưu key.
- Timeout cần query operation status hoặc retry cùng key, không tạo key mới.
- Reconciliation xử lý trường hợp provider đã thu tiền nhưng trạng thái nội bộ chưa cập nhật.
- Dedup retention phải bao phủ replay window và thời gian provider bảo đảm idempotency.
- Compensation có thể phát lệnh refund, nhưng refund là một business effect mới cần idempotency riêng.
- Guarantee nên nêu rõ: at-least-once delivery, runtime state recovery, idempotent payment command trong phạm vi provider key retention và transactional order/outbox update.

## 24. Ghi nhớ

- Exactly-once phải luôn đi kèm phạm vi và boundary cụ thể.
- Delivery, processing và external effect là ba guarantee khác nhau.
- Checkpoint bảo vệ state/position theo semantics của runtime, không tự rollback API hoặc email.
- Ghi sink rồi ack source có thể tạo duplicate; ack source trước sink có thể làm mất event.
- Transactional sink cần phối hợp commit với checkpoint và có recovery protocol.
- Timeout có thể để lại unknown outcome; không được mặc định request thất bại.
- Idempotency key phải ổn định qua retry, replay và worker restart.
- Deduplication phải bền vững và atomic với business effect.
- Transactional outbox nối business update với ý định phát event; consumer inbox xử lý redelivery.
- Window pane, late event và retraction là update hợp lệ, cần semantics sink rõ ràng.
- Replay/backfill phải có policy và identity riêng.
- Saga compensation tạo hành động nghiệp vụ mới, không xóa lịch sử.
- Fault injection phải kiểm tra cả trường hợp side effect thành công nhưng acknowledgment bị mất.
- Nếu sink hoặc API không hỗ trợ transaction/idempotency, hãy mô tả guarantee ở phạm vi nhỏ hơn và bổ sung reconciliation.

Khi đánh giá một pipeline, đừng hỏi chung chung “hệ thống có exactly-once không?”. Hãy hỏi **event được replay ra sao, state được commit ở đâu, sink xác nhận thế nào và hệ thống đích nhận diện một logical operation bằng cách nào**. Chỉ khi các ranh giới này được xác định và kiểm thử, tuyên bố về exactly-once mới phản ánh đúng hiệu ứng mà người dùng cuối quan sát được.
