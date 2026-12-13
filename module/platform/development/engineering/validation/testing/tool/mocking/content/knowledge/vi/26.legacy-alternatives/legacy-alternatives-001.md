# jMock: mô hình khai báo Expectations và đối tượng được kiểm thử

Trong chương **Công cụ khác và mã cũ** thuộc module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta tiếp tục thực hành **test double** để cô lập phụ thuộc trong unit test Java. Module tập trung vào Mockito — stubbing, argument matcher, `verify`, `ArgumentCaptor`, phân biệt mock, stub, fake, spy — nhưng khi bảo trì một hệ thống cũ, bạn cũng có thể gặp test viết bằng **jMock**.

jMock là một thư viện mock-object dành cho Java với ý tưởng trung tâm: trước khi chạy đối tượng được kiểm thử (*system under test*, **SUT**), ta **khai báo các Expectations** đối với những collaborator mà SUT được phép hoặc bắt buộc gọi. jMock tự đối chiếu lời gọi trong lúc SUT chạy; sau đó test xác nhận các kỳ vọng cần thiết đã được thỏa mãn bằng `Mockery.assertIsSatisfied()`.

Khác với **EasyMock** có bước `replay(...)` rõ ràng, jMock thường vận hành theo trình tự **tạo context → khai báo expectation → chạy SUT → assertIsSatisfied**. Khác với cách Mockito thông thường đặt `verify(...)` ở cuối để mô tả lời gọi mong đợi, jMock đặt phần lớn **hợp đồng tương tác trước bước Act**. Những khác biệt này quan trọng khi đọc, sửa hoặc di chuyển test của codebase cũ.

> **Thông điệp chính:** jMock kiểm tra hợp đồng **SUT tương tác với cộng tác viên như thế nào**. Nó không thay thế assertion về kết quả nghiệp vụ, và `assertIsSatisfied()` không chứng minh database, message broker hay API thật đã thực hiện I/O.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của `Mockery`, `Expectations`, mock collaborator và SUT thật trong jMock.
2. Viết các kỳ vọng với `oneOf(...)`, `allowing(...)`, `never(...)` và cấu hình phản hồi bằng `will(returnValue(...))` hoặc `will(throwException(...))`.
3. Sử dụng `context.checking(...)` **trước khi chạy SUT** và `context.assertIsSatisfied()` **sau khi chạy SUT**.
4. Phân biệt lời gọi **bắt buộc**, lời gọi **được phép** và lời gọi **bị cấm**, kể cả số lần gọi và đối số.
5. Dùng `Sequence`/`inSequence(...)` chỉ khi thứ tự tương tác thuộc hợp đồng; dùng matcher hoặc custom action khi cần kiểm tra dữ liệu do SUT tạo.
6. Viết unit test JUnit 5 cho SUT Java 17 với các nhánh thành công, không đủ hàng, input sai, từ chối thanh toán và lỗi publisher.
7. Phân biệt jMock với Mockito và EasyMock; nhận ra khi nào expectation quá chặt khiến test dễ vỡ lúc refactor.
8. Biết phạm vi mock không chứng minh tác dụng phụ bên ngoài, việc gọi thật hoặc tính nguyên tử của hệ thống bất đồng bộ.

## 2. SUT là đối tượng thật, collaborator mới là test double

Xét một dịch vụ đặt hàng:

```mermaid
flowchart TD
    T["JUnit 5 test"] --> S["CheckoutService<br/>SUT thật"]
    S --> I["InventoryPort<br/>jMock mock"]
    S --> P["PaymentGateway<br/>jMock mock"]
    S --> E["ReceiptPublisher<br/>jMock mock"]
    T -. "checking(Expectations)" .-> I
    T -. "assertIsSatisfied()" .-> P
    T -. "assert kết quả nghiệp vụ" .-> S
```

Cần xác định rõ vai trò:

| Thành phần | Vai trò trong test | Vì sao |
| --- | --- | --- |
| `CheckoutService` | **SUT thật** | Chứa validation, tính tổng và quyết định có phát biên lai hay không. |
| `InventoryPort` | Collaborator mock, thường được dùng như **stub** | Cung cấp dữ liệu còn hàng/hết hàng theo kịch bản. |
| `PaymentGateway` | Collaborator mock, phản hồi giả về thanh toán | Không gọi hệ thống thanh toán thật. |
| `ReceiptPublisher` | Collaborator mock có tương tác cần kiểm chứng | Phát biên lai là tác dụng phụ nghiệp vụ đáng bảo vệ. |
| `CheckoutCommand`, `CheckoutReceipt` | **Record dữ liệu thật** | Kiểm tra theo giá trị; không cần mock DTO. |
| `Mockery` | Context quản lý mock và kỳ vọng | Tạo mock, ghi expectation, kiểm tra đủ kỳ vọng. |

**Mock không phải đối tượng được kiểm thử.** Nếu test chỉ cấu hình `inventory.hasStock(...)` trả `true` rồi tự gọi `inventory.hasStock(...)` để so sánh kết quả, test chỉ xác nhận thứ chính test đã sắp đặt. Ta cần gọi **`CheckoutService.checkout(...)` thật** để kiểm tra một quyết định nghiệp vụ.

jMock thuộc phong cách kiểm thử dựa trên **tương tác** (*interaction-based testing*). Tuy nhiên, đừng nhầm “có assertion tương tác” với “không cần assertion trạng thái/kết quả”. Một test thành công nên bảo vệ cả giá trị trả về **và** tác dụng phụ quan trọng.

## 3. Bốn bước của jMock trong một test

Một jMock 2.x test cơ bản gồm bốn bước:

```java
import org.jmock.Expectations;
import org.jmock.Mockery;

// 1. Tạo context và một mock của interface.
Mockery context = new Mockery();
InventoryPort inventory = context.mock(InventoryPort.class);

// 2. Khai báo kỳ vọng TRƯỚC khi chạy SUT.
context.checking(new Expectations() {{
    oneOf(inventory).hasStock("SKU-BAG", 2);
    will(returnValue(true));
}});

// 3. ACT: SUT thật được tiêm mock và thực hiện lời gọi.
// CheckoutService sut = ...;
// CheckoutReceipt result = sut.checkout(...);

// 4. Kiểm tra các kỳ vọng bắt buộc.
context.assertIsSatisfied();
```

Đây là **khung cú pháp**, chưa phải phương thức test độc lập vì phần chạy SUT được lược bỏ. Đặc điểm đáng nhớ:

- `new Mockery()` tạo context quản lý các mock của **một lượt test**.
- `context.mock(Interface.class)` tạo mock của một collaborator, thường là interface có thể được proxy.
- `context.checking(new Expectations() {{ ... }})` **khai báo** tập kỳ vọng. Trong jMock, cú pháp `{{ ... }}` là **instance initializer của anonymous subclass** `Expectations`, không phải “hai tầng collection” và cũng không phải lambda.
- `oneOf(inventory).hasStock(...)` mô tả một lời gọi bắt buộc. `will(returnValue(true))` mô tả phản hồi khi lời gọi đó khớp.
- `context.assertIsSatisfied()` kiểm tra xem những kỳ vọng **bắt buộc** đã được thực hiện đầy đủ chưa.

Không có bước `replay(inventory)` trong mẫu jMock này. Với **EasyMock**, một phần cú pháp khai báo expectation có vẻ gần giống, nhưng phải gọi `replay(...)` để chuyển chế độ. Với jMock, chính `Mockery.checking(...)` đăng ký expectation vào context; ta chạy SUT sau khi đăng ký.

### Lưu ý về cú pháp hai cặp ngoặc nhọn

Ví dụ:

```java
context.checking(new Expectations() {{
    oneOf(inventory).hasStock("SKU-BAG", 2);
    will(returnValue(true));
}});
```

Cặp `{ ... }` bên ngoài xác định lớp ẩn danh kế thừa `Expectations`; cặp `{ ... }` bên trong là **khối khởi tạo instance**. Trong khối đó, các method như `oneOf`, `allowing`, `will` thuộc DSL của jMock.

Cách tổ chức này khác phong cách code Java hiện đại thường tránh **double-brace initialization** cho collection. Ở đây nó là cú pháp được jMock thiết kế cho DSL và không phải thao tác tạo `HashMap` hay danh sách dữ liệu.

## 4. DSL Expectations: bắt buộc, cho phép và cấm

jMock mô tả hành vi bằng kỳ vọng trước khi SUT chạy.

| Cấu hình | Ý nghĩa chính | Cần thận trọng |
| --- | --- | --- |
| `oneOf(mock).method(args)` | Bắt buộc **một** lời gọi phù hợp. | Nếu SUT không gọi, `assertIsSatisfied()` có thể báo thiếu; nếu gọi ngoài kỳ vọng, có thể lỗi ngay. |
| `exactly(2).of(mock).method(args)` | Bắt buộc **hai** lời gọi phù hợp. | Chỉ dùng khi số lần là hợp đồng nghiệp vụ. |
| `atLeast(1).of(mock).method(args)` | Bắt buộc ít nhất một lần. | Không dùng để bỏ qua các lần gọi lặp gây tác dụng phụ nếu việc lặp là lỗi. |
| `atMost(2).of(mock).method(args)` | Cho phép tối đa hai lần. | Không nhất thiết yêu cầu phải có lần gọi nào. |
| `between(1, 3).of(mock).method(args)` | Cho phép khoảng số lần theo expectation. | Dùng khi khoảng này thực sự có ý nghĩa. |
| `allowing(mock).method(args)` | Cho phép lời gọi tùy ý với phản hồi được cấu hình. | **Không chứng minh** method đã được gọi. |
| `ignoring(mock)` | Cho phép các tương tác với một mock mà không kiểm chứng chi tiết. | Dễ che lời gọi không mong muốn. |
| `never(mock).method(args)` | Cấm lời gọi phù hợp. | Chỉ cần khi muốn diễn đạt rõ hoặc kiểm soát quy tắc cạnh các expectation khác. |

**Mặc định không có expectation không phải là “cho phép mọi thứ”.** jMock thường coi lời gọi không khớp một expectation được cho phép là **unexpected invocation**. Vì vậy, trong test yêu cầu “input sai thì không gọi inventory/payment/publisher”, chỉ cần không khai báo expectation nào cho các mock đó, chạy SUT rồi kiểm tra kết quả/`assertIsSatisfied()`: một lời gọi bất ngờ sẽ làm test thất bại.

Điều này khác Mockito mock thông thường: Mockito thường trả default answer cho lời gọi chưa stub và chỉ kiểm chứng tương tác nếu test dùng `verify(...)`. Đừng áp trực tiếp giả định “mock chưa stub vẫn có thể gọi” từ Mockito sang jMock.

### oneOf so với allowing

Giả sử service bắt buộc kiểm tra tồn kho trước khi thanh toán:

```java
context.checking(new Expectations() {{
    oneOf(inventory).hasStock("SKU-BAG", 2);
    will(returnValue(true));
}});
```

Nếu SUT bỏ qua việc kiểm tra tồn kho, kỳ vọng bắt buộc chưa được thỏa mãn. Nếu một test chỉ cần gateway trả dữ liệu ổn định nhưng số lần hỏi **không thuộc hợp đồng**, có thể chọn:

```java
context.checking(new Expectations() {{
    allowing(inventory).hasStock("SKU-BAG", 2);
    will(returnValue(true));
}});
```

Trong cách thứ hai, **SUT có thể không gọi** `hasStock` mà expectation vẫn không bị coi là thiếu. Do đó, lựa chọn `allowing` hay `oneOf` quyết định trực tiếp **mức bảo đảm của test**.

Với những thao tác có tác dụng phụ như thu tiền, gửi email hoặc tạo giao dịch, không nên dùng `allowing` tùy tiện. Nếu hợp đồng là “chỉ thu tiền một lần”, một expectation cho **đúng một lời gọi** có giá trị.

## 5. SUT Java 17: quy tắc đặt hàng có thể kiểm chứng

Ví dụ xuyên suốt dùng Java 17 và JUnit Jupiter; các kiểu dưới đây có thể đặt trong những file riêng cùng package.

**Hợp đồng nghiệp vụ của ví dụ:**

1. `orderId`, `sku` không được `null` hoặc trắng; `quantity` và `unitPriceVnd` phải dương.
2. Khi không đủ hàng, phải từ chối **trước khi** gọi thanh toán và publisher.
3. Tổng tiền là `quantity × unitPriceVnd`; dùng `Math.multiplyExact` để không âm thầm tràn `long`.
4. Cổng thanh toán trả `PaymentAuthorization` với `approved = true` và mã khác `null`/trắng thì đặt hàng thành công.
5. Thanh toán bị từ chối hoặc phản hồi không hợp lệ thì **không phát biên lai thành công**.
6. Biên lai phát ra và kết quả trả về phải có đúng mã đơn, tổng tiền và mã thanh toán.
7. Nếu publisher ném ngoại lệ đồng bộ, service không trả kết quả thành công. Lời gọi payment đã xảy ra; test không suy ra bên ngoài có rollback hay không.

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

interface InventoryPort {
    boolean hasStock(String sku, int quantity);
}

interface PaymentGateway {
    PaymentAuthorization authorize(
            String orderId, long totalVnd);
}

interface ReceiptPublisher {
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
    private final InventoryPort inventory;
    private final PaymentGateway payments;
    private final ReceiptPublisher publisher;

    CheckoutService(
            InventoryPort inventory,
            PaymentGateway payments,
            ReceiptPublisher publisher) {
        this.inventory = inventory;
        this.payments = payments;
        this.publisher = publisher;
    }

    CheckoutReceipt checkout(CheckoutCommand command) {
        if (command == null
                || command.orderId() == null
                || command.orderId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0
                || command.unitPriceVnd() <= 0) {
            throw new IllegalArgumentException("Invalid checkout");
        }

        if (!inventory.hasStock(
                command.sku(), command.quantity())) {
            throw new OutOfStockException(command.sku());
        }

        long totalVnd = Math.multiplyExact(
                (long) command.quantity(), command.unitPriceVnd());

        PaymentAuthorization authorization =
                payments.authorize(command.orderId(), totalVnd);

        if (authorization == null
                || !authorization.approved()
                || authorization.authorizationId() == null
                || authorization.authorizationId().isBlank()) {
            throw new PaymentDeclinedException();
        }

        CheckoutReceipt receipt = new CheckoutReceipt(
                command.orderId(),
                command.sku(),
                command.quantity(),
                totalVnd,
                authorization.authorizationId());

        publisher.publish(receipt);
        return receipt;
    }
}
```

**SUT thật** là `CheckoutService`. Ba interface là ranh giới thay bằng mock jMock. Những record này có `equals` theo giá trị của các thành phần đang dùng, nên có thể đặt expectation với **đối tượng kỳ vọng thật** thay vì phải giả lập record.

Ví dụ không sử dụng Spring context, database hay broker. Nó kiểm tra logic của service và **tương tác mà service yêu cầu** từ collaborator. Nếu cổng thanh toán thật xử lý timeout, idempotency hoặc commit, phải có test adapter/integration phù hợp riêng.

## 6. JUnit 5 và jMock: vòng đời được quản lý thủ công

jMock có những cách tích hợp với các thế hệ JUnit khác nhau. Với **JUnit Jupiter/JUnit 5**, cách rõ ràng, ít phụ thuộc module hỗ trợ theo phiên bản nhất là tạo `Mockery` trong mỗi test hoặc `@BeforeEach` và gọi `context.assertIsSatisfied()` một cách **tường minh**.

Không mang nguyên annotation/runner JUnit 4 từ code cũ sang JUnit 5 rồi mặc định nó tự hoạt động. Một runner như `@RunWith(...)` thuộc mô hình JUnit 4; nếu codebase có một extension jMock chuyên biệt hỗ trợ JUnit Jupiter, cần xác minh version và hành vi của extension ấy. Bài này dùng **manual Mockery** nên các bước quan trọng đều nhìn thấy trong test.

### Lớp JUnit 5 đầy đủ với năm trường hợp

Giả sử dự án có JUnit Jupiter và jMock 2.x tương thích với JDK; các interface/record ở mục trước cùng package. Đặt `CheckoutServiceJMockTest.java` vào test source set:

```java
import org.jmock.Expectations;
import org.jmock.Mockery;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CheckoutServiceJMockTest {
    private Mockery context;
    private InventoryPort inventory;
    private PaymentGateway payments;
    private ReceiptPublisher publisher;
    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        context = new Mockery();
        inventory = context.mock(InventoryPort.class);
        payments = context.mock(PaymentGateway.class);
        publisher = context.mock(ReceiptPublisher.class);
        sut = new CheckoutService(inventory, payments, publisher);
    }

    @Test
    void successfulCheckoutHasCorrectReceiptAndInteractions() {
        PaymentAuthorization approved =
                new PaymentAuthorization("AUTH-7", true);
        CheckoutReceipt expected = new CheckoutReceipt(
                "ORD-7", "SKU-BAG", 2, 300_000L, "AUTH-7");

        // Arrange: khai báo hợp đồng tương tác TRƯỚC Act.
        context.checking(new Expectations() {{
            oneOf(inventory).hasStock("SKU-BAG", 2);
            will(returnValue(true));

            oneOf(payments).authorize("ORD-7", 300_000L);
            will(returnValue(approved));

            oneOf(publisher).publish(expected);
        }});

        // Act: chỉ SUT thật được chạy.
        CheckoutReceipt actual = sut.checkout(
                new CheckoutCommand(
                        "ORD-7", "SKU-BAG", 2, 150_000L));

        // Assert kết quả nghiệp vụ.
        assertEquals(expected, actual);

        // Verify: các kỳ vọng oneOf đều đã được thỏa mãn.
        context.assertIsSatisfied();
    }

    @Test
    void outOfStockMustNotChargeOrPublish() {
        context.checking(new Expectations() {{
            oneOf(inventory).hasStock("SKU-BAG", 2);
            will(returnValue(false));
            // Không ghi expectation cho payments/publisher.
        }});

        OutOfStockException error = assertThrows(
                OutOfStockException.class,
                () -> sut.checkout(new CheckoutCommand(
                        "ORD-7", "SKU-BAG", 2, 150_000L)));

        assertEquals("Out of stock: SKU-BAG", error.getMessage());
        context.assertIsSatisfied();
    }

    @Test
    void invalidInputMustNotCallCollaborators() {
        // Không cần khai báo bất kỳ lời gọi nào.
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(new CheckoutCommand(
                        "ORD-7", " ", 0, 150_000L)));

        assertEquals("Invalid checkout", error.getMessage());
        context.assertIsSatisfied();
    }

    @Test
    void declinedPaymentMustNotPublishSuccessReceipt() {
        context.checking(new Expectations() {{
            oneOf(inventory).hasStock("SKU-BAG", 2);
            will(returnValue(true));

            oneOf(payments).authorize("ORD-7", 300_000L);
            will(returnValue(new PaymentAuthorization(
                    "DECLINED", false)));

            // Không expectation publish thành công.
        }});

        assertThrows(
                PaymentDeclinedException.class,
                () -> sut.checkout(new CheckoutCommand(
                        "ORD-7", "SKU-BAG", 2, 150_000L)));

        context.assertIsSatisfied();
    }

    @Test
    void publisherFailureIsPropagatedAfterAuthorization() {
        PaymentAuthorization approved =
                new PaymentAuthorization("AUTH-7", true);
        CheckoutReceipt receipt = new CheckoutReceipt(
                "ORD-7", "SKU-BAG", 2, 300_000L, "AUTH-7");

        IllegalStateException failure =
                new IllegalStateException("Publisher unavailable");

        context.checking(new Expectations() {{
            oneOf(inventory).hasStock("SKU-BAG", 2);
            will(returnValue(true));

            oneOf(payments).authorize("ORD-7", 300_000L);
            will(returnValue(approved));

            oneOf(publisher).publish(receipt);
            will(throwException(failure));
        }});

        IllegalStateException thrown = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(new CheckoutCommand(
                        "ORD-7", "SKU-BAG", 2, 150_000L)));

        assertEquals("Publisher unavailable", thrown.getMessage());
        context.assertIsSatisfied();
    }
}
```

Trong ca thành công, `context.assertIsSatisfied()` chỉ kiểm tra các interaction đã được mô tả bằng jMock; `assertEquals(expected, actual)` kiểm tra **giá trị trả về**. Hai phép kiểm tra bổ sung cho nhau.

Ở các ca từ chối, mock `payments` hoặc `publisher` không có expectation tương ứng. Nếu SUT vẫn gọi chúng, jMock sẽ coi đó là lời gọi ngoài kỳ vọng và fail. Điều này giúp bảo vệ yêu cầu “không thanh toán khi hết hàng”, “không phát biên lai khi payment bị từ chối”.

Ở ca publisher ném lỗi, test **không chứng minh** có rollback một giao dịch thanh toán bên ngoài. Nó chỉ chứng minh method `authorize(...)` đã được gọi, tiếp theo lời gọi `publish(...)` phát ra exception được mô phỏng và SUT truyền lỗi đúng.

### assertIsSatisfied nên đặt ở đâu?

Trong mỗi test ví dụ, `assertIsSatisfied()` được gọi **sau** khi đã chạy SUT và kiểm tra kết quả/ngoại lệ. Nếu một assertion phía trước thất bại, test đã đỏ nên không nhất thiết cần gọi verify để làm nó đỏ thêm. Nếu dự án dùng một extension/fixture tự kiểm tra sau test, không nên vừa phụ thuộc không rõ vào extension vừa gọi verify ở nhiều chỗ không cần thiết; hãy thống nhất convention của dự án.

Với **test cố ý ném exception**, vẫn nên bắt ngoại lệ bằng `assertThrows(...)` và sau đó gọi `assertIsSatisfied()`. Chỉ bắt lỗi thành công không có nghĩa tất cả lời gọi bắt buộc đã diễn ra.

## 7. Vì sao jMock không cần replay như EasyMock?

Hai thư viện đều cho phép mô tả kỳ vọng **trước** khi chạy SUT, nhưng cách quản lý trạng thái khác nhau:

| Bước | jMock | EasyMock |
| --- | --- | --- |
| Tạo mock | `Mockery context = new Mockery(); context.mock(Port.class)` | `createMock(Port.class)` |
| Khai báo kỳ vọng | `context.checking(new Expectations() {{ ... }});` | `expect(mock.call()).andReturn(...);` hoặc `expectLastCall()` |
| Bước chuyển chế độ | **Không có `replay` riêng trong mẫu phổ biến** | `replay(mock)` là bước bắt buộc trước Act |
| Chạy SUT | `sut.method(...)` | `sut.method(...)` |
| Kiểm tra đủ kỳ vọng | `context.assertIsSatisfied()` | `verify(mock)` |
| Mức kiểm soát lời gọi ngoài expectation | Thường báo unexpected invocation | Normal mock cũng thường báo unexpected invocation |
| Kiểm tra kết quả nghiệp vụ | JUnit assertion độc lập | JUnit assertion độc lập |

Nếu chuyển từ EasyMock sang jMock, **đừng thêm `replay(context)`** — không phải API tương đương cần gọi. Nếu đọc test jMock cũ mà không thấy `verify(mock)` kiểu EasyMock, hãy tìm `context.assertIsSatisfied()` hoặc cơ chế tích hợp JUnit đang quản lý việc ấy.

**Kỳ vọng có thể được khai báo trong nhiều lần `context.checking(...)`**, nhưng điều đó không có nghĩa nên chia kỳ vọng ngẫu nhiên ra khắp test. Viết phần Arrange tập trung và dễ đọc thường giúp người bảo trì hiểu hợp đồng của kịch bản.

## 8. So sánh jMock với Mockito

Mockito thông thường cho phép stubbing và verification độc lập:

```java
// Mockito — minh họa, không thuộc lớp jMock bên trên.
when(inventory.hasStock("SKU-BAG", 2)).thenReturn(true);
when(payments.authorize("ORD-7", 300_000L))
        .thenReturn(new PaymentAuthorization("AUTH-7", true));

CheckoutReceipt actual = sut.checkout(command);

assertEquals(expected, actual);
verify(inventory).hasStock("SKU-BAG", 2);
verify(payments).authorize("ORD-7", 300_000L);
verify(publisher).publish(expected);
```

Cùng mục tiêu trong jMock:

```java
// jMock — khai báo những tương tác trước khi Act.
context.checking(new Expectations() {{
    oneOf(inventory).hasStock("SKU-BAG", 2);
    will(returnValue(true));

    oneOf(payments).authorize("ORD-7", 300_000L);
    will(returnValue(new PaymentAuthorization("AUTH-7", true)));

    oneOf(publisher).publish(expected);
}});

CheckoutReceipt actual = sut.checkout(command);

assertEquals(expected, actual);
context.assertIsSatisfied();
```

Hai đoạn là **trích đoạn so sánh**; muốn chạy cần các mock, SUT, record và import tương ứng.

| Khía cạnh | jMock | Mockito |
| --- | --- | --- |
| Mô tả tương tác mong đợi | Thường **trước Act**, qua `Expectations`. | Thường **sau Act**, qua `verify(...)`. |
| Mock context | `Mockery` quản lý và đối chiếu expectation. | Mock tạo qua `mock`/`@Mock`, không cần `Mockery`. |
| Stubbing | `will(returnValue(...))` trong expectation. | `when(...).thenReturn(...)` hoặc `doReturn`. |
| Ngoại lệ | `will(throwException(...))`. | `thenThrow` / `doThrow`. |
| Lời gọi không được khai báo | Thường **không được phép**. | Mock thông thường có default answer nếu chưa stub. |
| Số lần gọi | `oneOf`, `exactly(n).of`, `allowing`. | `verify(mock, times(n))`, `never`, v.v. |
| Thứ tự có ý nghĩa | `Sequence`/`inSequence`. | `InOrder`. |
| Kiểm tra cuối | `context.assertIsSatisfied()`. | `verify(...)`, assertion JUnit. |
| Bắt đối số | Matcher/custom action hoặc tiện ích riêng. | `ArgumentCaptor` là API quen thuộc. |

### Chọn thư viện theo điều gì?

Nếu codebase đã có nhiều test jMock, hiểu `Mockery` và DSL kỳ vọng sẽ giúp sửa lỗi nhanh hơn so với chuyển tất cả sang Mockito ngay lập tức. Khi viết test mới, nên cân nhắc convention của nhóm, thư viện hiện có và khả năng bảo trì, thay vì chỉ so số dòng code.

Không có lý do bắt buộc chuyển mọi jMock test sang Mockito nếu chúng **đang kiểm tra đúng hợp đồng**, chạy ổn định và được duy trì tốt. Ngược lại, nếu một test cũ khóa chặt mọi helper nội bộ bằng `oneOf` thì việc viết lại theo kết quả nghiệp vụ có thể giá trị hơn việc đổi thư viện nhưng giữ nguyên sự ràng buộc mong manh.

## 9. Số lần gọi: kiểm tra điều quan trọng, bỏ qua phần phụ trợ

Giả sử yêu cầu là **payment gateway không được nhận hai yêu cầu charge cho cùng một lần checkout**. Một expectation:

```java
context.checking(new Expectations() {{
    oneOf(payments).authorize("ORD-7", 300_000L);
    will(returnValue(new PaymentAuthorization("AUTH-7", true)));
}});
```

đã yêu cầu **một** lời gọi phù hợp. Một lời gọi `authorize` thứ hai ngoài kỳ vọng có thể thất bại ngay khi SUT chạy. Đây là một tương tác có ý nghĩa nghiệp vụ.

Nhưng nếu SUT dùng một cổng đọc cấu hình hoặc bảng giá mà số lần đọc không thuộc hợp đồng, ghi `oneOf` mỗi lần có thể khiến test đỏ sau một thay đổi hợp lệ. Với lời gọi đọc thuần, có thể cho phép:

```java
context.checking(new Expectations() {{
    allowing(inventory).hasStock("SKU-BAG", 2);
    will(returnValue(true));
}});
```

**Cảnh báo:** `allowing` không kiểm tra rằng lời gọi **đã xảy ra**. Nếu “phải kiểm tra tồn kho trước khi thanh toán” là luật nghiệp vụ, thay `oneOf` bằng `allowing` làm yếu test.

### Khi nào cần never?

Ví dụ muốn diễn đạt rõ **không được publish biên lai thành công** trong nhánh bị từ chối:

```java
context.checking(new Expectations() {{
    oneOf(inventory).hasStock("SKU-BAG", 2);
    will(returnValue(true));

    oneOf(payments).authorize("ORD-7", 300_000L);
    will(returnValue(new PaymentAuthorization("DECLINED", false)));

    never(publisher).publish(
            new CheckoutReceipt(
                    "ORD-7", "SKU-BAG", 2, 300_000L, "DECLINED"));
}});
```

Đây là **đoạn minh họa cho một điều kiện cấm cụ thể**. Trong ca từ chối thật, nếu mục tiêu là **không gọi publisher với bất cứ receipt nào**, chỉ không đặt expectation cho publisher mặc định jMock thường đã chặn mọi lời gọi bất ngờ; dùng `never` với **một receipt cụ thể** chưa bao phủ mọi payload khác nếu ta đã `allowing` publisher rộng ở chỗ khác.

Với quy tắc phủ định rộng, hãy cẩn thận tránh vô tình tạo `allowing(publisher)` làm một lời gọi sai thoát khỏi cơ chế phát hiện mặc định.

## 10. Matcher trong jMock và vấn đề kiểm tra dữ liệu

jMock tích hợp matcher theo phong cách **Hamcrest**. Nếu đối số là record với các giá trị đã biết, cách đơn giản nhất thường là dùng **giá trị cụ thể**:

```java
CheckoutReceipt expected = new CheckoutReceipt(
        "ORD-7", "SKU-BAG", 2, 300_000L, "AUTH-7");

context.checking(new Expectations() {{
    oneOf(publisher).publish(expected);
}});
```

Vì record so sánh theo giá trị, cách này có thể phát hiện trực tiếp lỗi mã đơn, tổng tiền và mã thanh toán. Không cần tạo matcher phức tạp chỉ để tương đương với `equals`.

### Matcher khi chỉ một điều kiện đáng kiểm tra

Ví dụ test chỉ muốn yêu cầu publisher nhận một `CheckoutReceipt` có tổng tiền không âm. Có thể dùng matcher Hamcrest tùy chỉnh:

```java
import org.hamcrest.Description;
import org.hamcrest.TypeSafeDiagnosingMatcher;
import org.jmock.Expectations;
import org.jmock.Mockery;

TypeSafeDiagnosingMatcher<CheckoutReceipt> nonNegativeTotal =
        new TypeSafeDiagnosingMatcher<>() {
    @Override
    protected boolean matchesSafely(
            CheckoutReceipt receipt,
            Description mismatchDescription) {
        if (receipt.totalVnd() >= 0) {
            return true;
        }
        mismatchDescription.appendText("totalVnd was ")
                .appendValue(receipt.totalVnd());
        return false;
    }

    @Override
    public void describeTo(Description description) {
        description.appendText(
                "a CheckoutReceipt with non-negative totalVnd");
    }
};

context.checking(new Expectations() {{
    oneOf(publisher).publish(with(nonNegativeTotal));
}});
```

Đây là **trích đoạn bên trong phương thức test** đã có `context` và `publisher`; import của `TypeSafeDiagnosingMatcher` là từ Hamcrest, không phải Mockito. Matcher được đăng ký trong DSL kỳ vọng của jMock **trước khi chạy SUT**.

**Điểm hạn chế:** predicate “tổng không âm” có thể cho qua tổng tiền **1 VND thay vì 300.000 VND**. Nếu hợp đồng yêu cầu chính xác 300.000 VND, so sánh record hoặc matcher bằng giá trị chính xác tốt hơn. Dùng matcher rộng chỉ khi phần được bỏ qua **thật sự không thuộc hợp đồng của ca test**.

### Không trộn ngữ nghĩa matcher của Mockito

Mockito có `ArgumentMatchers.eq(...)` và `any(...)` riêng. jMock `Expectations.with(...)` nhận Hamcrest matcher theo DSL của nó. Không nên sao chép nguyên các dòng `when(mock.method(anyString()))` từ Mockito vào `Expectations` mà không chuyển sang API/kiểu matcher phù hợp.

Nếu một method nhận nhiều đối số, test phải phân biệt **đối số có quy tắc nghiệp vụ cụ thể** với đối số có thể được khớp linh hoạt. Ví dụ `PaymentGateway.authorize(orderId, totalVnd)` có cả ID và tổng tiền quan trọng, nên trong các ca ở mục 6 ta đặt **giá trị cụ thể cho cả hai**, thay vì chấp nhận bất kỳ chuỗi/số nào.

## 11. Khi muốn quan sát một đối số: CustomAction thay vì ArgumentCaptor

Mockito có `ArgumentCaptor<T>`; jMock không dùng cú pháp `verify(mock).method(captor.capture())` như Mockito. Một cách trong jMock là **mô tả đối số cần nhận bằng matcher**, như record equality ở mục trước. Khi cần **ghi lại đối tượng thực tế** để viết nhiều assertion chi tiết, có thể dùng một **Action** có chủ đích.

Ví dụ sau sử dụng `CustomAction` của jMock để đưa bản ghi vào một danh sách cục bộ. Để biên dịch đoạn này cần các class `CheckoutReceipt` và `ReceiptPublisher` ở mục 5:

```java
import java.util.ArrayList;
import java.util.List;

import org.jmock.Expectations;
import org.jmock.Mockery;
import org.jmock.api.Invocation;
import org.jmock.lib.action.CustomAction;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class JMockActionCaptureTest {
    @Test
    void recordsPayloadPassedToPublisher() {
        Mockery context = new Mockery();
        ReceiptPublisher publisher =
                context.mock(ReceiptPublisher.class);

        List<CheckoutReceipt> seen = new ArrayList<>();

        CustomAction recordReceipt =
                new CustomAction("record checkout receipt") {
            @Override
            public Object invoke(Invocation invocation)
                    throws Throwable {
                seen.add((CheckoutReceipt) invocation.getParameter(0));
                return null; // publish(...) là void.
            }
        };

        context.checking(new Expectations() {{
            oneOf(publisher).publish(
                    with(any(CheckoutReceipt.class)));
            will(recordReceipt);
        }});

        // Minh họa boundary bằng một lần gọi trực tiếp.
        // Khi kiểm thử CheckoutService thật, gọi sut.checkout(...)
        // thay cho dòng dưới để Act đi qua SUT.
        CheckoutReceipt receipt = new CheckoutReceipt(
                "ORD-7", "SKU-BAG", 2, 300_000L, "AUTH-7");
        publisher.publish(receipt);

        context.assertIsSatisfied();
        assertEquals(1, seen.size());
        assertEquals("ORD-7", seen.get(0).orderId());
        assertEquals(300_000L, seen.get(0).totalVnd());
    }
}
```

**Cảnh báo về phạm vi ví dụ:** lớp trên minh họa **cơ chế CustomAction và đối số**, không phải test nghiệp vụ hoàn chỉnh vì nó chủ động gọi mock để kích hoạt action. Trong test `CheckoutService` thật, kỳ vọng cho inventory/payment cũng phải được thiết lập, sau đó **gọi SUT** thay vì gọi publisher trực tiếp. Cách kiểm thử kết quả nghiệp vụ vẫn được ưu tiên như mục 6.

Không sử dụng custom action cho mọi lời gọi: nó dài hơn record equality và có thể khiến test bắt đầu mô phỏng cả workflow bên trong action. Chỉ dùng khi cần quan sát dữ liệu mà matcher/đối tượng kỳ vọng không diễn đạt rõ.

**Captor và mutable object:** nếu action đưa **tham chiếu object** vào `List`, SUT có thể sửa object mutable sau lời gọi và test sẽ thấy trạng thái mới. Đây không phải snapshot. Với dữ liệu sự kiện nên ưu tiên record/DTO immutable; nếu thực sự cần trạng thái **tại thời điểm gọi**, custom action phải sao chép các trường cần kiểm tra ngay khi được kích hoạt.

## 12. Kiểm chứng thứ tự bằng Sequence — chỉ khi thuộc hợp đồng

Theo mặc định, jMock không buộc những kỳ vọng `oneOf` phải xảy ra đúng **thứ tự chúng được khai báo**, trừ khi bạn thêm ràng buộc. Khi thứ tự mang ý nghĩa nghiệp vụ, jMock có `Sequence` và `inSequence(...)`.

Ví dụ một session phải được mở trước khi hoàn tất:

```java
interface WorkflowSession {
    void begin(String id);
    void commit(String id);
}

final class WorkflowRunner {
    private final WorkflowSession session;

    WorkflowRunner(WorkflowSession session) {
        this.session = session;
    }

    void run(String id) {
        session.begin(id);
        session.commit(id);
    }
}
```

Test có ràng buộc thứ tự:

```java
import org.jmock.Expectations;
import org.jmock.Mockery;
import org.jmock.Sequence;

import org.junit.jupiter.api.Test;

class WorkflowRunnerJMockTest {
    @Test
    void beginMustPrecedeCommit() {
        Mockery context = new Mockery();
        WorkflowSession session =
                context.mock(WorkflowSession.class);
        Sequence steps = context.sequence("transaction steps");

        context.checking(new Expectations() {{
            oneOf(session).begin("JOB-7");
            inSequence(steps);

            oneOf(session).commit("JOB-7");
            inSequence(steps);
        }});

        new WorkflowRunner(session).run("JOB-7");

        context.assertIsSatisfied();
    }
}
```

Ở đây **thứ tự là hợp đồng**: `commit` trước `begin` là lỗi. jMock sẽ dùng `Sequence` để không chấp nhận một lời gọi cần xuất hiện sau nhưng lại xảy ra trước.

Tuy vậy, **không đặt mọi tương tác trên cùng một sequence theo thói quen**. Ví dụ nếu SUT kiểm tra hai loại cấu hình độc lập, việc gọi A trước B hay B trước A có thể không quan trọng. Một refactor hợp lệ đảo thứ tự sẽ khiến test đỏ nếu bạn áp `inSequence` không cần thiết.

### Sequence không chứng minh transaction thật

`context.sequence("transaction steps")` chỉ kiểm tra **thứ tự invocation trong mock context**. Nó không tạo transaction database, không khóa luồng, không đảm bảo commit và không giải quyết race condition. Nếu requirement liên quan tính nguyên tử của nhiều thao tác bên ngoài, cần kiểm thử ở tầng lưu trữ hoặc hạ tầng thật.

## 13. Trạng thái và nhiều pha: khi nào cần hơn một chuỗi lời gọi?

jMock còn có cơ chế quản lý kỳ vọng dựa trên **trạng thái** trong những cấu hình/thư viện phù hợp, ví dụ một mock chỉ được gọi sau khi một thao tác đã chuyển trạng thái. Với các bài test đơn giản của `CheckoutService`, phần lớn tình huống đã được bảo vệ bằng:

- Một lần `inventory.hasStock` với đối số cụ thể.
- Một lần `payments.authorize` khi còn hàng.
- Một lần `publisher.publish` khi thanh toán thành công.
- Không có kỳ vọng publish khi xảy ra lỗi.

Nếu cần kiểm tra state machine phức tạp (kết nối mở → xác thực → bắt đầu transaction → commit), hãy xác định rõ **trạng thái nào thuộc hợp đồng** trước khi đưa thêm cấu trúc `States` hoặc sequence vào fixture. Một test khó đọc với hàng chục expectation có thể là dấu hiệu SUT đang phối hợp quá nhiều trách nhiệm.

### Tránh “mock chi tiết triển khai”

Ví dụ không đáng khóa cứng khi hợp đồng chỉ là checkout đúng:

- SUT gọi một helper định dạng SKU đúng hai lần.
- SUT đọc config A trước config B dù cả hai độc lập.
- Mapper được gọi trước khi tạo một record trung gian.
- Getter được gọi đúng ba lần hoặc logger ghi đúng một chuỗi kỹ thuật.
- Một cache được đọc bao nhiêu lần khi hiệu năng không thuộc mục tiêu ca test.

Đây là nguồn tạo **fragile tests** khi refactor. Cả jMock và Mockito đều có thể viết test chặt, nhưng cách dùng an toàn là bảo vệ **kết quả và tương tác ở boundary có ý nghĩa**, không phải mọi bước thực thi.

## 14. Exception, lời gọi ngoài kỳ vọng và kỳ vọng còn thiếu

jMock có thể báo lỗi tại **hai thời điểm khác nhau**:

| Biểu hiện | Khi nào có thể xảy ra? | Ý nghĩa |
| --- | --- | --- |
| **Unexpected invocation** | Khi SUT gọi mock trong Act | Lời gọi không khớp expectation đang được cho phép (sai method/đối số/số lần/trình tự). |
| **Unsatisfied expectations** | Khi `context.assertIsSatisfied()` chạy | Một hoặc nhiều kỳ vọng bắt buộc chưa được thực hiện đủ. |
| **AssertionError do JUnit** | Khi assert giá trị trả về/ngoại lệ | Kết quả nghiệp vụ không như yêu cầu, có thể dù interaction đã đúng. |
| **Exception giả từ collaborator** | Trong Act khi expectation có `will(throwException(...))` | SUT đang nhận lỗi đồng bộ được test tạo theo kịch bản. |
| **Lỗi cấu hình context/matcher** | Khi khai báo expectation hoặc chạy test | Có thể do mock type, matcher hoặc API không tương thích, không nhất thiết là bug SUT. |

### Ví dụ thiếu lời gọi bắt buộc

```java
context.checking(new Expectations() {{
    oneOf(publisher).publish(expectedReceipt);
}});

// Giả sử SUT bị bug và bỏ qua publish.
// Nếu không gọi context.assertIsSatisfied(), test có thể
// thiếu cơ chế xác nhận expectation bắt buộc chưa xảy ra.
```

Đây là **trích đoạn minh họa**; `expectedReceipt` là biến từ fixture. Khi gọi `context.assertIsSatisfied()`, kỳ vọng `oneOf(publisher).publish(...)` chưa được thực hiện phải được báo là chưa thỏa mãn.

### Ví dụ lời gọi sai đối số

```java
context.checking(new Expectations() {{
    oneOf(payments).authorize("ORD-7", 300_000L);
    will(returnValue(new PaymentAuthorization("AUTH-7", true)));
}});
```

Nếu SUT gọi `authorize("ORD-7", 30_000L)` do tính tiền sai, jMock không xem đó là expectation phù hợp. Đây là lỗi đáng bắt vì số tiền được chuyển tới cổng thanh toán thuộc hợp đồng nghiệp vụ.

**Nhưng cần rà soát test:** nếu SUT cố ý đổi contract và mã thanh toán không còn truyền ngay từ service, một expectation cũ có thể không còn phù hợp. Mục tiêu không phải buộc production luôn giữ implementation cũ, mà là xác định **hợp đồng nào đã đổi** và cập nhật test cho đúng.

## 15. jMock trên code cũ: những điều cần kiểm tra trước khi sửa

Khi gặp một test jMock lâu năm, hãy đọc theo thứ tự:

1. **Tìm SUT**: object thật được khởi tạo ở đâu? Có đang vô tình mock cả class chứa logic cần kiểm tra?
2. **Tìm Mockery**: context nào tạo mock? Các mock có bị giữ static hoặc chia sẻ giữa test không?
3. **Đọc toàn bộ checking block**: kỳ vọng nào là `oneOf`, `allowing` hay `never`? Method nào trả giá trị, method nào ném lỗi?
4. **Đọc Act thật**: test chạy SUT hay chỉ gọi mock trực tiếp? Một số ví dụ DSL cũ chỉ để trình bày cú pháp.
5. **Tìm kết quả được assert**: chỉ `assertIsSatisfied()` chưa đủ nếu SUT trả sai giá trị.
6. **Tìm điểm xác minh**: `assertIsSatisfied()` gọi trực tiếp, hay runner/rule/extension của test framework gọi hộ?
7. **Xem thứ tự và số lần gọi**: expectation đang mô tả hợp đồng hay khóa helper nội bộ?
8. **Xác định phụ thuộc ngoài**: mock repository/publisher không chứng minh dữ liệu đã commit hoặc message được consumer nhận.
9. **Xem môi trường phiên bản**: JUnit 4 hay 5, Java version, jMock và Hamcrest dependency có tương thích không?
10. **Refactor nhỏ, giữ khả năng chẩn đoán**: sửa expectation đúng chỗ và thêm assertion nghiệp vụ trước khi cân nhắc thay toàn bộ thư viện.

**Không nên tự động thay thế mọi `oneOf` bằng `allowing` để test xanh.** Việc đó có thể loại bỏ yêu cầu bắt buộc và che lỗi mất lời gọi quan trọng. Ngược lại, nếu một expectation đếm helper phụ trợ quá chặt, thay bằng `allowing` hoặc loại bỏ expectation có thể đúng — nhưng phải dựa trên **hợp đồng thực sự**.

### Những giới hạn môi trường cần nhớ

jMock 2.x dùng những cơ chế mock/proxy và thư viện hỗ trợ phụ thuộc version. Các ví dụ bài này dùng **interface làm boundary**, tránh giả định rằng jMock trên mọi JDK có thể mock class final, static method, constructor hoặc record như một số cấu hình Mockito hiện đại.

Nếu dự án cũ dùng các extension/impersonator để mock class cụ thể, cần xem hỗ trợ chính xác của **phiên bản jMock, JDK, module system và dependency**. Không nên thêm agent hoặc mở quyền truy cập JVM chỉ để né việc thiếu interface; refactor sang constructor injection/port thường bền hơn.

Nếu muốn kiểm tra logic của một class chứa phép tính thuần, **đừng mock class đó**. Chạy logic thật, assert giá trị thật; chỉ cô lập các ranh giới I/O hoặc nguồn dữ liệu không xác định.

## 16. Khi nào dùng mock, stub, fake, spy?

Các tên sau mô tả **vai trò trong test**, không bắt buộc mỗi vai trò phải dùng một thư viện khác nhau:

| Loại/ vai trò | Ví dụ trong checkout | Khi phù hợp |
| --- | --- | --- |
| **Mock** | `ReceiptPublisher` với `oneOf(publisher).publish(receipt)` | Phát biên lai là tương tác cần kiểm chứng. |
| **Stub** | `InventoryPort` được cho phép trả `true`/`false` | SUT cần dữ liệu để đi tới một nhánh, số lần đọc có thể không quan trọng. |
| **Fake** | `InMemoryInventory` lưu dữ liệu trong `Map` | Muốn mô phỏng state đơn giản qua nhiều lần gọi nhưng không dùng DB thật. |
| **Spy** | Wrapper ghi nhận method của một object thật | Cần quan sát tương tác nhưng vẫn chạy logic thật; thận trọng với I/O. |

Một jMock object có thể đóng vai **stub** khi dùng `allowing(...).will(returnValue(...))` hoặc vai **mock** khi dùng `oneOf(...).will(...)`. Nếu chỉ muốn phản hồi dữ liệu không cần verify số lần, fake nhỏ hoặc stub có thể dễ bảo trì hơn hàng loạt expectation.

### Fake đơn giản cho InventoryPort

```java
import java.util.HashMap;
import java.util.Map;

final class InMemoryInventory implements InventoryPort {
    private final Map<String, Integer> quantities = new HashMap<>();

    void put(String sku, int quantity) {
        quantities.put(sku, quantity);
    }

    @Override
    public boolean hasStock(String sku, int quantity) {
        return quantities.getOrDefault(sku, 0) >= quantity;
    }
}
```

Fake này hỗ trợ kiểm thử nhiều SKU mà không cần ghi từng expectation đọc tồn kho. Nhưng nó không mô phỏng transaction, locking, đồng thời hoặc tồn kho ở database thật.

**Không spy một payment client hoặc publisher thật có I/O** chỉ để xem method có được gọi. Spy có thể thực hiện tác dụng phụ ngoài ý muốn. Đặt một interface ở ranh giới, dùng mock trong unit test và test adapter riêng khi cần chứng minh I/O thực.

## 17. jMock với bất đồng bộ và đa luồng: hiểu giới hạn

Khi SUT dùng `CompletableFuture` hoặc executor, một mock jMock của gateway có thể trả **future Java thật**:

```java
import java.util.concurrent.CompletableFuture;

interface AsyncInventoryPort {
    CompletableFuture<Boolean> hasStock(
            String sku, int quantity);
}

// Trích đoạn trong context.checking(...):
oneOf(asyncInventory).hasStock("SKU-BAG", 2);
will(returnValue(CompletableFuture.completedFuture(true)));
```

Ở đây `asyncInventory` là mock `AsyncInventoryPort` được tạo từ `Mockery`. **Không cần mock chính CompletableFuture**: dùng future thật để kiểm tra completion/propagation.

Nếu callback được chạy trên luồng khác, **không gọi `assertIsSatisfied()` trước khi tác vụ đạt điểm hoàn tất có ý nghĩa**. Hãy đợi future cuối hoặc đồng bộ bằng một tín hiệu có thời hạn; đừng dùng `Thread.sleep(200)` rồi hy vọng callback xong. Cũng không nên thay đổi checking expectations trong lúc worker còn đang gọi cùng mock nếu chưa hiểu rõ chính sách đồng thời của phiên bản jMock.

### Mock interaction không phải test race condition

Nếu repository mock trả kết quả định sẵn cho hai lần reserve, test chỉ chứng minh SUT phản ứng với những kết quả ấy. Nó không chứng minh hai request ở hai thread không thể ghi đè trạng thái hay bán vượt hàng. Để kiểm tra tính nguyên tử của việc đặt chỗ, phải chạy implementation của thao tác đồng bộ hóa thật hoặc integration test với nguồn dữ liệu dùng chung.

Với jMock ở code cũ, nên tách rõ **unit test điều phối bất đồng bộ** và **concurrency/integration test**. Cố kiểm tra mọi tính chất đa luồng bằng expectation số lần gọi trên một mock có thể tạo cảm giác chắc chắn giả.

## 18. Những lỗi làm test jMock dễ vỡ

| Dấu hiệu | Nguyên nhân thường gặp | Hướng giải quyết |
| --- | --- | --- |
| `assertIsSatisfied()` báo kỳ vọng thiếu | SUT không gọi method đã `oneOf` hoặc rẽ nhánh khác | Kiểm tra hợp đồng và dữ liệu Arrange; bỏ expectation không cần thiết. |
| Unexpected invocation khi Act | Sai đối số, gọi quá số lần, ngoài expectation hoặc sai sequence | Đọc lời gọi thực tế và các ràng buộc; đừng mặc định production sai. |
| Test chỉ gọi `assertIsSatisfied()`, kết quả trả về sai không bị phát hiện | Thiếu assertion nghiệp vụ | Thêm `assertEquals`/`assertThrows` độc lập. |
| Dùng `allowing` cho payment rồi quên verify phải charge | `allowing` không yêu cầu lời gọi | Dùng `oneOf` khi việc charge một lần là hợp đồng. |
| Mọi helper đều `oneOf` và `inSequence` | Khóa chi tiết implementation | Giảm expectation, chỉ kiểm tra boundary/ordering có ý nghĩa. |
| Dùng matcher quá rộng | ID/tổng tiền sai nhưng vẫn khớp | So sánh record hoặc đối số cụ thể. |
| Tạo `Mockery`/mocks dạng `static` dùng chung | State expectation lan giữa test | Mockery mới mỗi test, tránh fixture shared mutable. |
| Test JUnit 5 chạy nhưng không kiểm tra expectation ở cuối | Dựa nhầm runner JUnit 4 | Gọi `context.assertIsSatisfied()` hoặc dùng integration JUnit 5 đã xác minh. |
| Mock class cuối/constructor/static lỗi trên JDK mới | Mocking backend không hỗ trợ | Dùng interface port; xem hỗ trợ đúng phiên bản. |
| Kiểm tra publish mock rồi tuyên bố broker nhận | Nhầm unit boundary với I/O thật | Thêm adapter/integration test. |
| Future chưa hoàn tất nhưng đã kiểm tra đủ expectation | Verify quá sớm | Đợi completion/tín hiệu có kiểm soát. |
| Test chuyển thư viện nhưng giữ syntax cũ | Nhầm jMock, EasyMock, Mockito | Đối chiếu bảng API và dùng import rõ ràng. |

### Một lỗi thiết kế dễ bị bỏ qua

Giả sử test ghi:

```java
context.checking(new Expectations() {{
    allowing(payments).authorize("ORD-7", 300_000L);
    will(returnValue(new PaymentAuthorization("AUTH-7", true)));
}});
```

SUT có thể **không gọi payment** nhưng expectation vẫn được thỏa mãn, vì `allowing` chỉ cung cấp phản hồi nếu có gọi. Nếu yêu cầu là checkout phải thực hiện một lần authorization, hãy dùng `oneOf` — việc bỏ qua authorization là lỗi nghiệp vụ.

Ngược lại, nếu collaborator chỉ là cache được phép đọc tùy ý, đổi `allowing` thành `oneOf` có thể tạo một ràng buộc không cần thiết. **Số lần gọi là một phần của hợp đồng khi nó thay đổi kết quả hoặc tác dụng phụ**, không phải lúc nào cũng đáng kiểm tra.

## 19. Checklist trước khi hoàn thành một test jMock

1. **SUT có chạy thật không?** Đừng chỉ gọi mock để xác nhận phản hồi mình đã stub.
2. **Mockery có thuộc đúng lượt test không?** Tránh static/shared context.
3. **Expectations đã được đặt trước Act chưa?** `context.checking(...)` phải khai báo những collaborator test cần.
4. **Kỳ vọng nào là bắt buộc?** `oneOf`/`exactly` khi cần lời gọi; `allowing` khi chỉ cần phản hồi.
5. **Có expectation thừa nào không?** Không ghi mọi helper, logger hoặc mapper.
6. **Dữ liệu trả về có đúng nhánh không?** `will(returnValue(...))` hoặc `will(throwException(...))` theo tình huống.
7. **Có kiểm tra giá trị SUT trả về không?** Dùng assertion JUnit riêng.
8. **Đã gọi `context.assertIsSatisfied()` chưa?** Trừ khi test harness/extension đã quản lý theo cách được xác minh.
9. **Có đang kiểm tra thứ tự không cần thiết?** `inSequence` chỉ khi order quan trọng.
10. **Matcher có quá rộng không?** Tổng tiền, mã đơn và trạng thái nghiệp vụ nên được so chính xác.
11. **Test cấm tương tác đúng chưa?** Tránh `allowing` rộng rồi chỉ `never` cho một đối số hẹp.
12. **Nếu có async, đã chờ completion đúng cách chưa?** Không dùng sleep tùy ý.
13. **Giới hạn mock có được nêu đúng không?** Verify publisher/repository không đồng nghĩa broker/DB thật thành công.
14. **Phân biệt jMock/EasyMock/Mockito rõ chưa?** Không mang `replay` hay `ArgumentCaptor` sang jMock một cách máy móc.

## 20. Bài tập tự kiểm tra

**Bài 1.** Viết kỳ vọng jMock để `InventoryPort.hasStock("SKU-1", 2)` được gọi đúng một lần và trả `true`.

**Đáp án:**

```java
context.checking(new Expectations() {{
    oneOf(inventory).hasStock("SKU-1", 2);
    will(returnValue(true));
}});
```

**Bài 2.** Kỳ vọng `oneOf(publisher).publish(receipt)` đã được khai báo nhưng SUT không gọi publisher. jMock có thể phát hiện khi nào?

**Đáp án:** `context.assertIsSatisfied()` phát hiện lời gọi bắt buộc chưa xảy ra; một lời gọi ngoài expectation có thể thất bại ngay trong Act.

**Bài 3.** Khác biệt chính giữa `oneOf(inventory)` và `allowing(inventory)` là gì?

**Đáp án:** `oneOf` buộc có đúng một lời gọi khớp; `allowing` cho phép các lời gọi khớp (thường nhiều lần hoặc không lần nào) và cung cấp phản hồi nhưng **không buộc method phải được gọi**.

**Bài 4.** Khi chuyển test EasyMock sang jMock, cần gọi `replay(mock)` không?

**Đáp án:** Không. jMock dùng `context.checking(new Expectations() {{ ... }})` để đăng ký expectation; sau Act dùng `context.assertIsSatisfied()`.

**Bài 5.** Nếu test chỉ `context.assertIsSatisfied()` mà không assert `CheckoutReceipt` trả về, lỗi nào có thể lọt?

**Đáp án:** SUT có thể gọi đúng mọi collaborator nhưng trả một receipt sai tổng tiền/mã đơn. Cần assertion theo hợp đồng kết quả.

**Bài 6.** Một collaborator được dùng để đọc giá trị cache nhiều lần, số lần không thuộc hợp đồng. `oneOf` hay `allowing` thích hợp hơn?

**Đáp án:** `allowing` có thể phù hợp, nếu việc đọc không bắt buộc và không có tác dụng phụ cần đếm. Nếu ca test thực sự đòi có đọc, cần expectation bắt buộc.

**Bài 7.** Làm sao kiểm tra một session phải `begin` trước `commit` trong jMock?

**Gợi ý:** Tạo `Sequence steps = context.sequence("steps")`, gắn `inSequence(steps)` vào hai expectation theo thứ tự cần thiết, rồi gọi SUT và `assertIsSatisfied()`.

**Bài 8.** Dùng matcher cho phép mọi `CheckoutReceipt` có tổng ≥ 0. Có phát hiện lỗi tổng 30.000 thay vì 300.000 không?

**Đáp án:** Không. Khi tổng tiền cụ thể là hợp đồng, dùng đối tượng record kỳ vọng hoặc matcher với giá trị đúng.

**Bài 9.** Mockito dùng `ArgumentCaptor` trong `verify`. Với jMock, bạn nên nghĩ tới công cụ nào?

**Đáp án:** Trước hết so sánh đối số bằng giá trị hoặc Hamcrest matcher **trong checking block**. Nếu cần lưu đối số để assert nhiều trường, có thể dùng `CustomAction` ghi dữ liệu vào fixture.

**Bài 10.** Tại sao không nên spy một payment gateway thật để xem lời gọi?

**Đáp án:** Spy có thể thực thi I/O thật và tạo tác dụng phụ. Hãy mock một interface port trong unit test, kiểm tra adapter thật ở integration test.

**Bài 11.** Test jMock verify `ReceiptPublisher.publish(...)` thành công. Có thể kết luận người dùng đã nhận email chưa?

**Đáp án:** Không. Unit test chỉ chứng minh SUT gọi mock với đối số phù hợp; việc gửi và nhận thật cần test adapter/hệ thống.

**Bài 12.** Một test legacy có 30 expectation kiểm tra thứ tự getter, mapper và cache rồi đỏ sau refactor. Nên giải quyết thế nào?

**Đáp án:** Xác định kết quả/tác dụng phụ nào là hợp đồng; giữ expectation cho các boundary quan trọng, bỏ ràng buộc helper/thứ tự không có ý nghĩa và bổ sung assertion đầu ra độc lập.

## Ghi nhớ

**jMock khai báo hợp đồng tương tác trước khi chạy SUT:** `Mockery` tạo mock và quản lý expectation; `context.checking(new Expectations() {{ ... }})` ghi các kỳ vọng như `oneOf`, `allowing`, `never`, `will(returnValue(...))`, `will(throwException(...))`; sau đó chạy **SUT thật**, assert đầu ra và gọi `context.assertIsSatisfied()`. jMock khác EasyMock ở việc không cần `replay(...)` riêng, và khác Mockito ở việc phần lớn mô tả tương tác được viết **trước Act**. Chỉ dùng số lần, matcher, sequence hoặc custom action khi chúng bảo vệ **hợp đồng nghiệp vụ**, thay vì khóa chặt chi tiết triển khai. Phạm vi của mock vẫn là tương tác tại boundary, không phải bảo đảm persistence hay delivery của hệ thống bên ngoài.
