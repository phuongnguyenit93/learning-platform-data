# Phân biệt lời gọi bất đồng bộ với công việc hoàn thành

## Mục tiêu học tập

Một phương thức có tên `sendAsync(...)` có thể **trả về ngay**, trong khi việc gửi dữ liệu vẫn đang chờ hàng đợi, chạy trên thread khác hoặc đợi phản hồi từ dịch vụ ngoài. Trong unit test Java, việc `verify(mock).sendAsync(...)` thành công chỉ chứng minh **một lời gọi đã xảy ra trên mock**. Nó không tự chứng minh công việc đã hoàn thành, thành công hay được hệ thống bên ngoài ghi nhận.

Trong chương **Bất đồng bộ và đa luồng** của module thực hành test double và Mockito, bài này giúp bạn:

- Phân biệt ba mốc: **đã gọi API**, **đã bắt đầu/chuyển giao công việc**, **đã hoàn thành công việc**.
- Hiểu `CompletableFuture` biểu thị trạng thái thành công, thất bại hoặc hủy, không chỉ là một giá trị trả về.
- Dùng Mockito `when(...).thenReturn(pendingFuture)`, `verify(...)` và assertion để tách biệt **lời gọi** với **kết quả cuối cùng**.
- Viết test xác định bằng một `CompletableFuture` do test kiểm soát hoặc một `Executor` có hàng đợi thủ công, thay vì dựa vào `Thread.sleep(...)`.
- Kiểm thử đường đi thành công, exception, input sai và những side effect chỉ nên xuất hiện khi công việc hoàn tất.
- Biết giới hạn của `verify(timeout(...))`, `Future.isDone()`, `join()` và các lời gọi qua nhiều thread.
- Tránh test dễ vỡ khi refactor bằng cách kiểm tra **hợp đồng hoàn tất** và các tương tác thực sự có ý nghĩa nghiệp vụ.

## 1. “Đã gọi” không đồng nghĩa “đã hoàn thành”

Giả sử service có API:

```java
CompletableFuture<String> sendAsync(String recipient, String body);
```

Một lời gọi có thể tạo ra chuỗi sự kiện như sau:

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as Service thật
    participant G as Async gateway mock / adapter
    participant W as Worker / hệ thống ngoài
    T->>S: notifyAsync(request)
    S->>G: sendAsync(recipient, body)
    G-->>S: CompletableFuture đang pending
    S-->>T: CompletableFuture kết quả đang pending
    Note over T,S: verify(sendAsync) đã có thể PASS
    W-->>G: Hoàn tất hoặc báo lỗi
    G-->>S: Complete future
    S-->>T: Future thành công / lỗi
```

Các mốc này không phải lúc nào cũng trùng nhau:

| Mốc | Quan sát tiêu biểu | Điều **chưa thể** kết luận |
|---|---|---|
| **Lời gọi đã xảy ra** | `verify(gateway).sendAsync(...)` | Gateway đã xử lý, trả kết quả hay gửi thành công |
| **Tác vụ đã được lên lịch** | `executor.execute(task)` đã nhận một `Runnable` | Runnable đã bắt đầu chạy |
| **Tác vụ đã bắt đầu** | Worker đi vào đoạn xử lý | Công việc đã xong hoặc không thể thất bại |
| **Stage thành công** | `future.join()` trả giá trị, hoặc `get(...)` trả về | Một hệ thống ngoài khác đã commit, trừ khi hợp đồng stage bảo đảm điều ấy |
| **Stage thất bại** | `join()` ném `CompletionException` | Mọi side effect trước đó đã được hoàn tác |

**Điểm mấu chốt:** tên phương thức có hậu tố `Async` mô tả giao diện bất đồng bộ, **không bảo đảm** mỗi lời gọi luôn chạy trên thread mới. Một `CompletableFuture` đã hoàn thành có thể khiến callback không gắn hậu tố `Async` chạy ngay trong thread gọi.

## 2. Chọn mốc cần kiểm tra theo hợp đồng nghiệp vụ

Trước khi viết test, hãy xác định yêu cầu chính xác:

- “Service phải **gửi yêu cầu** tới cổng thông báo” → `verify` lời gọi gateway có thể phù hợp.
- “Service chỉ ghi audit **sau khi gateway xác nhận**” → cần điều khiển future pending, kiểm tra **chưa audit**, sau đó complete future và kiểm tra **đã audit**.
- “Caller nhận một future chỉ hoàn thành khi cả gửi và audit thành công” → phải kiểm tra **future mà service trả về**, không chỉ future do mock gateway trả về.
- “Một thông báo đã nằm trong message broker thật” → mock không đủ; cần integration/contract test cho adapter và broker.

Trong nhiều ứng dụng, việc gửi một yêu cầu và việc nhận kết quả là hai sự kiện riêng. Nếu test chỉ verify rằng `sendAsync(...)` đã được gọi, lỗi bỏ qua callback hoàn tất có thể không bị phát hiện.

## 3. SUT mẫu: gửi thông báo rồi mới ghi audit

Ví dụ dùng Java 17+, JUnit Jupiter và Mockito. Ta giữ `NotificationService` là **đối tượng thật**, mock hai phụ thuộc ngoài:

```java
import java.util.concurrent.CompletableFuture;

record DeliveryRequest(String recipient, String body) {}

record DeliveryReceipt(
    String recipient, String body, String messageId
) {}

interface AsyncTransport {
    CompletableFuture<String> sendAsync(String recipient, String body);
}

interface DeliveryAudit {
    void record(DeliveryReceipt receipt);
}
```

Giả định hợp đồng: `AsyncTransport.sendAsync(...)` trả về một future hoàn tất thành công với `messageId` **sau khi transport xác nhận việc gửi**. Future này có thể chưa hoàn tất khi phương thức trả về.

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;

final class NotificationService {
    private final AsyncTransport transport;
    private final DeliveryAudit audit;

    NotificationService(AsyncTransport transport, DeliveryAudit audit) {
        this.transport = Objects.requireNonNull(transport);
        this.audit = Objects.requireNonNull(audit);
    }

    CompletableFuture<DeliveryReceipt> notifyAsync(
            DeliveryRequest request) {
        if (request == null
                || request.recipient() == null
                || request.recipient().isBlank()
                || request.body() == null
                || request.body().isBlank()) {
            throw new IllegalArgumentException("Invalid notification");
        }

        CompletableFuture<String> sent = transport.sendAsync(
            request.recipient(), request.body()
        );

        return sent.thenApply(messageId -> {
            DeliveryReceipt receipt = new DeliveryReceipt(
                request.recipient(), request.body(), messageId
            );
            audit.record(receipt);
            return receipt;
        });
    }
}
```

Ba đặc điểm đáng chú ý:

1. `transport.sendAsync(...)` được gọi **trong lúc** `notifyAsync(...)` thực thi. Sau lời gọi đó, `notifyAsync` có thể trả về một future **chưa hoàn tất**.
2. `thenApply(...)` chỉ xử lý kết quả khi future `sent` thành công; khi ấy nó tạo receipt, gọi audit, rồi trả receipt.
3. Future mà `NotificationService` trả về là **future của bước `thenApply`**, nên nó biểu thị cả bước tạo receipt và việc gọi `audit.record(...)` hoàn tất bình thường. Nếu audit ném exception, future kết quả cũng hoàn tất theo hướng lỗi.

`DeliveryAudit.record` là phương thức `void` đồng bộ trong ví dụ. Nếu nó chỉ đẩy một message sang hàng đợi và lập tức trở về, việc future hoàn tất **không chứng minh** downstream đã xử lý message ấy.

## 4. Test quan trọng nhất: future còn pending dù lời gọi đã xảy ra

Thay vì để Mockito trả ngay `CompletableFuture.completedFuture(...)`, ta tạo một future **chưa hoàn tất** để tự chọn thời điểm gateway phản hồi.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class NotificationServiceTest {
    @Mock AsyncTransport transport;
    @Mock DeliveryAudit audit;
    private NotificationService service;

    @BeforeEach
    void setUp() {
        service = new NotificationService(transport, audit);
    }

    @Test
    void invocationCanHappenBeforeCompletion() {
        // Given: gateway chưa xác nhận việc gửi.
        CompletableFuture<String> pending = new CompletableFuture<>();
        when(transport.sendAsync("an@example.com", "Chào An"))
            .thenReturn(pending);

        // When: gọi SUT thật.
        CompletableFuture<DeliveryReceipt> result =
            service.notifyAsync(
                new DeliveryRequest("an@example.com", "Chào An")
            );

        // Then, pha 1: đã gọi gateway nhưng chưa xong công việc.
        verify(transport).sendAsync("an@example.com", "Chào An");
        assertFalse(result.isDone());
        verifyNoInteractions(audit);

        // Test chủ động phát tín hiệu hoàn thành của gateway.
        assertTrue(pending.complete("MSG-42"));

        // Then, pha 2: stage của service hoàn tất với receipt đúng.
        DeliveryReceipt expected =
            new DeliveryReceipt("an@example.com", "Chào An", "MSG-42");
        assertEquals(expected, result.join());
        verify(audit).record(expected);
        assertTrue(result.isDone());
    }
}
```

Ở pha 1, `verify(transport)` PASS, nhưng `result.isDone()` vẫn là `false`. **Đây chính là bằng chứng thực hành cho sự khác nhau giữa lời gọi và hoàn tất.**

Ở pha 2, `pending.complete("MSG-42")` kích hoạt bước phụ thuộc `thenApply`. `result.join()` đọc kết quả từ future do **SUT trả về**, và `verify(audit)` xác nhận side effect có ý nghĩa.

Test hoàn toàn xác định: không dùng timer, thread nền hoặc `Thread.sleep`. Future được điều khiển bởi chính test, nên `verifyNoInteractions(audit)` trước `complete` có ý nghĩa rõ ràng.

### Vì sao không chỉ stub `completedFuture`?

```java
when(transport.sendAsync("an@example.com", "Chào An"))
    .thenReturn(CompletableFuture.completedFuture("MSG-42"));
```

Cách này vẫn hợp lệ nếu chỉ muốn test **đường đi thành công**. Nhưng vì future đã hoàn tất, bước `thenApply` có thể chạy ngay, khiến test không quan sát được trạng thái **đã gọi nhưng chưa xong**. Hãy dùng một future pending nếu yêu cầu là chứng minh đúng thứ tự thời điểm.

## 5. Test thất bại bất đồng bộ: gọi được gateway không có nghĩa gửi thành công

Một lời gọi `sendAsync(...)` có thể trả future rồi **thất bại về sau**. Với Java 17, test có thể dùng `completeExceptionally` để mô phỏng điều này.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.io.IOException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import org.junit.jupiter.api.Test;

// Thêm phương thức này vào NotificationServiceTest ở mục 4.
@Test
void futureFailsWhenTransportFailsLater() {
    CompletableFuture<String> pending = new CompletableFuture<>();
    when(transport.sendAsync("an@example.com", "Chào An"))
        .thenReturn(pending);

    CompletableFuture<DeliveryReceipt> result =
        service.notifyAsync(
            new DeliveryRequest("an@example.com", "Chào An")
        );

    verify(transport).sendAsync("an@example.com", "Chào An");
    assertTrue(pending.completeExceptionally(
        new IOException("Transport unavailable")
    ));

    CompletionException error = assertThrows(
        CompletionException.class,
        result::join
    );
    IOException cause =
        assertInstanceOf(IOException.class, error.getCause());
    assertEquals("Transport unavailable", cause.getMessage());
    verifyNoInteractions(audit);
    assertTrue(result.isCompletedExceptionally());
}
```

Ở đây:

- Lời gọi đến transport **đã xảy ra**, nên `verify(transport)` vẫn PASS.
- Future kết quả **không thành công**, mà `join()` ném `CompletionException` bao bọc lỗi gốc `IOException`.
- `audit.record(...)` không được gọi vì `thenApply` không chạy với kết quả transport thất bại.

`thenApply` không tự chạy nhánh xử lý thành công nếu future nguồn thất bại. Muốn xử lý lỗi hoặc fallback, SUT phải thể hiện hợp đồng đó một cách rõ ràng, chẳng hạn bằng `exceptionally`, `handle` hoặc `whenComplete`.

### `isDone()` không phải dấu hiệu thành công

`CompletableFuture.isDone()` trả `true` khi future đã **kết thúc theo một trạng thái**: thành công, thất bại hoặc bị hủy. Nó **không đồng nghĩa** với việc có giá trị thành công.

| Trạng thái | `isDone()` | Cách quan sát |
|---|---|---|
| Chưa hoàn tất | `false` | Chờ tín hiệu có kiểm soát; không `join()` vô thời hạn |
| Thành công | `true` | `join()` trả kết quả |
| Hoàn tất với exception | `true` | `join()` thường ném `CompletionException` |
| Bị hủy | `true` | `isCancelled()` là `true`; `join()` có thể ném `CancellationException` |

Với stage dẫn xuất, hành vi truyền hủy hoặc lỗi có thể khác stage nguồn. Đừng giả định `cancel()` một future con sẽ **tự dừng tác vụ I/O thật hoặc ngắt worker thread**; điều đó phụ thuộc API và cách adapter triển khai.

## 6. Test validation: đừng tạo công việc nếu input sai

`notifyAsync` được thiết kế để **ném `IllegalArgumentException` đồng bộ** khi input không hợp lệ, trước khi lấy future từ transport. Test cần bảo vệ ranh giới đó:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

// Thêm vào NotificationServiceTest của mục 4.
@Test
void invalidRequestDoesNotStartAsyncWork() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.notifyAsync(
            new DeliveryRequest(" ", "Chào An")
        )
    );
    verifyNoInteractions(transport, audit);
}
```

**Lưu ý về hợp đồng API:** không phải API bất đồng bộ nào cũng ném exception đồng bộ cho validation. Một số thiết kế trả `CompletableFuture.failedFuture(...)` thay vì throw. Test phải theo **hợp đồng đã chọn**, tránh vừa mong synchronous throw vừa mong future thất bại cho cùng điều kiện nếu production không định nghĩa như thế.

Không stub `transport` trong test validation: nếu nhánh input sai không gọi dependency, stubbing sẽ thừa và `MockitoExtension` ở chế độ `STRICT_STUBS` có thể báo `UnnecessaryStubbingException`.

## 7. Bẫy thứ hai: đã đưa task vào hàng đợi chưa có nghĩa task đã chạy

Đến đây ta điều khiển **phản hồi từ một dependency bất đồng bộ**. Một trường hợp khác là chính SUT tự lên lịch công việc lên `Executor`.

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

interface EventSink {
    void publish(String event);
}

final class AsyncEventService {
    private final Executor executor;
    private final EventSink sink;

    AsyncEventService(Executor executor, EventSink sink) {
        this.executor = Objects.requireNonNull(executor);
        this.sink = Objects.requireNonNull(sink);
    }

    CompletableFuture<Void> publishAsync(String event) {
        if (event == null || event.isBlank()) {
            throw new IllegalArgumentException("Invalid event");
        }
        return CompletableFuture.runAsync(
            () -> sink.publish(event),
            executor
        );
    }
}
```

Ở đây `publishAsync` giao một tác vụ cho `Executor`. Future được trả về chỉ hoàn tất bình thường khi `sink.publish(event)` **trở về không ném lỗi**. Nếu `sink.publish` ném exception, future hoàn tất theo hướng thất bại.

Nhưng nếu test dùng thread pool thật, thời điểm worker nhận task phụ thuộc lịch chạy của hệ điều hành; rất khó viết assertion ở thời điểm **sau khi xếp hàng nhưng trước khi chạy** mà không có cơ chế đồng bộ thích hợp.

## 8. Fake `Executor` có hàng đợi: test xác định từng mốc

Ta tạo một fake `Executor` chỉ lưu các `Runnable`, **chưa thực thi chúng**. Test có thể tự gọi `runNext()` để kích hoạt công việc tại thời điểm đã chọn.

```java
import java.util.ArrayDeque;
import java.util.Objects;
import java.util.Queue;
import java.util.concurrent.Executor;

final class QueuedExecutor implements Executor {
    private final Queue<Runnable> jobs = new ArrayDeque<>();

    @Override
    public void execute(Runnable job) {
        jobs.add(Objects.requireNonNull(job));
    }

    int queuedCount() {
        return jobs.size();
    }

    void runNext() {
        Runnable next = jobs.poll();
        if (next == null) {
            throw new IllegalStateException("No queued task");
        }
        next.run();
    }
}
```

`QueuedExecutor` là **fake có trạng thái**, không phải Mockito mock. Nó mô phỏng hành vi xếp hàng ở mức tối thiểu để test biết **chưa có task nào chạy** khi queue còn đầy.

**Unit test với Mockito mock cho side effect:**

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

class AsyncEventServiceTest {
    @Test
    void queuedTaskIsNotYetCompletedWork() {
        QueuedExecutor executor = new QueuedExecutor();
        EventSink sink = mock(EventSink.class);
        AsyncEventService service = new AsyncEventService(executor, sink);

        // When: API đã trả về future sau khi lên lịch.
        CompletableFuture<Void> result =
            service.publishAsync("ORDER_CREATED");

        // Then, pha 1: job đã xếp hàng, chưa thực thi.
        assertEquals(1, executor.queuedCount());
        assertFalse(result.isDone());
        verifyNoInteractions(sink);

        // Chủ động cho đúng một job chạy.
        executor.runNext();

        // Then, pha 2: job đã chạy và future hoàn tất.
        result.join();
        assertTrue(result.isDone());
        assertEquals(0, executor.queuedCount());
        verify(sink).publish("ORDER_CREATED");
    }
}
```

Test này phân biệt **lên lịch** và **hoàn tất**, không cần tạo thread thật. `runNext()` chạy trên **chính thread của test**, vì vậy bài kiểm tra xác minh thứ tự nhân quả do executor quyết định, **không phải** thử nghiệm về thread safety hay parallelism.

Đây là ví dụ chọn test double đúng mục đích: `QueuedExecutor` để quan sát trạng thái xếp hàng; Mockito mock `EventSink` để kiểm chứng lời gọi side effect; `AsyncEventService` vẫn chạy code thật.

## 9. Một lỗi thiết kế nguy hiểm: trả future đã hoàn tất quá sớm

Xem cách viết **sai khi hợp đồng hứa chờ công việc hoàn tất**:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

final class BrokenAsyncEventService {
    private final Executor executor;
    private final EventSink sink;

    BrokenAsyncEventService(Executor executor, EventSink sink) {
        this.executor = executor;
        this.sink = sink;
    }

    CompletableFuture<Void> publishAsync(String event) {
        executor.execute(() -> sink.publish(event));

        // Sai hợp đồng: future này chỉ nói việc xếp hàng đã xong.
        return CompletableFuture.completedFuture(null);
    }
}
```

Test ở mục 8 — đặc biệt `assertFalse(result.isDone())` ngay sau khi xếp hàng — **phải thất bại** nếu thay SUT bằng phiên bản này. `completedFuture(null)` đã hoàn tất trước khi `QueuedExecutor` chạy job, nên người gọi có thể ngộ nhận việc publish thành công.

Không phải mọi API “fire-and-forget” đều phải trả future chờ đến cuối; nhưng **nếu chữ ký trả `CompletableFuture<Void>` được dùng để báo kết quả xử lý**, hợp đồng cần mô tả rõ future đó đại diện cho bước nào. Đặt tên hoặc kiểu trả về mơ hồ sẽ khiến caller, retry policy và test hiểu sai ý nghĩa completion.

## 10. Task thất bại: future hoàn tất với lỗi, không phải thành công

Với `AsyncEventService` thật dùng `CompletableFuture.runAsync`, lỗi từ `sink.publish` được phản ánh trong future:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import org.junit.jupiter.api.Test;

// Thêm vào AsyncEventServiceTest của mục 8.
@Test
void futureFailsWhenScheduledTaskThrows() {
    QueuedExecutor executor = new QueuedExecutor();
    EventSink sink = mock(EventSink.class);
    doThrow(new IllegalStateException("publisher unavailable"))
        .when(sink).publish("ORDER_CREATED");

    CompletableFuture<Void> result =
        new AsyncEventService(executor, sink)
            .publishAsync("ORDER_CREATED");

    executor.runNext();

    CompletionException error = assertThrows(
        CompletionException.class,
        result::join
    );
    assertEquals(
        "publisher unavailable",
        error.getCause().getMessage()
    );
    assertTrue(result.isCompletedExceptionally());
    verify(sink).publish("ORDER_CREATED");
}
```

`verify(sink)` vẫn PASS vì lời gọi đã xảy ra. Nhưng future **thất bại**, nên đây không phải trường hợp publish thành công. Việc test `result.join()` sau `runNext()` là an toàn vì fake executor đã xử lý job một cách xác định.

Nếu audit hoặc publisher thật không có hợp đồng `void` đồng bộ, completion của `runAsync` chỉ chứng minh callback đã trở về; nó vẫn chưa chắc chứng minh dữ liệu đã được hệ thống ngoài commit.

## 11. Đợi future đúng cách, không dựa vào `Thread.sleep`

Một test không chắc chắn thường được viết như sau:

```java
service.publishAsync("ORDER_CREATED");
Thread.sleep(100);
verify(sink).publish("ORDER_CREATED");
```

**Vì sao không nên làm?**

- Trên laptop nhanh, worker có thể chạy trước 100 ms; trên CI bận, nó có thể chạy chậm hơn.
- Test bị chậm ít nhất 100 ms ở mọi lần chạy, dù công việc xong ngay.
- `verify` chỉ nhìn lời gọi; ngay cả khi PASS, callback có thể còn các bước khác cần hoàn tất.
- Nếu background task lỗi, lỗi có thể không được phản ánh trong test vì test không quan sát future.

Nếu phải dùng một executor thật trong một bài test, hãy chờ **future do SUT trả về** với timeout hợp lý và giải phóng tài nguyên:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class AsyncEventWithRealExecutorTest {
    @Test
    void waitsForServiceStageBeforeVerifying() throws Exception {
        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            EventSink sink = mock(EventSink.class);
            AsyncEventService service = new AsyncEventService(pool, sink);

            CompletableFuture<Void> finished =
                service.publishAsync("ORDER_CREATED");

            // Chờ stage do service trả về, có giới hạn thời gian.
            finished.get(2, TimeUnit.SECONDS);
            verify(sink).publish("ORDER_CREATED");
        } finally {
            pool.shutdownNow();
        }
    }
}
```

`get(timeout, unit)` trả về nếu future thành công, ném `ExecutionException` nếu công việc lỗi, `TimeoutException` nếu chưa hoàn tất đúng thời hạn và có thể bị ngắt bằng `InterruptedException`. Giới hạn thời gian giúp test không treo vô hạn; **không biến một lịch thực thi song song thành xác định tuyệt đối**. Thời gian chờ phải phù hợp môi trường và không nên được dùng thay cho việc điều khiển executor khi unit test có thể làm như vậy.

Đừng quên đóng hoặc shutdown các `ExecutorService` do test tạo. Thread tồn đọng có thể làm các test khác nhiễu hoặc giữ tiến trình chạy sau khi test đã kết thúc.

## 12. `verify(timeout(...))` của Mockito có giới hạn gì?

Mockito có chế độ verification theo thời gian, ví dụ:

```java
import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;

verify(sink, timeout(500)).publish("ORDER_CREATED");
```

Ý nghĩa: Mockito chờ/poll trong tối đa khoảng thời gian chỉ định để một lời gọi **khớp verification** xuất hiện; khi đáp ứng, verification có thể PASS **trước khi** toàn bộ xử lý bất đồng bộ kết thúc.

| Công cụ | Nó quan sát điều gì? | Có chứng minh công việc hoàn tất không? |
|---|---|---|
| `verify(mock).method(...)` | Lời gọi mock đã xảy ra | **Không** |
| `verify(mock, timeout(ms)).method(...)` | Lời gọi mock xảy ra trong thời hạn | **Không** |
| `verify(mock, after(ms)).method(...)` | Trạng thái lời gọi theo điều kiện verification sau khoảng chờ | **Không** |
| `future.isDone()` | Future đã hoàn tất theo một trạng thái | **Không bảo đảm thành công** |
| `future.join()` | Đọc kết quả stage hoặc nhận exception | **Có**, cho stage mà future biểu diễn |
| `future.get(timeout, unit)` | Đọc kết quả stage trong thời hạn giới hạn | **Có**, cho stage đó nếu thành công |

`verify(timeout(...))` có ích trong một số test tương tác eventual, nhưng nó **không thay thế** việc assert future completion. Trên môi trường tải cao, timeout quá ngắn vẫn tạo test flaky. Chỉ chọn công cụ này khi chính việc một lời gọi **xuất hiện trong khoảng thời gian** là hợp đồng muốn kiểm tra.

Lưu ý `after(ms)` và `timeout(ms)` có cách chờ khác nhau; đừng dùng chúng như hai cách viết tương đương. Với yêu cầu “chỉ được gọi đúng một lần”, verification tại một thời điểm cũng không chứng minh sẽ **không có lời gọi thứ hai trong tương lai** nếu worker vẫn đang chạy.

## 13. `thenApply`, `thenCompose` và “hoàn tất quá sớm” trong pipeline

Một pipeline có thể chứa nhiều công việc bất đồng bộ nối tiếp. Nếu bước thứ hai trả **một future**, dùng `thenCompose` để future cuối chờ cả bước đó.

Ví dụ audit cũng bất đồng bộ:

```java
interface AsyncDeliveryAudit {
    CompletableFuture<Void> recordAsync(DeliveryReceipt receipt);
}
```

Giả sử một service khác có `transport` và `audit` kiểu `AsyncDeliveryAudit`. Cách ghép đúng:

```java
CompletableFuture<DeliveryReceipt> sentAndAudited =
    transport.sendAsync("an@example.com", "Chào An")
        .thenCompose(messageId -> {
            DeliveryReceipt receipt = new DeliveryReceipt(
                "an@example.com", "Chào An", messageId
            );
            return audit.recordAsync(receipt)
                .thenApply(ignored -> receipt);
        });
```

Lúc này `sentAndAudited` chỉ hoàn tất thành công sau khi future của `recordAsync` hoàn tất thành công.

Nếu dùng `thenApply` trực tiếp để trả `audit.recordAsync(receipt)`, kết quả có thể là `CompletableFuture<CompletableFuture<Void>>`: **future ngoài đã hoàn tất nhưng future audit bên trong vẫn đang pending**. Nếu tách sai thành `completedFuture(receipt)` ngay sau khi gọi `recordAsync`, caller có thể nhận tín hiệu thành công quá sớm.

Điều cần test là **future được API công khai trả về** và những điều kiện mà API hứa hẹn trước khi future ấy được hoàn tất, không chỉ kiểm tra một future trung gian bên trong implementation.

## 14. Test nào cần mock, test nào cần fake hoặc tích hợp thật?

| Nhu cầu | Công cụ phù hợp | Lưu ý |
|---|---|---|
| Gateway đã được gọi nhưng chưa phản hồi | Mockito `@Mock` + future pending do test tạo | Test điều khiển `complete(...)` |
| Sau khi gateway phản hồi mới được ghi audit | `verifyNoInteractions` trước `complete`, `verify` sau `join` | Bảo vệ thứ tự nghiệp vụ |
| Task đã xếp hàng nhưng chưa chạy | Fake `QueuedExecutor` | Không cần thread thật |
| Task lỗi được phản ánh ra caller | `completeExceptionally` hoặc `doThrow` và assert future | Phân biệt invocation với success |
| Tác vụ chạy trên worker thật | `ExecutorService`, `get(timeout)`, cleanup | Test có yếu tố lập lịch |
| Tính đúng đắn dưới truy cập đồng thời | Kiểm thử concurrency có synchronization, dữ liệu thread-safe | Unit test tuần tự không đủ |
| Broker/HTTP/DB thực sự xử lý công việc | Integration hoặc contract test | Mockito `verify` không chứng minh hệ thống ngoài |

Một fake executor là lựa chọn tốt cho **thứ tự và kiểm soát trạng thái**, nhưng vì nó chạy task trên thread JUnit khi `runNext()` được gọi, nó **không chứng minh** mã production an toàn khi nhiều thread cùng cập nhật dữ liệu.

Để kiểm thử race condition thực sự, có thể cần `CountDownLatch`, `CyclicBarrier`, executor thật hoặc các công cụ phù hợp. Khi đó, cần thiết kế điểm đồng bộ rõ ràng; việc lặp test hàng nghìn lần cùng `Thread.sleep` không thay cho lập luận về thread safety.

## 15. Static mocking và tương tác đa luồng

Mockito `MockedStatic<T>` thường có phạm vi **theo thread tạo scope**. Nếu unit test mở:

```java
try (MockedStatic<ClockHelper> clock =
         Mockito.mockStatic(ClockHelper.class)) {
    // ...
}
```

thì lời gọi `ClockHelper.now()` trong một worker thread khác **không tự động chịu** static mock đã mở ở thread JUnit. Đó là một lý do nên inject `Clock`, `Supplier<Instant>` hoặc một interface cho các nguồn bất định trong code bất đồng bộ.

Tương tự, việc chia sẻ một mock với các tác vụ chạy song song đòi hỏi cẩn thận về **khi nào bắt đầu stubbing, khi nào verify và khi nào công việc đã kết thúc**. Đừng tiếp tục thay đổi stub hoặc reset mock trong khi worker vẫn đang sử dụng nó; cách test như vậy dễ tạo race condition ngay trong fixture.

Nếu đang dùng `MockitoExtension` với strict stubs, hãy hoàn tất các future thuộc test trước khi kết thúc method. Nếu test method kết thúc khi background task chưa xong, phần kiểm tra strictness/cleanup có thể diễn ra trong lúc mock vẫn đang được sử dụng.

## 16. Một số lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách cải thiện |
|---|---|---|
| `verify(sendAsync)` PASS nhưng không có receipt | Mới kiểm tra invocation, chưa đợi stage | Assert future do service trả về |
| Test đôi khi FAIL trên CI | `Thread.sleep` hoặc timeout quá nhỏ | Future có thể điều khiển, fake executor, chờ có giới hạn |
| `isDone()==true` nhưng `join()` ném lỗi | Future đã hoàn tất **ngoại lệ** | Kiểm tra `isCompletedExceptionally` và cause |
| Test bị treo ở `join()` | Future pending không được hoàn tất | Dùng `complete`/`completeExceptionally` trong test hoặc `get(timeout)` |
| `verifyNoInteractions` PASS rồi sau đó mock vẫn bị gọi | Worker chưa chạy tại thời điểm verify | Kiểm soát executor/latch hoặc đợi stage phù hợp |
| Future trả về đã done dù job còn trong queue | SUT trả `completedFuture` quá sớm | Trả stage đại diện cho công việc thật, như `runAsync` |
| Không thấy exception từ callback async | Test không quan sát future mà bỏ qua lỗi | `join()`/`get()` và assert đúng loại lỗi |
| Stub `sendAsync` chưa thiết lập | Mockito trả giá trị mặc định `null` cho loại không có stub, gây lỗi khi gọi `thenApply` | Trả rõ pending hoặc completed future |
| Thread pool còn sống sau test | Test tự tạo executor nhưng không shutdown | Cleanup trong `finally` hoặc lifecycle test |
| Test cho rằng cancel đồng nghĩa I/O đã dừng | Cancellation không bảo đảm hủy công việc bên ngoài | Xác định contract cancellation và test adapter thật khi cần |

## 17. Bài tập mutation: test có phát hiện “hoàn tất sớm” không?

**Mutation A — ghi audit trước khi có xác nhận gửi:**

```diff
  CompletableFuture<String> sent = transport.sendAsync(
      request.recipient(), request.body()
  );
+ audit.record(new DeliveryReceipt(
+     request.recipient(), request.body(), "UNKNOWN"
+ ));
  return sent.thenApply(messageId -> {
      // ...
  });
```

Test `invocationCanHappenBeforeCompletion` phải FAIL ngay tại `verifyNoInteractions(audit)` trong pha pending.

**Mutation B — coi việc xếp hàng là hoàn tất:**

```diff
- return CompletableFuture.runAsync(
-     () -> sink.publish(event), executor
- );
+ executor.execute(() -> sink.publish(event));
+ return CompletableFuture.completedFuture(null);
```

Test `queuedTaskIsNotYetCompletedWork` phải FAIL ở `assertFalse(result.isDone())`.

**Mutation C — bỏ qua lỗi từ future transport:**

Nếu service tự `exceptionally(error -> expectedReceipt)` và trả kết quả thành công ngay cả khi transport thất bại, test `futureFailsWhenTransportFailsLater` sẽ FAIL vì không nhận được `CompletionException` theo hợp đồng.

Sau mỗi thử nghiệm, khôi phục mã đúng. Mục tiêu không phải thêm nhiều `verify` vô nghĩa mà là xây test bảo vệ **mốc hoàn tất đúng nghiệp vụ**.

## 18. Checklist cho một unit test bất đồng bộ đáng tin

1. **Định nghĩa hợp đồng:** future trả về hứa đến đâu — đã xếp hàng, đã gọi gateway, hay toàn bộ xử lý thành công?
2. **Giữ SUT thật:** mock/fake transport, executor, audit và những phụ thuộc khó kiểm soát.
3. **Stub future rõ ràng:** dùng `new CompletableFuture<>()` khi cần giai đoạn pending, `completedFuture` khi chỉ cần nhánh thành công.
4. **Tách pha kiểm chứng:** trước completion kiểm tra chưa side effect; sau completion kiểm tra kết quả và tương tác.
5. **Kiểm tra lỗi và input không hợp lệ**, không chỉ happy path.
6. **Ưu tiên test xác định:** fake executor hoặc signal điều khiển thay vì `Thread.sleep`.
7. **Nếu dùng thread pool thật, chờ có giới hạn và shutdown**; tránh để worker chạy sau khi test kết thúc.
8. **Đừng đánh đồng `verify(timeout)` với future completion** hoặc `isDone()` với thành công.
9. **Xem pipeline nhiều stage:** `thenCompose` khi bước tiếp theo cũng trả future; future public không được hoàn tất quá sớm.
10. **Không suy diễn thành công ngoài ranh giới:** mock không chứng minh transaction, message broker, file system hoặc HTTP downstream đã xử lý.

## 19. Tự kiểm tra kiến thức

**Câu 1.** `verify(transport).sendAsync("a@b.com", "Hi")` PASS. Có thể kết luận transport đã gửi xong không?

**Đáp án:** Không. Nó chỉ xác nhận lời gọi trên mock. Cần quan sát future/ack theo hợp đồng; với hệ thống ngoài thật, cần integration/contract test phù hợp.

**Câu 2.** Vì sao dùng `new CompletableFuture<>()` trong test hữu ích hơn `completedFuture(...)` khi kiểm tra thứ tự?

**Đáp án:** Test giữ future pending, có thể khẳng định callback/audit chưa chạy, rồi gọi `complete(...)` và assert hành vi sau completion tại thời điểm xác định.

**Câu 3.** `isDone()` bằng `true` có nghĩa future đã thành công không?

**Đáp án:** Không. Future có thể đã kết thúc với exception hoặc cancellation. `join()`, `get()` và việc kiểm tra lỗi giúp phân biệt các trạng thái.

**Câu 4.** Vì sao `QueuedExecutor` làm test ít flaky?

**Đáp án:** Nó giữ job trong hàng đợi và chỉ chạy khi test gọi `runNext()`. Test kiểm soát được mốc chưa chạy/đã chạy, không phụ thuộc lịch chạy của OS.

**Câu 5.** Service gọi `executor.execute(...)` rồi trả `completedFuture(null)` ngay. Sai trong tình huống nào?

**Đáp án:** Sai nếu API hứa future chỉ hoàn tất **khi công việc trong task đã xong**. Future này mới biểu thị đã xếp hàng, không phản ánh lỗi hay completion thật của task.

**Câu 6.** `verify(mock, timeout(500))` có chứng minh toàn bộ pipeline đã thành công không?

**Đáp án:** Không. Nó chỉ chờ lời gọi phù hợp xuất hiện, không nhất thiết chờ mọi future, callback hay side effect ngoài tiến trình kết thúc.

**Câu 7.** Khi callback `thenApply` trả về một future từ thao tác khác, vấn đề có thể là gì?

**Đáp án:** Có thể tạo future lồng nhau, khiến future ngoài hoàn tất trước công việc bên trong. Thông thường dùng `thenCompose` để kết quả public chờ cả thao tác tiếp theo.

**Câu 8.** Tại sao static mock mở ở thread JUnit có thể không ảnh hưởng code ở worker thread?

**Đáp án:** Mockito scoped static mock gắn với thread tạo scope, không tự lan sang worker thread. Inject dependency điều khiển được thường phù hợp hơn cho code bất đồng bộ.

### Ghi nhớ

- **Đã gọi API**, **đã xếp hàng/bắt đầu công việc** và **đã hoàn tất** là những mốc khác nhau.
- `verify(mock)` xác minh **tương tác**; `CompletableFuture` của SUT biểu thị **completion theo hợp đồng stage**.
- Future đã done vẫn có thể **thất bại hoặc bị hủy**; kiểm tra kết quả/lỗi, không dựa riêng `isDone()`.
- Dùng **future pending do test điều khiển** và **fake executor có hàng đợi** để kiểm tra thứ tự mà không dùng `Thread.sleep`.
- `verify(timeout(...))` không thay thế việc chờ completion; test dùng thread thật cần timeout hợp lý và cleanup.
- Giữ SUT thật, chỉ mock/fake dependency và kiểm tra **đầu ra cùng side effect có ý nghĩa**, tránh ép mọi bước nội bộ vào verification.
- Một test Mockito không chứng minh HTTP, broker hay database ngoài tiến trình đã thành công; bổ sung test tích hợp đúng ranh giới khi cần.
