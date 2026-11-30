# Xác định artifact nào phù hợp để phân phối công khai

Một dự án JVM có thể tạo ra nhiều file sau khi build: JAR chứa API, JAR chứa implementation, BOM, parent POM, plugin, ứng dụng thực thi, test fixture, tài liệu và các gói phục vụ triển khai. **Không phải file nào được build ra cũng nên trở thành một artifact công khai trên Maven Central.** Trước khi xuất bản, cần xác định thành phần nào có giá trị độc lập đối với người tiêu thụ, có thể phân phối hợp pháp, có định danh ổn định và có đủ metadata để build tool sử dụng.

Bài học thuộc chương **Chuẩn bị thư viện** của quy trình phân phối thư viện JVM qua Maven Central. Việc chọn đúng artifact ảnh hưởng trực tiếp đến GAV, ranh giới module, API, dependency, POM, versioning, chữ ký và cách người dùng tích hợp thư viện bằng Maven hoặc Gradle.

Sau bài học, người học có thể:

- Phân biệt artifact thư viện, BOM, parent POM, plugin, ứng dụng thực thi và các file nội bộ của quá trình build.
- Xác định đơn vị phân phối phù hợp trong dự án nhiều module.
- Đánh giá tính tái sử dụng, API, dependency, quyền phân phối, bảo mật, metadata và khả năng duy trì trước khi công bố.
- Quyết định nên phát hành lên Maven Central, dùng repository riêng hay giữ thành phần ở phạm vi nội bộ.
- Lập danh sách artifact cần tạo và kiểm tra trước khi thực hiện release.

## 1. Artifact công khai là một cam kết với người tiêu thụ

Trong Maven, **artifact** là một file được định danh bằng tọa độ trong repository. Thông dụng nhất là GAV:

```text
groupId:artifactId:version
com.acme.platform:json-codec:1.2.0
```

Một artifact không chỉ là JAR được đổi tên. Tọa độ và metadata của nó cho build tool biết đang dùng thành phần nào, phiên bản nào và cần những dependency nào. Một artifact được phát hành lên Maven Central có thể được nhiều dự án độc lập khai báo trực tiếp hoặc nhận qua dependency bắc cầu.

Vì vậy, phát hành công khai đồng nghĩa với một số cam kết:

- Người ngoài tổ chức có thể tải file và đọc metadata phát hành.
- Người tiêu thụ có thể dựa vào GAV để xây dựng ứng dụng mà không cần truy cập source repository nội bộ.
- Tên artifact, API công khai và quy tắc tương thích cần được duy trì qua các phiên bản.
- Nội dung của một release đã công bố phải được coi là bất biến; khi cần sửa, phát hành version mới.
- Nhà phát hành phải có quyền phân phối nội dung, metadata và các thành phần đi kèm.

**Phân phối công khai không đồng nghĩa với cấp phép tự do sử dụng.** Maven Central là kho công khai để tải thành phần; quyền sao chép, sửa đổi, phân phối lại và sử dụng thương mại vẫn phụ thuộc giấy phép, hợp đồng và quyền sở hữu trí tuệ áp dụng cho artifact đó.

## 2. Xác định người dùng và cách họ sẽ tích hợp

Trước khi chọn file để phát hành, hãy mô tả người tiêu thụ dự kiến:

| Người tiêu thụ | Nhu cầu | Artifact thường phù hợp |
| --- | --- | --- |
| Ứng dụng Java/Kotlin khác | Gọi API và sử dụng các lớp thư viện | JAR thư viện với POM đầy đủ |
| Nhiều ứng dụng cùng tổ chức | Dùng chung bộ phiên bản dependency | BOM dạng POM |
| Nhiều dự án con cùng tuân theo quy ước build | Kế thừa cấu hình Maven dùng chung | Parent POM |
| Dự án cần mở rộng quy trình build | Thêm goal hoặc hành vi build | Maven plugin; hoặc plugin Gradle theo kênh phân phối phù hợp |
| Người vận hành chạy một công cụ | Thực thi chương trình qua CLI hoặc package cài đặt | Gói ứng dụng, distribution ZIP hoặc container; chỉ phát hành Maven artifact nếu có trường hợp tiêu thụ rõ ràng |
| Module nội bộ của cùng một ứng dụng | Chia nhỏ mã để tổ chức source/build | Có thể giữ nội bộ; không nhất thiết công bố từng module |
| Nhóm kiểm thử hoặc ví dụ | Tái sử dụng fixture, sample, dữ liệu test | Thường giữ trong source/test hoặc repository nội bộ |

Hãy trả lời ba câu hỏi trước khi chọn artifact:

1. **Ai sẽ phụ thuộc vào nó?** Một ứng dụng độc lập, nhiều nhóm trong tổ chức hay chỉ module khác trong cùng repository?
2. **Họ sẽ dùng nó bằng cách nào?** Import API, import BOM, kế thừa parent POM, chạy plugin hay cài ứng dụng?
3. **Họ có thể sử dụng mà không cần tài nguyên nội bộ không?** Nếu phải truy cập source private, file cấu hình nội bộ, máy chủ của công ty hoặc credential bí mật thì artifact chưa sẵn sàng để phân phối công khai.

Nếu chưa có người tiêu thụ bên ngoài và chưa có nhu cầu tích hợp qua GAV, việc publish từng module có thể làm tăng chi phí duy trì mà không đem lại giá trị.

## 3. Phân biệt các loại artifact thường gặp

Maven có thể quản lý nhiều loại artifact. Hãy chọn loại dựa trên cách người tiêu thụ cần dùng, không dựa vào việc build hiện đang tạo ra file gì.

| Loại | Nội dung và cách tiêu thụ | Khi nào phù hợp |
| --- | --- | --- |
| **Library JAR** | Bytecode, tài nguyên và API mà ứng dụng khác đưa vào compile/runtime classpath | Có chức năng tái sử dụng và giao diện công khai đủ rõ |
| **API JAR** | Các kiểu công khai và hợp đồng mà implementation thực thi | Khi muốn tách hợp đồng API khỏi implementation hoặc có nhiều implementation |
| **Implementation JAR** | Mã triển khai một API hoặc chức năng cụ thể | Khi người dùng cần lựa chọn implementation hoặc module này có giá trị độc lập |
| **BOM** (`packaging=pom`) | Quản lý phiên bản một nhóm dependency qua `dependencyManagement` | Khi nhiều dự án cần thống nhất phiên bản thư viện |
| **Parent POM** (`packaging=pom`) | Cung cấp cấu hình và quy ước build để POM con kế thừa | Khi các dự án tiêu thụ thực sự dùng Maven inheritance |
| **Maven plugin** | Plugin cung cấp goal/mojo cho lifecycle hoặc quy trình Maven | Khi người dùng cần tích hợp chức năng vào Maven build |
| **Gradle plugin** | Plugin mở rộng cấu hình hoặc tác vụ Gradle | Khi có use case plugin Gradle; xác định rõ kênh phân phối và metadata plugin |
| **Executable JAR / application package** | Chương trình có entry point để chạy | Thường cần một kênh phân phối ứng dụng; chỉ dùng GAV khi người tiêu thụ thực sự cần lấy nó như dependency |
| **Sources JAR / Javadoc JAR** | Source và tài liệu API đi kèm artifact chính | Thành phần bổ trợ cho việc đọc mã, IDE navigation và tra cứu API |

### Library JAR

Đây là lựa chọn tự nhiên khi dự án cung cấp các lớp mà ứng dụng khác sẽ gọi. Ví dụ, thư viện chuyển đổi JSON có thể công bố:

```text
com.acme.platform:json-codec:1.2.0
```

Người tiêu thụ khai báo dependency rồi import API:

```kotlin
dependencies {
    implementation("com.acme.platform:json-codec:1.2.0")
}
```

Artifact cần chứa lớp và tài nguyên cần thiết để sử dụng; POM phải mô tả đúng dependency để ứng dụng nhận được những thành phần runtime cần thiết.

### BOM và parent POM

BOM không phải thư viện chứa bytecode để import. Nó là artifact dạng POM, thường được import vào `dependencyManagement` để quản lý version:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>1.2.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Sau đó dự án tiêu thụ có thể khai báo các dependency do BOM quản lý mà không lặp lại version tại từng dòng. Chỉ phát hành BOM khi nhóm artifact có quan hệ phiên bản và có nhu cầu quản lý chung thực sự.

Parent POM giải quyết một vấn đề khác: kế thừa cấu hình Maven như properties, plugin management và dependency management. Không dùng BOM thay cho parent POM hoặc ngược lại nếu nhu cầu thực tế khác nhau.

### Plugin và ứng dụng thực thi

Maven plugin là thành phần build-time, thường có packaging `maven-plugin` và metadata tương ứng. Plugin Gradle có cơ chế plugin resolution và marker artifact riêng; cần chọn kênh phân phối mà người dùng sẽ cấu hình để áp dụng plugin.

Ứng dụng thực thi thường được phân phối qua container, installer, archive hoặc hệ thống phát hành ứng dụng. Đóng gói nó thành JAR và đưa lên Maven Central không tự động biến nó thành thư viện phù hợp để ứng dụng khác thêm vào `implementation`. Chỉ nên phát hành như Maven artifact nếu có nhu cầu rõ ràng, ví dụ công cụ được gọi như dependency, API nhúng hoặc một gói dùng trong build pipeline.

## 4. Chọn ranh giới artifact trong dự án nhiều module

Một repository có thể chứa nhiều module nhưng không có nghĩa mỗi module đều cần GAV công khai. Hãy xem module nào là đơn vị mà người tiêu thụ có thể hiểu, tải, nâng cấp và hỗ trợ độc lập.

Ví dụ một dự án giả định:

```text
json-platform/
├── json-api/
├── json-core/
├── json-jackson/
├── json-test-fixtures/
├── json-bom/
├── json-samples/
└── integration-tests/
```

Có thể phân loại như sau:

| Module | Quyết định ban đầu | Lý do |
| --- | --- | --- |
| `json-api` | Có thể publish | API ổn định, có giá trị cho người triển khai hoặc implementation khác |
| `json-core` | Publish nếu là đơn vị tiêu thụ độc lập | Chứa logic chính và có thể khai báo dependency công khai |
| `json-jackson` | Publish nếu người dùng cần adapter riêng | Tích hợp Jackson là chức năng tùy chọn có thể nâng cấp độc lập |
| `json-test-fixtures` | Thường không publish công khai | Chứa fixture phục vụ kiểm thử, không phải API runtime phổ thông |
| `json-bom` | Publish nếu quản lý version cho các module phát hành | Cho phép consumer đồng bộ version trong hệ sinh thái |
| `json-samples` | Thường không publish như thư viện | Ví dụ phục vụ học tập, demo và kiểm thử thủ công |
| `integration-tests` | Không publish | Chứa kịch bản kiểm thử, môi trường và dữ liệu test |

Đây chỉ là phương án khởi đầu. Nếu `json-core` không thể dùng độc lập, không có API công khai hoặc chỉ là implementation detail của `json-api`, có thể đóng gói nó cùng artifact khác. Nếu adapter có API riêng và người dùng muốn chọn nó độc lập, tách artifact có thể hợp lý.

### Bốn nguyên tắc chọn ranh giới

1. **Độc lập về tiêu thụ:** Người dùng có thể thêm artifact và sử dụng mà không cần clone repository hoặc build module nội bộ khác.
2. **Độc lập về phiên bản:** Thành phần có lý do để phát hành hoặc thay đổi phiên bản riêng; nếu luôn thay đổi cùng nhau, một artifact tổng hợp có thể đơn giản hơn.
3. **Ranh giới API rõ:** Phân biệt API được hỗ trợ với package nội bộ, class phục vụ test và chi tiết implementation.
4. **Dependency khai báo đầy đủ:** Artifact phải mô tả đúng dependency trực tiếp và bắc cầu; không dựa vào thứ tự build hoặc JAR có sẵn trên máy phát triển.

Sơ đồ quyết định ở mức module:

```mermaid
flowchart TD
    A["Một module/file được tạo ra"] --> B{"Có người tiêu thụ độc lập?"}
    B -->|Không| X["Giữ nội bộ hoặc đóng gói cùng module khác"]
    B -->|Có| C{"Là API, thư viện, BOM, parent hay plugin có mục đích rõ?"}
    C -->|Không| Y["Chọn kênh phân phối khác hoặc thiết kế lại"]
    C -->|Có| D{"Có quyền phân phối công khai và không chứa dữ liệu bí mật?"}
    D -->|Không| Z["Dùng repository riêng hoặc giữ nội bộ"]
    D -->|Có| E{"Metadata, dependency, build và hỗ trợ đã sẵn sàng?"}
    E -->|Không| Q["Hoàn thiện trước khi phát hành"]
    E -->|Có| R["Đưa vào danh sách artifact release"]
```

## 5. Đánh giá API và trải nghiệm của người tiêu thụ

Một thư viện công khai cần có giao diện mà người ngoài tổ chức có thể sử dụng mà không dựa vào chi tiết nội bộ.

Ví dụ API:

```java
package com.acme.json;

public interface JsonCodec {
    String encode(Object value);

    <T> T decode(String json, Class<T> type);
}
```

Một consumer cần biết:

- Tên package và lớp công khai nào có thể import?
- Tham số, giá trị trả về, exception và nullability được quy định ra sao?
- Có cần khởi tạo qua constructor, factory, dependency injection hay builder?
- API có phụ thuộc vào framework hoặc phiên bản runtime cụ thể không?
- Có thể thay implementation mà không sửa mã người tiêu thụ không?
- Cách xử lý lỗi và giới hạn dữ liệu có được tài liệu hóa không?

Không nên để package nội bộ hoặc class implementation trở thành hợp đồng công khai một cách tình cờ. Trong Java, từ khóa `public`, `protected`, package và module visibility đều góp phần tạo bề mặt API. Nếu cần đánh giá API giữa các phiên bản, hãy dùng công cụ kiểm tra binary/source compatibility phù hợp với hệ sinh thái.

**API công khai càng rộng thì chi phí duy trì càng cao.** Trước khi phát hành, xác định những kiểu nào là public API, những kiểu nào chỉ là implementation detail và quy tắc deprecation khi cần thay đổi.

### Kiểm tra khả năng sử dụng độc lập

Tạo một dự án consumer thử nghiệm, khai báo đúng GAV và chỉ dùng repository công khai dự kiến. Kiểm tra:

1. Dependency có phân giải được không?
2. Mã nguồn có import và compile được không?
3. Các tính năng cần thiết có chạy ở runtime không?
4. Dependency bắc cầu có được khai báo đầy đủ không?
5. Người dùng có cần biến môi trường, file cấu hình hoặc service nội bộ không được công bố không?

Nếu consumer chỉ chạy khi dự án thư viện đã được build trước trong cùng workspace, artifact có thể đang dựa vào cấu hình hoặc output nội bộ mà POM chưa mô tả đầy đủ.

## 6. Kiểm tra dependency và khả năng phân phối

Một artifact công khai không nên phụ thuộc vào một file JAR riêng chỉ có trong máy của nhóm phát triển. Mọi dependency cần được mô tả rõ trong metadata và có nguồn tải phù hợp với người tiêu thụ.

Kiểm tra từng dependency:

| Câu hỏi | Ý nghĩa đối với artifact |
| --- | --- |
| Dependency có tồn tại trong repository công khai mà consumer sử dụng không? | Consumer có thể phân giải dependency bắc cầu |
| Dependency có license cho phép phân phối theo cách dự kiến không? | Tránh đưa thành phần bị giới hạn vào gói công khai |
| Version có tương thích với runtime và các dependency khác không? | Hạn chế xung đột compile/runtime |
| Có thể đánh dấu `optional` hoặc tách thành adapter riêng không? | Giảm dependency không cần thiết cho người dùng |
| Có cần dependency riêng cho compile, runtime hay test không? | Tránh đưa test framework vào runtime của consumer |
| Có repository nội bộ hoặc URL không truy cập công khai trong POM không? | Người dùng ngoài tổ chức có thể không tải được dependency |

Ví dụ, một thư viện core có thể không cần kéo framework web vào mọi ứng dụng. Nếu tích hợp web là tùy chọn, tách adapter thành artifact riêng hoặc thiết kế dependency optional có thể giảm tải cho consumer.

Tránh khai báo repository riêng trong POM của thư viện nếu mục tiêu là phân phối công khai. Sonatype khuyến nghị đưa các thành phần cần thiết lên Central thay vì yêu cầu consumer phải cấu hình repository bổ sung cho dependency của artifact. Nếu một dependency không thể phân phối công khai do license hoặc chính sách, cần cân nhắc giữ artifact phụ thuộc đó ở kênh riêng và mô tả rõ giới hạn; không giả định consumer có quyền truy cập.

## 7. Quyền phân phối, license và sở hữu trí tuệ

Đây là cổng kiểm tra bắt buộc trước khi công bố. Việc source code nằm trong repository của tổ chức không tự động có nghĩa tổ chức được quyền công khai toàn bộ nội dung.

Hãy kiểm tra:

- **License của dự án:** giấy phép có cho phép công bố và phân phối lại mã nguồn/nhị phân theo cách dự kiến không?
- **Quyền tác giả và đóng góp:** các phần mã do nhân viên, nhà thầu, đối tác hoặc cộng đồng đóng góp đã có quyền cấp phép phù hợp chưa?
- **Third-party code:** thư viện được copy, fork, shade hoặc bundle có điều khoản phân phối tương thích không?
- **Tài sản thương hiệu:** tên sản phẩm, logo, tên tổ chức hoặc nhãn hiệu của bên thứ ba có được dùng trong artifact và tài liệu không?
- **Patent và điều khoản bổ sung:** license hoặc hợp đồng có ngoại lệ, nghĩa vụ thông báo hay hạn chế nào cần xử lý không?
- **Nội dung trong sources JAR:** file nguồn được đóng gói có chứa code không được phép công bố không?

Khai báo license trong POM là metadata cho người tiêu thụ, không thay thế việc kiểm tra quyền phân phối. Có thể tham khảo danh sách định danh chuẩn của SPDX để ghi nhận license một cách nhất quán, nhưng không tự gán một SPDX ID nếu chưa xác định đúng license và exception áp dụng.

Nếu quyền phân phối chưa rõ, chưa công bố artifact. Hãy yêu cầu bộ phận có thẩm quyền xác minh quyền và lựa chọn repository riêng khi thành phần chỉ được phép dùng nội bộ.

## 8. Bảo mật và dữ liệu: những gì không được đưa vào artifact công khai

JAR, POM, source archive, Javadoc, ZIP và file đính kèm đều có thể bị tải xuống và lưu trữ lâu dài. Trước khi publish, kiểm tra cả nội dung chính lẫn metadata và file phụ.

Không đóng gói:

- Token, API key, mật khẩu, private key, certificate riêng hoặc credential của CI/CD.
- File cấu hình có endpoint nội bộ, tên máy chủ, tài khoản dịch vụ hoặc thông tin môi trường sản xuất.
- Dữ liệu khách hàng, dữ liệu cá nhân, log, dump cơ sở dữ liệu hoặc dữ liệu test lấy từ hệ thống thật.
- Source code, tài liệu, schema hoặc binary thuộc dự án khác mà chưa được phép công khai.
- File build tạm, debug dump, crash report, cấu hình IDE cá nhân và dữ liệu không cần cho consumer.

Một số lỗi có thể không xuất hiện trong JAR chính nhưng vẫn nằm trong `-sources.jar`, `-javadoc.jar`, ZIP phân phối hoặc POM. Hãy kiểm tra toàn bộ file dự định upload, không chỉ file có đuôi `.jar`.

Có thể dùng công cụ secret scanning, SCA, kiểm tra license và quét lỗ hổng trong pipeline. Kết quả công cụ là bằng chứng hỗ trợ; vẫn cần xác định phạm vi scan, false positive và quy trình xử lý phát hiện.

## 9. Chọn GAV, packaging và version phù hợp

Sau khi xác định artifact có giá trị và được phép phát hành, hãy đặt định danh ổn định:

```text
groupId    = com.acme.platform
artifactId = json-codec
version    = 1.2.0
packaging  = jar
```

- `groupId` nằm trong namespace mà nhà phát hành có quyền sử dụng.
- `artifactId` mô tả thành phần cụ thể, không phụ thuộc tên thư mục build tạm.
- `version` biểu thị bản phát hành và tuân theo chính sách versioning của dự án.
- `packaging` mô tả loại artifact chính; Maven mặc định `jar` nếu không khai báo packaging.

Các trường hợp khác:

```xml
<!-- BOM -->
<packaging>pom</packaging>

<!-- Maven plugin -->
<packaging>maven-plugin</packaging>
```

BOM và parent POM dùng packaging `pom` vì nội dung chính là metadata/configuration. Chúng không cần JAR chứa bytecode như thư viện thông thường. Các loại packaging khác phải phù hợp với consumer và lifecycle của Maven.

### Version là một phần hợp đồng

Một release trên Central được coi là bất biến. Không dùng lại cùng GAV để thay file sau khi đã công bố. Khi cần sửa lỗi hoặc bổ sung API, phát hành version mới.

Semantic Versioning (`MAJOR.MINOR.PATCH`) là quy ước hữu ích khi dự án có API công khai:

- **MAJOR:** thay đổi không tương thích theo hợp đồng versioning của dự án.
- **MINOR:** bổ sung tính năng tương thích ngược.
- **PATCH:** sửa lỗi tương thích ngược.

Không phải mọi dự án đều có thể áp dụng SemVer một cách máy móc; hãy định nghĩa rõ phạm vi API được bảo đảm và cách xử lý thay đổi. Với Maven Central, version release không kết thúc bằng `-SNAPSHOT`; snapshot dành cho phát triển ở repository phù hợp khác.

## 10. POM và các file đi kèm: chuẩn bị đúng nhu cầu

POM là metadata quan trọng để Maven và các công cụ tương thích hiểu artifact. Tối thiểu, POM phát hành cần có GAV và các trường mô tả dự án theo yêu cầu của Central. Ví dụ minh họa:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>json-codec</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <name>Acme JSON Codec</name>
    <description>Thư viện mã hóa và giải mã JSON cho JVM.</description>
    <url>https://example.org/json-codec</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0</url>
        </license>
    </licenses>

    <developers>
        <developer>
            <name>Acme Platform Team</name>
            <organization>Acme</organization>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://example.org/acme/json-codec.git</connection>
        <url>https://example.org/acme/json-codec</url>
    </scm>
</project>
```

Thông tin `example.org` là dữ liệu giả định. Hãy thay bằng thông tin dự án thực tế và kiểm tra rằng metadata không tiết lộ URL hoặc thông tin nội bộ không dành cho công chúng. Nếu SCM private, tài liệu Sonatype cho phép khai báo thông tin SCM không truy cập công khai; điều đó không có nghĩa source code phải được mở công khai.

Đối với artifact có packaging khác `pom`, yêu cầu Central hiện hành bao gồm JAR chứa source và Javadoc tương ứng với artifact chính. Theo tài liệu Requirements của Sonatype, mỗi file được triển khai cần checksum `.md5` và `.sha1`; `.sha256` và `.sha512` được hỗ trợ thêm. Mỗi file được triển khai cũng cần chữ ký GPG/PGP tương ứng dạng `.asc`. File chữ ký và file checksum không cần tạo thêm chữ ký/checksum theo cùng quy tắc này. Cấu hình build phải sinh đúng file, ký đúng file và kiểm tra bundle trước khi upload. Hãy xem tài liệu Requirements của Sonatype tại thời điểm release vì yêu cầu có thể được cập nhật.

**Không tạo artifact phụ chỉ để làm số lượng file tăng lên.** Mỗi classifier hoặc archive cần có mục đích: source để đọc mã, Javadoc để tra API, test fixture để hỗ trợ một trường hợp tiêu thụ đã xác định. Review toàn bộ bundle và loại file trùng lặp hoặc không cần thiết.

## 11. Đánh giá độ trưởng thành và khả năng duy trì

Một artifact có thể compile được nhưng chưa chắc sẵn sàng cho người dùng bên ngoài. Đánh giá các khía cạnh sau:

| Khía cạnh | Câu hỏi đánh giá | Dấu hiệu chưa sẵn sàng |
| --- | --- | --- |
| Chất lượng chức năng | Test có bao phủ hành vi quan trọng và lỗi biên không? | Build chỉ thành công nhưng không có test đáng tin |
| API | Tên, kiểu, exception, thread-safety và hành vi có được tài liệu hóa không? | API thay đổi tùy tiện, phụ thuộc class nội bộ |
| Tương thích | Có kiểm tra binary/source compatibility và runtime được hỗ trợ không? | Không biết nâng cấp có phá consumer hay không |
| Dependency | POM khai báo đúng dependency compile/runtime và version không? | Chỉ chạy được khi dùng local repository hoặc classpath ngầm |
| Tài liệu | Có hướng dẫn cài đặt, ví dụ và ghi chú thay đổi không? | Người dùng không biết cách khởi tạo hoặc xử lý lỗi |
| Bảo trì | Có người chịu trách nhiệm issue, CVE và release không? | Không có owner hoặc kế hoạch hỗ trợ |
| Build | Có thể tái lập từ source/tag và toolchain đã xác định không? | Phụ thuộc file local hoặc thủ công không được ghi lại |
| Nguồn gốc | Có thể liên hệ artifact với source revision và release tương ứng không? | Không biết JAR được tạo từ commit nào |

Không có một con số coverage hay số lượng người dùng chung nào bảo đảm thư viện đã đủ trưởng thành. Quyết định nên dựa trên mức rủi ro và cam kết hỗ trợ phù hợp với đối tượng tiêu thụ.

Nếu thư viện còn thử nghiệm, API thay đổi liên tục hoặc không có người bảo trì, có thể giữ trong repository nội bộ hoặc phát hành theo kênh thử nghiệm có kiểm soát. Đừng quảng bá một artifact là stable nếu dự án chưa định nghĩa điều đó.

## 12. Khi nào chọn repository riêng thay vì Maven Central?

Maven Central phù hợp với thành phần mà tổ chức muốn phân phối công khai cho cộng đồng hoặc khách hàng theo điều khoản rõ ràng. Repository riêng phù hợp với artifact chỉ dành cho nhân viên, đối tác hoặc môi trường có quyền truy cập được kiểm soát.

| Điều kiện | Kênh phù hợp hơn |
| --- | --- |
| Thư viện có giá trị dùng chung, quyền phân phối công khai đã rõ | Maven Central |
| SDK thương mại chỉ cấp cho khách hàng có hợp đồng hoặc credential | Private Maven repository hoặc kênh phân phối được kiểm soát |
| Module chứa thuật toán, dữ liệu hoặc cấu hình mật thuộc tổ chức | Repository nội bộ; rà soát trước khi tách phần có thể công khai |
| Build plugin dùng trong hệ thống nội bộ | Plugin repository riêng hoặc kênh nội bộ |
| Artifact thử nghiệm, snapshot, build chưa được phê duyệt | Repository snapshot/CI riêng |
| JAR của bên thứ ba có license không cho phép phân phối lại | Không đưa lên Central; xử lý theo license và chính sách pháp lý |

Một artifact có thể có cả phiên bản public và private nếu chúng thực sự là các sản phẩm/biến thể có định danh và quyền phân phối rõ ràng. Không dùng cùng GAV cho nội dung khác nhau tùy môi trường; điều đó làm mất khả năng tái lập và khiến consumer không biết mình đang tải binary nào.

## 13. Ví dụ quyết định cho một dự án giả định

Một nhóm phát triển nền tảng thanh toán có repository:

```text
payment-platform/
├── payment-api/
├── payment-core/
├── payment-spring-boot/
├── payment-admin-app/
├── payment-internal-config/
├── payment-test-fixtures/
└── payment-bom/
```

Đánh giá ban đầu:

| Module | Quyết định | Điều kiện cần xác minh |
| --- | --- | --- |
| `payment-api` | Ứng viên public | API ổn định, không lộ mô hình dữ liệu nội bộ và quyền công bố đã được duyệt |
| `payment-core` | Ứng viên public nếu độc lập | Dependency bắc cầu đầy đủ, không chứa khóa hoặc endpoint riêng |
| `payment-spring-boot` | Ứng viên public | Tương thích các phiên bản Spring Boot được hỗ trợ, dependency optional hợp lý |
| `payment-admin-app` | Không publish như library mặc định | Phân phối ứng dụng qua container/installer và kiểm soát cấu hình vận hành |
| `payment-internal-config` | Giữ private | Có thể chứa thông tin môi trường, endpoint và quy tắc triển khai nội bộ |
| `payment-test-fixtures` | Giữ trong test hoặc repository riêng | Chỉ công bố nếu có nhu cầu test integration bên ngoài và dữ liệu hoàn toàn an toàn |
| `payment-bom` | Ứng viên public | Chỉ quản lý các module thực sự được phát hành và version đã được kiểm thử cùng nhau |

Sau khi quyết định, nhóm có thể xây dựng GAV cho các artifact public, chuẩn bị POM và các file phụ, kiểm tra license/secret, rồi chạy consumer test trước khi đưa release vào Central. Các module private tiếp tục được phân phối qua repository nội bộ.

Đây là ví dụ thiết kế, không phải lời khuyên rằng mọi dự án payment đều nên công khai mã nguồn. Quyền phân phối và bảo mật phải được xác minh theo nội dung thực tế của tổ chức.

## 14. Checklist quyết định trước khi đưa artifact vào release

Đánh dấu từng mục sau khi có bằng chứng:

- [ ] Xác định được người tiêu thụ và cách họ tích hợp artifact.
- [ ] Artifact là một đơn vị có mục đích rõ: library, BOM, parent POM, plugin hoặc gói ứng dụng.
- [ ] Ranh giới module không làm lộ implementation/test/internal module ngoài ý muốn.
- [ ] GAV thuộc namespace có quyền sử dụng và không xung đột với artifact hiện có của dự án.
- [ ] Version là release cụ thể, không phải snapshot; chính sách tương thích được xác định.
- [ ] API công khai và hành vi runtime có tài liệu, test và quy tắc hỗ trợ.
- [ ] POM mô tả đúng metadata và dependency; consumer không cần repository private ngoài dự kiến.
- [ ] License và quyền sở hữu trí tuệ cho phép phân phối tất cả file trong bundle.
- [ ] JAR, source, Javadoc và file phụ không chứa secret, dữ liệu cá nhân hoặc tài sản chưa được phép công khai.
- [ ] Dependency được kiểm tra về nguồn, version, license và rủi ro bảo mật.
- [ ] Có người chịu trách nhiệm duy trì, xử lý issue và phát hành version tiếp theo.
- [ ] Bundle được xem xét trước khi upload; chữ ký/checksum và các yêu cầu Central hiện hành được đáp ứng.
- [ ] Dự án consumer độc lập có thể tải đúng GAV, compile và chạy test theo hướng dẫn.

**Quy tắc dừng:** nếu chưa xác nhận được quyền phân phối, phát hiện secret/dữ liệu nhạy cảm, hoặc artifact chỉ hoạt động khi dựa vào tài nguyên nội bộ không thể công khai, chưa đưa artifact đó vào release công khai.

## Tài liệu tham khảo chính thức

- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): metadata POM, tọa độ, license, developers, SCM, source/Javadoc, checksum và chữ ký.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): chuẩn bị bundle và tích hợp quy trình phát hành Maven.
- [Sonatype Central — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/): review artifact được tạo và loại file phát hành không cần thiết.
- [Apache Maven — Maven Artifacts](https://maven.apache.org/repositories/artifacts.html): định nghĩa artifact và tọa độ.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): packaging, dependency và cấu trúc POM.
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): metadata và cấu trúc POM cơ bản.
- [SPDX — License List](https://spdx.org/licenses/): định danh license chuẩn và biểu thức license.
- [Sonatype Help — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): metadata, tính bất biến và bảo mật của thành phần trong Central.

