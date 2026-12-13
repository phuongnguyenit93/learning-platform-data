# Mô hình record–replay–verify của EasyMock

Trong chương **EasyMock** thuộc module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta tiếp tục thực hành sử dụng **test double** để cô lập phụ thuộc trong unit test Java. Bên cạnh Mockito — nơi người học thường viết `when(...).thenReturn(...)`, chạy SUT rồi `verify(...)` — thư viện **EasyMock** dùng một cách tổ chức nổi bật: **record → replay → verify**.

Với EasyMock, một lời gọi tới mock có thể mang hai ý nghĩa rất khác nhau tùy **giai đoạn**. Trong giai đoạn **record**, lời gọi mô tả **kỳ vọng**: phương thức nào sẽ được gọi, đối số nào được chấp nhận, trả về hoặc ném gì và cần xảy ra mấy lần. Sau `EasyMock.replay(mock)`, cùng lời gọi ấy xuất hiện khi SUT chạy sẽ được EasyMock **đối chiếu** với những kỳ vọng đã ghi. Cuối cùng, `EasyMock.verify(mock)` kiểm tra xem các kỳ vọng bắt buộc đã được thỏa mãn hay chưa.

Đây là một mô hình kiểm thử **theo hợp đồng tương tác**. Nó hữu ích khi việc gọi đúng collaborator là một phần quan trọng của nghiệp vụ, nhưng có thể làm test dễ vỡ nếu ghi mọi chi tiết triển khai. Mục tiêu của bài là sử dụng EasyMock có chủ đích, hiểu cách phân biệt **mock, stub, fake, spy**, và đối chiếu tư duy với Mockito mà không trộn lẫn cú pháp hai thư viện.

> **Trình tự chuẩn:** tạo mock → **record expectation** → `replay` → chạy **SUT thật** → assert kết quả → `verify`. Không được xem `replay` là thao tác thực thi SUT, và không được xem `verify` là thao tác tự động kiểm tra mọi quy tắc nghiệp vụ nếu bạn chưa viết assertion.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Diễn giải ba pha **record–replay–verify** và tác dụng của `EasyMock.createMock(...)`, `expect(...)`, `expectLastCall()`, `replay(...)`, `verify(...)`.
2. Stub phương thức trả giá trị hoặc ném ngoại lệ, định nghĩa expectation cho phương thức `void` và kiểm tra số lần gọi.
3. Viết unit test Java 17/JUnit 5 với **SUT thật**, các collaborator mock và assertion nghiệp vụ độc lập.
4. Phân biệt **normal mock**, **strict mock** và **nice mock** trong EasyMock; hiểu vai trò của thứ tự lời gọi.
5. Dùng đối số chính xác, argument matcher `eq(...)`/`anyString()`, `Capture<T>` và các lựa chọn kiểm chứng có ý nghĩa.
6. Nhận ra lỗi thiếu `replay`, gọi thừa, gọi thiếu, sai thứ tự, kỳ vọng quá chặt và reset mock sai mục đích.
7. So sánh EasyMock với Mockito để chọn cấu trúc test phù hợp mà không đồng nhất hai hệ API.

## 2. Bản đồ tư duy: ba pha và vòng đời của mock

Một mock EasyMock bắt đầu trong **record state**. Bạn “gọi” method để ghi kỳ vọng, nhưng **không chạy logic triển khai thật** của collaborator. Với method trả giá trị, cấu hình qua `EasyMock.expect(...)`. Với method `void`, gọi mock rồi dùng `EasyMock.expectLastCall()` khi muốn định nghĩa số lần hoặc ngoại lệ.

Khi các kỳ vọng đã sẵn sàng, `EasyMock.replay(...)` chuyển mock sang **replay state**. Kể từ đó, SUT được chạy; mỗi lời gọi tới mock được so sánh với danh sách expectation. Khi SUT chạy xong, `EasyMock.verify(...)` kiểm tra các expectation bắt buộc đã xảy ra đủ số lần.

```mermaid
flowchart TD
    A["createMock(...): mock ở record state"] --> B["Record: expect(...) / expectLastCall()"]
    B --> C["replay(mock)"]
    C --> D["Act: gọi SUT thật"]
    D --> E["Assert kết quả / ngoại lệ"]
    E --> F["verify(mock): kiểm tra kỳ vọng"]
    F --> G["Kết thúc lượt test"]
```

| Giai đoạn | Code EasyMock điển hình | Ý nghĩa |
| --- | --- | --- |
| **Tạo mock** | `InventoryPort inventory = EasyMock.createMock(InventoryPort.class);` | Có test double thay collaborator thật; ban đầu ở record state. |
| **Record** | `EasyMock.expect(inventory.hasStock("SKU-1", 2)).andReturn(true);` | Ghi expectation một lần gọi và phản hồi mong muốn. |
| **Replay** | `EasyMock.replay(inventory);` | Kết thúc việc ghi; mở chế độ nhận và đối chiếu lời gọi. |
| **Act** | `CheckoutReceipt result = sut.checkout(command);` | Chạy SUT thật, qua đó thực hiện lời gọi tới mock. |
| **Assert** | `assertEquals(expected, result);` | Kiểm tra đầu ra nghiệp vụ, không phó mặc cho mock. |
| **Verify** | `EasyMock.verify(inventory);` | Kiểm tra expectation bắt buộc đã được thỏa mãn. |

**Quan trọng:** với normal mock mặc định, một method được ghi expectation mà SUT **không gọi đủ** thường chỉ bị phát hiện ở `verify`. Một lời gọi **không được kỳ vọng**, sai đối số hoặc vượt số lần cho phép có thể thất bại **ngay trong replay**. Hai loại lỗi phản ánh hai hướng vi phạm hợp đồng khác nhau.

### Một ví dụ 15 dòng

```java
import static org.easymock.EasyMock.*;

interface PricingGateway {
    long priceFor(String sku);
}

// Bên trong một phương thức @Test:
PricingGateway prices = createMock(PricingGateway.class);

// RECORD
expect(prices.priceFor("SKU-7")).andReturn(150_000L);

// REPLAY
replay(prices);

// ACT + ASSERT (chỉ minh họa vòng đời mock)
long price = prices.priceFor("SKU-7");
assertEquals(150_000L, price);

// VERIFY
verify(prices);
```

Đây là **ví dụ cú pháp**, chưa phải unit test nghiệp vụ đầy đủ vì nó gọi trực tiếp mock và đọc lại thứ chính test đã stub. Ở các mục sau, **Act sẽ là lời gọi SUT thật**; kết quả và tương tác được kiểm tra độc lập.

## 3. Kiểu mock trong EasyMock và mức nghiêm ngặt

EasyMock thường có ba chế độ phổ biến:

| Loại | Cách tạo | Lời gọi ngoài kỳ vọng | Thứ tự |
| --- | --- | --- | --- |
| **Normal/default mock** | `EasyMock.createMock(Type.class)` | Thường báo lỗi khi lời gọi xảy ra trong replay. | Không đòi thứ tự expectation theo mặc định trên mock đó. |
| **Strict mock** | `EasyMock.createStrictMock(Type.class)` | Báo lỗi. | Đòi đúng thứ tự các lời gọi đã ghi cho mock đó. |
| **Nice mock** | `EasyMock.createNiceMock(Type.class)` | Thường cho phép, trả giá trị mặc định theo kiểu. | Không ép thứ tự theo kiểu strict. |

**Normal mock** là lựa chọn hợp lý cho phần lớn bài test: không làm ngơ lời gọi bất ngờ, nhưng cũng không ép một thứ tự không quan trọng về nghiệp vụ. **Strict mock** có ích khi **thứ tự trên cùng collaborator** là một phần của hợp đồng, chẳng hạn một session phải `begin` trước `commit`. **Nice mock** có thể hữu ích ở những adapter/hạ tầng đặc thù, nhưng thường nguy hiểm vì các lời gọi ngoài kỳ vọng bị bỏ qua, dễ che mất lỗi triển khai.

Cần phân biệt **strict mock của EasyMock** với **strict stubbing của Mockito**. EasyMock strict chủ yếu nói về **thứ tự kỳ vọng**; Mockito strict stubbing thường giúp phát hiện stub thừa/sai đối số. Hai khái niệm không phải cùng một cấu hình.

### Thứ tự trên nhiều mock không tự thành thứ tự toàn cục

Nếu bạn tạo ba strict mock độc lập, EasyMock kiểm soát thứ tự **trong từng mock**, không thể mặc định suy ra thứ tự giữa một lời gọi `inventory` và một lời gọi `publisher` trên hai mock khác nhau. Khi thứ tự **giữa các collaborator** thực sự là hợp đồng, hãy chọn cách kiểm chứng phù hợp hoặc thiết kế một boundary phối hợp rõ ràng; đừng giả định `createStrictMock` trên từng interface đã tự tạo một thứ tự chung.

Cũng không nên dùng strict mock chỉ vì “test càng chặt càng tốt”. Một refactor có thể thay vị trí gọi những method không ảnh hưởng đầu ra hay tác dụng phụ; nếu kiểm tra quá nhiều trình tự, test đỏ mà sản phẩm vẫn đúng.

## 4. Code nghiệp vụ: đặt hàng với ba collaborator

Ta kiểm tra một dịch vụ checkout nhỏ nhưng có đủ nhánh nghiệp vụ: kiểm tra hàng tồn, tính tổng, gọi cổng thanh toán và phát biên lai. Các phụ thuộc được tiêm qua constructor, do đó test có thể thay bằng EasyMock.

**Hợp đồng của ví dụ:**

1. `orderId` và `sku` không được `null` hoặc trắng; số lượng và đơn giá phải dương.
2. Nếu không còn hàng, **không gọi cổng thanh toán hoặc bộ phát biên lai**.
3. Với đơn hợp lệ và còn hàng, `totalVnd = quantity * unitPriceVnd`. Dùng `Math.multiplyExact` để tránh tràn số âm thầm.
4. Cổng thanh toán trả một mã ủy quyền không được `null`/trắng. Nếu không có mã hợp lệ, **không phát biên lai**.
5. Khi thành công, trả `CheckoutReceipt` và phát cùng biên lai ấy qua `ReceiptPublisher`.

Trong các snippet dưới đây, mỗi định nghĩa có thể nằm trong một file Java riêng cùng package; `record` yêu cầu Java 16+, ví dụ sử dụng Java 17.

```java
record CheckoutCommand(
        String orderId,
        String sku,
        int quantity,
        long unitPriceVnd) {}

record CheckoutReceipt(
        String orderId,
        String sku,
        int quantity,
        long totalVnd,
        String authorizationCode) {}

interface InventoryPort {
    boolean hasStock(String sku, int quantity);
}

interface PaymentGateway {
    String authorize(String orderId, long totalVnd);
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

        long total = Math.multiplyExact(
                (long) command.quantity(), command.unitPriceVnd());

        String authorizationCode =
                payments.authorize(command.orderId(), total);

        if (authorizationCode == null
                || authorizationCode.isBlank()) {
            throw new PaymentDeclinedException();
        }

        CheckoutReceipt receipt = new CheckoutReceipt(
                command.orderId(),
                command.sku(),
                command.quantity(),
                total,
                authorizationCode);

        publisher.publish(receipt);
        return receipt;
    }
}
```

**Đối tượng cần test** là `CheckoutService` thật. `InventoryPort` đóng vai **stub** cung cấp tồn kho; `PaymentGateway` cung cấp phản hồi thanh toán; `ReceiptPublisher` là mock để kiểm chứng biên lai được phát. `CheckoutCommand` và `CheckoutReceipt` là **record dữ liệu thật**, không cần mock hay spy.

`ReceiptPublisher.publish(...)` là một lời gọi vào **boundary**: verify publisher không có nghĩa hệ thống thông báo/broker thực sự nhận dữ liệu. Kiểm chứng I/O và delivery thuộc adapter/integration test khác.

## 5. Unit test hoàn chỉnh với JUnit 5 và EasyMock

Giả sử dự án có **JUnit Jupiter** (API + engine) và **EasyMock** tương thích với JDK đang dùng. Đặt lớp `CheckoutServiceEasyMockTest.java` cùng package với SUT.

Ví dụ này cố ý không dùng `MockitoExtension`; `EasyMock.createMock`, `replay` và `verify` đã thể hiện vòng đời của EasyMock.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CheckoutServiceEasyMockTest {
    private InventoryPort inventory;
    private PaymentGateway payments;
    private ReceiptPublisher publisher;
    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // Mỗi test có các mock/fixture mới.
        inventory = createMock(InventoryPort.class);
        payments = createMock(PaymentGateway.class);
        publisher = createMock(ReceiptPublisher.class);
        sut = new CheckoutService(inventory, payments, publisher);
    }

    @Test
    void successfulCheckoutPublishesCorrectReceipt() {
        // 1. RECORD: mô tả lời gọi và phản hồi collaborator.
        expect(inventory.hasStock("SKU-BAG", 2))
                .andReturn(true);
        expect(payments.authorize("ORD-7", 300_000L))
                .andReturn("AUTH-7");

        CheckoutReceipt expected = new CheckoutReceipt(
                "ORD-7", "SKU-BAG", 2, 300_000L, "AUTH-7");

        // Phương thức void: ghi expectation bằng lời gọi trực tiếp.
        publisher.publish(expected);
        expectLastCall().once();

        // 2. REPLAY: tất cả mock chuyển sang chế độ đối chiếu.
        replay(inventory, payments, publisher);

        // 3. ACT: chạy SUT thật.
        CheckoutReceipt actual = sut.checkout(
                new CheckoutCommand(
                        "ORD-7", "SKU-BAG", 2, 150_000L));

        // 4. ASSERT: đầu ra nghiệp vụ độc lập với số lần gọi mock.
        assertEquals(expected, actual);

        // 5. VERIFY: các expectation bắt buộc đã xảy ra.
        verify(inventory, payments, publisher);
    }

    @Test
    void outOfStockStopsBeforePaymentOrPublishing() {
        // Chỉ inventory có expectation.
        expect(inventory.hasStock("SKU-BAG", 2))
                .andReturn(false);
        replay(inventory, payments, publisher);

        OutOfStockException error = assertThrows(
                OutOfStockException.class,
                () -> sut.checkout(new CheckoutCommand(
                        "ORD-7", "SKU-BAG", 2, 150_000L)));
        assertEquals("Out of stock: SKU-BAG", error.getMessage());

        // Không có expectation trên payments/publisher;
        // normal mock sẽ báo lỗi nếu SUT gọi bất ngờ.
        verify(inventory, payments, publisher);
    }

    @Test
    void invalidInputDoesNotCallAnyDependency() {
        // RECORD không chứa lời gọi nào.
        replay(inventory, payments, publisher);

        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(new CheckoutCommand(
                        "ORD-7", " ", 0, 150_000L)));
        assertEquals("Invalid checkout", error.getMessage());

        verify(inventory, payments, publisher);
    }

    @Test
    void paymentDeclineMustNotPublishReceipt() {
        expect(inventory.hasStock("SKU-BAG", 2))
                .andReturn(true);
        expect(payments.authorize("ORD-7", 300_000L))
                .andReturn(null);

        // Không ghi expectation cho publisher.
        replay(inventory, payments, publisher);

        assertThrows(PaymentDeclinedException.class,
                () -> sut.checkout(new CheckoutCommand(
                        "ORD-7", "SKU-BAG", 2, 150_000L)));

        verify(inventory, payments, publisher);
    }

    @Test
    void publisherFailurePropagatesAfterPaymentWasAuthorized() {
        expect(inventory.hasStock("SKU-BAG", 2))
                .andReturn(true);
        expect(payments.authorize("ORD-7", 300_000L))
                .andReturn("AUTH-7");

        CheckoutReceipt expected = new CheckoutReceipt(
                "ORD-7", "SKU-BAG", 2, 300_000L, "AUTH-7");

        // Phương thức void được cấu hình ném lỗi khi SUT gọi.
        publisher.publish(expected);
        expectLastCall().andThrow(
                new IllegalStateException("Publisher unavailable"));

        replay(inventory, payments, publisher);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(new CheckoutCommand(
                        "ORD-7", "SKU-BAG", 2, 150_000L)));
        assertEquals("Publisher unavailable", error.getMessage());

        // Dù Act ném exception như mong đợi, vẫn verify
        // expectation đã diễn ra.
        verify(inventory, payments, publisher);
    }
}
```

### Đọc test thành công theo đúng ba pha

**Record:** test biết quy tắc nghiệp vụ 2 × 150.000 = 300.000 VND, nên ghi expectation gateway được hỏi với `300_000L`. `publisher.publish(expected)` trong giai đoạn record **không gửi biên lai thật**; nó chỉ ghi rằng EasyMock sẽ mong lời gọi tương ứng trong replay.

**Replay:** `replay(inventory, payments, publisher)` là **ranh giới pha**. Khi chưa gọi `replay`, việc SUT gọi method mock có thể bị EasyMock hiểu là thao tác ghi expectation thay vì tương tác runtime, dẫn tới lỗi kỳ lạ.

**Act:** test gọi `sut.checkout(...)`, không gọi trực tiếp các mock để đọc phản hồi tự stub. SUT tính tiền và tạo biên lai thật.

**Assert:** `assertEquals(expected, actual)` dùng `equals` của Java record để kiểm tra đầu ra. EasyMock verify không thay thế assertion này.

**Verify:** `verify(...)` kiểm tra các lời gọi đã được ghi trong record có thực sự được SUT thực hiện đủ số lần. Nếu SUT bỏ qua `publisher.publish`, `verify(publisher)` phát hiện expectation thiếu.

### Vì sao test invalid input không cần expect(...)?

Trong trường hợp input sai, hợp đồng là **không đụng các collaborator**. Ta tạo **normal mocks** mà không ghi expectation, chuyển sang replay rồi chạy SUT. Nếu SUT bất ngờ gọi `inventory.hasStock`, `payments.authorize` hoặc `publisher.publish`, EasyMock normal mock sẽ báo lỗi vì lời gọi không nằm trong expectation. Đây là cách kiểm tra tương tác bị chặn mà không cần ghi một expectation `never()` kiểu Mockito.

### Vì sao phải verify ngay cả khi có assertThrows?

`assertThrows(...)` chứng minh SUT phát ra loại exception phù hợp, nhưng không bảo đảm mọi expectation khác đã được đáp ứng. Ngược lại, `verify(...)` chứng minh các lời gọi được mong đợi, nhưng không tự chứng minh exception đúng. Trong test nhánh lỗi, **cả hai** có ý nghĩa.

## 6. Record: phương thức trả giá trị, void và ngoại lệ

Điểm dễ nhớ là cách ghi expectation phụ thuộc chữ ký method.

### 6.1. Phương thức có kết quả

```java
// Trong record state:
expect(inventory.hasStock("SKU-BAG", 2))
        .andReturn(true);

expect(payments.authorize("ORD-7", 300_000L))
        .andReturn("AUTH-7");
```

`expect(...)` nhận **biểu thức gọi mock** và trả một đối tượng để khai báo phản hồi. Mặc định `andReturn(...)` ở đây đi kèm expectation **một lần** nếu không quy định khác. Trong replay, gọi method với đối số không khớp hoặc gọi vượt expectation bắt buộc sẽ bị đối chiếu và có thể thất bại.

### 6.2. Phương thức void

```java
// Trong record state:
publisher.publish(expected);
expectLastCall().once();
```

Không thể viết `expect(publisher.publish(expected))` vì `publish` trả `void`. Bạn gọi method rồi dùng `expectLastCall()` để mô tả lần gọi vừa ghi. Với một lời gọi void thông thường, expectation một lần là mặc định; viết `.once()` giúp nhấn mạnh hợp đồng.

### 6.3. Khi method trả kết quả nhưng cần ném lỗi

```java
// Trong record state:
expect(payments.authorize("ORD-7", 300_000L))
        .andThrow(new IllegalStateException("Gateway down"));
```

Sau `replay`, khi SUT gọi method này, EasyMock ném exception đã cấu hình. Đây là **lỗi đồng bộ của collaborator**, không phải một `CompletableFuture` thất bại; nếu contract là bất đồng bộ, nên trả một future thật đã failed thay vì lẫn hai kiểu failure.

### 6.4. Khi method void cần ném lỗi

```java
// Trong record state:
publisher.publish(expected);
expectLastCall()
        .andThrow(new IllegalStateException("Publisher down"));
```

Đây là ví dụ về mô phỏng lỗi I/O ở boundary; nó **không chứng minh broker thực sự thất bại hoặc không nhận event**. Tác dụng phụ và lỗi ngoài phạm vi của mock cần được kiểm chứng bằng adapter/integration test.

## 7. Số lần gọi: mặc định một lần, times và stub lặp

Đếm số lần gọi nên gắn với hợp đồng, không phải với mong muốn “verify thật nhiều”.

| Cấu hình trong record | Ý nghĩa tổng quát |
| --- | --- |
| `expect(gateway.method()).andReturn(value)` | Mong đợi **một** lần gọi khớp. |
| `expect(gateway.method()).andReturn(value).times(2)` | Mong đợi **hai** lần gọi khớp. |
| `expectLastCall().once()` | Mong một lời gọi `void`. |
| `expectLastCall().times(3)` | Mong ba lời gọi `void`. |
| `expect(gateway.method()).andStubReturn(value)` | Cung cấp phản hồi stub có thể dùng nhiều lần, không đặt cùng yêu cầu bắt buộc một lần như `andReturn`. |
| `expectLastCall().anyTimes()` | Cho phép lời gọi void được thực hiện số lần tùy ý, kể cả không có, theo expectation tương ứng. |

Ví dụ giả sử `RateLookup` được phép hỏi nhiều lần trong một workflow mà số lần **không thuộc hợp đồng**:

```java
interface RateLookup {
    long rateFor(String sku);
}

// Trong record state:
RateLookup rates = createMock(RateLookup.class);
expect(rates.rateFor("SKU-BAG"))
        .andStubReturn(150_000L);

replay(rates);

// Một hoặc nhiều lời gọi khớp đều có phản hồi,
// nhưng test không buộc chính xác số lần bằng andReturn(...).times(n).
```

Đây là minh họa một **stub** chứ chưa chạy một SUT. Không nên biến mọi lời gọi đọc cache thành expectation đúng một lần nếu refactor hợp lệ có thể thêm/bớt số lần đọc. Ngược lại, nếu hợp đồng là “không được thu tiền hai lần”, `times(1)` hoặc expectation một lần là có ý nghĩa.

**Lưu ý thứ tự:** đừng dùng `andStubReturn` như cách che một bug do gọi thừa vào boundary nhạy cảm. Stub rộng phù hợp với dữ liệu phụ trợ hoặc phép đọc có thể lặp, không phù hợp với mọi thao tác thu tiền, gửi email, xuất bản event.

## 8. Argument matcher: khớp chính xác hay khớp theo điều kiện?

Theo mặc định, kỳ vọng dùng giá trị cụ thể:

```java
expect(payments.authorize("ORD-7", 300_000L))
        .andReturn("AUTH-7");
```

Cách này hữu ích khi `orderId` và `totalVnd` là **dữ liệu nghiệp vụ cần bảo vệ**: nếu SUT truyền 30.000 thay vì 300.000, test sẽ không khớp.

Khi có lý do dùng matcher, EasyMock cung cấp những matcher như `eq(...)`, `anyString()` và `anyLong()`:

```java
import static org.easymock.EasyMock.anyLong;
import static org.easymock.EasyMock.eq;

// Một kỳ vọng có matcher ở cả hai đối số:
expect(payments.authorize(eq("ORD-7"), anyLong()))
        .andReturn("AUTH-7");
```

Trong lời gọi trên, test vẫn yêu cầu mã đơn đúng nhưng **chấp nhận bất kỳ `long`** nào. Điều này có thể làm **lọt lỗi tính tổng tiền** nếu test không kiểm tra bằng cách khác. Nên ưu tiên `eq(300_000L)` hoặc giá trị cụ thể khi số tiền là một phần của contract.

### Không trộn matcher và giá trị trực tiếp trong cùng lời gọi

Theo cơ chế argument matcher của EasyMock, nếu một đối số đã dùng matcher, các đối số còn lại trong **cùng invocation** cũng nên được biểu diễn bằng matcher tương ứng:

```java
// Đúng: cả hai dùng matcher.
expect(payments.authorize(eq("ORD-7"), eq(300_000L)))
        .andReturn("AUTH-7");

// Tránh pha giá trị trực tiếp vào cùng invocation có matcher:
// expect(payments.authorize("ORD-7", anyLong()))
//         .andReturn("AUTH-7");
```

Đừng áp nguyên cú pháp `Mockito.when(...)` hoặc `Mockito.ArgumentMatchers` vào EasyMock. Hai thư viện có matcher API riêng và ngữ nghĩa record/replay khác nhau.

### Khi nào matcher quá rộng?

Một test chỉ ghi `anyString()` và `anyLong()` có thể pass khi SUT chuyển **sai ID hoặc tổng tiền**. Hãy chọn matcher theo hợp đồng:

- Nếu giá trị ID phải được giữ nguyên: dùng giá trị cụ thể hoặc `eq(...)`.
- Nếu chỉ cần chấp nhận bất kỳ chuỗi token nào do adapter sinh, có thể dùng matcher rộng và kiểm tra tính hợp lệ ở test khác.
- Nếu một đối tượng có nhiều trường quan trọng, cân nhắc **capture** hoặc đối tượng kỳ vọng bằng `equals` thay vì matcher bỏ qua mọi trường.

## 9. Capture đối số: kiểm tra dữ liệu do SUT tạo

Với `CheckoutReceipt` là record, `publisher.publish(expected)` trong record state đã đủ nếu mọi trường đều biết. Nhưng đôi khi SUT tạo một đối tượng nhiều trường và bạn muốn **assert riêng từng trường** cho dễ chẩn đoán. EasyMock có công cụ `Capture<T>` — tương đương về mục tiêu với `ArgumentCaptor` của Mockito, nhưng cú pháp khác.

Ví dụ test độc lập:

```java
import org.easymock.Capture;
import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.capture;
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.newCapture;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CheckoutReceiptCaptureTest {
    @Test
    void capturesReceiptSentToPublisher() {
        InventoryPort inventory = createMock(InventoryPort.class);
        PaymentGateway payments = createMock(PaymentGateway.class);
        ReceiptPublisher publisher =
                createMock(ReceiptPublisher.class);

        CheckoutService sut =
                new CheckoutService(inventory, payments, publisher);

        expect(inventory.hasStock("SKU-BAG", 2))
                .andReturn(true);
        expect(payments.authorize("ORD-7", 300_000L))
                .andReturn("AUTH-7");

        // Capture là argument matcher trong RECORD phase.
        Capture<CheckoutReceipt> receiptCapture = newCapture();
        publisher.publish(capture(receiptCapture));
        expectLastCall().once();

        replay(inventory, payments, publisher);

        CheckoutReceipt returned = sut.checkout(
                new CheckoutCommand(
                        "ORD-7", "SKU-BAG", 2, 150_000L));

        // Kiểm chứng expectation và đọc dữ liệu SUT đã truyền.
        verify(inventory, payments, publisher);
        CheckoutReceipt sent = receiptCapture.getValue();

        assertEquals("ORD-7", sent.orderId());
        assertEquals("SKU-BAG", sent.sku());
        assertEquals(2, sent.quantity());
        assertEquals(300_000L, sent.totalVnd());
        assertEquals("AUTH-7", sent.authorizationCode());

        assertEquals(returned, sent);
    }
}
```

**Khác Mockito cần nhớ:**

| Mục đích | EasyMock | Mockito |
| --- | --- | --- |
| Tạo đối tượng bắt đối số | `Capture<Receipt> capture = newCapture();` | `ArgumentCaptor<Receipt> captor = forClass(...);` |
| Đăng ký vị trí bắt | Trong **record**: `publisher.publish(capture(captureObj));` | Trong **verify**: `verify(publisher).publish(captor.capture());` |
| Lấy đối số | `captureObj.getValue()` | `captor.getValue()` |
| Kiểm tra số lần | Expectation/`expectLastCall().times(n)` + `verify` | `verify(mock, times(n))` |

Trong EasyMock, `capture(receiptCapture)` là matcher được đăng ký khi ghi expectation. Không nên đợi tới sau khi `replay` mới cố gọi `capture(...)` như thể đó là lệnh lấy lịch sử mới. Với nhiều lời gọi, EasyMock còn có `CaptureType` để điều chỉnh cách giữ giá trị; nên chọn kiểu capture phù hợp với mục tiêu, không mặc định `getValue()` đại diện mọi lời gọi.

**Lưu ý đối tượng mutable:** capture thường giữ **tham chiếu tới đối tượng**, không tự snapshot giá trị tại thời điểm gọi. Nếu SUT sửa một DTO mutable sau `publish`, giá trị đọc cuối test có thể phản ánh trạng thái mới. Dùng record/DTO bất biến hoặc tạo snapshot tại boundary nếu cần biết trạng thái đúng tại khoảnh khắc lời gọi.

## 10. Strict mock khi thứ tự thực sự có ý nghĩa

Một số API có thứ tự bắt buộc, ví dụ kết nối phải `begin` rồi mới `commit`. Đó là trường hợp phù hợp cho strict mock, vì việc đảo thứ tự là một lỗi hợp đồng.

Ví dụ đơn giản:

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

Test:

```java
import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.createStrictMock;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

class WorkflowRunnerTest {
    @Test
    void mustBeginBeforeCommitting() {
        WorkflowSession session = createStrictMock(
                WorkflowSession.class);

        // RECORD: thứ tự này là một phần hợp đồng.
        session.begin("JOB-7");
        expectLastCall().once();
        session.commit("JOB-7");
        expectLastCall().once();

        replay(session);
        new WorkflowRunner(session).run("JOB-7");
        verify(session);
    }
}
```

Nếu SUT gọi `commit("JOB-7")` trước `begin("JOB-7")`, strict mock phát hiện sai thứ tự. Với **normal mock** của cùng interface, việc gọi đủ hai method với đúng đối số có thể đáp ứng expectation dù thứ tự bị đảo, nếu không cấu hình kiểm tra thứ tự.

**Đừng suy ra:** strict mock bảo đảm thứ tự thực thi của mọi thread hay mọi collaborator. Nó kiểm tra theo phạm vi/mock control được cấu hình. Khi cần chứng minh tính nguyên tử hoặc kết quả với nhiều thread, cần concurrency test/integration test thích hợp, không thay bằng một strict mock.

## 11. Nice mock: dễ làm xanh test nhưng cũng dễ che lỗi

`createNiceMock(...)` thường chấp nhận lời gọi không có expectation và trả giá trị mặc định tương ứng với kiểu (ví dụ `false` cho `boolean`, `0` cho số nguyên thủy). Vì vậy nó giúp giảm số expectation trong những fixture phức tạp, nhưng cũng có thể che mất lỗi:

```java
import static org.easymock.EasyMock.createNiceMock;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

InventoryPort inventory = createNiceMock(InventoryPort.class);

replay(inventory);

// Lời gọi không được record thường được cho phép.
// Phản hồi boolean mặc định có thể là false:
boolean available = inventory.hasStock("SKU-UNEXPECTED", 99);

verify(inventory);
```

Trong một test đang kiểm tra “đơn hàng đúng không được hỏi một SKU khác”, nice mock quá rộng có thể **không báo lỗi** khi method bị gọi sai. Nếu kết quả `false` còn khiến SUT đi sang nhánh “hết hàng”, nguyên nhân thật có thể bị che bởi một lỗi nghiệp vụ khác.

**Khuyến nghị:** bắt đầu bằng **normal mock**. Chỉ cân nhắc nice mock khi yêu cầu thật sự cho phép các lời gọi phụ trợ không nằm trong hợp đồng, và vẫn phải assert kết quả/interaction quan trọng.

## 12. Phân biệt EasyMock với Mockito

Cùng một mục tiêu là cô lập collaborator, nhưng **cách mô tả kỳ vọng và xác minh khác nhau**.

| Khía cạnh | EasyMock | Mockito |
| --- | --- | --- |
| Mô hình chủ đạo | **Record → replay → verify**. | Thường Arrange stub → Act → Assert/verify, không có bước `replay` riêng. |
| Tạo mock | `createMock(Port.class)`. | `mock(Port.class)` hoặc `@Mock`. |
| Stub method trả kết quả | `expect(port.call(...)).andReturn(value)` khi record. | `when(port.call(...)).thenReturn(value)`. |
| Stub method void ném lỗi | Gọi `port.voidCall(...)` trong record, rồi `expectLastCall().andThrow(error)`. | `doThrow(error).when(port).voidCall(...)`. |
| Tương tác thông thường | Được mô tả bằng expectation **trước khi SUT chạy**. | Thường được kiểm tra **sau khi SUT chạy** bằng `verify(mock)`. |
| Bước chuyển pha | `replay(mock)` bắt buộc với mock mới trước Act. | Không có bước tương ứng. |
| Kiểm tra expectation bắt buộc | `verify(mock)`. | `verify(mock).call(...)`, tùy yêu cầu. |
| Bắt đối số | `Capture<T>` và `capture(...)` trong record. | `ArgumentCaptor<T>` và `capture()` trong verify. |
| Lời gọi ngoài expectation trên mock mặc định | Thường báo lỗi. | Mock thông thường có default answer nếu chưa stub; phải verify nếu muốn cấm. |
| Kiểm soát thứ tự | `createStrictMock(...)` hoặc mock control phù hợp. | `InOrder` khi thứ tự là hợp đồng. |

### Ví dụ hai cách viết cho cùng một nghiệp vụ

**EasyMock:**

```java
InventoryPort inventory = createMock(InventoryPort.class);

expect(inventory.hasStock("SKU-BAG", 2)).andReturn(true);
replay(inventory);

// SUT gọi inventory.hasStock("SKU-BAG", 2).
verify(inventory);
```

**Mockito:**

```java
InventoryPort inventory = org.mockito.Mockito.mock(InventoryPort.class);

org.mockito.Mockito.when(inventory.hasStock("SKU-BAG", 2))
        .thenReturn(true);

// SUT gọi inventory.hasStock("SKU-BAG", 2).
org.mockito.Mockito.verify(inventory)
        .hasStock("SKU-BAG", 2);
```

Đây là **hai snippet đối chiếu**, không phải hai unit test chạy độc lập; phần gọi SUT được ghi bằng comment. Trong dự án sử dụng cả hai thư viện, tránh `import static` cả hai bộ `expect/verify` theo cách gây khó đọc; chỉ rõ tên class khi ví dụ cần đối chiếu.

### Không nhầm strict mock của EasyMock với strict stubbing của Mockito

Mockito có cơ chế strictness để phát hiện những stub không dùng hoặc invocation không khớp trong ngữ cảnh được quản lý. EasyMock normal mock vốn đã yêu cầu kỳ vọng về lời gọi, trong khi strict mock của EasyMock còn **quan tâm thứ tự**. Đừng quy đổi “Mockito strict mode” thành “EasyMock createStrictMock” theo kiểu một-một.

**Không tồn tại lựa chọn thư viện tốt tuyệt đối cho mọi nhóm.** Với codebase đã sử dụng EasyMock, biết record/replay giúp đọc test kế thừa nhanh và tránh hiểu nhầm các lời gọi trong record phase. Với dự án mới, chọn thư viện dựa trên convention, tooling và chiến lược test, không chỉ độ ngắn của một test mẫu.

## 13. Các lỗi cơ bản khi dùng record–replay–verify

### Lỗi 1 — Quên replay

```java
InventoryPort inventory = createMock(InventoryPort.class);
expect(inventory.hasStock("SKU-BAG", 2))
        .andReturn(true);

// Quên replay(inventory).
// Nếu gọi SUT lúc này, các lời gọi mock có thể còn bị
// hiểu theo record state hoặc gây lỗi trạng thái EasyMock.
```

**Cách sửa:** coi `replay(...)` là vạch ranh giới rõ ràng giữa Arrange và Act. Khi có nhiều mock, chuyển **toàn bộ mock được SUT dùng** sang replay trước khi gọi SUT.

### Lỗi 2 — Ghi expectation sau replay

```java
replay(inventory);

// Không đúng pha nếu cố dùng:
// expect(inventory.hasStock("SKU-BAG", 2)).andReturn(true);
```

Trong replay state, lời gọi tới mock là **tương tác đang được đối chiếu**, không phải lệnh ghi expectation mới. Muốn đổi kịch bản, tốt nhất tạo **test mới với mock mới** thay vì reset/re-record trong một test nghiệp vụ khó theo dõi.

### Lỗi 3 — Quên verify

```java
InventoryPort inventory = createMock(InventoryPort.class);
expect(inventory.hasStock("SKU-BAG", 2)).andReturn(true);
replay(inventory);

// Nếu không gọi SUT, cũng không verify(inventory),
// expectation bắt buộc vẫn chưa được kiểm tra đầy đủ.
```

Đây là trích đoạn nằm trong một phương thức test có import EasyMock phù hợp. Một expectation bắt buộc có thể **không bao giờ xảy ra** nhưng test không phát hiện nếu thiếu `verify` và không có assertion tương đương. Hãy luôn đọc test để chắc chắn những mock có expectation được verify sau Act.

### Lỗi 4 — Dùng strict mock cho mọi chi tiết

Việc kiểm tra thứ tự của các lời gọi như đọc cache, ghi log, gọi mapper rồi chuyển DTO có thể làm test đỏ khi refactor mà không có thay đổi hợp đồng. Dùng strict chỉ với **thứ tự có ý nghĩa nghiệp vụ**.

### Lỗi 5 — Dùng nice mock ở boundary quan trọng

Nice mock có thể cho qua lời gọi phát biên lai sai hoặc hỏi kho sai tham số. Với những hành vi phải được kiểm chứng, normal mock và expectation cụ thể an toàn hơn.

### Lỗi 6 — Chỉ assert mock, không assert kết quả SUT

Một test `verify(...)` toàn bộ expectation nhưng không assert giá trị trả về có thể bỏ qua lỗi SUT trả receipt chứa tổng tiền sai. Viết **assertion nghiệp vụ** song song với verification tương tác.

### Lỗi 7 — Tương tác quá chặt làm test vỡ khi refactor

Không nên ghi expectation từng lần SUT gọi helper hoặc cache nếu điều đó không phải contract. Hãy kiểm tra kết quả, ngoại lệ và boundary có tác dụng phụ (thu tiền, lưu dữ liệu, phát sự kiện) trước; chỉ ép số lần/thứ tự khi thực sự cần.

### Lỗi 8 — Dùng reset để “tái sử dụng” cùng mock cho nhiều test

EasyMock có API reset trạng thái mock, nhưng một lần reset sẽ làm thay đổi/loại bỏ cấu hình expectation và lịch sử của phase trước. Test với nhiều pha record/replay/reset dễ khó đọc và không cô lập được trạng thái thật của SUT, database hoặc các singleton bên ngoài. **Ưu tiên tạo mock mới mỗi `@Test`**, tương tự khuyến nghị với Mockito.

## 14. Khi lời gọi bất ngờ và lời gọi thiếu xuất hiện

Hai dạng lỗi thường gặp giúp chẩn đoán nhanh:

| Hiện tượng | Vấn đề thường nằm ở đâu? | Cách phân tích |
| --- | --- | --- |
| Lỗi **unexpected method call** khi SUT chạy | SUT gọi method/đối số không khớp hoặc vượt số lần đã ghi. | Đối chiếu hợp đồng: kỳ vọng sai, SUT sai, hay expectation quá chặt? |
| Lỗi **missing expected calls** lúc `verify` | Một expectation bắt buộc không được gọi đủ. | SUT bỏ qua boundary, rẽ nhánh khác hoặc test setup chưa khớp. |
| Thông báo về **call order** | Strict mock nhận lời gọi khác thứ tự record. | Xác định thứ tự có phải hợp đồng thật không. |
| Record/replay state error | Gọi `expect`/`replay`/`verify` sai giai đoạn. | Tổ chức Arrange–Act–Assert rõ ràng, không record sau replay. |
| Phản hồi không mong đợi từ nice mock | Lời gọi chưa record được cho phép và nhận default value. | Dùng normal mock hoặc ghi expectation đầy đủ. |
| `Capture.getValue()` chưa có giá trị | SUT chưa gọi phương thức khớp hoặc verify không thành công. | Kiểm tra expectation/capture được đặt ở record phase. |
| Test xanh dù nghiệp vụ trả sai | Chỉ verify tương tác mà thiếu assertion đầu ra/trường dữ liệu. | Assert kết quả, ngoại lệ, đối số quan trọng một cách độc lập. |

Một lỗi test không nhất thiết là bug production. EasyMock sẽ báo lỗi cả khi **expectation của test sai** so với hành vi vẫn hợp lệ của SUT. Khi đổi thuật toán nhưng giữ hợp đồng, hãy rà soát những expectation đang khóa cứng implementation không cần thiết.

## 15. Khi nào dùng fake hoặc spy thay cho EasyMock mock?

**Mock** phù hợp khi cần xác minh **tương tác** với một collaborator, đặc biệt tại điểm có tác dụng phụ. **Stub** phù hợp khi test chỉ cần cung cấp phản hồi có kiểm soát. **Fake** là implementation đơn giản nhưng có hành vi thật và state nhỏ, ví dụ một kho lưu trong RAM. **Spy** thường ghi nhận hoặc bao một đối tượng thật, có thể chạy logic thật nếu không được kiểm soát.

Ví dụ fake tồn kho:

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

Với một test dài kiểm tra nhiều lần xem số lượng tồn kho, fake này có thể rõ ràng hơn hàng loạt `expect(...).andReturn(...)`. Nhưng fake **không tự kiểm tra transaction, database isolation hay tương tác mạng thật**. Nó cũng không có `replay`/`verify` vì không phải đối tượng EasyMock.

Nếu mục tiêu là **ghi biên lai có nội dung đúng**, một mock `ReceiptPublisher` kèm expectation hoặc capture là phù hợp. Nếu muốn giữ danh sách nhiều biên lai qua các hành động, một fake recording publisher có thể đơn giản hơn.

**Không nên spy một HTTP client, repository hoặc publisher thật có I/O** chỉ để quan sát một lời gọi: có nguy cơ chạy thao tác thật. Cô lập bằng interface rồi kiểm tra adapter ở tầng integration. Lựa chọn test double dựa vào mục đích, không ép mọi collaborator thành mock của cùng thư viện.

## 16. Viết test có giá trị: không chỉ đi theo nghi thức ba pha

Record–replay–verify là **cách quản lý mock**, không phải toàn bộ chất lượng của unit test. Một test tốt vẫn cần:

1. **Dữ liệu đầu vào đại diện cho quy tắc nghiệp vụ:** ví dụ 2 × 150.000 = 300.000 VND.
2. **SUT chạy thật:** `new CheckoutService(...)` chứ không mock phương thức `checkout`.
3. **Collaborator đúng boundary:** inventory/payment/publisher được mock, record dữ liệu dùng thật.
4. **Expectation tối thiểu cần thiết:** trả hàng còn, trả mã ủy quyền và phát biên lai đúng.
5. **Trạng thái mock đúng:** tất cả mock ở replay trước Act; verify sau Act.
6. **Assertion độc lập:** so kết quả chính xác và exception, không chỉ gọi `verify`.
7. **Nhánh cấm tương tác:** input sai, hết hàng hoặc thanh toán từ chối phải không phát biên lai.
8. **Lời gọi có ý nghĩa:** chỉ đếm hoặc kiểm tra thứ tự khi nó thuộc hợp đồng.
9. **Mỗi test tự cô lập:** tạo mock riêng, tránh phụ thuộc thứ tự chạy test.
10. **Đúng giới hạn:** verify `ReceiptPublisher.publish` không chứng minh broker/consumer nhận sự kiện.

### Quy trình thao tác thực tế

```mermaid
flowchart LR
    P["Xác định hợp đồng"] --> M["createMock"]
    M --> R["record kỳ vọng"]
    R --> Y["replay"]
    Y --> S["chạy SUT"]
    S --> A["assert kết quả"]
    A --> V["verify"]
    V --> Q["Đánh giá test có quá chặt?"]
```

Nếu đang chuyển từ Mockito sang EasyMock, dễ quên bước `replay`. Nếu chuyển từ EasyMock sang Mockito, dễ mang theo tư duy “phải record mọi lời gọi”, khiến test nhiều `verifyNoMoreInteractions` và ràng buộc không cần thiết. Điều quan trọng là **hợp đồng nghiệp vụ**, không phải mô hình nào cũng phải ép số lần cho mọi helper.

## 17. Bài tập tự kiểm tra

**Bài 1.** Hãy điền đúng ba pha cho đoạn test:

```java
InventoryPort inventory = createMock(InventoryPort.class);

// (1) Ghi expectation hasStock("SKU-A", 1) trả true.
// (2) Chuyển mock sang replay.
// (3) Chạy SUT.
// (4) Kiểm tra expectation.
```

**Gợi ý đáp án:** `expect(inventory.hasStock("SKU-A", 1)).andReturn(true);` → `replay(inventory);` → gọi SUT thật → `verify(inventory);`, kèm assertion nghiệp vụ cho kết quả SUT.

**Bài 2.** Phương thức `ReceiptPublisher.publish(...)` trả `void`. Vì sao không viết `expect(publisher.publish(receipt)).andReturn(...)`?

**Đáp án:** Java không cho dùng một biểu thức `void` làm đối số của `expect(...)`. Trong record phase, gọi `publisher.publish(receipt)` rồi `expectLastCall().once()` hoặc `expectLastCall().andThrow(error)` khi cần.

**Bài 3.** Nếu SUT không gọi `payments.authorize(...)` dù record yêu cầu đúng một lần, EasyMock thường phát hiện vào lúc nào?

**Đáp án:** Ở `verify(payments)`, vì kỳ vọng bắt buộc còn thiếu. Nếu SUT gọi phương thức hoặc đối số không nằm trong expectation, normal mock có thể báo lỗi ngay trong replay.

**Bài 4.** Vì sao dùng `createNiceMock(PaymentGateway.class)` cho checkout có thể nguy hiểm?

**Đáp án:** Một lời gọi ngoài expectation có thể bị cho phép và trả giá trị mặc định như `null`. Test dễ chạy nhầm nhánh từ chối thanh toán, che lỗi gọi sai boundary; normal mock thích hợp hơn khi lời gọi thanh toán là hợp đồng.

**Bài 5.** Thứ tự `begin → commit` trên cùng session bắt buộc. Nên chọn mock nào?

**Đáp án:** `createStrictMock(WorkflowSession.class)`, record hai expectation theo thứ tự đúng và chạy SUT. Không suy ra rằng nhiều strict mock độc lập sẽ tự kiểm tra thứ tự toàn cục giữa chúng.

**Bài 6.** Dùng `expect(payments.authorize(eq("ORD-7"), anyLong())).andReturn("AUTH-7")` nhưng không assert tổng tiền. Lỗi nào có thể bị bỏ qua?

**Đáp án:** SUT có thể truyền sai tổng tiền. Nếu đây là hợp đồng, dùng `eq(300_000L)` hoặc expected value cụ thể.

**Bài 7.** Bài test muốn xem các trường của `CheckoutReceipt` được phát. EasyMock dùng gì tương ứng với `ArgumentCaptor` của Mockito?

**Đáp án:** Dùng `Capture<CheckoutReceipt> captured = newCapture();` và ghi `publisher.publish(capture(captured));` trong record phase, sau replay/Act/verify đọc `captured.getValue()`.

**Bài 8.** Vì sao `replay(mock)` không thay thế `verify(mock)`?

**Đáp án:** `replay` chỉ chuyển trạng thái để mock nhận lời gọi thật từ SUT. `verify` kiểm tra expectation bắt buộc có được thỏa mãn hay chưa.

**Bài 9.** SUT tính tổng tiền đúng, nhưng không gửi biên lai. Một assertion chỉ kiểm tra receipt trả về có phát hiện được lỗi không?

**Đáp án:** Không chắc. Cần expectation `publisher.publish(expected)` và `verify(publisher)` nếu phát biên lai là tác dụng phụ nghiệp vụ bắt buộc.

**Bài 10.** Một test áp dụng strict mock cho cả getter/logging/helper nội bộ rồi thường đỏ sau refactor. Nên làm gì?

**Đáp án:** Giữ strict ordering chỉ cho thứ tự thực sự thuộc hợp đồng. Với helper có thể thay đổi mà kết quả không đổi, dùng normal mock, stub phù hợp hoặc test theo trạng thái/đầu ra.

**Bài 11.** Test verify `ReceiptPublisher.publish(...)` thành công. Có thể kết luận message đã tới broker chưa?

**Đáp án:** Không. Test chỉ chứng minh lời gọi tới mock của SUT. Cần adapter/broker integration test để chứng minh việc gửi và xác nhận thật.

**Bài 12.** Tại sao không nên reset rồi replay lại cùng một mock qua nhiều `@Test`?

**Đáp án:** Dễ lẫn trạng thái expectation/lịch sử, khiến test phụ thuộc thứ tự và che lỗi fixture. Tạo mock mới cho mỗi lượt test giúp cô lập và dễ đọc hơn.

## Ghi nhớ

**EasyMock tổ chức tương tác theo record–replay–verify:** `createMock` tạo mock ở trạng thái ghi; `expect(...).andReturn(...)` hoặc `expectLastCall()` mô tả kỳ vọng; `replay(...)` chuyển sang thực thi; SUT thật chạy; `verify(...)` kiểm tra expectation bắt buộc. Chọn **normal mock** theo mặc định, **strict mock** khi thứ tự lời gọi thật sự là hợp đồng, và thận trọng với **nice mock** vì có thể bỏ qua lời gọi bất ngờ. Dùng matcher/capture có chủ đích, assert dữ liệu nghiệp vụ và không đánh đồng `verify` với kiểm thử hệ thống ngoài. Tư duy này vừa giúp đọc test EasyMock kế thừa, vừa giúp so sánh với Mockito và viết unit test ít phụ thuộc chi tiết triển khai khi refactor.
