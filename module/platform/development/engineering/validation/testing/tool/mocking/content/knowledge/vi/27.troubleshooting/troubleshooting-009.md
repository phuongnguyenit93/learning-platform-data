# WrongTypeOfReturnValue, generic và cấu hình spy

Trong unit test Java, Mockito thường phát hiện lỗi stubbing ngay tại nơi ta cấu hình mock. Một thông báo rất dễ gây nhầm lẫn là `WrongTypeOfReturnValue`: một phương thức lẽ ra trả về kiểu `Customer`, `int` hoặc `Optional<Customer>` lại được cung cấp giá trị không phù hợp. Đôi khi lỗi xuất hiện sau một dòng `when(spy.method()).thenReturn(...)` trông có vẻ hoàn toàn hợp lệ về kiểu Java, khiến người viết test nghi ngờ Mockito, generic hoặc một mock khác không hề được nhắc trong assertion.

Muốn chẩn đoán chính xác, cần tách **ba cơ chế**:

1. **Hợp đồng kiểu trả về của method** tại runtime: Mockito không được phép trả `String` từ một method trả `int` hoặc `Customer`.
2. **Cách Java xử lý generic**: type erasure, cast do compiler chèn, generic return của class cụ thể và bridge method có thể khiến `WrongTypeOfReturnValue` hoặc `ClassCastException` xuất hiện ở những điểm khác nhau.
3. **Cách spy được stub**: `when(spy.method())` **chạy method thật trong lúc setup**. Method thật có thể ném lỗi, truy cập I/O hoặc gọi mock khác, làm chẩn đoán phức tạp hơn.

Bài học thuộc chương **Chẩn đoán lỗi** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Ta sẽ dùng Java 17, JUnit 5 và Mockito để nhận diện nguyên nhân, tái hiện lỗi có kiểm soát, khắc phục bằng `doReturn(...).when(spy)` khi phù hợp, và ưu tiên test double tại ranh giới dependency thay vì spy logic đang kiểm thử. Cách tiếp cận này gắn với mục tiêu của module: sử dụng mock, stub, fake, spy, argument matcher, `verify` và `ArgumentCaptor` vừa đủ, không khiến test dễ vỡ khi refactor.

## 1. `WrongTypeOfReturnValue` thực sự nói gì?

`WrongTypeOfReturnValue` là một exception thuộc nhóm **Mockito misuse**, thường xuất hiện khi Mockito phát hiện **giá trị trả về của một stub không tương thích với kiểu trả về của method mà nó đang cấu hình hoặc gọi**.

Một thông báo minh họa:

```text
org.mockito.exceptions.misusing.WrongTypeOfReturnValue:
String cannot be returned by count()
count() should return int
```

Đọc thông báo theo hai vế:

- **`String cannot be returned`:** giá trị mà test cố đưa cho mock có kiểu không hợp lệ.
- **`count() should return int`:** invocation Mockito đang xử lý có hợp đồng trả về `int`, không phải `String`.

**Không tự kết luận** rằng implementation sản xuất của `count()` đang sai. Nhiều trường hợp lỗi bắt nguồn từ **test setup**: stubbing sai kiểu, dùng raw generic, spy chạy method thật lúc `when`, hoặc stubbing và invocation trên cùng mock bị trộn giữa các thread.

Các tình huống cần phân biệt:

| Dấu hiệu | Khả năng cần kiểm tra |
| --- | --- |
| `String cannot be returned by count(); count() should return int` | Dữ liệu stub không khớp kiểu thực tế |
| Compiler báo `thenReturn(...)` không nhận đối số | Java đã phát hiện mismatch lúc biên dịch; chưa có Mockito runtime error |
| `ClassCastException` khi lấy giá trị từ generic container | Kiểu bên trong bị sai sau type erasure hoặc raw/unchecked API |
| `IndexOutOfBoundsException`, `NullPointerException` ngay khi viết `when(spy...)` | Method thật của spy đã bị chạy trong setup |
| Thông báo nhắc **method của mock khác** | Spy có thể đã gọi mock lồng nhau trong lúc record stubbing |
| Test chỉ lỗi khi chạy song song/toàn suite | Trạng thái/mock dùng chung, setup concurrent hoặc resource lifecycle đáng nghi |

**Mục tiêu chẩn đoán:** chỉ ra chính xác invocation nào đang được stub, giá trị nào được cung cấp, kiểu trả về thật sự của method đó, và liệu có method thật nào chạy trong lúc setup hay không.

## 2. Tái hiện lỗi kiểu trả về trên mock thường

Trước tiên hãy tạo một ví dụ **đơn giản và chủ động sai** để thấy lỗi không nhất thiết liên quan spy.

```java
interface CounterPort {
    int count();
}
```

Với API stubbing có kiểm tra kiểu ở thời điểm biên dịch:

```java
CounterPort counter = mock(CounterPort.class);

when(counter.count()).thenReturn(7);     // Hợp lệ: int/Integer.
// when(counter.count()).thenReturn("7"); // Không biên dịch.
```

Java đã biết `count()` trả `int` nên đối số `String` của `thenReturn` bị từ chối. Đây là một lợi thế của `when(...).thenReturn(...)` khi có chữ ký kiểu rõ ràng.

Nhưng `doReturn(Object)` cho phép truyền một object mà compiler chưa thể kiểm tra tương thích với kiểu trả về của invocation sẽ được chọn sau đó:

```java
import org.junit.jupiter.api.Test;
import org.mockito.exceptions.misusing.WrongTypeOfReturnValue;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;

class WrongReturnTypeTest {
    @Test
    void rejectsStringAsReturnValueOfIntMethod() {
        CounterPort counter = mock(CounterPort.class);

        assertThrows(WrongTypeOfReturnValue.class,
            () -> doReturn("seven").when(counter).count());
    }
}
```

Ví dụ cố ý sai này có thể chạy như một bài test **chẩn đoán API**: Mockito phát hiện `String` không thể là giá trị trả về của method `count()`.

Sửa bằng:

```java
CounterPort counter = mock(CounterPort.class);
when(counter.count()).thenReturn(7);
// Hoặc, khi thực sự cần nhóm doXxx:
doReturn(7).when(counter).count();
```

Không dùng `doReturn` để “vượt” type safety trong mọi test. **Với mock thường và method trả giá trị không có tác dụng phụ**, `when(...).thenReturn(...)` thường rõ và an toàn hơn. `doReturn` chủ yếu hữu ích với spy hoặc các tình huống stubbing đặc biệt.

## 3. Spy khác mock thường ở **thời điểm thực thi**

Một Mockito mock thường không chạy thân method thật khi gọi method chưa stub. Một **spy** lại có thể chạy thân method thật nếu chưa được cấu hình thay thế.

Ví dụ class chỉ đọc dữ liệu từ map:

```java
import java.util.HashMap;
import java.util.Map;

final class PriceCache {
    private final Map<String, Integer> prices = new HashMap<>();

    int findVnd(String sku) {
        Integer price = prices.get(sku);
        if (price == null) {
            throw new IllegalStateException("Price not found: " + sku);
        }
        return price;
    }

    void put(String sku, int amountVnd) {
        prices.put(sku, amountVnd);
    }
}
```

Đây là cách **nguy hiểm** khi stub spy:

```java
PriceCache spyCache = spy(new PriceCache());

when(spyCache.findVnd("SKU-404")).thenReturn(25_000);
```

Trình tự thực tế là:

1. Java phải tính giá trị đối số cho `when(...)`.
2. Nó gọi `spyCache.findVnd("SKU-404")` **ngay trong giai đoạn setup**.
3. Vì spy chưa có stub cho lời gọi ấy, method thật chạy.
4. `prices` chưa có `SKU-404` nên method ném `IllegalStateException`.
5. `thenReturn(25_000)` chưa kịp được thiết lập.

Lỗi ở đây là `IllegalStateException` từ **method thật**, không phải `WrongTypeOfReturnValue`. Điều này quan trọng: **đừng đổi mọi lỗi phát sinh khi `when(spy...)` thành cùng một nguyên nhân**.

### Sửa bằng `doReturn(...).when(spy)`

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

class PriceCacheSpyTest {
    @Test
    void avoidsRealLookupDuringStubbing() {
        PriceCache cache = spy(new PriceCache());

        assertThrows(IllegalStateException.class,
            () -> when(cache.findVnd("SKU-404"))
                .thenReturn(25_000));

        // Không chạy findVnd thật khi định nghĩa stub.
        doReturn(25_000).when(cache).findVnd("SKU-404");

        assertEquals(25_000, cache.findVnd("SKU-404"));
    }
}
```

`doReturn(25_000).when(cache).findVnd("SKU-404")` cho Mockito biết invocation cần stub **mà không gọi implementation thật của `findVnd` ở thời điểm thiết lập**. Khi test gọi `cache.findVnd("SKU-404")` sau đó, Mockito trả giá trị stubbed.

**Nhưng `doReturn` không làm kiểu sai trở thành hợp lệ.** Nếu viết `doReturn("wrong").when(cache).findVnd("SKU-404")`, Mockito có thể ném `WrongTypeOfReturnValue` vì method yêu cầu `int`. Dùng `doReturn` để tránh tác dụng phụ của spy, không phải để bỏ kiểm tra kiểu.

## 4. Tình huống khó: spy gọi **mock khác** trong lúc `when`

Một phiên bản gây bối rối hơn xảy ra khi method thật trên spy gọi dependency được mock.

```java
interface RevisionPort {
    int currentRevision();
}

final class ReportBuilder {
    private final RevisionPort revisions;

    ReportBuilder(RevisionPort revisions) {
        this.revisions = revisions;
    }

    String build() {
        return "report-rev-" + revisions.currentRevision();
    }
}
```

Test setup như sau:

```java
RevisionPort revisions = mock(RevisionPort.class);
ReportBuilder builder = spy(new ReportBuilder(revisions));

when(builder.build()).thenReturn("REPORT-STUB");
```

Method `builder.build()` chạy thật trong giai đoạn tính đối số của `when`, vì `builder` là spy. Trong method thật, `revisions.currentRevision()` lại được gọi trên một mock khác. Điều này có thể dẫn tới:

- **Tác dụng phụ/exception thật** nếu method trên spy làm việc nhiều hơn dự kiến.
- **Stubbing bị gắn nhầm invocation** trong những kiểu setup có lời gọi mock lồng nhau, tùy đường thực thi và cách Mockito ghi nhận invocation. Thông báo `WrongTypeOfReturnValue` đôi khi nêu method dependency (`currentRevision()` trả `int`) dù dòng test nhìn như đang stub `build()` trả `String`.
- **Kết quả khó hiểu** khi cùng mock được stub/invoke song song hoặc setup sử dụng callback phức tạp.

Đây là **một dấu hiệu cần điều tra**, không phải bảo đảm mọi phiên bản Mockito đều ném cùng một exception với đúng ba dòng trên. Cách chẩn đoán đáng tin là xác định method thật nào đã chạy khi thiết lập stub.

Nếu bắt buộc spy `ReportBuilder`, viết:

```java
doReturn("REPORT-STUB").when(builder).build();
```

Nhưng nếu mục tiêu là **kiểm tra `ReportBuilder.build()`**, tốt hơn là **không spy chính SUT**:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class ReportBuilderTest {
    @Test
    void formatsRevisionReturnedByDependency() {
        RevisionPort revisions = mock(RevisionPort.class);
        when(revisions.currentRevision()).thenReturn(12);

        ReportBuilder builder = new ReportBuilder(revisions);

        assertEquals("report-rev-12", builder.build());
    }
}
```

Đây là unit test thực chất: logic ghép nội dung báo cáo vẫn chạy thật, trong khi số revision đến từ mock `RevisionPort`. Nếu `build()` bị stub thành `"REPORT-STUB"`, test chỉ chứng minh Mockito trả stub chứ không kiểm tra logic sản xuất.

## 5. Generic và type erasure: vì sao lỗi có thể đổi tên?

Java generics phần lớn được xử lý bằng **type erasure**. Ví dụ:

```java
interface Repository<T> {
    T find(String id);
}

record Customer(String id) {}
```

Ở source, `Repository<Customer>.find(...)` được xem như trả `Customer`. Nhưng method generic `T find(...)` sau khi erasure có thể có kiểu trả về runtime là `Object` (trong ví dụ `T` không có bound cụ thể). Java compiler sẽ chèn cast tại nơi cần một `Customer`.

Điều này tạo ra hai tầng kiểm tra khác nhau:

1. **Mockito** nhìn hợp đồng runtime của method được intercept và cấu hình mocking.
2. **Java** có thể cast kết quả sang `Customer` ở nơi ứng dụng sử dụng.

Một giá trị sai loại có thể **không** tạo `WrongTypeOfReturnValue` ở lúc stubbing một method erased-to-Object, nhưng làm phát sinh `ClassCastException` sau đó.

### Ví dụ cố ý dùng raw type

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class RawGenericRepositoryTest {
    @Test
    @SuppressWarnings({"rawtypes", "unchecked"})
    void demonstratesWhyRawGenericStubbingIsUnsafe() {
        Repository<Customer> customers = mock(Repository.class);

        Repository raw = customers;
        // Lời gọi raw find() có return type Object trong mô hình đã erasure.
        when(raw.find("C-7")).thenReturn("NOT_A_CUSTOMER");

        assertThrows(ClassCastException.class, () -> {
            Customer customer = customers.find("C-7");
            // Java cần cast giá trị trả về thành Customer.
            customer.id();
        });
    }
}
```

Ở ví dụ này, typed reference `customers` khiến Java mong giá trị `Customer`; raw reference `raw` phá hàng rào kiểm tra của compiler. Method `find` có kiểu trả về erased là `Object` nên Mockito có thể chấp nhận `String` ở bước stub, còn chương trình thất bại khi ép kiểu lúc sử dụng.

**Không lấy ví dụ cố ý sai làm pattern trong production test.** Để sửa, loại raw type:

```java
Repository<Customer> customers = mock(Repository.class);
when(customers.find("C-7")).thenReturn(new Customer("C-7"));
```

Trong code có `Repository<Customer> customers = mock(Repository.class)`, compiler có thể cảnh báo unchecked tùy kiểu khai báo và phiên bản; có thể dùng `@Mock Repository<Customer> customers` với `MockitoExtension` để tránh tạo raw reference tường minh trong test.

**Rút ra:** không phải mọi mismatch generic đều sinh `WrongTypeOfReturnValue`. Nếu thấy `ClassCastException` sau khi gọi generic API, hãy tìm raw type, unchecked cast, stub kiểu `Object`, container generic chứa nhầm phần tử và các bridge method.

## 6. Return type cụ thể và bridge method

Giờ thử một lớp triển khai interface generic bằng kiểu trả về cụ thể:

```java
interface CustomerStore extends Repository<Customer> {}

final class InMemoryCustomerStore implements CustomerStore {
    @Override
    public Customer find(String id) {
        return new Customer(id);
    }
}
```

Method `InMemoryCustomerStore.find(...)` trong source có kiểu trả về là `Customer`. Compiler có thể sinh **bridge method** để bảo toàn polymorphism sau type erasure, vì interface generic vẫn có dạng erased-to-Object.

Với reference được mock theo lớp cụ thể:

```java
import org.junit.jupiter.api.Test;
import org.mockito.exceptions.misusing.WrongTypeOfReturnValue;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;

class ConcreteGenericReturnTest {
    @Test
    void rejectsReturnValueIncompatibleWithConcreteMethod() {
        InMemoryCustomerStore store = mock(InMemoryCustomerStore.class);

        assertThrows(WrongTypeOfReturnValue.class,
            () -> doReturn("NOT_A_CUSTOMER")
                .when(store).find("C-7"));
    }
}
```

Ở đường invocation này, method được gọi qua lớp có chữ ký trả về `Customer`, nên Mockito có thể kiểm tra ngay rằng `String` là sai loại. Nếu đi qua raw generic method `Object find(...)`, kết quả và vị trí lỗi có thể khác.

### Khi debug bridge method

Nếu stack trace nhắc đến method tổng quát, lớp cha generic hoặc một kiểu không ngờ:

- Kiểm tra **kiểu khai báo của biến mock**: `Repository<Customer>`, `CustomerStore` hay `InMemoryCustomerStore`?
- Kiểm tra **method thực tế đang được intercept** và kiểu trả về; trong reflection có thể phân biệt `Method.isBridge()` với method triển khai.
- Loại raw cast và helper generic không có type parameter rõ.
- Nếu đã dùng `doReturn` hoặc `Answer` trả object bất kỳ, thử thay bằng `when(...).thenReturn(...)` có kiểm tra kiểu compile-time trên **mock thường**.
- Không sửa sai bằng cách ép kiểu `(Customer) (Object) "bad"`; cast đó chỉ dời lỗi sang nơi khác.

**Lưu ý:** cụ thể Mockito xử lý bridge method như thế nào có thể phụ thuộc mock maker và phiên bản. Bài học này không đặt một thông báo lỗi duy nhất cho mọi tình huống bridge; tiêu chí chẩn đoán vẫn là **return type hiệu lực của invocation** và **giá trị thực sự được trả**.

## 7. Generic container: đúng lớp `Optional` nhưng sai kiểu bên trong

Một nhóm lỗi tinh vi là return type ngoài cùng **đúng**, nhưng giá trị generic nằm bên trong **sai**. Ví dụ method có chữ ký:

```java
import java.util.Optional;

interface CustomerFinder {
    Optional<Customer> findCustomer(String customerId);
}
```

`Optional<Customer>` khi chạy vẫn là `Optional`; type argument `Customer` không trở thành một kiểm tra runtime tự động của Mockito đối với nội dung bên trong.

Ví dụ cố ý làm sai:

```java
import java.util.Optional;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;

class GenericContainerTest {
    @Test
    void wrongOptionalElementCanFailAfterStubbing() {
        CustomerFinder finder = mock(CustomerFinder.class);

        // doReturn(Object) vượt qua kiểm tra Optional<Customer> ở compiler.
        doReturn(Optional.of("NOT_CUSTOMER"))
            .when(finder).findCustomer("C-7");

        assertThrows(ClassCastException.class, () -> {
            Customer customer =
                finder.findCustomer("C-7").orElseThrow();
            customer.id();
        });
    }
}
```

Mockito nhìn thấy một `Optional`, tức là **kiểu lớp trả về ngoài cùng hợp lệ**. Nhưng tại nơi nhận giá trị như `Customer`, Java phải cast phần tử sang `Customer` và có thể ném `ClassCastException`.

Ví dụ sửa:

```java
CustomerFinder finder = mock(CustomerFinder.class);
when(finder.findCustomer("C-7"))
    .thenReturn(Optional.of(new Customer("C-7")));
```

Tương tự với `List<Customer>`, `Map<String, Customer>`, `CompletionStage<Customer>` hoặc wrapper tự định nghĩa. Hãy luôn đảm bảo **nội dung generic** đúng contract, không chỉ class vỏ ngoài cùng.

**Không suy luận:** “Mockito không ném WrongTypeOfReturnValue nên stub chắc chắn đúng”. Java generics có thể khiến lỗi bị dời tới lúc lấy phần tử hoặc hoàn tất async result.

## 8. `@Spy`, `@Mock` và `@InjectMocks` không có cùng nhiệm vụ

Ba annotation này thường đứng cạnh nhau trong test cũ, nhưng ý nghĩa khác nhau:

| Annotation | Tác dụng | Rủi ro nếu hiểu sai |
| --- | --- | --- |
| `@Mock` | Tạo mock dependency; method chưa stub thường trả default | Tưởng method thật đang chạy |
| `@Spy` | Tạo/chuẩn bị spy có khả năng chạy method thật | `when(spy.method())` gây side effect trong setup |
| `@InjectMocks` | Mockito thử khởi tạo/tiêm các `@Mock`/`@Spy` vào target | Tưởng đang dùng Spring DI hoặc mọi field đều được inject thành công |
| `@Captor` | Tạo `ArgumentCaptor` để đọc đối số được gửi tới mock | Dùng captor để chặn hành vi thay vì kiểm tra payload |

Trong unit test đơn giản, **constructor injection tường minh thường dễ đọc nhất**:

```java
RevisionPort revisions = mock(RevisionPort.class);
ReportBuilder sut = new ReportBuilder(revisions);
```

Không cần `@InjectMocks` để tạo một object chỉ có một constructor với hai dependency dễ truyền. `@InjectMocks` có ích khi fixture phức tạp, nhưng không phải container DI hoàn chỉnh: nó không thay cho `@Qualifier` của Spring, không tự khởi tạo tùy ý mọi dependency và không bảo đảm trạng thái domain hợp lệ nếu constructor/field không được cung cấp đủ.

### Annotation spy có object thật được tạo trước

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;

@ExtendWith(MockitoExtension.class)
class AnnotatedPriceCacheTest {
    @Spy
    PriceCache cache = new PriceCache();

    @Test
    void stubsARealSpyWithoutExecutingLookupAtSetup() {
        doReturn(29_000).when(cache).findVnd("SKU-1");

        assertEquals(29_000, cache.findVnd("SKU-1"));
    }
}
```

Đây là ví dụ `@Spy` với khởi tạo **tường minh**. Constructor `new PriceCache()` vẫn chạy khi field được khởi tạo; `doReturn` chỉ ngăn method `findVnd` chạy thật **khi thiết lập stub**, không ngăn constructor đã chạy trước đó.

Không vừa sử dụng `MockitoExtension` vừa gọi `MockitoAnnotations.openMocks(this)` để khởi tạo cùng các annotation: có thể tạo lại mock/spy hoặc làm teardown khó hiểu.

## 9. Spy tạo từ instance: đừng tưởng nó luôn chuyển tiếp tới original

Khi viết:

```java
PriceCache original = new PriceCache();
original.put("SKU-1", 18_000);

PriceCache cacheSpy = spy(original);
```

Mockito spy thông thường **không phải một proxy đơn giản chuyển mọi lời gọi sang chính object `original`**. Nó được tạo với trạng thái ban đầu của instance có sẵn; cập nhật sau đó qua một instance không mặc nhiên đồng bộ trường của instance còn lại.

Ví dụ với state chỉ nằm trong object:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.spy;

class SpyStateCopyTest {
    @Test
    void originalAndSpyAreNotOneSharedMutableObject() {
        PriceCache original = new PriceCache();
        PriceCache cacheSpy = spy(original);

        // Thêm mục mới bằng cách gán/thay toàn bộ state có thể không
        // được phản ánh giống nhau; xem lưu ý tham chiếu bên dưới.
        cacheSpy.put("SKU-1", 18_000);

        assertEquals(18_000, cacheSpy.findVnd("SKU-1"));
    }
}
```

**Cẩn thận với object chứa field tham chiếu.** Trong ví dụ `PriceCache`, field `prices` tham chiếu tới một `HashMap`; việc sao chép trạng thái ban đầu của spy có thể vẫn **chia sẻ object Map** với original. Vì vậy đoạn test chỉ khẳng định spy hoạt động với trạng thái của nó, **không** khẳng định `original` chắc chắn không nhìn thấy phần tử mới.

Quy tắc chính xác hơn:

- Mockito thường **không delegate mọi lời gọi** từ spy sang original.
- Trường primitive/immutable có thể tồn tại như bản sao trạng thái.
- Trường tham chiếu tới resource hoặc collection có thể **cùng trỏ tới một object**.
- Không dựa vào việc gọi `close()` trên cả original và spy mà không hiểu **quyền sở hữu tài nguyên**.
- Nếu test cần cập nhật trạng thái, làm việc nhất quán trên **instance đang kiểm thử**; tốt hơn nữa, không spy khi chỉ cần object thật.

Trong bài toán cần stub dependency ngoài, mock `Repository`/`Gateway` qua constructor thường ít gây bất ngờ hơn spy một service giữ trạng thái phức tạp.

## 10. Spy trên constructor có tác dụng phụ: `doReturn` không cứu được constructor

Giả sử lớp production mở kết nối khi khởi tạo:

```java
class RemoteLookup {
    RemoteLookup() {
        // Ví dụ anti-pattern: khởi tạo có thể mở socket hoặc đọc file.
    }

    String fetch(String key) {
        // Gọi HTTP/DB thực trong ứng dụng.
        return "LIVE:" + key;
    }
}
```

Code:

```java
RemoteLookup lookup = spy(new RemoteLookup());
doReturn("FAKE").when(lookup).fetch("C-7");
```

tránh chạy `fetch("C-7")` trong setup nhưng **không ngăn** `new RemoteLookup()` đã thực thi constructor. Nếu constructor thật mở socket, socket đã có thể được mở trước khi Mockito tạo spy.

**Giải pháp thiết kế:** đưa giao tiếp ngoài qua interface:

```java
interface RemoteLookupPort {
    String fetch(String key);
}

final class CustomerLabelService {
    private final RemoteLookupPort remote;

    CustomerLabelService(RemoteLookupPort remote) {
        this.remote = remote;
    }

    String labelFor(String customerId) {
        return "Customer: " + remote.fetch(customerId);
    }
}
```

Test đúng mục tiêu:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class CustomerLabelServiceTest {
    @Test
    void buildsLabelWithoutOpeningRemoteConnection() {
        RemoteLookupPort remote = mock(RemoteLookupPort.class);
        when(remote.fetch("C-7")).thenReturn("VIP");

        CustomerLabelService service = new CustomerLabelService(remote);

        assertEquals("Customer: VIP", service.labelFor("C-7"));
    }
}
```

Đây là một **mock dependency** chứ không phải spy SDK thật. Test không cần chạm network, và kết quả phản ánh logic thật của `CustomerLabelService`.

## 11. Vòng đời `@Spy`: dùng một cơ chế khởi tạo annotation

JUnit 5 có thể sử dụng `MockitoExtension` như ở mục 8; extension khởi tạo các field `@Mock`, `@Spy` và quản lý kiểm tra strictness theo cấu hình.

Nếu không dùng extension, có thể khởi tạo thủ công:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.Spy;
import org.mockito.MockitoAnnotations;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;

class ManualSpyAnnotationsTest {
    @Spy
    PriceCache cache = new PriceCache();

    private AutoCloseable annotationResources;

    @BeforeEach
    void init() {
        annotationResources = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void close() throws Exception {
        if (annotationResources != null) {
            annotationResources.close();
        }
    }

    @Test
    void stubsSpyWithDoReturn() {
        doReturn(12_000).when(cache).findVnd("SKU-1");
        assertEquals(12_000, cache.findVnd("SKU-1"));
    }
}
```

**Đóng `annotationResources`** khi dùng `openMocks(this)`; đừng nhầm `close()` này với việc đóng connection thật mà một spy có thể đang giữ. Nếu spy được tạo từ object `AutoCloseable` có tài nguyên nghiệp vụ, phải quản lý **quyền sở hữu và cleanup resource thật** riêng theo hợp đồng.

Tránh `Mockito.reset(spy)` như một cách xử lý lỗi: nó xóa stubbing/historical invocation chứ không sửa kiểu generic, không đóng tài nguyên và có thể che một test fixture sai.

## 12. `@InjectMocks` cùng `@Spy`: khi nào nên tránh?

Một setup khó đọc thường có dạng:

```java
@Mock
RevisionPort revisions;

@Spy
@InjectMocks
ReportBuilder reportBuilder;
```

Ý định là “tạo `ReportBuilder` thực, tiêm mock `revisions` rồi spy nó”. Tùy constructor, field và cách instance được tạo, Mockito sẽ cố gắng tìm cách inject. Tuy nhiên, nếu không hiểu rõ instance được khởi tạo khi nào, hoặc method thật trong spy đã gọi mock trong setup, rất khó xác định nguyên nhân sai stubbing.

Trong một unit test cần chạy thật `build()`, lựa chọn đơn giản hơn:

```java
RevisionPort revisions = mock(RevisionPort.class);
when(revisions.currentRevision()).thenReturn(9);

ReportBuilder builder = new ReportBuilder(revisions);
assertEquals("report-rev-9", builder.build());
```

Không cần spy. Nếu **thật sự** cần partial mocking — chẳng hạn tạm chặn một method tốn kém trong legacy code — hãy tạo dependency tường minh trước, tạo spy sau, và dùng `doReturn` cho method được chặn. Phân biệt mục tiêu:

- **Test logic của `ReportBuilder.build()`:** mock `RevisionPort`, không stub `build()`.
- **Test logic khác trong cùng class, cần chặn `build()` tạm thời:** có thể spy `ReportBuilder`, nhưng nên xem đây là dấu hiệu cần tách dependency để giảm coupling.

Việc Mockito có thể khởi tạo instance qua một constructor không chứng minh dependency đã có đầy đủ trạng thái hợp lệ. Nếu test bị `NullPointerException` trong method thật, hãy kiểm tra constructor, các field và setup trước khi đổi kiểu stub.

## 13. `doAnswer` cũng phải trả **đúng kiểu**

Khi test dùng `Answer` để tạo phản hồi động:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class DynamicAnswerTest {
    @Test
    void answerMustRespectReturnType() {
        CounterPort counter = mock(CounterPort.class);

        when(counter.count()).thenAnswer(invocation -> 7);

        assertEquals(7, counter.count());
    }
}
```

`Answer` nhận invocation và trả một object; điều kiện quan trọng không thay đổi: method `count()` có return type `int`, nên answer phải cung cấp `Integer` tương thích qua boxing. Một answer trả chuỗi hoặc một wrapper sai kiểu có thể làm Mockito phát hiện mismatch **tại lúc invocation**, chứ không phải lúc đặt stub.

Sai về mặt thiết kế:

```java
// Có thể gây lỗi khi mock method thật sự được gọi:
// when(counter.count()).thenAnswer(invocation -> "seven");
```

Với các phương thức generic:

- Trả đúng **kiểu ngoài**: `Optional`, `List`, `CompletionStage`, v.v.
- Đảm bảo đúng **kiểu phần tử/giá trị** bên trong.
- Không dùng `Answer<Object>` và cast unchecked để ép mọi lỗi qua compiler.
- Nếu không cần phản hồi động, `thenReturn(typedValue)` đơn giản và dễ bảo trì hơn.

### Method `void`: không thể `thenReturn`

```java
interface MailPort {
    void send(String address);
}

MailPort mail = mock(MailPort.class);

// Không biên dịch: khi gọi send() không có giá trị cho when(...).
// when(mail.send("buyer@example.test")).thenReturn("OK");

// Trên mock thường, void chưa stub mặc định không làm gì.
mail.send("buyer@example.test");
verify(mail).send("buyer@example.test");
```

Khi cần mô phỏng lỗi cho method `void`, dùng `doThrow(...).when(mail).send(...)`; khi cần mô phỏng tác dụng phụ có kiểm soát, dùng `doAnswer(...)` phù hợp. Không cố trả `String` từ method `void` và coi đó là vấn đề generic.

## 14. Đối số sai, overload và matcher: lỗi có thể không nằm ở return type

Một test có nhiều overload hoặc matcher có thể đang stub **sai method**:

```java
interface IdLookup {
    Customer find(String id);
    String find(long numericId);
}
```

Hai lời gọi trả về hai kiểu khác nhau. Khi người viết test nhìn `find` mà bỏ qua **kiểu đối số**, việc dùng matcher mơ hồ có thể khiến code không biên dịch hoặc chọn overload không dự định.

Làm rõ bằng matcher có kiểu:

```java
IdLookup lookup = mock(IdLookup.class);

when(lookup.find("C-7")).thenReturn(new Customer("C-7"));
when(lookup.find(42L)).thenReturn("legacy-42");
```

Nếu một lời gọi có nhiều tham số, quy tắc Mockito là: **khi một đối số dùng matcher, các đối số còn lại của cùng invocation cũng phải được biểu diễn bằng matcher**:

```java
interface MailQueue {
    void enqueue(String recipient, Customer payload);
}

MailQueue queue = mock(MailQueue.class);

verify(queue).enqueue(
    org.mockito.ArgumentMatchers.eq("buyer@example.test"),
    org.mockito.ArgumentMatchers.any(Customer.class)
);
```

Đoạn cuối giả định test đã gọi SUT và việc enqueue đúng một lần là hợp đồng. Nó minh họa cú pháp matcher đúng, **không phải** một test độc lập có thể chạy và pass khi chưa có invocation nào.

Các exception thường khác nhau:

- `InvalidUseOfMatchersException`: trộn matcher/literal sai hoặc dùng matcher ngoài invocation hợp lệ.
- `WrongTypeOfReturnValue`: return value không tương thích với method được stub/intercept.
- `ClassCastException`: cast sai kiểu khi code lấy dữ liệu, thường gặp với generic/raw type.
- `PotentialStubbingProblem`: một số trường hợp stubbing/actual invocation mismatch dưới strict stubs.

Chẩn đoán theo **loại lỗi đầu tiên và stack trace**, không sửa matcher vô tội vạ nếu vấn đề nằm ở `doReturn("wrong")`.

## 15. Concurrency: thông báo `WrongTypeOfReturnValue` cũng có thể là triệu chứng

Mockito có cảnh báo quen thuộc về các tình huống **test đa luồng được viết không an toàn**, đặc biệt khi stubbing một mock trong khi thread khác đang invocation hoặc stubbing cùng object.

Ví dụ anti-pattern:

```java
// Không nên:
// Thread A: when(sharedMock.load()).thenReturn(customer);
// Thread B: sharedMock.load() hoặc đặt stub khác cùng lúc.
```

Hệ quả có thể gồm các tương tác/stubbing bị ghi nhận xen kẽ, assertion phụ thuộc lịch thread và thông báo trông giống return-type mismatch. Không được mặc định rằng **cứ thấy `WrongTypeOfReturnValue` thì Mockito có race**; trước tiên vẫn phải kiểm tra sai kiểu thông thường và spy thực thi method thật.

### Cách thiết kế test async ổn định

1. Tạo mock riêng cho từng test.
2. Hoàn tất `when`/`doReturn` trước khi khởi động worker.
3. Không thay stub hoặc gọi `reset(mock)` trong lúc worker đang dùng mock.
4. Dùng `Future`, `CompletableFuture` hoặc `CountDownLatch` để xác định task đã hoàn thành trước khi kiểm tra kết quả cuối.
5. Đảm bảo worker dừng trước teardown; đóng `ExecutorService` đúng vòng đời.
6. Không dùng `Thread.sleep` để suy đoán task đã chạy xong.
7. Không để `MockedStatic`/`MockedConstruction` mở tràn qua test khác; scoped mocking có giới hạn thread/phạm vi riêng.

Ví dụ hoàn chỉnh với worker và stubbing **trước** khi chạy:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class SafeAsyncMockTest {
    @Test
    void completesWorkAfterStableStubbing() throws Exception {
        RevisionPort revisions = mock(RevisionPort.class);
        when(revisions.currentRevision()).thenReturn(21);

        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Future<String> work = executor.submit(
                () -> new ReportBuilder(revisions).build());

            assertEquals("report-rev-21",
                         work.get(1, TimeUnit.SECONDS));
            verify(revisions).currentRevision();
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(1, TimeUnit.SECONDS);
        }
    }
}
```

Nhờ chờ `Future.get(...)`, test không dựa vào may rủi khi verify một invocation từ worker. Nếu worker ném exception, `get` chuyển tín hiệu lỗi về test; ta không lẫn “không thấy lời gọi” với “task chưa hoàn thành”.

## 16. Quy trình chẩn đoán từng bước khi gặp lỗi

Khi stack trace có `WrongTypeOfReturnValue`, làm theo trình tự sau trước khi thay đổi production code:

```mermaid
flowchart TD
    A["WrongTypeOfReturnValue hoặc ClassCastException"] --> B["Đọc method + return type trong thông báo"]
    B --> C{"Lỗi ngay tại doReturn/Answer?"}
    C -- "Có" --> D["Kiểm tra runtime type của stub/Answer"]
    C -- "Không" --> E{"Có when(spy.method())?"}
    E -- "Có" --> F["Method thật chạy lúc setup; kiểm tra nested mock/I-O"]
    F --> G["Dùng doReturn khi bắt buộc spy; ưu tiên mock dependency"]
    E -- "Không" --> H{"Có generic/raw/unchecked cast?"}
    H -- "Có" --> I["Kiểm tra erased return, container element, bridge"]
    H -- "Không" --> J["Kiểm tra overload/matcher và thread race"]
    D --> K["Chạy lại case tối giản với mock riêng"]
    G --> K
    I --> K
    J --> K
    K --> L["Assert SUT thật và verify tương tác cần thiết"]
```

### Bước 1 — Đọc **method được nhắc tới**, không chỉ dòng test

Ví dụ:

```text
String cannot be returned by currentRevision()
currentRevision() should return int
```

Hãy tìm xem `currentRevision()` được gọi ở đâu, kể cả bên trong **method thật của spy** đang bị chạy tại `when(...)`. Dòng code bên ngoài có thể đang stub `ReportBuilder.build()`, nhưng đường thực thi bên trong chạm `RevisionPort`.

### Bước 2 — Kiểm tra type thực sự, không chỉ tên biến

```java
Object stubValue = "seven";
// runtime type là String; không phải Integer.
// doReturn(stubValue).when(counter).count(); // Sai.
```

Với `Object`, raw generic, `Answer` hay cast unchecked, compiler không giúp được nhiều. Thay bằng giá trị typed rõ ràng và tránh helper trả `Object`.

### Bước 3 — Hỏi method thật có chạy khi cấu hình spy không

Nếu test có:

```java
when(spyService.calculate()).thenReturn(result);
```

thử tách:

```java
// Nếu mục tiêu là chặn method thật:
doReturn(result).when(spyService).calculate();
```

Nhưng chỉ dùng `doReturn` sau khi đã xác nhận `result` đúng kiểu của `calculate()`. Nếu mục tiêu là kiểm tra `calculate()`, **đừng stub chính nó**; mock dependency mà nó gọi.

### Bước 4 — Kiểm tra generic và bridge

Tìm các dấu hiệu:

- `Repository raw`, `List raw`, `Optional` được xây bằng raw/unchecked code.
- `@SuppressWarnings("unchecked")` hoặc cast hai bước qua `Object`.
- Interface `Repository<T>` với implementation trả một kiểu cụ thể.
- Java `bridge method` trong stack trace, proxy hoặc mock maker.
- Một giá trị có wrapper đúng kiểu nhưng element sai: `Optional.of("x")` thay vì `Optional.of(new Customer("C-7"))`.

Đừng tự ép dữ liệu sai kiểu để “bỏ qua Mockito”; cần sửa giá trị stub hoặc kiểu API.

### Bước 5 — Cô lập concurrency và lifecycle

Chạy test **riêng một method**, dùng mock/spy mới, tắt chia sẻ fixture và chờ worker hoàn tất. Nếu chỉ lỗi khi chạy toàn suite, kiểm tra:

- Mock dùng chung qua field `static` hoặc `@TestInstance(PER_CLASS)`.
- Thay stubbing giữa chừng khi thread khác gọi mock.
- Static/constructor mock chưa đóng.
- Resource còn mở trong spy hoặc executor chưa dừng.
- Tương tác từ test trước bị giữ lại vì tái sử dụng mock.

Sau khi tìm thấy nguyên nhân, khôi phục chế độ test song song nếu hệ thống yêu cầu và xác minh lại tính ổn định. Không đơn giản “tắt song song” để che race trong fixture.

## 17. Bảng lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa có mục tiêu |
| --- | --- | --- |
| `WrongTypeOfReturnValue` với method `int` | `doReturn("x")` hoặc `Answer` trả String | Trả `Integer`/`int` phù hợp; ưu tiên typed `thenReturn` |
| `WrongTypeOfReturnValue` sau `when(spy...)` | Method thật chạy, có thể gọi mock khác | Kiểm tra nested invocation; dùng `doReturn` khi phải spy |
| `IllegalStateException` khi stub `PriceCache.findVnd` | `when(spy...)` chạy method thật và thiếu data | Dùng `doReturn` hoặc chuẩn bị state thật; ưu tiên không spy SUT |
| `ClassCastException` sau `Repository<T>.find` | Raw generic hoặc type erasure | Bỏ raw/unchecked stub, tạo đúng `Customer` |
| `ClassCastException` từ `Optional<Customer>` | `Optional` chứa `String` | Trả `Optional<Customer>` hợp lệ |
| Lỗi từ method bridge/override | Method runtime khác chữ ký generic nhìn từ biến tham chiếu | Xem kiểu reference/implementation, không ép cast sai |
| `NullPointerException` khi `@Spy` chưa cấu hình | Constructor/field chưa khởi tạo hoặc method thật chạy | Khởi tạo instance rõ; dùng DI và `doReturn` đúng chỗ |
| Không có mock nào được inject vào SUT | Hiểu sai `@InjectMocks` hoặc quên extension | Dùng constructor injection; kiểm tra annotation lifecycle |
| Exception khi gọi method `void` | Dùng `when(voidMethod())` hoặc sai stubbing | `doThrow`/`doAnswer` và `verify` |
| `InvalidUseOfMatchersException` | Trộn literal với matcher | Dùng `eq(...)` và matcher nhất quán |
| Flaky khi chạy song song | Mock được stub/invoke giữa nhiều thread | Stub trước khi start; cô lập mock, chờ completion |
| Assertion xanh chỉ vì stub chính SUT | Spy/mocking đã chặn logic thật cần test | Chỉ mock dependency ngoài; gọi logic SUT thật |
| Lỗi mất sau `reset(spy)` nhưng tái xuất hiện | Reset che state/tương tác, không chữa gốc | Tạo fixture mới và sửa kiểu/spy/lifecycle |

## 18. Kiểm thử trường hợp đúng và sai một cách có chủ đích

Một bộ test giúp tránh tái phát gồm:

| Mục tiêu | Test được đề xuất | Điều được chứng minh |
| --- | --- | --- |
| Bảo vệ hợp đồng kiểu concrete | `wrong type doReturn` phải bị từ chối | Mockito bắt `String` cho method `int`/`Customer` |
| Không chạy method thật khi stub spy | `PriceCacheSpyTest` | `doReturn` tránh lookup thật lúc setup |
| Logic nghiệp vụ vẫn được test | `ReportBuilderTest` | SUT thật kết hợp số revision từ dependency |
| Không dùng raw generic | Stub typed `Customer` | Không có cast sai do raw value |
| Wrapper generic đúng nội dung | `Optional<Customer>` chứa `Customer` | Kết quả không chỉ có wrapper đúng class |
| Fixture annotation đúng lifecycle | `AnnotatedPriceCacheTest` | `@Spy` được khởi tạo bởi một cơ chế |
| Async không race lúc stubbing | `SafeAsyncMockTest` | Stub trước worker, chờ Future, rồi verify |

**Không nên đưa tất cả các test “cố ý ném WrongTypeOfReturnValue” vào suite nghiệp vụ dài hạn.** Chúng hữu ích để dạy và chẩn đoán Mockito API; trong ứng dụng thật, test nên bảo vệ **hành vi nghiệp vụ** và dữ liệu đi qua dependency. Việc thư viện tự kiểm tra kiểu không cần được kiểm thử lặp lại trong mọi service.

### Một unit test hoàn chỉnh, không cần spy

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class CustomerLabelBusinessTest {
    @Test
    void usesOnlyExpectedRemoteValue() {
        RemoteLookupPort remote = mock(RemoteLookupPort.class);
        when(remote.fetch("C-7")).thenReturn("Alice");

        CustomerLabelService service =
            new CustomerLabelService(remote);

        assertEquals("Customer: Alice", service.labelFor("C-7"));
        verify(remote).fetch("C-7");
    }
}
```

Nếu sau này implementation của `CustomerLabelService` đổi từ nối chuỗi trực tiếp sang formatter thuần túy, test vẫn có ý nghĩa vì nó kiểm tra **kết quả và một tương tác ranh giới**. Không cần `spy(service)`, `verifyNoMoreInteractions(remote)` hay một loạt mock của các helper nội bộ.

## 19. Checklist trước khi kết luận nguyên nhân

1. **Đã đọc chính xác tên method và kiểu trả về trong thông báo lỗi?**
2. **Giá trị stub đang có runtime type gì?** Có phải `String` thay `int`/`Customer`?
3. **Có dùng `doReturn(Object)` hoặc `Answer` khiến compiler không kiểm tra kiểu?**
4. **Có `when(spy.method())` làm method thật chạy trong lúc setup không?**
5. **Method thật của spy có gọi một mock khác trước khi stubbing kết thúc không?**
6. **Có đang spy chính SUT nên che logic cần kiểm tra không?**
7. **Generic có bị raw/unchecked hoặc wrapper chứa phần tử sai kiểu không?**
8. **Implementation generic có method bridge/return type cụ thể cần xem xét không?**
9. **Mockito đang chọn overload đúng theo kiểu đối số và matcher chưa?**
10. **`@Mock`/`@Spy` có được khởi tạo đúng một lần bởi extension hoặc `openMocks`?**
11. **Constructor của spy có khởi tạo tài nguyên thật hoặc để trạng thái thiếu không?**
12. **Có dùng `@InjectMocks` mà chưa biết chính xác dependency nào được tiêm không?**
13. **Có thread nào đang cấu hình và gọi cùng mock song song không?**
14. **Có mock dùng chung, `reset`, static scope chưa đóng hoặc executor còn sống không?**
15. **Sau khi sửa, test có gọi SUT thật và chỉ verify tương tác cần thiết không?**

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao `when(counter.count()).thenReturn("seven")` thường không biên dịch nhưng `doReturn("seven").when(counter).count()` có thể ném `WrongTypeOfReturnValue` tại runtime?

**Trả lời:** `thenReturn` gắn với return type của `count()` ngay trong kiểu generic của API, nên compiler từ chối `String`. `doReturn` nhận `Object` trước rồi Mockito mới kiểm tra kiểu tại lúc gắn stub.

**Câu 2.** Vì sao `when(spyCache.findVnd("SKU-404")).thenReturn(25_000)` có thể ném `IllegalStateException` ngay khi setup?

**Trả lời:** Vì đối số của `when(...)` phải được tính trước; method thật trên spy chạy và không tìm thấy SKU. `doReturn(25_000).when(spyCache).findVnd("SKU-404")` tránh chạy method thật khi stub.

**Câu 3.** Nếu `when(spyBuilder.build()).thenReturn("REPORT")` tạo một thông báo nhắc tới `RevisionPort.currentRevision()`, nên xem điều gì trước?

**Trả lời:** Kiểm tra liệu method thật `build()` đã chạy trong setup và gọi mock `RevisionPort` lồng bên trong không. Nếu cần chặn `build()`, dùng `doReturn` đúng kiểu; nếu cần test logic `build()`, chỉ mock `RevisionPort`.

**Câu 4.** Vì sao generic `Repository<Customer>` có thể gây `ClassCastException` thay vì `WrongTypeOfReturnValue`?

**Trả lời:** Method `T find(...)` có thể bị erasure thành trả `Object`. Raw stubbing có thể trả `String`, còn cast sang `Customer` do Java chèn sẽ thất bại khi sử dụng.

**Câu 5.** `doReturn(Optional.of("BAD")).when(finder).findCustomer(...)` chắc chắn bị Mockito từ chối vì `Optional<Customer>` không?

**Trả lời:** Không nên giả định vậy. Mockito có thể chỉ kiểm tra wrapper `Optional` ở runtime; phần tử `String` sai generic có thể làm `ClassCastException` khi ứng dụng lấy ra như `Customer`.

**Câu 6.** Dùng `@Spy` có ngăn constructor của `new RemoteLookup()` chạy thật không?

**Trả lời:** Không. Với `spy(new RemoteLookup())`, constructor đã chạy trước khi Mockito tạo spy. `doReturn` chỉ tránh chạy **method được stub** tại setup.

**Câu 7.** `@InjectMocks` có bảo đảm thực hiện bean resolution của Spring theo `@Qualifier` không?

**Trả lời:** Không. Đây là cơ chế Mockito cố gắng tiêm mock/spy vào target, không phải Spring container. Với unit test đơn giản, constructor injection tường minh dễ hiểu hơn.

**Câu 8.** Gặp lỗi chỉ khi chạy song song thì có nên lập tức sửa bằng `lenient()` hay `reset(mock)` không?

**Trả lời:** Không. Hãy kiểm tra việc stub/invoke cùng mock giữa thread, vòng đời fixture, resource và completion của worker. `lenient()`/`reset` không giải quyết nguyên nhân kiểu trả về sai hoặc race.

**Ghi nhớ:** `WrongTypeOfReturnValue` trước hết là **mismatch giữa giá trị stub/Answer và return type của invocation mà Mockito đang xử lý**. Với **spy**, `when(spy.method())` chạy method thật ngay trong setup, có thể chạm dependency khác và làm lỗi khó hiểu; khi phải spy, cân nhắc `doReturn(...).when(spy)` với giá trị đúng kiểu. Với **generic**, type erasure và bridge method có thể dời lỗi sang `ClassCastException` hoặc thay đổi vị trí kiểm tra; đừng dùng raw type hay cast unchecked để che sai dữ liệu. Cuối cùng, hãy kiểm tra **logic SUT thật**, mock dependency tại ranh giới, quản lý annotation/thread đúng vòng đời và chỉ verify hợp đồng có ý nghĩa để test Java không dễ vỡ khi refactor.
