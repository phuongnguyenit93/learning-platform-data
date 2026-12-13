# InvalidUseOfMatchersException và trộn matcher sai cách

> **Chương:** Chẩn đoán lỗi. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài học giúp chẩn đoán `InvalidUseOfMatchersException` trong Mockito, đặc biệt khi trộn giá trị literal với argument matcher trong cùng một lời gọi. Người học sẽ hiểu matcher dùng để làm gì, vì sao matcher không phải dữ liệu đầu vào thông thường, cách sửa stubbing/verification, xử lý `null` và kiểu primitive, dùng `argThat`/`ArgumentCaptor` đúng chỗ và giữ test Java dễ đọc, bền khi refactor.

## 1. Nhận diện lỗi và nguyên nhân phổ biến nhất

`InvalidUseOfMatchersException` là lỗi Mockito báo khi cách dùng argument matcher không hợp lệ. Trường hợp thường gặp nhất là **một lời gọi mock có ít nhất một matcher nhưng các đối số còn lại lại truyền literal trực tiếp**.

Ví dụ sai:

```java
when(repository.find(
        eq("SKU-1"),
        "vi-VN"
)).thenReturn(Optional.of(product));
```

Trong cùng invocation `repository.find(...)`:

- `eq("SKU-1")` là matcher.
- `"vi-VN"` là literal thông thường.

Mockito cần một matcher tương ứng cho **tất cả đối số của invocation đó** khi đã dùng matcher ở bất kỳ vị trí nào. Vì vậy cách viết trên không hợp lệ và có thể ném `InvalidUseOfMatchersException`.

Sửa bằng `eq` cho đối số còn lại:

```java
when(repository.find(
        eq("SKU-1"),
        eq("vi-VN")
)).thenReturn(Optional.of(product));
```

Hoặc nếu không cần matcher, dùng toàn bộ literal:

```java
when(repository.find("SKU-1", "vi-VN"))
        .thenReturn(Optional.of(product));
```

**Quy tắc cần nhớ:** trong một lần gọi mock dùng để stubbing hoặc verification, hãy chọn **toàn bộ literal** hoặc **toàn bộ matcher**. Không trộn hai kiểu trong cùng invocation.

Lỗi thường xuất hiện trong các thao tác:

- `when(mock.method(...))` hoặc `given(mock.method(...))` khi stubbing;
- `verify(mock).method(...)` khi verification;
- `doThrow(...).when(mock).voidMethod(...)` khi stubbing method `void`;
- lời gọi có nhiều tham số, varargs hoặc matcher tùy chỉnh.

## 2. Ví dụ đầy đủ: repository có hai tham số

Ta dùng một service tìm sản phẩm theo SKU và locale. Mục tiêu là kiểm tra service truyền đúng dữ liệu đến repository.

Mã production Java 17:

```java
package training.matchers;

import java.util.Objects;
import java.util.Optional;

record Product(String sku, String name) {}

interface ProductRepository {
    Optional<Product> find(String sku, String locale);
}

public final class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    public Optional<Product> find(String rawSku, String locale) {
        if (rawSku == null || rawSku.isBlank()
                || locale == null || locale.isBlank()) {
            throw new IllegalArgumentException("SKU and locale are required");
        }

        return repository.find(rawSku.trim(), locale);
    }
}
```

Test JUnit Jupiter + Mockito:

```java
package training.matchers;

import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ProductServiceTest {
    @Mock
    ProductRepository repository;

    private ProductService sut;

    @BeforeEach
    void setUp() {
        sut = new ProductService(repository);
    }

    @Test
    void timSanPhamVoiSkuDaTrim() {
        Product expected = new Product("SKU-1", "Keyboard");

        when(repository.find(eq("SKU-1"), eq("vi-VN")))
                .thenReturn(Optional.of(expected));

        Optional<Product> actual = sut.find(" SKU-1 ", "vi-VN");

        assertEquals(Optional.of(expected), actual);
        verify(repository).find(eq("SKU-1"), eq("vi-VN"));
    }

    @Test
    void localeCoTheLaBatKyChuoiKhongNull() {
        Product expected = new Product("SKU-2", "Mouse");

        when(repository.find(eq("SKU-2"), anyString()))
                .thenReturn(Optional.of(expected));

        assertEquals(
                Optional.of(expected),
                sut.find("SKU-2", "en-US")
        );

        verify(repository).find(eq("SKU-2"), anyString());
    }
}
```

Ở test thứ nhất, hai đối số đều dùng `eq`. Ở test thứ hai, một đối số dùng `eq` và đối số còn lại dùng `anyString`. Cả hai đều hợp lệ vì **mỗi vị trí đối số đều có matcher**.

Lưu ý: `anyString()` không có nghĩa là test không quan tâm mọi dữ liệu. Nó chỉ phù hợp khi locale thực sự không phải điều test cần khóa. Nếu locale là contract của kịch bản, hãy dùng `eq("vi-VN")` để test phát hiện SUT truyền nhầm locale.

## 3. Vì sao matcher phải dùng đồng bộ trong một invocation?

Matcher của Mockito không phải là giá trị thực để truyền vào method. Các lời gọi như `anyString()`, `eq("SKU-1")` hoặc `argThat(...)` **đăng ký điều kiện so khớp cho Mockito**, đồng thời trả về một giá trị giả/dummy để Java có thể hoàn thành biểu thức gọi method.

Khi viết:

```java
when(repository.find(eq("SKU-1"), anyString()))
        .thenReturn(Optional.of(product));
```

Mockito diễn giải invocation vừa thực hiện như một mẫu:

- Đối số thứ nhất phải bằng `"SKU-1"`.
- Đối số thứ hai phải khớp điều kiện `anyString()`.

Literal trực tiếp không đăng ký điều kiện matcher tương ứng. Nếu trộn matcher và literal, số lượng/cách ánh xạ matcher không khớp với số đối số mà Mockito đang kiểm tra.

### Matcher không phải placeholder để lưu thành biến dữ liệu

Không viết:

```java
String skuMatcher = eq("SKU-1");
String localeMatcher = anyString();

when(repository.find(skuMatcher, localeMatcher))
        .thenReturn(Optional.of(product));
```

Cách này hiểu sai API. Giá trị trả về từ matcher chỉ là dummy value; điều kiện match được đăng ký cho invocation Mockito tiếp theo theo cơ chế nội bộ của framework. Không lưu matcher vào biến rồi dùng như dữ liệu nghiệp vụ, không truyền nó vào SUT và không dùng để dựng expected object.

Hãy gọi matcher **ngay bên trong** invocation stubbing hoặc verification:

```java
when(repository.find(eq("SKU-1"), anyString()))
        .thenReturn(Optional.of(product));
```

### Quy tắc áp dụng theo từng invocation, không phải cả test

Bạn có thể dùng literal trong một stubbing và matcher trong một verification khác:

```java
when(repository.find("SKU-1", "vi-VN"))
        .thenReturn(Optional.of(product));

// Invocation khác: mọi đối số ở đây đều là matcher.
verify(repository).find(eq("SKU-1"), anyString());
```

Điều quan trọng là **mỗi lời gọi method đang được Mockito diễn giải** phải nhất quán. Không cần biến mọi lời gọi Mockito trong toàn test thành matcher chỉ vì một dòng đã dùng matcher.

## 4. Những dạng trộn matcher sai thường gặp

| Cách viết sai | Vì sao sai | Cách sửa |
| --- | --- | --- |
| `when(repo.find(eq("SKU-1"), "vi-VN"))` | Một matcher + một literal trong cùng invocation | `when(repo.find(eq("SKU-1"), eq("vi-VN")))` |
| `verify(gateway).send(anyString(), "payload")` | Verification cũng áp dụng quy tắc all-or-none | `verify(gateway).send(anyString(), eq("payload"))` |
| `when(port.reserve(anyString(), 2))` | Matcher ở SKU, literal ở quantity | `when(port.reserve(anyString(), eq(2)))` |
| `doThrow(error).when(port).send(eq("EMAIL"), 3)` | Method void vẫn phải dùng matcher nhất quán | `doThrow(error).when(port).send(eq("EMAIL"), eq(3))` |
| `verify(port).record(argThat(x -> x > 0), "AUDIT")` | Matcher tùy chỉnh đi cùng literal | `verify(port).record(intThat(x -> x > 0), eq("AUDIT"))` |
| `when(repo.find(any(), "vi-VN"))` | Matcher `any()` đi cùng literal | `when(repo.find(any(), eq("vi-VN")))` |

Một số dòng trong bảng là ví dụ rút gọn, giả định method có đúng kiểu tham số tương ứng. Hãy ưu tiên sửa bằng matcher rõ nghĩa như `eq`, `anyInt`, `isNull` thay vì thay mọi thứ bằng `any()`.

### Dùng toàn literal cũng hoàn toàn hợp lệ

Nếu test chỉ có một trường hợp cụ thể, cách này thường dễ đọc nhất:

```java
when(repository.find("SKU-1", "vi-VN"))
        .thenReturn(Optional.of(product));

verify(repository).find("SKU-1", "vi-VN");
```

Không cần thêm `eq` cho mọi đối số nếu không có lý do cần matcher. Matcher hữu ích khi muốn so khớp linh hoạt, không phải một yêu cầu bắt buộc của Mockito.

## 5. Quy tắc áp dụng cho stubbing và verification

### 5.1. Stubbing: when/thenReturn

Sai:

```java
when(repository.find(eq("SKU-1"), "vi-VN"))
        .thenReturn(Optional.of(product));
```

Đúng:

```java
when(repository.find(eq("SKU-1"), eq("vi-VN")))
        .thenReturn(Optional.of(product));
```

Hoặc dùng toàn literal:

```java
when(repository.find("SKU-1", "vi-VN"))
        .thenReturn(Optional.of(product));
```

### 5.2. Verification: verify

Sai:

```java
verify(gateway).send(anyString(), "WELCOME");
```

Đúng:

```java
verify(gateway).send(anyString(), eq("WELCOME"));
```

Mockito không phân biệt quy tắc matcher giữa stubbing và verification. Cả hai đều mô tả một invocation của mock.

### 5.3. Stubbing method void: doThrow/doAnswer

Với method `void`, dùng nhóm API `doThrow`, `doNothing` hoặc `doAnswer`:

```java
interface NotificationGateway {
    void send(String channel, String payload, int retries);
}

NotificationGateway gateway = mock(NotificationGateway.class);
RuntimeException failure = new RuntimeException("offline");

doThrow(failure).when(gateway).send(
        eq("EMAIL"),
        anyString(),
        eq(2)
);
```

Cả ba đối số đều dùng matcher. Việc method trả `void` không làm thay đổi quy tắc. Đừng viết `when(gateway.send(...))` vì Java không có giá trị trả về để đưa vào `when`.

## 6. Chọn matcher phù hợp cho null và kiểu dữ liệu

Một phần lỗi khó chẩn đoán xuất hiện khi dùng matcher quá rộng hoặc matcher không tương thích kiểu tham số.

### 6.1. anyString và null

Trong Mockito hiện đại, `anyString()` khớp một giá trị `String` không null. Nếu cần khớp `null`, dùng `isNull()` hoặc matcher phù hợp với nullable contract.

Ví dụ:

```java
interface ProfileRepository {
    Optional<Profile> findByAlias(String alias);
}

when(repository.findByAlias(isNull()))
        .thenReturn(Optional.empty());

when(repository.findByAlias(anyString()))
        .thenReturn(Optional.of(profile));
```

`any(Class)` cũng thực hiện kiểm tra kiểu và không khớp `null`. Nếu cần chấp nhận cả null lẫn giá trị đúng kiểu, Mockito có matcher `nullable(String.class)` ở các phiên bản hỗ trợ API đó.

Đừng dùng `anyString()` để giả định method nhận cả `null`. Hãy viết test riêng cho null nếu null là trường hợp được phép hoặc cần bị từ chối.

### 6.2. Primitive: dùng matcher đúng kiểu

Giả sử method nhận `int`:

```java
interface StockPort {
    boolean reserve(String sku, int quantity);
}
```

Dùng:

```java
when(stock.reserve(anyString(), anyInt())).thenReturn(true);
```

Tránh:

```java
when(stock.reserve(anyString(), any())).thenReturn(true);
```

Vì `any()` là matcher cho object và giá trị dummy của nó có thể là `null`; Java phải unbox sang `int`, dẫn tới `NullPointerException` trước khi Mockito xử lý như mong đợi. Dùng `anyInt()`, `intThat(...)` hoặc `eq(2)` cho tham số primitive.

Một số matcher primitive thường dùng:

| Kiểu tham số | Matcher tương ứng |
| --- | --- |
| `boolean` | `anyBoolean()` |
| `byte` | `anyByte()` |
| `short` | `anyShort()` |
| `int` | `anyInt()` |
| `long` | `anyLong()` |
| `float` | `anyFloat()` |
| `double` | `anyDouble()` |
| `char` | `anyChar()` |

Với primitive, dùng matcher chuyên biệt giúp tránh lỗi unboxing và thể hiện đúng kiểu của API.

### 6.3. Muốn khớp null tường minh

Nếu tham số là object:

```java
when(repository.findByAlias(isNull()))
        .thenReturn(Optional.empty());
```

Nếu muốn khớp chính xác một object:

```java
when(repository.findByAlias(eq("alice")))
        .thenReturn(Optional.of(profile));
```

`isNull()` nói rõ ý định “đối số phải là null”; `eq(value)` nói rõ “đối số bằng giá trị này”. Chọn matcher diễn tả contract, đừng dùng `any()` nếu test cần bảo vệ dữ liệu.

## 7. Custom matcher với argThat và intThat

Khi matcher có quy tắc nghiệp vụ, `argThat` cho phép mô tả điều kiện thay vì so sánh một literal.

Ví dụ chỉ chấp nhận SKU bắt đầu bằng `SKU-`:

```java
when(repository.find(
        argThat((String sku) ->
                sku != null && sku.startsWith("SKU-")),
        eq("vi-VN")
)).thenReturn(Optional.of(product));
```

Cả hai tham số đều là matcher. Lambda phải xử lý null an toàn nếu kiểu tham số có thể nhận null.

Với primitive, dùng matcher chuyên biệt:

```java
when(stock.reserve(
        argThat((String sku) -> sku != null && sku.startsWith("SKU-")),
        intThat(quantity -> quantity > 0)
)).thenReturn(true);
```

Trong ví dụ này, `argThat` được dùng cho tham số String và `intThat` cho tham số int. Không truyền `argThat` cho primitive rồi để Java tự unbox một giá trị dummy có thể là null.

### 7.1. Matcher nên diễn tả điều kiện cần, không che lỗi

Matcher này quá rộng nếu test cần bảo vệ SKU cụ thể:

```java
when(repository.find(anyString(), anyString()))
        .thenReturn(Optional.of(product));
```

SUT có thể truyền nhầm SKU hoặc locale mà test vẫn nhận cùng một kết quả. Hãy chọn:

- `eq("SKU-1")` nếu SKU cụ thể là contract;
- `startsWith("SKU-")` hoặc `argThat(...)` nếu mọi SKU theo một quy tắc đều được chấp nhận;
- `anyString()` nếu giá trị đó thật sự không liên quan tới hành vi đang kiểm tra.

Custom matcher không nên trở thành một bản sao phức tạp của logic production. Nếu matcher có nhiều nhánh, nhiều state hoặc nhiều điều kiện khó đọc, cân nhắc captor rồi assert các field sau invocation.

## 8. ArgumentCaptor cũng là matcher

`ArgumentCaptor.capture()` được dùng bên trong verification để lấy đối số của invocation. Nó tham gia vào cơ chế matcher, vì vậy quy tắc all-or-none vẫn áp dụng.

Ví dụ interface:

```java
interface AuditGateway {
    void record(String eventType, String payload, int priority);
}
```

Verification sai:

```java
ArgumentCaptor<String> payloadCaptor =
        ArgumentCaptor.forClass(String.class);

verify(audit).record(
        eq("ORDER_CREATED"),
        payloadCaptor.capture(),
        2
);
```

Ở đây `eq` và `capture` là matcher, nhưng `2` là literal. Sửa:

```java
verify(audit).record(
        eq("ORDER_CREATED"),
        payloadCaptor.capture(),
        eq(2)
);
```

Sau đó dùng JUnit assertion:

```java
assertEquals("{\"orderId\":\"ORD-1\"}", payloadCaptor.getValue());
```

**Captor thu đối số, JUnit kiểm tra nội dung.** Không dùng matcher như dữ liệu expected, và không cần captor nếu `verify(mock).method(expected)` đã biểu đạt rõ kỳ vọng.

### 8.1. Ví dụ test hoàn chỉnh với captor

```java
@Test
void ghiAuditDungEventPayloadVaPriority() {
    AuditGateway audit = mock(AuditGateway.class);
    OrderService sut = new OrderService(audit);

    sut.createOrder("ORD-1");

    ArgumentCaptor<String> payloadCaptor =
            ArgumentCaptor.forClass(String.class);

    verify(audit).record(
            eq("ORDER_CREATED"),
            payloadCaptor.capture(),
            eq(2)
    );

    assertEquals(
            "{\"orderId\":\"ORD-1\"}",
            payloadCaptor.getValue()
    );
}
```

Đây là snippet minh họa trong JUnit Jupiter; `OrderService` cần được định nghĩa với hành vi tạo order và gọi audit tương ứng. Trong test thực tế, nên stub các collaborator khác mà service cần và assert output/exception theo contract. Điểm bài học là **mọi tham số của verification đều dùng matcher khi đã dùng `capture()`**.

## 9. Những nguyên nhân khác ngoài trộn literal và matcher

Không phải mọi `InvalidUseOfMatchersException` đều xuất phát từ dòng nhìn thấy rõ một literal.

| Nguyên nhân | Ví dụ không nên dùng | Hướng xử lý |
| --- | --- | --- |
| Matcher gọi ngoài stubbing/verification | `String sku = anyString();` | Đưa matcher trực tiếp vào `when`/`verify`. |
| Lưu matcher vào biến rồi dùng sau | `String sku = eq("SKU-1");` | Gọi `eq` ngay trong invocation. |
| Matcher dùng trong assertion JUnit | `assertEquals(anyString(), actual);` | Dùng expected literal hoặc assert phù hợp. |
| Số matcher không khớp số tham số | `when(port.call(eq("A"), anyInt(), 3))` | Thêm `eq(3)` hoặc dùng literal cho toàn invocation. |
| Dùng matcher cho method thường, không phải mock | `service.find(anyString())` | Truyền dữ liệu test thật vào SUT. |
| Trộn matcher trong nested call | `when(repo.find(eq(prefix + anyString()), eq("vi")))` | Tạo giá trị test trước; matcher chỉ ở đối số trực tiếp của mock invocation. |
| Dùng sai matcher primitive | `port.reserve(anyString(), any())` với quantity là int | Dùng `anyInt()` hoặc `intThat(...)`. |
| Dùng nhầm static import | Import matcher từ thư viện khác hoặc method trùng tên | Dùng static import rõ từ `org.mockito.ArgumentMatchers`. |
| Một invocation trước đó để lại matcher chưa được dùng | Matcher bị gọi riêng trong helper hoặc biểu thức bị ngắt | Tìm lần gọi matcher gần nhất nằm ngoài `when`/`verify` và bỏ cách dùng đó. |

### 9.1. Nested call không phải chỗ đặt matcher

Ví dụ dễ nhầm:

```java
when(repository.find(
        eq(prefix + anyString()),
        eq("vi-VN")
)).thenReturn(Optional.of(product));
```

`anyString()` được gọi trong phép nối chuỗi Java **trước** khi lời gọi `repository.find` hoàn tất. Nó không phải cách mô tả “chuỗi bắt đầu bằng prefix”. Giá trị trả về của matcher chỉ là dummy value; việc ghép chuỗi làm mất ý nghĩa điều kiện match.

Hãy dùng custom matcher trực tiếp ở đối số:

```java
when(repository.find(
        argThat((String sku) ->
                sku != null && sku.startsWith(prefix)),
        eq("vi-VN")
)).thenReturn(Optional.of(product));
```

Hoặc tạo một SKU thật trong test và dùng `eq(expectedSku)`.

## 10. Chẩn đoán theo thông báo lỗi và vị trí xảy ra

Khi gặp `InvalidUseOfMatchersException`, đừng sửa bằng cách thay tất cả literal thành `any()`. Hãy lần lượt kiểm tra:

1. **Tìm invocation Mockito được báo.** Đó là dòng stubbing, verification hay `doThrow`?
2. **Đếm số đối số trực tiếp của method.** Ví dụ `find(sku, locale)` có hai đối số.
3. **Đếm matcher trong chính invocation đó.** `eq`, `anyString`, `isNull`, `argThat` và `capture` đều là matcher.
4. Nếu đã dùng ít nhất một matcher, **mọi đối số còn lại cũng phải là matcher**.
5. Kiểm tra kiểu trả về của matcher có phù hợp tham số không; primitive phải dùng matcher primitive.
6. Tìm matcher bị gọi ngoài invocation, ví dụ trong biến local, assertion, helper hoặc phép nối chuỗi.
7. Kiểm tra static import có đúng từ Mockito không.
8. Chạy lại đúng test nhỏ nhất để chắc lỗi đã được sửa, rồi mới chạy nhóm test liên quan.

Ví dụ thông báo có thể nói số matcher thực tế không bằng số đối số của invocation. Con số cụ thể phụ thuộc method và phiên bản Mockito; hãy dùng nó như gợi ý để tìm vị trí, không sửa bằng cách đoán.

### Bảng quyết định sửa nhanh

| Bạn muốn diễn tả | Cách viết |
| --- | --- |
| Tất cả đối số phải chính xác | Dùng toàn bộ literal hoặc `eq(...)` cho từng vị trí |
| Một số đối số chính xác, một số linh hoạt | Dùng `eq(...)` kết hợp `any...()`/`argThat(...)` cho mọi vị trí |
| Đối số phải là null | `isNull()` |
| Đối số String bất kỳ nhưng không null | `anyString()` |
| Đối số primitive int bất kỳ | `anyInt()` |
| Đối số primitive theo điều kiện | `intThat(...)` |
| Muốn kiểm tra một phần object được truyền | `ArgumentCaptor.capture()` rồi assert |
| Không cần điều kiện đặc biệt | Dùng literal, không cần matcher |

## 11. Lỗi matcher và lỗi Mockito khác nhau thế nào?

Một số exception thường xuất hiện gần nhau nhưng nguyên nhân khác nhau:

| Exception / lỗi | Thường chỉ ra điều gì? | Bước kiểm tra |
| --- | --- | --- |
| `InvalidUseOfMatchersException` | Cách dùng matcher không nhất quán hoặc matcher được gọi sai ngữ cảnh | Đếm matcher và đối số trong invocation; kiểm tra matcher ngoài stubbing/verify. |
| `NullPointerException` khi stubbing primitive | Matcher object trả dummy null rồi Java unbox sang primitive | Thay `any()`/`argThat` bằng `anyInt()`/`intThat` đúng kiểu. |
| `UnnecessaryStubbingException` | Stub đã khai báo nhưng không được dùng trong test | Xóa stub thừa hoặc chuyển stub tới test cần. |
| `PotentialStubbingProblem` | Invocation thực tế có thể không khớp đối số đã stub trong strict stubbing | Kiểm tra dữ liệu SUT truyền vào và matcher. |
| `WantedButNotInvoked` | Verification yêu cầu lời gọi không xảy ra | Kiểm tra nhánh SUT, mock instance và điều kiện đầu vào. |
| `ArgumentsAreDifferent` | Có lời gọi nhưng đối số thực tế khác kỳ vọng verify | So sánh giá trị thực và contract; dùng captor nếu cần đọc object. |
| `NotAMockException` | Đưa object thật vào API chỉ nhận mock/spy | Chỉ verify Mockito mock/spy; assert trực tiếp object thật. |

Đừng xử lý tất cả bằng `lenient()` hoặc `any()`. Những công cụ đó không sửa một invocation dùng matcher sai và có thể làm test mất khả năng phát hiện lỗi truyền dữ liệu.

## 12. Quy tắc static import và tên method trùng nhau

Mockito có nhiều matcher tên phổ biến như `any`, `eq`, `isNull`, `argThat`. Một số thư viện assertion hoặc matcher khác cũng có tên tương tự. Nếu import tĩnh nhiều thư viện, IDE có thể tự chọn nhầm hoặc báo ambiguous method.

Trong test Mockito, các import thường dùng:

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.ArgumentMatchers.argThat;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
```

Không import `any` từ Hamcrest rồi nghĩ đó là `ArgumentMatchers.any`. Nếu codebase có matcher trùng tên, gọi đầy đủ:

```java
org.mockito.ArgumentMatchers.anyString()
```

Khi đọc một stack trace, xem **package đầy đủ của matcher** và dòng test sử dụng nó. Tên method trùng nhau không có nghĩa semantics giống nhau.

## 13. Anti-pattern: dùng matcher để làm test “dễ xanh”

Giả sử service phải tìm đúng SKU và locale:

```java
when(repository.find(anyString(), anyString()))
        .thenReturn(Optional.of(product));
```

Test có thể pass ngay cả khi SUT truyền `"SKU-WRONG"` hoặc `"en-US"`. Đây không phải lỗi matcher về cú pháp, nhưng là **matcher quá rộng so với contract**.

Cách tốt hơn:

```java
when(repository.find(eq("SKU-1"), eq("vi-VN")))
        .thenReturn(Optional.of(product));

Optional<Product> actual = sut.find(" SKU-1 ", "vi-VN");

assertEquals(Optional.of(product), actual);
verify(repository).find(eq("SKU-1"), eq("vi-VN"));
```

Hãy tự hỏi:

- Giá trị nào có ý nghĩa nghiệp vụ và cần khóa?
- Giá trị nào thực sự không liên quan đến test?
- Có thể dùng object thật/record để so sánh theo giá trị không?
- Có cần captor, hay một `eq(expected)` là đủ?

Matcher rộng có chỗ đứng, nhưng phải là một quyết định rõ ràng chứ không phải cách né `InvalidUseOfMatchersException`.

## 14. Bài thực hành tự kiểm tra

### Bài A — Sửa một stubbing trộn matcher

Cho:

```java
when(repository.find(eq("SKU-1"), "vi-VN"))
        .thenReturn(Optional.of(product));
```

Sửa theo hai cách: (1) toàn literal; (2) toàn matcher. Giải thích vì sao cách ban đầu ném `InvalidUseOfMatchersException`.

### Bài B — Sửa verification có matcher

Cho:

```java
verify(gateway).send(anyString(), "WELCOME", 2);
```

Viết lại bằng `eq("WELCOME")` và `eq(2)`. Nêu vì sao quy tắc áp dụng cả verification chứ không chỉ stubbing.

### Bài C — Primitive và unboxing

Một mock có method `boolean reserve(String sku, int quantity)`. So sánh `any()` với `anyInt()` ở tham số thứ hai. Dự đoán vì sao matcher object có thể dẫn tới `NullPointerException` khi Java unbox, rồi sửa bằng `anyInt()` hoặc `intThat(q -> q > 0)`.

### Bài D — Null có được chấp nhận?

Một repository có `findByAlias(String alias)`. Viết hai stub riêng cho `null` và một String không null. Giải thích vì sao `anyString()` không phải matcher cho null và khi nào `nullable(String.class)` phù hợp.

### Bài E — Matcher ngoài invocation

Một test viết `String sku = anyString();` rồi gọi `sut.find(sku)`. Giải thích vì sao đây không phải cách truyền input tùy ý cho SUT. Thay bằng dữ liệu test thật như `"SKU-1"` và đặt `anyString()` bên trong `when`/`verify` nếu thực sự cần.

### Bài F — ArgumentCaptor cũng là matcher

Cho `verify(audit).record(eq("ORDER_CREATED"), captor.capture(), 2)`. Sửa đối số thứ ba thành matcher đúng kiểu. Sau đó assert payload lấy được bằng JUnit.

### Bài G — Custom matcher

Viết matcher cho SKU không null và bắt đầu bằng `SKU-`, đồng thời locale phải chính xác `vi-VN`. Bảo đảm cả hai đối số đều là matcher. Nêu trường hợp dùng `eq` đơn giản hơn custom matcher.

### Bài H — Đọc stack trace

Một test báo số matcher không khớp số tham số. Lập quy trình tìm invocation liên quan, đếm matcher, kiểm tra nested call, static import và kiểu primitive. Không giải quyết bằng cách thay mọi đối số thành `any()`.

### Đáp án định hướng

- **A:** Dùng `find("SKU-1", "vi-VN")` hoặc `find(eq("SKU-1"), eq("vi-VN"))`.
- **B:** `send(anyString(), eq("WELCOME"), eq(2))`.
- **C:** `anyInt()`/`intThat(...)` là lựa chọn phù hợp cho `int`.
- **D:** Dùng `isNull()` cho null và `anyString()` cho String không null; `nullable` nếu API/version hỗ trợ và test cần cả hai.
- **E:** Matcher chỉ nằm trong stubbing/verification, input SUT phải là dữ liệu thật.
- **F:** `record(eq("ORDER_CREATED"), captor.capture(), eq(2))`.
- **G:** `argThat((String sku) -> sku != null && sku.startsWith("SKU-"))` kết hợp `eq("vi-VN")`.
- **H:** Xem invocation được Mockito báo, đảm bảo tất cả đối số của invocation đó dùng matcher hoặc tất cả dùng literal.

## 15. Checklist trước khi sửa InvalidUseOfMatchersException

- [ ] Tôi đã tìm đúng invocation Mockito gây lỗi, không chỉ nhìn dòng stack trace cuối.
- [ ] Tôi đã đếm số đối số trực tiếp của method.
- [ ] Nếu có ít nhất một matcher, mọi đối số còn lại của invocation cũng là matcher.
- [ ] Nếu không cần matcher, tôi dùng toàn bộ literal cho đơn giản.
- [ ] Tôi không lưu `any()`/`eq()` vào biến rồi dùng như dữ liệu test.
- [ ] Tôi không gọi matcher trong assertion JUnit hoặc khi truyền input vào SUT.
- [ ] Tôi kiểm tra nested call và phép nối chuỗi không vô tình gọi matcher ngoài invocation.
- [ ] Tôi dùng `anyInt`/`intThat` và matcher primitive tương ứng cho kiểu primitive.
- [ ] Tôi hiểu `anyString()`/`any(Class)` không khớp null; dùng `isNull()`/`nullable(...)` khi cần.
- [ ] Tôi dùng `eq(...)` để giữ chặt các giá trị thuộc contract.
- [ ] Tôi nhớ `ArgumentCaptor.capture()` cũng là matcher.
- [ ] Tôi kiểm tra static import đến từ đúng package Mockito.
- [ ] Tôi không thay mọi thứ bằng `any()` để làm test xanh.
- [ ] Tôi giữ assertion về output/exception và verify side effect có ý nghĩa.
- [ ] Tôi không dùng `lenient()` để xử lý lỗi matcher không hợp lệ.

**Kết luận:** `InvalidUseOfMatchersException` thường xuất hiện khi matcher được dùng sai ngữ cảnh hoặc trộn với literal trong cùng một invocation. Hãy nhớ quy tắc **all-or-none cho từng lời gọi mock**: dùng toàn literal, hoặc dùng matcher cho mọi đối số. Đặt matcher trực tiếp trong stubbing/verification, chọn đúng kiểu cho primitive và null, dùng `ArgumentCaptor` như matcher khi capture, rồi kiểm tra dữ liệu bằng JUnit. Sửa đúng nguyên nhân giúp test thể hiện contract rõ ràng, phát hiện truyền sai đối số và tránh trở nên giòn khi refactor.

