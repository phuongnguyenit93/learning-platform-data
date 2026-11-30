# Sửa thiếu name, description, URL, licenses, developers hoặc SCM

Một deployment Maven Central có thể thất bại dù JAR đã build và ký thành công vì POM thiếu thông tin mô tả dự án. Các trường như `name`, `description`, `url`, `licenses`, `developers` và `scm` giúp người dùng nhận diện thư viện, hiểu quyền sử dụng, tìm nhóm duy trì và truy về source code.

Ví dụ, `order-client-2.1.0.jar` đã được tạo đúng nhưng POM chỉ có `groupId`, `artifactId` và `version`. Maven vẫn có thể build project cục bộ, nhưng Central validation có thể từ chối bundle vì thiếu metadata bắt buộc. Một trường hợp khác là POM source có đủ metadata nhưng POM được tạo bởi Gradle publication hoặc được biến đổi qua parent/flatten plugin lại thiếu một số trường.

Bài thuộc chương **Chẩn đoán lỗi**, hướng dẫn xác định trường POM bị thiếu, điền dữ liệu đúng với dự án, cấu hình Maven và Gradle, kiểm tra POM thực sự được phát hành và xử lý lỗi trước khi gửi lại deployment.

## 1. Xác định lỗi thuộc POM metadata

Maven Central yêu cầu mỗi component phải có POM mô tả component. Với metadata dự án, tài liệu Sonatype yêu cầu các trường:

- `name`: tên dễ đọc của project hoặc component.
- `description`: mô tả ngắn gọn chức năng của component.
- `url`: trang chủ hoặc trang thông tin dự án.
- `licenses`: một hoặc nhiều license áp dụng cho component.
- `developers`: thông tin người phát triển/duy trì.
- `scm`: thông tin hệ thống quản lý mã nguồn.

Đây là yêu cầu xuất bản của Central. Maven POM model có thể cho phép một số trường này vắng mặt trong quá trình build thông thường, vì vậy `mvn package` hoặc `mvn verify` thành công không chứng minh POM đáp ứng yêu cầu Central.

### 1.1. Phân biệt lỗi metadata với lỗi artifact

| Dấu hiệu | Nhóm lỗi có thể gặp | Nơi kiểm tra |
|---|---|---|
| Central báo thiếu `name` hoặc `description` | POM metadata | POM được đóng gói trong deployment |
| Central báo thiếu license | POM không có `licenses` hoặc license entry không hợp lệ | `<licenses>` |
| Central báo thiếu developer information | POM thiếu `<developers>` hoặc không có developer entry | `<developers>` |
| Central báo thiếu SCM | POM thiếu `<scm>` hoặc cấu trúc SCM chưa đầy đủ | `<scm>` |
| Maven build thành công nhưng Portal validation thất bại | Plugin không kiểm tra toàn bộ yêu cầu metadata | Validation result và POM cuối cùng |
| Maven source POM có metadata nhưng bundle không có | Parent, profile, flattening hoặc publication tạo POM khác | POM trong staging/bundle |
| POM hợp lệ nhưng JAR/sources/signature lỗi | Vấn đề artifact khác với metadata | File trong bundle và log ký |

Khi có lỗi, hãy ghi lại deployment ID, GAV, tên file POM và nội dung lỗi. Sửa đúng nguồn tạo ra POM rồi tạo deployment mới.

### 1.2. Central Publishing Maven Plugin không thay thế việc kiểm tra metadata

Central Publishing Maven Plugin tạo bundle, upload và có thể tạo checksum theo cấu hình. Tuy nhiên, plugin không tự tạo toàn bộ prerequisite và không bảo đảm các trường metadata bắt buộc đã có trong POM.

Do đó, phải kiểm tra cả hai lớp:

1. POM source/effective POM có dữ liệu đúng.
2. POM thực tế nằm trong bundle phát hành có đầy đủ dữ liệu đó.

Không chỉ dựa vào việc plugin chạy tới `BUILD SUCCESS` để kết luận metadata đã hợp lệ.

## 2. Hiểu vai trò của từng trường POM

Các trường metadata có ý nghĩa riêng. Không nên dùng cùng một URL hoặc một chuỗi placeholder cho mọi trường chỉ để vượt qua validation.

| Trường | Mục đích | Giá trị nên cung cấp |
|---|---|---|
| `name` | Tên hiển thị cho người dùng | Tên thư viện hoặc tên tọa độ dễ đọc |
| `description` | Mô tả component | Chức năng, phạm vi và đối tượng sử dụng |
| `url` | Trang thông tin project | Website, trang tài liệu hoặc repository homepage |
| `licenses` | Điều kiện phân phối và sử dụng | License thực sự áp dụng cho chính component |
| `developers` | Người/nhóm phát triển và duy trì | Thông tin maintainer có thật và có thể kiểm chứng |
| `scm` | Nguồn và cách truy cập source control | Read-only connection, developer connection và trang repository |

Metadata này được đưa vào POM mà Maven và các công cụ khác có thể đọc. Người dùng có thể xem POM ngay cả khi họ không dùng Maven làm build tool.

### 2.1. Phân biệt URL của project với URL của SCM

`project.url` là trang thông tin của dự án. Nó có thể là trang chủ, trang tài liệu hoặc homepage của repository.

`scm.url` là URL để duyệt repository source code. Hai URL có thể trùng nếu repository homepage cũng là trang chính của dự án, nhưng ý nghĩa của chúng khác nhau.

`distributionManagement` lại mô tả nơi publisher triển khai artifact. Đây không phải trường thay thế cho `project.url` hoặc `scm.url`.

## 3. Sửa trường name

`name` là tên dễ đọc để hiển thị cho project/component. Nó có thể khác `artifactId`, nhưng cần giúp người dùng hiểu họ đang xem thư viện nào.

Ví dụ:

~~~xml
<name>Order Client</name>
~~~

Nếu project không có tên thương mại hoặc tên riêng, Sonatype chấp nhận cách tạo tên từ tọa độ Maven:

~~~xml
<name>${project.groupId}:${project.artifactId}</name>
~~~

Cách này đặc biệt hữu ích với dự án nhiều module, vì mỗi artifact có thể có `artifactId` riêng.

### 3.1. Các lỗi thường gặp với name

- Không có thẻ `<name>`.
- Thẻ tồn tại nhưng rỗng.
- Dùng tên chung như `Library` hoặc `Java Project` không giúp phân biệt component.
- Copy tên của parent POM vào tất cả module dù chúng là các thư viện khác nhau.
- Dùng property chưa được định nghĩa hoặc chưa được resolve.
- Đặt `name` trong profile không được kích hoạt ở release build.

Hãy kiểm tra giá trị cuối cùng sau khi Maven nội suy properties. Nếu dùng parent POM, xác minh tên được kế thừa có phù hợp với từng module hay không.

## 4. Sửa trường description

`description` cần giải thích thư viện làm gì bằng ngôn ngữ ngắn gọn, có ích cho người dùng. Mô tả nên nêu chức năng chính và phạm vi sử dụng; tránh chỉ ghi tên dự án hoặc câu quảng bá chung.

Ví dụ:

~~~xml
<description>
    Java client library for accessing the Example Order service,
    including request models, authentication support, and retry configuration.
</description>
~~~

Mô tả nên:

- Phù hợp với chức năng thật của artifact.
- Dùng ngôn ngữ rõ ràng, tránh tuyên bố không có bằng chứng.
- Không chứa thông tin nội bộ, secret hoặc dữ liệu môi trường.
- Không copy nguyên mô tả của module khác nếu chức năng khác nhau.
- Không để placeholder như `TODO`, `TBD` hoặc `Description goes here`.

### 4.1. Mô tả ở root không phải lúc nào cũng đúng cho từng artifact

Một project có nhiều module có thể có:

- `order-api`: mô hình và interface công khai;
- `order-client`: client để gọi service;
- `order-spring-adapter`: tích hợp Spring.

Nếu cả ba artifact đều kế thừa một mô tả chung như “Order Platform”, metadata sẽ không cho người dùng biết khác biệt giữa các thư viện. Có thể đặt mô tả chung ở parent, sau đó override ở module con.

## 5. Sửa trường URL

`url` phải trỏ đến nơi người dùng có thể tìm hiểu về project. Ví dụ:

~~~xml
<url>https://github.com/example/order-client</url>
~~~

Các lựa chọn phù hợp có thể gồm:

- Trang chủ chính thức của project.
- Trang tài liệu.
- Homepage của repository source code.
- Trang project trên hệ thống quản lý mã nguồn.

Dùng HTTPS khi dịch vụ hỗ trợ. Kiểm tra URL không bị gõ sai, không chứa token hoặc credential và không trỏ tới môi trường nội bộ chỉ người trong công ty truy cập được nếu người dùng public cần thông tin đó.

### 5.1. Không dùng URL giả để qua validation

Tránh những giá trị như:

~~~xml
<url>https://example.com</url>
~~~

nếu đó không phải trang của dự án. URL hợp lệ về cú pháp nhưng không giúp người dùng tìm được project và có thể gây hiểu nhầm.

Nếu project không có website riêng, homepage của repository source code thường là lựa chọn thực tế. URL này vẫn khác với các SCM connection string cần khai báo trong `<scm>`.

## 6. Sửa trường licenses

`licenses` mô tả license áp dụng cho chính component đang phát hành. Đây là thông tin pháp lý để consumer hiểu điều kiện sử dụng, sửa đổi và phân phối thư viện.

Ví dụ cho Apache License 2.0:

~~~xml
<licenses>
    <license>
        <name>Apache-2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
        <distribution>repo</distribution>
    </license>
</licenses>
~~~

Ví dụ cho MIT License:

~~~xml
<licenses>
    <license>
        <name>MIT License</name>
        <url>https://opensource.org/license/mit/</url>
        <distribution>repo</distribution>
    </license>
</licenses>
~~~

Maven khuyến nghị sử dụng SPDX identifier làm tên license khi phù hợp. Sonatype cũng đưa ví dụ tên đầy đủ như `The Apache License, Version 2.0`. Dù chọn cách biểu diễn nào, URL phải dẫn tới đúng văn bản license.

### 6.1. Một hay nhiều license?

Nếu component thực sự được phân phối theo nhiều license, có thể khai báo nhiều `<license>` bên trong `<licenses>`:

~~~xml
<licenses>
    <license>
        <name>Apache-2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
        <distribution>repo</distribution>
    </license>
    <license>
        <name>MIT</name>
        <url>https://opensource.org/license/mit/</url>
        <distribution>repo</distribution>
    </license>
</licenses>
~~~

Chỉ khai báo nhiều license nếu điều đó phản ánh chính xác cách component được cấp phép. Không thêm tất cả license của dependency vào POM của thư viện. License của dependency cần được xử lý theo quy trình license/compliance riêng; trường `licenses` ở đây mô tả license của project/component đang phát hành.

### 6.2. Lỗi license thường gặp

| Lỗi | Cách sửa |
|---|---|
| Thiếu toàn bộ `<licenses>` | Thêm license thực tế của component |
| Có `<licenses>` nhưng không có `<license>` | Thêm ít nhất một license entry có ý nghĩa |
| Thiếu `<name>` hoặc `<url>` trong license entry | Điền tên và URL văn bản license đúng |
| URL trỏ tới trang tìm kiếm hoặc trang không liên quan | Dùng URL chính thức của văn bản license |
| Ghi `Apache` nhưng dự án dùng Apache-2.0 | Dùng tên chính xác và liên kết đúng |
| Copy license của dependency | Chỉ khai báo license áp dụng cho component hiện tại |
| Chưa xác định được license | Dừng phát hành và xác nhận với chủ sở hữu dự án/pháp chế |

Không tự chọn Apache-2.0 hoặc MIT chỉ vì chúng phổ biến. Metadata phải phản ánh license đã được dự án phê duyệt và phân phối cùng source/artifact.

## 7. Sửa trường developers

`developers` xác định những người hoặc nhóm chịu trách nhiệm phát triển và duy trì component. Sonatype yêu cầu thông tin developer trong POM; ví dụ của họ có tên, email, organization và organization URL.

Ví dụ:

~~~xml
<developers>
    <developer>
        <id>jane-doe</id>
        <name>Jane Doe</name>
        <email>maintainers@example.org</email>
        <organization>Example Organization</organization>
        <organizationUrl>https://example.org</organizationUrl>
        <roles>
            <role>developer</role>
            <role>maintainer</role>
        </roles>
    </developer>
</developers>
~~~

Các giá trị trong ví dụ chỉ minh họa cấu trúc. Thay bằng thông tin thật của người/nhóm duy trì dự án.

### 7.1. Chọn thông tin developer phù hợp

Có thể khai báo nhiều developer nếu nhiều người cùng chịu trách nhiệm. Các trường có thể dùng gồm:

- `id`: định danh developer trong tổ chức hoặc SCM.
- `name`: tên người phát triển.
- `email`: email liên hệ công khai nếu dự án có.
- `url`: trang profile của developer.
- `organization`: tổ chức mà developer thuộc về.
- `organizationUrl`: trang của tổ chức.
- `roles`: vai trò như developer, maintainer hoặc architect.

Nếu không có website cá nhân, Sonatype chấp nhận liên kết tới profile trên GitHub hoặc nền tảng lưu trữ mã nguồn khác.

Không bịa tên, email hoặc organization. Nếu dự án không muốn công khai email cá nhân, hãy chọn thông tin liên hệ nhóm hoặc profile công khai phù hợp với chính sách tổ chức. Không dùng email giả chỉ để lấp trường.

### 7.2. Không nhầm developers với contributors

`developers` là người chịu trách nhiệm phát triển/duy trì. `contributors` ghi nhận người có đóng góp phụ trợ như sửa lỗi hoặc bổ sung tài liệu.

Không đưa mọi tác giả từng gửi một pull request vào `developers` nếu họ không thuộc nhóm duy trì. Danh sách ngắn nhưng chính xác có ích hơn danh sách dài không phản ánh trách nhiệm thực tế.

## 8. Sửa trường scm

`scm` mô tả hệ thống quản lý mã nguồn và cách truy cập repository. Với Git, Maven dùng tiền tố `scm:git:` trước URL kết nối.

Ví dụ repository Git:

~~~xml
<scm>
    <connection>scm:git:https://github.com/example/order-client.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/example/order-client.git</developerConnection>
    <url>https://github.com/example/order-client</url>
    <tag>order-client-2.1.0</tag>
</scm>
~~~

Ba trường chính có vai trò khác nhau:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `connection` | Kết nối read-only để lấy source | `scm:git:https://github.com/example/order-client.git` |
| `developerConnection` | Kết nối dành cho developer có quyền ghi | `scm:git:ssh://git@github.com/example/order-client.git` |
| `url` | Trang web có thể duyệt repository | `https://github.com/example/order-client` |
| `tag` | Tag hoặc nhánh source tương ứng với POM | `order-client-2.1.0` |

`connection` và `developerConnection` phải dùng cú pháp Maven SCM phù hợp với hệ thống đang sử dụng. Không chỉ dán URL SSH thông thường vào trường `connection` mà thiếu tiền tố provider `scm:git:`.

### 8.1. Xác định SCM tag của release

`tag` nên xác định source revision tương ứng với release. Nếu dự án dùng Maven Release Plugin, plugin có thể cập nhật SCM tag trong release POM. Nếu pipeline phát hành trực tiếp từ tag Git, hãy bảo đảm giá trị trong POM phản ánh đúng tag được dùng.

Không để `HEAD` trong release POM nếu nhóm cần truy vết chính xác tag đã phát hành và có thể cung cấp giá trị cụ thể. Với một số workflow phát triển, `HEAD` có thể được dùng trong POM trước release; hãy kiểm tra POM cuối cùng trước khi publish.

### 8.2. Repository private vẫn có thể khai báo SCM

Tài liệu Sonatype nói URL SCM không bắt buộc phải public. Nếu source repository private, có thể khai báo URL không công khai hoặc một ghi chú rõ ràng rằng SCM URL là private.

Tuy nhiên, không dùng URL giả trỏ tới repository của người khác. Hãy ghi nhận đúng hệ thống SCM và đảm bảo dữ liệu không tiết lộ thông tin truy cập, token hoặc credential.

## 9. Ví dụ POM Maven đầy đủ

Ví dụ dưới đây gom sáu nhóm metadata vào một POM. Tọa độ và tổ chức đều là dữ liệu minh họa; cần thay bằng giá trị thật của project.

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>order-client</artifactId>
    <version>2.1.0</version>
    <packaging>jar</packaging>

    <name>Order Client</name>
    <description>
        Java client library for accessing the Example Order service,
        including request models, authentication support, and retry configuration.
    </description>
    <url>https://github.com/example/order-client</url>

    <licenses>
        <license>
            <name>Apache-2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
            <distribution>repo</distribution>
        </license>
    </licenses>

    <developers>
        <developer>
            <id>jane-doe</id>
            <name>Jane Doe</name>
            <email>maintainers@example.org</email>
            <organization>Example Organization</organization>
            <organizationUrl>https://example.org</organizationUrl>
            <roles>
                <role>developer</role>
                <role>maintainer</role>
            </roles>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://github.com/example/order-client.git</connection>
        <developerConnection>scm:git:ssh://git@github.com/example/order-client.git</developerConnection>
        <url>https://github.com/example/order-client</url>
        <tag>order-client-2.1.0</tag>
    </scm>
</project>
~~~

POM thực tế thường còn có dependencies, properties, build plugins, distribution configuration và các trường khác. Ví dụ trên chỉ tập trung vào metadata được yêu cầu trong bài.

### 9.1. Dùng parent POM để tránh lặp metadata

Trong multi-module Maven, có thể đặt thông tin chung như `licenses`, `developers`, `url` và `scm` ở parent POM để module con kế thừa. Module con có thể override `name`, `description` hoặc URL nếu metadata riêng khác với parent.

Sau khi cấu hình inheritance, kiểm tra effective POM của từng module. Không giả định mọi module đều nhận đúng metadata nếu có profile, property hoặc plugin biến đổi POM.

## 10. Cấu hình metadata khi publish bằng Gradle

Gradle `maven-publish` tạo Maven POM từ `MavenPublication`. Có thể khai báo metadata bằng `pom { ... }` thay vì tự sửa XML sau khi tạo.

Ví dụ Kotlin DSL:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "org.example"
version = "2.1.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])

            pom {
                name.set("Order Client")
                description.set(
                    "Java client library for accessing the Example Order service."
                )
                url.set("https://github.com/example/order-client")

                licenses {
                    license {
                        name.set("Apache-2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                        distribution.set("repo")
                    }
                }

                developers {
                    developer {
                        id.set("jane-doe")
                        name.set("Jane Doe")
                        email.set("maintainers@example.org")
                        organization.set("Example Organization")
                        organizationUrl.set("https://example.org")
                    }
                }

                scm {
                    connection.set(
                        "scm:git:https://github.com/example/order-client.git"
                    )
                    developerConnection.set(
                        "scm:git:ssh://git@github.com/example/order-client.git"
                    )
                    url.set("https://github.com/example/order-client")
                    tag.set("order-client-2.1.0")
                }
            }
        }
    }
}
~~~

Các giá trị ví dụ phải được thay bằng metadata đúng của project. Gradle cung cấp các property và block chuyên dụng cho name, description, URL, license, developers và SCM. Chỉ dùng `pom.withXml` khi cần tùy biến XML mà API chuyên dụng chưa đáp ứng.

### 10.1. Kiểm tra POM được Gradle tạo ra

Với publication tên `mavenJava`, chạy:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
~~~

POM được tạo mặc định tại:

~~~text
build/publications/mavenJava/pom-default.xml
~~~

Mở file đó và xác nhận các trường đã có. Nếu tên publication khác, tên task và thư mục đầu ra cũng thay đổi theo tên publication.

Không chỉ đọc `build.gradle.kts` rồi kết luận POM hợp lệ. Metadata phải xuất hiện trong file POM được tạo.

## 11. Kiểm tra POM cuối cùng trước khi upload

Với Maven, có thể tạo effective POM để kiểm tra kết quả kế thừa và nội suy property:

~~~bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
~~~

Trong multi-module, chạy kiểm tra trong đúng module hoặc chỉ định project cần xem. Effective POM hữu ích để phát hiện property rỗng, parent không cung cấp metadata hoặc profile không được kích hoạt.

Tuy nhiên, effective POM không phải lúc nào cũng là file POM cuối cùng được plugin đóng gói. Nếu dùng flatten plugin hoặc Central Publishing Plugin, hãy kiểm tra POM nằm trong staging directory hoặc deployment bundle thực tế.

### 11.1. Checklist sáu trường metadata

| Trường | Điều kiện kiểm tra |
|---|---|
| `name` | Có nội dung, mô tả đúng component, không còn placeholder |
| `description` | Không rỗng, đúng chức năng, không phải câu chung chung |
| `url` | Trỏ tới trang thông tin project phù hợp |
| `licenses` | Có ít nhất một license entry đúng, tên và URL chính xác |
| `developers` | Có developer entry với thông tin maintainer thật |
| `scm` | Có connection, developerConnection và URL repository đúng cú pháp |

Ngoài sáu trường trên, kiểm tra GAV, packaging, dependency metadata, parent POM, version không phải `SNAPSHOT` và các file sources/Javadoc/signature theo yêu cầu của Central.

### 11.2. Plugin không báo lỗi không có nghĩa Portal sẽ chấp nhận

Central Publishing Maven Plugin không enforce đầy đủ metadata requirements trong POM. Do đó:

- `mvn deploy` thành công có thể chỉ xác nhận bundle đã upload.
- `VALIDATED` là kết quả kiểm tra bundle của Portal.
- Nếu validation thất bại vì metadata, sửa POM và tạo bundle/deployment mới.
- Sau khi publish, kiểm tra POM public theo GAV và chạy consumer verification.

## 12. Chẩn đoán lỗi metadata thường gặp

| Hiện tượng | Nguyên nhân | Hướng sửa |
|---|---|---|
| Missing name | Không có `<name>` hoặc property rỗng | Thêm tên project hoặc tọa độ Maven |
| Missing description | Không có `<description>` hoặc chỉ chứa placeholder | Viết mô tả chức năng cụ thể |
| Missing project URL | Không có `<url>` hoặc URL không được resolve | Thêm homepage/docs/repository homepage |
| Missing license | Không có `<licenses>` hoặc thiếu license entry | Khai báo license thực tế và URL văn bản |
| Missing developer information | Không có `<developers>` hoặc danh sách rỗng | Thêm developer/maintainer có thật |
| Missing SCM | Không có `<scm>` hoặc thiếu connection fields | Thêm SCM connection, developerConnection và URL |
| Metadata source đúng nhưng POM phát hành thiếu | POM được tạo từ Gradle publication khác, parent hoặc flatten plugin | Kiểm tra effective/final POM và nguồn tạo POM |
| Một module trong reactor vẫn thiếu metadata | Metadata chỉ được đặt ở một module khác hoặc bị override | Kiểm tra POM riêng của module đó |
| URL/SCM trỏ tới repository sai | Copy metadata từ project khác | Cập nhật theo source repository thật |
| Validation vẫn thất bại sau khi sửa | Bundle mới chưa được tạo hoặc deployment cũ vẫn đang được xem | Tạo deployment mới, đối chiếu deployment ID và POM trong bundle |

### 12.1. Sửa theo thứ tự để tránh bỏ sót

1. Mở validation result và xác định GAV/POM bị báo lỗi.
2. Xác định công cụ tạo POM: Maven model, Gradle publication hay plugin tùy biến.
3. Sửa metadata tại đúng nguồn.
4. Tạo lại effective/generated POM.
5. Kiểm tra cả sáu trường và các giá trị được nội suy.
6. Tạo bundle mới và xác nhận POM trong bundle.
7. Upload deployment mới và đọc validation result.
8. Chỉ publish khi validation đã đạt.

Không sửa trực tiếp file trong bundle cũ rồi giả định Portal sẽ nhận nội dung thay đổi. Tạo lại bundle từ cấu hình build đã sửa.

## 13. Metadata đã publish có thể sửa trực tiếp không?

Maven Central coi release đã công bố là bất biến. Nếu POM của một version đã `PUBLISHED` thiếu `name`, license hoặc SCM, publisher thông thường không thể thay POM tại cùng GAV.

Cách xử lý:

- Nếu deployment chưa publish: drop deployment khi trạng thái cho phép, sửa POM và upload bundle mới.
- Nếu deployment đang publishing: theo dõi trạng thái trước khi quyết định bước tiếp theo.
- Nếu version đã published: chuẩn bị release version mới với metadata chính xác, cập nhật tài liệu và hướng dẫn consumer chuyển sang version mới.

Không upload POM khác dưới cùng GAV với kỳ vọng metadata sẽ được cập nhật.

## 14. Bài tập thực hành

Một thư viện Java có GAV `org.example:order-client:2.1.0`. POM source hiện chỉ chứa:

~~~xml
<groupId>org.example</groupId>
<artifactId>order-client</artifactId>
<version>2.1.0</version>
~~~

Central validation báo thiếu name, description, URL, license, developer và SCM. Dự án dùng GitHub, phát hành theo Apache-2.0 và build bằng Maven.

Hãy thực hiện:

1. Bổ sung tên và mô tả phản ánh chức năng thư viện.
2. Chọn URL homepage phù hợp.
3. Khai báo Apache-2.0 với URL văn bản license chính thức.
4. Thêm developer/maintainer thực tế của dự án.
5. Khai báo `connection`, `developerConnection`, `url` và tag SCM.
6. Chạy `mvn help:effective-pom` để kiểm tra kết quả.
7. Xác nhận POM trong deployment bundle có đủ metadata.
8. Tạo deployment mới và kiểm tra validation result.

**Gợi ý:** Dùng GitHub repository homepage làm project URL nếu phù hợp; SCM connection cần tiền tố `scm:git:`; license phải là license thật của component; developer cần thông tin có thể kiểm chứng. Không dùng dữ liệu ví dụ hoặc placeholder để thay cho metadata thật.

Một POM tốt phải trả lời được sáu câu hỏi: thư viện tên gì, làm gì, tìm thông tin ở đâu, được phân phối theo license nào, ai duy trì và source nằm ở đâu. **Hãy sửa metadata tại nguồn tạo POM, kiểm tra file POM cuối cùng trong bundle rồi mới gửi deployment lên Central.**

## Tài liệu tham khảo chính thức

- [Sonatype — Requirements for Publishing](https://central.sonatype.org/publish/requirements/) — các trường POM bắt buộc, license, developer và SCM.
- [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — giới hạn của Central Publishing Maven Plugin và yêu cầu metadata.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html) — cấu trúc POM, license, developers và SCM.
- [Apache Maven — Maven SCM URLs](https://maven.apache.org/scm/scm-url-format.html) — cú pháp SCM connection.
- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) — tạo publication và POM.
- [Gradle — MavenPom DSL](https://docs.gradle.org/current/dsl/org.gradle.api.publish.maven.MavenPom.html) — cấu hình name, description, URL, license, developers và SCM.
- [SPDX License List](https://spdx.org/licenses/) — danh sách định danh license SPDX.
