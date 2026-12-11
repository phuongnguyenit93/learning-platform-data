# @BeforeEach, @AfterEach, @BeforeAll và @AfterAll

JUnit Jupiter cung cấp các phương thức vòng đời để chuẩn bị và giải phóng trạng thái quanh test. Bốn annotation thường dùng là @BeforeEach, @AfterEach, @BeforeAll và @AfterAll. Chúng giúp nhóm kiểm soát thời điểm tạo dữ liệu, mở tài nguyên, khởi tạo dependency và dọn dẹp sau khi test hoàn tất.

Chọn đúng annotation phụ thuộc vào phạm vi tài nguyên và trạng thái cần quản lý. @BeforeEach và @AfterEach chạy quanh từng lần thực thi test; @BeforeAll và @AfterAll chạy quanh toàn bộ test class. Nếu đặt sai phạm vi, test có thể chia sẻ state ngoài ý muốn, chạy không ổn định khi song song hoặc để lại tài nguyên sau khi pipeline kết thúc.

Bài viết tập trung vào JUnit Jupiter 5, là mô hình vòng đời của JUnit 5. Một số tên và quy tắc khác với JUnit 4; khi đọc hoặc chuyển đổi test cũ, cần xác định rõ phiên bản framework đang sử dụng.

## 1. Bốn annotation và vai trò

| Annotation | Thời điểm | Phạm vi | Mục đích điển hình |
|---|---|---|---|
| @BeforeAll | Trước tất cả test trong class | Một lần cho class | Khởi động container, tạo dữ liệu nền dùng chung, kiểm tra môi trường. |
| @BeforeEach | Trước mỗi lần thực thi test | Mỗi test invocation | Tạo dữ liệu riêng, reset mock, khởi tạo đối tượng test. |
| @AfterEach | Sau mỗi lần thực thi test | Mỗi test invocation | Xóa dữ liệu riêng, reset state, đóng tài nguyên của test. |
| @AfterAll | Sau tất cả test trong class | Một lần cho class | Dừng container, đóng server hoặc giải phóng tài nguyên dùng chung. |

Một test invocation có thể là một test method thông thường, một lần chạy của parameterized test hoặc một lần lặp của repeated test. Vì vậy, @BeforeEach và @AfterEach thường được gọi cho từng invocation, không chỉ một lần cho mỗi tên method.

### 1.1. Vòng đời tổng quát

Luồng cơ bản của một test class:

~~~text
@BeforeAll
    |
    v
@BeforeEach
    |
    v
@Test / @ParameterizedTest / @RepeatedTest
    |
    v
@AfterEach
    |
    v
@BeforeEach
    |
    v
@Test invocation tiếp theo
    |
    v
@AfterEach
    |
    v
... các test còn lại ...
    |
    v
@AfterAll
~~~

JUnit thực hiện @BeforeAll một lần trước các test trong class và @AfterAll sau khi các test trong class đã hoàn tất. Với mỗi invocation, @BeforeEach chuẩn bị trạng thái trước test và @AfterEach thực hiện cleanup sau test.

Thứ tự chi tiết còn chịu ảnh hưởng của superclass, nested test, extension và cấu hình test instance lifecycle. Không nên dùng thứ tự chạy ngầm để tạo phụ thuộc giữa các test.

## 2. @BeforeEach: chuẩn bị trước từng test

@BeforeEach được dùng khi mỗi test cần một trạng thái ban đầu riêng. Phương thức này phù hợp để tạo đối tượng đang kiểm tra, khởi tạo mock, nạp dữ liệu nhỏ hoặc reset state có thể thay đổi.

Ví dụ:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CheckoutServiceTest {

    private CheckoutService service;
    private FakePaymentGateway gateway;

    @BeforeEach
    void setUp() {
        gateway = new FakePaymentGateway();
        service = new CheckoutService(gateway);
    }

    @Test
    void createsOrderWhenPaymentIsApproved() {
        gateway.setNextResult(PaymentResult.approved());

        Order order = service.checkout(validRequest());

        assertEquals(OrderStatus.CONFIRMED, order.status());
    }
}
~~~

Mỗi lần test chạy, setUp tạo một gateway và service mới. Test không cần dựa vào state do test trước để lại.

### 2.1. Khi nào nên dùng?

Các trường hợp phù hợp gồm:

- Tạo object hoặc service instance riêng cho test.
- Tạo fixture dữ liệu nhỏ thuộc phạm vi test.
- Reset mock, stub hoặc fake có state.
- Khởi tạo request context hoặc test client riêng.
- Chuẩn bị một transaction hoặc namespace riêng.
- Đặt clock giả lập về thời điểm xác định.
- Làm sạch collection hoặc cache thuộc riêng test.

Không nên đưa công việc khởi động nặng dùng chung cho cả class vào @BeforeEach nếu nó không cần được lặp lại. Việc đó làm tăng thời gian suite và có thể tạo thêm điểm lỗi setup.

### 2.2. Mỗi test phải nhận trạng thái xác định

@BeforeEach nên chuẩn bị đủ điều kiện để test có thể chạy độc lập. Nếu một test cần order đã thanh toán, setup nên tạo hoặc lấy một order có trạng thái đó và xác minh trạng thái trước khi trả quyền điều khiển cho test.

Tránh cách viết chỉ dựa vào dữ liệu tồn tại từ lần chạy trước:

~~~java
@BeforeEach
void setUp() {
    customer = repository.findByEmail("qa@example.test")
        .orElseThrow();
}
~~~

Đoạn này chỉ an toàn nếu dữ liệu được quản lý rõ và không thể thay đổi ngoài dự kiến. Với integration test, thường tốt hơn nếu tạo record theo run/test namespace hoặc khôi phục fixture đã version hóa.

### 2.3. Không để setup làm thay đổi mục tiêu test

Nếu test xác minh hành vi tạo thanh toán, @BeforeEach có thể tạo customer và cart, nhưng không nên gọi chính thao tác thanh toán rồi đưa kết quả cho test. Setup chỉ chuẩn bị tiền điều kiện; test phải thực hiện hành vi mà nó tuyên bố đang kiểm tra.

## 3. @AfterEach: cleanup sau từng test

@AfterEach chạy sau mỗi test invocation và phù hợp để giải phóng những gì @BeforeEach hoặc test đã tạo. Cleanup đúng phạm vi giúp test không ảnh hưởng lần chạy tiếp theo.

Ví dụ:

~~~java
import org.junit.jupiter.api.AfterEach;

class UploadServiceTest {

    private Path temporaryDirectory;

    @BeforeEach
    void setUp() throws IOException {
        temporaryDirectory = Files.createTempDirectory("upload-test-");
    }

    @AfterEach
    void tearDown() throws IOException {
        if (temporaryDirectory != null) {
            deleteRecursively(temporaryDirectory);
        }
    }
}
~~~

Trong ví dụ, thư mục chỉ thuộc test hiện tại và được xóa sau invocation. Mã cleanup cần xử lý trường hợp setup thất bại trước khi biến được gán.

### 3.1. Những gì nên cleanup ở @AfterEach?

- Record hoặc namespace do test tạo.
- Temporary file và directory.
- Browser page hoặc context thuộc test.
- Mock state, stub mapping và fake repository state.
- Transaction hoặc connection riêng.
- Listener, subscription hoặc message consumer.
- Lock hoặc lease đã cấp cho test.
- System property hoặc cấu hình tạm mà test đã thay đổi.

Cleanup phải giới hạn theo resource ID và owner. Không xóa mọi record có prefix chung nếu nhiều worker hoặc pipeline có thể dùng cùng môi trường.

### 3.2. Cleanup cần chịu được trạng thái chưa hoàn chỉnh

Setup có thể thất bại giữa chừng. Test cũng có thể ném exception trước khi tạo đủ tài nguyên. Vì vậy, teardown phải kiểm tra tài nguyên có tồn tại và thuộc quyền sở hữu của test trước khi giải phóng.

Một cách tổ chức:

~~~java
private TemporaryResource resource;

@BeforeEach
void setUp() {
    resource = resourceFactory.create();
}

@AfterEach
void tearDown() {
    if (resource != null) {
        resource.close();
        resource = null;
    }
}
~~~

Với nhiều tài nguyên, có thể dùng try-with-resources trong test, AutoCloseable hoặc một registry cleanup. Cách phù hợp phụ thuộc vào việc resource được cấp ở đâu và cần giữ lại bằng chứng trước khi đóng hay không.

### 3.3. Không che mất lỗi gốc

Nếu assertion đã thất bại và cleanup cũng ném exception, báo cáo cần giữ được cả hai thông tin. Lỗi cleanup không nên làm mất nguyên nhân test ban đầu. Dùng cơ chế teardown hoặc extension của framework để ghi lỗi phụ và giữ context.

Đối với resource quan trọng, ghi riêng trạng thái cleanup thành công/thất bại. Pipeline có thể đánh dấu test Fail và cleanup Error như hai kết quả liên quan nhưng khác nhau.

### 3.4. Khi nào không nên xóa dữ liệu ngay?

Nếu test thất bại và dữ liệu cần được giữ lại để điều tra, cleanup có thể chuyển dữ liệu sang trạng thái quarantine hoặc giữ namespace theo chính sách retention. Cần có:

- Lý do giữ lại.
- Run ID và test ID.
- Owner chịu trách nhiệm.
- Thời hạn hết hiệu lực.
- Quyền truy cập và quy trình cleanup sau điều tra.

Không để dữ liệu thất bại tồn tại vô thời hạn hoặc giữ nguyên dữ liệu nhạy cảm chỉ vì muốn replay.

## 4. @BeforeAll: chuẩn bị một lần cho cả class

@BeforeAll chạy một lần trước khi các test method trong class bắt đầu. Nó phù hợp với tài nguyên có chi phí tạo cao và có thể dùng chung an toàn trong phạm vi class.

Ví dụ:

~~~java
import org.junit.jupiter.api.BeforeAll;

class CatalogIntegrationTest {

    private static TestContainer container;

    @BeforeAll
    static void startContainer() {
        container = TestContainer.start();
        container.waitUntilReady();
    }
}
~~~

Với test instance lifecycle mặc định của JUnit Jupiter là PER_METHOD, @BeforeAll phải là static. Lý do là JUnit chạy callback này trước khi tạo instance riêng cho từng test method.

### 4.1. Những công việc phù hợp

- Khởi động test container hoặc server dùng chung.
- Tạo schema hoặc dataset nền chỉ đọc.
- Kiểm tra kết nối đến dependency.
- Nạp reference data dùng chung theo revision cố định.
- Tạo client hoặc pool dùng chung nếu thread-safe.
- Chuẩn bị chứng thư hoặc tài nguyên kiểm thử dùng chung.

Không nên dùng @BeforeAll để tạo dữ liệu mutable mà các test sẽ cùng sửa nếu không có cơ chế cô lập. Tài nguyên được dùng chung phải có chính sách concurrency rõ ràng.

### 4.2. Xác minh sẵn sàng trước khi chạy test

Khởi động một process hoặc container chưa có nghĩa dịch vụ đã sẵn sàng. @BeforeAll nên đợi readiness condition phù hợp, ví dụ endpoint health, schema revision hoặc một truy vấn chỉ đọc.

Timeout cần rõ ràng. Nếu dependency không sẵn sàng, báo lỗi setup của class và lưu log để phân biệt với assertion failure của từng test.

### 4.3. Không nhồi mọi setup vào @BeforeAll

Một class có thể chứa nhiều test với tiền điều kiện khác nhau. Chỉ đưa vào @BeforeAll phần thực sự dùng chung và ổn định. Dữ liệu riêng của từng test vẫn nên tạo trong @BeforeEach hoặc fixture chuyên biệt.

## 5. @AfterAll: giải phóng tài nguyên cấp class

@AfterAll chạy sau khi tất cả test trong class đã hoàn tất. Nó thường dùng để dừng tài nguyên đã được khởi động trong @BeforeAll.

Ví dụ:

~~~java
import org.junit.jupiter.api.AfterAll;

class CatalogIntegrationTest {

    private static TestContainer container;

    @BeforeAll
    static void startContainer() {
        container = TestContainer.start();
        container.waitUntilReady();
    }

    @AfterAll
    static void stopContainer() {
        if (container != null) {
            container.stop();
            container = null;
        }
    }
}
~~~

### 5.1. Những gì nên giải phóng ở @AfterAll?

- Container hoặc server dùng chung cho class.
- Connection pool hoặc client cấp class.
- Schema hoặc namespace nền nếu class sở hữu nó.
- Listener hoặc background worker dùng chung.
- Tài nguyên hệ thống được tạo trước toàn bộ test.

@AfterAll cần dừng đúng tài nguyên mà class đã tạo. Không xóa tài nguyên dùng chung của suite hoặc của pipeline khác.

### 5.2. Đảm bảo cleanup kể cả khi test thất bại

Test method có thể Fail, nhưng class-level cleanup vẫn cần được thiết kế để giải phóng tài nguyên. Nếu khởi động một phần rồi thất bại, cleanup phải kiểm tra trạng thái thực tế trước khi dừng.

Với resource bên ngoài, nên có timeout dừng và cơ chế cleanup dự phòng theo run ID nếu tiến trình test bị kill trước khi callback được thực thi.

### 5.3. Phân biệt @AfterAll với cleanup toàn pipeline

@AfterAll chỉ quản lý vòng đời trong phạm vi test class. Nó không thay thế cleanup cấp job hoặc cơ chế dọn tài nguyên tồn dư khi runner bị hủy đột ngột. Với cloud resource, container hoặc namespace tồn tại ngoài process, nên có cleanup job độc lập dựa trên ownership tag và thời hạn.

## 6. Test instance lifecycle: PER_METHOD và PER_CLASS

JUnit Jupiter hỗ trợ hai chế độ tạo test instance thường gặp. Chế độ này ảnh hưởng trực tiếp đến cách viết @BeforeAll và việc state giữa các test có được chia sẻ hay không.

### 6.1. PER_METHOD là mặc định

Với PER_METHOD, JUnit tạo một instance test class mới cho mỗi test method. Đây là mặc định của JUnit Jupiter.

Hệ quả:

- Trường instance không tự chia sẻ giữa các test method.
- @BeforeEach có thể khởi tạo field cho instance hiện tại.
- @AfterEach cleanup trạng thái instance đó.
- @BeforeAll và @AfterAll mặc định phải là static.
- Mỗi test ít bị ảnh hưởng bởi state instance do test khác để lại.

Ví dụ:

~~~java
class CartServiceTest {

    private CartService service;

    @BeforeEach
    void setUp() {
        service = new CartService(new InMemoryCartRepository());
    }

    @Test
    void addsItem() {
        assertEquals(1, service.add(item()).itemCount());
    }

    @Test
    void startsWithEmptyCart() {
        assertEquals(0, service.currentCart().itemCount());
    }
}
~~~

Mỗi test nhận instance mới, nhưng điều đó không tự động cô lập database, file, static field, system property hoặc service bên ngoài. Các trạng thái ngoài instance vẫn cần được quản lý.

### 6.2. PER_CLASS cho phép callback không static

Có thể chọn một instance dùng chung cho tất cả test trong class:

~~~java
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedContainerIntegrationTest {

    private TestContainer container;

    @BeforeAll
    void startContainer() {
        container = TestContainer.start();
        container.waitUntilReady();
    }

    @AfterAll
    void stopContainer() {
        if (container != null) {
            container.stop();
        }
    }
}
~~~

Với PER_CLASS, @BeforeAll và @AfterAll có thể là instance method vì JUnit tạo một instance cho class trước khi gọi callback.

### 6.3. Lợi ích và rủi ro của PER_CLASS

Lợi ích:

- Có thể giữ reference tới resource dùng chung trong field instance.
- Không cần static field chỉ để chia sẻ tài nguyên class.
- Có thể giảm chi phí tạo instance và một số setup.
- Hữu ích khi quản lý một container hoặc server dùng chung.

Rủi ro:

- Field instance có thể giữ state từ test trước.
- Một test thay đổi collection hoặc mock có thể ảnh hưởng test tiếp theo.
- Chạy song song có thể tạo race trên field hoặc resource dùng chung.
- Test order có thể vô tình ảnh hưởng kết quả nếu state không được reset.

Khi dùng PER_CLASS, vẫn nên reset state mutable trong @BeforeEach và giải phóng state riêng trong @AfterEach. Chỉ giữ lại những resource thực sự dùng chung và có thể chia sẻ an toàn.

### 6.4. Chọn lifecycle theo nhu cầu

| Nhu cầu | Lựa chọn thường phù hợp |
|---|---|
| Mỗi test cần instance và state riêng | PER_METHOD |
| Cần non-static @BeforeAll/@AfterAll | PER_CLASS |
| Resource class-level đắt và có thể dùng chung an toàn | PER_CLASS hoặc static resource với PER_METHOD |
| Test có nhiều mutable instance fields | Thường ưu tiên PER_METHOD |
| Test chạy song song trên cùng instance | Chỉ dùng PER_CLASS khi state và resource được bảo vệ thread-safe |

Không đổi sang PER_CLASS chỉ để loại bỏ từ khóa static. Cần đánh giá tác động của shared instance và parallel execution.

## 7. Thứ tự giữa superclass, subclass và nhiều lifecycle method

JUnit Jupiter hỗ trợ kế thừa lifecycle method. Điều này hữu ích khi base test class cung cấp setup chung, nhưng cần hiểu thứ tự để không tạo cleanup sai.

### 7.1. Kế thừa từ superclass

Thông thường:

- @BeforeEach ở superclass chạy trước @BeforeEach ở subclass.
- @AfterEach ở subclass chạy trước @AfterEach ở superclass.
- @BeforeAll ở superclass chạy trước @BeforeAll ở subclass.
- @AfterAll ở subclass chạy trước @AfterAll ở superclass.

Ý nghĩa là lớp con có thể chuẩn bị thêm sau khi lớp cha đã thiết lập trạng thái nền, rồi cleanup phần riêng trước khi lớp cha giải phóng phần chung.

Ví dụ:

~~~java
abstract class BaseDatabaseTest {

    @BeforeEach
    void openDatabaseSession() {
        // Mở session riêng cho test
    }

    @AfterEach
    void closeDatabaseSession() {
        // Đóng session
    }
}

class CustomerRepositoryTest extends BaseDatabaseTest {

    @BeforeEach
    void createCustomerFixture() {
        // Tạo fixture customer
    }

    @AfterEach
    void removeCustomerFixture() {
        // Xóa fixture customer
    }
}
~~~

Trong luồng cleanup, fixture customer được xóa trước, sau đó database session của lớp cha mới đóng. Điều này giúp cleanup còn sử dụng được session.

### 7.2. Nhiều method cùng annotation trong một class

Không nên dựa vào thứ tự tên method để sắp xếp nhiều @BeforeEach hoặc nhiều @AfterEach cùng cấp. JUnit có quy tắc xác định thứ tự thực thi, nhưng thứ tự đó được thiết kế không dễ suy ra từ tên hoặc thứ tự khai báo.

Nếu hai bước bắt buộc phải theo thứ tự, gộp chúng vào một lifecycle method hoặc gọi một hàm setup/cleanup có thứ tự rõ ràng. Điều này giúp người đọc hiểu luồng và tránh phụ thuộc vào thứ tự nội bộ của framework.

### 7.3. Override lifecycle method

Nếu subclass override một method lifecycle, cần xem xét liệu method cha có còn được gọi hay không. Với Java, override method thông thường có thể bỏ qua phần thực hiện của superclass nếu không gọi super. Tránh dùng override để vô tình bỏ mất setup hoặc cleanup quan trọng của base class.

Ưu tiên tên method và trách nhiệm riêng cho từng lớp. Nếu cần mở rộng, có thể cung cấp protected helper method rõ ràng thay vì buộc subclass override lifecycle method.

## 8. Xử lý lỗi trong lifecycle

Lỗi có thể xảy ra ở setup, test body hoặc teardown. Báo cáo cần phân biệt các loại lỗi để tránh chẩn đoán sai.

### 8.1. Setup thất bại

Nếu @BeforeAll thất bại, JUnit không thể chuẩn bị class theo cách mong đợi; test trong class có thể bị bỏ qua hoặc không được thực thi theo lifecycle đó. @AfterAll vẫn cần được thiết kế để xử lý trạng thái khởi tạo một phần khi có thể.

Nếu @BeforeEach thất bại, test body không thể được xem là đã chạy thành công điều kiện setup. Các bước setup tiếp theo có thể không được thực hiện. Teardown cần chịu được trường hợp một phần resource chưa được tạo.

Hãy ghi rõ:
- Lifecycle method nào thất bại.
- Bước setup nào đã hoàn tất.
- Resource nào đã được tạo.
- Test body có bắt đầu hay không.
- Cleanup nào đã chạy và kết quả ra sao.

### 8.2. Test body thất bại

Nếu assertion hoặc code trong test ném exception, cleanup vẫn cần được thực hiện theo lifecycle. Không để trạng thái của test thất bại làm nhiễm lần chạy tiếp theo.

Với lỗi cần điều tra, thu log, trace, input và resource ID trước khi cleanup xóa dữ liệu. Có thể giữ namespace thất bại theo retention có kiểm soát.

### 8.3. Teardown thất bại

Teardown có thể thất bại do network, lock, timeout hoặc resource đã bị xóa. Ghi cleanup error riêng và tránh che khuất lỗi test body.

Cleanup nên có tính idempotent: nếu tài nguyên không còn tồn tại, xử lý theo trạng thái đã được định nghĩa thay vì tạo ra lỗi phụ không cần thiết. Với resource ngoài process, có thể bổ sung cleanup job dự phòng.

### 8.4. Dùng exception có thông tin

Thông báo lỗi nên nêu resource hoặc bước lifecycle liên quan, run ID, test ID và correlation ID khi có. Không đưa token, password hoặc payload nhạy cảm vào exception message.

## 9. Parameter injection và extension trong lifecycle

JUnit Jupiter cho phép một số lifecycle method nhận tham số do ParameterResolver cung cấp. Extension có thể cấp dependency hoặc quản lý hành vi chung.

Ví dụ, JUnit có thể cung cấp thông tin test context qua extension đã đăng ký. Một số extension tích hợp sẵn hỗ trợ tài nguyên như temporary directory.

~~~java
import org.junit.jupiter.api.io.TempDir;

class FileExportTest {

    @TempDir
    Path temporaryDirectory;

    @Test
    void writesExportFile() throws IOException {
        Path output = temporaryDirectory.resolve("report.csv");

        exportService().write(output);

        assertTrue(Files.exists(output));
    }
}
~~~

@TempDir giúp JUnit quản lý thư mục tạm theo vòng đời được hỗ trợ. Cách khai báo field hoặc tham số quyết định phạm vi thư mục; hãy kiểm tra tài liệu phiên bản JUnit đang dùng khi cần scope cụ thể.

### 9.1. Khi nào nên dùng extension?

Extension phù hợp khi lifecycle behavior được dùng chung giữa nhiều test class:

- Cấp và giải phóng tài nguyên.
- Ghi metadata hoặc test execution context.
- Cung cấp tham số.
- Tích hợp container hoặc service test.
- Áp dụng chính sách logging và artifact capture.

Không cần tạo extension cho mọi fixture nhỏ. Với một class đơn giản, @BeforeEach và @AfterEach thường dễ đọc hơn. Khi logic lặp lại qua nhiều module và có hợp đồng rõ, extension có thể giảm duplication.

### 9.2. Không trộn trách nhiệm extension và lifecycle method

Cần biết resource do ai tạo và ai giải phóng. Tránh để extension và @AfterEach cùng đóng một resource mà không có cơ chế ownership. Ghi rõ nguồn cấp resource và scope của nó.

## 10. Nested tests và test template

JUnit Jupiter hỗ trợ @Nested để nhóm các kịch bản theo ngữ cảnh. Lifecycle method của lớp ngoài có thể tham gia chuẩn bị cho test trong lớp lồng.

Ví dụ:

~~~java
class OrderServiceTest {

    private OrderService service;

    @BeforeEach
    void createService() {
        service = new OrderService();
    }

    @Nested
    class WhenOrderIsPaid {

        @BeforeEach
        void preparePaidOrder() {
            // Chuẩn bị trạng thái paid cho nhóm test này
        }

        @Test
        void allowsRefund() {
            // Kiểm tra refund
        }
    }
}
~~~

Với test lồng, cần xem xét cả lifecycle của enclosing class và nested class. @BeforeAll/@AfterAll trong nested test có yêu cầu về test instance lifecycle; khi cần dùng callback class-level ở nested class, hãy cấu hình PER_CLASS theo hướng dẫn JUnit Jupiter.

### 10.1. Parameterized và repeated tests

Với @ParameterizedTest hoặc @RepeatedTest, @BeforeEach và @AfterEach chạy cho từng invocation. Điều đó giúp mỗi dữ liệu tham số hoặc lần lặp có setup và cleanup riêng.

Nếu setup nặng, cân nhắc fixture dùng chung chỉ đọc ở scope rộng hơn, nhưng dữ liệu mutable vẫn nên được tạo riêng cho từng invocation.

### 10.2. Dynamic tests là trường hợp cần chú ý

Với @TestFactory tạo dynamic tests, lifecycle method @BeforeEach và @AfterEach bao quanh việc gọi factory method; chúng không chạy lại riêng cho từng dynamic test được factory trả về.

Nếu mỗi dynamic test cần setup/cleanup riêng, hãy tạo logic chuẩn bị và giải phóng trong executable của dynamic test hoặc dùng một cấu trúc test phù hợp hơn như parameterized test. Đây là khác biệt quan trọng khi chuyển một tập dữ liệu động sang JUnit Jupiter.

## 11. Chạy song song và an toàn tài nguyên

JUnit Jupiter có thể chạy test song song khi được cấu hình. Lifecycle callback vẫn được gọi theo từng test invocation, nhưng resource dùng chung có thể bị nhiều test truy cập cùng lúc.

### 11.1. Rủi ro khi chạy song song

- Hai test cùng sửa static field hoặc PER_CLASS instance field.
- Nhiều test dùng chung một browser page hoặc database session không thread-safe.
- @BeforeAll tạo server dùng chung nhưng test đồng thời thay đổi cấu hình toàn cục.
- @AfterEach xóa dữ liệu mà test khác đang sử dụng.
- Test thay đổi system property trong khi test khác đang đọc.
- Nhiều test cùng sử dụng một tài khoản hoặc namespace.

### 11.2. Biện pháp kiểm soát

- Ưu tiên resource riêng theo test hoặc worker.
- Chia sẻ tài nguyên chỉ đọc và immutable khi an toàn.
- Dùng namespace theo run ID/test ID.
- Dùng lock hoặc cơ chế đồng bộ có phạm vi hẹp khi buộc phải chia sẻ.
- Không sửa global state nếu không khôi phục trong cleanup.
- Xác minh thread safety của client, driver và connection pool.
- Giới hạn concurrency theo capacity của dependency.

JUnit cung cấp cơ chế quản lý truy cập tài nguyên dùng chung, chẳng hạn @ResourceLock trong các tình huống phù hợp. Khai báo lock phải phản ánh đúng tài nguyên thực sự chia sẻ; lock quá rộng làm giảm song song, lock quá hẹp không ngăn được race.

### 11.3. PER_CLASS cần chú ý hơn

Với PER_CLASS, các test dùng chung cùng một instance. Nếu chạy song song, nhiều method có thể đọc hoặc thay đổi field cùng lúc. Chỉ bật song song khi state được cô lập, immutable hoặc bảo vệ thread-safe. Nếu không, dùng PER_METHOD hoặc tuần tự hóa nhóm test có state chung.

## 12. Thiết kế một test class dễ bảo trì

Một class dễ hiểu thường có ranh giới rõ:

- @BeforeAll chuẩn bị dependency cấp class.
- @BeforeEach tạo state riêng cho invocation.
- Test method thực hiện hành vi cần xác minh.
- @AfterEach cleanup state riêng.
- @AfterAll giải phóng dependency cấp class.

Ví dụ tổng hợp:

~~~java
import org.junit.jupiter.api.*;

import static org.junit.jupiter.api.Assertions.*;

class CheckoutServiceTest {

    private static SharedCatalog catalog;
    private CheckoutRepository repository;
    private FakePaymentGateway gateway;
    private CheckoutService service;

    @BeforeAll
    static void startSharedCatalog() {
        catalog = SharedCatalog.loadVersion("catalog-v8");
        catalog.verifyReady();
    }

    @BeforeEach
    void prepareTest() {
        repository = new InMemoryCheckoutRepository();
        gateway = new FakePaymentGateway();
        service = new CheckoutService(repository, gateway, catalog);
    }

    @AfterEach
    void cleanTest() {
        if (repository != null) {
            repository.clear();
        }
        if (gateway != null) {
            gateway.reset();
        }
    }

    @AfterAll
    static void closeSharedCatalog() {
        if (catalog != null) {
            catalog.close();
            catalog = null;
        }
    }

    @Test
    void confirmsCheckoutWhenPaymentIsApproved() {
        gateway.setNextResult(PaymentResult.approved());

        CheckoutResult result = service.checkout(validRequest());

        assertEquals(CheckoutStatus.CONFIRMED, result.status());
    }
}
~~~

Ví dụ dùng catalog chung chỉ đọc, còn repository và gateway được tạo riêng cho mỗi test. Trong hệ thống thực tế, cần xác minh các resource có thể chia sẻ thật sự an toàn và cleanup không ảnh hưởng test khác.

## 13. Những sai lầm thường gặp

### 13.1. Dùng @BeforeAll cho dữ liệu mutable dùng chung

Nhiều test cùng cập nhật một record được tạo ở cấp class. Kết quả phụ thuộc thứ tự hoặc lịch chạy. Tạo record riêng theo test hoặc dùng fixture chỉ đọc.

### 13.2. Dùng @BeforeEach để khởi động tài nguyên rất nặng

Mỗi test lại tạo container hoặc server dù toàn class có thể dùng chung. Nếu resource an toàn để chia sẻ, cân nhắc @BeforeAll và @AfterAll.

### 13.3. Bỏ cleanup vì test chạy xong

Database record, browser, file và container có thể còn tồn tại. Dùng @AfterEach/@AfterAll hoặc extension quản lý resource, đồng thời có cleanup dự phòng cho process bị kill.

### 13.4. Dùng PER_CLASS mà không reset field

Một test thêm phần tử vào collection, test sau đọc thấy phần tử đó. Reset state mutable trong @BeforeEach hoặc quay về PER_METHOD.

### 13.5. Phụ thuộc thứ tự nhiều lifecycle method

Tên method hoặc thứ tự khai báo không nên là cơ chế điều khiển thứ tự setup. Gộp các bước cần thứ tự vào một method hoặc helper có thứ tự rõ ràng.

### 13.6. Teardown không chịu được setup một phần

Setup lỗi trước khi tạo đủ resource nhưng teardown giả định mọi field đều khác null. Kiểm tra trạng thái và ownership trước khi cleanup.

### 13.7. Dùng @AfterAll để dọn mọi dữ liệu trong môi trường

Một class có thể chạy cùng lúc với class hoặc pipeline khác. Cleanup chỉ nên tác động tới namespace và resource class sở hữu.

### 13.8. Nhầm dynamic test lifecycle

@BeforeEach không chạy riêng cho từng DynamicTest được tạo bởi @TestFactory. Nếu cần setup riêng cho mỗi trường hợp, thiết kế executable hoặc chọn parameterized test.

## 14. Khác biệt cơ bản khi chuyển từ JUnit 4 sang JUnit Jupiter

Tên annotation của JUnit Jupiter khác với JUnit 4 ở các callback tương ứng:

| Mục đích | JUnit 4 | JUnit Jupiter |
|---|---|---|
| Trước mỗi test | @Before | @BeforeEach |
| Sau mỗi test | @After | @AfterEach |
| Trước class | @BeforeClass | @BeforeAll |
| Sau class | @AfterClass | @AfterAll |
| Test instance lifecycle | Mô hình runner của JUnit 4 | PER_METHOD hoặc PER_CLASS |

Khi chuyển đổi, không chỉ thay tên annotation. Cần kiểm tra:

- JUnit Jupiter mặc định tạo instance mới cho mỗi test method.
- @BeforeAll/@AfterAll mặc định là static, trừ khi dùng PER_CLASS.
- Cơ chế extension khác với JUnit 4 Rule/Runner.
- Parameterized và dynamic tests có lifecycle behavior riêng.
- Cấu hình parallel execution và resource locking cần được xem xét lại.
- Các assertion, assumptions và extension API có package khác.

Không trộn annotation của JUnit 4 và JUnit Jupiter trong cùng class nếu không có chủ đích và cấu hình tương thích rõ. Một class chạy với engine khác nhau có thể không thực thi callback như người viết mong đợi.

## 15. Theo dõi lifecycle trong CI/CD

Lifecycle callback là nơi quan trọng để tạo bằng chứng về setup và cleanup. Báo cáo cần phân biệt test body với trạng thái chuẩn bị tài nguyên.

Nên ghi nhận:

- Test class và test method.
- Run ID, attempt ID và worker ID.
- Lifecycle phase đang thực thi.
- Resource ID hoặc namespace.
- Thời điểm bắt đầu/kết thúc và duration.
- Setup result, test result và teardown result.
- Log, trace hoặc artifact liên quan.
- Resource còn tồn tại sau cleanup nếu có.

### 15.1. Phân biệt các trạng thái

| Trạng thái | Ý nghĩa |
|---|---|
| Setup failed | Không chuẩn bị đủ điều kiện để test body chạy. |
| Test failed | Test body đã chạy và assertion hoặc code thất bại. |
| Test passed, cleanup failed | Hành vi test đạt nhưng tài nguyên chưa được giải phóng đúng. |
| Class setup failed | Dependency cấp class không sẵn sàng; test trong class có thể không chạy. |
| Class cleanup failed | Tài nguyên dùng chung chưa được giải phóng. |
| Aborted/skipped | Test không được thực thi theo điều kiện hoặc chính sách của runner. |

Không gộp tất cả thành một dòng “pipeline failed”. Việc phân loại giúp nhóm xác định lỗi thuộc test, fixture, môi trường hay cleanup.

### 15.2. Timeout và cancellation

Lifecycle method cũng có thể bị treo. Đặt timeout phù hợp cho khởi động container, seed dữ liệu, chờ readiness và cleanup. Nếu job bị hủy, callback có thể không hoàn tất; cần cơ chế cleanup ngoài process cho resource tồn dư.

Không đặt timeout quá ngắn khiến setup bình thường bị đánh dấu lỗi. Dựa trên thời lượng đo và phân vị phù hợp của môi trường.

### 15.3. Lưu bằng chứng trước khi cleanup

Nếu test thất bại, có thể cần lưu screenshot, browser trace, database record ID hoặc response đã làm sạch trước khi @AfterEach đóng resource. Đặt thứ tự rõ ràng giữa capture và cleanup, hoặc dùng extension quản lý failure capture.

Không lưu token, password hoặc dữ liệu cá nhân thật vào artifact. Bằng chứng cần gắn với test ID và run ID để người khác có thể truy cập.

## 16. Checklist review lifecycle

### Phạm vi và lựa chọn annotation

- [ ] Công việc cấp class được đặt ở @BeforeAll/@AfterAll.
- [ ] State riêng cho từng test được đặt ở @BeforeEach/@AfterEach.
- [ ] Test instance lifecycle PER_METHOD/PER_CLASS được lựa chọn có chủ đích.
- [ ] Không dùng @BeforeAll để tạo mutable state chia sẻ không an toàn.
- [ ] Không dùng @AfterAll để cleanup tài nguyên ngoài quyền sở hữu.

### Setup và teardown

- [ ] Setup có điều kiện readiness và timeout.
- [ ] Test có thể chạy riêng, không dựa vào test trước.
- [ ] Teardown chịu được setup một phần.
- [ ] Cleanup idempotent và giới hạn theo owner/namespace.
- [ ] Lỗi cleanup được ghi riêng, không che lỗi gốc.
- [ ] Có cleanup dự phòng khi process bị kill.

### Kế thừa và loại test

- [ ] Thứ tự superclass/subclass được hiểu rõ.
- [ ] Không dựa vào thứ tự ngầm của nhiều lifecycle method cùng cấp.
- [ ] Nested tests có lifecycle phù hợp.
- [ ] Parameterized/repeated tests được tính theo từng invocation.
- [ ] Dynamic tests không giả định @BeforeEach/@AfterEach chạy cho từng DynamicTest.

### CI/CD và song song

- [ ] Resource dùng chung là immutable hoặc thread-safe.
- [ ] PER_CLASS không chia sẻ mutable state ngoài ý muốn.
- [ ] Lock và concurrency limit phản ánh tài nguyên thật.
- [ ] Run/test/resource IDs được ghi trong report.
- [ ] Setup, test và cleanup có trạng thái riêng.
- [ ] Artifact được thu trước khi resource bị đóng nếu cần.
- [ ] Secret và dữ liệu nhạy cảm được redaction.

## Kết luận

@BeforeAll và @AfterAll quản lý tài nguyên hoặc trạng thái dùng chung cho toàn bộ test class. @BeforeEach và @AfterEach quản lý điều kiện riêng của từng test invocation. Chọn đúng phạm vi giúp test độc lập, giảm setup lặp, cleanup đúng tài nguyên và hạn chế flaky test.

Trong JUnit Jupiter, cần hiểu thêm sự khác nhau giữa PER_METHOD và PER_CLASS, quy tắc kế thừa lifecycle, parameterized/repeated tests, dynamic tests và parallel execution. Khi setup, test body và teardown được quan sát riêng, có timeout và gắn với run/test ID, nhóm có thể điều tra chính xác lỗi phát sinh ở giai đoạn nào và duy trì test suite đáng tin cậy trong CI/CD.
