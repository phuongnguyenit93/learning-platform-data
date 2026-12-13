# Tạo và sử dụng MockedStatic

## 1. Bài toán: phụ thuộc được gọi qua static method

Trong mã Java lâu năm, một dịch vụ có thể gọi trực tiếp phương thức `static` để lấy tỷ lệ thuế, cấu hình, thời gian hoặc dữ liệu hệ thống:

~~~java
BigDecimal taxRate = LegacyTaxRates.forRegion("VN");
~~~

Một unit test muốn kiểm tra cách dịch vụ tính hóa đơn, chứ không muốn phụ thuộc vào bảng thuế hiện tại. Nhưng vì `LegacyTaxRates.forRegion` là phương thức static, ta không thể truyền một Mockito mock vào lời gọi ấy qua constructor nếu chưa thay đổi mã nguồn.

Mockito hỗ trợ `MockedStatic<T>`:

~~~java
try (MockedStatic<LegacyTaxRates> rates =
             Mockito.mockStatic(LegacyTaxRates.class)) {

    rates.when(() -> LegacyTaxRates.forRegion("VN"))
            .thenReturn(new BigDecimal("0.08"));

    // Chạy service thật, sau đó assert và verify.
}
~~~

Khi rời khối `try-with-resources`, Mockito đóng static mock. **Đóng scope đúng cách** quan trọng không kém việc tạo stubbing: không để một test làm thay đổi cách method static hoạt động trong test sau.

Bài nằm trong chương **Static và khởi tạo** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, nơi thực hành dùng test double và Mockito để cô lập phụ thuộc trong unit test Java: stubbing, argument matcher, verify, ArgumentCaptor, phân biệt mock, stub, fake, spy và kiểm thử tương tác vừa đủ. Trọng tâm duy nhất ở đây là **tạo và sử dụng `MockedStatic`**, hiểu phạm vi của nó và lựa chọn thay thế phù hợp.

Mục tiêu sau bài:

1. Dùng `Mockito.mockStatic(SomeClass.class)` và `MockedStatic<T>`.
2. Stub phương thức static bằng `when(() -> Class.method(...)).thenReturn(...)` và `thenThrow(...)`.
3. Verify lời gọi static, số lần gọi và tình huống không có tương tác.
4. Hiểu giá trị mặc định của lời gọi static chưa stub.
5. Kiểm soát thời gian sống bằng `try-with-resources`, tránh rò rỉ scope.
6. Nhận diện giới hạn theo thread và rủi ro của static initializer.
7. Phân biệt `MockedStatic` với mock instance, spy, fake và `MockedConstruction`.
8. Biết khi nào nên refactor sang dependency injection.

## 2. Phân biệt mock của instance và static mock

Mockito mock truyền thống áp dụng cho một **đối tượng**:

~~~java
TaxRateProvider provider = Mockito.mock(TaxRateProvider.class);

when(provider.forRegion("VN"))
        .thenReturn(new BigDecimal("0.08"));

InvoiceService service = new InvoiceService(provider);
~~~

Nếu production vẫn gọi trực tiếp:

~~~java
LegacyTaxRates.forRegion("VN");
~~~

thì `provider` ở trên không liên quan gì đến lời gọi đó. Static method thuộc class; một mock interface khác không tự chặn được code đã gọi class trực tiếp.

`MockedStatic<LegacyTaxRates>` là một **controller** giúp Mockito thay cách xử lý lời gọi static của class được chọn trong phạm vi đăng ký. Nó không phải một instance của `LegacyTaxRates` và không được truyền vào SUT thay cho class.

| Kỹ thuật | Thay cái gì? | Khi nào phù hợp? |
| --- | --- | --- |
| `@Mock TaxRateProvider` | Lời gọi trên instance được inject | Thiết kế có dependency injection |
| `MockedStatic<LegacyTaxRates>` | Lời gọi static của class trong scope | Mã legacy gọi trực tiếp static |
| `spy(existingObject)` | Một số method instance, các method khác có thể chạy thật | Partial mock có chủ đích |
| Fake in-memory | Implementation giản lược có dữ liệu riêng | Trạng thái test đơn giản |
| `MockedConstruction<Client>` | Những lần tạo `new Client(...)` thuộc phạm vi mock construction | Mã legacy tự khởi tạo object |

**Lựa chọn mặc định cho code mới:** dependency injection + mock interface. Static mocking hữu ích khi cần kiểm thử mã legacy chưa thể refactor, nhưng làm test biết rõ tên và cách gọi static method trong implementation.

## 3. Cú pháp cốt lõi của MockedStatic

Các import:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.times;

import java.math.BigDecimal;
import org.mockito.MockedStatic;
~~~

Mẫu sử dụng:

~~~java
try (MockedStatic<LegacyTaxRates> rates =
             mockStatic(LegacyTaxRates.class)) {

    rates.when(() -> LegacyTaxRates.forRegion("VN"))
            .thenReturn(new BigDecimal("0.08"));

    BigDecimal actual = LegacyTaxRates.forRegion("VN");

    assertEquals(new BigDecimal("0.08"), actual);

    rates.verify(
            () -> LegacyTaxRates.forRegion("VN"),
            times(1));
}
~~~

Các thành phần:

| Cú pháp | Ý nghĩa |
| --- | --- |
| `mockStatic(LegacyTaxRates.class)` | Tạo và kích hoạt static mock cho class |
| `MockedStatic<LegacyTaxRates> rates` | Controller để stub, verify, close |
| `rates.when(() -> LegacyTaxRates.forRegion("VN"))` | Mô tả một lời gọi static cần stub |
| `thenReturn(rate)` | Phản hồi khi lời gọi phù hợp xảy ra |
| `thenThrow(error)` | Mô phỏng ngoại lệ |
| `rates.verify(() -> ..., times(1))` | Xác minh số lời gọi static phù hợp |
| `rates.verifyNoInteractions()` | Yêu cầu không có tương tác static |
| `rates.close()` | Kết thúc phạm vi static mocking |
| `try (MockedStatic<T> ... )` | Tự động close ngay cả khi có lỗi |

### 3.1. Vì sao truyền lambda vào when?

Với mock của instance, ta dùng:

~~~java
when(provider.forRegion("VN")).thenReturn(rate);
~~~

Với static:

~~~java
rates.when(() -> LegacyTaxRates.forRegion("VN"))
        .thenReturn(rate);
~~~

API `MockedStatic.when` nhận lambda mô tả invocation. Không thay thế bằng `Mockito.when(LegacyTaxRates.forRegion("VN"))`: điều đó không thể hiện đúng cơ chế stubbing của static controller, và nếu không có scope static mock nó còn có thể gọi method thật ngay.

### 3.2. Khi nào một method thực sự bị stub?

Chỉ khi lời gọi phù hợp với cả **method** và **đối số** đã khai báo. Ví dụ:

~~~java
rates.when(() -> LegacyTaxRates.forRegion("VN"))
        .thenReturn(new BigDecimal("0.08"));
~~~

không tự động làm `forRegion("SG")` trả 0.08. Nếu SG không có stub, Mockito dùng default answer cho lời gọi đó trong static mock.

## 4. Vòng đời: luôn dùng try-with-resources

`MockedStatic` là một **static mock có phạm vi gắn với thread tạo ra nó**. Mục đích là kiểm soát một đoạn test, không thay đổi hành vi toàn hệ thống vĩnh viễn.

~~~mermaid
sequenceDiagram
    participant Test as Test trên thread A
    participant Scope as MockedStatic
    participant Service as InvoiceService
    participant Static as LegacyTaxRates

    Test->>Scope: mockStatic(LegacyTaxRates.class)
    Test->>Scope: when(forRegion("VN")).thenReturn(0.08)
    Test->>Service: issue(...)
    Service->>Static: forRegion("VN")
    Static-->>Service: 0.08 đã stub
    Service-->>Test: Invoice
    Test->>Scope: verify(forRegion("VN"))
    Test->>Scope: close() khi thoát try
    Test->>Static: forRegion("VN") ngoài scope
    Static-->>Test: Hành vi thật
~~~

Nên viết:

~~~java
@Test
void taxCalculation() {
    try (MockedStatic<LegacyTaxRates> rates =
                 mockStatic(LegacyTaxRates.class)) {
        // Arrange: stub.
        // Act: gọi SUT thật.
        // Assert: assert kết quả và verify.
    } // Java tự gọi rates.close().
}
~~~

Nếu assertion thất bại hoặc code ném lỗi bất ngờ, `try-with-resources` vẫn đóng controller trong quá trình thoát scope. Đây là lợi ích quan trọng so với tự mở static mock rồi quên close.

### 4.1. Khi scope đã đóng

Static method quay về cách chạy thật trên thread đó. Controller đã đóng không còn được dùng để tạo stubbing hoặc verification như lúc còn mở.

Đừng giữ `MockedStatic` trong một field `static` hoặc chia sẻ qua các test. Các test có thể chạy lại theo thứ tự khác hoặc dùng lại thread cũ; scope tồn đọng khiến kết quả khó tái lập.

### 4.2. Tránh mở trùng cùng class trên cùng thread

Trong khi một `MockedStatic<LegacyTaxRates>` còn hoạt động trên thread hiện tại, mở static mock thứ hai cho **cùng class** có thể khiến Mockito từ chối vì static mock đã được đăng ký.

~~~java
try (MockedStatic<LegacyTaxRates> first =
             mockStatic(LegacyTaxRates.class)) {
    // Không mở mockStatic(LegacyTaxRates.class) một lần nữa
    // trên cùng thread khi first chưa được đóng.
}
~~~

Nếu cần hai phản hồi khác nhau, hãy định nghĩa chúng trong cùng scope hoặc chia test thành các phương thức độc lập.

## 5. Chuẩn bị Java 17, Gradle và Mockito

Ví dụ dùng Java 17, JUnit Jupiter và Mockito 5 với inline mock maker ở môi trường JVM được hỗ trợ. `build.gradle` (Groovy DSL):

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

Đây là **bộ phiên bản minh họa**, không khẳng định các phiên bản mới nhất. Trong Mockito 5, inline mock maker là lựa chọn mặc định trên JVM thông thường; static mocking vẫn phụ thuộc khả năng instrumentation của runtime. Cấu hình mock maker cũ, một số máy ảo hạn chế instrumentation hoặc Android có thể không hỗ trợ static mocking theo cách tương tự.

Cấu trúc ví dụ:

~~~text
src/
├── main/java/com/example/billing/
│   └── InvoiceService.java
└── test/java/com/example/billing/
    └── InvoiceServiceTest.java
~~~

Chạy lớp test từ project root:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.billing.InvoiceServiceTest"
~~~

~~~bash
# macOS/Linux
./gradlew test --tests 'com.example.billing.InvoiceServiceTest'
~~~

## 6. Ví dụ production: tính hóa đơn qua static tax table

Một dịch vụ tạo hóa đơn sử dụng bảng thuế legacy để tra tỷ lệ theo vùng. Service còn yêu cầu repository lưu dữ liệu. Khi test service, ta muốn:

- Dùng rate được kiểm soát bằng static mock.
- Kiểm tra tax và total dựa trên rate đó.
- Không lưu hóa đơn nếu đầu vào sai hoặc tra rate ném lỗi.
- Không khởi chạy database, mạng hay hệ thống cấu hình thực.

~~~mermaid
flowchart TD
    A["InvoiceService.issue"] --> B{"Đầu vào hợp lệ?"}
    B -- "Không" --> C["IllegalArgumentException"]
    B -- "Có" --> D["LegacyTaxRates.forRegion — static"]
    D --> E{"Tra tỷ lệ thành công?"}
    E -- "Có" --> F["Tính tax và total"]
    F --> G["InvoiceRepository.save"]
    G --> H["Trả Invoice"]
    E -- "Ném lỗi" --> I["Truyền lỗi, không lưu"]
~~~

Tệp `src/main/java/com/example/billing/InvoiceService.java`:

~~~java
package com.example.billing;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public final class InvoiceService {
    private final InvoiceRepository repository;

    public InvoiceService(InvoiceRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public Invoice issue(
            String invoiceId, String region, BigDecimal subtotal) {

        if (invoiceId == null || invoiceId.isBlank()
                || region == null || region.isBlank()
                || subtotal == null || subtotal.signum() <= 0) {
            throw new IllegalArgumentException("Invalid invoice request");
        }

        BigDecimal rate = Objects.requireNonNull(
                LegacyTaxRates.forRegion(region),
                "Tax rate is required");

        BigDecimal tax = subtotal.multiply(rate)
                .setScale(2, RoundingMode.HALF_UP);

        BigDecimal total = subtotal.add(tax)
                .setScale(2, RoundingMode.HALF_UP);

        Invoice invoice = new Invoice(
                invoiceId, region, subtotal, tax, total);

        repository.save(invoice);
        return invoice;
    }
}

record Invoice(
        String invoiceId,
        String region,
        BigDecimal subtotal,
        BigDecimal tax,
        BigDecimal total) {}

interface InvoiceRepository {
    void save(Invoice invoice);
}

final class LegacyTaxRates {
    private LegacyTaxRates() {}

    static BigDecimal forRegion(String region) {
        return switch (region) {
            case "VN" -> new BigDecimal("0.08");
            case "SG" -> new BigDecimal("0.09");
            default -> BigDecimal.ZERO;
        };
    }
}
~~~

`InvoiceService` là **SUT thật**. `InvoiceRepository` sẽ là Mockito mock thông thường; `LegacyTaxRates` được kiểm soát bằng `MockedStatic`. Bảng thuế thực trong ví dụ chỉ chứa hằng số để dễ quan sát hành vi scope; một class legacy thực tế có thể làm I/O, và static mocking không tự kiểm soát mọi bước khởi tạo của class đó.

## 7. Các bài test JUnit Jupiter đầy đủ

Tệp `src/test/java/com/example/billing/InvoiceServiceTest.java`:

~~~java
package com.example.billing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.MockedStatic;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class InvoiceServiceTest {
    @Mock InvoiceRepository repository;

    @Test
    void appliesStubbedStaticRateAndSavesInvoice() {
        InvoiceService service = new InvoiceService(repository);
        BigDecimal subtotal = new BigDecimal("100.00");

        try (MockedStatic<LegacyTaxRates> rates =
                     mockStatic(LegacyTaxRates.class)) {

            rates.when(() -> LegacyTaxRates.forRegion("VN"))
                    .thenReturn(new BigDecimal("0.08"));

            Invoice actual =
                    service.issue("INV-01", "VN", subtotal);

            Invoice expected = new Invoice(
                    "INV-01",
                    "VN",
                    subtotal,
                    new BigDecimal("8.00"),
                    new BigDecimal("108.00"));

            assertEquals(expected, actual);
            verify(repository).save(expected);

            rates.verify(
                    () -> LegacyTaxRates.forRegion("VN"),
                    times(1));
        }

        // Sau close, code thật lại được sử dụng.
        assertEquals(
                new BigDecimal("0.08"),
                LegacyTaxRates.forRegion("VN"));
    }

    @Test
    void propagatesLookupErrorWithoutSaving() {
        InvoiceService service = new InvoiceService(repository);

        try (MockedStatic<LegacyTaxRates> rates =
                     mockStatic(LegacyTaxRates.class)) {

            rates.when(() -> LegacyTaxRates.forRegion("VN"))
                    .thenThrow(new IllegalStateException(
                            "Tax lookup unavailable"));

            IllegalStateException error = assertThrows(
                    IllegalStateException.class,
                    () -> service.issue(
                            "INV-02", "VN",
                            new BigDecimal("100.00")));

            assertEquals(
                    "Tax lookup unavailable", error.getMessage());

            rates.verify(() -> LegacyTaxRates.forRegion("VN"));
            verifyNoInteractions(repository);
        }
    }

    @Test
    void rejectsInvalidInputBeforeStaticCall() {
        InvoiceService service = new InvoiceService(repository);

        try (MockedStatic<LegacyTaxRates> rates =
                     mockStatic(LegacyTaxRates.class)) {

            assertThrows(
                    IllegalArgumentException.class,
                    () -> service.issue(
                            "INV-03", "VN", BigDecimal.ZERO));

            rates.verifyNoInteractions();
            verifyNoInteractions(repository);
        }
    }

    @Test
    void unstubbedStaticMethodUsesDefaultAnswer() {
        try (MockedStatic<LegacyTaxRates> rates =
                     mockStatic(LegacyTaxRates.class)) {

            // SG chưa được stub: BigDecimal trả về mặc định là null.
            assertNull(LegacyTaxRates.forRegion("SG"));

            rates.verify(
                    () -> LegacyTaxRates.forRegion("SG"),
                    times(1));
        }

        // Ngoài scope, method thật trả 0.09.
        assertEquals(
                new BigDecimal("0.09"),
                LegacyTaxRates.forRegion("SG"));
    }
}
~~~

Các test không phụ thuộc thứ tự chạy và không để lại static controller mở. `MockitoExtension` tạo repository mock riêng cho test, trong khi chính `try-with-resources` xử lý vòng đời static mock.

### 7.1. Vì sao test thành công có giá trị?

Khi static rate được stub là 0.08 và subtotal bằng 100.00:

\[
\text{tax}=100.00 \times 0.08=8.00
\]

\[
\text{total}=100.00+8.00=108.00
\]

Bài test xác minh ba điều:

~~~java
assertEquals(expected, actual);
verify(repository).save(expected);
rates.verify(() -> LegacyTaxRates.forRegion("VN"));
~~~

Thứ nhất, SUT tính ra hóa đơn đúng. Thứ hai, yêu cầu lưu đúng dữ liệu đi qua repository. Thứ ba, static method nhận vùng phù hợp. Với một bài test nghiệp vụ khác, có thể không cần verify static call nếu kết quả và tương tác ở ranh giới đã bảo vệ đủ hợp đồng.

### 7.2. Vì sao test lỗi cần assertThrows trên SUT?

Khi `LegacyTaxRates.forRegion("VN")` ném lỗi, SUT có thể xử lý hoặc truyền lỗi; chính code SUT quyết định. Vì thế:

~~~java
assertThrows(
        IllegalStateException.class,
        () -> service.issue(
                "INV-02", "VN", new BigDecimal("100.00")));
~~~

mới kiểm tra nhánh nghiệp vụ. Chỉ gọi trực tiếp static method rồi assert lỗi sẽ chứng minh cách stub hoạt động, chứ không chứng minh service xử lý đúng.

### 7.3. Kiểm tra nhánh không tương tác

Nếu subtotal không hợp lệ, code phải dừng trước khi gọi cả bảng thuế và repository:

~~~java
rates.verifyNoInteractions();
verifyNoInteractions(repository);
~~~

Không cần khai báo stub cho bảng thuế trong test này. Stub thừa làm test dài thêm và đôi khi bị strict stubbing cảnh báo.

## 8. Lời gọi static chưa stub trả về gì?

Một nhầm lẫn phổ biến là cho rằng mở `MockedStatic` nhưng không stub phương thức cụ thể thì method thật vẫn chạy. Với static mock **mặc định**:

~~~java
try (MockedStatic<LegacyTaxRates> rates =
             mockStatic(LegacyTaxRates.class)) {
    assertNull(LegacyTaxRates.forRegion("SG"));
}
~~~

`forRegion("SG")` trả `null`, chứ không phải 0.09 của implementation thật.

| Kiểu trả về | Phản hồi mặc định thường gặp |
| --- | --- |
| `BigDecimal`, `String` và các reference type thông thường | `null` |
| `int` | `0` |
| `long` | `0L` |
| `boolean` | `false` |
| `void` | Không chạy thân method thật |
| Kiểu có xử lý đặc biệt bởi default answer | Theo cấu hình Mockito của mock |

Không dựa vào các giá trị mặc định này để mô phỏng dữ liệu nghiệp vụ. Nếu service cần một rate cụ thể, hãy stub đúng lời gọi.

### 8.1. Sai vùng nghĩa là stub có thể không khớp

~~~java
rates.when(() -> LegacyTaxRates.forRegion("VN"))
        .thenReturn(new BigDecimal("0.08"));

service.issue("INV-10", "SG", new BigDecimal("100.00"));
~~~

Với scope trên, lời gọi SG chưa stub trả `null`; vì SUT dùng `Objects.requireNonNull`, nó sẽ ném `NullPointerException`. Đó có thể là lỗi cấu hình test, hoặc dấu hiệu SUT truyền sai region. Hãy điều tra nguyên nhân thay vì thay ngay bằng matcher rộng để test xanh.

### 8.2. Default answer không phải bằng chứng cách ly mọi side effect

Dù một method chưa stub không chạy thân method thật trong default static mock, **static initializer**, constructor ở nơi khác, hoặc công việc từ thread khác vẫn có thể chạm I/O. Cần thiết kế và kiểm soát ranh giới, không dựa vào một công cụ làm hàng rào toàn diện.

## 9. Argument matcher trong static stubbing và verify

Matcher của Mockito cũng dùng được trong lambda mô tả static method:

~~~java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;

try (MockedStatic<LegacyTaxRates> rates =
             mockStatic(LegacyTaxRates.class)) {

    rates.when(() -> LegacyTaxRates.forRegion(anyString()))
            .thenReturn(new BigDecimal("0.08"));

    service.issue("INV-11", "VN", new BigDecimal("100.00"));

    rates.verify(() -> LegacyTaxRates.forRegion(eq("VN")));
}
~~~

`anyString()` khớp String **không null**. Nếu null hợp lệ theo API, hãy cân nhắc `isNull()` hoặc `nullable(String.class)`, nhưng trong SUT của bài, null đã bị validation từ chối.

Với static method nhiều tham số:

~~~java
final class StaticCatalog {
    static String lookup(String region, int year) {
        return region + "-" + year;
    }
}
~~~

cú pháp đúng là dùng matcher cho **mọi** tham số khi đã dùng matcher cho một tham số:

~~~java
try (MockedStatic<StaticCatalog> catalog =
             mockStatic(StaticCatalog.class)) {

    catalog.when(() -> StaticCatalog.lookup(
            eq("VN"),
            org.mockito.ArgumentMatchers.anyInt()))
            .thenReturn("configured");

    assertEquals("configured", StaticCatalog.lookup("VN", 2026));
}
~~~

Trộn giá trị thô với matcher như `lookup("VN", anyInt())` trong cùng invocation là sai quy tắc Mockito và có thể gây `InvalidUseOfMatchersException`.

Matcher càng rộng, càng dễ bỏ sót lỗi sai đối số. Nếu region và year thuộc hợp đồng, verify bằng giá trị chính xác.

## 10. Verification cho static method

Static controller có API verification riêng. Đừng dùng `Mockito.verify` trên một instance không liên quan rồi nghĩ rằng đã kiểm chứng lời gọi static.

### 10.1. Mặc định một lần

~~~java
rates.verify(() -> LegacyTaxRates.forRegion("VN"));
~~~

Tương đương `times(1)`. Nó xác minh có **đúng một** static invocation khớp trong scope.

### 10.2. Chính xác n lần

~~~java
rates.verify(
        () -> LegacyTaxRates.forRegion("VN"),
        times(2));
~~~

Chỉ cần kiểm tra chính xác hai lần khi số lần tra bảng thuế là một phần yêu cầu. Nếu implementation có caching hợp lệ, một test buộc số lần gọi không cần thiết có thể dễ vỡ.

### 10.3. Không được gọi với đối số cụ thể

~~~java
rates.verify(
        () -> LegacyTaxRates.forRegion("SG"),
        org.mockito.Mockito.never());
~~~

Câu này **không cấm** lời gọi tới VN; nó chỉ cấm SG. Dùng matcher rộng nếu cần cấm method với mọi đối số.

### 10.4. Không có tương tác nào

~~~java
rates.verifyNoInteractions();
~~~

Phù hợp khi validation phải dừng SUT trước khi phụ thuộc static được gọi.

### 10.5. Không còn tương tác bổ sung

~~~java
rates.verify(() -> LegacyTaxRates.forRegion("VN"));
rates.verifyNoMoreInteractions();
~~~

Chỉ dùng nếu việc **không có lời gọi khác** thuộc hợp đồng. Thêm `verifyNoMoreInteractions` đại trà dễ làm test mong manh khi refactor hợp lệ.

### 10.6. Sau khi close không dùng controller để verify

Một khi `rates.close()` đã được gọi, không coi controller đó là công cụ kiểm tra còn hiệu lực. Hãy thực hiện verification trong cùng khối `try` nơi mock được tạo.

## 11. Stub ngoại lệ và method static void

Để mô phỏng lỗi:

~~~java
try (MockedStatic<LegacyTaxRates> rates =
             mockStatic(LegacyTaxRates.class)) {

    rates.when(() -> LegacyTaxRates.forRegion("VN"))
            .thenThrow(new IllegalStateException("Rate unavailable"));

    assertThrows(
            IllegalStateException.class,
            () -> LegacyTaxRates.forRegion("VN"));
}
~~~

Với method static trả `void`, `MockedStatic.when` vẫn có thể nhận một lambda mô tả invocation, và `thenThrow` có thể được dùng:

~~~java
final class LegacyAudit {
    private LegacyAudit() {}

    static void write(String event) {
        // Implementation thật có thể ghi file.
    }
}
~~~

~~~java
try (MockedStatic<LegacyAudit> audit =
             mockStatic(LegacyAudit.class)) {

    audit.when(() -> LegacyAudit.write("ORDER_CREATED"))
            .thenThrow(new IllegalStateException("Audit unavailable"));

    assertThrows(
            IllegalStateException.class,
            () -> LegacyAudit.write("ORDER_CREATED"));

    audit.verify(() -> LegacyAudit.write("ORDER_CREATED"));
}
~~~

Khác với `Mockito.when(mock.voidMethod())` không thể biên dịch, `MockedStatic.when` làm việc với **lambda mô tả lời gọi**, nên có thể dùng cho static `void`.

Lưu ý: default mock của static `void` không chạy thân method thật. Nhưng nếu đã cấu hình gọi real methods, hoặc side effect xảy ra trong static initializer, cần đánh giá rủi ro như mục sau.

## 12. Static initializer và rủi ro I/O

`mockStatic` **không** phải công cụ ngăn mọi tác dụng phụ liên quan class. JVM có thể khởi tạo class trước khi static mock được mở; cơ chế instrumentation cũng có thể cần bảo đảm class đã được khởi tạo.

Ví dụ minh họa một thiết kế nguy hiểm:

~~~java
final class LegacyConfiguration {
    static final String ENDPOINT = loadEndpointFromFile();

    static String resolveEndpoint() {
        return ENDPOINT;
    }

    private static String loadEndpointFromFile() {
        // Có thể truy cập filesystem trong quá trình khởi tạo class.
        throw new UnsupportedOperationException("Example only");
    }
}
~~~

Không nên kỳ vọng:

~~~java
try (MockedStatic<LegacyConfiguration> config =
             mockStatic(LegacyConfiguration.class)) {
    // Scope này không đảm bảo chặn static initializer.
}
~~~

sẽ ngăn được mã khởi tạo của class. Nếu initializer thật mở kết nối, đọc file, hoặc cập nhật global state, tác dụng phụ có thể đã xảy ra **trước khi** Mockito nhận quyền điều khiển các static invocation.

### 12.1. Không thể dùng reset để hoàn tác dữ liệu đã ghi

`MockedStatic.reset()` có liên quan tới cấu hình/hành vi mocking, không phải một transaction rollback. `clearInvocations()` dọn lịch sử tương tác chứ không đảo ngược HTTP request, dữ liệu DB hoặc tệp đã bị thay đổi. `close()` kết thúc static mocking, cũng không hoàn tác I/O trước đó.

### 12.2. Tránh mock các class lõi của JVM

Một số class liên quan trực tiếp tới class loading, threading hoặc chính cơ chế Mockito có thể bị hạn chế hoặc không an toàn để mock static. Đặc biệt, không cố dùng static mock bừa bãi trên `System`, `Thread` hoặc các phương thức nền tảng của JVM.

Ví dụ cần điều khiển thời gian thì dùng `java.time.Clock` được inject thay vì cố mock toàn bộ đồng hồ hệ thống.

## 13. Scope theo thread và các tác vụ bất đồng bộ

Một giới hạn bắt buộc phải hiểu là static mock được đăng ký theo **thread tạo nó**. Vì thế lời gọi static chạy trên thread khác không tự nhận stubbing của JUnit thread.

~~~text
Thread A (JUnit):
  mockStatic(LegacyTaxRates.class)
  forRegion("VN") -> dùng phản hồi stub
  close()

Thread B (executor):
  forRegion("VN") -> không mặc nhiên dùng mock từ A
~~~

Nếu SUT gọi:

~~~java
CompletableFuture.supplyAsync(
        () -> LegacyTaxRates.forRegion("VN"));
~~~

và công việc thực tế chạy ở thread pool khác, static mock mở trên thread test không đủ để điều khiển phản hồi tại đó.

**Không truyền controller `MockedStatic` qua các thread rồi tự dùng `when`, `verify` hoặc `close` từ thread khác.** Công cụ này không được thiết kế để chia sẻ tùy ý xuyên thread.

### 13.1. Cách kiểm thử bất đồng bộ phù hợp hơn

Khi unit test logic bất đồng bộ:

- Inject `TaxRateProvider` để worker thread nhận một mock instance rõ ràng.
- Inject `Executor` điều khiển được trong test nếu logic có thể chạy xác định mà không cần thread ngoài.
- Sử dụng future/completion stage hoặc điểm đồng bộ thực sự để xác minh kết quả.
- Không dùng `Thread.sleep` tùy ý để mong static mock “kịp” áp dụng.

Nếu hệ thống thật dùng nhiều thread, một test có static mock trong thread gọi ban đầu có thể pass hoặc fail sai kỳ vọng. Đó là dấu hiệu cần xem lại ranh giới phụ thuộc thay vì tăng timeout.

## 14. Có nên mở static mock trong @BeforeEach?

Một số dự án mở static mock ở setup:

~~~java
private MockedStatic<LegacyTaxRates> rates;

@BeforeEach
void setUp() {
    rates = mockStatic(LegacyTaxRates.class);
}

@AfterEach
void tearDown() {
    rates.close();
}
~~~

Cách này có thể hoạt động nếu lifecycle được quản lý đúng và mở/đóng trên thread phù hợp. Nhưng nó cũng làm **mọi test** trong lớp nhìn thấy static mock, kể cả test không cần. Khi một test quên cleanup hoặc chạy dưới cấu hình thread khác, lỗi khó chẩn đoán hơn.

Với đa số unit test, cách rõ ràng hơn là:

~~~java
@Test
void testOneScenario() {
    try (MockedStatic<LegacyTaxRates> rates =
                 mockStatic(LegacyTaxRates.class)) {
        // Toàn bộ Arrange-Act-Assert liên quan static nằm ở đây.
    }
}
~~~

### 14.1. Cần phân biệt các phương thức lifecycle

- `@BeforeEach` / `@AfterEach`: dùng cho từng lần chạy test.
- `@BeforeAll` / `@AfterAll`: kéo dài scope qua nhiều test, không khuyến khích cho static mocking.
- `static MockedStatic<?>`: dễ chia sẻ trạng thái và gây rò rỉ giữa các test, nên tránh.

`MockitoExtension` quản lý `@Mock`, `@Captor` và vòng đời Mockito tương ứng nhưng không phải lý do để quên `close()` trên một controller `MockedStatic` mà bạn tự mở.

### 14.2. Vì sao reset không thay close?

`reset()` không phải lệnh giải phóng đăng ký static mock. Muốn trả method static về behavior bình thường khi kết thúc test, cần `close()`. `try-with-resources` giúp thực hiện điều này mà không phải lặp code teardown.

Nếu gặp lỗi “static mocking is already registered in current thread”, hãy tìm một scope cùng class chưa đóng hoặc bị mở trùng trước khi thêm các lệnh reset.

## 15. Default answer CALLS_REAL_METHODS cần thận trọng

Ngoài default answer thông thường, Mockito có tùy chọn gọi method thật:

~~~java
try (MockedStatic<LegacyTaxRates> rates =
             mockStatic(
                     LegacyTaxRates.class,
                     org.mockito.Mockito.CALLS_REAL_METHODS)) {
    // Static call không được stub có thể chạy implementation thật.
}
~~~

Điều này **không phù hợp** khi mục đích của test là ngăn I/O của một static utility legacy. Một static method có thể mở HTTP connection, đọc file hay truy vấn DB.

Cần đặc biệt cẩn thận với lời gọi dùng trong stubbing nếu default answer gọi real methods: khi Mockito thực thi lambda mô tả invocation, phương thức thật có thể bị gọi tùy cách cấu hình. Không nên dùng `CALLS_REAL_METHODS` chỉ để test ít phải stub hơn.

Khi thật sự muốn chạy code thật của một static utility **thuần**, đôi khi tốt nhất là không mở static mock mà gọi method thật trực tiếp.

### 15.1. thenCallRealMethod không phải “an toàn hơn”

`thenCallRealMethod()` cho phép một invocation chạy implementation thật theo chủ đích. Nếu code thật chạm mạng, DB hoặc tệp, test không còn được cô lập cho lời gọi ấy. Hãy đánh giá call path trước khi dùng.

### 15.2. Static method thuần không nhất thiết phải mock

Với các hàm thuần như tính phần trăm hoặc chuẩn hóa văn bản không phụ thuộc môi trường, việc gọi thật trong unit test thường đơn giản và ổn định. Chỉ mock static nếu phản hồi của nó cần được điều khiển để test SUT hoặc có ranh giới phụ thuộc thực sự.

## 16. Thiết kế thay thế: inject interface thay static call

Với code mới hoặc có thể refactor, nên đưa phương thức lấy rate thành một **cổng**:

~~~java
package com.example.billing;

import java.math.BigDecimal;
import java.util.Objects;

interface TaxRateProvider {
    BigDecimal forRegion(String region);
}

final class LegacyTaxRateAdapter implements TaxRateProvider {
    @Override
    public BigDecimal forRegion(String region) {
        return LegacyTaxRates.forRegion(region);
    }
}

final class BillingCalculator {
    private final TaxRateProvider rates;

    BillingCalculator(TaxRateProvider rates) {
        this.rates = Objects.requireNonNull(rates);
    }

    BigDecimal taxFor(String region, BigDecimal subtotal) {
        return subtotal.multiply(rates.forRegion(region));
    }
}
~~~

Unit test chỉ cần mock instance:

~~~java
TaxRateProvider rates = mock(TaxRateProvider.class);

when(rates.forRegion("VN"))
        .thenReturn(new BigDecimal("0.08"));

BillingCalculator calculator = new BillingCalculator(rates);

assertEquals(
        new BigDecimal("8.0000"),
        calculator.taxFor(
                "VN", new BigDecimal("100.00")));

verify(rates).forRegion("VN");
~~~

Phương án này không cần scope static, không lệ thuộc mock maker và dễ đưa mock qua các ranh giới async hơn. `LegacyTaxRateAdapter` được kiểm thử riêng với cách thích hợp cho logic thực của nó.

**Không nhất thiết tạo interface cho mọi static utility.** Ranh giới nên được tách khi có phụ thuộc khó kiểm soát (thời gian, HTTP, DB, tệp, cấu hình), hoặc khi hành vi cần thay trong test. Một phép toán thuần và xác định có thể giữ nguyên static.

## 17. MockedStatic khác MockedConstruction

Hai API hỗ trợ hai loại coupling khác nhau:

~~~java
LegacyTaxRates.forRegion("VN");  // Static method.
new LegacyTaxClient();           // Constructor.
~~~

| API | Đối tượng xử lý | Mẫu |
| --- | --- | --- |
| `MockedStatic<T>` | Những lời gọi static trên `T` | `mockStatic(T.class)` |
| `MockedConstruction<T>` | Việc tạo instance bằng `new T(...)` trong phạm vi nhất định | `mockConstruction(T.class)` |
| `@Mock T` | Một instance mock được inject | `new Service(mock)` |
| `spy(real)` | Object có thể chạy một phần implementation thật | `spy(existing)` |

`mockStatic(LegacyTaxRates.class)` **không tự chặn** `new LegacyTaxClient()`. Nếu SUT vừa gọi static vừa tạo object bên trong, cần phân tích hai ranh giới riêng, hoặc refactor để inject provider và factory.

Bài này tập trung vào `MockedStatic`. Không lạm dụng static mock cho một vấn đề liên quan tới constructor.

## 18. Lỗi thường gặp và phương án xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| “Static mocking is already registered” | Scope cùng class còn mở trong thread hiện tại | Dùng try-with-resources, tránh mở trùng |
| Test sau nhận stub của test trước | Quên close hoặc kéo dài scope qua nhiều test | Mở riêng trong từng test, đóng đúng |
| Static method trả null bất ngờ | Lời gọi không khớp stub và dùng default answer | Kiểm tra đối số/matcher, stub đúng |
| Static mock không tác dụng trong executor | Mock gắn với thread tạo | Inject provider hoặc kiểm soát executor |
| Verify sai mock instance | Dùng `Mockito.verify(instance)` để kiểm tra static call | Dùng `MockedStatic.verify(() -> ...)` |
| `InvalidUseOfMatchersException` | Trộn matcher và đối số thô | Dùng `eq(...)` khi cần |
| `UnnecessaryStubbingException` | Stub không dùng trong kịch bản | Xóa stub thừa, không bật lenient đại trà |
| Mock static không hỗ trợ ở runtime | Mock maker/instrumentation không phù hợp | Kiểm tra cấu hình Mockito/JVM |
| Test lỗi khi mở static mock | Static initializer có side effect hoặc runtime hạn chế | Tách class khởi tạo I/O, không mock class lõi |
| Test vẫn truy cập HTTP/DB/file | I/O xảy ra trước scope hoặc ở thread khác | Inject ranh giới I/O, quản lý lifecycle |
| Reset xong scope vẫn có hiệu lực | `reset()` không phải `close()` | Đóng scope đúng |
| Test vỡ khi refactor nhưng nghiệp vụ đúng | Verify static invocation quá cụ thể | Ưu tiên assertion kết quả và tương tác hợp đồng |

### 18.1. Kiểm tra rò rỉ scope

Khi một bài test chạy riêng pass nhưng chạy cả suite fail, kiểm tra:

1. Có `MockedStatic` nào mở ngoài `try-with-resources` không?
2. Có khai báo controller ở `static` field hay `@BeforeAll` không?
3. Có mở hai controller cùng class trên cùng thread không?
4. Có lời gọi chạy ở thread khác không?
5. Có một static cache hoặc static initializer nào **không thuộc** lịch sử Mockito nhưng vẫn ảnh hưởng test không?

Không sửa vấn đề bằng cách ép JUnit chạy theo một thứ tự cố định hoặc tăng thời gian chờ. Cần xử lý lifecycle và ranh giới phụ thuộc.

### 18.2. Mockito không thay thế kiểm thử tích hợp

Nếu mục tiêu là chứng minh một API thuế, tệp cấu hình hoặc repository thật hoạt động, static mock **không đủ**. Nó chỉ chứng minh SUT xử lý phản hồi được mô phỏng đúng. Cần integration/contract test riêng với hạ tầng có kiểm soát khi muốn kiểm tra behavior của adapter thật.

## 19. Bài tập thực hành

### Bài 1 — Static mock đầu tiên

Mở `MockedStatic<LegacyTaxRates>`, stub `forRegion("VN")` trả 0.12, assert giá trị trong scope. Thoát scope, assert method thật trả 0.08.

### Bài 2 — Tính hóa đơn với rate giả lập

Stub rate 0.10 rồi gọi `InvoiceService.issue("INV-10", "VN", new BigDecimal("100.00"))`. Assert tax 10.00, total 110.00 và verify repository lưu đúng hóa đơn.

### Bài 3 — Lỗi tra cứu rate

Stub static method ném `IllegalStateException`. Gọi SUT bằng `assertThrows` và xác minh repository không được gọi.

### Bài 4 — Validation trước mọi tác động

Gọi SUT với subtotal zero. Dùng `rates.verifyNoInteractions()` và `verifyNoInteractions(repository)` để chứng minh validation dừng sớm.

### Bài 5 — Method chưa stub

Mở static mock và gọi `forRegion("SG")` mà không stub. Dự đoán kết quả trong scope và sau khi close; giải thích default answer.

### Bài 6 — Matcher với static method

Stub `forRegion(anyString())` và verify `forRegion(eq("VN"))`. Sau đó xem liệu matcher rộng có che lỗi truyền nhầm region không.

### Bài 7 — Scope bị đăng ký trùng

Giải thích điều gì xảy ra khi mở thêm `mockStatic(LegacyTaxRates.class)` trong khi scope cùng class vẫn hoạt động trên cùng thread. Viết lại bằng một scope duy nhất.

### Bài 8 — Phân biệt static với construction

Với SUT gọi cả `LegacyTaxRates.forRegion(...)` và `new LegacyTaxClient()`, xác định phần nào phù hợp với `MockedStatic`, phần nào thuộc `MockedConstruction` hoặc dependency injection.

### Bài 9 — Refactor sang provider

Tạo `TaxRateProvider` và adapter tới `LegacyTaxRates`. Viết test mới cho `BillingCalculator` bằng mock interface, rồi so sánh vòng đời và độ bền so với static mock.

### Bài 10 — Giới hạn thread

Giả sử code tra rate trong `CompletableFuture.supplyAsync`. Giải thích vì sao mock static trên JUnit thread không tự áp dụng cho worker thread. Đề xuất cách inject provider/executor và kiểm tra kết quả bất đồng bộ.

## 20. Checklist kết thúc

- [ ] Biết tạo `MockedStatic<T>` bằng `Mockito.mockStatic(T.class)`.
- [ ] Luôn dùng `try-with-resources` để close scope khi kết thúc test.
- [ ] Stub method static bằng `mocked.when(() -> Class.method(...)).thenReturn(...)`.
- [ ] Biết dùng `thenThrow(...)` để mô phỏng lỗi và làm việc với static `void` khi cần.
- [ ] Biết `MockedStatic.verify`, `times`, `never` và `verifyNoInteractions`.
- [ ] Hiểu lời gọi static chưa stub dùng default answer, không nhất thiết chạy method thật.
- [ ] Biết static mock có phạm vi theo thread tạo ra nó.
- [ ] Không mở trùng cùng class khi static mock cũ chưa đóng trên cùng thread.
- [ ] Không dùng `reset` thay `close`; không chia sẻ controller giữa các test.
- [ ] Nhận diện static initializer, cache và rủi ro khi cấu hình `CALLS_REAL_METHODS`.
- [ ] Phân biệt `MockedStatic` với `MockedConstruction`, spy và mock instance.
- [ ] Dùng matcher có chủ đích, tránh che lỗi đối số.
- [ ] Giữ SUT thật, mock ranh giới phụ thuộc, kết hợp assertion kết quả và verification vừa đủ.
- [ ] Biết khi nào nên thay static dependency bằng interface có constructor injection.
- [ ] Không ngộ nhận unit test có static mock là bằng chứng hệ thống mạng/DB thật hoạt động.

**Ghi nhớ:** `MockedStatic` là công cụ có ích cho mã legacy gọi trực tiếp phương thức static. Hãy mở scope ngắn, stub đúng lời gọi, kiểm tra kết quả SUT, rồi đóng chắc chắn. Với code có quyền thiết kế, một phụ thuộc được inject thường tạo unit test độc lập, rõ ràng và bền vững hơn.

