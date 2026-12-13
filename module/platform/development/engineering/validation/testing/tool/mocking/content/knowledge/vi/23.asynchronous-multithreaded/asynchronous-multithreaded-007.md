# Đồng bộ test bằng latch, future hoặc điều kiện chờ phù hợp

Trong unit test Java, một lời gọi đồng bộ thường có điểm kết thúc rõ ràng: gọi method, nhận kết quả, sau đó `assertEquals(...)` và `verify(...)`. Với code bất đồng bộ, method có thể **trả về trước khi công việc hoàn tất**. Nếu test verify ngay, nó có thể thất bại chỉ vì worker chưa được lập lịch; nếu test dùng `Thread.sleep(...)`, nó có thể xanh trên máy mạnh nhưng đỏ khi CI tải cao.

Để kiểm thử đáng tin cậy, hãy **đồng bộ bằng dấu hiệu công việc thực sự đã đến một trạng thái xác định**: `Future.get(timeout, unit)` để chờ kết quả, `CountDownLatch` để điều khiển một mốc diễn tiến, hoặc điều kiện chờ có giới hạn khi API không cung cấp tín hiệu hoàn tất. Mockito vẫn được dùng để mô phỏng dependency và verify tương tác, nhưng việc chờ và quy tắc hiển thị dữ liệu giữa các luồng phải được thiết kế riêng.

> Nguyên tắc: **đợi một sự kiện/điều kiện xác định, không đợi một khoảng thời gian tùy đoán**. Tất cả thao tác chờ trong test nên có giới hạn thời gian và cơ chế dọn dẹp tài nguyên.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao `Thread.sleep(...)` và verify ngay sau khi submit công việc tạo flaky test.
2. Chọn `CompletableFuture`/`Future.get(timeout)` khi SUT trả về một handle cho công việc.
3. Sử dụng `CountDownLatch` để biết worker đã đến một mốc và chủ động cho phép nó tiếp tục.
4. Sử dụng executor được inject để test logic bằng **direct executor** trước khi test luồng thật.
5. Dùng `@Mock` và Mockito để stub dependency, verify sau một điểm đồng bộ đáng tin cậy.
6. Phân biệt `ExecutionException`, `CompletionException`, `TimeoutException` và `CancellationException`.
7. Chọn polling/Awaitility hoặc `Mockito.verify(timeout(...))` đúng trường hợp, biết giới hạn của chúng.
8. Hiểu quan hệ *happens-before*, tránh đọc/ghi state không thread-safe.
9. Dọn executor, giải phóng latch, đóng scope và ngăn test rò rỉ công việc sang bài tiếp theo.
10. Kiểm tra hành vi bất đồng bộ và các tình huống đa luồng mà không khóa thứ tự lịch chạy không thuộc hợp đồng.

## 2. Vì sao test bất đồng bộ dễ thất thường?

Ví dụ:

```java
executor.execute(() -> audit.recorded("SKU-1", true));
verify(audit).recorded("SKU-1", true);
```

`Executor.execute(...)` chỉ **gửi** tác vụ cho executor, không bảo đảm tác vụ đã chạy khi dòng `verify` bắt đầu. Nếu worker chưa có CPU, Mockito báo thiếu lời gọi, dù code production có thể hoàn toàn đúng.

Một cách “sửa” thường gặp:

```java
executor.execute(() -> audit.recorded("SKU-1", true));
Thread.sleep(200);
verify(audit).recorded("SKU-1", true);
```

Đây vẫn là test sai về mặt đồng bộ:

- 200 ms không phải hợp đồng completion: trên CI chậm, tác vụ có thể chạy sau 200 ms.
- Trên máy nhanh, test phải chờ đủ 200 ms dù tác vụ đã xong.
- Không kiểm tra worker có ném exception hay không.
- Thời gian cố định không tạo ra **quan hệ nhân quả** bảo đảm đọc state an toàn.
- Nếu worker bị kẹt, test chỉ nhận một failure gián tiếp ở `verify`, khó tìm nguyên nhân.

Khi có `Future`, chờ nó hoàn tất; khi cần kiểm soát mốc trong worker, dùng latch; khi chỉ quan sát trạng thái không có tín hiệu, dùng điều kiện chờ có timeout.

## 3. Chọn công cụ đồng bộ theo bài toán

| Cần bảo đảm | Công cụ ưu tiên | Điểm cần chú ý |
| --- | --- | --- |
| Một tác vụ trả kết quả | `Future.get(timeout, unit)` | Quan sát cả giá trị và lỗi của tác vụ |
| Chuỗi xử lý có kết quả bất đồng bộ | `CompletableFuture` / `CompletionStage` | Cần đợi **stage cuối** chứa hành vi đang assert |
| Worker đã đến một mốc xác định | `CountDownLatch.await(timeout, unit)` | Worker phải `countDown()` đúng thời điểm |
| Worker tạm dừng để test kiểm tra trạng thái trung gian | Hai latch: `entered` và `release` | Luôn giải phóng `release` trong `finally` |
| Nhiều worker phải cùng đến một pha | `CyclicBarrier` hoặc `Phaser` | Chọn số bên tham gia chính xác, có timeout |
| Không có completion handle nhưng có trạng thái quan sát được | Polling có deadline/Awaitility | Trạng thái phải đọc thread-safe, điều kiện phải ổn định |
| Chỉ muốn chờ một tương tác Mockito xuất hiện | `verify(mock, timeout(ms))` | Hữu ích nhưng không thay thế join toàn bộ task |
| Logic async nhưng không cần kiểm tra lịch chạy thật | Inject `Executor` và dùng `Runnable::run` | Test nhanh, xác định; không kiểm tra race đa luồng |

**Không tồn tại một kỹ thuật tốt nhất cho mọi test.** Hãy chọn điểm đồng bộ **sát với hợp đồng mà assertion cần chứng minh**, và tách test logic khỏi test scheduling/concurrency khi có thể.

## 4. Nhìn dưới góc độ thời gian: submit không phải completion

```mermaid
sequenceDiagram
    participant Test as JUnit test
    participant SUT as AsyncReservationService
    participant Worker as Executor worker
    participant Mock as InventoryPort mock
    Test->>SUT: reserve(request)
    SUT->>Worker: submit supplier
    SUT-->>Test: CompletableFuture (chưa xong)
    Worker->>Mock: hasStock(sku, quantity)
    Mock-->>Worker: true
    Worker->>Worker: ghi audit, tạo result
    Worker-->>Test: CompletableFuture hoàn tất
    Test->>Test: future.get(timeout)
    Test->>Test: assert result, verify mock
```

Nếu test verify sau khi nhận `CompletableFuture` nhưng trước khi nó hoàn tất, kết quả phụ thuộc lịch chạy. Nếu test đợi chính future được hoàn tất **sau** các tác dụng phụ cần kiểm chứng, assertion trở nên có điểm tựa.

Lưu ý: future chỉ đủ mạnh khi nó thực sự đại diện cho **toàn bộ công việc mà test cần quan sát**. Nếu một method trả future sau bước ghi database nhưng tự tạo một fire-and-forget task gửi email ở nơi khác, `future.get()` của bước database **không** chứng minh email đã được gửi.

## 5. Ví dụ xuyên suốt: dịch vụ giữ hàng chạy trên executor

Ta dùng Java 17 với các dependency không chạm hạ tầng thật. `InventoryPort` cho biết hàng còn hay hết, `ReservationAudit` ghi một sự kiện về kết quả. Service nhận `Executor` qua constructor nên test có thể chọn mô hình chạy phù hợp.

### 5.1. Model và các port

```java
record ReservationRequest(String sku, int quantity) {}
record ReservationResult(String sku, boolean accepted) {}

interface InventoryPort {
    boolean hasStock(String sku, int quantity);
}

interface ReservationAudit {
    void recorded(String sku, boolean accepted);
}
```

### 5.2. Service thật

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

final class AsyncReservationService {
    private final InventoryPort inventory;
    private final ReservationAudit audit;
    private final Executor executor;

    AsyncReservationService(
            InventoryPort inventory,
            ReservationAudit audit,
            Executor executor) {
        this.inventory = Objects.requireNonNull(inventory);
        this.audit = Objects.requireNonNull(audit);
        this.executor = Objects.requireNonNull(executor);
    }

    CompletableFuture<ReservationResult> reserve(
            ReservationRequest request) {
        // Validation đồng bộ: không đẩy input sai vào worker.
        if (request == null
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                    "Yêu cầu giữ hàng không hợp lệ");
        }

        return CompletableFuture.supplyAsync(() -> {
            boolean available = inventory.hasStock(
                    request.sku(), request.quantity());

            ReservationResult result =
                    new ReservationResult(request.sku(), available);
            audit.recorded(request.sku(), available);

            return result;
        }, executor);
    }
}
```

Hợp đồng của **ví dụ tối giản**:

1. Đầu vào sai ném `IllegalArgumentException` **ngay ở thread caller**, không schedule task.
2. Input hợp lệ được thực thi trong executor đã inject.
3. Service gọi `InventoryPort.hasStock(...)` với đúng SKU và số lượng.
4. Sau khi biết kết quả, service gọi `ReservationAudit.recorded(...)`, rồi hoàn tất `CompletableFuture<ReservationResult>`.
5. Nếu `inventory` hoặc `audit` ném exception, future **hoàn tất ngoại lệ**.

Trong production, việc chỉ hỏi `hasStock` không tự giữ chỗ hàng; đó là ví dụ để luyện cơ chế bất đồng bộ. Hệ thống inventory thật phải giải quyết nhất quán dữ liệu, transaction, reservation ID và race khi nhiều yêu cầu mua cùng món.

## 6. JUnit 5 + MockitoExtension: fixture có executor được quản lý

Ví dụ sau sử dụng **một worker thread** để đơn giản hóa việc chờ công việc. Một worker chứng minh **xử lý bất đồng bộ**, chưa chứng minh an toàn khi nhiều worker cùng chạy.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class AsyncReservationServiceTest {
    @Mock InventoryPort inventory;
    @Mock ReservationAudit audit;

    private ExecutorService executor;
    private AsyncReservationService service;

    @BeforeEach
    void setUp() {
        executor = Executors.newSingleThreadExecutor();
        service = new AsyncReservationService(
                inventory, audit, executor);
    }

    @AfterEach
    void tearDown() throws InterruptedException {
        executor.shutdownNow();
        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            throw new AssertionError("Executor không kết thúc");
        }
    }

    // Đặt các @Test bên dưới vào trong class này.
}
```

**Vì sao không khởi tạo một executor static chia sẻ cả suite?** Tác vụ test trước có thể tiếp tục chạy và gọi mock trong test sau, tạo lỗi rất khó tái hiện. Mỗi test nên sở hữu executor riêng và dọn dẹp nó, hoặc dùng một test utility đã quản lý vòng đời rõ ràng.

`shutdownNow()` chỉ cố gắng ngắt các task đang chạy và bỏ task chưa chạy; nó **không bảo đảm** mọi task tự giác dừng. Worker cần tôn trọng interrupt hoặc được giải phóng latch. Nếu một test thất bại trước khi nhả `release`, `finally` trong test phải bảo đảm nhả latch trước bước cleanup.

## 7. Dùng Future.get(timeout): test nhánh thành công

Khi future đại diện cho cả phép tra cứu và audit, chờ future xong rồi mới verify:

```java
@Test
void duHangThiFutureTraAcceptedVaAuditDuocGhi()
        throws Exception {
    when(inventory.hasStock("SKU-1", 2)).thenReturn(true);

    CompletableFuture<ReservationResult> future =
            service.reserve(new ReservationRequest("SKU-1", 2));

    ReservationResult actual = future.get(5, TimeUnit.SECONDS);

    assertEquals(new ReservationResult("SKU-1", true), actual);
    verify(inventory).hasStock("SKU-1", 2);
    verify(audit).recorded("SKU-1", true);
}
```

`future.get(5, TimeUnit.SECONDS)`:

- **Đợi** tới khi stage hoàn tất hoặc hết giới hạn 5 giây.
- Trả giá trị thật khi hoàn tất thành công.
- Ném `ExecutionException` nếu công việc hoàn tất bằng exception, `TimeoutException` nếu quá thời hạn.
- Không tự biến một task bị kẹt thành task đã dừng chỉ vì người chờ bị timeout.

Trong `AsyncReservationService`, audit được gọi **trước** khi supplier trả `ReservationResult`. Vì vậy, khi `get(...)` trả kết quả, ta biết phần công việc chứa audit đã chạy xong. Nếu contract của service được sửa thành gửi audit bằng một task tách rời sau khi future hoàn tất, cần có **tín hiệu hoàn tất riêng** cho audit nếu test muốn khẳng định điều đó.

### Test nhánh hết hàng

```java
@Test
void hetHangThiFutureTraRejectedVaAuditFalse()
        throws Exception {
    when(inventory.hasStock("SKU-1", 2)).thenReturn(false);

    ReservationResult actual =
            service.reserve(new ReservationRequest("SKU-1", 2))
                    .get(5, TimeUnit.SECONDS);

    assertEquals(new ReservationResult("SKU-1", false), actual);
    verify(audit).recorded("SKU-1", false);
}
```

Hai test này kiểm tra **hai giá trị nghiệp vụ đối lập**, không chỉ chờ công việc bất đồng bộ.

## 8. Future.get và exception xảy ra trên worker thread

Ngoại lệ phát sinh **trong supplier** không nhất thiết được ném trực tiếp từ `service.reserve(...)`. `CompletableFuture` thường ghi nhận nó và hoàn tất ngoại lệ; `get(...)` sẽ ném `ExecutionException` có `getCause()` là lỗi gốc.

```java
@Test
void inventoryLoiThiFutureHoanTatExceptionVaKhongGhiAudit()
        throws Exception {
    when(inventory.hasStock("SKU-1", 2))
            .thenThrow(new IllegalStateException("Inventory unavailable"));

    CompletableFuture<ReservationResult> future =
            service.reserve(new ReservationRequest("SKU-1", 2));

    ExecutionException error = assertThrows(
            ExecutionException.class,
            () -> future.get(5, TimeUnit.SECONDS));

    IllegalStateException cause =
            assertInstanceOf(IllegalStateException.class, error.getCause());
    assertEquals("Inventory unavailable", cause.getMessage());
    verifyNoInteractions(audit);
}
```

**Đây không phải là cách viết tương đương:**

```java
// Sai kỳ vọng nếu lỗi nằm trên worker:
assertThrows(IllegalStateException.class,
        () -> service.reserve(new ReservationRequest("SKU-1", 2)));
```

Trong kịch bản input hợp lệ, `reserve(...)` chỉ trả future; lỗi inventory sẽ xuất hiện **khi đọc kết quả future**. Lỗi validation đồng bộ là trường hợp khác, xem mục 9.

### Phân biệt get và join

| API | Thành công | Future hoàn tất ngoại lệ | Future chưa hoàn tất |
| --- | --- | --- | --- |
| `get()` | Trả giá trị | `ExecutionException` (checked) | Chờ vô hạn nếu không có completion |
| `get(timeout, unit)` | Trả giá trị | `ExecutionException` | `TimeoutException` khi hết hạn |
| `join()` | Trả giá trị | Thường `CompletionException` (unchecked) | Chờ vô hạn nếu không có completion |

`InterruptedException` có thể xảy ra khi thread chờ bằng `get(...)` bị interrupt. `CancellationException` có thể được ném nếu future đã bị cancel. Trong **unit test** nên ưu tiên bản `get(timeout, unit)` khi dùng future để không rơi vào chờ vô hạn.

## 9. Input sai: chứng minh không có task được schedule

Vì validation của ví dụ được đặt trước `supplyAsync(...)`, lỗi đầu vào xuất hiện **đồng bộ**:

```java
@Test
void inputKhongHopLeThiKhongGoiPortNao() {
    assertThrows(IllegalArgumentException.class,
            () -> service.reserve(
                    new ReservationRequest(" ", 2)));

    verifyNoInteractions(inventory, audit);
}
```

Với code hiện tại, không có task được submit nếu `reserve(...)` ném ở validation. Vì vậy `verifyNoInteractions(...)` không phải một assertion “chưa đủ thời gian để task chạy”; nó dựa vào **cấu trúc hợp đồng: không schedule khi input invalid**.

Để xác minh việc không submit một cách tách biệt với hai port, có thể inject một `Executor` thử nghiệm đếm số task. Thường không cần thiết nếu hành vi nghiệp vụ và code rất đơn giản, nhưng hữu ích nếu scheduling là một phần contract cần bảo vệ.

## 10. CountDownLatch: điều khiển một mốc trong worker

`CountDownLatch` là đồng bộ **một lần** (*one-shot*). Các thread chờ `await()` tiếp tục khi bộ đếm về 0, hoặc khi hết timeout/bị interrupt. Trong test, latch có hai kiểu sử dụng phổ biến:

- **Báo đã đến mốc:** worker gọi `entered.countDown()`, test gọi `entered.await(timeout)`.
- **Giữ worker tại một mốc:** worker chờ `release.await(timeout)`, test quyết định khi nào `release.countDown()`.

Kết hợp hai latch sẽ cho phép test tạo một trạng thái trung gian **xác định**:

```text
Test thread                      Worker thread
-----------                      -------------
service.reserve()                inventory.hasStock(...)
                                  entered.countDown()
entered.await() thành công        release.await()
assert future chưa xong          [đang chặn có chủ đích]
assert chưa có audit
release.countDown() ------------> worker tiếp tục
future.get(timeout)              audit.recorded(...), return result
assert và verify sau completion
```

Không còn cần `Thread.sleep(200)` để hy vọng worker đứng đúng chỗ.

## 11. Ví dụ hai latch hoàn chỉnh: kiểm tra trước và sau khi cho phép tiếp tục

Ví dụ này dùng `doAnswer(...)` để mock `InventoryPort` **dừng tại một điểm đã biết**. Mỗi latch có nhiệm vụ khác nhau:

```java
@Test
void latchKiemSoatThoiDiemTruocVaSauAudit()
        throws Exception {
    CountDownLatch entered = new CountDownLatch(1);
    CountDownLatch release = new CountDownLatch(1);

    doAnswer(invocation -> {
        entered.countDown();
        try {
            if (!release.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Hết hạn chờ test giải phóng worker");
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                    "Worker bị ngắt", interrupted);
        }
        return true;
    }).when(inventory).hasStock("SKU-1", 2);

    CompletableFuture<ReservationResult> future =
            service.reserve(new ReservationRequest("SKU-1", 2));

    try {
        // Đợi đúng sự kiện: worker đã vào Answer của inventory.
        assertTrue(entered.await(5, TimeUnit.SECONDS),
                "Worker chưa đến mốc cần kiểm tra");

        // Worker đang bị giữ trước khi trả true cho service.
        assertFalse(future.isDone());
        verifyNoInteractions(audit);
    } finally {
        // Phải nhả worker kể cả khi assertion ở trên thất bại.
        release.countDown();
    }

    assertEquals(
            new ReservationResult("SKU-1", true),
            future.get(5, TimeUnit.SECONDS));
    verify(inventory).hasStock("SKU-1", 2);
    verify(audit).recorded("SKU-1", true);
}
```

### Vì sao ví dụ đáng tin hơn sleep?

1. `entered.await(...)` chứng minh worker **đã thực sự vào `hasStock`**, chứ không dựa vào lịch chạy may rủi.
2. `release` chặn worker **trước khi phản hồi inventory được trả**.
3. Vì `audit.recorded(...)` nằm sau `inventory.hasStock(...)` trong cùng supplier, audit không thể chạy trước `release.countDown()`.
4. `finally` bảo đảm worker được giải phóng nếu `assertFalse` hay `verifyNoInteractions` thất bại.
5. `future.get(...)` bảo đảm công việc kết thúc trước các assertion/verification cuối.

**Hai giới hạn thời gian có mục đích khác nhau:** `entered.await(5s)` chặn test khỏi chờ mãi nếu worker không tới; `release.await(10s)` là cầu chì để worker không bị kẹt vĩnh viễn nếu test lỗi trước khi nhả. Các mức 5/10 giây chỉ là deadline an toàn minh họa; cần điều chỉnh phù hợp với runner, **không dùng chúng như thời gian sleep bắt buộc**.

### CountDownLatch không tự kiểm tra correctness

Một latch `countDown()` không chứng minh dữ liệu đã đúng. Test vẫn phải kiểm tra `ReservationResult` và tương tác `audit`. Latch chỉ là **phương tiện điều phối**, không phải assertion nghiệp vụ.

## 12. Happens-before: vì sao một tín hiệu đúng thời điểm lại quan trọng?

Java Memory Model mô tả quan hệ *happens-before* giữa các thao tác đồng bộ. Với `CountDownLatch`:

- Các hành động của worker **trước** `countDown()` có quan hệ *happens-before* với những hành động của thread khác **sau khi `await()` tương ứng trả thành công**.
- Điều này không bảo đảm các thao tác worker **sau `countDown()`** đã hoàn tất khi test thoát `await()`.

Ví dụ:

```java
StringBuilder buffer = new StringBuilder();
CountDownLatch done = new CountDownLatch(1);

executor.execute(() -> {
    buffer.append("READY");  // Ghi trước countDown.
    done.countDown();         // Công bố mốc hoàn tất.
});

assertTrue(done.await(5, TimeUnit.SECONDS));
assertEquals("READY", buffer.toString());
```

Trong ví dụ chỉ có **một worker ghi**, còn test chỉ đọc **sau khi `await` thành công**, nên quan hệ happens-before đủ để đọc những gì đã ghi trước `countDown`. Đây **không phải** lý do để dùng `StringBuilder` chung cho nhiều writer đồng thời: lúc ấy vẫn có race.

**Phản ví dụ:**

```java
executor.execute(() -> {
    done.countDown();
    buffer.append("READY"); // Xảy ra SAU tín hiệu.
});
```

Sau `done.await(...)`, test chưa được bảo đảm `append` đã chạy. Cách sửa là đặt `countDown` **sau tác dụng phụ** cần đồng bộ, hoặc dùng future đại diện cho toàn bộ công việc.

`Future.get(...)` sau khi task hoàn thành cũng cung cấp bảo đảm visibility cho kết quả và các hành động trong task theo hợp đồng concurrency của Java. Đừng xây test dựa vào sự may mắn của CPU cache hoặc giả định mọi field Java tự động đồng bộ giữa các thread.

## 13. CompletableFuture do test hoàn tất thủ công: không cần worker thật

Không phải bài test bất đồng bộ nào cũng phải tạo thread. Nếu dependency trả `CompletionStage<T>`, ta có thể tạo `CompletableFuture<T>` **chưa hoàn tất**, inject vào mock và chủ động gọi `complete(...)` từ thread test. Cách này kiểm tra logic phối hợp bất đồng bộ mà không phụ thuộc scheduler.

### 13.1. Service dùng stage từ dependency

```java
import java.util.Objects;
import java.util.concurrent.CompletionStage;

record PriceQuote(String sku, long totalMinor) {}

interface PricePort {
    CompletionStage<Long> basePrice(String sku);
}

final class AsyncPriceQuoteService {
    private final PricePort prices;

    AsyncPriceQuoteService(PricePort prices) {
        this.prices = Objects.requireNonNull(prices);
    }

    CompletionStage<PriceQuote> quote(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU rỗng");
        }

        return prices.basePrice(sku).thenApply(base -> {
            if (base == null || base < 0) {
                throw new IllegalStateException(
                        "Giá cơ bản không hợp lệ");
            }
            return new PriceQuote(sku, Math.addExact(base, 100L));
        });
    }
}
```

`PricePort` là dependency ngoài. `AsyncPriceQuoteService` thật cộng phí xử lý 100 đơn vị tiền nhỏ nhất khi giá cơ bản được cung cấp.

### 13.2. Test điều khiển thành công

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class AsyncPriceQuoteServiceTest {
    @Test
    void futureChoPhanHoiRoiMoiTaoQuote() throws Exception {
        PricePort prices = mock(PricePort.class);
        CompletableFuture<Long> pending = new CompletableFuture<>();
        when(prices.basePrice("SKU-1")).thenReturn(pending);

        AsyncPriceQuoteService service =
                new AsyncPriceQuoteService(prices);

        CompletableFuture<PriceQuote> result =
                service.quote("SKU-1").toCompletableFuture();

        assertFalse(result.isDone()); // Chưa có phản hồi giá.
        pending.complete(1_200L);     // Chủ động phát tín hiệu.

        assertEquals(
                new PriceQuote("SKU-1", 1_300L),
                result.get(5, TimeUnit.SECONDS));
        verify(prices).basePrice("SKU-1");
    }
}
```

Ở đây **không có executor thật và không có sleep**. `pending.complete(...)` là điều kiện khiến dependent stage có thể hoàn tất; test dùng `get(timeout)` để đọc kết quả cuối.

### 13.3. Test kết quả lỗi

```java
@Test
void futureGiaLoiThiQuoteCungHoanTatException()
        throws Exception {
    PricePort prices = mock(PricePort.class);
    CompletableFuture<Long> pending = new CompletableFuture<>();
    when(prices.basePrice("SKU-1")).thenReturn(pending);

    AsyncPriceQuoteService service =
            new AsyncPriceQuoteService(prices);
    CompletableFuture<PriceQuote> result =
            service.quote("SKU-1").toCompletableFuture();

    pending.completeExceptionally(
            new IllegalStateException("Price service unavailable"));

    ExecutionException error = assertThrows(
            ExecutionException.class,
            () -> result.get(5, TimeUnit.SECONDS));
    assertInstanceOf(
            IllegalStateException.class, error.getCause());
}
```

Test này cần imports của `ExecutionException`, `assertThrows` và `assertInstanceOf`. Nó thuộc cùng lớp test ở mục 13.2 nếu bạn ghép source thành một file. Cũng có thể dùng `CompletableFuture.failedFuture(error)` (Java 9+) để biểu diễn phản hồi lỗi ngay lập tức khi **không cần** kiểm tra thời điểm hoàn tất.

**Không suy rằng `thenApply(...)` luôn chạy trên một thread riêng.** Với `CompletionStage`, callback không có hậu tố `Async` có thể chạy trên thread hoàn tất stage hoặc thread khác tùy tình huống. Kiểm tra **kết quả và thứ tự phụ thuộc của stage**, không assert tên thread.

## 14. Inject direct executor: kiểm tra business logic mà không cần lịch chạy thật

Một `Executor` có thể chạy task **ngay trên thread caller**:

```java
java.util.concurrent.Executor direct = Runnable::run;

InventoryPort inventory = mock(InventoryPort.class);
ReservationAudit audit = mock(ReservationAudit.class);
AsyncReservationService service =
        new AsyncReservationService(inventory, audit, direct);

when(inventory.hasStock("SKU-1", 2)).thenReturn(true);

ReservationResult result =
        service.reserve(new ReservationRequest("SKU-1", 2))
                .join();

assertEquals(new ReservationResult("SKU-1", true), result);
verify(audit).recorded("SKU-1", true);
```

`Runnable::run` là method reference tương đương `task -> task.run()`. Vì vậy `CompletableFuture.supplyAsync(..., direct)` được thực thi ngay khi `execute(...)` được gọi; future thường đã hoàn tất trước khi `reserve(...)` trả về trong ví dụ này.

**Lợi ích:** test validation, kết quả và điều phối port rất nhanh, không cần thread pool hoặc synchronization.

**Giới hạn:** test này **không chứng minh** code đúng khi nhiều worker cùng chạy. Nó cũng không phát hiện race hoặc deadlock do lịch chạy song song. Tốt nhất là có **bộ test logic với direct executor** và **một số test concurrency có kiểm soát với executor thật** nếu tính song song thuộc hợp đồng.

Không cần thay mọi `CompletableFuture` thành synchronous code production; inject executor là một seam giúp test quyết định mức độ concurrency cần quan sát.

## 15. Await điều kiện: khi API không cung cấp completion handle

Một số hệ thống nhận callback hoặc cập nhật trạng thái từ bên ngoài mà không trả `Future` cho caller. Khi đó test chỉ thấy **trạng thái có thể đọc**, ví dụ một `AtomicReference`, một fake repository thread-safe hoặc một event sink.

Điều kiện chờ phải:

1. **Có giới hạn tối đa**.
2. **Kiểm tra chính trạng thái cần đạt**, không ngủ đủ N mili giây.
3. **Đọc dữ liệu thread-safe** (ví dụ `AtomicReference`, `AtomicInteger`, collection đồng bộ, hoặc snapshot được bảo vệ bằng lock).
4. Dừng sớm khi điều kiện được đáp ứng.
5. Nếu hết deadline, báo rõ điều kiện nào chưa thỏa.

### 15.1. Awaitility là thư viện tùy chọn

Nếu dự án có Awaitility, có thể viết:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicReference;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

AtomicReference<String> status =
        new AtomicReference<>("PENDING");

executor.execute(() -> status.set("DONE"));

await()
        .atMost(Duration.ofSeconds(5))
        .pollInterval(Duration.ofMillis(20))
        .untilAsserted(() -> assertEquals("DONE", status.get()));
```

`Awaitility` **không thuộc JDK, JUnit hoặc Mockito**; cần dependency test riêng như `org.awaitility:awaitility` với phiên bản tương thích. Ví dụ sử dụng `AtomicReference` để đảm bảo visibility giữa worker và thread test.

Polling có thể hữu ích khi trạng thái cập nhật qua callback không có signal rõ. Tuy nhiên, nếu đã có `CompletableFuture` hoặc latch đáng tin cậy, **ưu tiên dùng tín hiệu đó**; đừng thêm polling chỉ vì trông ngắn.

### 15.2. Tự polling khi không dùng thư viện

Nếu cần viết bằng JDK, có thể dùng vòng chờ với **deadline** (dùng `System.nanoTime()` cho thời lượng):

```java
static void waitUntil(
        java.util.function.BooleanSupplier condition,
        long timeoutNanos) throws InterruptedException {

    long deadline = System.nanoTime() + timeoutNanos;
    while (!condition.getAsBoolean()) {
        if (System.nanoTime() - deadline >= 0) {
            throw new AssertionError("Điều kiện chưa đạt trước deadline");
        }
        Thread.sleep(10); // Chỉ để giãn chu kỳ polling.
    }
}
```

Đây là **polling có điều kiện và deadline**, khác với `Thread.sleep(200)` rồi khẳng định task đã hoàn tất. Nhưng khi timeout rất lớn, phép cộng deadline có thể overflow; trong bài toán test thời hạn vài giây thường không đáng kể. Khi cần độ chính xác cao, hãy dùng thư viện chờ đã kiểm tra đầy đủ hoặc một API đồng bộ chuẩn.

Không sử dụng polling để che việc SUT hoàn toàn không có completion signal. Nếu điều kiện xuất phát từ một event rõ ràng, cân nhắc thiết kế API trả future hoặc phát tín hiệu cho test.

## 16. Mockito.verify(timeout(...)): chờ một tương tác xuất hiện

Mockito có cơ chế verification với timeout:

```java
import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;

executor.execute(() -> audit.recorded("SKU-1", true));

verify(audit, timeout(1_000))
        .recorded("SKU-1", true);
```

`timeout(1_000)` được diễn đạt theo **mili giây** và hỗ trợ chờ/poll lời gọi mong đợi xuất hiện trong khoảng thời gian giới hạn. Nó có ích với những sự kiện “eventually” mà API không trả future và khi test chỉ cần chứng minh **một tương tác đã xuất hiện**.

### Nhưng timeout verification không thay thế Future.get

- Verification có thể thành công **trước khi cả workflow kết thúc**.
- Nếu worker ném exception ở bước sau lời gọi đã verify, test có thể bỏ lỡ.
- `verify(timeout(...).times(1))` không chứng minh sẽ **không có lời gọi thứ hai** xuất hiện về sau.
- Verification phủ định chỉ vì “chưa thấy lời gọi trong vài mili giây” không phải bằng chứng công việc đã hoàn tất.
- Test có thể vẫn để task chạy sau khi method test kết thúc, gây rò rỉ sang các test khác.

**Ưu tiên:** nếu có future đại diện công việc, dùng `future.get(timeout)` **rồi** `verify(...)` thông thường. Dùng `timeout(...)` khi bản chất contract là một tương tác eventually observable và chưa có completion handle hợp lý.

### Kiểm tra “không có tương tác” như thế nào?

`verifyNoInteractions(audit)` khi worker **chưa chạy xong** chỉ chứng minh *đến thời điểm kiểm tra* chưa có lời gọi, không chứng minh không bao giờ có. Muốn assert nhánh “không gửi audit”, hãy chờ **workflow hoàn tất** hoặc giữ worker ở một mốc xác định nơi audit chưa thể diễn ra, rồi mới verify.

`Mockito.after(ms)` có semantics đợi hết cửa sổ thời gian và có thể hỗ trợ một số negative assertions, nhưng vẫn chỉ phát biểu về **cửa sổ quan sát**, không phải tương lai vô hạn. Đừng dùng “chờ 100 ms rồi never” để thay thế completion signal trong một luồng mà bạn có thể điều khiển.

## 17. Cancellation, timeout và cleanup là ba việc khác nhau

Chúng ta cần phân biệt:

| Hành động | Nó làm gì? | Không tự bảo đảm gì? |
| --- | --- | --- |
| `future.get(5, SECONDS)` | Thread test chờ tối đa 5 giây | Không tự dừng worker khi timeout |
| `future.cancel(true)` | Đánh dấu future bị hủy theo API | Với `CompletableFuture`, tham số `mayInterruptIfRunning` **không** là cơ chế ngắt worker đang thực thi |
| `executor.shutdown()` | Ngừng nhận task mới, chờ task đã nhận theo lifecycle executor | Không ngắt các task đang chạy |
| `executor.shutdownNow()` | Cố gắng ngắt task đang chạy và trả task chưa bắt đầu | Worker không tuân thủ interrupt vẫn có thể tiếp tục |
| `CountDownLatch.countDown()` | Giải phóng những thread đang chờ khi bộ đếm về 0 | Không hủy hoặc kết thúc mọi công việc sau mốc đó |
| `@Timeout` của JUnit | Áp giới hạn cho test theo cấu hình Jupiter | Không thay thế cleanup cho worker/HTTP/resource mà test tạo |

### Luôn có đường dọn dẹp nếu assertion thất bại

Sai:

```java
CountDownLatch release = new CountDownLatch(1);
assertTrue(something()); // Nếu fail, release không được nhả.
release.countDown();
```

Nên:

```java
CountDownLatch release = new CountDownLatch(1);
try {
    assertTrue(something());
} finally {
    release.countDown();
}
```

Với executor, luôn dùng `@AfterEach` hoặc `finally` để gọi shutdown và chờ kết thúc trong giới hạn. Nếu worker đang chờ điều kiện, nhả điều kiện trước cleanup. Nếu worker đã bị interrupt, xử lý `InterruptedException` đúng cách: trong code ứng dụng cần phục hồi interrupt flag khi không thể ném tiếp; trong test có thể cho exception lan ra nếu method khai báo `throws InterruptedException`.

## 18. Future hoàn tất không đồng nghĩa thành công

`isDone()` trả `true` khi future **kết thúc bằng bất kỳ trạng thái nào**: thành công, ngoại lệ hoặc hủy. Vì vậy:

```java
assertTrue(future.isDone());
```

**không chứng minh** result chính xác. Để kiểm tra:

- Thành công: `assertEquals(expected, future.get(timeout))`.
- Ngoại lệ: `ExecutionException` rồi kiểm tra `getCause()`.
- Cancel: `assertTrue(future.isCancelled())` và xác minh semantics hủy phù hợp.
- Timeout: xử lý `TimeoutException` như một **failure của việc chờ**, không tự coi là business timeout.

Một test có thể chủ động:

```java
CompletableFuture<String> future = new CompletableFuture<>();
future.cancel(true);

assertTrue(future.isDone());
assertTrue(future.isCancelled());
assertThrows(java.util.concurrent.CancellationException.class,
        future::join);
```

Đây là bài test **API cancellation của CompletableFuture**, không chứng minh một HTTP request đã bị hủy hoặc một supplier chạy trên executor đã dừng. Trong quy trình thật, dừng tác vụ đòi cơ chế hủy cụ thể của dependency.

## 19. Không để ngoại lệ của fire-and-forget bị mất

Một task gửi bằng:

```java
executor.execute(() -> {
    throw new IllegalStateException("Worker failed");
});
```

có thể kết thúc bằng lỗi trên thread khác; nếu test chỉ verify một lời gọi trước đó, lỗi có thể không xuất hiện ở assertion. Đây là lý do **tốt hơn nên trả `Future`/`CompletionStage`**, hoặc có error sink/exception handler mà test kiểm tra.

Ví dụ nếu dùng `ExecutorService.submit(...)`:

```java
java.util.concurrent.Future<?> task = executor.submit(() -> {
    throw new IllegalStateException("Worker failed");
});

ExecutionException failure = assertThrows(
        ExecutionException.class,
        () -> task.get(5, TimeUnit.SECONDS));
assertInstanceOf(
        IllegalStateException.class, failure.getCause());
```

`submit(...)` gói lỗi vào `Future`. Nếu không gọi `get()` hoặc không quan sát error sink, test có thể vô tình bỏ sót failure của worker.

Khi event publishing là fire-and-forget về mặt API, hãy quyết định rõ **hợp đồng quan sát lỗi**: callback/Promise, outbox, log/metric, retry queue hay endpoint truy vấn trạng thái. Unit test không nên dựa vào stack trace tự in từ worker như tiêu chí pass/fail.

## 20. Mockito và đa luồng: tránh stubbing/reset trong lúc mock đang được gọi

Mockito thường có thể **ghi nhận các lời gọi từ worker thread**, và sau khi đã đồng bộ hoàn tất, test có thể `verify(...)` mock được dùng trong tác vụ. Nhưng không nên coi mọi thao tác trên Mockito là an toàn khi các thread cùng sửa cấu hình:

- Thiết lập `when(...)`/`doAnswer(...)` **trước khi submit task**.
- Không `Mockito.reset(mock)` hoặc đổi stubbing **đồng thời** với worker đang gọi mock.
- Không verify vội khi task chưa đến một trạng thái hoàn tất, trừ khi bạn cố tình test một thời điểm trung gian đã đồng bộ.
- Giữ mock/fixture thuộc riêng một lượt test; tránh chia sẻ static mock giữa các parallel tests.
- Nếu một `Answer` ghi vào collection do nhiều worker cùng sử dụng, dùng cấu trúc thread-safe hoặc đồng bộ phù hợp.

Ví dụ nguy hiểm:

```java
List<String> observed = new ArrayList<>();

doAnswer(invocation -> {
    observed.add(invocation.getArgument(0));
    return null;
}).when(audit).recorded(anyString(), anyBoolean());
```

Với các static import phù hợp, đoạn code này có thể compile vì `getArgument(0)` suy luận kiểu `String` theo `List<String>.add(...)`. **Vấn đề thực sự là dữ liệu chia sẻ:** nhiều worker có thể cùng ghi vào `ArrayList`, vốn **không thread-safe**. Đừng nhầm lỗi đồng bộ runtime với lỗi chữ ký method hoặc lỗi cú pháp Mockito.

Nên dùng một collection có semantics concurrency phù hợp:

```java
java.util.List<String> observed =
        new java.util.concurrent.CopyOnWriteArrayList<>();

doAnswer(invocation -> {
    observed.add(invocation.getArgument(0, String.class));
    return null;
}).when(audit).recorded(anyString(), anyBoolean());
```

Với ví dụ này cần static imports `org.mockito.Mockito.doAnswer`, `org.mockito.ArgumentMatchers.anyString` và `anyBoolean`. `CopyOnWriteArrayList` thuận tiện cho lượng ghi nhỏ, nhưng không tối ưu nếu có ghi rất nhiều. Nếu một test chỉ cần assert các lời gọi mock sau `Future.get()`, **không cần tạo thêm danh sách `observed`**; Mockito đã ghi lịch sử tương tác cho verification.

**Ghi nhớ:** thread safety của các cấu trúc do bạn tạo trong `Answer` **không do Mockito tự bảo đảm**.

## 21. Scope mock static/construction và các tác vụ chạy thread khác

Một bẫy liên quan Mockito hiện đại: `mockStatic(...)` và `mockConstruction(...)` thường có scope **gắn với thread đã kích hoạt**. Nếu mở scoped mock trên thread của JUnit rồi service chuyển công việc sang executor khác, đừng giả định mock static/constructor đó sẽ được áp dụng trên worker.

Ví dụ ý tưởng:

```java
try (MockedStatic<ClockApi> clock = mockStatic(ClockApi.class)) {
    // Scoped mock này được tạo trên thread hiện tại.
    executor.execute(() -> ClockApi.now());
    // Không bảo đảm worker ở thread khác nhìn thấy static mock đó.
}
```

`ClockApi` là tên class minh họa, không phải API của JDK. Nếu code bất đồng bộ cần thời gian cố định, **inject `java.time.Clock`** vào service hoặc adapter, thay vì phụ thuộc việc static mocking có lan qua thread hay không.

Tương tự, thay việc gọi `new HttpClient(...)` bên trong worker bằng factory/adapter được inject khi điều đó là một dependency ngoài cần mô phỏng. Kỹ thuật **dependency injection** giúp test không phụ thuộc vào scope thread-local của static/constructor mocking.

## 22. Đa luồng thật khác “một task chạy bất đồng bộ”

`newSingleThreadExecutor()` là môi trường tốt để kiểm tra async completion và callback, nhưng không tạo **nhiều worker tranh chấp cùng dữ liệu**. Khi hợp đồng yêu cầu đúng dưới concurrency, test phải thực sự sắp xếp nhiều tác vụ chạy cùng lúc.

### Đồng bộ điểm xuất phát bằng latch

Một mẫu test concurrency:

```java
ExecutorService pool = Executors.newFixedThreadPool(2);
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

try {
    java.util.concurrent.Future<String> first = pool.submit(() -> {
        ready.countDown();
        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Start gate timeout");
        }
        return "FIRST";
    });

    java.util.concurrent.Future<String> second = pool.submit(() -> {
        ready.countDown();
        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Start gate timeout");
        }
        return "SECOND";
    });

    assertTrue(ready.await(5, TimeUnit.SECONDS));
    start.countDown();

    assertEquals("FIRST", first.get(5, TimeUnit.SECONDS));
    assertEquals("SECOND", second.get(5, TimeUnit.SECONDS));
} finally {
    start.countDown(); // Nhả worker kể cả khi ready/assert thất bại.
    pool.shutdownNow();
    pool.awaitTermination(5, TimeUnit.SECONDS);
}
```

Trong mẫu này, hai worker cùng tới cổng `start` trước khi bắt đầu phần code cần kiểm tra. Nó **tăng khả năng** kích hoạt race khi đặt thao tác tranh chấp sau `await`, nhưng không thể khẳng định hai CPU instruction chạy đúng cùng một nanosecond. Để kiểm tra atomicity, test còn phải assert invariant của state sau khi cả hai `Future` hoàn tất.

### Những lỗi thường làm mẫu này deadlock

- Tạo pool **1 thread** nhưng `ready = new CountDownLatch(2)`: worker thứ hai không được chạy vì worker thứ nhất chặn thread.
- Test tự `start.await()` thay vì `start.countDown()` mà không có ai nhả cổng.
- Gọi `first.get()` trước khi `start.countDown()`: chính test đang chờ task bị test chặn.
- Bỏ `finally` nên một assertion thất bại để worker chờ mãi.

`CountDownLatch` là one-shot; khi cần nhiều vòng/pha, `CyclicBarrier` hoặc `Phaser` có thể phù hợp hơn. Với barrier, phải tính đúng số bên tham gia và đặt timeout để tránh deadlock khi một participant lỗi.

## 23. Đừng assert thứ tự của những thao tác độc lập

Một test đa luồng dễ vỡ thường viết:

```java
InOrder order = inOrder(mockA, mockB);
order.verify(mockA).event("A");
order.verify(mockB).event("B");
```

Nếu hai event phát từ hai worker độc lập và nghiệp vụ **không yêu cầu A xảy ra trước B**, test này đang kiểm tra lịch chạy, không kiểm tra hợp đồng. Khi CI đổi tốc độ CPU, thứ tự có thể đảo dù code vẫn đúng.

Các lựa chọn tốt hơn:

- **Đếm tổng:** chờ hai future hoàn tất, rồi `verify(mockA).event("A")` và `verify(mockB).event("B")`.
- **Đếm số lần:** `verify(mock, times(2)).event(...)` nếu cả hai tác vụ phải phát sự kiện cùng kiểu.
- **Kiểm tra tập dữ liệu:** dùng sink thread-safe rồi so sánh như một tập, nếu thứ tự không có ý nghĩa.
- **Kiểm tra thứ tự có hợp đồng:** dùng latch hoặc logic có dependency thực, rồi `InOrder` cho chính quan hệ nghiệp vụ bắt buộc.

**Không dùng `verifyNoMoreInteractions(...)` để cấm mọi hoạt động phụ ở cuối task**, trừ khi “không phát thêm sự kiện nào” thực sự là hợp đồng.

## 24. Timeout của test không phải timeout của business operation

Hai khái niệm hay bị nhầm:

1. **Test timeout:** `future.get(5, SECONDS)` chỉ nói test không muốn chờ lâu hơn 5 giây.
2. **Business timeout:** hệ thống đặt deadline cho việc gọi inventory/HTTP, và sau deadline phải chuyển trạng thái hoặc trả lỗi xác định.

Giả sử test:

```java
assertThrows(TimeoutException.class,
        () -> future.get(1, TimeUnit.MILLISECONDS));
```

Điều này chỉ kiểm tra `Future` chưa hoàn tất trong 1 ms, rất dễ thất thường và **không chứng minh SUT xử lý business timeout**. Không nên kiểm tra timeout nghiệp vụ bằng thời gian chạy quá nhỏ.

Muốn test business timeout, hãy thiết kế cơ chế có thể điều khiển: dependency trả future chưa hoàn tất, một scheduler/clock được inject để kích hoạt deadline, và test chủ động tiến thời gian ảo hoặc kích hoạt callback timeout. Nếu bắt buộc dùng thời gian thật, hãy có deadline đủ ổn định và giới hạn rõ loại test ấy.

Không dùng `@Timeout` của JUnit như thay thế cho việc SUT có xử lý timeout ở domain layer.

## 25. Bảng chẩn đoán lỗi bất đồng bộ với Mockito

| Dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `Wanted but not invoked` chỉ trên CI | Verify trước khi worker chạy | Chờ future/latch rồi verify |
| Test pass sau khi thêm `sleep(500)` nhưng thỉnh thoảng vẫn đỏ | Dựa vào thời gian ước lượng | Thay bằng completion signal có timeout |
| Future hoàn tất nhưng audit chưa có | Audit chạy ở task tách rời sau future | Dùng future/stage hoặc signal đại diện **đúng** bước audit |
| `ExecutionException` khi `get(...)` | Worker ném exception | Kiểm tra `getCause()`, không chỉ tăng timeout |
| `CompletionException` khi `join()` | Stage hoàn tất ngoại lệ | Kiểm tra nguyên nhân gốc |
| `TimeoutException` khi `get(timeout)` | Task kẹt, chưa được schedule hoặc deadline quá hẹp | Kiểm tra latch/executor, log trạng thái, dọn tài nguyên |
| Test bị treo vô hạn | `get()` không timeout, latch chưa nhả, pool thiếu thread | Đặt timeout và `finally` giải phóng |
| `verifyNoInteractions` xanh rồi event xuất hiện sau test | Kiểm tra phủ định trước completion | Chờ workflow kết thúc hoặc giữ cổng theo hợp đồng |
| `UnnecessaryStubbingException` không ổn định | Test kết thúc trước khi worker gọi stub | Chờ task hoàn tất trước teardown của Mockito |
| Dữ liệu shared đọc sai/thiếu | Data race trên `ArrayList`/field thường | Dùng latch/future, `AtomicReference` hoặc cấu trúc thread-safe |
| Mockito static mock không tác dụng ở worker | Scoped mock gắn với thread tạo scope | Dùng DI port/Clock/factory |
| Test multi-thread luôn chạy tuần tự | Pool chỉ 1 thread hoặc các task bị chặn sai | Dùng đủ worker và đồng bộ điểm xuất phát |
| Test phụ thuộc thứ tự event độc lập | `InOrder` quá chặt | Verify từng event hoặc so sánh tập |
| Test kết thúc nhưng JVM không thoát | Executor còn non-daemon thread, worker chờ | Shutdown, release latch, awaitTermination |
| Cancel future nhưng worker vẫn chạy | `CompletableFuture.cancel(true)` không ngắt supplier | Sử dụng cancellation protocol riêng; cleanup executor |

**Chiến lược khi debug:** xác định liệu failure nằm ở **Arrange** (stub chưa đúng), **submission** (task chưa được schedule), **execution** (worker ném lỗi), **completion** (future chưa xong), **visibility** (state đọc không an toàn), hay **verification** (test quan sát sai thời điểm).

## 26. Bài tập thực hành

Giả sử ứng dụng có `AsyncEmailService` gửi thông báo qua một `EmailGateway` và trả `CompletableFuture<SendResult>`. Gateway có method:

```java
record EmailRequest(String recipient, String subject) {}
record SendResult(String recipient, boolean accepted) {}

interface EmailGateway {
    boolean send(String recipient, String subject);
}
```

Hãy xây `AsyncEmailService` nhận `EmailGateway` và `Executor` qua constructor. Khi input hợp lệ, service gọi gateway trong `CompletableFuture.supplyAsync(...)`, trả `SendResult`; input sai ném `IllegalArgumentException` đồng bộ.

### Yêu cầu

1. **Test logic bằng direct executor:** inject `Runnable::run`, stub `send(...)` trả `true`; assert `SendResult` và verify tham số.
2. **Test với executor thật:** dùng `newSingleThreadExecutor`, gọi service, đợi `future.get(5, SECONDS)`; không sử dụng `Thread.sleep`.
3. **Test gateway lỗi:** stub `thenThrow(new IllegalStateException("SMTP unavailable"))`, đợi future và assert `ExecutionException.getCause()`.
4. **Test invalid input:** assert `IllegalArgumentException` và verify không gọi gateway.
5. **Hai latch:** trong một `doAnswer` của gateway, gọi `entered.countDown()` rồi đợi `release.await(...)`; từ test, xác nhận future chưa hoàn tất sau khi nhận `entered`, cuối cùng giải phóng `release` trong `finally`.
6. **Mock verification:** so sánh việc verify ngay sau `sendAsync(...)` với verify sau `get(timeout)`. Giải thích vì sao cách đầu flaky.
7. **Chờ theo điều kiện:** nếu service chỉ phát callback thay vì trả future, tạo một `AtomicReference<SendResult>` và dùng Awaitility/polling có deadline; giải thích vì sao `ArrayList` không phù hợp khi nhiều worker cùng ghi.
8. **Thread safety:** thêm một test hai worker dùng hai latch `ready`/`start`; kiểm tra kết quả như **một tập**, không ép thứ tự khi hai email độc lập.
9. **Cleanup:** bảo đảm executor được shutdown và latch được nhả ngay cả khi assertion giữa chừng thất bại.
10. **Thiết kế:** nếu có thể sửa API, đề xuất trả một `CompletionStage<SendResult>` để caller và test quan sát completion/exception, thay vì fire-and-forget khó kiểm soát.

### Câu hỏi tự kiểm tra

- Vì sao `Future.get(timeout)` tốt hơn `Thread.sleep(200)` khi service trả future?
- `CountDownLatch.countDown()` đặt trước hay sau hành động nào thì `await()` mới chứng minh được điều test cần?
- Vì sao `verify(mock, timeout(...))` không tự chứng minh toàn bộ workflow đã hoàn tất?
- `get(timeout)` ném `TimeoutException` có nghĩa SMTP đã timeout không?
- `CompletableFuture.join()` và `get()` khác nhau ra sao khi worker ném lỗi?
- Vì sao phải nhả `release` bằng `finally`?
- Một test dùng `Runnable::run` có phát hiện race đa luồng không?
- Khi hai event không phụ thuộc nhau, vì sao `InOrder` dễ tạo flaky test?
- Vì sao `mockStatic(...)` mở ở JUnit thread có thể không áp dụng cho worker thread?

## 27. Checklist trước khi bàn giao một async unit test

1. **SUT thật** được chạy, dependency I/O được mock/fake theo ranh giới?
2. Test biết rõ **tín hiệu nào chứng minh công việc đã hoàn tất**?
3. Có `Future.get(timeout)`, latch hoặc condition wait có deadline thay cho sleep đoán?
4. Stage được chờ đã bao gồm **những side effect mà test muốn verify**?
5. **Success, rejection, exception** được kiểm tra riêng, không chỉ `isDone()`?
6. `verifyNoInteractions` chỉ được gọi sau điểm đồng bộ phù hợp hoặc khi contract bảo đảm không schedule?
7. `doAnswer` có chia sẻ state thread-safe nếu nhiều worker?
8. Mock có được stub **trước khi task bắt đầu** và không reset giữa lúc worker chạy?
9. Executor có vòng đời riêng, được shutdown trong `finally`/`@AfterEach`?
10. Mọi latch chặn worker đều có đường **giải phóng kể cả khi test fail**?
11. Test concurrency có ít nhất đủ worker tham gia, không deadlock do cấu hình pool/barrier?
12. Thứ tự được assert chỉ khi nó là **hợp đồng nghiệp vụ**?
13. Test timeout có bị nhầm với business timeout không?
14. Scope mock static/constructor có phụ thuộc thread không?
15. Kết quả cuối đã được assert bằng dữ liệu nghiệp vụ, không chỉ bằng việc Mockito nhìn thấy một lời gọi?

Nếu một mục còn mơ hồ, hãy bổ sung một **completion signal có ý nghĩa** vào thiết kế trước khi tăng số `sleep` hoặc timeout. Một điểm đồng bộ tốt thường làm cả code production lẫn test rõ trách nhiệm hơn.

## 28. Tổng kết

**Test bất đồng bộ đáng tin cậy phải chờ sự hoàn tất có thể quan sát được, không dựa vào thời gian phỏng đoán.** `Future.get(timeout, unit)` phù hợp khi SUT trả kết quả; `CountDownLatch` phù hợp khi cần điều khiển mốc bắt đầu/tiếp tục; điều kiện chờ có deadline phù hợp khi API không cung cấp completion handle. `Mockito.verify(timeout(...))` hữu ích cho một tương tác eventually observable nhưng không thay thế việc đợi toàn bộ workflow.

Hãy tách test business logic bằng **direct executor** khỏi test scheduling/concurrency dùng worker thật, kiểm tra exception từ future, đảm bảo happens-before khi đọc state, và luôn dọn executor/giải phóng latch. Cùng với Mockito stubbing và verification vừa đủ trên **SUT thật**, các kỹ thuật này giúp bộ test phát hiện lỗi bất đồng bộ thực sự mà ít phụ thuộc vào tốc độ máy hay lịch chạy của CI.
