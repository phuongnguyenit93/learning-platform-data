# Khai báo hành vi cho phương thức nạp chồng

Trong Java, **nạp chồng phương thức** (*method overloading*) nghĩa là một kiểu có nhiều phương thức cùng tên nhưng khác danh sách tham số. Với Mockito, ta có thể stub riêng từng overload bằng `when(...).thenReturn(...)`, song cần nắm một quy tắc quan trọng: **trình biên dịch Java chọn overload trước; Mockito chỉ cấu hình lời gọi mà Java đã chọn**.

Điều này giải thích vì sao `when(mock.find(any()))` đôi khi không biên dịch được, vì sao `null` gây nhập nhằng, và vì sao một stub cho `find(String)` không tự áp dụng lên `find(UUID)`. Bài học thuộc chương **Khai báo giá trị trả về** của module mocking Java: mục tiêu là cấu hình đúng phản hồi của test double, sử dụng matcher có kiểu khi cần, đồng thời kiểm thử kết quả nghiệp vụ thay vì phụ thuộc vào chi tiết triển khai.

## 1. Hiểu sự khác nhau giữa overload và override

Xét một interface tra cứu đơn giá:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

interface PriceCatalog {
    BigDecimal unitPrice(String sku);
    BigDecimal unitPrice(UUID productId);
    BigDecimal unitPrice(String sku, String market);
}
~~~

Đây là ba phương thức nạp chồng vì cùng tên `unitPrice` nhưng khác số lượng hoặc kiểu tham số:

| Overload | Ý nghĩa ví dụ | Cách gọi |
| --- | --- | --- |
| `unitPrice(String sku)` | Tìm giá theo mã SKU | `catalog.unitPrice("SKU-42")` |
| `unitPrice(UUID productId)` | Tìm giá theo định danh sản phẩm | `catalog.unitPrice(productId)` |
| `unitPrice(String sku, String market)` | Tìm giá theo SKU và thị trường | `catalog.unitPrice("SKU-42", "VN")` |

**Overloading** được phân giải tại thời điểm biên dịch theo kiểu tĩnh của đối số và các quy tắc lựa chọn overload của Java. **Overriding** là một class triển khai/ghi đè phương thức của kiểu cha; một lời gọi đến phương thức instance được chọn có thể dispatch đến triển khai phù hợp lúc chạy. Hai khái niệm có thể xuất hiện cùng nhau nhưng giải quyết hai vấn đề khác nhau.

Không thể tạo hai overload chỉ khác **kiểu trả về**:

~~~java
// KHÔNG hợp lệ: cùng tên và cùng danh sách tham số.
// String find(String sku);
// BigDecimal find(String sku);
~~~

Tương tự, Java không cho phép phân biệt hai overload chỉ bằng đối số generic bị xóa thành cùng kiểu sau *type erasure*; ví dụ `find(List<String>)` và `find(List<UUID>)` trong cùng một kiểu gây xung đột chữ ký sau erasure.

## 2. Java chọn overload, Mockito chọn phản hồi

Quy trình từ lúc viết test đến lúc chạy SUT có thể hình dung như sau:

~~~mermaid
flowchart TD
    A["Nguồn Java:<br/>when(catalog.unitPrice(...))"] --> B["javac xác định overload<br/>theo kiểu tĩnh / arity"]
    B --> C["Mockito ghi stubbing cho<br/>method được chọn + matcher/đối số"]
    D["SUT gọi catalog.unitPrice(...)"] --> E["JVM thực thi lời gọi<br/>đến overload đã biên dịch"]
    E --> F{"Lời gọi khớp stub?"}
    C --> F
    F -->|Có| G["Giá trị thenReturn(...)"]
    F -->|Không| H["Default answer hoặc stub khác"]
~~~

Vì ba phương thức có chữ ký khác nhau, chúng là **ba method riêng** dưới góc nhìn Mockito. Stub này:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

PriceCatalog catalog = mock(PriceCatalog.class);
when(catalog.unitPrice("SKU-42"))
    .thenReturn(new java.math.BigDecimal("125000"));
~~~

chỉ áp dụng cho overload nhận **một `String`** với đối số khớp. Nó không đồng thời cấu hình:

~~~java
catalog.unitPrice(java.util.UUID.randomUUID());  // overload UUID
catalog.unitPrice("SKU-42", "VN");                  // overload 2 String
~~~

Trong một Mockito mock thông thường, các lời gọi chưa được stub trả lời theo `Answer` mặc định; với kiểu tham chiếu `BigDecimal` ở ví dụ, kết quả thường là `null`. Đây không phải “giá bằng 0”, cũng không phải phản hồi của hệ thống giá thật.

**Phạm vi của stub** được xác định bởi **đúng mock instance + đúng phương thức/overload + điều kiện đối số**. Cả ba yếu tố đều quan trọng; hai mock cùng kiểu không tự chia sẻ stubbing.

## 3. Ví dụ unit test: một service, ba cách truy vấn giá

Giữ SUT là `QuoteService` thật và thay `PriceCatalog` bằng Mockito mock. Service có ba entry point rõ ràng để ví dụ có thể kiểm chứng từng overload.

~~~java
import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;

final class QuoteService {
    private final PriceCatalog catalog;

    QuoteService(PriceCatalog catalog) {
        this.catalog = Objects.requireNonNull(catalog);
    }

    BigDecimal quoteBySku(String sku, int quantity) {
        requirePositive(quantity);
        BigDecimal price = Objects.requireNonNull(
            catalog.unitPrice(sku), "Không có đơn giá cho SKU"
        );
        return price.multiply(BigDecimal.valueOf(quantity));
    }

    BigDecimal quoteById(UUID productId, int quantity) {
        requirePositive(quantity);
        BigDecimal price = Objects.requireNonNull(
            catalog.unitPrice(productId), "Không có đơn giá cho ID"
        );
        return price.multiply(BigDecimal.valueOf(quantity));
    }

    BigDecimal quoteForMarket(String sku, String market, int quantity) {
        requirePositive(quantity);
        BigDecimal price = Objects.requireNonNull(
            catalog.unitPrice(sku, market), "Không có đơn giá theo thị trường"
        );
        return price.multiply(BigDecimal.valueOf(quantity));
    }

    private static void requirePositive(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Số lượng phải dương");
        }
    }
}
~~~

Chỉ có một dependency trực tiếp là `PriceCatalog`; các kết nối HTTP/JDBC nằm sau triển khai production của interface không tham gia unit test dưới đây.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock PriceCatalog catalog;
    private QuoteService service;

    @BeforeEach
    void setUp() {
        service = new QuoteService(catalog);
    }

    @Test
    void skuDungOverloadString() {
        when(catalog.unitPrice("SKU-42"))
            .thenReturn(new BigDecimal("125000"));

        BigDecimal result = service.quoteBySku("SKU-42", 2);

        assertEquals(new BigDecimal("250000"), result);
    }

    @Test
    void productIdDungOverloadUUID() {
        UUID productId = UUID.fromString(
            "a3e463dd-69e2-42fb-a378-9cf72d20f458"
        );
        when(catalog.unitPrice(productId))
            .thenReturn(new BigDecimal("95000"));

        BigDecimal result = service.quoteById(productId, 3);

        assertEquals(new BigDecimal("285000"), result);
    }

    @Test
    void thiTruongDungOverloadHaiThamSo() {
        when(catalog.unitPrice(eq("SKU-42"), eq("VN")))
            .thenReturn(new BigDecimal("120000"));

        BigDecimal result = service.quoteForMarket("SKU-42", "VN", 2);

        assertEquals(new BigDecimal("240000"), result);
    }

    @Test
    void soLuongSaiKhongDuocGoiCatalog() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.quoteBySku("SKU-42", 0)
        );

        verifyNoInteractions(catalog);
    }
}
~~~

Ở đây, cách tổ chức Arrange → Act → Assert giúp nhìn rõ stub nào điều khiển kịch bản nào. Test đầu stub overload `String`, test thứ hai stub overload `UUID`, test thứ ba stub overload hai tham số. Các bài test không cần `verify` mọi lần đọc giá, bởi kết quả nhân đơn giá đã là bằng chứng đủ cho yêu cầu tính tiền. Test cuối cố tình **không stub gì** vì input không hợp lệ phải bị chặn trước khi gọi cộng tác viên.

Vì `QuoteService` nhận đúng `catalog` đã stub qua constructor, test không phụ thuộc vào implementation của HTTP client hoặc database.

## 4. Vì sao `any()` có thể gây nhập nhằng?

Khi có hai overload một tham số thuộc **hai kiểu tham chiếu không liên quan**, Java không thể suy ra nên gọi overload nào chỉ từ `any()`:

~~~java
import static org.mockito.ArgumentMatchers.any;

// KHÔNG BIÊN DỊCH: có thể là unitPrice(String) hoặc unitPrice(UUID).
// when(catalog.unitPrice(any()))
//     .thenReturn(new BigDecimal("100000"));
~~~

`any()` là một generic matcher có thể suy diễn thành nhiều kiểu; cả `String` và `UUID` đều là ứng viên hợp lệ, trong khi không kiểu nào cụ thể hơn kiểu còn lại. Lỗi này đến từ **overload resolution của Java**, trước khi Mockito xử lý stubbing.

Giải pháp là dùng matcher **mang kiểu rõ ràng**:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;

// Rõ overload String:
when(catalog.unitPrice(anyString()))
    .thenReturn(new BigDecimal("100000"));

// Rõ overload UUID:
when(catalog.unitPrice(any(UUID.class)))
    .thenReturn(new BigDecimal("90000"));
~~~

Hai stub trên độc lập nhau. `anyString()` có kiểu biểu thức là `String`; `any(UUID.class)` có kiểu `UUID`. Cả hai matcher kiểu này chỉ khớp giá trị **không null**, nên hãy cân nhắc hợp đồng input khi stub.

Nếu cần matcher generic nhưng muốn ép **đúng kiểu tại nơi gọi**, có thể chỉ rõ type witness:

~~~java
when(catalog.unitPrice(
    org.mockito.ArgumentMatchers.<String>any()
)).thenReturn(new BigDecimal("100000"));
~~~

`<String>any()` khác `anyString()` ở cách khớp giá trị `null`: `any()` generic có thể khớp `null`, còn `anyString()` không. Chỉ chọn cú pháp này khi test có chủ ý chấp nhận `null`; ở code nghiệp vụ mới, thường tốt hơn là quy định input hợp lệ và test việc từ chối `null` nếu đó là yêu cầu.

### So sánh matcher ở nhiều overload

| Biểu thức stub | Overload Java chọn | Đối số Mockito khớp |
| --- | --- | --- |
| `unitPrice("SKU-42")` | `unitPrice(String)` | Chuỗi bằng `"SKU-42"` |
| `unitPrice(anyString())` | `unitPrice(String)` | `String` không null |
| `unitPrice(any(UUID.class))` | `unitPrice(UUID)` | `UUID` không null |
| `unitPrice(ArgumentMatchers.<String>any())` | `unitPrice(String)` | Mọi `String` và `null` |
| `unitPrice(eq("SKU-42"), eq("VN"))` | `unitPrice(String, String)` | Đúng SKU và market |
| `unitPrice(any())` | Nhập nhằng giữa `String` / `UUID` | Không biên dịch |

Với overload có **số lượng tham số khác nhau**, Java thường phân biệt ngay từ arity: `unitPrice("SKU-42", "VN")` không thể là overload một tham số. Tuy vậy, trong cùng lời gọi Mockito nếu đã sử dụng matcher ở một vị trí thì **mọi đối số** phải dùng matcher:

~~~java
// ĐÚNG: dùng matcher cho cả hai vị trí.
when(catalog.unitPrice(
    eq("SKU-42"),
    eq("VN")
)).thenReturn(new BigDecimal("120000"));

// KHÔNG ĐÚNG: trộn matcher với literal.
// when(catalog.unitPrice(anyString(), "VN"))
//     .thenReturn(new BigDecimal("120000"));
~~~

Dòng sai cuối có thể biên dịch nhưng khi chạy Mockito sẽ báo `InvalidUseOfMatchersException`. Đây là lỗi sử dụng matcher, **khác với** lỗi Java không chọn được overload khi dùng `any()`.

## 5. `null` và overload có tham số kiểu tham chiếu

`null` không mang một kiểu tham chiếu cụ thể. Với hai overload `unitPrice(String)` và `unitPrice(UUID)`, lệnh gọi sau nhập nhằng:

~~~java
// KHÔNG BIÊN DỊCH: null có thể gắn với String hoặc UUID.
// catalog.unitPrice(null);

// Cũng có thể nhập nhằng nếu matcher không chỉ rõ kiểu.
// when(catalog.unitPrice(isNull())).thenReturn(BigDecimal.ZERO);
~~~

Cần xác định overload mong muốn bằng ép kiểu hoặc matcher có kiểu:

~~~java
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.ArgumentMatchers.nullable;

when(catalog.unitPrice((String) null))
    .thenReturn(BigDecimal.ZERO);

when(catalog.unitPrice(isNull(UUID.class)))
    .thenReturn(new BigDecimal("1000"));
~~~

Trong cùng một test, chỉ stub những lời gọi test thực sự dùng để tránh cảnh báo strict stubbing. Các ví dụ trên minh họa **cách chọn overload**; chúng không có nghĩa SKU hoặc UUID null là hợp lệ về nghiệp vụ.

Nếu cần khớp **cả null và các giá trị String không null**, có thể dùng:

~~~java
when(catalog.unitPrice(nullable(String.class)))
    .thenReturn(new BigDecimal("100000"));
~~~

Hãy phân biệt:

- `isNull(String.class)`: chọn overload `String` và chỉ khớp `null`.
- `anyString()`: chọn overload `String` và chỉ khớp chuỗi **không null**.
- `nullable(String.class)`: chọn overload `String` và chấp nhận `null` hoặc giá trị kiểu `String`.
- `(String) null`: chỉ định overload `String` và dùng đối số null cụ thể, không cần matcher.

Nếu API thực tế không chấp nhận `null`, nên kiểm tra ngay tại ranh giới service thay vì mở rộng stub chỉ để làm một test bất thường đi qua.

## 6. Overload nhận primitive và wrapper

Java có thể overload giữa kiểu primitive và wrapper:

~~~java
interface BatchStatusGateway {
    String state(int batchId);
    String state(Integer batchId);
}
~~~

Hai lời gọi sau **khác overload**:

~~~java
BatchStatusGateway batches =
    org.mockito.Mockito.mock(BatchStatusGateway.class);

when(batches.state(7))
    .thenReturn("PRIMITIVE");

when(batches.state(Integer.valueOf(7)))
    .thenReturn("WRAPPER");

String fromPrimitive = batches.state(7);                   // PRIMITIVE
String fromWrapper = batches.state(Integer.valueOf(7));    // WRAPPER
~~~

Với literal `7`, Java ưu tiên overload nhận `int` vì khớp primitive trực tiếp. Với biểu thức `Integer.valueOf(7)`, overload nhận `Integer` là lựa chọn khớp trực tiếp. Kiểu **tĩnh** của đối số và các quy tắc chuyển đổi khi gọi method quyết định overload, không phải ý nghĩa nghiệp vụ “cùng một số bảy”.

Matcher cũng cần có kiểu phù hợp:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;

// anyInt() có kiểu int → overload state(int)
when(batches.state(anyInt())).thenReturn("P");

// any(Integer.class) có kiểu Integer → overload state(Integer)
when(batches.state(any(Integer.class))).thenReturn("W");
~~~

`anyInt()` khớp giá trị primitive `int` (khi đi qua Mockito matcher). `any(Integer.class)` khớp wrapper `Integer` không null. Khi test trường hợp `state((Integer) null)`, hãy dùng `isNull(Integer.class)` để chọn đúng overload. Đừng thêm hai overload `int`/`Integer` vào API chỉ vì test cần chúng; nếu chúng không khác nhau về ý nghĩa, thiết kế này có thể gây khó đọc cả trong production lẫn unit test.

## 7. Verification và ArgumentCaptor cũng phải chọn đúng overload

Cơ chế chọn overload áp dụng cho **mọi lời gọi Java**, bao gồm `verify(...)`, `ArgumentCaptor.capture()` và các biến thể `doReturn(...)`.

Nếu yêu cầu là “tra giá theo ID, tuyệt đối không chuyển thành tra giá theo SKU”, ta có thể kiểm chứng tương tác định tuyến:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

UUID id = UUID.fromString(
    "a3e463dd-69e2-42fb-a378-9cf72d20f458"
);
when(catalog.unitPrice(id))
    .thenReturn(new BigDecimal("95000"));

BigDecimal result = service.quoteById(id, 2);

assertEquals(new BigDecimal("190000"), result);
verify(catalog).unitPrice(id);
verify(catalog, never()).unitPrice(
    org.mockito.ArgumentMatchers.<String>any()
);
~~~

Đây là **đoạn minh họa nằm trong một test có sẵn field `catalog` và `service`** của `QuoteServiceTest`. Dòng `verify(catalog).unitPrice(id)` chọn overload `UUID`; `ArgumentMatchers.<String>any()` ở verification cuối chọn overload `String`, kể cả khi đối số thực tế có thể là null. Quy tắc “không dùng overload theo SKU” chỉ nên verify nếu đó là một phần của hợp đồng cần giữ ổn định; nếu không, assertion trên kết quả có thể đã đủ.

Khi cần kiểm tra giá trị ID được truyền, captor có kiểu giúp Java xác định overload:

~~~java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<UUID> idCaptor =
    ArgumentCaptor.forClass(UUID.class);

verify(catalog).unitPrice(idCaptor.capture());
assertEquals(id, idCaptor.getValue());
~~~

Đoạn captor là **một cách kiểm chứng thay thế**, không nên đưa thêm vào cùng test đã `verify(catalog).unitPrice(id)` nếu nó chỉ lặp lại một yêu cầu. `ArgumentCaptor<UUID>` phù hợp khi cần phân tích đối số được tạo ra bên trong SUT; nếu đã biết chính xác `id` thì `verify(catalog).unitPrice(id)` đơn giản hơn.

Không nên viết:

~~~java
// KHÔNG BIÊN DỊCH: chưa rõ overload String hay UUID.
// verify(catalog).unitPrice(any());
~~~

`verify` không làm Java chọn overload thay cho mình.

## 8. `doReturn` và BDDMockito không xóa quy tắc overloading

Trong trường hợp cần dùng spy hoặc tránh gọi implementation thật lúc thiết lập, Mockito cho phép:

~~~java
import static org.mockito.Mockito.doReturn;

PriceCatalog spyCatalog = org.mockito.Mockito.spy(realCatalog);

// Dùng matcher/đối số có kiểu để xác định overload.
doReturn(new BigDecimal("120000"))
    .when(spyCatalog)
    .unitPrice("SKU-42");
~~~

`realCatalog` trong ví dụ là một instance `PriceCatalog` thật đã có ở fixture. **Đoạn mã chỉ minh họa cú pháp**, không yêu cầu tạo adapter production hay gọi hệ thống thật. Trên spy, `when(spyCatalog.unitPrice(...))` có thể chạy phương thức thật ngay lúc stubbing; `doReturn(...).when(spyCatalog)...` tránh chạy nó **trong bước cấu hình**. Tuy nhiên, spy vẫn có thể chạy code thật ở các lời gọi khác nên cần cẩn trọng với I/O.

Cú pháp BDDMockito:

~~~java
import static org.mockito.BDDMockito.given;

given(catalog.unitPrice("SKU-42"))
    .willReturn(new BigDecimal("125000"));
~~~

cũng chọn overload `unitPrice(String)` theo Java. Chuyển từ `when–thenReturn` sang `given–willReturn` **không giải quyết nhập nhằng** khi đối số là `any()` hoặc `null` không có kiểu; vẫn cần matcher mang kiểu hoặc cast rõ ràng.

## 9. Các giới hạn và trường hợp dễ nhầm

### Không stub hai overload bằng một lời gọi

Mỗi phương thức nạp chồng có chữ ký riêng, vì vậy không có câu lệnh `thenReturn` nào tự “trải” sang mọi overload cùng tên. Nếu test cần hai nhánh, cấu hình riêng:

~~~java
when(catalog.unitPrice("SKU-42"))
    .thenReturn(new BigDecimal("125000"));

when(catalog.unitPrice(
    UUID.fromString("a3e463dd-69e2-42fb-a378-9cf72d20f458")
)).thenReturn(new BigDecimal("95000"));
~~~

Đừng cấu hình toàn bộ overload “cho chắc” ở `@BeforeEach`. Một test chỉ đi qua một nhánh có thể để lại stub không dùng, khiến MockitoExtension báo `UnnecessaryStubbingException` hoặc che giấu ý nghĩa thực tế của kịch bản.

### Overload không đồng nghĩa với generic method

`find(List<String>)` và `find(List<UUID>)` không phải cặp overload hợp lệ do *type erasure*. Nếu interface có một method generic `<T> T find(Class<T>, String)`, vấn đề khi stub sẽ liên quan tới type inference và generic return type, không thể suy ra giải pháp chỉ từ tên phương thức. Hãy phân tích chữ ký thật và các tham số xác định kiểu.

### Chú ý varargs và phương thức có số lượng tham số gần giống nhau

Một API có cả overload cố định và varargs có thể chịu các quy tắc lựa chọn overload khác với suy đoán bằng mắt. Khi viết stubbing, đặt đối số đầy đủ, ghi rõ kiểu mảng nếu cần và kiểm tra lời gọi thực tế. Việc matcher của Mockito xử lý phần tử varargs hay toàn mảng cũng có khác biệt theo phiên bản. Tránh dùng một `any()` không kiểu để cố khớp mọi dạng gọi.

### Giá trị trả về giống nhau không làm các overload giống nhau

Hai overload đều trả `BigDecimal` vẫn là **hai method độc lập**. Nếu SUT đổi từ tra SKU sang tra UUID sau refactor, test chỉ stub SKU có thể nhận default `null`, hoặc gặp `UnnecessaryStubbingException` trong strict stubbing. Đó là tín hiệu cần kiểm tra **điều kiện và cách định tuyến dữ liệu**; đừng vội nới matcher hoặc tắt strictness để test xanh.

### Tên method được nạp chồng không phải cơ chế phân biệt mock

`mock(PriceCatalog.class, "catalogForSku")` chỉ đặt tên hiển thị cho đối tượng mock trong chẩn đoán, không tự buộc Mockito lựa chọn `unitPrice(String)`. SUT và javac vẫn quyết định overload theo tham số.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Lý do thường gặp | Cách sửa |
| --- | --- | --- |
| Java báo *reference to unitPrice is ambiguous* | `any()`, `isNull()` hoặc `null` không đủ kiểu khi có overload không liên quan | Dùng `anyString()`, `any(UUID.class)`, `isNull(String.class)` hoặc cast `(String) null`. |
| Stub trả `null` dù đã `thenReturn` | SUT gọi overload khác, đối số khác hoặc mock instance khác | So chữ ký được chọn tại cả nơi stub và nơi gọi; kiểm tra SUT nhận đúng mock. |
| `InvalidUseOfMatchersException` | Trong cùng lời gọi đã trộn matcher với literal | Dùng `eq(...)` cho các đối số literal còn lại. |
| `UnnecessaryStubbingException` | Đã stub một overload nhưng test không dùng nó | Xóa stub thừa; chỉ cấu hình đúng nhánh cần kiểm tra. |
| `PotentialStubbingProblem` | Strict stubbing phát hiện lời gọi có đối số khác với kỳ vọng trong tình huống liên quan | Kiểm tra chữ ký overload, matcher và dữ liệu đầu vào; không tắt strictness ngay. |
| `WrongTypeOfReturnValue` | `thenReturn` không tương thích với kiểu trả về method được chọn | Kiểm tra method signature và kiểu return, đặc biệt sau khi thay đổi overload. |
| Verify nhầm overload | Matcher chưa có kiểu hoặc kiểu biến đối số không đúng như dự định | Ghi rõ `UUID`/`String`/primitive/wrapper; ưu tiên assert kết quả và chỉ verify tác động hợp đồng. |
| Spy gọi hệ thống thật ngay lúc khai báo stub | `when(spy.method())` đánh giá lời gọi thật | Dùng `doReturn(...).when(spy)...` khi cần và cân nhắc thay bằng mock tại interface. |

Lỗi ở **compile time** thường phải sửa cách viết biểu thức Java; lỗi xuất hiện **khi chạy test** thường liên quan đến mock, matcher, cấu hình stubbing hoặc hành vi thật của SUT. Phân biệt hai giai đoạn giúp xử lý chính xác thay vì thử thay đổi ngẫu nhiên các matcher.

## 11. Thực hành: stub đúng overload mà không xác minh thừa

Giả sử `ShippingRatePort` có ba phương thức:

~~~java
interface ShippingRatePort {
    int fee(String postalCode);
    int fee(java.util.UUID customerId);
    int fee(String postalCode, boolean express);
}
~~~

Một `DeliveryService` sử dụng cổng này để tính phí giao hàng theo thông tin đầu vào. Hãy trả lời:

1. Viết stub cho `fee("700000")` trả `25000`. Vì sao stub này không áp dụng cho `fee(customerId)`?
2. Viết stub cho mọi `UUID` không null trả `15000`. Vì sao `fee(any())` dễ gây lỗi biên dịch?
3. Viết stub cho `fee("700000", true)` trả `40000` với `eq(...)` ở cả hai tham số.
4. Nếu cần stub `fee((String) null)`, dùng matcher có kiểu nào? Trong nghiệp vụ thực, điều gì cần kiểm tra trước khi cho phép đầu vào null?
5. Khi kết quả `DeliveryService.totalFee(...)` đã đúng, có bắt buộc verify mọi lời gọi tới `ShippingRatePort` không?

**Gợi ý đáp án:**

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.Mockito.when;

when(rates.fee("700000")).thenReturn(25000);
when(rates.fee(any(java.util.UUID.class))).thenReturn(15000);
when(rates.fee(eq("700000"), eq(true))).thenReturn(40000);

// Chỉ khi kịch bản chủ động kiểm tra postal code null:
when(rates.fee(isNull(String.class))).thenReturn(0);
~~~

Các lời gọi minh họa giả định `rates` đã là Mockito mock và nên được chia vào **những test có sử dụng stub**, không phải cấu hình chung tất cả. Stub đầu chỉ áp dụng overload `String`; stub thứ hai áp dụng overload `UUID`; dòng thứ ba chọn overload hai tham số. `isNull(String.class)` làm rõ lựa chọn giữa `String` và `UUID`, nhưng việc chấp nhận null phải theo hợp đồng API. Nếu bài test chỉ quan tâm phí cuối cùng, assert kết quả của SUT thường đủ; chỉ verify đường gọi khi chọn overload đó chính là yêu cầu nghiệp vụ cần bảo vệ.

## 12. Checklist khi viết `when–thenReturn` cho overload

- **Đúng SUT:** Test đang chạy service thật và cô lập đúng cổng phụ thuộc?
- **Đúng chữ ký:** Java chọn overload theo `String`, `UUID`, số lượng tham số hay primitive/wrapper nào?
- **Matcher có kiểu:** `any()`/`null` có gây nhập nhằng? Có cần `anyString()`, `any(UUID.class)`, `isNull(String.class)`?
- **Matcher nhất quán:** Nếu đã dùng matcher trong một lời gọi, các đối số còn lại có dùng `eq(...)` hoặc matcher phù hợp?
- **Đúng instance mock:** Đối tượng đã stub có chính là đối tượng truyền cho SUT?
- **Đúng dữ liệu:** Giá trị `thenReturn(...)` có đúng kiểu và mang ý nghĩa cho kịch bản?
- **Không stub thừa:** Bài test có thật sự đi qua overload đã cấu hình?
- **Verification vừa đủ:** Chỉ kiểm tra tương tác khi việc chọn overload hoặc tác động của nó là một phần của hợp đồng.
- **Không che lỗi thiết kế:** API có quá nhiều overload khó phân biệt không? Nếu có, cân nhắc tên phương thức rõ ý nghĩa hơn hoặc kiểu tham số chuyên biệt.

**Ghi nhớ:** Khi khai báo hành vi cho phương thức nạp chồng bằng Mockito, **Java quyết định overload, Mockito quyết định phản hồi cho lời gọi đã chọn**. Hãy sử dụng kiểu tham số và matcher đủ rõ ràng, đặt stub sát kịch bản và xác minh hành vi nghiệp vụ cần thiết. Cách này giúp unit test Java đáng tin, dễ chẩn đoán và ít vỡ khi refactor.

