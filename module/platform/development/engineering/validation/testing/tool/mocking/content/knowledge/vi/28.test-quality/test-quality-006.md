# Nhận diện deep stub và mock một phần che giấu thiết kế khó kiểm thử

## Mục tiêu học tập

Một unit test sử dụng Mockito có thể rất ngắn nhưng vẫn **khó bảo trì**. Ví dụ, `when(client.tenant("T-7").product("SKU-9").priceCents()).thenReturn(4_000L)` giúp stub cả chuỗi lời gọi trong một dòng. Hoặc một `spy` có thể ghi đè riêng `calculateBaseRate()` của chính SUT để test phần còn lại. Những kỹ thuật này **không sai trong mọi trường hợp**, nhưng chúng có thể che giấu một thiết kế phụ thuộc quá sâu vào cấu trúc đối tượng hoặc không có ranh giới thay thế dependency rõ ràng.

Trong chương **Chất lượng bài kiểm thử** của module thực hành test double và Mockito cho unit test Java, bài học này giúp bạn:

- Giải thích `RETURNS_DEEP_STUBS` làm gì và vì sao nó khác một mock/stub thông thường.
- Nhận ra các dấu hiệu của **deep stub**: chuỗi `a.b().c().d()`, mock được tạo ở nhiều cấp, assertion ràng buộc đường đi nội bộ.
- Hiểu hai dạng **mock một phần (*partial mock*)** phổ biến: `spy(realObject)` và `mock(Class.class, CALLS_REAL_METHODS)`.
- Biết rủi ro của `when(spy.method())` khi **method thật chạy ngay trong Arrange**, cũng như cách dùng `doReturn(...).when(spy)`.
- Tách logic nghiệp vụ khỏi chuỗi gọi SDK bằng **port/adapter và constructor injection**.
- Viết test JUnit 5 + Mockito với SUT thật, dữ liệu đủ phân biệt đúng/sai, assertion và verification vừa đủ.
- Phân biệt **test smell** với lỗi tuyệt đối: khi deep stub/partial mock có lý do chính đáng, khi chúng đang che thiết kế khó test.
- Đánh giá độ bền khi refactor thông qua mutation, so sánh bằng chứng của unit test với integration/contract test.

Ví dụ dùng **Java 17+, JUnit Jupiter (JUnit 5), Mockito**. Một số khả năng mock class `final` phụ thuộc MockMaker/JVM. Mục đích là hiểu **chất lượng kiểm thử**, không chỉ học thêm cú pháp cấu hình mock.

## 1. Vì sao test có nhiều mock vẫn chưa chắc là test tốt?

Một test có thể PASS vì các câu trả lời giả đã được chuẩn bị để nó PASS:

```java
when(client.tenant("T-7").product("SKU-9").priceCents())
    .thenReturn(4_000L);
```

Nếu sau đó test chỉ so sánh rằng chính lời gọi ấy trả `4_000L`, nó chủ yếu kiểm chứng **Mockito đã trả giá trị stub**, không bảo vệ được logic nghiệp vụ.

Một test tốt phải trả lời ít nhất hai câu hỏi:

1. **Hành vi nào của SUT thật đang được thực thi?** Ví dụ: nhân giá với số lượng, từ chối input không hợp lệ, phát một sự kiện.
2. **Điều gì sẽ làm test thất bại khi hành vi ấy sai?** Ví dụ: trả sai tổng tiền, gọi nhầm tenant/SKU, phát sự kiện dù dữ liệu giá không hợp lệ.

Deep stub hoặc partial mock có thể làm việc chuẩn bị test ngắn hơn, nhưng cũng có thể khiến test bị phụ thuộc vào **cách SUT đi qua các đối tượng**, thay vì hợp đồng mà caller thực sự quan sát.

> Tiêu chí chất lượng không phải “càng ít dòng `when(...)` càng tốt”, mà là **test phát hiện được lỗi nghiệp vụ và không vỡ vì refactor hợp lệ**.

## 2. So sánh các loại test double trong bài

| Kỹ thuật | Ví dụ | Đặc điểm | Cảnh báo |
|---|---|---|---|
| **Mock instance** | `mock(PriceLookup.class)` | Thay một dependency, stub/verify tại một port | Nếu verify mọi method nội bộ, test vẫn dễ vỡ |
| **Stub** | `when(prices.priceCents(...)).thenReturn(...)` | Cung cấp phản hồi cố định | Kết quả mock tự trả không chứng minh SUT đúng |
| **Fake có trạng thái** | `InMemoryPriceLookup` với `Map` | Giữ một phần hành vi thật và trạng thái | Không mô phỏng đầy đủ database/SDK thật |
| **Deep stub** | `mock(VendorClient.class, RETURNS_DEEP_STUBS)` | Tạo mock cho các giá trị trả về trung gian đủ điều kiện | Kết nối test vào chuỗi gọi của SUT |
| **Spy / partial mock** | `spy(new Calculator(...))` | Phương thức không stub thường gọi code thật | Stub trên SUT có thể bỏ qua phần cần test |
| **`CALLS_REAL_METHODS`** | `mock(Calculator.class, CALLS_REAL_METHODS)` | Default answer cố gọi method thật | Object mock có thể thiếu trạng thái khởi tạo |
| **Adapter thật** | `new VendorPriceAdapter(client)` | Chuyển API ngoài thành hợp đồng nhỏ | Test adapter riêng, không giả định Mockito chứng minh network |

**Deep stub** và **partial mock** là hai mùi thiết kế khác nhau:

- Deep stub thường cho thấy SUT biết quá nhiều về **cấu trúc đồ thị object** của dependency.
- Partial mock thường cho thấy test cần vô hiệu hóa **một phần method của chính object đang kiểm thử** để phần còn lại chạy được.

Chúng là **tín hiệu cần đánh giá**, không phải lý do tự động xóa mọi test đang dùng chúng.

## 3. SUT có chuỗi gọi dài: một ví dụ thực tế

Giả sử một SDK bán hàng cung cấp các interface:

```java
interface VendorPricingClient {
    TenantPricing tenant(String tenantId);
}

interface TenantPricing {
    VendorProduct product(String sku);
}

interface VendorProduct {
    long priceCents();
}
```

Một service dùng SDK để tính báo giá:

```java
record Quote(
    String tenantId, String sku, int quantity, long totalCents
) {}

interface QuoteEvents {
    void publish(Quote quote);
}

final class CoupledQuoteService {
    private final VendorPricingClient vendor;
    private final QuoteEvents events;

    CoupledQuoteService(
            VendorPricingClient vendor,
            QuoteEvents events) {
        this.vendor = vendor;
        this.events = events;
    }

    Quote issue(String tenantId, String sku, int quantity) {
        if (tenantId == null || tenantId.isBlank()
                || sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException("Invalid quote");
        }

        long unitPrice = vendor.tenant(tenantId)
            .product(sku)
            .priceCents();

        if (unitPrice <= 0) {
            throw new IllegalStateException("Price unavailable");
        }

        long total = Math.multiplyExact(unitPrice, quantity);
        Quote quote = new Quote(tenantId, sku, quantity, total);
        events.publish(quote);
        return quote;
    }
}
```

**Chú ý:** `CoupledQuoteService` đang thực hiện hai công việc:

1. Quy tắc nghiệp vụ: validation, kiểm tra đơn giá, tính tổng, publish.
2. Điều hướng SDK bên ngoài: gọi `tenant(...).product(...).priceCents()`.

Nếu SDK đổi tên `product` thành `lookupProduct` hoặc thêm một object `catalog()` ở giữa, service và test đang đi theo chuỗi ấy phải sửa, **dù hợp đồng “lấy đơn giá theo tenant và SKU” không đổi**.

Chính sự trộn trách nhiệm này tạo cơ hội cho deep stub xuất hiện.

## 4. Deep stub là gì?

Mockito hỗ trợ một default answer tên `RETURNS_DEEP_STUBS`:

```java
import static org.mockito.Mockito.RETURNS_DEEP_STUBS;
import static org.mockito.Mockito.mock;

VendorPricingClient vendor =
    mock(VendorPricingClient.class, RETURNS_DEEP_STUBS);
```

Với `RETURNS_DEEP_STUBS`, khi một lời gọi mock trả về kiểu có thể mock, Mockito có thể tạo mock trung gian để bạn tiếp tục gọi method:

```java
TenantPricing tenant = vendor.tenant("T-7");
VendorProduct product = tenant.product("SKU-9");
```

Thay vì phải tự mock từng `TenantPricing` và `VendorProduct` rồi thiết lập `thenReturn` cho từng tầng, bạn có thể stub cả chuỗi:

```java
when(vendor.tenant("T-7").product("SKU-9").priceCents())
    .thenReturn(4_000L);
```

Mockito sẽ tạo/cấp lại những nested mock phù hợp khi các lời gọi trung gian được hỗ trợ.

### Tính chất cần hiểu

- `RETURNS_DEEP_STUBS` không khiến **các method thật trong SDK** chạy; chuỗi trả về là các mock.
- Mockito thường tái dùng nested mock cho **cùng invocation/đối số** trên cùng đường đi, để stubbing cuối chuỗi áp dụng được khi SUT gọi lại.
- Khả năng tạo nested mock phụ thuộc **kiểu trả về có mock được không**, metadata generic và MockMaker. Không giả định tất cả return type đều được deep mock.
- Với một giá trị primitive như `long`, Mockito không tạo “nested long mock”; `thenReturn(4_000L)` cung cấp giá trị ở cuối chuỗi.
- Deep stub không tự triển khai side effect, business validation, giao thức mạng hoặc persistence.
- Các method ngoài đường đi đã stub có thể nhận **default answer** và làm SUT đi vào nhánh không mong muốn nếu test không chuẩn bị đầy đủ.

**Không nên viết một chuỗi rồi kết luận nó đã kết nối SDK thật.** Trong unit test này, toàn bộ `vendor` và các cấp trung gian đều là test double.

## 5. Unit test dùng deep stub: hoạt động nhưng cần đọc kỹ

Ví dụ đầy đủ với JUnit 5 và Mockito:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.RETURNS_DEEP_STUBS;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class CoupledQuoteServiceDeepStubTest {
    @Test
    void calculatesQuoteThroughVendorCallChain() {
        VendorPricingClient vendor =
            mock(VendorPricingClient.class, RETURNS_DEEP_STUBS);
        QuoteEvents events = mock(QuoteEvents.class);
        CoupledQuoteService service =
            new CoupledQuoteService(vendor, events);

        when(vendor.tenant("T-7")
                .product("SKU-9")
                .priceCents())
            .thenReturn(4_000L);

        Quote actual = service.issue("T-7", "SKU-9", 2);

        Quote expected =
            new Quote("T-7", "SKU-9", 2, 8_000L);
        assertEquals(expected, actual);
        verify(events).publish(expected);
    }
}
```

Test trên có **giá trị thực tế**:

- SUT là `CoupledQuoteService` **thật**, không phải mock.
- Giá giả `4_000L` khiến test xác minh phép tính `4_000 × 2 = 8_000`.
- `verify(events).publish(expected)` bảo vệ một side effect thuộc hợp đồng.
- Deep stub giúp nhanh chóng cô lập một chuỗi API chưa thể refactor.

Tuy nhiên, có hai giới hạn quan trọng:

1. Test gắn với chính đường đi `tenant(...).product(...).priceCents()`. Refactor đường đi có thể khiến **Arrange phải thay đổi** dù quy tắc tính tiền không đổi.
2. Test chưa chứng minh SDK thật trả về object đúng cấu trúc, xử lý tenant/SKU chính xác hoặc hoạt động khi remote server lỗi. Đó là trách nhiệm của adapter/contract/integration test.

### Verify ở cuối chuỗi: có thể, nhưng có đáng không?

Mockito có thể verify những lời gọi trên nested mock được tạo bởi deep stub:

```java
verify(vendor.tenant("T-7").product("SKU-9"))
    .priceCents();
```

Đoạn này có ý nghĩa khi **việc đọc đúng đơn giá** là hợp đồng bạn đang bảo vệ. Nhưng nếu test chỉ cần kiểm tra quote cuối cùng và event, verify như vậy có thể làm tăng coupling vào đường đi SDK.

Không nên coi deep stub là cách để `verifyNoMoreInteractions` mọi tầng; điều đó có thể biến test thành bản sao của implementation.

## 6. Nếu không dùng deep stub: phải dựng từng mock trung gian

Một cách khác là khai báo rõ từng level:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class CoupledQuoteServiceExplicitMocksTest {
    @Test
    void wiresVendorGraphExplicitly() {
        VendorPricingClient vendor = mock(VendorPricingClient.class);
        TenantPricing tenant = mock(TenantPricing.class);
        VendorProduct product = mock(VendorProduct.class);
        QuoteEvents events = mock(QuoteEvents.class);

        when(vendor.tenant("T-7")).thenReturn(tenant);
        when(tenant.product("SKU-9")).thenReturn(product);
        when(product.priceCents()).thenReturn(4_000L);

        CoupledQuoteService service =
            new CoupledQuoteService(vendor, events);
        Quote actual = service.issue("T-7", "SKU-9", 2);

        Quote expected =
            new Quote("T-7", "SKU-9", 2, 8_000L);
        assertEquals(expected, actual);
        verify(events).publish(expected);
    }
}
```

Cách này không phụ thuộc `RETURNS_DEEP_STUBS` và giúp người đọc nhìn rõ từng object. Nhưng **nó vẫn không giải quyết mùi thiết kế gốc**: SUT phải biết chuỗi nhiều cấp trong vendor SDK.

| Cách setup | Ưu điểm | Nhược điểm |
|---|---|---|
| Deep stub | Ít dòng, tiện với API chain khó thay | Che mock trung gian, dễ ràng buộc cấu trúc sâu |
| Mock từng cấp | Thấy rõ từng dependency và đường đi | Rất nhiều fixture, vẫn gắn vào chuỗi |
| Fake toàn bộ SDK | Có thể mô phỏng trạng thái qua nhiều lời gọi | Tái triển khai SDK quá lớn và dễ sai |
| Port/adapter | SUT nghiệp vụ chỉ biết hợp đồng nhỏ | Cần thêm lớp adapter và test ranh giới |

**Bài học:** thay deep stub bằng ba mock thủ công mới là thay **cú pháp setup**, chưa phải cải thiện **thiết kế dependency**.

## 7. Dấu hiệu deep stub đang che giấu thiết kế khó kiểm thử

Xem xét những dấu hiệu sau trong repository:

1. **Nhiều dấu chấm trong Arrange:** `when(a.getB().getC().getD().result())`.
2. Mỗi lần SDK thay đổi object graph là hàng loạt unit test của **business service** bị sửa.
3. Một test nghiệp vụ phải biết DTO/response type của cả các tầng ngoài mà caller không hề quan sát.
4. Test phải stub nhiều nhánh sâu chỉ để gọi một phương thức tính toán đơn giản.
5. Test bắt lỗi `NullPointerException` từ các intermediate mocks nhiều hơn phát hiện sai kết quả nghiệp vụ.
6. Assertions tập trung vào `verify(a.b().c())` thay vì đầu ra, exception hoặc side effect có ý nghĩa.
7. Test bỏ qua **hợp đồng tenant/SKU thật** vì matcher quá rộng hay dữ liệu mặc định giống nhau.
8. Việc chuyển từ SDK A sang SDK B khiến mọi unit test business bị viết lại dù service vẫn cung cấp cùng nghiệp vụ.

Nếu gặp nhiều dấu hiệu cùng lúc, hãy hỏi: **Tại sao business service phải biết từng tầng của vendor API?**

Một ranh giới nhỏ như `PriceLookup.priceCents(tenantId, sku)` có thể là cách biểu đạt yêu cầu thật rõ hơn `VendorPricingClient.tenant(...).product(...).priceCents()`.

## 8. Deep stub có khi nào hợp lý?

Có. Ví dụ:

- **Test adapter mỏng cho một SDK fluent/chained API**, trong khi chuỗi gọi chính là hợp đồng của adapter đang kiểm tra.
- Code legacy cần test khẩn cấp nhưng chưa thể thay dependency vì rủi ro hoặc quyền sửa mã hạn chế.
- Một API tạo nhiều đối tượng trung gian không có state/logic thú vị để test, và setup từng mock gây nhiễu lớn.
- Test nhỏ, cục bộ, có thể **giải thích rõ** vì sao đường đi chain là điều cần cô lập.

Nhưng cần tự giới hạn:

- Dùng deep stub **trên dependency**, không dùng để mock SUT thật.
- Không cần thêm `RETURNS_DEEP_STUBS` cho mọi mock trong dự án.
- Đặt tên dữ liệu rõ ràng, stub với tenant/SKU chính xác và assert kết quả phân biệt đúng–sai.
- Không dùng nó như bằng chứng adapter/SDK thật đã chạy.
- Xem xét chi phí refactor: một lớp adapter sở hữu coupling sâu có thể tốt hơn để coupling rải ở nhiều business service.

Với các fluent builders hoặc API trả về **chính object hiện tại**, đôi khi `RETURNS_SELF`, builder thật hoặc một fake đơn giản phù hợp hơn deep stub. Chọn test double theo **hợp đồng API**, không theo độ dài chuỗi dấu chấm.

## 9. Cải thiện thiết kế: tạo một port cho đơn giá

Thay vì cho `QuoteService` biết toàn bộ đồ thị SDK, định nghĩa một hợp đồng phản ánh đúng nhu cầu nghiệp vụ:

```java
interface PriceLookup {
    long priceCents(String tenantId, String sku);
}
```

`PriceLookup` không nói gì về `TenantPricing` hoặc `VendorProduct`. Nó chỉ hứa trả đơn giá theo hai khóa nghiệp vụ cần thiết.

Một service sử dụng port này:

```java
import java.util.Objects;

final class QuoteService {
    private final PriceLookup prices;
    private final QuoteEvents events;

    QuoteService(PriceLookup prices, QuoteEvents events) {
        this.prices = Objects.requireNonNull(prices);
        this.events = Objects.requireNonNull(events);
    }

    Quote issue(String tenantId, String sku, int quantity) {
        if (tenantId == null || tenantId.isBlank()
                || sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException("Invalid quote");
        }

        long unitPrice = prices.priceCents(tenantId, sku);
        if (unitPrice <= 0) {
            throw new IllegalStateException("Price unavailable");
        }

        long total = Math.multiplyExact(unitPrice, quantity);
        Quote quote = new Quote(tenantId, sku, quantity, total);
        events.publish(quote);
        return quote;
    }
}
```

**Khác biệt cốt lõi:** SUT vẫn thực hiện logic validation, tính tổng và publish, nhưng không trực tiếp biết SDK có bao nhiêu cấp object. Việc thay SDK chỉ ảnh hưởng adapter.

### Adapter thật chứa logic điều hướng SDK

```java
import java.util.Objects;

final class VendorPriceAdapter implements PriceLookup {
    private final VendorPricingClient vendor;

    VendorPriceAdapter(VendorPricingClient vendor) {
        this.vendor = Objects.requireNonNull(vendor);
    }

    @Override
    public long priceCents(String tenantId, String sku) {
        TenantPricing tenant = Objects.requireNonNull(
            vendor.tenant(tenantId),
            "Vendor tenant not found"
        );
        VendorProduct product = Objects.requireNonNull(
            tenant.product(sku),
            "Vendor product not found"
        );
        return product.priceCents();
    }
}
```

Adapter này **không tính tổng, không publish event**. Nó chỉ chuyển một API bên ngoài thành một port nhỏ mà business service có thể dùng.

Việc dùng `Objects.requireNonNull` có ý nghĩa ở ranh giới adapter: nếu SDK trả `null` cho tenant hoặc product, lỗi có mô tả rõ hơn. Production có thể cần exception domain riêng tùy hợp đồng, nhưng unit test của `QuoteService` không cần biết cách SDK báo thiếu product.

## 10. Unit test sau refactor: stub một cấp, bảo vệ nghiệp vụ

Test JUnit 5/Mockito với `@Mock`:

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
    @Mock PriceLookup prices;
    @Mock QuoteEvents events;

    private QuoteService service;

    @BeforeEach
    void setUp() {
        service = new QuoteService(prices, events);
    }

    @Test
    void quotesPriceAndPublishesExpectedEvent() {
        when(prices.priceCents("T-7", "SKU-9"))
            .thenReturn(4_000L);

        Quote actual = service.issue("T-7", "SKU-9", 2);

        Quote expected =
            new Quote("T-7", "SKU-9", 2, 8_000L);
        assertEquals(expected, actual);
        verify(prices).priceCents("T-7", "SKU-9");
        verify(events).publish(expected);
    }

    @Test
    void rejectsInvalidRequestBeforeReadingPrice() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.issue(" ", "SKU-9", 2)
        );

        verifyNoInteractions(prices, events);
    }

    @Test
    void missingPriceMustNotPublish() {
        when(prices.priceCents("T-7", "SKU-9"))
            .thenReturn(0L);

        assertThrows(
            IllegalStateException.class,
            () -> service.issue("T-7", "SKU-9", 2)
        );
        verifyNoInteractions(events);
    }
}
```

Điểm mạnh:

- **SUT thật** chạy logic cần kiểm tra.
- Test chỉ biết một port `PriceLookup`, không bị ép hiểu hierarchy của SDK.
- `verify(prices).priceCents("T-7", "SKU-9")` bảo vệ **tenant/SKU đúng** nếu đây là yêu cầu quan trọng.
- `verify(events).publish(expected)` bảo vệ tác dụng phụ.
- Test validation không cần stub giá và không chạm dependency; không có stubbing thừa trong `@BeforeEach`.

Nếu SDK đổi từ `tenant().product().priceCents()` sang một API khác, những test này **không cần sửa** khi hợp đồng `PriceLookup` giữ nguyên.

## 11. Test riêng adapter, nơi chuỗi SDK thật sự có ý nghĩa

Ở `VendorPriceAdapter`, việc gọi đúng `vendor.tenant(tenantId)` rồi `tenant.product(sku)` **chính là hợp đồng của adapter**. Một test cho adapter có thể dùng mock từng cấp:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class VendorPriceAdapterTest {
    @Test
    void mapsTenantAndSkuToVendorApi() {
        VendorPricingClient vendor = mock(VendorPricingClient.class);
        TenantPricing tenant = mock(TenantPricing.class);
        VendorProduct product = mock(VendorProduct.class);

        when(vendor.tenant("T-7")).thenReturn(tenant);
        when(tenant.product("SKU-9")).thenReturn(product);
        when(product.priceCents()).thenReturn(4_000L);

        VendorPriceAdapter adapter = new VendorPriceAdapter(vendor);

        assertEquals(4_000L, adapter.priceCents("T-7", "SKU-9"));
        verify(vendor).tenant("T-7");
        verify(tenant).product("SKU-9");
    }
}
```

Đây là nơi verification theo cấp **có lý do rõ ràng**: adapter được viết để chuyển đúng hai khóa từ port sang SDK. Ta chỉ kiểm tra những gì adapter có trách nhiệm.

Nếu muốn dùng deep stub **ở đây** để giảm setup, có thể chấp nhận:

```java
VendorPricingClient vendor =
    mock(VendorPricingClient.class, RETURNS_DEEP_STUBS);

when(vendor.tenant("T-7").product("SKU-9").priceCents())
    .thenReturn(4_000L);

assertEquals(
    4_000L,
    new VendorPriceAdapter(vendor)
        .priceCents("T-7", "SKU-9")
);
```

Đoạn rút gọn minh họa ý tưởng dùng trong một test có import phù hợp. **Sự khác biệt kiến trúc** không phải là adapter không bao giờ dùng deep stub, mà là **chỉ adapter phụ thuộc đồ thị SDK**; các unit test nghiệp vụ không còn phụ thuộc vào đồ thị đó.

Test mock ở adapter vẫn chưa chứng minh SDK thật/HTTP server làm việc đúng. Khi adapter là điểm tích hợp quan trọng, bổ sung **contract/integration test** với SDK và môi trường thích hợp.

## 12. Rủi ro matcher quá rộng trong deep stub

Một deep stub có thể che bug chuyển sai tenant hoặc SKU nếu test đặt matcher quá rộng:

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;

when(vendor.tenant(anyString())
        .product(anyString())
        .priceCents())
    .thenReturn(4_000L);
```

Nếu SUT vô tình gọi tenant `"WRONG"` thay vì `"T-7"`, những matcher ấy có thể khiến lời gọi vẫn nhận đơn giá `4_000L`. Test chỉ kiểm tra tổng `8_000L` sẽ không phát hiện được lỗi routing.

Đừng kết luận `RETURNS_DEEP_STUBS` tự gây ra bug; **cách đặt matcher** cũng quyết định test có phân biệt đúng/sai hay không. Với dữ liệu nghiệp vụ quan trọng, dùng khóa cụ thể hoặc verification/argument capture có mục tiêu.

Sau refactor qua `PriceLookup`:

```java
when(prices.priceCents("T-7", "SKU-9"))
    .thenReturn(4_000L);
```

Nếu service gọi sai tenant/SKU, lời gọi không khớp stub; trong Mockito strictness phù hợp có thể được phát hiện sớm, hoặc giá trị mặc định làm service thất bại. Test cũng có `verify(prices).priceCents("T-7", "SKU-9")` nếu việc chuyển đúng hai khóa là hợp đồng.

**Không áp dụng `anyString()` vô điều kiện chỉ để làm test PASS.** Đó là dấu hiệu test đang mất khả năng phát hiện một lớp bug.

## 13. Deep stub và default answer: giả lập không phải behavior thật

Giả sử code thật đổi thành:

```java
long cents = vendor.tenant("T-7")
    .product("SKU-9")
    .priceCents();
```

Nếu bạn quên stub lời gọi cuối, giá primitive `long` của mock có thể nhận default `0L`; SUT sẽ từ chối như “Price unavailable”.

Đây không phải bằng chứng vendor server trả giá bằng không. Đó chỉ là **giá trị mặc định của test double**.

Với những chuỗi khác, nếu intermediate return type không mock được hoặc có cơ chế default answer đặc biệt, lời gọi trung gian có thể trả `null`/giá trị khác và gây exception ở cấp sau. Khả năng trả nested mocks phụ thuộc kiểu Java, generic metadata và MockMaker.

Các vấn đề dễ gặp:

- Test PASS sai mục tiêu vì giá trị mặc định trùng với nhánh nghiệp vụ hợp lệ.
- Test FAIL bằng `NullPointerException` do thiếu stub mà không chỉ rõ yêu cầu nào bị vi phạm.
- Một chuỗi kiểu trả về phức tạp (final/sealed/generic) không được deep stub như người viết giả định.
- Test đưa nhiều `lenient()` để che các stub không dùng thay vì giảm fixture.

**Giải pháp:** xây dữ liệu test cụ thể, assert cả kết quả và nhánh quan trọng, và **chọn mock ở ranh giới nhỏ** thay vì kỳ vọng framework tự mô phỏng một SDK hoàn chỉnh.

## 14. Mock một phần (*partial mock*) là gì?

Deep stub làm phức tạp **đồ thị dependency**; partial mock làm phức tạp **chính đối tượng đang kiểm thử**.

Hai cơ chế phổ biến trong Mockito:

```java
ShippingCalculator spyCalculator =
    spy(new ShippingCalculator(gateway));

ShippingCalculator partial =
    mock(ShippingCalculator.class, CALLS_REAL_METHODS);
```

Với spy, những lời gọi không stub thường chuyển tới **method thật** theo cơ chế spy của Mockito. Với `CALLS_REAL_METHODS`, các method không stub của mock được cấu hình để **thử gọi implementation thật**.

Cả hai có thể dẫn tới tình trạng một phần method chạy thật, phần khác bị thay bằng stub.

### Vì sao partial mock có thể là dấu hiệu xấu?

Giả sử người viết test cần:

```java
doReturn(10_000L)
    .when(spyCalculator)
    .baseRateCents("ZONE-1");
```

để có thể gọi:

```java
long price = spyCalculator.quote("ZONE-1", true);
```

Nếu `baseRateCents(...)` là một method nội bộ của **chính SUT**, câu hỏi nên đặt ra là:

**Vì sao test cần thay nội bộ của SUT thay vì thay dependency tạo ra đơn giá?**

Có thể SUT chưa được tách trách nhiệm, đang trực tiếp đọc database/network, hoặc method quá dài phải cắt bằng spy mới kiểm thử được.

## 15. SUT mẫu cho partial mock: tính phí vận chuyển

```java
import java.util.Objects;

interface ShippingRateGateway {
    long baseRateCents(String zone);
}

class ShippingCalculator {
    private final ShippingRateGateway gateway;

    ShippingCalculator(ShippingRateGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    // Method không final, có thể bị spy/override trong ví dụ.
    long baseRateCents(String zone) {
        return gateway.baseRateCents(zone);
    }

    long quote(String zone, boolean loyaltyMember) {
        if (zone == null || zone.isBlank()) {
            throw new IllegalArgumentException("Invalid zone");
        }

        long base = baseRateCents(zone);
        if (base < 0) {
            throw new IllegalStateException("Invalid rate");
        }

        return loyaltyMember ? base - base / 10 : base;
    }
}
```

Hợp đồng nghiệp vụ:

- Zone rỗng bị từ chối.
- Đơn giá gốc do gateway cung cấp; nếu âm thì không hợp lệ.
- Khách hàng loyalty được giảm **10%** tính trên đơn giá gốc.
- Với `10_000L` cents, phí cuối cùng phải là `9_000L` cents.

SUT đã có `ShippingRateGateway` là **seam rõ ràng**. Vì vậy, ta có thể kiểm thử bằng cách mock gateway — không cần partial mock chính `ShippingCalculator`.

## 16. Test dùng spy: chạy được nhưng có thể che dependency

Một test partial mock có thể trông như sau:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

class ShippingCalculatorSpyTest {
    @Test
    void stubsInternalBaseRateMethod() {
        ShippingRateGateway gateway = mock(ShippingRateGateway.class);
        ShippingCalculator calculator =
            spy(new ShippingCalculator(gateway));

        // Thay method NỘI BỘ của chính SUT.
        doReturn(10_000L)
            .when(calculator)
            .baseRateCents("ZONE-1");

        assertEquals(9_000L, calculator.quote("ZONE-1", true));

        // Test này không đi tới gateway thật hoặc mock.
        verify(calculator).baseRateCents("ZONE-1");
        verifyNoInteractions(gateway);
    }
}
```

Test **có thể PASS**, nhưng cần nhìn kỹ bằng chứng:

- `quote(...)` chạy thật và áp dụng phép giảm giá.
- `baseRateCents(...)` đã bị thay bằng stub; logic đọc gateway **không chạy**.
- `verifyNoInteractions(gateway)` minh họa rằng test đã bỏ qua hoàn toàn dependency thật cần cô lập.
- Test phụ thuộc việc `quote` gọi đúng method nội bộ có tên `baseRateCents`.

Nếu refactor service để bỏ method wrapper hoặc inline lời gọi gateway trong `quote`, test partial mock có thể phải sửa **dù quy tắc giảm giá không đổi**.

**Không khẳng định test trên vô ích:** nó có thể bảo vệ phép giảm giá trong một đoạn code legacy chưa tách được. Nhưng với SUT đã có port `ShippingRateGateway`, sử dụng spy để thay method nội bộ là một lựa chọn kém rõ hơn.

## 17. Test tốt hơn: giữ SUT thật, mock gateway

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class ShippingCalculatorTest {
    @Test
    void appliesLoyaltyDiscountToGatewayPrice() {
        ShippingRateGateway gateway = mock(ShippingRateGateway.class);
        when(gateway.baseRateCents("ZONE-1"))
            .thenReturn(10_000L);

        ShippingCalculator calculator =
            new ShippingCalculator(gateway);

        assertEquals(9_000L, calculator.quote("ZONE-1", true));
        verify(gateway).baseRateCents("ZONE-1");
    }

    @Test
    void invalidZoneDoesNotReachGateway() {
        ShippingRateGateway gateway = mock(ShippingRateGateway.class);
        ShippingCalculator calculator =
            new ShippingCalculator(gateway);

        assertThrows(
            IllegalArgumentException.class,
            () -> calculator.quote(" ", true)
        );
        verifyNoInteractions(gateway);
    }

    @Test
    void negativeRateIsRejected() {
        ShippingRateGateway gateway = mock(ShippingRateGateway.class);
        when(gateway.baseRateCents("ZONE-1"))
            .thenReturn(-1L);

        ShippingCalculator calculator =
            new ShippingCalculator(gateway);

        assertThrows(
            IllegalStateException.class,
            () -> calculator.quote("ZONE-1", false)
        );
    }
}
```

Test này tốt hơn vì:

1. **Không stub method của SUT**. `ShippingCalculator` được tạo thật.
2. **Cổng phụ thuộc** `ShippingRateGateway` được kiểm soát bằng Mockito.
3. Validation, logic đọc gateway, điều kiện lỗi và phép giảm giá vẫn chạy thật.
4. Kết quả và tương tác quan trọng được kiểm chứng, nhưng không buộc service phải có method wrapper `baseRateCents`.
5. Việc đổi cấu trúc method nội bộ không cần làm test thay đổi nếu hợp đồng bên ngoài còn nguyên.

**Điểm cần nhớ:** test quality phụ thuộc **ràng buộc nào đã được đặt**, không phải chỉ phụ thuộc việc có hay không từ khóa `spy`.

## 18. Bẫy `when(spy.method())`: code thật chạy trong Arrange

Với Mockito spy, cú pháp stubbing quen thuộc có thể **chạy method thật trước khi tạo stub**:

```java
ShippingCalculator calculator = spy(
    new ShippingCalculator(realGateway)
);

// Có thể gọi thực sự tới realGateway TRONG ARRANGE:
when(calculator.baseRateCents("ZONE-1"))
    .thenReturn(10_000L);
```

Vì Java đánh giá `calculator.baseRateCents("ZONE-1")` trước khi gọi `when(...)`, spy có thể chạy implementation thật, kéo theo I/O hoặc exception.

### Ví dụ test tái hiện và sửa bằng `doReturn`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class SpyStubbingTimingTest {
    @Test
    void whenOnSpyExecutesRealMethodDuringArrange() {
        ShippingRateGateway dangerousGateway = zone -> {
            throw new IllegalStateException("External call forbidden");
        };
        ShippingCalculator calculator =
            spy(new ShippingCalculator(dangerousGateway));

        assertThrows(
            IllegalStateException.class,
            () -> when(calculator.baseRateCents("ZONE-1"))
                .thenReturn(10_000L)
        );
    }

    @Test
    void doReturnSkipsRealMethodDuringStubbing() {
        ShippingRateGateway dangerousGateway = zone -> {
            throw new IllegalStateException("External call forbidden");
        };
        ShippingCalculator calculator =
            spy(new ShippingCalculator(dangerousGateway));

        doReturn(10_000L)
            .when(calculator)
            .baseRateCents("ZONE-1");

        assertEquals(9_000L, calculator.quote("ZONE-1", true));
    }
}
```

`doReturn` giải quyết **vấn đề thời điểm gọi method thật trong Arrange**. Nhưng nó **không tự giải quyết thiết kế**: test vẫn đang stub method của SUT thay vì inject một gateway mock.

Dùng `doReturn` có chọn lọc khi spy thực sự cần thiết; đừng thay mọi `when(...)` thành `doReturn(...)` chỉ để né việc suy nghĩ về đúng dependency.

## 19. `CALLS_REAL_METHODS`: không phải một object thật đã được khởi tạo đầy đủ

Một kiểu partial mock khác:

```java
import static org.mockito.Mockito.CALLS_REAL_METHODS;
import static org.mockito.Mockito.mock;

ShippingCalculator calculator =
    mock(ShippingCalculator.class, CALLS_REAL_METHODS);
```

Nếu không có cấu hình constructor đặc biệt, Mockito **thông thường không thực hiện constructor của class** khi tạo mock. Do đó trạng thái cần có trong object có thể không được khởi tạo. Trong `ShippingCalculator`, field `gateway` cần được gán qua constructor.

### Một test minh họa rủi ro

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.CALLS_REAL_METHODS;
import static org.mockito.Mockito.mock;

import org.junit.jupiter.api.Test;

class CallsRealMethodsWithoutConstructorTest {
    @Test
    void realMethodMayUseUninitializedField() {
        ShippingCalculator partial =
            mock(ShippingCalculator.class, CALLS_REAL_METHODS);

        // Method quote() gọi method thật baseRateCents(),
        // nhưng gateway của mock chưa được constructor gán.
        assertThrows(
            NullPointerException.class,
            () -> partial.quote("ZONE-1", true)
        );
    }
}
```

Đây là ví dụ **chẩn đoán anti-pattern**, không phải lời khuyên dùng `NullPointerException` làm hợp đồng test. Nếu một test cần gọi các method thật trên một object có state, thường nên **tạo object thật và mock dependency**.

Có những cấu hình Mockito cho phép sử dụng constructor khi tạo mock, hoặc spy một object đã có trạng thái. Tuy nhiên, càng cần nhiều cờ để khởi tạo partial mock, càng nên tự hỏi có thể tách seam interface/constructor một cách đơn giản hơn không.

### Spy và object gốc có chia sẻ state không?

Đừng mặc định `spy(realObject)` là một proxy sống luôn chuyển mọi lời gọi cho **chính instance realObject** gốc. Mockito có những ngữ nghĩa tạo spy dựa trên **bản sao trạng thái**, nên thay đổi object gốc sau khi tạo spy không nhất thiết được spy phản ánh.

Với test stateful, hãy kiểm tra **object thực sự được SUT dùng** và ưu tiên fake hoặc object thật rõ ràng hơn là dựa vào đồng bộ trạng thái ngầm giữa spy và bản gốc.

## 20. `@Spy` và `@InjectMocks` không làm biến mất design smell

Mockito hỗ trợ annotation:

```java
@Spy ShippingCalculator calculator;
@InjectMocks SomeService service;
```

Nhưng hai annotation này **không tự thiết kế lại dependency**:

- `@Spy` tạo/thiết lập spy cho object có thể spy; method chưa stub có thể chạy thật.
- `@InjectMocks` cố đưa mock/spy vào SUT theo quy tắc injection của Mockito; nó không tạo một Spring context hay bảo đảm mọi dependency đã được khai báo/khởi tạo đúng.
- Một field có `@Spy` nhưng phụ thuộc state phức tạp có thể khó tạo đúng fixture.
- Nếu test dùng `@InjectMocks` mà vẫn phải stub hàng chục method của **SUT**, nguyên nhân thường là ranh giới trách nhiệm chưa rõ, không phải thiếu annotation.

Với constructor nhỏ, code sau thường dễ đọc hơn:

```java
ShippingRateGateway gateway = mock(ShippingRateGateway.class);
ShippingCalculator calculator = new ShippingCalculator(gateway);
```

Cách này chỉ rõ **SUT thật** và **dependency mock** ở ngay phần Arrange, không phụ thuộc đoán cách Mockito inject.

## 21. Khi nào partial mock có thể chấp nhận được?

Có những tình huống thực tế:

- **Code legacy chưa thể refactor**: một method rất dài kết hợp nhiều hành vi, cần bảo vệ một nhánh cấp bách trong khi lên kế hoạch tách trách nhiệm.
- **Adapter/plugin có phần method mặc định thật**: muốn stub một lời gọi đắt đỏ nhưng giữ một vài method thật để kiểm tra contract cụ thể.
- **Quy trình migration từng bước**: test partial giúp giữ coverage tạm thời trong lúc thay dần call site bằng port.
- **Đối tượng có behavior thật là mục đích test**: spy có thể giúp kiểm tra interaction bên ngoài nhưng phải hiểu rõ call-through và state.

Dùng partial mock có thể hợp lý **khi chi phí refactor tức thời quá lớn**, nhưng nên ghi rõ trong test:

1. Method nào đang bị thay bằng stub và **vì sao**.
2. Những logic thật nào còn được kiểm thử.
3. Side effect thật nào phải tránh.
4. Những đặc tính nào **chưa được chứng minh**.
5. Điểm nào có thể tách thành dependency trong lần cải tiến sau.

**Không dùng partial mock để biến mọi private/helper method thành “dependency” ẩn.** Nếu logic cần thay là một trách nhiệm riêng, một interface được inject thường bền hơn.

## 22. Khi nào dùng fake thay cho deep stub hoặc spy?

Đôi khi dependency có trạng thái và quá trình test cần quan sát hành vi qua nhiều lần gọi. Một fake nhỏ sẽ rõ nghĩa hơn một chuỗi stub:

```java
import java.util.HashMap;
import java.util.Map;

final class InMemoryPriceLookup implements PriceLookup {
    private record Key(String tenantId, String sku) {}

    private final Map<Key, Long> prices = new HashMap<>();

    void put(String tenantId, String sku, long cents) {
        prices.put(new Key(tenantId, sku), cents);
    }

    @Override
    public long priceCents(String tenantId, String sku) {
        return prices.getOrDefault(new Key(tenantId, sku), 0L);
    }
}
```

Test với fake:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

class QuoteServiceWithFakeTest {
    @Test
    void changesOnlyWhenTenantPriceChanges() {
        InMemoryPriceLookup prices = new InMemoryPriceLookup();
        prices.put("T-7", "SKU-9", 4_000L);
        QuoteEvents events = mock(QuoteEvents.class);
        QuoteService service = new QuoteService(prices, events);

        Quote first = service.issue("T-7", "SKU-9", 2);
        assertEquals(8_000L, first.totalCents());

        prices.put("T-7", "SKU-9", 5_000L);
        Quote second = service.issue("T-7", "SKU-9", 2);
        assertEquals(10_000L, second.totalCents());

        verify(events).publish(first);
        verify(events).publish(second);
    }
}
```

Fake lưu trạng thái theo tenant/SKU qua hai lần gọi. Nhưng nó **không mô phỏng SQL, transaction, permission hoặc network**; không thay thế integration test adapter/database.

**Lựa chọn test double nên xuất phát từ phép quan sát cần có:** mock cho một lời gọi side effect, fake cho trạng thái thay đổi, adapter test cho đường đi SDK, object thật cho logic thuần.

## 23. Tránh mock data object và value object nếu không cần

Một mùi khác thường đi cùng deep stub là mock cả **DTO/record/value object**. Ví dụ, thay vì dùng `new Quote(...)`, test mock một `Quote` rồi stub từng accessor:

```java
Quote quote = mock(Quote.class);
// when(quote.sku()).thenReturn("SKU-9");
// when(quote.totalCents()).thenReturn(8_000L);
```

Đây thường là chi phí không cần thiết và có thể phụ thuộc khả năng mock `record`/final class của MockMaker. `Quote` là một giá trị đơn giản, có `equals` và accessor thật. Trong các test ở bài này, cách rõ nhất là:

```java
Quote expected = new Quote("T-7", "SKU-9", 2, 8_000L);
assertEquals(expected, actual);
```

Dùng object thật cho data giúp test phản ánh **giá trị nghiệp vụ thực**, giảm số stub cần duy trì và tránh assertion PASS chỉ vì mock đã được bảo trả đúng dữ liệu.

## 24. Verification nên tập trung vào ranh giới, không phải mọi helper

Một test có thể over-verify:

```java
verify(vendor).tenant("T-7");
verify(tenant).product("SKU-9");
verify(product).priceCents();
verify(events).publish(expected);
verifyNoMoreInteractions(vendor, tenant, product, events);
```

Đoạn này là **mẫu minh họa** với các mock đã khai báo ở phần setup tương ứng. Nếu đây là **test business logic**, những verification ở nhiều tầng SDK có thể buộc test FAIL khi adapter thay đổi cách truy xuất mà nghiệp vụ vẫn đúng.

Các câu hỏi nên tự đặt:

- **Hợp đồng yêu cầu** tenant/SKU đúng, tổng tiền đúng, publish đúng một lần hay chỉ yêu cầu lời gọi helper theo thứ tự hiện tại?
- Nếu thay vendor SDK bằng API mới, test nào **nên** thay đổi? Adapter test, không phải toàn bộ business tests.
- Nếu SUT thêm một lời gọi cache hoặc metrics, test có nên fail vì `verifyNoMoreInteractions` không?
- Có đủ assertion trên **đầu ra thực** và tương tác side effect quan trọng chưa?
- Có đang kiểm tra quá nhiều chi tiết vì mock cho phép kiểm tra chúng dễ dàng không?

Với một sự kiện nghiệp vụ phải được gửi **đúng một lần**, có thể verify số lần:

```java
verify(events, times(1)).publish(expected);
```

Nhưng `times(1)` chỉ đếm **các invocation khớp đối số**; nếu hợp đồng cấm mọi event bổ sung, cần kiểm tra tương tác khác một cách có mục tiêu, thay vì tưởng chỉ một dòng `times(1)` sẽ bắt mọi lời gọi với đối số khác.

### `ArgumentCaptor` khi payload cần quan sát riêng

Nếu SUT tạo một event phức tạp có trường động, `ArgumentCaptor` có thể giúp kiểm tra **dữ liệu thực sự gửi ra port** mà không verify từng helper xây object:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// Đoạn Then trong test đã gọi service.issue("T-7", "SKU-9", 2).
ArgumentCaptor<Quote> captor =
    ArgumentCaptor.forClass(Quote.class);
verify(events).publish(captor.capture());

Quote sent = captor.getValue();
assertEquals("T-7", sent.tenantId());
assertEquals("SKU-9", sent.sku());
assertEquals(8_000L, sent.totalCents());
```

Trong ví dụ `Quote` là `record` có `equals` theo giá trị, nên `verify(events).publish(expected)` thường **đơn giản hơn captor**. Chỉ dùng captor khi nó thực sự làm hợp đồng cần kiểm tra dễ hiểu hơn.

## 25. Thử mutation để đánh giá test có bắt lỗi thật không

**Mutation A — dùng sai tenant:**

```diff
- long unitPrice = prices.priceCents(tenantId, sku);
+ long unitPrice = prices.priceCents("WRONG-TENANT", sku);
```

Test `QuoteServiceTest` ở mục 10 phải FAIL vì stub đúng `"T-7"` không còn khớp và/hoặc `verify(prices).priceCents("T-7", "SKU-9")` không đạt. Nếu dùng `anyString()` cho tenant và chỉ kiểm tra tổng, test có nguy cơ bỏ sót bug này.

**Mutation B — bỏ quy tắc tính tổng:**

```diff
- long total = Math.multiplyExact(unitPrice, quantity);
+ long total = unitPrice + quantity;
```

Assertion `new Quote("T-7", "SKU-9", 2, 8_000L)` phải FAIL. Đây là bằng chứng test thực sự kiểm tra logic SUT.

**Mutation C — bỏ publish:**

```diff
- events.publish(quote);
  return quote;
```

Assertion tổng có thể vẫn PASS, nhưng `verify(events).publish(expected)` phải FAIL. Đó là lý do verify side effect quan trọng vẫn cần thiết, dù không nên over-verify mọi helper.

**Mutation D — đổi cấu trúc SDK nhưng giữ hợp đồng port:**

```diff
- return vendor.tenant(tenantId).product(sku).priceCents();
+ return vendor.lookupPrice(tenantId, sku);
```

Đây là **mẫu ý tưởng refactor**: method `lookupPrice` chỉ tồn tại nếu API vendor mới hỗ trợ. Sau thay đổi tương ứng ở adapter, các test `QuoteServiceTest` dùng `PriceLookup` **không cần sửa**, còn adapter test cần cập nhật. Một test business deep stub trực tiếp vendor chain có thể vỡ vì cấu trúc cũ biến mất.

**Mutation E — bỏ method wrapper trong SUT dùng spy:**

```diff
- long base = baseRateCents(zone);
+ long base = gateway.baseRateCents(zone);
```

Hợp đồng phí vận chuyển không đổi, nhưng test `ShippingCalculatorSpyTest` có thể FAIL vì nó stub method wrapper không còn được gọi. Test `ShippingCalculatorTest` dùng mock gateway vẫn kiểm tra được cùng hợp đồng.

Sau mỗi mutation, **khôi phục code đúng**. Mục tiêu là phân biệt **lỗi nghiệp vụ cần bị bắt** với **refactor hợp lệ không nên gây test fail**.

## 26. Bảng chẩn đoán deep stub và partial mock

| Hiện tượng | Giả thuyết | Cách cải thiện |
|---|---|---|
| `when(a.b().c().d())` xuất hiện khắp test | Business code phụ thuộc sâu vào SDK/object graph | Tách port/adapter hoặc giới hạn deep stub ở adapter test |
| Nhiều mock trung gian chỉ để lấy một đơn giá | Ranh giới dependency quá rộng | `PriceLookup.priceCents(tenant, sku)` |
| Deep stub trả `0`/`null` bất ngờ | Stub chưa khớp hoặc return type không được mock theo giả định | Stub chính xác, kiểm tra default answer/MockMaker |
| Test PASS khi truyền tenant sai | Dùng `anyString()` quá rộng | Dùng tenant/SKU cụ thể và assertion/verify có mục tiêu |
| `when(spy.method())` gọi network thật | Spy gọi method thật lúc Arrange | `doReturn(...).when(spy)` hoặc tốt hơn mock dependency |
| Partial mock thiếu field khởi tạo | `CALLS_REAL_METHODS` không đồng nghĩa constructor chạy | Tạo object thật và inject mock port |
| Test spy FAIL sau khi đổi helper nội bộ | Test phụ thuộc phương thức của SUT | Verify behavior/output thay vì stub helper |
| `@InjectMocks` vẫn không cô lập I/O | Dependency chưa được đưa thành port | Tách adapter/factory, inspect constructor |
| `verifyNoMoreInteractions` FAIL sau thêm cache/metrics | Ràng buộc implementation quá mức | Chỉ verify tương tác thuộc hợp đồng |
| Mock `Quote` record phức tạp không cần thiết | Data object bị mock thay vì dùng giá trị thật | Tạo record/DTO thật |
| Test chỉ assert `mock.method() == stubbedValue` | Không chạy SUT | Gọi SUT thật, kiểm tra nghiệp vụ |
| Test adapter PASS nhưng production API khác | Mock không kiểm tra giao thức thật | Contract/integration test đúng SDK/môi trường |

## 27. Đo chất lượng test theo “độ bền khi refactor”

Một phép kiểm tra thiết thực là đặt hai tình huống:

| Thay đổi production | Test chất lượng nên làm gì? |
|---|---|
| Sửa phép tính tổng từ nhân thành cộng sai | **FAIL** |
| Không publish một sự kiện bắt buộc | **FAIL** |
| Truyền sai tenant/SKU ra price port | **FAIL** |
| Thay class SDK hoặc đổi chain truy vấn bên trong adapter | Business unit test **vẫn PASS** nếu port giữ hợp đồng |
| Đổi tên một helper nội bộ không ảnh hưởng output | Business unit test **vẫn PASS** |
| Chuyển code từ nhiều helper sang một helper mà không đổi behavior | Unit test theo hợp đồng **vẫn PASS** |
| Adapter gửi sai request thực tế đến vendor | Adapter/contract test **FAIL** |
| Thay database nhưng giữ semantic contract của repository port | Business unit test **vẫn PASS**, integration test cập nhật |

Chất lượng không được đo chỉ bằng **số lượng mock**, **số dòng test** hay **coverage %**. Một test có coverage cao nhưng chỉ verify đường đi implementation có thể yếu khi đối mặt với bug nghiệp vụ và quá nhạy khi refactor.

### Một câu hỏi review hữu ích

> “Nếu tôi thay hoàn toàn cách service thực hiện bên trong, nhưng vẫn trả đúng kết quả và side effect đã cam kết, test này có tiếp tục PASS không?”

Nếu câu trả lời là “không, vì tôi stub helper riêng của service và verify mọi method trong chain”, hãy xem lại ranh giới mocking.

## 28. Checklist review test dùng deep stub hoặc partial mock

1. **SUT đang là object thật hay đã bị mock?** Nếu mock SUT, test có thể không kiểm tra logic cần thiết.
2. **Tại sao xuất hiện chain dài?** Nó thuộc adapter SDK hay business service đang biết quá nhiều?
3. **Deep stub có nằm đúng ranh giới không?** Nếu một port nhỏ có thể thay thế, ưu tiên port.
4. **Có dùng data object thật không?** Tránh mock DTO/record thuần nếu không cần.
5. **Matcher có quá rộng không?** Tenant/SKU/số tiền đúng phải được bảo vệ khi quan trọng.
6. **Có stub method của chính SUT bằng spy không?** Nếu có, tại sao không mock collaborator?
7. **`when(spy.method())` có thể chạy code thật không?** Nếu có, hiểu side effect hoặc dùng `doReturn` có chủ đích.
8. **Partial mock có state khởi tạo hợp lệ không?** Cẩn thận với `CALLS_REAL_METHODS`.
9. **Test có kiểm tra cả success, validation và error path không?** Đừng chỉ kiểm tra một happy path đã được stub.
10. **`verify` bảo vệ hợp đồng hay ràng buộc chi tiết nội bộ?** Tránh `verifyNoMoreInteractions` một cách vô thức.
11. **Refactor hợp lệ có làm test vỡ không?** Nếu có, xem xét chuyển verification sang port hoặc output.
12. **Mock/fake có đủ bằng chứng không?** Adapter, HTTP, database thật cần contract/integration test khi phù hợp.
13. **Fixture có độc lập không?** Tạo mock/fake mới từng test, tránh state rò và stub thừa ở `@BeforeEach`.
14. **Có lộ trình cải thiện thiết kế không?** Nếu bắt buộc dùng partial mock legacy, ghi rõ giới hạn và kế hoạch tách seam.

## 29. Tự kiểm tra kiến thức

**Câu 1.** `RETURNS_DEEP_STUBS` giải quyết vấn đề gì?

**Đáp án:** Nó cho phép Mockito tạo các nested mocks khi lời gọi trung gian trả kiểu có thể mock, nhờ đó có thể stub chuỗi như `vendor.tenant(...).product(...).priceCents()` mà không tự tạo mock từng cấp.

**Câu 2.** Một test dùng deep stub và assert kết quả nghiệp vụ đúng có vô giá trị không?

**Đáp án:** Không. Nếu SUT thật chạy và assertion phát hiện sai logic, test vẫn có giá trị. Cần đánh giá thêm mức coupling vào chuỗi SDK và khả năng bảo trì khi refactor.

**Câu 3.** Vì sao thay deep stub bằng ba mock thủ công chưa chắc cải thiện thiết kế?

**Đáp án:** Nó chỉ làm rõ setup, còn SUT vẫn phụ thuộc toàn bộ object graph. Tách `PriceLookup` và `VendorPriceAdapter` mới thực sự đưa coupling SDK ra khỏi business logic.

**Câu 4.** `verify(vendor.tenant(...).product(...)).priceCents()` có phải luôn nên thêm vào test business?

**Đáp án:** Không. Nó ràng buộc đường đi nội bộ. Chỉ verify ở cấp đó nếu chính chuỗi gọi là hợp đồng đang kiểm tra, chẳng hạn trong adapter test.

**Câu 5.** Vì sao `when(spy.baseRateCents("ZONE-1"))` có thể gọi gateway thật?

**Đáp án:** Java đánh giá đối số của `when` trước; spy có thể thực thi method thật tại thời điểm Arrange, và method ấy gọi gateway. `doReturn(...).when(spy)` tránh chạy method thật khi stub.

**Câu 6.** `doReturn` có tự sửa được design smell partial mock không?

**Đáp án:** Không. Nó chủ yếu ngăn method thật chạy lúc stubbing; test vẫn có thể đang thay phương thức nội bộ của chính SUT thay vì dependency.

**Câu 7.** `mock(ShippingCalculator.class, CALLS_REAL_METHODS)` có luôn tạo object đầy đủ như `new ShippingCalculator(gateway)` không?

**Đáp án:** Không. Constructor thường không chạy nếu không được cấu hình đặc biệt; các field bắt buộc có thể chưa được khởi tạo, khiến real method ném exception.

**Câu 8.** Khi nào fake có trạng thái phù hợp hơn deep stub?

**Đáp án:** Khi test cần quan sát dữ liệu thay đổi qua nhiều lời gọi, ví dụ cập nhật giá trong `InMemoryPriceLookup`. Fake nên nhỏ và không cố mô phỏng toàn bộ vendor SDK.

**Câu 9.** Vì sao `anyString()` có thể làm test bỏ sót lỗi chuyển sai tenant?

**Đáp án:** Vì stub chấp nhận nhiều giá trị không đúng. Khi SUT gọi `"WRONG-TENANT"`, nó có thể vẫn nhận cùng đơn giá và trả tổng “đúng” theo assertion quá yếu.

**Câu 10.** Nên đặt test nào để chứng minh adapter dùng SDK thật đúng cách?

**Đáp án:** Unit test adapter với mocks bảo vệ việc map tham số/call chain; khi cần chứng minh SDK/protocol và server thực sự hoạt động, bổ sung contract/integration test trong môi trường phù hợp.

**Câu 11.** Nếu refactor thay method wrapper của SUT mà output không đổi nhưng test spy FAIL, điều đó nói lên gì?

**Đáp án:** Có thể test đang ràng buộc một method nội bộ không thuộc hợp đồng. Nên chuyển sang test SUT thật với mock dependency và assertion kết quả nghiệp vụ.

**Câu 12.** Mục tiêu cuối cùng khi giảm deep stubs và partial mocks là gì?

**Đáp án:** Không phải đạt “zero mocks”, mà là **cô lập đúng dependency, giữ logic cần test chạy thật và chỉ kiểm chứng output/tương tác có ý nghĩa** để phát hiện lỗi mà không tạo test dễ vỡ khi refactor.

### Ghi nhớ

- **Deep stub** làm dễ setup chuỗi API, nhưng có thể khiến business unit test phụ thuộc quá sâu vào cấu trúc SDK.
- **Partial mock/spy** có thể thay một phần method của SUT; nếu phải stub nội bộ để chạy được test, hãy cân nhắc tách dependency.
- **`when(spy.method())` có thể chạy method thật trong Arrange**; `doReturn(...).when(spy)` ngăn call-through khi stubbing nhưng không tự sửa thiết kế.
- **`CALLS_REAL_METHODS` không tự bảo đảm trạng thái object đã được khởi tạo**; object thật với dependency mock thường an toàn, rõ ràng hơn.
- **Port/adapter + constructor injection** giúp business test tập trung vào validation, tính toán và side effect; adapter test sở hữu chuỗi gọi vendor.
- **Dùng fake cho trạng thái, mock cho tương tác, record/value object thật cho dữ liệu**, và chỉ dùng deep stub/partial mock khi có lý do cụ thể.
- Test chất lượng cần **FAIL khi nghiệp vụ sai và PASS khi refactor hợp lệ**, không chỉ PASS vì mock đã trả giá trị mà test yêu cầu.
