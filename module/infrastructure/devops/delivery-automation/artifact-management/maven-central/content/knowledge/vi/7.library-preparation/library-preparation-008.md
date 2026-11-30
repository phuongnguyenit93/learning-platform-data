# Phân biệt build thành công với sẵn sàng phát hành cho người dùng bên ngoài

## 1. Build xanh chưa có nghĩa là thư viện đã sẵn sàng phát hành

Giả sử nhóm phát triển thư viện JVM `slugify-core`. Lệnh `mvn clean verify` hoặc `./gradlew clean build` chạy thành công trên máy lập trình viên. Điều đó cho biết một tập tác vụ build đã hoàn thành trong **môi trường và cấu hình hiện tại**. Nó chưa chứng minh rằng một người dùng bên ngoài có thể tìm, tải, biên dịch, chạy và nâng cấp thư viện một cách an toàn.

Một build có thể xanh trong khi:

- POM thiếu license, URL dự án, SCM hoặc khai báo dependency cần thiết.
- JAR chạy được trong module nội bộ nhưng thiếu class, resource hoặc dependency khi người dùng tiêu thụ độc lập.
- Build dùng artifact đã có trong cache hoặc repository nội bộ, còn consumer bên ngoài không thể tải dependency đó.
- Thư viện biên dịch bằng JDK mới nhưng bytecode hoặc API lại không tương thích với JDK tối thiểu đã công bố.
- Thay đổi một method public làm ứng dụng cũ gặp lỗi liên kết dù unit test của repository vẫn qua.
- Sources/Javadoc JAR, chữ ký, checksum hoặc thông tin namespace chưa sẵn sàng cho quy trình Maven Central.
- Release không có hướng dẫn nâng cấp, license không rõ hoặc version không phản ánh mức độ thay đổi API.

**Build thành công** là bằng chứng rằng các bước build và kiểm thử được cấu hình đã qua. **Sẵn sàng phát hành** là bằng chứng rằng artifact có thể được nhận diện, kiểm tra, phân phối, sử dụng và duy trì bởi người dùng không có quyền truy cập vào môi trường nội bộ của nhóm.

Trong module DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL, mục tiêu là chuẩn bị thư viện JVM có GAV rõ ràng, namespace được xác minh, POM và chữ ký hợp lệ, đồng thời kiểm chứng release qua Maven, Gradle và CI/CD. Vì thế, quyết định phát hành phải xét cả sản phẩm build lẫn trải nghiệm của consumer.

~~~mermaid
flowchart TD
    A["Mã nguồn và tag release"] --> B["Build / compile / test"]
    B --> C{"Build xanh?"}
    C -->|Không| X["Sửa lỗi build"]
    X --> B
    C -->|Có| D["Kiểm tra API, JDK và compatibility"]
    D --> E["Kiểm tra JAR, POM, sources, Javadoc"]
    E --> F["Kiểm tra dependency, license, security"]
    F --> G["Ký, checksum, provenance và namespace"]
    G --> H["Thử tiêu thụ độc lập bằng Maven và Gradle"]
    H --> I{"Release gates đều đạt?"}
    I -->|Không| J["Sửa và tạo candidate mới"]
    J --> B
    I -->|Có| K["Upload và validate trên Central Portal"]
    K --> L["Publish và kiểm chứng artifact công khai"]
~~~

## 2. Các lớp bằng chứng cần có trước khi phát hành

Một release candidate tốt cần vượt qua nhiều lớp kiểm tra. Không phải dự án nào cũng cần cùng mức độ kiểm soát, nhưng mỗi nhóm nên ghi rõ tiêu chí nào áp dụng và ai chịu trách nhiệm.

| Lớp kiểm tra | Câu hỏi cần trả lời | Bằng chứng điển hình |
| --- | --- | --- |
| Build và test | Mã nguồn có biên dịch và hành xử đúng trong các tình huống đã kiểm thử? | CI log, test report, coverage theo chính sách |
| API và compatibility | Consumer cũ có tiếp tục biên dịch/chạy theo cam kết? | API diff, binary compatibility check, migration test |
| Runtime và JDK | Artifact có chạy trên các phiên bản Java đã công bố? | Test matrix, bytecode target, integration test |
| Package | JAR và các tệp phụ có đúng nội dung, tên và định dạng? | Danh sách artifact, manifest, sources/Javadoc JAR |
| Metadata | GAV, POM, license, SCM và dependency có chính xác? | Effective POM, POM đã đóng gói, dependency report |
| Supply chain | Có xác định được nguồn tạo artifact và kiểm tra tính toàn vẹn? | Chữ ký, checksum, SBOM/provenance nếu áp dụng |
| Consumer experience | Dự án ngoài có resolve và dùng được artifact? | Sample consumer Maven/Gradle, test từ cache trống |
| Publication | Namespace và bundle có được Portal chấp nhận, publish đúng GAV? | Portal deployment status, URL POM/JAR công khai |
| Vận hành release | Người dùng có biết thay đổi, cách nâng cấp và nơi báo lỗi? | Release notes, README, API docs, support channel |

Build pipeline thường chỉ tự động hóa tốt vài lớp đầu. Release pipeline cần mở rộng các bước sau để không biến “BUILD SUCCESS” thành một cam kết vượt quá bằng chứng thực tế.

## 3. Chốt danh tính release trước khi đóng gói

### 3.1. Một release phải truy ngược được về mã nguồn

Trước khi build bản phát hành, cần xác định:

- Repository và nhánh chứa mã nguồn chính thức.
- Commit chính xác dùng để tạo release.
- Tag bất biến hoặc được bảo vệ, ví dụ `v1.2.0`.
- Phiên bản GAV sẽ công bố.
- JDK, Gradle/Maven Wrapper và cấu hình build dùng trong CI.
- Người hoặc pipeline được phép phê duyệt và phát hành.

Ví dụ GAV minh họa:

~~~text
com.example.libs:slugify-core:1.2.0
~~~

Cùng một GAV release phải luôn chỉ đến cùng một nội dung. Không build lại rồi thay bytes dưới version đã công bố. Nếu phát hiện lỗi sau khi release, tạo version mới như `1.2.1` theo chính sách dự án và ghi rõ bản nào được thay thế.

### 3.2. Version phải phản ánh cam kết tương thích

Với thư viện có public API, Semantic Versioning là một quy ước hữu ích:

- **MAJOR:** thay đổi không tương thích với API/cách dùng đã công bố.
- **MINOR:** bổ sung chức năng tương thích ngược.
- **PATCH:** sửa lỗi tương thích ngược.

Ví dụ, nếu `1.2.0` đang được dùng rộng rãi, bổ sung một method mới thường có thể là `1.3.0`; sửa lỗi không thay đổi API có thể là `1.2.1`. Xóa một method public hoặc đổi kiểu tham số có thể cần major version mới.

SemVer chỉ hữu ích khi nhóm định nghĩa rõ phạm vi API và thực hiện đúng cam kết. Với thư viện JVM, cần cân nhắc cả binary compatibility, source compatibility và hành vi runtime; thay đổi có thể biên dịch được nhưng vẫn phá vỡ ứng dụng cũ ở runtime.

### 3.3. Release và snapshot có mục đích khác nhau

| Loại version | Mục đích | Cách dùng |
| --- | --- | --- |
| `1.2.0` | Bản release ổn định, nội dung cố định | Consumer có thể ghim và tái lập build |
| `1.3.0-SNAPSHOT` | Bản phát triển chưa chốt | Dùng ở môi trường thử nghiệm/repository snapshot riêng |
| `1.3.0-rc1` | Release candidate nếu dự án dùng quy ước này | Thử nghiệm trước khi công bố bản chính thức |

Không đưa dependency `SNAPSHOT` vào release công khai như thể nó là version bất biến. Nếu POM của thư viện phát hành trỏ đến snapshot hoặc repository nội bộ, người dùng ngoài tổ chức có thể không resolve được dependency.

## 4. Kiểm tra API và khả năng tương thích

### 4.1. Unit test không bao phủ mọi cam kết API

Giả sử thư viện đã phát hành:

~~~java
package com.example.slug;

public final class Slugify {
    public String convert(String input) {
        // ...
        return input;
    }
}
~~~

Ở phiên bản sau, tác giả đổi chữ ký:

~~~java
public String convert(CharSequence input) {
    // ...
    return input.toString();
}
~~~

Mã nguồn consumer có thể vẫn biên dịch khi gọi `convert("hello")`, nhưng bytecode cũ tìm method có descriptor nhận `String`. Nếu method cũ bị xóa, ứng dụng cũ có thể gặp `NoSuchMethodError` khi chạy. Unit test trong repository mới có thể không phát hiện vì tất cả test đã được biên dịch lại với API mới.

Với thư viện public, nên kiểm tra:

- **Binary compatibility:** bytecode đã biên dịch từ phiên bản cũ có còn liên kết được với phiên bản mới?
- **Source compatibility:** mã nguồn consumer cũ có còn biên dịch khi nâng dependency?
- **Behavioral compatibility:** kết quả, exception, side effect, thứ tự hoặc contract có thay đổi?
- **Serialization compatibility:** dữ liệu đã lưu có đọc lại được sau khi nâng version?
- **Module/package compatibility:** package, service provider, module descriptor và reflective access có thay đổi?
- **Thread-safety/performance contract:** nếu được công bố, các cam kết này có bị phá vỡ?

Các công cụ như Revapi hoặc japicmp có thể so sánh API/binary giữa hai bản JAR. Công cụ chỉ cung cấp tín hiệu; nhóm vẫn phải đánh giá mức độ ảnh hưởng theo API được cam kết công khai.

### 4.2. Dùng deprecation làm đường chuyển tiếp

Nếu muốn thay API cũ, có thể đánh dấu deprecated, thêm API mới và cung cấp hướng dẫn migration trước khi xóa ở major release:

~~~java
public final class Slugify {
    public String toSlug(CharSequence input) {
        // implementation
        return input.toString();
    }

    /**
     * @deprecated Use {@link #toSlug(CharSequence)}.
     */
    @Deprecated(since = "1.3.0", forRemoval = true)
    public String convert(String input) {
        return toSlug(input);
    }
}
~~~

Ví dụ này minh họa quy trình chuyển tiếp. Trước khi bật `forRemoval = true` hoặc xóa method, hãy kiểm tra chính sách hỗ trợ version và migration guide. Javadoc cần mô tả cách thay thế; release notes cần chỉ rõ mốc dự kiến loại bỏ.

### 4.3. Kiểm tra JDK và bytecode target

Thư viện compile thành công trên JDK mới không có nghĩa chạy được trên JDK cũ. Ví dụ, dự án đặt JDK 21 để compile nhưng tuyên bố hỗ trợ Java 17. Nếu bytecode hoặc API JDK 21 lọt vào artifact, consumer Java 17 có thể gặp lỗi tải class hoặc thiếu method.

Với Gradle, cấu hình toolchain và release target một cách rõ ràng:

~~~kotlin
plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

Ví dụ trên dùng JDK 21 làm toolchain nhưng phát hành bytecode/API theo Java 17. Chỉ làm vậy khi code thực sự tuân thủ API Java 17; cần chạy test trên JDK 17 để xác minh. Cấu hình `options.release` giúp compiler kiểm soát API platform target, nhưng không thay thế kiểm thử runtime trên JDK thấp nhất.

Với Maven, có thể cấu hình compiler plugin bằng `maven.compiler.release` hoặc thuộc tính tương đương của phiên bản plugin đang dùng:

~~~xml
<properties>
  <maven.compiler.release>17</maven.compiler.release>
  <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

Ghi rõ **JDK dùng để build** và **Java tối thiểu mà artifact hỗ trợ** trong tài liệu phát hành. Hai giá trị có thể khác nhau.

## 5. Kiểm thử artifact như một consumer độc lập

### 5.1. Tại sao cần sample consumer?

Unit test thường dùng classpath và cấu hình bên trong repository thư viện. Consumer bên ngoài chỉ thấy những gì artifact đã publish: JAR, POM, Gradle Module Metadata (nếu có), dependency bắc cầu và tài liệu công khai.

Một bài kiểm thử quan trọng là tạo project nhỏ ở thư mục riêng, không phụ thuộc vào source set của thư viện, rồi khai báo đúng GAV như người dùng sẽ làm.

Ví dụ Maven consumer:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.consumer</groupId>
  <artifactId>smoke-test</artifactId>
  <version>1.0.0</version>

  <dependencies>
    <dependency>
      <groupId>com.example.libs</groupId>
      <artifactId>slugify-core</artifactId>
      <version>1.2.0</version>
    </dependency>
  </dependencies>
</project>
~~~

Ví dụ Gradle consumer:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example.libs:slugify-core:1.2.0")
}
~~~

Các GAV `com.example.libs:slugify-core:1.2.0` ở đây là ví dụ giả định. Trước khi publish, consumer smoke test có thể lấy artifact từ local staging repository hoặc repository tạm đã được kiểm soát. Sau publish, chạy lại bằng GAV thực trên Maven Central để kiểm chứng đường phân phối công khai.

### 5.2. Thử từ cache trống

Nếu máy phát triển đã có JAR trong `~/.m2/repository` hoặc `~/.gradle/caches`, build có thể xanh dù repository từ xa không phục vụ được artifact. Vì vậy, smoke test release nên dùng môi trường sạch hoặc cache riêng.

Ví dụ Maven:

~~~bash
mvn -B -ntp -Dmaven.repo.local=.m2-consumer-repo clean verify
~~~

Ví dụ Gradle:

~~~bash
./gradlew --gradle-user-home .gradle-consumer-home clean build
~~~

Hai lệnh cần chạy trong **project consumer** có dependency đã khai báo. Cache riêng giúp phát hiện việc vô tình phụ thuộc vào artifact đã tải từ trước. Nếu dùng mirror/proxy nội bộ, ghi nhận rõ repository nguồn để kết quả không bị hiểu nhầm là đã tải trực tiếp từ Central.

### 5.3. Kiểm tra cả compile và runtime

Smoke test không nên chỉ kiểm tra dependency có tải được. Consumer cần gọi một API public thực sự, ví dụ:

~~~java
import com.example.slug.Slugify;

public class SmokeTest {
    public static void main(String[] args) {
        String value = new Slugify().toSlug("Hello Maven Central");
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Unexpected library result");
        }
    }
}
~~~

Thực hiện compile, test và chạy chương trình trong project consumer. Điều này giúp phát hiện:

- Class public hoặc resource bị thiếu khỏi JAR.
- Dependency bắc cầu không có trong POM/metadata.
- Dependency bị khai báo sai scope (compile/runtime/test).
- API public không hoạt động như tài liệu.
- JAR chỉ chạy được khi có file hoặc cấu hình nội bộ của repository gốc.

Với thư viện plugin, annotation processor, JDBC driver, SPI hoặc module Java, cần thêm smoke test cho cơ chế tải tương ứng; một lệnh gọi method đơn giản chưa đủ.

## 6. Kiểm tra package và bộ artifact phát hành

### 6.1. JAR chính phải chứa đúng nội dung

Kiểm tra JAR được tạo từ commit/tag release:

~~~bash
jar tf target/slugify-core-1.2.0.jar
~~~

Với Gradle, đường dẫn thường nằm trong `build/libs/`. Với Maven, thường nằm trong `target/`. Đường dẫn thực tế phụ thuộc cấu hình project.

Cần kiểm tra:

- Package/class public mong đợi có trong JAR.
- Resource, service descriptor và file cấu hình cần thiết được đóng gói.
- Không chứa secret, file local, log, cache hoặc class debug không mong muốn.
- Manifest có thông tin phù hợp nếu dự án cần.
- Không có class trùng hoặc artifact phụ bị đặt sai tên.
- Version, tên JAR và GAV nhất quán.

### 6.2. Bộ tệp publish

Một thư viện Java có packaging `jar` thường cần chuẩn bị:

| Tệp | Mục đích |
| --- | --- |
| `slugify-core-1.2.0.jar` | Artifact bytecode chính |
| `slugify-core-1.2.0.pom` | GAV, metadata dự án và dependency |
| `slugify-core-1.2.0-sources.jar` | Mã nguồn để IDE và người dùng tra cứu |
| `slugify-core-1.2.0-javadoc.jar` | Javadoc API |
| `*.asc` | Chữ ký GPG/PGP của artifact theo yêu cầu publish |
| Checksum | Giúp kiểm tra nội dung tải về có khớp giá trị được công bố |

Yêu cầu chính xác tùy loại packaging và quy định Central Portal tại thời điểm phát hành. Ví dụ BOM có packaging `pom` khác thư viện JAR. Không tự suy ra mọi loại artifact phải có cùng tập file; hãy xác minh theo yêu cầu hiện hành của Sonatype.

Sources/Javadoc không chỉ để “đủ thủ tục”. Chúng giúp consumer đọc implementation, debug trong IDE và hiểu API. Nếu Javadoc task fail vì lỗi doclint, cần quyết định sửa lỗi tài liệu hoặc cấu hình ngoại lệ có lý do; không nên âm thầm phát hành Javadoc rỗng.

## 7. POM phải mô tả đúng cách consumer sử dụng thư viện

### 7.1. POM là hợp đồng metadata

POM giúp Maven và các công cụ đọc Maven metadata xác định artifact, dependency và thông tin dự án. Ví dụ rút gọn:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.libs</groupId>
  <artifactId>slugify-core</artifactId>
  <version>1.2.0</version>
  <packaging>jar</packaging>

  <name>Slugify Core</name>
  <description>Java library for URL-friendly slugs.</description>
  <url>https://example.com/slugify-core</url>

  <licenses>
    <license>
      <name>Apache License, Version 2.0</name>
      <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
    </license>
  </licenses>

  <developers>
    <developer>
      <id>example-team</id>
      <name>Example Team</name>
    </developer>
  </developers>

  <scm>
    <connection>scm:git:https://github.com/example/slugify-core.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/example/slugify-core.git</developerConnection>
    <url>https://github.com/example/slugify-core</url>
    <tag>v1.2.0</tag>
  </scm>
</project>
~~~

Các địa chỉ và danh tính ở ví dụ phải được thay bằng thông tin thật. POM hợp lệ XML chưa chắc đủ điều kiện publish; cần kiểm tra metadata bắt buộc, license, SCM, namespace và bộ artifact theo quy định Central.

### 7.2. Dependency scope phải đúng

Một lỗi thường gặp là khai báo dependency phục vụ test như dependency production hoặc quên runtime dependency.

| Ý định | Maven scope thường dùng | Tác động khái quát |
| --- | --- | --- |
| API/implementation cần cho consumer | `compile` (mặc định) | Có trong compile và runtime graph |
| Chỉ cần lúc chạy, không cần compile consumer | `runtime` | Có trong runtime graph |
| Chỉ cần để biên dịch thư viện, consumer phải tự cung cấp | `provided` | Không được truyền như runtime dependency thông thường |
| Chỉ dùng trong test | `test` | Không truyền cho consumer |
| Dependency tùy chọn | `optional` | Không mặc định truyền bắc cầu như dependency thường |

Với Gradle `java-library`, lựa chọn `api` và `implementation` còn thể hiện dependency có thuộc public API của thư viện hay chỉ là chi tiết triển khai. Khi publish, Gradle chuyển thông tin dependency sang metadata tương ứng. Hãy thử consumer bằng Maven lẫn Gradle nếu thư viện công bố hỗ trợ cả hai.

### 7.3. Không để lộ repository nội bộ

Kiểm tra POM đã đóng gói để chắc chắn không chứa:

- URL repository chỉ truy cập được trong VPN.
- Dependency tọa độ snapshot chưa được publish công khai.
- File path, username, token hoặc secret.
- Version range hoặc dynamic version ngoài chủ đích.
- Dependency được resolve từ repository cá nhân nhưng không có nguồn công khai tương ứng.

Nếu tổ chức dùng Nexus/Artifactory, repository nội bộ có thể là proxy upstream trong build. Điều đó không có nghĩa consumer công khai sẽ tự biết URL nội bộ ấy. Artifact công khai phải tham chiếu dependency mà người dùng ngoài có thể resolve theo repository và chính sách được công bố.

## 8. License, tài liệu và khả năng sử dụng bên ngoài

### 8.1. License phải rõ ràng

Người dùng bên ngoài cần biết họ được phép sử dụng, sửa đổi, phân phối thư viện theo điều kiện nào. Trước phát hành:

- Xác định license áp dụng cho mã nguồn, tài liệu, ví dụ và tài sản đi kèm.
- Đưa file license và notice bắt buộc vào source repository/package theo chính sách dự án.
- Khai báo license đúng trong POM và trang dự án.
- Kiểm tra dependency bắc cầu và nghĩa vụ license của chúng theo quy trình pháp lý/tổ chức.
- Không ghi một license trong POM nhưng phát hành file LICENSE khác nội dung.

Một trường `<license>` trong POM là metadata hỗ trợ khám phá, không tự thay thế văn bản license hoặc đánh giá tuân thủ.

### 8.2. Tài liệu tối thiểu cho consumer

README hoặc trang dự án nên trả lời:

1. Thư viện giải quyết vấn đề gì, phạm vi hỗ trợ là gì?
2. Yêu cầu JDK tối thiểu và build tool nào đã kiểm chứng?
3. GAV và snippet khai báo dependency Maven/Gradle?
4. Ví dụ API ngắn có thể chạy được?
5. Có giới hạn, cấu hình hoặc dependency runtime nào?
6. Chính sách versioning, compatibility và deprecation ra sao?
7. Changelog, migration guide, license và kênh báo lỗi ở đâu?

Ví dụ snippet:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example.libs:slugify-core:1.2.0")
}
~~~

Ví dụ này chỉ có ý nghĩa sau khi artifact thực sự được publish tại GAV tương ứng. Trước đó, hãy dùng GAV của candidate trên staging/local repository và ghi rõ trạng thái thử nghiệm.

### 8.3. Release notes phải mô tả thay đổi người dùng cảm nhận

Release notes nên ghi:

- Tính năng hoặc bug fix quan trọng.
- Breaking changes và API bị deprecated/removed.
- Version JDK tối thiểu và thay đổi dependency.
- Hướng dẫn migration có thể thực hiện.
- Known issues hoặc giới hạn còn lại.
- Commit/tag hoặc liên kết tài liệu phát hành.

Đừng chỉ liệt kê tên ticket nội bộ. Người dùng bên ngoài cần hiểu tác động tới mã nguồn và cách nâng cấp mà không phải truy cập issue tracker riêng của công ty.

## 9. Bảo mật và nguồn gốc artifact

### 9.1. Chữ ký và checksum giải quyết việc gì?

Chữ ký GPG/PGP cho phép người nhận kiểm tra tệp có khớp với chữ ký được tạo bởi private key tương ứng hay không. Giá trị xác thực phụ thuộc vào việc người nhận có **tin đúng public key** và liên kết khóa đó với nhà phát hành một cách đáng tin.

Checksum giúp phát hiện bytes bị thay đổi so với giá trị tham chiếu. Nếu checksum và tệp đều lấy từ cùng một nguồn bị xâm nhập, checksum không tự chứng minh nguồn gốc.

Hai cơ chế này hỗ trợ kiểm tra tính toàn vẹn/nguồn ký, nhưng không chứng minh rằng mã nguồn không có lỗi hoặc an toàn tuyệt đối.

### 9.2. Quản lý bí mật phát hành

- Private key và passphrase chỉ được truy cập trong môi trường ký đã kiểm soát.
- Central Portal user token lưu trong secret store của CI, không commit vào Git.
- Phân quyền publish theo nguyên tắc tối thiểu; hạn chế ai có thể tạo tag và kích hoạt release.
- Không in secret hoặc nội dung key vào log.
- Có quy trình thu hồi/luân chuyển token và xử lý khóa ký bị lộ.
- Tách quyền chạy CI pull request khỏi quyền phát hành production.

### 9.3. SBOM và provenance

Với dự án có yêu cầu supply chain, cân nhắc đính kèm hoặc lưu cùng release:

- **SBOM**: danh sách thành phần và dependency có trong sản phẩm.
- **Build provenance/attestation**: thông tin commit, builder, workflow và điều kiện tạo artifact.
- **Test reports**: kết quả kiểm thử gắn với commit/tag.
- **Verification metadata**: checksum/chữ ký đã được tin cậy theo chính sách.

Những tài liệu này giúp nhóm vận hành truy vết khi có CVE hoặc sự cố. Không phải mọi dự án đều cần công bố cùng mức chi tiết; hãy áp dụng chính sách tổ chức và tránh đưa thông tin bí mật vào SBOM/provenance công khai.

## 10. Kiểm tra namespace và điều kiện publish trên Maven Central

Trước khi upload:

1. Namespace của `groupId` đã được đăng ký/xác minh trong Sonatype Central Portal.
2. Tài khoản hoặc token dùng publish có quyền phù hợp với namespace.
3. POM có GAV đúng và metadata dự án đầy đủ.
4. Bundle có JAR, POM, sources/Javadoc (nếu yêu cầu), chữ ký và checksum theo quy định hiện hành.
5. Version release chưa bị dùng cho một nội dung khác.
6. CI build từ tag/commit đã review, không phải một thư mục làm việc tùy ý.
7. POM và dependency không lộ repository nội bộ hay snapshot.
8. Có người chịu trách nhiệm xem trạng thái validation và publish.

Central Portal có thể từ chối bundle khi thiếu metadata, sai namespace, thiếu tệp hoặc chữ ký không hợp lệ. Hãy đọc lỗi validation cụ thể và sửa nguyên nhân trong cấu hình/build; không sửa tay nội dung đã ký sau đó vì sẽ làm chữ ký không còn khớp.

### 10.1. Upload, validate và publish là các bước khác nhau

Một lệnh deploy hoặc thao tác upload thành công chỉ chứng minh Portal đã tiếp nhận yêu cầu ở mức tương ứng. Cần kiểm tra deployment status trên Portal, chờ validation hoàn tất và thực hiện publish theo chính sách tự động/thủ công của dự án.

Các trạng thái API có thể bao gồm `VALIDATING`, `VALIDATED`, `PUBLISHING`, `PUBLISHED` hoặc `FAILED`. Trạng thái và quy trình giao diện có thể thay đổi theo dịch vụ; dùng trạng thái hiện tại của Portal làm nguồn quyết định.

Sau publish:

- Truy cập POM/JAR theo URL repository và GAV đã phát hành.
- Thử resolve từ project consumer với cache trống.
- Kiểm tra trang Central Search sau khi index cập nhật; không nhầm độ trễ chỉ mục với trạng thái upload.
- Ghi nhận release URL, deployment id, tag, commit và kết quả smoke test.

Artifact release công khai trên Maven Central là bất biến. Nếu sai nội dung, phát hành version mới và hướng dẫn người dùng chuyển sang bản sửa.

## 11. Xây dựng release pipeline có cổng kiểm soát

Một pipeline mẫu:

~~~mermaid
flowchart TD
    A["Protected tag / release commit"] --> B["Clean build trong CI"]
    B --> C["Unit + integration tests"]
    C --> D["API compatibility + JDK matrix"]
    D --> E["Package JAR, POM, sources, Javadoc"]
    E --> F["Inspect metadata, license, dependencies"]
    F --> G["Sign + checksums + provenance nếu áp dụng"]
    G --> H["Consumer smoke test từ staging"]
    H --> I{"Release review"}
    I -->|Từ chối| J["Sửa và tạo candidate mới"]
    J --> B
    I -->|Duyệt| K["Upload Central Portal"]
    K --> L["Validate / publish"]
    L --> M["Remote consumer test và lưu release evidence"]
~~~

Các bước nên có điều kiện dừng:

| Gate | Điều kiện PASS | Nếu FAIL |
| --- | --- | --- |
| Source gate | Tag trỏ đúng commit, working tree/build input xác định | Dừng release, chốt lại nguồn |
| Test gate | Unit/integration test đạt và JDK matrix theo cam kết | Sửa code hoặc điều chỉnh support policy |
| API gate | Không có breaking change ngoài dự kiến/version | Đổi version hoặc cung cấp migration path |
| Package gate | JAR/POM/sources/Javadoc đúng, không lộ file thừa | Sửa plugin/package task và build lại |
| Metadata gate | GAV, POM, dependency, license, SCM đúng | Sửa metadata trước khi ký |
| Security gate | Chữ ký/checksum và kiểm tra supply chain đạt chính sách | Điều tra khóa, bytes, dependency |
| Consumer gate | Maven và Gradle resolve, compile, test, run từ cache sạch | Sửa POM/Gradle metadata/package |
| Publish gate | Namespace hợp lệ, Portal validation và publish thành công | Đọc lỗi Portal, sửa candidate |
| Remote gate | POM/JAR tải được và release notes công khai | Giữ thông báo release, điều tra phân phối |

Không nên cấp token publish cho job chạy trên mọi pull request. Chỉ workflow gắn tag/release đã được bảo vệ và phê duyệt mới nên có quyền ký và publish.

## 12. Checklist quyết định release-ready

Trước khi phát hành, reviewer có thể dùng checklist sau. Một ô chỉ được đánh dấu khi có bằng chứng kiểm tra tương ứng.

### Mã nguồn và compatibility

- [ ] Release tag và commit được xác định, review và bảo vệ.
- [ ] Version phản ánh đúng mức thay đổi API.
- [ ] API/binary compatibility được kiểm tra theo cam kết dự án.
- [ ] JDK tối thiểu và bytecode target được ghi rõ.
- [ ] Test chạy trên các JDK/build tool quan trọng.

### Artifact và metadata

- [ ] JAR chứa đúng class/resource, không có secret hoặc file nội bộ.
- [ ] GAV, tên file và version khớp.
- [ ] POM có mô tả, URL, license, developer, SCM và dependency đúng.
- [ ] Dependency scope/optional/exclusion phù hợp.
- [ ] Không có dependency snapshot hoặc repository chỉ dùng nội bộ.
- [ ] Sources/Javadoc JAR có nội dung hữu ích và được tạo đúng.
- [ ] Gradle Module Metadata (nếu publish) phản ánh đúng variant/capability/dependency.

### Bảo mật và publish

- [ ] Namespace/groupId được xác minh và token có quyền publish.
- [ ] Chữ ký được tạo bằng khóa được quản lý an toàn.
- [ ] Checksum và verification policy được áp dụng.
- [ ] SBOM/provenance được tạo nếu chính sách yêu cầu.
- [ ] Portal validation đạt và deployment đã publish.
- [ ] Artifact công khai được kiểm tra qua URL repository chính thức.

### Trải nghiệm consumer

- [ ] Maven consumer độc lập resolve GAV và build thành công.
- [ ] Gradle consumer độc lập resolve GAV và build thành công.
- [ ] Smoke test gọi được API public ở compile và runtime.
- [ ] Test thực hiện từ cache sạch hoặc môi trường cô lập.
- [ ] README, API docs, release notes, migration guide và license truy cập được.

Nếu có một mục không áp dụng, ghi rõ lý do và người chấp nhận ngoại lệ. “Đã chạy build thành công” không phải lý do để bỏ qua một release gate liên quan trực tiếp đến consumer.

## 13. Chẩn đoán: build xanh nhưng consumer không dùng được

| Triệu chứng bên ngoài | Nguyên nhân thường gặp | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| Maven/Gradle báo không tìm thấy GAV | Chưa publish, sai GAV, Portal chưa publish hoặc index/repository chưa cập nhật | Portal status và URL POM/JAR |
| Consumer compile lỗi thiếu class | JAR đóng gói thiếu class hoặc sai artifact/classifier | `jar tf`, JAR remote, compile smoke test |
| Runtime lỗi `NoClassDefFoundError` | Dependency runtime thiếu/scope sai hoặc dependency bắc cầu không có | POM, Gradle metadata, runtimeClasspath |
| Runtime lỗi `NoSuchMethodError` | Binary incompatibility hoặc chọn dependency version khác | API diff, dependencyInsight, compatibility test |
| Java version lỗi khi tải class | Bytecode target cao hơn JDK consumer | `javap -verbose`, compiler release, JDK matrix |
| IDE không hiển thị source/Javadoc | Sources/Javadoc JAR thiếu hoặc publish sai tên | Repository directory và classifier |
| Người dùng không đọc được POM dependency | Metadata sai hoặc dependency nằm trong repository nội bộ | POM remote, effective POM, repository configuration |
| Portal từ chối release | Namespace, POM, chữ ký hoặc bundle thiếu/sai | Validation report, danh sách file và key |
| Máy tác giả chạy, máy sạch fail | Cache che lỗi, local artifact hoặc mirror nội bộ | Test với cache trống và repository được phép |
| Version mới phá ứng dụng cũ | API/behavior compatibility chưa được kiểm tra | API diff, migration test, release notes |

Cách chẩn đoán hiệu quả là lần theo đúng đường đi của consumer: **GAV → repository → POM/metadata → dependency graph → classpath → runtime behavior**. Không phải mọi lỗi sau release đều do Maven Central; nhiều lỗi bắt nguồn từ package hoặc metadata đã được tạo trước khi upload.

## 14. Câu hỏi tự đánh giá

1. `mvn clean verify` thành công chứng minh điều gì, và những điều gì vẫn chưa được chứng minh?
2. Vì sao unit test trong repository không phát hiện được mọi lỗi binary compatibility của thư viện đã phát hành?
3. Nếu thư viện compile bằng JDK 21 nhưng công bố hỗ trợ Java 17, cần cấu hình và kiểm thử gì?
4. Một POM hợp lệ XML nhưng chứa dependency từ repository nội bộ có thể gây hậu quả gì cho consumer?
5. Vì sao cần sample consumer chạy từ cache sạch bằng cả Maven và Gradle?
6. Chữ ký và checksum chứng minh điều gì, và không chứng minh điều gì?
7. Tại sao upload thành công không đồng nghĩa artifact đã được publish công khai?
8. Nếu phát hiện lỗi sau khi GAV đã được phát hành lên Maven Central, cần xử lý version và hướng dẫn người dùng ra sao?

## Tài liệu tham khảo

- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): metadata POM, sources/Javadoc, checksum và chữ ký.
- Sonatype — [Register a Namespace](https://central.sonatype.org/register/namespace/): đăng ký và xác minh namespace.
- Sonatype — [Publishing with the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): cấu hình publish qua Central Portal.
- Sonatype — [Publishing with Gradle](https://central.sonatype.org/publish/publish-portal-gradle/): tích hợp Gradle và Central Portal.
- Sonatype — [Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): nguyên tắc bất biến của artifact đã publish.
- Apache Maven — [Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): các phase và ý nghĩa của verify/deploy.
- Apache Maven — [POM Reference](https://maven.apache.org/pom.html): cấu trúc metadata và dependency trong POM.
- Gradle — [Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): chọn JDK cho build.
- Gradle — [Publishing Libraries](https://docs.gradle.org/current/userguide/publishing_setup.html): chuẩn bị và xuất bản thư viện.
- Gradle — [Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): kiểm tra checksum/chữ ký dependency.
- Semantic Versioning — [2.0.0](https://semver.org/spec/v2.0.0.html): quy ước MAJOR/MINOR/PATCH.
- Revapi — [Project Documentation](https://revapi.org/): phân tích thay đổi API và compatibility.

