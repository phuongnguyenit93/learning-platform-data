# Tạo mock và khai báo hành vi bằng `expect`

> **EasyMock — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Khi kiểm thử một lớp Java có phụ thuộc vào kho dữ liệu, cổng thanh toán hay dịch vụ ngoài, ta thường không muốn gọi hạ tầng thật. Bên cạnh Mockito, **EasyMock** là thư viện tạo test double theo mô hình **record → replay → verify**. Điểm đặc trưng là test **ghi nhận trước lời gọi được mong đợi** bằng `expect(mock.method(...)).andReturn(...)`, chuyển mock sang chế độ chạy bằng `replay(...)`, sau đó gọi **SUT thật** và dùng `verify(...)` để kiểm tra những kỳ vọng đã được thỏa mãn. Bài này tập trung vào việc **tạo mock và khai báo hành vi bằng `expect`**; các đối chiếu với Mockito giúp người học không trộn hai phong cách và biết kiểm tra tương tác vừa đủ để test không giòn khi refactor.

## 1. EasyMock dùng để giải quyết bài toán nào?

Giả sử `CheckoutService` chịu trách nhiệm đặt hàng:

1. Kiểm tra mã đơn, SKU và số lượng.
2. Hỏi kho xem có giữ được hàng không.
3. Tra đơn giá từ catalog.
4. Gửi lệnh thanh toán.
5. Gửi biên nhận và trả kết quả.

Nếu unit test gọi trực tiếp database, gateway thanh toán hay email thật, test sẽ chậm, khó lặp lại và chịu ảnh hưởng mạng/tài khoản/môi trường. Ta có thể tạo **mock** cho những cổng này nhưng giữ `CheckoutService` là object thật.

```mermaid
flowchart LR
    T[JUnit test] --> S[CheckoutService thật]
    S --> I[InventoryPort mock]
    S --> P[PricingPort mock]
    S --> G[PaymentPort mock]
    S --> N[NoticePort mock]
    T -->|record expect| I
    T -->|record expect| P
    T -->|record expect| G
    T -->|record expect| N
    T -->|replay + verify| S
```

Điểm quan trọng:

- **SUT (*System Under Test*)** là code nghiệp vụ cần kiểm tra.
- **Mock** là đối tượng do EasyMock tạo ra, nhận lời gọi của SUT và phản hồi theo kỳ vọng đã ghi.
- **Stubbing** là việc định nghĩa phản hồi/ngoại lệ cho một invocation.
- **Verification** là việc kiểm tra những invocation phải xảy ra với đúng số lần/đối số.
- **Fake** là implementation giản lược nhưng có hành vi nhất quán, thường dùng khi cần state.
- **Spy/partial mock** có thể gọi method thật; không phải lựa chọn mặc định cho bài toán đơn giản.

Mô hình EasyMock phù hợp khi test muốn mô tả **giao thức tương tác** với dependency. Nhưng đừng quên **assert kết quả nghiệp vụ** bằng JUnit; việc mock trả đúng giá trị đã ghi không tự chứng minh SUT tính toán đúng.

## 2. Chu trình cơ bản: record → replay → verify

Ba giai đoạn là nền tảng của hầu hết ví dụ EasyMock:

```java
// 1. Create + RECORD các lời gọi mong đợi.
PriceCatalog catalog = EasyMock.createMock(PriceCatalog.class);
EasyMock.expect(catalog.unitPrice("BOOK"))
        .andReturn(new BigDecimal("125.00"));

// 2. Chuyển mock sang REPLAY.
EasyMock.replay(catalog);

// 3. ACT: gọi object thật đã được inject catalog.
BigDecimal result = sut.priceOf("BOOK");

// 4. ASSERT kết quả; VERIFY tương tác mock.
assertEquals(new BigDecimal("125.00"), result);
EasyMock.verify(catalog);
```

Đây là **trích đoạn**: `PriceCatalog`, `sut` và `priceOf` là các kiểu/phương thức minh họa; mục 7 có toàn bộ định nghĩa để theo dõi từ đầu đến cuối.

### Bốn việc tương ứng

| Giai đoạn | Code tiêu biểu | Điều xảy ra |
| --- | --- | --- |
| Tạo mock | `createMock(PriceCatalog.class)` | Có test double, **đang ở record mode**. |
| Ghi kỳ vọng | `expect(mock.unitPrice("BOOK")).andReturn(value)` | Lời gọi trong biểu thức `expect` được EasyMock **ghi nhận**, chưa phải lời gọi nghiệp vụ thật. |
| Chuyển chế độ | `replay(mock)` | Mock chuyển sang **replay mode**, sẵn sàng khớp invocation của SUT. |
| Gọi SUT | `sut.priceOf("BOOK")` | SUT gọi mock; EasyMock trả giá trị hoặc ném lỗi đã định. |
| Xác minh | `verify(mock)` | Kiểm tra các kỳ vọng có số lần bắt buộc đã được đáp ứng. |

**Nếu quên `replay`**, một lời gọi từ SUT có thể tiếp tục bị xem như thao tác record thay vì thực thi kỳ vọng; test sẽ không kiểm tra đúng điều bạn tưởng. **Nếu quên `verify`**, những kỳ vọng bắt buộc nhưng không được gọi có thể không được phát hiện ở cuối test.

### Sơ đồ trạng thái của một mock

```mermaid
stateDiagram-v2
    [*] --> Record: createMock
    Record --> Record: expect / expectLastCall
    Record --> Replay: replay(mock)
    Replay --> Replay: SUT gọi mock
    Replay --> Verified: verify(mock)
    Verified --> [*]
    Replay --> Record: reset(mock), khi cần và có chủ đích
```

`reset(mock)` tồn tại nhưng **không nên dùng đại trà**: nó xóa expectations/trạng thái gọi và làm test nhiều pha khó đọc. Thông thường tạo mock mới cho mỗi test sẽ rõ ràng hơn.

## 3. Ba cách tạo mock: standard, nice và strict

EasyMock có ba lựa chọn thường gặp:

```java
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.createNiceMock;
import static org.easymock.EasyMock.createStrictMock;

InventoryPort regular = createMock(InventoryPort.class);
InventoryPort nice = createNiceMock(InventoryPort.class);
InventoryPort strict = createStrictMock(InventoryPort.class);
```

| Loại | Khi có invocation không được khai báo | Thứ tự kỳ vọng | Phù hợp |
| --- | --- | --- | --- |
| `createMock(...)` (standard/default) | Thông thường **báo lỗi unexpected call** đối với lời gọi nghiệp vụ không được mong đợi. | Không mặc định khóa thứ tự của các kỳ vọng trong cùng mock. | **Lựa chọn ưu tiên** cho phần lớn test giao thức. |
| `createNiceMock(...)` | Thường **bỏ qua invocation không mong đợi** và trả giá trị mặc định tương ứng. | Không kiểm tra chặt thứ tự như strict mock. | Fixture legacy hoặc tình huống thực sự cho phép lời gọi ngoài dự kiến. |
| `createStrictMock(...)` | Báo unexpected call và **kiểm tra thứ tự kỳ vọng** đã ghi trên mock. | Có, theo thứ tự record. | Giao thức mà thứ tự là yêu cầu nghiệp vụ. |

**Cảnh báo quan trọng:** Nice mock không có nghĩa là “tất cả expectation ghi trước đều có thể bỏ qua”. Những lời gọi được khai báo với số lần bắt buộc vẫn cần được đáp ứng khi `verify`. Nice chỉ nới cách xử lý **lời gọi ngoài kỳ vọng**.

### Vì sao không nên mặc định dùng nice?

Giả sử service không được gửi email trước khi thanh toán. Với nice mock của cổng email, một lời gọi thừa không được khai báo có thể bị bỏ qua, làm test **không phát hiện hiệu ứng bị cấm**. Với standard mock, lời gọi bất ngờ thường thất bại ngay.

### Vì sao không nên mặc định dùng strict?

Giả sử service đọc catalog rồi ghi audit; nghiệp vụ chỉ đòi cả hai xảy ra, không đòi chính xác thứ tự. Nếu strict mock khóa thứ tự của các call không liên quan, refactor hợp lệ có thể làm test đỏ. Chỉ chọn strict khi **trình tự là hợp đồng**, chẳng hạn `authenticate → authorize → execute` trong một protocol.

**Chi tiết:** `createStrictMock` kiểm tra thứ tự các kỳ vọng của **chính mock đó**. Nếu muốn kiểm tra trình tự chung giữa **nhiều mock**, cần tổ chức chúng dưới một `IMocksControl` strict chung hoặc một abstraction orchestration thích hợp; không suy rằng hai strict mock tạo độc lập sẽ tự chia sẻ một timeline toàn cục.

## 4. `expect(...).andReturn(...)`: mẫu quan trọng nhất

Giả sử cổng dữ liệu:

```java
interface PricingPort {
    BigDecimal unitPrice(String sku);
}
```

Khai báo lời gọi với giá trị trả về:

```java
PricingPort pricing = createMock(PricingPort.class);

expect(pricing.unitPrice("BOOK"))
        .andReturn(new BigDecimal("125.00"));

replay(pricing);
```

Ở record mode:

1. `pricing.unitPrice("BOOK")` được gọi để **ghi kỳ vọng** về method và đối số.
2. `expect(...)` nhận thông tin lời gọi đó từ EasyMock.
3. `andReturn(...)` xác định phản hồi khi invocation khớp trong replay mode.
4. Sau `replay(pricing)`, SUT gọi `unitPrice("BOOK")` sẽ nhận `125.00`.

### Default call count là gì?

Một kỳ vọng với `andReturn(value)` thông thường đòi **một lần gọi** nếu không chỉ định số lần khác:

```java
expect(pricing.unitPrice("BOOK"))
        .andReturn(new BigDecimal("125.00"))
        .once();
```

Có thể coi `once()` là cách viết **tường minh** số lần bắt buộc. Nếu SUT gọi không đủ, `verify` có thể phát hiện; nếu gọi quá mức so với kỳ vọng không có khả năng khớp thêm, invocation thừa có thể bị coi là unexpected.

Đừng dùng call-count như một mục tiêu độc lập nếu nghiệp vụ chỉ quan tâm tổng tiền. Việc yêu cầu “tra giá đúng một lần” có thể giòn nếu code thêm cache, batch lookup hoặc bỏ một truy vấn thừa mà vẫn cho kết quả đúng.

### `andReturn` không chạy logic nghiệp vụ

Nếu một test chỉ làm:

```java
expect(pricing.unitPrice("BOOK"))
        .andReturn(new BigDecimal("125.00"));
replay(pricing);

assertEquals(
        new BigDecimal("125.00"),
        pricing.unitPrice("BOOK"));
verify(pricing);
```

thì test chủ yếu chứng minh **EasyMock trả lại giá trị đã cấu hình**, không chứng minh `CheckoutService` tính tiền hay xử lý nhánh thành công. Trong test nghiệp vụ, hãy **gọi SUT thật**, rồi assert kết quả SUT tính.

## 5. Khai báo nhiều kết quả và số lần gọi

EasyMock cho phép điều chỉnh phạm vi số lần invocation.

```java
expect(pricing.unitPrice("BOOK"))
        .andReturn(new BigDecimal("125.00"))
        .times(2);
```

Một số cách biểu đạt:

| Cấu hình | Ý nghĩa |
| --- | --- |
| `once()` | Chính xác một lần. |
| `times(2)` | Chính xác hai lần. |
| `times(2, 4)` | Từ hai đến bốn lần. |
| `atLeastOnce()` | Ít nhất một lần. |
| `anyTimes()` | Không giới hạn số lần, kể cả có thể không gọi. |
| `andStubReturn(value)` | Tạo phản hồi kiểu stub không ràng buộc số lần bắt buộc như expectation thông thường. |

### Nhiều phản hồi nối tiếp cho cùng lời gọi

```java
expect(statusPort.read("JOB-1"))
        .andReturn("PENDING")
        .once();

expect(statusPort.read("JOB-1"))
        .andReturn("DONE")
        .once();
```

Sau `replay(statusPort)`, lời gọi đầu được kỳ vọng trả `PENDING`; lời gọi sau trả `DONE` theo các kỳ vọng đã ghi. Đây là cách mô phỏng **polling**, không phải mẫu chung cho mọi test.

Nếu test chỉ muốn một phản hồi nhất quán bất kể số lần tra, có thể dùng:

```java
expect(statusPort.read("JOB-1"))
        .andStubReturn("DONE");
```

Chọn số lần theo hợp đồng:

- **Chính xác hai lần** nếu retry/poll count là chính sách phải bảo vệ.
- **Cho phép nhiều lần** nếu hệ thống có thể tối ưu truy vấn mà kết quả bên ngoài không đổi.
- **Nhiều kỳ vọng phân biệt đối số** nếu mỗi input phải nhận giá trị khác.

Đừng dùng `anyTimes()` chỉ để làm test xanh khi có invocation thừa chưa được giải thích. Nó có thể che loop vô hạn, retry không giới hạn hoặc truy vấn không mong muốn.

### Số lần ghi với nhiều kết quả: tránh vô tình áp dụng sai kỳ vọng

EasyMock ghi kỳ vọng theo cấu hình. Nếu kịch bản cần thứ tự trả giá trị chính xác, hãy ghi mỗi lần/nhóm lần rõ ràng và test đúng sequence được dự kiến. Nếu không chắc API mock nào đã được gọi mấy lần, kiểm tra SUT trước khi thêm nhiều `times(...)`.

## 6. Ném ngoại lệ bằng `andThrow(...)`

Phụ thuộc có thể thất bại. Với method **có giá trị trả về**:

```java
PaymentPort payment = createMock(PaymentPort.class);

expect(payment.charge(
        "ORD-101", new BigDecimal("250.00")))
        .andThrow(new PaymentDeclinedException("declined"));

replay(payment);
```

Khi SUT gọi `charge(...)` với đối số đã record, mock ném `PaymentDeclinedException`. Assertion phải kiểm tra **SUT phản ứng với ngoại lệ đó như thế nào**:

```java
PaymentDeclinedException error = assertThrows(
        PaymentDeclinedException.class,
        () -> sut.checkout(validRequest()));

assertEquals("declined", error.getMessage());
verify(payment);
```

Không có bảo đảm rằng “mock đã ném đúng” đồng nghĩa **logic bù trừ của service** đã làm đúng. Nếu service phải release reservation hoặc ghi trạng thái chờ, cần thêm test và verification đúng cổng.

### Checked exception và chữ ký Java

Với checked exception (ví dụ `IOException`), method mock được record phải có hợp đồng phù hợp cho loại lỗi đó. Java/EasyMock có thể từ chối khai báo những exception không phù hợp với method theo quy tắc API. Đừng dùng một runtime exception tùy tiện để mô phỏng mọi tình huống timeout nếu sản phẩm phân biệt **definitive failure** với **unknown outcome**.

## 7. Method `void`: dùng `expectLastCall()`, không dùng `expect(voidMethod())`

Một khác biệt cực kỳ quan trọng:

```java
interface NoticePort {
    void sendReceipt(
            String email, String orderId, BigDecimal amount);
}
```

Method `void` **không có giá trị** để truyền vào `expect(...)`. Đoạn sau **không biên dịch**:

```java
// SAI: void không thể dùng làm đối số của expect(...).
// expect(notices.sendReceipt(email, orderId, total));
```

Thay vào đó, trong **record mode**:

```java
notices.sendReceipt(
        "buyer@example.test",
        "ORD-101",
        new BigDecimal("250.00"));

expectLastCall().once();
```

Các bước:

1. Gọi method `void` trên mock ở record mode.
2. EasyMock ghi nhận invocation cuối cùng.
3. `expectLastCall()` lấy expectation vừa ghi để cấu hình `once`, `times` hoặc lỗi.
4. `replay(notices)` chuyển sang chế độ thực thi.
5. SUT gọi method trong replay; `verify(notices)` kiểm tra invocation bắt buộc đã xảy ra.

### Method `void` ném ngoại lệ

```java
notices.sendReceipt(
        "buyer@example.test",
        "ORD-101",
        new BigDecimal("250.00"));

expectLastCall()
        .andThrow(new IllegalStateException("mail offline"));

replay(notices);
```

Khi SUT gọi `sendReceipt(...)`, mock ném lỗi. Đây là lựa chọn phù hợp để kiểm tra code nghiệp vụ xử lý lỗi gửi email. **Không nên** dùng kiểu `Mockito.doThrow(...).when(mock).voidMethod(...)` vào EasyMock; API và vòng đời hai thư viện khác nhau.

### Method `void` có cần luôn gọi `expectLastCall()`?

Trong nhiều tình huống, lời gọi `void` trong record mode tự tạo expectation một lần và `expectLastCall()` chỉ cần khi muốn tùy chỉnh call count/ngoại lệ. Tuy vậy, viết `expectLastCall().once()` làm **ý định rõ ràng** và là một thói quen phù hợp khi học EasyMock.

## 8. Ví dụ hoàn chỉnh: Java 17 + JUnit 5 + EasyMock

Ta xây dựng một test file tự chứa để người học thấy rõ **mock nào cần expectation ở từng nhánh**, cách gọi `replay` trước Act và `verify` sau Assert.

### Hợp đồng nghiệp vụ

- Đầu vào sai → ném `IllegalArgumentException` **trước khi gọi bất kỳ cổng nào**.
- Hàng không giữ được → ném `OutOfStockException`, **không tra giá, không charge, không email**.
- Giữ hàng thành công → tra giá, tính tổng, charge và gửi receipt.
- Gateway từ chối → ném `PaymentDeclinedException`, **không gửi receipt thành công**.
- Gửi receipt lỗi → SUT truyền lỗi lên caller; test xác nhận charge đã xảy ra.
- Một expectation mặc định tương ứng một invocation bắt buộc, còn mock chưa có kỳ vọng không được gọi.

Đây là **một lớp test Java 17+ độc lập** với JUnit Jupiter và thư viện EasyMock:

```java
import static org.easymock.EasyMock.*;
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CheckoutServiceEasyMockTest {

    record CheckoutInput(
            String orderId,
            String sku,
            int quantity,
            String email) { }

    record Receipt(
            String orderId,
            BigDecimal total,
            String paymentId) { }

    interface InventoryPort {
        boolean reserve(String sku, int quantity);
    }

    interface PricingPort {
        BigDecimal unitPrice(String sku);
    }

    interface PaymentPort {
        String charge(String orderId, BigDecimal amount);
    }

    interface NoticePort {
        void sendReceipt(
                String email,
                String orderId,
                BigDecimal amount);
    }

    static final class OutOfStockException
            extends RuntimeException {
        OutOfStockException(String sku) {
            super("out of stock: " + sku);
        }
    }

    static final class PaymentDeclinedException
            extends RuntimeException {
        PaymentDeclinedException(String message) {
            super(message);
        }
    }

    static final class CheckoutService {
        private final InventoryPort inventory;
        private final PricingPort pricing;
        private final PaymentPort payment;
        private final NoticePort notices;

        CheckoutService(
                InventoryPort inventory,
                PricingPort pricing,
                PaymentPort payment,
                NoticePort notices) {
            this.inventory = inventory;
            this.pricing = pricing;
            this.payment = payment;
            this.notices = notices;
        }

        Receipt checkout(CheckoutInput input) {
            if (input == null
                    || input.orderId() == null
                    || input.orderId().isBlank()
                    || input.sku() == null
                    || input.sku().isBlank()
                    || input.quantity() <= 0
                    || input.email() == null
                    || input.email().isBlank()) {
                throw new IllegalArgumentException(
                        "invalid checkout");
            }

            if (!inventory.reserve(
                    input.sku(), input.quantity())) {
                throw new OutOfStockException(input.sku());
            }

            BigDecimal unit = pricing.unitPrice(input.sku());

            if (unit == null || unit.signum() < 0) {
                throw new IllegalStateException(
                        "invalid catalog price");
            }

            BigDecimal total = unit.multiply(
                    BigDecimal.valueOf(input.quantity()));

            String paymentId = payment.charge(
                    input.orderId(), total);

            if (paymentId == null || paymentId.isBlank()) {
                throw new IllegalStateException(
                        "missing payment reference");
            }

            notices.sendReceipt(
                    input.email(), input.orderId(), total);

            return new Receipt(
                    input.orderId(), total, paymentId);
        }
    }

    private InventoryPort inventory;
    private PricingPort pricing;
    private PaymentPort payment;
    private NoticePort notices;
    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // Mỗi test có mock mới, không cần reset/reuse.
        inventory = createMock(InventoryPort.class);
        pricing = createMock(PricingPort.class);
        payment = createMock(PaymentPort.class);
        notices = createMock(NoticePort.class);

        // SUT THẬT, bốn cổng được inject.
        sut = new CheckoutService(
                inventory, pricing, payment, notices);
    }

    static CheckoutInput validInput() {
        return new CheckoutInput(
                "ORD-101", "BOOK", 2,
                "buyer@example.test");
    }

    @Test
    void thanh_cong_expect_andReturn_va_void_expectLastCall() {
        // RECORD: mô tả từng invocation bắt buộc.
        expect(inventory.reserve("BOOK", 2))
                .andReturn(true);

        expect(pricing.unitPrice("BOOK"))
                .andReturn(new BigDecimal("125.00"));

        expect(payment.charge(
                "ORD-101", new BigDecimal("250.00")))
                .andReturn("PAY-101");

        // Method void: gọi trước, expectLastCall sau.
        notices.sendReceipt(
                "buyer@example.test",
                "ORD-101",
                new BigDecimal("250.00"));
        expectLastCall().once();

        // REPLAY: từ đây các lời gọi là execution.
        replay(inventory, pricing, payment, notices);

        // ACT: chạy logic nghiệp vụ thật.
        Receipt result = sut.checkout(validInput());

        // ASSERT: tính toán của SUT, không chỉ của mock.
        assertAll("checkout receipt",
                () -> assertEquals("ORD-101", result.orderId()),
                () -> assertEquals(
                        new BigDecimal("250.00"), result.total()),
                () -> assertEquals("PAY-101", result.paymentId())
        );

        // VERIFY: tất cả expected calls đã xảy ra.
        verify(inventory, pricing, payment, notices);
    }

    @Test
    void dau_vao_sai_khong_goi_bat_ky_dependency_nao() {
        // Không RECORD kỳ vọng nào:
        // standard mock sẽ không cho phép invocation bất ngờ.
        replay(inventory, pricing, payment, notices);

        CheckoutInput invalid = new CheckoutInput(
                "ORD-101", "BOOK", 0,
                "buyer@example.test");

        IllegalArgumentException failure = assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(invalid));

        assertEquals("invalid checkout", failure.getMessage());

        verify(inventory, pricing, payment, notices);
    }

    @Test
    void het_hang_dung_truoc_khi_tra_gia_hoac_charge() {
        expect(inventory.reserve("BOOK", 2))
                .andReturn(false);

        // Pricing, payment, notices không có expectation:
        // nếu SUT vô tình gọi, standard mock báo lỗi.
        replay(inventory, pricing, payment, notices);

        OutOfStockException failure = assertThrows(
                OutOfStockException.class,
                () -> sut.checkout(validInput()));

        assertEquals(
                "out of stock: BOOK", failure.getMessage());

        verify(inventory, pricing, payment, notices);
    }

    @Test
    void payment_tu_choi_khong_gui_bien_nhan() {
        PaymentDeclinedException rejected =
                new PaymentDeclinedException("declined");

        expect(inventory.reserve("BOOK", 2))
                .andReturn(true);

        expect(pricing.unitPrice("BOOK"))
                .andReturn(new BigDecimal("125.00"));

        expect(payment.charge(
                "ORD-101", new BigDecimal("250.00")))
                .andThrow(rejected);

        // Không record sendReceipt: nhánh này phải dừng.
        replay(inventory, pricing, payment, notices);

        PaymentDeclinedException actual = assertThrows(
                PaymentDeclinedException.class,
                () -> sut.checkout(validInput()));

        assertSame(rejected, actual);
        verify(inventory, pricing, payment, notices);
    }

    @Test
    void void_notice_co_the_nem_ngoai_le() {
        IllegalStateException mailError =
                new IllegalStateException("mail offline");

        expect(inventory.reserve("BOOK", 2))
                .andReturn(true);

        expect(pricing.unitPrice("BOOK"))
                .andReturn(new BigDecimal("125.00"));

        expect(payment.charge(
                "ORD-101", new BigDecimal("250.00")))
                .andReturn("PAY-101");

        notices.sendReceipt(
                "buyer@example.test",
                "ORD-101",
                new BigDecimal("250.00"));
        expectLastCall().andThrow(mailError);

        replay(inventory, pricing, payment, notices);

        IllegalStateException actual = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(validInput()));

        assertSame(mailError, actual);

        // Đã charge trước khi lỗi email xảy ra.
        // Test này không giả định thanh toán được rollback.
        verify(inventory, pricing, payment, notices);
    }

    @Test
    void catalog_tra_gia_khong_hop_le_khong_duoc_charge() {
        expect(inventory.reserve("BOOK", 2))
                .andReturn(true);

        expect(pricing.unitPrice("BOOK"))
                .andReturn(null);

        replay(inventory, pricing, payment, notices);

        IllegalStateException failure = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(validInput()));

        assertEquals(
                "invalid catalog price", failure.getMessage());

        verify(inventory, pricing, payment, notices);
    }
}
```

### Vì sao các test trên đúng trọng tâm?

| Test | Cách record | Điều test bảo vệ |
| --- | --- | --- |
| Thành công | `andReturn` cho dữ liệu; `expectLastCall().once()` cho void. | Tổng tiền, payment ID và receipt; mọi lời gọi bắt buộc đã xảy ra. |
| Input sai | Không ghi expectation. | Validation phải chặn tất cả cổng ngoài. |
| Hết hàng | Chỉ expect `reserve → false`. | Không được tra giá/charge/notice sau khi giữ hàng thất bại. |
| Payment từ chối | `andThrow(rejected)` cho method có return. | SUT truyền lỗi; không được gửi receipt thành công. |
| Email lỗi | `expectLastCall().andThrow(mailError)`. | Ngoại lệ ở void method đi qua SUT; charge đã xảy ra trước đó. |
| Giá null | `andReturn(null)`. | SUT từ chối dữ liệu catalog không hợp lệ trước khi charge. |

**Điểm cần nhớ:** Với standard mock, **việc không record một interaction** cũng có ý nghĩa. Nếu SUT gọi vào dependency khi không có kỳ vọng phù hợp, EasyMock báo unexpected call. Điều đó khác với Mockito mock mặc định thường có thể trả giá trị mặc định khi method chưa stub và cho phép bạn verify sau.

### Giới hạn nghiệp vụ của ví dụ

Ví dụ không xử lý rollback/refund nếu đã charge nhưng gửi email lỗi. Đây là một quyết định **chưa được định nghĩa trong SUT minh họa**, không phải khuyến nghị bỏ qua bù trừ ở hệ thống thật. Một checkout thực có thể dùng outbox, retry notice, hoặc workflow bù trừ với trạng thái rõ. Không thêm expectation `refund(...)` vào test khi SUT và hợp đồng chưa có hành vi đó.

## 9. Khi nào gọi `replay(...)` và `verify(...)`?

### Trước Act: `replay` tất cả mock mà SUT có thể sử dụng

```java
replay(inventory, pricing, payment, notices);

Receipt receipt = sut.checkout(validInput());
```

Nếu mock `payment` chưa được chuyển sang replay, tương tác của SUT với `payment` không được đánh giá như expectation đã ghi. Đặt `replay(...)` **sau khi đã ghi đủ kỳ vọng** và **trước khi gọi SUT**.

### Sau Assert: `verify` các mock chứa kỳ vọng

```java
assertEquals(
        new BigDecimal("250.00"), receipt.total());

verify(inventory, pricing, payment, notices);
```

`verify(...)` kiểm tra expectation về số lần gọi, không thay thế assertion về giá trị do SUT trả ra. Nếu một expected call không xảy ra, có thể fail tại `verify`; nếu một unexpected call xảy ra, mock thường báo ngay tại invocation trong replay mode.

### Vì sao không gom `verify` vào `@AfterEach` mặc định?

Một số suite có thể tự động verify ở cleanup, nhưng nếu assertion nghiệp vụ thất bại trước, lỗi verify thứ hai có thể che hoặc làm thông báo rối hơn tùy cách runner xử lý. Với ví dụ mới học, để **record – replay – act – assert – verify** nằm trong từng test thường dễ theo dõi. Nếu dùng `EasyMockSupport`, cần hiểu rõ vòng đời của mock và cách chạy `replayAll()/verifyAll()`.

## 10. Matcher trong `expect`: đúng đối số mới có phản hồi

EasyMock khớp đối số theo giá trị hoặc matcher. Ví dụ literal:

```java
expect(pricing.unitPrice("BOOK"))
        .andReturn(new BigDecimal("125.00"));
```

Nếu SUT gọi `unitPrice("PEN")` thì expectation này không khớp; standard mock có thể báo unexpected call, không tự suy ra “PEN cũng có giá 125”.

### Matcher thường gặp

```java
import static org.easymock.EasyMock.eq;
import static org.easymock.EasyMock.anyString;
import static org.easymock.EasyMock.isA;
import static org.easymock.EasyMock.isNull;
```

| Matcher | Ý nghĩa tổng quát | Khi cân nhắc |
| --- | --- | --- |
| `eq("BOOK")` | Giá trị tương đương theo equality. | SKU phải chính xác. |
| `anyString()` | Chấp nhận tham số string theo quy tắc matcher. | Nội dung chuỗi không thuộc điều kiện cần kiểm tra. |
| `isA(ChargeRequest.class)` | Đối số thuộc kiểu mong đợi. | Chỉ quan tâm request đúng loại; không quan tâm mọi field. |
| `isNull()` | Chờ giá trị null. | Kiểm thử hợp đồng null rõ ràng. |
| `capture(captor)` | Thu đối số thực khi replay. | Cần assert nhiều field của request sau Act. |

**Đừng nới matcher chỉ để test xanh.** Nếu SKU quyết định giá, `anyString()` có thể che việc SUT gửi nhầm mã.

### Không trộn matcher và giá trị literal trong cùng một lời gọi

Một quy tắc quan trọng của EasyMock là: **nếu sử dụng matcher cho một tham số, cần dùng matcher cho tất cả tham số của invocation đó**.

Sai:

```java
// SAI: một matcher nhưng tham số còn lại là literal.
// expect(payment.charge(eq("ORD-101"),
//         new BigDecimal("250.00")))
//     .andReturn("PAY-101");
```

Đúng:

```java
expect(payment.charge(
        eq("ORD-101"),
        eq(new BigDecimal("250.00"))))
        .andReturn("PAY-101");
```

Hoặc không cần matcher:

```java
expect(payment.charge(
        "ORD-101",
        new BigDecimal("250.00")))
        .andReturn("PAY-101");
```

**Dùng literal khi có thể** thường ngắn và rõ hơn. Matchers là lựa chọn có mục đích, không phải yêu cầu bắt buộc cho mọi tham số.

### Equality của `BigDecimal` có scale

`new BigDecimal("250.0").equals(new BigDecimal("250.00"))` trả `false` do khác scale. Khi test cần khớp số tiền theo **giá trị số học**, có thể cân nhắc matcher `cmpEq(...)` của EasyMock dành cho kiểu `Comparable`, hoặc matcher tùy chỉnh phù hợp; khi scale là hợp đồng, giữ `eq(expected)`.

Ví dụ:

```java
expect(payment.charge(
        eq("ORD-101"),
        cmpEq(new BigDecimal("250.00"))))
        .andReturn("PAY-101");
```

Matcher `cmpEq` dựa trên `Comparable.compareTo(...)`, nên hai giá trị `BigDecimal` khác scale nhưng bằng số học có thể khớp. Phải chọn dựa theo hợp đồng tiền tệ; không đổi sang matcher rộng chỉ để bỏ qua dữ liệu sai.

## 11. `Capture` trong EasyMock: tương đương ý tưởng `ArgumentCaptor`

Mockito sử dụng `ArgumentCaptor<T>` với `verify(...)` để lấy tham số thật. EasyMock có `Capture<T>` và `capture(...)` trong quá trình khai báo expectation.

Ví dụ một cổng:

```java
record ChargeRequest(
        String orderId,
        BigDecimal amount,
        String currency) { }

interface Gateway {
    String charge(ChargeRequest request);
}
```

Dùng EasyMock:

```java
Gateway gateway = createMock(Gateway.class);

Capture<ChargeRequest> captured = newCapture();

expect(gateway.charge(capture(captured)))
        .andReturn("PAY-101");

replay(gateway);

// Act: service thật gửi ChargeRequest tới gateway.
// SUT được giả định đã inject gateway.
Receipt receipt = sut.checkout(validInput());

ChargeRequest sent = captured.getValue();

assertAll("charge request",
        () -> assertEquals("ORD-101", sent.orderId()),
        () -> assertEquals(
                new BigDecimal("250.00"), sent.amount()),
        () -> assertEquals("VND", sent.currency())
);

verify(gateway);
```

Đây là **minh họa riêng**, không ghép trực tiếp vào `CheckoutService` ở mục 8 (ở đó `PaymentPort.charge` nhận hai tham số riêng). Muốn chạy đoạn này, cần SUT tương ứng dùng `Gateway.charge(ChargeRequest)` và import `org.easymock.Capture`, `EasyMock.newCapture`, `EasyMock.capture`.

Lưu ý:

1. `capture(...)` đăng ký matcher ở **record mode**.
2. Khi invocation xảy ra ở replay mode, EasyMock lưu đối số thực.
3. `getValue()` có ý nghĩa khi đã có capture; đừng gọi trước Act.
4. Captor thường giữ **reference**, không tự deep-copy DTO mutable; nếu SUT sửa request sau khi gửi, dữ liệu quan sát có thể thay đổi.
5. Nếu hợp đồng yêu cầu đúng toàn bộ DTO và DTO có equality tốt, expectation với expected object cụ thể thường gọn hơn.

## 12. Mô phỏng lỗi với nhiều nhánh khác đối số

Giả sử cùng method được gọi cho nhiều tier:

```java
expect(discounts.percentFor("VIP"))
        .andReturn(10);

expect(discounts.percentFor("REGULAR"))
        .andReturn(0);

replay(discounts);
```

Khi SUT gọi đúng tier, EasyMock chọn expectation phù hợp. Một lời gọi `"GUEST"` không có expectation sẽ là unexpected trên standard mock.

Khác với những API default-return dễ tạo test xanh giả, EasyMock buộc test suy nghĩ về những lời gọi được phép. Tuy nhiên, một setup quá đầy đủ có thể làm test **ràng buộc vào số lần và đối số của các lời gọi không thuộc hợp đồng**, gây giòn.

### Tránh ghi mọi nhánh trong một test chỉ chạy một nhánh

```java
// Nếu test chỉ gọi VIP:
// expect(discounts.percentFor("VIP")).andReturn(10);
// expect(discounts.percentFor("REGULAR")).andReturn(0);
```

Khi `verify(discounts)`, expectation `REGULAR` bắt buộc nhưng không được thực hiện có thể làm test thất bại. Giải pháp đúng thường là **chỉ khai báo expectation cho nhánh đang test**, hoặc làm test riêng cho từng nhánh; không cần nới tất cả thành `anyTimes()`.

## 13. Standard mock và nice mock: nhận diện lời gọi bị cấm

Một test validation cần chứng minh **không gọi payment**.

Với standard mock:

```java
PaymentPort payment = createMock(PaymentPort.class);
replay(payment);

// Nếu SUT vô tình gọi payment.charge(...) trong replay,
// đây là unexpected call vì không có expectation nào.
assertThrows(IllegalArgumentException.class,
        () -> sut.checkout(invalidInput));

verify(payment);
```

Snippet giả định SUT nhận đúng `payment` và các phụ thuộc cần thiết đã được cấu hình. Một cách dùng `createNiceMock(PaymentPort.class)` thay cho standard mock có thể làm lỗi gọi payment bị **bỏ qua**, và test không bắt được side effect bị cấm.

### Nên làm gì nếu phụ thuộc có logging/metric hợp lệ?

Nếu một method phụ thuộc nhận nhiều lời gọi mà chúng **không phải hợp đồng cần bảo vệ**, có vài hướng:

- Chọn abstraction nhỏ và mock đúng method cần kiểm soát.
- Cho phép một số lời gọi không quan trọng với expectation tường minh nhưng số lần linh hoạt khi thực sự cần.
- Dùng fake hoặc test theo kết quả thay vì kiểm tra mọi chi tiết helper.
- Dùng nice mock **có lý do cụ thể**, không biến nó thành mặc định cho toàn bộ test suite.

**Tiêu chí:** lời gọi ngoài expectation có **không được phép xảy ra** hay chỉ là chi tiết implementation? Câu trả lời quyết định nên dùng standard, nice, strict hoặc thay đổi thiết kế test.

## 14. Strict mock và thứ tự tương tác

`createStrictMock` ghi nhận **thứ tự invocation** của một mock.

Ví dụ API trạng thái:

```java
interface WorkflowPort {
    void begin(String id);
    void commit(String id);
}

WorkflowPort workflow = createStrictMock(WorkflowPort.class);

// RECORD đúng trình tự:
workflow.begin("ORD-101");
expectLastCall().once();

workflow.commit("ORD-101");
expectLastCall().once();

replay(workflow);

// Gọi SUT thật, kỳ vọng begin rồi commit.
sut.execute("ORD-101");

verify(workflow);
```

Nếu SUT gọi `commit` trước `begin`, strict mock có thể thất bại ngay tại invocation.

### Khi nào strict giúp ích?

- Giao thức bắt buộc **mở giao dịch trước khi commit**.
- Phải **xác thực trước khi gửi thao tác nhạy cảm**.
- Một kết nối phải **handshake trước khi truyền dữ liệu**.

### Khi nào strict làm test giòn?

Nếu service gọi hai method độc lập trên cùng dependency, thứ tự không thuộc yêu cầu. Một refactor hợp lệ đổi thứ tự có thể làm strict mock thất bại.

Đối với **nhiều mock**, hãy phân biệt thứ tự theo từng mock và thứ tự liên mock. Tạo hai `createStrictMock(...)` riêng không tự tạo một cơ chế thứ tự chung. Nếu hợp đồng cần tổng thứ tự qua nhiều interface, dùng `IMocksControl` strict chung hoặc thiết kế một cổng giao thức có ý nghĩa rõ hơn. Đừng triển khai ordering toàn cục chỉ vì test muốn ghi lại từng bước nội bộ.

## 15. `IMocksControl` và `EasyMockSupport`: đơn giản hóa nhiều mock

Khi có nhiều dependency, bạn có thể muốn điều khiển chúng bằng một control chung:

```java
IMocksControl control = createControl();

PricingPort pricing = control.createMock(PricingPort.class);
PaymentPort payment = control.createMock(PaymentPort.class);

expect(pricing.unitPrice("BOOK"))
        .andReturn(new BigDecimal("125.00"));

expect(payment.charge(
        "ORD-101", new BigDecimal("250.00")))
        .andReturn("PAY-101");

control.replay();

// Act: SUT thật chạy.
Receipt result = sut.checkout(validInput());

control.verify();
```

Đây là **khung minh họa** cần SUT tương ứng và import `org.easymock.IMocksControl`. Khi dùng `createControl()`, những mock tạo qua control đó có thể được replay/verify cùng nhau. Tùy chế độ control, bạn có thể quản lý chính sách strict/nice ở mức nhóm.

EasyMock cũng có `EasyMockSupport` để quản lý một tập mock và gọi `replayAll()`/`verifyAll()`. Đó là tiện ích giảm boilerplate, không đổi bản chất **record → replay → verify**.

**Khuyến nghị cho người mới:** ban đầu dùng `createMock(...)` và `replay(mock1, mock2, ...)`, `verify(mock1, mock2, ...)` cho rõ. Chỉ chọn control/support khi số lượng mock lớn và sự nhóm đó mang lại lợi ích thực.

## 16. EasyMock so với Mockito: không trộn hai mô hình

Đây là phần quan trọng vì module đang tập trung thực hành **test double và Mockito**.

| Chủ đề | EasyMock | Mockito |
| --- | --- | --- |
| Tạo mock | `EasyMock.createMock(Type.class)` | `Mockito.mock(Type.class)`, `@Mock`. |
| Stub method trả giá trị | `expect(mock.read(...)).andReturn(x)` | `when(mock.read(...)).thenReturn(x)`. |
| Stub method ném lỗi | `expect(mock.read(...)).andThrow(ex)` | `when(mock.read(...)).thenThrow(ex)`. |
| Method `void` được mong đợi | Gọi method trong record mode rồi `expectLastCall()`. | Thường verify sau Act; `doThrow(...).when(mock).voidMethod(...)` nếu cần stub exception. |
| Chuyển sang chế độ thực thi | **Phải** `replay(mock)`. | Không có bước replay tương đương. |
| Kiểm tra tương tác | `verify(mock)` đối chiếu kỳ vọng đã record. | `verify(mock).method(...)` ghi rõ tương tác sau Act. |
| Lời gọi chưa khai báo | Standard mock thường báo unexpected. | Mock thường trả giá trị mặc định nếu chưa stub; verification có thể kiểm tra sau. |
| Mặc định số lần gọi của một expectation | Thường một lần; `times`/`anyTimes` điều chỉnh. | Stubbing không tự ép invocation phải xảy ra, nhưng strict stubbing có thể kiểm tra stub thừa. |
| Kiểm tra thứ tự | `createStrictMock` hoặc control strict. | `InOrder` cho tương tác cần thiết. |
| Capture argument | `Capture<T>` và `capture(...)` trong expectation. | `ArgumentCaptor<T>` thường đi cùng `verify(...)`. |
| Phong cách chính | **Ghi kỳ vọng trước rồi chạy**. | **Stub trước, chạy, verify sau**. |

### Ví dụ tương ứng với cùng một cổng

EasyMock:

```java
PricingPort pricing = EasyMock.createMock(PricingPort.class);

EasyMock.expect(pricing.unitPrice("BOOK"))
        .andReturn(new BigDecimal("125.00"));

EasyMock.replay(pricing);

// SUT thực thi...
EasyMock.verify(pricing);
```

Mockito:

```java
PricingPort pricing = Mockito.mock(PricingPort.class);

Mockito.when(pricing.unitPrice("BOOK"))
        .thenReturn(new BigDecimal("125.00"));

// SUT thực thi...
Mockito.verify(pricing).unitPrice("BOOK");
```

**Sai lầm thường gặp:** tạo mock bằng `EasyMock.createMock` nhưng dùng `Mockito.when(...)` hoặc `Mockito.verify(...)` trên nó. Một đối tượng do EasyMock quản lý không phải tự động là Mockito mock. Chọn một framework thống nhất cho một test double; nếu dự án đồng thời dùng cả hai thư viện, phải biết mỗi mock thuộc framework nào.

### Không coi hai thư viện là hoán đổi một-một

Cả hai đều cô lập dependency, nhưng:

- Một test EasyMock có thể rất nhạy với những invocation không được record.
- Một test Mockito có thể tập trung vào trạng thái/kết quả rồi chỉ verify tương tác quan trọng.
- Chuyển test sang framework khác cần đánh giá **hợp đồng kiểm thử**, không chỉ dịch tên hàm từng dòng.

## 17. Tránh tạo test giòn vì verification quá chặt

EasyMock có xu hướng khiến người viết test khai báo mọi lời gọi cần chạy trong giai đoạn record. Điều này có lợi với giao thức chặt, nhưng có thể dẫn tới **over-specification**.

Ví dụ việc tính tiền có thể chỉ cần:

```java
expect(pricing.unitPrice("BOOK"))
        .andReturn(new BigDecimal("125.00"));
```

Nếu SUT thêm một lần tra cache không đổi kết quả, standard mock có thể coi đó là unexpected call. Câu hỏi cần đặt ra:

1. **Số lần tra giá có phải hợp đồng?** Nếu có, expectation một lần là phù hợp.
2. **Chỉ tổng tiền mới là hợp đồng?** Nếu vậy, có thể dùng một stub linh hoạt hoặc fake catalog.
3. **Cần phát hiện lỗi quá nhiều request sang gateway trả phí?** Có thể giữ giới hạn số lần cụ thể.
4. **Có thể refactor service để giảm lộ chi tiết lookup?** Một test chỉ assert kết quả và hiệu ứng quan trọng có thể bền hơn.

### Cách cân bằng

- **Dữ liệu để SUT tính toán:** có thể dùng stub/fake và assertion kết quả.
- **Lệnh có tác dụng ngoài hệ thống:** thanh toán, gửi email, xóa dữ liệu — nên có expectation đúng tham số và số lần.
- **Helper nội bộ hoặc query không mang hợp đồng:** tránh khóa thứ tự/số lần nếu không cần.
- **Quy trình bắt buộc theo thứ tự:** chọn strict mock/control theo yêu cầu, không dùng cho mọi tương tác.

Đừng bật nice mock hoặc `anyTimes()` tràn lan chỉ để vượt qua những lỗi unexpected call; làm vậy có thể bỏ lọt giao dịch ngoài ý muốn. Hãy xác định **mức độ hợp đồng** của từng cổng.

## 18. Test nhánh lỗi: expectation không được thỏa mãn là tín hiệu gì?

Giả sử test record:

```java
expect(inventory.reserve("BOOK", 2))
        .andReturn(false);

expect(payment.charge(
        "ORD-101", new BigDecimal("250.00")))
        .andReturn("PAY-101");
```

Nhưng SUT hợp lệ dừng ngay vì hết hàng và **không gọi payment**. Nếu test gọi `verify(payment)`, expectation charge **không được thỏa mãn**; test thất bại.

Đây là lỗi **Arrange**, không phải SUT. Đừng thêm expectation cho payment ở nhánh **không được phép thu tiền**.

Thiết lập đúng:

```java
expect(inventory.reserve("BOOK", 2))
        .andReturn(false);

// Payment mock KHÔNG có kỳ vọng gọi.
replay(inventory, payment);

assertThrows(OutOfStockException.class,
        () -> sut.checkout(validInput()));

verify(inventory, payment);
```

Với standard payment mock, nếu SUT lỡ gọi payment, test thất bại vì unexpected call. Kịch bản như vậy diễn đạt rõ hợp đồng hơn.

## 19. Những lỗi thường gặp và cách đọc

| Triệu chứng | Nguyên nhân cần xem | Hướng khắc phục |
| --- | --- | --- |
| “Unexpected method call” khi SUT chạy | Lời gọi không được record hoặc đối số/số lần không khớp. | So sánh invocation thực tế với expectation, xem matcher và nhánh SUT. |
| “Expectation failure” tại `verify` | Một lời gọi bắt buộc chưa xảy ra đủ lần. | Bỏ expectation thừa hoặc sửa SUT theo hợp đồng. |
| Mock nhận lời gọi nhưng không trả giá như mong đợi | Quên `replay`, record nhầm mock, matcher sai hoặc lời gọi ở pha không đúng. | Kiểm tra thứ tự record/replay và reference được inject. |
| Không biên dịch `expect(voidMethod())` | Method `void` không trả giá trị. | Gọi method trong record, rồi `expectLastCall()`. |
| EasyMock matcher báo lỗi | Trộn matcher với literal trong cùng invocation hoặc dùng matcher sai loại. | Dùng matcher cho **toàn bộ tham số** khi đã dùng một matcher. |
| Test fail khi refactor đổi thứ tự method | Strict mock đang kiểm tra một thứ tự không thuộc hợp đồng. | Chuyển standard hoặc chỉ ràng buộc thứ tự cần thiết. |
| Nice mock không phát hiện email bị gửi sai nhánh | Lời gọi ngoài expectation có thể bị bỏ qua. | Dùng standard mock hoặc expectation/kiểm tra rõ hiệu ứng bị cấm. |
| `verify` không nhận kỳ vọng trong test nhánh lỗi | Stub/expectation chung cho mọi test, nhánh đó không sử dụng. | Chỉ record expectation thuộc kịch bản. |
| Mockito báo `NotAMockException` trên EasyMock object | Dùng sai framework để verify. | Dùng `EasyMock.verify(...)` cho EasyMock mock. |
| Test pass nhưng kết quả tiền sai không được phát hiện | Chỉ kiểm tra lời gọi mock, không assert kết quả. | Thêm JUnit assertions trên SUT thật. |

### Một lỗi đặc biệt: `replay` quá sớm

```java
PricingPort pricing = createMock(PricingPort.class);

replay(pricing);

// SAI: bây giờ đã ở replay mode,
// không thể record expectation theo cách thông thường.
// expect(pricing.unitPrice("BOOK"))
//         .andReturn(new BigDecimal("125.00"));
```

Hãy record **trước `replay`**. Khi kịch bản cần nhiều pha, cân nhắc tổ chức lại test hoặc tạo mock riêng; dùng `reset` giữa chừng chỉ khi đó là chủ đích rõ ràng và đã hiểu vòng đời.

## 20. Test double là hợp đồng, không phải bản sao implementation

Đôi khi một dependency có state qua nhiều lần gọi, ví dụ repository lưu đơn rồi tìm lại. Thay vì record một danh sách dài `expect(save)`/`expect(find)`, **fake repository trong bộ nhớ** có thể rõ hơn:

```java
interface OrderStore {
    void save(String id, BigDecimal total);
    BigDecimal findTotal(String id);
}

final class InMemoryOrderStore implements OrderStore {
    private final Map<String, BigDecimal> data =
            new HashMap<>();

    @Override
    public void save(String id, BigDecimal total) {
        data.put(id, total);
    }

    @Override
    public BigDecimal findTotal(String id) {
        return data.get(id);
    }
}
```

Snippet cần import `java.util.Map`, `java.util.HashMap` và `java.math.BigDecimal`. Fake này có state nhất quán cho test, nhưng **không thay thế database thật** về transaction, locking, durability hoặc đồng thời.

Chọn EasyMock khi cần kiểm tra **hợp đồng tương tác**; chọn fake khi **trạng thái và kết quả** quan trọng hơn từng lời gọi. Cả hai đều có chỗ đứng trong mô-đun thực hành test double.

## 21. JUnit 5 và quản lý vòng đời mock

Ví dụ chính dùng `@BeforeEach` tạo mock mới cho từng test. Đây là lựa chọn đơn giản và rõ:

```java
@BeforeEach
void setUp() {
    inventory = createMock(InventoryPort.class);
    payment = createMock(PaymentPort.class);
    sut = new CheckoutService(
            inventory, pricing, payment, notices);
}
```

Đây là trích đoạn cấu trúc; trong mã chạy thật phải tạo đủ `pricing` và `notices` như ví dụ mục 8.

**Không có bước `@ExtendWith(MockitoExtension.class)` cần thiết** để tạo EasyMock mock. MockitoExtension dành cho Mockito `@Mock`/sessions, không tự biến EasyMock mock thành Mockito mock.

Một dự án có thể dùng công cụ hỗ trợ EasyMock riêng, nhưng người học nên hiểu vòng đời cốt lõi **tạo → record → replay → Act → verify** trước khi chọn runner/extension khác.

### Test độc lập

- Không lưu chung một mock mutable ở `static` field giữa test.
- Không dùng `reset` vô tội vạ để xóa lịch sử sau một test.
- Nếu code bất đồng bộ, phải đợi các task có ảnh hưởng hoàn tất trước khi `verify`.
- Không record/replay một mock trong khi thread khác đang dùng nó.
- Dùng dữ liệu giả thay vì tài khoản/gateway thật.

## 22. Bài tập nhỏ để tự luyện `expect`

### Bài tập A — Hai tier có giá khác nhau

Một `PricingPort` phải trả:

- `"BOOK" → 125.00`.
- `"PEN" → 5.00`.

Viết hai expectation riêng, `replay`, gọi SUT thật để tính tổng tiền và `verify`. Không dùng `anyString()` vì SKU quyết định giá.

### Bài tập B — Gửi email là method `void`

Thiết lập `NoticePort.sendReceipt(...)` được gọi một lần. Dùng **lời gọi trong record mode** rồi `expectLastCall().once()`. Nếu cần mô phỏng email lỗi, chuyển sang `expectLastCall().andThrow(...)`.

### Bài tập C — Một method được gọi hai lần

Một service retry tra trạng thái job đúng hai lần. Dùng `times(2)` nếu phản hồi giống nhau hoặc hai expectation nối tiếp nếu phản hồi lần đầu/lần sau khác nhau. Giải thích **vì sao số lần gọi là hợp đồng**, thay vì tùy tiện khóa implementation.

### Bài tập D — Nice mock che lỗi

Thay mock notification từ `createMock` sang `createNiceMock` trong test validation, rồi tưởng tượng SUT bị sửa để gửi receipt sai nhánh. Giải thích vì sao test có thể không phát hiện và cách viết hợp đồng tốt hơn.

### Bài tập E — Dịch một test Mockito sang EasyMock

Mockito:

```java
when(pricing.unitPrice("BOOK"))
        .thenReturn(new BigDecimal("125.00"));

Receipt result = sut.checkout(validInput());

verify(pricing).unitPrice("BOOK");
```

Hãy viết bản EasyMock gồm `createMock`, `expect(...).andReturn(...)`, `replay`, lời gọi SUT, assertion kết quả và `verify`, đồng thời **chú ý mọi cổng khác mà SUT sẽ gọi**.

## 23. Checklist trước khi hoàn tất test EasyMock

1. **SUT là object thật**, EasyMock chỉ thay dependency ở ranh giới.
2. **Mock được tạo bằng framework nào?** Không trộn `Mockito.verify` với EasyMock mock.
3. **Đã chọn standard/nice/strict có lý do?** Standard thường là lựa chọn đầu tiên.
4. **Mọi `expect(...)` nằm trong record mode trước `replay`?**
5. **Method trả giá trị dùng `andReturn`/`andThrow` đúng?**
6. **Method `void` dùng lời gọi trong record mode và `expectLastCall`?**
7. **Nếu dùng matcher, có dùng matcher cho toàn bộ tham số của invocation?**
8. **Dữ liệu kỳ vọng có equality phù hợp không?** Chú ý `BigDecimal` scale và DTO.
9. **Số lần gọi `once`/`times` có thật sự thuộc hợp đồng?**
10. **Không record kỳ vọng cho nhánh mà SUT không thể/không được gọi?**
11. **Đã `replay` tất cả mock trước khi gọi SUT?**
12. **Đã assert giá trị/exception do SUT thật tạo ra**, không chỉ gọi mock trực tiếp?
13. **Đã `verify` các mock với expectation bắt buộc sau Act?**
14. **Lời gọi ngoài expectation có bị cấm không?** Nếu có, tránh nice mock che lỗi.
15. **Thứ tự có quan trọng không?** Chỉ dùng strict/control strict khi cần.
16. **Có cần `Capture` kiểm tra request thật hay literal đã đủ?**
17. **Không khóa test vào mọi helper, log hoặc truy vấn không thuộc hợp đồng?**
18. **Không để mock/state dùng chung khiến test phụ thuộc thứ tự chạy?**
19. **Nếu sử dụng async, đã đồng bộ hoàn tất trước verify chưa?**
20. **Nếu cần state qua nhiều bước, fake có thể rõ hơn nhiều expectation không?**

## 24. Câu hỏi tự kiểm tra

**1. EasyMock khác Mockito rõ nhất ở bước nào?**  
EasyMock có chu trình **record → replay → verify**. Mockito thường stub trước, chạy SUT và verify sau, không cần gọi `replay`.

**2. `expect(mock.read()).andReturn(value)` thực hiện điều gì trong record mode?**  
Ghi rằng một invocation tương ứng được mong đợi, và khi chạy trong replay mode sẽ trả `value`.

**3. Nếu quên `replay(mock)` thì sao?**  
Mock chưa chuyển sang chế độ thực thi expectation; test không đánh giá lời gọi SUT theo đúng pha, có thể báo lỗi hoặc dẫn tới hành vi không như mong đợi.

**4. `andReturn(value)` mặc định cần bao nhiêu invocation?**  
Thông thường một invocation bắt buộc. Có thể ghi `once()` hoặc điều chỉnh bằng `times(...)`/`atLeastOnce()`/`anyTimes()`.

**5. Method `void` khai báo kỳ vọng ra sao?**  
Gọi method trên mock trong record mode, rồi dùng `expectLastCall().once()` hoặc `expectLastCall().andThrow(error)`.

**6. Vì sao `expect(notice.sendReceipt(...))` không biên dịch?**  
Vì `sendReceipt` trả `void`; không có giá trị để truyền cho `expect`. EasyMock dùng `expectLastCall` cho lời gọi void.

**7. Khác biệt giữa standard mock và nice mock là gì?**  
Standard mock thường từ chối invocation không được mong đợi; nice mock thường bỏ qua chúng và trả mặc định. Nice không có nghĩa bỏ qua expectation bắt buộc đã ghi.

**8. Khi nào nên dùng strict mock?**  
Khi thứ tự invocation là hợp đồng. Không dùng chỉ để bảo vệ thứ tự helper hoặc truy vấn có thể refactor.

**9. Hai strict mock tạo độc lập có tự kiểm tra thứ tự chung qua cả hai không?**  
Không. Thứ tự liên mock cần control chung hoặc cách mô hình hóa phù hợp; không được suy từ việc mỗi mock đều strict.

**10. Vì sao không nên record payment charge trong test hết hàng?**  
Vì hợp đồng yêu cầu dừng trước payment. Expectation charge sẽ không được thực hiện và `verify` có thể fail dù SUT đúng.

**11. `verify(mock)` chứng minh điều gì?**  
Kiểm tra các kỳ vọng với số lần bắt buộc đã được đáp ứng. Nó không tự xác nhận giá trị trả về của SUT hoặc trạng thái hệ thống ngoài.

**12. Nếu dùng matcher cho một đối số, đối số còn lại phải làm gì?**  
Dùng matcher cho **tất cả tham số cùng invocation**, thay vì trộn matcher và literal.

**13. Khi nào dùng `Capture<T>`?**  
Khi muốn lấy tham số thật được SUT gửi trong replay để assert nhiều thuộc tính, tương tự mục đích của `ArgumentCaptor` trong Mockito.

**14. Vì sao nice mock có thể che lỗi gửi email khi input sai?**  
Lời gọi email không mong đợi có thể bị bỏ qua; test chỉ assert exception sẽ không phát hiện side effect sai.

**15. EasyMock `andThrow` có đủ để chứng minh SUT xử lý rollback đúng không?**  
Không. Nó chỉ mô phỏng lỗi dependency; cần assert/verify hành vi bù trừ của SUT thật theo hợp đồng.

**16. Vì sao `anyTimes()` có thể làm test kém chặt?**  
Nó cho phép invocation xảy ra số lần không giới hạn, có thể che retry/loop thừa hoặc thiếu thao tác bắt buộc.

**17. Nếu test cần state lưu rồi đọc lại qua nhiều lời gọi, có lựa chọn khác không?**  
Có. Một fake repository trong bộ nhớ có thể rõ hơn nhiều expectation phụ thuộc thứ tự.

**18. Có cần MockitoExtension để chạy EasyMock trong JUnit 5 không?**  
Không. Có thể tạo mock bằng EasyMock thủ công trong `@BeforeEach`, dùng `replay/verify` trong test và JUnit assertions như bình thường.

**19. `BigDecimal("250.0")` có chắc khớp expectation `BigDecimal("250.00")` theo equality không?**  
Không. `BigDecimal.equals` còn so scale. Nếu chỉ cần tương đương số học, dùng matcher phù hợp như `cmpEq` hoặc điều chỉnh hợp đồng dữ liệu.

**20. Nguyên tắc quan trọng nhất khi học `expect` là gì?**  
**Record đúng tương tác thuộc hợp đồng, replay trước khi gọi SUT thật, assert kết quả nghiệp vụ và verify sau đó.** Không biến test thành bản ghi mọi lời gọi nội bộ có thể thay đổi khi refactor.

**Kết luận:** EasyMock cho phép tạo mock và định nghĩa kỳ vọng rất tường minh bằng `createMock`, `expect(...).andReturn(...)`, `andThrow(...)` và `expectLastCall()` cho method `void`. Chu trình **record → replay → verify** giúp phát hiện invocation không mong đợi và lời gọi bắt buộc còn thiếu. Để kiểm thử Java hiệu quả, hãy giữ **SUT thật**, dùng test double ở đúng ranh giới, kiểm tra kết quả bằng JUnit và chỉ ràng buộc số lần/thứ tự những tương tác thuộc hợp đồng. Khi cần đối chiếu với Mockito, hãy nhớ EasyMock ghi kỳ vọng **trước** Act, còn Mockito thường verification **sau** Act; không trộn API hoặc mong hai loại mock có cùng vòng đời.
