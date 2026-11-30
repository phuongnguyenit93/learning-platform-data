# Cấu hình `distributionManagement` cho release và snapshot trong Maven

## 1. Bài toán: một dự án, hai đích phát hành

Trong chuỗi build và phát hành sử dụng **Sonatype Nexus Repository**, Maven có hai nhu cầu khác nhau: **đọc dependency** đã xuất bản và **đưa artifact của dự án** lên kho dùng chung. Một dự án có thể đọc thư viện qua Nexus group repository như `maven-public`, nhưng cần phát hành bản chính thức vào `maven-releases` và bản đang phát triển vào `maven-snapshots`.

Thẻ **`<distributionManagement>`** trong `pom.xml` chỉ định **đích Maven deploy**. Với cách triển khai thông dụng, nó chứa:

- **`<repository>`**: đích dùng để phát hành **release**, chẳng hạn version `1.2.0`.
- **`<snapshotRepository>`**: đích dùng để phát hành **snapshot**, chẳng hạn version `1.3.0-SNAPSHOT`.

Maven Deploy Plugin đọc tọa độ Maven của project và chọn đích từ cấu hình này khi chạy pha `deploy`. Quy tắc phân biệt chính là **version của project** (kể cả version được kế thừa hay đã được tính từ cấu hình), chứ không phải tên branch Git hay một tên file tùy ý.

**Kết quả học tập:** sau bài này, bạn có thể:

1. Cấu hình một POM có hai đích release/snapshot với URL NXRM3 đúng định dạng.
2. Gắn đúng `server.id` trong `settings.xml` với mỗi `distributionManagement` repository; sử dụng secret an toàn.
3. Dự đoán đích deploy cho các project version khác nhau, kể cả khi thiếu `snapshotRepository`.
4. Chạy và kiểm chứng `mvn deploy` trong môi trường phát triển và CI/CD.
5. Phân biệt cấu hình publish với download/mirror, chính sách Nexus và các tình huống lỗi.

> **Giả định trong ví dụ:** Nexus Repository **3** đã hoạt động qua HTTPS, có hai repository kiểu **maven2 (hosted)** tên `maven-releases` và `maven-snapshots`. Các hostname, tài khoản và tọa độ artifact là minh họa; xác nhận URL, phiên bản Maven/Java, quyền và chính sách của instance trước khi sử dụng.

## 2. Tách luồng đọc dependency và luồng phát hành

```mermaid
flowchart LR
    DEV["Developer / CI Maven"] -->|"resolve dependency"| G["maven-public<br/>maven2 group"]
    G --> R["maven-releases<br/>hosted"]
    G --> S["maven-snapshots<br/>hosted"]
    G --> P["maven-central<br/>proxy"]
    P --> U["Maven Central upstream"]
    DEV -->|"mvn deploy - version 1.2.0"| R
    DEV -->|"mvn deploy - version 1.3.0-SNAPSHOT"| S
```

| Thành phần cấu hình | Mục đích | Vị trí thường gặp |
|---|---|---|
| `distributionManagement.repository` | URL và ID **đích publish release** | `pom.xml` hoặc parent POM |
| `distributionManagement.snapshotRepository` | URL và ID **đích publish snapshot** | `pom.xml` hoặc parent POM |
| `settings.servers.server` | Credential/transport config cho endpoint có ID tương ứng | `~/.m2/settings.xml` hoặc file CI cấp qua `-s` |
| `settings.mirrors` | Chuyển hướng **đọc dependency/plugin** tới Nexus group | User/CI `settings.xml` |
| `repositories` và `pluginRepositories` | Mô tả nguồn **tải** dependency/plugin | POM hoặc Maven settings profile |
| Nexus hosted repository | Nhận/lưu release hay snapshot theo version policy | Giao diện/API quản trị Nexus |
| Nexus group repository | Cung cấp một URL đọc tổng hợp từ hosted/proxy | Giao diện/API quản trị Nexus |

**Điểm cốt lõi:** `<distributionManagement>` **không thay thế** `<repositories>`, `<pluginRepositories>` hoặc `<mirrors>`. Một dự án có thể build bình thường khi chỉ tải dependency từ Maven Central nhưng vẫn không deploy được vì thiếu URL, quyền hoặc credential publish.

Hãy dùng **hosted** làm đích publish trong bài này. **Proxy** lấy nội dung từ upstream và **group** thường là cổng đọc. Một số định dạng khác hỗ trợ writable group trong những phiên bản Nexus nhất định, nhưng không suy ra Maven group là đích deploy hợp lệ.

## 3. Chuẩn bị hai hosted Maven repository trên Nexus

### 3.1. Cấu hình phía máy chủ

Người quản trị Nexus vào khu vực **Repositories** và xác nhận:

| Thuộc tính | Kho release | Kho snapshot |
|---|---|---|
| Name (ví dụ) | `maven-releases` | `maven-snapshots` |
| Format / Type | `maven2 / hosted` | `maven2 / hosted` |
| Maven Version Policy | **Release** | **Snapshot** |
| Layout Policy | Thường **Strict** cho Maven chuẩn | Thường **Strict** cho Maven chuẩn |
| Deployment Policy | Thường **Disable redeploy** để giữ bất biến release | Chọn theo chính sách snapshot của tổ chức |
| URL truy cập điển hình | `https://nexus.example.com/repository/maven-releases/` | `https://nexus.example.com/repository/maven-snapshots/` |
| Storage | Blob store đủ dung lượng và sẵn sàng | Blob store đủ dung lượng và sẵn sàng |

Tên, vị trí trường UI và tùy chọn có thể thay đổi theo phiên bản/edition hoặc mô hình triển khai. Hai hosted repo này là cấu hình thường gặp được Sonatype cung cấp mặc định; vẫn phải kiểm tra repo có thực sự tồn tại, đang Online và URL công khai được reverse proxy định tuyến đúng.

**Vì sao nên tách?** Release (ví dụ `1.2.0`) phục vụ triển khai ổn định và nên xem là bất biến sau khi phát hành. Snapshot (ví dụ `1.3.0-SNAPSHOT`) là phiên bản còn phát triển, có thể được deploy nhiều lần với metadata và bản timestamped để Maven phân giải bản mới. Hai loại cần cơ chế lưu giữ và quyền ghi khác nhau.

### 3.2. Phân quyền tài khoản build

Tài khoản CI chỉ nên có các quyền cần dùng:

- Đọc dependency qua `maven-public` hoặc hosted/proxy theo chính sách.
- Thêm artifact vào `maven-snapshots` cho nhánh phát triển.
- Chỉ cho phép phát hành `maven-releases` từ quy trình release được kiểm soát, tốt nhất dùng credential riêng hoặc bảo vệ biến CI theo branch/tag.
- Hạn chế `edit`/`delete` trên kho release; quyền cụ thể phụ thuộc cách Maven ghi metadata và policy repo.

Nexus privilege thường được đặt theo format, repository và hành động, chẳng hạn `nx-repository-view-maven2-maven-releases-add`. Không cấp `nx-admin` cho pipeline chỉ để khắc phục một lỗi 403. Dùng tài khoản thử nghiệm và kiểm tra quyền trên môi trường staging khi thiết lập.

## 4. Cấu hình `distributionManagement` trong `pom.xml`

### 4.1. POM đầy đủ cho một dự án thử nghiệm

Tạo hoặc chỉnh `pom.xml` ở thư mục gốc dự án Maven như ví dụ sau:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>vn.example.platform</groupId>
  <artifactId>orders-client</artifactId>
  <version>1.3.0-SNAPSHOT</version>
  <packaging>jar</packaging>

  <distributionManagement>
    <repository>
      <id>nexus-releases</id>
      <name>Company Maven Releases</name>
      <url>https://nexus.example.com/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshots</id>
      <name>Company Maven Snapshots</name>
      <url>https://nexus.example.com/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>
</project>
```

Giải thích từng phần quan trọng:

| Trường | Ý nghĩa |
|---|---|
| `groupId: vn.example.platform` | Namespace logic của artifact; ánh xạ thành thư mục `vn/example/platform/` trong layout Maven |
| `artifactId: orders-client` | Tên artifact |
| `version: 1.3.0-SNAPSHOT` | Dấu hiệu Maven xem đây là snapshot |
| `packaging: jar` | Kiểu artifact chính; POM có `pom`, ứng dụng có thể dùng `war`, v.v. |
| `repository.id: nexus-releases` | Khóa để Maven tìm credential tương ứng trong `settings.xml` |
| `snapshotRepository.id: nexus-snapshots` | Khóa credential riêng của đích snapshot |
| `url` | Endpoint của **hosted repository**, không phải API `/service/rest/v1/` hay group repository |

Lưu ý `<id>` **không bắt buộc trùng tên repository Nexus**. Maven dùng ID làm khóa đối chiếu với `<server><id>...`, trong khi URL mới quyết định địa chỉ mạng. Việc đặt ID dễ đọc, chẳng hạn `nexus-releases` và `nexus-snapshots`, giúp giảm nguy cơ nhầm credential.

Nếu tổ chức dùng context path hoặc reverse proxy đặc thù, hãy lấy URL chính xác từ cấu hình Nexus; ví dụ `https://nexus.example.com/nexus/repository/maven-releases/` có thể hợp lệ khi context path `/nexus`. **Không chép URL NXRM2 cũ** như `/nexus/content/repositories/releases/` sang POM NXRM3 mặc định.

### 4.2. Maven chọn đích như thế nào?

Với cấu hình ở mục 4.1, Maven Deploy Plugin chọn:

| Project version | Phân loại | Đích của `mvn deploy` |
|---|---|---|
| `1.3.0-SNAPSHOT` | Snapshot | `snapshotRepository` → `maven-snapshots` |
| `1.3.0` | Release | `repository` → `maven-releases` |
| `2.0.0-RC1` | Release theo quy tắc snapshot suffix | `repository`; chữ `RC` không tự biến thành snapshot |
| `2.1.0-SNAPSHOT` | Snapshot | `snapshotRepository` → `maven-snapshots` |

Lựa chọn được thực hiện từ version **Maven nhìn thấy trong effective project**, kể cả phiên bản kế thừa hoặc version được CI tính trước khi chạy deploy. Đổi branch từ `develop` sang `main` **không tự động đổi** `1.3.0-SNAPSHOT` thành `1.3.0`.

Nếu không khai báo `<snapshotRepository>`, Maven có thể dùng `<repository>` làm đích cho snapshot. Khi `repository` là Nexus hosted có version policy **Release**, quá trình này thường bị từ chối. Vì vậy hãy **khai báo cả hai đích tường minh** khi tổ chức phân tách release và snapshot.

```mermaid
flowchart TD
    M["mvn deploy"] --> V{"Project version<br/>có hậu tố -SNAPSHOT?"}
    V -->|"Có"| S["distributionManagement.snapshotRepository"]
    V -->|"Không"| R["distributionManagement.repository"]
    S --> HS["maven-snapshots (hosted)"]
    R --> HR["maven-releases (hosted)"]
```

**Chính sách của Nexus là một phép kiểm tra độc lập:** nếu POM version là `1.3.0-SNAPSHOT` nhưng URL snapshotRepository trỏ nhầm `maven-releases`, Maven vẫn chọn cấu hình snapshot, song Nexus sẽ từ chối do version policy hoặc policy triển khai. Thứ tự kiểm tra nên là **version → đích Maven chọn → URL → policy Nexus**.

### 4.3. Snapshot lưu theo timestamp và metadata

Khi triển khai snapshot thông thường, bản khai báo `1.3.0-SNAPSHOT` có thể được lưu thành các asset chứa timestamp/build number, ví dụ minh họa:

```text
vn/example/platform/orders-client/1.3.0-SNAPSHOT/
  orders-client-1.3.0-20261130.030000-1.jar
  orders-client-1.3.0-20261130.030000-1.pom
  maven-metadata.xml
```

Timestamp và số build trong ví dụ không phải giá trị sẽ xảy ra cố định. Maven/Nexus duy trì metadata để consumer khai báo version `1.3.0-SNAPSHOT` tìm được bản cụ thể. **Không tự ghép URL timestamped** trong dependency POM; dùng Maven resolver và kiểm tra chính sách update snapshot trên máy client.

Release thường có đường dẫn ổn định hơn:

```text
vn/example/platform/orders-client/1.3.0/
  orders-client-1.3.0.jar
  orders-client-1.3.0.pom
```

Để giữ truy xuất lặp lại đúng bản đã phát hành, nên cấm redeploy release và quản lý version theo quy trình release. Với snapshot, cleanup policy cần tính đến số bản tích lũy, thời gian lưu giữ và yêu cầu debug build cũ.

Nguồn: [Sonatype – Maven Repositories](https://help.sonatype.com/en/maven-repositories.html), [Repository Types](https://help.sonatype.com/en/repository-types.html), [Apache Maven Deploy Plugin – Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html).

## 5. Đặt credential bên ngoài `pom.xml`

### 5.1. `settings.xml` dùng `server.id` tương ứng

Không đặt username/token/password trong `pom.xml`, vì POM thường được commit vào Git và có thể được phát hành kèm artifact. Sử dụng user-specific `~/.m2/settings.xml` hoặc một settings file tạm thời do CI tạo từ secret; Maven hỗ trợ truyền file này bằng `-s`.

Ví dụ tối thiểu dùng biến môi trường do hệ thống CI cấp:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_RELEASE_USER}</username>
      <password>${env.NEXUS_RELEASE_TOKEN}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_SNAPSHOT_USER}</username>
      <password>${env.NEXUS_SNAPSHOT_TOKEN}</password>
    </server>
  </servers>
</settings>
```

Maven hỗ trợ biểu thức `${env.VARIABLE_NAME}` trong user settings. Các biến `NEXUS_RELEASE_USER`, `NEXUS_RELEASE_TOKEN`, `NEXUS_SNAPSHOT_USER` và `NEXUS_SNAPSHOT_TOKEN` phải do môi trường cung cấp thật; chúng không phải credential có sẵn của Nexus. Token có thể được dùng như password trong cách xác thực được instance hỗ trợ.

**Quy tắc khớp ID:**

```text
pom.xml:
  distributionManagement.repository.id        = nexus-releases
  distributionManagement.snapshotRepository.id = nexus-snapshots

settings.xml:
  servers.server[id=nexus-releases]             = credential release
  servers.server[id=nexus-snapshots]            = credential snapshot
```

Không yêu cầu ID bằng tên tài khoản hoặc URL, nhưng **ID phải khớp chính xác**. Nếu dùng một credential cho cả hai đích, có thể tạo hai phần tử `server` với hai ID khác nhau và cùng biến secret, hoặc sử dụng cơ chế alias trên các bản Maven đã hỗ trợ. Để bài lab dễ đối chiếu và phân quyền tách biệt, ví dụ dùng hai server.

### 5.2. Phân biệt credential deploy và credential mirror

Nếu Nexus group `maven-public` yêu cầu xác thực, client có thể cần **thêm** một server có ID trùng với ID của mirror:

```xml
<mirrors>
  <mirror>
    <id>nexus-public</id>
    <mirrorOf>*</mirrorOf>
    <url>https://nexus.example.com/repository/maven-public/</url>
  </mirror>
</mirrors>
```

Ví dụ trên là **một đoạn** bên trong `<settings>`, không phải file độc lập. Nếu group không cho anonymous read, thêm `<server><id>nexus-public</id>...` với quyền read tương ứng. Mirror chỉ điều hướng **đọc dependency/plugin**; nó không thay thế URL deploy trong `distributionManagement`. Nếu `mirrorOf=*`, hãy đảm bảo group cung cấp đầy đủ dependency và plugin Maven project cần dùng.

### 5.3. Cách bảo vệ bí mật khi chạy CI

- Lưu credential bằng secret/credential store của Jenkins, GitHub Actions, GitLab CI hoặc hệ thống tương đương; giới hạn quyền đọc secret theo nhánh/tag và môi trường.
- Truyền secret lúc job chạy (tạo file `settings.xml` ngắn hạn hoặc dùng environment interpolation) và dọn file nhạy cảm khi kết thúc job.
- Không đưa token vào `distributionManagement.url`, tham số dòng lệnh hay log; tránh chạy chế độ debug có thể làm lộ cấu hình nhạy cảm.
- Ưu tiên credential khác nhau cho snapshot và release; chỉ cấp quyền publish release cho job có quy trình duyệt/phê duyệt thích hợp.
- Với Maven phiên bản mới có cơ chế giới hạn **credential repository origins**, đối chiếu origin/host của server và mirror theo tài liệu Maven hiện hành; không tắt bảo vệ này chỉ để chữa lỗi ID cấu hình sai.

Tài liệu nguồn: [Apache Maven – Settings Reference](https://maven.apache.org/settings.html), [Security and Deployment Settings](https://maven.apache.org/guides/mini/guide-deployment-security-settings.html), [Deploying over HTTP, FTP and SSH](https://maven.apache.org/guides/mini/guide-deployment-transports.html).

## 6. Thực hành phát hành snapshot và release

### 6.1. Trước khi chạy

Trên máy phát triển hoặc CI agent:

1. Xác minh `mvn -version` và Java đang sử dụng; bảo đảm project build thành công.
2. Kiểm tra hai hosted Maven repository tồn tại, Online, dùng đúng version policy.
3. Chuẩn bị `settings.xml` với server IDs phù hợp và biến môi trường cho account publish.
4. Xác nhận không dùng phiên bản release đã xuất bản trước đó; chọn tọa độ thử nghiệm riêng trong môi trường staging.
5. Xem `pom.xml` hoặc effective POM: groupId, artifactId, version, packaging và distributionManagement.
6. Đảm bảo Maven có thể tải dependency/plugin để build; nếu chỉ truy cập nội bộ, cần mirror/group hỗ trợ đầy đủ các thành phần.

Ví dụ lệnh xem effective POM (không đưa credential vào POM):

```bash
mvn -B help:effective-pom -Doutput=target/effective-pom.xml
```

Tệp `target/effective-pom.xml` giúp kiểm tra `distributionManagement` thực tế sau khi Maven áp dụng inheritance, plugin configuration và profiles. Với project nhiều module, xem effective POM của **module định phát hành**. Đường dẫn xuất file cần thư mục có thể ghi; một số plugin tạo thư mục đích tự động, nếu không thì tạo `target` trước.

### 6.2. Đưa snapshot lên Nexus

Giữ project version:

```xml
<version>1.3.0-SNAPSHOT</version>
```

Chạy từ thư mục gốc dự án:

```bash
# Lệnh build + kiểm tra + publish; CI settings cung cấp secret theo server.id.
mvn -B -ntp -s /path/to/ci-settings.xml clean deploy
```

Với Maven Deploy Plugin được cấu hình đúng, mục tiêu publish là:

```text
https://nexus.example.com/repository/maven-snapshots/
```

Đầu ra Maven thường có các dòng `Uploading to nexus-snapshots: ...` và `BUILD SUCCESS` nếu hoàn tất. Đừng chỉ nhìn `BUILD SUCCESS` mà bỏ qua thông tin kho đích, vì các plugin/goal khác có thể được cấu hình để bỏ qua deploy.

Một snapshot thường tạo các asset JAR/POM với version có timestamp và build number, kèm metadata. Mục tiêu là xác minh consumer có thể yêu cầu `vn.example.platform:orders-client:1.3.0-SNAPSHOT` và nhận đúng bản Maven metadata đang trỏ tới.

### 6.3. Phát hành release

Trong quy trình release đã được kiểm soát, cập nhật project version thành **`1.3.0`** bằng công cụ quản lý version phù hợp (đồng bộ version parent/children nếu dự án nhiều module). Giữ nguyên `distributionManagement`.

Ví dụ phần version sau khi cập nhật:

```xml
<version>1.3.0</version>
```

Sau khi xác minh source commit/tag, dependency và test, chạy lại:

```bash
mvn -B -ntp -s /path/to/ci-settings.xml clean deploy
```

Lần này Maven chọn:

```text
https://nexus.example.com/repository/maven-releases/
```

Nexus nên từ chối nỗ lực upload lại cùng release GAV nếu deployment policy là **Disable redeploy**. Đó là cơ chế bảo vệ tính bất biến của bản phát hành, không phải lý do cấp thêm quyền `edit` hoặc bật redeploy để “chạy lại CI cho qua”.

Nếu build release thất bại sau khi đã upload một phần các module, phải kiểm tra danh sách artifact đã tồn tại và chính sách phát hành trước khi thử lại. Maven reactor nhiều module không mặc nhiên bảo đảm toàn bộ deploy là một giao dịch nguyên tử. Quy trình release cần có cách phục hồi hoặc phát hành version mới theo chính sách của tổ chức.

## 7. Kiểm chứng đã publish đúng nơi và đúng artifact

### 7.1. Đối chiếu trong Nexus Browse

Mở **Browse** trong Nexus và kiểm tra:

| Kiểm tra | Snapshot | Release |
|---|---|---|
| Repository | `maven-snapshots` | `maven-releases` |
| Maven GAV | `vn.example.platform:orders-client:1.3.0-SNAPSHOT` | `vn.example.platform:orders-client:1.3.0` |
| Asset | JAR, POM, `maven-metadata.xml` theo nhu cầu | JAR, POM và metadata thích hợp |
| Version thực tế | Thường có timestamp/build number | Thường là version cố định `1.3.0` |
| Bằng chứng | Version/metadata đúng, có thể resolve từ Maven | Có thể tải lại đúng JAR/POM, checksum khớp |

Đừng kết luận chỉ dựa vào việc nhìn thấy một file JAR. Maven consumers còn cần POM để phân giải transitive dependencies; snapshot cần metadata hợp lệ để định vị bản timestamped.

### 7.2. Download trực tiếp một release

Giả sử đã có JAR release thật trong hosted, URL tương ứng:

```text
https://nexus.example.com/repository/maven-releases/vn/example/platform/orders-client/1.3.0/orders-client-1.3.0.jar
```

Có thể dùng `curl` để tải lại **đúng byte** từ Nexus. Trong ví dụ, secret đã được truyền từ môi trường và file nguồn Maven đã build có tồn tại:

```bash
RELEASE_URL='https://nexus.example.com/repository/maven-releases/vn/example/platform/orders-client/1.3.0/orders-client-1.3.0.jar'

curl --fail --silent --show-error \
  --user "$NEXUS_READ_USER:$NEXUS_READ_TOKEN" \
  --output /tmp/orders-client-1.3.0-from-nexus.jar \
  --write-out 'download_http=%{http_code}\n' \
  "$RELEASE_URL"

sha256sum \
  target/orders-client-1.3.0.jar \
  /tmp/orders-client-1.3.0-from-nexus.jar
```

Hai checksum SHA-256 phải trùng nếu tệp nguồn chính là bản được deploy, không bị sửa sau bước package. Nếu artifact được ký hoặc có classifier (sources/javadoc), cần kiểm tra thêm các asset tương ứng. Không dùng ví dụ URL này cho snapshot timestamped: hãy để Maven resolver xử lý metadata snapshot.

### 7.3. Resolve qua client Maven mới

Kiểm tra thực tế nên chạy trên **một Maven client hoặc workspace sạch**, để tránh kết quả dương tính giả do artifact còn sẵn trong `~/.m2/repository`. Tại dự án consumer, khai báo:

```xml
<dependencies>
  <dependency>
    <groupId>vn.example.platform</groupId>
    <artifactId>orders-client</artifactId>
    <version>1.3.0</version>
  </dependency>
</dependencies>
```

Với `settings.xml` đã định tuyến download qua `maven-public` và có quyền đọc, chạy:

```bash
mvn -B -ntp -U -s /path/to/consumer-settings.xml dependency:resolve
```

Consumer cần có `<repositories>` hoặc `<mirrors>` phù hợp để tải dependency. Với snapshot, ngoài việc group chứa `maven-snapshots`, **Maven client phải cho phép snapshots trên repository tương ứng**; nhiều định nghĩa repository mặc định tắt snapshot. Vì vậy “snapshot đã xuất hiện trong Browse” không bảo đảm client sẽ tải được nếu cấu hình resolution của client đang chặn snapshot.

Kiểm tra thực tế với `-U` giúp yêu cầu Maven kiểm tra cập nhật snapshot/metadata khi cần, nhưng không thay thế việc đảm bảo repository đúng, quyền read, URL và cache policy.

## 8. Sử dụng trong dự án nhiều module và CI/CD

### 8.1. Khai báo một lần ở parent POM

Ví dụ cấu trúc:

```text
platform-parent/
├── pom.xml                 # packaging pom, distributionManagement
├── orders-client/
│   └── pom.xml             # module A
└── inventory-client/
    └── pom.xml             # module B
```

Thẻ `distributionManagement` **có thể được kế thừa** từ parent POM. Khi hai module cùng sử dụng kho phát hành, đặt cấu hình ở parent giúp tránh sao chép URL và giảm lệch cấu hình. Tuy nhiên, hãy xác minh effective POM của từng module và version thực tế: module có thể ghi đè cấu hình hoặc dùng version khác.

Ví dụ parent POM phần cần thiết:

```xml
<packaging>pom</packaging>
<modules>
  <module>orders-client</module>
  <module>inventory-client</module>
</modules>
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.com/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Đoạn trên **chỉ là fragment** đặt bên trong `<project>` của parent POM; nó không thay thế đầy đủ các trường `modelVersion`, `groupId`, `artifactId` và `version`. Maven reactor có thể deploy parent POM và các module, nên account phải có quyền trên kho dành cho mọi module phù hợp.

### 8.2. Phân nhánh phát hành trong pipeline

Một quy trình CI/CD điển hình:

```mermaid
flowchart TD
    SRC["Source commit"] --> BUILD["Compile, unit test, integration test"]
    BUILD --> POLICY{"Version và điều kiện phát hành"}
    POLICY -->|"x.y.z-SNAPSHOT, nhánh phát triển"| SNAP["Deploy snapshot<br/>Nexus maven-snapshots"]
    POLICY -->|"x.y.z, tag được duyệt"| REL["Deploy release<br/>Nexus maven-releases"]
    POLICY -->|"không được phát hành"| STOP["Dừng trước pha deploy"]
    SNAP --> VERIFY["Kiểm tra GAV, POM, checksum, resolve"]
    REL --> VERIFY
```

Nguyên tắc:

- **CI tự động snapshot:** dùng project version `-SNAPSHOT` và credential chỉ ghi snapshot.
- **CI release:** chỉ chạy khi đủ điều kiện branch/tag/approval, source version **không có** hậu tố `-SNAPSHOT`, và account đủ quyền ghi release.
- **Cả hai:** chạy build/test bắt buộc trước publish, không cho phép biến secret bị in ra log, ghi lại tọa độ GAV, commit và Nexus URL trong báo cáo.
- **Phân tách quyền:** chỉ nhìn branch để quyết định URL không đủ; Maven vẫn chọn từ **version**. Pipeline phải kiểm tra version lẫn policy trước khi chạy `deploy`.

Một bước shell minh họa trong job CI đã được cấu hình Java/Maven và secret:

```bash
# Các biến NEXUS_* phải được CI cấp an toàn trước khi gọi Maven.
# File settings này là file của job, nằm ngoài repository nguồn.
mvn -B -ntp -s /opt/ci/secrets/maven-settings.xml clean deploy
```

Đường dẫn file trên chỉ là ví dụ. Nếu CI không có file settings ở đường dẫn đó, lệnh sẽ lỗi; hãy dùng đường dẫn thật của file được CI tạo/cấp. Không nên in toàn bộ nội dung file chứa secret trong bước debug.

### 8.3. CI muốn override đích trong POM

Maven Deploy Plugin có các tham số:

| Tham số | Ý nghĩa |
|---|---|
| `-DaltDeploymentRepository=id::url` | Đích thay thế chung khi deploy |
| `-DaltReleaseDeploymentRepository=id::url` | Đích thay thế dành cho bản release |
| `-DaltSnapshotDeploymentRepository=id::url` | Đích thay thế dành cho snapshot |

Ví dụ khi cần một đích snapshot thử nghiệm tạm thời:

```bash
mvn -B -ntp -s /path/to/ci-settings.xml clean deploy \
  -DaltSnapshotDeploymentRepository=nexus-staging-snapshots::https://nexus.example.com/repository/maven-staging-snapshots/
```

Trong ví dụ phải tồn tại **hosted repository** `maven-staging-snapshots` và `settings.xml` phải có server ID `nexus-staging-snapshots` với đúng quyền. Cú pháp `id::url` áp dụng cho Maven Deploy Plugin **3.x trở lên**; tài liệu plugin 2.x cũ dùng `id::layout::url`. Tránh lạm dụng override vì khó kiểm soát URL phát hành; POM hoặc parent POM nên là nguồn cấu hình chính, CI dùng override cho tình huống được quản lý rõ.

**Chú ý Maven mới:** các bản Maven gần đây có cơ chế giới hạn origin của credential, và Maven Deploy Plugin 4.x có thêm kiểm tra khi dùng URL override. Nếu gặp cảnh báo/refusal liên quan nguồn URL, hãy xem đúng hướng dẫn phiên bản đang chạy; không tự chuyển credential tới host lạ hoặc tắt cơ chế bảo vệ.

Nguồn: [Maven Deploy Plugin – deploy:deploy parameters](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html), [Maven Deploy Plugin – Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html).

## 9. Xử lý sự cố theo dấu hiệu

### 9.1. Ma trận lỗi thường gặp

| Triệu chứng trong Maven/Nexus | Nguyên nhân có khả năng | Hướng kiểm tra |
|---|---|---|
| `Deployment failed: repository element was not specified` hoặc `repository is missing` | Thiếu `distributionManagement.repository` và không có đích override | Xem effective POM/parent POM và Deploy Plugin |
| `401 Unauthorized` | Sai/mất credential hoặc `server.id` không khớp | Đối chiếu POM ID với `settings.xml`, token và realm |
| `403 Forbidden` | User có thể xác thực nhưng thiếu privilege add/edit cần dùng | Kiểm tra role trên đúng hosted repo, không cấp admin |
| `404 Not Found` | Sai hostname/context path/repository name, repo bị xóa/offline | Kiểm tra URL hiện hành và route của Nexus/reverse proxy |
| `400 Bad Request` / version policy error | `-SNAPSHOT` gửi vào repo Release hoặc ngược lại | Xem version Maven và hai URL trong `distributionManagement` |
| `400/409` khi deploy lại release | Policy Disable redeploy hoặc tọa độ đã tồn tại | Xác định version đã phát hành, dùng quy trình phát hành mới |
| `405 Method Not Allowed` | Đích có thể là proxy/group hoặc reverse proxy chặn HTTP PUT | Publish vào maven2 hosted, kiểm tra gateway |
| `PKIX path building failed` | Java/Maven không tin cậy chứng thư Nexus | Cài CA/truststore đúng, kiểm tra TLS; không bỏ xác minh |
| `No plugin found` / không resolve được dependency | Mirror/group thiếu plugin hoặc mạng bị chặn | Kiểm tra `maven-public`, `mirrorOf` và quyền đọc |
| Snapshot không tìm thấy dù đã deploy | Consumer chưa bật snapshot, metadata cache, sai group | Kiểm tra policy tải snapshot và group membership; thử `-U` |
| Deploy dùng nhầm release thay vì snapshot | Version thực tế không có `-SNAPSHOT` | Xem effective project version và script đổi version |
| Không thấy release dù log `BUILD SUCCESS` | Deploy goal bị skip, `-Dskip...` hoặc dùng nhầm server/URL | Xem log `Uploading to ...`, goal và Nexus Browse |
| Multi-module chỉ một số module hiện diện | Module build/deploy lỗi, skip, cấu hình riêng, permission, policy | Kiểm tra reactor summary, effective POM của từng module |

### 9.2. Quy trình điều tra theo thứ tự

1. **Xem version thực tế:** xác nhận snapshot hay release, kể cả khi version được CI thay đổi.
2. **Xem endpoint:** tìm log `Uploading to ...`; xác nhận URL hosted Maven đúng format.
3. **Xem ID credential:** so ID trong `distributionManagement` hoặc tham số `alt*DeploymentRepository` với ID trong settings file Maven đang sử dụng.
4. **Xem quyền và policy Nexus:** tài khoản cần quyền publish, hosted Version Policy chấp nhận version và Deployment Policy chấp nhận ghi.
5. **Xem mạng/TLS:** DNS, reverse proxy, truststore, firewall và log HTTP nếu request không tới Nexus.
6. **Kiểm chứng artifact:** Browse, POM/metadata và tải lại checksum. Với snapshot, kiểm tra cơ chế update/metadata của client.

Các lỗi HTTP có thể bị tầng proxy biến đổi, nên status trong Maven chỉ là điểm bắt đầu. Lưu log theo request timestamp và repository/path; **không gửi Authorization header, token hoặc password** kèm ticket.

## 10. Ba tình huống thực hành

### Tình huống A: phiên bản snapshot bị deploy vào release

**Hiện trạng:** POM có `<version>2.0.0-SNAPSHOT</version>`; `distributionManagement` chỉ khai báo `<repository>` trỏ `maven-releases`.

**Vấn đề:** Maven không có đích snapshot riêng nên có thể dùng URL release, nơi Nexus Version Policy từ chối snapshot.

**Cách sửa:** thêm `<snapshotRepository>` trỏ tới `maven-snapshots`; cấp credential theo ID và thử `mvn deploy` lại với version snapshot. Không đổi `maven-releases` sang Mixed chỉ để tránh chỉnh POM khi tổ chức đã chủ động tách hai nhóm artifact.

### Tình huống B: release upload thành công lần đầu, lần sau thất bại

**Hiện trạng:** pipeline tag `v2.0.0` đã publish `2.0.0`, lần chạy lại `mvn deploy` nhận `400/409` do chính sách không redeploy.

**Cách xử lý:** xác minh artifact và checksum đã tồn tại, kiểm tra pipeline có chạy hai lần không. Với release bất biến, không bật redeploy tùy tiện. Nếu thực sự cần sửa artifact, phát hành **version mới** theo quy trình của tổ chức, hoặc xử lý rollback/thu hồi qua cơ chế quản trị được phép.

### Tình huống C: tải dependency được, nhưng không publish được

**Hiện trạng:** `mvn package` thành công qua mirror `nexus-public`; `mvn deploy` lỗi `401` trên `nexus-snapshots`.

**Nguyên nhân khả dĩ:** mirror ID và deploy server ID khác nhau. `settings.xml` có credential cho `nexus-public` nhưng không có `nexus-snapshots` hoặc secret snapshot không được CI cấp.

**Cách sửa:** thêm hoặc điều chỉnh server entry ID tương ứng, kiểm tra secret đúng môi trường và role publish. Giữ mirror để đọc; tránh sửa mirrorOf để “chuyển hướng” luồng deploy.

## 11. Checklist trước khi đưa vào CI/CD

### POM và version

- [ ] `groupId`, `artifactId`, `version` và `packaging` chính xác, nhất quán giữa parent/modules.
- [ ] `distributionManagement.repository` trỏ tới **maven2 hosted Release**.
- [ ] `distributionManagement.snapshotRepository` trỏ tới **maven2 hosted Snapshot**.
- [ ] Repository IDs rõ ràng, khớp tuyệt đối với `settings.xml`.
- [ ] Project version phù hợp nhánh/quy trình: snapshot có `-SNAPSHOT`, release không có.

### Nexus và quyền

- [ ] Hai repo thực sự tồn tại, Online, đúng Maven Version Policy và Deployment Policy.
- [ ] CI snapshot/release có credential phù hợp và phạm vi quyền tối thiểu.
- [ ] Blob store còn dung lượng, health ổn, không có maintenance task ảnh hưởng đường ghi.
- [ ] HTTPS, DNS, reverse proxy và CA/truststore đã được kiểm chứng.
- [ ] Mirror/group để tải dependency không bị nhầm với đích publish.

### Chạy thử và nghiệm thu

- [ ] Snapshot build/test/deploy thành công và artifact xuất hiện trong `maven-snapshots`.
- [ ] Release build/test/deploy thành công vào `maven-releases` bằng GAV chưa dùng.
- [ ] Maven log thể hiện đúng repository đích và trạng thái hoàn tất.
- [ ] POM/JAR/metadata tải lại được; checksum/digest (nếu áp dụng) đúng bản build.
- [ ] Consumer trên workspace sạch resolve được release; consumer snapshot có bật snapshot policy và resolve được snapshot.
- [ ] Log và báo cáo CI không chứa secret; quyền release chỉ dành cho job được cho phép.

## 12. Câu hỏi kiểm tra kiến thức

**Câu 1.** Tại sao không nên dùng URL `maven-public` (group) trong `distributionManagement.repository`?

**Gợi ý:** Group là điểm đọc tổng hợp. Đích publish thông thường là hosted repository có version/deployment policy riêng.

**Câu 2.** POM có `<version>4.0.0-SNAPSHOT</version>`, chỉ khai báo `<repository>`. Maven có luôn thất bại ngay vì thiếu `snapshotRepository` không?

**Gợi ý:** Không nhất thiết; Deploy Plugin có thể dùng repository mặc định cho snapshot. Lỗi thường lộ ra ở Nexus nếu đích chỉ nhận release. Vì vậy nên khai báo cả hai khi tách kho.

**Câu 3.** `distributionManagement.snapshotRepository.id` là `team-snapshot`, còn settings chỉ có `server.id = nexus-snapshots`. Lỗi nào thường xuất hiện?

**Gợi ý:** Maven không tìm credential theo ID `team-snapshot`, server có thể trả 401/403 dù URL đúng.

**Câu 4.** CI đang chạy trên branch `main` nhưng Maven project version vẫn là `5.0.0-SNAPSHOT`. Deploy chọn đâu?

**Gợi ý:** Snapshot repository, vì version Maven quyết định phân loại. Branch chỉ là tín hiệu cho policy CI.

**Câu 5.** Vì sao một lần tải được JAR trực tiếp chưa chắc đủ chứng minh consumer Maven hoạt động?

**Gợi ý:** Maven còn đọc POM, metadata và transitive dependencies; snapshot cần cập nhật metadata để tìm bản timestamped.

### Ghi nhớ

- `distributionManagement.repository` là đích **release**; `snapshotRepository` là đích **snapshot**.
- Maven quyết định theo **project version**, cụ thể là hậu tố `-SNAPSHOT`.
- `settings.xml` lưu thông tin xác thực; `server.id` phải khớp **distributionManagement repository ID**.
- Mirror/group phục vụ **download**, hosted release/snapshot phục vụ **publish**.
- Policy Nexus kiểm tra riêng **version được chấp nhận** và **quyền/khả năng redeploy**; POM đúng nhưng server policy sai vẫn thất bại.
- CI nên publish snapshot thường xuyên, release từ quy trình kiểm soát, và kiểm chứng bằng POM/metadata/checksum.

### Tài liệu tham khảo

1. [Apache Maven – Deploy Plugin Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html).
2. [Apache Maven – Deploy Plugin Parameters](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html).
3. [Apache Maven – Settings Reference](https://maven.apache.org/settings.html).
4. [Apache Maven – Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html).
5. [Apache Maven – Security and Deployment Settings](https://maven.apache.org/guides/mini/guide-deployment-security-settings.html).
6. [Sonatype – Maven Repositories](https://help.sonatype.com/en/maven-repositories.html).
7. [Sonatype – Repository Types](https://help.sonatype.com/en/repository-types.html).
