# Mocking là gì và giải quyết vấn đề nào trong kiểm thử

Trong unit test, mục tiêu thường là kiểm tra **hành vi của một đơn vị mã nguồn** (chẳng hạn một service) khi nhận những đầu vào cụ thể. Tuy nhiên, service hiếm khi hoạt động một mình: nó có thể gọi cơ sở dữ liệu, REST API, cổng thanh toán, hệ thống gửi email hoặc đọc thời gian hiện tại. Nếu mỗi bài kiểm thử đều phải khởi động và dựa vào các hệ thống ấy, việc kiểm tra một quy tắc nghiệp vụ nhỏ sẽ trở nên chậm, khó tái hiện lỗi và khó xác định nguyên nhân thất bại.

**Mocking** là kỹ thuật dùng đối tượng thay thế có hành vi do bài test kiểm soát để cô lập đơn vị đang kiểm thử khỏi một số phụ thuộc. Trong Java, **Mockito** là thư viện phổ biến để tạo các đối tượng đó, chỉ định giá trị trả về hoặc ngoại lệ, và xác minh những lời gọi quan trọng.

> Ý chính: **chạy mã nghiệp vụ thật, kiểm soát phụ thuộc ở ranh giới của nó**. Mocking giúp unit test tập trung và có tính quyết định; nó không thay thế được integration test.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao phụ thuộc vào I/O, trạng thái bên ngoài và hành vi khó dự đoán khiến unit test khó viết và khó tin cậy.
- Phân biệt khái niệm rộng *test double* với các loại **dummy, stub, fake, mock, spy**; hiểu cách Mockito dùng thuật ngữ `mock`.
- Dùng Mockito ở mức cơ bản để **stub** giá trị trả về, kiểm tra kết quả và **verify** tương tác có ý nghĩa.
- Nhận biết khi nào nên dùng mock, khi nào nên dùng implementation thật hoặc một loại test khác, và vì sao verify quá chi tiết khiến test dễ vỡ khi refactor.

## 2. Vấn đề gốc: mã cần kiểm thử phụ thuộc vào thế giới bên ngoài

Giả sử `CheckoutService` thực hiện thanh toán đơn hàng. Trước khi gọi cổng thanh toán, service phải hỏi kho xem còn đủ sản phẩm hay không.

```mermaid
flowchart LR
    T["JUnit test"] --> S["CheckoutService (mã thật)"]
    S --> I["InventoryGateway"]
    S --> P["PaymentGateway"]
    I -. "Trong unit test" .-> IM["Inventory mock"]
    P -. "Trong unit test" .-> PM["Payment mock"]
```

Trong môi trường chạy thật, hai gateway kết nối tới những hệ thống riêng. Trong unit test, ta đưa các đối tượng thay thế vào constructor của `CheckoutService`. Đối tượng cần kiểm thử vẫn là **implementation thật**; chỉ các gateway được thay thế.

| Trở ngại khi dùng phụ thuộc thật trong unit test | Cách đối tượng thay thế hỗ trợ |
| --- | --- |
| API chậm, cơ sở dữ liệu cần khởi tạo, dịch vụ có chi phí gọi | Trả dữ liệu tại bộ nhớ, giúp test chạy nhanh |
| Mạng lỗi ngẫu nhiên, dữ liệu thay đổi, đồng hồ tiến lên | Cố định kết quả hoặc kịch bản lỗi để test lặp lại được |
| Khó tạo tình huống “hết hàng”, “bị từ chối thanh toán”, “timeout” | Chủ động mô phỏng các nhánh ít xảy ra |
| Khi test đỏ, không biết lỗi thuộc service hay hệ thống bên ngoài | Thu hẹp phạm vi cần điều tra về hành vi của service |
| Gọi thật có thể gửi email, ghi dữ liệu hoặc trừ tiền | Không phát sinh tác dụng phụ lên hệ thống thật |

Mocking **không chứng minh** rằng cấu hình database, SQL, request HTTP, serialization hay hợp đồng giữa hai hệ thống hoạt động chính xác. Những phần ấy cần integration test hoặc contract test phù hợp.

## 3. “Mock” và các loại test double khác nhau thế nào?

**Test double** là tên gọi chung cho mọi đối tượng được dùng thay đối tượng cộng tác thật trong bài kiểm thử. Các tên gọi dưới đây mô tả mục đích sử dụng; chúng không nhất thiết tương ứng với những class riêng biệt.

| Loại | Đặc trưng | Ví dụ |
| --- | --- | --- |
| **Dummy** | Chỉ lấp chỗ cho tham số bắt buộc; bài test không sử dụng hành vi của nó | Truyền một logger không được gọi |
| **Stub** | Cung cấp đầu ra được lập trình sẵn để điều khiển nhánh xử lý | `hasStock("BOOK", 2)` trả về `true` |
| **Fake** | Có implementation đơn giản nhưng chạy được, thường lưu trạng thái trong bộ nhớ | `InMemoryUserRepository` với `Map` |
| **Mock** (nghĩa hẹp) | Dùng để kiểm tra tương tác đã kỳ vọng với cộng tác viên | Xác nhận đã gọi `charge("O-1", 300_000L)` |
| **Spy** | Bọc một đối tượng thật, thường gọi implementation thật trừ phần được can thiệp | Spy một đối tượng xử lý dữ liệu để theo dõi lời gọi |

Trong Mockito, `mock(PaymentGateway.class)` tạo một đối tượng được gọi là *mock*. Cùng đối tượng ấy có thể được dùng **như stub** qua `when(...).thenReturn(...)` và **như mock theo nghĩa kiểm tra tương tác** qua `verify(...)`. Vì vậy, “tạo mock” và “verify” là hai việc khác nhau.

Đừng nhầm *mocking* với *mock test*. Một test dùng mock vẫn phải đưa ra khẳng định về hành vi cần kiểm tra. Chỉ tạo mock rồi gọi phương thức chưa làm nên một bài kiểm thử có giá trị.

## 4. Ví dụ thực tế với Java, JUnit 5 và Mockito

### 4.1. Đơn vị cần kiểm thử

Ví dụ dưới dùng cú pháp Java 17+ (`record`) để giảm mã phụ trợ. Hai interface là ranh giới với hệ thống kho và thanh toán. `CheckoutService` nhận chúng qua **constructor injection**, nhờ đó môi trường chạy thật và bài test có thể cung cấp các implementation khác nhau.

```java
interface InventoryGateway {
    boolean hasStock(String sku, int quantity);
}

interface PaymentGateway {
    String charge(String orderId, long amountVnd);
}

record Receipt(String transactionId, long totalVnd) {}

final class CheckoutService {
    private final InventoryGateway inventory;
    private final PaymentGateway payment;

    CheckoutService(InventoryGateway inventory, PaymentGateway payment) {
        this.inventory = inventory;
        this.payment = payment;
    }

    Receipt checkout(String orderId, String sku, int quantity, long unitPriceVnd) {
        if (quantity <= 0 || unitPriceVnd <= 0) {
            throw new IllegalArgumentException("Số lượng và đơn giá phải dương");
        }

        long totalVnd = Math.multiplyExact(unitPriceVnd, quantity);
        if (!inventory.hasStock(sku, quantity)) {
            throw new IllegalStateException("Không đủ hàng");
        }

        String transactionId = payment.charge(orderId, totalVnd);
        return new Receipt(transactionId, totalVnd);
    }
}
```

Mục tiêu nghiệp vụ là: nếu kho còn hàng thì tính đúng tổng tiền và yêu cầu thanh toán; nếu hết hàng thì báo lỗi **trước khi** yêu cầu thanh toán. Bài unit test không cần biết cách gateway giao tiếp với API thật.

### 4.2. Viết bài test

Giả sử dự án đã cấu hình JUnit Jupiter (JUnit 5), `mockito-core` và `mockito-junit-jupiter` trong test dependencies. Với Mockito Extension, `@Mock` tạo đối tượng thay thế và `@InjectMocks` tạo service, truyền các mock qua constructor.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    InventoryGateway inventory;

    @Mock
    PaymentGateway payment;

    @InjectMocks
    CheckoutService service;

    @Test
    void thanhToanKhiConHang() {
        // Arrange: thiết lập phản hồi của hai phụ thuộc
        when(inventory.hasStock("BOOK-1", 2)).thenReturn(true);
        when(payment.charge("O-1", 300_000L)).thenReturn("TX-9");

        // Act: chạy mã nghiệp vụ thật
        Receipt actual = service.checkout("O-1", "BOOK-1", 2, 150_000L);

        // Assert: kiểm tra đầu ra và tương tác có ý nghĩa
        assertEquals(new Receipt("TX-9", 300_000L), actual);
        verify(payment).charge("O-1", 300_000L);
    }

    @Test
    void hetHangKhongDuocThuTien() {
        when(inventory.hasStock("BOOK-1", 1)).thenReturn(false);

        assertThrows(
            IllegalStateException.class,
            () -> service.checkout("O-2", "BOOK-1", 1, 150_000L)
        );

        verifyNoInteractions(payment);
    }

    @Test
    void soLuongKhongHopLeKhongGoiGateway() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout("O-3", "BOOK-1", 0, 150_000L)
        );

        verifyNoInteractions(inventory, payment);
    }
}
```

Các phần đáng chú ý:

1. **Arrange** với `when(...).thenReturn(...)`: chỉ định phản hồi cần có từ phụ thuộc. Test không dùng kho hoặc cổng thanh toán thật.
2. **Act**: gọi `service.checkout(...)`, chính là mã cần kiểm thử.
3. **Assert** với `assertEquals` và `assertThrows`: kiểm tra kết quả hoặc ngoại lệ quan sát được.
4. **Verify** với `verify(payment)` và `verifyNoInteractions(payment)`: khẳng định việc thu tiền được thực hiện khi đủ hàng và **không được thực hiện** khi hết hàng.

Hai phép kiểm tra cuối là có chủ đích: việc gọi hay không gọi hệ thống thanh toán chính là một phần hợp đồng hành vi của checkout. Ngược lại, nếu test bắt buộc kiểm tra cả thứ tự và số lần gọi mọi phương thức nội bộ không liên quan tới hợp đồng, nó sẽ dễ hỏng khi service được tái cấu trúc.

## 5. Những thao tác Mockito thường dùng

| Công cụ | Ý nghĩa | Khi nên dùng |
| --- | --- | --- |
| `mock(Foo.class)` hoặc `@Mock` | Tạo đối tượng thay thế cho một dependency | Service có cộng tác viên cần cô lập |
| `when(foo.find("id")).thenReturn(value)` | **Stubbing**: đặt phản hồi cho một lời gọi | Đưa service vào nhánh cần kiểm tra |
| `when(foo.call()).thenThrow(exception)` | Mô phỏng lỗi từ dependency | Kiểm tra xử lý lỗi hoặc fallback |
| `eq("O-1")`, `anyLong()` | **Argument matchers**: khớp đối số theo điều kiện | Một số tham số không quan trọng với test |
| `verify(foo).save(value)` | **Verification**: lời gọi đã xảy ra | Có tác dụng phụ hoặc giao tiếp là một phần yêu cầu |
| `verify(foo, never()).delete(...)` | Khẳng định lời gọi không xảy ra | Ngăn thao tác nguy hiểm ở nhánh lỗi |
| `ArgumentCaptor<T>` | Thu thập đối số thực tế truyền vào mock | Cần xem nội dung object gửi tới gateway |
| `spy(realObject)` | Giữ phần lớn hành vi thật, có thể quan sát hoặc can thiệp một phần | Trường hợp đặc biệt không thể thay toàn bộ collaborator |

Chẳng hạn, nếu chỉ quan tâm đơn hàng có mã `O-1` còn số tiền có thể thay đổi theo dữ liệu test, Mockito cho phép matcher:

```java
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;

when(payment.charge(eq("O-1"), anyLong())).thenReturn("TX-9");
```

**Quy tắc quan trọng:** nếu đã dùng matcher cho một tham số của cùng lời gọi Mockito, các tham số còn lại cũng phải dùng matcher (ví dụ `eq("O-1")` kết hợp `anyLong()`). Đừng dùng `any()` tràn lan: nó có thể khiến test chấp nhận dữ liệu sai mà không phát hiện.

Khi đối số là object nhiều trường, `ArgumentCaptor` giúp quan sát giá trị cuối cùng được chuyển cho dependency. Chỉ nên capture khi **nội dung lời gọi** là thứ cần kiểm chứng; nếu có thể assert trực tiếp đầu ra nghiệp vụ, cách đó thường dễ hiểu hơn.

Một mock thông thường không thực thi logic thật của phương thức được mock. Với các lời gọi chưa stub, Mockito thường trả về giá trị mặc định (như `false`, `0`, `null` hoặc giá trị rỗng tùy kiểu và cấu hình). Vì vậy, bài test cần thiết lập rõ dữ liệu quan trọng; tránh để “mặc định là false” vô tình quyết định nhánh xử lý.

## 6. Chọn ranh giới mock đúng chỗ

Mock hiệu quả nhất ở **ranh giới giữa logic cần kiểm tra và tác động bên ngoài**:

- **Nên cân nhắc mock:** HTTP client, payment/email gateway, repository trong unit test service, hàng đợi tin nhắn, dịch vụ bên thứ ba; nguồn thời gian hoặc ngẫu nhiên khi không thể truyền giá trị quyết định theo cách đơn giản hơn.
- **Ưu tiên dùng thật:** value object, entity đơn giản, phép tính thuần, hàm chuyển đổi dữ liệu, các class nội bộ ổn định và rẻ để khởi tạo.
- **Cân nhắc fake:** repository in-memory nếu nhiều test cần lưu/đọc dữ liệu có trạng thái thật mà stub từng lời gọi trở nên rối.
- **Dùng integration test:** khi cần chứng minh SQL, transaction, mapping ORM, cấu hình Spring, HTTP serialization, message broker hay liên kết giữa các thành phần thực hoạt động cùng nhau.

Ví dụ, để kiểm tra hàm `calculateDiscount(price, rate)` thuần túy, chỉ cần gọi hàm và assert kết quả. Mocking phép tính sẽ làm test yếu đi vì nó bỏ qua chính logic cần kiểm tra. Tương tự, nếu muốn xác nhận `UserRepository` thực sự lưu và đọc dữ liệu từ PostgreSQL, hãy dùng integration test với cơ sở dữ liệu kiểm thử.

Với nguồn thời gian, trong nhiều trường hợp tiêm một `java.time.Clock` đã cố định còn rõ ràng hơn việc mock chuỗi lời gọi tới đồng hồ. Nguyên tắc là chọn **cách đơn giản nhất để kiểm soát điều kiện test**.

## 7. Khi nào test dùng mock trở nên dễ vỡ?

Một test tốt bảo vệ hành vi ổn định của hệ thống. Test dễ vỡ là test thất bại khi chỉ thay đổi cấu trúc triển khai, dù hành vi bên ngoài không đổi.

| Lỗi thường gặp | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Verify mọi lời gọi, kể cả getter và helper nội bộ | Đổi thứ tự xử lý hay tách hàm cũng làm test đỏ | Chỉ verify tương tác thể hiện nghĩa vụ nghiệp vụ |
| Stub quá nhiều dữ liệu không dùng đến | Test dài, khó đọc; có thể bị strict stubbing cảnh báo | Stub tối thiểu theo từng kịch bản |
| Mock cả đối tượng đang kiểm thử | Logic cần kiểm tra không hề chạy | Khởi tạo service thật, thay dependency |
| Lạm dụng `any()` ở mọi tham số | Không phát hiện truyền sai mã đơn hàng, sai số tiền | Dùng đối số cụ thể hoặc `eq(...)` ở chỗ quan trọng |
| Chỉ `verify(...)` mà không assert kết quả | Có thể bỏ sót bug trong dữ liệu trả về hoặc ngoại lệ | Kết hợp state/output assertions và interaction assertions khi cần |
| Mock những class quá sâu trong chuỗi gọi | Test phụ thuộc chi tiết cấu trúc đối tượng | Tạo ranh giới qua interface, constructor injection |
| Xem mock là bằng chứng tích hợp thành công | Có thể test xanh trong khi API thật không tương thích | Bổ sung integration/contract test ở tầng phù hợp |

### State verification và interaction verification

**State/output verification** hỏi: “Sau khi chạy, kết quả hoặc trạng thái quan sát được có đúng không?” — ví dụ `Receipt` có tổng tiền `300_000L`.

**Interaction verification** hỏi: “Đơn vị đã trao đổi đúng với collaborator chưa?” — ví dụ thanh toán được yêu cầu **đúng một lần** trong kịch bản nghiệp vụ yêu cầu, hoặc **không lần nào** khi hết hàng.

Thường nên **ưu tiên assert kết quả quan sát được**. Chỉ verify lời gọi khi tương tác đó đại diện cho một tác dụng phụ hoặc một nghĩa vụ mà kết quả trả về không thể chứng minh. Không cần luôn gọi `verifyNoMoreInteractions(...)`; cách kiểm tra quá chặt thường làm test khó bảo trì khi refactor.

### Lưu ý riêng về spy

`spy(realObject)` thường gọi mã thật khi không bị stub, vì vậy có thể gây I/O hoặc thay đổi trạng thái ngoài dự kiến. Với spy, cú pháp `when(spy.method()).thenReturn(...)` có thể gọi phương thức thật **ngay lúc thiết lập stub**. Trong trường hợp cần tránh việc ấy, ưu tiên `doReturn(value).when(spy).method()`. Chỉ dùng spy khi lợi ích rõ ràng; thiết kế có dependency dễ tiêm thường đơn giản hơn.

## 8. Cách tự đánh giá một bài test có sử dụng mock

Trước khi chốt một unit test, hãy tự kiểm tra:

1. **Đơn vị nào đang được kiểm thử?** Mã của nó có thực sự chạy không?
2. **Phụ thuộc nào cần thay thế?** Vì sao phụ thuộc đó khiến test chậm, khó tái hiện hoặc có tác dụng phụ?
3. **Nhánh nghiệp vụ nào được tạo ra?** Stub có đúng và đủ để đi vào nhánh ấy không?
4. **Kết quả quan sát được là gì?** Có assert rõ ràng thay vì chỉ dựa vào số lời gọi không?
5. **Tương tác nào là hợp đồng quan trọng?** Nếu đổi tên helper, tách hàm hoặc tối ưu thuật toán, test có còn hợp lý không?
6. **Điều gì vẫn cần kiểm thử với thành phần thật?** Có thiếu integration/contract test cho kết nối quan trọng không?

Mocking giúp tạo ra **unit test nhanh, có tính quyết định và tập trung vào quy tắc nghiệp vụ**. Giá trị của nó đến từ việc chọn đúng ranh giới, điều khiển dữ liệu đầu vào có chủ đích và chỉ kiểm tra những tương tác mang ý nghĩa nghiệp vụ. Trong thực hành Java, Mockito cung cấp các công cụ để làm việc đó — từ stubbing, matcher, `verify` đến `ArgumentCaptor` — nhưng việc dùng ít mock hơn và assert hành vi đúng chỗ thường tạo ra bộ test bền vững hơn.
