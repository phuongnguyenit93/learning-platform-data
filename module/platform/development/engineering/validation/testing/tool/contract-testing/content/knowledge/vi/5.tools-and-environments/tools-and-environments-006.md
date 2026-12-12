# Kiểm tra tương thích Java, Spring Boot, Spring Cloud và JUnit

Một bộ kiểm thử hợp đồng (*contract testing*) trong Java/Spring có thể đúng về mặt kịch bản nhưng vẫn không chạy được vì các thành phần của môi trường không tương thích. Ví dụ, dự án biên dịch bằng JDK mới nhưng chạy test bằng JDK cũ; Spring Cloud được chọn cho một nhánh Spring Boot khác; hoặc test viết bằng JUnit Jupiter nhưng build tool không khởi chạy JUnit Platform. Khi đó, lỗi xuất hiện trước cả bước kiểm tra consumer có tương thích với provider hay không.

Bài học thuộc phần **Công cụ và môi trường** của module thực hành kiểm thử hợp đồng bằng **Pact, Pact Broker và Spring Cloud Contract**. Mục tiêu là biết cách kiểm tra và ghi lại một tổ hợp phiên bản khả dụng cho Java/Spring, xử lý lỗi dependency, chạy consumer test và provider verification đúng engine, đồng thời giữ môi trường CI/CD nhất quán. **Không có một bộ số phiên bản cố định phù hợp với mọi dự án và mọi thời điểm**: bảng tương thích của từng bản phát hành cần được kiểm tra trước khi chốt dependency.

## 1. Hiểu bốn lớp tương thích

Trước khi khai báo dependency, cần tách bốn câu hỏi thường bị gộp thành một:

1. **Java:** phiên bản JDK dùng để chạy Maven/Gradle, biên dịch, chạy test và chạy ứng dụng có đáp ứng yêu cầu của framework không?
2. **Spring Boot:** phiên bản Boot quản lý Spring Framework và nhiều thư viện nền tảng nào? Nó yêu cầu Java và build tool tối thiểu nào?
3. **Spring Cloud:** *release train* nào được công bố tương thích với **phiên bản Spring Boot cụ thể**? Spring Cloud Contract nằm trong hệ sinh thái phiên bản nào?
4. **JUnit:** lớp test đang dùng JUnit 4 hay JUnit Jupiter, phiên bản JUnit Platform/test engine nào được quản lý, và Maven Surefire hoặc Gradle có khám phá và thực thi được test không?

Khi thêm Pact và Spring Cloud Contract, còn có hai lớp cần kiểm tra riêng: **phiên bản thư viện Pact JVM** phải phù hợp Java/JUnit đang dùng; **plugin sinh test hoặc stub của Spring Cloud Contract** phải tương thích với thư viện và quy trình build hiện tại.

| Thành phần | Cần khớp với | Ví dụ biểu hiện khi không khớp |
|---|---|---|
| JDK chạy build/test | Yêu cầu của Spring Boot, Gradle/Maven, plugin và bytecode | Build không khởi động hoặc `UnsupportedClassVersionError` |
| Mức bytecode Java | JVM thực sự chạy test/ứng dụng | Biên dịch được nhưng không nạp được class |
| Spring Boot | Spring Framework và các dependency được Boot quản lý | `NoSuchMethodError` hoặc lỗi tạo Spring context |
| Spring Cloud release train | Nhánh và phiên bản Boot được hỗ trợ | Compatibility verifier cảnh báo hoặc ứng dụng không khởi động |
| Spring Cloud Contract | Spring Cloud/Boot, plugin sinh test, stub và test runtime | Generated tests không biên dịch hoặc không chạy |
| JUnit Jupiter/Platform | Test engine, Spring Test, Pact JUnit 5 và test runner | “No tests found”, test bị bỏ qua hoặc lỗi discovery |
| Pact JVM | Java/JUnit, các module consumer/provider cùng dòng phiên bản | Lỗi nạp class, extension không chạy hoặc verifier lỗi |

**Phân biệt hai nghĩa của “tương thích”:** tương thích dependency nói rằng bộ thư viện có thể xây dựng và chạy cùng nhau; tương thích hợp đồng nói rằng **phiên bản consumer và provider** đáp ứng các tương tác API đã thỏa thuận. Pact Broker giúp theo dõi loại thứ hai, nhưng không thay thế việc kiểm tra JDK, framework và test engine.

## 2. Chọn phiên bản theo thứ tự phụ thuộc

Một cách chọn có thể kiểm soát là bắt đầu từ phiên bản Spring Boot mục tiêu và Java mà Boot hỗ trợ, sau đó chọn Spring Cloud release train tương ứng, rồi mới thêm công cụ contract testing:

```text
Yêu cầu vận hành và JDK được hỗ trợ
                  |
                  v
        Spring Boot phiên bản cụ thể
                  |
                  v
  Spring Cloud release train tương thích
                  |
                  v
Spring Cloud Contract + plugin sinh test/stub
                  |
                  v
JUnit Platform/Jupiter theo bộ dependency quản lý
                  |
                  v
Pact JVM consumer/provider modules tương thích
                  |
                  v
 Maven/Gradle + CI chạy và xác minh hợp đồng
```

Khi chọn một tổ hợp mới, ưu tiên đối chiếu **tài liệu phát hành chính thức**:

| Nguồn đối chiếu | Cần xác nhận |
|---|---|
| *Spring Boot System Requirements* của bản Boot sẽ dùng | Java tối thiểu/tối đa được hỗ trợ, Maven/Gradle tương thích |
| *Spring Cloud Supported Versions* và ghi chú release train | Chính xác những nhánh Spring Boot mà release train hỗ trợ |
| Tài liệu Spring Cloud Contract của release train đã chọn | Phiên bản contract verifier, generated tests, Stub Runner và plugin |
| JUnit User Guide cùng tài liệu Spring Boot Test | JUnit Platform/Jupiter, engine và yêu cầu build tool |
| Tài liệu Pact JVM của phiên bản định dùng | Java tối thiểu, module JUnit 5 và các API dùng trong consumer/provider test |
| Release notes của Maven Surefire/Failsafe hoặc Gradle wrapper | Cách khám phá test Jupiter và mức JDK hỗ trợ |

Ví dụ lịch sử có ích để nhận diện ranh giới: **Spring Boot 3 yêu cầu Java 17 trở lên và sử dụng thế hệ Spring Framework 6/Jakarta**. Vì thế, không thể giữ JDK 11 cho một ứng dụng Spring Boot 3 chỉ bằng cách thêm dependency JUnit 5. Tuy nhiên, **không suy ra** rằng mọi phiên bản Boot, mọi release train của Cloud hoặc mọi phiên bản Pact JVM đều tương thích với nhau chỉ vì cùng chạy được trên Java 17.

Không nên ghi một bảng ánh xạ Spring Boot–Spring Cloud như chân lý vĩnh viễn trong tài liệu hoặc pipeline. Khi cập nhật một phiên bản Boot nhỏ, hãy **kiểm tra lại release train được hỗ trợ**, kể cả khi mã nguồn hiện tại vẫn biên dịch.

### Bảng quyết định phiên bản cho một dự án

Trước khi triển khai, nhóm có thể điền bảng sau bằng các **phiên bản chính xác**, lấy từ tài liệu và dependency thực tế:

| Mục cần khóa | Giá trị cần ghi nhận | Điều kiện chấp nhận |
|---|---|---|
| Java compile target | Ví dụ `17` | Không cao hơn khả năng JVM chạy sản phẩm/test |
| JDK build/CI | Một bản JDK cụ thể | Boot, build tool và plugin đều hỗ trợ |
| Spring Boot | `BOOT_VERSION` | Tương thích JDK, phù hợp vòng đời hỗ trợ |
| Spring Cloud | `CLOUD_RELEASE_TRAIN` | Bảng tương thích chính thức hỗ trợ Boot đã chọn |
| Spring Cloud Contract | Bản do Cloud train quản lý hoặc bản được xác nhận riêng | Verifier, generated tests, stub/plugin cùng dòng phù hợp |
| JUnit Platform/Jupiter | Bản được dependency management giải quyết | Test runner và các extension nhận diện được test |
| Pact JVM | `PACT_VERSION` | Module consumer/provider đồng nhất, hỗ trợ Java/JUnit hiện tại |
| Maven/Gradle | Wrapper và plugin version cụ thể | Chạy được trên JDK CI và khám phá JUnit tests |

Các giá trị `BOOT_VERSION`, `CLOUD_RELEASE_TRAIN` và `PACT_VERSION` là **chỗ điền**, không phải phiên bản có thật. Điền số rồi kiểm tra tương thích trước khi sao chép cấu hình vào dự án.

## 3. Phân biệt Java của terminal, build tool và ứng dụng

Một máy phát triển có thể cài nhiều JDK. Lệnh `java -version` cho biết Java trên `PATH` tại terminal hiện tại; nó **không đảm bảo** Gradle daemon, Maven, IDE, test worker hoặc container đang sử dụng chính JDK ấy.

Trong dự án Java/Spring, ít nhất có bốn điểm kiểm tra:

- **JDK khởi động build tool:** giá trị từ `mvnw -version` hoặc `gradlew --version`, bao gồm Java home thực tế.
- **JDK dùng biên dịch:** do Maven Toolchains, Gradle Java Toolchains hoặc cấu hình compiler quyết định.
- **Mức bytecode xuất ra:** `--release` (hoặc cấu hình tương đương) quyết định mức Java API/bytecode mục tiêu.
- **JDK chạy test và ứng dụng:** JUnit test worker, server dùng cho provider verification, Docker image và môi trường triển khai.

Ví dụ: mã được biên dịch ra **class file version 65 (Java 21)** nhưng test JVM chỉ hỗ trợ đến **version 61 (Java 17)**. JVM chạy test có thể báo `UnsupportedClassVersionError` dù bước compile trước đó đã thành công. Tăng `maven.compiler.release` không làm JVM cũ tự hiểu bytecode mới; cần thống nhất target và runtime hoặc dùng runtime đủ mới.

Trong Maven, có thể khai báo mục tiêu biên dịch:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

Trong Gradle Kotlin DSL, có thể chọn toolchain cho build Java:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Đây là các mảnh cấu hình minh họa; vẫn phải chọn phiên bản compiler plugin, Gradle wrapper và Spring Boot có hỗ trợ JDK này. Java toolchain giúp chọn đúng JDK cho tác vụ biên dịch/test mà plugin hỗ trợ, nhưng phải kiểm tra riêng JVM thực tế của server khởi chạy để provider verification. Một test gọi HTTP tới ứng dụng trên container Java cũ vẫn có thể thất bại dù test worker sử dụng Java mới.

Các lệnh dưới đây dùng để **học viên tự kiểm tra trong dự án**, không phải kết quả của một lần chạy trong tài liệu:

```powershell
java -version
.\mvnw.cmd -version
.\gradlew.bat --version
```

Chỉ dùng lệnh tương ứng với build tool mà dự án thực sự có. So sánh kết quả với `JAVA_HOME`, toolchain, cấu hình IDE và image CI thay vì suy đoán từ một lần gọi `java -version`.

## 4. Căn chỉnh Spring Boot và Spring Cloud bằng BOM

**BOM (Bill of Materials)** là cách quản lý tập phiên bản dependency đã được phát hành và thử nghiệm cùng nhau. Spring Boot cung cấp BOM cho nhiều thư viện nền tảng, còn Spring Cloud cung cấp BOM cho các thành phần Cloud theo release train. Cách làm thường là:

1. Chọn một **Spring Boot version** cụ thể.
2. Đối chiếu để chọn đúng **Spring Cloud release train** được hỗ trợ.
3. Dùng dependency management của Boot và Cloud thay vì tự gắn phiên bản tùy ý cho từng starter.
4. Chỉ thêm phiên bản tường minh cho thư viện ngoài BOM (như Pact JVM, nếu chưa được BOM quản lý) sau khi kiểm tra tương thích.
5. Kiểm tra dependency **đã được giải quyết thật sự** vì dependency trực tiếp, BOM và thư viện bắc cầu có thể dẫn đến phiên bản không như dự kiến.

Ví dụ một phần cấu hình Maven để minh họa thứ tự quản lý dependency:

```xml
<properties>
    <spring-boot.version>BOOT_VERSION</spring-boot.version>
    <spring-cloud.version>CLOUD_RELEASE_TRAIN</spring-cloud.version>
    <pact-jvm.version>PACT_VERSION</pact-jvm.version>
    <maven.compiler.release>17</maven.compiler.release>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>${spring-cloud.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-contract-verifier</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>au.com.dius.pact.provider</groupId>
        <artifactId>junit5</artifactId>
        <version>${pact-jvm.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

**Lưu ý:** đây là **đoạn POM minh họa, chưa phải POM hoàn chỉnh có thể build ngay**. Các placeholder phải được thay bằng số phiên bản thực tế đã kiểm tra. Dự án còn cần Maven compiler/test plugins phù hợp, khai báo build và cấu hình ứng dụng. Nếu dự án dùng `spring-boot-starter-parent`, parent thường đã cung cấp dependency/plugin management của Boot; cần tránh cấu hình chồng chéo không cần thiết.

Trong Gradle cũng cần quản lý Spring Cloud BOM theo release train phù hợp, khóa phiên bản Spring Boot Gradle plugin và Gradle wrapper, đồng thời khai báo những dependency test cần thiết. Đừng giả định một dependency BOM sẽ tự cố định **phiên bản Maven/Gradle plugin**: BOM quản lý dependency, còn plugin sinh hợp đồng như `spring-cloud-contract-maven-plugin` hoặc plugin tương ứng trong Gradle có cách khai báo phiên bản riêng. Phiên bản plugin phải được chọn đồng bộ với Spring Cloud Contract runtime và cách tạo generated tests.

### Điều gì xảy ra khi chọn nhầm release train?

Một ứng dụng có thể compile được nhưng lúc chạy Spring context báo lỗi **Spring Cloud compatibility verifier** vì release train không hỗ trợ bản Boot đang dùng. Tắt kiểm tra bằng cấu hình `spring.cloud.compatibility-verifier.enabled=false` có thể chỉ che đi triệu chứng; nó **không làm tổ hợp thư viện trở nên tương thích**. Hướng xử lý đúng là kiểm tra bảng hỗ trợ chính thức rồi đổi về cặp Boot–Cloud phù hợp.

Lỗi dạng `NoSuchMethodError` hoặc `ClassNotFoundException` cũng có thể đến từ việc một dependency được ép lên phiên bản khác, làm runtime gọi phương thức/class không tồn tại. Khi đó cần xem dependency tree và effective dependency management, không chỉ sửa import Java cho hết lỗi biên dịch.

## 5. JUnit 4, JUnit Jupiter và JUnit Platform

Đây là ba khái niệm dễ nhầm:

- **JUnit 4** sử dụng `org.junit.Test` và cơ chế runner như `@RunWith`.
- **JUnit Jupiter** là API cùng engine cho cách viết test kiểu JUnit 5 (ví dụ `org.junit.jupiter.api.Test`, `@BeforeEach`, `@ExtendWith`).
- **JUnit Platform** là nền tảng khám phá/thực thi test engine, được Maven Surefire/Failsafe hoặc Gradle test task gọi tới khi cấu hình phù hợp.

Một test có thể **biên dịch** nhờ có Jupiter API trên classpath nhưng lại không **được chạy** nếu thiếu hoặc xung đột test engine, hoặc build tool không gọi JUnit Platform. Ngược lại, việc có Platform không tự biến test JUnit 4 thành test Jupiter. Nếu dự án cần chạy test JUnit 4 trong giai đoạn chuyển đổi, JUnit Vintage có thể được cân nhắc theo bộ phiên bản đang hỗ trợ; không thêm Vintage mặc định nếu toàn bộ test đã dùng Jupiter.

Test Pact JVM với JUnit 5 thường dùng `@TestTemplate` và extension xác minh tương tác:

```java
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;

@TestTemplate
@ExtendWith(PactVerificationInvocationContextProvider.class)
void verifyPact(PactVerificationContext context) {
    context.verifyInteraction();
}
```

Đây chỉ là đoạn phương thức trong một lớp provider verification, chưa bao gồm import Pact, `@Provider`, nguồn Pact, HTTP target và provider state. Điểm cần quan sát là **JUnit Jupiter** nhận `@TestTemplate` và `@ExtendWith`; dùng `org.junit.Test` hoặc áp dụng runner JUnit 4 cho phương thức này sẽ không có tác dụng như mong đợi. Module Pact được chọn cũng phải là module hỗ trợ **JUnit 5**, ví dụ `au.com.dius.pact.provider:junit5` với phiên bản Pact JVM đã kiểm tra.

Với Gradle, cấu hình cơ bản thường là:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("au.com.dius.pact.provider:junit5:PACT_VERSION")
}

tasks.test {
    useJUnitPlatform()
}
```

Thay `PACT_VERSION` bằng bản tương thích. Với Maven, đảm bảo phiên bản **Maven Surefire/Failsafe** hỗ trợ JUnit Platform; những dự án dùng Spring Boot parent phù hợp thường có plugin management cần thiết. Đối với test tích hợp hoặc provider verification chạy ở phase integration-test, cần kiểm tra **plugin thực thi phase đó** (ví dụ Failsafe), không chỉ Surefire của phase test.

### Dấu hiệu sai JUnit runtime

| Triệu chứng | Điểm cần kiểm tra trước |
|---|---|
| `Tests run: 0` dù có lớp test | Import `@Test`, pattern nhận diện tên test, test engine và Surefire/Gradle cấu hình |
| `No tests found` / `No matching tests found` | Filter `--tests`, JUnit Platform, engine và class discovery |
| `TestEngine with ID 'junit-jupiter' failed to discover tests` | Các phiên bản Jupiter API, engine và Platform trên test runtime classpath |
| `@ExtendWith` không được gọi | Test có thực thi bằng Jupiter không; extension Pact có đúng module/version không |
| Test chạy trong IDE nhưng CI không chạy | JDK, build wrapper, test task và dependency giữa IDE và CI có giống nhau không |

Tránh sửa bằng cách thêm hàng loạt phiên bản JUnit thủ công. `spring-boot-starter-test` và Spring Boot BOM thường đã quản lý bộ JUnit liên quan; ép riêng từng `junit-jupiter-api`, `junit-jupiter-engine` hay `junit-platform-commons` có thể tạo thêm sai lệch.

## 6. Spring Cloud Contract và Pact JVM có yêu cầu khác nhau

Hai công cụ cùng phục vụ contract testing nhưng có các thành phần build/test khác nhau:

| Công cụ | Khi chạy consumer test | Khi chạy provider test | Mối liên hệ tương thích cần kiểm tra |
|---|---|---|---|
| **Pact JVM** | Consumer dùng Pact mock server và kiểm tra HTTP client của mình; tạo Pact | Provider verification đọc Pact, chuẩn bị state và gửi request tới provider | Các module Pact JVM cùng dòng version; Java, JUnit extension và HTTP target hỗ trợ |
| **Pact Broker** | Lưu Pact kèm consumer version | Lưu verification result kèm provider version | API client/Broker tương thích, thông tin phiên bản và xác thực chính xác |
| **Spring Cloud Contract** | Consumer chạy với stub được sinh | Provider chạy generated tests từ contract DSL | Spring Cloud/Boot train, verifier, plugin sinh test, JUnit và stub artifact phù hợp |

**Pact Broker không sửa được lỗi dependency.** Nó lưu hợp đồng và kết quả tương thích API giữa các phiên bản dịch vụ, không xác nhận rằng `spring-boot-starter-test` và `pact-jvm` đã nằm trên cùng test runtime classpath.

Với Pact JVM, tránh khai báo các module consumer và provider khác dòng phiên bản mà không có lý do đã kiểm chứng. Ví dụ, consumer test dùng API JUnit 5 từ một dòng Pact JVM mới nhưng provider plugin hoặc module verifier thuộc một dòng cũ có thể khiến cách ghi/đọc Pact và hành vi xác minh không đồng nhất. Nếu kết hợp Pact với Spring Cloud Contract trong một repository, cần xem mỗi test suite chạy với dependency nào và tránh trùng thư viện phụ thuộc không cần thiết.

Với Spring Cloud Contract, **generated provider test** có thể khác cấu trúc test viết tay; nếu dùng bản verifier/plugin không tương thích, mã sinh ra có thể import annotation hoặc API không tồn tại trong JUnit/Spring Test hiện có. Khi đó hãy đối chiếu **plugin generator**, **thư viện verifier**, **template/base test** và **test engine** trước khi sửa thủ công các file generated test (chúng sẽ bị sinh lại ở build tiếp theo).

## 7. Quy trình kiểm tra thực tế trước khi viết contract test

Thay vì thêm dependency rồi thử ngẫu nhiên, làm theo thứ tự có thể truy nguyên:

**Bước 1 — Khóa thông tin môi trường.** Ghi lại JDK đang chạy build, JDK biên dịch, JDK chạy test/ứng dụng, phiên bản wrapper của Maven/Gradle và phiên bản Spring Boot. Kiểm tra Java baseline theo tài liệu Spring Boot của bản phát hành đó.

**Bước 2 — Chọn Spring Cloud release train.** Đối chiếu ma trận hỗ trợ chính thức với **đúng phiên bản Boot**; không chọn chỉ theo số năm hoặc chọn nhánh mới nhất theo cảm tính. Nếu dùng Spring Cloud Contract, xác nhận version verifier và generator thuộc tổ hợp được hỗ trợ.

**Bước 3 — Kiểm tra resolved dependency.** Xem POM hiệu lực hoặc Gradle dependency graph để biết lớp test thực sự nhận phiên bản nào. Đặc biệt chú ý `spring-core`, `spring-test`, `junit-jupiter-*`, `junit-platform-*`, `pact-*` và `spring-cloud-contract-*`.

**Bước 4 — Xác minh runner JUnit.** Đầu tiên chạy một test Jupiter đơn giản để thấy test thực sự được tìm thấy. Sau đó mới chạy consumer Pact test và provider verification. Nếu generated tests của Spring Cloud Contract dùng JUnit/Jupiter, xác nhận test engine cũng thực thi chúng.

**Bước 5 — Chạy bài kiểm thử hợp đồng trên provider thật.** Chuẩn bị provider state độc lập trong database test hoặc Testcontainers phù hợp; xác nhận request từ verifier thực sự đi tới ứng dụng Spring đang chạy và response đúng kỳ vọng.

**Bước 6 — Lặp lại trong CI.** Dùng cùng phiên bản JDK, Maven/Gradle wrapper, dependency lock/BOM và cấu hình test. Chỉ công bố Pact, kết quả verification hoặc stub sau khi các bước kiểm thử tương ứng chạy thành công.

### Một số lệnh kiểm tra bằng Maven

```powershell
# Xem JDK mà Maven đang sử dụng.
.\mvnw.cmd -version

# Xem dependency hiệu lực và các dependency bắc cầu.
.\mvnw.cmd dependency:tree

# Xem cấu hình Maven sau khi áp dụng parent và dependency management.
.\mvnw.cmd help:effective-pom

# Chạy lớp provider verification test bằng Surefire.
.\mvnw.cmd -Dtest=OrderProviderPactTest test
```

Nếu dự án cấu hình provider verification ở phase tích hợp bằng Failsafe hoặc một task khác, cần dùng đúng lệnh và quy tắc đặt tên của phase đó. Các lệnh này là **hướng dẫn để học viên tự thực hiện** trong một dự án có Maven wrapper và plugin tương ứng.

### Một số lệnh kiểm tra bằng Gradle

```powershell
# Xem JDK, Gradle wrapper và thông tin build.
.\gradlew.bat --version

# Xem dependency trên test runtime classpath.
.\gradlew.bat dependencies --configuration testRuntimeClasspath

# Chạy riêng lớp provider verification test bằng Gradle Test.
.\gradlew.bat test --tests "com.example.contract.OrderProviderPactTest"
```

Thay tên lớp bằng lớp thực tế. Nếu Spring Cloud Contract sinh ra test trong một task/source set khác, kiểm tra tên task và classpath do plugin quản lý; không mặc định mọi generated test đều thuộc task `test`.

## 8. Cách suy luận khi một bộ phiên bản không chạy được

Giả sử nhóm phát triển `order-service` bằng Spring Boot trên Java, còn `checkout-service` viết consumer test bằng Pact. Ba tình huống sau cần được xử lý khác nhau:

### Tình huống A: Biên dịch được nhưng chạy test báo `UnsupportedClassVersionError`

Khả năng cao class đã được biên dịch ở mức bytecode cao hơn JVM của test worker hoặc provider server. Hãy đối chiếu Java build/test/runtime và compiler `--release`, rồi điều chỉnh JDK hoặc target. Không có lý do sửa Pact DSL vì verifier chưa chạy đến bước đọc hợp đồng.

### Tình huống B: Spring context không khởi động do Spring Cloud compatibility verifier

Kiểm tra cặp **Spring Boot version – Spring Cloud release train** và dependency graph. Nếu không được hỗ trợ, chọn release train đúng hoặc nâng/hạ Boot theo một đường nâng cấp có kiểm chứng. Đừng coi việc tắt verifier là bằng chứng đã tương thích.

### Tình huống C: Consumer test chạy được nhưng provider verification báo không có test

Kiểm tra JUnit Platform/Jupiter, `@TestTemplate`, `@ExtendWith`, nguồn Pact, Maven Surefire/Failsafe hoặc Gradle task thực thi. Một test có Pact annotation đúng nhưng runner không discover được sẽ không tạo ra bằng chứng xác minh. Chỉ sau khi chắc chắn test thực sự được chạy mới phân tích lỗi từ Pact interaction hoặc provider state.

Bảng định tuyến lỗi:

| Lỗi quan sát | Nhóm nguyên nhân ưu tiên | Hành động phù hợp |
|---|---|---|
| `UnsupportedClassVersionError` | JDK runtime thấp hơn bytecode | Kiểm tra Java target và JVM chạy test/server |
| `NoSuchMethodError`, `ClassNotFoundException` sau nâng thư viện | Xung đột phiên bản bắc cầu, Spring/JUnit/Pact APIs | Xem resolved dependency tree và BOM |
| Spring Cloud compatibility verifier thất bại | Cloud train không hỗ trợ Boot | Đối chiếu ma trận Boot–Cloud chính thức |
| JUnit test không được discover | Engine, runner, plugin/test filter | Kiểm tra Jupiter/Platform và build task |
| Generated contract tests không biên dịch | Generator/plugin, Contract verifier, JUnit/Spring Test lệch nhau | Đồng bộ phiên bản Contract và môi trường test |
| Pact verification chạy nhưng không nhận đúng response | API/provider state hoặc hợp đồng sai | Sau khi môi trường đã chạy, mới kiểm tra interaction |
| Local chạy, CI lỗi | JDK, wrapper, test task, container image hoặc dependency cache khác | So sánh thông tin môi trường và kết quả resolve dependency |

## 9. Giữ tính tương thích khi nâng cấp và triển khai CI/CD

Một kế hoạch nâng cấp an toàn nên **phân biệt nâng cấp nền tảng với thay đổi hành vi API**. Ví dụ từ một bản Spring Boot sang bản mới hơn:

1. Ghi nhận bộ phiên bản đang chạy thành công: JDK, Boot, Cloud, Contract, JUnit, Pact JVM và wrapper.
2. Chọn JDK được bản Boot đích hỗ trợ, điều chỉnh namespace và API khi có thay đổi lớn (ví dụ quá trình chuyển từ `javax.*` sang `jakarta.*` ở thế hệ Spring Boot 3).
3. Chọn Spring Cloud release train được xác nhận phù hợp với Boot đích; cập nhật Spring Cloud Contract và plugin/test generator theo tổ hợp đó.
4. Giữ các thư viện JUnit theo dependency management nhất quán, kiểm tra runner có discover consumer/provider tests.
5. Chạy lại consumer Pact test, provider verification và generated tests của Spring Cloud Contract với **trạng thái dữ liệu cô lập**.
6. Công bố hợp đồng và kết quả xác minh với đúng version trong Pact Broker; kiểm tra khả năng triển khai bằng thông tin đã xác minh (ví dụ `can-i-deploy` khi cấu hình Broker phù hợp), hoặc xuất bản stub đúng version nếu dùng Spring Cloud Contract.

Nếu đổi từ Boot/JUnit cũ sang bộ mới nhưng API HTTP vẫn giữ nguyên, hợp đồng giữa consumer và provider **có thể vẫn tương thích**. Tuy nhiên, phải chạy lại contract tests bằng môi trường mới để tạo bằng chứng tương thích có giá trị. Ngược lại, một bộ dependency hoàn toàn tương thích có thể vẫn làm hỏng consumer nếu provider đổi field response hoặc HTTP status ngoài cam kết.

### Mẫu thông tin có thể ghi trong báo cáo CI

```text
Service: order-service
Commit/Build: <COMMIT_OR_BUILD_ID>
Build JDK: <EXACT_JDK_VERSION>
Test JVM: <EXACT_JDK_VERSION>
Spring Boot: <EXACT_VERSION>
Spring Cloud train: <EXACT_RELEASE_TRAIN>
Spring Cloud Contract: <EXACT_VERSION>
JUnit Platform/Jupiter: <RESOLVED_VERSIONS>
Pact JVM: <EXACT_VERSION>
Build wrapper: <MAVEN_OR_GRADLE_VERSION>
Consumer contract tests: PASS/FAIL
Provider verification: PASS/FAIL
Generated Contract tests: PASS/FAIL
Pact Broker publish / Stub artifact: VERSION + RESULT
```

Bảng này giúp nhóm truy nguyên nguyên nhân khi test local thành công nhưng pipeline thất bại, hoặc khi xác minh hợp đồng ở một phiên bản provider khác với phiên bản dự kiến triển khai.

## 10. Checklist trước khi bắt đầu bài Pact hoặc Spring Cloud Contract

| Câu hỏi kiểm tra | Dấu hiệu đã sẵn sàng |
|---|---|
| JDK build/test/runtime có được kiểm tra độc lập? | Biết chính xác JDK mà từng bước dùng, bytecode target tương thích |
| Boot và Cloud có khớp theo bản phát hành chính thức? | Đã chọn cặp phiên bản được hỗ trợ, không cần tắt compatibility verifier |
| Dependency và plugin có quản lý phiên bản nhất quán? | Có BOM/parent phù hợp, generator plugin cùng dòng, không ép version tùy tiện |
| JUnit test engine có chạy thật không? | Một test Jupiter mẫu được discover và chạy thành công |
| Pact JVM có module JUnit phù hợp không? | Consumer/provider modules đồng bộ và extension của JUnit đúng loại |
| Spring Cloud Contract có sinh và thực thi test/stub được không? | Generated tests hoạt động với base test, engine và fixture thực tế |
| Provider state có độc lập không? | Mỗi tương tác tự chuẩn bị dữ liệu, không phụ thuộc test trước |
| CI có tái tạo được môi trường không? | JDK, wrapper, resolved dependencies và profile được ghi rõ |
| Kết quả tương thích có gắn đúng phiên bản không? | Broker verification/stub artifact phản ánh đúng build đã chạy |

**Nguyên tắc cốt lõi:** trước hết phải chứng minh **môi trường Java/Spring/JUnit có thể chạy test một cách đáng tin cậy**, sau đó mới dùng Pact hoặc Spring Cloud Contract để chứng minh **consumer và provider có hợp đồng giao tiếp tương thích**. Tách hai lớp kiểm tra này giúp tránh chẩn đoán nhầm lỗi dependency thành lỗi API, giảm test không ổn định và tạo kết quả CI/CD có thể tin cậy khi phát hành dịch vụ độc lập.
