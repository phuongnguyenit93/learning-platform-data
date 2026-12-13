# Xóa khai báo hành vi thừa bằng strict stubbing

Trong chương **Tái cấu trúc và bảo trì** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta tiếp tục thực hành dùng test double và Mockito để cô lập phụ thuộc trong unit test Java: từ stubbing, argument matcher tới `verify` và `ArgumentCaptor`. Bên cạnh khả năng tạo mock nhanh, Mockito còn giúp phát hiện **các khai báo hành vi thừa** (*unused stubbings*) khiến test khó đọc, dễ nhầm nhánh nghiệp vụ và tốn công sửa khi refactor.

Một lỗi thường gặp là `UnnecessaryStubbingException`. Ví dụ test kiểm tra input không hợp lệ nhưng `@BeforeEach` đã stub repository, gateway và publisher cho nhánh thành công. SUT từ chối input ngay tại validation nên **không gọi** những collaborator đó. Với **strict stubbing**, Mockito có thể báo rằng các stub đã tạo mà không được sử dụng trong lượt test hiện tại. Đó là tín hiệu để **xóa hoặc chuyển các stub về đúng kịch bản**, không phải lý do mặc định để bật `lenient()`.

> **Thông điệp chính:** chỉ mô tả phản hồi của collaborator khi test **thực sự cần** phản hồi đó. Strict stubbing là công cụ kiểm tra chất lượng cấu hình mock; nó không thay thế assertion về kết quả nghiệp vụ và cũng không yêu cầu phải `verify` mọi lời gọi.

Bài tập trung vào một cách refactor an toàn: từ fixture “cài sẵn mọi hành vi” chuyển sang fixture tối thiểu, mỗi test khai báo đúng những phản hồi đi qua nhánh của mình. SUT được chạy thật; record/value object là dữ liệu thật; mock, stub, fake và spy được chọn theo mục đích.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **stubbing** là gì, khi nào một stub được xem là đã sử dụng, và vì sao cấu hình thừa khiến test kém bền.
2. Hiểu vai trò `Strictness.STRICT_STUBS`, `Strictness.WARN`, `Strictness.LENIENT` trong ngữ cảnh phù hợp và cách `MockitoExtension` áp dụng strictness.
3. Phân biệt `UnnecessaryStubbingException` với `PotentialStubbingProblem`, `WantedButNotInvoked`, `TooManyActualInvocations` và lỗi matcher.
4. Phát hiện các stub đặt chung trong `@BeforeEach` nhưng chỉ hữu ích cho một vài test.
5. Refactor bằng cách **đưa stubbing về từng test**, dùng helper `given...` có tên rõ và chỉ gọi khi cần.
6. Viết unit test Java 17, JUnit 5 và Mockito cho các nhánh thành công, validation lỗi, hết hàng, thanh toán từ chối, lỗi lưu và lỗi phát sự kiện.
7. Biết khi nào dùng `lenient().when(...)` cục bộ, rủi ro của `@MockitoSettings(strictness = Strictness.LENIENT)` và vì sao không nên “xóa cảnh báo” bằng chế độ quá rộng.
8. Tránh nhầm strict stubbing với **verify tất cả tương tác**; ưu tiên assertion đầu ra và tác dụng phụ có ý nghĩa.
9. Dọn stubbing thừa trong bộ test legacy một cách kiểm soát mà không làm mất khả năng phát hiện regression.

## 2. Stubbing, invocation và verification là ba khái niệm khác nhau

Mockito mock là một **test double** có thể trả giá trị được cấu hình trước và ghi nhận những lời gọi mà SUT thực hiện.

- **Stubbing:** trong Arrange, ta khai báo `when(stock.hasStock("SKU-A", 2)).thenReturn(true)` để collaborator trả phản hồi theo kịch bản.
- **Invocation:** trong Act, SUT thật gọi `stock.hasStock("SKU-A", 2)`; đây là tương tác mà Mockito nhận được.
- **Verification:** sau Act, test có thể kiểm tra `verify(stock).hasStock("SKU-A", 2)` khi việc kiểm tra tồn kho là một phần cần bảo vệ của hợp đồng.

Một stub được xem là **đã sử dụng** khi có lời gọi phù hợp đi qua nó trong quá trình test. Việc test có viết `verify(...)` hay không **không quyết định** stub có được sử dụng hay chưa.

Ví dụ:

```java
StockGateway stock = mock(StockGateway.class);

// Stubbing
when(stock.hasStock("SKU-A", 2)).thenReturn(true);

// Invocation sử dụng stub:
boolean available = stock.hasStock("SKU-A", 2);

// Assertion/verification:
assertTrue(available);
verify(stock).hasStock("SKU-A", 2);
```

Đoạn trên chỉ minh họa API và chưa có SUT; trong unit test nghiệp vụ hoàn chỉnh, **Act phải gọi SUT thật**, không chỉ hỏi lại chính mock để xác nhận thứ mình đã stub.

Ngược lại:

```java
StockGateway stock = mock(StockGateway.class);

when(stock.hasStock("SKU-A", 2)).thenReturn(true);

// Không có SUT hoặc code nào gọi stock.hasStock("SKU-A", 2).
// Trong một test được quản lý bằng STRICT_STUBS,
// stubbing này có thể bị báo là không cần thiết khi kết thúc test.
```

Khi thấy lỗi, câu hỏi đầu tiên không phải “làm sao để Mockito bỏ qua?”, mà là **“vì sao test khai báo phản hồi này nếu không có ai cần nó?”**.

### Sơ đồ một lượt test với strict stubbing

```mermaid
flowchart TD
    A["JUnit chuẩn bị mock"] --> B["Arrange: khai báo những stub cần thiết"]
    B --> C["Act: gọi SUT thật"]
    C --> D["Mockito ghi nhận invocation và stub đã dùng"]
    D --> E["Assert kết quả + verify tương tác quan trọng"]
    E --> F["MockitoExtension kết thúc lượt test"]
    F --> G{"Có stub không dùng?"}
    G -->|"Không"| H["Không có cảnh báo unused stubbing"]
    G -->|"Có"| I["UnnecessaryStubbingException<br/>trong strict stubbing"]
```

Lỗi thường xuất hiện ở **giai đoạn kết thúc test do MockitoExtension quản lý**, dù những assertion trong thân `@Test` đã hoàn tất. Điều này lý giải cảm giác “test có vẻ pass mà sau đó lại đỏ”.

## 3. Strict stubbing thật sự kiểm soát điều gì?

Trong các cấu hình Mockito hiện đại, `MockitoExtension` của JUnit Jupiter thường dùng **strict stubbing** theo mặc định. Tùy phiên bản và cách khởi tạo Mockito, bạn cũng có thể đặt strictness tường minh.

Ba chế độ thường gặp:

| Chế độ | Hành vi tổng quát | Khi nào cân nhắc? |
| --- | --- | --- |
| `Strictness.STRICT_STUBS` | Phát hiện stub không sử dụng; có thể phát hiện sớm các lệch đối số stub; hỗ trợ cách kiểm tra tương tác ít lặp hơn ở một số API. | **Lựa chọn khuyến nghị** cho unit test Mockito được quản lý đúng lifecycle. |
| `Strictness.WARN` | Có thể báo gợi ý về stub không dùng hoặc lệch đối số dưới dạng cảnh báo thay vì fail trong ngữ cảnh hỗ trợ. | Giai đoạn chuyển đổi test legacy, nhưng cảnh báo vẫn cần được xử lý. |
| `Strictness.LENIENT` | Nới bỏ các kiểm tra nghiêm ngặt liên quan stubbing. | Ngoại lệ có lý do; tránh áp dụng toàn bộ suite. |

**Chính xác hơn:** strict stubbing không có nghĩa “mọi phương thức mock đều bắt buộc được gọi một lần”, cũng không đồng nghĩa `verifyNoMoreInteractions(...)`. Nó chỉ đánh giá cách test **khai báo và sử dụng stubbing** trong lifecycle mà Mockito quản lý.

### Hai lợi ích nổi bật

**1. Phát hiện stubbing không cần thiết.** Test có thể vẫn ra kết quả đúng nhưng chứa các dòng `when(...)` dư. Strict mode giúp dọn chúng để Arrange sát với đường đi thật.

**2. Phát hiện một số lệch đối số stubbing.** Ví dụ stub `gateway.fetch("A")` nhưng SUT gọi `gateway.fetch("B")`. Mockito có thể báo `PotentialStubbingProblem` trong các bối cảnh strict mode nhất định, thay vì chỉ trả giá trị mặc định. Việc kích hoạt phụ thuộc tình huống/heuristic và cách stub, vì vậy **không nên khẳng định mọi lần lệch đối số đều luôn ném cùng một exception**.

### Strictness không phải độ bao phủ nghiệp vụ

Test không có stubbing dư vẫn có thể sai:

```java
when(stock.hasStock("SKU-A", 2)).thenReturn(true);

// SUT có thể tính sai tổng tiền dù stub đã được dùng.
CheckoutReceipt receipt = sut.checkout(command);

// Nếu thiếu assertEquals(expectedTotal, receipt.totalVnd()),
// strict stubbing không tự phát hiện phép tính sai.
```

Stub “đã dùng” chỉ có nghĩa invocation đi qua cấu hình; không chứng minh **đầu ra của SUT** đúng hay dữ liệu lưu/phát đúng. Luôn giữ assertion và verification gắn với hợp đồng.

## 4. Nhận diện UnnecessaryStubbingException trong báo cáo lỗi

Một thông báo rút gọn thường có những thông tin kiểu:

```text
org.mockito.exceptions.misusing.UnnecessaryStubbingException:
Unnecessary stubbings detected.
Clean & maintainable test code requires zero unnecessary code.
Following stubbings are unnecessary:
  1. -> at CheckoutServiceTest.setUp(...:line)
  2. -> at CheckoutServiceTest.setUp(...:line)
```

Đây là **minh họa cấu trúc thông báo**, không phải log được trích nguyên văn từ một phiên bản cụ thể.

Hãy đọc:

1. **Vị trí file và dòng tạo stub:** thường là `@BeforeEach` hoặc helper thiết lập fixture.
2. **Test nào đang chạy:** ca validation, hết hàng hoặc failure có thể không chạm đến stub dành cho happy path.
3. **Đường đi thật của SUT:** có dừng ở `throw` hoặc `return` trước collaborator không?
4. **Cặp method + đối số:** một lời gọi phương thức giống tên nhưng argument khác chưa chắc sử dụng stub đó.
5. **Lifecycle:** `MockitoExtension` sẽ kiểm tra khi hoàn tất test; lỗi phát sinh sau Act không có nghĩa Mockito “đã gọi thêm” method.

**Không sửa bằng cách thêm `verify(...)`** cho một method mà SUT không gọi. Verify không tạo invocation hay biến stub thừa thành đã dùng; nó chỉ yêu cầu một interaction không tồn tại và làm test thất bại khác đi.

**Không sửa bằng cách gọi trực tiếp mock ở cuối test** chỉ để “tiêu thụ” stub:

```java
// PHẢN VÍ DỤ: không có giá trị kiểm thử nghiệp vụ.
stock.hasStock("SKU-A", 2); // Gọi thêm chỉ để stub có vẻ được dùng.
```

Hành vi đó che setup dư và làm test xác nhận mock thay vì SUT.

## 5. SUT Java 17: checkout có nhiều nhánh dừng sớm

Ta dùng `CheckoutService` có các boundary nhỏ để thấy rõ lúc nào một phản hồi Mockito thật sự cần thiết.

**Hợp đồng nghiệp vụ của ví dụ:**

1. `orderId` và `sku` không được null/trắng; `quantity` và `unitPriceVnd` phải dương.
2. Tính `totalVnd` bằng `Math.multiplyExact`; lỗi tràn số phải dừng trước khi gọi collaborator.
3. Kiểm tra tồn kho bằng `StockGateway.hasStock(sku, quantity)`. Nếu hết hàng, từ chối **trước khi thanh toán/lưu/phát sự kiện**.
4. Nếu còn hàng, gọi `PaymentGateway.authorize(orderId, totalVnd)`; chỉ chấp nhận authorization có `approved = true` và mã không trắng.
5. Tạo `CheckoutReceipt` chứa mã đơn, SKU, số lượng, tổng tiền và mã ủy quyền.
6. Yêu cầu `OrderStore.save(receipt)` rồi `OrderEventPublisher.publish(receipt)`; trả biên lai khi hoàn thành bình thường.
7. Nếu `save` ném lỗi đồng bộ, **không publish**; nếu publisher lỗi, service truyền lỗi và test không suy luận đã rollback thanh toán hoặc dữ liệu lưu.

Các loại dữ liệu là record thật; các dependency là interface để test mock. Có thể đặt mỗi top-level type vào một file Java riêng cùng package.

```java
record CheckoutCommand(
        String orderId,
        String sku,
        int quantity,
        long unitPriceVnd) {}

record PaymentAuthorization(
        String authorizationId,
        boolean approved) {}

record CheckoutReceipt(
        String orderId,
        String sku,
        int quantity,
        long totalVnd,
        String authorizationId) {}

interface StockGateway {
    boolean hasStock(String sku, int quantity);
}

interface PaymentGateway {
    PaymentAuthorization authorize(String orderId, long totalVnd);
}

interface OrderStore {
    void save(CheckoutReceipt receipt);
}

interface OrderEventPublisher {
    void publish(CheckoutReceipt receipt);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException() {
        super("Payment declined");
    }
}

final class CheckoutService {
    private final StockGateway stock;
    private final PaymentGateway payments;
    private final OrderStore store;
    private final OrderEventPublisher publisher;

    CheckoutService(
            StockGateway stock,
            PaymentGateway payments,
            OrderStore store,
            OrderEventPublisher publisher) {
        this.stock = stock;
        this.payments = payments;
        this.store = store;
        this.publisher = publisher;
    }

    CheckoutReceipt checkout(CheckoutCommand command) {
        validate(command);

        // Tính toán và xử lý tràn số trước mọi I/O.
        long totalVnd = Math.multiplyExact(
                (long) command.quantity(), command.unitPriceVnd());

        if (!stock.hasStock(command.sku(), command.quantity())) {
            throw new OutOfStockException(command.sku());
        }

        PaymentAuthorization auth =
                payments.authorize(command.orderId(), totalVnd);

        if (auth == null
                || !auth.approved()
                || auth.authorizationId() == null
                || auth.authorizationId().isBlank()) {
            throw new PaymentDeclinedException();
        }

        CheckoutReceipt receipt = new CheckoutReceipt(
                command.orderId(),
                command.sku(),
                command.quantity(),
                totalVnd,
                auth.authorizationId());

        store.save(receipt);
        publisher.publish(receipt);
        return receipt;
    }

    private static void validate(CheckoutCommand command) {
        if (command == null
                || command.orderId() == null
                || command.orderId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0
                || command.unitPriceVnd() <= 0) {
            throw new IllegalArgumentException("Invalid checkout");
        }
    }
}
```

Ví dụ này dành cho **unit test đồng bộ**. `PaymentGateway`, `OrderStore` và `OrderEventPublisher` là boundary mock; một lời gọi mock `save`/`publish` không chứng minh DB commit hay broker/consumer thực nhận message. Những hợp đồng hạ tầng phải được kiểm tra riêng ở tầng adapter/integration.

### Luồng đi qua các collaborator

```mermaid
flowchart TD
    A["checkout(command)"] --> B{"Dữ liệu hợp lệ?"}
    B -->|"Không"| V["IllegalArgumentException<br/>Không gọi mock"]
    B -->|"Có"| C["Math.multiplyExact"]
    C --> D{"Có tràn số?"}
    D -->|"Có"| O["ArithmeticException<br/>Không gọi mock"]
    D -->|"Không"| S["stock.hasStock"]
    S -->|"false"| F["OutOfStockException<br/>Không payment/store/publish"]
    S -->|"true"| P["payments.authorize"]
    P -->|"từ chối/lỗi"| R["PaymentDeclinedException / lỗi gateway<br/>Không store/publish"]
    P -->|"được chấp nhận"| ST["store.save"]
    ST -->|"lỗi"| SE["Truyền lỗi<br/>Không publish"]
    ST -->|"thành công"| PUB["publisher.publish"]
    PUB --> E["Trả CheckoutReceipt"]
```

**Đây là chìa khóa để hiểu strict stubbing:** một stub dành cho `payments.authorize(...)` sẽ không được dùng nếu flow dừng tại `validate`, `Math.multiplyExact` hoặc `stock.hasStock(...) == false`. Một stub của publisher thường không cần vì method trả `void` không làm gì theo mặc định của Mockito, trừ khi muốn kiểm tra lỗi cụ thể.

## 6. Phản ví dụ: “cho tiện” stub hết trong @BeforeEach

Một test legacy có thể bắt đầu như sau:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceWithBloatedSetupTest {
    @Mock StockGateway stock;
    @Mock PaymentGateway payments;
    @Mock OrderStore store;
    @Mock OrderEventPublisher publisher;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        sut = new CheckoutService(stock, payments, store, publisher);

        // Hai stub của nhánh thành công được cài cho MỌI test.
        when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
        when(payments.authorize("ORD-1", 300_000L))
                .thenReturn(new PaymentAuthorization(
                        "AUTH-1", true));
    }

    @Test
    void invalidInputFailsBeforeCallingCollaborators() {
        assertThrows(IllegalArgumentException.class,
                () -> sut.checkout(
                        new CheckoutCommand(
                                " ", "SKU-BAG", 2, 150_000L)));
    }
}
```

**Điều xảy ra:**

- `@BeforeEach` khai báo hai stub.
- `checkout(...)` nhận `orderId` trắng và ném `IllegalArgumentException` trước khi gọi stock/payment.
- Assertion `assertThrows` có thể **pass**.
- Đến bước kiểm tra strict stubbing cuối lượt test, hai stub không được dùng → Mockito có thể báo `UnnecessaryStubbingException`.

Đây không phải lý do để ép SUT phải gọi stock hoặc payment **trong nhánh input sai**. Thật ra một hành vi như vậy là **vi phạm hợp đồng validation**.

### Lỗi không nằm ở @BeforeEach tự thân

`@BeforeEach` vẫn rất phù hợp để tạo SUT và cấu hình những **đối tượng fixture không phải stubbing**, ví dụ `Clock.fixed`, test-data builder hoặc mock được tiêm. Vấn đề là dùng nó để khai báo **phản hồi mà không phải mọi test đều cần**.

Câu hỏi review hữu ích: “Nếu xóa dòng `when(...)` này khỏi `@BeforeEach`, những test nào thực sự đỏ vì thiếu dữ liệu?” Nếu chỉ một hoặc hai test sử dụng, đưa stub vào chính các test đó thường là lựa chọn tốt.

## 7. Refactor đầu tiên: giữ @BeforeEach sạch stubbing

Một fixture tối thiểu:

```java
@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock StockGateway stock;
    @Mock PaymentGateway payments;
    @Mock OrderStore store;
    @Mock OrderEventPublisher publisher;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // Chỉ khởi tạo SUT thật; không stub mặc định cho mọi nhánh.
        sut = new CheckoutService(stock, payments, store, publisher);
    }

    // Mỗi @Test sẽ khai báo các phản hồi của riêng mình.
}
```

Sau khi sửa, mỗi test đọc như một câu chuyện độc lập:

```java
// Test thành công:
when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
when(payments.authorize("ORD-1", 300_000L))
        .thenReturn(new PaymentAuthorization("AUTH-1", true));

// Test hết hàng:
when(stock.hasStock("SKU-BAG", 2)).thenReturn(false);

// Test input sai:
// Không cần stub collaborator nào.
```

Đây là **ba Arrange thay thế nhau trong ba test khác nhau**, không phải ba nhóm stubbing cần gộp lại. Cách tách này có ba lợi ích:

1. **Dễ đọc:** chỉ nhìn Arrange đã biết nhánh nào đang được kiểm tra.
2. **Dễ chẩn đoán:** lỗi ở test validation không phụ thuộc các stub thanh toán.
3. **Dễ bảo trì:** thêm hoặc xóa một collaborator không buộc chỉnh sửa mọi test nếu nó chỉ liên quan một nhánh.

## 8. Lớp test hoàn chỉnh: strict stubbing sạch theo từng kịch bản

Dưới đây là lớp JUnit 5 với tám test độc lập, dùng `MockitoExtension` và Java 17. Tất cả stub được đặt tại ca test cần chúng. SUT, record và interface ở mục 5 phải nằm cùng package với class test.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock StockGateway stock;
    @Mock PaymentGateway payments;
    @Mock OrderStore store;
    @Mock OrderEventPublisher publisher;

    @Captor ArgumentCaptor<CheckoutReceipt> savedReceiptCaptor;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // Không có stubbing thừa áp dụng cho mọi test.
        sut = new CheckoutService(stock, payments, store, publisher);
    }

    private static CheckoutCommand validCommand() {
        return new CheckoutCommand(
                "ORD-1", "SKU-BAG", 2, 150_000L);
    }

    private static CheckoutReceipt expectedReceipt() {
        return new CheckoutReceipt(
                "ORD-1", "SKU-BAG", 2, 300_000L, "AUTH-1");
    }

    @Test
    void validCheckoutUsesOnlyStubsItNeeds() {
        // Arrange: cả hai phản hồi thực sự được SUT đọc.
        when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
        when(payments.authorize("ORD-1", 300_000L))
                .thenReturn(new PaymentAuthorization(
                        "AUTH-1", true));

        // Act
        CheckoutReceipt receipt = sut.checkout(validCommand());

        // Assert kết quả độc lập với việc stub đã dùng.
        assertEquals(expectedReceipt(), receipt);

        verify(store).save(savedReceiptCaptor.capture());
        assertEquals(
                expectedReceipt(), savedReceiptCaptor.getValue());
        verify(publisher).publish(expectedReceipt());
    }

    @Test
    void invalidInputNeedsNoStubbing() {
        CheckoutCommand invalid = new CheckoutCommand(
                " ", "SKU-BAG", 2, 150_000L);

        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(invalid));

        assertEquals("Invalid checkout", error.getMessage());
        verifyNoInteractions(stock, payments, store, publisher);
    }

    @Test
    void outOfStockNeedsOnlyStockResponse() {
        when(stock.hasStock("SKU-BAG", 2)).thenReturn(false);

        OutOfStockException error = assertThrows(
                OutOfStockException.class,
                () -> sut.checkout(validCommand()));

        assertEquals("Out of stock: SKU-BAG", error.getMessage());
        verify(stock).hasStock("SKU-BAG", 2);
        verifyNoInteractions(payments, store, publisher);
    }

    @Test
    void paymentDeclinedDoesNotNeedStoreOrPublisherStub() {
        when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
        when(payments.authorize("ORD-1", 300_000L))
                .thenReturn(new PaymentAuthorization(
                        "DECLINED", false));

        PaymentDeclinedException error = assertThrows(
                PaymentDeclinedException.class,
                () -> sut.checkout(validCommand()));

        assertEquals("Payment declined", error.getMessage());
        verify(payments).authorize("ORD-1", 300_000L);
        verifyNoInteractions(store, publisher);
    }

    @Test
    void paymentFailurePropagatesWithoutSaving() {
        IllegalStateException failure =
                new IllegalStateException("Gateway unavailable");

        when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
        when(payments.authorize("ORD-1", 300_000L))
                .thenThrow(failure);

        IllegalStateException actual = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(validCommand()));

        assertSame(failure, actual);
        verifyNoInteractions(store, publisher);
    }

    @Test
    void storeFailureDoesNotNeedPublisherStubbing() {
        IllegalStateException failure =
                new IllegalStateException("Storage unavailable");

        when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
        when(payments.authorize("ORD-1", 300_000L))
                .thenReturn(new PaymentAuthorization(
                        "AUTH-1", true));

        // Chỉ test này cần hành vi ném lỗi của store void.
        doThrow(failure)
                .when(store).save(expectedReceipt());

        IllegalStateException actual = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(validCommand()));

        assertSame(failure, actual);
        verify(store).save(expectedReceipt());
        verifyNoInteractions(publisher);
    }

    @Test
    void publisherFailureDoesNotNeedExtraStubs() {
        IllegalStateException failure =
                new IllegalStateException("Publisher unavailable");

        when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
        when(payments.authorize("ORD-1", 300_000L))
                .thenReturn(new PaymentAuthorization(
                        "AUTH-1", true));
        doThrow(failure)
                .when(publisher).publish(expectedReceipt());

        IllegalStateException actual = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(validCommand()));

        assertSame(failure, actual);
        verify(store).save(expectedReceipt());
        verify(publisher).publish(expectedReceipt());
    }

    @Test
    void arithmeticOverflowStopsBeforeAnyCollaborator() {
        CheckoutCommand oversized = new CheckoutCommand(
                "ORD-OVERFLOW",
                "SKU-BIG",
                2,
                Long.MAX_VALUE);

        assertThrows(ArithmeticException.class,
                () -> sut.checkout(oversized));

        verifyNoInteractions(stock, payments, store, publisher);
    }
}
```

### Đọc các test theo số lượng stubbing thực sự cần

| Kịch bản | Stub stock | Stub payment | Stub store | Stub publisher |
| --- | --- | --- | --- | --- |
| Checkout thành công | `true` | Authorization hợp lệ | Không | Không |
| Input sai | Không | Không | Không | Không |
| Hết hàng | `false` | Không | Không | Không |
| Thanh toán từ chối | `true` | Authorization bị từ chối | Không | Không |
| Lỗi gateway | `true` | `thenThrow(failure)` | Không | Không |
| Lỗi lưu | `true` | Authorization hợp lệ | `doThrow(failure)` | Không |
| Lỗi publisher | `true` | Authorization hợp lệ | Không | `doThrow(failure)` |
| Tràn số | Không | Không | Không | Không |

**Lưu ý quan trọng về Mockito mặc định:** với phương thức `boolean` chưa stub, một mock thông thường có thể trả `false`. Test “hết hàng” có thể chạy khi bỏ `when(stock...).thenReturn(false)`, nhưng điều đó khiến Arrange không thể hiện rõ dữ kiện “gateway báo hết hàng”. Giữ **stub được sử dụng** để diễn đạt tình huống là hợp lệ; strict stubbing không bắt bạn tối giản đến mức làm mất ngữ nghĩa của test.

Tương tự, không cần `doNothing().when(store).save(...)` trong ca thành công: phương thức `void` trên mock thông thường đã không thực thi I/O thật. Việc thêm `doNothing` không làm test “an toàn” hơn và có thể trở thành cấu hình dư trong những nhánh không gọi `save`.

## 9. UnnecessaryStubbingException khác WantedButNotInvoked như thế nào?

Hai lỗi có thể cùng xảy ra trong một bộ test nhưng **đối tượng kiểm tra khác nhau**:

| Câu hỏi | Strict stubbing | Verification |
| --- | --- | --- |
| Trọng tâm | Một phản hồi được khai báo có được **sử dụng** không? | Một lời gọi được mong đợi có **xảy ra đúng số lần/đối số** không? |
| Điểm viết code | `when(...).thenReturn(...)`, `doReturn(...)`, `doThrow(...)`. | `verify(mock).call(...)`, `times(n)`, `never()`. |
| Ví dụ lỗi | `UnnecessaryStubbingException`. | `WantedButNotInvoked`, `TooManyActualInvocations`, `TooFewActualInvocations`. |
| Tình huống | Stub payment nhưng nhánh validation dừng trước payment. | Test yêu cầu publish nhưng SUT không publish. |
| Cách sửa | Bỏ/chuyển stub thừa hoặc điều chỉnh setup đúng kịch bản. | Kiểm tra hợp đồng, argument, nhánh và thời điểm verify. |

Một stub có thể **đã được sử dụng** nhưng verification vẫn fail:

```java
when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);

sut.checkout(validCommand());

// Ví dụ test yêu cầu sai số lần, dù stub stock đã được dùng.
verify(stock, times(2)).hasStock("SKU-BAG", 2);
```

Đây là trích đoạn: để SUT checkout thành công còn cần stub payment như ở lớp test đầy đủ. Mục đích là chỉ ra rằng **đã dùng stub** không đồng nghĩa một yêu cầu `times(2)` là đúng.

Ngược lại, một test có thể **không viết verify cho stock** nhưng stub vẫn đã được dùng vì SUT gọi `hasStock(...)`. Không nên thêm verification thừa chỉ để tránh cảnh báo strictness.

## 10. Không phải cứ thiếu invocation là UnnecessaryStubbingException

Ba trường hợp dễ nhầm:

**A — Stub không bao giờ được chạm đến:**

```java
when(payments.authorize("ORD-1", 300_000L))
        .thenReturn(new PaymentAuthorization("AUTH-1", true));

assertThrows(IllegalArgumentException.class,
        () -> sut.checkout(
                new CheckoutCommand(" ", "SKU-BAG", 2, 150_000L)));
```

Payment không được gọi vì input sai → đây là tình huống điển hình của **unused stubbing**.

**B — Có lời gọi cùng method nhưng đối số khác:**

```java
when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);

// SUT lại gọi stock.hasStock("SKU-OTHER", 2).
```

Có thể có **argument mismatch** trong strict mode; tùy cách stub và đường đi, Mockito có thể phát hiện `PotentialStubbingProblem` hoặc ghi nhận stub ban đầu không dùng. Hãy xem **argument thực tế** và root cause. Đừng xóa stub để che lỗi mapping SKU nếu SKU phải được giữ nguyên.

**C — Method được gọi nhưng test verify không đúng đối số:**

```java
verify(stock).hasStock("SKU-OTHER", 2);
```

Nếu SUT chỉ gọi `hasStock("SKU-BAG", 2)`, đây là **verification mismatch**. Không nên xử lý bằng `lenient()` vì vấn đề nằm ở expectation của `verify` hoặc dữ liệu mà SUT đã truyền.

### Bảng chẩn đoán nhanh

| Dấu hiệu | Câu hỏi nên hỏi | Hướng sửa thường đúng |
| --- | --- | --- |
| `UnnecessaryStubbingException` | Ai thực sự dùng dòng stub được chỉ ra? | Bỏ stub thừa hoặc chuyển vào test cần nó. |
| `PotentialStubbingProblem` | Đối số SUT gọi có khớp stub đã khai báo không? | Sửa mapping/test data, hoặc chọn cách stub đúng ngữ cảnh. |
| `WantedButNotInvoked` | SUT có đi tới interaction được verify không? | Kiểm tra nhánh, đối số, mock instance hoặc callback. |
| `TooManyActualInvocations` | Có retry, vòng lặp, duplicate side effect không? | Sửa logic hoặc kỳ vọng số lần theo hợp đồng. |
| `UnfinishedStubbingException` | Lời gọi `when(...)` có hoàn thiện `thenReturn/thenThrow` không? | Hoàn chỉnh cú pháp stubbing. |
| `InvalidUseOfMatchersException` | Có trộn matcher với giá trị thô không? | Dùng `eq(...)` cho đối số cần chính xác. |
| `NotAMockException` | Đang stub/verify object thật thay vì mock không? | Kiểm tra fixture và API. |

## 11. Refactor đúng mức: bỏ stub thừa nhưng giữ assertion nghiệp vụ

Khi dọn một test legacy, cần phân biệt **bỏ cấu hình không sử dụng** với **bỏ kiểm tra có ý nghĩa**.

Phản ví dụ:

```java
@Test
void outOfStock() {
    when(stock.hasStock("SKU-BAG", 2)).thenReturn(false);

    // Không cần dòng này vì payment không được gọi khi hết hàng:
    when(payments.authorize("ORD-1", 300_000L))
            .thenReturn(new PaymentAuthorization("AUTH-1", true));

    assertThrows(OutOfStockException.class,
            () -> sut.checkout(validCommand()));
}
```

Cách sửa:

```java
@Test
void outOfStock() {
    when(stock.hasStock("SKU-BAG", 2)).thenReturn(false);

    assertThrows(OutOfStockException.class,
            () -> sut.checkout(validCommand()));

    verify(stock).hasStock("SKU-BAG", 2);
    verifyNoInteractions(payments, store, publisher);
}
```

**Lợi ích không chỉ là test xanh:** test sau còn làm rõ rằng **không được thanh toán/lưu/phát khi hết hàng**. Nhưng `verifyNoInteractions(...)` được thêm vì đó là hợp đồng nghiệp vụ, **không phải điều kiện của strict stubbing**.

Hãy giữ các assertion về kết quả, exception và side effect quan trọng. Strictness không yêu cầu xóa verification hoặc bỏ test negative path.

## 12. Sử dụng helper given... mà không mang theo stub dư

Một test suite lớn có nhiều test thành công cần cùng phản hồi của gateway. Ta không nhất thiết lặp một khối năm dòng trong mọi test; có thể đặt **helper có chủ đích**:

```java
private void givenStockAvailable(String sku, int quantity) {
    when(stock.hasStock(sku, quantity)).thenReturn(true);
}

private void givenPaymentApproved(
        String orderId,
        long totalVnd,
        String authorizationId) {
    when(payments.authorize(orderId, totalVnd))
            .thenReturn(new PaymentAuthorization(
                    authorizationId, true));
}
```

Trong test thành công:

```java
givenStockAvailable("SKU-BAG", 2);
givenPaymentApproved("ORD-1", 300_000L, "AUTH-1");

CheckoutReceipt actual = sut.checkout(validCommand());

assertEquals(expectedReceipt(), actual);
```

Trong test validation:

```java
// Không gọi bất kỳ helper given... nào.
assertThrows(IllegalArgumentException.class,
        () -> sut.checkout(
                new CheckoutCommand(" ", "SKU-BAG", 2, 150_000L)));
```

**Nguyên tắc:** helper `given...` nên mô tả **một phản hồi cụ thể** mà test chủ động chọn. Tránh helper `setUpEverythingForCheckout()` luôn stub cả stock, payment, store và publisher rồi buộc các test dọn phần thừa.

### Helper không tự động chữa excessive coupling

Nếu mỗi test vẫn phải gọi mười helper trước Act, hãy xem có đang mock những **đối tượng dữ liệu** như DTO, record, getter, mapper hay collection hay không. Những thành phần ấy thường nên dùng **dữ liệu thật/test-data builder**, không cần stubbing. Helper chỉ làm gọn cú pháp; nó không thay thế việc lựa chọn test double phù hợp.

## 13. Stub trong @BeforeEach: khi nào vẫn có thể chấp nhận?

Không có luật rằng **mọi `when(...)` trong `@BeforeEach` đều sai**. Nếu **tất cả** test trong class thực sự đi qua cùng một collaborator và cùng phản hồi, một stub chung có thể được dùng ở mỗi lượt test.

Ví dụ một lớp **chỉ** kiểm tra các biến thể thành công sau khi stock luôn sẵn có có thể cân nhắc:

```java
@BeforeEach
void setUp() {
    sut = new CheckoutService(stock, payments, store, publisher);
    when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
}
```

Nhưng phải giữ lời hứa đó: khi thêm test validation hoặc hết hàng vào cùng class, stub chung sẽ thành dư hoặc sai tình huống. Vì vậy cách **ít bất ngờ** hơn trong đa số suite là khởi tạo SUT trong `@BeforeEach` và khai báo stub ngay tại test.

### Khi dùng @Nested

JUnit Jupiter `@Nested` có thể gom những test chung một **bối cảnh nghiệp vụ**. Nhưng không nên tạo cấu trúc nested nhiều tầng chỉ để trốn strictness. Một `@BeforeEach` của outer class vẫn chạy cho các test nested, nên stub ở đó có thể vẫn thừa đối với nhánh nested khác.

Nếu chọn `@Nested`, hãy đặt helper/stub ở **phạm vi nhỏ nhất** mà tất cả test con thực sự sử dụng. Đọc lại lifecycle để tránh setup chạy ở ngữ cảnh ngoài ý muốn.

## 14. lenient(): ngoại lệ có chủ đích, không phải cách sửa đầu tiên

Mockito cho phép cấu hình **lenient stubbing ở cấp từng stub**:

```java
import static org.mockito.Mockito.lenient;

lenient()
        .when(featureFlags.enabled("EXPERIMENTAL"))
        .thenReturn(true);
```

Đây là snippet minh họa với interface/biến `featureFlags` thuộc một ví dụ khác. Một stub lenient có thể không bị kiểm tra theo các quy tắc strictness dành cho unused stubbing/argument mismatch. Điều này hữu ích **hiếm khi** một fixture thực sự phải khai báo hành vi **tùy chọn** trong nhiều đường đi mà việc tách setup không khả thi.

Nhưng lenient cũng có thể che:

- Code không còn hỏi feature flag dù hợp đồng yêu cầu.
- Một branch đã không được thực thi do regression.
- Argument key bị đổi nhưng test vẫn tiếp tục với default answer.
- Setup cũ không còn cần thiết sau refactor.

**Thứ tự ưu tiên sửa:**

1. **Xóa stub không dùng** nếu không còn kịch bản nào cần.
2. **Chuyển stub về test cần dùng**.
3. **Tách helper/fixture** theo bối cảnh nghiệp vụ nếu cần tái sử dụng.
4. **Chỉ dùng `lenient` cục bộ** khi có lý do được ghi rõ và xác định được rủi ro.

Không áp dụng `lenient` cho tất cả stubs chỉ vì bộ test legacy có nhiều cảnh báo. Đó là cách tắt tín hiệu thay vì dọn rác cấu hình.

### Nới strictness ở mức test class: vì sao cần thận trọng?

Mockito JUnit Jupiter hỗ trợ cấu hình strictness ở cấp class qua `@MockitoSettings`:

```java
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

// Ví dụ một cấu hình ít nghiêm ngặt hơn:
@MockitoSettings(strictness = Strictness.LENIENT)
class LegacyCheckoutTest {
    // ...
}
```

Đây là trích đoạn **chỉ minh họa annotation**, không phải khuyến nghị cho `CheckoutServiceTest` ở mục 8. Nó nới kiểm tra rộng cho nhiều stub trong class, làm giảm khả năng tìm setup dư ở các test về sau.

Nếu một test buộc phải dùng một fixture có thể truy cập theo nhiều đường, nên **ghi lý do cụ thể ngay cạnh dòng `lenient()`** và xem xét bỏ nó khi fixture được refactor. Việc thêm annotation lenient toàn class để sửa một dòng stub thừa thường không cân xứng.

## 15. Khi strict stubbing phát hiện argument mismatch

Giả sử test khai báo:

```java
when(stock.hasStock("SKU-BAG", 2))
        .thenReturn(true);
```

Nhưng SUT thực tế lại gọi:

```java
stock.hasStock("SKU-BAG", 3);
```

Nếu số lượng phải giữ nguyên, đây là lỗi nghiệp vụ **cần được phát hiện**. Strict mode có thể phát ra `PotentialStubbingProblem` trong bối cảnh phù hợp, hoặc phản hồi mặc định khiến SUT đi nhánh khác và stub cũ bị xem là không dùng.

Cách chẩn đoán:

1. Kiểm tra `CheckoutCommand.quantity()` thật được truyền vào SUT.
2. Đối chiếu method và argument trong thông báo Mockito.
3. Đừng đổi bừa sang `anyInt()` nếu quantity là yêu cầu nghiệp vụ.
4. Nếu muốn cho phép một tập argument nhất định, dùng matcher **có điều kiện** phù hợp với hợp đồng và assertion kèm theo.
5. Nếu một test cần nhiều lời gọi cùng method với đối số khác nhau, stub rõ từng trường hợp cần thiết.

Ví dụ matcher có chủ đích:

```java
import static org.mockito.ArgumentMatchers.eq;

when(stock.hasStock(eq("SKU-BAG"), eq(2)))
        .thenReturn(true);
```

Trong một invocation có matcher, các tham số còn lại cũng nên dùng matcher tương ứng. Tuy nhiên, dùng giá trị cụ thể `hasStock("SKU-BAG", 2)` khi không cần matcher đã **rõ và chính xác**.

### Khi có nhiều stubbing cùng method

Một test có thể vô tình khai báo:

```java
when(stock.hasStock("SKU-BAG", 2)).thenReturn(false);
when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
```

Đây là một dạng **khai báo chồng chéo**: dòng đầu bị dòng sau thay nghĩa trong kịch bản, khiến người đọc khó hiểu giả định nào có hiệu lực. Tùy cách Mockito ghi nhận việc stub nhiều lần, biểu hiện strictness có thể khác nhau; không dùng việc “có/không ném UnnecessaryStubbingException” làm tiêu chí duy nhất để quyết định giữ cả hai.

Nếu cần hai phản hồi cho **hai invocation liên tiếp** vì chính sách retry:

```java
when(stock.hasStock("SKU-BAG", 2))
        .thenReturn(false, true);
```

Nhưng chỉ làm vậy khi **SUT thực sự có hợp đồng gọi lại** phương thức đó; `CheckoutService` trong ví dụ chỉ kiểm tra tồn kho một lần nên không nên tạo kịch bản retry giả.

Với spy, `when(spy.method())` có thể gọi method thật trong Arrange. Khi cần tránh side effect, `doReturn(value).when(spy).method()` thường phù hợp hơn. Đây là vấn đề **spy invocation khi stubbing**, khác với unused stubbing.

## 16. Một test có thể cần stubbing “trả mặc định” nhưng vẫn rõ ý đồ

Mockito có default answers cho các kiểu dữ liệu cơ bản:

| Kiểu giá trị trả về | Phản hồi mặc định thường gặp với mock không stub |
| --- | --- |
| `boolean` | `false` |
| `int`/`long` | `0` |
| Object thông thường | `null`, trừ một số kiểu được Mockito xử lý đặc biệt |
| Collection/Optional/Stream trong cấu hình mặc định hiện đại | Có thể trả đối tượng rỗng theo loại và phiên bản; không giả định mọi thư viện luôn trả `null` |
| `void` | Không chạy implementation I/O thật; trả bình thường trừ khi được cấu hình khác |

**Không nên dựa vào default answer nếu nó che dữ liệu quyết định hành vi**:

```java
@Test
void outOfStockNeedsOnlyStockResponse() {
    when(stock.hasStock("SKU-BAG", 2)).thenReturn(false);

    assertThrows(OutOfStockException.class,
            () -> sut.checkout(validCommand()));
}
```

Stub `false` này **được sử dụng** và có ý nghĩa tài liệu: khi stock báo hết, SUT phải dừng. Nó không phải “thừa” chỉ vì default boolean cũng là `false`.

Ngược lại, `doNothing().when(publisher).publish(...)` trong hầu hết happy-path test là không cần thiết nếu test không muốn mô phỏng tác dụng đặc biệt của publisher; hãy dùng `verify(publisher).publish(expected)` sau Act thay vì khai báo hành vi void thừa.

### Không mock dữ liệu chỉ để có thứ cho strict stubbing kiểm tra

`CheckoutCommand`, `PaymentAuthorization` và `CheckoutReceipt` là record thật. Mock cả các record hoặc getter làm tăng số stub vô ích, khiến test gắn vào cấu trúc object. Hãy dùng constructor, factory hoặc test-data builder cho dữ liệu; mock **collaborator mang hành vi**.

## 17. Strict stubbing và tương tác "vừa đủ"

Một hiểu nhầm phổ biến là “strict thì phải verify mọi method của mock”. Không đúng. Mockito strict stubbing không biến mọi tương tác không được verify thành lỗi theo cách của strict mock trong một số thư viện khác.

Trong test thành công ở mục 8, các câu sau đã khá đủ:

```java
assertEquals(expectedReceipt(), actual);
verify(store).save(expectedReceipt());
verify(publisher).publish(expectedReceipt());
```

Bạn **có thể** thêm `verify(stock).hasStock("SKU-BAG", 2)` nếu chính sách bắt buộc kiểm tra stock và đang cần bảo vệ điều đó. Nhưng không nhất thiết thêm:

```java
verifyNoMoreInteractions(stock, payments, store, publisher);
```

chỉ để “cho nghiêm”. Một refactor hợp lệ có thể thêm phép đọc phụ trợ mà không thay đổi tính đúng của checkout. Nếu cấm mọi tương tác bổ sung là **hợp đồng**, hãy dùng verification âm tính phù hợp; nếu không, oververification làm test dễ vỡ.

### Các tương tác âm tính có giá trị cao

- Input sai → `verifyNoInteractions(stock, payments, store, publisher)`.
- Hết hàng → `verifyNoInteractions(payments, store, publisher)`.
- Payment từ chối → `verifyNoInteractions(store, publisher)`.
- Store lỗi → `verifyNoInteractions(publisher)`.

Đây là các ràng buộc nghiệp vụ cụ thể, có tác dụng bảo vệ trước các I/O không nên xảy ra; không phải sản phẩm phụ của strictness.

## 18. Hạn chế của verifyNoMoreInteractions dưới STRICT_STUBS

Mockito có sự hỗ trợ đặc biệt liên quan việc **xác minh các invocation đã được stub** trong chế độ strict, nhất là khi test dùng `verifyNoMoreInteractions(...)`. Cách xử lý chính xác phụ thuộc version/lifecycle, nhưng ý tưởng là tránh buộc test phải lặp lại verification cho những lời gọi chỉ đọc dữ liệu mà đã có stubbing.

Từ góc độ bảo trì, hai quy tắc vẫn quan trọng:

1. **Đừng mặc định dùng `verifyNoMoreInteractions`** cho mọi mock. Nó có thể khóa những lời gọi không thuộc hợp đồng và làm test đỏ khi refactor.
2. **Đừng cho rằng strict stubbing là công cụ bắt mọi interaction dư**. Nó quản lý những stubbing và một số quy tắc invocation, không thay thế việc phát biểu “không được charge hai lần” hay “không được publish khi payment fail”.

Nếu phải xác minh không có lời gọi khác vì lý do nghiệp vụ, hãy viết test có diễn giải rõ và kiểm tra bằng API verification phù hợp, thay vì dựa vào strictness như một “bức tường tự động” mơ hồ.

## 19. @ParameterizedTest: mỗi invocation cần đúng stubbing của nó

Các parameterized tests có thể làm lộ setup dư. Mỗi bộ dữ liệu là một tình huống riêng; không phải tất cả đều đi qua những collaborator giống nhau.

Một ca success-only có thể dùng `@CsvSource` mà không tạo stub không dùng:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutAmountParameterizedTest {
    @Mock StockGateway stock;
    @Mock PaymentGateway payments;
    @Mock OrderStore store;
    @Mock OrderEventPublisher publisher;

    @ParameterizedTest(name = "{0} x {1} = {3}")
    @CsvSource({
            "SKU-BAG, 2, 150000, 300000",
            "SKU-MUG, 3, 40000, 120000",
            "SKU-BOOK, 1, 99000, 99000"
    })
    void computesAmountsWithOnlyUsedStubs(
            String sku,
            int quantity,
            long unitPriceVnd,
            long expectedTotalVnd) {

        CheckoutCommand command = new CheckoutCommand(
                "ORD-PARAM", sku, quantity, unitPriceVnd);

        when(stock.hasStock(sku, quantity))
                .thenReturn(true);
        when(payments.authorize("ORD-PARAM", expectedTotalVnd))
                .thenReturn(new PaymentAuthorization(
                        "AUTH-PARAM", true));

        CheckoutService sut = new CheckoutService(
                stock, payments, store, publisher);

        CheckoutReceipt actual = sut.checkout(command);

        assertEquals(expectedTotalVnd, actual.totalVnd());
        assertEquals("AUTH-PARAM", actual.authorizationId());
    }
}
```

Ở đây mỗi invocation **đi qua cả hai stub** nên strict stubbing không xem chúng là unused. Test input sai hoặc out-of-stock cần assertion/stubbing khác hẳn; hãy tách chúng thành `@Test` hoặc các nhóm parameterized riêng thay vì nhồi tất cả vào một source rồi dùng `lenient()`.

**Đừng tính kỳ vọng từ chính helper production** khi viết bảng dữ liệu: expected total trong `@CsvSource` là số đã xác định từ ví dụ nghiệp vụ, không phải giá trị tự tính bằng method của SUT.

## 20. Strict stubbing với @BeforeEach, @TestInstance và parallel test

JUnit Jupiter thông thường tạo một instance test mới theo mỗi test method; `MockitoExtension` quản lý mock theo vòng đời đó. Một vài lưu ý khi refactor fixture:

- **`@BeforeEach` gọi cho mỗi lượt test**, kể cả case validation/out-of-stock; đó là lý do stub happy path trong setup dễ thành dư.
- **`@TestInstance(PER_CLASS)`** làm thay đổi vòng đời instance test, nhưng không phải cách sửa unused stubbing. Nó còn có thể đưa state mutable vào vùng chia sẻ.
- **Parameterized test invocation** có fixture/lifecycle riêng; kiểm tra stubbing theo từng bộ dữ liệu.
- **Mock tĩnh/shared mutable** giữa các test có thể khiến lịch sử tương tác và setup khó tin cậy, đặc biệt chạy song song; ưu tiên mock mới cho từng test.
- **Không `reset(mock)` trong lúc async callback còn chạy** để che verification hay làm “sạch” stubbing; reset xóa cả cấu hình và history.
- **`clearInvocations(mock)`** giữ stubbing nhưng xóa history invocation; nó cũng không thay cho việc xóa stub không còn cần.

Nếu một test chỉ pass khi chạy riêng và fail khi chạy cả suite, đừng đổi strictness ngay. Hãy xem shared fixture, listener đăng ký lặp, worker chưa hoàn tất hoặc dependency thật rò trạng thái.

## 21. Test bất đồng bộ: stub được dùng khác callback đã chạy

Với API trả `CompletableFuture`, cần phân biệt hai thời điểm:

1. SUT gọi method mock trả future, ví dụ `gateway.fetch()` → **stub đã được dùng**.
2. Future hoàn tất, callback bên SUT thực thi và gọi mock khác → **tác dụng phụ có thể xảy ra muộn**.

Ví dụ riêng về một gateway bất đồng bộ:

```java
import java.util.concurrent.CompletableFuture;

interface AsyncStockGateway {
    CompletableFuture<Boolean> hasStock(String sku);
}

// Trong test đã tạo mock gateway và SUT:
CompletableFuture<Boolean> pending = new CompletableFuture<>();
when(asyncStock.hasStock("SKU-BAG")).thenReturn(pending);

// Khi SUT gọi asyncStock.hasStock(...), stub được sử dụng.
// Dù pending vẫn chưa complete, không có nghĩa stub là unused.
```

Nếu test dùng `verify(publisher)` quá sớm, Mockito có thể báo thiếu interaction dù `asyncStock` stub đã được dùng. Đó là **sai thời điểm verification**, không phải `UnnecessaryStubbingException`.

Ngược lại, nếu input sai khiến SUT không gọi `asyncStock.hasStock(...)`, stub có thể thực sự thừa. Hãy **đọc đường đi SUT**, không dựa vào chữ “async” để giải thích mọi cảnh báo.

Tránh `Thread.sleep(...)` tùy ý. Trong unit test, dùng `new CompletableFuture<>()` rồi `complete(...)`/`completeExceptionally(...)` để chủ động thời điểm; nếu callback dùng executor, chờ stage kết quả hoặc điều khiển executor. Chỉ verify sau khi đạt điểm hoàn tất phù hợp với hợp đồng.

## 22. MockitoSession khi không dùng MockitoExtension

Trong JUnit 5, cách đơn giản nhất là `@ExtendWith(MockitoExtension.class)`. Nhưng trong một test harness không dùng extension hoặc đang chuyển đổi từ code legacy, Mockito có thể quản lý strict stubbing qua `MockitoSession`.

Ví dụ một khung lifecycle thay thế:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.mockito.Mock;
import org.mockito.Mockito;
import org.mockito.MockitoSession;
import org.mockito.quality.Strictness;

class SessionManagedTest {
    @Mock StockGateway stock;

    private MockitoSession session;

    @BeforeEach
    void before() {
        session = Mockito.mockitoSession()
                .initMocks(this)
                .strictness(Strictness.STRICT_STUBS)
                .startMocking();
    }

    @AfterEach
    void after() {
        session.finishMocking();
    }

    // Các @Test có thể gọi SUT với stock mock này.
}
```

Đây là **ví dụ khung quản lý Mockito**, không phải một lớp test hoàn chỉnh có Act/assert. `finishMocking()` là nơi thực hiện kiểm tra lifecycle của session. Không dùng đồng thời `MockitoSession` và `MockitoExtension` một cách tùy tiện vì có thể khởi tạo/đóng cùng các mock theo những đường lifecycle chồng chéo.

**Đừng bỏ `finishMocking()`** chỉ để làm mất cảnh báo unused stubbing. Nếu muốn giữ kiểm soát chất lượng, phải hoàn tất phiên mock đúng cách và xử lý các stub thừa.

## 23. Mockito strict stubbing khác strict mock của EasyMock

Các thư viện test double có những khái niệm “strict” không đồng nghĩa:

| Hệ công cụ | Ý tưởng nghiêm ngặt điển hình | Có đồng nghĩa STRICT_STUBS của Mockito? |
| --- | --- | --- |
| **Mockito `STRICT_STUBS`** | Tìm stub không dùng, có thể kiểm tra mismatch theo bối cảnh. | Là chủ đề chính của bài. |
| **EasyMock strict mock** | Giữ thứ tự invocation theo expectation đã record trên mock/control. | **Không.** Kiểm tra thứ tự là mục tiêu khác. |
| **jMock Expectations + Sequence** | Mô tả kỳ vọng và thứ tự các tương tác cần thiết. | **Không.** Đặt hợp đồng trước khi Act và verify context. |
| **JUnit assertions** | Kiểm tra kết quả/exception. | Bổ sung, không thay thế strictness. |

Một test Mockito có `STRICT_STUBS` nhưng chưa `verify(publisher)` có thể bỏ lọt việc SUT không phát biên lai nếu test không assert tác dụng phụ đó. Một test EasyMock/jMock với expectation sai cũng có thể quá ràng buộc implementation dù phát hiện nhiều lời gọi.

**Chất lượng test không đến từ nhãn “strict”**, mà từ việc mô tả đúng hợp đồng, dùng test double đúng ranh giới và không khai báo hành vi dư.

## 24. Cách xử lý một tập test legacy có nhiều cảnh báo

Giả sử một module có hàng trăm test, và `@BeforeEach` thường ghi sẵn nhiều stubbing:

```java
@BeforeEach
void setUp() {
    // Cấu hình chung cho mọi kịch bản.
    when(config.enabled()).thenReturn(true);
    when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
    when(payments.authorize("ORD-1", 300_000L))
            .thenReturn(new PaymentAuthorization(
                    "AUTH-1", true));
}
```

Nếu hai phần ba test không đi qua payment, một cách refactor an toàn là:

1. **Phân loại test theo đường đi:** validation, success, out-of-stock, payment-failed, store-failed, publisher-failed.
2. **Di chuyển từng stub** ra khỏi setup chung, đặt tại các test đang dùng.
3. **Giữ nguyên assertion kết quả và tương tác quan trọng** trong bước đầu để không thay đổi hợp đồng cùng lúc với setup.
4. **Chạy từng nhóm test qua lifecycle strict** và đọc vị trí những stub vẫn chưa dùng.
5. **Xem lại helper**: nếu 10 test dùng cùng mẫu, tạo `givenStockAvailable(...)`/`givenPaymentApproved(...)` và gọi một cách tường minh.
6. **Xóa stub chết** mà không có ca test nào còn dùng.
7. **Kiểm tra dữ liệu**: có đang mock DTO hoặc call chain chỉ để đưa SUT đi qua getter không?
8. **Chỉ tách SUT/adapter** nếu đồ thị mock quá phức tạp do thiết kế production, không refactor tràn lan khi một thay đổi nhỏ đủ.
9. **Tránh cùng lúc nới matcher/times**: giữ nguyên khả năng phát hiện regression.
10. **Ghi giải thích** trong PR: “di chuyển hai stubs từ `@BeforeEach` sang ba test success, bỏ stubbing không dùng ở validation”.

Bài học này không yêu cầu thực thi Gradle hay sửa dự án: quy trình là hướng dẫn thực hành để người học áp dụng trong codebase của mình.

### Một cách đọc diff tốt

**Trước:**

```java
@BeforeEach
void setUp() {
    sut = new CheckoutService(stock, payments, store, publisher);
    when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
    when(payments.authorize("ORD-1", 300_000L))
            .thenReturn(new PaymentAuthorization("AUTH-1", true));
}
```

**Sau:**

```java
@BeforeEach
void setUp() {
    sut = new CheckoutService(stock, payments, store, publisher);
}

@Test
void successfulCheckout() {
    when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
    when(payments.authorize("ORD-1", 300_000L))
            .thenReturn(new PaymentAuthorization("AUTH-1", true));

    // Act + assert nghiệp vụ.
}
```

**Không nên:** bỏ hẳn test validation/hết hàng vì muốn suite sạch cảnh báo. Mục tiêu là **test rõ hơn và vẫn kiểm tra đủ behavior**, không phải giảm số test.

## 25. Những phản xạ sai khi gặp UnnecessaryStubbingException

| Phản xạ | Vì sao gây hại | Cách tốt hơn |
| --- | --- | --- |
| “Đổi toàn bộ class sang `LENIENT`.” | Mất khả năng phát hiện setup thừa/sai đối số về sau. | Xóa hoặc di chuyển stub được báo. |
| “Thêm `verify(mock).method(...)`.” | Không tạo ra invocation nếu SUT chưa gọi. | Xem test có cần method đó không. |
| “Gọi mock trực tiếp ở cuối test để dùng stub.” | Test kiểm tra mock, không kiểm tra SUT. | Bỏ stub hoặc đưa nó vào nhánh cần thiết. |
| “Đổi `when(stock(...))` thành matcher `any()`.” | Có thể che bug truyền SKU/quantity sai. | Giữ điều kiện chính xác; sửa dữ liệu hoặc code. |
| “Mock cả dữ liệu và getter.” | Tăng stubbing và phụ thuộc cấu trúc. | Dùng record/value object/test-data builder. |
| “Cứ stub `doNothing` cho void để an toàn.” | Thường thừa; mặc định void mock không gọi I/O thật. | Chỉ `doThrow` khi test lỗi, `verify` khi cần tương tác. |
| “Reset mock để Mockito quên.” | Xóa stubbing/history, che triệu chứng; làm test khó hiểu. | Mock mới mỗi test, lifecycle đúng. |
| “Bỏ `assertThrows` để nhánh đi qua stub.” | Làm mất test validation/exception cần bảo vệ. | Giữ negative test và bỏ stubbing thừa. |
| “Bật WARN rồi không đọc log.” | Cảnh báo tồn tại nhưng không ai xử lý. | Dọn dần theo nhóm, giữ mục tiêu trở về strict. |
| “Mọi stub không được dùng đều là bug production.” | Test setup cũng có thể khai báo quá nhiều. | Đối chiếu hợp đồng trước khi thay SUT. |

## 26. Phân biệt dọn stubbing và dọn verification

Bài học về **xóa khai báo hành vi thừa** không có nghĩa xóa mọi `verify(...)`.

Ví dụ:

```java
// Stubbing để SUT đi qua nhánh thành công:
when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
when(payments.authorize("ORD-1", 300_000L))
        .thenReturn(new PaymentAuthorization("AUTH-1", true));

CheckoutReceipt actual = sut.checkout(validCommand());

assertEquals(expectedReceipt(), actual);
verify(store).save(expectedReceipt());
verify(publisher).publish(expectedReceipt());
```

Đây là sự kết hợp cân bằng:

- Hai stub cung cấp phản hồi **thực sự được sử dụng**.
- Một assertion bảo vệ **kết quả nghiệp vụ**.
- Hai verification bảo vệ **việc lưu và phát biên lai**.

Không cần `verify(stock)` và `verify(payments)` chỉ để chứng minh đã dùng stub, nhưng có thể thêm nếu chính interaction đó là hợp đồng cần kiểm tra. Không cần `verifyNoMoreInteractions` nếu refactor hợp lệ có thể thêm một lời gọi phụ trợ.

Nếu test chỉ kiểm tra `verify(store).save(any())`, nó có thể bỏ qua việc lưu sai `totalVnd`. Với record nhỏ, `verify(store).save(expectedReceipt())` kiểm tra đầy đủ theo giá trị; khi object lớn, `ArgumentCaptor` giúp assert những field quan trọng.

## 27. Bài tập thực hành và đáp án

### Bài 1. Tìm stub thừa trong validation

```java
when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
when(payments.authorize("ORD-1", 300_000L))
        .thenReturn(new PaymentAuthorization("AUTH-1", true));

assertThrows(IllegalArgumentException.class,
        () -> sut.checkout(
                new CheckoutCommand(" ", "SKU-BAG", 2, 150_000L)));
```

**Câu hỏi:** Hai dòng `when(...)` có được sử dụng không? Nên sửa gì?

**Đáp án:** Không. SUT dừng tại `validate` trước stock/payment. Xóa cả hai stub, giữ `assertThrows` và có thể thêm `verifyNoInteractions(stock, payments, store, publisher)` để bảo vệ không I/O ở nhánh input sai.

### Bài 2. Stub payment trong nhánh hết hàng

```java
when(stock.hasStock("SKU-BAG", 2)).thenReturn(false);
when(payments.authorize("ORD-1", 300_000L))
        .thenReturn(new PaymentAuthorization("AUTH-1", true));

assertThrows(OutOfStockException.class,
        () -> sut.checkout(validCommand()));
```

**Đáp án:** Stub stock được dùng để tạo nhánh hết hàng. Stub payment **không được dùng** vì checkout ném trước khi gọi payment. Xóa stubbing payment; giữ kiểm tra không gọi store/publisher/payment nếu đó là hợp đồng.

### Bài 3. Vì sao không thể chữa bằng verify?

**Câu hỏi:** Khi payment chưa được gọi, thêm `verify(payments).authorize(...)` có làm stub được sử dụng không?

**Đáp án:** Không. `verify` chỉ kiểm tra invocation đã xảy ra; nó không gọi collaborator của SUT và không sử dụng phản hồi đã khai báo. Verification mới còn có thể báo `WantedButNotInvoked`.

### Bài 4. Stub false có thực sự “unnecessary” không?

**Câu hỏi:** `when(stock.hasStock("SKU-BAG", 2)).thenReturn(false)` được SUT gọi trong test hết hàng. Mockito mặc định cũng trả `false`. Có nhất thiết phải xóa stub này không?

**Đáp án:** Không. Stub đã được **sử dụng** và diễn đạt dữ kiện nghiệp vụ rõ ràng. Strict stubbing tập trung vào unused setup; việc trả giá trị trùng default không đồng nghĩa unused.

### Bài 5. Stub payment được dùng nhưng test tổng tiền sai

**Câu hỏi:** Strict stubbing có tự phát hiện nếu SUT tạo receipt total khác hợp đồng dù stub payment đã được dùng không?

**Đáp án:** Không chắc. Phải assert `CheckoutReceipt.totalVnd`, lưu/publish đúng dữ liệu và giữ matcher phù hợp. Strictness không thay thế assertion.

### Bài 6. Hai test khác đường đi dùng chung @BeforeEach

**Câu hỏi:** Test happy path cần stock và payment, test validation không cần cả hai. Nên đặt stubs ở đâu?

**Đáp án:** Trong happy-path test hoặc helper `givenStockAvailable`/`givenPaymentApproved` chỉ gọi từ happy path. `@BeforeEach` giữ việc tạo SUT/fixture chung không có hành vi thừa.

### Bài 7. Lenient toàn class có hệ quả gì?

**Đáp án:** `@MockitoSettings(strictness = Strictness.LENIENT)` có thể bỏ qua các tín hiệu hữu ích của unused stubbing và mismatch ở phạm vi rộng, khiến setup dư tiếp tục phát triển. Ưu tiên dọn từng stub; dùng lenient cục bộ nếu thật sự cần.

### Bài 8. PotentialStubbingProblem có cùng nghĩa UnnecessaryStubbingException không?

**Đáp án:** Không. `PotentialStubbingProblem` thường liên quan một invocation có đối số khác với stubbing trong bối cảnh strict; `UnnecessaryStubbingException` liên quan stub không được dùng. Hai tình huống có thể liên quan nhưng cần đọc stack trace và dữ liệu thực tế.

### Bài 9. Spy và when(...)

**Câu hỏi:** Vì sao `when(spy.someMethod())` có thể gây hành vi bất ngờ trong Arrange?

**Đáp án:** Spy có thể thực thi method thật khi gọi trong `when(...)`. Dùng `doReturn(...).when(spy).someMethod()` khi cần tránh method thật, hoặc tốt hơn là mock collaborator phù hợp thay vì spy SUT có I/O.

### Bài 10. Test void publisher

**Câu hỏi:** Trong test thành công, có cần `doNothing().when(publisher).publish(receipt)` không?

**Đáp án:** Thông thường không. Method `void` của mock Mockito không gây I/O thật theo default behavior; dùng `verify(publisher).publish(expected)` để kiểm tra tương tác. `doThrow` chỉ cần khi muốn mô phỏng lỗi publisher.

### Bài 11. Parameterized test có nhánh validation lẫn success

**Câu hỏi:** Tại sao một khối stubbing chung có thể làm một số invocation bị `UnnecessaryStubbingException`?

**Đáp án:** Mỗi bộ dữ liệu có đường đi khác nhau. Invocation validation không gọi collaborator, nên stub stock/payment chung là thừa. Tách nhóm case hoặc tạo stubbing sau khi xác định kịch bản, tránh `lenient` toàn bộ.

### Bài 12. Test đã hoàn tất callback chưa?

**Câu hỏi:** Gateway bất đồng bộ được stub trả pending future; SUT gọi gateway nhưng chưa có completion. Stub gateway đã được sử dụng chưa?

**Đáp án:** Đã sử dụng nếu SUT thực sự gọi method mock phù hợp. Việc callback chưa chạy có thể làm verification của publisher thiếu, nhưng không biến stubbing gateway thành unused. Cần điều khiển completion/chờ stage đúng cách.

### Bài 13. Xóa stub có làm mất quy tắc nghiệp vụ không?

**Câu hỏi:** Sau khi xóa một stub payment không dùng khỏi test hết hàng, cần giữ assertion nào?

**Đáp án:** Giữ `assertThrows(OutOfStockException.class, ...)` và kiểm chứng không gọi payment/store/publisher khi hợp đồng yêu cầu. Xóa **setup dư** không có nghĩa xóa **assertion hợp lệ**.

### Bài 14. Khi nào strict stubbing có thể là tín hiệu lỗi SUT thật?

**Đáp án:** Nếu test kỳ vọng SUT phải gọi một collaborator để thực hiện luật nghiệp vụ nhưng việc gọi bị bỏ qua do regression, stub cho collaborator ấy có thể trở thành unused. Tuy nhiên phải kiểm tra kỳ vọng: có thể test setup cũ không còn đúng. Đừng kết luận production sai chỉ từ tên exception.

### Bài 15. Thứ tự ưu tiên dọn legacy fixture

**Đáp án:** Tìm các stub bị báo, đọc đường đi từng test, giữ SUT/behavior assertions, di chuyển stub vào test đang dùng, xóa stub chết, kiểm tra lại bằng strict lifecycle, chỉ cân nhắc `lenient` có ghi lý do tại stub không thể tránh.

### Bài 16. Có cần gọi verify cho một stub đã được dùng không?

**Đáp án:** Không chỉ vì strictness. Stub được đánh dấu sử dụng khi invocation khớp, độc lập với việc test viết `verify`. Dùng verification khi **chính interaction** là hợp đồng cần bảo vệ.

### Bài 17. Có nên luôn thêm verifyNoMoreInteractions ở cuối?

**Đáp án:** Không. Nó có thể làm test dễ vỡ khi có các lời gọi phụ trợ hợp lệ. Chỉ dùng khi **cấm mọi tương tác chưa được xác minh** là quy tắc cần thiết; strict stubbing không yêu cầu phép kiểm tra này.

### Bài 18. Mock và fake khác nhau thế nào trong bối cảnh strict stubbing?

**Đáp án:** Mockito mock có thể chứa stubs và chịu kiểm tra strictness khi được quản lý đúng lifecycle; fake là implementation đơn giản chạy logic/state thật trong RAM, không dùng `when(...).thenReturn(...)` nên không có vấn đề unused stubbing của Mockito. Chọn fake nếu stateful collaboration đơn giản được diễn đạt rõ hơn bằng dữ liệu thật.

## 28. Checklist review trước khi chấp nhận một lần refactor

1. **Chỉ thay đúng thứ cần dọn:** các stubs không dùng đã được loại bỏ hoặc chuyển về test phù hợp chưa?
2. **SUT vẫn chạy thật chứ?** Không mock chính logic đang được kiểm tra.
3. **@BeforeEach còn stubbing thừa không?** Với test validation/failure, kiểm tra fixture dùng chung.
4. **Mỗi test có Arrange tự giải thích không?** Người đọc thấy rõ kịch bản nào dùng stock/payment.
5. **Các stub còn lại có được thực sự dùng không?** Kiểm tra method/argument tương ứng, không “tiêu thụ” stub bằng lời gọi giả.
6. **Không che lỗi bằng `lenient` rộng chứ?** Nếu có lenient cục bộ, đã ghi lý do và phạm vi chưa?
7. **Không nới matcher vô lý chứ?** Đối số có ý nghĩa nghiệp vụ phải được kiểm tra chính xác.
8. **Assertion đầu ra còn nguyên chứ?** Tổng tiền/exception/record đúng.
9. **Tác dụng phụ quan trọng còn được kiểm tra chứ?** Không lưu/phát ở nhánh bị từ chối; lưu/phát đúng dữ liệu khi thành công.
10. **Có giảm mock DTO/getter không?** Dùng value object/test-data builder nếu phù hợp.
11. **Có dùng helper theo bối cảnh không?** Tránh một `givenEverything()` che nhiều stub.
12. **Có nhầm strictness với verification không?** Không thêm `verify` chỉ để “dùng” stub.
13. **Có duplicate/overlapping stubs không?** Đưa các phản hồi được mong đợi vào một khai báo rõ.
14. **JUnit lifecycle có đúng không?** Không chồng session/extension hoặc chia sẻ mock static giữa test.
15. **Async có điểm hoàn tất rõ không?** Không verify tác dụng phụ quá sớm.
16. **Có nhầm mock với hạ tầng thật không?** `verify(save/publish)` không chứng minh commit/delivery.
17. **Có kết luận quá mức về kiểm tra chưa chạy không?** Phân biệt structural readback với việc chạy test/QA thực tế.
18. **Test sau refactor vẫn bảo vệ cùng hợp đồng nghiệp vụ?** Refactor có thể xóa setup dư nhưng không được xóa giá trị phát hiện regression.

## Ghi nhớ

**Strict stubbing giúp dọn các khai báo hành vi không cần thiết, không phải ép test verify mọi method.** Khi Mockito báo `UnnecessaryStubbingException`, hãy nhìn vị trí `when(...)`/`doReturn(...)`/`doThrow(...)`, xem SUT có đi qua stub ấy không, rồi **xóa stub chết hoặc chuyển nó đến đúng test**. Giữ `@BeforeEach` tập trung tạo fixture, dùng helper `given...` chỉ khi được gọi có chủ đích, ưu tiên dữ liệu thật cho DTO và chỉ mock collaborator ở ranh giới. Đừng chữa lỗi bằng `lenient()` toàn class, matcher quá rộng, gọi mock trực tiếp hay reset history; những cách đó che vấn đề mà không nâng chất lượng test. Vẫn cần assert kết quả, exception và side effect nghiệp vụ, đặc biệt ở các nhánh validation, hết hàng, payment từ chối và lỗi lưu/phát. Mục tiêu là một bộ unit test Java/Mockito **ít setup thừa, dễ đọc, đáng tin và bền vững khi refactor**.
