# any, anyInt, anyString và khác biệt với giá trị null

## 1. Vì sao cần argument matcher?

Khi viết unit test với Mockito, ta thường cần định nghĩa phản hồi cho mock dựa trên đối số mà lớp đang kiểm thử truyền vào. Nếu giá trị cần khớp đã biết rõ, có thể dùng giá trị cụ thể:

~~~java
when(prices.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

Nhưng đôi khi test chỉ quan tâm **kiểu dữ liệu** hoặc một điều kiện tổng quát: mọi chuỗi SKU không null đều nhận một giá mẫu; mọi số lượng nguyên dương đều được chấp nhận; hoặc một tham số có thể là null. Mockito cung cấp **argument matcher** như `any()`, `anyInt()`, `anyString()`, `isNull()`, `nullable(...)`, `eq(...)` và `argThat(...)` để mô tả các trường hợp đó.

Bài thuộc chương **Đối sánh tham số** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, nơi thực hành test double và Mockito trong unit test Java. Trọng tâm là hiểu chính xác sự khác nhau giữa matcher tổng quát, matcher có kiểu và cách chúng xử lý **null**.

Sau bài học, bạn có thể:

- Phân biệt `any()` với `any(String.class)`, `anyString()` và `nullable(String.class)`.
- Giải thích vì sao `any()` có thể khớp null nhưng các matcher kiểu như `anyString()` và `anyInt()` không khớp null.
- Chọn matcher đúng cho tham số primitive và wrapper.
- Kết hợp `eq(...)` với matcher khác trong cùng lời gọi mà không mắc `InvalidUseOfMatchersException`.
- Dùng matcher trong cả stubbing và verification.
- Tránh matcher quá rộng khiến test bỏ sót lỗi truyền nhầm dữ liệu.

## 2. Matcher là gì và hoạt động ở đâu?

Matcher là cách mô tả **đối số nào được xem là khớp** với một lời gọi mock. Chúng được dùng trong hai vị trí chính:

- **Stubbing:** khai báo phản hồi khi lời gọi có đối số khớp.
- **Verification:** xác minh mock đã nhận một lời gọi với đối số thỏa điều kiện.

Ví dụ stubbing:

~~~java
when(prices.unitPrice(anyString()))
        .thenReturn(new BigDecimal("120.00"));
~~~

Ví dụ verification:

~~~java
verify(prices).unitPrice(anyString());
~~~

Cả hai đều nói rằng đối số phải là một chuỗi phù hợp với matcher `anyString()`. Matcher không thay đổi hành vi của SUT; nó chỉ điều khiển việc Mockito nhận diện đối số của lời gọi trên mock.

### 2.1. Matcher không phải giá trị trả về

Một dòng như:

~~~java
anyString()
~~~

không có nghĩa là “tạo một chuỗi bất kỳ để dùng trong code”. Mockito ghi nhận matcher trong ngữ cảnh stubbing/verification và trả về một giá trị giả để biểu thức Java có thể được gọi. Vì vậy, **không dùng matcher như dữ liệu thông thường**:

~~~java
// SAI mục đích: không dùng matcher để tạo dữ liệu cho SUT.
String sku = anyString();
service.quote(sku, 2);
~~~

Hãy dùng giá trị thực trong dữ liệu đầu vào:

~~~java
String sku = "BOOK-01";
service.quote(sku, 2);
~~~

Matcher chỉ xuất hiện trong lời gọi mock được cấu hình hoặc xác minh, ví dụ `when(mock.method(anyString()))` hoặc `verify(mock).method(anyString())`.

### 2.2. Cú pháp static import

Các matcher phổ biến nằm trong `org.mockito.ArgumentMatchers`. Trong ví dụ Java thường dùng static import:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.ArgumentMatchers.nullable;
~~~

Có thể gọi đầy đủ tên lớp `ArgumentMatchers.anyString()`, nhưng static import làm ví dụ ngắn hơn. Tránh nhầm matcher với các hàm cùng tên trong thư viện khác.

## 3. Bảng phân biệt any, anyString, anyInt và null

Bảng sau mô tả các matcher thường dùng trong Mockito hiện đại (ví dụ cấu hình Mockito 5.x):

| Matcher | Khớp giá trị nào? | Có khớp null? |
| --- | --- | --- |
| `any()` | Bất kỳ giá trị nào, không ràng buộc kiểu | **Có** |
| `any(String.class)` | Đối tượng thuộc kiểu String | **Không** |
| `anyString()` | Bất kỳ chuỗi String nào | **Không** |
| `anyInt()` | Giá trị int hoặc Integer không null | **Không** với tham số Integer wrapper |
| `any(Integer.class)` | Đối tượng Integer | **Không** |
| `isNull()` | Chỉ giá trị null | **Có, chỉ null** |
| `nullable(String.class)` | String hoặc null | **Có** |
| `eq("BOOK-01")` | Giá trị bằng "BOOK-01" theo equals | Chỉ khớp null nếu expected value là null |

Điểm quan trọng nhất: **`any()` bao gồm null; các matcher kiểm tra kiểu cụ thể loại trừ null.** Nếu muốn nhận cả một kiểu và null, dùng `nullable(Type.class)` hoặc kết hợp điều kiện riêng phù hợp.

## 4. any(): matcher tổng quát, bao gồm null

`any()` là matcher tổng quát nhất. Nó khớp mọi đối số, kể cả null:

~~~java
interface CustomerDirectory {
    Customer findById(String customerId);
}

record Customer(String id, String name) {}

// directory là mock của CustomerDirectory.
Customer sample = new Customer("CUS-01", "An");

when(directory.findById(any()))
        .thenReturn(sample);
~~~

Sau khi stub:

~~~java
assertEquals(sample, directory.findById("CUS-01"));
assertEquals(sample, directory.findById(null));
~~~

Cả hai lời gọi đều khớp stub `any()`, vì matcher này bao gồm null.

Điều đó có thể hữu ích nếu test muốn phản hồi giống nhau bất kể tham số, nhưng cũng có rủi ro: nếu service vô tình truyền null thay vì mã khách hợp lệ, stub vẫn khớp và test có thể không phát hiện lỗi. Vì vậy, **đừng chọn `any()` chỉ vì viết nhanh hơn**.

### 4.1. any(Class) khác any()

~~~java
when(directory.findById(any(String.class)))
        .thenReturn(sample);
~~~

`any(String.class)` khớp các giá trị là String, nhưng **không khớp null**. Đây là matcher có kiểu (*typed matcher*). Tên class giúp Mockito biết loại đối số mong đợi và đồng thời tránh khớp null.

Nếu muốn chấp nhận String **hoặc** null, dùng:

~~~java
when(directory.findById(nullable(String.class)))
        .thenReturn(sample);
~~~

Đọc ba câu lệnh:

- `any()`: bất kỳ giá trị nào, kể cả null.
- `any(String.class)`: String không null.
- `nullable(String.class)`: String hoặc null.

## 5. anyString(): chỉ khớp chuỗi không null

Khi tham số là String và test muốn bỏ qua nội dung cụ thể nhưng vẫn yêu cầu có một chuỗi, dùng `anyString()`:

~~~java
when(directory.findById(anyString()))
        .thenReturn(sample);
~~~

Kết quả:

~~~java
assertEquals(sample, directory.findById("CUS-01"));
assertEquals(sample, directory.findById("ANY-CUSTOMER"));
assertEquals(null, directory.findById(null));
~~~

Lời gọi với null **không khớp** stub `anyString()`. Với mock thông thường và kiểu trả về là `Customer`, lời gọi không có stub phù hợp trả giá trị mặc định `null`.

Không nên hiểu `anyString()` là “bất kỳ giá trị nào có thể chuyển thành String”. Nó chỉ khớp đối số có kiểu String và không null.

### 5.1. Khi nào nên dùng anyString?

Dùng khi nội dung chuỗi không phải trọng tâm test, nhưng sự hiện diện của một String không null là điều kiện đủ. Ví dụ, test một adapter chỉ cần kiểm tra dịch vụ có tra cứu bằng một mã chuỗi nào đó.

Nếu **giá trị SKU hoặc customerId cụ thể là hợp đồng nghiệp vụ**, nên dùng giá trị cụ thể hoặc `eq(...)` thay cho `anyString()`. Nếu không, test có thể pass khi service truyền nhầm mã.

## 6. anyInt(): primitive int và wrapper Integer

`anyInt()` khớp giá trị kiểu `int` và đối tượng `Integer` không null:

~~~java
interface DiscountPolicy {
    BigDecimal discountFor(Integer loyaltyPoints);
}

// policy là mock của DiscountPolicy.
when(policy.discountFor(anyInt()))
        .thenReturn(new BigDecimal("10.00"));
~~~

Kết quả:

~~~java
assertEquals(
        new BigDecimal("10.00"),
        policy.discountFor(100));

assertEquals(
        null,
        policy.discountFor(null));
~~~

Vì tham số khai báo là `Integer`, nó có thể nhận null. Nhưng `anyInt()` **không khớp null**. Lời gọi null không tìm thấy stub nên mock trả về giá trị mặc định cho kiểu trả về `BigDecimal`, tức null.

### 6.1. Primitive không thể null, wrapper có thể null

| Kiểu tham số | Có thể nhận null? | Matcher thường dùng |
| --- | --- | --- |
| `int` | Không | `anyInt()`, `eq(2)` |
| `Integer` | Có | `anyInt()` cho giá trị không null; `isNull()` hoặc `nullable(Integer.class)` nếu cho phép null |
| `long` | Không | `anyLong()`, `eq(10L)` |
| `Long` | Có | `anyLong()` cho giá trị không null; `isNull()` / `nullable(Long.class)` cho null |
| `boolean` | Không | `anyBoolean()` |
| `Boolean` | Có | `anyBoolean()` cho giá trị không null; `isNull()` / `nullable(Boolean.class)` cho null |

Với primitive, bản thân Java không cho truyền null. Với wrapper, cần quyết định null có phải đầu vào hợp lệ hay không và viết test thể hiện điều đó.

### 6.2. Dùng nullable cho wrapper

Nếu nghiệp vụ cho phép null và muốn một stub dùng chung cho cả null và số nguyên:

~~~java
when(policy.discountFor(nullable(Integer.class)))
        .thenReturn(new BigDecimal("10.00"));
~~~

Khi đó `discountFor(100)` và `discountFor(null)` đều khớp. Nếu hai trường hợp cần phản hồi khác nhau, hãy khai báo hai stub cụ thể:

~~~java
when(policy.discountFor(isNull()))
        .thenReturn(BigDecimal.ZERO);

when(policy.discountFor(anyInt()))
        .thenReturn(new BigDecimal("10.00"));
~~~

Lời gọi null nhận zero; giá trị Integer không null nhận 10.00.

## 7. isNull và nullable: mô tả null một cách tường minh

### 7.1. isNull(): chỉ khớp null

~~~java
when(directory.findById(isNull()))
        .thenReturn(new Customer("GUEST", "Guest"));
~~~

Lời gọi `findById(null)` khớp; `findById("CUS-01")` không khớp stub này.

`isNull()` hữu ích khi test một nhánh xử lý dữ liệu thiếu hoặc API cho phép null. Nếu null không hợp lệ, thường nên test rằng SUT từ chối trước khi gọi phụ thuộc, thay vì stub phụ thuộc để chấp nhận null.

### 7.2. nullable(Type.class): kiểu chỉ định hoặc null

~~~java
when(directory.findById(nullable(String.class)))
        .thenReturn(sample);
~~~

Matcher này khớp cả:

- Một String không null, ví dụ `"CUS-01"`.
- Giá trị null.

Nó không có nghĩa là “mọi kiểu dữ liệu”. Đối tượng không phải String không khớp.

### 7.3. Phân biệt any(), isNull() và nullable()

| Mong muốn | Matcher |
| --- | --- |
| Bất kỳ giá trị nào, bao gồm null | `any()` |
| Chỉ null | `isNull()` |
| String hoặc null | `nullable(String.class)` |
| Chỉ String không null | `anyString()` hoặc `any(String.class)` |
| Integer không null | `anyInt()` hoặc `any(Integer.class)` |
| Chỉ Integer null | `isNull()` |

Nếu cần mô tả một trường hợp cụ thể, hãy chọn matcher hẹp nhất diễn tả đúng hợp đồng. Điều đó giúp test phát hiện lỗi dữ liệu thay vì vô tình chấp nhận mọi đầu vào.

## 8. eq(): kết hợp giá trị cụ thể với matcher

Giả sử cổng giá nhận hai đối số: SKU và vùng giá:

~~~java
interface PriceCatalog {
    BigDecimal priceFor(String sku, String region);
}
~~~

Ta muốn cố định SKU nhưng không quan tâm vùng miễn là một String không null:

~~~java
when(prices.priceFor(
        eq("BOOK-01"),
        anyString()))
        .thenReturn(new BigDecimal("120.00"));
~~~

Ở đây `eq("BOOK-01")` khớp giá trị cụ thể; `anyString()` khớp vùng bất kỳ không null.

**Quy tắc bắt buộc của Mockito:** nếu một tham số trong lời gọi đã dùng matcher, các tham số còn lại của **cùng lời gọi** cũng phải dùng matcher.

Sai:

~~~java
// SAI: dùng matcher cho region nhưng để sku là giá trị thô.
when(prices.priceFor(
        "BOOK-01",
        anyString()))
        .thenReturn(new BigDecimal("120.00"));
~~~

Đúng:

~~~java
when(prices.priceFor(
        eq("BOOK-01"),
        anyString()))
        .thenReturn(new BigDecimal("120.00"));
~~~

Nếu không tuân thủ, Mockito có thể báo `InvalidUseOfMatchersException`. Khi tất cả tham số đều là giá trị cố định và không cần matcher, dùng trực tiếp giá trị thô cũng hoàn toàn hợp lệ.

### 8.1. eq(null) và isNull()

Có thể dùng `eq(null)` để biểu diễn giá trị null trong một lời gọi đã dùng matcher khác, nhưng `isNull()` thường dễ đọc hơn:

~~~java
when(prices.priceFor(
        eq("BOOK-01"),
        isNull()))
        .thenReturn(new BigDecimal("100.00"));
~~~

Kết quả chỉ áp dụng khi SKU là BOOK-01 và region là null. Cách viết này thể hiện rõ ý định hơn `eq(null)`.

## 9. argThat và matcher theo điều kiện

Các matcher dựng sẵn đủ cho phần lớn trường hợp. Khi cần điều kiện nghiệp vụ cụ thể, dùng `argThat(...)`:

~~~java
when(prices.priceFor(
        eq("BOOK-01"),
        argThat(region ->
                region != null && region.startsWith("VN-"))))
        .thenReturn(new BigDecimal("120.00"));
~~~

Stub chỉ khớp khi SKU là BOOK-01 và vùng là chuỗi không null bắt đầu bằng `VN-`.

Đối với tham số primitive, nên dùng matcher chuyên biệt như `intThat(...)` thay vì `argThat(...)` để tránh vấn đề unboxing null:

~~~java
import static org.mockito.ArgumentMatchers.intThat;

when(inventory.available(
        eq("BOOK-01"),
        intThat(quantity -> quantity > 0)))
        .thenReturn(true);
~~~

Đoạn này minh họa matcher có điều kiện cho số nguyên dương. Các matcher custom nên ngắn và dễ đọc; nếu biểu thức quá phức tạp, hãy tách điều kiện thành hàm có tên hoặc dùng captor để kiểm tra đối số sau khi gọi.

## 10. Ví dụ xuyên suốt: kiểm thử dịch vụ báo giá

Ta kết hợp các matcher trong một service nhỏ. Service nhận customer ID, SKU và số lượng, sau đó lấy khách hàng, kiểm tra tồn kho và lấy giá theo vùng.

Quy tắc nghiệp vụ:

1. Customer ID và SKU phải là chuỗi không rỗng; quantity phải lớn hơn 0.
2. Nếu tồn kho không đủ, ném `OutOfStockException`.
3. Giá được tra theo SKU và vùng của khách hàng.
4. Tổng tiền bằng đơn giá nhân số lượng.

### 10.1. Mã production

~~~java
package com.example.quote;

import java.math.BigDecimal;
import java.util.Objects;

public final class QuoteService {
    private final CustomerDirectory customers;
    private final InventoryGateway inventory;
    private final PriceCatalog prices;

    public QuoteService(
            CustomerDirectory customers,
            InventoryGateway inventory,
            PriceCatalog prices) {
        this.customers = Objects.requireNonNull(customers);
        this.inventory = Objects.requireNonNull(inventory);
        this.prices = Objects.requireNonNull(prices);
    }

    public Quote quote(String customerId, String sku, int quantity) {
        if (customerId == null || customerId.isBlank()
                || sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException("Invalid quote request");
        }

        Customer customer = Objects.requireNonNull(
                customers.findById(customerId), "Customer not found");

        int available = inventory.available(sku);
        if (available < quantity) {
            throw new OutOfStockException(sku);
        }

        BigDecimal unitPrice = Objects.requireNonNull(
                prices.priceFor(sku, customer.region()),
                "Price not found");

        return new Quote(
                customerId, sku, quantity,
                unitPrice, unitPrice.multiply(BigDecimal.valueOf(quantity)));
    }
}

record Customer(String id, String region) {}

record Quote(
        String customerId,
        String sku,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal total) {}

interface CustomerDirectory {
    Customer findById(String customerId);
}

interface InventoryGateway {
    int available(String sku);
}

interface PriceCatalog {
    BigDecimal priceFor(String sku, String region);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}
~~~

### 10.2. Unit test với matcher

~~~java
package com.example.quote;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock CustomerDirectory customers;
    @Mock InventoryGateway inventory;
    @Mock PriceCatalog prices;

    private QuoteService service;

    @BeforeEach
    void setUp() {
        service = new QuoteService(customers, inventory, prices);
    }

    @Test
    void calculatesQuoteUsingTypedAndExactMatchers() {
        Customer customer = new Customer("CUS-01", "VN-SOUTH");

        when(customers.findById(anyString())).thenReturn(customer);
        when(inventory.available(anyString())).thenReturn(10);
        when(prices.priceFor(eq("BOOK-01"), anyString()))
                .thenReturn(new BigDecimal("120.00"));

        Quote actual = service.quote("CUS-01", "BOOK-01", 2);

        assertEquals(
                new Quote(
                        "CUS-01", "BOOK-01", 2,
                        new BigDecimal("120.00"),
                        new BigDecimal("240.00")),
                actual);

        verify(prices).priceFor("BOOK-01", "VN-SOUTH");
    }

    @Test
    void rejectsInvalidInputBeforeCallingAnyDependency() {
        assertThrows(
                IllegalArgumentException.class,
                () -> service.quote(null, "BOOK-01", 2));

        verifyNoInteractions(customers, inventory, prices);
    }

    @Test
    void stopsBeforePriceLookupWhenStockIsInsufficient() {
        when(customers.findById("CUS-01"))
                .thenReturn(new Customer("CUS-01", "VN-SOUTH"));
        when(inventory.available("BOOK-01")).thenReturn(1);

        assertThrows(
                OutOfStockException.class,
                () -> service.quote("CUS-01", "BOOK-01", 2));

        verifyNoInteractions(prices);
    }
}
~~~

Phân tích test đầu:

- `anyString()` cho phép customer ID và SKU là chuỗi không null.
- `eq("BOOK-01")` giữ SKU chính xác khi tra giá.
- `anyString()` cho vùng giá chấp nhận chuỗi vùng bất kỳ, nhưng **không chấp nhận null**.
- `verify(prices).priceFor("BOOK-01", "VN-SOUTH")` xác minh SUT truyền đúng SKU và vùng thực tế lấy từ khách hàng.

Nếu vùng khách hàng có thể null theo hợp đồng dữ liệu, stub `anyString()` sẽ không khớp. Khi đó cần quyết định nghiệp vụ: null có hợp lệ không? Nếu có, dùng `nullable(String.class)` hoặc `isNull()` theo trường hợp; nếu không, xác thực dữ liệu và báo lỗi rõ ràng. Không thay matcher chỉ để làm test xanh.

## 11. Matcher trong verify

Matcher không chỉ dành cho stubbing. Có thể dùng chúng trong `verify(...)`:

~~~java
verify(customers).findById(anyString());
verify(prices).priceFor(eq("BOOK-01"), anyString());
~~~

Các lệnh này xác minh mock đã nhận lời gọi với đối số khớp matcher. Chúng **không** chứng minh giá trị trả về hoặc kết quả nghiệp vụ đúng; cần assertion riêng.

Ví dụ kiểm tra một lời gọi với null:

~~~java
verify(directory).findById(isNull());
~~~

Hoặc xác minh một lời gọi có tham số String hoặc null:

~~~java
verify(directory).findById(nullable(String.class));
~~~

Không dùng matcher quá rộng trong verification nếu test cần phát hiện sai lệch dữ liệu. Ví dụ `verify(prices).priceFor(anyString(), anyString())` sẽ không bắt được trường hợp service truyền nhầm SKU hoặc nhầm vùng. Khi các giá trị thuộc hợp đồng nghiệp vụ đã biết, dùng giá trị cụ thể sẽ rõ hơn.

## 12. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Stub `anyString()` không khớp khi đối số null | `anyString()` loại trừ null | Dùng `isNull()` nếu chỉ nhận null hoặc `nullable(String.class)` nếu nhận cả hai |
| Stub `anyInt()` không khớp Integer null | `anyInt()` chỉ khớp giá trị số không null | Dùng `isNull()` hoặc `nullable(Integer.class)` nếu wrapper cho phép null |
| `any()` làm test pass dù SUT truyền null | `any()` bao gồm null | Dùng matcher hẹp hơn hoặc đối số cụ thể |
| `InvalidUseOfMatchersException` | Trộn matcher với đối số thô trong cùng lời gọi | Dùng `eq(...)` cho các tham số cố định |
| `NullPointerException` trong matcher primitive tùy chỉnh | `argThat` có thể trả dummy null và bị unbox | Dùng `intThat`, `longThat`, `booleanThat` phù hợp |
| Matcher không được dùng trong test | Stubbing không khớp hoặc nhánh SUT không gọi mock | Đối chiếu đối số thật và chỉ stub nhánh đang kiểm tra |
| Matcher quá rộng che lỗi | `any()` hoặc `anyString()` chấp nhận dữ liệu sai | Dùng `eq(...)` hoặc matcher điều kiện |
| `any()` gây mơ hồ overload | Java không suy luận được kiểu tham số mong muốn | Dùng `any(String.class)`, `anyInt()` hoặc matcher đúng kiểu |
| Dùng matcher như dữ liệu bình thường | Hiểu nhầm giá trị dummy là dữ liệu thực | Chỉ dùng matcher trong stubbing/verification |

### 12.1. Overload và kiểu tham số

Giả sử một mock có hai overload:

~~~java
interface SearchGateway {
    Product find(String sku);
    Product find(Integer internalId);
}
~~~

Cách viết `when(search.find(any()))` có thể mơ hồ với trình biên dịch vì Java không biết overload nào được chọn. Hãy nêu kiểu rõ:

~~~java
when(search.find(any(String.class))).thenReturn(product);
when(search.find(any(Integer.class))).thenReturn(product);
~~~

Nếu tham số có thể null và muốn khớp cả null, dùng `nullable(String.class)` hoặc `nullable(Integer.class)` ở đúng overload.

### 12.2. Không kiểm tra null bằng anyString

Đoạn này không kiểm tra được null:

~~~java
verify(directory).findById(anyString());
~~~

Nếu mục tiêu là chứng minh SUT đã gọi với null, phải viết:

~~~java
verify(directory).findById(isNull());
~~~

Nếu mục tiêu là chứng minh SUT **không bao giờ gọi phụ thuộc** khi dữ liệu đầu vào null, hãy dùng `verifyNoInteractions(directory)` hoặc `verify(directory, never()).findById(any())` theo phạm vi tương tác cần kiểm tra. Cách thứ hai cần cẩn thận vì `any()` bao gồm null; đó chính là điều có thể hữu ích khi xác minh không có lời gọi với bất kỳ giá trị nào.

## 13. Lưu ý về varargs

Một phương thức Java có thể nhận tham số biến thiên:

~~~java
interface AuditLogger {
    void record(String event, String... tags);
}
~~~

Với varargs, compiler chuyển danh sách phần tử thành một mảng ở phía method. Mockito 5 cải thiện cách khớp varargs; khi muốn khớp **toàn bộ mảng varargs**, hãy dùng matcher có kiểu mảng rõ ràng, chẳng hạn:

~~~java
verify(logger).record(
        eq("ORDER_CREATED"),
        any(String[].class));
~~~

Matcher `any(String[].class)` loại trừ null; nếu cần cho phép cả mảng null, cân nhắc `nullable(String[].class)`. Nếu mục tiêu là kiểm tra từng phần tử hoặc số lượng tag, dùng `ArgumentCaptor<String[]>` hoặc matcher có điều kiện trên mảng để thể hiện chính xác hợp đồng. Hành vi varargs phụ thuộc phiên bản Mockito; hãy theo API của phiên bản đang được khóa trong build thay vì suy luận từ các ví dụ của phiên bản cũ.

## 14. Nguyên tắc chọn matcher vừa đủ

Có thể chọn theo câu hỏi:

1. **Giá trị cụ thể có quan trọng không?** Dùng đối số cụ thể hoặc `eq(value)`.
2. **Chỉ cần bất kỳ giá trị nào, kể cả null?** Dùng `any()`.
3. **Cần một kiểu không null?** Dùng `anyString()`, `anyInt()`, `any(Type.class)`.
4. **Cần đúng null?** Dùng `isNull()`.
5. **Cần kiểu cụ thể hoặc null?** Dùng `nullable(Type.class)`.
6. **Cần điều kiện phức tạp?** Dùng `argThat(...)` hoặc matcher primitive chuyên biệt.
7. **Cần kiểm tra nhiều trường của đối tượng SUT tạo ra?** Dùng `ArgumentCaptor` trong verification thay vì nhồi điều kiện vào matcher.

Matcher tốt là matcher diễn tả đúng điều test cần bảo vệ. Nếu SKU, customer ID hoặc số lượng sai sẽ làm nghiệp vụ sai, hãy kiểm tra chúng một cách chính xác. Nếu nội dung tham số không thuộc trọng tâm test, matcher tổng quát có thể giảm coupling không cần thiết.

## 15. Bài tập thực hành

### Bài 1 — So sánh any và anyString

Tạo mock `CustomerDirectory`, stub `findById(any())` và gọi bằng một chuỗi cùng null. Lặp lại với `anyString()`. Ghi lại kết quả và giải thích vì sao lời gọi null chỉ khớp ở trường hợp đầu.

### Bài 2 — anyInt với Integer

Tạo mock `DiscountPolicy.discountFor(Integer points)`. Stub `anyInt()`, gọi bằng 100 và null. Sau đó đổi thành `nullable(Integer.class)`. Dự đoán phản hồi ở mỗi trường hợp.

### Bài 3 — Tách riêng null

Stub `isNull()` trả `BigDecimal.ZERO`, stub `anyInt()` trả mức giảm 10.00. Kiểm tra null và số nguyên không null nhận phản hồi khác nhau.

### Bài 4 — Sửa InvalidUseOfMatchersException

Viết một stub sai cho `priceFor(String sku, String region)` bằng cách trộn chuỗi thô với `anyString()`. Quan sát lỗi rồi sửa bằng `eq("BOOK-01")`.

### Bài 5 — Phát hiện matcher quá rộng

Trong `QuoteServiceTest`, thay `eq("BOOK-01")` bằng `anyString()`. Thử sửa SUT để truyền nhầm SKU và xem test nào phát hiện được lỗi. Khôi phục matcher chính xác và giải thích vì sao test bảo vệ hợp đồng tốt hơn.

### Bài 6 — Matcher trong verify

Viết verification xác minh customer ID là một String không null; sau đó viết verification cho null. So sánh `anyString()`, `isNull()` và `nullable(String.class)`.

### Bài 7 — Overload

Với `SearchGateway.find(String)` và `find(Integer)`, thử `any()` và quan sát khả năng mơ hồ của Java. Sửa bằng matcher có kiểu cụ thể.

## 16. Checklist cuối bài

- [ ] Hiểu matcher được dùng trong stubbing và verification, không phải dữ liệu đầu vào thông thường.
- [ ] Biết `any()` khớp cả null.
- [ ] Biết `anyString()`, `anyInt()` và `any(Type.class)` loại trừ null.
- [ ] Biết `isNull()` chỉ khớp null.
- [ ] Biết `nullable(Type.class)` khớp kiểu chỉ định hoặc null.
- [ ] Phân biệt primitive và wrapper, đặc biệt `int` với `Integer`.
- [ ] Dùng `eq(...)` cho các đối số cố định khi cùng lời gọi đã có matcher khác.
- [ ] Dùng matcher có kiểu để giải quyết overload mơ hồ.
- [ ] Không dùng matcher rộng để che lỗi truyền nhầm dữ liệu.
- [ ] Biết khi nào nên dùng `argThat`, matcher primitive hoặc `ArgumentCaptor`.
- [ ] Hiểu khác biệt varargs ở phiên bản Mockito đang sử dụng.

**Ghi nhớ:** `any()` có chủ đích bao gồm null; `anyString()`, `anyInt()` và `any(Type.class)` kiểm tra kiểu không null. Khi null có ý nghĩa nghiệp vụ, hãy chọn `isNull()` hoặc `nullable(Type.class)` để thể hiện rõ ý định. Matcher càng sát hợp đồng cần kiểm tra, unit test càng có khả năng phát hiện lỗi dữ liệu mà không bị ràng buộc vào chi tiết triển khai.

