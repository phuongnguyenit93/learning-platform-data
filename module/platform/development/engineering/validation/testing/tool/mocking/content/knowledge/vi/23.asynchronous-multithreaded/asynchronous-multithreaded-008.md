# Tránh `Thread.sleep` và các bài kiểm thử phụ thuộc lịch chạy

Unit test về xử lý bất đồng bộ và đa luồng rất dễ mắc một thói quen: gọi `Thread.sleep(100)` để “cho worker kịp chạy”, rồi dùng Mockito `verify(...)` hoặc JUnit `assertEquals(...)`. Cách này có thể xanh trên máy phát triển nhưng thất bại trên CI khi CPU bận, GC chạy, thread bị trì hoãn hoặc một thay đổi nhỏ làm lịch thực thi khác đi. Đôi khi test còn **xanh giả**: không thấy lời gọi trên mock chỉ vì callback chưa có cơ hội chạy.

Giải pháp không phải tăng `sleep` từ 100 ms lên 1 giây. Ta cần **kiểm soát sự kiện** và **quan sát đúng điểm hoàn tất**: hoàn thành `CompletableFuture` theo lệnh test, dùng `Executor` có thể điều khiển, dùng `CountDownLatch`/`Phaser` khi thật sự cần nhiều thread, và đưa việc hẹn giờ vào một `Scheduler` có thể giả lập. Thời gian chờ thật chỉ nên là **giới hạn an toàn để test không treo**, không phải điều kiện chứng minh nghiệp vụ.

Bài thuộc chương **Bất đồng bộ và đa luồng** của module thực hành test double và Mockito trong Java: giữ SUT thật, dùng mock/stub/fake để cô lập phụ thuộc, biết lúc nào nên `verify` và `ArgumentCaptor`, đồng thời tránh test bị khóa vào thứ tự thread hoặc chi tiết nội bộ không thuộc hợp đồng.

## 1. Vì sao `Thread.sleep` không phải đồng bộ hóa?

Xét một service gửi thông báo trong thread khác:

~~~java
// Anti-pattern: mã giả minh họa, không phải test khuyến nghị.
service.submitAsync("ORD-17");

Thread.sleep(100); // Hy vọng worker đã chạy xong.
verify(notifier).send("ORD-17");
~~~

Giả định ngầm là “worker chắc chắn hoàn tất trong 100 ms”. Nhưng `sleep` chỉ yêu cầu **thread hiện tại tạm ngừng thực thi một khoảng thời gian**, không cam kết bất cứ trạng thái nào của thread khác.

Ba kiểu thất bại:

1. **False negative:** SUT đúng nhưng CI quá tải, callback hoàn thành sau 100 ms; Mockito báo `Wanted but not invoked`.
2. **False positive:** test xác minh `verifyNoInteractions(notifier)` trong lúc worker chưa chạy; sau khi test kết thúc, worker vẫn có thể gửi thông báo bị cấm.
3. **Tốn thời gian:** mỗi test chờ 100–500 ms dù logic chỉ cần vài micro/mili giây, khiến suite lớn chậm đáng kể.

~~~mermaid
sequenceDiagram
    participant T as Test thread
    participant W as Worker thread
    participant M as Mockito mock
    T->>W: submit work
    T->>T: Thread.sleep(100)
    Note over W: Scheduler có thể trì hoãn worker
    T->>M: verify(send)
    Note over M: Chưa có lời gọi nên fail
    W->>M: send(...) xảy ra sau đó
~~~

Vấn đề không chỉ là thời gian ngủ chưa đủ dài. **`Thread.sleep` không tạo quan hệ đồng bộ (*happens-before*)** với hành động của worker. Nó không bảo đảm thread test nhìn thấy kết quả, trạng thái hoặc các side effect mà thread khác tạo ra theo một thứ tự xác định.

## 2. Phân biệt bốn câu hỏi khi test bất đồng bộ

Trước khi chọn công cụ, hãy xác định yêu cầu:

| Câu hỏi cần trả lời | Công cụ thường phù hợp | Điều không nên làm |
| --- | --- | --- |
| SUT làm gì khi một future **chưa hoàn thành**, rồi thành công/thất bại? | `CompletableFuture` pending do test chủ động `complete`/`completeExceptionally`. | `sleep` rồi đoán rằng future đã xong. |
| Callback được lên lịch nhưng **chưa thực thi** thì SUT ở trạng thái nào? | `Executor` giả có hàng đợi, `runNext()`/`runAll()` theo lệnh. | Giao cho common pool rồi dựa vào tốc độ máy. |
| Hai thread thật có đi đến một điểm đồng bộ và hoàn thành đúng không? | `CountDownLatch`, `Phaser`, `Future.get(timeout)`, cleanup executor. | Chờ theo số mili giây tùy ý. |
| Timeout, retry, backoff, deadline có diễn ra đúng sau thời gian logic? | Inject `Scheduler`/nguồn thời gian có thể điều khiển và “advance” trong test. | Chạy hàng trăm `Thread.sleep` để giả thời gian. |

Ngoài ra, hãy phân biệt **bất đồng bộ** với **đa luồng**. Một `CompletableFuture` có thể hoàn thành và chạy callback ngay trong **thread hiện tại**; một `Executor` giả cũng có thể thực thi task trên test thread. Điều đó rất tốt để kiểm tra **logic và thứ tự sự kiện** nhưng **chưa chứng minh tính thread-safe hay khả năng chạy đồng thời thật**.

## 3. Service mẫu: quyết định đơn hàng sau khi nhận future

Ta xây một SUT thật có phụ thuộc bất đồng bộ. Cổng `ApprovalPort` trả `CompletableFuture<Approval>`; sau khi future có kết quả, service xử lý trên một `Executor` được inject và chỉ phát sự kiện khi đơn được duyệt.

~~~java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

enum Approval {
    APPROVED,
    DENIED
}

record OrderDecision(String orderId, boolean accepted) {}

interface ApprovalPort {
    CompletableFuture<Approval> check(String orderId);
}

interface OrderEventSink {
    void confirmed(String orderId);
}

final class AsyncOrderService {
    private final ApprovalPort approvals;
    private final OrderEventSink events;
    private final Executor executor;

    AsyncOrderService(
            ApprovalPort approvals,
            OrderEventSink events,
            Executor executor) {
        this.approvals = Objects.requireNonNull(approvals);
        this.events = Objects.requireNonNull(events);
        this.executor = Objects.requireNonNull(executor);
    }

    CompletableFuture<OrderDecision> submit(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId không hợp lệ");
        }

        return approvals.check(orderId).thenApplyAsync(status -> {
            Approval checked = Objects.requireNonNull(
                status, "ApprovalPort trả về null"
            );
            if (checked == Approval.APPROVED) {
                events.confirmed(orderId);
                return new OrderDecision(orderId, true);
            }
            return new OrderDecision(orderId, false);
        }, executor);
    }
}
~~~

Đây là contract minh họa:

- Input sai → ném `IllegalArgumentException` trước khi gọi cổng.
- Khi approval **pending**, chưa có kết quả cuối và không phát `confirmed`.
- `APPROVED` → phát một sự kiện xác nhận và trả `accepted = true`.
- `DENIED` → trả `accepted = false`, **không gửi xác nhận**.
- Future lỗi → future đầu ra hoàn thành lỗi, callback `thenApplyAsync` không chạy nên không phát `confirmed`.
- Nếu `events.confirmed(...)` ném exception, future kết quả hoàn thành lỗi; không được coi là thành công.

Điểm quan trọng cho khả năng kiểm thử: **`Executor` được inject**, thay vì cứng `CompletableFuture.supplyAsync(... )` trên một pool toàn cục. Nhờ vậy, test có thể kiểm soát **thời điểm callback được thực thi**.

## 4. Fake Executor: kiểm soát hàng đợi mà không ngủ

Một `Executor` giả đơn giản có thể giữ task thay vì chạy ngay:

~~~java
import java.util.ArrayDeque;
import java.util.Objects;
import java.util.concurrent.Executor;

final class ManualExecutor implements Executor {
    private final ArrayDeque<Runnable> queued =
        new ArrayDeque<>();

    @Override
    public void execute(Runnable task) {
        queued.addLast(Objects.requireNonNull(task));
    }

    int queuedCount() {
        return queued.size();
    }

    void runNext() {
        queued.removeFirst().run();
    }

    void runAll() {
        while (!queued.isEmpty()) {
            runNext();
        }
    }
}
~~~

**Fake này cố ý chỉ dùng trên một thread test**, không có thread safety và không mô phỏng scheduling của executor production. Nó phù hợp cho unit test cần điều khiển *pending → enqueued → executed*. Khi muốn test **tranh chấp giữa các thread thật**, ta dùng kỹ thuật khác ở mục sau.

Đường đi:

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant A as ApprovalPort mock
    participant F as Pending future
    participant E as ManualExecutor
    participant S as AsyncOrderService callback
    participant M as OrderEventSink mock
    T->>A: when(check(id)).thenReturn(pending)
    T->>S: submit(id)
    S->>A: check(id)
    A-->>S: pending
    T->>F: complete(APPROVED)
    F->>E: enqueue callback
    Note over T,E: Chưa chạy task, chưa gửi event
    T->>E: runNext()
    E->>S: chạy callback
    S->>M: confirmed(id)
    S-->>T: future kết quả hoàn thành
~~~

Với fake executor, bài test không cần chờ `50 ms`, `100 ms` hay một giá trị thời gian tùy ý. Nó quyết định **chính xác** lúc nào callback chạy.

## 5. Unit test JUnit Jupiter + Mockito: future hoàn thành theo lệnh

Cấu hình JUnit Jupiter `MockitoExtension` và tạo SUT thật với các mock:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class AsyncOrderServiceTest {
    @Mock ApprovalPort approvals;
    @Mock OrderEventSink events;

    @Test
    void choPhepDuyetChiSauKhiFutureVaCallbackHoanTat() {
        CompletableFuture<Approval> pending =
            new CompletableFuture<>();
        ManualExecutor executor = new ManualExecutor();
        AsyncOrderService service =
            new AsyncOrderService(approvals, events, executor);

        when(approvals.check("ORD-17")).thenReturn(pending);

        CompletableFuture<OrderDecision> result =
            service.submit("ORD-17");

        // Future nguồn chưa xong: không có output/sự kiện.
        assertFalse(result.isDone());
        assertEquals(0, executor.queuedCount());
        verifyNoInteractions(events);

        // Giải phóng future nguồn: callback mới được lên lịch.
        assertTrue(pending.complete(Approval.APPROVED));
        assertEquals(1, executor.queuedCount());
        assertFalse(result.isDone());
        verifyNoInteractions(events);

        // Chạy task theo lệnh, không cần sleep.
        executor.runNext();

        assertEquals(
            new OrderDecision("ORD-17", true),
            result.join()
        );
        verify(events).confirmed("ORD-17");
    }
}
~~~

Bài test này chứng minh ba điều riêng:

1. `submit(...)` không tự hoàn thành khi cổng còn pending.
2. Hoàn thành cổng **chưa đồng nghĩa callback chạy** khi executor chưa thực thi task.
3. Sau khi chạy callback, kết quả và sự kiện phát ra đúng hợp đồng.

Không cần `Thread.sleep` hay kiểm tra chênh lệch `System.currentTimeMillis`. `join()` ở cuối an toàn trong cấu trúc này vì test **đã tự chạy task hoàn tất future**; với công việc thực chạy trên thread khác, nên dùng chờ có giới hạn.

### Test nhánh từ chối

~~~java
@Test
void tuChoiThiKhongGuiXacNhanSauKhiWorkflowHoanTat() {
    CompletableFuture<Approval> pending =
        new CompletableFuture<>();
    ManualExecutor executor = new ManualExecutor();
    AsyncOrderService service =
        new AsyncOrderService(approvals, events, executor);

    when(approvals.check("ORD-18")).thenReturn(pending);

    CompletableFuture<OrderDecision> result =
        service.submit("ORD-18");

    pending.complete(Approval.DENIED);
    executor.runAll();

    assertEquals(
        new OrderDecision("ORD-18", false),
        result.join()
    );

    // Phủ định CHỈ sau khi workflow đã hoàn tất.
    verifyNoInteractions(events);
}
~~~

Đoạn test nhánh từ chối đặt trong cùng class `AsyncOrderServiceTest` với hai field `@Mock` đã khai báo. Nó không chỉ xác minh output; nó bảo vệ bất biến nghiệp vụ rằng từ chối đơn **không được phát sự kiện thành công**.

**Không đặt `verifyNoInteractions(events)` ngay sau `submit(...)` rồi kết luận sẽ không bao giờ gửi**. Khi future còn pending, assertion đó chỉ nói “chưa gửi *ở thời điểm hiện tại*”, không khẳng định sau khi xử lý xong.

## 6. Future lỗi và ngoại lệ trong callback

Tạo exception bằng `completeExceptionally(...)` thay vì giả làm chậm rồi ném lỗi:

~~~java
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

// Đoạn sau là một method @Test trong AsyncOrderServiceTest.
@Test
void approvalPortLoiThiKhongGuiEvent() {
    CompletableFuture<Approval> pending =
        new CompletableFuture<>();
    ManualExecutor executor = new ManualExecutor();
    AsyncOrderService service =
        new AsyncOrderService(approvals, events, executor);

    when(approvals.check("ORD-19")).thenReturn(pending);
    CompletableFuture<OrderDecision> result =
        service.submit("ORD-19");

    IllegalStateException failure =
        new IllegalStateException("Approval API unavailable");
    pending.completeExceptionally(failure);

    CompletionException thrown = assertThrows(
        CompletionException.class,
        result::join
    );

    assertSame(failure, thrown.getCause());
    assertEquals(0, executor.queuedCount());
    verifyNoInteractions(events);
}
~~~

Với `thenApplyAsync(...)`, nhánh callback chỉ được áp dụng khi upstream hoàn tất **bình thường**. Khi upstream hoàn tất lỗi, future phụ thuộc đi vào trạng thái lỗi, không cần chạy hàm xử lý approval.

Các loại exception ở hai API khác nhau:

| Cách chờ future | Lỗi thường nhận được | Khi dùng |
| --- | --- | --- |
| `future.join()` | `CompletionException` bọc lỗi nguồn (ngoài một số trường hợp cancellation). | Đoạn kiểm thử đồng bộ, đã biết future hoàn tất. |
| `future.get(timeout, unit)` | `ExecutionException` bọc lỗi nguồn, hoặc `TimeoutException` nếu quá giới hạn. | Công việc thực chạy thread khác, cần chặn nguy cơ test treo. |
| `future.get()` không deadline | Có thể chờ vô hạn nếu workflow không hoàn tất. | Tránh dùng trực tiếp trong test có nguy cơ deadlock. |

Khi callback ném exception, `CompletableFuture` cũng chuyển thành exceptional completion; nên assert lỗi mà API public của SUT cam kết, thay vì kiểm tra implementation của thread pool.

## 7. Mock trả future đã hoàn thành có thể che race

Đây là cấu hình phổ biến:

~~~java
when(approvals.check("ORD-20")).thenReturn(
    CompletableFuture.completedFuture(Approval.APPROVED)
);
~~~

Nó hợp lệ khi mục tiêu chỉ là xử lý **kết quả đã có**. Nhưng future nguồn **đã hoàn thành từ đầu**, nên không mô phỏng vòng đời pending và không giúp kiểm tra logic trước/sau callback.

Đặc biệt:

- `thenApply(...)` (không có `Async`) có thể chạy callback **ngay trong thread gọi** khi upstream đã hoàn thành.
- `thenApplyAsync(..., executor)` sẽ giao việc cho executor, nhưng nếu executor là `Runnable::run` thì callback cũng chạy ngay.
- `CompletableFuture.completedFuture(...)` chỉ tạo một future đã xong, không xác nhận bất kỳ worker/network call nào đã thật sự diễn ra.

Để kiểm tra **logic quyết định** nhanh, future đã hoàn thành là đủ. Để kiểm tra **khả năng pending hoặc trình tự event**, tạo `new CompletableFuture<>()` rồi `complete(...)` đúng thời điểm. Để kiểm tra **concurrency thực**, cần chạy các thread thật với điểm đồng bộ rõ ràng.

### Lời gọi `thenAnswer` và delay không phải future pending

~~~java
import static org.mockito.AdditionalAnswers.answersWithDelay;

when(approvals.check("ORD-20")).thenAnswer(
    answersWithDelay(
        100L,
        invocation -> CompletableFuture.completedFuture(Approval.APPROVED)
    )
);
~~~

Ví dụ này làm **lời gọi mock `check(...)` bị chặn trước khi trả future**, không phải trả future ngay rồi hoàn thành 100 ms sau. Nó có thể khiến test chậm, nhưng không mô phỏng đúng semantics của một API async trả promise/future lập tức. Khi muốn pending, **tạo future chưa hoàn thành**, không cần ngủ trong Answer.

## 8. Khi thật sự cần thread: `CountDownLatch` làm tín hiệu đồng bộ

Fake executor rất phù hợp cho logic, nhưng không kiểm tra **scheduling giữa thread thực**. Khi yêu cầu phải chứng minh một worker tiến đến điểm cụ thể và chờ tín hiệu, dùng `CountDownLatch`.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class WorkerWithLatchTest {
    @Test
    void workerChoTinHieuThayViChoSleep() throws Exception {
        ExecutorService pool = Executors.newSingleThreadExecutor();
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            Future<String> task = pool.submit(() -> {
                entered.countDown();
                if (!release.await(2, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Không nhận được tín hiệu release"
                    );
                }
                return "DONE";
            });

            // Có bằng chứng worker đã vào đúng điểm cần kiểm tra.
            assertTrue(entered.await(2, TimeUnit.SECONDS));
            assertFalse(task.isDone());

            // Giải phóng worker một cách xác định.
            release.countDown();
            assertEquals("DONE", task.get(2, TimeUnit.SECONDS));
        } finally {
            // Nếu assertion fail, luôn cố thả worker và hủy pool.
            release.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

**Hai khoảng `2 giây` ở đây không phải `Thread.sleep` và không phải yêu cầu performance.** Chúng chỉ là *giới hạn trên* để test fail rõ thay vì treo vô hạn khi worker không đạt được checkpoint hoặc không hoàn tất.

`CountDownLatch` còn tạo quan hệ đồng bộ về bộ nhớ: các hành động trước `countDown()` của worker xảy ra-trước (*happens-before*) các hành động sau `await()` thành công ở thread đang chờ. `Thread.sleep` **không** có thuộc tính tương ứng.

Lưu ý:

- Một latch giảm đến `0` thì không reset; để đồng bộ nhiều pha, cân nhắc `Phaser` hoặc các latch riêng.
- Đừng tạo vòng chờ chủ động `while (!flag) {}` với field không đồng bộ vì có thể vừa tốn CPU vừa gặp vấn đề memory visibility.
- Nếu test bị interrupt, nên để test fail và cleanup; không nuốt `InterruptedException` một cách tùy tiện.
- Nếu cần đóng pool hoàn toàn trong một test framework lớn, có thể bổ sung `awaitTermination(...)` với timeout sau shutdown; không được quên cleanup khi assertion fail.

## 9. Điều phối hai thread để kiểm tra tình huống đồng thời

Đối với một service có thể được gọi bởi nhiều thread, ta đôi khi muốn **hai task cùng đạt một cổng xuất phát** trước khi chạy tiếp. Điều này tốt hơn việc cố đoán chúng đã bắt đầu bằng `sleep`.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ConcurrentCounterTest {
    @Test
    void haiWorkerBatDauSauCungMotTinHieu() throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger counter = new AtomicInteger();

        try {
            Future<?> first = pool.submit(() -> {
                ready.countDown();
                awaitStart(start);
                counter.incrementAndGet();
            });

            Future<?> second = pool.submit(() -> {
                ready.countDown();
                awaitStart(start);
                counter.incrementAndGet();
            });

            assertTrue(ready.await(2, TimeUnit.SECONDS));
            start.countDown();

            first.get(2, TimeUnit.SECONDS);
            second.get(2, TimeUnit.SECONDS);
            assertEquals(2, counter.get());
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }

    private static void awaitStart(CountDownLatch start) {
        try {
            if (!start.await(2, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Start signal timeout");
            }
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "Worker interrupted", error
            );
        }
    }
}
~~~

Với `AtomicInteger`, kết quả `2` là đúng theo thread-safety của primitive mà ví dụ dùng. Test có thể chứng minh hai task thực sự được chuẩn bị rồi giải phóng; tuy nhiên **không bảo đảm mọi interleaving nguy hiểm đã xảy ra**. Nếu thay bằng `int count++` không đồng bộ, một vài lần chạy vẫn có thể trả `2` dù code có race.

Để kiểm chứng race khó tái hiện, cân nhắc thiết kế với bất biến rõ ràng, lock/atomic phù hợp, công cụ stress testing chuyên dụng hoặc model-checking concurrency ở mức rủi ro tương ứng. **Tăng số lần sleep hoặc lặp 10.000 lần không tự chứng minh code thread-safe.**

## 10. Fake Scheduler: kiểm thử timeout mà không dùng đồng hồ thật

Một test timeout dựa hoàn toàn vào thời gian thực thường chậm và dễ thay đổi theo máy. Nếu SUT sở hữu **business deadline** hoặc **retry backoff**, hãy đặt việc hẹn giờ sau một interface:

~~~java
import java.time.Duration;

interface DelayScheduler {
    void schedule(Duration delay, Runnable task);
}
~~~

Fake scheduler sau đây dùng **mili giây ảo**, không mở thread và không ngủ:

~~~java
import java.time.Duration;
import java.util.Comparator;
import java.util.Objects;
import java.util.PriorityQueue;

final class ManualScheduler implements DelayScheduler {
    private record Scheduled(
        long dueMillis, long sequence, Runnable action
    ) {}

    private final PriorityQueue<Scheduled> jobs =
        new PriorityQueue<>(
            Comparator.comparingLong(Scheduled::dueMillis)
                .thenComparingLong(Scheduled::sequence)
        );

    private long nowMillis;
    private long sequence;

    @Override
    public void schedule(Duration delay, Runnable task) {
        Objects.requireNonNull(delay);
        Objects.requireNonNull(task);
        if (delay.isNegative()) {
            throw new IllegalArgumentException("Delay âm");
        }

        long due = Math.addExact(
            nowMillis, delay.toMillis()
        );
        jobs.add(new Scheduled(due, sequence++, task));
    }

    void advanceBy(Duration amount) {
        Objects.requireNonNull(amount);
        if (amount.isNegative()) {
            throw new IllegalArgumentException("Không lùi thời gian");
        }

        long target = Math.addExact(
            nowMillis, amount.toMillis()
        );

        while (!jobs.isEmpty()
                && jobs.peek().dueMillis() <= target) {
            Scheduled current = jobs.remove();
            nowMillis = current.dueMillis();
            current.action().run();
        }
        nowMillis = target;
    }
}
~~~

Fake này phù hợp cho các khoảng chờ **nguyên mili giây** trong ví dụ. Khi production cần độ chính xác nano giây, nhảy qua mốc theo thời gian thực tuyệt đối hoặc scheduling lặp, hãy làm rõ clock/scheduler contract và mở rộng fake tương ứng; không ngầm coi `Duration.toMillis()` bảo toàn mọi độ phân giải.

### Service áp deadline lên một future nguồn

~~~java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeoutException;

interface AsyncRemotePort {
    CompletableFuture<String> fetch(String key);
}

final class RemoteLookupService {
    private final AsyncRemotePort remote;
    private final DelayScheduler scheduler;

    RemoteLookupService(
            AsyncRemotePort remote,
            DelayScheduler scheduler) {
        this.remote = Objects.requireNonNull(remote);
        this.scheduler = Objects.requireNonNull(scheduler);
    }

    CompletableFuture<String> fetchWithDeadline(String key) {
        CompletableFuture<String> output =
            new CompletableFuture<>();

        remote.fetch(key).whenComplete((value, error) -> {
            if (error != null) {
                output.completeExceptionally(error);
            } else {
                output.complete(value);
            }
        });

        scheduler.schedule(Duration.ofMillis(100), () ->
            output.completeExceptionally(
                new TimeoutException("Business deadline exceeded")
            )
        );
        return output;
    }
}
~~~

Một chi tiết thiết kế: service tạo **future đầu ra riêng**, không gọi `completeExceptionally` lên future nguồn do remote sở hữu. Khi deadline đến, nó hoàn thành đầu ra bằng lỗi, nhưng **không tự hủy request remote**, không rollback side effect và không dừng các thread bên ngoài. Nếu ứng dụng cần cancellation/cleanup, phải thiết kế và kiểm thử riêng.

### Unit test deadline với thời gian ảo

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeoutException;
import org.junit.jupiter.api.Test;

class RemoteLookupDeadlineTest {
    @Test
    void hetHanSauMotTramMiliGiayAo() {
        AsyncRemotePort remote = mock(AsyncRemotePort.class);
        CompletableFuture<String> pending =
            new CompletableFuture<>();
        when(remote.fetch("KEY-1")).thenReturn(pending);

        ManualScheduler scheduler = new ManualScheduler();
        RemoteLookupService service =
            new RemoteLookupService(remote, scheduler);

        CompletableFuture<String> result =
            service.fetchWithDeadline("KEY-1");

        scheduler.advanceBy(Duration.ofMillis(99));
        assertFalse(result.isDone());

        scheduler.advanceBy(Duration.ofMillis(1));
        CompletionException thrown = assertThrows(
            CompletionException.class,
            result::join
        );
        assertInstanceOf(
            TimeoutException.class, thrown.getCause()
        );
    }
}
~~~

Không có `Thread.sleep(100)` và không có assertion rằng máy thực chạy đúng 100 ms. Test bảo vệ **quy tắc deadline theo thời gian logic**. Có thể bổ sung nhánh remote hoàn thành trước deadline và xác nhận `output` giữ kết quả khi scheduler chạy quá mốc; hành vi `CompletableFuture.complete(...)`/`completeExceptionally(...)` chỉ áp dụng lần đầu hoàn thành thành công.

**Lưu ý:** `Clock.fixed(...)` **không** tự điều khiển timer nội bộ của `CompletableFuture.orTimeout(...)` hay thư viện HTTP. Muốn fake time hiệu quả, SUT phải **thực sự đọc nguồn thời gian hoặc scheduler đã inject**.

## 11. Khi nào dùng `Mockito.verify(..., timeout(...))`?

Mockito có một cách **poll verification** cho tương tác xảy ra bất đồng bộ:

~~~java
import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;

// Khi một worker có thể gọi mock sau test thread:
verify(notifier, timeout(500)).send("ORD-17");
~~~

`timeout(500)` chờ tối đa một khoảng để thấy invocation mong muốn. Nó **không làm mock chậm**, **không đặt deadline cho SUT**, không bảo đảm worker đã xử lý **mọi tác vụ** và không thay thế synchronization của business workflow.

Nên dùng khi:

- API public không expose future/latch để chờ trực tiếp.
- Một sự kiện thực sự sẽ xảy ra từ worker, và test muốn đợi **tương tác dương** đó.
- Có giới hạn chờ hợp lý, SUT và fixture được cleanup chắc chắn.

Không nên dùng làm lựa chọn mặc định khi test **có thể chủ động chờ future hoàn tất**. Bài test rõ hơn thường là:

~~~java
Future<?> work = service.submitWork("ORD-17");

work.get(2, TimeUnit.SECONDS); // Đợi workflow hoàn tất có giới hạn.
verify(notifier).send("ORD-17");
~~~

Đây là khung minh họa cho service có API trả `Future<?>`; method và biến `notifier` thuộc môi trường test cụ thể. Không có lý do gọi thêm `timeout(...)` sau khi đã có tín hiệu hoàn thành phù hợp.

### `never()` không phải một bộ kiểm soát tương lai

~~~java
// Ngay sau submit:
verify(notifier, never()).send("ORD-18");
~~~

Verification phủ định diễn ra **tại thời điểm kiểm tra**. Nếu worker sẽ gửi sau đó, assertion này không phát hiện được. Với nhánh “bị từ chối nên không gửi”, hãy **đợi workflow hoàn tất** rồi mới `verifyNoInteractions(notifier)` hoặc `verify(..., never())`.

**Không** coi `timeout(...)` kết hợp phủ định là giải pháp thay thế cho việc biết workflow đã xong. Kiểm tra “không xảy ra trong X mili giây” và “không được xảy ra theo hợp đồng sau khi xử lý xong” là hai yêu cầu khác nhau.

## 12. `ArgumentCaptor` trong code async: thu dữ liệu sau khi đồng bộ hóa

Giả sử service tạo một sự kiện và gọi mock từ callback async:

~~~java
record OrderConfirmed(String orderId, long amountCents) {}

interface OrderPublisher {
    void publish(OrderConfirmed event);
}
~~~

Dùng `ArgumentCaptor` là hợp lý khi cần kiểm tra payload được SUT tạo ra:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// Sau khi đã đợi result Future hoàn tất theo hợp đồng:
ArgumentCaptor<OrderConfirmed> captor =
    ArgumentCaptor.forClass(OrderConfirmed.class);

verify(publisher).publish(captor.capture());

assertEquals("ORD-17", captor.getValue().orderId());
assertEquals(50_000L, captor.getValue().amountCents());
~~~

**Captor không tự chờ callback.** Nếu đặt `verify(publisher).publish(captor.capture())` trước khi worker chạy, verification có thể fail. Đồng bộ hóa trước, capture sau.

Với nhiều worker phát nhiều event, `getAllValues()` thu các đối số theo lịch sử lời gọi mock được ghi nhận; **thứ tự quan sát phụ thuộc lịch chạy thực tế** nếu không có hợp đồng ordering. Đừng viết `assertEquals(expectedList, captor.getAllValues())` khi nghiệp vụ chỉ cam kết tập/multiset sự kiện, không cam kết thứ tự. Khi đó hãy so sánh bằng định danh hoặc số lượng, giữ nguyên multiplicity nếu có thể phát sự kiện trùng.

Ngoài ra, nếu các worker còn gọi mock sau khi test đã verify, lịch sử lời gọi tiếp tục thay đổi và test có thể trở nên khó đoán. Chờ **đúng điểm hoàn tất** và không đồng thời re-stub/verify một mock đang bị worker khác truy cập không kiểm soát.

## 13. `assertTimeout` và `assertTimeoutPreemptively` của JUnit

JUnit Jupiter có hai cách kiểm tra ngưỡng thời gian:

| API | Cách hoạt động | Giới hạn |
| --- | --- | --- |
| `assertTimeout(Duration, Executable)` | Đo thời gian thực thi, fail nếu quá ngưỡng; thực thi cùng thread gọi. | **Không ngắt code chỉ vì đã quá thời hạn**; một block vô hạn vẫn nguy hiểm. |
| `assertTimeoutPreemptively(Duration, Executable)` | Chạy executable trong thread khác và có thể kết luận timeout trước khi nó hoàn tất. | Có tác động đến `ThreadLocal`, transaction, security context và cleanup; task bị interrupt không nhất thiết dừng ngay. |
| `Future.get(timeout, unit)` | Đợi future tối đa rồi ném `TimeoutException`. | Không tự hủy công việc; timeout chỉ là cách chờ của caller. |
| Fake scheduler/clock | Tiến thời gian logic ngay trong test. | Chỉ test đúng phần code sử dụng scheduler/clock được inject. |

Các API timeout của JUnit hữu ích như **lưới an toàn** hoặc cho một yêu cầu thời gian cụ thể, nhưng không giúp thay thế việc kiểm soát trạng thái của hệ thống.

Ví dụ:

~~~java
import static org.junit.jupiter.api.Assertions.assertTimeout;

import java.time.Duration;
import org.junit.jupiter.api.Test;

@Test
void phepTinhNhanhKhongTreo() {
    assertTimeout(Duration.ofSeconds(2), () -> {
        // Chỉ minh họa giới hạn kiểm thử.
        int total = Math.addExact(10, 20);
        org.junit.jupiter.api.Assertions.assertEquals(30, total);
    });
}
~~~

Nếu muốn kiểm tra chính sách “timeout 100 ms” của ứng dụng, **fake scheduler ở mục 10 có ý nghĩa hơn**. JUnit timeout chỉ quan sát thời gian kiểm thử; nó không xác nhận business deadline đã được kích hoạt đúng nhánh.

## 14. Một test đồng thời xanh không chứng minh không có race

Lỗi race có thể xuất hiện ở những interleaving rất hiếm. Một vài nguyên tắc để tránh kết luận quá mức:

- `Thread.sleep` không ép được hai thread “chạy đúng lúc”. Nó chỉ trì hoãn thread gọi.
- Một test tạo hai thread và pass 100 lần chưa chắc bao phủ trường hợp cần khóa hoặc visibility.
- `ConcurrentHashMap`, `AtomicInteger`, lock và cấu trúc immutable có hợp đồng thread-safety riêng; hãy thiết kế code dựa trên các bất biến đó trước khi viết test.
- `CountDownLatch` giúp đặt checkpoint, nhưng nếu bug nằm ở một khoảng giữa hai lệnh mà test không điều khiển, vẫn có thể bỏ sót.
- Nếu mục tiêu là **linearizability**, race giữa read–modify–write hoặc deadlock phức tạp, có thể cần stress test chuyên dụng và instrumentation ở tầng concurrency, ngoài JUnit/Mockito thông thường.

### Memory visibility: vì sao cần quan hệ happens-before?

Trong Java Memory Model, các hình thức đồng bộ thích hợp tạo điều kiện để thread khác **nhìn thấy** thay đổi. Ví dụ, một `CountDownLatch.countDown()` trước `await()` thành công giúp công bố các hành động trước đó. Hoàn tất một `Future` và chờ kết quả bằng `Future.get()` cũng tạo bảo đảm bộ nhớ theo contract của `Future`.

Ngược lại:

~~~java
// Không nên dùng để đồng bộ giữa thread:
private boolean done;

// Worker: done = true;
// Test: while (!done) { }  // Có thể không quan sát đúng cập nhật.
~~~

Trường `done` không `volatile` và không có synchronization thích hợp; việc thêm `Thread.sleep(50)` vào vòng chờ không phải giải pháp đúng về visibility. Dùng latch/future/atomic/lock hoặc cấu trúc đồng bộ tương ứng.

## 15. Những lỗi thường gặp và chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `Wanted but not invoked` chỉ xảy ra trên CI | Verify trước khi callback chạy; dùng sleep giả định tốc độ scheduler. | Đợi completion signal hoặc điều khiển executor; verify sau. |
| Test “không gửi” pass nhưng event vẫn xuất hiện sau | Negative verification chạy khi work đang pending. | Hoàn tất workflow hoặc điều khiển executor trước verification. |
| Test chậm dù logic đơn giản | Mỗi test đều ngủ 100–500 ms. | Dùng future pending + complete, executor/scheduler giả. |
| `TimeoutException` ở `Future.get(...)` | Worker không hoàn tất, deadlock hoặc task chưa được scheduler chạy. | Kiểm tra dependency completion và fake executor queue; không tăng timeout vô hạn. |
| `CompletionException` không như mong đợi | Callback ném lỗi hoặc future nguồn hoàn tất lỗi. | Assert cause đúng và kiểm tra nhánh `completeExceptionally`. |
| `UnnecessaryStubbingException` | Stub được chuẩn bị nhưng nhánh async không đi qua. | Stub sát kịch bản, không đặt mọi stub vào setup chung. |
| `verifyNoInteractions` fail ngẫu nhiên | Task còn chạy khi mock bị verify/reset, hoặc test dùng shared state. | Chờ quiescence, không dùng chung mock giữa test, cleanup worker. |
| Captor nhận event nhưng thứ tự khác nhau | Worker thực thi không theo thứ tự xác định. | Chỉ assert thứ tự nếu hợp đồng yêu cầu; nếu không so tập/multiset. |
| Test fake executor xanh, production vẫn race | Fake chạy tuần tự trên test thread. | Bổ sung test concurrency thực có latch, và review thread-safety. |
| Test timeout phụ thuộc wall-clock | Dựa vào `Thread.sleep` hoặc assertion elapsed quá sát. | Inject scheduler/clock; dùng giới hạn chờ như safety bound. |
| Executor làm CI treo sau khi test fail | Quên hủy task/đóng pool trong `finally`. | `shutdownNow()`, release latch, bounded await và quản lý lifecycle. |
| Spy gọi code thật trong thread nền | `when(spy.method())` chạy method thật khi stub; partial mock còn I/O. | Cô lập cổng I/O bằng mock, dùng `doReturn` nếu thật sự cần spy. |

Nguyên tắc chẩn đoán: **tìm sự kiện mà test cần chờ**, không tìm con số mili giây lớn hơn. Nếu hệ thống không expose một cách biết “work đã hoàn tất”, đó thường là một vấn đề thiết kế API/khả năng quan sát, chứ không phải lý do để thêm `sleep` dài hơn.

## 16. Bài tập thực hành: từ sleep sang tín hiệu

### Tình huống A — xử lý đơn bất đồng bộ

Cho service `AsyncOrderService` ở mục 3. Một test hiện tại viết:

~~~java
service.submit("ORD-31");
Thread.sleep(200);
verify(events).confirmed("ORD-31");
~~~

**Yêu cầu:**

1. Dùng `CompletableFuture<Approval> pending` để stub `ApprovalPort.check(...)`.
2. Dùng `ManualExecutor` để quan sát callback được xếp hàng.
3. Assert kết quả chưa hoàn thành trước khi gọi `pending.complete(APPROVED)`.
4. Sau khi future nguồn hoàn tất, assert callback đã được xếp hàng nhưng chưa gửi sự kiện.
5. Chạy `executor.runNext()` rồi assert kết quả `OrderDecision` và `verify(events).confirmed(...)`.
6. Viết thêm test `DENIED` và đặt `verifyNoInteractions(events)` **sau** khi future kết quả hoàn tất.

### Tình huống B — hai worker ghi kết quả

Một `BatchProcessor` nhận hai task chạy trên pool:

~~~java
ExecutorService pool = Executors.newFixedThreadPool(2);

// Chưa đủ:
// pool.submit(taskA);
// pool.submit(taskB);
// Thread.sleep(100);
// assertEquals(2, results.size());
~~~

**Yêu cầu:**

1. Tạo latch `ready(2)` và `start(1)`.
2. Mỗi task báo `ready.countDown()` rồi đợi `start.await(...)`.
3. Test đợi `ready.await(...)` có giới hạn, phát `start.countDown()` và lấy cả hai `Future` bằng `get(timeout, unit)`.
4. Chỉ assert kết quả sau khi cả hai future hoàn thành; giải phóng latch và shutdown pool trong `finally`.
5. Nếu hai task ghi chung `ArrayList` không synchronized, xác định rủi ro dữ liệu và chọn cấu trúc thread-safe hoặc thiết kế gom kết quả sau `get()`.

### Tình huống C — retry sau backoff

Một service phải retry **một lần** sau `250 ms` nếu remote tạm lỗi.

**Yêu cầu:**

1. Định nghĩa interface `DelayScheduler` hoặc dùng scheduler của mục 10.
2. Stub remote lần đầu thất bại, lần hai trả dữ liệu thành công (chọn `thenReturn(...)`/`thenAnswer(...)` phù hợp API).
3. Trước `advanceBy(249 ms)`, verify chưa có lần gọi retry.
4. Sau `advanceBy(1 ms)`, assert retry được thực thi và kết quả cuối đúng.
5. Giải thích vì sao `verify(mock, timeout(250).times(2))` không chứng minh **backoff logic được tính đúng**, và vì sao không nên chạy `Thread.sleep(250)` trong mọi test.

**Gợi ý:** Nếu dùng executor/scheduler giả, các kiểm tra “chưa gọi” phải gắn với trạng thái mà test **chủ động kiểm soát**. Với code bất đồng bộ thật, kiểm tra phủ định cần chờ điểm hoàn tất hoặc đảm bảo không còn task nào có thể phát tương tác sau thời điểm assertion.

## 17. Checklist trước khi chấp nhận một unit test async

- **Mục tiêu:** Test nhánh nghiệp vụ, callback pending, timeout hay race thật?
- **Cách biết hoàn tất:** API có trả `Future`/`CompletionStage` hoặc cung cấp latch/tín hiệu quan sát được?
- **Không sleep tùy ý:** Có thay `Thread.sleep` bằng completion signal hoặc điều khiển scheduler/executor?
- **Bounded wait:** Khi phải đợi thread thật, có giới hạn chờ để tránh treo vô hạn?
- **Cleanup:** Có release latch và shutdown executor trong `finally` hoặc lifecycle hook thích hợp?
- **SUT thật:** Có giữ logic cần kiểm tra thật, chỉ mock phụ thuộc ngoài?
- **Mock scope:** Mockito mock được inject đúng, stubbing đặt trong test cần dùng?
- **Verification:** Chỉ verify sau khi đúng phần workflow chịu trách nhiệm tương tác đã hoàn tất?
- **Negative assertions:** Có tránh kết luận “không bao giờ gửi” chỉ vì hiện tại chưa gửi?
- **Captor:** Có thu payload sau completion và chỉ assert thứ tự khi nghiệp vụ cam kết?
- **Fake executor:** Có nhớ test fake executor không chứng minh tính thread-safe của production?
- **Time source:** Fake clock/scheduler có thật sự được SUT sử dụng, thay vì chỉ tạo `Clock.fixed` để trang trí?
- **Visibility:** Có đồng bộ memory visibility bằng Future/latch/atomic/lock, không dựa vào sleep?
- **Test independence:** Không chia sẻ mock, executor hay pending tasks khiến test phụ thuộc thứ tự?
- **CI:** Nếu cần stress/integration test real concurrency, có phân loại riêng theo chi phí và rủi ro?

**Tài liệu tham khảo:** [Java 17 CompletableFuture](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html), [Java CountDownLatch](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html), [Java Future](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html), [JUnit Jupiter Assertions — timeout](https://junit.org/junit5/docs/current/user-guide/#writing-tests-assertions-timeouts) và [Mockito Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html). Đối chiếu API cụ thể với phiên bản JDK/JUnit/Mockito của dự án khi áp dụng.

**Ghi nhớ:** `Thread.sleep` chỉ làm **thread test chờ**, không cho biết worker đã hoàn tất hay dữ liệu đã được công bố. Dùng `CompletableFuture` pending để chủ động hoàn thành phụ thuộc, `ManualExecutor` để điều khiển callback, `CountDownLatch` và `Future.get(timeout)` cho các test thread thật, và fake scheduler cho timeout/backoff theo thời gian logic. **Đợi hoàn tất trước khi verify**, đặc biệt với các tương tác bị cấm. Khi chọn công cụ theo loại rủi ro, unit test Mockito vừa nhanh, đáng tin, dễ chẩn đoán, vừa ít vỡ khi refactor.

