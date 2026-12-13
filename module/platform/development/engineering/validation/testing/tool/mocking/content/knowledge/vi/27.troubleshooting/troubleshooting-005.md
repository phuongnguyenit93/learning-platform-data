# MissingMethodInvocationException và lời gọi không hợp lệ trong `when`

## Mục tiêu học tập

Khi học Mockito, cú pháp `when(...).thenReturn(...)` có vẻ đơn giản, nhưng một lỗi phổ biến là đặt **một giá trị hoặc lời gọi không thuộc Mockito mock** vào `when`. Mockito có thể ném `MissingMethodInvocationException` với thông điệp rằng `when()` cần nhận một **lời gọi phương thức trên mock**. Chỉ thêm `when` trước một phương thức Java không làm phương thức đó trở thành mock.

Trong chương **Chẩn đoán lỗi** thuộc module thực hành test double và Mockito cho unit test Java, bài này giúp bạn:

- Hiểu **Mockito cần ghi nhận điều gì** khi thực thi `when(mock.method(args))`.
- Tạo được ví dụ tái hiện `MissingMethodInvocationException` và sửa nó bằng cách mock **đúng dependency**.
- Phân biệt lỗi gọi trên **object thật**, **fake**, lời gọi `static`, phương thức `void`, hoặc test chưa khởi tạo `@Mock`.
- Hiểu bẫy `when(spy.method())` có thể chạy **method thật**, và chọn `doReturn(...).when(spy)` khi cần.
- Phân biệt `MissingMethodInvocationException` với `NullPointerException`, `InvalidUseOfMatchersException`, `WrongTypeOfReturnValue`, `UnfinishedStubbingException` và `UnnecessaryStubbingException`.
- Dùng `Mockito.mockingDetails(...)`, JUnit 5 `MockitoExtension` và kiểm tra đường đi Arrange–Act–Assert để chẩn đoán có phương pháp.
- Xác định khi nào cần `MockedStatic`, khi nào không nên mock `final`/private hay dùng Mockito cho thiết kế khó test.
- Giữ **SUT thật**, stub collaborator vừa đủ, assert kết quả nghiệp vụ và verify đúng những side effect quan trọng.

Các ví dụ chính dùng **Java 17+, JUnit Jupiter (JUnit 5), Mockito**. Hành vi hỗ trợ `final` và static mocking còn phụ thuộc MockMaker, phiên bản và khả năng instrumentation của môi trường JVM.

## 1. Dấu hiệu nhận biết lỗi

Một stack trace thường có dạng:

```text
org.mockito.exceptions.misusing.MissingMethodInvocationException:
when() requires an argument which has to be
'a method call on a mock'.
```

Phần mô tả bổ sung của Mockito có thể đề cập các method đặc biệt như `final`, `private`, `equals()`, `hashCode()`, hoặc việc gọi một phương thức trên **đối tượng không phải mock**. Nội dung chính xác của thông báo có thể khác giữa các phiên bản.

**Ý nghĩa cốt lõi:** tại thời điểm Mockito xử lý `when(...)`, nó **không tìm thấy một lời gọi mock hợp lệ** để gắn cấu hình stubbing.

Điều này không đồng nghĩa rằng:

- Java không tìm thấy phương thức cần gọi.
- Tên phương thức đã bị viết sai trong source code.
- SUT chưa gọi dependency đủ lần trong pha Act.
- Một test verification `verify(...)` đã thất bại.
- Mọi class `final` trên Mockito hiện đại đều không mock được.

Hãy phân biệt **stubbing thất bại trong Arrange** với **logic SUT thất bại trong Act** trước khi sửa.

## 2. Mô hình tư duy đúng cho `when`

Cú pháp hợp lệ phổ biến:

```java
when(catalog.priceCents("SKU-7")).thenReturn(2_500L);
```

Nếu `catalog` là một Mockito mock và `priceCents` là lời gọi có thể được mock, quá trình khái quát là:

```text
Mockito tạo mock PriceCatalog
             ↓
Đánh giá đối số của when(...)
             ↓
catalog.priceCents("SKU-7") được Mockito intercept
             ↓
Mockito ghi nhận lời gọi mock vừa xảy ra
             ↓
when(...) gắn OngoingStubbing với lời gọi đã ghi
             ↓
thenReturn(2_500L) khai báo câu trả lời giả
             ↓
SUT gọi mock trong pha Act → nhận 2_500L
```

Trong Java, **đối số của một method được đánh giá trước khi method đó được gọi**. Nghĩa là trong biểu thức:

```java
when(someExpression()).thenReturn(value);
```

`someExpression()` đã được thực thi **trước khi `when` bắt đầu xử lý kết quả**. Mockito chỉ nhận diện được stubbing nếu quá trình đánh giá ấy tạo ra một lời gọi mock hợp lệ.

Nếu `someExpression()` chỉ chạy code thật và trả `long`, `String` hoặc object thật, Mockito không thể suy ra “hãy thay kết quả của phương thức thật ấy trong tương lai” chỉ từ giá trị đã trả.

### `when` không phải một công tắc chuyển mọi lời gọi thành mock

Một trường hợp sai nhưng dễ hiểu nhầm:

```java
// KHÔNG phải stubbing một method trên mock.
when(42).thenReturn(100);
```

Giá trị `42` không chứa thông tin về mock hoặc method invocation. Tương tự:

```java
// KHÔNG hợp lệ khi catalog chỉ là object Java thật.
when(realCatalog.priceCents("SKU-7")).thenReturn(2_500L);
```

Mockito không tự biến `realCatalog` thành mock. Cần quyết định **đối tượng nào là phụ thuộc phải được thay**, và tạo mock đúng chỗ.

## 3. Tái hiện tối thiểu: đặt object thật vào `when`

Ví dụ một interface tra giá và implementation thật:

```java
interface PriceCatalog {
    long priceCents(String sku);
}

final class FixedPriceCatalog implements PriceCatalog {
    @Override
    public long priceCents(String sku) {
        return "SKU-7".equals(sku) ? 2_500L : 0L;
    }
}
```

Test cố tình sai:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.mockito.exceptions.misusing.MissingMethodInvocationException;

class MissingInvocationReproductionTest {
    @Test
    void cannotStubPlainRealObjectWithMockitoWhen() {
        PriceCatalog realCatalog = new FixedPriceCatalog();

        assertThrows(
            MissingMethodInvocationException.class,
            () -> when(realCatalog.priceCents("SKU-7"))
                .thenReturn(3_000L)
        );
    }
}
```

Vì `realCatalog` là một `FixedPriceCatalog` **thật**, lệnh `priceCents("SKU-7")` chạy bình thường, trả `2_500L`. Mockito nhận giá trị primitive đã được boxing thành `Long` nhưng **không thấy invocation trên mock**.

Test trên chỉ nhằm **tái hiện lỗi**, không phải cách viết unit test nghiệp vụ nên áp dụng trong dự án.

### Sửa tối thiểu: tạo Mockito mock

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class ValidPriceCatalogStubbingTest {
    @Test
    void stubsMethodOnMockitoMock() {
        PriceCatalog catalog = mock(PriceCatalog.class);

        when(catalog.priceCents("SKU-7")).thenReturn(3_000L);

        assertEquals(3_000L, catalog.priceCents("SKU-7"));
    }
}
```

Đây là ví dụ minh họa **cơ chế stubbing**. Nó chưa chứng minh bất kỳ logic nghiệp vụ nào trong một service vì test chỉ gọi chính mock mà nó vừa stub.

**Bước tiếp theo đúng hơn:** đưa mock vào một **SUT thật**, gọi phương thức nghiệp vụ rồi assert kết quả của SUT.

## 4. Ví dụ xuyên suốt: SUT thật, dependency là mock

Ta kiểm tra một service phát hành báo giá, có yêu cầu:

1. Mã sản phẩm không được rỗng; số lượng phải dương.
2. Lấy đơn giá từ `PriceCatalog`.
3. Đơn giá không hợp lệ phải làm thao tác dừng trước khi phát audit.
4. Tính tổng bằng `Math.multiplyExact` để không âm thầm tràn số.
5. Gửi một `Quote` tới audit port và trả cùng thông tin cho caller.

**Mã ứng dụng:**

```java
record Quote(String sku, int quantity, long totalCents) {}

interface PriceCatalog {
    long priceCents(String sku);
}

interface QuoteAudit {
    void published(Quote quote);
}

final class QuoteService {
    private final PriceCatalog catalog;
    private final QuoteAudit audit;

    QuoteService(PriceCatalog catalog, QuoteAudit audit) {
        this.catalog = catalog;
        this.audit = audit;
    }

    Quote issue(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid quote request");
        }

        long unitPrice = catalog.priceCents(sku);

        if (unitPrice <= 0) {
            throw new IllegalStateException("Price unavailable");
        }

        Quote quote = new Quote(
            sku, quantity,
            Math.multiplyExact(unitPrice, quantity)
        );
        audit.published(quote);
        return quote;
    }
}
```

Trong unit test:

- `QuoteService` là **SUT thật**, vì ta muốn test validation, phép tính và quyết định phát audit.
- `PriceCatalog` là mock vì dữ liệu giá thuộc phụ thuộc bên ngoài.
- `QuoteAudit` là mock vì ghi audit là side effect cần quan sát, không cần hệ thống ngoài thật.
- `Quote` là `record` thật, không cần mock value object.

### Test đầy đủ với MockitoExtension

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock PriceCatalog catalog;
    @Mock QuoteAudit audit;

    private QuoteService service;

    @BeforeEach
    void setUp() {
        service = new QuoteService(catalog, audit);
    }

    @Test
    void createsCorrectQuoteAndPublishesAudit() {
        // Given: stub ĐÚNG collaborator là Mockito mock.
        when(catalog.priceCents("SKU-7")).thenReturn(2_500L);

        // When: chạy logic thật.
        Quote result = service.issue("SKU-7", 2);

        // Then: bảo vệ kết quả và side effect nghiệp vụ.
        Quote expected = new Quote("SKU-7", 2, 5_000L);
        assertEquals(expected, result);
        verify(catalog).priceCents("SKU-7");
        verify(audit).published(expected);
    }

    @Test
    void invalidSkuDoesNotTouchDependencies() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.issue(" ", 2)
        );
        verifyNoInteractions(catalog, audit);
    }

    @Test
    void missingPriceDoesNotPublishAudit() {
        when(catalog.priceCents("SKU-7")).thenReturn(0L);

        assertThrows(
            IllegalStateException.class,
            () -> service.issue("SKU-7", 2)
        );

        verifyNoInteractions(audit);
    }
}
```

**Cốt lõi của lời giải:** test **không viết** `when(service.issue("SKU-7", 2))` vì `service` là object thật và chứa logic cần kiểm thử. Thay vào đó, test stub câu trả lời của `catalog` rồi gọi `service.issue(...)` trực tiếp trong pha Act.

Một test chỉ assert đúng giá trị do mock tự trả về rất dễ “PASS vì stubbing”, chứ chưa kiểm tra được logic của SUT.

## 5. Nhầm SUT với mock: nguyên nhân rất phổ biến

Xem đoạn **không nên viết**:

```java
PriceCatalog catalog = mock(PriceCatalog.class);
QuoteAudit audit = mock(QuoteAudit.class);
QuoteService service = new QuoteService(catalog, audit);

// SAI mục tiêu: service là object thật.
when(service.issue("SKU-7", 2))
    .thenReturn(new Quote("SKU-7", 2, 5_000L));
```

Ở đây, trước khi `when` xử lý, `service.issue(...)` đã **thực thi thật**. Nó gọi catalog, kiểm tra đơn giá, có thể ném exception hoặc gửi audit. Do vậy:

- Với mock catalog chưa được stub, `priceCents(...)` thường trả `0L`; SUT có thể ném `IllegalStateException` **trước khi `when` chạy**.
- Nếu SUT không gọi mock nào, hoặc gọi code thật trả một giá trị, Mockito có thể báo `MissingMethodInvocationException`.
- Nếu SUT gọi **một mock bên trong**, Mockito có thể ghi nhận **lời gọi mock bên trong ấy** và tạo lỗi khác, chẳng hạn `WrongTypeOfReturnValue` khi test cố trả `Quote` cho một method `long`.

**Không được chẩn đoán máy móc** rằng mọi `when(realService.method())` chắc chắn ném cùng một exception. Sai về thiết kế là **đang stub đối tượng thật/SUT**, nhưng lỗi thực tế còn phụ thuộc đường đi nội bộ.

Cách sửa: đưa `when(...)` vào **dependency mock** cần điều khiển, gọi SUT ở riêng pha Act và kiểm tra output.

## 6. Câu hỏi đầu tiên khi gặp lỗi: biến đang trỏ tới gì?

Một biến có kiểu interface **không đồng nghĩa** nó là Mockito mock:

```java
PriceCatalog first = new FixedPriceCatalog();
PriceCatalog second = mock(PriceCatalog.class);

assertFalse(Mockito.mockingDetails(first).isMock());
assertTrue(Mockito.mockingDetails(second).isMock());
```

Đoạn trên cần các import JUnit và Mockito phù hợp. `Mockito.mockingDetails(...)` là công cụ chẩn đoán:

```java
import org.mockito.MockingDetails;
import org.mockito.Mockito;

MockingDetails details = Mockito.mockingDetails(catalog);

System.out.println("isMock = " + details.isMock());
System.out.println("isSpy  = " + details.isSpy());
```

Nếu biến không phải mock, đừng cố ép `when` chấp nhận nó. Hãy xem nơi object được tạo và cách dependency được truyền vào SUT.

### Bảng “có phải mock không?”

| Đối tượng | `mockingDetails(obj).isMock()` thường là | Có thể dùng `when(obj.method())` thông thường? |
|---|---|---|
| `new FixedPriceCatalog()` | `false` | **Không** |
| Fake tự viết implements `PriceCatalog` | `false` | **Không**; fake có hành vi thật của nó |
| `Mockito.mock(PriceCatalog.class)` | `true` | **Có**, với method hỗ trợ |
| Field `@Mock` đã được khởi tạo | `true` | **Có**, với method hỗ trợ |
| `Mockito.spy(realCatalog)` | `true` | Có thể, **nhưng method thật có thể chạy lúc stub** |
| SUT thật `new QuoteService(...)` | `false` | **Không** |
| Scoped `MockedStatic<T>` | Là controller, không phải instance `T` | Dùng `scope.when(...)`, không dùng `when(T.staticMethod())` trực tiếp |

Hãy nhớ **mock**, **stub**, **fake** và **spy** là các cách dùng test double khác nhau. Fake tự viết là object Java thật; Mockito không thể ghi nhận lời gọi fake bằng cú pháp `when(fake.method())` nếu fake không phải Mockito mock.

## 7. Field `@Mock` chưa được khởi tạo: một lỗi gần giống

Lớp test sau thiếu bước tích hợp Mockito:

```java
import org.junit.jupiter.api.Test;
import org.mockito.Mock;

class BrokenTest {
    @Mock PriceCatalog catalog;

    @Test
    void quote() {
        // SAI: field có thể vẫn là null.
        when(catalog.priceCents("SKU-7")).thenReturn(2_500L);
    }
}
```

Với JUnit Jupiter test không có extension/cách khởi tạo thích hợp, field `catalog` có thể là `null`. Khi Java đánh giá `catalog.priceCents(...)`, nó ném **`NullPointerException`**, không nhất thiết `MissingMethodInvocationException`.

**Sửa đúng:**

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class WorkingTest {
    @Mock PriceCatalog catalog;

    @Test
    void quote() {
        when(catalog.priceCents("SKU-7")).thenReturn(2_500L);
        assertEquals(2_500L, catalog.priceCents("SKU-7"));
    }
}
```

Đoạn này sử dụng các import `@Test`, `when`, `assertEquals` phù hợp với các ví dụ trước.

Các lựa chọn thay thế hợp lệ:

- Tạo mock trực tiếp bằng `Mockito.mock(PriceCatalog.class)`.
- Nếu không dùng `MockitoExtension`, khởi tạo annotation bằng `MockitoAnnotations.openMocks(this)` trong lifecycle test và **đóng `AutoCloseable`** được trả về ở cleanup.
- Dùng `MockitoSession` khi cần cấu hình session/strictness thủ công; kết thúc đúng bằng `finishMocking()`.

**Không khởi tạo cùng field `@Mock` bằng cả `MockitoExtension` và `openMocks(this)` chỉ để “chắc chắn” có mock.** Việc khởi tạo trùng có thể khiến SUT nhận một instance khác với instance đang được test stub.

## 8. Phương thức `static`: `when(Type.method())` không đủ

Giả sử:

```java
final class RegionalVat {
    private RegionalVat() {}

    static int percent(String region) {
        return "VN".equals(region) ? 8 : 0;
    }
}

final class VatQuoteService {
    long totalCents(String region, long subtotalCents) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        long tax = Math.multiplyExact(
            subtotalCents, RegionalVat.percent(region)
        ) / 100;
        return Math.addExact(subtotalCents, tax);
    }
}
```

Sai:

```java
// KHÔNG tạo static mock; hàm static chạy thật.
when(RegionalVat.percent("VN")).thenReturn(10);
```

Lời gọi `RegionalVat.percent("VN")` là Java static call bình thường, trả `8`; Mockito không tự intercept nó chỉ vì có `when` bên ngoài.

### Khi chưa thể sửa legacy code: `MockedStatic`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class VatQuoteServiceStaticMockTest {
    @Test
    void stubsStaticMethodInsideExplicitScope() {
        assertEquals(8, RegionalVat.percent("VN"));

        try (MockedStatic<RegionalVat> vat =
                 mockStatic(RegionalVat.class)) {
            vat.when(() -> RegionalVat.percent("VN"))
                .thenReturn(10);

            long total =
                new VatQuoteService().totalCents("VN", 100_000L);

            assertEquals(110_000L, total);
            vat.verify(() -> RegionalVat.percent("VN"));
        }

        // Scope đã đóng: method thật chạy trở lại.
        assertEquals(8, RegionalVat.percent("VN"));
    }
}
```

**Điểm khác biệt:** `vat.when(() -> ...)` làm việc với **controller của scoped static mock**. Đây không phải `Mockito.when(RegionalVat.percent(...))`.

Những điều cần nhớ:

- Dùng `try-with-resources` để gọi `close()` kể cả khi assertion fail.
- Mock static có phạm vi **gắn với thread tạo scope**, không tự truyền sang worker thread do executor sử dụng.
- Những static method chưa stub có thể trả default value của mock khi scope đang mở; tránh để test thành công dựa vào `0`/`null` ngoài ý muốn.
- Nếu có thể refactor, một `VatRateProvider` hoặc adapter được inject qua constructor thường dễ test hơn static mocking.

Mockito 5 trên JVM thường hỗ trợ inline mocking, nhưng khả năng static mock còn phụ thuộc môi trường/MockMaker; **không kết luận mọi lỗi không mock được static đều là `MissingMethodInvocationException`**.

## 9. Phương thức `void`: không thể đặt vào `when` như expression trả giá trị

Một lỗi khác **không phải cùng exception** xuất hiện ngay ở lúc biên dịch:

```java
interface QuoteAudit {
    void published(Quote quote);
}

// SAI, không compile: phương thức void không tạo giá trị.
// when(audit.published(quote)).thenThrow(new RuntimeException());
```

Không thể truyền một lời gọi `void` làm biểu thức giá trị cho `when(T)`. Với method `void` trên mock, dùng `doThrow`, `doAnswer` hoặc `doNothing` khi có lý do.

Ví dụ đầy đủ kiểm thử lỗi audit:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteAuditFailureTest {
    @Mock PriceCatalog catalog;
    @Mock QuoteAudit audit;

    @Test
    void propagatesAuditFailure() {
        Quote expected = new Quote("SKU-7", 2, 5_000L);

        when(catalog.priceCents("SKU-7")).thenReturn(2_500L);
        doThrow(new IllegalStateException("audit unavailable"))
            .when(audit).published(expected);

        QuoteService service = new QuoteService(catalog, audit);

        IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> service.issue("SKU-7", 2)
        );

        assertEquals("audit unavailable", error.getMessage());
        verify(audit).published(expected);
    }
}
```

Nếu `published(...)` không cần hành vi đặc biệt, Mockito mock thông thường **đã không làm gì** với lời gọi `void`; thường chỉ cần `verify(audit).published(expected)` sau Act, không phải viết `doNothing` thừa.

## 10. Spy: lời gọi trong `when(spy.method())` có thể chạy code thật

Mockito spy là test double có khả năng gọi hành vi thật. Với một spy, `when(spy.method())` có thể **thực thi method thật trong pha Arrange** trước khi bạn kịp gọi `thenReturn`.

Ví dụ:

```java
final class UninitializedPriceBook {
    long lookup(String sku) {
        throw new IllegalStateException("Price book not initialized");
    }
}
```

Test cho thấy hai cách stub:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class SpyStubbingTest {
    @Test
    void whenOnSpyCanInvokeRealMethodDuringArrange() {
        UninitializedPriceBook book =
            spy(new UninitializedPriceBook());

        // Real lookup() chạy trước khi when có thể ghi stub.
        assertThrows(
            IllegalStateException.class,
            () -> when(book.lookup("SKU-7")).thenReturn(2_500L)
        );
    }

    @Test
    void doReturnAvoidsInvokingRealMethodDuringStubbing() {
        UninitializedPriceBook book =
            spy(new UninitializedPriceBook());

        doReturn(2_500L).when(book).lookup("SKU-7");

        assertEquals(2_500L, book.lookup("SKU-7"));
    }
}
```

Nếu bạn gặp exception từ code thật trong `when(spy.method())`, **đó chưa chắc là `MissingMethodInvocationException`**: nguyên nhân là việc method thật đã chạy khi stub. `doReturn(...).when(spy).method(...)` là một cách xử lý phù hợp khi việc thực thi method thật trong Arrange là không mong muốn.

Tuy vậy, nếu phải spy một đối tượng có I/O phức tạp chỉ để kiểm thử service, hãy xem lại thiết kế. Thường tốt hơn là mock **dependency** và giữ SUT thật. Spy không nên trở thành cách bỏ qua ranh giới testable design.

## 11. Phương thức đặc biệt và giới hạn của MockMaker

Thông báo `MissingMethodInvocationException` đôi khi đề cập method `final`, `private`, `equals()` hoặc `hashCode()`. Cần đọc thông báo trong **ngữ cảnh phiên bản**, không dùng một quy tắc lỗi thời cho mọi trường hợp.

| Trường hợp | Điều cần biết | Hướng kiểm tra |
|---|---|---|
| Lời gọi trên object thật | Không có invocation Mockito hợp lệ | Mock dependency hoặc dùng fake thật mà không `when` |
| Static method gọi trực tiếp | Không đi qua instance mock | `MockedStatic` hoặc adapter |
| `private` method | Không thể gọi trực tiếp từ ngoài class theo cách Java bình thường | Test qua API public; tách logic cần test |
| `equals()`, `hashCode()` | Có quy tắc đặc biệt; không nên stub chúng như method nghiệp vụ | Dùng value object thật và assertion |
| Class/method `final` | Mockito 5 có hỗ trợ nhiều trường hợp với inline mock maker | Kiểm tra MockMaker, instrumentation và lỗi thực tế |
| Class/kiểu JVM đặc biệt | Có thể bị hạn chế bởi module/classloader/native method | Tách adapter hoặc đổi seam |
| Method trên lớp cha không public/không tương thích | Một số tổ hợp có giới hạn chặn lời gọi | Xem kiểu method và framework version |

**Với `final`:** tài liệu/stack trace cũ có thể nói Mockito không mock được final method. Điều đó phản ánh các cấu hình/subclass mock maker trước đây. Trên Mockito hiện đại, nhiều final classes/methods được hỗ trợ; nếu môi trường chọn mock maker khác hoặc instrumentation không khả dụng, lỗi có thể khác nhau. **Không chẩn đoán `MissingMethodInvocationException` chỉ vì nhìn thấy từ khóa `final`**.

**Với private method:** mục tiêu unit test thường nên là **hành vi public** của SUT. Nếu một đoạn private quá phức tạp, có thể tách thành collaborator rõ ràng để test qua hợp đồng của nó; đừng dùng reflection như biện pháp đầu tiên để ép Mockito stub chi tiết nội bộ.

## 12. Argument matcher: đừng nhầm lỗi matcher với lỗi invocation

Mockito có `eq(...)`, `anyString()`, `anyInt()` và nhiều matcher. Chúng được dùng **bên trong lời gọi mock được ghi nhận**, không phải dữ liệu bình thường được truyền tùy ý.

Ví dụ đúng:

```java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;

when(catalog.priceCents("SKU-7")).thenReturn(2_500L);
```

Với một interface có nhiều tham số:

```java
interface RegionalCatalog {
    long priceCents(String sku, int tier);
}

// Hai đối số đều dùng matcher.
when(regionalCatalog.priceCents(eq("SKU-7"), anyInt()))
    .thenReturn(2_500L);
```

Ví dụ sai:

```java
// SAI: một argument matcher và một literal trộn trong cùng lời gọi.
// when(regionalCatalog.priceCents(anyString(), 1))
//     .thenReturn(2_500L);
```

Trường hợp đó thường gây `InvalidUseOfMatchersException`, không phải `MissingMethodInvocationException`. Sửa bằng `eq(1)` cho đối số còn lại khi đã dùng matcher.

Cũng không làm:

```java
// Sai ý nghĩa: anyString() không tự tạo một String đầu vào.
String input = anyString();
service.issue(input, 2);
```

Matcher là cơ chế ghi điều kiện của Mockito, không phải test data generator. Dùng dữ liệu thật như `"SKU-7"` khi gọi SUT.

### Ngoài `when` cũng không hợp lệ

```java
// Sai: chưa gọi một phương thức trên mock để record.
when(catalog).thenReturn(catalog);
```

Mặc dù `catalog` là một Mockito mock, việc truyền **bản thân object mock** khác với gọi **method trên mock**. `when(...)` cần một invocation có thể gắn stubbing, không chỉ cần một giá trị thuộc kiểu mock.

## 13. Các exception tương tự nhưng nguyên nhân khác nhau

Khi sửa lỗi, hãy dùng **tên exception thực sự trong stack trace** thay vì phỏng đoán từ một dòng `when(...)`.

| Exception hoặc dấu hiệu | Tình huống thường gặp | Cách tiếp cận |
|---|---|---|
| `MissingMethodInvocationException` | `when` không nhận được lời gọi mock hợp lệ | Xác minh đối tượng thực sự là mock và method được intercept |
| `NullPointerException` | Field `@Mock` chưa khởi tạo hoặc stub async trả `null` | Kiểm tra `MockitoExtension`, fixture và return value |
| `UnfinishedStubbingException` | Đã bắt đầu `when(...)` nhưng chưa hoàn tất `thenReturn/thenThrow`, hoặc tạo stubbing lồng sai | Hoàn tất stubbing, tách biểu thức phức tạp |
| `InvalidUseOfMatchersException` | Dùng matcher sai vị trí hoặc trộn matcher/literal | Match mọi đối số trong cùng lời gọi bằng cách phù hợp |
| `WrongTypeOfReturnValue` | Trả object sai kiểu cho method bị stub, đôi khi do lỡ stub lời gọi mock bên trong SUT thật | Kiểm tra method nào thực sự bị ghi nhận |
| `UnnecessaryStubbingException` | Stubbing hợp lệ nhưng không được test dùng dưới strictness phù hợp | Xóa stub thừa, chuyển về đúng test |
| `NotAMockException` | Gọi `verify(realObject)` hoặc API yêu cầu mock nhưng nhận object thật | Verify mock collaborator, assert kết quả SUT |
| Lỗi compile với `void` | Đưa lời gọi `void` vào `when(T)` | Dùng `doThrow/doAnswer`, hoặc verify sau Act |
| `MockitoException` liên quan MockMaker | Không thể tạo static/final/construction mock trong môi trường cụ thể | Xem JVM, instrumentation, MockMaker, cấu hình |
| `AssertionError` từ JUnit | Kết quả/tương tác không khớp assert/verify | Kiểm tra chính hành vi nghiệp vụ |

Ví dụ: nếu thực tế lỗi là `UnnecessaryStubbingException`, việc “thay mọi `when` bằng `doReturn`” không giải quyết stub không được dùng. Nếu thực tế là `NullPointerException`, chỉ đọc hướng dẫn `MissingMethodInvocationException` cũng không làm field `@Mock` tự được khởi tạo.

## 14. Cách debug từng bước, tránh thử ngẫu nhiên

Khi gặp thông báo tại dòng `when(...)`:

1. **Đọc exception đầu tiên và stack trace đầy đủ.** Đừng chỉ nhìn dòng IDE tô đỏ; lỗi có thể đã xảy ra khi Java đánh giá đối số của `when`.
2. **Xác định biến nhận lời gọi.** Đây là dependency được tạo bằng `mock(...)`, field `@Mock` đã khởi tạo, spy, fake hay SUT thật?
3. **Kiểm tra không phải `null`.** Nếu `null`, tìm thiếu `MockitoExtension`/setup trước khi sửa matcher.
4. **Kiểm tra `Mockito.mockingDetails(target).isMock()`**, khi target hợp lệ và có thể quan sát.
5. **Xem loại method:** instance trả giá trị, `void`, `static`, private, final hay method đặc biệt như `equals`?
6. **Tách biểu thức phức tạp.** Đừng gọi `when(service.methodThatCallsOtherMocks())` khi mục tiêu là stub dependency.
7. **Xác minh thứ tự Arrange/Act.** Stub mock trước, rồi gọi SUT thật. Với spy, xem code thật có chạy trong Arrange không.
8. **Xác minh matcher.** Nếu đã dùng một matcher trong lời gọi mock, đối số khác có được match hợp lệ không?
9. **Tạo test tái hiện tối thiểu**, giữ một mock, một method và một `when`. Nếu biến thành công, mở rộng dần để tìm khác biệt.
10. **Không hạ strictness hoặc reset mock vô điều kiện** để che một lỗi xác định sai mục tiêu stubbing.

### Sơ đồ chẩn đoán nhanh

```mermaid
flowchart TD
    A["Dòng when(...) lỗi"] --> B{"Đối tượng null?"}
    B -->|Có| C["Khởi tạo @Mock / kiểm tra fixture"]
    B -->|Không| D{"Mockito mock hoặc spy?"}
    D -->|Không| E["Đừng when trên object thật; mock dependency"]
    D -->|Có| F{"Method static / void / đặc biệt?"}
    F -->|Static| G["MockedStatic hoặc adapter"]
    F -->|Void| H["doThrow / doAnswer hoặc verify"]
    F -->|Khác| I{"Spy gọi method thật?"}
    I -->|Có| J["Cân nhắc doReturn().when(spy)"]
    I -->|Không| K["Kiểm tra matcher, MockMaker và lời gọi lồng"]
```

Sơ đồ là **trình tự kiểm tra**, không thay thế tên exception thực tế. Ví dụ spy vẫn là mock theo `mockingDetails.isMock()`, nhưng có thêm nguy cơ gọi code thật khi Arrange.

## 15. Khi lỗi nằm ở lời gọi lồng trong đối số của `when`

Một bẫy tinh vi là dùng phương thức SUT thật **có gọi mock bên trong**:

```java
PriceCatalog catalog = mock(PriceCatalog.class);
QuoteAudit audit = mock(QuoteAudit.class);
QuoteService realService = new QuoteService(catalog, audit);

// SAI: người viết tưởng đang stub QuoteService.
when(realService.issue("SKU-7", 2))
    .thenReturn(new Quote("SKU-7", 2, 5_000L));
```

Trong lúc đánh giá `realService.issue(...)`, service gọi `catalog.priceCents(...)`. Mockito có thể ghi nhận **lời gọi trên catalog mock** gần nhất. Khi test cố `thenReturn(new Quote(...))`, nó đang cung cấp `Quote` cho một method thực sự trả `long`, có thể tạo `WrongTypeOfReturnValue`. Nhưng với logic ví dụ, catalog mock chưa stub còn trả `0L`, nên service cũng có thể ném `IllegalStateException` trước khi `when` chạy.

**Hướng giải quyết không đổi:** đừng stub SUT thật. Sửa thành:

```java
when(catalog.priceCents("SKU-7")).thenReturn(2_500L);

Quote actual = realService.issue("SKU-7", 2);

assertEquals(new Quote("SKU-7", 2, 5_000L), actual);
```

Nếu một object thật thực sự phải được thay đổi hành vi trong test (trường hợp legacy đặc biệt), hãy cân nhắc **spy** hoặc tách dependency, nhưng đừng coi `when(realObject.method())` là cách tạo spy ngầm.

## 16. Đừng sửa lỗi bằng cách mock luôn SUT

Một cách “làm hết lỗi” nhưng sai mục tiêu:

```java
QuoteService service = mock(QuoteService.class);

when(service.issue("SKU-7", 2))
    .thenReturn(new Quote("SKU-7", 2, 5_000L));

assertEquals(
    new Quote("SKU-7", 2, 5_000L),
    service.issue("SKU-7", 2)
);
```

Đoạn này không còn gây `MissingMethodInvocationException` vì `service` đã là Mockito mock. Tuy nhiên, nó **không chạy logic** `QuoteService.issue(...)`: không validation, không tính toán, không tra catalog, không phát audit.

Test chỉ chứng minh rằng **Mockito trả lại chính giá trị do test đã stub**. Nó có thể PASS khi implementation thật sai hoàn toàn.

**Nguyên tắc:** chọn ranh giới mock bằng trách nhiệm:

- Repository, HTTP client, event publisher, clock/ID generator, external gateway: có thể mock/fake nếu cần cô lập.
- DTO/record/value object, logic tính toán thuần: thường dùng object thật.
- SUT chứa quy tắc nghiệp vụ cần kiểm tra: **giữ thật**.
- Spy: chỉ khi có lý do cụ thể và hiểu method thật có thể chạy.

Đổi từ `MissingMethodInvocationException` sang một test xanh giả tạo không phải là sửa lỗi kiểm thử.

## 17. Lỗi không nằm trong `when` nhưng dễ bị quy cho nó

### 17.1. Method đã được mock nhưng nhận sai đối số

```java
when(catalog.priceCents("SKU-7")).thenReturn(2_500L);

Quote quote = service.issue("SKU-8", 2);
```

Cú pháp `when` ở đây **hợp lệ**. Nhưng SUT gọi `"SKU-8"` không khớp stub, nên mock có thể trả `0L` và service ném `IllegalStateException`. Dưới `STRICT_STUBS`, một mismatch nhất định có thể được báo thành `PotentialStubbingProblem` tùy ngữ cảnh.

Không sửa bằng cách thay `"SKU-7"` thành `anyString()` vô điều kiện; việc dùng sai SKU có thể chính là bug cần phát hiện. Hãy kiểm tra giá trị đầu vào của SUT.

### 17.2. Stub đúng nhưng không dùng

```java
@BeforeEach
void setUp() {
    service = new QuoteService(catalog, audit);
    when(catalog.priceCents("SKU-7")).thenReturn(2_500L);
}
```

Nếu test validation chạy `service.issue(" ", 2)`, nó không cần tra giá. Với `MockitoExtension` và strict stubbing phù hợp, test có thể ném `UnnecessaryStubbingException` **sau khi assertion validation đã PASS**.

Cách sửa: để `@BeforeEach` chỉ khởi tạo SUT, còn stub giá trong test thực sự dùng nó. `lenient()` có trường hợp sử dụng, nhưng **không** phải giải pháp mặc định cho setup thừa.

### 17.3. Method bị gọi trên thread khác

Với Mockito **instance mock**, worker có thể dùng cùng tham chiếu mock đã inject. Nhưng hãy stub trước khi submit task và verify **sau khi future hoàn tất**.

Với `MockedStatic` hoặc `MockedConstruction`, scoped interception gắn với thread tạo scope, **không tự lan sang worker thread**. Nếu test mở static mock trên thread JUnit rồi SUT gọi static ở executor worker, phản hồi giả có thể không có hiệu lực. Đây là **lỗi phạm vi mock**, không nhất thiết là `MissingMethodInvocationException`.

Giải pháp bền hơn cho code async thường là inject `Clock`, factory, interface hoặc executor; không dựa vào static mock xuyên thread.

## 18. Test negative path không cần stub vô nghĩa

Một test validation tốt thường **không gọi `when`**:

```java
@Test
void invalidQuantityNeverReadsCatalog() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.issue("SKU-7", 0)
    );

    verifyNoInteractions(catalog, audit);
}
```

Lời gọi `verifyNoInteractions` ở đây có ý nghĩa nghiệp vụ: request sai không được đọc giá hoặc phát audit. Nó không chỉ dùng để kiểm tra internal method count cho vui.

Một test đường đi giá không có dữ liệu có thể stub **giá 0** rõ ràng, thay vì dựa vào default `long 0` của mock:

```java
when(catalog.priceCents("SKU-7")).thenReturn(0L);

assertThrows(
    IllegalStateException.class,
    () -> service.issue("SKU-7", 2)
);
verifyNoInteractions(audit);
```

Stub rõ ràng giúp người đọc hiểu test **đang cố tạo nhánh lỗi nào**. Nhưng nếu phương thức validation đã từ chối input trước khi gọi mock, đừng stub một giá không được dùng.

## 19. Khi nào `ArgumentCaptor` giúp chẩn đoán lời gọi sai?

Sau khi stubbing hợp lệ và SUT đã chạy, nếu lỗi nằm ở **dữ liệu gửi tới mock**, `ArgumentCaptor` hữu ích hơn việc thay đổi ngẫu nhiên dòng `when`.

Ví dụ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// Sau service.issue("SKU-7", 2):
ArgumentCaptor<Quote> captor =
    ArgumentCaptor.forClass(Quote.class);

verify(audit).published(captor.capture());

Quote published = captor.getValue();
assertEquals("SKU-7", published.sku());
assertEquals(2, published.quantity());
assertEquals(5_000L, published.totalCents());
```

Đây là **đoạn Then bổ sung** đặt trong một test có fixture phù hợp. Nó không thay `when` và không “sửa” `MissingMethodInvocationException` trực tiếp; nó giúp kiểm tra **đối số SUT đã phát ra**.

Với `Quote` là `record` và `equals` theo giá trị, `verify(audit).published(expected)` thường còn ngắn hơn. Đừng thêm captor khi so sánh object đủ rõ.

## 20. Bài tập mutation: test có phát hiện sai logic không?

Sau khi sửa stubbing hợp lệ, thử tạm thay logic SUT rồi chạy các test tương ứng. Mục đích là xem test có bảo vệ hợp đồng chứ không chỉ làm dòng `when` không ném lỗi.

### Mutation A — tính sai tổng tiền

```diff
- Math.multiplyExact(unitPrice, quantity)
+ unitPrice + quantity
```

Test `createsCorrectQuoteAndPublishesAudit` phải FAIL vì kết quả không còn là `5_000L`. Assertion giá trị trên `Quote` phát hiện lỗi; không cần verify mọi phép tính nội bộ.

### Mutation B — bỏ audit

```diff
- audit.published(quote);
  return quote;
```

Assertion kết quả có thể vẫn PASS, nhưng `verify(audit).published(expected)` phải FAIL. Đây là tương tác thuộc hợp đồng, nên verification là phù hợp.

### Mutation C — bỏ validation

```diff
- if (sku == null || sku.isBlank() || quantity <= 0) {
-     throw new IllegalArgumentException("Invalid quote request");
- }
```

Test `invalidSkuDoesNotTouchDependencies` phải FAIL vì exception không còn đúng hoặc SUT đã chạm catalog, audit dù input sai.

### Mutation D — stub trên SUT thay vì dependency

```diff
- when(catalog.priceCents("SKU-7")).thenReturn(2_500L);
+ when(service.issue("SKU-7", 2))
+     .thenReturn(new Quote("SKU-7", 2, 5_000L));
```

Test có thể gặp lỗi do method thật chạy ngay trong Arrange, `MissingMethodInvocationException` hoặc một exception khác tùy đường đi. Bài học là kiểm tra **mock target**, không cố đoán một exception duy nhất.

**Sau mỗi mutation, khôi phục mã đúng.** Nếu test chỉ PASS vì SUT đã bị mock hoàn toàn, nó không chứng minh logic nghiệp vụ.

## 21. Bảng hướng dẫn sửa nhanh theo mẫu code

| Mẫu gây lỗi/vấn đề | Vì sao không đúng | Cách viết nên dùng |
|---|---|---|
| `when(new RealCatalog().priceCents("x"))` | Lời gọi trên object thật | `PriceCatalog catalog = mock(...); when(catalog.priceCents("x"))...` |
| `when(realService.issue(...))` | Đang stub SUT thật; có thể thực thi logic và chạm mock khác | Stub dependency mock rồi gọi `realService.issue(...)` |
| `when(RegionalVat.percent("VN"))` | Static call không được intercept | `MockedStatic` với `scope.when(() -> ...)` |
| `when(audit.published(q))` | `void` không thể truyền như expression | `doThrow(...).when(audit).published(q)` hoặc `verify` |
| `when(spy.lookup("x"))` gọi I/O thật | Spy có thể chạy method thật khi stubbing | `doReturn(v).when(spy).lookup("x")` |
| `@Mock` nhưng thiếu extension/init | Field có thể null | `@ExtendWith(MockitoExtension.class)` hoặc tạo mock trực tiếp |
| `when(catalog).thenReturn(catalog)` | Không có method invocation | `when(catalog.priceCents("x")).thenReturn(v)` |
| Dùng `anyString()` ngoài mock invocation | Matcher sai bối cảnh | Dùng dữ liệu cụ thể khi gọi SUT |
| Stub một method khác mà SUT không gọi | Stubbing hợp lệ nhưng không được sử dụng | Đưa stub đúng vào test/đối số cần |
| Dùng `mock(QuoteService.class)` để tránh lỗi | Test không còn chạy logic SUT | Giữ SUT thật; mock collaborator |
| `verify(realService)` | `verify` yêu cầu Mockito mock/spy | Assert output của SUT, verify mock dependency |

Khi sửa, hãy chọn **một thay đổi chính xác theo nguyên nhân**. Đừng đồng thời đổi matcher, bật lenient, thêm reset và chuyển mọi class thành mock, vì bạn sẽ khó biết yếu tố nào thật sự giải quyết vấn đề.

## 22. Checklist trước khi kết luận lỗi đã được sửa

1. **Có đúng một SUT thật** chứa logic nghiệp vụ đang cần test.
2. **Mọi `when(...)` thường** đều bao một lời gọi trên Mockito mock/spy được hỗ trợ.
3. **Field `@Mock` đã được khởi tạo**, không phải chỉ có annotation.
4. **Không gọi `static` như instance stubbing**; nếu bắt buộc mock static, dùng scope và đóng đúng.
5. **Không cố đặt method `void` vào `when`**; dùng `doThrow/doAnswer` khi cần và `verify` sau Act.
6. **Spy được stub có chủ đích**; cân nhắc `doReturn` để tránh chạy method thật khi Arrange.
7. **Không dựa vào giả định cũ về final method**; kiểm tra MockMaker, JDK, instrumentation và exception thực tế.
8. **Matcher đúng vị trí**, không trộn literal với matcher trong cùng invocation khi không có `eq` phù hợp.
9. **Stubbing nằm ở test cần nó**, không dùng stub thừa từ setup chung.
10. **Act thực sự gọi SUT**, không chỉ gọi mock rồi assert câu trả lời do mình stub.
11. **Then assert đầu ra/exception và side effect quan trọng**, không verify mọi helper nội bộ.
12. **Chạy test riêng và cả lớp** để phát hiện fixture state/rò scope, rồi để QA chuyên môn kiểm tra những yêu cầu còn lại theo quy trình.

## 23. Tự kiểm tra kiến thức

**Câu 1.** Vì sao `when(new FixedPriceCatalog().priceCents("SKU-7"))` có thể ném `MissingMethodInvocationException`?

**Đáp án:** Vì Java chạy method trên object thật rồi trả `long`. Mockito không ghi nhận lời gọi trên mock nào để gắn stubbing.

**Câu 2.** Có phải cứ có `@Mock` ở field là nó tự được khởi tạo trong JUnit 5?

**Đáp án:** Không. Cần `MockitoExtension`, `openMocks`, MockitoSession hoặc cách tạo mock phù hợp. Nếu field còn `null`, thường xuất hiện `NullPointerException` khi gọi method.

**Câu 3.** Khi service được tạo bằng `new QuoteService(mockCatalog, mockAudit)`, nên stub `service.issue(...)` hay `mockCatalog.priceCents(...)`?

**Đáp án:** Stub `mockCatalog.priceCents(...)`. `QuoteService` phải chạy thật để kiểm tra validation, phép tính và audit.

**Câu 4.** `when(RegionalVat.percent("VN")).thenReturn(10)` có tự mock static method không?

**Đáp án:** Không. Dùng `try (MockedStatic<RegionalVat> scope = mockStatic(...))` và `scope.when(() -> RegionalVat.percent("VN"))` khi cần scoped static mocking.

**Câu 5.** Vì sao `when(spy.lookup("x"))` có thể ném exception từ code thật?

**Đáp án:** Spy có thể gọi method thật trong khi Java đánh giá đối số của `when`. `doReturn(value).when(spy).lookup("x")` tránh gọi method thật tại thời điểm stubbing.

**Câu 6.** `when(audit.published(q))` với method trả `void` gây loại lỗi gì?

**Đáp án:** Đây là cú pháp Java không hợp lệ ở mức compile, không phải trường hợp điển hình của `MissingMethodInvocationException`. Muốn stub lỗi `void` dùng `doThrow(...).when(audit).published(q)`.

**Câu 7.** `when(catalog.priceCents(anyString(), 1))` có chắc hợp lệ không?

**Đáp án:** Không, và chữ ký `priceCents` của ví dụ chính chỉ có một tham số. Với method thực sự có hai tham số, nếu dùng matcher như `anyString()` cho một đối số thì đối số còn lại cũng cần matcher như `eq(1)`. Vi phạm thường tạo `InvalidUseOfMatchersException`.

**Câu 8.** Mockito 5 có thể mock final method không?

**Đáp án:** Nhiều trường hợp có thể với inline mock maker trên JVM tương thích. Không áp dụng máy móc thông báo giới hạn từ phiên bản cũ; cần xem MockMaker và lỗi cụ thể.

**Câu 9.** Nếu một test chỉ tạo mock SUT và stub `issue(...)` để assert cùng kết quả, nó có bảo vệ logic tính tiền không?

**Đáp án:** Không. Logic SUT không chạy. Cần test với SUT thật và mock những phụ thuộc ở ranh giới.

**Câu 10.** `MissingMethodInvocationException` và `UnnecessaryStubbingException` khác nhau thế nào?

**Đáp án:** Lỗi thứ nhất là **không có lời gọi mock hợp lệ để tạo stubbing**. Lỗi thứ hai xảy ra khi stubbing có thể đã được tạo hợp lệ nhưng **không được test sử dụng** theo chính sách strictness.

### Ghi nhớ

- `when(...)` cần **một lời gọi phương thức trên Mockito mock hợp lệ**, không phải giá trị bất kỳ hay method trên object thật.
- **Java đánh giá đối số trước khi gọi `when`**; vì vậy SUT thật, static method hoặc spy có thể chạy code thật ngay trong Arrange.
- Stub **dependency**, không mock toàn bộ SUT để làm lỗi biến mất; hãy assert kết quả thực và verify side effect có ý nghĩa.
- Với `static` dùng **`MockedStatic` có scope**; với `void` dùng **`doThrow/doAnswer`** hoặc verify; với spy cân nhắc **`doReturn`**.
- `@Mock` phải được khởi tạo đúng; phân biệt `NullPointerException`, matcher exception, wrong return type và unused stubbing với `MissingMethodInvocationException`.
- Chẩn đoán bằng **stack trace + mock target + loại method + thử nghiệm tối thiểu**, không sửa bằng lenient/reset/matcher quá rộng.
- Một unit test tốt dùng mock/stub/fake/spy đúng vai trò và **kiểm tra tương tác vừa đủ**, để phát hiện lỗi mà không trở nên dễ vỡ mỗi lần refactor.
