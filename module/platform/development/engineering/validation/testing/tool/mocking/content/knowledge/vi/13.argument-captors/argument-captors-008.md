# Phân biệt `ArgumentCaptor`, `ArgumentMatcher` và `Answer`

> **Thu thập tham số — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Khi viết unit test Java bằng Mockito, có ba công cụ đều có thể “đụng đến đối số của lời gọi mock” nhưng phục vụ **ba câu hỏi khác nhau**: `ArgumentMatcher` quyết định **lời gọi nào khớp điều kiện**; `ArgumentCaptor` thu thập **đối số đã được truyền** để kiểm tra sau; `Answer` quyết định **mock sẽ làm gì hoặc trả gì khi được gọi**. Hiểu đúng ranh giới này giúp cô lập phụ thuộc bằng test double, viết stubbing rõ ràng, kiểm tra dữ liệu bằng assertion và chỉ verify những tương tác thực sự quan trọng, tránh test dễ vỡ khi refactor.

## 1. Ba công cụ, ba mục tiêu

Giả sử `CheckoutService` dùng bảng giá `PriceCatalog`, tính tổng tiền rồi gửi `PaymentRequest` sang `PaymentPort`. Trong test, `CheckoutService` là **SUT (System Under Test)** thật; `PriceCatalog` và `PaymentPort` được thay bằng Mockito mock.

Một test có thể cần:

1. **Chuẩn bị giá đầu vào:** mọi SKU bắt đầu bằng `PROMO-` được trả đơn giá `80.00`. Đây là vai trò của matcher bên trong stubbing.
2. **Xem chính xác request đã gửi:** SUT đã tạo request với mã đơn, số tiền, đơn vị tiền tệ nào? Đây là vai trò của captor trong verification.
3. **Mô phỏng phụ thuộc phản hồi linh hoạt:** giá trả về thay đổi theo SKU; hoặc cổng thanh toán ném lỗi với số tiền vượt giới hạn. Đây là vai trò của `Answer`.

| Công cụ | Câu hỏi nó trả lời | Vị trí thường dùng | Dữ liệu tạo ra |
| --- | --- | --- | --- |
| `ArgumentMatcher<T>`, ví dụ `argThat(...)`, `eq(...)`, `anyString()` | “Đối số của lời gọi có **khớp điều kiện** này không?” | Stubbing và verification | Điều kiện chọn invocation; **không phải assertion JUnit**. |
| `ArgumentCaptor<T>` | “**SUT thực sự đã gửi** đối số nào qua mock?” | Verification sau khi gọi SUT | `getValue()` / `getAllValues()` để đọc và assert. |
| `Answer<T>`, ví dụ `thenAnswer(...)`, `doAnswer(...)` | “Mock phải **trả giá trị, ném lỗi hoặc thực hiện hành vi giả lập** nào khi nhận lời gọi?” | Stubbing | Phản hồi động hoặc tác dụng được mô phỏng trong test. |

Cả ba đều là API của Mockito; **không công cụ nào thay thế việc gọi SUT thật và assert kết quả nghiệp vụ**.

```mermaid
flowchart LR
    T[Test JUnit] -->|Arrange: stub với matcher / Answer| C[PriceCatalog mock]
    T -->|Act| S[CheckoutService thật]
    S -->|unitPrice sku| C
    S -->|submit PaymentRequest| P[PaymentPort mock]
    T -->|Assert kết quả| R[PaymentRequest trả về]
    S --> R
    T -->|Verify + captor hoặc matcher| P
```

## 2. Phân biệt giai đoạn: Arrange, Act, Assert, Verify

Một unit test dễ đọc thường diễn tiến theo cách sau:

```java
// Arrange: điều khiển phản hồi của phụ thuộc.
when(prices.unitPrice("BOOK"))
        .thenReturn(new BigDecimal("125.00"));

// Act: chạy code sản phẩm THẬT.
PaymentRequest result = sut.checkout("ORD-17", "BOOK", 2);

// Assert: kết quả nghiệp vụ đúng.
assertEquals(new BigDecimal("250.00"), result.amount());

// Verify: kết quả được gửi tới cổng có ý nghĩa nghiệp vụ.
verify(payment).submit(requestCaptor.capture());

PaymentRequest sent = requestCaptor.getValue();
assertEquals("ORD-17", sent.orderId());
assertEquals(new BigDecimal("250.00"), sent.amount());
```

Ở đây, `requestCaptor` là một `ArgumentCaptor<PaymentRequest>` đã được tạo. Không cần matcher hoặc `Answer` phức tạp khi dữ liệu đầu vào có thể stub bằng một `thenReturn(...)` đơn giản.

**Nguyên tắc lựa chọn:** nếu chỉ muốn biết một đối số có đúng một điều kiện ngắn, dùng matcher; nếu cần kiểm tra nhiều thuộc tính của **đối số thực tế**, dùng captor; nếu mock phải tính phản hồi theo invocation, dùng `Answer`.

## 3. `ArgumentMatcher`: đối sánh mà không cần giữ lại đối số

`org.mockito.ArgumentMatcher<T>` mô tả một điều kiện đối sánh. Mockito cung cấp sẵn các matcher trong `org.mockito.ArgumentMatchers`:

- `eq(value)`: so sánh theo equality phù hợp với kiểu đối số.
- `same(reference)`: đối số phải là **chính cùng object**.
- `anyString()`, `anyInt()`, `any(SomeType.class)`: khớp những giá trị tương ứng; matcher có kiểu như `anyString()` không khớp `null` trong Mockito hiện đại.
- `isNull()`, `nullable(SomeType.class)`: biểu diễn rõ yêu cầu về `null`.
- `argThat(predicate)`: matcher do test tự định nghĩa.

Ví dụ matcher trong **stubbing**:

```java
when(prices.unitPrice(argThat(sku ->
        sku != null && sku.startsWith("PROMO-"))))
    .thenReturn(new BigDecimal("80.00"));
```

Mockito chỉ trả đơn giá `80.00` khi lời gọi `prices.unitPrice(sku)` **khớp predicate**. Khi SUT gọi `prices.unitPrice("PROMO-PEN")`, stub này được chọn; `prices.unitPrice("BOOK")` thì không khớp.

Ví dụ matcher trong **verification**:

```java
verify(payment).submit(argThat(request ->
        request != null
        && "ORD-18".equals(request.orderId())
        && request.amount().compareTo(new BigDecimal("240.00")) == 0
));
```

Trong trường hợp này, matcher kiểm tra ngay điều kiện của đối số đã được SUT gửi đến mock. `argThat` không tự lưu request cho test đọc bằng `getValue()`. Nếu predicate trở nên quá dài, sử dụng `ArgumentCaptor` rồi tách thành nhiều assertion rõ hơn.

### Một matcher viết thành class

Khi quy tắc được dùng nhiều lần và có tên miền nghiệp vụ rõ, có thể viết:

```java
final class AmountAtMost implements ArgumentMatcher<PaymentRequest> {
    private final BigDecimal limit;

    AmountAtMost(BigDecimal limit) {
        this.limit = limit;
    }

    @Override
    public boolean matches(PaymentRequest request) {
        return request != null
                && request.amount().compareTo(limit) <= 0;
    }

    @Override
    public String toString() {
        return "payment amount at most " + limit;
    }
}

// Trong verify hoặc stubbing, sau khi SUT đã chạy:
verify(payment).submit(argThat(
        new AmountAtMost(new BigDecimal("500.00"))));
```

`PaymentRequest` là kiểu ứng dụng; cần import `org.mockito.ArgumentMatcher` và `ArgumentMatchers.argThat`. `toString()` giúp thông báo mismatch dễ hiểu hơn. Matcher nên diễn tả **điều kiện dữ liệu**, không nên gọi DB, ghi state hay tự thay đổi đối số trong `matches(...)`.

### Quy tắc không trộn literal và matcher

Với lời gọi nhiều tham số, nếu **một** tham số dùng matcher, các tham số còn lại cũng phải dùng matcher:

```java
// Giả sử gateway.charge(String orderId, BigDecimal amount).

// SAI: trộn một literal và một matcher trong cùng invocation.
// verify(gateway).charge("ORD-17", any(BigDecimal.class));

// ĐÚNG:
verify(gateway).charge(
        eq("ORD-17"), any(BigDecimal.class));

// Nếu cả hai đều có giá trị kỳ vọng cụ thể, cũng có thể:
verify(gateway).charge(
        "ORD-17", new BigDecimal("250.00"));
```

`eq(...)` và `argThat(...)` là **matcher được đăng ký** cho Mockito; không gọi chúng ở ngoài ngữ cảnh stubbing/verification rồi hiểu kết quả như một phép kiểm tra boolean bình thường. Để tự assert dữ liệu, dùng JUnit `assertEquals`, `assertTrue` hoặc các assertion phù hợp.

## 4. `ArgumentCaptor`: thu đúng đối số SUT đã gửi

`ArgumentCaptor<T>` đóng vai trò “ống thu” đối số tại thời điểm Mockito **xác minh lời gọi**. Cách dùng cơ bản:

```java
ArgumentCaptor<PaymentRequest> captor =
        ArgumentCaptor.forClass(PaymentRequest.class);

verify(payment).submit(captor.capture());

PaymentRequest actual = captor.getValue();
assertEquals("ORD-17", actual.orderId());
assertEquals(new BigDecimal("250.00"), actual.amount());
```

Quy trình:

1. **Act:** chạy SUT để nó tạo và gửi request.
2. **Verify:** `verify(payment).submit(captor.capture())` vừa xác nhận invocation tồn tại, vừa capture đối số khớp.
3. **Assert:** `getValue()` trả request đã capture để so sánh những trường cần thiết.

**Captor không phải kiểm thử kết quả tự động.** `capture()` không khẳng định amount đúng: test phải viết assertion. Nếu mock chưa từng nhận lời gọi phù hợp, bước `verify` thất bại trước khi `getValue()` hữu ích.

### `@Captor` và vòng đời test

Khi đã dùng `MockitoExtension`, có thể khai báo:

```java
@ExtendWith(MockitoExtension.class)
class ExampleTest {
    @Mock PaymentPort payment;
    @Captor ArgumentCaptor<PaymentRequest> requests;
}
```

MockitoExtension sẽ khởi tạo field `@Mock` và `@Captor` cho test. Không cần tự tạo lại captor ở mỗi test nếu dùng annotation và vòng đời JUnit 5 mặc định; mỗi test được tổ chức độc lập. Không để captor hoặc mock thành `static` rồi dùng chung giữa các test: captor có lịch sử giá trị đã thu, còn mock có stubbing và invocation history.

### Một lời gọi hay nhiều lời gọi?

| Tình huống | Cách đọc captor |
| --- | --- |
| Một invocation được verify | `getValue()` lấy đối số của lời gọi đó. |
| Nhiều invocation được verify | `getAllValues()` trả các đối số đã capture, theo thứ tự. |
| Muốn lấy đối số capture cuối trong số nhiều lần | `getValue()` trả **giá trị capture cuối cùng**. |
| Muốn đối chiếu nhiều field của một request | Lấy đối tượng rồi dùng nhiều JUnit assertion. |

Ví dụ:

```java
sut.checkout("ORD-21", "BOOK", 1);
sut.checkout("ORD-22", "PEN", 2);

verify(payment, times(2)).submit(requests.capture());

List<PaymentRequest> sent = requests.getAllValues();
assertEquals(2, sent.size());
assertEquals("ORD-21", sent.get(0).orderId());
assertEquals("ORD-22", sent.get(1).orderId());
```

Đoạn này giả định `sut`, `payment`, `requests` đã được tạo và giá cho hai SKU đã được stub; cần import `java.util.List` và `Mockito.times`. Không khẳng định thứ tự giữa **những mock khác nhau** từ danh sách này; nếu thứ tự hai cổng hiệu ứng là hợp đồng, dùng `InOrder`.

### Khi nào không cần captor?

Nếu chỉ cần một giá trị cụ thể và kiểu có equality phù hợp, dòng sau gọn và đủ ý nghĩa:

```java
verify(payment).submit(
        new PaymentRequest("ORD-17",
                new BigDecimal("250.00"), "VND"));
```

Với `record`, `equals` so sánh các thành phần. Không phải mọi DTO đều có `equals` theo giá trị; nếu dùng lớp không override `equals` mà muốn kiểm tra field, captor hoặc `argThat` sẽ rõ hơn.

## 5. `Answer`: quyết định phản hồi khi mock nhận lời gọi

`org.mockito.stubbing.Answer<T>` là một callback nhận `InvocationOnMock` và trả phản hồi của stubbing. Với API trả giá trị, dùng:

```java
when(prices.unitPrice(anyString()))
        .thenAnswer(invocation -> {
            String sku = invocation.getArgument(0, String.class);

            if (sku.startsWith("PROMO-")) {
                return new BigDecimal("80.00");
            }
            return new BigDecimal("100.00");
        });
```

Khi SUT gọi `prices.unitPrice("PROMO-PEN")`, Mockito gọi `Answer` và nhận `80.00`. Với `prices.unitPrice("BOOK")`, nó nhận `100.00`.

Khác biệt với captor: `Answer` **thực thi trong lúc mock được gọi**, còn captor thường chỉ dùng để **quan sát sau khi SUT thực thi**. Khác biệt với matcher: matcher quyết định *lời gọi khớp hay không*; `Answer` quyết định *trả lời thế nào sau khi stub đã được chọn*.

```mermaid
flowchart TD
    A[SUT gọi mock] --> B{Matcher khớp stub?}
    B -->|Không| C[Phản hồi mặc định / stub khác]
    B -->|Có| D[Chạy Answer của stub]
    D --> E[Đọc đối số và tính kết quả hoặc ném lỗi]
    E --> F[SUT nhận phản hồi]
    F --> G[Test assert kết quả SUT]
```

### `thenReturn` khác `thenAnswer`

| API | Khi nào chọn | Ví dụ |
| --- | --- | --- |
| `thenReturn(value)` | Phản hồi cố định, không phụ thuộc đối số. | `thenReturn(new BigDecimal("125.00"))` |
| `thenReturn(a, b)` | Các lần gọi kế tiếp lần lượt trả giá trị đã cho. | Polling: `PENDING` rồi `DONE`. |
| `thenAnswer(inv -> ...)` | Phản hồi tính động từ đối số hoặc tình huống. | Đơn giá thay đổi theo nhóm SKU. |
| `thenThrow(exception)` | Một invocation phải ném lỗi có chủ đích. | Mô phỏng truy vấn thất bại. |
| `doAnswer(inv -> ...).when(mock).voidMethod(...)` | Mô phỏng hành vi của phương thức `void`. | Ghi nhận trong fake callback hoặc từ chối request. |

Đừng vội dùng `Answer` khi `thenReturn` đủ đơn giản; callback lớn khiến setup khó đọc và có nguy cơ tạo lại logic của sản phẩm bên trong test.

### `doAnswer` cho phương thức `void`

Phương thức `void` không thể dùng `when(mock.voidMethod()).thenReturn(...)` vì Java không cho truyền một biểu thức `void` vào `when`. Khi cần phản hồi có điều kiện, dùng `doAnswer`:

```java
doAnswer(invocation -> {
    PaymentRequest request =
            invocation.getArgument(0, PaymentRequest.class);

    if (request.amount().compareTo(new BigDecimal("400.00")) > 0) {
        throw new IllegalStateException("limit exceeded");
    }

    return null; // Phản hồi thành công của phương thức void.
}).when(payment).submit(any(PaymentRequest.class));
```

`doAnswer` có thể ghi dữ liệu vào một danh sách local để kiểm tra sau, nhưng nếu **chỉ muốn xem đối số đã gửi**, captor trong verification thường đơn giản và rõ ràng hơn. Khi muốn mô phỏng phụ thuộc từ chối một giao dịch, `doAnswer` có thể diễn đạt được điều kiện lỗi — không cần làm cổng thanh toán thật.

**Lưu ý với spy:** `when(spy.realMethod()).thenAnswer(...)` có thể khiến phương thức thật được đánh giá trong lúc setup. Nếu cần chặn phương thức thật có tác dụng phụ, họ cú pháp `doAnswer(...).when(spy).method(...)` thường thích hợp hơn.

## 6. Ví dụ hoàn chỉnh: JUnit 5, Mockito và cả ba công cụ

Ví dụ sử dụng Java 17+ (vì `record`), JUnit Jupiter và `mockito-junit-jupiter`. Tất cả kiểu ứng dụng được khai báo trong cùng lớp test để minh họa độc lập; các test chạy với `MockitoExtension`.

```java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {

    interface PriceCatalog {
        BigDecimal unitPrice(String sku);
    }

    interface PaymentPort {
        void submit(PaymentRequest request);
    }

    record PaymentRequest(
            String orderId, BigDecimal amount, String currency) { }

    static final class CheckoutService {
        private final PriceCatalog prices;
        private final PaymentPort payment;

        CheckoutService(PriceCatalog prices, PaymentPort payment) {
            this.prices = prices;
            this.payment = payment;
        }

        PaymentRequest checkout(String orderId, String sku, int quantity) {
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                        "quantity must be positive");
            }

            BigDecimal total = prices.unitPrice(sku)
                    .multiply(BigDecimal.valueOf(quantity));

            PaymentRequest request =
                    new PaymentRequest(orderId, total, "VND");
            payment.submit(request);
            return request;
        }
    }

    @Mock PriceCatalog prices;
    @Mock PaymentPort payment;
    @Captor ArgumentCaptor<PaymentRequest> requests;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        sut = new CheckoutService(prices, payment);
    }

    @Test
    void captor_kiem_tra_request_da_duoc_gui() {
        when(prices.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        PaymentRequest receipt =
                sut.checkout("ORD-17", "BOOK", 2);

        // Trước hết: assert kết quả nghiệp vụ của SUT.
        assertAll(
                () -> assertEquals("ORD-17", receipt.orderId()),
                () -> assertEquals(new BigDecimal("250.00"),
                        receipt.amount()),
                () -> assertEquals("VND", receipt.currency())
        );

        // Tiếp theo: xác minh hiệu ứng và capture request thực tế.
        verify(payment).submit(requests.capture());

        PaymentRequest sent = requests.getValue();
        assertAll(
                () -> assertEquals("ORD-17", sent.orderId()),
                () -> assertEquals(new BigDecimal("250.00"),
                        sent.amount()),
                () -> assertEquals("VND", sent.currency())
        );
    }

    @Test
    void matcher_chon_gia_khuyen_mai_va_verify_dieu_kien() {
        when(prices.unitPrice(argThat(sku ->
                sku != null && sku.startsWith("PROMO-"))))
            .thenReturn(new BigDecimal("80.00"));

        PaymentRequest receipt =
                sut.checkout("ORD-18", "PROMO-PEN", 3);

        assertEquals(new BigDecimal("240.00"), receipt.amount());

        verify(payment).submit(argThat(request ->
                request != null
                && "ORD-18".equals(request.orderId())
                && request.amount()
                        .compareTo(new BigDecimal("240.00")) == 0
        ));
    }

    @Test
    void answer_tinh_phan_hoi_tu_sku() {
        when(prices.unitPrice(anyString()))
                .thenAnswer(invocation -> {
                    String sku =
                            invocation.getArgument(0, String.class);
                    return sku.startsWith("PROMO-")
                            ? new BigDecimal("80.00")
                            : new BigDecimal("100.00");
                });

        PaymentRequest promo =
                sut.checkout("ORD-19", "PROMO-BOOK", 2);
        PaymentRequest normal =
                sut.checkout("ORD-20", "BOOK", 1);

        assertEquals(new BigDecimal("160.00"), promo.amount());
        assertEquals(new BigDecimal("100.00"), normal.amount());

        verify(payment, times(2)).submit(requests.capture());
        List<PaymentRequest> sent = requests.getAllValues();
        assertEquals(2, sent.size());
        assertEquals("ORD-19", sent.get(0).orderId());
        assertEquals("ORD-20", sent.get(1).orderId());
    }

    @Test
    void doAnswer_mo_phong_cong_void_tu_choi() {
        when(prices.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("500.00"));

        doAnswer(invocation -> {
            PaymentRequest request = invocation.getArgument(
                    0, PaymentRequest.class);

            if (request.amount()
                    .compareTo(new BigDecimal("400.00")) > 0) {
                throw new IllegalStateException("limit exceeded");
            }
            return null;
        }).when(payment).submit(any(PaymentRequest.class));

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout("ORD-21", "BOOK", 1)
        );

        assertEquals("limit exceeded", error.getMessage());

        verify(payment).submit(argThat(request ->
                request != null
                && "ORD-21".equals(request.orderId())
                && request.amount()
                        .compareTo(new BigDecimal("500.00")) == 0
        ));
    }
}
```

### Đọc ví dụ theo từng kỹ thuật

**Test 1 — Captor:** stub giá cố định và kiểm tra kết quả trả về; sau đó verify `payment.submit(...)` và assert request **thực tế** đã qua cổng. Captor phù hợp vì có ba field quan trọng.

**Test 2 — Matcher:** `argThat` được dùng hai lần với hai mục đích khác nhau: chọn phản hồi của catalog theo SKU ở bước Arrange, và kiểm tra một thuộc tính của request tại bước Verify. Nó không lưu object để đọc sau.

**Test 3 — Answer:** callback đọc `sku` của invocation để tính đơn giá; `getAllValues()` thu hai request được gửi qua mock. Sự kết hợp có chủ đích: **Answer tạo dữ liệu đầu vào linh hoạt**, **Captor quan sát hiệu ứng đầu ra**, còn **JUnit assertion kiểm tra kết quả của SUT**.

**Test 4 — doAnswer:** callback mô phỏng một cổng `void` từ chối giao dịch quá hạn mức. SUT hiện tại truyền ngoại lệ lên caller; test xác nhận nhánh lỗi. Trong sản phẩm thật, nếu có yêu cầu rollback hoặc đổi trạng thái khi cổng thất bại, cần thêm những test riêng cho logic đó.

Trong cả bốn test, các đối tượng mock được cung cấp riêng theo vòng đời test; không có test nào mock chính `CheckoutService`. Với `PaymentPort.submit(...)` là phương thức `void`, mock thông thường chưa stub vốn đã **không thực thi tác dụng phụ**, nên những test không cần `doNothing()`.

## 7. `ArgumentCaptor` và `ArgumentMatcher` có thể cùng xuất hiện không?

Có, nhưng phải biết vì sao. Xét cổng có nhiều đối số:

```java
interface EventPublisher {
    void publish(String topic, PaymentRequest request);
}
```

Để kiểm tra topic cụ thể và capture request:

```java
ArgumentCaptor<PaymentRequest> requestCaptor =
        ArgumentCaptor.forClass(PaymentRequest.class);

verify(publisher).publish(
        eq("payments"),
        requestCaptor.capture()
);

PaymentRequest actual = requestCaptor.getValue();
assertEquals("ORD-17", actual.orderId());
```

`eq("payments")` dùng làm matcher cho tham số thứ nhất, `capture()` vừa là một matcher đối số vừa lưu giá trị cho tham số thứ hai; do đó **mọi tham số trong invocation đã được mô tả bằng matcher** theo quy tắc Mockito.

Nếu chỉ muốn kiểm tra hai tham số có dữ liệu đúng và kiểu request có `equals` đáng tin cậy:

```java
verify(publisher).publish(
        "payments",
        new PaymentRequest(
                "ORD-17", new BigDecimal("250.00"), "VND")
);
```

Không cần captor. Nếu muốn điều kiện không phụ thuộc scale của `BigDecimal`, matcher `argThat(...)` hoặc captor rồi so sánh `compareTo` sẽ rõ ý định hơn.

## 8. Các lỗi dễ gặp khi dùng captor

### 8.1. Capture quá sớm hoặc không có invocation

```java
// Sai ý định: chưa gọi SUT.
// verify(payment).submit(requests.capture());
// PaymentRequest request = requests.getValue();
```

Đối tượng `ArgumentCaptor` không tự theo dõi tất cả lời gọi nếu test chưa thực hiện verification với `capture()`. Hãy **Act trước**, rồi verify, cuối cùng đọc `getValue()`.

### 8.2. Dùng captor chỉ để làm stubbing

```java
// Không ưu tiên:
// when(prices.unitPrice(skuCaptor.capture()))
//         .thenReturn(new BigDecimal("100.00"));
```

Về mặt API, captor có thể tham gia stubbing, nhưng kiểu test này thường khó hiểu: nếu SUT không gọi lời gọi dự kiến, việc đọc giá trị capture không giúp chẩn đoán rõ bằng một verification thất bại. Hãy dùng `eq`/`anyString`/`argThat` để **chọn stub**, và dùng captor khi **verify**.

### 8.3. Quên số lần gọi khi capture nhiều invocation

```java
sut.checkout("ORD-31", "BOOK", 1);
sut.checkout("ORD-32", "BOOK", 2);

// Nếu hai lần gọi đều có cùng method:
// verify(payment).submit(requests.capture()); // Sai số lần mặc định!

verify(payment, times(2)).submit(requests.capture());
List<PaymentRequest> all = requests.getAllValues();
```

Lưu ý ví dụ cần đã stub `prices.unitPrice("BOOK")` để SUT tính được tổng. `verify(mock)` mặc định chờ một lần gọi khớp; khi cần hai lần, dùng `times(2)`. Chỉ kiểm tra số lần nếu đó là điều kiện có ý nghĩa: thanh toán hai lần cho cùng giao dịch có thể là lỗi nghiêm trọng.

### 8.4. Captor không tạo snapshot bất biến

`ArgumentCaptor` lưu **tham chiếu đến object** đã được truyền, không tự clone sâu DTO mutable. Nếu SUT gửi một đối tượng rồi sửa nội dung của chính đối tượng đó, `getValue()` có thể cho thấy trạng thái sau cùng, **không phải trạng thái tại thời điểm gọi**.

Ví dụ giả định:

```java
class MutableRequest {
    String status;
}

MutableRequest req = new MutableRequest();
req.status = "READY";
payment.send(req);
req.status = "SENT";

// Captor thu cùng tham chiếu req.
// Nếu kiểm tra về sau, status có thể đã là SENT.
```

Đây là minh họa về tham chiếu và mutation, không phải code hoàn chỉnh của `PaymentPort` ở mục 6. Khi cần xác nhận *snapshot* tại thời điểm gửi, nên dùng request bất biến (`record` hoặc DTO immutable) hay một fake/`Answer` sao chép chính những trường cần kiểm tra **ngay lúc invocation xảy ra**. Đừng nghĩ captor tự cung cấp snapshot.

### 8.5. Dùng captor trên spy hoặc mock chia sẻ giữa test

Spy có thể chạy phương thức thật; captor không chặn được tác dụng phụ thật của spy. Mock/captor dùng chung giữa test còn gây rò stubbing, invocation và giá trị capture. Nên khởi tạo fixture độc lập theo từng test; dùng `doReturn` hoặc `doAnswer` để chặn hành vi thật khi cần stub một spy.

## 9. Các bẫy của matcher: `null`, identity và predicate quá rộng

**`null`:** `anyString()` và `any(PaymentRequest.class)` trong Mockito hiện đại không khớp `null`; dùng `isNull()` hoặc `nullable(...)` nếu kịch bản cần. Với `argThat(req -> req.amount()...)`, thêm guard `req != null` nếu lời gọi thực tế có thể là `null`.

**Equality và identity:** `eq(expected)` dùng phép so sánh equality phù hợp; `same(expected)` kiểm tra cùng reference. Nếu SUT có quyền tạo request mới nhưng nội dung đúng, matcher `same` có thể làm test thất bại vô ích. Nếu một lớp DTO không override `equals` theo dữ liệu, dùng captor hoặc `argThat` thay vì giả định `eq` tự so sánh mọi field.

**Predicate quá rộng:** `verify(payment).submit(any(PaymentRequest.class))` chỉ chứng minh có một request không `null` được gửi, chưa đảm bảo đúng số tiền hoặc mã đơn. Nên dùng điều kiện phù hợp với hợp đồng, không phải matcher rộng nhất cho tiện.

**Predicate quá chặt:** kiểm tra mười field không liên quan đến yêu cầu cũng làm test giòn. Chỉ khẳng định các thuộc tính quan trọng, hoặc dùng value object có equality ổn định.

**Trộn matcher và literal:** trong một lời gọi nhiều tham số, đã dùng matcher cho một tham số thì các tham số còn lại cũng phải dùng matcher. Ví dụ `publish(eq("payments"), captor.capture())` hợp lệ; `publish("payments", captor.capture())` không hợp lệ.

## 10. `Answer` mạnh nhưng dễ làm bài test trở nên khó bảo trì

`Answer` hữu ích để mô phỏng giao thức phức tạp, nhưng không nên biến nó thành một bản sao thuật toán của SUT:

```java
// Giả định không mong muốn: Answer sao chép logic tính chiết khấu
// phức tạp từ mã sản phẩm, khiến test và SUT có thể cùng sai.
when(prices.unitPrice(anyString()))
        .thenAnswer(invocation -> {
            // Hàng chục nhánh phân loại, thuế, khuyến mãi...
            // Nên cân nhắc đưa sang fake hoặc test riêng.
            return new BigDecimal("100.00");
        });
```

Thay vào đó:

- Với một giá cố định, dùng `thenReturn(...)`.
- Với vài SKU, stub riêng từng giá bằng `when(...).thenReturn(...)`.
- Với một bảng giá nhiều SKU, cân nhắc **fake** trong bộ nhớ (ví dụ `Map<String, BigDecimal>`) để mô tả dữ liệu, không sao chép logic tính giá phức tạp.
- Chỉ dùng `Answer` để mô phỏng phản hồi phụ thuộc biến thiên theo đối số, callback hoặc failure mode mà test thực sự cần.

### `Answer` khác `ArgumentMatcher` về trách nhiệm

Ví dụ này có cả hai:

```java
when(prices.unitPrice(argThat(sku ->
        sku != null && sku.startsWith("PROMO-"))))
    .thenAnswer(invocation -> {
        String sku = invocation.getArgument(0, String.class);
        return sku.endsWith("-BOOK")
                ? new BigDecimal("70.00")
                : new BigDecimal("80.00");
    });
```

- Matcher chọn những lời gọi **thuộc nhóm `PROMO-`**.
- `Answer` quyết định đơn giá **trong nhóm đã khớp**.
- Test gọi SUT và **assert kết quả** đúng cho SKU đang xét.

Đoạn code này chỉ minh họa cách phối hợp, không phải khuyến nghị luôn cần hai tầng logic. Nếu điều kiện đủ đơn giản, các stub cụ thể hoặc một fake rõ ràng thường dễ đọc hơn.

## 11. Khi nào nên dùng fake thay vì matcher/captor/Answer?

Mockito `mock(...)` có thể đóng vai trò stub khi cấp phản hồi, đóng vai trò mock khi theo dõi tương tác. `spy(...)` cho phép dùng hành vi thật của một object và quan sát/stub một phần lời gọi, nhưng cần quản lý tác dụng phụ và trạng thái.

Một **fake** có triển khai hoạt động đơn giản, ví dụ repository trong bộ nhớ, lại phù hợp khi kết quả cuối là **trạng thái** mà test có thể quan sát:

```java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }

    @Override
    public Order findById(String id) {
        return orders.get(id);
    }
}
```

Đoạn trên giả định interface `OrderRepository` và kiểu `Order` của ứng dụng, cùng import `java.util.Map` và `java.util.HashMap`. Mỗi test nên tạo một fake mới. Khi SUT lưu đơn, assertion trên `fake.findById(...)` có thể phản ánh hành vi nghiệp vụ gần hơn việc verify mọi lời gọi `save` và `findById`.

Captor hữu ích hơn khi cần quan sát **object được gửi qua một cổng hiệu ứng** không có trạng thái fake dễ đọc, như gửi email hoặc yêu cầu thanh toán. Matcher hữu ích để chọn stub/đối số. `Answer` hữu ích để mô phỏng **phản hồi động**. Không có một test double hay công cụ nào phù hợp cho mọi trường hợp.

## 12. Checklist lựa chọn công cụ

| Yêu cầu cụ thể | Công cụ nên chọn | Vì sao? |
| --- | --- | --- |
| Giá cố định cho SKU `BOOK` | `when(...).thenReturn(...)` | Không cần điều kiện hoặc callback phức tạp. |
| Khớp mọi SKU bắt đầu bằng `PROMO-` | `argThat(...)` | Mô tả rõ điều kiện chọn lời gọi. |
| Kiểm tra request đúng toàn bộ giá trị và có `equals` phù hợp | `verify(mock).send(eq(expected))` hoặc giá trị trực tiếp | Ngắn gọn, không phải capture. |
| SUT tạo request, cần kiểm tra ba field | `ArgumentCaptor` + nhiều assertion | Thông báo lỗi và dữ liệu thực tế rõ ràng. |
| Muốn kiểm tra một field với predicate ngắn | `argThat(...)` trong `verify` | Không cần đối tượng captor. |
| Phản hồi của phụ thuộc thay đổi theo đối số | `thenAnswer(...)` | Logic phản hồi thực thi tại invocation. |
| Mô phỏng phương thức `void` ném lỗi dựa vào request | `doAnswer(...)` hoặc `doThrow(...)` nếu lỗi cố định | Không thể dùng `thenReturn` cho `void`. |
| Nhiều lần gửi, cần xem từng request | `verify(..., times(n))` + `getAllValues()` | Thu được toàn bộ đối số đã verify. |
| Muốn biết các hiệu ứng xảy ra đúng thứ tự | `InOrder` (có thể kết hợp captor) | Thứ tự là trách nhiệm của `InOrder`, không phải captor. |
| Repository có dữ liệu mutable đơn giản | Fake trong bộ nhớ, assert trạng thái | Bớt phụ thuộc cách SUT gọi nội bộ. |
| Cấm toàn bộ tương tác với cổng trên nhánh lỗi | `verifyNoInteractions(...)` | Không cần captor hay matcher vì không được có invocation. |

## 13. Thực hành tự kiểm tra

**1. Test muốn biết địa chỉ email thực tế SUT truyền vào `send(EmailRequest)` và kiểm tra cả `recipient` lẫn `subject`. Nên dùng gì?**  
`ArgumentCaptor<EmailRequest>` trong `verify(...)`, sau đó dùng JUnit assertion trên hai field. Nếu kiểu request có equality phù hợp và bạn đã có expected object, `eq(expected)` cũng có thể đủ.

**2. Trong stubbing, muốn mọi SKU bắt đầu `VIP-` được trả cùng một giá. Dùng captor, matcher hay Answer?**  
Dùng matcher `argThat(sku -> sku != null && sku.startsWith("VIP-"))` với `thenReturn(fixedPrice)`. Không cần Answer nếu giá là hằng số.

**3. Muốn đơn giá thay đổi theo tiền tố SKU khi mock nhận lời gọi. Công cụ nào phù hợp?**  
`thenAnswer(...)`, đọc `InvocationOnMock.getArgument(...)` và trả giá theo quy tắc đơn giản. Có thể dùng fake nếu dữ liệu hay logic ngày càng phức tạp.

**4. `ArgumentCaptor.capture()` có tự chứng minh amount đúng không?**  
Không. Nó capture giá trị trong verification; test phải assert amount sau khi `getValue()`, hoặc dùng matcher với điều kiện về amount.

**5. `verify(payment, times(3)).submit(captor.capture())` đã pass. Đọc cả ba request bằng gì?**  
`captor.getAllValues()`. `getValue()` chỉ lấy giá trị capture cuối cùng.

**6. `ArgumentCaptor` có chụp bản sao DTO mutable tại thời điểm gọi không?**  
Không. Nó lưu tham chiếu đến object; nếu object sau đó bị mutate, việc đọc captor có thể thấy trạng thái mới. Dùng DTO bất biến hoặc lưu snapshot riêng khi cần.

**7. Trong `verify(publisher).publish("payments", captor.capture())`, lỗi gì?**  
Đã trộn literal với matcher (`capture()`). Sửa thành `publish(eq("payments"), captor.capture())`.

**8. Muốn xác minh cổng thanh toán được gọi đúng một lần với số tiền đúng. Có nên chỉ dùng `any(PaymentRequest.class)` không?**  
Không đủ nếu số tiền là yêu cầu. Dùng `eq`, `argThat` hoặc captor để kiểm tra amount; số lần mặc định của `verify` là một lần khi điều kiện khớp.

**9. Vì sao không dùng `Answer` để thực hiện lại toàn bộ phép tính của `CheckoutService`?**  
Vì test double có thể sao chép cùng một lỗi với SUT, làm test pass giả. Hãy stub phản hồi của phụ thuộc, rồi assert chính phép tính do SUT thật thực hiện.

## 14. Ghi nhớ và quy trình áp dụng

Khi chuẩn bị một unit test Mockito mới, hãy xác định **điều muốn chứng minh** trước khi chọn API:

1. Tạo SUT thật; inject mock/stub/fake cho phụ thuộc cần cô lập.
2. Nếu cần dữ liệu cố định, stub bằng `thenReturn`; nếu lời gọi được chọn theo điều kiện, thêm `ArgumentMatcher`.
3. Chỉ dùng `Answer` khi phản hồi/hành vi giả lập phải phụ thuộc invocation hoặc cần mô phỏng callback/exception có điều kiện.
4. Gọi SUT; **assert kết quả, trạng thái hoặc ngoại lệ** trước.
5. Nếu có tương tác ngoài biên cần kiểm tra, dùng `verify`; chọn matcher cho điều kiện ngắn, captor khi cần đọc và assert đối số cụ thể.
6. Tránh khóa chặt mọi helper, object identity hoặc thứ tự lời gọi không thuộc hợp đồng; nếu thứ tự thực sự quan trọng, dùng `InOrder` với những mốc cần thiết.
7. Giữ các test độc lập và nhỏ; tránh mock SUT, captor dùng chung hoặc `Answer` phức tạp hơn mã đang kiểm thử.

**Kết luận:** `ArgumentMatcher` **chọn lời gọi theo điều kiện**; `ArgumentCaptor` **thu đối số để kiểm tra sau**; `Answer` **quyết định phản hồi hoặc hành vi của mock**. Ba công cụ bổ trợ nhau nhưng không đồng nghĩa. Dùng đúng công cụ cho đúng giai đoạn sẽ khiến unit test Java bằng Mockito rõ mục đích, phát hiện sai lệch nghiệp vụ và ít bị ảnh hưởng bởi refactor hợp lệ.
