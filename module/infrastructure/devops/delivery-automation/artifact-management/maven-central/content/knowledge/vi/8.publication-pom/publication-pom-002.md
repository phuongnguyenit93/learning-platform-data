# Cung cấp tên, mô tả và URL dự án trong POM xuất bản

## 1. Vì sao POM cần giới thiệu rõ dự án?

Một thư viện JVM được phát hành lên Maven Central không chỉ được tiêu thụ bằng tệp JAR. Người sử dụng còn đọc POM để hiểu module đó là gì, dùng vào mục đích nào, thuộc dự án nào và tìm tài liệu ở đâu. Khi một nhóm tìm thấy artifact qua GAV, các trường tên, mô tả và URL giúp họ xác nhận rằng mình đang xem đúng thành phần trước khi thêm dependency.

Hãy hình dung hai artifact có tọa độ khác nhau nhưng đều có tên hiển thị là `core`. Nếu POM không có mô tả và URL dự án, người đọc khó phân biệt chức năng, phạm vi và nguồn duy trì của từng thư viện. Ngược lại, một POM có metadata rõ ràng giúp IDE, trang tra cứu artifact, công cụ quản lý dependency và người đánh giá hiểu ngữ cảnh của bản phát hành.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, POM là một phần của gói phân phối thư viện JVM. Bài học này tập trung vào ba trường:

- `name`: tên dễ đọc của dự án hoặc module.
- `description`: mô tả ngắn về chức năng và phạm vi của thành phần.
- `url`: địa chỉ trang chủ hoặc trang giới thiệu chính thức của dự án.

Ba trường này bổ sung cho GAV, không thay thế GAV. `groupId`, `artifactId` và `version` vẫn là tọa độ để công cụ xác định artifact; `name`, `description` và `url` giúp con người nhận biết và tìm hiểu artifact ấy.

Sau bài học, bạn có thể điền đúng ba trường trong POM, chọn URL dự án ổn định, phân biệt trang dự án với URL SCM và URL repository, kiểm tra metadata được tạo ra khi build, rồi xác minh POM thực tế đã được công bố.

## 2. POM là metadata đi cùng artifact

**POM** (*Project Object Model*) là tài liệu XML mô tả dự án Maven. Trong một bản phát hành thư viện, POM thường được phân phối cùng JAR ở cùng tọa độ GAV. Với một artifact giả định:

```text
groupId:    com.example.platform
artifactId: report-core
version:    1.2.0
packaging:  jar
```

đường dẫn Maven repository thông thường chứa:

```text
com/example/platform/report-core/1.2.0/
├── report-core-1.2.0.jar
├── report-core-1.2.0.pom
├── report-core-1.2.0-sources.jar
└── report-core-1.2.0-javadoc.jar
```

Các tên miền và tọa độ `com.example.platform:report-core:1.2.0` trong bài là ví dụ giả định, không khẳng định artifact đã tồn tại trên Maven Central.

Khi Maven hoặc Gradle phân giải dependency, POM cung cấp metadata như dependency, scope, license, developer và thông tin dự án. Khi một người mở POM, họ có thể biết thêm tên và mô tả module, trang chủ, repository mã nguồn hoặc nơi báo lỗi nếu publisher đã khai báo các trường này.

```mermaid
flowchart LR
    A["Source + cấu hình build"] --> B["Maven tạo artifact và POM"]
    B --> C["Kiểm tra metadata POM"]
    C --> D["Ký và đóng gói bản phát hành"]
    D --> E["Central Portal"]
    E --> F["Maven Central: JAR + POM"]
    F --> G["Consumer đọc GAV và metadata"]
    G --> H["Chọn, tích hợp và kiểm chứng dependency"]
```

POM là dữ liệu máy có thể phân tích, nhưng nhiều trường cũng hướng tới con người. Nếu trường `name` là một mã nội bộ khó hiểu, `description` chỉ ghi “library” và `url` trỏ tới trang không liên quan, artifact vẫn có thể có GAV hợp lệ nhưng rất khó đánh giá và sử dụng.

## 3. Ba trường name, description và url

Một đoạn POM tối thiểu để minh họa ba trường:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.platform</groupId>
    <artifactId>report-core</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <name>Report Core</name>
    <description>Core APIs for building and validating business reports on the JVM.</description>
    <url>https://example.com/platform/report-core</url>
</project>
```

Tên miền `example.com` được dành cho mục đích minh họa. Khi phát hành thật, thay bằng URL thuộc quyền kiểm soát của dự án và nội dung phản ánh đúng thư viện.

### 3.1. name: tên dễ đọc của dự án hoặc module

`<name>` là nhãn con người đọc được. Nó thường xuất hiện trong báo cáo Maven, giao diện tra cứu, tài liệu hoặc metadata của công cụ sử dụng POM. Trường này nên giúp người đọc nhận ra sản phẩm ngay cả khi `artifactId` có dạng viết tắt.

Ví dụ:

| `artifactId` | `name` phù hợp | Lý do |
| --- | --- | --- |
| `report-core` | `Report Core` | Tên dễ đọc, tương ứng module nền tảng báo cáo |
| `http-signing-client` | `HTTP Signing Client` | Nêu rõ chức năng và loại thành phần |
| `acme-bom` | `Acme Platform Bill of Materials` | Cho biết đây là BOM quản lý phiên bản |
| `acme-parent` | `Acme Build Parent` | Cho biết vai trò POM cha |

Không nên đặt tên quá chung như `Library`, `Common` hoặc `Module` nếu dự án có thể dùng tên mô tả hơn. Tránh thêm phiên bản vào `name` nếu nó khiến tên phải thay đổi ở mọi release; version đã có trường riêng trong GAV.

`name` không phải khóa định danh và không thay thế `artifactId`. Hai artifact có thể có cùng tên hiển thị, vì vậy consumer vẫn phải kiểm tra chính xác GAV trước khi thêm dependency.

### 3.2. description: mô tả ngắn, cụ thể và đúng phạm vi

`<description>` giải thích thành phần làm gì, dành cho ai hoặc giải quyết phần việc nào. Một mô tả tốt thường trả lời:

1. Thư viện cung cấp khả năng chính nào?
2. Nó phục vụ loại ứng dụng hoặc tầng kiến trúc nào?
3. Phạm vi của module dừng ở đâu, nếu tên có thể gây hiểu nhầm?

Ví dụ tốt:

```xml
<description>
    Core APIs and validation utilities for generating business reports on the JVM.
</description>
```

Ví dụ yếu:

```xml
<description>
    A useful library for developers.
</description>
```

Ví dụ thứ hai không cho biết thư viện giải quyết bài toán gì. Các mô tả kiểu “best”, “fastest”, “enterprise-ready” cũng không có nhiều giá trị nếu không có tiêu chí hoặc bằng chứng đi kèm.

Mô tả nên:

- Viết thành câu ngắn, dùng thuật ngữ nhất quán với README và tài liệu API.
- Nêu đúng chức năng đã được phát hành, tránh hứa hẹn tính năng chưa có.
- Phân biệt module lõi, adapter, integration, plugin, BOM và parent POM.
- Không đưa mật khẩu, token, hostname nội bộ, đường dẫn máy cá nhân hoặc dữ liệu vận hành riêng vào POM công khai.
- Không nhồi từ khóa để tăng khả năng tìm kiếm; metadata phải giúp người dùng nhận diện chính xác.

`description` là văn bản metadata, không phải README đầy đủ. Tài liệu hướng dẫn, ví dụ và changelog nên nằm ở trang dự án hoặc tài liệu chuyên biệt, sau đó được liên kết từ URL thích hợp.

### 3.3. url: địa chỉ trang dự án

`<url>` thường trỏ tới trang chủ hoặc trang giới thiệu chính thức của project. Đó là nơi người sử dụng có thể tìm thông tin tổng quan, tài liệu, hướng dẫn cài đặt và các liên kết tới source repository.

Ví dụ:

```xml
<url>https://example.com/platform/report-core</url>
```

Một URL phù hợp nên:

- Có thể truy cập công khai mà không cần tài khoản nội bộ.
- Dùng HTTPS và thuộc miền do tổ chức/dự án kiểm soát.
- Trỏ tới trang giới thiệu đúng artifact hoặc đúng bộ sản phẩm chứa artifact.
- Có thông tin đủ để người dùng nhận biết mục tiêu, phiên bản hỗ trợ và đường dẫn tài liệu.
- Ổn định qua nhiều phiên bản; nếu dự án chuyển địa chỉ, nên có chuyển hướng hoặc thông báo chính thức.

Không nên đặt `url` là đường dẫn thư mục local, trang CI run tạm thời, link tải JAR của một release, URL của repository manager nội bộ hoặc trang không liên quan chỉ để trường không bị trống. Những URL này không giúp consumer hiểu dự án và có thể lộ thông tin không nên công khai.

## 4. Phân biệt project URL, SCM URL và các URL khác

Một POM có thể chứa nhiều URL. Chúng phục vụ những mục đích khác nhau và không nên sao chép cùng một địa chỉ vào tất cả trường nếu vai trò thực tế khác nhau.

| Trường | Vai trò | Ví dụ minh họa |
| --- | --- | --- |
| `<url>` | Trang chủ/giới thiệu dự án | `https://example.com/platform/report-core` |
| `<scm><url>` | Trang xem repository mã nguồn | `https://github.com/example/report-core` |
| `<scm><connection>` | Địa chỉ kết nối SCM thường dùng để đọc/clone | `scm:git:https://github.com/example/report-core.git` |
| `<scm><developerConnection>` | Kết nối dành cho developer, có thể dùng SSH | `scm:git:ssh://git@github.com/example/report-core.git` |
| `<issueManagement><url>` | Nơi theo dõi lỗi hoặc yêu cầu tính năng | `https://github.com/example/report-core/issues` |
| `<ciManagement><url>` | Trang thông tin hệ thống CI của dự án | `https://github.com/example/report-core/actions` |
| `<distributionManagement>` | Đích phân phối artifact khi publish theo cấu hình Maven | Endpoint repository do tổ chức hoặc dịch vụ phát hành cung cấp |

Các URL trên đều là ví dụ. Một số dự án có thể dùng GitLab, Codeberg, hệ thống issue riêng hoặc nền tảng CI khác.

**Project URL không chứng minh source code của artifact nằm tại SCM URL.** Nó là liên kết do publisher khai báo. Để đánh giá nguồn gốc, consumer cần đối chiếu repository, tag/commit, release notes và bằng chứng build khi có.

### POM đầy đủ hơn với metadata dự án

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.platform</groupId>
    <artifactId>report-core</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <name>Report Core</name>
    <description>Core APIs and validation utilities for generating business reports on the JVM.</description>
    <url>https://example.com/platform/report-core</url>

    <organization>
        <name>Example Platform Team</name>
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
            <id>example-maintainers</id>
            <name>Example Platform Maintainers</name>
            <url>https://example.com/platform/team</url>
            <roles>
                <role>maintainer</role>
            </roles>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://github.com/example/report-core.git</connection>
        <developerConnection>scm:git:ssh://git@github.com/example/report-core.git</developerConnection>
        <url>https://github.com/example/report-core</url>
        <tag>report-core-1.2.0</tag>
    </scm>
</project>
```

POM trên minh họa cách đặt ba trường chính trong bối cảnh metadata liên quan. Tên miền, tổ chức, license, maintainer và repository đều giả định; khi phát hành, publisher phải thay bằng dữ liệu có thật và có quyền sử dụng. Không chọn Apache License 2.0 chỉ vì đây là ví dụ phổ biến: license trong POM phải khớp với quyền phân phối của mã nguồn và tài nguyên thực tế.

## 5. Chọn URL nào khi dự án có nhiều module?

Một sản phẩm có thể gồm nhiều artifact:

```text
report-platform/
├── report-api
├── report-core
├── report-jdbc
└── report-bom
```

Nếu các module cùng thuộc một dự án, `<url>` có thể trỏ tới trang dự án chung. Tuy nhiên, `name` và `description` nên mô tả đúng vai trò của từng artifact:

| Artifact | `name` | `description` gợi ý |
| --- | --- | --- |
| `report-api` | `Report API` | Public API contracts for the report platform. |
| `report-core` | `Report Core` | Core report generation and validation utilities for the JVM. |
| `report-jdbc` | `Report JDBC Integration` | JDBC integration for loading report data from relational databases. |
| `report-bom` | `Report Platform BOM` | Dependency version alignment for Report Platform modules. |

Các mô tả là ví dụ minh họa bằng tiếng Anh; dự án có thể chọn ngôn ngữ khác miễn nhất quán và dễ hiểu với đối tượng sử dụng. Không nên sao chép nguyên một mô tả chung vào mọi module nếu chức năng của chúng khác nhau.

### Parent POM, aggregator POM và BOM

- **Parent POM** chủ yếu cung cấp cấu hình được kế thừa như properties, plugin management và dependency management. Nếu được phát hành công khai, tên/mô tả nên nói rõ đây là POM nền tảng dùng làm parent.
- **Aggregator POM** liệt kê các module để Maven reactor build cùng nhau. Nếu aggregator cũng là parent, nó có thể đảm nhận cả hai vai trò; hai khái niệm vẫn khác nhau.
- **BOM** công bố một tập hợp quy tắc quản lý phiên bản. POM của BOM nên nói rõ các artifact hoặc bộ thư viện được đồng bộ phiên bản, không mô tả như thể BOM là JAR thực thi.

Ví dụ metadata cho BOM:

```xml
<packaging>pom</packaging>
<name>Report Platform BOM</name>
<description>Dependency version alignment for the Report Platform modules.</description>
<url>https://example.com/platform/report-platform</url>
```

Với `packaging=pom`, artifact không cần có JAR bytecode như thư viện thông thường. Tuy vậy, POM vẫn là artifact được phát hành và người dùng vẫn cần biết nó quản lý bộ version nào.

## 6. Nội dung metadata phải khớp với phiên bản thực tế

POM của release là một phần của hợp đồng sử dụng giữa publisher và consumer. Metadata sai có thể gây nhầm lẫn dù JAR vẫn tải được.

Ví dụ:

- Tên ghi `Database Migration Tool`, nhưng artifact chỉ cung cấp API truy cập JDBC và không chạy migration.
- Mô tả tuyên bố hỗ trợ Java 8, nhưng bytecode của release yêu cầu Java 17.
- URL trỏ tới repository của một dự án khác sau khi copy POM.
- URL chỉ tới nhánh `main`, trong khi người dùng cần xem mã nguồn của phiên bản release cụ thể.
- Mô tả của module con được sao chép từ parent, khiến người dùng tưởng hai artifact có chức năng giống nhau.

Các trường này không thay đổi trực tiếp GAV, nhưng ảnh hưởng tới khả năng nhận diện, khám phá và đánh giá artifact. Nếu consumer chọn nhầm thư viện vì metadata sai, họ có thể đưa dependency không phù hợp vào ứng dụng hoặc mất thời gian truy tìm nguồn.

### Quy tắc viết metadata

| Trường | Nên làm | Tránh |
| --- | --- | --- |
| `name` | Dùng tên sản phẩm/module nhất quán với tài liệu | Tên chung chung, nhồi version, khẩu hiệu quảng cáo |
| `description` | Mô tả đúng chức năng chính và phạm vi | Tuyên bố không có căn cứ, nội dung quá dài, sao chép từ module khác |
| `url` | Dùng HTTPS, trang chính thức ổn định, công khai | URL local, trang build tạm, link chứa token, URL nội bộ |

Nội dung POM cần hợp lệ XML. Ký tự đặc biệt phải được escape theo quy tắc XML. Ví dụ, dấu `&` trong text node phải viết là `&amp;`; không viết một dấu `&` trần trong URL query string hoặc mô tả. Dùng UTF-8 và kiểm tra encoding trước khi publish.

Không đưa thông tin bí mật vào các trường mô tả hoặc URL: POM trên Maven Central là metadata công khai và có thể được tải bởi bất kỳ consumer nào.

## 7. Khai báo ba trường trong Maven project

### 7.1. POM Maven thông thường

Với dự án Maven, đặt các trường trực tiếp bên dưới GAV trong `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.platform</groupId>
    <artifactId>report-core</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <name>Report Core</name>
    <description>Core APIs and validation utilities for generating business reports on the JVM.</description>
    <url>https://example.com/platform/report-core</url>
</project>
```

Nếu dự án dùng parent POM, các trường có thể được kế thừa hoặc ghi đè theo quy tắc Maven Model. Đối với metadata muốn consumer nhìn thấy ở một module cụ thể, hãy kiểm tra **effective POM** và POM cuối cùng được tạo khi deploy.

### 7.2. Dùng properties để tổ chức metadata

Maven hỗ trợ property trong nhiều vị trí của POM. Dự án có thể gom thông tin dùng chung trong `<properties>` rồi tham chiếu từ trường metadata. Cách làm này hữu ích khi nhiều module chia sẻ một URL dự án hoặc tên sản phẩm. Tuy nhiên, cần kiểm tra giá trị đã được nội suy trong mô hình POM hiệu lực và POM phát hành; không để lại biểu thức nội suy chưa được giải quyết trong metadata công khai.

Với metadata công khai, giá trị tĩnh rõ ràng thường dễ review hơn. Chỉ dùng property khi nó giúp giảm lặp hoặc hỗ trợ quy trình multi-module có kiểm soát.

### 7.3. Parent POM và module con

Nếu parent chứa:

```xml
<name>Report Platform</name>
<description>Shared build and dependency management for the Report Platform.</description>
<url>https://example.com/platform/report-platform</url>
```

module con có thể kế thừa một số metadata dự án theo Maven Model. Nếu module con là artifact công khai có chức năng và trang tài liệu riêng, hãy cân nhắc đặt lại `name`, `description` và `url` ở POM con để consumer không nhầm thông tin cấp sản phẩm với thông tin cấp module.

Không phải trường nào cũng cần lặp lại. Điều quan trọng là **POM hiệu lực và POM đã phát hành** phải thể hiện đúng thông tin người tiêu dùng cần.

## 8. Khi build bằng Gradle nhưng công bố Maven POM

Một dự án có thể dùng Gradle để build nhưng vẫn phát hành artifact theo Maven repository layout. Với plugin `maven-publish`, metadata có thể được cung cấp trong `MavenPublication`:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example.platform"
version = "1.2.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])

            pom {
                name.set("Report Core")
                description.set(
                    "Core APIs and validation utilities for generating business reports on the JVM."
                )
                url.set("https://example.com/platform/report-core")
            }
        }
    }
}
```

Đây là ví dụ phần cấu hình publication, chưa phải cấu hình đầy đủ để publish lên Maven Central. Dự án vẫn cần repository đích, thông tin license/developer/SCM, ký artifact và quy trình Central Portal phù hợp. `publishing.repositories` trong Gradle và plugin tích hợp Central Portal là các phần cấu hình riêng.

**Điểm cần nhớ:** consumer Maven đọc POM được Gradle sinh ra. Vì vậy, kiểm tra POM publication được tạo hoặc POM trong bundle phát hành để bảo đảm `name`, `description`, `url` có giá trị như mong đợi. Không chỉ kiểm tra `build.gradle.kts` rồi giả định metadata công bố đã đúng.

## 9. Kiểm tra POM trước khi phát hành

### 9.1. Kiểm tra mô hình hiệu lực

Có thể dùng Maven Help Plugin:

```bash
mvn help:effective-pom
```

Đọc phần `project` để xác nhận GAV, `name`, `description` và `url` sau khi kế thừa parent và áp dụng profile. Nếu dự án multi-module, chạy trong từng module hoặc chọn module đúng để tránh kiểm tra nhầm POM cha.

Có thể xem riêng giá trị một thuộc tính với:

```bash
mvn help:evaluate -Dexpression=project.name -q -DforceStdout
mvn help:evaluate -Dexpression=project.description -q -DforceStdout
mvn help:evaluate -Dexpression=project.url -q -DforceStdout
```

Các lệnh trên cần Help Plugin có thể được phân giải từ repository. Chúng cho biết giá trị Maven đánh giá trong project đang chạy; chưa chứng minh POM cuối cùng đã upload có cùng nội dung.

### 9.2. Kiểm tra file POM được tạo để xuất bản

Với Maven, quy trình `mvn package` hoặc `mvn deploy` có thể tạo artifact và POM trong `target` hoặc bundle staging tùy plugin. Hãy mở POM đã được tạo, kiểm tra:

- GAV đúng với version release.
- `name`, `description`, `url` không rỗng và không còn placeholder.
- URL truy cập được và thuộc dự án.
- Metadata license, developer, SCM nhất quán với tài liệu nguồn.
- Dependency được khai báo đúng scope và version.
- Không có repository URL nội bộ, thông tin bí mật hoặc giá trị chỉ tồn tại trên máy build.

### 9.3. Kiểm tra POM đã công bố từ góc nhìn consumer

Sau khi Central Portal công bố thành công, lấy POM theo đường dẫn repository của đúng GAV:

```text
https://repo.maven.apache.org/maven2/com/example/platform/report-core/1.2.0/report-core-1.2.0.pom
```

Đây là URL minh họa theo tọa độ giả định. Tải POM thực tế:

```bash
curl -fL \
  -o report-core-1.2.0.pom \
  "https://repo.maven.apache.org/maven2/com/example/platform/report-core/1.2.0/report-core-1.2.0.pom"
```

Mở tệp vừa tải và đối chiếu ba trường với nội dung mong đợi. Nếu POM đã công bố khác POM trong source, hãy xem quá trình sinh POM, parent, plugin flatten hoặc cấu hình publication. Release trên Central được quản lý theo nguyên tắc bất biến; nếu metadata của một version đã công bố sai, cần xử lý bằng quy trình phát hành version mới và cập nhật tài liệu, không giả định có thể ghi đè file POM cũ.

## 10. Lỗi thường gặp và cách khắc phục

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| `name` chỉ ghi `Library` | Người dùng khó nhận ra module | Đặt tên dễ đọc, phản ánh đúng sản phẩm hoặc chức năng |
| `description` quá chung | Không biết thư viện làm gì | Viết một đến hai câu về chức năng và phạm vi |
| `url` trỏ tới trang cá nhân hoặc repository không liên quan | Mất dấu trang dự án chính thức | Dùng trang dự án; chuyển SCM sang trường `<scm>` |
| `url` dùng hostname nội bộ | Consumer bên ngoài không truy cập được, có thể lộ hạ tầng | Thay bằng trang công khai ổn định |
| `url` chứa token/query bí mật | Lộ thông tin nhạy cảm trong POM công khai | Xóa bí mật, rotate credential nếu đã phát hành |
| Module con kế thừa mô tả không đúng | Metadata của artifact gây hiểu nhầm | Ghi đè tên/mô tả/URL ở module cần thiết |
| Gradle build có metadata nhưng POM sinh ra thiếu | Consumer Maven không thấy thông tin | Kiểm tra cấu hình `pom { }` và POM generated |
| POM trong Git đúng nhưng POM Central sai | Metadata public không khớp release | Kiểm tra plugin sinh POM và bundle upload; phát hành version mới nếu đã công bố |
| XML không hợp lệ vì ký tự `&` | Công cụ không đọc được POM | Escape thành `&amp;`, xác thực XML trước khi publish |

## 11. Tình huống thực tế: một thư viện có nhiều module

Nhóm Example Platform phát hành ba artifact: `report-core`, `report-jdbc` và `report-bom`. Trang chủ chung là `https://example.com/platform/report-platform`, còn source được lưu trong một monorepo tại GitHub.

Nhóm ban đầu sao chép cùng metadata vào cả ba POM:

```xml
<name>Report Platform</name>
<description>Report Platform libraries for JVM applications.</description>
<url>https://example.com/platform/report-platform</url>
```

Thông tin này không sai hoàn toàn, nhưng chưa giúp người dùng phân biệt vai trò của từng artifact. Nhóm điều chỉnh:

| Artifact | `name` | `description` |
| --- | --- | --- |
| `report-core` | `Report Core` | Core report generation and validation utilities for the JVM. |
| `report-jdbc` | `Report JDBC Integration` | JDBC integration for loading report data from relational databases. |
| `report-bom` | `Report Platform BOM` | Dependency version alignment for Report Platform modules. |

Ba POM vẫn có thể dùng chung project URL vì đều thuộc một sản phẩm. Mỗi POM có SCM URL trỏ tới monorepo; release/tag và module path cần đủ rõ để consumer tìm đúng mã nguồn. Nhóm kiểm tra POM hiệu lực cho từng module, xem POM được tạo trong bundle, rồi tải lại POM sau khi Portal publish.

Kết quả là consumer nhận biết được artifact nào là thư viện lõi, artifact nào tích hợp JDBC và artifact nào chỉ quản lý version. Metadata trở thành một phần hữu ích của quy trình lựa chọn dependency, thay vì chỉ là trường XML để hoàn tất biểu mẫu phát hành.

## 12. Bài tập tự kiểm tra

1. Vì sao `name` không thể thay thế `artifactId` khi consumer khai báo dependency?
2. Hãy viết một `description` cho thư viện `csv-validator` có chức năng kiểm tra cấu trúc và quy tắc dữ liệu CSV trước khi nhập vào hệ thống.
3. Một POM có `<url>https://github.com/acme/project.git</url>`. URL này có thể truy cập, nhưng có phải luôn là project homepage phù hợp nhất không? Nên đặt URL repository ở đâu?
4. Một module con kế thừa `name` và `description` từ parent nhưng chức năng khác. Bạn sẽ xử lý metadata thế nào?
5. `mvn help:effective-pom` hiển thị URL đúng, nhưng POM trên Central thiếu URL. Những bước nào cần kiểm tra tiếp?
6. Một BOM có `packaging=pom`. Nên mô tả nó như thư viện runtime hay bộ quy tắc quản lý dependency?

**Gợi ý trả lời:** (1) `artifactId` là thành phần của GAV, còn `name` chỉ là nhãn dễ đọc. (2) Mô tả nêu chức năng validate cấu trúc, header và quy tắc cột CSV; không quảng cáo chung chung. (3) Git URL là SCM/repository URL; project URL nên trỏ tới trang giới thiệu/tài liệu, còn SCM khai trong `<scm>`. (4) Ghi đè metadata ở POM con để phản ánh module. (5) Kiểm tra POM được sinh ra, plugin flatten/publication, nội dung bundle và file đã tải từ repository. (6) Mô tả BOM là bộ version alignment cho các module, không phải JAR runtime.

## 13. Tài liệu tham khảo

- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): cấu trúc POM và các trường `name`, `description`, `url`, `organization`, `licenses`, `developers`, `scm`.
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): vai trò Project Object Model, tọa độ và metadata dự án.
- [Apache Maven — Maven Help Plugin: effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): xem POM hiệu lực sau kế thừa và cấu hình.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): yêu cầu metadata và artifact khi công bố lên Maven Central.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): cấu hình Maven publication và POM metadata bằng Gradle.

Khi chuẩn bị POM xuất bản, hãy kiểm tra **tên để nhận diện, mô tả để hiểu chức năng và URL để tìm trang dự án**. Ba trường cần nhất quán với GAV, tài liệu, source repository và bản phát hành thực tế. Sau cùng, xác minh POM được công bố trên Maven Central từ góc nhìn consumer; chỉ POM đã phát hành mới cho biết chính xác metadata mà người dùng dependency sẽ nhận được.
