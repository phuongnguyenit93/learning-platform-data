# Extension để quản lý tài nguyên và thu thập bằng chứng

Trong một bộ kiểm thử JUnit, nhiều test cần dùng chung những thao tác chuẩn bị và dọn dẹp như mở browser, tạo thư mục bằng chứng, khởi tạo client, cấp dữ liệu test, ghi log hoặc thu thập screenshot khi thất bại. Nếu mỗi test tự viết lại các thao tác này, code dễ trùng lặp và không nhất quán. Nếu đặt tất cả vào một lớp cha hoặc biến static, vòng đời tài nguyên có thể không còn khớp với vòng đời test, đặc biệt khi chạy song song hoặc khi một bước setup thất bại.

JUnit 5 cung cấp **Extension Model** để bổ sung hành vi vào vòng đời discovery và thực thi test. Extension có thể chuẩn bị tài nguyên, cung cấp tham số cho test, quan sát kết quả, thu thập bằng chứng và giải phóng tài nguyên ở đúng phạm vi. Khi kết hợp `ExtensionContext.Store` với callback phù hợp, nhóm có thể xây dựng một cơ chế dùng chung mà vẫn giữ quyền sở hữu tài nguyên rõ ràng và bảo đảm cleanup.

## 1. Extension Model giải quyết vấn đề gì?

Extension là thành phần tích hợp với JUnit Platform/Jupiter thông qua các interface mở rộng. Thay vì buộc test kế thừa một base class, nhóm có thể đăng ký một hoặc nhiều extension để thêm hành vi vào từng test class, method hoặc suite.

Một extension có thể đảm nhiệm các công việc như:

- Tạo và quản lý tài nguyên như browser, HTTP client, database container hoặc thư mục tạm.
- Cung cấp fixture hoặc object dùng chung qua parameter injection.
- Ghi nhận trạng thái test và thông tin lần chạy.
- Thu thập screenshot, browser console, network log hoặc application log khi test lỗi.
- Thực hiện cleanup và lưu trạng thái cleanup vào báo cáo.
- Áp dụng điều kiện thực thi, tag hoặc cấu hình theo môi trường.

Extension nên tập trung vào một trách nhiệm có thể giải thích được. Ví dụ, `BrowserExtension` sở hữu browser session; `EvidenceExtension` thu thập artifact; `DatabaseExtension` quản lý database fixture. Có thể phối hợp các extension qua fixture hoặc dịch vụ chung, nhưng tránh tạo một extension khổng lồ vừa khởi tạo mọi dịch vụ, vừa quyết định kết quả test, vừa quản lý report và cleanup.

## 2. Các callback chính trong vòng đời JUnit Jupiter

Jupiter cung cấp các callback để extension tham gia ở những thời điểm khác nhau. Chọn đúng callback rất quan trọng vì bằng chứng phải được thu thập trước khi tài nguyên cần chụp hoặc đọc bị đóng.

| Extension interface | Thời điểm gọi | Công việc phù hợp |
| --- | --- | --- |
| `BeforeAllCallback` | Trước các test trong class/container | Khởi động server hoặc tài nguyên dùng chung cho class |
| `BeforeEachCallback` | Trước method `@BeforeEach` của người dùng | Tạo fixture riêng cho mỗi test |
| `BeforeTestExecutionCallback` | Sau `@BeforeEach`, ngay trước test method | Ghi thời điểm bắt đầu hoặc bật trace |
| `AfterTestExecutionCallback` | Ngay sau test method, trước `@AfterEach` | Kiểm tra exception và thu thập screenshot/log khi test lỗi |
| `AfterEachCallback` | Sau method `@AfterEach` của người dùng | Hoàn tất teardown bổ sung hoặc ghi nhận cleanup |
| `AfterAllCallback` | Sau các test trong class/container | Dừng server hoặc tài nguyên dùng chung |
| `TestExecutionExceptionHandler` | Khi test method ném exception | Bắt lỗi test method, chụp bằng chứng rồi ném lại lỗi gốc |
| `LifecycleMethodExecutionExceptionHandler` | Khi method lifecycle của người dùng ném exception | Ghi nhận lỗi ở `@BeforeAll`, `@BeforeEach`, `@AfterEach` hoặc `@AfterAll` |
| `ParameterResolver` | Khi Jupiter cần cung cấp tham số cho constructor/method | Tiêm fixture hoặc resource context vào test |
| `TestWatcher` | Khi Jupiter thông báo kết quả test | Ghi trạng thái success, failure, aborted hoặc disabled |

Thứ tự quan trọng quanh một test method thường là:

```mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant E as Extension
    participant U as User lifecycle/test
    J->>E: BeforeEachCallback
    J->>U: @BeforeEach
    J->>E: BeforeTestExecutionCallback
    J->>U: @Test method
    J->>E: AfterTestExecutionCallback
    J->>U: @AfterEach
    J->>E: AfterEachCallback
    J->>E: TestWatcher result notification
```

Sơ đồ thể hiện các mốc thường dùng quanh test method; thứ tự kết hợp giữa nhiều extension phụ thuộc thứ tự đăng ký và quy tắc của Jupiter. Điểm cần nhớ là `AfterTestExecutionCallback` chạy trước user `@AfterEach`, nên browser hoặc client thường vẫn còn hoạt động để chụp bằng chứng. `TestWatcher` phù hợp để ghi nhận kết quả cuối, nhưng không nên là nơi duy nhất chụp screenshot nếu tài nguyên đã bị teardown trước khi callback được gọi.

## 3. Chọn callback theo loại lỗi cần ghi nhận

Không phải mọi lỗi đều phát sinh trong test method. Lỗi có thể xuất hiện khi tạo fixture, chạy `@BeforeEach`, thực hiện test, chạy `@AfterEach` hoặc đóng resource. Extension cần phân biệt các giai đoạn này để không bỏ lỡ bằng chứng.

| Giai đoạn lỗi | Callback hoặc cơ chế phù hợp | Lưu ý |
| --- | --- | --- |
| Extension chuẩn bị resource thất bại | Bắt lỗi ngay trong callback setup | Ghi lại phần resource đã tạo và thu hồi phần đó |
| User `@BeforeEach` thất bại | `LifecycleMethodExecutionExceptionHandler` | Test method có thể chưa chạy; vẫn cần ghi nhận trạng thái setup |
| Test method thất bại | `TestExecutionExceptionHandler` hoặc `AfterTestExecutionCallback` | Thu thập trước teardown để còn browser/session |
| User `@AfterEach` thất bại | `LifecycleMethodExecutionExceptionHandler` | Có thể resource đã thay đổi; lưu log và lỗi cleanup |
| Đóng resource thất bại | `AutoCloseable`/`CloseableResource` và cơ chế ghi nhận cleanup | Không bỏ qua lỗi đóng; cố gắng đóng các resource còn lại |
| Test kết thúc thành công hoặc bị abort | `TestWatcher` | Ghi kết quả tổng hợp và trạng thái cuối |

Với test method, `ExtensionContext.getExecutionException()` trong `AfterTestExecutionCallback` cho phép kiểm tra exception được ghi nhận trong lần thực thi. Cách này thuận tiện để chụp bằng chứng khi test thất bại. Nếu cần xử lý trực tiếp exception và ném lại lỗi ban đầu, có thể dùng `TestExecutionExceptionHandler`.

Một test có thể thất bại trong `@BeforeEach` trước khi `AfterTestExecutionCallback` được gọi. Vì vậy, nếu setup cũng cần bằng chứng, hãy xử lý lỗi ngay trong extension callback hoặc triển khai `LifecycleMethodExecutionExceptionHandler` cho các lifecycle method liên quan.

## 4. Lưu resource trong ExtensionContext.Store

`ExtensionContext.Store` là nơi phù hợp để lưu trạng thái gắn với một context của JUnit. Mỗi context có thể có store riêng; extension dùng `Namespace` để tránh đụng key với extension khác.

Store có thể giữ fixture, resource manager, metadata hoặc artifact collector. Khi context kết thúc, các resource được đăng ký theo cơ chế closeable của Store sẽ được đóng tự động. Trong các phiên bản JUnit 5 hỗ trợ `ExtensionContext.Store.CloseableResource`, có thể triển khai interface này; kiểm tra API của phiên bản đang dùng để chọn cơ chế `AutoCloseable` tương ứng nếu đã được hỗ trợ.

Ví dụ cấu trúc cơ bản:

```java
final class TestResources implements ExtensionContext.Store.CloseableResource {
    private final Path evidenceDirectory;
    private final WebDriver driver;

    TestResources(Path evidenceDirectory, WebDriver driver) {
        this.evidenceDirectory = evidenceDirectory;
        this.driver = driver;
    }

    Path evidenceDirectory() {
        return evidenceDirectory;
    }

    WebDriver driver() {
        return driver;
    }

    @Override
    public void close() throws Throwable {
        // Đóng browser và dọn thư mục theo thứ tự đã xác định.
    }
}
```

Extension lấy resource từ store:

```java
private static final ExtensionContext.Namespace NAMESPACE =
    ExtensionContext.Namespace.create(EvidenceExtension.class);

private static final String RESOURCES_KEY = "test-resources";

private TestResources resourcesFor(ExtensionContext context) {
    return context.getStore(NAMESPACE).getOrComputeIfAbsent(
        RESOURCES_KEY,
        key -> createTestResources(context),
        TestResources.class
    );
}
```

`getOrComputeIfAbsent` giúp tạo một fixture trong phạm vi store khi chưa có và tái sử dụng fixture đó trong cùng context. Không nên dùng một static map toàn cục để lưu browser hoặc dữ liệu test vì dễ gây rò rỉ trạng thái giữa các test và xung đột khi chạy song song.

### Chọn đúng scope của Store

Store được gắn với `ExtensionContext` mà extension đang nhận. Nếu lấy store từ context của test method, resource có vòng đời theo method. Nếu lấy store từ context class/container, resource có thể được chia sẻ cho nhiều test trong class. Root store có phạm vi rộng hơn và cần quản lý rất cẩn thận.

| Scope | Ví dụ resource | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Test method | Browser session, thư mục evidence, test data riêng | Setup/cleanup mỗi test có thể tốn thời gian |
| Test class/container | Embedded server hoặc container dùng chung | Test có thể làm thay đổi trạng thái chung |
| Root/session | Registry hoặc service dùng chung cho toàn phiên | Dễ giữ resource quá lâu và gây ảnh hưởng giữa suite |

Chọn scope nhỏ nhất đáp ứng nhu cầu. Nếu dùng resource class-scoped, giữ phần nền bất biến hoặc reset trạng thái trước từng test. Tài nguyên có trạng thái mutable như browser session hoặc user đang đăng nhập thường phù hợp với scope method hơn.

## 5. Xây dựng extension quản lý resource và thu thập evidence

Một extension thực tế có thể kết hợp `BeforeEachCallback`, `AfterTestExecutionCallback` và `ParameterResolver`. Nó tạo `TestResources` trước mỗi test, cung cấp resource cho test method và chụp bằng chứng khi test method thất bại.

Ví dụ skeleton:

```java
public final class EvidenceExtension implements
        BeforeEachCallback,
        AfterTestExecutionCallback,
        ParameterResolver {

    private static final ExtensionContext.Namespace NAMESPACE =
        ExtensionContext.Namespace.create(EvidenceExtension.class);
    private static final String KEY = "resources";

    @Override
    public void beforeEach(ExtensionContext context) {
        resourcesFor(context);
    }

    @Override
    public void afterTestExecution(ExtensionContext context) throws Exception {
        Optional<Throwable> failure = context.getExecutionException();
        if (failure.isPresent()) {
            try {
                resourcesFor(context).captureFailureEvidence(context, failure.get());
            } catch (Exception evidenceError) {
                failure.get().addSuppressed(evidenceError);
            }
        }
    }

    @Override
    public boolean supportsParameter(
            ParameterContext parameterContext,
            ExtensionContext extensionContext) {
        return parameterContext.getParameter().getType() == TestResources.class;
    }

    @Override
    public Object resolveParameter(
            ParameterContext parameterContext,
            ExtensionContext extensionContext) {
        return resourcesFor(extensionContext);
    }

    private TestResources resourcesFor(ExtensionContext context) {
        return context.getStore(NAMESPACE).getOrComputeIfAbsent(
            KEY,
            key -> createTestResources(context),
            TestResources.class
        );
    }

    private TestResources createTestResources(ExtensionContext context) {
        // Tạo thư mục artifact, browser/client và metadata cho test hiện tại.
        return TestResources.create(context);
    }
}
```

Đây là skeleton minh họa; `TestResources.create()` và `captureFailureEvidence()` là phần triển khai của dự án. `TestResources` cần triển khai cơ chế closeable tương thích với phiên bản JUnit đang sử dụng để Store giải phóng nó khi context kết thúc.

Test sử dụng extension:

```java
@ExtendWith(EvidenceExtension.class)
class CheckoutTest {

    @Test
    void showsPaidOrderAfterSuccessfulCallback(TestResources resources) {
        resources.checkoutClient().completePayment();
        assertEquals("PAID", resources.checkoutClient().orderStatus());
    }
}
```

Vì extension tạo fixture trong `BeforeEachCallback`, tham số `TestResources` có thể được resolver cung cấp cho test method. Khi test method kết thúc với exception, `AfterTestExecutionCallback` kiểm tra exception và thu thập evidence trước khi các `@AfterEach` của người dùng và teardown cuối cùng đóng browser.

## 6. Thu thập screenshot, log và metadata từ extension

Evidence collector nên thu thập những artifact có giá trị chẩn đoán và gắn chúng với định danh test. Không nên chỉ tạo file ảnh mà thiếu thông tin môi trường, thời gian và nguyên nhân thất bại.

Một bộ evidence có thể gồm:

- Screenshot tại trạng thái lỗi.
- Browser console log và network trace/HAR đã được xử lý dữ liệu nhạy cảm.
- Application log hoặc log từ service test đang gọi.
- Video nếu lỗi phụ thuộc chuỗi thao tác hoặc timing.
- Timestamp, timezone, run ID, test ID và build ID.
- Browser/device, phiên bản runtime và môi trường.
- Exception type, message và stack trace.
- Correlation ID, request ID hoặc event ID nếu có.

Ví dụ cấu trúc artifact:

```text
test-artifacts/
  run-2026-12-11-042/
    CheckoutTest_showsPaidOrderAfterSuccessfulCallback/
      metadata.json
      failure.png
      browser-console.log
      network-redacted.har
      application.log
```

Tên file cần ổn định và không phụ thuộc vào ký tự đặc biệt trong display name. Có thể tạo tên từ run ID, class, method và một mã duy nhất; lưu tên test đầy đủ trong metadata. Khi chạy song song, mỗi test phải có thư mục riêng để không ghi đè artifact của test khác.

### Tách giao diện collector khỏi công cụ cụ thể

Nên định nghĩa một abstraction như `EvidenceCollector` hoặc `EvidenceSource` để extension không phụ thuộc trực tiếp vào Selenium, Playwright, Appium hoặc logger cụ thể. Adapter theo công cụ sẽ biết cách lấy screenshot, console hoặc trace. Cách này giúp thay công cụ mà không phải sửa logic lifecycle và lưu metadata.

## 7. Bắt lỗi test mà không che mất exception gốc

Khi test method thất bại, việc thu thập bằng chứng cũng có thể thất bại. Ví dụ browser đã crash nên không thể chụp screenshot, hoặc artifact directory không ghi được. Nếu exception từ collector thay thế exception assertion ban đầu, nhóm có thể mất nguyên nhân thật của defect.

Nguyên tắc xử lý:

1. Giữ exception của test làm lỗi chính.
2. Thử thu thập từng loại evidence độc lập; screenshot lỗi không nên ngăn việc lưu log.
3. Nếu collector thất bại, gắn lỗi đó làm suppressed exception hoặc ghi vào metadata cleanup/evidence failure.
4. Tiếp tục cleanup các resource còn lại.
5. Báo rõ artifact nào đã thu thập thành công và artifact nào thất bại.

Ví dụ trong `AfterTestExecutionCallback` ở trên, nếu `captureFailureEvidence()` ném exception, lỗi đó được gắn vào exception gốc. Trong triển khai thực tế, collector nên chia thành các bước nhỏ và bắt lỗi từng nguồn để vẫn lưu được log nếu screenshot không khả dụng.

Nếu muốn bắt trực tiếp exception của test method, `TestExecutionExceptionHandler` cũng có thể chụp evidence rồi ném lại `Throwable` ban đầu. Không nên vừa chụp đầy đủ ở handler vừa chụp lại toàn bộ ở callback mà không có cơ chế dedup, vì có thể tạo file trùng và tăng thời gian test.

## 8. Thu thập lỗi trong lifecycle method

Test có thể thất bại trước khi test method bắt đầu, ví dụ user `@BeforeEach` không tạo được dữ liệu hoặc `@AfterEach` không xóa được fixture. `AfterTestExecutionCallback` chỉ bao quanh phần thực thi test method, nên không bao phủ mọi lỗi lifecycle.

`LifecycleMethodExecutionExceptionHandler` cho phép extension xử lý exception phát sinh trong các lifecycle method do người dùng khai báo. Có thể dùng nó để ghi nhận tên lifecycle phase, exception và metadata của context. Nếu resource đã được tạo trước đó, extension có thể cố gắng thu thập log hoặc trạng thái còn khả dụng.

Không nên giả định browser luôn còn hoạt động khi `@AfterEach` thất bại. Có thể user teardown đã đóng browser trước khi ném lỗi. Trong trường hợp đó, ưu tiên lưu exception, log đã có và trạng thái resource; collector phải xử lý tình huống screenshot không thể lấy được.

Lỗi xảy ra trong chính extension callback cũng cần được xử lý ngay trong extension. Exception handler của user lifecycle method không tự động biến mọi lỗi bên trong extension thành lỗi có thể khôi phục.

## 9. Dùng ParameterResolver để cung cấp fixture cho test

`ParameterResolver` giúp test nhận resource thông qua tham số constructor hoặc method thay vì truy cập static field. Điều này làm dependency của test rõ ràng hơn và giúp fixture được quản lý bởi extension.

Ví dụ:

```java
@ExtendWith(EvidenceExtension.class)
class UserProfileTest {

    @Test
    void displaysProfile(TestResources resources) {
        resources.userClient().openProfile();
        assertTrue(resources.page().contains("Profile"));
    }
}
```

Resolver cần kiểm tra đúng kiểu tham số và chỉ hỗ trợ kiểu mà extension thực sự sở hữu. Nếu nhiều extension cùng hỗ trợ một tham số, có thể xảy ra xung đột resolver; nên dùng kiểu fixture riêng, qualifier/annotation hoặc cấu hình đăng ký rõ ràng để tránh mơ hồ.

Không nên tiêm một service locator quá rộng chứa mọi dependency của hệ thống vào mọi test. Chỉ cung cấp những resource cần thiết để test thể hiện được dependency thật của nó.

## 10. Đăng ký extension

Jupiter hỗ trợ một số cách đăng ký extension. Chọn cách phù hợp với phạm vi sử dụng và khả năng cấu hình.

### Đăng ký trên class bằng `@ExtendWith`

```java
@ExtendWith(EvidenceExtension.class)
class PaymentTest {
    // Tests
}
```

Đây là cách rõ ràng khi một class cần extension cụ thể. Có thể đăng ký nhiều extension trong annotation hoặc dùng composed annotation của dự án để chuẩn hóa nhóm extension.

### Đăng ký bằng `@RegisterExtension`

```java
@RegisterExtension
static final EvidenceExtension evidence = new EvidenceExtension();
```

`@RegisterExtension` hữu ích khi cần tạo extension instance với cấu hình cụ thể. Field static thường được đăng ký ở phạm vi class và có thể tham gia callback class-level; field instance được đăng ký sau khi test instance được tạo và có phạm vi callback tương ứng. Cần đọc quy tắc của Jupiter về thứ tự và callback được hỗ trợ cho loại field đăng ký.

### Đăng ký tự động qua ServiceLoader

JUnit Jupiter có cơ chế auto-detection extension khi được bật bằng cấu hình phù hợp và extension được khai báo qua ServiceLoader. Cách này phù hợp với extension dùng chung toàn dự án, nhưng có thể làm hành vi test ít hiển thị hơn. Chỉ bật khi nhóm có chính sách rõ về extension toàn cục, phiên bản và ảnh hưởng tới mọi test.

Ưu tiên đăng ký tường minh cho extension có tác động lớn như khởi động container, ghi evidence hoặc thay đổi điều kiện thực thi. Khi bật extension toàn cục, phải có tài liệu cho biết nó chạy ở đâu, resource nào được tạo và cách tắt trong trường hợp cần chẩn đoán.

## 11. Phân biệt resource scope và test instance lifecycle

JUnit có test instance lifecycle như `PER_METHOD` và `PER_CLASS`. Đây là cách JUnit tạo instance của test class; nó không đồng nghĩa trực tiếp với scope của `ExtensionContext.Store`.

| Khái niệm | Điều khiển điều gì? | Ví dụ |
| --- | --- | --- |
| Test instance lifecycle | Khi nào instance của test class được tạo | Một instance cho mỗi method hoặc một instance cho cả class |
| ExtensionContext.Store scope | Trạng thái extension sống theo context nào | Resource riêng cho method hoặc dùng chung trong class context |
| Resource lifecycle | Khi nào tài nguyên thực được mở và đóng | Browser session, server, connection, thư mục evidence |

Không nên suy ra rằng `PER_CLASS` tự động khiến mọi resource được chia sẻ đúng cách. Extension vẫn cần chọn store context phù hợp và quản lý đồng bộ nếu test chạy song song. Tương tự, `PER_METHOD` không tự bảo đảm fixture ngoài database hoặc browser được reset.

## 12. Chạy song song và bảo đảm thread safety

Khi bật parallel execution, nhiều test có thể chạy đồng thời. Extension không được giữ trạng thái mutable trong static field nếu trạng thái đó thuộc một test cụ thể.

Các nguyên tắc cần áp dụng:

- Lưu resource theo `ExtensionContext.Store` của đúng test/container.
- Dùng namespace riêng cho extension và key có ý nghĩa.
- Tạo artifact directory riêng cho mỗi test invocation.
- Không chia sẻ browser session hoặc dữ liệu mutable giữa các test nếu không có cơ chế đồng bộ.
- Nếu extension instance có state, bảo đảm thread-safe hoặc tạo instance theo scope thích hợp.
- Không giữ một danh sách resource toàn cục rồi đóng tất cả khi một test kết thúc.
- Khi dùng resource class-scoped, quy định rõ test nào được truy cập và cách reset trạng thái.

Với parameterized test, mỗi invocation có thể cần artifact path riêng. Dùng display name hoặc unique ID của context để phân biệt invocation; làm sạch ký tự không hợp lệ trước khi tạo tên file. Không dựa vào index tạm thời nếu thứ tự invocation có thể thay đổi.

## 13. Quản lý cleanup bằng Store và AutoCloseable

Store có thể tự đóng resource khi context kết thúc nếu resource triển khai closeable interface được JUnit hỗ trợ. Đây là cách thuận tiện để cleanup vẫn diễn ra khi test ném exception.

Ví dụ `TestResources.close()` nên:

1. Đóng các resource con trước resource cha.
2. Cố gắng đóng mọi resource kể cả khi một thao tác close thất bại.
3. Giữ exception đầu tiên và gắn lỗi tiếp theo thành suppressed exception.
4. Ghi resource ID, test ID và run ID nếu cleanup không hoàn tất.
5. Có timeout hoặc giới hạn chờ đối với browser, process và container.

Không gọi `close()` thủ công ở cả `AfterEachCallback` và Store nếu Store cũng tự động đóng cùng object, trừ khi class được thiết kế idempotent và có trạng thái đóng rõ ràng. Đóng hai lần có thể gây lỗi hoặc che giấu sai sót ownership.

Nếu extension cần cleanup theo thứ tự cụ thể, hãy đóng gói nhiều resource vào một `TestResources` composite và điều khiển thứ tự trong một phương thức `close()`. Điều này rõ ràng hơn việc dựa vào thứ tự không được đảm bảo giữa nhiều object riêng lẻ trong Store.

## 14. Tổ chức Evidence Collector thành các thành phần nhỏ

Evidence collector nên có thể mở rộng theo công cụ và loại bằng chứng. Một thiết kế đơn giản có thể gồm:

| Thành phần | Trách nhiệm |
| --- | --- |
| `EvidenceExtension` | Tham gia JUnit lifecycle, quyết định thời điểm thu thập |
| `TestResources` | Sở hữu browser/client/temp directory và đóng chúng |
| `EvidenceCollector` | Điều phối việc thu thập artifact |
| `ScreenshotSource` | Lấy screenshot từ browser hoặc thiết bị |
| `LogSource` | Thu thập console, application hoặc runner log |
| `EvidenceManifestWriter` | Ghi metadata, timestamp và liên kết artifact |
| `ArtifactStore` | Lưu file vào thư mục hoặc hệ thống lưu trữ phù hợp |

Giao diện minh họa:

```java
interface EvidenceCollector {
    void captureFailure(
        ExtensionContext context,
        TestResources resources,
        Throwable failure
    ) throws Exception;
}
```

Collector có thể gọi nhiều source độc lập. Nếu screenshot thất bại do browser crash, nó vẫn có thể lưu application log và metadata. Mỗi artifact cần được ghi vào manifest với loại, đường dẫn, thời điểm và trạng thái thu thập.

## 15. Bảo vệ thông tin nhạy cảm trong evidence

Extension thường thu thập tự động nên có thể lưu nhiều dữ liệu hơn người kiểm thử dự định. Screenshot, HAR, console log hoặc application log có thể chứa cookie, token, thông tin cá nhân và payload nghiệp vụ.

Trước khi lưu hoặc đính kèm artifact:

- Dùng tài khoản và dữ liệu test tổng hợp.
- Che hoặc loại bỏ token, cookie, password, OTP và header xác thực.
- Giới hạn log ở mức cần thiết cho chẩn đoán.
- Chỉ lưu artifact vào vị trí có quyền truy cập phù hợp.
- Phân biệt bản gốc và bản đã redaction.
- Áp dụng retention policy và tránh giữ artifact vô thời hạn.
- Không ghi secret vào tên file, metadata hoặc exception message.

Nếu chính sách yêu cầu không lưu dữ liệu nhạy cảm, cần cấu hình nguồn thu thập để loại bỏ trước khi ghi file. Redaction sau khi đã lưu không thay thế được yêu cầu ngăn dữ liệu nhạy cảm đi vào artifact store.

## 16. Ví dụ luồng hoàn chỉnh: chụp bằng chứng khi checkout thất bại

Giả sử `CheckoutTest` mở trang thanh toán, tạo đơn và xác minh trạng thái `PAID`. Extension cần tạo browser session và thư mục artifact trước test; nếu assertion thất bại, extension chụp screenshot và lưu console log; sau đó Store đóng browser và dọn tài nguyên.

```mermaid
flowchart TD
    A[JUnit starts test context] --> B[BeforeEachCallback creates resources]
    B --> C[Store owns TestResources]
    C --> D[ParameterResolver injects fixture]
    D --> E[Test method executes]
    E --> F{Test exception?}
    F -->|Yes| G[AfterTestExecution captures screenshot and logs]
    F -->|No| H[Record successful outcome]
    G --> I[Write evidence manifest]
    H --> J[Close context]
    I --> J
    J --> K[Store closes resources]
    K --> L[TestWatcher/report records final status]
```

Quy trình vận hành:

1. `BeforeEachCallback` tạo thư mục artifact riêng và browser session.
2. Extension lưu `TestResources` vào Store của test context.
3. `ParameterResolver` cung cấp `TestResources` cho test method.
4. Test thực hiện checkout và assertion.
5. Nếu test lỗi, `AfterTestExecutionCallback` đọc execution exception và yêu cầu collector chụp screenshot, lấy console log và ghi metadata.
6. Collector ghi manifest chứa test ID, run ID, build, environment, timestamp và danh sách artifact.
7. Khi context kết thúc, Store đóng `TestResources`; browser được quit và thư mục tạm được dọn theo policy.
8. `TestWatcher` ghi trạng thái cuối và đường dẫn evidence vào báo cáo.

Nếu bước chụp screenshot lỗi, collector vẫn cố gắng lưu log. Nếu browser không đóng được, cleanup error được ghi nhận và không làm mất exception assertion gốc. Nếu `@BeforeEach` thất bại trước test method, extension cần xử lý riêng lifecycle failure vì callback sau test method có thể không được gọi.

## 17. Các sai lệch thường gặp

| Sai lệch | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chụp screenshot trong `TestWatcher` sau khi resource đã đóng | Không còn browser để lấy ảnh | Thu thập ở `AfterTestExecutionCallback` hoặc exception handler phù hợp |
| Lưu resource trong static field | Test chạy song song có thể dùng chung hoặc đóng nhầm resource | Dùng Store theo context |
| Dùng root store cho resource riêng từng test | Resource sống quá lâu và trạng thái rò rỉ | Chọn method/class scope đúng mục tiêu |
| Đóng resource thủ công và để Store đóng lần nữa | Double close hoặc lỗi teardown | Chỉ định một owner và một cơ chế đóng |
| Collector ném exception thay exception test | Mất nguyên nhân lỗi gốc | Giữ exception gốc, gắn lỗi capture thành suppressed |
| Chỉ bắt lỗi trong test method | Bỏ sót lỗi setup/teardown | Xử lý lifecycle method exception riêng |
| Một extension quản lý mọi thứ | Khó bảo trì và khó kiểm thử extension | Tách resource manager, collector và artifact writer |
| Không tách artifact path theo invocation | Test song song ghi đè bằng chứng | Dùng unique ID/run ID cho mỗi test invocation |
| Lưu HAR hoặc screenshot chưa redacted | Có thể lộ credential và dữ liệu cá nhân | Kiểm tra và redaction theo policy trước khi chia sẻ |
| Giả định dynamic test có lifecycle như `@Test` | Setup/teardown có thể không chạy theo từng dynamic node | Thiết kế scope phù hợp với factory/container và kiểm tra quy tắc Jupiter |

## 18. Checklist thiết kế extension quản lý resource và evidence

Trước khi dùng extension trong suite, hãy xác nhận:

- [ ] Extension có trách nhiệm và phạm vi sử dụng rõ ràng.
- [ ] Callback được chọn đúng với thời điểm setup, test execution, evidence capture và teardown.
- [ ] Resource được lưu trong Store của đúng context và có namespace riêng.
- [ ] Scope method, class hoặc root phù hợp với vòng đời thực tế của resource.
- [ ] Resource có cơ chế close tự động tương thích với phiên bản JUnit.
- [ ] Cleanup đóng theo thứ tự phụ thuộc và vẫn tiếp tục khi một bước close thất bại.
- [ ] Exception thu thập evidence không che exception test gốc.
- [ ] Lỗi trong `@BeforeEach`/`@AfterEach` được xử lý riêng khi cần.
- [ ] ParameterResolver chỉ hỗ trợ kiểu tham số thuộc extension.
- [ ] Test chạy song song không chia sẻ mutable resource ngoài kiểm soát.
- [ ] Artifact được gắn test ID, run ID, timestamp, build và environment.
- [ ] Evidence được redaction và lưu theo quyền truy cập/retention policy.
- [ ] Có test riêng cho chính extension: setup fail, test fail, capture fail, cleanup fail và parallel execution.

JUnit Extension Model giúp đưa quản lý tài nguyên và thu thập bằng chứng vào đúng vòng đời test. `ExtensionContext.Store` giữ resource theo phạm vi rõ ràng, callback xác định thời điểm cần chuẩn bị hoặc ghi nhận, `ParameterResolver` cung cấp fixture cho test và cơ chế closeable bảo đảm cleanup khi context kết thúc. Khi extension giữ được exception gốc, xử lý cả lỗi lifecycle và tách collector thành các thành phần nhỏ, bộ test có thể tạo bằng chứng nhất quán mà vẫn an toàn khi chạy song song trong CI/CD.
