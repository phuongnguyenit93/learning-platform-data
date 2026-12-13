# Cấu hình agent theo JDK và phiên bản Mockito đang sử dụng

> **Chương:** Công cụ và môi trường. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài học tập trung vào cách cấu hình **Java agent** cho Mockito theo JDK chạy unit test và phiên bản Mockito, nhằm thực hành test double, stubbing, argument matcher, `verify` và `ArgumentCaptor` ổn định. Cấu hình công cụ là tiền đề; mục tiêu cuối cùng vẫn là kiểm tra hành vi của mã Java mà không khiến test dễ vỡ khi refactor.

## 1. Vì sao Mockito có lúc cần Java agent?

Mockito tạo test double thông qua một cơ chế gọi là **mock maker**. Hai cơ chế cần phân biệt:

- **Subclass mock maker:** Tạo lớp con và ghi đè phương thức. Thích hợp với nhiều interface hoặc lớp thông thường, nhưng không thể ghi đè phương thức `final` và không cung cấp static mocking.
- **Inline mock maker:** Dùng công cụ **Byte Buddy** cùng khả năng **JVM Instrumentation** để thay đổi định nghĩa lớp, hỗ trợ nhiều tình huống như mock lớp/phương thức `final` và các API static mocking được Mockito hỗ trợ. Cơ chế này cần quyền instrument class.

**Java agent** là một JAR được JVM nạp với tùy chọn khởi động `-javaagent:/path/to/agent.jar`. Agent có thể nhận `Instrumentation` ngay khi JVM bắt đầu. Nếu instrumentation chưa sẵn có, inline mock maker có thể dựa vào cơ chế **dynamic attach** (gắn agent khi JVM đã chạy).

Trên **JDK 21 trở lên**, cơ chế nạp agent động có thể tạo cảnh báo theo JEP 451; một số môi trường hoặc chính sách bảo mật cũng hạn chế dynamic attach. Vì vậy, với phiên bản Mockito hỗ trợ startup agent, **cấu hình `-javaagent` tại JVM chạy test** giúp việc cấp instrumentation chủ động, rõ ràng và không phụ thuộc vào việc tự gắn agent lúc runtime.

```text
                  JUnit Jupiter test
                         |
                         v
                   Mockito mock
                    /          \
           subclass mock maker   inline mock maker
                |                    |
          lớp con thông thường    Byte Buddy + Instrumentation
                                     |
                            +--------+---------+
                            |                  |
                       -javaagent khi      dynamic attach
                       khởi động JVM       (có thể bị cảnh báo/chặn)
```

Ba thành phần **không đồng nghĩa**:

1. `org.mockito:mockito-core` chứa API và engine Mockito. Ở các bản **Mockito 5 có hỗ trợ làm startup agent**, chính JAR `mockito-core` có thể được khai báo qua `-javaagent`.
2. `org.mockito:mockito-junit-jupiter` cung cấp `MockitoExtension` để hỗ trợ `@Mock` và vòng đời JUnit Jupiter. Extension này **không tự thay thế** cấu hình agent khởi động JVM.
3. `org.junit.jupiter:junit-jupiter` cho phép khai báo và chạy kiểm thử với JUnit Platform; JUnit không quyết định mock maker của Mockito.

Ví dụ, `when(mock.foo()).thenReturn(x)` là thao tác **stubbing**; `verify(mock).foo()` kiểm tra tương tác; `-javaagent` chỉ liên quan môi trường chạy **một số cơ chế mock**. Cài agent đúng không làm một assertion sai trở thành đúng.

## 2. Trước khi cấu hình: xác định JDK và phiên bản đang thực sự dùng

Có ít nhất ba khái niệm về Java cần tách bạch: **JDK dùng biên dịch**, **JDK khởi động build tool**, và **JDK chạy tiến trình test**. Chúng có thể khác nhau do Maven Toolchains, Gradle toolchains, IDE hoặc CI.

| Cần kiểm tra | Cách kiểm tra | Lý do |
| --- | --- | --- |
| Java trên terminal | `java -version` | Cho biết Java mặc định của shell, chưa chứng minh JVM test dùng Java này. |
| Java của Maven | `mvn -version` hoặc wrapper `mvnw` | Surefire/Failsafe có thể fork tiến trình riêng, đặc biệt khi dùng toolchain. |
| Java của Gradle | `./gradlew --version` và `javaToolchains`/cấu hình task `Test` | Gradle daemon và JVM test có thể khác phiên bản. |
| Mockito runtime | Dependency tree và phiên bản `mockito-core` thực được resolve | Xác định mock maker, API và JAR tương ứng để khai báo agent. |
| Byte Buddy | Xem phiên bản `byte-buddy` và `byte-buddy-agent` trên test runtime classpath | Byte Buddy không tương thích class-file của JDK có thể khiến instrumentation lỗi. |
| Kiểu test | Mock interface, lớp `final`, static, spy hay constructor | Không phải mọi kiểu mock đều cần inline mock maker. |
| Môi trường test | Runner trong IDE, Maven/Gradle, CI/container | Mỗi runner có nơi truyền JVM args khác nhau. |

Các lệnh đọc môi trường và dependency điển hình:

```text
java -version
mvn -version
mvn dependency:tree -Dincludes=org.mockito,net.bytebuddy

./gradlew --version
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency mockito-core --configuration testRuntimeClasspath
```

Trên Windows, dùng `.\mvnw.cmd` hoặc `.\gradlew.bat` nếu dự án có wrapper. Cần xem dependency **được giải quyết ở runtime test**, bởi một thư viện chuyển tiếp có thể làm phiên bản Mockito hoặc Byte Buddy khác dự kiến.

### 2.1. Quy tắc tương thích theo phiên bản

| Tình huống | Đặc điểm | Cách xử lý |
| --- | --- | --- |
| **Mockito 4.x mặc định** | Thường dùng subclass mock maker; khả năng final/static cần cơ chế inline được bật có chủ đích | Nếu chỉ mock interface/lớp không `final`, đừng tự thêm agent theo thói quen. Nếu cần inline, dùng thiết lập `mockito-inline`/extension tương thích chính bản Mockito 4. |
| **Mockito 5.x** | Inline mock maker là cơ chế mặc định; Mockito 5 yêu cầu Java 11 trở lên | Chọn bản Mockito và Byte Buddy hỗ trợ JDK thực chạy test; dùng startup agent nếu môi trường yêu cầu hoặc cần tránh dynamic attach. |
| **Mockito 5 + JDK 21+** | Dynamic agent loading có thể phát cảnh báo; môi trường hạn chế attach có thể từ chối | Ưu tiên startup agent nếu bản Mockito hỗ trợ; kiểm tra cấu hình ở đúng runner JVM test. |
| **JDK mới hơn khả năng Byte Buddy** | Có thể xuất hiện lỗi unsupported class-file version dù đã khai báo agent | Nâng dependency tương thích. Cờ agent không thay được khả năng hiểu bytecode. |
| **Runtime đặc biệt** như Android/native image | Không mặc nhiên có đủ hỗ trợ instrumentation của JVM HotSpot | Kiểm tra công cụ mock theo nền tảng; cân nhắc test double viết tay hoặc mock maker phù hợp. |

**Không có một cặp phiên bản Mockito/JDK “đúng cho mọi dự án”.** Các phiên bản trong ví dụ cấu hình phía dưới được chọn làm mẫu minh họa, không có nghĩa là bản mới nhất. Khi nâng JDK, xác nhận support matrix từ tài liệu của phiên bản Mockito, Byte Buddy và runner đang sử dụng.

### 2.2. Warning của JDK 21 nói gì?

Có thể gặp thông báo gần như:

```text
WARNING: A Java agent has been loaded dynamically ...
WARNING: Dynamic loading of agents will be disallowed by default
         in a future release
```

Warning này **không có nghĩa test đã thất bại**; nó cho biết một agent được gắn động. Agent có thể thuộc Mockito hoặc một công cụ khác. Xác định JAR nào được nhắc tới, JDK nào đang chạy test và liệu tham số startup `-javaagent` đã được cấp cho đúng tiến trình hay chưa.

Không coi `-XX:+EnableDynamicAgentLoading` hoặc `-Djdk.attach.allowAttachSelf=true` là giải pháp mặc định. Đây là các lựa chọn liên quan đến dynamic attach, phụ thuộc phiên bản/cơ chế JVM, không tương đương với agent chủ động khi khởi động. Việc tắt cảnh báo cũng không khắc phục thiếu tương thích giữa JDK và Byte Buddy.

## 3. Chọn đường dẫn agent: dùng đúng JAR và đúng phiên bản Mockito

Với **Mockito 5 hỗ trợ dùng `mockito-core` như Java agent**, dạng JVM argument cần truyền là:

```text
-javaagent:/absolute/path/to/mockito-core-<version>.jar
```

Dấu `<version>` ở trên là chỗ mô tả, **không được copy nguyên**. Các build tool cần giải quyết JAR thành đường dẫn thật trên máy hoặc CI. Nếu test runtime dùng Mockito phiên bản **X**, hãy cấp agent từ đúng **X**, tránh cố dùng một JAR Mockito khác phiên bản.

Không trỏ đại tới `mockito-junit-jupiter` (JUnit extension) hoặc bất kỳ JAR nào có chữ “agent” trong tên. JVM yêu cầu file JAR hợp lệ với mục manifest tương ứng, chẳng hạn `Premain-Class`. Với bản Mockito cũ không hỗ trợ cách khai báo bên dưới, phải tham khảo cơ chế đúng của phiên bản đó; thêm cờ `-javaagent` cho một JAR không có entrypoint sẽ khiến JVM dừng trước khi chạy test.

**Chỉ cần agent trên tiến trình chạy test**, không cài vào tiến trình production khi không có nhu cầu riêng. Trong build nhiều module, cần xác nhận module chứa `Test` task/Surefire được cấu hình thực sự, thay vì chỉ thêm agent ở project gốc rồi mặc nhiên cho rằng mọi module đã nhận.

## 4. Cấu hình Gradle Kotlin DSL với Mockito 5

Ví dụ này dùng **Gradle Kotlin DSL**, JUnit Jupiter và Mockito 5, với các phiên bản **minh họa**. Bản Mockito `5.18.0` ở đây chỉ là ví dụ được ghim phiên bản để hai đường phụ thuộc thống nhất; khi áp dụng cần chọn version đã được dự án xác minh tương thích JDK thực tế.

Tại `build.gradle.kts` của module chứa test:

```kotlin
import org.gradle.api.tasks.Classpath
import org.gradle.api.tasks.testing.Test
import org.gradle.process.CommandLineArgumentProvider

val mockitoVersion = "5.18.0" // Ví dụ; đổi đồng bộ theo dự án.
val mockitoAgent by configurations.creating

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testImplementation("org.mockito:mockito-junit-jupiter:${mockitoVersion}")

    // Cần duy nhất JAR mockito-core để JVM dùng làm agent.
    mockitoAgent("org.mockito:mockito-core:${mockitoVersion}") {
        isTransitive = false
    }
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    jvmArgumentProviders.add(object : CommandLineArgumentProvider {
        @get:Classpath
        val agentClasspath = mockitoAgent

        override fun asArguments(): Iterable<String> =
            listOf("-javaagent:${agentClasspath.singleFile.absolutePath}")
    })
}
```

Giải thích từng phần:

1. `testImplementation` cung cấp JUnit, Mockito API và `MockitoExtension` trên classpath của test.
2. `mockitoAgent` là configuration riêng để Gradle giải quyết đúng JAR `mockito-core`. `isTransitive = false` giữ configuration chỉ có một file, phù hợp với `singleFile`.
3. `jvmArgumentProviders` truyền **một JVM argument nguyên vẹn** vào mỗi task `Test`; cách này phù hợp cả trường hợp đường dẫn file có khoảng trắng.
4. `@Classpath` khai báo file agent là input để Gradle theo dõi đúng thay đổi/caching.
5. `tasks.withType<Test>().configureEach` áp dụng cho các task `Test` trong module được cấu hình. Nếu có subproject khác, cần áp dụng ở đúng subproject hoặc cấu hình chung có chủ đích.

Nếu đã dùng **version catalog**, hãy bảo đảm `mockito-junit-jupiter` và `mockito-core` agent được điều khiển bằng cùng phiên bản (hoặc version constraint có kết quả tương thích), thay cho việc tạo số phiên bản mới rời rạc.

Chạy thử:

```text
Linux/macOS: ./gradlew test
Windows:     .\gradlew.bat test
```

**IDE là một runner khác:** Nếu IDE được đặt để chạy test qua Gradle, thông thường JVM args của task được áp dụng. Nếu IDE chạy bằng runner JUnit riêng, phần `jvmArgumentProviders` của Gradle có thể không được dùng; cần cấu hình VM options của run configuration tương ứng hoặc chuyển sang Gradle runner.

## 5. Cấu hình Maven Surefire với Mockito agent

Với Maven, cách rõ ràng là **copy đúng JAR Mockito từ dependency đã chọn** sang thư mục build, rồi chỉ đường dẫn đó cho JVM test của Surefire. Cách này không phụ thuộc đường dẫn `~/.m2/repository` khác nhau giữa laptop và CI.

Trong `pom.xml`, thêm/cập nhật các mục tương ứng dưới đây; đừng tạo trùng `<properties>`, `<dependencies>` hoặc `<build>` nếu POM đã có, mà hãy hợp nhất vào đúng vị trí. Các phiên bản chỉ mang tính minh họa:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <mockito.version>5.18.0</mockito.version>
    <junit.version>5.11.4</junit.version>

    <!-- Để @{argLine} có thể mở rộng cả khi chưa có JaCoCo. -->
    <argLine></argLine>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-junit-jupiter</artifactId>
        <version>${mockito.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-dependency-plugin</artifactId>
            <version>3.6.1</version>
            <executions>
                <execution>
                    <id>copy-mockito-agent</id>
                    <phase>generate-test-resources</phase>
                    <goals><goal>copy</goal></goals>
                    <configuration>
                        <artifactItems>
                            <artifactItem>
                                <groupId>org.mockito</groupId>
                                <artifactId>mockito-core</artifactId>
                                <version>${mockito.version}</version>
                                <outputDirectory>${project.build.directory}/mockito-agent</outputDirectory>
                                <destFileName>mockito-core.jar</destFileName>
                            </artifactItem>
                        </artifactItems>
                    </configuration>
                </execution>
            </executions>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.2</version>
            <configuration>
                <argLine>@{argLine} "-javaagent:${project.build.directory}/mockito-agent/mockito-core.jar"</argLine>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Đoạn cấu hình có bốn ý quan trọng:

- Execution `maven-dependency-plugin` chạy ở pha `generate-test-resources`, **trước** Surefire; file agent tồn tại khi JVM test bắt đầu.
- `"-javaagent:.../mockito-core.jar"` được đặt trong dấu nháy kép để xử lý đường dẫn có khoảng trắng. Không đặt agent trong một thư mục cố định riêng của từng lập trình viên.
- `@{argLine}` là cú pháp **late property evaluation** của Surefire. Nó giúp ghép agent do JaCoCo chuẩn bị (nếu dùng) với Mockito agent. Khai báo `<argLine></argLine>` rỗng để tránh placeholder không được giải quyết nếu chưa có plugin nào tạo thuộc tính.
- Đối với các module có `maven-failsafe-plugin` chạy integration test và vẫn cần inline mocks, phải đưa agent vào **JVM của Failsafe** nữa; cấu hình Surefire không tự áp dụng cho mọi runner.

Chạy thử:

```text
Linux/macOS: ./mvnw test
Windows:     .\mvnw.cmd test
Không có wrapper: mvn test
```

Nếu project quản lý plugin ở `pluginManagement` của parent POM, hãy kiểm tra execution/configuration đã được kế thừa hoặc kích hoạt trong module thực sự chạy test.

## 6. Khi có JaCoCo hoặc nhiều Java agent

**Mockito agent** cấp instrumentation cần cho inline mock maker; **JaCoCo agent** thu thập coverage. Hai agent phục vụ mục tiêu khác nhau, và JVM có thể nhận nhiều tham số `-javaagent:...` nếu các phiên bản tương thích.

Vấn đề phổ biến là **ghi đè các JVM arguments đang có** khi bổ sung một agent mới.

| Công cụ | Tình huống dễ lỗi | Cách cấu hình an toàn |
| --- | --- | --- |
| Maven Surefire | Viết `<argLine>-javaagent:mockito...</argLine>` mới làm mất giá trị JaCoCo đã đặt trong `argLine` | Dùng `@{argLine}` của Surefire khi phù hợp và giữ các JVM options khác của project. |
| Maven Failsafe | Đã cấu hình Surefire nhưng integration test chạy JVM riêng | Cấu hình agent cho Failsafe nếu bài integration test thực sự dùng Mockito inline. |
| Gradle | Thay nguyên danh sách `jvmArgs` hoặc cấu hình một task trong khi test chạy task khác | Dùng `jvmArgumentProviders` và xác nhận các task `Test` được cấu hình. |
| IDE | Test chạy bằng runner của IDE, không nhận args từ Maven/Gradle | Chọn runner của build tool hoặc cấu hình VM options trên run configuration. |
| CI | Build tool tải dependency khác do cache/lockfile, hoặc Java toolchain khác | Dùng wrapper, khóa phiên bản rõ ràng, kiểm tra dependency tree và runtime test JVM. |

Nếu dùng plugin JaCoCo `prepare-agent` với Maven, plugin thường ghi các thông số của JaCoCo vào thuộc tính `argLine` trước khi Surefire chạy. Ví dụ `@{argLine} "-javaagent:..."` giữ thông số đó nhờ cơ chế đánh giá muộn. Nếu dự án cấu hình **property riêng** cho JaCoCo, phải sử dụng tên property tương ứng; đừng giả định mọi project đều dùng một tên cố định.

Đừng cài Mockito agent vào lệnh khởi động ứng dụng production chỉ vì đang cần chạy unit test. Hãy giữ dependency và agent ở phạm vi test.

## 7. Smoke test để kiểm tra mock maker

Một smoke test ngắn có thể trả lời câu hỏi: **runtime test hiện tại có mock được lớp final hay không?**

Tệp `src/test/java/training/mockagent/MockitoInlineSmokeTest.java`:

```java
package training.mockagent;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

final class FinalCurrencySource {
    String currency() {
        return "VND";
    }
}

class MockitoInlineSmokeTest {
    @Test
    void mockDuocLopFinal() {
        FinalCurrencySource source = mock(FinalCurrencySource.class);
        when(source.currency()).thenReturn("USD");

        assertEquals("USD", source.currency());
    }
}
```

Điều kiện: project có JUnit Jupiter và Mockito tương thích. Test đơn giản này **không cần `MockitoExtension`** vì tự gọi `mock(...)`; extension hữu ích khi dùng annotation `@Mock`. Với mock maker subclass, việc mock lớp `final` không được hỗ trợ theo cách này; với Mockito inline hoạt động thì trường hợp đơn giản này có thể pass.

**Giới hạn của smoke test:** test xanh chỉ chứng minh khả năng mock lớp final đang hoạt động. Nó **không chứng minh JVM đã sử dụng startup agent**, vì dynamic attach cũng có thể giúp test xanh. Để biết cơ chế, kiểm tra JVM arguments của tiến trình test, thông báo dynamic attach (nếu có), và đường dẫn agent thật đã được cấp.

### Thêm một test nghiệp vụ để tránh hiểu nhầm mục tiêu

Sau khi xác minh môi trường, cần test một SUT thật, chẳng hạn `CheckoutService` được truyền `PaymentGateway`. Đặt hai kiểu sau trong tệp `src/main/java/training/mockagent/CheckoutService.java`:

```java
package training.mockagent;

interface PaymentGateway {
    int feeInCents(String customerId);
}

final class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    int totalInCents(String customerId, int amountInCents) {
        if (amountInCents < 0) {
            throw new IllegalArgumentException("negative amount");
        }
        return amountInCents + gateway.feeInCents(customerId);
    }
}
```

Ví dụ test JUnit Jupiter + Mockito trong `src/test/java/training/mockagent/CheckoutServiceTest.java`:

```java
package training.mockagent;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class CheckoutServiceTest {
    @Test
    void tinhTongTheoPhiDaStub() {
        PaymentGateway gateway = mock(PaymentGateway.class);
        when(gateway.feeInCents("C-1")).thenReturn(1_500);
        CheckoutService sut = new CheckoutService(gateway);

        int actual = sut.totalInCents("C-1", 10_000);

        assertEquals(11_500, actual);
    }
}
```

Đây là test hành vi: stub cho dependency phản hồi, assertion xác minh tổng tiền. Không cần `verify(gateway).feeInCents("C-1")` nếu yêu cầu chỉ là kết quả tính đúng. Lệnh `verify` hợp lý hơn khi tương tác là contract, ví dụ không gửi email khi validation thất bại hoặc yêu cầu lưu đúng sự kiện.

## 8. Cách chẩn đoán khi test không chạy được

Bắt đầu từ **exception gốc** và xem lỗi xảy ra ở đâu: JVM có khởi động được không, Mockito tạo mock được không, hay test tạo được mock nhưng assertion thất bại?

| Triệu chứng | Khả năng nguyên nhân | Bước xử lý |
| --- | --- | --- |
| `WARNING: A Java agent has been loaded dynamically` | JVM phát hiện agent được nạp động trên JDK mới; có thể là Mockito hoặc công cụ khác | Xem JAR được nêu trong warning. Kiểm tra `-javaagent` trên **JVM test thực tế**. |
| `Could not initialize inline Byte Buddy mock maker` | Runtime không cung cấp instrumentation, dynamic attach bị chặn, mock maker/agent không phù hợp | Kiểm tra JDK, agent khởi động, Mockito/Byte Buddy và stack trace gốc. |
| `Java ... is not supported by the current version of Byte Buddy` | Byte Buddy đang dùng chưa hỗ trợ phiên bản class-file/JDK | Chọn bản Mockito/Byte Buddy được hỗ trợ thay vì chỉ thêm một cờ JVM. |
| `Error opening zip file or JAR manifest missing` | Agent path sai, file không tồn tại/chưa được copy hoặc JAR không hợp lệ | Kiểm tra file thật và cách đặt dấu nháy kép nếu đường dẫn có khoảng trắng. |
| `Failed to find Premain-Class manifest attribute` | Truyền `-javaagent` tới một JAR không có startup agent entrypoint | Kiểm tra artifact/phiên bản. Không tùy tiện dùng `mockito-junit-jupiter` làm agent. |
| Mock interface được nhưng mock `final`/static thất bại | Subclass mock maker, phiên bản Mockito hoặc môi trường không hỗ trợ inline | Kiểm tra mock maker và khả năng instrumentation của runtime. |
| `NoClassDefFoundError` / `NoSuchMethodError` liên quan Byte Buddy | Dependency conflict hoặc trộn phiên bản không tương thích | Xem dependency tree, loại phiên bản cũ bị kéo vào test runtime. |
| `InaccessibleObjectException` | Ràng buộc Java module/reflection khi instrument một lớp | Kiểm tra lớp/module gây lỗi, nâng thư viện phù hợp; chỉ dùng `--add-opens` có mục tiêu khi cần. |
| Test qua Gradle pass, IDE chạy riêng thì fail | Hai runner sử dụng JVM args hoặc JDK khác nhau | Xác nhận runner đang dùng và cấu hình VM options của runner phù hợp. |
| Local pass, CI fail | Runtime JDK, plugin, cache hoặc chính sách attach khác nhau | In JDK của tiến trình test, dependency đã resolve, xem JVM args và agent path. |
| `UnnecessaryStubbingException` | Test thiết lập stub không được dùng | Xóa hoặc chuyển stub đến đúng test; **không cần thay agent**. |
| `Wanted but not invoked` | SUT không gọi collaborator như `verify` kỳ vọng, hoặc test verify sai mock/đối số | Xem lại yêu cầu và luồng xử lý; **không mặc định là lỗi agent**. |

Thứ tự khoanh vùng đề xuất:

1. **Đọc thông báo cuối và nguyên nhân sâu nhất** (`Caused by`). Phân biệt lỗi JVM startup, mock initialization, stubbing/verify và assertion.
2. **Xác định Java runtime test**, không chỉ `JAVA_HOME`. IDE, CI hoặc build tool có thể fork một JVM khác.
3. **In dependency tree** để xem đúng `mockito-core` và `byte-buddy` được sử dụng.
4. **Kiểm tra tham số startup** và đường dẫn tới JAR. JAR phải tồn tại tại thời điểm test JVM khởi động.
5. **Chạy smoke test** ở trên. Nếu pass nhưng test nghiệp vụ fail, tập trung vào hành vi SUT/test hơn là tiếp tục thay cờ JVM.

Một công cụ chẩn đoán bổ sung trên các JDK hỗ trợ là kiểm tra cấu hình startup agent trong log runner hoặc JVM arguments của tiến trình test. Không dựa vào việc *không còn warning* như bằng chứng duy nhất: warning cũng có thể do một agent khác và có thể khác cách hiển thị giữa các môi trường.

## 9. Có thể dùng subclass mock maker để tránh instrumentation không?

Nếu dự án chỉ cần mock interface/lớp thông thường, còn inline instrumentation không khả dụng trong một runtime đặc biệt, có thể **cân nhắc subclass mock maker**. Với cơ chế extension của Mockito, người dùng có thể đặt tệp:

```text
src/test/resources/mockito-extensions/org.mockito.plugins.MockMaker
```

Nội dung chủ động chọn subclass mock maker:

```text
mock-maker-subclass
```

**Đổi mock maker là thay đổi khả năng của Mockito.** Subclass mock maker không hỗ trợ một số trường hợp như mock lớp `final` và static mocking. Đừng sử dụng nó chỉ để giấu cảnh báo nếu test thật sự cần inline.

Với **Mockito 4**, việc bật inline và artifact `mockito-inline` có thể khác **Mockito 5**, nơi inline là mặc định. Khi nâng major version, rà soát lại extension file và dependency cũ để không giữ cấu hình ngoài ý muốn. Với môi trường JVM đặc biệt, luôn xác minh hỗ trợ thực tế trước khi áp dụng một hướng dẫn chỉ dành cho Java HotSpot thông thường.

## 10. Không để khả năng mock mở rộng làm test dễ vỡ

Một Java agent làm được nhiều việc về kỹ thuật, nhưng không quyết định **thứ gì nên mock**. Trong unit test Java, nên phân biệt:

| Khái niệm | Sử dụng có chủ đích |
| --- | --- |
| **Stub** | Cho dependency trả giá trị đã biết để SUT đi vào nhánh cần test. |
| **Fake** | Thay hệ thống thật bằng implementation đơn giản, ví dụ repository trong bộ nhớ. |
| **Mock** | Cấu hình phản hồi và kiểm tra tương tác với một collaborator khi yêu cầu quy định. |
| **Spy** | Bọc đối tượng thật, có thể gọi phương thức thật; cần cân nhắc side effect khi stub. |
| **Argument matcher** | Dùng `any()`, `eq(...)` để mô tả đối số linh hoạt nhưng không quá rộng; trong cùng lời gọi, nếu một đối số dùng matcher thì các đối số còn lại cũng phải là matcher. |
| **Verify** | Kiểm tra hành vi tương tác có ý nghĩa, ví dụ “lưu đúng một biên nhận”. |
| **ArgumentCaptor** | Kiểm tra đối tượng SUT đã tạo và chuyển sang collaborator khi assertion đối số trực tiếp chưa rõ. |

Ví dụ, `verify(store).save(expectedReceipt)` có thể đủ nếu `Receipt` là record có `equals` phù hợp. Không cần dùng `ArgumentCaptor` chỉ vì đã biết cú pháp đó. Tương tự, `verifyNoMoreInteractions(...)` cho mọi mock thường khiến test gắn chặt với cấu trúc lời gọi và dễ gãy khi refactor mà hành vi nghiệp vụ không đổi.

Nếu phải mock constructor, static, spy phương thức nội bộ của SUT và deep stub liên tiếp, hãy đánh giá thiết kế: dependency có đang bị tạo bên trong SUT, truy cập qua global state hoặc phụ thuộc vào chuỗi đối tượng quá sâu không? Constructor injection, factory, adapter và `Clock` thường tạo **ranh giới kiểm thử rõ ràng** hơn. Dẫu vậy, static/constructor mocking vẫn có thể hữu ích để tạo characterization test cho legacy code khó sửa ngay.

**Phân biệt hai bài toán:** Cấu hình `-javaagent` giải quyết vấn đề **instrumentation của JVM**; thiết kế unit test tốt giải quyết vấn đề **hành vi được bảo vệ**.

## 11. Bài tự luyện và tiêu chí hoàn thành

### Bài 1 — JDK 21, Mockito 5, test xanh nhưng có warning

Một project chạy JDK 21 trong CI, dùng Mockito 5 để mock lớp `final`. Test pass nhưng log có cảnh báo dynamic agent loading. Hãy trả lời: warning liên quan tiến trình nào, tại sao test xanh chưa đủ chứng minh startup agent, và cần cấp `-javaagent` vào JVM nào? Mô tả cách xác minh **JAR được dùng**, không chỉ tắt warning.

### Bài 2 — Gradle và IDE khác nhau

Chạy `./gradlew test` pass, nhưng bấm Run test trong IDE thì fail ngay ở `mock(FinalCurrencySource.class)`. Hãy kiểm tra: IDE dùng runner Gradle hay JUnit riêng? JDK nào chạy test trong IDE? VM options nào được cấp? Đề xuất một cách chuẩn hóa mà không phải đổi logic của test.

### Bài 3 — JaCoCo và Mockito agent trong Maven

Một project Maven đã có JaCoCo. Sau khi thay `argLine` bằng riêng `-javaagent:mockito-core.jar`, test vẫn pass nhưng báo cáo coverage trống. Xác định lỗi cấu hình và giải thích vì sao dùng `@{argLine}` kết hợp Mockito agent có thể khắc phục khi JaCoCo dùng thuộc tính `argLine`.

### Bài 4 — Phân loại lỗi

Phân loại các thông báo sau thành **cấu hình môi trường/mock maker**, **test/stubbing**, hay **hành vi SUT**:

1. `Could not initialize inline Byte Buddy mock maker`.
2. `UnnecessaryStubbingException` do stub thừa.
3. `assertEquals(12_000, sut.total())` fail vì thực tế là `11_500`.
4. `Failed to find Premain-Class manifest attribute` khi JVM startup.
5. `Wanted but not invoked` sau khi service đổi luồng xử lý.

### Checklist khi cấu hình xong

- [ ] Biết rõ JDK mà Maven/Gradle/IDE/CI dùng để **chạy test**, không chỉ JDK biên dịch.
- [ ] Xác nhận phiên bản `mockito-core`, Byte Buddy và mock maker tương thích runtime.
- [ ] Nếu dùng startup agent, `-javaagent` trỏ tới JAR Mockito **đúng phiên bản** và đến đúng JVM test.
- [ ] Tình huống có JaCoCo, Failsafe và các agent khác vẫn giữ JVM arguments cần thiết.
- [ ] Smoke test phù hợp pass; cơ chế nạp agent được xác nhận riêng khi cần.
- [ ] Unit test nghiệp vụ tự chạy độc lập, assert kết quả hoặc verify tương tác có lý do.
- [ ] Không coi việc tắt warning là bằng chứng đã xử lý nguyên nhân.

**Ghi nhớ:** Hãy chọn cấu hình agent theo **JDK thực chạy test**, **phiên bản Mockito/Byte Buddy** và **mock maker** đang dùng. Với các phiên bản Mockito 5 có hỗ trợ startup agent, việc truyền `-javaagent` vào JVM test giúp tránh phụ thuộc dynamic attach trên các JDK mới. Khi môi trường hoạt động ổn định, ưu tiên stub và assertion đơn giản; chỉ xác minh tương tác cần thiết để test tiếp tục có giá trị sau refactor.


