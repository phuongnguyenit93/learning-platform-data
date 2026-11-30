# Vai trò của POM và maven-metadata.xml trong phân giải artifact

## 1. Vì sao một tọa độ GAV cần thêm thông tin?

Trong Maven Central, một thư viện JVM thường được gọi bằng tọa độ **GAV**: `groupId:artifactId:version`. Ví dụ `org.slf4j:slf4j-api:2.0.16` chỉ ra chính xác nhóm phát hành, tên artifact và phiên bản. Tuy nhiên, công cụ build còn cần biết:

- Artifact nằm ở đường dẫn nào trong repository?
- Có những phiên bản nào để lựa chọn nếu cấu hình cho phép một khoảng phiên bản?
- Bản phát hành đó phụ thuộc vào những thư viện nào, với phạm vi và điều kiện gì?
- Phiên bản dạng `SNAPSHOT`, nếu repository hỗ trợ, thực chất tương ứng với tệp build nào?

Hai loại tệp metadata quan trọng trả lời những nhóm câu hỏi khác nhau:

| Tệp | Vai trò chính | Phạm vi thông tin |
| --- | --- | --- |
| **POM** (`*.pom`, nội dung XML theo mô hình Maven Project Object Model) | Mô tả **một artifact ở một phiên bản** và thông tin cần để xử lý dependencies, cấu hình kế thừa, đóng gói | Gắn với `groupId:artifactId:version` cụ thể |
| **`maven-metadata.xml`** | Mô tả **các phiên bản có sẵn** và, trong một số ngữ cảnh, cách chọn bản snapshot hoặc tra cứu plugin | Có thể nằm tại cấp group, artifact hoặc phiên bản snapshot tùy mục đích |

Một cách phân biệt hữu ích: **POM trả lời “phiên bản này là gì và cần gì?”; `maven-metadata.xml` trả lời “repository đang biết những phiên bản hoặc bản dựng nào?”**. Cả hai hỗ trợ quá trình phân giải artifact nhưng không thay thế nhau.

Đây là kiến thức cốt lõi của chương *Định danh artifact*: để xuất bản thư viện lên Maven Central, publisher cần đóng gói đúng GAV và POM; để sử dụng bằng Maven, Gradle hay CI/CD, consumer cần hiểu cách công cụ chọn phiên bản rồi tải các thành phần liên quan.

## 2. Đường dẫn trong Maven repository

Với bố cục repository Maven tiêu chuẩn, dấu chấm trong `groupId` được chuyển thành dấu gạch chéo, rồi nối `artifactId` và `version`:

```text
groupId    = org.slf4j
artifactId = slf4j-api
version    = 2.0.16

org/slf4j/slf4j-api/
├── maven-metadata.xml
└── 2.0.16/
    ├── slf4j-api-2.0.16.pom
    └── slf4j-api-2.0.16.jar
```

Sơ đồ chỉ thể hiện các tệp liên quan đến việc học; repository thực tế có thể chứa thêm phiên bản, source JAR, Javadoc JAR, chữ ký và checksum.

Ví dụ, POM ứng với GAV trên có địa chỉ theo quy tắc đường dẫn:

```text
https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.pom
```

Metadata cấp artifact có địa chỉ:

```text
https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/maven-metadata.xml
```

**Điểm cần nhớ:** Khi đã có một phiên bản release cố định như `2.0.16`, client có thể xác định đường dẫn tệp POM/JAR từ GAV và quy tắc bố trí repository. Nó không nhất thiết phải đọc `maven-metadata.xml` để tìm ra đường dẫn đó. Metadata trở nên quan trọng khi phải *chọn* phiên bản hoặc xử lý các ngữ cảnh đặc biệt.

## 3. POM tham gia phân giải dependency như thế nào?

### 3.1. POM công bố cùng artifact

Publisher cung cấp POM có định danh, cách đóng gói và những dependency cần thiết. Ví dụ minh họa cho thư viện giả định `com.example:report-core:1.3.0`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>report-core</artifactId>
  <version>1.3.0</version>
  <packaging>jar</packaging>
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

Đây là POM rút gọn nhằm minh họa **phân giải dependency**, chưa phải POM đủ metadata để phát hành thực tế lên Maven Central. `com.example` và `report-core` chỉ là giả định; ví dụ không bảo đảm artifact tồn tại.

Khi một ứng dụng khai báo `com.example:report-core:1.3.0`, Maven cần đọc POM của nó để phát hiện dependency `org.slf4j:slf4j-api:2.0.16`. Maven tiếp tục đọc POM các dependency liên quan để xây dựng **đồ thị phụ thuộc bắc cầu** (transitive dependencies).

```mermaid
flowchart TD
    A["Ứng dụng: khai báo report-core:1.3.0"] --> B["Tải POM của report-core"]
    B --> C["Đọc dependency slf4j-api:2.0.16"]
    C --> D["Phân giải POM và JAR của slf4j-api"]
    B --> E["Tải JAR report-core:1.3.0"]
    D --> F["Classpath sau khi xử lý xung đột"]
    E --> F
```

Việc một JAR có thể tải xuống **không bảo đảm** toàn bộ đồ thị dependency của nó phân giải được: POM có thể khai báo tọa độ không tồn tại, yêu cầu parent POM thiếu, hoặc gặp ràng buộc phiên bản mâu thuẫn.

### 3.2. Những phần của POM ảnh hưởng đến kết quả

| Trường/cơ chế | Tác động đối với consumer |
| --- | --- |
| `groupId`, `artifactId`, `version` | Xác định mô-đun và phiên bản cần tải; phải thống nhất với đường dẫn repository. |
| `packaging` | Cho biết kiểu artifact chính: `jar`, `pom`, v.v.; một BOM thường có `packaging=pom` và không cần JAR chính. |
| `dependencies` | Liệt kê các dependency trực tiếp, làm điểm bắt đầu cho phân giải bắc cầu. |
| `scope` | Ảnh hưởng đến tập dependency trên classpath compile, test, runtime và tính bắc cầu theo quy tắc Maven. |
| `optional` | Khi `true`, dependency thường không tự truyền sang dự án tiêu thụ thư viện; consumer cần khai báo trực tiếp nếu muốn dùng. |
| `exclusions` | Loại một nhánh dependency bắc cầu cụ thể khỏi đường phân giải. |
| `dependencyManagement` | Quy định phiên bản hoặc cấu hình mặc định cho dependency được khai báo nơi khác; bản thân nó không tự thêm dependency vào classpath. |
| `parent` | Cho phép kế thừa cấu hình/metadata; Maven có thể cần phân giải parent POM để dựng mô hình hiệu lực. |
| `properties`, `profiles` | Có thể ảnh hưởng các giá trị được nội suy hoặc cấu hình hiệu lực tùy môi trường và điều kiện kích hoạt. |

Một **BOM** (Bill of Materials) thường là POM với `packaging=pom`, chứa `dependencyManagement` và được import để thống nhất phiên bản giữa các thư viện liên quan. Ví dụ trong ứng dụng Maven:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.example</groupId>
      <artifactId>report-bom</artifactId>
      <version>1.3.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

Đoạn trên chỉ là cú pháp minh họa; BOM `com.example:report-bom:1.3.0` được giả định là có tồn tại và quản lý phiên bản mong muốn. Import BOM giúp quy định phiên bản nhưng **không tự thêm** `report-core` hoặc các thư viện khác vào dependencies.

### 3.3. POM gốc, parent POM và effective POM

POM tải từ repository đôi khi có `<parent>`, biến `properties` hoặc `dependencyManagement`. Maven xây dựng mô hình POM hiệu lực (*effective POM*) bằng cách kết hợp các cấu hình áp dụng, rồi mới suy ra cách phân giải đầy đủ. Do đó, chỉ nhìn một dòng `<dependency>` trong POM gốc đôi khi chưa thấy phiên bản cuối cùng.

Ví dụ, POM mô-đun A khai báo dependency X mà không ghi `version`, nhưng parent POM quản lý phiên bản X trong `dependencyManagement`. Maven tìm được phiên bản sau khi xử lý parent. Nếu parent không tải được, phân giải A có thể thất bại ngay cả khi JAR của A đã có.

Khi nhiều đường phụ thuộc dẫn tới các phiên bản khác nhau của cùng một artifact, Maven dùng quy tắc **dependency mediation**; thường phiên bản theo đường gần root hơn được ưu tiên, và nếu cùng độ sâu thì thứ tự khai báo có thể quyết định. Gradle sử dụng cơ chế chọn phiên bản khác, vì vậy không nên mặc định hai công cụ luôn cho cùng một dependency graph.

## 4. `maven-metadata.xml` chứa thông tin gì?

### 4.1. Metadata cấp artifact: danh sách phiên bản

Metadata cấp artifact nằm tại:

```text
<repository-root>/<groupId-as-path>/<artifactId>/maven-metadata.xml
```

Ví dụ **giả định** với `com.example:report-core`:

```xml
<metadata>
  <groupId>com.example</groupId>
  <artifactId>report-core</artifactId>
  <versioning>
    <latest>1.3.0</latest>
    <release>1.3.0</release>
    <versions>
      <version>1.1.0</version>
      <version>1.2.0</version>
      <version>1.3.0</version>
    </versions>
    <lastUpdated>20261130053000</lastUpdated>
  </versioning>
</metadata>
```

Ý nghĩa các phần:

- `<versions>`: những chuỗi phiên bản mà repository liệt kê cho artifact.
- `<latest>`: thông tin phiên bản mới nhất theo metadata của repository; không phải một khẳng định rằng phiên bản đó ổn định hoặc phù hợp nhất.
- `<release>`: thông tin phiên bản release mới nhất theo metadata.
- `<lastUpdated>`: thời điểm metadata được cập nhật, theo mẫu `yyyyMMddHHmmss`; giá trị này hỗ trợ kiểm tra thay đổi metadata nhưng không phải bằng chứng bảo mật của artifact.

Không nên dùng `<latest>` hoặc `<release>` để thay thế việc chủ động chọn phiên bản. Maven từng hỗ trợ cách khai báo phiên bản đặc biệt `LATEST`/`RELEASE` trong một số ngữ cảnh, nhưng cách này không nên dùng cho build cần tái lập. Danh sách phiên bản cũng không có nghĩa rằng mọi POM/JAR tương ứng đều chắc chắn đầy đủ hoặc phù hợp với môi trường chạy.

### 4.2. Metadata cấp phiên bản snapshot: chọn một bản build

Với repository **có hỗ trợ SNAPSHOT**, phiên bản logic như `2.0.0-SNAPSHOT` có thể được triển khai dưới tên tệp chứa timestamp và build number. Metadata trong thư mục phiên bản snapshot ánh xạ phiên bản logic sang các tệp cụ thể:

```text
com/example/report-core/2.0.0-SNAPSHOT/
├── maven-metadata.xml
├── report-core-2.0.0-20261130.053000-2.pom
└── report-core-2.0.0-20261130.053000-2.jar
```

Một đoạn metadata rút gọn có thể trông như sau:

```xml
<metadata>
  <groupId>com.example</groupId>
  <artifactId>report-core</artifactId>
  <version>2.0.0-SNAPSHOT</version>
  <versioning>
    <snapshot>
      <timestamp>20261130.053000</timestamp>
      <buildNumber>2</buildNumber>
    </snapshot>
    <snapshotVersions>
      <snapshotVersion>
        <extension>jar</extension>
        <value>2.0.0-20261130.053000-2</value>
        <updated>20261130053000</updated>
      </snapshotVersion>
      <snapshotVersion>
        <extension>pom</extension>
        <value>2.0.0-20261130.053000-2</value>
        <updated>20261130053000</updated>
      </snapshotVersion>
    </snapshotVersions>
  </versioning>
</metadata>
```

Client đọc phần `snapshotVersions` để xác định tệp thực tế cho extension/classifier cần tải. Bản build snapshot có thể thay đổi qua thời gian dù dependency của consumer vẫn ghi `2.0.0-SNAPSHOT`; vì thế snapshot **không phù hợp để đại diện cho bản phát hành sản xuất cần tái lập tuyệt đối**.

**Lưu ý về Maven Central:** Maven Central dùng cho các bản phát hành ổn định; không phải kho công bố `SNAPSHOT` thông thường. Ví dụ snapshot ở trên mô tả cơ chế Maven repository nói chung, cần một **snapshot repository riêng** có chính sách cho phép snapshot.

### 4.3. Metadata cấp group: tra cứu Maven plugin

Một biến thể khác của `maven-metadata.xml` có thể đặt ở thư mục groupId và chứa ánh xạ **plugin prefix → artifactId**. Ví dụ khi Maven được yêu cầu chạy một goal bằng tiền tố plugin, metadata liên quan đến plugin group có thể giúp tìm plugin tương ứng. Đây không phải danh sách phiên bản của `report-core`, cũng không phải nơi khai báo transitive dependencies.

Vì vậy, không thể suy luận ý nghĩa của `maven-metadata.xml` chỉ từ tên tệp. Cần xét **đường dẫn** và các phần tử XML bên trong.

## 5. Minh họa luồng phân giải từ phía consumer

Giả sử ứng dụng khai báo dependency cố định:

```xml
<dependency>
  <groupId>org.slf4j</groupId>
  <artifactId>slf4j-api</artifactId>
  <version>2.0.16</version>
</dependency>
```

Ở mức khái niệm, Maven xử lý như sau:

1. Xác định repository có hiệu lực (thường Maven Central cho dependency công khai, có thể chịu ảnh hưởng của `settings.xml`, mirror và cấu hình dự án).
2. Chuyển GAV thành đường dẫn của POM và JAR theo layout repository.
3. Sử dụng POM để xác định descriptor, parent và các dependency cần thiết.
4. Tiếp tục phân giải các dependency liên quan, áp dụng dependency management, scope, exclusions và quy tắc chọn phiên bản.
5. Tải những tệp cần thiết vào local repository cache và đưa artifact thích hợp lên classpath của tác vụ build.

Nếu dependency sử dụng **version range**, ví dụ:

```xml
<version>[2.0.0,3.0.0)</version>
```

thì Maven cần thông tin các phiên bản có sẵn để tìm phiên bản thỏa mãn khoảng. Metadata cấp artifact có vai trò thiết thực trong bước này. Tuy nhiên, khoảng phiên bản có thể làm kết quả thay đổi khi repository xuất hiện release mới; dùng phiên bản cố định hoặc cơ chế khóa phiên bản thích hợp thường dễ kiểm soát hơn trong CI/CD.

Nếu yêu cầu là phiên bản `SNAPSHOT` trên snapshot repository, Maven còn cần metadata cấp phiên bản để tìm snapshot đã timestamp. Không nên áp dụng luồng snapshot này cho một release cố định trên Maven Central.

### So sánh kết quả từ Maven và Gradle

Với Gradle Kotlin DSL, dependency cố định tương ứng được khai báo như sau:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
```

Gradle có thể đọc POM để biết dependency từ thư viện xuất bản theo chuẩn Maven. Với những mô-đun được publish kèm **Gradle Module Metadata** (`.module`), Gradle còn có thể ưu tiên metadata giàu thông tin hơn nếu repository và cấu hình cho phép. Vì thế, POM là trung tâm trong Maven nhưng không phải lúc nào cũng là nguồn metadata duy nhất của Gradle.

## 6. Khi metadata sai hoặc cache cũ: chẩn đoán có hệ thống

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `Could not find artifact` với GAV cố định | Sai GAV; bản chưa được công bố; mirror/repository không có artifact; yêu cầu tải bị chặn | Kiểm tra đúng GAV và URL phiên bản; xem repository đang dùng và trạng thái công bố. |
| Một version range không chọn được phiên bản mong đợi | Metadata chưa cập nhật, giới hạn version range không bao gồm bản mới, repository khác nhau | Kiểm tra `<versions>` và biểu thức khoảng; kiểm tra metadata của từng repository. |
| Có JAR nhưng phụ thuộc bắc cầu bị thiếu | POM thiếu/sai dependency; parent POM hoặc dependency khai báo không phân giải được | Đọc POM đã tải, parent POM, dependency tree và thông báo lỗi đầy đủ. |
| Đã publish bản mới nhưng client vẫn báo không tồn tại | Repository/CDN hoặc local cache còn thông tin cũ; lần tải thất bại trước đó bị cache | Kiểm tra trực tiếp đường dẫn remote và chính sách update cache trước khi làm mới. |
| Build dùng snapshot cũ | Metadata snapshot hoặc cache chưa được cập nhật theo update policy | Kiểm tra snapshot repository, thời điểm cập nhật và metadata cấp snapshot. |
| Maven và Gradle chọn dependency khác nhau | Quy tắc mediation/conflict resolution khác; Gradle Module Metadata; cấu hình repository hoặc constraints khác | So sánh dependency graph và metadata thực tế hai công cụ đọc. |

Maven có **local repository** (thường ở `~/.m2/repository`) để cache artifact và thông tin repository; tệp metadata ở local có thể mang tên như `maven-metadata-<repository-id>.xml`. Không nên xem một bản copy local là bằng chứng rằng metadata trên Maven Central hiện tại cũng giống hệt.

Một số lệnh hữu ích:

```bash
# Chạy trong dự án Maven có dependency cần kiểm tra
mvn dependency:tree

# Tải một tọa độ release cụ thể để kiểm tra khả năng phân giải
mvn dependency:get -Dartifact=org.slf4j:slf4j-api:2.0.16

# Buộc Maven kiểm tra lại snapshot và release từng bị đánh dấu thiếu
mvn -U dependency:resolve

# Trong dự án Gradle JVM có Gradle Wrapper
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
```

Với Windows, dùng `gradlew.bat` thay cho `./gradlew`. Plugin Maven Dependency cần khả dụng để chạy các goal `dependency:*`. Tùy dự án, cấu hình Gradle cần kiểm tra có thể mang tên khác `runtimeClasspath`. Tùy chọn `-U` là bước thử hợp lý với cache, nhưng **không sửa được GAV sai hay artifact thật sự chưa tồn tại**.

Để xem chính POM và metadata công khai của ví dụ SLF4J bằng HTTP:

```bash
curl -fL https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.pom
curl -fL https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/maven-metadata.xml
```

Mở hai tài nguyên và trả lời: POM mô tả dependency của **phiên bản 2.0.16** ở đâu? Metadata liệt kê các **phiên bản của artifact slf4j-api** ở đâu? Việc hai tệp có cấu trúc khác nhau phản ánh chính hai vai trò khác nhau của chúng.

## 7. Góc nhìn publisher: kiểm tra trước và sau khi phát hành

Đối với nhóm xuất bản thư viện JVM lên Maven Central, POM và metadata có trách nhiệm vận hành khác nhau:

- **POM là sản phẩm do publisher chuẩn bị.** Phải khai báo chính xác GAV, thông tin dự án, giấy phép, SCM, developer và dependency phù hợp yêu cầu phát hành; kết quả build phải gắn với đúng phiên bản.
- **Metadata repository được sinh hoặc cập nhật bởi hệ thống xuất bản/repository manager theo các artifact đã phát hành.** Publisher cần quan sát kết quả sau khi công bố, không nên sửa thủ công `maven-metadata.xml` của Maven Central như cách chỉnh mã nguồn dự án.
- **Đối chiếu tính nhất quán:** phiên bản mới xuất hiện ở metadata cấp artifact, đường dẫn POM/JAR tương ứng truy cập được, POM có đúng GAV và dependency, source/Javadoc/chữ ký đáp ứng yêu cầu phát hành.
- **Kiểm tra từ môi trường consumer sạch:** thử tải GAV đã xuất bản trong một dự án Maven/Gradle độc lập để phát hiện lỗi mà cache của máy build có thể che khuất.
- **Tách rõ tính toàn vẹn với metadata:** POM và `maven-metadata.xml` giúp phân giải dependency; chữ ký/checksum cùng quy trình xác thực nguồn gốc giải quyết những câu hỏi khác về độ tin cậy tệp tải xuống.

Một release đã công bố trên Maven Central thông thường được xem là bất biến. Nếu phát hiện POM hoặc dependency sai sau khi phát hành, publisher cần lên phương án khắc phục phù hợp, thường là phát hành **phiên bản mới**, thay vì sửa nội dung dưới cùng một tọa độ đã có consumer sử dụng.

## 8. Bài thực hành và câu hỏi tự kiểm tra

**Bài thực hành 1 — đọc descriptor và version index**

1. Mở hai URL SLF4J ở mục 6. Xác định GAV trong POM, liệt kê một vài phiên bản có trong `<versions>` của metadata.
2. Giải thích vì sao `2.0.16` cho phép client tính ngay đường dẫn `.pom`, nhưng `[2.0.0,3.0.0)` cần thêm dữ liệu về phiên bản có sẵn.
3. Nếu website dự án giới thiệu một phiên bản mới mà metadata chưa liệt kê, hãy đề xuất các bước xác minh trước khi sửa khai báo dependency.

**Bài thực hành 2 — tìm lỗi trong mô hình xuất bản giả định**

Một nhóm công bố `com.example:report-core:1.3.0`. JAR có thể tải, nhưng POM khai báo `com.example:report-util:9.9.9` chưa được phát hành. Metadata cấp artifact của `report-core` vẫn liệt kê `1.3.0`.

Hãy xác định:

- Vì sao dependency vào `report-core:1.3.0` vẫn có thể thất bại dù metadata liệt kê phiên bản đó?
- Tệp nào cần kiểm tra để tìm dependency lỗi: POM hay `maven-metadata.xml`?
- Publisher nên sửa gì trước khi công bố phiên bản tiếp theo, và consumer cần xác minh gì khi nâng cấp?

**Tự đánh giá:** Người học nắm vững bài khi giải thích được POM và metadata phục vụ hai giai đoạn khác nhau của phân giải artifact; phân biệt metadata cấp artifact với metadata cấp snapshot; chỉ ra được vai trò của parent POM, dependency management và dependency bắc cầu; đồng thời biết cách kiểm chứng một GAV bằng Maven, Gradle và các tệp công khai của Maven Central.
