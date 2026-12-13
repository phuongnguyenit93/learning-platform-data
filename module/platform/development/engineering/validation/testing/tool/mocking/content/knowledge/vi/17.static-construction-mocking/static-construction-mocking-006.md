# Tạo `MockedConstruction` để quan sát đối tượng được khởi tạo

> **Static và khởi tạo — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Mockito thường cô lập phụ thuộc bằng cách tạo mock rồi truyền vào constructor của SUT. Nhưng trong mã Java cũ, SUT có thể tự gọi `new LegacyClient(...)` và không cho test truyền mock vào. Mockito hỗ trợ **construction mocking** qua `mockConstruction(...)` và `MockedConstruction<T>`: trong một phạm vi xác định, những đối tượng được tạo bằng constructor của lớp được chỉ định sẽ là Mockito mock; test có thể cấu hình hành vi của từng mock và xem danh sách đối tượng đó bằng `constructed()`. Bài này hướng dẫn **quan sát đối tượng được khởi tạo** một cách có kiểm soát, không nhầm “constructor đã bị chặn” với “constructor thật đã được kiểm thử”, và biết khi nào nên chuyển sang dependency injection để test ít phụ thuộc vào chi tiết triển khai.

## 1. Vấn đề: SUT tự tạo phụ thuộc bằng `new`

Xét một dịch vụ xử lý thanh toán đã tồn tại lâu năm:

```java
class CheckoutService {
    private final PaymentPort payment;
    private final String taxEndpoint;

    CheckoutService(PaymentPort payment, String taxEndpoint) {
        this.payment = payment;
        this.taxEndpoint = taxEndpoint;
    }

    BigDecimal checkout(String region, BigDecimal subtotal) {
        LegacyTaxClient client = new LegacyTaxClient(taxEndpoint);
        BigDecimal rate = client.rateFor(region);

        BigDecimal total = subtotal.add(subtotal.multiply(rate));
        // Gửi lệnh thanh toán...
        return total;
    }
}
```

Trong kiến trúc này:

- **`CheckoutService` là SUT**: phép tính tổng tiền và chính sách thanh toán phải được chạy thật trong unit test.
- **`LegacyTaxClient` là phụ thuộc hạ tầng**: constructor hoặc `rateFor(...)` có thể mở kết nối, tải cấu hình hoặc gọi HTTP.
- **`PaymentPort` là cổng đã được tách**: có thể dùng Mockito mock và verify theo cách thông thường.
- Test **không có chỗ inject một `LegacyTaxClient`** vì SUT gọi `new` bên trong `checkout(...)`.

Dùng `@Mock LegacyTaxClient client` sẽ không tự thay đối tượng mà SUT tạo qua `new LegacyTaxClient(...)`. Mockito không tự tìm mọi biến trong chương trình và thay chúng bằng mock do test sở hữu.

Construction mocking tạo một **ranh giới chặn constructor có phạm vi** để test gọi SUT thật mà không sử dụng implementation thật của đối tượng được tạo. Sau khi SUT chạy, test có thể lấy các mock được tạo và kiểm tra tương tác với chúng.

## 2. API cốt lõi: `mockConstruction` và `constructed()`

Cách viết cơ bản:

```java
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.verify;

import org.mockito.MockedConstruction;

try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(LegacyTaxClient.class)) {

    // Đối tượng được new trong phạm vi này là Mockito mock.
    LegacyTaxClient client = new LegacyTaxClient("https://tax.example.test");

    // constructed() trả danh sách mock được tạo trong phạm vi.
    assertEquals(1, scope.constructed().size());

    LegacyTaxClient created = scope.constructed().get(0);
    assertSame(client, created);
    // Nếu test gọi method trên client, có thể verify(created)...
}
```

`assertEquals` và `assertSame` thuộc JUnit Jupiter. Ví dụ trên chỉ cho thấy **cơ chế API**, chưa phải một unit test nghiệp vụ: ta vừa tự gọi `new` rồi kiểm tra Mockito có tạo mock hay không. Một test có ý nghĩa hơn sẽ **gọi SUT thật**, để chính SUT tạo đối tượng, sau đó assert đầu ra và verify tương tác thông qua `scope.constructed()`.

### Phạm vi `try-with-resources` là điều quan trọng nhất

`MockedConstruction<T>` là tài nguyên có thể đóng (`AutoCloseable`). Dùng:

```java
try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(LegacyTaxClient.class)) {
    // Arrange, Act, Assert và Verify nằm trong scope.
}
// Kết thúc khối try: Mockito đóng phạm vi chặn constructor.
```

Trong khi scope còn mở, việc khởi tạo lớp đích **trên thread mà scope được kích hoạt** sẽ được Mockito điều khiển. Sau khi đóng scope, các lời gọi `new` tiếp theo không còn chịu ảnh hưởng của phạm vi đó.

**Không để scope mở xuyên suốt nhiều test.** Nếu quên `close()`, việc chặn constructor có thể làm hỏng test khác chạy trên cùng thread. `try-with-resources` đóng tài nguyên kể cả khi assertion hoặc lời gọi SUT ném exception, nên thường an toàn và dễ đọc hơn việc mở scope thủ công.

### Bản chất của đối tượng trong `constructed()`

Các phần tử trong `scope.constructed()` là **Mockito mock**, không phải những đối tượng thật đã chạy đầy đủ constructor nghiệp vụ. Bạn có thể:

- Stub hành vi bằng `when(created.someMethod()).thenReturn(...)`.
- Verify lời gọi bằng `verify(created).someMethod(...)`.
- Kiểm tra số lượng đối tượng bị chặn bằng `constructed().size()`.
- Duyệt các mock theo thứ tự chúng được tạo trong scope.

Nhưng bạn **không được kết luận** rằng constructor thật đã chạy, field đã được khởi tạo hay đối tượng đã thiết lập kết nối thật. Construction mocking chủ ý thay hành vi khởi tạo để cô lập phụ thuộc.

## 3. Cấu hình từng đối tượng ngay khi nó được tạo

Phiên bản `mockConstruction` có **mock initializer** nhận hai tham số:

```java
try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(
                     LegacyTaxClient.class,
                     (created, context) -> {
                         when(created.rateFor("VN"))
                                 .thenReturn(new BigDecimal("0.10"));
                     })) {

    // Khi SUT gọi new LegacyTaxClient(...), Mockito tạo mock
    // và chạy initializer ở trên cho mock vừa tạo.
}
```

- `created`: mock của `LegacyTaxClient` được tạo từ lần khởi tạo đang xử lý.
- `context`: metadata về lần gọi constructor, bao gồm đối số và constructor được chọn.
- `when(...).thenReturn(...)` trong initializer khai báo hành vi cho **mock vừa tạo**, không phải stub một object cũ do test tạo riêng.

Các API liên quan:

| API | Ý nghĩa | Dùng khi |
| --- | --- | --- |
| `Mockito.mockConstruction(Type.class)` | Chặn construction và tạo mock với phản hồi mặc định. | Muốn quan sát hoặc verify lời gọi trên object mới. |
| `Mockito.mockConstruction(Type.class, initializer)` | Tạo mock và cấu hình riêng mỗi lần constructor bị chặn. | Đối tượng SUT tạo cần trả dữ liệu hoặc ném lỗi có chủ đích. |
| `scope.constructed()` | Danh sách các mock được tạo trong scope. | Kiểm tra số lượng, chọn instance và verify. |
| `context.arguments()` | Danh sách đối số của constructor tại lần khởi tạo. | Kiểm tra URL, mã tenant, khóa cấu hình đã được truyền. |
| `context.constructor()` | Đối tượng phản xạ `Constructor<?>` được gọi. | Phân biệt overload constructor nếu cần. |
| `context.getCount()` | Số thứ tự construction trong phạm vi. | Phân biệt object thứ nhất/thứ hai trong kịch bản cụ thể. |
| `scope.close()` | Kết thúc phạm vi chặn constructor. | Bắt buộc khi mở scope thủ công; thường dùng try-with-resources. |

**Chú ý:** `context.arguments()` mô tả dữ liệu đã được truyền vào constructor; nó không có nghĩa constructor thật đã xử lý thành công những dữ liệu đó. Muốn kiểm tra validation, field initialization hoặc side effect của constructor thật, cần test riêng chạy constructor thật.

## 4. Ví dụ JUnit 5 + Mockito hoàn chỉnh: quan sát đối tượng SUT tạo

Ví dụ dưới đây dùng Java 17+ (vì `record`), JUnit Jupiter và Mockito hỗ trợ construction mocking. Các kiểu cần thiết nằm trong một lớp test để minh họa độc lập.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.MockedConstruction;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class LegacyCheckoutServiceTest {

    record PaymentCommand(String orderId, BigDecimal amount) { }

    interface PaymentPort {
        void charge(PaymentCommand command);
    }

    static class LegacyTaxClient {
        private final String endpoint;

        LegacyTaxClient(String endpoint) {
            // Constructor thật chỉ có thể chạy an toàn
            // khi test KHÔNG chặn construction.
            this.endpoint = Objects.requireNonNull(endpoint);
        }

        BigDecimal rateFor(String region) {
            // Trong code sản phẩm, đây có thể là HTTP request.
            throw new UnsupportedOperationException(
                    "External tax service is unavailable in unit tests");
        }

        String endpoint() {
            return endpoint;
        }
    }

    static final class CheckoutService {
        private final PaymentPort payment;
        private final String taxEndpoint;

        CheckoutService(PaymentPort payment, String taxEndpoint) {
            this.payment = payment;
            this.taxEndpoint = taxEndpoint;
        }

        BigDecimal checkout(
                String orderId, String region, BigDecimal subtotal) {

            // Validation chạy trước khi khởi tạo client.
            if (orderId == null || orderId.isBlank()
                    || region == null || region.isBlank()
                    || subtotal == null || subtotal.signum() < 0) {
                throw new IllegalArgumentException("invalid checkout");
            }

            // Ràng buộc legacy: SUT tự tạo client.
            LegacyTaxClient client = new LegacyTaxClient(taxEndpoint);

            BigDecimal rate = client.rateFor(region);
            BigDecimal total =
                    subtotal.add(subtotal.multiply(rate));

            payment.charge(new PaymentCommand(orderId, total));
            return total;
        }
    }

    @Mock PaymentPort payment;

    @Test
    void quan_sat_constructor_va_kiem_tra_tong_tien() {
        List<List<?>> constructorArguments = new ArrayList<>();

        try (MockedConstruction<LegacyTaxClient> scope =
                     mockConstruction(
                             LegacyTaxClient.class,
                             (client, context) -> {
                                 // Chụp lại dữ liệu truyền vào constructor.
                                 constructorArguments.add(
                                         new ArrayList<>(context.arguments()));

                                 // Phản hồi cho từng client được SUT tạo.
                                 when(client.rateFor("VN"))
                                         .thenReturn(new BigDecimal("0.10"));
                             })) {

            CheckoutService sut = new CheckoutService(
                    payment, "https://tax.example.test");

            BigDecimal actual = sut.checkout(
                    "ORD-51", "VN", new BigDecimal("100"));

            // Assert kết quả nghiệp vụ trước.
            assertEquals(new BigDecimal("110.00"), actual);

            // SUT phải tạo đúng một client và truyền endpoint đúng.
            assertEquals(1, scope.constructed().size());
            assertEquals(
                    List.of(List.of("https://tax.example.test")),
                    constructorArguments);

            // Đối tượng được tạo là mock mà ta có thể verify.
            LegacyTaxClient created = scope.constructed().get(0);
            verify(created).rateFor("VN");

            // Verify hiệu ứng qua cổng thanh toán được mock riêng.
            verify(payment).charge(new PaymentCommand(
                    "ORD-51", new BigDecimal("110.00")));
        }
    }

    @Test
    void loi_cua_client_khong_duoc_thanh_toan() {
        try (MockedConstruction<LegacyTaxClient> scope =
                     mockConstruction(
                             LegacyTaxClient.class,
                             (client, context) -> {
                                 when(client.rateFor("VN"))
                                         .thenThrow(new IllegalStateException(
                                                 "tax unavailable"));
                             })) {

            CheckoutService sut = new CheckoutService(
                    payment, "https://tax.example.test");

            IllegalStateException error = assertThrows(
                    IllegalStateException.class,
                    () -> sut.checkout(
                            "ORD-52", "VN", new BigDecimal("100")));

            assertEquals("tax unavailable", error.getMessage());
            assertEquals(1, scope.constructed().size());
            verify(scope.constructed().get(0)).rateFor("VN");

            // Không gửi lệnh charge sau khi lấy thuế thất bại.
            verifyNoInteractions(payment);
        }
    }

    @Test
    void du_lieu_sai_khong_duoc_khoi_tao_client() {
        try (MockedConstruction<LegacyTaxClient> scope =
                     mockConstruction(LegacyTaxClient.class)) {

            CheckoutService sut = new CheckoutService(
                    payment, "https://tax.example.test");

            IllegalArgumentException error = assertThrows(
                    IllegalArgumentException.class,
                    () -> sut.checkout(
                            "ORD-53", "VN", new BigDecimal("-1")));

            assertEquals("invalid checkout", error.getMessage());

            // Validation phải xảy ra trước lệnh new.
            assertTrue(scope.constructed().isEmpty());
            verifyNoInteractions(payment);
        }
    }
}
```

### Từng test bảo vệ điều gì?

| Kịch bản | Assertion trên SUT | Quan sát construction | Kiểm tra tương tác |
| --- | --- | --- | --- |
| Thuế 10%, thanh toán thành công | Tổng tiền `110.00` từ cơ sở `100`. | Một client được tạo với URL đúng. | `rateFor("VN")` và `PaymentPort.charge(...)` đúng dữ liệu. |
| Tra thuế thất bại | SUT ném `IllegalStateException`. | Một client vẫn đã được tạo. | Không được thu tiền sau lỗi. |
| Dữ liệu đầu vào sai | SUT ném lỗi validation. | Danh sách `constructed()` rỗng. | Không tương tác với cổng thanh toán. |

Trong test thành công, test dùng **mock initializer** để stub `rateFor("VN")` trên chính object mà SUT vừa tạo. Không phải tạo thêm một `@Mock LegacyTaxClient` độc lập rồi hy vọng SUT sẽ sử dụng nó.

Test cũng quan sát được **tham số constructor** mà không phải dựa vào field `endpoint` trong mock. Đây là lựa chọn có ý nghĩa: constructor thật của `LegacyTaxClient` đã bị thay thế, nên không thể mặc định rằng field `endpoint` được thiết lập bằng giá trị truyền vào.

### Vì sao test đặt assertion bên trong khối `try`?

Vì cả hành vi SUT và các đối tượng construction-mocked đều thuộc cùng phạm vi. Đặt **Arrange → Act → Assert → Verify** trong scope làm ranh giới rõ ràng, tránh gọi `new` ngoài ý muốn trước hoặc sau thời điểm chặn constructor. Khi ra khỏi scope, việc chặn construction kết thúc.

## 5. Quan sát đối số và constructor overload bằng `Context`

`MockedConstruction.Context` mô tả **lần khởi tạo cụ thể**, giúp kiểm tra đường đi mà SUT đã chọn.

### 5.1. `arguments()` — tham số thực tế lúc gọi `new`

Ví dụ:

```java
List<List<?>> calls = new ArrayList<>();

try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(LegacyTaxClient.class,
                     (client, context) -> {
                         calls.add(new ArrayList<>(context.arguments()));
                     })) {

    CheckoutService sut = new CheckoutService(
            payment, "https://tax.example.test");

    // Để SUT tạo client, cần gọi đúng hành vi; nếu cần
    // xử lý rateFor thì phải stub thêm phản hồi tương ứng.
}
```

Đoạn này chỉ minh họa việc thu đối số và cần các biến/kiểu ứng dụng từ ví dụ mục 4; nó chưa phải một test hoàn chỉnh vì chưa gọi `sut.checkout(...)`. Trong thực hành, hãy cấu hình phản hồi như ở ví dụ chính, gọi SUT rồi assert `calls`. Dùng `new ArrayList<>(context.arguments())` sẽ giữ được cả trường hợp tham số `null`; `List.copyOf(...)` không cho phép phần tử `null`.

**Không cần verify mọi tham số khởi tạo.** Chỉ kiểm tra endpoint, vùng, tenant hoặc cấu hình khi chúng là một phần hành vi cần bảo vệ. Nếu đổi từ một constructor sang factory mà dữ liệu thanh toán vẫn đúng, test quá chặt về constructor có thể gãy vô ích.

### 5.2. `constructor()` — nhận biết overload

Nếu lớp đích có nhiều constructor:

```java
class LegacyTaxClient {
    LegacyTaxClient(String endpoint) { /* ... */ }
    LegacyTaxClient(String endpoint, int timeoutMillis) { /* ... */ }
}
```

có thể đọc metadata phản xạ của lần khởi tạo:

```java
mockConstruction(LegacyTaxClient.class, (client, context) -> {
    int parameterCount = context.constructor().getParameterCount();
    List<?> args = context.arguments();

    // Kiểm tra overload 1 hay 2 tham số nếu hợp đồng cần thiết.
});
```

Đây là minh họa cơ chế; trong code thật, `mockConstruction` trả `MockedConstruction` phải được **giữ và đóng** bằng `try-with-resources`. `context.constructor()` phản ánh constructor được chọn, không thực thi lại constructor thật.

### 5.3. `getCount()` — phân biệt lần khởi tạo thứ nhất, thứ hai

Trong initializer, `context.getCount()` cho biết số thứ tự lần tạo được Mockito ghi nhận trong phạm vi. Có thể cấu hình từng instance bằng dữ liệu khác nhau:

```java
try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(
                     LegacyTaxClient.class,
                     (client, context) -> {
                         BigDecimal rate = context.getCount() == 1
                                 ? new BigDecimal("0.05")
                                 : new BigDecimal("0.10");

                         when(client.rateFor("VN")).thenReturn(rate);
                     })) {

    // Nếu code SUT khởi tạo hai client trong scope,
    // client thứ nhất có rate 0.05, client thứ hai 0.10.
    // scope.constructed() chứa chúng theo thứ tự tạo.
}
```

**Cảnh báo:** một test mà phản hồi phụ thuộc cứng vào “client thứ nhất” hay “client thứ hai” sẽ dễ vỡ nếu SUT thay thứ tự xây dựng object hợp lệ. Chỉ dùng cách này khi **thứ tự creation** là phần thật của giao thức hoặc kịch bản test. Nếu dữ liệu có thể xác định từ tham số constructor, cấu hình theo `context.arguments()` thường bền hơn.

## 6. `constructed()`: xác nhận số lượng và kiểm chứng đúng instance

Điểm nổi bật của `MockedConstruction` là danh sách:

```java
List<LegacyTaxClient> created = scope.constructed();
```

Nó chứa các **Mockito mock** được tạo bằng những lần khởi tạo thuộc phạm vi đang theo dõi. Dựa vào danh sách này, test có thể hỏi:

- **Không có instance nào?** Có thể SUT đã chặn trước khi truy cập phụ thuộc, như trong nhánh validation.
- **Có đúng một instance?** Hữu ích khi mỗi thao tác chỉ được tạo một client theo hợp đồng.
- **Có nhiều instance?** Có thể duyệt và kiểm tra mỗi instance được dùng thế nào.
- **Lời gọi nào đã được gửi đến object thứ n?** Dùng `verify(created.get(n))`, không verify một object khác do test tự tạo.

Ví dụ cơ chế với hai đối tượng (không thay cho unit test SUT):

```java
try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(LegacyTaxClient.class)) {

    LegacyTaxClient first = new LegacyTaxClient("endpoint-A");
    LegacyTaxClient second = new LegacyTaxClient("endpoint-B");

    assertEquals(2, scope.constructed().size());
    assertSame(first, scope.constructed().get(0));
    assertSame(second, scope.constructed().get(1));
}
```

Đây là bài minh họa để hiểu `constructed()`; **đừng dừng ở việc test Mockito có tạo mock đúng hay không**. Trong unit test hữu ích, những constructor call phải bắt nguồn từ **SUT thật**, còn test kiểm tra kết quả nghiệp vụ và tương tác cần thiết.

### Đừng verify bằng một object mới khác

```java
// Không đúng mục tiêu: tạo thêm một object trong scope
// chỉ để verify, vì đây là một instance mock KHÁC.
//
// LegacyTaxClient other = new LegacyTaxClient("endpoint-A");
// verify(other).rateFor("VN"); // Không phải client SUT đã dùng.
```

Thay vào đó:

```java
LegacyTaxClient created = scope.constructed().get(0);
verify(created).rateFor("VN");
```

Nếu nhiều client có cùng type nhưng khác constructor arguments, kết hợp `context.arguments()` và `constructed()` sẽ giúp đối chiếu từng instance mà không phụ thuộc vào object ở ngoài scope.

## 7. Mock constructor không có nghĩa constructor thật đã chạy

Cần hiểu hai cơ chế khác nhau:

1. **Chặn lời gọi xây dựng object**: Mockito trả về mock của lớp đích.
2. **Thực thi constructor thật**: logic Java bên trong constructor khởi tạo field, validate tham số và có thể thực hiện I/O.

Construction mocking phục vụ chủ yếu mục tiêu **thứ nhất**. Nó không chứng minh mục tiêu thứ hai.

Ví dụ constructor thật:

```java
class LegacyTaxClient {
    private final String endpoint;

    LegacyTaxClient(String endpoint) {
        this.endpoint = Objects.requireNonNull(endpoint);
        // Có thể còn mở socket hoặc đăng ký tài nguyên.
    }

    String endpoint() {
        return endpoint;
    }
}
```

Khi `new LegacyTaxClient(...)` được chặn:

- `context.arguments()` có thể cho biết chuỗi endpoint đã được truyền.
- `scope.constructed().get(0)` là Mockito mock.
- Gọi `created.endpoint()` khi chưa stub thường trả giá trị mặc định của mock (ví dụ `null`), **không phải chứng cứ field đã được gán**.
- Test sẽ **không tự phát hiện lỗi** nếu constructor thật quên `requireNonNull` hoặc khởi tạo sai resource.

Muốn kiểm thử logic constructor thật, hãy chạy constructor thật ở test riêng ngoài scope (hoặc với thiết kế không có I/O), hay integration test với phụ thuộc hạ tầng thích hợp. Đừng dùng một unit test đã chặn constructor để kết luận về hiệu ứng của constructor thật.

### Mocked object trả default answer nếu chưa stub

`MockedConstruction` tạo Mockito mock, nên method không được stub có thể trả:

| Kiểu trả về | Phản hồi mặc định thường gặp |
| --- | --- |
| `int`, `long` và primitive số | `0` hoặc zero tương ứng |
| `boolean` | `false` |
| `String` hoặc nhiều kiểu tham chiếu | `null` |
| Collection/`Optional` tùy kiểu và answer mặc định | Giá trị rỗng theo chính sách Mockito |

Không dựa vào những giá trị mặc định ấy như bằng chứng rằng client thật đã hoạt động đúng. Trong ví dụ, nếu quên stub `rateFor("VN")` thì `BigDecimal rate` có thể `null` và SUT ném `NullPointerException` khi nhân. Đây là lỗi **Arrange của test**, không chứng minh nghiệp vụ tính thuế sai.

## 8. So sánh `MockedConstruction` với `MockedStatic`, spy và mock thường

| Công cụ | Chặn/kiểm soát điều gì? | Dấu hiệu nên dùng |
| --- | --- | --- |
| `@Mock LegacyTaxClient` / `mock(LegacyTaxClient.class)` | **Object mock do test tạo và sở hữu**; chỉ được SUT dùng nếu truyền đúng reference. | SUT đã nhận dependency bằng DI. |
| `spy(realObject)` | Một object cụ thể, chạy method thật trừ những method được stub; phải quản lý side effect. | Legacy cần chạy phần logic thật và chặn một method cụ thể. |
| `mockStatic(LegacyUtils.class)` + `MockedStatic` | Lời gọi phương thức **static** của lớp trong phạm vi. | Legacy gọi static helper chưa tách được. |
| `mockConstruction(LegacyClient.class)` + `MockedConstruction` | Những lần khởi tạo bằng constructor `LegacyClient` trong phạm vi. | SUT tự `new` một dependency không thể inject. |
| Fake có implementation đơn giản | Cung cấp trạng thái/hành vi thật giản lược qua interface. | Repository/state cần quan sát sau thao tác. |

Construction mocking **không tự chặn static method**: `LegacyClient.staticMethod()` là một cơ chế khác. Ngược lại, `MockedStatic` không có `constructed()` để quan sát các instance được tạo bởi `new`.

Nếu constructor của SUT gọi tiếp một factory tĩnh hoặc tạo ra đối tượng khác qua một lớp trung gian, hãy kiểm tra đúng **class nào thực sự được khởi tạo**. Đừng đoán rằng chỉ cần mock constructor của một lớp là mọi hiệu ứng gián tiếp khác đều bị chặn.

### Vì sao `@Mock` chưa đủ?

```java
@Mock LegacyTaxClient taxClient;

@Test
void example() {
    CheckoutService sut = new CheckoutService(payment, "endpoint");

    // SUT vẫn gọi new LegacyTaxClient("endpoint") trong checkout.
    // taxClient ở trên không tự động thay instance được new.
}
```

`MockitoExtension` quản lý các mock được khai báo, nhưng nó **không tự động intercept `new`**. Construction mocking phải được kích hoạt có chủ đích bằng `mockConstruction(...)`, hoặc tốt hơn, thiết kế SUT để nhận client/factory qua constructor.

## 9. Thread và tác vụ bất đồng bộ: phạm vi không phủ toàn bộ chương trình

Một giới hạn đặc biệt quan trọng: construction mocking của Mockito được thiết kế với phạm vi **theo thread**, không phải công tắc toàn cục cho mọi thread/JVM.

```java
try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(LegacyTaxClient.class)) {

    // Đường đi trực tiếp trên thread của test thuộc scope.

    // Nhưng nếu SUT tạo client trong executor/thread khác,
    // đừng giả định new ở thread đó cũng bị intercept.
}
```

Ví dụ:

```java
CompletableFuture<BigDecimal> future =
        CompletableFuture.supplyAsync(() -> {
            LegacyTaxClient client = new LegacyTaxClient("endpoint");
            return client.rateFor("VN");
        });
```

Trong tình huống này, việc tạo `LegacyTaxClient` xảy ra ở thread của executor, không phải thread mở scope. Vì vậy `scope.constructed()` ở thread test **không phải cách đáng tin để theo dõi object được tạo từ thread khác**. Cách phù hợp hơn là inject một `TaxClientFactory` hoặc một executor có thể điều khiển, rồi kiểm thử SUT qua abstraction đó.

Nếu cần chờ kết quả asynchronous, dùng `future.join()` hay cơ chế hoàn tất xác định theo hợp đồng. Việc thêm `Thread.sleep(...)` để “đợi object xuất hiện” không sửa được giới hạn thread-local và có thể tạo test chập chờn.

### Scope chỉ nên sống trong một test

Đừng giữ `MockedConstruction` ở field static chia sẻ giữa nhiều JUnit test. Đừng mở scope ở `@BeforeAll` rồi đóng ở `@AfterAll` nếu không có nhu cầu cực kỳ đặc biệt và kiểm soát được các tác động. Mẫu an toàn nhất:

```java
@Test
void scenario() {
    try (MockedConstruction<LegacyTaxClient> scope =
                 mockConstruction(LegacyTaxClient.class)) {
        // Gọi SUT.
        // Assert và Verify.
    }
}
```

Giữ scope hẹp làm tăng độ độc lập và tránh nhiễm lẫn giữa các test chạy lặp hoặc chạy song song.

## 10. Mock maker, Java runtime và cấu hình dự án

Construction mocking cần cơ chế **instrumentation** hỗ trợ inline mocking. Đây là khả năng phụ thuộc phiên bản Mockito, mock maker và môi trường JVM.

- Với **Mockito 5** trong những môi trường JVM được hỗ trợ, inline mock maker được chọn theo mặc định; tuy vậy một dự án có thể cấu hình mock maker khác, hoặc runtime không cho phép cơ chế instrumentation cần thiết.
- Với các thế hệ Mockito cũ, dự án có thể cần bật inline mock maker hoặc dependency tương ứng. Không nên sao chép máy móc hướng dẫn của một phiên bản vào dự án khác.
- Một số môi trường Java mới hoặc môi trường hạn chế attach agent có thể yêu cầu cấu hình Java agent theo tài liệu của Mockito/Byte Buddy tương ứng. Thông báo liên quan agent/attach là **vấn đề môi trường**, không nhất thiết là lỗi logic test.
- Không phải mọi lớp JVM, thư viện lõi hoặc loại đối tượng đều phù hợp để chặn construction. Tránh construction-mock những class nền tảng như `String`, lớp class-loader hoặc các component đặc biệt.

Ví dụ kiểm tra dependency với công cụ build của dự án (chỉ để tham khảo, **không phải lệnh cần chạy cho bài này**):

```text
JUnit Jupiter
Mockito core phiên bản tương thích
Mockito JUnit Jupiter extension nếu dùng @ExtendWith(MockitoExtension.class)
Java/JVM hỗ trợ mock maker cần thiết
```

Nếu gặp thông báo `MockMaker does not support construction mocks` hoặc lỗi khởi tạo inline mock maker, hãy kiểm tra phiên bản và cấu hình của Mockito/JVM trước. Đừng sửa test bằng cách thêm `lenient()` hoặc thay matcher; những thay đổi đó không giải quyết nguyên nhân về instrumentation.

## 11. Tương tác với matcher, `Answer` và `ArgumentCaptor`

Construction mocking chỉ giúp **lấy và cấu hình đúng mock được tạo**; sau đó vẫn dùng các công cụ Mockito thông thường.

### Matcher trong initializer

```java
try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(LegacyTaxClient.class,
                     (client, context) -> {
                         when(client.rateFor(anyString()))
                                 .thenReturn(new BigDecimal("0.10"));
                     })) {
    // SUT có thể gọi rateFor với region dạng String không null.
}
```

Ví dụ cần static import `org.mockito.ArgumentMatchers.anyString`. `anyString()` không khớp `null` trong Mockito hiện đại. Nếu region phải hợp lệ, nên để **SUT validate region** chứ không stub quá rộng rồi kết luận input bất kỳ đều hợp lệ.

Khi một method có nhiều tham số, nếu một tham số dùng matcher thì các tham số còn lại trong **cùng lời gọi Mockito** cũng phải dùng matcher:

```java
when(client.rateFor(eq("VN"), anyString()))
        .thenReturn(new BigDecimal("0.10"));
```

Đây là biến thể API giả định `rateFor(String region, String currency)`, khác với chữ ký một tham số của ví dụ mục 4. Nó minh họa quy tắc phối hợp `eq` và `anyString`, không phải code có thể thay trực tiếp vào main example.

### `ArgumentCaptor` cho request gửi ra khỏi SUT

Vì `PaymentPort` đã là interface inject, dùng captor trên **mock thông thường**:

```java
ArgumentCaptor<PaymentCommand> captor =
        ArgumentCaptor.forClass(PaymentCommand.class);

verify(payment).charge(captor.capture());

PaymentCommand actual = captor.getValue();
assertEquals("ORD-51", actual.orderId());
assertEquals(new BigDecimal("110.00"), actual.amount());
```

Đây là lựa chọn thay thế `verify(payment).charge(new PaymentCommand(...))` của ví dụ. Nếu record có `equals` theo giá trị phù hợp và chỉ cần kiểm tra hai field, verify bằng expected object trực tiếp có thể ngắn hơn.

### `Answer` khi phản hồi cần tùy theo tham số constructor

Giả sử endpoint là một phần điều kiện của phản hồi được giả lập:

```java
try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(LegacyTaxClient.class,
                     (client, context) -> {
                         String endpoint =
                                 (String) context.arguments().get(0);

                         when(client.rateFor("VN"))
                                 .thenAnswer(invocation ->
                                         endpoint.endsWith("/sandbox")
                                         ? new BigDecimal("0.05")
                                         : new BigDecimal("0.10"));
                     })) {
    // Test gọi SUT thật.
}
```

Cách này có thể hợp lý khi cần mô phỏng một quy tắc hạ tầng đơn giản. Nhưng nếu initializer bắt đầu chứa nhiều `Map`, bộ đếm, kết nối và state machine, hãy cân nhắc tạo **fake** hoặc tách factory để tránh tự xây cả một service giả phức tạp bên trong callback.

## 12. Sai lầm phổ biến khi dùng `MockedConstruction`

### 12.1. Mở scope **sau** khi SUT đã tạo client

```java
// Không hiệu quả nếu constructor đã chạy trong dòng này:
// CheckoutService sut = new CheckoutService(...);

// Mở scope sau thời điểm new mà mình muốn intercept thì quá muộn.
try (MockedConstruction<LegacyTaxClient> scope =
             mockConstruction(LegacyTaxClient.class)) {
    // ...
}
```

Trong ví dụ chính, `CheckoutService` chỉ tạo client khi gọi `checkout`, nên chỉ cần mở scope trước khi gọi `checkout`. Nếu class khác tạo client trong constructor của SUT, phải mở scope **trước khi xây dựng SUT**.

### 12.2. Quên đóng scope

```java
// Không nên để rò scope:
// MockedConstruction<LegacyTaxClient> scope =
//         mockConstruction(LegacyTaxClient.class);
// ... quên scope.close()
```

Một lần chạy test khác trên cùng thread có thể bị ảnh hưởng. Dùng `try-with-resources` để đóng trong mọi tình huống.

### 12.3. Tạo mock thường rồi tưởng nó thay `new`

```java
LegacyTaxClient separate = mock(LegacyTaxClient.class);
when(separate.rateFor("VN")).thenReturn(new BigDecimal("0.10"));

// SUT gọi new LegacyTaxClient(...) sẽ không tự chọn separate.
```

Nếu muốn thay object được khởi tạo, dùng `mockConstruction` hoặc **refactor SUT để inject dependency**.

### 12.4. Verify constructor bằng `verify(created)` như verify method

Constructor không phải một method có thể gọi `verify(created).<init>(...)` trong Java. Để quan sát việc khởi tạo:

- Dùng `scope.constructed().size()` để biết số mock được tạo.
- Dùng `context.arguments()` để biết các tham số đã truyền vào.
- Dùng `context.constructor()` nếu thật sự cần phân biệt overload.
- Dùng `verify(created).rateFor(...)` để kiểm chứng **method được gọi trên object sau construction**.

### 12.5. Giả định field hoặc constructor side effect đã có

`scope.constructed().get(0).endpoint()` có thể trả `null` vì đó là mock. Đừng kiểm tra field nội bộ rồi coi đó là kết quả constructor thật. Nếu mục tiêu là kiểm tra URL được truyền, dùng `context.arguments()`.

### 12.6. Dùng construction mocking để chứng minh behavior của lớp được mock

Khi lớp `LegacyTaxClient` đã bị mock, phương thức `rateFor` thật **không chạy**. Test `CheckoutService` có thể kiểm tra **phép tính và điều phối của CheckoutService**, không chứng minh `LegacyTaxClient` gọi HTTP đúng hoặc parse phản hồi thuế đúng.

Cần test riêng cho adapter/client thật ở tầng integration hoặc contract phù hợp.

### 12.7. Kiểm tra quá chặt số lần `new`

Nếu hợp đồng chỉ là “thu tiền đúng số tiền”, việc assert `constructed().size() == 1` có thể khiến test gãy khi SUT chuyển sang cache client hoặc dùng factory, dù kết quả nghiệp vụ không đổi.

Chỉ khóa số lần tạo instance khi:

- Mỗi request bắt buộc phải tạo resource mới; hoặc
- Tạo thêm resource gây tác dụng phụ/chi phí quan trọng; hoặc
- Đó là characterization test tạm thời nhằm bảo vệ hành vi legacy trước refactor.

Nếu không, có thể chỉ lấy instance liên quan và verify dữ liệu cần thiết, hoặc chuyển sang kiểm tra cổng trừu tượng sau khi refactor.

### 12.8. Cố quan sát construction ở thread khác

Construction mocking không phải cơ chế theo dõi mọi `new` trên mọi thread. Nếu SUT chạy asynchronous, dùng factory mock inject hoặc executor có thể điều khiển để kiểm thử luồng ấy.

## 13. Refactor: chuyển từ `new` ẩn sang factory/injection

Construction mocking rất hữu ích khi bạn **chưa được phép sửa mã nguồn cũ**. Tuy nhiên, phụ thuộc vào `new LegacyTaxClient(...)` là coupling với chi tiết triển khai. Đường dài hạn là tạo một điểm thay thế rõ ràng.

### Phương án A: inject client trực tiếp

Nếu một `LegacyTaxClient` có thể dùng lại an toàn:

```java
final class CheckoutService {
    private final TaxClient tax;
    private final PaymentPort payment;

    CheckoutService(TaxClient tax, PaymentPort payment) {
        this.tax = tax;
        this.payment = payment;
    }

    BigDecimal checkout(
            String region, BigDecimal subtotal) {

        BigDecimal rate = tax.rateFor(region);
        BigDecimal total =
                subtotal.add(subtotal.multiply(rate));
        // PaymentCommand và validation giống hợp đồng đã chọn.
        return total;
    }
}
```

`TaxClient` là interface mới có `BigDecimal rateFor(String region)`; phần ví dụ trên rút gọn validation và charge để nhấn mạnh dependency injection, không phải bản thay thế đầy đủ của ví dụ mục 4.

Test dùng:

```java
TaxClient tax = mock(TaxClient.class);
PaymentPort payment = mock(PaymentPort.class);
CheckoutService sut = new CheckoutService(tax, payment);

when(tax.rateFor("VN"))
        .thenReturn(new BigDecimal("0.10"));

// Gọi SUT và assert đầu ra; không cần MockedConstruction.
```

### Phương án B: inject factory khi mỗi thao tác cần một client mới

Nếu hệ thống thật bắt buộc tạo client theo endpoint/tenant của từng giao dịch, không cần phải inject một client singleton. Tách **factory**:

```java
interface TaxClientFactory {
    TaxClient create(String endpoint);
}

interface TaxClient {
    BigDecimal rateFor(String region);
}
```

SUT:

```java
final class CheckoutService {
    private final TaxClientFactory factory;
    private final PaymentPort payment;
    private final String endpoint;

    CheckoutService(TaxClientFactory factory,
                    PaymentPort payment, String endpoint) {
        this.factory = factory;
        this.payment = payment;
        this.endpoint = endpoint;
    }

    BigDecimal checkout(String orderId,
                        String region, BigDecimal subtotal) {
        TaxClient client = factory.create(endpoint);
        BigDecimal rate = client.rateFor(region);
        BigDecimal total =
                subtotal.add(subtotal.multiply(rate));
        payment.charge(new PaymentCommand(orderId, total));
        return total;
    }
}
```

Đoạn `CheckoutService` này minh họa hướng thiết kế factory; `PaymentCommand` được hiểu như record ở mục 4. Khi áp dụng vào sản phẩm, cần giữ/đưa lại validation của phiên bản cũ ở vị trí thích hợp. Factory thật có thể dùng `new LegacyTaxClient(endpoint)` bên ngoài SUT.

Test:

```java
TaxClientFactory factory = mock(TaxClientFactory.class);
TaxClient client = mock(TaxClient.class);
PaymentPort payment = mock(PaymentPort.class);

when(factory.create("https://tax.example.test"))
        .thenReturn(client);
when(client.rateFor("VN"))
        .thenReturn(new BigDecimal("0.10"));

CheckoutService sut = new CheckoutService(
        factory, payment, "https://tax.example.test");

BigDecimal total = sut.checkout(
        "ORD-61", "VN", new BigDecimal("100"));

assertEquals(new BigDecimal("110.00"), total);
verify(factory).create("https://tax.example.test");
verify(client).rateFor("VN");
verify(payment).charge(
        new PaymentCommand("ORD-61", new BigDecimal("110.00")));
```

Ở đây **không cần chặn constructor**. Test kiểm tra hợp đồng factory và tương tác quan trọng, thay vì phụ thuộc vào chi tiết `new` của implementation. Nếu việc gọi factory không thuộc yêu cầu cần khóa chặt, có thể giảm bớt verification và tập trung assertion đầu ra cùng tác dụng phụ.

### Lộ trình cải tạo hệ thống cũ

1. Viết characterization test cần thiết với `MockedConstruction` để giữ hành vi hiện tại của SUT.
2. Nhận diện class nào đang bị tự tạo và mục đích của nó: kết nối, thời gian, dữ liệu, session hay client HTTP.
3. Tạo interface nhỏ cho hành vi mà SUT thật sự cần.
4. Nếu phải tạo nhiều client, tạo factory/adapter chịu trách nhiệm xây dựng object.
5. Chuyển SUT sang constructor injection; giữ logic tính toán và validation trong SUT.
6. Thay construction mocking bằng mock/fake thông thường cho dependency/factory.
7. Kiểm thử client/adapter thật ở tầng thích hợp để tránh bỏ sót hành vi bị mock.
8. Xóa dần test phụ thuộc số lần `new` nếu số lần đó không còn là hợp đồng nghiệp vụ.

## 14. Quyết định khi nào nên dùng `MockedConstruction`

| Tình huống | Quyết định đề xuất |
| --- | --- |
| SUT gọi `new LegacyClient(...)` và chưa thể sửa mã nguồn cũ. | `MockedConstruction` là giải pháp chuyển tiếp hợp lý. |
| SUT đã nhận `TaxClient` qua constructor. | Dùng `@Mock` / `mock(...)`; không cần chặn `new`. |
| Cần kiểm tra đối số được truyền vào constructor legacy. | `context.arguments()` trong mock initializer. |
| Cần kiểm tra SUT tạo bao nhiêu instance. | `scope.constructed().size()` nếu số lượng thuộc hợp đồng. |
| Cần verify method SUT gọi trên client vừa tạo. | `verify(scope.constructed().get(index))`. |
| Cần kiểm thử chính constructor của `LegacyClient`. | Không chặn construction; chạy constructor thật trong test thích hợp. |
| SUT tạo client trên worker thread khác. | Ưu tiên factory/DI; scope test thread không đủ. |
| Nhiều test phải mock constructor của cùng class. | Cân nhắc trích xuất interface/factory để giảm coupling. |
| Muốn chặn static method, không phải `new`. | Xem `MockedStatic` hoặc adapter, không dùng `MockedConstruction`. |
| Phụ thuộc có trạng thái đọc/ghi đơn giản. | Cân nhắc fake trong bộ nhớ qua interface. |

**Hướng mặc định:** tạo SUT thật, inject mock/stub/fake vào các cổng có thể kiểm soát, assert hành vi quan sát được trước, sau đó verify những tương tác cần thiết. Chỉ dùng construction mocking khi bị ràng buộc bởi kiến trúc hiện tại.

## 15. Checklist thực hành

1. **Xác định đúng class bị `new`** trong đường đi của SUT và bảo đảm class đó thuộc phạm vi test.
2. **Kiểm tra khả năng của Mockito/JVM**: phiên bản, mock maker, instrumentation, và những giới hạn của lớp đích.
3. **Mở scope trước khi SUT tạo object**; dùng `try-with-resources`.
4. **Dùng mock initializer để stub phản hồi cần thiết** trên từng mock mới tạo.
5. **Ghi nhận tham số constructor bằng `context.arguments()`** nếu nó có ý nghĩa nghiệp vụ.
6. **Gọi API công khai của SUT thật**, không tự `new` đối tượng chỉ để chứng minh Mockito chạy.
7. **Assert đầu ra, trạng thái hoặc exception** để chứng minh logic thật của SUT.
8. **Kiểm tra `scope.constructed()`** để lấy đúng mock SUT đã tạo.
9. **Dùng `verify(created)`** cho method quan trọng và `verify(payment)` cho hiệu ứng ngoài biên.
10. **Đừng giả định constructor thật đã chạy** hoặc field của mock đã được gán.
11. **Không dùng scope để theo dõi thread khác**, không dùng test chung một scope mutable.
12. **Không khóa mọi lần `new` nếu không cần**; nghĩ đến refactor sang factory/DI.
13. **Đóng scope đúng thời điểm**, không rò construction mocking giữa test.
14. **Tách test client/adapter thật** khi cần kiểm chứng I/O, HTTP, config, retry hoặc initialization.

## 16. Tự kiểm tra

**1. SUT gọi `new LegacyTaxClient(...)`. Test chỉ khai báo `@Mock LegacyTaxClient client`. SUT có tự dùng mock đó không?**  
Không. `@Mock` tạo instance cho test, nhưng không tự thay những object SUT tạo bằng `new`. Cần inject đúng instance hoặc mở `MockedConstruction` đúng phạm vi.

**2. `scope.constructed()` chứa gì?**  
Danh sách Mockito mock tương ứng với những lần khởi tạo lớp đích bị chặn trong scope. Test có thể lấy chúng để stub/verify, nhưng đó không phải object thật đã chạy constructor nghiệp vụ.

**3. Làm sao xác nhận endpoint `"https://tax.example.test"` được SUT truyền khi tạo client?**  
Dùng `context.arguments()` trong mock initializer để thu và assert đối số constructor. Không trông chờ đọc field `endpoint` trên mock như object thật.

**4. `MockedConstruction.Context.getCount()` có tác dụng gì?**  
Cho biết số thứ tự lần construction trong phạm vi, có thể dùng để phân biệt các instance. Tránh phụ thuộc số thứ tự nếu thay đổi thứ tự tạo object không làm thay đổi hợp đồng.

**5. Gọi `verify(new LegacyTaxClient(...)).rateFor("VN")` có kiểm tra đúng client SUT tạo không?**  
Không. `new` tạo một instance khác. Lấy instance cần kiểm tra từ `scope.constructed()` rồi `verify` trên chính nó.

**6. Có thể để scope mở tới cuối suite rồi dùng chung không?**  
Không nên. Scope có thể ảnh hưởng các test dùng chung thread và dễ rò trạng thái. Dùng `try-with-resources` trong từng test.

**7. Construction mocking có chứng minh constructor thật mở kết nối đúng không?**  
Không. Constructor bị chặn, nên phần logic thật của nó không được kiểm chứng. Cần test riêng cho constructor/client thật.

**8. Nếu client được tạo trong `CompletableFuture.supplyAsync(...)` ở thread khác, `scope.constructed()` của test có chắc thấy nó không?**  
Không. Scope construction mocking có tính thread-local; giải pháp bền hơn là inject factory hoặc làm rõ seam cho thao tác async.

**9. SUT có thể nhận `TaxClientFactory` từ constructor. Có nên tiếp tục dùng `mockConstruction` để kiểm tra số lần `new` không?**  
Thông thường không. Stub/verify factory qua interface và assert kết quả SUT sẽ bền hơn. Chỉ kiểm tra số lần xây dựng object nếu đó là hợp đồng quan trọng.

**10. `MockedStatic` và `MockedConstruction` có thay cho nhau được không?**  
Không. `MockedStatic` kiểm soát lời gọi phương thức static; `MockedConstruction` kiểm soát việc tạo instance bằng constructor.

**11. Nếu quên stub `rateFor` trên mock mới được tạo thì điều gì có thể xảy ra?**  
Phương thức có thể trả default answer của Mockito, ví dụ `null` cho `BigDecimal`. SUT có thể ném lỗi khi tính toán; đó thường là vấn đề setup của test.

**12. Khi nào `constructed().size() == 1` có thể khiến test giòn?**  
Khi việc tạo đúng một client chỉ là chi tiết triển khai. Thay bằng cache, factory hoặc tái sử dụng client có thể không làm sai nghiệp vụ nhưng khiến assertion số lượng thất bại.

**Kết luận:** `MockedConstruction<T>` là công cụ **chặn và quan sát các instance được tạo bằng constructor** trong một phạm vi có kiểm soát. Dùng `mockConstruction(...)` để tạo scope, `MockInitializer` và `Context` để cấu hình/capture lần khởi tạo, `constructed()` để lấy đúng các mock mà SUT tạo và `verify` để kiểm chứng lời gọi cần thiết. Luôn đặt scope trong `try-with-resources`, nhớ giới hạn theo thread và việc constructor thật không được kiểm thử. Đối với mã Java có thể chỉnh sửa, **constructor injection hoặc factory** vẫn là hướng thiết kế ưu tiên để unit test rõ nghĩa và bền hơn khi refactor.
