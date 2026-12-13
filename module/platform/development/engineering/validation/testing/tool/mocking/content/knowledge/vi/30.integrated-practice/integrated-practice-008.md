# Thay phụ thuộc static bằng adapter có thể tiêm

Một class Java gọi trực tiếp API static của thư viện bên ngoài thường rất khó cô lập trong unit test. Ví dụ, service tính hóa đơn gọi `LegacyTaxSdk.calculateTax(...)` ở mọi lần chạy. Test phải mock static, phụ thuộc vào mock maker đặc biệt hoặc chạm vào trạng thái toàn cục của SDK. Khi muốn thay SDK, kiểm tra lỗi, giả lập dữ liệu hay chạy test song song, sự phụ thuộc đó trở thành một điểm ghép chặt.

Cách giải quyết bền vững là đặt một **adapter** quanh API static, định nghĩa một **interface/port** thuộc quyền sở hữu của ứng dụng, rồi **tiêm port vào service qua constructor**. Service chỉ biết hợp đồng mà nó cần; adapter chịu trách nhiệm gọi thư viện static. Unit test của service mock port bằng Mockito, còn adapter được kiểm tra riêng ở ranh giới tích hợp.

Bài này thuộc chương **Thực hành tổng hợp** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Ta sẽ thực hành Java 17, JUnit 5 và Mockito trên cùng một ví dụ tính hóa đơn: bắt đầu từ static dependency khó test, viết characterization test cho hành vi cũ, tách port và adapter, lắp ráp implementation ở composition root, rồi viết test cho service và adapter. Mục tiêu là cô lập phụ thuộc mà vẫn giữ nguyên kết quả, exception và các hành vi quan sát được.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

1. Nhận ra static call nào đang kéo logic nghiệp vụ phụ thuộc vào SDK, utility hoặc trạng thái toàn cục.
2. Xác định hợp đồng tối thiểu mà service thực sự cần từ thư viện ngoài.
3. Tạo interface/port do ứng dụng sở hữu và adapter hiện thực port bằng lời gọi static.
4. Tiêm adapter vào service qua constructor, không để service tự tìm hoặc tự tạo dependency.
5. Dùng Mockito stub/verify port trong unit test mà không mock static SDK ở mọi test.
6. Kiểm tra adapter riêng, quản lý đúng vòng đời của `MockedStatic` nếu dùng static mocking.
7. Phân biệt unit test của service, test adapter và integration/contract test của SDK.
8. Giữ hành vi cũ khi chuyển đổi, bao gồm validation, kết quả, lỗi và dữ liệu truyền đi.

## 2. Bài toán và hợp đồng nghiệp vụ

Giả sử ứng dụng có chức năng tính tổng hóa đơn. Người gọi cung cấp số tiền hàng bằng VND; service lấy số thuế từ một thư viện cũ có API static rồi trả về hóa đơn gồm tiền hàng, tiền thuế và tổng tiền.

Hợp đồng minh họa:

- Số tiền hàng không được âm.
- Gọi bộ tính thuế với **đúng số tiền hàng**.
- Thuế trả về không được âm.
- Tổng tiền không được tràn kiểu `long`.
- Kết quả chứa đúng tiền hàng, thuế và tổng.
- Nếu bộ tính thuế ném exception, service truyền lỗi ra ngoài.
- Nếu input không hợp lệ, không gọi dependency tính thuế.

Để tập trung vào kỹ thuật kiểm thử, SDK mẫu bên dưới trả thuế bằng 10% số tiền hàng với phép chia nguyên. Đây **chỉ là quy tắc giả lập cho bài tập**, không phải hướng dẫn tính thuế hay quy định thuế thực tế.

```mermaid
flowchart TD
    A["InvoiceService.calculate(subtotal)"] --> B{"subtotal hợp lệ?"}
    B -- "Không" --> C["IllegalArgumentException"]
    B -- "Có" --> D["TaxCalculatorPort.calculateTax"]
    D --> E{"tax hợp lệ và tổng không tràn?"}
    E -- "Không" --> F["IllegalStateException"]
    E -- "Có" --> G["Invoice(subtotal, tax, total)"]
```

## 3. Mã cũ: service gọi trực tiếp API static

Giả sử thư viện legacy cung cấp class sau. Trong dự án thật, class này thuộc SDK/vendor package và ta không sửa được:

```java
public final class LegacyTaxSdk {
    private LegacyTaxSdk() {}

    public static long calculateTax(long subtotalVnd) {
        // Logic minh họa. SDK thật có thể đọc cấu hình hoặc gọi dịch vụ.
        return subtotalVnd / 10;
    }
}
```

Service cũ gọi thẳng static method:

```java
record Invoice(
    long subtotalVnd,
    long taxVnd,
    long totalVnd
) {}

final class LegacyInvoiceService {
    Invoice calculate(long subtotalVnd) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException(
                "Subtotal must not be negative");
        }

        // Phụ thuộc trực tiếp vào static API bên ngoài.
        long tax = LegacyTaxSdk.calculateTax(subtotalVnd);

        if (tax < 0 || tax > Long.MAX_VALUE - subtotalVnd) {
            throw new IllegalStateException("Invalid tax result");
        }

        return new Invoice(
            subtotalVnd, tax, subtotalVnd + tax);
    }
}
```

Với code này, unit test không thể đơn giản truyền một test double vào constructor vì service không có constructor dependency. Một cách kiểm tra cũ là dùng Mockito static mocking:

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

class LegacyInvoiceServiceTest {
    @Test
    void calculatesInvoiceUsingLegacyStaticSdk() {
        try (MockedStatic<LegacyTaxSdk> sdk =
                 mockStatic(LegacyTaxSdk.class)) {
            sdk.when(() -> LegacyTaxSdk.calculateTax(10_000L))
                .thenReturn(800L);

            Invoice actual =
                new LegacyInvoiceService().calculate(10_000L);

            assertEquals(new Invoice(10_000L, 800L, 10_800L), actual);
            sdk.verify(() -> LegacyTaxSdk.calculateTax(10_000L));
        }
    }
}
```

Test này có thể hữu ích để characterization hành vi cũ hoặc kiểm tra adapter, nhưng nó làm test nghiệp vụ biết trực tiếp tên class static của vendor. Khi service có nhiều static dependency, test phải quản lý nhiều static scope. Việc thay vendor hoặc thay cơ chế lấy thuế sẽ lan sang test của service.

**Mục tiêu refactor:** giữ nguyên hợp đồng `LegacyInvoiceService.calculate(long)` nhưng chuyển static call ra ngoài service.

## 4. Bước 1 — Định nghĩa port theo nhu cầu của ứng dụng

Không tạo interface phản chiếu toàn bộ SDK nếu service chỉ cần một thao tác. Đặt tên theo **ý nghĩa nghiệp vụ mà ứng dụng cần**:

```java
interface TaxCalculatorPort {
    long calculateTax(long subtotalVnd);
}
```

Port này thuộc ứng dụng. Nó không cần biết vendor có class tên gì, method static hay instance, HTTP hay file cấu hình. Nó chỉ nói service cần một số tiền thuế cho một số tiền hàng.

Model `Invoice` vẫn là:

```java
record Invoice(
    long subtotalVnd,
    long taxVnd,
    long totalVnd
) {}
```

Tên interface nên thể hiện **vai trò ở phía ứng dụng**. Ví dụ `TaxCalculatorPort`, `ExchangeRateProvider` hoặc `IdentityLookup` thường dễ đọc hơn `LegacyTaxSdkWrapper2`. Tên adapter mới có thể nhắc tới vendor vì adapter là nơi chịu trách nhiệm tích hợp với vendor.

## 5. Bước 2 — Viết adapter bao quanh static method

Adapter triển khai port và chuyển tiếp lời gọi:

```java
final class LegacyTaxSdkAdapter implements TaxCalculatorPort {
    @Override
    public long calculateTax(long subtotalVnd) {
        return LegacyTaxSdk.calculateTax(subtotalVnd);
    }
}
```

Adapter có trách nhiệm:

- Gọi đúng static API của SDK.
- Chuyển đổi kiểu dữ liệu nếu SDK và ứng dụng dùng kiểu khác nhau.
- Ánh xạ exception vendor sang exception thuộc hợp đồng ứng dụng nếu cần.
- Không để chi tiết SDK rò rỉ vào service.

**Không đưa logic nghiệp vụ invoice vào adapter.** Adapter là lớp chuyển đổi biên; quyết định tính tổng, validation và cách phản hồi lỗi thuộc service/domain.

Nếu static API nhận nhiều tham số kỹ thuật nhưng ứng dụng chỉ cần một khái niệm, adapter có thể tạo request vendor:

```java
// Minh họa nếu SDK yêu cầu nhiều đối số:
// return LegacyTaxSdk.quote(
//     subtotalVnd, LegacyRegion.DEFAULT, LegacyMode.STANDARD
// ).taxAmount();
```

Những giá trị kỹ thuật như region mặc định, mode, client config nên được quyết định ở composition/configuration phù hợp; không rải chúng khắp service và test nghiệp vụ.

## 6. Bước 3 — Tiêm port vào service bằng constructor

Service mới nhận `TaxCalculatorPort`. Phần logic tính hóa đơn vẫn giữ nguyên:

```java
import java.util.Objects;

interface InvoiceUseCase {
    Invoice calculate(long subtotalVnd);
}

final class InvoiceService implements InvoiceUseCase {
    private final TaxCalculatorPort taxCalculator;

    InvoiceService(TaxCalculatorPort taxCalculator) {
        this.taxCalculator = Objects.requireNonNull(taxCalculator);
    }

    @Override
    public Invoice calculate(long subtotalVnd) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException(
                "Subtotal must not be negative");
        }

        long tax = taxCalculator.calculateTax(subtotalVnd);

        if (tax < 0 || tax > Long.MAX_VALUE - subtotalVnd) {
            throw new IllegalStateException("Invalid tax result");
        }

        return new Invoice(
            subtotalVnd, tax, subtotalVnd + tax);
    }
}
```

Điểm khác biệt quan trọng:

| Trước refactor | Sau refactor |
| --- | --- |
| `LegacyInvoiceService` tự gọi `LegacyTaxSdk.calculateTax` | `InvoiceService` gọi `TaxCalculatorPort.calculateTax` |
| Service phụ thuộc tên và cách gọi SDK | Service phụ thuộc interface do ứng dụng sở hữu |
| Unit test phải mock static hoặc chạy SDK thật | Unit test truyền Mockito mock vào constructor |
| Đổi vendor có thể sửa service | Đổi vendor thường chỉ sửa adapter và composition root |

**Constructor injection** làm dependency hiện ra ngay khi tạo SUT. Không dùng `new LegacyTaxSdkAdapter()` bên trong `InvoiceService`; nếu service tự tạo adapter, test vẫn khó thay thế dependency và inversion of control chưa đạt được.

## 7. Bước 4 — Lắp ráp adapter tại composition root

Ở nơi ứng dụng khởi tạo object graph, chọn implementation production:

```java
TaxCalculatorPort taxCalculator = new LegacyTaxSdkAdapter();
InvoiceUseCase invoiceService = new InvoiceService(taxCalculator);
```

Đây là **composition root**: nơi ứng dụng kết nối interface với implementation. Service không cần biết adapter được tạo bằng constructor nào.

Nếu dùng Spring, cấu hình có thể tương tự:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class InvoiceConfiguration {
    @Bean
    TaxCalculatorPort taxCalculatorPort() {
        return new LegacyTaxSdkAdapter();
    }

    @Bean
    InvoiceUseCase invoiceUseCase(TaxCalculatorPort taxCalculator) {
        return new InvoiceService(taxCalculator);
    }
}
```

Đoạn Spring chỉ là một cách lắp ráp; bài tập không yêu cầu Spring. Nếu dự án dùng CDI, Guice hoặc composition root thủ công, giữ nguyên nguyên tắc: **một nơi quyết định adapter nào được dùng**.

## 8. Bước 5 — Unit test service bằng Mockito

Sau khi refactor, test của service không còn biết `LegacyTaxSdk`. Ta mock port:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class InvoiceServiceTest {
    @Mock
    TaxCalculatorPort taxCalculator;

    InvoiceService service;

    @BeforeEach
    void setUp() {
        service = new InvoiceService(taxCalculator);
    }

    @Test
    void calculatesTotalFromTaxReturnedByPort() {
        when(taxCalculator.calculateTax(10_000L))
            .thenReturn(800L);

        Invoice actual = service.calculate(10_000L);

        assertEquals(new Invoice(10_000L, 800L, 10_800L), actual);

        ArgumentCaptor<Long> subtotal =
            ArgumentCaptor.forClass(Long.class);
        verify(taxCalculator, times(1))
            .calculateTax(subtotal.capture());
        assertEquals(10_000L, subtotal.getValue());
    }
}
```

Test có ba phần rõ:

1. **Arrange:** stub port để trả `800`.
2. **Act:** gọi service thật với `10_000`.
3. **Assert/verify:** kiểm tra invoice và xác minh service gửi đúng input tới port đúng một lần.

`ArgumentCaptor<Long>` nhận giá trị primitive `long` dưới dạng boxed `Long`. Với một tham số cố định, `verify(taxCalculator).calculateTax(10_000L)` cũng đủ; captor hữu ích khi muốn đọc và kiểm tra đối số theo nhiều điều kiện hoặc dữ liệu được tạo trong SUT.

Không cần `verifyNoMoreInteractions(taxCalculator)` ở cuối test. `times(1)` đã bảo vệ số lần gọi method tính thuế, và port này chỉ có một method. Khi interface được mở rộng sau này, test không nên tự động cấm mọi method hợp lệ mới nếu hợp đồng không yêu cầu.

## 9. Test input không hợp lệ: dependency chưa được gọi

Validation phải xảy ra trước khi gọi port:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

// Thêm vào InvoiceServiceTest.
@Test
void rejectsNegativeSubtotalBeforeCallingTaxPort() {
    assertThrows(IllegalArgumentException.class,
        () -> service.calculate(-1L));

    verifyNoInteractions(taxCalculator);
}
```

Đây là negative verification có ý nghĩa: nếu refactor vô tình gọi SDK trước validation, test sẽ thất bại. Không cần stub tax cho test này vì port không được gọi.

Có thể mở rộng thành parameterized test cho các trường hợp âm và bằng không tùy hợp đồng. Trong bài tập này, `0` là hợp lệ và cho phép tính thuế bằng 0; không được tự ý coi 0 là invalid.

## 10. Test phản hồi không hợp lệ từ adapter

Service phải bảo vệ invariant ngay cả khi dependency trả dữ liệu sai:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.verify;

// Thêm vào InvoiceServiceTest.
@Test
void rejectsNegativeTaxReturnedByPort() {
    when(taxCalculator.calculateTax(10_000L))
        .thenReturn(-1L);

    assertThrows(IllegalStateException.class,
        () -> service.calculate(10_000L));

    verify(taxCalculator).calculateTax(10_000L);
}
```

Không verify `verifyNoInteractions(taxCalculator)` ở đây: port **phải được gọi** và đã trả dữ liệu không hợp lệ. Assertion bảo vệ rằng service không tạo invoice sai.

Trường hợp tràn tổng tiền:

```java
@Test
void rejectsTotalThatWouldOverflowLong() {
    when(taxCalculator.calculateTax(Long.MAX_VALUE))
        .thenReturn(1L);

    assertThrows(IllegalStateException.class,
        () -> service.calculate(Long.MAX_VALUE));
}
```

Điều kiện `tax > Long.MAX_VALUE - subtotal` trong service tránh phép cộng bị wrap thành số âm. Đây là invariant tính toán của ứng dụng, không phải trách nhiệm của adapter.

## 11. Test adapter: xác minh lời gọi static được chuyển tiếp

Unit test service không cần static mocking, nhưng adapter có nhiệm vụ cụ thể là gọi đúng SDK. Có thể kiểm tra adapter bằng Mockito `MockedStatic` trong một scope ngắn:

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

class LegacyTaxSdkAdapterTest {
    @Test
    void delegatesToLegacyStaticSdk() {
        try (MockedStatic<LegacyTaxSdk> sdk =
                 mockStatic(LegacyTaxSdk.class)) {
            sdk.when(() -> LegacyTaxSdk.calculateTax(12_000L))
                .thenReturn(900L);

            TaxCalculatorPort adapter = new LegacyTaxSdkAdapter();

            assertEquals(900L, adapter.calculateTax(12_000L));
            sdk.verify(() -> LegacyTaxSdk.calculateTax(12_000L));
        }
    }
}
```

Static mock được đóng tự động khi ra khỏi `try`. Điều này giữ test adapter tập trung vào mapping/delegation. Tuy nhiên, test này **chỉ chứng minh adapter gọi đúng method static với tham số đúng**; nó không chứng minh SDK thật hoạt động đúng, kết nối thành công hoặc trả dữ liệu đúng từ hệ thống ngoài.

### Điều kiện phiên bản Mockito

Static mocking được hỗ trợ từ Mockito 3.4.0 với inline mock maker; ở Mockito 5, inline mock maker là mặc định. Dự án dùng phiên bản cũ hơn có thể cần cấu hình `mockito-inline` tương thích. Luôn chọn dependency theo BOM/phiên bản dự án; không nâng riêng một artifact Mockito lên version khác các module còn lại.

Nếu môi trường không hỗ trợ static mocking, có thể kiểm tra adapter bằng seam function ở mục 12 hoặc dùng integration test với SDK sandbox phù hợp.

## 12. Biến thể adapter có function seam để không cần static mock

Một cách khác là tiêm hàm static vào adapter dưới dạng `LongUnaryOperator`. Constructor production vẫn liên kết tới method reference của SDK:

```java
import java.util.Objects;
import java.util.function.LongUnaryOperator;

final class InjectableLegacyTaxAdapter implements TaxCalculatorPort {
    private final LongUnaryOperator calculateTax;

    InjectableLegacyTaxAdapter() {
        this(LegacyTaxSdk::calculateTax);
    }

    InjectableLegacyTaxAdapter(LongUnaryOperator calculateTax) {
        this.calculateTax = Objects.requireNonNull(calculateTax);
    }

    @Override
    public long calculateTax(long subtotalVnd) {
        return calculateTax.applyAsLong(subtotalVnd);
    }
}
```

Test adapter bằng hàm giả:

```java
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class InjectableLegacyTaxAdapterTest {
    @Test
    void forwardsSubtotalToInjectedFunction() {
        AtomicLong received = new AtomicLong(-1L);

        TaxCalculatorPort adapter =
            new InjectableLegacyTaxAdapter(amount -> {
                received.set(amount);
                return 900L;
            });

        assertEquals(900L, adapter.calculateTax(12_000L));
        assertEquals(12_000L, received.get());
    }
}
```

Biến thể này giúp kiểm tra logic chuyển tiếp mà không cần static mock. Nó thêm một constructor test seam, vì vậy **không nhất thiết phải dùng cho mọi adapter**. Với một adapter chỉ có một dòng chuyển tiếp và Mockito static mocking sẵn có, adapter trực tiếp ở mục 5 có thể đơn giản hơn. Chọn cách ít phức tạp nhất mà vẫn kiểm tra được ranh giới.

## 13. So sánh ba cách xử lý static dependency

| Cách | Ưu điểm | Hạn chế | Nên dùng khi |
| --- | --- | --- | --- |
| Service gọi static trực tiếp | Ít code ban đầu | Coupling, test phải mock static hoặc dùng SDK thật | Code legacy chưa thể refactor |
| Adapter + constructor-injected port | Service dễ unit test; thay vendor ở một nơi | Thêm interface và adapter | Đây là lựa chọn mặc định cho dependency ngoài có ý nghĩa nghiệp vụ |
| Adapter + injected function seam | Test adapter không cần static mocking | Thêm abstraction/function injection | Static API khó mock hoặc muốn kiểm tra mapping độc lập |

Không phải mọi static method đều cần adapter. Các hàm thuần túy, deterministic và không giữ trạng thái như `Math.max` hoặc một phép chuyển đổi nhỏ có thể gọi trực tiếp. Adapter đặc biệt có giá trị khi static method:

- Gọi network, file, database hoặc SDK ngoài.
- Đọc environment/global configuration.
- Trả kết quả phụ thuộc thời gian, randomness hoặc trạng thái process.
- Khởi tạo client hoặc cache tĩnh.
- Có exception/kiểu dữ liệu vendor cần chuyển đổi.
- Làm cho test phải phụ thuộc môi trường hoặc khó chạy song song.

**Đừng tạo interface cho mọi utility chỉ vì method là static.** Hãy đánh giá khả năng thay thế, tác dụng phụ và nhu cầu cô lập thực tế.

## 14. Tách nhiều static dependency thành nhiều port

Nếu service gọi nhiều thư viện static:

```java
// Anti-pattern: một class nghiệp vụ phụ thuộc trực tiếp nhiều API.
LegacyTaxSdk.calculateTax(subtotal);
LegacyFxSdk.convertToUsd(amount);
LegacyAuditSdk.writeEntry(orderId);
```

Không nhất thiết gói tất cả vào một interface lớn `LegacySdkFacade`. Hãy xác định các capability mà service cần:

```java
interface TaxCalculatorPort {
    long calculateTax(long subtotalVnd);
}

interface ExchangeRatePort {
    java.math.BigDecimal vndToUsdRate();
}

interface AuditPort {
    void recordInvoice(String invoiceId);
}
```

Mỗi adapter chịu trách nhiệm một biên vendor:

```java
final class LegacyTaxAdapter implements TaxCalculatorPort {
    @Override
    public long calculateTax(long subtotalVnd) {
        return LegacyTaxSdk.calculateTax(subtotalVnd);
    }
}

final class LegacyExchangeRateAdapter implements ExchangeRatePort {
    @Override
    public java.math.BigDecimal vndToUsdRate() {
        return LegacyFxSdk.vndToUsdRate();
    }
}

final class LegacyAuditAdapter implements AuditPort {
    @Override
    public void recordInvoice(String invoiceId) {
        LegacyAuditSdk.writeEntry(invoiceId);
    }
}
```

Các class `LegacyFxSdk` và `LegacyAuditSdk` là **placeholder cho vendor API giả định** trong ví dụ; khi áp dụng, thay bằng đúng thư viện thực tế. Không copy nguyên snippet nếu các API đó chưa tồn tại.

Tách port giúp:

- Test service chỉ mock capability nó sử dụng.
- Đổi vendor thuế không buộc đổi adapter tỷ giá.
- Có thể dùng fake tỷ giá trong test tính toán.
- Không phải static mock nhiều class vendor trong cùng một unit test.

Tuy nhiên, không tạo port quá nhỏ theo từng method helper nội bộ. Ranh giới nên đại diện một capability ổn định, có tên và semantics rõ.

## 15. Chuyển đổi exception tại adapter

SDK có thể ném exception riêng:

```java
final class VendorTaxException extends RuntimeException {
    VendorTaxException(String message) {
        super(message);
    }
}

final class TaxProviderUnavailableException extends RuntimeException {
    TaxProviderUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Nếu hợp đồng ứng dụng không muốn lộ kiểu vendor, adapter có thể ánh xạ:

```java
final class MappingLegacyTaxAdapter implements TaxCalculatorPort {
    @Override
    public long calculateTax(long subtotalVnd) {
        try {
            return LegacyTaxSdk.calculateTax(subtotalVnd);
        } catch (VendorTaxException exception) {
            throw new TaxProviderUnavailableException(
                "Tax provider is unavailable", exception);
        }
    }
}
```

Khi đó test nên chia rõ:

- **Adapter test:** vendor exception được chuyển sang exception ứng dụng, cause được giữ nếu thuộc contract.
- **Service test:** port ném `TaxProviderUnavailableException` thì service truyền lỗi ra hoặc áp dụng chính sách đã định.
- **Integration test:** SDK thật có mapping/transport phù hợp trong môi trường sandbox.

Không bắt service import `VendorTaxException` nếu adapter được thiết kế để che vendor. Ngược lại, nếu ứng dụng chủ ý công khai vendor exception như một phần API, đừng âm thầm đổi semantics trong refactor.

## 16. Những lỗi thường gặp khi áp dụng adapter

| Lỗi thiết kế | Hậu quả | Cách sửa |
| --- | --- | --- |
| Service vẫn gọi static sau khi thêm port | Adapter chỉ tồn tại hình thức | Tìm và bỏ mọi static call khỏi service |
| Service tự tạo `new LegacyTaxSdkAdapter()` | Unit test không thay được dependency | Constructor injection |
| Interface phản chiếu toàn bộ SDK | Domain bị kéo theo kiểu vendor | Port chỉ chứa capability ứng dụng cần |
| Adapter chứa cả logic tính invoice | Business logic khó test, ranh giới mờ | Để adapter chuyển đổi/gọi SDK; service giữ nghiệp vụ |
| Mock static trong mọi test service | Test phụ thuộc vendor và static scope | Mock port trong service test |
| Không test adapter | Có thể truyền nhầm tham số hoặc mapping sai | Adapter delegation/contract test |
| Chỉ test adapter bằng mockStatic rồi tuyên bố SDK thật đúng | Nhầm mock với tích hợp thật | Thêm contract/integration test khi cần |
| Dùng static mutable cache trong adapter | Test song song có thể nhiễm state | Quản lý state rõ, ưu tiên instance dependency |
| Để vendor exception lan vào domain ngoài ý muốn | Domain phụ thuộc SDK | Ánh xạ exception ở adapter nếu contract yêu cầu |
| Adapter trả dữ liệu sai mà service không kiểm tra invariant | Kết quả domain sai | Validate dữ liệu ở ranh giới phù hợp |
| Tạo abstraction cho mọi hàm thuần | Nhiều lớp không đem lại khả năng thay thế | Chỉ adapter hóa dependency có tác dụng phụ/coupling thực |

## 17. Static mocking có giới hạn vòng đời và thread

`MockedStatic` là resource có scope. Dùng `try-with-resources` để bảo đảm đóng:

```java
try (MockedStatic<LegacyTaxSdk> sdk =
         mockStatic(LegacyTaxSdk.class)) {
    sdk.when(() -> LegacyTaxSdk.calculateTax(1_000L))
        .thenReturn(100L);

    // Chỉ thực hiện hành vi đồng bộ trong scope này.
}
```

Các điểm cần nhớ:

- Static mock của Mockito được quản lý theo **thread tạo scope**; đừng giả định worker thread khác sẽ thấy cùng stub.
- Không mở static mock ở một test rồi để nó ảnh hưởng sang test khác.
- Không để `MockedStatic` trong field static dùng chung.
- Đóng scope trước khi test kết thúc, kể cả khi assertion thất bại.
- Static mocking có thể bị hạn chế bởi mock maker, native method hoặc loại class đặc biệt.
- Nếu cần test async, ưu tiên inject port vào worker; không dựa vào static mock thread-local để điều khiển dependency ở thread khác.

Ví dụ anti-pattern:

```java
// Không nên giả định static mock ở test thread sẽ điều khiển worker:
try (MockedStatic<LegacyTaxSdk> sdk =
         mockStatic(LegacyTaxSdk.class)) {
    sdk.when(() -> LegacyTaxSdk.calculateTax(1_000L))
        .thenReturn(100L);

    executor.submit(() -> service.calculate(1_000L));
}
```

Worker có thể chạy ngoài thread scope của static mock. Với thiết kế port, worker nhận instance `TaxCalculatorPort` qua constructor nên dependency có thể được điều khiển tường minh mà không cần static scope.

## 18. Unit test, adapter test và integration test không thay thế nhau

| Tầng test | Đối tượng chính | Dependency | Điều được chứng minh |
| --- | --- | --- | --- |
| **Unit test service** | `InvoiceService` | Mockito mock `TaxCalculatorPort` | Validation, tổng tiền, lỗi và cách service dùng port |
| **Adapter test** | `LegacyTaxSdkAdapter` | Static mock hoặc function seam | Đối số và kết quả được chuyển tiếp đúng |
| **SDK contract/integration test** | Adapter + SDK thật | Sandbox/provider test environment | Tương thích với SDK, cấu hình và giao tiếp thật |
| **Composition/wiring test** | Object graph/Spring context | Bean/adapter production | Ứng dụng lắp đúng adapter vào service |

Một unit test service xanh **không** chứng minh SDK thật trả đúng dữ liệu. Một adapter test với `mockStatic` xanh cũng **không** chứng minh network/provider sẵn sàng. Hãy đặt mỗi assertion ở tầng có đủ bằng chứng.

## 19. Quy trình migration theo từng bước

```mermaid
flowchart TD
    A["Tìm static dependency có side effect"] --> B["Ghi contract và baseline test"]
    B --> C["Định nghĩa port theo nhu cầu ứng dụng"]
    C --> D["Viết adapter gọi static API"]
    D --> E["Tiêm port vào service qua constructor"]
    E --> F["Chuyển unit test sang mock port"]
    F --> G["Test adapter mapping riêng"]
    G --> H["Lắp adapter tại composition root"]
    H --> I["Chạy unit, adapter, wiring/integration tests"]
    I --> J{"Hành vi trước/sau tương đương?"}
    J -- "Không" --> K["Điều tra mapping, exception, config, contract"]
    K --> D
    J -- "Có" --> L["Gỡ static coupling khỏi service"]
```

Chi tiết:

1. **Khoanh vùng:** tìm static call gây I/O, state hoặc coupling với vendor; không adapter hóa hàm thuần không cần thiết.
2. **Ghi baseline:** xác định input, return, exception, side effect và các giới hạn hiện có.
3. **Định nghĩa port:** chọn kiểu dữ liệu thuộc ứng dụng, không đưa class vendor ra ngoài adapter.
4. **Viết adapter:** chuyển tiếp tham số, map kết quả/exception khi cần.
5. **Tiêm dependency:** thay static call bằng field final được nhận qua constructor.
6. **Chuyển unit test:** mock port, giữ nguyên assertion nghiệp vụ; bỏ static mocking khỏi service test.
7. **Test adapter:** xác minh mapping và delegation; thêm contract test nếu SDK có hành vi phức tạp.
8. **Lắp ráp:** cấu hình composition root/Spring bean để dùng adapter production.
9. **Kiểm tra wiring:** chắc chắn không có code path nào vẫn gọi service cũ hoặc tạo adapter thứ hai.
10. **Xóa đường legacy:** chỉ sau khi mọi caller đã chuyển và test phù hợp.

Không thay static dependency ở nhiều service cùng lúc nếu chưa có baseline. Chuyển từng ranh giới nhỏ sẽ giúp khoanh vùng khi mapping hoặc exception khác hành vi cũ.

## 20. Fault matrix: kiểm tra refactor có giữ hành vi không

Ma trận dưới đây liệt kê những sai lệch có thể cố ý tạo trong nhánh thí nghiệm để xem test nào phát hiện:

| Mã | Fault sau refactor | Hợp đồng bị vi phạm | Test cần bắt |
| --- | --- | --- | --- |
| F1 | Service truyền subtotal sai sang port | Phải tính trên đúng tiền hàng | Captor/verify đối số trong service test |
| F2 | Adapter gọi SDK bằng một giá trị khác | Chuyển tiếp đúng tham số | Adapter test |
| F3 | Adapter trả nhầm trường hoặc đơn vị | Mapping kết quả đúng | Adapter contract test |
| F4 | Service cộng tiền thuế hai lần | Tổng hóa đơn đúng | Assertion trên `Invoice` |
| F5 | Input âm vẫn gọi SDK | Validation trước dependency | `assertThrows` + `verifyNoInteractions` |
| F6 | Thuế âm vẫn tạo hóa đơn | Invariant dữ liệu từ port | Service test với stub thuế âm |
| F7 | Tổng tiền bị overflow | Tổng không tràn `long` | Service test với `Long.MAX_VALUE` |
| F8 | SDK exception bị nuốt thành invoice hợp lệ | Lỗi không bị báo thành công | `assertThrows` ở adapter/service tùy contract |
| F9 | Composition root lắp nhầm adapter | Production dùng đúng provider | Wiring test |
| F10 | Thêm metric hợp lệ không đổi invoice | Không đổi contract invoice | Service contract test vẫn xanh |

F1–F9 là mục tiêu phát hiện lỗi; F10 là phép thử độ bền trước thay đổi không ảnh hưởng hành vi. Đây là **kế hoạch kiểm thử**, không phải kết quả mutation testing đã chạy. Khi thực hành, tạo một fault mỗi lần trong nhánh/worktree riêng, chạy test, ghi `KILLED` hoặc `SURVIVED` rồi khôi phục code.

## 21. Bài tập thực hành

### Bài A — Chuyển static call

**Yêu cầu:** thay `LegacyInvoiceService` bằng `InvoiceService` nhận `TaxCalculatorPort`.

Điều kiện hoàn thành:

- Service không import hoặc gọi `LegacyTaxSdk`.
- `LegacyTaxSdkAdapter` là implementation duy nhất gọi static API trong luồng này.
- Adapter được tạo tại composition root.
- Constructor service từ chối dependency `null`.

### Bài B — Viết unit test cho service

**Yêu cầu:** viết các test sau với Mockito:

1. Subtotal 10.000, thuế stub 800, kết quả tổng 10.800.
2. Subtotal âm ném `IllegalArgumentException` và không tương tác port.
3. Port trả thuế âm thì ném `IllegalStateException`.
4. Tổng vượt `Long.MAX_VALUE` thì ném `IllegalStateException`.
5. Port ném exception thì service truyền exception ra ngoài.
6. Port chỉ được gọi đúng một lần với đúng subtotal trong happy path.

### Bài C — Viết adapter test

Chọn một:

- Dùng `MockedStatic<LegacyTaxSdk>` trong `try-with-resources` để xác minh adapter gọi đúng static method.
- Dùng biến thể `LongUnaryOperator` để inject function và xác minh đối số được chuyển tiếp.

Nêu rõ test đã chứng minh **delegation** hay **tích hợp SDK thật**; không gọi hai khái niệm này là một.

### Bài D — Thử thay vendor

Tạo implementation `FakeTaxCalculator` trả thuế theo bảng dữ liệu in-memory. Thay adapter production bằng fake trong test; `InvoiceService` không cần sửa.

```java
import java.util.Map;

final class FakeTaxCalculator implements TaxCalculatorPort {
    private final Map<Long, Long> taxes;

    FakeTaxCalculator(Map<Long, Long> taxes) {
        this.taxes = Map.copyOf(taxes);
    }

    @Override
    public long calculateTax(long subtotalVnd) {
        Long tax = taxes.get(subtotalVnd);
        if (tax == null) {
            throw new IllegalArgumentException(
                "No fake tax configured for subtotal");
        }
        return tax;
    }
}
```

Fake hữu ích khi nhiều test cần dữ liệu thuế theo kịch bản. Với một test đơn giản chỉ cần một giá trị trả về, Mockito stub có thể ngắn gọn hơn.

## 22. Checklist review

1. **Static dependency có side effect hoặc vendor coupling thật không?** Nếu chỉ là hàm thuần, không cần adapter vô cớ.
2. **Port có thuộc domain/application không?** Không để service phụ thuộc class SDK.
3. **Adapter chỉ làm nhiệm vụ biên?** Mapping, delegation và exception translation; không nhồi business logic.
4. **Service nhận dependency qua constructor?** Không tự tạo adapter bên trong.
5. **Unit test service dùng mock port?** Không static mock vendor trong mọi test nghiệp vụ.
6. **Adapter test có ranh giới rõ?** Phân biệt static delegation test với SDK integration test.
7. **Static scope được đóng?** Dùng `try-with-resources`; không chia sẻ `MockedStatic` giữa test.
8. **Thread semantics được hiểu?** Không giả định static mock ở test thread áp dụng cho worker.
9. **Return/exception/input behavior giữ nguyên?** So sánh baseline trước và sau.
10. **Composition root lắp đúng adapter?** Có wiring test khi cấu hình DI phức tạp.
11. **Không abstraction quá mức?** Một port đại diện capability ổn định, không phải mọi method tiện ích.
12. **Fault matrix đã được chạy nếu cần kết luận detection?** Không biến kế hoạch thành kết quả chưa có bằng chứng.

## 23. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao service gọi trực tiếp `LegacyTaxSdk.calculateTax` khó unit test?

**Trả lời:** Vì dependency bị gắn cứng vào static API, không thể thay bằng constructor-injected test double. Test phải dùng static mocking hoặc SDK thật, khiến test phụ thuộc vendor và scope static.

**Câu 2.** Port nên được đặt tên theo SDK hay theo nhu cầu ứng dụng?

**Trả lời:** Theo capability mà ứng dụng cần, ví dụ `TaxCalculatorPort`. Adapter mới biết tên SDK và chuyển đổi API vendor.

**Câu 3.** Vì sao `InvoiceService` không nên tự tạo `new LegacyTaxSdkAdapter()`?

**Trả lời:** Khi service tự tạo adapter, dependency vẫn không thể thay dễ dàng trong unit test. Constructor injection để composition root chọn implementation.

**Câu 4.** Unit test `InvoiceService` nên mock class nào?

**Trả lời:** Mock `TaxCalculatorPort`. Không cần mock static SDK trong từng test service; adapter được kiểm tra riêng.

**Câu 5.** Test adapter bằng `MockedStatic` có chứng minh SDK thật hoạt động không?

**Trả lời:** Không. Nó chứng minh adapter chuyển tiếp đúng method/đối số trong scope mock. SDK thật cần contract hoặc integration test.

**Câu 6.** Tại sao `MockedStatic` nên được đóng bằng `try-with-resources`?

**Trả lời:** Static mock có scope và gắn với thread tạo mock. Đóng scope giúp tránh ảnh hưởng test khác và làm rõ lifecycle.

**Câu 7.** Khi nào dùng function seam thay static mocking?

**Trả lời:** Khi muốn test adapter delegation mà không hỗ trợ static mocking, hoặc cần một điểm tiêm hàm nhỏ. Không cần thêm abstraction nếu adapter trực tiếp đã đơn giản và dễ kiểm tra.

**Câu 8.** Có nên adapter hóa `Math.max` hoặc mọi static helper thuần không?

**Trả lời:** Không. Chỉ tạo port/adapter khi dependency có coupling, side effect, trạng thái hoặc nhu cầu thay thế/cô lập đáng kể.

**Câu 9.** Nếu adapter chuyển vendor exception sang exception ứng dụng, test nào kiểm tra việc chuyển đổi?

**Trả lời:** Adapter test kiểm tra loại exception ứng dụng và cause; service test kiểm tra chính sách xử lý exception theo contract của port.

**Ghi nhớ:** Thay static dependency bằng adapter có thể tiêm là cách **đưa ranh giới vendor ra khỏi logic nghiệp vụ**. Service nhận một port qua constructor và được unit test bằng Mockito; adapter là nơi duy nhất gọi static SDK, chịu trách nhiệm chuyển tiếp dữ liệu và ánh xạ lỗi. Kiểm tra service, adapter và SDK ở đúng tầng; đóng static mock đúng scope; lắp implementation tại composition root. Nhờ vậy, ứng dụng có thể thay SDK hoặc dùng mock/fake trong test mà vẫn giữ nguyên hành vi công khai, đồng thời giảm coupling và làm unit test ổn định hơn.
