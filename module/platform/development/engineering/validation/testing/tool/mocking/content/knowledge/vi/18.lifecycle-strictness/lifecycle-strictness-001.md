# Vòng đời tạo, khai báo hành vi, sử dụng và kiểm chứng mock

## 1. Một bài kiểm thử với Mockito diễn ra theo vòng đời nào?

Trong unit test Java, **mock** là test double do Mockito quản lý để cô lập phụ thuộc của lớp đang kiểm thử (*system under test*, viết tắt **SUT**). Mock không thay thế logic của SUT; nó thay các cộng tác viên mà SUT sử dụng, chẳng hạn cổng đọc dữ liệu, cổng thanh toán, repository hoặc hệ thống gửi thông báo.

Một test điển hình trải qua bốn chặng:

1. **Create — Tạo mock và lắp SUT:** tạo đối tượng phụ thuộc giả, truyền chúng vào lớp thật cần test.
2. **Stub — Khai báo hành vi:** thiết lập phản hồi của mock cho những lời gọi mà kịch bản dự kiến thực hiện.
3. **Act — Sử dụng mock gián tiếp qua SUT:** gọi phương thức nghiệp vụ **thật**, để nó tương tác với mock.
4. **Assert / Verify — Kiểm tra:** đối chiếu kết quả công khai, ngoại lệ và một số tương tác quan trọng.

Ví dụ ngắn:

~~~java
// 1. Create
PriceCatalog prices = mock(PriceCatalog.class);
CheckoutService service = new CheckoutService(prices);

// 2. Stub
when(prices.priceFor("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

// 3. Act: chạy lớp thật
BigDecimal total = service.total("BOOK-01", 2);

// 4. Assert và Verify
assertEquals(new BigDecimal("240.00"), total);
verify(prices).priceFor("BOOK-01");
~~~

Điều cốt lõi là **không nhầm việc cấu hình mock với việc chạy SUT**. Nếu một test chỉ viết `when(...).thenReturn(...)` rồi kiểm tra rằng mock trả giá trị đúng, test ấy chủ yếu đang chứng minh Mockito hoạt động, chưa kiểm tra logic nghiệp vụ.

Bài thuộc chương **Vòng đời và độ nghiêm ngặt** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**. Module thực hành dùng test double và Mockito để cô lập phụ thuộc trong unit test Java: từ stubbing, argument matcher đến `verify` và `ArgumentCaptor`; phân biệt mock, stub, fake, spy; đồng thời kiểm thử tương tác vừa đủ để test không dễ vỡ khi refactor. Ở bài này, trọng tâm là **vòng đời của mock trong từng test và ý nghĩa của strict stubbing**.

Sau bài học, bạn sẽ:

- Thiết kế test theo quy trình Create → Stub → Act → Assert/Verify.
- Dùng `@ExtendWith(MockitoExtension.class)` và `@Mock` để tạo mock tách biệt giữa các test.
- Chọn cách bố trí `@BeforeEach` và phần stubbing phù hợp.
- Hiểu default answer của mock, stubbing cần thiết và stubbing thừa.
- Giải thích `UnnecessaryStubbingException`, `PotentialStubbingProblem` và `Strictness.STRICT_STUBS`.
- Phân biệt `reset`, `clearInvocations` và **tạo mock mới**.
- Kết hợp `verify`, matcher và `ArgumentCaptor` theo hợp đồng nghiệp vụ.
- Nhận biết các ngoại lệ trong vòng đời của spy, static mock và test bất đồng bộ.

## 2. Sơ đồ vòng đời một test và thời điểm Mockito kiểm tra

~~~mermaid
flowchart TD
    A["JUnit chuẩn bị test"] --> B["@Mock: tạo mock mới"]
    B --> C["Tạo SUT thật từ các mock"]
    C --> D["Arrange: stub lời gọi cần dùng"]
    D --> E["Act: gọi SUT"]
    E --> F{"SUT gọi mock?"}
    F --> G["Mock so khớp đối số và cung cấp response"]
    G --> H["SUT xử lý kết quả hoặc ngoại lệ"]
    H --> I["Assert kết quả, verify tương tác quan trọng"]
    F --> I
    I --> J["Kết thúc test / MockitoExtension cleanup"]
    J --> K{"Strict stubbing hợp lệ?"}
    K -- "Có" --> L["Test hoàn thành"]
    K -- "Stub thừa / không khớp" --> M["Thông báo lỗi để sửa test"]
~~~

Lưu ý: sơ đồ biểu thị tiến trình điển hình, không khẳng định tất cả kiểm tra strictness đều chỉ xảy ra khi kết thúc test. **Một số lỗi có thể xuất hiện ngay lúc lời gọi không khớp xảy ra**; các lỗi stubbing không sử dụng thường được phát hiện trong bước dọn dẹp/hoàn tất test của Mockito.

| Chặng | Trách nhiệm chính | Dấu hiệu test có vấn đề |
| --- | --- | --- |
| Create | Cấp mock đúng kiểu, truyền đúng instance vào SUT | SUT dùng collaborator thật hoặc mock khác |
| Stub | Đặt phản hồi cho kịch bản đang kiểm tra | Stub quá nhiều, sai đối số, thiếu matcher |
| Act | Chạy phương thức nghiệp vụ thật | Test gọi mock trực tiếp rồi kết luận SUT đúng |
| Assert | Kiểm tra output/exception theo hợp đồng | Chỉ verify nội bộ, bỏ sót kết quả |
| Verify | Kiểm tra tác động có ý nghĩa | Verify mọi helper, số lần và thứ tự không cần thiết |
| Cleanup | Đóng tài nguyên Mockito, kiểm tra strictness | Rò rỉ static mock, stub thừa, state test dùng chung |

**Mô hình suy nghĩ quan trọng:** stubbing là **chuẩn bị tình huống**, còn assertion và verification là **đánh giá hành vi đã diễn ra**. Chúng không thay thế nhau.

## 3. Create: tạo mock và gắn vào SUT thật

Để kiểm thử service có phụ thuộc bên ngoài, nên tách chúng thành interface và inject qua constructor:

~~~java
interface PriceCatalog {
    BigDecimal priceFor(String sku);
}

final class CheckoutService {
    private final PriceCatalog catalog;

    CheckoutService(PriceCatalog catalog) {
        this.catalog = catalog;
    }

    BigDecimal total(String sku, int quantity) {
        return catalog.priceFor(sku)
                .multiply(BigDecimal.valueOf(quantity));
    }
}
~~~

Một test thủ công:

~~~java
@Test
void calculatesTotal() {
    PriceCatalog catalog = mock(PriceCatalog.class);
    CheckoutService service = new CheckoutService(catalog);

    when(catalog.priceFor("BOOK-01"))
            .thenReturn(new BigDecimal("120.00"));

    assertEquals(
            new BigDecimal("240.00"),
            service.total("BOOK-01", 2));
}
~~~

Với cách này, mỗi lần gọi test tạo một mock độc lập. Điều đó quan trọng vì mock sở hữu **cấu hình stubbing** và **lịch sử tương tác** riêng.

### 3.1. MockitoExtension và field @Mock

Với JUnit Jupiter, cách thông dụng là:

~~~java
@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PriceCatalog catalog;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(catalog);
    }

    // Các @Test ở đây.
}
~~~

`MockitoExtension` khởi tạo và quản lý các field `@Mock` theo vòng đời test. Cấu hình mặc định của extension trên Mockito 5 sử dụng chế độ strict stubbing (thường là `STRICT_STUBS`), giúp phát hiện những stub thừa hoặc không nhất quán.

Ở đây, `CheckoutService` không được mock. Nếu mock cả service:

~~~java
CheckoutService service = mock(CheckoutService.class);

when(service.total("BOOK-01", 2))
        .thenReturn(new BigDecimal("240.00"));
~~~

thì code thật của `total` không chạy. Test chỉ chứng minh phản hồi đã được khai báo, không bảo vệ phép nhân trong SUT.

### 3.2. @InjectMocks có thể dùng, nhưng không phải phép màu

Mockito hỗ trợ:

~~~java
@Mock PriceCatalog catalog;
@InjectMocks CheckoutService service;
~~~

`@InjectMocks` cố gắng khởi tạo và gắn các mock vào đối tượng đích theo các cơ chế injection được hỗ trợ. Tuy nhiên, nó **không** tự làm mọi dependency trong ứng dụng thành mock, không thay thế DI container và không chứng minh object được cấu hình đầy đủ như trong production.

Với ví dụ học thuật nhỏ, constructor tường minh:

~~~java
service = new CheckoutService(catalog);
~~~

thường dễ đọc hơn và cho thấy rõ rằng **SUT dùng đúng instance mock do test sở hữu**.

### 3.3. @Mock ở tham số test

`MockitoExtension` còn có thể cấp mock qua tham số:

~~~java
@Test
void checksOneCase(@Mock PriceCatalog catalog) {
    CheckoutService service = new CheckoutService(catalog);
    when(catalog.priceFor("BOOK-01"))
            .thenReturn(new BigDecimal("120.00"));

    assertEquals(
            new BigDecimal("240.00"),
            service.total("BOOK-01", 2));
}
~~~

Mock tham số có phạm vi dễ quan sát tại chỗ. Nếu SUT cần nhiều collaborator ở phần lớn test, field `@Mock` với `@BeforeEach` tạo SUT thường gọn hơn.

## 4. Stub: khai báo hành vi, không gọi nghiệp vụ

Các cách khai báo phổ biến:

~~~java
// Trả kết quả cố định.
when(catalog.priceFor("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

// Ném lỗi.
when(catalog.priceFor("BAD-SKU"))
        .thenThrow(new IllegalStateException("Catalog unavailable"));

// Hai kết quả liên tiếp.
when(catalog.priceFor("BOOK-01"))
        .thenReturn(
                new BigDecimal("120.00"),
                new BigDecimal("125.00"));
~~~

Khi một lời gọi thực tế trên mock **khớp** phương thức và đối số stub, Mockito dùng phản hồi đã khai báo. Với chuỗi `thenReturn(A, B)`, lời gọi đầu khớp trả A, lời gọi thứ hai trả B, các lần tiếp theo tiếp tục trả **giá trị cuối**.

Một stub chỉ thực sự có ích khi nhánh SUT đang test **cần** nó. Không nên khai báo “phòng khi dùng” mọi mock ở phần setup chung.

### 4.1. Lời gọi chưa stub dùng default answer

Với mock thông thường, các lời gọi không có stub phù hợp được Mockito xử lý bằng default answer:

| Kiểu trả về | Giá trị mặc định thường gặp |
| --- | --- |
| `boolean` | `false` |
| `int`, `long` | `0`, `0L` |
| `String` và đa số reference type | `null` |
| `void` | Không thực thi tác động ngoài |
| Một số loại collection/optional hoặc các kiểu đặc biệt | Theo quy tắc default answer của phiên bản/cấu hình Mockito |

Không nên coi các giá trị này là một phần hợp đồng nghiệp vụ. Ví dụ SUT nhận `null` từ catalog vì quên stub không có nghĩa catalog thật cho phép `null`. Hãy xác định đầu vào và phản hồi cần kiểm tra rõ ràng.

### 4.2. Argument matcher phải nhất quán

~~~java
when(gateway.lookup(
        eq("BOOK-01"),
        anyString()))
        .thenReturn(product);
~~~

Nếu một tham số dùng matcher, các tham số còn lại trong **cùng lời gọi** cũng phải dùng matcher:

~~~java
// SAI: trộn đối số thô với matcher.
when(gateway.lookup("BOOK-01", anyString()))
        .thenReturn(product);
~~~

Lỗi thường gặp là `InvalidUseOfMatchersException`. Sử dụng `eq("BOOK-01")` cho phần cụ thể.

Matcher quá rộng như `any()` có thể khiến test vẫn pass khi SUT truyền sai đối số. `anyString()` không khớp `null` trong Mockito hiện đại; `any()` có thể khớp `null`. Chọn matcher theo hợp đồng thay vì theo mức độ “dễ xanh”.

### 4.3. Phương thức void và spy có cách stub riêng

Với `void`:

~~~java
doThrow(new IllegalStateException("Queue unavailable"))
        .when(queue)
        .enqueue(message);
~~~

Không thể dùng `when(queue.enqueue(...)).thenThrow(...)` vì `enqueue` trả `void`.

Với **spy**, `when(spy.realMethod())` có thể chạy implementation thật ngay lúc stub. Nếu method có I/O, dùng `doReturn(value).when(spy).method(...)` sẽ tránh gọi implementation thật ở **bước cấu hình** cho method đó. Tuy nhiên, method khác chưa stub trên spy vẫn có thể thực thi code thật. Unit test nghiệp vụ thường nên mock một **interface ở ranh giới I/O** hơn là spy client thật.

## 5. Act: gọi SUT, không kiểm tra quá sớm

Sau khi tạo mock và khai báo hành vi, cần gọi **một hành động nghiệp vụ rõ ràng**:

~~~java
BigDecimal total = service.total("BOOK-01", 2);
~~~

Đây là thời điểm code thật của SUT chạy và tương tác với mock. Sau đó mới kiểm tra:

~~~java
assertEquals(new BigDecimal("240.00"), total);
verify(catalog).priceFor("BOOK-01");
~~~

Tránh viết:

~~~java
// Test này chỉ xác nhận hành vi của mock, không chạy SUT.
when(catalog.priceFor("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

assertEquals(
        new BigDecimal("120.00"),
        catalog.priceFor("BOOK-01"));
~~~

Một test như vậy có thể dùng để khám phá cú pháp Mockito, nhưng không phải unit test hữu ích của `CheckoutService`.

### 5.1. Một hành động nghiệp vụ mỗi test không phải luật cứng

Một test thông thường nên có **một kịch bản chính** và ít nhất một assertion có ý nghĩa. Tuy nhiên, khi cần kiểm tra hợp đồng qua nhiều lần gọi — như retry, cache hoặc idempotency — hoàn toàn có thể gọi SUT nhiều lần trong **cùng một test**, miễn là trình tự đó chính là điều cần kiểm tra.

Đừng chia một kịch bản có trạng thái qua hai phương thức test để “test A chuẩn bị, test B kiểm tra”: thứ tự test không phải một cơ chế chuẩn bị dữ liệu đáng tin cậy.

### 5.2. Giới hạn của test bất đồng bộ

Nếu SUT tạo công việc bất đồng bộ, gọi method có thể trả về **trước khi mock được gọi**. Test cần chờ một điều kiện hoàn tất đáng tin (future/completion stage, latch, executor có thể điều khiển), rồi mới verify. `verify(times(1))` không tự chờ công việc bất đồng bộ hoàn tất. Không nên dùng `Thread.sleep` tùy ý để giảm lỗi flaky.

## 6. Assert và Verify: hai câu hỏi khác nhau

Một unit test chất lượng thường ưu tiên kết quả quan sát được:

~~~java
assertEquals(expectedQuote, actualQuote);
~~~

`verify` được thêm khi một tương tác với phụ thuộc **là một phần hợp đồng**:

~~~java
verify(publisher).publish(expectedQuote);
~~~

| Công cụ | Câu hỏi |
| --- | --- |
| `assertEquals` | Giá trị nghiệp vụ trả về có đúng? |
| `assertThrows` | SUT xử lý hoặc truyền ngoại lệ đúng? |
| `verify(mock).method(args)` | Có đúng một lời gọi khớp? |
| `verify(mock, times(n))` | Có chính xác n lời gọi khớp? |
| `verify(mock, never()).method(args)` | Lời gọi khớp có bị cấm? |
| `verifyNoInteractions(mock)` | Mock có hoàn toàn không được gọi? |
| `ArgumentCaptor<T>` | SUT đã truyền đối tượng có những thuộc tính gì? |
| `InOrder` | Quan hệ trước/sau giữa các lời gọi có đúng? |

`verify(mock).method(args)` tương đương `verify(mock, times(1)).method(args)`. Số lần chính xác chỉ cần thiết khi đó là hợp đồng, ví dụ **không gửi hai thông báo giống nhau** hoặc giới hạn lần retry. Nếu số lời gọi helper nội bộ có thể thay đổi khi tối ưu, không nên buộc `times(n)`.

### 6.1. “Không tương tác” và “không có thêm tương tác”

~~~java
verifyNoInteractions(publisher);
~~~

nghĩa là publisher hoàn toàn không có lời gọi nào. Trong khi:

~~~java
verify(publisher).publish(expectedQuote);
verifyNoMoreInteractions(publisher);
~~~

nghĩa là sau khi xác minh lời gọi đã nêu, không được còn lời gọi nào chưa kiểm tra. `verifyNoMoreInteractions` dễ khiến test quá ràng buộc vào implementation; chỉ dùng nếu “không có thêm tương tác” thuộc hợp đồng thật.

### 6.2. ArgumentCaptor trong vòng đời

~~~java
ArgumentCaptor<Quote> captor =
        ArgumentCaptor.forClass(Quote.class);

service.createQuote(request);

verify(publisher).publish(captor.capture());
Quote sent = captor.getValue();

assertEquals("BOOK-01", sent.sku());
~~~

Thông thường, `ArgumentCaptor` được dùng ở bước **Verify/Assert**, sau khi SUT chạy. Nếu payload là **đối tượng khả biến** bị sửa sau khi gửi, captor giữ tham chiếu chứ không tự snapshot trạng thái tại thời điểm lời gọi; muốn giữ trạng thái lịch sử, cần snapshot khi mock được gọi (ví dụ qua `doAnswer`) hoặc dùng DTO bất biến.

## 7. Bài toán xuyên suốt: dịch vụ tạo báo giá

Ta tạo một `QuoteService` dùng bốn phụ thuộc:

- `StockGateway`: kiểm tra tồn kho.
- `ProductCatalog`: lấy giá đơn vị.
- `ShippingTariff`: lấy phí vận chuyển.
- `QuotePublisher`: gửi thông điệp báo giá đã tạo.

Tất cả đều là **ranh giới I/O** được cô lập bằng mock; `QuoteService` chạy logic thật.

Quy tắc nghiệp vụ:

1. `sku` và `country` không rỗng, `quantity > 0`.
2. Nếu tồn kho không đủ, ném `OutOfStockException` và **không** gọi catalog, tariff hay publisher.
3. Nếu có hàng, lấy giá và phí vận chuyển.
4. Tổng tiền = đơn giá × số lượng + phí vận chuyển.
5. Chỉ publish báo giá khi dữ liệu cần thiết đã có và tính toán thành công.
6. Nếu catalog lỗi, truyền lỗi ra và không tạo thông điệp.

~~~mermaid
flowchart TD
    A["QuoteService.createQuote(request)"] --> B{"Input hợp lệ?"}
    B -- "Không" --> C["IllegalArgumentException"]
    B -- "Có" --> D["StockGateway.hasUnits"]
    D --> E{"Có đủ hàng?"}
    E -- "Không" --> F["OutOfStockException"]
    E -- "Có" --> G["ProductCatalog.unitPrice"]
    G --> H{"Lấy giá thành công?"}
    H -- "Không" --> I["Truyền lỗi, không publish"]
    H -- "Có" --> J["ShippingTariff.feeFor"]
    J --> K["Tính Quote"]
    K --> L["QuotePublisher.publish"]
    L --> M["Trả Quote"]
~~~

Ở nhánh thiếu hàng, **không cần stub giá hoặc phí vận chuyển**. Đây là ví dụ trực tiếp về vòng đời và strictness: chỉ khai báo hành vi cho những lời gọi thực sự cần để SUT đi vào nhánh được test.

### 7.1. Mã Java 17 của SUT

Tạo `src/main/java/com/example/quotes/QuoteService.java`:

~~~java
package com.example.quotes;

import java.math.BigDecimal;
import java.util.Objects;

public final class QuoteService {
    private final StockGateway stock;
    private final ProductCatalog catalog;
    private final ShippingTariff shipping;
    private final QuotePublisher publisher;

    public QuoteService(
            StockGateway stock,
            ProductCatalog catalog,
            ShippingTariff shipping,
            QuotePublisher publisher) {
        this.stock = Objects.requireNonNull(stock);
        this.catalog = Objects.requireNonNull(catalog);
        this.shipping = Objects.requireNonNull(shipping);
        this.publisher = Objects.requireNonNull(publisher);
    }

    public Quote createQuote(QuoteRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.sku() == null
                || request.sku().isBlank()
                || request.country() == null
                || request.country().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid quote request");
        }

        if (!stock.hasUnits(
                request.sku(), request.quantity())) {
            throw new OutOfStockException(request.sku());
        }

        BigDecimal unitPrice = Objects.requireNonNull(
                catalog.unitPrice(request.sku()),
                "Unit price is required");

        BigDecimal shippingFee = Objects.requireNonNull(
                shipping.feeFor(request.country()),
                "Shipping fee is required");

        BigDecimal itemsTotal = unitPrice.multiply(
                BigDecimal.valueOf(request.quantity()));

        Quote quote = new Quote(
                request.sku(),
                request.quantity(),
                request.country(),
                unitPrice,
                shippingFee,
                itemsTotal.add(shippingFee));

        publisher.publish(quote);
        return quote;
    }
}

record QuoteRequest(
        String sku, int quantity, String country) {}

record Quote(
        String sku,
        int quantity,
        String country,
        BigDecimal unitPrice,
        BigDecimal shippingFee,
        BigDecimal total) {}

interface StockGateway {
    boolean hasUnits(String sku, int quantity);
}

interface ProductCatalog {
    BigDecimal unitPrice(String sku);
}

interface ShippingTariff {
    BigDecimal feeFor(String country);
}

interface QuotePublisher {
    void publish(Quote quote);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}
~~~

Trong code trên, validation chạy **trước** bất kỳ lời gọi ngoài nào. Nếu stock hết, SUT dừng **trước** catalog và shipping. Phí vận chuyển chỉ được lấy khi đã có giá. Publisher được gọi **sau** khi `Quote` đã tạo.

Đây là mô hình unit test; ứng dụng thật cần kiểm soát nhất quán dữ liệu, độ tin cậy thông điệp và lỗi publish. Một mock không chứng minh message broker thật hoạt động.

## 8. Cấu hình JUnit Jupiter và Mockito

Ví dụ dùng Java 17, JUnit Jupiter và Mockito 5. Một `build.gradle` theo Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Đây là phiên bản minh họa được cố định để đọc ví dụ, không nhằm khẳng định phiên bản mới nhất. Cấu trúc:

~~~text
src/
├── main/java/com/example/quotes/
│   └── QuoteService.java
└── test/java/com/example/quotes/
    └── QuoteServiceTest.java
~~~

Có thể chạy lớp test bằng Gradle Wrapper:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.quotes.QuoteServiceTest"
~~~

~~~bash
# macOS/Linux
./gradlew test --tests 'com.example.quotes.QuoteServiceTest'
~~~

Phần này cung cấp lệnh để người học tự thực hành. Không cần kết nối database, API tồn kho hoặc message broker thật.

## 9. Bộ test đầy đủ: mỗi kịch bản có đúng stubbing cần thiết

Tạo `src/test/java/com/example/quotes/QuoteServiceTest.java`:

~~~java
package com.example.quotes;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock StockGateway stock;
    @Mock ProductCatalog catalog;
    @Mock ShippingTariff shipping;
    @Mock QuotePublisher publisher;

    private QuoteService service;

    @BeforeEach
    void setUp() {
        // Chỉ lắp SUT; chưa stub hành vi không cần thiết.
        service = new QuoteService(
                stock, catalog, shipping, publisher);
    }

    private QuoteRequest validRequest() {
        return new QuoteRequest("BOOK-01", 2, "VN");
    }

    @Test
    void createsAndPublishesQuoteWhenAllDependenciesSucceed() {
        when(stock.hasUnits("BOOK-01", 2))
                .thenReturn(true);
        when(catalog.unitPrice("BOOK-01"))
                .thenReturn(new BigDecimal("120.00"));
        when(shipping.feeFor("VN"))
                .thenReturn(new BigDecimal("15.00"));

        Quote actual = service.createQuote(validRequest());

        Quote expected = new Quote(
                "BOOK-01",
                2,
                "VN",
                new BigDecimal("120.00"),
                new BigDecimal("15.00"),
                new BigDecimal("255.00"));

        assertEquals(expected, actual);
        verify(publisher).publish(expected);
    }

    @Test
    void rejectsInvalidInputWithoutCallingDependencies() {
        QuoteRequest invalid =
                new QuoteRequest("  ", 2, "VN");

        assertThrows(
                IllegalArgumentException.class,
                () -> service.createQuote(invalid));

        verifyNoInteractions(
                stock, catalog, shipping, publisher);
    }

    @Test
    void stopsAfterStockRejection() {
        // Duy nhất lời gọi stock cần thiết cho nhánh này.
        when(stock.hasUnits("BOOK-01", 2))
                .thenReturn(false);

        assertThrows(
                OutOfStockException.class,
                () -> service.createQuote(validRequest()));

        verify(stock).hasUnits("BOOK-01", 2);
        verifyNoInteractions(catalog, shipping, publisher);
    }

    @Test
    void doesNotPublishWhenCatalogFails() {
        when(stock.hasUnits("BOOK-01", 2))
                .thenReturn(true);

        when(catalog.unitPrice("BOOK-01"))
                .thenThrow(new IllegalStateException(
                        "Catalog unavailable"));

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.createQuote(validRequest()));

        assertEquals("Catalog unavailable", error.getMessage());
        verifyNoInteractions(shipping, publisher);
    }

    @Test
    void propagatesPublisherFailure() {
        when(stock.hasUnits("BOOK-01", 2))
                .thenReturn(true);
        when(catalog.unitPrice("BOOK-01"))
                .thenReturn(new BigDecimal("120.00"));
        when(shipping.feeFor("VN"))
                .thenReturn(new BigDecimal("15.00"));

        Quote expected = new Quote(
                "BOOK-01", 2, "VN",
                new BigDecimal("120.00"),
                new BigDecimal("15.00"),
                new BigDecimal("255.00"));

        doThrow(new IllegalStateException("Queue unavailable"))
                .when(publisher)
                .publish(expected);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.createQuote(validRequest()));

        assertEquals("Queue unavailable", error.getMessage());
        verify(publisher).publish(expected);
    }
}
~~~

### 9.1. Đọc test thành công theo vòng đời

**Create:** `MockitoExtension` khởi tạo bốn mock, `@BeforeEach` tạo `QuoteService` thật.

**Stub:** Test khai báo stock có hàng, catalog trả giá 120.00, shipping trả phí 15.00. Không stub publisher vì `publish` là `void` và mặc định mock không làm gì.

**Act:** Test gọi `service.createQuote(validRequest())`. SUT thật gọi stock, catalog, shipping, tính tổng và gọi publisher.

**Assert:** So sánh `Quote` mong đợi có tổng 255.00.

**Verify:** `verify(publisher).publish(expected)` kiểm tra hành động phát thông điệp có ý nghĩa.

Việc stub rồi verify có hai vai trò riêng: stubbing tạo đầu vào phản hồi của phụ thuộc, verification xác nhận một tác động đã được yêu cầu.

### 9.2. Nhánh validation: không stub gì cả

`rejectsInvalidInputWithoutCallingDependencies` chỉ gọi SUT với request sai và xác minh rằng **không phụ thuộc nào bị gọi**. Nếu thêm một loạt stub trong setup chung, chúng sẽ không được dùng bởi test này.

Điều cần học: **không có stub** là lựa chọn đúng trong nhiều kịch bản. Tạo mock không có nghĩa là phải cấu hình tất cả method.

### 9.3. Nhánh hết hàng: chỉ stub stock

Trong test `stopsAfterStockRejection`, các lời gọi catalog, shipping và publisher đều bị cấm. Vì vậy chỉ stub stock để trả `false`. Khai báo thêm:

~~~java
// KHÔNG cần trong nhánh hết hàng.
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

là một **unused stubbing**. Mockito ở strict mode có thể thông báo lỗi sau test, giúp bạn nhận ra fixture thừa hoặc test đã không chạy nhánh như dự tính.

### 9.4. Nhánh lỗi publisher: doThrow trên void

`doThrow(...).when(publisher).publish(expected)` khai báo hành vi ném ngoại lệ cho `void`. Stubbing chỉ có hiệu lực khi SUT đã đi qua các bước tính báo giá và gọi `publish` với đúng đối số.

Nếu đối số expected không khớp, mock void mặc định không làm gì; SUT có thể trả về bình thường, khiến `assertThrows` thất bại. Điều này báo hiệu phải kiểm tra lại dữ liệu và nhánh thực tế, không nới matcher bừa bãi để làm test pass.

## 10. Strict stubbing là gì và giúp ích ở giai đoạn nào?

**Strictness** là mức độ Mockito kiểm soát việc bạn **khai báo stub** và **sử dụng mock**. Với `MockitoExtension` thông thường, `Strictness.STRICT_STUBS` là hành vi mặc định đáng khuyến khích.

Strict stubbing giúp:

- Phát hiện stub đã khai báo nhưng không được sử dụng trong kịch bản.
- Báo hiệu một số trường hợp lời gọi thực tế không khớp các đối số đã stub.
- Giảm số cấu hình thừa, khiến mục tiêu test rõ hơn.
- Khuyến khích việc lắp fixture tách biệt và không phụ thuộc vào stubbing ngoài ý muốn.

Strictness **không xác minh nghiệp vụ thay bạn**. Nó không biết “giá đúng” hoặc “publish phải xảy ra”; bạn vẫn cần assertion và verification.

### 10.1. Các mức strictness phổ biến

| Mức | Ý nghĩa khái quát | Khuyến nghị |
| --- | --- | --- |
| `STRICT_STUBS` | Kiểm tra nghiêm unused stubbing và nhiều tình huống stubbing mismatch | **Ưu tiên** cho test mới |
| `WARN` | Báo cảnh báo/hint thay vì áp dụng cùng mức fail ở một số vấn đề | Hữu ích trong quá trình chuyển đổi test cũ |
| `LENIENT` | Nới kiểm tra liên quan stubbing | Chỉ dùng khi có lý do cụ thể |

Ví dụ cấu hình tường minh trên lớp:

~~~java
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class QuoteServiceTest {
    // ...
}
~~~

Các import tương ứng:

~~~java
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;
~~~

Không cần luôn viết annotation này nếu extension ở phiên bản và cấu hình đang dùng đã mặc định strict stubs. Đặt tường minh có ích khi đội muốn thể hiện chính sách của test suite.

### 10.2. Strictness khác verification

Stubbing:

~~~java
when(stock.hasUnits("BOOK-01", 2)).thenReturn(true);
~~~

nói rằng **nếu** lời gọi khớp xảy ra, phản hồi là true.

Verification:

~~~java
verify(stock).hasUnits("BOOK-01", 2);
~~~

nói rằng lời gọi khớp **đã xảy ra đúng một lần**.

Strictness có thể phát hiện một stub không được dùng, nhưng điều đó không giống verification toàn bộ hành vi. Chẳng hạn, một stub được dùng không chứng minh SUT đã publish đúng giá. **Đừng dùng strict stubbing thay cho assertion nghiệp vụ.**

## 11. UnnecessaryStubbingException: đã khai báo nhưng không sử dụng

Giả sử ta có setup chung:

~~~java
@BeforeEach
void setUp() {
    service = new QuoteService(
            stock, catalog, shipping, publisher);

    when(stock.hasUnits("BOOK-01", 2))
            .thenReturn(true);
    when(catalog.unitPrice("BOOK-01"))
            .thenReturn(new BigDecimal("120.00"));
    when(shipping.feeFor("VN"))
            .thenReturn(new BigDecimal("15.00"));
}
~~~

Sau đó một test chỉ kiểm tra validation:

~~~java
@Test
void invalidRequest() {
    assertThrows(
            IllegalArgumentException.class,
            () -> service.createQuote(
                    new QuoteRequest("", 2, "VN")));
}
~~~

Vì validation dừng trước cả lời gọi stock, **ba stubbing trong `@BeforeEach` đều không được sử dụng** trong test này. Với strict stubs, Mockito có thể ném `UnnecessaryStubbingException` khi hoàn tất test.

Có hai khả năng cần xem xét:

1. **Test đúng, fixture thừa:** bỏ các stub khỏi setup và đặt chúng ở từng test cần dùng.
2. **Test sai hoặc SUT đi sai nhánh:** có thể một stub được dự kiến sử dụng nhưng SUT dừng sớm không đúng; cần kiểm tra logic và dữ liệu.

**Cách sửa ưu tiên:**

~~~java
@BeforeEach
void setUp() {
    service = new QuoteService(
            stock, catalog, shipping, publisher);
}

@Test
void happyPath() {
    when(stock.hasUnits("BOOK-01", 2)).thenReturn(true);
    when(catalog.unitPrice("BOOK-01"))
            .thenReturn(new BigDecimal("120.00"));
    when(shipping.feeFor("VN"))
            .thenReturn(new BigDecimal("15.00"));

    // Gọi SUT, assert và verify.
}
~~~

Chỉ khai báo hành vi phục vụ kịch bản, không cấu hình tất cả mock “để dùng chung”.

### 11.1. Unused stub không phải lỗi của Mockito

Mockito giúp chỉ ra một sự không nhất quán giữa **Arrange** và **Act**. Nếu một stub không dùng, bỏ stub thừa giúp test ngắn hơn. Nếu bạn tin chắc stub phải được dùng, kiểm tra:

- SUT có nhận **đúng instance mock** không?
- Input có đi vào nhánh cần stub không?
- Lời gọi có khớp method và đối số không?
- Một ngoại lệ xuất hiện trước khi SUT gọi mock không?
- Test có gọi SUT thật, hay chỉ verify mock trực tiếp?

Không bật `lenient()` ngay khi thấy một test fail vì unused stub. Hãy tìm nguyên nhân trước.

## 12. PotentialStubbingProblem: lời gọi không khớp đối số đã stub

Trong strict mode, Mockito có thể báo `PotentialStubbingProblem` khi code được test gọi một method với **đối số khác** so với stubbing mà test đã khai báo.

Ví dụ:

~~~java
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

// SUT thực tế lại gọi:
catalog.unitPrice("BOOK-02");
~~~

Nếu đây là lỗi do SUT truyền sai SKU, strictness giúp phát hiện sớm. Nếu đây là lỗi do dữ liệu test không khớp kịch bản, chỉnh stub cho đúng. Đừng thay bằng `anyString()` chỉ để lỗi biến mất, vì matcher rộng có thể che lỗi nghiệp vụ.

Không phải mọi lời gọi chưa được stub đều chắc chắn dẫn tới `PotentialStubbingProblem`; hành vi phụ thuộc vào ngữ cảnh, nguồn khai báo stubbing, phiên bản và cấu hình Mockito. Điều cần nhớ là **strict stubbing có thể phát hiện một số mismatch**, còn default answer vẫn áp dụng trong những trường hợp không có stub phù hợp mà Mockito cho phép.

### 12.1. Khi cố ý stub cùng method nhiều lần

Với một mock thông thường:

~~~java
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

when(catalog.unitPrice("BOOK-02"))
        .thenReturn(new BigDecimal("50.00"));
~~~

Cách này có thể hợp lệ, nhưng các test complex hoặc một spy có thể gặp vấn đề vì cú pháp `when(mock.method(...))` thực hiện một lời gọi trong bước khai báo, và Mockito có thể nhầm với stubbing đã tồn tại khi sử dụng một số cấu hình.

Khi bạn **cố ý** tái khai báo hành vi hoặc muốn tránh thực thi method thật trên spy, dùng dạng `doReturn(...).when(mock).method(...)` có thể thích hợp:

~~~java
doReturn(new BigDecimal("120.00"))
        .when(catalog).unitPrice("BOOK-01");

doReturn(new BigDecimal("50.00"))
        .when(catalog).unitPrice("BOOK-02");
~~~

Nhưng nếu test chỉ cần một SKU, một stub chính xác là tốt nhất. Không dùng re-stubbing như cách chữa mọi mismatch.

### 12.2. Mismatch cũng có thể là dấu hiệu lỗi nghiệp vụ

Giả sử SUT được yêu cầu báo giá `BOOK-01` nhưng gọi catalog với `BOOK-02`. Test lý tưởng không chỉ “cho phép bất kỳ SKU nào” mà phải bảo vệ dữ liệu:

~~~java
verify(catalog).unitPrice("BOOK-01");
~~~

Cần xem xét cách truyền SKU trong SUT, không nới matcher để tăng số test xanh.

## 13. Lenient: ngoại lệ có chủ đích, không phải chế độ mặc định

Có thể nới strictness với:

~~~java
lenient()
        .when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

hoặc cấu hình strictness của class/test:

~~~java
@MockitoSettings(strictness = Strictness.LENIENT)
~~~

Tuy nhiên, **nới strictness là đánh đổi**: giảm khả năng phát hiện stub thừa hoặc mismatch. Không nên dùng `LENIENT` cho toàn bộ suite chỉ để bỏ qua báo lỗi đang hữu ích.

Một trường hợp có thể cân nhắc lenient: fixture legacy có một stub được chia sẻ cho nhiều nhánh do giới hạn kiến trúc, và việc tách fixture ngay lập tức quá tốn kém. Khi ấy:

1. Ghi rõ vì sao stub có thể không dùng.
2. Ưu tiên nới **một stub cụ thể** thay vì cả lớp.
3. Không dùng lenient như cách che lỗi dữ liệu sai.
4. Lập kế hoạch tách fixture khi code dễ thay đổi.

Ngay cả trong trường hợp đó, **bỏ stub thừa** vẫn thường là giải pháp sạch hơn.

## 14. Vòng đời @BeforeEach, @Test và @AfterEach

JUnit Jupiter mặc định tạo một instance test class mới cho mỗi phương thức test (`PER_METHOD`). `@BeforeEach` chạy trước từng test, và `@AfterEach` chạy sau từng test theo vòng đời của Jupiter. `MockitoExtension` phối hợp để quản lý mock theo từng lần thực thi test.

Mẫu phù hợp:

~~~java
@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock StockGateway stock;
    @Mock ProductCatalog catalog;
    @Mock ShippingTariff shipping;
    @Mock QuotePublisher publisher;

    QuoteService service;

    @BeforeEach
    void setUp() {
        service = new QuoteService(
                stock, catalog, shipping, publisher);
    }

    @Test
    void firstScenario() {
        // Stubbing chỉ cho firstScenario.
    }

    @Test
    void secondScenario() {
        // Stubbing chỉ cho secondScenario.
    }
}
~~~

Trong mẫu này:

- Mock được cấp bởi extension.
- SUT mới được tạo trước test.
- Phản hồi được khai báo ở đúng test cần dùng.
- Mỗi test không dựa vào lịch sử gọi hay phản hồi của test khác.

### 14.1. Vì sao không nên chia sẻ mock ở static field?

~~~java
// PHẢN VÍ DỤ: mock và cấu hình dùng chung không có lý do.
static StockGateway sharedStock = mock(StockGateway.class);
~~~

Nếu hai test dùng cùng `sharedStock`, lịch sử tương tác và stubbing có thể ảnh hưởng lẫn nhau. Một test có thể pass khi chạy riêng nhưng fail khi chạy cả lớp hoặc chạy song song.

Đừng dùng `@TestMethodOrder` để tạo chuỗi “test A stub, test B sử dụng”. Unit test độc lập phải nhận được cùng kết quả dù đổi thứ tự chạy.

### 14.2. Với PER_CLASS và parameterized test

Nếu dùng `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`, một test instance có thể sống xuyên nhiều phương thức. Điều này càng làm các field mutable do bạn tự tạo có nguy cơ giữ trạng thái ngoài ý muốn. Hãy đảm bảo fixture được khởi tạo lại cho từng lần chạy nếu cần.

Với `@ParameterizedTest`, mỗi bộ dữ liệu là một lần thực thi riêng; mock và fixture không nên mang trạng thái từ bộ dữ liệu trước sang bộ dữ liệu sau.

### 14.3. Không gọi MockitoAnnotations.openMocks cùng lúc với MockitoExtension nếu không cần

`MockitoExtension` đã xử lý khởi tạo annotation. Tự gọi thêm `MockitoAnnotations.openMocks(this)` trong cùng lớp có thể làm việc quản lý mock phức tạp hoặc thay instance đang được SUT giữ. Chọn **một cơ chế lifecycle rõ ràng**.

## 15. Nếu không dùng MockitoExtension: openMocks và MockitoSession

Đôi khi dự án chưa dùng extension hoặc cần quản lý Mockito bằng tay.

### 15.1. MockitoAnnotations.openMocks

~~~java
class ManualMockitoLifecycleTest {
    @Mock PriceCatalog catalog;
    private AutoCloseable mocks;
    private CheckoutService service;

    @BeforeEach
    void setUp() {
        mocks = MockitoAnnotations.openMocks(this);
        service = new CheckoutService(catalog);
    }

    @AfterEach
    void tearDown() throws Exception {
        mocks.close();
    }

    @Test
    void example() {
        when(catalog.priceFor("BOOK-01"))
                .thenReturn(new BigDecimal("120.00"));

        assertEquals(
                new BigDecimal("240.00"),
                service.total("BOOK-01", 2));
    }
}
~~~

Import bổ sung cho đoạn minh họa:

~~~java
import org.mockito.Mock;
import org.mockito.MockitoAnnotations;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
~~~

`openMocks(this)` khởi tạo các field Mockito annotation và trả về `AutoCloseable` cần được đóng. Bản thân `openMocks` không tương đương toàn bộ chính sách strictness/lifecycle của `MockitoExtension`. Vì vậy, nếu dùng cách thủ công, bạn cần hiểu cơ chế quản lý được chọn.

### 15.2. MockitoSession

Một lựa chọn nâng cao để quản lý vòng đời và strictness là `MockitoSession`:

~~~java
private MockitoSession session;

@BeforeEach
void setUp() {
    session = Mockito.mockitoSession()
            .initMocks(this)
            .strictness(Strictness.STRICT_STUBS)
            .startMocking();

    service = new CheckoutService(catalog);
}

@AfterEach
void tearDown() {
    session.finishMocking();
}
~~~

Đoạn trên giả định lớp test có field `@Mock PriceCatalog catalog` cùng field `CheckoutService service`. `finishMocking()` kết thúc session và thực hiện kiểm tra strictness tương ứng. Đảm bảo nó được gọi ngay cả khi test có exception thông qua lifecycle `@AfterEach`.

**Khuyến nghị:** với JUnit Jupiter hiện đại, `MockitoExtension` thường ngắn gọn và ít lỗi quản lý hơn. Chỉ dùng cách thủ công khi framework hoặc yêu cầu tích hợp thực sự cần.

## 16. reset và clearInvocations không thay được test độc lập

Mockito có hai thao tác thường bị dùng sai:

~~~java
reset(mock);
clearInvocations(mock);
~~~

| API | Xóa gì? | Giữ gì? | Cạm bẫy |
| --- | --- | --- | --- |
| `reset(mock)` | Cấu hình stubbing và lịch sử tương tác của mock | Không đảo ngược I/O và không reset state ngoài mock | Test dễ phụ thuộc nhiều giai đoạn ngầm |
| `clearInvocations(mock)` | Lịch sử tương tác của mock | Các stub đã khai báo | Có thể che lời gọi không mong muốn xảy ra trước đó |
| Tạo mock mới | Có state và lịch sử mới | Không giữ state cũ | **Ưu tiên** cho mỗi test mới |

Cả hai lệnh không phải cơ chế “undo” các hành động thật đã xảy ra trên spy hoặc fake. Chúng cũng **không tự xóa field trong một `Answer` do bạn tạo và chia sẻ**, nếu Answer đó là một object Java riêng.

Ví dụ anti-pattern:

~~~java
@Test
void combinesSeveralUnrelatedScenarios() {
    when(catalog.priceFor("BOOK-01"))
            .thenReturn(new BigDecimal("120.00"));

    service.total("BOOK-01", 2);

    reset(catalog);

    when(catalog.priceFor("BOOK-01"))
            .thenReturn(new BigDecimal("100.00"));

    service.total("BOOK-01", 2);

    // Nhiều kịch bản bị buộc chung một phương thức test.
}
~~~

Nếu đó là hai kịch bản độc lập, hãy viết **hai test khác nhau với mock riêng**. Nếu thực sự cần kiểm tra thay đổi trạng thái theo thời gian (ví dụ cache, retry), dùng một kịch bản liên tiếp được đặt tên rõ và verify theo hợp đồng, thay vì reset lịch sử để test pass.

## 17. Mock, stub, fake và spy trong vòng đời test

Một **test double** không nhất thiết phải được tạo bởi Mockito. Bốn vai trò thường gặp:

| Loại | Cách tạo | Thế mạnh | Điều cần tránh |
| --- | --- | --- | --- |
| Mock | `mock(Gateway.class)` hoặc `@Mock` | Stub và verify tại ranh giới | Verify quá nhiều chi tiết |
| Stub | Một object trả dữ liệu cố định, hoặc stubbing của mock | Cấp đầu vào cho SUT | Nhầm stub với assertion |
| Fake | Implementation in-memory với dữ liệu có ý nghĩa | Kiểm tra trạng thái thực của fake | Fake khác DB thật ở transaction/constraint |
| Spy | `spy(realObject)` | Giữ một phần logic thật | Method chưa stub có thể chạy I/O |

Trong vòng đời:

- **Create** có thể chọn mock, fake hoặc spy tùy mục đích.
- **Stub** thường dành cho mock hoặc spy; fake có thể được chuẩn bị dữ liệu bằng API riêng.
- **Act** luôn chạy SUT thật.
- **Assert/Verify** chọn trạng thái hoặc tương tác phù hợp, không mặc định verify tất cả.

Ví dụ một fake queue dùng `List<Quote>` có thể cho test assert số thông điệp đã ghi mà không cần `verify`. Nếu hợp đồng là “publisher đã được yêu cầu gửi đúng một lần”, mock và `verify(publisher).publish(expected)` trực tiếp hơn.

### 17.1. Spy cần chú ý chặng Stub

~~~java
// Có thể gọi phương thức thật ngay ở Arrange:
when(spyRates.fetch("VN")).thenReturn(rate);
~~~

Với spy, `when(spy.method())` đánh giá method trong biểu thức stubbing. Nếu method thật gọi HTTP/DB/file, tác dụng phụ có thể xảy ra **trước Act**. `doReturn(rate).when(spyRates).fetch("VN")` tránh thực thi method thật ở bước thiết lập lời gọi được stub; nhưng các method **chưa stub** vẫn có thể thực thi implementation thật.

### 17.2. MockedStatic có scope riêng

Nếu SUT gọi static method mà chưa thể refactor:

~~~java
try (MockedStatic<LegacyRates> rates =
             mockStatic(LegacyRates.class)) {
    rates.when(() -> LegacyRates.forRegion("VN"))
            .thenReturn(new BigDecimal("0.08"));

    // Act, Assert và MockedStatic.verify trong scope.
}
~~~

Controller cần `close()`, nên `try-with-resources` là lựa chọn an toàn. Static mock có phạm vi gắn với thread tạo ra nó; không xem nó như dependency được inject hoặc như một thay thế toàn cục xuyên nhiều thread.

## 18. Mockito strictness và những gì nó không bảo đảm

Strictness là công cụ quản lý **sự nhất quán của test**, không tự chứng minh hệ thống bên ngoài hoạt động.

Strict mode có thể phát hiện:

- Stub không dùng.
- Một số lần gọi lệch đối số stub.
- Việc khai báo hành vi không khớp với con đường thực thi dự tính.

Strict mode **không tự chứng minh**:

- Dữ liệu từ HTTP client thật là đúng.
- Message broker đã nhận thông điệp.
- DB đã commit transaction.
- Không có lỗi số học hoặc sai công thức trong SUT.
- Không có race condition ở luồng khác.
- Tương tác đang verify là một phần hợp đồng thay vì chi tiết implementation.

Muốn bảo vệ phép tính, cần `assertEquals(expected, result)`. Muốn bảo vệ không gửi trùng, cần verify số lần hoặc fake cho trạng thái. Muốn bảo vệ adapter hạ tầng, cần integration/contract test riêng.

### 18.1. Một test quá nghiêm về tương tác vẫn có thể kém chất lượng

~~~java
verify(stock).hasUnits("BOOK-01", 2);
verify(catalog).unitPrice("BOOK-01");
verify(shipping).feeFor("VN");
verify(publisher).publish(expected);
verifyNoMoreInteractions(stock, catalog, shipping, publisher);
~~~

Không phải lúc nào đoạn này cũng sai; nhưng nếu chỉ mục đích là xác nhận tổng tiền và publish, việc kiểm tra **mọi** collaborator và “không có thêm bất kỳ lời gọi nào” có thể khiến test vỡ khi SUT được refactor thêm caching/metric một cách hợp lệ.

Thường chọn:

~~~java
assertEquals(expected, actual);
verify(publisher).publish(expected);
~~~

và chỉ thêm verification chi tiết khi có lý do nghiệp vụ rõ.

### 18.2. Kiểm tra thứ tự cũng phải có lý do

`InOrder` phù hợp khi quan hệ như “lưu dữ liệu trước khi phát sự kiện” là bắt buộc. Không cần `InOrder` cho mọi method chỉ để mô tả lại code từng dòng.

## 19. Những lỗi thường gặp theo từng chặng

| Giai đoạn | Triệu chứng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- | --- |
| Create | `Wanted but not invoked` | SUT không dùng đúng instance mock | Kiểm tra constructor injection |
| Create | `@Mock` là null | Không khởi tạo Mockito annotation | Dùng `MockitoExtension` hoặc `openMocks` |
| Create | Test ảnh hưởng nhau | Shared/static mock hoặc fixture mutable | Tạo mock mới theo từng test |
| Stub | `UnnecessaryStubbingException` | Khai báo stub không được dùng | Di chuyển stub vào test cần |
| Stub | `PotentialStubbingProblem` | Lời gọi khác đối số đã stub trong strict mode | Kiểm tra data, matcher và code SUT |
| Stub | `InvalidUseOfMatchersException` | Trộn matcher với đối số thô | Dùng `eq(...)` cho đối số cố định |
| Stub | Spy truy cập DB/file trong Arrange | `when(spy.realMethod())` chạy code thật | Mock interface hoặc dùng `doReturn` đúng ngữ cảnh |
| Act | Mock trả `null` bất ngờ | Lời gọi không khớp stub | Kiểm tra method/đối số |
| Act | Test không bảo vệ SUT | Đang gọi mock trực tiếp thay SUT | Gọi service thật |
| Verify | `Wanted 1 time but was 2` | SUT gọi lặp, hoặc verification quá chặt | Đối chiếu hợp đồng số lần |
| Verify | `never()` pass dù có lời gọi khác | Chỉ kiểm tra đối số khớp | Dùng matcher phù hợp hoặc `verifyNoInteractions` |
| Verify | Captor thấy state mới | Đối tượng mutable bị đổi sau invocation | Snapshot trong `doAnswer` hoặc DTO bất biến |
| Cleanup | Test sau vẫn chịu static stub | Quên đóng `MockedStatic` | Dùng `try-with-resources` |
| Cleanup | `reset` không làm Answer counter về 0 | State do object Answer riêng nắm giữ | Tạo Answer mới cho mỗi test |
| Lifecycle | Test chỉ fail khi chạy cả suite | Shared mock/Answer/cache/fixture | Cô lập từng test, không ép thứ tự |

### 19.1. Debug lỗi UnnecessaryStubbingException

Quy trình:

1. Tìm chính xác câu `when` hoặc `doReturn` được báo thừa.
2. Kiểm tra test có thực sự gọi SUT không.
3. Xác định nhánh nào được thực thi và có thể đến method đã stub không.
4. Nếu nhánh đó không gọi method, **xóa stub**.
5. Nếu lẽ ra phải gọi, tìm sự khác biệt ở đầu vào hoặc logic.
6. Chỉ cân nhắc lenient nếu có trường hợp chia sẻ setup thật sự khó tách, với lý do được ghi rõ.

### 19.2. Debug lỗi đối số không khớp

Quy trình:

1. So sánh giá trị stub và giá trị thực tế SUT truyền.
2. Kiểm tra `equals` của DTO; `BigDecimal.equals` xét scale.
3. Kiểm tra primitive/wrapper, null và matcher có kiểu.
4. Xác minh SUT nhận đúng mock instance.
5. Sửa dữ liệu hoặc code thật nếu sai hợp đồng.
6. Không thay mọi tham số bằng `any()` vì có thể che lỗi truyền nhầm dữ liệu.

## 20. Quy tắc chọn mức độ nghiêm ngặt hợp lý

Khi thiết kế test mới, có thể dùng bảng quyết định:

| Câu hỏi | Cách làm |
| --- | --- |
| Có thể tạo mock mới mỗi test không? | **Có:** dùng `MockitoExtension` và local fixture |
| Kịch bản này cần stub nào? | Chỉ khai báo những lời gọi dự kiến dùng |
| Dữ liệu cụ thể có phải hợp đồng? | Dùng giá trị cụ thể hoặc `eq` |
| Kết quả công khai có thể assert không? | Ưu tiên `assertEquals` hoặc `assertThrows` |
| Có tác động ngoài bắt buộc không? | `verify` đúng tương tác đó |
| Có phải cấm tác động ngoài khi input sai? | `verifyNoInteractions` hoặc `never` phù hợp |
| Số lần gọi có quan trọng không? | Dùng `times` hoặc giới hạn thích hợp |
| Stub bị báo thừa? | Xóa stub hoặc sửa kịch bản; không lenient đại trà |
| Test phải reset mock mới chạy được? | Xem lại việc chia sẻ state/test |
| Cần dùng static hoặc spy? | Xem xét refactor sang interface trước, quản lý scope rõ |

Tư duy cần giữ: **“nghiêm ngặt với hợp đồng, linh hoạt với chi tiết triển khai.”** Strict stubbing giúp test rõ hơn, nhưng một verification thừa có thể vẫn khiến test yếu về khả năng bảo trì.

## 21. Bài tập thực hành

### Bài 1 — Vẽ vòng đời của một test

Viết lại test báo giá thành công theo bốn phần `Create`, `Stub`, `Act`, `Assert/Verify`. Gạch chân dòng nào **thực thi code thật của SUT** và dòng nào chỉ đăng ký phản hồi mock.

### Bài 2 — Unnecessary stubbing

Đưa stubbing của stock, catalog và shipping vào `@BeforeEach`. Chạy test validation trong môi trường strict stubs. Quan sát unused stubbing và sửa bằng cách chỉ để phần **lắp SUT** trong setup.

### Bài 3 — Nhánh hết hàng

Viết test kiểm tra `OutOfStockException`. Chỉ stub stock trả `false`, verify catalog/shipping/publisher không có tương tác. Giải thích vì sao không cần stub method `void publish`.

### Bài 4 — Lệch đối số stub

Stub giá cho `"BOOK-01"` rồi thử sửa SUT để truyền `"BOOK-02"`. Quan sát strictness và assertion. Sửa code hoặc dữ liệu thay vì dùng `anyString()` vô điều kiện.

### Bài 5 — Phân biệt assert và verify

Với nhánh thành công, bỏ `assertEquals(expected, actual)` và chỉ để `verify(publisher).publish(expected)`. Sau đó thử thay giá trị return của SUT nhưng vẫn publish đúng. Giải thích vì sao cả output và tác động ngoài đôi khi đều cần kiểm tra.

### Bài 6 — Kiểm chứng dữ liệu bằng captor

Thay `verify(publisher).publish(expected)` bằng `ArgumentCaptor<Quote>`. Assert `sku`, `quantity`, `shippingFee` và `total`. Nêu khi nào captor có giá trị hơn việc verify đối số expected nguyên khối.

### Bài 7 — Bỏ reset bằng cách tách test

Tạo một test chứa hai kịch bản giá khác nhau và dùng `reset(catalog)` giữa chúng. Viết lại thành hai phương thức test độc lập, mỗi test có cấu hình mock riêng.

### Bài 8 — Strictness và lenient

Tạo một unused stub cố ý. Giải thích hậu quả của `lenient().when(...)` so với việc xóa stub. Chỉ ra trường hợp nào có thể chấp nhận nới strictness có phạm vi nhỏ.

### Bài 9 — Spy và Arrange side effect

Giả định một `FilePriceCatalog` thật đọc tệp trong `unitPrice`. Giải thích vì sao `when(spy.unitPrice(...))` có thể đọc tệp lúc setup. Chuyển thiết kế sang mock `ProductCatalog` và chạy SUT thật.

### Bài 10 — Lifecycle không dùng extension

Viết lớp test dùng `MockitoAnnotations.openMocks(this)` với `@BeforeEach` và `@AfterEach`. So sánh với `MockitoExtension` về mức độ phải quản lý cleanup và strictness.

### Bài 11 — Kiểm tra state dùng chung

Cố tình đặt mock trong `static` field, để hai test cùng stub và verify nó. Phân tích vì sao kết quả có thể phụ thuộc thứ tự. Sửa bằng field `@Mock` được quản lý theo từng test.

### Bài 12 — Ranh giới bất đồng bộ

Giả sử `publisher.publish` được gọi từ một executor sau khi `createQuote` trả về. Nêu lý do verify ngay lập tức có thể flaky và đề xuất một cơ chế hoàn tất có thể điều khiển trước khi xác minh.

## 22. Checklist kết thúc bài

- [ ] Hiểu vòng đời Create → Stub → Act → Assert/Verify và cleanup.
- [ ] Giữ SUT thật; mock phụ thuộc ở ranh giới bên ngoài.
- [ ] Dùng `MockitoExtension` để quản lý `@Mock` theo vòng đời JUnit Jupiter.
- [ ] Biết tạo mock local hoặc tham số `@Mock` khi phù hợp.
- [ ] Chỉ stub các lời gọi kịch bản thực sự cần.
- [ ] Biết mock chưa stub trả default answer chứ không tự chạy implementation thật.
- [ ] Dùng argument matcher nhất quán và không mở matcher quá rộng.
- [ ] Hiểu strict stubbing, `STRICT_STUBS` và vì sao nên ưu tiên nó.
- [ ] Biết xử lý `UnnecessaryStubbingException` bằng cách bỏ stub thừa.
- [ ] Biết đọc `PotentialStubbingProblem` như dấu hiệu lệch đối số cần điều tra.
- [ ] Không dùng `LENIENT` đại trà để làm test xanh.
- [ ] Assert kết quả/ngoại lệ và verify tương tác thật sự mang ý nghĩa.
- [ ] Phân biệt `verifyNoInteractions` với `verifyNoMoreInteractions`.
- [ ] Biết `ArgumentCaptor` quan sát đối số và cẩn trọng với object mutable.
- [ ] Hiểu `reset`/`clearInvocations` không thay việc tạo mock mới cho mỗi test.
- [ ] Không chia sẻ mock, Answer có trạng thái hoặc static mock giữa các test.
- [ ] Biết quản lý `openMocks`, `MockitoSession` hoặc `MockedStatic` khi dùng thủ công.
- [ ] Nhận diện tác dụng phụ của spy và giới hạn của test bất đồng bộ.
- [ ] Không coi strictness hoặc verify là bằng chứng hệ thống mạng/DB thật hoạt động.
- [ ] Có thể giải thích vì sao test vẫn bền vững khi implementation refactor hợp lệ.

**Ghi nhớ:** vòng đời mock rõ ràng giúp unit test dễ đọc, dễ chạy độc lập và dễ chẩn đoán. Hãy **tạo mock mới**, **stub tối thiểu**, **chạy SUT thật**, **assert hành vi công khai**, rồi **verify những tương tác thuộc hợp đồng**. `STRICT_STUBS` giúp phát hiện cấu hình thừa hoặc lệch, nhưng việc lựa chọn assertion đúng và không kiểm tra quá nhiều chi tiết mới quyết định chất lượng lâu dài của bài test.

