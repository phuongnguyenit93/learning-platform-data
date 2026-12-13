# Nhiều khai báo cho cùng phương thức và vùng tham số chồng lấn

> **Khai báo giá trị trả về — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Trong unit test Java, Mockito cho phép tạo **test double** để cô lập phụ thuộc, khai báo phản hồi bằng stubbing, lựa chọn đối số bằng argument matcher và kiểm chứng tương tác bằng `verify` hoặc `ArgumentCaptor`. Khi **cùng một phương thức được stub nhiều lần**, những điều kiện khớp tham số có thể giao nhau: một lời gọi phù hợp với cả stub tổng quát và stub đặc biệt. Bài này giải thích cách Mockito chọn phản hồi, vì sao thứ tự khai báo ảnh hưởng kết quả, cách biểu diễn chuỗi phản hồi theo thời gian và cách viết test dễ đọc, ít vỡ khi refactor.

## 1. Một lời gọi có thể khớp nhiều stubbing

Giả sử dịch vụ lập hóa đơn lấy đơn giá từ `PriceCatalog`:

```java
interface PriceCatalog {
    BigDecimal priceFor(String sku);
}
```

Trong một test, ta muốn giá mặc định của mọi SKU hợp lệ là `100.00`, nhưng riêng `VIP-BOOK` là `70.00`:

```java
when(catalog.priceFor(anyString()))
        .thenReturn(new BigDecimal("100.00"));

when(catalog.priceFor(eq("VIP-BOOK")))
        .thenReturn(new BigDecimal("70.00"));
```

Một lời gọi `catalog.priceFor("VIP-BOOK")` **khớp cả hai điều kiện**: `anyString()` và `eq("VIP-BOOK")`. Mockito không tự hiểu `eq(...)` là “quy tắc ưu tiên hơn” chỉ vì cụ thể hơn. **Với các stubbing cùng khớp, khai báo khớp gần nhất về sau được ưu tiên**. Vì vậy, trong ví dụ trên, lời gọi `"VIP-BOOK"` trả `70.00`, còn `"PEN"` trả `100.00`.

Điểm quan trọng là quy tắc **thứ tự khai báo**, không phải mức độ đặc hiệu của matcher.

| Lời gọi | Khớp stub `anyString()` | Khớp stub `eq("VIP-BOOK")` | Phản hồi trong ví dụ |
| --- | :---: | :---: | --- |
| `priceFor("VIP-BOOK")` | Có | Có | `70.00` từ khai báo sau. |
| `priceFor("PEN")` | Có | Không | `100.00` từ khai báo tổng quát. |
| `priceFor("")` | Có | Không | `100.00`; `anyString()` nhận chuỗi rỗng. |
| `priceFor(null)` | Không | Không | Giá trị mặc định của mock cho kiểu `BigDecimal`, thông thường là `null`. |

Hai dòng dùng `when(...)` minh họa nguyên tắc chọn stub. Khi thực tế khai báo **nhiều stub cho một phương thức**, đặc biệt dưới *strict stubbing* hoặc khi stub cũ có thể ném lỗi, hãy cân nhắc dạng `doReturn(...).when(...)` ở mục 4 để tránh gọi mock ngay trong lúc thiết lập stub.

## 2. Hình dung hai chiều: thứ tự khai báo và tập tham số khớp

Một stub có hai thành phần độc lập:

1. **Điều kiện**: lời gọi và tham số nào được chấp nhận (`eq`, `anyString`, `argThat`, ...).
2. **Phản hồi**: giá trị trả về, exception hoặc logic `Answer` khi điều kiện khớp.

```mermaid
flowchart TD
    A[Mock nhận priceFor với một SKU] --> B{Có stub khớp không?}
    B -->|Không| C[Trả giá trị mặc định của mock]
    B -->|Có| D[Chọn stubbing khớp được khai báo sau cùng]
    D --> E[Áp dụng thenReturn / thenThrow / thenAnswer]
```

Hãy tưởng tượng các điều kiện như những **tập đầu vào**:

```text
Tập A: anyString()                     = tất cả String khác null
Tập B: eq("VIP-BOOK")                  = chỉ "VIP-BOOK"
Tập C: argThat(s -> s.startsWith("VIP")) = các SKU bắt đầu bằng VIP

B nằm trong A; B cũng có thể giao với C.
Một đầu vào thuộc nhiều tập sẽ dùng khai báo khớp sau cùng.
```

Ví dụ `argThat(s -> s != null && s.startsWith("VIP"))` sẽ khớp `"VIP-BOOK"` và `"VIP-PEN"`, nhưng không khớp `null`. Nên kiểm tra `s != null` nếu một matcher tùy chỉnh có thể nhận `null`, tránh lỗi do dereference trong predicate.

## 3. Đảo thứ tự: vì sao một stub rộng có thể che stub hẹp?

Xét tình huống khai báo đặc biệt trước, tổng quát sau:

```java
doReturn(new BigDecimal("70.00"))
        .when(catalog).priceFor(eq("VIP-BOOK"));

doReturn(new BigDecimal("100.00"))
        .when(catalog).priceFor(anyString());
```

Giờ cả `"VIP-BOOK"` và `"PEN"` đều nhận `100.00`: stub rộng khai báo cuối **che** stub VIP cho các đối số chồng lấn.

| Thứ tự khai báo | `VIP-BOOK` | `PEN` | Ý nghĩa |
| --- | --- | --- | --- |
| `anyString()` rồi `eq("VIP-BOOK")` | `70.00` | `100.00` | Stub đặc biệt ghi đè trong vùng hẹp. |
| `eq("VIP-BOOK")` rồi `anyString()` | `100.00` | `100.00` | Stub tổng quát khai báo sau che stub đặc biệt. |

Mockito không tự sắp xếp từ điều kiện cụ thể tới điều kiện rộng. Do đó, nếu chủ ý dùng **default + ngoại lệ**, nên khai báo *default trước, ngoại lệ sau* và kiểm tra cả trường hợp ngoại lệ lẫn trường hợp mặc định. Nếu không có yêu cầu default, khai báo điều kiện cụ thể là đủ; tránh thêm `anyString()` chỉ để cho mock “có dữ liệu”.

Trong cấu hình strict stubbing, các stub bị che hoặc không có lời gọi thực sự sử dụng có thể dẫn tới cảnh báo/lỗi về stub không cần thiết. Phần đó được trình bày ở mục 7.

## 4. `when(...).thenReturn(...)` và `doReturn(...).when(...)` khi khai báo nhiều lần

Hai API đều tạo stubbing cho phương thức trả về, nhưng cách **thiết lập** có khác biệt đáng chú ý:

| Cách viết | Khi nào nên dùng | Chú ý |
| --- | --- | --- |
| `when(mock.call()).thenReturn(value)` | Cách thông dụng, rõ kiểu trả về; một stub đơn giản. | Biểu thức `mock.call()` được đánh giá khi thiết lập. Với spy có thể chạy phương thức thật; với stub cũ có thể gặp phản hồi/exception đang có. |
| `doReturn(value).when(mock).call()` | Stub lại phương thức, spy, hoặc có stub cũ khiến `when(...)` bất tiện. | Không thực hiện lời gọi đang stub ở lúc thiết lập; đổi lại kiểm tra kiểu trả về ở compile time kém trực tiếp hơn. |

Ví dụ an toàn khi khai báo hai điều kiện chồng lấn:

```java
doReturn(new BigDecimal("100.00"))
        .when(catalog).priceFor(anyString());

doReturn(new BigDecimal("70.00"))
        .when(catalog).priceFor(eq("VIP-BOOK"));
```

`doReturn` đặc biệt hữu ích nếu một stub trước đó đã cấu hình ném lỗi:

```java
when(catalog.priceFor("BLOCKED"))
        .thenThrow(new IllegalStateException("blocked"));

// Tránh viết khi stub cũ ném lỗi ngay lúc biểu thức được đánh giá:
// when(catalog.priceFor("BLOCKED"))
//         .thenReturn(new BigDecimal("0.00"));

// Thay phản hồi của đúng lời gọi trên một mock:
doReturn(new BigDecimal("0.00"))
        .when(catalog).priceFor("BLOCKED");
```

Trong thực tế, thay thế hoàn toàn phản hồi của cùng đầu vào ngay trong một test thường là tín hiệu test đang ôm nhiều kịch bản. Nếu có thể, hãy **tách hai test** với mock mới. Dùng `doReturn` khi thực sự cần mô tả một kịch bản phức tạp hoặc khi xử lý code legacy, không nên tạo thói quen ghi đè stub để sửa setup thiếu rõ ràng.

## 5. Ví dụ JUnit 5 + Mockito hoàn chỉnh: kiểm tra kết quả nghiệp vụ

Ví dụ này dùng **`MockitoExtension`** để tạo mock mới theo từng test, giữ SUT là đối tượng thật và khai báo default trước ngoại lệ. Phần quan trọng được kiểm tra bằng **assertion trên kết quả tính tiền**, không phải verify mọi lời gọi nội bộ đến catalog.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doReturn;

import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class InvoiceServiceTest {

    interface PriceCatalog {
        BigDecimal priceFor(String sku);
    }

    static final class InvoiceService {
        private final PriceCatalog catalog;

        InvoiceService(PriceCatalog catalog) {
            this.catalog = catalog;
        }

        BigDecimal total(String sku, int quantity) {
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity must be positive");
            }
            return catalog.priceFor(sku)
                    .multiply(BigDecimal.valueOf(quantity));
        }
    }

    @Mock PriceCatalog catalog;
    private InvoiceService sut;

    @BeforeEach
    void setUp() {
        sut = new InvoiceService(catalog);
    }

    @Test
    void gia_vip_ghi_de_gia_mac_dinh_trong_vung_giao_nhau() {
        // Arrange: default rồi đến ngoại lệ có độ ưu tiên cao hơn.
        doReturn(new BigDecimal("100.00"))
                .when(catalog).priceFor(anyString());
        doReturn(new BigDecimal("70.00"))
                .when(catalog).priceFor(eq("VIP-BOOK"));

        // Act + Assert: cả hai stub đều có lời gọi sử dụng.
        assertEquals(new BigDecimal("140.00"),
                sut.total("VIP-BOOK", 2));
        assertEquals(new BigDecimal("300.00"),
                sut.total("PEN", 3));
    }

    @Test
    void gia_rieng_cho_mot_sku_khong_can_default() {
        doReturn(new BigDecimal("25.00"))
                .when(catalog).priceFor("NOTEBOOK");

        assertEquals(new BigDecimal("75.00"),
                sut.total("NOTEBOOK", 3));
    }
}
```

`eq("VIP-BOOK")` là matcher cho tham số cụ thể, còn `anyString()` là matcher cho chuỗi không `null`. Với một tham số, có thể dùng `"VIP-BOOK"` trực tiếp khi stub; đưa `eq(...)` vào ví dụ để thấy rõ quan hệ giữa các vùng khớp. Các `@Mock` field được `MockitoExtension` quản lý, nên test thứ hai **không thừa hưởng** default hoặc VIP stub từ test thứ nhất.

**Vì sao không viết `verify(catalog).priceFor("PEN")`?** Bài toán cần tính tổng đúng. Sau này SUT có thể dùng cache giá hoặc nguồn tính giá khác mà vẫn trả kết quả đúng. Verification của cách tra giá không cần thiết có thể làm test hỏng khi refactor. Nếu SUT còn gọi cổng thanh toán thực sự, việc xác nhận **một** lời gọi thanh toán với số tiền đúng mới là verification mang ý nghĩa nghiệp vụ.

## 6. Hai dạng “nhiều lần” khác nhau: ghi đè stub và trả lời liên tiếp

**Ghi đè vùng khớp** là quy tắc đã giải thích ở trên: nhiều khai báo cạnh tranh để trả lời **cùng một lời gọi**, và khai báo khớp sau cùng được chọn.

**Trả lời liên tiếp** là một stub có một danh sách phản hồi cho **các lần gọi theo thời gian**. Ví dụ một client báo trạng thái xử lý khi được kiểm tra liên tiếp:

```java
StatusClient client = mock(StatusClient.class);

when(client.poll("job-1"))
        .thenReturn("PENDING", "RUNNING", "DONE");

assertEquals("PENDING", client.poll("job-1"));
assertEquals("RUNNING", client.poll("job-1"));
assertEquals("DONE", client.poll("job-1"));
assertEquals("DONE", client.poll("job-1")); // Sau chuỗi, lặp lại giá trị cuối.
```

Ví dụ giả định `StatusClient` là interface ứng dụng có phương thức `String poll(String jobId)` và dùng import `Mockito.mock`, `Mockito.when`, `Assertions.assertEquals`. Khi đã dùng hết các giá trị của chuỗi `thenReturn`, Mockito tiếp tục dùng **giá trị cuối** cho những lần gọi tiếp theo.

Ngược lại, hai dòng này **không** có nghĩa là lần gọi thứ nhất trả `PENDING`, lần thứ hai trả `DONE`:

```java
when(client.poll("job-1")).thenReturn("PENDING");
when(client.poll("job-1")).thenReturn("DONE");

// Với lời gọi khớp sau khi đã khai báo xong,
// stub thứ hai được ưu tiên: kết quả là "DONE".
```

Ngoài `thenReturn(a, b)`, Mockito cho phép xâu chuỗi các phản hồi:

```java
when(client.poll("job-1"))
        .thenReturn("PENDING")
        .thenThrow(new IllegalStateException("temporary failure"));
```

Kịch bản trên: lần gọi đầu trả `PENDING`, lần gọi tiếp theo ném `IllegalStateException`. Các lần gọi sau tiếp tục sử dụng phản hồi cuối là ném exception. Nên dùng consecutive stubbing khi **sự thay đổi theo lần gọi là một phần của yêu cầu**, như cơ chế retry hoặc polling; nếu mỗi test chỉ cần một phản hồi cố định thì `thenReturn(value)` đơn giản hơn.

| Ý định | Cách phù hợp | Điều cần nhớ |
| --- | --- | --- |
| Giá mặc định và một ngoại lệ theo SKU | Stub rộng rồi stub hẹp bằng matcher. | Khai báo khớp sau ưu tiên trên phần giao nhau. |
| Lần gọi 1, 2, 3 trả kết quả khác nhau | `thenReturn(a, b, c)` hoặc chuỗi `thenReturn`/`thenThrow`. | Phản hồi phụ thuộc **thứ tự lời gọi**. |
| Phản hồi theo một hàm của đối số | `thenAnswer(...)` hoặc fake đơn giản. | Tránh quá nhiều vùng matcher chồng lấn. |
| Mỗi kịch bản có dữ liệu riêng | Test riêng, mock riêng. | Giữ setup độc lập và dễ đọc. |

## 7. Strict stubbing: dấu hiệu setup sai hoặc vùng chồng lấn bị che

Khi chạy với `MockitoExtension` ở mức strict stubbing thông thường, Mockito có thể phát hiện:

- **`UnnecessaryStubbingException`**: có stubbing không được sử dụng trong test. Điều này thường xảy ra khi khai báo quá nhiều vùng, hoặc stub hẹp bị stub rộng tạo sau che mất.
- **`PotentialStubbingProblem`**: một invocation có đối số khác với các stubbing của cùng phương thức, tùy ngữ cảnh và strictness. Nó có thể báo nhầm trong một số tình huống cố ý stub cùng phương thức với nhiều đối số bằng cú pháp `when(...)`.

Ví dụ chỉ có nhu cầu một SKU:

```java
// Dư thừa nếu test không bao giờ gọi "VIP-BOOK":
when(catalog.priceFor(anyString()))
        .thenReturn(new BigDecimal("100.00"));
when(catalog.priceFor("VIP-BOOK"))
        .thenReturn(new BigDecimal("70.00"));

// SUT chỉ xử lý "PEN" => VIP stub không mang giá trị kiểm thử.
```

Nếu thật sự cần nhiều stub của cùng phương thức, `doReturn(...).when(mock)...` hoặc cú pháp BDD `willReturn(...).given(mock)...` giúp **tránh đánh giá lời gọi vào mock ở thời điểm stubbing**, qua đó hạn chế nhầm lẫn giữa khai báo và invocation. Tuy nhiên, chúng **không hợp thức hóa** các stub không được dùng: bạn vẫn nên xóa setup thừa và assert đúng trường hợp dự kiến.

Đừng vội dùng `lenient()` chỉ để tắt lỗi. Hãy kiểm tra xem test có đang: dùng sai đối số, khai báo stub hẹp nhưng chỉ gọi stub rộng, đặt stubbing ở `@BeforeEach` không cần cho mọi test, hoặc cố kiểm thử quá nhiều kịch bản trong một phương thức không. Khi có lý do hợp lệ cho sự linh hoạt, hãy giới hạn leniency đúng phạm vi cần thiết thay vì vô hiệu hóa strictness trên toàn bộ suite.

## 8. Matcher trùng lấn: độ rộng khác nhau và các bẫy với `null`

Mockito có nhiều matcher, mỗi matcher diễn tả một tập đối số khác nhau:

| Matcher | Điều kiện chính | Điều dễ nhầm |
| --- | --- | --- |
| `eq("VIP-BOOK")` | Chuỗi bằng chính xác `"VIP-BOOK"`. | Không khớp `"vip-book"` nếu phân biệt hoa/thường. |
| `anyString()` | Bất kỳ `String` không `null`, gồm chuỗi rỗng. | **Không** khớp `null`. |
| `isNull()` | Giá trị `null`. | Không khớp chuỗi rỗng `""`. |
| `nullable(String.class)` | Giá trị `String` hoặc `null`. | Rộng hơn `anyString()`. |
| `any()` | Bất kỳ đối tượng nào, kể cả `null` khi dùng dạng không chỉ định class. | Có thể rộng quá mức, che trường hợp lỗi. |
| `argThat(predicate)` | Đối số thỏa điều kiện tùy chỉnh. | Cần xử lý `null` trong predicate nếu có thể nhận `null`. |

Ví dụ muốn trả giá cho chuỗi hợp lệ và ném lỗi khi truyền `null`:

```java
doReturn(new BigDecimal("100.00"))
        .when(catalog).priceFor(anyString());

doThrow(new IllegalArgumentException("SKU is required"))
        .when(catalog).priceFor(isNull());
```

`doThrow(...)` là API Mockito để stub exception; `isNull()` là matcher từ `ArgumentMatchers`. Nếu mục tiêu test là kiểm tra **SUT** có chặn SKU `null` trước khi gọi catalog, thường tốt hơn là assert lỗi từ SUT và xác nhận không có hiệu ứng bên ngoài; đừng dùng stub để thay thế logic validation mà mã nghiệp vụ phải tự thực hiện.

Một bẫy khác là trộn literal và matcher trong cùng một lời gọi nhiều tham số:

```java
// Sai: literal và matcher không được trộn trong một invocation.
// when(repo.find("BOOK", anyInt())).thenReturn(result);

// Đúng: mọi tham số được biểu diễn bằng matcher khi đã dùng matcher.
when(repo.find(eq("BOOK"), anyInt())).thenReturn(result);
```

Đoạn này là ví dụ cú pháp giả định `repo.find(String sku, int quantity)` và biến `result` có kiểu trả về phù hợp. Việc dùng `anyString`/`eq`/`anyInt` chỉ có ý nghĩa **trong phạm vi stubbing hoặc verification**, không phải điều kiện kiểm tra độc lập ngoài Mockito.

## 9. Khi vùng matcher phức tạp, cân nhắc một `Answer` hoặc fake

Nếu có quá nhiều quy tắc chồng lấn như `VIP-*`, `BOOK-*`, `VIP-BOOK-*`, `PROMO-*`, người đọc khó đoán stub nào thắng. Một stub dùng `thenAnswer` có thể biểu diễn rõ quan hệ giữa đối số và kết quả:

```java
when(catalog.priceFor(anyString())).thenAnswer(invocation -> {
    String sku = invocation.getArgument(0, String.class);

    if (sku.startsWith("VIP-")) {
        return new BigDecimal("70.00");
    }
    return new BigDecimal("100.00");
});
```

`Answer` được chạy **khi mock nhận lời gọi**, thay vì trả giá trị cố định. Nó phù hợp khi phản hồi là hàm đơn giản của đầu vào và việc liệt kê nhiều stub khiến test khó đọc. Song nếu bạn bắt đầu sao chép cả bộ thuật toán giá từ mã sản phẩm sang `Answer`, test có thể “đúng” dù cả hai cùng sai. Khi logic fake trở nên dài, hãy cân nhắc một **fake có trạng thái rõ ràng** (ví dụ kho giá trong `Map`) và test riêng quy tắc giá ở đơn vị thật chịu trách nhiệm tính toán.

```java
final class InMemoryPriceCatalog implements PriceCatalog {
    private final Map<String, BigDecimal> prices;

    InMemoryPriceCatalog(Map<String, BigDecimal> prices) {
        this.prices = new HashMap<>(prices);
    }

    @Override
    public BigDecimal priceFor(String sku) {
        if (!prices.containsKey(sku)) {
            throw new IllegalArgumentException("unknown SKU");
        }
        return prices.get(sku);
    }
}
```

Đây là minh họa một **fake** dùng `java.util.Map`, `java.util.HashMap` và `java.math.BigDecimal`; `PriceCatalog` được định nghĩa ở các mục trước. Mỗi test tạo fake mới với dữ liệu riêng, ví dụ `Map.of("VIP-BOOK", new BigDecimal("70.00"), "PEN", new BigDecimal("100.00"))` trên Java 9+. Fake thích hợp nếu người học muốn chuẩn bị một bảng dữ liệu nhiều đầu vào mà không phụ thuộc vào thứ tự khai báo matcher.

## 10. Assertion trước, verification chỉ cho tương tác quan trọng

Quy tắc stubbing dễ bị kiểm thử sai: test vô tình chứng minh rằng **mock trả lại đúng giá trị mình vừa stub**, thay vì chứng minh logic của SUT hoạt động. Ví dụ này ít giá trị:

```java
when(catalog.priceFor("BOOK"))
        .thenReturn(new BigDecimal("100.00"));
assertEquals(new BigDecimal("100.00"), catalog.priceFor("BOOK"));
```

Hãy gọi SUT thật, dùng assertion kiểm tra kết quả của nó, rồi chỉ verify nếu cần kiểm chứng hiệu ứng qua một ranh giới nghiệp vụ (thu tiền, gửi thông báo, ghi sự kiện). Với `InvoiceService` ở mục 5, việc `sut.total(...)` trả đúng `140.00` hoặc `300.00` đã phản ánh lựa chọn stub trong phép tính tổng.

Nếu dịch vụ còn gọi `PaymentGateway.charge(...)`, tương tác ấy đáng kiểm tra, bởi việc thu tiền sai hoặc thu hai lần là lỗi nghiệp vụ:

```java
verify(gateway).charge(eq("ORD-17"), eq(new BigDecimal("140.00")));
```

Đoạn này giả định `gateway` là mock của giao diện ứng dụng `PaymentGateway` có phương thức `charge(String, BigDecimal)`; nó minh họa **một API thanh toán ngoài SUT** và không nằm trong ví dụ `InvoiceService` chỉ trả tổng tiền. Tránh `verify(catalog).priceFor(...)` cho mọi nhánh chỉ để đoán trình tự tính giá. Khi cần kiểm tra nội dung DTO đã gửi ra ngoài, dùng `ArgumentCaptor` trong verification để assert các thuộc tính quan trọng, thay vì verify từng bước nội bộ.

## 11. Quy trình xử lý khi test trả giá trị không mong đợi

Nếu một lời gọi nhận phản hồi sai hoặc `null`, hãy kiểm tra theo thứ tự:

1. **Lời gọi thực tế là gì?** Kiểm tra đúng phương thức, kiểu đối số và giá trị đầu vào mà SUT truyền vào.
2. **Những stub nào khớp?** Liệt kê điều kiện `eq`, `anyString`, `argThat`, `nullable`, `isNull` liên quan.
3. **Stub khớp nào khai báo sau cùng?** Đây là stub được ưu tiên khi vùng tham số chồng lấn.
4. **Đang dùng ghi đè hay consecutive stubbing?** `thenReturn(a, b)` thay đổi theo **lần gọi**, còn nhiều khai báo thay đổi theo **thứ tự stub được thiết lập**.
5. **Có strict-stubbing warning không?** Xem stub không dùng, mismatch đối số và stubbing vô tình xảy ra từ `@BeforeEach`.
6. **Test đang kiểm tra SUT hay chỉ tự gọi mock?** Chuyển assertion về kết quả và hiệu ứng của SUT.

### Ví dụ nhanh: dự đoán phản hồi

Giả sử đã khai báo:

```java
doReturn("BASE").when(service).tier(anyString());
doReturn("VIP").when(service).tier(argThat(s ->
        s != null && s.startsWith("VIP-")));
doReturn("SPECIAL").when(service).tier(eq("VIP-BOOK"));
```

Với `service` là mock của một giao diện có `String tier(String sku)`:

| Đầu vào | Kết quả | Giải thích |
| --- | --- | --- |
| `"PEN"` | `"BASE"` | Chỉ khớp vùng rộng. |
| `"VIP-PEN"` | `"VIP"` | Khớp vùng rộng và vùng prefix; vùng prefix khai báo sau. |
| `"VIP-BOOK"` | `"SPECIAL"` | Khớp cả ba; stub chính xác khai báo sau cùng. |
| `null` | `null` theo mặc định của mock | Không khớp `anyString`, predicate có guard, hay `eq("VIP-BOOK")`. |

Nếu đảo thứ tự hai khai báo sau, `"VIP-BOOK"` sẽ trả `"VIP"`, dù matcher `eq("VIP-BOOK")` cụ thể hơn. Đây là lý do cần đọc **thứ tự** và **điều kiện** cùng lúc.

## 12. Tự kiểm tra

**1. Có `when(m.get(anyString())).thenReturn("A")` rồi `when(m.get("VIP")).thenReturn("B")`. `m.get("VIP")` trả gì?**  
`"B"` vì cả hai stub khớp nhưng stub `"VIP"` được khai báo sau. Trong setup phức tạp, cân nhắc `doReturn` để tránh đánh giá mock trong lúc restub.

**2. Nếu khai báo stub rộng sau stub hẹp thì Mockito có tự chọn stub hẹp không?**  
Không. Stub rộng có thể che stub hẹp khi nó được khai báo sau.

**3. Hai lần gọi `when(m.poll()).thenReturn("A")` rồi `when(m.poll()).thenReturn("B")` có làm lời gọi 1 trả `A` và lời gọi 2 trả `B` không?**  
Không. Đây là hai stubbing của cùng lời gọi; stubbing sau được ưu tiên. Muốn phản hồi liên tiếp, dùng `when(m.poll()).thenReturn("A", "B")`.

**4. Có phải `anyString()` khớp `null`?**  
Không. Dùng `isNull()`, `nullable(String.class)` hoặc matcher phù hợp nếu `null` là tình huống cần mô tả.

**5. Vì sao `when(m.get("X")).thenReturn(...)` có thể khó dùng khi `m.get("X")` đã được stub ném exception?**  
Vì biểu thức `m.get("X")` được đánh giá trong khi thiết lập `when(...)`, nên có thể gặp exception của stub trước. Dạng `doReturn(...).when(m).get("X")` tránh đánh giá đó.

**6. Test chỉ gọi một SKU nhưng stub cả chục SKU không liên quan; nên dùng `lenient()` hay làm gì?**  
Ưu tiên xóa stub không dùng hoặc chia thành nhiều test với mock độc lập. `lenient()` chỉ dùng khi có lý do cụ thể và giới hạn phạm vi.

**7. Khi đổi cách lấy giá nhưng tổng tiền và hiệu ứng thanh toán vẫn đúng, test tốt có nên thất bại vì thiếu `verify(catalog).priceFor(...)` không?**  
Không, nếu lời gọi catalog không phải hợp đồng nghiệp vụ. Hãy assert kết quả và verify hiệu ứng thật sự quan trọng.

**Ghi nhớ:** Với nhiều khai báo stubbing cho **cùng phương thức**, Mockito ưu tiên **stub khớp được khai báo sau cùng** trong vùng tham số chồng lấn. Điều này khác với **consecutive stubbing**, vốn chọn phản hồi theo số lần gọi. Hãy dùng matcher đúng phạm vi, đặt default trước ngoại lệ, dùng `doReturn` khi việc restub cần tránh đánh giá lời gọi, và giữ setup đủ nhỏ để mọi test chứng minh **kết quả của SUT** cùng những tương tác nghiệp vụ cần thiết.
