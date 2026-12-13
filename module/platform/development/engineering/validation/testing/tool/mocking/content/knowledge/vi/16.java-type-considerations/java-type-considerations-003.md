# Default method của interface và việc gọi phần triển khai thật

## 1. Default method trong Java có ý nghĩa gì với Mockito?

Từ Java 8, một **interface** có thể khai báo phương thức `default` với **phần thân thực thi**. Nhờ đó, interface vừa mô tả hợp đồng vừa cung cấp một số hành vi chung cho các lớp triển khai. Khi viết unit test Java bằng Mockito, điểm cần nhớ là: **phương thức có phần thân thật không có nghĩa mock sẽ tự chạy phần thân ấy**.

Xét một interface dùng cho hệ thống đăng ký người dùng:

~~~java
interface CustomerDirectory {
    Optional<Customer> findByEmail(String normalizedEmail);

    default String normalize(String rawEmail) {
        return rawEmail.strip().toLowerCase(Locale.ROOT);
    }

    default boolean isRegistered(String rawEmail) {
        return findByEmail(normalize(rawEmail)).isPresent();
    }
}
~~~

`findByEmail(...)` là **phương thức abstract**, còn `normalize(...)` và `isRegistered(...)` là **default methods**. Một implementation thật có thể thừa hưởng hai phương thức mặc định; lúc đó chúng chạy logic chuẩn hóa địa chỉ email và tra cứu người dùng.

Nhưng nếu dùng:

~~~java
CustomerDirectory directory = mock(CustomerDirectory.class);
~~~

thì mock thông thường dùng câu trả lời mặc định của Mockito cho các lời gọi **chưa stub**:

- `directory.normalize(" LAN@EXAMPLE.COM ")` thường trả `null` vì kiểu trả về là `String`.
- `directory.isRegistered("lan@example.com")` trả `false` vì kiểu trả về là `boolean`.
- Mockito **không tự thực thi** mã chuẩn hóa hoặc đoạn gọi `findByEmail(...)` của default method.

Đây là điểm phân biệt quan trọng giữa **quy tắc ngôn ngữ Java** và **hành vi mock**. Để gọi phần triển khai thật của default method trên mock, ta cần yêu cầu Mockito làm điều đó một cách tường minh, hoặc chọn một kiểu test double có hành vi gọi thực.

## 2. Phân biệt abstract, default và static method của interface

| Loại phương thức | Ví dụ | Phần thân thực thi ở interface | Hành vi trên mock thông thường chưa stub |
| --- | --- | --- | --- |
| Abstract | `Optional<Customer> findByEmail(String email);` | Không | Mockito trả lời theo kiểu mặc định, chẳng hạn `Optional.empty()` với `Optional` phổ biến. |
| Default | `default String normalize(String email) { ... }` | Có | Thường **không gọi thân thật**; `String` có thể nhận `null`. |
| Default trả primitive | `default boolean isRegistered(String email) { ... }` | Có | Thường trả `false` thay vì chạy logic thật. |
| Static | `static boolean valid(String email) { ... }` | Có | Được gọi qua tên interface theo quy tắc Java; không phải lời gọi instance default method trên mock. |

Default method tham gia **dynamic dispatch** của Java: lớp triển khai có thể override nó; nếu không override, lời gọi trên instance thật sử dụng triển khai mặc định theo các quy tắc kế thừa interface.

Khi nhiều interface cung cấp default method có chữ ký xung đột, **Java yêu cầu lớp triển khai giải quyết xung đột**; Mockito không tự lựa chọn giữa hai triển khai mâu thuẫn. Trong một lớp cụ thể, có thể chỉ rõ triển khai của interface cha bằng cú pháp `InterfaceName.super.method()` khi quy tắc Java cho phép.

**Chú ý:** `thenCallRealMethod()` chỉ có ý nghĩa khi Mockito có **implementation thật để gọi**, chẳng hạn default method của interface hoặc phương thức concrete của class. Không thể yêu cầu gọi phần thân của một phương thức abstract vốn không có phần thân.

## 3. Ba cách làm cho default method chạy thật

Mockito cung cấp những lựa chọn khác nhau, tùy phạm vi mà test muốn dùng mã thật:

| Lựa chọn | Cú pháp minh họa | Phạm vi |
| --- | --- | --- |
| Bật một default method riêng | `when(mock.normalize(anyString())).thenCallRealMethod()` | Chỉ các lời gọi khớp stub của `normalize` chạy thật. |
| Cấu hình một phương thức bằng họ `do...when` | `doCallRealMethod().when(mock).normalize(anyString())` | Cũng gọi phần triển khai thật khi lời gọi khớp; không cần đánh giá real method trong giai đoạn stubbing. |
| Dùng default Answer gọi thực | `mock(CustomerDirectory.class, CALLS_REAL_METHODS)` | Những phương thức **có phần thân** chưa stub có thể chạy thật; phương thức abstract vẫn không có logic thật để gọi. |
| Dùng spy trên implementation | `spy(new InMemoryDirectory())` | Phần lớn phương thức chưa stub chạy trên đối tượng spy theo cơ chế partial mock. |

Nên dùng lựa chọn **hẹp nhất** đủ cho kịch bản. Nếu muốn kiểm tra logic của một default method, chỉ bật phương thức cần thiết trên mock rồi stub rõ phần phụ thuộc abstract. Nếu muốn kiểm tra phối hợp của một implementation có state, spy hoặc fake có thể phù hợp hơn, nhưng phải kiểm soát mọi tác động thật.

### `thenCallRealMethod()` và `doCallRealMethod()` không phải lúc nào cũng như nhau

Với **mock thuần**, cú pháp `when(mock.defaultMethod(...)).thenCallRealMethod()` thường dễ đọc vì mock chưa stub không gọi phần thân thật trong giai đoạn cấu hình. Với **spy**, biểu thức bên trong `when(...)` có thể **gọi thật ngay khi thiết lập stub**, gây thay đổi trạng thái, exception hoặc I/O ngoài ý muốn. Trong trường hợp đó, ưu tiên:

~~~java
doCallRealMethod().when(spyObject).method(arguments);
~~~

Hãy phân biệt **thời điểm cấu hình stubbing** với **thời điểm lời gọi khớp thực sự xảy ra**. `doCallRealMethod` không thực thi phương thức thật chỉ vì dòng thiết lập được chạy; phương thức thật được thực hiện khi có lời gọi phù hợp.

## 4. Ví dụ hoàn chỉnh: mặc định Java và hành vi thật trên mock

Ta xây dựng một `RegistrationService` đơn giản. Nó quyết định email còn có thể đăng ký hay không dựa trên `CustomerDirectory.isRegistered(...)`. Service được kiểm thử là **đối tượng thật**; đối tượng directory có thể là mock, mock được cấu hình gọi thực, hoặc spy.

Ví dụ sử dụng **Java 17**, JUnit Jupiter và Mockito. Trong dự án Maven có test runner hỗ trợ JUnit Platform, dependency kiểm thử có thể khai báo:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <version>5.15.2</version>
    <scope>test</scope>
</dependency>
~~~

Đây chỉ là một bộ phiên bản minh họa, không hàm ý phiên bản mới nhất. Dự án thật cần dùng các phiên bản do build quản lý và plugin Surefire hoặc Gradle tương thích JUnit Jupiter.

Tạo file `src/test/java/demo/InterfaceDefaultMethodTest.java`:

~~~java
package demo;

import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class InterfaceDefaultMethodTest {

    record Customer(String email) {}

    interface CustomerDirectory {
        // Abstract: chỉ là hợp đồng, không có thân phương thức.
        Optional<Customer> findByEmail(String normalizedEmail);

        default String normalize(String rawEmail) {
            Objects.requireNonNull(rawEmail, "rawEmail");
            return rawEmail.strip().toLowerCase(Locale.ROOT);
        }

        default boolean isRegistered(String rawEmail) {
            String normalized = normalize(rawEmail);
            return findByEmail(normalized).isPresent();
        }
    }

    static final class RegistrationService {
        private final CustomerDirectory customers;

        RegistrationService(CustomerDirectory customers) {
            this.customers = customers;
        }

        boolean canRegister(String rawEmail) {
            return !customers.isRegistered(rawEmail);
        }
    }

    static final class InMemoryDirectory implements CustomerDirectory {
        private final Map<String, Customer> customers = new HashMap<>();

        void put(Customer customer) {
            customers.put(customer.email(), customer);
        }

        @Override
        public Optional<Customer> findByEmail(String normalizedEmail) {
            return Optional.ofNullable(customers.get(normalizedEmail));
        }
        // Hai default methods của interface được thừa hưởng.
    }

    @Mock
    CustomerDirectory directory;

    @Test
    void plainMockDoesNotExecuteDefaultMethodBodies() {
        assertNull(directory.normalize(" LAN@EXAMPLE.COM "));
        assertFalse(directory.isRegistered(" LAN@EXAMPLE.COM "));

        // Đây là phép mô tả mock, không phải kiểm tra nghiệp vụ.
        RegistrationService service = new RegistrationService(directory);
        assertTrue(service.canRegister(" LAN@EXAMPLE.COM "));
    }

    @Test
    void thenCallRealMethodUsesNestedDefaultsAndStubbedAbstractMethod() {
        // Cần bật cả default normalize và isRegistered.
        when(directory.normalize(anyString()))
            .thenCallRealMethod();
        when(directory.isRegistered(anyString()))
            .thenCallRealMethod();

        // Phương thức abstract không thể tự chạy thật trên mock này.
        when(directory.findByEmail("lan@example.com"))
            .thenReturn(Optional.of(new Customer("lan@example.com")));

        RegistrationService service = new RegistrationService(directory);

        assertFalse(service.canRegister(" LAN@EXAMPLE.COM "));
        verify(directory).isRegistered(" LAN@EXAMPLE.COM ");
        verify(directory).normalize(" LAN@EXAMPLE.COM ");
        verify(directory).findByEmail("lan@example.com");
    }

    @Test
    void doCallRealMethodEnablesOneDefaultMethod() {
        doCallRealMethod()
            .when(directory).normalize(anyString());

        assertEquals("lan@example.com",
            directory.normalize(" LAN@EXAMPLE.COM "));

        verify(directory).normalize(" LAN@EXAMPLE.COM ");
    }

    @Test
    void callsRealMethodsRunsUnstubbedDefaultImplementations() {
        CustomerDirectory defaultAware =
            mock(CustomerDirectory.class, CALLS_REAL_METHODS);

        doReturn(Optional.of(new Customer("lan@example.com")))
            .when(defaultAware).findByEmail("lan@example.com");

        RegistrationService service =
            new RegistrationService(defaultAware);

        assertFalse(service.canRegister(" LAN@EXAMPLE.COM "));
        verify(defaultAware).normalize(" LAN@EXAMPLE.COM ");
        verify(defaultAware).findByEmail("lan@example.com");
    }

    @Test
    void spyUsesRealDefaultsButCanOverrideOneDependency() {
        InMemoryDirectory original = new InMemoryDirectory();
        original.put(new Customer("lan@example.com"));
        InMemoryDirectory observed = spy(original);

        RegistrationService service = new RegistrationService(observed);
        assertFalse(service.canRegister(" LAN@EXAMPLE.COM "));

        // Trên spy, ưu tiên doReturn khi thay hành vi có state.
        doReturn(Optional.empty())
            .when(observed).findByEmail("lan@example.com");

        assertTrue(service.canRegister(" LAN@EXAMPLE.COM "));
        verify(observed, times(2)).findByEmail("lan@example.com");
    }
}
~~~

**Các test độc lập** theo vòng đời JUnit Jupiter mặc định. MockitoExtension khởi tạo field `@Mock CustomerDirectory directory` cho các test sử dụng nó. Test tạo `defaultAware` hoặc spy riêng không dựa vào một mock từ test trước đó.

Khi dự án Maven đã có Surefire hỗ trợ JUnit Jupiter, chạy:

~~~powershell
mvn -Dtest=InterfaceDefaultMethodTest test
~~~

Kết quả kỳ vọng của ví dụ là **5 test, 0 failures, 0 errors**. Đây là dự đoán từ mã minh họa; chưa phải kết quả build đã chạy trong workspace.

## 5. Vì sao phải bật cả hai default methods khi chúng gọi lẫn nhau?

Trong ví dụ trên, `isRegistered(...)` gọi `normalize(...)` và `findByEmail(...)` qua chính đối tượng hiện tại:

~~~java
default boolean isRegistered(String rawEmail) {
    String normalized = normalize(rawEmail);
    return findByEmail(normalized).isPresent();
}
~~~

Khi chạy phần thân thật của `isRegistered(...)` **trên một Mockito mock**, những lời gọi lồng bên trong vẫn đi qua cơ chế dispatch của mock. Mockito **không tự bật phần thân thật của `normalize(...)`** chỉ vì nó được gọi từ một default method đang chạy thật.

Nếu chỉ stub:

~~~java
when(directory.isRegistered(anyString())).thenCallRealMethod();
~~~

thì `normalize(...)` có thể vẫn trả `null` trên mock thường; `findByEmail(null)` có thể dùng câu trả lời mặc định hoặc một stub ngoài dự định. Kết quả dễ trở thành `false` hoặc gây lỗi ở chỗ khác, không còn kiểm tra đúng quy tắc chuẩn hóa email.

Để bảo đảm giả định trong test, cần xử lý **toàn bộ các điểm thực sự ảnh hưởng đến quyết định**:

~~~java
when(directory.normalize(anyString())).thenCallRealMethod();
when(directory.isRegistered(anyString())).thenCallRealMethod();
when(directory.findByEmail("lan@example.com"))
    .thenReturn(Optional.of(new Customer("lan@example.com")));
~~~

Không phải method nào cũng phải gọi thật. Ví dụ, `findByEmail(...)` là phương thức abstract, nên **stub kết quả có chủ đích** thay vì gọi phần thân không tồn tại. Cách viết này cũng khiến người đọc test nhìn thấy rõ dữ liệu giả lập và hành vi của phần mã thật.

### `CALLS_REAL_METHODS` giải quyết điều gì?

Khi tạo:

~~~java
CustomerDirectory directory =
    mock(CustomerDirectory.class, CALLS_REAL_METHODS);
~~~

những default methods **chưa stub** như `normalize` và `isRegistered` có thể chạy implementation thật một cách nhất quán mà không cần bật từng phương thức. Tuy nhiên `findByEmail` vẫn abstract; Mockito sẽ dùng cơ chế trả lời mặc định cho loại này nếu không có stub, chẳng hạn trả `Optional.empty()` với `Optional` phổ biến.

**Không suy ra rằng `CALLS_REAL_METHODS` biến interface mock thành một repository thật.** Nó không tự truy cập database, không khởi tạo implementation của phương thức abstract và không xác nhận dữ liệu thực tế. Khi một kết quả abstract quyết định nhánh nghiệp vụ, cần stub rõ ràng hoặc dùng fake/adapter thật ở cấp test phù hợp.

## 6. `thenCallRealMethod` và `doCallRealMethod`: chọn cú pháp nào?

Với default method, hai cú pháp có thể tạo cùng kết quả khi lời gọi phù hợp:

~~~java
// Trên mock thông thường: rõ ý định chạy default method.
when(directory.normalize(anyString()))
    .thenCallRealMethod();
~~~

~~~java
// Cách thiết lập theo họ do...when:
doCallRealMethod()
    .when(directory).normalize(anyString());
~~~

Điểm khác nhau nằm ở cách **đánh giá lời gọi trong bước stubbing**. Với mock thường dùng `RETURNS_DEFAULTS`, `when(...)` không chạy default body khi dựng stub. Nhưng với spy hoặc mock đã dùng `CALLS_REAL_METHODS`, `when(target.normalize(anyString()))` **có thể chạy phần thân thật ngay trong bước Arrange**.

Trong ví dụ `normalize(...)`, lời gọi thật với dữ liệu giả từ matcher có thể trả kết quả không phản ánh email hợp lệ; ở những default method khác, nó có thể ném exception, thay đổi state hoặc gọi I/O. Do đó, khi test **không muốn chạy thật trong lúc cấu hình**, ưu tiên `doCallRealMethod(...)`, hoặc `doReturn(...)` nếu muốn thay kết quả.

Lưu ý:

- `thenCallRealMethod()` không tạo phần thân cho phương thức abstract.
- `doCallRealMethod()` cũng không tạo phần thân cho phương thức abstract.
- Một spy với phương thức chưa stub **đã thường gọi thật**; thêm `doCallRealMethod` không phải lúc nào cũng cần thiết.
- Nếu test chỉ cần một kết quả được kiểm soát, dùng `thenReturn(...)` trên mock thường hoặc `doReturn(...)` trên spy thay vì chạy mã thật không cần thiết.

## 7. Spy của implementation: phần thật nào được gọi?

Khi tạo `spy(new InMemoryDirectory())`, các phương thức chưa stub được xử lý như partial mock. Nếu `InMemoryDirectory` không override `normalize` và `isRegistered`, chúng sẽ sử dụng **default implementations kế thừa từ `CustomerDirectory`**. Nếu một lớp triển khai override default method, lời gọi thật trên spy sử dụng **triển khai được chọn theo dispatch của Java**, không cưỡng ép gọi phần thân default ở interface.

Ví dụ:

~~~java
class DirectoryWithOverride implements CustomerDirectory {
    @Override
    public Optional<Customer> findByEmail(String email) {
        return Optional.empty();
    }

    @Override
    public String normalize(String email) {
        return "custom:" + email.strip();
    }
}
~~~

Nếu spy một instance `DirectoryWithOverride` rồi gọi `normalize(...)` chưa stub, kết quả đến từ **override của class**, không phải `CustomerDirectory.normalize(...)`. Đây là quy tắc đa hình của Java. Đừng mặc định gọi “real method” luôn có nghĩa là “chạy default method gốc của interface”.

Một lưu ý khác: Mockito spy có thể **sao chép trạng thái đối tượng lúc tạo spy**, không phải luôn ủy quyền trực tiếp về đúng instance ban đầu. Sau khi `spy(original)`, hãy thao tác và assert trên spy mà service thật đang nhận, đừng giả định các thay đổi tiếp theo trên `original` tự đồng bộ với spy.

Với implementation chứa network client, file hoặc transaction, những phương thức chưa stub trên spy vẫn có thể gọi hạ tầng thật. Cách an toàn hơn thường là giữ **service thật** và mock các **cổng phụ thuộc**; chỉ dùng spy nếu thực sự cần kiểm tra một phần implementation.

## 8. Kiểm chứng đúng hành vi, đừng khóa test vào mọi lời gọi nội bộ

Khi đang kiểm thử `RegistrationService.canRegister(...)`, kết quả nghiệp vụ có ý nghĩa là:

~~~java
assertFalse(service.canRegister(" LAN@EXAMPLE.COM "));
~~~

Nếu kịch bản yêu cầu chắc chắn email đã được chuẩn hóa trước khi tìm kiếm, một verification ở ranh giới tra cứu cũng hợp lý:

~~~java
verify(directory).findByEmail("lan@example.com");
~~~

Tuy nhiên, **không phải mọi default method call đều phải được verify**. Nếu `isRegistered` đổi cách triển khai bằng cách gọi một helper static khác nhưng vẫn truy vấn cùng email chuẩn hóa và trả cùng kết quả, test không nên vỡ chỉ vì helper nội bộ đổi tên.

Đối với lời gọi có nhiều tham số, nếu dùng argument matcher cho một đối số thì mọi đối số của **cùng lời gọi** phải dùng matcher. Với dữ liệu phức tạp cần kiểm tra nhiều trường, `ArgumentCaptor` có thể lấy tham số được service truyền để so sánh qua assertion rõ ràng. Nhưng với một chuỗi cụ thể như `"lan@example.com"`, verification bằng literal thường dễ hiểu nhất.

Các câu kiểm tra như `verifyNoMoreInteractions(directory)` có thể làm test giòn: default methods gọi lẫn nhau tạo ra các tương tác bổ sung trên mock. Chỉ áp đặt “không còn tương tác nào khác” khi đó là một cam kết hợp đồng thực sự, không phải để đếm hết mọi bước cài đặt.

## 9. Một số lỗi và hiểu nhầm thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Default method trả `null`/`false` không như mã thật | Mock thông thường dùng giá trị trả về mặc định cho lời gọi chưa stub. | Chọn `thenCallRealMethod`, `doCallRealMethod` hoặc `CALLS_REAL_METHODS` có chủ đích. |
| Default method ngoài chạy thật nhưng kết quả vẫn sai | Một default method bên trong hoặc phương thức abstract vẫn bị mock trả mặc định. | Stub/bật đúng các lời gọi lồng bên trong ảnh hưởng nghiệp vụ. |
| Lỗi khi cố gọi thực method abstract | Phương thức không có phần thân để thực thi. | Dùng `thenReturn/doReturn`, fake có implementation, hoặc adapter thật khi phù hợp. |
| Exception xuất hiện ngay ở `when(spy.method())` | Spy đã chạy implementation thật trong bước cấu hình. | Dùng `doReturn` hoặc `doCallRealMethod` theo ý định. |
| Stub không áp dụng với email khác | Đối số không khớp điều kiện đã stub. | Dùng giá trị cụ thể hay matcher phù hợp; tránh vô tình tạo giả định quá rộng. |
| `UnnecessaryStubbingException` trong MockitoExtension | Có stub không được dùng trong test, hoặc luồng chạy không như dự kiến. | Giữ stub trong test thực sự cần, loại bỏ setup dư. |
| Spy trả kết quả khác implementation ban đầu | State của spy không đồng bộ với object gốc hoặc một phương thức bị stub. | Inject đúng spy, kiểm tra state và ranh giới thực/giả. |
| Test pass nhưng database thật sai | Mock chỉ chứng minh cách service dùng các câu trả lời đã cấu hình. | Bổ sung contract test hoặc integration test cho repository/adapter thực tế. |

### Vì sao không nên dùng default method để che mọi logic nghiệp vụ?

Một default method nhỏ dùng để chuẩn hóa hoặc điều phối đơn giản có thể hợp lý. Nếu nó bắt đầu chứa nhiều nhánh, tự mở kết nối hoặc điều khiển transaction, việc vừa mock abstract dependencies vừa gọi thực default method sẽ trở nên khó hiểu. Cân nhắc tách phần logic phức tạp sang một **class/service có dependency được inject**, rồi kiểm thử class đó như đối tượng thật.

Default method của interface là đặc điểm của **Java type system**; Mockito chỉ cung cấp các chế độ để điều khiển nó trong test. Việc chọn mock, stub, spy hay fake cần xuất phát từ hợp đồng cần chứng minh, không phải do API Mockito nào có cú pháp ngắn hơn.

## 10. Bài luyện tập tự kiểm tra

Từ `InterfaceDefaultMethodTest` ở phần 4, hãy thử từng trường hợp trong các test độc lập:

1. **Quan sát mock thường:** gọi `directory.normalize(" LAN@EXAMPLE.COM ")` mà không stub và dự đoán kết quả. So sánh với mã default thật để giải thích vì sao hai hành vi khác nhau.
2. **Chỉ bật một default method:** bật `isRegistered` bằng `thenCallRealMethod` nhưng chưa bật `normalize`, sau đó kiểm tra kết quả và lời gọi tra cứu. Giải thích nguy cơ truyền `null` làm đầu vào cho phương thức abstract.
3. **Bật đủ chuỗi:** dùng `doCallRealMethod` cho cả `normalize` và `isRegistered`, stub `findByEmail("lan@example.com")` trả `Optional.of(customer)` rồi xác nhận `canRegister(...)` là `false`.
4. **Đổi Answer chung:** tạo mock qua `CALLS_REAL_METHODS`, không stub `findByEmail` và quan sát kết quả mặc định. Sau đó stub cho một email đã tồn tại; so sánh nhánh nghiệp vụ trước và sau stubbing.
5. **Thử override của class:** tạo `DirectoryWithOverride` và spy nó, gọi `normalize(...)`. So sánh kết quả với default implementation của interface.
6. **Kiểm tra tránh test giòn:** bỏ những verification chỉ xác nhận helper nội bộ không thuộc hợp đồng, giữ assertion đầu ra và lời gọi tra cứu bằng email đã chuẩn hóa.

**Tiêu chí hoàn thành:** người học phân biệt được **default method có thân thật ở Java** với **hành vi trả lời mặc định của Mockito mock**, biết kích hoạt phần triển khai thật bằng `thenCallRealMethod`/`doCallRealMethod` hoặc `CALLS_REAL_METHODS`, và hiểu vì sao một default method gọi các phương thức abstract/default khác vẫn cần thiết lập test double tương ứng.

**Ghi nhớ:** **default method không tự động được thực thi trên Mockito mock thông thường**. Khi thực sự cần kiểm thử mã mặc định của interface, hãy chỉ rõ phương thức được gọi thật, stub các phụ thuộc abstract có dữ liệu nghiệp vụ, rồi assert kết quả hoặc tương tác quan trọng. Với spy và `CALLS_REAL_METHODS`, luôn cân nhắc tác động của mã thật, trạng thái và khả năng test dễ vỡ khi refactor.
