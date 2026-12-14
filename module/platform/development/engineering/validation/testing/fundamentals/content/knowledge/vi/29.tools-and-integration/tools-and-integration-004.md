# Phát hiện ca kiểm thử và nguy cơ build xanh khi không chạy ca nào

## Mục tiêu học tập

Một pipeline CI có thể kết thúc bằng thông báo BUILD SUCCESSFUL nhưng không có ca kiểm thử nào thực sự được thực thi. Điều này xảy ra khi task kiểm thử không nằm trong task graph, source set rỗng, test bị lọc hết, framework không tìm thấy engine phù hợp, hoặc toàn bộ test bị đánh dấu disabled/skipped. Nếu chỉ nhìn màu xanh của pipeline, nhóm có thể hiểu nhầm rằng bản build đã được kiểm chứng.

Phát hiện test (test discovery) là quá trình build tool và test framework tìm ra các lớp, phương thức hoặc định nghĩa test đủ điều kiện để thực thi. Với Gradle, discovery phụ thuộc vào source set, thư mục class đã biên dịch, classpath, cấu hình Test task, bộ lọc và framework/engine chạy test.

Bài học tập trung vào Gradle và các framework JVM, đặc biệt là JUnit Platform/JUnit Jupiter. Các khái niệm cũng giúp người học chẩn đoán những pipeline kiểm thử tự động khác.

Sau bài học, người học có thể:

- Mô tả luồng từ test source đến test class đã biên dịch, discovery, execution và report.
- Phân biệt quy tắc đặt tên, annotation, framework adapter, test engine và launcher/provider.
- Kiểm tra source set, testClassesDirs, classpath và các task kiểm thử tùy chỉnh.
- Phân biệt bộ lọc class file với bộ lọc theo tên test hoặc phương thức.
- Giải thích các trạng thái NO-SOURCE, SKIPPED, UP-TO-DATE, FROM-CACHE, disabled và test case bị skip.
- Cấu hình cơ chế fail khi không tìm thấy test hoặc filter không khớp.
- Bổ sung cổng CI để phát hiện trường hợp không có test thực sự chạy.
- Đọc bằng chứng XML/HTML và xử lý các nguyên nhân thường gặp khi test không được phát hiện.

## 1. Test discovery nằm ở đâu trong quy trình build?

Test discovery không bắt đầu ở annotation @Test một cách độc lập. Gradle trước hết phải biết task nào cần chạy, test class nằm ở đâu và runtime classpath chứa framework nào.

Luồng tổng quát:

~~~text
Source files
    |
    v
Source set + compile task
    |
    v
Compiled test classes + resources
    |
    v
Gradle Test task
    |  testClassesDirs
    |  classpath
    |  include/exclude/filter
    v
Framework adapter / launcher
    |
    v
Test engine discovers tests
    |
    v
Execute tests
    |
    v
Results + XML/HTML reports
    |
    v
CI evaluates evidence and build result
~~~

Có thể chia thành sáu câu hỏi:

1. **Task có được đưa vào task graph không?** Nếu pipeline chỉ gọi assemble, task test có thể không chạy.
2. **Nguồn test có được biên dịch không?** File đặt sai thư mục hoặc source set không khai báo đúng có thể tạo ra không có class test.
3. **Task quét đúng thư mục không?** testClassesDirs phải trỏ tới output của source set tương ứng.
4. **Bộ lọc có giữ lại class/test cần chạy không?** include, exclude, filter và --tests có thể thu hẹp phạm vi đến rỗng.
5. **Framework và engine có tương thích không?** Annotation đúng nhưng engine thiếu hoặc task chọn nhầm framework vẫn có thể không discovery được test.
6. **Test có thực sự thực thi không?** Test được phát hiện nhưng bị disabled, skipped hoặc task được khôi phục từ cache thì không đồng nghĩa có lần thực thi mới.

BUILD SUCCESSFUL chỉ nói rằng các task trong lần build đó không gây lỗi theo cấu hình hiện tại. Muốn kết luận test đã chạy, phải kiểm tra task outcome và kết quả test.

## 2. Source set và nơi Gradle tìm test

### 2.1. Source set mặc định

Khi áp dụng Java plugin, Gradle tạo source set main và test, đồng thời tạo các task biên dịch và task test. Cấu trúc thường dùng:

~~~text
src/
  main/
    java/
    resources/
  test/
    java/
    resources/
~~~

Với Kotlin/JVM plugin, test thường nằm trong src/test/kotlin; plugin cũng cấu hình các task biên dịch và classpath tương ứng. Dự án Groovy có thể dùng src/test/groovy khi áp dụng plugin phù hợp.

Các dependency configuration quan trọng của source set test:

- testImplementation: API/framework cần khi biên dịch test.
- testCompileOnly: dependency chỉ cần ở compile time.
- testRuntimeOnly: engine, launcher hoặc dependency chỉ cần khi chạy test.
- testRuntimeClasspath: tập dependency thực tế mà test task sử dụng khi thực thi.

Một file test có thể tồn tại trên ổ đĩa nhưng không nằm trong source directory của source set. Khi đó Gradle không biên dịch file ấy và không có .class để discovery.

### 2.2. Task test nhận dữ liệu gì?

Task kiểu Test cần hai nhóm đầu vào cốt lõi:

- testClassesDirs: thư mục chứa class test đã biên dịch.
- classpath: class của sản phẩm và các thư viện cần để chạy test.

Java plugin tự nối task test với output của source set test. Khi tự tạo một Test task, người viết build script phải cấu hình rõ hai đầu vào này. Một task tên integrationTest chỉ có tên đúng chưa đủ để Gradle tự biết phải chạy class nào.

### 2.3. Source set tùy chỉnh

Ví dụ dự án tách integration test khỏi unit test:

~~~text
src/
  main/java/
  test/java/                 # unit test
  integrationTest/java/      # integration test
~~~

Source set tùy chỉnh tạo ra các configuration và task biên dịch riêng. Test task tương ứng cần dùng output và runtime classpath của chính source set đó. Nếu chỉ tạo thư mục src/integrationTest/java nhưng không khai báo source set, Gradle có thể không biên dịch các file ở đó.

## 3. Naming, annotation và quy tắc nhận diện

Tên class, annotation và framework đều ảnh hưởng discovery, nhưng mỗi framework áp dụng quy tắc khác nhau.

### 3.1. Quy ước đặt tên

Các tên như PaymentServiceTest, OrderRepositoryTests hoặc TestAccountPolicy giúp người đọc nhận ra lớp kiểm thử và thường phù hợp với convention của build tool. Tuy nhiên, tên class đúng không đảm bảo test được phát hiện:

- Class có thể không nằm trong output directory mà task đang quét.
- include hoặc exclude có thể loại class đó.
- Framework adapter có thể không khớp với annotation.
- Engine cần thiết có thể thiếu trên runtime classpath.
- Class có thể abstract hoặc chỉ chứa helper mà không có test được framework nhận diện.

Ngược lại, không phải mọi framework đều yêu cầu một hậu tố tên duy nhất. Hãy xác định quy tắc của Gradle task và framework đang sử dụng, thay vì đổi tên class theo phỏng đoán.

### 3.2. Annotation phải đến từ đúng thư viện

Ví dụ với JUnit Jupiter:

~~~kotlin
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.Assertions.assertEquals

class PaymentServiceTest {
    @Test
    fun sameIdempotencyKeyDoesNotCreateSecondCharge() {
        val first = service.pay(request, "request-123")
        val retry = service.pay(request, "request-123")

        assertEquals(first.transactionId, retry.transactionId)
    }
}
~~~

org.junit.jupiter.api.Test là annotation của JUnit Jupiter. Nó khác org.junit.Test của JUnit 4 và khác org.testng.annotations.Test của TestNG. Một import sai có thể khiến test không được engine mong đợi nhận diện, dù tên phương thức trông giống một test.

Các annotation phổ biến:

| Framework | Annotation ví dụ | Adapter/cấu hình Gradle |
| --- | --- | --- |
| JUnit 4 | org.junit.Test | useJUnit() hoặc chạy qua JUnit Vintage Engine |
| JUnit Jupiter | org.junit.jupiter.api.Test, @ParameterizedTest, @Nested | useJUnitPlatform() |
| TestNG | org.testng.annotations.Test | useTestNG() |

Với JUnit 3/4, Gradle có quy tắc nhận diện như kế thừa TestCase/GroovyTestCase, @RunWith hoặc phương thức @Test. Với TestNG, phương thức được đánh dấu @Test là tín hiệu nhận diện. Với JUnit Platform, Gradle dùng include/exclude để lọc class; engine tương ứng tiếp tục discovery test bên trong class. Thuộc tính scanForTestClasses không điều khiển discovery của JUnit Platform.

### 3.3. Test class và method phải đủ điều kiện

Các tình huống thường khiến một test không được nhận diện:

- Annotation được import từ framework khác.
- Method không có annotation cần thiết hoặc annotation nằm trên method helper.
- Class abstract hoặc chỉ là base class dùng chung.
- Test source không được biên dịch do lỗi compile, source directory hoặc dependency.
- Test bị loại bởi filter.
- Framework không hỗ trợ kiểu khai báo test đang dùng.

JUnit Jupiter hỗ trợ test thông thường, parameterized test, nested test và dynamic test qua các annotation/API tương ứng. Những test này vẫn cần Jupiter engine trên runtime classpath. Không nên suy luận rằng chỉ cần tên method bắt đầu bằng test là Jupiter sẽ thực thi nó.

## 4. Framework adapter, engine và launcher/provider

Một test framework cần thành phần chạy tương thích với Gradle. Trong hệ sinh thái JVM, các khái niệm thường gặp:

- **Gradle Test adapter:** cấu hình cho biết task sử dụng JUnit 4, JUnit Platform hay TestNG.
- **Launcher:** thành phần điều phối discovery và execution trên JUnit Platform.
- **Test engine:** plugin thực hiện discovery và execution cho một framework, ví dụ Jupiter Engine hoặc Vintage Engine.
- **Provider/framework runtime:** thư viện chạy phù hợp với framework. Tên gọi provider xuất hiện trong một số công cụ/build ecosystem; trong Gradle cần kiểm tra đúng adapter và runtime dependency mà task yêu cầu.

### 4.1. JUnit Platform không tự mang theo mọi engine

JUnit 5 là một nền tảng gồm nhiều phần:

- JUnit Platform cung cấp nền tảng khởi chạy.
- JUnit Jupiter cung cấp mô hình viết test và Jupiter Engine.
- JUnit Vintage cung cấp engine để chạy test JUnit 3/4 trên JUnit Platform.

useJUnitPlatform() chọn nền tảng chạy test. Nó không tự thêm mọi engine vào classpath. Nếu dự án chỉ có API nhưng thiếu engine, test có thể không được discovery hoặc quá trình chạy báo thiếu engine.

Ví dụ:

~~~kotlin
dependencies {
    testImplementation(platform("org.junit:junit-bom:<junit-version>"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.named<Test>("test") {
    useJUnitPlatform()
}
~~~

junit-jupiter là dependency tổng hợp cho Jupiter API và engine. Launcher được khai báo ở runtime theo hướng dẫn Gradle hiện hành. Dùng BOM giúp các module JUnit tương thích phiên bản với nhau.

Nếu cần chạy test JUnit 3/4 trên JUnit Platform, thêm Vintage Engine và thư viện JUnit tương ứng:

~~~kotlin
dependencies {
    testCompileOnly("junit:junit:<junit4-version>")
    testRuntimeOnly("org.junit.vintage:junit-vintage-engine")
}
~~~

Nếu dự án chạy JUnit 4 trực tiếp, cấu hình task với useJUnit() và khai báo JUnit 4 trên test classpath; không cần chuyển sang JUnit Platform chỉ để làm cho test được tìm thấy.

### 4.2. TestNG

Với TestNG, thêm dependency TestNG và cấu hình:

~~~kotlin
dependencies {
    testImplementation("org.testng:testng:<testng-version>")
}

tasks.named<Test>("test") {
    useTestNG()
}
~~~

Không cấu hình useJUnitPlatform() rồi kỳ vọng TestNG engine tự chạy nếu runtime không có engine tương thích. Hãy thống nhất framework trong task và dependency thực tế.

### 4.3. Kiểm tra runtime classpath

Khi test source biên dịch được nhưng không discovery hoặc không chạy được, kiểm tra dependency trên runtime classpath:

~~~bash
./gradlew dependencies --configuration testRuntimeClasspath
~~~

Đối chiếu API, engine, launcher và version. Với JUnit Platform, kiểm tra các engine có mặt và engine nào bị include/exclude trong cấu hình useJUnitPlatform { ... }. Một cấu hình includeEngines("junit-vintage") sẽ loại Jupiter Engine khỏi phạm vi chạy của task đó.

## 5. Bộ lọc: source set, class file và test name

Gradle có nhiều lớp lọc. Nhầm các lớp này là nguyên nhân phổ biến khiến test biến mất.

### 5.1. Include/exclude class file

include và exclude trên Test task áp dụng cho các file class được quét:

~~~kotlin
tasks.named<Test>("test") {
    include("**/*Test.class")
    exclude("**/*SlowTest.class")
}
~~~

Đây là pattern đường dẫn class file trong output directory, không phải pattern tên method. Nếu test class có tên PaymentSpec nhưng chỉ include **/*Test.class, class đó có thể bị loại trước khi engine nhận được.

### 5.2. Test filter theo class hoặc method

filter làm việc với tên test mà Gradle nhận được từ framework:

~~~kotlin
tasks.named<Test>("test") {
    filter {
        includeTestsMatching("com.acme.payment.*")
        includeTestsMatching(
            "com.acme.order.OrderServiceTest.rejectsDuplicatePayment"
        )
        isFailOnNoMatchingTests = true
    }
}
~~~

Có thể truyền filter trên command line:

~~~bash
./gradlew test --tests "com.acme.payment.*"
./gradlew test --tests "com.acme.order.OrderServiceTest.rejectsDuplicatePayment"
~~~

Pattern --tests có thể chỉ định class hoặc method và hỗ trợ wildcard *. Pattern khai báo trong build script vẫn có hiệu lực khi chạy command line. Vì vậy, một --tests đúng vẫn có thể không chọn được test nếu include/exclude khác đã loại class.

### 5.3. Phân biệt các lớp lọc

| Cơ chế | Đối tượng lọc | Ví dụ | Rủi ro |
| --- | --- | --- | --- |
| Source set | File nguồn được biên dịch | src/test/java | File nằm sai thư mục nên không có class |
| testClassesDirs | Thư mục class được task quét | build/classes/java/test | Task trỏ nhầm output |
| include/exclude | Class file theo đường dẫn | **/*Test.class | Class bị loại trước discovery |
| Engine include/exclude | Framework engine | includeEngines("junit-vintage") | Engine chứa test bị loại |
| filter/--tests | Tên class/method/test được report | --tests "PaymentTest.*" | Pattern không khớp |

Khi không tìm thấy test, kiểm tra từng lớp từ ngoài vào trong. Không nên thay đổi annotation trước khi xác nhận source set và task đang quét đúng thư mục.

## 6. Test được discovery nhưng không được thực thi

Không tìm thấy test và test được tìm thấy nhưng bị skip là hai trạng thái khác nhau.

### 6.1. Disabled hoặc ignored

JUnit Jupiter có @Disabled; JUnit 4 có @Ignore; TestNG hỗ trợ @Test(enabled = false) và các cơ chế ignore tương ứng. Ví dụ:

~~~kotlin
import org.junit.jupiter.api.Disabled
import org.junit.jupiter.api.Test

class PaymentGatewayTest {
    @Disabled("Chờ sandbox của nhà cung cấp hoạt động")
    @Test
    fun retriesAfterProviderTimeout() {
        // Test này được discovery nhưng chưa thực thi.
    }
}
~~~

Test đã được khai báo nhưng framework không thực thi method đó. Report thường ghi nhận nó ở trạng thái skipped. Nếu mọi test đều disabled, task có thể không có failure và pipeline vẫn xanh dù không có assertion nào được thực hiện.

### 6.2. Assumption và điều kiện runtime

Một test có thể bị abort/skip khi assumption không thỏa mãn, chẳng hạn môi trường không hỗ trợ một tính năng hoặc thiếu điều kiện dữ liệu. Điều này khác với assertion thất bại. Assumption hữu ích khi test chỉ có ý nghĩa trong một điều kiện xác định, nhưng không nên dùng để che giấu cấu hình CI thiếu dependency hoặc service bắt buộc.

### 6.3. Task bị bỏ qua

Test task có thể bị bỏ qua bởi:

- enabled = false.
- onlyIf { ... } trả về false.
- Command line loại task bằng -x test hoặc --exclude-task test.
- Pipeline chỉ gọi task không phụ thuộc vào test, ví dụ assemble.
- Task tùy chỉnh không được nối vào check.
- Điều kiện CI hoặc property vô tình tắt test.

Đây là trạng thái task, không phải trạng thái từng test case.

## 7. Đọc đúng trạng thái của Gradle task

| Trạng thái | Ý nghĩa | Có test mới thực thi trong lần build này không? |
| --- | --- | --- |
| SUCCESS | Task đã chạy và hoàn tất không có lỗi theo cấu hình hiện tại | Có thể có; cần đọc report và số test |
| FAILED | Task hoặc test thất bại | Có thể đã chạy; xem report để biết test nào |
| NO-SOURCE | Không có input source phù hợp; task được bỏ qua | Không |
| SKIPPED | Task bị bỏ qua do điều kiện, disable hoặc bị loại khỏi execution | Không |
| UP-TO-DATE | Input/output không đổi; Gradle tái sử dụng kết quả hiện có | Không chạy lại trong lần này |
| FROM-CACHE | Output được khôi phục từ build cache | Không chạy lại trong lần này |

UP-TO-DATE và FROM-CACHE không nhất thiết là lỗi. Chúng có nghĩa Gradle dùng kết quả đã được tính trước đó. Tuy nhiên, nếu yêu cầu của pipeline là phải thực thi test trên runner hiện tại, cần phân biệt rõ kết quả cache với lần chạy mới.

Ngoài trạng thái task, report còn có trạng thái từng test case:

- **Passed:** test thực thi và assertion đạt.
- **Failed:** test thực thi nhưng assertion hoặc quá trình test thất bại.
- **Skipped:** test bị framework bỏ qua, ví dụ @Disabled.
- **Aborted:** test dừng do assumption hoặc điều kiện hủy; cách biểu diễn có thể phụ thuộc framework/report.

Một task SUCCESS có thể chứa test case SKIPPED. Vì vậy, chỉ xem task outcome là chưa đủ.

## 8. Vì sao build có thể xanh khi số test bằng không?

Các nguyên nhân chính:

| Nguyên nhân | Điều xảy ra | Dấu hiệu cần kiểm tra |
| --- | --- | --- |
| Không có test source | Test task có thể thành NO-SOURCE | Source directory, log task và file biên dịch |
| Source set sai | File test không được biên dịch vào output task | sourceSets, compileTestJava, compileTestKotlin |
| Task không được gọi | Task test không có trong task graph | Lệnh CI, check, task dependency |
| Custom task thiếu cấu hình | testClassesDirs hoặc classpath rỗng/sai | Build script của task tùy chỉnh |
| Filter loại hết class | Không còn class phù hợp | include, exclude, --tests |
| Sai framework/annotation | Engine không nhận test | Import annotation, useJUnitPlatform, useJUnit, useTestNG |
| Thiếu engine/launcher | Runtime không có thành phần discovery phù hợp | testRuntimeClasspath |
| Test bị disabled | Test được tìm thấy nhưng không thực thi | @Disabled, @Ignore, enabled = false |
| Task bị disable hoặc loại trừ | Task không chạy | enabled, onlyIf, -x, CI condition |
| Kết quả được tái sử dụng | Gradle không thực thi test mới | UP-TO-DATE, FROM-CACHE |

Trước Gradle 9.0, một số cấu hình có thể để task kiểm thử hoàn tất mà không phát hiện test và không tự động fail. Gradle 9.0 bổ sung cơ chế fail khi test source tồn tại nhưng không có test nào được discovery. Dù vậy, NO-SOURCE, task không được gọi, task bị disable hoặc mọi test bị disabled vẫn cần được kiểm soát riêng.

## 9. Cấu hình fail-on-no-tests

### 9.1. failOnNoDiscoveredTests

Từ Gradle 9.0, AbstractTestTask có thuộc tính failOnNoDiscoveredTests. Mặc định thuộc tính này là true: task sẽ fail nếu có test source nhưng không discovery được test nào trong quá trình thực thi.

Đây là hàng rào hữu ích khi:

- Test source đã được biên dịch nhưng annotation không khớp.
- Framework hoặc engine bị cấu hình sai.
- Class bị lọc hết ở giai đoạn discovery.
- Test framework không nhận được test definition như mong đợi.

Thuộc tính này không biến một source set rỗng thành lỗi. Khi không có source input, task có thể bị NO-SOURCE và không bước vào quá trình discovery.

### 9.2. failOnNoMatchingTests

failOnNoMatchingTests áp dụng khi một test filter được cấu hình nhưng không có test nào khớp. Nó bảo vệ các lệnh chạy chọn lọc như --tests "com.acme.payment.*" khỏi kết quả xanh giả khi tên package/class đổi hoặc pattern viết sai.

Nên cấu hình rõ ràng thuộc tính này trong task và filter, kể cả khi phiên bản Gradle đang dùng đã có mặc định phù hợp. Điều đó giúp ý định của dự án dễ được review.

### 9.3. Hai thuộc tính không thay thế cổng kiểm tra test thực thi

| Tình huống | failOnNoDiscoveredTests | failOnNoMatchingTests |
| --- | --- | --- |
| Có test source nhưng engine không discovery được test | Có tác dụng | Không nhất thiết |
| Filter được cấu hình nhưng không khớp test | Khi có filter, hành vi liên quan đến filter được điều khiển bởi failOnNoMatchingTests | Có tác dụng |
| Không có source file (NO-SOURCE) | Không bắt được trường hợp này | Không |
| Task không nằm trong task graph | Không | Không |
| Task bị enabled=false hoặc onlyIf=false | Không | Không |
| Test được discovery nhưng tất cả bị disabled/skipped | Không đảm bảo fail | Không |
| Task lấy kết quả từ cache | Không có discovery mới trong lần này | Không |

Vì thế, CI cần thêm hậu điều kiện dựa trên task outcome và test report.

## 10. Cấu hình Gradle mẫu cho JUnit Jupiter

Ví dụ sau dùng Kotlin DSL và nhắm tới Gradle 9.0 trở lên:

~~~kotlin
import org.gradle.api.tasks.testing.Test

plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:<junit-version>"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    // Gradle 9.0+: fail nếu có test source nhưng discovery không tìm thấy test.
    failOnNoDiscoveredTests.set(true)

    // Fail nếu filter đã cấu hình nhưng không chọn được test nào.
    filter {
        isFailOnNoMatchingTests = true
    }
}
~~~

Thay <junit-version> bằng phiên bản JUnit được dự án quản lý qua version catalog hoặc BOM. Không nên sao chép một phiên bản cũ vào nhiều dependency riêng lẻ khiến API, engine và launcher lệch nhau.

Với Gradle thấp hơn 9.0, không dùng thuộc tính failOnNoDiscoveredTests nếu API của phiên bản đó chưa hỗ trợ. Giữ failOnNoMatchingTests và bổ sung cổng CI kiểm tra report để bắt trường hợp zero test.

### 10.1. Ví dụ test và test bị disabled

~~~kotlin
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Disabled
import org.junit.jupiter.api.Test

class OrderPolicyTest {
    @Test
    fun acceptsOrderWithinLimit() {
        val result = policy.evaluate(orderWithinLimit)
        assertEquals(Decision.ACCEPT, result)
    }

    @Disabled("Chưa có fixture cho hệ thống đối tác")
    @Test
    fun rejectsPartnerResponseWithInvalidSignature() {
        // Test này được discovery nhưng chưa thực thi.
    }
}
~~~

Nếu test đầu chạy và đạt, test thứ hai bị disabled, report phải cho thấy một test passed và một test skipped. Nếu tất cả test đều disabled, một guard chỉ kiểm tra có test được discovery vẫn chưa đủ để bảo đảm đã có assertion chạy.

### 10.2. Ví dụ source set và task integration test

Một source set riêng cần được nối với task tương ứng và task kiểm tra vòng đời:

~~~kotlin
import org.gradle.api.tasks.testing.Test

val integrationTest by sourceSets.creating {
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += sourceSets.main.get().output
}

configurations[integrationTest.implementationConfigurationName]
    .extendsFrom(configurations["testImplementation"])
configurations[integrationTest.runtimeOnlyConfigurationName]
    .extendsFrom(configurations["testRuntimeOnly"])

val integrationTestTask = tasks.register<Test>("integrationTest") {
    description = "Runs integration tests."
    group = "verification"
    testClassesDirs = integrationTest.output.classesDirs
    classpath = integrationTest.runtimeClasspath
    useJUnitPlatform()
    failOnNoDiscoveredTests.set(true)
    filter {
        isFailOnNoMatchingTests = true
    }
    shouldRunAfter(tasks.named("test"))
}

tasks.named("check") {
    dependsOn(integrationTestTask)
}
~~~

Các điểm cần chú ý:

- Source set tạo cấu hình dependency và output riêng.
- Task phải dùng đúng integrationTest.output.classesDirs và integrationTest.runtimeClasspath.
- shouldRunAfter chỉ điều khiển thứ tự nếu cả hai task cùng được đưa vào graph; nó không tự thêm task vào graph.
- check.dependsOn(integrationTestTask) mới bảo đảm chạy integration test khi pipeline gọi check.
- Nếu không cần chia source set thủ công, cân nhắc JVM Test Suite plugin để mô hình hóa các suite và target theo convention của Gradle.

## 11. CI phải kiểm tra bằng chứng nào?

CI không nên chỉ kiểm tra dòng cuối BUILD SUCCESSFUL. Một cổng kiểm tra đáng tin cậy cần xác nhận task đã được yêu cầu, task outcome phù hợp và report có test thực thi.

### 11.1. Chạy đúng lifecycle task

Với dự án dùng Java plugin, check phụ thuộc vào test; build cũng phụ thuộc vào check. Pipeline nên gọi task kiểm tra như:

~~~bash
./gradlew clean check --console=plain
~~~

Nếu muốn bắt buộc test được thực thi mới trên runner hiện tại thay vì dùng output cũ, có thể dùng chính sách chạy lại task:

~~~bash
./gradlew clean check --no-build-cache --rerun-tasks --console=plain
~~~

Đây là lựa chọn tốn thời gian hơn; chỉ bật khi yêu cầu CI cần xác minh lần thực thi mới. UP-TO-DATE hoặc FROM-CACHE có thể hợp lệ trong pipeline tối ưu thời gian nếu tổ chức chấp nhận kết quả đã được tính từ input giống nhau.

Không dùng assemble làm cổng duy nhất nếu mục tiêu là kiểm thử. Với task tùy chỉnh, phải nối chúng vào check hoặc gọi trực tiếp trong pipeline.

### 11.2. Kiểm tra task outcome

Với từng suite bắt buộc, CI hoặc người review cần biết:

- Task có xuất hiện trong log/task graph không?
- Task có NO-SOURCE hoặc SKIPPED không?
- Task có UP-TO-DATE/FROM-CACHE và chính sách có chấp nhận kết quả tái sử dụng không?
- Task có hoàn tất nhưng số test bằng 0 không?
- Có test bị disabled/skipped hàng loạt không?

Nếu một suite bắt buộc có NO-SOURCE, pipeline nên fail hoặc yêu cầu giải trình rõ ràng. Không được tự động xem NO-SOURCE là thành công cho suite bắt buộc.

### 11.3. Kiểm tra JUnit XML và HTML report

Gradle thường tạo:

- XML: build/test-results/test/.
- HTML: build/reports/tests/test/index.html.

Task tùy chỉnh có thư mục riêng theo tên task, ví dụ build/test-results/integrationTest/ và build/reports/tests/integrationTest/.

JUnit XML thường chứa các thuộc tính như tests, failures, errors và skipped. CI có thể tổng hợp report của từng suite và áp dụng các điều kiện:

1. Có report cho mọi suite bắt buộc.
2. Tổng số test được discovery lớn hơn 0.
3. Số test thực thi không bị bỏ hết vì skipped/disabled.
4. failures và errors bằng 0 để pipeline đạt.
5. Lưu report kể cả khi build thất bại để phục vụ điều tra.

Một phép kiểm tra minh họa:

\[
\text{Executed count} = \text{tests} - \text{skipped}
\]

Nếu suite có tests = 12, skipped = 12, failures = 0, pipeline không nên kết luận đã có 12 test chạy thành công. Trong cách đếm report này, số test thực thi là 0.

Các định dạng XML có thể khác nhau theo framework và reporter. Cần kiểm tra schema/report thực tế trước khi viết parser; tránh cộng trùng suite cha và suite con nếu report có cấu trúc lồng nhau.

### 11.4. Lưu evidence ngay cả khi CI fail

Ví dụ với GitHub Actions:

~~~yaml
steps:
  - name: Run verification
    run: ./gradlew clean check --console=plain

  - name: Upload test evidence
    if: always()
    uses: actions/upload-artifact@v4
    with:
      name: test-evidence
      path: |
        **/build/test-results/**/*.xml
        **/build/reports/tests/**
      if-no-files-found: warn
~~~

Trong pipeline thực tế, thêm bước hậu kiểm số test theo từng suite bắt buộc. if: always() giúp giữ XML/HTML khi test fail hoặc bước build dừng sớm. Nếu không có report, CI phải chỉ ra suite nào thiếu evidence thay vì bỏ qua.

### 11.5. Bằng chứng cần lưu trong mỗi lần chạy

- Commit SHA và build identifier.
- Phiên bản Gradle wrapper, JDK và test framework.
- Task đã gọi, task outcome và filter đã áp dụng.
- Test runtime classpath hoặc thông tin engine cần thiết để chẩn đoán.
- Tổng số passed, failed, skipped và aborted nếu report hỗ trợ.
- XML/HTML report và log có liên quan.
- Môi trường, service dependency và test data version.

Những dữ liệu này giúp phân biệt lỗi sản phẩm với lỗi discovery hoặc cấu hình pipeline.

## 12. Quy trình chẩn đoán khi build xanh nhưng không thấy test

Đi từ phạm vi rộng nhất đến hẹp nhất:

### Bước 1: Xác nhận task được gọi

Đọc command CI và log Gradle. Nếu không có :project:test hoặc task suite mong đợi, kiểm tra pipeline có gọi check hay không, task tùy chỉnh có được nối vào check hay không, và có dùng -x hoặc điều kiện bỏ qua không.

### Bước 2: Xác nhận source được biên dịch

Kiểm tra vị trí file, source set và task compile. Nếu compileTestJava/compileTestKotlin báo NO-SOURCE, tìm lý do file không thuộc source set. Không bắt đầu bằng việc đổi tên annotation.

### Bước 3: Xác nhận output và classpath

Kiểm tra testClassesDirs, classpath và testRuntimeClasspath. Với custom Test task, so sánh output directory với source set dự kiến.

### Bước 4: Xác nhận filter

Tạm bỏ filter theo tên method, kiểm tra include/exclude, --tests, engine include/exclude và cấu hình scanForTestClasses nếu dùng framework có hỗ trợ. Sau đó thêm lại từng filter một.

### Bước 5: Xác nhận framework và engine

Đối chiếu annotation import với useJUnit(), useJUnitPlatform() hoặc useTestNG(). Kiểm tra runtime dependency có engine/launcher phù hợp. Xác minh version không xung đột.

### Bước 6: Đọc report

Xác định test không discovery, test disabled, test aborted hay task không chạy. Kiểm tra XML và HTML thay vì chỉ dựa vào console summary.

### Bước 7: Kiểm tra cache và điều kiện CI

Nếu task UP-TO-DATE hoặc FROM-CACHE, xác định chính sách có cho phép dùng kết quả trước đó không. Kiểm tra biến môi trường, property, onlyIf, task exclusion và điều kiện chạy job.

## 13. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| test là NO-SOURCE | Source set rỗng hoặc file đặt sai thư mục | Kiểm tra source directory và plugin |
| Task test không xuất hiện | Pipeline gọi assemble hoặc task không được nối vào graph | Gọi check; nối custom task vào check |
| Class biên dịch nhưng không discovery | Annotation sai, engine thiếu hoặc filter loại class | Kiểm tra import, runtime classpath và filter |
| JUnit Jupiter test không chạy | Dùng useJUnit() hoặc thiếu Jupiter Engine | Chọn useJUnitPlatform() và thêm Jupiter dependency |
| JUnit 4 test không chạy trên Platform | Thiếu Vintage Engine | Thêm junit-vintage-engine hoặc dùng JUnit 4 adapter trực tiếp |
| TestNG không chạy | Task dùng nhầm framework hoặc thiếu TestNG runtime | Cấu hình useTestNG() và dependency |
| Chạy toàn bộ được nhưng --tests không có kết quả | Pattern sai hoặc filter khác loại class | Dùng tên class đầy đủ, kiểm tra filter build script |
| Chỉ có test skipped | @Disabled, @Ignore, assumption hoặc điều kiện môi trường | Xem XML, rà soát lý do skip và yêu cầu suite |
| Gradle 8 build xanh với zero tests | Không có guard discovery mặc định tương đương Gradle 9 | Dùng CI postcondition trên XML |
| Gradle 9 vẫn có NO-SOURCE | Không có source input nên task không vào discovery | Bắt buộc suite phải có source/report/test count trong CI |
| Integration test không chạy trong check | Chỉ khai báo shouldRunAfter, không khai báo dependency | Dùng check.dependsOn(integrationTestTask) |
| Task UP-TO-DATE | Input/output không đổi | Chấp nhận cache hoặc ép chạy mới theo policy |
| Test source compile thất bại nhưng pipeline xanh | Task compile/test không nằm trong lifecycle được gọi hoặc failure bị che | Gọi check, kiểm tra ignoreFailures và job condition |

## 14. Những sai lầm cần tránh

1. **Đồng nhất BUILD SUCCESSFUL với test đã chạy.** Hãy kiểm tra task outcome và report.
2. **Chỉ nhìn số test discovered.** Test được discovery nhưng toàn bộ bị disabled vẫn không tạo bằng chứng thực thi.
3. **Chỉ bật failOnNoDiscoveredTests.** Guard này không bắt task NO-SOURCE, task không được gọi hoặc task bị disabled.
4. **Nhầm include với --tests.** Một loại lọc class file, loại còn lại lọc theo tên test được framework report.
5. **Cho rằng useJUnitPlatform() tự thêm engine.** Cần dependency runtime phù hợp.
6. **Đặt test ở folder tùy ý mà không khai báo source set.** File tồn tại không có nghĩa Gradle sẽ compile.
7. **Chỉ dùng shouldRunAfter để nối task.** Nó không tạo dependency trong task graph.
8. **Tắt test bằng property nhưng không báo trạng thái.** Điều kiện skip phải có lý do, owner và thời hạn.
9. **Coi UP-TO-DATE là test vừa chạy.** Đó là kết quả được tái sử dụng, không phải lần thực thi mới.
10. **Không lưu report khi pipeline fail.** Mất evidence làm việc điều tra khó hơn.
11. **Đếm test disabled là test passed.** Phải phân biệt tổng test, skipped và thực thi thực tế.
12. **Dùng bộ lọc quá rộng hoặc quá hẹp mà không có guard.** Thay đổi package/class có thể khiến pipeline không còn chọn test.

## 15. Checklist review cấu hình test discovery

- [ ] CI gọi check hoặc task kiểm thử bắt buộc.
- [ ] Task test xuất hiện trong task graph.
- [ ] Source set chứa đúng thư mục test.
- [ ] Compile task tạo class test trong output mong đợi.
- [ ] testClassesDirs và classpath đúng với source set.
- [ ] Annotation import đúng framework.
- [ ] Adapter, engine và launcher/provider có trên runtime classpath.
- [ ] Include/exclude, engine filter và --tests không loại hết test.
- [ ] failOnNoDiscoveredTests được bật trên Gradle 9.0+.
- [ ] failOnNoMatchingTests được bật cho filter.
- [ ] Suite bắt buộc không bị NO-SOURCE hoặc SKIPPED mà không giải trình.
- [ ] Report có test thực thi và không phải tất cả đều skipped.
- [ ] XML/HTML được lưu kể cả khi CI fail.
- [ ] Cache policy phân biệt kết quả tái sử dụng và lần chạy mới.

## 16. Bài tập áp dụng

Một dự án Kotlin/JVM dùng Gradle 9.1 có cấu hình:

~~~kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter-api:<version>")
}

tasks.named<Test>("test") {
    useJUnit()
    filter {
        includeTestsMatching("com.acme.payment.*")
    }
}
~~~

Các file test nằm trong src/test/kotlin/com/acme/payment/PaymentServiceTest.kt, dùng org.junit.jupiter.api.Test. CI gọi ./gradlew assemble. Pipeline báo xanh, nhưng không có thư mục build/test-results/test/.

Hãy trả lời:

1. Nêu ít nhất bốn nguyên nhân khiến test không được thực thi.
2. Sửa dependency và framework adapter cho JUnit Jupiter.
3. Đổi lệnh CI để chạy test thông qua lifecycle task.
4. Bổ sung guard fail-on-no-discovered-tests và fail-on-no-matching-tests cho Gradle 9.1.
5. Nêu thêm hai điều kiện CI cần kiểm tra để tránh build xanh khi suite rỗng hoặc mọi test đều disabled.

<details>
<summary>Gợi ý lời giải</summary>

Nguyên nhân:

- CI chỉ gọi assemble, không gọi check nên test task không nhất thiết nằm trong task graph.
- Task dùng useJUnit() trong khi source dùng annotation JUnit Jupiter.
- Dependency chỉ khai báo Jupiter API, thiếu engine và launcher theo cấu hình Gradle hiện hành.
- Filter có thể không khớp package/class hoặc bị filter khác loại bỏ.
- Nếu source set/task không nhận src/test/kotlin, file test không được biên dịch.

Ví dụ sửa:

~~~kotlin
dependencies {
    testImplementation(platform("org.junit:junit-bom:<junit-version>"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    failOnNoDiscoveredTests.set(true)
    filter {
        isFailOnNoMatchingTests = true
    }
}
~~~

Lệnh CI:

~~~bash
./gradlew clean check --console=plain
~~~

CI cần kiểm tra task test thực sự được chạy hoặc kết quả cache được chính sách cho phép; suite bắt buộc phải có XML report; tổng test được discovery lớn hơn 0; số test không bị skip hết. Đồng thời lưu XML/HTML để review. failOnNoDiscoveredTests không bắt được NO-SOURCE hoặc task không được gọi, nên hậu kiểm CI vẫn cần thiết.

</details>

## Kết luận

Test discovery là một chuỗi liên kết giữa task graph, source set, output đã biên dịch, classpath, bộ lọc, framework adapter và engine. Chỉ cần một mắt xích sai, Gradle có thể không tìm thấy test hoặc không đưa task vào lần build. Ngay cả khi test được discovery, disabled/skipped, NO-SOURCE, SKIPPED, UP-TO-DATE và FROM-CACHE vẫn mang ý nghĩa khác nhau.

Để tránh build xanh giả, hãy cấu hình đúng framework và runtime engine, nối mọi suite bắt buộc vào check, bật failOnNoDiscoveredTests trên Gradle 9.0+ và failOnNoMatchingTests khi dùng filter. Sau đó, CI phải xác nhận có report, có test thực thi và lưu evidence kể cả khi thất bại. Chỉ khi hiểu rõ task outcome cùng số test passed, failed và skipped, nhóm mới có thể kết luận pipeline đã thực sự kiểm tra phần mềm.

## Tài liệu tham khảo

- [Gradle User Manual: Testing in Java & JVM projects](https://docs.gradle.org/current/userguide/java_testing.html) — test detection, source set, framework, filter, report và troubleshooting.
- [Gradle DSL: Test](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.testing.Test.html) — Test task, failOnNoDiscoveredTests, framework adapter và class directory.
- [Gradle User Manual: Upgrading to Gradle 9.0](https://docs.gradle.org/current/userguide/upgrading_major_version_9.html) — thay đổi hành vi khi test source tồn tại nhưng không discovery được test.
- [Gradle User Manual: Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html) — source set và task do Java plugin tạo.
