# Vòng đời test instance và ảnh hưởng của PER_METHOD, PER_CLASS

JUnit Jupiter quản lý vòng đời của đối tượng test (test instance) để xác định khi nào một class được khởi tạo, khi nào callback setup/teardown chạy và trạng thái trong các field được chia sẻ ra sao. Hai chế độ chính là `PER_METHOD` và `PER_CLASS`. Chọn sai chế độ có thể khiến test phụ thuộc thứ tự, giữ dữ liệu từ lần chạy trước hoặc phát sinh lỗi khi chạy song song.

Trong vận hành test suite, hiểu rõ vòng đời instance giúp nhóm quyết định nơi đặt trạng thái, cách chuẩn bị fixture, cách giải phóng tài nguyên và cách cấu hình CI. `PER_METHOD` ưu tiên cô lập instance giữa các test method; `PER_CLASS` giảm số lần tạo instance và cho phép dùng callback cấp class không static, nhưng yêu cầu quản lý trạng thái chia sẻ cẩn thận hơn.

## 1. Test instance là gì?

Test instance là đối tượng được JUnit tạo từ class chứa các phương thức kiểm thử. Ví dụ:

```java
import org.junit.jupiter.api.Test;

class PaymentServiceTest {
    private PaymentService service;

    @Test
    void createsPayment() {
        // test body
    }
}
```

Khi chạy class `PaymentServiceTest`, JUnit tạo một hoặc nhiều đối tượng `PaymentServiceTest` theo chế độ lifecycle đã chọn. Các field không static thuộc về từng đối tượng đó. Vì vậy, số lượng instance và thời điểm tạo instance quyết định test method có thể nhìn thấy thay đổi field do method khác tạo ra hay không.

Test instance không đồng nghĩa với toàn bộ môi trường test. Database, static field, singleton, system property, biến môi trường, file, queue, browser profile hoặc dịch vụ bên ngoài có thể được nhiều instance cùng truy cập. Chọn `PER_METHOD` không tự động cô lập các tài nguyên nằm ngoài object.

## 2. `PER_METHOD`: một instance cho mỗi test method

`PER_METHOD` là chế độ mặc định của JUnit Jupiter nếu dự án không cấu hình giá trị mặc định khác. JUnit tạo một instance mới cho mỗi test method. Thay đổi trên field instance trong một method vì thế không tự động truyền sang instance của method khác.

Khai báo tường minh:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_METHOD)
class ShoppingCartTest {
    private int itemCount;

    @Test
    void startsWithNoItems() {
        itemCount = 0;
        // assertions
    }

    @Test
    void addingItemIncreasesCount() {
        itemCount = 1;
        // assertions
    }
}
```

Trong ví dụ, hai method làm việc trên hai instance khác nhau. Field `itemCount` không được giữ lại từ method thứ nhất sang method thứ hai.

### 2.1. Trình tự lifecycle điển hình

Với `PER_METHOD`, các callback cấp class chạy một lần cho class; JUnit tạo instance cho từng test method trước khi chạy callback cấp method và test body.

```text
@BeforeAll (static)
       |
       +-------------------------------+
       |                               |
       v                               v
  Tạo instance A                  Tạo instance B
       |                               |
  @BeforeEach                     @BeforeEach
       |                               |
  @Test method A                  @Test method B
       |                               |
  @AfterEach                      @AfterEach
       |                               |
  Hết vòng đời A                  Hết vòng đời B
       |                               |
       +---------------+---------------+
                       |
                 @AfterAll (static)
```

Sơ đồ mô tả các callback chính, không biểu thị thứ tự giữa các test method. JUnit có thứ tự mặc định xác định nhưng cố ý không dễ suy đoán; không nên dựa vào thứ tự đó để chia sẻ trạng thái. Nếu thứ tự là một phần của mục tiêu test, hãy khai báo rõ bằng `@TestMethodOrder`.

### 2.2. Ưu điểm

- Field instance có trạng thái mới cho mỗi test method.
- Giảm nguy cơ một test làm thay đổi field và ảnh hưởng test khác.
- Dễ đọc vì mỗi test thường tự chuẩn bị dữ liệu instance của mình.
- Phù hợp với test cần trạng thái độc lập hoặc có thể chạy theo thứ tự bất kỳ.
- Giảm nhu cầu reset field giữa các test method.

### 2.3. Chi phí và giới hạn

- Constructor và setup cấp instance được thực hiện nhiều lần hơn.
- Không thể dùng trực tiếp field instance trong `@BeforeAll` hoặc `@AfterAll` vì callback cấp class phải static ở chế độ này.
- Tạo tài nguyên nặng trong constructor có thể làm suite chậm và khiến cleanup phức tạp.
- Không bảo vệ static field hoặc tài nguyên bên ngoài khỏi việc chia sẻ.

Không nên dùng constructor để khởi động container, tạo database hoặc gọi dịch vụ từ xa nếu fixture framework có thể quản lý những tài nguyên đó rõ ràng hơn. Constructor nên khởi tạo trạng thái object đơn giản; tài nguyên có vòng đời cần được cấp phát và thu hồi qua lifecycle callback, extension hoặc resource manager.

## 3. `PER_CLASS`: một instance cho cả test class

Với `PER_CLASS`, JUnit tạo một instance cho test class và dùng lại instance đó cho các test method trong class. Field instance vì thế có thể giữ lại thay đổi từ method đã chạy trước.

Khai báo:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class ShoppingCartTest {
    private int itemCount;

    @Test
    void addingItemIncreasesCount() {
        itemCount++;
        // itemCount có thể giữ giá trị sau method này
    }

    @Test
    void anotherTestUsesSameInstance() {
        // Cùng field itemCount của instance được dùng bởi method trước
    }
}
```

Không nên viết test theo giả định rằng `anotherTestUsesSameInstance` chắc chắn chạy sau `addingItemIncreasesCount`. Thứ tự mặc định của test method không phải là hợp đồng để chia sẻ trạng thái.

### 3.1. Trình tự lifecycle điển hình

Với `PER_CLASS`, instance được tạo một lần và có thể được dùng trong callback cấp class không static:

```text
Tạo một test instance
        |
  @BeforeAll (có thể non-static)
        |
  +-------------------------------+
  |                               |
  v                               v
@BeforeEach                    @BeforeEach
  |                               |
@Test method A                 @Test method B
  |                               |
@AfterEach                     @AfterEach
  |                               |
  +---------------+---------------+
                  |
        @AfterAll (có thể non-static)
```

`@BeforeAll` và `@AfterAll` vẫn chạy một lần cho class. Điểm khác biệt quan trọng là chúng có thể là instance method vì test instance đã được tạo cho lifecycle `PER_CLASS`.

### 3.2. Ưu điểm

- Chỉ tạo một instance cho class, hữu ích khi constructor hoặc khởi tạo object có chi phí đáng kể.
- Cho phép `@BeforeAll` và `@AfterAll` truy cập field instance mà không cần static state.
- Hữu ích khi dùng method source không static hoặc fixture cấp class cần truy cập trạng thái instance.
- Có thể giảm công việc khởi tạo lặp lại trong những test class có setup nhẹ nhưng dùng chung một context được quản lý tốt.

### 3.3. Rủi ro

- Field mutable có thể giữ trạng thái từ test method trước.
- Test có thể phụ thuộc thứ tự chạy dù không thể hiện dependency trong code.
- Chạy song song có thể tạo race condition nếu nhiều method truy cập cùng instance và thay đổi field.
- Một test thất bại giữa chừng có thể để lại trạng thái khiến test sau thất bại theo.
- Dữ liệu dùng chung trong instance có thể khiến test pass riêng lẻ nhưng fail khi chạy cả class.

Với `PER_CLASS`, hãy coi field instance là trạng thái được chia sẻ trong phạm vi class. Mọi field mutable cần có quy tắc sở hữu, reset và đồng bộ rõ ràng. Nếu một test cần dữ liệu riêng, tạo dữ liệu mới trong `@BeforeEach` hoặc trong test method thay vì dựa vào trạng thái do test trước tạo.

## 4. So sánh trực tiếp hai chế độ

| Tiêu chí | `PER_METHOD` | `PER_CLASS` |
|---|---|---|
| Số instance | Một instance cho mỗi test method | Một instance cho cả test class |
| Field instance | Không chia sẻ giữa các test method | Được chia sẻ giữa các test method |
| `@BeforeAll`/`@AfterAll` | Phải static | Có thể non-static |
| Cách ly trạng thái object | Cao hơn theo mặc định | Cần tự quản lý/reset trạng thái mutable |
| Chi phí tạo instance | Lặp lại theo method | Một lần cho class |
| Nguy cơ phụ thuộc thứ tự do field | Thấp hơn | Cao hơn nếu dùng chung field mutable |
| Chạy đồng thời | Mỗi method có instance riêng, nhưng tài nguyên ngoài object vẫn có thể tranh chấp | Cần chú ý nhiều method có thể dùng cùng instance nếu execution mode cho phép chạy đồng thời |
| Trường hợp phù hợp | Test độc lập, cần state isolation | Test cần fixture cấp class hoặc setup dùng chung được kiểm soát |

Không có chế độ nào tự động làm test an toàn với mọi loại trạng thái. Cần phân biệt trạng thái nằm trong instance, trạng thái static và trạng thái ở hệ thống bên ngoài.

## 5. Hiểu đúng các callback lifecycle

JUnit Jupiter cung cấp callback ở cấp class và cấp test method.

| Annotation | Thời điểm chạy | Dùng cho |
|---|---|---|
| `@BeforeAll` | Một lần trước các test trong class | Khởi tạo fixture dùng chung ở cấp class. |
| `@BeforeEach` | Trước mỗi lần thực thi test method | Đặt trạng thái ban đầu riêng cho test. |
| `@Test` | Thân test method | Thực hiện hành động và assertion. |
| `@AfterEach` | Sau mỗi lần thực thi test method | Thu hồi fixture riêng, reset trạng thái. |
| `@AfterAll` | Một lần sau các test trong class | Thu hồi tài nguyên cấp class. |

### 5.1. Cấp class và cấp method có trách nhiệm khác nhau

`@BeforeAll` nên chuẩn bị những thứ thực sự dùng chung và có thể giữ ổn định trong phạm vi class, chẳng hạn một test server hoặc fixture chỉ đọc. `@BeforeEach` nên đưa test về trạng thái ban đầu cần thiết, tạo record riêng hoặc lấy account lease độc quyền.

Tương tự, `@AfterEach` thu hồi dữ liệu do từng test tạo; `@AfterAll` giải phóng tài nguyên dùng chung sau khi toàn bộ test trong class kết thúc. Tránh đặt cleanup dữ liệu riêng của từng test vào `@AfterAll`, vì một lỗi giữa class có thể khiến dữ liệu tích tụ cho đến cuối và làm test khó cô lập.

### 5.2. Thứ tự callback trong kế thừa

Khi lifecycle method được khai báo trong superclass và subclass, JUnit có quy tắc xác định thứ tự: callback `@BeforeEach` ở superclass chạy trước callback ở subclass; callback `@AfterEach` ở subclass chạy trước callback ở superclass. Với `@BeforeAll`/`@AfterAll`, thứ tự kế thừa cũng được xử lý theo vòng đời class tương ứng.

Nếu có nhiều method cùng loại trong một class, không nên dựa vào thứ tự khai báo trong source file. JUnit dùng thứ tự xác định nhưng có chủ ý không đơn giản để tránh code phụ thuộc thứ tự ngầm. Nếu các bước có phụ thuộc, gộp chúng vào một lifecycle method hoặc một helper có thứ tự rõ ràng.

### 5.3. Assertion thất bại vẫn dẫn tới teardown thông thường

Nếu test body ném assertion error hoặc exception, JUnit vẫn thực hiện callback `@AfterEach` trong luồng thực thi thông thường. Tuy nhiên, nếu JVM bị kill, runner mất máy hoặc process bị dừng cưỡng bức, callback trong process có thể không chạy. Tài nguyên từ xa cần có TTL, ownership và cleanup cấp run để xử lý trường hợp đó.

Nếu chính `@BeforeEach` thất bại, JUnit vẫn thực hiện teardown theo lifecycle phù hợp, nhưng code chuẩn bị phải quản lý tài nguyên đã tạo trước thời điểm lỗi. Nên đăng ký cleanup ngay sau mỗi bước cấp phát thay vì chờ setup hoàn tất.

## 6. Tránh trạng thái rò rỉ giữa các test

### 6.1. Field mutable trong `PER_CLASS`

Ví dụ dưới đây dễ gây lỗi phụ thuộc trạng thái:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class CartTest {
    private List<String> items = new ArrayList<>();

    @Test
    void addOneItem() {
        items.add("SKU-1");
        assertEquals(1, items.size());
    }

    @Test
    void startsWithEmptyCart() {
        assertTrue(items.isEmpty());
    }
}
```

Nếu `addOneItem` chạy trước, `startsWithEmptyCart` có thể thất bại. Nếu thứ tự thay đổi, kết quả có thể khác. Đây là dấu hiệu test dùng chung mutable state mà không reset.

### 6.2. Reset trạng thái trong `@BeforeEach`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class CartTest {
    private List<String> items;

    @BeforeEach
    void setUp() {
        items = new ArrayList<>();
    }

    @Test
    void addOneItem() {
        items.add("SKU-1");
        assertEquals(1, items.size());
    }

    @Test
    void startsWithEmptyCart() {
        assertTrue(items.isEmpty());
    }
}
```

Ở đây, object vẫn được dùng chung nhưng mỗi test bắt đầu với một collection mới. Với dữ liệu hoặc tài nguyên bên ngoài, reset phải thực hiện qua API/fixture phù hợp và xác minh thành công.

### 6.3. Không nhầm field instance với static state

Đổi từ `PER_CLASS` sang `PER_METHOD` không giải quyết được trạng thái nằm trong:

- Static field hoặc singleton.
- Cache tĩnh, registry hoặc mutable global.
- System properties và biến môi trường bị sửa trong runtime.
- Database, file, queue, object storage hoặc dịch vụ ngoài.
- Browser profile, cookie jar hoặc account pool dùng chung.

Các tài nguyên này cần được reset hoặc cô lập bằng cơ chế riêng. Test nên tránh thay đổi global state; nếu bắt buộc phải thay đổi, lưu giá trị cũ và khôi phục trong `finally`/teardown.

## 7. Ảnh hưởng tới chạy song song

JUnit Jupiter hỗ trợ cấu hình thực thi song song. Việc bật parallel execution và lựa chọn `PER_CLASS` cần được xem xét cùng nhau.

### 7.1. Shared instance và race condition

Với `PER_CLASS`, nhiều test method dùng cùng một object. Nếu execution mode cho phép các method chạy đồng thời, chúng có thể cùng đọc/ghi field hoặc cùng dùng fixture không thread-safe. Ví dụ hai test cùng sửa một `ArrayList`, dùng chung một browser page hoặc ghi vào cùng một record có thể tạo race condition.

Nếu class cần `PER_CLASS` nhưng không an toàn khi chạy đồng thời, có thể buộc class chạy cùng thread:

```java
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.junit.jupiter.api.TestInstance;

@Execution(ExecutionMode.SAME_THREAD)
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedFixtureTest {
    // Test methods use one shared instance.
}
```

`SAME_THREAD` kiểm soát execution mode của class theo cấu hình JUnit. Nó không bảo vệ tài nguyên bên ngoài khỏi test class hoặc process khác.

### 7.2. `PER_METHOD` không đồng nghĩa không có race condition

Mỗi method có instance riêng, nhưng các instance vẫn có thể truy cập cùng database row, account, file hoặc static singleton. Nếu parallel execution bật, hai test độc lập về object vẫn có thể tranh chấp dữ liệu bên ngoài.

Để chạy song song an toàn:

- Dùng dữ liệu duy nhất theo test/run.
- Cấp account, tenant hoặc resource lease riêng khi có trạng thái mutable.
- Dùng workspace, browser context và storage prefix riêng.
- Tránh static mutable state.
- Dùng synchronization chỉ khi tài nguyên thực sự phải chia sẻ và cơ chế đó được thiết kế thread-safe.
- Kiểm tra cả test chạy riêng và test chạy cùng suite ở mức concurrency dự kiến.

### 7.3. Khi cần đồng bộ trạng thái dùng chung

Nếu `PER_CLASS` dùng một fixture đắt tiền và nhiều test cần đọc cùng fixture, có thể giữ fixture bất biến sau khi `@BeforeAll` tạo xong. Chia sẻ dữ liệu chỉ đọc thường đơn giản hơn chia sẻ object mutable. Nếu fixture phải thay đổi, cân nhắc phân vùng theo test hoặc đồng bộ truy cập; không dùng `synchronized` để che một thiết kế dữ liệu có ownership không rõ.

## 8. Cấu hình lifecycle mặc định

Có thể chọn lifecycle cho từng class bằng annotation:

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class RepositoryIntegrationTest {
    // ...
}
```

Hoặc cấu hình mặc định cho toàn bộ test suite bằng file `junit-platform.properties` trên test runtime classpath:

```properties
junit.jupiter.testinstance.lifecycle.default = per_class
```

Giá trị hợp lệ là `per_method` hoặc `per_class`. Nếu không cấu hình, mặc định là `per_method`.

### 8.1. Cấu hình toàn cục ảnh hưởng phạm vi rộng

Đổi mặc định toàn cục có thể thay đổi hành vi của nhiều test class mà không cần sửa annotation trong từng class. Những test trước đây dựa vào instance mới có thể bắt đầu chia sẻ field. Vì vậy, không nên thay mặc định chỉ để một class dùng được non-static `@BeforeAll`.

Nếu dự án chọn cấu hình toàn cục, cần:

- Đặt file cấu hình trong đúng test runtime classpath.
- Xác minh IDE và CI cùng nạp file đó.
- Review các class có mutable instance field.
- Chạy test độc lập và toàn suite để phát hiện phụ thuộc thứ tự.
- Ghi quyết định lifecycle trong hướng dẫn dự án.

### 8.2. Annotation tại class và cấu hình mặc định

`@TestInstance` trên class làm rõ lựa chọn ngay tại nơi định nghĩa test. Cấu hình mặc định hữu ích khi tổ chức muốn một chính sách chung, nhưng có thể làm thay đổi nhiều class khi được cập nhật. Khi có annotation cụ thể, cần giữ lựa chọn nhất quán và tránh để người đọc phải đoán lifecycle hiệu lực.

## 9. Ảnh hưởng tới parameterized, repeated và dynamic tests

Các loại test mở rộng có nhiều lần thực thi logic từ một phương thức hoặc factory. Cần phân biệt vòng đời test instance với vòng đời từng invocation.

- `@ParameterizedTest` chạy cùng test method với nhiều bộ tham số. Các callback cấp method như `@BeforeEach`/`@AfterEach` được áp dụng theo từng invocation; không nên dùng field mutable để truyền trạng thái từ invocation trước sang invocation sau.
- `@RepeatedTest` thực hiện nhiều repetition. Nếu cần trạng thái độc lập, hãy chuẩn bị dữ liệu trong lifecycle callback và không dựa vào thứ tự hoặc giá trị field còn lại.
- `@TestFactory` tạo dynamic tests. Dynamic test không có đầy đủ lifecycle callback riêng như một test method thông thường; `@BeforeEach`/`@AfterEach` bao quanh factory method chứ không chạy riêng cho từng dynamic test được tạo. Nếu mỗi dynamic test cần setup/cleanup riêng, hãy quản lý trong executable hoặc dùng parameterized test phù hợp.

Khi dùng `PER_CLASS` cùng các loại test này, cần xác minh rõ nơi lưu dữ liệu theo invocation. Cách an toàn là truyền input tường minh, tạo fixture riêng và tránh dùng field instance làm kênh trao đổi ngầm giữa các lần thực thi.

## 10. Lựa chọn chế độ theo tình huống

| Tình huống | Lựa chọn thường phù hợp | Lý do và lưu ý |
|---|---|---|
| Test unit độc lập, field thay đổi trong mỗi test | `PER_METHOD` | Instance mới giúp giảm trạng thái rò rỉ. |
| Test tích hợp có dữ liệu riêng theo method | `PER_METHOD` | Fixture mỗi test dễ reset và truy vết. |
| Fixture class chỉ đọc, khởi tạo tốn kém | Có thể dùng `PER_CLASS` | Chia sẻ fixture bất biến; kiểm soát resource cleanup. |
| Cần `@BeforeAll` non-static truy cập field instance | `PER_CLASS` | Instance tồn tại ở cấp class. |
| Test class dùng chung mutable state | Ưu tiên thiết kế lại hoặc reset rõ ràng | `PER_CLASS` cần quản lý trạng thái và concurrency; `PER_METHOD` cũng không giải quyết static/external state. |
| Test class chạy song song trên cùng fixture | `PER_METHOD` hoặc `PER_CLASS` có kiểm soát | Quyết định dựa trên thread safety và resource isolation, không chỉ số instance. |
| Test cần chạy độc lập và có thể xáo trộn thứ tự | Thường `PER_METHOD` | Giảm phụ thuộc field giữa các method. |

Không chọn `PER_CLASS` chỉ vì muốn giảm thời gian chạy mà chưa đo chi phí thực tế. Nếu setup đắt, hãy xem xét fixture cấp suite, container reuse hoặc dữ liệu bất biến; sau đó đo thời gian và xác minh không làm giảm khả năng cô lập.

## 11. Ví dụ hoàn chỉnh: test repository với hai chế độ

### 11.1. Phiên bản `PER_METHOD`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_METHOD)
class CartServiceTest {
    private CartRepository repository;
    private CartService service;

    @BeforeEach
    void setUp() {
        repository = new InMemoryCartRepository();
        service = new CartService(repository);
    }

    @Test
    void addingItemCreatesOneLine() {
        service.addItem("cart-1", "SKU-1");
        assertEquals(1, repository.findItems("cart-1").size());
    }

    @Test
    void newCartStartsEmpty() {
        assertEquals(0, repository.findItems("cart-1").size());
    }
}
```

Mỗi method có instance mới và `@BeforeEach` tạo repository mới. Hai test không chia sẻ repository qua field instance.

### 11.2. Phiên bản `PER_CLASS` với fixture bất biến

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Set;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class CurrencyCatalogTest {
    private Set<String> supportedCurrencies;

    @BeforeAll
    void loadCatalog() {
        supportedCurrencies = Set.of("USD", "EUR", "VND");
    }

    @Test
    void supportsVietnameseDong() {
        assertTrue(supportedCurrencies.contains("VND"));
    }

    @Test
    void supportsEuro() {
        assertTrue(supportedCurrencies.contains("EUR"));
    }
}
```

Fixture được tạo một lần và chỉ đọc trong test. Đây là trường hợp chia sẻ instance có rủi ro thấp hơn so với một collection mutable được nhiều test sửa.

### 11.3. Dùng `PER_CLASS` nhưng reset trạng thái mỗi test

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class PaymentWorkflowTest {
    private PaymentScenario scenario;

    @BeforeEach
    void prepareScenario() {
        scenario = null;
        scenario = PaymentScenario.createIsolated();
    }

    @AfterEach
    void cleanScenario() {
        if (scenario != null) {
            try {
                scenario.close();
            } finally {
                scenario = null;
            }
        }
    }

    @Test
    void acceptsSuccessfulCallback() {
        scenario.sendSuccessfulCallback();
        scenario.assertOrderPaid();
    }
}
```

Ví dụ cho thấy `PER_CLASS` không bắt buộc mọi dữ liệu phải dùng chung. Instance có thể giữ các dependency ổn định, trong khi scenario được tạo và thu hồi riêng cho từng test. Factory `createIsolated()` phải tự rollback nếu tạo tài nguyên dở dang trước khi trả về object; sau khi trả về, `scenario.close()` cần idempotent. Với setup nhiều bước, có thể dùng extension hoặc resource manager để đăng ký cleanup ngay sau từng bước cấp phát.

## 12. Kiểm tra và chẩn đoán lỗi liên quan lifecycle

Các dấu hiệu sau thường gợi ý test instance hoặc lifecycle đang được sử dụng không đúng:

| Dấu hiệu | Nguyên nhân có thể có | Cách xác minh |
|---|---|---|
| Test pass riêng nhưng fail khi chạy cả class | Field mutable bị giữ trong `PER_CLASS` hoặc tài nguyên ngoài chưa reset. | Chạy theo thứ tự khác, log instance identity và kiểm tra setup/teardown. |
| Kết quả phụ thuộc thứ tự method | Test dùng state do method khác tạo. | Chạy test độc lập, xáo trộn thứ tự và loại bỏ dependency ngầm. |
| Lỗi chỉ xuất hiện khi bật parallel | Shared instance hoặc tài nguyên ngoài không thread-safe. | Kiểm tra execution mode, field mutable, account/data lease và log worker. |
| `@BeforeAll` không truy cập được field instance | Class đang dùng `PER_METHOD`. | Xác nhận lifecycle hiệu lực hoặc chuyển setup sang fixture phù hợp. |
| Tài nguyên còn sót sau test failure | Teardown không được đăng ký sớm hoặc process bị kill. | Kiểm tra callback, exception trong setup và cleanup cấp run/TTL. |
| IDE pass nhưng CI fail | Khác biệt lifecycle config hoặc file `junit-platform.properties` không được nạp giống nhau. | So sánh test runtime classpath và cấu hình JUnit giữa hai môi trường. |
| Dynamic test không chạy `@AfterEach` như mong đợi | Nhầm lifecycle của factory với từng dynamic test. | Kiểm tra cách tạo dynamic node và quản lý cleanup trong executable. |

### 12.1. Thêm log để quan sát instance

Trong quá trình điều tra, có thể tạm ghi identity của instance cùng tên method:

```java
private void logInstance(String phase) {
    System.out.printf(
        "%s class=%s instance=%x%n",
        phase,
        getClass().getSimpleName(),
        System.identityHashCode(this)
    );
}
```

Gọi helper trong `@BeforeEach` hoặc test method để xem các method có dùng cùng object hay không. Chỉ dùng log này để chẩn đoán; không biến identity hash thành định danh bền vững hoặc tiêu chí kết quả test.

### 12.2. Kiểm tra độc lập và toàn suite

Với test class quan trọng, xác minh tối thiểu:

1. Chạy từng test method độc lập.
2. Chạy toàn class theo cấu hình bình thường.
3. Chạy lại với thứ tự method khác nếu dự án hỗ trợ.
4. Chạy với parallel mode dự kiến trong CI.
5. Kiểm tra trạng thái dữ liệu và tài nguyên sau cả pass lẫn fail.

Nếu kết quả thay đổi theo thứ tự hoặc concurrency, xử lý dependency/state trước khi tăng retry. Retry có thể làm flaky test tạm thời pass nhưng không sửa được nguyên nhân chia sẻ trạng thái.

## 13. Checklist review lifecycle cho test class

- [ ] Lifecycle hiệu lực được xác định rõ: `PER_METHOD` hay `PER_CLASS`.
- [ ] Lựa chọn lifecycle có lý do phù hợp với chi phí và nhu cầu cô lập.
- [ ] Field mutable được reset hoặc không chia sẻ ngoài chủ đích.
- [ ] Static/global state và tài nguyên bên ngoài có cơ chế cô lập riêng.
- [ ] `@BeforeAll`/`@AfterAll` dùng đúng dạng static/non-static theo lifecycle.
- [ ] `@BeforeEach` tạo trạng thái ban đầu riêng cho test.
- [ ] `@AfterEach` thu hồi tài nguyên riêng và chạy an toàn khi assertion thất bại.
- [ ] Setup đăng ký cleanup ngay sau khi tạo tài nguyên.
- [ ] Không phụ thuộc thứ tự method ngầm.
- [ ] Parallel execution phù hợp với thread safety của instance và fixture.
- [ ] `junit-platform.properties` được nạp giống nhau trong IDE và CI nếu có dùng.
- [ ] Parameterized, repeated và dynamic tests có cách quản lý state/cleanup phù hợp.
- [ ] Có kiểm tra test độc lập, toàn class và cấu hình concurrency dự kiến.

## 14. Duy trì lựa chọn lifecycle trong CI/CD

Khi nâng cấp JUnit hoặc thay đổi cấu hình test platform, kiểm tra lại lifecycle mặc định và các annotation trong test class. Không để một thay đổi `junit-platform.properties` âm thầm chuyển nhiều class từ `PER_METHOD` sang `PER_CLASS` mà không đánh giá field mutable.

Trong CI, lưu phiên bản JUnit Jupiter, test runtime configuration và execution mode cùng kết quả test. Khi một test trở nên flaky, đối chiếu instance lifecycle, thứ tự method, parallel mode, fixture và trạng thái bên ngoài. Nếu dùng `PER_CLASS`, xem xét liệu một test trước đó có thể để lại state; nếu dùng `PER_METHOD`, kiểm tra static state và tài nguyên ngoài object.

Chọn lifecycle phù hợp giúp test class có hành vi dễ dự đoán. `PER_METHOD` thường là điểm bắt đầu an toàn cho test độc lập; `PER_CLASS` hữu ích khi có fixture cấp class được kiểm soát. Dù chọn chế độ nào, test vẫn cần tự chuẩn bị trạng thái, thu hồi tài nguyên và tránh phụ thuộc thứ tự để kết quả ổn định khi chạy riêng, chạy cả suite hoặc chạy trong CI/CD.
