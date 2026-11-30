# Phân biệt yêu cầu cho thành phần JAR với thành phần packaging pom

Trong Maven, trường `<packaging>` quyết định loại artifact chính mà một project tạo ra và các goal mặc định được gắn vào vòng đời build. Hai kiểu thường gặp khi chuẩn bị phát hành lên Maven Central là **`jar`** và **`pom`**. Project có packaging `jar` tạo thư viện bytecode để ứng dụng khác sử dụng; project có packaging `pom` phát hành chính tệp POM, thường để chia sẻ cấu hình, điều phối nhiều module hoặc quản lý phiên bản dependency.

Hai loại project đều có tọa độ GAV và đều có thể được cài đặt hoặc deploy như artifact Maven, nhưng bộ đầu ra và các kiểm tra cần thiết khác nhau. Nếu áp yêu cầu JAR cho POM-only artifact, nhóm có thể cố tạo một JAR rỗng không có ý nghĩa. Ngược lại, nếu coi một thư viện JAR như POM-only artifact, consumer sẽ không có bytecode để biên dịch và chạy.

Bài học thuộc phần **Gói triển khai** trong quy trình sử dụng và xuất bản thư viện JVM. Sau bài học, bạn có thể:

- Nhận diện artifact chính và lifecycle tương ứng với `jar` hoặc `pom`.
- Xác định khi nào cần JAR chính, sources JAR, Javadoc JAR và khi nào chỉ cần POM.
- Chuẩn bị metadata, dependency, chữ ký và checksum phù hợp với từng loại publication.
- Phân biệt parent POM, BOM và aggregator POM khi quyết định có publish POM-only artifact hay không.
- Kiểm tra bộ tệp trước khi đưa vào quy trình phát hành Maven Central.

## 1. `packaging` nói lên điều gì?

Một Maven project được nhận diện bởi tọa độ:

```text
groupId:artifactId:version
```

Ví dụ:

```text
com.acme.platform:date-utils:1.2.0
```

Trong POM:

```xml
<groupId>com.acme.platform</groupId>
<artifactId>date-utils</artifactId>
<version>1.2.0</version>
<packaging>jar</packaging>
```

`groupId`, `artifactId` và `version` định danh project; `packaging` xác định loại artifact chính. Nếu không ghi `<packaging>`, Maven mặc định dùng `jar` cho project thông thường.

Hai giá trị đang xét:

- `jar`: artifact chính là tệp JAR, thường chứa các lớp Java đã biên dịch và tài nguyên.
- `pom`: artifact chính là tệp POM, không tạo JAR bytecode theo lifecycle mặc định.

**POM là metadata của mọi Maven artifact**, kể cả khi packaging là `jar`. Khác biệt nằm ở artifact chính được tạo và các goal build mặc định, không phải ở việc project JAR có hay không có POM.

## 2. Packaging `jar`: phát hành thư viện có bytecode

Với một thư viện Java, POM có thể khai báo:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>date-utils</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <name>Acme Date Utilities</name>
    <description>Utilities for date and time processing on the JVM.</description>
    <url>https://example.org/projects/date-utils</url>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>
</project>
```

Các URL và namespace trong ví dụ chỉ minh họa cấu trúc; dự án phát hành thật phải dùng thông tin tổ chức và namespace đã được xác minh.

Với packaging `jar`, lifecycle mặc định có các bước phục vụ biên dịch, kiểm thử, đóng gói JAR và cài đặt/deploy artifact. Khi chạy:

```sh
mvn clean package
```

Maven thường tạo:

```text
target/
├── classes/
├── date-utils-1.2.0.jar
└── ...
```

JAR chính chứa bytecode và tài nguyên runtime. POM tương ứng mô tả GAV, metadata và dependency để consumer resolve. Khi deploy, JAR chính và POM của nó tạo thành bộ artifact cơ bản của thư viện.

### Các artifact đính kèm thường gặp

Ngoài JAR chính, dự án thư viện có thể phát hành thêm:

| Artifact | Tên tệp ví dụ | Vai trò |
|---|---|---|
JAR chính | `date-utils-1.2.0.jar` | Bytecode và tài nguyên chạy |
Sources JAR | `date-utils-1.2.0-sources.jar` | Mã nguồn cho IDE và gỡ lỗi |
Javadoc JAR | `date-utils-1.2.0-javadoc.jar` | Tài liệu API HTML |
POM | `date-utils-1.2.0.pom` | Metadata và dependency |

Sources và Javadoc JAR thường được tạo bằng plugin hoặc cấu hình riêng; không nên giả định chúng tự xuất hiện chỉ vì packaging là `jar`. Ví dụ các goal Maven thường dùng:

```sh
mvn source:jar
mvn javadoc:jar
```

Trong quy trình release thực tế, plugin được cấu hình với version cụ thể và có thể gắn goal vào lifecycle `package` hoặc `verify`. Nếu quy định phát hành yêu cầu sources/Javadoc, hãy xác nhận chúng được tạo thành công và attach vào đúng publication trước khi ký.

### Kiểm tra nội dung JAR

```sh
jar tf target/date-utils-1.2.0.jar
jar tf target/date-utils-1.2.0-sources.jar
jar tf target/date-utils-1.2.0-javadoc.jar
```

JAR chính phải có các lớp `.class` cần thiết; sources JAR có file nguồn tương ứng; Javadoc JAR có HTML và trang tra cứu API. Tên file có đúng classifier nhưng nội dung rỗng hoặc sai phiên bản vẫn là một gói phát hành không đạt.

## 3. Packaging `pom`: phát hành metadata, không phát hành bytecode

POM-only artifact có tọa độ GAV như các artifact khác:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>platform-bom</artifactId>
    <version>2.0.0</version>
    <packaging>pom</packaging>

    <name>Acme Platform BOM</name>
    <description>Managed dependency versions for Acme JVM libraries.</description>
    <url>https://example.org/platform</url>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>3.14.0</version>
            </dependency>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.10.2</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

Artifact chính của project này là:

```text
platform-bom-2.0.0.pom
```

Không có `platform-bom-2.0.0.jar` được tạo bởi lifecycle mặc định. Đây là kết quả đúng: BOM cung cấp danh sách version được quản lý, không phải thư viện bytecode để JVM nạp.

Khi consumer nhập BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>2.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

consumer có thể dùng version được quản lý mà không phải ghi lại ở từng dependency. BOM **không tự đưa** Commons Lang hoặc JUnit vào classpath; consumer vẫn phải khai báo thư viện cần dùng trong `<dependencies>`.

### Lifecycle của packaging `pom`

Packaging `pom` không có các goal compile/test/package JAR mặc định giống packaging `jar`. Các goal mặc định quan trọng của lifecycle cho packaging `pom` tập trung vào cài đặt và deploy POM. Do đó:

- `mvn package` không tạo JAR bytecode cho POM-only project.
- `mvn install` có thể cài POM vào local Maven repository.
- `mvn deploy` có thể deploy POM-only artifact lên repository đã cấu hình.
- Nếu muốn chạy kiểm tra riêng, có thể cấu hình plugin execution hoặc kiểm tra POM bằng các goal phù hợp; không nên chờ các phase compile/test của JAR tự xuất hiện.

Ví dụ:

```sh
mvn clean install
```

Sau khi cài đặt, artifact POM có thể được tham chiếu bởi project khác thông qua GAV và repository cục bộ.

## 4. POM cha, BOM và aggregator: trường hợp nào cần phát hành?

Không phải mọi POM có `packaging=pom` đều cần đưa lên Maven Central. Quyết định phụ thuộc vào vai trò của POM và việc consumer bên ngoài có cần resolve artifact đó hay không.

### Parent POM

Parent POM cung cấp cấu hình kế thừa như properties, `dependencyManagement`, `pluginManagement` và metadata dự án. Nếu POM của thư viện con được phát hành vẫn có tham chiếu:

```xml
<parent>
    <groupId>com.acme.build</groupId>
    <artifactId>platform-parent</artifactId>
    <version>1.0.0</version>
</parent>
```

consumer bên ngoài cần tải được POM cha để xây dựng effective model. Vì vậy, parent POM phải được cài đặt hoặc publish vào repository mà consumer truy cập được với đúng GAV, trừ khi POM phát hành được xử lý để không còn tham chiếu parent bên ngoài đó.

Parent POM là artifact POM-only. Nó không cần JAR chính, sources JAR hay Javadoc JAR chỉ để thực hiện vai trò kế thừa cấu hình.

### BOM

BOM được phát hành để consumer nhập vào `dependencyManagement`. Do đó, BOM cần POM hợp lệ, version ổn định và danh sách version dependency đã được kiểm thử. Nó không cần JAR bytecode hoặc Javadoc JAR vì bản thân BOM không cung cấp API Java.

### Aggregator POM

Aggregator POM dùng `<modules>` để điều phối Maven reactor:

```xml
<packaging>pom</packaging>

<modules>
    <module>date-utils</module>
    <module>json-utils</module>
</modules>
```

Nếu aggregator chỉ phục vụ build nội bộ và không được consumer tham chiếu làm parent/BOM, thường không cần phát hành nó như một dependency công khai. Tuy nhiên, nếu POM gốc đồng thời là parent được các module con tham chiếu hoặc được tổ chức dùng như một artifact công khai, nó có thể cần được publish.

Khi chạy `mvn deploy` từ aggregator, project aggregator là một project trong reactor và POM-only artifact của nó có thể được deploy theo cấu hình. Vì vậy, hãy xác định rõ artifact nào trong reactor được phép phát hành; không nên để một POM nội bộ xuất hiện trên repository công khai chỉ vì lệnh deploy được chạy ở root.

## 5. So sánh yêu cầu cho `jar` và `pom`

| Hạng mục | Project `jar` | Project `pom` |
|---|---|---|
Artifact chính | JAR chứa bytecode/tài nguyên | POM XML |
POM metadata | Có | Có |
GAV | Có | Có |
Compile/test/package JAR mặc định | Có các goal theo lifecycle Java/JAR | Không có JAR lifecycle mặc định |
Sources JAR | Thường được tạo cho thư viện công khai khi quy trình yêu cầu | Không cần cho POM-only artifact |
Javadoc JAR | Thường được tạo cho thư viện có API Java khi quy trình yêu cầu | Không cần cho POM-only artifact |
Dependencies trong POM | Mô tả thư viện cần để consumer compile/runtime/test theo scope | Có thể chứa `dependencyManagement`; POM cha cũng có thể có dependency kế thừa |
Chữ ký | Ký JAR, POM và các artifact đính kèm theo chính sách phát hành | Ký POM artifact theo quy trình áp dụng |
Checksum | Đối chiếu JAR và các file phát hành liên quan | Đối chiếu POM và file phát hành liên quan |
Consumer sử dụng | Đưa bytecode vào classpath | Kế thừa cấu hình hoặc nhập dependency version, tùy vai trò POM |

Từ bảng trên có thể rút ra:

- Không tạo JAR rỗng chỉ để làm cho POM-only publication giống thư viện JAR.
- Không bỏ qua POM metadata hoặc chữ ký chỉ vì project không có bytecode.
- Không tạo sources/Javadoc JAR giả cho POM-only artifact.
- Nếu POM-only artifact được publish, cần xác minh consumer thực sự cần nó và POM có đúng nội dung công khai.

## 6. Metadata, chữ ký và checksum theo loại artifact

### Metadata POM

Mọi publication Maven đều cần POM để mô tả tọa độ và metadata. Với cả JAR và POM packaging, cần kiểm tra các trường phù hợp với yêu cầu phát hành như:

- `name`, `description`, `url`.
- `licenses` và thông tin `developers`.
- `scm` trỏ tới repository nguồn phù hợp.
- Dependency và scope chính xác.
- Parent/BOM reference có thể resolve được.

POM của project JAR thường mô tả các dependency cần thiết để consumer dùng thư viện. POM của BOM tập trung vào `dependencyManagement`. POM của aggregator có thể chủ yếu mô tả `modules` cho reactor, nhưng phần `modules` không tự trở thành dependency của consumer.

### Chữ ký và checksum

Nếu quy trình phát hành yêu cầu chữ ký OpenPGP, phải ký đúng các artifact thuộc publication. Với project JAR, tập đó thường bao gồm JAR chính, POM và các artifact đính kèm như sources/Javadoc nếu có. Với POM-only project, artifact chính là POM nên tập ký không có JAR chính.

Ví dụ:

```text
date-utils-1.2.0.jar
date-utils-1.2.0.jar.asc
date-utils-1.2.0.pom
date-utils-1.2.0.pom.asc

platform-bom-2.0.0.pom
platform-bom-2.0.0.pom.asc
```

Danh sách trên là ví dụ tối giản. Công cụ publish có thể yêu cầu ký thêm sources/Javadoc, Gradle Module Metadata hoặc các thành phần khác. Hãy theo inventory và quy định của cổng phát hành hiện hành.

Checksum giúp phát hiện khác biệt byte giữa các bản sao; chữ ký gắn nội dung với khóa ký. Không được sửa POM hoặc JAR sau khi ký mà giữ lại chữ ký cũ. Nếu có thay đổi, tạo lại chữ ký cho file mới và xác minh lại.

## 7. Kiểm tra trước khi deploy

### Với project JAR

```sh
mvn clean verify
mvn package
jar tf target/date-utils-1.2.0.jar
```

Kiểm tra:

1. Build và test thành công.
2. JAR chính có bytecode/tài nguyên đúng.
3. Sources/Javadoc JAR đã tạo nếu quy trình yêu cầu.
4. POM cuối cùng có dependency, scope và metadata đúng.
5. Chữ ký và checksum tương ứng với các file cuối.

### Với project POM

```sh
mvn help:effective-pom
mvn clean install
```

Kiểm tra:

1. `packaging` là `pom` đúng mục đích.
2. Nếu là parent, child có thể resolve parent và nhận cấu hình dự kiến.
3. Nếu là BOM, consumer import được BOM và version được quản lý đúng.
4. Nếu là aggregator, module paths hợp lệ và reactor hoạt động đúng.
5. POM-only artifact có metadata và chữ ký theo quy trình phát hành.

Đối với parent POM hoặc BOM được dùng bởi consumer, nên tạo một consumer mẫu và xác nhận Maven resolve được POM từ repository thử nghiệm hoặc local repository. Không chỉ dựa vào việc project cha tự build thành công.

### Kiểm tra cấu trúc file được deploy

Một thư mục Maven repository cho JAR artifact có thể có:

```text
com/acme/platform/date-utils/1.2.0/
├── date-utils-1.2.0.pom
├── date-utils-1.2.0.pom.asc
├── date-utils-1.2.0.jar
├── date-utils-1.2.0.jar.asc
├── date-utils-1.2.0-sources.jar
├── date-utils-1.2.0-sources.jar.asc
├── date-utils-1.2.0-javadoc.jar
└── date-utils-1.2.0-javadoc.jar.asc
```

POM-only BOM có thể có:

```text
com/acme/platform/platform-bom/2.0.0/
├── platform-bom-2.0.0.pom
└── platform-bom-2.0.0.pom.asc
```

Các file checksum hoặc metadata bổ sung có thể được repository/tooling tạo hoặc yêu cầu theo quy trình. Hai cây thư mục là ví dụ minh họa, không phải danh sách cứng cho mọi publication.

## 8. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
Project cần thư viện chạy nhưng chỉ publish POM | Đặt nhầm `packaging=pom` | Dùng `jar` cho module cung cấp bytecode |
Không có JAR sau `mvn package` | Project dùng packaging `pom` | Kiểm tra mục đích; nếu là BOM/parent thì đây là bình thường |
Consumer không resolve được parent | POM cha chưa được publish hoặc GAV sai | Publish parent POM hoặc kiểm tra POM phát hành đã flatten đúng |
BOM được import nhưng không thấy dependency | BOM chỉ quản lý version, không tự thêm dependency | Khai báo thư viện cần dùng trong `<dependencies>` |
Aggregator POM xuất hiện ngoài ý muốn trên repository | `mvn deploy` deploy cả project root trong reactor | Xác định project cần deploy, dùng profile/cấu hình deploy có chủ đích |
Thiếu sources/Javadoc JAR của thư viện | Chưa cấu hình plugin tạo artifact đính kèm | Thêm và kiểm tra source/Javadoc plugin trước release |
POM-only artifact bị yêu cầu Javadoc | Áp checklist JAR cho POM | Xác định artifact chính là POM; chỉ tạo tài liệu nếu có tài liệu API riêng cần công bố |
Chữ ký không hợp lệ sau chỉnh POM | POM bị thay đổi sau khi ký | Ký lại POM cuối cùng và verify |
POM phát hành thiếu metadata | Chỉ kiểm tra POM source hoặc chỉ kiểm tra JAR | Kiểm tra đúng POM được deploy và các trường metadata công khai |

## 9. Bài tập tự kiểm tra

**Bài 1.** Một project có `<packaging>pom</packaging>` và `<dependencyManagement>` quản lý version Jackson. Vì sao sau `mvn package` không có JAR?

**Đáp án:** Vì artifact chính của project là POM; lifecycle mặc định không tạo bytecode JAR cho packaging `pom`. Đây là hành vi đúng của BOM.

**Bài 2.** Một thư viện Java có public class và method để ứng dụng khác gọi. Nên dùng packaging nào?

**Đáp án:** `jar`, vì project phải tạo JAR chứa các lớp đã biên dịch. POM đi kèm mô tả dependency và metadata.

**Bài 3.** Parent POM chỉ chứa properties và `pluginManagement`. Có cần sources JAR và Javadoc JAR không?

**Đáp án:** Không cần chỉ để thực hiện vai trò parent POM. Cần publish POM cha nếu POM của consumer/module con tham chiếu tới nó và consumer phải resolve được parent.

**Bài 4.** Aggregator root có packaging `pom` và liệt kê ba module. Có nên publish root POM không?

**Đáp án:** Phụ thuộc vai trò. Nếu root chỉ điều phối build nội bộ, thường không cần publish. Nếu nó đồng thời là parent hoặc BOM được consumer dùng, hoặc là artifact công khai có mục đích riêng, cần publish với metadata và kiểm tra tương ứng.

**Bài 5.** POM-only BOM có cần chữ ký không?

**Đáp án:** Nếu quy trình phát hành yêu cầu ký artifact, cần ký chính tệp POM được phát hành. Việc không có JAR không loại bỏ yêu cầu bảo vệ tính toàn vẹn của artifact POM.

## 10. Checklist chọn bộ triển khai

Trước khi đóng gói và deploy, hãy trả lời:

- [ ] Project có cung cấp bytecode để consumer gọi không? Nếu có, packaging thường là `jar`.
- [ ] Project chỉ cung cấp cấu hình kế thừa, tập version hoặc điều phối reactor? Nếu có, xem xét `pom`.
- [ ] POM cuối cùng có đúng GAV và metadata công khai không?
- [ ] Dependency, scope và parent/BOM reference có thể resolve không?
- [ ] Với JAR, sources/Javadoc JAR đã được tạo nếu quy trình yêu cầu chưa?
- [ ] Với POM-only, có tránh tạo JAR giả và kiểm tra đúng artifact POM chưa?
- [ ] Các artifact thuộc publication đã được ký và checksum theo yêu cầu chưa?
- [ ] Publisher chỉ deploy các project/module được dự định phát hành chưa?
- [ ] Đã thử tiêu thụ artifact từ repository thử nghiệm hoặc Maven local chưa?

Phân biệt đúng `jar` và `pom` giúp chọn bộ triển khai phù hợp với vai trò của project. **JAR packaging** cung cấp bytecode và có thể đi kèm sources/Javadoc; **POM packaging** phát hành metadata để kế thừa cấu hình, quản lý version hoặc điều phối module. Cả hai đều cần GAV, POM hợp lệ và quy trình kiểm tra tính toàn vẹn phù hợp trước khi phát hành Maven Central.
