# Quản lý phiên bản tương thích giữa Java, Mockito, JUnit và Spring

## 1. Vấn đề thực tế: test đúng nhưng môi trường không chạy được

Khi viết unit test Java, lỗi không phải lúc nào cũng nằm trong assertion, stubbing hay `verify`. Cùng một bài test dùng Mockito và JUnit có thể chạy trên máy lập trình viên nhưng thất bại trên CI vì phiên bản JDK, test engine, Mockito hoặc Spring không tương thích. Ngược lại, một lần nâng cấp `spring-boot-starter-test` có thể làm thay đổi nhiều thư viện gián tiếp dù không có dòng code test nào bị sửa.

Trong chương **Công cụ và môi trường** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, bài này giúp lựa chọn và duy trì tổ hợp phiên bản để thực hành test double, stubbing, argument matcher, `verify` và `ArgumentCaptor` một cách ổn định. Mục tiêu là biết **đọc yêu cầu tối thiểu, dùng nguồn quản lý phiên bản, xem phiên bản thực tế được giải quyết và chẩn đoán lỗi**, thay vì đoán hoặc nâng từng dependency cho đến khi build xanh.

Sau bài học, bạn có thể:

- Giải thích mối quan hệ giữa JDK chạy build/test, mức Java khi biên dịch, JUnit Platform/Jupiter, Mockito, Spring Framework và Spring Boot.
- Chọn một tổ hợp khả thi cho dự án thuần Java hoặc Spring Boot và nhận biết khi nâng JDK là điều kiện tiên quyết.
- Để Spring Boot BOM hoặc JUnit BOM giữ phiên bản thư viện thống nhất; hạn chế khai báo phiên bản thủ công.
- Kiểm tra dependency tree, test runtime classpath và cấu hình Maven/Gradle Wrapper.
- Xử lý các lỗi như `UnsupportedClassVersionError`, `NoSuchMethodError`, không phát hiện test, hoặc mock maker không khởi tạo được.
- Phân biệt Mockito trong unit test thuần Java với việc thay Spring bean bằng `@MockitoBean` trong context test.

> **Phạm vi:** các mốc phiên bản dưới đây là những điều kiện được đối chiếu với tài liệu chính thức vào tháng 12/2026. Chúng minh họa cách lựa chọn phiên bản, không phải danh sách mọi cặp phiên bản đã được thử nghiệm. Khi thiết lập dự án, luôn kiểm tra tài liệu của **đúng nhánh và patch version** đang sử dụng.

## 2. Có nhiều lớp phiên bản cần tương thích

Một bài test chạy qua chuỗi công cụ:

~~~text
JDK chạy Maven/Gradle/IDE/CI
    |
    v
Maven hoặc Gradle + plugin biên dịch + plugin chạy test
    |
    v
Test class đã biên dịch -- JUnit Platform (launcher/engine)
    |                           |
    |                           v
    |                       JUnit Jupiter
    |                           |
    v                           v
Mockito core / MockitoExtension -- các dependency chuyển tiếp
    |
    v
Class đang kiểm thử / các collaborator thật, fake, stub, mock
    |
    +--> Nếu dùng Spring context: Spring Framework / Spring Boot
~~~

Mỗi tầng có một vai trò:

| Thành phần | Nó quyết định điều gì? | Điều cần kiểm tra |
| --- | --- | --- |
| **JDK chạy test** | JVM tải class và thực thi các thư viện | `java -version` trong máy và CI; JDK thực sự do build tool dùng |
| **Java source/target/release** | Cú pháp và bytecode đầu ra | `maven.compiler.release` hoặc Gradle Java toolchain |
| **Maven/Gradle cùng plugin test** | Biên dịch, khám phá và chạy test | Wrapper, Surefire/Failsafe, `useJUnitPlatform()` |
| **JUnit Platform** | Cơ chế khám phá/khởi chạy test engine | Có launcher tương thích trên test runtime classpath |
| **JUnit Jupiter** | `@Test`, assertion, extension và Jupiter engine | Phiên bản các module JUnit được đồng bộ |
| **Mockito** | Tạo mock/spy, stubbing, verification | Java tối thiểu, tương thích bytecode/agent, `mockito-junit-jupiter` khi dùng extension |
| **Spring Framework/Boot** | Context, bean injection và dependency management | Nhánh Spring hỗ trợ JDK, BOM và thư viện test được quản lý |

**Phân biệt JDK biên dịch và JDK thực thi:** tùy cấu hình, biên dịch với `--release 17` không tự bảo đảm test chạy bằng JDK 17. Nếu Maven/Gradle, IDE hoặc CI dùng JVM khác, lỗi vẫn xảy ra. Kiểm tra cả phiên bản Java **của build tool** và toolchain/test launcher được cấu hình.

**Phân biệt Spring Framework với Spring Boot:** Spring Framework cung cấp lõi ứng dụng và hỗ trợ Spring Test; Spring Boot cung cấp quản lý phiên bản, starter và tiện ích kiểm thử tích hợp. Một ứng dụng Spring Framework thuần không đương nhiên có BOM và cấu hình test mà Spring Boot cung cấp.

## 3. Các mốc tương thích nền tảng cần thuộc

Theo tài liệu chính thức của từng dự án, có thể dùng bảng sau làm điểm xuất phát:

| Dòng công nghệ | Yêu cầu Java tối thiểu | Ý nghĩa khi chọn |
| --- | ---: | --- |
| **JUnit 5.x** | Java 8 | Dành cho nhiều dự án cũ dùng Java 8/11; JUnit Platform thuộc dòng 1.x |
| **JUnit 6.x** | Java 17 | Không thể dùng để chạy test trên Java 8/11; Platform/Jupiter cùng dòng số 6.x |
| **Mockito 4.x** | Java 8 | Một lựa chọn cho dự án bị ràng buộc Java 8; đã là dòng cũ |
| **Mockito 5.x** | Java 11 | Chạy từ Java 11, hỗ trợ mock maker inline theo mặc định |
| **Spring Boot 3.5.x** | Java 17 | Dùng Spring Framework 6.2.x; các test dependency do Boot 3.5 BOM quản lý |
| **Spring Boot 4.2.x** | Java 17 | Dùng Spring Framework 7.1.x; cần xem lại các tích hợp tương thích nhánh 4.2 |

Nguồn kiểm tra: [Mockito README](https://github.com/mockito/mockito/blob/main/README.md), [JUnit 5 User Guide](https://docs.junit.org/5.13.2/user-guide/index.html), [JUnit 6 release notes](https://docs.junit.org/6.0.0/release-notes.html), [Spring Boot 3.5 requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html), [Spring Boot 4 requirements](https://docs.spring.io/spring-boot/system-requirements.html).

Lưu ý một số điều dễ hiểu sai:

- **Java tối thiểu không có nghĩa mọi bản Java mới hơn đều tự động hoạt động với mọi patch thư viện.** JDK mới đôi khi yêu cầu bản Byte Buddy/Mockito mới để hỗ trợ class file mới; đối chiếu phiên bản thực tế trong dependency tree.
- **JUnit 5 và JUnit 6 dùng tên API quen thuộc** như `org.junit.jupiter.api.Test`, nhưng vẫn khác mức Java tối thiểu và có thay đổi về Platform. Không nâng một mình `junit-jupiter-api` mà bỏ quên engine/launcher.
- **Mockito 5 yêu cầu Java 11**, còn Spring Boot 3.x/4.x yêu cầu Java 17, vì vậy dự án Boot hiện đại bị ràng buộc trước hết bởi yêu cầu của Boot.
- **JUnit 6 không bắt buộc phải chọn chỉ vì JDK là 17 hoặc 21.** Nếu ứng dụng hiện đang dùng tổ hợp JUnit 5 được BOM quản lý ổn định, có thể giữ nguyên cho đến khi có kế hoạch nâng phiên bản.
- **Spring Boot không tương đương Spring Framework:** giữ đúng nhánh Framework mà phiên bản Boot lựa chọn; không ép Framework lên nhánh mới chỉ để "bắt kịp bản mới".

### Ba tình huống ra quyết định

**Dự án Java 8:** Có thể dùng JUnit 5 và dòng Mockito còn hỗ trợ Java 8, chẳng hạn Mockito 4. Không dùng Mockito 5 hoặc JUnit 6. Spring Boot 3.5/4.2 cũng không phù hợp với mức Java này.

**Dự án Java 11 thuần Java:** Có thể dùng Mockito 5 với JUnit 5. Không dùng JUnit 6 nếu JDK chạy test vẫn là 11. Nếu muốn lên Spring Boot 3.x/4.x, cần nâng runtime tối thiểu lên Java 17.

**Dự án Java 17/21/25 dùng Spring Boot:** Chọn một nhánh Boot phù hợp và để Boot quản lý JUnit/Mockito trước tiên. Sau đó kiểm tra runtime Java và toolchain, các starter bên ngoài và plugin build. Ví dụ, tài liệu Spring Boot 4.2 nêu mức Java tối thiểu 17 và hỗ trợ Gradle 8.14+ thuộc dòng 8.x hoặc Gradle 9.x; các nhánh Boot khác có yêu cầu plugin build riêng.

## 4. Quy tắc quản lý phiên bản: có một nguồn sự thật

**BOM (Bill of Materials)** là tập quy tắc quản lý phiên bản của các dependency liên quan. Khi cùng một BOM quản lý các module JUnit, chúng không bị kéo về những patch ngẫu nhiên vì dependency chuyển tiếp.

Cần phân biệt hai bối cảnh:

| Bối cảnh | Nguồn phiên bản ưu tiên | Cách khai báo test dependency |
| --- | --- | --- |
| Dự án **Spring Boot** | Spring Boot parent/BOM đúng phiên bản Boot | Thường chỉ cần `spring-boot-starter-test` với scope test |
| Dự án **Java thuần** | JUnit BOM cho các module JUnit; khai báo cùng một phiên bản Mockito cho hai artifact Mockito cần dùng | `junit-jupiter`, `junit-platform-launcher`, `mockito-core`/`mockito-junit-jupiter` |

Với Spring Boot, `spring-boot-starter-test` cung cấp JUnit Jupiter, Mockito và nhiều công cụ test thông dụng. Không nên thêm riêng một phiên bản `junit-jupiter-api` hoặc `mockito-core` chỉ vì ví dụ trên mạng làm vậy, trừ khi bạn thực sự có lý do thay đổi phiên bản đã được Boot kiểm thử và quản lý.

**Một quy tắc rất quan trọng:** phiên bản được viết trong `pom.xml`/`build.gradle` **chưa chắc là phiên bản thực sự tải vào test runtime**. Maven và Gradle còn áp dụng quy tắc quản lý phiên bản, constraints, conflict resolution và dependency chuyển tiếp. Luôn xem cây dependency thực tế sau khi cấu hình.

## 5. Ví dụ Maven: dự án Spring Boot dùng starter test

Ví dụ dưới đây minh họa cấu hình Maven cho **Spring Boot 4.2.0 + Java 17**. Trong ứng dụng thật, dùng phiên bản Boot được dự án chọn và phù hợp với chính sách hỗ trợ; đoạn này không yêu cầu mọi dự án phải nâng lên 4.2.0.

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>example</groupId>
    <artifactId>mocking-training</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

Điểm cần quan sát:

1. **Parent Boot** thiết lập quản lý phiên bản và cấu hình plugin phù hợp cho dòng Boot đã chọn.
2. `java.version` mô tả mục tiêu Java của dự án; máy chạy Maven/CI vẫn phải sử dụng JDK tương thích.
3. `spring-boot-starter-test` có scope `test`, tránh kéo công cụ test vào dependency runtime của ứng dụng.
4. **Không đặt số phiên bản JUnit/Mockito thủ công** trong hai dependency trên. Spring Boot BOM đã giải quyết chúng.
5. Nếu ứng dụng dùng **Spring Boot 3.5.x**, áp dụng nguyên tắc tương tự nhưng dùng đúng parent/BOM 3.5.x, không trộn parent Boot 3 với module lõi Boot 4.

Tài liệu liệt kê các thư viện test của Boot: [Spring Boot 4.2 test scope dependencies](https://docs.spring.io/spring-boot/4.2/reference/testing/test-scope-dependencies.html) và [Spring Boot 3.5 testing](https://docs.spring.io/spring-boot/3.5/reference/testing/index.html).

**Cẩn thận với BOM trong dự án nhiều module:** nếu các module con không kế thừa cùng parent/BOM hoặc một số module tự ghi đè phiên bản, mỗi module có thể chạy với classpath khác nhau. Kiểm tra `effective-pom` và dependency tree tại **đúng module** gặp lỗi, không chỉ root.

## 6. Ví dụ Gradle: dự án Java thuần với JUnit BOM

Với dự án không dùng Spring Boot, ta có thể tự quản lý một bộ phiên bản. Ví dụ `build.gradle.kts` (Gradle Kotlin DSL) sau dùng **Java 17, JUnit 6.1.3 và Mockito 5.25.0**, đều là phiên bản đã được phát hành:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:6.1.3"))

    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")

    testImplementation("org.mockito:mockito-core:5.25.0")
    testImplementation("org.mockito:mockito-junit-jupiter:5.25.0")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Trong ví dụ:

- `platform("org.junit:junit-bom:6.1.3")` đồng bộ phiên bản các artifact JUnit; không phải lặp `:6.1.3` trên `junit-jupiter` và `junit-platform-launcher`.
- `mockito-core` cung cấp API mock/stub/verify; `mockito-junit-jupiter` cung cấp `MockitoExtension` cho JUnit Jupiter.
- Hai dependency Mockito được khai báo **cùng phiên bản**, tránh một artifact mới sử dụng API mà artifact còn lại không có.
- `testRuntimeOnly("org.junit.platform:junit-platform-launcher")` cung cấp launcher khi chạy test bằng Gradle theo cấu hình này.
- `useJUnitPlatform()` chỉ định Gradle chạy test trên JUnit Platform.
- Toolchain Java 17 định hướng JDK dùng khi biên dịch/chạy test Java; vẫn phải đảm bảo Gradle phiên bản đang dùng tương thích môi trường.

Nếu dùng **Java 11**, cần chuyển về **JUnit 5** và BOM phù hợp, trong khi Mockito 5 vẫn có thể dùng. Nếu ứng dụng dùng Spring Boot, **không áp dụng đồng thời** JUnit BOM tùy ý này lên một Boot BOM mà chưa đánh giá sự tương thích.

Trong Maven Java thuần, ý tưởng tương đương là import `org.junit:junit-bom` trong `dependencyManagement`, khai báo test dependencies không lặp phiên bản JUnit, chọn một phiên bản Mockito thống nhất và sử dụng Maven Surefire tương thích. Đối với JUnit 6, tài liệu JUnit yêu cầu Maven Surefire/Failsafe ít nhất 3.0.0. Xem [JUnit build support](https://docs.junit.org/6.1.1/running-tests/build-support) và [Gradle test support](https://docs.gradle.org/current/userguide/java_testing.html).

## 7. Ví dụ unit test Mockito và JUnit không cần Spring context

Để hiểu ranh giới phiên bản, hãy bắt đầu từ test thuần Java. Với cấu hình test dependency ở trên, Mockito có thể được tích hợp với JUnit Jupiter qua `@ExtendWith(MockitoExtension.class)`.

Giả sử dịch vụ tính phí giữ chỗ dùng một cổng thanh toán:

~~~java
package example.booking;

interface PaymentGateway {
    boolean charge(String bookingId, long amountCents);
}

final class BookingService {
    private final PaymentGateway gateway;

    BookingService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    String confirm(String bookingId, long amountCents) {
        return gateway.charge(bookingId, amountCents)
            ? "CONFIRMED"
            : "DECLINED";
    }
}
~~~

Test JUnit Jupiter với Mockito:

~~~java
package example.booking;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class BookingServiceTest {
    @Mock
    PaymentGateway gateway;

    @Test
    void confirmsWhenGatewayApproves() {
        when(gateway.charge("B-1", 5_000L)).thenReturn(true);
        var service = new BookingService(gateway);

        String status = service.confirm("B-1", 5_000L);

        assertEquals("CONFIRMED", status);
        verify(gateway).charge("B-1", 5_000L);
    }
}
~~~

Test này chỉ cần JUnit Jupiter và Mockito, **không cần** `@SpringBootTest`. Với mục tiêu unit test cô lập phụ thuộc, tạo trực tiếp đối tượng đang kiểm thử qua constructor thường nhanh và dễ kiểm soát hơn khởi động cả `ApplicationContext`.

Trong ví dụ, `when(...).thenReturn(true)` làm stub phản hồi, `assertEquals` kiểm tra kết quả và `verify` xác minh lệnh thu tiền. Chỉ giữ phép verify nếu tương tác thu tiền là một điều kiện quan trọng của hợp đồng, chẳng hạn phải gửi một yêu cầu đúng số tiền. Không verify từng getter hoặc helper nội bộ chỉ vì test đang dùng Mockito.

### Khi ứng dụng có Spring: khác biệt nằm ở phạm vi test

Có hai loại test cần tách bạch:

| Mục tiêu test | Cách dựng đối tượng | Cơ chế mock |
| --- | --- | --- |
| Logic của `BookingService` | `new BookingService(mockGateway)` | `@Mock` + `MockitoExtension` hoặc `Mockito.mock` |
| Wiring/configuration/integration trong Spring context | `@SpringBootTest` hoặc Spring Test context phù hợp | `@MockitoBean` để thay bean trong context khi cần |

Ví dụ minh họa test Spring, **giả sử** `BookingService` đã được đăng ký làm Spring bean trong ứng dụng và `PaymentGateway` là một phụ thuộc bean của dịch vụ:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@SpringBootTest
class BookingServiceSpringTest {
    @Autowired
    BookingService bookingService;

    @MockitoBean
    PaymentGateway gateway;

    @Test
    void confirmsUsingTheSpringWiring() {
        when(gateway.charge("B-2", 5_000L)).thenReturn(true);

        assertEquals(
            "CONFIRMED",
            bookingService.confirm("B-2", 5_000L)
        );
    }
}
~~~

`@MockitoBean` thay hoặc tạo bean tương ứng trong test `ApplicationContext`. Nó khác với `@Mock` thuần Mockito: `@Mock` chỉ tạo mock cho test instance và **không tự động thay bean đã được inject vào các service của Spring**.

Ở **Spring Boot 3.4/3.5**, `@MockBean` của Boot đã được đánh dấu deprecated, dự kiến bỏ ở Boot 4, và hướng thay thế là `@MockitoBean` từ Spring Framework Test (Framework 6.2+). Khi nâng lên Boot 4, kiểm tra lại import và chuyển khỏi `org.springframework.boot.test.mock.mockito.MockBean`. Xem [Spring Framework: @MockitoBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html) và [Spring Boot 3.5 @MockBean API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/mock/mockito/MockBean.html).

Không cần chạy Spring context chỉ để test `when`, `verify` hay `ArgumentCaptor`; chọn Spring context khi chính cấu hình/bean wiring là thứ cần chứng minh.

## 8. Kiểm tra phiên bản thực sự được chọn

Khi build lỗi, đừng bắt đầu bằng sửa code test. Trước tiên ghi nhận **môi trường chạy** và **dependency thực tế**.

### Bước 1 — Kiểm tra JDK và build tool

~~~shell
java -version
javac -version

# Nếu dự án dùng Maven Wrapper:
./mvnw -version

# Nếu dự án dùng Gradle Wrapper:
./gradlew --version
~~~

Trên Windows PowerShell có thể sử dụng `.\mvnw.cmd` và `.\gradlew.bat` tương ứng. Các lệnh trên là công cụ chẩn đoán để chạy tại dự án, không phải các lệnh cần thực hiện khi đọc bài học.

Cần so sánh phiên bản Java mà `mvnw -version` hoặc `gradlew --version` công bố với `java -version`, toolchain và JDK của IDE/CI. Trong CI, kiểm tra bước cài JDK và log trước khi chạy test, vì biến môi trường hoặc build tool có thể chỉ tới một JDK khác.

### Bước 2 — Đọc Maven dependency tree

~~~shell
./mvnw dependency:tree "-Dincludes=org.junit:*,org.junit.jupiter:*,org.junit.platform:*,org.mockito:*,org.springframework:*"
~~~

Tại Windows, thay `./mvnw` bằng `.\mvnw.cmd` nếu dùng PowerShell. Lệnh lọc theo các group liên quan; khi không thấy dependency nghi vấn, bỏ filter để xem toàn cây.

Điểm cần kiểm tra: có nhiều phiên bản Mockito hoặc JUnit bị kéo qua các starter/plugin khác nhau không; artifact nào được chọn; dependency nào bị loại qua conflict resolution; và một module con có kế thừa BOM hay không.

Đối với dự án Maven nhiều module, chạy lệnh trong đúng module hoặc chỉ định bằng `-pl`. Khi cần hiểu cấu hình hiệu lực thay vì chỉ nội dung `pom.xml`, dùng `./mvnw help:effective-pom` (có thể rất dài) và xác định parent cùng `dependencyManagement`.

### Bước 3 — Đọc Gradle test runtime classpath

~~~shell
./gradlew dependencies --configuration testRuntimeClasspath

./gradlew dependencyInsight --dependency junit-jupiter \
    --configuration testRuntimeClasspath

./gradlew dependencyInsight --dependency mockito-core \
    --configuration testRuntimeClasspath
~~~

Các dấu `\` ở cuối dòng trong ví dụ trên chỉ để trình bày lệnh nhiều dòng theo shell Unix. Trên Windows PowerShell, hãy viết mỗi lệnh thành **một dòng**, ví dụ:

~~~powershell
.\gradlew.bat dependencyInsight --dependency mockito-core --configuration testRuntimeClasspath
~~~

`dependencies` cho biết các thư viện xuất hiện ở runtime; `dependencyInsight` giải thích vì sao một phiên bản được chọn hoặc bị nâng do conflict resolution. Đọc kết quả đúng cấu hình `testRuntimeClasspath`, không chỉ `implementation`.

### Bước 4 — Chạy test có thể tái lập

~~~shell
./mvnw -Dtest=BookingServiceTest test
./gradlew test --tests example.booking.BookingServiceTest
~~~

Trên Windows dùng wrapper phù hợp. Một test chạy được trong IDE nhưng thất bại khi chạy qua Wrapper thường gợi ý khác biệt ở JDK, test launcher, dependency/classpath hoặc IDE runner. Bắt đầu từ việc làm cho lệnh Wrapper chạy ổn định, sau đó đồng bộ cấu hình IDE và CI.

## 9. Nhận diện lỗi tương thích theo triệu chứng

| Triệu chứng | Hướng nghi ngờ đầu tiên | Việc nên làm |
| --- | --- | --- |
| `UnsupportedClassVersionError` | JVM chạy test quá cũ so với bytecode của lớp/thư viện | Xem thông báo class file version; xác nhận JDK runtime và `--release`; chọn thư viện hỗ trợ Java đang dùng |
| `NoSuchMethodError` hoặc `NoClassDefFoundError` trong JUnit/Spring | Binary/classpath không đồng bộ; API có ở compile nhưng thiếu ở runtime | Xem dependency tree/effective BOM; loại override và duplicate phiên bản |
| Maven/Gradle báo **0 test** dù có `@Test` | Thiếu test engine, launcher hoặc cấu hình runner | Kiểm tra `junit-jupiter`, launcher, Surefire hoặc `useJUnitPlatform()` |
| `TestEngine with ID 'junit-jupiter' failed to discover tests` | Platform/Jupiter hoặc dependency chuyển tiếp bất tương thích | Đọc **caused by** bên dưới và so lại JUnit BOM cùng test runtime classpath |
| Mockito báo không tạo được mock/khởi tạo `MockMaker` | Phiên bản Mockito/Byte Buddy/JDK hoặc chính sách instrument agent không phù hợp | Kiểm tra dependency thực tế, hỗ trợ JDK của Mockito và hướng dẫn javaagent của phiên bản đang dùng |
| `@Mock` không có tác dụng với bean trong context | Mock của test instance khác bean Spring inject vào service | Dùng `@MockitoBean` trong context test, hoặc bỏ context và dựng service trực tiếp |
| `ClassNotFoundException` với `@MockBean` sau nâng Boot | API Boot test cũ đã bị loại bỏ/thay thế | Dùng `org.springframework.test.context.bean.override.mockito.MockitoBean` và cập nhật import |
| Chạy IDE pass, CI fail | JDK/toolchain/Wrapper/profiles/runner khác nhau | In version, kiểm tra dependency tree và chạy đúng lệnh Wrapper ở cả hai môi trường |

**Đừng chỉ sửa thông báo lỗi đầu tiên.** Ví dụ, `NoSuchMethodError` thường là hệ quả của classpath không nhất quán; sửa một method call trong test chỉ che triệu chứng. Xác định class nào chứa method, phiên bản nào có mặt lúc compile và lúc chạy, rồi sửa chính sách dependency.

### Lưu ý về mock maker và Java mới

Mockito 5 sử dụng inline mock maker theo mặc định. Với một số JDK hiện đại, cơ chế gắn agent động có thể tạo cảnh báo; chính sách JVM có thể giới hạn self-attachment trong tương lai. Khi gặp cảnh báo hoặc lỗi instrument, hãy:

1. Xem hướng dẫn **chính thức của đúng phiên bản Mockito** về cấu hình Mockito như Java agent khi chạy test.
2. Xác định phiên bản Mockito/Byte Buddy thực tế trên test classpath.
3. Kiểm tra JVM và các tham số khởi động trong Maven Surefire/Gradle/IDE.
4. Tránh tắt cảnh báo hoặc thêm cờ JVM ngẫu nhiên như một cách sửa lâu dài trước khi hiểu nguyên nhân.

Mock maker liên quan đến runtime test; không thể khắc phục lỗi Java class file quá mới chỉ bằng thay `when` hay `verify`.

## 10. Nâng cấp có kiểm soát thay vì nâng tất cả cùng lúc

Một lộ trình nâng cấp hợp lý cho dự án có Mockito/JUnit/Spring gồm các bước:

1. **Chốt trạng thái xuất phát:** lưu phiên bản JDK, Wrapper, Spring Boot parent/plugin, dependency tree và kết quả test.
2. **Xác định mục tiêu:** ví dụ cần chạy trên Java 21, nâng Boot 3 lên 4, hoặc chuyển JUnit 5 sang 6. Đừng coi cả ba là một thay đổi duy nhất.
3. **Đọc yêu cầu Java và build tool của nhánh mục tiêu.** Nếu đang ở Java 11 mà muốn Boot 4, nâng JDK trước là điều kiện bắt buộc.
4. **Nâng nguồn quản lý phiên bản:** trong dự án Boot, thay parent/Boot plugin và dùng bộ dependency do BOM mới quản lý. Hạn chế pin JUnit/Mockito riêng.
5. **Đánh giá API thay đổi:** từ JUnit 5 lên 6 cần kiểm tra runner/extension; từ Boot 3 sang 4 cần kiểm tra Spring bean override, starter và thư viện mở rộng tương thích.
6. **Chạy unit test thuần trước:** kiểm tra Mockito stubbing, matcher, `ArgumentCaptor`, `verify`, sau đó chạy Spring context/integration tests.
7. **So sánh dependency tree và CI:** xác nhận không có bản cũ xuất hiện do một module con hoặc thư viện chuyển tiếp.
8. **Ghi lại kết quả:** xác định tổ hợp mới, lý do nâng và đường quay lại nếu có lỗi ngoài phạm vi dự kiến.

Ví dụ nâng cấp:

| Trước | Đích | Kiểm tra cần thực hiện |
| --- | --- | --- |
| Java 8 + JUnit 5 + Mockito 4 | Java 11 + JUnit 5 + Mockito 5 | Xác nhận JDK CI/IDE; kiểm tra mock maker và dependency chuyển tiếp |
| Java 11 + JUnit 5 + Mockito 5 | Java 17 + JUnit 6 + Mockito 5 | JUnit BOM, launcher, Maven Surefire/Gradle, kiểm thử extensions |
| Spring Boot 3.5 + Java 17 | Spring Boot 4.2 + Java 17/21 | BOM, Spring Framework 7.1, thư viện ngoài, `@MockitoBean`, toolchain và plugin build |

**Một lưu ý:** "Java 17/21" trong hàng Boot cuối là hai ví dụ lựa chọn môi trường chạy, không phải tuyên bố mọi JDK trên đời đều được hỗ trợ bởi mọi bản Boot. Hãy đối chiếu giới hạn trên, đặc biệt khi dùng JDK rất mới.

## 11. Trường hợp khó: nhiều module, Spring Cloud và test dependency bị ghi đè

Trong dự án nhiều module hoặc dùng thêm Spring Cloud, Spring Security, Data hoặc các starter bên ngoài, nguồn dependency có thể đến từ nhiều BOM. Khi đó cần xác định **ai quản lý artifact nào** và thứ tự áp dụng dependency management, thay vì chỉ nhìn thấy cùng một chữ "Spring".

Một số nguyên tắc:

- **Thống nhất Java toolchain và Wrapper** tại root; trong dự án nhiều module, tránh mỗi module tự chạy bằng JDK khác mà không có lý do.
- **Giữ đúng release train** của các dự án Spring bổ sung theo tài liệu tương thích với nhánh Boot đã chọn. Không ép Spring Cloud hoặc starter bên ngoài lên một dòng bất kỳ.
- **Không giữ override JUnit/Mockito từ một lần sửa lỗi cũ** nếu Boot BOM mới đã quản lý chúng đúng; kiểm tra và xóa override khi không còn cần thiết.
- **Tách test dependency khỏi production dependency** bằng scope `test`/`testImplementation` để không đóng gói Mockito và JUnit vào ứng dụng.
- **Không dựa vào transitive dependency tình cờ** khi test trực tiếp import một API cần khai báo rõ trong build; ví dụ dùng `MockitoExtension` thì kiểm tra module `mockito-junit-jupiter` có mặt.

Trong Maven, cần xem parent, `dependencyManagement` và dependencies của module đang chạy. Trong Gradle, dùng `dependencyInsight` để biết một constraint hoặc platform nào quyết định version.

## 12. Thực hành: tự chọn ma trận tương thích

**Bài tập A — dự án Java 8.** Một đội dùng JDK 8, JUnit 5 và Mockito 4. Có người đề nghị nâng riêng Mockito lên 5 để dùng API mới. Hãy giải thích vì sao proposal này không tương thích ngay, và đưa ra hai hướng giải quyết có điều kiện.

**Bài tập B — JUnit bị trộn.** Một dự án Gradle Java 17 khai báo `junit-jupiter-api:6.x` nhưng trong runtime có một Jupiter engine cũ khác dòng. Test báo lỗi khi khám phá. Hãy nêu ba bước kiểm tra và cách dùng BOM để đồng bộ các module.

**Bài tập C — Spring Boot bị ghi đè.** Dự án Boot 4.2 khai báo `spring-boot-starter-test`, nhưng một module con còn pin `junit-platform-launcher` từ JUnit 5. Hãy tìm dấu hiệu trong dependency tree và giải thích cách sửa từ nguồn quản lý phiên bản.

**Bài tập D — test thuần và test Spring.** Dịch vụ `BookingService` chỉ cần mock `PaymentGateway` để kiểm tra tổng tiền. Khi nào nên dùng `@Mock` với `MockitoExtension` và khi nào thực sự cần `@MockitoBean` cùng `@SpringBootTest`?

**Bài tập E — CI khác IDE.** IDE dùng Java 21, CI dùng Java 11, project vừa nâng lên JUnit 6. Hãy xác định mâu thuẫn, chỉ ra lệnh kiểm tra JDK và giải thích tại sao đổi assertion không sửa được lỗi.

**Đáp án định hướng:** A: Mockito 5 cần Java 11; giữ Mockito 4 hoặc nâng Java phù hợp. B: kiểm tra JDK, launcher/engine, runtime classpath và BOM. C: bỏ override cũ và để Boot BOM chọn lại. D: unit test thuần không cần Spring context; chỉ dùng `@MockitoBean` để thay bean trong Spring test. E: JUnit 6 yêu cầu Java 17 nên CI phải nâng JDK hoặc dự án phải giữ dòng JUnit tương thích.

## 13. Checklist trước khi chốt môi trường

- [ ] Ghi rõ phiên bản JDK chạy test ở IDE, local build và CI.
- [ ] Java `release`/toolchain phù hợp với JDK và thư viện đã chọn.
- [ ] Wrapper Maven/Gradle và plugin test tương thích với JDK/JUnit.
- [ ] Dùng đúng một nguồn quản lý phiên bản JUnit: Spring Boot BOM hoặc JUnit BOM phù hợp.
- [ ] Mockito core và Mockito Jupiter integration không bị lệch phiên bản.
- [ ] `junit-jupiter` và launcher/engine có trên đúng test runtime classpath.
- [ ] `spring-boot-starter-test` dùng scope test; không pin JUnit/Mockito thủ công thiếu lý do.
- [ ] Dùng đúng `@Mock` cho unit test và `@MockitoBean` khi thật sự cần thay bean trong Spring context.
- [ ] Dependency tree đã được kiểm tra ở module phát sinh lỗi.
- [ ] Một lệnh test qua Wrapper chạy ổn định ở cả local và CI.
- [ ] Đã ghi nhận nguồn tài liệu phiên bản và quyết định nâng cấp.

## 14. Tài liệu chính thức để đối chiếu khi phiên bản thay đổi

- [Mockito README và yêu cầu Java](https://github.com/mockito/mockito/blob/main/README.md)
- [Mockito release notes](https://github.com/mockito/mockito/releases)
- [JUnit 5 User Guide](https://docs.junit.org/5.13.2/user-guide/index.html)
- [JUnit 6 User Guide: Build Support](https://docs.junit.org/6.1.1/running-tests/build-support)
- [Spring Boot 3.5 System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html)
- [Spring Boot 4 System Requirements](https://docs.spring.io/spring-boot/system-requirements.html)
- [Spring Boot 4 Managed Dependency Coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)
- [Spring Framework: `@MockitoBean` và `@MockitoSpyBean`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html)
- [Gradle: Testing in Java & JVM projects](https://docs.gradle.org/current/userguide/java_testing.html)

---

**Ghi nhớ:** Quản lý phiên bản tốt bắt đầu bằng cách xác định JDK và nguồn quản lý dependency. Với Spring Boot, ưu tiên bộ phiên bản được Boot BOM quản lý; với Java thuần, dùng JUnit BOM và một phiên bản Mockito nhất quán. Khi gặp lỗi, kiểm tra dependency tree và JVM chạy test trước khi sửa code, để các bài unit test dùng stubbing, matcher, `verify` và `ArgumentCaptor` tiếp tục đáng tin cậy sau mỗi lần nâng cấp.
