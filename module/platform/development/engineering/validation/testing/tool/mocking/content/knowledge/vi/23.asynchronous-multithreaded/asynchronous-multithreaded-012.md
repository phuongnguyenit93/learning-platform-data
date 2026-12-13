# Phân biệt unit test bất đồng bộ với kiểm thử điều kiện tranh chấp

Trong chương **Bất đồng bộ và đa luồng** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta học cách dùng test double và Mockito để cô lập phụ thuộc trong unit test Java: stubbing, argument matcher, `verify`, `ArgumentCaptor`; phân biệt mock, stub, fake, spy và chỉ kiểm chứng những tương tác có ý nghĩa. Khi SUT trả `CompletableFuture`, ta dễ có một test chạy rất ổn định bằng cách stub gateway trả future đang chờ rồi chủ động hoàn tất nó. Nhưng liệu test đó đã chứng minh chương trình **an toàn khi hai request chạy đồng thời** chưa?

**Chưa.** Điều khiển trạng thái của một future chứng minh logic phản ứng trước **trình tự hoàn tất**: chưa có kết quả thì không phát sự kiện; kết quả thành công mới tiếp tục; lỗi được lan truyền đúng. Một **race condition** xuất hiện khi kết quả nghiệp vụ phụ thuộc vào cách các thao tác trên nhiều luồng xen kẽ, ví dụ hai khách cùng nhìn thấy “còn một ghế” rồi đều giữ chỗ. Để kiểm tra điều kiện tranh chấp, ta phải quan sát hoặc ép được **sự chồng lấn của các thao tác trên trạng thái chia sẻ** và kiểm chứng bất biến chung, không chỉ trả hai future có giá trị đã stub.

> **Nguyên tắc:** unit test bất đồng bộ dùng mock/future để kiểm tra **điều phối và thời điểm hoàn tất**. Kiểm thử race condition cần kiểm tra **tính nguyên tử, thứ tự và tính nhất quán dưới các cách xen kẽ**. Một concurrency test vẫn có thể là unit-level nếu phạm vi nhỏ, nhưng bản chất bằng chứng của nó khác unit test chỉ mô phỏng completion.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **asynchronous**, **concurrent**, **parallel**, **race condition** và **data race**.
2. Viết JUnit 5/Mockito test dùng future thật do mock collaborator trả về để kiểm tra pending, success, failure và sự kiện.
3. Giải thích tại sao `CompletableFuture.completedFuture(...)` hoặc `thenReturn(...)` không tự tạo ra cạnh tranh trên shared state.
4. Dùng `CountDownLatch` và `Future.get(timeout, unit)` để tạo ranh giới bắt đầu/đọc trạng thái có kiểm soát, thay vì `Thread.sleep(...)`.
5. Nhận biết lỗi **check-then-act**: kiểm tra còn chỗ rồi trừ số lượng như hai thao tác rời rạc.
6. Dùng `AtomicInteger.compareAndSet` hoặc một thao tác repository atomic để thiết kế quy tắc “một ghế chỉ được giữ một lần”.
7. Hiểu giới hạn của một test chạy hai luồng: một lần pass không chứng minh không thể xảy ra race trong mọi lịch chạy hay mọi tiến trình/database.
8. Xác định loại test phù hợp: unit async, unit concurrency có interleaving được điều khiển, stress/JCStress, integration transaction và end-to-end.

## 2. Từ khóa: bất đồng bộ không đồng nghĩa có tranh chấp

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Bất đồng bộ (asynchronous)** | Người gọi có thể tiếp tục mà không chờ kết quả ngay; kết quả được biểu diễn bằng future/callback. | `gateway.reserve(...).thenApply(...)`. |
| **Đồng thời (concurrent)** | Nhiều tác vụ có khoảng thời gian thực thi chồng lấn về mặt logic, có thể xen kẽ. | Hai request đặt ghế cùng truy cập số ghế còn lại. |
| **Song song (parallel)** | Nhiều tác vụ thực sự chạy cùng lúc trên các tài nguyên xử lý. | Hai worker trên hai core. |
| **Race condition** | Kết quả đúng/sai phụ thuộc thứ tự hoặc cách xen kẽ các hoạt động. | Cả hai request đều được nhận khi chỉ còn một ghế. |
| **Data race (theo Java Memory Model)** | Hai truy cập xung đột tới dữ liệu chia sẻ không được sắp thứ tự bằng quan hệ *happens-before*, và ít nhất một truy cập là ghi. | Hai thread ghi/đọc field thường không có đồng bộ phù hợp. |
| **Atomic operation** | Thao tác phải có hiệu ứng như một hành động không thể chia nhỏ tại ranh giới quan sát được. | CAS cập nhật số ghế, hoặc câu lệnh SQL có điều kiện. |

Hai khái niệm cuối **không hoàn toàn giống nhau**. Một chuỗi `AtomicInteger.get()` rồi `decrementAndGet()` dùng các thao tác riêng lẻ có memory visibility đúng nhưng vẫn có **race ở mức nghiệp vụ** nếu hai thread đều đọc “còn ghế” trước khi giảm. Không có data race trên biến `AtomicInteger` không có nghĩa quy tắc check-then-act đã atomic.

Ngược lại, một ứng dụng chỉ có một luồng vẫn có thể thực hiện API bất đồng bộ: test tạo `CompletableFuture` chưa hoàn tất, rồi gọi `complete(...)` ngay trong test thread. Đây là cách rất hữu ích để kiểm thử thứ tự các bước, nhưng nó **không đặt hai thao tác cập nhật tồn kho vào cạnh tranh thực sự**.

### Hai loại bằng chứng nhìn từ cùng một use case

Giả sử khách đặt vé khi chỉ còn **1 ghế**:

- **Kiểm thử workflow bất đồng bộ:** Khi gateway chưa phản hồi thì không phát `SeatReserved`; khi trả `RESERVED` thì phát đúng sự kiện; khi thất bại thì không phát.
- **Kiểm thử cạnh tranh:** Khi hai khách đồng thời yêu cầu một ghế, **tối đa một** yêu cầu được chấp nhận; số ghế không âm; số event giữ chỗ thành công khớp số yêu cầu thật sự được chấp nhận.

Test thứ nhất có thể pass hoàn toàn trong một luồng, ngay cả khi tầng gateway thật có lỗi làm bán vượt số lượng. Test thứ hai cần giữ **một trạng thái chung** mà cả hai yêu cầu cùng truy cập.

## 3. Chọn ranh giới test: cái gì thật, cái gì mock?

```mermaid
flowchart TB
    S["SeatBookingService thật"] --> G["SeatGateway"]
    S --> E["SeatEvents"]
    U["Unit async test"] -. "Mockito stub trả CompletableFuture thật" .-> G
    U -. "verify(event) sau completion" .-> E
    C["Concurrency test"] -. "Gateway fake có shared state + AtomicInteger/CAS" .-> G
    C -. "Recording event sink thread-safe" .-> E
    C --> T["Hai worker thực, rào đồng bộ, bất biến cuối"]
```

Trong **unit async test**, mock `SeatGateway` giúp ta không phụ thuộc mạng/database; `SeatBookingService` vẫn chạy logic thật. Trong **concurrency test**, nếu mục tiêu là kiểm tra tính nguyên tử của tồn kho, ta phải chạy **implementation thật của cơ chế cạnh tranh** (hoặc một bản tối giản tương đương có điều kiện điều khiển được). Nếu cứ stub:

```java
when(seats.tryReserve("B-1"))
        .thenReturn(CompletableFuture.completedFuture(
                SeatDecision.RESERVED));
when(seats.tryReserve("B-2"))
        .thenReturn(CompletableFuture.completedFuture(
                SeatDecision.RESERVED));
```

thì **cả hai được chấp nhận vì chính test yêu cầu mock trả như vậy**. Nó không chứng minh gateway thật bán vượt chỗ; cũng không thể được dùng để chứng minh gateway thật an toàn. Mockito phù hợp để **cô lập gateway**, nhưng sự cô lập ấy đồng thời loại bỏ cơ chế shared state mà race có thể nằm ở đó.

## 4. Mã sản xuất Java 17: SUT có workflow bất đồng bộ

Ví dụ được thiết kế để có thể biên dịch trên Java 17. Các kiểu có thể đặt trong các file riêng cùng package. `SeatGateway` là cổng đặt chỗ bất đồng bộ, còn `SeatEvents` là cổng phát sự kiện.

```java
import java.util.concurrent.CompletableFuture;

enum SeatDecision {
    RESERVED, SOLD_OUT
}

record SeatReserved(String bookingId) {}

record BookingResult(String bookingId, SeatDecision decision) {}

interface SeatGateway {
    CompletableFuture<SeatDecision> tryReserve(String bookingId);
}

interface SeatEvents {
    void publish(SeatReserved event);
}

final class SeatBookingService {
    private final SeatGateway seats;
    private final SeatEvents events;

    SeatBookingService(SeatGateway seats, SeatEvents events) {
        this.seats = seats;
        this.events = events;
    }

    CompletableFuture<BookingResult> book(String bookingId) {
        if (bookingId == null || bookingId.isBlank()) {
            return CompletableFuture.failedFuture(
                    new IllegalArgumentException("Invalid booking ID"));
        }

        CompletableFuture<SeatDecision> response =
                seats.tryReserve(bookingId);

        return response.thenApply(decision -> {
            if (decision == SeatDecision.RESERVED) {
                events.publish(new SeatReserved(bookingId));
            }
            return new BookingResult(bookingId, decision);
        });
    }
}
```

**Hợp đồng của SUT**:

1. ID rỗng/trắng → trả future thất bại, không gọi gateway/publisher.
2. Gateway trả future đang chờ → kết quả SUT đang chờ, chưa publish.
3. Gateway trả `RESERVED` → kết quả tương ứng và phát đúng một sự kiện `SeatReserved`.
4. Gateway trả `SOLD_OUT` → trả từ chối, không phát sự kiện giữ chỗ.
5. Gateway future hoàn thành ngoại lệ → future SUT thất bại, không publish.
6. `SeatEvents.publish` ném lỗi đồng bộ trong callback → future kết quả thất bại.

Trong ví dụ này, `thenApply` **không có hậu tố `Async`**. Callback có thể thực thi ngay trong luồng gắn stage hoặc luồng hoàn tất source future; không nhất thiết tạo thêm thread. Cổng `SeatGateway` được giả định luôn trả **future khác `null`**, và khi hoàn tất bình thường trả một `SeatDecision` hợp lệ. Tính nguyên tử của việc lấy ghế **không nằm trong `SeatBookingService`**; nó là hợp đồng của gateway/adapter phía dưới.

## 5. Unit test bất đồng bộ với Mockito: kiểm tra completion và tương tác

Lớp test sau dùng JUnit Jupiter và `MockitoExtension`. Các future được trả từ mock `SeatGateway` là **đối tượng Java thật**, để Java tự chạy ngữ nghĩa completion và callback. Mỗi `@Test` có mock riêng; không chia sẻ state giữa các ca.

```java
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
class SeatBookingServiceTest {
    @Mock SeatGateway seats;
    @Mock SeatEvents events;

    private SeatBookingService sut;

    @BeforeEach
    void setUp() {
        sut = new SeatBookingService(seats, events);
    }

    @Test
    void completedSuccessPublishesCorrectEvent() {
        when(seats.tryReserve("B-1"))
                .thenReturn(CompletableFuture.completedFuture(
                        SeatDecision.RESERVED));

        BookingResult actual = sut.book("B-1").join();

        assertEquals(
                new BookingResult("B-1", SeatDecision.RESERVED),
                actual);
        verify(seats).tryReserve("B-1");
        verify(events).publish(new SeatReserved("B-1"));
    }

    @Test
    void pendingSourceDefersEventUntilCompletion() {
        CompletableFuture<SeatDecision> pending =
                new CompletableFuture<>();
        when(seats.tryReserve("B-2")).thenReturn(pending);

        CompletableFuture<BookingResult> result = sut.book("B-2");

        // Chưa có phản hồi: chưa có event.
        assertFalse(pending.isDone());
        assertFalse(result.isDone());
        verifyNoInteractions(events);

        // Chính test quyết định khi nào kết quả xuất hiện.
        assertTrue(pending.complete(SeatDecision.RESERVED));

        assertEquals(
                new BookingResult("B-2", SeatDecision.RESERVED),
                result.join());
        verify(events).publish(new SeatReserved("B-2"));
    }

    @Test
    void soldOutDoesNotPublishSeatReserved() {
        when(seats.tryReserve("B-3"))
                .thenReturn(CompletableFuture.completedFuture(
                        SeatDecision.SOLD_OUT));

        BookingResult actual = sut.book("B-3").join();

        assertEquals(
                new BookingResult("B-3", SeatDecision.SOLD_OUT),
                actual);
        verifyNoInteractions(events);
    }

    @Test
    void failedSourceCompletesWithoutPublishing() {
        IllegalStateException failure =
                new IllegalStateException("Inventory unavailable");
        when(seats.tryReserve("B-4"))
                .thenReturn(CompletableFuture.failedFuture(failure));

        CompletableFuture<BookingResult> result = sut.book("B-4");

        CompletionException error = assertThrows(
                CompletionException.class, result::join);
        assertSame(failure, error.getCause());
        verifyNoInteractions(events);
    }

    @Test
    void pendingSourceMayFailLater() {
        CompletableFuture<SeatDecision> pending =
                new CompletableFuture<>();
        when(seats.tryReserve("B-5")).thenReturn(pending);

        CompletableFuture<BookingResult> result = sut.book("B-5");
        assertFalse(result.isDone());
        verifyNoInteractions(events);

        IllegalStateException failure =
                new IllegalStateException("Gateway disconnected");
        assertTrue(pending.completeExceptionally(failure));

        CompletionException error = assertThrows(
                CompletionException.class, result::join);
        assertSame(failure, error.getCause());
        verifyNoInteractions(events);
    }

    @Test
    void publisherFailureFailsDependentFuture() {
        when(seats.tryReserve("B-6"))
                .thenReturn(CompletableFuture.completedFuture(
                        SeatDecision.RESERVED));

        IllegalStateException failure =
                new IllegalStateException("Cannot publish");
        doThrow(failure)
                .when(events).publish(new SeatReserved("B-6"));

        CompletionException error = assertThrows(
                CompletionException.class,
                () -> sut.book("B-6").join());

        assertSame(failure, error.getCause());
        verify(events).publish(new SeatReserved("B-6"));
    }

    @Test
    void invalidIdStopsBeforeAnyDependencyCall() {
        CompletableFuture<BookingResult> result = sut.book("  ");

        CompletionException error = assertThrows(
                CompletionException.class, result::join);
        assertTrue(error.getCause() instanceof IllegalArgumentException);
        verifyNoInteractions(seats, events);
    }
}
```

### Những phép thử này thật sự chứng minh gì?

| Trạng thái future nguồn | SUT được quan sát | Kết luận hợp lệ |
| --- | --- | --- |
| Hoàn thành `RESERVED` | Kết quả đúng, gọi publisher mock | Workflow chuyển trạng thái thành event đúng. |
| Đang chờ rồi `complete(RESERVED)` | Trước completion không publish, sau completion publish | SUT không phát sự kiện quá sớm trong kịch bản có kiểm soát. |
| Hoàn thành `SOLD_OUT` | Không publish | Không phát thông báo giữ chỗ cho trường hợp bị từ chối. |
| `failedFuture(error)` | Future kết quả thất bại | Lỗi dependency được lan truyền qua completion stage. |
| Pending rồi `completeExceptionally(error)` | Vẫn không publish | Logic xử lý được cả failure xuất hiện sau khi method trả về. |
| Publisher ném lỗi trong callback | Future kết quả thất bại | Tác dụng phụ đồng bộ lỗi không bị coi như thành công. |

**Không một phép thử nào phía trên chứng minh:** hai người đồng thời không thể lấy cùng một ghế. Vì `SeatGateway` đã bị mock, logic trừ số ghế/chặn overbooking không được chạy. Đó không phải thiếu sót của Mockito; đó là **giới hạn phạm vi** mà unit test đã cố ý lựa chọn.

`verifyNoInteractions(events)` khi future đang pending chỉ có nghĩa **chưa có lời gọi tại thời điểm assertion**. Nó không bảo đảm publisher không bao giờ được gọi: ở test `pendingSourceDefersEventUntilCompletion`, test chủ động hoàn tất future rồi mong đợi lời gọi xuất hiện.

## 6. Dùng pending future có phải đã “test đa luồng” chưa?

Chưa chắc. Xét đoạn then chốt:

```java
CompletableFuture<SeatDecision> pending = new CompletableFuture<>();
when(seats.tryReserve("B-2")).thenReturn(pending);

CompletableFuture<BookingResult> result = sut.book("B-2");
assertFalse(result.isDone());

pending.complete(SeatDecision.RESERVED);
assertEquals(SeatDecision.RESERVED, result.join().decision());
```

Với `thenApply` không async, khi `complete(...)` chạy trong **thread test**, callback của `SeatBookingService` có thể cũng chạy ngay trên thread đó. Ta vẫn kiểm tra được thứ tự **chưa hoàn tất → hoàn tất** một cách xác định, nhưng chưa có hai thread tranh cập nhật trạng thái chung.

Nếu code dùng `thenApplyAsync(..., executor)`, `complete(...)` có thể chỉ xếp việc; cần điều khiển hoặc chờ executor. **Asynchronous API** không tự tạo điều kiện tranh chấp nếu dữ liệu không chia sẻ hoặc không có hai hoạt động xen kẽ.

### Vì sao không dùng Thread.sleep?

```java
// Không nên viết:
sut.book("B-2");
// Thread.sleep(200);
// verify(events).publish(new SeatReserved("B-2"));
```

Thời gian 200 ms không phải tín hiệu “gateway đã xử lý” hay “worker đã xong”. Nó phụ thuộc tải máy và có thể làm test không ổn định. Với unit async, `pending.complete(...)` là tín hiệu rõ ràng. Với worker thật, hãy dùng `Future.get(timeout, unit)`, latch hoặc cơ chế hoàn tất khác phù hợp.

`Mockito.verify(mock, timeout(ms))` cũng chỉ đợi tương tác trong một giới hạn; nó không tạo quan hệ nghiệp vụ thay thế completion. Tránh coi một lần `verify(timeout(...))` pass là bằng chứng toàn bộ hệ thống không có race.

## 7. Một race ở mức nghiệp vụ: check-then-act khi chỉ còn một ghế

Giả sử mã tồn kho làm như sau:

```java
// PHẢN VÍ DỤ: hai hành động riêng lẻ không tạo giao dịch atomic.
if (remaining.get() > 0) {
    remaining.decrementAndGet();
    return true;
}
return false;
```

`remaining` là `AtomicInteger`. Cả `get()` và `decrementAndGet()` đều atomic **riêng lẻ**. Nhưng toàn bộ chuỗi “kiểm tra rồi giảm” **không atomic**. Hai thread có thể:

1. Thread A đọc `remaining = 1`, kết luận còn ghế.
2. Thread B cũng đọc `remaining = 1`, kết luận còn ghế.
3. Thread A giảm còn `0`, trả thành công.
4. Thread B giảm còn `-1`, cũng trả thành công.

```mermaid
sequenceDiagram
    participant A as Request A
    participant Stock as Shared remaining = 1
    participant B as Request B
    A->>Stock: get() → 1
    B->>Stock: get() → 1
    A->>Stock: decrementAndGet() → 0
    B->>Stock: decrementAndGet() → -1
    Note over A,B: Cả hai báo thành công dù chỉ có một ghế
```

Sự cố này là **race condition ở mức logic check-then-act**, dù các truy cập vào `AtomicInteger` được đồng bộ đúng theo Java Memory Model. `volatile int remaining` cũng **không** biến phép kiểm tra và phép giảm thành một thao tác nguyên tử.

Một test Mockito stub gateway trả `RESERVED` hai lần sẽ không phát hiện cơ chế này. Muốn tái hiện, cần một test cho phép **hai luồng cùng quan sát dữ liệu ban đầu** trước khi cập nhật.

## 8. Ép một lịch xen kẽ cụ thể bằng CountDownLatch

Để **minh họa lỗi** thay vì trông chờ CPU tình cờ sắp lịch đúng, ta tạo implementation tối giản của thuật toán không an toàn với một điểm dừng ngay sau khi đọc số ghế. `CountDownLatch` đợi đến khi **cả hai thread đã đọc** trước khi cho phép giảm số lượng.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

final class ForcedCheckThenActStock {
    private final AtomicInteger remaining = new AtomicInteger(1);
    private final CountDownLatch bothRead = new CountDownLatch(2);

    boolean take() throws InterruptedException {
        // Chụp kết quả kiểm tra trước khi thread nào được giảm.
        boolean sawAvailableSeat = remaining.get() > 0;

        bothRead.countDown();
        if (!bothRead.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "Both participants did not reach the read phase");
        }

        if (sawAvailableSeat) {
            remaining.decrementAndGet();
        }
        return sawAvailableSeat;
    }

    int remaining() {
        return remaining.get();
    }
}
```

Đây là **mô hình lỗi có điểm điều phối phục vụ thí nghiệm**, không phải class production được khuyên dùng. Latch bảo đảm cả hai lời gọi đã kiểm tra trạng thái dương trước khi một trong hai được trừ. Không dùng `Thread.sleep` để “thử cho hai thread chạy cùng lúc”.

Một test JUnit 5 tái hiện chính lịch sai ấy:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ForcedRaceDemonstrationTest {
    @Test
    void controlledInterleavingExposesOverselling() throws Exception {
        ForcedCheckThenActStock stock = new ForcedCheckThenActStock();
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<Boolean> first = pool.submit(stock::take);
            Future<Boolean> second = pool.submit(stock::take);

            // Kết quả SAi được kiểm tra để MINH HỌA lỗi thiết kế.
            assertTrue(first.get(10, TimeUnit.SECONDS));
            assertTrue(second.get(10, TimeUnit.SECONDS));
            assertEquals(-1, stock.remaining());
        } finally {
            pool.shutdownNow();
        }
    }
}
```

**Cảnh báo về mục tiêu của test:** test `controlledInterleavingExposesOverselling` chủ đích chứng minh **một implementation lỗi sẽ bán vượt số ghế**. Các assertion “cả hai thành công và còn `-1`” là bằng chứng về lỗi, **không phải tiêu chí nghiệm thu sản phẩm đúng**. Với một hệ thống đã sửa lỗi, yêu cầu thực tế cần bảo vệ là **tối đa một thành công và số ghế không âm**.

### Tại sao hai thread + latch mạnh hơn sleep?

- `newFixedThreadPool(2)` cấp hai worker để hai lời gọi có thể cùng tồn tại.
- `CountDownLatch(2)` xác nhận cả hai đã đi qua điểm đọc.
- `await(5, SECONDS)` là **giới hạn an toàn** chống treo khi không đủ worker, không phải điều kiện nghiệp vụ “chạy trong 5 giây”.
- `Future.get(10, SECONDS)` đợi từng công việc kết thúc và chuyển ngoại lệ từ worker cho test.
- `shutdownNow()` nằm trong `finally` để giải phóng executor kể cả khi assertion fail.

Đây là một test **có interleaving được ép**. Nó kiểm chứng đúng một đường đi nguy hiểm, không chứng minh mọi race có thể có trong production đều đã được phát hiện.

## 9. Sửa thiết kế: một thao tác thử giữ ghế có tính nguyên tử

Với trạng thái nằm **trong cùng một JVM**, có thể dùng vòng lặp `compareAndSet` (CAS):

```java
import java.util.concurrent.atomic.AtomicInteger;

final class AtomicSeatStock {
    private final AtomicInteger remaining;

    AtomicSeatStock(int initialSeats) {
        if (initialSeats < 0) {
            throw new IllegalArgumentException(
                    "Seat count must not be negative");
        }
        this.remaining = new AtomicInteger(initialSeats);
    }

    boolean take() {
        while (true) {
            int observed = remaining.get();

            if (observed <= 0) {
                return false;
            }

            // Chỉ thành công nếu chưa có ai đổi giá trị từ observed.
            if (remaining.compareAndSet(observed, observed - 1)) {
                return true;
            }

            // Có thread khác thắng cuộc; đọc lại rồi quyết định.
        }
    }

    int remaining() {
        return remaining.get();
    }
}
```

Đối với mỗi lần `take()` trả thành công, CAS là **điểm tuyến tính hóa** (*linearization point*): tại đó giá trị được thay đổi từ `observed` sang `observed - 1` một cách atomic. Nếu hai thread cùng đọc `1`, chỉ một CAS có thể đổi `1 → 0`; CAS còn lại thất bại, đọc lại `0` và trả `false`.

### Đưa cơ chế atomic vào cổng bất đồng bộ

`SeatBookingService` ở mục 4 không cần biết stock dùng CAS, lock hay database. Nó chỉ gọi `SeatGateway`:

```java
import java.util.concurrent.CompletableFuture;

final class AtomicSeatGateway implements SeatGateway {
    private final AtomicSeatStock stock;

    AtomicSeatGateway(AtomicSeatStock stock) {
        this.stock = stock;
    }

    @Override
    public CompletableFuture<SeatDecision> tryReserve(
            String bookingId) {
        SeatDecision decision = stock.take()
                ? SeatDecision.RESERVED
                : SeatDecision.SOLD_OUT;

        return CompletableFuture.completedFuture(decision);
    }
}
```

Đây là **fake/in-memory adapter** dùng cho kiểm thử cạnh tranh nội tiến trình. Nó **trả một future đã hoàn tất** nhưng vẫn có thể bị gọi đồng thời từ hai worker thật; như vậy hai thread sẽ cạnh tranh trên cùng `AtomicSeatStock`. Ta không cần mock `AtomicInteger` hay stub `compareAndSet`: muốn kiểm tra nguyên tử, phải cho **logic nguyên tử thật** chạy.

Vì `AtomicSeatGateway` hoàn tất ngay trên thread gọi, nó không thử mô phỏng độ trễ của một gateway mạng. Việc dùng future chỉ bảo đảm nó đúng chữ ký `SeatGateway`. Kiểm thử concurrency ở đây tập trung vào **giữ ghế**, không vào độ trễ truyền tải.

## 10. Kiểm thử hai yêu cầu thật sự cạnh tranh trên shared state

Khi hai thread cùng gọi service, test cần quan sát không chỉ kết quả từng future, mà cả **bất biến chung**. Publisher fake ghi nhận event bằng collection hỗ trợ truy cập đồng thời:

```java
import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;

final class RecordingSeatEvents implements SeatEvents {
    private final ConcurrentLinkedQueue<SeatReserved> events =
            new ConcurrentLinkedQueue<>();

    @Override
    public void publish(SeatReserved event) {
        events.add(event);
    }

    List<SeatReserved> recorded() {
        return List.copyOf(events);
    }
}
```

Test thực hiện hai lời gọi qua executor có hai worker. Latch `start` giúp thả hai tác vụ từ một điểm khởi đầu gần nhau; **không bảo đảm** hai CPU core chạy đúng cùng một nanosecond, nhưng loại bỏ việc test tuần tự gọi `book("B-1")` rồi `book("B-2")` trên cùng thread.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AtomicSeatBookingConcurrencyTest {
    @Test
    void atMostOneBookingWinsForOneAvailableSeat()
            throws Exception {
        AtomicSeatStock stock = new AtomicSeatStock(1);
        SeatGateway seats = new AtomicSeatGateway(stock);
        RecordingSeatEvents events = new RecordingSeatEvents();
        SeatBookingService sut = new SeatBookingService(seats, events);

        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<BookingResult> first = pool.submit(() -> {
                start.await();
                return sut.book("B-101").join();
            });

            Future<BookingResult> second = pool.submit(() -> {
                start.await();
                return sut.book("B-102").join();
            });

            start.countDown();

            BookingResult left = first.get(10, TimeUnit.SECONDS);
            BookingResult right = second.get(10, TimeUnit.SECONDS);

            int successCount =
                    (left.decision() == SeatDecision.RESERVED ? 1 : 0)
                    + (right.decision() == SeatDecision.RESERVED ? 1 : 0);

            assertEquals(1, successCount);
            assertEquals(0, stock.remaining());

            // Chỉ booking thắng mới tạo event.
            assertEquals(1, events.recorded().size());

            BookingResult winner =
                    left.decision() == SeatDecision.RESERVED
                    ? left : right;

            assertEquals(
                    new SeatReserved(winner.bookingId()),
                    events.recorded().get(0));
        } finally {
            // Nếu lỗi xảy ra trước khi đếm xuống, mở chốt để
            // tránh bỏ mặc hai worker đang chờ.
            start.countDown();
            pool.shutdownNow();
        }
    }
}
```

**Điều test này có giá trị hơn hai unit test stub `RESERVED`:**

- Hai lời gọi `book(...)` thực sự chạy trong **hai worker**; cùng truy cập **một** `AtomicSeatStock`.
- Quy tắc còn một ghế được thực thi bởi CAS **thật**, không bị Mockito thay bằng phản hồi cố định.
- Test kiểm tra bất biến: **một request thành công**, **còn 0 ghế**, **đúng một sự kiện** với ID của request thắng.
- `Future.get(timeout, unit)` chỉ trả về khi công việc tương ứng kết thúc hoặc ném ngoại lệ/timeout, nên test không đọc kết quả giữa lúc worker còn chạy.

**Giới hạn:** một lần test pass không phải chứng minh hình thức về mọi lịch xen kẽ. Trong trường hợp này, tính nguyên tử chủ yếu đến từ **thiết kế CAS**; test là một bằng chứng thực nghiệm cho hợp đồng cụ thể. Nếu hai request đến từ **hai JVM/instance khác nhau**, một `AtomicInteger` trong một JVM không còn là nguồn sự thật chung.

### Tại sao dùng fake ghi nhận thay Mockito @Mock ở test cạnh tranh?

Một Mockito mock có thể ghi nhận lời gọi từ nhiều thread trong một số tình huống, nhưng ta không nên đồng thời **stub lại, reset, clearInvocations hoặc verify** cùng mock khi các task vẫn đang hoạt động. Fake `RecordingSeatEvents` với `ConcurrentLinkedQueue` giúp test quan sát sự kiện sau khi cả hai future hoàn tất, tránh các hoạt động cấu hình mock giữa chừng.

Nó vẫn **không mô phỏng broker thật**, cũng không chứng minh event downstream được nhận. Nếu cần kiểm tra broker delivery/ack, phải kiểm thử adapter và broker phù hợp ở tầng tích hợp.

## 11. Happens-before: tại sao đợi đúng tín hiệu quan trọng?

Java Memory Model định nghĩa quan hệ *happens-before* để giải thích khi nào hiệu ứng của luồng này **được phép quan sát nhất quán** từ luồng khác. Trong các test ví dụ:

| Cơ chế | Ý nghĩa đối với test |
| --- | --- |
| `CountDownLatch.countDown()` và `await()` thành công | Những hành động trước `countDown()` có quan hệ happens-before với hành động sau `await()` tương ứng. |
| `ExecutorService.submit(...)` và `Future.get()` | Những hành động trong tác vụ xảy ra trước khi kết quả được quan sát qua `get()` thành công theo bảo đảm memory consistency của `Future`. |
| `AtomicInteger.get()/compareAndSet(...)` | Cung cấp semantics truy cập atomic/visibility phù hợp cho **mỗi thao tác**; CAS có thể kết hợp kiểm tra và cập nhật một giá trị. |
| `ConcurrentLinkedQueue` | Cho phép nhiều thread thêm/đọc theo contract concurrency của collection; phù hợp fake ghi event sau khi task hoàn tất. |
| `CompletableFuture.complete(...)` và stage phụ thuộc | Định nghĩa thời điểm kết quả/stage được hoàn tất và cách callback được kích hoạt; `join()` trên stage kết quả giúp test quan sát sau khi stage đó hoàn tất. |

**Happens-before không đồng nghĩa “đúng nghiệp vụ”.** Với `ForcedCheckThenActStock`, latch giúp test chắc chắn hai thread đều đọc giá trị cũ; chính vì vậy nó tái hiện lỗi overbooking. Đồng bộ đúng lúc quan sát không tự sửa thuật toán check-then-act.

### Visibility khác atomicity

Ví dụ:

```java
volatile int remaining = 1;

// Vẫn không an toàn nếu hai thread cùng làm:
if (remaining > 0) {
    remaining--;  // read-modify-write không atomic
}
```

`volatile` giúp bảo đảm visibility và thứ tự nhất định của các truy cập, nhưng `remaining--` gồm đọc, tính toán và ghi, không phải một thao tác atomic. Với biến đếm đơn trong một JVM, `AtomicInteger` hoặc `synchronized` có thể giải quyết. Với dữ liệu nghiệp vụ trong database, cần thao tác atomic ở **database** hoặc một cơ chế transaction/locking phù hợp.

## 12. Một concurrency test có thể là unit test không?

**Có.** Ranh giới phân loại test và loại lỗi muốn tìm không trùng nhau hoàn toàn:

- `SeatBookingServiceTest` với Mockito và pending `CompletableFuture` là **unit test logic bất đồng bộ**: không có đa luồng thật, không có shared inventory.
- `ForcedRaceDemonstrationTest` là thí nghiệm **unit-level với hai luồng thật**: mô hình lỗi nhỏ và một lịch xen kẽ bị điều phối để thấy check-then-act không atomic.
- `AtomicSeatBookingConcurrencyTest` cũng có thể được coi là **unit/in-memory integration nhỏ**: nhiều component thật nhỏ phối hợp trên cùng state, không dùng mạng/DB.
- **Repository integration test** mới kiểm tra tính nguyên tử của SQL, lock, optimistic version và transaction khi nhiều connection cùng đặt ghế.
- **End-to-end test** cần khi muốn chứng minh API qua nhiều ứng dụng/broker/DB vẫn không oversell và các event downstream phản ánh đúng kết quả.

Nói cách khác, điểm phân biệt quan trọng không phải “hễ có hai thread là integration test”, mà là **đối tượng nào được giữ thật và bất biến nào được quan sát**.

### Test với executor thủ công dùng để làm gì?

Nếu SUT dùng `thenApplyAsync(fn, executor)`, một `ManualExecutor` có thể giữ các `Runnable` trong queue, rồi test quyết định lúc nào chạy. Cách đó rất tốt để chứng minh “callback chưa chạy trước khi executor được kích hoạt”. Nhưng nếu các runnable được chạy **lần lượt trên thread test**, nó vẫn không phát hiện tranh chấp vì không có sự xen kẽ đồng thời thực sự.

Có thể dùng manual executor để **ép thứ tự logic**, còn với race condition trên shared memory cần một interleaving thực tế/được điều phối hoặc kiểm chứng tính nguyên tử của chính primitive được dùng.

## 13. Ranh giới với database: CAS trong một JVM chưa đủ

Trong dịch vụ nhiều instance, hai request có thể đi qua hai process và hai database connection. Cả hai có thể có một `AtomicInteger(1)` riêng nhưng số ghế toàn hệ thống chỉ có **một**. Khi đó phải dùng một **nguồn sự thật chung** và một thao tác có tính nguyên tử ở tầng dữ liệu.

Ví dụ ý tưởng SQL:

```sql
UPDATE seat_inventory
SET remaining = remaining - 1
WHERE seat_id = :seat_id
  AND remaining > 0;
```

Khi adapter thực thi, **số hàng bị ảnh hưởng** có thể giúp xác định yêu cầu thắng/thua theo hợp đồng của database. Nhưng cần kiểm tra thêm cách transaction commit, row locking/isolation và các ràng buộc dữ liệu của hệ thống thực tế. Unit test chỉ mock repository trả “1 row updated” chưa chứng minh hai connection thật không cùng vượt giới hạn.

Các cách bảo đảm tùy mô hình:

- Conditional update/row lock ở database.
- Optimistic locking/version và retry có giới hạn.
- Unique constraint/idempotency key cho thao tác không được lặp.
- Serialized command processing hoặc queue theo aggregate key.
- Phân tán lock khi thật sự cần, với hiểu biết về lease, timeout và fencing.

Đây là **lựa chọn thiết kế hệ thống**, không phải một checklist nhất định phải áp dụng đồng thời. Một phương án có thể đúng với một database và hợp đồng nhưng chưa đủ khi có nhiều dịch vụ hay cơ chế retry khác.

### Integration test nên kiểm chứng gì?

Ví dụ một test với DB thật có thể mở **hai transaction/connection độc lập**, điều phối cả hai cùng thử đặt ghế và assert sau khi chúng hoàn tất:

- Tổng số booking thành công không vượt số ghế ban đầu.
- Số ghế tồn kho không âm.
- Không có hai hàng reservation cùng chiếm một seat định danh nếu hợp đồng cấm.
- Thao tác thất bại không phát sự kiện thành công.
- Retry cùng idempotency key không nhân đôi side effect.

Một mock `Repository` trả về phản hồi được cấu hình sẵn không tạo ra bằng chứng cho transaction isolation hoặc commit thực; hãy phân biệt rõ tầng test trong báo cáo.

## 14. Stress test, thử nhiều lịch chạy và giới hạn của chúng

Một test điều phối bằng latch có thể chứng minh **một lịch lỗi cụ thể**. Với những race khó tái hiện, thường cần thêm:

| Kỹ thuật | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| **Deterministic interleaving** bằng latch/barrier/fake có điểm chặn | Tái hiện một lịch nguy hiểm rõ ràng, dễ chẩn đoán | Chỉ kiểm tra các điểm xen kẽ đã chọn. |
| **Stress test** chạy nhiều worker/nhiều vòng | Tăng khả năng gặp lỗi timing và contention | Dù pass hàng nghìn lần vẫn không chứng minh không tồn tại race. |
| **JCStress / litmus test Java Memory Model** | Phù hợp nghiên cứu outcome của thao tác concurrent, visibility và ordering | Cần môi trường/thư viện chuyên biệt, không thay contract test nghiệp vụ. |
| **Integration test có DB/broker thật** | Kiểm tra lock, transaction, serialization và delivery | Chậm hơn, cần fixture/cleanup và quản lý timeout. |
| **Code review, invariant và chứng minh tính nguyên tử** | Giải thích vì sao thuật toán bảo vệ đúng | Vẫn cần test để phát hiện lỗi wiring hoặc implementation. |

**Đừng viết stress test chỉ dựa vào “chạy 10.000 lần mà không lỗi nên chắc chắn an toàn”.** Các lịch chạy hiếm vẫn có thể không xuất hiện. Cũng không nên khiến bộ unit test thông thường cực kỳ chậm bằng cách tạo hàng nghìn thread không quản lý được. Thay vào đó, chia rõ bộ test nhanh, bộ race có điều phối, và bộ stress/integration chạy ở môi trường phù hợp.

### Tách thời gian chờ an toàn khỏi điều kiện nghiệp vụ

Một `Future.get(10, TimeUnit.SECONDS)` trong test concurrency chỉ nhằm **chặn việc treo vô hạn**. Nó không chứng minh yêu cầu “hệ thống phải xử lý dưới 10 giây” với độ chính xác cao. Nếu kiểm thử performance/latency là mục tiêu, cần phương pháp đo và môi trường ổn định hơn.

Khi worker bị treo, `shutdownNow()` gửi yêu cầu ngắt; nó không bảo đảm mọi I/O hay vòng lặp không hỗ trợ interrupt lập tức dừng. Thiết kế các runnable trong test để phản hồi interruption/latch release, đóng executor/future trong `finally`, và dùng phạm vi thời gian có giới hạn.

## 15. Mockito trong các test thực sự chạy nhiều luồng

Mockito hữu ích với unit async, nhưng khi có worker thread thật cần thêm kỷ luật:

1. **Stub trước khi submit task.** Không thay đổi cấu hình `when(...)` hoặc `doReturn(...)` trong lúc worker đang sử dụng cùng mock.
2. **Không `reset`/`clearInvocations` khi tác vụ còn chạy.** Xóa lịch sử lúc này có thể làm test bỏ lọt tương tác hoặc tạo race trong chính fixture.
3. **Verify sau khi có tín hiệu hoàn tất.** `Future.get(...)`, `CompletableFuture.join()` trên stage cuối, latch hoặc cơ chế tương đương phải phản ánh đúng điểm nghiệp vụ mà bạn cần kiểm tra.
4. **Không lạm dụng `verifyNoInteractions` quá sớm.** Một mock chưa được gọi tại thời điểm kiểm tra không có nghĩa sẽ không được gọi sau khi callback được scheduling.
5. **Đừng dùng `MockedStatic` mở trên thread test rồi kỳ vọng tự áp dụng trên worker.** Phạm vi static mock của Mockito được quản lý theo luồng.
6. **Dùng fake thread-safe khi cần quan sát trạng thái tổng thể.** `ConcurrentLinkedQueue`/`AtomicInteger` có thể phù hợp hơn một loạt captor và reset trong test đa luồng.

Mockito ghi nhận tương tác có thể hữu ích khi các lời gọi xảy ra ở worker, nhưng Mockito **không biến shared state của SUT thành thread-safe**. Việc test thành công khi chỉ mock repository cũng không bảo đảm repository thật sẽ xử lý hai request atomically.

### Khi nào dùng ArgumentCaptor?

Nếu SUT tự tạo một command rồi gọi mock gateway, `ArgumentCaptor<Command>` giúp kiểm tra dữ liệu đã truyền. Trong ví dụ, gateway chỉ nhận `String bookingId` nên `verify(seats).tryReserve("B-1")` rõ hơn. Với concurrency test có nhiều sự kiện, một fake ghi nhận thread-safe thường làm bất biến “đúng một event” dễ biểu đạt hơn; captor không phải cơ chế đồng bộ và không tự snapshot object mutable.

## 16. Những kiểm tra sai dễ tạo kết luận quá mức

| Điều test đang làm | Sai lầm trong kết luận | Sửa bằng cách |
| --- | --- | --- |
| Stub hai `completedFuture(RESERVED)` | “Gateway bán vượt chỗ.” | Stub là dữ liệu do test đặt; chạy logic inventory chung thật. |
| Test một future pending rồi `complete` | “Đã kiểm tra tranh chấp hai thread.” | Chỉ kiểm tra thời điểm callback; cần overlapping operations trên shared state. |
| Chạy hai worker cùng đọc `AtomicInteger` | “Có AtomicInteger thì không thể oversell.” | Kiểm tra tính atomic **toàn bộ check-then-act**; dùng CAS. |
| Dùng `Thread.sleep(100)` | “Hai request chắc chắn đã chồng lấn.” | Dùng latch/barrier để tạo điểm đồng bộ. |
| `verifyNoInteractions(events)` trước completion | “Sự kiện không bao giờ được gửi.” | Kiểm tra sau trạng thái kết thúc theo hợp đồng. |
| `Future.get(...)` xong rồi đếm tất cả event | “Consumer bên ngoài đã nhận.” | Fake chỉ ghi event trong test; cần broker/consumer integration. |
| Hai thread chạy một lần, test pass | “Không còn race nào trong hệ thống.” | Thêm invariant, lịch ép, stress và review/kiểm thử tầng dữ liệu. |
| Dùng `volatile` cho biến tồn kho | “Phép `remaining--` đã atomic.” | Dùng CAS, lock hoặc cập nhật có điều kiện ở database. |
| Reset mock khi các worker chưa kết thúc | “Làm sạch để test độc lập.” | Tạo mock cho từng test; chờ hoàn tất trước khi verify/cleanup. |
| Dùng một `AtomicInteger` ở từng instance server | “An toàn trên hệ phân tán.” | Đặt bất biến tại nguồn dữ liệu dùng chung, thường DB. |

## 17. Quy trình xác định cần test nào

Trước khi viết test, hãy hỏi:

1. **Hợp đồng nào đang bị nghi ngờ?** Callback đúng lúc, phản hồi lỗi, hay không được bán quá một ghế?
2. **Có shared state thật không?** Nếu mọi collaborator đều mock trả cố định, test không chạy cơ chế tranh chấp đó.
3. **Đang muốn kiểm tra trạng thái future hay tính atomic của một thao tác?** Với future, dùng pending/completion do test điều khiển; với atomicity, kiểm tra implementation đồng bộ hóa.
4. **Có thể ép lịch nguy hiểm không?** Đặt latch ở đúng điểm read/check trước write/act trong test seam hoặc fake minh họa.
5. **Có bao nhiêu worker/transaction cùng truy cập?** Nếu cần hai bên, bảo đảm chúng thực sự chia sẻ nguồn dữ liệu và có thể xen kẽ.
6. **Đã có deadline chống treo và cleanup chưa?** Dùng `get(timeout, unit)` và `finally` đóng executor.
7. **Bất biến cuối là gì?** Số đơn thành công ≤ capacity, tồn kho không âm, event không được nhân đôi.
8. **Cơ chế bảo vệ được đặt ở đúng tầng chưa?** CAS nội JVM không thay thế conditional update trong DB nhiều instance.
9. **Có đang verify quá nhiều chi tiết không?** Ưu tiên kết quả và tác dụng phụ nghiệp vụ thay cho số lần gọi helper.
10. **Kết luận test có đúng phạm vi không?** Unit async không nói thay integration test, và một concurrency test pass không chứng minh mọi interleaving đã an toàn.

## 18. Bài tập tự kiểm tra

**Bài 1.** Một unit test stub gateway trả `new CompletableFuture<>()`, gọi SUT, assert future chưa hoàn tất, rồi gọi `complete(RESERVED)` và verify publish. Test đã chứng minh điều gì?

**Đáp án:** Chứng minh SUT xử lý trạng thái pending và chỉ publish sau khi nhận quyết định thành công trong kịch bản có kiểm soát. Không chứng minh có hai request cùng tranh một ghế.

**Bài 2.** Vì sao `AtomicInteger.get()` kết hợp `decrementAndGet()` vẫn có thể bán vượt chỗ?

**Đáp án:** Hai thao tác riêng lẻ không làm nguyên tử toàn bộ bước “nếu còn ghế thì giảm”. Hai thread có thể cùng đọc `1` trước khi bất kỳ thread nào giảm.

**Bài 3.** Test đặt hai `CountDownLatch` để ép cả hai thread đọc trước khi ghi rồi thấy số ghế `-1`. Nó có phải chứng minh mọi lịch chạy đều lỗi không?

**Đáp án:** Không. Nó tái hiện **một lịch xen kẽ cụ thể** làm lộ lỗi. Đây là bằng chứng rất hữu ích để sửa thuật toán, nhưng không phải liệt kê toàn bộ interleaving.

**Bài 4.** Với một ghế và hai request, ba bất biến nào nên kiểm tra ở concurrency test?

**Gợi ý:** Đúng một booking `RESERVED`, số ghế còn lại bằng `0`, chỉ có **một** `SeatReserved` tương ứng với booking được chấp nhận.

**Bài 5.** `CountDownLatch.await()` và `Future.get()` giải quyết vấn đề gì? Chúng có sửa algorithm check-then-act không?

**Đáp án:** Chúng giúp đồng bộ và quan sát các pha/việc hoàn tất một cách xác định. Chúng **không tự làm bước kiểm tra và cập nhật tồn kho trở nên atomic**.

**Bài 6.** `volatile int remaining` có khiến `remaining--` an toàn khi hai thread đồng thời trừ không?

**Đáp án:** Không. `volatile` giúp visibility và ordering nhất định; thao tác giảm gồm nhiều bước. Cần `AtomicInteger` CAS, lock hoặc thao tác atomic phù hợp.

**Bài 7.** Nếu unit test `SeatBookingService` dùng `@Mock SeatGateway` và mọi case đều pass, có thể kết luận hai instance service ở hai JVM không oversell không?

**Đáp án:** Không. Unit test đã loại bỏ implementation gateway/DB, còn CAS trong mỗi JVM riêng lẻ không bảo vệ số ghế ở DB chung. Cần kiểm thử transaction/conditional update thật.

**Bài 8.** Khi nào dùng `ManualExecutor` là phù hợp, và khi nào chưa đủ?

**Đáp án:** Phù hợp khi muốn kiểm tra callback chỉ chạy sau khi test cho executor thực thi task. Nếu mọi task chạy tuần tự trên test thread, nó không đủ để kiểm tra tranh chấp shared memory do nhiều thread thực hiện.

**Bài 9.** Tại sao không nên `reset(mock)` khi hai worker vẫn đang chạy?

**Đáp án:** Mock có thể bị xóa stubbing/history trong lúc callback đang gọi, tạo lỗi và verification không đáng tin. Stub trước khi submit, chờ hoàn tất, rồi mới kiểm tra và cleanup.

**Bài 10.** Một concurrency test pass 10.000 lần có đủ chứng minh hệ thống không bao giờ có race không?

**Đáp án:** Không. Các lịch hiếm có thể không xuất hiện. Cần review invariant/atomicity, test ép lịch và integration test đúng tầng; stress chỉ bổ sung bằng chứng.

**Bài 11.** Một unit test kiểm tra `verify(events).publish(new SeatReserved("B-1"))` sau future thành công. Có chứng minh broker/consumer nhận event chưa?

**Đáp án:** Chưa. Nó chỉ quan sát lời gọi của SUT vào mock publisher. Muốn kiểm tra delivery/processing cần test adapter/broker/consumer phù hợp.

**Bài 12.** Nếu lỗi nằm trong SQL cập nhật `remaining` của DB, nên dùng Mockito mock repository để chứng minh lỗi đã được sửa không?

**Đáp án:** Không đủ. Mock repository chỉ trả giá trị đã stub. Cần chạy cập nhật với database/transaction thật và hai connection có khả năng cạnh tranh; đồng thời test ranh giới service riêng cho nhánh thành công/thất bại.

## Ghi nhớ

**Unit test bất đồng bộ và kiểm thử race condition trả lời hai câu hỏi khác nhau.** Mockito trả `CompletableFuture` thật cho phép kiểm tra SUT **chờ, hoàn tất, lan truyền lỗi và phát/không phát sự kiện** đúng; nó không tự chứng minh các cập nhật shared state là nguyên tử. Để kiểm tra race, hãy tạo **cạnh tranh thực hoặc lịch xen kẽ được điều phối**, dùng latch/future để đồng bộ, kiểm tra **bất biến tổng thể**, và giữ cơ chế bảo vệ thật như CAS, lock hoặc database conditional update. Một test chạy hai luồng có thể vẫn ở quy mô unit, nhưng **một lần pass không phải chứng minh mọi interleaving an toàn**. Hãy kết hợp test có phạm vi rõ ràng, tránh sleep và verification quá chi tiết để bảo vệ đúng hợp đồng nghiệp vụ khi code được refactor.
