# Truyền cấu hình và thuộc tính hệ thống tới đúng JVM kiểm thử

## 1. Mục tiêu và bối cảnh

Một dự án Java/Spring thường có nhiều tiến trình Java trong cùng một lần build. Maven chạy trong một JVM rồi Surefire có thể khởi động JVM riêng để thực thi JUnit. Gradle chạy daemon rồi tạo test worker JVM cho task Test. Vì vậy, một thuộc tính có mặt trong tiến trình build chưa chắc đã có trong JVM thực thi contract test.

Đây là nguyên nhân phổ biến của các lỗi:

- Test đọc System.getProperty nhưng nhận null dù CI đã truyền -D ở lệnh build.
- Spring test dùng nhầm profile hoặc provider URL.
- Pact provider verification không tìm thấy Broker URL hoặc credentials.
- Test chạy local thành công nhưng fail trên CI vì biến môi trường không tới test worker.
- Heap, timezone hoặc JVM option được đặt cho Maven/Gradle daemon thay vì test process.

**Truyền cấu hình tới đúng JVM kiểm thử** nghĩa là xác định tiến trình nào thực thi test, phân biệt Java system properties với OS environment variables và Spring Environment, rồi cấu hình trực tiếp cho test process. Điều này quan trọng với contract testing vì consumer/provider tests cần URL, profile, dữ liệu fixture, thông tin Broker và chế độ xác minh nhất quán.

Bài thuộc chương **CI/CD** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Module thực hành tự động hóa kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interaction đến provider verification, quản lý version, cô lập dữ liệu và kết nối CI/CD. Bài này tập trung vào Maven Surefire/Failsafe, Gradle Test, JVM fork, Spring configuration và cách kiểm chứng thuộc tính đã tới đúng tiến trình.

Sau bài học, bạn có thể:

1. Phân biệt Maven/Gradle JVM với JVM chạy JUnit.
2. Phân biệt system properties, environment variables và Spring Environment properties.
3. Cấu hình Maven Surefire/Failsafe để chuyển thuộc tính tới test JVM.
4. Cấu hình Gradle Test để truyền system properties, JVM arguments và environment variables tới worker.
5. Chọn đúng cơ chế cho Spring profile, provider URL, Pact Broker và JVM options.
6. Kiểm tra trực tiếp trong test process rằng cấu hình đã được nhận.
7. Chẩn đoán lỗi sai scope, fork, profile, CI secret và test chạy song song.

## 2. Xác định đúng các tiến trình Java

~~~text
Terminal / CI runner
       |
       v
Maven JVM hoặc Gradle daemon
       |
       | cấu hình task/plugin
       v
Test worker JVM (Surefire / Gradle Test)
       |
       v
JUnit + Spring TestContext + Pact verifier
~~~

Với Maven Surefire, test thường chạy trong forked JVM theo cấu hình forkCount. Với Gradle, task Test chạy trong một hoặc nhiều worker JVM tách khỏi Gradle daemon. Các tiến trình có system properties, JVM arguments và classpath riêng.

**Một system property thuộc về một JVM cụ thể.** Nếu chạy:

~~~bash
mvn -Dcontract.provider.base-url=http://localhost:8080 test
~~~

Maven nhận thuộc tính ở tiến trình build. Để test JVM chắc chắn nhận cùng giá trị, hãy chuyển nó qua cấu hình Surefire/Failsafe. Tương tự, Gradle property hoặc system property của daemon không nên được mặc định là đã xuất hiện trong Test worker.

| Tiến trình/cấu hình | Ví dụ | Dùng để |
| --- | --- | --- |
| Maven JVM | MAVEN_OPTS, JVM của lệnh mvn | Chạy Maven và plugin. |
| Surefire/Failsafe JVM | systemPropertyVariables, argLine, forkCount | Chạy unit/integration tests. |
| Gradle daemon | org.gradle.jvmargs, GRADLE_OPTS | Chạy Gradle build logic. |
| Gradle Test worker | Test.systemProperty, Test.jvmArgs, Test.environment | Chạy JUnit trong task Test. |
| OS environment | CONTRACT_BROKER_TOKEN | Cung cấp cấu hình môi trường và secret cho tiến trình con. |
| Spring Environment | application properties, @DynamicPropertySource | Cấu hình Spring beans và test context. |

Không nhầm một thuộc tính hiển thị trong log build với việc test JVM đã nhận được nó.

## 3. Ba loại cấu hình trong Java/Spring

### Java system properties

System properties là cặp key/value gắn với JVM:

~~~java
String baseUrl =
    System.getProperty("contract.provider.base-url");
~~~

Có thể đặt bằng tham số JVM:

~~~text
-Dcontract.provider.base-url=http://localhost:8080
~~~

Hoặc bằng API trong chính JVM:

~~~java
System.setProperty("contract.provider.base-url", "http://localhost:8080");
~~~

System.setProperty chỉ thay đổi tiến trình hiện tại. Nó không tự gửi giá trị ngược về Maven/Gradle parent hoặc sang một test worker JVM khác.

### Environment variables

Environment variables thuộc môi trường tiến trình:

~~~java
String token = System.getenv("CONTRACT_BROKER_TOKEN");
~~~

Chúng được tiến trình cha truyền vào khi tạo tiến trình con theo môi trường đã cấu hình. Không đọc chúng bằng System.getProperty và không đặt chúng bằng -D.

### Spring Environment

Spring Boot kết hợp nhiều nguồn cấu hình như application.properties, YAML, system properties, environment variables, command-line arguments và test property sources. Ví dụ:

~~~java
@Value("${contract.provider.base-url}")
String providerBaseUrl;
~~~

Hoặc:

~~~java
@Autowired
Environment environment;

String providerBaseUrl =
    environment.getProperty("contract.provider.base-url");
~~~

Spring Environment có thể đọc giá trị từ system properties hoặc environment variables theo quy tắc cấu hình của Spring Boot. Tuy nhiên, **một property xuất hiện trong Spring Environment không có nghĩa nó là system property**. Nếu code gọi System.getProperty, phải bảo đảm JVM thực sự được cấp thuộc tính đó.

| Cách đọc | Nguồn đọc | Ví dụ |
| --- | --- | --- |
| System.getProperty | JVM system properties | contract.provider.base-url |
| System.getenv | OS environment | CONTRACT_BROKER_TOKEN |
| Environment.getProperty | Spring property sources | contract.provider.base-url |
| @Value | Spring property sources | spring.profiles.active |

## 4. Phân loại cấu hình trước khi truyền

| Cấu hình | Loại phù hợp | Ví dụ |
| --- | --- | --- |
| Spring profile | Spring property hoặc system property | spring.profiles.active=contract-test |
| Provider base URL | Spring property/system property | contract.provider.base-url |
| Pact Broker URL | Spring property/system property | contract.broker.url |
| Broker token/password | Secret qua environment hoặc secret provider | CONTRACT_BROKER_TOKEN |
| Heap size | JVM argument | -Xmx1g |
| GC option | JVM argument | -XX:+UseG1GC |
| Java timezone mặc định | JVM argument hoặc cấu hình Clock | -Duser.timezone=UTC |
| Feature toggle của test | Spring property hoặc system property | contract.verify-metadata=true |

**Dùng systemPropertyVariables/Test.systemProperty cho property mà test đọc qua System.getProperty. Dùng JVM arguments cho tùy chọn của JVM. Dùng environment variables/secret store cho credentials.** Spring property sources phù hợp khi ứng dụng đọc cấu hình qua Spring Environment.

## 5. Maven Surefire: truyền system properties tới test JVM

Maven Surefire chạy unit tests. Khi test được fork, cấu hình ở Maven JVM cần được chuyển tường minh tới JVM chạy JUnit.

### Cấu hình trong pom.xml

~~~xml
<properties>
    <contract.provider.base-url>http://localhost:8080</contract.provider.base-url>
    <contract.broker.url>https://pact-broker.example.test</contract.broker.url>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.4</version>
            <configuration>
                <forkCount>1</forkCount>
                <reuseForks>true</reuseForks>
                <systemPropertyVariables>
                    <spring.profiles.active>contract-test</spring.profiles.active>
                    <contract.provider.base-url>${contract.provider.base-url}</contract.provider.base-url>
                    <contract.broker.url>${contract.broker.url}</contract.broker.url>
                </systemPropertyVariables>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Ví dụ ghim một phiên bản Surefire cụ thể để build có hành vi xác định; dự án cần chọn phiên bản phù hợp với Maven/JDK đang sử dụng. systemPropertyVariables chuyển các giá trị thành system properties của tiến trình test theo cấu hình plugin.

### Ghi đè giá trị từ CI

~~~bash
mvn \
  -Dcontract.provider.base-url=http://inventory.test:8080 \
  -Dcontract.broker.url=https://pact-broker.example.test \
  test
~~~

Maven dùng user properties từ command line để nội suy các giá trị trong plugin configuration; Surefire sau đó chuyển chúng tới test JVM qua systemPropertyVariables. Cách này làm rõ đường đi của property và tránh phụ thuộc vào việc một system property của Maven JVM có tự được forked JVM kế thừa hay không.

### Kiểm tra cấu hình Surefire

Trong log build, phân biệt:

- Plugin được cấu hình có đúng artifact/version không.
- Test có chạy forked JVM hay không.
- systemPropertyVariables có key đúng không.
- Test thực tế đọc được giá trị mong đợi hay không.

Đừng chỉ kiểm tra Maven command có chứa -D. Điều đó chứng minh lệnh Maven nhận tham số, chưa chứng minh JUnit process nhận property.

## 6. Maven Failsafe: cấu hình cho integration test

Failsafe thường chạy integration tests qua các phase integration-test và verify. Nếu contract provider verification được đặt trong integration-test suite, hãy truyền cấu hình cho **Failsafe**; cấu hình Surefire không tự động áp dụng cho plugin khác.

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.4</version>
    <configuration>
        <forkCount>1</forkCount>
        <reuseForks>true</reuseForks>
        <systemPropertyVariables>
            <spring.profiles.active>contract-test</spring.profiles.active>
            <contract.provider.base-url>${contract.provider.base-url}</contract.provider.base-url>
            <contract.broker.url>${contract.broker.url}</contract.broker.url>
        </systemPropertyVariables>
    </configuration>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

Chạy:

~~~bash
mvn \
  -Dcontract.provider.base-url=http://inventory.test:8080 \
  -Dcontract.broker.url=https://pact-broker.example.test \
  verify
~~~

Phase verify tổng hợp kết quả integration tests và cho phép build thất bại theo quy trình Failsafe nếu test lỗi. Chỉ gọi phase integration-test mà bỏ verify có thể khiến pipeline không thực hiện bước tổng hợp kết quả như mong muốn.

| Plugin | Nhóm test thường dùng | Nơi đặt cấu hình |
| --- | --- | --- |
| maven-surefire-plugin | Unit tests | configuration của Surefire |
| maven-failsafe-plugin | Integration tests | configuration của Failsafe |

Nếu contract test chạy ở cả hai nhóm, dùng cấu hình dùng chung qua Maven properties hoặc parent plugin configuration phù hợp, nhưng vẫn kiểm tra từng plugin thực sự nhận property.

## 7. Maven JVM arguments khác test system properties

Surefire có thể dùng argLine để thêm JVM arguments cho forked test process:

~~~xml
<configuration>
    <argLine>-Xmx1g -Duser.timezone=UTC</argLine>
    <systemPropertyVariables>
        <contract.provider.base-url>${contract.provider.base-url}</contract.provider.base-url>
    </systemPropertyVariables>
</configuration>
~~~

- -Xmx1g cấu hình heap của JVM kiểm thử.
- -Duser.timezone=UTC đặt system property timezone cho JVM kiểm thử.
- systemPropertyVariables truyền application/test properties có tên rõ.

**argLine chỉ có tác dụng với forked JVM.** Khi cấu hình forkCount=0, test chạy trong Maven JVM và argLine không khởi động một JVM con để áp dụng. Trong dự án dùng JaCoCo hoặc agent khác, argLine có thể đã được plugin khác tạo; ghi đè toàn bộ giá trị có thể làm mất javaagent. Hãy kết hợp cấu hình agent theo hướng dẫn plugin đang dùng thay vì thay thế mù quáng.

Khi forkCount=0, test chạy trong cùng JVM với Maven. System properties của Maven process có thể được test đọc trực tiếp, nhưng test cũng chia sẻ global state với plugin/build process. Không thể dựa vào argLine để cấu hình forked process vì không có fork. Chọn chế độ này có chủ ý và hiểu hệ quả về isolation.

## 8. Gradle Test: truyền system properties tới worker JVM

Gradle Test tạo test worker process. Cấu hình trực tiếp task Test là cách rõ ràng để chuyển system properties tới JVM đó.

### Kotlin DSL trong build.gradle.kts

~~~kotlin
import org.gradle.api.tasks.testing.Test

tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    systemProperty(
        "spring.profiles.active",
        "contract-test"
    )
    systemProperty(
        "contract.provider.base-url",
        providers.gradleProperty("contractProviderBaseUrl")
            .orElse("http://localhost:8080")
            .get()
    )
    systemProperty(
        "contract.broker.url",
        providers.gradleProperty("contractBrokerUrl")
            .orElse("https://pact-broker.example.test")
            .get()
    )
}
~~~

Chạy:

~~~bash
./gradlew test \
  -PcontractProviderBaseUrl=http://inventory.test:8080 \
  -PcontractBrokerUrl=https://pact-broker.example.test
~~~

Ở đây:

- -P tạo Gradle project properties.
- providers.gradleProperty đọc các project properties đó trong build logic.
- Test.systemProperty đặt giá trị vào JVM chạy test.

~~~text
Gradle command -P...
       |
       v
Gradle project property
       |
       v
Test task systemProperty(...)
       |
       v
JUnit worker JVM: System.getProperty(...)
~~~

Không nhầm -P với -D: -P là project property của Gradle; -D đặt system property cho tiến trình JVM nhận tham số. Đưa giá trị qua project property rồi map vào Test.systemProperty giúp tránh nhầm cấu hình của daemon với worker.

## 9. Gradle JVM arguments và environment của Test worker

~~~kotlin
tasks.withType<Test>().configureEach {
    maxHeapSize = "1g"
    jvmArgs("-Duser.timezone=UTC")
}
~~~

- maxHeapSize cấu hình heap cho test worker.
- jvmArgs thêm JVM arguments cho worker.
- systemProperty truyền key/value để test đọc qua System.getProperty.

Nếu cần environment variable cho test:

~~~kotlin
tasks.withType<Test>().configureEach {
    environment("CONTRACT_TEST_MODE", "true")
}
~~~

Gradle worker thường nhận environment được kế thừa từ tiến trình cha; cấu hình environment trên task cho phép đặt/ghi đè giá trị cụ thể cho worker. Không dùng environment(...) thay systemProperty(...) nếu code đọc System.getProperty.

### Gradle daemon options không tự động là test worker options

~~~properties
org.gradle.jvmargs=-Xmx2g -Dfile.encoding=UTF-8
~~~

org.gradle.jvmargs cấu hình JVM của Gradle daemon. Nó không phải nơi thích hợp để đặt mọi option cần cho JUnit worker. Hãy đặt heap/arguments ở Test task nếu mục tiêu là JVM chạy test.

Tương tự, GRADLE_OPTS chủ yếu ảnh hưởng tiến trình Gradle launcher/daemon theo cách khởi động. Đừng dựa vào nó như một cơ chế chuyển property tới mọi test worker.

## 10. Cấu hình một task riêng cho contract tests

Không phải mọi unit test đều cần Broker URL, provider base URL hoặc test profile. Có thể khai báo task riêng:

~~~kotlin
import org.gradle.api.tasks.testing.Test

tasks.register<Test>("contractTest") {
    description = "Runs contract verification tests"
    group = "verification"
    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath
    useJUnitPlatform {
        includeTags("contract")
    }

    systemProperty("spring.profiles.active", "contract-test")
    systemProperty(
        "contract.provider.base-url",
        providers.gradleProperty("contractProviderBaseUrl")
            .orElse("http://localhost:8080")
            .get()
    )
}
~~~

Ví dụ giả định dự án dùng sourceSets mặc định và JUnit tags. Nếu task contractTest dùng cùng output với task test, chú ý test classes có thể chạy hai lần; cấu hình source set riêng hoặc exclude tag ở task unit test nếu cần. Mục tiêu là tách phạm vi cấu hình, không vô tình chạy trùng.

## 11. Spring profile và Spring test properties

Có nhiều cách cấu hình Spring TestContext. Hãy chọn cách phù hợp với phạm vi cần áp dụng.

### Profile cho cả test JVM

Maven:

~~~xml
<systemPropertyVariables>
    <spring.profiles.active>contract-test</spring.profiles.active>
</systemPropertyVariables>
~~~

Gradle:

~~~kotlin
tasks.withType<Test>().configureEach {
    systemProperty("spring.profiles.active", "contract-test")
}
~~~

Điều này đặt property ở JVM chạy test, và Spring Boot có thể dùng nó để chọn profile.

### Thuộc tính riêng cho một test class

~~~java
@SpringBootTest(properties = {
    "contract.provider.base-url=http://localhost:8080"
})
class InventoryContractTest {
}
~~~

Hoặc:

~~~java
@TestPropertySource(properties = {
    "contract.provider.base-url=http://localhost:8080"
})
class InventoryContractTest {
}
~~~

Các cách này bổ sung property vào Spring TestContext. Chúng **không tự đặt System.getProperty("contract.provider.base-url")**.

### @DynamicPropertySource cho giá trị động của test context

~~~java
@SpringBootTest
class InventoryContractTest {

    @DynamicPropertySource
    static void contractProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "contract.provider.base-url",
            () -> "http://localhost:8080"
        );
    }
}
~~~

DynamicPropertySource hữu ích khi URL đến từ Testcontainers hoặc một server được khởi động trong test. Giá trị được đưa vào Spring Environment của context; không phải một lệnh truyền system property toàn cục tới JVM.

**Quy tắc chọn:** nếu một thư viện hoặc đoạn code đọc system property, cấu hình Maven/Gradle worker. Nếu Spring bean đọc Spring Environment, dùng property source phù hợp. Nếu URL chỉ có sau khi container khởi động, dùng dynamic property source cho Spring context.

## 12. Ví dụ đọc cấu hình trong contract test

~~~java
@Configuration
public class ContractTestConfiguration {

    @Bean
    ContractEndpoints contractEndpoints(Environment environment) {
        String providerUrl = environment.getRequiredProperty(
            "contract.provider.base-url");
        String brokerUrl = environment.getRequiredProperty(
            "contract.broker.url");

        return new ContractEndpoints(providerUrl, brokerUrl);
    }
}
~~~

Nếu một thư viện Pact được cấu hình bằng system properties, hãy truyền các property theo đúng API/property names của phiên bản Pact JVM đang dùng. Các tên contract.provider.base-url và contract.broker.url trong bài là **property do ứng dụng tự định nghĩa**, không khẳng định là tên cấu hình chuẩn của Pact.

Ví dụ test kiểm tra cả hai scope:

~~~java
@SpringBootTest
class ContractConfigurationTest {

    @Autowired
    Environment environment;

    @Test
    void systemPropertyReachedTestJvm() {
        assertEquals(
            "http://localhost:8080",
            System.getProperty("contract.provider.base-url")
        );
    }

    @Test
    void springEnvironmentHasProviderUrl() {
        assertEquals(
            "http://localhost:8080",
            environment.getProperty("contract.provider.base-url")
        );
    }
}
~~~

Test đầu kiểm tra system property của JVM. Test sau kiểm tra Spring Environment. Hai assertion có thể cùng pass nhưng đến từ hai nguồn khác nhau; khi debug phải biết code đang đọc nguồn nào.

## 13. Truyền cấu hình Broker và secret an toàn

Provider verification có thể cần:

- Pact Broker URL.
- Username/password hoặc token.
- Provider version và branch.
- Provider base URL hoặc test target.
- Timeout và chế độ publish verification result.

URL và profile thường không phải secret; token/password là dữ liệu nhạy cảm. Đưa secret qua CI secret store và environment variable:

~~~text
CONTRACT_BROKER_URL=https://pact-broker.example.test
CONTRACT_BROKER_TOKEN=<được CI secret store cấp>
~~~

Trong Java:

~~~java
String brokerToken =
    System.getenv("CONTRACT_BROKER_TOKEN");
if (brokerToken == null || brokerToken.isBlank()) {
    throw new IllegalStateException(
        "Missing CONTRACT_BROKER_TOKEN");
}
~~~

Nếu thư viện cần system property, có thể đọc secret từ environment rồi đưa vào cấu hình client trong test setup; không cần in token hoặc truyền token qua command line.

**Tránh đưa secret vào -D trên command line, argLine hoặc log build.** Tham số tiến trình có thể xuất hiện trong process listing, build logs hoặc diagnostic output. Không ghi toàn bộ system properties/environment vào log CI.

### Maven truyền secret qua environment

Maven Surefire/Failsafe có cấu hình environmentVariables nếu cần đặt/ghi đè biến cho test process. Ví dụ:

~~~xml
<configuration>
    <environmentVariables>
        <CONTRACT_TEST_MODE>true</CONTRACT_TEST_MODE>
    </environmentVariables>
</configuration>
~~~

Secret được CI inject vào môi trường của Maven và được chuyển tới test process theo môi trường tiến trình con. Nếu cần khai báo tường minh trong plugin, dùng cú pháp environmentVariables phù hợp phiên bản plugin. Không ghi literal secret vào pom.xml.

### Gradle truyền environment

~~~kotlin
tasks.withType<Test>().configureEach {
    environment("CONTRACT_TEST_MODE", "true")
}
~~~

Với secret do CI cấp, test worker có thể nhận environment đã được kế thừa; nếu cần map tên biến, cấu hình environment ở task. Không lưu token trong gradle.properties được commit vào repository.

## 14. MAVEN_OPTS, JAVA_TOOL_OPTIONS và các biến dễ nhầm

| Cấu hình | Tiến trình bị ảnh hưởng chủ yếu | Có nên dùng để cấu hình test JVM? |
| --- | --- | --- |
| MAVEN_OPTS | JVM chạy Maven | Không phải cơ chế rõ ràng nhất cho forked test JVM. |
| Surefire systemPropertyVariables | Surefire test JVM | Có, cho system properties. |
| Surefire argLine | Forked Surefire JVM | Có, cho JVM arguments. |
| GRADLE_OPTS | Gradle launcher/daemon theo cách khởi động | Không thay cho Test task configuration. |
| org.gradle.jvmargs | Gradle daemon | Không thay cho Test worker options. |
| Gradle Test.systemProperty | Gradle test worker JVM | Có, cho system properties. |
| Gradle Test.jvmArgs | Gradle test worker JVM | Có, cho JVM arguments. |
| JAVA_TOOL_OPTIONS | Các JVM khởi chạy trong môi trường có biến này | Có thể ảnh hưởng rộng, không nên dùng làm cơ chế cấu hình riêng cho một test task. |

JAVA_TOOL_OPTIONS có thể được JVM đọc tự động khi khởi động, nên đôi khi một thuộc tính xuất hiện trong cả Maven và test worker. Nhưng phạm vi rộng và khó thấy khiến nó dễ gây khác biệt môi trường. Chỉ dùng khi tổ chức có lý do quản trị rõ; với test task cụ thể, cấu hình trực tiếp ở Surefire/Gradle dễ review hơn.

## 15. Fork, reuse và test chạy song song

### Maven forkCount và reuseForks

- **forkCount** xác định số JVM test fork có thể chạy song song.
- **reuseForks=true** cho phép một fork JVM chạy nhiều test classes.
- **reuseForks=false** tạo fork mới theo class/test execution strategy của Surefire.

Khi reuse fork, System.setProperty trong một test có thể ảnh hưởng test chạy sau trong cùng JVM. Tránh dùng global mutation như cách cấu hình từng test. Cấu hình ban đầu nên được truyền qua plugin; nếu một test cần Spring property riêng, dùng test context property sources hoặc context isolation.

### Gradle maxParallelForks và forkEvery

- **maxParallelForks** cho phép nhiều test worker JVM chạy đồng thời.
- **forkEvery** giới hạn số test classes một worker xử lý trước khi worker được thay thế.

Các system properties của task được truyền tới worker theo cấu hình task. Tuy nhiên, static state hoặc System.setProperty trong test vẫn có thể gây rò rỉ giữa các lớp dùng chung worker. Test song song cũng có thể va chạm database fixture dù JVM đã tách.

### Không thay property toàn cục trong từng test

~~~java
@BeforeEach
void setGlobalProperty() {
    System.setProperty("contract.mode", "consumer");
}
~~~

Cách này tạo shared mutable state. Nếu tests chạy song song hoặc một test không khôi phục giá trị, test khác có thể đọc nhầm. Ưu tiên cấu hình worker trước khi test chạy, hoặc dùng dependency/configuration scope của Spring TestContext.

## 16. Kiểm chứng JVM nào đang chạy test

Khi cấu hình không đến nơi, thêm một test chẩn đoán tạm thời hoặc assertion cấu hình trong suite:

~~~java
import java.lang.management.ManagementFactory;
import org.junit.jupiter.api.Test;

class TestJvmDiagnostics {

    @Test
    void showTestProcessConfiguration() {
        System.out.println("java.home=" + System.getProperty("java.home"));
        System.out.println("user.dir=" + System.getProperty("user.dir"));
        System.out.println(
            "process=" + ManagementFactory.getRuntimeMXBean().getName()
        );
        System.out.println(
            "providerUrl=" +
            System.getProperty("contract.provider.base-url")
        );
        System.out.println(
            "profile=" + System.getProperty("spring.profiles.active")
        );
    }
}
~~~

Chỉ in những property không nhạy cảm. Không in token, password, toàn bộ environment hoặc toàn bộ system properties. Có thể dùng process identifier để phân biệt test worker với Maven/Gradle process nếu có quyền xem diagnostic của cả hai.

### Assertion fail-fast hữu ích hơn log dài

~~~java
@Test
void requiredContractConfigurationExists() {
    assertNotNull(
        System.getProperty("contract.provider.base-url"),
        "Provider URL must be configured in the test JVM"
    );
}
~~~

Nếu property bắt buộc, fail sớm với thông báo rõ ràng. Tránh để test chạy tới lúc gọi network rồi mới báo connection refused trong khi nguyên nhân thực là URL null hoặc profile sai.

## 17. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/sửa |
| --- | --- | --- |
| System.getProperty trả null | Property chỉ đặt ở build JVM | Surefire systemPropertyVariables hoặc Gradle Test.systemProperty. |
| Spring Environment có giá trị nhưng System.getProperty null | Giá trị đến từ application.yml hoặc test property source | Xác định code cần Spring property hay JVM property. |
| Maven test thấy property, Failsafe không thấy | Chỉ cấu hình Surefire | Thêm cấu hình tương ứng cho Failsafe. |
| Gradle task test thấy, contractTest không thấy | Chỉ cấu hình một Test task | Dùng withType<Test>().configureEach hoặc cấu hình task riêng. |
| Spring profile không đúng | Property được đặt quá muộn hoặc context đã khởi tạo | Truyền trước khi test JVM/context khởi động. |
| URL đúng local nhưng sai CI | Giá trị mặc định ghi cứng hoặc CI property không map | Kiểm tra -D/-P và cấu hình task/plugin. |
| Broker authentication fail | Secret không có trong test process | Kiểm tra environment của worker, không in token. |
| JVM heap không đổi | Đặt MAVEN_OPTS/GRADLE_OPTS nhưng test chạy fork | Dùng argLine hoặc Test.maxHeapSize/jvmArgs. |
| Test phụ thuộc thứ tự | System.setProperty hoặc static state bị thay đổi | Cấu hình trước suite, tránh global mutation. |
| Chỉ một số worker thiếu property | Task/worker được cấu hình không đồng nhất hoặc CI override | Kiểm tra mọi Test task và fork configuration. |
| Test chạy trong Maven JVM ngoài dự kiến | forkCount=0 | Xác nhận cấu hình fork và scope của plugin. |

### Quy trình debug ngắn

1. Xác định test chạy qua Surefire, Failsafe hay Gradle Test.
2. Xác định fork có bật không và test JVM nào thực thi.
3. Xác định code đọc System.getProperty, System.getenv hay Spring Environment.
4. Truyền giá trị ở đúng cơ chế của plugin/task.
5. Thêm assertion fail-fast trong test process.
6. Kiểm tra profile, URL và JVM option mà không log secret.
7. Chạy lại đúng task/phase có chứa contract test.

## 18. Ví dụ hoàn chỉnh: provider verification trong CI

Giả sử inventory-service chạy Pact provider verification. Test cần:

- Spring profile contract-test.
- Provider endpoint tại một URL do CI cung cấp.
- Pact Broker URL.
- Broker token lấy từ secret store.
- UTC timezone cho JVM test.

### Maven

Trong pom.xml:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.4</version>
    <configuration>
        <forkCount>1</forkCount>
        <systemPropertyVariables>
            <spring.profiles.active>contract-test</spring.profiles.active>
            <contract.provider.base-url>${contract.provider.base-url}</contract.provider.base-url>
            <contract.broker.url>${contract.broker.url}</contract.broker.url>
        </systemPropertyVariables>
        <argLine>-Duser.timezone=UTC</argLine>
    </configuration>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

CI gọi:

~~~bash
mvn \
  -Dcontract.provider.base-url=http://inventory.test:8080 \
  -Dcontract.broker.url=https://pact-broker.example.test \
  verify
~~~

CI inject CONTRACT_BROKER_TOKEN vào environment. Test code đọc token bằng System.getenv; các URL không nhạy cảm được chuyển qua systemPropertyVariables.

### Gradle Kotlin DSL

~~~kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    systemProperty("spring.profiles.active", "contract-test")
    systemProperty(
        "contract.provider.base-url",
        providers.gradleProperty("contractProviderBaseUrl")
            .orElse("http://localhost:8080")
            .get()
    )
    systemProperty(
        "contract.broker.url",
        providers.gradleProperty("contractBrokerUrl")
            .orElse("https://pact-broker.example.test")
            .get()
    )
    jvmArgs("-Duser.timezone=UTC")
}
~~~

CI gọi:

~~~bash
./gradlew contractTest \
  -PcontractProviderBaseUrl=http://inventory.test:8080 \
  -PcontractBrokerUrl=https://pact-broker.example.test
~~~

CI inject CONTRACT_BROKER_TOKEN vào environment của Gradle process; worker kế thừa hoặc được cấu hình nhận biến đó. Test kiểm tra URL bằng System.getProperty và token bằng System.getenv.

**Hai ví dụ trên minh họa đường truyền cấu hình, không thay thế cấu hình xác thực Pact JVM cụ thể.** Provider name, selectors, provider version, branch và cách publish verification results vẫn phải được cấu hình theo phiên bản Pact JVM/Broker mà dự án đang dùng.

## 19. Cấu hình trong CI không nên phụ thuộc máy developer

Một pipeline đáng tin cần khai báo rõ:

- JDK version.
- Maven/Gradle version.
- Surefire/Failsafe hoặc Gradle Test configuration.
- Spring profile.
- Provider base URL/test target.
- Pact Broker URL.
- Consumer/provider version và branch.
- Secret references.
- JVM heap/timezone nếu cần.

Không dựa vào file ~/.m2/settings.xml, ~/.gradle/gradle.properties hoặc biến môi trường riêng của máy developer mà CI không có. Các giá trị mặc định chỉ nên dùng cho local test an toàn; CI nên cung cấp cấu hình tường minh và fail-fast nếu thiếu.

~~~text
contract.provider.base-url  -> system property
contract.broker.url          -> system property
CONTRACT_BROKER_TOKEN        -> environment secret
spring.profiles.active       -> system property / Spring property
user.timezone                -> JVM argument (-D)
heap                         -> JVM argument (-Xmx)
~~~

Tên property tự định nghĩa nên thống nhất giữa Maven, Gradle, Spring và test code. Tránh một task dùng contract.providerUrl trong khi test đọc contract.provider.base-url.

## 20. Bài tập thực hành

Một contract provider test có đoạn:

~~~java
String providerUrl =
    System.getProperty("contract.provider.base-url");
String brokerToken =
    System.getenv("CONTRACT_BROKER_TOKEN");
~~~

CI chạy:

~~~bash
mvn \
  -Dcontract.provider.base-url=http://inventory.test:8080 \
  -DCONTRACT_BROKER_TOKEN=secret-value \
  test
~~~

Nhưng test nhận providerUrl đúng và brokerToken null.

### Nhiệm vụ A — giải thích

CONTRACT_BROKER_TOKEN được truyền dưới dạng system property, trong khi code đọc environment variable. Đây là hai namespace khác nhau.

### Nhiệm vụ B — sửa cấu hình

Đưa token vào CI secret environment, ví dụ biến môi trường CONTRACT_BROKER_TOKEN. Không đưa secret vào command line -D. Giữ provider URL là system property và chuyển tới Surefire test JVM qua systemPropertyVariables.

### Nhiệm vụ C — Spring context

Một test dùng @DynamicPropertySource để đặt provider URL, nhưng code gọi System.getProperty vẫn nhận null. Giải thích vì sao: DynamicPropertySource đưa giá trị vào Spring Environment, không tự sửa JVM system properties.

### Nhiệm vụ D — Gradle

Một test worker không nhận được property dù lệnh chạy có -Dcontract.provider.base-url. Hãy chuyển sang -PcontractProviderBaseUrl và map bằng Test.systemProperty.

### Câu hỏi tự kiểm tra

1. Maven JVM và Surefire forked JVM có cùng system properties mặc định không?
2. Vì sao cấu hình systemPropertyVariables nên đặt ở Surefire và Failsafe tương ứng?
3. Gradle org.gradle.jvmargs cấu hình JVM nào?
4. System.getenv và System.getProperty khác nhau ra sao?
5. @DynamicPropertySource có tự đặt system property không?
6. Vì sao không nên truyền Broker token bằng -D trên CI command line?

**Đáp án:** (1) Không nên giả định; cấu hình tường minh cho forked JVM. (2) Mỗi plugin có test process/configuration riêng. (3) Gradle daemon. (4) Một bên đọc environment của process, một bên đọc system properties của JVM. (5) Không, nó bổ sung Spring TestContext property source. (6) Có thể lộ qua process arguments và logs.

## 21. Checklist trước khi chạy contract test trên CI

- [ ] Biết test chạy bằng Surefire, Failsafe hay Gradle Test.
- [ ] Biết test có fork JVM riêng hay chạy trong build JVM.
- [ ] Đã phân loại từng cấu hình thành system property, environment variable, Spring property hay JVM argument.
- [ ] Maven Surefire có systemPropertyVariables đúng key.
- [ ] Maven Failsafe có cấu hình tương ứng nếu chạy integration tests.
- [ ] Gradle Test task có systemProperty/environment/jvmArgs đúng scope.
- [ ] Không nhầm Maven/Gradle daemon options với test worker options.
- [ ] Spring profile được truyền trước khi context khởi tạo.
- [ ] DynamicPropertySource chỉ dùng cho Spring Environment cần giá trị động.
- [ ] Provider URL và Broker URL đến đúng test JVM.
- [ ] Secret được CI cấp qua secret/environment mechanism và không log.
- [ ] Heap/timezone/JVM agents được đặt đúng forked process.
- [ ] Không ghi đè argLine làm mất JaCoCo hoặc agent khác.
- [ ] Test có assertion fail-fast cho property bắt buộc.
- [ ] Test không thay đổi System properties toàn cục giữa các test.
- [ ] Cấu hình nhất quán giữa local và CI.
- [ ] Provider version/branch và Broker verification settings được gắn đúng build.
- [ ] Test log chỉ hiển thị property an toàn, không in credentials.

## 22. Tổng kết

**Thuộc tính chỉ có tác dụng với test khi nó đến đúng tiến trình và đúng namespace mà code đang đọc.** Maven/Gradle build process, forked test JVM, OS environment và Spring Environment là các phạm vi khác nhau. Truyền một giá trị tới build tool không tự bảo đảm JUnit worker nhận được nó.

~~~text
CI inputs / local command
        |
        v
Maven properties hoặc Gradle project properties
        |
        v
Surefire/Failsafe systemPropertyVariables
hoặc Gradle Test.systemProperty
        |
        v
Đúng JVM chạy JUnit/contract verification
        |
        +--> System.getProperty(...)
        +--> Spring Environment

CI secret environment
        |
        v
Test process environment
        |
        v
System.getenv(...)
~~~

Ba nguyên tắc cần nhớ:

1. **Cấu hình đúng tiến trình:** dùng Surefire/Failsafe hoặc Gradle Test để đưa property tới JVM kiểm thử; không nhầm với Maven/Gradle daemon.
2. **Cấu hình đúng namespace:** system property, environment variable và Spring property source có cách đọc khác nhau.
3. **Xác minh ngay trong test:** assertion fail-fast cho URL/profile bắt buộc và không để secret xuất hiện trong log.

Khi đường truyền cấu hình được quản lý tường minh, contract tests Java/Spring có thể chạy nhất quán trên local và CI, truy cập đúng provider/Broker, sử dụng đúng profile và tạo bằng chứng verification gắn với phiên bản build cần triển khai.
