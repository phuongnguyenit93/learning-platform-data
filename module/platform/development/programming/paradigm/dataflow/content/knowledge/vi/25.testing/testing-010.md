# Kiểm thử bản ghi trùng, mất kết nối và hiệu ứng bên ngoài

## Mục tiêu bài học

Trong **Dataflow Programming**, một record có thể được phát lại sau timeout, broker reconnect, consumer restart hoặc checkpoint recovery. Một thao tác gửi tới hệ thống bên ngoài cũng có thể đã commit dù client không nhận được response. Nếu retry mà không có identity và idempotency, cùng một event có thể tạo nhiều payment, ghi trùng dữ liệu hoặc gửi lặp notification.

Vì vậy, kiểm thử pipeline cần bao phủ cả đường đi bình thường lẫn những thời điểm không chắc chắn giữa nhận dữ liệu, xử lý, commit side effect và ACK source. Bài học này tập trung vào ba nhóm tình huống: bản ghi trùng, mất kết nối và hiệu ứng bên ngoài.

Sau bài học, người học có thể:

- Xác định event identity và phân biệt duplicate với hai event hợp lệ có payload giống nhau.
- Kiểm thử duplicate tuần tự, đồng thời và sau restart/replay.
- Mô phỏng kết nối mất trước request, trong lúc xử lý và sau khi remote commit.
- Xác định ACK boundary để tránh mất record.
- Kiểm tra idempotency key, inbox/deduplication store và transactional outbox.
- Kiểm thử side effect tới database, payment gateway, HTTP API, email hoặc message broker.
- Phân biệt lỗi chắc chắn chưa commit với kết quả không xác định.
- Dùng fake, stub, contract test và fault injection để kiểm chứng recovery.
- Kiểm tra retry budget, backoff, timeout, DLQ và reconciliation.
- Xây dựng test Java 17 có thể tái lập mà không gọi hệ thống production.

## 1. Vì sao happy-path test chưa đủ?

Một pipeline xử lý order có thể được mô tả:

~~~mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> E["Enrich"]
    E --> X["External payment"]
    X --> D["Persist result"]
    D --> A["ACK source"]
~~~

Happy path kiểm tra record đi qua graph và tạo đúng kết quả. Nhưng khi chạy thực tế, các tình huống sau có thể xảy ra:

- Source phát cùng event lần thứ hai vì ACK trước bị mất.
- Consumer xử lý xong nhưng process crash trước khi ACK.
- Client timeout sau khi payment gateway đã commit.
- Connection reset trong lúc gửi request khiến client không biết server đã nhận hay chưa.
- Retry chạy đồng thời ở hai worker.
- Database commit thành công nhưng response bị mất.
- Consumer ghi side effect rồi crash trước khi cập nhật deduplication state.
- DLQ không sẵn sàng đúng lúc record lỗi cần được bàn giao.

Test phải xác minh invariant dữ liệu qua các tình huống này, thay vì chỉ xác minh một lần gọi trả về success.

### Các invariant cốt lõi

| Invariant | Ý nghĩa |
|---|---|
| Stable event identity | Một event giữ identity ổn định qua retry và replay |
| Duplicate-safe processing | Giao lại cùng event không tạo side effect lặp |
| ACK after durable outcome | Chỉ ACK khi kết quả hoặc error handoff đã bền vững |
| Retry bounded | Retry có giới hạn attempts, deadline và backoff |
| Ambiguous result is reconciled | Timeout sau commit không bị hiểu nhầm là chắc chắn thất bại |
| External effect is idempotent | Cùng idempotency key không thực hiện tác động lần hai |
| Failure is observable | Lỗi, retry, duplicate và DLQ có thể truy vết |
| Recovery preserves data | Restart/replay không làm mất record chưa settle |

## 2. Xác định bản ghi trùng

Trước khi viết test duplicate, cần định nghĩa duplicate theo nghiệp vụ.

### Event identity khác payload equality

Hai event có cùng payload chưa chắc là duplicate:

~~~text
Event A: eventId=evt-100, customer=42, amount=500
Event B: eventId=evt-101, customer=42, amount=500
~~~

Hai event có cùng customer và amount nhưng eventId khác nhau có thể là hai giao dịch hợp lệ.

Ngược lại, cùng eventId nhưng payload khác nhau là xung đột identity:

~~~text
First delivery:  eventId=evt-100, amount=500
Second delivery: eventId=evt-100, amount=900
~~~

Không nên âm thầm xem hai payload này là một bản sao hợp lệ. Hãy kiểm tra payload hash/version, ghi conflict và quarantine hoặc báo lỗi theo contract.

### Chọn idempotency key

Key cần:

- Ổn định qua mọi lần retry và redelivery.
- Phân biệt operation nếu một event tạo nhiều side effect khác nhau.
- Có scope rõ ràng, ví dụ tenant + event ID + operation name.
- Không phụ thuộc vào timestamp ngẫu nhiên được tạo lại mỗi lần retry.
- Được truyền tới external API nếu API hỗ trợ idempotency.

Ví dụ:

~~~text
tenant-7:event-100:authorize-payment
tenant-7:event-100:publish-invoice
~~~

Một event có thể có nhiều operation; dùng một key chung cho mọi side effect có thể làm hai thao tác khác nhau bị deduplicate nhầm.

### Các kiểu duplicate cần test

| Kiểu duplicate | Cách phát sinh | Điều cần xác minh |
|---|---|---|
| Sequential redelivery | Source gửi lại sau timeout | Side effect chỉ xảy ra một lần |
| Concurrent duplicate | Hai worker nhận cùng event gần như đồng thời | Claim/idempotency atomic |
| Replay after restart | Restore checkpoint và đọc lại record | Event identity còn ổn định |
| Duplicate after ACK loss | Side effect xong nhưng ACK bị mất | Redelivery không tạo tác động mới |
| Same key, changed payload | Producer tái sử dụng event ID sai | Conflict được phát hiện |
| Duplicate across partitions | Routing/rebalance làm event tới worker khác | Dedup store có scope phù hợp |

## 3. Kiểm thử deduplication và inbox

Một consumer có thể lưu event ID đã xử lý trong inbox/deduplication store. Nhưng việc “kiểm tra ID rồi ghi side effect rồi đánh dấu complete” cần được thiết kế nguyên tử hoặc dựa trên idempotent sink.

### Mẫu xử lý có rủi ro

~~~text
if eventId not seen:
    call external service
    mark eventId as processed
~~~

Nếu process crash sau khi external service commit nhưng trước khi mark processed, record được phát lại và side effect có thể lặp.

Nếu mark processed trước khi gọi external service, crash sau khi mark nhưng trước side effect có thể làm mất tác động.

### Inbox trong transaction

Khi inbox và business update cùng nằm trong một database, có thể dùng transaction:

~~~text
BEGIN
  INSERT inbox(event_id, payload_hash)
    -- unique constraint trên event_id
  UPDATE business_state ...
  INSERT outbox(...) ...
COMMIT
~~~

Nếu event ID đã tồn tại, transaction nhận diện duplicate và không lặp business update. Unique constraint hoặc thao tác compare-and-set cần bảo đảm hai worker cạnh tranh không cùng claim một event.

### Inbox không làm external API trở thành transactional

Database transaction không thể tự bao trùm một payment gateway hoặc email provider. Với side effect bên ngoài, cần idempotency key do provider hỗ trợ, outbox/inbox, saga hoặc reconciliation. Đừng giả định transaction local bảo đảm exactly-once trên hệ thống khác.

### Test các trạng thái inbox

- Event mới được claim và xử lý.
- Event đã completed được nhận lại.
- Hai consumer cùng claim một event đồng thời.
- Consumer crash khi trạng thái còn IN_PROGRESS.
- Lease/claim hết hạn và worker khác tiếp quản.
- Event ID tồn tại nhưng payload hash khác.
- Inbox store timeout hoặc unavailable.
- Retention hết hạn rồi event cũ được replay.

Nếu dùng trạng thái IN_PROGRESS, cần lease/owner/version và quy tắc xử lý claim bị bỏ dở. Nếu chỉ dùng một boolean processed, khó phân biệt đang chạy với đã hoàn tất.

## 4. Mô phỏng mất kết nối

Mất kết nối không phải một loại lỗi duy nhất. Vị trí của lỗi quyết định client có biết operation đã xảy ra hay chưa.

### Các thời điểm cần phân biệt

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant N as Network
    participant R as Remote service
    C->>N: Send request
    N->>R: Deliver request
    R->>R: Commit side effect
    R--xN: Response lost
    N--xC: Connection reset / timeout
    Note over C,R: Client không biết remote đã commit
    C->>N: Retry with same idempotency key
    N->>R: Retry request
    R-->>C: Return original result
~~~

### Ma trận lỗi kết nối

| Điểm lỗi | Remote có thể đã nhận request? | Side effect có thể đã commit? | Cách xử lý |
|---|---|---|---|
| DNS/connect thất bại trước khi gửi | Thường chưa | Thường chưa | Retry theo policy |
| Request bị đứt khi đang gửi | Không chắc | Có thể | Dùng idempotency key |
| Server nhận nhưng lỗi trước commit | Có | Chưa | Retry nếu lỗi transient |
| Server commit, response bị mất | Có | Có | Retry cùng key hoặc query trạng thái |
| Response về client nhưng client crash trước ACK | Có | Có | Source replay; sink phải idempotent |
| Connection mất khi stream đang chạy | Có nhiều record in-flight | Có thể một phần đã commit | Resume từ checkpoint/offset và deduplicate |

Client thường không thể suy ra trạng thái remote chỉ từ SocketException hoặc TimeoutException. Lỗi transport cho biết response không tới được, không chứng minh server chưa thực hiện side effect.

### Retry với cùng idempotency key

Mọi attempt của cùng một logical operation phải dùng cùng key. Nếu tạo key mới cho mỗi retry, remote xem mỗi attempt là một operation mới và có thể tạo duplicate.

### Backoff và jitter

Retry nên có:

- Giới hạn attempts.
- Deadline tổng.
- Exponential backoff.
- Jitter để tránh nhiều worker retry cùng thời điểm.
- Phân loại lỗi retryable/permanent.
- Circuit breaker hoặc rate limit khi dependency quá tải.

Không retry ngay lập tức trong vòng lặp nóng. Retry storm có thể làm dependency phục hồi chậm hơn.

## 5. ACK boundary và thứ tự commit

Một câu hỏi quan trọng trong dataflow là source được ACK lúc nào?

~~~mermaid
flowchart TD
    A["Receive event"] --> B["Process"]
    B --> C["Commit durable outcome"]
    C --> D["ACK source"]
~~~

### ACK quá sớm

~~~text
receive event
ACK source
call external sink
process crashes
~~~

Nếu crash sau ACK nhưng trước khi sink commit, source sẽ không phát lại record. Kết quả là mất dữ liệu.

### ACK sau commit

~~~text
receive event
call idempotent sink
confirm durable outcome
ACK source
~~~

Nếu crash sau sink commit nhưng trước ACK, source có thể phát lại. Sink phải nhận ra cùng idempotency key và trả lại kết quả cũ mà không tạo side effect mới.

### Commit outcome không rõ

Nếu client timeout sau khi gửi request, đừng ACK chỉ vì đã hết retry budget. Hãy giữ record chưa ACK, tra cứu operation bằng key hoặc retry cùng key. Nếu hệ thống đích không hỗ trợ idempotency/query, cần reconciliation hoặc quy trình xử lý thủ công.

### ACK DLQ

Nếu record lỗi được route sang DLQ, chỉ ACK source sau khi DLQ đã ghi bền vững. Nếu DLQ unavailable, giữ record chưa ACK hoặc dừng/pause partition theo policy. Không drop record chỉ vì error path bị lỗi.

## 6. Kiểm thử side effect bên ngoài

Side effect là thay đổi xảy ra ngoài phạm vi tính toán thuần của operator:

- Ghi database.
- Trừ tiền hoặc authorize payment.
- Gửi email/SMS/push notification.
- Publish message.
- Ghi file/object storage.
- Gọi API tạo ticket, đơn hàng hoặc shipment.

### Phân loại khả năng idempotency

| Side effect | Cơ chế nên kiểm tra |
|---|---|
| Database insert/update | Unique key, upsert, transaction |
| Payment API | Provider idempotency key và query operation status |
| Message publish | Outbox, producer idempotence hoặc dedupe ở consumer |
| Email/SMS | Provider message key nếu có; nếu không cần duplicate policy/reconciliation |
| Object storage | Deterministic object key, conditional write hoặc version check |
| External workflow | Operation ID, status lookup và compensating action |

Không phải provider nào cũng hỗ trợ idempotency. Nếu không có, cần thiết kế giới hạn retry, kiểm tra trạng thái từ API khác hoặc xử lý reconciliation.

### Test không nên gọi production

Unit test dùng fake/stub để kiểm tra quyết định và retry. Integration test dùng sandbox hoặc service/container riêng. Không dùng credential production và không gửi payment/email thật trong test suite tự động.

### Kiểm tra side effect count

Không chỉ assert response cuối. Hãy đếm số lần tác động thực sự được tạo:

- Số payment record.
- Số database row.
- Số message publish.
- Số email request.
- Số object được tạo.

Hai lần gọi trả cùng response chưa chứng minh side effect chỉ xảy ra một lần.

## 7. Transactional outbox và inbox

Khi một transaction database cần cập nhật business state và phát event, transactional outbox giúp tránh khoảng hở giữa commit database và publish message.

~~~mermaid
flowchart TD
    C["Business command"] --> T["DB transaction"]
    T --> B["Update business state"]
    T --> O["Insert outbox row"]
    B --> K["Commit"]
    O --> K
    K --> R["Outbox relay"]
    R --> M["Message broker"]
    M --> I["Consumer inbox"]
    I --> S["Idempotent side effect"]
~~~

Trong cùng database transaction:

1. Cập nhật business state.
2. Ghi outbox event với event ID ổn định.
3. Commit cả hai.

Outbox relay đọc row chưa publish và gửi tới broker. Relay có thể publish lặp nếu crash sau publish nhưng trước khi đánh dấu sent; consumer inbox hoặc sink idempotency phải xử lý duplicate.

### Những test cần có

- Business update và outbox insert cùng commit.
- Transaction rollback thì không có outbox event.
- Relay crash trước publish.
- Relay publish thành công nhưng crash trước khi mark sent.
- Relay gửi lại cùng event ID.
- Consumer nhận cùng event nhiều lần.
- Inbox unique constraint ngăn hai worker xử lý cùng event.
- External sink commit nhưng consumer crash trước ACK.

Outbox/inbox cung cấp các boundary bền vững, nhưng không tự tạo một distributed transaction exactly-once cho mọi hệ thống bên ngoài.

## 8. Chiến lược test theo tầng

| Tầng test | Mục tiêu | Công cụ/kỹ thuật |
|---|---|---|
| Unit | Kiểm tra classifier, idempotency key, retry policy | Fake, stub, deterministic clock |
| Component | Kiểm tra consumer + inbox/outbox + sink adapter | In-memory DB hoặc test database |
| Contract | Kiểm tra API/producer/consumer cùng hiểu key và response | Provider sandbox, schema contract |
| Integration | Kiểm tra broker, database và network boundary | Container/service test environment |
| Fault injection | Tạo timeout, reset, crash và duplicate | Proxy lỗi, fake transport, kill worker |
| End-to-end | Kiểm tra recovery từ source tới durable sink | Test environment gần production |

### Unit test

Không cần khởi chạy broker thật để kiểm tra một retry policy thuần. Inject clock, random source và sleeper để test backoff mà không phải chờ thời gian thật.

### Integration test

Kiểm tra unique constraint, transaction isolation, outbox relay và behavior của database/broker thật. In-memory fake không thể chứng minh transaction semantics của production database.

### Fault injection

Đặt lỗi ở một điểm cụ thể:

- Trước khi gửi request.
- Sau khi remote nhận request.
- Sau khi remote commit.
- Trước khi client nhận response.
- Sau khi sink commit nhưng trước source ACK.
- Trong lúc reconnect hoặc rebalance.

Mỗi test cần biết chính xác điểm fault để kết quả có thể tái lập.

## 9. Java 17: fake external gateway có idempotency

Ví dụ sau mô phỏng payment gateway. Gateway lưu kết quả theo idempotency key. Test có thể yêu cầu gateway làm mất response đầu tiên sau khi đã commit; retry cùng key trả lại receipt cũ và không tạo payment thứ hai.

~~~java
import java.util.concurrent.CompletionException;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

final class FakePaymentGateway {
    record Charge(long amountCents, String receipt) {}

    private final ConcurrentMap<String, Charge> committed =
        new ConcurrentHashMap<>();
    private final AtomicInteger sideEffectCount = new AtomicInteger();
    private final AtomicBoolean loseNextResponse = new AtomicBoolean();

    void loseNextResponseAfterCommit() {
        loseNextResponse.set(true);
    }

    String charge(String idempotencyKey, long amountCents) {
        Charge charge = committed.computeIfAbsent(idempotencyKey, key -> {
            sideEffectCount.incrementAndGet();
            return new Charge(amountCents, "receipt-" + key);
        });

        if (charge.amountCents() != amountCents) {
            throw new IllegalArgumentException(
                "Idempotency key reused with a different amount"
            );
        }

        if (loseNextResponse.compareAndSet(true, false)) {
            // Remote side effect đã commit; chỉ response bị mất.
            throw new CompletionException(
                new TimeoutException("Response lost after remote commit")
            );
        }

        return charge.receipt();
    }

    int sideEffectCount() {
        return sideEffectCount.get();
    }
}
~~~

### Test retry sau khi response bị mất

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.concurrent.CompletionException;
import org.junit.jupiter.api.Test;

class FakePaymentGatewayTest {
    @Test
    void retryAfterLostResponseDoesNotChargeTwice() {
        FakePaymentGateway gateway = new FakePaymentGateway();
        gateway.loseNextResponseAfterCommit();

        assertThrows(
            CompletionException.class,
            () -> gateway.charge("tenant-1:event-42:payment", 500)
        );

        String receipt = gateway.charge(
            "tenant-1:event-42:payment", 500
        );

        assertEquals("receipt-tenant-1:event-42:payment", receipt);
        assertEquals(1, gateway.sideEffectCount());
    }

    @Test
    void sameKeyWithDifferentPayloadIsRejected() {
        FakePaymentGateway gateway = new FakePaymentGateway();
        gateway.charge("event-42:payment", 500);

        assertThrows(
            IllegalArgumentException.class,
            () -> gateway.charge("event-42:payment", 900)
        );

        assertEquals(1, gateway.sideEffectCount());
    }
}
~~~

Test đầu tiên xác minh trường hợp nguy hiểm: server đã commit nhưng client thấy timeout. Test thứ hai bảo đảm cùng key không thể đại diện cho hai amount khác nhau.

Fake này chỉ mô phỏng contract idempotency trong một process. Production cần lưu key và kết quả bền vững, có retention phù hợp và xử lý concurrency giữa nhiều instance.

## 10. Java 17: kiểm thử duplicate đồng thời

Hai worker có thể nhận cùng event cùng lúc do redelivery, rebalance hoặc race ở tầng consumer. External gateway phải atomically deduplicate theo key.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class ConcurrentDuplicateTest {
    @Test
    void concurrentDeliveriesCreateOneExternalEffect() throws Exception {
        FakePaymentGateway gateway = new FakePaymentGateway();
        ExecutorService workers = Executors.newFixedThreadPool(2);

        try {
            String key = "tenant-1:event-42:payment";
            CountDownLatch ready = new CountDownLatch(2);
            CountDownLatch start = new CountDownLatch(1);
            java.util.function.Supplier<String> call = () -> {
                ready.countDown();
                try {
                    if (!start.await(2, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("Start signal timed out");
                    }
                } catch (InterruptedException error) {
                    Thread.currentThread().interrupt();
                    throw new CompletionException(error);
                }
                return gateway.charge(key, 500);
            };

            CompletableFuture<String> first = CompletableFuture.supplyAsync(
                call, workers
            );
            CompletableFuture<String> second = CompletableFuture.supplyAsync(
                call, workers
            );

            assertTrue(ready.await(2, TimeUnit.SECONDS));
            start.countDown();
            CompletableFuture.allOf(first, second)
                .get(3, TimeUnit.SECONDS);

            assertEquals(first.join(), second.join());
            assertEquals(1, gateway.sideEffectCount());
        } finally {
            workers.shutdownNow();
        }
    }
}
~~~

`ConcurrentHashMap.computeIfAbsent` giúp fake thực hiện thao tác tạo receipt một lần cho cùng key trong một JVM. Test này không chứng minh database cluster hoặc payment provider có cùng guarantee; cần contract/integration test với hệ thống thật trong môi trường kiểm thử.

## 11. Java 17: kiểm tra ACK sau durable side effect

Ví dụ sau mô phỏng source chỉ ACK sau khi gateway trả về receipt. Nếu response bị mất sau commit, lần xử lý đầu không ACK; source có thể giao lại event. Retry cùng key lấy receipt cũ rồi ACK.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.concurrent.CompletionException;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

record Delivery(String eventId, long sourceOffset, long amountCents) {}

interface SourceAcknowledger {
    void ack(long offset);
}

final class DeliveryHandler {
    static String process(
            Delivery delivery,
            FakePaymentGateway gateway,
            SourceAcknowledger source) {

        String receipt = gateway.charge(
            delivery.eventId() + ":payment",
            delivery.amountCents()
        );

        // Chỉ ACK sau khi gateway xác nhận durable outcome.
        source.ack(delivery.sourceOffset());
        return receipt;
    }
}

class AckBoundaryTest {
    @Test
    void lostResponseLeavesSourceUnackedAndRetrySettlesIt() {
        FakePaymentGateway gateway = new FakePaymentGateway();
        AtomicInteger ackCount = new AtomicInteger();
        SourceAcknowledger source = offset -> ackCount.incrementAndGet();
        Delivery delivery = new Delivery("event-42", 9001, 500);
        gateway.loseNextResponseAfterCommit();

        assertThrows(
            CompletionException.class,
            () -> DeliveryHandler.process(delivery, gateway, source)
        );
        assertEquals(0, ackCount.get());

        DeliveryHandler.process(delivery, gateway, source);

        assertEquals(1, gateway.sideEffectCount());
        assertEquals(1, ackCount.get());
    }
}
~~~

Test xác minh hai invariant: source chưa ACK khi outcome chưa được xác nhận; retry cùng event không tạo side effect lần hai. Trong hệ thống thật, ACK có thể là commit offset theo partition/batch thay vì callback đơn lẻ, nhưng boundary vẫn phải được xác định rõ.

## 12. Kiểm thử mất kết nối và reconnect

### Test theo từng điểm fault

| Kịch bản | Fault injection | Assertion |
|---|---|---|
| Connect refused | Từ chối kết nối trước request | Retry có giới hạn; không có side effect |
| Request timeout trước remote commit | Remote trả lỗi trước commit | Retry tạo một kết quả |
| Response dropped sau commit | Remote lưu kết quả rồi đóng connection | Retry cùng key không tạo duplicate |
| Reset giữa stream | Ngắt connection sau một số record | Resume từ offset/checkpoint, không mất record |
| Broker reconnect | Restart broker hoặc consumer session | Redelivery được deduplicate |
| ACK timeout | Giả lập commit ACK không tới client | Consumer không tự coi record đã settle |
| Slow dependency | Tăng response delay | Timeout/backpressure hoạt động theo policy |
| Dependency unavailable | Trả lỗi liên tục | Circuit breaker/retry budget/DLQ đúng |

### Kiểm tra reconnect không tạo retry storm

Khi dependency phục hồi, nhiều worker có thể cùng retry. Kiểm tra:

- Backoff có jitter.
- Số request đồng thời không vượt giới hạn.
- Circuit breaker chuyển trạng thái đúng.
- Retry không vượt deadline.
- Source pause/resume không làm mất offset.
- Duplicate sau reconnect vẫn cùng idempotency key.

### Kiểm tra checkpoint và replay

Với stream có checkpoint:

1. Phát một nhóm record có sequence rõ ràng.
2. Đợi checkpoint hoàn tất.
3. Cho một số record đi qua sink.
4. Dừng worker trước checkpoint tiếp theo.
5. Khởi động lại từ checkpoint gần nhất.
6. Xác minh record được replay có thể lặp nhưng durable effect không lặp.
7. Xác minh record chưa commit không bị bỏ qua.

Không chỉ kiểm tra tổng count. So sánh tập event ID, sink state và source offset để phát hiện mất/duplicate.

## 13. Kiểm thử outbox relay và consumer inbox

### Outbox relay

| Điểm crash | Trạng thái sau restart | Điều cần test |
|---|---|---|
| Trước DB commit | Business update/outbox đều rollback | Không có event được publish |
| Sau DB commit, trước publish | Outbox còn pending | Relay publish sau restart |
| Sau publish, trước mark sent | Event có thể publish lại | Consumer dedupe cùng event ID |
| Sau mark sent | Event đã được bàn giao | Không publish lại ngoài policy |

### Consumer inbox

| Điểm crash | Rủi ro | Điều cần test |
|---|---|---|
| Trước inbox insert | Event sẽ được redeliver | Xử lý lần đầu bình thường |
| Sau inbox claim, trước business update | Claim bị bỏ dở | Lease/recovery xử lý IN_PROGRESS |
| Trong transaction | Partial update | Rollback toàn transaction |
| Sau DB commit, trước broker ACK | Redelivery | Inbox unique key ngăn update lặp |
| Sau ACK | Event đã settle | Replay không lặp business effect |

Nếu inbox và business state ở cùng database, test transaction thật để chứng minh atomicity. Nếu side effect nằm ở hệ thống khác, inbox không thể tự đảm bảo atomicity xuyên hệ thống.

## 14. Kiểm thử external side effect theo loại

### Database

- Gửi cùng event hai lần và kiểm tra row count.
- Gửi đồng thời hai transaction cùng idempotency key.
- Mô phỏng commit thành công nhưng client mất response.
- Kiểm tra unique constraint và upsert semantics.
- Kiểm tra transaction rollback khi một bước thất bại.

### Payment

- Gửi cùng idempotency key nhiều lần.
- Dùng cùng key với payload khác và xác minh provider từ chối.
- Timeout sau authorization/capture.
- Query operation status sau kết quả không xác định.
- Kiểm tra refund/void compensation nếu workflow cần rollback nghiệp vụ.

### Email/SMS/notification

- Kiểm tra provider có hỗ trợ request ID hoặc idempotency key không.
- Phân biệt request accepted với message delivered.
- Retry khi response bị mất có tạo hai notification không?
- Nếu không thể dedupe, định nghĩa duplicate tolerance và reconciliation.

### Message broker

- Publish rồi mất response.
- Retry cùng event ID.
- Consumer commit business effect rồi crash trước ACK.
- Kiểm tra producer/consumer idempotency và offset commit.

### Object storage

- Ghi object cùng deterministic key nhiều lần.
- Mất response sau upload.
- Kiểm tra conditional write/versioning.
- Đảm bảo retry không tạo object rác hoặc ghi đè sai phiên bản.

## 15. Deterministic test và fault injection

Một test đáng tin cậy phải điều khiển được thời điểm lỗi. Tránh dùng `Thread.sleep` để hy vọng race condition xuất hiện.

### Dùng latch/barrier

Có thể dùng CountDownLatch, CyclicBarrier hoặc CompletableFuture để:

- Tạm dừng worker ngay trước commit.
- Cho hai worker cùng tranh một idempotency key.
- Chờ server fake commit xong rồi mới làm mất response.
- Điều khiển thời điểm source redeliver.

### Dùng clock giả

Retry/backoff test nên inject Clock hoặc abstraction thời gian. Test tăng thời gian giả để kiểm tra deadline và retry schedule mà không phải chờ nhiều giây.

### Dùng fault-injecting adapter

Tạo adapter có thể cấu hình:

- Fail trước khi gửi.
- Delay response.
- Drop response sau commit.
- Trả 429/503/timeout.
- Reset connection sau N record.
- Trả cùng kết quả cho duplicate key.

Fault phải được kích hoạt tường minh theo test case để test có thể lặp lại.

### Không dùng test flaky làm bằng chứng

Test chạy lúc pass lúc fail do sleep, timing hoặc shared state không chứng minh được recovery đúng. Hãy dùng synchronization primitive, isolated data và timeout test hữu hạn.

## 16. Metrics và bằng chứng cần quan sát

| Metric/log | Mục đích |
|---|---|
| event_received_total | Tổng record được nhận |
| duplicate_detected_total | Số lần phát hiện duplicate |
| idempotency_hit_total | Số lần trả kết quả cũ theo key |
| external_effect_created_total | Số side effect thực sự tạo |
| external_request_attempt_total | Tổng số lần gọi dependency |
| connection_error_total | Lỗi kết nối theo dependency |
| retry_attempt_total | Số attempt retry |
| retry_exhausted_total | Số record hết retry budget |
| source_ack_total | Số record/offset được ACK |
| unacked_inflight | Record đã nhận nhưng chưa settle |
| dlq_write_failure_total | Lỗi ghi DLQ |
| outbox_pending | Event đang chờ relay |
| inbox_duplicate_total | Duplicate bị inbox chặn |
| reconciliation_required_total | Operation có kết quả không xác định |

Log cần có event ID, idempotency key đã mask nếu nhạy cảm, attempt, source partition/offset, dependency, operation ID và correlation ID. Không log credential hoặc dữ liệu thanh toán nhạy cảm.

### Đối chiếu ba góc nhìn

Khi test hoàn tất, đối chiếu:

1. Source: event nào đã ACK, event nào còn pending?
2. Pipeline: event nào success, retry, duplicate, DLQ hoặc in-flight?
3. Sink: có bao nhiêu durable side effect thực sự được tạo?

Chỉ khi ba góc nhìn nhất quán mới có thể kết luận pipeline không mất hoặc tạo lặp tác động.

## 17. Những lỗi kiểm thử thường gặp

| Lỗi | Vì sao không đủ | Cách làm tốt hơn |
|---|---|---|
| Chỉ test một lần gọi thành công | Không bao phủ redelivery | Gửi cùng event nhiều lần |
| Dùng payload equality làm dedupe | Hai event hợp lệ có thể giống payload | Dùng event ID ổn định |
| Tạo idempotency key mới mỗi retry | Remote xem retry là operation mới | Giữ key qua mọi attempt |
| Chỉ assert HTTP response | Không biết side effect đã lặp chưa | Đếm durable effect |
| Giả định timeout nghĩa là chưa commit | Response có thể mất sau commit | Test ambiguous outcome |
| ACK trước khi sink durable | Crash có thể làm mất record | ACK sau commit/handoff |
| Đánh dấu processed trước side effect | Crash có thể làm mất tác động | Transaction/inbox/outbox/idempotency |
| Dùng in-memory dedupe để chứng minh cluster safety | Không kiểm tra atomicity nhiều instance | Test unique constraint hoặc distributed store |
| Dùng sleep để tạo race | Test không deterministic | Latch/barrier và controlled fake |
| Không test DLQ unavailable | Error record có thể bị mất | Giữ unacked hoặc pause theo policy |
| Retry vô hạn trong test | Test treo và che retry storm | Retry budget và deadline |
| Gọi production API trong test | Tạo tác động thật và khó tái lập | Fake, sandbox hoặc test container |

## 18. Bài tập vận dụng

### Bài 1 — Phân biệt duplicate

Hai event có payload giống hệt nhưng event ID khác nhau. Một event có cùng ID nhưng amount khác ở lần redelivery. Xác định trường hợp nào là duplicate và trường hợp nào là identity conflict.

### Bài 2 — Response bị mất sau commit

Payment gateway đã charge thành công nhưng response timeout. Thiết kế retry cùng idempotency key và các assertion để chứng minh chỉ có một charge.

### Bài 3 — Concurrent delivery

Hai consumer nhận cùng event trong khoảng thời gian gần như đồng thời. Xác định race trong check-then-act và đề xuất unique constraint hoặc atomic claim.

### Bài 4 — ACK boundary

So sánh hai thứ tự: ACK trước sink commit và ACK sau sink commit. Mô tả failure window và cách phục hồi của từng thứ tự.

### Bài 5 — Connection reset

Một stream connection bị reset sau record thứ 100. Thiết kế test restart từ offset/checkpoint và đối chiếu event ID với sink.

### Bài 6 — Outbox relay

Relay publish event rồi crash trước khi mark outbox row sent. Thiết kế test chứng minh consumer inbox ngăn business update lặp.

### Bài 7 — Provider không hỗ trợ idempotency

Một email provider không có idempotency key hoặc status lookup. Đề xuất policy retry, duplicate tolerance và reconciliation phù hợp.

### Bài 8 — Fault matrix

Thiết kế fault injection cho các điểm: trước request, sau remote commit, trước ACK, DLQ unavailable và worker crash. Ghi invariant cần kiểm tra cho từng điểm.

### Checklist trước khi phát hành dataflow có side effect

- Event ID có ổn định qua retry, replay và reconnect không?
- Duplicate được phát hiện theo key nào và trong scope nào?
- Cùng key nhưng payload khác có bị phát hiện không?
- Concurrent claim có atomic không?
- External API có idempotency key hoặc operation lookup không?
- Timeout sau commit có được coi là ambiguous outcome không?
- Retry có dùng cùng key, max attempts, deadline, backoff và jitter không?
- Source ACK chỉ sau durable output hoặc durable DLQ handoff chưa?
- Outbox và inbox có transaction/unique constraint phù hợp không?
- Worker crash ở từng failure window đã được test chưa?
- DLQ unavailable có làm record bị mất không?
- Sink side effect count đã được đối chiếu với source ACK và event identity chưa?
- Test có deterministic, cô lập dữ liệu và tránh gọi production không?
- Metrics/log có đủ event ID, attempt, offset, dependency và operation ID không?
- Có reconciliation cho operation không thể xác định trạng thái commit không?

Kiểm thử duplicate, mất kết nối và side effect phải tập trung vào trạng thái bền vững sau mỗi failure window. Một timeout không chứng minh remote chưa commit; một ACK không chứng minh sink đã lưu; một response thành công không chứng minh side effect chỉ xảy ra một lần. Khi event identity ổn định, sink idempotent, ACK đặt sau durable outcome và fault injection bao phủ các điểm crash quan trọng, dataflow có thể phục hồi an toàn trước redelivery và lỗi mạng.
