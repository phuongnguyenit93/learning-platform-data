# Khai báo tọa độ và packaging đúng với thành phần được phát hành

Khi phát hành một thư viện JVM lên Maven Central, hai quyết định trong POM xác định người dùng sẽ tìm và nhận thành phần nào: **tọa độ Maven (GAV)** và **kiểu đóng gói (packaging)**. GAV chỉ ra nhóm, tên artifact và phiên bản; packaging mô tả loại sản phẩm build tạo ra và các bước Maven chạy để tạo sản phẩm đó.

Nếu GAV không khớp namespace, version hoặc đường dẫn repository, consumer không thể resolve đúng artifact. Nếu packaging không phản ánh thành phần thực tế, Maven có thể chạy sai lifecycle, tạo sai loại tệp hoặc phát hành một POM/JAR không đúng mục đích. Một dự án có thể build thành công tại máy tác giả nhưng vẫn phát hành sai tọa độ hay bundle thiếu thành phần.

Bài học thuộc chương **POM xuất bản** của dịch vụ quản lý vòng đời thư viện JVM: định danh GAV, xác minh namespace, chuẩn bị POM, ký artifact và kiểm chứng bản phát hành. Trọng tâm là khai báo tọa độ và packaging phù hợp với thứ mà consumer sẽ tải.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt vai trò của `groupId`, `artifactId` và `version`.
2. Chọn GAV ổn định, phù hợp namespace đã xác minh và chính sách version của dự án.
3. Tính đường dẫn artifact theo Maven Repository Layout và đọc tên file phát hành.
4. Giải thích `<packaging>` tác động đến sản phẩm build và lifecycle binding như thế nào.
5. Chọn packaging phù hợp cho JAR library, parent/aggregator POM, BOM và Maven plugin.
6. Phân biệt project packaging với dependency `<type>` và `<classifier>`.
7. Kiểm tra POM hiệu lực, tệp build đầu ra và nội dung bundle trước khi publish lên Central Publisher Portal.

## 2. GAV là địa chỉ của một phiên bản artifact

Một tọa độ Maven thường được viết dưới dạng:

```text
groupId:artifactId:version
com.example.platform:telemetry-core:1.4.0
```

| Thành phần | Ý nghĩa | Ví dụ | Quyết định khi thiết kế |
| --- | --- | --- | --- |
| `groupId` | Nhóm hoặc namespace phát hành | `com.example.platform` | Chọn phần namespace mà tổ chức/tài khoản có quyền sử dụng |
| `artifactId` | Tên thành phần bên trong nhóm | `telemetry-core` | Đặt tên ngắn, ổn định và mô tả vai trò module |
| `version` | Phiên bản cụ thể của thành phần | `1.4.0` | Thể hiện mức thay đổi và tuân theo chính sách release |

GAV trả lời ba câu hỏi: ai phát hành, thành phần nào và phiên bản nào. Nó không tự mô tả nguồn mã, license, API, nội dung JAR hoặc chữ ký. Những thông tin đó cần metadata và bằng chứng riêng.

Ví dụ, hai module cùng thuộc một tổ chức có thể có GAV:

```text
com.example.platform:telemetry-core:1.4.0
com.example.platform:telemetry-json:1.4.0
```

Chúng dùng chung `groupId` và `version` nhưng là hai `artifactId` khác nhau, vì có trách nhiệm và dependency graph khác nhau.

### 2.1. Chọn groupId phù hợp namespace

`groupId` thường dựa trên tên miền viết ngược, ví dụ chủ sở hữu `example.com` có thể sử dụng namespace `com.example`. Một tài khoản hoặc tổ chức trên nền tảng lưu trữ mã nguồn có thể được cấp một namespace riêng, chẳng hạn `io.github.examplepublisher`, theo cơ chế xác minh tương ứng của Central Publisher Portal.

Trước khi chọn groupId:

- Kiểm tra namespace được khai báo và đã xác minh trong Central Publisher Portal.
- Bảo đảm `groupId` của POM nằm trong phạm vi mà publisher được phép phát hành.
- Thống nhất cách đặt tên giữa các module để consumer nhận ra cùng một hệ sinh thái.
- Không chọn groupId chỉ vì nó chưa xuất hiện trong một kết quả tìm kiếm; sự vắng mặt của artifact không chứng minh bạn có quyền phát hành namespace đó.

**Namespace và groupId liên quan chặt chẽ nhưng không phải lúc nào cũng là cùng một khái niệm nghiệp vụ.** Portal xác minh quyền sở hữu namespace; tọa độ trong POM dùng groupId để định danh artifact. Khi đăng ký, hãy làm theo quy tắc mapping và trạng thái xác minh được Portal hiển thị.

### 2.2. Chọn artifactId ổn định

ArtifactId xác định module cụ thể trong nhóm. Nên dùng chữ thường, dấu gạch ngang để phân tách từ và giữ tên nhất quán qua các phiên bản:

- `telemetry-core`: API/lõi dùng chung.
- `telemetry-json`: tích hợp JSON.
- `telemetry-spring-boot-starter`: module tích hợp Spring Boot.
- `telemetry-maven-plugin`: plugin chạy trong Maven.

Tránh nhét version vào artifactId như `telemetry-core-v1` khi version đã được biểu diễn ở trường `<version>`. Đổi artifactId tạo ra một tọa độ khác và khiến consumer phải thay dependency declaration.

### 2.3. Chọn version phát hành

Version nên tuân theo chính sách có thể giải thích cho consumer. Semantic Versioning là một quy ước phổ biến:

- MAJOR: thay đổi không tương thích API/hành vi.
- MINOR: thêm chức năng tương thích ngược.
- PATCH: sửa lỗi tương thích ngược.

Ví dụ `1.4.0` → `1.4.1` cho một bản sửa lỗi, nếu chính sách của dự án dùng SemVer. Maven không bắt buộc mọi version phải tuân theo SemVer; Maven có quy tắc so sánh chuỗi version riêng.

Central Repository dành cho bản release, không chấp nhận version kết thúc bằng `-SNAPSHOT` theo chính sách phát hành hiện hành. `1.4.0-SNAPSHOT` phù hợp cho quá trình phát triển ở repository snapshot; khi công bố release, chọn version cụ thể như `1.4.0`. Một release đã công bố là bất biến, nên sửa nội dung cần tạo version mới.

## 3. GAV trong POM và cơ chế kế thừa

POM tối thiểu của một thư viện JAR có thể bắt đầu như sau:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example.platform</groupId>
  <artifactId>telemetry-core</artifactId>
  <version>1.4.0</version>
  <packaging>jar</packaging>
</project>
```

`<modelVersion>4.0.0</modelVersion>` là phiên bản mô hình POM. Ba trường GAV ở cấp project xác định tọa độ. `<packaging>jar</packaging>` nói project sẽ tạo JAR và dùng lifecycle binding tương ứng.

Nếu không khai báo `<packaging>`, Maven mặc định dùng `jar`. Khi xuất bản, nên khai báo tường minh packaging khác mặc định để người review thấy rõ loại thành phần. Với JAR mặc định, có thể bỏ trường này, nhưng khai báo rõ cũng giúp tránh nhầm lẫn khi dự án thay đổi cấu trúc.

### 3.1. Kế thừa groupId và version từ parent

Trong một dự án nhiều module, module con có thể kế thừa `groupId` và `version` từ parent:

```xml
<!-- parent pom.xml -->
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example.platform</groupId>
  <artifactId>telemetry-parent</artifactId>
  <version>1.4.0</version>
  <packaging>pom</packaging>

  <modules>
    <module>telemetry-core</module>
    <module>telemetry-json</module>
  </modules>
</project>
```

POM của module con:

```xml
<!-- telemetry-core/pom.xml -->
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>

  <parent>
    <groupId>com.example.platform</groupId>
    <artifactId>telemetry-parent</artifactId>
    <version>1.4.0</version>
    <relativePath>../pom.xml</relativePath>
  </parent>

  <artifactId>telemetry-core</artifactId>
  <packaging>jar</packaging>
</project>
```

Module con có GAV hiệu lực:

```text
com.example.platform:telemetry-core:1.4.0
```

`groupId` và `version` được kế thừa; `artifactId` của module con phải khai báo. Khi phát hành, hãy kiểm tra **effective POM** để xác nhận tọa độ cuối cùng thay vì chỉ đọc vài dòng đầu của POM nguồn.

### 3.2. Parent và aggregator không đồng nghĩa

Một POM có thể đóng vai trò parent để module con kế thừa cấu hình, và/hoặc aggregator để gom các module trong cùng reactor qua `<modules>`. Hai khái niệm này độc lập:

- Parent relationship dùng `<parent>` trong POM con.
- Aggregation dùng `<modules>` trong POM gốc để Maven build nhiều module trong một reactor.
- Một POM có thể làm cả hai, nhưng không bắt buộc.
- Nếu POM của artifact con tham chiếu parent đã publish, consumer cần có thể resolve parent POM đó. Vì vậy cần phát hành parent POM với đúng tọa độ và version, trừ khi dự án dùng một cách đóng gói POM khác có chủ đích.

## 4. Tọa độ được ánh xạ thành đường dẫn repository như thế nào?

Maven Repository Layout chuyển tọa độ thành đường dẫn file. Quy tắc phổ biến:

```text
<repository>/
  <groupId đổi dấu chấm thành dấu gạch chéo>/
    <artifactId>/
      <version>/
        <artifactId>-<version>[-<classifier>].<extension>
```

Với GAV `com.example.platform:telemetry-core:1.4.0`, thư mục phát hành là:

```text
com/example/platform/telemetry-core/1.4.0/
```

Các file thường thấy trong thư mục này:

```text
telemetry-core-1.4.0.pom
telemetry-core-1.4.0.jar
telemetry-core-1.4.0-sources.jar
telemetry-core-1.4.0-javadoc.jar
telemetry-core-1.4.0.pom.asc
telemetry-core-1.4.0.jar.asc
...
```

POM của project có extension `pom`. Artifact chính của project JAR có extension `jar`. Source và Javadoc là artifact đính kèm dùng classifier `sources` và `javadoc`. Chữ ký và checksum có hậu tố tương ứng.

Công thức đặt tên:

```text
<artifactId>-<version>.<extension>
<artifactId>-<version>-<classifier>.<extension>
```

Ví dụ:

```text
telemetry-core-1.4.0.jar
telemetry-core-1.4.0-sources.jar
telemetry-core-1.4.0-javadoc.jar
telemetry-core-1.4.0.pom
```

**Điểm quan trọng:** packaging không xuất hiện như một phần của GAV. Packaging ảnh hưởng artifact chính và lifecycle; extension/classifier mô tả file cụ thể được lưu trong repository. Vì vậy không ghép chữ `jar` vào tọa độ như `com.example.platform:telemetry-core:jar:1.4.0` rồi gọi đó là GAV. Một số đầu ra Maven hiển thị packaging ở giữa để tiện đọc, nhưng GAV chuẩn vẫn là groupId, artifactId và version.

## 5. Packaging là gì và nó điều khiển điều gì?

`<packaging>` là trường ở cấp project trong POM. Nó mô tả loại artifact project tạo ra và giúp Maven chọn lifecycle mapping phù hợp. Mỗi packaging có các goal plugin được gắn vào các phase mặc định.

| Packaging | Thành phần đầu ra điển hình | Mục đích |
| --- | --- | --- |
| `jar` | JAR | Thư viện Java/JVM hoặc ứng dụng chạy bằng classpath |
| `pom` | POM | Parent POM, aggregator POM, BOM hoặc metadata-only project |
| `maven-plugin` | JAR plugin cùng plugin descriptor | Plugin mở rộng chức năng Maven |
| `war` | WAR | Ứng dụng web triển khai vào servlet container |
| `ear` | EAR | Gói ứng dụng enterprise chứa module thành phần |
| `ejb` | EJB JAR | Thành phần Enterprise JavaBeans trong hệ thống phù hợp |
| `rar` | RAR | Resource adapter archive |
| Packaging tùy biến | Theo extension/lifecycle mapping được cung cấp | Kiểu artifact riêng do plugin hoặc build extension định nghĩa |

Maven core hiện tài liệu hóa các packaging phổ biến như `pom`, `jar`, `maven-plugin`, `ejb`, `war`, `ear` và `rar`. Các kiểu khác có thể được cung cấp bởi plugin/build extension. Không chọn một tên packaging chỉ vì nó nghe có vẻ đúng; Maven phải có lifecycle mapping và artifact handler phù hợp để biết cách build và đặt tên file.

### 5.1. Packaging jar

`jar` là packaging mặc định và phổ biến nhất cho thư viện JVM. Lifecycle thường liên kết các goal như:

| Phase | Goal thường được liên kết |
| --- | --- |
| `process-resources` | `resources:resources` |
| `compile` | `compiler:compile` |
| `test-compile` | `compiler:testCompile` |
| `test` | `surefire:test` |
| `package` | `jar:jar` |
| `install` | `install:install` |
| `deploy` | `deploy:deploy` |

Vì thế `mvn package` tạo JAR chính trong thư mục `target/`. Để phát hành thư viện Java thông thường, `jar` thường là lựa chọn phù hợp.

Ví dụ:

```xml
<groupId>com.example.platform</groupId>
<artifactId>telemetry-core</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
```

Không dùng packaging `pom` chỉ vì POM dễ tạo hơn. Nếu thành phần thực sự chứa bytecode cần consumer sử dụng, artifact chính phải là JAR phù hợp.

### 5.2. Packaging pom

`pom` dùng khi sản phẩm chính là metadata POM, không phải JAR runtime. Các trường hợp điển hình:

- Parent POM chia sẻ cấu hình compiler, plugin, properties và dependency management.
- Aggregator POM gom các module qua `<modules>`.
- BOM định nghĩa tập version đã kiểm thử trong `<dependencyManagement>`.
- POM chỉ mô tả một thành phần hoặc quan hệ mà không đóng gói code.

Packaging `pom` không tạo JAR class chứa code. Lifecycle của nó không chạy các bước compile/test/package giống một project `jar`; các phase install/deploy vẫn có thể cài và phát hành POM.

**Parent, aggregator và BOM là vai trò của POM, không phải ba giá trị packaging khác nhau.** Cả ba thường dùng `<packaging>pom</packaging>`, nhưng cấu trúc và cách consumer sử dụng chúng khác nhau.

### 5.3. Packaging maven-plugin

Nếu thành phần được phát hành là một plugin Maven, dùng packaging `maven-plugin` để Maven áp dụng lifecycle binding tạo plugin descriptor cùng JAR plugin.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.build</groupId>
  <artifactId>quality-check-maven-plugin</artifactId>
  <version>1.0.0</version>
  <packaging>maven-plugin</packaging>

  <name>Quality Check Maven Plugin</name>
  <description>Example Maven plugin for project checks</description>
  <url>https://example.com/quality-check-maven-plugin</url>

  <dependencies>
    <dependency>
      <groupId>org.apache.maven</groupId>
      <artifactId>maven-plugin-api</artifactId>
      <version>3.9.9</version>
      <scope>provided</scope>
    </dependency>
  </dependencies>
</project>
```

Ví dụ này chỉ minh họa packaging và dependency API của Maven; plugin thực tế cần khai báo goal/mojo, annotation hoặc descriptor, cấu hình plugin tools và kiểm thử bằng plugin testing harness. Packaging `maven-plugin` không phải lựa chọn thay thế cho `jar` của một thư viện Java thông thường.

### 5.4. Packaging war, ear và các loại khác

`war`, `ear`, `ejb` và `rar` mô tả các thành phần phục vụ kiểu triển khai Java enterprise/web cụ thể. Nếu thành phần dự định phân phối là một web application WAR, khai báo `war` để lifecycle đóng gói đúng cấu trúc. Nếu sản phẩm là thư viện được ứng dụng khác import class trực tiếp, thông thường nó nên là JAR, không phải WAR chỉ vì dự án có một servlet.

Một packaging tùy biến chỉ hoạt động khi build có plugin/extension cung cấp lifecycle mapping và cách tạo artifact. Khi dùng packaging không phổ biến, phải xác minh plugin có mặt trong môi trường CI, file thực tế được tạo ra, artifact handler xác định extension đúng và Central chấp nhận bundle.

## 6. Packaging, dependency type và classifier khác nhau ra sao?

Ba thuật ngữ này dễ bị nhầm vì đều ảnh hưởng đến tên file artifact, nhưng chúng nằm ở các vị trí khác nhau:

| Thuộc tính | Nằm ở đâu? | Vai trò |
| --- | --- | --- |
| `<packaging>` | POM của project | Loại sản phẩm project tạo ra và lifecycle mapping |
| `<type>` | Một dependency declaration | Loại artifact mà project đang yêu cầu; được artifact handler ánh xạ sang extension và đôi khi classifier |
| `<classifier>` | Một dependency declaration hoặc artifact đính kèm | Phân biệt biến thể khác của cùng GAV, ví dụ sources, javadoc, tests |

Ví dụ project có packaging `jar` tạo artifact chính:

```xml
<packaging>jar</packaging>
```

Consumer khai báo dependency JAR thông thường:

```xml
<dependency>
  <groupId>com.example.platform</groupId>
  <artifactId>telemetry-core</artifactId>
  <version>1.4.0</version>
</dependency>
```

`<type>jar</type>` được mặc định, nên không cần viết. Khi consumer cần một artifact đính kèm, chẳng hạn JAR chứa test utilities:

```xml
<dependency>
  <groupId>com.example.platform</groupId>
  <artifactId>telemetry-core</artifactId>
  <version>1.4.0</version>
  <type>test-jar</type>
  <scope>test</scope>
</dependency>
```

Type `test-jar` được Maven artifact handler ánh xạ sang extension `jar` và classifier `tests`. Có thể viết tường minh:

```xml
<dependency>
  <groupId>com.example.platform</groupId>
  <artifactId>telemetry-core</artifactId>
  <version>1.4.0</version>
  <classifier>tests</classifier>
  <type>jar</type>
  <scope>test</scope>
</dependency>
```

Hai cách biểu diễn có thể tương đương khi artifact handler của Maven ánh xạ `test-jar` như trên. Khi cần hiểu chính xác file Maven resolve, hãy kiểm tra type handler thay vì mặc định rằng `type` luôn chính là đuôi file.

### 6.1. Sources và Javadoc là classifier

Source và Javadoc JAR thường là artifact đính kèm cho cùng GAV:

```text
com.example.platform:telemetry-core:1.4.0
  main artifact: telemetry-core-1.4.0.jar
  classifier=sources: telemetry-core-1.4.0-sources.jar
  classifier=javadoc: telemetry-core-1.4.0-javadoc.jar
```

Chúng không đòi hỏi project đổi packaging từ `jar` sang `sources` hoặc `javadoc`. Maven Source Plugin và Maven Javadoc Plugin tạo các JAR đính kèm, thường thông qua lifecycle của bản release.

## 7. Chọn packaging đúng theo sản phẩm thực tế

| Thành phần muốn phát hành | GAV ví dụ | Packaging nên chọn | Consumer sử dụng |
| --- | --- | --- | --- |
| Thư viện API Java | `com.example:telemetry-core:1.4.0` | `jar` | Thêm dependency và import class |
| Module tích hợp JSON | `com.example:telemetry-json:1.4.0` | `jar` | Thêm module khi cần chức năng JSON |
| Parent POM | `com.example:telemetry-parent:1.4.0` | `pom` | Khai báo `<parent>` |
| BOM quản lý phiên bản | `com.example:telemetry-bom:1.4.0` | `pom` | Import trong `dependencyManagement` |
| Aggregator dự án | `com.example:telemetry-reactor:1.4.0` | `pom` | Thường dùng trong build/release nhiều module |
| Maven plugin | `com.example.build:quality-check-maven-plugin:1.0.0` | `maven-plugin` | Khai báo trong `<build><plugins>` |
| Web application | `com.example:admin-console:1.0.0` | `war` | Triển khai vào môi trường web phù hợp |

Đừng chọn packaging dựa trên cách gọi tên sản phẩm. Hãy xác định artifact consumer cần tải: JAR chứa class, POM quản lý version, Maven plugin, WAR triển khai hay loại khác.

### 7.1. Ví dụ BOM

Một BOM dùng packaging `pom` và tập trung quản lý phiên bản:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.platform</groupId>
  <artifactId>telemetry-bom</artifactId>
  <version>1.4.0</version>
  <packaging>pom</packaging>

  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>com.example.platform</groupId>
        <artifactId>telemetry-core</artifactId>
        <version>1.4.0</version>
      </dependency>
      <dependency>
        <groupId>com.example.platform</groupId>
        <artifactId>telemetry-json</artifactId>
        <version>1.4.0</version>
      </dependency>
    </dependencies>
  </dependencyManagement>
</project>
```

Consumer import BOM:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.example.platform</groupId>
      <artifactId>telemetry-bom</artifactId>
      <version>1.4.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>com.example.platform</groupId>
    <artifactId>telemetry-core</artifactId>
  </dependency>
</dependencies>
```

BOM không kéo `telemetry-core` vào classpath chỉ vì nó xuất hiện trong `dependencyManagement`. Nó cung cấp version cho dependency khi consumer khai báo module đó. Do đó, BOM là một artifact POM độc lập cần có GAV và được phát hành để consumer có thể resolve.

### 7.2. Parent POM và BOM có thể kết hợp nhưng không cùng mục tiêu

Parent POM thường chia sẻ plugin configuration, properties, repositories, compiler settings, dependency management và các quy tắc build. BOM tập trung vào quản lý version dependency và được import qua `type=pom`, `scope=import`.

Một POM có thể vừa là parent vừa có `dependencyManagement` như BOM, nhưng nên đặt tên và tài liệu rõ ràng để consumer hiểu cách sử dụng. Nếu cần BOM nhẹ cho nhiều hệ build, tách riêng artifact BOM khỏi parent build nội bộ thường giúp giảm cấu hình không cần thiết được kế thừa.

## 8. POM phát hành cần đồng bộ với GAV và packaging

Một POM có tọa độ đúng vẫn chưa đủ để phát hành lên Maven Central. Người dùng cần metadata để hiểu thành phần, license, nhà phát triển và repository mã nguồn. Ví dụ dưới đây mở rộng POM JAR `telemetry-core`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example.platform</groupId>
  <artifactId>telemetry-core</artifactId>
  <version>1.4.0</version>
  <packaging>jar</packaging>

  <name>Telemetry Core</name>
  <description>Core APIs for application telemetry</description>
  <url>https://example.com/telemetry</url>

  <licenses>
    <license>
      <name>Apache License, Version 2.0</name>
      <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
    </license>
  </licenses>

  <developers>
    <developer>
      <id>examplepublisher</id>
      <name>Example Platform Team</name>
      <url>https://example.com/team</url>
    </developer>
  </developers>

  <scm>
    <connection>scm:git:https://github.com/examplepublisher/telemetry.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/examplepublisher/telemetry.git</developerConnection>
    <url>https://github.com/examplepublisher/telemetry</url>
    <tag>telemetry-core-1.4.0</tag>
  </scm>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
</project>
```

Thông tin tên, URL, license, developers và SCM trong ví dụ là dữ liệu giả định. Khi áp dụng, phải thay bằng thông tin thật, đặc biệt không khai báo license mà dự án không có quyền sử dụng.

### 8.1. Những điểm phải khớp

| Kiểm tra | POM | Artifact/release |
| --- | --- | --- |
| Group | `groupId` | Namespace và thư mục group trong repository |
| Tên module | `artifactId` | Tiền tố tên file artifact |
| Phiên bản | `version` | Thư mục version và hậu tố file |
| Loại sản phẩm | `packaging` | Extension/loại artifact chính được build |
| Parent | `parent` | Parent POM có thể resolve theo tọa độ và version |
| SCM tag | `scm/tag` | Git tag trỏ đến source tạo release |
| Sources/Javadoc | Plugin/attached artifacts | File có classifier tương ứng |
| POM metadata | `name`, `description`, `url`, `licenses`, `developers`, `scm` | POM công bố cho consumer |

Không dùng tọa độ khác nhau giữa POM, Git tag, release notes và bundle. Một release có thể chứa nhiều module, nhưng từng module có GAV riêng và packaging phù hợp.

## 9. Kiểm tra tọa độ và packaging trước khi publish

Trước hết kiểm tra POM đã được Maven đọc và các giá trị hiệu lực:

```bash
mvn -q help:evaluate -Dexpression=project.groupId -DforceStdout
mvn -q help:evaluate -Dexpression=project.artifactId -DforceStdout
mvn -q help:evaluate -Dexpression=project.version -DforceStdout
mvn -q help:evaluate -Dexpression=project.packaging -DforceStdout
```

Tạo effective POM để xem các trường được kế thừa từ parent và cấu hình profile:

```bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
```

Kiểm tra cấu trúc project và file được tạo:

```bash
mvn -B clean verify
mvn -B package
```

Với packaging `jar`, kiểm tra JAR chính:

```bash
jar tf target/telemetry-core-1.4.0.jar
```

Xác nhận JAR có class/resource mong đợi. Với `pom`, kiểm tra POM được cài đặt/đóng gói và dependencyManagement hoặc modules đúng. Với `maven-plugin`, kiểm tra plugin descriptor được tạo và goal có thể được Maven nhận diện. Với `war`, kiểm tra nội dung web archive theo cấu trúc triển khai.

Sau khi đã cấu hình plugin tạo sources/Javadoc và chữ ký, kiểm tra các tệp release dự kiến trong thư mục output/staging:

```text
telemetry-core-1.4.0.pom
telemetry-core-1.4.0.jar
telemetry-core-1.4.0-sources.jar
telemetry-core-1.4.0-javadoc.jar
telemetry-core-1.4.0.pom.asc
telemetry-core-1.4.0.jar.asc
telemetry-core-1.4.0-sources.jar.asc
telemetry-core-1.4.0-javadoc.jar.asc
```

Danh sách trên minh họa JAR library thông thường. BOM/parent packaging `pom` có POM là artifact chính và được miễn yêu cầu sources/Javadoc JAR theo hướng dẫn Central hiện hành. Với packaging khác `pom`, kiểm tra yêu cầu sources/Javadoc cho thành phần thực tế; đừng tự suy rằng mọi loại archive đều được miễn.

### 9.1. Kiểm tra consumer

Một phép thử có giá trị là tạo project Maven riêng, chỉ khai báo GAV release và xem Maven có resolve đúng loại artifact hay không. Với JAR library:

```xml
<dependency>
  <groupId>com.example.platform</groupId>
  <artifactId>telemetry-core</artifactId>
  <version>1.4.0</version>
</dependency>
```

Chạy:

```bash
mvn dependency:tree
mvn test
```

Nếu artifact là BOM, thử import trong `dependencyManagement`. Nếu artifact là Maven plugin, khai báo trong `build/plugins` và gọi goal của plugin. Consumer test giúp phát hiện lỗi tọa độ, packaging và metadata mà một lệnh build đơn lẻ ở publisher có thể bỏ sót.

## 10. Các lỗi khai báo phổ biến

| Lỗi | Biểu hiện | Cách xử lý |
| --- | --- | --- |
| Sai groupId/namespace | Portal từ chối quyền hoặc consumer không tìm được tọa độ dự kiến | Xác minh namespace và đối chiếu POM hiệu lực |
| Sai artifactId | Consumer khai báo theo tên tài liệu nhưng repository chứa tên khác | Chốt tên module trước khi publish, kiểm tra tên file |
| Version còn `-SNAPSHOT` | Central từ chối bản phát hành | Dùng version release cụ thể và tag tương ứng |
| POM con không resolve được parent | Consumer tải JAR nhưng Maven không dựng được effective POM | Publish parent POM trước/cùng bundle và xác nhận parent GAV |
| Dùng `pom` cho thư viện có bytecode | Không có JAR chính để consumer import class | Chọn `jar` hoặc packaging phù hợp với sản phẩm |
| Dùng `jar` cho BOM thuần metadata | Maven chạy lifecycle JAR nhưng project không có code/artifact chính đúng mục đích | Chuyển sang `pom` và khai báo `dependencyManagement` |
| Nhầm packaging với dependency type | Khai báo `<packaging>test-jar</packaging>` hoặc nghĩ classifier đổi packaging | Dùng packaging ở project, type/classifier ở dependency |
| Dùng custom packaging nhưng thiếu extension | Maven không nhận lifecycle mapping hoặc không tạo đúng file | Khai báo build extension/plugin cung cấp packaging và ghim version |
| File đầu ra không khớp POM | Bundle thiếu artifact chính hoặc extension sai | Kiểm tra lifecycle binding, plugin output và staging directory |
| Chỉ có JAR, thiếu POM/sources/Javadoc/signature | Portal validation thất bại hoặc consumer thiếu metadata | Hoàn thiện bundle theo yêu cầu Central cho loại packaging |

## 11. Bài thực hành: chọn GAV và packaging cho bốn thành phần

Một nhóm phát triển hệ sinh thái `event-stream` có các thành phần sau:

| Thành phần | Nội dung | Mục tiêu phát hành |
| --- | --- | --- |
| Core API | Class Java dùng chung, có public API | Consumer thêm vào dependency để compile/run |
| JSON adapter | Module chuyển đổi object sang JSON | Consumer chỉ thêm khi dùng tính năng JSON |
| Version catalog | Tập version của Core và JSON adapter | Consumer import để quản lý version đồng bộ |
| Build checker | Plugin kiểm tra cấu hình Maven | Consumer khai báo trong build plugins |

Hãy thiết kế GAV cho từng thành phần dưới namespace giả định `io.github.examplepublisher`, version `2.0.0`. Chọn packaging và giải thích:

1. Vì sao Core API và JSON adapter nên là hai JAR riêng?
2. Vì sao version catalog là POM packaging và không tạo JAR?
3. Vì sao build checker cần packaging `maven-plugin`?
4. GAV nào được consumer khai báo trong `<dependencies>`, GAV nào nằm trong `<dependencyManagement>`, và GAV nào nằm trong `<build><plugins>`?
5. Nếu POM của Core API kế thừa từ parent POM, cần publish thêm artifact nào để consumer resolve POM?
6. File nào cần có trong bundle Central của JAR library, và loại artifact nào được miễn sources/Javadoc theo hướng dẫn hiện hành?

**Gợi ý lời giải:**

| Thành phần | GAV gợi ý | Packaging | Cách consumer dùng |
| --- | --- | --- | --- |
| Core API | `io.github.examplepublisher:event-stream-core:2.0.0` | `jar` | `<dependencies>` |
| JSON adapter | `io.github.examplepublisher:event-stream-json:2.0.0` | `jar` | `<dependencies>` khi cần |
| Version catalog/BOM | `io.github.examplepublisher:event-stream-bom:2.0.0` | `pom` | `<dependencyManagement>` với type `pom`, scope `import` |
| Build checker | `io.github.examplepublisher:event-stream-maven-plugin:2.0.0` | `maven-plugin` | `<build><plugins>` |

Nếu Core API có parent POM `io.github.examplepublisher:event-stream-parent:2.0.0`, phải bảo đảm parent có thể resolve trong repository mà consumer truy cập. Với Central, bundle nên chứa POM parent cùng các module con nếu POM con tham chiếu nó. JAR library cần POM, JAR chính, sources/Javadoc JAR, chữ ký và checksum theo yêu cầu hiện hành. POM packaging như BOM/parent được miễn yêu cầu sources/Javadoc JAR; các file POM vẫn cần metadata, chữ ký và checksum.

## 12. Checklist review trước khi tạo release

- [ ] `groupId` nằm trong namespace publisher đã xác minh.
- [ ] `artifactId` mô tả đúng module và ổn định.
- [ ] `version` là release cụ thể, không kết thúc bằng `-SNAPSHOT`.
- [ ] `packaging` phản ánh đúng loại artifact thực tế.
- [ ] Parent, aggregator và BOM có vai trò/cấu trúc rõ ràng.
- [ ] Consumer declaration dùng đúng GAV và đúng cách (`dependencies`, `dependencyManagement` hoặc `build/plugins`).
- [ ] `<type>` và `<classifier>` chỉ dùng cho dependency/artifact đính kèm đúng mục đích.
- [ ] Effective POM có tọa độ mong đợi sau kế thừa/profile.
- [ ] File output và Maven Repository Layout khớp GAV, extension, classifier.
- [ ] POM có metadata dự án, license, developer và SCM chính xác.
- [ ] Bundle có các file bắt buộc theo packaging, kèm chữ ký/checksum.
- [ ] Một consumer độc lập resolve và sử dụng được artifact sau khi publish.

## 13. Tài liệu tham khảo chính thức

- [Apache Maven — Maven Coordinates và Packaging trong POM Reference](https://maven.apache.org/pom.html): ý nghĩa groupId, artifactId, version, packaging, classifier và type.
- [Apache Maven — Maven Artifacts](https://maven.apache.org/repositories/artifacts.html): các thuộc tính coordinate, GAV, classifier và extension.
- [Apache Maven — Maven Repository Layout](https://maven.apache.org/repositories/layout.html): cách chuyển groupId/artifactId/version/classifier/extension thành đường dẫn file.
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): packaging và các goal mặc định được bind vào lifecycle phase.
- [Sonatype — Maven Central Publishing Requirements](https://central.sonatype.org/publish/requirements/): tọa độ, packaging, metadata POM, sources/Javadoc, chữ ký và checksum.
- [Sonatype — Publishing with the Central Publishing Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): cách cấu hình plugin, credentials và upload bundle để validation.

Ví dụ namespace `com.example.platform` và `io.github.examplepublisher` chỉ dùng minh họa. Khi phát hành thực tế, thay bằng namespace đã được xác minh và tọa độ mà tổ chức có quyền sử dụng. Nội dung cần được đối chiếu với tài liệu chính thức và phiên bản Maven/plugin đang ghim trong pipeline.
