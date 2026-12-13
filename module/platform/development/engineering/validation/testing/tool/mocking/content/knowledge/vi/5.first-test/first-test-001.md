# Xác định một hành vi nghiệp vụ và kết quả mong đợi

## 1. Bài kiểm thử đầu tiên nên bắt đầu từ điều gì?

Khi bắt đầu viết unit test Java với Mockito, ta rất dễ mở đầu bằng câu hỏi: “Phải gọi `mock()` hay `when(...).thenReturn(...)` như thế nào?”. Nhưng Mockito chỉ là công cụ giúp **điều khiển phụ thuộc**. Đề bài thực sự của một test là: **Với một điều kiện đầu vào xác định, hệ thống phải thực hiện hành vi nghiệp vụ nào và ta quan sát được kết quả gì?**

Một test có ý nghĩa cần trả lời được bốn câu hỏi:

1. **Hành vi cần bảo đảm:** Quy tắc nghiệp vụ nào đang được kiểm tra?
2. **Đối tượng cần kiểm thử (SUT):** Phương thức hoặc lớp nào chịu trách nhiệm cho hành vi đó?
3. **Bối cảnh và đầu vào:** Điều kiện trực tiếp và dữ liệu từ các phụ thuộc là gì?
4. **Kết quả mong đợi:** Giá trị trả về, ngoại lệ, trạng thái hoặc tác động quan sát được nào chứng minh quy tắc đã được thực hiện?

Ví dụ, “kiểm tra phương thức `totalToPay()`” còn mơ hồ. “Nếu đơn hàng chưa đạt ngưỡng miễn phí vận chuyển và cổng phí vận chuyển báo 30.000 đồng, tổng tiền phải bằng tiền hàng cộng 30.000 đồng” là một hành vi có thể biến thành test.

Trong chương **Bài kiểm thử đầu tiên** của module thực hành test double và Mockito, mục tiêu ở đây là **chọn và diễn đạt một kỳ vọng nghiệp vụ trước**, sau đó mới quyết định có cần stub, mock, matcher hoặc `verify(...)` hay không. Điều này giúp test tập trung vào hợp đồng của lớp thay vì dễ vỡ khi cấu trúc nội bộ thay đổi.

## 2. Từ yêu cầu mơ hồ đến quy tắc có thể kiểm thử

Xét chức năng tính tổng tiền thanh toán cho một giỏ hàng. Yêu cầu ban đầu thường được viết là:

> “Tính tổng tiền, có áp dụng chính sách miễn phí vận chuyển.”

Để viết test, ta cần cụ thể hóa thành các quy tắc. Giả sử sản phẩm có yêu cầu như sau:

- Tổng tiền hàng (`subtotalVnd`) **phải lớn hơn 0**; mã vùng nhận hàng không được rỗng.
- Đơn hàng có tổng tiền hàng **từ 500.000 đồng trở lên** được miễn phí vận chuyển; không cần tra phí vận chuyển bên ngoài.
- Nếu tổng tiền hàng **dưới 500.000 đồng**, hệ thống hỏi `ShippingFeePort` để lấy phí của vùng nhận hàng.
- Phí vận chuyển phải không âm. Tổng phải trả bằng **tiền hàng + phí vận chuyển**.

Các con số trên là **quy tắc giả định của bài học**, không phải quy định chung của thương mại điện tử.

Từ đó có thể lập bảng hành vi trước khi viết Java:

| Tình huống | Tiền hàng | Vùng | Phí do phụ thuộc trả về | Kết quả kỳ vọng |
| --- | ---: | --- | ---: | --- |
| Chưa đạt ngưỡng miễn phí | 250.000 | HCM | 30.000 | Trả 280.000 |
| Ngay tại ngưỡng | 500.000 | HCM | Không cần gọi | Trả 500.000 |
| Sát dưới ngưỡng | 499.999 | HCM | 1.000 | Trả 500.999 |
| Tiền hàng không hợp lệ | 0 | HCM | Không cần gọi | Ném `IllegalArgumentException` |
| Phí vận chuyển bị sai | 250.000 | HCM | -1 | Ném `IllegalStateException` |

**Lưu ý:** Bảng này mô tả **nhiều tình huống**, nhưng mỗi test nên có một mục tiêu chính rõ ràng. Ta sẽ chọn hàng đầu tiên làm **bài kiểm thử đầu tiên**; các hàng còn lại là cách mở rộng có kiểm soát.

## 3. Viết kỳ vọng theo Given – When – Then

Một cách diễn đạt dễ trao đổi giữa lập trình viên, người kiểm thử và người nắm nghiệp vụ là **Given – When – Then**:

- **Given (Cho trước):** Tiền hàng là 250.000 đồng, vùng nhận hàng là `HCM` và cổng phí vận chuyển trả 30.000 đồng cho vùng đó.
- **When (Khi):** Người dùng yêu cầu tính tổng thanh toán.
- **Then (Thì):** Tổng phải trả là **280.000 đồng**.

Phép tính kỳ vọng ở đây được xác định từ yêu cầu, không phải từ việc đọc implementation rồi chép lại logic của nó:

```text
Tiền hàng          = 250.000 VND
Phí vận chuyển     =  30.000 VND
Tổng tiền phải trả = 280.000 VND
```

Nếu kỳ vọng được lấy bằng cách gọi lại chính phương thức đang được kiểm thử, test sẽ không có một “nguồn chân lý” độc lập để phát hiện sai sót.

### 3.1. Phân biệt đầu vào trực tiếp và đầu vào gián tiếp

Trong ví dụ này:

| Loại dữ liệu | Ví dụ | Ai kiểm soát? |
| --- | --- | --- |
| **Đầu vào trực tiếp** | `subtotalVnd = 250_000L`, `regionCode = "HCM"` | Test truyền vào phương thức SUT |
| **Đầu vào gián tiếp** | `shippingFeePort.quoteFor("HCM")` trả `30_000L` | Một dependency; test dùng stub để kiểm soát |
| **Kết quả cần assert** | `280_000L` | SUT tính toán và trả về |

Đây là lúc Mockito thực sự có ích: thay vì gọi hệ thống tính phí vận chuyển thật qua HTTP, test dùng một mock để **stub** kết quả báo phí. SUT vẫn chạy logic nghiệp vụ thật.

```mermaid
flowchart LR
    T[JUnit test] -->|"subtotal=250000, region=HCM"| S[CheckoutTotalService]
    S -->|"quoteFor(HCM)"| P[ShippingFeePort]
    P -.-> M[Mockito mock trả 30000]
    S -->|"280000"| A[assertEquals]
```

**SUT** là `CheckoutTotalService`; `ShippingFeePort` là collaborator. Không mock chính `CheckoutTotalService`, vì làm như vậy sẽ không kiểm tra được logic thật của lớp đang học.

## 4. Thiết kế lớp để dễ tạo bài kiểm thử

Ví dụ dùng Java 17. Đặt các mã nguồn production trong `src/main/java/com/example/checkout/`, mỗi khai báo `public` ở một file trùng tên.

### 4.1. Hợp đồng phí vận chuyển

```java
// ShippingFeePort.java
package com.example.checkout;

public interface ShippingFeePort {
    long quoteFor(String regionCode);
}
```

`ShippingFeePort` thể hiện vai trò mà logic tính tổng cần, không khóa chặt vào một SDK hoặc nhà cung cấp vận chuyển. Trong ứng dụng thật, một adapter có thể truy vấn API; trong unit test, Mockito cung cấp giá trị trả về theo kịch bản.

Không cần tạo interface cho mọi đối tượng dữ liệu hoặc hàm tính thuần túy. Interface ở đây có lý do rõ ràng: **cô lập một nguồn dữ liệu bên ngoài**.

### 4.2. Lớp đang được kiểm thử

```java
// CheckoutTotalService.java
package com.example.checkout;

import java.util.Objects;

public final class CheckoutTotalService {
    private static final long FREE_SHIPPING_FROM_VND = 500_000L;

    private final ShippingFeePort shippingFeePort;

    public CheckoutTotalService(ShippingFeePort shippingFeePort) {
        this.shippingFeePort =
                Objects.requireNonNull(shippingFeePort, "shippingFeePort");
    }

    public long totalToPay(long subtotalVnd, String regionCode) {
        if (subtotalVnd <= 0) {
            throw new IllegalArgumentException("Subtotal must be positive");
        }
        if (regionCode == null || regionCode.isBlank()) {
            throw new IllegalArgumentException("Region is required");
        }

        if (subtotalVnd >= FREE_SHIPPING_FROM_VND) {
            return subtotalVnd;
        }

        long shippingFeeVnd = shippingFeePort.quoteFor(regionCode);
        if (shippingFeeVnd < 0) {
            throw new IllegalStateException("Shipping fee cannot be negative");
        }

        return Math.addExact(subtotalVnd, shippingFeeVnd);
    }
}
```

Một vài lựa chọn thiết kế đáng chú ý:

- **Constructor injection:** Test truyền `ShippingFeePort` vào; SUT không tự tạo HTTP client.
- **Điều kiện đầu vào rõ ràng:** Giá trị `0` hoặc vùng trống bị từ chối trước khi gọi dependency.
- **Ranh giới miễn phí:** Dùng `>= 500_000L`, nên đúng tại 500.000 đồng không phải trả phí.
- **Xử lý dữ liệu sai:** Phí âm gây ngoại lệ thay vì làm giảm tổng một cách vô lý.
- **Số tiền nguyên:** Sử dụng `long` theo đơn vị VND để bài học không bị nhiễu bởi cách làm tròn `double`. `Math.addExact` còn phát hiện tràn số nguyên.

Các chi tiết này là một implementation đáp ứng hợp đồng đã nêu, **không phải thứ được dùng để tự định nghĩa kết quả kỳ vọng của test**. Nếu sau này nội bộ chuyển sang một policy class, kết quả nghiệp vụ vẫn phải như cũ.

## 5. Viết bài kiểm thử đầu tiên với Mockito và JUnit Jupiter

Với dự án có `junit-jupiter`, `mockito-core` và `mockito-junit-jupiter` trong test classpath, tạo file `src/test/java/com/example/checkout/CheckoutTotalServiceTest.java`:

```java
package com.example.checkout;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutTotalServiceTest {
    @Mock
    ShippingFeePort shippingFeePort;

    @Test
    void addsQuotedFeeWhenOrderIsBelowFreeShippingThreshold() {
        // Given: tiền hàng 250.000, phí vùng HCM là 30.000.
        when(shippingFeePort.quoteFor("HCM")).thenReturn(30_000L);
        CheckoutTotalService service =
                new CheckoutTotalService(shippingFeePort);

        // When: tính tổng thanh toán.
        long actualTotal = service.totalToPay(250_000L, "HCM");

        // Then: tổng phải trả đúng 280.000.
        assertEquals(280_000L, actualTotal);
    }
}
```

Đọc lại test từ góc nhìn nghiệp vụ:

1. **Tên test** mô tả trường hợp cần bảo đảm; không đặt tên chung như `test1`.
2. **Arrange/Given:** `when(...).thenReturn(...)` thiết lập **đầu vào gián tiếp** là phí vận chuyển.
3. **Act/When:** Chỉ gọi logic thực cần kiểm tra bằng `service.totalToPay(...)`.
4. **Assert/Then:** `assertEquals(280_000L, actualTotal)` so sánh kết quả thực với con số đã xác định từ yêu cầu.

Mockito tạo một **mock object**, nhưng ở đây ta sử dụng nó với **vai trò stub**: cung cấp một giá trị được sắp đặt. Test **không cần** `verify(shippingFeePort).quoteFor("HCM")` để chứng minh phép tính đúng. Nếu việc gọi đúng một lần không phải điều kiện của hợp đồng, thêm assertion về số lần gọi chỉ khiến test phụ thuộc chặt hơn vào cách triển khai.

Để chạy, có thể dùng `./gradlew test`, `.\gradlew.bat test` trên Windows hoặc `mvn test` khi đã cấu hình JUnit Platform/Surefire phù hợp. Phần Markdown này minh họa source code; việc thực thi cần được thực hiện trong dự án Java có các dependency tương ứng.

## 6. Mở rộng từ một hành vi sang các trường hợp quan trọng

Sau test đầu tiên, không cần viết hàng chục test chỉ để bao phủ từng dòng. Hãy chọn các kịch bản có ý nghĩa nghiệp vụ hoặc dễ xảy ra lỗi:

- **Đúng tại ngưỡng 500.000:** Không phải trả phí; theo yêu cầu, không được gọi cổng vận chuyển.
- **Sát dưới ngưỡng 499.999:** Vẫn phải cộng phí vận chuyển.
- **Tiền hàng bằng 0:** Bị từ chối và không cần trao đổi với cổng phí.
- **Phí âm từ phụ thuộc:** Dữ liệu sai phải bị phát hiện thay vì trả tổng tiền sai.

Các phương thức sau có thể đặt **bên trong cùng `CheckoutTotalServiceTest`**, bổ sung import `assertThrows`, `verifyNoInteractions` nếu chưa có:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

@Test
void freeShippingStartsAtExactlyFiveHundredThousand() {
    CheckoutTotalService service =
            new CheckoutTotalService(shippingFeePort);

    long actualTotal = service.totalToPay(500_000L, "HCM");

    assertEquals(500_000L, actualTotal);
    verifyNoInteractions(shippingFeePort);
}

@Test
void shippingStillAppliesJustBelowThreshold() {
    when(shippingFeePort.quoteFor("HCM")).thenReturn(1_000L);
    CheckoutTotalService service =
            new CheckoutTotalService(shippingFeePort);

    assertEquals(500_999L, service.totalToPay(499_999L, "HCM"));
}

@Test
void rejectsZeroSubtotalWithoutRequestingShippingFee() {
    CheckoutTotalService service =
            new CheckoutTotalService(shippingFeePort);

    assertThrows(IllegalArgumentException.class,
            () -> service.totalToPay(0L, "HCM"));
    verifyNoInteractions(shippingFeePort);
}

@Test
void rejectsNegativeShippingFee() {
    when(shippingFeePort.quoteFor("HCM")).thenReturn(-1L);
    CheckoutTotalService service =
            new CheckoutTotalService(shippingFeePort);

    assertThrows(IllegalStateException.class,
            () -> service.totalToPay(250_000L, "HCM"));
}
```

**Lưu ý khi chép vào file:** Hai dòng `import static ...` phải nằm cùng nhóm import ở đầu file; các phương thức `@Test` phải nằm **bên trong** class test, không được đặt sau dấu `}` đóng class. Các đoạn trên là phần mở rộng của test hoàn chỉnh ở mục 5.

Ở test miễn phí vận chuyển, `verifyNoInteractions(shippingFeePort)` hợp lý **vì yêu cầu đã nói rõ không được tra phí ở nhánh này**. Nếu yêu cầu chỉ là tổng tiền không đổi và cho phép gọi cổng phí để thu thập thông tin, kiểm tra tương tác đó sẽ quá chặt. Đây là khác biệt giữa **kiểm thử hợp đồng** và **kiểm thử một bước implementation**.

## 7. Chọn đúng thứ cần quan sát: output, exception hay tương tác

Một hành vi nghiệp vụ không nhất thiết luôn có giá trị trả về. Hãy chọn dạng kiểm tra tương ứng:

| Dạng hành vi | Ví dụ | Assertion thường phù hợp |
| --- | --- | --- |
| Trả kết quả tính toán | Tổng tiền 280.000 | `assertEquals(expected, actual)` |
| Không chấp nhận dữ liệu sai | Tiền hàng bằng 0 | `assertThrows(IllegalArgumentException.class, ...)` |
| Không có side effect khi bị từ chối | Không gọi cổng phí với subtotal sai | `verifyNoInteractions(...)`, nếu đó là yêu cầu |
| Phải gửi một yêu cầu ra cổng ngoài | Gửi email xác nhận đúng người nhận | `verify(...)` hoặc `ArgumentCaptor` để kiểm tra dữ liệu |
| Lấy dữ liệu từ cộng tác viên | Phí vùng HCM là 30.000 | Stub bằng `when(...).thenReturn(...)` rồi assert hành vi của SUT |

`ArgumentCaptor` đặc biệt hữu ích khi dữ liệu gửi đi là một object phức tạp, chẳng hạn `PaymentRequest`. Nhưng **đừng sử dụng ArgumentCaptor chỉ vì API tồn tại**. Với một phép tính mà caller chỉ quan tâm kết quả, kiểm tra output thường dễ hiểu và ít bị ảnh hưởng khi refactor hơn.

Đừng nhầm các vai trò test double:

- **Stub:** Sắp đặt phản hồi để SUT đi qua một tình huống; trong ví dụ là phí vận chuyển `30_000L`.
- **Mock:** Nhấn mạnh việc xác minh các tương tác đã xảy ra theo kỳ vọng.
- **Fake:** Implementation đơn giản nhưng hoạt động được, ví dụ repository trong bộ nhớ.
- **Spy:** Theo dõi/ghi nhận lời gọi; Mockito spy còn có thể gọi phương thức thật, nên cần thận trọng với side effect.

Một đối tượng tạo bằng `Mockito.mock(...)` có thể được dùng như **stub** hoặc để **verify tương tác** tùy mục đích test; loại vai trò không được quyết định chỉ bởi tên hàm khởi tạo.

## 8. Các lỗi thường gặp khi xác định kết quả mong đợi

### 8.1. Kiểm tra điều không chứng minh quy tắc nghiệp vụ

```java
CheckoutTotalService service = new CheckoutTotalService(shippingFeePort);
assertNotNull(service); // Chỉ chứng minh tạo được object.
```

Test trên không kiểm tra tổng tiền. Tương tự, `verify(shippingFeePort).quoteFor("HCM")` mà không assert tổng sẽ bỏ qua lỗi cộng sai tiền.

### 8.2. Dùng kết quả từ chính SUT làm kỳ vọng

```java
long expected = service.totalToPay(250_000L, "HCM");
long actual = service.totalToPay(250_000L, "HCM");
assertEquals(expected, actual); // Có thể cùng sai và vẫn xanh.
```

Kỳ vọng phải đến từ quy tắc đã làm rõ: `250_000 + 30_000 = 280_000`, không phải từ hai lần gọi cùng thuật toán.

### 8.3. Quên stub nhưng test vẫn xanh nhờ giá trị mặc định

Với mock chưa được stub, phương thức trả `long` thường nhận `0L`. Nếu test chỉ kiểm tra một đơn được miễn phí vận chuyển hoặc trường hợp phí bằng 0, việc quên `when(...)` có thể không bị phát hiện. Khi kiểm thử nhánh **phải tính phí**, hãy chọn một giá trị phí khác 0 như `30_000L` để test phân biệt giữa “có lấy phí đúng” và “đang dùng mặc định 0”.

### 8.4. Gom nhiều hành vi trong một tên test mơ hồ

Nếu một test vừa kiểm tra giảm giá, cộng phí, lưu đơn, gửi email, retry và xử lý lỗi mạng, khi thất bại rất khó biết hợp đồng nào đã sai. Một bài kiểm thử đầu tiên tốt nên có **một mục tiêu chính**, đủ dữ liệu để tái hiện và một kết quả mong đợi rõ ràng. Những yêu cầu độc lập có thể tách thành các test riêng.

### 8.5. Tạo mock cho mọi thứ và xác minh từng lời gọi

Không cần mock value object, phép toán đơn giản hoặc class mà ta muốn kiểm tra thật. Không cần `verifyNoMoreInteractions(...)` trong mọi test chỉ vì Mockito hỗ trợ. Test gắn chặt vào thứ tự hoặc số lần gọi nội bộ thường hỏng khi refactor dù kết quả nghiệp vụ vẫn đúng.

### 8.6. Chỉ kiểm tra “không bị ném exception”

Một phương thức không lỗi vẫn có thể trả sai tổng. Với bài toán tính toán, `assertEquals` trên kết quả cụ thể là bằng chứng mạnh hơn việc chỉ chạy phương thức và thấy test không ném ngoại lệ.

## 9. Quy trình thiết kế test trước khi viết Mockito

1. **Viết một câu quy tắc:** Ví dụ “đơn dưới 500.000 đồng phải cộng phí vận chuyển được báo cho vùng nhận”.
2. **Chọn một bộ dữ liệu cụ thể:** `subtotal=250_000`, `region="HCM"`, `shippingFee=30_000`.
3. **Tính kết quả độc lập:** `expectedTotal=280_000`.
4. **Chọn SUT và ranh giới:** Test `CheckoutTotalService`; giả lập `ShippingFeePort`, không giả lập chính SUT.
5. **Viết Given – When – Then:** Nêu đầu vào, hành động và kết quả cần quan sát.
6. **Chuyển sang Arrange – Act – Assert:** Dùng Mockito chỉ để cấp dữ liệu gián tiếp, gọi phương thức thật và assert kết quả.
7. **Bổ sung ranh giới quan trọng:** Test ngay ngưỡng, sát ngưỡng, đầu vào sai và kết quả bất thường từ phụ thuộc.
8. **Rà soát brittleness:** Bỏ các `verify`/`when` không phục vụ quy tắc được tuyên bố.

## 10. Bài tập tự kiểm tra

**Bài tập A — Từ yêu cầu sang test case.** Một dịch vụ tính phí giao hàng có chính sách: đơn từ 300.000 đồng được miễn phí vận chuyển; đơn thấp hơn dùng phí báo từ đối tác. Hãy viết ba Given – When – Then với subtotal lần lượt là 299.999, 300.000 và 300.001. Đối với trường hợp 299.999, giả định đối tác báo phí 15.000; kết quả kỳ vọng là **314.999**. Với hai trường hợp còn lại, kết quả bằng subtotal.

**Bài tập B — Xác định ranh giới Mockito.** Một `RegistrationService` nhận `UserRepository` và `EmailSender`: khi email đã tồn tại, dịch vụ từ chối đăng ký và không gửi thư. Hãy xác định đầu vào trực tiếp, giá trị cần stub từ repository, ngoại lệ hoặc kết quả mong đợi và tương tác nào cần xác minh **nếu yêu cầu nói rõ không được gửi email**.

**Bài tập C — Nhận diện test yếu.** Một test chỉ viết `verify(shippingFeePort).quoteFor("HCM")` nhưng không kiểm tra tổng tiền. Nó có phát hiện được lỗi SUT cộng thêm phí vận chuyển hai lần không? Hãy sửa bằng một assertion dựa trên dữ liệu nghiệp vụ.

**Bài tập D — Test sai khác rõ ràng.** Thử thay `thenReturn(30_000L)` thành `thenReturn(31_000L)` mà giữ nguyên `assertEquals(280_000L, ...)`. Test phải thất bại; sau đó khôi phục stub. Đây là một cách đơn giản để thấy assertion thực sự nhạy với kết quả tính toán.

### Checklist trước khi kết thúc

- [ ] Có thể mô tả bài test bằng một câu Given – When – Then rõ ràng.
- [ ] Kết quả kỳ vọng được tính từ yêu cầu, không lấy từ chính implementation.
- [ ] Đã phân biệt đầu vào trực tiếp với dữ liệu gián tiếp từ dependency.
- [ ] Mockito chỉ thay thế dependency cần cô lập, còn SUT chạy code thật.
- [ ] Có assertion trên output/exception/side effect thực sự mang ý nghĩa nghiệp vụ.
- [ ] Các xác minh tương tác chỉ kiểm tra điều mà hợp đồng đòi hỏi.
- [ ] Những ranh giới dễ lỗi (ngay ngưỡng, sát ngưỡng, dữ liệu sai) được xem xét.

**Ghi nhớ:** Bài unit test tốt bắt đầu từ **một hành vi nghiệp vụ có thể diễn đạt và một kết quả mong đợi cụ thể**. Test double và Mockito chỉ giúp ta dựng điều kiện để hành vi đó được kiểm tra độc lập. Khi kỳ vọng không phụ thuộc vào chi tiết triển khai, test vừa có khả năng phát hiện lỗi thật, vừa bền vững hơn trước các đợt refactor.
