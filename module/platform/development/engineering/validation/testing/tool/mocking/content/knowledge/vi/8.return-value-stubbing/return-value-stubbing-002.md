# Trả về đối tượng, collection và giá trị tùy theo đầu vào

## 1. Vì sao cần stub những giá trị trả về phức tạp?

Trong chương **Khai báo giá trị trả về** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, chúng ta tiếp tục cô lập phụ thuộc bằng Mockito. Với các phương thức trả về `boolean` hoặc `long`, việc cấu hình một phản hồi cố định thường chỉ cần một dòng:

~~~java
when(paymentGateway.charge("ORD-1", 12_000L))
    .thenReturn(true);
~~~

Trong ứng dụng thật, phụ thuộc thường trả về **đối tượng có nhiều trường**, `Optional<Customer>`, `List<Product>`, `Map` hoặc giá trị phụ thuộc trực tiếp vào tham số đầu vào. Nếu chưa cấu hình stubbing, Mockito có thể trả về `null`, collection rỗng hoặc giá trị mặc định khác. Những phản hồi đó có thể vô tình làm dịch vụ đi sai nhánh hoặc khiến test có vẻ hợp lệ dù chưa dựng đúng dữ liệu.

Bài học này tập trung vào hai hình thức khai báo:

- **`thenReturn(value)`:** trả về đối tượng hoặc giá trị được chuẩn bị sẵn cho lời gọi khớp.
- **`thenAnswer(invocation -> ...)`:** tính phản hồi mỗi khi lời gọi xảy ra, dựa trên tham số thực tế hoặc dữ liệu fixture của test.

Đích cuối cùng là kiểm tra **hành vi quan sát được của dịch vụ** bằng assertion, chỉ dùng `verify` và `ArgumentCaptor` khi tương tác là phần quan trọng của hợp đồng. Ta không cần mock từng getter hay mô phỏng cả thuật toán nghiệp vụ trong stubbing.

Sau bài học, bạn sẽ biết cách:

1. Trả về một domain object, `Optional.of(...)`, `Optional.empty()` hoặc collection có dữ liệu.
2. Dùng stubbing riêng cho từng bộ tham số mà không nhầm với các lần gọi liên tiếp.
3. Dùng argument matcher như `eq`, `anyString`, `anyInt` và `argThat` đúng mục đích.
4. Dùng `thenAnswer` cho một quy tắc nhỏ phụ thuộc vào đầu vào; đọc tham số qua `InvocationOnMock`.
5. Tránh rò rỉ trạng thái do chia sẻ collection mutable, dùng `null` sai chỗ hoặc làm stubbing quá thông minh.
6. Chọn lúc chuyển từ stub sang fake, hoặc dùng đối tượng thật thay vì Mockito.

> Ví dụ sử dụng **Java 17+** (với `record`), **JUnit Jupiter** và **Mockito**. Một test của bài này không cần khởi động Spring `ApplicationContext`; nếu dự án dùng Spring Boot, có thể dùng các thư viện test được `spring-boot-starter-test` quản lý.

## 2. Phân biệt phản hồi cố định và phản hồi tùy đầu vào

Giả sử `CustomerDirectory` có thể tìm khách hàng:

~~~java
interface CustomerDirectory {
    Optional<Customer> findById(String id);
}
~~~

Nếu chỉ cần khách `C-1` trong một test, phản hồi cố định là đủ:

~~~java
Customer customer = new Customer("C-1", "Lan", "BOOK");

when(customers.findById("C-1"))
    .thenReturn(Optional.of(customer));
~~~

Khi dịch vụ gọi `findById("C-1")`, nó nhận được `Optional` chứa khách hàng đã chọn. Một lời gọi `findById("C-2")` **không khớp stubbing trên**, nên thường nhận phản hồi mặc định của Mockito (với `Optional`, thường là `Optional.empty()`) nếu không có stubbing khác.

Nếu cần nhiều ID, có hai cách:

- Với **vài ID cố định**, cấu hình từng trường hợp cụ thể (có thể dùng `doReturn(...).when(...)` khi cần tránh vấn đề stubbing cùng phương thức nhiều lần trong strict mode).
- Với **nhiều ID tuân theo một quy tắc đơn giản**, dùng `thenAnswer` đọc tham số, tra một map trong bộ nhớ rồi trả `Optional.ofNullable(...)`.

| Nhu cầu | Cách phù hợp | Lý do |
| --- | --- | --- |
| Một phản hồi cho một lời gọi xác định | `thenReturn(...)` | Đơn giản và dễ đọc |
| Trả domain object đã dựng sẵn | `thenReturn(new Customer(...))` | Giữ dữ liệu thử nghiệm rõ ràng |
| Trả một danh sách cụ thể | `thenReturn(List.of(...))` | Kiểm tra logic xử lý collection |
| Phản hồi thay đổi theo ID, loại hàng, vùng | `thenAnswer(...)` | Đọc tham số và tính từ fixture của test |
| Phản hồi theo **thứ tự lần gọi** cùng một lời gọi | `thenReturn(first, second)` | Mô phỏng chuỗi phản hồi theo thời gian, khác với theo đầu vào |
| Hệ thống giả cần lưu trạng thái qua nhiều thao tác | **Fake** | Dễ hiểu hơn một `Answer` chứa state machine |

**Nguyên tắc:** stubbing dùng để kiểm soát phụ thuộc. Nó không phải assertion. Test vẫn phải gọi đối tượng thật đang kiểm thử rồi kiểm tra kết quả hoặc trạng thái cần chứng minh.

## 3. Ví dụ xuyên suốt: tạo báo giá có khách hàng và danh sách sản phẩm

Ta có một dịch vụ tạo báo giá. Quy tắc nghiệp vụ đơn giản:

1. Tìm khách hàng qua mã khách.
2. Lấy danh sách sản phẩm theo danh mục khách quan tâm.
3. Tính tổng giá các sản phẩm, yêu cầu dịch vụ phí giao hàng theo quốc gia và số món.
4. Trả báo giá gồm khách, danh sách, tổng giá sản phẩm và phí giao hàng.
5. Nếu khách hàng không tồn tại, ném ngoại lệ và không truy vấn danh sách sản phẩm/phí giao hàng.

Hai phụ thuộc dữ liệu trả về **`Optional<Customer>` và `List<Product>`**; phụ thuộc thứ ba trả **`long` phụ thuộc hai tham số**.

~~~java
package example.quote;

import java.util.List;
import java.util.Optional;

record Customer(String id, String name, String preferredCategory) {}

record Product(String sku, long priceCents) {}

record Quote(
    String customerId,
    List<Product> products,
    long subtotalCents,
    long shippingCents
) {
    long totalCents() {
        return Math.addExact(subtotalCents, shippingCents);
    }
}

interface CustomerDirectory {
    Optional<Customer> findById(String id);
}

interface ProductCatalog {
    List<Product> findByCategory(String category);
}

interface ShippingFee {
    long estimateCents(String country, int productCount);
}

final class QuoteService {
    private final CustomerDirectory customers;
    private final ProductCatalog catalog;
    private final ShippingFee shippingFee;

    QuoteService(
        CustomerDirectory customers,
        ProductCatalog catalog,
        ShippingFee shippingFee
    ) {
        this.customers = customers;
        this.catalog = catalog;
        this.shippingFee = shippingFee;
    }

    Quote quote(String customerId, String country) {
        Customer customer = customers.findById(customerId)
            .orElseThrow(
                () -> new IllegalArgumentException(
                    "Unknown customer: " + customerId
                )
            );

        List<Product> selected = List.copyOf(
            catalog.findByCategory(customer.preferredCategory())
        );

        long subtotal = selected.stream()
            .mapToLong(Product::priceCents)
            .sum();

        long shipping = shippingFee.estimateCents(
            country, selected.size()
        );

        if (shipping < 0) {
            throw new IllegalArgumentException(
                "Shipping fee cannot be negative"
            );
        }

        return new Quote(
            customer.id(), selected, subtotal, shipping
        );
    }
}
~~~

Đây là mô hình học tập: giá sản phẩm tính bằng **cent**, giả định các giá không âm và không đi sâu vào thuế, làm tròn, tỷ giá hoặc concurrency. Trong hệ thống thương mại thực tế cần kiểm tra các ràng buộc đó và quản lý overflow của tổng tiền.

Sơ đồ phụ thuộc:

~~~mermaid
flowchart LR
    T[JUnit test] --> S[QuoteService thật]
    S --> C[CustomerDirectory mock]
    S --> P[ProductCatalog mock]
    S --> F[ShippingFee mock]
    C --> OC["Optional<Customer>"]
    P --> LP["List<Product>"]
    F --> L["long phí giao hàng"]
~~~

## 4. Trả về đối tượng: dùng thenReturn với fixture rõ ràng

Dưới đây là test hoàn chỉnh. Mockito tạo ba mock, còn `QuoteService` là **đối tượng thật**.

~~~java
package example.quote;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock
    CustomerDirectory customers;

    @Mock
    ProductCatalog catalog;

    @Mock
    ShippingFee shippingFee;

    @Test
    void returnsQuoteFromObjectAndProductList() {
        Customer lan = new Customer("C-1", "Lan", "BOOK");

        List<Product> books = List.of(
            new Product("B-1", 3_000L),
            new Product("B-2", 7_000L)
        );

        // Arrange: khai báo rõ các giá trị trả về.
        when(customers.findById("C-1"))
            .thenReturn(Optional.of(lan));
        when(catalog.findByCategory("BOOK"))
            .thenReturn(books);
        when(shippingFee.estimateCents("VN", 2))
            .thenReturn(2_500L);

        // Act.
        Quote result =
            new QuoteService(customers, catalog, shippingFee)
                .quote("C-1", "VN");

        // Assert trên đầu ra công khai.
        assertEquals("C-1", result.customerId());
        assertEquals(books, result.products());
        assertEquals(10_000L, result.subtotalCents());
        assertEquals(2_500L, result.shippingCents());
        assertEquals(12_500L, result.totalCents());
    }
}
~~~

Cách đọc đoạn test:

- `Optional.of(lan)` trả về **đối tượng khách hàng được dựng thật** trong test, không phải một mock của `Customer`. Khi `QuoteService` đọc `preferredCategory()`, logic record thật được sử dụng.
- `List.of(...)` cung cấp hai sản phẩm có giá rõ ràng; dịch vụ tính tổng bằng logic thật.
- `thenReturn(2_500L)` cô lập chính sách phí giao hàng: ta không kiểm thử công thức của policy trong test này.
- Các `assertEquals` chứng minh báo giá đúng, không cần verify các lời gọi getter hoặc việc dịch vụ tính tổng theo thứ tự nào.

Mockito không tự tạo một `Customer` có tên `Lan` chỉ vì phương thức trả về kiểu `Optional<Customer>`. **Fixture phải thể hiện dữ liệu mà test cần.**

### Trả trực tiếp một đối tượng domain

Nếu interface trả một `Customer` thay vì `Optional<Customer>`, cú pháp tương tự:

~~~java
interface LegacyCustomerLookup {
    Customer getById(String id);
}

LegacyCustomerLookup lookup = mock(LegacyCustomerLookup.class);

when(lookup.getById("C-1"))
    .thenReturn(new Customer("C-1", "Lan", "BOOK"));
~~~

Hãy cân nhắc hợp đồng `null` của hệ thống cũ. Với API trả `Optional`, dùng `Optional.empty()` cho trường hợp không tìm thấy; không nên `thenReturn(null)` vì code gọi `orElseThrow` hay `isPresent` sẽ ném `NullPointerException`, che mất ý nghĩa của nhánh được thử.

## 5. Trả về collection: phần tử, thứ tự và dữ liệu rỗng

Phụ thuộc có thể trả `List`, `Set` hoặc `Map`. Với các bộ dữ liệu nhỏ, collection bất biến tạo bằng `List.of` và `Map.of` giúp fixture ít tác dụng phụ.

~~~java
when(catalog.findByCategory("BOOK")).thenReturn(
    List.of(
        new Product("B-1", 3_000L),
        new Product("B-2", 7_000L)
    )
);
~~~

Dịch vụ sẽ nhận **chính danh sách đã cấu hình** cho lời gọi khớp. Mockito không tạo bản sao mới mỗi lần `thenReturn` được sử dụng; nếu đối tượng trả về mutable, những lần gọi tiếp theo có thể quan sát thay đổi trên cùng một instance.

### Kiểm thử trường hợp collection rỗng

Nếu một danh mục chưa có hàng, đừng dựa ngầm vào giá trị rỗng mặc định của Mockito. Stub rõ để người đọc nhận ra đây là dữ liệu đầu vào chủ động:

~~~java
@Test
void returnsEmptyQuoteWhenCategoryHasNoProducts() {
    Customer noItems =
        new Customer("C-3", "Binh", "EMPTY");

    when(customers.findById("C-3"))
        .thenReturn(Optional.of(noItems));
    when(catalog.findByCategory("EMPTY"))
        .thenReturn(List.of());
    when(shippingFee.estimateCents("VN", 0))
        .thenReturn(0L);

    Quote quote =
        new QuoteService(customers, catalog, shippingFee)
            .quote("C-3", "VN");

    assertEquals(List.of(), quote.products());
    assertEquals(0L, quote.subtotalCents());
    assertEquals(0L, quote.totalCents());
}
~~~

**Điểm cần lưu ý:** test xác minh logic báo giá khi danh mục rỗng; nó không chứng minh repository/database thực sự không có hàng. Nếu mục tiêu là kiểm thử truy vấn dữ liệu thật, cần test tích hợp phù hợp.

### Thứ tự và kiểu collection phải khớp yêu cầu

- Với `List`, thứ tự phần tử có ý nghĩa: `List.of(a, b)` khác `List.of(b, a)`. Nếu UI cần sắp xếp theo giá, test phải tạo dữ liệu chưa sắp xếp để kiểm tra thuật toán sắp xếp thật của dịch vụ.
- Với `Set`, không nên kỳ vọng thứ tự lặp lại cố định trừ khi hợp đồng/cài đặt yêu cầu điều đó.
- Với `Map`, cấu hình key/value cụ thể sẽ giúp kiểm tra nhánh dựa trên khóa.
- Nếu code sửa collection sau khi nhận, `List.of` sẽ ném `UnsupportedOperationException`. Đây có thể là dấu hiệu code đang sửa dữ liệu đầu vào. Nếu yêu cầu cho phép sửa, hãy chọn một collection mutable rõ ràng và kiểm tra hành vi đó.

## 6. Trả giá trị tùy theo đầu vào với thenAnswer

Khi phản hồi cần thay đổi theo tham số mà không muốn viết hàng loạt `when(...)`, dùng `thenAnswer`.

`thenAnswer` nhận một callback có đối số là `InvocationOnMock`. Mỗi lần có lời gọi **khớp stubbing**, Mockito chạy callback đó, cho phép đọc các tham số thực tế:

~~~java
when(shippingFee.estimateCents(
    anyString(), anyInt()
)).thenAnswer(invocation -> {
    String country = invocation.getArgument(0, String.class);
    int productCount = invocation.getArgument(1, Integer.class);

    if ("VN".equals(country)) {
        return 1_000L + 500L * productCount;
    }
    return 10_000L + 2_000L * productCount;
});
~~~

Ở đây:

- Tham số **0** là mã quốc gia; tham số **1** là số lượng sản phẩm.
- `getArgument(1, Integer.class)` đọc `int` thông qua kiểu boxed `Integer`.
- Kết quả trả về là `long`; Mockito sử dụng giá trị đó làm phản hồi của phương thức.
- Hai matcher `anyString()` và `anyInt()` cho phép callback xử lý nhiều bộ đầu vào.
- Quy tắc phí là **logic giả có chủ đích phục vụ test**, không khẳng định đó là cách tính phí thật.

Với 2 sản phẩm tại Việt Nam, phí là `1_000 + 500 × 2 = 2_000` cent. Với 1 sản phẩm ở quốc gia khác, phí là `10_000 + 2_000 = 12_000` cent.

**Cảnh báo về độ phức tạp:** khi callback bắt đầu tái tạo toàn bộ thuật toán phí vận chuyển thật, test có nguy cơ song song duy trì hai thuật toán phức tạp. Nếu công thức thật mới là thứ cần kiểm thử, dùng implementation thật và viết unit test riêng cho nó; nếu chỉ cần phản hồi cụ thể cho một vài trường hợp, dùng `thenReturn` đơn giản hơn.

### Ví dụ hoàn chỉnh: đối tượng, collection và số tiền đều phụ thuộc đầu vào

Đoạn sau là một phương thức test bổ sung trong `QuoteServiceTest` ở mục 4. Các trường `customers`, `catalog` và `shippingFee` vẫn được tạo bằng `@Mock` trong lớp đó.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.when;

import java.util.List;
import java.util.Map;
import java.util.Optional;

@Test
void returnsDifferentQuotesForDifferentCustomers() {
    Map<String, Customer> customerById = Map.of(
        "C-1", new Customer("C-1", "Lan", "BOOK"),
        "C-2", new Customer("C-2", "Minh", "GADGET")
    );

    Map<String, List<Product>> productsByCategory = Map.of(
        "BOOK", List.of(
            new Product("B-1", 3_000L),
            new Product("B-2", 7_000L)
        ),
        "GADGET", List.of(
            new Product("G-1", 8_000L)
        )
    );

    when(customers.findById(anyString()))
        .thenAnswer(invocation -> {
            String id = invocation.getArgument(0, String.class);
            return Optional.ofNullable(customerById.get(id));
        });

    when(catalog.findByCategory(anyString()))
        .thenAnswer(invocation -> {
            String category =
                invocation.getArgument(0, String.class);
            return List.copyOf(
                productsByCategory.getOrDefault(
                    category, List.of()
                )
            );
        });

    when(shippingFee.estimateCents(eq("VN"), anyInt()))
        .thenAnswer(invocation -> {
            int count = invocation.getArgument(1, Integer.class);
            return 1_000L + 500L * count;
        });

    QuoteService service = new QuoteService(
        customers, catalog, shippingFee
    );

    Quote bookQuote = service.quote("C-1", "VN");
    Quote gadgetQuote = service.quote("C-2", "VN");

    assertEquals("C-1", bookQuote.customerId());
    assertEquals(List.of(
        new Product("B-1", 3_000L),
        new Product("B-2", 7_000L)
    ), bookQuote.products());
    assertEquals(12_000L, bookQuote.totalCents());

    assertEquals("C-2", gadgetQuote.customerId());
    assertEquals(List.of(
        new Product("G-1", 8_000L)
    ), gadgetQuote.products());
    assertEquals(9_500L, gadgetQuote.totalCents());
}
~~~

Cùng một bộ stubbing trả kết quả khác nhau theo **mã khách hàng**, **danh mục** và **số món**. Hai phép `quote(...)` đều dùng `QuoteService` thật, nên assertion có thể bắt lỗi ở cách dịch vụ phối hợp các phụ thuộc.

**Giới hạn có chủ đích:** `anyString()` không khớp `null`; `eq("VN")` chỉ khớp Việt Nam. Nếu test cần xử lý `null` hoặc quốc gia khác, hãy khai báo các trường hợp ấy một cách minh bạch thay vì mong Mockito tự suy diễn câu trả lời.

## 7. Argument matcher: đừng nới rộng hợp đồng quá mức

Mockito ghép lời gọi theo các đối số được dùng trong stubbing:

~~~java
when(shippingFee.estimateCents("VN", 2))
    .thenReturn(2_500L);
~~~

Stubbing này dành cho `("VN", 2)`, không bao gồm `("VN", 3)` hay `("JP", 2)`. Một lời gọi không khớp sẽ dùng default answer trong trường hợp mock thông thường, hoặc có thể bị strict stubbing cảnh báo nếu có dấu hiệu lệch cấu hình.

Khi một tham số không phải điều test cần cố định, dùng matcher:

~~~java
when(shippingFee.estimateCents(eq("VN"), anyInt()))
    .thenReturn(2_500L);
~~~

Vì đã dùng matcher cho một tham số, **tham số còn lại cũng phải đi qua matcher**:

~~~java
// Sai: trộn literal và matcher trong cùng một invocation.
when(shippingFee.estimateCents("VN", anyInt()))
    .thenReturn(2_500L);

// Đúng.
when(shippingFee.estimateCents(eq("VN"), anyInt()))
    .thenReturn(2_500L);
~~~

Một vài lựa chọn hữu ích:

| Matcher | Khớp gì? | Rủi ro nếu dùng sai |
| --- | --- | --- |
| `eq("VN")` | Đúng mã `VN` | Cần sửa nếu contract thay đổi |
| `anyString()` | Chuỗi không null | Không khớp `null` |
| `anyInt()` | Mọi giá trị `int` (kể cả 0 và âm) | Có thể che lỗi số lượng không hợp lệ |
| `argThat(predicate)` | Giá trị thỏa predicate | Predicate phức tạp làm test khó đọc |
| `isNull()` | `null` | Chỉ dùng khi `null` thuộc hợp đồng |
| `any()` | Matcher tổng quát theo ngữ cảnh | Có thể nới quá rộng điều kiện đầu vào |

Ví dụ yêu cầu số lượng dương:

~~~java
when(shippingFee.estimateCents(
    eq("VN"), intThat(count -> count > 0)
)).thenReturn(2_500L);
~~~

Chỉ làm vậy nếu việc chấp nhận nhiều số lượng dương có ý nghĩa trong test. **Nếu số lượng phải đúng 2**, stubbing chính xác `estimateCents("VN", 2)` sẽ giúp phát hiện dịch vụ đếm sai món. Trong phần `verify`, ưu tiên so sánh số tiền/số lượng quan trọng bằng literal hoặc `eq` để test có sức bắt lỗi.

### Matcher không phải điều kiện xác minh

`when(...).thenReturn(...)` hoặc `when(...).thenAnswer(...)` chỉ chuẩn bị bối cảnh. Nếu muốn biết dịch vụ đã gửi **đúng số món** cho bộ tính phí, đó là một yêu cầu tương tác riêng:

~~~java
verify(shippingFee).estimateCents("VN", 2);
~~~

Khi câu trả lời của phí đã phản ánh đúng số món và đầu ra được assert đầy đủ, đôi lúc verify thêm có thể không cần thiết. Hãy chọn theo hợp đồng và rủi ro, tránh kiểm tra mọi lời gọi trung gian chỉ vì Mockito hỗ trợ.

## 8. Trả theo đầu vào khác với trả theo thứ tự lần gọi

Hai tình huống dễ bị nhầm:

**Thay đổi theo bộ tham số:**

~~~java
when(shippingFee.estimateCents("VN", 1))
    .thenReturn(1_500L);

// Một cấu hình khác cho số lượng 2.
// Nếu cần cả hai trên cùng mock, có thể dùng doReturn để
// tránh thực thi lại cú pháp when trên method đã stub:
doReturn(2_000L).when(shippingFee)
    .estimateCents("VN", 2);
~~~

Kết quả ứng với **bộ đối số**; gọi `("VN", 2)` trước hay sau `("VN", 1)` không thay đổi logic chọn stubbing.

**Thay đổi theo lượt gọi của chính một bộ đối số:**

~~~java
when(shippingFee.estimateCents("VN", 2))
    .thenReturn(2_500L, 3_000L);
~~~

Với stubbing này, lời gọi thứ nhất tới `("VN", 2)` trả `2_500L`, lời gọi thứ hai trả `3_000L` và các lần tiếp theo tiếp tục trả giá trị cuối cùng, trừ khi bạn khai báo thêm hành vi khác. Cách đó mô phỏng một dịch vụ thay đổi theo thời gian hoặc theo số lượt gọi, **không phải một công thức tính phí theo số món**.

| Vấn đề cần kiểm thử | Chọn cách |
| --- | --- |
| Khách khác nhau có dữ liệu khác nhau | Stub theo ID hoặc `thenAnswer` tra map |
| Danh mục khác nhau trả danh sách khác nhau | Stub theo category hoặc `thenAnswer` |
| Phí phụ thuộc số lượng món | `thenAnswer` tính từ số lượng hoặc nhiều stub chính xác |
| Cùng một lời gọi trả "lỗi rồi thành công" | Chuỗi `thenReturn(...)`/`thenThrow(...)` theo lượt, nếu hợp đồng yêu cầu |
| Hành vi phải nhớ nhiều trạng thái và thao tác liên tiếp | Fake có trạng thái, hoặc integration test phù hợp |

Không dựa vào thứ tự gọi như một cách ngầm ánh xạ dữ liệu cho nhiều khách hàng; chỉ cần dịch vụ đổi thứ tự xử lý, test có thể thất bại dù kết quả nghiệp vụ vẫn đúng.

## 9. Collection mutable, object dùng lại và giá trị null

### `thenReturn` giữ tham chiếu tới object

~~~java
List<Product> mutableProducts =
    new java.util.ArrayList<>(
        List.of(new Product("B-1", 3_000L))
    );

when(catalog.findByCategory("BOOK"))
    .thenReturn(mutableProducts);
~~~

Mockito trả về **cùng tham chiếu** đã cấu hình trong các lời gọi khớp. Nếu test hoặc code dưới test sửa `mutableProducts`, những lời gọi tiếp theo có thể nhìn thấy trạng thái đã thay đổi.

Để fixture ổn định, ưu tiên `List.of(...)` khi không cần sửa. Nếu mỗi lần gọi phải trả một collection độc lập, có thể dùng:

~~~java
List<Product> template = List.of(
    new Product("B-1", 3_000L)
);

when(catalog.findByCategory("BOOK"))
    .thenAnswer(invocation ->
        new java.util.ArrayList<>(template)
    );
~~~

Mỗi lần gọi khớp sẽ nhận một `ArrayList` mới. Tuy nhiên, chỉ tạo bản sao khi đó là một phần của hành vi cần mô phỏng; không biến test thành nơi tái tạo toàn bộ logic cache hay persistence.

### `null`, `Optional.empty()` và collection rỗng nói lên ba điều khác nhau

Trong ví dụ:

- `Optional.empty()` nghĩa là **không tìm thấy khách** theo hợp đồng của `CustomerDirectory`.
- `List.of()` nghĩa là **có thể truy vấn danh mục nhưng không có sản phẩm**.
- `null` với những API đã cam kết trả `Optional` hoặc `List` thường là **không đúng hợp đồng**, có thể gây `NullPointerException`.

Trường hợp khách không tồn tại:

~~~java
@Test
void rejectsUnknownCustomerBeforeReadingProducts() {
    when(customers.findById("missing"))
        .thenReturn(Optional.empty());

    QuoteService service = new QuoteService(
        customers, catalog, shippingFee
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> service.quote("missing", "VN")
    );

    verifyNoInteractions(catalog, shippingFee);
}
~~~

Để đoạn test này nằm trong `QuoteServiceTest`, lớp cần import thêm `assertThrows` và `verifyNoInteractions` (hoặc dùng static import tương ứng); các trường `@Mock` đã được khởi tạo bởi `MockitoExtension`.

Trong test này, `Optional.empty()` và ngoại lệ là hai mặt của cùng một trường hợp. `verifyNoInteractions(catalog, shippingFee)` có ý nghĩa vì dịch vụ **không được** lấy danh sách sản phẩm hay tính phí khi khách chưa tồn tại.

**Không gọi `thenReturn(null)` chỉ để khỏi phải xây fixture.** Nếu mục tiêu là kiểm thử cách ứng dụng xử lý `null` từ một API cũ có thể trả `null`, hãy đặt tên test rõ và stub null có chủ đích; đó là một tình huống khác.

## 10. Khi nào nên dùng thenAnswer, khi nào nên dùng fake?

`thenAnswer` rất tiện nếu một phản hồi **có thể mô tả ngắn gọn và không phụ thuộc trạng thái ẩn**:

~~~java
when(customers.findById(anyString()))
    .thenAnswer(invocation -> {
        String id = invocation.getArgument(0, String.class);
        return Optional.ofNullable(customerById.get(id));
    });
~~~

Đoạn này chỉ tra một map dữ liệu test: dễ hiểu và dễ kiểm soát.

Nếu phụ thuộc còn có `save`, `delete`, `find` và các lệnh phải duy trì dữ liệu xuyên suốt nhiều thao tác, một **fake repository** thường rõ ràng hơn:

~~~java
final class InMemoryCustomerDirectory implements CustomerDirectory {
    private final Map<String, Customer> data = new HashMap<>();

    void save(Customer customer) {
        data.put(customer.id(), customer);
    }

    @Override
    public Optional<Customer> findById(String id) {
        return Optional.ofNullable(data.get(id));
    }
}
~~~

Trong ví dụ này, import `java.util.Map`, `java.util.HashMap` và `java.util.Optional` nếu tách thành file riêng. Fake có implementation trạng thái thật ở mức đơn giản và giúp test đọc trạng thái sau các bước. Nó vẫn không chứng minh database thực hoạt động chính xác; điều đó cần integration test.

### Tránh đưa logic nghiệp vụ vào stub

Giả sử chính sách giao hàng thật có giảm giá, giới hạn trọng lượng, ngoại lệ từng vùng và thuế. Nếu test của `QuoteService` viết lại tất cả logic ấy trong `thenAnswer`, test sẽ dễ trở nên khó bảo trì và có nguy cơ cả code thật lẫn stub cùng sai.

Cách phân tách:

- Test **`QuoteService`**: stub một hoặc vài mức phí đã biết, assert báo giá và cách phối hợp phụ thuộc.
- Test **`ShippingFee` thật**: kiểm tra công thức chính sách bằng unit test riêng với nhiều trường hợp.
- Test tích hợp: kiểm tra adapter thực tế của API tính phí nếu đó là một dịch vụ bên ngoài.

## 11. Strict stubbing, Answer có lỗi và cách chẩn đoán

Với `MockitoExtension`, strict stubbing thường giúp phát hiện stub không được dùng hoặc lời gọi lệch đối số với stubbing hiện có.

Ví dụ:

~~~java
when(shippingFee.estimateCents("VN", 2))
    .thenReturn(2_500L);

// Code thực tế lại gọi estimateCents("VN", 3).
~~~

Lỗi có thể xuất phát từ dịch vụ đếm sai, test dùng dữ liệu khác dự kiến, hoặc stubbing đã trở nên thừa. Đừng sửa bằng `anyInt()` một cách máy móc: nếu số món quan trọng, hãy tìm nguyên nhân.

Khi nhiều stubbing của **cùng một phương thức** với các đối số khác nhau có tương tác không mong muốn với `when(...)` và strict stubbing, dạng `doReturn(...).when(mock).method(...)` tránh gọi lại cú pháp stubbing trên phương thức đang có cấu hình. Hoặc chọn một `thenAnswer` rõ ràng nếu thực sự cần ánh xạ nhiều đầu vào.

Để chẩn đoán `thenAnswer`, hãy kiểm tra:

1. **Lời gọi có khớp matcher?** `anyString()` không khớp `null`; `eq("VN")` không khớp `"JP"`.
2. **Đúng vị trí/kiểu tham số?** `getArgument(0)` là tham số thứ nhất, `getArgument(1)` là thứ hai.
3. **Đúng kiểu giá trị trả về?** Phương thức `long` cần phản hồi tương thích kiểu `long`; không trả nhầm `String` hoặc object khác.
4. **Có trạng thái ẩn không?** Tránh callback tự tăng bộ đếm hoặc sửa fixture ngoài ý muốn nếu yêu cầu chỉ là ánh xạ theo đầu vào.
5. **Mock được inject đúng không?** `thenAnswer` trên một mock khác với mock trong service sẽ không ảnh hưởng dịch vụ.
6. **Đã thật sự thực thi Act chưa?** Stubbing không kích hoạt logic dưới test và không tự là một assertion.
7. **Default answer có che lỗi không?** Khi không khớp stubbing, mock có thể trả `0` hoặc collection rỗng; dưới strict mode còn có thể báo lỗi stubbing.

### Tránh trả về dữ liệu ngẫu nhiên hoặc phụ thuộc môi trường

Không nên gọi mạng, đọc database thật, dùng thời gian hiện tại hay sinh số ngẫu nhiên trong `thenAnswer` cho unit test thông thường. Các giá trị như vậy làm test không xác định. Dữ liệu fixture nhỏ, bất biến hoặc map cố định giúp mọi lần chạy có cùng điều kiện.

## 12. Verification và ArgumentCaptor: kiểm tra khi thực sự cần

Đoạn test báo giá chủ yếu cần **assertion trên `Quote`**. Chẳng hạn:

~~~java
assertEquals(12_500L, quote.totalCents());
~~~

Chỉ thêm `verify` khi lời gọi tới ranh giới phụ thuộc là phần cần cam kết, ví dụ phí giao hàng **phải nhận chính xác quốc gia và số sản phẩm**:

~~~java
verify(shippingFee).estimateCents("VN", 2);
~~~

Đây là kiểm tra tương tác, còn `assertEquals` kiểm tra kết quả. Hai góc nhìn bổ sung cho nhau khi cả hai đều quan trọng, nhưng không phải test nào cũng cần kiểm tra mọi lời gọi.

Nếu một lời gọi nhận **đối tượng phức tạp** như `QuoteRequest` được xây dựng bên trong dịch vụ, `ArgumentCaptor<QuoteRequest>` giúp giữ lại đối số và kiểm tra các trường. Tuy nhiên, captor **không kiểm tra dữ liệu đã lưu thật** và không thay thế assertion đối với kết quả cuối. Với các tham số đơn giản `("VN", 2)`, verify bằng literal dễ đọc hơn captor.

### Ghi chú về spy

Với một mock thông thường, `when(mock.method(...)).thenReturn(value)` thuận tiện. Nhưng với **spy** bọc đối tượng thật, `when(spy.method(...))` có thể gọi phương thức thật ngay trong lúc cấu hình. Khi cần tránh điều đó, dùng:

~~~java
doReturn(2_500L).when(spyShippingFee)
    .estimateCents("VN", 2);
~~~

`spyShippingFee` ở đây phải là spy được tạo từ một đối tượng phù hợp. Đừng dùng spy để thay thế công việc tách ranh giới phụ thuộc; một mock hoặc fake thông thường thường đủ cho test dịch vụ.

## 13. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân điển hình | Sửa theo mục tiêu |
| --- | --- | --- |
| `NullPointerException` khi đọc trường khách | Mock trả `null` hoặc trả `Optional` không được chuẩn bị hợp lệ | Dựng `Customer` thật, trả `Optional.of(customer)` |
| Test "không có dữ liệu" tự xanh | Collection hoặc `Optional` rỗng mặc định khi chưa stub | Stub `List.of()` hoặc `Optional.empty()` tường minh nếu đó là dữ liệu test |
| Báo giá của khách B giống khách A | `thenReturn` chung cho mọi ID hoặc dùng nhầm cùng fixture | Stub riêng theo ID hoặc dùng `thenAnswer` tra map |
| Phí trả `0` bất ngờ | Lời gọi không khớp amount/quantity hoặc matcher | Kiểm tra input thực, stubbing và strictness |
| Test fail sau khi đổi thứ tự xử lý | Dùng `thenReturn(first, second)` để mô phỏng mapping theo ID | Dùng stub theo tham số hoặc `thenAnswer` |
| Fixture thay đổi qua nhiều lời gọi | Trả cùng một list mutable rồi code sửa nó | Dùng list bất biến hoặc tạo bản sao có chủ đích |
| `InvalidUseOfMatchersException` | Trộn matcher và literal trong cùng invocation | Dùng `eq(...)` cho mọi literal khi đã dùng matcher |
| Test chứa công thức nghiệp vụ dài trong `thenAnswer` | Stub đang cài lại logic thật | Dùng đối tượng thật/fake; chia test theo trách nhiệm |
| Verify từng getter và truy vấn phụ | Test kiểm tra cấu trúc triển khai thay vì hợp đồng | Assert kết quả; verify tương tác quan trọng |

## 14. Bài tập thực hành

**Bài tập A — đối tượng:** Với khách `C-9` tên `Hoa` thích danh mục `BOOK`, stub `CustomerDirectory.findById("C-9")` trả đúng `Optional<Customer>`. Giải thích vì sao không cần mock riêng `Customer`.

**Bài tập B — collection:** Stub danh mục `BOOK` trả danh sách gồm ba sản phẩm có giá `1_000`, `2_500` và `3_000` cent. Nếu phí giao hàng là `1_500` cent, báo giá phải có tổng tiền bao nhiêu? Viết assertion kiểm tra danh sách và tổng tiền.

**Bài tập C — danh mục rỗng:** Stub khách hợp lệ nhưng danh mục không có sản phẩm. Kiểm tra danh sách rỗng, tổng phụ bằng 0 và phí theo hợp đồng. Vì sao không nên dựa ngầm vào collection rỗng mặc định?

**Bài tập D — phụ thuộc đầu vào:** Dùng `thenAnswer` tính phí trong nước bằng `1_000 + 500 × productCount`. Viết hai lời gọi với 1 và 3 sản phẩm, kiểm tra phí tương ứng. Sau đó gọi với `country="JP"` khi matcher chỉ khớp `"VN"` và giải thích kết quả.

**Bài tập E — chuỗi phản hồi:** Stub cùng lời gọi `estimateCents("VN", 2)` lần lượt trả `2_000` và `3_000`. Nó khác gì với stubbing `("VN", 1)` và `("VN", 2)`? Khi nào sự khác biệt đó gây test dễ vỡ?

**Bài tập F — object mutable:** Stub catalog trả một `ArrayList` và gọi `findByCategory` hai lần. Nếu test thêm một phần tử vào kết quả lần đầu, lần sau thấy gì? Thay bằng `List.of` hoặc `thenAnswer` tạo bản sao rồi giải thích.

**Bài tập G — khách không tồn tại:** Stub `findById("missing")` trả `Optional.empty()`, assert `IllegalArgumentException` và kiểm tra `catalog`/`shippingFee` không được gọi. Tác dụng của hai kiểu assertion này khác nhau ra sao?

### Đáp án định hướng

| Bài | Hướng trả lời |
| --- | --- |
| A | `thenReturn(Optional.of(new Customer("C-9", "Hoa", "BOOK")))`; record thật chứa dữ liệu test |
| B | Tổng phụ `6_500` cent; cộng phí `1_500` thành **`8_000` cent** |
| C | Stub rỗng thể hiện dữ liệu test đã định, tránh nhầm giá trị mặc định với hành vi thật |
| D | Trong nước: 1 món → `1_500`; 3 món → `2_500`; quốc gia khác không khớp stub đã giới hạn |
| E | Chuỗi `thenReturn` phụ thuộc **số lượt**, còn stub khác tham số phụ thuộc **giá trị đầu vào** |
| F | `thenReturn` giữ tham chiếu; `List.of` bất biến; `thenAnswer` có thể trả bản sao |
| G | Ngoại lệ kiểm tra kết quả công khai; `verifyNoInteractions` kiểm tra không có tác dụng phụ/truy vấn sau khi khách không tồn tại |

## 15. Checklist trước khi chốt test

- [ ] Tôi đã xác định rõ đối tượng đang kiểm thử là **implementation thật**.
- [ ] Stub đối tượng domain bằng dữ liệu thật, chỉ mock ranh giới phụ thuộc.
- [ ] Trả `Optional.of(...)` hoặc `Optional.empty()` đúng hợp đồng, không dùng `null` tùy tiện.
- [ ] Trả collection với phần tử và thứ tự có ý nghĩa cho kịch bản.
- [ ] Tôi biết `thenReturn` sử dụng cùng đối tượng đã cấu hình cho các lần gọi khớp.
- [ ] Chỉ dùng `thenAnswer` khi phản hồi phụ thuộc vào đầu vào và quy tắc ngắn, rõ.
- [ ] Matcher có phạm vi đủ chặt; mọi đối số tuân thủ quy tắc dùng matcher.
- [ ] Không nhầm `thenReturn(a, b)` theo lượt gọi với phân nhánh theo tham số.
- [ ] Đã kiểm tra phản hồi của nhánh thiếu dữ liệu hoặc danh sách rỗng.
- [ ] Tôi biết nếu stubbing không khớp, Mockito có thể áp dụng phản hồi mặc định hoặc cảnh báo strict stubbing.
- [ ] Test có assertion về giá trị trả về/trạng thái; verify chỉ dùng cho tương tác cần thiết.
- [ ] Tôi không cài lại toàn bộ logic nghiệp vụ trong fixture hoặc `thenAnswer`.
- [ ] Tôi biết khi nào cần fake có trạng thái hoặc integration test cho persistence thật.

### Tài liệu tham khảo

- [Mockito documentation — stubbing và verification](https://site.mockito.org/)
- [Mockito API — `when`, `doReturn` và `verify`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito ArgumentMatchers](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentMatchers.html)
- [Mockito Answer API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/stubbing/Answer.html)
- [JUnit User Guide](https://docs.junit.org/current/user-guide/)

---

**Ghi nhớ:** `thenReturn` là cách rõ nhất để trả đối tượng, `Optional` hoặc collection đã biết. Khi phản hồi thực sự thay đổi theo tham số, `thenAnswer` có thể đọc lời gọi và ánh xạ dữ liệu test một cách xác định. Luôn phân biệt stubbing theo **đầu vào** và theo **thứ tự lần gọi**, kiểm tra rủi ro của dữ liệu mutable và dùng assertion để xác minh hành vi nghiệp vụ; chỉ thêm Mockito `verify` hoặc `ArgumentCaptor` khi tương tác cần được cam kết.
