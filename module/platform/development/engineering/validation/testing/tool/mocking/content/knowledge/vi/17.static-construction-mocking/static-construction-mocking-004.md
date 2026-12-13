# Quản lý phạm vi MockedStatic bằng try-with-resources

Trong chương **Static và khởi tạo** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta thực hành dùng **test double** và **Mockito** để cô lập phụ thuộc trong unit test Java. Phần lớn phụ thuộc nên được truyền qua constructor và thay bằng mock hoặc fake thông thường. Tuy nhiên, code kế thừa (*legacy code*) đôi khi gọi trực tiếp một phương thức `static`, chẳng hạn bộ sinh mã giao dịch, lấy thời gian hệ thống hoặc truy cập một tiện ích bên ngoài. Khi chưa thể sửa thiết kế ngay, **`Mockito.mockStatic(...)`** giúp thay phản hồi của phương thức tĩnh trong **một phạm vi giới hạn**.

Vấn đề quan trọng nhất không phải là cú pháp `mockStatic`, mà là **quản lý vòng đời**: static mock chỉ nên tồn tại trong đúng phần test cần nó, phải được đóng chắc chắn và không nên rò rỉ sang ca kiểm thử khác. Công cụ Java phù hợp nhất là **`try-with-resources`**, bởi `MockedStatic<T>` có thể được đóng như một tài nguyên.

> **Nguyên tắc:** tạo `MockedStatic` ngay trước khi cần, cấu hình, chạy SUT và `verify` trong khối `try`; sau dấu `}`, static mock đã đóng và hành vi bình thường của class được khôi phục cho luồng đó.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt mock instance thông thường với mock phương thức `static` bằng `MockedStatic<T>`.
2. Dùng `try (MockedStatic<T> mocked = Mockito.mockStatic(T.class)) { ... }` để bảo đảm đóng mock, kể cả khi test ném ngoại lệ.
3. Dùng `mocked.when(...)`, `mocked.verify(...)`, `mocked.verifyNoInteractions()` và `times(...)` trong đúng phạm vi.
4. Giải thích vì sao static mock chỉ tác động đến **luồng tạo nó**, các rủi ro khi code chạy bất đồng bộ và khi thử mở hai static mock của cùng class trong cùng luồng.
5. Nhận biết khi nào nên thay static mocking bằng **dependency injection**, `Clock`, nhà cung cấp mã định danh hoặc fake đơn giản để test bền khi refactor.

## 2. Static mock là gì và khác mock thông thường ra sao?

Với collaborator là interface:

```java
PaymentGateway payment = org.mockito.Mockito.mock(PaymentGateway.class);
when(payment.charge("REF-01", 250_000L)).thenReturn("TX-900");
```

Chỉ các lời gọi tới **instance `payment`** được Mockito điều khiển. Nhưng nếu SUT gọi `LegacyOrderIds.nextCode()` trực tiếp, không có instance collaborator nào để thay qua constructor. Mockito cung cấp:

```java
try (MockedStatic<LegacyOrderIds> ids =
             Mockito.mockStatic(LegacyOrderIds.class)) {

    ids.when(LegacyOrderIds::nextCode)
       .thenReturn("TEST-REF-001");

    // Lời gọi static của LegacyOrderIds trên luồng hiện tại
    // trong phạm vi này chịu cấu hình trên.
}
```

`MockedStatic<LegacyOrderIds>` là **đối tượng quản lý một phạm vi mock**, không phải một instance của `LegacyOrderIds`. Đối với test đồng bộ đang chạy trên cùng luồng, Mockito chặn các lời gọi static của class đó trong khi phạm vi còn hiệu lực.

| Thuộc tính | Mock instance | `MockedStatic<T>` |
| --- | --- | --- |
| Đối tượng được kiểm soát | Lời gọi trên một instance mock | Lời gọi `static` của một class trong phạm vi được kích hoạt |
| Cấu hình phản hồi | `when(mock.method()).thenReturn(...)` | `mocked.when(() -> Type.method()).thenReturn(...)` |
| Kiểm chứng lời gọi | `verify(mock).method(...)` | `mocked.verify(() -> Type.method())` |
| Vòng đời thường dùng | Mỗi phương thức test/fixture | **`try-with-resources`**, phạm vi ngắn và có đóng |
| Tác động lên các luồng khác | Có thể truy cập cùng mock nếu chia sẻ | Static mocking của Mockito **được quản lý theo luồng**; không tự lan sang worker thread |
| Khi nào ưu tiên | Phụ thuộc qua interface/constructor | Chỗ gọi static khó thay trong code kế thừa |

**Cần phân biệt:** một static mock không giống `Mockito.spy(...)`. Spy có thể chạy phương thức thật theo mặc định; static mock được tạo bằng `mockStatic(Type.class)` thông thường sử dụng **phản hồi mặc định của mock** cho lời gọi chưa stub, không mặc định chuyển mọi lời gọi về method thật.

## 3. Cơ chế đóng tài nguyên của `try-with-resources`

Java có cấu trúc:

```java
try (SomeAutoCloseable resource = openResource()) {
    // Thao tác khi tài nguyên đang mở.
}
// Java tự gọi resource.close() khi rời khỏi khối.
```

`MockedStatic<T>` có API `close()`, nên ta có thể viết:

```java
try (MockedStatic<LegacyOrderIds> ids =
             Mockito.mockStatic(LegacyOrderIds.class)) {
    ids.when(LegacyOrderIds::nextCode)
       .thenReturn("TEST-REF-001");

    assertEquals("TEST-REF-001", LegacyOrderIds.nextCode());
}
// Lời gọi static sau đây không còn chịu stubbing trên.
```

**Điều gì xảy ra khi rời khối `try`?**

- Chạy đến cuối khối bình thường: Java đóng tài nguyên.
- Có `return`, `break` hoặc exception trong khối: Java vẫn thực hiện `close()` trước khi chuyển điều khiển ra ngoài.
- Assertion trong test thất bại: `try-with-resources` vẫn cố đóng tài nguyên trong quá trình thoát khối.
- Nếu code tự tạo `MockedStatic` mà không đóng, static mock có thể còn hiệu lực trên luồng tạo nó, ảnh hưởng đến các test được thực thi tiếp theo trên cùng luồng.

Có thể hình dung:

```mermaid
flowchart TD
    A["Bắt đầu test"] --> B["Mở try (MockedStatic ...)"]
    B --> C["Cấu hình mocked.when(...)"]
    C --> D["Chạy SUT trong cùng luồng"]
    D --> E["Assert kết quả + mocked.verify(...)"]
    E --> F{"Rời khối try"}
    F -->|Bình thường| G["Đóng MockedStatic"]
    F -->|Ngoại lệ / assertion fail| G
    G --> H["Hành vi static thật được khôi phục cho luồng hiện tại"]
```

**Không nên** gọi `mocked.verify(...)` sau khi tài nguyên đã đóng. Tất cả stubbing và verification liên quan đến phạm vi static mock nên nằm **trong khối `try`**. Việc kiểm tra hành vi thật sau khi đóng là bước **riêng** và không dùng đối tượng `mocked` đã đóng.

### Ví dụ đối chứng vòng đời

Giả sử class tĩnh cung cấp mã định danh thật bắt đầu bằng `PROD-`:

```java
import java.util.UUID;

final class LegacyOrderIds {
    private LegacyOrderIds() {}

    static String nextCode() {
        return "PROD-" + UUID.randomUUID();
    }
}
```

Với static mock:

```java
try (MockedStatic<LegacyOrderIds> ids =
             Mockito.mockStatic(LegacyOrderIds.class)) {
    ids.when(LegacyOrderIds::nextCode)
       .thenReturn("TEST-REF-001");

    assertEquals("TEST-REF-001", LegacyOrderIds.nextCode());
    ids.verify(LegacyOrderIds::nextCode);
}

String realCode = LegacyOrderIds.nextCode();
assertTrue(realCode.startsWith("PROD-"));
```

Khẳng định cuối không yêu cầu biết giá trị `UUID` ngẫu nhiên; nó chỉ chứng minh lời gọi sau khối `try` trở lại triển khai thật, không còn nhận `TEST-REF-001`. Đây là **mẫu minh họa API**; ví dụ unit test đầy đủ với SUT nằm bên dưới.

## 4. Ví dụ Java: SUT có lời gọi static kế thừa

Giả sử `OrderSubmissionService` là SUT: xác thực yêu cầu, tạo mã tham chiếu qua class tĩnh cũ, yêu cầu thu tiền rồi phát sự kiện. Ta chưa thể thay `LegacyOrderIds.nextCode()` bằng dependency injection trong lần bảo trì hiện tại, nhưng vẫn muốn kiểm thử **SUT thật** mà không phụ thuộc mã ngẫu nhiên.

Các kiểu Java 17 sau có thể đặt ở những file riêng cùng package:

```java
import java.util.UUID;

final class LegacyOrderIds {
    private LegacyOrderIds() {}

    static String nextCode() {
        return "PROD-" + UUID.randomUUID();
    }
}

interface PaymentGateway {
    String charge(String reference, long amountVnd);
}

interface SubmissionPublisher {
    void publish(OrderSubmitted event);
}

record OrderSubmitted(
        String reference,
        String customerId,
        long amountVnd,
        String transactionId) {}

final class OrderSubmissionService {
    private final PaymentGateway payment;
    private final SubmissionPublisher publisher;

    OrderSubmissionService(
            PaymentGateway payment,
            SubmissionPublisher publisher) {
        this.payment = payment;
        this.publisher = publisher;
    }

    OrderSubmitted submit(String customerId, long amountVnd) {
        if (customerId == null || customerId.isBlank()
                || amountVnd <= 0) {
            throw new IllegalArgumentException("Invalid submission");
        }

        String reference = LegacyOrderIds.nextCode();
        String transactionId = payment.charge(reference, amountVnd);

        OrderSubmitted event = new OrderSubmitted(
                reference, customerId, amountVnd, transactionId);
        publisher.publish(event);
        return event;
    }
}
```

**Những điều chúng ta muốn chứng minh:**

- Khi đầu vào hợp lệ, SUT sử dụng **mã tham chiếu được sinh**, yêu cầu thu **đúng số tiền**, rồi phát sự kiện chứa **đúng dữ liệu**.
- Khi đầu vào không hợp lệ, SUT từ chối **trước** lời gọi tạo mã và không gọi payment/publisher.
- Khi cổng thanh toán báo lỗi, SUT không phát sự kiện thành công.
- Không test lại thuật toán sinh `UUID` của Java; chỉ điều khiển giá trị được cung cấp cho SUT.

`LegacyOrderIds` là đối tượng thay thế tạm thời ở **điểm nối khó sửa**. Các collaborator có interface (`PaymentGateway`, `SubmissionPublisher`) vẫn nên là mock thông thường, không biến toàn bộ hệ thống thành static mock.

## 5. JUnit 5 + Mockito: ví dụ hoàn chỉnh với try-with-resources

Giả sử dự án có JUnit Jupiter, `mockito-core` và `mockito-junit-jupiter` phù hợp phiên bản Mockito hỗ trợ static mocking. Tạo `OrderSubmissionServiceTest.java` cùng package với các kiểu trên:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.MockedStatic;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class OrderSubmissionServiceTest {
    @Mock PaymentGateway payment;
    @Mock SubmissionPublisher publisher;

    private OrderSubmissionService sut;

    @BeforeEach
    void setUp() {
        sut = new OrderSubmissionService(payment, publisher);
    }

    @Test
    void publishesEventWithControlledReferenceAndClosesScope() {
        // Arrange: MockedStatic chỉ tồn tại trong khối try này.
        try (MockedStatic<LegacyOrderIds> ids =
                     mockStatic(LegacyOrderIds.class)) {
            ids.when(LegacyOrderIds::nextCode)
               .thenReturn("TEST-REF-001");
            when(payment.charge("TEST-REF-001", 250_000L))
                    .thenReturn("TX-900");

            // Act: chạy SUT thật trên cùng luồng.
            OrderSubmitted actual = sut.submit("C-7", 250_000L);

            // Assert: đầu ra và các tác dụng phụ có ý nghĩa.
            OrderSubmitted expected = new OrderSubmitted(
                    "TEST-REF-001", "C-7", 250_000L, "TX-900");
            assertEquals(expected, actual);
            verify(payment).charge("TEST-REF-001", 250_000L);
            verify(publisher).publish(expected);

            // Verify static phải thực hiện trước khi đóng.
            ids.verify(LegacyOrderIds::nextCode);
        }

        // Static mock đã đóng; lời gọi thật hoạt động trở lại.
        assertTrue(LegacyOrderIds.nextCode().startsWith("PROD-"));
    }

    @Test
    void rejectsInvalidInputBeforeCallingStaticOrGateways() {
        try (MockedStatic<LegacyOrderIds> ids =
                     mockStatic(LegacyOrderIds.class)) {
            // Arrange: không cần stub vì SUT phải dừng trước bước sinh mã.

            // Act + Assert
            assertThrows(IllegalArgumentException.class,
                    () -> sut.submit("   ", 250_000L));

            // Không tạo mã, không thu tiền, không phát sự kiện.
            ids.verifyNoInteractions();
            verifyNoInteractions(payment, publisher);
        }
    }

    @Test
    void paymentFailureBlocksPublishingAndReleasesStaticScope() {
        try (MockedStatic<LegacyOrderIds> ids =
                     mockStatic(LegacyOrderIds.class)) {
            ids.when(LegacyOrderIds::nextCode)
               .thenReturn("TEST-REF-002");
            when(payment.charge("TEST-REF-002", 250_000L))
                    .thenThrow(
                            new IllegalStateException("Payment unavailable"));

            // SUT phải truyền lỗi ra cho bên gọi.
            assertThrows(IllegalStateException.class,
                    () -> sut.submit("C-7", 250_000L));

            // Lời gọi sinh mã và charge đã được thử;
            // không được phát sự kiện báo thành công.
            ids.verify(LegacyOrderIds::nextCode);
            verify(payment).charge("TEST-REF-002", 250_000L);
            verifyNoInteractions(publisher);
        }

        // Cả khi kịch bản được kiểm tra là lỗi, try vẫn đóng.
        assertTrue(LegacyOrderIds.nextCode().startsWith("PROD-"));
    }
}
```

### Đọc test đầu tiên theo Arrange–Act–Assert

1. **Arrange:** `mockStatic(LegacyOrderIds.class)` mở phạm vi; `ids.when(LegacyOrderIds::nextCode).thenReturn(...)` quy định mã cố định. `when(payment.charge(...)).thenReturn(...)` điều khiển phản hồi của cổng thu tiền.
2. **Act:** `sut.submit(...)` chạy logic thật và gọi `LegacyOrderIds.nextCode()` trong **cùng luồng** mà test đã mở static mock.
3. **Assert:** `assertEquals` kiểm tra record `OrderSubmitted`; `verify(payment)` và `verify(publisher)` bảo vệ các tác dụng phụ quan trọng; `ids.verify(...)` kiểm tra lời gọi static trong phạm vi.
4. **Đóng:** khi khối `try` kết thúc, Java gọi `close()` của `MockedStatic` và phép gọi `LegacyOrderIds.nextCode()` lại sử dụng triển khai thật.

**Điểm tinh tế:** `ids.verify(LegacyOrderIds::nextCode)` mặc định kiểm tra một lần, không cần `times(1)`. Nhưng số lần sinh mã chỉ nên được xem là hợp đồng nếu điều đó thực sự quan trọng. Trong kịch bản checkout, việc thu đúng tiền và gửi đúng sự kiện thường đáng bảo vệ hơn việc đếm mọi helper nội bộ.

### Tại sao test lỗi vẫn dùng try-with-resources?

Test thứ ba dùng `assertThrows(...)` để bắt lỗi **do SUT phát ra**. Nếu bất kỳ assertion nào fail hoặc một exception bất ngờ thoát khỏi khối `try`, cơ chế `try-with-resources` vẫn bảo đảm tài nguyên được đóng khi rời khối. Điều này tránh một ca test lỗi kéo theo nhiều ca sau bị lỗi vì trạng thái mocking còn tồn tại.

## 6. Cú pháp stubbing và verification của MockedStatic

Một static mock có API riêng:

```java
try (MockedStatic<LegacyOrderIds> ids =
             mockStatic(LegacyOrderIds.class)) {

    // Stubbing: verification-lambda biểu diễn lời gọi static.
    ids.when(() -> LegacyOrderIds.nextCode())
       .thenReturn("TEST-REF-003");

    // Tương đương với method reference khi không có tham số:
    // ids.when(LegacyOrderIds::nextCode).thenReturn("TEST-REF-003");

    String result = LegacyOrderIds.nextCode();

    assertEquals("TEST-REF-003", result);
    ids.verify(() -> LegacyOrderIds.nextCode());
}
```

Ở đây, `ids.when(...)` **khác** `Mockito.when(...)` trên instance mock: hàm lambda hoặc method reference cung cấp **mô tả lời gọi static** để Mockito ghi nhận. Đừng viết `when(LegacyOrderIds.nextCode()).thenReturn(...)` rồi nghĩ đó là cách quản lý static mock; cú pháp ấy vừa không dùng đối tượng `MockedStatic`, vừa khó diễn đạt đúng phạm vi quản lý.

### Khi phương thức static có đối số

Dùng lambda để diễn đạt lời gọi có tham số. Ví dụ API của một lớp kế thừa:

```java
final class LegacyZoneFees {
    private LegacyZoneFees() {}

    static long feeFor(String zone, int weightKg) {
        return "CITY".equals(zone)
                ? weightKg * 7_000L
                : weightKg * 15_000L;
    }
}
```

Một đoạn minh họa cú pháp:

```java
try (MockedStatic<LegacyZoneFees> fees =
             mockStatic(LegacyZoneFees.class)) {
    fees.when(() -> LegacyZoneFees.feeFor("CITY", 2))
        .thenReturn(99_000L);

    assertEquals(99_000L, LegacyZoneFees.feeFor("CITY", 2));
    fees.verify(() -> LegacyZoneFees.feeFor("CITY", 2));
}
```

**Lưu ý:** đây chỉ là ví dụ về API static mocking. Test trên xác nhận phản hồi đã stub chứ **không chạy một SUT có logic nghiệp vụ**, nên không nên coi đó là bài kiểm thử đầy đủ cho quy tắc tính phí. Trong test thực tế, lời gọi `feeFor(...)` phải xuất phát từ SUT thật.

Có thể sử dụng argument matcher trong lambda khi phù hợp:

```java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;

try (MockedStatic<LegacyZoneFees> fees =
             mockStatic(LegacyZoneFees.class)) {
    fees.when(() -> LegacyZoneFees.feeFor(eq("CITY"), anyInt()))
        .thenReturn(20_000L);

    // Giả sử SUT đã gọi LegacyZoneFees.feeFor("CITY", 3).
    fees.verify(() -> LegacyZoneFees.feeFor(eq("CITY"), anyInt()));
}
```

Đây là **trích đoạn cho một test có lời gọi SUT tương ứng**, không phải test độc lập. Quy tắc matcher giống Mockito thông thường: nếu một đối số dùng matcher, các đối số còn lại trong **cùng lời gọi** cũng phải dùng matcher như `eq(...)`. Tránh matcher quá rộng: nếu hợp đồng yêu cầu đúng khối lượng, hãy dùng giá trị cụ thể.

### Kiểm chứng số lần

`MockedStatic.verify(...)` có biến thể nhận `VerificationMode`:

```java
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.never;

// Đặt bên trong phạm vi try và sau khi đã chạy SUT.
ids.verify(LegacyOrderIds::nextCode, times(1));

// Nếu SUT phải từ chối đầu vào trước khi sinh mã:
ids.verify(LegacyOrderIds::nextCode, never());

// Khi muốn cấm mọi lời gọi static trên class trong phạm vi:
ids.verifyNoInteractions();
```

`ids.verifyNoInteractions()` chỉ có ý nghĩa nếu bạn muốn khẳng định **không phương thức tĩnh nào** trên class mock được gọi trong phạm vi ấy. Nếu chỉ cần cấm một phương thức, `never()` thể hiện đúng mức ràng buộc hơn. `verifyNoMoreInteractions()` cũng có sẵn để phát hiện lời gọi chưa được verify, nhưng không nên dùng đại trà vì rất dễ làm test phụ thuộc vào chi tiết triển khai.

## 7. Cạm bẫy: static mock không chỉ thay phương thức đã stub

Khi mở `mockStatic(LegacyOrderIds.class)`, về nguyên tắc Mockito kiểm soát **các phương thức static của class ấy** trong phạm vi, không chỉ đúng một phương thức `nextCode()`. Với cách tạo mock mặc định, các static method chưa stub thường trả **giá trị mặc định của Mockito** thay vì chạy triển khai thật:

| Kiểu trả về của static method chưa stub | Ví dụ phản hồi mặc định thường gặp |
| --- | --- |
| `boolean` | `false` |
| `int`, `long`, các số nguyên thủy | `0`, `0L` tương ứng |
| Kiểu tham chiếu như `String` | Thường `null` (tùy default answer/cấu hình) |
| `void` | Không làm gì |

Vì vậy, một helper khác trong cùng class có thể trả dữ liệu không ngờ khi static mock đang mở, ngay cả khi test chỉ muốn stub `nextCode`. Đây là lý do nên **giới hạn khối `try` nhỏ nhất có thể** và cân nhắc giải pháp thiết kế thay thế.

Mockito có thể hỗ trợ cấu hình default answer như `CALLS_REAL_METHODS`, nhưng điều đó khiến các static method chưa stub **chạy mã thật**, có thể tạo I/O hoặc tác dụng phụ; cần hiểu rõ rủi ro. Đừng dùng chế độ gọi thật như cách mặc định để né vấn đề thiếu stubbing.

## 8. Ranh giới theo luồng và các ca test song song

Điểm quan trọng khi dùng `MockedStatic` là **static mock của Mockito được quản lý theo luồng tạo ra nó**. Điều này khác với việc “thay class toàn cục mãi mãi”:

- Test mở `MockedStatic` trên luồng A; lời gọi static xảy ra trên **luồng A** trong khi phạm vi còn hiệu lực sẽ được mock.
- Nếu SUT chuyển việc sang một worker thread B, lời gọi static trên **B** thường không chịu cấu hình của phạm vi A.
- Đóng phạm vi ở A khôi phục hành vi static bình thường cho A. Không nên mang đối tượng `MockedStatic` sang luồng khác để dùng hoặc đóng.
- Hai test chạy song song trên các luồng khác nhau có thể có các phạm vi static mock độc lập, nhưng không nên suy ra điều đó làm mọi test có trạng thái toàn cục khác trở nên an toàn.

```mermaid
flowchart TB
    A["JUnit test — Thread A"] --> B["try (MockedStatic<LegacyOrderIds>)"]
    B --> C["SUT gọi nextCode() trên A"]
    C --> D["Nhận TEST-REF-001"]
    B -. "SUT giao việc" .-> E["Worker — Thread B"]
    E --> F["Gọi nextCode() trên B"]
    F --> G["Thường nhận PROD-... từ method thật"]
```

### Sai lầm với tác vụ bất đồng bộ

Giả sử SUT gọi `CompletableFuture.supplyAsync(LegacyOrderIds::nextCode)` trên một executor khác. Static mocking được bật trong khối `try` của luồng test **không bảo đảm** worker thread dùng mã giả lập. Việc thêm `Thread.sleep(...)` để “cho mock kịp chạy” không giải quyết ranh giới theo luồng.

Cách phù hợp hơn là **tiêm dependency** (ví dụ `Supplier<String>` hoặc interface `ReferenceIdGenerator`) vào SUT, hoặc dùng executor có thể điều khiển được trong unit test. Với bài toán concurrency, cần kiểm thử cách chuyển giao tác vụ và hoàn thành một cách xác định.

### Hai phạm vi cùng class trên một luồng

Tránh mở một static mock thứ hai cho **cùng class** trong khi phạm vi thứ nhất còn đang hoạt động trên cùng luồng:

```java
try (MockedStatic<LegacyOrderIds> first =
             mockStatic(LegacyOrderIds.class)) {
    // Không nên mở thêm MockedStatic<LegacyOrderIds> ở đây:
    // try (MockedStatic<LegacyOrderIds> second =
    //              mockStatic(LegacyOrderIds.class)) { ... }
}
```

Trong Mockito, thao tác đó thường bị từ chối với thông báo rằng static mocking của class đã được đăng ký trong thread hiện tại. Nếu cần thay đổi phản hồi trong cùng test, hãy cấu hình lại trên **cùng đối tượng `first`**, hoặc kết thúc phạm vi đầu tiên rồi mở phạm vi mới trong một khối `try` tiếp theo.

## 9. Khi test thất bại: tránh làm rò rỉ phạm vi

Một số anti-pattern thường gặp:

### 9.1. Tạo nhưng quên đóng

```java
// KHÔNG NÊN:
MockedStatic<LegacyOrderIds> ids =
        mockStatic(LegacyOrderIds.class);
ids.when(LegacyOrderIds::nextCode)
   .thenReturn("TEST-REF-001");

// Nếu test kết thúc ở đây, phạm vi chưa được đóng.
// Các test kế tiếp trên cùng luồng có thể bị ảnh hưởng.
```

Thay bằng:

```java
try (MockedStatic<LegacyOrderIds> ids =
             mockStatic(LegacyOrderIds.class)) {
    ids.when(LegacyOrderIds::nextCode)
       .thenReturn("TEST-REF-001");
    // Chạy SUT và kiểm tra trong này.
}
```

### 9.2. Đóng thủ công không có finally

```java
// Kém an toàn hơn:
MockedStatic<LegacyOrderIds> ids =
        mockStatic(LegacyOrderIds.class);

// Nếu assertion ném lỗi trước dòng close thì close không được gọi.
assertEquals("TEST-REF-001", LegacyOrderIds.nextCode());
ids.close();
```

Dòng `assertEquals` ở phản ví dụ chưa stub mã tham chiếu, nhưng trọng tâm là **luồng điều khiển**: bất kỳ lỗi nào trước `close()` đều làm bỏ qua lệnh đóng. Dùng `try-with-resources` hoặc, trong hạ tầng đặc biệt, `try/finally` đúng cách.

### 9.3. Mở static mock trong `@BeforeAll` rồi giữ qua nhiều test

Phạm vi quá rộng làm tăng rủi ro: một số test chạy trên luồng khác; thay đổi thứ tự thực thi có thể tạo hiện tượng khó đoán; nội dung stubbing/tương tác của nhiều test bị trộn; nếu bỏ lỡ cleanup sẽ rò rỉ. **Mặc định ưu tiên phạm vi cục bộ trong từng phương thức `@Test`**.

Nếu thật sự phải dùng fixture phức tạp, cần bảo đảm đóng trên đúng luồng và cô lập từng test; khi khó bảo đảm những điều ấy, đó thường là dấu hiệu nên cải thiện thiết kế để thay static dependency bằng instance collaborator.

### 9.4. Dùng static mock để kiểm tra implementation thay vì hợp đồng

Một test như:

```java
ids.verify(LegacyOrderIds::nextCode);
ids.verifyNoMoreInteractions();
```

có thể quá chặt nếu việc gọi chính xác một helper static không thuộc hợp đồng mà chỉ là chi tiết bên trong. Với checkout, câu hỏi quan trọng hơn là: **mã tham chiếu nào được đưa vào payment, khoản tiền có đúng, sự kiện có đúng và nhánh lỗi có chặn phát sự kiện hay không**.

Dùng `ids.verify(...)` khi mục đích là chứng minh nguồn sinh mã được dùng hoặc bảo vệ hành vi không được phép gọi. Không thêm `verifyNoMoreInteractions()` cho mọi test chỉ vì nó tồn tại.

### 9.5. Mock static API cốt lõi hoặc class khó instrument

Hạn chế mock static những class nền tảng như `System`, `Thread`, class tải lớp hoặc các API mà chính JVM/Mockito cần dùng. Static mocking dựa trên cơ chế instrumentation, có thể không hỗ trợ hoặc có thể gây vòng lặp/khởi tạo không an toàn trên một số class.

Với thời gian, **tiêm `java.time.Clock`** tốt hơn mock `LocalDateTime.now()`. Với mã định danh, tiêm `Supplier<String>` hoặc `ReferenceIdGenerator` tốt hơn mock trực tiếp `UUID.randomUUID()`. Với I/O bên ngoài, tạo **interface gateway** rồi mock instance.

## 10. Lưu ý về phiên bản và môi trường Mockito

Static mocking không phải API được hỗ trợ ở mọi phiên bản và mọi môi trường chạy:

- Các phiên bản Mockito hiện đại sử dụng **inline mock maker** để hỗ trợ static mocking; trong Mockito 5, inline mock maker là cấu hình mặc định ở các môi trường JVM được hỗ trợ.
- Với một số bản Mockito cũ hơn, dự án cần cấu hình mock maker thích hợp (có thời điểm sử dụng artifact `mockito-inline`) thay vì chỉ có mock maker dạng subclass. **Không sao chép một phụ thuộc phiên bản cũ mà không kiểm tra cấu hình hiện tại**.
- Trên một số môi trường JVM, container, Android hoặc khi có hạn chế agent/instrumentation, static mocking có thể không được hỗ trợ hoặc cần cấu hình bổ sung.
- Khi `mockStatic` báo lỗi không hỗ trợ, đọc thông báo về mock maker/JVM và cấu hình dự án. Đừng cố lách vấn đề bằng cách giữ static mock không được đóng hoặc mock thêm nhiều class nền tảng.

Các ví dụ trong bài giả định Java 17, JUnit 5 và một cấu hình Mockito/JVM **có hỗ trợ `MockedStatic`**. Đây là tài liệu hướng dẫn kỹ thuật, không tự thay thế việc dự án xác minh phiên bản thư viện và môi trường chạy thực tế.

## 11. So sánh với mock khởi tạo đối tượng

Tên chương đề cập cả **static** và **khởi tạo**. Mockito cũng có API liên quan tới constructor, ví dụ `Mockito.mockConstruction(Type.class)` với đối tượng phạm vi `MockedConstruction<T>`. Hai nhu cầu có điểm chung là phải **đóng phạm vi** bằng `try-with-resources`, nhưng chúng **không giống nhau**:

| Công cụ | Can thiệp vào đâu? | Ví dụ cần cân nhắc |
| --- | --- | --- |
| `MockedStatic<T>` | Lời gọi tới phương thức `static` của class `T`. | `LegacyOrderIds.nextCode()`. |
| `MockedConstruction<T>` | Việc tạo đối tượng mới `new T(...)` trong phạm vi. | Code kế thừa tự tạo client mà không tiêm phụ thuộc. |
| Mock interface qua constructor | Phụ thuộc instance truyền vào SUT. | `new OrderSubmissionService(payment, publisher)`. |

Ví dụ định dạng phạm vi constructor mocking:

```java
// Minh họa cú pháp; LegacyClient và SUT sử dụng nó
// cần được định nghĩa theo dự án thực tế.
try (MockedConstruction<LegacyClient> clients =
             Mockito.mockConstruction(LegacyClient.class)) {
    // Khi SUT tạo new LegacyClient(...) trên luồng này,
    // Mockito có thể cung cấp instance mock trong phạm vi.
    // clients.constructed() cho phép xem các instance đã được tạo.
}
```

Đây là **mẫu API, không phải test biên dịch độc lập** vì `LegacyClient` chưa được định nghĩa trong bài. Mục tiêu `menuLevel2` của bài này là **quản lý `MockedStatic`**; constructor mocking chỉ được nhắc để tránh nhầm hai cơ chế.

Cả hai đều là công cụ xử lý điểm nối khó kiểm thử trong code kế thừa. Về lâu dài, **constructor injection/factory injection** thường tạo code và test dễ hiểu hơn.

## 12. Thay thế tốt hơn: tiêm nguồn tạo mã tham chiếu

Khi có quyền refactor, ta có thể bỏ lời gọi static cứng khỏi `OrderSubmissionService` bằng một interface:

```java
interface ReferenceIdGenerator {
    String nextCode();
}

final class UuidReferenceIdGenerator
        implements ReferenceIdGenerator {
    @Override
    public String nextCode() {
        return "PROD-" + java.util.UUID.randomUUID();
    }
}
```

Sau đó SUT nhận dependency:

```java
final class OrderSubmissionService {
    private final ReferenceIdGenerator ids;
    private final PaymentGateway payment;
    private final SubmissionPublisher publisher;

    OrderSubmissionService(
            ReferenceIdGenerator ids,
            PaymentGateway payment,
            SubmissionPublisher publisher) {
        this.ids = ids;
        this.payment = payment;
        this.publisher = publisher;
    }

    OrderSubmitted submit(String customerId, long amountVnd) {
        if (customerId == null || customerId.isBlank()
                || amountVnd <= 0) {
            throw new IllegalArgumentException("Invalid submission");
        }

        String reference = ids.nextCode();
        String transactionId = payment.charge(reference, amountVnd);
        OrderSubmitted result = new OrderSubmitted(
                reference, customerId, amountVnd, transactionId);
        publisher.publish(result);
        return result;
    }
}
```

**Lưu ý:** đây là **phiên bản thay thế** cho `OrderSubmissionService` ở mục 4, không được khai báo hai lớp trùng tên trong cùng một source file/package khi biên dịch. `OrderSubmitted`, `PaymentGateway` và `SubmissionPublisher` được dùng lại từ phần trước.

Unit test khi ấy không cần `MockedStatic`:

```java
ReferenceIdGenerator ids = mock(ReferenceIdGenerator.class);
PaymentGateway payment = mock(PaymentGateway.class);
SubmissionPublisher publisher = mock(SubmissionPublisher.class);

when(ids.nextCode()).thenReturn("TEST-REF-001");
when(payment.charge("TEST-REF-001", 250_000L))
        .thenReturn("TX-900");

OrderSubmissionService sut =
        new OrderSubmissionService(ids, payment, publisher);

OrderSubmitted result = sut.submit("C-7", 250_000L);

assertEquals("TEST-REF-001", result.reference());
verify(payment).charge("TEST-REF-001", 250_000L);
verify(publisher).publish(result);
```

Đoạn này là phần thân phương thức test, giả sử đã import các API JUnit/Mockito tương ứng. **Lợi ích chính** không phải ít dòng hơn ở mọi trường hợp, mà là loại bỏ việc instrument một class static, loại bỏ rủi ro rò rỉ phạm vi và cho phép test ổn định hơn khi chạy nhiều luồng. Việc tạo mã bằng `UUID` chỉ còn nằm trong một adapter nhỏ có thể kiểm thử độc lập.

Trong các hệ thống đơn giản hơn, `java.util.function.Supplier<String>` cũng có thể dùng làm nguồn cấp mã tham chiếu mà không cần tạo interface riêng, miễn là tên và hợp đồng đủ rõ.

## 13. Quy trình viết test với MockedStatic

Trước khi dùng static mock, hãy đi theo trình tự:

1. **Xác định lý do:** Có thực sự là static dependency không thay được ngay? Nếu có thể inject interface/`Clock`, ưu tiên cách đó.
2. **Chọn một class và một phạm vi hẹp:** chỉ mock `LegacyOrderIds` trong kịch bản thật sự cần kiểm soát mã tham chiếu.
3. **Mở `try-with-resources`:** `try (MockedStatic<Type> mocked = mockStatic(Type.class)) { ... }`.
4. **Cấu hình stub có chủ đích:** dùng `mocked.when(Type::staticMethod).thenReturn(value)`. Với đối số, dùng lambda `() -> Type.method(args)`.
5. **Chạy SUT thật trong khối `try` và trên cùng luồng:** đừng chỉ gọi static method trực tiếp để chứng minh Mockito trả giá trị đã stub.
6. **Assert kết quả rồi verify tương tác quan trọng:** có thể kết hợp `verify(payment)`, `verify(publisher)` và `mocked.verify(...)`.
7. **Ra khỏi khối `try` để đóng:** không giữ `MockedStatic` ở field dùng chung hay gọi `verify` sau khi đóng.
8. **Đánh giá khả năng refactor:** khi có thời gian, thay static call bằng một collaborator có thể inject để giảm độ phụ thuộc vào cơ chế instrument.

## 14. Bài tập tự kiểm tra

**Bài 1.** Vì sao cấu trúc sau có nguy cơ khiến các test sau thất bại?

```java
MockedStatic<LegacyOrderIds> ids =
        mockStatic(LegacyOrderIds.class);
ids.when(LegacyOrderIds::nextCode).thenReturn("TEST-REF-001");
// Không có ids.close().
```

**Gợi ý:** Static mock có thể vẫn đăng ký trên luồng hiện tại sau khi ca test kết thúc, làm các lời gọi tiếp theo nhận dữ liệu giả hoặc làm Mockito từ chối mở một static mock khác cho cùng class. Đặt nó trong `try-with-resources`.

**Bài 2.** Trong khối `try`, SUT tạo mã bằng `LegacyOrderIds.nextCode()`. Bạn dùng API nào để kiểm tra lời gọi static đã xảy ra?

**Đáp án:** `ids.verify(LegacyOrderIds::nextCode)`, đặt **trước khi rời** khối `try`. Muốn kiểm tra đúng hai lần: `ids.verify(LegacyOrderIds::nextCode, times(2))`.

**Bài 3.** Khi đầu vào sai, SUT phải dừng trước bước tạo mã. Nên kiểm tra thế nào?

**Gợi ý:** `assertThrows(IllegalArgumentException.class, ...)`, `ids.verifyNoInteractions()` trên class static đang mock và `verifyNoInteractions(payment, publisher)` cho các gateway chưa được phép gọi.

**Bài 4.** Một test mở `MockedStatic` trên luồng chính, nhưng SUT gọi phương thức static trong `CompletableFuture.supplyAsync(...)`. Có thể mặc định kỳ vọng stub trên luồng chính cũng áp dụng ở worker thread không?

**Đáp án:** Không. Phạm vi của Mockito static mock được quản lý theo luồng; cần thiết kế một dependency có thể inject hoặc kiểm soát thực thi bất đồng bộ thay vì giả định mock truyền qua luồng.

**Bài 5.** Vì sao `mockStatic(LegacyOrderIds.class)` có thể khiến một static helper **khác** trong class trả `null` hoặc giá trị mặc định?

**Đáp án:** Static mock quản lý cả class trong phạm vi, không chỉ phương thức đã stub. Những method chưa stub thông thường dùng default answer của Mockito, không chạy logic thật.

**Bài 6.** Khi `ids.when(LegacyOrderIds::nextCode).thenReturn("TEST")` đã cấu hình, test kết thúc khối `try` rồi gọi `ids.verify(...)`. Điều đó đúng không?

**Đáp án:** Không. `ids` đã đóng, không nên tiếp tục thao tác với phạm vi. Hãy verify trước khi rời khối.

**Bài 7.** Một dự án mới có thể truyền `ReferenceIdGenerator` vào constructor. Có nên chọn static mocking chỉ vì ngắn hơn một đoạn code không?

**Đáp án:** Thông thường không. Constructor injection làm phụ thuộc rõ ràng, tránh cần instrument static, hỗ trợ test song song và có tính bảo trì tốt hơn. Static mocking hữu ích nhất cho mã kế thừa chưa thể refactor.

**Bài 8.** Phân biệt `MockedStatic` và `MockedConstruction` theo hành vi bị thay thế.

**Đáp án:** `MockedStatic` kiểm soát lời gọi **phương thức static**; `MockedConstruction` kiểm soát **việc khởi tạo bằng constructor** trong phạm vi. Cả hai có vòng đời cần đóng và không thay thế việc thiết kế dependency injection hợp lý.

## Ghi nhớ

**`MockedStatic` phải được quản lý như một tài nguyên có vòng đời hữu hạn.** Mở bằng `try (MockedStatic<T> mocked = mockStatic(T.class))`, stub bằng `mocked.when(...)`, chạy SUT/`verify` trong khối và để Java tự `close()` khi thoát, kể cả khi test thất bại. Static mocking của Mockito được quản lý **theo luồng**; nó không tự áp dụng cho worker thread và có thể làm thay đổi phản hồi của các static method khác trong cùng class khi phạm vi còn mở. Hãy dùng công cụ này có chủ đích cho điểm nối khó sửa của code kế thừa, đồng thời ưu tiên **đưa phụ thuộc qua constructor hoặc interface** khi có thể để unit test Java ổn định, dễ đọc và ít vỡ khi refactor.
