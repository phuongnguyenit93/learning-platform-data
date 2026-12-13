# Tránh dùng reset để bù cho thiết kế test dùng chung trạng thái

## 1. Vì sao một bài test cần reset mock trước khi chạy?

Hãy tưởng tượng một nhóm test Java có hai kịch bản:

- Kịch bản A: catalog trả giá 120.00 và dịch vụ tính tổng thành công.
- Kịch bản B: catalog ném lỗi, dịch vụ phải dừng mà không phát thông báo.

Khi chạy **riêng**, từng test đều xanh. Nhưng khi chạy **cả lớp**, test B thất bại vì mock vẫn nhớ lời gọi hoặc stubbing của test A. Người viết quyết định thêm:

~~~java
@BeforeEach
void setUp() {
    reset(catalog);
}
~~~

Sau thay đổi, test có thể lại xanh ở chế độ chạy tuần tự. Tuy nhiên, câu hỏi quan trọng là: **vì sao hai test đang sở hữu cùng một mock ngay từ đầu?**

`Mockito.reset(mock)` xóa stubbing và lịch sử tương tác do Mockito quản lý trên mock đó. Nó **không** tạo ra một test fixture độc lập, không xóa state của object bên ngoài mock, không hoàn tác I/O, không làm một mock được chia sẻ trở nên an toàn khi chạy song song.

Bài thuộc chương **Vòng đời và độ nghiêm ngặt** trong module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**. Module thực hành dùng test double và Mockito để cô lập phụ thuộc trong unit test Java, từ stubbing và argument matcher đến `verify` và `ArgumentCaptor`, đồng thời phân biệt mock, stub, fake và spy. Trọng tâm bài này là **tránh dùng reset để che một thiết kế test đang chia sẻ trạng thái sai phạm vi**.

Sau bài, bạn có thể:

1. Nhận diện tình huống test bị phụ thuộc thứ tự vì dùng chung mock, stubbing hoặc Answer.
2. Phân biệt `reset(mock)`, `clearInvocations(mock)` và **khởi tạo mock mới**.
3. Viết fixture JUnit Jupiter với `MockitoExtension`, `@Mock` và `@BeforeEach` sao cho mỗi test sở hữu trạng thái riêng.
4. Giữ strict stubbing hữu ích, thay vì dùng reset hoặc lenient để giấu unused stubs.
5. Hiểu vì sao reset không giải quyết được vấn đề với fake, spy, static mock, object khả biến và tác vụ bất đồng bộ.
6. Thiết kế test có nhiều lần gọi SUT trong **một kịch bản** mà không cần reset ở giữa.
7. Chỉ sử dụng reset khi có lý do kỹ thuật cụ thể, có phạm vi và được giải thích.

## 2. Vòng đời mong muốn: mỗi test là một kịch bản độc lập

Một unit test dùng Mockito thường có tiến trình:

~~~mermaid
flowchart LR
    A["Tạo mock mới"] --> B["Lắp SUT thật"]
    B --> C["Stub tối thiểu"]
    C --> D["Gọi SUT"]
    D --> E["Assert kết quả"]
    E --> F["Verify tác động cần thiết"]
    F --> G["MockitoExtension hoàn tất test"]
~~~

Với một test khác, tiến trình bắt đầu **lại từ Create**, thay vì dùng lại mock cũ:

~~~text
Test A
  StockMock A, PriceMock A, PublisherMock A
  -> stub A -> act A -> assert A -> verify A -> kết thúc

Test B
  StockMock B, PriceMock B, PublisherMock B
  -> stub B -> act B -> assert B -> verify B -> kết thúc
~~~

Mỗi test nên độc lập theo các tiêu chí:

- Chạy một mình hoặc cùng cả lớp đều cho cùng kết quả.
- Đổi thứ tự test không thay đổi kết quả.
- Lịch sử tương tác ở test A không làm verification ở test B thất bại.
- Stubbing ở test A không làm test B nhận nhầm phản hồi.
- Test không cần chờ test trước tạo dữ liệu, và không cần reset một singleton mock để “dọn dẹp”.
- Nếu chạy song song, không có test nào có quyền xóa trạng thái mock mà test khác đang dùng.

**Độc lập không có nghĩa mỗi test chỉ gọi SUT một lần.** Một kịch bản cache, retry hoặc idempotency có thể cần nhiều lời gọi trong **cùng một test**. Điều cần tránh là biến **hai test khác nhau** thành hai giai đoạn của một quy trình có trạng thái dùng chung.

## 3. Ba thao tác thường bị nhầm: reset, clearInvocations và tạo mới

| Cách làm | Stubbing của mock | Lịch sử invocation | State ngoài Mockito | Mục đích phù hợp |
| --- | --- | --- | --- | --- |
| `reset(mock)` | **Xóa** | **Xóa** | **Không xóa** | Trường hợp đặc biệt cần tái dùng cùng mock nhưng bắt đầu lại cấu hình |
| `clearInvocations(mock)` | **Giữ** | **Xóa** | **Không xóa** | Ranh giới giữa hai pha trong cùng kịch bản khi thật sự cần |
| `mock(Port.class)` tạo mới | Mock mới, không có stub cũ | Lịch sử mới, rỗng | Không tự reset fake/singleton khác | **Ưu tiên** cho test độc lập |
| `@Mock` với `MockitoExtension` | Mỗi lần thực thi test được quản lý riêng | Mỗi lần thực thi test được quản lý riêng | Không tự sửa state static do test tạo | **Ưu tiên** trong JUnit Jupiter |

Ví dụ với mock nhận giá:

~~~java
PricePort prices = mock(PricePort.class);

when(prices.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

prices.unitPrice("BOOK-01");

reset(prices);

// Sau reset, không còn stub giá và không còn lịch sử gọi trước.
BigDecimal value = prices.unitPrice("BOOK-01"); // Mặc định null.
verify(prices).unitPrice("BOOK-01");           // Chỉ thấy lời gọi sau reset.
~~~

Cách hiểu quan trọng:

- **Reset không phải rollback:** nó không làm hành động của SUT biến mất khỏi thế giới bên ngoài.
- **Reset không phải khởi tạo lại SUT:** các field, cache, collection và state bên trong SUT vẫn như trước.
- **Reset không phải cơ chế đồng bộ:** hai thread/test dùng chung một mock có thể can thiệp lẫn nhau khi một thread gọi reset.
- **Reset không làm code thực thi trước đó trở thành một test độc lập.**

### 3.1. Khi nào clearInvocations khác reset?

~~~java
PricePort prices = mock(PricePort.class);
when(prices.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

prices.unitPrice("BOOK-01");

clearInvocations(prices);

// Stubbing vẫn còn.
assertEquals(
        new BigDecimal("120.00"),
        prices.unitPrice("BOOK-01"));

// Lịch sử chỉ còn các lời gọi sau clearInvocations.
verify(prices).unitPrice("BOOK-01");
~~~

`clearInvocations` chỉ làm mới lịch sử invocation cho mock; nó không xóa các phản hồi đã stub. Điều này dễ gây hiểu nhầm khi đọc test: lời gọi trước đó vẫn đã xảy ra, chỉ là không còn trong lịch sử mà verification nhìn thấy.

## 4. Phản ví dụ: chia sẻ mock static giữa nhiều test

Ví dụ sau minh họa **anti-pattern**, không phải mẫu cần áp dụng:

~~~java
class SharedPriceTests {
    // PHẢN VÍ DỤ: hai test dùng chung một mock có mutable state.
    private static final PricePort SHARED_PRICES =
            mock(PricePort.class);

    @Test
    void firstScenario() {
        when(SHARED_PRICES.unitPrice("BOOK-01"))
                .thenReturn(new BigDecimal("120.00"));

        SHARED_PRICES.unitPrice("BOOK-01");

        verify(SHARED_PRICES).unitPrice("BOOK-01");
    }

    @Test
    void secondScenario() {
        when(SHARED_PRICES.unitPrice("BOOK-01"))
                .thenReturn(new BigDecimal("130.00"));

        SHARED_PRICES.unitPrice("BOOK-01");

        // Có thể thấy lời gọi của firstScenario, dẫn tới
        // lỗi số lần gọi hoặc kết quả tùy thứ tự test.
        verify(SHARED_PRICES).unitPrice("BOOK-01");
    }
}
~~~

Nếu test thứ nhất chạy trước, trong lịch sử chung có thể đã có một lần gọi `unitPrice("BOOK-01")`. Ở test thứ hai, nếu không dọn lịch sử, `verify(...).unitPrice(...)` có thể thấy nhiều hơn một lời gọi khớp.

Vấn đề còn rộng hơn số lần:

- Một test có thể thay stubbing của test khác.
- Mockito strictness có thể khó xác định stub thuộc kịch bản nào.
- Test chạy song song có thể tương tác với cùng mock ở thời điểm không xác định.
- Nếu mock trả về một object khả biến dùng chung, việc reset mock không phục hồi object ấy.

### 4.1. Vì sao thêm reset trong @BeforeEach vẫn là thiết kế yếu?

~~~java
class SharedPriceTests {
    private static final PricePort SHARED_PRICES =
            mock(PricePort.class);

    @BeforeEach
    void cleanSharedMock() {
        reset(SHARED_PRICES);  // Chỉ che việc mock đang bị chia sẻ.
    }

    // Các test tiếp tục dùng SHARED_PRICES.
}
~~~

Khi chạy tuần tự, reset có thể dọn stubbing và lịch sử trước mỗi test. Nhưng **tại sao lại phải quản lý một tài nguyên chung trong các unit test độc lập?**

Hơn nữa, khi chạy song song:

~~~text
Thread A - Test A: stub SHARED_PRICES
Thread A - Test A: chuẩn bị gọi SUT
Thread B - Test B: reset(SHARED_PRICES)
Thread A - Test A: SUT gọi mock -> stub của A đã mất
~~~

Test A có thể nhận phản hồi mặc định `null`, và thất bại dù code thật không đổi. Thêm `synchronized` hoặc bắt JUnit chạy một thread có thể giảm triệu chứng nhưng vẫn giữ thiết kế fixture phụ thuộc lẫn nhau.

**Cách sửa đúng:** mỗi test sở hữu một mock riêng; không biến test thành những người cùng viết lên một “bảng trạng thái” chung.

## 5. Vì sao reset có thể che dấu hiệu lỗi thiết kế test?

Một mock Mockito quản lý hai phần dễ nhận thấy:

1. **Stubbings:** quy tắc dùng để tạo phản hồi.
2. **Invocations:** lịch sử lời gọi mà `verify` kiểm tra.

Khi gọi `reset(mock)`, cả hai được xóa. Vì vậy test có thể bỏ mất chứng cứ của lỗi:

~~~java
// Giả sử SUT đã gọi payment gateway trước thời điểm này.
service.handle(request);

// Xóa lịch sử, làm mất bằng chứng interaction đã xảy ra.
reset(payments);

// Verification sau reset không còn quan sát invocation trước đó.
verifyNoInteractions(payments);
~~~

Nếu muốn chứng minh SUT không gọi payment gateway, phải verify **không tương tác sau khi chạy SUT và trước khi xóa lịch sử**. Một lệnh `verifyNoInteractions` chạy sau `reset` không chứng minh hành động trước đó chưa xảy ra.

Trong một test strict, reset còn có thể khiến những stubbing hoặc invocation bị loại khỏi vòng đời kiểm tra như bạn mong đợi, làm chẩn đoán khó hơn. Thay vì sửa thứ tự setup/nhánh logic, bạn đang xóa dấu vết.

### 5.1. Reset không xóa state bên trong SUT

~~~java
class InMemoryCounter {
    private int totalCalls;

    void increment() {
        totalCalls++;
    }

    int value() {
        return totalCalls;
    }
}
~~~

Nếu SUT giữ một `InMemoryCounter` và test chỉ reset mock collaborator, `totalCalls` vẫn giữ nguyên. Tương tự:

- Cache bên trong service không bị xóa.
- Collection trong fake repository không bị xóa.
- Lịch sử bên ngoài như file, database, message queue không bị đảo ngược.
- Bộ đếm bên trong một instance `Answer` dùng lại không bị khởi tạo lại chỉ vì Mockito reset mock.

Đó là lý do **lifecycle của cả fixture** mới là điều cần thiết kế, không chỉ lifecycle của mock.

## 6. Đặt đúng phạm vi ownership cho fixture

Một quy tắc hữu ích: **object có mutable state thuộc về kịch bản test nào thì nên được tạo trong vòng đời kịch bản đó**.

| Đối tượng | Nơi tạo phù hợp | Vì sao |
| --- | --- | --- |
| Mockito mock của gateway | Field `@Mock` với `MockitoExtension` hoặc local `mock(...)` | Không chia sẻ stub/history |
| SUT thật | `@BeforeEach` hoặc trong `@Test` | Không giữ cache/state của test khác |
| Stateful `Answer` | Biến local trong `@Test` hoặc tạo mới ở `@BeforeEach` | Bộ đếm và danh sách bắt đầu từ đầu |
| Fake in-memory repository | Tạo mới trong `@BeforeEach` hoặc `@Test` | Dữ liệu không lan sang test khác |
| Object request bất biến | Tạo mới hoặc tái dùng nếu thực sự không có mutable state | Dữ liệu ổn định |
| `MockedStatic` controller | `try-with-resources` ngay trong test | Đóng scope chính xác |
| Kết nối DB/broker trong integration test | Fixture/test container có cleanup rõ | Quản lý tài nguyên ngoài test đơn vị |

Có thể tái sử dụng **hàm tạo dữ liệu thuần** như `validRequest()` giữa các test. Việc đó khác hẳn tái sử dụng một mock có lịch sử tương tác hoặc một fake đang chứa dữ liệu mutable.

## 7. Ví dụ xuyên suốt: CheckoutService dùng ba phụ thuộc

Ta kiểm tra một dịch vụ mua hàng:

1. Kiểm tra đầu vào: order ID, SKU, customer ID, số lượng và giá.
2. Kiểm tra tồn kho thông qua `StockPort`.
3. Tra đơn giá thông qua `PricePort`.
4. Tính tổng tiền.
5. Yêu cầu `ReceiptPort` phát một biên nhận.

Không dùng database, hệ thống giá hay message broker thật trong unit test; mọi I/O boundary được thay bằng mock, còn `CheckoutService` là lớp thật.

~~~mermaid
flowchart TD
    A["CheckoutService.checkout(request)"] --> B{"Request hợp lệ?"}
    B -- "Không" --> C["IllegalArgumentException"]
    B -- "Có" --> D["StockPort.hasAvailable"]
    D --> E{"Đủ hàng?"}
    E -- "Không" --> F["OutOfStockException"]
    E -- "Có" --> G["PricePort.unitPrice"]
    G --> H{"Có giá hợp lệ?"}
    H -- "Không" --> I["Truyền lỗi, không publish"]
    H -- "Có" --> J["Tính CheckoutReceipt"]
    J --> K["ReceiptPort.publish"]
    K --> L["Trả biên nhận"]
~~~

### 7.1. Mã production Java 17

Lưu vào `src/main/java/com/example/checkout/CheckoutService.java`:

~~~java
package com.example.checkout;

import java.math.BigDecimal;
import java.util.Objects;

public final class CheckoutService {
    private final StockPort stock;
    private final PricePort prices;
    private final ReceiptPort receipts;

    public CheckoutService(
            StockPort stock, PricePort prices, ReceiptPort receipts) {
        this.stock = Objects.requireNonNull(stock);
        this.prices = Objects.requireNonNull(prices);
        this.receipts = Objects.requireNonNull(receipts);
    }

    public CheckoutReceipt checkout(CheckoutRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.orderId() == null
                || request.orderId().isBlank()
                || request.customerId() == null
                || request.customerId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid checkout request");
        }

        if (!stock.hasAvailable(
                request.sku(), request.quantity())) {
            throw new OutOfStockException(request.sku());
        }

        BigDecimal unitPrice = Objects.requireNonNull(
                prices.unitPrice(request.sku()),
                "Unit price is required");

        if (unitPrice.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Unit price must be positive");
        }

        BigDecimal total = unitPrice.multiply(
                BigDecimal.valueOf(request.quantity()));

        CheckoutReceipt receipt = new CheckoutReceipt(
                request.orderId(),
                request.customerId(),
                request.sku(),
                request.quantity(),
                unitPrice,
                total);

        receipts.publish(receipt);
        return receipt;
    }
}

record CheckoutRequest(
        String orderId, String customerId,
        String sku, int quantity) {}

record CheckoutReceipt(
        String orderId, String customerId,
        String sku, int quantity,
        BigDecimal unitPrice, BigDecimal total) {}

interface StockPort {
    boolean hasAvailable(String sku, int quantity);
}

interface PricePort {
    BigDecimal unitPrice(String sku);
}

interface ReceiptPort {
    void publish(CheckoutReceipt receipt);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}
~~~

Lớp này cố tình không chứa dữ liệu global hoặc cache để giúp phân biệt **lỗi fixture test** với hành vi nghiệp vụ. Những hệ thống thật có thể cần idempotency, giao dịch, outbox và đồng bộ hóa; mock không thay thế kiểm thử tích hợp những ranh giới ấy.

### 7.2. Cấu hình Gradle

Ví dụ với Java 17, JUnit Jupiter và Mockito 5 trong `build.gradle` (Groovy DSL):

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

Đây là bộ phiên bản minh họa cố định, **không có nghĩa là phiên bản mới nhất**.

Cấu trúc tệp:

~~~text
src/
├── main/java/com/example/checkout/
│   └── CheckoutService.java
└── test/java/com/example/checkout/
    └── CheckoutServiceTest.java
~~~

Người học có thể chạy:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.checkout.CheckoutServiceTest"
~~~

~~~bash
# macOS/Linux
./gradlew test --tests 'com.example.checkout.CheckoutServiceTest'
~~~

## 8. Cấu trúc đúng: MockitoExtension + @Mock + SUT mới

Một mẫu test không cần gọi `reset`:

~~~java
@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock StockPort stock;
    @Mock PricePort prices;
    @Mock ReceiptPort receipts;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(stock, prices, receipts);
    }

    // Mỗi @Test chỉ tạo stubbing của chính kịch bản đó.
}
~~~

Ở mỗi lần chạy test, `MockitoExtension` quản lý các mock tương ứng; `@BeforeEach` lắp một `CheckoutService` mới, và không cần reset bất kỳ collaborator nào.

### 8.1. Không stub mọi thứ trong @BeforeEach

Một cách viết nhiều người bắt đầu bằng:

~~~java
@BeforeEach
void setUp() {
    service = new CheckoutService(stock, prices, receipts);

    when(stock.hasAvailable("BOOK-01", 2)).thenReturn(true);
    when(prices.unitPrice("BOOK-01"))
            .thenReturn(new BigDecimal("120.00"));
}
~~~

Nhưng một test kiểm tra **đầu vào không hợp lệ** sẽ dừng trước khi gọi stock hoặc prices. Các stub ở trên không được dùng. Với Mockito strict stubs, test có thể báo `UnnecessaryStubbingException`.

Không cần gọi `reset(stock, prices)` cuối test để che unused stubbing. Thay vào đó, giữ `@BeforeEach` chỉ để lắp SUT; **khai báo stubbing trong test nào thực sự dùng nó**.

### 8.2. @InjectMocks có thay thế reset không?

`@InjectMocks` có thể giúp khởi tạo SUT và inject các mock vào đó. Nhưng nó không phải giải pháp cho state tĩnh ngoài Mockito, và không bảo đảm mọi collaborator đều được thay thành công theo đúng mong đợi của bạn. Với ví dụ nhỏ, constructor tường minh dễ kiểm tra hơn:

~~~java
service = new CheckoutService(stock, prices, receipts);
~~~

Điểm quan trọng không phải có dùng `@InjectMocks` hay không, mà là **mỗi test có fixture riêng và SUT sử dụng đúng mock của test đó**.

## 9. Bộ test đầy đủ không dùng reset

Tạo `src/test/java/com/example/checkout/CheckoutServiceTest.java`:

~~~java
package com.example.checkout;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock StockPort stock;
    @Mock PricePort prices;
    @Mock ReceiptPort receipts;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(stock, prices, receipts);
    }

    private CheckoutRequest request() {
        return new CheckoutRequest(
                "ORD-42", "CUS-9", "BOOK-01", 2);
    }

    private CheckoutReceipt receipt(BigDecimal price) {
        return new CheckoutReceipt(
                "ORD-42", "CUS-9", "BOOK-01", 2,
                price, price.multiply(BigDecimal.valueOf(2)));
    }

    @Test
    void publishesCorrectReceiptOnSuccess() {
        when(stock.hasAvailable("BOOK-01", 2))
                .thenReturn(true);
        when(prices.unitPrice("BOOK-01"))
                .thenReturn(new BigDecimal("120.00"));

        CheckoutReceipt actual = service.checkout(request());

        CheckoutReceipt expected =
                receipt(new BigDecimal("120.00"));

        assertEquals(expected, actual);
        verify(receipts).publish(expected);
    }

    @Test
    void rejectsInvalidRequestWithoutTouchingDependencies() {
        CheckoutRequest invalid =
                new CheckoutRequest("ORD-42", "", "BOOK-01", 2);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.checkout(invalid));

        verifyNoInteractions(stock, prices, receipts);
    }

    @Test
    void doesNotQueryPriceOrPublishWhenStockIsMissing() {
        when(stock.hasAvailable("BOOK-01", 2))
                .thenReturn(false);

        assertThrows(
                OutOfStockException.class,
                () -> service.checkout(request()));

        verify(stock).hasAvailable("BOOK-01", 2);
        verifyNoInteractions(prices, receipts);
    }

    @Test
    void doesNotPublishWhenPriceGatewayFails() {
        when(stock.hasAvailable("BOOK-01", 2))
                .thenReturn(true);
        when(prices.unitPrice("BOOK-01"))
                .thenThrow(new IllegalStateException("Price unavailable"));

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.checkout(request()));

        assertEquals("Price unavailable", error.getMessage());
        verifyNoInteractions(receipts);
    }

    @Test
    void propagatesPublisherFailure() {
        when(stock.hasAvailable("BOOK-01", 2))
                .thenReturn(true);
        when(prices.unitPrice("BOOK-01"))
                .thenReturn(new BigDecimal("120.00"));

        CheckoutReceipt expected =
                receipt(new BigDecimal("120.00"));

        doThrow(new IllegalStateException("Queue unavailable"))
                .when(receipts)
                .publish(expected);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.checkout(request()));

        assertEquals("Queue unavailable", error.getMessage());
        verify(receipts).publish(expected);
    }

    @Test
    void supportsTwoBusinessCallsWithinOneScenario() {
        when(stock.hasAvailable("BOOK-01", 2))
                .thenReturn(true);
        when(prices.unitPrice("BOOK-01"))
                .thenReturn(
                        new BigDecimal("120.00"),
                        new BigDecimal("130.00"));

        CheckoutReceipt first = service.checkout(request());
        CheckoutReceipt second = service.checkout(request());

        assertEquals(
                receipt(new BigDecimal("120.00")), first);
        assertEquals(
                receipt(new BigDecimal("130.00")), second);

        verify(stock, times(2)).hasAvailable("BOOK-01", 2);
        verify(prices, times(2)).unitPrice("BOOK-01");

        ArgumentCaptor<CheckoutReceipt> sent =
                ArgumentCaptor.forClass(CheckoutReceipt.class);
        verify(receipts, times(2)).publish(sent.capture());

        assertEquals(
                List.of(first, second),
                sent.getAllValues());
    }
}
~~~

### 9.1. Test thành công không cần reset ở đầu hay cuối

- **Create:** `MockitoExtension` tạo các mock tương ứng; `@BeforeEach` tạo SUT thật.
- **Stub:** hai phản hồi cần thiết của stock và prices.
- **Act:** gọi `service.checkout(request())`.
- **Assert:** kiểm tra tổng bằng 240.00 và dữ liệu biên nhận.
- **Verify:** kiểm tra publisher được yêu cầu phát biên nhận đúng một lần.

Không có dấu vết của test khác để dọn, vì không có mock nào được chia sẻ giữa các test.

### 9.2. Test đầu vào sai không có stub nào

Trong test `rejectsInvalidRequestWithoutTouchingDependencies`, business validation phải dừng trước mọi I/O. Việc không khai báo bất cứ stubbing nào là **đúng**. `verifyNoInteractions(...)` chứng minh không có cổng nào bị gọi, mà không cần reset lịch sử trước đó.

### 9.3. Test tồn kho thiếu chỉ cấu hình một cổng

Ở nhánh hết hàng, catalog và publisher không được gọi. Vì vậy, chỉ stub stock trả false. Nếu đặt sẵn các stub giá trong setup chung, strict stubs có thể báo những stub ấy thừa.

### 9.4. Hai lượt checkout trong một test vẫn không cần reset

`supportsTwoBusinessCallsWithinOneScenario` chủ ý gọi SUT hai lần vì test muốn kiểm tra thay đổi dữ liệu theo lượt. Cách làm đúng là giữ cùng mock **trong một kịch bản**, sử dụng stubbing liên tiếp và verify số lần tổng cộng:

~~~java
when(prices.unitPrice("BOOK-01"))
        .thenReturn(
                new BigDecimal("120.00"),
                new BigDecimal("130.00"));
~~~

Sau hai lời gọi, `ArgumentCaptor` lấy lại hai `CheckoutReceipt` bất biến do SUT tạo. Không cần reset giữa hai lần checkout, vì **lịch sử đầy đủ** chính là bằng chứng của kịch bản đó.

## 10. Strict stubbing: bảo vệ fixture rõ ràng thay vì reset

Với `@ExtendWith(MockitoExtension.class)`, cấu hình thông dụng của Mockito Jupiter sử dụng `Strictness.STRICT_STUBS`. Cơ chế này giúp phát hiện một số stubbing không dùng hoặc các lời gọi lệch đối số so với stub.

Hai lỗi phổ biến:

| Lỗi | Ý nghĩa thường gặp | Hướng xử lý |
| --- | --- | --- |
| `UnnecessaryStubbingException` | Test khai báo stub nhưng không sử dụng nó | Bỏ stub thừa hoặc kiểm tra nhánh SUT |
| `PotentialStubbingProblem` | Một số lời gọi thực tế không khớp đối số đã stub dưới chế độ strict | So sánh input, matcher, giá trị nghiệp vụ |

Ví dụ fixture chung:

~~~java
@BeforeEach
void setUp() {
    service = new CheckoutService(stock, prices, receipts);

    when(stock.hasAvailable("BOOK-01", 2))
            .thenReturn(true);
    when(prices.unitPrice("BOOK-01"))
            .thenReturn(new BigDecimal("120.00"));
}
~~~

Khi test chỉ kiểm tra validation, cả hai stub có thể không được dùng. **Đó là cảnh báo có giá trị**, không phải lý do để dùng reset hoặc `lenient()` đại trà.

### 10.1. Chế độ strict không thay thế assert

`STRICT_STUBS` không biết tổng tiền phải là 240.00. Nó chỉ hỗ trợ kiểm soát việc dùng stub. Test vẫn cần:

~~~java
assertEquals(expected, actual);
verify(receipts).publish(expected);
~~~

Trong một số tình huống, strictness được kích hoạt bởi công cụ ở thời điểm hoàn tất test, hoặc báo sớm khi gặp stubbing mismatch. Không nên giả định mọi lỗi strict đều xảy ra ở cuối test.

### 10.2. Dùng reset để “dọn” unused stub làm mất tín hiệu

Một cách chữa sai:

~~~java
@Test
void invalidInput() {
    when(prices.unitPrice("BOOK-01"))
            .thenReturn(new BigDecimal("120.00"));

    assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout(
                    new CheckoutRequest("", "CUS-9", "BOOK-01", 2)));

    reset(prices); // Xóa một stub thừa thay vì giải thích vì sao có nó.
}
~~~

Nếu stub bị báo thừa, **xóa dòng `when(...)`**. Tại sao phải tạo một phản hồi mà nhánh validation không thể sử dụng? Việc xóa stub làm test ít code hơn và rõ mục đích hơn.

### 10.3. Khi nào lenient có thể chấp nhận?

Có trường hợp fixture legacy bị ràng buộc phải chia sẻ một số stubbing có thể không dùng trong một vài nhánh. Mockito cung cấp `lenient()`, nhưng cần áp dụng hẹp và có lý do:

~~~java
lenient()
        .when(prices.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

Đây không phải phương án thay thế cho việc tách fixture. Trong code mới, ưu tiên tạo stub tại test cần dùng; giữ cảnh báo strictness để phát hiện sự không nhất quán.

## 11. @BeforeEach nên tạo fixture, không tạo ràng buộc ngầm

`@BeforeEach` là nơi hợp lý để:

- Khởi tạo SUT thật từ các mock vừa được tạo.
- Tạo request mẫu hoặc fake in-memory **mới** nếu nhiều test cần.
- Đặt trạng thái nền tối thiểu mà **mọi test** chắc chắn sử dụng, nếu thật sự cần.

Nên thận trọng khi:

- Stub tất cả phương thức “cho tiện”.
- Tạo Answer dùng chung với bộ đếm không bao giờ được reset đúng cách.
- Dùng một `static` list để lưu lịch sử sự kiện.
- Reset mock static/singleton thay vì cấp fixture mới.

Một lựa chọn rõ ràng là phương thức helper có tên:

~~~java
private void stubSuccessfulCheckout() {
    when(stock.hasAvailable("BOOK-01", 2)).thenReturn(true);
    when(prices.unitPrice("BOOK-01"))
            .thenReturn(new BigDecimal("120.00"));
}
~~~

Chỉ gọi helper **trong test có nhánh thành công**:

~~~java
@Test
void happyPath() {
    stubSuccessfulCheckout();
    CheckoutReceipt result = service.checkout(request());
    assertEquals(new BigDecimal("240.00"), result.total());
}
~~~

Như vậy test validation không vô tình có một stub thừa. Trong helper, cũng không nên thiết lập nhiều thứ hơn nhu cầu rõ ràng của nhóm test gọi nó.

## 12. JUnit PER_METHOD, PER_CLASS và @Mock

JUnit Jupiter mặc định dùng vòng đời test instance `PER_METHOD`: mỗi phương thức test được thực thi trên một instance test class mới. Khi kết hợp với `MockitoExtension`, các field `@Mock` được khởi tạo phù hợp cho mỗi lần thực thi.

~~~java
@ExtendWith(MockitoExtension.class)
class ExampleTest {
    @Mock PricePort prices;

    @Test
    void caseA() {
        // Dùng prices được cấp cho caseA.
    }

    @Test
    void caseB() {
        // Dùng prices được cấp cho caseB.
    }
}
~~~

Nếu chuyển sang:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class ExampleTest {
    // Một instance test class có thể được dùng nhiều lần.
}
~~~

hãy chú ý tới các field **do chính bạn tạo và giữ lại**, đặc biệt singleton fixture, fake repository, stateful Answer và danh sách mutable. `PER_CLASS` không có nghĩa mọi field được Mockito quản lý bắt buộc chia sẻ cùng một mock mãi mãi; hành vi tạo mock tùy cơ chế extension và thời điểm khởi tạo. Vấn đề lớn nhất là những stateful object mà bạn **cố ý** lưu lại ngoài từng test.

### 12.1. Test parameterized cũng cần fixture độc lập

`@ParameterizedTest` thực thi với nhiều bộ dữ liệu. Mỗi lần invocation nên có mock và state riêng; không dùng một Answer static để bộ dữ liệu sau kế thừa số lượt gọi của bộ trước.

Nếu test dùng một tập dữ liệu in-memory có thể sửa, hãy tạo bản sao hoặc fixture mới cho mỗi invocation. Không dùng `@TestMethodOrder` để biến mỗi dòng dữ liệu thành một bước trong một kịch bản khổng lồ.

### 12.2. @Nested và setup chung

`@Nested` giúp nhóm kịch bản trong JUnit. Tuy nhiên, các nested tests vẫn không nên dựa vào stubbing hoặc invocation của nhau. Đặt setup chung ở mức nhóm khi mọi test trong nhóm thực sự dùng nó; nếu một test cố tình kiểm tra không tương tác, đừng đặt nhiều stub vào setup của nhóm ấy.

## 13. Stateful Answer: reset mock không xóa bộ đếm Java dùng chung

Một Mockito `Answer<T>` có thể duy trì state:

~~~java
import java.math.BigDecimal;
import org.mockito.invocation.InvocationOnMock;
import org.mockito.stubbing.Answer;

final class PriceSequence implements Answer<BigDecimal> {
    private int calls;

    @Override
    public BigDecimal answer(InvocationOnMock invocation) {
        calls++;
        return BigDecimal.valueOf(100L + calls);
    }

    int calls() {
        return calls;
    }
}
~~~

Nếu test sử dụng:

~~~java
static final PriceSequence SHARED_SEQUENCE =
        new PriceSequence();

@BeforeEach
void setUp() {
    reset(prices);
    when(prices.unitPrice("BOOK-01"))
            .thenAnswer(SHARED_SEQUENCE);
}
~~~

thì `reset(prices)` **không đặt `SHARED_SEQUENCE.calls` về 0**. Ngay cả khi một mock mới được cấp cho test, việc nối nó vào cùng một Answer static vẫn làm phản hồi phụ thuộc vào test trước.

Cách tốt hơn:

~~~java
@Test
void firstCallUsesFirstGeneratedPrice() {
    PriceSequence sequence = new PriceSequence();

    when(prices.unitPrice("BOOK-01"))
            .thenAnswer(sequence);

    BigDecimal actual = prices.unitPrice("BOOK-01");

    assertEquals(new BigDecimal("101"), actual);
    assertEquals(1, sequence.calls());
}
~~~

Một test khác tạo **PriceSequence mới**. Nếu muốn kiểm tra nghiệp vụ, thay việc gọi mock trực tiếp bằng gọi SUT thật; đoạn trên chỉ minh họa vòng đời của Answer.

### 13.1. Cùng một stateful Answer với nhiều mock

Nếu hai mock khác nhau cùng dùng một Answer instance, chúng vẫn có thể chia sẻ bộ đếm vì state nằm trong Answer, không phải chỉ nằm trong mock. Cần phân biệt:

- **Mock instance mới:** cấu hình/lịch sử Mockito mới.
- **Answer instance mới:** bộ đếm/trạng thái Java mới.
- **SUT instance mới:** cache/trạng thái service mới.

Để test độc lập, hãy xem xét cả ba phạm vi, không chỉ gọi `reset(mock)`.

### 13.2. Test song song làm lỗi rõ hơn

Với `int calls` và `calls++`, việc dùng một Answer chung từ nhiều thread còn gây mất cập nhật/race. Thay `int` bằng `AtomicInteger` chỉ giúp phép tăng bộ đếm an toàn hơn, nhưng **không giải quyết việc các test đang dùng chung state không nên chia sẻ**.

## 14. Fake repository và DTO khả biến cũng không được reset bằng Mockito

Một fake thường là lớp Java bình thường:

~~~java
final class FakeReceiptPort implements ReceiptPort {
    private final List<CheckoutReceipt> published = new ArrayList<>();

    @Override
    public void publish(CheckoutReceipt receipt) {
        published.add(receipt);
    }

    List<CheckoutReceipt> published() {
        return List.copyOf(published);
    }
}
~~~

Nếu tạo một `FakeReceiptPort` static rồi dùng cho nhiều test, list `published` được giữ lại. `reset(stock)` hoặc `reset(prices)` **không chạm tới list ấy**. Đúng hơn, tạo fake mới trong từng test hoặc `@BeforeEach`:

~~~java
@BeforeEach
void setUp() {
    FakeReceiptPort fakeReceipts = new FakeReceiptPort();
    // Lắp một SUT dùng fakeReceipts mới cho riêng kịch bản.
}
~~~

Khi cần assert danh sách của fake trong test, giữ tham chiếu fixture đó tại đúng phạm vi test.

### 14.1. Mutable payload và ArgumentCaptor

Captor giúp xem dữ liệu truyền vào mock:

~~~java
ArgumentCaptor<MutableNotice> captor =
        ArgumentCaptor.forClass(MutableNotice.class);

verify(notifications, times(2))
        .send(captor.capture());
~~~

Nếu cùng một `MutableNotice` bị SUT sửa và tái sử dụng, `getAllValues()` có thể chứa hai tham chiếu tới **cùng một object** đang ở trạng thái cuối. Reset mock sau đó không phục hồi trạng thái lịch sử. Muốn kiểm tra dữ liệu **tại thời điểm gọi**, dùng snapshot bất biến trong `doAnswer` hoặc thiết kế payload bất biến ngay từ đầu.

### 14.2. Spy có thể giữ tài nguyên thật

`spy(realRepository)` có thể chạy method thật đối với lời gọi chưa stub. Nếu method ghi database hoặc file, hành động đã xảy ra **không được hoàn tác** bởi `reset(spy)`. `when(spy.realMethod())` thậm chí có thể chạy method thật ngay khi cấu hình. Để cô lập I/O, ưu tiên mock interface và giữ SUT thật.

## 15. MockedStatic và MockedConstruction cần cleanup riêng

Với static mock:

~~~java
try (MockedStatic<LegacyRates> rates =
             Mockito.mockStatic(LegacyRates.class)) {
    rates.when(() -> LegacyRates.forRegion("VN"))
            .thenReturn(new BigDecimal("0.08"));

    // Gọi SUT, assert và verify trong scope.
}
~~~

Controller phải được **close**; `reset(rates)` không phải cú pháp thay thế cho việc đóng scope. `MockedStatic.reset()` có thể làm sạch stubbing/history của static controller, nhưng không giải phóng registration; `try-with-resources` mới bảo đảm giải phóng theo vòng đời được khai báo.

Tương tự, `MockedConstruction` dùng để kiểm soát những đối tượng được khởi tạo trong phạm vi construction mock cũng có vòng đời cần đóng bằng `try-with-resources`.

Nếu test suite có lỗi “static mocking is already registered”, hãy kiểm tra scope chưa được đóng hoặc mở trùng class trên cùng thread. **Không cố chữa bằng reset**.

### 15.1. Giới hạn theo thread

Static mocking của Mockito có phạm vi gắn với thread mở mock. Nếu SUT gọi static method trên một worker thread khác, scope tạo ở JUnit thread không mặc nhiên áp dụng. Không dùng reset, sleep hay ép thứ tự test để bù cho điều này; nên inject dependency hoặc kiểm soát executor theo hợp đồng bất đồng bộ.

## 16. clearInvocations: ngoại lệ hẹp, không phải thói quen

`clearInvocations(mock)` đôi khi được dùng khi **một kịch bản test duy nhất** có nhiều pha mà hành vi của pha sau cần được verify tách khỏi thao tác khởi tạo đã được biết và chấp nhận.

Ví dụ mang tính hướng dẫn:

~~~java
PricePort prices = mock(PricePort.class);
when(prices.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

prices.unitPrice("BOOK-01"); // Minh họa pha chuẩn bị.

// Chỉ xóa lịch sử, giữ stubbing.
clearInvocations(prices);

// Một lời gọi trong pha đang được kiểm tra.
prices.unitPrice("BOOK-01");

verify(prices).unitPrice("BOOK-01");
~~~

**Không xem đoạn này là một unit test đầy đủ**, vì nó không gọi SUT thật. Nó chỉ cho thấy ranh giới giữa history và stubbing. Trong bài test production, việc chia pha phải có lý do hợp đồng rõ ràng; tốt hơn là tạo fixture không cần phát sinh interaction ở setup, hoặc assert tổng số lần/chuỗi tương tác bằng `times`, `InOrder`.

### 16.1. Khi không nên clearInvocations?

Không dùng để:

- Bỏ qua lời gọi ngoài ý muốn đã xảy ra trong Arrange.
- Làm `verifyNoInteractions` pass dù SUT thật đã chạm dependency.
- Loại bỏ lời gọi trước đó chỉ để kết quả `times(1)` trở nên đúng.
- Che các tác dụng phụ mà test không thể tái lập.
- Dọn dẹp giữa các phương thức test có cùng mock static.

Mỗi khi nghĩ tới `clearInvocations` hoặc `reset`, hãy viết một câu: “**Tại sao tôi không thể tạo mock mới?**” Nếu không có lý do kỹ thuật cụ thể, ưu tiên tạo mới.

## 17. Test nhiều bước: giữ lịch sử để bảo vệ hợp đồng

Một số hành vi cần nhiều bước liên tiếp:

- Retry thất bại rồi thành công.
- Cache: lượt đầu đọc gateway, lượt sau dùng cache.
- Idempotency: xử lý cùng request hai lần nhưng tác động ngoài chỉ một lần.
- Giao dịch: giữ hàng, thanh toán, lưu đơn rồi phát sự kiện.

Không nên giải quyết bằng:

~~~java
service.firstStep();
reset(gateway);      // Xóa bằng chứng của bước trước.
service.secondStep();
verify(gateway).call();
~~~

Thay vào đó, hãy bảo vệ toàn bộ tương tác quan trọng:

~~~java
service.firstStep();
service.secondStep();

verify(gateway, times(2)).call();
~~~

Nếu thứ tự mới là hợp đồng, dùng `InOrder` trên các mock liên quan. Nếu dữ liệu được tạo ở từng lần gọi, dùng `ArgumentCaptor.getAllValues()` và assert nội dung. Nếu trạng thái công khai đủ phản ánh đúng hành vi, ưu tiên assertion trạng thái thay cho verify mọi helper.

### 17.1. Test retry bằng stubbing liên tiếp

Ví dụ với gateway có phương thức trả kết quả:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenThrow(new TemporaryFailure("Timeout"))
        .thenReturn(item);
~~~

Sau khi SUT retry và trả kết quả, test có thể:

~~~java
assertEquals(item, result);
verify(gateway, times(2)).fetch("BOOK-01");
~~~

Không cần reset để “chuyển” từ pha lỗi sang pha thành công. Mockito quản lý phản hồi liên tiếp trong **một kịch bản**, giữ đủ lịch sử để xác minh tổng số lần gọi.

## 18. Reset trong integration test hoặc fixture do framework sở hữu

Có những môi trường mà một mock bị framework quản lý và **không dễ thay instance** do test container, component cache hoặc vòng đời ứng dụng. Trong trường hợp đó, reset có thể được framework sử dụng như một phần **chính sách isolation được định nghĩa rõ**, chứ không phải một dòng chữa cháy rải rác trong unit test.

Cần phân biệt:

- **Unit test độc lập:** mock mới là cách đơn giản và thường đúng nhất.
- **Test dùng container chung:** có thể cần một cơ chế reset tích hợp với vòng đời container, cùng quy tắc chạy song song và cleanup rõ ràng.
- **Integration test có DB/file/broker thật:** reset Mockito không rollback dữ liệu; cần fixture hạ tầng riêng.

Khi bắt buộc dùng reset cho một mock do framework sở hữu, nên ghi rõ:

1. Vì sao không thể thay mock bằng instance mới.
2. Reset được thực hiện ở đâu, bởi ai, ở giai đoạn nào.
3. Những loại state ngoài mock còn cần cleanup.
4. Test có được chạy song song với cùng fixture không.
5. Cách giữ strictness và báo lỗi meaningful, tránh reset trước khi kiểm tra hoàn tất.

Đó là **ngoại lệ có kiểm soát**, không phải quy tắc chung cho mọi test Mockito.

## 19. Các dấu hiệu test đang dùng chung trạng thái sai

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa ưu tiên |
| --- | --- | --- |
| Chạy test riêng pass, chạy cả lớp fail | Mock/Answer/fake được chia sẻ | Tạo fixture mới cho mỗi test |
| `verify(times(1))` thấy hai lời gọi | Invocation của test trước còn trong mock | Không dùng chung mock giữa test |
| Test B nhận giá của test A | Stub cũ còn tồn tại | Mock mới, stub ngay trong test B |
| Thêm `reset` làm test tuần tự xanh nhưng chạy song song fail | Hai test đang reset cùng mock | Loại bỏ static/shared mock |
| `UnnecessaryStubbingException` xuất hiện ở test validation | Stub đặt trong `@BeforeEach` và không dùng | Đưa stub vào test cần nó |
| `PotentialStubbingProblem` | Dữ liệu thực tế khác đối số đã stub | Sửa dữ liệu/SUT; không nới matcher tùy tiện |
| Reset mock nhưng Answer vẫn đếm tiếp | Dùng chung một Answer instance | Tạo Answer mới |
| Reset mock nhưng fake vẫn chứa records cũ | Fake có collection riêng | Tạo fake mới hoặc fixture data riêng |
| Reset spy nhưng file/DB vẫn thay đổi | Real method đã tạo I/O | Mock ranh giới, integration test có cleanup |
| Reset static controller nhưng vẫn có static mock đang mở | `reset` không phải `close` | Dùng try-with-resources |
| `verifyNoInteractions` pass sau reset dù trước đó SUT có gọi | Đã xóa bằng chứng | Verify trước mọi thao tác xóa history |
| Test bị flaky ở CI parallel | Shared mutable fixture và race condition | Cô lập state, đồng bộ khi thật sự cần |
| Test phải chạy A trước B | B đang dùng dữ liệu/interaction từ A | Chuyển thành test độc lập hoặc một test đa bước |

### 19.1. Quy trình chẩn đoán trước khi thêm reset

1. Tìm mock hoặc fake có `static` field, singleton, cache hoặc được truyền cho nhiều test.
2. Kiểm tra `@TestInstance(PER_CLASS)`, `@BeforeAll` và các helper fixture chung.
3. Tìm các lần `when`/`doReturn` được khai báo trong `@BeforeEach` mà không phải mọi test đều dùng.
4. Xem có `Answer` giữ bộ đếm hoặc list ngoài phạm vi `@Test` không.
5. Xác minh SUT có đang được tạo mới và nhận đúng mock không.
6. Xác minh interaction thuộc test hiện tại trước khi cân nhắc xóa lịch sử.
7. Tách test có kịch bản độc lập; giữ nhiều Act trong cùng test nếu đó là một quy trình nghiệp vụ duy nhất.
8. Chỉ khi không thể thay instance, thiết kế một chính sách reset có cleanup/đồng bộ rõ ràng.

### 19.2. Không chữa test bằng thứ tự chạy cố định

Gắn `@TestMethodOrder` để “test tạo đơn chạy trước test xác nhận” là biến các unit test thành một luồng tích hợp phụ thuộc nhau. Nếu chính chuỗi đó là đối tượng kiểm thử, nên viết **một test** với cả hai bước và trạng thái được chuẩn bị rõ ràng. Nếu hai kịch bản độc lập, mỗi test phải tự chuẩn bị fixture.

## 20. Chọn xác minh vừa đủ, tránh test mong manh

Khi test đã độc lập, vẫn cần tránh over-verification:

~~~java
verify(stock).hasAvailable("BOOK-01", 2);
verify(prices).unitPrice("BOOK-01");
verify(receipts).publish(expected);
verifyNoMoreInteractions(stock, prices, receipts);
~~~

Một đoạn như vậy có thể cần thiết nếu tất cả đều là hợp đồng. Nhưng nếu chỉ mục tiêu là **tính đúng tổng và gửi đúng một biên nhận**, thường đủ:

~~~java
assertEquals(expected, actual);
verify(receipts).publish(expected);
~~~

`verifyNoMoreInteractions` không nên là cách khẳng định “fixture đã sạch”. Nó chỉ kiểm tra các interaction còn lại của mock và có thể làm test dễ vỡ khi thêm một thao tác hợp lệ.

Cách quyết định:

- Nếu **kết quả công khai** là trọng tâm, ưu tiên `assertEquals`/`assertThrows`.
- Nếu **tác động ngoài** là bắt buộc hoặc bị cấm, thêm `verify`/`never`/`verifyNoInteractions`.
- Nếu **số lần** là hợp đồng như retry hay chống gửi trùng, dùng `times(n)` hoặc giới hạn tương ứng.
- Nếu **thứ tự** là hợp đồng, dùng `InOrder`.
- Nếu SUT tự xây payload, cân nhắc `ArgumentCaptor`.
- Nếu đang verify từng helper chỉ vì chúng xuất hiện trong implementation, cân nhắc bỏ.

**Test độc lập và test bền trước refactor là hai mục tiêu bổ sung cho nhau.** Tạo mock mới giải quyết state-sharing; xác minh vừa đủ giải quyết coupling vào implementation.

## 21. Bài tập thực hành

### Bài 1 — Nhận diện shared state

Tạo hai test cố tình dùng một `static PricePort`. Mỗi test stub một giá khác nhau rồi verify một lời gọi. Quan sát lỗi khi chạy cả lớp và giải thích nguồn gốc của invocation history dùng chung.

### Bài 2 — Bỏ reset, tạo mock theo test

Chuyển ví dụ `SharedPriceTests` thành lớp dùng `@ExtendWith(MockitoExtension.class)` và `@Mock PricePort`. Bỏ `static` và `reset`. Xác nhận cả hai kịch bản có thể chạy độc lập.

### Bài 3 — So sánh reset và clearInvocations

Tạo một mock có stub giá 120.00, gọi nó một lần, sau đó thử `clearInvocations` và `reset` trong **hai test riêng**. Dự đoán phản hồi và số invocation ở từng trường hợp.

### Bài 4 — Tách stubbing khỏi @BeforeEach

Đặt stub stock và prices trong setup rồi chạy test input sai. Quan sát `UnnecessaryStubbingException` nếu strict stubs phát hiện. Chuyển stub vào các test cần dùng thay vì đặt `lenient()` đại trà.

### Bài 5 — Test hai lần gọi trong cùng một kịch bản

Dùng `CheckoutServiceTest`, stub prices trả 120.00 rồi 130.00. Gọi service hai lần, assert hai biên nhận và dùng captor kiểm tra cả hai lần publish. Không reset giữa hai lời gọi.

### Bài 6 — Fake repository không được reset bởi Mockito

Tạo một fake publisher giữ `List<CheckoutReceipt>`. Chia sẻ một instance giữa hai test để thấy dữ liệu cũ còn lại. Sửa bằng cách tạo fake mới trong mỗi test.

### Bài 7 — Answer có trạng thái

Tạo một `Answer<BigDecimal>` tăng bộ đếm mỗi lần được gọi. Dùng cùng Answer static ở hai test và quan sát lượt gọi không bắt đầu lại. Tạo Answer local trong mỗi test để sửa.

### Bài 8 — Spy có I/O

Giả định một spy bao quanh repository thật, method chưa stub có thể ghi file. Giải thích vì sao `reset(spy)` không xóa file đã ghi. Đề xuất mock interface hoặc integration test với `@TempDir`.

### Bài 9 — VerifyNoInteractions sau reset

Viết một test cố tình gọi mock, sau đó `reset` rồi `verifyNoInteractions`. Giải thích vì sao test pass không chứng minh SUT không gọi dependency. Viết lại verification tại thời điểm đúng.

### Bài 10 — PER_CLASS và fixture mutable

Dùng `@TestInstance(PER_CLASS)` với một field `List<String> history`. Cho hai test cùng thêm phần tử, xem kết quả phụ thuộc thứ tự như thế nào. Sửa bằng cách tạo list mới trong `@BeforeEach`.

### Bài 11 — Tác vụ song song

Phân tích lịch chạy: Test A stub, Test B reset cùng mock, Test A gọi SUT. Giải thích loại lỗi có thể xuất hiện và vì sao `synchronized reset` đơn lẻ không thay được sở hữu fixture độc lập.

### Bài 12 — Review lựa chọn reset hiếm gặp

Một integration test dùng container chung không dễ thay instance mock. Đề xuất chính sách có phạm vi: ai sở hữu mock, lúc nào reset, cách đóng các tài nguyên ngoài, quy tắc chạy parallel và cách không che strictness.

## 22. Checklist hoàn thành

- [ ] Giải thích được vì sao test độc lập không cần `reset` thường xuyên.
- [ ] Phân biệt `reset(mock)` (xóa stubs + invocations) với `clearInvocations(mock)` (chỉ xóa invocations).
- [ ] Biết tạo mock mới bằng `@Mock`/`MockitoExtension` hoặc local `mock`.
- [ ] Tạo SUT mới cho mỗi test và inject đúng mock.
- [ ] Không đặt shared mock trong `static` field nếu mỗi test có kịch bản độc lập.
- [ ] Chỉ đặt stubbing trong test dùng nó; không stub quá rộng ở `@BeforeEach`.
- [ ] Ưu tiên `STRICT_STUBS`; biết xử lý unused stub bằng cách sửa fixture.
- [ ] Không dùng `lenient` hoặc reset đại trà để che mismatch.
- [ ] Biết state của `Answer`, fake và SUT không tự được reset bởi Mockito.
- [ ] Hiểu reset không rollback I/O của spy hoặc adapter thật.
- [ ] Hiểu `MockedStatic`/`MockedConstruction` cần `close` riêng.
- [ ] Không dùng `verifyNoInteractions` sau reset để tuyên bố không có tương tác trước reset.
- [ ] Có thể kiểm tra hai bước nghiệp vụ trong một test mà không xóa lịch sử.
- [ ] Biết khi nào `times`, `InOrder` và captor có giá trị.
- [ ] Hiểu PER_CLASS, parameterized tests và chạy song song làm shared fixture nguy hiểm hơn.
- [ ] Có thể giải thích vì sao tạo mock mới giúp test rõ ràng hơn và ít lệ thuộc thứ tự.
- [ ] Chỉ cân nhắc reset có kiểm soát khi có giới hạn framework thực sự.
- [ ] Không ngộ nhận strictness hoặc mock isolation thay thế integration test.

**Ghi nhớ:** `reset` là thao tác xóa cấu hình và lịch sử của **một mock**, không phải cơ chế thiết kế lại vòng đời của cả test. Nếu test cần reset thường xuyên để không ảnh hưởng nhau, hãy xem lại phạm vi sở hữu mock, Answer, fake và SUT. Với unit test Java, phương án phổ biến và bền vững là **fixture mới cho mỗi test, stub tối thiểu, chạy SUT thật, assert kết quả và verify tương tác mang ý nghĩa nghiệp vụ**.

