# Kiểm thử cập nhật đồng thời và tính lũy đẳng

## 1. Cập nhật không mất và gửi lặp không tạo thêm tác dụng là hai hợp đồng

Một bộ đếm được 100 worker cập nhật. Một yêu cầu khác bị timeout rồi được gửi lại ba lần. Nếu chỉ kiểm tra “không có exception”, hệ thống có thể vừa mất cập nhật hợp lệ vừa thực hiện một nghiệp vụ nhiều lần.

Cần phân biệt:

- **An toàn khi cập nhật đồng thời:** các yêu cầu hợp lệ không làm mất thay đổi hoặc phá bất biến khi chồng lấn.
- **Tính lũy đẳng:** thực hiện lại cùng một thao tác theo định danh và hợp đồng đã xác định không tạo thêm tác dụng nghiệp vụ ngoài lần đầu.
- **Độ tin cậy giao nhận:** client có biết yêu cầu đã tới và được thực hiện hay chưa không?

`INCR` giúp một phép tăng không bị mất do chuỗi đọc–sửa–ghi ở client. Nhưng gửi hai lần `INCR` vẫn tăng hai lần. Ngược lại, `SET` cùng một value có thể giữ nội dung cuối giống nhau, nhưng `SET` kèm TTL tương đối có thể thay deadline sau mỗi lần gửi. Lũy đẳng phải được định nghĩa trên toàn bộ tác dụng mà ứng dụng quan tâm.

Bài này trình bày cách viết bất biến, tạo cơ hội cạnh tranh có kiểm soát, kiểm tra request gửi lặp và nhận biết giới hạn của bằng chứng test trên Redis.

## 2. Bắt đầu bằng bất biến có thể kiểm tra

Một bất biến là điều phải đúng bất kể request nào chạy trước trong các thứ tự hợp lệ.

| Bài toán | Bất biến chính | Bằng chứng bổ sung |
| --- | --- | --- |
| Counter cộng các delta hợp lệ | Tổng cuối bằng tổng đầu cộng mọi delta đã được chấp nhận một lần | Kết quả từng lượt nằm trong lịch sử hợp lệ |
| Giữ chỗ tồn kho | Không bán vượt số lượng và không tồn kho âm | Số lượng còn lại cộng lượng đã giữ bằng số đầu |
| Cập nhật revision | Bản cũ không ghi đè bản mới hơn đã được chấp nhận | Trạng thái từ chối/CAS đúng |
| Xử lý message gửi lại | Một event ID không tạo tác dụng phụ thêm | Replay trả trạng thái/kết quả theo hợp đồng |
| Idempotency key bị dùng sai | Cùng key nhưng payload khác bị từ chối hoặc xử lý theo chính sách rõ | Không âm thầm áp payload thứ hai |

Không chỉ kiểm tra tổng cuối nếu các response trả sai vẫn làm caller đưa ra quyết định sai. Ví dụ hai lời gọi cùng được báo “giữ chỗ thành công” nhưng tồn kho chỉ bị trừ một lần vẫn là vi phạm hợp đồng.

Cũng không ép luồng số 1 phải thắng. Với các request chồng lấn, có thể có nhiều thứ tự hợp lệ; assertion phải tập trung vào bất biến và quan hệ trước–sau được hợp đồng yêu cầu.

## 3. Tái hiện lost update bằng lịch xen kẽ

Một triển khai Java dễ sai:

```java
long before = Long.parseLong(commands.get(counterKey));
commands.set(counterKey, Long.toString(before + 1));
```

Với tổng ban đầu 0:

| Bước | Worker A | Worker B | Giá trị Redis |
| --- | --- | --- | --- |
| 1 | GET → 0 | | 0 |
| 2 | | GET → 0 | 0 |
| 3 | SET 1 | | 1 |
| 4 | | SET 1 | 1 |

Hai thao tác tăng đã được yêu cầu nhưng tổng chỉ tăng một. Redis xử lý từng lệnh đúng; chuỗi lệnh ứng dụng không phải một thao tác nguyên tử.

Dùng một phép tăng phù hợp ở server:

```java
Long after = commands.incr(counterKey);
```

Lệnh `INCR` hoạt động trên số nguyên lưu trong Redis String; nó không tự hiểu một JSON object hoặc object Java serialize tùy ý. Semantics và giới hạn số nguyên được mô tả tại [Redis INCR](https://redis.io/docs/latest/commands/incr/).

Nếu cần “kiểm tra đủ hàng rồi trừ”, một `DECRBY` đơn không bao gồm điều kiện không âm. Cần kiểm tra và cập nhật cùng phạm vi nguyên tử, rồi test bất biến tồn kho tương ứng.

Để chứng minh lỗi đọc–sửa–ghi, có thể đặt một barrier **sau khi cả hai đã đọc** và trước khi ghi trong một implementation thử nghiệm. Barrier ở đầu request chỉ làm request bắt đầu gần nhau; nó chưa buộc cả hai cùng đọc một giá trị.

## 4. Harness đồng thời cũng phải đúng

Một test tạo 20 future rồi đọc tổng ngay có thể thất bại vì chưa đợi xong, chứ không phải do Redis mất cập nhật. Một test submit task nhưng không đọc kết quả có thể bỏ qua exception bên trong task.

Harness cần:

1. Chuẩn bị trạng thái trước khi mở cửa cho các tác vụ.
2. Đưa các tác vụ tới một điểm bắt đầu được điều phối.
3. Chờ tất cả kết quả với deadline hữu hạn.
4. Đưa exception từ worker về test thread.
5. Đọc trạng thái cuối sau khi các tác vụ đã kết thúc.
6. Dừng executor và không để task chạy qua teardown/test kế tiếp.

`CountDownLatch` phù hợp cho một cổng bắt đầu một lần; `CyclicBarrier` có thể phù hợp cho các điểm gặp lặp lại. Không dùng `Thread.sleep(10)` làm lời hứa rằng mọi thread chắc chắn đã sẵn sàng. Xem [CountDownLatch của Java 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html).

Không tạo nhiều task đợi latch hơn số thread có thể tới latch, rồi yêu cầu mọi task đều báo ready trước khi mở cổng. Ví dụ pool 4 thread, 20 task đều phải ready sẽ kẹt ở 4 task đầu. Chọn mô hình worker hoặc kích thước nhóm phù hợp.

`Future.get(timeout, unit)` vừa lấy kết quả vừa làm lỗi tác vụ có thể được quan sát; không coi `isDone()` là bằng chứng task thành công. API được mô tả tại [Future](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html).

## 5. Hợp đồng lũy đẳng phải có phạm vi và payload

Một hợp đồng request ví dụ:

```text
Phạm vi: một counter/aggregate cụ thể
requestId: định danh một yêu cầu nghiệp vụ, giữ nguyên khi retry
payload: delta dương của yêu cầu đó

Chưa gặp requestId → áp delta, lưu kết quả
Đã gặp requestId + cùng delta → trả lại kết quả gốc, không tăng thêm
Đã gặp requestId + delta khác → CONFLICT, không tăng thêm
```

Cùng payload không có nghĩa cùng nghiệp vụ. Hai khách mua cùng một món với số lượng 1 vẫn là hai yêu cầu khác nếu request ID khác. Ngược lại, retry cùng nghiệp vụ phải giữ nguyên request ID, không sinh UUID mới sau mỗi timeout.

Với payload nhiều field, cần một biểu diễn hoặc fingerprint chuẩn hóa gắn với ý nghĩa nghiệp vụ. Đổi thứ tự JSON field không nên vô ý tạo một request khác nếu hợp đồng coi nó là cùng payload. Phải quyết định cả tenant, resource, thao tác, version schema và đơn vị của các giá trị có thuộc phạm vi so sánh hay không.

Không sử dụng một request ID toàn cục do client tùy ý chọn mà bỏ qua danh tính/tenant. Test cần chứng minh hai phạm vi hợp lệ không đọc nhầm kết quả của nhau.

## 6. Vì sao một dấu SET NX chưa đủ cho mọi nghiệp vụ?

Một mẫu dễ thiếu bước:

```text
SET request:r-42 processing NX PX ...
    ↓
thực hiện tác dụng nghiệp vụ
    ↓
ghi done
```

Các cửa sổ cần kiểm tra:

- Chết sau khi có dấu nhưng trước tác dụng: bản gửi lại có thể bị chặn dù chưa thực hiện gì.
- Tác dụng thành công nhưng chết trước `done`: bản gửi lại không biết đã thành công hay chưa.
- Lease hết hạn khi worker cũ vẫn chạy: worker mới có thể thực hiện chồng lấn.
- Dấu bị eviction hoặc mất sau failover: hệ thống quên request đã xử lý.

Một marker hữu ích cần nằm trong một giao thức trạng thái/quyền sở hữu và có kết quả/khả năng đối soát phù hợp. Không biến một response `SET NX` thành lời hứa đúng một lần cho một API thanh toán hoặc một transaction database ngoài Redis.

Trong ví dụ tiếp theo, tác dụng và sổ request đều nằm trong **cùng một Hash Redis**, nên có thể kiểm tra trên một phạm vi nguyên tử nhỏ. Đây là một mô hình học tập có giới hạn rõ, không phải giải pháp tổng quát cho mọi tác dụng phụ.

## 7. Ví dụ: tổng lũy đẳng trong một Hash

Một key của fixture:

```text
it:{batch-7}:counter
```

Dữ liệu bên trong:

```text
field total          → "7"
field request:r-42   → "7:7"
```

Value `7:7` nghĩa payload delta là 7 và kết quả tổng ngay sau lần áp request đó là 7. Nếu các request khác tăng tổng lên 20, replay `r-42` vẫn trả kết quả gốc 7 theo hợp đồng; nó không giả thành một cập nhật mới ở tổng 20.

Mô hình giới hạn delta và tổng trong một miền số nhỏ để phép tính Lua không phụ thuộc số nguyên vượt độ chính xác double. Ví dụ này không tự đặt TTL cho từng request field; phần retention được thảo luận riêng để không che mất việc hệ thống có thể quên lịch sử chống lặp.

Script thực hiện kiểm tra trước, rồi dùng một lệnh `HSET` cuối cùng để ghi cả tổng mới và kết quả request. `HSET` hỗ trợ nhiều cặp field/value; xem [Redis HSET](https://redis.io/docs/latest/commands/hset/).

## 8. Adapter Java và script minh họa

Ví dụ dùng Java 17 và Lettuce. Dependency client cần tương thích Redis đang thử; giữ cùng codec String UTF-8 ở cả đường ghi/đọc của bài.

File `IdempotentCounter.java`:

```java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.List;
import java.util.Objects;

public final class IdempotentCounter {
    public enum Status { APPLIED, REPLAY, CONFLICT }
    public record Result(Status status, long totalAfterOriginal) {}

    private static final String SCRIPT = """
        local requestId = ARGV[1]
        local deltaText = ARGV[2]
        if not requestId or #requestId == 0 or #requestId > 64
           or not string.match(requestId, '^[%w_-]+$') then
            return redis.error_reply('INVALID_REQUEST_ID')
        end
        if not deltaText or not string.match(deltaText, '^[1-9]%d*$') then
            return redis.error_reply('INVALID_DELTA')
        end
        local delta = tonumber(deltaText)
        if not delta or delta > 1000000 then
            return redis.error_reply('DELTA_OUT_OF_RANGE')
        end

        local field = 'request:' .. requestId
        local saved = redis.call('HGET', KEYS[1], field)
        if saved then
            local savedDelta, savedTotal = string.match(saved, '^(%d+):(%d+)$')
            if not savedDelta then
                return redis.error_reply('CORRUPT_REQUEST_RECORD')
            end
            if savedDelta ~= deltaText then
                return {'CONFLICT', savedTotal}
            end
            return {'REPLAY', savedTotal}
        end

        local currentText = redis.call('HGET', KEYS[1], 'total') or '0'
        local current = tonumber(currentText)
        if not current or current < 0 or current > 1000000000
           or current ~= math.floor(current) then
            return redis.error_reply('INVALID_COUNTER_STATE')
        end
        local next = current + delta
        if next > 1000000000 then
            return redis.error_reply('TOTAL_OUT_OF_RANGE')
        end
        local nextText = string.format('%.0f', next)
        redis.call('HSET', KEYS[1],
            'total', nextText,
            field, deltaText .. ':' .. nextText)
        return {'APPLIED', nextText}
        """;

    private final RedisCommands<String, String> commands;
    private final String key;

    public IdempotentCounter(RedisCommands<String, String> commands, String key) {
        this.commands = Objects.requireNonNull(commands);
        this.key = Objects.requireNonNull(key);
    }

    public Result add(String requestId, long delta) {
        List<Object> reply = commands.eval(
            SCRIPT, ScriptOutputType.MULTI,
            new String[] { key }, requestId, Long.toString(delta)
        );
        if (reply == null || reply.size() != 2) {
            throw new IllegalStateException("Unexpected script reply");
        }
        return new Result(
            Status.valueOf((String) reply.get(0)),
            Long.parseLong((String) reply.get(1))
        );
    }
}
```

Các kết quả có nghĩa:

| Status | Tác dụng | `totalAfterOriginal` |
| --- | --- | --- |
| APPLIED | Đã áp delta của request mới | Tổng sau lần áp đó |
| REPLAY | Không áp thêm | Kết quả đã lưu cho request gốc |
| CONFLICT | Từ chối payload mới cùng ID | Kết quả gốc để minh họa đối soát |

Trong sản phẩm, response conflict có thể không công khai kết quả gốc nếu chính sách dữ liệu không cho phép; ví dụ giả định caller được phép dùng aggregate đó.

Script ngắn có thực thi nguyên tử theo nghĩa không bị lệnh client khác chen giữa, nhưng Lua không cung cấp rollback tổng quát cho các ghi đã thực hiện nếu một lệnh sau lỗi. Ví dụ dồn thay đổi dữ liệu vào HSET cuối và không có thao tác ghi tiếp sau; vẫn cần xét lỗi tài nguyên, kết quả chưa biết và mất dữ liệu của hệ thống. Các nguyên tắc scripting có tại [Redis Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/).

Không cho phép đường ghi khác tự sửa `total` hoặc xóa request field ngoài giao thức. Test chỉ chứng minh hợp đồng khi những giả định sở hữu dữ liệu đó được giữ.

## 9. Fixture Redis thật cho các test

Bộ test dùng JUnit Jupiter, Testcontainers và Lettuce. Ví dụ có thể dùng Testcontainers 2.x với `org.testcontainers:testcontainers` và `org.testcontainers:testcontainers-junit-jupiter` cùng BOM, JUnit Jupiter và client theo dependency của dự án.

Đoạn fixture sau và các test tiếp theo đặt trong cùng một class. Tắt execution song song của các phương thức theo cấu hình dưới; các tác vụ cạnh tranh trong từng test do harness chủ động tạo.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.time.Duration;
import java.util.*;
import java.util.concurrent.*;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@Execution(ExecutionMode.SAME_THREAD)
class IdempotentCounterIntegrationTest {
    @Container
    static final GenericContainer<?> REDIS = new GenericContainer<>(
        DockerImageName.parse("redis:7.4.12-alpine")
    ).withExposedPorts(6379);

    private RedisClient client;
    private StatefulRedisConnection<String, String> connection;
    private RedisCommands<String, String> commands;
    private IdempotentCounter counter;
    private String key;

    @BeforeEach
    void setUp() {
        client = RedisClient.create(RedisURI.Builder
            .redis(REDIS.getHost(), REDIS.getMappedPort(6379))
            .withTimeout(Duration.ofSeconds(2))
            .build());
        connection = client.connect();
        commands = connection.sync();
        key = "it:{" + UUID.randomUUID() + "}:counter";
        counter = new IdempotentCounter(commands, key);
    }

    @AfterEach
    void tearDown() {
        try {
            if (connection != null) {
                connection.close();
            }
        } finally {
            if (client != null) {
                client.shutdown();
            }
        }
    }

    // Thêm helper và các @Test ở các phần sau vào đây.
}
```

Image được ghim cho fixture minh họa; chọn image tương ứng hợp đồng phiên bản của dự án. Container tự cấp host port, dữ liệu mỗi test dùng một key UUID riêng, không cần FLUSHDB và không dựa vào thứ tự các test.

Không giả định cổng host là 6379 hoặc host là localhost. Lấy mapping sau khi container đã start; lifecycle và địa chỉ động được giải thích trong [Testcontainers quickstart](https://java.testcontainers.org/quickstart/junit_5_quickstart/).

## 10. Helper khởi chạy nhóm tác vụ có deadline

Thêm helper vào class test:

```java
private static <T> List<T> runTogether(List<Callable<T>> tasks) throws Exception {
    if (tasks.isEmpty() || tasks.size() > 32) {
        throw new IllegalArgumentException("Use a bounded group of 1..32 tasks");
    }
    ExecutorService executor = Executors.newFixedThreadPool(tasks.size());
    CountDownLatch ready = new CountDownLatch(tasks.size());
    CountDownLatch start = new CountDownLatch(1);
    List<Future<T>> futures = new ArrayList<>();

    try {
        for (Callable<T> task : tasks) {
            futures.add(executor.submit(() -> {
                ready.countDown();
                if (!start.await(10, TimeUnit.SECONDS)) {
                    throw new TimeoutException("Start gate timed out");
                }
                return task.call();
            }));
        }
        assertTrue(ready.await(10, TimeUnit.SECONDS), "Workers not ready");
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(10);
        start.countDown();

        List<T> results = new ArrayList<>();
        for (Future<T> future : futures) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw new TimeoutException("Concurrent operation deadline exceeded");
            }
            results.add(future.get(remaining, TimeUnit.NANOSECONDS));
        }
        return results;
    } finally {
        start.countDown();
        for (Future<T> future : futures) {
            if (!future.isDone()) {
                future.cancel(true);
            }
        }
        executor.shutdownNow();
        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            throw new AssertionError("Test workers did not terminate");
        }
    }
}
```

Đây là helper cho một nhóm nhỏ trong bài, không phải bộ phát tải. Các tác vụ dùng cùng adapter/connection Lettuce cho lệnh thường; nếu test cần nhiều kết nối hoặc nhiều JVM, phải thiết kế fixture tương ứng.

Một deadline chung sau khi mở cổng tránh việc mỗi future được cấp thêm 10 giây làm tổng thời gian chờ kéo dài theo số tác vụ. Khi helper lỗi, cần giữ log/cause và cleanup đủ để task không chạy lẫn sang test khác.

Tài nguyên và command timeout của client vẫn cần hữu hạn. `future.cancel(true)` không chứng minh một command Redis đã gửi bị hoàn tác; nó là nỗ lực dừng tác vụ ở lớp Java.

## 11. Test các request khác nhau không mất cập nhật

```java
@Test
void distinctRequestsPreserveEveryAcceptedDelta() throws Exception {
    List<Callable<IdempotentCounter.Result>> tasks = new ArrayList<>();
    for (int i = 0; i < 16; i++) {
        String requestId = "r-" + i;
        tasks.add(() -> counter.add(requestId, 2));
    }

    List<IdempotentCounter.Result> results = runTogether(tasks);

    assertEquals("32", commands.hget(key, "total"));
    assertTrue(results.stream().allMatch(r ->
        r.status() == IdempotentCounter.Status.APPLIED));

    Set<Long> actualTotals = new HashSet<>();
    results.forEach(r -> actualTotals.add(r.totalAfterOriginal()));
    Set<Long> expectedTotals = new HashSet<>();
    for (long i = 1; i <= 16; i++) {
        expectedTotals.add(2 * i);
    }
    assertEquals(expectedTotals, actualTotals);
}
```

Không yêu cầu `r-0` có tổng 2. Thứ tự chạy có thể khác thứ tự submit. Test kiểm tra tổng cuối và tập kết quả hợp lệ, nên có khả năng phát hiện cả lost update lẫn response không khớp cập nhật.

Một biến thể counter chỉ dùng `INCRBY` cũng nên kiểm tra tổng delta và kết quả như vậy nếu hợp đồng yêu cầu trả tổng sau tăng. Với request có thể bị từ chối, tổng kỳ vọng phải dựa trên những request được chấp nhận theo mô hình, không cộng mọi yêu cầu gửi vào bất kể kết quả.

## 12. Test cùng request gửi đồng thời chỉ áp một lần

```java
@Test
void concurrentCopiesApplyOnlyOneEffectAndReplayOneResult() throws Exception {
    List<Callable<IdempotentCounter.Result>> tasks = new ArrayList<>();
    for (int i = 0; i < 16; i++) {
        tasks.add(() -> counter.add("same-request", 7));
    }

    List<IdempotentCounter.Result> results = runTogether(tasks);

    assertEquals("7", commands.hget(key, "total"));
    assertEquals(1L, results.stream().filter(r ->
        r.status() == IdempotentCounter.Status.APPLIED).count());
    assertEquals(15L, results.stream().filter(r ->
        r.status() == IdempotentCounter.Status.REPLAY).count());
    assertTrue(results.stream().allMatch(r -> r.totalAfterOriginal() == 7));
}
```

Đây là hợp đồng của adapter khi không có lỗi vận hành và mọi bản sao đều hoàn tất. Một hệ thống khác có thể trả trạng thái `IN_PROGRESS` cho bản gửi lặp thay vì chờ/trả replay ngay; test của nó phải phản ánh hợp đồng đó, không sao chép số APPLIED/REPLAY của ví dụ một cách máy móc.

Nếu chỉ kiểm tra `total == 7`, một implementation áp một lần nhưng trả 16 lần “APPLIED mới” vẫn có thể lọt. Vì vậy cần kiểm tra cả số lượt trạng thái và kết quả cho caller.

## 13. Test ID và payload bị sử dụng khác ý nghĩa

```java
@Test
void sameIdWithDifferentPayloadIsAConflict() {
    IdempotentCounter.Result first = counter.add("r-42", 3);
    IdempotentCounter.Result conflict = counter.add("r-42", 4);

    assertEquals(IdempotentCounter.Status.APPLIED, first.status());
    assertEquals(IdempotentCounter.Status.CONFLICT, conflict.status());
    assertEquals("3", commands.hget(key, "total"));
    assertEquals(3, conflict.totalAfterOriginal());
}

@Test
void equalPayloadWithDifferentIdsRepresentsTwoRequests() {
    counter.add("order-a", 7);
    counter.add("order-b", 7);

    assertEquals("14", commands.hget(key, "total"));
}
```

Cần thêm biến thể hai payload khác nhau của cùng ID cạnh tranh. Một payload được áp, payload còn lại conflict; payload nào thắng không được xác định bằng số thread. Tổng cuối phải bằng delta của lượt APPLIED và không bằng tổng hai delta.

Trong hệ có nhiều aggregate hoặc tenant, thêm test cùng request ID ở hai phạm vi hợp lệ. Nếu hợp đồng định danh là `(tenant, aggregate, requestId)`, hai phạm vi đó không được chia sẻ nhầm bản ghi chống lặp. Nếu hợp đồng cố ý toàn cục, phải test quy tắc toàn cục tương ứng.

## 14. Mô phỏng caller mất kết quả mà không áp thêm lần nữa

Một bài test ở mức giao thức ứng dụng:

```java
@Test
void retryAfterDiscardingTheFirstResponseKeepsTheOriginalEffect() {
    counter.add("r-lost-response", 5); // Cố ý không dùng response đầu.
    counter.add("another-request", 2);

    IdempotentCounter.Result retry = counter.add("r-lost-response", 5);

    assertEquals(IdempotentCounter.Status.REPLAY, retry.status());
    assertEquals(5, retry.totalAfterOriginal());
    assertEquals("7", commands.hget(key, "total"));
}
```

Test này chứng minh khi caller gửi lại cùng ID sau một lần đã áp, tổng không tăng thêm và kết quả gốc không bị thay bằng tổng hiện tại. Nó **không** tạo mất gói mạng thật hoặc kiểm tra mọi cấu hình reconnect của Lettuce.

Để kiểm tra transport, cần thêm fault injection ở vị trí có ý nghĩa: request đã tới server chưa, tác dụng đã ghi chưa và response đã tới caller chưa. Ngắt mạng trước mọi lần gửi chỉ kiểm tra đường không kết nối được, không kiểm tra cửa sổ “đã ghi nhưng mất response”.

Lettuce có cơ chế gửi lại/buffer theo cấu hình khi reconnect; việc retry có thể đến từ cả client và mã nghiệp vụ. Không suy một timeout là bằng chứng lệnh chưa chạy. Các giới hạn được nêu trong [Lettuce Command Execution Reliability](https://redis.github.io/lettuce/advanced-usage/command-execution-reliability/).

Nếu script được gọi bằng SHA trong ứng dụng thực, cần test đường script cache chưa có/NOSCRIPT theo adapter tương ứng. Việc nạp lại script không được cấp một request ID mới cho cùng nghiệp vụ.

## 15. Lưu vết từng operation để kiểm tra lịch sử mạnh hơn

Một tổng cuối đúng có thể che lỗi tạm thời hoặc response sai. Khi cần kiểm tra mạnh hơn, lưu history ở harness:

```text
operationId
requestId và payload chuẩn hóa
thời điểm bắt đầu theo đồng hồ đơn điệu của harness
thời điểm hoàn tất
kết quả hoặc loại lỗi/unknown
```

**Linearizability** là yêu cầu mỗi thao tác trông như có một điểm xảy ra duy nhất giữa lúc gọi và lúc trả, đồng thời tôn trọng thứ tự thực: nếu A đã trả trước khi B bắt đầu, lịch giải thích phải đặt A trước B. Các thao tác chồng lấn có thể được sắp theo nhiều thứ tự hợp lệ.

Không sort theo thời điểm submit hoặc số thread rồi so response với một thứ tự tùy ý. Một checker cần tìm được ít nhất một lịch tuần tự phù hợp mô hình và các ràng buộc thời gian; nếu không có lịch nào, test có bằng chứng vi phạm.

Đối với tác vụ bị timeout, không tự gán là chưa thực hiện khi xây mô hình. Cần đánh dấu unknown và đối soát trạng thái, hoặc đưa nó vào tập khả năng mà checker xem xét theo hợp đồng.

Một nhóm test có latch chỉ tạo một phần lịch cạnh tranh. Chạy thêm lịch/ngẫu nhiên có seed giúp mở rộng bằng chứng, nhưng số lần PASS không phải chứng minh toán học cho mọi lịch và mọi lỗi hạ tầng.

## 16. Kiểm thử WATCH/MULTI/EXEC khác với kiểm thử script

Nếu implementation dùng optimistic locking:

1. Theo dõi key bằng WATCH trên kết nối thuộc request đó.
2. Đọc trạng thái và tính thay đổi.
3. MULTI/queue/EXEC.
4. Khi có conflict, thực hiện lại theo ngân sách và deadline.

Test phải kiểm tra cả conflict được phát hiện, số lần retry có giới hạn và bất biến cuối. Không dùng một connection giữ trạng thái transaction chung cho các thread rồi vô tình tuần tự hóa hoặc trộn transaction làm phép thử sai mục tiêu.

`MULTI` đơn thuần không làm một phép đọc trước đó có điều kiện CAS; cần WATCH hoặc logic khác. Redis transaction cũng không có rollback tổng quát cho lỗi runtime trong một command đã được EXEC. Xem [Redis Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/).

Với Cluster, script/transaction nhiều key phải phù hợp hash slot. Một standalone fixture không phát hiện lỗi CROSSSLOT. Cần test topology thật cho hợp đồng Cluster; xem [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

## 17. Retention và mất lịch sử chống lặp là phần của hợp đồng

Ví dụ Hash trong bài giữ mọi request record và tổng cùng nhau. Điều này làm quan hệ dễ kiểm thử, nhưng lịch sử sẽ tăng theo số request; không dùng một Hash toàn cục tăng vô hạn cho mọi nghiệp vụ.

Trong triển khai thực, phải chọn vòng đời aggregate, phân vùng dữ liệu và chính sách lưu giữ. Những câu hỏi cần có test:

| Sự kiện | Cần xác định |
| --- | --- |
| Bản ghi chống lặp hết hạn | Request cũ có được thực hiện lại không? |
| Key bị eviction | Hệ thống có còn chứng minh đã xử lý request không? |
| Restore từ snapshot cũ | Kết quả hoặc request record nào có thể thiếu? |
| Failover mất ghi gần nhất | Bản retry có thể tạo tác dụng thêm ở đâu? |
| Dọn request record nhưng giữ tổng | Cùng request có thể cộng lại và tổng bị sai không? |
| Dọn toàn aggregate | Nguồn nào quyết định aggregate đó đã kết thúc và không còn replay? |

TTL chống lặp 24 giờ là một **cửa sổ** theo các điều kiện dữ liệu còn tồn tại, không phải lũy đẳng vĩnh viễn. Khi đổi từ “TTL từ lần đầu” sang “gia hạn sau mỗi replay”, thời gian giữ và bộ nhớ cũng đổi; test cần xác nhận chính sách được chọn.

Nếu request có thể được phát lại sau một thời gian dài, cần nguồn/sổ idempotency bền phù hợp với cửa sổ đó hoặc quy tắc từ chối request quá cũ. Tăng TTL rất dài mà không tính dung lượng chỉ chuyển rủi ro sang bộ nhớ.

## 18. Tác dụng ngoài Redis cần kiểm chứng riêng

Một script Redis không thể nguyên tử cùng một email đã gửi, một API thanh toán hoặc transaction JDBC độc lập. Các kịch bản sau phải được thử với cơ chế ứng dụng thực:

```text
ghi idempotency → chết trước tác dụng ngoài
đã tạo tác dụng ngoài → chết trước ghi kết quả
đã ghi kết quả ngoài → mất response
worker cũ tiếp tục sau khi quyền xử lý đã hết hạn
```

Nếu đích hỗ trợ idempotency key, giữ cùng key tới đích và kiểm tra số tác dụng thực ở đích. Nếu dùng database authoritative, có thể cần constraint/outbox/sổ trạng thái cùng transaction. Một mock trả thành công hai lần chưa chứng minh hệ ngoài chỉ có một tác dụng.

Đối với worker Streams, gửi lại message và reclaim có thể làm cùng nghiệp vụ tới consumer khác. ACK sau tác dụng thành công vẫn có cửa sổ crash; cần test rằng event/request ID ổn định qua đường recovery và không tự biến thành nghiệp vụ mới.

## 19. Ma trận kiểm thử và dấu hiệu cần điều tra

| Trường hợp | Bất biến mong đợi |
| --- | --- |
| N request khác nhau, delta hợp lệ | Không mất delta, response phù hợp lịch hợp lệ |
| N bản sao cùng ID/payload | Chỉ một tác dụng, kết quả replay đúng |
| Cùng ID khác payload | Conflict rõ, không áp thêm |
| Cùng payload khác ID | Được xử lý như request mới theo phạm vi |
| Replay sau request khác | Trả kết quả gốc theo hợp đồng, không tăng tổng |
| Delta không hợp lệ hoặc vượt giới hạn | Không ghi tổng/request record mới |
| Trạng thái key sai kiểu | Lỗi dữ liệu rõ, không bị tính thành replay hợp lệ |
| Client timeout sau gửi | Unknown được đối soát, không mặc định áp lại vô điều kiện |
| Hết hạn/mất dedup record | Hành vi khớp cửa sổ chống lặp đã công bố |
| Nhiều JVM/client | Bảo vệ không phụ thuộc một khóa Java cục bộ |

Các dấu hiệu test có thể đang tạo bằng chứng yếu:

- Tất cả request dùng chung một `synchronized` bao ngoài adapter nên không có cơ hội cạnh tranh phía Redis.
- Exception trong task bị nuốt, số request thực sự hoàn tất ít hơn số dự kiến.
- Test chạy sau test trước và tình cờ dùng lại idempotency key.
- Chỉ assert không âm sau khi mã đã clamp số âm về 0, bỏ qua tổng lượng đã chấp nhận.
- Mỗi retry sinh ID mới nên phép thử không còn là duplicate retry.
- Poll chỉ chờ một trạng thái mong muốn xuất hiện rồi bỏ qua tác vụ còn đang chạy có thể sửa nó sau đó.

Giữ seed, payload, lịch điểm chặn và log kết quả khi test lỗi để tái lập được. Có thể lặp nhiều nhóm nhỏ thay vì một nhóm khổng lồ làm cạn thread/kết nối và che lỗi logic bằng lỗi tài nguyên.

## 20. Bài thực hành và câu hỏi tự kiểm tra

Thực hành thêm một bộ sinh request gồm nhiều ID khác nhau, mỗi ID có một delta cố định và vài bản gửi lặp. Mô hình thuần Java tính tổng theo từng ID duy nhất; sau khi mọi tác vụ hoàn tất, so Redis với mô hình và kiểm tra kết quả replay theo từng ID. Giữ seed cố định cho mỗi lần chạy lỗi.

Sau đó bổ sung trường hợp cùng ID khác delta, giới hạn tổng và một fixture lỗi riêng để kiểm tra unknown. Không đặt assertion dựa vào luồng nào phải thắng khi các lời gọi chồng lấn.

Các câu hỏi cần trả lời:

1. Vì sao INCR nguyên tử chưa làm một yêu cầu gửi lại trở thành lũy đẳng?
2. Cổng bắt đầu đồng thời khác một barrier đặt giữa GET và SET như thế nào?
3. Vì sao tổng cuối đúng chưa đủ nếu response cho từng caller sai?
4. Cùng payload nhưng khác request ID có luôn là trùng không?
5. Khi replay một request cũ sau các request mới, ví dụ trả tổng gốc hay tổng hiện tại?
6. TTL của bản ghi chống lặp giới hạn lời hứa lũy đẳng ra sao?
7. `Future.cancel(true)` có chứng minh lệnh Redis chưa được thực hiện không?
8. Một script giữ tổng và request record trong Redis có làm email/API ngoài Redis đúng một lần không?

Một bộ test đồng thời tốt kiểm tra cả bất biến dữ liệu, kết quả cho caller và cách giữ định danh qua retry. Khi các tình huống unknown, xung đột payload và mất lịch sử chống lặp cũng được mô tả, “an toàn đồng thời” và “lũy đẳng” mới trở thành những hợp đồng có thể đánh giá thay vì các nhãn gắn cho một lệnh Redis.