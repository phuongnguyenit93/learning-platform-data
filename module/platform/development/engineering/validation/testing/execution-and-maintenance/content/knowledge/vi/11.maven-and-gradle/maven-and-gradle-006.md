# Quản lý classpath, test engine và dependency runtime

Một test có thể biên dịch thành công nhưng không được chạy, không được JUnit nhận diện hoặc thất bại ngay khi khởi tạo vì thiếu thư viện runtime. Những lỗi này thường bắt nguồn từ cách Maven hoặc Gradle tạo classpath, cách JUnit Platform tìm test engine và cách các dependency được chọn phiên bản. Muốn kết quả kiểm thử ổn định, cần hiểu thành phần nào cần ở compile time, thành phần nào cần ở runtime và build plugin chịu trách nhiệm khởi chạy test ra sao.

Trong vận hành test suite, classpath và dependency runtime là một phần của cấu hình lần chạy. Chúng ảnh hưởng trực tiếp tới test discovery, khả năng tương thích giữa JUnit API và engine, việc chạy test tích hợp và sự khác biệt giữa IDE với CI. Bài này trình bày cách quản lý các lớp đó trong Maven và Gradle, cách chẩn đoán khi test không được phát hiện và cách giữ môi trường thực thi có thể tái lập.

## 1. Phân biệt compile classpath và runtime classpath

Classpath là danh sách thư mục và thư viện mà trình biên dịch hoặc JVM dùng để tìm class và resource. Trong dự án Java có test, cần phân biệt ít nhất các phạm vi sau:

| Phạm vi | Thành phần thường có | Mục đích |
|---|---|---|
| Main compile classpath | Source code ứng dụng và dependency cần để biên dịch mã chính. | Biên dịch `src/main/java`. |
| Main runtime classpath | Class đã biên dịch và dependency cần khi chạy ứng dụng. | Chạy ứng dụng ngoài môi trường test. |
| Test compile classpath | Main output, test source và thư viện API cần để biên dịch test. | Biên dịch `src/test/java`, ví dụ nhận diện `@Test` và assertion API. |
| Test runtime classpath | Main output, test output và thư viện cần khi thực thi test. | Chạy test, nạp test engine, extension và dependency runtime. |
| Build plugin runtime | Thư viện riêng mà Maven plugin hoặc Gradle plugin cần để thực hiện nhiệm vụ build. | Điều phối test, compiler, report và tích hợp với JUnit Platform. |

Một thư viện có thể cần ở nhiều phạm vi, nhưng vai trò của nó khác nhau. Ví dụ, `junit-jupiter-api` cần khi biên dịch test dùng annotation và assertion; `junit-jupiter-engine` cần khi JUnit Platform thực thi test Jupiter. Test engine có mặt trong test runtime không có nghĩa API cũng tự động có ở test compile classpath nếu dependency được khai báo sai.

### 1.1. API, engine và launcher là các thành phần khác nhau

JUnit 5 sử dụng JUnit Platform làm nền tảng để khám phá và chạy test. Các thành phần quan trọng gồm:

| Thành phần | Vai trò | Khi nào cần |
|---|---|---|
| `junit-jupiter-api` | Annotation, assertion và interface extension dùng trong source test. | Test compile classpath. |
| `junit-jupiter-engine` | Engine thực thi test viết theo JUnit Jupiter. | Test runtime classpath. |
| `junit-jupiter-params` | Hỗ trợ `@ParameterizedTest` và nguồn tham số. | Khi test sử dụng parameterized tests; thường được đưa vào qua aggregate dependency `junit-jupiter`. |
| `junit-platform-engine` | API chung để một test engine tích hợp với JUnit Platform. | Runtime của engine tương ứng. |
| `junit-platform-launcher` | API và cơ chế khởi chạy test thông qua JUnit Platform Launcher. | Khi build tool, IDE hoặc công cụ khác sử dụng Launcher API; quản lý phiên bản đồng bộ với Platform. |
| `junit-vintage-engine` | Cho phép JUnit Platform chạy test JUnit 3/4 cũ. | Khi dự án còn test JUnit 4 hoặc JUnit 3 tương thích và muốn chạy qua Platform. |

`junit-jupiter` là dependency tổng hợp thường dùng cho test Jupiter; nó đưa các module Jupiter cần thiết vào dependency graph. Nếu khai báo riêng từng module, phải bảo đảm API có ở compile classpath và engine có ở runtime classpath.

Không nhầm test engine với Maven Surefire hoặc Gradle Test task. Build tool plugin/task điều phối tiến trình test; engine hiểu mô hình test cụ thể và thực thi test được phát hiện. JUnit Platform kết nối các engine với cơ chế discovery/launcher.

## 2. Test discovery diễn ra như thế nào?

Một test method chỉ được thực thi khi nhiều điều kiện cùng đúng:

1. Source test được biên dịch thành công.
2. Test class nằm trong output/classpath mà build tool quét.
3. Tên class và cấu hình include/exclude phù hợp với bộ lọc của build tool.
4. Test engine tương ứng có trên test runtime classpath và được phát hiện.
5. Engine nhận diện annotation hoặc cấu trúc test trong class.
6. Không có tag filter, method filter hoặc điều kiện môi trường loại test khỏi lần chạy.

Ví dụ, class có `@Test` của JUnit Jupiter nhưng chỉ có `junit-jupiter-api` mà không có `junit-jupiter-engine` có thể biên dịch được nhưng không có engine để thực thi. Ngược lại, engine có mặt nhưng API không có ở test compile classpath thì source dùng `@Test` có thể không biên dịch.

### 2.1. Cơ chế phát hiện engine

JUnit Platform tìm các implementation của `TestEngine` trên runtime path thông qua cơ chế service loading của Java. Các engine được đóng gói để Platform có thể phát hiện và đăng ký. Khi chạy, Platform yêu cầu engine khám phá test trong các selector và filter được cung cấp.

Do đó, chỉ thêm thư viện API chưa đủ. Cần kiểm tra engine thực sự nằm trong `testRuntimeClasspath` hoặc test classpath mà Maven Surefire/Failsafe sử dụng. Nếu có nhiều engine, ví dụ Jupiter và Vintage, cả hai có thể cùng phát hiện test thuộc phạm vi của mình.

### 2.2. Phân biệt lỗi compile với lỗi discovery

| Triệu chứng | Lớp có thể gặp lỗi | Hướng kiểm tra đầu tiên |
|---|---|---|
| Không biên dịch được `@Test` hoặc assertion | Test compile classpath thiếu JUnit API hoặc sai version. | Kiểm tra dependency compile của test và dependency tree. |
| Test compile thành công nhưng không có test được chạy | Engine thiếu, provider không đúng, tên class không khớp hoặc filter loại test. | Kiểm tra test runtime classpath, cấu hình runner và test naming. |
| Test được phát hiện nhưng lỗi `NoClassDefFoundError` | Runtime thiếu class hoặc dependency bắc cầu. | Xem test runtime dependency graph và classloader. |
| `NoSuchMethodError` hoặc `NoSuchFieldError` | Các module JUnit/Platform không tương thích phiên bản. | Tìm nhiều phiên bản API, engine, commons, launcher trong dependency graph. |
| JUnit 4 test không được chạy qua Platform | Chưa có Vintage engine hoặc test đang dùng runner/cấu hình cũ. | Kiểm tra JUnit 4 dependency và `junit-vintage-engine`. |
| IDE chạy được nhưng Maven/Gradle không chạy | IDE và build tool có runtime classpath, engine hoặc filter khác nhau. | So sánh dependency, plugin/task config và lệnh chạy. |

## 3. Quản lý dependency JUnit có phiên bản đồng bộ

Các module của JUnit Jupiter và JUnit Platform được phát hành theo các phiên bản có quan hệ tương thích. Nếu dự án khai báo mỗi module một version khác nhau, lỗi có thể chỉ xuất hiện khi engine được nạp hoặc khi extension được gọi.

### 3.1. Dùng JUnit BOM để đồng bộ phiên bản

JUnit BOM quản lý phiên bản của các module thuộc JUnit. Maven có thể import BOM trong `dependencyManagement`; Gradle có thể dùng BOM như một platform. Khi đó, dependency module không cần lặp lại version ở từng dòng.

Nguyên tắc:

- Chọn một phiên bản JUnit được dự án hỗ trợ và quản lý tập trung.
- Đồng bộ Jupiter API, engine, params, Vintage và Platform artifacts theo BOM tương ứng.
- Không ghi đè riêng `junit-platform-engine`, `junit-platform-commons` hoặc launcher sang version khác nếu chưa xác minh tương thích.
- Nâng cấp JUnit và build plugin có kiểm soát, sau đó chạy test suite đại diện trong CI.

Các version dạng `5.x.y` trong ví dụ dưới đây là chỗ giữ chỗ; thay bằng version cụ thể đã được dự án phê duyệt. Không commit placeholder vào build file đang dùng để chạy thật.

### 3.2. Tránh khai báo trùng và dependency cũ

Không cần đồng thời khai báo aggregate `junit-jupiter` và mọi module Jupiter riêng lẻ nếu không có lý do cụ thể. Tránh thêm provider cũ hoặc dependency thử nghiệm chỉ để làm test discovery hoạt động mà chưa xác định nguyên nhân.

Nếu cần loại một dependency bắc cầu gây xung đột, hãy dùng exclusion có mục tiêu và ghi rõ lý do. Sau khi exclusion, xác minh classpath vẫn có đủ API, engine và các module Platform cần thiết.

## 4. Cấu hình Maven cho JUnit Jupiter

Maven quản lý dependency của project trong `dependencies`, còn plugin thực thi test được cấu hình trong `build/plugins` hoặc `pluginManagement`. Dependency JUnit và Maven Surefire có vai trò khác nhau: dependency cung cấp API/engine cho test; plugin điều phối việc chạy test.

### 4.1. Khai báo BOM và dependency test

Ví dụ cấu trúc `pom.xml`:

```xml
<properties>
    <junit.version>5.x.y</junit.version>
    <maven.surefire.version>3.x.y</maven.surefire.version>
    <maven.failsafe.version>3.x.y</maven.failsafe.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>${junit.version}</version>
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
</dependencies>
```

`scope` là `test` vì JUnit chỉ cần cho mã kiểm thử. Dependency này có mặt trong test compile và test runtime classpath, nhưng không trở thành dependency runtime của ứng dụng được đóng gói để triển khai.

Nếu dự án chỉ muốn khai báo API và engine riêng, có thể dùng `junit-jupiter-api` với scope `test` và `junit-jupiter-engine` với scope `test`. Khi đó, cần bảo đảm cả hai được quản lý cùng BOM. Với đa số dự án Jupiter mới, aggregate dependency dễ duy trì hơn.

### 4.2. Cấu hình Maven Surefire Plugin

Surefire chạy unit test trong Maven lifecycle, thông thường ở phase `test`. Nên pin version plugin trong build để local và CI không phụ thuộc vào version mặc định được chọn gián tiếp.

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>${maven.surefire.version}</version>
        </plugin>
    </plugins>
</build>
```

Với Surefire hiện đại có hỗ trợ JUnit Platform, plugin có thể sử dụng Platform provider khi engine phù hợp xuất hiện trên test classpath. Tránh thêm `junit-platform-surefire-provider` cũ một cách máy móc; trước tiên kiểm tra version Surefire và dependency graph.

### 4.3. Chạy unit test và chọn test cụ thể

```bash
# Chạy unit test qua phase test
mvn test

# Chạy một test class theo tên
mvn -Dtest=PaymentServiceTest test

# Chạy một method nếu provider và plugin version hỗ trợ cú pháp này
mvn -Dtest=PaymentServiceTest#createsPayment test
```

Surefire áp dụng quy tắc include/exclude để chọn class test. Tên class không khớp pattern mặc định, package bị loại hoặc cấu hình filter có thể khiến class không được chạy dù engine đã có.

### 4.4. Dùng Failsafe cho integration test

Maven Failsafe được thiết kế để chạy integration test trong các phase `integration-test` và `verify`. Cấu hình cơ bản:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>${maven.failsafe.version}</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Failsafe dùng naming convention mặc định như `IT*.java`, `*IT.java` và `*ITCase.java` để chọn integration test; có thể tùy chỉnh include/exclude theo quy ước dự án. Surefire và Failsafe có thể cùng sử dụng JUnit Platform nếu dependency và plugin được cấu hình tương thích.

Chạy integration test bằng:

```bash
mvn verify
```

Không nên chỉ gọi `mvn integration-test` như lệnh kết thúc pipeline. Phase `verify` chạy các bước sau integration test, gồm kiểm tra kết quả và teardown được gắn ở những phase tương ứng. Dùng `verify` giúp Maven hoàn tất lifecycle tích hợp theo đúng trình tự.

## 5. Cấu hình Gradle cho JUnit Jupiter

Gradle tách dependency theo configuration. Với test source set mặc định, các configuration quan trọng gồm `testImplementation`, `testCompileOnly`, `testRuntimeOnly` và `testAnnotationProcessor`.

### 5.1. Khai báo dependency và bật JUnit Platform

Ví dụ với Gradle Kotlin DSL (`build.gradle.kts`):

```kotlin
val junitVersion = "5.x.y" // Thay bằng version được dự án phê duyệt

dependencies {
    testImplementation(platform("org.junit:junit-bom:$junitVersion"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
```

Với Groovy DSL (`build.gradle`):

```groovy
def junitVersion = '5.x.y' // Thay bằng version được dự án phê duyệt

dependencies {
    testImplementation platform("org.junit:junit-bom:$junitVersion")
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

test {
    useJUnitPlatform()
}
```

`useJUnitPlatform()` cấu hình Gradle Test task dùng JUnit Platform để discovery và thực thi. Nó không tự thêm Jupiter engine nếu dependency graph chưa có engine. Aggregate dependency `junit-jupiter` đưa API và engine cần thiết vào; `junit-platform-launcher` cung cấp Launcher API cho tooling sử dụng launcher. Giữ các module Platform/Jupiter đồng bộ bằng BOM.

### 5.2. Khai báo API và engine riêng

Nếu dự án không dùng aggregate dependency, có thể khai báo rõ vai trò:

```kotlin
dependencies {
    testImplementation(platform("org.junit:junit-bom:$junitVersion"))
    testImplementation("org.junit.jupiter:junit-jupiter-api")
    testRuntimeOnly("org.junit.jupiter:junit-jupiter-engine")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}
```

API nằm trong test compile classpath; engine nằm trong test runtime classpath. Cách khai báo này giúp nhìn thấy ranh giới rõ hơn, nhưng cần nhớ thêm `junit-jupiter-params` nếu test sử dụng parameterized tests và không khai báo aggregate dependency.

### 5.3. Chạy test và xem dependency graph

```bash
# Chạy test task mặc định
./gradlew test

# Chạy một class cụ thể
./gradlew test --tests 'com.example.PaymentServiceTest'

# Xem dependency runtime của test
./gradlew dependencies --configuration testRuntimeClasspath

# Tìm nguồn version của một dependency
./gradlew dependencyInsight \
  --dependency junit-platform-engine \
  --configuration testRuntimeClasspath
```

Với multi-project build, chạy task ở đúng module, ví dụ `./gradlew :payments:test`. Mỗi module có thể có test source set và dependency configuration riêng; dependency khai báo ở root không nhất thiết tự động xuất hiện trong mọi module nếu không được áp dụng qua convention plugin hoặc cấu hình chung.

## 6. Chạy đồng thời JUnit 4 và JUnit Jupiter

Một dự án có thể đang chuyển dần từ JUnit 4 sang JUnit Jupiter. JUnit Platform có thể chạy cả hai mô hình thông qua các engine tương ứng:

- Jupiter engine cho test dùng `org.junit.jupiter.api.Test`.
- Vintage engine cho test JUnit 3/4 tương thích.

Ví dụ với Maven, thêm JUnit 4 và Vintage engine cùng BOM:

```xml
<dependency>
    <groupId>junit</groupId>
    <artifactId>junit</artifactId>
    <version>4.13.2</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.junit.vintage</groupId>
    <artifactId>junit-vintage-engine</artifactId>
    <scope>test</scope>
</dependency>
```

Trong Gradle, dùng `testImplementation("junit:junit:4.13.2")` và `testRuntimeOnly("org.junit.vintage:junit-vintage-engine")`, đồng thời giữ Vintage engine cùng version family do JUnit BOM quản lý.

Không thêm Vintage nếu dự án không còn test JUnit 4/3. Mỗi engine bổ sung làm tăng bề mặt discovery và có thể khiến một test được thực thi bởi engine khác với dự kiến nếu source trộn annotation hoặc runner không nhất quán.

Khi chuyển đổi:

1. Xác định test class nào dùng JUnit 4 và class nào dùng Jupiter.
2. Giữ dependency JUnit 4 chỉ trong test scope/configuration.
3. Thêm Vintage engine trong giai đoạn còn test cũ.
4. Chạy và thống kê test theo engine để biết phạm vi đã chuyển đổi.
5. Gỡ Vintage sau khi test JUnit 4 cuối cùng đã được chuyển hoặc loại bỏ.

## 7. Phân biệt dependency của project với dependency của build plugin

Maven plugin có classloader và dependency riêng. Dependency trong project `dependencies` không phải cách chung để bổ sung thư viện cho nội bộ Surefire plugin; tương tự, khai báo plugin trong `build/plugins` không làm API JUnit tự động có trên test source compile classpath.

| Nhu cầu | Nơi cấu hình |
|---|---|
| Test source dùng `@Test`, assertion và extension API | Project test dependency (`scope=test` trong Maven, `testImplementation` trong Gradle). |
| JUnit engine thực thi test | Test runtime dependency (`scope=test`, `testRuntimeOnly` hoặc aggregate dependency). |
| Maven Surefire/Failsafe hoặc Gradle Test task | Build plugin/task configuration. |
| Một thư viện chỉ phục vụ riêng cho plugin | Plugin dependency/configuration của build tool, theo tài liệu plugin. |
| Annotation processor chỉ chạy khi biên dịch test | Test annotation processor configuration tương ứng. |

Không thêm JUnit API vào dependency runtime của ứng dụng chỉ để làm test chạy. Cũng không thêm thư viện của plugin vào project runtime nếu code ứng dụng không sử dụng thư viện đó.

## 8. Quản lý dependency trong dự án nhiều module

Trong multi-module build, module test có thể dùng một tập dependency khác module ứng dụng. Nếu mỗi module khai báo version JUnit riêng, một module có thể chạy được trong khi module khác gặp lỗi engine hoặc launcher.

### 8.1. Maven multi-module

Đặt version JUnit và plugin trong parent `dependencyManagement`/`pluginManagement`, sau đó để các module con khai báo dependency cần dùng mà không lặp version. Lưu ý `pluginManagement` chỉ quản lý cấu hình mặc định cho plugin; nếu plugin không được kích hoạt theo lifecycle hoặc không được khai báo nơi cần thiết, chỉ đặt trong `pluginManagement` không đồng nghĩa plugin chắc chắn chạy theo ý muốn.

### 8.2. Gradle multi-project

Dùng version catalog, convention plugin hoặc cấu hình dependency chung để các module có cùng baseline. Không giả định mọi subproject tự động nhận `useJUnitPlatform()` chỉ vì root project đã cấu hình task `test`; cần kiểm tra plugin và task của từng subproject.

### 8.3. Kiểm tra module thực sự chạy

Khi một module không phát hiện test, chạy lệnh ở đúng module và xem cấu hình riêng:

```bash
# Maven: chạy một module và các dependency cần thiết
mvn -pl payments -am test

# Gradle: chạy test của đúng subproject
./gradlew :payments:test
```

Đối chiếu dependency graph và test runtime classpath của chính module đó. Tránh sửa dependency ở root chỉ dựa trên kết quả của một module khác.

## 9. Classpath và Java Module Path

Phần lớn dự án Java test chạy trên classpath truyền thống. Dự án sử dụng Java Platform Module System (JPMS) có thể chạy test trên module path hoặc kết hợp module path với classpath tùy compiler và build plugin.

Khi bật module path, cần kiểm tra:

- Module descriptor có khai báo `requires` phù hợp cho API được test sử dụng.
- Module test và engine được đặt đúng vị trí theo cấu hình của build tool.
- Các package cần reflection được mở đúng phạm vi nếu framework cần truy cập.
- Không có split package hoặc module name xung đột.
- Maven Surefire/Failsafe hoặc Gradle test task được cấu hình phù hợp với modular test runtime.

Không bật module path chỉ để xử lý lỗi thiếu class. Trước tiên xác định dependency có mặt trong classpath hay không; chuyển sang module path là thay đổi mô hình nạp class và cần kiểm tra riêng.

## 10. Chẩn đoán dependency và test engine

### 10.1. Maven dependency tree

```bash
# Xem dependency ở phạm vi test
mvn dependency:tree -Dscope=test

# Xem dependency JUnit cụ thể
mvn dependency:tree -Dscope=test -Dincludes=org.junit.jupiter:*,org.junit.platform:*

# Xem POM hiệu lực sau khi kế thừa và profile được áp dụng
mvn help:effective-pom
```

Tìm các dấu hiệu:

- Có `junit-jupiter-api` nhưng không có `junit-jupiter-engine`.
- Có nhiều version của `junit-platform-engine`, `junit-platform-commons` hoặc Jupiter modules.
- Dependency bị exclude ngoài dự kiến.
- Scope không phù hợp, ví dụ JUnit chỉ nằm ở profile không được kích hoạt.
- Module con không kế thừa dependency hoặc plugin như dự kiến.

### 10.2. Gradle dependency insight

```bash
# Xem toàn bộ test runtime dependency
./gradlew dependencies --configuration testRuntimeClasspath

# Xem version được chọn và nguồn yêu cầu
./gradlew dependencyInsight \
  --dependency junit-jupiter-engine \
  --configuration testRuntimeClasspath

# Xem launcher được chọn
./gradlew dependencyInsight \
  --dependency junit-platform-launcher \
  --configuration testRuntimeClasspath
```

Gradle có thể chọn một version theo quy tắc conflict resolution, constraint, platform hoặc resolution rule. Version được chọn không nhất thiết là version mà một dependency khai báo trực tiếp. Dùng `dependencyInsight` để biết thành phần nào yêu cầu version đó.

### 10.3. Kiểm tra log thực thi

Nếu dependency graph đúng nhưng test vẫn không chạy, xem log Surefire/Failsafe hoặc Gradle Test task để xác định:

- Provider/Platform nào được dùng.
- Test class nào được quét và class nào bị filter.
- Engine nào được phát hiện.
- Test nào bị bỏ qua do tag, condition hoặc assumption.
- Classloader hoặc runtime exception xảy ra ở bước nào.

Chỉ bật log debug (`mvn -X`, Gradle `--debug`) khi cần. Log debug có thể rất lớn và đôi khi chứa đường dẫn, biến cấu hình hoặc thông tin nội bộ; cần rà soát trước khi chia sẻ.

## 11. Các lỗi phổ biến và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| `package org.junit.jupiter.api does not exist` | Thiếu API trong test compile classpath hoặc dependency scope/profile sai. | Thêm `junit-jupiter` hoặc API dependency vào test scope/configuration; kiểm tra profile và module. |
| `No tests were found` | Thiếu engine, filter sai, tên class không khớp hoặc test không dùng annotation được engine nhận diện. | Kiểm tra runtime engine, include/exclude, test source set và log discovery. |
| Test JUnit 4 không chạy khi dùng Platform | Thiếu Vintage engine. | Thêm Vintage trong giai đoạn chuyển đổi hoặc giữ runner phù hợp. |
| `NoClassDefFoundError` | Dependency runtime thiếu hoặc bị loại khỏi classpath. | Kiểm tra `testRuntimeClasspath`/Maven test dependency tree. |
| `NoSuchMethodError` | API và implementation khác version hoặc extension không tương thích. | Đồng bộ bằng BOM/platform; kiểm tra dependency được chọn. |
| `ClassNotFoundException` chỉ trong CI | Runtime classpath hoặc profile CI khác local. | So sánh dependency graph, JDK, plugin version và biến build. |
| Surefire không nhận test | Plugin quá cũ, provider không phù hợp hoặc include pattern loại test. | Pin version Surefire tương thích và xem log provider/discovery. |
| `mvn test` không chạy integration test | Integration test được gắn vào Failsafe ở phase sau. | Chạy `mvn verify` và kiểm tra Failsafe execution. |
| Gradle test task chạy nhưng không tìm thấy Jupiter test | Chưa bật `useJUnitPlatform()` hoặc thiếu engine. | Cấu hình `useJUnitPlatform()` và dependency runtime. |
| Test chạy hai lần | Hai engine hoặc hai task cùng chọn một test, hay cấu hình include chồng lấp. | Kiểm tra engine, Surefire/Failsafe, Gradle task và test filters. |
| IDE chạy được nhưng command line thất bại | IDE tự cung cấp runner/launcher hoặc classpath khác. | Chạy qua Maven/Gradle wrapper và đồng bộ cấu hình runtime. |

Không thêm dependency ngẫu nhiên để thử cho đến khi test chạy. Trước tiên phân loại lỗi là compile, discovery, engine, class loading, filter hay test execution; sau đó sửa đúng lớp cấu hình.

## 12. Giữ kết quả tái lập giữa máy phát triển và CI

Một test run có thể khác nhau giữa IDE, máy lập trình viên và runner CI nếu JDK, build tool, plugin hoặc dependency graph khác nhau.

### 12.1. Pin phiên bản công cụ

- Dùng Maven Wrapper (`mvnw`) hoặc Gradle Wrapper (`gradlew`) để thống nhất build tool version.
- Pin Maven Surefire/Failsafe plugin version.
- Khóa version JUnit bằng BOM hoặc version catalog.
- Dùng JDK được dự án hỗ trợ và ghi nhận version thực tế trong pipeline.
- Tránh dùng version động như `latest.release` cho dependency test quan trọng.

### 12.2. Ghi nhận runtime test

Mỗi test run nên lưu các thông tin không nhạy cảm:

- JDK vendor/version.
- Maven/Gradle wrapper version.
- Surefire/Failsafe hoặc Gradle plugin/task configuration revision.
- JUnit Jupiter, Platform và Vintage versions được chọn.
- Module/subproject và test filters.
- Test engine được sử dụng và kết quả discovery summary.
- Commit SHA và build artifact ID.

Không dump toàn bộ environment hoặc secret vào log. Chỉ lưu các trường đã được duyệt và cần thiết để giải thích điều kiện thực thi.

### 12.3. Kiểm tra sau khi nâng cấp

Khi nâng JDK, Maven/Gradle, JUnit hoặc plugin:

1. Xem release notes và yêu cầu tương thích của các thành phần liên quan.
2. Kiểm tra dependency graph và version được chọn.
3. Chạy một test Jupiter đại diện và test JUnit 4 nếu còn Vintage.
4. Chạy unit test và integration test qua đúng lifecycle.
5. So sánh test discovery count, skipped count và failure report với baseline.
6. Kiểm tra local wrapper và CI dùng cùng cấu hình.

Nếu số lượng test được phát hiện thay đổi, xác định nguyên nhân trước khi chấp nhận build xanh. Một pipeline pass nhưng bỏ sót test do engine/filter sai vẫn là kết quả không đáng tin cậy.

## 13. Ví dụ quy trình chẩn đoán một test không được chạy

Giả sử `PaymentServiceTest` biên dịch thành công trong Gradle nhưng `./gradlew test --tests 'com.example.PaymentServiceTest'` báo không tìm thấy test.

Thực hiện theo thứ tự:

1. Xác nhận class nằm trong `src/test/java` hoặc test source set đang được task sử dụng.
2. Xác nhận method dùng annotation `org.junit.jupiter.api.Test`, không import nhầm annotation khác.
3. Xem `testRuntimeClasspath` và xác nhận có `junit-jupiter-engine`.
4. Xác nhận task `test` gọi `useJUnitPlatform()`.
5. Dùng `dependencyInsight` kiểm tra engine, launcher và các version Platform được chọn.
6. Xem log `--info` để biết test filter và engine discovery.
7. Chạy test qua Gradle wrapper trong local và CI để so sánh cùng một đường thực thi.

Nếu class dùng JUnit 4, xác nhận Vintage engine có mặt. Nếu test được chọn qua Failsafe, không dùng lệnh Surefire `mvn test` để kết luận integration test bị mất; chạy `mvn verify` và kiểm tra naming convention của Failsafe.

## 14. Checklist review Maven/Gradle test runtime

### Dependency và classpath

- [ ] Test compile classpath có API mà source test sử dụng.
- [ ] Test runtime classpath có đúng engine cho framework test.
- [ ] Launcher có mặt khi tooling cần Launcher API.
- [ ] JUnit Jupiter, Platform, Vintage và launcher được quản lý phiên bản đồng bộ.
- [ ] Dependency test không bị đưa vào runtime package của ứng dụng.
- [ ] Exclusion và dependency override có lý do và được kiểm tra lại.

### Maven

- [ ] JUnit dependency dùng scope `test`.
- [ ] Surefire plugin được pin version và cấu hình phù hợp với JUnit Platform.
- [ ] Integration test dùng Failsafe với goals `integration-test` và `verify`.
- [ ] Test naming/include/exclude khớp quy ước.
- [ ] Parent POM, profile và module con tạo ra dependency/plugin configuration đúng.

### Gradle

- [ ] Test task gọi `useJUnitPlatform()` khi dùng JUnit Platform.
- [ ] API và engine nằm trong đúng `testImplementation`/`testRuntimeOnly` configuration.
- [ ] `testRuntimeClasspath` được kiểm tra khi discovery hoặc class loading lỗi.
- [ ] Multi-project subproject áp dụng đúng plugin và test configuration.
- [ ] Version catalog/platform không tạo ra version lệch giữa các module.

### CI và khả năng truy vết

- [ ] Maven/Gradle Wrapper và JDK version được pin.
- [ ] CI dùng cùng lệnh build và profile như hướng dẫn dự án.
- [ ] Log có discovery summary, engine/version và test counts cần thiết.
- [ ] Có kiểm tra sau nâng cấp dependency/plugin.
- [ ] Không có test bị bỏ qua ngoài dự kiến do filter hoặc thiếu engine.

## 15. Duy trì classpath và engine trong vòng đời test suite

Classpath và dependency runtime cần được xem là một phần của test infrastructure. Khi thêm test framework, extension, report plugin hoặc engine mới, review cả dependency compile, runtime và plugin configuration. Khi bỏ framework cũ, gỡ engine tương ứng và kiểm tra lại số lượng test được phát hiện.

Theo dõi các dấu hiệu như số test giảm bất thường, test bị discovery bởi engine ngoài dự kiến, dependency graph xuất hiện nhiều version hoặc lỗi chỉ xảy ra trên CI. Lưu lại cấu hình và version đã dùng để có thể so sánh giữa các lần chạy.

Maven và Gradle đều có thể chạy JUnit Jupiter ổn định khi project dependency, test engine và build runner được cấu hình đúng vai trò. Việc phân biệt classpath biên dịch với classpath thực thi, quản lý version bằng BOM/platform và kiểm tra discovery theo từng lớp giúp nhóm tìm đúng nguyên nhân khi test không chạy, đồng thời giữ kết quả có thể tái lập trong CI/CD.
