# Stub: cung cấp dữ liệu đầu vào gián tiếp cho tình huống kiểm thử

## 1. Stub giải quyết vấn đề gì?

Khi kiểm thử một lớp Java, ta thường chỉ muốn đánh giá **quy tắc của lớp đang được kiểm thử** (system under test, viết tắt là SUT). Tuy nhiên, lớp đó có thể phải gọi một thành phần khác để lấy giá sản phẩm, tồn kho, tỷ giá hoặc dữ liệu từ dịch vụ bên ngoài. Nếu dùng thành phần thật, kết quả test có thể phụ thuộc mạng, cơ sở dữ liệu, thời điểm chạy hoặc dữ liệu đang thay đổi.

**Stub** là một loại *test double* thay thế thành phần phụ thuộc và **trả về dữ liệu đã được sắp đặt trước** khi SUT gọi nó. Stub cho phép test điều khiển dữ liệu đi **vào SUT qua lời gọi đến phụ thuộc**, thay vì chỉ điều khiển tham số truyền trực tiếp vào phương thức cần kiểm thử.

Ví dụ, lời gọi `totalVnd("BOOK-1", 3)` nhận `"BOOK-1"` và `3` làm **đầu vào trực tiếp**. Giá `100_000` được lấy bằng lời gọi `priceLookup.unitPriceVnd("BOOK-1")` là **đầu vào gián tiếp**. Trong unit test, stub có thể chủ động cung cấp giá `100_000` mà không cần một hệ thống báo giá thật.

```mermaid
flowchart LR
    T[JUnit test] -->|SKU và số lượng| S[CartTotalService - SUT]
    S -->|unitPriceVnd\(SKU\)| D[PriceLookup stub]
    D -->|Giá cố định 100.000đ| S
    S -->|Tổng tiền sau quy tắc giảm giá| T
```

Stub đặc biệt hữu ích khi cần chủ động tái hiện các trường hợp hiếm gặp, như dữ liệu bị thiếu, giá không hợp lệ hoặc phụ thuộc báo lỗi. Nhờ đó, mỗi tình huống có thể được chạy nhanh, lặp lại và độc lập với hạ tầng.

## 2. Ví dụ Java: đặt giá trả về để kiểm thử quy tắc tính tiền

Giả sử giỏ hàng áp dụng quy tắc: mua **từ 3 sản phẩm cùng loại** được giảm **10%** trên thành tiền. Giá đơn vị do một cổng tra cứu cung cấp; việc tra giá có thể được thực hiện bằng HTTP hoặc cơ sở dữ liệu trong hệ thống thật.

Mã nghiệp vụ minh họa:

```java
interface PriceLookup {
    long unitPriceVnd(String sku);
}

final class CartTotalService {
    private final PriceLookup priceLookup;

    CartTotalService(PriceLookup priceLookup) {
        this.priceLookup = priceLookup;
    }

    long totalVnd(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        long unitPrice = priceLookup.unitPriceVnd(sku);
        if (unitPrice < 0) {
            throw new IllegalStateException("Unit price must not be negative");
        }

        long subtotal = Math.multiplyExact(unitPrice, quantity);
        return quantity >= 3 ? subtotal - subtotal / 10 : subtotal;
    }
}
```

Việc **truyền `PriceLookup` qua constructor** giúp test thay thế thành phần tra giá một cách tường minh. SUT không cần biết test dùng stub, còn hệ thống thật có thể dùng một implementation kết nối API hoặc database. Ví dụ này tập trung vào quy tắc tính tiền; các quy tắc khác như làm tròn, tiền tệ và xử lý tràn số cần được thiết kế riêng khi ứng dụng yêu cầu.

### 2.1. Dùng Mockito để cung cấp dữ liệu

Với JUnit Jupiter (JUnit 5) và Mockito, ta có thể tạo một đối tượng test double bằng `mock(...)`, rồi cấu hình nó **đóng vai trò stub** bằng `when(...).thenReturn(...)`:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class CartTotalServiceTest {
    private final PriceLookup priceLookup = mock(PriceLookup.class);
    private final CartTotalService service = new CartTotalService(priceLookup);

    @Test
    void quantityFromThreeGetsTenPercentDiscount() {
        // Arrange: tạo đầu vào gián tiếp ổn định cho SUT.
        when(priceLookup.unitPriceVnd("BOOK-1")).thenReturn(100_000L);

        // Act: chỉ thực thi logic của SUT.
        long total = service.totalVnd("BOOK-1", 3);

        // Assert: kiểm tra kết quả nghiệp vụ, không kiểm tra Mockito.
        assertEquals(270_000L, total);
    }

    @Test
    void quantityBelowThreeHasNoDiscount() {
        when(priceLookup.unitPriceVnd("BOOK-1")).thenReturn(100_000L);

        assertEquals(200_000L, service.totalVnd("BOOK-1", 2));
    }

    @Test
    void negativePriceIsRejected() {
        when(priceLookup.unitPriceVnd("BOOK-1")).thenReturn(-1L);

        assertThrows(IllegalStateException.class,
                () -> service.totalVnd("BOOK-1", 1));
    }

    @Test
    void nonPositiveQuantityIsRejectedBeforePriceLookup() {
        // Không cần stub: SUT từ chối số lượng trước khi tra giá.
        assertThrows(IllegalArgumentException.class,
                () -> service.totalVnd("BOOK-1", 0));
    }
}
```

Tình huống thứ nhất minh họa mô hình **Arrange – Act – Assert**:

1. **Arrange:** Quy định lời gọi `unitPriceVnd("BOOK-1")` sẽ trả `100_000L`.
2. **Act:** Gọi `totalVnd("BOOK-1", 3)`; SUT nhận giá từ stub rồi tự tính tiền.
3. **Assert:** Kết quả phải là `270_000L`, tương ứng `3 × 100.000 × 90%`.

Đối tượng được tạo bằng API `mock(...)` của Mockito nhưng **vai trò của nó trong các test này là stub**, bởi test chỉ dùng nó để cung cấp giá và khẳng định **kết quả đầu ra**. Không nhất thiết phải gọi `verify(...)` sau mỗi lần stub trả dữ liệu.

### 2.2. Các tình huống cần chủ động kiểm soát

| Tình huống | Cách sắp đặt dữ liệu | Hành vi SUT cần kiểm tra |
| --- | --- | --- |
| Mua 2 sản phẩm, giá 100.000đ | `thenReturn(100_000L)` | Tổng 200.000đ, chưa giảm giá |
| Mua 3 sản phẩm, giá 100.000đ | `thenReturn(100_000L)` | Tổng 270.000đ sau giảm 10% |
| Giá nguồn trả về `-1` | `thenReturn(-1L)` | Từ chối giá âm bằng exception |
| Số lượng bằng `0` | Không cần sắp đặt stub | Từ chối đầu vào trước khi tra giá |
| Nguồn giá ném exception | `thenThrow(...)` | Chỉ kiểm thử nếu yêu cầu nghiệp vụ xác định cách SUT xử lý lỗi |

Ví dụ cấu hình trường hợp phụ thuộc gặp lỗi:

```java
when(priceLookup.unitPriceVnd("BOOK-1"))
        .thenThrow(new IllegalStateException("Price source unavailable"));
```

`thenThrow(...)` hữu ích khi SUT có quy tắc phục hồi, chuyển đổi lỗi hoặc báo lỗi rõ ràng. Với `CartTotalService` hiện tại, exception sẽ được truyền ra ngoài vì lớp này chưa có chính sách xử lý lỗi nguồn giá; đừng thêm test chỉ để chứng minh rằng Mockito có thể ném exception.

## 3. Stub thủ công và stub bằng Mockito

Không phải mọi stub đều cần thư viện mocking. Ta có thể viết một implementation nhỏ, chỉ phục vụ kịch bản cụ thể:

```java
final class FixedPriceLookup implements PriceLookup {
    @Override
    public long unitPriceVnd(String sku) {
        if (!"BOOK-1".equals(sku)) {
            throw new AssertionError("Unexpected SKU: " + sku);
        }
        return 100_000L;
    }
}

// Trong một phương thức @Test:
CartTotalService service = new CartTotalService(new FixedPriceLookup());
assertEquals(270_000L, service.totalVnd("BOOK-1", 3));
```

Stub thủ công có lợi khi luật trả dữ liệu đơn giản, được tái sử dụng ở nhiều test và có thể hiểu ngay khi đọc mã. Mockito thường gọn hơn khi mỗi test cần một phản hồi khác nhau hoặc cần mô phỏng exception. Dù chọn cách nào, chỉ cung cấp hành vi tối thiểu mà kịch bản cần; tránh tự xây dựng cả một bản sao phức tạp của hệ thống thật.

## 4. Phân biệt stub với các loại test double khác

| Loại | Vai trò chính | Ví dụ |
| --- | --- | --- |
| **Dummy** | Được truyền vào để thỏa chữ ký, nhưng không được dùng trong kịch bản | Một đối số không bao giờ bị gọi đến |
| **Stub** | Trả dữ liệu/exception định trước để lái tình huống kiểm thử | `unitPriceVnd("BOOK-1") → 100_000` |
| **Fake** | Có implementation đơn giản nhưng vận hành được, thường lưu trạng thái | Repository lưu bản ghi trong `Map` thay cho database |
| **Spy** | Quan sát lời gọi, hoặc bọc một đối tượng thật và chỉ thay thế một phần hành vi | Theo dõi một phương thức được gọi bao nhiêu lần |
| **Mock** (theo vai trò kiểm thử tương tác) | Xác minh lời gọi đến phụ thuộc có đúng hợp đồng hay không | Xác minh lệnh thanh toán được gửi đúng một lần |

Lưu ý thuật ngữ: Mockito gọi đối tượng tạo bởi `Mockito.mock(...)` là một *mock object*, nhưng **cách sử dụng trong từng test** quyết định nó đang phục vụ việc stub dữ liệu hay kiểm tra tương tác. Một test có thể cấu hình `when(...)` để cung cấp dữ liệu rồi dùng `verify(...)` nếu bản thân tương tác cũng là yêu cầu nghiệp vụ; tuy nhiên không nên nhầm mọi lệnh `when(...)` với một kỳ vọng tương tác bắt buộc phải xác minh.

Đối với **spy** của Mockito, `when(spy.realMethod())` có thể gọi phương thức thật ngay lúc cấu hình; nếu cần thay thế mà không chạy phương thức thật, dùng dạng `doReturn(value).when(spy).realMethod()`. Đây là khác biệt đáng lưu ý khi sau này dùng partial mocking, không phải hành vi bắt buộc của stub thông thường.

## 5. Dùng stubbing vừa đủ và có chủ đích

### Ưu tiên tham số cụ thể khi nó quan trọng

```java
// Rõ ý định: test này chỉ làm việc với SKU BOOK-1.
when(priceLookup.unitPriceVnd("BOOK-1")).thenReturn(100_000L);

// Chỉ dùng khi kịch bản thực sự không quan tâm SKU.
when(priceLookup.unitPriceVnd(org.mockito.ArgumentMatchers.anyString()))
        .thenReturn(100_000L);
```

Matcher như `anyString()` và `eq(...)` có ích khi tham số thay đổi nhưng không ảnh hưởng yêu cầu đang kiểm thử. Matcher quá rộng có thể che giấu lỗi truyền sai SKU. Khi một lời gọi có nhiều tham số và đã dùng matcher cho một tham số, Mockito yêu cầu các tham số còn lại cũng được truyền qua matcher tương ứng, ví dụ `eq(...)` cho giá trị cố định.

### Chỉ sắp đặt dữ liệu mà đường chạy thực sự cần

Trong test `quantity == 0`, `CartTotalService` kiểm tra điều kiện đầu vào rồi ném exception ngay. Stub giá là thừa và làm test có vẻ phụ thuộc vào việc tra giá. Mockito có chế độ kiểm tra các stubbing không được sử dụng (ví dụ khi dùng `MockitoExtension` với cấu hình strict mặc định), giúp phát hiện kiểu thiết lập thừa này. Không nên vội dùng `lenient()` để che cảnh báo nếu có thể loại bỏ cấu hình không cần thiết.

### Cẩn thận với phản hồi mặc định

Nếu không stub một lời gọi, Mockito thường trả giá trị mặc định phù hợp với kiểu trả về, chẳng hạn `0` cho `long`, `false` cho `boolean`, `null` cho nhiều kiểu tham chiếu hoặc giá trị rỗng cho một số kiểu được hỗ trợ. Vì vậy, **thiếu stubbing không nhất thiết gây lỗi ngay**: test có thể chạy qua một nhánh không dự tính. Nên sắp đặt rõ những đầu vào gián tiếp quan trọng và kiểm tra đầu ra có ý nghĩa.

### Tránh buộc test vào chi tiết triển khai

Những kỹ thuật như `thenReturn(a, b)` theo thứ tự các lần gọi, `verify(..., times(1))`, `verifyNoMoreInteractions(...)` hoặc `ArgumentCaptor` có chỗ dùng, nhưng không nên trở thành mặc định cho bài test chỉ kiểm tra giá trị trả về. Chúng dễ khiến test thất bại khi SUT thay đổi số lần tra cứu hoặc chia nhỏ phương thức dù **quy tắc nghiệp vụ vẫn đúng**.

Chỉ kiểm tra tương tác khi **việc gọi phụ thuộc là một phần của hợp đồng**, ví dụ đảm bảo gửi thông báo đúng người nhận, không ghi dữ liệu hai lần hoặc phát một sự kiện khi đơn hàng thành công. Khi cần kiểm tra dữ liệu gửi vào phụ thuộc, `ArgumentCaptor` giúp bắt đối số; với đầu vào gián tiếp thuần túy như giá sản phẩm, assertion trên tổng tiền thường rõ và bền vững hơn.

## 6. Quy trình thiết kế một test dùng stub

1. **Xác định hành vi SUT:** Ví dụ "mua từ 3 sản phẩm được giảm 10%".
2. **Tách phụ thuộc:** Đưa nguồn tra giá ra một interface và truyền qua constructor.
3. **Chọn đầu vào trực tiếp:** SKU `BOOK-1`, số lượng `3`.
4. **Chọn đầu vào gián tiếp:** Stub trả giá `100_000L` đúng cho SKU đó.
5. **Thực thi và assert:** Kiểm tra tổng tiền `270_000L` hoặc exception được quy định.
6. **Rà soát tính bền vững:** Bỏ stub không dùng và các xác minh số lần gọi không liên quan đến hợp đồng.

Checklist ngắn trước khi hoàn tất: test có chạy độc lập với database/API thật không? Dữ liệu stub có giúp người đọc hiểu ngay tình huống không? Assertion có kiểm tra **kết quả nghiệp vụ** không? Việc refactor bên trong SUT mà giữ nguyên hành vi có làm test hỏng vô cớ không?

## 7. Bài tập tự kiểm tra

Với `CartTotalService` ở trên, hãy thử viết thêm các test sau:

1. `quantity = 1`, stub trả giá `75_000L`: kết quả kỳ vọng là `75_000L`.
2. `quantity = 4`, stub trả giá `50_000L`: thành tiền `200_000L`, giảm `20_000L`, kết quả là `180_000L`.
3. `quantity = -2`: cần assert loại exception nào? Có cần thiết lập `when(priceLookup.unitPriceVnd(...))` không?

Ở bài thứ ba, kết quả mong đợi là `IllegalArgumentException` và **không cần stub** do lời gọi đến `PriceLookup` chưa xảy ra. Nếu test phải phụ thuộc một server hoặc dữ liệu thật để hoàn thành ba tình huống này, ranh giới unit test vẫn chưa được cô lập đúng cách.

**Ghi nhớ:** Stub điều khiển *đầu vào gián tiếp* bằng phản hồi được lập trình sẵn. Trong unit test Java với Mockito, hãy dùng stubbing để tạo tình huống xác định, rồi ưu tiên kiểm tra hành vi quan sát được của SUT; chỉ bổ sung kiểm thử tương tác khi hợp đồng thực sự đòi hỏi.
