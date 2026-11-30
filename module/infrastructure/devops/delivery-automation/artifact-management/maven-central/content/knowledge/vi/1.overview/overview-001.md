# Maven Central là gì và giữ vai trò nào trong chuỗi cung ứng Java?

## 1. Vấn đề: mã nguồn của một thư viện đến được ứng dụng khác bằng cách nào?

Giả sử một nhóm phát triển thư viện Java để xử lý chuỗi. Nhóm có thể đưa mã nguồn lên GitHub, nhưng các ứng dụng muốn sử dụng thư viện vẫn cần biết: tải bản đã biên dịch ở đâu, chọn đúng phiên bản nào, thư viện còn phụ thuộc vào những thư viện nào, và làm thế nào để kiểm tra tệp nhận được có đúng với bản phát hành hay không. Nếu mỗi nhóm tự gửi tệp JAR qua email hoặc yêu cầu người dùng tự biên dịch từ Git, việc nâng cấp, kiểm soát phiên bản và tự động hóa sẽ rất khó mở rộng.

**Maven Central** giải quyết phần cốt lõi của bài toán phân phối đó. Đây là một **kho lưu trữ artifact công khai** (*public artifact repository*) quan trọng của hệ sinh thái Java/JVM, do Sonatype vận hành. Nhà phát triển thư viện xuất bản các bản phát hành có định danh và metadata rõ ràng; công cụ xây dựng như Apache Maven hoặc Gradle tải các bản phát hành này làm dependency cho dự án khác.

Trong phạm vi module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, cần nhìn Maven Central từ cả hai phía: **người công bố thư viện** (publisher) và **người sử dụng thư viện** (consumer). Việc hiểu kho lưu trữ, định danh GAV, namespace, POM, chữ ký, quy trình phát hành và kiểm chứng là nền tảng để xây dựng một chuỗi phân phối thư viện JVM có nguồn gốc rõ ràng.

Sau bài học, người học có thể giải thích:

- Maven Central khác gì với Maven, Gradle, GitHub và kho artifact nội bộ.
- Vì sao một thư viện cần bộ định danh `groupId:artifactId:version` (GAV), POM và các tệp đi kèm.
- Maven Central tham gia vào luồng từ mã nguồn, CI/CD, phát hành đến quá trình tải dependency như thế nào.
- Những bảo đảm và giới hạn của namespace, checksum, chữ ký GPG và tính bất biến phiên bản.
- Người phát hành và người tiêu thụ cần kiểm tra gì để giảm rủi ro chuỗi cung ứng.

## 2. Maven Central là gì và không phải là gì?

Một **artifact** là sản phẩm của quá trình xây dựng phần mềm: ví dụ tệp `.jar` chứa bytecode, thư viện Android dạng `.aar`, tệp `.pom` mô tả module, hoặc các tệp đính kèm phục vụ tài liệu và kiểm chứng. Một **artifact repository** lưu trữ và phục vụ các tệp này theo quy tắc định danh, phiên bản và cấu trúc đường dẫn thống nhất.

Maven Central là một **remote repository** có thể truy cập qua HTTPS. Địa chỉ tải artifact quen thuộc là `https://repo.maven.apache.org/maven2/`. Dịch vụ tra cứu và quản trị phát hành của Sonatype được cung cấp qua **Central Portal** tại `https://central.sonatype.com/`. Hai địa chỉ phục vụ những mục đích khác nhau: một bên phân phối artifact, bên kia hỗ trợ khám phá và xuất bản.

| Thành phần | Vai trò | Ví dụ khi sử dụng |
| --- | --- | --- |
| **Apache Maven** | Công cụ quản lý dự án, build, kiểm thử và phân giải dependency | Đọc `pom.xml`, chạy `mvn test`, `mvn package` |
| **Gradle** | Công cụ tự động hóa build, cũng có khả năng lấy và xuất bản artifact | Đọc `build.gradle.kts`, gọi `mavenCentral()` |
| **Maven Central** | Kho lưu trữ công khai cho các bản phát hành của thư viện JVM | Phục vụ `.jar`, `.pom` và metadata của một phiên bản |
| **Central Portal** | Giao diện và dịch vụ của Sonatype để quản lý namespace, triển khai, xác thực và công bố | Kiểm tra một deployment đã `VALIDATED` hay `PUBLISHED` |
| **Git/GitHub/GitLab** | Lưu lịch sử mã nguồn, review, issue và tag | Chứa mã nguồn được dùng để tạo bản phát hành |
| **Kho artifact nội bộ** | Phân phối phần mềm riêng hoặc làm proxy/cache theo chính sách tổ chức | Nexus Repository, Artifactory, repository doanh nghiệp |
| **Local repository** | Bộ đệm artifact trên máy phát triển hoặc máy CI | Thư mục `~/.m2/repository` của Maven |

Vì vậy, **đưa mã nguồn lên Git không đồng nghĩa đã phát hành lên Maven Central**. Ngược lại, tải được một JAR từ Central cũng không có nghĩa đã kiểm tra mã nguồn, giấy phép, mức độ an toàn hoặc người ký có đáng tin cậy hay chưa.

### Vì sao Maven Central có ảnh hưởng lớn?

Nhiều dự án Java, Kotlin, Scala và các ngôn ngữ chạy trên JVM sử dụng quy ước repository tương thích Maven. Khi một thư viện được công bố đúng cách, dự án ở nơi khác có thể khai báo dependency ngắn gọn, để công cụ build tự tìm tọa độ, tải phiên bản cần dùng và xử lý những dependency liên quan. Nhờ vậy, việc tái sử dụng thư viện và tự động hóa CI/CD không phải phụ thuộc vào quá trình trao đổi tệp thủ công.

## 3. Vị trí của Maven Central trong chuỗi cung ứng phần mềm Java

**Chuỗi cung ứng phần mềm** bao gồm những người, hệ thống và bước xử lý tạo ra, đóng gói, phân phối, lấy về và thực thi phần mềm. Với một thư viện JVM công khai, Maven Central là **điểm phân phối giữa nhà phát hành và bên sử dụng**, đồng thời là nơi các công cụ có thể tra cứu phiên bản và metadata.

```mermaid
flowchart LR
    A["Mã nguồn, commit và tag"] --> B["CI: build, test, kiểm tra"]
    B --> C["Artifact + POM + tài liệu + chữ ký"]
    C --> D["Central Portal: upload, validate, publish"]
    D --> E["Maven Central"]
    E --> F["Maven / Gradle phân giải dependency"]
    F --> G["Build ứng dụng và phân phối sản phẩm"]
    H["Quản trị khóa, quyền, phiên bản và bảo mật"] -.-> B
    H -.-> D
    H -.-> F
```

Sơ đồ thể hiện một luồng thường gặp, không phải mọi dự án đều sử dụng cùng công cụ CI hay phương pháp upload. Maven Central **không biên dịch mã nguồn thay cho publisher**; artifact đã được tạo ra trước khi được gửi để công bố.

### 3.1. Đối với nhóm phát hành

Publisher dùng pipeline để xây dựng một phiên bản từ một commit cụ thể, chạy kiểm thử, chuẩn bị POM, mã nguồn đính kèm, Javadoc, checksum và chữ ký, rồi chuyển chúng tới dịch vụ phát hành. Maven Central tạo ra điểm tải chung mà người sử dụng có thể tham chiếu bằng GAV. Nhóm phát hành phải duy trì metadata và quy trình phát hành nhất quán để các nhóm khác có thể tái sử dụng thư viện.

### 3.2. Đối với nhóm sử dụng

Consumer khai báo dependency theo GAV trong build. Maven hoặc Gradle tìm POM và artifact từ repository được cấu hình, đưa những phiên bản cần thiết vào quá trình biên dịch, kiểm thử hoặc chạy chương trình. Nếu một dependency có các dependency khác, công cụ có thể tiếp tục phân giải các thành phần phụ thuộc (transitive dependencies) theo metadata và quy tắc riêng của công cụ.

### 3.3. Đối với tổ chức và DevOps

Central tạo ra một nguồn phân phối công khai theo cấu trúc thống nhất, thuận tiện cho việc xây dựng có kiểm soát, giám sát thành phần bên thứ ba, quản lý giấy phép, quét lỗ hổng và lưu vết bản phát hành. Tuy nhiên, doanh nghiệp thường bổ sung repository proxy/cache, chính sách cho phép dependency, kiểm tra an ninh và lưu bản kê thành phần phần mềm (SBOM). Các biện pháp này thuộc trách nhiệm của pipeline và tổ chức; sự hiện diện trên Central không thay thế chúng.

## 4. Định danh GAV: mỗi thư viện có một tọa độ rõ ràng

Một thành phần Maven thường được tham chiếu qua ba tọa độ:

```text
groupId:artifactId:version
com.example:string-kit:1.2.0
```

| Trường | Ý nghĩa | Ví dụ minh họa |
| --- | --- | --- |
| `groupId` | Không gian tên của tổ chức hoặc dự án, thường dựa trên tên miền viết ngược | `com.example` |
| `artifactId` | Tên module hoặc thành phần bên trong `groupId` | `string-kit` |
| `version` | Bản phát hành cụ thể, phân biệt với những bản khác của cùng thành phần | `1.2.0` |

**Ví dụ trong bài là giả định**: `com.example:string-kit:1.2.0` không được khẳng định là một artifact đã tồn tại trên Central. Nếu sở hữu tên miền `example.com`, tổ chức có thể yêu cầu xác minh namespace phù hợp với `com.example`; không được tự nhận namespace của tổ chức khác.

Quy tắc lưu trữ thông thường đổi dấu chấm của `groupId` thành dấu gạch chéo, rồi nối `artifactId`, `version` và tên tệp:

```text
com.example:string-kit:1.2.0
  └── com/example/string-kit/1.2.0/
      ├── string-kit-1.2.0.pom
      ├── string-kit-1.2.0.jar
      ├── string-kit-1.2.0-sources.jar
      ├── string-kit-1.2.0-javadoc.jar
      ├── string-kit-1.2.0.jar.asc
      └── ... (chữ ký và checksum của các tệp tương ứng)
```

Ví dụ, URL dự kiến cho tệp POM của tọa độ giả định là:

```text
https://repo.maven.apache.org/maven2/com/example/string-kit/1.2.0/string-kit-1.2.0.pom
```

Đường dẫn trên minh họa quy tắc ánh xạ; nó có thể trả về 404 nếu artifact chưa được công bố. Ngoài GAV, hệ sinh thái Maven còn có `packaging`, `classifier` và `extension`. Chẳng hạn `string-kit-1.2.0-sources.jar` dùng classifier `sources`; nó phục vụ việc đọc mã nguồn chứ không thay thế JAR chính khi chạy ứng dụng.

### 4.1. Namespace và quyền phát hành

Central Portal yêu cầu xác minh namespace trước khi cho phép công bố. Với tên miền của tổ chức, publisher thường chứng minh quyền kiểm soát DNS bằng bản ghi TXT; với một số dịch vụ lưu trữ mã nguồn, có cách xác minh gắn với tài khoản. Namespace như `io.github.<tên-tài-khoản>` có thể phù hợp với tác giả cá nhân dùng GitHub; phương thức xác minh cụ thể phụ thuộc quy tắc hiện hành của Portal.

Việc xác minh namespace giúp chống mạo danh các `groupId` có uy tín, nhưng **không phải chứng nhận rằng mã trong mọi artifact của namespace đều an toàn**. Kiểm soát quyền truy cập tài khoản phát hành và bảo vệ thông tin xác thực vẫn đặc biệt quan trọng.

### 4.2. Phiên bản release và phiên bản SNAPSHOT

Mỗi phiên bản release chính thức trên Maven Central được quản lý theo nguyên tắc **bất biến**: sau khi đã xuất bản, publisher không thể tùy ý ghi đè byte của `1.2.0` bằng một bản build khác. Muốn sửa lỗi hoặc phát hành bản mới, nhà phát triển nên chọn phiên bản mới như `1.2.1`. Đây là điều kiện quan trọng để người tiêu thụ có thể tham chiếu cùng một định danh mà nhận cùng nội dung đã phát hành.

`1.3.0-SNAPSHOT` lại thể hiện một bản đang phát triển, có thể thay đổi theo lần build. Central Portal hiện hỗ trợ xuất bản và tiêu thụ `-SNAPSHOT` qua **repository SNAPSHOT riêng** khi namespace được bật tính năng tương ứng; các bản này không trở thành release bất biến trong kho Maven Central công khai. Do đó, không nên dùng SNAPSHOT làm bản phát hành chính thức hoặc làm đầu vào dài hạn cho build sản xuất.

Quy ước Semantic Versioning (`MAJOR.MINOR.PATCH`) thường giúp truyền đạt mức độ thay đổi API, nhưng Maven không tự kiểm chứng rằng nhà phát hành đã tuân thủ SemVer. Người sử dụng vẫn cần đọc changelog và kiểm thử khả năng tương thích.

## 5. Bộ artifact mang theo những thông tin gì?

Không nên hình dung một bản phát hành chỉ gồm tệp `.jar`. Một thư viện có thể chạy được nhưng vẫn khó sử dụng, khó xác minh hoặc không đủ điều kiện công bố nếu thiếu metadata và tệp hỗ trợ.

| Thành phần | Chức năng trong chuỗi cung ứng |
| --- | --- |
| `string-kit-1.2.0.jar` | Sản phẩm biên dịch, chứa class và tài nguyên phục vụ tiêu thụ |
| `string-kit-1.2.0.pom` | Mô tả tọa độ, thông tin dự án, giấy phép, tác giả, SCM và dependency |
| `string-kit-1.2.0-sources.jar` | Mã nguồn đính kèm giúp IDE điều hướng, gỡ lỗi và người dùng xem triển khai |
| `string-kit-1.2.0-javadoc.jar` | Tài liệu API đi kèm bản phát hành |
| `*.asc` | Chữ ký GPG/PGP tách rời, hỗ trợ kiểm tra tệp có phù hợp với khóa ký hay không |
| `*.md5`, `*.sha1`, `*.sha256`, `*.sha512` | Checksum để phát hiện khác biệt nội dung trong quá trình lưu/truyền |
| Metadata repository | Hỗ trợ công cụ tra cứu phiên bản và phân giải module |

Theo yêu cầu công bố của Sonatype, một artifact JAR thông thường cần POM, JAR nguồn và Javadoc đi kèm; các tệp chính cần chữ ký `.asc`. Tài liệu hiện hành yêu cầu checksum `MD5` và `SHA-1` cho các tệp triển khai, đồng thời hỗ trợ `SHA-256` và `SHA-512`. Plugin công bố có thể tạo checksum tự động. **Về mục đích bảo mật, cần ưu tiên thuật toán mạnh như SHA-256** khi kiểm tra nội dung; MD5 và SHA-1 không thích hợp làm bằng chứng chống giả mạo độc lập.

Trường hợp module chỉ có `packaging=pom` (ví dụ BOM hoặc parent POM) khác với thư viện JAR thông thường: không nhất thiết có JAR mã biên dịch, nguồn và Javadoc như ví dụ.

### 5.1. Vì sao POM quan trọng gần bằng JAR?

POM là **Project Object Model**, thường nằm trong tệp `pom.xml` của dự án Maven hoặc được tạo khi xuất bản từ công cụ khác. Nó không chỉ phục vụ build của publisher; **POM đã công bố** còn là đầu vào để consumer nhận biết dependency và thông tin về thành phần.

Một POM minh họa có thể chứa:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>string-kit</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <name>String Kit</name>
    <description>Thu vien minh hoa xu ly chuoi cho JVM</description>
    <url>https://github.com/example/string-kit</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0</url>
        </license>
    </licenses>
    <developers>
        <developer>
            <name>Example Team</name>
        </developer>
    </developers>
    <scm>
        <connection>scm:git:https://github.com/example/string-kit.git</connection>
        <developerConnection>scm:git:ssh://git@github.com/example/string-kit.git</developerConnection>
        <url>https://github.com/example/string-kit</url>
    </scm>
</project>
```

**Lưu ý:** dữ liệu tổ chức, URL và tên thư viện ở đây chỉ để học cách đọc POM, không phải thông tin một dự án thực. POM khi phát hành cần dùng license, thông tin nhà phát triển, SCM và URL đúng với dự án của mình. Nếu thư viện phụ thuộc vào artifact khác, POM còn cần khai báo `<dependencies>` chính xác; nếu thiếu, người dùng có thể gặp lỗi khi chạy dù tải thành công JAR chính.

### 5.2. Dependency trực tiếp và dependency bắc cầu

Giả sử ứng dụng `billing-service` khai báo trực tiếp `com.example:string-kit:1.2.0`. Nếu POM của `string-kit` khai báo một thư viện `text-parser` ở scope phù hợp, công cụ build có thể kéo thêm `text-parser` mặc dù ứng dụng không viết tọa độ đó trong file build. Đây là **transitive dependency**.

```mermaid
flowchart TD
    A["billing-service"] -->|"dependency trực tiếp"| B["com.example:string-kit:1.2.0"]
    B -->|"khai báo trong POM, ví dụ giả định"| C["com.example:text-parser:2.0.0"]
```

Khi nhiều nhánh yêu cầu những phiên bản khác nhau, Maven và Gradle có quy tắc chọn phiên bản và xử lý xung đột không hoàn toàn giống nhau. Vì vậy, GAV của dependency trực tiếp chưa đủ để mô tả toàn bộ thành phần được đưa vào ứng dụng. Cần xem **dependency tree/graph** và quản lý phiên bản của cả dependency bắc cầu.

## 6. Người sử dụng lấy thư viện từ Maven Central như thế nào?

### 6.1. Với Apache Maven

Maven sử dụng Central làm remote repository mặc định khi không có cấu hình ghi đè. Người phát triển thêm dependency vào `pom.xml`:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>string-kit</artifactId>
        <version>1.2.0</version>
    </dependency>
</dependencies>
```

Sau đó có thể chạy:

```bash
mvn dependency:tree
mvn verify
```

Lệnh thứ nhất giúp quan sát cây dependency thực tế; lệnh thứ hai chạy vòng đời kiểm tra/build thích hợp theo cấu hình dự án. Ví dụ tọa độ ở trên mang tính minh họa: để chạy thành công trên máy thật, thay bằng một artifact đã được phát hành.

Maven thường tải những thành phần còn thiếu từ repository từ xa và lưu vào bộ đệm local `~/.m2/repository`. Trong môi trường doanh nghiệp, `settings.xml` có thể định nghĩa mirror trỏ đến Nexus, Artifactory hoặc proxy nội bộ; khi đó artifact có thể đi qua cache của tổ chức thay vì tải trực tiếp từ Central.

### 6.2. Với Gradle Kotlin DSL

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:string-kit:1.2.0")
}
```

`mavenCentral()` thông báo cho Gradle nơi có thể tìm dependency; `implementation(...)` xác định thành phần cần dùng. Gradle cũng có bộ đệm và quy tắc phân giải dependency riêng. Cần phân biệt **cấu hình tải dependency từ Central** với **cấu hình xuất bản artifact lên Central**: dùng `mavenCentral()` chưa cấp quyền hay tự động phát hành thư viện của dự án.

### 6.3. Điều gì xảy ra khi phân giải một dependency?

1. Công cụ build đọc yêu cầu GAV và danh sách repository.
2. Nó kiểm tra cache, metadata và những quy tắc về phiên bản hoặc mirror.
3. Nó tải POM/metadata cần thiết, xác định thêm dependency theo scope và cấu hình liên quan.
4. Nó chọn phiên bản theo cơ chế của công cụ và tải những artifact cần cho classpath.
5. Build dùng các artifact đã phân giải để biên dịch, kiểm thử, đóng gói hoặc chạy ứng dụng.

Quá trình tải artifact tự động **không đồng nghĩa** công cụ đã xác minh nguồn gốc nhà phát hành bằng chữ ký GPG hoặc đánh giá toàn bộ mã là an toàn. Việc kiểm tra tính toàn vẹn, khóa đáng tin, danh sách dependency được phép và lỗ hổng cần được thiết lập rõ trong pipeline.

## 7. Nhà phát hành đưa một thư viện lên Maven Central ra sao?

Quy trình tổng quan dưới đây cho thấy các điểm cần kiểm soát; cấu hình Maven, Gradle và CI/CD chi tiết là những nội dung thực hành tiếp theo của module.

### Bước 1. Chốt định danh và xác minh quyền sở hữu

Chọn `groupId` phù hợp namespace đã kiểm chứng, `artifactId` ổn định và phiên bản release mới. Đăng nhập Central Portal, hoàn tất xác minh namespace qua cơ chế được hỗ trợ, kiểm tra tài khoản/người có quyền publish. Không nên xuất bản dưới `groupId` đại diện tổ chức mà nhóm không có quyền kiểm soát.

### Bước 2. Chuẩn bị dự án và metadata POM

Bảo đảm POM có GAV, tên, mô tả, URL, giấy phép, thông tin developer và SCM theo yêu cầu. Khai báo dependency thật, kiểm tra scope, tránh đưa bí mật hoặc đường dẫn nhạy cảm vào artifact. Xác nhận giấy phép phân phối cho mã và tài nguyên đi kèm.

### Bước 3. Build và kiểm thử từ một revision cụ thể

CI nên lấy source từ commit/tag đã xác định, chạy kiểm thử và các kiểm tra phù hợp, đóng gói JAR, sources và Javadoc. Gắn kết rõ **version ↔ commit/tag ↔ pipeline run ↔ artifact** giúp truy vết khi cần điều tra lỗi hoặc phát hành bản vá.

### Bước 4. Ký và chuẩn bị checksum

Dùng khóa GPG/PGP của publisher ký các tệp được yêu cầu; tạo hoặc để plugin tạo checksum. Khóa bí mật phải được quản lý như thông tin nhạy cảm, không commit vào repository. Khi vận hành CI, cấp token và quyền phát hành theo phạm vi tối thiểu, có khả năng thu hồi/luân chuyển khi cần.

### Bước 5. Upload bundle và xác nhận kết quả kiểm tra

Đưa các artifact lên **Central Publisher Portal** bằng tích hợp thích hợp. Portal kiểm tra điều kiện phát hành như cấu trúc bundle, POM, nguồn/Javadoc, chữ ký và các yêu cầu áp dụng. Deployment có thể đi qua trạng thái `VALIDATING` rồi `VALIDATED`; trường hợp không đạt thì ở `FAILED` kèm lý do cần xử lý.

### Bước 6. Công bố release

Khi deployment đã đạt validation, publisher có thể publish thủ công hoặc thiết lập tự động. Chỉ trạng thái `PUBLISHED` mới cho thấy quá trình công bố đã hoàn thành ở Portal. Sau khi xuất bản, cần dùng một phiên bản mới nếu muốn thay đổi nội dung artifact. Giao diện tìm kiếm có thể cập nhật chậm hơn so với việc tệp đã hiện diện trong repository.

### Bước 7. Kiểm tra từ góc nhìn consumer

Tạo một dự án sạch hoặc môi trường CI độc lập, khai báo GAV vừa xuất bản, tải dependency và chạy kiểm thử sử dụng API của thư viện. Kiểm tra POM, JAR, chữ ký và checksum khi cần; xác nhận các dependency bắc cầu được kéo đúng. Bước này phát hiện lỗi chỉ lộ ra ở môi trường người tiêu thụ, chẳng hạn POM khai thiếu dependency hoặc JAR được đóng gói nhầm.

### Ghi chú về công cụ phát hành hiện hành

Kể từ **30/06/2025**, hạ tầng OSSRH cũ đã kết thúc hoạt động; quy trình phát hành mới cần đi qua Central Portal hoặc cơ chế tương thích do Sonatype cung cấp. Nhiều hướng dẫn cũ chỉ cấu hình `nexus-staging-maven-plugin` và URL OSSRH không còn phản ánh trực tiếp luồng phát hành hiện tại.

Với Maven, Sonatype tài liệu hóa plugin `org.sonatype.central:central-publishing-maven-plugin`. Ví dụ cấu hình phần plugin trong `pom.xml`:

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

Phiên bản `0.12.0` là ví dụ theo tài liệu Sonatype tại thời điểm biên soạn; cần đối chiếu phiên bản và cách cấu hình mới nhất trước khi dùng thật. Plugin phải được đặt trong phần `<build><plugins>` của POM; token phát hành phải cấu hình an toàn với server ID trùng `central` trong Maven `settings.xml`. Ví dụ trên **chưa đủ để xuất bản**: dự án vẫn cần tạo sources/Javadoc, ký GPG và hoàn thiện metadata. Sau khi chuẩn bị, `mvn deploy` có thể tạo bundle và upload vào Portal để kiểm tra; với `autoPublish=false`, còn bước publish thủ công sau khi validation đạt.

Với Gradle, có thể dùng quy trình `maven-publish` kết hợp tích hợp Central Portal thích hợp, hoặc giải pháp cộng đồng được Sonatype liệt kê trong tài liệu. Tại thời điểm biên soạn, Sonatype chưa cung cấp plugin Gradle chính thức tương đương plugin Maven nói trên; vì thế phải kiểm tra kỹ plugin, endpoint, quản lý credential và bước xác nhận trạng thái publish thay vì giả định `publish` mặc định sẽ đẩy thẳng lên Central.

## 8. Giá trị và giới hạn của các cơ chế tin cậy

Maven Central đóng vai trò quan trọng trong chuỗi cung ứng, nhưng **được phân phối qua một repository lớn không có nghĩa artifact tự động đáng tin tuyệt đối**. Cần phân biệt rõ các lớp bảo vệ:

| Cơ chế | Cho biết điều gì? | Không tự bảo đảm điều gì? |
| --- | --- | --- |
| **Namespace verification** | Người publish đã chứng minh quyền kiểm soát namespace theo quy trình quy định | Mã nguồn không có mã độc hay người giữ tài khoản không bị chiếm quyền |
| **GAV và release bất biến** | Thành phần có danh tính/phiên bản ổn định, nội dung release không được tùy tiện ghi đè | Phiên bản đó không có lỗ hổng hoặc lỗi thiết kế |
| **Checksum** | Tệp đã tải phù hợp với giá trị băm đã đối chiếu | Giá trị băm lấy từ cùng nguồn không đáng tin có thể bảo đảm danh tính người phát hành |
| **Chữ ký GPG/PGP** | Có thể kiểm tra tệp tương ứng với chữ ký và khóa công khai của người ký | Khóa đó thực sự thuộc về đúng nhóm tác giả nếu chưa xác thực qua kênh tin cậy |
| **POM/SCM/license metadata** | Cung cấp thông tin truy vết, điều khoản và đồ thị dependency | Nội dung khai báo luôn đúng hoặc luôn đáp ứng chính sách doanh nghiệp |
| **CI, SBOM, SCA và policy** | Giúp kiểm soát đầu vào, thành phần, lỗ hổng và quy trình | Loại bỏ hoàn toàn rủi ro từ mã và hạ tầng bên ngoài |

### 8.1. Ví dụ kiểm chứng chữ ký

Sau khi tải một release thực tế cùng tệp chữ ký tương ứng, có thể dùng:

```bash
gpg --verify library-1.2.0.jar.asc library-1.2.0.jar
```

Lệnh chỉ minh họa tên tệp. Kết quả “Good signature” chỉ nói rằng chữ ký hợp lệ **so với khóa ký được cung cấp**; người kiểm tra phải xác minh fingerprint của khóa qua kênh đáng tin và xem khóa có đúng là khóa của publisher dự kiến hay không. Kiểm tra checksum mạnh như SHA-256 giúp phát hiện thay đổi byte, nhưng bản thân nó không tạo ra bằng chứng độc lập về danh tính người ký.

### 8.2. Những rủi ro điển hình

- **Typosquatting:** thêm dependency có tên gần giống gói phổ biến nhưng thuộc namespace khác. Biện pháp: tra cứu chính xác GAV từ nguồn chính thức, review mọi thay đổi dependency.
- **Tài khoản hoặc token publish bị lộ:** kẻ tấn công có thể phát hành bản mới dưới namespace bị chiếm. Biện pháp: phân quyền, bảo vệ token/khóa, xem audit trail và có quy trình thu hồi.
- **Dependency bắc cầu bị ảnh hưởng:** một thành phần được kéo gián tiếp có thể chứa lỗi hoặc mã độc. Biện pháp: kiểm tra dependency tree, SCA, SBOM và cập nhật có kiểm thử.
- **Build không tái lập được:** cùng source tag nhưng toolchain, plugin hoặc dependency động dẫn tới kết quả khác. Biện pháp: cố định phiên bản công cụ và dependency, dùng lockfile/verification metadata khi phù hợp, lưu thông tin build.
- **Repository hoặc mirror ngoài ý muốn:** cấu hình tự thêm nguồn artifact kém tin cậy có thể thay đổi nơi tải. Biện pháp: quản lý thứ tự repository, mirror và chính sách chỉ cho phép nguồn đã duyệt.

Các biện pháp bổ sung có thể gồm quét lỗ hổng và giấy phép theo lịch, sinh SBOM dạng CycloneDX/SPDX, lưu provenance của CI và cô lập quyền publish. SBOM cho biết thành phần nào có trong bản build; provenance giúp trả lời bản phát hành được tạo bởi quy trình và nguồn nào. Chúng bổ trợ metadata của Maven Central chứ không được Maven Central tự động cung cấp đầy đủ cho mọi thư viện.

## 9. Maven Central và repository nội bộ phối hợp ra sao?

Central phù hợp cho bản phát hành công khai mà người khác được phép tải. Ngược lại, thư viện chỉ dùng nội bộ, artifact chứa mã riêng hoặc các gói chưa muốn công bố thường được lưu trong repository có kiểm soát truy cập. Nhiều tổ chức đặt một repository manager làm **proxy/cache** trước Central để giảm lượt tải, quan sát dependency và áp dụng chính sách tập trung.

```mermaid
flowchart LR
    D["Nhà phát triển / CI"] --> P["Proxy repository nội bộ"]
    P -->|"cache miss"| C["Maven Central"]
    P -->|"artifact được phép"| D
    I["Thư viện nội bộ"] --> R["Hosted repository riêng"]
    D --> R
```

Không nên nhầm repository **hosted** (lưu bản của tổ chức) và **proxy** (lấy rồi cache bản từ nguồn bên ngoài). Với release công khai, việc có mirror không thay đổi danh tính GAV; tuy nhiên chính sách kiểm tra, lịch cập nhật cache và cấu hình nguồn có thể ảnh hưởng tới artifact mà build thực sự lấy về. Trong môi trường CI, cần lưu lại đường dẫn repository, phiên bản công cụ và dependency graph phục vụ điều tra.

## 10. Tình huống thực tế: phát hành `string-kit` cho ba nhóm sử dụng

Nhóm A duy trì thư viện `string-kit` cho ba ứng dụng Java. Trước đây nhóm A gửi `string-kit.jar` trực tiếp qua chat. Một ứng dụng còn dùng JAR cũ, một ứng dụng nhận bản build mới có cùng tên tệp, còn nhóm vận hành không biết thư viện phụ thuộc vào gói nào. Các bản build không có cách đối chiếu nhất quán.

Khi chuyển sang cơ chế phát hành tương thích Maven Central:

1. Nhóm A đăng ký namespace sở hữu hợp pháp, chọn `com.example:string-kit:1.2.0` làm định danh minh họa.
2. Pipeline build từ commit/tag của bản `1.2.0`, chạy kiểm thử, tạo JAR, POM, sources, Javadoc, chữ ký và checksum.
3. Nhóm A upload và kiểm tra deployment trên Central Portal, chỉ thông báo phát hành sau khi trạng thái đạt `PUBLISHED`.
4. Ba nhóm sử dụng khai báo cùng GAV trong Maven hoặc Gradle, kiểm tra dependency graph và xác nhận hành vi ứng dụng bằng kiểm thử.
5. Khi phát hiện lỗi, nhóm A phát hành `1.2.1`; người dùng chủ động nâng phiên bản theo quy trình thay đổi của mình. Nội dung của `1.2.0` không bị sửa âm thầm.

**Giá trị đạt được:** cùng một tọa độ xác định cùng một release, artifact có metadata cho công cụ, thư viện được phân phối tự động, bản phát hành có dấu vết từ source/CI đến consumer và có thể quản trị quyền phát hành. Điều này vẫn đòi hỏi kiểm thử và các lớp bảo mật bổ sung trước khi triển khai vào sản xuất.

### Bài tập tự kiểm tra

1. Một dự án đang dùng `com.example:payment-api:2.1.0`. Nếu publisher sửa nội dung nhưng giữ nguyên GAV, điều gì vi phạm nguyên tắc release? Cách sửa đúng là gì?
2. POM của thư viện chỉ cung cấp JAR chính, thiếu metadata SCM và license. Điều này ảnh hưởng như thế nào đến phát hành và truy vết nguồn gốc?
3. Một ứng dụng khai báo một dependency trực tiếp nhưng cây dependency xuất hiện thêm bảy thư viện. Những thư viện đó đến từ đâu và cần kiểm tra bằng công cụ nào?
4. Vì sao có chữ ký `.asc` hợp lệ vẫn chưa đủ để kết luận người ký là chủ sở hữu thư viện đáng tin?
5. Vì sao `mavenCentral()` trong Gradle cho phép **tiêu thụ** dependency nhưng chưa phải một cấu hình **xuất bản**?

**Gợi ý đối chiếu:** (1) release trên Central bất biến; phát hành `2.1.1` hoặc phiên bản mới thích hợp. (2) Metadata thiếu làm giảm khả năng xác minh, truy vết và có thể khiến deployment không qua validation. (3) Đó thường là dependency bắc cầu; xem `mvn dependency:tree` hoặc báo cáo dependencies của Gradle. (4) Cần xác minh fingerprint và nguồn tin cậy của khóa. (5) `mavenCentral()` chỉ thêm nơi phân giải; publish đòi quyền namespace, metadata, ký và quy trình Portal.

## 11. Tài liệu chính thức để học sâu hơn

- [Apache Maven – Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): remote/local repository, cache, mirror và cơ chế tải artifact.
- [Sonatype – Register a Namespace](https://central.sonatype.org/register/namespace/): lựa chọn `groupId` và xác minh namespace.
- [Sonatype – Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM, sources/Javadoc, chữ ký và checksum.
- [Sonatype – Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): cấu hình plugin và các trạng thái công bố.
- [Sonatype – Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/): thông tin về các tích hợp Gradle.
- [Sonatype – Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/): repository SNAPSHOT riêng và giới hạn của snapshot.
- [Sonatype – OSSRH Sunset](https://central.sonatype.org/publish/publish-maven/): thay đổi hạ tầng phát hành từ năm 2025.

Điểm cần nhớ khi làm các bài tiếp theo: **Maven Central là hạ tầng phân phối artifact của chuỗi cung ứng Java/JVM**. GAV trả lời “đây là thành phần và phiên bản nào”, POM trả lời “thành phần này là gì và phụ thuộc vào đâu”, chữ ký/checksum hỗ trợ kiểm chứng tệp, còn namespace, CI/CD và kiểm soát nguồn gốc giúp các nhóm phát hành và sử dụng thư viện một cách có thể truy vết.
