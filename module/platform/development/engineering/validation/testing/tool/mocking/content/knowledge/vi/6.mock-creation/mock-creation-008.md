# Tiêm mock qua tham số test khi dùng MockitoExtension

## 1. Vì sao cần tiêm mock qua tham số?

Khi kiểm thử một dịch vụ Java, ta thường cần thay các phụ thuộc như repository, cổng thanh toán hoặc hệ thống tồn kho bằng **test double**. Mockito cho phép tạo mock bằng `Mockito.mock(...)` hoặc khai báo field `@Mock`. Một cách khác rất hữu ích với **JUnit Jupiter (JUnit 5)** là khai báo `@Mock` ngay trên **tham số của phương thức test**:

~~~java
@ExtendWith(MockitoExtension.class)
class OrderServiceTest {
    @Test
    void placesOrder(@Mock PaymentGateway payments) {
        // MockitoExtension cung cấp mock của PaymentGateway tại đây.
    }
}
~~~

Trong ví dụ trên, JUnit Jupiter gọi phương thức test, còn `MockitoExtension` nhận trách nhiệm cung cấp đối tượng `payments` thông qua cơ chế **ParameterResolver**. Người viết test không cần tự gọi `mock(PaymentGateway.class)` cho tham số đó.

Bài thuộc chương **Khởi tạo mock** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, nơi thực hành phân biệt mock, stub, fake, spy và dùng Mockito để cô lập phụ thuộc trong unit test Java. Trọng tâm ở đây là **khởi tạo và truyền mock vào test method**, đặc biệt là mối quan hệ giữa `@Mock` parameter, `MockitoExtension`, lifecycle của JUnit và việc truyền mock vào **system under test (SUT)**.

Sau bài học, bạn có thể:

1. Cấu hình JUnit Jupiter và Mockito cho cơ chế tiêm mock qua tham số.
2. Khai báo `@Mock` trên tham số `@Test` và `@BeforeEach`.
3. Hiểu mock được truyền vào **phương thức test** khác với cách truyền mock vào constructor của SUT.
4. Viết stubbing, assertion và verify nhất quán trên **đúng đối tượng mock**.
5. Tránh nhầm các mock cùng kiểu nhưng được cấp ở những phương thức khác nhau.
6. Chọn giữa field `@Mock`, tham số `@Mock` và `mock(...)` theo nhu cầu thật của test.

## 2. Cơ chế hoạt động: JUnit Jupiter và MockitoExtension

JUnit Jupiter cho phép một **extension** cung cấp giá trị cho tham số của test và lifecycle method. `MockitoExtension` tích hợp Mockito với JUnit Jupiter: nó hỗ trợ tạo mock cho các field và tham số được khai báo `@Mock`, đồng thời quản lý vòng đời và kiểm tra việc sử dụng stubbing.

~~~mermaid
sequenceDiagram
    participant JUnit as JUnit Jupiter
    participant Ext as MockitoExtension
    participant Test as Phương thức @Test
    participant SUT as OrderService

    JUnit->>Ext: Resolve tham số có @Mock
    Ext-->>JUnit: InventoryPort, PriceCatalog, PaymentGateway mock
    JUnit->>Test: Gọi test với các mock được cung cấp
    Test->>Test: when(...).thenReturn(...)
    Test->>SUT: new OrderService(các mock)
    Test->>SUT: place(request)
    SUT-->>Test: OrderReceipt hoặc ngoại lệ
    Test->>Test: assertEquals / assertThrows / verify
    Ext-->>JUnit: Kiểm tra stubbing sau test
~~~

Ví dụ khai báo:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ExampleTest {
    @Test
    void example(@Mock PriceCatalog catalog) {
        // catalog là mock do extension cung cấp.
    }
}
~~~

Các điểm cần ghi nhớ:

- `@ExtendWith(MockitoExtension.class)` đăng ký extension cho test class.
- `@Mock` trên **tham số** đánh dấu đối số mà extension cần tạo mock.
- JUnit gọi resolver để lấy giá trị trước khi thực thi phương thức; bạn không truyền đối số thủ công.
- Việc đặt cùng tên biến như một field **không làm các mock trở thành cùng một instance**.
- Mockito chỉ thay hành vi của **phụ thuộc được mock**. SUT do test khởi tạo vẫn chạy code thật của nó.
- Tham số thiếu `@Mock` không tự được Mockito cấp phát chỉ vì nó có kiểu interface; nếu không extension nào giải quyết được, JUnit có thể báo `ParameterResolutionException`.

**Phân biệt hai tầng tiêm phụ thuộc:**

1. **JUnit → phương thức test:** `MockitoExtension` tạo và cấp mock cho tham số `@Mock`.
2. **Phương thức test → SUT:** chính test dùng mock nhận được để gọi constructor hoặc setter của lớp đang kiểm thử.

Hai hành động này không tự thay thế nhau. `@Mock` trên tham số `@Test` **không** khiến một `OrderService` đã được tạo sẵn tự đổi phụ thuộc.

## 3. Chuẩn bị JUnit 5 và Mockito

Dùng **Java 17 trở lên**, JUnit Jupiter và Mockito có module tích hợp JUnit Jupiter. Với Gradle Groovy DSL, ví dụ cấu hình như sau:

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

Các phiên bản ghi ở đây là **bộ phiên bản ví dụ được cố định cho thực hành**, không phải khẳng định về phiên bản mới nhất. `mockito-junit-jupiter` cung cấp `MockitoExtension` và các thành phần Mockito cần cho ví dụ; `useJUnitPlatform()` giúp Gradle chạy test Jupiter.

Tổ chức các file:

~~~text
src/
├── main/java/com/example/orders/OrderService.java
└── test/java/com/example/orders/OrderServiceTest.java
~~~

Các ví dụ dùng chung package `com.example.orders`; điều này cho phép record và interface được khai báo package-private trong cùng file Java để bài học gọn hơn. Trong dự án thật, bạn có thể tách mỗi interface hoặc record thành file phù hợp với kiến trúc.

Chạy test với Gradle Wrapper:

~~~powershell
# Windows PowerShell, tại thư mục gốc dự án
.\gradlew.bat test --tests "com.example.orders.OrderServiceTest"
~~~

~~~bash
# macOS/Linux
./gradlew test --tests 'com.example.orders.OrderServiceTest'
~~~

Cũng có thể chạy phương thức `@Test` trực tiếp trong IDE khi IDE đã import dự án Gradle và nhận diện JUnit Jupiter.

## 4. Viết dịch vụ đặt hàng làm đối tượng kiểm thử

Dịch vụ minh họa làm ba việc: kiểm tra tồn kho, lấy đơn giá, rồi yêu cầu thanh toán. Ba cộng tác viên là những ranh giới phù hợp để dùng mock vì unit test không cần mạng hoặc cơ sở dữ liệu thật.

Quy tắc nghiệp vụ:

- Yêu cầu phải có mã khách hàng, SKU và số lượng dương.
- Hết hàng thì dừng trước khi lấy giá hoặc yêu cầu thanh toán.
- Còn hàng thì tính `tổng = đơn giá × số lượng`.
- Thanh toán được yêu cầu với đúng mã khách hàng và tổng tiền; trả về biên nhận có mã giao dịch.

Đặt vào **`src/main/java/com/example/orders/OrderService.java`**:

~~~java
package com.example.orders;

import java.math.BigDecimal;
import java.util.Objects;

public final class OrderService {
    private final InventoryPort inventory;
    private final PriceCatalog prices;
    private final PaymentGateway payments;

    public OrderService(
            InventoryPort inventory,
            PriceCatalog prices,
            PaymentGateway payments) {
        this.inventory = Objects.requireNonNull(inventory);
        this.prices = Objects.requireNonNull(prices);
        this.payments = Objects.requireNonNull(payments);
    }

    public OrderReceipt place(OrderRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.customerId() == null
                || request.customerId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid order request");
        }

        if (!inventory.hasStock(
                request.sku(), request.quantity())) {
            throw new OutOfStockException(request.sku());
        }

        BigDecimal unitPrice = Objects.requireNonNull(
                prices.unitPrice(request.sku()), "Unit price is required");

        BigDecimal total = unitPrice.multiply(
                BigDecimal.valueOf(request.quantity()));

        String paymentId = Objects.requireNonNull(
                payments.charge(request.customerId(), total),
                "Payment id is required");

        return new OrderReceipt(
                request.sku(), request.quantity(), total, paymentId);
    }
}

record OrderRequest(String customerId, String sku, int quantity) {}

record OrderReceipt(
        String sku,
        int quantity,
        BigDecimal total,
        String paymentId) {}

interface InventoryPort {
    boolean hasStock(String sku, int quantity);
}

interface PriceCatalog {
    BigDecimal unitPrice(String sku);
}

interface PaymentGateway {
    String charge(String customerId, BigDecimal total);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}
~~~

Đây là ví dụ **điều phối** phục vụ mục đích học unit test, chưa phải luồng thanh toán production. Trong hệ thống thực, thao tác kiểm tra/giữ kho, xử lý lỗi thanh toán và ghi nhận đơn cần cơ chế nhất quán, bù trừ và kiểm soát đồng thời riêng.

Điểm thiết kế cần thấy: `OrderService` nhận các phụ thuộc qua constructor. Vì vậy ta có thể truyền mock được tạo từ tham số test trực tiếp vào service mà không sửa code production.

## 5. Cách dùng chính: `@Mock` ngay trên tham số `@Test`

Đặt file **`src/test/java/com/example/orders/OrderServiceTest.java`**:

~~~java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderServiceTest {
    @Test
    void chargesCorrectTotalWhenStockIsAvailable(
            @Mock InventoryPort inventory,
            @Mock PriceCatalog prices,
            @Mock PaymentGateway payments) {

        // Arrange: mọi mock cần cho test này có ngay trong tham số.
        when(inventory.hasStock("BOOK-01", 2)).thenReturn(true);
        when(prices.unitPrice("BOOK-01"))
                .thenReturn(new BigDecimal("25.00"));
        when(payments.charge("CUST-01", new BigDecimal("50.00")))
                .thenReturn("PAY-17");

        OrderService service =
                new OrderService(inventory, prices, payments);

        // Act: chạy logic thật của OrderService.
        OrderReceipt receipt = service.place(
                new OrderRequest("CUST-01", "BOOK-01", 2));

        // Assert: giá × số lượng, mã thanh toán và tác động nghiệp vụ.
        assertEquals(
                new OrderReceipt(
                        "BOOK-01", 2,
                        new BigDecimal("50.00"), "PAY-17"),
                receipt);

        verify(payments).charge(
                "CUST-01", new BigDecimal("50.00"));
    }

    @Test
    void doesNotReadPriceOrChargeWhenOutOfStock(
            @Mock InventoryPort inventory,
            @Mock PriceCatalog prices,
            @Mock PaymentGateway payments) {

        // Stub giá trị false rõ ràng dù boolean mặc định cũng là false.
        when(inventory.hasStock("BOOK-01", 2)).thenReturn(false);

        OrderService service =
                new OrderService(inventory, prices, payments);

        assertThrows(
                OutOfStockException.class,
                () -> service.place(
                        new OrderRequest("CUST-01", "BOOK-01", 2)));

        verify(inventory).hasStock("BOOK-01", 2);
        verifyNoInteractions(prices, payments);
    }

    @Test
    void invalidQuantitySkipsEveryDependency(
            @Mock InventoryPort inventory,
            @Mock PriceCatalog prices,
            @Mock PaymentGateway payments) {

        // Không cần stubbing vì service dừng ở validation.
        OrderService service =
                new OrderService(inventory, prices, payments);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.place(
                        new OrderRequest("CUST-01", "BOOK-01", 0)));

        verifyNoInteractions(inventory, prices, payments);
    }
}
~~~

### 5.1. Chuyện gì xảy ra khi test chạy?

Với phương thức `chargesCorrectTotalWhenStockIsAvailable`:

1. JUnit Jupiter phát hiện phương thức `@Test`.
2. `MockitoExtension` tạo **ba mock riêng** cho ba tham số có `@Mock`.
3. JUnit gọi test với các mock đó.
4. Test dùng `when(...).thenReturn(...)` để khai báo phản hồi.
5. Test tự truyền các mock vào `new OrderService(inventory, prices, payments)`.
6. SUT thực hiện logic thật; các phụ thuộc trả giá trị stub.
7. Test `assertEquals` biên nhận và `verify` số tiền gửi đến cổng thanh toán.

Với mỗi phương thức test, các mock được tạo cho lần thực thi đó; không có lý do để chia sẻ dữ liệu stubbing giữa các test. Hai phương thức đều có tham số tên `inventory` **không có nghĩa** chúng dùng chung một mock.

### 5.2. Vì sao đặt mock ở tham số?

Khi đọc một phương thức test, ta nhìn thấy ngay test cần **những phụ thuộc nào**. Trong ví dụ, mọi thứ liên quan tới một kịch bản nằm cùng chỗ: mock cần thiết, stub, SUT, hành vi và assertion.

Cách này đặc biệt hữu ích khi mỗi phương thức test cần một tập phụ thuộc khác nhau hoặc khi muốn giới hạn các mock theo **phạm vi phương thức**. Nó cũng tránh việc tạo quá nhiều field `@Mock` ở đầu class mà chỉ một vài test thực sự sử dụng.

Không có yêu cầu phải dùng tham số cho mọi test; field `@Mock` vẫn là cách hợp lệ, nhất là khi nhiều test cùng dùng những phụ thuộc và có một `@BeforeEach` hợp lý.

### 5.3. Tại sao test thiếu hàng vẫn stub `false`?

Mockito mặc định trả `false` cho phương thức mock trả `boolean` khi không có stub khớp. Nếu bỏ:

~~~java
when(inventory.hasStock("BOOK-01", 2)).thenReturn(false);
~~~

test hết hàng có thể vẫn pass, nhưng lý do lại là **giá trị mặc định của mock**, không phải kịch bản được khai báo rõ ràng. Việc stub `false` cho thấy test chủ động mô phỏng hết hàng. Đây là một cách giảm nguy cơ test vô tình pass khi viết thiếu phần Arrange.

## 6. Tiêm `@Mock` vào `@BeforeEach`

`MockitoExtension` cũng hỗ trợ tiêm mock qua tham số của **lifecycle method** như `@BeforeEach`. Khi nhiều test dùng cùng cấu trúc service, ta có thể tạo SUT ở bước setup và lưu các tham chiếu cần dùng vào field của test class.

Một cách khác với ví dụ phần trước (đặt thành file test riêng, cùng package) là:

~~~java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class BeforeEachInjectionTest {
    private OrderService service;
    private InventoryPort inventory;
    private PriceCatalog prices;
    private PaymentGateway payments;

    @BeforeEach
    void setUp(
            @Mock InventoryPort inventory,
            @Mock PriceCatalog prices,
            @Mock PaymentGateway payments) {

        this.inventory = inventory;
        this.prices = prices;
        this.payments = payments;
        this.service = new OrderService(
                inventory, prices, payments);
    }

    @Test
    void chargesCorrectAmount() {
        when(inventory.hasStock("PEN-02", 3)).thenReturn(true);
        when(prices.unitPrice("PEN-02"))
                .thenReturn(new BigDecimal("10.00"));
        when(payments.charge("CUST-01", new BigDecimal("30.00")))
                .thenReturn("PAY-18");

        OrderReceipt receipt = service.place(
                new OrderRequest("CUST-01", "PEN-02", 3));

        assertEquals(new BigDecimal("30.00"), receipt.total());
        verify(payments).charge(
                "CUST-01", new BigDecimal("30.00"));
    }
}
~~~

**Điểm quyết định:** các mock được tiêm vào `setUp` đã được lưu vào `this.inventory`, `this.prices`, `this.payments`. Vì vậy test method và SUT đều dùng **chính những instance** đó.

Không đặt toàn bộ stubbing cho mọi nhánh trong `@BeforeEach` theo thói quen. Ví dụ test dữ liệu sai không bao giờ gọi inventory, prices hoặc payments; nếu setup chung stub cả ba thì Mockito có thể báo **UnnecessaryStubbingException**. Hãy để `@BeforeEach` đảm nhiệm phần tạo SUT, còn dữ liệu stubbing khác nhau đặt ở từng phương thức test.

## 7. Bẫy thường gặp: mock ở `@BeforeEach` và ở `@Test` là hai đối tượng khác nhau

Đây là lỗi đặc biệt liên quan tới **tiêm mock qua tham số**. Xem cách làm sau:

~~~java
// Minh họa lỗi: đoạn này không nên dùng trong test thực tế.
private OrderService service;

@BeforeEach
void setUp(
        @Mock InventoryPort inventory,
        @Mock PriceCatalog prices,
        @Mock PaymentGateway payments) {
    service = new OrderService(inventory, prices, payments);
}

@Test
void wrongMockIsConfigured(
        @Mock InventoryPort inventory) {
    when(inventory.hasStock("BOOK-01", 2)).thenReturn(true);

    // service lại đang giữ InventoryPort được cấp cho setUp.
    // Đây KHÔNG phải inventory vừa được cấp cho @Test.
    service.place(new OrderRequest("CUST-01", "BOOK-01", 2));
}
~~~

Mặc dù hai tham số đều có tên `inventory` và cùng kiểu `InventoryPort`, Mockito **tạo mock khác nhau** cho tham số `@BeforeEach` và tham số `@Test`. Do đó:

- Stub `true` được gắn vào mock trong `@Test`.
- SUT đang giữ mock khác được truyền vào từ `@BeforeEach`.
- `hasStock(...)` trên mock mà SUT sử dụng vẫn có phản hồi mặc định `false`.
- Test có thể ném `OutOfStockException`; strict stubbing còn có thể phát hiện stub không dùng trên mock thuộc test method.

**Cách sửa 1:** dựng SUT ngay trong `@Test`, truyền đúng các tham số `@Mock` được cung cấp cho chính test đó (cách ở mục 5).

**Cách sửa 2:** dựng SUT trong `@BeforeEach` và giữ tham chiếu đến những mock đã truyền vào SUT bằng field (cách ở mục 6). Không tạo thêm tham số cùng kiểu ở `@Test` rồi mặc định chúng là cùng đối tượng.

Một field có `@Mock` và một tham số có `@Mock` cũng không tự động dùng chung instance. **Kiểu và tên trùng nhau không phải cơ chế tra cứu dependency của MockitoExtension.**

## 8. So sánh ba cách tạo mock trong JUnit

Cùng một phụ thuộc có thể được tạo theo ba kiểu. Chọn cách khiến người đọc dễ hiểu nhất **mock nào được SUT sử dụng**.

| Cách tạo mock | Ví dụ | Phạm vi sử dụng thuận tiện | Lưu ý |
| --- | --- | --- | --- |
| **Tham số `@Mock`** | `void test(@Mock InventoryPort inventory)` | Một test hoặc một lifecycle method | Đúng instance phải được truyền tiếp vào SUT; không nhầm tham số ở phương thức khác |
| **Field `@Mock`** | `@Mock InventoryPort inventory;` | Nhiều test và `@BeforeEach` trong một test class | `MockitoExtension` khởi tạo field; giữ stubbing riêng từng test |
| **`Mockito.mock(...)`** | `InventoryPort inventory = mock(InventoryPort.class);` | Tạo mock thủ công tại nơi cần | Không cần `@Mock` cho đối tượng này; chủ động quản lý cấu trúc setup |

Ví dụ với field:

~~~java
@ExtendWith(MockitoExtension.class)
class FieldMockExampleTest {
    @Mock InventoryPort inventory;
    @Mock PriceCatalog prices;
    @Mock PaymentGateway payments;

    @Test
    void example() {
        OrderService service = new OrderService(
                inventory, prices, payments);
        // Stub, chạy service và assert tại đây.
    }
}
~~~

Ví dụ với phương thức `mock(...)`:

~~~java
InventoryPort inventory = org.mockito.Mockito.mock(
        InventoryPort.class);
PriceCatalog prices = org.mockito.Mockito.mock(
        PriceCatalog.class);
PaymentGateway payments = org.mockito.Mockito.mock(
        PaymentGateway.class);

OrderService service = new OrderService(inventory, prices, payments);
~~~

Về hành vi cốt lõi, tất cả đều có thể cung cấp Mockito mock cho SUT. Sự khác biệt quan trọng là **nơi và thời điểm mock được tạo**, mức độ tường minh của test và cơ chế quản lý vòng đời.

**Không cần gọi `MockitoAnnotations.openMocks(this)` khi đã sử dụng đúng `MockitoExtension` để xử lý các field `@Mock`.** Việc khởi tạo trùng lặp làm cấu trúc test khó theo dõi, đặc biệt nếu SUT đã giữ tham chiếu đến một thế hệ mock trước đó.

## 9. Kết hợp stubbing, matcher, verify và ArgumentCaptor

Việc tiêm mock chỉ chuẩn bị đối tượng thay thế. Phần kiểm thử vẫn tuân theo **Arrange – Act – Assert**:

- **Arrange:** `@Mock` cung cấp các collaborator; `when(...).thenReturn(...)` khai báo phản hồi.
- **Act:** dựng SUT bằng chính các mock đó và gọi phương thức thật.
- **Assert:** kiểm tra kết quả bằng JUnit, và dùng `verify(...)` khi tương tác với collaborator là một phần của hợp đồng.

Ví dụ mở rộng từ phương thức test thành công:

~~~java
when(inventory.hasStock("BOOK-01", 2)).thenReturn(true);
when(prices.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("25.00"));
when(payments.charge("CUST-01", new BigDecimal("50.00")))
        .thenReturn("PAY-17");

OrderService service = new OrderService(
        inventory, prices, payments);

OrderReceipt result = service.place(
        new OrderRequest("CUST-01", "BOOK-01", 2));

assertEquals(new BigDecimal("50.00"), result.total());
verify(payments).charge(
        "CUST-01", new BigDecimal("50.00"));
~~~

Dùng **argument matcher** khi một tham số cần kiểm tra theo điều kiện thay vì bằng tuyệt đối. Ví dụ xác minh số tiền theo giá trị số, bỏ qua khác biệt `BigDecimal` scale:

~~~java
verify(payments).charge(
        org.mockito.ArgumentMatchers.eq("CUST-01"),
        org.mockito.ArgumentMatchers.argThat(amount ->
                amount != null
                && amount.compareTo(new BigDecimal("50.00")) == 0));
~~~

Nếu trong cùng lời gọi đã dùng một matcher, các tham số khác cũng cần được biểu diễn bằng matcher (ví dụ `eq(...)`). Đừng sử dụng `any()` quá rộng khi chính mã khách hoặc tổng tiền là điều test cần bảo vệ.

Khi muốn xem **đối số thực sự** mà SUT truyền cho một cổng, có thể dùng `ArgumentCaptor`:

~~~java
org.mockito.ArgumentCaptor<BigDecimal> amountCaptor =
        org.mockito.ArgumentCaptor.forClass(BigDecimal.class);

verify(payments).charge(
        org.mockito.ArgumentMatchers.eq("CUST-01"),
        amountCaptor.capture());

assertEquals(
        0,
        amountCaptor.getValue().compareTo(new BigDecimal("50.00")));
~~~

Trong ví dụ đơn giản này, `verify(payments).charge("CUST-01", new BigDecimal("50.00"))` thường dễ đọc hơn. `ArgumentCaptor` đặc biệt hữu ích khi SUT tự tạo object phức tạp, chẳng hạn `Order` truyền vào repository.

**Điểm mấu chốt:** `@Mock` trên tham số quyết định **mock nào tồn tại trong test**; `when`, matcher, `verify` và `ArgumentCaptor` quyết định **test dùng mock đó để kiểm soát và kiểm tra hành vi ra sao**. Không bắt buộc verify mọi lời gọi nội bộ.

## 10. Lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `ParameterResolutionException` | Quên `@Mock`, chưa đăng ký `MockitoExtension` hoặc tham số không có resolver phù hợp | Kiểm tra import `org.mockito.Mock`, `@ExtendWith(MockitoExtension.class)`, chữ ký phương thức |
| Tham số `@Mock` có nhưng SUT vẫn dùng đối tượng thật | Test chưa truyền mock vào constructor của SUT | Tạo SUT từ **chính tham số đã nhận** |
| Stub có vẻ đúng nhưng SUT nhận giá trị mặc định | Stub trên **mock khác instance** hoặc tham số không khớp | Kiểm tra mock ở `@BeforeEach` và `@Test`, rồi kiểm tra đối số |
| `UnnecessaryStubbingException` | Stub được khai báo nhưng không được sử dụng | Xóa stub thừa, đưa stubbing về test cần nó |
| `PotentialStubbingProblem` hoặc stub không khớp | Lời gọi thực tế khác đối số đã stub trong chế độ strict | Xem lại dữ liệu nghiệp vụ; không nới matcher tùy tiện |
| Mockito báo `InvalidUseOfMatchersException` | Trộn argument matcher với giá trị thô trong cùng lời gọi | Dùng `eq(...)` cho tham số cố định |
| Test pass bất ngờ ở nhánh hết hàng | Mock boolean mặc định trả `false` | Stub `hasStock(...)` rõ ràng và assert thêm hành vi quan trọng |
| `@Mock` không được khởi tạo khi dùng runner khác | Chưa chạy bằng Jupiter hoặc thiếu extension trên class | Chạy JUnit 5 với đúng dependency, cấu hình runner và extension |
| Test phụ thuộc thứ tự chạy | Dữ liệu/đối tượng static dùng chung hoặc test tự chia sẻ trạng thái | Tránh shared mutable state, tạo SUT và mock riêng cho mỗi test |

### 10.1. Vì sao strict stubbing giúp phát hiện nhầm instance?

Giả sử một test đặt:

~~~java
when(inventory.hasStock("BOOK-01", 2)).thenReturn(true);
~~~

nhưng SUT thực sự gọi **một InventoryPort mock khác**. Stub đã cấu hình sẽ không được dùng. Với MockitoExtension và strict stubbing mặc định, test có thể nhận thêm báo cáo về stub không sử dụng. Hãy xem đó là tín hiệu điều tra xem **mock nào đang nằm trong SUT**; tránh sửa bằng cách bật `lenient()` hoặc xóa assertion chỉ để làm test xanh.

### 10.2. Tránh “mock hết mọi thứ”

Nếu SUT cần một `Clock` và test chỉ muốn kiểm soát thời gian, `Clock.fixed(...)` có thể rõ hơn việc tạo `@Mock Clock`. Nếu phụ thuộc là `BigDecimal`, record, value object hay calculator thuần, tạo đối tượng thật thường tốt hơn. Chỉ mock thành phần cần cô lập hoặc cần kiểm tra tương tác.

MockitoExtension là cơ chế tiện lợi để **khởi tạo mock**, không phải lý do để biến mọi object trong test thành mock.

## 11. Khi nào nên dùng tham số test thay cho field?

Hãy lựa chọn theo mục tiêu:

| Tình huống | Lựa chọn phù hợp | Lý do |
| --- | --- | --- |
| Một test có vài dependency khác với các test còn lại | `@Mock` trên `@Test` | Mọi phụ thuộc hiện ngay trong chữ ký test |
| Từng test cần stubbing rất khác nhau | `@Mock` trên `@Test` | Tránh setup chung mang stub thừa |
| Nhiều test cần cùng cấu trúc SUT | Field `@Mock` + `@BeforeEach` | Dựng SUT một lần cho mỗi test dễ đọc |
| Muốn tạo SUT trong `@BeforeEach` bằng tham số mock | `@Mock` trên `@BeforeEach` và lưu tham chiếu | Bảo đảm test xác minh đúng mock mà SUT giữ |
| Thử nghiệm đơn giản, không cần annotation-based setup | `mock(Interface.class)` | Minh bạch về cách tạo đối tượng |
| Muốn kiểm tra trạng thái dữ liệu in-memory | Fake implementation | Có thể đọc lại trạng thái thật mà không phụ thuộc mọi lời gọi |

Đừng chuyển mọi field sang parameter nếu điều đó tạo ra chữ ký phương thức dài khó đọc hoặc làm SUT phải được lặp lại nhiều lần mà không tăng độ rõ ràng. Mục tiêu là kiểm thử **logic thật** và kiểm soát **phụ thuộc ngoài** một cách dễ hiểu.

## 12. Bài tập thực hành

### Bài 1 — Chuyển field mock thành parameter mock

Bắt đầu từ một lớp test có ba field `@Mock`. Chuyển chúng thành ba tham số `@Mock` của phương thức `chargesCorrectTotalWhenStockIsAvailable`. Xóa field không dùng, dựng `OrderService` từ ba tham số mới rồi chạy test. Giải thích vì sao không cần gọi `Mockito.mock(...)` thủ công.

### Bài 2 — Bắt lỗi nhầm instance

Dựng SUT trong `@BeforeEach` bằng tham số `@Mock InventoryPort inventory`, sau đó thêm một tham số `@Mock InventoryPort inventory` ở `@Test` và chỉ stub tham số trong `@Test`. Dự đoán kết quả. Sửa bằng một trong hai cách: chuyển việc dựng SUT vào `@Test` hoặc lưu mock từ `@BeforeEach` vào field.

### Bài 3 — Kiểm thử dữ liệu không hợp lệ

Viết một test nhận ba tham số `@Mock`, gọi `service.place(...)` với quantity bằng 0 và kiểm tra `IllegalArgumentException`. Dùng `verifyNoInteractions` chứng minh tất cả collaborator chưa bị gọi. Không thêm stub thừa.

### Bài 4 — Kiểm tra đúng tổng tiền

Cho giá `19.90`, đặt `3` sản phẩm và tồn kho đủ. Stub cổng thanh toán trả `PAY-22`. Assert receipt có tổng `59.70` và verify `payments.charge("CUST-01", new BigDecimal("59.70"))`.

### Bài 5 — Dùng matcher có chủ đích

Thay verification tổng tiền bằng `argThat` để chấp nhận `BigDecimal` có giá trị số bằng `59.70` bất kể scale. Giải thích vì sao tham số mã khách phải dùng `eq("CUST-01")` trong cùng lời gọi.

### Bài 6 — So sánh ba cách khởi tạo

Viết lại cùng kịch bản thành công theo ba cách: tham số `@Mock`, field `@Mock`, và `mock(...)` thủ công. Nêu cách nào khiến phụ thuộc của từng test rõ nhất, cách nào giảm lặp khi nhiều test dùng cùng cấu trúc và rủi ro nhầm instance nằm ở đâu.

## 13. Checklist cuối bài

- [ ] Có `@ExtendWith(MockitoExtension.class)` và import đúng từ Mockito JUnit Jupiter.
- [ ] Tham số cần mock được đánh dấu `@Mock`; không kỳ vọng kiểu interface tự động được cấp.
- [ ] SUT được tạo từ **đúng mock** nhận ở method hoặc đã lưu từ setup.
- [ ] Hiểu tham số `@Mock` của `@BeforeEach` và `@Test` không mặc nhiên là cùng đối tượng.
- [ ] Stub chỉ phản hồi cần cho từng nhánh, tránh giá trị mặc định làm test vô tình pass.
- [ ] Dùng assertion cho kết quả và `verify` cho tương tác thực sự quan trọng.
- [ ] Phân biệt rõ tham số injection của JUnit với constructor injection trong code production.
- [ ] Không bật `lenient()` hay nới matcher chỉ để bỏ qua lỗi do nhầm mock.
- [ ] Giữ logic nghiệp vụ thuần và value object thật khi không có lý do cần mock.

**Ghi nhớ:** `@Mock` trên tham số `@Test` là cách khai báo dependency ngay nơi viết kịch bản kiểm thử. `MockitoExtension` cung cấp mock, nhưng **test phải truyền đúng mock đó vào SUT**. Khi hiểu rõ phạm vi đối tượng và áp dụng stubbing, verify vừa đủ, bạn sẽ tạo được unit test Java cô lập phụ thuộc mà vẫn bền vững trước các thay đổi triển khai hợp lệ.

