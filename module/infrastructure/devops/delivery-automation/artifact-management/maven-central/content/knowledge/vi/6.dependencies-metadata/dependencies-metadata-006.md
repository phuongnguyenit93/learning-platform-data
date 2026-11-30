# Giữ thông tin phụ thuộc đúng với API và nhu cầu chạy của thư viện

## 1. Vì sao metadata dependency là một phần của chất lượng thư viện?

Khi một thư viện JVM được phát hành lên Maven Central, người sử dụng thường chỉ thêm một tọa độ **GAV** (`groupId:artifactId:version`) vào Maven hoặc Gradle. Công cụ build sau đó đọc metadata của artifact để tải thêm những thư viện mà nó cần. Nếu metadata sai, consumer có thể gặp hai tình huống trái ngược:

- **Khai báo thiếu dependency:** ứng dụng biên dịch được nhưng chạy đến một nhánh xử lý mới báo `NoClassDefFoundError`, `ClassNotFoundException` hoặc lỗi tải provider.
- **Khai báo thừa hoặc sai phạm vi:** consumer nhận thêm thư viện không cần thiết, tăng nguy cơ xung đột phiên bản, mở rộng classpath và phải quản lý nhiều thành phần hơn.

Một bản JAR chạy tốt trong máy của publisher chưa chắc hoạt động khi được tải từ Maven Central. Máy phát triển thường có các dependency do project build, test, IDE hoặc môi trường chạy cung cấp sẵn; consumer chỉ nhìn thấy những gì được công bố qua **POM**, **Gradle Module Metadata** (nếu có) và hợp đồng sử dụng thư viện.

Bài học thuộc chương **Phụ thuộc và siêu dữ liệu** của module phát hành thư viện JVM lên Maven Central. Trọng tâm là giữ metadata phù hợp với **API công khai**, **mã triển khai**, **nhu cầu lúc chạy**, **khả năng tích hợp với Maven/Gradle**, đồng thời kiểm tra kết quả trong pipeline CI/CD trước khi công bố release.

Mục tiêu sau bài học:

1. Phân biệt dependency cần cho người **biên dịch mã gọi thư viện** với dependency chỉ cần khi **chạy thư viện**.
2. Chọn `api`, `implementation`, `runtimeOnly`, `compileOnly` trong Gradle theo cách sử dụng thực tế.
3. Hiểu những gì `compile`, `runtime`, `provided`, `test` và `optional` biểu diễn trong POM Maven.
4. Kiểm tra POM và metadata được xuất bản, đối chiếu đồ thị dependency thực tế ở một project consumer độc lập.

## 2. Phân chia dependency theo trách nhiệm

Không nên quyết định scope chỉ dựa trên việc “thư viện có import class này hay không”. Hãy xét **ranh giới API** và **thời điểm consumer cần dependency**.

| Nhóm nhu cầu | Dấu hiệu | Ví dụ | Điều cần đảm bảo |
| --- | --- | --- | --- |
| **API công khai** | Kiểu dữ liệu bên ngoài xuất hiện trong chữ ký public của phương thức, lớp cha, interface hoặc contract mà consumer phải biên dịch | Hàm công khai trả về `com.fasterxml.jackson.databind.ObjectMapper` | Consumer phải có dependency tương ứng trên compile classpath. |
| **Chi tiết triển khai** | Thư viện sử dụng một API khác trong mã bên trong, nhưng không phơi bày kiểu đó qua contract công khai | Nội bộ gọi `org.slf4j.Logger` để ghi log | Publisher cần thư viện đó khi biên dịch; consumer thường cần nó khi chạy, nhưng không cần đưa lên compile API của consumer. |
| **Chỉ lúc chạy** | Code không liên kết trực tiếp khi compile, nhưng tải bằng cơ chế runtime, chẳng hạn service provider, driver hoặc module tùy cấu hình | JDBC driver được phát hiện qua `DriverManager` | Phải có trên runtime classpath nếu tính năng đó thực sự bắt buộc. |
| **Chỉ lúc biên dịch, host cung cấp lúc chạy** | Thư viện compile dựa trên API do máy chủ/framework cung cấp khi triển khai | Servlet API trong một container tương thích | Không ép consumer tải thêm implementation không đúng môi trường; tài liệu phải nêu rõ host yêu cầu. |
| **Chỉ kiểm thử** | Dùng để viết, chạy test; không thuộc yêu cầu sử dụng artifact chính | JUnit, AssertJ, test container | Không đẩy các công cụ test vào dependency runtime của consumer. |
| **Tính năng tùy chọn** | Chỉ cần khi consumer chủ động dùng một nhánh tích hợp | Connector dành riêng cho một dịch vụ | Nêu dependency bổ sung và phiên bản tương thích trong tài liệu; tránh buộc mọi consumer kéo theo. |

Điểm phân biệt quan trọng: “phải có khi chạy” không nhất thiết có nghĩa “phải có để biên dịch mã của consumer”. Ngược lại, một kiểu xuất hiện trong API công khai có thể cần để consumer biên dịch ngay cả khi họ chưa gọi phương thức đó lúc chạy.

### Ví dụ: API công khai và phần triển khai

Giả sử thư viện `com.example:report-core:1.3.0` có interface:

```java
package com.example.report;

import com.fasterxml.jackson.databind.ObjectMapper;

public interface ReportFormatter {
    ObjectMapper objectMapper();
    String format(String input);
}
```

Vì `ObjectMapper` xuất hiện trong chữ ký public, người sử dụng `ReportFormatter` cần biết kiểu này khi biên dịch. Dependency `jackson-databind` thuộc **hợp đồng API** của thư viện.

Một implementation khác có thể dùng SLF4J:

```java
package com.example.report;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

final class DefaultReportFormatter {
    private static final Logger LOG =
        LoggerFactory.getLogger(DefaultReportFormatter.class);

    String format(String input) {
        LOG.debug("Formatting a report");
        return input.trim();
    }
}
```

`Logger` và `LoggerFactory` chỉ xuất hiện trong class triển khai nội bộ. Nếu API công khai không phơi bày những kiểu này, consumer không cần chúng để biên dịch code gọi API của thư viện. Tuy nhiên, khi class chạy và gọi SLF4J, `slf4j-api` vẫn cần được phân giải trên runtime classpath.

Các đoạn Java trên minh họa **ranh giới dependency**, không tạo thành một project hoàn chỉnh. Hai lớp chưa cần được ghép thành một implementation biên dịch được để đọc được quy tắc chọn phạm vi phụ thuộc.

## 3. Ánh xạ nhu cầu phụ thuộc vào Gradle

### 3.1. Chọn đúng configuration với `java-library`

Với một thư viện Java được build bằng Gradle, plugin `java-library` phân biệt ranh giới API và implementation:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.example"
version = "1.3.0"

repositories {
    mavenCentral()
}

dependencies {
    // ObjectMapper xuất hiện trong API public
    api("com.fasterxml.jackson.core:jackson-databind:2.17.2")

    // Chỉ dùng để ghi log bên trong thư viện
    implementation("org.slf4j:slf4j-api:2.0.16")

    // Chỉ dùng trong test
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}

tasks.test {
    useJUnitPlatform()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "report-core"
        }
    }
}
```

Đây là cấu hình minh họa cho một thư viện `com.example` giả định; để gửi lên Maven Central thật, publisher phải bổ sung metadata POM bắt buộc, nguồn/Javadoc, cơ chế ký, quyền namespace và cấu hình xuất bản phù hợp với Central Portal. Lệnh publish không nên chạy khi những điều kiện đó chưa được đáp ứng.

Các configuration chính:

| Gradle configuration | Có trên compile classpath của chính thư viện? | Thường có trên compile classpath của consumer? | Thường có trên runtime classpath của consumer? |
| --- | --- | --- | --- |
| `api` | Có | Có | Có |
| `implementation` | Có | Không, trừ khi consumer có yêu cầu khác | Có |
| `runtimeOnly` | Không | Không | Có |
| `compileOnly` | Có | Không | Không |
| `testImplementation` | Chỉ cho test theo cấu hình test | Không | Không |

Bảng mô tả hành vi thông thường của plugin `java-library`, giả sử metadata được công bố và consumer phân giải đúng. Classpath cụ thể còn phụ thuộc variant, constraints, exclusions và quy tắc resolution. Chẳng hạn consumer có thể dùng trực tiếp `slf4j-api` dù publisher chỉ khai báo nó ở `implementation`.

**Không nên chọn `implementation` cho kiểu bắt buộc trong chữ ký public chỉ để giảm số dependency lộ ra.** Nếu consumer compile dựa trên API chứa kiểu bên ngoài mà compile classpath không có nó, quá trình biên dịch có thể thất bại.

### 3.2. `runtimeOnly` và `compileOnly` khác nhau thế nào?

Một JDBC driver có thể được tìm bằng tên provider hoặc cơ chế `ServiceLoader`/JDBC khi chạy, không cần import các class triển khai driver khi biên dịch. Trong một **ứng dụng** được thiết kế chỉ chạy với H2, cấu hình sau có thể hợp lý:

```kotlin
dependencies {
    runtimeOnly("com.h2database:h2:2.3.232")
}
```

Nếu đang viết một **thư viện có thể dùng với nhiều hệ quản trị cơ sở dữ liệu**, thường không nên ép tất cả consumer phải tải H2. Thay vào đó, thư viện có thể mô tả yêu cầu JDBC, còn ứng dụng consumer tự chọn driver phù hợp.

`compileOnly` dành cho API cần để compile nhưng không được đưa tự động vào runtime qua metadata dự án. Chỉ dùng khi có bằng chứng rằng host hoặc consumer cung cấp thành phần tương thích lúc chạy. Nếu đoán sai, thư viện sẽ hoạt động trong IDE nhưng lỗi tại môi trường triển khai.

Đối với `java-library`, Gradle cũng hỗ trợ `compileOnlyApi` trong các phiên bản hỗ trợ: dùng khi dependency cần thiết để **biên dịch API của consumer** nhưng không được đưa vào runtime classpath của consumer. Đây là trường hợp chuyên biệt, cần kiểm tra kỹ metadata/variant và môi trường cung cấp dependency; không dùng thay thế `api` chỉ vì muốn loại một JAR khỏi runtime.

### 3.3. Tệp POM Gradle tạo ra sẽ mô tả gì?

Khi dùng `maven-publish` với `from(components["java"])`, Gradle có thể tạo POM đại diện cho component. Với plugin `java-library`, ánh xạ phổ biến là:

| Khai báo trong Gradle | Scope được xuất bản trong Maven POM thông thường |
| --- | --- |
| `api` | `compile` |
| `implementation` | `runtime` |
| `runtimeOnly` | `runtime` |
| `testImplementation` | Không đưa vào dependency runtime của bản phát hành chính |
| `compileOnly` | Thông thường không đưa vào POM của component Java |

Ánh xạ này giải thích vì sao **Gradle publisher** có thể biên dịch mã nội bộ với `implementation` nhưng công bố dependency ấy dưới scope `runtime` cho Maven consumer. Đây không phải lời khuyên chỉnh POM thủ công: nên cấu hình Gradle theo sự thật của API, rồi **đọc POM thực sự được sinh**.

Gradle còn có thể xuất bản **Gradle Module Metadata** (`.module`), mô tả chính xác hơn các variant, dependency constraints và thông tin chọn variant cho Gradle consumer. Maven consumer chủ yếu đọc POM và không hiểu đầy đủ những tính năng metadata riêng của Gradle.

## 4. Với Maven, chọn scope theo mô hình Maven

Trong project dùng Maven trực tiếp, `<dependencies>` của `pom.xml` khai báo các dependency mà Maven dùng để biên dịch, kiểm thử và đóng gói, đồng thời ảnh hưởng tới consumer khi POM được xuất bản.

| Maven scope/thuộc tính | Dùng trong dự án publisher | Ý nghĩa đối với consumer |
| --- | --- | --- |
| `compile` (mặc định) | Có trên compile/test/runtime classpath thông thường | Có thể được truyền bắc cầu tới compile và runtime classpath của consumer |
| `runtime` | Chủ yếu cần ở runtime/test; không có trên compile classpath của chính module | Truyền bắc cầu vào runtime, không bắt consumer có nó ở compile classpath chỉ vì scope này |
| `provided` | Có thể dùng khi compile/test; dự kiến môi trường cung cấp khi chạy | Không được truyền bắc cầu như dependency thường; consumer/host phải cung cấp khi cần |
| `test` | Chỉ cho mã kiểm thử của module | Không truyền bắc cầu sang consumer |
| `system` | Dùng một đường dẫn cục bộ cụ thể | Không phù hợp cho thư viện phân phối công khai; cần tránh |
| `<optional>true</optional>` | Publisher vẫn có thể dùng dependency đã khai báo | Consumer không tự nhận dependency đó qua tính bắc cầu; phải khai báo trực tiếp nếu cần |

Trong Maven thuần, scope `compile` dùng cho dependency được mã nguồn **của thư viện** tham chiếu khi biên dịch, dù đó là một chi tiết triển khai. Maven POM không có cơ chế tách `api`/`implementation` chính xác như plugin `java-library` của Gradle. Vì vậy, không nên sửa một dependency đang cần để compile Maven thành `runtime` rồi chờ Maven tự hiểu rằng mã thư viện cần nó lúc biên dịch.

Ví dụ POM Maven rút gọn:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>report-core</artifactId>
  <version>1.3.0</version>

  <dependencies>
    <!-- Lớp ObjectMapper xuất hiện trong API của thư viện -->
    <dependency>
      <groupId>com.fasterxml.jackson.core</groupId>
      <artifactId>jackson-databind</artifactId>
      <version>2.17.2</version>
    </dependency>

    <!-- Mã thư viện gọi Logger/LoggerFactory khi biên dịch -->
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.16</version>
    </dependency>

    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>5.11.0</version>
      <scope>test</scope>
    </dependency>
  </dependencies>
</project>
```

POM này chỉ đủ để **giải thích dependency scope**; muốn phát hành thật trên Maven Central, cần thêm metadata dự án, thông tin giấy phép, SCM, developer, artifact đi kèm và chữ ký đáp ứng quy trình xuất bản.

### Scope `provided` không phải “tôi không muốn đóng gói dependency”

Ví dụ một thư viện extension cho servlet container dùng API Jakarta Servlet. Vì container cung cấp Servlet API lúc triển khai, POM của extension có thể khai báo:

```xml
<dependency>
  <groupId>jakarta.servlet</groupId>
  <artifactId>jakarta.servlet-api</artifactId>
  <version>6.0.0</version>
  <scope>provided</scope>
</dependency>
```

Điều này đòi hỏi host thực tế tương thích với API đã biên dịch. Nếu consumer triển khai vào host cũ hơn, việc scope được đặt thành `provided` không tự giải quyết xung đột phiên bản.

### Dependency tùy chọn và dependency quản lý

Một adapter chỉ dùng khi consumer bật tích hợp có thể khai báo:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>report-s3-adapter</artifactId>
  <version>1.3.0</version>
  <optional>true</optional>
</dependency>
```

Tọa độ `com.example` chỉ là ví dụ giả định. Với `optional=true`, consumer không tự nhận `report-s3-adapter` qua phụ thuộc bắc cầu của `report-core`. Tài liệu sử dụng phải hướng dẫn consumer thêm dependency và chọn phiên bản tương thích khi cần tính năng đó.

`<dependencyManagement>` lại giải quyết một vấn đề khác: **quy định phiên bản hoặc cấu hình mặc định**, không tự thêm dependency vào classpath. Một BOM được import bằng `type=pom` và `scope=import` trong `dependencyManagement` có thể điều phối phiên bản cho cả nhóm thư viện. Khi phát hành, phải kiểm tra POM hiệu lực (*effective POM*) và các parent/BOM mà consumer phải phân giải.

## 5. Metadata được publish là hợp đồng giữa publisher và consumer

Khi release `com.example:report-core:1.3.0` được công bố, consumer dùng GAV này để tìm POM, artifact chính và các metadata liên quan. Một cấu hình build nội bộ là **đầu vào**, còn POM và metadata trên repository mới là **đầu ra mà consumer nhìn thấy**.

```mermaid
flowchart LR
    A["Mã thư viện và API công khai"] --> B["Phân loại api / implementation / runtime"]
    B --> C["Build, test và tạo metadata"]
    C --> D["POM / .module / JAR được xuất bản"]
    D --> E["Maven hoặc Gradle consumer"]
    E --> F["Đồ thị dependency và classpath thực tế"]
    F --> G["Kiểm thử tích hợp"]
    G -. "Báo lỗi metadata" .-> B
```

Một artifact tải được nhưng POM thiếu dependency bắt buộc có thể phá vỡ việc tiêu thụ thư viện. Ngược lại, một POM khai báo thêm dependency chưa cần có thể khiến phiên bản bắc cầu thay đổi và tạo xung đột.

### Vì sao Maven và Gradle consumer có thể nhìn khác nhau?

Với cùng một bản phát hành JVM:

- Maven consumer đọc POM, áp dụng dependency scopes và quy tắc mediation của Maven.
- Gradle consumer có thể đọc POM hoặc chọn Gradle Module Metadata khi metadata này được publish và được hỗ trợ. Gradle áp dụng variant selection, dependency constraints và quy tắc conflict resolution của riêng nó.
- Các quy tắc lựa chọn phiên bản và xử lý conflict giữa hai công cụ không hoàn toàn giống nhau. Cần kiểm chứng cả hai nếu dự án hướng tới cả Maven và Gradle.

Đặc biệt, một dependency khai báo trong version catalog `libs.versions.toml` của publisher là công cụ **quản lý khai báo nội bộ**, không có nghĩa toàn bộ catalog tự động trở thành metadata tiêu thụ được trên Maven Central. Người dùng chỉ thấy thông tin được xuất bản dưới tọa độ release và metadata tương ứng.

### Kiểm soát phiên bản và tương thích

Publisher phải khai báo **những phiên bản đã được kiểm thử** và phù hợp với API thực tế. Các điểm cần rà soát:

1. Một kiểu từ dependency ngoài xuất hiện trong public API: consumer cần phiên bản chứa đúng kiểu/phương thức đó.
2. Nội bộ gọi một API mới của dependency nhưng metadata phát hành cho phép phiên bản quá cũ: consumer có thể gặp `NoSuchMethodError` khi chạy.
3. Nâng phiên bản dependency có thay đổi API lớn: cần test tương thích với người dùng, không chỉ test code publisher.
4. Những dependency có ràng buộc bắt buộc hoặc BOM: cần xem kết quả cuối cùng ở consumer và tránh giả định mọi build tool phân giải giống nhau.

Khai báo dependency chính xác làm **giảm** rủi ro xung đột; nó không thay thế kiểm thử tương thích nhị phân, rà soát bảo mật hoặc xác minh chữ ký artifact.

## 6. Các lỗi phổ biến khi metadata không khớp

| Biểu hiện | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| Consumer không biên dịch được vì thiếu một kiểu trong API công khai | Publisher để dependency cần cho API ở `implementation` hoặc không công bố đúng dependency | Xem chữ ký public, POM/.module và `compileClasspath` của consumer; cân nhắc đổi sang `api`. |
| Chạy app báo `NoClassDefFoundError` | Dependency runtime bị bỏ quên, scope đặt sai hoặc bị exclude | Xem `runtimeClasspath`, POM đã phát hành và log runtime; bổ sung metadata đúng trong release mới. |
| Chạy app báo `NoSuchMethodError` | Phiên bản runtime không tương thích với bản dùng để compile | So sánh phiên bản selected với requested, kiểm tra dependency tree/Insight và test tương thích. |
| Consumer bị kéo theo cả test framework | Dependency test khai báo nhầm `api`, `implementation` hoặc `compile` | Chuyển đúng `testImplementation` hoặc Maven `test`, kiểm tra POM phát hành. |
| Consumer nhận JDBC driver/SLF4J provider không mong muốn | Publisher áp đặt một implementation chỉ nên do ứng dụng chọn | Chuyển thành tích hợp tùy chọn hoặc để ứng dụng chọn provider; ghi rõ contract. |
| Library dùng API của host nhưng runtime thiếu | Dùng `compileOnly`/`provided` mà host không đáp ứng | Xác minh đặc tả host, phiên bản API và quy trình triển khai. |
| Maven consumer lỗi nhưng Gradle consumer thành công | POM thiếu dependency/version hoặc khác biệt giữa POM và Gradle Module Metadata | Đọc POM được publish, so sánh báo cáo Maven/Gradle và các variant liên quan. |
| CI build qua nhưng project mới không tải được artifact phụ thuộc | Local cache hoặc repository nội bộ đã che khuất metadata sai | Thử tiêu thụ release từ môi trường độc lập, xác minh GAV và endpoint thực tế. |

Không nên khắc phục tất cả lỗi bằng cách bổ sung dependency vào consumer theo từng thông báo thiếu class. Nếu thiếu dependency xuất phát từ POM của publisher, **bản phát hành kế tiếp phải sửa metadata gốc** để mọi consumer hưởng lợi.

## 7. Cách kiểm tra trước khi phát hành lên Maven Central

### 7.1. Đọc metadata được tạo ra

Với Gradle, nếu đã khai báo publication `mavenJava`:

```bash
# Tạo POM cho publication mà chưa gửi artifact lên repository từ xa
./gradlew generatePomFileForMavenJavaPublication

# Tạo artifact và metadata trong local Maven repository để thử nghiệm
./gradlew publishToMavenLocal
```

Sau bước tạo POM, có thể mở tệp tại đường dẫn thông thường:

```text
build/publications/mavenJava/pom-default.xml
```

Đối chiếu từng dependency với kiến trúc mã nguồn: loại nào là API, loại nào chỉ phục vụ implementation, loại nào cần runtime. Kiểm tra kết quả thực tế, vì plugin, variant, customization hoặc phiên bản Gradle có thể ảnh hưởng đến nội dung sinh ra.

Với Maven:

```bash
# Xem cấu hình POM hiệu lực (gồm parent, property, dependencyManagement)
mvn help:effective-pom

# Kiểm tra dependency của project publisher
mvn dependency:tree

# Build và cài thử artifact vào local repository
mvn clean install
```

`mvn install` và `publishToMavenLocal` chỉ đưa artifact vào Maven local repository; chúng **không xuất bản lên Maven Central**.

### 7.2. Thử từ dự án consumer độc lập

Để phát hiện dependency bị thiếu do cache của publisher, hãy tạo một dự án tối thiểu chỉ khai báo **tọa độ thư viện đã build**, không sao chép các dependency triển khai vào build file consumer. Sau đó:

1. Biên dịch một đoạn code sử dụng API công khai. Nếu thiếu kiểu trong public signature, cần xem lại `api`/`compile`.
2. Chạy một đường xử lý thực tế có sử dụng phần implementation. Nếu thiếu class, kiểm tra runtime dependency.
3. Chạy test cả với Maven và Gradle nếu thư viện cam kết hỗ trợ hai nhóm consumer.
4. Nếu bài thử đang dùng local repository, ghi rõ đây là **kiểm chứng metadata cục bộ**. Sau khi phát hành, lặp lại bằng GAV thật trên repository công khai để xác nhận đường phân phối cuối cùng.

Ví dụ Maven consumer:

```xml
<dependencies>
  <dependency>
    <groupId>com.example</groupId>
    <artifactId>report-core</artifactId>
    <version>1.3.0</version>
  </dependency>
</dependencies>
```

Ví dụ Gradle consumer:

```kotlin
repositories {
    mavenLocal() // Chỉ dùng khi thử bản publishToMavenLocal
    mavenCentral()
}

dependencies {
    implementation("com.example:report-core:1.3.0")
}
```

Các tọa độ `com.example` trong ví dụ là giả định. Khi kiểm thử một release trên Maven Central, nên cấu hình nguồn repository đúng với mục tiêu kiểm tra; một bản giống tên trong `mavenLocal()` có thể che khuất bản thực tế trên Central.

Để quan sát đồ thị:

```bash
# Trong dự án Maven consumer
mvn dependency:tree

# Trong dự án Gradle consumer
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
```

Trên Windows, dùng `gradlew.bat` cho các lệnh Gradle Wrapper. Trong dự án dùng plugin khác, tên configuration có thể thay đổi. Với Maven, Maven Dependency Plugin phải khả dụng để thực hiện goal `dependency:tree`.

### 7.3. Tích hợp vào CI/CD

Pipeline phát hành thư viện nên có điểm kiểm soát:

| Giai đoạn | Kiểm tra dependency và metadata |
| --- | --- |
| Build | Biên dịch/test với dependency đã khai báo, kiểm soát JDK và repository. |
| Tạo publication | Kiểm tra GAV, POM, Gradle metadata nếu có, scope, optional/exclusions, parent/BOM. |
| Kiểm thử consumer | Tạo dự án Maven/Gradle riêng; thử compile API và chạy đường xử lý sử dụng runtime dependency. |
| Ký và chuẩn bị phát hành | Bảo đảm artifact, POM, source/Javadoc và chữ ký gắn với cùng phiên bản theo quy trình Maven Central. |
| Sau khi công bố | Tải GAV đã phát hành từ Maven Central, đọc POM thật và lặp lại kiểm thử consumer. |

Một khi bản release đã được công bố trên Maven Central, không nên giả định có thể sửa POM tại cùng GAV. Nếu phát hiện metadata sai, cần đánh giá ảnh hưởng, thông báo cho consumer và **phát hành phiên bản sửa lỗi mới** theo quy trình phù hợp.

## 8. Bài thực hành

### Bài 1 — phân loại theo API và runtime

Bạn phát hành `com.example:image-service:1.0.0` với các yêu cầu:

1. API public nhận đối tượng `ObjectMapper` của Jackson.
2. Mã triển khai dùng SLF4J để ghi log, không có kiểu SLF4J trong API.
3. Unit test dùng JUnit 5.
4. Một adapter để lưu ảnh lên nhà cung cấp đám mây chỉ được dùng khi consumer bật tính năng.
5. Một API host cung cấp sẵn ở runtime, publisher chỉ cần nó để compile.

Hãy chọn Gradle configuration phù hợp cho từng dependency; nếu dự án build bằng Maven, nêu scope hoặc `optional` thích hợp và các giới hạn của mô hình Maven. Giải thích tại sao một thư viện chung không nên tự ép consumer dùng một SLF4J provider cụ thể.

### Bài 2 — đọc POM được sinh từ Gradle

Từ ví dụ `build.gradle.kts` ở mục 3:

1. Chạy `./gradlew generatePomFileForMavenJavaPublication`.
2. Mở `build/publications/mavenJava/pom-default.xml`, tìm `jackson-databind` và `slf4j-api`.
3. Ghi lại `scope` của hai dependency trong POM và giải thích liên hệ với `api`/`implementation`.
4. Kiểm tra JUnit có xuất hiện như dependency của artifact chính hay không.
5. Nêu điều có thể thay đổi nếu publisher dùng metadata variant tùy chỉnh hoặc publish khác với `components["java"]`.

Không cần upload artifact lên kho thật để hoàn thành bài thực hành.

### Bài 3 — tìm lỗi bản phát hành

Một consumer thêm `com.example:report-core:1.3.0`. Code biên dịch bình thường, nhưng khi gọi phương thức `generate()` thì báo `NoClassDefFoundError: com/example/report/engine/Engine`. POM phát hành không có dependency tới `report-engine`, dù build của publisher có JAR này sẵn trong classpath test.

Hãy trả lời: lỗi xảy ra ở compile hay runtime? Phải kiểm tra metadata nào? Publisher nên sửa cấu hình dependency như thế nào nếu `Engine` là thành phần bắt buộc khi chạy? Sau khi sửa, cần xác minh bản phát hành mới từ môi trường consumer như thế nào?

### Câu hỏi tự đánh giá

1. Khi một kiểu từ thư viện khác xuất hiện trong public API, vì sao `implementation` có thể không phù hợp?
2. `runtimeOnly` và `compileOnly` khác nhau ở classpath nào?
3. Vì sao POM do Gradle `java-library` sinh ra có thể đặt `implementation` dưới scope `runtime`, trong khi Maven project thuần thường cần `compile` để build mã tham chiếu dependency?
4. `optional=true` có tự động cài dependency cho mọi consumer hay không?
5. `dependencyManagement` có tự thêm dependency vào classpath không?
6. Khi Gradle consumer chạy được nhưng Maven consumer lỗi, cần so sánh những loại metadata nào?
7. Điều gì trong pipeline chứng minh tốt hơn rằng dependency metadata của bản phát hành phản ánh đúng API và nhu cầu chạy thực tế?

Giữ thông tin phụ thuộc đúng nghĩa là **mỗi thư viện được công bố với những ràng buộc mà consumer thực sự cần để biên dịch, chạy và tích hợp**. Đó là một phần của trách nhiệm publisher khi đưa thư viện JVM lên Maven Central, đồng thời là cơ sở để consumer kiểm chứng bản phát hành một cách chủ động và có thể tái hiện.
