# Giữ nguồn thông tin xuất bản nhất quán giữa Maven, Gradle và tài liệu phát hành

## 1. Vì sao metadata của một thư viện phải thống nhất?

Một thư viện JVM thường xuất hiện trong nhiều nơi: POM Maven, cấu hình xuất bản Gradle, trang Maven Central, README, release notes, Git tag và tài liệu API. Những nơi này phục vụ các mục đích khác nhau nhưng cùng mô tả **một sản phẩm và một bản phát hành**.

Giả sử nhóm phát hành thư viện:

~~~text
GAV:       com.example:telemetry-core:1.5.0
Tên:       Telemetry Core
Mô tả:     API thu thập và chuẩn hóa telemetry cho ứng dụng JVM
URL:       https://github.com/example/telemetry-core
License:   Apache License 2.0
SCM tag:   v1.5.0
~~~

Nếu POM ghi version `1.5.0` nhưng release notes lại ghi `1.4.0`, hoặc POM ghi giấy phép Apache-2.0 trong khi repository công bố MIT, người tiêu thụ sẽ không biết nguồn nào đáng tin. Tương tự, URL SCM trỏ nhầm repository hoặc developer identity đã lỗi thời làm giảm khả năng truy vết và liên hệ.

**Nguồn thông tin xuất bản cần có một nơi quản lý chính, được dùng để tạo POM, metadata Gradle và tài liệu phát hành.** Mỗi nơi tiêu thụ dữ liệu có thể trình bày khác nhau, nhưng giá trị của các trường nhận diện sản phẩm và release phải khớp nhau.

Bài học thuộc chương **POM xuất bản** của module DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL. Mục tiêu là giúp người phát hành giữ thông tin GAV, mô tả, giấy phép, tác giả, SCM, dependency và release notes đồng bộ khi dùng Maven, Gradle và CI/CD.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định các trường metadata cần thống nhất trong POM, Gradle publication và tài liệu phát hành.
2. Chọn một nguồn dữ liệu chuẩn cho thông tin dự án, version và release.
3. Cấu hình Maven POM và Gradle Maven Publication để sinh metadata tương đương.
4. Phân biệt metadata mô tả sản phẩm với thông tin vận hành, credentials và đích deploy.
5. Thiết kế bước CI kiểm tra POM được sinh ra trước khi ký và publish lên Maven Central.

## 2. Những thông tin nào phải được giữ nhất quán?

| Nhóm | Trường thường gặp | Nơi người dùng nhìn thấy hoặc sử dụng |
| --- | --- | --- |
| Định danh artifact | `groupId`, `artifactId`, `version`, packaging, classifier | Đường dẫn repository, dependency declaration, tên artifact |
| Nhận diện sản phẩm | `name`, `description`, `url` | POM, trang thông tin artifact, README |
| Quyền sử dụng | License name, URL, file LICENSE/NOTICE | POM, repository mã nguồn, trang dự án |
| Người duy trì | Developer ID, name, organization, roles, URL | POM, trang dự án, kênh liên hệ |
| Nguồn mã và theo dõi | SCM URL, connection, tag, issue tracker | POM, Git repository, release/tag |
| Quan hệ dependency | GAV và scope/variant | POM, Gradle Module Metadata, dependency graph |
| Thông tin release | Version, ngày, thay đổi, breaking changes, checksum | Release notes, Git tag, CI run, trang phát hành |

Không phải mọi trường có cùng quy tắc thay đổi. Ví dụ, `name` và `description` thường ổn định qua nhiều phiên bản; `version` và SCM tag thay đổi theo từng release; developer list hoặc URL issue tracker có thể được cập nhật khi tổ chức thay đổi.

### Phân biệt định danh và thông tin mô tả

- **GAV** là định danh máy đọc được. Sai một thành phần có thể làm dependency resolve sang artifact khác hoặc tạo một đường dẫn release khác.
- **Name/description/URL** giúp người dùng hiểu artifact là gì và tìm đúng dự án.
- **License/developer/SCM** giúp người dùng đánh giá quyền sử dụng, trách nhiệm duy trì và nguồn gốc mã.
- **Release notes/tag** giải thích nội dung của một version cụ thể, cần khớp với artifact đã build và publish.

Ví dụ, đổi description không tạo một tọa độ GAV mới. Nhưng đổi version từ `1.5.0` sang `1.5.1` tạo release mới và cần cập nhật tag, changelog, artifact cùng thông tin kiểm chứng.

## 3. Chọn một nguồn dữ liệu chuẩn

Một dự án nên chỉ rõ **nguồn dữ liệu chính thức** cho từng nhóm thông tin, thay vì duy trì các giá trị tương tự bằng tay ở nhiều tệp.

| Loại dự án | Nơi thường phù hợp làm nguồn chuẩn | Dữ liệu được sinh hoặc đối chiếu |
| --- | --- | --- |
| Dự án Maven | POM cha hoặc POM của module phát hành | POM hiệu lực, artifact, tài liệu release |
| Dự án Gradle | Cấu hình build/version catalog hoặc convention plugin của dự án | MavenPublication POM, Gradle Module Metadata, tài liệu release |
| Multi-module | Cấu hình chung ở root và metadata riêng cho từng publication | GAV từng module, dependency graph, POM của từng artifact |
| Cùng một thư viện có hai quy trình build | Một file metadata có version control hoặc một pipeline build có quyền phát hành duy nhất | Maven POM và Gradle POM được sinh từ cùng dữ liệu |

Nếu một thư viện chỉ dùng Maven để build và publish, không cần tạo thêm bản metadata Gradle chỉ để có hai nơi chỉnh sửa. Nếu thư viện có cả Maven và Gradle publication độc lập, cần xác định rõ **ai sở hữu version và metadata**, cách chia sẻ dữ liệu, và pipeline nào được quyền tạo release.

Một quy tắc dễ vận hành là:

1. Giá trị định danh và metadata dự án được lưu trong repository mã nguồn.
2. Version release được chốt tại một điểm có thể truy vết, thường là release commit/Git tag hoặc thuộc tính version của pipeline.
3. POM/metadata được sinh từ nguồn chuẩn.
4. Release notes tham chiếu đúng tag, version và CI run đã tạo artifact.
5. CI kiểm tra sự nhất quán trước khi ký và publish.

Không nên dùng **tên file JAR** làm nguồn chuẩn cho version hay metadata. Tên file là kết quả của GAV và classifier, không phải nơi duy nhất mô tả release.

## 4. Cấu trúc metadata trong Maven POM

Một POM xuất bản thư viện thường chứa thông tin dự án, giấy phép, developer và SCM. Ví dụ:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>telemetry-core</artifactId>
    <version>1.5.0</version>
    <packaging>jar</packaging>

    <name>Telemetry Core</name>
    <description>API thu thập và chuẩn hóa telemetry cho ứng dụng JVM.</description>
    <url>https://github.com/example/telemetry-core</url>
    <inceptionYear>2023</inceptionYear>

    <organization>
        <name>Example Engineering</name>
        <url>https://example.com</url>
    </organization>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0</url>
            <distribution>repo</distribution>
        </license>
    </licenses>

    <developers>
        <developer>
            <id>telemetry-team</id>
            <name>Telemetry Team</name>
            <organization>Example Engineering</organization>
            <organizationUrl>https://example.com</organizationUrl>
            <roles>
                <role>developer</role>
                <role>maintainer</role>
            </roles>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://github.com/example/telemetry-core.git</connection>
        <developerConnection>scm:git:ssh://git@github.com/example/telemetry-core.git</developerConnection>
        <url>https://github.com/example/telemetry-core</url>
        <tag>v1.5.0</tag>
    </scm>

    <issueManagement>
        <system>GitHub Issues</system>
        <url>https://github.com/example/telemetry-core/issues</url>
    </issueManagement>
</project>
~~~

Toàn bộ tên tổ chức, domain, tài khoản và GAV trong ví dụ đều là **dữ liệu minh họa**. Khi dùng thật, phải thay bằng thông tin mà dự án có quyền công bố và kiểm tra lại giấy phép từ repository mã nguồn.

### Ý nghĩa các nhóm trường

- `name`: tên dễ đọc của sản phẩm, không thay thế `artifactId`.
- `description`: mô tả ngắn, chính xác phạm vi thư viện.
- `url`: trang chủ hoặc trang dự án mà người dùng có thể truy cập.
- `licenses`: khai báo giấy phép thực tế của mã được phát hành; không chọn license chỉ vì đó là giá trị thường thấy.
- `developers`: danh tính hoặc nhóm duy trì và vai trò có liên quan. Chỉ công bố dữ liệu liên hệ phù hợp.
- `scm`: thông tin hệ thống quản lý mã nguồn; tag cần khớp với source được dùng cho release.
- `issueManagement`: nơi người dùng báo lỗi hoặc theo dõi vấn đề.
- `organization` và `inceptionYear`: thông tin bổ sung nếu phù hợp.

**Metadata phải phản ánh thực tế của dự án.** Không khai báo một tổ chức, tác giả, license hoặc URL không có căn cứ chỉ để làm POM trông đầy đủ.

## 5. Giữ POM Maven nhất quán trong multi-module

Với dự án Maven nhiều module, các trường dùng chung có thể đặt ở parent POM; mỗi module chỉ khai báo phần định danh và thông tin riêng cần thiết.

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>telemetry-parent</artifactId>
    <version>1.5.0</version>
    <packaging>pom</packaging>

    <name>Telemetry Libraries</name>
    <description>Shared metadata and build configuration for telemetry libraries.</description>
    <url>https://github.com/example/telemetry</url>
    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0</url>
        </license>
    </licenses>
    <scm>
        <connection>scm:git:https://github.com/example/telemetry.git</connection>
        <url>https://github.com/example/telemetry</url>
        <tag>v1.5.0</tag>
    </scm>

    <modules>
        <module>telemetry-core</module>
        <module>telemetry-exporter</module>
    </modules>
</project>
~~~

Đây là ví dụ giản lược. Mỗi module có thể có artifactId và dependency riêng; module phát hành cần kiểm tra **POM được triển khai cuối cùng** để chắc rằng các trường được kế thừa đúng và tọa độ module không bị nhầm với parent POM.

Ví dụ module:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example</groupId>
        <artifactId>telemetry-parent</artifactId>
        <version>1.5.0</version>
    </parent>
    <artifactId>telemetry-core</artifactId>
    <name>Telemetry Core</name>
</project>
~~~

Khi publish, parent POM cũng có thể là một artifact mà consumer cần resolve. Cần bảo đảm parent được phát hành hoặc được xử lý theo đúng cấu trúc publication, không để POM con tham chiếu đến parent chỉ tồn tại trong local repository của máy build.

### Xem POM hiệu lực và POM được publish

~~~bash
# Xem mô hình POM sau khi kế thừa
mvn help:effective-pom

# Xem giá trị một thuộc tính project
mvn help:evaluate -Dexpression=project.version -q -DforceStdout

# Tạo artifact trong thư mục target để kiểm tra
mvn -pl telemetry-core -am package
~~~

`effective-pom` giúp phát hiện trường kế thừa hoặc ghi đè ngoài dự kiến. Tuy nhiên, POM hiệu lực của dự án và POM được triển khai có thể khác nhau do cấu hình plugin, profile hoặc quá trình flatten. Vì thế, khi có bước biến đổi POM phục vụ phát hành, phải kiểm tra **tệp POM cuối cùng được đưa vào publication**.

## 6. Tạo Maven POM từ Gradle Maven Publish

Một dự án Gradle có thể tạo publication tương thích Maven bằng plugin `maven-publish`. Metadata được khai báo trong khối `pom`:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example"
version = "1.5.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            pom {
                name.set("Telemetry Core")
                description.set("API thu thập và chuẩn hóa telemetry cho ứng dụng JVM.")
                url.set("https://github.com/example/telemetry-core")
                licenses {
                    license {
                        name.set("Apache License, Version 2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0")
                        distribution.set("repo")
                    }
                }
                developers {
                    developer {
                        id.set("telemetry-team")
                        name.set("Telemetry Team")
                        organization.set("Example Engineering")
                        organizationUrl.set("https://example.com")
                    }
                }
                scm {
                    connection.set("scm:git:https://github.com/example/telemetry-core.git")
                    developerConnection.set("scm:git:ssh://git@github.com/example/telemetry-core.git")
                    url.set("https://github.com/example/telemetry-core")
                    tag.set("v1.5.0")
                }
            }
        }
    }
}
~~~

Đây là ví dụ Kotlin DSL cho publication tên `mavenJava`. Cấu hình repository đích để publish được đặt riêng trong `publishing.repositories`; không đưa token xác thực vào khối POM. Khi publish thật, cần tích hợp Central Publisher Portal và bước ký artifact theo yêu cầu.

### Trường nào đến từ project, trường nào cần khai báo?

| Thông tin | Nguồn Gradle thường gặp | Ghi chú |
| --- | --- | --- |
| `groupId` | `project.group` hoặc publication | Cần kiểm tra đúng namespace được phép phát hành |
| `artifactId` | `MavenPublication.artifactId` hoặc mặc định từ project name | Có thể bị ghi đè; phải xác minh tọa độ cuối |
| `version` | `project.version` hoặc publication | Cần khớp tag và release notes |
| Dependencies/variants | `components["java"]` | Gradle tạo metadata theo component |
| `name`, `description`, `url` | `pom` | Khai báo tường minh để POM có thông tin dễ đọc |
| License, developers, SCM | `pom.licenses`, `pom.developers`, `pom.scm` | Đối chiếu repository và thông tin pháp lý thực tế |

Không nên giả định rằng mọi thông tin có trong `build.gradle.kts` đều tự xuất hiện trong POM. Chỉ các trường được plugin xuất bản hỗ trợ hoặc được khai báo rõ mới có thể được ghi vào metadata Maven.

## 7. Maven POM và Gradle Module Metadata: thống nhất nhưng không đánh đồng

Gradle có thể phát hành hai dạng metadata:

- **Maven POM**: định dạng phổ biến để Maven và các công cụ tương thích tiêu thụ dependency.
- **Gradle Module Metadata** (thường là tệp `.module`): mô tả variants, attributes và dependency theo mô hình Gradle chi tiết hơn.

Khi publication Gradle tạo POM, POM có thể chứa chỉ dẫn để Gradle ưu tiên đọc metadata `.module` nếu tệp đó được xuất bản và truy cập được. Consumer Maven vẫn dùng POM. Do hai định dạng biểu đạt mô hình dependency khác nhau, **không phải mọi thông tin variant của Gradle đều có thể được biểu diễn đầy đủ trong POM Maven**.

Điều này đặc biệt quan trọng với:

- `api` và `implementation`: Gradle phân biệt khả năng lộ dependency lên compile classpath; POM Maven biểu diễn bằng các scope như `compile` hoặc `runtime` theo quy tắc mapping.
- Platform/BOM: Gradle có variants và attributes cho platform; POM có thể dùng `dependencyManagement`/import scope.
- Classifier và artifact phụ: POM có thể biểu diễn artifact classifier, nhưng cần kiểm tra publication thực tế.
- Optional dependency và feature variant: ánh xạ giữa Gradle và Maven có thể không hoàn toàn tương đương.

Nếu cùng một thư viện phục vụ cả Maven và Gradle, phải thử **cả hai loại consumer**. Build thành công ở Gradle producer không đảm bảo Maven consumer nhận đúng dependency graph; ngược lại, POM hợp lệ không chứng minh mọi variant Gradle đều đúng.

### Kiểm tra POM Gradle đã sinh

Với publication tên `mavenJava`, có thể chạy:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
~~~

Tệp POM sinh ra thường ở:

~~~text
build/publications/mavenJava/pom-default.xml
~~~

Tên task và đường dẫn phụ thuộc tên publication. Hãy mở đúng tệp được sinh, đối chiếu GAV, name, description, URL, licenses, developers, SCM và dependency. Nếu dự án có nhiều publication, phải kiểm tra từng POM riêng.

## 8. Giữ version, SCM tag và release notes cùng chỉ một release

Version là điểm liên kết giữa build và tài liệu phát hành. Ví dụ:

| Thành phần | Giá trị cần đồng nhất |
| --- | --- |
| Maven POM hoặc Gradle project | `1.5.0` |
| GAV công bố | `com.example:telemetry-core:1.5.0` |
| Git tag | `v1.5.0` |
| Release notes heading | `Telemetry Core 1.5.0` |
| Tên artifact | `telemetry-core-1.5.0.jar` |
| CI release record | Tag/commit đã build và trạng thái publish của version `1.5.0` |

Git tag có thể có tiền tố `v` trong khi trường POM version không có. Đó không phải mâu thuẫn nếu chính sách dự án quy định rõ quy tắc chuyển đổi. Điều quan trọng là tag trỏ đúng commit tạo ra artifact mang GAV đó.

### Ví dụ release notes

~~~markdown
# Telemetry Core 1.5.0

Release date: 2026-11-30

## Added
- Bổ sung bộ chuyển đổi nhãn telemetry.

## Fixed
- Sửa lỗi chuẩn hóa timestamp trong trường hợp thiếu timezone.

## Compatibility
- Không thay đổi API công khai đã cam kết.

## Artifacts
- com.example:telemetry-core:1.5.0

## Source
- Git tag: v1.5.0
~~~

Nội dung trên chỉ minh họa cách tổ chức. Ngày phát hành và thay đổi phải lấy từ release thực tế; không ghi một ngày hoặc một cam kết tương thích chỉ vì mẫu tài liệu có sẵn.

Nếu release có breaking change, release notes phải nói rõ, version phải tuân theo chính sách versioning đã công bố, và thông tin đó cần khớp với changelog cùng API thực tế.

## 9. Tránh nhiều nguồn metadata bị lệch nhau

| Sai lệch | Hậu quả | Cách ngăn chặn |
| --- | --- | --- |
| Version trong POM khác Gradle publication | Maven và Gradle tải hai version khác nhau hoặc release không khớp | Chốt version ở một nơi, CI đối chiếu GAV |
| Description khác README | Người dùng hiểu sai phạm vi thư viện | Dùng mô tả chuẩn ngắn và đồng bộ khi cập nhật |
| License POM khác file LICENSE | Thông tin pháp lý mâu thuẫn | Xác minh license từ mã nguồn và kiểm tra POM với file license |
| SCM URL sai hoặc tag không tồn tại | Khó truy lại source của artifact | Kiểm tra URL, commit và tag trước publish |
| Developer list lỗi thời | Liên hệ hoặc attribution không chính xác | Dùng danh tính nhóm được xác nhận và rà soát định kỳ |
| Gradle POM thiếu SCM/license dù README có | Consumer chỉ đọc POM không thấy metadata | Kiểm tra POM sinh ra, không suy ra từ README |
| Release notes nêu GAV khác artifact | Không thể đối chiếu nội dung và version | Sinh release notes từ version/tag đã chốt hoặc kiểm tra tự động |
| Publish sai classifier | Consumer nhận nhầm JAR thực thi hoặc artifact phụ | Kiểm tra publication artifact list và tên file |

### Những dữ liệu không nên đưa vào POM công khai

Không đưa các thông tin sau vào metadata được publish:

- Password, access token, private key, signing passphrase hoặc credential của repository.
- URL nội bộ chỉ dùng cho môi trường phát triển, nếu người dùng công khai không được phép truy cập.
- Đường dẫn máy cá nhân, username hệ điều hành hoặc thông tin môi trường CI không cần thiết.
- Email cá nhân hoặc thông tin liên hệ chưa được phép công bố.
- Khẳng định về license, chứng nhận, kiểm toán hay quyền sở hữu mà dự án chưa xác minh.

POM là metadata được phân phối cùng artifact; hãy xem nó như nội dung công khai và có thể được lưu cache lâu dài.

## 10. Kiểm tra tính nhất quán trong CI/CD

Pipeline phát hành nên xác minh dữ liệu **trước khi ký và publish**, vì release đã được công bố trên Maven Central là bất biến theo GAV. Một chuỗi kiểm tra có thể gồm:

~~~mermaid
flowchart TD
    A["Chọn commit và release tag"] --> B["Đọc nguồn metadata chuẩn"]
    B --> C["Build Maven hoặc Gradle"]
    C --> D["Sinh POM và metadata publication"]
    D --> E["Đối chiếu GAV, license, SCM, developers"]
    E --> F{"Metadata và tag nhất quán?"}
    F -->|Không| G["Dừng pipeline, sửa nguồn metadata"]
    G --> B
    F -->|Có| H["Kiểm tra artifact, sources/Javadoc và classifier"]
    H --> I["Ký artifact và chuẩn bị deployment"]
    I --> J["Central Publisher Portal: upload và validate"]
    J --> K["Publish"]
    K --> L["Consumer Maven/Gradle độc lập kiểm tra release"]
    L --> M["Lưu release notes, checksum và kết quả CI"]
~~~

### Các kiểm tra tối thiểu

1. **GAV:** groupId thuộc namespace đã xác minh; artifactId và version khớp release được duyệt.
2. **Version/tag:** tag tồn tại, trỏ đúng commit; version trong POM hoặc Gradle publication khớp tag theo quy ước.
3. **POM:** name, description, URL, license, developers và SCM không rỗng hoặc sai lệch.
4. **Artifact:** đúng packaging, classifier, sources/Javadoc và không nhầm executable JAR với library JAR.
5. **Dependency:** scope/variant và version được biểu diễn đúng cho Maven/Gradle consumer.
6. **Release notes:** version, thay đổi, compatibility và GAV khớp artifact.
7. **Nguồn gốc:** lưu CI run, commit, checksum và chữ ký theo quy trình.
8. **Tiêu thụ:** thử resolve và sử dụng artifact từ môi trường consumer độc lập sau publish.

### Lệnh hỗ trợ kiểm tra

~~~bash
# Maven: xem POM sau kế thừa
mvn help:effective-pom

# Maven: lấy version hiệu lực của project
mvn help:evaluate -Dexpression=project.version -q -DforceStdout

# Gradle: tạo POM của publication tên mavenJava
./gradlew generatePomFileForMavenJavaPublication

# Gradle: xem các task publication khả dụng
./gradlew tasks --all
~~~

Những lệnh này hỗ trợ quan sát cấu hình và tệp sinh ra; chúng không thay thế bước so sánh với Git tag, release notes, license thực tế hoặc namespace trên Central Publisher Portal.

## 11. Tình huống thực tế: cùng thư viện được build bằng Maven và Gradle

Giả sử nhóm duy trì `telemetry-core` và có hai pipeline:

- Pipeline A build/publish bằng Maven.
- Pipeline B build và tạo Maven publication bằng Gradle cho một consumer khác.

Nếu hai pipeline tự khai báo riêng version, URL, license, developer và SCM, chúng có thể dần lệch nhau. Cách quản lý:

1. Chốt các giá trị dự án trong một tệp metadata hoặc một cấu hình version-controlled có chủ sở hữu.
2. Chọn một pipeline phát hành chính hoặc quy định rõ pipeline nào tạo artifact chính thức.
3. Để Maven/Gradle đọc hoặc nhận cùng giá trị, không chép lại bằng tay ở nhiều nơi.
4. Sinh POM từ cả hai cách build khi cần so sánh; chuẩn hóa trường không được hỗ trợ và xác định khác biệt có chủ ý.
5. Đối chiếu dependency graph từ consumer Maven và Gradle, nhất là khi có variants, optional dependencies hoặc classifier.
6. Chỉ một release process được quyền publish một GAV; không để hai pipeline chạy đua tạo nội dung khác nhau dưới cùng version.

Nếu hai pipeline chỉ phục vụ kiểm tra tương thích, pipeline không phải nguồn phát hành có thể tạo artifact thử nghiệm trong môi trường riêng, không dùng chung tọa độ release chính thức.

### Bảng đối chiếu release minh họa

| Trường | Maven POM | Gradle publication | Release documentation |
| --- | --- | --- | --- |
| Group | `com.example` | `project.group` | GAV trong hướng dẫn cài đặt |
| Artifact | `telemetry-core` | publication artifactId | Tên thư viện |
| Version | `1.5.0` | `project.version` | Heading/tag release |
| Name | Telemetry Core | `pom.name` | Tiêu đề README/release |
| Description | Mô tả chuẩn | `pom.description` | Mô tả sản phẩm |
| License | Apache License 2.0 | `pom.licenses` | File LICENSE |
| SCM | Repository và tag | `pom.scm` | Link source/tag |
| Dependency | POM dependency/scope | Component/variants | Hướng dẫn cài đặt và thay đổi tương thích |

Mục tiêu không phải làm cho mọi tệp giống nhau từng ký tự; mục tiêu là **các giá trị mang cùng ý nghĩa phải phản ánh cùng sự thật**.

## 12. Câu hỏi tự kiểm tra

**1. Vì sao GAV trong POM và Gradle publication phải khớp nhau?**

*Đáp án:* Vì chúng đại diện cho danh tính artifact. Nếu khác group, artifact hoặc version, hai công cụ có thể công bố/tiêu thụ hai tọa độ khác nhau.

**2. README đã ghi license. Có thể bỏ trường `<licenses>` khỏi POM không?**

*Đáp án:* Không nên suy luận như vậy. POM là metadata mà công cụ và trang artifact có thể đọc; cần khai báo license thực tế ở POM và giữ nó khớp với file license.

**3. Trường `scm.tag` có ý nghĩa gì?**

*Đáp án:* Cho biết tag SCM gắn với source của phiên bản được phát hành; cần tồn tại và trỏ đúng commit tạo artifact.

**4. Gradle có tự đưa mọi thuộc tính của project vào POM Maven không?**

*Đáp án:* Không. Chỉ những trường được plugin xuất bản hỗ trợ hoặc được cấu hình trong publication mới xuất hiện. Cần kiểm tra POM đã sinh.

**5. POM và Gradle Module Metadata có luôn chứa cùng mô hình dependency?**

*Đáp án:* Không. Gradle Module Metadata có thể mô tả variants và attributes chi tiết hơn; POM là mô hình Maven, có các giới hạn ánh xạ.

**6. Có nên đưa token Central Publisher Portal vào POM để CI tự publish?**

*Đáp án:* Không. Credential phải được cung cấp qua secret store/settings thích hợp, không nằm trong metadata công khai.

**7. Vì sao cần kiểm tra consumer Maven và Gradle sau khi publish?**

*Đáp án:* Vì POM, Gradle Module Metadata, dependency scope/variant và classifier có thể được diễn giải khác nhau; thử nghiệm hai consumer xác nhận artifact có thể sử dụng trong cả hai hệ sinh thái.

## 13. Tài liệu tham khảo chính thức

- Apache Maven — POM Reference: https://maven.apache.org/pom.html
- Apache Maven — Introduction to the POM: https://maven.apache.org/guides/introduction/introduction-to-the-pom.html
- Gradle User Manual — Maven Publish Plugin: https://docs.gradle.org/current/userguide/publishing_maven.html
- Gradle User Manual — Publishing Customization: https://docs.gradle.org/current/userguide/publishing_customization.html
- Gradle User Manual — Gradle Module Metadata: https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html
- Gradle User Manual — Java Library Plugin: https://docs.gradle.org/current/userguide/java_library_plugin.html
- Sonatype Central — Publishing Requirements: https://central.sonatype.org/publish/requirements/
- Sonatype Central — Central Publisher Portal Guide: https://central.sonatype.org/publish/publish-portal-guide/

**Điều cần ghi nhớ:** POM, Gradle publication và tài liệu phát hành là những cách trình bày khác nhau của cùng một sản phẩm. Hãy chọn nguồn metadata có chủ sở hữu rõ ràng, sinh POM từ nguồn đó, kiểm tra GAV/license/SCM/dependency và release notes trong CI, rồi mới ký và publish. Sau khi phát hành, kiểm tra lại bằng consumer Maven và Gradle độc lập để xác nhận người dùng nhận được đúng artifact.
