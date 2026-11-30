# Khai báo thông tin giấy phép phù hợp với dự án

Khi phát hành một thư viện JVM lên Maven Central, POM không chỉ giúp Maven và Gradle tìm đúng tọa độ GAV mà còn cung cấp thông tin để người dùng hiểu **điều kiện sử dụng và phân phối artifact**. Phần `<licenses>` mô tả giấy phép áp dụng trực tiếp cho dự án đang phát hành. Khai báo đúng giúp người tiêu dùng và công cụ quản lý rủi ro nhận diện quyền sử dụng mà chủ sở hữu thực sự cấp.

Việc chọn license là quyết định về quyền và nghĩa vụ đối với mã nguồn, tài liệu và các thành phần được phân phối. Không thể chọn tùy ý một license phổ biến chỉ để hoàn thành bước kiểm tra Maven Central. Cần xác định ai có quyền cấp phép, những thành phần nào thuộc dự án, giấy phép upstream nào phải được giữ lại và cách thể hiện lựa chọn đó trong metadata.

Bài học hướng dẫn phân loại license, dùng SPDX identifier, viết `<licenses>` trong Maven POM và cấu hình Maven Publish của Gradle, đồng thời kiểm tra nội dung trước khi ký và phát hành.

## 1. License của dự án khác license của dependency

License là văn bản pháp lý quy định quyền và nghĩa vụ khi sử dụng, sao chép, sửa đổi hoặc phân phối phần mềm. Một dự án JVM có thể bao gồm nhiều nhóm nội dung:

- Mã nguồn do nhóm dự án viết.
- Tệp cấu hình, script build, tài liệu và ví dụ.
- Mã được sao chép hoặc chỉnh sửa từ một dự án khác.
- Thư viện bên thứ ba được đóng gói trực tiếp vào artifact (ví dụ qua shading/relocation).
- Tệp sinh tự động, template, schema, resource hoặc native binary.

Không phải tất cả nội dung này mặc nhiên có cùng license. Cần kiểm tra quyền của từng thành phần và nghĩa vụ đi kèm trước khi tuyên bố license cho bản phát hành.

| Loại thông tin | Mô tả | Nơi nên kiểm tra |
| --- | --- | --- |
| License của chính artifact | Điều kiện áp dụng trực tiếp cho mã/dự án đang phát hành | POM `<licenses>`, tệp LICENSE/COPYING và tài liệu dự án |
| License của dependency | Điều kiện do dự án upstream cấp cho từng thư viện mà dự án phụ thuộc | POM của dependency, trang dự án upstream, SBOM |
| License của mã được vendored/shaded | Điều kiện của phần mã đã được sao chép hoặc đóng gói vào artifact | Tệp nguồn, thông báo bản quyền, LICENSE/NOTICE upstream |
| License của tài liệu hoặc ví dụ | Có thể khác license của mã thực thi | Header của tài liệu, thư mục docs/examples |
| Quyền sở hữu và quyền cấp phép | Xác định ai có quyền phát hành mã | Thỏa thuận đóng góp, hợp đồng, chính sách của tổ chức |

**POM của dự án không phải bảng kê license của toàn bộ dependency graph.** Maven quy định phần license trong POM dùng để liệt kê license áp dụng trực tiếp cho dự án; không chép tất cả license của thư viện phụ thuộc vào `<licenses>` của dự án hiện tại. Người tiêu dùng có thể kiểm tra metadata của từng dependency riêng.

Tuy vậy, nếu dự án sao chép mã hoặc đóng gói lại thư viện bên thứ ba vào JAR, cần xử lý nghĩa vụ license và notice cho phần được phân phối đó. Chỉ khai báo dependency trong POM không tự giải quyết nghĩa vụ khi mã upstream đã được đưa vào artifact.

## 2. Chọn license dựa trên quyền thực tế

Trước khi sửa POM, hãy trả lời ba câu hỏi:

1. **Ai sở hữu hoặc có quyền cấp phép?** Mã do nhóm tự viết, do nhân viên tạo trong phạm vi công việc, do nhà thầu cung cấp hay do cộng đồng đóng góp? Có thỏa thuận chuyển giao quyền hoặc điều khoản đóng góp nào không?
2. **Bạn đang cấp quyền gì cho người nhận?** Có cho phép sử dụng thương mại, sửa đổi, phân phối lại, tạo tác phẩm phái sinh hoặc dùng trong sản phẩm đóng? Có yêu cầu giữ copyright, cung cấp source hoặc cấp phép tương thích không?
3. **Các thành phần được đóng gói có điều kiện riêng không?** Có thư viện, font, schema, mẫu dữ liệu, mã vendored hoặc tài liệu cần giữ license/notice riêng không?

Một số license thường gặp trong hệ sinh thái JVM:

| License | SPDX identifier | Đặc điểm khái quát |
| --- | --- | --- |
| Apache License 2.0 | `Apache-2.0` | Cho phép sử dụng, sửa đổi và phân phối theo điều kiện; có điều khoản patent và yêu cầu giữ thông báo/NOTICE phù hợp |
| MIT License | `MIT` | Giấy phép ngắn gọn, cho phép sử dụng và phân phối rộng rãi, yêu cầu giữ thông báo bản quyền và license |
| BSD 2-Clause | `BSD-2-Clause` | Giấy phép permissive với điều kiện giữ thông báo bản quyền và disclaimer |
| BSD 3-Clause | `BSD-3-Clause` | Tương tự BSD 2-Clause, có thêm điều khoản không dùng tên chủ thể đóng góp để quảng bá nếu chưa được phép |
| GNU GPL v3.0 | `GPL-3.0-only` hoặc `GPL-3.0-or-later` | Copyleft mạnh; việc phân phối bản phái sinh có thể kéo theo nghĩa vụ cung cấp mã nguồn và cấp phép theo GPL |
| GNU LGPL v2.1 | `LGPL-2.1-only` hoặc `LGPL-2.1-or-later` | Copyleft ở phạm vi thư viện với điều kiện cụ thể về liên kết, sửa đổi và phân phối |
| Eclipse Public License 2.0 | `EPL-2.0` | Copyleft yếu theo điều kiện của EPL; cần xem phạm vi mã được sửa đổi và phân phối |

Bảng chỉ mô tả khái quát để nhận diện, không thay thế việc đọc văn bản license. Cùng tên license có thể có nhiều phiên bản hoặc lựa chọn “only/or later” khác nhau; dùng sai identifier sẽ làm sai thông tin mà consumer nhận được.

**Không có một license mặc định phù hợp cho mọi thư viện.** Nếu chưa xác định được quyền sở hữu, nguồn gốc mã hoặc nghĩa vụ với thành phần upstream, cần làm rõ với chủ sở hữu/quản lý pháp lý trước khi công bố.

## 3. SPDX: định danh license thống nhất

[SPDX License List](https://spdx.org/licenses/) là danh sách định danh ngắn, tên đầy đủ và văn bản chuẩn cho nhiều license và ngoại lệ phổ biến. Ví dụ:

- `Apache-2.0`: Apache License 2.0.
- `MIT`: MIT License.
- `BSD-3-Clause`: BSD 3-Clause License.
- `GPL-3.0-only`: GNU GPL phiên bản 3, chỉ phiên bản đó.
- `GPL-3.0-or-later`: GNU GPL phiên bản 3 hoặc phiên bản mới hơn theo điều khoản license.

Maven POM Reference khuyến nghị dùng SPDX identifier làm nội dung `<name>` của license trong POM. Cách này giúp người đọc và công cụ nhận diện tên license nhất quán hơn so với các cách ghi tự do như `Apache License`, `Apache License 2` hoặc `ASL v2`.

Ví dụ, `Apache-2.0` và `GPL-3.0-only` không phải hai cách viết khác nhau của cùng một giấy phép. Từ `only` và `or-later` có ý nghĩa trong việc xác định phiên bản mà chủ sở hữu cấp quyền.

### Đừng tự tạo SPDX identifier

Chỉ dùng identifier có trong danh sách SPDX hiện hành. Nếu một license không có trong danh sách, không tự đặt tên gần giống như `Company-License` rồi xem nó là SPDX ID hợp lệ. Trong tài liệu SPDX, có thể sử dụng tham chiếu tùy chỉnh `LicenseRef-...` theo quy tắc của SPDX và cung cấp văn bản license tương ứng; identifier tùy chỉnh phải được định nghĩa rõ ràng.

Ngoài identifier, SPDX còn hỗ trợ **license expression** để biểu diễn quan hệ giữa nhiều license:

| Expression | Ý nghĩa |
| --- | --- |
| `MIT` | Một license MIT áp dụng |
| `MIT OR Apache-2.0` | Người nhận có lựa chọn tuân theo một trong các license được nêu |
| `Apache-2.0 AND MIT` | Các điều kiện của cả hai license cùng áp dụng |
| `GPL-2.0-only WITH Classpath-exception-2.0` | GPL-2.0-only với ngoại lệ Classpath cụ thể |

Dùng `OR` khi chủ sở hữu thực sự cấp **lựa chọn** license. Dùng `AND` khi các điều kiện của nhiều license cùng áp dụng cho nội dung được mô tả. `WITH` gắn một ngoại lệ đã được định danh với license tương ứng. Không dùng các toán tử này chỉ để liệt kê mọi license mà nhóm tìm thấy trong dependency tree.

### POM 4.0.0 và SPDX expression có giới hạn khác nhau

Phần `<licenses>` của Maven POM 4.0.0 là danh sách các phần tử `<license>`, mỗi phần tử có `<name>`, `<url>`, `<distribution>` và `<comments>`. POM 4.0.0 không có trường `<licenseExpression>` chuẩn để khai báo toàn bộ biểu thức SPDX như `MIT OR Apache-2.0`.

Vì vậy:

- Với một license, có thể dùng identifier SPDX trực tiếp trong `<name>`.
- Với nhiều license, khai báo từng license liên quan trong danh sách POM và giải thích rõ quan hệ lựa chọn/kết hợp trong tệp LICENSE hoặc tài liệu dự án.
- Nếu cần metadata máy đọc được về quan hệ `AND`/`OR`/`WITH`, duy trì SPDX document hoặc SBOM phù hợp; không giả định nhiều mục `<license>` tự biểu diễn đầy đủ một SPDX expression.

## 4. Cấu trúc `<licenses>` trong Maven POM

Maven POM đặt `<licenses>` trực tiếp dưới phần tử `<project>`, cùng nhóm thông tin mô tả dự án như `<name>`, `<description>`, `<url>`, `<developers>` và `<scm>`.

Ví dụ một dự án thực sự được cấp phép theo Apache License 2.0:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example.libs</groupId>
  <artifactId>invoice-client</artifactId>
  <version>1.4.0</version>
  <packaging>jar</packaging>

  <name>Invoice Client</name>
  <description>Client library for the Example invoice service.</description>
  <url>https://example.com/invoice-client</url>

  <licenses>
    <license>
      <name>Apache-2.0</name>
      <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
      <distribution>repo</distribution>
    </license>
  </licenses>
</project>
```

Các tọa độ và URL dự án ở trên là ví dụ minh họa. Chỉ dùng `Apache-2.0` nếu văn bản license và quyền của dự án thực sự phù hợp với Apache License 2.0.

Ý nghĩa từng trường:

| Trường | Mục đích | Cách điền |
| --- | --- | --- |
| `name` | Tên license | Ưu tiên SPDX identifier chính xác, ví dụ `Apache-2.0` |
| `url` | Địa chỉ văn bản license | URL ổn định, chính thức và trỏ tới đúng phiên bản văn bản |
| `distribution` | Cách license cho phép phân phối dự án | `repo` nếu có thể tải từ Maven repository; `manual` nếu phải cài thủ công |
| `comments` | Ghi chú bổ sung | Chỉ dùng cho giải thích hữu ích; không thay thế nội dung license hoặc bằng chứng quyền |

`distribution` mô tả cách phân phối được nêu trong mô hình POM; nó **không** cho biết license là permissive hay copyleft, không phải trạng thái “đã được phê duyệt” và cũng không thay đổi điều khoản pháp lý. Với thư viện phát hành để người dùng tải từ Maven Central, `repo` thường là giá trị phù hợp.

`comments` là thông tin tự do cho người đọc. Không đưa token, thông tin nội bộ hoặc biểu thức license phức tạp vào trường này với kỳ vọng công cụ sẽ phân tích như SPDX.

## 5. Khai báo nhiều license và mô tả lựa chọn

Một dự án có thể được cấp phép theo nhiều license. Ví dụ chủ sở hữu cho phép người dùng chọn MIT hoặc Apache-2.0. POM có thể liệt kê từng license:

```xml
<licenses>
  <license>
    <name>MIT</name>
    <url>https://opensource.org/license/mit/</url>
    <distribution>repo</distribution>
    <comments>One of the licensing options; see LICENSE for terms.</comments>
  </license>
  <license>
    <name>Apache-2.0</name>
    <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
    <distribution>repo</distribution>
    <comments>One of the licensing options; see LICENSE for terms.</comments>
  </license>
</licenses>
```

Đây là ví dụ cho dự án **thực sự cấp lựa chọn** giữa hai license. Tệp LICENSE hoặc tài liệu đi kèm phải mô tả chính xác cách lựa chọn hoạt động. Hai mục trong POM chỉ liệt kê các license; không nên dựa vào thứ tự của chúng để suy ra `OR` hay `AND`.

Nếu dự án gồm hai phần mã với hai license khác nhau và điều kiện của cả hai cùng áp dụng cho bản phân phối, cần mô tả điều đó rõ ràng trong tài liệu/phân tích SPDX phù hợp. Không đơn giản biến mọi trường hợp nhiều license thành “người dùng được quyền chọn một trong hai”.

### License có ngoại lệ

Một số license đi kèm ngoại lệ, ví dụ Classpath Exception. Khi đó, văn bản license và ngoại lệ phải được cung cấp/giữ lại đúng cách. Trong SPDX expression, ngoại lệ được thể hiện bằng `WITH`, chẳng hạn `GPL-2.0-only WITH Classpath-exception-2.0`. POM 4.0.0 không có toán tử `WITH` riêng; dùng identifier chính xác trong metadata và giữ tài liệu giải thích phù hợp.

### License riêng hoặc không có trong SPDX List

Nếu dự án dùng license tùy biến, `<name>` nên là tên dễ hiểu và `<url>` trỏ đến văn bản thực tế mà người nhận có thể đọc. Đừng tự nhận một tên nội bộ là SPDX identifier chuẩn. Nếu tạo SPDX document, có thể khai báo `LicenseRef-Company-Internal` (ví dụ minh họa) và định nghĩa reference trong tài liệu SPDX theo đặc tả.

Với phần mềm độc quyền, cần bảo đảm tổ chức có quyền phát hành artifact qua kênh dự kiến và license/điều khoản sử dụng được cung cấp đúng cho người nhận. Không tự gắn MIT hoặc Apache-2.0 chỉ vì các license đó quen thuộc với Maven Central.

## 6. Đừng nhầm license của dự án với license của dependency

Giả sử `invoice-client` phụ thuộc vào Jackson, SLF4J và một SDK khác. Mỗi dependency có license riêng được mô tả bởi chính metadata upstream của nó.

```text
com.example.libs:invoice-client:1.4.0
  +-- com.fasterxml.jackson.core:jackson-databind:2.17.2
  +-- org.slf4j:slf4j-api:2.0.16
  +-- com.example.vendor:invoice-schema:3.2.0
```

POM của `invoice-client` nên mô tả license của **invoice-client**. Không sao chép `Apache-2.0` hoặc `MIT` của Jackson/SLF4J vào POM của mình như thể chúng là license của toàn bộ dự án. Consumer hoặc công cụ phân tích sẽ đọc license của từng component từ metadata upstream.

Tuy nhiên, nếu nhóm **shading** Jackson vào JAR, sao chép một phần source của SDK hoặc đóng gói lại tài nguyên upstream, nhóm phải xem xét nghĩa vụ phân phối lại nội dung đó. Tùy license, cần giữ copyright notice, license text, NOTICE hoặc cung cấp source/offer theo điều kiện tương ứng. Việc ghi một dòng `Apache-2.0` trong POM không thay thế những nghĩa vụ này.

### Phân biệt LICENSE và NOTICE

- `LICENSE` hoặc `COPYING` thường chứa văn bản license áp dụng cho dự án.
- `NOTICE` (khi license/thành phần yêu cầu hoặc dự án có thông báo cần giữ) chứa các thông báo bản quyền/attribution bổ sung.
- Header `SPDX-License-Identifier` trong source giúp liên kết file với license; header không tự thay thế văn bản license được phân phối khi license yêu cầu cung cấp.
- SBOM/SPDX document có thể mô tả package, file và license của thành phần; nó bổ sung khả năng truy vết nhưng không tự cấp quyền sử dụng.

Với Apache-2.0, cần xem các điều khoản về giữ bản quyền, cung cấp bản license và `NOTICE` nếu upstream có NOTICE áp dụng. Với MIT, cần giữ thông báo copyright và permission trong các bản sao đáng kể của phần mềm. Với license copyleft, nghĩa vụ khi phân phối bản sửa đổi hoặc liên kết có thể khác đáng kể; phải đọc đúng văn bản và hoàn cảnh phân phối.

## 7. Cấu hình license khi publish bằng Gradle

Dự án dùng Gradle Maven Publish có thể cấu hình metadata POM trong publication. Ví dụ Kotlin DSL:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example.libs"
version = "1.4.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "invoice-client"

            pom {
                name.set("Invoice Client")
                description.set("Client library for the Example invoice service.")
                url.set("https://example.com/invoice-client")

                licenses {
                    license {
                        name.set("Apache-2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                        distribution.set("repo")
                    }
                }

                scm {
                    url.set("https://github.com/example/invoice-client")
                    connection.set("scm:git:https://github.com/example/invoice-client.git")
                    developerConnection.set("scm:git:ssh://git@github.com/example/invoice-client.git")
                }
            }
        }
    }
}
```

Đây là ví dụ minh họa. Giá trị GAV, tên dự án, SCM và license phải khớp dự án thật. Đoạn cấu hình `licenses` tạo metadata POM cho publication; nó không tự tạo tệp LICENSE, không kiểm tra quyền sở hữu mã và không xác minh rằng toàn bộ mã được cấp phép Apache-2.0.

Nếu dùng convention plugin hoặc cấu hình publication tập trung, hãy bảo đảm từng artifact có license phù hợp. Không áp dụng một block license toàn cục cho tất cả module nếu trong cùng multi-module build có module được cấp phép khác nhau.

## 8. Parent POM, multi-module và kế thừa license

Maven cho phép POM con kế thừa nhiều trường metadata từ parent, trong đó có `licenses`. Điều này tiện khi toàn bộ module thuộc cùng một dự án và có cùng điều kiện cấp phép.

Ví dụ:

```xml
<!-- parent pom.xml -->
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.libs</groupId>
  <artifactId>invoice-parent</artifactId>
  <version>1.4.0</version>
  <packaging>pom</packaging>

  <licenses>
    <license>
      <name>Apache-2.0</name>
      <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
      <distribution>repo</distribution>
    </license>
  </licenses>
</project>
```

Module con có thể kế thừa license metadata từ parent. Tuy nhiên, không nên để kế thừa một cách máy móc nếu module con chứa mã upstream hoặc tài sản có điều kiện cấp phép khác. Trong trường hợp đó, hãy thiết kế metadata và tài liệu theo đúng nội dung được phân phối. Kiểm tra `effective-pom` để biết license nào thực sự được kế thừa.

Với Gradle multi-project, mỗi `MavenPublication` có thể tạo POM riêng. Kiểm tra từng publication thay vì giả định block `pom.licenses` của một module tự động áp dụng chính xác cho tất cả artifact.

## 9. Kiểm tra trước khi phát hành lên Maven Central

Sonatype yêu cầu POM của deployment có thông tin license. Tài liệu Central nêu rõ cần khai báo license(s) dùng để phân phối component. Việc validation thành công chủ yếu cho biết bundle/metadata đáp ứng các điều kiện kiểm tra của dịch vụ; **không phải kết luận pháp lý rằng bạn có quyền cấp license đó**.

Quy trình kiểm tra nên bao gồm:

1. **Kiểm kê nội dung:** xác định mã nguồn, tài liệu, resource, mã vendored, shaded JAR và file sinh tự động có trong artifact.
2. **Xác nhận quyền:** kiểm tra tác giả, quyền sở hữu, thỏa thuận đóng góp, upstream license và nghĩa vụ notice.
3. **Chọn định danh:** tra cứu SPDX ID chính xác, phiên bản license và exception nếu có.
4. **Đặt tệp license:** cung cấp văn bản LICENSE/COPYING phù hợp; giữ NOTICE và attribution cần thiết.
5. **Khai báo POM:** thêm `<licenses>` cho license trực tiếp áp dụng lên dự án, với URL chính thức và `distribution` phù hợp.
6. **Kiểm tra POM hiệu lực:** xác nhận parent/profile/convention plugin không ghi đè hoặc làm sai metadata.
7. **Kiểm tra artifact thực tế:** mở POM đã đóng gói và các tệp license/notice đi kèm trong JAR/source bundle.
8. **Kiểm tra release bundle:** xác minh POM, binary, sources/Javadoc, checksum và chữ ký theo yêu cầu xuất bản; sau đó mới gửi qua Central Portal.

### Với Maven

Một số lệnh hữu ích:

```bash
# Kiểm tra POM sau khi áp dụng parent, profile và property.
mvn help:effective-pom

# Tạo/đóng gói artifact sau khi chạy kiểm tra của dự án.
mvn clean verify

# Cài vào Maven local nếu quy trình cần thử consumer.
mvn install
```

Mở `target/classes/META-INF/maven/<groupId>/<artifactId>/pom.xml` nếu plugin/package của dự án nhúng POM vào JAR, hoặc mở POM được tạo trong release staging. Đường dẫn chính xác tùy cấu hình. Đừng chỉ kiểm tra file POM nguồn nếu pipeline có resource filtering hoặc profile thay đổi metadata.

### Với Gradle

```bash
# Tạo POM cho Maven publication có tên mavenJava.
./gradlew generatePomFileForMavenJavaPublication

# Tạo Gradle Module Metadata nếu publication bật metadata.
./gradlew generateMetadataFileForMavenJavaPublication

# Publish vào Maven local để kiểm tra bằng consumer riêng.
./gradlew publishToMavenLocal
```

POM thường được tạo dưới `build/publications/mavenJava/pom-default.xml`; Gradle Module Metadata thường ở `build/publications/mavenJava/module.json`. Tên đường dẫn phụ thuộc publication. `publishToMavenLocal` chỉ giúp thử consumer trên máy hiện tại; nó không phải thao tác xuất bản lên Central.

### Consumer-side check

Tạo một dự án consumer độc lập, khai báo đúng GAV và kiểm tra:

- Người dùng có mở được văn bản license từ POM hay không.
- License file/NOTICE có trong artifact hoặc gói phân phối khi điều khoản yêu cầu hay không.
- POM của thư viện mô tả đúng license của thư viện, không nhầm với license của dependency.
- Nếu dùng nhiều license, tài liệu có giải thích rõ quan hệ lựa chọn hay kết hợp không.
- Artifact tải từ repository công khai có cùng POM, checksum và nội dung đã kiểm tra ở bước staging không.

## 10. Tình huống thường gặp

| Tình huống | Sai sót | Cách xử lý |
| --- | --- | --- |
| Copy POM của dự án khác và giữ `Apache-2.0` | Metadata không phản ánh license thật của mã mình | Xác định quyền sở hữu và license của từng thành phần trước khi khai báo |
| Chọn MIT vì license ngắn, dễ dùng | Nhầm sự tiện lợi với quyền được cấp phép | Chọn theo quyết định của chủ sở hữu/quyền cấp phép |
| Dự án dùng hai license nhưng ghi `MIT OR Apache-2.0` trong một trường `<name>` | POM 4.0.0 không có trường biểu thức license chuẩn | Dùng SPDX expression trong tài liệu SPDX phù hợp; POM liệt kê từng license và tài liệu giải thích quan hệ |
| Đưa license của Jackson vào `<licenses>` của thư viện mình | Nhầm license dự án với license dependency | Giữ metadata upstream riêng; POM chỉ khai báo license áp dụng trực tiếp cho artifact |
| Shading thư viện bên thứ ba nhưng bỏ LICENSE/NOTICE | Bỏ qua nghĩa vụ phân phối lại | Kiểm tra license upstream và giữ các thông báo/văn bản cần thiết |
| Dùng URL đến trang chủ chung thay vì văn bản license | Người dùng không biết điều khoản chính xác | Trỏ đến văn bản chính thức, ổn định, đúng phiên bản |
| Điền `distribution>manual` cho thư viện phát hành từ Maven Central | Mô tả sai phương thức phân phối | Dùng `repo` nếu license cho phép tải qua Maven repository |
| Sonatype validation pass nên kết luận license đã hợp lệ pháp lý | Nhầm kiểm tra metadata với đánh giá quyền | Xác minh quyền và nghĩa vụ riêng; validation không thay thế việc rà soát license |
| Parent POM khai báo Apache-2.0 cho mọi module | Có thể kế thừa sai sang module khác license | Kiểm tra effective POM và khai báo chính xác theo từng artifact |

## 11. Bài tập thực hành có đáp án

**Tình huống A.** Một nhóm tự phát triển thư viện `com.example.libs:invoice-client:1.4.0` và được tổ chức xác nhận cấp phép theo Apache License 2.0. Nên điền `<licenses>` như thế nào?

**Đáp án:** Dùng `<name>Apache-2.0</name>`, URL văn bản chính thức `https://www.apache.org/licenses/LICENSE-2.0.txt` và `<distribution>repo</distribution>` nếu phân phối qua Maven Central. Cung cấp LICENSE và giữ NOTICE/attribution nếu áp dụng. Không dùng ví dụ này cho dự án chưa được xác nhận quyền Apache-2.0.

**Tình huống B.** Một artifact dùng Jackson (Apache-2.0) và SLF4J (MIT). Có nên khai báo cả hai license trong `<licenses>` của artifact mình không?

**Đáp án:** Không chỉ vì chúng là dependency. POM của artifact nên mô tả license trực tiếp áp dụng cho chính dự án. Người dùng và công cụ phân tích sẽ đọc license của Jackson/SLF4J từ metadata upstream. Nếu dự án đã sao chép hoặc đóng gói code của chúng, cần đánh giá nghĩa vụ phân phối lại riêng.

**Tình huống C.** Dự án có license lựa chọn MIT hoặc Apache-2.0. Người viết POM đặt `<name>MIT OR Apache-2.0</name>`. Có vấn đề gì?

**Đáp án:** Maven POM 4.0.0 không định nghĩa `<licenseExpression>` chuẩn; `<name>` được dùng để ghi tên/identifier của một license. Có thể liệt kê từng license bằng SPDX identifier riêng và giải thích lựa chọn trong LICENSE/tài liệu. Dùng SPDX expression `MIT OR Apache-2.0` trong SPDX document hoặc file metadata hỗ trợ expression.

**Tình huống D.** Portal báo bundle đã validation thành công. Điều đó có chứng minh nhóm có quyền phát hành mã nguồn được lấy từ một repository khác không?

**Đáp án:** Không. Validation kiểm tra các điều kiện của deployment và metadata, không thay thế việc xác minh quyền sở hữu, điều kiện upstream và nghĩa vụ phân phối lại. Cần kiểm tra license của mã được sử dụng/đóng gói và các thông báo bắt buộc trước khi phát hành.

**Tình huống E.** Một module con trong Maven multi-module dùng license khác với parent POM. Vì sao cần kiểm tra `mvn help:effective-pom`?

**Đáp án:** Vì license metadata có thể được kế thừa từ parent. Effective POM cho thấy cấu hình thực tế sau khi áp dụng inheritance/profile, giúp phát hiện module đang phát hành sai license so với nội dung và quyền của chính nó.

## 12. Tài liệu tham khảo

- [Maven POM Reference — Licenses](https://maven.apache.org/pom.html#Licenses): cấu trúc `<licenses>`, ý nghĩa `name`, `url`, `distribution` và khuyến nghị dùng SPDX identifier.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): yêu cầu khai báo license trong POM khi phát hành lên Maven Central.
- [SPDX License List](https://spdx.org/licenses/): danh sách identifier và văn bản license chuẩn.
- [SPDX Specification — License Expressions](https://spdx.github.io/spdx-spec/v3.0.1/annexes/spdx-license-expressions/): cú pháp `AND`, `OR`, `WITH` và `LicenseRef`.
- [SPDX — Handling License Info](https://spdx.dev/learn/handling-license-info/): cách thể hiện license bằng SPDX identifier trong source và tài liệu.
- [Central Publisher Portal — Publishing with Maven](https://central.sonatype.org/publish/publish-portal-maven/): tích hợp Maven với quy trình xuất bản Central.

Một POM tốt giúp người dùng hiểu chính xác license áp dụng cho artifact, nhưng metadata chỉ có giá trị khi phản ánh đúng quyền mà chủ sở hữu thực sự cấp. Hãy xác minh nguồn gốc mã và nghĩa vụ upstream, dùng SPDX identifier chuẩn, cung cấp văn bản license/notice tương ứng, rồi kiểm tra POM cuối cùng trong bundle trước khi phát hành.

