# Điều phối thread bằng barrier hoặc latch thay vì sleep

Một integration test gọi hai request đồng thời vào API đặt hàng đôi khi chạy xanh 300 lần nhưng thất bại ở lần thứ 301. Để “ổn định”, người viết thêm `Thread.sleep(200)` rồi tăng thành 1 giây, 5 giây, nhưng kết quả vẫn phụ thuộc tốc độ CPU, connection pool, database lock, thread scheduling và tải của CI. Nguyên nhân sâu hơn là test **không thật sự điều khiển hoặc quan sát thời điểm các thread đi tới ranh giới quan trọng**.

**Điều phối thread bằng barrier hoặc latch thay vì sleep** nghĩa là thiết kế điểm đồng bộ có mục tiêu rõ ràng: cho hai workers sẵn sàng, bắt đầu cùng tín hiệu, dừng tại một mốc nghiệp vụ, giải phóng khi điều kiện đã đạt, sau đó kiểm trạng thái đã commit. `CountDownLatch`, `CyclicBarrier`, `Phaser` và các cơ chế như `Future`/`CompletableFuture` giúp tăng tính lặp lại của thí nghiệm; chúng **không tự tạo ra tính nguyên tử**, không thay thế lock/transaction ở production và không bảo đảm hai CPU instructions thực thi cùng một nanosecond.

Bài thuộc chương **Đồng thời và tài nguyên** của học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Phạm vi học phần là kiểm thử tích hợp tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài với JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để có bộ test ổn định trong CI. Các ví dụ dùng Java, JUnit 5, Spring Boot/Spring JDBC, PostgreSQL và đôi khi Kafka/HTTP, tập trung vào **hợp đồng có thể kiểm chứng** thay vì đoán lịch chạy thread.

**Sau bài học, người học có thể:**

- Giải thích vì sao `sleep`, `yield` hoặc đợi một khoảng thời gian cố định không phải điều kiện đồng bộ.
- Chọn `CountDownLatch`, `CyclicBarrier`, `Phaser`, `Semaphore` hay bounded polling đúng theo tình huống.
- Tạo start gate, ready signal, reached-checkpoint gate và completion signal có timeout.
- Viết test hai requests đồng thời, phân biệt “cùng xuất phát gần nhau” và “đã đi tới cùng điểm kiểm soát”.
- Tái tạo read–modify–write race với test-only hook trước database update; kiểm unique constraint, optimistic locking và atomic SQL.
- Tránh false positive khi test chỉ nhìn intermediate state trước khi background worker/transaction kết thúc.
- Thu thập exceptions từ worker threads, dừng threads khi test thất bại và không để thread leak làm nhiễu CI.
- Điều phối integration tests với Spring transaction proxy, database connections, real PostgreSQL Testcontainers và API/messaging side effects.
- Xác định ranh giới mà barrier trong một JVM **không** thể thay thế cơ chế điều phối phân tán.

## 1. Vì sao một test concurrency lại khó lặp lại?

Giả sử kho hàng chỉ còn một sản phẩm, hai requests cùng đặt mua:

```text
Stock(item=SKU-1) = 1

Request A: check stock > 0 -> reserve
Request B: check stock > 0 -> reserve

Expected invariant:
  Không bao giờ có hai reservation thành công cho stock=1.
```

Một implementation có thể đọc `stock=1` ở hai transactions, sau đó cả hai ghi nhận đơn hàng trước khi cập nhật stock. Nếu các requests vô tình chạy tuần tự, bug không xuất hiện; test vẫn pass nhưng không chứng minh critical race đã bị thử.

### 1.1. Scheduler và CI ảnh hưởng đến interleaving

- JVM/JIT và OS có thể sắp xếp threads khác nhau giữa các lần chạy.
- CI workers tranh CPU với build, database container và network.
- Connection pool có thể cho thread A chờ trước khi vào service; B đi trước.
- PostgreSQL lock acquisition, isolation level, statement plan và I/O ảnh hưởng order.
- Spring transaction boundaries có thể bắt đầu ở service proxy, không cùng thời điểm test gọi method.
- Kafka listeners, HTTP client callbacks và scheduled workers tạo thêm queues/executors.
- Retry logic có thể làm request tạm thất bại rồi chạy lại, che interleaving ban đầu.

Một test muốn phát hiện lỗi đồng thời phải **tạo hoặc xác nhận được một lịch chạy đối kháng**, chứ không chỉ tạo hai `Future` rồi tin rằng “chúng chắc chắn chạy cùng lúc”.

### 1.2. Ba câu hỏi tách biệt

| Câu hỏi | Điều có thể kiểm | Không được suy ra |
|---|---|---|
| Hai threads đã được submit chưa? | Executor nhận hai tasks | Tasks đã thực sự bắt đầu |
| Hai threads đã sẵn sàng rồi được release chung chưa? | Ready + start latches | Cả hai đã đọc cùng DB version |
| Hai threads đã tới đúng điểm sau read, trước write chưa? | Barrier/test hook tại điểm đó | Commit sẽ diễn ra theo order cụ thể |
| Cả hai operations đã kết thúc chưa? | Future results/completion latch | Business state chắc chắn hợp lệ |
| Database invariant sau commit đúng chưa? | Query qua connection/transaction độc lập | Không có transient side effects sai |
| Side effect ngoài DB chỉ xảy ra một lần chưa? | Downstream ledger/stub/inbox | Mọi production provider đều exactly-once |

**Điều phối** giúp tạo cửa sổ lỗi. **Assertion** mới xác minh invariant. Hai nhiệm vụ phải được viết thành những bước riêng.

## 2. Tại sao `Thread.sleep` không phải đồng bộ?

Ví dụ dễ gặp:

```java
Future<?> first = pool.submit(() -> service.reserve("SKU-1"));
Thread.sleep(100);
Future<?> second = pool.submit(() -> service.reserve("SKU-1"));

Thread.sleep(1000);
assertThat(repository.currentStock("SKU-1")).isZero();
```

Đoạn này có nhiều vấn đề:

1. Sau 100 ms, request A có thể chưa bắt đầu do scheduler/connection pool.
2. A có thể đã commit hoàn toàn trước khi B được submit.
3. Sau 1.000 ms, B có thể vẫn đang chờ lock/retry; query chỉ nhìn trạng thái tạm.
4. Nếu `Future` lỗi ở worker, test không gọi `get()` nên exception có thể không làm test fail.
5. Khi CI chậm, tăng sleep khiến suite mất thời gian nhưng không làm lập luận logic tốt hơn.
6. Nếu A/B làm side effect async, cả hai `Future` hoàn thành cũng chưa chắc consumer đã xử lý.
7. Một test pass vì chưa chạm race path là **false positive**.

`Thread.sleep` yêu cầu current thread ngừng chạy ít nhất khoảng thời gian nào đó, nhưng không đồng bộ theo business event, không báo một thread khác đã tới một dòng code và không bảo đảm trạng thái hệ thống. `Thread.yield()` cũng chỉ là scheduler hint, không phải primitive kiểm thử deterministic.

### 2.1. Khi nào sleep vẫn có thể hợp lý?

Sleep **có thể** được dùng để cố ý mô phỏng một operation chậm trong code test stub, kiểm timeout threshold hoặc khi demo latency; nhưng không dùng nó như tín hiệu readiness/completion. Với delay/time-based logic, ưu tiên fake/adjustable `Clock`, scheduler ảo hoặc controllable stub và bounded assertions khi phù hợp.

## 3. Khung tư duy: ready, start, checkpoint, release, done

Một kịch bản concurrency đáng tin thường có các tín hiệu:

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant A as Worker A
    participant B as Worker B
    T->>A: Submit task A
    T->>B: Submit task B
    A-->>T: Ready A
    B-->>T: Ready B
    Note over T: Both ready; không còn đoán theo sleep
    T->>A: Release start gate
    T->>B: Release start gate
    A-->>T: Reached controlled checkpoint
    B-->>T: Reached controlled checkpoint
    Note over T: Assertion tại mốc nếu đúng semantics
    T->>A: Release checkpoint gate
    T->>B: Release checkpoint gate
    A-->>T: Future completed / error
    B-->>T: Future completed / error
    T->>T: Assert committed invariant
```

- **Ready**: các workers đã vào task, chuẩn bị chờ.
- **Start**: test chủ động phát tín hiệu đồng loạt.
- **Reached checkpoint**: production flow đã đến vị trí kiểm soát, ví dụ sau `SELECT` nhưng trước `UPDATE`.
- **Release**: cho phép tiếp tục từ điểm đó khi assertion/interleaving đã được thiết lập.
- **Done**: tất cả workers kết thúc hoặc được hủy/timeout.

Không nhất thiết mọi scenario cần năm tín hiệu. Một bài kiểm atomic SQL stock decrement chỉ cần ready/start/futures và invariant cuối; một bài kiểm lost update cần **điểm sau đọc trước ghi** thật sự. Thêm quá nhiều hooks có thể vô tình biến concurrency thành một hệ thống đồng bộ khác production.

## 4. `CountDownLatch`: tín hiệu một lần, một chiều

`CountDownLatch` được tạo với một count không âm. Mỗi `countDown()` giảm count (không xuống âm); `await()` block đến khi count bằng 0, thread bị interrupt hoặc thời gian chờ hết. Khi về 0, latch **không reset**.

```java
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

Callable<Void> worker = () -> {
    ready.countDown();

    boolean released = start.await(
        5, TimeUnit.SECONDS
    );

    if (!released) {
        throw new IllegalStateException(
            "Start gate timed out"
        );
    }

    performBusinessOperation();
    return null;
};
```

`Callable<Void>` cho phép `await` ném `InterruptedException` ra caller/harness, nơi test phải xử lý interruption và cleanup; snippet chỉ minh họa semantics. Trong Java, `await(timeout,unit)` trả boolean: `false` là timeout, không nên bỏ qua rồi làm tiếp như thể gate đã mở.

### 4.1. Một signal không mang payload

Latch chỉ báo count đã đạt zero, không lưu kết quả return của operation. Muốn thu giá trị/exceptions, dùng `Future<T>`, `CompletableFuture<T>`, queue hoặc `AtomicReference` theo nhu cầu; không tự suy “ready count zero” nghĩa là business call thành công.

### 4.2. Mối quan hệ happens-before

`CountDownLatch` có memory consistency guarantee: các hành động trong thread **trước `countDown()`** xảy ra trước các hành động **sau khi một thread khác trở lại thành công từ `await()`** tương ứng. Điều này hỗ trợ visibility đối với bộ nhớ JVM, nhưng **không** commit database transaction, flush Kafka producer hay hoàn thành HTTP request nằm sau `countDown()`.

Nếu muốn chứng minh state đã commit, đặt signal **sau transaction commit** hoặc kiểm DB bằng transaction độc lập. Đặt latch trước return của một `@Transactional` method có thể báo khi DB transaction còn chưa commit, vì proxy commit sau khi method body kết thúc.

## 5. Start gate: hai workers cùng chờ một tín hiệu

Đây là mẫu cơ bản cho hai concurrent operations trong JUnit:

```java
@Test
void bothWorkersStartAfterOneRelease()
        throws Exception {

    ExecutorService pool = Executors.newFixedThreadPool(2);
    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);

    Callable<String> operation = () -> {
        ready.countDown();

        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "Start gate was not released"
            );
        }

        return Thread.currentThread().getName();
    };

    Future<String> a = null;
    Future<String> b = null;

    try {
        a = pool.submit(operation);
        b = pool.submit(operation);

        assertThat(ready.await(5, TimeUnit.SECONDS))
            .as("Both workers must be ready")
            .isTrue();

        start.countDown();

        String resultA = a.get(5, TimeUnit.SECONDS);
        String resultB = b.get(5, TimeUnit.SECONDS);

        assertThat(resultA).isNotBlank();
        assertThat(resultB).isNotBlank();
    } finally {
        start.countDown(); // Unblock waiters on assertion failure.
        if (a != null) a.cancel(true);
        if (b != null) b.cancel(true);

        pool.shutdownNow();
        assertThat(pool.awaitTermination(
            5, TimeUnit.SECONDS
        )).isTrue();
    }
}
```

Mẫu này có ba ưu điểm: không đoán bằng sleep, failure trong worker được chuyển ra test qua `Future.get()`, và `finally` giải phóng waiters khi assertion lỗi. Nó **không bảo đảm hai operations chạy song song trong phần business code**, vì chúng chỉ được release đồng thời gần nhau; OS vẫn có thể cho A chạy xong trước B.

### 5.1. Pool phải có đủ workers để tới gate

Nếu dùng `Executors.newSingleThreadExecutor()` với hai tasks và task đầu chờ `ready.getCount()==0` của cả hai, task thứ hai còn nằm trong queue, không bao giờ chạy. Test sẽ deadlock cho tới khi timeout. Quy tắc: số active threads có thể đạt điểm đồng bộ phải đủ cho số participants; với `CyclicBarrier(3)`, đừng cấp pool chỉ hai threads rồi cho cả ba cùng `await`.

### 5.2. `ready` khác `start`

`ready.countDown()` trước khi `start.await()` chứng minh worker đã tới vị trí chờ. Nhưng nếu worker cần connection trong `performBusinessOperation` sau start, nó chưa có connection khi đếm ready. Nếu mục tiêu là “hai DB sessions đã bắt đầu transaction”, phải đặt checkpoint **sau khi thực sự acquire connection/bắt đầu transaction**, với kiến trúc không giữ lock làm kẹt participant còn lại.

## 6. Completion: không dùng sleep để đợi kết quả

Bài test này thiếu điều kiện hoàn tất:

```java
pool.submit(() -> repository.save(record));
Thread.sleep(500);
assertThat(repository.exists(record.id())).isTrue();
```

Thay bằng `Future` trả kết quả:

```java
Future<Long> written = pool.submit(() -> {
    return service.saveAndReturnId(record);
});

Long id = written.get(5, TimeUnit.SECONDS);
assertThat(repository.findById(id)).isPresent();
```

`Future.get(timeout)` block tới khi task hoàn tất, ném `ExecutionException` nếu task lỗi, `TimeoutException` khi quá hạn, và `InterruptedException` nếu test thread bị interrupt. Không được chỉ chờ latch `done` rồi bỏ qua exception ở worker.

### 6.1. Completion của một Future có ý nghĩa theo ranh giới

Nếu task gọi `service.save(...)` trên Spring proxy đồng bộ, Future thường chỉ complete sau khi service method/transaction return. Nếu task chỉ enqueue message hoặc gọi `@Async` method trả `void`, Future bên ngoài có thể complete **trước** downstream operation. Khi đó cần chờ **bằng chứng ở đúng tầng**: committed DB row, listener outcome ledger, outbox delivery, hoặc một `CompletableFuture` đại diện terminal operation.

## 7. `CyclicBarrier`: gặp nhau tại một điểm và cùng đi tiếp

`CyclicBarrier` có một số participants cố định. Mỗi thread gọi `await()`; khi đủ participants, barrier mở, cho tất cả đi tiếp. Sau khi một generation kết thúc, barrier có thể tái sử dụng cho generation tiếp theo.

```java
CyclicBarrier afterRead = new CyclicBarrier(2);

Callable<Void> worker = () -> {
    CurrentBalance snapshot = repository.readBalance();
    afterRead.await(5, TimeUnit.SECONDS);

    // Both participants have completed the read before either
    // proceeds past this point, assuming both reached it.
    repository.updateBalance(snapshot);
    return null;
};
```

Điều trên chỉ đúng nếu **cả hai calls tới barrier đều nằm sau read** và không có đường khác bypass barrier. Barrier nên được cài trong test-only hook ở chính service path nếu cần tái tạo read–modify–write, thay vì đặt ở method gọi bên ngoài rồi giả định JDBC đã đọc.

### 7.1. `CyclicBarrier` không phải một database lock

Barrier tạo quan hệ thứ tự giữa threads trong JVM; nó không khóa rows, không làm SQL operations atomic, không giữ isolation level và không tự ngăn lost update. Nó cho phép test **tạo ra điều kiện** mà bug có thể xảy ra.

### 7.2. Barrier bị hỏng và timeout

Một thread timeout, interrupt hoặc gặp `BrokenBarrierException` có thể làm generation hiện tại bị **broken**, các participants khác cũng lỗi thay vì chờ vô hạn. Test phải coi đó là **failure của điều phối**, phân biệt với business failure, rồi cleanup. Không nuốt exception và chạy tiếp, cũng không reset barrier đang có workers blocked nếu chưa hiểu effects.

### 7.3. Có barrier action

`new CyclicBarrier(parties, Runnable barrierAction)` chạy action tại thời điểm generation tripped trước khi release participants; hữu ích để ghi diagnostic/test marker. Không thực hiện I/O chậm hoặc gọi operations cần lock do workers đang giữ bên trong barrier action, vì có thể làm cả generation bị kẹt.

## 8. `CountDownLatch` và `CyclicBarrier` khác nhau thế nào?

| Thuộc tính | `CountDownLatch` | `CyclicBarrier` |
|---|---|---|
| Mục tiêu | Chờ N tín hiệu một chiều | N participants rendezvous |
| Ai release? | Thread gọi `countDown`, có thể ngoài workers | Participant thứ N tới barrier |
| Có tái sử dụng? | Không reset | Có generation mới khi barrier tripped |
| Số người chờ | Bất kỳ số waiters | Mỗi generation cần đủ parties |
| Dùng làm start gate | Rất phù hợp, count=1 | Có thể, nhưng cần test participant |
| Chờ hai workers ready | `CountDownLatch(2)` rất phù hợp | Có thể, nhưng điều phối khó hơn |
| Gặp nhau sau read trước write | Hai latches hoặc `CyclicBarrier(2)` | Rất phù hợp |
| Fail khi một participant không tới | Await timeout trả false/throws | Timeout/broken barrier |
| Memory visibility | Happens-before theo latch | Barrier synchronization semantics |
| Nguy cơ chính | Quên countDown/release | Party mismatch, broken generation |
| Có callback/payload? | Không | Barrier action, không trả business payload |

**Quy tắc chọn nhanh:** dùng latch để “test chờ một tín hiệu” hoặc “test mở cổng”; dùng barrier để “N workers phải đến cùng một điểm trước khi ai được đi tiếp”. Đừng chuyển hết sang barrier chỉ vì tên nghe có vẻ phù hợp với concurrency.

## 9. `Phaser`: nhiều giai đoạn hoặc participants thay đổi

Khi có nhiều waves hoặc số threads đăng ký động, `Phaser` có thể phù hợp hơn `CyclicBarrier`. Ví dụ test muốn ba workers chạm hai checkpoints liên tiếp:

```java
Phaser phaser = new Phaser(3);

Callable<Void> task = () -> {
    // Phase 0: all workers are ready.
    phaser.arriveAndAwaitAdvance();

    performStageOne();

    // Phase 1: all stage-one operations finished.
    phaser.arriveAndAwaitAdvance();

    performStageTwo();
    return null;
};
```

Đây chỉ là ví dụ ngắn; `arriveAndAwaitAdvance()` không có timeout trực tiếp. Trong tests có failure injection, nên cân nhắc `arrive()` + `awaitAdvanceInterruptibly(phase, timeout, unit)` và `forceTermination()` khi cleanup, hoặc dùng các latches nếu đơn giản hơn. Phải deregister parties đúng cách (`arriveAndDeregister`) khi participants rời, nếu không các phases sau có thể chờ mãi.

Phaser hữu ích với pipeline nhiều stages; **đừng dùng nó cho bài chỉ cần release hai tasks cùng lúc**, vì logic đăng ký/deregistration tạo thêm rủi ro và khó đọc.

## 10. `Semaphore`, `Condition` và bounded polling: chọn đúng cơ chế

Không phải mọi vấn đề đồng thời đều cần barrier:

- `Semaphore` giới hạn **bao nhiêu workers được vào một tài nguyên cùng lúc**; ví dụ chỉ cho tối đa ba HTTP operations đang chạy, không tự bảo đảm N participants gặp nhau cùng điểm.
- `ReentrantLock`/`Condition` hỗ trợ shared-state predicate có lock và signal; phù hợp khi cần condition phức tạp nhưng dễ sai nếu không dùng `while` kiểm lại predicate và đặt `await` đúng vùng locked.
- `BlockingQueue` cho phép chuyển message giữa producer/consumer và chờ data sẵn sàng.
- `Future`/`CompletableFuture` chờ kết quả của asynchronous work, đưa errors về thread gọi.
- `Awaitility` bounded polling dùng cho **trạng thái được quan sát từ bên ngoài** (DB, Kafka consumer progress), đặc biệt khi không thể đặt latch vào code production.

### 10.1. Semaphore dùng để kiểm giới hạn tài nguyên

Ví dụ service chỉ được xử lý ba yêu cầu đồng thời:

```java
Semaphore permits = new Semaphore(3);

void fetchWithLimit() throws InterruptedException {
    if (!permits.tryAcquire(2, TimeUnit.SECONDS)) {
        throw new IllegalStateException("No capacity");
    }

    try {
        fetchRemoteResource();
    } finally {
        permits.release();
    }
}
```

Test nên đo peak concurrent operations bằng `AtomicInteger`/test stub bên dưới `fetchRemoteResource` và assert peak không vượt ba, **không** dùng sleep để suy có ba active calls. Semaphore có thể được cấu hình fair/unfair và chưa bảo đảm FIFO ở mọi usage. Nếu có exception trước khi acquire, không release một permit không sở hữu.

### 10.2. Polling trạng thái khác điều phối worker

Ví dụ một Kafka consumer tự commit database row khi nhận event, test **không thể** bắt listener đứng ở một barrier tùy ý mà vẫn giữ đường production nguyên vẹn. Dùng Awaitility:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        assertThat(repository.findByEventId(eventId))
            .isPresent();
    });
```

Đây là chờ **eventual outcome**. Nó không chứng minh listener đã xử lý một duplicate mới đến sau khi row đầu tiên xuất hiện; khi cần kiểm một lần delivery cụ thể, dùng event-processing ledger, probe hoặc completion signal tương ứng với **chính event/delivery đó**.

## 11. Một helper JUnit điều phối nhiều tasks an toàn

Để tránh lặp code tạo threads và quên cleanup, đóng gói start gate trong test helper. Ví dụ dùng `Callable<T>` và hai futures:

```java
static <T> List<T> runTogether(
        Callable<T> left,
        Callable<T> right,
        Duration timeout) throws Exception {

    ExecutorService pool = Executors.newFixedThreadPool(2);
    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);

    Callable<T> wrapLeft = () -> {
        ready.countDown();

        if (!start.await(timeout.toMillis(), TimeUnit.MILLISECONDS)) {
            throw new TimeoutException("Start gate timeout");
        }

        return left.call();
    };

    Callable<T> wrapRight = () -> {
        ready.countDown();

        if (!start.await(timeout.toMillis(), TimeUnit.MILLISECONDS)) {
            throw new TimeoutException("Start gate timeout");
        }

        return right.call();
    };

    Future<T> a = null;
    Future<T> b = null;

    try {
        a = pool.submit(wrapLeft);
        b = pool.submit(wrapRight);

        if (!ready.await(
                timeout.toMillis(), TimeUnit.MILLISECONDS)) {
            throw new AssertionError("Workers not ready");
        }

        start.countDown();

        T resultA = a.get(
            timeout.toMillis(), TimeUnit.MILLISECONDS
        );

        T resultB = b.get(
            timeout.toMillis(), TimeUnit.MILLISECONDS
        );

        return List.of(resultA, resultB);
    } finally {
        start.countDown();

        if (a != null) a.cancel(true);
        if (b != null) b.cancel(true);

        pool.shutdownNow();

        if (!pool.awaitTermination(
                timeout.toMillis(), TimeUnit.MILLISECONDS)) {
            throw new AssertionError(
                "Test worker threads did not terminate"
            );
        }
    }
}
```

Đoạn này yêu cầu Java 9+ cho `List.of` và Java 8+ cho `Duration`; phải import JUC types và assertion helper. `List.of` không nhận null elements, nên nếu business calls có thể trả null cần dùng list phù hợp hoặc outcome wrapper.

### 11.1. Một helper cũng có giới hạn

- `Future.get` timeout của từng task được tính **sau** task trước, nên tổng thời gian có thể lớn hơn một timeout duy nhất; muốn deadline tổng, dùng `System.nanoTime`/deadline helper.
- `Future.cancel(true)` chỉ gửi interrupt nếu có thể; blocked native I/O/driver operations có thể không dừng ngay.
- `shutdownNow` không đảm bảo termination; test phải báo failure và cô lập resource.
- Nếu một task lỗi, `get` ném `ExecutionException`; không chỉ log rồi tiếp tục assert như success.
- `runTogether` bảo đảm hai tasks đã vào start gate, **không** bảo đảm các operations bên trong chồng lấn tại DB read.
- Dùng deadline đủ cho CI nhưng có giới hạn; không thay bằng `get()` vô hạn.

### 11.2. Khi kỳ vọng một request thất bại theo nghiệp vụ

Nếu test cố ý kích hoạt optimistic conflict, task failure có thể là **expected**; hãy trả về `Outcome` thay vì để `Future.get` ném business exception rồi helper coi đó là test failure:

```java
record Outcome(boolean success, String category) {}

Outcome reserveSafely(UUID sku) {
    try {
        service.reserve(sku);
        return new Outcome(true, "OK");
    } catch (OptimisticLockingFailureException e) {
        return new Outcome(false, "CONFLICT");
    }
}
```

Chỉ catch **đúng exception domain expected**, không `catch (Exception e) { return CONFLICT; }` vì điều đó biến `NullPointerException`, connection refused hoặc mapping bug thành kết quả hợp lệ.

## 12. Tạo race window đúng chỗ bằng test-only hook

Một start gate ngoài service chỉ đồng thời **gọi** business method; để tái tạo lost update, cần chứng minh cả hai transactions đọc dữ liệu cũ trước khi một trong hai update. Có thể đưa test-only hook **sau SELECT, trước UPDATE**:

```java
public interface ConcurrencyProbe {
    void afterRead(UUID scenarioId, long observedVersion);
}

@Component
final class NoOpConcurrencyProbe implements ConcurrencyProbe {
    @Override
    public void afterRead(
            UUID scenarioId, long observedVersion) {
        // No synchronization in normal production flow.
    }
}
```

Trong Spring integration test, có thể thay bean bằng `@TestConfiguration`/`@Primary` (nếu production no-op bean vẫn tồn tại), dùng map `scenarioId → CyclicBarrier`. Một cách khác là constructor-inject interface và dùng test bean override theo phiên bản Spring Boot.

**Quy tắc:** probe phải là no-op ngoài test, không chứa latch global có thể block production request, và trong test phải lọc theo scenario ID để không vô tình chặn message/HTTP request khác.

### 12.1. Probe implementation có timeout và interrupt

```java
final class BarrierProbe implements ConcurrencyProbe {

    private final ConcurrentMap<UUID, CyclicBarrier> gates =
        new ConcurrentHashMap<>();

    void register(UUID id, int participants) {
        CyclicBarrier previous = gates.putIfAbsent(
            id, new CyclicBarrier(participants)
        );

        if (previous != null) {
            throw new IllegalStateException(
                "Probe already registered"
            );
        }
    }

    @Override
    public void afterRead(
            UUID id, long observedVersion) {

        CyclicBarrier barrier = gates.get(id);
        if (barrier == null) {
            return;
        }

        try {
            barrier.await(10, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "Concurrency test interrupted", e
            );
        } catch (TimeoutException | BrokenBarrierException e) {
            throw new IllegalStateException(
                "Participants did not meet after read", e
            );
        }
    }

    void clear(UUID id) {
        CyclicBarrier removed = gates.remove(id);
        if (removed != null) {
            removed.reset();
        }
    }
}
```

`observedVersion` được truyền để ghi nhận bằng chứng hai threads đã đọc cùng version. `reset()` chỉ nên chạy **sau khi tất cả tasks đã kết thúc hoặc được hủy an toàn**; reset khi tasks còn đang chờ có thể tạo `BrokenBarrierException` và làm test mất ý nghĩa.

### 12.2. Chèn hook ở nơi không tạo deadlock giả

Đặt barrier **sau một SELECT không khóa**, trước optimistic/CAS update, thường đủ để ép hai reads cùng version. **Không** đặt `CyclicBarrier(2)` trong method đang giữ `SELECT ... FOR UPDATE` trên cùng row: thread A giữ lock rồi chờ B tại barrier, B không lấy được lock để tới barrier → test deadlock giả do chính instrumentation.

Nếu cần kiểm pessimistic locking, dùng một **thread điều phối bên ngoài** và các tín hiệu trước/sau lock acquisition, không yêu cầu hai transactions cùng giữ một exclusive lock.

## 13. Ví dụ nghiệp vụ: lost update với read–modify–write

Một implementation sai:

```java
@Transactional
void addPoints(UUID accountId, long delta) {
    long current = jdbc.queryForObject(
        "SELECT points FROM loyalty_accounts WHERE id=?",
        Long.class,
        accountId
    );

    long next = current + delta;

    jdbc.update(
        "UPDATE loyalty_accounts SET points=? WHERE id=?",
        next, accountId
    );
}
```

Nếu hai transactions đều đọc `points=10` rồi mỗi bên cộng 5:

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as PostgreSQL
    participant B as Transaction B
    A->>DB: SELECT points => 10
    B->>DB: SELECT points => 10
    Note over A,B: Both pass after-read barrier
    A->>DB: UPDATE points=15
    B->>DB: UPDATE points=15
    Note over DB: Final 15, expected 20
```

Ở isolation level/engine cụ thể, một transaction có thể bị serialization failure hoặc chờ lock; không phải mọi engine/isolation đều thực hiện silent lost update. **Test phải chạy trên DB thật với isolation đã cấu hình**, không suy behavior chỉ từ sơ đồ. PostgreSQL `READ COMMITTED` với kiểu read–modify–write ở trên có thể mất một increment vì update thứ hai ghi lại giá trị cũ đã tính.

### 13.1. Cách sửa bằng atomic SQL

```sql
UPDATE loyalty_accounts
SET points = points + :delta
WHERE id = :account_id;
```

Hai increments được thực hiện atomically trên row theo PostgreSQL update locking, giúp final points = 20 khi cả hai transactions commit và không có business constraints khác. Đây là cách đơn giản nếu operation cho phép cộng dồn.

### 13.2. Khi cần validate business rule

Với stock chỉ còn một, dùng conditional update:

```sql
UPDATE stock_items
SET available = available - 1
WHERE sku_id = :sku
  AND available > 0;
```

Affected rows = 1 nghĩa là reservation có thể tiếp tục **trong cùng transaction** để tạo order/reservation record; 0 nghĩa là hết hàng hoặc item không tồn tại (cần phân biệt theo contract). Không làm `SELECT stock > 0` rồi `UPDATE stock=stock-1` riêng mà không có lock/precondition.

## 14. Optimistic locking: dùng barrier ép cùng đọc version

Schema:

```sql
CREATE TABLE loyalty_accounts (
    id UUID PRIMARY KEY,
    points BIGINT NOT NULL DEFAULT 0,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT ck_loyalty_points_nonnegative
        CHECK (points >= 0)
);
```

Service kiểm version:

```java
@Service
final class LoyaltyService {

    private final JdbcTemplate jdbc;
    private final ConcurrencyProbe probe;

    LoyaltyService(
            JdbcTemplate jdbc,
            ConcurrencyProbe probe) {
        this.jdbc = jdbc;
        this.probe = probe;
    }

    @Transactional
    public void addPoints(
            UUID scenarioId, UUID accountId, long delta) {

        AccountSnapshot old = jdbc.queryForObject(
            """
            SELECT points, version
            FROM loyalty_accounts
            WHERE id = ?
            """,
            (rs, row) -> new AccountSnapshot(
                rs.getLong("points"),
                rs.getLong("version")
            ),
            accountId
        );

        probe.afterRead(
            scenarioId, old.version()
        );

        int updated = jdbc.update(
            """
            UPDATE loyalty_accounts
               SET points = ?, version = version + 1
             WHERE id = ? AND version = ?
            """,
            old.points() + delta,
            accountId,
            old.version()
        );

        if (updated != 1) {
            throw new OptimisticLockingFailureException(
                "Account version changed"
            );
        }
    }
}
```

`AccountSnapshot` là domain record (`record AccountSnapshot(long points,long version) {}`) do app/test cung cấp. `OptimisticLockingFailureException` thuộc Spring DAO API. `@Transactional` chỉ hoạt động khi gọi Spring-managed service qua proxy; test phải inject bean chứ không khởi tạo `new LoyaltyService` rồi tin transaction vẫn có hiệu lực.

### 14.1. Tại sao barrier đặt sau SELECT có ý nghĩa?

Với một account/version 0:

1. A bắt đầu transaction, SELECT version 0.
2. A gọi `probe.afterRead` và chờ barrier.
3. B bắt đầu transaction khác, SELECT version 0.
4. B gọi `probe.afterRead`; barrier đủ hai participants.
5. A và B đều thử `UPDATE ... WHERE version=0`.
6. PostgreSQL chỉ cho **một UPDATE commit** với version 0; worker còn lại affected rows 0 sau khi row version đã tăng, hoặc gặp failure theo isolation/deadlock/timeout cụ thể.
7. Business logic xử lý optimistic conflict/retry theo policy.

Nếu muốn test “một success, một explicit conflict” ổn định, dùng PostgreSQL READ COMMITTED và không bật transparent retry ở service; nếu service tự retry, outcome có thể là **hai success và points = 20**, vẫn hợp lệ theo contract nếu retry được thiết kế đúng. Assertion phải dựa vào **policy** chứ không ép một kết quả ngoài phạm vi.

### 14.2. Đừng dùng barrier khi đã nắm row lock

Nếu đổi SELECT thành `SELECT ... FOR UPDATE`, B không thể đọc row cho tới khi A commit. A chờ B ở after-read barrier → deadlock do test. Khi kiểm pessimistic locking, hãy gate tại điểm trước lock acquisition và quan sát B blocked/timeout qua bounded signals, không chờ cả hai vượt một exclusive lock.

## 15. JUnit integration test: hai threads, một account, cùng version

Sau khi có `BarrierProbe` được inject làm bean trong test context, test có thể:

```java
@Test
void optimisticCasRejectsOneStaleWriter()
        throws Exception {

    UUID accountId = UUID.randomUUID();
    UUID scenarioId = UUID.randomUUID();

    jdbc.update(
        """
        INSERT INTO loyalty_accounts (id,points,version)
        VALUES (?,10,0)
        """,
        accountId
    );

    probe.register(scenarioId, 2);

    try {
        List<Outcome> results = runTogether(
            () -> invokeAddPoints(scenarioId, accountId, 5),
            () -> invokeAddPoints(scenarioId, accountId, 5),
            Duration.ofSeconds(15)
        );

        assertThat(results.stream()
            .filter(Outcome::success).count())
            .isEqualTo(1L);

        assertThat(results.stream()
            .filter(x -> "CONFLICT".equals(x.category())).count())
            .isEqualTo(1L);

        AccountSnapshot committed = readAccount(accountId);
        assertThat(committed.points()).isEqualTo(15L);
        assertThat(committed.version()).isEqualTo(1L);

    } finally {
        probe.clear(scenarioId);
    }
}

private Outcome invokeAddPoints(
        UUID scenarioId, UUID accountId, long delta) {
    try {
        loyaltyService.addPoints(scenarioId, accountId, delta);
        return new Outcome(true, "OK");
    } catch (OptimisticLockingFailureException expected) {
        return new Outcome(false, "CONFLICT");
    }
}
```

`runTogether`, `readAccount`, `BarrierProbe` và `Outcome` là helpers/types từ các mục trước; SQL migrations cần có. `probe.clear` phải xảy ra sau khi tasks đã kết thúc; helper `runTogether` phải hủy, đóng executor và kiểm termination khi lỗi.

**Điều test này chứng minh:** hai independent Spring transactions cùng đọc version 0 và PostgreSQL CAS cho đúng một update với version đó, từ đó không mất/nhân đôi effect trái chính sách. **Không chứng minh:** concurrent HTTP authentication/routing (nếu gọi service trực tiếp), process replicas ngoài JVM, hoặc đúng recovery behavior khi một transaction bị retry tự động.

## 16. Pessimistic locking: cần điều phối khác optimistic CAS

Với `SELECT ... FOR UPDATE`, điều muốn chứng minh là B **không thể đi qua lock acquisition** khi A giữ exclusive row lock. Một scenario hợp lệ:

```text
A starts transaction.
A locks row SKU-1 using SELECT ... FOR UPDATE.
A signals lockAcquired (CountDownLatch).
A waits at releaseLock latch, inside transaction.

Test receives lockAcquired.
Test starts B attempting SELECT ... FOR UPDATE same row.
Test confirms B entered before-lock call path.
Test releases A.
A commits.
B acquires lock, sees latest row and applies business rule.
Test waits both futures, checks committed invariant.
```

### 16.1. Đừng assert “B chưa hoàn tất sau 200 ms” như bằng chứng duy nhất

Một negative assertion dựa trên `sleep` có thể pass chỉ vì B chưa được scheduled. Có thể tạo test hook **ngay trước B's lock attempt** và một signal rằng B đã tới call site; sau đó A release, kiểm **B chỉ nhận lock sau A commit** bằng post-lock probe/audit sequence. Nếu cần chứng minh B thực sự bị block trong thời gian A hold lock, dùng database lock inspection hoặc `lock_timeout`/`statement_timeout` phù hợp với test-only session và assertions có deadline. Không tự biến test thành deadlock bằng barrier hai parties sau exclusive lock.

### 16.2. `lock_timeout`, `statement_timeout` và timeout của Future khác nhau

- PostgreSQL `lock_timeout`: giới hạn thời gian chờ **lock** của một statement.
- `statement_timeout`: giới hạn thời gian thực thi statement tổng quát.
- JDBC query timeout: driver/framework có thể hủy query ở mức client.
- `Future.get(timeout)`: giới hạn test chờ kết quả, **không bắt buộc dừng SQL**.
- HTTP/socket timeout: áp dụng cho network, không thay DB lock policy.

Một test nên biết timeout nào đã kích hoạt và assert error category/SQLState khi cần; không coi mọi `TimeoutException` như bằng chứng database locking đúng.

## 17. Deadlock: kiểm lỗi liveness mà không làm suite treo

Hai transactions lock hai rows theo thứ tự ngược nhau:

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as PostgreSQL
    participant B as Transaction B
    A->>DB: UPDATE row X (lock X)
    B->>DB: UPDATE row Y (lock Y)
    Note over A,B: Barrier after first acquired locks
    A->>DB: UPDATE row Y (wait B)
    B->>DB: UPDATE row X (wait A)
    Note over DB: Deadlock detector aborts one transaction
```

PostgreSQL thường phát hiện deadlock và huỷ một transaction với SQLSTATE `40P01`; exception bên Java có thể được Spring translate thành một `DataAccessException` subtype, cần dựa vào database/driver/translation version. Không ép “A phải fail, B phải pass” vì victim do engine quyết định.

### 17.1. Test deadlock cần kiểm điều gì?

- Hai DB connections/transactions tách biệt.
- A giữ X, B giữ Y trước khi barrier mở.
- Barrier chờ **sau mỗi transaction đã nắm lock riêng**, không cùng lock.
- Sau barrier, mỗi bên cố lock row của đối phương.
- Một transaction rollback, bên còn lại hoàn tất nếu policy không retry.
- Nếu service có retry, cả hai logical operations có thể cuối cùng thành công theo retry budget.
- DB state và business invariants đúng; không có partial writes từ aborted transaction.
- Test chờ bằng bounded futures; không leave hanging DB sessions/locks.
- Khi timeout test, log SQLState, lock waits, transaction IDs (nếu sẵn và an toàn) và cleanup.

**Không xây một test deadlock destructive trên shared production database.** Dùng PostgreSQL Testcontainer/schema test-owned với rows riêng. Để giảm thời gian chờ detector, cấu hình test-only `deadlock_timeout` nếu có quyền và phù hợp, nhưng không sửa global DB settings làm ảnh hưởng các tests khác.

## 18. `@Transactional` trong JUnit có thể tạo false positive

Spring `@Transactional` trên **test method** và trên **service method** không có cùng ý nghĩa khi chạy nhiều threads:

- Test-managed transaction thường gắn với **thread gọi test** thông qua ThreadLocal của Spring TestContext.
- Executor threads **không tự kế thừa** test-managed transaction đó.
- Một query trong test thread có thể nhìn thấy uncommitted fixtures nếu test giữ transaction mở, trong khi workers ở connections khác không thấy.
- Spring service `@Transactional` hoạt động qua proxy ở threads của workers nếu được gọi như bean được quản lý.
- Khi test method kết thúc, Spring có thể rollback transaction test, nhưng **không rollback những transactions đã commit trong worker threads**.

### 18.1. Anti-pattern: seed dữ liệu rồi chạy workers trong transaction test

```java
@Test
@Transactional
void concurrencyTestCanBeMisleading() throws Exception {
    jdbc.update(
        "INSERT INTO stock_items (sku_id,available) VALUES (?,1)",
        skuId
    );

    // Test-managed transaction chưa commit.
    // Worker threads dùng transactions/connections khác.
    runTogether(
        () -> service.reserve(skuId),
        () -> service.reserve(skuId),
        Duration.ofSeconds(5)
    );
}
```

Workers có thể không nhìn thấy stock row, hoặc chờ foreign key/lock tùy engine, gây lỗi trông như concurrency bug. Test cũng có thể đọc business state trong test transaction khác thứ workers đã commit.

### 18.2. Mẫu an toàn hơn

1. Seed fixtures qua repository/`JdbcTemplate` **ngoài** test transaction hoặc dùng `TransactionTemplate` và bảo đảm transaction đã commit.
2. Dùng application service beans qua Spring proxy trong mỗi worker.
3. Mỗi worker tự có transaction/connection độc lập.
4. Đợi cả hai `Future` hoàn tất và thu exception đúng.
5. Đọc final state qua connection/transaction mới sau commits.
6. Cleanup **committed** worker data theo test-owned IDs; không dựa vào rollback của test thread.

Nếu cần test code `@Transactional` trực tiếp, dùng `TestTransaction.end()/start()` theo Spring TestContext semantics khi phù hợp, nhưng phải cẩn thận rollback flag và các threads. Với concurrency, thường rõ hơn nếu test method **không** `@Transactional`.

## 19. Spring Boot + PostgreSQL Testcontainers: hạ tầng kiểm race thật

Một test class có thể dùng PostgreSQL Testcontainer:

```java
@Testcontainers
@SpringBootTest(
    classes = InventoryApplication.class,
    properties = {
        "spring.main.allow-bean-definition-overriding=false"
    }
)
class ReservationConcurrencyIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("concurrency_it");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired ReservationService reservations;

    // Migrations tạo stock_items / reservations / outbox.
}
```

Đây là **test skeleton**, cần `InventoryApplication`, `ReservationService`, migrations và configuration thực. JUnit `@Testcontainers` quản lý lifecycle theo annotations; các module/class names thay đổi giữa Testcontainers major releases, nên sử dụng BOM/version nhất quán. PostgreSQL container đảm bảo `SELECT FOR UPDATE`, unique constraints, transaction isolation và lock behaviors của PostgreSQL, thay vì giả lập H2.

### 19.1. Dependency Gradle minh họa

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.awaitility:awaitility")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Tùy framework version, coordinates/Testcontainers module names có thể thay đổi. Không chạy Gradle trong phạm vi chỉ soạn bài; khi dự án thật triển khai, phải xác minh dependencies và Java version.

### 19.2. Connection pool là một phần của thí nghiệm

Hai workers cần hai database connections độc lập. Nếu HikariCP `maximumPoolSize=1`, worker A lấy connection rồi chờ barrier sau SELECT; worker B không lấy được connection để tới barrier => **test deadlock do pool starvation**. Điều này không chứng minh business race đã bị ngăn đúng.

Để dùng after-read barrier hai parties:

- Cấp pool tối thiểu đủ hai concurrent service transactions cộng nhu cầu hạ tầng khác trong test.
- Đảm bảo DB connection acquisition diễn ra trước khi signal “after read”.
- Không mở một outer transaction trong test thread chiếm connection và chờ workers.
- Khi timeout, log pool active/pending connections, barrier parties waiting và transaction status.
- Đừng chỉ tăng pool size vô hạn; kiểm ranh giới tài nguyên theo production configuration khi bài test muốn đánh giá pool exhaustion.

### 19.3. Testcontainers lifecycle và Spring context cache

Một static `@Container` theo JUnit class có thể dừng khi class kết thúc, nhưng Spring TestContext có thể cache `ApplicationContext` qua classes. Cached DataSource trỏ mapped port cũ gây `Connection refused` khi suite chạy cùng nhau. Dùng container lifecycle đủ dài cho cached context hoặc đóng/không reuse context sau khi container stop. `@DirtiesContext` quản lý cache context, **không** xóa committed rows trong shared database.

## 20. API integration: hai HTTP requests đồng thời

Khi lỗi xảy ra tại HTTP → controller → service → database, một bài chỉ gọi service trực tiếp chưa kiểm routing, JSON binding, authentication hoặc API conflict mapping.

### 20.1. Test thực với `RANDOM_PORT`

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryHttpRaceIT {

    @LocalServerPort
    int port;

    @Autowired
    TestRestTemplate http;

    // PostgreSQL container + fixtures/tenant theo test.
}
```

Một test gọi `runTogether` với hai `Callable` gửi `POST /api/v1/reservations`, cùng authenticated tenant, cùng SKU stock=1. Mỗi worker tạo **request body và headers riêng**, không reuse một mutable request builder. API định nghĩa một request thành công, request còn lại là `409 Conflict` hoặc error cụ thể; final PostgreSQL stock ≥ 0 và đúng một reservation đã commit.

### 20.2. Khác biệt giữa start cùng lúc và cùng đọc stock

Start latch chỉ làm cả hai HTTP clients được release chung; mỗi request có network latency, server request executor, authentication và connection pool nên có thể chạy tuần tự. Nếu cần **bắt buộc tái tạo cùng-read race**, đặt test-only probe sau business `SELECT` trong service và dùng correlation/scenario ID chỉ test-owned requests mới dừng tại barrier. Như vậy mới biết hai requests đã đi qua HTTP layer và chạm **cùng điểm nguy hiểm**.

### 20.3. Security context của test thread không tự chuyển sang worker

`@WithMockUser` hoặc Spring SecurityContextHolder thường gắn với thread. Nếu gọi HTTP client thực, phải gửi authentication token/headers đúng contract cho **mỗi request**. Nếu dùng MockMvc với Spring Security test helpers, áp dụng `.with(jwt())`/mock user request post-processor phù hợp cho từng request; không giả định test thread principal đã được copy vào ExecutorService thread.

### 20.4. Đọc body/response của cả hai requests

Đừng chỉ query stock rồi pass nếu một client gặp connection timeout/500. Assert:

- Một response success đúng schema.
- Một response bị từ chối theo **business conflict** (không phải 500, 401, 415).
- Mỗi request có correlation ID nếu contract hỗ trợ.
- Row reservations, stock và outbox count đã commit nhất quán.
- Retry của conflict là quyết định nghiệp vụ, không bị ẩn bởi HTTP client auto retries.

## 21. Unique constraint: thêm một hàng rào ở database

Một race thường không phải counters mà là “hai requests cùng tạo booking cho một slot”. Code kiểu:

```java
if (!bookingRepository.existsBySlotId(slotId)) {
    bookingRepository.save(new Booking(slotId, userId));
}
```

có thể bị check-then-act race: cả A/B cùng thấy slot trống rồi insert. Dùng unique constraint:

```sql
CREATE TABLE bookings (
    booking_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    slot_id UUID NOT NULL,
    user_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, slot_id)
);
```

### 21.1. Test hai inserts tới DB cùng lúc

Với start gate, hai tasks cố insert `(tenant,slot)` giống nhau:

- Một insert commit.
- Một insert bị unique violation (trừ khi application dùng `ON CONFLICT ...` với semantics khác).
- Final DB có đúng một booking.
- Không có duplicate downstream confirmation/outbox event.
- Nếu API trả 409, error mapping đúng; không làm client nhìn 500 không cần thiết.
- Không mặc định request A thắng, vì thread scheduling quyết định.

Nếu muốn chắc chắn hai threads đã **vào critical path**, dùng probe trước INSERT hoặc DB instrumentation với connection boundaries; có thể vẫn không ép được cả hai ghi đồng thời vì unique index sẽ serialize conflict, nhưng unique constraint chính là invariant cần kiểm.

### 21.2. Dùng constraint là đủ chưa?

Unique constraint bảo vệ không tạo hai booking rows trong DB, nhưng nếu application gửi email `BookingConfirmed` **trước khi DB commit**, cả A và B có thể gửi email dù một transaction rollback. Test cần kiểm outbox insert và DB booking commit cùng transaction; sender idempotent. **Database uniqueness và external side effect idempotency** là hai ranh giới riêng.

## 22. Spring `@Async` và callback: future nào đại diện đúng outcome?

Giả sử controller gọi một method:

```java
@Async("notificationExecutor")
public CompletableFuture<Void> sendConfirmation(
        UUID orderId) {
    notificationAdapter.send(orderId);
    return CompletableFuture.completedFuture(null);
}
```

Nếu caller không await returned future và test chỉ xem HTTP response `202 Accepted`, notification có thể chưa được gửi. Muốn kiểm integration boundary:

```java
CompletableFuture<Void> result =
    notificationService.sendConfirmation(orderId);

result.get(10, TimeUnit.SECONDS);

assertThat(notificationStub.recorded(orderId))
    .hasSize(1);
```

Nhưng nếu `notificationAdapter.send` chỉ enqueue message/broker operation async, returned future vẫn chưa chắc đại diện **delivery terminal**. Xác định semantics cho từng stage: accepted, queued, sent, acknowledged, delivered.

### 22.1. `@Async` proxy và ThreadLocal

`@Async` không có tác dụng khi gọi method nội bộ của cùng object (self-invocation) bỏ qua Spring proxy; nếu test instantiate bằng `new` thì cũng không có proxy. Transaction/security context, MDC và custom ThreadLocal không tự động truyền sang worker threads theo mọi executor. Cần explicit propagation/task decorator hoặc truyền identity/correlation trong message/arguments với security checks đúng. Test phải verify context tại worker boundary, không giả một annotation tự copy mọi state.

### 22.2. Latch ở adapter boundary thay vì controller

Một integration test muốn kiểm hai notifications gửi song song có thể inject test adapter wrapper:

```text
HTTP request --> Service --> Outbox --> Dispatcher
                                       |
                                       +--> Probe.beforeSend(orderId)
                                       |    CountDownLatch reached
                                       |    Wait release gate
                                       +--> External HTTP stub
```

Sau khi test đợi `reached`, nó biết dispatcher **đã tới điểm trước send**; khi release, đợi provider stub/operation ledger ghi kết quả terminal rồi assert. Không dùng `Thread.sleep(500)` để đoán dispatcher đã chạy.

## 23. Kafka/messaging: barrier trong một JVM không điều khiển broker

Một listener nhận event, cập nhật database, rồi ack/commit offset. Với Kafka, listener có thể chạy trong container threads; một test-controlled latch ở listener chỉ điều phối **đoạn code Java của listener này**:

- Không buộc Kafka producer/partition assignment theo order tùy ý.
- Không bảo đảm record đã commit vào broker khi latch mở.
- Không bảo đảm offset đã được commit khi listener method return nếu ack mode/config khác.
- Không thay producer idempotence, consumer inbox hoặc DB transaction.
- Không điều phối consumer trong process/pod khác.

### 23.1. Test duplicate delivery và race

Ví dụ event `PaymentConfirmed` bị deliver hai lần tới hai workers:

1. Tạo event ID E, aggregate ID A và DB fixture.
2. Đảm bảo hai handler invocations đi tới cùng database inbox INSERT path; dùng start gate hoặc test probe trước insert khi cần.
3. Chờ cả hai hoàn tất/terminal, thu errors.
4. Query inbox unique key `(consumerName,eventId)`, business rows và outbox effects.
5. Assert một logical state transition, không duplicate refund/email.
6. Nếu dùng Kafka Testcontainers, verify listener wiring và broker deliveries; cùng consumer group/partition có thể xử lý tuần tự, không giả hai records trên cùng partition được process song song.
7. Với queue có competing consumers hoặc listener concurrency, chọn routing phù hợp để thật sự tạo contention ở business key.

### 23.2. Không đợi một trạng thái “có vẻ xong”

`Awaitility` poll DB `exists(eventId)` sau lần delivery thứ nhất không chứng minh **duplicate lần hai** đã được nhận; cần completion probe/ledger per delivery, broker offset outcome hoặc downstream request history phù hợp. Đếm inbox row = 1 cũng có thể pass nếu lần hai chưa chạy. Test phải có signal cho từng invocation đã tới/quay về và chờ toàn bộ `Future`/listener outcome trước khi kết luận.

## 24. Race trong cache/Redis: test stampede và distributed lock

Hai threads cùng miss cache key, cùng gọi upstream expensive API. Một cache-stampede guard/single-flight mechanism nên giảm duplicate recomputation, nhưng semantics có thể khác:

```text
A: cache miss K
B: cache miss K
A: attempt acquire lock K
B: waits or returns stale value
A: compute -> set cache K
B: read computed value
```

### 24.1. Test single-flight bằng latch tại upstream stub

- Test stub upstream có `entered` latch và `release` latch.
- A gọi cache loader, stub signal đã vào operation nhưng chưa trả kết quả.
- B gọi loader cùng key.
- Test release A; chờ hai requests.
- Assert upstream call count theo contract (ví dụ đúng một), results đều đúng, cache key TTL/version phù hợp.
- Tránh `sleep` rồi assert count=1 khi B có thể chưa được scheduled; cần **B đã tới cache miss/lock path** hoặc operation outcome hoàn tất.

### 24.2. Redis distributed lock không giống Java lock

`CountDownLatch` chỉ điều phối test threads trong một JVM. Redis lock giữa hai app instances cần kiểm lock expiry, ownership token, stale owner, unlock của người khác, network pause và fencing ở downstream resource. Một test trong cùng JVM có thể phát hiện một số logical races nhưng không chứng minh distributed lock production. Dùng Redis Testcontainers và processes/contexts độc lập khi cần kiểm thật.

## 25. Connection pool starvation: khi lỗi thuộc tài nguyên chứ không phải business race

Một test đồng thời với ba workers và pool size hai:

```text
Worker A: giữ DB connection, chờ barrier(3)
Worker B: giữ DB connection, chờ barrier(3)
Worker C: chờ connection trong Hikari pool
=> Barrier không đủ parties, test timeout.
```

Đây là **test orchestration deadlock**, không phải bằng chứng database ngăn race. Tương tự, nếu executor 2 threads chạy 2 tasks giữ thread và chờ task thứ 3 làm release latch trong **cùng executor**, task thứ 3 không bao giờ được scheduled.

### 25.1. Dấu hiệu phân biệt

| Hiện tượng | Nghi ngờ |
|---|---|
| Barrier parties waiting < expected | Worker không tới checkpoint |
| Hikari pending connections > 0 | Pool thiếu slots hoặc leak connections |
| Executor active threads = pool size, tasks queued | Thread pool starvation |
| Test hook đặt sau SELECT FOR UPDATE | Lock khiến worker khác không tới barrier |
| Một Future lỗi sớm, worker khác chờ mãi | Chưa propagate failure/release gate |
| Test chạy riêng pass nhưng suite timeout | Shared locks/fixtures/pools/context |
| Thread count tăng sau mỗi test | Executor cleanup chưa đúng |
| Kafka group chưa assigned | Listener readiness, không phải CPU sleep |

Khi fail, log barrier count/numberWaiting, latch count, active connections, queued tasks, SQL lock wait và thread stack traces nếu có tooling cho phép. Không chỉ tăng timeout từ 5 đến 60 giây để che starvation.

### 25.2. Test resource exhaustion có chủ đích

Nếu mục tiêu bài test **chính là** kiểm giới hạn connection pool, hãy định nghĩa expected backpressure/fail-fast/timeout và không dùng barrier đòi số connections lớn hơn capacity. Có thể giữ một connection của A, cho B attempt acquire và assert behavior với deadline, sau đó release A và xác minh pool phục hồi. Không dùng shared production datasource cho test làm cạn kiệt connections.

## 26. `CompletableFuture` và structured observation của nhiều workers

`CompletableFuture.allOf(a,b)` có thể chờ tất cả futures hoàn thành, nhưng exception handling dễ bị giấu nếu không gọi `join()/get()` hoặc bỏ qua `CompletionException`. Ví dụ:

```java
CompletableFuture<Outcome> a =
    CompletableFuture.supplyAsync(
        () -> reserveSafely(sku), testExecutor
    );

CompletableFuture<Outcome> b =
    CompletableFuture.supplyAsync(
        () -> reserveSafely(sku), testExecutor
    );

CompletableFuture.allOf(a, b)
    .get(10, TimeUnit.SECONDS);

Outcome one = a.join();
Outcome two = b.join();
```

**Không dùng** default common pool một cách không kiểm soát trong integration test nếu nó dùng chung với unrelated library tasks và làm khó cleanup/parallelism. Inject test-owned executor, shutdown trong `finally`, verify termination. Nếu dùng Java 21 virtual threads/structured concurrency APIs, vẫn cần cùng nguyên tắc deadline, cancellation, error propagation và database connection bounds; virtual threads không mở rộng số JDBC connections hay thay transaction semantics.

### 26.1. Timeout ở Future không tự cancel tasks

Khi `allOf.get(timeout)` ném `TimeoutException`, underlying futures vẫn có thể tiếp tục chạy. Test phải cancel/interrupt khi thích hợp, stop test-owned executors và quiesce external writes trước khi cleanup fixture. Nếu không, background side effect có thể xuất hiện sau khi test khác bắt đầu.

## 27. Xác nhận test thật sự đi qua interleaving cần kiểm

Một race test không đáng tin khi chỉ tạo hai threads rồi assert final value. Cần thêm **evidence rằng lịch chạy đối kháng đã xảy ra**:

- Sau `SELECT`, cả A/B phải báo cùng `observedVersion=0`.
- Probe `afterRead` phải ghi received participants count = 2.
- Barrier chỉ release sau khi cả hai đã tới; timeout phải **fail test**, không “skip”.
- Sau khi release, phải chờ cả hai operations terminal.
- Một business conflict hoặc retry phải được phân loại; không catch exception rộng.
- Final DB invariant phải đúng và test phải kiểm committed state.
- Nếu có outbox/HTTP/Kafka effect, kiểm chúng theo đúng boundary.

### 27.1. Thêm evidence record vào test probe

Một `BarrierProbe` có thể lưu thread-safe observations:

```java
record ReadObservation(
    UUID scenarioId,
    String worker,
    long version
) {}

final class ObservingProbe implements ConcurrencyProbe {

    private final ConcurrentMap<UUID, CyclicBarrier> barriers =
        new ConcurrentHashMap<>();

    private final ConcurrentMap<UUID, Queue<ReadObservation>> observed =
        new ConcurrentHashMap<>();

    void install(UUID scenarioId, int parties) {
        barriers.put(
            scenarioId, new CyclicBarrier(parties)
        );

        observed.put(
            scenarioId, new ConcurrentLinkedQueue<>()
        );
    }

    @Override
    public void afterRead(UUID id, long version) {
        CyclicBarrier gate = barriers.get(id);
        if (gate == null) return;

        observed.get(id).add(
            new ReadObservation(
                id,
                Thread.currentThread().getName(),
                version
            )
        );

        try {
            gate.await(10, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new TestCoordinationException(e);
        } catch (TimeoutException | BrokenBarrierException e) {
            throw new TestCoordinationException(e);
        }
    }

    List<ReadObservation> observations(UUID id) {
        return List.copyOf(observed.get(id));
    }

    void remove(UUID id) {
        CyclicBarrier gate = barriers.remove(id);
        if (gate != null) gate.reset();
        observed.remove(id);
    }
}
```

`TestCoordinationException` là unchecked exception giả định cho test support. Gọi `remove` **sau khi tasks hoàn tất/đã dừng**, không khi barrier còn participants đang chờ. Nếu task có thể đi qua probe nhiều lần (retry), test phải xác định generation và operation attempt; không gom các observations từ các retries rồi tưởng hai independent workers đã cùng đọc.

### 27.2. Assertion về evidence

```java
List<ReadObservation> reads =
    probe.observations(scenarioId);

assertThat(reads).hasSize(2);

assertThat(reads)
    .extracting(ReadObservation::version)
    .containsExactlyInAnyOrder(0L, 0L);

assertThat(reads)
    .extracting(ReadObservation::worker)
    .doesNotHaveDuplicates();
```

Tên thread khác nhau không tự chứng minh **hai transactions** khác nhau nếu ứng dụng dùng async handoff/shared transaction path; khi cần, ghi connection/session ID tại probe để kiểm independence. Tránh log sensitive values từ real business data.

## 28. Test cleanup: exception ở worker không được làm test bị kẹt

Một pattern nguy hiểm:

```java
Runnable workerA = () -> {
    performSetup();          // Có thể throw.
    reached.countDown();
    release.await();
};
```

Nếu `performSetup` lỗi trước `countDown`, test thread chờ `reached.await()` mãi. Nếu `release` không mở khi assertion fail, worker sống sau test, có thể giữ DB lock hoặc connection.

### 28.1. Cleanup luôn mở cổng theo path lỗi

```java
CountDownLatch reached = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

Future<?> worker = pool.submit(() -> {
    try {
        enterCriticalPath();

        reached.countDown();

        if (!release.await(5, TimeUnit.SECONDS)) {
            throw new TimeoutException("Release gate timeout");
        }

        completeBusinessOperation();
        return null;
    } finally {
        // No unconditional reached.countDown here:
        // that would falsely claim critical path was reached.
    }
});

try {
    assertThat(reached.await(5, TimeUnit.SECONDS))
        .as("Worker must reach critical point")
        .isTrue();

    assertExpectedIntermediateState();

} finally {
    release.countDown();
    worker.cancel(true);
    pool.shutdownNow();

    assertThat(pool.awaitTermination(
        5, TimeUnit.SECONDS
    )).isTrue();
}
```

Snippet là conceptual test fragment: exception trong worker có thể xảy ra **trước** `reached`, khiến test nhận timeout, sau đó `finally` release, cancel và cleanup. Để giữ nguyên nguyên nhân gốc, sau khi cleanup nên đọc `Future.get()` hoặc lưu `AtomicReference<Throwable>` theo policy, vì timeout alone có thể che original exception. Không unconditional `reached.countDown()` trong worker `finally`: làm vậy biến failure trước critical point thành **false proof rằng điểm đó đã được chạm**.

### 28.2. Worker interruption cần được giữ đúng

```java
try {
    gate.await(5, TimeUnit.SECONDS);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException(
        "Worker interrupted while waiting", e
    );
}
```

Nếu worker logic đã xử lý interruption bằng cách return và không ghi thêm, càng tốt. Không catch rồi bỏ qua interrupt để tiếp tục DB writes khi test đã cancel. Đối với blocking I/O, interrupt có thể không dừng ngay; dùng driver/socket/SQL timeouts và stop resource owner có kiểm soát.

### 28.3. AssertJ/JUnit assertions trong worker thread

Nếu call `assertThat(...)` trong worker, assertion failure xuất hiện trong `Future`/`CompletionStage`; test phải await/`get()` để failure được propagate. Một worker dùng `execute(Runnable)` có thể log uncaught exception mà test thread vẫn xanh nếu chỉ assert DB state quá sớm. Prefer `submit(Callable<T>)` và thu `Future.get` với deadline.

## 29. Không dùng `sleep` để kiểm “không xảy ra điều gì”

Kiểm non-occurrence thường khó hơn positive outcome. Ví dụ “B không được acquire lock khi A còn giữ”:

```java
// Yếu và phụ thuộc scheduler:
Thread.sleep(100);
assertThat(bHasAcquiredLock.get()).isFalse();
```

Có thể B chưa được scheduled; test pass vô nghĩa. Một proof tốt hơn:

1. A signal `lockAcquired` sau khi database thật xác nhận A có lock.
2. B signal `attemptingLock` ngay trước statement trên connection riêng.
3. Test quan sát B ở DB wait state bằng test-only diagnostic/lock table khi cần, hoặc `lock_timeout` khiến B nhận một **database-reported lock wait failure** trước khi A release.
4. Test release A và kiểm recovery của B/another attempt.
5. Assertions về terminal state và cleanup.

### 29.1. Negative assertion phải gắn với một sự kiện

Nếu contract là “không gửi email khi transaction rollback”, đợi transaction **đã rollback** và dispatcher đã xử lý mọi outbox rows liên quan; sau đó assert không có email với eventId. Đừng chỉ sleep 500 ms rồi assert no calls: email có thể được gửi sau 501 ms. Có thể dùng quiescence barrier, processed-outbox marker hoặc bounded observation window kết hợp producer completion, tùy semantics.

Nếu contract vốn chỉ bảo đảm “không gửi trong 30 giây”, một timed non-occurrence assertion có thể phù hợp với chính SLA; nhưng đó là test về **thời gian**, không phải proof mọi thời điểm đều không có effect.

## 30. Test lịch chạy nhiều vòng: barrier lặp không có nghĩa deterministic hoàn toàn

Một race có thể cần nhiều interleavings: A đọc trước B, B đọc trước A, A update trước B, B update trước A, timeout sau write, retry trước commit. Một `CyclicBarrier(2)` sau read ép cùng snapshot nhưng không kiểm soát ai cập nhật trước.

Có thể tạo test harness với gates riêng cho từng checkpoint:

```text
afterRead(A) ---+
                +--> test sees both read version 0
afterRead(B) ---+

test releases A's update gate
A attempts CAS and commits
test sees A completed

test releases B's update gate
B attempts stale CAS and receives conflict
```

Hoặc đảo A/B để kiểm symmetry. Điều này đòi **phân biệt worker identity trong test-only hook** và không giữ locks không tương thích với gate sequence. Không phải mọi engine cho phép ép một commit order tùy ý khi transactions giữ locks; nếu test không thể tạo interleaving mà không biến dạng logic production, kiểm invariant dưới nhiều schedules và ghi rõ coverage.

### 30.1. Tối thiểu hai loại bài test

- **Deterministic controlled-interleaving test**: test hook chỉ ở ranh giới quan trọng, assertion chứng minh race được thử.
- **High-contention stress test**: nhiều workers/iterations không dùng hook, kiểm invariant/throughput/resource leaks; tìm bugs ngoài lịch đã thiết kế.

Stress test không thay deterministic regression. Deterministic test không thay stress test: một barrier sau read có thể bỏ qua races trong cache, thread pool, transaction retries, shutdown và messaging.

### 30.2. Stress test có ràng buộc để không phá CI

Giới hạn số workers, iterations và resource quotas. Dùng distinct tenant/scenario IDs; không chạy 10.000 requests với một bucket/DB chung không giới hạn. Khi failure, capture seed/input IDs/interleaving evidence để tái tạo. Nếu test dựa vào random scheduling, phải báo nó là probabilistic, không gắn nhãn “deterministic”.

## 31. Timeout và deadline trong test nên có một ngân sách rõ

Một test có:

```text
ready.await(10 s)
start.await(10 s) x 2
futureA.get(10 s)
futureB.get(10 s)
await DB state(20 s)
cleanup termination(10 s)
```

có thể kéo dài rất lâu hơn “timeout 10 s” mà người đọc tưởng. Cần phân biệt:

- **Barrier timeout:** mỗi worker tối đa chờ bao lâu tại checkpoint.
- **Task operation timeout:** JDBC/HTTP/broker call tối đa bao lâu.
- **Future completion timeout:** JUnit đợi các tasks bao lâu.
- **Eventual observation timeout:** trạng thái DB/consumer hội tụ bao lâu.
- **Test overall timeout:** tổng ngân sách toàn test.
- **Cleanup timeout:** bao lâu trước khi báo leaked workers/resources.

### 31.1. Deadline bằng `System.nanoTime`

```java
long deadlineNanos = System.nanoTime()
    + Duration.ofSeconds(15).toNanos();

long remainingNanos = deadlineNanos - System.nanoTime();
if (remainingNanos <= 0) {
    throw new TimeoutException("Test deadline expired");
}
// future.get(remainingNanos, TimeUnit.NANOSECONDS);
```

Snippet minh họa code bên trong một method có thể ném `TimeoutException`. `System.nanoTime` dùng để đo elapsed/relative deadline, khác `System.currentTimeMillis` có thể nhảy theo wall-clock. Trước **mỗi** blocking call, tính lại remaining; khi remaining <= 0, fail ngay với diagnostics, tránh chuyển negative timeout vào API chờ mà semantics có thể là “chờ vô hạn”.

### 31.2. JUnit `@Timeout` có giới hạn

`@Timeout` giúp bounded test execution nhưng không tự hủy mọi external DB locks, subprocesses hoặc background executors một cách an toàn. Dùng cùng explicit cancellations/finally, resource ownership và driver timeouts. Chế độ thread execution của JUnit timeout có thể ảnh hưởng ThreadLocal/test-managed transaction; không rely vào `@Timeout` thay for cleanup logic.

## 32. Không dùng đồng hồ giả làm barrier

Đối với behavior dựa vào thời gian như “retry sau 5 phút”, dùng `Clock` controllable hoặc virtual scheduler để tránh đợi thật. Nhưng fake clock **không** làm hai threads tới cùng critical section. Ngược lại, latch/barrier không thay thế clock cho test TTL/backoff: nếu muốn kiểm expire lease, cần đúng time source (ví dụ PostgreSQL `now()`) và transaction semantics.

Ví dụ cache TTL dùng ticker/fake clock; race khi TTL vừa hết dùng start gate hoặc test hook để ép hai readers cùng thấy cache expired. Hai loại điều khiển có thể phối hợp, không thay thế nhau.

## 33. Race của database connection vs transaction boundary

Không phải lúc nào nhiều threads đồng nghĩa nhiều transactions:

- Một connection có thể ở `autoCommit=true` và mỗi statement là transaction riêng.
- `@Transactional` mở transaction khi Spring proxy bắt đầu invocation, không phải khi tạo Future.
- `REQUIRES_NEW` mở transaction/connection riêng theo transaction manager.
- Các service calls trên cùng worker có thể reuse connection nhưng commit giữa chừng.
- Reactive database clients dùng subscription/context khác ThreadLocal truyền thống; barrier/blocking test có thể làm hỏng event-loop.
- Một mock repository không có locking của PostgreSQL, nên không kiểm được deadlock/CAS engine behavior.
- Một database `READ COMMITTED` khác `REPEATABLE READ` và `SERIALIZABLE` về snapshots, conflicts và retry.

### 33.1. Đọc committed state sau worker completion

Một `JdbcTemplate` trong test thread **không** tự biết worker DB transaction đã commit nếu test query quá sớm. Chờ `Future.get()`/service return sau proxy commit rồi query qua connection/transaction mới. Với asynchronous listener, chờ business completion signal/DB state. Không bọc test trong transaction rồi so uncommitted snapshot với committed state từ workers.

### 33.2. Không ép SERIALIZABLE để “chữa” test timing

Nếu production dùng `READ COMMITTED`, test `SERIALIZABLE` có thể biến silent lost update thành serialization failure và che anti-pattern. Test mức isolation **thực của production** cho bài bảo vệ semantics, và có thể thêm scenarios ở isolation khác để hiểu trade-offs. Không tuyên bố Java barrier làm cho database serializable.

## 34. Fixture isolation: để race xảy ra trong test, không xảy ra giữa các test

Integration test cố tình tạo contention trên **cùng key bên trong một scenario**, nhưng giữa hai scenarios độc lập lại phải **không tranh tài nguyên của nhau**. Nếu tất cả tests dùng `skuId=SKU-1` và `tenantId=test` cố định, song song CI có thể làm stock của nhau thay đổi và tạo failure không tái hiện được.

### 34.1. Quy tắc cấp phát IDs

```text
CI run     = pipeline-789
worker     = shard-03
scenarioId = UUID mới cho test method

Within one race scenario:
    both requests share:
      tenantId = T
      skuId    = S
      business reservation key (nếu muốn conflict)

Across separate scenarios:
    different tenantId/skuId/scenarioId
    own database rows, outbox events, cache keys
```

Nếu hai requests cần tranh **cùng booking slot**, giữ cùng slot ID trong scenario. Nếu muốn test hai users/tenants độc lập, dùng khác key và assert không có cross-tenant side effects. Không sinh UUID mới cho mỗi request vô điều kiện nếu vô tình loại bỏ chính contention cần kiểm.

### 34.2. Ownership theo tài nguyên

| Resource | Scope mong muốn | Hành vi cleanup |
|---|---|---|
| PostgreSQL rows | Tenant/scenario IDs | Delete only owned rows, hoặc container teardown |
| Unique booking slot | Same slot trong một race | Xóa booking/slot của scenario sau khi workers dừng |
| Kafka topic/group | Test-owned khi broker shared | Không reset offsets group khác |
| Redis cache key/lock | Scenario namespace | Không `FLUSHDB` shared Redis |
| Object storage key | Scenario/run prefix | Không xóa shared bucket |
| Java executor | Mỗi test hoặc helper-controlled | Cancel/shutdown/await termination |
| CountDownLatch/Barrier | Mỗi invocation | Không lưu static gate dùng chung |
| Test-only probe | Map theo scenarioId | Clear khi không còn waiter |
| Spring context | Gắn với container lifetime | Không reuse datasource trỏ container dừng |
| HTTP stub | Session/port/correlation riêng | Reset after all callbacks terminal |
| Scheduler/async workers | Test-owned job identity | Stop/join trước cleanup |
| Metrics/probes | Scope scenario | Không dùng global counts không reset |

### 34.3. `@Execution(CONCURRENT)` của JUnit cần đánh giá shared state

JUnit 5 có thể chạy classes/methods song song tùy configuration. Một static mutable map, `AtomicBoolean failOnce` hoặc `CyclicBarrier(2)` dùng chung qua nhiều tests có thể trộn participants từ những scenarios khác nhau:

```text
Scenario A worker A1 reaches shared barrier
Scenario B worker B1 reaches shared barrier
Barrier(2) opens unexpectedly

A1/B1 được release dù A2/B2 chưa tới.
Test reports false result / races wrong data.
```

Đừng sửa bằng `@Execution(SAME_THREAD)` cho toàn suite mà không xét mục tiêu; ưu tiên tạo đúng scopes/ownership. Có thể khóa tài nguyên test shared hữu hạn bằng JUnit `@ResourceLock`, nhưng đó không thay business concurrency test, và dùng lock quá rộng sẽ làm CI chậm.

### 34.4. Testcontainers, Spring cache và ports

PostgreSQL/Kafka/Redis Testcontainers thường dùng mapped ports động. Khi Spring context được cache lâu hơn một test class's static containers, app beans có thể giữ endpoint đã chết. Chiến lược:

- Container test class có context riêng và không reuse context sai lifetime.
- Hoặc container dùng chung theo lifecycle suite gắn với cached contexts.
- Khi context đổi, dynamic properties phải chỉ đúng endpoint của container sống.
- Không hardcode mapped port 5432/6379/9092 của host cho nhiều workers.
- Không xóa data của worker khác trong shared container chỉ vì row name trông giống fixture.

## 35. Ma trận kiểm thử race, timeout và tài nguyên

| ID | Scenario | Cần kiểm |
|---|---|---|
| C01 | Hai tasks có ready/start latches | Đều ready trước release |
| C02 | Một task không tới ready | Timeout rõ, cleanup không leak |
| C03 | Một task throw trước ready | Test không báo false reached |
| C04 | Start latch không release khi assertion fail | Finally mở cổng |
| C05 | Future task throw | `Future.get` propagate error |
| C06 | Executor một thread + barrier(2) | Phát hiện pool starvation, không treo mãi |
| C07 | Latch được dùng lại sai | One-shot semantics được tôn trọng |
| C08 | Barrier reusable qua hai generations | Phases không lẫn nhau |
| C09 | Một participant timeout ở barrier | Broken barrier, test fail đúng |
| C10 | Participant bị interrupt | Restore interrupt + cleanup |
| C11 | Phaser party thiếu deregister | Timeout/termination phát hiện |
| C12 | Atomic increment hai threads | Final total đúng |
| C13 | Lost update non-atomic read/write | Controlled race tái hiện bug trong test demo |
| C14 | Optimistic lock same read version | Một CAS success, conflict xử lý đúng |
| C15 | Transparent retry sau CAS conflict | Hai outcomes cuối đúng, không lost update |
| C16 | Conditional stock decrement từ 1 | Chỉ một reservation, stock ≥ 0 |
| C17 | Booking unique slot concurrent | Unique constraint chặn duplicate |
| C18 | Đã giữ `FOR UPDATE` và barrier after lock | Không dùng fake-deadlock setup |
| C19 | A giữ lock, B cố lock | B chờ/lỗi theo timeout policy |
| C20 | Hai row locks ngược thứ tự | Deadlock abort/retry, final invariant |
| C21 | Test method có outer `@Transactional` | Không dùng uncommitted seed sai |
| C22 | Worker calls Spring bean qua proxy | Transaction boundary đúng |
| C23 | Hikari pool nhỏ hơn barrier parties | Detect connection starvation |
| C24 | HTTP clients cùng start | Response status đúng, DB commit invariant |
| C25 | HTTP requests cần same-read race | Probe sau service SELECT xác nhận |
| C26 | Auth principal không propagate threads | Explicit request auth đúng |
| C27 | Async service Future returns early | Đợi đúng terminal effect |
| C28 | Kafka listener duplicate | Chờ cả hai delivery outcomes |
| C29 | Kafka partition consumer serial | Không tự kết luận có concurrent handler calls |
| C30 | Outbox send duplicate | Stable event ID, receiver idempotent |
| C31 | Redis cache miss concurrent | Single-flight/downstream call count đúng |
| C32 | Redis lock expired/stale owner | Fencing/ownership theo policy |
| C33 | Worker Future timeout | Cancel + shutdown + await termination |
| C34 | Lock/SQL statement timeout | Phân loại từ DB vs Future |
| C35 | Negative assertion “không email” | Đợi quiescence/producer completion |
| C36 | Same scenarioID reused across tests | Không để probe trộn participants |
| C37 | Four CI shards cùng chạy | Không share mutable fixtures |
| C38 | Spring context cached after container stop | Không connect dead endpoint |
| C39 | Two transactions commit same business row | Final exact state/version đúng |
| C40 | Race có intermediate invalid transition | Audit phát hiện, không chỉ final state |
| C41 | Service exception bị catch rộng | Test không báo business conflict giả |
| C42 | Barrier gặp retry hai lần | Generation/attempt identity rõ |
| C43 | @Async context/MDC propagation | Identity/security không mất |
| C44 | Virtual threads với JDBC pool nhỏ | Pool pressure xử lý đúng |
| C45 | Eventual DB result đến sau HTTP 202 | Awaitility + completion signal |
| C46 | Test-only hook chạy trên production request khác | Scope bằng scenario key |
| C47 | Clock fake và concurrency gate kết hợp | Không nhầm TTL với thread scheduling |
| C48 | Cleanup khi worker còn blocking I/O | Timeout/cancel and owner quiescence |
| C49 | Test count đúng nhưng wrong event IDs | Exact set / correlation assertion |
| C50 | High-contention stress test | Bounded workers, isolate, diagnostics |

**Chọn test theo rủi ro**, không chạy toàn bộ C01–C50 end-to-end. C01–C11 kiểm harness, C12–C22 kiểm DB concurrency, C23–C32 kiểm resources/protocols, C33–C50 kiểm resilience, CI và khả năng quan sát.

### 35.1. Một số tổ hợp nên tách làm hai bài

- Optimistic lock với same-read hook: kiểm CAS correctness; thêm test no-hook với load vừa phải để kiểm broader schedules.
- Spring service direct call: kiểm transaction/DB; thêm HTTP RANDOM_PORT để kiểm auth/routing/error mapping.
- Kafka handler direct invocation: kiểm business idempotency; thêm Kafka Testcontainers để kiểm actual broker/listener wiring.
- Redis lock trong một JVM: kiểm API logic; thêm multi-process/container khi cần prove distributed ownership.
- Test timeouts bằng fake clock: kiểm policy; test async gating bằng latch/barrier: kiểm synchronization.

## 36. Bảng chẩn đoán khi bài kiểm concurrency không ổn định

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Test pass dù bug lost update vẫn còn | A/B chạy tuần tự | Probe after-read/same-version evidence |
| Test fail chỉ trên CI đông tải | Race thật hoặc pool/thread starvation | Error categories + pool/DB metrics |
| Test treo tại `CyclicBarrier.await` | Party thiếu, thread chưa tới, lock holder wait | Barrier numberWaiting, stack traces |
| B không bao giờ tới barrier | Executor không đủ threads | Active/queued task count |
| B chờ connection vô hạn | Hikari maximumPoolSize nhỏ | Connection pool active/pending |
| A giữ row lock, chờ B tới barrier | Instrumentation deadlock | Move gate before lock |
| Một Future có exception, test vẫn xanh | Không await `get`/join | Propagate worker failure |
| `await(timeout)` trả false nhưng test vẫn chạy | Boolean bị bỏ qua | Throw coordination failure |
| Test bị timeout và các rows tiếp tục xuất hiện | Workers chưa bị dừng | Cancel/await termination |
| Stock cuối không âm nhưng có hai orders | Assertion thiếu domain invariant | Đếm reservations/outbox effects |
| COUNT đúng nhưng item IDs sai | Duplicate/missing effects | Exact set + unique keys |
| HTTP test nhận 401 không phải 409 | Security context không truyền | Explicit auth per request |
| Một test lẻ xanh, suite fail | Static gate/fixtures shared | Scenario IDs + ownership |
| PostgreSQL row không visible trong worker | Uncommitted test fixture | Remove outer @Transactional |
| Database deadlock không theo kỳ vọng | Victim nondeterministic | Assert invariant/SQLState class |
| Assert intermediate state chưa đúng | Latch signal trước transaction commit | Signal post-commit or poll DB |
| Kafka duplicate test pass khi chỉ một delivered | Completion của lần thứ hai chưa xảy ra | Ledger/probe per delivery |
| Redis cache stampede test flaky | B chưa tới cache-miss path | Test hook/attempt signal |
| Hikari connection leak | Futures interrupted but connections not closed | Pool active count + teardown |
| B timeout nhưng A vẫn chưa release | Finally thiếu `countDown` | Gate lifecycle review |
| Tests hết 60 s dù timeout mỗi bước 10 s | Sequential waits cộng dồn | Overall deadline |
| Test probe chặn request không liên quan | Global barrier không scoped | ScenarioId/correlation filter |
| Test false green vì catch Exception rộng | Infrastructure bug bị map CONFLICT | Catch exact domain exception |
| Cached Spring datasource trỏ port dừng | Context reuse container đã stop | Align lifecycles |

### 36.1. Quy trình debug mạch lạc

1. Ghi **business invariant** cần bảo vệ (một booking/stock không âm/version monotonic...).
2. Ghi rõ đoạn code cần contention: after SELECT, before INSERT, during CAS, while holding lock hay async callback.
3. Xác nhận số participants/executor capacity/DB connections.
4. Kiểm tín hiệu đã đạt ranh giới mong muốn (ready/after-read/after-lock).
5. Chờ cả futures, thu tất cả exceptions, phân loại business vs infrastructure failure.
6. Kiểm committed DB state và các side effects bên ngoài.
7. Khi timeout, lấy thread stacks/connection pool/DB lock waits/structured probe logs.
8. Kiểm fixture owner/context/container lifecycle nếu chỉ lỗi trên suite/CI.
9. Sửa synchronization hoặc business invariant, không chỉ kéo dài sleep/timeout.
10. Giữ regression test với deterministic gate và bổ sung stress test bounded nếu rủi ro cao.

## 37. Bài thực hành tổng hợp: hai requests cùng giữ chỗ cuối cùng

**Bối cảnh:** một ứng dụng đặt vé chỉ còn một ghế `seatId=S` trong tenant T. Hai khách hàng A/B cùng gọi `POST /api/v1/reservations`. Business contract: tối đa một active reservation cho ghế S; không có hai `ReservationConfirmed` events; một request có thể trả success, request còn lại trả 409 Conflict. Application dùng Spring MVC, Spring service, PostgreSQL, transaction và outbox.

### 37.1. Phác thảo schema bảo vệ invariant

```sql
CREATE TABLE seats (
    seat_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    available BOOLEAN NOT NULL DEFAULT TRUE,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    seat_id UUID NOT NULL,
    user_id UUID NOT NULL,
    status VARCHAR(20) NOT NULL
);

-- PostgreSQL partial unique index:
-- Chỉ một active reservation trên cùng tenant/seat.
CREATE UNIQUE INDEX uq_one_active_reservation_per_seat
    ON reservations (tenant_id, seat_id)
    WHERE status = 'ACTIVE';

CREATE TABLE reservation_outbox (
    event_id UUID PRIMARY KEY,
    reservation_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Có hai lớp bảo vệ: conditional update/optimistic locking của `seats` và unique index của `reservations`. Chọn rõ semantics khi ghế được release/cancel, khi status chuyển ACTIVE→EXPIRED và khi retry. Không chỉ rely vào unique index nếu stock/version logic của ghế vẫn sai.

### 37.2. Service thực hiện conditional update trong cùng transaction

```java
@Service
final class ReservationService {

    private final JdbcTemplate jdbc;
    private final ConcurrencyProbe probe;

    ReservationService(
            JdbcTemplate jdbc,
            ConcurrencyProbe probe) {
        this.jdbc = jdbc;
        this.probe = probe;
    }

    @Transactional
    public UUID reserve(
            UUID scenarioId,
            UUID tenantId,
            UUID seatId,
            UUID userId) {

        Boolean available = jdbc.queryForObject(
            """
            SELECT available
            FROM seats
            WHERE tenant_id=? AND seat_id=?
            """,
            Boolean.class, tenantId, seatId
        );

        // Test-only probe after read, before conditional write.
        probe.afterRead(scenarioId, available ? 1L : 0L);

        int reserved = jdbc.update(
            """
            UPDATE seats
            SET available=FALSE,
                version=version+1
            WHERE tenant_id=?
              AND seat_id=?
              AND available=TRUE
            """,
            tenantId, seatId
        );

        if (reserved != 1) {
            throw new ReservationConflictException(
                "Seat not available"
            );
        }

        UUID reservationId = UUID.randomUUID();

        jdbc.update(
            """
            INSERT INTO reservations
                (reservation_id,tenant_id,seat_id,user_id,status)
            VALUES (?,?,?,?,'ACTIVE')
            """,
            reservationId,tenantId,seatId,userId
        );

        jdbc.update(
            """
            INSERT INTO reservation_outbox
                (event_id,reservation_id,event_type)
            VALUES (?,?,'ReservationConfirmed')
            """,
            UUID.randomUUID(), reservationId
        );

        return reservationId;
    }
}
```

Đây là code mẫu, `ReservationConflictException` cần được định nghĩa unchecked và mapped thành 409 ở controller. `Boolean available` có thể null nếu value SQL nullable/missing; trong production nên xử lý missing seat/tenant và truyền một token/version rõ ràng. `probe.afterRead` dùng cùng `scenarioId` chỉ trong test; production no-op. Service phải chạy qua Spring transactional proxy, và outbox insert phải ở **cùng** database transaction.

### 37.3. Deterministic gate bằng CyclicBarrier

```text
Given:
  Seat S, tenant T, available=true, version=0.
  No reservation rows, no outbox rows.
  Probe(scenario=R) has CyclicBarrier(2).
  Two users A/B with separate request IDs.

When:
  A starts reservation for S.
  B starts reservation for S.
  Both read available=true and reach after-read probe.
  Barrier releases both.
  A and B attempt conditional UPDATE simultaneously.

Then:
  Exactly one transaction commits seat reservation.
  One request returns success; other returns 409 domain conflict.
  Seat available=false, version=1.
  Exactly one ACTIVE reservation for T,S.
  Exactly one ReservationConfirmed outbox event.
  Every failed transaction leaves no partial reservation/outbox.
```

Dùng `runTogether` và `Outcome` để thu results, sau đó query database **sau khi cả hai futures hoàn tất**. Không assert A là winner; không claim hai JDBC UPDATE statements bắt đầu đúng cùng nanosecond. Điều quan trọng là **bằng chứng hai reads cùng thấy available=true** và invariant sau CAS/unique constraint.

### 37.4. Anti-example: chỉ sleep ở test method

```java
Future<?> a = pool.submit(
    () -> service.reserve(R,T,S,userA)
);

Thread.sleep(100);

Future<?> b = pool.submit(
    () -> service.reserve(R,T,S,userB)
);

Thread.sleep(1000);
assertThat(countReservations(T,S)).isEqualTo(1);
```

Có thể A commit trước khi B bắt đầu; test pass trên code sai chỉ vì execution tuần tự. Hoặc B chưa hoàn tất khi đếm; test pass dù sau đó hai reservations được ghi. Vì vậy phải có controlled after-read probe và chờ cả futures.

### 37.5. Dùng phiên bản HTTP end-to-end

Thêm bài thứ hai qua `@SpringBootTest(RANDOM_PORT)` và hai HTTP clients: không inject test hook bằng query parameter công khai trong production. Có thể dùng test-only correlation/fixture tag thông qua authenticated test context hoặc internal test configuration; tuyệt đối không cho client bên ngoài chọn bất kỳ barrier ID để block production requests.

Đợi response của cả hai; assert 201/409 theo contract, error body hợp lệ, stock/booking rows/outbox đúng, user/tenant authorization không bị bypass và mỗi request được tạo bằng HTTP client instance/request body an toàn.

### 37.6. Nếu muốn kiểm no-lock implementation dễ sai

Trong một **test demo riêng**, thay conditional update bằng `UPDATE seats SET available=false WHERE seat_id=?` và bỏ unique constraint hoặc mô phỏng business effect. Sau barrier, hai requests có thể cùng trả success dù stock boolean cuối vẫn false. Điều này chứng minh vì sao **assert final flag = false là yếu**; cần kiểm booking count, active reservation unique policy, event/outbox count và response outcomes.

Không tháo unique constraint trong production hoặc shared database chỉ để “thấy bug”; demo dùng schema/container test riêng và không phục vụ traffic thật.

## 38. Bài tập mở rộng và thử thách

### 38.1. Lab A — CountDownLatch thay sleep trong API test

**Đề bài:** viết test hai threads cập nhật cùng stock item. Trước tiên dùng `Thread.sleep`, quan sát run-to-run variability; sau đó thay bằng `ready(2)` và `start(1)`. Ghi lại phạm vi mới kiểm được: cả hai workers ready trước release nhưng chưa chắc đọc cùng version.

**Acceptance criteria:** every worker future awaited; no unbounded awaits; cleanup executor trong `finally`; stock không âm; test không dùng global fixture.

### 38.2. Lab B — Tạo race sau read bằng CyclicBarrier

**Đề bài:** tạo `ConcurrencyProbe` ở service path ngay sau `SELECT`, trước `UPDATE`. Hai transactions phải ghi nhận same `version` vào probe và cùng chờ barrier. So kết quả implementation không có CAS với CAS.

**Acceptance criteria:** barrier has exactly two participants; read-version observations = [0,0]; no barrier while holding `FOR UPDATE` lock; final state/exception classification theo contract.

### 38.3. Lab C — Kiểm pessimistic lock mà không tự deadlock

**Đề bài:** A dùng `SELECT FOR UPDATE` khóa seat S và signal `lockAcquired`; B signal `aboutToAcquire` rồi cố lấy lock. Dùng test-only `lock_timeout` hoặc DB lock diagnostics để chứng minh contention, sau đó release A. Tránh đặt barrier sau lock cho A/B.

**Acceptance criteria:** A và B ở separate connections, test bounded, one clean commit per business semantics; no connection leak.

### 38.4. Lab D — Kafka duplicate event

**Đề bài:** inject hai handler invocations có cùng eventId/aggregateId vào Spring service, dùng start gate trước inbox claim; sau đó mở rộng qua Kafka Testcontainers theo routing/group thực tế.

**Acceptance criteria:** một logical state change, một outbox event, cả hai delivery invocations có terminal signals, không chỉ đợi row tồn tại.

### 38.5. Lab E — Connection pool starvation

**Đề bài:** cho pool size 2, tạo hai transactions giữ connections và chờ gate; task thứ ba cần connection. Kiểm timeout/backpressure theo policy, sau đó release và chứng minh pool phục hồi. Không sử dụng barrier 3 parties ở phía sau connection acquisition nếu mục tiêu không phải minh họa deadlock harness.

**Acceptance criteria:** diagnostic nêu pool active/pending; test bounded; không làm cạn tài nguyên shared CI.

### 38.6. Lab F — CI chạy song song

**Đề bài:** chạy bốn scenario requests đồng thời, mỗi scenario có hai workers cùng tranh một key **riêng**. Dùng map `scenarioId → Probe`, test-owned rows/UUIDs và cleanup theo owner.

**Acceptance criteria:** không lẫn participants giữa barriers, không có global static latch, không xóa rows của scenario khác, khi lỗi có enough IDs để replay.

## 39. Câu hỏi tự đánh giá

1. Vì sao `Thread.sleep(100)` không chứng minh request A đã chạy tới `SELECT`?
2. Start gate khác after-read barrier ở mục đích gì?
3. Vì sao hai `Future` được submit chưa chắc chạy song song?
4. Khi nào chọn `CountDownLatch` thay `CyclicBarrier`?
5. Latch count đã về zero có thể reset để dùng lại không?
6. Trong `CountDownLatch.await(timeout)`, giá trị `false` có ý nghĩa gì?
7. Vì sao phải gọi `Future.get()` thay vì chỉ chờ `done`?
8. `Future.get(timeout)` có tự cancel DB query khi timeout không?
9. Một `CyclicBarrier(3)` với executor hai threads dẫn tới điều gì?
10. `CyclicBarrier` bị broken khi participant timeout thì threads còn lại xử lý ra sao?
11. `Phaser` phù hợp hơn barrier cố định trong trường hợp nào?
12. `Semaphore` bảo vệ giới hạn tài nguyên hay rendezvous giữa threads?
13. Vì sao test hook phải được scope theo scenario ID?
14. Một hook sau `SELECT FOR UPDATE` có thể tạo deadlock giả như thế nào?
15. Memory happens-before từ latch có tự làm PostgreSQL commit không?
16. `@Transactional` trên test method có tự truyền sang executor thread không?
17. Vì sao seed fixture phải commit trước khi worker threads đọc?
18. Tại sao một database connection pool size một làm barrier hai workers không thể mở?
19. Optimistic lock bằng `WHERE version=?` ngăn lost update như thế nào?
20. Nếu service tự retry CAS conflict, assertion “một success, một conflict” còn đúng không?
21. Vì sao atomic `UPDATE counter=counter+1` khác read–modify–write ở Java?
22. Unique constraint có tự ngăn duplicate external emails không?
23. PostgreSQL deadlock victim có phải luôn là transaction B không?
24. Khi test pessimistic lock, làm sao chứng minh B đã tới attempt mà không sleep?
25. Vì sao `@WithMockUser` ở test thread chưa đủ cho real HTTP clients ở executor threads?
26. MockMvc concurrent test có kiểm được TCP server scheduling không?
27. Khi Kafka consumer xử lý messages trên cùng partition tuần tự, có thể dùng test đó để khẳng định concurrent handler calls không?
28. Vì sao phải chờ lần duplicate delivery thứ hai đã terminal trước khi assert một inbox row?
29. Một Redis distributed lock có thể được chứng minh bằng CountDownLatch trong JVM duy nhất không?
30. Vì sao `CompletableFuture.allOf` chưa đủ nếu không inspect exceptions?
31. Nếu một worker throw trước `reached.countDown`, có nên countDown trong finally để test pass không?
32. Vì sao test negative assertion “chưa gửi email sau 500 ms” yếu?
33. `System.nanoTime` và `Clock` controllable giải quyết hai nhu cầu khác nhau thế nào?
34. Một stress test 10.000 iterations có thay deterministic after-read test không?
35. Vì sao exact business ID set quan trọng hơn một số đếm cuối?
36. Tại sao một lỗi chỉ xuất hiện khi suite chạy song song có thể do shared static barrier?
37. `@DirtiesContext` có xóa committed DB rows và Kafka messages không?
38. Nếu worker bị interrupt khi đang chờ gate, vì sao cần restore interrupt flag?
39. Test chỉ assert stock=0 có phát hiện hai reservations thành công không?
40. Khi nào nên chuyển từ in-JVM threads sang hai app processes/containers cho integration test?

## 40. Checklist trước khi đưa concurrency integration tests vào CI

- [ ] Business invariant được viết rõ trước khi tạo threads.
- [ ] Đã xác định vị trí cần contention: start, after read, before update, lock acquisition hoặc side-effect boundary.
- [ ] Không dùng `Thread.sleep` làm tín hiệu ready/completion.
- [ ] Nếu dùng start gate, có ready latch đủ participants trước khi release.
- [ ] Nếu cần same-read race, có probe/barrier đúng **sau đọc, trước ghi**.
- [ ] Không đặt barrier của nhiều workers bên trong cùng exclusive row lock.
- [ ] Executor có đủ threads để tất cả participants tới gate.
- [ ] Connection pool có đủ DB connections cho test semantics.
- [ ] Mọi `await` và `Future.get` đều có bounded timeout.
- [ ] Boolean return của `await(timeout)` được assert/handle, không bỏ qua.
- [ ] BrokenBarrierException/InterruptedException được propagate và cleanup.
- [ ] Interrupted worker restore interrupt flag theo policy.
- [ ] Worker exceptions được thu qua `Future`/completion stage.
- [ ] Không catch `Exception` rộng rồi giả định mọi lỗi đều business conflict.
- [ ] Gates/latches được release trong failure path (`finally`).
- [ ] `Future.cancel` và executor shutdown/await termination được thực hiện.
- [ ] Khi test timeout, có diagnostics cho barrier/latch/pool/DB state.
- [ ] Test hook là no-op ngoài test và được scope theo scenario ID.
- [ ] Test probe có bằng chứng hai reads/versions khi cần.
- [ ] Không reuse static barrier cho scenarios/CI workers khác nhau.
- [ ] Fixtures DB đã commit trước khi worker threads bắt đầu.
- [ ] Không bọc JUnit test trong outer transaction gây snapshot sai nếu cần committed observation.
- [ ] Service `@Transactional` được gọi qua Spring proxy thật.
- [ ] Isolation level và SQL engine của test phù hợp production risk.
- [ ] PostgreSQL unique/CAS/row locks được kiểm bằng Testcontainers khi quan trọng.
- [ ] Test optimistic locking phân loại conflict/retry theo contract.
- [ ] Test pessimistic locking không tự deadlock ở test harness.
- [ ] Deadlock tests không ép victim cố định và có bounded cleanup.
- [ ] Assertions kiểm final committed business state và exact affected IDs.
- [ ] Với outbox/HTTP/Kafka, kiểm logical side effects, không chỉ DB stock.
- [ ] Completion của async consumer được chứng minh trước khi assert duplicate path.
- [ ] HTTP test có authentication riêng cho mỗi request.
- [ ] Test dùng real HTTP server khi muốn kiểm network/server threading.
- [ ] Kafka/Redis multi-process guarantees không được suy từ in-JVM latch.
- [ ] Có ít nhất một deterministic controlled-interleaving regression test cho race nguy hiểm.
- [ ] Stress tests nếu có phải bounded, isolated, có diagnostics/replay hints.
- [ ] Time-based behaviors dùng fake clock/virtual scheduler khi phù hợp.
- [ ] Test-owned tenant, scenario, row, topic, cache, object và executor IDs rõ ràng.
- [ ] Background workers/listeners dừng trước khi cleanup shared resources.
- [ ] Không truncate shared tables/flush shared Redis/reset Kafka group của worker khác.
- [ ] Spring context cache và Testcontainers lifecycle tương thích.
- [ ] Không leak threads, connections, locks hoặc test hooks sau failure.
- [ ] Test chạy đơn lẻ, cả suite và song song không phụ thuộc thứ tự.
- [ ] Báo cáo phạm vi rõ: start synchronization, same-read interleaving, DB locking, HTTP, broker hay distributed processes.
- [ ] Đã ghi rõ test chứng minh điều gì và **không** chứng minh điều gì.

## Kết luận

**Concurrency test ổn định không được tạo bằng cách ngủ lâu hơn, mà bằng cách điều phối đúng điểm và quan sát đúng kết quả.** `CountDownLatch` phù hợp để đợi workers sẵn sàng hoặc giải phóng một cổng; `CyclicBarrier` phù hợp khi các workers phải cùng chạm một checkpoint; `Phaser` hữu ích cho nhiều giai đoạn. `Future`, timeout và cleanup giúp biến lỗi ở worker thành thất bại rõ ràng thay vì một test xanh giả.

Khi lỗi nằm trong read–modify–write, cần đặt barrier **sau đọc và trước ghi**, để thực sự tạo ra hai transactions quan sát cùng version rồi xác minh database bảo vệ invariant bằng atomic SQL, unique constraint, optimistic locking hoặc pessimistic lock. Tuy nhiên, không đặt barrier sau khi đã giữ cùng exclusive row lock, không nhầm memory happens-before với database commit và không suy rằng hai threads trong JVM chứng minh được distributed coordination giữa nhiều pods.

Trong **integration test**, hãy dùng **JUnit, Spring TestContext và PostgreSQL Testcontainers**, fixture đã commit, service Spring proxy, test-only probes có scope và bounded futures để tái tạo race có chủ đích, kiểm committed state và side effects. Khi thread pools, connections, callbacks, CI workers và containers đều có ownership/lifecycle rõ ràng, bộ test sẽ phát hiện lỗi đồng thời thực sự mà không bị `Thread.sleep`, flaky timing hay chính cơ chế điều phối test tạo ra kết luận sai.





