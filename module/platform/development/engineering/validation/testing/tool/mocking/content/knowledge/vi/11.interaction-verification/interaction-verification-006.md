# Kiểm chứng lời gọi với tham số cụ thể và matcher

Trong unit test Java với Mockito, **stubbing** giúp điều khiển kết quả của dependency, còn **interaction verification** giúp trả lời câu hỏi: *đối tượng đang kiểm thử đã gửi đúng lời gọi đến cộng tác viên hay chưa?* Không chỉ cần biết một cổng thanh toán đã được gọi; đôi khi ta phải biết nó được gọi với **đúng mã đơn, đúng số tiền**, hoặc hệ thống gửi thông báo với **đúng người nhận và nội dung chứa mã giao dịch**.

Mockito cung cấp cú pháp `verify(mock).method(arguments)` để kiểm tra tương tác trên mock. Ta có thể dùng **đối số cụ thể** khi toàn bộ giá trị là hợp đồng, hoặc dùng **argument matcher** như `eq(...)`, `anyString()`, `contains(...)`, `startsWith(...)` và `argThat(...)` khi chỉ một phần của giá trị cần đáp ứng điều kiện.

Điểm quan trọng là **kiểm chứng vừa đủ**: xác minh các yêu cầu có ý nghĩa nghiệp vụ, không biến unit test thành bản sao của từng dòng triển khai. Một test chỉ verify không có assertion kết quả cũng có thể bỏ sót lỗi, trong khi test verify mọi getter và thứ tự mọi lời gọi lại dễ vỡ khi refactor.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Sử dụng `verify(mock).method(value)` để kiểm tra một lời gọi với tham số cụ thể.
2. Phân biệt **giá trị bằng nhau** (`equals`) với **cùng tham chiếu** (`same`).
3. Kết hợp `eq` với `anyString`, `contains`, `startsWith`, `endsWith`, `matches` và `argThat`.
4. Tránh `InvalidUseOfMatchersException` khi một lời gọi có nhiều tham số.
5. Dùng `times(n)`, `never()` và `verifyNoInteractions(...)` phù hợp với từng nhánh nghiệp vụ.
6. Chọn `ArgumentCaptor` hoặc assertion trên kết quả khi chúng diễn đạt yêu cầu rõ hơn matcher.
7. Phân biệt một tương tác **đã được yêu cầu trên mock** với tác dụng phụ **thực sự thành công ở hệ thống bên ngoài**.
8. Viết unit test JUnit 5/Mockito cho service thật với các tình huống thành công, không đủ hàng, dữ liệu sai và thanh toán bị từ chối.

## 2. Verify kiểm tra điều gì?

Khi một phương thức của service thật gọi dependency mock, Mockito ghi lại tên method và đối số của lời gọi. Sau bước thực thi (*Act*), test có thể so sánh những lời gọi đã ghi với kỳ vọng:

```java
verify(paymentGateway).charge("ORDER-7", 250_000L);
```

Nghĩa là: phải tồn tại **đúng một** lời gọi `charge(...)` khớp với hai tham số trên. Đây là dạng ngắn của:

```java
verify(paymentGateway, times(1)).charge("ORDER-7", 250_000L);
```

Quy tắc về số lần rất quan trọng:

- `verify(mock).method(args)` kiểm tra **một lần khớp** theo mặc định.
- `verify(mock, times(2)).method(args)` kiểm tra **hai lần khớp**.
- `verify(mock, never()).method(args)` kiểm tra **không có lời gọi khớp**.
- Những lời gọi **khác** trên mock không tự động làm một verification riêng thất bại; muốn cấm chúng cần diễn đạt yêu cầu bổ sung, không mặc nhiên xem mọi tương tác đều không hợp lệ.

`verify(...)` **không gọi method nghiệp vụ trên dependency thật**. Nó chỉ đối chiếu lịch sử tương tác mà Mockito ghi nhận. Vì thế `verify(paymentGateway).charge(...)` không chứng minh tiền đã bị thu thật; điều đó thuộc integration/contract test của adapter thanh toán.

```mermaid
flowchart LR
    T["Arrange: tạo mock, stub phản hồi cần thiết"] --> A["Act: chạy service thật"]
    A --> M["Service gọi method trên mock"]
    M --> R["Mockito ghi nhận method và arguments"]
    R --> V["Assert kết quả và verify tương tác"]
    V --> D{"Có lời gọi khớp và đúng số lần?"}
    D -- "Có" --> P["Verification đạt"]
    D -- "Không" --> F["Verification thất bại"]
```

## 3. Đối số cụ thể: lựa chọn mặc định khi giá trị phải chính xác

Nếu yêu cầu là “thu 250.000 VND cho đơn `ORDER-7`”, hãy diễn đạt trực tiếp:

```java
verify(paymentGateway).charge("ORDER-7", 250_000L);
```

Mockito so sánh tham số theo cơ chế **equality** tương ứng, không yêu cầu hai đối tượng phải là cùng một instance. Với `String`, nội dung chuỗi được so sánh bằng `equals`; với record Java, `equals` do compiler sinh dựa trên các component.

Ví dụ:

```java
record PaymentCommand(String orderId, long amountVnd) {}

interface PaymentCommandPort {
    void submit(PaymentCommand command);
}

PaymentCommandPort commands = mock(PaymentCommandPort.class);
commands.submit(new PaymentCommand("ORDER-7", 250_000L));

verify(commands).submit(new PaymentCommand("ORDER-7", 250_000L));
```

Hai object `PaymentCommand` khác instance nhưng **bằng nhau theo giá trị**, nên verification thành công. Đây là ví dụ quan sát trực tiếp mock để minh họa `equals`; test ứng dụng thực nên **gọi service thật** rồi verify tương tác do service tạo ra.

Nếu kiểu object không cài đặt `equals` theo giá trị (class Java mặc định dùng identity), nên xem xét sử dụng value object/record, `argThat(...)` hoặc `ArgumentCaptor`. Đừng tự động dùng `same(...)` để giải quyết một vấn đề vốn cần so sánh nội dung.

## 4. Ví dụ thực tế: đặt hàng, thu tiền và gửi thông báo

Ta tạo một service thật có ba dependency ở ranh giới bên ngoài: kiểm tra tồn kho, thu tiền và phát thông báo. Ví dụ dùng Java 17 và JUnit 5.

### 4.1. Định nghĩa hợp đồng Java

```java
record PurchaseOrder(
        String orderId,
        String sku,
        int quantity,
        long totalVnd,
        String email) {
}

record ChargeReceipt(String transactionId) {}

enum PurchaseStatus {
    PAID,
    OUT_OF_STOCK
}

record PurchaseResult(PurchaseStatus status, String transactionId) {}

interface InventoryGateway {
    boolean isAvailable(String sku, int quantity);
}

interface PaymentGateway {
    ChargeReceipt charge(String orderId, long amountVnd);
}

interface MessageGateway {
    void send(String recipient, String subject, String body);
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String message) {
        super(message);
    }
}

final class PurchaseService {
    private final InventoryGateway inventory;
    private final PaymentGateway payments;
    private final MessageGateway messages;

    PurchaseService(
            InventoryGateway inventory,
            PaymentGateway payments,
            MessageGateway messages) {
        this.inventory = java.util.Objects.requireNonNull(inventory);
        this.payments = java.util.Objects.requireNonNull(payments);
        this.messages = java.util.Objects.requireNonNull(messages);
    }

    PurchaseResult place(PurchaseOrder order) {
        if (order == null
                || order.orderId() == null || order.orderId().isBlank()
                || order.sku() == null || order.sku().isBlank()
                || order.quantity() <= 0
                || order.totalVnd() <= 0
                || order.email() == null || order.email().isBlank()) {
            throw new IllegalArgumentException("Đơn hàng không hợp lệ");
        }

        if (!inventory.isAvailable(order.sku(), order.quantity())) {
            return new PurchaseResult(PurchaseStatus.OUT_OF_STOCK, null);
        }

        ChargeReceipt receipt =
                payments.charge(order.orderId(), order.totalVnd());

        String subject = "Đơn " + order.orderId() + " đã thanh toán";
        String body = "Mã giao dịch: " + receipt.transactionId()
                + "; Tổng: " + order.totalVnd() + " VND";

        messages.send(order.email(), subject, body);
        return new PurchaseResult(
                PurchaseStatus.PAID, receipt.transactionId());
    }
}
```

**Quy tắc nghiệp vụ quan trọng:** đơn sai bị từ chối trước khi gọi dependency; hết hàng thì không thu tiền/gửi thông báo; thu tiền thành công thì gửi đúng người nhận và thông tin thanh toán; khi cổng thanh toán ném lỗi, không được gửi thông báo thành công.

### 4.2. Lớp test hoàn chỉnh

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.contains;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class PurchaseServiceTest {
    @Mock InventoryGateway inventory;
    @Mock PaymentGateway payments;
    @Mock MessageGateway messages;

    PurchaseService service;

    @BeforeEach
    void setUp() {
        service = new PurchaseService(inventory, payments, messages);
    }

    private PurchaseOrder order(String id, int quantity) {
        return new PurchaseOrder(
                id, "BOOK-9", quantity, 250_000L, "lan@example.test");
    }

    @Test
    void thanhCongThiThuDungTienVaGuiThongBao() {
        when(inventory.isAvailable("BOOK-9", 2)).thenReturn(true);
        when(payments.charge("ORDER-7", 250_000L))
                .thenReturn(new ChargeReceipt("TX-99"));

        PurchaseResult actual = service.place(order("ORDER-7", 2));

        assertEquals(new PurchaseResult(PurchaseStatus.PAID, "TX-99"),
                actual);
        verify(inventory).isAvailable("BOOK-9", 2);
        verify(payments).charge("ORDER-7", 250_000L);
        verify(messages).send(
                eq("lan@example.test"),
                eq("Đơn ORDER-7 đã thanh toán"),
                contains("Mã giao dịch: TX-99")
        );
    }

    @Test
    void hetHangThiKhongThuTienHayGuiThongBao() {
        when(inventory.isAvailable("BOOK-9", 2)).thenReturn(false);

        PurchaseResult actual = service.place(order("ORDER-8", 2));

        assertEquals(
                new PurchaseResult(PurchaseStatus.OUT_OF_STOCK, null),
                actual);
        verify(inventory).isAvailable("BOOK-9", 2);
        verifyNoInteractions(payments, messages);
    }

    @Test
    void duLieuSaiThiKhongGoiHeThongNgoai() {
        assertThrows(IllegalArgumentException.class,
                () -> service.place(order("ORDER-9", 0)));

        verifyNoInteractions(inventory, payments, messages);
    }

    @Test
    void thanhToanBiTuChoiThiKhongThongBaoThanhCong() {
        when(inventory.isAvailable("BOOK-9", 1)).thenReturn(true);
        when(payments.charge("ORDER-10", 250_000L))
                .thenThrow(new PaymentDeclinedException("Card declined"));

        assertThrows(PaymentDeclinedException.class,
                () -> service.place(order("ORDER-10", 1)));

        verify(payments).charge("ORDER-10", 250_000L);
        verifyNoInteractions(messages);
    }
}
```

Trong test thành công, hai lời gọi tới `inventory` và `payments` được verify bằng **đối số cụ thể**, vì SKU, số lượng, mã đơn và số tiền là những giá trị cần chính xác. Với thông báo, người nhận và tiêu đề được kiểm tra chính xác bằng `eq`, còn body chỉ cần chứa mã giao dịch; điều này cho phép bổ sung nội dung không quan trọng mà không làm test thất bại.

Trong các nhánh lỗi, `verifyNoInteractions(...)` bảo vệ yêu cầu **không tạo tác dụng phụ**. Không nên stub `messages.send(...)` thành công vì method `void` trên mock đã mặc định không làm gì.

## 5. Cú pháp verify với matcher và quy tắc phối hợp đối số

Lời gọi `MessageGateway.send(...)` có ba tham số. Mockito yêu cầu: **nếu một đối số dùng matcher thì tất cả đối số của chính lời gọi ấy phải dùng matcher**.

**Sai:**

```java
verify(messages).send(
        "lan@example.test",  // Literal không phải matcher.
        "Đơn ORDER-7 đã thanh toán",
        contains("TX-99")    // Matcher.
);
```

Đoạn trên có thể gây `InvalidUseOfMatchersException` vì số matcher được đăng ký không tương ứng với số đối số của method.

**Đúng:**

```java
verify(messages).send(
        eq("lan@example.test"),
        eq("Đơn ORDER-7 đã thanh toán"),
        contains("TX-99")
);
```

**Cũng đúng khi kiểm tra toàn bộ giá trị chính xác:** không cần matcher nào cả.

```java
verify(messages).send(
        "lan@example.test",
        "Đơn ORDER-7 đã thanh toán",
        "Mã giao dịch: TX-99; Tổng: 250000 VND"
);
```

Lựa chọn thứ hai chặt hơn và sẽ thất bại nếu chỉ thay lời văn không thuộc hợp đồng. Chọn theo yêu cầu thực tế chứ không theo số matcher viết được.

Quy tắc tương tự khi stubbing:

```java
when(payments.charge(eq("ORDER-7"), anyLong()))
        .thenReturn(new ChargeReceipt("TX-99"));
```

Đoạn trên cần `import static org.mockito.ArgumentMatchers.anyLong;`. Tuy nhiên, nếu **đúng số tiền** là yêu cầu nghiệp vụ cần bảo vệ, hãy stub `charge("ORDER-7", 250_000L)` thay vì `anyLong()` để tránh vô tình chấp nhận sai số.

## 6. Các matcher phổ biến và ý nghĩa thực tế

| Matcher | Điều kiện khớp | Dùng khi |
| --- | --- | --- |
| `eq("ORDER-7")` | Bằng giá trị theo `equals` | Mã đơn, email, trạng thái phải chính xác |
| `anyString()` | Bất kỳ chuỗi **không-null**, kể cả chuỗi rỗng | Nội dung chuỗi thật sự không liên quan tới kịch bản |
| `anyLong()`, `anyInt()` | Giá trị primitive tương ứng | Tham số số không thuộc hợp đồng đang kiểm tra |
| `any(PaymentCommand.class)` | Một instance thuộc kiểu phù hợp, **không-null** | Chỉ quan tâm đã cung cấp một command hợp lệ về kiểu |
| `contains("TX-99")` | Chuỗi có đoạn ký tự nguyên văn | Body chứa mã giao dịch |
| `startsWith("Đơn ORDER-7")` | Chuỗi bắt đầu bằng tiền tố nguyên văn | Yêu cầu format ở đầu message |
| `endsWith("VND")` | Chuỗi kết thúc bằng hậu tố nguyên văn | Yêu cầu đơn vị ở cuối message |
| `matches("TX-\\d{2}")` | Regex khớp **toàn chuỗi** | Mã giao dịch có định dạng cụ thể |
| `isNull()` | Tham số thực tế là `null` | Hợp đồng cho phép hoặc yêu cầu null |
| `notNull()` | Tham số thực tế khác `null` | Không quan tâm nội dung khác |
| `argThat(predicate)` | Điều kiện tự viết trả `true` | Kiểm tra nhiều trường hoặc quy tắc đặc biệt |
| `same(instance)` | **Cùng tham chiếu** với instance | Identity mới thực sự là hợp đồng |

Hãy cẩn thận với `anyString()` và `any(Class)`: trong Mockito hiện đại, các matcher có kiểm tra kiểu **không khớp `null`**. `any()` dạng không đối số có thể khớp `null`; khi cần kiểm tra null, hãy viết `isNull()` hoặc `nullable(String.class)` để nêu ý định rõ ràng.

Các matcher chuỗi nguyên văn phân biệt hoa/thường và khoảng trắng. `matches(...)` nhận **Java regex**; viết `"TX-\\d{2}"` ở source Java để regex nhận được `TX-\d{2}`. Khác với `contains(...)`, matcher `matches(...)` kiểm tra toàn bộ chuỗi, không chỉ tìm đoạn con.

## 7. Giá trị bằng nhau và cùng tham chiếu khác nhau thế nào?

Với class value object hoặc record, bạn thường muốn so sánh **giá trị**, không phải xem có tạo ra đúng object ở cùng một dòng code hay không.

```java
PaymentCommand actual = new PaymentCommand("ORDER-7", 250_000L);
PaymentCommand expected = new PaymentCommand("ORDER-7", 250_000L);

// expected.equals(actual) == true nhờ record.
// expected == actual        == false vì là hai instance.
```

Mockito cung cấp:

```java
verify(commands).submit(eq(expected));    // So sánh bằng equality.
verify(commands).submit(same(expected));  // So sánh identity; chỉ đạt nếu chính instance này đã truyền.
```

Hai câu `verify` trên là **hai tình huống đối chiếu khác nhau**, không mặc định đều thành công cho mọi lời gọi. Nếu production tạo instance mới có nội dung tương đương, `eq` có thể khớp nhưng `same` không khớp.

**Khi nào dùng `same`?** Khi việc giữ nguyên một instance chính là yêu cầu (ví dụ chuyển tiếp cùng token object có identity quan trọng). Với yêu cầu phổ biến như gửi DTO, request hoặc event, kiểm tra bằng equality hoặc các trường nghiệp vụ thường bền vững hơn.

Khi class không ghi đè `equals`, `eq(new SomeDto(...))` có thể thất bại dù dữ liệu tương đương vì equality mặc định dựa trên identity. Đó là lý do nên thiết kế value object phù hợp, hoặc dùng `argThat`/`ArgumentCaptor` khi cần.

## 8. argThat khi điều kiện phức tạp hơn một matcher đơn

Giả sử ta muốn đảm bảo body chứa mã giao dịch **và** tổng số tiền, không quan trọng thêm lời chào hoặc dấu câu. `argThat` cho phép dùng một predicate:

```java
verify(messages).send(
        eq("lan@example.test"),
        eq("Đơn ORDER-7 đã thanh toán"),
        argThat(body -> body != null
                && body.contains("TX-99")
                && body.contains("250000 VND"))
);
```

Đoạn trên cần:

```java
import static org.mockito.ArgumentMatchers.argThat;
```

**Luôn xử lý `null`** trong predicate nếu có khả năng tham số thực tế là null. Nếu gọi `body.contains(...)` ngay trên `null`, chính matcher có thể ném `NullPointerException`, làm thông báo lỗi khó hiểu hơn.

Nếu điều kiện dùng nhiều lần, hãy đặt tên có nghĩa:

```java
private static org.mockito.ArgumentMatcher<String> receiptBody(
        String transactionId, long amountVnd) {
    return body -> body != null
            && body.contains(transactionId)
            && body.contains(amountVnd + " VND");
}

// Trong verification:
verify(messages).send(
        eq("lan@example.test"),
        eq("Đơn ORDER-7 đã thanh toán"),
        argThat(receiptBody("TX-99", 250_000L))
);
```

Helper chỉ nên biểu diễn **hợp đồng**; đừng chuyển toàn bộ logic xây thông báo từ production vào một matcher rồi kiểm tra hai bản sao của cùng thuật toán.

### Matcher không phải hàm kiểm tra String bình thường

Sai về cách sử dụng:

```java
String expectedBody = contains("TX-99");
verify(messages).send(eq("lan@example.test"),
        eq("Đơn ORDER-7 đã thanh toán"), expectedBody);
```

`contains(...)` đăng ký matcher trong Mockito và trả một giá trị giả để hoàn thành biểu thức Java; không phải kết quả `String` có thể lưu rồi sử dụng như dữ liệu. Hãy gọi matcher **trực tiếp trong `verify(...)` hoặc `when(...)`**.

## 9. ArgumentCaptor khi cần xem đối số thực tế để assert nhiều điều

`ArgumentCaptor<T>` giúp lấy lại đối số được gửi tới mock, sau đó dùng assertion JUnit trên nội dung:

```java
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;

ArgumentCaptor<String> bodyCaptor =
        ArgumentCaptor.forClass(String.class);

// Sau khi service.place(order("ORDER-7", 2)) đã chạy:
verify(messages).send(
        eq("lan@example.test"),
        eq("Đơn ORDER-7 đã thanh toán"),
        bodyCaptor.capture()
);

String body = bodyCaptor.getValue();
assertTrue(body.contains("TX-99"));
assertTrue(body.contains("250000 VND"));
```

`ArgumentCaptor` phù hợp khi:

- Muốn kiểm tra **nhiều thuộc tính** của cùng một đối số;
- Đối số là DTO lớn, cần assert các trường cụ thể với thông báo lỗi rõ;
- Muốn phân tích các tham số của một chuỗi lời gọi bằng `getAllValues()`.

Nếu chỉ cần một điều kiện `contains("TX-99")`, matcher trong `verify` thường dễ đọc hơn. Captor cũng **không nên dùng để stub**; khi định nghĩa phản hồi, `when(...).thenReturn(...)` hoặc `thenAnswer(...)` với matcher phù hợp thể hiện ý định rõ hơn.

## 10. Số lần gọi: times, never, atLeastOnce và giới hạn cần nhớ

`verify` không chỉ đối sánh giá trị mà còn có thể kiểm tra số lần:

```java
verify(payments, times(1)).charge("ORDER-7", 250_000L);
verify(messages, never()).send(
        eq("wrong@example.test"), anyString(), anyString());
verify(inventory, atLeastOnce()).isAvailable(eq("BOOK-9"), anyInt());
```

Các dòng trên là ví dụ cú pháp dùng trên **những tương tác đã được thực hiện trong bối cảnh test phù hợp**. Cần static import:

```java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.atLeastOnce;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
```

| Cách verify | Ý nghĩa |
| --- | --- |
| `verify(mock).call(args)` | Chính xác 1 lời gọi khớp |
| `verify(mock, times(2)).call(args)` | Chính xác 2 lời gọi khớp |
| `verify(mock, never()).call(args)` | Không có lời gọi khớp |
| `verify(mock, atLeastOnce()).call(args)` | Có ít nhất 1 lời gọi khớp |
| `verifyNoInteractions(mock)` | Không có tương tác nào được ghi nhận với mock |
| `verifyNoMoreInteractions(mock)` | Không còn tương tác **chưa được verify** |

**Khác biệt giữa `never` và `verifyNoInteractions`**: nếu một gateway có lời gọi `charge("ORDER-7", ...)` nhưng không có `charge("ORDER-8", ...)` thì `never().charge("ORDER-8", ...)` vẫn đạt, trong khi `verifyNoInteractions(gateway)` thất bại vì đã có tương tác. Dùng điều kiện phủ định đúng với hợp đồng:

- *“Không được thu tiền cho bất kỳ đơn nào nếu hết hàng”* → `verifyNoInteractions(payments)`.
- *“Không được gửi thông báo đến địa chỉ sai”* → `never().send(eq(wrongEmail), ..., ...)`, nhưng cần thêm verification đủ mạnh rằng thông báo đúng đã được gửi nếu đó là kết quả mong đợi.

**Cẩn thận với `verifyNoMoreInteractions`:** nếu buộc mọi lời gọi phải được verify, test có thể hỏng khi code thêm một tương tác không làm đổi hành vi. Dùng nó khi *không có thao tác ngoài danh sách cho phép* là yêu cầu thật, chẳng hạn một quy trình có tác dụng phụ cần kiểm soát chặt.

## 11. Kiểm chứng thứ tự chỉ khi thứ tự là hợp đồng

Trong quy trình thanh toán, đôi khi yêu cầu là phải **thu tiền thành công trước khi phát thông báo đã thanh toán**. Nếu thứ tự này quan trọng, `InOrder` giúp kiểm tra:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

InOrder sequence = inOrder(payments, messages);

sequence.verify(payments).charge("ORDER-7", 250_000L);
sequence.verify(messages).send(
        eq("lan@example.test"),
        eq("Đơn ORDER-7 đã thanh toán"),
        contains("TX-99")
);
```

Ví dụ này chỉ có ý nghĩa sau khi **Act** gọi `service.place(...)` trong kịch bản thành công. `InOrder` kiểm tra thứ tự giữa những lời gọi đã chọn, không có nghĩa toàn bộ lời gọi khác đều bị cấm. Nếu cần thêm điều kiện, xem `verifyNoMoreInteractions` của `InOrder` và cân nhắc kỹ vì nó siết hợp đồng test.

Không nhất thiết verify thứ tự giữa `inventory`, `payments`, `messages` trong tất cả bài test chỉ để ghi lại cấu trúc triển khai. Chỉ kiểm tra thứ tự khi **vi phạm thứ tự sẽ làm sai nghiệp vụ**.

## 12. Stubbing và verification là hai bước khác nhau

Trong test thành công:

```java
when(inventory.isAvailable("BOOK-9", 2)).thenReturn(true);
when(payments.charge("ORDER-7", 250_000L))
        .thenReturn(new ChargeReceipt("TX-99"));

PurchaseResult result = service.place(order("ORDER-7", 2));

assertEquals(PurchaseStatus.PAID, result.status());
verify(payments).charge("ORDER-7", 250_000L);
```

Hai dòng `when(...)` là **đầu vào giả lập từ dependency**. `assertEquals(...)` kiểm tra **kết quả nghiệp vụ quan sát được**. `verify(...)` kiểm tra **yêu cầu hợp tác đã gửi tới cổng thanh toán**.

Không cần verify mọi phương thức đã stub chỉ vì có dòng `when(...)`:

- Nếu giá trị đầu ra của service đủ bảo vệ hành vi, assertion đôi khi đã đủ.
- Nếu method có tác dụng phụ hoặc đối số gửi đi là hợp đồng bắt buộc, verify giúp phát hiện lỗi mà assertion đầu ra không phát hiện.
- Nếu test chỉ verify `inventory.isAvailable(...)` nhưng không assert trạng thái đơn, một service kiểm kho đúng rồi trả trạng thái sai vẫn có thể làm test xanh.

Với mock mặc định, lời gọi chưa stub có thể trả `false`, `0` hoặc `Optional.empty()`. Vì vậy, trong test nhánh quan trọng hãy stub rõ dữ liệu, kể cả khi giá trị tình cờ trùng mặc định, và có thêm kịch bản đối lập.

## 13. Những lỗi thường gặp và cách đọc thất bại

| Dấu hiệu | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| `Wanted but not invoked` | Service không vào nhánh, gọi mock khác hoặc không gọi method mong đợi | Kiểm tra dữ liệu đầu vào, nhánh, setup và đối tượng được inject |
| `Arguments are different` | SKU, email, số tiền hoặc nội dung thực tế khác kỳ vọng | Xem đối số thật Mockito báo; sửa bug hoặc expectation đúng với hợp đồng |
| `TooManyActualInvocations` | Verification mặc định đòi một lần nhưng có nhiều lời gọi khớp | Điều tra duplicate side effect; chỉ dùng `times(2)` khi thật sự cho phép |
| `InvalidUseOfMatchersException` | Trộn matcher với literal hoặc dùng matcher ngoài stubbing/verify | Dùng `eq(...)` cho các tham số cần chính xác |
| `verify(mock, never())` đạt nhưng test vẫn có side effect | Chỉ cấm **một kiểu lời gọi khớp**, không cấm mọi tương tác | Dùng `verifyNoInteractions` nếu hợp đồng cấm tất cả |
| `anyString()` không khớp | Giá trị thật có thể là `null` | Kiểm tra hợp đồng; dùng `isNull()` hoặc `nullable(String.class)` khi cần |
| `eq(expectedDto)` thất bại dù fields nhìn giống | DTO không định nghĩa equality theo giá trị | Dùng record/`equals`, `argThat` hoặc captor |
| Test đỏ khi sửa lời chào trong email | Verification quá chặt vào nội dung không thuộc hợp đồng | Chọn `contains`, `startsWith` hoặc kiểm tra payload có cấu trúc |
| Test chỉ verify nhưng không phát hiện status sai | Thiếu assertion kết quả nghiệp vụ | Bổ sung `assertEquals` hoặc `assertThrows` |
| Dùng `verifyNoMoreInteractions` ở mọi test | Bó buộc mọi thao tác nội bộ | Verify những tác dụng phụ có ý nghĩa, hạn chế ràng buộc thừa |

Khi verification thất bại, đừng vội đổi tất cả matcher thành `any()`. Hãy đọc **wanted invocation** (lời gọi kỳ vọng) và **actual invocation** (lời gọi đã ghi) để biết khác biệt nằm ở tên method, số lần hay đối số. Một sai lệch số tiền hoặc mã người nhận có thể chính là bug mà test cần bảo vệ.

### Đừng verify đối tượng đang kiểm thử như một mock

Đối tượng nghiệp vụ `PurchaseService` phải là **instance thật**, còn `InventoryGateway`, `PaymentGateway` và `MessageGateway` là mock:

```java
PurchaseService service =
        new PurchaseService(inventory, payments, messages);
```

Nếu mock luôn `PurchaseService` rồi verify `service.place(...)`, logic tính nhánh sẽ không chạy thật. Unit test đó chủ yếu xác nhận lời gọi do chính test tạo ra, không chứng minh service hoạt động đúng. Hãy điều khiển dependency bằng stubbing và kiểm tra service qua kết quả/tương tác.

## 14. Chọn mức độ đối sánh để test ít dễ vỡ

Việc chọn cách verify nên theo **ý nghĩa của tham số**, không theo độ phức tạp của Mockito:

| Yêu cầu cần bảo vệ | Kiểm chứng thường phù hợp |
| --- | --- |
| Cổng thanh toán phải nhận **đúng mã đơn và số tiền** | `verify(payments).charge("ORDER-7", 250_000L)` |
| Thông báo phải đến **đúng email** | `eq("lan@example.test")` |
| Body phải **chứa mã giao dịch** | `contains("TX-99")` |
| Chủ đề phải **bắt đầu bằng mã đơn** | `startsWith("Đơn ORDER-7")` |
| Mã theo định dạng chữ và chữ số xác định | `matches("TX-\\d{2}")` |
| DTO phải có ba field hợp lệ | `argThat(dto -> ...)` hoặc `ArgumentCaptor` |
| Không có tác dụng phụ khi dữ liệu sai | `verifyNoInteractions(payments, messages)` |
| Không được thu tiền hai lần | `verify(payments, times(1)).charge(...)` |

Nếu kết quả có cấu trúc, kiểm chứng bằng **record/DTO có equality phù hợp** thường dễ bảo trì hơn việc parse `toString()` bằng regex. Đừng verify getter nội bộ hoặc trình tự đọc dữ liệu nếu những điều đó không ảnh hưởng hợp đồng nghiệp vụ.

Một verification bền vững trả lời rõ: **Nếu điều kiện này sai trong production, ai sẽ bị ảnh hưởng và theo cách nào?** Nếu không có câu trả lời rõ, có thể đó chỉ là một chi tiết triển khai không cần ràng buộc.

## 15. Bài tập thực hành

Giả sử ứng dụng có các port:

```java
interface UserDirectory {
    java.util.Optional<String> phoneOf(String userId);
}

interface OtpGenerator {
    String nextCode();
}

interface SmsGateway {
    void send(String phone, String body);
}
```

`OtpService.sendCode(String userId)` phải tra cứu số điện thoại, tạo OTP và yêu cầu gửi SMS. Hãy tự viết service bằng constructor injection, rồi tạo bốn unit test với MockitoExtension:

1. **User ID không hợp lệ:** không gọi bất kỳ port nào; assert lỗi và `verifyNoInteractions(...)`.
2. **Không tìm thấy số:** stub `phoneOf("U-1") → Optional.empty()`; không gọi `OtpGenerator` hoặc `SmsGateway`.
3. **Gửi thành công:** stub `phoneOf("U-1") → Optional.of("0900000000")` và `nextCode() → "482391"`; verify SMS gửi **đúng số**, body **chứa OTP**; assert kết quả nghiệp vụ nếu service có trả kết quả.
4. **Sinh OTP lỗi:** stub directory hợp lệ rồi cho `nextCode()` ném ngoại lệ; verify **không gửi SMS**.

Thử viết ba kiểu kiểm chứng SMS:

```java
verify(sms).send("0900000000", "Mã OTP: 482391");

verify(sms).send(eq("0900000000"), contains("482391"));

verify(sms).send(
        eq("0900000000"),
        argThat(body -> body != null
                && body.startsWith("Mã OTP:")
                && body.contains("482391"))
);
```

Ba dòng trên minh họa **ba lựa chọn độc lập** để đặt trong những test đã thực sự gọi service; chúng không phải yêu cầu giữ cả ba cùng lúc. Dòng thứ nhất chặt nhất về toàn bộ nội dung, dòng thứ hai chỉ bắt buộc có OTP, dòng thứ ba có thêm yêu cầu prefix. Hãy giải thích lựa chọn nào phù hợp với hợp đồng thực tế và vì sao không nên dùng `anyString()` cho số điện thoại người nhận.

**Thử nghiệm lỗi:** thay số điện thoại đầu ra trong service bằng `"0000000000"` rồi chạy lại test. Một verification kiểm tra đúng số phải thất bại; nếu test vẫn xanh, bạn có thể đã dùng matcher quá rộng.

## 16. Tổng kết

**`verify(mock).method(args)` kiểm tra lời gọi thực sự được gửi đến dependency mock.** Khi tham số cần chính xác, dùng giá trị cụ thể; khi chỉ một thuộc tính quan trọng, dùng matcher thể hiện đúng thuộc tính đó. Nếu một lời gọi có bất kỳ matcher nào, các đối số còn lại cũng phải dùng matcher, thường là `eq(...)` cho giá trị cần bằng chính xác.

Kết hợp verification với **assertion về kết quả nghiệp vụ**, dùng `never` hoặc `verifyNoInteractions` cho các tác dụng phụ bị cấm, và chỉ siết `times`/`InOrder` khi số lần hoặc thứ tự thật sự là yêu cầu. Mục tiêu không phải đếm được nhiều lời gọi nhất mà là **phát hiện đúng bug, tránh gửi sai dữ liệu và giữ test ổn định khi refactor**.
