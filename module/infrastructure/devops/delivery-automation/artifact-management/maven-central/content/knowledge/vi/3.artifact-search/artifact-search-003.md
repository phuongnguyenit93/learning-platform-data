# Xác định phiên bản, kiểu đóng gói và các tệp đi kèm

Khi tìm thấy một thư viện JVM trên Maven Central, tên thư viện trong kết quả tìm kiếm mới chỉ là điểm bắt đầu. Trước khi thêm dependency, kiểm tra lỗi tải artifact hoặc duyệt một bản phát hành do CI/CD tạo ra, cần xác định **đúng phiên bản**, **kiểu đóng gói** và **bộ tệp thật sự được công bố**. Ba thông tin này trả lời những câu hỏi khác nhau: lấy bản phát hành nào, chương trình sẽ tiêu thụ loại artifact nào và có đủ metadata/tài liệu/chữ ký để phân phối hay không.

Bài học thuộc chương **Tra cứu artifact** của module `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL`, hướng đến quy trình sử dụng và xuất bản thư viện JVM lên Maven Central bằng Maven, Gradle và CI/CD. Các hướng dẫn cũng áp dụng cho nhiều kho tuân theo Maven Repository Layout; chính sách xuất bản của từng kho có thể khác nhau.

## 1. Tìm đúng artifact trước khi đánh giá bản phát hành

Một artifact được nhận diện tối thiểu bằng tọa độ **GAV**:

```text
groupId:artifactId:version
org.slf4j:slf4j-api:2.0.16
```

Trong đó `groupId` xác định namespace, `artifactId` nhận diện thành phần trong namespace, còn `version` chỉ một bản phát hành cụ thể. Ví dụ `org.slf4j:slf4j-api:2.0.16` được dùng để minh họa cú pháp và thao tác tra cứu; khi làm thực tế, hãy kiểm tra kết quả của kho tại thời điểm tra cứu.

Có hai cách nhìn bổ sung cho nhau:

1. **Giao diện tra cứu Maven Central:** truy cập [Maven Central Portal](https://central.sonatype.com/), tìm theo `groupId` và `artifactId`, mở trang artifact rồi chọn đúng version. Kiểm tra tọa độ trên trang chi tiết, danh sách phiên bản và liên kết đến POM/các tệp nếu có.
2. **Kho tệp Maven trực tiếp:** truy cập repository như [repo.maven.apache.org/maven2](https://repo.maven.apache.org/maven2/) và đối chiếu đường dẫn theo Maven Repository Layout. Cách này hữu ích khi cần xác minh tệp cụ thể, kể cả khi chỉ mục tìm kiếm chưa phản ánh ngay bản phát hành mới.

Với một artifact, đường dẫn cơ bản được tính như sau:

```text
<groupId đổi dấu chấm thành />/<artifactId>/<version>/
```

Ví dụ:

```text
org.slf4j:slf4j-api:2.0.16

org/slf4j/slf4j-api/2.0.16/
```

Trong thư mục này, tệp POM chuẩn có tên `slf4j-api-2.0.16.pom`. Khi tra cứu hai artifact có `artifactId` giống nhau nhưng khác `groupId`, cần coi chúng là **hai tọa độ khác nhau**. Không được chỉ dựa vào tên ngắn xuất hiện trên giao diện hoặc vào đường dẫn package bên trong mã Java.

> **Nguyên tắc tra cứu:** xác nhận trọn bộ `groupId`, `artifactId`, `version` từ một nguồn xuất bản đáng tin cậy, rồi mới đánh giá cấu trúc tệp. Một kết quả tìm kiếm cùng tên hoặc một bản sao trong kho không rõ nguồn gốc chưa chứng minh đó là artifact cần dùng.

## 2. Xác định phiên bản nào thực sự tồn tại và nên sử dụng

Maven Central thường cho phép xem các phiên bản đã được công bố của một artifact. Để hiểu danh sách đó, cần phân biệt:

| Khái niệm | Ý nghĩa | Điều cần kiểm tra |
| --- | --- | --- |
| **Version cụ thể** | Chuỗi định danh trong GAV, ví dụ `2.0.16`. | Có thư mục tương ứng và POM/tệp hợp lệ trong repository hay không. |
| **Latest / release trong metadata** | Giá trị kho ghi nhận trong metadata cấp artifact, nếu được cung cấp. | Không mặc nhiên coi là phiên bản tương thích nhất với dự án. |
| **Phiên bản tiền phát hành** | Có thể mang hậu tố như `alpha`, `beta`, `rc`. | Mức ổn định thực tế và hướng dẫn của nhà phát hành. |
| **SNAPSHOT** | Bản đang phát triển, nội dung có thể thay đổi giữa các lần xuất bản. | Cần kho snapshot riêng; không phải bản release để xuất bản lên kho release Maven Central. |
| **Phiên bản được chọn khi resolve** | Version cuối cùng Maven/Gradle sử dụng sau khi xét cây phụ thuộc và quy tắc giải quyết xung đột. | Kiểm tra dependency tree hoặc dependency insight, không chỉ nhìn file build. |

Với Maven Repository Layout, metadata cấp artifact thường ở vị trí:

```text
org/slf4j/slf4j-api/maven-metadata.xml
```

Tệp này có thể chứa `versioning/versions`, `latest`, `release` và `lastUpdated`. Mỗi mục có mục đích khác nhau: `versions` liệt kê các version có trong metadata, còn `lastUpdated` thể hiện thời điểm cập nhật metadata theo định dạng của kho. Không nên coi `lastUpdated` là ngày xuất bản pháp lý hay ngày kiểm toán của từng artifact.

Ví dụ minh họa cấu trúc metadata (không phải nội dung thật của artifact `slf4j-api`):

```xml
<metadata>
  <groupId>dev.example</groupId>
  <artifactId>audit-client</artifactId>
  <versioning>
    <latest>1.3.0</latest>
    <release>1.3.0</release>
    <versions>
      <version>1.1.0</version>
      <version>1.2.0</version>
      <version>1.3.0</version>
    </versions>
    <lastUpdated>20261130050000</lastUpdated>
  </versioning>
</metadata>
```

Khi một bản phát hành mới vừa được công bố, chỉ mục của giao diện tìm kiếm, metadata và tệp tải về có thể được cập nhật tại những thời điểm khác nhau. Nếu không thấy version mới trong giao diện, hãy đối chiếu URL repository chính thức và POM trước khi kết luận nó chưa tồn tại.

**Chọn phiên bản:** đối với build cần tái lập, nên chốt một phiên bản release cụ thể và ghi nhận chính sách nâng cấp dependency của dự án. Đừng chọn version chỉ vì chuỗi có vẻ lớn nhất: cách Maven so sánh version không tương đương so sánh chuỗi thuần, và version cao nhất chưa chắc tương thích với Java, Kotlin, framework hoặc các thư viện khác đang sử dụng.

## 3. Nhận diện kiểu đóng gói từ POM

**POM** (Project Object Model) là tài liệu XML công bố tọa độ, metadata và mô tả cách artifact được khai báo với hệ sinh thái Maven. Một trường quan trọng là `<packaging>`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>dev.example</groupId>
  <artifactId>audit-client</artifactId>
  <version>1.3.0</version>
  <packaging>jar</packaging>
</project>
```

Đây là POM **minh họa tối giản**, chưa chứa đầy đủ metadata cần thiết để phát hành lên Maven Central. Trong POM, khi không khai báo `<packaging>`, Maven dùng mặc định **`jar`**. Ngoài ra, `groupId` và `version` có thể được kế thừa từ `<parent>`; vì thế nếu chúng không nằm trực tiếp ở mức gốc, cần đọc thông tin parent trước khi kết luận POM thiếu tọa độ.

| Kiểu `packaging` | Sản phẩm thường gặp | Cách hiểu khi tra cứu |
| --- | --- | --- |
| `jar` | `artifactId-version.jar` và POM | Thư viện JVM thường dùng; `jar` là kiểu mặc định khi bỏ trường packaging. |
| `pom` | POM, thường không có JAR chính | Hay gặp với parent POM hoặc BOM quản lý phiên bản phụ thuộc. |
| `war` | Tệp `.war` và POM | Gói ứng dụng web; không thể mặc nhiên sử dụng như JAR thư viện API. |
| `maven-plugin` | Thường có JAR plugin và POM | Plugin chạy trong Maven; tên packaging không nhất thiết là extension tệp. |
| `bundle` | Thường có JAR và POM | Có thể xuất hiện khi xây dựng OSGi bundle bằng plugin phù hợp. |
| `aar` | Tệp `.aar` và POM khi được công bố | Gói thư viện Android; cần công cụ hiểu loại artifact này. |

**Phân biệt ba khái niệm:** `packaging` mô tả loại dự án/artifact trong POM; **extension** như `.jar` hoặc `.pom` là phần đuôi tệp vật lý; **classifier** như `sources` hoặc `javadoc` phân biệt những tệp có cùng GAV. Không phải packaging nào cũng trùng với extension. Ví dụ, `maven-plugin` thường được phân phối dưới dạng JAR.

Một BOM có `packaging=pom` thường được Maven nhập qua `dependencyManagement` với `type=pom` và `scope=import`, ví dụ:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>dev.example</groupId>
      <artifactId>platform-bom</artifactId>
      <version>1.3.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

Đây cũng là lý do **không thấy JAR chính không đủ để kết luận một artifact bị phát hành lỗi**. Hãy xác định packaging và mục đích của dependency trước.

## 4. Đọc danh sách tệp đi kèm một phiên bản

Một bản phát hành JAR thông thường có thể có những tệp sau trong **cùng thư mục phiên bản**. Ví dụ giả định với `dev.example:audit-client:1.3.0`:

```text
dev/example/audit-client/
├── maven-metadata.xml
└── 1.3.0/
    ├── audit-client-1.3.0.pom
    ├── audit-client-1.3.0.jar
    ├── audit-client-1.3.0-sources.jar
    ├── audit-client-1.3.0-javadoc.jar
    ├── audit-client-1.3.0.pom.asc
    ├── audit-client-1.3.0.jar.asc
    ├── audit-client-1.3.0-sources.jar.asc
    └── audit-client-1.3.0-javadoc.jar.asc
```

Danh sách chỉ thể hiện **một trường hợp điển hình**. Sự có mặt của từng tệp phụ thuộc vào loại dự án, cấu hình xuất bản, thời điểm và chính sách của kho.

| Nhóm tệp | Quy tắc tên thường gặp | Mục đích / giá trị tra cứu |
| --- | --- | --- |
| **POM** | `artifactId-version.pom` | Xác nhận tọa độ, packaging, dependency, license, SCM và thông tin nhà phát triển. |
| **Artifact chính** | `artifactId-version.jar`, `.war`, `.aar`… | Payload mà công cụ build tiêu thụ; extension tùy loại artifact được công bố. |
| **Sources** | `artifactId-version-sources.jar` | Mã nguồn đóng gói để IDE hỗ trợ đọc và điều hướng. |
| **Javadoc** | `artifactId-version-javadoc.jar` | Tài liệu API đi kèm bản phát hành. |
| **Gradle Module Metadata** | `artifactId-version.module`, nếu có | Mô tả các variant và dependency dành cho Gradle; có thể có bên cạnh POM. |
| **Chữ ký** | `<tên-tệp-đầy-đủ>.asc` | Chữ ký OpenPGP tách rời của đúng tệp tương ứng. |
| **Checksum** | `<tên-tệp>.<thuật-toán>`, nếu kho cung cấp | Cho phép phát hiện thay đổi/hỏng tệp so với giá trị digest được công bố. |
| **Metadata phiên bản** | `maven-metadata.xml` tại cấp artifact | Phục vụ truy vấn danh sách và thông tin phiên bản. |

Một số kho cung cấp tệp checksum với các hậu tố như `.sha1`, `.md5`, `.sha256` hoặc `.sha512`. Hãy kiểm tra những tệp hiện có thay vì mặc định phải có đủ mọi loại. Checksum dùng để đối chiếu dữ liệu đã tải; **checksum không thay thế việc xác minh chữ ký và khóa đáng tin cậy** khi cần kiểm chứng nguồn gốc bản phát hành.

Chữ ký tách rời có hậu tố được thêm **sau tên tệp hoàn chỉnh**: `audit-client-1.3.0.jar.asc`, chứ không phải `audit-client-1.3.0.asc.jar`. Khi kiểm chứng phát hành, mỗi chữ ký phải gắn đúng với phiên bản byte của tệp được ký.

Trường hợp mã nguồn và tài liệu: các tệp `-sources.jar` và `-javadoc.jar` không phải dependency chạy chương trình. Chúng bổ trợ trải nghiệm phát triển và có thể là thành phần cần chuẩn bị trong quy trình phát hành Maven Central tùy loại artifact/chính sách áp dụng. Không nên nhầm chúng với một version khác hoặc với thư mục `sources/`, `javadoc/` riêng.

## 5. Thực hành tra cứu trực tiếp trên Maven Central

Giả sử cần kiểm tra version `2.0.16` của `org.slf4j:slf4j-api`. Tính thư mục từ GAV, sau đó thử truy cập POM và JAR chính:

```text
https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.pom
https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.jar
```

Có thể dùng `curl` để xem HTTP status và tải POM:

```bash
# Kiểm tra tệp POM có truy cập được hay không.
curl -I -L https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.pom

# Xem nội dung POM để đọc version, packaging và dependency.
curl -fLsS https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.pom

# Xem metadata cấp artifact để biết các version mà kho công bố.
curl -fLsS https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/maven-metadata.xml
```

Trong môi trường Windows PowerShell, dùng `curl.exe` nếu tên lệnh `curl` bị ánh xạ thành alias khác. Các lệnh trên là **ví dụ thao tác**, không khẳng định mọi endpoint, tệp phụ trợ hoặc version đều khả dụng ở mọi thời điểm.

Khi cần liệt kê mọi tệp trong một thư mục phiên bản, có thể dùng giao diện duyệt kho nếu máy chủ hỗ trợ, hoặc truy vấn trực tiếp các đường dẫn dự kiến; Maven repository không bắt buộc phải cung cấp một API liệt kê directory thống nhất. Nếu không có giao diện liệt kê, không nên suy ra rằng tệp bị thiếu chỉ vì trang thư mục không hiện danh sách.

### Quy trình đối chiếu nhanh

```mermaid
flowchart TD
    A[Nhập groupId và artifactId] --> B[Tìm trên Maven Central]
    B --> C[Chọn version cụ thể]
    C --> D[Đối chiếu POM trong repository]
    D --> E{POM tồn tại?}
    E -- Không --> F[Kiểm tra GAV, URL và trạng thái đồng bộ]
    E -- Có --> G[Đọc packaging và dependency]
    G --> H[Kiểm tra artifact chính phù hợp]
    H --> I[Đối chiếu sources, javadoc, chữ ký khi áp dụng]
    I --> J[Thử resolve bằng Maven hoặc Gradle]
```

Khi là **người tiêu thụ thư viện**, ưu tiên tính tương thích và khả năng resolve của dependency. Khi là **người phát hành**, còn cần kiểm tra tính đầy đủ của bundle, namespace đã xác minh, metadata POM, chữ ký và trạng thái xuất bản của phiên bản.

## 6. Kiểm tra phiên bản được Maven hoặc Gradle thực sự sử dụng

Tìm được một version trên Central không có nghĩa dự án đang chạy với version đó. Trong một dependency graph, thư viện có thể bị kéo vào thông qua dependency bắc cầu, hoặc bị quy tắc giải quyết xung đột thay đổi phiên bản.

**Ví dụ Maven** – khai báo version cụ thể:

```xml
<dependency>
  <groupId>org.slf4j</groupId>
  <artifactId>slf4j-api</artifactId>
  <version>2.0.16</version>
</dependency>
```

Sau đó, trong dự án Maven có cấu hình plugin phù hợp, chạy:

```bash
mvn dependency:tree -Dincludes=org.slf4j:slf4j-api
```

Đầu ra dependency tree giúp đối chiếu version cuối cùng Maven sử dụng trong cây phụ thuộc. Nếu cần tải riêng một artifact để chẩn đoán, có thể dùng mục tiêu `dependency:get` của Maven Dependency Plugin:

```bash
mvn dependency:get -Dartifact=org.slf4j:slf4j-api:2.0.16 -Dtransitive=false
```

**Ví dụ Gradle Kotlin DSL**:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
```

Với dự án có cấu hình `runtimeClasspath`, lệnh sau giúp xác định version thực tế và lý do chọn version ấy:

```bash
./gradlew dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
```

Trên Windows, dùng `gradlew.bat` thay cho `./gradlew`. Tên configuration có thể khác trong dự án Android, Kotlin Multiplatform hoặc plugin không dùng `runtimeClasspath`.

Cả Maven và Gradle thường có cơ chế cache. Khi kết quả tìm kiếm trên Central khác kết quả build, cần xét thêm repository mà dự án cấu hình, cache metadata, dependency lock/constraint và repository mirror của tổ chức. Đừng vội kết luận trang Maven Central có thông tin sai.

## 7. Lỗi tra cứu và cách phân biệt nguyên nhân

| Triệu chứng | Khả năng cần kiểm tra | Cách xác minh |
| --- | --- | --- |
| Có kết quả tìm kiếm nhưng tải version thất bại | Version được nhập sai, chỉ mục chưa đồng bộ hoặc trỏ sang kho khác | Kiểm tra GAV đầy đủ và thử đúng URL POM trên repository đã cấu hình. |
| Chỉ thấy tệp `.pom`, không có `.jar` | Artifact có `packaging=pom`, thường là BOM hoặc parent | Đọc `<packaging>` và mục đích sử dụng, không tự suy là thiếu JAR. |
| Có JAR nhưng thiếu `-sources.jar` | Chưa cấu hình xuất bản sources hoặc artifact đặc thù | Kiểm tra cấu hình build/bundle; đối chiếu yêu cầu hiện hành của kho. |
| Cùng tên thư viện nhưng khác nội dung | Hai group khác nhau hoặc chọn nhầm version | So sánh `groupId`, `artifactId`, `version` và POM. |
| POM không ghi group/version ở cấp gốc | Kế thừa từ POM cha | Kiểm tra `<parent>` và POM sau khi giải quyết kế thừa. |
| Gradle/Maven dùng version khác khai báo | Dependency bắc cầu, constraint, BOM hoặc quy tắc giải quyết xung đột | Đọc `dependency:tree` hoặc `dependencyInsight`. |
| Thấy file `.asc` nhưng chưa biết tin cậy hay không | Chưa xác minh khóa và chữ ký | Kiểm chứng chữ ký với khóa tin cậy và đúng bytes của artifact. |
| Không có tệp `-SNAPSHOT` trên Central release | Snapshot thuộc kho phát triển riêng | Tra đúng kho snapshot, hoặc sử dụng phiên bản release đã công bố. |

Nếu POM hoặc artifact chính trả về `404`, hãy phân biệt **artifact không tồn tại ở đường dẫn đó** với **không thể truy cập** do proxy, xác thực, mirror hoặc lỗi mạng. HTTP status, URL thực tế và cấu hình repository là những tín hiệu để định vị nguyên nhân.

Một vấn đề khác là **bản phát hành bất biến**: với Maven Central, không nên dựa vào việc ghi đè cùng một release version để sửa nội dung đã công bố. Trong quy trình CI/CD, nếu phát hiện bản release đã xuất bản có lỗi, cần lập kế hoạch phát hành version mới theo quy trình thích hợp.

## 8. Bài thực hành: đọc một bộ phát hành từ GAV

Giả sử kho Maven chứa các tệp sau (tất cả dữ liệu đều giả định):

```text
com/acme/build/build-bom/3.2.0/build-bom-3.2.0.pom
com/acme/build/build-bom/maven-metadata.xml

com/acme/sdk/http-client/3.2.0/http-client-3.2.0.pom
com/acme/sdk/http-client/3.2.0/http-client-3.2.0.jar
com/acme/sdk/http-client/3.2.0/http-client-3.2.0-sources.jar
com/acme/sdk/http-client/3.2.0/http-client-3.2.0-javadoc.jar
com/acme/sdk/http-client/3.2.0/http-client-3.2.0.jar.asc
com/acme/sdk/http-client/maven-metadata.xml
```

POM của `com.acme.build:build-bom:3.2.0` khai báo `packaging=pom`. POM của `com.acme.sdk:http-client:3.2.0` khai báo `packaging=jar`.

Hãy tự xác định:

1. GAV chính xác của cả hai artifact là gì? Có nên tìm JAR chính của `build-bom` theo quy ước `artifactId-version.jar` hay không?
2. Trong thư mục của `http-client`, đâu là JAR thư viện chính, đâu là JAR mã nguồn và JAR tài liệu?
3. Tệp nào có chữ ký `.asc` được liệt kê? Có thể kết luận POM và hai JAR bổ sung cũng đã được ký hay không?
4. Muốn xem các version mà `http-client` công bố, cần tìm ở đâu? Nếu Gradle vẫn sử dụng version `3.1.0`, cần kiểm tra điều gì?

### Đáp án tham khảo

1. Hai GAV là `com.acme.build:build-bom:3.2.0` và `com.acme.sdk:http-client:3.2.0`. Với `packaging=pom`, việc không có JAR chính cho BOM là bình thường.
2. `http-client-3.2.0.jar` là JAR chính; `http-client-3.2.0-sources.jar` chứa mã nguồn; `http-client-3.2.0-javadoc.jar` chứa tài liệu API.
3. Danh sách chỉ cho thấy `http-client-3.2.0.jar.asc`. Không thể khẳng định các tệp khác đã được ký nếu chưa kiểm tra chữ ký của chính chúng.
4. Trước hết xem `com/acme/sdk/http-client/maven-metadata.xml`; sau đó dùng công cụ giải quyết dependency của Gradle để xem BOM, constraint và các phụ thuộc bắc cầu nào ảnh hưởng đến lựa chọn version `3.1.0`.

Khi tra cứu một thư viện để đưa vào dự án hoặc chuẩn bị xuất bản lên Maven Central, hãy luôn nối ba lớp thông tin: **tọa độ và version**, **POM và packaging**, rồi **các tệp thực tế trong repository**. Kết quả tìm kiếm chỉ giúp tìm ứng viên; chính việc đối chiếu POM, artifact và phép resolve bằng Maven/Gradle mới cho biết bản phát hành có đáp ứng nhu cầu sử dụng hoặc kiểm chứng CI/CD hay không.
