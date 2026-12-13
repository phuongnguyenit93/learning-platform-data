# Tiêm `Executor` hoặc scheduler để kiểm soát thời điểm thực thi

> **Bất đồng bộ và đa luồng — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Một unit test Java có thể dùng Mockito để stub và `verify` phụ thuộc, nhưng vẫn chập chờn nếu công việc thực sự chạy ở một thời điểm không xác định: lúc trên thread pool, lúc sau khi test đã kết thúc, lúc sau một khoảng `sleep` tùy ý. Để kiểm thử bất đồng bộ đáng tin cậy, cần **kiểm soát thời điểm tác vụ được nhận, bắt đầu, hoàn tất hoặc bị hủy**. Bài học này hướng dẫn inject `Executor` và một abstraction scheduler vào SUT, viết executor thủ công và scheduler theo thời gian ảo để chạy tác vụ theo yêu cầu của test, rồi phối hợp JUnit 5, Mockito, `CompletableFuture`, `ArgumentCaptor` và verification vừa đủ. Đồng thời phân biệt **test điều phối xác định** với **test concurrency thực** — hai mục tiêu không thể thay thế lẫn nhau.

## 1. Mục tiêu học tập

Sau bài này, bạn cần:

1. Giải thích vì sao `CompletableFuture.supplyAsync(...)` hoặc `ExecutorService.submit(...)` sử dụng pool thực có thể khiến test phụ thuộc lịch chạy thread.
2. Inject `Executor` thay vì tự tạo thread pool trong phương thức nghiệp vụ; dùng fake **xếp hàng nhưng chưa chạy** để kiểm tra ranh giới trước/sau execution.
3. Xử lý `CompletableFuture` thành công, thất bại, bị từ chối scheduling và thời điểm được hoàn tất.
4. Biết vì sao `Mockito.verify(mock)` ngay sau khi submit task có thể quá sớm, dù SUT đúng.
5. Inject abstraction scheduler cho tác vụ có **độ trễ**, kiểm thử bằng `advanceBy(Duration)` mà không đợi đồng hồ thật.
6. Kiểm tra cancellation, thứ tự tác vụ đến hạn và chính sách không phát hiệu ứng sau khi bị hủy.
7. Phân biệt fake executor/scheduler với cơ chế chạy song song thật, tính thread-safe, `happens-before` và khả năng truyền thread-local context.
8. Chọn mock, stub, fake hoặc test tích hợp phù hợp để tránh các assertion ràng buộc vào chi tiết triển khai.

Các ví dụ dùng **Java 17+**, **JUnit Jupiter** và **Mockito 5.x**. Test chỉ chạy bằng JUnit/Mockito thuần; không bắt buộc Spring, scheduler bên thứ ba, `Thread.sleep` hay truy cập mạng.

## 2. Nguồn gây bất định trong code bất đồng bộ

Giả sử một service tạo đơn theo cách này:

```java
class OrderService {
    CompletableFuture<Receipt> create(OrderRequest request) {
        return CompletableFuture.supplyAsync(() -> {
            // Tra giá, lưu đơn, phát event...
            return new Receipt("ORD-1");
        });
    }
}
```

Khi không truyền executor, phương thức `supplyAsync` sử dụng executor mặc định của `CompletableFuture` theo quy tắc JDK. Test **không kiểm soát** lúc công việc chạy.

Đoạn test sau chứa race:

```java
CompletableFuture<Receipt> result = sut.create(request);

// Có thể work vẫn đang chạy: verify quá sớm.
verify(repository).save(any(SavedOrder.class));

assertEquals("ORD-1", result.join().orderId());
```

Nếu task chưa tới lệnh `save` khi `verify` được thực hiện, test thất bại. Nếu scheduler đã chạy đủ nhanh, nó qua. Đó là **flaky test**: kết quả phụ thuộc lịch CPU thay vì hợp đồng nghiệp vụ.

### Tại sao `Thread.sleep` không sửa đúng nguyên nhân?

```java
sut.create(request);
Thread.sleep(100);
verify(repository).save(any(SavedOrder.class));
```

Sau 100 ms, không có bảo đảm task đã chạy xong trên mọi máy. Nếu tăng 100 lên 2000 ms thì test chậm và vẫn có thể thất bại khi CI quá tải. `sleep` cũng không chứng minh sự kiện đã được xử lý hoặc tác vụ đã hoàn tất; nó chỉ cho phép thread hiện tại ngừng trong một khoảng thời gian.

Cách tốt hơn:

- Nếu cần **kiểm tra kết quả khi tác vụ đã hoàn tất**, chờ `CompletableFuture.join()` hoặc `get(timeout, unit)` trước khi verify.
- Nếu cần **điều khiển chính xác khi công việc được chạy**, inject `Executor` và dùng manual executor.
- Nếu cần **kiểm tra độ trễ/cancellation**, inject scheduler và dùng thời gian ảo.
- Nếu cần **kiểm tra chạy đồng thời thực sự**, dùng bài test tích hợp/concurrency có đồng bộ hóa rõ ràng thay vì dựa vào `sleep`.

## 3. `Executor` khác `ExecutorService` và scheduler thế nào?

| API | Trách nhiệm | Ứng dụng trong test |
| --- | --- | --- |
| `java.util.concurrent.Executor` | Nhận một `Runnable` qua `execute(...)`, quyết định cách thực thi. | Seam nhỏ nhất; có thể dùng direct/manual executor. |
| `ExecutorService` | Thêm `submit`, lifecycle, shutdown và `Future`. | Cần pool có quản lý tài nguyên, kiểm tra shutdown, kết thúc task. |
| `ScheduledExecutorService` | Chạy một lần sau độ trễ hoặc lặp định kỳ. | Production adapter cho reminder, retry, timeout. |
| `CompletableFuture` | Biểu diễn kết quả/exception/completion của công việc bất đồng bộ. | Assert trạng thái trước khi chạy, `join` và cause sau khi chạy. |
| `Clock` | Cung cấp thời điểm hiện tại cho logic nghiệp vụ. | `Clock.fixed` kiểm tra timestamp/TTL; **không tự làm scheduler chạy**. |
| Abstraction `DelayScheduler` | Lên lịch callback theo `Duration` và trả handle hủy. | Fake virtual-time gọn hơn mock toàn bộ `ScheduledExecutorService`. |

`Executor` không bắt buộc tạo thread mới. Ví dụ:

```java
Executor direct = Runnable::run;
```

làm `execute(command)` **chạy lệnh ngay trên thread gọi**. Điều này hữu ích cho một số test đơn giản, nhưng không đủ khi bạn muốn chứng minh công việc **chưa chạy trước khi scheduler được kích hoạt**.

## 4. Đưa `Executor` vào constructor của SUT

Thiết kế nên để **SUT quyết định việc cần làm**, còn executor quyết định **khi nào và trên thread nào thực hiện**.

```java
final class AsyncOrderService {
    private final Executor executor;
    private final PriceCatalog prices;
    private final OrderRepository repository;

    AsyncOrderService(
            Executor executor,
            PriceCatalog prices,
            OrderRepository repository) {
        this.executor = executor;
        this.prices = prices;
        this.repository = repository;
    }

    CompletableFuture<OrderReceipt> createAsync(OrderRequest request) {
        validate(request);

        return CompletableFuture.supplyAsync(() -> {
            // Đây vẫn là logic thật của SUT.
            BigDecimal price = prices.unitPrice(request.sku());
            BigDecimal total = price.multiply(
                    BigDecimal.valueOf(request.quantity()));

            repository.save(new SavedOrder(
                    request.orderId(), total));

            return new OrderReceipt(
                    request.orderId(), total);
        }, executor);
    }
}
```

Đoạn trên là khung minh họa; phần 7 chứa định nghĩa kiểu và validation đầy đủ.

Một cách triển khai cần tránh:

```java
CompletableFuture<OrderReceipt> createAsync(OrderRequest request) {
    ExecutorService pool = Executors.newSingleThreadExecutor();

    // SUT tự tạo pool nên test không kiểm soát được.
    return CompletableFuture.supplyAsync(() -> doWork(request), pool);
}
```

Ngoài việc làm test khó xác định, đoạn này còn đặt trách nhiệm **quản lý pool và shutdown** vào từng lời gọi nghiệp vụ, dễ rò thread nếu không đóng tài nguyên đúng cách.

### Nguyên tắc về quyền sở hữu executor

Nếu một component **được inject executor**, nó thường **không tự shutdown executor**, vì pool có thể được chia sẻ bởi nhiều component hoặc do framework quản lý. Thành phần tạo pool ở tầng cấu hình/ứng dụng là nơi cần có chính sách đóng pool. Trong test có tạo pool thật, phải đóng đúng vòng đời để không rò thread.

## 5. Manual executor: nhận task trước, chạy theo lệnh test sau

Một fake nhỏ thực thi `Executor` có thể cất `Runnable` vào queue:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Objects;
import java.util.concurrent.Executor;

final class ManualExecutor implements Executor {
    private final Deque<Runnable> queue = new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        queue.addLast(Objects.requireNonNull(command));
    }

    int pendingCount() {
        return queue.size();
    }

    void runNext() {
        Runnable next = queue.removeFirst();
        next.run();
    }

    void runAll() {
        while (!queue.isEmpty()) {
            runNext();
        }
    }
}
```

Đây là một **fake executor chạy trên thread test**:

- Lời gọi `execute(...)` chỉ **enqueue**; không chạy `Runnable` ngay.
- `runNext()` chạy đúng một task trong queue.
- `runAll()` chạy các task còn lại, bao gồm task được enqueue thêm trong lúc một task chạy.
- Khi chạy thủ công, logic trong `Runnable` xảy ra **trên chính thread gọi `runNext()`**. Đây là chủ đích để dễ kiểm thử, **không mô phỏng parallel execution thực**.
- `ArrayDeque` ở đây **không thread-safe**; fake được dùng trong test single-thread có kiểm soát. Nếu test gọi enqueue và drain từ nhiều thread, cần đồng bộ hóa hoặc thiết kế khác.

### Kiểm tra ranh giới trước/sau execution

```java
ManualExecutor executor = new ManualExecutor();
AsyncOrderService sut = new AsyncOrderService(
        executor, prices, repository);

CompletableFuture<OrderReceipt> future =
        sut.createAsync(validRequest());

assertEquals(1, executor.pendingCount());
assertFalse(future.isDone());

// Chưa gọi runNext(): dependency chưa được sử dụng.
verifyNoInteractions(prices, repository);

executor.runNext();

// Chỉ sau khi chạy task mới kiểm tra kết quả.
assertTrue(future.isDone());
OrderReceipt receipt = future.join();
assertEquals("ORD-73", receipt.orderId());
```

Đây là trích đoạn dùng các kiểu từ ví dụ hoàn chỉnh ở mục 7. Tính xác định không đến từ việc CPU “đủ nhanh”; chính test quyết định **khi nào công việc chạy**.

## 6. Ba trạng thái cần tách: đã submit, đã chạy, đã hoàn tất

Một lỗi nhận thức thường gặp là coi việc SUT gọi `executor.execute(...)` đồng nghĩa với dependency đã nhận dữ liệu.

```mermaid
flowchart TD
    A[Caller gọi SUT] --> B[Validation đồng bộ]
    B -->|Sai| X[Exception ngay, không enqueue]
    B -->|Hợp lệ| C[Submit Runnable cho Executor]
    C -->|Bị từ chối| Y[RejectedExecutionException theo API]
    C -->|Được nhận| D[Task nằm trong hàng đợi]
    D --> E[Test chủ động runNext]
    E --> F[Logic nghiệp vụ SUT chạy]
    F -->|Thành công| G[Future hoàn tất với kết quả]
    F -->|Exception| H[Future hoàn tất ngoại lệ]
    G --> I[Assert và verify]
    H --> I
```

Cần xác định **hợp đồng tại từng thời điểm**:

| Thời điểm | Assertion phù hợp | Không nên suy diễn |
| --- | --- | --- |
| Ngay sau submit với manual executor | `future.isDone() == false`, queue có task, chưa gọi dependency. | Không kết luận task sẽ chạy ở production trong bao lâu. |
| Sau `runNext()` thành công | `future.join()` trả kết quả, đã ghi dữ liệu/gửi event đúng. | Không kết luận code thread-safe dưới parallel load. |
| Sau task ném lỗi | Future hoàn tất ngoại lệ; không phát hiệu ứng thành công sau điểm lỗi. | Không mặc định exception được ném đồng bộ từ `createAsync`. |
| Executor từ chối ngay khi submit | Lời gọi submit có thể ném `RejectedExecutionException` đồng bộ. | Không nhầm rejection với exception xảy ra **bên trong** task. |

`CompletableFuture` tách **giai đoạn đăng ký công việc** và **giai đoạn hoàn tất công việc**. Điều này là trọng tâm của thiết kế test xác định.

## 7. Ví dụ hoàn chỉnh: Java 17 + JUnit 5 + Mockito + `ManualExecutor`

Một service tạo đơn cần:

1. Kiểm tra `orderId`, `sku` và `quantity` trước khi submit.
2. Lấy giá từ `PriceCatalog`.
3. Tính tổng tiền, tạo `SavedOrder`.
4. Lưu thông tin qua `OrderRepository`.
5. Phát `OrderCreated` **chỉ sau khi lưu thành công**.
6. Trả `CompletableFuture<OrderReceipt>` cho caller.
7. Nếu repository lỗi, future hoàn tất ngoại lệ và **không phát sự kiện thành công**.

Dưới đây là **một lớp test tự chứa**, không cần pool thực. Mockito mock các cổng phụ thuộc, `ManualExecutor` là fake có queue, SUT là object thật:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class AsyncOrderServiceTest {

    record OrderRequest(
            String orderId, String sku, int quantity) { }

    record SavedOrder(String orderId, BigDecimal total) { }

    record OrderCreated(String orderId, BigDecimal total) { }

    record OrderReceipt(String orderId, BigDecimal total) { }

    interface PriceCatalog {
        BigDecimal unitPrice(String sku);
    }

    interface OrderRepository {
        void save(SavedOrder order);
    }

    interface EventPublisher {
        void publish(OrderCreated event);
    }

    static final class ManualExecutor implements Executor {
        private final Deque<Runnable> queue = new ArrayDeque<>();

        @Override
        public void execute(Runnable command) {
            queue.addLast(Objects.requireNonNull(command));
        }

        int pendingCount() {
            return queue.size();
        }

        void runNext() {
            queue.removeFirst().run();
        }

        void runAll() {
            while (!queue.isEmpty()) {
                runNext();
            }
        }
    }

    static final class AsyncOrderService {
        private final Executor executor;
        private final PriceCatalog catalog;
        private final OrderRepository repository;
        private final EventPublisher publisher;

        AsyncOrderService(
                Executor executor,
                PriceCatalog catalog,
                OrderRepository repository,
                EventPublisher publisher) {
            this.executor = executor;
            this.catalog = catalog;
            this.repository = repository;
            this.publisher = publisher;
        }

        CompletableFuture<OrderReceipt> createAsync(
                OrderRequest request) {
            // Phần validation chạy NGAY trên thread gọi.
            if (request == null
                    || request.orderId() == null
                    || request.orderId().isBlank()
                    || request.sku() == null
                    || request.sku().isBlank()
                    || request.quantity() <= 0) {
                throw new IllegalArgumentException(
                        "invalid order request");
            }

            // Lúc này mới lập lịch cho logic nghiệp vụ.
            return CompletableFuture.supplyAsync(() -> {
                BigDecimal price =
                        catalog.unitPrice(request.sku());

                if (price == null || price.signum() < 0) {
                    throw new IllegalStateException(
                            "invalid catalog price");
                }

                BigDecimal total = price.multiply(
                                BigDecimal.valueOf(
                                        request.quantity()))
                        .setScale(2, RoundingMode.HALF_UP);

                SavedOrder saved = new SavedOrder(
                        request.orderId(), total);

                repository.save(saved);
                publisher.publish(new OrderCreated(
                        request.orderId(), total));

                return new OrderReceipt(
                        request.orderId(), total);
            }, executor);
        }
    }

    @Mock PriceCatalog catalog;
    @Mock OrderRepository repository;
    @Mock EventPublisher publisher;

    @Captor ArgumentCaptor<SavedOrder> savedCaptor;

    private ManualExecutor executor;
    private AsyncOrderService sut;

    @BeforeEach
    void setUp() {
        executor = new ManualExecutor();
        sut = new AsyncOrderService(
                executor, catalog, repository, publisher);
    }

    static OrderRequest validRequest() {
        return new OrderRequest("ORD-73", "BOOK", 2);
    }

    @Test
    void task_chua_chay_thi_future_chua_hoan_tat() {
        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        CompletableFuture<OrderReceipt> future =
                sut.createAsync(validRequest());

        // Assert thời điểm TRƯỚC khi chạy tác vụ.
        assertFalse(future.isDone());
        assertEquals(1, executor.pendingCount());
        verifyNoInteractions(catalog, repository, publisher);

        executor.runNext();

        // Assert thời điểm SAU khi chạy tác vụ.
        assertTrue(future.isDone());
        OrderReceipt actual = future.join();

        assertAll("order receipt",
                () -> assertEquals("ORD-73", actual.orderId()),
                () -> assertEquals(
                        new BigDecimal("250.00"), actual.total())
        );

        verify(repository).save(savedCaptor.capture());
        assertEquals(
                new SavedOrder(
                        "ORD-73", new BigDecimal("250.00")),
                savedCaptor.getValue());

        verify(publisher).publish(
                new OrderCreated(
                        "ORD-73", new BigDecimal("250.00")));
    }

    @Test
    void validation_loi_thi_khong_duoc_submit_task() {
        OrderRequest invalid =
                new OrderRequest("ORD-73", "BOOK", 0);

        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.createAsync(invalid));

        assertEquals("invalid order request",
                error.getMessage());

        assertEquals(0, executor.pendingCount());
        verifyNoInteractions(catalog, repository, publisher);
    }

    @Test
    void loi_luu_du_lieu_hoan_tat_future_ngoai_le() {
        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        IllegalStateException storageError =
                new IllegalStateException("storage unavailable");

        doThrow(storageError).when(repository)
                .save(any(SavedOrder.class));

        CompletableFuture<OrderReceipt> future =
                sut.createAsync(validRequest());

        // Chưa chạy: chưa có exception từ logic trong task.
        assertFalse(future.isDone());
        verifyNoInteractions(catalog, repository, publisher);

        executor.runNext();

        assertTrue(future.isCompletedExceptionally());

        CompletionException wrapped = assertThrows(
                CompletionException.class, future::join);

        assertSame(storageError, wrapped.getCause());
        verify(repository).save(new SavedOrder(
                "ORD-73", new BigDecimal("250.00")));

        // Sau lỗi lưu không được phát event thành công.
        verifyNoInteractions(publisher);
    }

    @Test
    void hai_task_chi_chay_khi_duoc_drain() {
        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));
        when(catalog.unitPrice("PEN"))
                .thenReturn(new BigDecimal("5.00"));

        CompletableFuture<OrderReceipt> first =
                sut.createAsync(
                        new OrderRequest("ORD-73", "BOOK", 2));

        CompletableFuture<OrderReceipt> second =
                sut.createAsync(
                        new OrderRequest("ORD-74", "PEN", 3));

        assertEquals(2, executor.pendingCount());
        assertFalse(first.isDone());
        assertFalse(second.isDone());

        // ManualExecutor trong bài chạy FIFO.
        executor.runNext();

        assertAll("after first task",
                () -> assertTrue(first.isDone()),
                () -> assertFalse(second.isDone()),
                () -> assertEquals(
                        new BigDecimal("250.00"),
                        first.join().total())
        );

        verify(repository).save(new SavedOrder(
                "ORD-73", new BigDecimal("250.00")));

        executor.runAll();

        assertEquals(0, executor.pendingCount());
        assertTrue(second.isDone());
        assertEquals(
                new BigDecimal("15.00"),
                second.join().total());

        verify(repository).save(new SavedOrder(
                "ORD-74", new BigDecimal("15.00")));

        verify(publisher, times(2))
                .publish(any(OrderCreated.class));
    }

    @Test
    void executor_tu_choi_task_truoc_khi_nghiep_vu_chay() {
        Executor rejecting = command -> {
            throw new RejectedExecutionException("queue full");
        };

        AsyncOrderService rejectingService =
                new AsyncOrderService(
                        rejecting, catalog, repository, publisher);

        // supplyAsync giao nhiệm vụ cho executor.execute;
        // rejection ở thời điểm submit có thể ném đồng bộ.
        RejectedExecutionException error = assertThrows(
                RejectedExecutionException.class,
                () -> rejectingService.createAsync(validRequest()));

        assertEquals("queue full", error.getMessage());
        verifyNoInteractions(catalog, repository, publisher);
    }

    @Test
    void gia_catalog_khong_hop_le_khong_duoc_luu() {
        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("-1.00"));

        CompletableFuture<OrderReceipt> future =
                sut.createAsync(validRequest());

        executor.runNext();

        CompletionException error = assertThrows(
                CompletionException.class, future::join);

        assertInstanceOf(
                IllegalStateException.class, error.getCause());

        assertEquals("invalid catalog price",
                error.getCause().getMessage());

        verifyNoInteractions(repository, publisher);
    }
}
```

### Đọc kết quả của các test

| Test | Phần được điều khiển | Hợp đồng được chứng minh |
| --- | --- | --- |
| `task_chua_chay_thi_future_chua_hoan_tat` | Hàng đợi ManualExecutor. | Trước `runNext` không có I/O giả; sau đó giá và event chính xác. |
| `validation_loi_thi_khong_duoc_submit_task` | Không enqueue khi validation sai. | Lỗi được ném đồng bộ, không gọi dependency. |
| `loi_luu_du_lieu_hoan_tat_future_ngoai_le` | Chạy task có repository ném lỗi. | Future thất bại và không phát event thành công. |
| `hai_task_chi_chay_khi_duoc_drain` | Hai task trong queue FIFO. | Task thứ hai chưa hoàn tất khi mới chạy task thứ nhất. |
| `executor_tu_choi_task_truoc_khi_nghiep_vu_chay` | Executor chủ động từ chối. | Không xử lý nghiệp vụ nếu scheduling thất bại ngay. |
| `gia_catalog_khong_hop_le_khong_duoc_luu` | Phản hồi dữ liệu lỗi trong task. | Future thất bại, không lưu và không phát sự kiện. |

### Một số chi tiết quan trọng

**Thứ nhất: stubbing nằm trong từng test.** Test validation/rejection không stub catalog vì catalog không được sử dụng. Điều này giữ test tương thích strict stubbing: tránh `UnnecessaryStubbingException` do cấu hình thừa.

**Thứ hai: không mock `Executor` chỉ để `verify(executor).execute(any())`.** Một mock `Executor` mặc định **không chạy `Runnable`**; future có thể không bao giờ hoàn tất. ManualExecutor cho phép quan sát cả việc submit lẫn kết quả khi chạy.

**Thứ ba: `CompletableFuture` có hai đường lỗi.** Lỗi validation trước `supplyAsync` được ném **đồng bộ**. Lỗi trong supplier sau khi task chạy thường làm future **hoàn tất ngoại lệ**, và `join()` ném `CompletionException` bọc nguyên nhân. Executor từ chối ở `execute(...)` có thể ném `RejectedExecutionException` ngay khi submit.

**Thứ tư: giả lập chưa chứng minh tính song song.** Fake chạy tuần tự trên thread test. Đây là lựa chọn chủ ý để test logic orchestration, nhưng không bắt được data race có thể chỉ xuất hiện khi nhiều task thực sự chạy đồng thời.

## 8. `CompletableFuture.join()`, `get()` và cách kiểm tra lỗi

Hai cách đợi phổ biến:

```java
OrderReceipt receipt = future.join();
```

và:

```java
OrderReceipt receipt = future.get(
        2, TimeUnit.SECONDS);
```

Khác nhau ở hợp đồng API:

| API | Thành công | Lỗi task | Time limit |
| --- | --- | --- | --- |
| `join()` | Trả giá trị. | Thường ném `CompletionException` với cause gốc. | Không nhận timeout trực tiếp. |
| `get()` | Trả giá trị. | Ném `ExecutionException` bọc cause; có thể ném `InterruptedException`. | Overload `get(timeout, unit)` có `TimeoutException`. |
| `isDone()` | Trả boolean về trạng thái completion. | `true` cả khi hoàn tất ngoại lệ/cancel. | Không chờ. |
| `isCompletedExceptionally()` | Cho biết future đã hoàn tất với ngoại lệ hoặc bị hủy. | Không cho biết cause. | Không chờ. |

Trong test với **manual executor**, sau `runNext()` task đã được chạy đồng bộ đến hết, nên `future.join()` **không cần timeout để chờ thread**. Với executor thật, nếu không có kiểm soát chắc chắn task sẽ hoàn tất, `get(timeout, unit)` có thể giúp test thất bại có giới hạn thay vì treo vô hạn.

### Mẫu kiểm tra exception của task

```java
CompletableFuture<OrderReceipt> failed = sut.createAsync(request);
manualExecutor.runNext();

CompletionException wrapped = assertThrows(
        CompletionException.class, failed::join);

assertInstanceOf(
        IllegalStateException.class, wrapped.getCause());
```

Đừng viết:

```java
// Sai nếu lỗi nằm BÊN TRONG supplier:
// assertThrows(IllegalStateException.class,
//         () -> sut.createAsync(request));
```

Lời gọi `createAsync` có thể trả future thành công về mặt scheduling, còn lỗi thật xuất hiện khi future hoàn tất sau đó. Luôn phân biệt **thời điểm tạo future** với **thời điểm thực thi task**.

## 9. Direct executor: đơn giản nhưng che mất ranh giới bất đồng bộ

Một lựa chọn khác:

```java
Executor direct = Runnable::run;

AsyncOrderService sut = new AsyncOrderService(
        direct, catalog, repository, publisher);
```

Với direct executor, `CompletableFuture.supplyAsync(..., direct)` có thể thực thi supplier **ngay trong lời gọi `createAsync`**. Khi `createAsync` trả về, future thường đã hoàn tất; việc kiểm tra:

```java
assertFalse(future.isDone());
```

không còn đúng.

**Direct executor thích hợp** nếu mục tiêu chỉ là test phép tính và logic nghiệp vụ theo một đường synchronous xác định. **ManualExecutor thích hợp hơn** nếu muốn kiểm tra “chưa chạy trước khi test kích hoạt”.

Đừng gọi direct executor là “giả lập chạy trên thread khác”. Nó không tạo concurrency thật. Nếu một bug phụ thuộc `ThreadLocal`, mất context hoặc race condition, direct executor có thể **che bug**.

## 10. Scheduler: khi công việc phải chạy sau một `Duration`

`Executor` xử lý **khi nào bắt đầu một task đã được submit**; scheduler còn xử lý **thời điểm đến hạn**. Ví dụ nghiệp vụ:

- Sau 10 phút, gửi email nhắc thanh toán.
- Sau 30 giây, retry một yêu cầu chưa có phản hồi.
- Khi hạn thanh toán đến, đánh dấu đơn quá hạn.
- Nếu user hủy lịch nhắc trước hạn, **không gửi**.
- Nếu hai task đến hạn khác nhau, cần biết task nào được gọi trước khi đến hạn.

Nếu code viết trực tiếp:

```java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

scheduler.schedule(
        () -> notifier.sendReminder(orderId),
        10, TimeUnit.MINUTES);
```

thì unit test không thể chờ 10 phút để verify. Một scheduler mock đơn giản mà không thực thi callback cũng không chứng minh logic gửi nhắc có chạy.

### Tách interface nhỏ theo nhu cầu ứng dụng

```java
interface Cancellation {
    boolean cancel();
}

interface DelayScheduler {
    Cancellation schedule(Runnable task, Duration delay);
}
```

Thay vì buộc SUT phụ thuộc toàn bộ `ScheduledExecutorService` gồm rất nhiều method, interface này chỉ mô tả **hai hành vi cần thiết**:

- Đặt một task chạy sau một độ trễ.
- Hủy task còn chờ trước khi nó được thực thi.

Production adapter có thể dùng `ScheduledExecutorService.schedule(...)` và trả một `Cancellation` bọc `ScheduledFuture.cancel(false)`. Test có thể dùng **fake virtual-time** để `advanceBy(...)` mà không đợi thời gian thật.

## 11. Fake scheduler theo thời gian ảo: `advanceBy(Duration)`

Một fake scheduler cho bài học cần:

1. Lưu task và **thời điểm đến hạn** (tính từ thời gian ảo).
2. Không tự chạy task khi mới gọi `schedule`.
3. Chỉ chạy task khi test gọi `advanceBy(...)` qua thời điểm đến hạn.
4. Bỏ qua task đã bị hủy.
5. Nếu nhiều task cùng deadline, dùng thứ tự đăng ký ổn định trong fake.
6. Không tạo thread hay gọi `Thread.sleep`.

Ví dụ Java:

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

final class ManualDelayScheduler implements DelayScheduler {
    private Duration now = Duration.ZERO;
    private long nextSequence;
    private final List<Job> jobs = new ArrayList<>();

    private static final class Job implements Cancellation {
        final Duration due;
        final long sequence;
        final Runnable task;
        boolean cancelled;
        boolean executed;

        Job(Duration due, long sequence, Runnable task) {
            this.due = due;
            this.sequence = sequence;
            this.task = task;
        }

        @Override
        public boolean cancel() {
            if (executed || cancelled) {
                return false;
            }
            cancelled = true;
            return true;
        }
    }

    @Override
    public Cancellation schedule(Runnable task, Duration delay) {
        Objects.requireNonNull(task);
        Objects.requireNonNull(delay);

        if (delay.isNegative()) {
            throw new IllegalArgumentException("negative delay");
        }

        Job job = new Job(
                now.plus(delay), nextSequence++, task);
        jobs.add(job);
        return job;
    }

    void advanceBy(Duration step) {
        if (step.isNegative()) {
            throw new IllegalArgumentException("negative step");
        }

        Duration target = now.plus(step);

        while (true) {
            Job next = jobs.stream()
                    .filter(job -> !job.cancelled
                            && !job.executed
                            && job.due.compareTo(target) <= 0)
                    .min(Comparator
                            .comparing((Job job) -> job.due)
                            .thenComparingLong(job -> job.sequence))
                    .orElse(null);

            if (next == null) {
                break;
            }

            now = next.due;
            next.executed = true;
            next.task.run();
        }

        now = target;
    }
}
```

**Giới hạn có chủ đích:** fake trên mô phỏng một lần scheduling và cancellation trong test **single-thread**. Nó không giả lập executor có nhiều worker, lịch periodic `scheduleAtFixedRate`, đồng hồ thực thay đổi, tác vụ blocking, interrupt hay thread safety. Nếu callback ném exception, `advanceBy` sẽ ném exception và không nhất thiết tiến thời gian tới `target`; kịch bản đó cần chính sách cụ thể khi mở rộng fake.

### Một ví dụ timeline

```text
Thời gian ảo t = 0
  schedule(reminder, delay=10 phút)
  pending = 1; chưa có lời gọi sendReminder

advanceBy(9 phút)
  t = 9 phút; chưa gửi

advanceBy(1 phút)
  t = 10 phút; callback được chạy đúng một lần

cancel() sau khi callback chạy
  trả false theo hợp đồng Cancellation của fake
```

Test chạy theo timeline này **gần như tức thì**, vì không có giây phút nào thực sự trôi qua trong thế giới bên ngoài.

## 12. Ví dụ hoàn chỉnh: JUnit 5 + Mockito + scheduler ảo + cancellation

Đây là một **file test tự chứa độc lập** với ví dụ executor ở mục 7. SUT `ReminderService` quyết định **gửi gì và sau bao lâu**; fake `ManualDelayScheduler` quyết định **khi nào callback chạy**; Mockito mock cổng thông báo để verify.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.time.Duration;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReminderServiceTest {

    interface Cancellation {
        boolean cancel();
    }

    interface DelayScheduler {
        Cancellation schedule(Runnable task, Duration delay);
    }

    interface ReminderPort {
        void sendReminder(String orderId);
    }

    static final class ReminderService {
        private final DelayScheduler scheduler;
        private final ReminderPort reminders;

        ReminderService(
                DelayScheduler scheduler, ReminderPort reminders) {
            this.scheduler = scheduler;
            this.reminders = reminders;
        }

        Cancellation remindAfter(
                String orderId, Duration delay) {
            if (orderId == null || orderId.isBlank()
                    || delay == null || delay.isNegative()) {
                throw new IllegalArgumentException(
                        "invalid reminder");
            }

            return scheduler.schedule(
                    () -> reminders.sendReminder(orderId), delay);
        }
    }

    static final class ManualDelayScheduler
            implements DelayScheduler {

        private Duration now = Duration.ZERO;
        private long sequence;
        private final List<Job> jobs = new ArrayList<>();

        private static final class Job implements Cancellation {
            final Duration due;
            final long sequence;
            final Runnable task;
            boolean cancelled;
            boolean executed;

            Job(Duration due, long sequence, Runnable task) {
                this.due = due;
                this.sequence = sequence;
                this.task = task;
            }

            @Override
            public boolean cancel() {
                if (cancelled || executed) {
                    return false;
                }
                cancelled = true;
                return true;
            }
        }

        @Override
        public Cancellation schedule(
                Runnable task, Duration delay) {
            Objects.requireNonNull(task);
            Objects.requireNonNull(delay);

            if (delay.isNegative()) {
                throw new IllegalArgumentException("negative delay");
            }

            Job job = new Job(
                    now.plus(delay), sequence++, task);
            jobs.add(job);
            return job;
        }

        int pendingCount() {
            return (int) jobs.stream()
                    .filter(job -> !job.cancelled && !job.executed)
                    .count();
        }

        void advanceBy(Duration step) {
            if (step.isNegative()) {
                throw new IllegalArgumentException("negative step");
            }

            Duration target = now.plus(step);

            while (true) {
                Job due = jobs.stream()
                        .filter(job -> !job.cancelled
                                && !job.executed
                                && job.due.compareTo(target) <= 0)
                        .min(Comparator
                                .comparing((Job job) -> job.due)
                                .thenComparingLong(job -> job.sequence))
                        .orElse(null);

                if (due == null) {
                    break;
                }

                now = due.due;
                due.executed = true;
                due.task.run();
            }

            now = target;
        }
    }

    @Mock ReminderPort reminders;

    @Test
    void chi_gui_sau_khi_da_den_han() {
        ManualDelayScheduler scheduler =
                new ManualDelayScheduler();

        ReminderService sut =
                new ReminderService(scheduler, reminders);

        Cancellation ticket = sut.remindAfter(
                "ORD-73", Duration.ofMinutes(10));

        assertEquals(1, scheduler.pendingCount());
        verifyNoInteractions(reminders);

        scheduler.advanceBy(Duration.ofMinutes(9));

        // Chưa đủ 10 phút ảo: vẫn không có email.
        verifyNoInteractions(reminders);

        scheduler.advanceBy(Duration.ofMinutes(1));

        verify(reminders).sendReminder("ORD-73");
        assertEquals(0, scheduler.pendingCount());

        // Không thể hủy một task đã chạy.
        assertFalse(ticket.cancel());
    }

    @Test
    void huy_truoc_han_khong_duoc_gui() {
        ManualDelayScheduler scheduler =
                new ManualDelayScheduler();

        ReminderService sut =
                new ReminderService(scheduler, reminders);

        Cancellation ticket = sut.remindAfter(
                "ORD-74", Duration.ofMinutes(10));

        assertTrue(ticket.cancel());
        assertFalse(ticket.cancel());

        scheduler.advanceBy(Duration.ofHours(1));

        verifyNoInteractions(reminders);
        assertEquals(0, scheduler.pendingCount());
    }

    @Test
    void task_den_han_som_phai_chay_truoc() {
        ManualDelayScheduler scheduler =
                new ManualDelayScheduler();

        ReminderService sut =
                new ReminderService(scheduler, reminders);

        sut.remindAfter("LATE", Duration.ofMinutes(10));
        sut.remindAfter("EARLY", Duration.ofMinutes(2));

        scheduler.advanceBy(Duration.ofMinutes(2));

        verify(reminders).sendReminder("EARLY");
        verify(reminders, never()).sendReminder("LATE");

        scheduler.advanceBy(Duration.ofMinutes(8));

        var order = inOrder(reminders);
        order.verify(reminders).sendReminder("EARLY");
        order.verify(reminders).sendReminder("LATE");
    }

    @Test
    void dau_vao_sai_khong_duoc_lap_lich() {
        ManualDelayScheduler scheduler =
                new ManualDelayScheduler();

        ReminderService sut =
                new ReminderService(scheduler, reminders);

        IllegalArgumentException error = assertThrowsExactly(
                IllegalArgumentException.class,
                () -> sut.remindAfter(
                        "", Duration.ofMinutes(10)));

        assertEquals("invalid reminder", error.getMessage());
        assertEquals(0, scheduler.pendingCount());
        verifyNoInteractions(reminders);
    }
}
```

### Ý nghĩa của từng assertion

- **Trước deadline:** `verifyNoInteractions(reminders)` chứng minh chưa có lời gọi gửi nhắc.
- **Đúng deadline:** fake thực thi callback và `verify(reminders).sendReminder(...)` quan sát hiệu ứng mong đợi.
- **Đã hủy:** tiến thêm cả một giờ ảo vẫn không phát thông báo.
- **Hai deadline khác nhau:** task 2 phút chạy trước task 10 phút; `InOrder` ở đây dùng để kiểm tra chính sách deadline rõ ràng của fake.
- **Đầu vào sai:** service trả lỗi trước khi gọi scheduler, vì vậy queue trống.

Mặc dù có thể dùng `ArgumentCaptor<Runnable>` trên mock scheduler để lấy callback và tự gọi `run()`, fake ở trên phù hợp hơn khi cần kiểm tra **deadline, ordering và cancellation**. Captor cho callback đơn giản vẫn có ích, nhưng không tự cung cấp thời gian ảo hay trạng thái hủy.

## 13. Mock scheduler bằng `ArgumentCaptor<Runnable>`: khi nào đủ?

Nếu nhu cầu chỉ là “service có đăng ký một tác vụ đúng callback” mà không cần deadline phức tạp, một mock scheduler có thể ngắn hơn fake.

Ví dụ một abstraction đơn giản:

```java
interface TaskSubmitter {
    void submit(Runnable task);
}

class BackgroundNotifier {
    private final TaskSubmitter submitter;
    private final ReminderPort reminders;

    BackgroundNotifier(
            TaskSubmitter submitter, ReminderPort reminders) {
        this.submitter = submitter;
        this.reminders = reminders;
    }

    void enqueueReminder(String orderId) {
        submitter.submit(
                () -> reminders.sendReminder(orderId));
    }
}
```

Trong test:

```java
TaskSubmitter submitter = mock(TaskSubmitter.class);
ReminderPort reminders = mock(ReminderPort.class);

BackgroundNotifier sut =
        new BackgroundNotifier(submitter, reminders);

sut.enqueueReminder("ORD-73");

ArgumentCaptor<Runnable> task =
        ArgumentCaptor.forClass(Runnable.class);

// Verify đã submit, nhưng callback chưa chạy.
verify(submitter).submit(task.capture());
verifyNoInteractions(reminders);

// Test chủ động kích hoạt callback.
task.getValue().run();

verify(reminders).sendReminder("ORD-73");
```

Kỹ thuật này có giá trị khi:

1. SUT chỉ đặt một callback đơn giản.
2. Không cần mô phỏng thời gian, cancellation hoặc một queue nhiều task.
3. Test muốn xác minh việc **submit** và việc **thực thi callback** là hai giai đoạn khác nhau.

Nhưng nếu `submitter` có nhiều callback hoặc requeue, một fake queue sẽ dễ đọc hơn chuỗi captor và các lệnh gọi `run()` thủ công. Và phải nhớ **capture callback không đồng nghĩa task đã chạy**: chỉ sau `task.getValue().run()` mới được verify hiệu ứng của nội dung callback.

## 14. `Clock.fixed` không tự làm một task được chạy

Có một bẫy khi cả thời gian và scheduling cùng tồn tại:

```java
Clock clock = Clock.fixed(
        Instant.parse("2026-03-18T10:00:00Z"),
        ZoneOffset.UTC);
```

Clock này cho một **thời điểm ổn định**, nhưng không điều khiển `ScheduledExecutorService` thật. Nếu scheduler đang dùng timer/clock nội bộ của nó, thay `Clock` được inject vào SUT **không tự làm lệnh `schedule(..., 10, MINUTES)` chạy ngay**.

Cần phân biệt:

- **Đọc thời gian hiện tại:** `Clock` / `Instant.now(clock)`.
- **Đặt callback sẽ chạy sau delay:** `DelayScheduler` hoặc `ScheduledExecutorService`.
- **Điều khiển thời gian ảo trong test:** fake scheduler có `advanceBy(...)`.
- **Kiểm tra timeout do thư viện/CompletableFuture quản lý:** xem cơ chế thời gian của chính API đó.

### Khi cần đồng bộ Clock và scheduler ảo

Một hệ thống có luật “gửi email đúng khi `dueAt` được tính từ `Instant.now(clock)`” có thể cần **một nguồn virtual time chung**. Nếu test tăng thời gian scheduler nhưng `Clock.fixed` vẫn đứng yên, code đọc giờ trong callback có thể thấy thời gian “chưa tới hạn”.

Có hai hướng:

1. Dùng một fake `MutableClock` cùng được điều khiển bởi test và scheduler.
2. Thiết kế abstraction `TimeSource + Scheduler` dùng chung một đồng hồ ảo để bảo đảm đồng bộ.

Đừng tự ý ghép một `Clock.fixed` với scheduler thật rồi coi đó là virtual time hoàn chỉnh.

## 15. `thenApply` và `thenApplyAsync` không giống nhau

Khi chuỗi `CompletableFuture` có nhiều giai đoạn, nơi thực thi phụ thuộc API bạn chọn:

```java
CompletableFuture<String> first =
        CompletableFuture.supplyAsync(
                () -> "BOOK", executor);

CompletableFuture<String> transformed =
        first.thenApply(String::toLowerCase);
```

`thenApply(...)` không yêu cầu một executor mới. Tùy trạng thái hoàn tất, action có thể chạy trên thread hoàn tất giai đoạn trước hoặc thread đăng ký callback nếu future đã hoàn thành. Đừng viết test dựa vào giả định mỗi `thenApply` tạo task riêng.

Với `thenApplyAsync(...)`:

```java
CompletableFuture<String> transformed =
        first.thenApplyAsync(
                String::toLowerCase, executor);
```

bạn đã **chỉ định executor cho giai đoạn tiếp theo**. ManualExecutor có thể nhận thêm một task:

```text
Bắt đầu:      1 task supplyAsync
runNext():    supplyAsync hoàn tất, thenApplyAsync được enqueue
runNext():    thenApplyAsync hoàn tất
```

Đây là lý do không nên cố định `pendingCount() == 1` cho **toàn bộ** chuỗi nếu implementation hợp lệ có thể enqueue thêm giai đoạn. Hãy khẳng định trạng thái nghiệp vụ và số task khi số task đó là phần hợp đồng cần kiểm tra.

### Đừng mặc định mọi continuation dùng executor đã inject

Nếu code gọi `thenApplyAsync(fn)` **không truyền executor**, stage đó có thể sử dụng executor mặc định, vượt ra ngoài manual queue. Để kiểm soát toàn bộ pipeline, cần xem **tất cả điểm gọi `*Async(...)`** và truyền executor thích hợp ở những nơi hợp đồng yêu cầu.

## 16. Timeout, retry và `CompletableFuture.orTimeout`

Một trường hợp hay bị nhầm là:

```java
CompletableFuture<Result> result =
        callExternalService().orTimeout(
                5, TimeUnit.SECONDS);
```

`orTimeout` sử dụng cơ chế hẹn giờ của `CompletableFuture`/JDK. Việc inject một `Clock.fixed` vào service **không đồng nghĩa** bạn đã điều khiển đồng hồ của `orTimeout`. Tương tự, `CompletableFuture.delayedExecutor(...)` có logic scheduling riêng; nếu test dùng API đó trực tiếp, ManualExecutor thông thường chưa chắc điều khiển được deadline.

Nếu hệ thống cần test **timeout hoặc retry sau một khoảng thời gian** mà không đợi thực, hãy tách rõ timeout/scheduler thành seam:

```java
interface RetryScheduler {
    Cancellation retryAfter(
            Runnable operation, Duration delay);
}
```

SUT quyết định **khi nào và có được retry không**; scheduler xác định **khi nào callback retry chạy**. Fake virtual-time có thể kiểm tra:

- Trước 5 giây chưa retry.
- Đúng 5 giây mới retry lần đầu.
- Nếu thành công, không còn retry được lên lịch.
- Nếu đã cancel, callback không chạy.
- Nếu đạt số lần tối đa, dừng và trả lỗi có ý nghĩa.

**Không dùng `verify(timeout(500))` như giải pháp mặc định để kiểm thử chính sách chờ 5 giây.** `timeout(...)` của Mockito đợi invocation trong thời gian thực; nó không thay đổi scheduler và vẫn chịu ảnh hưởng lịch CPU.

## 17. Test điều phối xác định khác test đa luồng thật

ManualExecutor và ManualDelayScheduler mang lại tính xác định bằng cách **không chạy song song**. Điều đó rất tốt cho logic nghiệp vụ, nhưng có các giới hạn.

| Vấn đề | Manual executor/scheduler | Test chạy thread thật |
| --- | --- | --- |
| Logic đúng theo thứ tự đã kiểm soát | Rất phù hợp. | Có thể, nhưng khó tái lập hơn. |
| Không có hiệu ứng trước khi task được kích hoạt | Dễ assert chính xác. | Phụ thuộc thời điểm task thực sự được lên lịch. |
| Delay/cancellation theo thời gian ảo | Fake scheduler là lựa chọn phù hợp. | Có thể cần thời gian thực, dễ chậm/flaky. |
| Data race giữa hai worker | **Không kiểm tra được.** | Có thể phát hiện với stress/concurrency test thích hợp. |
| Deadlock do lock hoặc blocking thật | Thường không phát hiện. | Cần bài test có worker thực, timeout bảo vệ. |
| Thread-local transaction/security/MDC context | Có thể bị che do chạy cùng thread test. | Cần integration test đúng thread/transaction context. |
| Tải, backpressure, queue capacity của pool | Fake đơn giản không mô phỏng. | Cần test pool/queue cấu hình thật. |
| Tính đúng của `ScheduledExecutorService` adapter | Không tự kiểm tra adapter. | Test adapter/tích hợp riêng nếu quan trọng. |

### `happens-before` và quan sát trạng thái

Khi code thật chạy đa luồng, việc một thread cập nhật biến và thread khác đọc lại **cần quy tắc visibility** của Java Memory Model. Dùng một biến boolean thường không có đồng bộ hóa để “đợi task xong” là nguy hiểm.

`CompletableFuture`/`Future` cung cấp cơ chế hoàn tất để caller chờ; các primitive như `CountDownLatch`, `BlockingQueue`, `Semaphore` hoặc đồng bộ hóa phù hợp giúp thiết lập thứ tự và visibility có thể lý giải được.

**Mockito verification không tự thay thế cơ chế đồng bộ hóa đa luồng**. Nếu verify trước khi Future hoàn tất, bạn vẫn có race. Không nên đồng thời reset/stub một mock trong khi task ở thread khác đang sử dụng mock đó.

## 18. Khi bắt buộc thử executor thật: chờ kết thúc có giới hạn

Một ví dụ nhỏ với executor thật:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

@Test
void test_thread_pool_real() throws Exception {
    ExecutorService executor =
            Executors.newSingleThreadExecutor();

    try {
        Future<Integer> result =
                executor.submit(() -> 2 + 3);

        // Giới hạn thời gian chờ để tránh test treo vô hạn.
        assertEquals(5, result.get(2, TimeUnit.SECONDS));
    } finally {
        executor.shutdownNow();
    }
}
```

Đoạn này chỉ là **minh họa integration về thread pool**, không phải test orchestration của ví dụ mục 7. Dùng `get(timeout)` giúp thất bại có giới hạn. `shutdownNow()` yêu cầu dừng các task có thể interrupt, nhưng **không bảo đảm lập tức kết thúc mọi task** nếu chúng bỏ qua interrupt; với resource quan trọng cần chính sách `awaitTermination` phù hợp.

### Nếu cần kiểm tra hai thread thực sự chồng lấp

Dùng các cổng đồng bộ như `CountDownLatch` để dựng tình huống thay vì `Thread.sleep(...)`:

```java
CountDownLatch started = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

Future<?> task = pool.submit(() -> {
    started.countDown();

    if (!release.await(2, TimeUnit.SECONDS)) {
        throw new IllegalStateException("not released");
    }
    return null;
});

assertTrue(started.await(2, TimeUnit.SECONDS));

// Đến đây biết task đã vào đoạn chờ.
release.countDown();
task.get(2, TimeUnit.SECONDS);
```

Ví dụ giả định `pool` là `ExecutorService` đã tạo và sẽ được shutdown, test có khai báo `throws Exception` hoặc xử lý checked exceptions, các import `CountDownLatch` và `TimeUnit`. Khi dùng thật, cần đặt `release.countDown()` trong `finally` để không khóa task nếu assertion thất bại giữa chừng. `CountDownLatch` giúp test biết **mốc bắt đầu**, chứ không phải đoán bằng khoảng sleep.

## 19. Cancellation: hủy lịch, hủy future và interrupt là ba chuyện khác nhau

Ba khái niệm dễ bị lẫn:

1. **Hủy một task chưa chạy trong scheduler fake**: `Cancellation.cancel()` có thể đảm bảo callback không được gọi vì fake kiểm tra flag.
2. **`CompletableFuture.cancel(...)`**: đánh dấu tương lai hoàn tất theo hướng cancellation; **không thể mặc định suy ra công việc đang chạy bị interrupt hoặc side effect đã dừng**.
3. **`Future.cancel(true)`** của một task trong `ExecutorService`: yêu cầu hủy và có thể cố interrupt worker; code phải hợp tác với interruption và có thể vẫn đã tạo một số hiệu ứng.

Vì thế một test:

```java
future.cancel(true);
verifyNoInteractions(payment);
```

không phải bằng chứng tổng quát rằng một payment đang chạy trên worker sẽ **không bao giờ được gọi**. Có thể payment đã được gửi trước khi cancellation xảy ra; hoặc task chưa nhận được tín hiệu hủy.

Nếu chính sách nghiệp vụ yêu cầu **không xử lý tác vụ đã hủy**, SUT cần có state/cancellation token, điểm kiểm tra trước side effect và cơ chế xử lý race. Dùng fake scheduler để test **cancel-before-run** là một nhánh; concurrency test thật hoặc kiểm thử giao thức tích hợp cần bảo vệ **cancel-during-run** nếu quan trọng.

## 20. Spring `@Async` và executor của framework

Trong ứng dụng Spring, `@Async` thường chạy qua proxy/interceptor và executor do framework cấu hình. Một unit test tạo SUT bằng `new` **không kiểm tra proxy `@Async`**. Ngược lại, Spring context test có thể nhận bean được proxy hóa, và lời gọi qua proxy mới kiểm tra wiring đúng.

Hướng thực hành:

- Nếu muốn test **logic tác vụ**, tách nó vào service thuần có `Executor`/dependency inject, dùng ManualExecutor hoặc direct executor.
- Nếu muốn test **`@Async` thực sự sử dụng executor cấu hình**, có một Spring integration test nhỏ, dùng executor test hoặc quan sát completion theo hợp đồng.
- Nếu cần test **propagation của security context, MDC hoặc transaction**, dùng test chạy qua proxy và thread thật theo cấu hình; fake chạy trên thread test có thể bỏ qua bug mất context.
- Không mặc định `Mockito.verify(service)` hợp lệ trên Spring AOP proxy thông thường; verify các mock ở ranh giới hoặc kết quả công khai.

Không dùng `@SpringBootTest` cho mọi logic test chỉ vì ứng dụng có Spring. Chọn tầng test theo phần hành vi bạn đang muốn bảo vệ.

## 21. Lựa chọn giữa mock executor, fake executor và pool thật

| Mục tiêu | Lựa chọn | Lý do |
| --- | --- | --- |
| Kiểm tra SUT gọi `execute` với một callback. | Mockito mock + `ArgumentCaptor<Runnable>`. | Gọn nếu chỉ có một callback, không cần lifecycle. |
| Kiểm tra task chưa chạy, sau đó mới chạy. | ManualExecutor. | Có queue và bước `runNext()` rõ ràng. |
| Kiểm tra hai task theo thứ tự điều khiển. | ManualExecutor với `runNext()`/`runAll()`. | Test tự chọn mốc thực thi. |
| Kiểm tra callback sau 10 phút và hủy trước hạn. | ManualDelayScheduler + `advanceBy`. | Không chờ thời gian thực. |
| Kiểm tra phép tính không phụ thuộc timing. | Direct executor `Runnable::run`. | Đơn giản, nhưng không giả lập pending. |
| Kiểm tra thread pool thật và shutdown. | `ExecutorService` thật, giới hạn timeout và cleanup. | Kiểm tra cơ chế thread/lifecycle. |
| Kiểm tra race/deadlock/context propagation. | Concurrency/integration test với đồng bộ hóa rõ. | Fake tuần tự không đủ. |
| Kiểm tra retry/idempotency xuyên dịch vụ. | Fake clock/scheduler cho điều phối; contract test adapter. | Cần kết hợp cả logic và hiệu ứng ngoài. |

**Một nguyên tắc:** đừng chọn công cụ nặng hơn mục tiêu test. Mock một method đơn giản có thể đủ cho unit test nghiệp vụ; fake có queue sẽ cần thiết khi *thời điểm* là yêu cầu; pool thật cần thiết khi *concurrency* là yêu cầu.

## 22. Lỗi thường gặp và hướng sửa

| Anti-pattern | Hệ quả | Cách sửa |
| --- | --- | --- |
| SUT tự tạo `Executors.newCachedThreadPool()` trong method. | Test không điều khiển timing, có nguy cơ rò thread. | Inject executor; quản lý pool ở composition root. |
| `verify` ngay sau `supplyAsync(...)` với pool thật. | Race vì work có thể chưa chạy. | Chờ future completion hoặc dùng ManualExecutor. |
| Thêm `Thread.sleep(100)` trước verify. | Flaky, chậm và vẫn không có completion guarantee. | Đồng bộ bằng Future/latch hoặc fake scheduling. |
| Mock `Executor` mặc định rồi `join()`. | Task không chạy; future có thể treo. | Fake executor chạy task hoặc Answer chạy callback có chủ đích. |
| Dùng direct executor để kết luận đa luồng an toàn. | Code chạy cùng thread, không tạo race. | Test concurrency riêng. |
| Dùng `Clock.fixed` để mong task scheduled thực tự đến hạn. | Clock không tự kích hoạt scheduler. | Fake scheduler virtual time. |
| Coi `isDone() == true` là thành công. | Future cũng có thể hoàn tất ngoại lệ/cancel. | `join/get` và kiểm tra kết quả/cause. |
| Bắt exception đồng bộ cho lỗi trong supplier. | Lỗi thực nằm trong future. | `assertThrows(CompletionException, future::join)`. |
| Để future chưa hoàn tất khi test kết thúc. | Invocation có thể xuất hiện sau verify, rò task. | Drain manual queue hoặc chờ completion có giới hạn. |
| Dùng `verify(timeout(...))` thay cho kiểm soát scheduler. | Vẫn phụ thuộc thời gian thực. | Inject scheduler và `advanceBy`. |
| Coi `cancel(true)` là bảo đảm side effect không xảy ra. | Cancellation có race/interrupt semantics khác nhau. | Thiết kế cancellation contract và test từng tình huống. |
| Reset mock trong khi worker vẫn chạy. | Mất stubbing/history hoặc tình trạng race. | Chờ mọi task kết thúc trước cleanup. |
| Dùng fake scheduler cho test `@Async` context propagation. | Chạy cùng thread nên che mất bug context. | Spring/concurrency integration test thật. |
| Verify toàn bộ task count nội bộ sau mỗi refactor. | Test giòn dù behavior đúng. | Chỉ khóa thời điểm/số task khi thuộc hợp đồng. |
| Quên shutdown executor pool tạo trong test. | Thread rò và suite khó kết thúc. | `finally`, shutdown và await nếu cần. |

## 23. Checklist thiết kế một unit test bất đồng bộ

1. **Xác định nguồn timing bất định:** executor, timer, retry, event loop hay scheduler của framework.
2. **Xác định mục tiêu:** logic nghiệp vụ, thời điểm bắt đầu, deadline, cancellation hay concurrency thật?
3. **Inject ranh giới thực thi** thay vì `new Thread`/`new ScheduledExecutorService` trong method nghiệp vụ.
4. **Tạo SUT thật**, mock/stub những cổng như repository, gateway hoặc event publisher.
5. **Chọn direct, manual hoặc virtual scheduler** theo mục tiêu; đừng dùng một loại cho mọi test.
6. **Với manual executor, assert trạng thái trước `runNext`** nếu “chưa chạy” là phần hợp đồng.
7. **Drain task trước assertion kết quả cuối**; không gọi `join` lên future chưa có ai thực thi nếu sẽ gây treo.
8. **Phân biệt lỗi sync và async:** lỗi validation/rejection khi submit khác lỗi trong supplier.
9. **Assert giá trị/exception do SUT tạo**, không chỉ verify `executor.execute(...)`.
10. **Verify hiệu ứng quan trọng sau khi task hoàn tất**, ví dụ lưu trước khi phát event.
11. **Dùng `ArgumentCaptor` cho callback hoặc request khi cần**, không ràng buộc mọi chi tiết implementation.
12. **Với delay, dùng `advanceBy(Duration)`**; kiểm tra trước hạn, đúng hạn và sau cancellation.
13. **Không nhầm `Clock.fixed` với virtual scheduler**, nhất là khi code vừa đọc giờ vừa lập lịch.
14. **Nếu pipeline có `*Async` nhiều stage**, xác định từng stage dùng executor nào.
15. **Đối với concurrency thật**, dùng latch/Future với timeout và test thread visibility/race riêng.
16. **Quản lý vòng đời resource:** shutdown pool mà test sở hữu, không shutdown pool dùng chung được inject.
17. **Không để task chạy sau khi test đã kết thúc** hoặc stubbing/reset mock khi task còn chạy.
18. **Không dùng strictness lenient diện rộng** để che invocation đến muộn; sửa timing và fixture.
19. **Rà soát cancellation semantics**: cancel-before-run, cancel-during-run và side effect đã commit khác nhau.
20. **Chọn verification tối thiểu gắn với hợp đồng**, để refactor thuật toán nội bộ không làm test giòn.

## 24. Câu hỏi tự kiểm tra

**1. Vì sao `verify(repository).save(...)` ngay sau `supplyAsync(...)` có thể thất bại dù SUT đúng?**  
Vì task có thể chưa bắt đầu trên executor khi test chạy verification. Chờ completion hoặc inject fake executor để kiểm soát thời điểm.

**2. Dùng `Thread.sleep(500)` có bảo đảm task đã chạy xong không?**  
Không. Thời gian và lịch CPU khác nhau giữa máy chạy test. Dùng Future, latch hoặc manual executor.

**3. `Executor direct = Runnable::run` có tạo thread khác không?**  
Không. Nó chạy callback đồng bộ trên thread gọi. Hữu ích cho logic thuần nhưng không kiểm tra concurrency.

**4. ManualExecutor với `execute(...)` chỉ enqueue giúp kiểm tra điều gì?**  
Giúp xác nhận trước khi `runNext` chưa có hiệu ứng và sau khi `runNext` logic nghiệp vụ mới thực thi.

**5. Nếu một Mockito mock `Executor` không có stubbing, `CompletableFuture.supplyAsync` có tự chạy supplier không?**  
Thông thường không. Mock method `execute` chỉ ghi lời gọi và không chạy `Runnable`; future có thể mãi pending.

**6. Lỗi trong supplier của `supplyAsync` sẽ được bắt bằng `assertThrows(IllegalStateException, () -> sut.createAsync(...))` không?**  
Không, nếu lỗi xảy ra sau khi scheduling thành công. Phải chạy task, rồi kiểm tra completion và ngoại lệ qua `future.join()` hoặc `get()`.

**7. `isDone()` bằng `true` có nghĩa future thành công không?**  
Không. Future có thể hoàn tất bình thường, ngoại lệ hoặc bị hủy. Cần đọc kết quả/cause theo hợp đồng.

**8. Vì sao test scheduler có `advanceBy(Duration.ofMinutes(10))` ổn định hơn đợi 10 phút thật?**  
Vì chính test điều khiển thời gian ảo và callback; không phụ thuộc timer/CPU bên ngoài.

**9. `Clock.fixed` có khiến một `ScheduledExecutorService` thực tự chạy task đến hạn không?**  
Không. Clock chỉ cấp thời điểm cho code đọc nó; scheduler có cơ chế thời gian riêng.

**10. `ArgumentCaptor<Runnable>` có thay thế được fake scheduler ảo không?**  
Chỉ khi cần thu và chạy một callback đơn giản. Nó không tự mô phỏng deadline, thứ tự đến hạn hay cancellation.

**11. Hủy một `CompletableFuture` có bảo đảm request thanh toán chưa từng được gửi không?**  
Không. Side effect có thể đã bắt đầu; việc hủy future không đảm bảo interrupt hoặc rollback tác vụ đã chạy.

**12. ManualExecutor có phát hiện data race giữa hai task chạy song song không?**  
Không. Nó chạy tuần tự trên thread test. Cần concurrency/integration test thật để kiểm tra race và visibility.

**13. Với `thenApplyAsync(fn, executor)`, manual queue có thể nhận thêm task sau khi supply stage hoàn tất không?**  
Có. Vì continuation async được lên lịch riêng trên executor. Đừng mặc định mọi pipeline chỉ có một task.

**14. Vì sao không nên gọi `verify(timeout(500))` để kiểm tra retry sau 5 giây?**  
Mockito timeout đợi thời gian thực, không điều khiển deadline và dễ flaky. Nên inject scheduler và tăng thời gian ảo.

**15. Khi dùng pool thật trong test, cần làm gì sau khi hoàn tất?**  
Shutdown pool do test sở hữu và, nếu cần, chờ termination có giới hạn. Không shutdown executor dùng chung do ứng dụng/framework quản lý.

**16. `verifyNoInteractions(payment)` trước `runNext` và sau `runNext` có cùng ý nghĩa không?**  
Không. Trước đó nó chứng minh task chưa tạo hiệu ứng. Sau đó nó chỉ hợp lệ nếu hợp đồng nhánh hiện tại thực sự cấm gọi payment.

**17. `MockitoExtension` nghiêm ngặt có thể báo lỗi gì nếu test stub một dependency nhưng không chạy task pending?**  
Stub có thể không được dùng, dẫn tới `UnnecessaryStubbingException` ở cuối test. Cần đảm bảo test drain/chờ công việc phù hợp thay vì bật lenient bừa.

**18. Vì sao unit test dùng fake executor vẫn cần một số test chạy thread thật?**  
Vì fake không mô phỏng mất thread-local context, race, deadlock, backpressure hay shutdown behavior của pool thực.

**19. Test hủy reminder đúng cách nên làm gì?**  
Schedule task, gọi `cancel()` trước deadline, tăng thời gian ảo quá hạn rồi xác nhận không gửi reminder. Trường hợp cancel-during-run cần hợp đồng và test khác.

**20. Nguyên tắc quan trọng nhất của bài học là gì?**  
**Đưa quyết định “khi nào chạy” ra khỏi logic nghiệp vụ để test điều khiển được.** Dùng executor/scheduler được inject và fake có kiểm soát cho orchestration; dùng concurrency test thật chỉ khi cần chứng minh hành vi đa luồng.

**Kết luận:** Inject `Executor` hoặc scheduler là một **thiết kế để kiểm thử được**, không chỉ một thủ thuật làm test chạy nhanh. `ManualExecutor` giúp phân biệt submit với execution và future completion; scheduler thời gian ảo giúp kiểm tra delay, thứ tự và cancellation không cần `Thread.sleep`. Kết hợp chúng với SUT thật, Mockito mock/stub tại ranh giới, JUnit assertion và verification vừa đủ sẽ tạo unit test bất đồng bộ **xác định, dễ chẩn đoán và ít giòn khi refactor**. Đồng thời, phải ghi nhớ rằng fake tuần tự không chứng minh thread safety, transaction context propagation hay hiệu ứng của executor thực: những bảo đảm đó cần test tích hợp hoặc concurrency test riêng.
