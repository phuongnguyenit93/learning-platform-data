# Spy trong Mockito và mối quan hệ với đối tượng thật

> **Chương:** Spy và mock một phần. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài học giải thích `spy` hoạt động thế nào khi đặt cạnh một đối tượng Java thật, khi nào phương thức thật được chạy, cách stubbing mà không vô tình tạo side effect và vì sao việc spy chính đối tượng đang kiểm thử có thể khiến test dễ vỡ. Kiến thức được đặt trong bối cảnh sử dụng test double, Mockito, stubbing, argument matcher, `verify` và `ArgumentCaptor` để cô lập phụ thuộc.

## 1. Spy là gì? Câu trả lời quan trọng nhất

**Mockito spy là một đối tượng được Mockito kiểm soát mà các phương thức chưa bị stub thường gọi tới phần triển khai thật.** Khác với mock thông thường, spy có thể giữ phần lớn hành vi thật và chỉ thay một số phương thức trong những trường hợp cần thiết.

Hãy hình dung một đối tượng tính phí vận chuyển:

```java
ShippingQuote quote = new ShippingQuote();
ShippingQuote spyQuote = Mockito.spy(quote);
```

Nếu gọi `spyQuote.quote(10_000)` mà chưa stub gì, phương thức thật `ShippingQuote.quote` sẽ chạy. Nếu stub `spyQuote.serviceFeeCents()`, phương thức `quote` vẫn có thể chạy thật nhưng lấy giá trị giả cho phần phí dịch vụ.

Có hai điểm **không được hiểu nhầm**:

1. **Spy không phải proxy live luôn ủy quyền mọi lời gọi cho chính instance `quote` ban đầu.** Khi truyền một object vào `Mockito.spy(realObject)`, Mockito tạo một đối tượng được spy dựa trên trạng thái của object đó. Thay đổi trạng thái của `realObject` sau này **không tự động đồng bộ** với spy và ngược lại.
2. **Spy vẫn là một Mockito mock theo nghĩa API kiểm thử.** `Mockito.mockingDetails(spy).isMock()` và `Mockito.mockingDetails(spy).isSpy()` đều có thể trả `true`. Điểm đặc biệt của spy là hành vi mặc định **gọi phương thức thật**, không phải bản chất “không phải mock”.

Điều này không có nghĩa Mockito luôn tạo một bản sao sâu (deep copy) của toàn bộ đồ thị object. Nếu instance có field trỏ đến một danh sách hoặc collaborator có thể thay đổi, một số tham chiếu bên trong có thể vẫn cùng trỏ tới đối tượng đó. Vì thế **đừng dựa vào spy để cô lập trạng thái như một cơ chế sao chép dữ liệu**.

## 2. Đặt spy trong hệ thống test double

| Loại test double | Hành vi chưa được cấu hình | Mục đích thường gặp | Rủi ro cần nhớ |
| --- | --- | --- | --- |
| **Mock (`mock(...)` hoặc `@Mock`)** | Thường trả giá trị mặc định: `null`, `0`, `false` hoặc giá trị rỗng tùy kiểu/Mockito version | Mô phỏng dependency và kiểm chứng tương tác | Test có thể chỉ kiểm tra các stub của chính nó, không chạy logic collaborator |
| **Spy (`spy(...)` hoặc `@Spy`)** | Thường gọi phương thức thật | Giữ hành vi thật của phần lớn object, thay một số lời gọi, quan sát tương tác | Có thể chạy I/O, thay đổi trạng thái, ném lỗi ngay khi stubbing |
| **Stub** | Là cách cung cấp phản hồi dự đoán được, có thể viết tay hoặc bằng Mockito | Điều khiển dữ liệu dependency trả về | Stub quá rộng hoặc không khớp đầu vào có thể che lỗi nghiệp vụ |
| **Fake** | Một triển khai hoạt động được nhưng giản lược, ví dụ repository trong bộ nhớ | Thay hệ thống thật mà vẫn lưu/truy vấn trạng thái | Có thể khác semantics của database thật; vẫn cần integration test |
| **SUT thật** | Chạy mã cần kiểm tra | Bảo vệ thuật toán và hợp đồng công khai | Nếu thay luôn SUT bằng mock, test không còn kiểm tra thuật toán |

Ví dụ cùng một phương thức:

```java
ShippingQuote mockQuote = Mockito.mock(ShippingQuote.class);
ShippingQuote spyQuote = Mockito.spy(new ShippingQuote());

long fromMock = mockQuote.quote(10_000); // Thường 0L khi chưa stub.
long fromSpy  = spyQuote.quote(10_000);  // Chạy phép tính thật.
```

**Spy có thể được dùng làm collaborator trong test một service khác**, hoặc dùng để minh họa partial mocking của một lớp. Tuy nhiên, với unit test của chính `ShippingQuote`, cách mạnh nhất thường là tạo **`new ShippingQuote()`** và assert kết quả, không phải tạo spy rồi verify mọi cuộc gọi nội bộ.

## 3. Ví dụ Java: phương thức thật chạy mặc định trên spy

Đặt mã dưới đây trong `src/main/java/training/mockspy/ShippingQuote.java`. Ví dụ sử dụng Java 17 trở lên, chỉ dùng logic nội bộ, không có mạng hoặc database.

```java
package training.mockspy;

public class ShippingQuote {
    private int quoteCalls;

    public long quote(long subtotalCents) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("subtotal must be nonnegative");
        }

        quoteCalls++;
        return Math.addExact(subtotalCents, serviceFeeCents());
    }

    public long serviceFeeCents() {
        return 2_500L;
    }

    public int quoteCalls() {
        return quoteCalls;
    }
}
```

Lớp này có ba hành vi quan sát được:

- `quote(...)` kiểm tra đầu vào, tăng biến đếm và tính tổng.
- `serviceFeeCents()` trả phí dịch vụ mặc định là 2.500 xu.
- `quoteCalls()` trả số lần `quote` thật đã chạy trên **instance đang được gọi**.

Với `spy(new ShippingQuote())`, `quote` và `serviceFeeCents` vẫn chạy như mã Java bình thường khi chưa có stubbing. Chính đặc tính đó khiến spy có khả năng gây side effect.

### 3.1. Unit test so sánh mock và spy

Đặt test trong `src/test/java/training/mockspy/ShippingQuoteTest.java`:

```java
package training.mockspy;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.mockingDetails;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

class ShippingQuoteTest {

    @Test
    void mockThongThuongKhongChayPhepTinhKhiChuaStub() {
        ShippingQuote quote = mock(ShippingQuote.class);

        assertEquals(0L, quote.quote(10_000));
        verify(quote).quote(10_000);
    }

    @Test
    void spyChayPhepTinhThatKhiChuaStub() {
        ShippingQuote quote = spy(new ShippingQuote());

        assertEquals(12_500L, quote.quote(10_000));
        assertEquals(1, quote.quoteCalls());
        verify(quote).quote(10_000);

        assertTrue(mockingDetails(quote).isMock());
        assertTrue(mockingDetails(quote).isSpy());
    }
}
```

Ở test thứ nhất, `verify(quote).quote(10_000)` chỉ xác minh lời gọi trên mock; nó **không chứng minh thuật toán `quote` đã được thực hiện**. Test thứ hai cho thấy spy thực sự chạy thuật toán khi không stub. Việc tăng `quoteCalls` trên spy là một dấu hiệu trạng thái thay đổi bởi code thật, không phải hành vi mặc định của mock thông thường.

Những test trên có mục đích **minh họa sự khác nhau giữa cơ chế mock và spy**. Trong test nghiệp vụ, không nhất thiết phải xác minh `quoteCalls()` hoặc `verify(quote).quote(...)`: nếu yêu cầu chỉ là tính tổng đúng, một assertion về kết quả với đối tượng thật thường đơn giản hơn.

## 4. Spy nhận trạng thái ban đầu, không sống cùng một instance gốc

Đây là điểm rất dễ nhầm khi đọc câu “spy đối tượng thật”.

Đặt lớp bên dưới trong `src/main/java/training/mockspy/BalanceLedger.java`:

```java
package training.mockspy;

public class BalanceLedger {
    private int balance;

    public BalanceLedger(int initialBalance) {
        this.balance = initialBalance;
    }

    public void credit(int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        balance += amount;
    }

    public int balance() {
        return balance;
    }
}
```

Test thể hiện quan hệ giữa instance gốc và spy:

```java
package training.mockspy;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

class BalanceLedgerTest {

    @Test
    void spyKhongDongBoBienPrimitiveVoiObjectGoc() {
        BalanceLedger original = new BalanceLedger(100);
        BalanceLedger spied = spy(original);

        assertNotSame(original, spied);
        assertEquals(100, spied.balance());

        original.credit(50);
        assertEquals(150, original.balance());
        assertEquals(100, spied.balance());

        spied.credit(25);
        assertEquals(125, spied.balance());
        assertEquals(150, original.balance());

        verify(spied).credit(25);
    }
}
```

Ở đây, hai giá trị `balance` thuộc **hai instance khác nhau**. Mockito spy không phải một “cửa sổ” đang đọc/ghi trực tiếp vào cùng field `balance` của `original`.

**Giới hạn của ví dụ:** field `balance` là primitive `int`, nên dễ nhìn thấy sự độc lập. Nếu `BalanceLedger` giữ một tham chiếu tới một `List` có thể thay đổi, việc tạo spy không bảo đảm clone sâu danh sách đó. Test cần cô lập mutable reference thì phải tự cấp trạng thái riêng hoặc cấu trúc đối tượng phù hợp, không suy luận từ phép thử này rằng mọi state đều được copy độc lập.

**Lời khuyên:** Khi một test đã tạo spy để thao tác, hãy dùng chính **đối tượng spy** trong các assertion và verification. Đừng gọi thao tác trên `original` rồi mong `verify(spied)` nhìn thấy các lời gọi đó.

## 5. Cú pháp quan trọng nhất: doReturn(...).when(spy) thay vì when(spy.method())

Vì spy gọi phương thức thật mặc định, cú pháp stubbing quen thuộc có thể mang rủi ro:

```java
// Khi Java đánh giá đối số của when(...),
// lời gọi spy.serviceFeeCents() có thể chạy thật.
when(spyQuote.serviceFeeCents()).thenReturn(0L);
```

Trong trường hợp `serviceFeeCents()` chỉ trả hằng số, lời gọi thật có thể không tạo vấn đề rõ ràng. Nhưng nếu phương thức thật đọc file, gọi HTTP, tăng bộ đếm hoặc ném ngoại lệ, **tác dụng phụ đã xảy ra ngay tại bước Arrange**.

Dạng stubbing an toàn hơn để tránh chạy phương thức thật khi khai báo stub:

```java
import static org.mockito.Mockito.doReturn;

// Không gọi serviceFeeCents() thật trong lúc thiết lập.
doReturn(0L).when(spyQuote).serviceFeeCents();
```

Sau khi stub, khi code gọi `serviceFeeCents()` trên spy với điều kiện khớp, Mockito trả `0L` thay vì chạy thân phương thức đó. Các phương thức khác chưa bị stub vẫn mặc định dùng mã thật.

### 5.1. Test partial stubbing với lớp ShippingQuote

Đặt test bổ sung trong một class cùng package, hoặc thêm method vào `ShippingQuoteTest` của mục 3:

```java
@Test
void chiThayPhiDichVuConQuoteVanChayThat() {
    ShippingQuote spyQuote = spy(new ShippingQuote());

    doReturn(0L).when(spyQuote).serviceFeeCents();
    long actual = spyQuote.quote(10_000);

    assertEquals(10_000L, actual);
    assertEquals(1, spyQuote.quoteCalls());

    verify(spyQuote).serviceFeeCents();
}
```

Để biên dịch snippet khi đặt trong `ShippingQuoteTest`, bổ sung các static import `org.mockito.Mockito.doReturn`, cùng các import đã có. Không cần thêm `MockitoExtension` nếu dùng `spy(...)` trực tiếp.

**Giải thích:** `quote` vẫn được thực hiện trên spy; đến lời gọi `serviceFeeCents`, Mockito dùng stub để trả phí bằng 0. Đó chính là “mock một phần”: thay hành vi của một phần đối tượng mà giữ phần còn lại chạy thật.

**Giới hạn thiết kế:** Nếu đây là test sản phẩm cho chính thuật toán của `ShippingQuote`, stub một phương thức nội bộ của SUT có thể che lỗi và khiến test phụ thuộc cách `quote` được viết. Dùng ví dụ để hiểu công cụ, nhưng với code mới hãy cân nhắc tách phần cung cấp phí thành dependency rõ ràng thay vì partial mock của SUT.

## 6. Cạm bẫy thực tế: lời gọi thật ném ngoại lệ ngay khi thiết lập stub

Xem một collaborator legacy như sau:

```java
package training.mockspy;

public class RemoteRateDirectory {
    public String loadRate(String sku) {
        throw new IllegalStateException("External rate service not available");
    }

    public String describe(String sku) {
        return "rate=" + loadRate(sku);
    }
}
```

Khi dùng spy, cú pháp `when(spy.loadRate(...)).thenReturn(...)` không chỉ “ghi nhận kế hoạch”; Java phải **thực thi biểu thức `spy.loadRate(...)`** trước khi truyền kết quả vào `when`.

Ví dụ test minh họa:

```java
package training.mockspy;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

class RemoteRateDirectoryTest {

    @Test
    void whenTrenSpyCoTheGoiHamThatNgayLucStub() {
        RemoteRateDirectory rates = spy(new RemoteRateDirectory());

        assertThrows(IllegalStateException.class, () ->
                when(rates.loadRate("SKU-1")).thenReturn("LOW")
        );
    }

    @Test
    void doReturnKhongGoiRateThatKhiThietLap() {
        RemoteRateDirectory rates = spy(new RemoteRateDirectory());

        doReturn("LOW").when(rates).loadRate("SKU-1");

        // describe() chạy thật, loadRate() nhận dữ liệu đã stub.
        assertEquals("rate=LOW", rates.describe("SKU-1"));
    }
}
```

Hai test trên là kịch bản **chẩn đoán**, không phải lời khuyến khích viết test mà phương thức thật ném ngoại lệ vô cớ. Trong dự án thực tế, tránh tạo spy của adapter mạng nếu một mock interface có thể mô phỏng `loadRate` mà vẫn cho SUT chạy mã thật.

### 6.1. doReturn phù hợp khi nào?

- Spy có phương thức thật truy cập tài nguyên tốn kém hoặc dễ gây side effect.
- Phương thức thật ném ngoại lệ với dữ liệu được dùng trong bước Arrange.
- Bạn có chủ đích partial mock một collaborator legacy để kiểm tra hành vi khác.
- Có nhiều tầng phụ thuộc và test chưa thể refactor lập tức; sử dụng làm cầu nối với phạm vi rõ ràng.

Dù hữu ích, `doReturn(...)` không hợp thức hóa mọi loại partial mocking. Hãy hỏi vì sao test cần thay chính phương thức của một object thật: có nên đưa phần thay đổi ấy thành dependency được inject không?

## 7. Các biến thể do-style thường dùng với spy

Trong Mockito, nhóm API `doReturn`, `doThrow`, `doAnswer`, `doNothing` và `doCallRealMethod` giúp tránh những trường hợp lập trình viên vô tình chạy phương thức thật khi thiết lập stubbing.

| API | Ý nghĩa | Tình huống điển hình |
| --- | --- | --- |
| `doReturn(value).when(spy).method(args)` | Trả giá trị đã chỉ định, không gọi phương thức thật lúc setup | Chặn một phương thức trả value trên spy. |
| `doThrow(exception).when(spy).voidMethod(args)` | Khi lời gọi khớp xảy ra, ném ngoại lệ | Mô phỏng lỗi của một thao tác void. |
| `doNothing().when(spy).voidMethod(args)` | Khi lời gọi khớp xảy ra, không thực thi thân hàm void | Tránh thao tác ghi file hoặc gửi thông báo của spy. |
| `doAnswer(answer).when(spy).method(args)` | Tùy biến kết quả dựa trên invocation khi được gọi | Tạo kịch bản phản hồi cần xem argument hoặc có logic theo lượt gọi. |
| `doCallRealMethod().when(mockOrSpy).method(args)` | Cấu hình một lời gọi thực thi phương thức thật | Chỉ khi object/đối tượng nền được khởi tạo phù hợp và có lý do rõ ràng. |

### 7.1. doThrow cho phương thức void

Với `BalanceLedger` ở mục 4:

```java
BalanceLedger ledger = spy(new BalanceLedger(100));

doThrow(new IllegalStateException("ledger unavailable"))
        .when(ledger).credit(50);

assertThrows(IllegalStateException.class, () -> ledger.credit(50));
assertEquals(100, ledger.balance());
```

Đây là ví dụ cú pháp, giả định trong test đã import `doThrow` và các JUnit assertion. `credit` là phương thức `void`; `when(ledger.credit(50))` không biên dịch vì biểu thức trả `void`.

### 7.2. doNothing khi cần ngăn side effect của void

```java
BalanceLedger ledger = spy(new BalanceLedger(100));

doNothing().when(ledger).credit(50);
ledger.credit(50);

// Thân credit() không chạy; số dư không đổi.
assertEquals(100, ledger.balance());
verify(ledger).credit(50);
```

**Không nên dùng `doNothing` để che tương tác cần kiểm thử.** Với `BalanceLedger` thật, test thuật toán cộng số dư phải để `credit` chạy. Chỉ chặn thao tác khi bài test thuộc một hành vi khác, và nếu thường xuyên phải làm vậy, nên đánh giá thiết kế để tách dependency.

### 7.3. doAnswer với trường hợp cần phản hồi động

Giả sử `RemoteRateDirectory.loadRate(String)` là một phương thức trả `String`. Có thể tạo phản hồi theo SKU:

```java
RemoteRateDirectory rates = spy(new RemoteRateDirectory());

doAnswer(invocation -> {
    String sku = invocation.getArgument(0, String.class);
    return sku.startsWith("VIP-") ? "LOW" : "NORMAL";
}).when(rates).loadRate(anyString());

assertEquals("rate=LOW", rates.describe("VIP-7"));
assertEquals("rate=NORMAL", rates.describe("SKU-8"));
```

Đoạn này cần import `doAnswer` và `anyString`. Vì đây là mockito stubbing, đối số `anyString()` chỉ dùng trong ngữ cảnh của Mockito; không phải dữ liệu thật để đưa vào SUT.

Nếu cần phản hồi cố định cho một hoặc hai trường hợp, `doReturn` với đối số cụ thể thường dễ đọc hơn `doAnswer`.

## 8. Dùng @Spy trong JUnit Jupiter và sự khác biệt với @Mock, @InjectMocks

Thay vì gọi `spy(new ...)` trực tiếp, Mockito hỗ trợ annotation `@Spy` để chuẩn bị spy theo vòng đời test.

```java
package training.mockspy;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;

@ExtendWith(MockitoExtension.class)
class ShippingQuoteAnnotationTest {

    @Spy
    ShippingQuote quote = new ShippingQuote();

    @Test
    void spyDuocKhoiTaoVaStubMotPhan() {
        doReturn(500L).when(quote).serviceFeeCents();

        assertEquals(10_500L, quote.quote(10_000));
    }
}
```

Trong JUnit Jupiter, `MockitoExtension` khởi tạo và quản lý các field annotation. Dùng `@Spy ShippingQuote quote = new ShippingQuote()` giúp người đọc thấy rõ object ban đầu và cấu hình spy. Tùy class và phiên bản Mockito, `@Spy` trên field chưa khởi tạo có thể yêu cầu constructor phù hợp; **khai báo instance tường minh** thường dễ hiểu hơn khi class có constructor cần tham số.

**Phân biệt đúng ba annotation:**

- `@Mock Dependency dep`: tạo mock, không mặc định chạy logic thật của `Dependency`.
- `@Spy Dependency dep = new Dependency()`: tạo spy từ đối tượng đã khởi tạo; mặc định các phương thức chưa stub chạy thật.
- `@InjectMocks Service sut`: Mockito cố tạo/lắp ghép một **SUT thật** rồi tiêm các mock/spy đã có vào nó. `@InjectMocks` không tự biến `sut` thành spy hoặc mock.

Có thể dùng `@Spy` cho collaborator được truyền vào SUT qua constructor, nhưng khi mục tiêu chỉ cần kiểm soát phản hồi từ dependency, `@Mock` thường an toàn và rõ ràng hơn.

### 8.1. Có cần @InjectMocks để tạo spy không?

**Không.** `@Spy` và `Mockito.spy(instance)` tự tạo một spy hợp lệ cho đối tượng phù hợp. `@InjectMocks` chỉ phục vụ nhu cầu lắp ghép các collaborator vào đối tượng nhận annotation.

Một cách rõ ràng không cần `@InjectMocks`:

```java
@Mock
PaymentGateway gateway;

@Spy
ShippingQuote quote = new ShippingQuote();

@Test
void testService() {
    PaymentService sut = new PaymentService(gateway, quote);
    // Stubbing gateway, gọi SUT thật, assert kết quả...
}
```

Đây là **mã minh họa về wiring**, giả định trong dự án có `PaymentService(PaymentGateway, ShippingQuote)`. Không cần sử dụng chính ví dụ này như một file compile độc lập khi chưa định nghĩa hai kiểu còn lại.

## 9. Ranh giới quan trọng: spy chính SUT hay spy collaborator?

Việc spy **chính SUT** đôi khi được gọi là *partial mocking*. Cách làm này hợp lý khi đã có code legacy khó thay đổi và cần cô lập tạm một phương thức. Tuy nhiên, test rất dễ rơi vào hai dạng sai:

1. **Test chỉ xác nhận spy đã được stub đúng:** dùng `doReturn(expected).when(sutSpy).calculate(...)` rồi `assertEquals(expected, sutSpy.calculate(...))`. Thuật toán `calculate` đã không chạy, nên test không kiểm tra hành vi thật.
2. **Test đóng đinh chuỗi gọi nội bộ:** stub phương thức private/phương thức con theo ý đồ, verify từng bước bên trong rồi fail khi refactor hợp lệ dù output đúng.

### Ví dụ nên tránh trong unit test nghiệp vụ

```java
ShippingQuote sut = spy(new ShippingQuote());

// Đã thay chính phương thức đang muốn kiểm tra!
doReturn(10_000L).when(sut).quote(10_000L);

assertEquals(10_000L, sut.quote(10_000L)); // Test ít giá trị.
```

Test này chủ yếu khẳng định mock trả đúng giá trị mà test tự khai báo. Với thuật toán cộng phí của `ShippingQuote`, test tốt hơn:

```java
ShippingQuote sut = new ShippingQuote();

assertEquals(12_500L, sut.quote(10_000L));
```

Nếu `ShippingQuote` cần dữ liệu giá lấy từ hệ thống ngoài, thiết kế tốt hơn thường là nhận một interface như `FeeProvider` qua constructor. Khi đó stub/mock `FeeProvider`, còn `ShippingQuote` thật thực hiện phép tính cần kiểm tra.

### Khi spy collaborator có thể hợp lý

- Một collaborator thật là đối tượng in-memory đơn giản có nhiều hành vi muốn giữ nguyên, chỉ cần thay một nhánh rõ ràng.
- Bạn đang tạo characterization test cho legacy code và chưa thể tách toàn bộ I/O.
- Bạn cần quan sát một tương tác trên đối tượng vẫn chạy phần lớn logic thật, nhưng việc verify có giá trị nghiệp vụ cụ thể.

Dù trong tình huống này, hãy tự hỏi: **Một fake viết tay có dễ hiểu và ổn định hơn spy không?** Với repository in-memory, fake thường thuận tiện nếu test cần thao tác lưu/tìm nhiều lần.

## 10. Verification, matcher và ArgumentCaptor với spy

Spy vẫn là đối tượng Mockito có thể nhận verification:

```java
ShippingQuote quote = spy(new ShippingQuote());
quote.quote(20_000);

verify(quote).quote(20_000);
verify(quote).serviceFeeCents();
```

Đoạn trên minh họa việc Mockito ghi nhận lời gọi; hai lệnh verify có thể hợp lệ vì `quote` thật gọi `serviceFeeCents` qua spy. Tuy nhiên, **verification của method nội bộ** sẽ gắn test vào implementation. Nếu yêu cầu chỉ là tổng bằng 22.500 xu, `assertEquals(22_500L, quote.quote(20_000))` hoặc đối tượng thật là đủ.

### 10.1. Matcher vẫn tuân thủ quy tắc chung

Ví dụ `RemoteRateDirectory` nhận SKU:

```java
doReturn("NORMAL").when(rates).loadRate(anyString());
verify(rates).loadRate("SKU-8");
```

`rates` trong snippet là spy đã được khởi tạo và `describe("SKU-8")` đã được gọi. Với nhiều tham số, nếu một đối số dùng matcher (`anyString()`, `eq(...)`...), **mọi tham số của cùng lời gọi Mockito phải dùng matcher**. Không dùng `anyString()` để che bug nếu chính SKU cụ thể cần kiểm tra.

### 10.2. ArgumentCaptor dùng khi đối số của collaborator là kết quả cần bảo vệ

Giả sử SUT tạo một `AuditEvent` rồi truyền tới `AuditSink`. Ta muốn bảo vệ nội dung event, không phải các bước gọi nội bộ.

```java
ArgumentCaptor<AuditEvent> captor =
        ArgumentCaptor.forClass(AuditEvent.class);

verify(auditSink).write(captor.capture());

AuditEvent event = captor.getValue();
assertEquals("PAID", event.type());
```

Đoạn này là **ví dụ API**, giả định `AuditEvent` và `AuditSink` được định nghĩa ở project và `auditSink` là mock/spy collaborator đã nhận một invocation. Có thể dùng `verify(auditSink).write(expected)` thay cho captor nếu object có `equals` phù hợp. Không cần spy để dùng `ArgumentCaptor`; một mock collaborator thông thường cũng ghi nhận đối số.

### 10.3. Verification đủ để bảo vệ contract, không hơn

Hãy xác minh tương tác thật sự quan trọng, ví dụ:

- Không gửi email nếu thanh toán thất bại.
- Chỉ lưu một biên nhận với mã giao dịch đúng.
- Không gọi API phát sinh phí khi đầu vào chưa hợp lệ.

Đừng đặt `verifyNoMoreInteractions(spy)` sau mọi test. Khi spy chạy mã thật, nó có thể gọi nhiều phương thức nội bộ và việc kiểm soát mọi invocation khiến test đặc biệt nhạy với refactor.

## 11. Trạng thái, constructor, side effect và các giới hạn thực tế

### 11.1. Trạng thái có thể thay đổi vì method thật

Một spy không bảo vệ bạn khỏi việc `save()` ghi file, `send()` gửi email hay `charge()` gọi thanh toán thật. Nếu spy là một adapter bên ngoài, **ngay cả việc gọi method trong bước Arrange** cũng có thể phát sinh side effect.

Cách phòng tránh:

- Ưu tiên mock interface ở ranh giới HTTP/database/payment.
- Nếu vẫn cần spy, chỉ dùng trên object có trạng thái test an toàn, hoặc stub đúng lời gọi nguy hiểm bằng do-style **trước** khi dùng nó.
- Không gọi `when(spy.unsafeMethod()).thenReturn(...)` theo phản xạ.
- Tách phần xử lý thuần khỏi I/O khi có thể.

### 11.2. Spy không phải deep clone và cũng không phải delegation tới instance ban đầu

Như ví dụ `BalanceLedger`, trạng thái field primitive trên spy và object gốc không tự đồng bộ. Tuy nhiên các reference bên trong có thể chia sẻ mutable object. Đừng mặc định mọi thay đổi từ một phía đều độc lập hoặc được đồng bộ; hãy thiết kế test sử dụng một đối tượng rõ ràng, tránh chia sẻ mutable state giữa các test.

### 11.3. Phương thức final, private, static và runtime Mockito

Khả năng spy/stub/verify với lớp hoặc phương thức `final` phụ thuộc vào phiên bản Mockito, mock maker, JDK và cấu hình instrumentation. Trong Mockito hiện đại dùng inline mock maker, nhiều trường hợp final được hỗ trợ, nhưng **không mặc nhiên trên mọi runtime**. Private method không phải API Mockito stubbing/verification trực tiếp để kiểm tra logic nội bộ; static mocking thuộc cơ chế khác và phải quản lý phạm vi riêng.

Nếu gặp lỗi Byte Buddy hoặc mock maker khi tạo spy, đó có thể là vấn đề cấu hình môi trường chứ không phải sự khác biệt về hành vi spy và mock. Không đổi toàn bộ thiết kế để né lỗi cấu hình, nhưng cũng đừng vì có thể mock final/static mà phụ thuộc quá sâu vào chúng.

### 11.4. Partial mocking không thay thế kiểm thử hợp đồng của adapter

Một test dùng spy rồi stub network call không chứng minh adapter thật truy cập dịch vụ đúng. Nếu muốn biết REST client, SQL query, authentication hay serialization có đúng, cần test integration/contract thích hợp. Unit test có spy chỉ bảo vệ hành vi trên đường được chạy và dữ liệu đã stub.

## 12. Các lỗi và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Test gọi HTTP/database ngay trong `when(spy.method())` | Method thật được Java đánh giá khi setup | Dùng `doReturn(...).when(spy).method()` hoặc thay collaborator bằng mock. |
| `NullPointerException` khi spy gọi method thật | Instance thật có dependency/trạng thái chưa được khởi tạo | Dựng object hợp lệ; không mong Mockito tự cung cấp toàn bộ dependency. |
| Thay trạng thái object gốc nhưng spy không đổi | `spy(original)` không phải delegation live | Gọi thao tác và assert trên chính spy, hoặc dùng đối tượng thật khi không cần spy. |
| Thay đổi trên object tham chiếu bên trong xuất hiện ở cả hai | Các field reference có thể vẫn chia sẻ mutable object | Cấp dependency/state riêng, không giả định spy deep clone. |
| `verify(spy).method()` báo không gọi | Test gọi method trên object gốc hoặc instance khác | Kiểm tra instance mà SUT thực sự sử dụng và nơi gọi xảy ra. |
| `UnnecessaryStubbingException` | Stub một phương thức không được test sử dụng | Bỏ stub thừa hoặc chuyển setup vào test cần nó. |
| Test xanh sau khi stub chính method cần kiểm tra | Thuật toán thật bị thay thế | Bỏ stub trên SUT, assert output của code thật. |
| `NotAMockException` khi verify một object thường | Object được tạo bằng `new`, không phải spy/mock | Verify đúng mock collaborator hoặc dùng assertion trên object thật. |
| Test fail sau refactor dù output đúng | Verify nội bộ của spy quá chặt | Giữ output và side effect thuộc contract, bỏ kiểm tra lời gọi không quan trọng. |
| Lỗi với final class/method | Cơ chế mock maker/JDK không hỗ trợ tình huống đó | Kiểm tra phiên bản Mockito, Byte Buddy, agent và runtime. |
| Phương thức void vẫn chạy thật khi không stub | Spy mặc định gọi method thật | Dùng `doNothing`/`doThrow` có chủ đích hoặc mock thay vì spy. |

**Thứ tự chẩn đoán:** xem code test đã tạo spy từ instance nào, phương thức thật nào có thể chạy lúc Arrange, đối tượng nào SUT đang sử dụng, và lời gọi nào cần stub. Sau đó mới xem đến matcher, strict stubbing hoặc mock maker.

## 13. Khi nào chọn spy? Một cây quyết định ngắn

```text
Cần kiểm tra hành vi của một lớp?
  |
  +-- Lớp này là SUT và thuật toán có thể chạy an toàn?
  |       -> Dùng đối tượng thật; assert output.
  |
  +-- Đó là dependency bên ngoài (HTTP, DB, email, thanh toán)?
  |       -> Ưu tiên mock interface hoặc fake/stub phù hợp.
  |
  +-- Có collaborator thật, phần lớn hành vi cần giữ,
  |   nhưng đúng một hành vi cần thay cho kịch bản?
  |       -> Cân nhắc spy và do-style stubbing.
  |
  +-- Phải stub nhiều phương thức nội bộ của chính SUT?
          -> Xem lại thiết kế; tách dependency, factory hoặc adapter.
```

**Hai câu hỏi trước khi quyết định:**

1. Nếu bỏ spy và dùng đối tượng thật/một fake đơn giản, test có rõ hơn không?
2. Nếu refactor SUT nhưng vẫn giữ contract, test này có còn pass không?

Nếu câu trả lời chỉ ra spy khiến test phức tạp hơn và lệ thuộc vào cách triển khai, chọn giải pháp ít can thiệp hơn.

## 14. Bài thực hành tự kiểm tra

### Bài A — Phân biệt mock và spy

Với `ShippingQuote` ở mục 3, tạo `mock(ShippingQuote.class)` và `spy(new ShippingQuote())`. Không stub gì, lần lượt gọi `quote(10_000)`. Dự đoán giá trị trả về và giải thích tại sao chỉ spy chạy mã thật. Dùng `mockingDetails(...).isMock()` và `isSpy()` để kiểm chứng loại đối tượng.

### Bài B — Thấy sự khác biệt giữa object gốc và spy

Tạo `BalanceLedger original = new BalanceLedger(100)`, `BalanceLedger spied = spy(original)`. Gọi `original.credit(50)` rồi `spied.credit(25)`. Dự đoán hai số dư. Giải thích tại sao không thể coi spy là proxy sống của object gốc và trường hợp nào một mutable reference có thể khiến trạng thái vẫn chia sẻ.

### Bài C — Sửa stubbing nguy hiểm

Với `RemoteRateDirectory`, viết test cho `describe("SKU-1")` trả `"rate=LOW"` mà không để method `loadRate` thật ném ngoại lệ khi setup. So sánh `when(spy.loadRate(...)).thenReturn(...)` và `doReturn(...).when(spy).loadRate(...)`.

### Bài D — Dùng doThrow/doNothing cho void

Tạo spy của `BalanceLedger`. Stub `credit(50)` bằng `doNothing` rồi xác minh số dư không đổi. Sau đó viết một test **riêng** dùng `doThrow` để giả lập lỗi. Giải thích vì sao test thuật toán cộng số dư không nên stub chính `credit`.

### Bài E — Phát hiện test dễ vỡ vì partial mocking

Cho đoạn:

```java
ShippingQuote sut = spy(new ShippingQuote());
doReturn(0L).when(sut).serviceFeeCents();
assertEquals(10_000L, sut.quote(10_000));
verify(sut).serviceFeeCents();
```

Hãy đề xuất một phiên bản **không cần spy** nếu phí dịch vụ có thể cung cấp qua interface `FeeProvider`. Mô tả test nên stub `FeeProvider`, tạo `ShippingQuote` thật và assert tổng tiền. Chỉ verify lời gọi fee provider nếu đó là yêu cầu có ý nghĩa.

### Checklist trước khi sử dụng @Spy / spy(...)

- [ ] Tôi hiểu spy vẫn là Mockito mock nhưng mặc định **chạy phương thức thật** khi chưa stub.
- [ ] Tôi không hiểu `spy(original)` là delegation live đồng bộ state với `original`.
- [ ] Tôi không kỳ vọng một phép sao chép sâu toàn bộ mutable graph.
- [ ] Tôi xác định phương thức thật nào có thể gây I/O hoặc side effect lúc Arrange/Act.
- [ ] Khi cần stub spy an toàn, tôi ưu tiên `doReturn`/`doThrow`/`doNothing` đúng tình huống.
- [ ] Tôi không stub chính phương thức mà test đang cố kiểm tra thuật toán.
- [ ] Tôi dùng `@Spy` với `MockitoExtension` khi muốn annotation được khởi tạo theo vòng đời JUnit.
- [ ] Tôi phân biệt rõ `@Spy`, `@Mock` và `@InjectMocks`.
- [ ] Tôi verify hành vi quan trọng, không đếm mọi lời gọi nội bộ của spy.
- [ ] Tôi chọn mock/fake/constructor injection khi chúng giữ test đơn giản và ít phụ thuộc implementation hơn.

**Kết luận:** Spy trong Mockito là một **mock có hành vi mặc định gọi phương thức thật**, chứ không phải một tham chiếu luôn ủy quyền trực tiếp cho instance gốc. Điều này khiến spy hữu ích trong một số bài toán partial mocking, nhưng cũng mang theo side effect và rủi ro stubbing chạy code thật. Hãy dùng `doReturn(...).when(spy)` khi cần chặn lời gọi thật lúc chuẩn bị, giữ SUT chạy logic cần kiểm tra, và giới hạn verify vào những tương tác đúng với contract để test bền sau refactor.

