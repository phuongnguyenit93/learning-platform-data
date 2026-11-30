# Phân biệt POM với Gradle Module Metadata

Khi một thư viện JVM được phát hành lên Maven Central, các tệp JAR chỉ chứa sản phẩm đã biên dịch. Công cụ build còn cần **siêu dữ liệu (metadata)** để biết tọa độ của thư viện, phụ thuộc nào phải tải tiếp và cách lựa chọn thành phần phù hợp. Hai định dạng thường gặp là **Maven POM** (`.pom`) và **Gradle Module Metadata** (`.module`). Chúng có thể mô tả cùng một bản phát hành nhưng biểu diễn thông tin ở độ chi tiết khác nhau.

Trong chương **Phụ thuộc và siêu dữ liệu** của module `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL`, việc hiểu sự khác nhau này giúp người học sử dụng Maven/Gradle đúng cách, thiết kế bản phát hành thư viện JVM có nguồn gốc rõ ràng và kiểm chứng kết quả phân phối trên Maven Central bằng CI/CD.

## 1. Hai tệp metadata cho cùng một tọa độ

Xét tọa độ GAV giả định:

```text
dev.acme:retry-client:1.6.0
```

Theo Maven Repository Layout, các tệp có thể xuất hiện trong cùng thư mục phiên bản:

```text
dev/acme/retry-client/1.6.0/
├── retry-client-1.6.0.pom
├── retry-client-1.6.0.module
├── retry-client-1.6.0.jar
├── retry-client-1.6.0-sources.jar
├── retry-client-1.6.0-javadoc.jar
└── ... (chữ ký, checksum nếu có)
```

Đây là ví dụ cấu trúc, không khẳng định GAV trên đã tồn tại trên Maven Central.

- **POM** là tệp XML mô tả mô hình dự án Maven. Maven dựa vào POM để nhận diện artifact và giải quyết phụ thuộc; Gradle cũng đọc POM khi dùng repository kiểu Maven.
- **Gradle Module Metadata (GMM)** là tệp JSON có định dạng riêng của Gradle. Nó có thể mô tả **nhiều variant** của một component, thuộc tính của từng variant, dependency tương ứng, dependency constraints và thông tin bổ sung mà POM truyền thống không diễn đạt đầy đủ.
- **JAR** là tệp nhị phân được sử dụng; bản thân JAR không thay cho metadata về dependency, license hay các variant.

Tên `.pom` và `.module` cùng mang `artifactId-version` vì chúng thuộc **cùng GAV**. Việc có `.module` không tạo ra version mới và cũng không tự động làm `.pom` trở nên không cần thiết. Một thư viện được phát hành bằng Maven có thể chỉ có POM; một thư viện được phát hành bằng Gradle có thể cung cấp cả hai.

## 2. Maven POM biểu diễn những gì?

POM là XML tuân theo Maven Project Object Model. Nó có các trường như `groupId`, `artifactId`, `version`, `packaging`, metadata dự án, thông tin nhà phát triển, giấy phép, SCM, dependencies và dependency management.

Ví dụ POM **rút gọn để học tập** của `dev.acme:retry-client:1.6.0`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>dev.acme</groupId>
  <artifactId>retry-client</artifactId>
  <version>1.6.0</version>
  <packaging>jar</packaging>

  <dependencies>
    <dependency>
      <groupId>dev.acme</groupId>
      <artifactId>retry-api</artifactId>
      <version>1.2.0</version>
      <scope>compile</scope>
    </dependency>
    <dependency>
      <groupId>dev.acme</groupId>
      <artifactId>retry-transport</artifactId>
      <version>2.1.0</version>
      <scope>runtime</scope>
    </dependency>
  </dependencies>
</project>
```

Ví dụ này có chủ ý bỏ qua các trường POM cần thiết khác khi xuất bản thực tế lên Maven Central, chẳng hạn tên/mô tả dự án, URL, license, developer và SCM.

Trong trường `dependencies`, Maven sử dụng **scope** để điều khiển sự xuất hiện của dependency trên các classpath. Một số scope thường gặp:

| Scope trong POM | Ý nghĩa chính |
| --- | --- |
| `compile` | Có mặt khi biên dịch, kiểm thử và chạy; thường được truyền theo dependency graph. |
| `runtime` | Cần khi chạy và kiểm thử; không phải dependency dùng để biên dịch trực tiếp mã của consumer. |
| `provided` | Cần để biên dịch/kiểm thử nhưng được kỳ vọng môi trường chạy cung cấp; không truyền như dependency runtime thông thường của người tiêu thụ. |
| `test` | Chỉ dùng trong quá trình kiểm thử của dự án khai báo; không truyền cho consumer. |
| `optional=true` | Dependency được khai báo là tùy chọn; consumer thường phải chủ động thêm nếu tính năng tương ứng cần nó. |

POM còn có thể sử dụng `dependencyManagement` để quản lý phiên bản, `<exclusions>` để loại phụ thuộc bắc cầu và `<parent>` để kế thừa cấu hình. Một BOM thường là artifact có `packaging=pom`, được nhập trong `dependencyManagement` bằng `type=pom` và `scope=import`.

**Giới hạn cốt lõi:** POM trình bày phụ thuộc chủ yếu qua các scope và một số trường bổ sung. Nó không có cùng mô hình chọn variant theo thuộc tính chi tiết như Gradle. Vì vậy, nếu một thư viện công bố nhiều biến thể tương thích với những môi trường khác nhau, POM thường chỉ cung cấp một cách nhìn đơn giản hơn về bản phát hành.

## 3. Gradle Module Metadata mô tả các variant

Gradle Module Metadata là JSON do Gradle tạo khi xuất bản một component có cấu hình phù hợp. Khái niệm quan trọng nhất của GMM là **variant**: một cách dùng cụ thể của cùng component, đi kèm các thuộc tính và phụ thuộc tương ứng.

Ví dụ một thư viện Java có thể công bố:

- `apiElements`: variant dành cho classpath biên dịch của consumer.
- `runtimeElements`: variant dành cho classpath chạy của consumer.
- Các variant bổ sung cho mã nguồn, tài liệu, nền tảng, bộ JDK, tính năng hoặc mục tiêu khác khi producer thực sự cấu hình chúng.

Dưới đây là **trích đoạn JSON minh họa**, được lược bỏ các trường sinh tự động và các chi tiết kiểm tra tệp; không dùng nguyên đoạn này để upload thủ công:

```json
{
  "formatVersion": "1.1",
  "component": {
    "group": "dev.acme",
    "module": "retry-client",
    "version": "1.6.0"
  },
  "variants": [
    {
      "name": "apiElements",
      "attributes": {
        "org.gradle.category": "library",
        "org.gradle.usage": "java-api",
        "org.gradle.libraryelements": "jar",
        "org.gradle.jvm.version": 11
      },
      "dependencies": [
        {
          "group": "dev.acme",
          "module": "retry-api",
          "version": { "requires": "1.2.0" }
        }
      ],
      "files": [
        {
          "name": "retry-client-1.6.0.jar",
          "url": "retry-client-1.6.0.jar"
        }
      ]
    },
    {
      "name": "runtimeElements",
      "attributes": {
        "org.gradle.category": "library",
        "org.gradle.usage": "java-runtime",
        "org.gradle.libraryelements": "jar",
        "org.gradle.jvm.version": 11
      },
      "dependencies": [
        {
          "group": "dev.acme",
          "module": "retry-api",
          "version": { "requires": "1.2.0" }
        },
        {
          "group": "dev.acme",
          "module": "retry-transport",
          "version": { "requires": "2.1.0" }
        }
      ],
      "files": [
        {
          "name": "retry-client-1.6.0.jar",
          "url": "retry-client-1.6.0.jar"
        }
      ]
    }
  ]
}
```

Hai variant trên cùng tham chiếu **một JAR**, nhưng cung cấp **hai tập dependency** khác nhau tùy classpath được yêu cầu. Một bản phát hành khác cũng có thể đưa các JAR khác nhau vào các variant; người học không nên mặc định mỗi variant nhất thiết có một JAR riêng.

| Thuộc tính / trường GMM | Vai trò |
| --- | --- |
| `component.group/module/version` | Xác định component; `module` tương ứng với tên artifact trong GAV. |
| `variants[].name` | Tên variant do producer công bố, chẳng hạn `apiElements`. |
| `org.gradle.usage` | Mô tả cách dùng, thường là `java-api` hoặc `java-runtime`. |
| `org.gradle.jvm.version` | Mức JVM tối thiểu mà variant được khai báo tương thích; cần phân biệt với JDK đang chạy công cụ build. |
| `org.gradle.category` | Loại thành phần, chẳng hạn `library` hoặc `platform`. |
| `dependencies` | Tập phụ thuộc được công bố cho riêng variant. |
| `dependencyConstraints` | Các ràng buộc phiên bản đối với dependency, nếu producer công bố. |
| `files` | Những tệp thực tế gắn với variant, gồm tên/đường dẫn và có thể có kích thước, checksum. |
| `capabilities` | Khả năng mà variant cung cấp; giúp Gradle phát hiện và giải quyết xung đột giữa các component/variant cung cấp cùng capability. |

GMM còn có thể biểu diễn các yêu cầu phiên bản phong phú hơn như `requires`, `prefers` và `strictly` (tùy trường hợp), cùng các thuộc tính chọn biến thể dành cho những hệ sinh thái phức tạp như Android hoặc Kotlin Multiplatform. Những chi tiết này giải thích vì sao chỉ nhìn vào POM có thể chưa hiểu hết cách Gradle resolve một thư viện.

## 4. Khác biệt quan trọng: scope của Maven và variant của Gradle

Giả sử người phát triển sử dụng plugin `java-library` trong Gradle:

```kotlin
plugins {
    `java-library`
}

dependencies {
    api("dev.acme:retry-api:1.2.0")
    implementation("dev.acme:retry-transport:2.1.0")
    runtimeOnly("dev.acme:metrics-agent:3.0.0")
}
```

Ba cấu hình dependency có mục đích khác nhau:

- `api` là phần thư viện công khai cần cho việc biên dịch mã consumer, đồng thời cần trong runtime.
- `implementation` phục vụ việc hiện thực thư viện; consumer không được đưa dependency này lên compile classpath chỉ vì thư viện phụ thuộc vào nó, nhưng dependency thường cần ở runtime.
- `runtimeOnly` chỉ cần khi chạy, ví dụ implementation/plugin được nạp trong runtime.

Khi xuất bản component Java, Gradle có thể thể hiện các nhóm phụ thuộc này dưới những variant khác nhau trong `.module`. Đối với POM, Gradle cần **ánh xạ** mô hình trên sang các scope mà Maven hiểu; thông thường dependency `api` thành `compile`, còn `implementation` và `runtimeOnly` thành `runtime`. Cách ánh xạ cụ thể còn phụ thuộc plugin/component và cấu hình công bố; cần xem tệp POM sinh ra để xác nhận.

Điều này không có nghĩa Maven luôn thiếu dependency cần thiết: với một thư viện Java đơn giản, các scope trong POM có thể đủ để compile và chạy đúng. Khác biệt xuất hiện rõ hơn khi producer cần nhiều lựa chọn không diễn đạt đầy đủ bằng scope, ví dụ nhiều biến thể JVM, platform constraints, khả năng thay thế component hoặc thuộc tính tương thích cụ thể.

### Ví dụ chọn variant theo ngữ cảnh

Một dự án Gradle có thể yêu cầu:

```text
compileClasspath  -> usage=java-api
runtimeClasspath  -> usage=java-runtime
```

Gradle đối chiếu thuộc tính yêu cầu với thuộc tính do metadata công bố để lựa chọn variant tương thích. Không nên hiểu điều này là so khớp duy nhất bằng tên `apiElements`/`runtimeElements`; **thuộc tính và quy tắc resolution** quyết định variant được chọn.

Nếu producer công bố một variant chỉ tương thích từ JVM 17 trong khi consumer cần chạy trên JVM 11, Gradle có thể từ chối variant không tương thích với thông báo về thuộc tính. Maven không áp dụng cơ chế chọn variant của GMM, nên người dùng Maven cần chú ý yêu cầu JDK trong tài liệu và artifact được công bố qua POM.

## 5. Bảng đối chiếu POM và Gradle Module Metadata

| Tiêu chí | Maven POM (`.pom`) | Gradle Module Metadata (`.module`) |
| --- | --- | --- |
| Định dạng | XML theo Maven Project Object Model. | JSON theo định dạng của Gradle. |
| Công cụ sử dụng trực tiếp | Maven; Gradle và nhiều công cụ hệ JVM khác đọc được. | Chủ yếu Gradle và công cụ hiểu định dạng này. |
| Mô hình phụ thuộc | Dependency với scope, optional, exclusions, dependencyManagement… | Dependency/constraint gắn theo từng variant và các thuộc tính lựa chọn. |
| Biến thể component | Không có cùng mô hình variant theo thuộc tính như Gradle. | Có nhiều variant cho compile, runtime, platform hoặc môi trường khác. |
| Tương thích JVM | Thường thông qua cấu hình/plugin, tài liệu, thuộc tính khác; không có quy tắc chọn variant JVM như GMM. | Có thể công bố `org.gradle.jvm.version` trên từng variant. |
| Metadata công bố dự án | Tên, mô tả, URL, license, developer, SCM… | Tập trung mô tả component, variant và cách resolve. |
| Vai trò khi xuất bản Maven Central | Tệp thiết yếu để Maven tiêu thụ và để đáp ứng yêu cầu POM của bản phát hành. | Bổ sung metadata phong phú cho Gradle; không thay thế POM. |
| Khi không có tệp | Maven thường không thể tiêu thụ dependency chuẩn từ repository Maven theo cách thông thường. | Gradle thường có thể dùng POM để resolve với mức thông tin đơn giản hơn. |

**Không nên chọn một trong hai bằng cách loại bỏ tệp còn lại** khi muốn hỗ trợ cả Maven và Gradle. POM cung cấp khả năng tương tác rộng và metadata mô tả dự án. GMM có thể giúp Gradle bảo toàn mô hình variant mà POM không diễn đạt hết.

Một điểm khác cũng cần phân biệt: **Gradle Module Metadata không phải Gradle build file**. Tệp `build.gradle` hoặc `build.gradle.kts` là cấu hình xây dựng ở dự án nguồn; tệp `.module` là metadata đã được sinh ra để người tiêu thụ tải từ repository.

## 6. Maven và Gradle sẽ đọc metadata như thế nào?

Với release giả định `dev.acme:retry-client:1.6.0`, đường dẫn dự kiến là:

```text
https://repo.maven.apache.org/maven2/dev/acme/retry-client/1.6.0/retry-client-1.6.0.pom
https://repo.maven.apache.org/maven2/dev/acme/retry-client/1.6.0/retry-client-1.6.0.module
```

Đây chỉ là **công thức URL minh họa**, không phải khẳng định artifact giả định tồn tại.

Maven đọc POM và giải quyết dependency theo mô hình Maven. Maven không dùng `.module` để quyết định variant. Gradle có thể hiểu cả POM lẫn GMM khi làm việc với Maven repository. Khi metadata Gradle được công bố hợp lệ và cấu hình nguồn metadata cho phép, Gradle có thể sử dụng GMM để chọn variant; khi không có GMM phù hợp, Gradle có thể suy ra mô hình component từ POM.

Khi Gradle xuất bản cả hai, POM được tạo có thể chứa một marker đặc biệt để báo cho Gradle rằng metadata chi tiết nằm trong tệp `.module`:

```xml
<!-- do_not_remove: published-with-gradle-metadata -->
```

Marker này được Gradle tạo trong bối cảnh xuất bản phù hợp; không nên tự chèn vào một POM khi không thực sự xuất bản metadata `.module` tương ứng. Sự hiện diện của marker không bảo đảm tệp `.module` đã được upload hoặc có thể tải được: phải kiểm tra repository đích.

**Nguồn metadata có thể được cấu hình.** Chẳng hạn, Gradle cho phép điều chỉnh `metadataSources` của Maven repository; nếu consumer buộc Gradle chỉ đọc POM, các variant riêng của GMM có thể không được sử dụng. Khi chẩn đoán kết quả khác nhau giữa Gradle và Maven, kiểm tra nguồn metadata, phiên bản Gradle và các thuộc tính được yêu cầu.

## 7. Sinh và kiểm tra hai tệp khi phát hành bằng Gradle

Với một thư viện Java, plugin `maven-publish` kết hợp component `java` có thể sinh POM và Gradle Module Metadata cho publication. Ví dụ `build.gradle.kts` (mã minh họa, chưa có cấu hình credential/namespace/signing để phát hành thật):

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "dev.acme"
version = "1.6.0"

java {
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    api("dev.acme:retry-api:1.2.0")
    implementation("dev.acme:retry-transport:2.1.0")
    runtimeOnly("dev.acme:metrics-agent:3.0.0")
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            pom {
                name.set("Retry Client")
                description.set("Ví dụ thư viện JVM có API và runtime dependency")
                url.set("https://example.org/retry-client")
            }
        }
    }
}
```

Đoạn cấu hình trên có mục đích minh họa cách **một component Java** được gắn vào Maven publication; chưa phải cấu hình đầy đủ để lên Maven Central. Một publication thực cần metadata POM hợp lệ về license/developer/SCM, namespace được xác minh, chữ ký artifact, repository/portal và thông tin xác thực theo kênh phát hành đang dùng.

Sau khi có publication phù hợp, các tác vụ Gradle thường được sinh ra để tạo POM và module metadata, ví dụ:

```bash
./gradlew generatePomFileForMavenJavaPublication
./gradlew generateMetadataFileForMavenJavaPublication
```

Các tác vụ ví dụ có tên tương ứng publication `mavenJava`; tên thực tế phụ thuộc cấu hình và phiên bản plugin. Đọc nội dung **đầu ra Gradle sinh ra**, không tự dựng một tệp `.module` bằng cách đổi đuôi từ `.pom`.

Cần kiểm tra sự nhất quán giữa hai tệp ở các điểm sau:

1. **GAV:** `groupId/artifactId/version` trong POM phải khớp `component.group/module/version` trong GMM.
2. **Phụ thuộc:** mapping `api`, `implementation`, `runtimeOnly` trong POM phải phù hợp với các variant mà Gradle xuất bản. Không đòi hai tệp có cấu trúc giống hệt nhau.
3. **Tệp vật lý:** tên JAR hoặc artifact trong `files` của GMM phải tồn tại trong bộ phát hành; POM và artifact chính phải truy cập được bằng đường dẫn Maven Repository Layout.
4. **Thuộc tính variant:** JVM target, usage và các thuộc tính quan trọng khác phải phản ánh đúng sản phẩm đã build, tránh khai báo tương thích sai.
5. **Chữ ký và kiểm chứng:** nếu kèm `.module`, xử lý nó theo yêu cầu ký và phân phối của repository đích; kiểm tra cả tệp được upload lẫn tệp người dùng thực sự tải được.

Nếu phát hành bằng Maven thuần, thông thường có POM nhưng **không tự động sinh Gradle Module Metadata**. Đó không phải lỗi với các thư viện Java thông thường; mức hỗ trợ variant nâng cao chỉ cần khi bài toán thực sự yêu cầu.

## 8. Kiểm chứng từ dự án consumer độc lập

Hãy thử cùng một GAV từ hai dự án, một Maven và một Gradle, với local cache sạch và repository rõ ràng. Không dùng bản JAR trong máy phát hành để kết luận release đã phân phối thành công.

**Consumer Maven** khai báo:

```xml
<dependency>
    <groupId>dev.acme</groupId>
    <artifactId>retry-client</artifactId>
    <version>1.6.0</version>
</dependency>
```

Sau đó có thể chạy trong dự án consumer:

```bash
mvn dependency:tree -Dincludes=dev.acme:retry-client
```

Điều cần kiểm tra là tọa độ được resolve và các dependency bắc cầu theo POM. Một dự án thật nên bổ sung bước `mvn verify` với test gọi API của thư viện. Nếu phát hiện dependency không tồn tại ở kho công khai, cần sửa POM/phụ thuộc xuất bản hoặc khả năng truy cập dependency đó.

**Consumer Gradle Kotlin DSL** khai báo:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("dev.acme:retry-client:1.6.0")
}
```

Có thể chạy (trong dự án có configuration `runtimeClasspath`):

```bash
./gradlew dependencyInsight --dependency retry-client --configuration runtimeClasspath
./gradlew dependencies --configuration compileClasspath
```

Khi cần phân tích sâu, xem log `--info` hoặc báo cáo variant và resolution của Gradle phiên bản đang dùng. Kiểm tra xem Gradle chọn component/variant nào, dependency nào được mang vào compile/runtime classpath và metadata lấy từ repository nào. Nếu consumer là Android/Kotlin Multiplatform, tên configuration và thuộc tính được yêu cầu có thể khác.

Các kết quả khác nhau giữa Maven và Gradle **có thể hợp lệ** nếu GMM công bố nhiều variant còn POM chỉ mô tả dạng tương thích rộng hơn. Nếu một bên thất bại, hãy xác định nguyên nhân: POM thiếu dependency, `.module` bị thiếu, variant không tương thích, artifact không có trên repository hay khác biệt cấu hình consumer.

### Bảng kiểm sau khi publish

| Câu hỏi | Bằng chứng cần lưu |
| --- | --- |
| Maven Central đã có release theo GAV chưa? | URL POM và tệp chính trả về nội dung đúng từ kho công khai. |
| Có xuất bản GMM hay không? | Sự tồn tại của `artifactId-version.module` nếu release được thiết kế có GMM. |
| GAV ở hai metadata có trùng nhau? | So sánh trường POM với `component` trong JSON. |
| Maven dùng thư viện được không? | Consumer Maven độc lập resolve, compile, chạy smoke test thành công. |
| Gradle chọn đúng variant không? | Dependency insight / resolution log và test consumer Gradle. |
| Có cần kiểm tra tính xác thực? | Chữ ký, checksum và khóa xác minh của những tệp được công bố, theo quy trình release. |
| CI/CD có tái lập được không? | Log trên runner độc lập với cache mới, JDK và phiên bản công cụ đã ghi nhận. |

Không nên xem `mvn install` trên máy phát hành là phép kiểm tra thay cho consumer độc lập: local Maven repository có thể chứa artifact chưa phát hành. Tương tự, việc một build Gradle thành công với cache cũ chưa chứng minh POM, GMM và artifact hiện có trên Maven Central.

## 9. Tình huống luyện tập: cùng GAV nhưng hai mô hình dependency

Một thư viện giả định `io.demo:codec-kit:2.4.0` được phát hành với:

- POM khai báo `io.demo:codec-api:1.0.0` ở scope `compile` và `io.demo:codec-engine:3.2.0` ở scope `runtime`.
- Gradle Module Metadata khai báo `apiElements` chỉ phụ thuộc `codec-api`, còn `runtimeElements` phụ thuộc `codec-api` và `codec-engine`. Cả hai variant tham chiếu đến `codec-kit-2.4.0.jar`.
- Một consumer Gradle yêu cầu `java-api` khi compile và `java-runtime` khi chạy.

**Câu hỏi:**

1. Hai metadata có đang mô tả **hai artifact khác version** không? Vì sao?
2. Khi consumer Gradle giải quyết compile classpath, dependency nào có thể có mặt từ các variant đã mô tả? Khi giải quyết runtime classpath thì sao?
3. Maven có cần đọc `codec-kit-2.4.0.module` để lấy `codec-engine` khi chạy không?
4. Nếu xóa tệp `.module` nhưng vẫn còn POM và JAR đúng, người dùng Maven và Gradle có thể bị ảnh hưởng ra sao?
5. Nếu `.module` chỉ đến một JAR không tồn tại, trong khi POM và JAR chuẩn vẫn đúng, cần kiểm tra tầng nào?

**Đáp án và giải thích:**

1. Không. Cả hai thuộc cùng GAV `io.demo:codec-kit:2.4.0`; một tệp theo mô hình Maven, một tệp theo mô hình variant của Gradle.
2. `apiElements` nêu `codec-api` cho ngữ cảnh biên dịch; `runtimeElements` nêu cả `codec-api` và `codec-engine`. Những dependency khác của dự án consumer cũng có thể ảnh hưởng kết quả resolve cuối cùng.
3. Không. Maven dùng scope `compile` và `runtime` từ POM để đưa dependency lên classpath phù hợp.
4. Maven thông thường không bị ảnh hưởng bởi việc thiếu GMM. Gradle có thể fallback sang POM và mất thông tin variant phong phú hơn; tùy marker và cấu hình nguồn metadata, nó cũng có thể phát sinh cảnh báo hoặc lỗi nếu tệp `.module` được kỳ vọng nhưng không tải được.
5. Đó là lỗi nhất quán của bộ metadata/artifact công bố: kiểm tra `files` trong GMM, tên tệp đã upload, publication Gradle và repository đích. Không thể suy rằng Gradle đang dùng sai GAV chỉ từ hiện tượng này.

Khi sử dụng hoặc xuất bản thư viện lên Maven Central, **POM bảo đảm con đường tương tác theo Maven**, còn **Gradle Module Metadata cung cấp mô hình variant chi tiết hơn cho Gradle**. Đọc hai tệp theo đúng vai trò, kiểm tra sự nhất quán với JAR và thử tiêu thụ bằng cả Maven lẫn Gradle giúp phát hiện sớm sai sót dependency trước khi đưa release vào sử dụng rộng rãi.
