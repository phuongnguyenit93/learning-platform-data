# Khai báo hành vi phụ thuộc bằng `when` và `thenReturn`

## 1. Vấn đề của bài kiểm thử đầu tiên

Hãy hình dung bạn đang kiểm thử một dịch vụ báo giá giỏ hàng bằng Java. Dịch vụ này phải đọc **đơn giá** từ danh mục sản phẩm và **số lượng còn trong kho** từ hệ thống tồn kho. Trong ứng dụng thật, hai nguồn dữ liệu có thể nằm ở cơ sở dữ liệu hoặc dịch vụ HTTP. Nhưng khi viết **unit test** cho phép tính tổng tiền, chúng ta chỉ muốn biết:

- Với đơn giá 120.00 và số lượng đặt mua 2, dịch vụ có tính tổng thành 240.00 không?
- Nếu kho chỉ còn 1 sản phẩm mà người dùng đặt 2, dịch vụ có từ chối báo giá không?
- Nếu đầu vào sai, dịch vụ có dừng trước khi truy cập các phụ thuộc không?

Để kiểm tra những điều này, ta cần **chủ động quy định phản hồi của các phụ thuộc**. Mockito cung cấp cú pháp:

~~~java
when(mock.method(arguments)).thenReturn(expectedValue);
~~~

Đây là **stubbing**: khai báo một phản hồi có thể dự đoán trước cho lời gọi tới *mock*. Nó giúp unit test cô lập hệ thống bên ngoài, đồng thời vẫn chạy **logic thật** của lớp đang kiểm thử (*system under test*, viết tắt **SUT**).

Bài thuộc chương **Bài kiểm thử đầu tiên**, trong module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** về test double và Mockito cho unit test Java. Trọng tâm là hiểu và dùng đúng `when(...).thenReturn(...)`; các phần về argument matcher, `verify` và các loại double được giới thiệu vừa đủ để hiểu vị trí của stubbing trong toàn bộ quy trình.

Sau bài này, bạn có thể:

1. Tạo mock và khai báo phản hồi cho một phương thức có giá trị trả về.
2. Viết test theo mô hình **Arrange – Act – Assert** bằng JUnit 5 và Mockito.
3. Stub đúng tham số, đúng kiểu dữ liệu và đúng nhánh nghiệp vụ.
4. Giải thích hành vi mặc định khi lời gọi mock không khớp stub.
5. Phân biệt việc **cấu hình phản hồi** với việc **xác minh kết quả hoặc tương tác**.
6. Tránh stubbing thừa, matcher quá rộng và test vô tình pass vì giá trị mặc định của mock.

## 2. `when(...).thenReturn(...)` thực sự làm gì?

Xét phụ thuộc `PriceCatalog` có phương thức trả đơn giá sản phẩm:

~~~java
interface PriceCatalog {
    BigDecimal unitPrice(String sku);
}
~~~

Trong một unit test, ta có thể tạo mock và định nghĩa phản hồi:

~~~java
PriceCatalog catalog = mock(PriceCatalog.class);

when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

Từ thời điểm cấu hình, lời gọi `catalog.unitPrice("BOOK-01")` trên **mock này** trả về `BigDecimal("120.00")`. Ta không cần cơ sở dữ liệu chứa SKU đó.

~~~mermaid
flowchart LR
    A["Test: when(catalog.unitPrice BOOK-01)"] --> B["Mockito ghi quy tắc: BOOK-01 → 120.00"]
    C["SUT gọi catalog.unitPrice BOOK-01"] --> D["Mockito tìm stub khớp"]
    B --> D
    D --> E["Trả 120.00 cho SUT"]
    E --> F["SUT dùng giá để tính tổng tiền"]
~~~

Cần tách ba khái niệm:

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Mock** | Đối tượng thay thế phụ thuộc thật, do Mockito tạo | `mock(PriceCatalog.class)`, field `@Mock` |
| **Stub / stubbing** | Quy tắc cho biết mock trả gì khi nhận lời gọi phù hợp | `when(catalog.unitPrice("BOOK-01")).thenReturn(price)` |
| **Assertion / verification** | Kiểm tra hành vi thực tế sau khi SUT chạy | `assertEquals(expected, actual)`, `verify(catalog)...` |

Dù ta gọi đối tượng được tạo bằng `mock(...)` là *mock*, việc chỉ dùng nó để cung cấp đơn giá xác định là một **vai trò stub** trong bài kiểm thử. Một test double có thể tham gia nhiều vai trò, nhưng tên API không quyết định mục tiêu của bài test.

### 2.1. Hai vế của câu lệnh

~~~java
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

- **`when(...)`** ghi lại lời gọi trên mock và các tham số cần khớp. Với mock thông thường, đây không phải lời gọi tới API sản phẩm hoặc database thật.
- **`thenReturn(...)`** định nghĩa giá trị mock sẽ trả về khi lời gọi phù hợp xuất hiện.
- Việc khai báo stub **chưa chạy phương thức của SUT**. SUT chỉ chạy khi test chủ động gọi dịch vụ.
- `thenReturn` phải trả giá trị **phù hợp kiểu trả về** của phương thức. Nếu `unitPrice` trả `BigDecimal`, không thể dùng một chuỗi `"120.00"` làm giá trị thay thế.
- Tham số được so khớp theo quy tắc Mockito; khi đưa giá trị cụ thể như `"BOOK-01"`, một SKU khác sẽ không tự động nhận cùng giá.

### 2.2. Khi không có stub khớp

Với mock dùng cấu hình mặc định, Mockito thường trả các **giá trị mặc định** tùy kiểu trả về: `false` cho `boolean`, `0` cho kiểu số nguyên thủy, `null` cho nhiều kiểu tham chiếu như `BigDecimal` và các giá trị rỗng đối với một số kiểu container được hỗ trợ. Đây **không phải hành vi thật** của catalog hoặc inventory.

~~~java
PriceCatalog catalog = mock(PriceCatalog.class);

BigDecimal price = catalog.unitPrice("UNKNOWN");
// Với mock mặc định, giá trị trả về ở đây là null.
~~~

Vì vậy, một mock **không tự biết** giá sản phẩm. Test phải stub phản hồi cho kịch bản muốn kiểm tra. Những giá trị mặc định chỉ là cơ chế Mockito giúp mock có thể nhận lời gọi; không nên dựa vào chúng như dữ liệu nghiệp vụ.

## 3. Chuẩn bị môi trường tối thiểu

Ví dụ dùng **Java 17 trở lên** để sử dụng `record`, **JUnit Jupiter (JUnit 5)** để viết test và **Mockito** để thay các phụ thuộc. Với dự án Gradle dùng Groovy DSL, một cấu hình minh họa là:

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

Các phiên bản trên là **ví dụ cấu hình cố định** để thống nhất việc thực hành, không khẳng định là phiên bản mới nhất. `mockito-junit-jupiter` cung cấp `MockitoExtension` và các thành phần Mockito cần cho test. `useJUnitPlatform()` cho phép Gradle chạy bài test JUnit Jupiter.

Với Gradle Wrapper, chạy toàn bộ test bằng:

~~~text
Windows:  .\gradlew.bat test
Linux/macOS:  ./gradlew test
~~~

Các tệp Java của ví dụ nằm trong:

~~~text
src/
├── main/java/com/example/checkout/CheckoutService.java
└── test/java/com/example/checkout/CheckoutServiceTest.java
~~~

## 4. Mã nghiệp vụ cần kiểm thử

Ta xây dựng một `CheckoutService` nhỏ. Dịch vụ nhận mã sản phẩm và số lượng yêu cầu, hỏi tồn kho rồi lấy đơn giá để tính tổng.

**Quy tắc nghiệp vụ:**

1. SKU không được null/rỗng; số lượng phải lớn hơn 0.
2. Nếu tồn kho nhỏ hơn số lượng yêu cầu thì báo hết hàng; không cần tra giá.
3. Nếu đủ hàng, lấy đơn giá và tính `đơn giá × số lượng`.
4. Trả về báo giá gồm SKU, số lượng, đơn giá và tổng tiền.

Đặt vào **`src/main/java/com/example/checkout/CheckoutService.java`**:

~~~java
package com.example.checkout;

import java.math.BigDecimal;
import java.util.Objects;

public final class CheckoutService {
    private final PriceCatalog catalog;
    private final InventoryGateway inventory;

    public CheckoutService(
            PriceCatalog catalog,
            InventoryGateway inventory) {
        this.catalog = Objects.requireNonNull(catalog);
        this.inventory = Objects.requireNonNull(inventory);
    }

    public CheckoutQuote quote(CheckoutRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid checkout request");
        }

        int available = inventory.availableQuantity(request.sku());
        if (available < request.quantity()) {
            throw new OutOfStockException(request.sku());
        }

        BigDecimal unitPrice = Objects.requireNonNull(
                catalog.unitPrice(request.sku()),
                "Unit price must not be null");

        BigDecimal total = unitPrice.multiply(
                BigDecimal.valueOf(request.quantity()));

        return new CheckoutQuote(
                request.sku(), request.quantity(), unitPrice, total);
    }
}

record CheckoutRequest(String sku, int quantity) {}

record CheckoutQuote(
        String sku,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal total) {}

interface PriceCatalog {
    BigDecimal unitPrice(String sku);
}

interface InventoryGateway {
    int availableQuantity(String sku);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}
~~~

Hai phụ thuộc được truyền qua constructor:

- `InventoryGateway` có thể là adapter tới hệ thống quản lý kho thật, nhưng trong test chỉ cần trả một số nguyên xác định.
- `PriceCatalog` có thể đọc từ DB hoặc API thật, nhưng trong test chỉ cần trả một `BigDecimal` xác định.

`CheckoutService` vẫn chứa **logic thật**: kiểm tra input, so số lượng và tính tổng. Ta không mock `CheckoutService`, bởi đó chính là phần cần kiểm thử.

Ở đây giá `BigDecimal` được giả định hợp lệ và không âm theo hợp đồng `PriceCatalog`; kiểm tra dữ liệu giá bất thường là một yêu cầu riêng cần bổ sung khi thiết kế ứng dụng production.

## 5. Bài kiểm thử đầu tiên: stub hai phụ thuộc, kiểm tra tổng tiền

Đặt vào **`src/test/java/com/example/checkout/CheckoutServiceTest.java`**:

~~~java
package com.example.checkout;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PriceCatalog catalog;
    @Mock InventoryGateway inventory;

    @Test
    void calculatesTotalUsingStubbedPriceAndStock() {
        // Arrange: khai báo hành vi của các phụ thuộc.
        when(inventory.availableQuantity("BOOK-01"))
                .thenReturn(10);

        when(catalog.unitPrice("BOOK-01"))
                .thenReturn(new BigDecimal("120.00"));

        CheckoutService service =
                new CheckoutService(catalog, inventory);

        CheckoutRequest request =
                new CheckoutRequest("BOOK-01", 2);

        // Act: chạy logic thật trong CheckoutService.
        CheckoutQuote result = service.quote(request);

        // Assert: xác minh kết quả nghiệp vụ.
        assertEquals("BOOK-01", result.sku());
        assertEquals(2, result.quantity());
        assertEquals(new BigDecimal("120.00"), result.unitPrice());
        assertEquals(new BigDecimal("240.00"), result.total());
    }

    @Test
    void rejectsOrderWhenStockIsInsufficient() {
        // Chỉ nhánh giữ kho có ý nghĩa với test này.
        when(inventory.availableQuantity("BOOK-01"))
                .thenReturn(1);

        CheckoutService service =
                new CheckoutService(catalog, inventory);

        assertThrows(
                OutOfStockException.class,
                () -> service.quote(new CheckoutRequest("BOOK-01", 2)));

        // Thiếu hàng thì SUT phải dừng trước khi tra giá.
        verifyNoInteractions(catalog);
    }

    @Test
    void rejectsInvalidQuantityWithoutUsingDependencies() {
        // Không cần stub: validation chạy trước khi gọi phụ thuộc.
        CheckoutService service =
                new CheckoutService(catalog, inventory);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.quote(new CheckoutRequest("BOOK-01", 0)));

        verifyNoInteractions(catalog, inventory);
    }
}
~~~

Trong test đầu tiên, hai quy tắc phản hồi là:

~~~java
when(inventory.availableQuantity("BOOK-01")).thenReturn(10);
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

Khi SUT gọi `inventory.availableQuantity("BOOK-01")`, nó nhận số lượng **10**. Vì khách đặt **2** nên test tiếp tục tới `catalog.unitPrice("BOOK-01")`, nhận **120.00** và tự tính **240.00**.

Các annotation đóng vai trò:

| Thành phần | Ý nghĩa |
| --- | --- |
| `@ExtendWith(MockitoExtension.class)` | Kích hoạt Mockito trong vòng đời test JUnit Jupiter |
| `@Mock PriceCatalog catalog` | Yêu cầu Mockito tạo mock cho catalog |
| `@Mock InventoryGateway inventory` | Yêu cầu Mockito tạo mock cho inventory |
| `@Test` | Đánh dấu phương thức được JUnit Jupiter thực thi |
| `when(...).thenReturn(...)` | Khai báo phản hồi cho lời gọi mock cụ thể |
| `assertEquals(...)` | Xác minh kết quả tính toán thực tế |
| `assertThrows(...)` | Xác minh loại ngoại lệ ở nhánh lỗi |
| `verifyNoInteractions(...)` | Xác minh phụ thuộc không bị gọi ở một nhánh mà nghiệp vụ cấm gọi |

Không cần `verify` tất cả lời gọi tới `catalog` và `inventory` trong test tính tổng: giá trị trả về đã phản ánh việc dịch vụ sử dụng dữ liệu được stub. `verifyNoInteractions(catalog)` trong test thiếu hàng có ý nghĩa riêng vì quy tắc nghiệp vụ yêu cầu **dừng trước khi tra giá**.

### 5.1. Tại sao mỗi test chỉ khai báo stub cần thiết?

Trong test **thiếu hàng**, phương thức dừng ngay sau khi kiểm tra `availableQuantity`; nó **không** gọi `unitPrice`. Vì vậy ta không viết:

~~~java
// Không cần thiết trong test thiếu hàng:
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

Khi chạy với `MockitoExtension`, cấu hình strict stubbing thường phát hiện các stub không được sử dụng (ví dụ `UnnecessaryStubbingException`). Thêm stub dư thừa làm người đọc lầm tưởng test cần giá sản phẩm để kiểm tra tình huống hết hàng.

Đối với test **số lượng bằng 0**, mọi phụ thuộc đều không được gọi. Test cũng không cần một dòng `when(...)` nào.

**Nguyên tắc:** chỉ khai báo dữ liệu mà nhánh test dự kiến dùng đến, đặt ngay cạnh hành vi đang kiểm tra.

## 6. Cách Mockito khớp tham số khi trả giá trị

Cùng một mock có thể trả các giá trị khác nhau tùy tham số:

~~~java
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

when(catalog.unitPrice("PEN-02"))
        .thenReturn(new BigDecimal("15.00"));
~~~

Lời gọi `unitPrice("BOOK-01")` nhận **120.00**; lời gọi `unitPrice("PEN-02")` nhận **15.00**. Nếu SUT gọi `unitPrice("BOOK-02")`, không có quy tắc phù hợp nên mock mặc định trả `null` cho kiểu `BigDecimal`.

Cú pháp so khớp với giá trị cụ thể giúp test dễ đọc:

~~~java
when(inventory.availableQuantity("BOOK-01"))
        .thenReturn(10);
~~~

Trong phần lớn bài test nghiệp vụ, **SKU cụ thể** là dữ liệu có ý nghĩa. Dùng một matcher quá rộng có thể khiến lỗi truyền nhầm SKU không bị phát hiện.

### 6.1. Khi nào dùng argument matcher?

Mockito cũng hỗ trợ matcher khi không cần quan tâm đến giá trị cụ thể:

~~~java
import static org.mockito.ArgumentMatchers.anyString;

when(catalog.unitPrice(anyString()))
        .thenReturn(new BigDecimal("120.00"));
~~~

Cấu hình này khớp các chuỗi SKU không null. Nó có thể thích hợp khi **giá trị SKU không thuộc hành vi test đang bảo vệ**; tuy nhiên sẽ ít hữu ích nếu test đang cần phát hiện service truyền sai mã sản phẩm.

Khi một lời gọi có **nhiều tham số**, nếu đã dùng một matcher thì các tham số còn lại của cùng lời gọi cũng phải dùng matcher. Ví dụ, với một interface khác:

~~~java
interface DiscountGateway {
    BigDecimal discountFor(String customerId, String sku);
}

// Đoạn minh họa: discounts là mock của DiscountGateway.
when(discounts.discountFor(
        eq("CUST-01"),
        anyString()))
        .thenReturn(new BigDecimal("10.00"));
~~~

Phải import `eq` và `anyString` từ `org.mockito.ArgumentMatchers`. Trộn `eq("CUST-01")` với `"BOOK-01"` thô trong **cùng lời gọi** là sai quy tắc matcher và có thể gây `InvalidUseOfMatchersException`.

Đừng dùng `any()` cho mọi tham số theo thói quen: khi điều quan trọng của bài test là **đúng SKU, đúng khách hàng hoặc đúng số lượng**, giá trị chính xác thường diễn đạt yêu cầu tốt hơn.

## 7. Trả các giá trị liên tiếp bằng `thenReturn`

Có trường hợp SUT hoặc test gọi **cùng một phương thức mock với cùng tham số nhiều lần**. Mockito cho phép khai báo chuỗi phản hồi:

~~~java
when(inventory.availableQuantity("BOOK-01"))
        .thenReturn(5, 3, 1);
~~~

Ví dụ trong một phương thức test:

~~~java
@Test
void returnsConfiguredValuesOnSuccessiveCalls() {
    when(inventory.availableQuantity("BOOK-01"))
            .thenReturn(5, 3, 1);

    assertEquals(5, inventory.availableQuantity("BOOK-01"));
    assertEquals(3, inventory.availableQuantity("BOOK-01"));
    assertEquals(1, inventory.availableQuantity("BOOK-01"));
    assertEquals(1, inventory.availableQuantity("BOOK-01"));
}
~~~

Các lượt gọi được trả lần lượt **5**, **3**, **1**; sau khi dùng hết các giá trị, Mockito tiếp tục trả **giá trị cuối** cho những lượt gọi tiếp theo với cùng quy tắc.

Cú pháp tương đương với chuỗi:

~~~java
when(inventory.availableQuantity("BOOK-01"))
        .thenReturn(5)
        .thenReturn(3)
        .thenReturn(1);
~~~

Hãy dùng chuỗi giá trị khi **thay đổi qua các lần gọi là một phần tình huống cần kiểm tra**. Tránh dùng nó chỉ để khiến test khớp với số lần gọi nội bộ hiện tại của SUT: refactor hợp lệ thay đổi số lần tra kho có thể làm test lỗi dù nghiệp vụ không thay đổi.

**Phân biệt với “trả theo đối số”:** hai stub cho hai SKU khác nhau mô tả dữ liệu theo *đầu vào*; một stub gồm nhiều giá trị mô tả dữ liệu theo *thứ tự lời gọi*. Đây là hai mục đích khác nhau.

## 8. Những lỗi phổ biến khi học `when` và `thenReturn`

### 8.1. Test vô tình pass do giá trị mặc định

Xem test thiếu hàng **không có** stubbing:

~~~java
// Ví dụ thiếu Arrange:
assertThrows(
        OutOfStockException.class,
        () -> service.quote(new CheckoutRequest("BOOK-01", 2)));
~~~

Với mock mặc định, `inventory.availableQuantity(...)` trả `0` cho kiểu `int`. Test vẫn có thể pass vì `0 < 2`, mặc dù ta chưa mô phỏng tình huống kho **thực sự còn 1 sản phẩm** như yêu cầu.

Sửa bằng cách làm dữ liệu nghiệp vụ rõ ràng:

~~~java
when(inventory.availableQuantity("BOOK-01"))
        .thenReturn(1);
~~~

Lúc đó người đọc biết chính xác vì sao đơn hàng bị từ chối.

### 8.2. Stub sai SKU dẫn tới `null` hoặc lỗi khó hiểu

~~~java
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

// SUT lại gọi catalog.unitPrice("BOOK-02").
~~~

Hai lời gọi không khớp. Giá trả về từ mock có thể là `null`, khiến `Objects.requireNonNull(...)` trong SUT ném `NullPointerException`.

Hãy kiểm tra **dữ liệu đầu vào và tham số thực tế**, trước khi nghi ngờ Mockito hoặc thêm matcher `anyString()`. Nếu SKU là hợp đồng cần bảo vệ, mở rộng matcher chỉ che mất lỗi.

### 8.3. Viết `thenReturn` cho kiểu không tương thích

~~~java
// unitPrice trả BigDecimal, không phải String.
// Sai:
when(catalog.unitPrice("BOOK-01"))
        .thenReturn("120.00");
~~~

Đây là lỗi không tương thích kiểu dữ liệu. Cách đúng:

~~~java
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

Với tiền tệ, ưu tiên `new BigDecimal("120.00")` hoặc `BigDecimal.valueOf(...)` có kiểm soát. Tránh `new BigDecimal(0.1)` vì số dấu phẩy động nhị phân có thể tạo giá trị thập phân ngoài ý muốn.

### 8.4. Dùng `when(...).thenReturn(...)` cho phương thức `void`

Cú pháp này chỉ dùng trực tiếp cho phương thức có giá trị trả về. Nếu một interface có phương thức:

~~~java
interface OrderNotifier {
    void notifyCustomer(String customerId);
}
~~~

Không thể viết `when(notifier.notifyCustomer("CUST-01"))` vì phương thức `void` không tạo biểu thức có giá trị. Một lời gọi `void` trên mock thông thường mặc định không có tác dụng. Nếu cần giả lập ngoại lệ, dùng nhóm API `doThrow(...).when(...)`:

~~~java
doThrow(new IllegalStateException("Notification unavailable"))
        .when(notifier)
        .notifyCustomer("CUST-01");
~~~

Với mock có phương thức `void`, thường nên kiểm tra hành động bằng `verify(notifier).notifyCustomer("CUST-01")` khi đó là hợp đồng cần kiểm thử. Đây là bước **kiểm tra tương tác**, khác với stubbing phản hồi.

### 8.5. Đặt stub trên đối tượng thật hoặc spy mà không hiểu tác động

~~~java
// Sai mục đích: realCatalog là implementation thật.
when(realCatalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

`when(...)` cần một lời gọi hợp lệ trên mock/spy do Mockito quản lý. Không thể kỳ vọng Mockito thay đổi phương thức của một đối tượng Java thông thường theo cách trên.

Ngoài ra, với **spy**, `when(spy.method()).thenReturn(value)` có thể **gọi phương thức thật ngay lúc cấu hình**. Nếu cần stub spy mà không chạy code thật, dùng:

~~~java
doReturn(new BigDecimal("120.00"))
        .when(catalogSpy)
        .unitPrice("BOOK-01");
~~~

Trong bài kiểm thử đầu tiên, hãy ưu tiên mock thông thường cho phụ thuộc bên ngoài để đơn giản hóa mô hình.

### 8.6. Stubbing nhiều hơn nhánh kiểm thử cần dùng

Nếu test chỉ kiểm tra dữ liệu không hợp lệ, SUT sẽ ném `IllegalArgumentException` trước khi gọi inventory hoặc catalog. Thêm `when(...).thenReturn(...)` cho hai phụ thuộc lúc đó không có tác dụng, và có thể gây lỗi **UnnecessaryStubbingException** dưới strict stubbing.

Cách xử lý là **xóa stub không dùng** khỏi test, thay vì bật `lenient()` đại trà. Strict stubbing giúp phát hiện cấu hình test thừa hoặc không khớp.

## 9. Phân biệt stubbing với `verify` và `ArgumentCaptor`

Nhiều người mới học Mockito viết `when(...).thenReturn(...)` rồi tưởng rằng đã kiểm tra thành công. Thực tế, câu lệnh đó **chỉ thiết lập dữ liệu phản hồi**.

| Điều bạn muốn nói trong test | Công cụ phù hợp | Đặt ở pha |
| --- | --- | --- |
| Khi gọi catalog với BOOK-01, trả giá 120.00 | `when(...).thenReturn(...)` | **Arrange** |
| Tổng tiền thực tế phải là 240.00 | `assertEquals(...)` | **Assert** |
| Dịch vụ phải gọi cổng thanh toán với 240.00 | `verify(payments).charge(...)` | **Assert** |
| Muốn xem object nào thực tế được truyền cho repository | `ArgumentCaptor` kèm `verify` | **Assert** |

Ví dụ, trong một dịch vụ có phụ thuộc `PaymentGateway` với phương thức `charge(String, BigDecimal)`, stubbing có thể khai báo phản hồi:

~~~java
when(payments.charge(
        "CUST-01", new BigDecimal("240.00")))
        .thenReturn("PAY-001");
~~~

Nhưng quy tắc này **không khẳng định** SUT đã thực sự gọi cổng thanh toán. Nếu hợp đồng yêu cầu việc thu tiền, sau khi chạy SUT có thể kiểm tra:

~~~java
verify(payments).charge(
        "CUST-01", new BigDecimal("240.00"));
~~~

Nếu SUT tự tạo một `Order` và gửi tới `OrderRepository.save(order)`, `ArgumentCaptor<Order>` giúp bắt lại object đã truyền vào để kiểm tra SKU, số lượng và tổng tiền. Không cần captor trong mọi test: khi các đối số trực tiếp đã đủ rõ, `verify` với giá trị cụ thể thường ngắn gọn hơn.

**Thử nghiệm tư duy:** nếu bạn bỏ hoàn toàn lời gọi `service.quote(...)` khỏi test đầu tiên, các dòng `when(...).thenReturn(...)` vẫn chỉ tạo stubbing, không kiểm tra được phép nhân tiền. Test phải chạy SUT và có assertion hữu ích mới chứng minh được hành vi.

## 10. Chọn phản hồi đủ thực tế nhưng giữ test đơn giản

Stubbing cần giúp test chạy độc lập; nó cũng phải thể hiện một trường hợp nghiệp vụ có ý nghĩa. Hãy giữ ba nguyên tắc:

**Một: diễn tả dữ liệu rõ ràng.** Nếu muốn mô phỏng kho còn 1 sản phẩm, stub trả 1; đừng phụ thuộc vào giá trị `0` mặc định của mock.

**Hai: giữ SUT thật.** Ta mock `PriceCatalog` và `InventoryGateway`, không mock `CheckoutService`. Việc test trả ra đúng số đã ghi sẵn trong mock của chính SUT không chứng minh được phép nhân trong service.

**Ba: chỉ xác minh những gì cần cho hợp đồng.** Một bài test tính tổng thường đủ với assertion tổng tiền và dữ liệu đầu ra. Một bài test dừng trước khi tra giá có thể cần `verifyNoInteractions(catalog)`. Tránh bắt buộc mọi lời gọi nội bộ xảy ra theo thứ tự cố định nếu thứ tự đó không phải yêu cầu nghiệp vụ.

Khi phụ thuộc chỉ tính toán thuần, không có I/O, không có trạng thái dùng chung và kết quả xác định, hãy cân nhắc dùng implementation thật thay vì mock. `when` và `thenReturn` hữu ích nhất khi cần điều khiển phản hồi của ranh giới bên ngoài hoặc các nguồn dữ liệu không xác định.

## 11. Bài tập thực hành

### Bài 1: Đổi dữ liệu và dự đoán kết quả

Trong test thành công, sửa stubbing:

~~~java
when(inventory.availableQuantity("BOOK-01")).thenReturn(8);
when(catalog.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("39.90"));
~~~

Đặt mua 3 sản phẩm. Trước khi chạy test, dự đoán tổng tiền, sau đó sửa assertion thành `119.70`. Giải thích vì sao test không cần biết catalog thật lưu dữ liệu ở đâu.

### Bài 2: Hai SKU khác nhau

Thêm stub cho SKU `PEN-02` có giá `15.00` và tồn kho `20`. Gọi `service.quote(new CheckoutRequest("PEN-02", 4))` và kiểm tra tổng `60.00`. Hãy đặt các stub ngay trong test này. Kiểm tra rằng stub của `BOOK-01` không tự áp dụng cho `PEN-02`.

### Bài 3: Nhánh hết hàng

Stub tồn kho `1` và đặt mua `2`. Kiểm tra `OutOfStockException` và catalog không có tương tác. Giải thích vì sao **không** thêm stub cho đơn giá ở trường hợp này.

### Bài 4: Nhánh đầu vào sai

Truyền quantity bằng `0`. Không khai báo bất kỳ stub nào; kiểm tra ngoại lệ `IllegalArgumentException` và `verifyNoInteractions(catalog, inventory)`. Giải thích vì sao validation phải dừng sớm.

### Bài 5: Phản hồi liên tiếp

Viết một test nhỏ cho `inventory.availableQuantity("BOOK-01")` với `thenReturn(5, 3, 1)`. Gọi bốn lần và dự đoán từng kết quả. Giải thích khi nào sử dụng stubbing tuần tự sẽ khiến test dễ vỡ khi refactor.

### Bài 6: Thử sửa sai matcher

Cố tình stub giá cho `"BOOK-02"` nhưng yêu cầu báo giá cho `"BOOK-01"`. Quan sát lỗi ở SUT. Sửa bằng cách dùng đúng SKU và giữ assertion nghiệp vụ. Chỉ thử `anyString()` khi muốn quan sát sự khác biệt giữa stub cụ thể và stub tổng quát.

## 12. Checklist hoàn thành bài học

- [ ] Hiểu `when(mock.method(args)).thenReturn(value)` là **stubbing**.
- [ ] Đã tạo mock bằng `@Mock` và kích hoạt `MockitoExtension`.
- [ ] Đã để test **thực thi CheckoutService thật**.
- [ ] Đã stub đủ tồn kho và đơn giá cho nhánh thành công.
- [ ] Đã viết assertion cho tổng tiền, không chỉ khai báo stubbing.
- [ ] Đã kiểm tra nhánh lỗi và bỏ các stub không được dùng.
- [ ] Hiểu mock trả giá trị mặc định khi không có stub khớp, và vì sao điều đó có thể che lỗi.
- [ ] Phân biệt stub theo **tham số** với stub theo **thứ tự lời gọi**.
- [ ] Biết khi nào cần matcher, `verify` hoặc `ArgumentCaptor` thay vì thêm stubbing.

`when(...).thenReturn(...)` là một thao tác nhỏ nhưng quyết định chất lượng của nhiều unit test Mockito. Khi đầu vào được kiểm soát và SUT vẫn thực hiện logic thật, assertion mới có thể chứng minh phép tính hoặc quy tắc nghiệp vụ đúng; các test double chỉ đóng vai trò cung cấp bối cảnh xác định cho việc kiểm tra đó.

