# Kiểm thử tác vụ bất đồng bộ mà không chờ thời gian thực

## 1. Bài toán tổng hợp: async không có nghĩa test phải ngủ

Một service Java có thể gọi một API bất đồng bộ, xử lý kết quả trong `CompletableFuture`, lưu dữ liệu và phát sự kiện. Khi viết unit test với Mockito, một cách làm thiếu ổn định là **khởi động tác vụ rồi `Thread.sleep(500)`**, hy vọng worker đã hoàn tất trước khi gọi `verify(...)`.

~~~java
// Cách KHÔNG NÊN dùng làm chiến lược đồng bộ:
service.reserveAsync(command);
Thread.sleep(500);
verify(publisher).publish("ORD-1");
~~~

Nếu máy CI chạy chậm, 500 ms có thể không đủ; nếu máy chạy nhanh, test phải phí gần nửa giây. Đặc biệt, sleep **không chứng minh** tác vụ đã đến một bước nhất định. Nó chỉ trì hoãn **thread đang chạy test**.

Ta có thể thiết kế test mạnh hơn bằng cách **điều khiển sự kiện**, không chờ đồng hồ:

1. Tạo một `CompletableFuture` **chưa hoàn thành** rồi trả nó từ Mockito stub.
2. Cho service xây dựng pipeline async và xác minh các side effect **chưa xảy ra**.
3. Chủ động gọi `complete(...)` hoặc `completeExceptionally(...)` để chọn kết quả.
4. Dùng một `Executor` thủ công để **giữ task trong queue** rồi chạy đúng một bước bằng `runNext()`.
5. `assert` kết quả và `verify` tương tác sau một **điểm hoàn tất rõ ràng**.
6. Với tác vụ hẹn giờ, sử dụng **virtual time/fake scheduler**, không thực sự chờ 5 giây.

~~~text
JUnit test thread
   |
   +-- Arrange: gateway mock trả incomplete future
   |
   +-- service.reserveAsync(command)
   |      |
   |      +-- gateway.checkStockAsync(...) ---> Future PENDING
   |      |
   |      +-- thenApplyAsync(..., manualExecutor)
   |
   +-- assert result chưa xong; store/publisher chưa được gọi
   |
   +-- pending.complete(true) -----------------+
   |                                            |
   +-- ManualExecutor có 1 task được xếp hàng <-+
   |
   +-- manualExecutor.runNext()
   |      |
   |      +-- store.save(...)
   |      +-- publisher.publish(...)
   |      +-- result hoàn thành
   |
   +-- assert kết quả; verify đúng tương tác
~~~

Đây là bài **thực hành tổng hợp** thuộc module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**: dùng mock/stub/spy/fake đúng vai trò, kết hợp `ArgumentCaptor`, `verify`, `InOrder` và khả năng điều khiển completion để cô lập dependency, kiểm tra logic Java thật mà không tạo test dễ vỡ khi refactor.

**Mục tiêu:** viết một bộ test *deterministic* — đầu ra do kịch bản test quyết định, không phụ thuộc tốc độ CPU, lịch chạy thread, độ trễ mạng hoặc giờ thật của máy.

## 2. Phân biệt ba thứ thường bị gọi chung là “đợi”

| Nhu cầu | Cách thiếu ổn định | Cách phù hợp hơn |
| --- | --- | --- |
| Chọn **khi nào API ngoài trả kết quả** | Gọi server thật và đợi mạng. | Mock trả `CompletableFuture` chưa hoàn thành; test chủ động `complete`. |
| Chọn **khi nào continuation được chạy** | Phụ thuộc lịch chạy của thread pool. | Inject `Executor`; trong unit test dùng `ManualExecutor`. |
| Kiểm tra **retry sau 5 giây** | `Thread.sleep(5000)`. | Inject `Scheduler`; fake scheduler tiến thời gian ảo. |
| Kiểm tra callback thành công/thất bại | Chờ thư viện ngoài tự gọi callback. | Dùng `ArgumentCaptor` bắt callback rồi chủ động kích hoạt. |
| Đợi worker thật kết thúc trong integration test | Sleep một khoảng đoán trước. | `Future.get(timeout)`, `CompletableFuture.allOf(...)` hoặc latch đúng điểm đồng bộ. |
| Bảo đảm hai request xử lý theo một thứ tự | Đặt sleep khác nhau hoặc tin thứ tự submit. | Test chủ động điều khiển completion và executor; chỉ `InOrder` khi thứ tự được bảo đảm. |

**Lưu ý:** không có nghĩa `Future.get(...)` luôn sai. Nếu kiểm tra thread pool thật, nó là cách chờ completion có căn cứ và một timeout bảo vệ test. Trong bài unit test này, ta còn có thể **loại bỏ hẳn việc chờ thực** bằng cách điều khiển future và queue.

## 3. Thiết kế đối tượng thật và ranh giới test double

Ta xây dựng một nghiệp vụ **giữ hàng**:

- `StockGateway`: cổng bên ngoài, trả `CompletableFuture<Boolean>` cho câu hỏi còn đủ hàng không.
- `ReservationStore`: ghi reservation **chỉ khi đủ hàng**.
- `ReservationEvents`: phát sự kiện sau khi lưu thành công.
- `ReservationService`: **code production thật**, gọi gateway và xây dựng `thenApplyAsync(...)`.
- `Executor`: dependency dùng để chạy continuation, được truyền qua constructor.

Hợp đồng kịch bản:

| Điều kiện | Kết quả `CompletableFuture<Decision>` | Tương tác đáng kiểm tra |
| --- | --- | --- |
| Command rỗng, ID rỗng hoặc số lượng không dương | Kết thúc exceptionally với `IllegalArgumentException`. | Không gọi gateway/store/events. |
| Gateway chưa hoàn thành | Chưa có `Decision`. | Không ghi store, không phát event. |
| Gateway trả `false` | `Decision(id, false)`. | Không ghi store, không phát event. |
| Gateway trả `true` | `Decision(id, true)`. | Ghi reservation trước khi phát sự kiện. |
| Gateway hoàn thành exceptionally | Future kết quả thất bại. | Không ghi store, không phát event. |
| Ghi reservation ném exception | Future kết quả thất bại. | Không phát sự kiện thành công. |
| Phát event ném exception | Future kết quả thất bại. | Đã có lời gọi ghi reservation; không tự suy diễn transaction rollback. |
| Hai request độc lập hoàn thành đảo thứ tự | Mỗi future có kết quả của chính nó. | Không ép thứ tự theo thời điểm submit nếu nghiệp vụ không yêu cầu. |

### Vì sao inject executor?

~~~java
// Khó kiểm soát lịch chạy:
return stockGateway.checkStockAsync(id, quantity)
    .thenApplyAsync(this::handleStock);

// Dễ điều khiển và xác minh:
return stockGateway.checkStockAsync(id, quantity)
    .thenApplyAsync(this::handleStock, executor);
~~~

Ở bản đầu, continuation dùng một executor mặc định mà test không kiểm soát trực tiếp. Ở bản sau, ứng dụng có thể cung cấp executor thread pool thật, còn test cung cấp **fake executor có hàng đợi**. Đây là một *test seam* nhỏ: không làm sai logic nghiệp vụ và không buộc test chạm đến thread thật.

Tuy nhiên, **manual executor không chứng minh service thread-safe**. Nó kiểm tra nhánh logic và lịch xử lý khi các task được chạy theo thứ tự do test định đoạt. Những bất biến concurrency thật vẫn cần test riêng với nhiều worker và state thật.

## 4. Mẫu kiểm thử được chọn và các giới hạn

Trong file ví dụ:

- **Java 17**, **JUnit Jupiter 5**, **Mockito 5**.
- Dùng `@ExtendWith(MockitoExtension.class)` với `@Mock` và `@Captor`.
- Không khởi động Spring context, HTTP server, timer hay thread pool trong những test dùng manual executor.
- Không gọi `Thread.sleep`, `Future.get(timeout)` hay `Awaitility.await` để chờ thời gian thực trong ví dụ chính.
- `join()` **chỉ được gọi khi test đã chứng minh future hoàn tất**; nếu gọi `join()` lên future pending trong test thread, test có thể bị treo.
- Ngoại lệ ở pipeline được kiểm tra bằng `CompletionException.getCause()`.
- Các hành động save/publish được verify vừa đủ theo hợp đồng, không xác minh mọi chi tiết nội bộ.

### Khai báo dependency Maven tham khảo

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-junit-jupiter</artifactId>
        <version>5.15.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Đây là **bộ phiên bản được ghim cho ví dụ**, không phải khẳng định bản mới nhất. Dự án cần Surefire hoặc test runner hỗ trợ JUnit Jupiter. Không có dependency cho Awaitility vì ở đây **không cần polling/sleep**.

## 5. Hai test double điều khiển thời gian và tiến trình

### 5.1. `ManualExecutor`: scheduler của continuation, không tạo thread

~~~java
static final class ManualExecutor implements Executor {
    private final Deque<Runnable> queued = new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        queued.addLast(command);
    }

    int pendingTasks() {
        return queued.size();
    }

    void runNext() {
        if (queued.isEmpty()) {
            throw new AssertionError("Không có task cần chạy");
        }
        queued.removeFirst().run();
    }
}
~~~

Khi code gọi `executor.execute(runnable)`, fake executor **chỉ lưu runnable**, không chạy ngay. Test có thể assert `pendingTasks() == 1` trước khi gọi `runNext()`. Điểm quan trọng không phải thao tác “chạy thật nhanh”, mà là test **có quyền chọn chính xác lúc continuation được thực thi**.

Vì ví dụ không tạo worker thật, `ArrayDeque` là đủ: tất cả thao tác trên manual executor diễn ra ở **JUnit test thread**. Nếu dùng cùng executor giả ở nhiều thread, phải bảo vệ queue hoặc chọn cấu trúc thread-safe; không tự suy diễn nó an toàn cho production.

### 5.2. `VirtualScheduler`: đi qua năm giây mà không chờ

Đối với retry hoặc timeout, ta cần điều khiển **thời gian logic**. Một `VirtualScheduler` có thể giữ các task theo thời điểm đến hạn:

~~~text
Virtual now = 0 ms
   |
   +-- schedule(retry, +5000 ms) --> chưa gọi retry
   |
   +-- advanceBy(4999) ---------> vẫn chưa gọi retry
   |
   +-- advanceBy(1) ------------> chạy retry ngay trong test
                                     |
                                     v
                                   result hoàn thành
~~~

Khác với `Thread.sleep(5000)`, thao tác tiến thời gian ảo không bắt test **đợi năm giây thực tế**. Test chứng minh rằng retry **không được kích hoạt trước mốc hạn** và **được kích hoạt tại mốc hạn**, với điều kiện logic của fake scheduler được viết đúng.

Chúng ta sẽ đặt cả hai test double trong cùng một file JUnit tự chứa để có thể theo dõi toàn bộ luồng thực thi.

## 6. Ví dụ hoàn chỉnh: service, adapter callback, fake executor và scheduler

Tạo `src/test/java/demo/AsyncTaskWithoutSleepingTest.java`. Bên trong là một số class/record nhỏ để người học không phải chạy dịch vụ ngoài hay đọc file khác.

~~~java
package demo;

import java.util.ArrayDeque;
import java.util.Comparator;
import java.util.Deque;
import java.util.PriorityQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.function.BiConsumer;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class AsyncTaskWithoutSleepingTest {

    record Command(String id, int quantity) {}
    record Decision(String id, boolean accepted) {}

    interface StockGateway {
        CompletableFuture<Boolean> checkStockAsync(
            String id, int quantity);
    }

    interface ReservationStore {
        void save(String id, int quantity);
    }

    interface ReservationEvents {
        void publish(String id);
    }

    static final class ReservationService {
        private final StockGateway stock;
        private final ReservationStore store;
        private final ReservationEvents events;
        private final Executor executor;

        ReservationService(
                StockGateway stock,
                ReservationStore store,
                ReservationEvents events,
                Executor executor) {
            this.stock = stock;
            this.store = store;
            this.events = events;
            this.executor = executor;
        }

        CompletableFuture<Decision> submit(Command command) {
            if (command == null
                    || command.id() == null
                    || command.id().isBlank()
                    || command.quantity() <= 0) {
                return CompletableFuture.failedFuture(
                    new IllegalArgumentException(
                        "Yêu cầu giữ hàng không hợp lệ"));
            }

            CompletableFuture<Boolean> stockReply =
                stock.checkStockAsync(
                    command.id(), command.quantity());

            return stockReply.thenApplyAsync(available -> {
                if (!available) {
                    return new Decision(command.id(), false);
                }

                // Lưu thành công rồi mới được phát event.
                store.save(command.id(), command.quantity());
                events.publish(command.id());
                return new Decision(command.id(), true);
            }, executor);
        }
    }

    // Không tạo thread, chỉ giữ các Runnable để test tự chạy.
    static final class ManualExecutor implements Executor {
        private final Deque<Runnable> queued =
            new ArrayDeque<>();

        @Override
        public void execute(Runnable command) {
            queued.addLast(command);
        }

        int pendingTasks() {
            return queued.size();
        }

        void runNext() {
            if (queued.isEmpty()) {
                throw new AssertionError("Không có task để chạy");
            }
            queued.removeFirst().run();
        }

        void runAll() {
            while (!queued.isEmpty()) {
                runNext();
            }
        }
    }

    // Cổng callback của thư viện legacy.
    interface CallbackStockPort {
        void check(
            String id,
            int quantity,
            BiConsumer<Boolean, Throwable> callback);
    }

    // Adapter chuyển callback thành CompletableFuture.
    static final class CallbackStockAdapter
            implements StockGateway {
        private final CallbackStockPort port;

        CallbackStockAdapter(CallbackStockPort port) {
            this.port = port;
        }

        @Override
        public CompletableFuture<Boolean> checkStockAsync(
                String id, int quantity) {
            CompletableFuture<Boolean> result =
                new CompletableFuture<>();

            port.check(id, quantity, (available, failure) -> {
                if (failure != null) {
                    result.completeExceptionally(failure);
                } else if (available == null) {
                    result.completeExceptionally(
                        new IllegalStateException(
                            "Callback không trả trạng thái"));
                } else {
                    result.complete(available);
                }
            });
            return result;
        }
    }

    interface DelayedScheduler {
        void schedule(Runnable task, long delayMillis);
    }

    // Thời gian ảo: task chạy khi test tự advanceBy(...).
    static final class VirtualScheduler
            implements DelayedScheduler {
        private record TimedTask(
            long dueMillis,
            long order,
            Runnable task) {}

        private final PriorityQueue<TimedTask> tasks =
            new PriorityQueue<>(
                Comparator.comparingLong(TimedTask::dueMillis)
                    .thenComparingLong(TimedTask::order));
        private long nowMillis;
        private long nextOrder;

        @Override
        public void schedule(Runnable task, long delayMillis) {
            if (delayMillis < 0L) {
                throw new IllegalArgumentException(
                    "Thời gian chờ không hợp lệ");
            }
            tasks.add(new TimedTask(
                nowMillis + delayMillis,
                nextOrder++,
                task));
        }

        long nowMillis() {
            return nowMillis;
        }

        int pendingTasks() {
            return tasks.size();
        }

        void advanceBy(long millis) {
            if (millis < 0L) {
                throw new IllegalArgumentException(
                    "Không thể quay ngược thời gian");
            }
            long target = nowMillis + millis;
            while (!tasks.isEmpty()
                    && tasks.peek().dueMillis() <= target) {
                TimedTask item = tasks.remove();
                nowMillis = item.dueMillis();
                item.task().run();
            }
            nowMillis = target;
        }
    }

    interface RetryStockPort {
        boolean check(String sku);
    }

    static final class TemporaryStockFailure
            extends RuntimeException {
        TemporaryStockFailure(String message) {
            super(message);
        }
    }

    // Chỉ retry MỘT lần, sau đúng 5000 ms thời gian ảo.
    static final class RetryOnceService {
        private final RetryStockPort port;
        private final DelayedScheduler scheduler;

        RetryOnceService(
                RetryStockPort port,
                DelayedScheduler scheduler) {
            this.port = port;
            this.scheduler = scheduler;
        }

        CompletableFuture<Boolean> check(String sku) {
            CompletableFuture<Boolean> result =
                new CompletableFuture<>();
            try {
                result.complete(port.check(sku));
            } catch (TemporaryStockFailure transientFailure) {
                scheduler.schedule(() -> {
                    try {
                        result.complete(port.check(sku));
                    } catch (RuntimeException secondFailure) {
                        result.completeExceptionally(secondFailure);
                    }
                }, 5_000L);
            } catch (RuntimeException firstFailure) {
                result.completeExceptionally(firstFailure);
            }
            return result;
        }
    }

    @Mock
    StockGateway stock;

    @Mock
    ReservationStore store;

    @Mock
    ReservationEvents events;

    @Mock
    CallbackStockPort callbacks;

    @Captor
    ArgumentCaptor<BiConsumer<Boolean, Throwable>>
        capturedCallback;

    private ManualExecutor executor;
    private ReservationService service;

    @BeforeEach
    void setUp() {
        executor = new ManualExecutor();
        service =
            new ReservationService(stock, store, events, executor);
    }

    @Test
    void submit_whenStockReplyIsPending_hasNoSideEffects() {
        CompletableFuture<Boolean> pending =
            new CompletableFuture<>();
        when(stock.checkStockAsync("ORD-1", 2))
            .thenReturn(pending);

        CompletableFuture<Decision> result =
            service.submit(new Command("ORD-1", 2));

        assertFalse(result.isDone());
        assertEquals(0, executor.pendingTasks());
        verify(stock).checkStockAsync("ORD-1", 2);
        verifyNoInteractions(store, events);

        // Không join(): result vẫn chưa hoàn thành.
    }

    @Test
    void submit_whenStockIsAvailable_waitsForManualExecutor() {
        CompletableFuture<Boolean> pending =
            new CompletableFuture<>();
        when(stock.checkStockAsync("ORD-2", 1))
            .thenReturn(pending);

        CompletableFuture<Decision> result =
            service.submit(new Command("ORD-2", 1));

        assertTrue(pending.complete(true));
        assertFalse(result.isDone());
        assertEquals(1, executor.pendingTasks());
        verifyNoInteractions(store, events);

        executor.runNext();

        assertTrue(result.isDone());
        assertEquals(
            new Decision("ORD-2", true), result.join());
        assertEquals(0, executor.pendingTasks());

        InOrder effects = inOrder(store, events);
        effects.verify(store).save("ORD-2", 1);
        effects.verify(events).publish("ORD-2");
    }

    @Test
    void submit_whenStockIsUnavailable_returnsRejectedWithoutWriting() {
        CompletableFuture<Boolean> pending =
            new CompletableFuture<>();
        when(stock.checkStockAsync("ORD-3", 3))
            .thenReturn(pending);

        CompletableFuture<Decision> result =
            service.submit(new Command("ORD-3", 3));

        pending.complete(false);
        assertEquals(1, executor.pendingTasks());
        executor.runNext();

        assertEquals(
            new Decision("ORD-3", false), result.join());
        verifyNoInteractions(store, events);
    }

    @Test
    void submit_whenGatewayFails_completesExceptionallyWithoutWriting() {
        CompletableFuture<Boolean> pending =
            new CompletableFuture<>();
        when(stock.checkStockAsync("ORD-4", 1))
            .thenReturn(pending);
        CompletableFuture<Decision> result =
            service.submit(new Command("ORD-4", 1));

        IllegalStateException failure =
            new IllegalStateException("gateway offline");
        assertTrue(pending.completeExceptionally(failure));

        assertTrue(result.isCompletedExceptionally());
        assertEquals(0, executor.pendingTasks());
        CompletionException actual = assertThrows(
            CompletionException.class, result::join);
        assertSame(failure, actual.getCause());
        verifyNoInteractions(store, events);
    }

    @Test
    void submit_whenStoreThrows_doesNotPublishSuccess() {
        CompletableFuture<Boolean> pending =
            new CompletableFuture<>();
        when(stock.checkStockAsync("ORD-5", 2))
            .thenReturn(pending);
        IllegalStateException failure =
            new IllegalStateException("store failed");
        doThrow(failure).when(store).save("ORD-5", 2);

        CompletableFuture<Decision> result =
            service.submit(new Command("ORD-5", 2));

        pending.complete(true);
        executor.runNext();

        CompletionException actual = assertThrows(
            CompletionException.class, result::join);
        assertSame(failure, actual.getCause());
        verify(store).save("ORD-5", 2);
        verifyNoInteractions(events);
    }

    @Test
    void submit_whenPublishThrows_doesNotPretendSuccess() {
        CompletableFuture<Boolean> pending =
            new CompletableFuture<>();
        when(stock.checkStockAsync("ORD-6", 1))
            .thenReturn(pending);
        IllegalStateException failure =
            new IllegalStateException("publish failed");
        doThrow(failure).when(events).publish("ORD-6");

        CompletableFuture<Decision> result =
            service.submit(new Command("ORD-6", 1));

        pending.complete(true);
        executor.runNext();

        CompletionException actual = assertThrows(
            CompletionException.class, result::join);
        assertSame(failure, actual.getCause());
        verify(store).save("ORD-6", 1);
        verify(events).publish("ORD-6");
        // Mockito không chứng minh thao tác store đã rollback.
    }

    @Test
    void submit_whenBCompletesFirst_canProcessBThenA() {
        CompletableFuture<Boolean> replyA =
            new CompletableFuture<>();
        CompletableFuture<Boolean> replyB =
            new CompletableFuture<>();
        when(stock.checkStockAsync("A", 1))
            .thenReturn(replyA);
        when(stock.checkStockAsync("B", 1))
            .thenReturn(replyB);

        CompletableFuture<Decision> resultA =
            service.submit(new Command("A", 1));
        CompletableFuture<Decision> resultB =
            service.submit(new Command("B", 1));

        replyB.complete(true);
        assertEquals(1, executor.pendingTasks());
        executor.runNext();
        assertEquals(new Decision("B", true), resultB.join());
        assertFalse(resultA.isDone());

        replyA.complete(true);
        executor.runNext();
        assertEquals(new Decision("A", true), resultA.join());

        // Thứ tự này do test điều khiển; không phải
        // một giả định về thread scheduler của production.
        InOrder emitted = inOrder(events);
        emitted.verify(events).publish("B");
        emitted.verify(events).publish("A");
    }

    @Test
    void submit_whenSourceCompletesTwice_runsContinuationOnce() {
        CompletableFuture<Boolean> pending =
            new CompletableFuture<>();
        when(stock.checkStockAsync("ORD-7", 1))
            .thenReturn(pending);

        CompletableFuture<Decision> result =
            service.submit(new Command("ORD-7", 1));

        assertTrue(pending.complete(true));
        assertFalse(pending.complete(false));
        assertEquals(1, executor.pendingTasks());

        executor.runAll();
        assertEquals(
            new Decision("ORD-7", true), result.join());
        verify(store, times(1)).save("ORD-7", 1);
        verify(events, times(1)).publish("ORD-7");
    }

    @Test
    void submit_whenGatewayAlreadyCompleted_stillQueuesWork() {
        when(stock.checkStockAsync("ORD-8", 1))
            .thenReturn(CompletableFuture.completedFuture(true));

        CompletableFuture<Decision> result =
            service.submit(new Command("ORD-8", 1));

        assertEquals(1, executor.pendingTasks());
        assertFalse(result.isDone());
        verifyNoInteractions(store, events);

        executor.runNext();
        assertEquals(
            new Decision("ORD-8", true), result.join());
        verify(store).save("ORD-8", 1);
        verify(events).publish("ORD-8");
    }

    @Test
    void submit_whenCommandIdIsBlank_failsWithoutCallingPorts() {
        CompletableFuture<Decision> result =
            service.submit(new Command(" ", 1));

        CompletionException failure = assertThrows(
            CompletionException.class, result::join);
        assertInstanceOf(
            IllegalArgumentException.class,
            failure.getCause());
        verifyNoInteractions(stock, store, events);
        assertEquals(0, executor.pendingTasks());
    }

    @Test
    void submit_whenQuantityIsZero_failsWithoutCallingPorts() {
        CompletableFuture<Decision> result =
            service.submit(new Command("ORD-9", 0));

        CompletionException failure = assertThrows(
            CompletionException.class, result::join);
        assertInstanceOf(
            IllegalArgumentException.class,
            failure.getCause());
        verifyNoInteractions(stock, store, events);
    }

    @Test
    void submit_whenCallbackSaysAvailable_publishesAfterManualStep() {
        ReservationService callbackService =
            new ReservationService(
                new CallbackStockAdapter(callbacks),
                store, events, executor);

        CompletableFuture<Decision> result =
            callbackService.submit(new Command("CALLBACK", 2));

        verify(callbacks).check(
            eq("CALLBACK"), eq(2),
            capturedCallback.capture());

        assertFalse(result.isDone());
        assertEquals(0, executor.pendingTasks());

        // Test chủ động gọi callback do thư viện ngoài
        // lẽ ra sẽ kích hoạt ở một thời điểm bất định.
        capturedCallback.getValue().accept(true, null);

        assertEquals(1, executor.pendingTasks());
        executor.runNext();

        assertEquals(
            new Decision("CALLBACK", true), result.join());
        verify(store).save("CALLBACK", 2);
        verify(events).publish("CALLBACK");
    }

    @Test
    void submit_whenCallbackSignalsFailure_propagatesError() {
        ReservationService callbackService =
            new ReservationService(
                new CallbackStockAdapter(callbacks),
                store, events, executor);

        CompletableFuture<Decision> result =
            callbackService.submit(new Command("CALLBACK-ERR", 1));

        verify(callbacks).check(
            eq("CALLBACK-ERR"), eq(1),
            capturedCallback.capture());

        IllegalStateException failure =
            new IllegalStateException("callback rejected");
        capturedCallback.getValue()
            .accept(null, failure);

        CompletionException actual = assertThrows(
            CompletionException.class, result::join);
        assertSame(failure, actual.getCause());
        assertEquals(0, executor.pendingTasks());
        verifyNoInteractions(store, events);
    }

    @Test
    void retry_whenFirstAttemptFails_waitsForFiveSecondsVirtualTime() {
        RetryStockPort retryPort = mock(RetryStockPort.class);
        VirtualScheduler clock = new VirtualScheduler();
        RetryOnceService retryService =
            new RetryOnceService(retryPort, clock);

        when(retryPort.check("SKU-RETRY"))
            .thenThrow(new TemporaryStockFailure("temporarily offline"))
            .thenReturn(true);

        CompletableFuture<Boolean> result =
            retryService.check("SKU-RETRY");

        assertFalse(result.isDone());
        assertEquals(1, clock.pendingTasks());
        verify(retryPort, times(1)).check("SKU-RETRY");

        clock.advanceBy(4_999L);
        assertFalse(result.isDone());
        assertEquals(4_999L, clock.nowMillis());
        verify(retryPort, times(1)).check("SKU-RETRY");

        clock.advanceBy(1L);
        assertEquals(5_000L, clock.nowMillis());
        assertTrue(result.isDone());
        assertTrue(result.join());
        verify(retryPort, times(2)).check("SKU-RETRY");
        assertEquals(0, clock.pendingTasks());
    }

    @Test
    void retry_whenSecondAttemptFails_propagatesFinalFailure() {
        RetryStockPort retryPort = mock(RetryStockPort.class);
        VirtualScheduler clock = new VirtualScheduler();
        RetryOnceService retryService =
            new RetryOnceService(retryPort, clock);
        IllegalStateException finalFailure =
            new IllegalStateException("second attempt failed");

        when(retryPort.check("SKU-FAIL"))
            .thenThrow(new TemporaryStockFailure("retryable"))
            .thenThrow(finalFailure);

        CompletableFuture<Boolean> result =
            retryService.check("SKU-FAIL");

        assertFalse(result.isDone());
        clock.advanceBy(5_000L);
        CompletionException actual = assertThrows(
            CompletionException.class, result::join);
        assertSame(finalFailure, actual.getCause());
        verify(retryPort, times(2)).check("SKU-FAIL");
    }
}
~~~

Đây là **một file test tự chứa có 15 phương thức `@Test`**, trong đó:

- 11 test kiểm tra chính `ReservationService` với future và manual executor (bao gồm validation, success, rejection, error, order và duplicate completion).
- 2 test dùng `@Captor` điều khiển callback bằng tay.
- 2 test dùng `VirtualScheduler` để kiểm tra retry không chờ thời gian thực.

Không sử dụng network, database hoặc thời gian thực. Tất cả state và executor giả đều được tạo theo vòng đời từng test; `MockitoExtension` cung cấp mock/captor mới cho từng lượt chạy.

Chạy trong một dự án Maven đã có Surefire/JUnit Platform tương thích:

~~~powershell
mvn -Dtest=AsyncTaskWithoutSleepingTest test
~~~

Kết quả **dự kiến** là `15 tests, 0 failures, 0 errors` với môi trường tương thích. Đây là dự kiến theo mã minh họa, **không phải kết quả thực thi Maven** trong khi biên soạn bài.

## 7. Phân tích trình tự: một future, hai thời điểm hoàn tất

Xét test `submit_whenStockIsAvailable_waitsForManualExecutor`. Có **hai điểm điều khiển** khác nhau:

1. Future của gateway được hoàn thành bằng `pending.complete(true)`.
2. Continuation của service được chạy khi test gọi `executor.runNext()`.

~~~text
Thời điểm        Gateway Future   Queue       Service Future   Store/Event
------------------------------------------------------------------------
Vừa submit       PENDING          0 task      PENDING          Chưa gọi
complete(true)   SUCCESS          1 task      PENDING          Chưa gọi
runNext()        SUCCESS          0 task      SUCCESS          Đã gọi
~~~

Vì service sử dụng `thenApplyAsync(..., executor)`, việc gateway hoàn tất **không đồng nghĩa** bước xử lý của service đã được thực thi. Future đầu tiên cung cấp dữ liệu; manual executor nắm quyền chạy continuation.

~~~java
assertTrue(pending.complete(true));
assertFalse(result.isDone());
assertEquals(1, executor.pendingTasks());
verifyNoInteractions(store, events);

executor.runNext();

assertTrue(result.isDone());
assertEquals(new Decision("ORD-2", true), result.join());
~~~

Đoạn code có hai điểm mạnh:

- **Không đoán lịch chạy**: trước khi `runNext()`, continuation không thể gọi store/events vì fake executor chỉ xếp task vào queue.
- **Không block test thread**: sau `runNext()`, future của service đã hoàn thành, lúc này `join()` chỉ đọc kết quả.

Nếu dùng `thenApply(...)` thay cho `thenApplyAsync(..., executor)`, continuation có thể chạy ngay trong thread gọi `complete(...)` hoặc thread đã hoàn tất nguồn, tùy trạng thái và đường thực thi. Khi ấy test **không còn có quyền trì hoãn continuation bằng queue này**. Chọn API async và seam Executor phải xuất phát từ thiết kế service, không chỉ nhằm làm test có thêm thao tác.

### Lưu ý về `isDone()` và `isCompletedExceptionally()`

- `isDone() == false`: future chưa hoàn tất, **chưa an toàn để gọi `join()`** nếu không có tác nhân khác chắc chắn làm nó hoàn thành.
- `isDone() == true`: future hoàn tất bình thường, exceptionally hoặc cancellation.
- `isCompletedExceptionally() == true`: có failure/cancellation, cần kiểm tra exception khi đọc kết quả.
- `complete(value)` trả `true` khi lần gọi này chuyển future sang trạng thái hoàn thành; trả `false` nếu future đã hoàn thành từ trước.

Do đó, không dùng `assertTrue(result.isDone())` như phép kiểm tra duy nhất cho nhánh thành công. Cần đọc kết quả hoặc kiểm tra nguyên nhân lỗi:

~~~java
assertTrue(result.isDone());
assertEquals(new Decision("ORD-2", true), result.join());
~~~

Với failure:

~~~java
assertTrue(result.isCompletedExceptionally());
CompletionException error = assertThrows(
    CompletionException.class, result::join);
assertInstanceOf(
    IllegalStateException.class, error.getCause());
~~~

Trong Java, `CompletableFuture.join()` ném `CompletionException` khi tác vụ thất bại theo cách thông thường; `get()` thường bọc lỗi trong `ExecutionException`. Hai cách đọc có kiểu exception khác nhau; đừng viết assertion dựa trên kiểu bọc mà không xem API đang dùng.

## 8. Test nhánh thất bại không được tạo sự kiện thành công

Các test bất đồng bộ có thể vô tình chỉ xác minh **đã gọi gateway**, nhưng không phát hiện **phần tiếp theo chạy sai**. Hãy kiểm tra nhánh theo hợp đồng:

| Nguồn thất bại | Service future | Có continuation xử lý tồn kho? | Side effect hợp lệ |
| --- | --- | --- | --- |
| Input command không hợp lệ | Failed future ngay từ đầu. | Không được tạo. | Không gọi dependency nào. |
| Gateway future `completeExceptionally(...)` | Failed future. | Hàm `thenApplyAsync` không chạy vì nguồn thất bại. | Không lưu, không phát event. |
| Gateway trả `false` | Future thành công với `Decision(false)` sau khi chạy continuation. | Có, nhưng đi nhánh từ chối. | Không lưu, không phát event. |
| `store.save(...)` ném lỗi | Failed future khi continuation chạy. | Đã vào continuation nhưng dừng trước phát event. | Chỉ quan sát lời gọi save thất bại. |
| `events.publish(...)` ném lỗi | Failed future khi continuation chạy. | Đã qua bước lưu. | Save đã được gọi; trạng thái thực tế ngoài mock chưa được chứng minh. |

Với gateway thất bại, test phải **không gọi** `executor.runNext()` nếu `pending.completeExceptionally(...)` không xếp continuation bình thường:

~~~java
pending.completeExceptionally(
    new IllegalStateException("gateway offline"));

assertTrue(result.isCompletedExceptionally());
assertEquals(0, executor.pendingTasks());
verifyNoInteractions(store, events);
~~~

Việc chỉ ra queue bằng 0 ở đây là kết quả của cách dùng `thenApplyAsync` trong service mẫu. Nếu code dùng `handleAsync(...)` hoặc `exceptionallyAsync(...)` để xử lý lỗi, chính nhánh failure **có thể tạo thêm task**. Không sao chép kỳ vọng queue==0 vào mọi pipeline bất đồng bộ mà chưa đọc đúng API stage.

### Không nhầm lỗi publish với rollback

Ở kịch bản `submit_whenPublishThrows_doesNotPretendSuccess`, test xác minh:

~~~java
verify(store).save("ORD-6", 1);
verify(events).publish("ORD-6");
~~~

Và result kết thúc exceptionally. Đây **không phải bằng chứng giao dịch thật đã rollback**. Một repository mock không ghi database; một publisher mock không gửi message broker. Để kiểm thử ranh giới transaction/outbox và khả năng phục hồi khi publish lỗi, cần test tích hợp hoặc thiết kế nghiệp vụ phù hợp.

## 9. Điều khiển hai yêu cầu hoàn tất đảo thứ tự

Giả sử service nhận request A trước B. Nếu cả hai dùng gateway bất đồng bộ, kết quả **có thể hoàn thành theo thứ tự khác với thứ tự submit**:

~~~text
submit(A) -> FutureA đang đợi
submit(B) -> FutureB đang đợi

complete(B, true) -> enqueue(B)
runNext()         -> save(B), publish(B), resultB DONE

complete(A, true) -> enqueue(A)
runNext()         -> save(A), publish(A), resultA DONE
~~~

Kịch bản này không dùng `Thread.sleep(50)` cho B và `Thread.sleep(100)` cho A. Test **chủ động tạo thứ tự bằng hai future** và những bước chạy manual executor.

Vì vậy, trong phạm vi test đó:

~~~java
InOrder emitted = inOrder(events);
emitted.verify(events).publish("B");
emitted.verify(events).publish("A");
~~~

là phép verify có cơ sở. Nhưng **không được suy ra production luôn phát B trước A**: đó là một interleaving mà test lựa chọn, không phải ràng buộc scheduler. Nếu nghiệp vụ chỉ yêu cầu **mỗi request phát event tương ứng**, kiểm tra tập kết quả hoặc tương tác của từng ID, không ép một thứ tự toàn cục.

### Phân biệt các loại thứ tự

| Thứ tự | Có được bảo đảm trong ví dụ không? | Lý do |
| --- | --- | --- |
| `store.save(id)` trước `events.publish(id)` cho **cùng một request thành công** | Có. | Service gọi tuần tự hai lệnh trong continuation. |
| A luôn hoàn thành trước B vì submit A trước B | Không. | Gateway/worker có thể hoàn thành bất kỳ thứ tự nào. |
| B được publish trước A trong test `submit_whenBCompletesFirst...` | Có trong **kịch bản được điều khiển**. | Test chạy xong continuation B trước khi complete A. |
| `ArgumentCaptor.getAllValues()` luôn theo thứ tự submit | Không nên giả định. | Nó theo invocation Mockito ghi nhận, không tự phản ánh order theo nghiệp vụ. |
| Hai event độc lập có thứ tự xác định khi dùng thread pool nhiều worker | Không, nếu không có ràng buộc bổ sung. | Không có cơ chế áp đặt happens-before giữa các task. |

## 10. Bắt và kích hoạt callback bằng `ArgumentCaptor`

Nhiều thư viện legacy không trả `CompletableFuture` mà nhận callback:

~~~java
interface CallbackStockPort {
    void check(
        String id,
        int quantity,
        BiConsumer<Boolean, Throwable> callback);
}
~~~

Nếu callback bị thư viện ngoài quyết định thời điểm, test có thể trở nên khó điều phối. Thay vì phụ thuộc một callback chạy từ network thật, Mockito bắt **đối tượng callback được service/adapter truyền vào**:

~~~java
verify(callbacks).check(
    eq("CALLBACK"),
    eq(2),
    capturedCallback.capture());

assertFalse(result.isDone());
capturedCallback.getValue().accept(true, null);

assertEquals(1, executor.pendingTasks());
executor.runNext();
assertEquals(
    new Decision("CALLBACK", true), result.join());
~~~

Ở đây:

1. `CallbackStockAdapter` tạo future và truyền callback đến mock `CallbackStockPort`.
2. Vì mock method không có behavior thật, callback **chưa được gọi** khi `check(...)` trả về.
3. `ArgumentCaptor` bắt callback và cho test tự chọn lúc phát tín hiệu.
4. Callback thành công `accept(true, null)` làm gateway future hoàn tất.
5. `ManualExecutor` tiếp tục giữ bước xử lý cho tới khi `runNext()`.

Đây là cách kết hợp **test double**, **captor** và **future** mà không cần lập trình thread mô phỏng network.

### Trường hợp callback báo lỗi

~~~java
IllegalStateException failure =
    new IllegalStateException("callback rejected");
capturedCallback.getValue().accept(null, failure);

CompletionException actual = assertThrows(
    CompletionException.class, result::join);
assertSame(failure, actual.getCause());
verifyNoInteractions(store, events);
~~~

Adapter trong ví dụ có kiểm tra `available == null` khi callback không báo lỗi, tránh tự động đưa `null` vào một pipeline đang giả định có `Boolean`. Việc bảo vệ hợp đồng callback thuộc về **adapter thật**, không phải “trí thông minh” của mock.

### Khi nào cần `doAnswer(...)`?

Nếu muốn mock chủ động gọi callback **ngay khi service gọi dependency**, Mockito có thể dùng:

~~~java
doAnswer(invocation -> {
    BiConsumer<Boolean, Throwable> callback =
        invocation.getArgument(2);
    callback.accept(true, null);
    return null;
}).when(callbacks).check(
    eq("CALLBACK"), eq(2), any());
~~~

Đoạn rút gọn này cần biến `callbacks` và import `BiConsumer` tương ứng. Nó phù hợp khi muốn mô phỏng callback đồng bộ/tức thời. Tuy nhiên, **captor** hữu ích hơn khi mục tiêu là xác minh trạng thái **trước** callback, kích hoạt sau một assertion, hoặc đảo thứ tự callback giữa nhiều yêu cầu.

**Không gọi callback hai lần trừ khi đang kiểm tra rõ ràng cách adapter xử lý duplicate signal**. Trong mã ví dụ, `CompletableFuture.complete(...)` chỉ thắng một lần, nhưng điều đó không tự làm mọi side effect của callback thứ hai trở nên vô hại nếu callback còn thực hiện các thao tác khác.

## 11. Từ `ManualExecutor` đến virtual time: kiểm thử retry

Đối với tác vụ hẹn giờ, chỉ có incomplete future là chưa đủ nếu service dùng `ScheduledExecutorService.schedule(...)` hoặc một thư viện retry. Test cần kiểm soát **thời điểm task đến hạn**.

Trong `RetryOnceService`, khi lần kiểm tra đầu tiên ném `TemporaryStockFailure`, service xếp một task chạy **sau 5.000 ms logic**:

~~~java
when(retryPort.check("SKU-RETRY"))
    .thenThrow(new TemporaryStockFailure("temporarily offline"))
    .thenReturn(true);

CompletableFuture<Boolean> result =
    retryService.check("SKU-RETRY");
~~~

Tại đây lần gọi thứ nhất đã xảy ra, còn lần gọi thứ hai chưa đến hạn. Test di chuyển đồng hồ giả:

~~~java
clock.advanceBy(4_999L);

assertFalse(result.isDone());
verify(retryPort, times(1)).check("SKU-RETRY");

clock.advanceBy(1L);

assertTrue(result.join());
verify(retryPort, times(2)).check("SKU-RETRY");
~~~

Điều đã được chứng minh:

- **Trước hạn:** 4.999 ms thời gian ảo, chỉ có một lời gọi đến port.
- **Đúng hạn:** thêm 1 ms thời gian ảo, task retry được thực thi.
- **Kết quả:** retry trả true và future hoàn thành.
- **Không chờ thực:** cả hai phép tiến thời gian là lời gọi method đồng bộ trong test.

### Giải thích hàng đợi ưu tiên

`VirtualScheduler` giữ `TimedTask(dueMillis, order, task)`. Khi `advanceBy(delta)`:

1. Tính mốc thời gian đích `target = nowMillis + delta`.
2. Chọn task có `dueMillis <= target` theo thứ tự hạn gần nhất.
3. Đặt thời gian hiện tại bằng hạn của task trước khi chạy task, để một task có thể lập lịch thêm công việc khác.
4. Khi các task đến hạn đã được chạy, cập nhật thời gian hiện tại thành `target`.

Thuộc tính `order` giúp hai task cùng deadline được xử lý theo thứ tự ghi nhận, không phụ thuộc hành vi ngẫu nhiên của priority queue.

**Giới hạn của fake scheduler ở bài học:** nó không mô phỏng cancellation phức tạp, scheduler đa luồng, clock jump, overflow ở giá trị `long` cực lớn, fairness hoặc việc task chạy quá lâu. Nếu yêu cầu kiểm tra timeout/retry của một framework đã có scheduler ảo riêng, nên dùng **test scheduler được chính framework hỗ trợ** thay vì tự viết một fake có semantics khác production.

### Cố định “5 giây” có làm test giòn không?

Không nhất thiết. Nếu **hợp đồng** quy định retry sau 5 giây, kiểm tra hạn là hợp lý. Nếu 5 giây chỉ là cấu hình có thể thay đổi, cách tốt hơn là inject `Duration retryDelay`:

~~~java
RetryOnceService(
    RetryStockPort port,
    DelayedScheduler scheduler,
    Duration retryDelay) {
    // Lưu retryDelay và sử dụng khi schedule(...).
}
~~~

Đây là **đề xuất refactor**, không phải constructor trong file mẫu. Khi triển khai thực tế, test kiểm tra thời điểm theo giá trị cấu hình, thay vì khóa logic vào constant không thuộc yêu cầu nghiệp vụ.

## 12. Khi nào vẫn nên dùng thread thật và timeout?

Đôi khi mục tiêu không chỉ là nhánh logic, mà là **tích hợp thật với executor, thread-safety hoặc deadlock**. Khi ấy một fake executor chạy tất cả task trên JUnit thread **không đủ sức chứng minh**:

- Các worker có thể chạy đồng thời mà không làm mất dữ liệu.
- Callback thật được gọi trên thread nào.
- `ThreadLocal`, transaction context hay MDC được truyền đúng không.
- Một executor bị quá tải có xử lý rejection hợp đồng hay không.
- Scheduler thật, cancellation và interrupt có hành xử phù hợp không.

Với mục tiêu đó, dùng integration/concurrency test riêng với executor thật:

~~~java
ExecutorService pool = Executors.newFixedThreadPool(2);

try {
    CompletableFuture<Decision> first =
        serviceWithRealExecutor.submit(
            new Command("ORD-A", 1));
    CompletableFuture<Decision> second =
        serviceWithRealExecutor.submit(
            new Command("ORD-B", 1));

    CompletableFuture.allOf(first, second)
        .get(10, TimeUnit.SECONDS);

    assertTrue(first.join().accepted());
    assertTrue(second.join().accepted());
} finally {
    pool.shutdownNow();
    pool.awaitTermination(5, TimeUnit.SECONDS);
}
~~~

Đây là **phác thảo**, cần service được inject `pool` và gateway stub trả kết quả phù hợp; không phải một `@Test` tự chứa ngoài file ví dụ. `get(timeout)` ở đây là **điểm chờ completion có điều kiện** cùng giới hạn bảo vệ, không phải “ngủ 10 giây”. Nếu tác vụ hoàn tất ngay, test tiếp tục ngay.

### Timeout để bảo vệ test, không để tạo thứ tự

| API | Dùng để làm gì | Không nên diễn giải |
| --- | --- | --- |
| `future.get(10, SECONDS)` | Chờ future hoàn tất, báo lỗi nếu vượt hạn. | Luôn tốn 10 giây. |
| `CountDownLatch.await(10, SECONDS)` | Chờ worker chạm một mốc `countDown`. | Mọi công việc **sau mốc** đã xong. |
| `CompletableFuture.allOf(...).get(...)` | Đợi các future nguồn hoàn tất, có thể báo lỗi của một nguồn. | Mọi task phụ *fire-and-forget* cũng đã xong. |
| `verify(mock, timeout(1000))` | Đợi một tương tác xuất hiện trong giới hạn. | Cả pipeline và side effect đã bền vững. |
| `Thread.sleep(1000)` | Trì hoãn thread test một khoảng. | Worker chắc chắn đã hoàn tất. |
| `ManualExecutor.runNext()` | Chạy một task do test đã biết đang trong queue. | Bằng chứng thread pool thật không có race. |
| `VirtualScheduler.advanceBy(1000)` | Tiến thời gian logic và chạy task đến hạn. | Độ chính xác của đồng hồ/scheduler hệ thống thật. |

**Nguyên tắc:** lựa chọn cơ chế đồng bộ theo điều muốn chứng minh. Không dùng một API chỉ vì test tình cờ xanh khi thêm nó.

## 13. So sánh các test double được dùng trong bài thực hành

| Thành phần | Loại test double | Vì sao chọn |
| --- | --- | --- |
| `StockGateway` | **Mockito mock + stub** trả incomplete future. | Cô lập dependency bên ngoài và chủ động điều khiển kết quả. |
| `ReservationStore` | **Mockito mock**, verify lời gọi lưu. | Kiểm tra điều phối mà không truy cập database. |
| `ReservationEvents` | **Mockito mock**, đôi khi dùng `InOrder`. | Kiểm tra phát sự kiện và thứ tự có ý nghĩa. |
| `CallbackStockPort` | **Mockito mock + ArgumentCaptor** lấy callback. | Chủ động kích hoạt thành công/lỗi. |
| `ManualExecutor` | **Fake executor** giữ queue thực. | Điều khiển lịch chạy continuation, không có thread thật. |
| `VirtualScheduler` | **Fake scheduler** giữ thời gian ảo. | Kiểm tra retry/deadline mà không chờ thực. |
| `ReservationService` | **Đối tượng thật**. | Chạy logic sản phẩm cần kiểm thử. |
| Spy nếu có một collaborator legacy đáng giữ logic thật | **Mockito spy**, chỉ khi có lý do cụ thể. | Không cần cho ví dụ này; tránh gọi side effect thật ngoài dự kiến. |

**Không mock chính `ReservationService`.** Nếu test stub `service.submit(...)` rồi verify nó trả đúng thứ mình vừa stub, ta chỉ kiểm tra cấu hình Mockito, không kiểm tra nghiệp vụ.

### Khi dùng fake thay mock sẽ tốt hơn?

Nếu test cần kiểm tra state thay đổi qua **nhiều thao tác liên tiếp**, một fake repository dùng `Map` có thể dễ hiểu hơn việc dựng một chuỗi `when(...).thenReturn(...)` phức tạp. Nhưng fake có state phải được tạo **mới cho mỗi test** và cần được bảo đảm thread-safe nếu dùng đa luồng thật.

### Khi nào dùng `ArgumentCaptor` thay matcher?

Khi service tạo một payload/event phức tạp:

~~~java
ArgumentCaptor<Event> eventCaptor =
    ArgumentCaptor.forClass(Event.class);

verify(publisher).publish(eventCaptor.capture());
Event event = eventCaptor.getValue();
assertEquals("ORD-10", event.orderId());
~~~

Đây là phác thảo với `Event` và một publisher có method phù hợp, không thuộc file ví dụ chính. Trong file thực hành, `@Captor` được dùng để lấy callback vì callback không có một literal `equals` thuận tiện để đối chiếu. Khi chỉ có `events.publish("ORD-2")`, `verify(events).publish("ORD-2")` ngắn và rõ hơn captor.

## 14. Cạm bẫy thường làm test bất đồng bộ flaky hoặc dễ vỡ

| Dấu hiệu | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| `Wanted but not invoked` khi chạy CI nhưng IDE pass | Verify trước khi worker hoàn thành. | Đợi completion đúng hợp đồng hoặc inject executor điều khiển được. |
| Test có `Thread.sleep(500)` | Dựa vào thời gian đoán, không có happens-before. | Incomplete future, latch hoặc manual executor. |
| Test treo vô thời hạn ở `join()` | Future chưa có ai hoàn thành, hoặc continuation chưa được manual executor chạy. | Assert state, `complete(...)` và `runNext()` trước khi `join()`. |
| Test assert `result.isDone()` nhưng nhầm nhánh lỗi | `isDone` bao gồm cả exceptional/cancelled. | Đọc `join` hoặc kiểm tra `isCompletedExceptionally` và cause. |
| Thử `complete(...)` nhiều lần rồi mong nhiều side effect | Chỉ một completion thắng trên cùng `CompletableFuture`. | Kiểm tra return của `complete`; verify once. |
| `InOrder` thất bại ngẫu nhiên ở nhiều worker | Test ép thứ tự không được bảo đảm. | Chỉ `InOrder` khi đồng bộ hoặc hợp đồng thực sự ràng buộc. |
| Test kiểm tra retry dùng `sleep(5000)` | Suite chậm, vẫn có nguy cơ scheduler delay. | Fake/virtual scheduler và `advanceBy`. |
| Dùng `verify(timeout(...))` rồi kết luận lưu DB đã xong | Chỉ thấy lời gọi xuất hiện, không thấy commit. | Kiểm tra future kết thúc và integration test transaction thật. |
| Callback không bao giờ được gọi | Mock callback port không có implementation bên ngoài. | `ArgumentCaptor` hoặc `doAnswer` chủ động kích hoạt. |
| Callback phát lỗi rồi vẫn assert event thành công | Test không tách nhánh exceptional. | `completeExceptionally` hoặc `callback.accept(null, error)`; verifyNoInteractions. |
| Reset/restub mock trong lúc worker đang gọi | Lịch sử/hành vi mock thay đổi đồng thời. | Cấu hình trước, đợi kết thúc, verify sau. |
| Fake executor dùng `ArrayDeque` chia sẻ giữa nhiều thread | Fake tự có race, gây lỗi giả. | Giữ tất cả thao tác trên JUnit thread hoặc dùng cấu trúc thread-safe. |
| Một test phụ thuộc state của test khác | `static` mock/future/scheduler hoặc executor không được dọn. | Fixture per-test qua `@BeforeEach`; scope/cleanup rõ ràng. |
| Test chỉ verify số lần constructor gọi | Khóa vào implementation, không bảo vệ đầu ra. | Assert kết quả và side effect nghiệp vụ; chỉ verify số lần nếu là hợp đồng. |

### Sai lầm tinh vi: hoàn thành nguồn nhưng chưa chạy continuation

~~~java
pending.complete(true);

// SAI nếu ManualExecutor còn giữ task:
assertEquals(new Decision("ORD-2", true), result.join());
~~~

Với `thenApplyAsync(..., manualExecutor)`, dòng `join()` có thể **treo mãi** vì test đang ở chính thread cần gọi `executor.runNext()`. Đây không phải test “hơi chậm”; đó là một deadlock logic của kịch bản test.

Viết đúng:

~~~java
pending.complete(true);
assertEquals(1, executor.pendingTasks());
executor.runNext();
assertEquals(new Decision("ORD-2", true), result.join());
~~~

Hoặc sử dụng một driver vòng lặp có điều kiện nếu thiết kế nhiều continuation, nhưng phải có giới hạn số bước rõ ràng để tránh test quay vô hạn.

### Không đưa quá nhiều verification vào test

Khi một quy tắc chỉ yêu cầu **không phát event lúc gateway lỗi**, test có thể dùng `verifyNoInteractions(events)` mà không cần kiểm chứng mọi getter, mapper và method private. Ngược lại, khi kết quả cuối mới là yêu cầu, hãy ưu tiên `assertEquals(...)` trên `Decision`.

Đừng thêm `verifyNoMoreInteractions(...)` cho mọi mock theo thói quen nếu điều đó khiến test fail khi service được refactor mà hợp đồng vẫn đúng. Giữ tương tác ở **ranh giới quan trọng**.

## 15. Từ bài unit test đến test tích hợp phù hợp

Kỹ thuật không chờ thời gian thực mạnh nhất khi test cần kiểm tra **logic điều phối**. Khi có dependency thật, cần phân tầng rõ:

| Điều cần bảo vệ | Tầng test phù hợp | Cách đồng bộ |
| --- | --- | --- |
| Nếu thiếu tồn, không lưu reservation. | Unit test `ReservationService` với mock gateway/store. | `pending.complete(false)`, `executor.runNext()`. |
| Nếu đủ tồn, lưu trước khi phát event. | Unit test logic service; integration test outbox nếu cần atomicity. | Manual executor trong unit; transaction/broker thực ở integration. |
| Adapter callback chuyển lỗi thành future failed. | Unit test adapter với captured callback. | `callback.accept(null, error)`. |
| Retry không chạy trước deadline. | Unit test với virtual scheduler. | `advanceBy(4_999)` rồi `advanceBy(1)`. |
| Scheduler thật thực sự đánh thức task. | Integration test scheduler. | Future/latch/timeout bảo vệ, không đoán bằng sleep. |
| Repository ghi/rollback đúng khi publish lỗi. | Integration test transaction/outbox. | Đồng bộ qua commit/quan sát trạng thái bền vững. |
| Hai worker sửa cùng entity không gây lost update. | Concurrent integration/domain test với state thật. | Barrier/latch tạo tranh chấp, assert bất biến. |
| Messaging client thật phân phối callback và retry đúng contract. | Adapter integration/contract test. | Test server/container, event synchronization rõ ràng. |

Một unit test sử dụng fake executor chạy cùng test thread **không phát hiện mọi bug race**. Điều đó không làm nó kém giá trị: nó loại bỏ sự bất định không cần thiết để kiểm tra chính xác các nhánh logic. Những thuộc tính concurrency thực phải được kiểm tra **ở một tầng khác có state và scheduling thật**.

## 16. Quy trình thực hành từng bước

### Bước 1 — Xác định completion nào có ý nghĩa

Với một API async, xác định: future trả về chỉ báo **đã nhận request**, đã gọi gateway, đã lưu, hay đã phát sự kiện? Nếu service trả future **quá sớm** trước một side effect kiểu *fire-and-forget*, chờ future không đủ để verify side effect đó.

Trong `ReservationService.submit(...)`, continuation chứa cả `store.save` và `events.publish` trước khi trả `Decision`. Do đó, sau `executor.runNext()` và `result.join()`, các tương tác của một nhánh thành công đã xảy ra theo kịch bản.

### Bước 2 — Đưa các điểm bất định thành dependency

Xem service có tự tạo `Executors.newFixedThreadPool(...)`, gọi `ScheduledExecutorService.schedule(...)`, đọc `Instant.now()` hay trực tiếp mở network không. Nếu có, cân nhắc inject `Executor`, `Scheduler`, `Clock` hoặc port giao tiếp phù hợp.

Mục tiêu là tạo **điểm thay thế nhỏ và có nghĩa**, không biến service thành một lớp chỉ chứa hook phục vụ test.

### Bước 3 — Cấu hình mock trước khi Act

~~~java
CompletableFuture<Boolean> pending =
    new CompletableFuture<>();
when(stock.checkStockAsync("ORD-2", 1))
    .thenReturn(pending);

CompletableFuture<Decision> result =
    service.submit(new Command("ORD-2", 1));
~~~

Không restub `stock` khi continuation đang chạy. Nếu cần kiểm tra hai request, tạo **hai future riêng** và stub theo từng ID.

### Bước 4 — Assert trạng thái trước tín hiệu

~~~java
assertFalse(result.isDone());
assertEquals(0, executor.pendingTasks());
verifyNoInteractions(store, events);
~~~

Đây là assertion quan trọng: service **chưa được phép tạo side effect trước khi biết đủ tồn kho**.

### Bước 5 — Kích hoạt completion có chủ đích

~~~java
pending.complete(true);
assertEquals(1, executor.pendingTasks());
executor.runNext();
~~~

Nếu cần test nhánh lỗi, thay `complete(true)` bằng `completeExceptionally(error)`. Nếu cần kiểm tra thiếu tồn, dùng `complete(false)`.

### Bước 6 — Assert kết quả rồi verify tương tác thuộc hợp đồng

~~~java
assertEquals(new Decision("ORD-2", true), result.join());

InOrder effects = inOrder(store, events);
effects.verify(store).save("ORD-2", 1);
effects.verify(events).publish("ORD-2");
~~~

Không thêm verification chỉ để khóa số lượng mọi method. Trong nhánh success này, thứ tự lưu rồi phát là ràng buộc đã được mô tả của service; vì vậy `InOrder` có ý nghĩa.

### Bước 7 — Chạy cả nhóm test, rồi nâng dần mức tích hợp

Chạy mọi test của class, không chỉ riêng một method. Sau đó bổ sung concurrency/integration test cho những thuộc tính mà manual executor không thể chứng minh. Khi có bug được phát hiện ở CI, xác định đó là **sai nhánh service** hay **sai cơ chế đồng bộ/hạ tầng** trước khi sửa.

## 17. Bài tập mở rộng

1. **Chẩn đoán sleep:** thay một test có `Thread.sleep(300)` bằng incomplete `CompletableFuture`. Giải thích vì sao phiên bản mới không lệ thuộc tốc độ CI.
2. **Trạng thái trước completion:** với `ORD-1`, assert gateway đã nhận lời gọi nhưng store/events chưa được gọi khi future còn pending.
3. **Hai cổng điều khiển:** hoàn thành nguồn với `true` nhưng không chạy `executor.runNext()`. Dự đoán `pendingTasks`, `result.isDone` và số lời gọi store.
4. **Thử trả false:** sửa một test thành `pending.complete(false)`, assert `Decision(false)` và `verifyNoInteractions(store, events)`.
5. **Gateway lỗi:** dùng `completeExceptionally` và kiểm tra cause của `CompletionException`. Vì sao queue không có task ở pipeline `thenApplyAsync` này?
6. **Store lỗi:** stub `doThrow(...)` cho `store.save`. Kiểm tra không phát event và result thất bại.
7. **Publish lỗi:** stub `events.publish` ném exception. Những điều gì unit test **không** chứng minh về rollback database?
8. **Đảo thứ tự:** submit A rồi B, hoàn thành B trước A, chạy từng task. Khi nào dùng `InOrder` kiểm tra thứ tự là có căn cứ?
9. **Duplicate completion:** gọi `complete(true)` rồi `complete(false)` trên cùng future; assert lần sau trả `false` và verify chỉ một lần ghi.
10. **Already-completed future:** dùng `CompletableFuture.completedFuture(true)` làm stubbing. Với manual executor, continuation có chạy ngay không? Vì sao?
11. **Bắt callback:** dùng `@Captor` để lấy callback từ `CallbackStockPort`, assert trước khi phát tín hiệu rồi kích hoạt `accept(true, null)`.
12. **Callback lỗi:** kích hoạt `accept(null, error)`; xác nhận future failed và không có side effect.
13. **Đồng hồ ảo:** cho retry sau 5.000 ms. `advanceBy(4_999)` phải chưa retry; thêm 1 ms phải retry.
14. **Giới hạn số lần:** thay `RetryOnceService` thành tối đa ba lần thử. Thiết kế scheduler để test assert các mốc 1 s, 2 s và 4 s mà không dùng `sleep`.
15. **Timeout:** mở rộng service dùng `CompletableFuture.orTimeout(...)`. Vì sao real-time timeout khó kiểm soát bằng manual executor? Đề xuất một scheduler/clock abstraction hoặc test scheduler của framework.
16. **Cancellation:** thêm logic hủy request trước khi future gateway hoàn thành. Quy định rõ cancellation có ngăn side effect không và viết test kiểm tra kết quả thực tế.
17. **Executor rejection:** tạo fake executor ném `RejectedExecutionException` khi `execute` được gọi. Xác định pipeline hoàn thành lỗi ra sao và có side effect không.
18. **Transaction thực:** thiết kế integration test cho trường hợp store thành công nhưng publisher lỗi. Bất biến nào cần DB/broker thật thay vì Mockito?
19. **Thread safety:** dùng executor hai worker và barrier để kiểm tra một state thật được cập nhật đồng thời; giải thích vì sao manual executor chỉ chạy tuần tự không thể bắt bug lost update.
20. **Refactor-resistant test:** bỏ một `verifyNoMoreInteractions` không cần thiết, chỉ giữ assertion và verify các tương tác có ý nghĩa nghiệp vụ.

### Checklist review một test bất đồng bộ

- Có **đối tượng nghiệp vụ thật** và chỉ mock các dependency đúng ranh giới không?
- Test có kiểm soát **khi nào nguồn async hoàn tất** không?
- Continuation chạy trên executor nào? Test có điều khiển được executor đó không?
- Có thể assert **chưa có side effect** trước khi nguồn trả kết quả không?
- `join()`/`get()` có được gọi sau một tín hiệu hoàn tất đáng tin không?
- Nếu lỗi được bọc trong `CompletionException`, test có kiểm tra **cause** không?
- Có kiểm tra cả success, rejection và exceptional path không?
- Có quan hệ thứ tự thực sự biện minh cho `InOrder` không?
- Có dùng `ArgumentCaptor` khi cần kích hoạt callback hoặc xem payload thay vì capture vô cớ không?
- Nếu có retry/timeout, đã dùng **scheduler điều khiển được** thay vì `Thread.sleep` chưa?
- Nếu test dùng worker thật, đã có timeout bảo vệ, cancellation và cleanup executor chưa?
- Có đang coi lời gọi trên mock là bằng chứng DB commit/message đã bền vững không?
- Mock/spy/fake/scheduler có state riêng cho từng `@Test` và không rò sang suite không?
- Tên test có nêu điều kiện, hành động và kết quả, không gắn chặt implementation không?
- Test có bảo vệ hợp đồng vừa đủ thay vì kiểm chứng mọi bước nội bộ không?

## 18. Kết luận

Kiểm thử async đáng tin không có nghĩa phải **đợi lâu hơn**. Bằng cách đưa `Executor` và `Scheduler` ra ranh giới có thể thay thế, stub gateway trả `CompletableFuture` chưa hoàn thành, bắt callback với `ArgumentCaptor` và chủ động chạy từng bước, test kiểm soát **thứ tự sự kiện** thay vì phỏng đoán dựa trên thời gian thực.

Kỹ thuật này đặc biệt hữu ích khi học và thực hành Mockito: nó cho phép tách bạch **stubbing kết quả dependency**, **kích hoạt pipeline thật**, **assert trạng thái** và **verify tương tác thuộc hợp đồng**. Nó cũng phơi bày rõ điểm giới hạn: manual executor và virtual scheduler không thay thế integration test cho transaction, thread-safety, timer hoặc mạng thật.

**Tiêu chí hoàn thành:** người học tự xây dựng được một test JUnit 5/Mockito điều khiển future và manual executor không có sleep, kiểm tra được trạng thái trước/sau completion, các nhánh thành công/lỗi, callback và retry theo thời gian ảo; đồng thời giải thích được khi nào cần một test riêng với executor hoặc hạ tầng thật.

**Ghi nhớ:** hãy **Arrange future chưa hoàn thành → Act trên service thật → assert chưa có tác động → phát tín hiệu completion → chạy continuation bằng executor điều khiển được → assert kết quả và verify vừa đủ**. Với retry hoặc timeout, điều khiển **thời gian logic** thay vì ngủ. Test nhanh là hệ quả tốt; mục tiêu chính vẫn là **xác định được chính xác điều kiện và nguyên nhân của mọi kết quả**.
