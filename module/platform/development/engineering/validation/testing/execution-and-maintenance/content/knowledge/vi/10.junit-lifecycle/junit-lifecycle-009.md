# Chạy test độc lập, theo lớp và theo suite

JUnit cho phép chọn phạm vi kiểm thử từ một method, một test class đến một test suite gồm nhiều class hoặc package. Chọn đúng phạm vi giúp developer tái hiện lỗi nhanh, kiểm tra thay đổi trong một lớp và chạy bộ kiểm thử có mục đích rõ ràng trong CI/CD. Tuy nhiên, kết quả của một lần chạy chỉ có ý nghĩa khi test tự chuẩn bị điều kiện cần, không phụ thuộc thứ tự chạy và được thực thi trên đúng build, cấu hình, dữ liệu.

Trong vận hành kiểm thử, cần phân biệt **cách chọn test** với **vòng đời của test**. Selector xác định test nào được khám phá và chạy. Lifecycle xác định fixture được tạo, sử dụng và giải phóng khi test method, class hoặc suite thực thi. Một test chạy độc lập phải có đủ điều kiện tiên quyết; chạy theo class hoặc suite có thể làm lộ lỗi chia sẻ trạng thái, thứ tự hoặc tài nguyên.

Bài này sử dụng JUnit 5, gồm JUnit Jupiter cho mô hình test và lifecycle, JUnit Platform cho discovery/launcher, cùng Suite Engine để tổ chức suite. Các lệnh minh họa dùng Gradle, Maven và ConsoleLauncher; cú pháp cụ thể cần khớp phiên bản plugin và cấu hình của repository.

## 1. Ba cấp độ thực thi

Ba phạm vi thường dùng:

| Phạm vi | Chọn gì | Khi nào phù hợp |
|---|---|---|
| Test độc lập | Một test method hoặc một invocation cụ thể | Tái hiện defect, kiểm tra nhanh hành vi vừa sửa |
| Theo lớp | Tất cả test được khám phá trong một class | Kiểm tra đầy đủ hành vi của một thành phần |
| Theo suite | Nhóm test được khai báo theo class, package hoặc tag | Smoke, regression, integration hoặc release |

Chạy một test method thường cho phản hồi nhanh nhất, nhưng có thể không phát hiện lỗi tương tác với test khác hoặc tài nguyên dùng chung. Chạy cả class mở rộng phạm vi để kiểm tra các tình huống liên quan. Suite tạo một hợp đồng rõ ràng về tập test cần chạy ở một giai đoạn của pipeline.

Không nên dùng số lượng test đã chạy làm thước đo duy nhất cho mức độ bao phủ. Cần biết selector, test được discovery, test thực thi, test bị bỏ qua và các điều kiện môi trường đi kèm.

## 2. JUnit 5 gồm những thành phần nào?

JUnit 5 là tên gọi chung cho ba thành phần chính:

- **JUnit Platform:** nền tảng để khám phá và khởi chạy test; build tool, IDE hoặc ConsoleLauncher có thể gọi nền tảng này.
- **JUnit Jupiter:** programming model và engine cho test viết bằng các annotation như `@Test`, `@BeforeEach`, `@ParameterizedTest`.
- **JUnit Vintage:** engine tương thích để chạy test viết theo JUnit 3 hoặc JUnit 4 trong môi trường JUnit Platform.

Khi chạy một selector, Platform chuyển yêu cầu discovery đến engine phù hợp. Jupiter tìm các test method và lifecycle callback; Suite Engine xử lý các class được khai báo bằng `@Suite` rồi chuyển các selector bên trong đến Platform.

Luồng khái quát:

~~~text
Gradle / Maven / IDE / ConsoleLauncher
                 |
                 v
           JUnit Platform
                 |
        +--------+---------+
        |                  |
        v                  v
   Jupiter Engine      Suite Engine
        |                  |
        v                  v
  @Test methods       @Suite selectors
        |                  |
        +--------+---------+
                 |
                 v
        Test execution events
                 |
                 v
        Reports and evidence
~~~

JUnit Platform không tự quyết định mọi quy tắc build của dự án. Gradle hoặc Maven vẫn chịu trách nhiệm biên dịch, chọn task, cấp classpath và xuất report. Vì vậy, khi selector không tìm thấy test, cần kiểm tra cả cấu hình runner và cách test được khai báo.

## 3. Chuẩn bị dự án để chạy bằng JUnit Platform

Dự án cần có engine tương ứng với test và build tool được cấu hình dùng JUnit Platform. Với JUnit Jupiter, dependency phổ biến là `junit-jupiter`. Nếu sử dụng suite annotation, bổ sung `junit-platform-suite` tương thích với bộ phiên bản JUnit đang dùng.

Ví dụ Gradle Kotlin DSL:

~~~kotlin
dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.junit.platform:junit-platform-suite")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Ví dụ Maven có thể quản lý các phiên bản qua JUnit BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>5.11.4</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.junit.platform</groupId>
        <artifactId>junit-platform-suite</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Các phiên bản trên chỉ là ví dụ về cách quản lý phiên bản đồng bộ. Dự án nên chọn một JUnit BOM phù hợp và giữ các module cùng hệ phiên bản. Với Maven Surefire, dùng phiên bản plugin hỗ trợ JUnit Platform; với Gradle, bật `useJUnitPlatform()` cho task test.

## 4. Viết test class và test method có thể được chọn riêng

JUnit Jupiter dùng `@Test` để đánh dấu method kiểm thử. Class và method có thể để package-private; không cần khai báo `public` cho mọi test như một số framework cũ.

Ví dụ:

~~~java
package com.acme.orders;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderPricingTest {

    @Test
    void calculatesSubtotalForOneItem() {
        var pricing = new OrderPricing();
        var total = pricing.subtotal(3, 120);

        assertEquals(360, total);
    }

    @Test
    void rejectsNegativeQuantity() {
        var pricing = new OrderPricing();

        assertEquals(
            "Quantity must be positive",
            pricing.validateQuantity(-1)
        );
    }
}
~~~

Tên method nên mô tả hành vi và điều kiện chính. Khi cần chạy lại một test cụ thể, tên class và method tạo thành selector dễ đọc. Tránh overload nhiều test method cùng tên nếu build tool hoặc selector không thể phân biệt rõ chữ ký; nếu có overload, dùng cú pháp method selector có chữ ký đầy đủ mà runner hỗ trợ.

Test cần tự chuẩn bị dữ liệu và fixture của nó. Không dựa vào việc một test khác đã chạy trước đó để tạo khách hàng, đơn hàng hoặc cấu hình cần thiết.

## 5. Chạy một test method độc lập bằng Gradle

Với Gradle, tùy chọn `--tests` nhận tên class hoặc pattern có thể bao gồm method:

~~~bash
./gradlew test --tests "com.acme.orders.OrderPricingTest.calculatesSubtotalForOneItem"
~~~

Chạy tất cả test trong class:

~~~bash
./gradlew test --tests "com.acme.orders.OrderPricingTest"
~~~

Chạy theo pattern nếu class nằm trong nhiều package hoặc tên cần lọc:

~~~bash
./gradlew test --tests "*OrderPricingTest"
~~~

Gradle chỉ chạy các test khớp filter trong task được gọi. Nếu dự án có nhiều source set hoặc task như `integrationTest`, cần chọn đúng task:

~~~bash
./gradlew integrationTest --tests "com.acme.orders.OrderApiIT.createsOrder"
~~~

Tên task và test class là quy ước của dự án. Nếu lệnh hoàn tất nhưng không chạy test nào, kiểm tra task, source set, package, tên method, test engine và filter trước khi kết luận test đã PASS.

## 6. Chạy một test method độc lập bằng Maven

Với Maven Surefire, có thể chọn class và method bằng thuộc tính `-Dtest`:

~~~bash
mvn -Dtest=OrderPricingTest#calculatesSubtotalForOneItem test
~~~

Chạy toàn bộ class:

~~~bash
mvn -Dtest=OrderPricingTest test
~~~

Chạy nhiều class theo pattern:

~~~bash
mvn -Dtest=OrderPricingTest,OrderDiscountTest test
~~~

Cú pháp chọn method phụ thuộc phiên bản Surefire và provider đang dùng. Dự án nên xác nhận phiên bản plugin hỗ trợ method filtering và lưu cách gọi chuẩn trong tài liệu phát triển. Nếu tên method có ký tự đặc biệt hoặc overload, tham khảo cú pháp của phiên bản Surefire được pin.

Không nhầm `-Dtest` của Surefire với `-Dincludes` hoặc cấu hình của các plugin khác. Một task có thể không dùng Surefire, ví dụ integration test được thực thi qua Failsafe; khi đó phải chọn đúng plugin và phase.

## 7. Chọn test bằng JUnit Platform ConsoleLauncher

ConsoleLauncher cho phép dùng selector trực tiếp mà không phụ thuộc cú pháp `--tests` của Gradle hoặc `-Dtest` của Maven. Nó cần có JUnit Platform Console standalone hoặc runtime classpath tương ứng.

Chạy một class:

~~~bash
java -jar junit-platform-console-standalone.jar execute \
  --select-class com.acme.orders.OrderPricingTest
~~~

Chạy một method:

~~~bash
java -jar junit-platform-console-standalone.jar execute \
  --select-method "com.acme.orders.OrderPricingTest#calculatesSubtotalForOneItem"
~~~

Chạy một package:

~~~bash
java -jar junit-platform-console-standalone.jar execute \
  --select-package com.acme.orders
~~~

Quét classpath để khám phá test:

~~~bash
java -jar junit-platform-console-standalone.jar execute \
  --scan-classpath
~~~

Quét classpath rộng có thể chạy nhiều test hơn dự kiến. Trong CI, nên ưu tiên selector tường minh hoặc cấu hình scan có giới hạn để phạm vi lần chạy dễ giải thích.

## 8. Chạy test từ IDE

IDE thường cung cấp lệnh Run hoặc Debug ngay cạnh test method, class hoặc suite. Cách này thuận tiện khi điều tra lỗi vì có thể đặt breakpoint, xem biến và chạy lại nhanh.

Khi dùng IDE, cần xác nhận:

- Run configuration đang chọn đúng module và test source set.
- JDK và classpath khớp cấu hình dự án.
- Environment variables, system properties và working directory đúng.
- Profile, feature flag và endpoint phù hợp với môi trường test.
- IDE đang dùng JUnit Platform nếu dự án yêu cầu.
- Kết quả không phụ thuộc vào cấu hình cá nhân chưa được ghi trong repository.

Một test pass trong IDE nhưng fail trong CI có thể do JDK, timezone, locale, biến môi trường, dữ liệu, working directory hoặc phiên bản dependency khác nhau. Ghi lại các khác biệt cần thiết trước khi kết luận lỗi chỉ xuất hiện ở CI.

## 9. Vòng đời cơ bản của một test method

JUnit Jupiter cung cấp các callback để chuẩn bị và giải phóng fixture. Với mỗi test method, thứ tự thường gặp là:

~~~text
@BeforeAll
    |
    v
@BeforeEach
    |
    v
@Test
    |
    v
@AfterEach
    |
    v
@AfterAll
~~~

`@BeforeAll` chạy một lần trước các test trong class; `@AfterAll` chạy sau khi các test của class hoàn tất. `@BeforeEach` và `@AfterEach` chạy quanh từng test method.

Ví dụ:

~~~java
class OrderServiceTest {

    private OrderRepository repository;
    private OrderService service;

    @BeforeAll
    static void startSharedDependency() {
        // Khởi động dependency dùng chung cho class nếu cần.
    }

    @BeforeEach
    void setUp() {
        repository = new InMemoryOrderRepository();
        service = new OrderService(repository);
    }

    @Test
    void createsOrder() {
        var order = service.createOrder("C-100");

        assertEquals("C-100", order.customerId());
    }

    @AfterEach
    void tearDown() {
        repository.clear();
    }

    @AfterAll
    static void stopSharedDependency() {
        // Giải phóng dependency đã khởi động ở BeforeAll.
    }
}
~~~

Đây là ví dụ minh họa; nếu repository chỉ tồn tại trong bộ nhớ và không giữ tài nguyên bên ngoài, có thể không cần `@AfterEach`. Với file, socket, connection hoặc executor, nên dùng cơ chế đóng tài nguyên phù hợp và bảo đảm teardown chạy khi assertion thất bại.

## 10. PER_METHOD và PER_CLASS

JUnit Jupiter mặc định dùng `TestInstance.Lifecycle.PER_METHOD`: tạo instance test class mới cho mỗi test method. Điều này giúp giảm chia sẻ state qua field của object test.

Ví dụ khai báo rõ:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_METHOD)
class CartServiceTest {
    // Mỗi test method có instance riêng.
}
~~~

Với `PER_CLASS`, một instance được dùng cho mọi test method trong class:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class CartServiceTest {

    private Cart cart;

    @BeforeAll
    void createSharedFixture() {
        cart = new Cart();
    }

    @Test
    void addsFirstItem() {
        cart.add("BOOK");
        assertEquals(1, cart.itemCount());
    }
}
~~~

`PER_CLASS` cho phép `@BeforeAll` và `@AfterAll` không cần static, nhưng field mutable có thể giữ trạng thái từ test trước. Nếu một test thêm item và không reset, test tiếp theo có thể phụ thuộc vào thứ tự. Chỉ dùng `PER_CLASS` khi fixture được thiết kế để chia sẻ an toàn hoặc được reset rõ ràng.

Không dùng thứ tự test để che giấu state leakage. Việc đặt `@TestMethodOrder` chỉ xác định thứ tự, không làm cho test độc lập hơn.

## 11. Chạy cả một class và kiểm tra tính độc lập

Chạy theo class phù hợp khi cần xác minh mọi test trong một thành phần. Ví dụ, một class service có thể bao gồm test cho dữ liệu hợp lệ, dữ liệu biên, lỗi nghiệp vụ và quyền truy cập.

Trước khi dùng class làm đơn vị kiểm thử thường xuyên:

- Mỗi test tự tạo dữ liệu cần thiết hoặc dùng fixture bất biến.
- Test không dựa vào thứ tự method.
- Cleanup của một test không xóa dữ liệu test khác đang dùng.
- Field mutable được reset ở scope phù hợp.
- Tài nguyên ngoài được đóng hoặc trả về pool.
- Test có timeout cho thao tác chờ.
- Mỗi test có assertion gắn với hành vi cụ thể.

Có thể chạy từng method riêng rồi chạy cả class. Nếu từng method đều pass nhưng class fail, xem xét state leakage, tài nguyên dùng chung, thứ tự, concurrency hoặc dữ liệu bị thay đổi giữa các test.

## 12. Dùng suite để gom nhiều class

JUnit Platform Suite cho phép khai báo một class suite bằng `@Suite` và chọn các class cần chạy bằng `@SelectClasses`.

Ví dụ:

~~~java
package com.acme.orders;

import org.junit.platform.suite.api.SelectClasses;
import org.junit.platform.suite.api.Suite;
import org.junit.platform.suite.api.SuiteDisplayName;

@Suite
@SuiteDisplayName("Order regression suite")
@SelectClasses({
    OrderPricingTest.class,
    OrderApiTest.class,
    OrderValidationTest.class
})
public class OrderRegressionSuite {
}
~~~

Suite class là nơi khai báo phạm vi lựa chọn. Các test method thực tế vẫn nằm trong class test riêng. Khi suite chạy, JUnit Platform khám phá các test được chọn và thực thi bằng engine phù hợp.

Không cần sao chép test method vào suite. Không nên đặt logic nghiệp vụ hoặc dữ liệu test phức tạp trong suite class; hãy để fixture và lifecycle ở test class hoặc extension chịu trách nhiệm.

## 13. Chọn suite theo package

Nếu một suite cần bao gồm toàn bộ test được khám phá trong một hoặc nhiều package, dùng `@SelectPackages`:

~~~java
@Suite
@SuiteDisplayName("Order and payment integration suite")
@SelectPackages({
    "com.acme.orders",
    "com.acme.payments.integration"
})
public class OrderPaymentIntegrationSuite {
}
~~~

Package selector có thể kéo thêm test mới được thêm vào package sau này. Điều này thuận tiện khi muốn suite tự mở rộng, nhưng cũng có thể làm thời gian chạy tăng hoặc vô tình đưa test chậm vào pipeline.

Nếu phạm vi cần ổn định, chọn class tường minh hoặc kết hợp package với tag filter. Khi một package được dùng chung cho unit và integration test, nên phân loại rõ bằng tag hoặc cấu trúc source set.

## 14. Lọc suite bằng tag

Tag giúp chọn test theo mục đích hoặc đặc tính. Có thể gắn tag trên method hoặc class:

~~~java
class OrderApiTest {

    @Test
    @Tag("smoke")
    @Tag("critical")
    void createsOrder() {
        // ...
    }

    @Test
    @Tag("regression")
    void rejectsUnknownProduct() {
        // ...
    }

    @Test
    @Tag("slow")
    @Tag("integration")
    void handlesPaymentProviderTimeout() {
        // ...
    }
}
~~~

Suite có thể lọc test bằng `@IncludeTags` và `@ExcludeTags`:

~~~java
@Suite
@SuiteDisplayName("Critical order suite")
@SelectPackages("com.acme.orders")
@IncludeTags({"critical", "smoke"})
@ExcludeTags("quarantined")
public class CriticalOrderSuite {
}
~~~

Với suite annotation, danh sách include tag được hiểu theo ngữ nghĩa lọc của Suite Engine; nhiều tag được khai báo trong `@IncludeTags` được dùng như các lựa chọn bao gồm. Nếu cần biểu thức phức tạp AND/OR, dùng cấu hình tag expression ở runner hỗ trợ hoặc cấu hình launcher phù hợp và kiểm tra discovery thực tế.

Tag cần có từ vựng thống nhất. Không tạo nhiều tag đồng nghĩa hoặc gắn `smoke` cho tất cả test chỉ để tăng số lượng. Suite phải phản ánh một mục đích vận hành rõ ràng.

## 15. Chạy suite bằng Gradle, Maven và ConsoleLauncher

Khi suite class nằm trong test source set và Suite Engine có mặt trên classpath, có thể chọn suite như một test class.

Gradle:

~~~bash
./gradlew test --tests "com.acme.orders.OrderRegressionSuite"
~~~

Maven Surefire:

~~~bash
mvn -Dtest=OrderRegressionSuite test
~~~

ConsoleLauncher:

~~~bash
java -jar junit-platform-console-standalone.jar execute \
  --select-class com.acme.orders.OrderRegressionSuite
~~~

Nếu suite được dùng trong task riêng, chẳng hạn `integrationTest`, cần gọi đúng task. Nếu suite không được discovery, kiểm tra dependency `junit-platform-suite`, package, tên class, test runtime classpath và phiên bản plugin.

Một suite có thể chứa nhiều engine nếu project có nhiều loại test và dependency tương ứng. Báo cáo cần cho biết engine nào đã chạy và selector nào đã được áp dụng.

## 16. Chọn test độc lập khi điều tra lỗi

Khi một test fail trong suite, cần có khả năng chạy lại chính xác test đó để xác định lỗi có tái hiện hay không.

Quy trình đề xuất:

1. Lấy Test Case ID, class, method, build và dữ liệu của lần chạy lỗi.
2. Dùng selector method để chạy riêng test.
3. Giữ nguyên các điều kiện quan trọng: JDK, timezone, locale, feature flag, dataset và dependency.
4. Ghi lại kết quả và bằng chứng mới bằng Run ID hoặc attempt mới.
5. Chạy cả class để phát hiện state leakage.
6. Chạy suite liên quan để kiểm tra tác động rộng hơn.
7. So sánh kết quả giữa lần chạy độc lập, class và suite.

Nếu test chỉ fail khi chạy cả suite, kiểm tra:

- Một test trước đó đã thay đổi dữ liệu dùng chung.
- Fixture `PER_CLASS` không reset field.
- Một test đóng tài nguyên mà test khác đang sử dụng.
- Test chạy song song và tranh chấp file, cổng hoặc bản ghi.
- Test phụ thuộc vào thứ tự hoặc trạng thái môi trường.
- Clock, random seed hoặc dữ liệu bên ngoài thay đổi.

Không coi việc rerun một test rồi PASS là bằng chứng lỗi đã được sửa. Nếu test có tính flaky, cần thu thập nhiều lần chạy có kiểm soát và điều tra nguyên nhân.

## 17. Lifecycle khi chạy suite

Suite tổ chức discovery và lựa chọn test; lifecycle của fixture vẫn thuộc các test class và extension được chọn. Ví dụ, `@BeforeEach` trong `OrderApiTest` chạy quanh từng method của class đó, không phải một lần bao trùm toàn bộ suite.

Một cách phân chia trách nhiệm:

| Thành phần | Trách nhiệm |
|---|---|
| Suite class | Chọn class/package/tag |
| Test class | Gom test cùng phạm vi và fixture liên quan |
| `@BeforeEach` / `@AfterEach` | Chuẩn bị và giải phóng dữ liệu/tài nguyên theo test |
| `@BeforeAll` / `@AfterAll` | Quản lý tài nguyên dùng chung trong class |
| JUnit Extension | Tích hợp lifecycle hoặc tài nguyên dùng chung theo hợp đồng extension |
| Build task / CI job | Chọn task, cấp cấu hình môi trường và thu report |

Không đặt `@BeforeEach` trên suite class với kỳ vọng nó sẽ chạy trước từng method bên trong suite. Nếu cần một dependency dùng chung, hãy quản lý trong test class phù hợp, extension hoặc bước provisioning của pipeline.

## 18. Chạy song song và tài nguyên dùng chung

JUnit Jupiter hỗ trợ chạy song song khi bật cấu hình. Có thể khai báo trong `junit-platform.properties`:

~~~properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = concurrent
junit.jupiter.execution.parallel.config.strategy = dynamic
junit.jupiter.execution.parallel.config.dynamic.factor = 0.5
~~~

Các giá trị trên là cấu hình minh họa. Cần cân nhắc số worker của CI, CPU, database quota và giới hạn dịch vụ phụ thuộc. Bật parallelism có thể làm lộ race condition hoặc resource contention nếu fixture không được thiết kế cho đồng thời.

Với tài nguyên dùng chung, có thể dùng `@ResourceLock` để khai báo vùng truy cập cần đồng bộ:

~~~java
@ResourceLock(
    value = Resources.SYSTEM_PROPERTIES,
    mode = ResourceAccessMode.READ_WRITE
)
@Test
void changesSystemProperty() {
    System.setProperty("feature.mode", "test");
    assertEquals("test", System.getProperty("feature.mode"));
}
~~~

Resource lock chỉ bảo vệ các test cùng tuân theo cùng quy ước khóa. Nó không thay thế việc cô lập dữ liệu hoặc thiết kế thread-safe. Nếu một class không thể chạy song song an toàn, cân nhắc `@Execution(ExecutionMode.SAME_THREAD)` hoặc `@Isolated` tùy phạm vi và phiên bản JUnit.

## 19. Báo cáo discovery và kết quả thực thi

Một lần chạy cần phân biệt:

- **Selected:** test được chọn theo selector.
- **Discovered:** engine thực sự tìm thấy test.
- **Started:** test bắt đầu thực thi.
- **Successful:** test kết thúc thành công.
- **Failed:** test có kết quả không đạt.
- **Aborted/Skipped:** test bị hủy hoặc bỏ qua theo điều kiện.
- **Not discovered:** test dự kiến nhưng không được engine tìm thấy.

Nếu selector khớp không có test, pipeline cần hiển thị rõ thay vì coi task xanh là đã kiểm thử thành công. Kiểm tra test count, XML report và log discovery.

Báo cáo nên lưu:

- Run ID và selector đầy đủ.
- Build/commit và phiên bản JDK.
- Gradle/Maven và plugin version.
- JUnit Platform, Jupiter và Suite Engine version.
- Test class/method được discovery.
- Trạng thái và thời lượng từng test.
- Environment, dataset và feature flag.
- Log, report và defect liên quan.

Khi chạy lại một test, tạo attempt mới và giữ kết quả ban đầu. Điều này giúp phân biệt test fail ổn định với lỗi không tái hiện được.

## 20. Những lỗi thường gặp khi chạy theo method, class và suite

| Vấn đề | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Selector method không tìm thấy test | Sai package, tên method hoặc chữ ký | Xác minh tên đầy đủ và cú pháp runner |
| Gradle task xanh nhưng không chạy test | Filter không khớp hoặc task không chứa test source set | Kiểm tra test count và report |
| Maven không chạy suite | Surefire/provider hoặc Suite Engine thiếu | Kiểm tra plugin version và test runtime dependencies |
| Test riêng PASS nhưng class FAIL | State leakage hoặc phụ thuộc thứ tự | Kiểm tra fixture và dữ liệu mutable |
| Class PASS nhưng suite FAIL | Xung đột giữa class hoặc tài nguyên dùng chung | Chạy suite tuần tự để phân tích rồi kiểm tra isolation |
| Suite đột ngột chạy lâu hơn | Package selector kéo thêm test mới | Review discovery list và tag |
| Test fail khi bật parallelism | Race condition, file/port/database contention | Cô lập tài nguyên hoặc dùng lock phù hợp |
| `@BeforeAll` báo lỗi method phải static | Lifecycle mặc định PER_METHOD | Dùng static callback hoặc `PER_CLASS` có chủ đích |
| Test chạy khác trong IDE và CI | Khác JDK, env, working directory hoặc dependency | So sánh cấu hình và phiên bản |
| Suite không áp dụng tag như mong đợi | Filter hoặc tag metadata không đúng | Kiểm tra annotation và kết quả discovery |

## 21. Quy trình lựa chọn phạm vi theo mục tiêu

Có thể chuẩn hóa lựa chọn như sau:

| Tình huống | Phạm vi đề xuất | Điều cần xác nhận |
|---|---|---|
| Đang sửa một method | Test method độc lập | Fixture tự chuẩn bị, dữ liệu tái lập |
| Sửa logic của một class | Toàn bộ test class | Không phụ thuộc thứ tự |
| Thay đổi nhiều class trong một miền | Suite theo class hoặc package | Danh sách discovery đúng |
| Pull request | Suite smoke/critical cộng test liên quan thay đổi | Test bắt buộc không bị lọc mất |
| Nightly regression | Regression suite hoặc package đã quy định | Tag và thời gian chạy được kiểm soát |
| Điều tra lỗi chỉ xuất hiện trong suite | Method → class → suite | Giữ cùng điều kiện môi trường và dữ liệu |
| Kiểm tra khả năng chạy song song | Suite có cấu hình parallel | Không có shared mutable state ngoài chủ đích |

Phạm vi được chọn phải phù hợp mục tiêu của lần chạy. Một lần chạy method không thay thế kiểm tra regression; một suite lớn cũng không tự chứng minh mọi requirement đã được kiểm tra.

## 22. Checklist trước khi chạy

~~~markdown
# JUnit execution checklist

## Selector và phạm vi
- [ ] Đã xác định chạy method, class, package hay suite
- [ ] Tên class, method và package chính xác
- [ ] Suite annotations và tag filter đúng mục đích
- [ ] Task Gradle/Maven và source set được chọn đúng
- [ ] Test discovery có số lượng như dự kiến

## Lifecycle và fixture
- [ ] Before/After callback đúng scope
- [ ] Test tự chuẩn bị dữ liệu cần thiết
- [ ] PER_METHOD hoặc PER_CLASS được chọn có chủ đích
- [ ] Tài nguyên được đóng khi PASS, FAIL và setup failure
- [ ] Suite không dựa vào thứ tự test

## Môi trường và đồng thời
- [ ] JDK, JUnit và plugin version đúng
- [ ] Environment, dataset và feature flag được ghi
- [ ] Parallelism phù hợp với tài nguyên
- [ ] File, socket, connection và shared state được cô lập
- [ ] Timeout và cancellation được cấu hình

## Kết quả và truy vết
- [ ] Run ID và selector được lưu
- [ ] Discovered, started, passed, failed và skipped được phân biệt
- [ ] XML/report và log được lưu
- [ ] Defect liên kết với test và evidence
- [ ] Rerun tạo attempt mới, không ghi đè lịch sử
~~~

Checklist cần điều chỉnh theo cấu trúc dự án. Nếu dự án có integration task, suite riêng hoặc nhiều engine, bổ sung điều kiện kiểm tra tương ứng.

## 23. Duy trì chất lượng thực thi trong CI/CD

Nhóm nên cung cấp các lệnh chuẩn để developer có thể chạy cùng một selector ở local và CI. Tài liệu cần nêu rõ cách chạy method, class, suite và task tích hợp; đồng thời chỉ ra nơi tìm report và cách đọc trạng thái discovery.

Các chỉ số vận hành hữu ích:

- Thời gian chạy theo method, class và suite.
- Tỷ lệ test được discovery so với số dự kiến.
- Tỷ lệ fail chỉ xuất hiện khi chạy theo class hoặc suite.
- Tỷ lệ flaky và số lần rerun.
- Tỷ lệ cleanup thành công của fixture.
- Mức sử dụng worker, thread và connection pool.
- Số test bị bỏ qua hoặc không được khám phá.
- Thời gian từ phát hiện failure đến khi có kết quả tái hiện.

Khi suite tăng kích thước, xem xét chia suite theo mục đích và dependency thay vì tạo một suite duy nhất cho mọi test. Giữ tag, package và selector có owner; thay đổi suite cần được review để tránh bỏ sót test critical hoặc đưa test chậm vào giai đoạn phản hồi nhanh.

## 24. Nguyên tắc cần duy trì

Chạy test độc lập giúp tái hiện một hành vi cụ thể; chạy theo class kiểm tra các test liên quan trong cùng thành phần; chạy theo suite xác minh một phạm vi đã được tổ chức cho mục đích vận hành. Ba cấp độ bổ sung cho nhau và cần được dùng theo câu hỏi mà lần chạy cần trả lời.

Selector chỉ xác định test nào được chạy. Lifecycle và fixture bảo đảm mỗi test có điều kiện cần, tài nguyên đúng scope và teardown an toàn. Test phải độc lập với thứ tự, có dữ liệu tái lập và có báo cáo discovery để người vận hành biết chính xác những gì đã thực thi.

Chuỗi kiểm soát cần được duy trì từ **mục tiêu lần chạy → selector → test discovery → fixture/lifecycle → test execution → report/evidence → phân tích failure → quyết định phạm vi tiếp theo**. Khi chuỗi này được chuẩn hóa, developer có thể chạy lại test nhanh, nhóm có thể tổ chức suite ổn định và CI/CD tạo ra kết quả có thể truy vết.

