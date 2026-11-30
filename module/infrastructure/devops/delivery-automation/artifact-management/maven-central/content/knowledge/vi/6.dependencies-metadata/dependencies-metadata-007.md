# Tránh đưa phụ thuộc chỉ dùng cho kiểm thử hoặc build vào hợp đồng người dùng

Một thư viện JVM sau khi phát hành lên Maven Central không chỉ có tệp `.jar`. Bản phát hành còn kèm **POM và metadata mô tả các thư viện khác cần dùng**. Maven, Gradle và công cụ build của người tiêu dùng đọc metadata này để tìm các dependency cần tải. Nếu khai báo sai phạm vi, một thư viện kiểm thử như JUnit, công cụ tạo mã hoặc plugin build có thể bị yêu cầu tải trong dự án của người dùng, dù mã nguồn sản phẩm hoàn toàn không sử dụng nó.

Ví dụ: nhóm phát triển thư viện `com.example.libs:invoice-client:1.4.0` dùng JUnit để test, Jackson để xử lý dữ liệu, và một plugin để ký artifact trước khi phát hành. **Jackson có thể là dependency của sản phẩm; JUnit và plugin ký chỉ phục vụ việc xây dựng/phát hành.** Cần phân biệt rõ từng vai trò để POM, Gradle Module Metadata và đồ thị phụ thuộc phía người tiêu dùng phản ánh đúng yêu cầu chạy thư viện.

Bài học này thuộc mạch **Phụ thuộc và siêu dữ liệu** của quy trình xuất bản thư viện JVM lên Maven Central. Mục tiêu là biết phân loại dependency ngay từ mã build, đọc metadata đã tạo, và kiểm chứng bằng một dự án consumer mới trong CI.

## 1. “Hợp đồng phụ thuộc của người dùng” là gì?

Với một thư viện đã phát hành, hợp đồng phụ thuộc thể hiện những gì **người tiêu dùng thực sự cần** để biên dịch, chạy và tích hợp thư viện đó. Nó có hai tầng:

- **Hợp đồng API:** những kiểu dữ liệu, lớp, phương thức và annotation xuất hiện trong giao diện công khai. Consumer có thể cần chúng trên **compile classpath**.
- **Hợp đồng runtime:** những thư viện mà bytecode của bản phát hành cần khi chạy, kể cả khi chúng chỉ được dùng bên trong implementation.

Bên cạnh đó còn có **phụ thuộc nội bộ của quá trình phát triển**: framework kiểm thử, test runner, code coverage, lint, formatter, annotation processor, plugin Maven/Gradle, công cụ ký artifact hoặc tạo tài liệu. Những thành phần này phục vụ **quá trình tạo JAR**, không mặc nhiên trở thành dependency của người dùng.

| Vai trò thực tế | Ví dụ | Nơi cần xuất hiện | Có nên buộc consumer tải theo mặc định? |
| --- | --- | --- | --- |
| Kiểu dùng trong public API | `com.fasterxml.jackson.databind.JsonNode` xuất hiện trong chữ ký phương thức | Compile classpath của consumer | **Có**, nếu API công khai phụ thuộc vào kiểu đó |
| Thư viện được implementation sử dụng khi chạy | Bộ xử lý JSON được gọi trong code nội bộ | Runtime classpath của consumer | **Có**, trừ khi được đóng gói/đảm bảo bằng cơ chế khác |
| Framework viết unit test | JUnit Jupiter, Mockito | Test compile/runtime của thư viện | **Không** |
| Runner/engine phục vụ test | JUnit Platform launcher, test runtime logging backend | Test runtime của thư viện | **Không** |
| Annotation processor | Một processor chạy lúc compile để sinh mã | Processor classpath của build | **Không**, trừ runtime được sinh ra thực sự cần dependency riêng |
| Công cụ build/phát hành | Maven Compiler Plugin, Gradle plugin, plugin ký GPG | Build logic/plugin classpath | **Không** |
| API do môi trường chạy cung cấp | Servlet API ở ứng dụng được triển khai vào servlet container | Compile của thư viện, runtime do host cung cấp | **Không tải kèm từ thư viện**, nhưng phải ghi rõ yêu cầu host |

Hãy xem sự khác biệt giữa **“có mặt trong POM”** và **“bị kéo vào đồ thị phụ thuộc của consumer”**. Ví dụ Maven có thể ghi dependency JUnit với `<scope>test</scope>` trong POM đã publish; bản ghi đó vẫn nhìn thấy khi mở POM, nhưng không phải dependency bắc cầu trên classpath ứng dụng tiêu thụ.

## 2. Maven: scope quyết định khả năng lan truyền

Một khai báo dependency Maven có thể có `scope`, `optional` và các thuộc tính khác. Scope giúp Maven biết artifact được dùng ở giai đoạn nào và cách nó đi qua quan hệ phụ thuộc bắc cầu.

| Maven scope | Dùng khi build thư viện | Truyền sang consumer? | Cách dùng phù hợp |
| --- | --- | --- | --- |
| `compile` (mặc định) | Compile, test, runtime của producer | Thường là dependency bắc cầu phục vụ compile/runtime | Thư viện thực sự cần để biên dịch và chạy mã sản phẩm |
| `runtime` | Test/runtime, không nằm trên compile classpath của producer | Có ở runtime của consumer | Thành phần chỉ cần khi chạy, không cần để compile producer |
| `test` | Compile/chạy kiểm thử của producer | **Không** bắc cầu tới consumer | JUnit, Mockito, AssertJ, bộ fixture chỉ dùng test |
| `provided` | Compile/test của producer; môi trường chạy có trách nhiệm cung cấp | **Không** bắc cầu như dependency thông thường | Servlet API, API do application server/host cung cấp |
| `system` | Phụ thuộc đường dẫn file nội bộ cố định | Không nên dùng cho xuất bản thư viện | Tránh sử dụng vì không tái tạo được ở máy khác |
| `import` | Dùng với POM trong `dependencyManagement` | Không phải dependency runtime thông thường | Nhập BOM để quản lý phiên bản |

**Không phải cứ thấy “chỉ sử dụng trong nội bộ code” là chọn `test` hoặc `runtime`.** Nếu mã nguồn `src/main/java` cần một thư viện để compile, một dự án Maven thường cần nó với `compile`, dù thư viện đó không xuất hiện trong public API. Maven POM chuẩn không có phân chia `api`/`implementation` giàu ngữ nghĩa như Gradle.

### Ví dụ POM: dependency sản phẩm và dependency kiểm thử

```xml
<dependencies>
  <!-- Mã sản phẩm cần thư viện này -->
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.2</version>
    <!-- compile là scope mặc định -->
  </dependency>

  <!-- Chỉ compile/chạy unit test của thư viện -->
  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.0</version>
    <scope>test</scope>
  </dependency>

  <!-- Chỉ phục vụ mocking trong test -->
  <dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-core</artifactId>
    <version>5.14.2</version>
    <scope>test</scope>
  </dependency>
</dependencies>
```

Các phiên bản trên là ví dụ để minh họa cấu trúc; khi triển khai, chọn phiên bản phù hợp với JDK và chính sách dự án. Trong bản POM này, Jackson được Maven xem là dependency của mã sản phẩm; JUnit và Mockito vẫn là dependency của **việc kiểm thử thư viện**, không bị kéo sang dự án người dùng khi dự án đó khai báo `com.example.libs:invoice-client:1.4.0`.

Một lỗi thường gặp là quên `<scope>test</scope>`. Maven mặc định chọn `compile` và khi publish POM, thư viện kiểm thử có thể trở thành dependency bắc cầu không cần thiết.

### `provided` không có nghĩa “không cần lúc chạy”

Giả sử thư viện tích hợp với Servlet API, còn servlet container cung cấp API thực tế lúc chạy:

```xml
<dependency>
  <groupId>jakarta.servlet</groupId>
  <artifactId>jakarta.servlet-api</artifactId>
  <version>6.0.0</version>
  <scope>provided</scope>
</dependency>
```

`provided` yêu cầu producer có API để biên dịch, nhưng Maven không tự đưa nó thành dependency bắc cầu thông thường cho consumer. **Hệ thống tiêu thụ phải chạy trong môi trường có API tương thích**. Nếu thực tế không có host cung cấp, người dùng có thể gặp `ClassNotFoundException` hoặc `NoClassDefFoundError` khi chạy.

Vì vậy, không dùng `provided` để che một dependency runtime bắt buộc chỉ nhằm làm POM trông gọn hơn.

### `optional` không phải lối tắt cho dependency bắt buộc

```xml
<dependency>
  <groupId>com.example.integrations</groupId>
  <artifactId>optional-provider</artifactId>
  <version>1.2.0</version>
  <optional>true</optional>
</dependency>
```

Với Maven, `optional=true` chủ yếu ngăn dependency đó được đưa bắc cầu tự động tới consumer. Cách này phù hợp khi thư viện có **tính năng tùy chọn** và người dùng chỉ cần thêm provider nếu kích hoạt tính năng ấy. Nếu toàn bộ API cơ bản sẽ lỗi khi thiếu provider, khai báo `optional` khiến metadata không còn phản ánh đúng hợp đồng, làm lỗi xuất hiện muộn ở runtime.

## 3. Maven: plugin build thuộc một không gian riêng

Plugin Maven được khai báo trong `<build><plugins>` hoặc `<pluginManagement>`. Chúng giúp biên dịch, kiểm thử, tạo sources/Javadoc, ký artifact và deploy. Đây **không phải** dependency thư viện để ứng dụng người dùng tải và sử dụng.

Ví dụ cấu hình công cụ test:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <version>3.5.2</version>
    </plugin>
  </plugins>
</build>
```

Plugin này tham gia chạy test khi xây dựng **thư viện đang publish**. Nó không trở thành một `<dependency>` bắc cầu của ứng dụng tiêu thụ. Các dependency mà một plugin tự dùng cũng thuộc phạm vi plugin/build classpath.

Lưu ý: một consumer sử dụng thư viện qua `<dependency>` không chạy plugin của nhà xuất bản chỉ vì plugin được ghi trong POM. Cơ chế **parent POM** là quan hệ khác: nếu dự án cố ý khai báo POM làm `<parent>`, nó có thể kế thừa cấu hình build tùy theo quy tắc Maven. Không đánh đồng quan hệ parent và quan hệ dependency.

### Annotation processor phải dùng đúng đường dẫn

Một số công cụ sinh mã cần annotation processor trong giai đoạn compile. Với Maven, processor có thể được cấu hình riêng trong Maven Compiler Plugin, tùy phiên bản plugin/JDK và cơ chế processor của dự án. Ví dụ mang tính minh họa:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.13.0</version>
      <configuration>
        <annotationProcessorPaths>
          <path>
            <groupId>com.example.tools</groupId>
            <artifactId>source-generator</artifactId>
            <version>1.0.0</version>
          </path>
        </annotationProcessorPaths>
      </configuration>
    </plugin>
  </plugins>
</build>
```

GAV `com.example.tools:source-generator:1.0.0` trong ví dụ là giả định. Processor dùng để **tạo bytecode/source trước khi đóng gói**, không tự trở thành dependency runtime của người dùng. Nhưng nếu mã được sinh ra tham chiếu một thư viện runtime, thì **thư viện runtime đó vẫn phải được khai báo ở phạm vi thích hợp**. Cần xem kết quả build, không chỉ xem processor nằm ở chỗ nào.

## 4. Gradle `java-library`: `api` và `implementation`

Gradle plugin `java-library` giúp mô tả rõ hơn ranh giới giữa API và phần triển khai. Đây là ưu thế đáng chú ý khi xuất bản một thư viện JVM, vì người tiêu dùng Gradle có thể nhận metadata phân biệt các biến thể phụ thuộc.

| Gradle configuration | Có trên compile của producer? | Consumer cần gì? | Cách dùng |
| --- | --- | --- | --- |
| `api` | Có | Consumer có dependency trên compile và runtime classpath | Kiểu/thành phần thuộc hợp đồng API công khai |
| `implementation` | Có | Consumer cần dependency ở runtime; Gradle thường không đưa lên compile classpath của consumer | Thư viện sử dụng nội bộ |
| `compileOnly` | Có | Mặc định không publish thành dependency runtime | API do host cung cấp, chỉ dùng compile |
| `runtimeOnly` | Không | Dependency runtime của consumer | Driver/provider cần khi chạy |
| `testImplementation` | Có trong test của producer | Không trở thành dependency của main component được publish | Unit/integration test của producer |
| `testRuntimeOnly` | Chỉ runtime của test | Không trở thành dependency của main component | Test engine/launcher, backend logging dành cho test |
| `annotationProcessor` | Processor classpath của producer | Không tự thành dependency của consumer | Công cụ sinh mã ở compile time |

**Đọc `implementation` cho đúng:** nó **không phải “dependency riêng tư không xuất bản”**. Nếu bytecode của thư viện gọi mã từ `implementation` tại runtime, người tiêu dùng cần dependency ấy. Gradle xuất bản nó ở runtime variant và, khi tạo Maven POM từ Java component, thường ánh xạ sang `runtime` scope. Nhờ vậy consumer vẫn tải dependency lúc chạy.

Ngược lại, `testImplementation` và `testRuntimeOnly` thuộc các cấu hình kiểm thử; chúng không được gắn vào component Java chính khi publish theo cách thông thường.

### Ví dụ Gradle Kotlin DSL: viết đúng nơi

```kotlin
// build.gradle.kts
plugins {
    `java-library`
    `maven-publish`
}

repositories {
    mavenCentral()
}

dependencies {
    // JsonNode xuất hiện trong public API của invoice-client.
    api("com.fasterxml.jackson.core:jackson-databind:2.17.2")

    // Chỉ mã nội bộ dùng để xử lý chuỗi.
    implementation("org.apache.commons:commons-lang3:3.14.0")

    // Chỉ dùng để xây dựng/chạy test của invoice-client.
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.0")
}

tasks.test {
    useJUnitPlatform()
}

group = "com.example.libs"
version = "1.4.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "invoice-client"
        }
    }
}
```

Trong khối `plugins` ở trên, hai định danh `java-library` và `maven-publish` là **plugin lõi**. Chúng chạy trong quá trình build, không phải dependency ứng dụng. `maven-publish` dùng `components["java"]` để tạo Maven publication từ component Java, qua đó phản ánh metadata của các cấu hình trong `dependencies`.

Ví dụ một public API có thể là:

```java
package com.example.libs;

import com.fasterxml.jackson.databind.JsonNode;

public interface InvoiceClient {
    JsonNode fetchInvoice(String invoiceId);
}
```

Vì consumer cần `JsonNode` để biên dịch với API này, `jackson-databind` được khai báo `api`. Nếu kiểu Jackson không hề xuất hiện trong public API và chỉ được dùng bên trong implementation, có thể chuyển sang `implementation` để giảm compile classpath của consumer. Đó là quyết định dựa trên mã nguồn/bytecode thực tế.

Thay vào đó, JUnit và JUnit Platform launcher chỉ hỗ trợ test; không đưa chúng vào `api`, `implementation` hoặc `runtimeOnly` của main component để chữa lỗi chạy test.

## 5. Metadata xuất bản: Maven POM và Gradle Module Metadata

Maven Central chủ yếu phục vụ artifact theo tọa độ **GAV** (`groupId:artifactId:version`). Trong cùng đường dẫn phiên bản có thể có:

```text
com/example/libs/invoice-client/1.4.0/
  invoice-client-1.4.0.pom
  invoice-client-1.4.0.jar
  invoice-client-1.4.0-sources.jar
  invoice-client-1.4.0-javadoc.jar
  invoice-client-1.4.0.module       # Có nếu Gradle công bố Gradle Module Metadata
```

Đây là tên tệp minh họa, không khẳng định GAV đã tồn tại trên Maven Central. POM và metadata cần được publish cùng artifact theo yêu cầu của quy trình phát hành. Ngoài dependency còn có những thông tin quan trọng như mô tả, giấy phép, nguồn mã và thông tin nhà phát triển.

Khi tạo publication từ `components["java"]`, Gradle có thể công bố cả **Maven POM** và **Gradle Module Metadata** (`.module`), nếu không bị tắt và các công cụ xuất bản hỗ trợ. Hai định dạng có mức độ biểu đạt khác nhau:

| Cấu hình producer trong Gradle | Thường ánh xạ vào Maven POM | Biến thể trong Gradle Module Metadata |
| --- | --- | --- |
| `api(...)` | `<scope>compile</scope>` | Compile và runtime phù hợp với API |
| `implementation(...)` | `<scope>runtime</scope>` | Runtime variant, không buộc consumer compile với dependency nội bộ |
| `runtimeOnly(...)` | `<scope>runtime</scope>` | Runtime variant |
| `testImplementation(...)` | Không xuất như dependency của component Java chính | Không thuộc main variants |
| `testRuntimeOnly(...)` | Không xuất như dependency của component Java chính | Không thuộc main variants |
| `annotationProcessor(...)` | Không phải dependency runtime của main component | Processor classpath phục vụ producer |

Bảng mô tả trường hợp Java component thông thường với `maven-publish`; các component tùy biến, plugin xuất bản hoặc cấu hình variant nâng cao có thể cho kết quả khác. Vì vậy, cần **kiểm tra tệp POM/metadata thực tế** được chuẩn bị để upload, không chỉ tin rằng cú pháp trong build script chắc chắn đủ.

Với Maven thuần, `<scope>test</scope>` vẫn có thể được ghi trong POM đã publish để mô tả cách tác giả test thư viện, nhưng Maven không đưa các dependency đó vào đồ thị transitive của consumer. Với Gradle Java component, dependency test thường không xuất hiện trong POM của main publication ngay từ đầu. **Cả hai đều có thể đáp ứng mục tiêu không buộc người dùng tải thư viện test.**

### Test fixtures là một ngoại lệ có chủ đích

Một số thư viện chủ động xuất bản **test fixtures** để dự án khác tái sử dụng dữ liệu tạo mẫu hoặc utility cho test. Khi dùng Gradle `java-test-fixtures` và publish các variant liên quan, test fixture có thể có dependency và artifact riêng cho consumer **chủ động yêu cầu** fixture đó.

Đây là một hợp đồng bổ sung được thiết kế rõ ràng, khác với việc vô tình mang `testImplementation` vào bản thư viện chính. Nếu hỗ trợ fixture công khai, cần ghi tài liệu cách consumer yêu cầu variant ấy và kiểm tra metadata riêng.

## 6. Những trường hợp dễ gây nhầm lẫn

### Case 1: Dùng `implementation` để giấu một kiểu thuộc public API

```java
// Public API buộc consumer hiểu kiểu JsonNode.
public JsonNode findInvoice(String id);
```

Nếu Gradle khai báo Jackson ở `implementation`, producer có thể build thành công, nhưng consumer Gradle có thể không có Jackson trên compile classpath khi biên dịch mã gọi public API này. Cần chuyển Jackson sang `api`, hoặc thiết kế lại public API để không rò rỉ kiểu từ thư viện ngoài (ví dụ trả DTO do chính thư viện sở hữu).

### Case 2: Chuyển tất cả dependency “không muốn thấy” sang `compileOnly`

`compileOnly` chỉ là lời khẳng định dependency cần cho việc biên dịch producer và không được tự đưa lên runtime của main publication. Nếu bytecode chạy thực tế vẫn gọi các lớp từ dependency đó, consumer có thể gặp lỗi class loading. Chỉ dùng khi môi trường chạy hoặc consumer có cơ chế cung cấp tương ứng và yêu cầu đó được ghi rõ.

### Case 3: Dùng logging backend trong thư viện công khai

Một thư viện thường cần **logging API** như `slf4j-api`, nhưng không nên tự động ràng buộc mọi consumer vào một **logging backend** cụ thể chỉ để chạy unit test. Có thể chọn:

```kotlin
dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")

    // Backend chỉ dùng khi chạy test của thư viện.
    testRuntimeOnly("ch.qos.logback:logback-classic:1.5.12")
}
```

Khi publish component chính, `logback-classic` ở `testRuntimeOnly` không trở thành dependency runtime của consumer. Người sử dụng chọn backend phù hợp với ứng dụng của họ.

### Case 4: Trộn test dependency với dependency của plugin

Ví dụ một plugin tạo báo cáo test có dependency nội bộ dùng để chạy plugin. Đó là classpath của plugin, khác với `testImplementation` của thư viện và càng khác với `implementation` của mã sản phẩm. Nếu dùng Gradle `plugins { id("...") version "..." }`, plugin được phân giải theo cơ chế plugin repositories, không tự đi vào các variant `apiElements`/`runtimeElements` của thư viện.

### Case 5: Dùng BOM như một JAR runtime

BOM quản lý phiên bản; trong Maven thường nhập qua `dependencyManagement` với `<type>pom</type>` và `<scope>import</scope>`. BOM không có nghĩa consumer cần một JAR runtime tên BOM. Gradle có cơ chế `platform(...)` tương đương về quản lý ràng buộc phiên bản. Đừng biến dependency quản lý phiên bản thành runtime implementation nếu không có lý do.

## 7. Kiểm tra metadata trước khi ký và phát hành

Khi chuẩn bị đưa thư viện lên Maven Central, nên kiểm tra **đầu ra của quá trình publish** thay vì chỉ đọc `pom.xml` hoặc `build.gradle.kts`. Metadata bị sai sẽ ảnh hưởng nhiều consumer sau khi bản release đã bất biến.

### Với Maven

```bash
# Xem dependency graph của chính project tác giả.
mvn dependency:tree

# Xem cấu hình POM hiệu lực, bao gồm kế thừa/parent/profile.
mvn help:effective-pom

# Chạy đầy đủ kiểm thử và đóng gói trước khi kiểm tra artifact.
mvn verify
```

Trong `dependency:tree` của producer, JUnit và Mockito có thể xuất hiện vì producer **có test**; điều đó không chứng tỏ consumer cũng bị kéo theo. Cần mở POM chuẩn bị phát hành, kiểm tra `scope`/`optional` và tạo một project consumer sạch để kiểm chứng **đồ thị bắc cầu thực tế**.

### Với Gradle

```bash
# Xem cấu hình test của producer (có thể thấy JUnit).
./gradlew dependencies --configuration testRuntimeClasspath

# Xem runtime của main component (không nên có test-only libs).
./gradlew dependencies --configuration runtimeClasspath

# Xem thông tin các variant đầu ra của project.
./gradlew outgoingVariants

# Tạo POM và metadata cục bộ cho publication mavenJava.
./gradlew generatePomFileForMavenJavaPublication
./gradlew generateMetadataFileForMavenJavaPublication

# Có thể publish thử vào Maven local repository để consumer test.
./gradlew publishToMavenLocal
```

Với publication `mavenJava`, tệp POM tạo ra thường nằm trong thư mục build, ví dụ:

```text
build/publications/mavenJava/pom-default.xml
build/publications/mavenJava/module.json
```

Tên, vị trí hoặc task có thể khác khi tên publication và plugin thay đổi. Các file được sinh ra là **bằng chứng để kiểm tra nội dung**, còn `publishToMavenLocal` chỉ cài vào kho Maven local của máy chạy build; nó **không** có nghĩa thư viện đã phát hành lên Central.

Nếu muốn thử độ cô lập của test dependency, không nên chỉ chạy consumer trên máy có sẵn artifact của producer. Hãy kiểm tra trong môi trường sạch hoặc repository staging/khả dụng riêng, để tránh cache và `mavenLocal()` che giấu thiếu sót.

## 8. Thử nghiệm từ một consumer sạch

Một consumer giả định chỉ có dependency:

```xml
<!-- pom.xml của dự án khác, không phải POM của thư viện -->
<dependency>
  <groupId>com.example.libs</groupId>
  <artifactId>invoice-client</artifactId>
  <version>1.4.0</version>
</dependency>
```

hoặc:

```kotlin
// build.gradle.kts của consumer
dependencies {
    implementation("com.example.libs:invoice-client:1.4.0")
}
```

Hai ví dụ dùng GAV giả định; chỉ chạy được sau khi artifact này đã được publish đến repository mà consumer đọc được. Trong một project consumer độc lập:

1. Cấu hình Maven Central hoặc repository thử nghiệm chứa bản phát hành; không phụ thuộc vào một `mavenLocal()` chỉ có trên laptop tác giả.
2. Kiểm tra consumer **biên dịch được** khi gọi public API. Nếu thiếu kiểu ở compile classpath, có thể đã đặt dependency API nhầm vào Gradle `implementation`.
3. In đồ thị dependency **runtime**. Các dependency bắt buộc phải có; JUnit/Mockito/test runner, annotation processor và plugin phát hành không được xuất hiện chỉ vì tiêu thụ thư viện.
4. Chạy bài test smoke đơn giản của consumer. Nếu class runtime bị thiếu, xem lại `runtimeOnly`, `implementation` hoặc `provided`/`compileOnly`.
5. Kiểm tra POM và (nếu có) `.module` từ đúng repository được publish; so sánh với intent đã khai báo trong build.

Lệnh tham khảo trong consumer:

```bash
# Maven consumer: kiểm tra runtime dependency tree.
mvn dependency:tree -Dscope=runtime

# Gradle consumer: kiểm tra runtime và compile riêng.
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration compileClasspath
```

Một consumer có thể có **dependency test của chính nó**, hoặc tình cờ dùng cùng thư viện test qua nguồn khác. Vì thế nếu JUnit xuất hiện, cần truy vết **đường đi dẫn đến dependency** thay vì kết luận ngay rằng bản phát hành đang kéo JUnit theo. Với Gradle, `dependencyInsight` hỗ trợ tìm nguồn của một module cụ thể; Maven `dependency:tree` cũng có bộ lọc `-Dincludes=...`.

## 9. Quy trình CI/CD đề xuất trước khi upload Maven Central

```mermaid
flowchart TD
    A["Khai báo phụ thuộc theo vai trò"] --> B["Build và chạy test producer"]
    B --> C["Tạo JAR, POM và metadata publication"]
    C --> D{"Kiểm tra POM / variants"}
    D -->|"Sai scope hoặc thiếu runtime"| A
    D -->|"Đúng"| E["Consumer project sạch: compile + smoke test"]
    E --> F{"Đồ thị đúng, không lộ test/build tools?"}
    F -->|"Chưa"| A
    F -->|"Đạt"| G["Đóng gói, ký và xuất bản Maven Central"]
    G --> H["Xác minh artifact và dependency từ repository thật"]
```

Một checklist ngắn có thể đưa vào release review:

- Dependency nào xuất hiện trong **public API**? Gradle cần `api`; Maven cần POM đủ dependency cho consumer compile.
- Dependency nào thực sự cần **runtime**? Không được chuyển sang test/provided/compileOnly chỉ để ẩn.
- JUnit, Mockito, AssertJ, test runner, test logger có còn trong runtime graph của consumer **vì artifact này** không?
- Annotation processor, Maven/Gradle plugin và công cụ ký có nằm đúng **build classpath**, không trở thành thư viện ứng dụng?
- POM và Gradle Module Metadata đã sinh đúng scope/variant chưa? Có dependency tùy chọn nào bị khai báo bắt buộc hoặc ngược lại?
- Consumer sạch có build/chạy được sau khi lấy GAV từ repository thử nghiệm hoặc Maven Central không?

Các kiểm tra này bổ sung cho yêu cầu phát hành chung của Central: namespace hợp lệ, metadata POM về dự án/giấy phép/SCM, artifact nguồn và tài liệu (khi áp dụng), chữ ký và kiểm chứng bản release. Việc **đúng namespace và ký artifact** không tự bảo đảm **đúng hợp đồng dependency**.

## 10. Bảng lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể xảy ra | Hướng sửa |
| --- | --- | --- |
| Consumer Maven tải JUnit/Mockito dù chỉ gọi API thư viện | Quên `<scope>test</scope>`, hoặc thư viện khác kéo test framework theo runtime | Kiểm tra POM publish, `dependency:tree` và đường dependency dẫn tới JUnit |
| Consumer Gradle tải test runner cùng thư viện | Đưa runner vào `implementation`/`runtimeOnly` của main component | Chuyển thành `testRuntimeOnly` hoặc cấu hình test tương ứng |
| Consumer không compile với kiểu ở public API | Gradle producer dùng `implementation` thay cho `api` | Dùng `api` hoặc thiết kế API không phụ thuộc kiểu ngoài |
| Consumer chạy thiếu class từ thư viện hỗ trợ | Khai báo `compileOnly`/`provided` sai | Đưa dependency bắt buộc vào runtime hoặc ghi rõ host contract |
| Một JAR chỉ phục vụ code generation xuất hiện trong POM runtime | Annotation processor đặt nhầm trong project dependencies | Đưa về `annotationProcessor`/processor path hoặc plugin classpath |
| Consumer bị ép dùng một backend logging của tác giả | Backend dùng cho test đặt trong main `runtimeOnly` | Đưa backend sang `testRuntimeOnly`, để consumer tự chọn |
| Producer tests chạy được, consumer CI fail | Chỉ kiểm tra build producer, chưa kiểm tra metadata và đồ thị từ consumer sạch | Tạo smoke project tiêu thụ artifact đã publish |
| `publishToMavenLocal` chạy thành công nhưng Central chưa có release | Nhầm publish local với publish Central | Dùng quy trình Portal Publisher/CI hợp lệ, kiểm tra release thực tế |

## 11. Bài tập tình huống và đáp án

**Tình huống A.** Một thư viện Gradle dùng Mockito trong `src/test`, không dùng Mockito trong `src/main`. Developer đặt `implementation("org.mockito:mockito-core:...")` vì “test compile được”. Điều gì sai và cần đổi ra sao?

**Đáp án:** `implementation` thuộc main component và thường được publish cho runtime consumer. Phải đổi sang `testImplementation` vì Mockito chỉ phục vụ code trong `src/test`. Kiểm tra lại runtime classpath của main component, POM đã sinh và consumer sạch.

**Tình huống B.** Thư viện Java trả về `JsonNode` trong một phương thức public. Gradle producer dùng `implementation("com.fasterxml.jackson.core:jackson-databind:...")`. Producer build được nhưng một consumer không nhận diện được `JsonNode`.

**Đáp án:** `JsonNode` là một phần của API công khai; chuyển Jackson sang `api` của plugin `java-library`, hoặc thay bằng kiểu public do thư viện tự định nghĩa. Xác minh consumer compile classpath và metadata được publish.

**Tình huống C.** POM Maven đã publish có khai báo JUnit với `<scope>test</scope>`. Một reviewer nhìn thấy `junit-jupiter` trong tệp POM và kết luận mọi consumer sẽ tải JUnit. Kết luận đó có chính xác không?

**Đáp án:** Không. `test` có thể hiển thị trong POM của producer nhưng không lan truyền như dependency bắc cầu của consumer. Cần xác minh consumer dependency tree; sự **hiện diện trong POM** không tương đương **xuất hiện trên runtime/compile classpath**.

**Tình huống D.** Thư viện tích hợp servlet container nên khai báo `jakarta.servlet-api` ở `provided`. Người khác muốn dùng thư viện trong ứng dụng chạy độc lập không có servlet container. Họ có thể gặp vấn đề gì?

**Đáp án:** API servlet được giả định do host cung cấp. Ứng dụng độc lập thiếu API/implementation phù hợp có thể lỗi khi compile hoặc chạy. Nhóm phát triển phải ghi rõ yêu cầu host, tách module tích hợp hoặc thay đổi thiết kế/phạm vi dependency theo thực tế sử dụng.

**Tình huống E.** CI đã tạo và ký JAR rồi báo publish Maven Central thành công. Nhóm không kiểm tra POM và thấy consumer phải cài một annotation processor của producer mới chạy được.

**Đáp án:** Cần xác định processor chỉ cần tại build hay mã được sinh thực sự phụ thuộc runtime của processor. Nếu là công cụ build, tách nó khỏi runtime dependency trong POM; nếu bytecode cần thư viện runtime, khai báo đúng thư viện runtime đó. Chạy kiểm thử consumer sạch trước khi phát hành phiên bản tiếp theo.

## 12. Tài liệu tham khảo

- [Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): scope, optional và phụ thuộc bắc cầu.
- [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): kiểm tra cây phụ thuộc.
- [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): cấu hình `api`, `implementation` và các variant của thư viện.
- [Gradle — Dependency Configurations](https://docs.gradle.org/current/userguide/dependency_configurations.html): vai trò của dependency configurations.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): tạo Maven publication, POM và metadata.
- [Gradle — Variant-Aware Resolution](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): cơ chế chọn compile/runtime variant.
- [Maven Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): yêu cầu nền tảng đối với bản phát hành công khai.

Một bản phát hành có thể chứa đúng mã, đúng chữ ký và đúng tọa độ GAV nhưng vẫn khiến người dùng gặp khó khăn nếu metadata khai báo dependency không đúng. Phân loại dependency theo **API, runtime, kiểm thử và build**, kiểm tra POM/Gradle metadata đầu ra, rồi thử bằng consumer sạch là cách bảo đảm người dùng chỉ nhận những thành phần thư viện thực sự cần.

