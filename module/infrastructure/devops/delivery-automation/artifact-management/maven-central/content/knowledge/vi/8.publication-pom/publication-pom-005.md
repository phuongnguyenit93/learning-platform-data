# Đối chiếu yêu cầu metadata hiện hành của Maven Central

Một thư viện JVM có thể build thành công nhưng vẫn bị từ chối khi phát hành lên Maven Central nếu POM thiếu thông tin bắt buộc, khai báo sai tọa độ hoặc không kèm các file nguồn, tài liệu, checksum và chữ ký theo yêu cầu. POM là hợp đồng metadata giữa nhà phát hành và công cụ quản lý dependency của người tiêu thụ: nó giúp nhận diện artifact, hiểu giấy phép, truy vết mã nguồn và phân giải dependency bắc cầu.

Bài học thuộc chương **POM xuất bản** của quy trình phân phối thư viện JVM qua Maven Central. Nội dung đối chiếu tài liệu chính thức của Sonatype Central tại thời điểm biên soạn **30/11/2026**. Yêu cầu có thể được Sonatype cập nhật; trước mỗi release, hãy kiểm tra lại trang Requirements và hướng dẫn publishing hiện hành.

Sau bài học, người học có thể:

- Nhận diện các trường POM Maven Central yêu cầu và phân biệt chúng với thông tin được khuyến nghị.
- Kiểm tra GAV, packaging, tên, mô tả, URL dự án, license, developer và SCM.
- Đối chiếu POM của từng artifact với dependency thực tế và nguồn mã tương ứng.
- Lập danh sách source/Javadoc JAR, checksum và chữ ký cần có trong bundle phát hành.
- Phát hiện các lỗi metadata phổ biến trước khi gửi deployment lên Central Publisher Portal.

## 1. Phạm vi của yêu cầu metadata

Sonatype Central đặt ra các yêu cầu tối thiểu nhằm bảo đảm người dùng tìm được thông tin cần thiết về component được phát hành. Khi build bằng Maven, nhiều thông tin có thể được lấy từ POM dự án. Khi build bằng Gradle hoặc công cụ khác, nhà phát hành phải tạo POM và bảo đảm POM chứa đúng các trường được yêu cầu.

Cần phân biệt ba lớp kiểm tra:

| Lớp | Nội dung | Bằng chứng |
| --- | --- | --- |
| **Metadata POM** | Tọa độ, thông tin dự án, license, developer, SCM và dependency | File .pom của đúng GAV |
| **Các file đi kèm** | Artifact chính, sources, Javadoc, checksum và chữ ký | Danh sách file trong bundle và repository layout |
| **Quy trình phát hành** | Namespace, quyền publish, validation và trạng thái deployment | Central Portal và kết quả validation/publish |

Một POM hợp lệ về XML chưa chắc đạt yêu cầu Central. Tương tự, plugin publishing chạy xong không tự chứng minh mọi trường metadata đã đầy đủ. Cần kiểm tra POM được tạo ra và bundle thực tế trước khi upload.

## 2. Các trường POM bắt buộc

Trang Requirements của Sonatype liệt kê những thông tin POM cần có. Bảng dưới đây tóm tắt cách đối chiếu:

| Trường / phần tử | Yêu cầu | Cách kiểm tra |
| --- | --- | --- |
| **groupId** | Tọa độ nhóm, bắt đầu từ namespace theo tên miền đảo ngược | Thuộc namespace đã được xác minh và đúng nhóm dự án |
| **artifactId** | Tên duy nhất của component | Phản ánh đúng thư viện/module được phát hành |
| **version** | Phiên bản component; không được kết thúc bằng -SNAPSHOT | Là release version cụ thể, không phải bản đang phát triển |
| **packaging** | Cần khai báo nếu khác packaging mặc định jar | Ví dụ pom, maven-plugin, war |
| **name** | Tên dễ đọc của dự án/component | Không để trống; dùng tên có ý nghĩa |
| **description** | Mô tả dự án | Nêu rõ chức năng hoặc mục đích |
| **url** | URL cung cấp thêm thông tin về dự án | Dẫn tới trang dự án hoặc trang thông tin phù hợp |
| **licenses** | Khai báo license dùng để phân phối component | Tên và URL license phản ánh đúng quyền phân phối |
| **developers** | Thông tin developer | Ghi thông tin nhóm/cá nhân chịu trách nhiệm phù hợp |
| **scm** | Thông tin kết nối hệ thống quản lý mã nguồn | Khai báo connection và thông tin SCM tương ứng |

Các trường GAV xác định vị trí component trong repository. groupId thường dùng tên miền đảo ngược, artifactId xác định component, còn version xác định lần phát hành. Sonatype khuyến nghị Semantic Versioning để người dùng hiểu mức thay đổi; đây là khuyến nghị về versioning, trong khi điều kiện cụ thể được nêu rõ là version không kết thúc bằng -SNAPSHOT.

Nếu packaging là jar mặc định, POM có thể không cần ghi phần tử packaging. Nếu dùng loại khác, cần khai báo rõ, ví dụ pom cho BOM hoặc parent POM, maven-plugin cho Maven plugin. Không nên ghi packaging chỉ theo phần mở rộng file mà không kiểm tra loại component thực tế.

**Namespace và GAV có liên quan nhưng không thay thế nhau.** Việc ghi groupId trong POM không tự cấp quyền xuất bản namespace đó. Quyền publish phải được xác minh riêng trong Central Portal.

## 3. Tên, mô tả và URL dự án

Sonatype yêu cầu có đủ ba phần tử name, description và url. Đây là thông tin hiển thị cho con người, giúp người tiêu thụ hiểu component thay vì chỉ nhìn chuỗi tọa độ.

Ví dụ:

```xml
<name>Acme JSON Codec</name>
<description>Thư viện mã hóa và giải mã JSON cho ứng dụng JVM.</description>
<url>https://github.com/acme/json-codec</url>
```

Nội dung nên đáp ứng các tiêu chí:

- name ngắn gọn, nhận diện được dự án; có thể dùng tên sản phẩm hoặc tên ghép từ tọa độ.
- description mô tả chức năng thực tế, tránh khẩu hiệu chung chung như “best library” hoặc “useful tools”.
- url dẫn tới trang dự án, tài liệu hoặc trang chủ có thông tin hữu ích; không dùng URL giả, localhost hoặc đường dẫn chỉ có ý nghĩa trong mạng nội bộ nếu không giải thích được.

Đừng nhầm url ở cấp POM với URL SCM. URL dự án là điểm bắt đầu cho người muốn tìm hiểu component; SCM mô tả hệ thống quản lý mã nguồn và cách kết nối tới nó.

## 4. Khai báo license chính xác

Sonatype yêu cầu POM khai báo license hoặc các license dùng để phân phối component. Ví dụ Apache License 2.0:

```xml
<licenses>
    <license>
        <name>Apache License, Version 2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0</url>
    </license>
</licenses>
```

Nếu dự án dùng MIT License, nội dung phải phản ánh đúng license đó, không sao chép ví dụ Apache 2.0 chỉ để làm POM qua validation.

Một số dự án có nhiều thành phần với license khác nhau. Cần xác định license áp dụng cho artifact đang phát hành và các thành phần được đóng gói bên trong. Nếu một dependency có điều khoản riêng, POM của dự án không làm thay đổi license của dependency đó.

Khi tổ chức dùng SPDX để thống nhất cách nhận diện license, có thể đối chiếu tên/định danh trong [SPDX License List](https://spdx.org/licenses/). Việc ghi tên license trong POM là metadata; nó không thay thế việc xác minh quyền sở hữu trí tuệ và quyền phân phối source/binary.

**Không khai báo license mà dự án chưa được phép sử dụng.** Nếu chưa xác định quyền phân phối, dừng phát hành và yêu cầu chủ sở hữu dự án hoặc bộ phận có thẩm quyền làm rõ.

## 5. Thông tin developer

Sonatype yêu cầu thông tin developer trong POM. Cấu trúc Maven hỗ trợ các trường như name, email, url, organization và organizationUrl:

```xml
<developers>
    <developer>
        <name>Acme Platform Team</name>
        <email>platform-maintainers@example.org</email>
        <organization>Acme</organization>
        <organizationUrl>https://example.org</organizationUrl>
    </developer>
</developers>
```

Các giá trị trên chỉ là dữ liệu minh họa. Khi phát hành thật, hãy ghi thông tin có thể duy trì lâu dài và được tổ chức cho phép công khai. Nếu nhóm dùng email nhóm hoặc trang hồ sơ tổ chức làm điểm liên hệ, hãy bảo đảm địa chỉ đó được theo dõi.

Không nên đưa địa chỉ cá nhân, thông tin nhân sự nội bộ hoặc email không còn được quản lý vào metadata công khai. Mục tiêu là để người tiêu thụ biết ai duy trì component và tìm được kênh liên hệ phù hợp.

Tài liệu Sonatype nêu developer information là thành phần bắt buộc, nhưng không nên tự suy diễn rằng mọi child element trong ví dụ đều là trường bắt buộc độc lập. Hãy cung cấp các thông tin chính xác, hữu ích và phù hợp với cấu trúc POM Maven.

## 6. Thông tin SCM

POM cần khai báo thông tin kết nối tới hệ thống quản lý mã nguồn (SCM). Các phần tử thường dùng:

- connection: chuỗi kết nối chỉ đọc.
- developerConnection: chuỗi kết nối dành cho developer, thường hỗ trợ quyền ghi.
- url: địa chỉ web của giao diện SCM.

Ví dụ Git:

```xml
<scm>
    <connection>scm:git:https://github.com/acme/json-codec.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/acme/json-codec.git</developerConnection>
    <url>https://github.com/acme/json-codec</url>
    <tag>json-codec-1.2.0</tag>
</scm>
```

Các trường SCM phải phản ánh hệ thống và repository thực tế. tag có thể được dùng để liên kết release với revision/tag tương ứng; hãy bảo đảm tên tag tồn tại và trỏ tới source đã tạo artifact.

Sonatype yêu cầu SCM information, nhưng tài liệu nêu rõ URL SCM **không bắt buộc phải truy cập công khai**. Nếu source repository là private, có thể khai báo URL private hoặc placeholder nói rõ SCM không public. Điều này không có nghĩa được phép ghi thông tin xác thực hoặc token vào POM.

Không nhầm developerConnection với credential. POM công khai chỉ nên chứa chuỗi SCM phù hợp, không chứa mật khẩu, private key hoặc thông tin đăng nhập.

## 7. Khai báo dependency đúng để người tiêu thụ phân giải được

Sonatype strongly recommends đưa dependency chính xác của dự án vào POM. Đây là khuyến nghị có ảnh hưởng trực tiếp đến trải nghiệm sử dụng: Maven và các công cụ tương thích cần metadata dependency để giải quyết các thư viện bắc cầu, thay vì bắt consumer tự khai báo thủ công.

Ví dụ:

```xml
<dependencies>
    <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
        <version>2.0.16</version>
        <scope>compile</scope>
    </dependency>
</dependencies>
```

Khi đối chiếu dependency, cần kiểm tra:

- GAV của dependency có đúng và version có tồn tại trong repository mà consumer sử dụng không?
- Scope (compile, runtime, provided, test) có phản ánh đúng nhu cầu của component không?
- Dependency có phải optional hoặc chỉ dùng trong test/build không?
- Có exclusions hoặc dependency management làm thay đổi kết quả phân giải không?
- POM có vô tình kéo dependency nội bộ hoặc repository private không truy cập được không?

Dependency dùng để biên dịch hoặc chạy thư viện phải được mô tả theo đúng phạm vi. Không đưa JUnit, test fixture hay công cụ build vào dependency runtime chỉ vì chúng xuất hiện trong môi trường phát triển.

### Không nhúng repository riêng vào POM phát hành

Tài liệu Sonatype **không khuyến khích** sử dụng phần tử repositories và pluginRepositories trong POM. Nếu component cần một dependency, nên phát hành dependency đó lên Central khi phù hợp thay vì yêu cầu người tiêu thụ tự thêm repository ngoài. Điều này áp dụng cả component của chính nhà phát hành và dependency bên thứ ba.

Một POM phát hành có chứa URL repository nội bộ có thể khiến người ngoài tổ chức không thể phân giải dependency. Hãy rà soát các phần tử này trong POM cuối cùng và bảo đảm metadata không dựa vào hạ tầng private ngoài dự kiến.

## 8. Ví dụ POM hoàn chỉnh để đối chiếu

Ví dụ dưới đây minh họa một thư viện JAR. Tên miền, GAV, email và repository là dữ liệu giả định; cần thay bằng thông tin thật của dự án.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>json-codec</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <name>Acme JSON Codec</name>
    <description>Thư viện mã hóa và giải mã JSON cho ứng dụng JVM.</description>
    <url>https://github.com/acme/json-codec</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0</url>
        </license>
    </licenses>

    <developers>
        <developer>
            <name>Acme Platform Team</name>
            <email>platform-maintainers@example.org</email>
            <organization>Acme</organization>
            <organizationUrl>https://example.org</organizationUrl>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://github.com/acme/json-codec.git</connection>
        <developerConnection>scm:git:ssh://git@github.com/acme/json-codec.git</developerConnection>
        <url>https://github.com/acme/json-codec</url>
        <tag>json-codec-1.2.0</tag>
    </scm>

    <dependencies>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>2.0.16</version>
            <scope>compile</scope>
        </dependency>
    </dependencies>
</project>
```

Đây là ví dụ cấu trúc để đối chiếu, không phải POM có thể phát hành nguyên trạng. Trước release cần xác nhận:

1. Namespace com.acme.platform đã được xác minh và tài khoản có quyền publish.
2. artifactId, version và tag SCM khớp bản release thực tế.
3. License thật sự áp dụng cho component và các nội dung được phân phối.
4. Developer/contact và URL dự án là thông tin đúng, được phép công bố.
5. Dependency được khai báo đầy đủ, không dựa vào repository private.
6. Artifact chính, source/Javadoc JAR, checksum và chữ ký đã được tạo theo yêu cầu hiện hành.

## 9. POM khi build bằng Gradle

Khi dùng Gradle Maven Publish Plugin, POM có thể được tạo từ publication và cấu hình metadata trong block pom. Ví dụ Kotlin DSL:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.platform"
version = "1.2.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "json-codec"

            pom {
                name = "Acme JSON Codec"
                description = "Thư viện mã hóa và giải mã JSON cho ứng dụng JVM."
                url = "https://github.com/acme/json-codec"

                licenses {
                    license {
                        name = "Apache License, Version 2.0"
                        url = "https://www.apache.org/licenses/LICENSE-2.0"
                    }
                }

                developers {
                    developer {
                        name = "Acme Platform Team"
                        email = "platform-maintainers@example.org"
                        organization = "Acme"
                        organizationUrl = "https://example.org"
                    }
                }

                scm {
                    connection = "scm:git:https://github.com/acme/json-codec.git"
                    developerConnection = "scm:git:ssh://git@github.com/acme/json-codec.git"
                    url = "https://github.com/acme/json-codec"
                }
            }
        }
    }
}
```

Các giá trị ví dụ cần được thay bằng metadata của dự án. Cấu hình trên minh họa các trường POM; nó **không tự hoàn thiện toàn bộ quy trình Central publishing** như ký artifact, chuẩn bị Javadoc/sources, tạo checksum hoặc upload bundle.

Đối với Gradle, cần xem POM thực tế được tạo bởi publication, không chỉ đọc script. Có thể dùng tác vụ sinh POM tương ứng với tên publication, ví dụ:

```bash
./gradlew generatePomFileForMavenJavaPublication
```

Sau đó tìm POM được sinh trong thư mục build của module và kiểm tra các trường GAV, name, description, URL, license, developer, SCM và dependencies. Tên tác vụ và đường dẫn output phụ thuộc tên publication và cấu hình dự án.

## 10. Sources JAR, Javadoc JAR, checksum và chữ ký

Metadata POM không phải toàn bộ bundle phát hành. Theo trang Requirements của Sonatype tại thời điểm biên soạn:

### Sources và Javadoc

Project có packaging khác pom phải cung cấp JAR chứa source và Javadoc. Với mỗi JAR chính có tên dạng artifactId-version.jar, cần JAR tương ứng:

```text
json-codec-1.2.0.jar
json-codec-1.2.0-sources.jar
json-codec-1.2.0-javadoc.jar
```

Sonatype không đánh giá nội dung source/Javadoc trong bước yêu cầu này, nhưng khuyến nghị source chính xác và tài liệu đầy đủ. Nếu không thể cung cấp source hoặc documentation, tài liệu cho phép dùng JAR placeholder để qua validation và khuyến nghị đưa README.md vào JAR để chỉ nơi tìm thông tin thêm. Với thư viện thực tế, nên cung cấp source/Javadoc hữu ích thay vì dùng placeholder.

Với packaging pom như BOM hoặc parent POM, yêu cầu source/Javadoc JAR này không áp dụng theo quy tắc nêu trên.

### Checksum

Tất cả file được triển khai cần checksum có giá trị hex:

- .md5 và .sha1: bắt buộc.
- .sha256 và .sha512: được hỗ trợ nhưng không bắt buộc.

Ví dụ cho POM và các JAR:

```text
json-codec-1.2.0.pom.md5
json-codec-1.2.0.pom.sha1
json-codec-1.2.0.jar.md5
json-codec-1.2.0.jar.sha1
json-codec-1.2.0-sources.jar.md5
json-codec-1.2.0-sources.jar.sha1
json-codec-1.2.0-javadoc.jar.md5
json-codec-1.2.0-javadoc.jar.sha1
```

### Chữ ký GPG/PGP

Mỗi file được triển khai cần chữ ký GPG/PGP tương ứng dạng .asc, ví dụ:

```text
json-codec-1.2.0.pom.asc
json-codec-1.2.0.jar.asc
json-codec-1.2.0-sources.jar.asc
json-codec-1.2.0-javadoc.jar.asc
```

Hai ngoại lệ cần nhớ:

- File .asc không cần checksum.
- File checksum không cần file chữ ký .asc.

Chữ ký cần được tạo bằng khóa phù hợp, bảo vệ private key và kiểm tra khả năng xác minh bằng public key đáng tin cậy. Việc file .asc tồn tại chưa chứng minh khóa ký thuộc đúng nhà phát hành.

### Ví dụ bundle ở repository layout

```text
com/acme/platform/json-codec/1.2.0/
├── json-codec-1.2.0.pom
├── json-codec-1.2.0.pom.asc
├── json-codec-1.2.0.pom.md5
├── json-codec-1.2.0.pom.sha1
├── json-codec-1.2.0.jar
├── json-codec-1.2.0.jar.asc
├── json-codec-1.2.0.jar.md5
├── json-codec-1.2.0.jar.sha1
├── json-codec-1.2.0-sources.jar
├── json-codec-1.2.0-sources.jar.asc
├── json-codec-1.2.0-sources.jar.md5
├── json-codec-1.2.0-sources.jar.sha1
├── json-codec-1.2.0-javadoc.jar
├── json-codec-1.2.0-javadoc.jar.asc
├── json-codec-1.2.0-javadoc.jar.md5
└── json-codec-1.2.0-javadoc.jar.sha1
```

Đây là danh sách minh họa các file cốt lõi; các checksum SHA-256/SHA-512 có thể bổ sung. Với nhiều artifact hoặc classifier, cần tạo và kiểm tra các file tương ứng cho từng file được triển khai.

## 11. Những gì plugin publishing tạo và những gì nhà phát hành phải kiểm tra

Khi dùng Maven, central-publishing-maven-plugin hỗ trợ tạo bundle và gửi lên Central Publisher Portal. Tài liệu plugin nêu rõ plugin **không tạo mọi điều kiện tiên quyết** của bundle hợp lệ: nhà phát hành vẫn phải chuẩn bị sources/Javadoc JAR, file chữ ký và metadata POM bắt buộc. Plugin có thể sinh checksum cho file trong bundle; mặc định cấu hình hiện tại là tạo các checksum được hỗ trợ.

Vì vậy, không nên suy luận:

- Plugin đã chạy thành công ⇒ POM chắc chắn đủ metadata.
- Có JAR chính ⇒ source/Javadoc đã được tạo.
- Có checksum ⇒ file đã được ký.
- Upload thành công ⇒ deployment đã qua validation và được publish công khai.

Sau build, hãy xem thư mục staging/bundle và kiểm tra danh sách file thực tế. Sau upload, đọc kết quả validation trong Central Portal; sửa lỗi ở source/build và tạo deployment mới nếu cần.

## 12. Quy trình đối chiếu metadata trước khi publish

Thực hiện theo thứ tự sau để tránh bỏ sót:

1. **Chốt GAV:** đối chiếu namespace đã xác minh, groupId, artifactId, version release; bảo đảm version không kết thúc bằng -SNAPSHOT.
2. **Kiểm tra packaging:** nếu khác jar mặc định, khai báo rõ; nếu là pom, xác định đây là BOM hoặc parent POM có mục đích.
3. **Kiểm tra thông tin dự án:** có name, description, url; nội dung đúng với component được phát hành.
4. **Kiểm tra license:** khai báo license thật sự áp dụng và đã được phép phân phối.
5. **Kiểm tra developer:** có thông tin developer/nhóm duy trì chính xác, được phép công bố.
6. **Kiểm tra SCM:** có kết nối SCM và URL phù hợp; tag/revision phản ánh source tạo release. Nếu SCM private, mô tả rõ tính private, không đưa credential vào POM.
7. **Kiểm tra dependencies:** khai báo đúng dependency; loại test/build-only khỏi runtime; rà soát repositories/pluginRepositories và phụ thuộc private.
8. **Kiểm tra file đi kèm:** với packaging khác pom, có source và Javadoc JAR tương ứng; kiểm tra POM/JAR/classifier thực tế.
9. **Kiểm tra checksum/chữ ký:** .md5, .sha1 cho file được triển khai; .asc chữ ký GPG/PGP tương ứng; SHA-256/SHA-512 có thể bổ sung.
10. **Kiểm tra bundle và validation:** kiểm tra repository layout, file trùng lặp/không cần thiết và kết quả Central Publisher Portal.

Sơ đồ quy trình:

```mermaid
flowchart TD
    A["Chốt GAV và packaging"] --> B["Đối chiếu name, description, URL"]
    B --> C["Đối chiếu license, developer, SCM"]
    C --> D["Kiểm tra dependency và repository"]
    D --> E["Tạo artifact chính, sources, Javadoc"]
    E --> F["Tạo checksum và chữ ký"]
    F --> G["Review bundle và POM thực tế"]
    G --> H["Upload Central Publisher Portal"]
    H --> I{"Validation đạt?"}
    I -->|Không| J["Sửa build/metadata và tạo deployment mới"]
    J --> E
    I -->|Có| K["Publish và kiểm tra artifact công khai"]
```

## 13. Lỗi metadata thường gặp

| Lỗi | Vì sao có vấn đề | Cách sửa |
| --- | --- | --- |
| Thiếu name, description hoặc url | Thiếu thông tin dự án mà Central yêu cầu | Bổ sung nội dung chính xác vào POM được phát hành |
| Version kết thúc bằng -SNAPSHOT | Snapshot là version phát triển, không phải release version của Central | Chọn release version cụ thể |
| Không khai báo packaging khi khác jar | Consumer/build tool hiểu sai loại component | Khai báo pom, maven-plugin hoặc packaging phù hợp |
| Thiếu licenses | Người tiêu thụ không biết điều khoản phân phối | Xác minh license rồi khai báo đúng |
| Thiếu developers | Thiếu thông tin bên duy trì | Bổ sung thông tin developer/nhóm phù hợp |
| Thiếu scm | Khó truy vết mã nguồn/revision | Bổ sung connection và URL SCM; nêu rõ nếu private |
| POM có dependency nhưng thiếu version có hiệu lực | Consumer không giải quyết được dependency | Kiểm tra parent/BOM/dependencyManagement và POM cuối cùng |
| POM chứa repository nội bộ | Consumer bên ngoài có thể không truy cập được dependency | Đưa dependency cần thiết lên Central hoặc thiết kế lại kênh phân phối |
| Thiếu source/Javadoc JAR | Bundle không đáp ứng yêu cầu với packaging khác pom | Cấu hình build sinh file tương ứng |
| Thiếu .md5, .sha1 hoặc chữ ký | Bundle thiếu file bắt buộc theo yêu cầu hiện hành | Kiểm tra plugin và file thực tế trước khi upload |
| POM mẫu đúng nhưng POM sinh ra sai | Metadata bị kế thừa/ghi đè hoặc publication không dùng cấu hình dự kiến | Kiểm tra file POM cuối cùng của đúng publication/GAV |

## 14. Checklist release

- [ ] POM của từng artifact có GAV đúng và namespace đã được xác minh.
- [ ] Version không kết thúc bằng -SNAPSHOT.
- [ ] Packaging được khai báo nếu khác jar mặc định.
- [ ] Có name, description và url chính xác.
- [ ] Có licenses phản ánh đúng quyền phân phối.
- [ ] Có developers với thông tin duy trì phù hợp.
- [ ] Có scm với connection và URL phù hợp; không chứa credential.
- [ ] Dependencies được khai báo chính xác và có thể phân giải từ nguồn mà consumer được phép truy cập.
- [ ] Không phụ thuộc vào repositories hoặc pluginRepositories riêng trong POM phát hành nếu có thể phân phối dependency qua Central.
- [ ] Packaging khác pom có source JAR và Javadoc JAR tương ứng.
- [ ] File được triển khai có .md5 và .sha1; SHA-256/SHA-512 được bổ sung nếu phù hợp.
- [ ] File được triển khai có chữ ký GPG/PGP .asc; checksum và .asc không ký/checksum lẫn nhau.
- [ ] POM, JAR và các file phụ được kiểm tra từ bundle thực tế.
- [ ] Kết quả validation của Central Publisher Portal đã được xem xét trước khi publish.

## Tài liệu tham khảo chính thức

- [Sonatype Central — Requirements](https://central.sonatype.org/publish/requirements/): nguồn chuẩn cho metadata POM, sources/Javadoc, checksum và chữ ký.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): chức năng và giới hạn của central-publishing-maven-plugin.
- [Sonatype Central — Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): cấu trúc repository layout và các file trong bundle.
- [Sonatype Central — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/): rà soát artifact phát hành dư thừa, classifier và kích thước bundle.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): cấu trúc POM và ý nghĩa các phần tử.
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): mô hình dự án Maven.
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): dependency, scope và dependency management.
- [SPDX — License List](https://spdx.org/licenses/): danh sách định danh license.

