# Giảm phần thiết lập lặp mà vẫn đọc được từng kịch bản

Trong một bộ unit test Java, nhiều test cùng cần khởi tạo service, tạo dữ liệu đầu vào và chuẩn bị phản hồi của dependency. Viết lặp lại tất cả những bước ấy khiến file test dài; nhưng **gom mọi thứ vào một `@BeforeEach` hoặc helper “chuẩn bị toàn bộ”** lại khiến từng kịch bản khó hiểu và dễ phát sinh `UnnecessaryStubbingException`. Đây là một bài toán bảo trì: **giảm phần lặp cơ học mà vẫn để người đọc nhìn thấy điều kiện, hành động và kỳ vọng của mỗi test**.

Với Mockito, mục tiêu không phải “không lặp một dòng nào”, mà là **mỗi bài test nói rõ vì sao SUT đi vào nhánh đó**. Nên dùng test double cho cổng phụ thuộc bên ngoài, giữ *system under test* (SUT) thật, chỉ stub các lời gọi cần thiết và verify hành vi thuộc hợp đồng nghiệp vụ. Một ít trùng lặp có chủ đích đôi khi đáng giá hơn một lớp helper trừu tượng che khuất toàn bộ ý nghĩa.

Bài thuộc chương **Tái cấu trúc và bảo trì** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`: thực hành test double và Mockito cho Java, từ stubbing, argument matcher, `verify` đến `ArgumentCaptor`; phân biệt mock, stub, fake, spy và viết test ít vỡ khi refactor. Ví dụ sử dụng **Java 17, JUnit Jupiter (JUnit 5) và Mockito**.

## 1. DRY không phải mục tiêu duy nhất của mã kiểm thử

Trong mã production, nguyên tắc **DRY (Don't Repeat Yourself)** khuyên tránh sao chép một quy tắc nghiệp vụ ở nhiều nơi. Nhưng một test vừa là mã thực thi, vừa là **tài liệu mô tả hành vi**.

Giả sử cần đọc hai kịch bản:

~~~java
@Test
void hetHangThiDungTruocThanhToan() {
    when(inventory.hasStock("SKU-7", 2))
        .thenReturn(false);

    CheckoutOutcome actual = service.checkout(validRequest());

    assertEquals(CheckoutStatus.OUT_OF_STOCK, actual.status());
    verifyNoInteractions(prices, payments, store, notices);
}

@Test
void thanhToanTuChoiThiKhongLuuVaKhongGui() {
    when(inventory.hasStock("SKU-7", 2))
        .thenReturn(true);
    when(prices.unitPriceCents("SKU-7"))
        .thenReturn(1_500L);
    when(payments.authorize("ORD-17", 3_000L))
        .thenReturn(false);

    CheckoutOutcome actual = service.checkout(validRequest());

    assertEquals(CheckoutStatus.PAYMENT_DECLINED, actual.status());
    verifyNoInteractions(store, notices);
}
~~~

Hai test có một số dòng giống nhau nhưng **điều kiện khác nhau**. Việc lặp lại giá, số lượng hoặc lời gọi `service.checkout(...)` giúp người đọc thấy ngay logic của mỗi nhánh. Nếu chuyển tất cả sang:

~~~java
@Test
void paymentDeclined() {
    prepareEverything(Scenario.PAYMENT_DECLINED);
    runAndAssert(Scenario.PAYMENT_DECLINED);
}
~~~

thì test ngắn hơn nhưng người đọc phải nhảy sang nhiều helper mới biết *Given*, *When* và *Then* thực sự là gì.

Một cách diễn đạt thường dùng trong thiết kế test là **DAMP — Descriptive And Meaningful Phrases**: ưu tiên test dễ đọc và có ý nghĩa. DRY và DAMP **không loại trừ nhau**, nhưng khi mâu thuẫn, tính tự mô tả của một kịch bản có thể quan trọng hơn xóa vài dòng giống nhau.

### Ba câu hỏi để quyết định trích xuất

1. Đoạn lặp có phải **cơ chế kỹ thuật cố định** (khởi tạo SUT, kết nối các dependency) hay là **ý nghĩa của kịch bản** (kho đủ, giá âm, thanh toán từ chối)?
2. Khi đọc tên helper, có thể suy ra điều kiện mà nó thiết lập **mà không mở implementation** không?
3. Nếu thay đổi một nhánh, helper dùng chung có làm nhiều test không liên quan đổi theo không?

**Nguyên tắc:** Trừu tượng hóa *sự lặp lại ổn định*; giữ ngay trong test *sự khác biệt quyết định kết quả*.

## 2. Nhận diện năm loại thiết lập lặp lại

Không phải mọi phần lặp lại đều nên xử lý giống nhau:

| Phần lặp | Ví dụ | Cách xử lý thường hợp lý |
| --- | --- | --- |
| Khởi tạo mock và wiring | `new CheckoutService(inventory, prices, ...)` | Tạo ở `@BeforeEach`, SUT thật. |
| Dữ liệu đầu vào hợp lệ mặc định | Mã đơn, mã khách, SKU, số lượng | Factory/fixture bất biến nhỏ, đặt tên `validRequest()`. |
| Stubbing của một nhánh | Kho còn, giá cụ thể, payment từ chối | Viết trong từng test hoặc helper **có tên theo điều kiện**. |
| Bước thực thi | `service.checkout(request)` | Thường **giữ trong test**, dễ thấy điều được kiểm tra. |
| Assertions/verification | Status, số tiền, không lưu/gửi | Ưu tiên **giữ kỳ vọng quan trọng trong test**. |

Một sơ đồ hữu ích:

~~~mermaid
flowchart TD
    A["Gặp đoạn setup lặp"] --> B{"Đó là wiring cố định?"}
    B -->|Có| W["@BeforeEach tạo SUT<br/>không stub kịch bản"]
    B -->|Không| C{"Đó là dữ liệu đầu vào<br/>bất biến, lặp ổn định?"}
    C -->|Có| D["Fixture factory / builder nhỏ"]
    C -->|Không| E{"Nhiều test cần đúng<br/>cùng một tiền điều kiện?"}
    E -->|Có| H["Helper given...<br/>tên thể hiện nghiệp vụ"]
    E -->|Không| I["Giữ ngay trong test<br/>để kịch bản tự mô tả"]
~~~

Những đường tắt thường làm giảm chất lượng là: biến mọi Arrange thành `setupHappyPath()` dù test chỉ chạy nhánh lỗi; hoặc đặt `assertAllBusinessRules()` ở cuối mọi test, khiến mỗi bài test không còn nêu rõ hợp đồng riêng.

## 3. Bài toán xuyên suốt: checkout có các nhánh dừng sớm

Để nhìn thấy ảnh hưởng của thiết lập lặp, ta dùng một service thật với các cổng Java được mock:

~~~mermaid
flowchart LR
    T["JUnit Jupiter test"] --> S["CheckoutService<br/>SUT thật"]
    S --> I["InventoryPort mock"]
    S --> P["PricePort mock"]
    S --> G["PaymentPort mock"]
    S --> O["OrderStore mock"]
    S --> N["NoticePort mock"]
    I -.-> R1["Kho bên ngoài"]
    P -.-> R2["API bảng giá"]
    G -.-> R3["Payment provider"]
    O -.-> R4["Database"]
    N -.-> R5["Email / broker"]
~~~

Các model Java 17:

~~~java
record CheckoutRequest(
    String orderId,
    String customerId,
    String sku,
    int quantity
) {}

record StoredOrder(
    String orderId,
    String customerId,
    String sku,
    int quantity,
    long totalCents
) {}

enum CheckoutStatus {
    CONFIRMED,
    OUT_OF_STOCK,
    PAYMENT_DECLINED
}

record CheckoutOutcome(
    String orderId,
    CheckoutStatus status,
    long totalCents
) {}

interface InventoryPort {
    boolean hasStock(String sku, int quantity);
}

interface PricePort {
    long unitPriceCents(String sku);
}

interface PaymentPort {
    boolean authorize(String orderId, long totalCents);
}

interface OrderStore {
    void save(StoredOrder order);
}

interface NoticePort {
    void sendConfirmation(String orderId, String customerId);
}
~~~

Service thực thi validation, chuẩn hóa SKU, hỏi kho, hỏi giá, thanh toán, lưu và gửi xác nhận:

~~~java
import java.util.Locale;
import java.util.Objects;

final class CheckoutService {
    private final InventoryPort inventory;
    private final PricePort prices;
    private final PaymentPort payments;
    private final OrderStore store;
    private final NoticePort notices;

    CheckoutService(
            InventoryPort inventory,
            PricePort prices,
            PaymentPort payments,
            OrderStore store,
            NoticePort notices) {
        this.inventory = Objects.requireNonNull(inventory);
        this.prices = Objects.requireNonNull(prices);
        this.payments = Objects.requireNonNull(payments);
        this.store = Objects.requireNonNull(store);
        this.notices = Objects.requireNonNull(notices);
    }

    CheckoutOutcome checkout(CheckoutRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.orderId() == null
                || request.orderId().isBlank()
                || request.customerId() == null
                || request.customerId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Đơn hàng không hợp lệ"
            );
        }

        String sku = request.sku()
            .trim().toUpperCase(Locale.ROOT);

        if (!inventory.hasStock(sku, request.quantity())) {
            return new CheckoutOutcome(
                request.orderId(),
                CheckoutStatus.OUT_OF_STOCK,
                0L
            );
        }

        long unitPrice = prices.unitPriceCents(sku);
        if (unitPrice < 0) {
            throw new IllegalStateException(
                "Đơn giá không hợp lệ"
            );
        }

        long total = Math.multiplyExact(
            unitPrice, request.quantity()
        );

        if (!payments.authorize(request.orderId(), total)) {
            return new CheckoutOutcome(
                request.orderId(),
                CheckoutStatus.PAYMENT_DECLINED,
                0L
            );
        }

        store.save(new StoredOrder(
            request.orderId(),
            request.customerId(),
            sku,
            request.quantity(),
            total
        ));

        notices.sendConfirmation(
            request.orderId(), request.customerId()
        );

        return new CheckoutOutcome(
            request.orderId(),
            CheckoutStatus.CONFIRMED,
            total
        );
    }
}
~~~

Đây là **logic production được chạy thật** trong test. Các cổng I/O được thay bằng Mockito mock; việc mock chính `CheckoutService` rồi stub `checkout(...)` sẽ không kiểm tra được quy tắc nào ở trên.

### Ma trận điều kiện cần cho mỗi test

| Kịch bản | Inventory | Price | Payment | Điều cần kiểm tra |
| --- | --- | --- | --- | --- |
| Input sai | Không gọi | Không gọi | Không gọi | Ném `IllegalArgumentException`, không chạm cổng nào. |
| Hết hàng | `false` | Không gọi | Không gọi | `OUT_OF_STOCK`; không thanh toán/lưu/gửi. |
| Giá âm | `true` | `-1` | Không gọi | Ném `IllegalStateException`; không thanh toán/lưu/gửi. |
| Tính tiền tràn số | `true` | `Long.MAX_VALUE` với quantity 2 | Không gọi | Ném `ArithmeticException`, không tạo tác động sau đó. |
| Thanh toán từ chối | `true` | `1_500` | `false` | `PAYMENT_DECLINED`; không lưu/gửi. |
| Thành công | `true` | `1_500` | `true` | `CONFIRMED`; lưu đúng đơn và gửi xác nhận. |

**Ý chính:** Không kịch bản nào cần *cả năm cổng* đều có stubbing. Hai cổng `store` và `notices` có method `void` trên mock, mặc định không tạo side effect thật; chúng **không cần** `doNothing()` chỉ để test chạy.

## 4. Thiết lập lặp theo cách xấu: mỗi test tự dựng toàn bộ object

Ví dụ một đội phát triển tự gọi `mock(...)` năm lần trong mỗi test:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

@Test
void hetHang() {
    InventoryPort inventory = mock(InventoryPort.class);
    PricePort prices = mock(PricePort.class);
    PaymentPort payments = mock(PaymentPort.class);
    OrderStore store = mock(OrderStore.class);
    NoticePort notices = mock(NoticePort.class);

    CheckoutService service = new CheckoutService(
        inventory, prices, payments, store, notices
    );

    when(inventory.hasStock("SKU-7", 2))
        .thenReturn(false);

    // Act, assert, verify...
}
~~~

Code này **không sai về cơ chế**: test vẫn chạy service thật. Nhưng nếu một class có 30 test cùng dựng năm dependency và cùng constructor, các dòng wiring được nhân lên và dễ bị sửa sót khi service thêm một cổng mới.

Loại lặp này phù hợp để trích xuất vì tất cả test cùng cần **một cấu trúc bất biến**: những mock nào được tạo và chúng được truyền vào đâu.

Ngược lại, những dòng:

~~~java
when(inventory.hasStock("SKU-7", 2))
    .thenReturn(false);
~~~

diễn tả **lý do test đi nhánh hết hàng**. Đừng chuyển chúng khỏi test chỉ vì các bài test khác cũng cần gọi `hasStock(...)` với giá trị **khác**.

## 5. Thiết lập lặp theo cách xấu khác: `@BeforeEach` stub mọi thứ

Một cố gắng DRY quá mức:

~~~java
@ExtendWith(MockitoExtension.class)
class OverConfiguredCheckoutTest {
    @Mock InventoryPort inventory;
    @Mock PricePort prices;
    @Mock PaymentPort payments;
    @Mock OrderStore store;
    @Mock NoticePort notices;

    CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(
            inventory, prices, payments, store, notices
        );

        // Không phải test nào cũng đi qua những cổng này.
        when(inventory.hasStock("SKU-7", 2))
            .thenReturn(true);
        when(prices.unitPriceCents("SKU-7"))
            .thenReturn(1_500L);
        when(payments.authorize("ORD-17", 3_000L))
            .thenReturn(true);
    }

    @Test
    void invalidQuantity() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout(new CheckoutRequest(
                "ORD-17", "C-5", "SKU-7", 0
            ))
        );
    }
}
~~~

Bài test `invalidQuantity` dừng ở validation, vì vậy **không dùng cả ba stub**. Với `MockitoExtension` và strict stubbing thích hợp, Mockito có thể báo `UnnecessaryStubbingException` ở cuối test.

Sửa sai hướng là dùng:

~~~java
// Anti-pattern: chỉ che triệu chứng của setup quá rộng.
// @MockitoSettings(strictness = Strictness.LENIENT)
~~~

hoặc đánh dấu cả ba stub `lenient()` cho mọi kịch bản. Điều đó không giúp người đọc hiểu vì sao test input sai cần kho, giá hoặc thanh toán.

**Cách sửa tốt hơn:** Chỉ tạo mock/SUT trong `@BeforeEach`, còn `when(...)` nằm ở từng bài test **thật sự sử dụng** phản hồi ấy. Một helper được gọi từ test cũng được, miễn tên helper diễn đạt điều kiện và không tạo stub thừa.

## 6. Fixture gọn: giữ `@BeforeEach` cho wiring

Với JUnit Jupiter và Mockito:

~~~java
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
class CheckoutServiceTest {
    @Mock InventoryPort inventory;
    @Mock PricePort prices;
    @Mock PaymentPort payments;
    @Mock OrderStore store;
    @Mock NoticePort notices;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        // Chỉ nối SUT thật với đúng mock của lượt test.
        service = new CheckoutService(
            inventory, prices, payments, store, notices
        );
    }

    private CheckoutRequest validRequest() {
        return new CheckoutRequest(
            "ORD-17", "C-5", " sku-7 ", 2
        );
    }

    // Các @Test bên dưới có thể đặt trong class này.
}
~~~

Từng test vẫn có SUT mới với các dependency phù hợp. `@Mock` được `MockitoExtension` khởi tạo theo lifecycle Jupiter, nên không cần viết `Mockito.mock(...)` lặp đi lặp lại.

### Có nên thay `new` bằng `@InjectMocks`?

~~~java
@Mock InventoryPort inventory;
@Mock PricePort prices;
@Mock PaymentPort payments;
@Mock OrderStore store;
@Mock NoticePort notices;

@InjectMocks CheckoutService service;
~~~

`@InjectMocks` có thể giảm đoạn constructor wiring khi Mockito tạo và inject được SUT. Nhưng nó **không phải dependency injection container hoàn chỉnh**, và một trường hợp inject thiếu/sai có thể khó chẩn đoán hơn. Với constructor năm tham số minh họa, cả hai cách đều có thể đọc được; khi cần thấy rõ ranh giới và tính bắt buộc của dependency, `new CheckoutService(...)` là lựa chọn minh bạch.

Không dùng `@Mock CheckoutService service` để rút gọn setup: khi đó **chính SUT bị thay** và logic nghiệp vụ không chạy.

## 7. Factory dữ liệu hợp lệ: dùng default rõ ràng, override ít trường

Một phần lặp hợp lý để trích xuất là **bộ dữ liệu hợp lệ chuẩn**:

~~~java
private CheckoutRequest validRequest() {
    return new CheckoutRequest(
        "ORD-17", "C-5", " sku-7 ", 2
    );
}
~~~

Nhờ `record` bất biến, mỗi lần gọi tạo một `CheckoutRequest` mới; không có đối tượng mutable dùng chung cho cả suite. Khi test một đầu vào khác, hãy chỉ rõ điểm khác:

~~~java
@Test
void soLuongBangKhongBiTuChoi() {
    CheckoutRequest invalid = new CheckoutRequest(
        "ORD-17", "C-5", "SKU-7", 0
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(invalid)
    );

    verifyNoInteractions(
        inventory, prices, payments, store, notices
    );
}
~~~

Trong ví dụ này, viết lại bốn trường của `CheckoutRequest` là **chấp nhận được**, vì giá trị `0` là bản chất của bài test. Nếu model có 20 trường và việc copy constructor làm test khó đọc, hãy cân nhắc một **Test Data Builder** chuyên cho test.

### Một builder nhỏ nên nói được ý định

~~~java
final class CheckoutRequestBuilder {
    private String orderId = "ORD-17";
    private String customerId = "C-5";
    private String sku = " sku-7 ";
    private int quantity = 2;

    CheckoutRequestBuilder withQuantity(int value) {
        quantity = value;
        return this;
    }

    CheckoutRequestBuilder withSku(String value) {
        sku = value;
        return this;
    }

    CheckoutRequestBuilder withOrderId(String value) {
        orderId = value;
        return this;
    }

    CheckoutRequest build() {
        return new CheckoutRequest(
            orderId, customerId, sku, quantity
        );
    }
}
~~~

Test trở thành:

~~~java
CheckoutRequest invalid =
    new CheckoutRequestBuilder().withQuantity(0).build();
~~~

**Cảnh báo:** Builder minh họa là **mutable** nhưng phải tạo **instance mới** mỗi lượt test. Không giữ một builder static rồi chỉnh quantity liên tục qua các test. Không cần đưa builder này vào production; nó có thể là lớp hỗ trợ ở `src/test/java`, không phải một abstraction của domain.

Với `record` chỉ bốn trường như ví dụ, constructor trực tiếp có thể **dễ đọc hơn** builder. Chỉ thêm builder khi độ phức tạp dữ liệu thật sự tạo ra lặp và gây lỗi.

## 8. Helper `given...` có tên theo điều kiện, không theo cú pháp Mockito

Khi có nhiều test cần cùng một tiền điều kiện, helper có tên rõ ràng giúp giảm bớt mã không đáng kể mà vẫn diễn đạt được ý nghĩa:

~~~java
private void givenStockAvailable() {
    when(inventory.hasStock("SKU-7", 2))
        .thenReturn(true);
}

private void givenUnitPrice(long cents) {
    when(prices.unitPriceCents("SKU-7"))
        .thenReturn(cents);
}

private void givenPaymentApproved(long totalCents) {
    when(payments.authorize("ORD-17", totalCents))
        .thenReturn(true);
}

private void givenPaymentDeclined(long totalCents) {
    when(payments.authorize("ORD-17", totalCents))
        .thenReturn(false);
}
~~~

Những helper này dành cho class `CheckoutServiceTest` ở mục 6; chúng dùng chính các field `@Mock` được inject vào service. Chúng **chỉ khai báo stubbing**, không tự gọi `service.checkout(...)`, không assert và không verify.

Ví dụ tại nơi dùng:

~~~java
@Test
void giaAmThiKhongThanhToan() {
    givenStockAvailable();
    givenUnitPrice(-1L);

    assertThrows(
        IllegalStateException.class,
        () -> service.checkout(validRequest())
    );

    verifyNoInteractions(payments, store, notices);
}
~~~

Người đọc thấy ngay Given: **kho đủ và giá âm**. Không cần mở helper để biết vì sao test kỳ vọng exception.

### Helper tốt và helper mờ nghĩa

| Nên cân nhắc | Nên tránh |
| --- | --- |
| `givenStockAvailable()` | `setup1()` |
| `givenUnitPrice(1_500L)` | `stubData()` |
| `givenPaymentDeclined(3_000L)` | `configureFailureMode(2)` |
| `validRequest()` | `request(1, 0, false, true)` |
| `new CheckoutService(mockPorts...)` | `createEverythingAndAssertDefaults()` |
| `verifyNoInteractions(store, notices)` viết tại test | `assertNoBadThingsHappened()` nếu giấu các cổng bị cấm |

Khi helper có tham số boolean như `givenCheckout(true, false, true)`, người đọc không biết chúng lần lượt là “còn hàng”, “đủ tiền” hay “gửi mail”. Ưu tiên tên tường minh hoặc tách helper nhỏ.

## 9. Bộ JUnit test sau refactor: từng nhánh vẫn tự kể câu chuyện

Đoạn dưới đây là một class hoàn chỉnh về mặt cấu trúc; dùng model, interface và `CheckoutService` từ mục 3. Từng test chỉ gọi helper thật sự cần.

~~~java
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
class CheckoutServiceRefactoredTest {
    @Mock InventoryPort inventory;
    @Mock PricePort prices;
    @Mock PaymentPort payments;
    @Mock OrderStore store;
    @Mock NoticePort notices;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(
            inventory, prices, payments, store, notices
        );
    }

    private CheckoutRequest validRequest() {
        return new CheckoutRequest(
            "ORD-17", "C-5", " sku-7 ", 2
        );
    }

    private void givenStockAvailable() {
        when(inventory.hasStock("SKU-7", 2))
            .thenReturn(true);
    }

    private void givenUnitPrice(long cents) {
        when(prices.unitPriceCents("SKU-7"))
            .thenReturn(cents);
    }

    private void givenPaymentApproved(long totalCents) {
        when(payments.authorize("ORD-17", totalCents))
            .thenReturn(true);
    }

    @Test
    void inputSaiThiKhongGoiPhuThuoc() {
        CheckoutRequest invalid = new CheckoutRequest(
            "ORD-17", "C-5", "SKU-7", 0
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout(invalid)
        );

        verifyNoInteractions(
            inventory, prices, payments, store, notices
        );
    }

    @Test
    void hetHangThiDungTruocTinhGia() {
        when(inventory.hasStock("SKU-7", 2))
            .thenReturn(false);

        CheckoutOutcome result =
            service.checkout(validRequest());

        assertEquals(
            new CheckoutOutcome(
                "ORD-17", CheckoutStatus.OUT_OF_STOCK, 0L
            ),
            result
        );

        verifyNoInteractions(prices, payments, store, notices);
    }

    @Test
    void giaAmThiKhongThanhToan() {
        givenStockAvailable();
        givenUnitPrice(-1L);

        assertThrows(
            IllegalStateException.class,
            () -> service.checkout(validRequest())
        );

        verifyNoInteractions(payments, store, notices);
    }

    @Test
    void thanhToanTuChoiThiKhongLuuVaKhongGui() {
        givenStockAvailable();
        givenUnitPrice(1_500L);
        when(payments.authorize("ORD-17", 3_000L))
            .thenReturn(false);

        CheckoutOutcome result =
            service.checkout(validRequest());

        assertEquals(
            new CheckoutOutcome(
                "ORD-17", CheckoutStatus.PAYMENT_DECLINED, 0L
            ),
            result
        );

        verifyNoInteractions(store, notices);
    }

    @Test
    void thanhCongThiLuuVaGuiXacNhanDungDuLieu() {
        givenStockAvailable();
        givenUnitPrice(1_500L);
        givenPaymentApproved(3_000L);

        CheckoutOutcome result =
            service.checkout(validRequest());

        assertEquals(
            new CheckoutOutcome(
                "ORD-17", CheckoutStatus.CONFIRMED, 3_000L
            ),
            result
        );

        verify(store).save(new StoredOrder(
            "ORD-17", "C-5", "SKU-7", 2, 3_000L
        ));
        verify(notices)
            .sendConfirmation("ORD-17", "C-5");
    }

    @Test
    void tranSoKhiTinhTienThiKhongThuTien() {
        givenStockAvailable();
        givenUnitPrice(Long.MAX_VALUE);

        assertThrows(
            ArithmeticException.class,
            () -> service.checkout(validRequest())
        );

        verifyNoInteractions(payments, store, notices);
    }
}
~~~

### Tại sao đây là refactor tốt?

- `@BeforeEach` chỉ làm **wiring cố định**, nên không tạo stub thừa cho test input sai hoặc hết hàng.
- `validRequest()` gom dữ liệu đầu vào hợp lệ, vẫn để test invalid thay đổi **giá trị quan trọng** công khai.
- Helper `given...` có tên nghiệp vụ. Test payment declined còn viết `thenReturn(false)` trực tiếp vì **giá trị từ chối là nguyên nhân** của nhánh được kiểm tra.
- Mỗi test có một bước Act dễ nhận biết, sau đó **assert kết quả hoặc exception**.
- Verification đặt sau Act và chỉ tập trung vào **tác động cần thiết hoặc bị cấm**.
- Không dùng `Mockito.reset(...)`, không bật `lenient()` trên cả suite, không mock chính SUT.

### Đừng loại bỏ tất cả dòng giống nhau

Hai test cùng gọi `givenStockAvailable()` và `givenUnitPrice(1_500L)` là có thể chấp nhận. Điều kiện vẫn rất rõ. Nếu trích tiếp thành `givenEverythingReady()`, test thanh toán từ chối có thể vô tình được stub thêm payment `true` rồi lại overwrite bằng `false`, làm test khó chẩn đoán.

Một vài dòng lặp **có thông tin** rẻ hơn việc tạo thêm một tầng helper che nhánh nghiệp vụ.

## 10. Khi nào gom nhiều stub thành một helper “happy path”?

Một helper tổng hợp có thể hợp lý nếu nhiều test **thực sự cần cùng một tập điều kiện đầy đủ**, ví dụ cùng thao tác thành công và chỉ khác dữ liệu đầu vào không ảnh hưởng điều kiện.

~~~java
private void givenSuccessfulCheckout() {
    givenStockAvailable();
    givenUnitPrice(1_500L);
    givenPaymentApproved(3_000L);
}
~~~

Dùng ở test mà **cả ba lời gọi đều chắc chắn được SUT thực thi**:

~~~java
@Test
void thanhCongTraTongTienBaNghin() {
    givenSuccessfulCheckout();

    CheckoutOutcome result =
        service.checkout(validRequest());

    assertEquals(
        CheckoutStatus.CONFIRMED, result.status()
    );
    assertEquals(3_000L, result.totalCents());
}
~~~

Không dùng `givenSuccessfulCheckout()` ở bài test validation, hết hàng hoặc giá âm. Nếu không, những stub không được sử dụng có thể bị `MockitoExtension` báo lỗi strict stubbing.

**Quy tắc thiết kế helper:**

- Tên phải thể hiện **điều kiện đầu vào**, không hứa luôn cả kết quả.
- Không nên dùng khi nó khiến test phải “ghi đè” một số stub mặc định.
- Không thực thi SUT, không assert, không verify và không làm side effect ngoài ý muốn.
- Nếu nhiều helper bắt đầu lồng nhau 4–5 tầng, hãy xem lại: có lẽ test đã ngắn quá mức và mất ý nghĩa.

Một helper `givenSuccessfulCheckout()` không phải helper chung cho tất cả test; nó chỉ hợp lệ cho **một nhóm kịch bản** có thật.

## 11. Parameterized test: giảm lặp khi khác nhau ở dữ liệu, không phải hành vi

Ba test input có quantity `0`, `-1` và `-50` cùng kỳ vọng **một quy tắc**: từ chối trước I/O. Đây là trường hợp phù hợp với JUnit Jupiter `@ParameterizedTest`.

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

// Đặt method này trong CheckoutServiceRefactoredTest.
@ParameterizedTest(name = "quantity={0} phải bị từ chối")
@ValueSource(ints = {0, -1, -50})
void soLuongKhongHopLeThiKhongChamCongNgoai(int quantity) {
    CheckoutRequest request = new CheckoutRequest(
        "ORD-17", "C-5", "SKU-7", quantity
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(request)
    );

    verifyNoInteractions(
        inventory, prices, payments, store, notices
    );
}
~~~

Đây là cách giảm lặp **có cơ sở**: các lượt test có cùng bước Act, cùng exception và cùng bất biến phủ định. `MockitoExtension` quản lý mock theo từng lượt chạy test theo lifecycle extension, giúp các case không dùng lẫn lịch sử invocation.

### Khi dữ liệu invalid khác nhiều trường

Dùng `@MethodSource` để đặt tên tình huống:

~~~java
import static org.junit.jupiter.params.provider.Arguments.arguments;

import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

// Đặt trong cùng test class:
static Stream<Arguments> invalidRequests() {
    return Stream.of(
        arguments(
            "orderId rỗng",
            new CheckoutRequest(" ", "C-5", "SKU-7", 2)
        ),
        arguments(
            "customerId rỗng",
            new CheckoutRequest("ORD-17", "", "SKU-7", 2)
        ),
        arguments(
            "SKU trắng",
            new CheckoutRequest("ORD-17", "C-5", "  ", 2)
        ),
        arguments(
            "quantity bằng 0",
            new CheckoutRequest("ORD-17", "C-5", "SKU-7", 0)
        )
    );
}

@ParameterizedTest(name = "{index}: {0}")
@MethodSource("invalidRequests")
void inputKhongHopLeKhongGoiDependency(
        String scenario, CheckoutRequest request) {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(request),
        scenario
    );

    verifyNoInteractions(
        inventory, prices, payments, store, notices
    );
}
~~~

**Đừng gộp** “hết hàng”, “giá âm”, “payment denied” và “thành công” vào một parameterized test có bốn boolean và logic `if/switch` để quyết định stubbing lẫn assertions. Các nhánh đó bảo vệ **bất biến khác nhau**, nên test tách biệt thường rõ hơn.

Parameterized test là công cụ **giảm lặp dữ liệu cùng kỳ vọng**, không phải công cụ gom mọi nghiệp vụ vào một hàm.

## 12. `@Nested`: nhóm theo ngữ cảnh, không giấu stubbing quá rộng

JUnit Jupiter `@Nested` có thể chia một class lớn thành các nhóm hành vi:

~~~java
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;

@Nested
class KhiHangTonTai {
    @Test
    void giaAmKhongThanhToan() {
        givenStockAvailable();
        givenUnitPrice(-1L);

        assertThrows(
            IllegalStateException.class,
            () -> service.checkout(validRequest())
        );

        verifyNoInteractions(payments, store, notices);
    }
}
~~~

Đoạn trên đặt **bên trong `CheckoutServiceRefactoredTest`**, dùng các field `@Mock` và helper của class ngoài.

Có thể đặt một `@BeforeEach` trong nhóm nested để tạo điều kiện **chỉ khi mọi test trong nhóm thật sự dùng**, ví dụ nhóm chuyên kiểm thử thao tác khi tồn kho đủ. Tuy nhiên:

~~~java
@Nested
class TatCaTinhHuong {
    @BeforeEach
    void setUpAllScenarios() {
        givenStockAvailable();
        givenUnitPrice(1_500L);
        givenPaymentApproved(3_000L);
    }

    // Anti-pattern nếu nhóm này chứa test validation/hết hàng/giá âm:
    // nhiều stub được khai báo nhưng không sử dụng.
}
~~~

JUnit chạy `@BeforeEach` của lớp ngoài rồi tới setup của nested class theo lifecycle phù hợp. Vì thế, một setup quá rộng ở lớp cha sẽ **lan tới các test con**, kể cả những test không cần nó. Hãy đặt mock/SUT wiring ở lớp ngoài và stubbing ở nhóm con **chỉ khi thực sự là tiền điều kiện chung cho mọi thành viên**.

### Có cần `@TestInstance(PER_CLASS)`?

Không phải để “đỡ tạo lại fixture”. Với JUnit Jupiter, `PER_CLASS` làm test instance được dùng lại giữa các method, tạo rủi ro state của fake, builder hoặc SUT mutable bị rò giữa test. Mockito mock và lifecycle extension cần được hiểu theo đúng cấu hình đang dùng. Với unit test độc lập đơn giản, **`PER_METHOD` mặc định** và fixture mới là lựa chọn an toàn hơn.

## 13. Giữ assertions ở nơi thấy rõ hợp đồng

Một helper kiểm tra kết quả cũng có thể giảm lặp:

~~~java
private void assertConfirmed(CheckoutOutcome result) {
    assertEquals(CheckoutStatus.CONFIRMED, result.status());
}
~~~

Nhưng nếu test chỉ còn:

~~~java
givenSuccessfulCheckout();
assertConfirmed(service.checkout(validRequest()));
~~~

người đọc **không thấy** yêu cầu về `orderId`, `totalCents` hoặc side effect lưu/gửi. Việc “rút gọn” đã làm test mất lực chứng minh.

Với `record`, assertion so sánh object trọn vẹn thường dễ đọc:

~~~java
assertEquals(
    new CheckoutOutcome(
        "ORD-17", CheckoutStatus.CONFIRMED, 3_000L
    ),
    result
);
~~~

Nếu có nhiều trường và cần thông báo lỗi chi tiết, có thể dùng `assertAll(...)`:

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;

assertAll(
    () -> assertEquals("ORD-17", result.orderId()),
    () -> assertEquals(
        CheckoutStatus.CONFIRMED, result.status()
    ),
    () -> assertEquals(3_000L, result.totalCents())
);
~~~

Tuy nhiên, tránh tạo một `assertEntireWorld(result, store, notices)` để test tự động assert hàng chục điều kiện chung: helper quá mạnh có thể làm test fail vì một thay đổi không liên quan, hoặc ngược lại bỏ sót yêu cầu riêng vì người viết tưởng helper đã kiểm tra tất cả.

**Bước Assert nên là nơi đọc được yêu cầu của test.** Trích xuất cách so sánh dữ liệu phức tạp thì được, nhưng không che **kỳ vọng quyết định kết quả**.

## 14. Verification: tránh nhân đôi kỳ vọng không cần thiết

Mockito cho phép xác minh nhiều loại tương tác:

~~~java
verify(store).save(expectedOrder);
verify(notices).sendConfirmation("ORD-17", "C-5");
~~~

Các phép kiểm tra này có ý nghĩa nếu ứng dụng yêu cầu ghi đơn và gửi thông báo. Ngược lại:

~~~java
verify(inventory).hasStock("SKU-7", 2);
verify(prices).unitPriceCents("SKU-7");
verify(payments).authorize("ORD-17", 3_000L);
verify(store).save(expectedOrder);
verify(notices).sendConfirmation("ORD-17", "C-5");
verifyNoMoreInteractions(
    inventory, prices, payments, store, notices
);
~~~

không phải lúc nào cũng tốt hơn. Nếu bài test chỉ cần bảo vệ **kết quả và hai tác động cuối**, việc verify cả ba lời gọi tra cứu có thể chỉ trùng với stubbing đã có. `verifyNoMoreInteractions(...)` còn làm test dễ vỡ khi thêm metrics hoặc kiểm tra read-only hợp lệ.

### Chọn mức verify theo rủi ro

| Rủi ro | Verification phù hợp |
| --- | --- |
| Không đủ hàng nhưng bị thu tiền | `verifyNoInteractions(payments)` ở test hết hàng. |
| Thanh toán từ chối nhưng vẫn lưu/gửi | `verifyNoInteractions(store, notices)`. |
| Thành công nhưng không lưu | `verify(store).save(expectedOrder)`. |
| Thành công nhưng không gửi xác nhận | `verify(notices).sendConfirmation(id, customer)`. |
| Hỏi kho hai lần thay vì một lần, không đổi kết quả | Chỉ cần `times(1)` khi **số lần thực sự là hợp đồng** (chi phí/side effect/idempotency). |
| Thứ tự lưu rồi gửi là một yêu cầu bắt buộc | `InOrder` có chủ đích trên store/notices; không áp cho mọi cộng tác viên. |

**Không nên tạo helper `verifyAllExpectedInteractions()`** áp chung lên mọi test. Mỗi nhánh được phép gọi các cổng khác nhau; helper sẽ hoặc cấm nhầm, hoặc trở nên quá rộng để có giá trị.

## 15. `ArgumentCaptor`: khi nào nên dùng và nên trích xuất gì?

Khi object được lưu không có `equals` dễ dùng hoặc được tạo từ nhiều trường có ý nghĩa, `ArgumentCaptor` giúp đọc payload SUT gửi vào cổng:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// Sau khi service.checkout(validRequest()) trả thành công:
ArgumentCaptor<StoredOrder> captor =
    ArgumentCaptor.forClass(StoredOrder.class);

verify(store).save(captor.capture());

StoredOrder saved = captor.getValue();
assertEquals("SKU-7", saved.sku());
assertEquals(2, saved.quantity());
assertEquals(3_000L, saved.totalCents());
~~~

Đây là **phương án thay thế** cho `verify(store).save(expectedOrder)`. `StoredOrder` trong ví dụ là `record` có `equals` theo giá trị, nên dạng verify với expected record ngắn hơn và thường đủ.

Nếu có nhiều test cần assert một payload phức tạp, có thể tạo helper **chỉ so sánh dữ liệu**:

~~~java
private void assertSavedOrder(
        StoredOrder saved,
        String expectedSku,
        long expectedTotal) {
    assertEquals(expectedSku, saved.sku());
    assertEquals(expectedTotal, saved.totalCents());
}
~~~

Nhưng **không đưa việc gọi SUT vào helper assertion**. Test vẫn phải cho thấy `checkout(...)` được gọi khi nào và có kỳ vọng lưu một lần hay nhiều lần.

Captor dùng sau khi interaction đã xảy ra; nó không tự đợi callback async. Nếu test cần `getAllValues()` cho nhiều lần lưu, chỉ so sánh **thứ tự** khi thứ tự là hợp đồng. Với các worker chạy song song, lời gọi có thể đến theo thứ tự khác nhau dù nghiệp vụ vẫn đúng.

## 16. Default answer, matcher và strict stubbing tác động thế nào đến refactor?

Khi trích xuất stub, một số lỗi test có thể bị che mà trước đó rất dễ nhìn thấy:

### Default boolean `false` không chứng minh đã chuẩn bị đúng

Một Mockito mock thường trả `false` cho method `boolean` chưa stub. Nếu quên stubbing `inventory.hasStock(...)`, service có thể vào nhánh hết hàng và test `OUT_OF_STOCK` **pass tình cờ**.

Nên diễn đạt điều kiện chủ đích:

~~~java
when(inventory.hasStock("SKU-7", 2))
    .thenReturn(false);
~~~

Mặc dù đây là default value, dòng stub thể hiện **ý định hết hàng** và được SUT sử dụng. Càng quan trọng hơn, assertion và negative verification phải đủ để phát hiện nhánh khác bị chạy.

### Matcher quá rộng khiến helper khó bắt lỗi

~~~java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;

// Chỉ dùng nếu mọi SKU/số lượng đều thực sự hợp lệ cho kịch bản:
when(inventory.hasStock(anyString(), anyInt()))
    .thenReturn(true);
~~~

Nếu nghiệp vụ yêu cầu SKU phải chuẩn hóa về `"SKU-7"` và quantity bằng `2`, stub rộng có thể cho phép lỗi định tuyến lọt qua. Ưu tiên giá trị cụ thể khi đó là hợp đồng, hoặc chọn matcher có điều kiện rõ.

Với một lời gọi đã dùng matcher, dùng `eq(...)` cho các literal khác trong cùng invocation:

~~~java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.anyInt;

when(inventory.hasStock(eq("SKU-7"), anyInt()))
    .thenReturn(true);
~~~

Không dùng matcher của Mockito làm dữ liệu khi tạo `CheckoutRequest`.

### Strict stubbing là tín hiệu bảo trì, không phải kẻ thù

Khi `MockitoExtension` áp dụng strict stubbing, `UnnecessaryStubbingException` thường cho biết setup dùng chung khai báo stub mà kịch bản không dùng. `PotentialStubbingProblem` có thể báo lời gọi không phù hợp với argument của stubbing. Cả hai đều nên được **điều tra nguyên nhân** trước khi bật leniency.

Thứ tự ưu tiên:

1. Xóa stub không thuộc yêu cầu.
2. Chuyển stub từ `@BeforeEach` hoặc helper tổng hợp vào test cần nó.
3. Kiểm tra đúng mock instance đã được inject, đúng method và argument.
4. Với async, đợi workflow hoàn tất trước khi Mockito teardown.
5. Chỉ cân nhắc `lenient().when(...)` cho một **ngoại lệ có lý do**, thay vì `@MockitoSettings(strictness = LENIENT)` cho cả class.

Đừng dùng `Mockito.reset(mock)` hoặc `clearInvocations(mock)` chỉ để làm test qua; chúng có thể xóa thông tin cần chẩn đoán hoặc làm mất lịch sử tương tác.

## 17. Trừu tượng hóa quá mức: những dấu hiệu cần dừng

Một bộ test trở nên khó đọc khi xuất hiện nhiều “lớp DSL” tự viết:

~~~java
@Test
void thanhToanTuChoi() {
    flow()
        .withCustomer()
        .withCart()
        .prepareDefaults()
        .run(Status.DECLINED)
        .assertStandardFailures();
}
~~~

Nhìn ngắn, nhưng chưa biết:

- `prepareDefaults()` stub những mock nào và có stub thừa không?
- `run(...)` có gọi SUT hay chỉ gọi mock?
- `assertStandardFailures()` có kiểm tra không lưu/không gửi không?
- Nếu giá hoặc tồn kho thay đổi, sửa ở đâu?
- Nếu test thất bại, stack trace trỏ đến kịch bản hay một helper dùng chung?

Một quy tắc review đơn giản là **“đọc test mà không cần mở ba file helper”**. Nếu những tiền điều kiện quyết định nhánh bị giấu sau một DSL phức tạp, hãy đưa lại chúng vào test hoặc chia helper thành các bước `given...` nhỏ.

### Những abstraction thường không đáng giá

- Một builder có 30 tuỳ chọn để dựng một record bốn trường.
- Helper nhận ba boolean và hai số mode thay vì tên tình huống.
- Helper tự tạo SUT, stub, gọi SUT và assert cùng lúc.
- Class cha cho mọi test với hàng chục stubbing trong `@BeforeEach`.
- `Mockito.reset(...)` sau mỗi test thay vì mock mới theo lifecycle.
- `verifyNoMoreInteractions(...)` dùng mặc định trên tất cả dependency.
- Một `MockedStatic` hoặc spy của SUT chỉ để tránh thiết kế constructor injection.

### Những abstraction thường có ích

- Fixture dựng SUT từ các cổng mock.
- Factory cho một yêu cầu hợp lệ nhiều trường, bất biến.
- Helper `givenStockAvailable()` / `givenPrice(...)` cụ thể.
- Test data builder nhỏ khi nhiều field cần override độc lập.
- `@ParameterizedTest` cho các input có **cùng kết quả kỳ vọng**.
- Fake in-memory dùng chung **kiểu triển khai**, nhưng **không dùng chung instance mutable** giữa test.

## 18. Khi nào dùng fake thay vì nhiều stubbing Mockito?

Một lớp repository giả có thể giúp kiểm tra **trạng thái cuối** tự nhiên hơn nhiều lần `when/verify`:

~~~java
import java.util.ArrayList;
import java.util.List;

final class InMemoryOrderStore implements OrderStore {
    private final List<StoredOrder> saved =
        new ArrayList<>();

    @Override
    public void save(StoredOrder order) {
        saved.add(order);
    }

    List<StoredOrder> savedOrders() {
        return List.copyOf(saved);
    }
}
~~~

Với test cần assert dữ liệu cuối cùng, thay `OrderStore` mock bằng fake:

~~~java
InMemoryOrderStore store = new InMemoryOrderStore();

CheckoutService service = new CheckoutService(
    inventory, prices, payments, store, notices
);

// Sau Arrange và Act:
assertEquals(
    List.of(new StoredOrder(
        "ORD-17", "C-5", "SKU-7", 2, 3_000L
    )),
    store.savedOrders()
);
~~~

Fake giảm phần lặp verification khi nhiều test quan tâm đến **dữ liệu được lưu**, nhưng nó chỉ kiểm tra **state của fake**, không chứng minh SQL, JPA mapping hay transaction thật. Nếu test cần chứng minh `save(...)` **không bao giờ được gọi** ngay cả khi fake có thể bỏ qua lời gọi sai, mock thường với `verify(..., never())` có thể tốt hơn.

**Điều kiện bảo trì:** tạo fake mới mỗi test; fake có `List` hoặc `Map` mutable dùng chung sẽ gây phụ thuộc thứ tự và flakiness. Nếu fake trở thành một bản sao đầy đủ của database engine, hãy cân nhắc integration test ở ranh giới thực thay vì xây “database thứ hai” trong test.

## 19. Async và Spring: cùng vấn đề thiết lập nhưng khác vòng đời

### Bất đồng bộ

Giả sử checkout async trả `CompletionStage<CheckoutOutcome>`. Stub dữ liệu có thể được dùng **sau khi test method trả về**, nên test không chỉ cần setup đúng mà còn cần biết lúc nào workflow hoàn tất:

~~~java
import java.util.concurrent.TimeUnit;

// Khung khái niệm: asyncService thuộc một SUT khác
// có API hoàn tất đại diện toàn bộ workflow.
CheckoutOutcome result = asyncService.checkoutAsync(validRequest())
    .toCompletableFuture()
    .get(2, TimeUnit.SECONDS);

assertEquals(CheckoutStatus.CONFIRMED, result.status());
verify(store).save(expectedStoredOrder);
~~~

Ở đây `asyncService` và `expectedStoredOrder` là biến của fixture async riêng; đoạn code minh họa **không chạy độc lập với CheckoutService đồng bộ** ở mục 3.

`Thread.sleep(100)` không chứng minh callback đã xong và không thay được completion signal. Việc dùng một helper `awaitWork()` chỉ tốt nếu helper thật sự **chờ điều kiện hoàn tất theo hợp đồng**, không che một khoảng ngủ tùy ý.

### Spring context

Trong `@SpringBootTest`, một field `@Mock PricePort prices` local **không tự thay bean** trong Spring `ApplicationContext`. Khi test thực sự cần context, có thể dùng cơ chế override bean phù hợp với phiên bản, chẳng hạn `@MockitoBean` trong Spring Framework 6.2+ hoặc `@MockBean` ở một số phiên bản Spring Boot cũ.

**Đừng khởi động cả Spring context** chỉ để giảm vài dòng constructor setup trong unit test nghiệp vụ thuần. `@SpringBootTest` có chi phí startup, context caching và state của bean singleton; đó không phải một cách DRY miễn phí. Sử dụng Spring test khi mục tiêu cần xác minh bean wiring, HTTP MVC, transaction hoặc một phần tích hợp thật.

Trong `@WebMvcTest`, mock service có thể đúng vì controller mới là SUT; trong test `CheckoutService`, giữ chính service thật. Luôn xác định **đối tượng đang kiểm thử** trước khi quyết định trích xuất setup hay mock bean.

## 20. Quy trình refactor một bộ test đang khó bảo trì

Một cách làm có kiểm soát:

~~~mermaid
flowchart TD
    A["Chọn vài test đại diện"] --> B["Ghi lại contract mỗi test<br/>input / branch / output / side effect"]
    B --> C["Phân nhóm đoạn lặp"]
    C --> D["Trích wiring cố định<br/>vào @BeforeEach"]
    D --> E["Trích dữ liệu hợp lệ<br/>vào factory/builder nhỏ"]
    E --> F["Giữ stubbing theo nhánh<br/>tại từng test/helper given"]
    F --> G["Giữ Act + assertion quan trọng<br/>hiển thị trong test"]
    G --> H["Chạy test riêng + suite<br/>đọc strictness diagnostics"]
    H --> I["Review mutation/risk<br/>và dừng đúng lúc"]
~~~

**Bước 1 — ghi hợp đồng trước khi sửa.** Đối với từng test, điền bảng:

| Kịch bản | Đầu vào/tiền điều kiện | Kết quả | Tương tác cần hoặc bị cấm |
| --- | --- | --- | --- |
| Không hợp lệ | Quantity bằng `0` | Exception | Không gọi dependency nào. |
| Hết hàng | Stock `false` | `OUT_OF_STOCK` | Không hỏi giá, không thu, không lưu/gửi. |
| Thanh toán từ chối | Stock `true`, price `1_500`, payment `false` | `PAYMENT_DECLINED` | Không lưu/gửi. |
| Thành công | Stock `true`, price `1_500`, payment `true` | `CONFIRMED`, tổng `3_000` | Lưu và gửi đúng dữ liệu. |

**Bước 2 — thực hiện thay đổi nhỏ.** Trích xuất wiring trước. Chạy lại test. Sau đó trích dữ liệu chuẩn, rồi từng helper nếu lặp thật sự có giá trị. Không di chuyển đồng loạt cả Arrange–Act–Assert sang một DSL mới trong một commit lớn.

**Bước 3 — giữ ý nghĩa trong diff.** Nếu trước và sau refactor đều có test xanh, vẫn cần hỏi: “Test có còn fail khi SUT quên lưu, thu tiền dù hết hàng, hoặc tính sai tổng không?” Cân nhắc một thay đổi sai có chủ đích trong môi trường thử nghiệm riêng để kiểm tra năng lực phát hiện lỗi.

**Bước 4 — đánh giá mức độ cải thiện.** Không chỉ đo số dòng giảm. Hãy quan sát thời gian cần để đọc một test, mức độ lỗi strict stubbing, số test ảnh hưởng khi đổi một helper, thời gian chạy và sự ổn định trên CI.

### So sánh trước và sau

| Tiêu chí | Thiết lập lặp mỗi test | Helper quá lớn | Refactor cân bằng |
| --- | --- | --- | --- |
| Wiring | Lặp dài | Ẩn | `@BeforeEach` rõ ràng. |
| Điều kiện mỗi nhánh | Rõ nhưng nhiều dòng | Bị giấu | Hiển thị qua `when`/`given...`. |
| Assertion | Ở test | Ẩn trong helper | Ở test. |
| Strict stubbing | Có thể ổn nhưng lặp | Dễ có stub thừa | Stub đúng từng nhánh. |
| Thay đổi một kịch bản | Sửa tại test | Có thể ảnh hưởng nhiều test | Sửa tại test hoặc helper nhỏ. |
| Chẩn đoán lỗi | Dễ tìm nhưng dài | Khó tìm nguồn gốc | Dễ tìm và gọn. |

**Đừng tối ưu “line count” bằng mọi giá.** Mã kiểm thử là tài sản bảo vệ hành vi; điều quan trọng là mức độ hiểu được và chi phí thay đổi an toàn.

## 21. Những lỗi thường gặp khi gom fixture

| Dấu hiệu | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| `UnnecessaryStubbingException` sau refactor | Helper/setup chung tạo stub mà test không dùng. | Chuyển stubbing về đúng nhánh; xóa default không cần. |
| `PotentialStubbingProblem` | SUT gọi khác argument của stub, hoặc helper giả định sai SKU/quantity. | Kiểm tra contract và matcher, không bật lenient ngay. |
| Test payment declined bất ngờ thành công | Helper happy path stub payment `true` rồi test ghi đè sai hoặc không ghi đè. | Không dùng helper tổng hợp cho nhánh từ chối. |
| Input invalid vẫn gọi cổng ngoài | Validation bị sai hoặc service dùng mock khác. | Giữ `verifyNoInteractions(...)` cho đúng cổng và đúng SUT. |
| Test pass nhưng quên `store.save` | Chỉ assert status, helper verify bị bỏ qua. | Verify tác động quan trọng trong test thành công. |
| Test pass dù quantity sai | Matcher `anyInt()` quá rộng che lỗi. | Dùng input cụ thể hoặc verification có ý nghĩa. |
| Test không rõ đang kiểm tra gì | Helper tên `setupAll`/`runAndAssert` giấu Given–When–Then. | Tách helper nhỏ; giữ Act/Assert tại test. |
| Suite fail ngẫu nhiên | Fake/builder/SUT mutable được dùng chung giữa test. | Tạo instance per-test, không chia sẻ state tùy tiện. |
| Mockito mock bị reset trước verification | Helper gọi `reset(...)` hoặc `clearInvocations(...)`. | Bỏ reset; dựng fixture mới. |
| `ArgumentCaptor` không bắt được | Verification chạy trước Act hoặc SUT dùng mock khác. | Đồng bộ workflow và inject đúng dependency. |
| Test async thỉnh thoảng xanh đỏ | Helper chờ bằng `Thread.sleep` thay vì completion signal. | Dùng future/latch/executor điều khiển được. |
| @Nested dùng chung quá nhiều stub | Parent/nested `@BeforeEach` cung cấp cả những bước không chạy. | Giữ wiring chung, stubbing cục bộ. |
| `@InjectMocks` cho null dependency | Mockito không tạo/inject như dự kiến. | Dùng constructor tường minh và kiểm tra fixture. |
| Spring test không dùng mock local | `@Mock` không override bean trong context. | Chọn bean override phù hợp hoặc test JUnit thuần. |
| Test chỉ verify method nội bộ | Oververification để đổi lấy số dòng helper ít hơn. | Quay lại output và side effect nghiệp vụ. |

## 22. Bài tập: rút gọn setup nhưng giữ kịch bản tự mô tả

Một `SubscriptionService` nhận ba cổng:

~~~java
interface PlanCatalog {
    long monthlyPriceCents(String planCode);
}

interface PaymentGateway {
    boolean charge(String accountId, long amountCents);
}

interface SubscriptionStore {
    void activate(String accountId, String planCode);
}
~~~

Chính sách:

- Plan code rỗng → `IllegalArgumentException` và **không gọi cổng nào**.
- Plan giá âm → báo lỗi, không charge, không activate.
- Charge `false` → kết quả `PAYMENT_DECLINED`, không activate.
- Charge `true` → kích hoạt subscription đúng account/plan; kết quả `ACTIVE`.

Một fixture cũ có `@BeforeEach` như sau:

~~~java
@BeforeEach
void prepareEverything() {
    service = new SubscriptionService(catalog, gateway, store);

    when(catalog.monthlyPriceCents("PRO"))
        .thenReturn(99_000L);
    when(gateway.charge("ACC-17", 99_000L))
        .thenReturn(true);
}
~~~

Đoạn này là **khung tình huống**, giả định `SubscriptionService`, `service` và các `@Mock` đã được người học định nghĩa. Nó cố ý có vấn đề **stub chung quá mức**.

### Yêu cầu

1. Giữ `@BeforeEach` chỉ để dựng `SubscriptionService` thật.
2. Viết `validRequest()` hoặc `SubscriptionRequestBuilder` nhỏ, với account `ACC-17` và plan `PRO`, không dùng object mutable static.
3. Viết bốn test tương ứng bốn nhánh; mỗi test **chỉ stub các method thật sự được gọi**.
4. Với plan rỗng, assert exception và `verifyNoInteractions(catalog, gateway, store)`.
5. Với price âm, stub catalog `-1L`, assert lỗi và không charge/activate.
6. Với charge từ chối, stub catalog `99_000L` và gateway `false`, assert `PAYMENT_DECLINED`, không activate.
7. Với charge thành công, stub catalog `99_000L`, gateway `true`, assert `ACTIVE` và `verify(store).activate("ACC-17", "PRO")`.
8. Nếu có năm plan code invalid cùng kỳ vọng, cân nhắc `@ParameterizedTest`. Không gộp bốn **nhánh nghiệp vụ khác nhau** chỉ để giảm số method test.
9. Thử đổi implementation để gọi `store.activate(...)` cả khi payment trả `false`. Test nào phải đỏ?
10. Review: helper nào rút gọn có ích, helper nào làm người đọc không thấy điều kiện của test?

### Khung refactor gợi ý

~~~java
@BeforeEach
void setUp() {
    service = new SubscriptionService(catalog, gateway, store);
}

// Mỗi test tự định nghĩa điều kiện:
// when(catalog.monthlyPriceCents("PRO")).thenReturn(...);
// when(gateway.charge("ACC-17", ...)).thenReturn(...);

// Không thêm tất cả vào @BeforeEach chỉ vì nhiều test có dùng.
~~~

Gợi ý cách đọc kết quả sau khi refactor: Một người chưa biết code có thể mở riêng test `chargeTuChoiThiKhongActivate` và thấy ngay **giá gói, quyết định thanh toán, kết quả trả về và hành động bị cấm**. Nếu phải truy ngược qua nhiều helper mới biết gateway trả `false`, việc trích xuất đã đi quá xa.

## 23. Checklist bảo trì bộ test sau khi giảm lặp

- **Đúng SUT:** Các test có chạy class nghiệp vụ thật, chỉ mock phụ thuộc?
- **Có chủ đích:** Mỗi test có thể mô tả bằng *Given–When–Then* mà không cần mở nhiều helper?
- **Wiring:** `@BeforeEach` chủ yếu dựng fixture, không stub toàn bộ kịch bản?
- **Dữ liệu:** Input mặc định nằm trong factory/builder dễ hiểu và bất biến theo từng test?
- **Override rõ:** Điểm khác biệt quan trọng (quantity, price, payment response) hiển thị tại test?
- **Helper:** Tên `given...` nói rõ điều kiện; không dùng ba boolean bí ẩn hoặc mã mode?
- **Không giấu Act:** Lời gọi API public của SUT vẫn nhìn thấy trong test?
- **Assertions:** Expected status/exception/tổng tiền quan trọng vẫn hiện rõ?
- **Verification:** Chỉ xác minh side effect thuộc hợp đồng, kể cả tương tác bị cấm?
- **Không oververify:** Không thêm `verifyNoMoreInteractions`/`InOrder` chỉ để khóa toàn bộ implementation?
- **Strict stubbing:** Không có stub thừa do setup chung; không bật `lenient` toàn cục để giấu lỗi?
- **Matcher:** Không dùng matcher quá rộng làm dữ liệu sai vẫn được chấp nhận?
- **Captor:** Chỉ dùng nếu cần inspect payload; không thêm captor khi `equals` đã đủ?
- **Parameterized:** Chỉ gộp các dữ liệu có **cùng quy tắc và kỳ vọng**?
- **Nested:** Stubbing ở group setup có thực sự cần cho **mọi test con**?
- **Test isolation:** Không chia sẻ fake/builder mutable, SUT state hay task đang chạy giữa các test?
- **Async:** Có chờ workflow hoàn tất trước khi assertion/verification?
- **Spring:** Có chọn test context đúng mục tiêu, không nhầm `@Mock` local với bean override?
- **Độ mạnh:** Nếu bỏ một lệnh lưu/gửi hoặc tính sai tiền, test có thất bại?
- **Giá trị bảo trì:** Ít dòng lặp hơn **và** từng kịch bản vẫn đọc được nhanh, lỗi dễ chẩn đoán?

**Tài liệu tham khảo:** [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/), [Mockito API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html), [Mockito JUnit Jupiter Extension](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org/mockito/junit/jupiter/MockitoExtension.html), [Mockito Strictness](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/quality/Strictness.html). Hãy đối chiếu API và hành vi strictness với phiên bản thư viện thực tế của dự án.

**Ghi nhớ:** Refactor test tốt **không đồng nghĩa xóa sạch trùng lặp**. Hãy gom *wiring và dữ liệu hợp lệ lặp ổn định* vào fixture nhỏ, để *stubbing thể hiện điều kiện của từng nhánh* ngay tại test hoặc helper `given...` tên rõ, và giữ *Act–Assert–Verify* quan trọng dễ nhìn. Tránh `@BeforeEach` stub mọi thứ, helper “làm tất cả”, `lenient` toàn cục và oververification. Khi từng kịch bản vẫn tự mô tả, unit test Java vừa ít phần thiết lập lặp hơn, vừa đáng tin và bền vững khi mã production được tái cấu trúc.

