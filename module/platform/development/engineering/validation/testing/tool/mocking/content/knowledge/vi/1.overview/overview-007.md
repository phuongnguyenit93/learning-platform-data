# Bản đồ thuật ngữ: test double, stubbing, verification và spy

> **Tổng quan — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Trong unit test Java, *test double* giúp thay thế phụ thuộc để kiểm thử một đơn vị mã có kiểm soát. Bài này phân biệt **dummy, stub, fake, mock, spy**, rồi đặt **stubbing, argument matcher, verification và `ArgumentCaptor`** vào đúng vai trò của chúng trong Mockito. Mục tiêu là kiểm tra kết quả và tương tác quan trọng mà không khiến test dễ vỡ khi refactor.

## 1. Đọc bản đồ theo hai trục

Một **test double** là đối tượng được dùng thay cho một cộng tác viên (*collaborator*) thật của **SUT** (*system under test* — phần mã đang được kiểm thử). Ví dụ, khi test `CheckoutService`, ta có thể thay dịch vụ tra giá hoặc cổng gửi biên nhận để test không gọi cơ sở dữ liệu, mạng hay hệ thống bên ngoài.

Có hai nhóm thuật ngữ thường bị trộn lẫn:

| Câu hỏi | Thuật ngữ | Ý nghĩa |
| --- | --- | --- |
| **Ta dùng đối tượng thay thế kiểu nào?** | Dummy, stub, fake, mock, spy | Phân loại theo cách đối tượng thay thế tham gia bài test. |
| **Ta làm gì với đối tượng đó?** | Stubbing | Quy định phản hồi hoặc hành vi khi có lời gọi. |
| | Verification | Kiểm tra một tương tác đã xảy ra (hoặc không xảy ra). |
| | Argument matcher | Diễn tả điều kiện khớp của tham số trong stubbing/verification. |
| | `ArgumentCaptor` | Thu lại tham số của một lời gọi để khẳng định chi tiết sau đó. |

**Điểm cần nhớ:** `mock()` trong thư viện **Mockito** tạo một đối tượng có thể *vừa được stub, vừa được verify*. Trong cách phân loại test double kinh điển, từ *mock* thường nhấn mạnh việc kiểm tra tương tác. Vì vậy, “mock” có thể chỉ **một vai trò kiểm thử** hoặc **một đối tượng do API Mockito tạo ra**; cần nhìn theo ngữ cảnh.

## 2. Năm loại test double thường gặp

| Loại | Đặc trưng | Tình huống minh họa |
| --- | --- | --- |
| **Dummy** | Chỉ truyền vào cho đủ tham số; test không dùng hành vi của nó. | Truyền một đối tượng `AuditContext` không được nhánh đang test đọc đến. |
| **Stub** | Trả dữ liệu hoặc ném lỗi đã định sẵn để SUT đi qua một nhánh. | `catalog.priceOf("BOOK")` trả `125.00`. |
| **Fake** | Có triển khai hoạt động được nhưng đơn giản hơn bản thật, thường lưu trạng thái trong bộ nhớ. | `InMemoryUserRepository` dùng `Map` thay cơ sở dữ liệu. |
| **Mock** | Giúp quan sát/kiểm tra tương tác với cộng tác viên, thường theo kỳ vọng của test. | Xác nhận cổng gửi biên nhận được gọi đúng một lần. |
| **Spy** | Bọc hoặc sao chép trạng thái của đối tượng thật để mặc định gọi phương thức thật, đồng thời có thể stub/verify một số lời gọi. | Theo dõi `add()` trên danh sách thật hoặc chặn một phương thức tốn kém của đối tượng cũ. |

Các loại trên mô tả **mục đích sử dụng**, không phải năm lớp Java bắt buộc. Một đối tượng Mockito tạo bằng `mock(PriceCatalog.class)` có thể đóng vai trò *stub* nếu test chỉ cần nó trả giá. Khi test gọi `verify(...)` để xác nhận lời gọi, cùng đối tượng ấy đang được dùng cho kiểm tra tương tác.

**Chọn theo nhu cầu:** Cần dữ liệu phản hồi cố định thì dùng stub; cần một triển khai đơn giản có trạng thái thì cân nhắc fake; cần chứng minh một hiệu ứng qua cổng phụ thuộc thì dùng verification trên mock. Chỉ dùng spy khi thật sự cần phần lớn hành vi thật của đối tượng và hiểu những tác dụng phụ của nó.

## 3. Stubbing: sắp đặt trước khi chạy SUT

*Stubbing* trả lời câu hỏi: **“Nếu phụ thuộc được gọi như thế này, nó phản hồi thế nào?”** Với Mockito, hai cách quen thuộc là:

```java
PriceCatalog catalog = mock(PriceCatalog.class);

when(catalog.priceOf("BOOK"))
    .thenReturn(new BigDecimal("125.00"));

when(catalog.priceOf("UNKNOWN"))
    .thenThrow(new IllegalArgumentException("Unknown SKU"));
```

Ở đây `PriceCatalog` là giao diện phụ thuộc do ứng dụng định nghĩa; `when(...).thenReturn(...)` và `thenThrow(...)` là API của Mockito. Thiết lập này **không chứng minh** SUT đã gọi `priceOf`: nó chỉ chuẩn bị phản hồi *nếu* lời gọi khớp xảy ra. Không nên đặt quá nhiều stub không dùng đến; trong cấu hình *strict stubbing*, Mockito có thể báo `UnnecessaryStubbingException` khi test kết thúc.

Các mock thông thường chưa được stub trả giá trị mặc định phù hợp với kiểu trả về (chẳng hạn `false`, `0`, `null`, hoặc một giá trị rỗng cho một số kiểu tập hợp). Không nên coi giá trị mặc định là dữ liệu nghiệp vụ có chủ đích.

## 4. Verification: xác nhận tương tác có ý nghĩa

*Verification* trả lời câu hỏi khác: **“SUT có gọi cộng tác viên theo cách đã cam kết không?”**

```java
verify(receiptSender).send(any(Receipt.class));              // Mặc định đúng 1 lần
verify(receiptSender, times(2)).send(any(Receipt.class));   // Đúng 2 lần
verify(receiptSender, never()).send(any(Receipt.class));    // Không lần nào
```

Ba dòng minh họa **ba kỳ vọng ở các kịch bản test khác nhau**; không áp dụng đồng thời cho cùng một lần chạy SUT.

Verification chỉ phù hợp khi **tương tác chính là một phần của hành vi quan sát được**, ví dụ phải gửi biên nhận sau thanh toán, không được gửi thông báo khi dữ liệu không hợp lệ, hoặc phải ghi một sự kiện kiểm toán. Với phép tính thuần túy, ưu tiên `assertEquals` trên kết quả trả về thay vì xác nhận mọi phương thức nội bộ đã được gọi.

Phân biệt ba mệnh đề:

1. **Stubbing:** “Nếu tra giá `BOOK`, hãy trả `125.00`.”
2. **Assertion:** “Tổng tiền mà SUT trả về là `250.00`.”
3. **Verification:** “SUT đã gửi một biên nhận chứa tổng tiền đó.”

Ba mệnh đề có mục đích khác nhau. `when(...)` không thay thế cho `verify(...)`; `verify(...)` cũng không tự kiểm chứng kết quả nghiệp vụ nếu test không khẳng định dữ liệu liên quan.

## 5. Ví dụ Java hoàn chỉnh: stub đầu vào, assert đầu ra, verify hiệu ứng

Ví dụ dùng **JUnit 5** và **Mockito**. `CheckoutService` chỉ thực hiện phép tính và gửi biên nhận; giá đến từ `PriceCatalog`, việc gửi qua `ReceiptSender`. Cả hai là biên phụ thuộc mà unit test có thể thay thế.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

class CheckoutServiceTest {
    interface PriceCatalog {
        BigDecimal priceOf(String sku);
    }

    interface ReceiptSender {
        void send(Receipt receipt);
    }

    static final class Receipt {
        final String email;
        final BigDecimal total;

        Receipt(String email, BigDecimal total) {
            this.email = email;
            this.total = total;
        }
    }

    static final class CheckoutService {
        private final PriceCatalog catalog;
        private final ReceiptSender sender;

        CheckoutService(PriceCatalog catalog, ReceiptSender sender) {
            this.catalog = catalog;
            this.sender = sender;
        }

        BigDecimal checkout(String sku, int quantity, String email) {
            if (quantity <= 0) {
                throw new IllegalArgumentException("Quantity must be positive");
            }

            BigDecimal total = catalog.priceOf(sku)
                    .multiply(BigDecimal.valueOf(quantity));
            sender.send(new Receipt(email, total));
            return total;
        }
    }

    @Test
    void tinh_tong_tien_va_gui_bien_nhan() {
        // Arrange: thay hai phụ thuộc và stub giá.
        PriceCatalog catalog = mock(PriceCatalog.class);
        ReceiptSender sender = mock(ReceiptSender.class);
        when(catalog.priceOf("BOOK"))
                .thenReturn(new BigDecimal("125.00"));
        CheckoutService sut = new CheckoutService(catalog, sender);

        // Act: gọi đúng hành vi công khai đang kiểm thử.
        BigDecimal total = sut.checkout("BOOK", 2, "a@example.com");

        // Assert: kiểm tra kết quả nghiệp vụ.
        assertEquals(new BigDecimal("250.00"), total);

        // Verify + capture: kiểm tra biên nhận thực sự được gửi.
        ArgumentCaptor<Receipt> captor = ArgumentCaptor.forClass(Receipt.class);
        verify(sender).send(captor.capture());
        assertEquals("a@example.com", captor.getValue().email);
        assertEquals(new BigDecimal("250.00"), captor.getValue().total);
    }
}
```

Đoạn test trên không truy cập dịch vụ thật. Nó cô lập phép tính khỏi nguồn dữ liệu và hệ thống gửi biên nhận; chỉ kiểm tra **một tương tác có ý nghĩa** là lời gọi gửi biên nhận. `ArgumentCaptor` có ích ở đây vì `Receipt` là dữ liệu được SUT tự tạo bên trong. Test kiểm tra nội dung của nó mà không phụ thuộc vào cách SUT xây dựng đối tượng qua các bước trung gian.

## 6. Argument matcher và `ArgumentCaptor` khác nhau thế nào?

**Argument matcher** đưa ra điều kiện khớp *ngay khi khai báo stubbing/verification*:

```java
when(catalog.priceOf(anyString()))
    .thenReturn(new BigDecimal("125.00"));

verify(sender).send(argThat(receipt ->
    "a@example.com".equals(receipt.email)
        && receipt.total.compareTo(new BigDecimal("250.00")) == 0
));
```

**`ArgumentCaptor`** phù hợp khi cần lấy đối số để thực hiện nhiều assertion rõ ràng sau lời gọi `verify`:

```java
ArgumentCaptor<Receipt> captor = ArgumentCaptor.forClass(Receipt.class);
verify(sender).send(captor.capture());
assertEquals("a@example.com", captor.getValue().email);
```

Quy tắc quan trọng của Mockito: **nếu dùng matcher cho một tham số trong cùng lời gọi, mọi tham số của lời gọi ấy phải được biểu diễn bằng matcher**. Ví dụ `verify(port).send(eq("a@example.com"), anyString())` hợp lệ với phương thức có hai tham số `String`; `verify(port).send("a@example.com", anyString())` không hợp lệ. `anyString()` chỉ khớp chuỗi không `null`; nếu `null` là trường hợp cần test, hãy nêu điều kiện đó tường minh bằng `isNull()` hoặc matcher phù hợp.

Không cần dùng `ArgumentCaptor` cho mọi đối số. Nếu chỉ cần khẳng định một giá trị đơn giản, `verify(port).send(eq(expected))` hoặc `argThat(...)` thường dễ đọc hơn.

## 7. Spy: hành vi thật mặc định, nhưng có thể can thiệp

Khác với `mock(...)`, một **Mockito spy** mặc định gọi phương thức thật nếu phương thức ấy chưa được stub. Điều này hữu ích khi muốn quan sát một đối tượng thật hoặc thay một phần hành vi khó kiểm soát.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

import java.util.ArrayList;
import java.util.List;

List<String> spyList = spy(new ArrayList<String>());

// An toàn khi muốn stub get(0) trên danh sách đang rỗng:
doReturn("demo").when(spyList).get(0);
assertEquals("demo", spyList.get(0));

spyList.add("real");                  // add() thật: thay đổi danh sách
assertEquals(1, spyList.size());      // size() thật
verify(spyList).add("real");         // spy cũng theo dõi tương tác
```

Với spy, cách viết `when(spyList.get(0)).thenReturn("demo")` sẽ **gọi `get(0)` thật trong quá trình thiết lập stub** và gây `IndexOutOfBoundsException` khi danh sách rỗng. `doReturn(...).when(spy)...` tránh lời gọi thật ở thời điểm thiết lập. Đây là khác biệt thực hành quan trọng giữa việc stub mock thông thường và stub spy.

Spy có thể làm test khó đoán nếu phương thức thật ghi file, gửi request, thay trạng thái hoặc phụ thuộc thời gian. Mockito cũng thường tạo spy dựa trên trạng thái của đối tượng tại lúc tạo; đừng mặc định mọi thay đổi trên tham chiếu gốc sẽ tự phản ánh lên spy. Ưu tiên kiểm thử đối tượng thật trực tiếp nếu không cần can thiệp; nếu phụ thuộc khó tách, cân nhắc cải thiện thiết kế để có thể inject giao diện.

## 8. Cách chọn và tránh test dễ vỡ

| Nhu cầu thực tế | Cách tiếp cận phù hợp | Điều nên tránh |
| --- | --- | --- |
| Cung cấp dữ liệu đầu vào cho SUT | Stub hành vi phụ thuộc bằng `when(...).thenReturn(...)`. | Stub mọi phương thức “phòng khi cần”. |
| Cần kho dữ liệu đơn giản, có thể ghi/đọc | Fake trong bộ nhớ, ví dụ repository dùng `Map`. | Nhầm fake với kiểm thử tích hợp cơ sở dữ liệu thật. |
| Cần biết có gửi thông báo hay không | `verify(sender)` trên lời gọi gửi quan trọng. | Verify từng lời gọi tra cứu, biến đổi hoặc helper nội bộ. |
| Cần kiểm tra nội dung đối tượng được gửi | `ArgumentCaptor` hoặc `argThat`. | So sánh cả đồ thị đối tượng không liên quan tới yêu cầu nghiệp vụ. |
| Cần giữ một phần hành vi đối tượng thật | Spy có kiểm soát; cân nhắc `doReturn` khi stub. | Spy SUT chỉ để can thiệp phương thức nội bộ, khiến test lệ thuộc triển khai. |

Một số nguyên tắc giúp test bền hơn khi refactor:

- Dùng mô hình **Arrange – Act – Assert**: sắp đặt đầu vào, gọi một hành vi, kiểm tra kết quả và hiệu ứng cần thiết. Có thể đặt `verify` trong phần Assert.
- Ưu tiên **state/output assertions** cho logic tính toán; verify **boundary interactions** khi đó là hợp đồng nghiệp vụ (gửi email, thanh toán, ghi sự kiện...).
- Mặc định `verify(mock).call(...)` đã nghĩa là **đúng một lần**; chỉ dùng `times(...)`, `never()` khi số lần hay việc không gọi có ý nghĩa.
- Tránh dùng `verifyNoMoreInteractions(...)` khắp nơi: một refactor hợp lệ thêm lời gọi nội bộ có thể làm test gãy dù hành vi đối với người dùng không thay đổi.
- Mock các **phụ thuộc của SUT**, giữ SUT là đối tượng thật; tránh test dựa vào thứ tự lời gọi trừ khi thứ tự là yêu cầu nghiệp vụ.

### Tự kiểm tra cách hiểu

1. Nếu test tạo `mock(PriceCatalog.class)`, cấu hình `when(...).thenReturn(...)` nhưng không gọi `verify`, đối tượng ấy đang đảm nhiệm vai trò gì? **Stub**.
2. Nếu test cần chắc chắn *không gửi* biên nhận khi số lượng âm, dùng thao tác nào? **Verification**, chẳng hạn `verify(sender, never()).send(any(Receipt.class))`, sau khi đã gọi nhánh tương ứng.
3. Vì sao `when(spy.get(0)).thenReturn(...)` có thể thất bại trước khi SUT chạy? **Vì lời gọi thật diễn ra lúc thiết lập stub**; cân nhắc `doReturn(...).when(spy)...`.
4. Nếu đổi thuật toán tính tổng nhưng tổng tiền và biên nhận vẫn đúng, test tốt có nên thất bại? **Không**: test nên bám vào kết quả và tương tác có ý nghĩa, thay vì chi tiết triển khai.

**Ghi nhớ:** *Test double* là đối tượng thay thế; *stubbing* quyết định nó trả gì; *verification* xác nhận SUT đã tương tác ra sao; *argument matcher* mô tả điều kiện khớp; *ArgumentCaptor* lấy dữ liệu của lời gọi; *spy* cho phép quan sát/can thiệp một phần trên hành vi thật. Hiểu đúng vai trò từng công cụ là bước đầu để dùng Mockito hiệu quả và viết unit test ít giòn.
