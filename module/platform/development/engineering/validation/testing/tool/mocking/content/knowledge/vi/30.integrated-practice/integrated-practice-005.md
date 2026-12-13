# Kiểm thử chính sách thử lại bằng chuỗi kết quả có kiểm soát

Trong chương **Thực hành tổng hợp** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta kết hợp kỹ thuật test double và Mockito để kiểm tra một quy tắc thường gặp ở ứng dụng Java: **thử lại (retry)** khi một phụ thuộc bên ngoài gặp lỗi tạm thời. Bài học sử dụng stubbing theo **chuỗi kết quả được kiểm soát**, argument matcher, `verify(times(n))`, `InOrder`, một số tình huống `ArgumentCaptor` và fake ghi nhận backoff. Ta cũng tiếp tục phân biệt **mock, stub, fake, spy**, chú trọng tương tác nghiệp vụ thay vì xác minh mọi chi tiết triển khai.

Ví dụ: dịch vụ hỏi giá từ catalog. Gateway có thể báo lỗi tạm thời ở lần đầu, rồi thành công ở lần sau. Một chính sách đúng phải **thử lại đúng loại lỗi**, **không vượt số lần quy định**, **chờ đúng khoảng backoff giữa hai lần gọi**, **không chờ sau lần cuối**, và **không thử lại lỗi vĩnh viễn**. Để kiểm chứng tất cả những điều ấy, test không cần mạng thật và cũng **không nên gọi `Thread.sleep`**. Mockito cho phép viết:

```java
when(gateway.fetchPrice("SKU-BAG"))
        .thenThrow(new TemporaryCatalogException("503"))
        .thenReturn(125_000L);
```

Lời gọi gateway thứ nhất ném ngoại lệ, lời gọi thứ hai trả 125.000 VND. Đây là **một kịch bản được điều khiển bởi test**, không phải “lỗi ngẫu nhiên”. Sau khi chạy **SUT thật**, test kiểm tra kết quả, số lần gọi gateway và khoảng chờ mà SUT yêu cầu.

> **Nguyên tắc:** thử lại một thao tác **chỉ khi thao tác đó an toàn để thử lại**, trong giới hạn rõ ràng và với tín hiệu lỗi có thể phân loại. Test phải chứng minh **điều kiện dừng và tác dụng phụ**, không chỉ chứng minh cuối cùng có nhận được giá trị.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **attempt đầu tiên**, **số lần retry**, **maxAttempts** và điều kiện dừng; tránh lỗi lệch một lần (*off-by-one*).
2. Stub một method Mockito trả **chuỗi thành công/thất bại**, ví dụ `thenThrow(...).thenReturn(...)` và `thenThrow(first, second, third)`.
3. Dùng Java 17/JUnit 5/Mockito để kiểm thử **thành công ngay**, **thất bại tạm thời rồi thành công**, **hết lượt thử**, **lỗi vĩnh viễn**, **kết quả không hợp lệ**, **input sai** và **interruption**.
4. Xác minh `times(n)` trên gateway, khoảng backoff trên một cổng chờ được tiêm, và thứ tự bằng `InOrder` khi thứ tự thuộc chính sách retry.
5. Dùng `ArgumentCaptor` hoặc recording fake để quan sát **những khoảng chờ** mà không cần đo thời gian thực.
6. Hiểu giới hạn của `thenReturn(a, b, ...)`: stub có thể lặp lại phản hồi cuối nếu SUT gọi thêm, vì vậy **vẫn cần verify số lần gọi**.
7. Dùng `thenAnswer` hoặc scripted fake nếu muốn script có số bước cố định và fail ngay khi SUT gọi quá số bước.
8. Giữ strict stubbing có ý nghĩa, tránh stub thừa ở `@BeforeEach` và không dùng `lenient` để che nhánh không đi qua.
9. Đánh giá tác động của timeout, cancellation, jitter, idempotency và việc thử lại đối với những thao tác có side effect như thanh toán hoặc gửi email.

## 2. Bắt đầu từ hợp đồng: lỗi nào được thử lại?

Một chính sách retry không thể được định nghĩa chỉ bằng “nếu lỗi thì chạy lại”. Ta cần mô tả:

| Quy tắc | Trong ví dụ của bài | Lý do |
| --- | --- | --- |
| **Thao tác** | Đọc giá qua `PriceGateway.fetchPrice(sku)` | Đây là thao tác đọc, phù hợp để minh họa retry hơn so với charge tiền. |
| **Lỗi thử lại được** | `TemporaryCatalogException` | Tượng trưng lỗi 503/timeout tạm thời được adapter phân loại. |
| **Lỗi không được thử lại** | `UnknownSkuException` và các lỗi runtime khác | Dữ liệu không tồn tại hoặc lỗi logic không tự hết sau một lần chờ. |
| **Giới hạn** | `maxAttempts = 3` | Bao gồm **lần gọi đầu** và tối đa **hai retry**. |
| **Backoff** | 100 ms sau lỗi lần 1, 200 ms sau lỗi lần 2 | Linear backoff được tiêm/ghi nhận; không ngủ thật trong unit test. |
| **Thành công** | Giá lớn hơn 0, trả `PriceQuote` kèm số attempts | Có kết quả hợp lệ thì dừng ngay. |
| **Hết lượt** | Ném `PriceLookupExhaustedException`, giữ cause cuối cùng | Để tầng gọi biết tình trạng và chẩn đoán. |
| **Bị ngắt khi chờ** | Giữ interrupt flag và ném `RetryInterruptedException` | Không được âm thầm tiếp tục retry sau yêu cầu ngắt. |
| **Input sai** | SKU null/trắng → fail fast | Không dùng retry để chữa validation. |

Đây là **chính sách giả định để học**, không phải khuyến nghị cố định 3 lần/100 ms cho mọi hệ thống. Production có thể dùng exponential backoff, jitter, deadline, rate limit và circuit breaker tùy yêu cầu.

### “Ba lần thử” có nghĩa gì?

Với `maxAttempts = 3`:

```text
Attempt 1: gateway.fetchPrice("SKU-BAG")
  nếu lỗi tạm thời → yêu cầu chờ 100 ms
Attempt 2: gateway.fetchPrice("SKU-BAG")
  nếu lỗi tạm thời → yêu cầu chờ 200 ms
Attempt 3: gateway.fetchPrice("SKU-BAG")
  nếu vẫn lỗi → kết thúc; KHÔNG chờ lần nữa
```

**Ba attempts = lần đầu + tối đa hai lần retry**, không phải “ba retries sau lần đầu” (tổng bốn lần). Viết contract rõ ngay từ tên `maxAttempts` là cách tránh lỗi lệch một lần khi code và test phát triển độc lập.

## 3. Sơ đồ điều phối retry

```mermaid
flowchart TD
    A["Nhận SKU + RetryPolicy"] --> V{"SKU hợp lệ?"}
    V -->|"Không"| INVALID["IllegalArgumentException<br/>0 gateway calls"]
    V -->|"Có"| CALL["Gọi gateway lần attempt"]
    CALL --> RES{"Kết quả?"}
    RES -->|"Giá hợp lệ"| OK["Trả PriceQuote<br/>dừng retry"]
    RES -->|"Giá không hợp lệ"| BAD["IllegalStateException<br/>không retry"]
    RES -->|"Lỗi không tạm thời"| PERM["Lan truyền lỗi<br/>không retry"]
    RES -->|"TemporaryCatalogException"| LIMIT{"Đạt maxAttempts?"}
    LIMIT -->|"Có"| EX["PriceLookupExhaustedException<br/>cause = lỗi cuối"]
    LIMIT -->|"Chưa"| W["waiter.pause(backoff)"]
    W --> INT{"Bị InterruptedException?"}
    INT -->|"Có"| STOP["Khôi phục interrupt flag<br/>dừng retry"]
    INT -->|"Không"| CALL
```

Điểm quan trọng nhất với Mockito là **gateway mock chỉ trả dữ liệu/lỗi theo kịch bản**, còn **logic quyết định thử lại** phải nằm trong **SUT thật**. Nếu mock chính method `quote(...)` của service để trả thành công, test không kiểm tra được chính sách retry.

## 4. Các test double: mock cái gì, dùng thật cái gì?

| Thành phần | Lựa chọn trong test | Mục đích |
| --- | --- | --- |
| `RetryingPriceService` | **SUT thật** | Kiểm tra vòng lặp, phân loại lỗi, backoff và dừng. |
| `PriceGateway` | **Mockito mock**, đóng vai stub có chuỗi kết quả | Tạo lỗi tạm thời rồi kết quả thành công theo đúng thứ tự. |
| `RetryWaiter` | **Mockito mock** hoặc **recording fake** | Quan sát thời lượng chờ mà không dùng `Thread.sleep`. |
| `RetryPolicy` | **Record thật** | Truyền maxAttempts và base delay có thể xác định. |
| `PriceQuote` | **Record thật** | Assertion theo giá trị, không mock DTO. |
| `TemporaryCatalogException` | **Exception thật** | Phân loại lỗi và giữ root cause. |
| `ScriptedPriceGateway` ở phần nâng cao | **Fake** | Tự quản lý danh sách outcome, fail nếu có lời gọi ngoài script. |

**Mock** có ích để kiểm chứng số lần và thứ tự. **Stub** cung cấp phản hồi có kiểm soát; một đối tượng Mockito mock có thể làm cả hai vai trò. **Fake** là implementation tối giản có state thật, thích hợp ghi các khoảng chờ hoặc phát lần lượt các kết quả từ queue. **Spy** gọi method thật nếu không được can thiệp; với cổng HTTP hoặc timer có thể gây I/O/`Thread.sleep` ngoài ý muốn, nên **không dùng spy mặc định**.

## 5. Mã Java 17: kiểu dữ liệu và interface

Các class/record có thể đặt trong những file Java riêng cùng package. Đầu tiên, khai báo hai cổng bên ngoài: một cổng đọc giá và một cổng thực hiện khoảng chờ.

```java
import java.time.Duration;

interface PriceGateway {
    // Adapter thực có thể gọi HTTP/DB/cache.
    long fetchPrice(String sku);
}

interface RetryWaiter {
    // Chú ý checked exception để bảo toàn tín hiệu ngắt.
    void pause(Duration delay) throws InterruptedException;
}

record PriceQuote(String sku, long priceVnd, int attempts) {}
```

**Tại sao tiêm `RetryWaiter`?** Nếu SUT gọi trực tiếp `Thread.sleep(...)`, unit test thường bị chậm, phụ thuộc scheduler và khó kiểm tra chính sách. Khi đưa việc chờ vào một cổng, test có thể dùng mock hoặc fake chỉ **ghi thời lượng**, không ngủ thật. Đây không phải gian lận: đơn vị cần kiểm tra là **SUT yêu cầu backoff đúng khi nào và bao lâu**. Bản thân `Thread.sleep` hay scheduler được kiểm tra riêng nếu cần.

### RetryPolicy có validation rõ ràng

```java
import java.time.Duration;
import java.util.Objects;

record RetryPolicy(int maxAttempts, Duration baseDelay) {
    RetryPolicy {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException(
                    "maxAttempts must be >= 1");
        }
        Objects.requireNonNull(baseDelay, "baseDelay");
        if (baseDelay.isNegative()) {
            throw new IllegalArgumentException(
                    "baseDelay must not be negative");
        }
    }

    Duration delayAfter(int failedAttempt) {
        if (failedAttempt < 1 || failedAttempt >= maxAttempts) {
            throw new IllegalArgumentException(
                    "No backoff after this attempt");
        }

        // Ví dụ linear backoff:
        // failedAttempt=1 => 100ms, 2 => 200ms.
        return baseDelay.multipliedBy(failedAttempt);
    }
}
```

Chính sách cho phép `Duration.ZERO` nếu không muốn chờ trong một cấu hình đặc biệt; bài học dùng `Duration.ofMillis(100)` để test các giá trị khác nhau. Nếu triển khai production với số attempt rất lớn hoặc duration cực đại, cần thêm giới hạn/hạn mức để tránh tràn khi `multipliedBy`; bài này chủ ý dùng policy nhỏ, hữu hạn.

### Các ngoại lệ mang ý nghĩa khác nhau

```java
final class TemporaryCatalogException extends RuntimeException {
    TemporaryCatalogException(String message) {
        super(message);
    }
}

final class UnknownSkuException extends RuntimeException {
    UnknownSkuException(String sku) {
        super("Unknown SKU: " + sku);
    }
}

final class PriceLookupExhaustedException
        extends RuntimeException {
    private final int attempts;

    PriceLookupExhaustedException(
            int attempts, TemporaryCatalogException cause) {
        super("Catalog unavailable after "
                + attempts + " attempts", cause);
        this.attempts = attempts;
    }

    int attempts() {
        return attempts;
    }
}

final class RetryInterruptedException extends RuntimeException {
    RetryInterruptedException(InterruptedException cause) {
        super("Interrupted while waiting to retry", cause);
    }
}
```

`TemporaryCatalogException` chỉ có nghĩa **adapter cho rằng sự cố có thể hồi phục**. Nó không bắt buộc HTTP 503 luôn được retry trong mọi trường hợp; deadline, rate limit, idempotency và ngân sách retry còn quyết định chính sách cuối.

`UnknownSkuException` mô tả lỗi vĩnh viễn; thử lại cùng một SKU không tự làm nó tồn tại. `PriceLookupExhaustedException` lưu số attempts và cause cuối để người gọi/monitoring hiểu **retry đã được thực hiện nhưng không thành công**.

## 6. SUT thật: RetryingPriceService

```java
final class RetryingPriceService {
    private final PriceGateway gateway;
    private final RetryWaiter waiter;
    private final RetryPolicy policy;

    RetryingPriceService(
            PriceGateway gateway,
            RetryWaiter waiter,
            RetryPolicy policy) {
        this.gateway = gateway;
        this.waiter = waiter;
        this.policy = policy;
    }

    PriceQuote quote(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }

        for (int attempt = 1;
                attempt <= policy.maxAttempts();
                attempt++) {
            try {
                long price = gateway.fetchPrice(sku);

                // Dữ liệu không hợp lệ không phải lỗi kết nối tạm thời.
                if (price <= 0L) {
                    throw new IllegalStateException(
                            "Catalog returned non-positive price");
                }

                return new PriceQuote(sku, price, attempt);
            } catch (TemporaryCatalogException transientFailure) {
                if (attempt == policy.maxAttempts()) {
                    throw new PriceLookupExhaustedException(
                            attempt, transientFailure);
                }

                try {
                    waiter.pause(policy.delayAfter(attempt));
                } catch (InterruptedException interrupted) {
                    // Bảo toàn tín hiệu ngắt cho tầng gọi/worker.
                    Thread.currentThread().interrupt();
                    throw new RetryInterruptedException(interrupted);
                }
            }
        }

        // maxAttempts đã được kiểm tra >= 1 nên không tới đây.
        throw new AssertionError("Unreachable retry state");
    }
}
```

### Đọc vòng lặp theo hợp đồng

- **Trước loop:** validation SKU. Nếu sai, gateway/waiter **không được gọi**.
- **Mỗi attempt:** gọi `gateway.fetchPrice(sku)` **một lần**.
- **Giá hợp lệ:** trả `PriceQuote` và dừng. Không chờ thêm.
- **Giá không hợp lệ:** ném `IllegalStateException`; không bị bắt bởi `catch (TemporaryCatalogException ...)`, nên **không retry**.
- **Lỗi vĩnh viễn hoặc RuntimeException khác:** lan truyền trực tiếp, không retry vì catch chỉ bắt loại lỗi tạm thời.
- **Lỗi tạm thời và còn lượt:** gọi `waiter.pause(...)` đúng một lần rồi thử lại.
- **Lỗi tạm thời ở lượt cuối:** ném `PriceLookupExhaustedException`; không gọi waiter sau attempt cuối.
- **InterruptedException từ waiter:** gọi `Thread.currentThread().interrupt()` rồi ném exception có cause, không thực hiện attempt tiếp theo.

Với API thật, bạn có thể xây dựng một **deadline tổng thể** và chính sách timeout per-attempt; bài này cố ý tách backoff và phân loại lỗi để mỗi rule có thể kiểm tra độc lập.

## 7. Cấu trúc test JUnit 5 và Mockito

Dùng `@ExtendWith(MockitoExtension.class)` để khởi tạo mock và quản lý strict stubbing theo lifecycle JUnit 5. Mỗi test tạo SUT mới, nhưng **không đặt chuỗi `when(...)` chung trong `@BeforeEach`**: mỗi ca đi qua số attempts khác nhau, nên stub chung rất dễ trở thành dư.

Các dependency test thông thường gồm JUnit Jupiter, `mockito-core` và `mockito-junit-jupiter` tương thích với JDK đang dùng.

```java
import java.time.Duration;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class RetryingPriceServiceTest {
    @Mock PriceGateway gateway;
    @Mock RetryWaiter waiter;

    private RetryingPriceService sut;

    @BeforeEach
    void setUp() {
        sut = new RetryingPriceService(
                gateway,
                waiter,
                new RetryPolicy(3, Duration.ofMillis(100)));
    }

    // Mỗi test đặt chính xác stubbing cần cho kịch bản.
}
```

Đoạn trên chỉ là **khung fixture**, chưa có các method `@Test`. Ở mục tiếp theo ta đưa tất cả các ca quan trọng vào một lớp đầy đủ để tiện sao chép.

## 8. Lớp test hoàn chỉnh: chuỗi phản hồi có kiểm soát

Trong ví dụ sau, tất cả phép thử dùng **SUT thật**. Mockito chỉ thay `PriceGateway` và `RetryWaiter`.

```java
import java.time.Duration;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class RetryingPriceServiceTest {
    private static final String SKU = "SKU-BAG";
    private static final Duration FIRST_WAIT =
            Duration.ofMillis(100);
    private static final Duration SECOND_WAIT =
            Duration.ofMillis(200);

    @Mock PriceGateway gateway;
    @Mock RetryWaiter waiter;

    private RetryingPriceService sut;

    @BeforeEach
    void setUp() {
        sut = new RetryingPriceService(
                gateway, waiter, new RetryPolicy(3, FIRST_WAIT));
    }

    @Test
    void successAtFirstAttemptNeverWaits() {
        when(gateway.fetchPrice(SKU)).thenReturn(120_000L);

        PriceQuote actual = sut.quote(SKU);

        assertEquals(new PriceQuote(SKU, 120_000L, 1), actual);
        verify(gateway, times(1)).fetchPrice(SKU);
        verifyNoInteractions(waiter);
    }

    @Test
    void oneTransientFailureThenSuccessRetriesOnce() throws Exception {
        TemporaryCatalogException first =
                new TemporaryCatalogException("503 at attempt 1");

        when(gateway.fetchPrice(SKU))
                .thenThrow(first)
                .thenReturn(125_000L);

        PriceQuote actual = sut.quote(SKU);

        assertEquals(new PriceQuote(SKU, 125_000L, 2), actual);
        verify(gateway, times(2)).fetchPrice(SKU);
        verify(waiter).pause(FIRST_WAIT);
    }

    @Test
    void twoTransientFailuresThenSuccessRespectBackoffOrder()
            throws Exception {
        when(gateway.fetchPrice(SKU))
                .thenThrow(new TemporaryCatalogException("503 #1"))
                .thenThrow(new TemporaryCatalogException("503 #2"))
                .thenReturn(130_000L);

        PriceQuote actual = sut.quote(SKU);

        assertEquals(new PriceQuote(SKU, 130_000L, 3), actual);

        // Một InOrder cho hai mock giúp kiểm tra trình tự chung.
        InOrder sequence = inOrder(gateway, waiter);
        sequence.verify(gateway).fetchPrice(SKU);
        sequence.verify(waiter).pause(FIRST_WAIT);
        sequence.verify(gateway).fetchPrice(SKU);
        sequence.verify(waiter).pause(SECOND_WAIT);
        sequence.verify(gateway).fetchPrice(SKU);
        sequence.verifyNoMoreInteractions();
    }

    @Test
    void allAttemptsFailAndLastFailureBecomesCause()
            throws Exception {
        TemporaryCatalogException first =
                new TemporaryCatalogException("503 #1");
        TemporaryCatalogException second =
                new TemporaryCatalogException("503 #2");
        TemporaryCatalogException last =
                new TemporaryCatalogException("503 #3");

        when(gateway.fetchPrice(SKU))
                .thenThrow(first, second, last);

        PriceLookupExhaustedException actual = assertThrows(
                PriceLookupExhaustedException.class,
                () -> sut.quote(SKU));

        assertEquals(3, actual.attempts());
        assertSame(last, actual.getCause());
        verify(gateway, times(3)).fetchPrice(SKU);
        verify(waiter).pause(FIRST_WAIT);
        verify(waiter).pause(SECOND_WAIT);
    }

    @Test
    void permanentErrorIsNotRetried() {
        UnknownSkuException error = new UnknownSkuException(SKU);

        when(gateway.fetchPrice(SKU)).thenThrow(error);

        UnknownSkuException actual = assertThrows(
                UnknownSkuException.class,
                () -> sut.quote(SKU));

        assertSame(error, actual);
        verify(gateway, times(1)).fetchPrice(SKU);
        verifyNoInteractions(waiter);
    }

    @Test
    void invalidPriceDoesNotBecomeTransientError() {
        when(gateway.fetchPrice(SKU)).thenReturn(0L);

        IllegalStateException actual = assertThrows(
                IllegalStateException.class,
                () -> sut.quote(SKU));

        assertEquals(
                "Catalog returned non-positive price",
                actual.getMessage());
        verify(gateway, times(1)).fetchPrice(SKU);
        verifyNoInteractions(waiter);
    }

    @Test
    void blankSkuIsRejectedBeforeDependencies() {
        IllegalArgumentException actual = assertThrows(
                IllegalArgumentException.class,
                () -> sut.quote("  "));

        assertEquals("Invalid SKU", actual.getMessage());
        verifyNoInteractions(gateway, waiter);
    }

    @Test
    void interruptionPreservesFlagAndStopsFurtherAttempts()
            throws Exception {
        TemporaryCatalogException temporary =
                new TemporaryCatalogException("503");
        InterruptedException interrupted =
                new InterruptedException("Stop requested");

        when(gateway.fetchPrice(SKU)).thenThrow(temporary);
        doThrow(interrupted).when(waiter).pause(FIRST_WAIT);

        try {
            RetryInterruptedException actual = assertThrows(
                    RetryInterruptedException.class,
                    () -> sut.quote(SKU));

            assertSame(interrupted, actual.getCause());
            assertTrue(Thread.currentThread().isInterrupted());
            verify(gateway, times(1)).fetchPrice(SKU);
            verify(waiter).pause(FIRST_WAIT);
        } finally {
            // Test chạy trên JUnit thread: dọn cờ để không ảnh
            // hưởng phần tiếp theo của runner/test suite.
            Thread.interrupted();
        }
    }

    @Test
    void oneAllowedAttemptNeverSleepsAfterFailure() {
        RetryingPriceService once = new RetryingPriceService(
                gateway, waiter,
                new RetryPolicy(1, FIRST_WAIT));

        TemporaryCatalogException temporary =
                new TemporaryCatalogException("503");

        when(gateway.fetchPrice(SKU)).thenThrow(temporary);

        PriceLookupExhaustedException error = assertThrows(
                PriceLookupExhaustedException.class,
                () -> once.quote(SKU));

        assertEquals(1, error.attempts());
        assertSame(temporary, error.getCause());
        verify(gateway, times(1)).fetchPrice(SKU);
        verifyNoInteractions(waiter);
    }
}
```

### Đọc ma trận kết quả của chín test

| Kịch bản | Các outcome gateway | Số gateway calls | Backoff yêu cầu | Outcome của SUT |
| --- | --- | ---: | --- | --- |
| Thành công ngay | `price=120000` | 1 | Không | `PriceQuote(..., attempts=1)` |
| Lỗi tạm rồi thành công | `T → 125000` | 2 | 100 ms | Trả quote, attempts 2 |
| Hai lỗi tạm rồi thành công | `T → T → 130000` | 3 | 100, 200 ms | Trả quote, attempts 3 |
| Hết số lần | `T → T → T` | 3 | 100, 200 ms | `PriceLookupExhaustedException` |
| SKU không tồn tại | `UnknownSkuException` | 1 | Không | Lan truyền lỗi vĩnh viễn |
| Giá bằng 0 | `0` | 1 | Không | `IllegalStateException` |
| SKU trắng | Không gọi gateway | 0 | Không | `IllegalArgumentException` |
| Interrupted trong lúc chờ | `T`; waiter ném interrupt | 1 | Bắt đầu chờ 100 ms | `RetryInterruptedException` + interrupt flag |
| Chỉ cho một attempt | `T` | 1 | Không | Exhausted với attempts 1 |

Ký hiệu `T` trong bảng là `TemporaryCatalogException`. Đối với test `interruptionPreservesFlagAndStopsFurtherAttempts`, **không có thread ngủ thật**: mock waiter ném `InterruptedException` để kiểm chứng SUT bảo toàn tín hiệu ngắt. Test **phải dọn cờ interrupt** trong `finally` vì nó dùng chính thread chạy test của JUnit.

## 9. thenThrow và thenReturn: diễn giải đúng chuỗi phản hồi

Mockito cho phép cấu hình nhiều phản hồi cho các invocation **khớp cùng method và đối số**:

```java
when(gateway.fetchPrice("SKU-BAG"))
        .thenThrow(new TemporaryCatalogException("first"))
        .thenReturn(125_000L);
```

Hành vi mong đợi:

1. Lần gọi khớp đầu: ném `TemporaryCatalogException`.
2. Lần gọi khớp thứ hai: trả `125_000L`.
3. Nếu có thêm lời gọi khớp, stubbing theo chuỗi thông thường có thể **tiếp tục trả phản hồi cuối cùng**.

Vì vậy, **không được dùng “test cuối cùng nhận giá đúng” làm bằng chứng số attempts đúng**. Nếu SUT gọi gateway ba lần dù chỉ cần hai, nó vẫn có thể nhận giá ở những lần cuối. Hãy verify `times(2)` hoặc kiểm tra số lần của scripted fake.

### Chuỗi chỉ gồm những giá trị trả về

```java
when(gateway.fetchPrice("SKU-BAG"))
        .thenReturn(118_000L, 119_000L, 120_000L);
```

Cấu hình này mô phỏng ba lần đọc giá nếu SUT thật sự gọi ba lần. **Nhưng SUT trong bài dừng ngay khi nhận giá hợp lệ đầu tiên**, nên chỉ có lần gọi thứ nhất và test phải mong `118_000L`, không phải `120_000L`.

Muốn kiểm tra “eventual consistency” với nhiều giá trị khác nhau, **phải định nghĩa một chính sách nghiệp vụ buộc quan sát nhiều lần**, ví dụ đợi version đạt ngưỡng. Đừng bắt SUT retry chỉ vì test đã khai báo nhiều `thenReturn`; chính sách trong bài **không retry khi thành công**.

### Checked exception trong Mockito

Vì `PriceGateway.fetchPrice` không khai báo checked exception, không viết:

```java
// PHẢN VÍ DỤ với method fetchPrice không khai báo IOException:
// when(gateway.fetchPrice(SKU))
//         .thenThrow(new java.io.IOException("network"));
```

Mockito kiểm tra tính hợp lệ của checked exception khi stub theo chữ ký method. Với ví dụ này, adapter nên **chuyển lỗi mạng thành một runtime exception đã phân loại**, như `TemporaryCatalogException`, rồi SUT quyết định retry. Nếu interface thật có `throws IOException`, policy cần được thiết kế riêng để xử lý checked exception.

## 10. InOrder: kiểm tra retry và backoff có xen kẽ đúng không?

Chỉ kiểm tra tổng số lần gọi gateway **chưa đủ** để bảo đảm waiter được gọi **giữa** các attempts. Một SUT lỗi có thể:

- Gọi gateway ba lần liên tiếp **không chờ**, sau đó mới chờ hai lần.
- Chờ trước cả lần đầu.
- Chờ sau khi gateway đã thành công.
- Chờ sau lượt cuối dù không còn attempt nào.

Nếu thứ tự “thất bại → chờ → thử lại” là hợp đồng, dùng `InOrder` **trên cả gateway và waiter**:

```java
import org.mockito.InOrder;

import static org.mockito.Mockito.inOrder;

InOrder sequence = inOrder(gateway, waiter);

sequence.verify(gateway).fetchPrice("SKU-BAG");
sequence.verify(waiter).pause(Duration.ofMillis(100));
sequence.verify(gateway).fetchPrice("SKU-BAG");
sequence.verify(waiter).pause(Duration.ofMillis(200));
sequence.verify(gateway).fetchPrice("SKU-BAG");
sequence.verifyNoMoreInteractions();
```

Đây là trích đoạn từ kịch bản **hai lần lỗi tạm rồi thành công**, sau khi `sut.quote(...)` đã chạy. Nó kiểm tra **thứ tự chung của hai mock**. Khác với việc chỉ verify từng mock riêng lẻ, một `InOrder` kết hợp có thể phát hiện waiter được gọi không đúng vị trí.

**Cân nhắc oververification:** Ở test đơn thuần kiểm tra giá cuối cùng, chỉ cần `assertEquals` và `times(n)` có thể đủ. Đừng đặt `InOrder` cho logger, mapper hay helper không thuộc retry policy. Ở đây, vị trí chờ giữa attempts **chính là logic được kiểm thử**, nên kiểm tra thứ tự là có lý do.

## 11. Không ngủ thật: injection của RetryWaiter

Phản ví dụ:

```java
// KHÔNG dùng trong unit test để chứng minh backoff:
long started = System.nanoTime();
sut.quote("SKU-BAG");
long elapsed = System.nanoTime() - started;
assertTrue(elapsed >= 300_000_000L);
```

Đoạn này không chỉ làm test chậm mà còn phụ thuộc scheduler, tải CI và độ chính xác đồng hồ; thời gian elapsed không cho biết chắc chắn SUT **đã yêu cầu các khoảng chờ đúng**. Ngược lại, mock waiter có thể ghi interaction mà không chờ thật.

Ví dụ hai calls:

```java
verify(waiter).pause(Duration.ofMillis(100));
verify(waiter).pause(Duration.ofMillis(200));
```

Đối với nhiều khoảng chờ hoặc policy dữ liệu tham số, một **recording fake** thường dễ đọc hơn `times(n)` và nhiều verify tách lẻ.

### Fake ghi lại delay

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

final class RecordingRetryWaiter implements RetryWaiter {
    private final List<Duration> requested = new ArrayList<>();

    @Override
    public void pause(Duration delay) {
        requested.add(delay);
        // Không Thread.sleep.
    }

    List<Duration> delays() {
        return List.copyOf(requested);
    }
}
```

Dùng trong test:

```java
RecordingRetryWaiter waits = new RecordingRetryWaiter();
RetryingPriceService sut = new RetryingPriceService(
        gateway, waits,
        new RetryPolicy(3, Duration.ofMillis(100)));

when(gateway.fetchPrice("SKU-BAG"))
        .thenThrow(new TemporaryCatalogException("503 #1"))
        .thenThrow(new TemporaryCatalogException("503 #2"))
        .thenReturn(140_000L);

PriceQuote result = sut.quote("SKU-BAG");

assertEquals(140_000L, result.priceVnd());
assertEquals(
        List.of(Duration.ofMillis(100), Duration.ofMillis(200)),
        waits.delays());
verify(gateway, times(3)).fetchPrice("SKU-BAG");
```

Đây là **trích đoạn trong phương thức test** đã có mock và import phù hợp. Fake không cần stubbing: nó lưu một danh sách nhỏ trong RAM, sau đó test assert **toàn bộ sequence delay**. Trong production, một implementation của `RetryWaiter` có thể gọi `Thread.sleep(delay.toMillis())`, nhưng nếu cần kiểm tra thời gian thật hoặc timer scheduler, đó là một tầng kiểm thử khác.

## 12. ArgumentCaptor: lựa chọn khi chưa muốn tạo fake

Mockito `ArgumentCaptor` cho phép quan sát **các Duration đã truyền vào waiter**. Với method `void`, ta capture ở bước verify:

```java
import java.time.Duration;
import java.util.List;
import org.mockito.ArgumentCaptor;

ArgumentCaptor<Duration> delayCaptor =
        ArgumentCaptor.forClass(Duration.class);

// Sau khi SUT đã thực hiện hai khoảng chờ:
verify(waiter, times(2)).pause(delayCaptor.capture());

assertEquals(
        List.of(Duration.ofMillis(100), Duration.ofMillis(200)),
        delayCaptor.getAllValues());
```

**Hai điểm cần nhớ:**

1. `getAllValues()` lấy **tất cả đối số đã capture**, còn `getValue()` chỉ lấy giá trị capture gần nhất.
2. Verification phải khớp **số invocation** trước khi đọc dữ liệu. Nếu SUT chỉ chờ một lần, `times(2)` fail; lúc đó hãy đọc lỗi wanted/actual, không thay matcher bằng `any()` để che vấn đề.

### Captor hay InOrder?

- Dùng **captor** khi chủ yếu muốn xem **danh sách khoảng chờ** mà SUT yêu cầu.
- Dùng **InOrder** khi cần bảo đảm **gateway → waiter → gateway → waiter → gateway**.
- Dùng **recording fake** khi nhiều test cùng cần dữ liệu delay mà không muốn lặp verification Mockito.
- Có thể kết hợp, nhưng tránh viết ba cách kiểm tra giống nhau trong mọi test; chọn cách **bảo vệ hợp đồng với ít ràng buộc nhất**.

## 13. Chuỗi nhiều outcome và bẫy “last answer repeats”

`thenThrow(...).thenReturn(...)` rất tiện cho các case ngắn. Tuy nhiên, bản chất là **stubbing theo số lần gọi khớp** chứ không phải một giao thức có giới hạn tự động.

Ví dụ:

```java
when(gateway.fetchPrice("SKU-BAG"))
        .thenThrow(new TemporaryCatalogException("503"))
        .thenReturn(125_000L);
```

Nếu một bug khiến service **gọi gateway thêm một lần sau khi thành công**, lần gọi mới có thể vẫn nhận 125.000 VND. Một assertion chỉ kiểm tra kết quả trả về có thể không phát hiện tương tác thừa.

Cách phát hiện đúng trong unit test:

```java
verify(gateway, times(2)).fetchPrice("SKU-BAG");
```

Số lần là một phần quan trọng của retry policy vì liên quan **tải đặt lên hệ thống ngoài**, chi phí, rate limiting và side effects tiềm ẩn.

### Mặc định các giá trị dư trong chuỗi không nhất thiết bị strict stubbing bắt

Khi bạn viết **một stubbing chứa nhiều đáp án liên tiếp**, strict stubbing chủ yếu quan sát **stubbing đó có được sử dụng hay không**. Đừng mặc định rằng Mockito sẽ fail nếu SUT nhận thành công ở bước đầu và các đáp án cuối không được tiêu thụ. Muốn kiểm tra đúng số lượt, hãy **verify gateway calls** và assert attempts trong kết quả.

Mặt khác, nếu khai báo **hai stubbing riêng** cho hai argument nhưng SUT chỉ gọi một argument, stub còn lại có thể gây `UnnecessaryStubbingException` trong `STRICT_STUBS`. Vì vậy, đặt chuỗi ở đúng test và không khai báo thêm các nhánh “để phòng hờ”.

## 14. thenAnswer: script có giới hạn và khả năng quan sát

Khi muốn **fail ngay nếu SUT gọi nhiều hơn số bước test chuẩn bị**, có thể dùng `thenAnswer` với queue. Đoạn này minh họa một unit test độc lập cho script ngắn, không thay đổi SUT.

```java
import java.util.ArrayDeque;
import java.util.List;
import java.util.Queue;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class ScriptedAnswerTest {
    @Test
    void consumesExactlyThePreparedOutcomes() {
        PriceGateway gateway = mock(PriceGateway.class);
        RetryWaiter waiter = mock(RetryWaiter.class);

        Queue<Object> outcomes = new ArrayDeque<>(List.of(
                new TemporaryCatalogException("503"),
                Long.valueOf(145_000L)));

        when(gateway.fetchPrice("SKU-BAG")).thenAnswer(invocation -> {
            Object next = outcomes.poll();
            if (next == null) {
                throw new AssertionError(
                        "Gateway called after script was exhausted");
            }
            if (next instanceof RuntimeException error) {
                throw error;
            }
            return (Long) next;
        });

        RetryingPriceService sut = new RetryingPriceService(
                gateway,
                waiter,
                new RetryPolicy(3, java.time.Duration.ofMillis(100)));

        PriceQuote actual = sut.quote("SKU-BAG");

        assertEquals(new PriceQuote("SKU-BAG", 145_000L, 2), actual);
        assertTrue(outcomes.isEmpty());
        verify(gateway, times(2)).fetchPrice("SKU-BAG");
    }
}
```

**Điểm mạnh:**

- Một lần gọi sẽ **tiêu thụ một outcome** được chỉ định.
- Gọi quá số bước → fail sớm bằng `AssertionError` rõ ràng, thay vì tự lặp lại phản hồi cuối.
- `outcomes.isEmpty()` giúp phát hiện **kịch bản còn bước chưa tiêu thụ** (nếu đó là mục tiêu test).

**Giới hạn:** `ArrayDeque` không thread-safe. Ví dụ này dành cho **SUT đồng bộ, chạy một luồng**; đừng chia sẻ queue/`Answer` giữa những task concurrent. Trong test đa luồng, cần cấu trúc phù hợp, đồng bộ hoàn tất và bảo vệ thứ tự outcome. Ngoài ra, một script quá phức tạp có thể trở thành cách tái triển khai logic retry trong test, khiến mục đích kiểm tra bị mờ.

### thenAnswer không nên thay thế assertion nghiệp vụ

Một test chỉ kiểm tra `outcomes.isEmpty()` chưa chứng minh SUT trả **đúng giá/attempts** hoặc đợi đúng backoff. Giữ các assertion độc lập với script và số lượng invocation. `Answer` chỉ là **nguồn dữ liệu có kiểm soát**, không phải chính sách retry.

## 15. Scripted fake: lựa chọn khi kịch bản lớn và cần test dữ liệu

Nếu nhiều test cần các script dài, một fake cục bộ có thể rõ hơn chain Mockito. Trong Java 17, dùng `sealed interface` và record để biểu diễn outcome:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;

sealed interface CatalogOutcome
        permits QuotedPrice, TransientError, PermanentError {}

record QuotedPrice(long priceVnd) implements CatalogOutcome {}

record TransientError(String message) implements CatalogOutcome {}

record PermanentError(String sku) implements CatalogOutcome {}

final class ScriptedPriceGateway implements PriceGateway {
    private final Deque<CatalogOutcome> remaining;
    private int calls;

    ScriptedPriceGateway(List<CatalogOutcome> outcomes) {
        remaining = new ArrayDeque<>(outcomes);
    }

    @Override
    public long fetchPrice(String sku) {
        calls++;

        CatalogOutcome next = remaining.pollFirst();
        if (next == null) {
            throw new AssertionError(
                    "Unexpected gateway call #" + calls);
        }

        if (next instanceof QuotedPrice value) {
            return value.priceVnd();
        }
        if (next instanceof TransientError error) {
            throw new TemporaryCatalogException(error.message());
        }
        if (next instanceof PermanentError error) {
            throw new UnknownSkuException(error.sku());
        }

        throw new AssertionError("Unknown catalog outcome");
    }

    int calls() {
        return calls;
    }

    int remainingSteps() {
        return remaining.size();
    }
}
```

Fake này có **một số quy tắc cố ý đơn giản**:

- Mỗi lời gọi tăng `calls` và lấy đúng **một** outcome.
- Nếu script hết mà SUT vẫn gọi, nó ném `AssertionError`.
- Nếu SUT trả thành công quá sớm, `remainingSteps()` vẫn dương và test có thể phát hiện.
- Không có HTTP thật, không xử lý timeout thật và không ghi giá vào cache.
- Queue và counter không thread-safe, chỉ sử dụng trong test tuần tự hoặc bảo vệ bằng synchronization thích hợp.

**Đừng dùng fake để tự “sửa” SUT:** fake chỉ trả outcome được định nghĩa, còn quyết định retry, dừng và backoff phải nằm trong `RetryingPriceService`.

## 16. Parameterized test: bảng kịch bản được điều khiển

Một bộ test có thể trình bày các chuỗi thành công bằng `@MethodSource`. Cách này giúp thêm trường hợp mà không sao chép toàn bộ Arrange/Act/Assert.

```java
import java.time.Duration;
import java.util.List;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class RetryingPricePolicyTableTest {
    static Stream<Arguments> successfulScripts() {
        return Stream.of(
                Arguments.of(
                        "success first",
                        List.of(new QuotedPrice(140_000L)),
                        1,
                        List.of()),
                Arguments.of(
                        "one retry",
                        List.of(
                                new TransientError("503 #1"),
                                new QuotedPrice(140_000L)),
                        2,
                        List.of(Duration.ofMillis(100))),
                Arguments.of(
                        "two retries",
                        List.of(
                                new TransientError("503 #1"),
                                new TransientError("503 #2"),
                                new QuotedPrice(140_000L)),
                        3,
                        List.of(
                                Duration.ofMillis(100),
                                Duration.ofMillis(200)))
        );
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("successfulScripts")
    void followsScriptWithCorrectAttemptAndDelays(
            String scenario,
            List<CatalogOutcome> outcomes,
            int expectedAttempts,
            List<Duration> expectedDelays) {

        ScriptedPriceGateway gateway =
                new ScriptedPriceGateway(outcomes);
        RecordingRetryWaiter waiter = new RecordingRetryWaiter();

        RetryingPriceService sut = new RetryingPriceService(
                gateway,
                waiter,
                new RetryPolicy(3, Duration.ofMillis(100)));

        PriceQuote actual = sut.quote("SKU-BAG");

        assertEquals(140_000L, actual.priceVnd());
        assertEquals(expectedAttempts, actual.attempts());
        assertEquals(expectedAttempts, gateway.calls());
        assertEquals(0, gateway.remainingSteps());
        assertEquals(expectedDelays, waiter.delays());
    }
}
```

**Trong `@MethodSource`, ta chỉ chuẩn bị dữ liệu**: danh sách outcome, số attempt mong đợi và delay mong đợi. Mỗi invocation tạo **fake và SUT mới**, không dùng queue/mocks dùng chung.

Ví dụ yêu cầu `junit-jupiter-params` trên test classpath. `scenario` được dùng làm tên hiển thị qua `@ParameterizedTest(name = "{0}")`, giúp báo cáo lỗi nêu rõ kịch bản.

### Vì sao không gộp mọi lỗi vào một bảng khổng lồ?

Các ca `UnknownSkuException`, `PriceLookupExhaustedException` và `InterruptedException` có **kiểu assertion khác nhau**, như kiểm tra cause, interrupt flag hay giới hạn lượt thử. Những ca ấy thường dễ đọc hơn khi viết thành `@Test` riêng. Parameterization phù hợp khi **cùng một hợp đồng** có nhiều bộ dữ liệu, không phải để ép tất cả test vào một method chung.

## 17. Strict stubbing: không chuẩn bị “mọi kết quả có thể xảy ra”

Một phản ví dụ trong fixture:

```java
@BeforeEach
void setUp() {
    sut = new RetryingPriceService(
            gateway, waiter,
            new RetryPolicy(3, Duration.ofMillis(100)));

    // Không nên stub sẵn cho mọi test:
    when(gateway.fetchPrice("SKU-BAG"))
            .thenThrow(new TemporaryCatalogException("503"))
            .thenReturn(125_000L);
}
```

Nếu test chỉ kiểm tra **input SKU trắng**, SUT từ chối trước khi gọi gateway. Stub dùng chung trở thành **unused stubbing**, `MockitoExtension` với strict stubbing có thể báo `UnnecessaryStubbingException` khi kết thúc test.

Cách tốt hơn:

- `@BeforeEach` chỉ tạo SUT/fixture không có stubbing thừa.
- Test thành công ngay đặt `thenReturn(price)`.
- Test lỗi tạm rồi thành công đặt `thenThrow(error).thenReturn(price)`.
- Test input sai/validation **không đặt stub nào**.
- Test lỗi vĩnh viễn chỉ đặt `thenThrow(UnknownSkuException)`.
- Test hết lượt đặt đúng số outcome cần thiết.

**Không bật `lenient()` toàn class** chỉ để giữ setup dư. Đây là bài thực hành tổng hợp; chất lượng stubbing cũng là một phần kết quả cần kiểm tra.

### Một chuỗi đáp án có thể vẫn cần verify số lần

`thenThrow(...).thenReturn(...)` là **một stubbing cho một invocation pattern** với nhiều câu trả lời liên tiếp. Việc nó được dùng ở ít nhất một lần không có nghĩa test đã chứng minh đã tiêu thụ toàn bộ kế hoạch. Vì vậy, strict stubbing và `verify(gateway, times(n))` trả lời **hai câu hỏi khác nhau**.

## 18. Stubbing method void: doThrow, không dùng when(void)

Ví dụ bài chính không cần stub waiter thông thường, vì `void` trên Mockito mock mặc định không gọi `Thread.sleep`. Chỉ ca interruption cần tạo một phản hồi đặc biệt:

```java
InterruptedException failure =
        new InterruptedException("Interrupted while waiting");

doThrow(failure)
        .when(waiter).pause(Duration.ofMillis(100));
```

Không thể viết:

```java
// Sai cú pháp Java do pause(...) trả void:
// when(waiter.pause(Duration.ofMillis(100)))
//         .thenThrow(failure);
```

Khi SUT gọi `waiter.pause(...)`, mock ném đúng `InterruptedException`. Test kiểm tra SUT có **khôi phục interrupt flag** và dừng gọi gateway tiếp không.

### Khi nào nên kiểm tra đúng loại exception?

Nếu code dự kiến **bọc lỗi** vào `RetryInterruptedException`, test nên kiểm tra:

- Loại exception mà SUT phát ra.
- `cause` có phải `InterruptedException` mô phỏng không.
- `Thread.currentThread().isInterrupted()` tại thời điểm cần quan sát.
- Gateway chỉ được gọi số lần trước ngắt.
- Dọn interrupt flag trong `finally` để tránh tác động tới những test khác.

Đây là ví dụ về **tác dụng phụ quan trọng** của một chính sách retry; không phải verification tùy ý.

## 19. Không retry mọi lỗi: phân loại và fail fast

Một vòng lặp sai dễ gặp:

```java
// PHẢN VÍ DỤ: bắt mọi RuntimeException.
try {
    return gateway.fetchPrice(sku);
} catch (RuntimeException anyFailure) {
    // sleep và thử lại tất cả lỗi...
}
```

Cách này có thể retry cả:

- `IllegalArgumentException` do dữ liệu đầu vào sai.
- `UnknownSkuException` do SKU không tồn tại.
- `IllegalStateException` do giá không hợp lệ.
- Một lỗi lập trình `NullPointerException` trong adapter.
- Lỗi bảo mật/ủy quyền hoặc phản hồi 4xx không được phân loại là transient.

Hệ quả: tăng tải, che lỗi dữ liệu/logic, làm thời gian thất bại dài hơn và có thể gây retry storm. Đúng hơn là **adapter phân loại nguyên nhân**, còn SUT chỉ retry những loại đã được policy cho phép, ví dụ `TemporaryCatalogException`.

### Bảng trường hợp nên/không nên thử lại

| Tình huống | Retry trong policy của bài? | Vì sao |
| --- | --- | --- |
| Gateway tạm thời không khả dụng | **Có**, trong giới hạn | Có thể hồi phục sau chờ ngắn. |
| Gateway trả giá hợp lệ | **Không** | Đã có kết quả; dừng ngay. |
| SKU không tồn tại | **Không** | Cùng input không tự trở thành hợp lệ. |
| SKU trắng/null | **Không** | Validation lỗi trước I/O. |
| Giá <= 0 | **Không** | Dữ liệu không hợp lệ; lỗi không được phân loại transient. |
| Lỗi wait bị InterruptedException | **Không** | Phải tôn trọng tín hiệu ngắt. |
| Hết maxAttempts sau toàn lỗi tạm | **Không** | Đã đạt giới hạn; cần trả lỗi cuối. |
| Timeout API nhưng bên ngoài có side effect | **Không mặc định** | Có thể thao tác đầu đã thành công; cần idempotency/contract riêng. |

**Không thể phân loại retry chỉ từ HTTP status code một cách máy móc.** Ví dụ status 429 có thể cần tôn trọng `Retry-After`; 503 vẫn phải tuân deadline và giới hạn. Logic adapter và chính sách vận hành cần được thiết kế cùng nhau.

## 20. Đừng nhầm retry thành công với thao tác an toàn

Dịch vụ đọc giá là ví dụ tốt vì một lần đọc thường không gây giao dịch thanh toán, nhưng trong hệ thống thật ngay cả việc đọc cũng có **rate limit và chi phí**. Với thao tác có side effect như `charge(payment)`, `sendEmail` hay `createOrder`, thử lại có thể tạo **giao dịch trùng**.

Tình huống nguy hiểm:

1. Client gọi `charge(orderId, amount)`.
2. Gateway xử lý thanh toán thành công nhưng **phản hồi bị mất**.
3. Client nhận timeout và tự retry.
4. Nếu gateway không có idempotency, cùng đơn có thể bị charge lần nữa.

Một test Mockito:

```java
when(payments.charge("ORD-1", 300_000L))
        .thenThrow(new TemporaryCatalogException("timeout"))
        .thenReturn("AUTH-1");
```

được viết với method/interface **tượng trưng**; nó chứng minh service phản ứng trước **dữ liệu giả định**, **không chứng minh gateway thanh toán thật không thu tiền hai lần**. Để retry an toàn với side effect, cần thiết kế idempotency key, transaction hoặc contract cụ thể và integration test tương ứng.

**Không bê nguyên `RetryingPriceService` sang thao tác charge.** Retry policy phải xét tính **idempotent**, giới hạn tác dụng phụ và trạng thái của thao tác bên ngoài.

## 21. Backoff linear, exponential và jitter

Bài này chọn **linear backoff** để dễ quan sát: 100 ms → 200 ms. Với một hệ thống lưu lượng cao, các chiến lược khác có thể phù hợp hơn:

| Chiến lược | Ví dụ delay | Ưu điểm | Điều cần kiểm tra |
| --- | --- | --- | --- |
| **Không chờ** | 0, 0 | Đơn giản, nhanh | Dễ gây retry storm khi dependency quá tải. |
| **Fixed** | 100, 100 | Dễ cấu hình | Nhiều client cùng retry có thể đồng bộ nhịp. |
| **Linear** | 100, 200 | Tăng đều, dễ tính | Có giới hạn để tránh chờ quá lâu. |
| **Exponential** | 100, 200, 400 | Giảm tần suất thử sau nhiều lỗi | Cần max delay/overflow handling. |
| **Exponential + jitter** | Phân tán quanh các mức | Giảm hiện tượng nhiều client retry cùng lúc | Cần random có thể kiểm soát để test xác định. |

Unit test backoff không nên so **thời gian thực chạy** với một khoảng chính xác. Thay vào đó, tiêm:

- Một **waiter/scheduler** để điều khiển hoặc ghi khoảng chờ.
- Một **nguồn random có thể tiêm** khi dùng jitter.
- Một **clock/fake clock** khi policy có deadline.
- Một **retry policy** chứa giới hạn số attempt, max delay và total deadline.

Với jitter, không nên hardcode một khoảng ngẫu nhiên bất kỳ rồi viết test flaky. Test **công thức/ranh giới** của jitter bằng random giả có giá trị xác định, còn stress/performance test kiểm tra đặc tính phân phối ở tầng phù hợp.

## 22. Timeout, deadline và tổng thời gian retry

Giới hạn attempts chưa đủ để bảo đảm request kết thúc trong thời gian chấp nhận được. Ví dụ gateway có thể treo 30 giây ở mỗi attempt, ba attempts thành 90 giây trước cả backoff.

Một policy production thường phải trả lời thêm:

1. **Timeout từng attempt** là bao nhiêu?
2. **Deadline tổng** cho cả request là gì?
3. Khi deadline gần hết, có nên **bỏ qua backoff** hoặc dừng retry?
4. Có **circuit breaker/bulkhead** bảo vệ dependency đang quá tải không?
5. Có tôn trọng **cancellation/interruption** của thread/tác vụ không?
6. Retry budget được chia sẻ ở đâu để nhiều tầng không tự nhân số lượt thử?

Bài này **chỉ kiểm thử số attempts, phân loại lỗi và backoff do SUT yêu cầu**. Nó không chứng minh timeout, breaker hay network thực tế hoạt động.

### Tránh retry lồng nhiều tầng

Ví dụ service retry 3 lần và HTTP client bên dưới cũng retry 3 lần → một request có thể tạo đến **9 lời gọi** xuống service ngoài trong nhánh xấu. Unit test của `RetryingPriceService` với `PriceGateway` mock chỉ thấy **3 lượt gọi port**, không biết HTTP adapter nội bộ có tự retry không. Với production, xác định rõ tầng sở hữu policy và kiểm thử tích hợp để không nhân tải ngoài dự kiến.

## 23. Kiểm thử retry bất đồng bộ khác retry đồng bộ

Ví dụ chính là **đồng bộ**: `gateway.fetchPrice` trả `long` hoặc ném RuntimeException; `RetryWaiter.pause` có thể bị ngắt.

Nếu API trả `CompletableFuture<Long>`, chuỗi phản hồi cần được mô phỏng khác:

```java
import java.util.concurrent.CompletableFuture;

// Trích đoạn minh họa cho một interface AsyncPriceGateway khác:
when(asyncGateway.fetchPrice("SKU-BAG"))
        .thenReturn(CompletableFuture.failedFuture(
                new TemporaryCatalogException("503")))
        .thenReturn(CompletableFuture.completedFuture(125_000L));
```

**Điểm khác biệt:** `failedFuture` **trả future đã hoàn tất lỗi** chứ không ném lỗi đồng bộ tại lời gọi method. SUT phải nối stage/`handle`/`exceptionallyCompose` phù hợp để quyết định retry; một vòng `try/catch` bên ngoài không tự bắt lỗi xuất hiện sau completion.

Khi test async:

- Dùng **future thật** thay vì mock `CompletableFuture`.
- Dùng pending future khi cần kiểm tra **chưa retry trước khi lỗi được xác nhận**.
- Điều khiển executor/scheduler bằng fake hoặc manual executor, không `Thread.sleep`.
- Chờ **stage cuối biểu diễn hoàn tất nghiệp vụ** rồi `verify(times(n))`.
- Phân biệt lỗi được bọc trong `CompletionException` với nguyên nhân gốc.
- Với nhiều worker concurrent, không chia sẻ `ArrayDeque` scripted fake hoặc cấu hình lại mock đang được sử dụng mà thiếu đồng bộ.

Việc test trả hai future định sẵn **không tự chứng minh an toàn khi hai luồng cùng truy cập shared state**. Concurrency/race condition cần bài test riêng tập trung vào tính nguyên tử và invariant.

## 24. Phân tích lỗi TooManyActualInvocations và TooFewActualInvocations

Test retry rất nhạy với số lần gọi. Khi Mockito báo:

```text
Wanted 2 times
But was 3 times
```

hãy kiểm tra có đang xảy ra **thử thêm sau thành công**, bug off-by-one, retry ngoài policy hay test đã đếm attempts sai.

Ngược lại:

```text
Wanted 3 times
But was 2 times
```

có thể do:

- SUT đã **thành công ở attempt 2** nên dừng đúng, nhưng test mong ba lần.
- Một lỗi vĩnh viễn xuất hiện ở attempt 2 nên policy dừng đúng.
- SUT bug dừng sớm khi lỗi tạm.
- Matcher trong `verify` không khớp một invocation có SKU khác.
- Test verify **trước khi callback async hoàn tất**.

Đừng chữa lỗi bằng `atLeastOnce()` chỉ để test xanh. **Số attempts tối đa và điều kiện dừng là một phần quan trọng của policy**, không phải chi tiết tùy ý.

### Verify đúng đối số

```java
verify(gateway, times(2)).fetchPrice("SKU-BAG");
```

thường tốt hơn:

```java
verify(gateway, times(2)).fetchPrice(anyString());
```

nếu SKU phải giữ nguyên qua mọi lần retry. Matcher quá rộng có thể bỏ lọt bug “retry với SKU khác lần trước”. Với các method nhiều tham số, nếu dùng matcher ở một tham số thì các tham số còn lại cần matcher như `eq(...)` theo quy tắc Mockito.

## 25. Test “chờ đúng” khác test “chỉ chờ khi cần”

Hai test có thể kiểm tra cùng tổng delay nhưng hợp đồng khác nhau:

- Chỉ assert `List.of(100ms, 200ms)` từ recording fake kiểm tra **các khoảng chờ đã được yêu cầu**.
- Dùng `InOrder` kiểm tra **khoảng chờ nằm giữa các attempts**.
- Dùng `verifyNoInteractions(waiter)` trong success-first/permanent/invalid/no-retry kiểm tra **không chờ khi không cần**.
- Dùng `verify(gateway, times(maxAttempts))` trong exhausted kiểm tra **không gọi thừa**.

**Ví dụ sai:** một SUT gọi gateway ba lần liên tục, rồi sau đó chờ 100 và 200 ms. Delay list vẫn đúng, count vẫn đúng nhưng **chính sách backoff không được tuân thủ**. Nếu đây là lỗi cần phát hiện, chọn `InOrder` hoặc một scripted fake ghi toàn bộ thứ tự event giữa gateway và waiter.

### Fake ghi trace sự kiện chung

Nếu không muốn ràng buộc vào Mockito `InOrder`, hai fake có thể ghi vào cùng một danh sách event:

```java
List<String> trace = new ArrayList<>();

// Gateway fake: trace.add("fetch");
// Waiter fake: trace.add("wait:100");
// Gateway fake: trace.add("fetch");
// ...
assertEquals(
        List.of("fetch", "wait:100", "fetch", "wait:200", "fetch"),
        trace);
```

Đây là **pseudocode minh họa cách quan sát**, không phải lớp hoàn chỉnh. Cần triển khai cả hai fake sao cho dùng chung list và bảo đảm an toàn luồng nếu test thực sự concurrent. `InOrder` ở mục 8 là phiên bản đầy đủ, ngắn hơn cho test Mockito đồng bộ.

## 26. Những lỗi thiết kế test retry thường gặp

| Mùi test | Vấn đề | Cách cải thiện |
| --- | --- | --- |
| `Thread.sleep(300)` trong test | Chậm, phụ thuộc scheduler, dễ flaky | Tiêm waiter/scheduler và kiểm tra Duration. |
| Mock chính `RetryingPriceService.quote` | Bỏ qua logic retry cần test | Chạy SUT thật, mock `PriceGateway`. |
| Chỉ assert giá cuối cùng | Không phát hiện call thừa hoặc backoff sai | Assert `attempts`, `times(n)` và delay. |
| `thenThrow(T).thenReturn(v)` nhưng không verify times | Đáp án cuối có thể lặp khi gọi thêm | Verify chính xác số attempts hoặc fake fail nếu script hết. |
| Retry cả `RuntimeException` | Có thể che validation/bug logic và gây tải | Chỉ retry lỗi tạm được phân loại. |
| `maxRetries = 3` bị hiểu thành tổng 3 hay 4 | Off-by-one | Dùng tên `maxAttempts`, tài liệu hóa “gồm lần đầu”. |
| Chờ sau attempt cuối | Vừa phí thời gian vừa sai contract | Verify waiter chỉ có maxAttempts - 1 calls trong exhausted. |
| Chờ trước lần đầu | Tăng latency không cần | `InOrder` hoặc kiểm tra no wait trên success-first. |
| Bật `lenient` cho mọi test | Che setup dư và mismatch | Stub sát từng kịch bản. |
| Dùng `anyString()` cho gateway SKU | Retry có thể đổi SKU mà test không phát hiện | Verify exact SKU hoặc `eq(...)`. |
| Dùng `when(voidMethod())` | Không hợp lệ vì method trả void | `doThrow(...).when(waiter).pause(...)`. |
| Bỏ qua `InterruptedException` | Worker có thể tiếp tục dù bị hủy | Giữ interrupt flag, dừng, assert cause. |
| Fake/script dùng `ArrayDeque` chia sẻ đa luồng | Dữ liệu không thread-safe, thứ tự không xác định | Mỗi test một script; điều khiển concurrency riêng. |
| Retry thao tác charge không idempotent | Có thể charge hai lần | Idempotency key/contract và integration test. |
| Test mock gateway rồi tuyên bố HTTP timeout đã hoạt động | Mock không thực hiện I/O thật | Adapter/HTTP integration test. |
| Lồng retry ở nhiều tầng | Có thể nhân số lần call ngoài | Xác định một tầng sở hữu retry budget. |

## 27. Checklist review một bài test chính sách retry

1. **SUT thật được chạy chưa?** Test không chỉ tự gọi mock để đọc lại stubbing.
2. **Có mô tả rõ maxAttempts không?** Bao gồm lần đầu hay chỉ lần retry?
3. **Script có đúng số outcome cần thiết không?** Không đặt chuỗi dài không liên quan.
4. **Có kiểm tra thành công lần đầu không?** Gateway một lần, waiter không được gọi.
5. **Có kiểm tra transient rồi thành công không?** Đúng attempts và đúng giá.
6. **Có kiểm tra transient hết lượt không?** Cause cuối, số calls và không chờ lần cuối.
7. **Có kiểm tra lỗi permanent không?** Không retry.
8. **Có kiểm tra input sai/giá sai không?** Không retry bằng mọi giá.
9. **Có kiểm tra interruption/cancellation khi cần không?** Dừng và bảo toàn tín hiệu.
10. **Có loại bỏ Thread.sleep trong unit test không?** Waiter/scheduler được kiểm soát.
11. **Backoff có đúng khoảng và đúng vị trí không?** Dùng capture/fake/InOrder theo mục tiêu.
12. **Có verify số lần gọi không?** Đừng tin last answer của chuỗi stubbing tự giới hạn.
13. **Matcher có đủ chính xác không?** Giữ nguyên SKU/correlation ID qua retries.
14. **Mockito strict stubbing còn hữu ích không?** Không stub dư ở `@BeforeEach` và không bật lenient rộng.
15. **Có tránh oververification không?** Chỉ kiểm tra thứ tự thật sự là hợp đồng.
16. **Có đúng giả định idempotency không?** Đặc biệt với payment, email, order creation.
17. **Có phân biệt unit với integration không?** Mock không kiểm tra network thật.
18. **Có deadline/timeout/retry budget ở tầng phù hợp không?** Những phần chưa kiểm tra phải được nêu rõ.
19. **Có sử dụng scripted fake đúng môi trường không?** Một thread hoặc thread-safe khi concurrent.
20. **Bài test có làm tài liệu sống cho policy không?** Tên test và dữ liệu thể hiện được luật nghiệp vụ.

## 28. Bài tập tự kiểm tra

### Bài 1. Đếm attempts chính xác

Policy `maxAttempts=3`, gateway lần đầu lỗi tạm, lần thứ hai thành công. Có bao nhiêu **retries** và bao nhiêu **attempts**?

**Đáp án:** Có **1 lần retry**, tổng **2 attempts**. SUT trả `PriceQuote(..., attempts=2)` và chỉ yêu cầu chờ một lần 100 ms.

### Bài 2. Tại sao phải verify times(n)?

Mockito stub `thenThrow(T).thenReturn(125000L)`; SUT trả giá 125000L. Điều ấy đã chứng minh chỉ có hai lời gọi gateway chưa?

**Đáp án:** Chưa. Phản hồi cuối của chuỗi có thể được tái sử dụng cho các lời gọi tiếp theo. Cần `verify(gateway, times(2)).fetchPrice(sku)` hoặc fake fail khi script hết.

### Bài 3. Lỗi vĩnh viễn ở lần thứ hai

Script là `T → UnknownSkuException`. Với `maxAttempts=3`, SUT có gọi lần thứ ba không?

**Đáp án:** Không. Sau lỗi tạm đầu, SUT chờ rồi thử lại. Khi gặp lỗi vĩnh viễn ở attempt 2, nó lan truyền lỗi và dừng; tổng hai calls, chỉ một backoff.

### Bài 4. Hết số attempts

Script `T → T → T`, `maxAttempts=3`, base delay 100 ms. Gateway được gọi mấy lần và waiter mấy lần?

**Đáp án:** Gateway **3** lần; waiter **2** lần với 100 ms và 200 ms. Sau attempt 3 không chờ tiếp; SUT ném `PriceLookupExhaustedException` có cause là lỗi tạm ở attempt 3.

### Bài 5. Giá bằng 0

Gateway trả `0L` ở attempt đầu. Có nên retry ngay không?

**Đáp án:** Không theo hợp đồng bài học. Đây là phản hồi dữ liệu không hợp lệ, SUT ném `IllegalStateException`. Chỉ `TemporaryCatalogException` mới được retry.

### Bài 6. Stub checked exception

`PriceGateway.fetchPrice` không khai báo `throws IOException`. Có thể dùng `thenThrow(new IOException())` trực tiếp không?

**Đáp án:** Không phù hợp với chữ ký method và có thể bị Mockito từ chối khi cấu hình. Adapter nên chuyển lỗi mạng thành exception mà policy có thể phân loại, hoặc thiết kế interface có khai báo checked exception nếu đó là hợp đồng.

### Bài 7. InOrder có thêm giá trị gì?

Test đã verify `gateway times(3)` và `waiter.pause(100/200)`. Vì sao vẫn cân nhắc `InOrder`?

**Đáp án:** Count/delay không chứng minh waiter được gọi **giữa** các attempts. `InOrder` phát hiện lịch “gọi ba lần liên tiếp rồi mới chờ” không tuân backoff.

### Bài 8. Tại sao không dùng sleep để kiểm tra backoff?

**Đáp án:** `Thread.sleep` làm test chậm và phụ thuộc scheduler/CI. Dùng fake/mock waiter để kiểm tra Duration và sequence một cách xác định; chỉ test scheduler thật ở tầng phù hợp.

### Bài 9. Interruption

Waiter ném `InterruptedException`. SUT cần làm gì?

**Đáp án:** Không retry tiếp; khôi phục `Thread.currentThread().interrupt()` và truyền lỗi phù hợp. Test kiểm tra flag, cause, số gateway calls; sau đó dọn flag trong `finally` nếu dùng chính JUnit thread.

### Bài 10. @BeforeEach bị unused stubbing

Test validation có SKU trắng, nhưng `@BeforeEach` stub gateway theo `"SKU-BAG"`. Có thể gặp lỗi gì và sửa sao?

**Đáp án:** Trong `STRICT_STUBS` có thể gặp `UnnecessaryStubbingException` vì gateway không được gọi. Chuyển stubbing vào các test đi qua gateway; giữ validation test không stub.

### Bài 11. Vì sao không retry charge như đọc giá?

**Đáp án:** Timeout có thể xảy ra **sau khi thao tác thu tiền đã thành công**, retry lại có thể tạo side effect trùng. Phải có idempotency key/contract và kiểm thử tích hợp; không áp chính sách đọc giá trực tiếp.

### Bài 12. Fake với queue

Scripted fake chỉ có hai outcome nhưng SUT gọi gateway lần ba. Fake nên làm gì?

**Đáp án:** Ném lỗi thử nghiệm rõ ràng, như `AssertionError("Unexpected gateway call")`, thay vì âm thầm trả giá trị cuối; test cũng nên assert số calls.

### Bài 13. Callback bất đồng bộ

Mock trả `CompletableFuture.failedFuture(T)` thay vì ném `T` đồng bộ. Vì sao `try/catch` bao ngoài method call chưa chắc bắt lỗi?

**Đáp án:** Method trả **future**, lỗi phát sinh ở completion stage; phải xử lý exception bên trong chain bất đồng bộ và kiểm tra stage cuối, không chỉ một `catch` bao lời gọi tạo future.

### Bài 14. Phân biệt mock và fake

Trong ví dụ, `RecordingRetryWaiter` là mock hay fake?

**Đáp án:** Nó là **recording fake** có implementation thật lưu Duration vào danh sách, không có stubbing Mockito. `RetryWaiter` cũng có thể được Mockito mock và verify/capture; chọn cách rõ ràng nhất cho điều muốn kiểm tra.

### Bài 15. Một bug đổi SKU khi retry

Lần đầu SUT hỏi `SKU-BAG`, lần sau lại hỏi `SKU-OTHER`. `verify(gateway, times(2)).fetchPrice(anyString())` có đủ bắt lỗi không?

**Đáp án:** Không. Matcher rộng chỉ đếm hai chuỗi không null; hãy verify SKU cụ thể hoặc assert nội dung invocation để bảo vệ việc retry **cùng yêu cầu**.

### Bài 16. Strict stubbing có kiểm soát hết số lần không?

`when(gateway.fetchPrice(SKU)).thenThrow(T).thenReturn(price)` được SUT dùng một lần. Có thể kết luận strict stubbing chắc chắn phát hiện chưa tiêu thụ `thenReturn` không?

**Đáp án:** Không. Một stubbing chuỗi có thể được xem là đã dùng khi có invocation đi qua; cần verify times/attempts hoặc fake kiểm soát hết script.

### Bài 17. Retry lồng nhau

Service retry 3 lần, HTTP adapter tự retry thêm 3 lần. Tổng số lời gọi thấp nhất/tối đa tới hệ thống ngoài là bao nhiêu trong nhánh toàn lỗi?

**Đáp án:** Nếu mỗi attempt của service khiến HTTP adapter thử đủ ba lần thì tối đa **9 lượt gọi** ngoài. Unit test mock ở boundary service chỉ thấy ba lần gọi port, nên cần xác định ownership của retry và test tích hợp để phát hiện nhân tải.

### Bài 18. Jitter và deterministic tests

Một policy thêm jitter ngẫu nhiên vào delay. Có nên assert duration đúng một số ngẫu nhiên cố định không?

**Đáp án:** Không. Tiêm random/seed có thể điều khiển và kiểm tra công thức/giới hạn delay, hoặc kiểm tra phân phối ở bộ test chuyên biệt. Unit test không được phụ thuộc một lần tung số ngẫu nhiên không xác định.

### Bài 19. Lỗi xuất hiện sau khi đã thành công

SUT nhận giá hợp lệ ở lần thứ hai nhưng vẫn thử lần thứ ba. Đây có phải bug policy không?

**Đáp án:** Có. Policy phải dừng ngay khi nhận kết quả hợp lệ. Một test chỉ assert giá có thể không bắt được; `verify(gateway, times(2))` và `InOrder`/scripted fake có thể phát hiện.

### Bài 20. Unit test và integration test

Test dùng Mockito cho `PriceGateway` đã chứng minh HTTP 503 thật được adapter phân loại chính xác thành `TemporaryCatalogException` chưa?

**Đáp án:** Chưa. Mockito chỉ mô phỏng loại exception theo test. Cần adapter/HTTP integration hoặc contract test để xác nhận mapping status/timeout và retry semantics thực.

## Ghi nhớ

**Kiểm thử retry bằng chuỗi kết quả có kiểm soát** bắt đầu từ việc định nghĩa rõ **lỗi nào được thử lại, số attempts tối đa, điều kiện dừng và backoff**. Trong Java 17/JUnit 5/Mockito, dùng `thenThrow(...).thenReturn(...)` để mô phỏng transient → success, `thenThrow(first, second, last)` để kiểm tra exhausted, `times(n)` để kiểm tra đúng lượt và `InOrder` để bảo vệ trình tự gateway → wait → gateway. Tiêm `RetryWaiter` hoặc dùng recording fake/`ArgumentCaptor` để xác minh delay **không ngủ thật**; bảo toàn interrupt, không retry lỗi validation/permanent và tránh stubbing thừa. Khi cần script có giới hạn chặt, dùng `thenAnswer` hoặc fake queue nhưng vẫn assert kết quả nghiệp vụ độc lập. **Không coi mock phản hồi thành công là bằng chứng I/O thật hoặc idempotency**: retry an toàn, deadline, timeouts và hành vi của hệ thống ngoài cần thiết kế và kiểm thử ở đúng tầng.
