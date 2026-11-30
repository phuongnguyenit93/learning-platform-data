# Kiểm tra POM được sinh thay vì chỉ nhìn cấu hình build đầu vào

Một dự án Maven có thể build thành công nhưng vẫn phát hành một POM không phù hợp với người tiêu thụ. POM nguồn có thể kế thừa từ parent, sử dụng property và profile, hoặc được plugin làm phẳng trước khi publish. Vì thế, nội dung trong `pom.xml` mà lập trình viên đang chỉnh sửa chưa chắc giống hệt POM mà Maven cài vào local repository hoặc gửi lên Maven Central.

Trong chương **POM xuất bản** của module `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL`, việc kiểm tra POM được sinh giúp xác nhận tọa độ, dependency, scope, metadata dự án và các tham chiếu đều đúng với bản phát hành. Mục tiêu là kiểm tra **tệp POM thực tế sẽ được phân phối**, thay vì chỉ đọc cấu hình build đầu vào.

## 1. Phân biệt POM nguồn, effective POM và POM xuất bản

Trong một dự án Maven, có ba khái niệm dễ bị nhầm lẫn:

| Khái niệm | Nguồn hình thành | Dùng để làm gì? | Có chắc là tệp phát hành không? |
| --- | --- | --- | --- |
| **POM nguồn** (`pom.xml`) | File do nhóm phát triển quản lý trong repository mã nguồn. | Khai báo dự án, kế thừa, properties, profiles, dependencies, plugins và cấu hình build. | Không chắc; plugin có thể biến đổi POM trước khi install/deploy. |
| **Effective POM** | Mô hình Maven sau khi hợp nhất POM hiện tại, parent, super POM, properties và profile đang hoạt động. | Giải thích cấu hình Maven thực sự áp dụng cho lần chạy hiện tại. | Không mặc nhiên; đây là mô hình hiệu lực để build, không phải luôn là POM được phân phối. |
| **POM xuất bản** | Tệp POM gắn với artifact được install/deploy hoặc đưa vào bundle phát hành. | Để Maven và công cụ tiêu thụ đọc tọa độ, dependency và metadata của thư viện. | Có; đây là tệp cần kiểm tra trực tiếp trước và sau khi publish. |

Ví dụ, POM nguồn có thể chỉ khai báo:

```xml
<parent>
    <groupId>dev.acme</groupId>
    <artifactId>acme-parent</artifactId>
    <version>5.0.0</version>
</parent>

<artifactId>retry-client</artifactId>

<properties>
    <revision>1.6.0</revision>
</properties>
```

Các trường `groupId` và có thể cả cấu hình version được kế thừa hoặc nội suy từ parent/properties. Người đọc POM nguồn riêng lẻ có thể không thấy đầy đủ mô hình cuối cùng.

**Điểm cần nhớ:** effective POM hữu ích để hiểu Maven build sẽ dùng cấu hình nào; POM xuất bản mới quyết định consumer nhận được dependency và metadata gì. Cần kiểm tra cả hai vì chúng trả lời hai câu hỏi khác nhau.

## 2. Tạo và đọc Effective POM

Maven Help Plugin có thể xuất effective POM ra một file để kiểm tra. Tại thư mục dự án, chạy:

```bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
```

Nếu bản phát hành sử dụng profile `release`, phải kích hoạt profile tương ứng khi tạo effective POM:

```bash
mvn -Prelease help:effective-pom -Doutput=target/effective-pom-release.xml
```

Có thể xem những profile nào đang hoạt động:

```bash
mvn help:active-profiles
```

Và xem danh sách profile được khai báo trong dự án:

```bash
mvn help:all-profiles
```

Kết quả effective POM phản ánh các profile thực sự được kích hoạt trong lần chạy đó. Profile có thể được bật qua `-P`, thuộc tính, JDK, hệ điều hành hoặc `settings.xml`. Một profile chỉ hoạt động trên máy người phát hành có thể làm cấu hình khác đi so với CI hoặc máy consumer; cần ghi nhận rõ môi trường và cách kích hoạt.

Khi cần biết một giá trị cụ thể, có thể dùng Maven Help Plugin để đánh giá expression:

```bash
mvn help:evaluate -Dexpression=project.groupId -q -DforceStdout
mvn help:evaluate -Dexpression=project.artifactId -q -DforceStdout
mvn help:evaluate -Dexpression=project.version -q -DforceStdout
```

Những lệnh này giúp xác nhận tọa độ mà Maven hiểu trong lần chạy hiện tại. Chúng không thay thế việc mở POM xuất bản thực tế.

### Những gì effective POM giúp phát hiện

- `groupId`, `version` được kế thừa từ parent hoặc lấy từ property.
- Dependency được thêm qua profile, parent hoặc dependency management.
- Phiên bản plugin và cấu hình build thực sự có hiệu lực.
- Property đã được nội suy hoặc vẫn còn placeholder.
- Cấu hình repository/profile có thể làm build trên máy phát hành khác CI.

Effective POM thường chứa nhiều cấu hình phục vụ build như plugin, reporting và profile. Không nên lấy toàn bộ file này làm POM phát hành một cách máy móc. POM xuất bản cần phản ánh mô hình dependency và metadata mà người dùng thư viện cần, đồng thời tránh mang theo cấu hình riêng của máy build.

## 3. Tìm đúng POM mà Maven sẽ phân phối

Tệp cần kiểm tra là POM được gắn với artifact ở bước install/deploy hoặc nằm trong bộ tệp phát hành. Cách xác định vị trí phụ thuộc quy trình:

- Sau `mvn install`, kiểm tra POM đã cài trong local repository theo GAV.
- Nếu dự án dùng Flatten Maven Plugin, kiểm tra file flattened mà plugin tạo và cách plugin thay thế POM cho các pha install/deploy.
- Nếu dùng staging hoặc Central Portal, kiểm tra POM nằm trong bundle gửi đi.
- Sau khi phát hành, tải POM theo URL Maven Repository Layout để xác nhận nội dung thực tế consumer nhận được.

Ví dụ GAV:

```text
dev.acme:retry-client:1.6.0
```

Đường dẫn local repository mặc định trên Unix-like:

```text
~/.m2/repository/dev/acme/retry-client/1.6.0/retry-client-1.6.0.pom
```

Trên Windows, đường dẫn mặc định thường bắt đầu từ:

```text
%USERPROFILE%\.m2\repository\dev\acme\retry-client\1.6.0\retry-client-1.6.0.pom
```

Có thể tìm POM theo GAV trong local repository sau khi chạy `mvn install`. Tuy nhiên, local repository có thể đã chứa phiên bản cũ từ lần build trước; cần bảo đảm lần install vừa rồi thực sự tạo/cập nhật artifact và không đọc nhầm bản đã cache.

Đối với Maven Central, URL POM có dạng:

```text
https://repo.maven.apache.org/maven2/dev/acme/retry-client/1.6.0/retry-client-1.6.0.pom
```

Đây là URL minh họa cho GAV giả định. Trước khi release, có thể kiểm tra POM trong staging/bundle; sau khi release, tải từ repository công khai để xác minh nội dung đã phân phối.

### Cẩn thận với Flatten Maven Plugin

Một số dự án dùng `flatten-maven-plugin` để tạo POM đã loại bỏ hoặc chuyển đổi những thành phần không cần cho consumer, ví dụ thông tin kế thừa hoặc cấu hình build nội bộ. Trong trường hợp đó, POM dùng cho install/deploy có thể là file flattened thay cho POM nguồn.

Khi sử dụng plugin này:

1. Đọc cấu hình plugin, bao gồm thời điểm chạy, mode và các thành phần được giữ lại.
2. Chạy lifecycle phát hành trong đúng profile/môi trường dự kiến.
3. Mở POM flattened được tạo ra.
4. Kiểm tra POM trong local repository hoặc staging để xác nhận đúng file đã được phân phối.
5. Không chỉnh sửa thủ công file sinh tự động như một cách sửa lâu dài; cập nhật POM nguồn hoặc cấu hình plugin rồi build lại.

Không phải dự án Maven nào cũng cần flatten POM. Nếu parent POM được công bố công khai và consumer có thể resolve nó, việc giữ quan hệ parent có thể hợp lệ. Điều quan trọng là POM xuất bản phải tự giải quyết được các thông tin cần thiết cho consumer trong môi trường được hỗ trợ.

## 4. Kiểm tra tọa độ, kế thừa và nội suy property

POM xuất bản phải nhận diện chính xác artifact. Đối chiếu các trường:

| Trường | Cần xác minh |
| --- | --- |
| `groupId` | Khớp namespace đã được tổ chức xác minh và tọa độ dự kiến. |
| `artifactId` | Khớp tên artifact mà consumer khai báo. |
| `version` | Là release version cố định, không còn hậu tố `-SNAPSHOT` khi xuất bản lên Maven Central release. |
| `packaging` | Phù hợp với sản phẩm được phát hành, ví dụ `jar` hoặc `pom`. |
| `name`, `description`, `url` | Mô tả đúng dự án và có giá trị hữu ích cho người tiêu thụ. |

Với dự án sử dụng CI-friendly version như `revision`, POM nguồn có thể khai báo:

```xml
<properties>
    <revision>1.6.0</revision>
</properties>

<version>${revision}</version>
```

Giá trị thực tế phải được giải quyết đúng trong quá trình build/release. Nếu POM xuất bản vẫn để placeholder mà consumer không thể giải quyết, việc tải dependency có thể thất bại hoặc tạo ra tọa độ sai.

Một số dự án dùng parent để khai báo version chung. Nếu POM xuất bản tiếp tục tham chiếu parent, consumer phải tải được parent đó từ repository được cấu hình. Trường `relativePath` trong POM chỉ giúp Maven tìm parent trong filesystem của dự án hiện tại; nó không thể thay thế việc công bố parent POM để người dùng bên ngoài resolve được.

**Kiểm tra cả tọa độ và quan hệ parent:** không chỉ xác nhận `project.version` của lần build. Hãy xem `<parent>` trong POM phân phối, vị trí parent artifact và khả năng tải parent trong một consumer độc lập.

## 5. Kiểm tra dependency, scope và dependency management

Đây là phần có ảnh hưởng trực tiếp nhất đến người sử dụng thư viện. POM xuất bản phải mô tả đúng dependency mà consumer cần để compile và runtime.

Ví dụ POM:

```xml
<dependencies>
    <dependency>
        <groupId>dev.acme</groupId>
        <artifactId>retry-api</artifactId>
        <version>1.2.0</version>
        <scope>compile</scope>
    </dependency>

    <dependency>
        <groupId>dev.acme</groupId>
        <artifactId>retry-engine</artifactId>
        <version>2.1.0</version>
        <scope>runtime</scope>
    </dependency>

    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Trong POM xuất bản của thư viện:

- Dependency `compile` thường cần có trên compile và runtime classpath của consumer.
- Dependency `runtime` cần khi chạy, nhưng không phải dependency dùng để compile trực tiếp API của consumer.
- Dependency `test` chỉ dành cho kiểm thử của chính dự án phát hành và không nên truyền sang consumer.
- Dependency `provided` biểu thị môi trường chạy được kỳ vọng cung cấp dependency; cần dùng đúng với hợp đồng triển khai của thư viện.
- Dependency `optional` không được truyền tự động như dependency bắt buộc thông thường; tài liệu cần nói rõ khi tính năng tùy chọn yêu cầu người dùng khai báo thêm.

Nếu dependency cần cho API công khai nhưng bị đặt nhầm thành `runtime` hoặc `optional`, consumer có thể gặp lỗi compile hoặc thiếu lớp lúc chạy. Nếu dependency kiểm thử bị đưa vào `compile`, người dùng sẽ phải resolve thêm những thư viện không cần thiết.

### Dependency management và BOM

`dependencyManagement` trong POM giúp quản lý version/scope mặc định cho các dependency khi chúng được khai báo. Nó không đồng nghĩa mọi dependency được liệt kê trong `dependencyManagement` đều tự động trở thành dependency runtime của thư viện.

Ví dụ một BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.acme</groupId>
            <artifactId>acme-platform-bom</artifactId>
            <version>5.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Consumer import BOM trong `dependencyManagement` để dùng chung phiên bản đã quản lý. Nếu bản phát hành của bạn dựa vào BOM, hãy xác nhận BOM đó đã được công bố và consumer có thể tải được. Tránh để POM xuất bản tham chiếu BOM nội bộ chỉ có trên máy hoặc repository riêng của công ty.

### Exclusions và optional

POM có thể khai báo exclusions để loại một dependency bắc cầu. Cần xác minh chúng có thực sự cần thiết và không vô tình loại lớp runtime mà thư viện cần. Exclusion chỉ tác động đến đường dependency cụ thể, không phải lệnh loại dependency khỏi mọi nhánh trong toàn bộ cây.

Khi POM nguồn sử dụng profile để thêm dependency, hãy xem effective POM trong đúng profile release và POM thực tế đã xuất bản. Dependency chỉ xuất hiện trong profile dev có thể không có ở release; ngược lại, profile release có thể thêm dependency nội bộ ngoài dự kiến.

## 6. Kiểm tra metadata dự án và thông tin không nên xuất bản

POM xuất bản là tài liệu công khai mô tả artifact. Những trường thường cần kiểm tra gồm:

- Tên, mô tả và URL dự án.
- License chính xác của dự án.
- Developer và SCM đúng với repository nguồn.
- Dependency và dependency management cần cho consumer.
- Thông tin issue management hoặc organization nếu dự án sử dụng và có thể công khai.

Ví dụ đoạn metadata:

```xml
<name>Retry Client</name>
<description>Client library for retry-aware operations</description>
<url>https://example.org/retry-client</url>

<licenses>
    <license>
        <name>Apache License, Version 2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
        <distribution>repo</distribution>
    </license>
</licenses>

<scm>
    <connection>scm:git:https://example.org/acme/retry-client.git</connection>
    <url>https://example.org/acme/retry-client</url>
</scm>
```

Các giá trị trên chỉ là ví dụ; không sao chép nếu chúng không phản ánh giấy phép hoặc repository thực tế của dự án.

Đặc biệt rà soát các trường và phần tử có thể mang thông tin môi trường riêng:

| Nội dung | Cách xử lý trong POM công khai |
| --- | --- |
| Repository URL nội bộ trong `<repositories>` | Loại bỏ hoặc thay bằng repository công khai phù hợp; consumer không nên phụ thuộc vào kho không thể truy cập. |
| Credential, password, token | Tuyệt đối không đưa vào POM. Maven credentials phải nằm trong settings/secret store ở môi trường người dùng hoặc CI. |
| Đường dẫn máy cá nhân | Xóa khỏi metadata, plugin config hoặc property được công bố. |
| URL staging/private | Không để thành nguồn dependency bắt buộc của consumer. |
| Thông tin SCM sai hoặc private ngoài chủ đích | Sửa hoặc bỏ theo chính sách công bố của dự án. |
| Profile chỉ dành cho release/build | Không để cấu hình nội bộ không cần thiết lọt vào POM consumer. |

`distributionManagement` thường phục vụ cấu hình nơi dự án phát hành artifact. Nó không phải thông tin dependency mà consumer cần để tải thư viện từ Maven Central. Không nhúng username/password vào trường này; credential publish phải được cung cấp qua Maven settings hoặc secret được bảo vệ trong CI. Hãy kiểm tra POM xuất bản để biết chính xác cấu hình nào đã được giữ lại.

## 7. So sánh POM xuất bản với cấu hình build đầu vào

Một cách kiểm tra có hệ thống là tạo bảng đối chiếu. Không cần hai POM giống từng dòng; cần bảo đảm **ngữ nghĩa dành cho consumer** được bảo toàn.

| Hạng mục | Nguồn đối chiếu | Kết quả mong đợi trong POM xuất bản |
| --- | --- | --- |
| GAV | POM nguồn, parent và CI release property | Tọa độ chính xác, version release cố định. |
| Packaging | Cấu hình dự án và artifact thực tế | Khớp loại artifact; không khai báo JAR nếu chỉ phát hành POM/BOM. |
| Parent | POM nguồn và repository công bố parent | Parent có thể resolve hoặc nội dung cần thiết đã được flatten. |
| Properties | Effective POM và POM xuất bản | Placeholder được xử lý đúng; không còn giá trị môi trường ngoài dự kiến. |
| Dependencies | Effective POM và API/runtime thật | Có dependency cần thiết, đúng version/scope/optional/exclusion. |
| Dependency management | BOM/parent và chính sách version | BOM/parent công khai và consumer có thể resolve. |
| License/SCM/developer | Metadata dự án thực | Chính xác, không còn giá trị mẫu. |
| Repositories | POM nguồn, profile và effective model | Không phụ thuộc repository nội bộ/staging ngoài chủ đích. |
| Build plugin/config | Effective POM và POM phát hành | Chỉ giữ nội dung cần thiết cho consumer; không để lộ cấu hình máy build. |

Một POM xuất bản nhỏ hơn POM nguồn là điều bình thường nếu plugin flatten loại bỏ cấu hình chỉ dành cho build. Ngược lại, POM xuất bản có thể chứa những dependency đã được kế thừa hoặc nội suy mà người đọc không thấy trong file nguồn. Điều quan trọng là giải thích được sự khác biệt và xác nhận kết quả cuối cùng.

### Không nhầm Effective POM với POM consumer

Effective POM có thể chứa các plugin compiler, surefire, javadoc, signing và cấu hình build. Consumer không cần chạy các plugin phát hành của thư viện để sử dụng dependency. Vì vậy:

- Dùng effective POM để hiểu cấu hình Maven áp dụng.
- Dùng POM trong local repository/staging/repository công khai để kiểm tra dữ liệu được phân phối.
- Dùng consumer project độc lập để xác nhận Maven thực sự resolve và dùng artifact được công bố.

## 8. Kiểm tra POM trong một consumer độc lập

POM xuất bản chỉ thực sự được kiểm chứng khi một dự án khác có thể tiêu thụ nó. Hãy tạo consumer nằm ngoài reactor của thư viện và sử dụng GAV release, không khai báo `systemPath` hoặc tham chiếu source module.

Ví dụ dependency:

```xml
<dependency>
    <groupId>dev.acme</groupId>
    <artifactId>retry-client</artifactId>
    <version>1.6.0</version>
</dependency>
```

Trong dự án consumer, chạy:

```bash
mvn -B -ntp dependency:tree -Dincludes=dev.acme:retry-client
mvn -B -ntp clean verify
```

Để tránh artifact cài sẵn che lỗi phát hành, nên chạy trong môi trường CI độc lập với local repository trống và settings rõ ràng. Ví dụ:

```bash
mvn -B -ntp \
  -s settings-clean.xml \
  -gs settings-clean.xml \
  -Dmaven.repo.local=.m2-isolated \
  clean verify
```

Trong đó `settings-clean.xml` tối giản không chứa mirror/repository nội bộ; consumer không khai báo thêm repository riêng. Với shell Windows, dùng lệnh một dòng:

```text
mvn -B -ntp -s settings-clean.xml -gs settings-clean.xml -Dmaven.repo.local=.m2-isolated clean verify
```

Kết quả cần xác nhận:

1. POM đúng GAV tải được từ repository dự kiến.
2. Dependency bắc cầu trong POM được resolve, không trỏ đến artifact nội bộ.
3. Consumer compile được API và test gọi được chức năng đại diện.
4. Dependency tree phản ánh version và scope mong muốn.
5. Không cần JAR cài thủ công hay file từ workspace người phát hành.

Nếu build thất bại, phân loại lỗi trước khi sửa: POM sai tọa độ, parent/BOM không thể tải, dependency thiếu, version conflict, artifact chưa đồng bộ hay môi trường mạng/repository bị cấu hình khác.

## 9. Đưa việc kiểm tra POM vào CI/CD

Một quy trình release có thể tổ chức theo thứ tự sau:

```mermaid
flowchart TD
    A[Checkout source và chọn release version] --> B[Kích hoạt profile phát hành]
    B --> C[Tạo Effective POM]
    C --> D[Build và tạo artifact]
    D --> E[Thu POM sẽ được publish]
    E --> F[Kiểm tra GAV, parent, dependencies và metadata]
    F --> G{POM đạt yêu cầu?}
    G -- Không --> H[Sửa source/plugin/profile và build lại]
    G -- Có --> I[Consumer smoke test trên repository sạch]
    I --> J{Consumer resolve và test thành công?}
    J -- Không --> H
    J -- Có --> K[Ký đúng bundle cuối cùng]
    K --> L[Đưa lên staging/release]
    L --> M[Đọc lại POM công khai và xác minh]
```

Trong CI, nên lưu cùng một bộ bằng chứng:

- Commit nguồn và version release.
- Profile, JDK, Maven và tham số build.
- Effective POM phục vụ điều tra.
- POM thực tế nằm trong bundle/staging.
- Danh sách dependency đã resolve và kết quả consumer test.
- Checksum của artifact trước khi ký và kết quả xác minh sau khi tải từ repository đích.

Nếu dùng plugin tạo POM đã flatten, bước kiểm tra phải đọc **file flattened thực tế**, không chỉ file effective POM. Nếu dùng Central Portal, kiểm tra tệp POM trong bundle upload và sau khi release có thể tải POM từ Maven Central. Không kết luận phát hành thành công chỉ từ việc lệnh upload kết thúc không lỗi.

## 10. Bài thực hành: phát hiện POM xuất bản sai

Một dự án có POM nguồn:

```xml
<parent>
    <groupId>dev.acme</groupId>
    <artifactId>company-parent</artifactId>
    <version>4.2.0</version>
</parent>

<artifactId>report-client</artifactId>

<properties>
    <revision>2.5.0</revision>
</properties>

<dependencies>
    <dependency>
        <groupId>dev.acme</groupId>
        <artifactId>report-api</artifactId>
        <version>1.4.0</version>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

POM trong bundle phát hành lại có các nội dung:

```xml
<groupId>dev.acme</groupId>
<artifactId>report-client</artifactId>
<version>2.5.0</version>

<repositories>
    <repository>
        <id>company-snapshots</id>
        <url>https://repo.internal.example/snapshots</url>
    </repository>
</repositories>

<dependencies>
    <dependency>
        <groupId>dev.acme</groupId>
        <artifactId>report-api</artifactId>
        <version>1.4.0</version>
        <scope>compile</scope>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>compile</scope>
    </dependency>
</dependencies>
```

**Câu hỏi:**

1. Tọa độ GAV trong POM xuất bản có phù hợp với POM nguồn và release version không?
2. Dependency JUnit có vấn đề gì với consumer?
3. Repository `company-snapshots` có phù hợp trong POM thư viện công khai không?
4. Nên kiểm tra file nào để hiểu vì sao POM được biến đổi?
5. Bài test nào chứng minh POM đã sửa dùng được từ môi trường bên ngoài?

**Hướng giải:**

1. GAV `dev.acme:report-client:2.5.0` khớp với parent/group và property revision như ví dụ, nhưng vẫn cần xác nhận version thực tế trong lần build release.
2. JUnit vốn chỉ phục vụ test của dự án phát hành. Đưa nó vào scope `compile` khiến consumer phải tải dependency không cần thiết và có thể gây xung đột.
3. Không nên để POM công khai yêu cầu consumer truy cập repository snapshot nội bộ. Cần kiểm tra profile hoặc plugin đã thêm repository này và loại bỏ cấu hình riêng khỏi POM phát hành.
4. So sánh POM nguồn, effective POM trong profile release, cấu hình Flatten Maven Plugin (nếu có) và POM trong bundle. Xác định chính xác bước nào đã đổi scope hoặc thêm repository.
5. Tạo consumer độc lập, dùng local repository trống, chỉ cấu hình Maven Central, khai báo GAV release, chạy dependency tree và test gọi API thật. Kết quả phải không phụ thuộc company repository hoặc artifact cài thủ công.

## 11. Tiêu chí chấp nhận POM trước khi phát hành

| Hạng mục | Điều kiện đạt |
| --- | --- |
| GAV và packaging | Đúng namespace, artifact, release version và loại gói. |
| Parent/property | Parent có thể resolve hoặc đã được xử lý đúng; version/property không để lại placeholder lỗi. |
| Dependencies | Đúng compile/runtime/provided/optional/exclusions; không đưa test dependency sang consumer. |
| BOM/dependency management | BOM và parent cần thiết đã được công bố và truy cập được. |
| Metadata dự án | License, SCM, developer, tên, mô tả và URL chính xác. |
| Repository | Không có URL staging/snapshot/nội bộ ngoài chủ đích trong POM công khai. |
| Credential | Không có token, password, private key hoặc đường dẫn chứa bí mật. |
| POM thực tế | Đã kiểm tra tệp nằm trong bundle/staging hoặc local repository sau lifecycle phát hành. |
| Consumer | Dự án ngoài reactor resolve được dependency và chạy test từ repository dự kiến. |
| Bằng chứng | Lưu effective POM, POM xuất bản, log, GAV, checksum và kết quả consumer test. |

Một POM xuất bản tốt là hợp đồng tiêu thụ của thư viện. Nó mô tả đúng artifact, dependency và thông tin dự án để Maven có thể giải quyết thư viện ở môi trường khác. Bằng cách kiểm tra POM nguồn, effective POM và đặc biệt là POM thực tế được phân phối, nhóm phát hành có thể phát hiện sai lệch trước khi release trở thành dependency của người dùng.
