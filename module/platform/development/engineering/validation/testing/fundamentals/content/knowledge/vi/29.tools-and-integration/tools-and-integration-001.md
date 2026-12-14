# Phân biệt framework kiểm thử, bộ chạy, thư viện assertion và công cụ báo cáo

Một dự án Java có thể dùng JUnit để viết test, Maven để chạy test, AssertJ để kiểm tra kết quả và Allure để tạo báo cáo dễ đọc. Bốn thành phần thường xuất hiện cùng nhau, nhưng chúng không làm cùng một việc. JUnit cung cấp mô hình viết test và vòng đời test; Maven Surefire tích hợp việc phát hiện và thực thi test vào build; AssertJ cung cấp cách diễn đạt điều kiện đúng/sai; Allure thu thập kết quả cùng bước thực thi và tệp đính kèm để tạo báo cáo.

Nếu nhóm gọi tất cả là “framework test”, việc cấu hình và điều tra lỗi dễ bị nhầm lẫn. Test không được phát hiện có thể là vấn đề runner hoặc engine. Assertion sai là failure của test. Báo cáo không xuất hiện có thể do adapter, định dạng artifact hoặc bước publish. Mỗi lớp cần được hiểu riêng để biết lỗi nằm ở đâu và cần kiểm tra thành phần nào.

**Framework kiểm thử, bộ chạy, thư viện assertion và công cụ báo cáo là các vai trò khác nhau trong cùng một chuỗi thực thi.** Một sản phẩm có thể đảm nhiệm nhiều vai trò, và một vai trò có thể được cung cấp bởi nhiều thư viện hoặc plugin. Điều quan trọng là hiểu trách nhiệm, giao diện kết nối và artifact mà từng thành phần tạo ra.

Bài học thuộc chương **Công cụ và tích hợp** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Nội dung sử dụng Java, JUnit Jupiter, Maven Surefire, AssertJ và Allure làm ví dụ để giải thích kiến trúc, cấu hình, adapter/plugin, báo cáo, tiêu chí lựa chọn và cách xử lý lỗi tích hợp.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt framework kiểm thử, test runner, assertion library và reporting tool.
2. Giải thích trách nhiệm của từng thành phần và cách chúng trao đổi dữ liệu.
3. Mô tả chuỗi từ biên dịch test, discovery, execution đến assertion, tạo artifact và publish report.
4. Nhận diện vai trò của JUnit Platform, Jupiter API, Jupiter Engine và Maven Surefire trong một dự án Java.
5. Viết test JUnit và sử dụng assertion của JUnit hoặc AssertJ.
6. Cấu hình một runner trong Maven hoặc Gradle để thực thi test.
7. Giải thích adapter, extension, engine và plugin kết nối các công cụ.
8. Phân biệt test result, JUnit XML, log, attachment và báo cáo HTML.
9. Chọn công cụ theo ngôn ngữ, loại test, khả năng tích hợp, khả năng chẩn đoán và chi phí bảo trì.
10. Điều tra các lỗi như test không được discover, engine không tương thích, assertion bị bỏ qua hoặc report không được publish.
11. Tích hợp một pipeline test tối thiểu và xác minh artifact đầu ra.

## 2. Bốn vai trò trong một hệ thống kiểm thử

| Thành phần | Câu hỏi nó trả lời | Trách nhiệm chính | Ví dụ |
|---|---|---|---|
| Test framework | Viết và tổ chức test như thế nào? | API, annotation, lifecycle, fixture, extension và mô hình test | JUnit Jupiter, TestNG, NUnit, pytest |
| Test runner | Test nào được tìm thấy và thực thi khi nào? | Discovery, lựa chọn, khởi chạy, điều phối và thu nhận kết quả | JUnit Platform Launcher, Maven Surefire, Gradle Test, IDE runner |
| Assertion library | Điều kiện nào được coi là đúng? | So sánh expected/actual, kiểm tra property và tạo thông tin failure | JUnit Assertions, AssertJ, Hamcrest |
| Reporting tool | Kết quả được trình bày và phân tích ra sao? | Tổng hợp kết quả, bước chạy, log, attachment, lịch sử và báo cáo | Allure Report, báo cáo Surefire, báo cáo CI |

Các vai trò có thể chồng lấn. Ví dụ, JUnit Jupiter cung cấp cả API viết test và một số assertion API. Maven Surefire vừa là plugin của build tool vừa tích hợp việc chạy test. Một CI server có thể hiển thị JUnit XML mà không phải là test runner. Khi phân tích hệ thống, hãy xác định vai trò đang được nói đến thay vì chỉ dựa vào tên sản phẩm.

## 3. Test framework: nơi mô tả và tổ chức test

**Test framework** cung cấp mô hình lập trình để người phát triển viết test theo một quy ước nhất quán. Framework thường định nghĩa:

- Cách đánh dấu test method hoặc test function.
- Vòng đời trước và sau test, trước và sau class/suite.
- Cách chuẩn bị fixture và dependency.
- Cách tổ chức test suite, nhóm, tag hoặc category.
- Cách chạy test tham số hóa và test có điều kiện.
- Cách mở rộng bằng extension, hook, fixture hoặc plugin.
- Cách báo trạng thái pass, fail, skipped hoặc aborted cho nền tảng thực thi.

Framework giúp tách mô tả hành vi cần kiểm tra khỏi cơ chế khởi chạy process và trình bày báo cáo.

### 3.1. Ví dụ với JUnit Jupiter

JUnit Jupiter là programming model của JUnit 5. Test dùng annotation như `@Test`, `@BeforeEach`, `@AfterEach` và `@ParameterizedTest`.

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class PriceCalculatorTest {
    private PriceCalculator calculator;

    @BeforeEach
    void setUp() {
        calculator = new PriceCalculator();
    }

    @Test
    void addsShippingFeeToDiscountedSubtotal() {
        int actual = calculator.total(800_000, 30_000, 10);

        // The assertion is shown in the next section.
    }
}
~~~

JUnit quản lý việc nhận diện annotation, tạo instance test theo lifecycle, gọi setup và teardown, rồi chuyển kết quả cho nền tảng thực thi. Test method vẫn cần assertion để kiểm tra expected result.

### 3.2. Framework không nhất thiết cung cấp mọi công cụ

Framework có thể cung cấp assertion cơ bản, nhưng nhóm vẫn có thể chọn thư viện assertion riêng. Framework cũng không nhất thiết tự sinh báo cáo HTML giàu thông tin hoặc lưu lịch sử qua nhiều build.

Ví dụ:

- JUnit cung cấp annotation, lifecycle và JUnit Assertions.
- AssertJ bổ sung fluent assertions để diễn đạt điều kiện dễ đọc.
- Allure JUnit adapter thu thập kết quả và step để tạo báo cáo.
- Surefire kết nối test với Maven lifecycle và sinh kết quả tương thích với công cụ CI.

### 3.3. Framework và test type

Một framework có thể phù hợp với một số loại test hơn các loại khác. JUnit có thể tổ chức unit test, integration test và một số test end-to-end; nhưng framework không tự tạo ra môi trường tích hợp. Test database, browser hoặc message broker vẫn cần fixture, container, driver, service hoặc test double thích hợp.

Không nên chọn framework chỉ vì nó có annotation tiện dụng. Cần xem khả năng quản lý tài nguyên, test song song, parameterization, timeout, extension và khả năng tích hợp với runner.

## 4. Test runner: phát hiện và thực thi test

**Test runner** điều phối việc chạy test. Tùy kiến trúc, runner có thể:

- Xác định source set hoặc thư mục test.
- Tìm test phù hợp với naming convention, annotation, tag hoặc filter.
- Chọn engine có khả năng thực thi test.
- Khởi tạo môi trường chạy và truyền cấu hình.
- Điều phối test tuần tự hoặc song song.
- Thu nhận kết quả và lỗi.
- Xuất dữ liệu kết quả cho reporting adapter hoặc build tool.

Runner trả lời câu hỏi: “Trong lần chạy này, test nào thực sự được thực thi?”

### 4.1. Runner và framework không phải một

Một class có annotation `@Test` chưa chắc được chạy. Runner phải tìm thấy class, chọn đúng engine và gọi framework tương ứng.

Nếu runner không nhận đúng test source set hoặc filter loại test ra khỏi suite, test method không được gọi. Trong trường hợp này, thêm assertion vào test không giải quyết được vấn đề.

### 4.2. Ví dụ runner trong Java

Trong hệ sinh thái JUnit 5:

- **JUnit Platform** cung cấp nền tảng khởi chạy và giao tiếp với test engine.
- **JUnit Jupiter Engine** thực thi test được viết theo programming model Jupiter.
- **Maven Surefire** tích hợp việc chạy test vào lifecycle Maven.
- **Gradle Test task** tích hợp test execution vào Gradle.
- **IDE runner** cho phép chạy test từ IDE.

JUnit Platform Console Launcher cũng có thể khởi chạy test từ command line. Đây là một lựa chọn runner khác với Maven hoặc Gradle.

### 4.3. Engine là gì?

Trong JUnit Platform, test engine là thành phần hiểu một mô hình test cụ thể và cung cấp khả năng discover/execute nó. Jupiter Engine chạy test JUnit Jupiter. Vintage Engine hỗ trợ chạy test viết theo JUnit 3/4 trong môi trường JUnit Platform khi dự án cần tương thích.

Engine không đồng nghĩa với runner:

- Runner/launcher điều phối phiên chạy.
- Engine hiểu cách tìm và thực thi test thuộc framework tương ứng.

Nếu có nhiều engine, platform có thể chọn engine phù hợp cho từng loại test.

## 5. Assertion library: kiểm tra expected và actual

**Assertion library** cung cấp API để diễn đạt điều kiện mà test phải xác minh. Assertion nhận giá trị thực tế, so sánh với expected hoặc kiểm tra một property. Khi điều kiện không thỏa, nó phát sinh assertion failure để runner ghi nhận test fail.

Assertion tốt cần:

- Kiểm tra đúng hành vi theo requirement hoặc contract.
- Dùng expected độc lập với actual.
- Cho biết expected và actual khi có thể.
- Có message hữu ích để điều tra.
- Không bỏ qua trạng thái hoặc side effect quan trọng.

### 5.1. JUnit Assertions

JUnit Jupiter có các assertion cơ bản:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceCalculatorTest {
    private final PriceCalculator calculator = new PriceCalculator();

    @Test
    void calculatesOrderTotal() {
        int actual = calculator.total(800_000, 30_000, 10);

        assertEquals(750_000, actual, "shipping fee must not be discounted");
    }

    @Test
    void rejectsNegativeAmount() {
        assertThrows(
            IllegalArgumentException.class,
            () -> calculator.total(-1, 0, 0)
        );
    }
}
~~~

JUnit Assertions là API assertion thuộc JUnit Jupiter. Chúng được gọi trong test method; không cần bật Java language assertion bằng JVM flag `-ea`.

### 5.2. AssertJ: fluent assertion

AssertJ là thư viện assertion độc lập có cú pháp fluent:

~~~java
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Test
void confirmsBooking() {
    BookingResult result = bookingService.confirm("BKG-101");

    assertThat(result.status()).isEqualTo(BookingStatus.CONFIRMED);
    assertThat(result.ticketId()).isNotBlank();
    assertThat(result.total()).isEqualTo(750_000);
}

@Test
void rejectsNegativeAmount() {
    assertThatThrownBy(() -> calculator.total(-1, 0, 0))
        .isInstanceOf(IllegalArgumentException.class)
        .hasMessageContaining("amount");
}
~~~

Fluent API có thể làm assertion về collection, object và exception dễ đọc hơn. Tuy nhiên, một assertion library khác không tự làm test tốt hơn. Nhóm vẫn phải chọn điều kiện đúng và tránh assertion quá rộng hoặc quá yếu.

### 5.3. Có thể dùng nhiều assertion library không?

Một dự án có thể dùng JUnit Assertions và AssertJ cùng lúc, nhưng nên thống nhất quy ước:

- Dùng một thư viện mặc định cho phần lớn test.
- Chỉ dùng thư viện thứ hai khi nó cung cấp khả năng diễn đạt rõ hơn.
- Tránh import trùng tên hoặc static import khiến người đọc không biết assertion đến từ đâu.
- Không tạo wrapper chỉ để đổi tên mọi assertion nếu wrapper không thêm ngữ nghĩa.

Không nên có nhiều thư viện assertion chồng lấn mà không có lý do bảo trì rõ ràng.

## 6. Reporting tool: biến kết quả chạy thành bằng chứng dễ dùng

**Reporting tool** thu thập, tổ chức hoặc trình bày kết quả kiểm thử. Nó có thể cung cấp:

- Tổng số test discovered, passed, failed, skipped và aborted.
- Tên test, suite, thời gian chạy và stack trace.
- Expected/actual từ assertion failure.
- Các bước thực thi và log.
- Screenshot, request/response đã lọc dữ liệu nhạy cảm, video hoặc file đính kèm.
- Lịch sử và xu hướng giữa các lần build.
- Liên kết đến build, commit hoặc test case.

Reporting tool giúp người phát triển và người kiểm thử hiểu kết quả, nhưng không thay thế runner và không tự bảo đảm test đã được chạy đúng.

### 6.1. Ví dụ các loại báo cáo

| Báo cáo/artifact | Nội dung | Ai thường tiêu thụ? |
|---|---|---|
| Console output | Tóm tắt chạy và lỗi | Developer, CI log |
| JUnit XML | Test case, trạng thái, thời gian, failure/error | CI server, test dashboard |
| Surefire text/XML report | Kết quả test do Maven Surefire ghi | Developer, CI |
| Allure results | Event, step, label, attachment và trạng thái | Allure Report |
| HTML report | Báo cáo có thể duyệt và lọc | QA, developer, stakeholder |
| Coverage report | Code coverage theo file/package/nhánh | Developer, reviewer |

JUnit XML là định dạng trao đổi phổ biến, không nên hiểu rằng mọi công cụ đều dùng một schema hoàn toàn giống nhau. Khi tích hợp, kiểm tra định dạng mà CI server hoặc reporting tool hỗ trợ.

### 6.2. Báo cáo Surefire và Allure khác nhau

Maven Surefire thường ghi kết quả test vào thư mục `target/surefire-reports`, bao gồm XML và text report. CI có thể đọc XML để hiển thị test result.

Allure dùng adapter tương ứng với framework để thu thập event và attachment, tạo dữ liệu kết quả rồi dùng công cụ Allure để dựng HTML report. Allure report có thể cung cấp step, label, attachment và cách nhóm kết quả phong phú hơn.

Hai loại artifact phục vụ nhu cầu khác nhau và có thể cùng tồn tại. Không cần thêm Allure nếu báo cáo chuẩn của CI đã đủ cho mục tiêu của nhóm.

## 7. Các thành phần kết hợp trong pipeline thực thi

Một pipeline Java điển hình có thể diễn ra như sau:

~~~text
Commit / Pull Request
        |
        v
Build tool (Maven / Gradle)
        |
        v
Compile production + test source
        |
        v
Test runner / launcher
        |
        v
Test engine (JUnit Jupiter)
        |
        v
Framework lifecycle + test method
        |
        v
Assertion library (JUnit Assertions / AssertJ)
        |
        v
Test result events and failures
        |
        +-----------------------+
        |                       |
        v                       v
JUnit XML / console       Reporting adapter
        |                       |
        v                       v
CI test publisher        Allure result files
        |                       |
        v                       v
CI test summary          Allure HTML report
        |                       |
        +-----------+-----------+
                    |
                    v
           Quality gate / decision
~~~

Các bước có thể được thực hiện bởi plugin hoặc process khác nhau. Sơ đồ thể hiện luồng trách nhiệm, không bắt buộc mọi dự án phải dùng đúng các sản phẩm này.

### 7.1. Ai gọi ai?

1. Developer hoặc CI gọi Maven/Gradle.
2. Build tool biên dịch source và khởi chạy test task/plugin.
3. Runner/launcher khám phá test và chọn engine.
4. Engine thực thi lifecycle do framework định nghĩa.
5. Test method gọi code ứng dụng và assertion library.
6. Assertion pass thì test tiếp tục; assertion fail hoặc exception không mong đợi được ghi nhận.
7. Listener hoặc adapter nhận sự kiện test.
8. Runner/plugin ghi artifact kết quả.
9. Reporting tool hoặc CI publisher đọc artifact và tạo báo cáo.
10. Quality gate dùng kết quả để quyết định build có đạt điều kiện hay không.

### 7.2. Không phải mọi test đều tạo report giống nhau

Unit test có thể chỉ cần JUnit XML. UI test có thể cần screenshot và video. API test có thể cần request/response đã loại bỏ secret. Performance test cần dữ liệu thời gian, throughput và percentile. Reporting pipeline phải giữ đúng loại evidence cần thiết, không chỉ gom tất cả vào một số pass/fail.

## 8. Ví dụ tích hợp Java với JUnit, AssertJ và Maven

Phần này minh họa một cấu hình tối thiểu. Version chỉ là ví dụ tương thích; khi áp dụng, cần chọn version phù hợp với Java runtime, dependency policy và các plugin hiện có của dự án.

### 8.1. Dependencies và runner trong Maven

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>example</groupId>
  <artifactId>booking-service</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>5.11.4</version>
      <scope>test</scope>
    </dependency>
    <dependency>
      <groupId>org.assertj</groupId>
      <artifactId>assertj-core</artifactId>
      <version>3.27.3</version>
      <scope>test</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.5.2</version>
      </plugin>
    </plugins>
  </build>
</project>
~~~

Trong dự án thực tế, có thể quản lý version bằng BOM hoặc dependency management để tránh khai báo lặp. Dependency `junit-jupiter` tập hợp các thành phần API và engine cần thiết cho test Jupiter. Surefire là plugin gắn việc chạy test vào Maven lifecycle.

### 8.2. Viết test method

~~~java
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

class PriceCalculatorTest {
    @Test
    void appliesDiscountToItemsButNotShipping() {
        PriceCalculator calculator = new PriceCalculator();

        int actual = calculator.total(
            800_000,
            30_000,
            10
        );

        assertThat(actual).isEqualTo(750_000);
    }
}
~~~

Trong ví dụ:

- JUnit Jupiter cung cấp `@Test` và mô hình thực thi test.
- Maven Surefire khởi chạy test trong Maven build.
- AssertJ thực hiện phép so sánh expected và actual.
- Surefire ghi kết quả để CI hoặc công cụ khác đọc.

### 8.3. Chạy test

~~~bash
mvn test
~~~

Lệnh này gọi Maven lifecycle đến phase test. Surefire tìm và thực thi test phù hợp với cấu hình. Nếu test fail, Maven thường trả exit code khác 0 để CI nhận biết build thất bại.

### 8.4. Artifact sau khi chạy

~~~text
target/
  classes/
  test-classes/
  surefire-reports/
    TEST-example.PriceCalculatorTest.xml
    example.PriceCalculatorTest.txt
~~~

Tên file cụ thể phụ thuộc package, class và cấu hình. Nếu không có report, kiểm tra test có được discover không, Surefire có chạy không, và cấu hình report có bị thay đổi không.

## 9. Ví dụ tích hợp reporting adapter với Allure

Khi cần báo cáo chi tiết theo step và attachment, dự án có thể tích hợp Allure với JUnit 5.

### 9.1. Adapter làm nhiệm vụ gì?

Adapter nằm giữa framework/test execution và reporting tool. Nó lắng nghe sự kiện như:

- Test bắt đầu/kết thúc.
- Step bắt đầu/kết thúc.
- Assertion hoặc exception xảy ra.
- Label, parameter hoặc metadata được gắn.
- Attachment được thêm vào kết quả.

Adapter chuyển các sự kiện đó sang định dạng mà reporting tool hiểu.

Ví dụ, Allure JUnit 5 adapter nhận event từ JUnit Platform/Jupiter và tạo các file kết quả trong thư mục cấu hình, thường là `allure-results`. Sau đó Allure CLI hoặc plugin dựng HTML report từ các file này.

### 9.2. Gắn step và attachment

Ví dụ minh họa dùng annotation của Allure:

~~~java
import io.qameta.allure.Step;
import org.junit.jupiter.api.Test;

class BookingApiTest {
    @Test
    void createsBooking() {
        String bookingId = createBookingRequest();
        verifyBookingCreated(bookingId);
    }

    @Step("Gửi yêu cầu tạo booking")
    String createBookingRequest() {
        // Call the test API client and return the created ID.
        return "BKG-101";
    }

    @Step("Xác minh booking đã được tạo")
    void verifyBookingCreated(String bookingId) {
        // Read the booking and assert its state.
    }
}
~~~

Đây là ví dụ cấu trúc; test client và assertion cần được bổ sung theo API thực tế. Không ghi token, password, dữ liệu cá nhân hoặc payload bí mật vào step/attachment.

Với Allure Java, annotation `@Step` cần cơ chế AspectJ tương ứng được cấu hình để chặn lời gọi phương thức và ghi step. Nếu dự án không dùng weaving, có thể tạo step tường minh bằng API `Allure.step(...)`. Chọn một cách tích hợp và xác minh report thực sự chứa step trước khi dựa vào nó.

### 9.3. Sinh và publish report

Một quy trình thường gồm:

1. Test adapter ghi result files.
2. Build hoặc CI lưu các file này thành artifact.
3. Allure CLI/plugin đọc result files và dựng HTML report.
4. CI publish report hoặc cung cấp liên kết để nhóm xem.

Không nhầm adapter với report generator:

- Adapter thu thập và chuyển sự kiện.
- Result files lưu dữ liệu đầu vào.
- Generator dựng báo cáo HTML.
- CI lưu trữ hoặc publish kết quả.

Nếu test chạy pass nhưng report không có, cần kiểm tra từng bước của chuỗi này.

## 10. Adapter, extension và plugin khác nhau thế nào?

Các thuật ngữ này có thể được dùng gần nhau, nhưng thường có vai trò khác nhau.

| Thành phần | Mục đích | Ví dụ vai trò |
|---|---|---|
| Adapter | Chuyển đổi hoặc kết nối giao diện giữa hai hệ thống | Allure JUnit adapter chuyển test events thành Allure results |
| Extension | Mở rộng lifecycle hoặc hành vi của framework | JUnit extension cấp parameter, quản lý resource hoặc callback |
| Engine | Hiểu và thực thi một mô hình test | JUnit Jupiter Engine |
| Plugin | Thêm chức năng vào build tool hoặc reporting tool | Maven Surefire plugin, plugin tạo report |
| Listener/reporter | Nhận sự kiện và ghi nhận kết quả | TestExecutionListener, CI test result collector |

Một plugin có thể chứa adapter hoặc listener; tên gọi phụ thuộc kiến trúc của sản phẩm. Hãy xem tài liệu tích hợp để biết nó được nạp ở đâu, chạy trong process nào và tạo artifact nào.

### 10.1. JUnit extension

JUnit extension có thể:

- Thực hiện logic trước/sau test.
- Cung cấp parameter cho test method.
- Can thiệp vào exception handling.
- Quản lý resource theo lifecycle.
- Tích hợp với dependency injection hoặc môi trường test.

Extension thay đổi hoặc mở rộng hành vi thực thi test. Nó không mặc nhiên là reporting adapter.

### 10.2. Plugin của build tool

Maven/Gradle plugin kết nối công cụ với build lifecycle:

- Chạy test.
- Thu thập kết quả.
- Đo coverage.
- Dựng report.
- Thực hiện quality gate.

Kiểm tra plugin version và cấu hình tương thích với Java, framework, engine và phiên bản build tool.

### 10.3. Không cài plugin chỉ vì có sẵn

Mỗi plugin bổ sung dependency, cấu hình, điểm lỗi và yêu cầu bảo trì. Chỉ thêm plugin khi có nhu cầu cụ thể như chạy một engine, tạo artifact, tích hợp một dịch vụ hoặc cung cấp thông tin chẩn đoán còn thiếu.

## 11. Reporting artifacts và cách sử dụng

Artifact là tệp hoặc dữ liệu được tạo trong quá trình build/test và có thể được lưu, chuyển giao hoặc tiêu thụ ở bước sau.

### 11.1. JUnit XML

JUnit XML thường mô tả:

- Test suite và test case.
- Tên test.
- Thời gian thực thi.
- Trạng thái failure/error/skipped.
- Thông điệp và stack trace.

CI có thể đọc XML để hiển thị tổng kết và liên kết failure với build. Artifact cần được giữ ngay cả khi test fail; nếu pipeline chỉ upload khi build pass, nhóm có thể mất bằng chứng quan trọng nhất.

### 11.2. Allure result và HTML report

Allure result files có thể chứa metadata, step, status và attachment. HTML report được dựng từ các result files. Nên lưu result files hoặc HTML theo retention policy để hỗ trợ điều tra và so sánh lịch sử.

### 11.3. Log và attachment

Attachment có thể là:

- Screenshot hoặc video của UI.
- Request/response đã mask.
- Log hoặc trace liên quan.
- File đầu vào/đầu ra.
- Snapshot dữ liệu.
- Báo cáo hiệu năng.

Attachment cần có giới hạn kích thước, chính sách lưu trữ và lọc dữ liệu nhạy cảm. Không nên đính kèm toàn bộ log hệ thống nếu chỉ một đoạn liên quan đến test.

### 11.4. Coverage report

Coverage tool tạo dữ liệu thực thi và report riêng. Ví dụ JaCoCo có thể thu thập execution data và dựng báo cáo line/branch coverage. JaCoCo không thay thế JUnit runner hay assertion library.

Pipeline có thể có nhiều artifact:

- JUnit XML cho test result.
- Allure report cho step và attachment.
- JaCoCo XML/HTML cho code coverage.
- Log/trace cho điều tra.

Mỗi artifact phục vụ một câu hỏi khác nhau.

## 12. Tiêu chí lựa chọn công cụ

Không chọn công cụ chỉ vì phổ biến hoặc có nhiều tính năng. Hãy bắt đầu từ nhu cầu kiểm thử và môi trường dự án.

### 12.1. Tương thích hệ sinh thái

- Ngôn ngữ và runtime đang dùng.
- Build tool và CI server.
- Framework/engine hiện tại.
- Phiên bản Java hoặc platform.
- Dependency policy và license.
- Hỗ trợ môi trường container hoặc test service.

Một công cụ mạnh nhưng không tương thích runtime hoặc build pipeline sẽ tạo chi phí lớn.

### 12.2. Khả năng diễn đạt và tổ chức test

- Lifecycle, fixture và setup/teardown.
- Parameterized test và test data.
- Parallel execution.
- Timeout, retry và test isolation.
- Extension/plugin API.
- Khả năng chạy unit, integration, API hoặc UI test.

### 12.3. Khả năng chẩn đoán

- Failure message có expected/actual rõ không?
- Có stack trace và source location không?
- Có hỗ trợ log, screenshot, trace và attachment không?
- Có liên kết test với requirement, ticket hoặc commit không?
- Có lịch sử để nhận diện flaky test không?

### 12.4. Khả năng tích hợp và chuẩn artifact

- Có thể xuất JUnit XML hoặc định dạng CI hiểu không?
- Reporting adapter có tương thích framework version không?
- Artifact có thể được lưu và tải về không?
- Có thể chạy local và CI với cấu hình nhất quán không?
- Plugin có được duy trì và có hướng nâng cấp không?

### 12.5. Chi phí tổng thể

Xem cả:

- Thời gian học và áp dụng.
- Chi phí license hoặc hạ tầng.
- Tốc độ thực thi.
- Độ phức tạp cấu hình.
- Chi phí cập nhật plugin/adapter.
- Khả năng tuyển dụng và chia sẻ kiến thức.
- Rủi ro phụ thuộc vendor hoặc định dạng độc quyền.

### 12.6. Chọn bộ công cụ tối thiểu

Một dự án Java nhỏ có thể bắt đầu với:

- JUnit Jupiter để viết và tổ chức test.
- Maven Surefire hoặc Gradle Test để thực thi.
- JUnit Assertions hoặc AssertJ để kiểm tra kết quả.
- JUnit XML và báo cáo mặc định của CI.

Chỉ thêm Allure, coverage plugin, browser adapter hoặc công cụ khác khi có nhu cầu cụ thể. Bộ công cụ nhỏ, dễ hiểu và ổn định thường dễ duy trì hơn một chuỗi plugin phức tạp mà nhóm không khai thác.

## 13. Các failure mode khi tích hợp công cụ

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Build xanh nhưng báo 0 test | Sai source set, naming, filter hoặc discovery | Kiểm tra test report, runner task và test pattern |
| Test JUnit 5 không được chạy | Thiếu Jupiter Engine hoặc runner/provider không hỗ trợ Platform | Kiểm tra dependency, engine và Surefire/Gradle version |
| Test chạy trong IDE nhưng không chạy CI | IDE runner và build runner có cấu hình khác | Chạy cùng lệnh build local/CI và so sánh config |
| Annotation không được nhận | Import nhầm JUnit 4/5 hoặc thiếu engine | Kiểm tra package import và dependency tree |
| Assertion không làm test fail | Assertion không được gọi, bị catch/ignore hoặc test không chạy | Kiểm tra flow, exception handling và report |
| AssertJ không tìm thấy class | Dependency thiếu hoặc scope sai | Kiểm tra test classpath và dependency resolution |
| Report XML không xuất hiện | Runner không chạy, report bị tắt hoặc output path khác | Kiểm tra log plugin và thư mục artifact |
| Allure report rỗng | Adapter không được nạp hoặc result directory sai | Kiểm tra adapter, result files và command generate |
| Allure thiếu step/attachment | Annotation hoặc adapter không ghi event | Kiểm tra integration version và cách gắn step |
| CI không hiển thị test result | XML không được publish hoặc path pattern sai | Kiểm tra artifact upload/publisher configuration |
| Test chạy trùng | Nhiều task hoặc runner cùng discover một suite | Kiểm tra task graph, include/exclude và CI stages |
| Test flaky khi chạy song song | Shared mutable state, port hoặc dữ liệu dùng chung | Cô lập fixture, namespace và tài nguyên |
| Kết quả khác giữa local và CI | Java version, timezone, environment hoặc dependency khác | Ghi nhận runtime, config và build metadata |
| Report có dữ liệu nhạy cảm | Attachment/log chưa được lọc | Mask dữ liệu và review chính sách artifact |

### 13.1. Điều tra theo ranh giới thành phần

Khi pipeline lỗi, đi theo chuỗi:

1. Build có biên dịch được test không?
2. Runner có được gọi không?
3. Runner có discover đúng số test không?
4. Engine có được nạp và thực thi không?
5. Test method có bắt đầu không?
6. Assertion có được gọi và kết quả có được ghi nhận không?
7. Adapter có nhận event không?
8. Artifact có được tạo đúng vị trí không?
9. CI/report generator có đọc và publish artifact không?

Tìm bước đầu tiên không tạo ra kết quả mong đợi. Cách này giúp tránh thay đổi assertion khi vấn đề thực tế nằm ở discovery hoặc reporting.

## 14. Ví dụ cấu hình Gradle

Với Gradle, framework và assertion library vẫn giữ vai trò tương tự; Gradle Test task đóng vai trò tích hợp thực thi test.

~~~kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testImplementation("org.assertj:assertj-core:3.27.3")
}

tasks.test {
    useJUnitPlatform()
    reports {
        junitXml.required.set(true)
        html.required.set(true)
    }
}
~~~

Chạy:

~~~bash
./gradlew test
~~~

Gradle dùng JUnit Platform khi gọi `useJUnitPlatform()`. Report mặc định thường được ghi dưới thư mục build reports của project. Đường dẫn cụ thể phụ thuộc cấu hình và phiên bản Gradle.

Không cấu hình cả Maven Surefire và Gradle Test trong cùng một build nếu dự án chỉ dùng một build tool. Chọn một đường chạy chuẩn để local và CI có kết quả nhất quán.

## 15. Bài tập tích hợp thực hành

### Mục tiêu

Tích hợp một pipeline Java nhỏ gồm framework JUnit Jupiter, runner Maven Surefire, assertion library AssertJ và reporting artifact JUnit XML. Sau đó, tùy chọn mở rộng bằng Allure adapter.

### Bước 1 – Tạo project và test basis

Tạo một project Java có lớp `PriceCalculator` với quy tắc:

- Tiền hàng là 800.000 đồng.
- Giảm giá 10% chỉ áp dụng cho tiền hàng.
- Phí giao hàng là 30.000 đồng.
- Tổng mong đợi là 750.000 đồng.

Ghi expected result trước khi viết test.

### Bước 2 – Thêm framework và assertion library

Thêm JUnit Jupiter và AssertJ ở test scope theo cấu hình Maven ở phần 8. Kiểm tra dependency tree để chắc chắn test classpath có API và engine phù hợp.

### Bước 3 – Viết test có assertion

~~~java
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

class PriceCalculatorTest {
    @Test
    void doesNotDiscountShippingFee() {
        PriceCalculator calculator = new PriceCalculator();

        int actual = calculator.total(800_000, 30_000, 10);

        assertThat(actual).isEqualTo(750_000);
    }
}
~~~

### Bước 4 – Chạy qua runner

Chạy `mvn test`. Xác minh:

- Test class được discover.
- Test method bắt đầu và hoàn tất.
- Build trả exit code phù hợp.
- Test report XML được tạo.

### Bước 5 – Kiểm tra failure path

Tạm thay expected thành 749.000 để test fail. Xác minh:

- Assertion failure hiển thị expected và actual.
- Maven build trả trạng thái thất bại.
- XML report ghi nhận test failure.
- CI có thể đọc artifact dù build fail.

Sau khi xác minh, khôi phục expected đúng là 750.000. Không để thay đổi thử nghiệm làm sai test cuối cùng.

### Bước 6 – Publish kết quả

Cấu hình CI thu thập các file JUnit XML từ thư mục Surefire report. Kiểm tra trang build hiển thị test name, pass/fail, thời gian và failure detail.

### Bước 7 – Mở rộng bằng Allure (tùy chọn)

Thêm Allure JUnit adapter tương thích với JUnit version đang dùng. Chạy test và xác minh result files được tạo. Dùng Allure CLI hoặc plugin tương ứng để dựng HTML report, rồi lưu report làm artifact của build.

### Bằng chứng hoàn thành

- Có test JUnit Jupiter được discover và thực thi.
- AssertJ phát hiện expected không khớp actual.
- Surefire tạo JUnit XML.
- CI hiển thị kết quả test từ XML.
- Nếu tích hợp Allure, result files và HTML report được tạo.
- Build lưu lại bằng chứng khi test fail.

### Câu hỏi tự đánh giá

1. Nếu test không được discover, nên kiểm tra framework, runner hay assertion trước?
2. Nếu test fail nhưng XML không có, ranh giới nào cần điều tra?
3. Vì sao Allure adapter không thay thế JUnit Jupiter Engine?
4. Vì sao một test pass trong IDE nhưng 0 test trong CI?
5. Artifact nào giúp CI hiển thị trạng thái test; artifact nào cung cấp step và attachment chi tiết?

**Đáp án gợi ý:**

1. Bắt đầu ở runner discovery, test source set, filter và engine.
2. Kiểm tra runner/plugin, output path, report configuration và việc artifact có được giữ khi build fail không.
3. Adapter thu thập và chuyển event sang định dạng báo cáo; engine thực thi test Jupiter.
4. IDE và CI có thể dùng runner, filter, classpath hoặc runtime khác nhau.
5. JUnit XML thường phục vụ CI test publisher; Allure result và HTML report có thể cung cấp step, label và attachment.

## 16. Những sai lầm thường gặp

1. **Gọi tất cả là framework:** làm mờ trách nhiệm và khó tìm điểm lỗi. Hãy gọi đúng framework, runner, assertion library và reporting tool.
2. **Nghĩ có annotation là test sẽ chạy:** annotation chỉ mô tả test; runner và engine phải discover/execute nó.
3. **Dùng Java `assert` thay cho assertion library:** Java assertions có thể bị tắt theo cấu hình JVM; dùng JUnit Assertions hoặc AssertJ trong test.
4. **Cho rằng reporting tool chạy test:** reporting tool thường tiêu thụ kết quả hoặc event; runner mới điều phối execution.
5. **Thêm nhiều adapter trùng lặp:** có thể tạo report trùng, tăng dependency và gây xung đột.
6. **Chỉ upload report khi build pass:** làm mất evidence của các lần chạy fail.
7. **Không khóa version tương thích:** framework, engine, runner và adapter có thể không tương thích.
8. **Dùng report HTML làm nguồn dữ liệu duy nhất:** giữ artifact máy đọc được như JUnit XML hoặc raw results để tích hợp CI.
9. **Đính kèm log không lọc:** có thể làm lộ token, secret hoặc dữ liệu cá nhân.
10. **Chạy test khác nhau giữa local và CI:** cần chuẩn hóa build command, runtime, profile và cấu hình.

## 17. Checklist thiết kế tích hợp

- [ ] Framework được chọn phù hợp ngôn ngữ, runtime và loại test.
- [ ] Runner được cấu hình để discover đúng test source set và engine.
- [ ] Framework API và engine version tương thích.
- [ ] Assertion library có expected/actual rõ và thông báo hữu ích.
- [ ] Không dựa vào Java language assertion để kiểm tra test.
- [ ] Reporting tool nhận đúng event hoặc artifact.
- [ ] Adapter/plugin tương thích với framework và runner.
- [ ] Định dạng báo cáo và output path được xác định.
- [ ] CI thu thập artifact cả khi test/build thất bại.
- [ ] Test report phân biệt pass, fail, skipped và không được chạy.
- [ ] Log/attachment được lọc secret và dữ liệu nhạy cảm.
- [ ] Test có thể chạy bằng cùng build command trên local và CI.
- [ ] Version và cấu hình plugin được quản lý có chủ đích.
- [ ] Không cài thêm công cụ nếu chưa có nhu cầu rõ ràng.
- [ ] Có bước xác minh failure path, không chỉ lần chạy pass.

## 18. Ghi nhớ

**Framework kiểm thử định nghĩa cách viết và tổ chức test; runner phát hiện và điều phối việc thực thi; assertion library kiểm tra expected so với actual; reporting tool trình bày kết quả và bằng chứng.** Các vai trò có thể được gộp trong một sản phẩm hoặc kết nối qua engine, extension, listener, adapter và plugin, nhưng trách nhiệm của chúng vẫn cần được phân biệt.

Trong ví dụ Java, JUnit Jupiter cung cấp programming model và engine; Maven Surefire hoặc Gradle Test tích hợp execution vào build; JUnit Assertions hoặc AssertJ kiểm tra điều kiện; JUnit XML và Allure results cung cấp artifact cho CI và báo cáo. Một pipeline đáng tin phải xác minh cả discovery, execution, assertion, tạo artifact và publish.

Khi chọn công cụ, ưu tiên tương thích, khả năng chẩn đoán, định dạng artifact, chi phí bảo trì và nhu cầu thực tế của nhóm. Khi có lỗi, tìm ranh giới đầu tiên không hoạt động như mong đợi thay vì thay đổi ngẫu nhiên nhiều plugin. Tích hợp tốt tạo ra kết quả có thể lặp lại, đọc được và đủ bằng chứng để nhóm đưa ra quyết định chất lượng.
