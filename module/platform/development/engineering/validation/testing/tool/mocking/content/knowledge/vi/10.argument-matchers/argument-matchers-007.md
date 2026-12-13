# Xây dựng ArgumentMatcher có thông báo lỗi dễ hiểu

## 1. Tại sao cần một matcher có mô tả rõ ràng?

Trong unit test Java với Mockito, ta thường cô lập repository, HTTP client hoặc cổng thanh toán bằng **mock**. Khi cần xác nhận dữ liệu gửi từ service đến một phụ thuộc, có thể sử dụng `verify(...)` kết hợp `argThat(...)`. Cách này đặc biệt hữu ích nếu tham số là một object có nhiều thuộc tính.

Ví dụ:

~~~java
verify(paymentGateway).charge(argThat(command ->
    command != null
        && command.amountCents() == 259_900L
        && "VND".equals(command.currency())));
~~~

Đoạn trên đúng về mặt ý tưởng, nhưng nếu test thất bại, biểu thức lambda dài có thể không cung cấp **mô tả điều kiện kỳ vọng** đủ rõ trong thông báo Mockito. Người đọc khó biết cụ thể test muốn một lệnh thanh toán như thế nào, nhất là khi nhiều thuộc tính phải khớp.

Giải pháp là tạo một **`ArgumentMatcher<T>` riêng, có tên rõ ràng, kiểm tra điều kiện trong `matches(T)` và ghi mô tả kỳ vọng bằng `toString()`**. Khi verification thất bại do đối số không khớp, Mockito có thể đưa mô tả này vào phần *wanted invocation*, giúp so sánh với lời gọi thực tế.

Mục tiêu của bài:

- Viết một `ArgumentMatcher<ChargeCommand>` an toàn với `null`, rõ ý nghĩa nghiệp vụ.
- Dùng matcher trong `verify` để kiểm tra đối số gửi đến cổng thanh toán.
- Override `toString()` để thông báo lỗi hiển thị **điều kiện mong đợi**.
- Biết khi nào dùng matcher, khi nào dùng `ArgumentCaptor` kết hợp assertion có thông báo cụ thể.
- Giữ test tập trung vào hợp đồng, tránh phụ thuộc quá nhiều vào cấu trúc nội bộ khiến refactor làm test dễ vỡ.

## 2. Cơ chế của `ArgumentMatcher<T>`

`org.mockito.ArgumentMatcher<T>` là một interface chức năng có phương thức:

~~~java
boolean matches(T argument);
~~~

Trong matcher tự viết, hãy trả:

- `true` khi đối số thực tế đáp ứng điều kiện mong muốn;
- `false` khi đối số không phù hợp, bao gồm cả `null` nếu hợp đồng không cho phép `null`.

`matches(...)` **nên là hàm thuần**: không thay đổi đối số, không ghi database, không gọi mạng và không phụ thuộc thứ tự gọi. Mockito có thể kiểm tra matcher nhiều lần trong quá trình tìm lời gọi phù hợp hoặc tạo thông báo lỗi.

Một matcher có thể override thêm `toString()` của `Object` để mô tả **điều kiện được mong đợi**. Đây không phải một phương thức `describeMismatch(...)` như trong một số thư viện matcher khác; Mockito không yêu cầu bạn ghi trạng thái sai lệch vào matcher.

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| `matches(actual)` | Quyết định đối số thực tế có khớp không. | So sánh mã đơn hàng, số tiền, đơn vị tiền tệ. |
| `toString()` | Mô tả điều kiện kỳ vọng cho thông báo lỗi. | “lệnh thanh toán có amountCents=259900 và currency=VND”. |
| `argThat(matcher)` | Đăng ký matcher trong lời gọi Mockito. | `verify(gateway).charge(argThat(matcher))`. |
| `ArgumentCaptor` | Lấy đối số thực tế để kiểm tra bằng các assertion riêng. | So sánh từng trường với thông báo cụ thể. |

**Lưu ý:** `toString()` giúp mô tả *expected*, còn Mockito thường hiển thị lời gọi *actual* bằng cách biểu diễn đối số. Vì vậy, object đầu vào có `toString()` dễ đọc, chẳng hạn Java `record`, cũng giúp việc chẩn đoán rõ hơn.

## 3. Tình huống: kiểm tra lệnh thanh toán đi qua cổng tích hợp

Giả sử `CheckoutService` đọc đơn hàng và tạo lệnh thanh toán. Quy tắc nghiệp vụ:

1. Đơn hàng phải tồn tại và được phép thanh toán.
2. Khi thanh toán, service chuyển đúng mã đơn hàng, số tiền và loại tiền tệ cho `PaymentGateway`.
3. Lệnh phải mang khóa idempotency nhất quán theo mã đơn, để cổng có thể xử lý yêu cầu lặp theo hợp đồng của nó.
4. Khi đơn hàng bị khóa, service không gọi cổng thanh toán.

`CheckoutService` là **đối tượng thật được kiểm thử**, còn `OrderStore` và `PaymentGateway` được mock. Ta chỉ muốn chứng minh service tạo đúng lệnh và xử lý nhánh nghiệp vụ; không cần kết nối payment provider thật.

Ví dụ dùng **Java 17**, **JUnit Jupiter 5** và **Mockito 5**. Một bộ dependency kiểm thử Maven minh họa:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-junit-jupiter</artifactId>
        <version>5.15.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Các phiên bản trên chỉ là ví dụ được ghim; trong dự án thật, dùng phiên bản do build quản lý và test runner hỗ trợ JUnit Platform.

## 4. Tạo matcher riêng với `matches` và `toString`

Tạo file `src/test/java/demo/DescriptiveArgumentMatcherTest.java`. Toàn bộ lớp mẫu dưới đây là một test độc lập, có cả service, hai cổng và matcher để thấy rõ mối quan hệ.

~~~java
package demo;

import java.util.Objects;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentMatcher;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class DescriptiveArgumentMatcherTest {

    record Order(String id,
                 long amountCents,
                 String currency,
                 boolean payable) {}

    record ChargeCommand(String orderId,
                         long amountCents,
                         String currency,
                         String idempotencyKey) {}

    interface OrderStore {
        Optional<Order> findById(String orderId);
    }

    interface PaymentGateway {
        boolean charge(ChargeCommand command);
    }

    static final class CheckoutService {
        private final OrderStore orders;
        private final PaymentGateway payments;

        CheckoutService(OrderStore orders, PaymentGateway payments) {
            this.orders = orders;
            this.payments = payments;
        }

        boolean pay(String orderId) {
            Order order = orders.findById(orderId)
                .orElseThrow(() ->
                    new IllegalArgumentException("Không thấy đơn hàng"));

            if (!order.payable()) {
                throw new IllegalStateException(
                    "Đơn hàng chưa được phép thanh toán");
            }

            ChargeCommand command = new ChargeCommand(
                order.id(),
                order.amountCents(),
                order.currency(),
                "charge:" + order.id());

            return payments.charge(command);
        }
    }

    static final class ExpectedChargeMatcher
            implements ArgumentMatcher<ChargeCommand> {

        private final ChargeCommand expected;

        ExpectedChargeMatcher(ChargeCommand expected) {
            this.expected = Objects.requireNonNull(expected);
        }

        @Override
        public boolean matches(ChargeCommand actual) {
            return actual != null
                && Objects.equals(expected.orderId(), actual.orderId())
                && expected.amountCents() == actual.amountCents()
                && Objects.equals(expected.currency(), actual.currency())
                && Objects.equals(
                    expected.idempotencyKey(), actual.idempotencyKey());
        }

        @Override
        public String toString() {
            return "lệnh thanh toán có orderId=" + expected.orderId()
                + ", amountCents=" + expected.amountCents()
                + ", currency=" + expected.currency()
                + ", idempotencyKey=" + expected.idempotencyKey();
        }
    }

    @Mock
    OrderStore orders;

    @Mock
    PaymentGateway payments;

    @Test
    void sendsCorrectPaymentCommand() {
        Order order = new Order("ord-42", 259_900L, "VND", true);
        when(orders.findById("ord-42"))
            .thenReturn(Optional.of(order));
        when(payments.charge(any(ChargeCommand.class)))
            .thenReturn(true);

        CheckoutService service = new CheckoutService(orders, payments);
        assertTrue(service.pay("ord-42"));

        ChargeCommand expected = new ChargeCommand(
            "ord-42", 259_900L, "VND", "charge:ord-42");

        verify(payments).charge(
            argThat(new ExpectedChargeMatcher(expected)));
    }

    @Test
    void doesNotChargeLockedOrder() {
        Order order = new Order("ord-43", 50_000L, "VND", false);
        when(orders.findById("ord-43"))
            .thenReturn(Optional.of(order));

        CheckoutService service = new CheckoutService(orders, payments);
        assertThrows(IllegalStateException.class,
            () -> service.pay("ord-43"));

        verifyNoInteractions(payments);
    }
}
~~~

Trong matcher:

- `Objects.equals(...)` tránh lỗi khi một thuộc tính tham chiếu có thể là `null`.
- `actual != null` được kiểm tra trước khi truy cập thuộc tính, bảo đảm matcher không ném `NullPointerException` nếu lời gọi dùng đối số `null`.
- `matches(...)` chỉ trả kết quả đối sánh, không tự `assertEquals(...)` hoặc ghi nhận lỗi vào biến toàn cục.
- `toString()` mô tả **bốn thuộc tính mà test xem là hợp đồng quan trọng**. Chỉ đưa thông tin an toàn vào thông báo lỗi; tránh in token, mật khẩu hoặc dữ liệu nhạy cảm.

Test thành công dùng stub tương đối rộng `any(ChargeCommand.class)` để cổng thanh toán trả `true` cho một lệnh có kiểu phù hợp. Phần **verification** dùng matcher cụ thể để kiểm tra service đã tạo lệnh đúng. Cách tách này giúp khi dữ liệu sai, thông báo trỏ vào đối số không khớp thay vì service thất bại sớm do mock trả `false` mặc định.

Test đơn hàng bị khóa không stub cổng thanh toán; nó kiểm chứng hành vi **không được gọi cổng**. Không nên stub những phương thức mà nhánh kiểm thử không sử dụng.

Chạy test trong dự án Maven đã cấu hình JUnit Jupiter:

~~~powershell
mvn -Dtest=DescriptiveArgumentMatcherTest test
~~~

Kết quả kỳ vọng của mã ví dụ là **2 test chạy, 0 failures, 0 errors**.

## 5. Kiểm tra thông báo lỗi khi một thuộc tính sai

Để quan sát khả năng chẩn đoán, trong test `sendsCorrectPaymentCommand`, **tạm thời** đổi giá trị kỳ vọng ở verification thành `"USD"`:

~~~java
ChargeCommand wrongExpectation = new ChargeCommand(
    "ord-42", 259_900L, "USD", "charge:ord-42");

verify(payments).charge(
    argThat(new ExpectedChargeMatcher(wrongExpectation)));
~~~

Đây là **một thí nghiệm cố ý làm test thất bại**, thay thế cho hai dòng tạo `expected` và verification trong test thành công; không để nó trong phiên bản cuối.

Thông báo của Mockito sẽ thể hiện ý tưởng gần như:

~~~text
Wanted but not invoked:
payments.charge(
    lệnh thanh toán có orderId=ord-42,
    amountCents=259900, currency=USD,
    idempotencyKey=charge:ord-42
);

Actual invocation:
payments.charge(
    ChargeCommand[orderId=ord-42, amountCents=259900,
    currency=VND, idempotencyKey=charge:ord-42]
);
~~~

Đây chỉ là **minh họa**, không phải chuỗi đầu ra chính xác của một phiên bản Mockito cụ thể. Bố cục, cách xuống dòng và cách hiển thị actual invocation có thể thay đổi theo phiên bản và số lời gọi. Tuy nhiên, nội dung từ `toString()` của matcher giúp phần **wanted** dễ hiểu hơn.

Nhìn vào thông báo, ta xác định ngay tình huống: kỳ vọng `currency=USD` trong khi đối tượng service thực sự gửi `currency=VND`. Nếu bỏ override `toString()`, Mockito có thể chỉ hiển thị mô tả matcher chung hoặc tên kiểu khó diễn giải.

**Phân biệt hai loại lỗi:** `matches(...)` trả `false` thì Mockito báo verification không khớp đối số. Nếu bạn ném `AssertionError` trong `matches(...)`, test có thể thất bại ngay trong lúc đối sánh, làm mất ngữ cảnh **wanted/actual** do Mockito cung cấp. Vì vậy, matcher nên trả boolean; dùng assertion ở tầng kiểm thử.

## 6. `toString()` nên mô tả hợp đồng, không liệt kê mọi trường

Trong thực tế, DTO có thể mang cả `traceId`, timestamp, metadata hoặc thông tin debug. Không phải thuộc tính nào cũng đáng xác minh.

| Thuộc tính | Có nên match chặt? | Lý do |
| --- | --- | --- |
| `orderId` | Thường có | Phải thanh toán đúng đơn hàng. |
| `amountCents` | Có | Số tiền sai là lỗi nghiệp vụ quan trọng. |
| `currency` | Có | Sai loại tiền tệ ảnh hưởng thanh toán. |
| `idempotencyKey` | Có nếu hệ thống cam kết | Giúp kiểm tra cùng đơn tạo khóa nhất quán. |
| `traceId` ngẫu nhiên | Thường không | Giá trị thay đổi mỗi lần chạy, nếu không thuộc hợp đồng của test. |
| Thứ tự field trong DTO | Không | Chi tiết cài đặt không ảnh hưởng ý nghĩa của lệnh. |

Đặt tên matcher theo ý định: `ExpectedChargeMatcher`, `ValidShipmentMatcher` hoặc `RequestWithRequiredHeaders`. Một matcher mang ý nghĩa nghiệp vụ và mô tả chính xác điều kiện thường bền vững hơn một chuỗi predicate kiểm tra toàn bộ cấu trúc sâu.

Nếu matcher bắt đầu chứa rất nhiều nhánh điều kiện hoặc phải đọc dữ liệu môi trường, đó có thể là dấu hiệu test đang cố kiểm tra quá nhiều thứ cùng lúc. Tách thành các assertion có ý nghĩa hoặc lựa chọn cấp integration test phù hợp.

## 7. Khi nào nên dùng `ArgumentCaptor` và assertion thay vì matcher?

`ArgumentMatcher` trả lời câu hỏi: *“Có lời gọi nào với đối số thỏa điều kiện này không?”* Nếu muốn biết **chính xác trường nào khác và vì sao**, `ArgumentCaptor` kết hợp `assertAll` của JUnit Jupiter thường đưa ra chẩn đoán chi tiết hơn.

Trong test đã gọi `service.pay("ord-42")`, có thể **thay verification bằng matcher** bằng cách sau:

~~~java
ArgumentCaptor<ChargeCommand> captor =
    ArgumentCaptor.forClass(ChargeCommand.class);

verify(payments).charge(captor.capture());
ChargeCommand actual = captor.getValue();

assertAll("ChargeCommand gửi tới payment gateway",
    () -> assertEquals("ord-42", actual.orderId(), "orderId"),
    () -> assertEquals(259_900L, actual.amountCents(), "amountCents"),
    () -> assertEquals("VND", actual.currency(), "currency"),
    () -> assertEquals(
        "charge:ord-42", actual.idempotencyKey(), "idempotencyKey"));
~~~

Cần import `org.mockito.ArgumentCaptor` và các assertion JUnit như trong ví dụ chính. `assertAll(...)` thu thập nhiều kết quả assertion thất bại và giúp hiển thị tên trường đang khác kỳ vọng. Captor chỉ có dữ liệu để kiểm tra khi lời gọi `charge(...)` thật sự xảy ra; nếu service không gọi gateway, `verify(...)` sẽ thất bại trước khi đến các assertion.

Chọn theo mục tiêu:

| Nhu cầu | Cách dùng |
| --- | --- |
| Xác minh một điều kiện nghiệp vụ gọn, tái sử dụng ở nhiều test | Matcher có tên và `toString()` rõ ràng. |
| So sánh từng thuộc tính và xem thông báo sai lệch chi tiết | `ArgumentCaptor` + `assertEquals` / `assertAll`. |
| Chỉ cần so sánh object có `equals(...)` đúng theo giá trị | `verify(gateway).charge(expected)` có thể đủ, không cần matcher. |
| Chỉ cần kiểm tra kết quả trả về của service | Ưu tiên assertion đầu ra, không nhất thiết verify tương tác nội bộ. |

Đối với Java `record`, `equals` và `toString` mặc định đã so sánh/hiển thị các thành phần theo giá trị. Nếu hợp đồng thật sự yêu cầu **toàn bộ record giống hệt**, `verify(gateway).charge(expected)` có thể ngắn gọn và dễ chẩn đoán hơn cả matcher riêng.

## 8. Matcher cho phương thức nhiều tham số: tránh trộn literal

Trong Mockito, nếu một đối số của **cùng một lời gọi** dùng matcher thì tất cả đối số còn lại cũng phải dùng matcher, bao gồm `eq(...)` cho các giá trị cố định.

Giả sử một cổng khác có chữ ký:

~~~java
interface RegionalPaymentGateway {
    boolean charge(String region, ChargeCommand command);
}
~~~

Khi test có mock `regionalGateway`:

~~~java
verify(regionalGateway).charge(
    eq("HCM"),
    argThat(new ExpectedChargeMatcher(expected)));
~~~

Hai đối số đều dùng matcher: `eq("HCM")` và `argThat(...)`. Viết `charge("HCM", argThat(...))` sẽ gây `InvalidUseOfMatchersException` khi chạy test, vì đã trộn literal và matcher trong cùng lời gọi. Quy tắc tương tự cũng áp dụng cho `when(...)` và `doReturn(...).when(...)`.

Đừng gọi matcher ngoài ngữ cảnh stubbing hoặc verification, chẳng hạn để gán một giá trị thực cho biến: `argThat(...)` đăng ký điều kiện với Mockito, không sinh object nghiệp vụ phù hợp cho service sử dụng.

## 9. Những lỗi thường gặp khi viết matcher tùy chỉnh

| Lỗi | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Không override `toString()` | Thông báo `wanted` có thể chung chung. | Trả mô tả ngắn, gồm các thuộc tính quan trọng và giá trị kỳ vọng. |
| Truy cập `actual.field()` khi `actual == null` | `NullPointerException` trong matcher. | Kiểm tra `null` đầu tiên rồi mới truy cập thuộc tính. |
| Gọi `assertEquals(...)` bên trong `matches` | Test thất bại giữa quá trình matching, khó xem wanted/actual. | Trả `true`/`false` trong matcher; assertion ở test. |
| Matcher tự cập nhật `lastMismatch` hoặc dùng trạng thái dùng chung | Nội dung chẩn đoán có thể sai khi Mockito gọi matcher nhiều lần. | Giữ matcher bất biến; cần diff từng trường thì dùng captor + `assertAll`. |
| Matcher kiểm tra quá nhiều trường phụ | Refactor DTO hoặc đổi metadata làm test vỡ dù hợp đồng vẫn đúng. | Chỉ kiểm tra field thuộc yêu cầu hành vi. |
| Stub bằng matcher quá chặt từ bước Arrange | Lời gọi khác kỳ vọng nhận giá trị mặc định, khiến test fail trước verification. | Nếu test nhằm kiểm tra dữ liệu gửi đi, stub đủ để chạy qua nhánh rồi verify chặt. |
| Dùng matcher thay kiểm tra tích hợp | Test xanh dù giao thức/API thật sai. | Bổ sung contract test hoặc integration test cho adapter thật. |

`MockitoExtension` có thể giúp phát hiện stub thừa hoặc đối số stub không khớp ở một số tình huống strict stubbing, nhưng **không bảo đảm** matcher phản ánh đúng hợp đồng của hệ thống thật.

## 10. Bài luyện tập và tiêu chí hoàn thành

Thử các bước sau với `DescriptiveArgumentMatcherTest`:

1. Giữ test thành công như phần 4 và quan sát kết quả pass với `currency=VND`, `amountCents=259900`.
2. Tạm đổi kỳ vọng thành `currency=USD` như phần 5; đọc thông báo và tìm hai dòng thể hiện **wanted** và **actual**. Khôi phục lại `VND`.
3. Bỏ override `toString()` của matcher, chạy lại test cố ý sai và so sánh mức độ dễ đọc của thông báo. Sau đó khôi phục `toString()`.
4. Tạo test mới theo nhánh đơn không được phép thanh toán; xác nhận `verifyNoInteractions(payments)` vẫn đúng mà không cần matcher.
5. Thay `verify(...argThat(...))` bằng `ArgumentCaptor` và `assertAll`. Cố ý đặt sai `amountCents` trong assertion để quan sát JUnit chỉ ra trường nào khác.

Tự đánh giá bài test bằng ba câu hỏi: **(1)** Khi matcher thất bại, người đọc có thấy rõ điều kiện đang mong đợi không? **(2)** `matches` có thuần, an toàn với `null` và chỉ kiểm tra đúng hợp đồng không? **(3)** Có assertion hay verification nào kiểm tra chi tiết không cần thiết và dễ hỏng khi refactor không?

**Ghi nhớ:** một `ArgumentMatcher<T>` tốt không chỉ so sánh đúng; nó còn giúp người đọc hiểu **vì sao một lời gọi bị xem là không khớp**. Hãy viết `matches` trả boolean, override `toString()` mô tả kỳ vọng và dùng matcher trong `verify` khi điều kiện nghiệp vụ cần được xác minh. Với nhu cầu đối chiếu chi tiết từng trường, `ArgumentCaptor` kết hợp assertion có tên trường là lựa chọn bổ sung hiệu quả.
