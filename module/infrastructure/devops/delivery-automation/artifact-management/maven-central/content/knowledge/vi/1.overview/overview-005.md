# Luồng từ mã nguồn đến gói phần mềm (artifact) được ứng dụng tải về

## 1. Bức tranh toàn cảnh

Giả sử nhóm A viết một thư viện Java tên **Slugify Core** để chuyển văn bản thành chuỗi phù hợp làm URL. Nhóm B muốn dùng thư viện đó trong ứng dụng mà không phải sao chép mã nguồn. Nhóm A đóng gói và phát hành phiên bản `1.2.0` lên **Maven Central**; nhóm B khai báo một dependency trong Maven hoặc Gradle, rồi công cụ build tự tìm và tải các tệp cần thiết.

Đây là chuỗi công việc cốt lõi của quản lý artifact trong hệ sinh thái JVM:

1. **Phát triển:** quản lý mã nguồn, kiểm thử và chọn phiên bản phát hành.
2. **Build:** biên dịch mã thành bytecode, chạy kiểm thử, đóng gói JAR cùng metadata.
3. **Chuẩn bị phát hành:** xác minh quyền dùng namespace, mô tả dự án bằng POM, tạo source/Javadoc JAR, chữ ký và checksum.
4. **Xuất bản:** gửi bộ tệp lên Sonatype Central Portal, qua kiểm tra hợp lệ và phát hành lên Maven Central.
5. **Phân phối:** Maven Central cung cấp artifact từ repository; các công cụ và proxy có thể lưu bản sao trong bộ nhớ đệm.
6. **Tiêu thụ:** ứng dụng khai báo GAV, giải quyết dependency (kể cả dependency bắc cầu), tải vào cache, đưa thư viện vào compile/runtime classpath rồi build hoặc chạy ứng dụng.

**Phân biệt hai thời điểm:** người phát triển thư viện *publish* artifact lên Maven Central; công cụ build của ứng dụng *resolve/download* artifact khi xây dựng ứng dụng. Một ứng dụng Java thông thường không tải JAR từ Maven Central mỗi lần khởi động. Việc tải ở runtime chỉ xảy ra với cơ chế đặc biệt như plugin loader hoặc dynamic class loading.

```mermaid
flowchart LR
    A["Mã nguồn Git<br/>+ kiểm thử"] --> B["CI: compile, test,<br/>package"]
    B --> C["JAR + POM<br/>sources/Javadoc"]
    C --> D["Ký GPG<br/>+ checksum"]
    D --> E["Central Portal<br/>upload và validate"]
    E --> F["Publish lên<br/>Maven Central"]
    F --> G["Repository/CDN<br/>hoặc proxy cache"]
    G --> H["Maven/Gradle<br/>resolve dependency"]
    H --> I["Local cache<br/>+ classpath"]
    I --> J["Build và chạy<br/>ứng dụng"]
```

Sơ đồ thể hiện **đường đi của một bản phát hành**. Upload thành công chưa đồng nghĩa artifact đã công khai: Central Portal còn kiểm tra và có thể đợi người sở hữu bấm publish.

## 2. Artifact là gì? Vì sao cần GAV?

**Artifact** là kết quả có thể lưu trữ và phân phối của quá trình build, chẳng hạn `.jar`, `.war`, `.pom`, mã nguồn đóng gói, tài liệu API hoặc BOM. Trong ví dụ này, sản phẩm chính là `slugify-core-1.2.0.jar` chứa các tệp `.class` đã biên dịch.

Maven và Gradle cần một địa chỉ ổn định để định danh thành phần. Trong hệ sinh thái Maven, địa chỉ cơ bản là **GAV**:

| Thành phần | Giá trị minh họa | Vai trò |
| --- | --- | --- |
| `groupId` (G) | `com.example.libs` | Không gian tên của tổ chức/nhóm xuất bản; cần thuộc namespace được xác minh khi publish |
| `artifactId` (A) | `slugify-core` | Tên riêng của thư viện trong group |
| `version` (V) | `1.2.0` | Phiên bản cụ thể, xác định nội dung mà người dùng cần tải |
| `packaging` | `jar` | Loại artifact chính; là thông tin bổ sung trong POM |
| `classifier` | `sources`, `javadoc` | Phân biệt các tệp phụ có cùng GAV |

Ví dụ **GAV giả định**, dùng để minh họa, không khẳng định thư viện thực sự có trên Maven Central:

```text
com.example.libs:slugify-core:1.2.0
```

Theo Maven Repository Layout, GAV này ánh xạ thành đường dẫn:

```text
com/example/libs/slugify-core/1.2.0/
  slugify-core-1.2.0.pom
  slugify-core-1.2.0.jar
  slugify-core-1.2.0-sources.jar
  slugify-core-1.2.0-javadoc.jar
```

Một URL minh họa đến JAR trong repository chuẩn sẽ có dạng:

```text
https://repo.maven.apache.org/maven2/com/example/libs/slugify-core/1.2.0/slugify-core-1.2.0.jar
```

`groupId` được đổi dấu chấm thành dấu gạch chéo; `artifactId` và `version` tạo các cấp thư mục tiếp theo. Công cụ build tính đường dẫn từ GAV và metadata, không cần người dùng biết URL đầy đủ.

**Đừng nhầm namespace với tên package Java.** `groupId` thường theo tên miền đảo ngược và có thể giống tiền tố package, nhưng chúng là hai khái niệm khác nhau. Quyền publish phụ thuộc vào namespace đã xác minh trên Central Portal, chứ không phụ thuộc vào việc mã Java có dòng `package com.example.libs;`.

## 3. Từ mã nguồn đến các tệp có thể phát hành

### 3.1. Chuẩn bị mã nguồn và phiên bản

Ví dụ cấu trúc dự án Maven:

```text
slugify-core/
├── pom.xml
└── src/
    ├── main/java/com/example/slug/Slugify.java
    └── test/java/com/example/slug/SlugifyTest.java
```

Trước phát hành, nhóm tác giả cần kiểm tra API công khai, kiểm thử, license, dependency được khai báo và phiên bản sẽ phát hành. Phiên bản `1.2.0` mang ý nghĩa bản release cụ thể; với thư viện công khai, nên chọn số phiên bản theo quy ước dễ hiểu (ví dụ Semantic Versioning nếu phù hợp).

### 3.2. Build và package

Với Maven:

```bash
mvn -B -ntp clean verify
```

Đường đi thường gặp: `compile` biên dịch `.java` thành `.class`; `test` chạy unit test; `package` đóng JAR; `verify` thực hiện các kiểm tra đã cấu hình đến pha verify. `clean` xóa đầu ra build cũ. Đây là các **pha vòng đời Maven**, không phải các lệnh đơn lẻ thực thi theo ý nghĩa của tên.

Với Gradle, một đường đi tương đương là:

```bash
./gradlew clean build
```

`build` thường kết hợp biên dịch, kiểm thử và các bước kiểm tra/đóng gói theo plugin đã bật. Kết quả phổ biến nằm ở `target/` (Maven) hoặc `build/libs/` (Gradle). Muốn phát hành từ CI, cần chạy lại trên revision/tag đã chốt, với JDK và cấu hình build phù hợp, thay vì lấy một JAR không rõ xuất xứ từ máy cá nhân.

### 3.3. POM là “hợp đồng” của artifact

JAR chứa mã bytecode; tệp **POM (Project Object Model)** chứa thông tin để người khác nhận diện và sử dụng thư viện. Metadata quan trọng gồm GAV, tên và mô tả, URL dự án, license, người phát triển, địa chỉ hệ quản lý mã nguồn (SCM), cùng các dependency của thư viện. Nếu POM bỏ sót dependency cần thiết, ứng dụng tiêu thụ có thể thiếu thư viện khi biên dịch hoặc chạy.

Ví dụ POM rút gọn tập trung vào metadata phát hành (các địa chỉ và danh tính đều là ví dụ cần thay bằng thông tin thật):

```xml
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
  <description>Thu vien Java tao chuoi URL an toan.</description>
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
  </scm>
</project>
```

Đây là **phần minh họa metadata**, chưa phải cấu hình phát hành hoàn chỉnh. Dự án thực tế phải khai báo dependency và các plugin/task để tạo source JAR, Javadoc JAR, chữ ký và gửi artifact. Một POM hợp lệ về cú pháp XML vẫn có thể bị từ chối nếu thiếu metadata bắt buộc hoặc không khớp artifact đi kèm.

### 3.4. Thư mục tệp trước khi upload

Với artifact Java có packaging `jar`, một bộ phát hành thường có:

| Tệp | Tác dụng |
| --- | --- |
| `slugify-core-1.2.0.jar` | Bytecode/thành phần ứng dụng tiêu thụ |
| `slugify-core-1.2.0.pom` | GAV, thông tin dự án, dependency bắc cầu |
| `slugify-core-1.2.0-sources.jar` | Mã nguồn để IDE hiển thị và tra cứu |
| `slugify-core-1.2.0-javadoc.jar` | Tài liệu API |
| `*.asc` | Chữ ký GPG/PGP của các tệp phải ký |
| `*.md5`, `*.sha1` | Checksum bắt buộc theo yêu cầu publish hiện hành; công cụ có thể tạo thêm SHA-256/SHA-512 |

Không phải mọi artifact đều là JAR: ví dụ BOM thường dùng packaging `pom`. Các yêu cầu source/Javadoc JAR áp dụng với project có packaging không phải `pom` theo tài liệu Sonatype. Chữ ký xác nhận tệp khớp với khóa đã ký nếu người kiểm tra có khóa công khai đáng tin; checksum giúp phát hiện tệp khác với giá trị đã công bố. **Checksum riêng lẻ không chứng minh ai là tác giả**, và Maven/Gradle thông thường không mặc định tự xác thực độ tin cậy PGP của mọi dependency.

## 4. Từ artifact cục bộ đến Maven Central

### 4.1. Đăng ký và xác minh namespace

Tác giả đăng nhập **Central Portal** (`https://central.sonatype.com/`), đăng ký namespace và chứng minh quyền quản lý namespace đó. Với nhóm `com.example.libs`, cần có namespace phù hợp và quyền publish theo quy định của Portal. Việc xác minh có thể dựa trên DNS hoặc cơ chế hỗ trợ cho tài khoản dịch vụ lưu trữ mã nguồn, chẳng hạn một số trường hợp `io.github.<ten-tai-khoan>`.

Quá trình này giúp hạn chế việc người lạ tự ý phát hành artifact dưới định danh tổ chức khác. Một tài khoản đăng nhập Portal **chưa đủ** nếu không có quyền namespace tương ứng.

### 4.2. Tạo chữ ký và xác thực upload

Luồng publish sử dụng hai loại thông tin khác nhau:

- **Khóa GPG/PGP:** dùng để ký các tệp được phát hành, tạo `.asc`.
- **User token của Central Portal:** dùng để xác thực yêu cầu upload qua công cụ/API. Đây không phải là khóa GPG.

Trong CI, phải cấp hai loại bí mật qua secret manager hoặc cơ chế secrets của hệ thống CI, giới hạn quyền sử dụng và tránh in ra log. Không commit private key, passphrase hoặc user token vào Git. Nên có quy trình luân chuyển, thu hồi token và bảo vệ quyền release/tag.

### 4.3. Gửi bundle và chờ Portal xác nhận

Với Maven, có thể dùng plugin `org.sonatype.central:central-publishing-maven-plugin`. Cấu hình minh họa trong phần `<build><plugins>` của POM, với phiên bản plugin được tài liệu Sonatype công bố tại thời điểm biên soạn:

```xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
    <autoPublish>false</autoPublish>
  </configuration>
</plugin>
```

`publishingServerId` khớp với `<server><id>central</id>` trong cấu hình Maven `settings.xml`, nơi công cụ đọc user token. Plugin upload bộ artifact và tạo checksum theo cấu hình, nhưng **không tự tạo thay toàn bộ** source/Javadoc JAR, chữ ký hay metadata POM bắt buộc; cần cấu hình các bước đó ở dự án.

Sau khi kiểm thử và chuẩn bị đủ yêu cầu, một quy trình Maven phát hành thường chạy:

```bash
mvn -B -ntp clean deploy
```

Pha `deploy` trong trường hợp đã cấu hình Central Publishing Plugin gửi bản phát hành lên Central Portal. Tùy cấu hình và trạng thái, lệnh hoàn tất có thể chỉ xác nhận upload/validation, chưa bảo đảm bản phát hành đã xuất hiện để tải công khai. Với `autoPublish=false`, người phát hành cần duyệt và publish thủ công trên Portal. Với CI phát hành tự động, có thể dùng `autoPublish=true` và lựa chọn chờ tới trạng thái `published`; chỉ mở chế độ này khi quy trình kiểm duyệt đã sẵn sàng.

Nếu dùng Gradle, các plugin `java-library`, `maven-publish` và `signing` cho phép tạo publication, POM, source/Javadoc JAR và chữ ký. Để upload vào **Central Portal**, còn cần công cụ hỗ trợ Portal, chẳng hạn plugin cộng đồng phù hợp, JReleaser, tích hợp Publisher API hoặc upload bundle thủ công. Lệnh Gradle `publish` tự thân **không mặc nhiên có nghĩa** gửi đến Maven Central; đích đến phụ thuộc vào repository và plugin đã cấu hình.

Ví dụ phần khai báo tạo artifact bằng Gradle Kotlin DSL:

```kotlin
plugins {
    `java-library`
    `maven-publish`
    signing
}

group = "com.example.libs"
version = "1.2.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "slugify-core"
            // Bổ sung pom { name, description, url, licenses,
            // developers, scm } với thông tin phát hành thật.
        }
    }
}

signing {
    sign(publishing.publications["mavenJava"])
}
```

Đoạn Gradle trên minh họa cách **tạo publication** và yêu cầu ký; nó chưa cấu hình khóa GPG, metadata POM đầy đủ hay kênh upload Portal. Cần hoàn thiện các phần đó trước khi release.

### 4.4. Validation, publish và đồng bộ

Central Portal tiếp nhận bộ tệp, kiểm tra quyền namespace và các điều kiện phát hành. Với Publisher API, các trạng thái tiêu biểu có thể gồm:

```text
Upload -> VALIDATING -> VALIDATED -> PUBLISHING -> PUBLISHED
                     \-> FAILED
```

- **VALIDATING:** Portal đang kiểm tra bundle.
- **VALIDATED:** bundle đạt kiểm tra nhưng có thể đang chờ duyệt publish.
- **PUBLISHING:** Portal đang thực hiện công bố artifact.
- **PUBLISHED:** bản phát hành được công bố lên Maven Central.
- **FAILED:** bước kiểm tra hoặc phát hành thất bại; cần xem lỗi, sửa bản build và upload lại.

Sau publish có thể cần thêm thời gian để nội dung, CDN hoặc chỉ mục tìm kiếm cập nhật. Trạng thái Portal và khả năng truy cập trực tiếp qua URL repository là chứng cứ quan trọng hơn việc chỉ nhìn thấy tên trên giao diện tìm kiếm. Các tệp đã công bố công khai lên Maven Central được xem là **bất biến**: nếu phát hiện lỗi, phát hành `1.2.1` hoặc phiên bản mới phù hợp, không ghi đè `1.2.0`.

**Release và snapshot:** phiên bản `1.2.0` là bản release cố định. Phiên bản có hậu tố `-SNAPSHOT` dùng cho phát triển và có luồng/repository riêng nếu được hỗ trợ, không được coi là release bất biến thông thường của Maven Central. Không quảng bá snapshot như artifact release chính thức.

## 5. Ứng dụng tiêu thụ đã tải gì và tải như thế nào?

### 5.1. Khai báo dependency trong Maven

Một ứng dụng Maven khai báo:

```xml
<dependencies>
  <dependency>
    <groupId>com.example.libs</groupId>
    <artifactId>slugify-core</artifactId>
    <version>1.2.0</version>
  </dependency>
</dependencies>
```

Maven mặc định có cấu hình truy cập Maven Central. Khi chạy `mvn compile` hoặc `mvn package`, Maven xác định dependency trong mô hình dự án, kiểm tra cache cục bộ tại `~/.m2/repository` và tải những tệp chưa có từ repository được cấu hình. POM của thư viện cung cấp thông tin dependency bắc cầu, ví dụ Slugify Core cần thư viện Unicode bên ngoài; Maven sẽ tiếp tục giải quyết dependency đó theo phạm vi và quy tắc lựa chọn phiên bản.

Để xem cây dependency:

```bash
mvn -B -ntp dependency:tree
```

### 5.2. Khai báo dependency trong Gradle

Với Gradle Kotlin DSL:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example.libs:slugify-core:1.2.0")
}
```

Gradle dùng metadata của module để xác định artifact và quan hệ dependency, lấy tệp từ repository nếu cache chưa có, sau đó gắn chúng vào classpath theo cấu hình (`compileClasspath`, `runtimeClasspath`...). Cache mặc định thường nằm dưới `~/.gradle/caches`.

Kiểm tra dependency của ứng dụng:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency slugify-core --configuration runtimeClasspath
```

`implementation` chỉ ra thư viện cần cho phần triển khai của ứng dụng, nhưng thư viện có mặt tại runtime hay không vẫn phụ thuộc vào loại project, plugin và cấu hình dependency. Khi đóng gói thành *fat JAR*, runtime image hoặc container, các dependency có thể được gộp hoặc sao chép vào sản phẩm; điều đó là một bước build ứng dụng tiếp theo, không phải trách nhiệm của Maven Central.

### 5.3. Quy trình resolve dưới góc nhìn công cụ build

1. Đọc dependency trực tiếp đã khai báo (GAV).
2. Áp dụng cấu hình repository, proxy/mirror, credentials nếu có và các chính sách chọn phiên bản.
3. Đọc POM hoặc metadata liên quan để tìm dependency bắc cầu và phạm vi sử dụng.
4. Giải quyết xung đột phiên bản theo quy tắc của Maven hoặc Gradle.
5. Tải các tệp cần thiết qua HTTPS, sử dụng hoặc cập nhật cache.
6. Đưa artifact được chọn vào classpath để biên dịch, kiểm thử hoặc chạy ứng dụng.

Ví dụ ứng dụng sử dụng thư viện A `1.2.0`, A phụ thuộc B `2.0`, còn thư viện C của ứng dụng phụ thuộc B `3.0`. Maven/Gradle phải chọn bản B phù hợp theo quy tắc riêng; việc có sẵn JAR trên Central **không bảo đảm** ứng dụng tương thích hoặc không có xung đột phiên bản. Cần kiểm tra dependency tree, chạy kiểm thử tích hợp và ghim phiên bản phù hợp khi cần tái lập build.

Nếu công ty dùng Nexus/Artifactory hoặc repository mirror, ứng dụng có thể tải từ **proxy nội bộ** thay vì kết nối trực tiếp Maven Central. Proxy giữ bản sao nhằm tăng tốc, giảm truy cập ngoài và áp dụng chính sách kiểm soát; nguồn ban đầu của artifact vẫn có thể là Maven Central.

## 6. Ví dụ quy trình CI/CD từ tag đến người dùng

Một pipeline phát hành JVM khả thi có các cổng kiểm soát sau:

| Giai đoạn | Hành động | Điều kiện chuyển tiếp |
| --- | --- | --- |
| 1. Chốt mã | Tạo và bảo vệ tag `v1.2.0` trỏ đến commit phát hành | Tag/commit đã được review |
| 2. Kiểm thử | CI checkout tag, dùng JDK xác định, chạy unit/integration test và kiểm tra chất lượng | Build và test thành công |
| 3. Đóng gói | Sinh JAR, POM, source/Javadoc JAR; đối chiếu GAV = `...:1.2.0` | Tệp đầy đủ, metadata đúng |
| 4. Ký | Tạo chữ ký PGP/GPG và checksum; kiểm tra file signature/checksum | Artifact và bằng chứng đi kèm hợp lệ |
| 5. Upload | Gửi bundle qua Central Publishing Plugin/API/Portal với token được cấp | Portal tiếp nhận deployment |
| 6. Validate và duyệt | Kiểm tra lỗi validation; người phụ trách duyệt nếu phát hành thủ công | Trạng thái publish thành công |
| 7. Kiểm chứng | Truy cập POM/JAR trong Maven Central, thử tiêu thụ từ dự án Maven/Gradle độc lập | Dependency resolve và kiểm thử dùng thật thành công |
| 8. Công bố | Ghi release notes và hướng dẫn GAV cho người dùng | Người dùng có thể khai báo đúng phiên bản |

Tại bước 3, **POM và JAR phải cùng GAV**; tuyệt đối không tạo mã `1.2.1` rồi ghi tên file `1.2.0`. Tại bước 5, không nên chạy đồng thời hai job cùng phát hành một GAV. Tại bước 7, nên thử từ môi trường không có cache cũ để phát hiện lỗi thiếu file hoặc dependency bị khai báo sai.

**Một phép thử độc lập sau publish:** tạo dự án ứng dụng nhỏ chỉ có dependency `com.example.libs:slugify-core:1.2.0` và truy cập một API công khai. Nếu tải được, biên dịch và chạy được, pipeline đã chứng minh được nhiều hơn việc “upload không báo lỗi”: đường đi từ bản phát hành đến người tiêu thụ thực sự hoạt động.

## 7. Những lỗi dễ gặp và cách xác định vị trí

| Triệu chứng | Nguyên nhân thường gặp | Cần kiểm tra |
| --- | --- | --- |
| Portal từ chối namespace/GAV | Chưa xác minh namespace hoặc token thiếu quyền publish | Namespace được cấp, groupId thực tế, tài khoản và token |
| Validation báo thiếu metadata | POM thiếu name/description/URL/license/developer/SCM | POM nằm trong bundle và nội dung XML |
| Báo thiếu JAR hoặc chữ ký | Chưa tạo sources/Javadoc JAR, thiếu `.asc`/checksum, tên không khớp | Danh sách tệp của bundle và log các task build/ký |
| Upload thành công nhưng dependency 404 | Deployment mới ở VALIDATED, chưa publish; URL/GAV sai; nội dung đang đồng bộ | Trạng thái Portal, URL trực tiếp, groupId/artifactId/version |
| Lỗi phát hành lại cùng phiên bản | Một GAV release đã tồn tại và không được ghi đè | Đổi version rồi tạo release mới |
| Biên dịch được nhưng chạy bị `NoClassDefFoundError` | Dependency runtime bị thiếu hoặc scope/classpath sai | POM dependency, runtimeClasspath, fat JAR/container image |
| Người dùng nhận bản không mong đợi | Cache, proxy hoặc quy tắc giải quyết xung đột phiên bản | Dependency tree, lockfile/BOM nếu áp dụng, cấu hình repository |
| Có checksum đúng nhưng nghi ngờ nguồn gốc | Checksum chỉ đối chiếu nội dung theo giá trị công bố | Chữ ký, khóa công khai đáng tin, provenance và chính sách supply chain |

Hãy chẩn đoán theo **giai đoạn**: build cục bộ → bundle → Portal validation → publish → repository → dependency resolution → runtime. Mỗi giai đoạn có log và dấu hiệu kiểm chứng riêng; lỗi ở runtime không nhất thiết là lỗi của Maven Central.

## 8. Kiểm chứng một phát hành có nguồn gốc rõ ràng

Một thư viện công khai đáng tin cậy cần trả lời được:

- **Ai phát hành?** Namespace đã được xác minh; metadata POM thể hiện tổ chức, người phát triển, nguồn mã.
- **Phát hành cái gì?** GAV và các tệp JAR/POM/sources/Javadoc nhất quán; license và dependency được khai báo.
- **Có bị thay đổi không?** Đối chiếu checksum và chữ ký khi quy trình bảo mật yêu cầu; bảo vệ khóa ký, token và quyền release.
- **Tạo ra từ đâu?** Có commit/tag nguồn, CI build log, test report và release notes tương ứng; có thể bổ sung SBOM/provenance nếu chính sách dự án yêu cầu.
- **Người dùng có tải được không?** POM/JAR truy cập được từ repository và dependency resolve thành công trong một ứng dụng độc lập.

Maven Central là **kho phân phối**, Central Portal là **đường đưa artifact vào kho**; Maven/Gradle là **công cụ tìm, tải và sử dụng artifact**. Tách các vai trò này giúp hiểu nguyên nhân sự cố và thiết kế pipeline phát hành có thể kiểm chứng.

## 9. Tự kiểm tra kiến thức

1. Vì sao chỉ upload một tệp JAR lên một máy chủ HTTP chưa đủ để phát hành thư viện JVM có thể dùng ổn định qua Maven/Gradle?
2. Cho GAV `org.example.tools:parser-core:2.3.1`, hãy viết đường dẫn thư mục của nó theo Maven Repository Layout và tên POM/JAR tương ứng.
3. Sự khác biệt giữa `VALIDATED` và `PUBLISHED` trong Central Portal là gì? Vì sao một lệnh deploy thành công vẫn có thể để ứng dụng gặp lỗi 404?
4. Khi thư viện A dùng thư viện B, Maven/Gradle dựa vào đâu để ứng dụng tự tải B? Điều gì xảy ra nếu metadata dependency bị thiếu?
5. Vì sao khi đã phát hành `1.2.0` thì phải tạo version mới để sửa lỗi? Chữ ký và checksum bổ sung bằng chứng gì?
6. Hãy mô tả cách bạn chứng minh một release đã hoàn tất hành trình từ commit nguồn đến ứng dụng tiêu thụ, kể cả khi công ty dùng repository proxy.

## Tài liệu tham khảo

- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM, source/Javadoc JAR, checksum và GPG signature.
- Sonatype — [Register a Namespace](https://central.sonatype.org/register/namespace/): cách chọn và xác minh namespace.
- Sonatype — [Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): cấu hình Central Publishing Maven Plugin, xác thực và chế độ publish.
- Sonatype — [Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/): phương án kết nối Gradle với Central Portal.
- Sonatype — [Publisher API](https://central.sonatype.org/publish/publish-portal-api/): vòng đời deployment và các trạng thái xử lý.
- Sonatype — [Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): nguyên tắc không sửa ghi đè các bản release.
- Sonatype — [Consume Central](https://central.sonatype.org/consume/): cách Maven Central phân phối artifact cho công cụ build.
- Apache Maven — [Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): khai báo và xử lý dependency bắc cầu.
- Gradle — [Dependency Management](https://docs.gradle.org/current/userguide/dependency_management.html): dependency resolution, cấu hình và caching.

