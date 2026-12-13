# Khai báo hành vi và kiểm chứng lời gọi static

## Mục tiêu học tập

Nhiều dự án Java gọi các tiện ích qua phương thức `static`: đọc cấu hình, truy xuất đồng hồ hệ thống, tra bảng tỷ giá hoặc phát sự kiện. Cú pháp `ClassName.method(...)` thuận tiện trong production nhưng khó thay bằng một dependency thông thường khi unit test. Mockito cung cấp cơ chế **static mocking có phạm vi** thông qua `mockStatic(...)` và `MockedStatic<T>`. Nhờ đó, test có thể chủ động quy định kết quả của một lời gọi static, rồi kiểm chứng xem lời gọi ấy đã xảy ra hay chưa.

Trong chương **Static và khởi tạo** của module thực hành test double và Mockito, sau bài này bạn có thể:

- Phân biệt lời gọi **static** với lời gọi trên **instance mock** trong Java.
- Dùng `try-with-resources` để quản lý vòng đời `MockedStatic<T>` an toàn.
- Khai báo stubbing bằng `mocked.when(() -> Class.method(...)).thenReturn(...)` hoặc `thenThrow(...)`.
- Kiểm chứng tương tác bằng `mocked.verify(() -> Class.method(...))`, `times(n)`, `never()` và `verifyNoInteractions()`.
- Giải thích vì sao một test xanh khi mock static chưa stub có thể là **false positive**.
- Nhận biết giới hạn của inline mock maker, phạm vi theo thread và các cạm bẫy khi test song song.
- Chọn lúc nào nên mock static để kiểm thử mã cũ, lúc nào nên thiết kế lại thành dependency được inject để test ổn định hơn.

## 1. Phương thức static khác gì phương thức instance?

Xem hai dạng API:

```java
// Lời gọi static: không có instance để truyền cho SUT.
int rate = RegionalTaxRates.rateBps("VN");

// Lời gọi instance: object phụ thuộc có thể truyền qua constructor.
int rate = provider.rateBps("VN");
```

Với lời gọi instance, ta thường tạo `@Mock TaxRateProvider provider`, truyền vào service rồi dùng `when(provider.rateBps(...))` và `verify(provider).rateBps(...)`. Nhưng `RegionalTaxRates.rateBps(...)` thuộc **class**, không thuộc một instance `RegionalTaxRates` cụ thể; `verify(someObject)` không phải cách kiểm chứng nó.

| Nội dung | Instance method | Static method |
|---|---|---|
| Cách gọi | `provider.rateBps("VN")` | `RegionalTaxRates.rateBps("VN")` |
| Đối tượng để mock | Instance/interface | Class chứa phương thức static |
| Cách tạo mock | `mock(Provider.class)`, `@Mock` | `mockStatic(RegionalTaxRates.class)` |
| Cách stub | `when(provider.method()).thenReturn(...)` | `mocked.when(() -> Class.method()).thenReturn(...)` |
| Cách verify | `verify(provider).method()` | `mocked.verify(() -> Class.method())` |
| Phạm vi thường dùng | Vòng đời object mock trong test | Phạm vi `MockedStatic` đang mở trên thread liên quan |

**Không nên dùng** `when(RegionalTaxRates.rateBps("VN")).thenReturn(...)` như đối với instance mock. Ngoài phạm vi static mock, lời gọi `RegionalTaxRates.rateBps("VN")` là **mã thật**; Mockito không thu được lời gọi mock phù hợp và có thể báo lỗi stubbing hoặc gây side effect.

## 2. `MockedStatic<T>` và `mockStatic(...)`

Mockito hỗ trợ tạo một bộ kiểm soát static có phạm vi:

```java
import static org.mockito.Mockito.mockStatic;
import org.mockito.MockedStatic;

try (MockedStatic<RegionalTaxRates> mocked =
         mockStatic(RegionalTaxRates.class)) {

    mocked.when(() -> RegionalTaxRates.rateBps("VN"))
        .thenReturn(1_000);

    // Gọi SUT thật tại đây, khi static mock vẫn đang hoạt động.
}
```

Những thành phần cần phân biệt:

1. `mockStatic(RegionalTaxRates.class)` mở **phạm vi kiểm soát lời gọi static** của class đó cho thread hiện tại.
2. `mocked.when(...)` chỉ định một lời gọi static cụ thể thông qua lambda.
3. `thenReturn(1_000)` quy định phản hồi mock khi lời gọi thực tế khớp.
4. Ra khỏi khối `try-with-resources`, `close()` được gọi tự động; các lời gọi static sau đó trở về hành vi thật, nếu không có phạm vi static mocking khác đang hoạt động.

`MockedStatic` là một `AutoCloseable`. **Đóng scope đúng cách là một phần quan trọng của tính cô lập test**, không phải bước dọn dẹp tùy chọn.

### Điều kiện môi trường

Static mocking của Mockito dựa trên khả năng can thiệp bytecode lúc chạy, thường do **inline mock maker** cung cấp. Trên Mockito 5 với JVM Java thông thường, inline là lựa chọn mặc định; phiên bản cũ hoặc cấu hình `SUBCLASS` có thể không hỗ trợ `mockStatic`. Khả năng instrumentation còn phụ thuộc phiên bản JDK, Java agent, test runner và môi trường như Android/native image.

Các ví dụ ở đây giả định **Java 17+, JUnit Jupiter (JUnit 5), Mockito 5 và một JVM hỗ trợ inline static mocking**. Chúng không khẳng định rằng mọi class của JDK hoặc mọi loại phương thức static đều có thể mock. Đặc biệt, đừng cố mock những thành phần cốt lõi của JVM chỉ để tránh việc thiết kế dependency dễ kiểm thử.

## 3. SUT mẫu: tính tổng tiền bằng bảng thuế static

Xét lớp tiện ích chứa bảng thuế đơn giản. Dữ liệu thật ở ví dụ này cố ý **khác** dữ liệu mà unit test sẽ stub, để có thể kiểm tra scope đã được đóng:

```java
final class RegionalTaxRates {
    private RegionalTaxRates() {}

    static int rateBps(String region) {
        // Ví dụ production đơn giản: VN = 8%, vùng khác = 0%.
        return "VN".equals(region) ? 800 : 0;
    }
}
```

`bps` (*basis points*) nghĩa là một phần mười nghìn. `800 bps = 8%`, `1_000 bps = 10%`. SUT chứa logic nghiệp vụ tính tổng tiền:

```java
final class TaxQuoteService {
    long totalWithTax(String region, long subtotal) {
        if (region == null || region.isBlank() || subtotal < 0) {
            throw new IllegalArgumentException("Invalid quote");
        }

        int bps = RegionalTaxRates.rateBps(region);
        long tax = Math.multiplyExact(subtotal, bps) / 10_000;
        return Math.addExact(subtotal, tax);
    }
}
```

Trong hệ thống thật, `RegionalTaxRates.rateBps` có thể gọi thư viện khó thay thế hoặc đọc cấu hình toàn cục. Ở đây, lớp được viết đủ đơn giản để người học tập trung vào cơ chế mock static. **SUT là `TaxQuoteService` thật**; mock lớp này sẽ bỏ qua chính công thức ta muốn kiểm tra.

## 4. Stub kết quả static, rồi kiểm tra đầu ra và lời gọi

Test sau muốn mô phỏng tỷ lệ thuế `10%` cho khu vực `VN`, bất kể bảng tỷ lệ thật đang chứa `8%`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class TaxQuoteStaticMockTest {
    @Test
    void usesStubbedStaticRateAndVerifiesCall() {
        TaxQuoteService service = new TaxQuoteService();

        try (MockedStatic<RegionalTaxRates> rates =
                 mockStatic(RegionalTaxRates.class)) {
            // Given: override đúng lời gọi static cần thiết.
            rates.when(() -> RegionalTaxRates.rateBps("VN"))
                .thenReturn(1_000);

            // When: gọi SUT thật bên trong scope.
            long result = service.totalWithTax("VN", 100_000L);

            // Then: bảo vệ kết quả nghiệp vụ.
            assertEquals(110_000L, result);

            // Then: xác minh lời gọi static có đối số đúng.
            rates.verify(() -> RegionalTaxRates.rateBps("VN"));
        }

        // Sau khi close, static method trở về hành vi thật.
        assertEquals(800, RegionalTaxRates.rateBps("VN"));
    }
}
```

Ba bằng chứng khác nhau trong test:

- **Stubbing**: `rates.when(...).thenReturn(1_000)` sắp xếp điều kiện test; riêng dòng này **không chứng minh** SUT đã thực hiện nghiệp vụ.
- **Assertion**: `assertEquals(110_000L, result)` kiểm tra tổng tiền thực tế của `TaxQuoteService`; nếu service quên cộng thuế, test sẽ thất bại.
- **Verification**: `rates.verify(() -> RegionalTaxRates.rateBps("VN"))` kiểm tra lời gọi có đúng `"VN"` như hợp đồng không. Chỉ cần câu lệnh này nếu việc sử dụng đúng khu vực thực sự quan trọng.

Ở một test chỉ kiểm tra công thức, assertion trên kết quả có thể đã đủ. Ngược lại, nếu chỉ verify một lần gọi mà không assert tổng tiền, lỗi trả về một tổng sai vẫn có thể lọt qua.

### Static mock chưa stub trả gì?

Trong scope `mockStatic(RegionalTaxRates.class)` dùng answer mặc định của Mockito, **các lời gọi static chưa được stub không tự chạy phương thức thật**. Với phương thức trả `int`, kết quả không được stub thường là `0`. Vì vậy, nếu test gọi `service.totalWithTax("SG", 100_000L)` nhưng chỉ stub `"VN"`, việc tính toán có thể sử dụng `0 bps` một cách vô tình.

Đừng viết test chỉ mong `100_000L` rồi kết luận bảng thuế tại `"SG"` đúng. Test như thế có thể xanh vì **giá trị mặc định của mock** chứ không vì logic nghiệp vụ đã được bảo vệ. Stub rõ dữ liệu liên quan, kiểm tra cả trường hợp thuế dương và trường hợp ngoại lệ khi cần.

## 5. Kiểm chứng số lần gọi bằng `times` và `never`

`MockedStatic.verify` có overload nhận một `VerificationMode` từ Mockito, chẳng hạn `times(n)` hoặc `never()`. Dùng nó khi số lần gọi thuộc hợp đồng cần bảo vệ.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.times;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class MultipleStaticCallsTest {
    @Test
    void tracksTwoReadsWithinOneScope() {
        TaxQuoteService service = new TaxQuoteService();

        try (MockedStatic<RegionalTaxRates> rates =
                 mockStatic(RegionalTaxRates.class)) {
            rates.when(() -> RegionalTaxRates.rateBps("VN"))
                .thenReturn(1_000, 1_500);

            assertEquals(110_000L, service.totalWithTax("VN", 100_000L));
            assertEquals(115_000L, service.totalWithTax("VN", 100_000L));

            rates.verify(
                () -> RegionalTaxRates.rateBps("VN"),
                times(2)
            );
        }
    }
}
```

`thenReturn(1_000, 1_500)` thiết lập **hai câu trả lời theo thứ tự các lời gọi khớp**. Nếu có lời gọi thứ ba với đối số đó, Mockito thường tiếp tục dùng **câu trả lời cuối** `1_500`. Trong bài thực hành, hãy xác minh số lượt đọc nếu số lượt đó thực sự được yêu cầu; đừng buộc service phải gọi một helper chính xác hai lần chỉ vì triển khai hiện tại tình cờ như vậy.

Với trường hợp **không được gọi**, nên ưu tiên kiểm tra theo đúng ranh giới:

```java
// Có scope rates và SUT đã chạy trước đó.
rates.verify(
    () -> RegionalTaxRates.rateBps("FORBIDDEN"),
    org.mockito.Mockito.never()
);
```

`never()` chỉ cấm **lời gọi khớp chính xác với biểu thức**; nếu `rateBps("VN")` đã xảy ra, verification trên `"FORBIDDEN"` vẫn có thể PASS. Muốn khẳng định cả class **không có lời gọi static nào** trong scope, dùng `rates.verifyNoInteractions()`.

## 6. Đầu vào không hợp lệ: xác minh không có lời gọi static

`TaxQuoteService.totalWithTax` từ chối `region` trống trước khi đọc bảng tỷ lệ. Đây là tình huống `verifyNoInteractions()` bảo vệ hành vi có ý nghĩa: không truy xuất bảng thuế khi yêu cầu chưa qua validation.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class StaticNoInteractionsTest {
    @Test
    void rejectsBadInputBeforeReadingRate() {
        TaxQuoteService service = new TaxQuoteService();

        try (MockedStatic<RegionalTaxRates> rates =
                 mockStatic(RegionalTaxRates.class)) {
            assertThrows(
                IllegalArgumentException.class,
                () -> service.totalWithTax("  ", 100_000L)
            );

            rates.verifyNoInteractions();
        }
    }
}
```

Không stub `rateBps(...)` trong test trên, vì SUT **không được chạm đến** phương thức đó. Stubbing thừa làm test khó đọc và có thể gây cảnh báo strict stubbing tùy cấu hình.

Mockito cũng có `rates.verifyNoMoreInteractions()` để bảo đảm không có tương tác static **chưa được verify** trong scope. Chỉ dùng khi việc cấm những lời gọi khác thật sự là một phần của hợp đồng. Dùng nó ở mọi test sẽ tạo nhiều ràng buộc không cần thiết và khiến test dễ thất bại khi refactor.

## 7. Mô phỏng ngoại lệ của một lời gọi static

Thay vì trả một tỷ lệ, ta có thể yêu cầu static mock ném lỗi:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class StaticFailureTest {
    @Test
    void propagatesRateLookupFailure() {
        TaxQuoteService service = new TaxQuoteService();

        try (MockedStatic<RegionalTaxRates> rates =
                 mockStatic(RegionalTaxRates.class)) {
            rates.when(() -> RegionalTaxRates.rateBps("VN"))
                .thenThrow(new IllegalStateException("rates unavailable"));

            IllegalStateException actual = assertThrows(
                IllegalStateException.class,
                () -> service.totalWithTax("VN", 100_000L)
            );

            assertEquals("rates unavailable", actual.getMessage());
            rates.verify(() -> RegionalTaxRates.rateBps("VN"));
        }
    }
}
```

`thenThrow(...)` chỉ định hành vi lỗi cho lời gọi static khớp. `assertThrows` mới chứng minh chính sách **truyền tiếp lỗi** của SUT; `verify` xác nhận đúng điểm truy cập. Nếu SUT có quy tắc chuyển lỗi thành một ngoại lệ nghiệp vụ khác, test cần assert **loại ngoại lệ mới** và `cause` phù hợp, thay vì chỉ kiểm tra Mockito đã ném một lỗi.

**Lưu ý hợp đồng Java:** khi mô phỏng **checked exception** bằng `thenThrow`, loại checked exception phải tương thích với `throws` của phương thức được mock. Với `rateBps` không khai báo `throws IOException`, không được tùy tiện stub `new IOException(...)`. Một `IllegalStateException` là unchecked exception nên hợp lệ ở ví dụ trên.

## 8. Mock phương thức static `void`

Một phương thức static trả `void` cũng có thể được điều khiển trong scope. Với API `MockedStatic.when(Verification)`, lambda mô tả chính lời gọi static nên có thể chứa phương thức `void`; không viết kiểu `Mockito.when(AuditTrail.record(...))` như đối với phương thức trả giá trị.

```java
final class AuditTrail {
    private AuditTrail() {}

    static void record(String event) {
        // Adapter thật có thể ghi log hoặc đẩy message.
    }
}

final class PaymentAuditService {
    void markPaid() {
        AuditTrail.record("PAYMENT_PAID");
    }
}
```

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class StaticVoidTest {
    @Test
    void verifiesVoidCallAndCanStubFailure() {
        PaymentAuditService service = new PaymentAuditService();

        try (MockedStatic<AuditTrail> audit =
                 mockStatic(AuditTrail.class)) {
            audit.when(() -> AuditTrail.record("PAYMENT_PAID"))
                .thenThrow(new IllegalStateException("audit unavailable"));

            IllegalStateException error = assertThrows(
                IllegalStateException.class,
                service::markPaid
            );

            assertEquals("audit unavailable", error.getMessage());
            audit.verify(() -> AuditTrail.record("PAYMENT_PAID"));
        }
    }
}
```

Với **static mock mặc định**, lời gọi `void` chưa stub thường không chạy implementation thật. Có thể chỉ `audit.verify(() -> AuditTrail.record("PAYMENT_PAID"))` sau khi gọi SUT nếu mục tiêu là kiểm tra có yêu cầu ghi audit; không cần `thenThrow` cho mọi test. Việc verify **mock static** không chứng minh log đã được ghi vào hệ thống thật — kiểm thử adapter là một cấp độ khác.

## 9. Argument matcher trong `mocked.when` và `mocked.verify`

Mockito hỗ trợ argument matcher trong những lời gọi được biểu diễn bằng lambda của `MockedStatic`:

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mockStatic;

try (MockedStatic<RegionalTaxRates> rates =
         mockStatic(RegionalTaxRates.class)) {
    rates.when(() -> RegionalTaxRates.rateBps(anyString()))
        .thenReturn(1_000);

    long quote = new TaxQuoteService().totalWithTax("VN", 100_000L);

    rates.verify(() -> RegionalTaxRates.rateBps(anyString()));
    assertEquals(110_000L, quote);
}
```

Ở đây `anyString()` khớp các chuỗi **không null**. Tuy nhiên, matcher rộng có thể làm test xanh ngay cả khi SUT truyền `"WRONG-REGION"`. Nếu **đúng mã vùng** là một phần hợp đồng, nên stub hoặc verify với `"VN"`, hoặc dùng matcher có ngữ nghĩa đủ chặt.

Quy tắc Mockito vẫn áp dụng: nếu một lời gọi static có nhiều tham số và bạn dùng matcher cho một đối số, các đối số còn lại cũng phải là matcher (ví dụ `eq("VN")`). Không dùng matcher ngoài ngữ cảnh Mockito như một cách tạo dữ liệu thật. Khi có overload, chọn matcher đúng kiểu để Java chọn đúng chữ ký.

## 10. Cạm bẫy về vòng đời và thread

**Static mocking có phạm vi và gắn với thread đang tạo scope**. Đó là điểm khác biệt quan trọng so với việc truyền một mock qua constructor.

| Tình huống | Rủi ro | Cách làm nên chọn |
|---|---|---|
| Tạo `MockedStatic` nhưng quên `close()` | Phạm vi mock còn hoạt động trên thread đó; test khác có thể bị ảnh hưởng | Luôn dùng `try-with-resources` |
| Gọi SUT sau khi scope đã đóng | Lời gọi static quay lại code thật | Đặt **Act và Then** trong scope |
| Gọi SUT ở thread khác hoặc qua `CompletableFuture` | Scope tạo ở thread test không tự áp dụng sang thread làm việc | Inject dependency được mock, hoặc kiểm thử ở đúng thread/ranh giới |
| Mở chồng một static mock cùng class trên cùng thread khi scope cũ còn hoạt động | Mockito có thể báo đã đăng ký static mock cho class đó | Đóng scope trước khi mở scope khác |
| Nhiều test chạy song song và dựa vào trạng thái static toàn cục | Kết quả khó hiểu nếu dựa trên thứ tự hoặc trạng thái dùng chung | Thiết kế test độc lập, không chia sẻ scope giữa các thread |
| Cấu hình `CALLS_REAL_METHODS` mà quên rằng phương thức chưa stub có thể chạy thật | I/O hoặc side effect bất ngờ | Dùng static mock mặc định và stub rõ hành vi cần thiết |

`MockedStatic` không nên được truyền tùy tiện giữa các thread; thao tác trên scope ở thread khác thread tạo ra nó không được bảo đảm an toàn. Nếu mã production chạy bất đồng bộ, việc mock static trong thread của JUnit có thể **không chặn** lời gọi ở worker thread. Đây thường là tín hiệu nên tách static dependency bằng một interface dễ inject.

### Vì sao `try-with-resources` quan trọng hơn `@AfterEach` thủ công?

Một khối `try-with-resources` đóng `MockedStatic` cả khi assertion thất bại hoặc ném ngoại lệ. `@AfterEach` vẫn có thể phù hợp nếu test có lý do cần scope xuyên suốt lifecycle, nhưng sẽ đòi hỏi quản lý field và dọn dẹp cẩn thận hơn. Với **một hành vi trong một test**, scope cục bộ thường dễ đọc, rõ phạm vi và ít có nguy cơ rò mock.

Không sử dụng `reset` như một cách thay cho `close()`: reset stubbing/tương tác không đồng nghĩa **hủy đăng ký** static mock trên thread.

## 11. Khi static mocking là lựa chọn tạm thời, adapter là lựa chọn lâu dài

Mock static hữu ích khi mã legacy hoặc một SDK bắt buộc dùng `Class.method(...)`. Nhưng nó có thể khiến test phụ thuộc vào cơ chế instrument bytecode, phiên bản Mockito và điều kiện thread. Nếu chủ động thiết kế mã mới, hãy thử đưa phụ thuộc ra thành một interface:

```java
interface TaxRateProvider {
    int rateBps(String region);
}

final class StaticTaxRateAdapter implements TaxRateProvider {
    @Override
    public int rateBps(String region) {
        return RegionalTaxRates.rateBps(region);
    }
}

final class InjectableTaxQuoteService {
    private final TaxRateProvider rates;

    InjectableTaxQuoteService(TaxRateProvider rates) {
        this.rates = rates;
    }

    long totalWithTax(String region, long subtotal) {
        if (region == null || region.isBlank() || subtotal < 0) {
            throw new IllegalArgumentException("Invalid quote");
        }
        int bps = rates.rateBps(region);
        return Math.addExact(
            subtotal, Math.multiplyExact(subtotal, bps) / 10_000
        );
    }
}
```

Test service không cần static mock nữa:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class InjectableTaxQuoteServiceTest {
    @Test
    void usesInjectedRate() {
        TaxRateProvider rates = mock(TaxRateProvider.class);
        when(rates.rateBps("VN")).thenReturn(1_000);
        InjectableTaxQuoteService service =
            new InjectableTaxQuoteService(rates);

        assertEquals(110_000L, service.totalWithTax("VN", 100_000L));
    }
}
```

Ưu điểm là service có **dependency tường minh**, unit test không cần instrumentation của class static và có thể dùng cùng test double trên nhiều môi trường. Đổi lại, ta phải thêm abstraction và wiring cho production. Không cần bọc mọi hàm static thuần, xác định và không gây side effect (ví dụ `Math.max`, hàm chuẩn hóa chuỗi tự viết); thường tốt hơn là **gọi hàm thuần thật** và assert kết quả.

Với đồng hồ hệ thống hoặc sinh ID, cân nhắc inject `Clock`, một `IdGenerator` hoặc `Supplier<String>` thay vì mock trực tiếp `System.currentTimeMillis()`, `UUID.randomUUID()` hay một API nền tảng khó can thiệp. Test sẽ ít phụ thuộc cấu hình Mockito và dễ điều khiển tình huống biên.

## 12. Những sai lầm cần tránh

| Hiện tượng | Nguyên nhân có thể | Cách khắc phục |
|---|---|---|
| `MissingMethodInvocationException` khi dùng `when(Class.staticMethod())` | Lời gọi static không được biểu diễn qua `MockedStatic` | Tạo scope `mockStatic`, dùng `mocked.when(() -> Class.staticMethod())` |
| `verify(mock).method()` không phản ánh static call | API `verify` thường dành cho instance mock | Dùng `mocked.verify(() -> Class.staticMethod())` |
| Test đột nhiên gọi code thật sau một khối `try` | Scope đã đóng trước khi SUT thực thi | Đặt lời gọi SUT trong scope |
| Test khác ảnh hưởng bởi mock static từ test trước | Quên đóng `MockedStatic` | `try-with-resources` và tránh chia sẻ scope |
| Lỗi mock maker không hỗ trợ static | Đang dùng SUBCLASS, JVM/agent hạn chế hoặc cấu hình cũ | Kiểm tra phiên bản Mockito/JDK và cơ chế instrumentation |
| `verifyNoInteractions` FAIL dù assertion kết quả PASS | SUT có gọi static, hoặc test lỡ gọi static trong scope | Phân biệt các lời gọi dùng để stubbing, kiểm chứng và lời gọi SUT; kiểm tra đúng hợp đồng |
| `assertEquals(0, ...)` PASS dù chưa stub | Mock trả giá trị mặc định thay vì code thật | Stub đúng đầu vào và có ca test phân biệt đúng/sai |
| Test kiểm tra từng static helper nội bộ | Over-verification làm test dễ vỡ khi refactor | Ưu tiên đầu ra, chỉ verify các tương tác thật sự là hợp đồng |

## 13. Tự kiểm tra kiến thức

**Câu 1.** Vì sao `Mockito.verify(RegionalTaxRates.class)` không phải cách kiểm chứng lời gọi `rateBps(...)`?

**Đáp án:** `verify` thường nhận một instance mock, còn `RegionalTaxRates.rateBps` là phương thức static của class. Dùng `MockedStatic<RegionalTaxRates>` rồi `mocked.verify(() -> RegionalTaxRates.rateBps(...))`.

**Câu 2.** Cách ngắn và an toàn để mở và đóng static mock trong một test là gì?

**Đáp án:** `try (MockedStatic<Type> mocked = mockStatic(Type.class)) { ... }`. `close()` được gọi tự động khi rời scope, kể cả khi assertion ném lỗi.

**Câu 3.** Một test đã stub `rateBps("VN")` nhưng SUT gọi `rateBps("SG")` và nhận `0`. Điều gì cần kiểm tra?

**Đáp án:** Lời gọi `"SG"` không khớp stub nên Mockito dùng giá trị mặc định của `int` trong static mock. Cần xét lại dữ liệu đầu vào, stub hoặc verify đúng vùng, rồi assert kết quả phân biệt được hành vi sai.

**Câu 4.** Làm sao kiểm chứng lời gọi static xảy ra chính xác hai lần?

**Đáp án:** `mocked.verify(() -> RegionalTaxRates.rateBps("VN"), times(2))`, với `times` từ `Mockito`. Chỉ dùng nếu số lần gọi là hợp đồng.

**Câu 5.** Scope `mockStatic` tạo ở thread JUnit có tự áp dụng cho lời gọi static trong thread khác không?

**Đáp án:** Không. Static mocking của Mockito có phạm vi theo thread tạo scope, vì vậy code bất đồng bộ cần được thiết kế và kiểm thử cẩn thận; inject phụ thuộc thường tốt hơn.

**Câu 6.** Nếu đối tượng đang kiểm thử chỉ gọi `Math.max(a, b)` thuần và xác định, có nên mock static `Math` để test không?

**Đáp án:** Thường không. Hãy dùng `Math.max` thật và assert đầu ra. Static mocking phù hợp hơn khi cần cô lập một phụ thuộc static có tác dụng phụ hoặc không kiểm soát được.

### Ghi nhớ

- `mockStatic(Type.class)` mở scope cho static mocking; dùng `try-with-resources` để **luôn đóng** scope.
- `mocked.when(() -> Type.method(args)).thenReturn(value)` khai báo hành vi; `mocked.verify(() -> Type.method(args))` kiểm chứng lời gọi.
- `times(n)`, `never()` và `verifyNoInteractions()` kiểm tra các yêu cầu khác nhau về số lần và sự tồn tại của tương tác.
- Static mock mặc định có thể trả **giá trị mặc định** cho lời gọi chưa stub; stubbing không thay thế assertion trên kết quả của SUT.
- Phạm vi `MockedStatic` gắn với **thread** và phụ thuộc vào khả năng của mock maker/JVM, không phải lời giải chung cho mọi static API.
- Mock static hữu ích với legacy code; với thiết kế mới, **dependency injection hoặc adapter** thường giúp test dễ hiểu, ít side effect và ít dễ vỡ khi refactor hơn.
