# @Tag, @Disabled và điều kiện thực thi có kiểm soát

Một dự án kiểm thử thường có nhiều nhóm test với mục tiêu và điều kiện chạy khác nhau. Smoke test cần phản hồi nhanh sau mỗi build; kiểm thử tích hợp cần dịch vụ và dữ liệu phù hợp; test hiệu năng có thể chỉ chạy trên runner chuyên dụng; một số test chỉ có ý nghĩa trên hệ điều hành hoặc phiên bản Java nhất định. Nếu mọi test đều chạy trong mọi lần build, pipeline có thể chậm, thất bại do thiếu môi trường hoặc tạo ra kết quả khó diễn giải.

JUnit Jupiter cung cấp các cơ chế để phân loại và kiểm soát việc thực thi. **@Tag** gắn nhãn cho test hoặc test class để build tool chọn nhóm cần chạy. **@Disabled** tạm thời vô hiệu hóa test hoặc class với lý do rõ ràng. Các annotation điều kiện như **@EnabledOnOs**, **@EnabledOnJre** và **@EnabledIfEnvironmentVariable** cho phép test chỉ chạy khi điều kiện môi trường được đáp ứng.

Các cơ chế này giải quyết những câu hỏi khác nhau. Tag mô tả test thuộc nhóm nào và hỗ trợ chọn phạm vi. Disabled thể hiện test được chủ động tắt. Điều kiện thực thi quyết định test có phù hợp với môi trường hiện tại hay không. Dùng đúng mục đích giúp nhóm kiểm soát thời gian chạy, giảm kết quả nhiễu và vẫn giữ được khả năng truy vết những test chưa được thực thi.

## Kết quả học tập

Sau bài học, người học có thể:

- Gắn tag cho test method và test class bằng JUnit Jupiter.
- Dùng tag expression để chọn hoặc loại nhóm test theo mục tiêu pipeline.
- Cấu hình lọc tag trong Maven Surefire/Failsafe hoặc Gradle.
- Dùng @Disabled có lý do để quản lý test tạm thời không được thực thi.
- Áp dụng điều kiện theo hệ điều hành, phiên bản Java, system property và environment variable.
- Phân biệt test bị disable ở trước khi chạy với test bị abort trong lúc thực thi.
- Theo dõi và quản trị các test bị bỏ qua để không làm mất phạm vi kiểm thử.

## 1. Phân biệt lựa chọn test và điều kiện thực thi

Trước khi dùng annotation, cần phân biệt hai giai đoạn:

1. **Lựa chọn phạm vi:** build tool hoặc JUnit Platform chọn những test phù hợp với tag expression và cấu hình của lần chạy.
2. **Đánh giá điều kiện:** JUnit Jupiter đánh giá điều kiện thực thi của test hoặc container. Nếu điều kiện không đáp ứng, test có thể bị disable và phần thân test không chạy.

Ví dụ, pipeline smoke có thể chọn các test mang tag smoke. Trong nhóm được chọn, một test cần PostgreSQL có thể chỉ được bật khi biến môi trường RUN_DB_TESTS có giá trị true. Nếu điều kiện không đạt, test bị disable dù tag smoke đã được chọn.

| Cơ chế | Câu hỏi được giải quyết | Kết quả |
|---|---|---|
| @Tag và tag expression | Test thuộc nhóm nào? Lần chạy này chọn nhóm nào? | Test được đưa vào hoặc loại khỏi phạm vi được chọn |
| @Disabled | Test này có bị chủ động tắt không? | Test hoặc class bị vô hiệu hóa |
| Annotation điều kiện | Môi trường hiện tại có đáp ứng điều kiện chạy không? | Test được bật hoặc bị disable theo điều kiện |
| Assumptions | Một tiền điều kiện phát hiện trong lúc chạy có còn đúng không? | Test có thể bị abort tại runtime |

Tag không tự động làm test chạy hoặc bỏ chạy. Phải có cấu hình của JUnit Platform hoặc build tool sử dụng tag đó. Tương tự, điều kiện môi trường không thay thế việc chọn phạm vi; nó bổ sung quyết định ở cấp test hoặc container.

## 2. Gắn nhãn bằng @Tag

@Tag là annotation của JUnit Jupiter dùng để gắn một nhãn vào test method hoặc test class. Tag thường biểu thị mục đích, loại kiểm thử, miền chức năng hoặc đặc tính vận hành.

Ví dụ:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class CheckoutTests {

    @Test
    @Tag("smoke")
    void customerCanOpenCheckout() {
        // Verify the basic checkout page.
    }

    @Test
    @Tag("regression")
    @Tag("payment")
    void paymentDeclineKeepsOrderPending() {
        // Verify the declined-payment behavior.
    }
}
~~~

Test đầu có tag smoke. Test thứ hai có cả regression và payment. Một test có thể mang nhiều tag vì nó có thể thuộc nhiều chiều phân loại.

### 2.1. Tag ở cấp class và method

Gắn tag ở class giúp phân loại toàn bộ test method trong class. Gắn tag ở method giúp mô tả riêng một test hoặc bổ sung phân loại chi tiết.

~~~java
@Tag("integration")
class CustomerRepositoryTests {

    @Test
    @Tag("database")
    void savesCustomer() {
        // ...
    }

    @Test
    @Tag("regression")
    void preservesCustomerStatusAfterUpdate() {
        // ...
    }
}
~~~

Trong ví dụ, class được đánh dấu integration; method còn có thể mang tag riêng. Khi dùng tag trên class và method, cần nhớ rằng tag ở cấp class áp dụng cho nhóm test thuộc class đó, còn tag ở method giúp lọc theo đặc điểm cụ thể. Không nên dùng tag class quá rộng nếu trong class có test có yêu cầu vận hành khác nhau.

### 2.2. Quy ước đặt tên tag

Tag nên ngắn, ổn định và có ý nghĩa nhất quán trong toàn dự án. Một bộ quy ước có thể gồm:

| Nhóm phân loại | Ví dụ tag | Mục đích |
|---|---|---|
| Tốc độ/phạm vi | smoke, fast, slow | Chọn nhóm phản hồi nhanh hoặc nhóm chạy dài |
| Loại kiểm thử | unit, integration, e2e, contract | Thể hiện mức hoặc cách kiểm tra |
| Miền chức năng | checkout, identity, catalog | Chọn test theo khu vực sản phẩm |
| Thuộc tính chất lượng | performance, security, accessibility | Chọn nhóm chuyên biệt |
| Phụ thuộc | database, external-service, browser | Nhận diện hạ tầng hoặc dịch vụ cần có |
| Vòng đời | quarantine, manual-review | Theo dõi test cần xử lý đặc biệt |

Không nên tạo các tag trùng nghĩa như quick, fast-run và rapid nếu không có định nghĩa khác biệt. Cũng không nên dùng tên cá nhân hoặc tên sprint làm tag dài hạn vì chúng nhanh chóng lỗi thời.

Tên tag không được chứa khoảng trắng, ký tự điều khiển hoặc các ký tự dành riêng cho biểu thức tag như dấu phẩy, ngoặc, &, | và !. Dùng chữ thường và dấu gạch ngang nếu cần nhiều từ, ví dụ external-service.

### 2.3. Tag theo nhiều chiều

Một test có thể được phân loại theo nhiều chiều:

~~~java
@Test
@Tag("regression")
@Tag("checkout")
@Tag("database")
void checkoutPersistsOrderAndItems() {
    // ...
}
~~~

Việc gắn nhiều tag giúp pipeline chọn test linh hoạt. Tuy nhiên, mỗi tag phải có mục đích rõ. Nếu tag vừa mô tả loại test, vừa mô tả môi trường, vừa mô tả trạng thái tạm thời mà không có quy ước, nhóm sẽ khó hiểu một expression đang chọn những test nào.

### 2.4. Tạo annotation tổng hợp

JUnit Jupiter cho phép tạo annotation riêng được gắn meta-annotation @Tag. Cách này giúp nhóm tái sử dụng một phân loại có ý nghĩa.

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.junit.jupiter.api.Tag;

@Target({ElementType.TYPE, ElementType.METHOD})
@Retention(RetentionPolicy.RUNTIME)
@Tag("integration")
@Tag("database")
public @interface DatabaseIntegrationTest {
}
~~~

Sau đó có thể dùng:

~~~java
@DatabaseIntegrationTest
class OrderRepositoryTests {

    @Test
    void storesOrder() {
        // ...
    }
}
~~~

Annotation tổng hợp giúp tên test class thể hiện ý định rõ hơn và giảm lặp tag. Nên tạo khi một tổ hợp tag được dùng thường xuyên và có định nghĩa ổn định; không cần tạo annotation riêng cho mọi tổ hợp chỉ xuất hiện một lần.

## 3. Lọc test bằng tag expression

JUnit Platform hỗ trợ biểu thức logic để chọn test theo tag. Các toán tử thường dùng:

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| ! | Phủ định | !slow |
| & | Và | integration & database |
| \| | Hoặc | smoke \| contract |
| ( ) | Gom nhóm | (smoke \| regression) & !external |

Thứ tự ưu tiên là phủ định trước, rồi AND, rồi OR. Dùng ngoặc khi biểu thức có nhiều toán tử để người đọc hiểu chính xác ý định.

Ví dụ:

- smoke: chọn test có tag smoke.
- integration & database: chọn test có cả integration và database.
- smoke | contract: chọn test có smoke hoặc contract.
- regression & !slow: chọn test regression nhưng loại test slow.
- (checkout | payment) & integration: chọn test tích hợp thuộc checkout hoặc payment.
- !manual & !quarantine: loại các test có tag manual hoặc quarantine.

Biểu thức được đánh giá trên tập tag của từng test. Với một test có cả regression và payment, biểu thức regression & payment sẽ khớp; biểu thức smoke sẽ không khớp nếu test không có tag smoke.

### 3.1. Chọn và loại tag

Một pipeline có thể vừa chọn tag cần chạy vừa loại nhóm không phù hợp. Ví dụ, một lượt regression nhanh có thể chọn regression và loại slow, manual hoặc quarantine. Cần kiểm tra cách build tool kết hợp danh sách include và exclude; đừng giả định cú pháp của Maven và Gradle hoàn toàn giống nhau.

### 3.2. Thiết kế expression dễ bảo trì

Expression nên thể hiện mục tiêu của job:

~~~text
smoke & !quarantine
(integration | contract) & !slow
performance & !manual
checkout & regression & !external
~~~

Tránh biểu thức quá dài với nhiều ngoại lệ theo từng test. Nếu expression trở nên khó đọc, hãy xem lại quy ước tag hoặc chia pipeline thành các job có mục tiêu rõ ràng.

## 4. Cấu hình lọc tag trong Maven

Với Maven Surefire, có thể cấu hình nhóm tag cần chạy bằng thuộc tính groups và nhóm cần loại bằng excludedGroups. Ví dụ cấu hình trong plugin:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.2.5</version>
    <configuration>
        <groups>smoke</groups>
        <excludedGroups>quarantine,manual</excludedGroups>
    </configuration>
</plugin>
~~~

Đây là ví dụ cấu hình Maven Surefire; dự án cần dùng phiên bản plugin tương thích với JUnit Platform và quy ước build hiện có. Maven Failsafe thường dùng cho kiểm thử tích hợp trong giai đoạn integration-test/verify và có cấu hình lọc tương tự, nhưng cần cấu hình đúng plugin thực tế mà dự án sử dụng.

Có thể định nghĩa profile riêng cho smoke, regression hoặc integration để người vận hành chọn rõ mục tiêu. Khi cấu hình trong profile, hãy kiểm tra profile nào được kích hoạt mặc định và profile nào cần gọi tường minh.

Một nguyên tắc vận hành quan trọng: pipeline phải lưu cấu hình hiệu lực của job. Khi build chỉ chạy tag smoke, báo cáo cần cho biết các test ngoài smoke không nằm trong phạm vi của job đó, tránh hiểu nhầm rằng toàn bộ suite đã đạt.

## 5. Cấu hình lọc tag trong Gradle

Với Gradle, cấu hình JUnit Platform thông qua useJUnitPlatform và includeTags/excludeTags:

~~~groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform {
        includeTags 'smoke'
        excludeTags 'quarantine', 'manual'
    }
}
~~~

Nếu cần nhiều task test với phạm vi khác nhau, có thể định nghĩa task riêng hoặc dùng cấu hình theo task. Ví dụ, một task chạy smoke và task khác chạy regression. Cần bảo đảm các task không vô tình kế thừa hoặc ghi đè bộ lọc theo cách làm sai phạm vi.

Ví dụ ý tưởng cho hai nhóm task:

~~~groovy
tasks.register('smokeTest', Test) {
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath
    useJUnitPlatform {
        includeTags 'smoke'
    }
}

tasks.register('regressionTest', Test) {
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath
    useJUnitPlatform {
        includeTags 'regression'
        excludeTags 'quarantine'
    }
}
~~~

Đây là cấu hình minh họa cho dự án Gradle dùng source set test tiêu chuẩn. Dự án có source set hoặc test task riêng cần điều chỉnh classpath, test classes và dependency tương ứng. Nên kiểm tra danh sách test được chọn khi thay đổi filter.

## 6. @Disabled: chủ động vô hiệu hóa test

@Disabled của JUnit Jupiter dùng để vô hiệu hóa một test method hoặc toàn bộ test class. Annotation có thể nhận lý do để giải thích vì sao test không được chạy.

~~~java
import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Test;

class PaymentTests {

    @Test
    @Disabled("Chờ sandbox của nhà cung cấp được khôi phục")
    void processesRefund() {
        // ...
    }
}
~~~

Test vẫn hiện diện trong mã nguồn và kết quả test report có thể ghi nhận nó là disabled/skipped tùy cách tích hợp. Phần thân test không được thực thi.

### 6.1. Vô hiệu hóa cả class

Gắn @Disabled ở cấp class sẽ vô hiệu hóa các test trong class:

~~~java
@Disabled("Module đang được di chuyển sang API mới")
class LegacyGatewayTests {

    @Test
    void createsPayment() {
        // ...
    }

    @Test
    void cancelsPayment() {
        // ...
    }
}
~~~

Chỉ dùng ở cấp class khi toàn bộ nhóm test thực sự không thể hoặc không nên chạy. Nếu chỉ một method bị ảnh hưởng, đặt annotation ở method để giữ các test còn lại hoạt động.

### 6.2. Lý do phải cụ thể và có thể theo dõi

Lý do như “broken” hoặc “skip for now” không giúp nhóm hiểu điều kiện để bật lại. Một lý do tốt nên nêu:

- Trở ngại hoặc nguyên nhân đã biết.
- Phụ thuộc hoặc công việc cần hoàn tất.
- Người/nhóm chịu trách nhiệm hoặc liên kết issue nếu có.
- Điều kiện để bỏ @Disabled.

Ví dụ: Chờ cập nhật hợp đồng API của payment sandbox; bỏ disable sau khi endpoint refund v2 được triển khai và test được xác nhận trên staging.

@Disabled không nên trở thành cách che giấu test flaky lâu dài. Nếu cần cách ly test, hãy dùng quy ước tag riêng, theo dõi owner, issue và thời hạn đánh giá. Disabled test không đóng góp bằng chứng rằng chức năng đang hoạt động.

## 7. Điều kiện thực thi theo môi trường

Không phải mọi test đều phù hợp với mọi máy hoặc mọi job. JUnit Jupiter có các annotation điều kiện để test được bật hoặc disable dựa trên thuộc tính môi trường.

### 7.1. Điều kiện theo hệ điều hành

@EnabledOnOs và @DisabledOnOs cho phép giới hạn test theo hệ điều hành.

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledOnOs;
import org.junit.jupiter.api.condition.DisabledOnOs;
import org.junit.jupiter.api.condition.OS;

class PlatformSpecificTests {

    @Test
    @EnabledOnOs(OS.LINUX)
    void verifiesLinuxFilePermissions() {
        // ...
    }

    @Test
    @DisabledOnOs(OS.WINDOWS)
    void usesUnixDomainSocket() {
        // ...
    }
}
~~~

Chỉ dùng điều kiện theo OS khi hành vi thực sự phụ thuộc hệ điều hành. Nếu sản phẩm phải hỗ trợ nhiều hệ điều hành, việc disable test trên một OS có thể tạo khoảng trống kiểm thử; cần có job khác chạy trên nền tảng đó hoặc ghi nhận rủi ro.

### 7.2. Điều kiện theo phiên bản Java

@EnabledOnJre, @DisabledOnJre, @EnabledForJreRange và @DisabledForJreRange cho phép kiểm soát theo phiên bản Java.

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledOnJre;
import org.junit.jupiter.api.condition.EnabledForJreRange;
import org.junit.jupiter.api.condition.JRE;

class RuntimeCompatibilityTests {

    @Test
    @EnabledOnJre(JRE.JAVA_21)
    void verifiesJava21SpecificBehavior() {
        // ...
    }

    @Test
    @EnabledForJreRange(min = JRE.JAVA_17, max = JRE.JAVA_21)
    void verifiesSupportedRuntimeRange() {
        // ...
    }
}
~~~

Phạm vi JRE cần phản ánh ma trận runtime mà sản phẩm hỗ trợ. Không nên chỉ chạy test trên phiên bản đang phát triển nếu sản phẩm cam kết hỗ trợ nhiều phiên bản.

### 7.3. Điều kiện theo system property

System property thường được truyền vào JVM bằng tùy chọn -D. JUnit có thể bật hoặc disable test dựa trên tên và biểu thức khớp của property.

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;

class CiOnlyTests {

    @Test
    @EnabledIfSystemProperty(named = "run.database.tests", matches = "true")
    void verifiesDatabaseMigration() {
        // ...
    }
}
~~~

Khi chạy JVM với property phù hợp, test được phép thực thi. Nếu property không tồn tại hoặc không khớp, test bị disable. Ví dụ lệnh chạy:

~~~bash
mvn test -Drun.database.tests=true
~~~

System property thích hợp với cấu hình JVM hoặc tham số của build task. Hãy ghi rõ giá trị mặc định và job nào chịu trách nhiệm bật test.

### 7.4. Điều kiện theo environment variable

@EnabledIfEnvironmentVariable và @DisabledIfEnvironmentVariable dùng biến môi trường của tiến trình:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

class ExternalServiceTests {

    @Test
    @EnabledIfEnvironmentVariable(
        named = "RUN_PARTNER_SANDBOX_TESTS",
        matches = "true"
    )
    void verifiesPartnerCallback() {
        // ...
    }
}
~~~

Ví dụ chạy trên shell:

~~~bash
RUN_PARTNER_SANDBOX_TESTS=true mvn test
~~~

Trên Windows hoặc trong CI, cách khai báo biến phụ thuộc shell và nền tảng. Nên cấu hình biến trong job thay vì yêu cầu từng người tự đặt thủ công. Không truyền secret qua biến dùng để bật test; biến điều kiện chỉ nên thể hiện trạng thái hoặc khả năng sẵn sàng, còn credential phải được quản lý riêng.

### 7.5. Điều kiện theo tổ hợp môi trường

Một test có thể cần nhiều điều kiện: đúng OS, đúng JRE và một dịch vụ đã được bật. Có thể đặt nhiều annotation điều kiện trên cùng test hoặc class. Nếu một điều kiện disable test, test không được thực thi.

~~~java
@Test
@EnabledOnOs(OS.LINUX)
@EnabledOnJre(JRE.JAVA_21)
@EnabledIfEnvironmentVariable(
    named = "RUN_NATIVE_DB_TESTS",
    matches = "true"
)
void verifiesNativeDatabaseIntegration() {
    // ...
}
~~~

Hãy hạn chế tổ hợp điều kiện phức tạp. Nếu test chỉ chạy khi nhiều biến môi trường và nhiều cờ cùng thỏa mãn, cần ghi rõ job nào đáp ứng điều kiện đó. Nếu không có job nào bật test, test sẽ bị disable mãi và phạm vi kiểm thử sẽ bị bỏ trống.

## 8. @Disabled, điều kiện và assumptions khác nhau thế nào?

Ba cơ chế có mục đích khác nhau:

| Cơ chế | Khi quyết định | Dùng khi |
|---|---|---|
| @Disabled | Trước khi phần thân test chạy | Test được chủ động tắt cho đến khi có thay đổi hoặc quyết định mới |
| Annotation điều kiện | Khi JUnit đánh giá điều kiện của test/container | Test chỉ hợp lệ trên một OS, JRE, system property hoặc environment cụ thể |
| Assumptions | Trong lúc thực thi test | Một điều kiện runtime được phát hiện sau khi test bắt đầu không đáp ứng |

Ví dụ assumptions:

~~~java
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import org.junit.jupiter.api.Test;

class OptionalServiceTests {

    @Test
    void checksOptionalService() {
        boolean serviceAvailable = checkServiceAvailability();
        assumeTrue(serviceAvailable, "Optional service is unavailable");

        // Continue only when the runtime assumption is true.
        verifyServiceBehavior();
    }
}
~~~

Nếu assumption không đúng, JUnit abort test tại runtime. Điều này khác với @Disabled vì test đã bắt đầu thực thi và có thể đã chạy một phần setup trước khi assumption được đánh giá.

Không nên dùng assumptions để che giấu lỗi sản phẩm. Nếu dịch vụ là phụ thuộc bắt buộc của test và không sẵn sàng do lỗi môi trường, báo cáo cần thể hiện đúng nguyên nhân. Nếu test đang xác minh chính hành vi xử lý khi dịch vụ không sẵn sàng, không được abort chỉ vì dịch vụ unavailable; đó có thể là đầu vào hợp lệ của kịch bản.

## 9. Kết hợp tag và điều kiện trong CI/CD

Một pipeline tốt sử dụng tag để chọn phạm vi và điều kiện để bảo đảm test chỉ chạy trong môi trường phù hợp.

Ví dụ cách tổ chức:

| Job | Tag được chọn | Điều kiện môi trường | Mục tiêu |
|---|---|---|---|
| Pull request | smoke, fast | Môi trường test cơ bản | Phản hồi nhanh về luồng cốt lõi |
| Integration | integration, contract | Database và service sandbox sẵn sàng | Kiểm tra ranh giới giữa các thành phần |
| Regression | regression | Dữ liệu và môi trường tích hợp ổn định | Phát hiện lỗi ảnh hưởng hành vi cũ |
| Linux runtime | platform-linux | Linux và JRE trong ma trận hỗ trợ | Kiểm tra tương thích nền tảng |
| Performance | performance | Runner và dữ liệu chuyên dụng | Đánh giá hiệu năng theo ngưỡng |

Tên tag trong bảng chỉ là quy ước dự án minh họa. JUnit không tự tạo các job; build pipeline cần cấu hình chúng.

Một trình tự vận hành tham khảo:

1. Build tool chọn test theo tag expression.
2. JUnit Jupiter phát hiện test và container.
3. Điều kiện thực thi được đánh giá.
4. Test đủ điều kiện được thực thi.
5. Test bị disable hoặc abort được ghi vào báo cáo theo trạng thái tương ứng.
6. Pipeline tổng hợp số lượng, bằng chứng và phạm vi chưa được xác minh.

Không nên diễn giải “job xanh” là toàn bộ test đã đạt nếu job chỉ chọn một nhóm tag hoặc có nhiều test bị disable. Báo cáo phải cho biết filter đã dùng và số test không thực thi.

## 10. Theo dõi disabled, skipped và test bị loại khỏi phạm vi

Các test không chạy có thể xuất hiện vì nhiều lý do:

- Bị loại bởi tag filter.
- Bị @Disabled.
- Bị disable bởi điều kiện môi trường.
- Bị abort bởi assumption trong lúc thực thi.
- Không được phát hiện hoặc không nằm trong source set được build.

Các trường hợp này không nên gộp thành một kết luận chung. Tag filter có nghĩa test không thuộc phạm vi được chọn của job. @Disabled hoặc điều kiện không đạt có nghĩa test được phát hiện nhưng không thực thi. Assumption abort có nghĩa test đã bắt đầu nhưng dừng theo tiền điều kiện runtime.

Khi tổng hợp, nên theo dõi:

- Tag expression và profile của job.
- Số test được phát hiện và số test được chọn.
- Số test passed, failed, disabled/skipped và aborted.
- Lý do disable hoặc abort nếu framework cung cấp.
- Danh sách test bị disable lâu ngày và owner.
- Những tag hoặc điều kiện không được bất kỳ job nào kích hoạt.

Tên trạng thái cụ thể trong báo cáo phụ thuộc JUnit Platform, build tool và reporter. Hãy kiểm tra XML/HTML report thực tế của dự án thay vì giả định mọi công cụ dùng cùng một nhãn. Dù tên hiển thị khác nhau, nhóm vẫn cần phân biệt test không được chọn, test bị disable và test đã abort.

## 11. Quản trị test bị disable

Test bị disable là một khoảng trống bằng chứng cho hành vi mà test đó dự kiến kiểm tra. Nếu để quá lâu, nhóm có thể quên test đang tắt và vô tình mất khả năng phát hiện lỗi hồi quy.

Nên quản lý mỗi test bị disable với:

- Lý do cụ thể và bằng chứng về trở ngại.
- Owner chịu trách nhiệm khôi phục.
- Issue hoặc công việc liên quan nếu có.
- Điều kiện cần để bật lại.
- Thời điểm đánh giá lại.
- Mức độ rủi ro nếu test tiếp tục không chạy.

Khi nguyên nhân được giải quyết, bỏ @Disabled hoặc cập nhật điều kiện rồi chạy test trên môi trường phù hợp. Không chỉ xóa annotation mà không chạy xác nhận. Nếu test không còn giá trị vì chức năng đã bị loại bỏ, hãy xóa hoặc thay thế test theo quy trình quản lý mã nguồn và yêu cầu.

Với tag quarantine, cần có job riêng theo dõi hoặc chạy lại định kỳ. Quarantine không phải trạng thái vĩnh viễn và cũng không được tính là test đã đạt.

## 12. Ví dụ tổng hợp: phân loại và kiểm soát test thanh toán

Giả sử dự án có ba nhóm test:

- Smoke: kiểm tra luồng checkout cơ bản với payment simulator.
- Integration: kiểm tra lưu giao dịch và xử lý callback.
- Partner sandbox: kiểm tra kết nối đến hệ thống thanh toán bên ngoài.

Có thể tổ chức:

~~~java
@Tag("smoke")
class CheckoutSmokeTests {
    @Test
    void opensCheckoutForActiveCustomer() {
        // ...
    }
}

@Tag("integration")
@Tag("payment")
class PaymentPersistenceTests {
    @Test
    void persistsApprovedTransaction() {
        // ...
    }
}

class PartnerSandboxTests {
    @Test
    @Tag("external-service")
    @EnabledIfEnvironmentVariable(
        named = "RUN_PARTNER_SANDBOX_TESTS",
        matches = "true"
    )
    void acceptsPartnerCallback() {
        // ...
    }

    @Test
    @Tag("external-service")
    @Disabled("Chờ đối tác cung cấp endpoint refund sandbox")
    void processesPartnerRefund() {
        // ...
    }
}
~~~

Pipeline pull request có thể chỉ chọn smoke. Job integration chọn integration và payment. Job sandbox chọn external-service và cấp biến RUN_PARTNER_SANDBOX_TESTS=true sau khi endpoint và credential đã sẵn sàng. Test refund vẫn disabled cho đến khi phụ thuộc được cung cấp.

Báo cáo cần thể hiện rõ test refund không chạy vì bị @Disabled, còn các test partner khác có thể bị disable bởi điều kiện nếu biến môi trường không được cấp. Hai lý do này khác nhau và cần hành động tiếp theo khác nhau.

## 13. Những sai lầm thường gặp

- **Gắn tag nhưng không cấu hình filter:** người vận hành nghĩ test được chọn trong khi build vẫn chạy phạm vi khác.
- **Dùng tag thiếu quy ước:** expression khó đọc và test bị bỏ sót.
- **Đặt tag quá rộng ở class:** một số test không phù hợp vẫn bị chọn vào job.
- **Dùng @Disabled để che flaky test lâu dài:** mất tín hiệu hồi quy mà không có kế hoạch khôi phục.
- **Không ghi lý do disable:** người khác không biết điều kiện để bật lại.
- **Điều kiện môi trường không được job nào thỏa mãn:** test luôn bị disable.
- **Dùng environment variable làm nơi chứa secret:** tăng nguy cơ lộ thông tin và trộn điều kiện với credential.
- **Dùng assumption cho phụ thuộc bắt buộc:** test abort âm thầm thay vì báo rõ lỗi môi trường hoặc điều kiện tiên quyết.
- **Không xem test report:** số test bị disable hoặc abort tăng nhưng pipeline vẫn được xem là đạt.
- **Không kiểm tra tag expression sau khi đổi:** phạm vi test thay đổi ngoài dự kiến.
- **Xem test bị loại bởi filter là đã pass:** báo cáo phóng đại phạm vi đã xác minh.

Hãy review tag và điều kiện như một phần của cấu hình kiểm thử. Mọi thay đổi có thể làm test ngừng chạy cần được thể hiện trong pull request và báo cáo pipeline.

## Checklist sử dụng @Tag, @Disabled và điều kiện

- [ ] Tag có tên ổn định và quy ước được tài liệu hóa.
- [ ] Tag được gắn ở cấp method hoặc class phù hợp.
- [ ] Annotation tổng hợp chỉ được tạo cho tổ hợp tag có ý nghĩa dùng chung.
- [ ] Tag expression có ngoặc rõ ràng khi kết hợp nhiều toán tử.
- [ ] Maven hoặc Gradle được cấu hình đúng filter của job.
- [ ] Có kiểm tra danh sách test được chọn khi thay đổi filter.
- [ ] @Disabled có lý do cụ thể và điều kiện bật lại.
- [ ] Test bị disable có owner và thời điểm đánh giá lại.
- [ ] Điều kiện OS/JRE phản ánh ma trận nền tảng được hỗ trợ.
- [ ] System property và environment variable được khai báo rõ trong job.
- [ ] Secret được quản lý riêng, không dùng làm giá trị điều kiện.
- [ ] Assumptions chỉ dùng cho tiền điều kiện runtime phù hợp.
- [ ] Báo cáo phân biệt test bị filter, disabled và aborted.
- [ ] Không xem test không thực thi là test đã đạt.
- [ ] Test được bật lại phải chạy xác nhận trên môi trường phù hợp.

## Kết luận

@Tag phân loại test để build tool chọn phạm vi phù hợp; tag expression kết hợp các nhãn để tạo nhóm chạy rõ ràng. @Disabled chủ động tắt test hoặc class và cần có lý do cùng kế hoạch bật lại. Các annotation điều kiện giúp test chỉ chạy khi OS, JRE, system property hoặc environment đáp ứng yêu cầu. Assumptions xử lý tiền điều kiện được phát hiện trong lúc thực thi. Khi các cơ chế này được cấu hình, theo dõi và báo cáo đúng, nhóm có thể kiểm soát pipeline mà vẫn nhìn thấy rõ những phần kiểm thử chưa có bằng chứng.
