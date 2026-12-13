# Không dùng matcher như giá trị dữ liệu ngoài ngữ cảnh Mockito

Trong Mockito, các hàm `any()`, `anyString()`, `anyInt()`, `eq(...)`, `argThat(...)` và `isNull()` **không tạo dữ liệu kiểm thử**. Chúng đăng ký điều kiện đối sánh tham số để Mockito sử dụng khi **stubbing** hoặc **verification**. Giá trị Java mà một matcher trả về chỉ là giá trị giả tạm thời để biểu thức gọi phương thức có thể biên dịch.

Đó là lý do code như `String sku = anyString();` hoặc `assertEquals(eq("SKU-7"), actualSku)` rất dễ sai: ta đang mang một công cụ mô tả cách *khớp lời gọi mock* sang nơi cần *giá trị dữ liệu thực*. Đôi khi lỗi xuất hiện ngay với `InvalidUseOfMatchersException`, đôi khi ứng dụng nhận `null`/`0` ngoài ý muốn hoặc việc stubbing trở nên khó chẩn đoán.

Bài học thuộc chương **Đối sánh tham số** của module test double và Mockito trên Java. Mục tiêu là xác định đúng vị trí của matcher, phân biệt matcher với dữ liệu, biết sửa các cách dùng sai, và giữ unit test tập trung vào hành vi nghiệp vụ thay vì phụ thuộc quá mức vào tương tác nội bộ.

## 1. Matcher là quy tắc đối sánh, không phải giá trị đầu vào

Xét một cộng tác viên:

~~~java
interface InventoryPort {
    boolean reserve(String sku, int quantity);
}
~~~

Khi viết:

~~~java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;

// inventory là Mockito mock của InventoryPort.
when(inventory.reserve(eq("SKU-7"), anyInt())).thenReturn(true);
~~~

ta đang nói với Mockito: *nếu mock `inventory` nhận lời gọi `reserve` có SKU bằng `"SKU-7"` và số lượng là số nguyên bất kỳ, hãy trả `true`*.

**Điều thực sự xảy ra**:

1. `eq("SKU-7")` đăng ký điều kiện so khớp bằng giá trị `"SKU-7"`.
2. `anyInt()` đăng ký điều kiện khớp tham số kiểu `int`.
3. Các matcher trả về giá trị giả tạm thời (thường là `null` hoặc giá trị mặc định theo kiểu) để Java có thể gọi `inventory.reserve(...)` trong biểu thức.
4. Mockito nhận các matcher đã đăng ký và gắn chúng với lời gọi mock đang được cấu hình. Khi SUT gọi mock về sau, Mockito đánh giá điều kiện khớp để chọn stub.

Không nên phụ thuộc vào **giá trị giả** được trả về ở bước 3. Chẳng hạn `eq("SKU-7")` không có nghĩa biểu thức Java sẽ trả lại chuỗi `"SKU-7"`. Vai trò của nó là *đăng ký phép so sánh*, không phải sao chép chuỗi đầu vào.

~~~mermaid
flowchart LR
    A["eq / any / argThat"] --> B["Đăng ký quy tắc đối sánh"]
    A --> C["Trả giá trị giả tạm thời<br/>cho Java expression"]
    B --> D["Mockito stubbing / verification"]
    D --> E["So khớp lời gọi trên mock"]
    C -. "Không dùng làm dữ liệu" .-> F["SUT / object thật / assertion"]
~~~

Các matcher của Mockito được ghi nhận qua trạng thái xử lý lời gọi của Mockito, thay vì được truyền thành một đối tượng matcher như tham số nghiệp vụ. Vì vậy việc gọi matcher ở ngoài thời điểm Mockito mong đợi có thể để lại một matcher chưa được tiêu thụ và làm lỗi xuất hiện ở **lời gọi Mockito sau đó**.

## 2. Những ngữ cảnh đúng để sử dụng matcher

Hãy dùng matcher **ngay trong danh sách đối số của lời gọi mock** mà Mockito đang stub hoặc xác minh.

| Ngữ cảnh | Ví dụ hợp lệ | Matcher làm gì? |
| --- | --- | --- |
| Stubbing trả giá trị | `when(inventory.reserve(eq("SKU-7"), anyInt())).thenReturn(true)` | Quy định lời gọi nào nhận `true`. |
| Verification | `verify(inventory).reserve(eq("SKU-7"), anyInt())` | Xác minh đã có lời gọi khớp. |
| Stubbing kiểu `doReturn` / `doThrow` | `doReturn(true).when(inventory).reserve(eq("SKU-7"), anyInt())` | Khớp lời gọi ngay sau `when(mock)`. |
| BDDMockito | `given(inventory.reserve(eq("SKU-7"), anyInt())).willReturn(true)` | Đặt điều kiện Given cho mock. |
| BDD verification | `then(inventory).should().reserve(eq("SKU-7"), anyInt())` | Xác minh lời gọi theo phong cách Then. |
| Captor ở verification | `verify(writer).save(captor.capture())` | `capture()` đăng ký việc thu đối số thật. |

Ví dụ đầy đủ về các import cần thiết cho cách viết thường:

~~~java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
~~~

Các lời gọi trong bảng là **những lựa chọn minh họa độc lập**, không phải yêu cầu cấu hình và verify tất cả cho một tương tác. Dùng matcher khi cần một điều kiện đủ linh hoạt; nếu một đối số cụ thể đã diễn đạt rõ yêu cầu thì có thể dùng literal trực tiếp:

~~~java
when(inventory.reserve("SKU-7", 2)).thenReturn(true);
verify(inventory).reserve("SKU-7", 2);
~~~

Ở ví dụ này **không cần matcher nào**. Mockito vẫn so sánh các đối số thường theo giá trị (thông qua `equals` hoặc xử lý thích hợp cho kiểu tham số).

## 3. Ví dụ unit test đúng: dữ liệu thật đi vào SUT, matcher nằm ở ranh giới mock

Ta xây dựng một service đặt hàng đơn giản. Service kiểm tra đầu vào, giữ hàng trong kho, rồi lưu đơn khi thành công.

~~~java
import java.util.Objects;

record Purchase(String orderId, String sku, int quantity) {}

interface InventoryPort {
    boolean reserve(String sku, int quantity);
}

interface PurchaseWriter {
    void save(Purchase purchase);
}

final class PurchaseService {
    private final InventoryPort inventory;
    private final PurchaseWriter writer;

    PurchaseService(InventoryPort inventory, PurchaseWriter writer) {
        this.inventory = Objects.requireNonNull(inventory);
        this.writer = Objects.requireNonNull(writer);
    }

    boolean place(Purchase purchase) {
        Objects.requireNonNull(purchase);
        if (purchase.quantity() <= 0) {
            throw new IllegalArgumentException("Số lượng phải dương");
        }
        if (!inventory.reserve(purchase.sku(), purchase.quantity())) {
            return false;
        }
        writer.save(purchase);
        return true;
    }
}
~~~

Unit test cô lập hai phụ thuộc trực tiếp `InventoryPort` và `PurchaseWriter` bằng Mockito; bản thân `Purchase` là dữ liệu thật, còn `PurchaseService` là SUT thật.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PurchaseServiceTest {
    @Mock InventoryPort inventory;
    @Mock PurchaseWriter writer;

    @Test
    void giuHangThanhCongThiLuuDungDon() {
        // Given: một đối tượng dữ liệu thật.
        Purchase purchase = new Purchase("O-17", "SKU-7", 2);
        when(inventory.reserve(eq("SKU-7"), anyInt()))
            .thenReturn(true);

        // When: SUT nhận dữ liệu thật, không nhận matcher.
        boolean accepted = new PurchaseService(inventory, writer)
            .place(purchase);

        // Then: kết quả và tác động nghiệp vụ.
        assertTrue(accepted);
        ArgumentCaptor<Purchase> saved =
            ArgumentCaptor.forClass(Purchase.class);
        verify(writer).save(saved.capture());
        assertEquals(purchase, saved.getValue());
    }

    @Test
    void hetHangThiKhongLuuDon() {
        Purchase purchase = new Purchase("O-18", "SKU-8", 3);
        when(inventory.reserve("SKU-8", 3)).thenReturn(false);

        boolean accepted = new PurchaseService(inventory, writer)
            .place(purchase);

        assertFalse(accepted);
        verify(writer, never()).save(any(Purchase.class));
    }
}
~~~

Trong test đầu, `eq("SKU-7")` và `anyInt()` chỉ tồn tại bên trong lời gọi mock của `when(...)`. `purchase` được tạo bằng constructor với **giá trị thật**, không lấy từ matcher. `ArgumentCaptor.capture()` được dùng trong `verify(writer).save(...)`; sau khi verification thành công, `saved.getValue()` trả về đối tượng thật đã đi qua ranh giới để assertion kiểm tra.

Ở test thứ hai, `any(Purchase.class)` thuộc lời gọi `verify(...)` và diễn đạt quy tắc “không được có lệnh lưu đơn”. Đây là tương tác đáng kiểm tra vì nghiệp vụ cấm lưu khi hết hàng. Việc dùng matcher không buộc ta verify mọi lần đọc dữ liệu nội bộ.

## 4. Những cách dùng sai: matcher bị biến thành “dữ liệu”

Các đoạn trong mục này là **ví dụ cố ý sai**, chỉ để nhận diện lỗi. Không nên đưa chúng vào bộ test chạy thật.

### Sai 1: gán matcher cho biến dữ liệu

~~~java
import static org.mockito.ArgumentMatchers.anyString;

// SAI: anyString() không tạo một SKU hợp lệ.
String sku = anyString();

Purchase purchase = new Purchase("O-19", sku, 2);
// sku có thể chỉ là giá trị giả; matcher vừa bị đăng ký ngoài Mockito.
~~~

Một biến tên `sku` cần giá trị SKU thật, chẳng hạn `"SKU-7"`. Matcher không phải bộ sinh test data, vì vậy ngay cả khi đoạn trên tình cờ chạy mà chưa báo lỗi, ý nghĩa của test cũng đã bị sai.

**Đúng:**

~~~java
String sku = "SKU-7";
Purchase purchase = new Purchase("O-19", sku, 2);

when(inventory.reserve(eq(sku), anyInt())).thenReturn(true);
~~~

Lưu ý `eq(sku)` nằm trong lời gọi mock khi stubbing; `sku` vẫn là chuỗi thật dùng để dựng dữ liệu.

### Sai 2: truyền matcher cho phương thức thật của SUT

~~~java
// SAI: place(...) là phương thức thật của PurchaseService.
// any(Purchase.class) chỉ trả giá trị giả tạm thời.
boolean accepted = service.place(
    org.mockito.ArgumentMatchers.any(Purchase.class)
);
~~~

Service có thể nhận `null` rồi ném `NullPointerException`; matcher còn bị đăng ký không đúng chỗ và khiến lời gọi Mockito tiếp theo bị lỗi. **Muốn gọi SUT, hãy truyền `new Purchase(...)` hoặc một fixture thật**:

~~~java
Purchase input = new Purchase("O-20", "SKU-7", 2);
boolean accepted = service.place(input);
~~~

### Sai 3: dùng `eq(...)` để tạo đối số kỳ vọng trong assertion

~~~java
// SAI: eq(...) không trả lại dữ liệu kỳ vọng để so sánh.
assertEquals(
    org.mockito.ArgumentMatchers.eq("SKU-7"),
    actualSku
);
~~~

`assertEquals` của JUnit cần một giá trị kỳ vọng thật. **Đúng:**

~~~java
assertEquals("SKU-7", actualSku);
~~~

Tương tự, `assertTrue(anyInt() > 0)` không kiểm tra kết quả nghiệp vụ; nó chỉ đánh giá một giá trị giả và đăng ký matcher sai ngữ cảnh.

### Sai 4: đặt matcher vào `thenReturn(...)`

~~~java
// SAI: thenReturn(...) cần giá trị trả về thật.
when(customerPort.findName("C-7"))
    .thenReturn(org.mockito.ArgumentMatchers.anyString());
~~~

`thenReturn(...)` không nhận “quy tắc khớp giá trị trả về”. `anyString()` chỉ có ý nghĩa ở **đối số của lời gọi mock** trong stubbing/verification. Để mô phỏng tên khách hàng, dùng chuỗi dữ liệu thật:

~~~java
when(customerPort.findName("C-7")).thenReturn("An");
~~~

`customerPort` ở hai đoạn trên là mock của interface minh họa `CustomerPort` có phương thức `String findName(String customerId)`. Những đoạn này diễn giải sai/đúng về API, không phải một test Java độc lập đầy đủ.

### Sai 5: tính toán hoặc xây dựng fixture bằng matcher

~~~java
// SAI: matcher không phải giá trị số lượng.
int quantity = org.mockito.ArgumentMatchers.anyInt();

// SAI: tạo dữ liệu nghiệp vụ bằng matcher.
Purchase input = new Purchase(
    "O-21",
    org.mockito.ArgumentMatchers.anyString(),
    quantity
);
~~~

`anyInt()` thường trả `0` làm giá trị tạm và `anyString()` cũng không cung cấp SKU thực. Test có thể rơi vào nhánh kiểm tra input sai và sinh ra lỗi khó hiểu. **Đúng:** dùng `int quantity = 2; String sku = "SKU-7";`, rồi đặt matcher trong `when` hoặc `verify` khi thật sự cần so khớp linh hoạt.

## 5. Vì sao lỗi đôi khi xuất hiện ở dòng khác?

Mockito lưu các matcher được đăng ký để dùng cho **lời gọi mock tiếp theo trong ngữ cảnh stubbing/verification**. Một matcher được gọi sớm ngoài ngữ cảnh có thể chưa được tiêu thụ ngay, khiến Mockito phát hiện lỗi khi test thực hiện `mock(...)`, `when(...)` hoặc `verify(...)` sau đó.

Thông báo thường gặp:

~~~text
org.mockito.exceptions.misusing.InvalidUseOfMatchersException:
Misplaced or misused argument matcher detected here
~~~

Hoặc khi số matcher không khớp số tham số:

~~~text
Invalid use of argument matchers!
2 matchers expected, 1 recorded
~~~

Các thông điệp là ví dụ về **dạng lỗi**; wording và vị trí stack trace có thể khác theo phiên bản Mockito.

Một lỗi nền tảng khác là dùng matcher cho một đối số nhưng để literal ở đối số còn lại của cùng lời gọi mock:

~~~java
// SAI: anyInt() là matcher, "SKU-7" là literal.
when(inventory.reserve("SKU-7", anyInt())).thenReturn(true);
~~~

Khi một lời gọi mock dùng bất kỳ matcher nào, **tất cả các đối số trong cùng lời gọi đó** cần dùng matcher. Viết:

~~~java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;

// ĐÚNG: cả hai đối số là matcher.
when(inventory.reserve(eq("SKU-7"), anyInt()))
    .thenReturn(true);
~~~

Hoặc **không dùng matcher nào** khi muốn khớp chính xác cả hai giá trị:

~~~java
when(inventory.reserve("SKU-7", 2)).thenReturn(true);
~~~

Không cần bọc mọi literal bằng `eq(...)` nếu không có matcher nào khác trong lời gọi đó.

### Các điểm phân biệt khi chẩn đoán

| Triệu chứng | Nguồn gốc thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `InvalidUseOfMatchersException` với *misplaced matcher* | Matcher đã gọi ngoài stubbing/verification hoặc thừa trên luồng Mockito | Tìm `any/eq/argThat` trong chỗ tạo fixture, assertion, gọi SUT hoặc `thenReturn`. |
| “N matchers expected, M recorded” | Trộn matcher và literal trong cùng lời gọi hoặc matcher bị đăng ký sai chỗ | Dùng `eq(...)` cho các đối số literal khi đã có matcher. |
| SUT nhận `null` hoặc `0` bất thường | Đưa giá trị giả do matcher trả về vào method thật | Truy vết chỗ dữ liệu đầu vào được tạo và thay bằng giá trị thật. |
| `UnnecessaryStubbingException` | Test không dùng stub đã khai báo | Kiểm tra nhánh chạy và xóa stub dư; không tự động quy lỗi cho matcher. |
| `PotentialStubbingProblem` trong strict stubbing | Lời gọi mock thực tế khác điều kiện stub ở một tình huống nghi ngờ sai cấu hình | So giá trị thật đi qua SUT với điều kiện `eq/argThat`; tránh nới matcher vô tội vạ. |
| Test chỉ assert mock trả giá trị đã stub | Test không chạy SUT thật | Thêm bước Act gọi service và assert hành vi công khai. |

Việc test thất bại có thể do **sai matcher**, **sai đối số thật**, **sai mock instance**, hoặc **logic SUT**. Đọc lỗi cùng dữ liệu đầu vào giúp phân biệt các nguyên nhân, thay vì vội tắt strict stubbing hay thêm `lenient()`.

## 6. `any()`, `anyString()`, `eq(...)` và `null` không thay nhau tùy tiện

Chọn matcher cũng là chọn một phần hợp đồng đối số. Khi đã đặt nó đúng ngữ cảnh Mockito, cần biết nó khớp gì.

| Matcher | Ý nghĩa thường dùng | Lưu ý |
| --- | --- | --- |
| `any()` | Khớp bất kỳ đối số tham chiếu, kể cả `null`. | Giá trị Java trả ra không phải object test thật; đôi lúc phải chỉ rõ kiểu để Java chọn overload. |
| `anyString()` | Khớp một `String` không null. | Không khớp `null`. |
| `anyInt()` | Khớp tham số số nguyên thích hợp. | Không dùng để sinh số bất kỳ cho dữ liệu test. |
| `any(Purchase.class)` | Khớp một `Purchase` không null. | Không khớp `null`; giới hạn theo kiểu. |
| `eq("SKU-7")` | Khớp giá trị có `equals` tương đương `"SKU-7"`. | Giá trị Java trả ra chỉ là dummy, không thay literal dùng trong assertion. |
| `isNull()` / `isNull(String.class)` | Khớp `null`. | Dạng có kiểu giúp giải quyết overload. |
| `argThat(predicate)` | Khớp đối số kiểu tham chiếu thỏa predicate. | Chỉ dùng trong lời gọi Mockito; predicate nên rõ ràng, không gây tác dụng ngoài. |
| `intThat(predicate)` | Khớp tham số nguyên thủy `int` theo predicate. | Trả giá trị giả kiểu `int`, tránh unboxing `null` của `argThat(...)`. |

Ví dụ kiểm tra SKU và quantity trong một lời gọi mock:

~~~java
import static org.mockito.ArgumentMatchers.intThat;
import static org.mockito.ArgumentMatchers.eq;

when(inventory.reserve(
    eq("SKU-7"),
    intThat(quantity -> quantity > 0 && quantity <= 5)
)).thenReturn(true);
~~~

`intThat(...)` mô tả **quy tắc** (số lượng từ 1 đến 5). Đây không phải công cụ tạo số lượng hợp lệ cho `new Purchase(...)`. Với tham số primitive `int`, nên dùng `intThat(...)` thay vì `argThat(...)`: matcher generic có thể trả `null` và gây `NullPointerException` khi Java unbox sang `int` ngay ở bước cấu hình. Nếu test cần kiểm chứng số lượng thực được truyền, có thể xác minh với `verify(...)` hoặc dùng `ArgumentCaptor` thay vì viết matcher predicate ngày càng phức tạp.

## 7. `ArgumentCaptor.capture()` cũng cần đúng ngữ cảnh

`ArgumentCaptor` thu dữ liệu đã đi vào lời gọi mock. `capture()` thực chất tham gia cơ chế matcher của Mockito, nên cũng không nên dùng như một hàm trả dữ liệu chung.

**Đúng:**

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import org.mockito.ArgumentCaptor;

ArgumentCaptor<Purchase> captor =
    ArgumentCaptor.forClass(Purchase.class);

verify(writer).save(captor.capture()); // capture trong verification
Purchase actualSaved = captor.getValue();
assertEquals(new Purchase("O-17", "SKU-7", 2), actualSaved);
~~~

**Sai:**

~~~java
// SAI: capture() không cung cấp một Purchase thật để gọi SUT.
Purchase input = captor.capture();
// service.place(input);  // truyền giá trị giả và đăng ký matcher sai chỗ
~~~

Dùng `captor.getValue()` **sau khi** verification đã đi qua lời gọi cần capture. Nếu lời gọi chưa xảy ra, `getValue()` không thể cung cấp dữ liệu mong muốn. Captor thường phù hợp khi SUT **tạo một đối tượng mới bên trong** và test cần kiểm tra thông tin được gửi tới cộng tác viên; khi chỉ cần kiểm tra một đối tượng đã biết, `verify(writer).save(expectedPurchase)` có thể đơn giản hơn.

## 8. Trường hợp spy: matcher vẫn chỉ thuộc lời gọi Mockito

Spy giữ hành vi thật của đối tượng trừ phần được stub. Cú pháp dưới đây có thể chạy method thật **ngay lúc cấu hình**:

~~~java
// Với spy, lời gọi trong when(...) có thể chạy code thật.
// when(spyPort.lookup(anyString())).thenReturn("stub");
~~~

Nếu method thật không chấp nhận giá trị giả mà matcher cung cấp (ví dụ `null`), việc cấu hình có thể ném lỗi trước khi Act chạy. Khi cần chặn hành vi thật tại thời điểm cấu hình, dùng:

~~~java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doReturn;

doReturn("stub")
    .when(spyPort)
    .lookup(anyString());
~~~

`spyPort` ở đây là một spy đã được tạo từ interface/implementation minh họa có method `String lookup(String key)`. Matcher vẫn xuất hiện **bên trong lời gọi Mockito** (`.when(spyPort).lookup(anyString())`); `"stub"` là **dữ liệu trả về thật** được truyền cho `doReturn`. Lưu ý spy có thể thực hiện I/O ở các lời gọi khác, vì thế một interface mock thường dễ cô lập hơn cho unit test service.

## 9. Bài tập: tìm và sửa matcher sai vị trí

Đọc ví dụ sau. Giả sử `inventory`, `writer` đều là Mockito mock và `service` là `PurchaseService` thật:

~~~java
// Ví dụ CỐ Ý SAI — không chạy như test hoàn chỉnh.
String sku = anyString();                          // A
int quantity = anyInt();                           // B
Purchase purchase = new Purchase("O-90", sku, quantity);
when(inventory.reserve(sku, quantity)).thenReturn(true); // C
boolean accepted = service.place(purchase);        // D
assertEquals(eq(true), accepted);                   // E
verify(writer).save(any(Purchase.class));          // F
~~~

**Câu hỏi:**

1. Các dòng A và B sai ở đâu? Việc đưa `sku` và `quantity` vào `Purchase` có thể tạo lỗi nào?
2. Ở C, có thể dùng giá trị thật hay cần matcher? Nếu muốn khớp đúng SKU nhưng bất kỳ số lượng dương từ 1 đến 5 thì viết thế nào?
3. Ở D, tại sao phải truyền một `Purchase` thật thay vì `any(Purchase.class)`?
4. Ở E, dùng assertion nào phù hợp?
5. Ở F, `any(Purchase.class)` đã đặt đúng ngữ cảnh chưa? Có cần verify thao tác lưu đơn trong mọi test không?

**Gợi ý sửa:**

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.intThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

String sku = "SKU-7";
int quantity = 2;
Purchase purchase = new Purchase("O-90", sku, quantity);

when(inventory.reserve(
    eq(sku),
    intThat(q -> q > 0 && q <= 5)
)).thenReturn(true);

boolean accepted = service.place(purchase);

assertTrue(accepted);
verify(writer).save(purchase);
~~~

Matcher giờ chỉ được dùng ở nơi Mockito đang stubbing. Phần tạo đơn và gọi SUT dùng giá trị thật. `verify(writer).save(purchase)` không cần matcher vì đã có đối tượng kỳ vọng cụ thể; chỉ giữ verification này khi yêu cầu nghiệp vụ của test cần xác nhận có lưu đúng đơn.

## 10. Quy trình chẩn đoán khi matcher gây lỗi

1. **Đọc vị trí matcher xuất hiện.** `any/eq/argThat/isNull/capture` có nằm trong lời gọi mock của `when`, `verify`, `doReturn` hay BDDMockito không?
2. **Truy vết dữ liệu vào SUT.** Constructor, fixture, assertion hoặc method thật có đang nhận kết quả của matcher thay vì giá trị thật không?
3. **Kiểm tra số đối số được khớp.** Nếu một đối số của cùng lời gọi mock dùng matcher, các đối số còn lại phải dùng matcher (ví dụ `eq(...)`).
4. **Kiểm tra kiểu và null.** `anyString()` không khớp `null`; `any()` có thể khớp `null` và đôi khi cần type witness khi có overload.
5. **Xác nhận đúng instance mock.** Stub trên mock A không áp dụng cho mock B dù hai mock cùng interface.
6. **Đọc lỗi nghiêm ngặt riêng biệt.** `UnnecessaryStubbingException` hay `PotentialStubbingProblem` có thể phản ánh nhánh SUT khác kỳ vọng; đừng đồng nhất với `InvalidUseOfMatchersException`.
7. **Ưu tiên kết quả công khai.** Assertion trên đầu ra của SUT là bằng chứng chính; chỉ verify những tác động thuộc hợp đồng nghiệp vụ.

### Checklist trước khi hoàn tất bài test

- Mọi `Purchase`/`String`/`int` dùng làm dữ liệu test đều là giá trị thật?
- Không gán trực tiếp `any(...)`, `eq(...)` hoặc `argThat(...)` cho biến dữ liệu?
- Không dùng matcher để tạo fixture, truyền vào SUT thật, tính toán hoặc viết assertion?
- `thenReturn(...)` chứa giá trị trả về thật, không chứa matcher?
- Mỗi matcher nằm đúng trong lời gọi mock đang stubbing/verification?
- Khi trộn đối số, các giá trị literal đã được bọc bằng `eq(...)` nếu cùng lời gọi có matcher?
- `ArgumentCaptor.capture()` chỉ được sử dụng trong ngữ cảnh Mockito phù hợp và `getValue()` được đọc sau khi capture?
- Test có gọi SUT thật và xác nhận kết quả/tác động cần thiết mà không verify mọi chi tiết nội bộ?

**Ghi nhớ:** Matcher của Mockito mô tả **tham số nào được coi là khớp** với lời gọi trên mock. Nó **không phải dữ liệu kiểm thử**, không dùng để tạo đối tượng thật, truyền vào service, làm giá trị `thenReturn` hoặc làm kết quả kỳ vọng của assertion. Hãy giữ dữ liệu thật trong Arrange và Act, đặt matcher ngay tại ranh giới stubbing/verification, và dùng `ArgumentCaptor` khi cần quan sát đối số thực tế. Cách tách bạch này giúp unit test Java chính xác hơn và ít vỡ khi refactor.

