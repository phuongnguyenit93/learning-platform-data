# Tách việc khởi tạo đối tượng khỏi việc sử dụng đối tượng

> **Chương:** Thiết kế dễ kiểm thử. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài này xây nền tảng thiết kế cho việc dùng test double và Mockito trong unit test Java: cô lập phụ thuộc để có thể stub, dùng argument matcher, `verify` và `ArgumentCaptor` đúng chỗ, đồng thời tránh các test gắn chặt với cách cài đặt.

## 1. Vấn đề: một lớp vừa tạo phụ thuộc vừa sử dụng phụ thuộc

Hãy tưởng tượng `CheckoutService` xử lý thanh toán, rồi lưu biên nhận. Dịch vụ cần một cổng thanh toán (`PaymentGateway`) và nơi lưu biên nhận (`ReceiptStore`). Thiết kế sau có vấn đề:

```java
public final class CheckoutService {
    public Receipt checkout(Order order) {
        PaymentGateway gateway = new HttpPaymentGateway(/* cấu hình HTTP */);
        ReceiptStore store = new JdbcReceiptStore(/* cấu hình database */);

        ChargeResult charge = gateway.charge(order);
        Receipt receipt = new Receipt(order.id(), charge.transactionId());
        store.save(receipt);
        return receipt;
    }
}
```

`HttpPaymentGateway` và `JdbcReceiptStore` là những adapter minh họa; đoạn trên cố ý lược bỏ phần triển khai. Vấn đề thiết kế nằm ở hai lệnh `new` bên trong phương thức nghiệp vụ.

Trong một unit test của `CheckoutService`, việc gọi `checkout` có thể kéo theo mạng, cơ sở dữ liệu, cấu hình môi trường, thông tin xác thực hoặc tài nguyên bên ngoài. Test trở nên chậm, khó chạy độc lập, khó tạo kịch bản lỗi và khó khẳng định chính xác tác dụng phụ. Muốn thử nhánh gateway thất bại, người kiểm thử phải can thiệp vào cách gateway được tạo, thay vì chỉ cho gateway trả về một kết quả đã định.

Hai trách nhiệm đang bị trộn lẫn:

- **Khởi tạo/lắp ghép (construction/wiring):** Chọn implementation, lấy cấu hình, mở tài nguyên, tạo đối tượng và quyết định vòng đời của chúng.
- **Sử dụng (behavior):** Gọi cổng thanh toán, diễn giải kết quả, tạo biên nhận và yêu cầu lưu biên nhận.

**Nguyên tắc:** đối tượng thực thi nghiệp vụ nên **nhận** các collaborator mà nó cần, thay vì tự quyết định cách tạo những collaborator có hành vi phụ thuộc môi trường. Phần lắp ghép sẽ nằm ở ranh giới ứng dụng, còn phần xử lý nghiệp vụ sẽ có thể kiểm thử độc lập.

Đây không phải yêu cầu loại bỏ mọi lệnh `new`. Tạo một `Receipt` thuần dữ liệu bằng `new` trong logic nghiệp vụ vẫn rất hợp lý. Vấn đề là việc tự tạo **dependency cần thay thế/kiểm soát** bên trong đơn vị đang được kiểm thử.

## 2. Lợi ích đối với test double và Mockito

Khi một lớp nhận dependency từ bên ngoài, unit test có thể cung cấp:

| Loại dependency trong test | Mục đích | Ví dụ |
| --- | --- | --- |
| Stub viết tay | Cung cấp câu trả lời cố định | Cổng thanh toán luôn trả giao dịch `TX-1`. |
| Fake | Cài đặt phiên bản đơn giản, thường hoạt động trong bộ nhớ | Kho lưu biên nhận bằng `List<Receipt>`. |
| Mockito mock | Cấu hình kết quả/ngoại lệ và xác minh tương tác | Stub `charge` và kiểm tra `save` khi thanh toán thành công. |
| Spy | Theo dõi hoặc thay thế một phần hành vi của một đối tượng thật | Trường hợp đặc biệt khi cần quan sát collaborator thật; cần cẩn thận với side effect. |

Cách tách này giúp test điều khiển các nhánh thành công, lỗi, timeout mô phỏng và tác dụng phụ mà không cần hệ thống thật. Nó cũng cho phép thay adapter HTTP bằng implementation khác mà không phải sửa thuật toán của service.

Hãy phân biệt hai ranh giới:

- **System under test (SUT):** đối tượng thật có hành vi cần xác nhận, ví dụ `CheckoutService`.
- **Dependency:** đối tượng được SUT gọi đến, ví dụ `PaymentGateway` và `ReceiptStore`. Khi kiểm thử `CheckoutService`, ta có thể thay các đối tượng này bằng test double. Kiểm thử riêng adapter HTTP hoặc JDBC là nhiệm vụ của những test khác, thường ở mức tích hợp.

## 3. Refactor bằng constructor injection

**Constructor injection** là lựa chọn mặc định phù hợp khi một đối tượng cần collaborator trong suốt vòng đời. Constructor công khai các phụ thuộc bắt buộc, làm cho đối tượng được tạo ở trạng thái hợp lệ và cho phép test truyền implementation mong muốn.

Ví dụ Java 17 sau chia mỗi kiểu `public` vào một file mang tên tương ứng trong package `training.mocking`.

```java
// Order.java
package training.mocking;

public record Order(String id, long amountInCents) {
    public Order {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("order id is required");
        }
        if (amountInCents <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
    }
}
```

```java
// ChargeResult.java
package training.mocking;

public record ChargeResult(String transactionId) {}
```

```java
// Receipt.java
package training.mocking;

public record Receipt(String orderId, String transactionId) {}
```

Trong dự án thật, đoạn minh họa hai `record` ở trên là **hai file riêng biệt**, mỗi file bắt đầu bằng `package training.mocking;`. Chúng là giá trị dữ liệu, không cần mock để tạo.

```java
// PaymentGateway.java
package training.mocking;

public interface PaymentGateway {
    ChargeResult charge(Order order);
}
```

```java
// ReceiptStore.java
package training.mocking;

public interface ReceiptStore {
    void save(Receipt receipt);
}
```

```java
// CheckoutService.java
package training.mocking;

import java.util.Objects;

public final class CheckoutService {
    private final PaymentGateway gateway;
    private final ReceiptStore store;

    public CheckoutService(PaymentGateway gateway, ReceiptStore store) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
        this.store = Objects.requireNonNull(store, "store");
    }

    public Receipt checkout(Order order) {
        Objects.requireNonNull(order, "order");

        ChargeResult charge = gateway.charge(order);
        Receipt receipt = new Receipt(order.id(), charge.transactionId());
        store.save(receipt);
        return receipt;
    }
}
```

Các điểm thiết kế quan trọng:

1. `CheckoutService` chỉ biết **hợp đồng** của `PaymentGateway` và `ReceiptStore`, không biết cách chúng kết nối với bên ngoài.
2. Hai dependency bắt buộc được truyền vào constructor; `Objects.requireNonNull` giúp phát hiện lắp ghép sai sớm.
3. Các trường `final` giữ nguyên collaborator trong suốt vòng đời service.
4. SUT vẫn **tạo `Receipt`** vì đây là giá trị kết quả thuộc logic của nó, không phải kết nối hệ thống hay dịch vụ cần giả lập.
5. `checkout` không nhận tham số Mockito, không kiểm tra trạng thái “đang chạy test”, và không cần biết implementation được truyền vào là thật hay giả.

Đây là cách áp dụng **dependency inversion** ở phạm vi nhỏ: logic nghiệp vụ dựa vào hợp đồng cần thiết, còn adapter cụ thể đáp ứng hợp đồng đó. Không nhất thiết dùng Spring, Guice hay framework DI; bản thân Java đã hỗ trợ constructor injection.

### Trước và sau khi tách

```mermaid
flowchart LR
  subgraph BEFORE["Trước: tự khởi tạo trong SUT"]
    A[CheckoutService] -->|new| B[HTTP gateway]
    A -->|new| C[JDBC store]
  end
  subgraph AFTER["Sau: lắp ghép ở ngoài"]
    D[Composition root] -->|tạo và truyền| E[CheckoutService]
    D -->|tạo| F[PaymentGateway implementation]
    D -->|tạo| G[ReceiptStore implementation]
    E -->|dùng qua interface| F
    E -->|dùng qua interface| G
  end
```

## 4. Lắp ghép đối tượng tại composition root

**Composition root** là nơi ứng dụng tạo các adapter cụ thể, đọc cấu hình và lắp chúng thành các đối tượng chạy nghiệp vụ. Thường đó là phần khởi động (`main`), bootstrap hoặc cấu hình dependency injection ở rìa ứng dụng.

Ví dụ phác họa cách lắp ghép trong production:

```java
// Ví dụ wiring: HttpPaymentGateway, JdbcReceiptStore,
// httpClient, config và dataSource là các thành phần ứng dụng giả định.
PaymentGateway gateway =
        new HttpPaymentGateway(httpClient, config.paymentApiKey());
ReceiptStore store = new JdbcReceiptStore(dataSource);

CheckoutService checkoutService = new CheckoutService(gateway, store);
```

Các adapter thật nhận tài nguyên/kết nối theo yêu cầu riêng; `CheckoutService` chỉ nhận hai interface. Điều này phân tách lựa chọn kỹ thuật (HTTP/JDBC) khỏi hành vi thanh toán.

**Vòng đời tài nguyên** vẫn cần được quyết định tại nơi lắp ghép: client HTTP có thể tái sử dụng, pool database cần được đóng đúng lúc, đối tượng có trạng thái chỉ dành cho một request không nên bị chia sẻ bừa bãi. DI không tự động giải quyết các lỗi về scope hay thread safety.

Với ứng dụng nhỏ, viết trực tiếp vài lệnh `new` ở composition root là đủ. DI container hữu ích khi đồ thị dependency phức tạp, nhưng giá trị kiểm thử đến từ **ranh giới injection rõ ràng**, không đến từ việc có annotation của framework.

## 5. Kiểm thử bằng stub và fake trước khi dùng Mockito

Vì `CheckoutService` nhận collaborator, một test JUnit Jupiter có thể dùng implementation đơn giản bằng lambda. `PaymentGateway` và `ReceiptStore` đều là functional interface theo định nghĩa trên.

```java
// CheckoutServicePlainTest.java
package training.mocking;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class CheckoutServicePlainTest {

    @Test
    void thanhToanThanhCongThiLuuBienNhan() {
        // Arrange: stub thanh toán và nơi lưu trong bộ nhớ.
        PaymentGateway gateway = order -> new ChargeResult("TX-1");
        List<Receipt> saved = new ArrayList<>();
        ReceiptStore store = receipt -> saved.add(receipt);
        CheckoutService sut = new CheckoutService(gateway, store);

        // Act
        Receipt result = sut.checkout(new Order("O-1", 120_000));

        // Assert
        Receipt expected = new Receipt("O-1", "TX-1");
        assertEquals(expected, result);
        assertEquals(List.of(expected), saved);
    }

    @Test
    void thanhToanLoiThiKhongLuuBienNhan() {
        PaymentGateway gateway = order -> {
            throw new IllegalStateException("gateway unavailable");
        };
        List<Receipt> saved = new ArrayList<>();
        ReceiptStore store = receipt -> saved.add(receipt);
        CheckoutService sut = new CheckoutService(gateway, store);

        assertThrows(IllegalStateException.class,
                () -> sut.checkout(new Order("O-2", 50_000)));
        assertTrue(saved.isEmpty());
    }
}
```

Test đầu kiểm tra **kết quả trả về** và **tác dụng phụ nghiệp vụ** (biên nhận được lưu). Test sau kiểm tra quy tắc “gateway lỗi thì không lưu”. Cả hai không cần mạng, database, Mockito hoặc truy cập cấu hình môi trường.

Trong ví dụ này, lambda gateway là **stub** vì trả kết quả đã lập trình; implementation store ghi vào danh sách là một **test double ghi nhận trạng thái** (có thể xem là fake lưu trong bộ nhớ). Không cần ép mọi test double phải là Mockito mock.

## 6. Kiểm thử cùng thiết kế bằng Mockito

Khi muốn cấu hình nhiều kịch bản hoặc xác minh lời gọi tới collaborator, tạo mock ở test và truyền vào constructor như các đối tượng Java bình thường.

```java
// CheckoutServiceMockitoTest.java
package training.mocking;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceMockitoTest {
    @Mock
    PaymentGateway gateway;

    @Mock
    ReceiptStore store;

    @Test
    void thanhToanThanhCongThiLuuBienNhanDungNoiDung() {
        Order order = new Order("O-1", 120_000);
        when(gateway.charge(order)).thenReturn(new ChargeResult("TX-1"));
        CheckoutService sut = new CheckoutService(gateway, store);

        Receipt result = sut.checkout(order);

        Receipt expected = new Receipt("O-1", "TX-1");
        assertEquals(expected, result);
        verify(store).save(expected);
    }

    @Test
    void gatewayLoiThiKhongLuuBienNhan() {
        Order order = new Order("O-2", 50_000);
        when(gateway.charge(order))
                .thenThrow(new IllegalStateException("gateway unavailable"));
        CheckoutService sut = new CheckoutService(gateway, store);

        assertThrows(IllegalStateException.class, () -> sut.checkout(order));
        verifyNoInteractions(store);
    }
}
```

Ý nghĩa của các thao tác:

- `@Mock` và `MockitoExtension` chuẩn bị hai dependency giả; **SUT vẫn là đối tượng thật** do test tự tạo.
- `when(...).thenReturn(...)` hoặc `thenThrow(...)` điều khiển collaborator để tạo đúng nhánh cần kiểm thử.
- `assertEquals` kiểm chứng biên nhận do service trả về.
- `verify(store).save(expected)` có ý nghĩa vì việc lưu biên nhận sau thanh toán thành công là **một phần yêu cầu nghiệp vụ**.
- `verifyNoInteractions(store)` có ý nghĩa trong nhánh lỗi vì yêu cầu là **không lưu** nếu thanh toán thất bại.

Test không cần `verify(gateway).charge(order)` chỉ để đếm thêm một lời gọi đã được ngầm thể hiện qua kết quả có `TX-1`. Cũng không nên thêm `verifyNoMoreInteractions(...)` theo thói quen: việc kiểm tra mọi lời gọi có thể khiến test fail do refactor hợp lệ.

### Khi nào dùng ArgumentCaptor?

Nếu service tự tạo một đối tượng gửi tới collaborator, `ArgumentCaptor` cho phép quan sát các trường của đối tượng đó. Ví dụ sau minh họa riêng cách bắt biên nhận đã lưu:

```java
import org.mockito.ArgumentCaptor;

// Sau khi thực thi sut.checkout(order) trong test:
ArgumentCaptor<Receipt> receiptCaptor =
        ArgumentCaptor.forClass(Receipt.class);
verify(store).save(receiptCaptor.capture());

Receipt savedReceipt = receiptCaptor.getValue();
assertEquals("O-1", savedReceipt.orderId());
assertEquals("TX-1", savedReceipt.transactionId());
```

Trong ví dụ đơn giản, `verify(store).save(expected)` đã đủ và dễ đọc hơn. Dùng captor khi cần khảo sát **đối tượng được SUT xây dựng**, không phải để thay thế mọi assertion hay mọi `verify`. Tương tự, argument matcher như `any()` hay `eq(...)` chỉ nên được dùng khi các giá trị cụ thể không thể hoặc không cần viết tường minh; ưu tiên đối số chính xác khi nó thể hiện yêu cầu.

## 7. Chọn cách truyền dependency phù hợp

| Cách | Nên dùng khi | Lưu ý |
| --- | --- | --- |
| Constructor injection | Dependency bắt buộc, được dùng xuyên suốt vòng đời SUT | Mặc định tốt: rõ ràng, dễ tạo SUT hợp lệ, dễ thay bằng mock. |
| Method parameter | Dependency hoặc dữ liệu được cung cấp riêng cho từng thao tác và là một phần hợp đồng gọi | Tránh truyền cùng một collaborator hạ tầng qua mọi phương thức chỉ để tránh constructor. |
| Factory injection | SUT cần tạo *nhiều instance mới* theo dữ liệu của từng request hoặc vòng đời cụ thể | Truyền factory; để factory quyết định implementation và cách khởi tạo. |
| Supplier/Provider injection | SUT cần lấy một đối tượng hoặc giá trị mới tại thời điểm chạy, thường không có tham số tạo | Hữu ích với thời gian, ID, token, session... nhưng tránh lạm dụng cho dữ liệu thuần. |
| Setter/property injection | Dependency có thể thay đổi sau khi tạo và thực sự là tùy chọn | Cẩn thận trạng thái chưa được cấu hình và thay đổi giữa lúc thực thi. |

### Ví dụ: khi nào inject factory thay vì một instance?

Nếu mỗi lần xuất biên nhận cần một formatter phụ thuộc ngôn ngữ và phải được tạo riêng, `ReceiptPresenter` có thể nhận factory thay vì tự gọi `new LocalizedReceiptFormatter(...)`:

```java
import java.util.Locale;

interface ReceiptFormatter {
    String format(Receipt receipt);
}

interface ReceiptFormatterFactory {
    ReceiptFormatter forLocale(Locale locale);
}

final class ReceiptPresenter {
    private final ReceiptFormatterFactory formatterFactory;

    ReceiptPresenter(ReceiptFormatterFactory formatterFactory) {
        this.formatterFactory = formatterFactory;
    }

    String present(Receipt receipt, Locale locale) {
        ReceiptFormatter formatter = formatterFactory.forLocale(locale);
        return formatter.format(receipt);
    }
}
```

Đoạn này giả định `Receipt` đã được định nghĩa trong cùng package ở phần trước. Test có thể cấu hình mock factory trả về formatter giả tương ứng với `Locale` cần kiểm tra. Nếu formatter hoàn toàn stateless và có thể dùng chung, một instance được inject trực tiếp lại đơn giản hơn; factory chỉ cần thiết khi việc tạo đối tượng theo ngữ cảnh/vòng đời mang ý nghĩa.

### Nếu cần giá trị thay đổi theo thời gian

Trường hợp một service gọi thẳng `Instant.now()` hoặc `UUID.randomUUID()` có thể khiến test khó dự đoán, vì nguồn dữ liệu không kiểm soát được. Khi thích hợp, inject một `Clock` của Java hoặc `Supplier<UUID>` để test điều khiển thời gian/ID. Đây cũng là cách tách **nguồn tạo dữ liệu không tất định** khỏi thuật toán dùng dữ liệu.

Ví dụ: `Clock.fixed(...)` trong test cung cấp thời gian cố định, còn production dùng `Clock.systemUTC()`. Không cần dựng một hệ thống interface phức tạp nếu thư viện Java đã có abstraction phù hợp.

## 8. Không phải mọi việc khởi tạo đều cần đưa ra ngoài

Một cách hiểu cực đoan là “bất kỳ `new` nào cũng sai”. Điều đó dẫn tới thiết kế quá nhiều abstraction và test khó đọc hơn.

| Đối tượng được tạo | Có nên inject? | Lý do |
| --- | --- | --- |
| `new Receipt(orderId, txId)` | Thường **không** | Value object thuần dữ liệu, việc tạo là một phần logic cần kiểm thử. |
| `new ArrayList<>()` để tính toán cục bộ | Thường **không** | Tài nguyên nội bộ đơn giản, không có side effect bên ngoài. |
| `new HttpPaymentGateway(...)` bên trong `checkout` | **Có**, qua interface hoặc factory | Kết nối hệ thống và hành vi cần kiểm soát trong unit test. |
| `new JdbcReceiptStore(...)` bên trong service | **Có** | Phụ thuộc database, cấu hình và vòng đời kết nối. |
| `new SecureRandom()` ở nơi yêu cầu tạo ngẫu nhiên có thể kiểm thử lặp lại | **Cân nhắc** inject nguồn ngẫu nhiên | Quyết định dựa trên yêu cầu tính tất định, bảo mật và nơi sử dụng. |
| `new File(...)` chỉ để biểu diễn đường dẫn | Tùy ngữ cảnh | Giá trị đường dẫn thường vô hại; thao tác I/O thật mới là ranh giới cần cô lập. |

Mục tiêu là **cô lập phụ thuộc có hành vi và side effect đáng kể**, chứ không chuyển mọi constructor thành interface hoặc factory. Một lớp chỉ dùng phép tính thuần có thể được test trực tiếp mà không cần mock.

## 9. Cách refactor mã cũ một cách an toàn

Khi kế thừa một service tự tạo các dependency, có thể đi từng bước:

1. **Xác định hành vi quan sát được:** Ví dụ “thanh toán thành công tạo và lưu đúng biên nhận”, “thanh toán lỗi không lưu”. Nếu có thể, viết test ở mức công khai hiện tại để làm mốc.
2. **Liệt kê các lệnh khởi tạo có side effect:** client HTTP, repository JDBC, gửi email, đọc thời gian, lấy ID, truy cập filesystem. Phân biệt chúng với value object và collection cục bộ.
3. **Chọn hợp đồng nhỏ:** Dùng interface/domain port sẵn có, hoặc trích interface cần thiết tại ranh giới; đừng tạo interface cho mọi lớp chỉ vì muốn mock.
4. **Đưa dependency vào constructor:** Giữ thuật toán hiện tại, thay lời gọi tới biến cục bộ mới tạo bằng trường `final` của SUT. Đặt tên theo vai trò, ví dụ `gateway`, `store`.
5. **Dời việc `new` ra composition root:** Phần khởi động tạo implementation cụ thể, quản lý cấu hình, tài nguyên và truyền chúng cho SUT.
6. **Viết test cô lập:** Truyền stub hoặc mock để mô phỏng thành công và lỗi; assert kết quả, chỉ verify side effect thuộc yêu cầu.
7. **Rà lại hành vi sau refactor:** Có thay đổi exception, thứ tự side effect, giao dịch hoặc vòng đời resource không? Những thay đổi này có thể là bug dù test mock đơn giản vẫn xanh.

Ví dụ dấu hiệu tiến bộ khi refactor:

```text
Trước:
checkout() -> new HttpPaymentGateway(...) -> mạng
           -> new JdbcReceiptStore(...)  -> database

Sau:
bootstrap -> tạo gateway + store -> new CheckoutService(gateway, store)
test      -> tạo stub/mock        -> new CheckoutService(stub, fake)
checkout() -> gọi interface       -> kiểm thử hành vi độc lập
```

**Cảnh báo trong refactor:** Không chuyển `new` ra ngoài rồi chia sẻ một object có trạng thái cho mọi request mà chưa xem xét vòng đời. Cũng không cần chuyển mọi thứ thành singleton. Phụ thuộc cần tạo mới theo từng thao tác có thể được cung cấp qua factory phù hợp.

## 10. Các lỗi thiết kế và lỗi kiểm thử thường gặp

| Dấu hiệu | Hệ quả | Cách xử lý |
| --- | --- | --- |
| SUT tự `new` database client hoặc HTTP client trong phương thức | Unit test phải kết nối hệ thống thật hoặc dùng công cụ can thiệp phức tạp | Inject interface hoặc factory; dời khởi tạo ra composition root. |
| Constructor tự khởi tạo dependency mặc định ngay cả khi test truyền mock | Mock không được dùng, test khó giải thích | Constructor nhận dependency bắt buộc và sử dụng đúng instance đó. |
| Gọi `ServiceLocator.get(...)` ở sâu trong logic | Dependency bị giấu, khó đọc code và khó setup test | Chuyển dependency thành tham số constructor rõ ràng. |
| Dùng `@InjectMocks` nhưng không hiểu dependency nào được inject | Test có thể khó phát hiện cấu hình thiếu hoặc sai | Có thể khởi tạo SUT tường minh bằng `new CheckoutService(gateway, store)`. |
| Mock cả `Receipt` và các value object đơn giản | Test dài, phụ thuộc chi tiết getter và cấu trúc nội bộ | Dùng object thật cho dữ liệu thuần; mock các collaborator có hành vi cần kiểm soát. |
| `verify` mọi lời gọi, đúng thứ tự, đúng số lần | Refactor nội bộ hợp lệ cũng làm test fail | Chỉ kiểm tra tương tác thuộc contract, ưu tiên output và side effect nghiệp vụ. |
| Dùng spy quanh adapter có I/O thật | Có thể vô tình gọi mạng/database trong test | Ưu tiên stub/mock interface; nếu dùng spy, hiểu khi nào phương thức thật được gọi. |
| Dependency được inject nhưng còn trạng thái dùng chung không kiểm soát | Test phụ thuộc thứ tự, lỗi ngẫu nhiên khi chạy song song | Xác định vòng đời, tạo fixture mới và tránh chia sẻ mutable state giữa các test. |

Một điểm cần nhớ về spy: `when(spy.someMethod())` có thể thực thi phương thức thật lúc thiết lập stub. Khi thật sự phải spy, có thể cần `doReturn(value).when(spy).someMethod()`. Nhưng nếu mục tiêu chỉ là cô lập mạng hoặc database, inject một mock hoặc stub thường an toàn và rõ ràng hơn.

## 11. Bài thực hành tự kiểm tra

### Bài A: Tách phụ thuộc khỏi constructor cứng

Một `WelcomeService` có phương thức `welcome(userId)` tự tạo `SmtpMailSender` bên trong rồi gửi email. Hãy:

1. Định nghĩa `MailSender` với hành vi `send(userId, body)`.
2. Sửa `WelcomeService` để nhận `MailSender` qua constructor và chỉ dùng interface.
3. Tạo stub/fake để ghi lại các email được gửi; viết test cho trường hợp một email chào mừng được phát.
4. Viết một phiên bản dùng Mockito với `verify(sender).send(...)` chỉ vì **việc gửi email** là yêu cầu nghiệp vụ.

Tiêu chí đạt: chạy test mà không có SMTP và không cần sửa mã production để bật “test mode”.

### Bài B: Chọn nơi cần dùng factory

Một `ExportService` cần tạo `CsvWriter` mới cho **mỗi file xuất** vì writer giữ buffer và trạng thái đóng. Hãy thiết kế `CsvWriterFactory` rồi inject factory. Chỉ ra nơi tạo instance, nơi gọi `close` và ai sở hữu tài nguyên. Giải thích vì sao việc inject một writer dùng chung cho toàn bộ service có thể sai vòng đời.

### Bài C: Phân loại `new`

Hãy đánh dấu các lệnh sau là “giữ trong SUT” hay “đưa ra ngoài/cân nhắc trừu tượng hóa”: `new Receipt(...)`, `new ArrayList<>()`, `new JdbcReceiptStore(...)`, `Instant.now()`, `new HttpPaymentGateway(...)`. Với mỗi lựa chọn, nêu **side effect hoặc tính không tất định** có khiến test cần kiểm soát đối tượng đó hay không.

### Câu hỏi tự đánh giá

- Khi nhìn vào constructor, có nhận ra ngay các collaborator bắt buộc của SUT không?
- Test có thể thay dependency thật bằng stub, fake hoặc Mockito mock mà không chạm vào hệ thống bên ngoài không?
- SUT có vẫn tự tạo value object và cấu trúc dữ liệu cục bộ một cách tự nhiên không?
- Nếu adapter chuyển từ HTTP sang cơ chế khác, unit test về nghiệp vụ có cần thay đổi không?
- Lệnh `verify` nào phản ánh quy tắc nghiệp vụ, và lệnh nào chỉ phản ánh chi tiết triển khai?
- Dependency có vòng đời theo ứng dụng, theo request hay theo thao tác? Ai tạo và ai giải phóng nó?

**Kết luận:** Tách construction khỏi use làm rõ ranh giới giữa **lắp ghép hạ tầng** và **hành vi nghiệp vụ**. Nhờ constructor injection (hoặc factory khi cần), test có thể thay collaborator bằng stub, fake, mock hay spy phù hợp. Dùng JUnit để xác minh kết quả và Mockito để kiểm tra tương tác có ý nghĩa; như vậy test bền vững hơn khi thay đổi implementation hoặc refactor nội bộ.

