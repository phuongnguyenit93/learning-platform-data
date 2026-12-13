# mockingDetails để kiểm tra mock, spy và thông tin tương tác

## 1. Vì sao cần quan sát bên trong một Mockito mock?

Khi viết unit test Java, Mockito cho phép cô lập repository, HTTP client hoặc các dependency có tác động ngoài. Ta thường làm ba việc:

~~~java
when(repository.findById("P-10")).thenReturn(product);

Product actual = service.load("P-10");

assertEquals(product, actual);
verify(repository).findById("P-10");
~~~

Đây là luồng **Arrange – Act – Assert** nên được ưu tiên. Service thật chạy logic nghiệp vụ, còn test dùng stubbing và verification có chọn lọc để bảo vệ hành vi.

Nhưng khi test thất bại hoặc đối tượng phụ thuộc được tạo qua nhiều factory, đôi khi người viết cần kiểm tra:

- Đối tượng đang giữ thực sự là **Mockito mock**, **Mockito spy** hay object Java thật?
- Mock đã nhận những lời gọi nào và với đối số gì?
- Những câu khai báo stubbing nào đã được tạo, và câu nào được sử dụng?
- Mock được tạo cho kiểu nào, có tên nhận diện gì?
- Có thể xem một báo cáo chẩn đoán ngắn về lịch sử tương tác không?

Mockito cung cấp API `Mockito.mockingDetails(object)` để hỗ trợ. Nó trả về một đối tượng `org.mockito.MockingDetails` chứa thông tin về object do Mockito quản lý.

~~~java
MockingDetails details = Mockito.mockingDetails(repository);

boolean isMock = details.isMock();
boolean isSpy = details.isSpy();
~~~

Trong chương **Cấu hình nâng cao** của module thực hành **test double và Mockito**, bài này giúp đọc đúng metadata mà không biến chi tiết nội bộ của công cụ test thành yêu cầu nghiệp vụ. `mockingDetails` là một **công cụ quan sát và gỡ lỗi**, không phải sự thay thế cho `verify`, `ArgumentCaptor`, strict stubbing hay kiểm thử với phụ thuộc thật.

## 2. Tổng quan các API của `MockingDetails`

| API | Trả lời câu hỏi | Cách sử dụng |
| --- | --- | --- |
| `isMock()` | Đây có phải object do Mockito mock không? | Phân biệt object thật với mock/spy. |
| `isSpy()` | Đây có phải Mockito spy không? | Điều tra trường hợp method chưa stub chạy logic thật. |
| `getInvocations()` | Mock đã nhận những lời gọi nào? | Xem method, đối số, vị trí và metadata verification. |
| `getStubbings()` | Test đã khai báo những stubbing nào? | Tìm stub không được dùng hoặc stub áp dụng sai nhánh. |
| `getMockCreationSettings()` | Mock đã được tạo với cấu hình nào? | Xem kiểu, tên, default answer hoặc thiết lập tạo mock. |
| `printInvocations()` | Có thể đọc một bản mô tả tương tác không? | In chẩn đoán tạm thời thay vì tự duyệt toàn bộ invocation. |

Sơ đồ phân loại:

~~~text
                   mockingDetails(object)
                            |
                   +--------+--------+
                   |                 |
                isMock()          isSpy()
                   |                 |
            Mockito quản lý?     Spy hay không?
                   |
              Nếu là mock/spy
                   |
        +----------+-----------+
        |                      |
   getInvocations()       getStubbings()
   Lời gọi được ghi       Hành vi được stub
        |                      |
   method, args,          khai báo khi nào,
   location, verified     wasUsed(), strictness
~~~

**Lưu ý:** những thao tác lấy lịch sử và cấu hình được thiết kế cho **Mockito mock/spy**. Nếu object là instance Java thật, có thể dùng `isMock()`/`isSpy()` để nhận diện, nhưng không nên giả định nó có lịch sử invocation của Mockito.

## 3. Phân biệt mock, spy và object thật

Giả sử có lớp Java thuần:

~~~java
class PriceFormatter {
    String display(long cents) {
        return "VND " + cents;
    }
}
~~~

Ta có ba object:

~~~java
PriceFormatter real = new PriceFormatter();
PriceFormatter mocked = mock(PriceFormatter.class);
PriceFormatter spied = spy(new PriceFormatter());

assertFalse(mockingDetails(real).isMock());
assertFalse(mockingDetails(real).isSpy());

assertTrue(mockingDetails(mocked).isMock());
assertFalse(mockingDetails(mocked).isSpy());

assertTrue(mockingDetails(spied).isMock());
assertTrue(mockingDetails(spied).isSpy());
~~~

| Đối tượng | `isMock()` | `isSpy()` | Hành vi method chưa stub |
| --- | --- | --- | --- |
| `new PriceFormatter()` | `false` | `false` | Chạy code thật. |
| `mock(PriceFormatter.class)` | `true` | `false` | Thường dùng đáp án mặc định Mockito. |
| `spy(new PriceFormatter())` | `true` | `true` | Thường gọi phương thức thật. |

**Spy cũng là một mock theo nghĩa Mockito quản lý nó**, do đó `isMock()` và `isSpy()` cùng trả `true` trên spy thông thường.

Một **fake in-memory** do chính ứng dụng viết, ví dụ repository dùng `Map`, có thể là object Java thật và cho `isMock() == false`. Các khái niệm *mock, stub, fake, spy* mô tả vai trò của test double; hai phương thức trên chỉ cho biết **cơ chế Mockito** chứ không tự phân loại tất cả test double.

### Vì sao cần nhận diện spy?

Giả sử một test bất ngờ gửi HTTP thật. Nguyên nhân có thể là dependency đã được tạo bằng `spy(realClient)` thay vì `mock(Client.class)`. Trên spy, method chưa stub có thể chạy thật.

Đừng dùng `isSpy()` như một lá chắn tuyệt đối: một dependency được inject nhầm vẫn có thể gọi HTTP ở nơi khác. Hãy kiểm tra **service dùng đúng instance nào**, và giữ I/O thật trong integration test khi thích hợp.

## 4. `getInvocations()`: xem những lời gọi thực tế

`getInvocations()` trả một collection của `org.mockito.invocation.Invocation`.

~~~java
repository.findById("P-1");
repository.save(new Product("P-1", 149_000L));

MockingDetails details = mockingDetails(repository);

for (Invocation call : details.getInvocations()) {
    String method = call.getMethod().getName();
    Object[] args = call.getArguments();
    System.out.println(method + ": " + Arrays.toString(args));
}
~~~

Các kiểu `Product`, `repository` sẽ được định nghĩa ở ví dụ hoàn chỉnh trong phần 8. Đoạn rút gọn trên cần import `org.mockito.MockingDetails`, `org.mockito.invocation.Invocation` và `java.util.Arrays`.

Metadata hữu ích của một invocation:

| API | Ý nghĩa | Điều không nên suy diễn |
| --- | --- | --- |
| `getMethod()` | Phương thức Java được gọi. | Không nói kết quả nghiệp vụ đúng. |
| `getArguments()` | Đối số của lời gọi mà Mockito ghi nhận. | Không chứng minh repository thật xử lý thành công. |
| `getMock()` | Chính mock instance nhận lời gọi. | Không chứng minh cả ứng dụng được inject đúng. |
| `getLocation()` | Vị trí trong code hữu ích khi điều tra. | Không dùng đường dẫn/số dòng làm assertion ổn định. |
| `isVerified()` | Lời gọi đã được Mockito đánh dấu verified hay chưa. | Không đồng nghĩa dữ liệu đã được “xác nhận” ở cấp nghiệp vụ. |
| `getSequenceNumber()` | Thông tin thứ tự Mockito ghi nhận. | Không tự chứng minh quan hệ happens-before hay thứ tự completion giữa các thread. |

**Giới hạn quan trọng:** `getInvocations()` phản ánh lịch sử **trên một mock cụ thể**. Nếu có hai repository cùng interface, lịch sử của mock A không tự bao gồm những lời gọi đến mock B.

Không nên đưa một assertion `getInvocations().size() == 17` vào mọi test nếu 17 chỉ là số thao tác nội bộ. Thường nên dùng:

~~~java
verify(repository).findById("P-1");
verify(repository).save(expectedProduct);
~~~

Khi mục tiêu là so sánh payload phức tạp, `ArgumentCaptor` thường rõ ý nghĩa hơn việc tự duyệt mọi invocation.

## 5. `getStubbings()` và `Stubbing.wasUsed()`

Stubbing là **quy tắc phản hồi** được test khai báo:

~~~java
when(repository.findById("P-2"))
    .thenReturn(new Product("P-2", 220_000L));
~~~

Nó khác với lời gọi nghiệp vụ `service.load("P-2")`. Khi service thực sự gọi mock với đối số phù hợp, Mockito sử dụng stub tương ứng.

`getStubbings()` trả những `org.mockito.stubbing.Stubbing` đã được cấu hình. Các API hữu ích gồm:

- `getInvocation()`: lời gọi mẫu dùng để thiết lập stub.
- `wasUsed()`: có ít nhất một lời gọi thực tế dùng stub đó hay chưa.
- `getStrictness()`: metadata về strictness của stubbing trong các phiên bản Mockito hỗ trợ.

Ví dụ:

~~~java
when(repository.findById("P-2")).thenReturn(product);
assertEquals(product, service.load("P-2"));

for (Stubbing stubbing :
        mockingDetails(repository).getStubbings()) {
    assertTrue(stubbing.wasUsed());
    assertEquals(
        "findById",
        stubbing.getInvocation().getMethod().getName());
}
~~~

### `wasUsed()` khác `verify(...)` ở điểm nào?

| Kiểm tra | Câu hỏi được trả lời |
| --- | --- |
| `stubbing.wasUsed()` | Có lời gọi nào đã sử dụng câu trả lời stub này chưa? |
| `verify(repository).findById("P-2")` | Một tương tác cụ thể đã xảy ra theo tiêu chí verification chưa? |
| `assertEquals(expected, actual)` | Kết quả service trả ra có đúng hợp đồng không? |

Một stub được dùng **không bảo đảm** service đã đưa ra quyết định đúng. Service có thể gọi mock đúng ID nhưng trả nhầm dữ liệu, không xử lý ngoại lệ hoặc bỏ qua validation. Vì vậy không nên chỉ dựa vào `wasUsed()` để kết luận test nghiệp vụ pass.

### Stub chưa dùng và `UnnecessaryStubbingException`

Trong test dùng `MockitoExtension` với chế độ strict stubbing, một stub được khai báo nhưng không dùng có thể khiến test thất bại ở cuối vòng đời:

~~~java
when(repository.findById("P-9")).thenReturn(product);

// Không gọi service.load("P-9").
// Với strict stubbing, stub này có thể gây
// UnnecessaryStubbingException.
~~~

Đây là ví dụ **cố ý sai**. Cách xử lý thông thường là **xóa stub thừa**, chuyển nó về đúng test hoặc sửa kỳ vọng về nhánh nghiệp vụ. Không gọi mock giả tạo một lần để biến `wasUsed()` thành true.

Khi cần nghiên cứu riêng trạng thái của một stub chưa dùng, test chẩn đoán có thể khai báo **chính stub đó** dưới dạng `lenient()`, rồi xem `wasUsed() == false`. Đây là ngoại lệ hẹp để minh họa API, không phải thói quen nên dùng cho mọi stub.

## 6. `getMockCreationSettings()`: metadata cấu hình tạo mock

Ta có thể tạo một mock với tên rõ ràng:

~~~java
ProductRepository named = mock(
    ProductRepository.class,
    withSettings().name("primaryRepository"));

MockingDetails details = mockingDetails(named);

assertEquals(
    ProductRepository.class,
    details.getMockCreationSettings().getTypeToMock());
assertEquals(
    "primaryRepository",
    details.getMockCreationSettings().getMockName().toString());
~~~

Metadata tạo mock có thể bao gồm kiểu được mock, tên, default answer, interfaces bổ sung hoặc các tùy chọn liên quan. Tên có ích khi test có nhiều mock cùng interface và cần đọc thông báo lỗi.

**Không ràng buộc vào tên tự sinh của Mockito.** Khi không gọi `withSettings().name(...)`, tên mặc định có thể phụ thuộc cách tạo mock và phiên bản thư viện. Nếu cần biết service đã gọi **instance nào**, dùng `verify` hoặc `getMock()` trên đúng instance thay vì suy luận chỉ từ tên hiển thị.

Metadata cũng không chứng minh Spring `ApplicationContext` đã dùng mock này. Với service do Spring tạo, cần kiểm tra cơ chế injection/bean replacement đúng cấp độ, không chỉ `getTypeToMock()`.

## 7. `printInvocations()` là báo cáo chẩn đoán, không phải hợp đồng

~~~java
repository.findById("P-3");

String report =
    mockingDetails(repository).printInvocations();

System.out.println(report);
~~~

Bản báo cáo có thể giúp nhìn nhanh các lời gọi, stubbing và thông tin liên quan. Khi gặp `Wanted but not invoked` hoặc đối số không khớp, đây là một cách chẩn đoán bổ sung trước khi sửa test.

**Không snapshot toàn bộ output làm assertion** vì cách trình bày, tên mock, vị trí code hoặc số dòng có thể thay đổi. Nếu muốn có một test minh họa, chỉ nên kiểm tra những đặc trưng tối thiểu, chẳng hạn chuỗi có tên method đã gọi.

**Chú ý dữ liệu nhạy cảm:** đối số invocation có thể chứa token, email, thông tin giao dịch hoặc nội dung request. Đừng in nguyên văn `printInvocations()` ra log CI công khai nếu không có cơ chế che dữ liệu phù hợp.

## 8. Ví dụ hoàn chỉnh Java 17, JUnit Jupiter và Mockito

Ví dụ sau gồm service thật có repository mock, một class dễ dùng làm spy, và các test introspection độc lập.

### 8.1. Dependency Maven minh họa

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

Đây là các phiên bản **minh họa được ghim**, không phải khẳng định phiên bản mới nhất. Dự án cần test runner hỗ trợ JUnit Jupiter; không cần Spring hay database.

### 8.2. File test tự chứa

Tạo `src/test/java/demo/MockingDetailsInspectionTest.java`:

~~~java
package demo;

import java.util.Collection;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.MockingDetails;
import org.mockito.invocation.Invocation;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.stubbing.Stubbing;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class MockingDetailsInspectionTest {

    record Product(String id, long priceCents) {}

    interface ProductRepository {
        Product findById(String id);
        void save(Product product);
    }

    static final class CatalogService {
        private final ProductRepository repository;

        CatalogService(ProductRepository repository) {
            this.repository = repository;
        }

        Product load(String id) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException(
                    "ID sản phẩm không hợp lệ");
            }
            return repository.findById(id);
        }

        void persist(Product product) {
            if (product == null) {
                throw new IllegalArgumentException(
                    "Sản phẩm không hợp lệ");
            }
            repository.save(product);
        }
    }

    static class PriceFormatter {
        String display(long cents) {
            return "VND " + cents;
        }
    }

    @Mock
    ProductRepository repository;

    @Test
    void identifiesRealObjectMockAndSpy() {
        PriceFormatter real = new PriceFormatter();
        PriceFormatter ordinaryMock = mock(PriceFormatter.class);
        PriceFormatter formatterSpy = spy(new PriceFormatter());

        assertFalse(mockingDetails(real).isMock());
        assertFalse(mockingDetails(real).isSpy());

        assertTrue(mockingDetails(ordinaryMock).isMock());
        assertFalse(mockingDetails(ordinaryMock).isSpy());

        // Spy cũng là một Mockito mock.
        assertTrue(mockingDetails(formatterSpy).isMock());
        assertTrue(mockingDetails(formatterSpy).isSpy());
    }

    @Test
    void collectsRecordedMethodCallsAndArguments() {
        Product toSave = new Product("P-1", 149_000L);
        CatalogService service = new CatalogService(repository);

        // Không cần stub: chỉ quan sát lời gọi trên mock.
        assertNull(service.load("P-1"));
        service.persist(toSave);

        MockingDetails details = mockingDetails(repository);
        Collection<Invocation> calls = details.getInvocations();

        assertEquals(2, calls.size());

        Invocation lookup = calls.stream()
            .filter(inv -> inv.getMethod().getName()
                .equals("findById"))
            .findFirst()
            .orElseThrow();

        assertSame(repository, lookup.getMock());
        assertEquals("P-1", lookup.getArguments()[0]);

        Invocation saveCall = calls.stream()
            .filter(inv -> inv.getMethod().getName()
                .equals("save"))
            .findFirst()
            .orElseThrow();

        assertEquals(toSave, saveCall.getArguments()[0]);

        // Hợp đồng vẫn nên diễn đạt bằng verify.
        verify(repository).findById("P-1");
        verify(repository).save(toSave);
    }

    @Test
    void reportsThatAConfiguredStubWasUsed() {
        Product product = new Product("P-2", 220_000L);
        when(repository.findById("P-2")).thenReturn(product);

        CatalogService service = new CatalogService(repository);
        assertEquals(product, service.load("P-2"));

        Collection<Stubbing> stubs =
            mockingDetails(repository).getStubbings();

        assertEquals(1, stubs.size());
        Stubbing stub = stubs.iterator().next();

        assertTrue(stub.wasUsed());
        assertEquals(
            "findById",
            stub.getInvocation().getMethod().getName());

        verify(repository).findById("P-2");
    }

    @Test
    void showsUnusedStubInAControlledDiagnosticTest() {
        // Chỉ trong test nghiên cứu metadata: cố ý không dùng.
        lenient().when(repository.findById("UNUSED"))
            .thenReturn(new Product("UNUSED", 1_000L));

        Collection<Stubbing> stubs =
            mockingDetails(repository).getStubbings();

        assertEquals(1, stubs.size());
        assertFalse(stubs.iterator().next().wasUsed());

        // lenient() chỉ để tránh lỗi strictness trong
        // ví dụ cố ý tạo một stub chưa được sử dụng.
    }

    @Test
    void readsTypeAndExplicitMockName() {
        ProductRepository named = mock(
            ProductRepository.class,
            withSettings().name("primaryRepository"));

        MockingDetails details = mockingDetails(named);

        assertTrue(details.isMock());
        assertEquals(
            ProductRepository.class,
            details.getMockCreationSettings().getTypeToMock());
        assertEquals(
            "primaryRepository",
            details.getMockCreationSettings()
                .getMockName().toString());
    }

    @Test
    void printsDiagnosticsWithoutDependingOnExactFormat() {
        repository.findById("P-3");

        String report =
            mockingDetails(repository).printInvocations();

        assertNotNull(report);
        assertTrue(report.contains("findById"));

        // Không assert toàn bộ report vì định dạng/vị trí code
        // không phải hợp đồng của bài test.
        verify(repository).findById("P-3");
    }

    @Test
    void verificationMarksAnInvocationAsVerified() {
        repository.findById("P-4");

        Invocation recorded =
            mockingDetails(repository).getInvocations()
                .stream()
                .findFirst()
                .orElseThrow();

        assertFalse(recorded.isVerified());

        verify(repository).findById("P-4");
        assertTrue(recorded.isVerified());
    }

    @Test
    void invalidInputLeavesNoRepositoryInvocations() {
        CatalogService service = new CatalogService(repository);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.load(" "));

        assertTrue(
            mockingDetails(repository).getInvocations().isEmpty());

        // Cách diễn đạt hợp đồng rõ hơn introspection.
        verifyNoInteractions(repository);
    }

    @Test
    void spyRunsRealMethodUnlessExplicitlyStubbed() {
        PriceFormatter formatterSpy = spy(new PriceFormatter());

        // doReturn tránh gọi method thật lúc stub spy.
        doReturn("MOCKED").when(formatterSpy).display(100L);

        assertEquals("MOCKED", formatterSpy.display(100L));
        assertEquals("VND 200", formatterSpy.display(200L));

        MockingDetails details = mockingDetails(formatterSpy);
        assertTrue(details.isMock());
        assertTrue(details.isSpy());
        assertEquals(1, details.getStubbings().size());

        verify(formatterSpy).display(100L);
        verify(formatterSpy).display(200L);
    }

    @Test
    void differentMockInstancesHaveIndependentHistories() {
        ProductRepository second = mock(ProductRepository.class);

        repository.findById("P-A");
        second.findById("P-B");

        List<String> firstArguments =
            mockingDetails(repository).getInvocations()
                .stream()
                .map(inv -> (String) inv.getArguments()[0])
                .toList();
        List<String> secondArguments =
            mockingDetails(second).getInvocations()
                .stream()
                .map(inv -> (String) inv.getArguments()[0])
                .toList();

        assertEquals(List.of("P-A"), firstArguments);
        assertEquals(List.of("P-B"), secondArguments);

        verify(repository).findById("P-A");
        verify(second).findById("P-B");
    }
}
~~~

Ví dụ gồm **mười test** độc lập. Những test này chủ yếu nhằm minh họa cách đọc metadata. Với test nghiệp vụ thực tế, hãy tiếp tục ưu tiên `assertEquals`, `assertThrows` và `verify` để bảo vệ hành vi người dùng quan sát được.

Chạy trong Maven có Surefire hỗ trợ JUnit Jupiter:

~~~powershell
mvn -Dtest=MockingDetailsInspectionTest test
~~~

Kết quả **dự kiến** là `10 tests, 0 failures, 0 errors` với môi trường phù hợp. Đây không phải tuyên bố đã chạy build/test trong lúc soạn bài.

## 9. Diễn giải các test introspection

### 9.1. Object thật không có lịch sử Mockito

Test `identifiesRealObjectMockAndSpy` cho thấy một `PriceFormatter` thật không phải mock, còn spy vừa là mock vừa là spy. Một fake do người viết xây dựng vẫn có thể cho `isMock() == false`, vì fake không nhất thiết được tạo qua Mockito.

### 9.2. Lời gọi chưa stub vẫn là lời gọi

Ở `collectsRecordedMethodCallsAndArguments`, `repository.findById("P-1")` chưa được stub và trả `null` theo đáp án mock mặc định cho kiểu `Product`. Mockito vẫn ghi nhận lời gọi để phục vụ `verify` và introspection.

Điểm chính là **thông tin về lời gọi không đồng nghĩa đã có kết quả nghiệp vụ đúng**. Dù `getInvocations()` có chứa `findById`, test vẫn cần kiểm tra service xử lý kết quả trả về đúng hợp đồng.

### 9.3. Stubbing được dùng khác với verification

Ở `reportsThatAConfiguredStubWasUsed`, service gọi đúng một stub và `wasUsed()` trả `true`. Ở `showsUnusedStubInAControlledDiagnosticTest`, stub chưa được gọi, nên `wasUsed()` trả `false`.

Test thứ hai dùng `lenient()` **chỉ để quan sát trường hợp chưa dùng** mà không khiến `MockitoExtension` báo strict stubbing tại teardown. Trong dự án thực, hãy xóa những stub không cần thiết thay vì dùng `lenient()` đại trà.

### 9.4. `isVerified()` là metadata của công cụ

`verificationMarksAnInvocationAsVerified` tạo một invocation, đọc `isVerified()`, sau đó dùng:

~~~java
verify(repository).findById("P-4");
~~~

Mockito có thể đánh dấu invocation đó là đã verified. Điều này chỉ nói rằng một phép **verification trong test** đã xác nhận tương tác, không nói database đã commit, API trả HTTP 200 hay dữ liệu thực đã tồn tại.

### 9.5. Hai mock cùng interface không chia sẻ lịch sử

`differentMockInstancesHaveIndependentHistories` gọi hai mock repository khác nhau, rồi đọc `getInvocations()` của từng mock. Mỗi mock quản lý lịch sử riêng.

Nếu `verify(primaryRepository)` báo không có lời gọi nhưng `backupRepository` có, cần kiểm tra **service đang giữ instance nào**; thay matcher `anyString()` không giải quyết được việc inject sai instance.

## 10. Khi nào `mockingDetails` chưa đủ?

| Hiểu nhầm | Sự thật | Công cụ/chiến lược phù hợp |
| --- | --- | --- |
| `isMock()` chứng minh service nhận đúng dependency | Chỉ phân loại object đang kiểm tra. | Inject mock rõ ràng, verify trên đúng instance. |
| `getInvocations()` chứng minh dữ liệu đã được lưu | Chỉ ghi nhận lời gọi trên mock. | Integration test với repository/database thật. |
| `getStubbings()` chứng minh mọi nhánh đã kiểm thử | Chỉ liệt kê những stubbing đã khai báo. | Đánh giá kịch bản nghiệp vụ và các assertion. |
| `wasUsed()` thay thế `verify` | Chỉ cho biết stub có được dùng. | `verify` khi tương tác là hợp đồng. |
| `printInvocations()` có định dạng ổn định vĩnh viễn | Nội dung phục vụ chẩn đoán. | Tránh snapshot chuỗi nguyên văn. |
| Sequence number chứng minh order thực trong đa luồng | Không tự chứng minh happens-before. | Future/latch hoặc executor với thứ tự được bảo đảm. |
| `mockingDetails` bắt được race trong `Answer` | Không kiểm tra state chia sẻ do test tự viết. | `AtomicInteger`, collection thread-safe, concurrency test. |
| Spy chạy mọi method thật | Method đã được stub có thể dùng câu trả lời giả. | Xem stubbing và kiểm tra hành vi thực. |

### Static và constructor mocking không phải mock instance thông thường

`MockedStatic<T>` và `MockedConstruction<T>` là các **scope controller** của Mockito. Không nên đưa `MockedStatic` handle vào `mockingDetails(...)` và kỳ vọng nó trở thành lịch sử hoàn chỉnh của mọi lời gọi static trong JVM.

Với static mocking, dùng API riêng của `MockedStatic`:

~~~java
try (MockedStatic<LegacyClock> clock =
         mockStatic(LegacyClock.class)) {
    clock.when(LegacyClock::today).thenReturn("2030-01-15");
    assertEquals("2030-01-15", LegacyClock.today());
    clock.verify(LegacyClock::today);
}
~~~

Đây là đoạn minh họa, không thuộc file test chính vì chưa khai báo `LegacyClock` và import `MockedStatic`. Với construction mocking, `MockedConstruction.constructed()` cung cấp các mock instance được tạo trong scope; có thể verify trên **chính những instance đó**.

Mocking static/constructor thường có phạm vi gắn với thread mở scope. Introspection không truyền scope ấy sang worker thread và không hợp nhất lịch sử tất cả thread như một dịch vụ tracing.

## 11. Introspection trong test bất đồng bộ

Nếu service chạy trong `ExecutorService` và gọi mock từ một worker, `getInvocations()` được đọc **trước khi worker hoàn thành** chỉ là lịch sử tại thời điểm đọc.

~~~text
JUnit thread                        Worker thread
------------                        -------------
Khai báo stubbing
                                    findById("P-1")
Đọc getInvocations()
                                    save(product)
Đọc getInvocations() lần hai
~~~

Test không được hiểu lần đọc đầu là danh sách tương tác cuối cùng. Nếu service trả future chứa cả quá trình xử lý:

~~~java
CompletableFuture<Product> future =
    service.loadAsync("P-1");

Product loaded = future.get(5, TimeUnit.SECONDS);
verify(repository).findById("P-1");

MockingDetails details = mockingDetails(repository);
~~~

Đây là ví dụ giả định một service có API `loadAsync` và cần import `CompletableFuture`, `TimeUnit`. `CatalogService` trong file tự chứa ở phần 8 là **đồng bộ**, nên không có `loadAsync`.

Trong test đồng thời, tránh thay đổi stubbing, reset hoặc verify trong lúc các worker còn dùng cùng mock. Quy trình nên là **Arrange trước → chạy worker → chờ completion → verify/đọc metadata sau**. Một `Answer` có state chia sẻ phải tự dùng cấu trúc thread-safe khi cần.

## 12. Kết hợp với strictness và lifecycle

`MockitoExtension` thường áp dụng strict stubbing, giúp phát hiện stub không dùng (`UnnecessaryStubbingException`) và một số trường hợp đối số gọi không khớp stubbing (`PotentialStubbingProblem`). `mockingDetails` giúp quan sát stub/lời gọi để tìm nguyên nhân nhưng **không thay thế** extension hoặc thiết lập strictness.

Một cách xử lý khi test thất bại:

1. Đọc **assertion/exception gốc**: sai kết quả, sai tương tác hay lỗi cấu hình?
2. Kiểm tra service được tạo thật và dependency có đúng mock instance.
3. Kiểm tra ID, đối số và matcher trong stubbing.
4. Nếu chưa rõ, đọc `getInvocations()` hoặc `printInvocations()`.
5. Xóa/di chuyển stub thừa thay vì tự động dùng `lenient()`.
6. Chỉ thêm `verify` cho tương tác thuộc hợp đồng, không verify mọi getter chỉ để có một lịch sử “đẹp”.

`reset(mock)` xóa stubbing và lịch sử invocation; `clearInvocations(mock)` chỉ xóa lịch sử lời gọi, giữ cấu hình stubbing. Vì vậy, metadata đọc được phụ thuộc trạng thái mock tại thời điểm quan sát. Trong test bình thường, ưu tiên tạo mock mới cho mỗi test qua `MockitoExtension` thay vì reset mock dùng chung giữa các kịch bản.

## 13. Các lỗi thực hành thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `isSpy() == true` và test chạy method thật ngoài dự kiến | Dependency là spy, method chưa stub gọi implementation thật. | Dùng mock khi cần cô lập hoàn toàn; kiểm tra spy stubbing. |
| `getInvocations()` rỗng dù service “đã gọi repository” | Có thể service dùng một instance khác hoặc chưa chạy bước Act. | Đối chiếu identity của mock, object được inject và thời điểm quan sát. |
| `wasUsed() == false` | Nhánh không gọi method hoặc đối số không khớp stub. | Dọn stubbing thừa hoặc sửa dữ liệu/logic theo hợp đồng. |
| `printInvocations()` làm test fail sau refactor | Test so sánh nguyên văn báo cáo chẩn đoán. | Chỉ dùng cho debug; dùng `verify` và assertion nghiệp vụ. |
| Test cần `lenient()` ở gần như mọi stub | Setup quá rộng hoặc test đang phụ thuộc fixture khó đọc. | Đưa stubbing về từng test cần nó. |
| Hai mock cùng type nhưng verify nhầm | Có nhiều instance khác nhau. | Theo dõi object identity; verify trên mock thực sự được inject. |
| Dùng `getSequenceNumber()` để ép thứ tự task đồng thời | Không có bảo đảm về lịch trình thực thi. | Đồng bộ thật và chỉ dùng `InOrder` khi hợp đồng yêu cầu. |
| Ghi log nguyên đối số từ invocation | Có thể lộ thông tin nhạy cảm. | Che dữ liệu, giới hạn phạm vi và thời gian lưu log. |

## 14. Bài luyện tập

Thực hành với `MockingDetailsInspectionTest`, mỗi tình huống là một test riêng:

1. **Mock hay spy?** Tạo `PriceFormatter` thật, mock và spy; dự đoán `isMock/isSpy` trước khi chạy.
2. **Xem lịch sử:** gọi `findById` và `save`, lấy `getInvocations()` để so sánh method/arguments, rồi viết `verify` tương đương.
3. **Stub được dùng:** khai báo một stub cho `"P-7"`, cho service gọi đúng ID, rồi kiểm tra `wasUsed()`.
4. **Stub thừa:** khai báo stubbing nhưng không chạy nhánh liên quan; quan sát strictness rồi sửa bằng cách xóa stub, không dùng lenient đại trà.
5. **Spy chạy thật:** stub một giá trị `display(100L)` bằng `doReturn`; gọi `display(200L)` và xác nhận logic thật.
6. **Tên mock:** tạo mock với `withSettings().name("backupRepository")` rồi xem `getMockCreationSettings()`.
7. **Trạng thái verified:** đọc `Invocation.isVerified()` trước/sau `verify(...)` và giải thích đó là metadata của test.
8. **Captor so với introspection:** kiểm tra một `Product` được lưu; so sánh việc tự duyệt invocation với `ArgumentCaptor`.
9. **Hai instance:** tạo mock repository A và B, gọi mỗi mock bằng một ID rồi kiểm tra lịch sử độc lập.
10. **Report:** in `printInvocations()` cục bộ để debug, tránh assert toàn bộ chuỗi và che thông tin nhạy cảm.
11. **Đa luồng:** chạy service qua executor, chờ future completion rồi đọc invocation; giải thích vì sao đọc quá sớm có thể thiếu tương tác.

### Checklist trước khi dùng `mockingDetails`

- Mục tiêu là **debug metadata** hay **bảo vệ hành vi nghiệp vụ**?
- Object có đúng là Mockito mock/spy không?
- Service đang dùng **chính instance** đang được quan sát không?
- Worker/future liên quan đã hoàn thành trước khi đọc lịch sử chưa?
- Stub chưa dùng là vì nhánh đúng không cần nó, hay vì đối số sai?
- `wasUsed()` có đang bị hiểu nhầm là thay thế verification/assertion không?
- Có thể diễn đạt yêu cầu rõ hơn bằng `verify` hoặc `ArgumentCaptor` không?
- Có đang khóa vào tên tự sinh, số dòng, toàn bộ report hay thứ tự ngẫu nhiên không?
- Có rò rỉ thông tin riêng tư khi in argument vào log không?

**Tiêu chí hoàn thành:** người học sử dụng được `Mockito.mockingDetails(...)` để nhận biết mock/spy, xem invocation/stubbing, kiểm tra `wasUsed()`, đọc metadata tạo mock và in chẩn đoán, đồng thời biết các giới hạn của introspection trong kiểm thử nghiệp vụ, async và tích hợp.

**Ghi nhớ:** `mockingDetails` là **kính lúp của Mockito**, không phải thước đo chất lượng nghiệp vụ. Dùng nó để tìm hiểu “đây có phải mock/spy?”, “đã gọi gì?” và “stub nào đã được dùng?”. Hãy tiếp tục chạy service thật, assert kết quả, chỉ `verify` những tương tác cần thiết và tránh biến metadata công cụ thành bài test dễ vỡ khi refactor.
