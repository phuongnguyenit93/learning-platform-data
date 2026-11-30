# Khai báo nhà phát triển và thông tin SCM trong POM xuất bản

Một thư viện JVM có thể được tải thành công từ Maven Central nhưng người dùng vẫn không biết ai duy trì nó, tìm mã nguồn ở đâu, phiên bản binary tương ứng với commit nào, hoặc liên hệ thế nào khi phát hiện lỗi. Những thông tin đó không nằm trong tên JAR hay tọa độ GAV. Maven POM cung cấp các phần tử **`developers`**, **`contributors`** và **`scm`** để mô tả nhóm phát triển và hệ thống quản lý mã nguồn của dự án.

Trong chương **POM xuất bản** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài này hướng dẫn khai báo các trường trên trong Maven và Gradle, phân biệt URL trang dự án với URL SCM và địa chỉ publish, rồi kiểm chứng POM được tạo ra và POM thực sự phát hành. Mục tiêu là cung cấp metadata rõ ràng để người dùng truy nguyên bản phát hành và để pipeline có thể đối chiếu nguồn gốc.

## 1. Vì sao metadata nhà phát triển và SCM quan trọng?

Khi một consumer khai báo:

~~~xml
<dependency>
    <groupId>org.acme.libs</groupId>
    <artifactId>vector-core</artifactId>
    <version>1.2.0</version>
</dependency>
~~~

Maven cần GAV và metadata dependency để phân giải thư viện. Nhưng người bảo trì, công cụ kiểm toán và người dùng còn cần trả lời những câu hỏi khác:

- Dự án có trang chủ, tài liệu và repository mã nguồn chính thức nào?
- Ai là nhóm hoặc tổ chức chịu trách nhiệm phát triển và duy trì?
- Bản 1.2.0 tương ứng với tag/commit nào trong SCM?
- Người đọc có thể truy cập mã nguồn bằng phương thức nào?
- Nếu cần đóng góp hoặc báo lỗi, đâu là đầu mối phù hợp?

POM có thể mang các câu trả lời này trong `<developers>`, `<contributors>` và `<scm>`. Các trường này hỗ trợ **nhận diện, truy vết và liên hệ**, đồng thời giúp công cụ hiển thị thông tin dự án. Chúng không thay thế việc xác minh namespace, chữ ký artifact, provenance, review mã nguồn hay kiểm thử bảo mật. Một POM có URL và tên nhà phát triển không tự chứng minh người đó đã tạo binary đang tải.

## 2. Phân biệt các trường thông tin trong POM

Trước khi viết cấu hình, cần hiểu mỗi phần tử mô tả một loại quan hệ khác nhau.

| Phần tử | Ý nghĩa | Ví dụ nội dung |
| --- | --- | --- |
| `<url>` ở cấp project | Trang chủ hoặc trang thông tin chính của dự án | Website/tài liệu của thư viện |
| `<developers>` | Những người được dự án ghi nhận trong vai trò phát triển | ID, tên, vai trò, tổ chức, liên hệ |
| `<contributors>` | Những người có đóng góp cho dự án | Người đóng góp bản vá, tài liệu, kiểm thử |
| `<scm>` | Thông tin về hệ thống quản lý mã nguồn và vị trí repository | Git URL, đường dẫn xem repository, tag |
| `<distributionManagement>` | Repository đích dùng để phân phối/publish artifact theo cấu hình Maven | Staging hoặc release repository |

**Không nhầm `<scm>` với `<distributionManagement>`.** SCM chỉ tới mã nguồn và cách truy cập nó. `distributionManagement` mô tả nơi Maven deploy artifact. Trong quy trình Maven Central hiện đại, endpoint và plugin publish có thể được cấu hình theo cơ chế của dịch vụ phát hành; thông tin SCM vẫn là metadata nguồn, không phải URL để tải JAR hoặc đẩy bản phát hành.

Cũng cần phân biệt `<url>` ở cấp project và `<scm><url>`: URL đầu tiên thường là trang chủ dự án, URL thứ hai là trang web để xem repository mã nguồn. Hai URL có thể trùng trong dự án nhỏ, nhưng vai trò của chúng khác nhau.

## 3. Khai báo developers và contributors

### 3.1. Cấu trúc phần tử developer

POM hỗ trợ một danh sách `<developers>`. Mỗi `<developer>` có thể khai báo:

| Trường | Mục đích |
| --- | --- |
| `id` | Mã định danh ổn định của thành viên trong hệ sinh thái dự án |
| `name` | Tên hiển thị |
| `email` | Địa chỉ liên hệ, nếu dự án chủ động công bố |
| `url` | Trang cá nhân hoặc trang hồ sơ công khai |
| `organization` | Tổ chức mà thành viên đại diện/tham gia |
| `organizationUrl` | Website tổ chức |
| `roles` | Một hoặc nhiều vai trò trong dự án |
| `timezone` | Múi giờ để cung cấp ngữ cảnh liên hệ |
| `properties` | Các thuộc tính bổ sung theo quy ước của dự án |

Không phải dự án nào cũng cần điền mọi trường. Nên cung cấp những thông tin có thật, có thể duy trì và được phép công bố. `id` nên ổn định giữa các bản phát hành; tránh dùng giá trị thay đổi theo tên tài khoản hoặc chức danh tạm thời nếu dự án đã có định danh thành viên riêng.

Ví dụ minh họa:

~~~xml
<developers>
    <developer>
        <id>release-maintainer</id>
        <name>Example Release Maintainer</name>
        <email>maintainers@example.org</email>
        <url>https://example.org/team</url>
        <organization>Example Engineering</organization>
        <organizationUrl>https://example.org</organizationUrl>
        <roles>
            <role>maintainer</role>
            <role>release-manager</role>
        </roles>
        <timezone>+07:00</timezone>
        <properties>
            <team>jvm-platform</team>
        </properties>
    </developer>
</developers>
~~~

Tất cả tên miền và thông tin trong ví dụ là **dữ liệu giả định**, không phải đầu mối liên hệ thật. Khi tạo POM cho dự án của mình, thay bằng thông tin đã được chủ sở hữu dự án xác nhận.

Vai trò nên ngắn, rõ và có ý nghĩa trong nhóm: `maintainer`, `developer`, `release-manager`, `security-contact` hoặc `documentation`. Đây là giá trị văn bản theo quy ước dự án, không phải danh sách quyền được Maven thực thi. Việc ghi `release-manager` không tự cấp quyền phát hành artifact.

### 3.2. Khi nào dùng contributors?

`<contributors>` ghi nhận những người đóng góp nhưng không nhất thiết là thành viên phát triển được duy trì thường xuyên. Cấu trúc contributor có các trường như `name`, `email`, `url`, `organization`, `organizationUrl`, `roles`, `timezone` và `properties`. Phần tử này không dùng `id` giống `developer`.

~~~xml
<contributors>
    <contributor>
        <name>Example Documentation Contributor</name>
        <url>https://example.org/community</url>
        <organization>Example Community</organization>
        <roles>
            <role>documentation</role>
        </roles>
    </contributor>
</contributors>
~~~

Nên dùng contributors để ghi nhận đóng góp có ý nghĩa và có sự đồng thuận phù hợp, thay vì tự động sao chép toàn bộ danh sách commit author vào POM. Một lịch sử Git có thể chứa nhiều người, bot, email riêng tư hoặc địa chỉ không còn hoạt động; POM là metadata phát hành có chủ đích, không phải bản sao của Git log.

### 3.3. Quyền riêng tư và khả năng duy trì

POM trên Maven Central có thể được tải công khai và lưu trữ lâu dài. Vì vậy:

- Không đưa email cá nhân, số điện thoại, địa chỉ riêng hoặc dữ liệu không cần thiết vào POM.
- Ưu tiên địa chỉ nhóm/alias được tổ chức cho phép công bố, ví dụ `maintainers@example.org`.
- Không ghi token, mật khẩu, khóa ký, thông tin đăng nhập SCM hoặc dữ liệu bí mật trong `properties`.
- Khi một thành viên rời dự án, cập nhật đầu mối liên hệ và vai trò ở lần phát hành phù hợp.
- Nếu có chính sách bảo mật, dùng trang liên hệ hoặc security policy công khai thay vì công bố thông tin riêng của cá nhân.

Metadata tốt là metadata có người chịu trách nhiệm cập nhật. Một địa chỉ email lỗi thời có thể làm người dùng mất kênh báo lỗi; một vai trò không còn đúng có thể gây hiểu nhầm về quyền và trách nhiệm.

## 4. Khai báo scm: kết nối repository và tag phát hành

### 4.1. Bốn trường quan trọng

Phần tử `<scm>` trong Maven POM thường gồm:

| Trường | Mục đích | Cách sử dụng |
| --- | --- | --- |
| `connection` | Chuỗi kết nối SCM để đọc repository | Thường dùng URL đọc công khai hoặc URL theo cú pháp SCM provider |
| `developerConnection` | Chuỗi kết nối dành cho nhà phát triển có quyền ghi | Có thể dùng SSH hoặc phương thức xác thực phù hợp |
| `url` | URL giao diện web để người dùng xem repository | Trang repository trên GitHub/GitLab hoặc nền tảng tương tự |
| `tag` | Nhãn/tag trong SCM tương ứng với source của bản phát hành | Tag release cụ thể, ví dụ `vector-core-1.2.0` |

Với Git, cú pháp thường có tiền tố `scm:git:`. Ví dụ giả định:

~~~xml
<scm>
    <connection>scm:git:https://github.com/acme-example/vector-core.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/acme-example/vector-core.git</developerConnection>
    <url>https://github.com/acme-example/vector-core</url>
    <tag>vector-core-1.2.0</tag>
</scm>
~~~

Đây là các URL minh họa. Cần thay bằng repository chính thức của dự án và cú pháp được SCM provider hỗ trợ. Một số provider hoặc giao thức có dạng URI khác; không được bỏ tiền tố `scm:git:` rồi mặc định mọi công cụ Maven đều hiểu URL thông thường như nhau.

### 4.2. Phân biệt connection và developerConnection

- `connection` cho phép người dùng/công cụ truy cập repository theo chế độ đọc. URL HTTPS công khai thường phù hợp cho mục đích này.
- `developerConnection` mô tả cách thành viên phát triển có quyền ghi kết nối vào SCM. SSH là lựa chọn phổ biến trong Git, nhưng việc khai báo URL không cấp quyền; người dùng vẫn cần khóa/credential được cấp hợp lệ.
- `url` là địa chỉ trình duyệt để xem source, commit, tag và issue. Người dùng không nên phải giải mã cú pháp SCM để tìm giao diện web.

Không đưa credential vào URL. Ví dụ sau là **không an toàn**:

~~~text
scm:git:https://username:token@example.org/team/project.git
~~~

POM được phát hành công khai; token trong đó có thể bị lộ vĩnh viễn trong cache, mirror và bản sao. Hãy dùng URL không chứa bí mật và cơ chế xác thực riêng của Git/CI như SSH agent, credential helper hoặc secret manager.

### 4.3. Trường tag phải trỏ đúng source của release

Với bản release `1.2.0`, `tag` nên xác định tag SCM tương ứng, chẳng hạn `vector-core-1.2.0`. Người kiểm tra cần có khả năng đối chiếu:

1. Tag tồn tại trong repository chính thức.
2. Tag trỏ tới commit chứa source được dùng để tạo artifact.
3. POM phát hành ghi đúng tag.
4. Release note, version trong build và GAV công bố nhất quán.
5. Nếu dự án ký Git tag hoặc commit, chữ ký có thể được xác minh bằng khóa đã tin cậy.

Không nên để `tag` trỏ chung chung tới nhánh thay đổi liên tục như `main` hoặc `HEAD` khi mô tả một release đã phát hành, vì người dùng không thể tái xác định source tại thời điểm tạo binary. Với snapshot hoặc một số quy trình phát triển, quy tắc có thể khác; cần ghi rõ chính sách của dự án. Git tag có thể bị di chuyển nếu quyền repository cho phép, nên tổ chức nên bảo vệ tag release và ghi nhận commit hash trong hồ sơ phát hành.

## 5. POM Maven hoàn chỉnh: developers và SCM

Ví dụ sau đặt các trường metadata trong một POM thư viện JAR. GAV và thông tin tổ chức đều là ví dụ giả định:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.acme.libs</groupId>
    <artifactId>vector-core</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <name>Vector Core</name>
    <description>Core vector operations for JVM applications.</description>
    <url>https://example.org/vector-core</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
            <distribution>repo</distribution>
        </license>
    </licenses>

    <developers>
        <developer>
            <id>release-maintainer</id>
            <name>Example Release Maintainer</name>
            <email>maintainers@example.org</email>
            <organization>Example Engineering</organization>
            <organizationUrl>https://example.org</organizationUrl>
            <roles>
                <role>maintainer</role>
                <role>release-manager</role>
            </roles>
        </developer>
    </developers>

    <contributors>
        <contributor>
            <name>Example Documentation Contributor</name>
            <url>https://example.org/community</url>
            <roles>
                <role>documentation</role>
            </roles>
        </contributor>
    </contributors>

    <scm>
        <connection>scm:git:https://github.com/acme-example/vector-core.git</connection>
        <developerConnection>scm:git:ssh://git@github.com/acme-example/vector-core.git</developerConnection>
        <url>https://github.com/acme-example/vector-core</url>
        <tag>vector-core-1.2.0</tag>
    </scm>
</project>
~~~

Ví dụ có `<licenses>` vì metadata giấy phép là thông tin quan trọng của publication; khi phát hành thực tế, phải thay bằng license đúng của source và artifact. Không sao chép license Apache 2.0 chỉ vì nó xuất hiện trong ví dụ.

Trong một dự án thực tế, POM có thể còn có `<dependencies>`, `<dependencyManagement>`, `<issueManagement>`, `<ciManagement>` và các trường khác. Nội dung bài tập trung vào developer/SCM; các phần còn lại cần phản ánh chính xác build và chính sách phát hành.

## 6. Tạo metadata POM bằng Gradle maven-publish

Với Gradle, metadata xuất bản được khai báo trong publication. Ví dụ Kotlin DSL:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "org.acme.libs"
version = "1.2.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "vector-core"

            pom {
                name.set("Vector Core")
                description.set("Core vector operations for JVM applications.")
                url.set("https://example.org/vector-core")

                licenses {
                    license {
                        name.set("Apache License, Version 2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                        distribution.set("repo")
                    }
                }

                developers {
                    developer {
                        id.set("release-maintainer")
                        name.set("Example Release Maintainer")
                        email.set("maintainers@example.org")
                        organization.set("Example Engineering")
                        organizationUrl.set("https://example.org")
                        roles.set(listOf("maintainer", "release-manager"))
                    }
                }

                scm {
                    connection.set("scm:git:https://github.com/acme-example/vector-core.git")
                    developerConnection.set("scm:git:ssh://git@github.com/acme-example/vector-core.git")
                    url.set("https://github.com/acme-example/vector-core")
                    tag.set("vector-core-1.2.0")
                }
            }
        }
    }
}
~~~

Các URL và danh tính trong ví dụ vẫn là placeholder. Thay bằng metadata đã xác minh trước khi tạo publication.

Nếu muốn thêm contributors, Gradle Maven Publish DSL có thể cấu hình phần tử tương ứng trong POM tùy phiên bản Gradle; khi DSL không biểu diễn được một trường hợp đặc thù, có thể dùng cơ chế chỉnh XML của POM như `pom.withXml`. Tuy nhiên, ưu tiên DSL có kiểu dữ liệu khi nó đã hỗ trợ trường cần thiết: chỉnh XML thủ công dễ tạo phần tử sai namespace, trùng phần tử hoặc khác biệt giữa các phiên bản Gradle.

### 6.1. Metadata trong project và metadata trong publication

`group` và `version` ở cấp project không tự điền mọi trường POM. `pom { ... }` là nơi cấu hình metadata của Maven publication. Một project có thể có nhiều publication, mỗi publication có artifactId, component và metadata khác nhau; vì vậy cần xác nhận đúng publication đang được publish.

Với Groovy DSL, cấu trúc tương tự:

~~~groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'vector-core'

            pom {
                name = 'Vector Core'
                description = 'Core vector operations for JVM applications.'
                url = 'https://example.org/vector-core'

                developers {
                    developer {
                        id = 'release-maintainer'
                        name = 'Example Release Maintainer'
                        email = 'maintainers@example.org'
                        organization = 'Example Engineering'
                        organizationUrl = 'https://example.org'
                        roles = ['maintainer', 'release-manager']
                    }
                }

                scm {
                    connection = 'scm:git:https://github.com/acme-example/vector-core.git'
                    developerConnection = 'scm:git:ssh://git@github.com/acme-example/vector-core.git'
                    url = 'https://github.com/acme-example/vector-core'
                    tag = 'vector-core-1.2.0'
                }
            }
        }
    }
}
~~~

Gradle DSL và các API publication có thể thay đổi theo phiên bản; luôn kiểm tra với Gradle Wrapper thực tế. Không nên trộn cú pháp Groovy và Kotlin trong cùng một build script.

## 7. Kiểm tra POM được tạo trước khi publish

Không chờ đến khi artifact lên Maven Central mới kiểm tra metadata. Hãy tạo publication và đọc POM trước:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
~~~

Với Windows:

~~~powershell
.\gradlew.bat generatePomFileForMavenJavaPublication
~~~

Với cấu hình publication tên `mavenJava`, Gradle thường tạo POM ở đường dẫn:

~~~text
build/publications/mavenJava/pom-default.xml
~~~

Kiểm tra các trường:

- `groupId`, `artifactId`, `version`, `packaging` có đúng GAV và loại artifact dự kiến.
- `name`, `description`, `url` mô tả đúng dự án.
- `licenses` phản ánh license thật.
- `developers` có đầu mối và vai trò được phê duyệt, không lộ thông tin riêng tư.
- `scm.connection`, `developerConnection`, `url` trỏ đúng repository và cách truy cập.
- `scm.tag` xác định source của phiên bản đang phát hành.
- `dependencies` và các scope/optional được tạo ra phù hợp với API và runtime của component.

Nếu build có nhiều MavenPublication, tạo và kiểm tra POM cho **từng publication**. Không giả định một task hoặc một tệp POM đại diện cho tất cả module.

Với Maven, có thể xem effective model trong quá trình phát triển bằng:

~~~bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
~~~

Effective POM thể hiện kết quả hợp nhất với parent, profile và cấu hình Maven có liên quan. Nó hữu ích để kiểm tra mô hình Maven đã được xây dựng, nhưng **không nhất thiết là tệp POM nguyên trạng được deploy**. Hãy đọc cả POM nguồn và POM cuối cùng trong repository đích.

## 8. Kiểm chứng metadata sau khi phát hành

Sau khi phát hành, tải POM trực tiếp từ đúng repository theo GAV. Với ví dụ:

~~~text
https://repo.maven.apache.org/maven2/org/acme/libs/vector-core/1.2.0/vector-core-1.2.0.pom
~~~

Đây là URL theo mẫu, chỉ hoạt động nếu tọa độ minh họa thực sự tồn tại; nó không đại diện một artifact đã được xác minh.

Có thể tải bằng:

~~~bash
curl -fLsS -o published.pom "https://repo.maven.apache.org/maven2/org/acme/libs/vector-core/1.2.0/vector-core-1.2.0.pom"
~~~

Sau đó so sánh POM đã phát hành với POM dự kiến:

| Nội dung | Kiểm tra |
| --- | --- |
| GAV | Có khớp phiên bản release, tên module và namespace đã xác minh? |
| Developers | ID, vai trò, organization và địa chỉ liên hệ có đúng dữ liệu đã duyệt? |
| SCM connection | Có thể truy cập repository mã nguồn bằng phương thức đọc? |
| SCM developerConnection | Định dạng URL ghi có đúng và không chứa credential? |
| SCM URL | Trình duyệt có mở đúng repository, không phải trang chủ chung hoặc repository fork? |
| SCM tag | Tag tồn tại, trỏ tới commit release và khớp source dùng tạo artifact? |
| License | Tên, URL và file license có khớp source/artifact? |
| Artifact | JAR/POM/sources/Javadoc có cùng GAV và nội dung phù hợp? |

Nếu POM trong source đúng nhưng POM tải từ repository thiếu hoặc sai metadata, kiểm tra cấu hình publication, plugin, bước chỉnh POM, parent/inheritance và artifact nào thực sự được upload. Không kết luận từ file POM trong working tree.

### 8.1. Đối chiếu tag và commit

Với Git, có thể kiểm tra tag trên repository local đã fetch đầy đủ:

~~~bash
git fetch --tags origin
git show --no-patch --decorate vector-core-1.2.0
git rev-parse vector-core-1.2.0^{commit}
~~~

Các lệnh trên giả định remote tên `origin` và tag `vector-core-1.2.0` tồn tại. So sánh commit hash với hồ sơ release/CI đã lưu. Nếu tổ chức ký tag, xác minh chữ ký bằng khóa đã tin cậy, ví dụ:

~~~bash
git verify-tag vector-core-1.2.0
~~~

Tag có thể bị thay đổi hoặc xóa nếu chính sách quyền repository cho phép. Vì vậy nên bảo vệ release tags, giới hạn quyền ghi, lưu commit hash và ghi nhận nguồn tạo artifact trong hồ sơ phát hành. POM `scm.tag` là metadata tham chiếu; nó không tự chứng minh binary được build từ commit đó.

## 9. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| POM có `<developers>` nhưng thiếu đầu mối liên hệ | Metadata chỉ có ID hoặc dữ liệu không còn dùng được | Chọn kênh liên hệ nhóm được duyệt, không tự điền email cá nhân |
| SCM URL mở trang chủ, không tới repository | Dùng nhầm project `url` cho `scm.url` | Dùng trang repository có thể xem source/tag |
| `connection` không được Maven SCM hiểu | Thiếu tiền tố hoặc sai cú pháp provider | Kiểm tra SCM provider và URI dạng `scm:git:...` |
| `developerConnection` chứa token | Nhúng credential vào POM/URL | Xóa bí mật, xoay token đã lộ và chuyển sang SSH/credential helper |
| `scm.tag` vẫn là `HEAD` sau release | Metadata chưa gắn tag cụ thể hoặc quy trình release không cập nhật POM | Cấu hình tag release và kiểm tra POM được tạo |
| Tag tồn tại nhưng không trùng source release | Tag bị di chuyển hoặc build từ commit khác | Đối chiếu commit hash, build provenance và bảo vệ tag |
| POM trong build đúng nhưng Central thiếu developers/SCM | Publish nhầm publication, POM bị chỉnh hoặc artifact cũ | Tải POM đúng GAV, kiểm tra task publication và phát hành version sửa |
| Gradle DSL không tạo đúng phần tử mong đợi | Sai phiên bản Gradle/API hoặc chỉnh XML không đúng | Kiểm tra POM generated, dùng DSL được hỗ trợ và validate XML |
| Nhiều developer entries lỗi thời | Không có người sở hữu metadata | Xác định maintainer hiện hành và cập nhật ở lần phát hành tiếp theo |

Một số trường có thể được kế thừa từ parent POM trong mô hình Maven, nhưng điều đó không có nghĩa mọi consumer hoặc dịch vụ kiểm tra đều nhìn thấy đúng dữ liệu như người phát hành dự định. Để kiểm soát đầu ra, kiểm tra **POM đã deploy** và mô hình effective ở phía consumer. Không dựa vào một parent POM nằm trong workspace nếu parent không được công bố hoặc consumer không thể resolve nó.

## 10. Quy trình áp dụng trong CI/CD

Một pipeline phát hành thư viện JVM có thể chia kiểm tra metadata thành các cổng sau:

~~~mermaid
flowchart TD
    A["Xác nhận GAV và quyền namespace"] --> B["Khai báo developers và SCM"]
    B --> C["Tạo publication và POM"]
    C --> D["Kiểm tra XML, GAV, license, developers, SCM"]
    D --> E{"Metadata hợp lệ?"}
    E -- "Không" --> X["Dừng phát hành và sửa cấu hình"]
    E -- "Có" --> F["Build artifact và kiểm tra source/tag"]
    F --> G["Ký artifact và tạo hồ sơ release"]
    G --> H["Publish lên repository đích"]
    H --> I["Tải POM/artifact từ repository"]
    I --> J["Đối chiếu tag, commit, GAV và chữ ký"]
    J --> K["Lưu bằng chứng release"]
~~~

Các bước kiểm soát nên có:

1. **Trước build:** xác định GAV, repository mã nguồn chính thức, release tag và người chịu trách nhiệm metadata.
2. **Trước publish:** tạo POM từ Maven/Gradle, kiểm tra các trường cần công bố và bảo đảm không có credential hoặc dữ liệu riêng.
3. **Trong release:** xác nhận tag trỏ đúng commit; build từ source đã khóa; ký artifact bằng khóa được quản lý an toàn.
4. **Sau publish:** tải POM/artifact từ repository đích, so sánh với expected metadata, xác minh chữ ký và lưu log/commit hash.
5. **Khi có thay đổi:** nếu thông tin SCM hoặc developer thay đổi, cập nhật trong lần phát hành phù hợp và kiểm tra POM của phiên bản mới.

Không đưa khóa ký hoặc token vào POM, Git repository hay log. Credential có quyền deploy nên được giới hạn cho job phát hành; job kiểm thử pull request không cần quyền publish. Các bước ký và xác minh nên dùng secret manager/agent phù hợp với môi trường CI.

## 11. Checklist review POM trước khi phát hành

- [ ] GAV và namespace đúng với quyền phát hành.
- [ ] `name`, `description`, project `url` mô tả đúng artifact.
- [ ] `developers` phản ánh nhóm phát triển hiện tại, có ID/role ổn định.
- [ ] `contributors` chỉ ghi nhận đóng góp phù hợp và được phép công bố.
- [ ] Email/URL/organization không chứa dữ liệu riêng tư hoặc đã lỗi thời.
- [ ] `scm.connection` cho phép truy cập source theo phương thức đọc.
- [ ] `scm.developerConnection` có cú pháp đúng và không chứa bí mật.
- [ ] `scm.url` mở đúng repository web.
- [ ] `scm.tag` trỏ tới tag release cụ thể và tag khớp commit đã build.
- [ ] License và SCM có thể đối chiếu với source thực tế.
- [ ] POM generated và POM tải từ repository đích đã được kiểm tra.
- [ ] Chữ ký artifact và khóa công khai được xác minh theo chính sách.
- [ ] Hồ sơ release lưu GAV, commit hash, tag, toolchain và kết quả kiểm tra.

## 12. Bài tập thực hành và câu hỏi tự kiểm tra

**Bài tập.** Giả sử nhóm phát triển một thư viện `org.example:sample-client:2.1.0` (tọa độ giả định). Hãy bổ sung metadata developers và SCM vào POM hoặc Gradle MavenPublication:

1. Chọn một trang dự án và repository mã nguồn minh họa; xác định URL đọc, URL ghi và URL web.
2. Tạo ít nhất một developer entry với ID, tên, vai trò và kênh liên hệ được phê duyệt; cân nhắc contributor entry nếu có đóng góp riêng.
3. Đặt `scm.tag` thành tag tương ứng với release `2.1.0`.
4. Tạo POM publication, kiểm tra XML và các trường đã sinh.
5. Tạo tag release trong Git của dự án thực hành, xác minh tag trỏ đúng commit và ghi lại commit hash.
6. Sau khi publish vào repository thử nghiệm được phép, tải lại POM và đối chiếu; khi release chính thức, lặp lại kiểm tra từ repository công khai.
7. Viết ghi chú ngắn nêu bằng chứng đã kiểm tra và các giới hạn còn lại.

**Câu 1.** `<scm><url>` và `<url>` ở cấp project có giống nhau không?

**Đáp án:** Không nhất thiết. Project URL thường là trang chủ/tài liệu dự án; SCM URL là trang giao diện repository mã nguồn để xem source, commit và tag.

**Câu 2.** `developerConnection` có thể chứa SSH private key hoặc token để người dùng publish không?

**Đáp án:** Không. Đây là URI kết nối SCM, không phải nơi lưu credential. Khóa và token phải được quản lý ngoài POM, chẳng hạn qua SSH agent hoặc secret manager.

**Câu 3.** Nếu POM ghi `scm.tag=vector-core-1.2.0`, có thể kết luận JAR chắc chắn được build từ tag đó không?

**Đáp án:** Chưa. Phải xác minh tag tồn tại, trỏ tới commit nào và đối chiếu với hồ sơ build/provenance, chữ ký và commit hash của release. POM chỉ cung cấp tham chiếu.

**Câu 4.** Tại sao không nên sao chép tất cả Git commit authors thành `developers`?

**Đáp án:** Commit author không đồng nghĩa với vai trò maintainer hiện tại; danh sách có thể chứa bot, email riêng tư hoặc đóng góp một lần. Developers là metadata trách nhiệm phát triển được dự án chủ động công bố.

**Câu 5.** Nếu POM trong source có SCM đúng nhưng POM tải từ Central thiếu trường `scm`, cần kiểm tra ở đâu?

**Đáp án:** Kiểm tra publication thực tế, POM generated, parent/inheritance, bước chỉnh POM, artifact/version đã upload và POM tải đúng GAV. Không kết luận dựa trên file trong workspace.

---

Metadata `developers` và `scm` giúp người dùng hiểu ai duy trì thư viện và tìm đúng source của bản phát hành. Hãy coi chúng là **cam kết thông tin phải kiểm chứng**: khai báo có chủ đích, không lộ dữ liệu riêng, gắn release với tag cụ thể, kiểm tra POM sau publish và lưu bằng chứng commit/build. Khi kết hợp với xác minh namespace, chữ ký và kiểm thử consumer, POM trở thành một phần đáng tin cậy hơn của chuỗi phân phối thư viện JVM.

