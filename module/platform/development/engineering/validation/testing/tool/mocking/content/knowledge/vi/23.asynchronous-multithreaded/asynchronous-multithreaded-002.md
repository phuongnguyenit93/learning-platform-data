# Mock CompletableFuture ở trạng thái thành công, thất bại hoặc chưa hoàn tất

Trong chương **Bất đồng bộ và đa luồng** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta tiếp tục sử dụng test double và Mockito để cô lập phụ thuộc trong unit test Java. Khi collaborator không trả kết quả ngay mà trả `CompletableFuture<T>`, test phải điều khiển **không chỉ giá trị trả về**, mà còn **trạng thái và thời điểm hoàn tất**. Ba tình huống quan trọng nhất là: future đã hoàn thành thành công, đã hoàn thành với lỗi và **vẫn đang chờ**.

Một sai lầm phổ biến là dùng `Thread.sleep(...)` để hy vọng tác vụ đã chạy, sau đó `verify(...)`. Test kiểu này có thể đỏ ngẫu nhiên khi CI chậm, xanh giả khi callback chưa chạy hoặc bị treo khi `join()` chờ một future không bao giờ hoàn thành. Cách đáng tin cậy hơn là để **Mockito mock cổng phụ thuộc**, còn **`CompletableFuture` là đối tượng thật do test điều khiển**: `completedFuture(...)`, `failedFuture(...)` hoặc `new CompletableFuture<>()` rồi gọi `complete(...)`/`completeExceptionally(...)` vào thời điểm cần thiết.

> **Nguyên tắc:** giả lập *collaborator trả về future*, không cần giả lập *cơ chế hoạt động của future*. Kiểm tra trạng thái trước khi hoàn tất; chủ động hoàn tất future; rồi mới assert kết quả và tương tác của SUT.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt ba trạng thái chính của `CompletableFuture` và chọn cách tạo dữ liệu test phù hợp.
2. Stub một method trả `CompletableFuture<T>` với Mockito mà không tạo thread hay kết nối ngoài.
3. Dùng `complete(...)` và `completeExceptionally(...)` để kiểm chứng phản hồi bất đồng bộ và **việc chưa có tác dụng phụ khi future còn pending**.
4. Phân biệt lỗi **ném đồng bộ khi gọi method** với future **hoàn thành thất bại**; hiểu `CompletionException`, `ExecutionException` và `CancellationException`.
5. Viết test JUnit 5 cho nhánh thành công, từ chối, thất bại, chưa hoàn tất, cancellation và lỗi trong callback.
6. Biết khi nào cần executor điều khiển được, vì sao không phụ thuộc `Thread.sleep`, và khi nào `verify(timeout(...))` chỉ là công cụ chờ có giới hạn chứ không thay thế đồng bộ đúng cách.
7. Chọn assertion/verification vừa đủ, tránh phụ thuộc vào số thread, thứ tự scheduling hay helper nội bộ.

## 2. Ba trạng thái cần giả lập

`CompletableFuture<T>` là một đối tượng Java mang **kết quả sẽ có trong tương lai**. Một future chưa hoàn thành có thể chuyển sang hoàn thành bình thường, hoàn thành ngoại lệ hoặc bị hủy. Các trạng thái kết thúc không quay lại pending.

| Tình huống | Tạo trong test Java 17 | `isDone()` | `join()` |
| --- | --- | --- | --- |
| **Thành công** | `CompletableFuture.completedFuture(value)` | `true` | Trả `value`. |
| **Thất bại** | `CompletableFuture.failedFuture(error)` | `true` | Thường ném `CompletionException` chứa nguyên nhân `error`. |
| **Chưa hoàn tất** | `new CompletableFuture<T>()` | `false` | **Chặn luồng** đến khi hoàn tất; đừng gọi tùy tiện. |
| **Hủy** | `pending.cancel(true)` | `true` | Trên chính future bị hủy, ném `CancellationException`. |

`completedFuture` và `failedFuture` tạo các future **đã kết thúc**, không đòi hỏi thread thật chạy. `new CompletableFuture<>()` tạo một future đang chờ; test có thể tự kích hoạt:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> pending = new CompletableFuture<>();

// Trong giai đoạn đầu: pending.isDone() == false.
pending.complete("READY");

// Từ đây: pending.isDone() == true và pending.join() == "READY".
```

Hoặc cho nó thất bại:

```java
CompletableFuture<String> pending = new CompletableFuture<>();

pending.completeExceptionally(
        new IllegalStateException("Remote dependency failed"));
```

`complete(...)` và `completeExceptionally(...)` trả `boolean` cho biết thao tác **có thực sự đưa future từ chưa hoàn tất sang trạng thái kết thúc hay không**. Nếu một future đã hoàn thành, lần hoàn tất tiếp theo thông thường không thay đổi kết quả đã được thiết lập.

### Minh họa vòng đời

```mermaid
flowchart TD
    A["Future chưa hoàn tất"] -->|"complete(value)"| B["Hoàn tất thành công"]
    A -->|"completeExceptionally(error)"| C["Hoàn tất thất bại"]
    A -->|"cancel(...)"| D["Bị hủy"]
    B --> E["Các stage phụ thuộc được kích hoạt"]
    C --> F["Các stage phụ thuộc chuyển sang lỗi<br/>hoặc được xử lý bằng handle/exceptionally"]
    D --> G["Các stage phụ thuộc có thể hoàn tất ngoại lệ"]
```

**Quan trọng:** một future `isDone() == true` chưa đủ để chứng minh thành công. Cần phân biệt `isCompletedExceptionally()`, `isCancelled()` và kết quả/ngoại lệ mà hợp đồng quy định. Một stage được tạo bởi `thenApply(...)` có **trạng thái riêng**; nó có thể chờ hoặc thất bại do callback dù future nguồn đã thành công.

## 3. Mockito nên mock phụ thuộc, không mock chính CompletableFuture

Giả sử giao diện lấy kết quả đặt chỗ:

```java
interface ReservationGateway {
    CompletableFuture<Reservation> reserve(
            String orderId, int quantity);
}
```

Lựa chọn rõ ràng là **mock `ReservationGateway`**, rồi trả một future thật:

```java
ReservationGateway gateway = mock(ReservationGateway.class);

when(gateway.reserve("ORD-1", 2))
        .thenReturn(CompletableFuture.completedFuture(
                new Reservation("RES-1", true)));
```

Điểm lợi:

- Mockito chịu trách nhiệm **stubbing** và ghi nhận interaction `reserve(...)`.
- Java `CompletableFuture` thật chịu trách nhiệm hoàn tất, gọi callback, lan truyền lỗi.
- Test không phải stub những method của chính `CompletableFuture` như `thenApply`, `join`, `isDone`.
- Dễ kiểm tra **trạng thái chưa hoàn tất** và tự quyết định thời điểm callback được kích hoạt.

**Tránh mặc định viết:**

```java
// Phản ví dụ: thường tạo ra một fake future sai hành vi.
CompletableFuture<Reservation> future =
        mock(CompletableFuture.class);

// Nếu không stub hàng loạt phương thức như thenApply(...),
// code dùng future này dễ nhận null hoặc behavior không thực tế.
```

Ở ví dụ phản diện, Mockito có thể trả giá trị mặc định cho `thenApply(...)` thay vì một stage thật. Điều đó khiến test kiểm tra **cách ta cấu hình mock của CompletableFuture**, không kiểm tra cách SUT sử dụng completion pipeline thực tế.

### Ba kiểu stub thường dùng

```java
// 1. Đã hoàn tất thành công:
when(gateway.reserve("ORD-1", 2))
        .thenReturn(CompletableFuture.completedFuture(
                new Reservation("RES-1", true)));

// 2. Đã hoàn tất với lỗi:
when(gateway.reserve("ORD-2", 2))
        .thenReturn(CompletableFuture.failedFuture(
                new IllegalStateException("Gateway unavailable")));

// 3. Chưa hoàn tất, do test làm chủ:
CompletableFuture<Reservation> pending = new CompletableFuture<>();

when(gateway.reserve("ORD-3", 2))
        .thenReturn(pending);
```

Đây là các đoạn minh họa stubbing; có thể đặt vào **các test riêng** thay vì gộp tất cả stub trong `@BeforeEach`. Với `MockitoExtension` ở chế độ strict stubbing, stub không được sử dụng có thể dẫn đến `UnnecessaryStubbingException`. Cấu hình chính xác một kịch bản trong đúng test sẽ dễ hiểu và ít lỗi hơn.

## 4. Ví dụ nghiệp vụ: xác nhận đơn sau khi đặt chỗ thành công

Ta xây dựng một **SUT thật** tên `OrderConfirmationService`. Nó gọi gateway để giữ hàng, rồi mới gửi sự kiện xác nhận nếu kết quả thành công. SUT không được phát sự kiện khi chưa có kết quả, khi gateway báo lỗi hoặc khi số lượng hàng bị từ chối.

**Hợp đồng nghiệp vụ:**

1. `orderId` phải khác `null`/trắng; `quantity` phải lớn hơn 0. Input sai được biểu diễn bằng **future thất bại**, thay vì ném trực tiếp khỏi method `confirm(...)`.
2. Với input hợp lệ, SUT gọi `ReservationGateway.reserve(orderId, quantity)` đúng một lần.
3. Khi future gateway chưa hoàn tất, future kết quả cũng phải chưa hoàn tất; **chưa phát `OrderConfirmed`**.
4. Khi gateway trả `Reservation(accepted = true)`, SUT phát `OrderConfirmed` với đúng mã đơn, mã đặt chỗ và thời điểm từ `Clock`; sau đó trả `Confirmation`.
5. Khi gateway trả `accepted = false`, future kết quả thất bại bằng `ReservationRejectedException` và không phát sự kiện xác nhận.
6. Khi gateway hoàn thành với lỗi, future kết quả phản ánh lỗi; không phát sự kiện.
7. Nếu publisher ném lỗi đồng bộ trong callback, stage kết quả phải hoàn thành thất bại. Test **không suy ra** broker đã nhận sự kiện hay chưa.

Sơ đồ:

```mermaid
flowchart TD
    S["confirm(orderId, quantity)"] --> V{"Input hợp lệ?"}
    V -->|Không| F["failedFuture(IllegalArgumentException)"]
    V -->|Có| R["Gateway reserve() -> CompletableFuture"]
    R --> P{"Trạng thái future gateway"}
    P -->|Pending| W["Kết quả chờ<br/>không publish"]
    P -->|Failed| X["Kết quả thất bại<br/>không publish"]
    P -->|Success| A{"Reservation accepted?"}
    A -->|Không| J["Kết quả thất bại<br/>ReservationRejectedException"]
    A -->|Có| E["Publisher.publish(event)<br/>trong callback thenApply"]
    E --> C["Confirmation thành công"]
```

### Mã sản xuất Java 17

Đặt các kiểu vào các file Java riêng cùng package khi đưa vào dự án. Chúng được trình bày chung để dễ đọc:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.concurrent.CompletableFuture;

record Reservation(String reservationId, boolean accepted) {}

record OrderConfirmed(
        String orderId,
        String reservationId,
        Instant confirmedAt) {}

record Confirmation(
        String orderId,
        String reservationId,
        Instant confirmedAt) {}

interface ReservationGateway {
    CompletableFuture<Reservation> reserve(
            String orderId, int quantity);
}

interface ConfirmationPublisher {
    void publish(OrderConfirmed event);
}

final class ReservationRejectedException extends RuntimeException {
    ReservationRejectedException(String message) {
        super(message);
    }
}

final class OrderConfirmationService {
    private final ReservationGateway gateway;
    private final ConfirmationPublisher publisher;
    private final Clock clock;

    OrderConfirmationService(
            ReservationGateway gateway,
            ConfirmationPublisher publisher,
            Clock clock) {
        this.gateway = gateway;
        this.publisher = publisher;
        this.clock = clock;
    }

    CompletableFuture<Confirmation> confirm(
            String orderId, int quantity) {

        if (orderId == null || orderId.isBlank() || quantity <= 0) {
            return CompletableFuture.failedFuture(
                    new IllegalArgumentException("Invalid order"));
        }

        CompletableFuture<Reservation> source =
                gateway.reserve(orderId, quantity);

        // Không gọi join() hoặc get() ở đây: không chặn luồng.
        return source.thenApply(reservation -> {
            if (!reservation.accepted()) {
                throw new ReservationRejectedException(
                        "Reservation rejected");
            }

            Instant now = Instant.now(clock);
            publisher.publish(new OrderConfirmed(
                    orderId, reservation.reservationId(), now));

            return new Confirmation(
                    orderId, reservation.reservationId(), now);
        });
    }
}
```

**Điểm thiết kế đáng chú ý:**

- `ReservationGateway` là **collaborator** được mock; `OrderConfirmationService` chạy thật.
- `Reservation`, `Confirmation` và `OrderConfirmed` là các **record dữ liệu thật**, phù hợp để assert bằng `equals` theo giá trị.
- `Clock.fixed(...)` cho test xác định thời điểm mà không mock static `Instant.now()`.
- SUT dùng `thenApply(...)`; nếu future nguồn đang chờ, callback chưa chạy và phương thức `confirm` trả về một future kết quả đang chờ.
- Nếu future nguồn đã hoàn thành, callback **có thể chạy ngay trong lúc gọi `thenApply`**. “API trả future” không đồng nghĩa “chắc chắn chạy ở thread khác”.
- Ví dụ giả định gateway tuân thủ hợp đồng **không trả `null` future** và trả `Reservation` hợp lệ khi hoàn tất bình thường. Nếu collaborator vi phạm hợp đồng này, cần chiến lược xử lý riêng.

`thenApply` là một stage biến đổi kết quả, không bắt buộc tạo thêm thread. Nếu muốn ép xử lý trên một executor, có thể sử dụng `thenApplyAsync(..., executor)`; khi đó cách kiểm thử phải kiểm soát lịch xử lý hoặc chờ completion theo hợp đồng.

## 5. Lớp test đầy đủ: thành công, thất bại và đang chờ

Ví dụ dùng JUnit Jupiter, `mockito-core`, `mockito-junit-jupiter` và Java 17. File `OrderConfirmationServiceTest.java` nằm cùng package với mã sản xuất ở mục 4.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class OrderConfirmationServiceTest {
    private static final Instant FIXED_NOW =
            Instant.parse("2026-11-05T08:30:00Z");

    @Mock ReservationGateway gateway;
    @Mock ConfirmationPublisher publisher;

    private OrderConfirmationService sut;

    @BeforeEach
    void setUp() {
        Clock clock = Clock.fixed(FIXED_NOW, ZoneOffset.UTC);
        sut = new OrderConfirmationService(gateway, publisher, clock);
    }

    @Test
    void completedGatewayFutureProducesConfirmationAndEvent() {
        // Arrange: một future thật đã hoàn tất thành công.
        when(gateway.reserve("ORD-1", 2))
                .thenReturn(CompletableFuture.completedFuture(
                        new Reservation("RES-1", true)));

        // Act
        CompletableFuture<Confirmation> result =
                sut.confirm("ORD-1", 2);

        // Assert: thenApply không async, nguồn đã hoàn tất,
        // nên stage kết quả đã hoàn tất trong ví dụ này.
        assertTrue(result.isDone());
        assertEquals(
                new Confirmation("ORD-1", "RES-1", FIXED_NOW),
                result.join());

        verify(gateway).reserve("ORD-1", 2);
        verify(publisher).publish(
                new OrderConfirmed("ORD-1", "RES-1", FIXED_NOW));
    }

    @Test
    void failedGatewayFuturePropagatesCauseWithoutPublishing() {
        IllegalStateException failure =
                new IllegalStateException("Inventory unavailable");

        when(gateway.reserve("ORD-2", 2))
                .thenReturn(CompletableFuture.failedFuture(failure));

        CompletableFuture<Confirmation> result =
                sut.confirm("ORD-2", 2);

        assertTrue(result.isCompletedExceptionally());

        CompletionException thrown = assertThrows(
                CompletionException.class, () -> result.join());
        assertSame(failure, thrown.getCause());

        verify(gateway).reserve("ORD-2", 2);
        verifyNoInteractions(publisher);
    }

    @Test
    void pendingFutureDoesNotPublishUntilCompletedSuccessfully() {
        CompletableFuture<Reservation> pending =
                new CompletableFuture<>();

        when(gateway.reserve("ORD-3", 2)).thenReturn(pending);

        CompletableFuture<Confirmation> result =
                sut.confirm("ORD-3", 2);

        // Trước khi nguồn hoàn tất:
        assertFalse(pending.isDone());
        assertFalse(result.isDone());
        verify(gateway).reserve("ORD-3", 2);
        verifyNoInteractions(publisher);

        // Test chủ động kích hoạt completion, không sleep.
        assertTrue(pending.complete(new Reservation("RES-3", true)));

        // thenApply thông thường được thực thi trong completion.
        assertEquals(
                new Confirmation("ORD-3", "RES-3", FIXED_NOW),
                result.join());
        verify(publisher).publish(
                new OrderConfirmed("ORD-3", "RES-3", FIXED_NOW));
    }

    @Test
    void pendingFutureMayCompleteExceptionallyLater() {
        CompletableFuture<Reservation> pending =
                new CompletableFuture<>();
        when(gateway.reserve("ORD-4", 1)).thenReturn(pending);

        CompletableFuture<Confirmation> result =
                sut.confirm("ORD-4", 1);

        assertFalse(result.isDone());
        verifyNoInteractions(publisher);

        IllegalStateException failure =
                new IllegalStateException("Gateway disconnected");
        assertTrue(pending.completeExceptionally(failure));

        CompletionException thrown = assertThrows(
                CompletionException.class, () -> result.join());
        assertSame(failure, thrown.getCause());
        verifyNoInteractions(publisher);
    }

    @Test
    void unsuccessfulReservationFailsWithoutPublishing() {
        when(gateway.reserve("ORD-5", 1))
                .thenReturn(CompletableFuture.completedFuture(
                        new Reservation("RES-5", false)));

        CompletableFuture<Confirmation> result =
                sut.confirm("ORD-5", 1);

        CompletionException thrown = assertThrows(
                CompletionException.class, () -> result.join());

        assertTrue(
                thrown.getCause() instanceof ReservationRejectedException);
        assertEquals("Reservation rejected",
                thrown.getCause().getMessage());
        verify(gateway).reserve("ORD-5", 1);
        verifyNoInteractions(publisher);
    }

    @Test
    void publisherExceptionFailsDependentStage() {
        when(gateway.reserve("ORD-6", 2))
                .thenReturn(CompletableFuture.completedFuture(
                        new Reservation("RES-6", true)));

        OrderConfirmed expectedEvent =
                new OrderConfirmed("ORD-6", "RES-6", FIXED_NOW);

        // publish là void, nên dùng doThrow.
        IllegalStateException publishFailure =
                new IllegalStateException("Publisher unavailable");
        doThrow(publishFailure)
                .when(publisher).publish(expectedEvent);

        CompletableFuture<Confirmation> result =
                sut.confirm("ORD-6", 2);

        CompletionException thrown = assertThrows(
                CompletionException.class, () -> result.join());
        assertSame(publishFailure, thrown.getCause());

        verify(gateway).reserve("ORD-6", 2);
        verify(publisher).publish(expectedEvent);
    }

    @Test
    void invalidInputReturnsFailedFutureWithoutCallingDependencies() {
        CompletableFuture<Confirmation> result =
                sut.confirm(" ", 2);

        // API contract chọn failed future, không ném trực tiếp.
        CompletionException thrown = assertThrows(
                CompletionException.class, () -> result.join());
        assertTrue(
                thrown.getCause() instanceof IllegalArgumentException);
        assertEquals("Invalid order", thrown.getCause().getMessage());

        verifyNoInteractions(gateway, publisher);
    }

    @Test
    void cancellingSourceFailsDependentStageWithoutPublishing() {
        CompletableFuture<Reservation> pending =
                new CompletableFuture<>();
        when(gateway.reserve("ORD-7", 1)).thenReturn(pending);

        CompletableFuture<Confirmation> result =
                sut.confirm("ORD-7", 1);

        assertTrue(pending.cancel(true));
        assertTrue(pending.isCancelled());

        // Future nguồn bị hủy; stage thenApply phụ thuộc thất bại.
        CompletionException thrown = assertThrows(
                CompletionException.class, () -> result.join());
        assertTrue(thrown.getCause() instanceof CancellationException);
        verifyNoInteractions(publisher);
    }
}
```

Các test trên dùng future **thật**, nên phương thức `thenApply` và propagation of failure được Java triển khai thật. Mỗi test có collaborator mock riêng do `MockitoExtension` chuẩn bị, không sử dụng shared static mocks hoặc state từ lượt trước.

### Từ góc nhìn nghiệp vụ, tám ca này chứng minh gì?

| Ca | Future do mock gateway trả về | Điều quan trọng cần assert |
| --- | --- | --- |
| Thành công ngay | `completedFuture(accepted=true)` | Confirmation đúng, publisher nhận event đúng. |
| Lỗi ngay | `failedFuture(error)` | Future kết quả thất bại, không publish. |
| Chưa hoàn tất rồi thành công | `new CompletableFuture<>()` → `complete(value)` | Trước đó không publish; sau đó có confirmation/event. |
| Chưa hoàn tất rồi thất bại | `new CompletableFuture<>()` → `completeExceptionally(error)` | Lỗi lan truyền, không publish. |
| Gateway trả kết quả từ chối | `completedFuture(accepted=false)` | SUT biến kết quả thành lỗi nghiệp vụ, không publish. |
| Publisher lỗi | `completedFuture(accepted=true)` + `doThrow` | Callback fail; future kết quả chuyển thành lỗi. |
| Đầu vào sai | Không gọi gateway | Trả failed future có nguyên nhân validation; không I/O. |
| Hủy nguồn | `new CompletableFuture<>()` → `cancel(true)` | Stage phụ thuộc thất bại, không publish. |

Với ca pending, **`verifyNoInteractions(publisher)` trước khi complete** chỉ khẳng định chưa phát event *đến thời điểm đó*. Đó **không phải** lời bảo đảm “publisher sẽ không bao giờ được gọi”: chính test tiếp tục `complete(...)` và sau đó kỳ vọng nó được gọi.

## 6. Mô phỏng future đã hoàn tất thành công

Cú pháp dễ dùng nhất:

```java
when(gateway.reserve("ORD-1", 2))
        .thenReturn(CompletableFuture.completedFuture(
                new Reservation("RES-1", true)));
```

SUT gọi gateway, nhận kết quả đã có. Trong ví dụ dùng `thenApply` không có hậu tố `Async`, callback có thể chạy ngay lúc stage được gắn. Vì vậy test nên kiểm tra **giá trị và tác dụng phụ**, không khẳng định “phải có một thread mới”.

Đây cũng là lý do unit test với future đã hoàn thành rất nhanh: nó không cần executor hay thời gian thực. Tuy nhiên, nó **không phát hiện** các lỗi chỉ xuất hiện khi future vẫn pending hoặc hoàn tất sau khi SUT trả về. Vì thế cần ca pending riêng.

### Đừng chỉ stub kết quả rồi kiểm tra chính stub

```java
// Giá trị học thấp: test chỉ gọi mock trực tiếp và đọc thứ đã stub.
CompletableFuture<Reservation> value =
        gateway.reserve("ORD-1", 2);
assertEquals("RES-1", value.join().reservationId());
```

Phép assertion này không kiểm tra logic của `OrderConfirmationService`. Trong unit test có giá trị, **Act phải chạy SUT thật** và assert cách SUT biến kết quả gateway thành confirmation/event.

## 7. Mô phỏng future thất bại và phân biệt lỗi đồng bộ

Một method trả `CompletableFuture<T>` có ít nhất hai cách thất bại khác nhau:

**Cách A — Method trả về một future đã hoàn tất với lỗi:**

```java
IllegalStateException failure =
        new IllegalStateException("Gateway unavailable");

when(gateway.reserve("ORD-2", 2))
        .thenReturn(CompletableFuture.failedFuture(failure));

CompletableFuture<Confirmation> result =
        sut.confirm("ORD-2", 2);

// confirm() trả về một future; lỗi biểu hiện khi join().
CompletionException error = assertThrows(
        CompletionException.class, () -> result.join());
assertSame(failure, error.getCause());
```

**Cách B — Chính method collaborator ném lỗi ngay khi được gọi:**

```java
when(gateway.reserve("ORD-2", 2))
        .thenThrow(new IllegalStateException("Synchronous failure"));

// Với SUT ở mục 4, reserve(...) ném lỗi trước khi future nguồn
// được trả về, nên confirm(...) cũng ném trực tiếp:
assertThrows(IllegalStateException.class,
        () -> sut.confirm("ORD-2", 2));
```

Hai đoạn là **các kịch bản thay thế**, không phải đặt đồng thời trong cùng test. Sự khác biệt ảnh hưởng hợp đồng:

- `failedFuture`: method trả về bình thường bằng một future **thất bại**; bên gọi kiểm tra future/stage.
- `thenThrow`: chưa có future; exception truyền trực tiếp qua call stack nếu SUT không bắt và chuyển đổi nó.
- Nếu một API hứa **luôn trả future**, nó cần quyết định có bắt cả lỗi đồng bộ từ collaborator rồi chuyển thành failed future hay không. Ví dụ production ở mục 4 chỉ chuyển input validation thành failed future; nó **không tự bắt** lỗi đồng bộ bất thường do gateway ném.

Không dùng `thenThrow(...)` để kiểm tra nhánh **asynchronous completion failure** nếu contract của collaborator là báo lỗi qua future. Điều đó có thể khiến bạn kiểm thử **một đường đi khác** với đường đi thực tế.

### join(), get() và ngoại lệ có hình dạng khác nhau

| Cách lấy kết quả | Future thành công | Future hoàn tất ngoại lệ | Future đang pending |
| --- | --- | --- | --- |
| `join()` | Trả giá trị. | Thường ném `CompletionException`, nguyên nhân nằm ở `getCause()`. | Chờ **không có timeout mặc định**. |
| `get()` | Trả giá trị. | Ném `ExecutionException`, nguyên nhân ở `getCause()`; còn khai báo `InterruptedException`. | Chờ **không có timeout mặc định**. |
| `get(timeout, unit)` | Trả giá trị. | `ExecutionException` nếu lỗi. | Có thể ném `TimeoutException` khi chưa hoàn tất sau khoảng chờ. |
| `getNow(fallback)` | Trả giá trị. | Có thể ném `CompletionException`. | Trả `fallback`; không chặn. |

Khi gọi `join()` **trực tiếp trên future bị hủy**, Java ném `CancellationException`. Với **dependent stage** từ `thenApply`, cancellation của nguồn thường làm dependent hoàn tất ngoại lệ, và `dependent.join()` có thể ném `CompletionException` với `CancellationException` là nguyên nhân, như trong test đầy đủ.

Đừng viết `assertThrows(IllegalStateException.class, result::join)` cho một future đã thất bại bằng `IllegalStateException`: thông thường bạn cần kiểm tra `CompletionException` **và** `getCause()`. Hãy khẳng định loại lỗi theo tầng trừu tượng phù hợp, không nuốt mất nguyên nhân gốc.

## 8. Future chưa hoàn tất: điều khiển chính xác thời điểm callback chạy

Đây là trọng tâm khi kiểm thử workflow bất đồng bộ. Một test chỉ sử dụng `completedFuture` không chứng minh rằng SUT **chờ đúng thời điểm** trước khi gửi sự kiện. Cần tạo pending future:

```java
CompletableFuture<Reservation> pending = new CompletableFuture<>();
when(gateway.reserve("ORD-3", 2)).thenReturn(pending);

CompletableFuture<Confirmation> result =
        sut.confirm("ORD-3", 2);

// Chưa có kết quả từ gateway.
assertFalse(result.isDone());
verifyNoInteractions(publisher);

// Chỉ lúc này gateway mới "trả lời".
pending.complete(new Reservation("RES-3", true));

assertEquals(
        new Confirmation("ORD-3", "RES-3", FIXED_NOW),
        result.join());
verify(publisher).publish(
        new OrderConfirmed("ORD-3", "RES-3", FIXED_NOW));
```

Ở đoạn này, `FIXED_NOW` và `sut`/mocks được khởi tạo như lớp test đầy đủ. Việc test gọi `pending.complete(...)` **chính là tín hiệu đồng bộ xác định**. Không cần ngủ 100ms để đợi “gateway” vì không có gateway thật.

### Pending rồi lỗi

```java
CompletableFuture<Reservation> pending = new CompletableFuture<>();
when(gateway.reserve("ORD-4", 1)).thenReturn(pending);

CompletableFuture<Confirmation> result = sut.confirm("ORD-4", 1);

assertFalse(result.isDone());
verifyNoInteractions(publisher);

pending.completeExceptionally(
        new IllegalStateException("Inventory timeout"));

assertThrows(CompletionException.class, () -> result.join());
verifyNoInteractions(publisher);
```

Trong test đầy đủ, ta còn kiểm tra `thrown.getCause()` để không nhầm lỗi timeout với lỗi validation hay một `NullPointerException` phát sinh do bug của SUT.

### Kiểm tra ngưỡng thời gian mà không blocking vô hạn

Khi future **cố ý còn pending**, **không gọi `join()`** chỉ để khẳng định nó đang chờ: thread test sẽ đứng lại đến khi có ai đó hoàn tất nó. Thay bằng `assertFalse(result.isDone())`. Nếu bắt buộc chờ tác vụ thật có thể hoàn tất từ luồng khác, dùng một cơ chế hoàn tất có giới hạn như `get(timeout, unit)`, nhưng không biến timeout ngắn thành phép đo tốc độ máy/CI.

Trường hợp muốn kiểm tra timeouts của chính nghiệp vụ, hãy tiêm **clock/scheduler/timer abstraction có thể điều khiển** hoặc kiểm thử thành phần timeout riêng. Chỉ thay `Clock` không tự điều khiển các timer nội bộ của `CompletableFuture.orTimeout(...)`; các API timeout ấy dựa vào cơ chế lập lịch thực của thư viện.

## 9. Đã complete nguồn không có nghĩa mọi callback luôn ở thread khác

Tên `CompletableFuture` dễ khiến người học nghĩ rằng tất cả callback đều chạy “ở background”. Sự thật phụ thuộc operator:

| Operator | Ý nghĩa | Điều cần chú ý trong test |
| --- | --- | --- |
| `thenApply(fn)` | Biến đổi kết quả khi nguồn thành công. | Có thể chạy ngay trên thread đang gắn stage hoặc thread hoàn tất nguồn. |
| `thenApplyAsync(fn)` | Lên lịch callback bất đồng bộ với executor mặc định. | Có thêm scheduling; không mặc định thread test là thread callback. |
| `thenApplyAsync(fn, executor)` | Lên lịch qua executor chỉ định. | **Có thể tiêm executor có thể điều khiển**. |
| `thenCompose(fn)` | Chuỗi hóa một thao tác khác trả future/stage, tránh nested future. | Result chờ cả stage tiếp theo; phù hợp publisher bất đồng bộ. |
| `handle((value, error) -> ...)` | Xử lý cả thành công lẫn thất bại. | Có thể biến lỗi thành thành công; phải test hợp đồng fallback. |
| `exceptionally(error -> ...)` | Phục hồi có chủ đích khi lỗi. | Nếu trả fallback, future kết quả có thể thành công dù nguồn thất bại. |
| `whenComplete((value, error) -> ...)` | Quan sát completion với side effect. | Không mặc định thay đổi kết quả, nhưng callback cũng có thể ném lỗi. |

**Ví dụ quan trọng:** trong `OrderConfirmationService`, `publisher.publish(...)` nằm trong `thenApply`, không dùng `Async`. Khi test `pending.complete(reservation)` trên thread test, callback cũng có thể chạy trong chính lời gọi `complete(...)` đó. Với code dùng `thenApplyAsync` trên executor riêng, `complete(...)` có thể **chỉ xếp việc**; cần chờ hoặc tự chạy executor trước khi `verify(publisher)`.

Không dựa vào `Thread.currentThread().getName()` như một phần của contract nếu yêu cầu nghiệp vụ không quy định executor/thread cụ thể.

## 10. Khi cần kiểm soát scheduling: executor thủ công trong test

Một cách kiểm thử callback được lên lịch là cấp một `Executor` có thể điều khiển. Mẫu sau không sử dụng `Thread.sleep`, không tạo worker thread và cho phép test xác định **khi nào runnable thực sự chạy**.

```java
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.concurrent.Executor;

final class ManualExecutor implements Executor {
    private final Queue<Runnable> tasks = new ArrayDeque<>();

    @Override
    public void execute(Runnable task) {
        tasks.add(task);
    }

    int queuedTasks() {
        return tasks.size();
    }

    void runAll() {
        Runnable task;
        while ((task = tasks.poll()) != null) {
            task.run();
        }
    }
}
```

Test JUnit 5 độc lập:

```java
import java.util.concurrent.CompletableFuture;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ManualExecutorTest {
    @Test
    void asyncCallbackRunsOnlyWhenExecutorIsAdvanced() {
        ManualExecutor executor = new ManualExecutor();
        CompletableFuture<String> source = new CompletableFuture<>();

        CompletableFuture<String> mapped =
                source.thenApplyAsync(String::toUpperCase, executor);

        // Hoàn tất nguồn chỉ đưa callback vào executor đang kiểm soát.
        assertTrue(source.complete("ready"));
        assertFalse(mapped.isDone());
        assertEquals(1, executor.queuedTasks());

        // Chủ động thực thi các task đã xếp.
        executor.runAll();

        assertTrue(mapped.isDone());
        assertEquals("READY", mapped.join());
    }
}
```

Ví dụ này kiểm thử **ngữ nghĩa lập lịch của một stage mẫu**. Khi đưa vào SUT thực tế, hãy tiêm executor vào constructor hoặc abstraction thực thi, rồi assert đầu ra/tác dụng phụ sau `runAll()`. Không cần verify từng lần executor gọi `execute(...)` trừ khi đó là hợp đồng cần bảo vệ.

**Giới hạn:** `ManualExecutor` trên chạy task trong thread test và không chứng minh an toàn đa luồng, race, visibility hoặc hành vi executor production. Nó giúp kiểm thử **thứ tự pha** một cách xác định. Các yêu cầu thread-safety thực sự cần thêm test đồng thời/integration phù hợp.

### Executor trực tiếp có phải “async thật” không?

Có thể dùng `Executor direct = Runnable::run;` trong test để giảm bất định và chạy task ngay trên thread hiện tại. Đây là **test executor**, không đại diện cho executor production. Nếu muốn chứng minh rằng callback **chưa chạy** trước khi executor nhận lệnh, `ManualExecutor` hữu ích hơn direct executor.

## 11. Verify chỉ sau khi future đạt trạng thái thích hợp

Với tác vụ chưa hoàn tất, thứ tự assertion có ý nghĩa:

```mermaid
flowchart TD
    A["Stub gateway trả pending future"] --> B["Gọi SUT"]
    B --> C["Assert result chưa done"]
    C --> D["Verify chưa publish"]
    D --> E["Test complete hoặc completeExceptionally"]
    E --> F["Đợi/kiểm tra completion có kiểm soát"]
    F --> G["Assert kết quả và verify nghiệp vụ"]
```

Những lỗi phổ biến:

**Lỗi A — Verify quá sớm rồi quy kết SUT không publish:**

```java
CompletableFuture<Reservation> pending = new CompletableFuture<>();
when(gateway.reserve("ORD-X", 1)).thenReturn(pending);

sut.confirm("ORD-X", 1);

// Ở đây chưa có reservation; không publish là hành vi đúng.
verifyNoInteractions(publisher);
```

Đoạn trên chỉ kiểm tra trạng thái tạm thời. Phải thêm một ca hoàn tất future nếu hợp đồng yêu cầu publish khi thành công.

**Lỗi B — `Thread.sleep` để chờ callback:**

```java
// Không nên:
// Thread.sleep(200);
// verify(publisher).publish(expectedEvent);
```

Thời gian 200ms không phải tín hiệu nghiệp vụ. Test có thể bị gián đoạn bởi tải CPU hoặc executor. Sử dụng `pending.complete(...)` + completion của stage, hoặc scheduler/executor điều khiển được.

**Lỗi C — `verify(timeout(...))` được coi là bằng chứng liveness:**

Mockito có `verify(mock, timeout(ms))` để **chờ tới một giới hạn** cho interaction xuất hiện. API này đôi khi hữu ích với code bạn không điều khiển được scheduler, nhưng nó không thay thế được việc chờ **future đại diện cho kết quả nghiệp vụ**, và có thể làm test chậm hoặc nhạy với tải CI.

Nếu SUT trả `CompletableFuture<Confirmation> result`, ưu tiên **chờ hoặc điều khiển completion của `result`** rồi mới `verify`. Với ca đang pending, đừng dùng `timeout` làm cách tạo completion giả: nó không làm future hoàn thành.

### Mockito verification và ranh giới bất đồng bộ

`verify(publisher).publish(event)` sau khi result hoàn thành thành công chứng minh lời gọi publisher mà SUT thực hiện trong pipeline đã xảy ra. Nó **không chứng minh** message đã được broker nhận nếu publisher chỉ là mock, và không chứng minh một consumer ngoài tiến trình đã xử lý. Tương tự, `verifyNoInteractions(publisher)` sau future thất bại chỉ bảo vệ boundary SUT trong kịch bản đó.

## 12. Cancellation khác timeout và lỗi nghiệp vụ

`cancel(true)` trên `CompletableFuture` có ngữ nghĩa **hoàn tất future theo hướng hủy**. Trong triển khai `CompletableFuture`, tham số `mayInterruptIfRunning` **không mang bảo đảm ngắt một worker thread đang chạy** như cách người mới có thể tưởng từ các API `Future` khác.

Ví dụ:

```java
CompletableFuture<Reservation> pending = new CompletableFuture<>();
CompletableFuture<String> dependent =
        pending.thenApply(Reservation::reservationId);

pending.cancel(true);

assertTrue(pending.isCancelled());
assertTrue(dependent.isCompletedExceptionally());
```

Nếu gọi `pending.join()`, bạn nhận `CancellationException` trực tiếp. Với dependent, thường gặp `CompletionException` bọc `CancellationException` khi `join()`. Vì vậy kiểm thử phải chỉ rõ **đang kiểm tra future nguồn hay dependent stage**.

**Không đồng nhất:**

- **Cancellation:** thao tác hủy theo API của future; không tự có nghĩa bên ngoài đã dừng xử lý.
- **Timeout:** một giới hạn thời gian chờ/điều kiện lập lịch bị vượt qua; không bảo đảm request từ xa chưa hoàn tất.
- **Gateway failure:** API báo một lỗi cụ thể; contract quyết định retry hay trả thất bại.
- **Reservation rejected:** nghiệp vụ chủ động từ chối dù future gateway **hoàn tất thành công** với một giá trị `accepted=false`.

Phân biệt rõ sẽ giúp chọn đúng `failedFuture`, `completeExceptionally`, `cancel` hoặc kết quả nghiệp vụ cụ thể.

## 13. Hợp đồng lỗi: đừng vô tình nuốt lỗi bằng exceptionally

Ví dụ callback phục hồi lỗi:

```java
CompletableFuture<String> source =
        CompletableFuture.failedFuture(
                new IllegalStateException("Unavailable"));

CompletableFuture<String> recovered =
        source.exceptionally(error -> "FALLBACK");

assertEquals("FALLBACK", recovered.join());
```

Ở đây nguồn thất bại nhưng future mới **hoàn thành thành công** vì callback trả fallback. Đây là tính năng hợp lệ nếu hợp đồng cho phép. Tuy nhiên, test chỉ kiểm tra không ném lỗi có thể bỏ qua việc ứng dụng sử dụng fallback trái quy định.

Với `handle((value,error) -> ...)`, callback được chạy ở cả nhánh thành công/thất bại. Nếu SUT chuyển lỗi thành một trạng thái kết quả như `OrderStatus.PENDING_RETRY`, nên dùng các test có dữ liệu kỳ vọng rõ ràng và kiểm tra rằng **không phát `OrderConfirmed`** khi chưa có reservation thành công.

### thenCompose khi bước tiếp theo cũng bất đồng bộ

Trong SUT chính, `ConfirmationPublisher.publish(...)` là `void` để bài tập tập trung vào future của gateway. Nếu publisher thật trả `CompletionStage<SendAck>`, hãy sử dụng một pipeline có thể chờ bước thứ hai:

```java
import java.util.concurrent.CompletionStage;

record SendAck(String brokerRecordId) {}

interface AsyncConfirmationPublisher {
    CompletionStage<SendAck> publish(OrderConfirmed event);
}

// Trích đoạn bên trong một method trả CompletionStage<SendAck>
// khi đã có source là CompletableFuture<Reservation>.
return source.thenCompose(reservation -> {
    OrderConfirmed event = new OrderConfirmed(
            orderId, reservation.reservationId(), Instant.now(clock));
    return asyncPublisher.publish(event);
});
```

Đây là **trích đoạn thiết kế thay thế**, không phải code có thể dán nguyên vào `OrderConfirmationService` ở mục 4 vì class đó dùng interface publisher `void`. `thenCompose` giúp nối stage phụ thuộc, tránh nested `CompletableFuture<CompletableFuture<T>>`. SUT khi ấy cần test riêng cho future của publisher ở ba trạng thái (success, failed, pending) nếu hợp đồng yêu cầu chờ ack.

Một `SendAck` chỉ có ý nghĩa đúng theo contract của adapter; nó có thể chứng minh broker đã xác nhận theo một cấp độ nhất định, **không tự chứng minh consumer đã xử lý**.

## 14. Test double cho code bất đồng bộ: chọn đúng loại

Trong unit test, **vai trò** test double quyết định lựa chọn, không phải tên thư viện:

| Đối tượng | Lựa chọn | Vì sao |
| --- | --- | --- |
| `ReservationGateway` có I/O | Mockito `@Mock` | Cô lập mạng/DB, stub trả future với trạng thái được kiểm soát. |
| `CompletableFuture<Reservation>` trả từ gateway | **Future thật** | Dùng ngữ nghĩa Java thật và hoàn tất có kiểm soát. |
| `ConfirmationPublisher` có I/O | Mockito `@Mock` | Kiểm tra event, không gửi message thật. |
| `Reservation`/`Confirmation`/`OrderConfirmed` | Record thật | So sánh theo giá trị, không cần mock DTO. |
| `Clock` | `Clock.fixed(...)` | Thời gian xác định, không cần mock static. |
| Executor nếu có `thenApplyAsync` | Manual/direct executor trong unit test | Điều khiển thời điểm task chạy, tránh sleep. |
| Gateway có state giả phức tạp | Fake in-memory chuyên biệt | Hợp lý nếu nhiều request cần logic trả kết quả dựa trên trạng thái. |
| Spy trên client network thật | **Tránh theo mặc định** | Spy có thể gọi method thật và tạo tác dụng phụ. |

Một `@Mock ReservationGateway` vừa đóng vai **stub** khi `thenReturn(pending)`, vừa đóng vai **mock/test spy** khi `verify(gateway).reserve(...)`. Không cần `Mockito.spy(gatewayReal)` để ghi nhận tương tác.

### Khi cần ArgumentCaptor?

Nếu SUT tự xây một request phức tạp rồi gọi gateway, `ArgumentCaptor<Request>` hữu ích để kiểm tra dữ liệu gửi đi. Trong ví dụ hiện tại, gateway nhận `String orderId` và `int quantity` nên `verify(gateway).reserve("ORD-3", 2)` ngắn và rõ hơn. Chỉ dùng captor khi hợp đồng có đối tượng cần kiểm tra nhiều trường hoặc quan hệ; không thêm công cụ mà không tăng giá trị assertion.

## 15. Các cạm bẫy làm test bị treo hoặc không ổn định

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Test đứng ở `result.join()` | Future chưa hoàn tất và không có ai hoàn tất nó. | Dùng `assertFalse(isDone())` trước completion; chủ động `complete(...)`. |
| SUT ném `NullPointerException` khi `thenApply` | Method gateway mock chưa stub trả `null` theo default answer. | Stub đúng invocation, kiểm tra matcher/đối số và không để future `null`. |
| `verify(publisher)` fail ngẫu nhiên | Callback chạy trên executor mà test chưa chờ đúng. | Chờ future kết quả hoặc dùng manual executor. |
| `verifyNoInteractions` pass quá sớm | Future còn pending; callback chưa chạy. | Kiểm tra lại sau completion phù hợp với contract. |
| Test chỉ có `completedFuture` nên bỏ lọt lỗi pending | Không kiểm tra trạng thái trung gian. | Thêm test future chưa hoàn tất, hoàn tất thành công/lỗi. |
| Dùng `thenThrow` thay `failedFuture` | Kiểm thử lỗi đồng bộ thay vì lỗi trả qua future. | Chọn hình thức failure đúng hợp đồng API. |
| `assertThrows(IllegalStateException, result::join)` fail | `join()` bọc lỗi trong `CompletionException`. | Assert wrapper và `getCause()`. |
| `cancel(true)` nhưng network vẫn hoạt động | Cancellation của `CompletableFuture` không bảo đảm interrupt I/O. | Thiết kế cancellation protocol riêng cho adapter nếu cần. |
| Test dùng timeout vài mili giây trên CI | Phụ thuộc scheduling/thời gian thực. | Điều khiển completion/scheduler, có time budget hợp lý ở integration test. |
| Stub tất cả trường hợp trong `@BeforeEach` | Nhiều stub không được dùng, strictness báo lỗi. | Stub từng ca test, không dùng `lenient()` đại trà. |
| Test gọi `reset(mock)` giữa lúc task đang chạy | Xóa invocation/stubbing khi callback còn hoạt động, race. | Hoàn tất/synchronize trước; tạo mock mới cho mỗi test. |
| Mock cả `CompletableFuture` và các method của nó | Không chạy semantics thật, dễ trả `null`. | Trả future thật từ mock collaborator. |
| Assert thread name hoặc số callback không thuộc nghiệp vụ | Ràng buộc chi tiết scheduler. | Assert kết quả, trạng thái và tác dụng phụ quan trọng. |

### Lưu ý về trạng thái mutable và đa luồng

Mockito có thể ghi nhận interaction từ những luồng khác nhau, nhưng việc **stub lại, reset hoặc clearInvocations trong khi các luồng vẫn đang gọi cùng mock** dễ tạo race và test không ổn định. Không nên chia sẻ static mock hoặc một `@Mock` mutable giữa nhiều test song song. Với callback được chạy trên thread khác, hãy chờ **tác vụ đã hoàn tất** trước khi đọc captor hoặc kiểm tra kết quả.

Nếu SUT dùng `CompletableFuture` để sửa một collection shared, test cần kiểm tra thread-safety của collection và điểm đồng bộ, không mặc định `ArrayList` an toàn chỉ vì đã dùng `CompletableFuture`.

## 16. Quy trình viết test với CompletableFuture

Một quy trình dễ lặp lại cho mỗi use case:

1. **Xác định ranh giới:** SUT thật là gì; collaborator nào trả future; collaborator nào tạo I/O cần mock?
2. **Viết hợp đồng trạng thái:** thành công, thất bại và pending thì SUT phải trả gì hoặc gọi/không gọi ai?
3. **Chọn future thật:** `completedFuture(value)`, `failedFuture(error)` hoặc `new CompletableFuture<>()`.
4. **Stub đúng invocation trên mock collaborator:** `when(gateway.reserve(...)).thenReturn(future)`; tránh stub dư.
5. **Chạy SUT thật:** nhận future kết quả thay vì đọc trực tiếp future do gateway mock trả.
6. **Nếu pending, assert trước completion:** `assertFalse(result.isDone())` và `verifyNoInteractions(publisher)` nếu chưa được phép publish.
7. **Chủ động hoàn tất:** `pending.complete(value)` hoặc `completeExceptionally(error)`; nếu có executor thủ công, chạy executor đúng lúc.
8. **Đọc kết quả sau completion:** `join()` cho thành công; `assertThrows(CompletionException.class, ...)` và kiểm tra nguyên nhân khi lỗi.
9. **Verify tương tác có ý nghĩa:** đối số gateway đúng, event phát đúng khi thành công, không phát khi thất bại; không kiểm tra helper không thuộc contract.
10. **Kiểm tra thêm integration test nếu cần:** thread thực, timeout thật, broker ack, cancellation I/O hoặc rủi ro mạng không được chứng minh bằng mock.

## 17. Bài tập tự kiểm tra

**Bài 1.** Một method `ReservationGateway.reserve(...)` trả `CompletableFuture<Reservation>`. Viết Mockito stubbing để trả reservation đã được chấp nhận ngay.

**Đáp án:**

```java
when(gateway.reserve("ORD-1", 2))
        .thenReturn(CompletableFuture.completedFuture(
                new Reservation("RES-1", true)));
```

**Bài 2.** Vì sao nên dùng `CompletableFuture.failedFuture(error)` thay vì `thenThrow(error)` nếu gateway báo lỗi **qua completion stage**?

**Đáp án:** `failedFuture` mô phỏng method trả future bình thường rồi future ở trạng thái lỗi. `thenThrow` mô phỏng method ném trực tiếp trước khi trả future, đi qua một nhánh điều khiển khác.

**Bài 3.** Cần kiểm tra một SUT không publish trước khi gateway xử lý xong. Nên tạo future thế nào?

**Gợi ý:** Tạo `CompletableFuture<Reservation> pending = new CompletableFuture<>()`, stub gateway trả `pending`, chạy SUT, khẳng định `result.isDone() == false` và không có interaction publisher; sau đó `pending.complete(...)` rồi assert kết quả/publish.

**Bài 4.** Gọi `result.join()` khi `result` đang pending sẽ thế nào?

**Đáp án:** Nó chặn thread cho đến khi result hoàn tất, có thể khiến test bị treo nếu không ai hoàn tất future. Để kiểm tra pending, dùng `assertFalse(result.isDone())`.

**Bài 5.** Một future hoàn tất với `IllegalStateException`. `join()` thường ném trực tiếp exception đó hay một wrapper?

**Đáp án:** Thông thường `CompletionException` chứa `IllegalStateException` ở `getCause()`. `get()` lại thường dùng `ExecutionException`.

**Bài 6.** Test dùng `thenApplyAsync(fn, executor)` và đã `pending.complete(value)`; có thể luôn `verify(publisher)` ngay không?

**Đáp án:** Không. Callback có thể mới được xếp lịch trên executor. Hãy chờ completion của stage kết quả hoặc dùng executor thủ công và tự chạy task.

**Bài 7.** Khi future gateway có `accepted=false` nhưng hoàn tất thành công, SUT ở ví dụ xử lý thế nào?

**Đáp án:** Callback `thenApply` ném `ReservationRejectedException`, khiến **dependent stage** thất bại và không gọi publisher. Cần test nhánh nghiệp vụ từ chối riêng với lỗi kết nối/gateway.

**Bài 8.** `cancel(true)` trên `CompletableFuture` có bảo đảm dừng thread network đang chạy không?

**Đáp án:** Không. Nó là thao tác hoàn tất/hủy future, không có bảo đảm ngắt network operation. Nếu cần hủy I/O thật, adapter phải có contract cancellation tương ứng.

**Bài 9.** Vì sao `verifyNoInteractions(publisher)` khi future vẫn pending chưa đủ để chứng minh không publish ở trạng thái thành công?

**Đáp án:** Vì callback có thể publish sau khi future hoàn tất. Cần test cả giai đoạn sau `complete(...)`, hoặc một kịch bản lỗi có completion xong mà publisher vẫn không được gọi.

**Bài 10.** Tại sao không mock `CompletableFuture.class` để stub `thenApply` và `join` từng method?

**Đáp án:** Future mock không có semantics completion tự nhiên; phương thức chưa stub có thể trả `null`. Dùng future Java thật cho kết quả và mock collaborator trả nó.

**Bài 11.** Nếu publisher ném lỗi khi callback chạy, future kết quả của SUT sẽ ra sao?

**Đáp án:** Với `thenApply` trong ví dụ, lỗi trong callback khiến dependent stage hoàn tất ngoại lệ. `join()` thường ném `CompletionException` chứa lỗi publisher, còn bản thân lời gọi `publish` vẫn được Mockito ghi nhận.

**Bài 12.** Một ca test muốn kiểm tra SUT **chờ broker ack thật** mới báo thành công. Chỉ dùng `@Mock AsyncPublisher` có đủ không?

**Đáp án:** Không. Mock chỉ kiểm tra SUT xử lý future mà publisher giả trả về. Cần adapter/broker integration test để xác minh contract acknowledgement trong hạ tầng thật.

## Ghi nhớ

**Để kiểm thử API trả `CompletableFuture`, hãy mock collaborator nhưng trả future thật từ test.** `completedFuture(value)` mô phỏng kết quả có ngay; `failedFuture(error)` mô phỏng completion lỗi; `new CompletableFuture<>()` cho phép giữ pending rồi tự `complete(...)` hoặc `completeExceptionally(...)`. Đừng `join()` khi chưa có bảo đảm hoàn tất; đừng dùng `Thread.sleep(...)` thay cho đồng bộ; phân biệt lỗi đồng bộ với `CompletionException` của stage. Chỉ `verify` các tương tác nghiệp vụ sau thời điểm completion phù hợp, và dùng executor điều khiển được nếu SUT thực sự lên lịch callback. Cách này giúp unit test Java/Mockito **xác định, dễ đọc và ít vỡ khi refactor**, đồng thời giữ rõ ranh giới giữa test bất đồng bộ của SUT và kiểm thử I/O hay hệ thống đa luồng thật.
