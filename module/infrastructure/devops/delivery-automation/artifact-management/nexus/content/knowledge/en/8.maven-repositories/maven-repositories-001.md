# Hiểu tọa độ groupId, artifactId, version, classifier và extension trong kho Maven

## 1. Mục tiêu và bối cảnh

Trong hệ thống quản lý artifact **Sonatype Nexus Repository**, một tệp JAR không chỉ được nhận diện qua tên `orders-client.jar`. Maven cần một **bộ tọa độ (coordinates)** để tìm đúng thư viện, đúng phiên bản và đúng biến thể tệp khi build. Tọa độ ấy cũng quyết định đường dẫn lưu trữ artifact bên trong một repository kiểu `maven2` của Nexus.

Ở chương **Kho Maven**, bài học này tập trung vào năm trường:

**`groupId`, `artifactId`, `version`, `classifier` và `extension`.**

Sau bài học, bạn có thể giải thích vai trò của từng trường, chuyển tọa độ thành đường dẫn artifact, phân biệt JAR chính với POM, source JAR và test JAR, đọc dependency trong `pom.xml`, phát hiện nhầm lẫn giữa `packaging`/`type`/`extension`, hiểu artifact SNAPSHOT, rồi sử dụng các tọa độ ấy khi quản lý Hosted/Proxy/Group repository, quyền đọc/ghi và CI/CD trong Nexus.

> **Bối cảnh mẫu xuyên suốt:** đội phát triển phát hành thư viện Java tên `orders-client` vào kho Maven Hosted của tổ chức. Các ứng dụng backend tải thư viện này từ Maven Group; đồng thời Group có thể chứa Maven Proxy để lấy thư viện bên ngoài. Tất cả tên miền, đường dẫn, version và checksum trong ví dụ đều là dữ liệu minh họa.

## 2. Tọa độ Maven là gì?

**GAV** là bộ ba nhận diện một **module ở một phiên bản**:

```text
groupId:artifactId:version

com.acme.platform:orders-client:1.4.2
```

Để chọn một **tệp artifact cụ thể** gắn với cùng module, Maven còn xét **classifier** (có thể vắng mặt) và **extension**. Có thể gọi tập năm thuộc tính là **GAVCE**:

```text
(groupId, artifactId, version, classifier?, extension)

(com.acme.platform, orders-client, 1.4.2, <không có>, jar)
(com.acme.platform, orders-client, 1.4.2, sources,      jar)
(com.acme.platform, orders-client, 1.4.2, javadoc,      jar)
(com.acme.platform, orders-client, 1.4.2, <không có>, pom)
```

| Thuộc tính | Bắt buộc trong định danh artifact? | Ví dụ | Ý nghĩa |
|---|---|---|---|
| **`groupId`** | Có | `com.acme.platform` | Không gian tên/nhóm sở hữu thư viện; thường theo tên miền đảo ngược |
| **`artifactId`** | Có | `orders-client` | Tên module hoặc sản phẩm trong nhóm |
| **`version`** | Có | `1.4.2`, `1.5.0-SNAPSHOT` | Bản cụ thể được publish hoặc yêu cầu tải |
| **`classifier`** | Không | `sources`, `javadoc`, `tests` | Phân biệt **biến thể** được đính kèm cùng một GAV |
| **`extension`** | Có ở cấp tệp | `jar`, `pom`, `war`, `zip` | Hậu tố/loại tệp của artifact, không bao gồm dấu chấm |

Vì vậy:

- **GAV giống nhau chưa đủ để xác định duy nhất mọi tệp**: cùng GAV có thể có JAR, POM, source JAR và javadoc JAR.
- **Classifier khác nhau là các biến thể**, không phải các phiên bản khác nhau; `1.4.2-sources.jar` vẫn thuộc **version `1.4.2`**.
- **Extension khác classifier**: `jar` là kiểu tệp; `sources` là nhãn biến thể.
- **Tên repository Nexus không nằm trong tọa độ**. Cùng tọa độ có thể được tìm qua Hosted, Proxy hoặc Group, nhưng repo và quyền truy cập quyết định nơi client thực sự lấy được nó.

Apache Maven mô tả các thuộc tính này tại [Maven Artifacts](https://maven.apache.org/repositories/artifacts.html) và quy ước đặt tên tại [Naming Conventions](https://maven.apache.org/guides/mini/guide-naming-conventions.html).

## 3. Hiểu chính xác từng trường

### 3.1. groupId: nhóm sở hữu và không gian tên

`groupId` thường xuất phát từ tên miền do tổ chức quản lý, viết đảo ngược:

```text
com.acme.platform
org.apache.commons
io.example.services
```

Một tổ chức có thể chia theo sản phẩm hoặc đội: `com.acme.billing`, `com.acme.identity`. Sử dụng nhóm tên có chủ sở hữu rõ ràng giúp tránh xung đột dependency và dễ phân quyền repository. **Quy ước này không phải bằng chứng quyền sở hữu tên miền**: người vận hành vẫn cần chính sách tổ chức cho namespace.

Maven chuyển dấu chấm trong `groupId` thành dấu gạch chéo trong đường dẫn repository:

```text
groupId: com.acme.platform
path:    com/acme/platform/
```

Trong trường hợp multi-module, con có thể kế thừa `groupId` từ parent POM; không thấy thẻ `groupId` ở đoạn XML hiện tại **không có nghĩa** artifact thiếu groupId. Hãy xem **effective POM** khi cần xác minh.

### 3.2. artifactId: tên module

`artifactId` xác định một thành phần trong nhóm:

```text
com.acme.platform:orders-api
com.acme.platform:orders-client
com.acme.platform:orders-bom
```

Ba ví dụ có chung `groupId` nhưng khác `artifactId`, tức là **ba module khác nhau**. Tên artifact nên ổn định, dễ nhận diện và theo quy ước nhất quán như chữ thường và dấu gạch ngang. **Không đồng nhất artifactId với tên file JAR cuối cùng** khi project có cấu hình `finalName` hoặc plugin đóng gói đặc biệt: tệp trong thư mục build có thể được đổi tên, nhưng đường dẫn publish theo Maven repository layout vẫn dựa trên các tọa độ được triển khai.

### 3.3. version: định danh lần phát hành

`version` phân biệt những lần phát hành cùng group/artifact:

```text
com.acme.platform:orders-client:1.4.0
com.acme.platform:orders-client:1.4.1
com.acme.platform:orders-client:1.4.2
com.acme.platform:orders-client:1.5.0-SNAPSHOT
```

Các version như `1.4.2` thường là **release** và nên được quản lý bất biến. Hậu tố `-SNAPSHOT` là quy ước Maven dành cho bản đang phát triển: cùng tên version logic có thể trỏ tới bản build mới được publish sau đó. Điều này ảnh hưởng cache, metadata, cập nhật dependency và chính sách lưu giữ trong Nexus.

Không dùng thứ tự so sánh chuỗi đơn giản để quyết định version mới nhất: Maven có quy tắc so sánh version riêng, và một số nhãn pre-release có thể dẫn đến hành vi không trực quan. Với bản build cần tái lập, chọn version release cố định và kiểm soát checksum/artifact provenance.

### 3.4. classifier: chọn biến thể cùng GAV

Classifier là một **chuỗi tùy chọn** đặt sau version trong tên tệp, ngăn cách bằng dấu `-`. Những giá trị quen thuộc:

| Classifier | Tệp minh họa | Công dụng |
|---|---|---|
| *Không có* | `orders-client-1.4.2.jar` | JAR chính chứa classes/resources thường dùng |
| `sources` | `orders-client-1.4.2-sources.jar` | Mã nguồn đính kèm để IDE tra cứu |
| `javadoc` | `orders-client-1.4.2-javadoc.jar` | Tài liệu API Java sinh bởi Javadoc |
| `tests` | `orders-client-1.4.2-tests.jar` | JAR đính kèm chứa test classes nếu project có publish |
| `linux-x86_64` | `orders-client-1.4.2-linux-x86_64.jar` | Ví dụ tùy biến theo nền tảng, **chỉ tồn tại nếu publisher tạo** |

**Không phải cứ khai báo classifier là Nexus sẽ tự tạo ra biến thể tương ứng.** Maven build plugin phải **tạo và attach** tệp cần publish. Classifier được chọn khi tải; nếu repository không có tệp `-sources.jar`, request classifier `sources` có thể trả `404` dù JAR chính tải được.

### 3.5. extension: đuôi tệp vật lý

`extension` biểu thị phần mở rộng của tệp được lưu:

```text
orders-client-1.4.2.jar
orders-client-1.4.2.pom
orders-client-1.4.2-sources.jar
orders-web-1.4.2.war
release-bundle-1.4.2.zip
```

Trong ba tên đầu, `orders-client-1.4.2-sources.jar` có classifier `sources` nhưng extension vẫn là `jar`. `orders-client-1.4.2.pom` là **tệp metadata POM** cho cùng GAV, extension `pom`. Một extension có thể gồm nhiều phần, chẳng hạn `tar.gz`, nếu artifact và công cụ publish/resolve hỗ trợ; không nên tự cắt một cách mù quáng phần cuối tên tệp.

**Chú ý:** `extension` trong hệ tọa độ artifact là hậu tố tệp. Cụm từ **Maven build extension** dùng trong `pom.xml` để chỉ plugin/hệ thống mở rộng quá trình build là một khái niệm khác, dù cùng tên tiếng Anh.

## 4. Chuyển tọa độ thành đường dẫn Maven repository

Maven repository chuẩn có quy tắc bố trí được mô tả ở [Maven Repository Layout](https://maven.apache.org/repository/layout.html):

```text
<groupId thay dấu . bằng />/<artifactId>/<baseVersion>/
    <artifactId>-<resolvedVersion>[-<classifier>].<extension>
```

Với bản **release**, `baseVersion` và `resolvedVersion` thường giống nhau. Đường dẫn tương ứng tọa độ:

```text
groupId    = com.acme.platform
artifactId = orders-client
version    = 1.4.2
classifier = (none)
extension  = jar
```

Sẽ là:

```text
com/acme/platform/orders-client/1.4.2/orders-client-1.4.2.jar
```

Địa chỉ download qua một repository Nexus **minh họa**:

```text
https://nexus.example.internal/repository/maven-public/com/acme/platform/orders-client/1.4.2/orders-client-1.4.2.jar
```

Tách riêng thành hai phần:

- **Base URL của repository**: `https://nexus.example.internal/repository/maven-public/`.
- **Đường dẫn Maven layout**: `com/acme/platform/orders-client/1.4.2/orders-client-1.4.2.jar`.

Đổi base URL từ `maven-public` sang `maven-releases` có thể đổi **nguồn đọc** nhưng không đổi GAVCE hoặc cấu trúc đường dẫn artifact. Điều kiện là kho được cấu hình tương thích và thực sự chứa hoặc resolve artifact.

### 4.1. Cùng GAV, nhiều tệp

Giả sử pipeline publish cả JAR chính, POM, sources và javadoc:

```text
repository root
└── com/
    └── acme/
        └── platform/
            └── orders-client/
                └── 1.4.2/
                    ├── orders-client-1.4.2.jar
                    ├── orders-client-1.4.2.pom
                    ├── orders-client-1.4.2-sources.jar
                    └── orders-client-1.4.2-javadoc.jar
```

Có thể còn checksum, chữ ký và metadata do công cụ xuất bản/repository phục vụ; đừng suy rằng bốn tệp trên là toàn bộ nội dung. Trong Nexus, giao diện Browse và Search có thể phân nhóm asset/component khác cách hiển thị file trên storage; **không sửa trực tiếp thư mục blob store** để tạo ra layout Maven.

### 4.2. Bảng chuyển từ GAVCE sang filename

| Tọa độ gốc | Classifier | Extension | Tên tệp trong thư mục `1.4.2/` |
|---|---|---|---|
| `com.acme.platform:orders-client:1.4.2` | Không | `jar` | `orders-client-1.4.2.jar` |
| Cùng GAV | Không | `pom` | `orders-client-1.4.2.pom` |
| Cùng GAV | `sources` | `jar` | `orders-client-1.4.2-sources.jar` |
| Cùng GAV | `javadoc` | `jar` | `orders-client-1.4.2-javadoc.jar` |
| Cùng GAV | `tests` | `jar` | `orders-client-1.4.2-tests.jar` |
| Cùng GAV | `dist` | `zip` | `orders-client-1.4.2-dist.zip` |

Hàng cuối là biến thể tùy biến: chỉ resolve được nếu publisher **đã xuất bản file ấy**, không phải Maven/Nexus tự sinh.

### 4.3. Đọc ngược filename ra tọa độ

Ví dụ file:

```text
com/acme/platform/orders-client/1.4.2/orders-client-1.4.2-sources.jar
```

Suy ra `groupId=com.acme.platform`, `artifactId=orders-client`, `version=1.4.2`, `classifier=sources`, `extension=jar`. Phải dựa trên **cả đường dẫn và metadata**, vì tách bằng dấu `-` từ filename đơn lẻ dễ sai khi `artifactId` hoặc `version` chứa dấu gạch ngang. Với SNAPSHOT còn có timestamp và build number; việc đoán từ filename càng không đáng tin cậy.

## 5. Tọa độ trong POM: cách khai báo một dependency

Ví dụ một ứng dụng sử dụng `orders-client:1.4.2`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.apps</groupId>
  <artifactId>checkout-service</artifactId>
  <version>2.0.0</version>

  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>orders-client</artifactId>
      <version>1.4.2</version>
    </dependency>
  </dependencies>
</project>
```

Do `type` mặc định là `jar` và không có classifier, Maven sẽ giải quyết JAR chính cùng với metadata POM cần thiết để xác định dependency bắc cầu. **Ba trường trong POM đủ cho dependency JAR thông thường**, nhưng điều đó không có nghĩa Maven chỉ cần một tệp JAR vật lý.

### 5.1. Yêu cầu source JAR bằng classifier

```xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>orders-client</artifactId>
  <version>1.4.2</version>
  <classifier>sources</classifier>
  <type>jar</type>
</dependency>
```

Maven sẽ tìm biến thể `orders-client-1.4.2-sources.jar`. Trong thực tế, IDE và tooling thường tải sources tự động bằng cơ chế riêng; thông thường **không thêm sources JAR vào compile classpath** nếu ứng dụng cần thực thi mã. Đoạn XML trên dùng để **minh họa tọa độ**, không phải cấu hình dependency sản xuất được khuyến nghị.

### 5.2. Test JAR và type handler

Nếu producer attach một **test JAR** bằng Maven Jar Plugin, consumer có thể khai báo:

```xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>orders-client</artifactId>
  <version>1.4.2</version>
  <type>test-jar</type>
  <scope>test</scope>
</dependency>
```

Theo type handler mặc định của Maven, `type=test-jar` thường ánh xạ tới **extension `jar`** và **classifier `tests`**. Tức là Maven yêu cầu `orders-client-1.4.2-tests.jar` chứ không phải một tệp đuôi `.test-jar`. Đây là ví dụ rõ ràng cho thấy **`type` không luôn trùng `extension`**.

**Lưu ý:** `scope=test` ở đây kiểm soát classpath của consumer khi test. `scope` **không phải classifier** và cũng không tạo ra file `-tests.jar`; producer phải publish test JAR từ trước.

## 6. Phân biệt packaging, type, classifier và extension

Đây là phần dễ nhầm nhất khi Maven không tìm thấy artifact trong Nexus:

| Từ | Xuất hiện ở đâu? | Điều khiển việc gì? | Ví dụ |
|---|---|---|---|
| **`packaging`** | `project/packaging` trong POM của **producer** | Lifecycle/plugin build nào tạo artifact chính và cách đóng gói | `jar`, `war`, `pom`, `maven-plugin` |
| **`type`** | `dependency/type` trong POM của **consumer** | Maven chọn artifact handler, từ đó suy extension và đôi khi classifier | `jar`, `pom`, `test-jar` |
| **`classifier`** | Dependency hoặc plugin attach artifact | Chọn biến thể cùng GAV | `sources`, `tests` |
| **`extension`** | Tọa độ file artifact và Maven repository layout | Xác định hậu tố file trên kho | `jar`, `pom`, `war` |

### 6.1. Packaging là cách project được build

Producer:

```xml
<groupId>com.acme.platform</groupId>
<artifactId>orders-client</artifactId>
<version>1.4.2</version>
<packaging>jar</packaging>
```

`packaging=jar` sẽ dùng lifecycle thích hợp để tạo JAR chính. Nếu bỏ thẻ `packaging`, Maven mặc định dùng `jar`. Nhưng packaging **không phải một phần của GAV** và **không tự thay thế extension** trong hệ tọa độ artifact.

Một project `packaging=war` thường tạo file đuôi `.war`; một project `packaging=pom` thường chỉ publish POM (ví dụ parent/BOM). Project `packaging=maven-plugin` tạo plugin JAR, dù chữ `maven-plugin` không phải extension của file plugin.

### 6.2. Type là cách consumer yêu cầu artifact

Ví dụ một dependency là POM:

```xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>platform-bom</artifactId>
  <version>2.3.0</version>
  <type>pom</type>
  <scope>import</scope>
</dependency>
```

Trong thực tế, BOM với `scope=import` phải nằm **bên trong `dependencyManagement`**, không phải trong danh sách `dependencies` thông thường:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>platform-bom</artifactId>
      <version>2.3.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

Maven yêu cầu tệp `platform-bom-2.3.0.pom` và nhập các dependency version được quản lý trong BOM; không tìm JAR thông thường cho BOM. Parent POM cũng dùng extension `pom` nhưng được khai báo bằng `<parent>`, là vai trò **khác** với dependency BOM.

### 6.3. Ví dụ các ánh xạ type thông dụng

| Khai báo consumer | Extension thường được resolve | Classifier mặc định | Tệp ví dụ |
|---|---|---|---|
| Không khai báo `type` | `jar` | Không | `orders-client-1.4.2.jar` |
| `<type>jar</type>` | `jar` | Không | `orders-client-1.4.2.jar` |
| `<type>pom</type>` | `pom` | Không | `platform-bom-2.3.0.pom` |
| `<type>war</type>` | `war` | Không | `orders-web-1.4.2.war` |
| `<type>test-jar</type>` | `jar` | `tests` | `orders-client-1.4.2-tests.jar` |
| `<type>jar</type>` + `<classifier>sources</classifier>` | `jar` | `sources` | `orders-client-1.4.2-sources.jar` |

Đây là các ánh xạ Maven Core thường gặp. Plugin/extension của Maven có thể đóng góp artifact handler bổ sung; vì vậy khi thấy `type` lạ cần kiểm tra toolchain và tài liệu, không coi chuỗi type luôn là extension.

### 6.4. File POM là một artifact riêng

Với GAV `com.acme.platform:orders-client:1.4.2`, POM được publish dưới dạng:

```text
orders-client-1.4.2.pom
```

POM mô tả project và dependency graph; JAR chứa nội dung bytecode. Maven thường cần **cả artifact nhị phân và POM** để resolve dependency bắc cầu. Một JAR được upload thủ công mà thiếu POM hoặc POM có metadata sai có thể tạo hiện tượng “JAR tải được trực tiếp nhưng dependency bắc cầu hoặc build lại thất bại”.

## 7. SNAPSHOT: version logic khác tên file lưu thực tế

Khi phát triển, nhóm thường publish `1.5.0-SNAPSHOT` trước release `1.5.0`. Maven phân biệt:

- **baseVersion**: version logic trong yêu cầu và thư mục repository, ví dụ `1.5.0-SNAPSHOT`.
- **resolvedVersion**: với một bản SNAPSHOT theo timestamp, tên file có thể chứa thời điểm build và build number, ví dụ `1.5.0-20261130.031522-4`.

Ví dụ layout sau một lần deploy:

```text
com/acme/platform/orders-client/1.5.0-SNAPSHOT/
├── maven-metadata.xml
├── orders-client-1.5.0-20261130.031522-4.jar
├── orders-client-1.5.0-20261130.031522-4.pom
└── orders-client-1.5.0-20261130.031522-4-sources.jar
```

Timestamp và số build ở trên **chỉ minh họa**. Maven dùng `maven-metadata.xml` để biết snapshot tương ứng với version logic, thay vì đoán bản mới nhất bằng cách sắp xếp tên tệp. Metadata có thể gồm mapping theo extension và classifier, nên bản main JAR, POM, sources có thông tin timestamp/build number tương ứng.

| Câu hỏi | Release | SNAPSHOT |
|---|---|---|
| Version trong POM | `1.4.2` | `1.5.0-SNAPSHOT` |
| Thư mục repo | `1.4.2/` | `1.5.0-SNAPSHOT/` |
| Tên file artifact | Thường khớp version | Có thể có timestamp/build number |
| Có thể publish bản mới cho cùng version? | Nên bất biến, dùng chính sách chống redeploy | Thường cho phép cập nhật trong phạm vi policy |
| Nơi CI thường publish | Maven Hosted releases | Maven Hosted snapshots |
| Retention | Giữ release đã phát hành theo chính sách | Thường dọn snapshot cũ có kiểm soát |

Để build tái lập, **không phụ thuộc vào một version SNAPSHOT trôi nổi** nếu cần xác định chính xác bytes của artifact. Có thể dùng release version cố định, checksum và dữ liệu nguồn build. Nexus cleanup, proxy caching, Maven update policy và local cache đều có thể ảnh hưởng đến bản snapshot được tải.

## 8. Từ tọa độ đến cấu trúc Hosted, Proxy và Group trong Nexus

Nexus có repository format **`maven2`** để phục vụ Maven/Gradle và client dùng Maven layout. Với format này, một thiết kế phổ biến:

| Repository Nexus | Type | Artifact/tác vụ | Quyền |
|---|---|---|---|
| `maven-releases` | Hosted | `orders-client:1.4.2` và release đã duyệt | CI publish theo phạm vi; consumer thường chỉ đọc |
| `maven-snapshots` | Hosted | `orders-client:1.5.0-SNAPSHOT` | CI snapshot publish; retention ngắn hơn |
| `maven-central` | Proxy | Cache artifact từ Maven Central | Đọc; quản trị upstream theo chính sách |
| `maven-public` | Group | Endpoint tiêu thụ gộp Hosted và Proxy | Developer/CI dependency-read |

```mermaid
flowchart LR
    CI["CI publish"] -->|"deploy GAV + files"| H["Hosted: maven-releases / snapshots"]
    DEV["Developer / CI build"] -->|"resolve GAVCE"| G["Group: maven-public"]
    G --> H
    G --> P["Proxy: maven-central"]
    P -->|"cache miss"| U["Maven Central upstream"]
```

**Phân biệt tọa độ với URL truy cập:** client yêu cầu `com.acme.platform:orders-client:1.4.2`, sau đó repository configuration quyết định đi qua Group nào. Tọa độ không chứa mật khẩu, hostname, port, blob store hay cleanup policy.

**Lưu ý thứ tự Group member:** nếu nhiều member có cùng GAVCE nhưng nội dung khác nhau, kết quả resolve có thể phụ thuộc cấu hình group/cache. Điều này gây nguy cơ build không tái lập và **dependency confusion**. Có quy định namespace, thứ tự member, quyền ghi, checksum và chính sách chống ghi đè sẽ giúp giảm rủi ro.

### 8.1. Version policy và deployment policy

Khi tạo Hosted Maven repository, người vận hành kiểm tra:

- **Version policy** phù hợp với release/snapshot/mixed nếu phiên bản Nexus cho phép. Thường tách Hosted releases và snapshots để quản trị rõ hơn.
- **Deployment policy** quy định có thể ghi đè hay không. Release trong production nên được bảo vệ để một tọa độ phát hành không thay đổi âm thầm.
- **Blob store** có đủ dung lượng và chính sách sao lưu phù hợp; Group là endpoint truy cập, còn artifact được lưu ở Hosted hoặc cache Proxy.
- **Cleanup policy** riêng cho snapshot/cached artifact, tránh vô tình xóa bản release còn đang được sử dụng.

Nên xác minh các tùy chọn trên **trong giao diện instance Nexus và tài liệu phiên bản đang chạy**, vì cách hiển thị và chính sách có thể khác giữa các release.

### 8.2. Các quyền cần thiết theo vai trò

| Vai trò | Hành động | Phạm vi nên cấp |
|---|---|---|
| Developer | Tải dependency | `browse/read` trên Group/Hosted cần dùng |
| Job build | Tải dependency | `read` trên endpoint được duyệt, credentials từ CI secret store |
| Job publish release | Deploy POM/JAR và artifacts đính kèm | `add`/`edit` phù hợp trên Maven Hosted releases |
| Job publish snapshot | Publish version `-SNAPSHOT` | Quyền ghi trên Maven Hosted snapshots |
| Quản trị viên | Tạo kho, điều chỉnh cleanup/permissions | Role quản trị được kiểm soát riêng |

Đừng dùng tài khoản Nexus `admin` cho tất cả job CI/CD. Quyền ghi artifact khác với quyền sửa repository configuration, thay roles hoặc xóa blob store.

## 9. Cấu hình client Maven để resolve qua Group

Maven thường truy cập repository theo `settings.xml` hoặc cấu hình POM. Ví dụ cài mirror Group trong một file `settings-nexus.xml` dành cho môi trường staging:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

`mirrorOf=*` là ví dụ đơn giản, sẽ route nhiều repository qua Nexus; hệ thống thực tế có thể cần ngoại lệ. Với Group chỉ cho phép đăng nhập, phải cung cấp `<server>` có `id` khớp `mirror/id` và credentials lấy từ cơ chế secret an toàn.

### 9.1. Resolve JAR chính bằng Maven Dependency Plugin

Lệnh dưới đây **không cần có project** nếu công cụ và plugin có thể tải được:

```bash
mvn -s ./settings-nexus.xml -U \
  org.apache.maven.plugins:maven-dependency-plugin:3.11.0:get \
  -Dartifact=com.acme.platform:orders-client:1.4.2 \
  -Dtransitive=false
```

Ý nghĩa:

- `-s` chọn settings của môi trường thử nghiệm.
- `-U` yêu cầu Maven kiểm tra cập nhật thông tin theo cơ chế của Maven, đặc biệt liên quan snapshot.
- `-Dartifact` xác định GAV (plugin mặc định packaging kiểu `jar`).
- `-Dtransitive=false` chỉ thử artifact được yêu cầu; khi bỏ đi, plugin có thể tải cả dependency bắc cầu.

Phiên bản plugin `3.11.0` là ví dụ từ tài liệu Maven tại thời điểm soạn; chọn phiên bản plugin được tổ chức chấp thuận và khả dụng trong repository thực tế. Nếu dùng Maven Central thông qua mirror, phải kiểm tra log URL thật sự truy cập **Nexus Group**, không chỉ nhìn lệnh trả exit 0.

### 9.2. Resolve sources JAR bằng GAV và classifier

Maven Dependency Plugin có cú pháp:

```text
groupId:artifactId:version[:packaging[:classifier]]
```

Vì classifier đứng sau packaging trong cú pháp **riêng của plugin này**, ví dụ đúng:

```bash
mvn -s ./settings-nexus.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.11.0:get \
  -Dartifact=com.acme.platform:orders-client:1.4.2:jar:sources \
  -Dtransitive=false
```

Lệnh sẽ yêu cầu artifact có **classifier=sources, extension=jar**. Tham khảo [dependency:get](https://maven.apache.org/plugins/maven-dependency-plugin/get-mojo.html). **Không chuyển nguyên thứ tự `groupId:artifactId:version:jar:sources` sang mọi công cụ khác**: cú pháp Gradle, Maven plugin khác, REST API hoặc dạng khóa cache có thể khác.

### 9.3. Kiểm tra qua HTTP khi cần phân biệt lỗi mạng và tọa độ

Nếu artifact đã tồn tại và bạn có quyền đọc, thử một URL **read-only**:

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP=%{http_code}\n' \
  'https://nexus.example.internal/repository/maven-public/com/acme/platform/orders-client/1.4.2/orders-client-1.4.2.pom'
```

Nếu repository yêu cầu xác thực, dùng tài khoản chỉ đọc/secret manager hoặc cơ chế hỏi mật khẩu tương tác của curl. Không đưa mật khẩu vào lệnh hoặc lưu kết quả chứa token vào log. `401` có thể là chưa xác thực; `403` thường là thiếu quyền; `404` có thể là artifact chưa có hoặc đường dẫn sai. Một URL thành công không chứng minh tất cả biến thể classifier đều đã được publish.

## 10. Publish GAV và artifacts qua Maven CI/CD

Producer thường khai báo tọa độ ở cấp project và Nexus Hosted ở `distributionManagement`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.platform</groupId>
  <artifactId>orders-client</artifactId>
  <version>1.4.2</version>
  <packaging>jar</packaging>

  <distributionManagement>
    <repository>
      <id>nexus-releases</id>
      <url>https://nexus.example.internal/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshots</id>
      <url>https://nexus.example.internal/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>
</project>
```

Khi chạy:

```bash
mvn -B -DskipTests=false clean deploy
```

Maven dùng tọa độ của project và deployment configuration để publish **POM** cùng artifact chính; các plugin attach như sources/javadoc sẽ thêm tệp cùng GAV và classifier tương ứng. Với `version=1.4.2` sẽ dùng `repository`; với `version=1.5.0-SNAPSHOT` sẽ ưu tiên `snapshotRepository` nếu được cấu hình.

Ví dụ `settings.xml` của job publish với credential từ môi trường:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_TOKEN}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_TOKEN}</password>
    </server>
  </servers>
</settings>
```

Các biến môi trường trên chỉ là tên **minh họa**; cần đảm bảo runner không in giá trị secret vào build log, không commit file cấu hình đã được nội suy, và cấp quyền repository tối thiểu. `<id>` phải trùng giữa `distributionManagement` và `settings.xml` để Maven chọn đúng thông tin xác thực.

### 10.1. Publish source và javadoc

Maven Sources Plugin/Javadoc Plugin có thể được cấu hình để **attach** source và javadoc JAR cho GAV của project; kết quả thường là:

```text
orders-client-1.4.2.jar
orders-client-1.4.2.pom
orders-client-1.4.2-sources.jar
orders-client-1.4.2-javadoc.jar
```

Không được đặt tên tệp `orders-client-1.4.2-sources.jar` thủ công rồi tin rằng Maven/Nexus tự nhận ra classifier `sources` nếu upload theo API không cung cấp đúng metadata. Ưu tiên luồng deploy chuẩn để plugin và metadata thống nhất.

### 10.2. Upload JAR dựng ngoài Maven

Khi dự án không dùng Maven build, Maven Deploy Plugin có mục tiêu `deploy-file` để upload file với tọa độ được khai báo rõ. Ví dụ **chỉ dành cho repository thử nghiệm**:

```bash
mvn org.apache.maven.plugins:maven-deploy-plugin:3.1.4:deploy-file \
  -Durl=https://nexus.example.internal/repository/maven-staging/ \
  -DrepositoryId=nexus-staging \
  -DgroupId=com.acme.tools \
  -DartifactId=cli-helper \
  -Dversion=0.2.0 \
  -Dpackaging=jar \
  -Dfile=./dist/cli-helper.jar \
  -DgeneratePom=true
```

Cần có `server/id=nexus-staging` và credential được cấp trong settings. `generatePom=true` tạo POM tối giản; nó **không thể tự suy ra dependency graph đầy đủ** của phần mềm đã đóng gói. Với ứng dụng có dependency, nên cung cấp POM đúng thay vì chấp nhận metadata rỗng. Version plugin ở ví dụ là một mốc minh họa; kiểm tra plugin tương thích và được approve trong môi trường triển khai.

## 11. Quan sát artifact trong Nexus và xác minh nhất quán

Trong giao diện Nexus Repository, sử dụng **Browse** để đi qua repository và đường dẫn chuẩn; sử dụng **Search** theo `groupId`, `artifactId`, `version` và các thuộc tính hỗ trợ ở version hiện tại. Mỗi giao diện có thể hiển thị asset và component khác nhau, vì vậy nên kiểm tra cả metadata và tệp thực.

Với GAV `com.acme.platform:orders-client:1.4.2`:

1. Tìm component theo `groupId`, `artifactId` và `version`.
2. Mở danh sách asset: xác nhận có POM, JAR chính và các classifier cần thiết.
3. Kiểm tra URL download của **đúng Hosted/Group** và trạng thái permission.
4. Đối chiếu artifact checksum với đầu ra pipeline hoặc SBOM/provenance được tổ chức lưu.
5. Nếu dùng snapshot, kiểm tra `maven-metadata.xml`, baseVersion và timestamp đang được resolve.
6. Kiểm tra release/snapshot policy và lịch sử publish khi phát hiện trùng tọa độ nhưng nội dung khác.

Trong Nexus, các artifact có thể được lưu dưới blob store không có cấu trúc thư mục hiển thị như đường Maven URL. **Không sửa tay blob store hoặc database để thay filename/GAV**: thay đổi đó có thể phá index/metadata/checksum và gây lỗi resolve. Muốn xuất bản bản mới, sửa POM/version và deploy lại qua client/API hỗ trợ.

### 11.1. Tại sao tồn tại POM mà không có JAR?

Một artifact `packaging=pom` như parent POM hoặc BOM **không bắt buộc** có JAR. Tuy nhiên nếu project `packaging=jar` mà chỉ thấy POM trong repository, cần kiểm tra pipeline deploy, plugin và quyền upload. Không kết luận “artifact hỏng” chỉ dựa trên việc thiếu JAR nếu packaging thực sự là `pom`.

### 11.2. Vì sao main JAR có mà sources không có?

Classifier `sources` là tùy chọn. Nếu producer không attach source JAR, không có `-sources.jar` để tải, dù GAV bản chính hợp lệ. Lỗi `404` với URL sources trong tình huống này khác với lỗi thiếu repository hoặc sai groupId.

## 12. Các lỗi tọa độ phổ biến và cách chẩn đoán

| Triệu chứng | Kiểm tra thuộc tính | Hướng xử lý |
|---|---|---|
| Maven báo `Could not find artifact` | Sai `groupId`/`artifactId`/`version`; kho hoặc quyền đọc | Đối chiếu effective POM, Browse/Search, URL Group, log Maven |
| Không resolve được sources | `classifier=sources` nhưng file chưa publish | Kiểm tra plugin attach và asset `-sources.jar` |
| `test-jar` bị tìm thành `.test-jar` | Nhầm `type` với `extension` | Dùng Maven type handler phù hợp; xác nhận `jar` + classifier `tests` |
| `jar`/`war` bị chọn sai | Dependency `type` không khớp artifact thực | Kiểm tra producer `packaging`, consumer `type` và URL file |
| Tải được JAR nhưng thiếu dependencies bắc cầu | POM vắng/sai hoặc chỉ tải file trực tiếp | Kiểm tra `.pom` và dependency metadata; không chỉ kiểm tra `.jar` |
| Snapshot tải bản cũ | Metadata, Maven local cache, update policy, proxy cache | Kiểm tra `-U`, `maven-metadata.xml`, timestamp, Group member/upstream |
| Deploy release lần hai bị từ chối | Deployment policy không cho redeploy hoặc trùng GAVCE | Tạo version mới, đừng ghi đè release đã phát hành |
| Publish snapshot vào Hosted release thất bại | `-SNAPSHOT` không khớp version policy | Kiểm tra `distributionManagement/snapshotRepository` và target |
| `401 Unauthorized` | Credentials/token, Maven `server/id`, realm | Xác minh settings/secret, instance và yêu cầu auth |
| `403 Forbidden` | Thiếu `read`/`add`/`edit` hoặc role bị giới hạn | Kiểm tra privilege trên đúng Hosted/Group, không cấp toàn quyền admin |
| Build thành công nhưng không thấy request ở Nexus | Maven resolve từ local cache/nguồn khác | Kiểm tra effective settings, mirror selection, `-X` khi cần |
| Cùng GAV nhưng checksum khác nhau qua môi trường | Release bị ghi đè, group precedence, proxy cache khác nhau | Xác định nguồn, checksum/provenance; hạn chế mutable release |
| Artifact nằm ở thư mục sai | Upload thủ công sai layout, tên path sai | Deploy lại bằng Maven plugin/API phù hợp, không sửa blob thủ công |
| Raw repository có JAR nhưng Maven không resolve | Format Raw không tự xây Maven POM/metadata/layout | Dùng repository format `maven2` và publish đúng tọa độ |

Khi xử lý sự cố, ghi **GAVCE đầy đủ**, URL và loại repository, version Nexus, Maven/plugin version, HTTP status, log (đã che secrets), POM liên quan và timestamp. Chỉ thử lại sau khi đã phân biệt lỗi **tọa độ**, **quyền**, **metadata/cache**, **mạng** và **chính sách lưu trữ**.

### Ví dụ: cùng GAV nhưng hai request khác nhau

```text
com.acme.platform:orders-client:1.4.2:jar
    -> orders-client-1.4.2.jar

com.acme.platform:orders-client:1.4.2:jar:sources
    -> orders-client-1.4.2-sources.jar
```

Đây là cú pháp của **Maven Dependency Plugin**, không phải hai giá trị version. Nếu main JAR thành công và sources thất bại, nên tìm classifier trước khi nghi ngờ `groupId` hoặc `artifactId`.

## 13. Thực hành: phân tích và xuất bản thư viện Java

**Tình huống:** công ty có ba module Maven:

- `com.acme.billing:invoice-api:2.1.0`, publish bản release.
- `com.acme.billing:invoice-client:2.2.0-SNAPSHOT`, build nhiều lần mỗi ngày.
- `com.acme.platform:platform-bom:5.0.0`, cung cấp phiên bản dependency thống nhất.

Đội DevOps có Nexus Hosted `maven-releases`, `maven-snapshots`, Proxy `maven-central` và Group `maven-public`. Developer tải thư viện qua Group; pipeline release/snapshot ghi vào Hosted tương ứng.

### Nhiệm vụ A — diễn giải tọa độ và đường dẫn

1. Viết `groupId`, `artifactId` và `version` của ba module.
2. Tìm đường dẫn release JAR của `invoice-api:2.1.0`.
3. Tìm đường dẫn source JAR của `invoice-api:2.1.0` (nếu producer attach sources).
4. Tìm đường dẫn POM của `platform-bom:5.0.0`; giải thích vì sao BOM không bắt buộc có JAR.
5. Cho một file `invoice-client-2.2.0-20261130.031522-4-tests.jar` nằm trong thư mục `2.2.0-SNAPSHOT/`. Hãy xác định baseVersion, resolvedVersion, classifier và extension.

### Nhiệm vụ B — chọn đúng POM dependency

Một ứng dụng muốn dùng JAR chính của `invoice-api`:

```xml
<dependency>
  <groupId>com.acme.billing</groupId>
  <artifactId>invoice-api</artifactId>
  <version>2.1.0</version>
</dependency>
```

Muốn nhập BOM:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>platform-bom</artifactId>
      <version>5.0.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

Giải thích tại sao hai khai báo dùng `type` và `scope` khác nhau. Thử thay `type=pom` của BOM bằng `jar` trong môi trường staging và dự đoán lỗi có thể xuất hiện.

### Nhiệm vụ C — kiểm thử qua Nexus

1. Xác minh Maven `settings.xml` thực sự mirror dependency resolution qua `maven-public`.
2. Dùng `dependency:get` tải JAR chính `invoice-api:2.1.0`; ghi log URL/HTTP kết quả.
3. Dùng cú pháp plugin với `:jar:sources` để tải source JAR; nếu không có, ghi **chưa publish** thay vì tự suy rằng GAV sai.
4. Đọc `maven-metadata.xml` của `invoice-client:2.2.0-SNAPSHOT` để xác định timestamp snapshot mới được phát hành.
5. Kiểm tra CI publish các module vào Hosted nào, quyền ghi và deployment policy; không chạy deploy trực tiếp vào kho production trong bài thực hành.
6. Lập phương án retention: release cần bảo vệ, snapshot có thể dọn theo policy đã duyệt; kiểm tra backup/restore với DB và blob store phù hợp.

### Gợi ý đáp án

| Câu | Kết quả |
|---|---|
| A2 | `com/acme/billing/invoice-api/2.1.0/invoice-api-2.1.0.jar` |
| A3 | `com/acme/billing/invoice-api/2.1.0/invoice-api-2.1.0-sources.jar` |
| A4 | `com/acme/platform/platform-bom/5.0.0/platform-bom-5.0.0.pom` |
| A5 | `baseVersion=2.2.0-SNAPSHOT`; `resolvedVersion=2.2.0-20261130.031522-4`; `classifier=tests`; `extension=jar` |
| B | JAR thường dùng type mặc định `jar`; BOM phải `type=pom` và `scope=import` trong `dependencyManagement` |
| C | Read qua Group; publish release/snapshot vào Hosted tương ứng; kiểm tra metadata, checksum, role và policy |

**Tiêu chí đạt:** người học chỉ ra được GAVCE của một asset, xây và đọc ngược đường Maven layout, giải thích được source/test variants và snapshot timestamp, đồng thời phân biệt lỗi tọa độ với lỗi repository, credentials hoặc policy.

## 14. Checklist ứng dụng trong dự án thực tế

- [ ] `groupId` theo không gian tên được quản lý; `artifactId` ổn định và mô tả đúng module.
- [ ] `version` rõ release hay `-SNAPSHOT`; không dùng mutable release ngoài chính sách đã được duyệt.
- [ ] Biết JAR chính dùng classifier rỗng; sources/javadoc/tests là **biến thể** cần producer publish.
- [ ] Phân biệt `project.packaging`, `dependency.type` và `extension` vật lý; hiểu `test-jar -> jar + tests`.
- [ ] Khi cần BOM/parent, tìm đúng tệp `.pom` và cấu hình `type=pom`/`scope=import` đúng vị trí.
- [ ] Từ GAVCE xác định được URL Maven layout và ngược lại; với SNAPSHOT đọc metadata.
- [ ] Maven client resolve qua Nexus Group/Hosted hợp lệ, không âm thầm dùng nguồn khác.
- [ ] CI publish vào Hosted releases/snapshots tương ứng; tách credentials đọc/ghi và không dùng `admin`.
- [ ] Đã kiểm tra POM, JAR, checksum, các attached artifacts và dependency bắc cầu bằng client thật.
- [ ] Đã thiết lập cleanup, retention và backup phù hợp; có log/bằng chứng để điều tra lỗi sau nâng cấp.

## 15. Tài liệu tham khảo

1. [Apache Maven — Maven Artifacts](https://maven.apache.org/repositories/artifacts.html): mô hình GAV, classifier, extension, type handler và baseVersion.
2. [Apache Maven — Maven Repository Layout](https://maven.apache.org/repository/layout.html): chuyển tọa độ thành đường dẫn và các lưu ý SNAPSHOT.
3. [Apache Maven — Naming Conventions](https://maven.apache.org/guides/mini/guide-naming-conventions.html): quy ước groupId/artifactId/version.
4. [Maven Dependency Plugin — dependency:get](https://maven.apache.org/plugins/maven-dependency-plugin/get-mojo.html): cú pháp `groupId:artifactId:version[:packaging[:classifier]]`.
5. [Maven Dependency Plugin — Copying Specific Artifacts](https://maven.apache.org/plugins/maven-dependency-plugin/examples/copying-artifacts.html): cấu hình `artifactItem`, `type` và `classifier`.
6. [Sonatype Nexus Repository — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): kho Maven và các thao tác quản trị phù hợp phiên bản.
7. [Sonatype Nexus Repository — Repository Types](https://help.sonatype.com/en/repository-types.html): Hosted, Proxy, Group và luồng artifact.
8. [Sonatype Nexus Repository — Repository Management](https://help.sonatype.com/en/repository-management.html): chính sách kho, upload, retention và vận hành.

**Ghi nhớ:** **GAV (`groupId:artifactId:version`)** xác định module/phiên bản; **classifier** phân biệt những biến thể như `sources`, `javadoc` hoặc `tests`; **extension** xác định kiểu tệp như `jar`, `pom`, `war`. Kết hợp năm trường giúp Maven tìm đúng asset trong layout Maven; kết hợp với loại repository, metadata, quyền và chính sách Nexus giúp CI/CD publish và resolve artifact nhất quán, an toàn, có thể truy vết.
