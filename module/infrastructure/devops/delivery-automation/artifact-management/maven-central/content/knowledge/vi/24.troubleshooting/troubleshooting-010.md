# Xử lý phụ thuộc bắc cầu không phân giải được dù JAR chính đã xuất bản

Một thư viện có thể tải được JAR chính từ Maven Central nhưng vẫn khiến ứng dụng tiêu thụ build thất bại vì một dependency bắc cầu không tìm thấy. Ví dụ, ứng dụng khai báo `com.acme.platform:telemetry-client:1.4.0`; JAR của `telemetry-client` tải thành công, nhưng Maven báo thiếu `com.acme.platform:telemetry-codec:2.1.0`. Điều đó không nhất thiết có nghĩa JAR chính bị hỏng. Build tool còn phải đọc metadata của module để biết thư viện cần những dependency nào, sau đó mới dựng dependency graph và tải toàn bộ artifact.

Trong Maven, metadata quan trọng nhất là POM được publish cùng component. Trong Gradle, metadata có thể là Maven POM hoặc Gradle Module Metadata (`.module`). Nếu POM không được publish, POM thiếu dependency, dependency bị đánh dấu optional, scope không truyền bắc cầu, parent/BOM không resolve được hoặc repository không có tọa độ mà metadata tham chiếu, JAR chính vẫn có thể tải được nhưng dependency graph không hoàn chỉnh.

Bài học thuộc chương **Chẩn đoán lỗi** của dịch vụ quản lý và xuất bản thư viện JVM lên Maven Central. Mục tiêu là lần theo dependency graph từ consumer tới POM đã publish, xác định chính xác cạnh dependency bị đứt, sửa nguồn metadata và phát hành version mới có thể resolve được.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao JAR chính tồn tại nhưng dependency bắc cầu vẫn có thể không resolve.
2. Phân biệt artifact binary với metadata mô tả dependency graph.
3. Kiểm tra POM và GAV thực tế đã công khai trên Maven Central.
4. Lần ngược dependency tree để tìm đúng module khai báo dependency bị thiếu.
5. Phân biệt lỗi do thiếu POM, sai version, parent/BOM, scope, optional, exclusion và classifier.
6. Kiểm tra dependency bắc cầu của dependency bắc cầu, không chỉ dependency trực tiếp.
7. Dùng Maven `dependency:tree`, `dependency:get`, `help:effective-pom` và log resolve để chẩn đoán.
8. Dùng Gradle `dependencies`, `dependencyInsight`, `--info` và `--refresh-dependencies`.
9. Phân biệt lỗi repository, cache, metadata và version conflict.
10. Khắc phục bằng cách publish đúng metadata/dependency version mới, sau đó kiểm thử từ consumer project sạch.

## 2. Vì sao JAR chính tải được nhưng dependency bắc cầu thất bại?

Maven repository lưu một component theo Maven Repository Layout. Với tọa độ:

```text
groupId:    com.acme.platform
artifactId: telemetry-client
version:    1.4.0
```

đường dẫn tương ứng thường là:

```text
com/acme/platform/telemetry-client/1.4.0/
    telemetry-client-1.4.0.pom
    telemetry-client-1.4.0.jar
```

JAR chứa bytecode và resource. POM mô tả GAV, packaging, dependency, scope, optionality, exclusion, parent và dependency management. Maven đọc POM để biết các module mà `telemetry-client` cần. Người dùng có thể tải file JAR bằng URL hoặc khai báo artifact-only trong một số build tool, nhưng cách đó không thay thế metadata cần cho dependency resolution GAV thông thường và không tự dựng được dependency graph bắc cầu.

Ví dụ POM của `telemetry-client` cần khai báo:

```xml
<dependencies>
  <dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>telemetry-codec</artifactId>
    <version>2.1.0</version>
  </dependency>
</dependencies>
```

Khi consumer khai báo `telemetry-client`, Maven đọc POM và tiếp tục resolve `telemetry-codec`. Nếu dependency này không tồn tại, có version sai hoặc repository không phục vụ nó, build báo lỗi dù JAR `telemetry-client` đã tải thành công.

```mermaid
flowchart TD
    A["Consumer khai báo telemetry-client:1.4.0"] --> B["Tải telemetry-client-1.4.0.jar"]
    A --> C["Đọc telemetry-client-1.4.0.pom"]
    C --> D["Dependency graph"]
    D --> E["telemetry-codec:2.1.0"]
    D --> F["jackson-databind:2.19.0"]
    E --> G{"POM/JAR của codec resolve được?"}
    F --> H{"POM/JAR của Jackson resolve được?"}
    G -->|"Có"| I["Hoàn tất graph"]
    G -->|"Không"| J["Build failure"]
    H -->|"Có"| I
    H -->|"Không"| J
```

Một release hợp lệ vì vậy cần cả artifact binary lẫn metadata chính xác. Sonatype yêu cầu POM đi cùng deployment và khuyến nghị khai báo đúng dependencies để build tool có thể resolve dependency bắc cầu cho consumer. [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/) và [Gradle — Supported Metadata Formats](https://docs.gradle.org/current/userguide/supported_metadata_formats.html).

## 3. Cây chẩn đoán theo thứ tự

Khi gặp lỗi, không bắt đầu bằng việc xóa toàn bộ cache hoặc publish lại JAR chính. Hãy thu thập bằng chứng theo thứ tự:

1. **Ghi tọa độ bị thiếu:** groupId, artifactId, version, classifier/type nếu có.
2. **Tìm cạnh dependency:** module nào yêu cầu tọa độ đó; dependency trực tiếp hay bắc cầu?
3. **Kiểm tra metadata của thư viện chính:** POM (và `.module` nếu Gradle dùng) có khai báo dependency đúng không?
4. **Kiểm tra metadata của dependency bị thiếu:** POM, JAR, parent POM và BOM tham chiếu có tồn tại không?
5. **Kiểm tra semantics:** scope, optional, exclusion, classifier và dependency management có làm thay đổi graph không?
6. **Kiểm tra nguồn repository:** consumer có hỏi đúng repository, mirror, proxy và namespace không?
7. **Kiểm tra cache:** Maven/Gradle có giữ kết quả not-found hoặc metadata cũ không?
8. **Kiểm tra version conflict:** có dependency khác chọn version khác hoặc constraint loại version cần thiết không?
9. **Sửa ở producer:** sửa POM/build configuration hoặc publish dependency còn thiếu.
10. **Kiểm thử từ môi trường sạch:** resolve lại từ một consumer độc lập trước khi công bố bản sửa.

Ghi lại cả tọa độ thư viện chính và tọa độ bị thiếu. Chỉ ghi thông báo `Could not resolve dependencies` là chưa đủ để xác định module gây lỗi.

## 4. Bước 1: xác nhận component chính đã được publish đầy đủ

Mở đường dẫn Maven Central theo GAV của thư viện chính và kiểm tra các file mong đợi:

| File | Mục đích | Dấu hiệu cần kiểm tra |
| --- | --- | --- |
| `telemetry-client-1.4.0.pom` | Metadata dependency và GAV | Tồn tại, XML hợp lệ, đúng dependencies |
| `telemetry-client-1.4.0.jar` | Binary chính | Tồn tại, đúng version |
| `telemetry-client-1.4.0-sources.jar` | Source archive | Có nếu release cung cấp sources |
| `telemetry-client-1.4.0-javadoc.jar` | API documentation | Có nếu release cung cấp Javadoc |
| `.asc` | Chữ ký | Tên file khớp artifact tương ứng |
| `.sha1`, `.md5` hoặc checksum được publish | Kiểm tra nội dung | Đúng file và đúng digest theo repository |

Đường dẫn kiểm tra ví dụ:

```text
https://repo.maven.apache.org/maven2/com/acme/platform/telemetry-client/1.4.0/
```

Nếu JAR tồn tại nhưng POM trả 404, consumer không có metadata Maven thông thường để lấy dependency bắc cầu. Kiểm tra bundle gốc và quy trình publish xem POM có được stage/upload hay không. Đừng suy luận rằng Central sẽ tự sinh dependencies từ nội dung JAR; không có cơ chế đó.

Nếu POM tồn tại, tải hoặc mở đúng POM đã công khai để kiểm tra. So sánh với `target/telemetry-client-1.4.0.pom` hoặc effective POM trong build producer. POM cục bộ đúng không chứng minh POM đã publish cũng đúng.

## 5. Bước 2: đọc POM đã publish, không chỉ đọc POM nguồn

Kiểm tra các phần sau trong POM của component chính:

- `groupId`, `artifactId`, `version`, `packaging`.
- `<parent>` và version của parent.
- `<dependencies>` chứa các dependency cần truyền sang consumer.
- `scope`, `optional`, `type`, `classifier` của từng dependency.
- `<exclusions>` loại dependency nào.
- `<dependencyManagement>` quản lý version nào.
- BOM import nếu POM dùng `scope=import`.
- Profile nào có thể thay đổi effective dependency list khi build.
- Placeholder/property nào đã được resolve khi publish.

Ví dụ một POM bị thiếu dependency:

```xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.platform</groupId>
  <artifactId>telemetry-client</artifactId>
  <version>1.4.0</version>
  <packaging>jar</packaging>

  <dependencies>
    <!-- telemetry-codec bị quên trong POM đã publish -->
  </dependencies>
</project>
```

JAR có thể đã được compile với `telemetry-codec` trên classpath trong workspace producer, nhưng nếu dependency không xuất hiện trong POM được publish, consumer không biết phải tải nó. Đây là lỗi metadata của release. Sửa source POM và phát hành version mới, ví dụ `1.4.1`; không cố sửa POM của version `1.4.0` đã công khai.

### 5.1. Dependency trong dependencyManagement không tự trở thành dependency

Đây là lỗi phổ biến khi tạo POM thủ công hoặc cấu hình BOM. `<dependencyManagement>` cung cấp version mặc định và metadata quản lý cho dependency khi dependency đó được khai báo. Nó không thêm các dependency vào graph chỉ vì chúng xuất hiện trong danh sách quản lý.

Sai nếu mục tiêu là truyền dependency tới consumer:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>telemetry-codec</artifactId>
      <version>2.1.0</version>
    </dependency>
  </dependencies>
</dependencyManagement>
```

Nếu `telemetry-client` thực sự cần `telemetry-codec` ở runtime, POM phải khai báo nó trong `<dependencies>`:

```xml
<dependencies>
  <dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>telemetry-codec</artifactId>
    <version>2.1.0</version>
  </dependency>
</dependencies>
```

Có thể dùng `dependencyManagement` để quản lý version của dependency đó trong cùng POM, nhưng vẫn phải có khai báo dependency thực tế. BOM cũng vậy: import BOM quản lý version; nó không tự thêm toàn bộ thư viện được liệt kê trong BOM vào classpath. [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html).

## 6. Bước 3: kiểm tra dependency bị thiếu có được publish không

Lấy tọa độ từ thông báo lỗi và kiểm tra trực tiếp:

```text
groupId:    com.acme.platform
artifactId: telemetry-codec
version:    2.1.0
```

Đường dẫn Maven tương ứng:

```text
com/acme/platform/telemetry-codec/2.1.0/
    telemetry-codec-2.1.0.pom
    telemetry-codec-2.1.0.jar
```

Các trường hợp:

| Quan sát | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không có POM và JAR | Component chưa publish hoặc sai GAV/version | Publish dependency trước hoặc sửa tọa độ |
| Có JAR nhưng không có POM | Bundle thiếu POM hoặc upload sai layout | Tạo release mới có POM hợp lệ |
| Có POM nhưng không có JAR | Component packaging/sidecar sai hoặc thiếu artifact chính | Kiểm tra packaging, classifier và bundle |
| Có POM/JAR nhưng consumer vẫn 404 | Repository, proxy, cache hoặc URL sai | Kiểm tra request URL và repository log |
| POM có parent không resolve | Parent GAV chưa publish hoặc version sai | Publish parent trước và sửa parent reference |
| POM import BOM không resolve | BOM GAV/version không tồn tại ở repository consumer | Publish BOM hoặc sửa version |
| POM có dependency version placeholder | POM publish chưa được interpolate/flatten đúng | Kiểm tra effective POM và POM được đóng gói |

Không chỉ kiểm tra thư viện chính. Mỗi dependency bắc cầu cũng có POM riêng và có thể kéo theo dependency tiếp theo. Lặp lại bước này cho tới khi toàn bộ nhánh graph resolve được.

## 7. Bước 4: kiểm tra scope, optional và exclusions

Maven không truyền tất cả dependency sang consumer theo cùng cách. Scope và optionality có thể khiến dependency không xuất hiện trong classpath hoặc graph của consumer.

### 7.1. Scope

| Scope trong POM của producer | Được truyền sang consumer? | Hành vi chính |
| --- | --- | --- |
| `compile` | Có, trên compile và runtime classpath | Dependency thông thường; mặc định nếu không ghi scope |
| `runtime` | Có, theo runtime semantics | Cần khi chạy, không cần để compile producer |
| `provided` | Không | Có trên compile/test classpath của producer; runtime container/JDK được kỳ vọng cung cấp |
| `test` | Không | Chỉ phục vụ test của producer |
| `system` | Không | Dùng đường dẫn local; không được resolve từ repository thông thường và không portable |
| `import` | Không phải dependency bắc cầu | Chỉ import BOM kiểu POM trong dependencyManagement để quản lý version |

Nếu producer đặt `telemetry-codec` là `provided` nhưng consumer cần thư viện đó để chạy độc lập, Maven sẽ không truyền dependency như một dependency runtime thông thường. Nếu đặt `test`, consumer hoàn toàn không nhận nó. Kiểm tra mục tiêu thật: nếu thư viện cần dependency để thực thi, dùng scope phù hợp thay vì `provided` hoặc `test`.

### 7.2. Optional dependency

Một dependency được đánh dấu:

```xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>telemetry-codec</artifactId>
  <version>2.1.0</version>
  <optional>true</optional>
</dependency>
```

sẽ không được tự động truyền sang consumer qua dependency này. Producer dùng optional khi dependency chỉ cần cho tính năng tùy chọn hoặc integration riêng. Nếu consumer dùng tính năng đó, consumer phải khai báo dependency tương ứng trực tiếp.

Đừng bỏ `optional=true` chỉ để làm hết lỗi resolve nếu dependency thật sự là tùy chọn. Hãy xác định API/runtime behavior và tài liệu hóa yêu cầu của feature.

### 7.3. Exclusions

Consumer hoặc dependency trung gian có thể loại một tọa độ khỏi nhánh graph:

```xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>telemetry-client</artifactId>
  <version>1.4.0</version>
  <exclusions>
    <exclusion>
      <groupId>com.acme.platform</groupId>
      <artifactId>telemetry-codec</artifactId>
    </exclusion>
  </exclusions>
</dependency>
```

Exclusion áp dụng trên dependency path mà nó được khai báo. Nếu cùng component được đưa vào graph qua một nhánh khác, nó vẫn có thể xuất hiện từ nhánh đó. Dùng dependency tree để tìm đúng cạnh có exclusion thay vì chỉ tìm chuỗi artifactId trong toàn POM.

Apache Maven định nghĩa optional dependency và exclusions như cơ chế kiểm soát transitivity; exclusions được đặt trên từng dependency path. [Apache Maven — Optional Dependencies and Dependency Exclusions](https://maven.apache.org/guides/introduction/introduction-to-optional-and-excludes-dependencies.html).

## 8. Bước 5: kiểm tra parent POM và BOM

Một POM có thể phụ thuộc vào parent POM hoặc import BOM. Nếu các tọa độ đó chưa tồn tại trên repository consumer đang dùng, việc resolve dependency sẽ thất bại dù JAR của thư viện chính có mặt.

### 8.1. Parent POM

Kiểm tra:

- Parent `groupId`, `artifactId`, `version`.
- Parent POM đã publish chưa.
- Parent version có đúng với version được tham chiếu không.
- POM consumer có phụ thuộc vào parent nội bộ không thể truy cập không.
- Parent POM có tiếp tục tham chiếu parent khác không.

Trong workspace producer, Maven có thể tìm parent qua `relativePath` hoặc local reactor. Consumer bên ngoài không có source tree đó. Vì vậy, parent cần được publish và có thể resolve từ repository consumer sử dụng.

### 8.2. BOM import

Ví dụ:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>telemetry-bom</artifactId>
      <version>1.4.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

Consumer cần resolve được POM của BOM. BOM quản lý version, không đóng vai trò thay thế cho POM/JAR của từng component. Nếu BOM import được nhưng một dependency được BOM quản lý chưa publish, consumer vẫn thất bại khi khai báo dependency đó.

Không import BOM được định nghĩa trong submodule của chính POM đang import; Maven không thể resolve circularity này. Khi publish, kiểm tra BOM được tạo và publish như component POM độc lập.

## 9. Bước 6: kiểm tra version conflict và dependency mediation

Một dependency có thể xuất hiện qua nhiều nhánh với version khác nhau:

```text
application
├── telemetry-client:1.4.0
│   └── telemetry-codec:2.1.0
└── telemetry-exporter:3.0.0
    └── telemetry-codec:1.9.0
```

Maven dùng quy tắc nearest definition để chọn version gần consumer nhất trong dependency tree; nếu khoảng cách bằng nhau, thứ tự khai báo có thể quyết định. Một version bị bỏ qua có thể hiện trong `dependency:tree -Dverbose`. Gradle có cơ chế conflict resolution/constraints riêng và có thể chọn version cao hơn hoặc version bị ép bởi constraint/rule.

Các dấu hiệu cần kiểm tra:

- `omitted for conflict with ...` trong Maven dependency tree.
- Version bị force hoặc constraint trong Gradle.
- Dependency management của parent/BOM ghi đè version mong đợi.
- Version được chọn tồn tại trong một repository nhưng không tồn tại trong repository mà build đang dùng.
- Một dependency bắc cầu yêu cầu version khác với version đã được publish.
- Version range hoặc dynamic version khiến graph thay đổi giữa các lần build.

Không vội thêm dependency trực tiếp để che lỗi. Trước tiên hiểu vì sao version bị chọn. Nếu cần quản lý version nhất quán, cập nhật BOM/parent hoặc dùng constraint phù hợp rồi phát hành version mới.

## 10. Bước 7: kiểm tra classifier, type và packaging

GAV thường chưa đủ nếu dependency dùng classifier hoặc type khác. Ví dụ artifact chính là:

```text
com.acme.platform:telemetry-client:1.4.0
```

nhưng producer chỉ publish:

```text
telemetry-client-1.4.0-tests.jar
telemetry-client-1.4.0-javadoc.jar
```

Consumer mặc định tìm artifact JAR không classifier. Nó không tự coi `tests` hoặc `javadoc` classifier là main JAR.

Kiểm tra dependency declaration có:

- `<type>` đúng với artifact được publish.
- `<classifier>` đúng với tên file.
- Packaging trong POM khớp artifact chính.
- Artifact phụ được attach và upload đúng layout.
- POM không khai báo classifier/type mà publisher chưa tạo.

Nếu cần một classifier cụ thể, khai báo chính xác:

```xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>telemetry-client</artifactId>
  <version>1.4.0</version>
  <type>test-jar</type>
  <classifier>tests</classifier>
</dependency>
```

Không dùng classifier của Javadoc hoặc sources như runtime dependency. Đây là artifact phục vụ tài liệu/nguồn, không thay thế main JAR.

## 11. Bước 8: kiểm tra repository và metadata cache

Ngay cả khi POM/JAR tồn tại trên Central, consumer có thể không resolve được vì đang dùng repository khác, proxy chưa đồng bộ hoặc cache đã lưu kết quả not-found.

### 11.1. Maven

Kiểm tra:

- `settings.xml` có mirror `mirrorOf=*` trỏ tới repository manager nội bộ không.
- Profile có active và chứa đúng repository không.
- Repository manager proxy có cho phép groupId đó không.
- Proxy/cache có lưu negative lookup hoặc metadata cũ không.
- URL consumer gọi có đúng Maven Repository Layout không.
- Consumer có đang chạy offline không.

Các lệnh:

```bash
# In dependency tree chi tiết, gồm các version bị loại do conflict
mvn -U dependency:tree -Dverbose

# Chỉ xem một dependency hoặc nhánh cụ thể
mvn -U dependency:tree -Dincludes=com.acme.platform:telemetry-codec

# Thử resolve một GAV và các dependency bắc cầu
mvn -U dependency:get \
  -Dartifact=com.acme.platform:telemetry-client:1.4.0 \
  -Dtransitive=true

# Xem POM hiệu lực và cấu hình repository trong project
mvn help:effective-pom
mvn help:effective-settings
```

`-U` buộc Maven kiểm tra lại các release bị thiếu và snapshot được cập nhật. Nó hữu ích khi cache đang lưu kết quả thiếu artifact, nhưng không sửa POM sai, GAV sai hoặc repository không có component. Nếu cần log chi tiết, dùng `-X` trong môi trường an toàn và loại bỏ token/credential trước khi chia sẻ.

Maven lưu cache local trong repository user (thường là `~/.m2/repository`). Chỉ xóa đúng thư mục GAV bị lỗi nếu đã xác định cache local hỏng; tránh xóa toàn bộ cache khi chưa cần thiết.

### 11.2. Gradle

Dùng các lệnh:

```bash
# Xem graph runtime
./gradlew dependencies --configuration runtimeClasspath

# Xem vì sao version của module được chọn
./gradlew dependencyInsight \
  --dependency telemetry-codec \
  --configuration runtimeClasspath

# Làm mới metadata/artifact cache rồi resolve lại
./gradlew --refresh-dependencies build

# Bật log thông tin để xem quá trình resolve
./gradlew --info build
```

Gradle cache metadata riêng theo repository. Khi metadata của một module được tìm thấy trong một repository, Gradle lấy các artifact của module đó từ cùng repository; nó không ghép POM từ repository A với JAR từ repository B như một tập nguồn chung. Vì vậy, nếu repository manager có POM nhưng thiếu JAR hoặc POM stale, build có thể fail dù một repository khác có file cần thiết.

`--refresh-dependencies` buộc Gradle kiểm tra lại metadata và artifact cache, nhưng không đồng nghĩa tải lại tất cả file. Gradle kiểm tra checksum và chỉ tải lại khi cần. Nó không sửa metadata sai được publish trên server. [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html) và [Gradle — Graph Resolution](https://docs.gradle.org/current/userguide/graph_resolution.html).

### 11.3. Gradle Module Metadata và Maven POM

Gradle có thể đọc `.module`, POM hoặc Ivy metadata. Nếu module có cả Gradle Module Metadata và Maven POM, Gradle có thể dùng `.module` để biết variants, capabilities và dependencies chi tiết hơn. Nếu metadata `.module` tham chiếu variant/artifact không còn tồn tại, Gradle có thể fail trong khi một consumer Maven chỉ đọc POM lại thành công.

Khi Gradle và Maven cho kết quả khác nhau:

1. Kiểm tra POM đã publish.
2. Kiểm tra `.module` đã publish và marker trong POM nếu có.
3. So sánh dependency graph mà từng tool dựng.
4. Kiểm tra variant/attributes và classifier/artifact file mà Gradle chọn.
5. Kiểm tra repository manager có đồng bộ POM và `.module` cùng version không.

Đừng chỉ kiểm tra JAR; metadata của Gradle có thể điều khiển variant và artifact selection. [Gradle — Supported Metadata Formats](https://docs.gradle.org/current/userguide/supported_metadata_formats.html).

## 12. Cách sửa đúng ở producer

Khi đã xác định lỗi nằm ở POM hoặc dependency metadata của thư viện đã publish:

1. Sửa source POM/build configuration.
2. Kiểm tra effective POM để bảo đảm dependency xuất hiện đúng với scope/optional/exclusions mong muốn.
3. Xác nhận dependency bắc cầu thực sự đã publish và version được tham chiếu tồn tại.
4. Tạo release version mới, ví dụ `1.4.1`.
5. Build sạch và tạo JAR, POM, sources/Javadoc, signatures và checksums theo yêu cầu.
6. Mở bundle hoặc staging output để kiểm tra POM chính xác là file sẽ được upload.
7. Upload release mới qua Central Publisher Portal.
8. Chờ validation và publish thành công.
9. Kiểm tra POM công khai của version mới.
10. Resolve từ consumer project sạch với cache trống hoặc repository cache mới.

Release đã công khai trên Maven Central là bất biến. Không thể thay nội dung POM hoặc JAR dưới cùng GAV/version. Nếu `1.4.0` thiếu dependency, phát hành `1.4.1` và hướng dẫn consumer nâng version. Nếu dependency bị thiếu là component riêng chưa từng publish, publish component đó với GAV đúng rồi kiểm tra lại consumer.

### 12.1. Nếu dependency đã publish nhưng version sai

Giả sử POM của `telemetry-client:1.4.0` yêu cầu `telemetry-codec:2.1.0`, nhưng producer chỉ publish `2.0.1`. Có hai hướng:

- Nếu `2.1.0` là version dự kiến và source tương ứng đã sẵn sàng, publish component `telemetry-codec:2.1.0`.
- Nếu POM tham chiếu sai version, sửa source và phát hành `telemetry-client:1.4.1` trỏ tới version thực tế đã publish.

Không tạo file giả hoặc đổi tên JAR `2.0.1` thành `2.1.0`. GAV phải phản ánh đúng nội dung và API của artifact.

## 13. Tình huống mẫu: JAR có, POM thiếu dependency

**Triệu chứng:** consumer thêm:

```xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>telemetry-client</artifactId>
  <version>1.4.0</version>
</dependency>
```

Maven tải `telemetry-client-1.4.0.jar`, nhưng ứng dụng không compile vì thiếu `TelemetryCodec`.

### Điều tra

1. Chạy `mvn -U dependency:tree -Dverbose`.
2. Xác định `telemetry-codec` không xuất hiện trong dependency tree.
3. Mở POM công khai `telemetry-client-1.4.0.pom`.
4. So sánh với source/effective POM của producer.
5. Phát hiện `telemetry-codec` chỉ có trong `<dependencyManagement>`, không có trong `<dependencies>`.

### Khắc phục

Sửa producer POM:

```xml
<dependencies>
  <dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>telemetry-codec</artifactId>
    <version>2.1.0</version>
  </dependency>
</dependencies>
```

Sau đó phát hành `telemetry-client:1.4.1`. Consumer đổi sang version mới và kiểm tra lại:

```bash
mvn -U dependency:tree \
  -Dincludes=com.acme.platform:telemetry-client,com.acme.platform:telemetry-codec
```

Kết quả mong đợi: dependency tree hiển thị `telemetry-client:1.4.1` và nhánh `telemetry-codec:2.1.0`; cả hai GAV đều resolve được từ repository consumer sử dụng.

## 14. Bài thực hành: truy tìm dependency bắc cầu bị thiếu

**Bối cảnh:** nhóm Acme publish:

```text
com.acme.platform:telemetry-client:1.4.0
com.acme.platform:telemetry-codec:2.1.0
com.acme.platform:telemetry-json:3.0.0
```

Consumer khai báo `telemetry-client:1.4.0`. JAR chính tải thành công, nhưng Maven báo không tìm thấy `telemetry-codec:2.1.0`.

### Phần A — Kiểm tra Central

1. Kiểm tra POM/JAR của `telemetry-client:1.4.0`.
2. Kiểm tra POM/JAR của `telemetry-codec:2.1.0`.
3. Ghi lại file nào có/không có và HTTP response.
4. Đọc dependency list trong POM của client.
5. Xác định dependency có được khai báo trong `<dependencies>` hay chỉ trong `<dependencyManagement>`.

### Phần B — Kiểm tra semantics

1. Chạy Maven dependency tree với `-Dverbose`.
2. Kiểm tra scope của `telemetry-codec`.
3. Kiểm tra `optional=true`.
4. Kiểm tra exclusions ở từng dependency path.
5. Kiểm tra parent POM và BOM.
6. Kiểm tra version conflict và classifier.

### Phần C — Kiểm tra repository và cache

1. Xem effective Maven settings và mirror.
2. Kiểm tra repository manager có proxy đúng namespace không.
3. Chạy `mvn -U dependency:get` cho GAV client với transitive.
4. Chạy Gradle `dependencyInsight` nếu consumer dùng Gradle.
5. Chạy `--refresh-dependencies` và so sánh kết quả.
6. Ghi lại repository URL thực tế và lỗi metadata/artifact.

### Phần D — Sửa và phát hành

1. Sửa producer POM để dependency được khai báo đúng.
2. Xác nhận version dependency đã tồn tại trên Central.
3. Tạo version client mới `1.4.1`.
4. Build sạch, kiểm tra POM trong bundle.
5. Publish và chờ validation.
6. Resolve từ consumer project sạch.
7. Xác nhận dependency tree đầy đủ và runtime test thành công.

### Câu hỏi đánh giá

1. Vì sao JAR chính tải được chưa chứng minh dependency graph đầy đủ?
2. POM có vai trò gì trong Maven dependency resolution?
3. Vì sao dependency trong `dependencyManagement` không tự truyền sang consumer?
4. Scope `provided` và `test` ảnh hưởng transitivity thế nào?
5. `optional=true` có nghĩa gì với consumer?
6. Exclusion được áp dụng trên toàn project hay trên một dependency path?
7. Vì sao parent POM hoặc BOM không resolve có thể làm consumer fail?
8. `dependency:tree -Dverbose` giúp phát hiện loại lỗi nào?
9. Vì sao Gradle có thể không lấy JAR từ repository khác nếu metadata đã đến từ repository đầu tiên?
10. `--refresh-dependencies` có sửa POM sai đã publish không?
11. Nếu version dependency được tham chiếu không tồn tại, nên publish component đúng version hay phát hành lại library với version tham chiếu đúng?
12. Vì sao phải tăng version của thư viện chính khi sửa POM đã công khai?

**Đáp án gợi ý:**

| Câu | Đáp án |
| --- | --- |
| 1 | JAR chỉ chứa binary; metadata POM/module còn mô tả các dependency cần resolve. |
| 2 | POM cung cấp GAV, parent, dependencies, scope, optionality, exclusions và dependency management. |
| 3 | `dependencyManagement` quản lý version/metadata; nó không thêm dependency vào graph. |
| 4 | `provided` và `test` không truyền như compile/runtime dependency thông thường. |
| 5 | Dependency chỉ phục vụ tính năng tùy chọn và không tự động truyền sang consumer. |
| 6 | Trên dependency path nơi exclusion được khai báo; nhánh khác vẫn có thể đưa component vào graph. |
| 7 | Consumer cần resolve metadata parent/BOM để đọc effective model hoặc version management. |
| 8 | Version conflict, dependency bị omitted, nhánh nào đưa dependency vào graph và scope được chọn. |
| 9 | Gradle gắn module metadata với repository cung cấp metadata và lấy artifact của module từ cùng repository đó. |
| 10 | Không. Nó chỉ refresh cache; metadata sai trên server vẫn sai. |
| 11 | Publish component đúng GAV nếu version đó là version dự kiến; nếu metadata tham chiếu sai thì sửa và phát hành version mới của library. |
| 12 | Release đã công khai bất biến; POM mới phải gắn với GAV/version mới. |

## 15. Checklist trước khi kết luận lỗi đã được sửa

**Producer metadata**

- [ ] POM đã publish tồn tại và XML hợp lệ.
- [ ] GAV trong POM trùng GAV của artifact.
- [ ] Dependencies cần truyền sang consumer nằm trong `<dependencies>`.
- [ ] Scope và optionality phù hợp với compile/runtime behavior.
- [ ] Exclusions không loại nhầm dependency.
- [ ] Parent POM và BOM có thể resolve.
- [ ] Version dependency, type và classifier đều đúng.
- [ ] Gradle `.module` và Maven POM nhất quán nếu cả hai được publish.

**Repository và consumer**

- [ ] POM/JAR của từng GAV bị thiếu đã được kiểm tra trực tiếp.
- [ ] Consumer dùng đúng repository/mirror.
- [ ] Repository manager proxy không block nhầm namespace.
- [ ] Maven/Gradle không chạy offline ngoài dự kiến.
- [ ] Cache được refresh sau khi repository/metadata đã sửa.
- [ ] Dependency tree/insight cho thấy version và path đúng.

**Release và kiểm chứng**

- [ ] Không sửa GAV đã công khai.
- [ ] Version mới được build sạch và publish đủ POM/JAR/sidecar.
- [ ] Portal validation đạt và deployment đã PUBLISHED.
- [ ] POM công khai của version mới có dependencies đúng.
- [ ] Consumer project sạch resolve được toàn bộ graph.
- [ ] Compile/test/runtime smoke test đều đạt.

## 16. Tài liệu tham khảo chính thức

- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM bắt buộc, GAV và khuyến nghị khai báo dependencies chính xác để consumer resolve transitive dependencies.
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): scope, transitivity, dependency management và version mediation.
- [Apache Maven — Optional Dependencies and Exclusions](https://maven.apache.org/guides/introduction/introduction-to-optional-and-excludes-dependencies.html): optional dependencies và exclusions theo dependency path.
- [Apache Maven — Dependency Plugin: tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): xem dependency graph và version conflict.
- [Apache Maven — Dependency Plugin: get](https://maven.apache.org/plugins/maven-dependency-plugin/get-mojo.html): kiểm tra resolve một GAV từ repository.
- [Gradle — Dependency Resolution](https://docs.gradle.org/current/userguide/dependency_resolution.html): graph resolution và artifact resolution.
- [Gradle — Graph Resolution](https://docs.gradle.org/current/userguide/graph_resolution.html): metadata retrieval, repository selection và dependency graph.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): metadata cache, repository-specific cache và `--refresh-dependencies`.
- [Gradle — Supported Metadata Formats](https://docs.gradle.org/current/userguide/supported_metadata_formats.html): POM, Gradle Module Metadata và vai trò metadata trong transitive dependencies.

Các GAV, namespace và version trong bài là ví dụ. Khi vận hành thật, dùng POM đã công khai và log resolve của consumer làm bằng chứng; không kết luận dependency đã được phát hành chỉ từ việc thấy JAR chính trong repository.
