# equals, hashCode, toString và các giới hạn cần biết

Trong unit test Java, Mockito thường cần quyết định một đối số thực tế có khớp với đối số mà test mong đợi hay không. Khi viết `when(repository.find(expected))` hoặc `verify(publisher).publish(expected)`, việc so khớp đối tượng thường dựa trên `equals()`. Vì vậy, một lớp có `equals()` hoặc `hashCode()` được cài đặt không đúng có thể khiến stub không khớp, verification thất bại hoặc collection hoạt động khó hiểu.

`toString()` lại có vai trò khác: nó giúp con người đọc log và thông báo lỗi. Đây không phải một định dạng dữ liệu ổn định để test phân tích hoặc dùng làm hợp đồng giao tiếp. Bên cạnh đó, Mockito xử lý riêng một số phương thức của `Object`; không nên coi `equals()`, `hashCode()` và `toString()` như những method nghiệp vụ bình thường để stub hoặc verify.

Bài học thuộc chương **Đặc điểm kiểu Java** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Ta sẽ xem hợp đồng của ba phương thức, cách Mockito đối sánh đối tượng, khi nào dùng `eq`, `same`, `argThat` hoặc `ArgumentCaptor`, và cách thiết kế test double để kiểm tra đúng dữ liệu nghiệp vụ mà không phụ thuộc vào chi tiết dễ đổi khi refactor.

## 1. Hợp đồng của equals()

`equals(Object)` xác định khi nào hai đối tượng được coi là bằng nhau về mặt giá trị. Cài đặt `equals()` phải tuân theo các tính chất sau:

| Tính chất | Ý nghĩa |
| --- | --- |
| **Phản xạ (reflexive)** | Với mọi đối tượng khác null `x.equals(x)` phải là `true`. |
| **Đối xứng (symmetric)** | Nếu `x.equals(y)` là `true` thì `y.equals(x)` cũng phải là `true`. |
| **Bắc cầu (transitive)** | Nếu `x.equals(y)` và `y.equals(z)` đều là `true` thì `x.equals(z)` cũng phải là `true`. |
| **Nhất quán (consistent)** | Khi thông tin dùng để so sánh không thay đổi, gọi `equals()` nhiều lần phải cho cùng kết quả. |
| **So sánh với null** | Với đối tượng khác null, `x.equals(null)` phải là `false`. |

Một ví dụ giá trị đơn giản:

```java
import java.util.Objects;

final class CustomerId {
    private final String value;

    CustomerId(String value) {
        this.value = Objects.requireNonNull(value);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (other == null || getClass() != other.getClass()) {
            return false;
        }
        CustomerId that = (CustomerId) other;
        return value.equals(that.value);
    }

    @Override
    public int hashCode() {
        return Objects.hash(value);
    }
}
```

Hai đối tượng `new CustomerId("C-42")` riêng biệt được coi là bằng nhau vì chúng đại diện cùng một giá trị định danh:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotSame;

CustomerId first = new CustomerId("C-42");
CustomerId second = new CustomerId("C-42");

assertNotSame(first, second); // Hai tham chiếu khác nhau.
assertEquals(first, second);  // Nhưng bằng nhau theo giá trị.
```

`assertEquals` của JUnit kiểm tra sự bằng nhau theo hợp đồng `equals()` của kiểu dữ liệu. `assertSame`/`assertNotSame` kiểm tra identity — hai biến có trỏ tới đúng cùng một instance hay không. Hai khái niệm này không nên bị đánh đồng.

### Value object và entity có thể định nghĩa equality khác nhau

- **Value object** thường bằng nhau khi các thành phần giá trị của chúng bằng nhau. Ví dụ `Money(1000, "VND")` có thể bằng một instance `Money` khác chứa cùng số tiền và loại tiền.
- **Entity** có thể dùng định danh ổn định để xác định cùng một thực thể, ngay cả khi trạng thái khác nhau. Ví dụ hai bản ghi khách hàng có cùng customer ID có thể là cùng entity dù tên đã thay đổi.

Không nên tự động đưa mọi field vào `equals()`. Hãy chọn những thành phần phản ánh đúng ý nghĩa bằng nhau của kiểu dữ liệu. Nếu một entity dùng tất cả field mutable để so sánh, hai instance đại diện cùng một entity có thể đột nhiên không còn bằng nhau sau khi cập nhật tên hoặc địa chỉ.

## 2. Hợp đồng của hashCode()

`hashCode()` cung cấp một giá trị số nguyên để cấu trúc hash-based như `HashMap` và `HashSet` phân nhóm đối tượng. Hợp đồng quan trọng nhất:

1. Nếu `x.equals(y)` là `true`, thì `x.hashCode() == y.hashCode()` **bắt buộc** phải là `true`.
2. Nếu `x.equals(y)` là `false`, hai đối tượng **được phép** có cùng hash code. Va chạm (`collision`) là điều bình thường.
3. Khi thông tin dùng trong `equals()` không thay đổi, `hashCode()` phải nhất quán giữa các lần gọi.
4. Java không yêu cầu hash code phải duy nhất, không yêu cầu giá trị cụ thể, và không bảo đảm giá trị đó ổn định giữa các lần chạy chương trình.

Vì thế, cách triển khai thông dụng là dùng **cùng tập field** cho `equals()` và `hashCode()`:

```java
@Override
public boolean equals(Object other) {
    if (this == other) return true;
    if (!(other instanceof CustomerId that)) return false;
    return value.equals(that.value);
}

@Override
public int hashCode() {
    return Objects.hash(value);
}
```

Ví dụ trên dùng pattern matching cho `instanceof` của Java 16 trở lên. Nếu dự án dùng Java cũ hơn, có thể dùng cách kiểm tra kiểu và ép kiểu như ví dụ `CustomerId` ở mục 1. Với lớp `final`, kiểm tra `instanceof CustomerId` cũng không gặp vấn đề kế thừa.

### Vì sao phải nhất quán giữa equals và hashCode?

Nếu hai đối tượng bằng nhau nhưng hash code khác nhau, chúng có thể rơi vào các bucket khác nhau trong `HashMap`. Khi đó một key được thêm vào có thể không được tìm thấy bằng một key khác vốn bằng nhau:

```java
Map<CustomerId, String> customers = new HashMap<>();
customers.put(new CustomerId("C-42"), "Lan");

String name = customers.get(new CustomerId("C-42"));
assertEquals("Lan", name);
```

Để ví dụ chạy, thêm import `java.util.HashMap`, `java.util.Map` và assertion JUnit tương ứng. Kết quả đúng dựa trên hợp đồng `equals/hashCode` của `CustomerId`.

**Không viết test yêu cầu một hash code cụ thể** như `assertEquals(12345, id.hashCode())` trừ khi chính thuật toán hash là một hợp đồng đặc biệt cần kiểm tra. Thông thường chỉ cần xác minh tính nhất quán của cặp đối tượng bằng nhau.

## 3. Cẩn thận với đối tượng mutable làm key

Một đối tượng được dùng làm key trong `HashMap` hoặc phần tử trong `HashSet` không nên thay đổi những field tham gia `equals()`/`hashCode()` trong thời gian nó nằm trong collection.

Ví dụ:

```java
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

final class MutableAccountKey {
    private String accountId;

    MutableAccountKey(String accountId) {
        this.accountId = accountId;
    }

    void setAccountId(String accountId) {
        this.accountId = accountId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof MutableAccountKey that)) return false;
        return Objects.equals(accountId, that.accountId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(accountId);
    }
}

Set<MutableAccountKey> keys = new HashSet<>();
MutableAccountKey key = new MutableAccountKey("A-1");
keys.add(key);

key.setAccountId("A-2"); // Thay đổi field tham gia hashCode sau khi add.

// Không còn bảo đảm tìm được phần tử qua bucket đã được chọn lúc add.
```

Khi thêm key, `HashSet` xác định bucket dựa trên hash code hiện tại. Sau khi `accountId` đổi, hash code mới có thể khác; collection không tự di chuyển phần tử sang bucket mới. Điều này có thể khiến `contains(key)` hoặc `remove(key)` không hoạt động như mong đợi.

**Cách phòng tránh:** dùng key bất biến (immutable), ví dụ `record CustomerId(String value)` hoặc lớp có field `final`; nếu phải cập nhật định danh, hãy tạo key mới và cập nhật collection theo quy tắc rõ ràng.

## 4. Hợp đồng của toString()

`toString()` cung cấp biểu diễn dạng chuỗi dành cho người đọc, thường phục vụ log, debug và thông báo lỗi:

```java
record PaymentReference(String orderId, String provider) {}

PaymentReference reference = new PaymentReference("O-42", "BANK");
System.out.println(reference);
```

Một record sinh `toString()` tự động, thường thể hiện tên kiểu và giá trị các thành phần. Nhưng không nên suy ra rằng mọi lớp Java có `toString()` đều phải trả về cùng định dạng.

Các nguyên tắc cần nhớ:

- `toString()` không phải định dạng serialization. Đừng dùng nó để lưu dữ liệu cần parse lại hoặc làm giao thức giữa hai hệ thống.
- Không có hợp đồng rằng chuỗi phải giống nhau giữa các phiên bản, refactor, compiler hoặc thư viện sinh code.
- Không nên kiểm tra chính xác toàn bộ chuỗi `toString()` trong unit test nghiệp vụ, trừ khi chính chuỗi đó là đầu ra công khai cần bảo vệ (ví dụ formatter tạo câu lệnh hoặc báo cáo).
- Không đưa password, access token, thông tin thanh toán nhạy cảm hoặc dữ liệu cá nhân không cần thiết vào `toString()`; log có thể được lưu và chia sẻ rộng hơn dự kiến.
- Với object graph có quan hệ vòng hoặc collection lồng sâu, `toString()` được sinh tự động có thể tạo chuỗi rất dài, tốn tài nguyên hoặc gây đệ quy nếu implementation không xử lý vòng tham chiếu.

Nếu cần một định dạng văn bản ổn định, hãy tạo API chuyên biệt như `toAuditLine()`, DTO serialization hoặc formatter có hợp đồng rõ, rồi kiểm thử định dạng đó một cách có chủ đích.

## 5. Mockito đối sánh đối tượng bằng equals()

Khi stub hoặc verify một method nhận object, Mockito thường đối sánh đối số bằng `equals()`. Ví dụ:

```java
interface CustomerRepository {
    Optional<Customer> find(CustomerId id);
    void save(Customer customer);
}

CustomerRepository repository = mock(CustomerRepository.class);

CustomerId expectedId = new CustomerId("C-42");
when(repository.find(expectedId)).thenReturn(Optional.of(customer));

// Một instance CustomerId khác nhưng bằng nhau theo equals() vẫn khớp.
Optional<Customer> result =
    repository.find(new CustomerId("C-42"));
```

Giả sử `Customer` và biến `customer` đã được khai báo trong fixture. Lời gọi thứ hai khớp stub vì hai `CustomerId` bằng nhau theo giá trị, không phải vì cùng một tham chiếu.

Tương tự, verification:

```java
verify(repository).save(expectedCustomer);
```

thường chấp nhận đối số thực tế khác instance nếu `expectedCustomer.equals(actualCustomer)` trả `true`. Do đó, chất lượng `equals()` của DTO/domain object ảnh hưởng trực tiếp đến stubbing và verification.

### Ví dụ hoàn chỉnh: stub theo value object

```java
import java.util.Optional;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

record CustomerId(String value) {}
record Customer(String id, String name) {}

interface CustomerRepository {
    Optional<Customer> find(CustomerId id);
}

class CustomerLookupService {
    private final CustomerRepository repository;

    CustomerLookupService(CustomerRepository repository) {
        this.repository = repository;
    }

    Optional<Customer> find(String rawId) {
        return repository.find(new CustomerId(rawId));
    }
}

class CustomerLookupServiceTest {
    @Test
    void matchesEquivalentCustomerIdValue() {
        CustomerRepository repository = mock(CustomerRepository.class);
        Customer expected = new Customer("C-42", "Lan");

        when(repository.find(eq(new CustomerId("C-42"))))
            .thenReturn(Optional.of(expected));

        CustomerLookupService service =
            new CustomerLookupService(repository);

        assertEquals(Optional.of(expected), service.find("C-42"));
    }
}
```

`record` tự sinh `equals()` và `hashCode()` dựa trên các thành phần record. Vì vậy, `new CustomerId("C-42")` trong SUT bằng `new CustomerId("C-42")` trong stub. Test chứng minh service xây đúng ID và nhận được kết quả phù hợp.

## 6. Phân biệt equals-based matching với same()

Đôi khi yêu cầu không phải “đối tượng có cùng giá trị”, mà là “phải truyền **đúng instance này**”. Mockito có matcher `same(expected)` cho identity matching:

```java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.same;
import static org.mockito.Mockito.verify;

verify(repository).save(eq(expectedCustomer));   // Bằng nhau theo equals().
verify(repository).save(same(expectedCustomer)); // Cùng một instance.
```

Hai dòng trên là **hai lựa chọn thay thế** trong các test riêng biệt; nếu method chỉ được gọi một lần thì không nên kỳ vọng cả hai verification đều tiêu thụ cùng một lời gọi theo cách thông thường.

| Matcher | Điều kiện | Dùng khi |
| --- | --- | --- |
| `eq(expected)` | Đối số bằng `expected` theo equality | Hợp đồng quan tâm dữ liệu/giá trị |
| `same(expected)` | Đối số chính là cùng instance | Hợp đồng thật sự quan tâm object identity |
| `argThat(predicate)` | Đối số thỏa điều kiện tùy chỉnh | Chỉ một số field/điều kiện nghiệp vụ quan trọng |
| `any(Type.class)` | Đối số thuộc kiểu và khác null theo matcher hiện đại | Nội dung không thuộc kịch bản cần kiểm tra |
| `ArgumentCaptor<T>` | Thu đối số thực tế sau invocation để assert | Cần kiểm tra nhiều field với thông báo lỗi rõ |

Không nên dùng `same` chỉ vì lớp chưa cài `equals()`. Nếu dữ liệu có ý nghĩa theo giá trị, hãy cài đặt equality đúng hoặc dùng matcher mô tả hợp đồng. Nếu dùng `same`, test sẽ thất bại khi SUT tạo một instance mới có cùng nội dung — dù điều đó có thể hoàn toàn hợp lệ.

## 7. Khi một lời gọi dùng matcher, mọi tham số phải là matcher

Giả sử repository có method hai tham số:

```java
interface PaymentRepository {
    PaymentResult find(String region, PaymentCommand command);
}
```

Nếu dùng `eq` cho đối tượng, hãy dùng matcher cho cả tham số còn lại:

```java
when(repository.find(
    eq("VN"),
    eq(expectedCommand)
)).thenReturn(result);
```

Không trộn literal với matcher trong cùng invocation:

```java
// Sai: tham số thứ nhất là literal, tham số thứ hai là matcher.
// when(repository.find("VN", eq(expectedCommand))).thenReturn(result);
```

Nếu muốn dùng giá trị trực tiếp cho cả hai tham số, không cần matcher:

```java
when(repository.find("VN", expectedCommand)).thenReturn(result);
```

Trong cả hai trường hợp hợp lệ, object matching dựa trên equality của đối số. `eq` làm rõ ý định matcher và cho phép kết hợp với `any`, `argThat`, `same` ở các tham số khác.

## 8. Khi nào dùng ArgumentCaptor thay vì equals?

Nếu một object có nhiều trường nhưng chỉ vài trường là hợp đồng nghiệp vụ của test, so sánh toàn bộ object có thể quá chặt. Dùng `ArgumentCaptor` để lấy object thực tế rồi assert từng trường:

```java
record PaymentCommand(
    String orderId,
    long amountInCents,
    String currency,
    String correlationId
) {}

interface PaymentPort {
    void submit(PaymentCommand command);
}

final class PaymentService {
    private final PaymentPort port;

    PaymentService(PaymentPort port) {
        this.port = port;
    }

    void pay(String orderId, long amountInCents) {
        port.submit(new PaymentCommand(
            orderId, amountInCents, "VND", java.util.UUID.randomUUID().toString()
        ));
    }
}
```

Test chỉ bảo vệ ba trường nghiệp vụ:

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class PaymentServiceTest {
    @Test
    void submitsRequiredPaymentFields() {
        PaymentPort port = mock(PaymentPort.class);
        PaymentService service = new PaymentService(port);

        service.pay("O-42", 200_000L);

        ArgumentCaptor<PaymentCommand> captor =
            ArgumentCaptor.forClass(PaymentCommand.class);
        verify(port).submit(captor.capture());

        PaymentCommand actual = captor.getValue();
        assertEquals("O-42", actual.orderId());
        assertEquals(200_000L, actual.amountInCents());
        assertEquals("VND", actual.currency());
    }
}
```

Không assert `correlationId` bằng một chuỗi cố định vì ID được tạo ngẫu nhiên và không thuộc điều kiện đang kiểm tra. Nếu hợp đồng yêu cầu correlation ID phải có mặt, hãy assert riêng `assertNotNull`/`assertFalse(isBlank())` thay vì bỏ qua hoàn toàn.

### So sánh lựa chọn

| Cách kiểm tra | Điểm mạnh | Hạn chế |
| --- | --- | --- |
| `verify(port).submit(expected)` | Ngắn, tốt khi equality của object phản ánh đúng toàn bộ hợp đồng | Kiểm tra tất cả trường mà `equals()` bao gồm |
| `verify(port).submit(eq(expected))` | Rõ khi kết hợp với matcher khác | Vẫn dựa trên `equals()` toàn bộ |
| `verify(port).submit(argThat(...))` | Chỉ kiểm tra các field đã chọn trong predicate | Predicate dài có thể khó đọc, thông báo mismatch ít cụ thể |
| `ArgumentCaptor` + assertion từng trường | Dễ xác định trường nào sai, bỏ qua metadata ngoài phạm vi | Nhiều dòng hơn; captor thu tham chiếu, không tự tạo snapshot |

**Nguyên tắc:** không phải lúc nào captor cũng tốt hơn `equals`. Nếu kiểu là value object nhỏ, bất biến và mọi field đều quan trọng, `eq(expected)` rất rõ. Nếu DTO có metadata biến thiên hoặc test cần nhiều assertion chi tiết, captor có thể phù hợp hơn.

## 9. Đối tượng mutable và equality-based stubbing

Nếu dùng một object mutable làm đối số stub, sau đó thay đổi các field tham gia `equals()`, việc đối sánh có thể không còn như lúc khai báo:

```java
final class MutableCommand {
    private String orderId;

    MutableCommand(String orderId) {
        this.orderId = orderId;
    }

    String orderId() {
        return orderId;
    }

    void setOrderId(String orderId) {
        this.orderId = orderId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof MutableCommand that)) return false;
        return Objects.equals(orderId, that.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId);
    }
}
```

Một test tạo `expected` với `"O-1"`, stub bằng object đó, rồi đổi `expected.orderId` thành `"O-2"` có thể khiến điều kiện equality khác với ý định ban đầu. Tương tự, captor thường giữ **tham chiếu** tới đối tượng đã truyền, không tự chụp bản sao trạng thái tại thời điểm invocation.

Giải pháp:

1. Ưu tiên DTO/value object bất biến, ví dụ `record` hoặc field `final`.
2. Không sửa đối tượng kỳ vọng sau khi dùng nó làm đối số stub hoặc key trong hash collection.
3. Nếu cần xác minh trạng thái đúng tại thời điểm gọi, dùng `doAnswer` để sao chép các field cần thiết ngay khi mock nhận lời gọi.
4. Nếu chỉ cần một số điều kiện, dùng `argThat` với predicate thuần túy; đừng để matcher thay đổi object hoặc trạng thái test.

## 10. BigDecimal, array và những equality không hiển nhiên

Không phải mọi kiểu Java đều có cách equality mà người viết test trực giác mong đợi.

### BigDecimal: equals khác compareTo

`BigDecimal.equals` xét cả giá trị và scale:

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("10.0");
BigDecimal b = new BigDecimal("10.00");

assertFalse(a.equals(b));
assertEquals(0, a.compareTo(b));
```

Hai số có giá trị số học bằng nhau nhưng `equals` trả `false` do scale khác. Nếu hợp đồng nghiệp vụ chỉ quan tâm giá trị tiền, cần quyết định chuẩn hóa scale hoặc dùng matcher so sánh bằng `compareTo(...) == 0`:

```java
when(pricePort.quote(argThat(amount ->
    amount != null && amount.compareTo(new BigDecimal("10.00")) == 0
))).thenReturn(new BigDecimal("9.00"));
```

Ví dụ trên giả định `pricePort.quote(BigDecimal)` và kiểu trả về `BigDecimal`. Nếu scale là một phần của hợp đồng (ví dụ định dạng kế toán), dùng `equals` có thể chính xác hơn. Hãy chọn theo ngữ nghĩa domain, không chọn theo thói quen.

### Array: không dùng equals của array để so nội dung

Trong Java, `equals()` kế thừa từ `Object` của array không so sánh phần tử như `Arrays.equals(...)`:

```java
int[] first = {1, 2, 3};
int[] second = {1, 2, 3};

assertNotEquals(first, second);
assertTrue(java.util.Arrays.equals(first, second));
```

Nếu một dependency nhận array và test cần kiểm tra nội dung, có thể dùng `argThat(values -> Arrays.equals(values, expected))` hoặc captor rồi assertion bằng `assertArrayEquals` của JUnit. Không dựa vào equality mặc định của array để khớp nội dung.

## 11. Mockito xử lý equals, hashCode và toString của mock như thế nào?

Ba phương thức này thuộc `Object` và có vai trò đặc biệt với chính Mockito:

- **`equals()` và `hashCode()`:** Mockito không coi chúng như các method nghiệp vụ thông thường để stub/verify. Framework cần các quy tắc identity/nội bộ để quản lý mock và tương tác. Không viết `when(mock.equals(...))` hoặc `verify(mock).hashCode()` để kiểm tra logic ứng dụng.
- **`toString()`:** mock thường có biểu diễn mô tả kiểu mock/đối tượng để hỗ trợ log và thông báo lỗi. Chi tiết chuỗi không phải hợp đồng ổn định; đừng assert chính xác nội dung `toString()` của mock.
- **Phương thức domain:** `equals/hashCode/toString` của **đối tượng thật được truyền vào mock** vẫn có thể ảnh hưởng tới argument matching, collection và diagnostics như bình thường.

Phân biệt hai trường hợp:

```java
CustomerId expected = new CustomerId("C-42");
when(repository.find(eq(expected))).thenReturn(Optional.empty());
```

Ở đây Mockito so sánh `CustomerId` thực tế theo equality của kiểu `CustomerId`.

Ngược lại:

```java
PaymentRepository repository = mock(PaymentRepository.class);
```

`repository` là mock. Không nên viết test nghiệp vụ dựa trên việc stub/verify `repository.equals(...)` hoặc giá trị chuỗi chính xác mà `repository.toString()` tạo ra.

Nếu hai mock cần được phân biệt, hãy dùng tham chiếu cụ thể, tên biến hoặc cấu hình tên mock để diagnostics — không dùng `toString()` làm ID nghiệp vụ.

## 12. Cài đặt equality theo kế thừa và các công cụ sinh code

### Equality giữa lớp cha và lớp con

Một lớp cha so sánh bằng `instanceof` có thể tạo bất đối xứng nếu lớp con mở rộng equality bằng field mới. Ví dụ:

- `base.equals(child)` trả `true` vì chỉ xét field của base.
- `child.equals(base)` trả `false` vì child còn xét field riêng.

Điều này vi phạm tính đối xứng. Đối với value object, các cách an toàn thường là:

1. Dùng lớp `final` nếu kiểu giá trị không cần kế thừa.
2. Dùng `record` cho value object đơn giản và bất biến.
3. Nếu thật sự cần equality trong hierarchy, thiết kế rõ chính sách kiểu (ví dụ `getClass()`, hoặc chiến lược equality xuyên hierarchy đã được xác định) và kiểm thử các tính chất.

### Lombok và code sinh tự động

Annotation như `@EqualsAndHashCode` hoặc `@Data` có thể sinh `equals/hashCode/toString`. Điều đó tiện, nhưng phải kiểm tra field nào được đưa vào:

- Field mutable, cache hoặc metadata có nên tham gia equality không?
- Quan hệ ORM/lazy collection có làm `equals` truy cập database hoặc gây đệ quy không?
- Có field nhạy cảm nào vô tình bị đưa vào `toString` không?
- Nếu hai entity có cùng ID nhưng khác trạng thái, equality theo toàn bộ field có đúng với domain không?

Đừng mặc định “generated code luôn đúng nghiệp vụ”. Code sinh chỉ tuân theo cấu hình; thiết kế equality vẫn là quyết định của mô hình domain.

## 13. Kiểm thử hợp đồng equals/hashCode mà không khóa implementation

Với value object, có thể kiểm tra các quan hệ cơ bản bằng JUnit:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;

class CustomerIdEqualityTest {
    @Test
    void equalIdsHaveEqualHashCodes() {
        CustomerId first = new CustomerId("C-42");
        CustomerId second = new CustomerId("C-42");
        CustomerId other = new CustomerId("C-99");

        assertEquals(first, first); // Reflexive.
        assertEquals(first, second); // Equal by value.
        assertEquals(second, first); // Symmetric in this pair.
        assertEquals(first.hashCode(), second.hashCode());
        assertNotEquals(first, other);
    }
}
```

Một test đầy đủ hơn có thể kiểm tra bắc cầu, nhất quán và so sánh null. Không cần assert **một con số hash cụ thể**; chỉ kiểm tra ràng buộc hash code khi hai đối tượng bằng nhau.

Với kiểu phức tạp hoặc equality quan trọng trong nhiều module, có thể dùng một thư viện chuyên kiểm tra hợp đồng equality (ví dụ EqualsVerifier) nếu dự án đã chấp nhận dependency đó. Không cần thêm thư viện chỉ cho một lớp giá trị rất đơn giản; JUnit test trực tiếp thường đủ.

## 14. Lỗi thường gặp khi dùng Mockito với object equality

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Stub không khớp dù hai DTO “trông giống nhau” | DTO chưa override `equals` hoặc field equality khác nhau | Kiểm tra equality domain; dùng record/value object hoặc `argThat` theo hợp đồng |
| `verify(mock).save(expected)` thất bại | Đối số thực tế không bằng expected theo `equals` | Dùng captor để xem dữ liệu thực, assert từng field |
| Hai key bằng nhau không tìm được trong `HashMap` | `equals` và `hashCode` không nhất quán hoặc key bị mutate | Dùng key bất biến và cùng field cho hai phương thức |
| Test fail khi đổi correlation ID/time | Assertion so sánh toàn bộ DTO chứa metadata biến thiên | Captor và assert tập trường nghiệp vụ |
| `BigDecimal("1.0")` không khớp `BigDecimal("1.00")` | `BigDecimal.equals` xét scale | Chuẩn hóa scale hoặc so sánh bằng `compareTo` nếu domain cho phép |
| Array cùng nội dung nhưng matcher không khớp | `Object.equals` của array so sánh identity | Dùng `Arrays.equals` hoặc `assertArrayEquals` |
| Dùng `same(expected)` khiến test fail dù dữ liệu giống | Matcher yêu cầu cùng instance | Dùng `eq(expected)` nếu equality theo giá trị là hợp đồng |
| Assertion trên `toString()` hỏng sau refactor | Test phụ thuộc format debug không ổn định | Assert field hoặc kết quả có hợp đồng rõ |
| Log hoặc test report lộ dữ liệu nhạy cảm | `toString` đưa toàn bộ field vào chuỗi | Che/loại dữ liệu nhạy cảm khỏi biểu diễn |
| Cố stub `mock.equals(...)` hoặc verify `hashCode()` | Mockito xử lý riêng Object methods | Kiểm tra equality trên object domain thật, không phải mock |

## 15. Quy trình chọn cách so khớp trong test

1. **Xác định đối tượng đang được so sánh:** đó là mock, domain object, DTO hay value object?
2. **Làm rõ equality của kiểu:** hai instance khác nhau nhưng cùng dữ liệu có nên được coi là bằng nhau không?
3. **Kiểm tra `equals/hashCode`:** nếu object được dùng làm đối số hoặc key, hai phương thức phải nhất quán và field equality phải phù hợp domain.
4. **Chọn matcher:** `eq` cho giá trị, `same` cho identity, `argThat` cho predicate, `any` khi nội dung không liên quan.
5. **Chọn captor khi cần quan sát:** xác minh lời gọi, capture đối số rồi assert những field cần thiết.
6. **Giữ object ổn định:** tránh sửa expected object sau stubbing; ưu tiên immutable DTO/value object.
7. **Không dùng `toString` như giao thức:** chỉ assert chuỗi nếu định dạng văn bản là đầu ra công khai đang được kiểm tra.
8. **Tránh over-verification:** không verify `equals/hashCode/toString` của mock hoặc mọi chi tiết không thuộc hợp đồng.

### Câu hỏi tự kiểm tra

**Câu 1.** Nếu `a.equals(b)` là `true` nhưng `a.hashCode()` khác `b.hashCode()`, điều gì có thể xảy ra?

**Trả lời:** `HashMap`/`HashSet` có thể đặt hai đối tượng vào bucket khác nhau và không tìm thấy key bằng một instance tương đương. Đây là vi phạm hợp đồng `equals/hashCode`.

**Câu 2.** `verify(repository).save(expected)` có yêu cầu đối số phải là cùng instance `expected` không?

**Trả lời:** Không. Mockito thường đối sánh theo `equals`. Nếu hợp đồng yêu cầu đúng cùng tham chiếu, dùng `same(expected)`.

**Câu 3.** Khi nào nên dùng `ArgumentCaptor` thay vì `eq(expected)`?

**Trả lời:** Khi object có nhiều field nhưng test chỉ cần bảo vệ một số trường nghiệp vụ, hoặc cần assertion riêng để thông báo chính xác field sai.

**Câu 4.** Hai `BigDecimal` có cùng giá trị số học nhưng scale khác nhau có chắc `equals` trả true không?

**Trả lời:** Không. `equals` xét scale; `compareTo` trả 0 khi giá trị số học bằng nhau.

**Câu 5.** Có nên assert chính xác chuỗi `mock.toString()` trong unit test không?

**Trả lời:** Không nên. Đó là thông tin chẩn đoán do Mockito cung cấp, không phải hợp đồng nghiệp vụ ổn định.

**Câu 6.** Captor có tự lưu bản sao object tại thời điểm mock được gọi không?

**Trả lời:** Không. Nó thường giữ tham chiếu tới đối tượng. Nếu object mutable bị sửa sau invocation, giá trị đọc từ captor có thể phản ánh trạng thái mới. Dùng DTO bất biến hoặc chụp các field bằng `doAnswer` nếu cần snapshot.

**Ghi nhớ:** `equals()` quyết định hai đối tượng có bằng nhau theo giá trị hay không; `hashCode()` phải nhất quán với equality để collection hoạt động đúng; `toString()` chủ yếu phục vụ người đọc và diagnostics. Mockito thường dùng equality để so khớp đối số, vì vậy hãy chọn `eq`, `same`, `argThat` hoặc `ArgumentCaptor` theo hợp đồng thực sự cần kiểm tra. Dùng value object bất biến, không assert hash code/toString tùy tiện và chỉ kiểm tra những trường nghiệp vụ cần thiết để unit test Java rõ ràng, đáng tin cậy và bền vững khi refactor.
