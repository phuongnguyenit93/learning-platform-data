# Hiểu cấu trúc đường dẫn và maven-metadata.xml

## Mục tiêu bài học

Trong Sonatype Nexus Repository, một Maven artifact có thể xuất hiện với tọa độ ngắn như `io.acme.platform:billing-sdk:2.7.1`, nhưng Maven, Gradle và CI thực sự trao đổi các tệp qua những **URL tuân theo Maven repository layout**. Bên cạnh JAR/POM, Maven còn đọc `maven-metadata.xml` để khám phá phiên bản, xác định bản SNAPSHOT theo timestamp và giải quyết tiền tố lệnh của Maven plugin.

Sau bài thuộc chương **Kho Maven**, bạn có thể:

- Ánh xạ `groupId`, `artifactId`, `version`, `classifier`, `extension` thành URL chính xác trong Nexus.
- Phân biệt POM của một phiên bản, `maven-metadata.xml` của repository và tệp metadata được Maven cache trong `.m2`.
- Đọc và giải thích đủ **ba cấp metadata: G (groupId), A (artifactId) và V (SNAPSHOT version)**.
- Theo dõi đường đi của một lần resolve qua Maven client → Nexus group → hosted/proxy → upstream.
- Cấu hình endpoint đọc, endpoint publish và các chính sách Maven của Nexus; phân tích lỗi `401/403/404`, SNAPSHOT lỗi thời, metadata chưa cập nhật.
- Kiểm tra và sửa vấn đề bằng thao tác được Nexus hỗ trợ, không chỉnh sửa database/blob store hoặc các tệp metadata trực tiếp trên filesystem.

> **Phiên bản tham chiếu:** Bài dùng Maven repository layout hiện đại (`maven2`/`default`) và Nexus Repository 3.x. Những đường dẫn `nexus.example.org`, tọa độ `io.acme.platform` và thời gian bên dưới đều là **ví dụ giả định**. UI, cache và tác vụ maintenance thay đổi theo phiên bản Nexus; trước khi xử lý production phải đối chiếu tài liệu của bản đang vận hành.

## 1. Maven repository là không gian đường dẫn có quy tắc

Một Maven repository có thể là **remote repository** phục vụ qua HTTP(S) (ví dụ Nexus) hoặc **local repository** trên máy developer/CI (thường là `~/.m2/repository`). Maven sử dụng tọa độ và quy tắc layout để xác định vị trí tệp cần tải; đường dẫn trong repository **không giống tùy ý tên thư mục trong blob store** của Nexus.

### 1.1. Tọa độ artifact

| Thành phần | Chức năng | Ví dụ |
|---|---|---|
| `groupId` | Namespace của tổ chức/nhóm thư viện | `io.acme.platform` |
| `artifactId` | Tên module/gói trong namespace | `billing-sdk` |
| `version` | Phiên bản được yêu cầu | `2.7.1` hoặc `2.8.0-SNAPSHOT` |
| `packaging` / `type` | Cách tạo và xử lý artifact | `jar`, `pom`, `war` |
| `classifier` (tùy chọn) | Biến thể cùng GAV | `sources`, `javadoc`, `tests` |
| Extension | Phần mở rộng của **tệp thực** | `.jar`, `.pom`, `.war` |

Tọa độ thường gọi là **GAV** (`groupId:artifactId:version`) hoặc **GAVCE** khi xét thêm classifier/extension. `packaging` không phải lúc nào cũng trùng extension; plugin có thể khai báo `type` và ánh xạ đến extension/classifier khác. Vì vậy cần xem cấu hình Maven và artifact thực tế trước khi suy tên tệp cho loại đặc biệt.

Ví dụ trong `pom.xml`:

~~~xml
<dependency>
  <groupId>io.acme.platform</groupId>
  <artifactId>billing-sdk</artifactId>
  <version>2.7.1</version>
</dependency>
~~~

Maven mặc định cần JAR để biên dịch và POM để biết dependency/transitive dependency (trừ khi loại artifact yêu cầu khác).

### 1.2. Công thức tạo đường dẫn release

Với một tọa độ Maven thông thường:

~~~text
groupPath = groupId.replace(".", "/")

<repo-base>/<groupPath>/<artifactId>/<version>/
    <artifactId>-<version>[-<classifier>].<extension>
~~~

Ví dụ Nexus có endpoint đọc:

~~~text
https://nexus.example.org/repository/maven-public/
~~~

Thay `groupId=io.acme.platform`, `artifactId=billing-sdk`, `version=2.7.1`:

~~~text
https://nexus.example.org/repository/maven-public/
    io/acme/platform/billing-sdk/2.7.1/
    billing-sdk-2.7.1.jar
~~~

Dòng trên được chia xuống để dễ đọc; **URL HTTP thực phải viết liền**:

~~~text
https://nexus.example.org/repository/maven-public/io/acme/platform/billing-sdk/2.7.1/billing-sdk-2.7.1.jar
~~~

Cùng thư mục có thể chứa:

~~~text
io/acme/platform/billing-sdk/
├── maven-metadata.xml
├── 2.7.0/
│   ├── billing-sdk-2.7.0.jar
│   └── billing-sdk-2.7.0.pom
└── 2.7.1/
    ├── billing-sdk-2.7.1.pom
    ├── billing-sdk-2.7.1.jar
    ├── billing-sdk-2.7.1-sources.jar
    ├── billing-sdk-2.7.1-javadoc.jar
    ├── billing-sdk-2.7.1.jar.sha1
    └── billing-sdk-2.7.1.jar.asc
~~~

Các tệp `.sha1`, `.md5`, `.sha256` hoặc chữ ký `.asc` **có thể** xuất hiện theo nguồn gói, chính sách publish và công cụ; **không phải** mỗi artifact đều bắt buộc có đúng tập tệp trong ví dụ. POM có thể là artifact chính cho `packaging=pom` (parent POM, BOM) và **không có JAR**; muốn tra POM hãy yêu cầu `.pom`, đừng mặc định mọi GAV có `.jar`.

**Quy tắc tránh nhầm:** Tên file gồm `artifactId-version[-classifier].extension`; đường dẫn thư mục gồm `groupId` chuyển dấu chấm thành dấu `/`, sau đó là `artifactId` và **thư mục version**. Phải giữ nguyên chữ hoa/chữ thường của từng thành phần; nhiều hệ thống lưu trữ và HTTP URL phân biệt case.

### 1.3. So sánh Maven remote path và Nexus blob storage

~~~mermaid
flowchart LR
    Maven["Maven / Gradle client"] -->|"GET /repository/maven-public/io/.../billing-sdk-2.7.1.jar"| Group["Nexus Maven group"]
    Group --> Hosted["Maven hosted nội bộ"]
    Group --> Proxy["Maven proxy bên ngoài"]
    Proxy --> Central["Maven Central / upstream"]
    Hosted --> Storage["Nexus metadata database + blob store"]
    Proxy --> Storage
~~~

Đường dẫn HTTP `/repository/<repo-name>/...` là **giao diện Maven**. Backend blob store của Nexus có cách đánh địa chỉ và metadata riêng; một URL `.jar` không xác định trực tiếp tên tệp vật lý dưới thư mục `blobs`. Không xóa, đổi tên hoặc tự ghi file blob để quản lý Maven artifact.

## 2. `maven-metadata.xml` là gì?

`maven-metadata.xml` là tệp XML mô tả **thông tin ở cấp repository phục vụ việc khám phá/giải phiên bản**. Maven và các công cụ tương thích sử dụng nó tự động. Theo Apache Maven, nó khác với một artifact có tọa độ GAV; người dùng không khai báo dependency trực tiếp đến `maven-metadata.xml`.

**Đừng nhầm hai loại XML:**

| Tệp | Phạm vi | Nội dung | Dùng để làm gì? |
|---|---|---|---|
| `billing-sdk-2.7.1.pom` | **Một phiên bản** của một dự án | GAV, dependencies, packaging, dependencyManagement, plugin config… | Phân giải dependency graph và xây dựng dự án |
| `maven-metadata.xml` | **Một thư mục G, A hoặc V** của repository | Danh mục phiên bản, ánh xạ SNAPSHOT, plugin prefix | Khám phá phiên bản và địa chỉ artifact |
| `maven-metadata-<repo-id>.xml` trong local repo | **Cache cục bộ theo repository ID** | Bản metadata Maven tải từ remote | Hỗ trợ resolve và update policy ở máy build |
| `maven-metadata-local.xml` trong local repo | **Metadata của artifact cài cục bộ** (khi có) | Thông tin local install | Hỗ trợ resolver trên máy đó |

Tên `maven-metadata.xml` có thể lặp lại nhiều lần trong cùng Maven repository vì **vị trí thư mục quyết định ý nghĩa**. Apache Maven định nghĩa ba cấp: **G**, **A** và **V**. <https://maven.apache.org/repositories/metadata.html>

## 3. Ba cấp `maven-metadata.xml`: G, A, V

### 3.1. Cấp G — groupId: ánh xạ prefix Maven plugin

Vị trí:

~~~text
<repo-base>/io/acme/platform/maven-metadata.xml
~~~

Cấp này chủ yếu phục vụ **plugin prefix resolution**: từ lệnh dạng `mvn acme:lint` suy ra Maven plugin thực sự có `artifactId` nào, trong các `pluginGroups` đã khai báo. Ví dụ metadata minh họa:

~~~xml
<metadata>
  <groupId>io.acme.platform</groupId>
  <plugins>
    <plugin>
      <name>Acme Quality Maven Plugin</name>
      <prefix>acme</prefix>
      <artifactId>acme-maven-plugin</artifactId>
    </plugin>
  </plugins>
</metadata>
~~~

Khác với metadata cấp A, metadata cấp G **không có nhiệm vụ liệt kê tất cả artifact** thuộc groupId. Nếu chỉ sử dụng JAR `billing-sdk` bình thường, bạn có thể không cần metadata cấp G.

Để Maven tìm plugin của group nội bộ khi dùng tiền tố ngắn, `settings.xml` có thể khai báo:

~~~xml
<pluginGroups>
  <pluginGroup>io.acme.platform</pluginGroup>
</pluginGroups>
~~~

Đây là kỹ thuật riêng cho plugin prefix. Maven vẫn có thể gọi plugin bằng tọa độ đầy đủ mà không cần khám phá prefix. Một đường dẫn có thể trùng nghĩa cấp G và cấp A trong trường hợp đặt tên groupId/artifactId gây chồng lấn; thiết kế namespace hợp lý để giảm bất ngờ.

### 3.2. Cấp A — groupId + artifactId: khám phá phiên bản

Vị trí:

~~~text
<repo-base>/io/acme/platform/billing-sdk/maven-metadata.xml
~~~

Ví dụ khi một endpoint Maven group cung cấp cả bản release và SNAPSHOT từ những member phù hợp:

~~~xml
<metadata>
  <groupId>io.acme.platform</groupId>
  <artifactId>billing-sdk</artifactId>
  <versioning>
    <latest>2.8.0-SNAPSHOT</latest>
    <release>2.7.1</release>
    <versions>
      <version>2.7.0</version>
      <version>2.7.1</version>
      <version>2.8.0-SNAPSHOT</version>
    </versions>
    <lastUpdated>20261130031522</lastUpdated>
  </versioning>
</metadata>
~~~

Ý nghĩa:

| Trường XML | Diễn giải |
|---|---|
| `groupId`, `artifactId` | Xác định tọa độ GA của danh mục |
| `versions/version` | Các version mà metadata cho biết có thể khám phá ở repository đó |
| `latest` | Giá trị “latest” theo trạng thái metadata và thứ tự publish/cập nhật, **có thể là SNAPSHOT** |
| `release` | Giá trị release được metadata công bố, không chứa hậu tố `-SNAPSHOT` |
| `lastUpdated` | Thời điểm metadata cập nhật, định dạng UTC `yyyyMMddHHmmss` |

**Không dùng `latest` hoặc `release` như cách khóa dependency production.** Giá trị này có thể thay đổi theo publish, cache, proxy/group và chiến lược chọn phiên bản; `latest` cũng không phải bằng chứng “phiên bản lớn nhất theo SemVer”. Ưu tiên khai báo **version cụ thể**, quản lý version ranges có kiểm soát và pin plugin versions trong build.

Một Maven hosted chỉ nhận **Release** sẽ không nhất thiết có phiên bản `-SNAPSHOT` như ví dụ. Metadata cấp A nhìn thấy tại **group** có thể phản ánh dữ liệu được **tổng hợp từ nhiều member**, và không phải là một file do developer tự upload vào group.

### 3.3. Cấp V — version SNAPSHOT: ánh xạ tới bản timestamp

Vị trí:

~~~text
<repo-base>/io/acme/platform/billing-sdk/2.8.0-SNAPSHOT/maven-metadata.xml
~~~

Khi CI publish `2.8.0-SNAPSHOT`, repository thường lưu artifact với **phiên bản timestamp cụ thể**. Ví dụ lần deploy thứ 5 vào 03:15:22 UTC ngày 30/11/2026:

~~~text
io/acme/platform/billing-sdk/2.8.0-SNAPSHOT/
├── maven-metadata.xml
├── billing-sdk-2.8.0-20261130.031522-5.pom
├── billing-sdk-2.8.0-20261130.031522-5.jar
└── billing-sdk-2.8.0-20261130.031522-5-sources.jar
~~~

Metadata cấp V tương ứng:

~~~xml
<metadata>
  <groupId>io.acme.platform</groupId>
  <artifactId>billing-sdk</artifactId>
  <version>2.8.0-SNAPSHOT</version>
  <versioning>
    <snapshot>
      <timestamp>20261130.031522</timestamp>
      <buildNumber>5</buildNumber>
    </snapshot>
    <lastUpdated>20261130031522</lastUpdated>
    <snapshotVersions>
      <snapshotVersion>
        <extension>jar</extension>
        <value>2.8.0-20261130.031522-5</value>
        <updated>20261130031522</updated>
      </snapshotVersion>
      <snapshotVersion>
        <extension>pom</extension>
        <value>2.8.0-20261130.031522-5</value>
        <updated>20261130031522</updated>
      </snapshotVersion>
      <snapshotVersion>
        <classifier>sources</classifier>
        <extension>jar</extension>
        <value>2.8.0-20261130.031522-5</value>
        <updated>20261130031522</updated>
      </snapshotVersion>
    </snapshotVersions>
  </versioning>
</metadata>
~~~

Các trường quan trọng:

- `version` bên ngoài là **baseVersion** `2.8.0-SNAPSHOT`, vẫn xuất hiện trong **tên thư mục**.
- `snapshot.timestamp` có dạng UTC `yyyyMMdd.HHmmss`, `buildNumber` là số lần build/deploy được đánh số.
- `snapshotVersions` cho phép resolver chọn **giá trị cụ thể theo extension và classifier**; một bản release có thể có JAR, POM, sources với các lần cập nhật/giá trị khác nhau.
- `updated` và `lastUpdated` có dạng `yyyyMMddHHmmss` (UTC).
- Metadata chỉ mô tả các bản/biến thể mà repository công bố; các bản timestamp cũ có thể vẫn tồn tại nếu retention chưa dọn.

**Điểm rất dễ nhầm:** Maven client khai báo `2.8.0-SNAPSHOT`, nhưng có thể tải file `billing-sdk-2.8.0-20261130.031522-5.jar`. **Thư mục** vẫn tên `2.8.0-SNAPSHOT`. Không tìm JAR snapshot bằng cách chỉ đoán tên file `billing-sdk-2.8.0-SNAPSHOT.jar` trên remote; hãy đọc metadata cấp V.

Release `2.7.1` **không cần metadata cấp V** vì đường dẫn tệp đã xác định trực tiếp bằng GAV. Một số repository cũ hoặc quy trình không duy nhất có thể chứa tên SNAPSHOT không timestamp; không lấy chúng làm mặc định cho thiết kế hiện đại.

### 3.4. So sánh nhanh ba cấp

| Cấp | Đường dẫn sau repository base | Nội dung quyết định |
|---|---|---|
| **G** | `io/acme/platform/maven-metadata.xml` | `plugins/plugin[]`: plugin prefix → artifactId |
| **A** | `io/acme/platform/billing-sdk/maven-metadata.xml` | `versioning/versions[]`, `latest`, `release`, `lastUpdated` |
| **V** | `io/acme/platform/billing-sdk/2.8.0-SNAPSHOT/maven-metadata.xml` | `snapshot` và `snapshotVersions[]` → timestamped files |

Các định nghĩa và ví dụ XML này dựa trên [Maven Metadata](https://maven.apache.org/repositories/metadata.html) và [Maven Repository Metadata Model](https://maven.apache.org/ref/3-LATEST/maven-repository-metadata/repository-metadata.html).

## 4. Maven client giải quyết release và SNAPSHOT như thế nào?

### 4.1. Resolve release có version cố định

Ví dụ dependency `io.acme.platform:billing-sdk:2.7.1`:

1. Maven đọc `pom.xml`, `settings.xml`, repository definitions và dependency graph.
2. Maven xem cache local; nếu cần lấy remote thì áp dụng mirror/rules và xác định URL phù hợp.
3. Maven yêu cầu POM để phân giải dependencies, sau đó yêu cầu JAR (hoặc extension cần thiết).
4. Nexus group tìm nội dung theo member hosted/proxy; nếu đến proxy thì Nexus có thể tải từ upstream và cache.
5. Maven lưu kết quả trong local repository để những build tiếp theo tái sử dụng, tùy chính sách cập nhật và trạng thái cache.

~~~mermaid
sequenceDiagram
    participant CI as CI runner
    participant Maven as Maven resolver
    participant Local as Local .m2 cache
    participant Group as Nexus Maven group
    participant Member as Hosted/Proxy member
    participant Up as Upstream registry
    CI->>Maven: mvn verify
    Maven->>Local: Tìm POM/JAR đã có
    alt Cần tải remote
        Maven->>Group: GET .../2.7.1/billing-sdk-2.7.1.pom
        Group->>Member: Resolve theo member
        opt Proxy chưa cache
            Member->>Up: Fetch POM/JAR
            Up-->>Member: Nội dung
        end
        Member-->>Group: Nội dung
        Group-->>Maven: POM/JAR
        Maven->>Local: Cache nội dung
    end
    Maven-->>CI: Build result
~~~

Với **release đã pin version**, đường dẫn trong repository xác định trực tiếp. Metadata cấp A có thể được dùng cho **khám phá phiên bản/version range** hoặc các thao tác liên quan, nhưng không phải mọi request release cố định đều bắt đầu bằng tải `maven-metadata.xml`.

### 4.2. Resolve SNAPSHOT

Khi dependency là `2.8.0-SNAPSHOT`, resolver cần xác định bản build timestamp mà repository đang công bố (trừ khi cache và update policy cho phép dùng kết quả đã có):

~~~mermaid
sequenceDiagram
    participant M as Maven/CI
    participant L as Local metadata cache
    participant N as Nexus group
    M->>L: Có metadata SNAPSHOT còn hợp lệ?
    alt Cần cập nhật
        M->>N: GET .../2.8.0-SNAPSHOT/maven-metadata.xml
        N-->>M: snapshotVersions jar/pom + timestamp
        M->>L: Cập nhật metadata local
    end
    M->>N: GET .../2.8.0-SNAPSHOT/billing-sdk-2.8.0-20261130.031522-5.pom
    N-->>M: POM
    M->>N: GET .../2.8.0-SNAPSHOT/billing-sdk-2.8.0-20261130.031522-5.jar
    N-->>M: JAR
~~~

Sơ đồ là luồng giải thích, chưa thể hiện đầy đủ mọi trường hợp resolver dùng cache hoặc tải nhiều classifier. `updatePolicy` và cache ở **cả Maven client và Nexus proxy/group** có thể khiến cùng tọa độ SNAPSHOT vẫn trỏ đến bản timestamp cũ.

**Không nên dùng SNAPSHOT cho bản triển khai cần lặp lại chính xác.** Nếu production phải tái triển khai đúng bản đã kiểm thử, dùng release/version ổn định hoặc ghi chính xác timestamped snapshot/checksum trong quy trình đã được phê duyệt; thực tế nên ưu tiên release bất biến và bảo vệ chống overwrite.

### 4.3. Maven local repository giữ metadata riêng

Trong máy CI/developer, Maven có thể lưu:

~~~text
~/.m2/repository/io/acme/platform/billing-sdk/
├── maven-metadata-nexus-read.xml
├── 2.7.1/
│   ├── billing-sdk-2.7.1.jar
│   ├── billing-sdk-2.7.1.pom
│   └── _remote.repositories
└── 2.8.0-SNAPSHOT/
    ├── maven-metadata-nexus-read.xml
    └── các tệp snapshot đã tải
~~~

Tên `nexus-read` trong `maven-metadata-nexus-read.xml` đến từ **repository ID** mà resolver nhìn thấy (có thể là ID của mirror), **không phải** tên bắt buộc của Nexus hosted. Các file cục bộ như `_remote.repositories`, `.lastUpdated` hoặc `maven-metadata-local.xml` hỗ trợ cache/tracking. Chúng **không phải** là tệp cần upload vào Maven hosted.

Đối với bài kiểm thử đường đọc Nexus, một runner có `.m2` được cache từ lần trước có thể resolve thành công mà không gọi Nexus. Kiểm tra cần dùng local cache riêng hoặc quan sát HTTP requests để xác định server thực sự trả artifact.

## 5. Nexus hosted, proxy và group tác động đến metadata

### 5.1. Hosted repository: nguồn publish nội bộ

Nexus Maven hosted nhận artifact do client publish và lưu nội dung/metadata. Thường tạo:

| Repository | Type | Version Policy | Mục đích |
|---|---|---|---|
| `maven-releases` | Maven 2 hosted | **Release** | JAR/POM được phát hành ổn định |
| `maven-snapshots` | Maven 2 hosted | **Snapshot** | Bản build đang phát triển có thể publish liên tục |
| `maven-experimental` | Maven 2 hosted | **Mixed** khi có lý do hợp lệ | Trường hợp thử nghiệm hoặc yêu cầu tương thích đặc biệt |

Theo Sonatype, **Release**, **Snapshot** và **Mixed** là ba lựa chọn version policy của Maven. Với layout policy:

- **Strict**: ưu tiên mặc định khi build bằng Maven và các client tuân chuẩn layout.
- **Permissive**: chấp nhận những path không tuân đủ chuẩn của một số công cụ/nguồn đặc biệt; chỉ bật nếu đã xác minh nhu cầu.

Tách release/snapshot giúp kiểm soát retention, quyền publish và khả năng cập nhật nội dung. Release production nên áp quy tắc **không ghi đè một phiên bản đã công bố** khi format và chính sách repository cho phép.

Dùng `mvn deploy`/plugin hoặc một client tương thích để publish. **Không copy JAR/POM vào thư mục blob**, vì Nexus phải duy trì cả metadata và các tham chiếu nội bộ. Metadata Maven có thể được client deploy cập nhật; Nexus có task repair chính thức để xử lý hosted metadata hỏng khi cần.

### 5.2. Proxy repository: metadata cũng được cache

`maven-central` proxy nhận request từ client và truy cập Maven Central hoặc upstream nếu cache chưa đủ. Với `maven-metadata.xml`, **cache age/update policy của Nexus** có thể khiến client nhìn thấy dữ liệu cũ, kể cả khi vừa chạy `mvn -U`.

Trong cấu hình proxy cần kiểm tra:

- Remote storage URL, DNS/TLS/auth upstream và trạng thái repository.
- **Metadata max age** và cache invalidation; đừng đánh đồng với thời gian cache binary.
- Negative cache/Not Found Cache: một lần không tìm thấy artifact có thể được cache và ảnh hưởng các lần thử tiếp theo.
- Maven version policy và layout policy phù hợp upstream.
- Dấu hiệu lỗi upstream, thay đổi nội dung và chính sách supply chain có tích hợp nếu có.

Proxy cache không biến dependency bên ngoài thành bản nội bộ đã được phê duyệt. Nếu dùng Repository Firewall hoặc các policy khác, phải xác định phạm vi bảo vệ trước khi đưa proxy vào group phục vụ production.

### 5.3. Group repository: URL đọc tổng hợp, metadata có thể hợp nhất

Một Maven group như `maven-public` có thể có member:

~~~text
maven-public (group)
├── maven-releases (hosted)
├── maven-snapshots (hosted)
└── maven-central (proxy)
~~~

Maven client chỉ cần cấu hình một **URL đọc**. Tuy nhiên, `maven-metadata.xml` ở URL group có thể được Nexus **tổng hợp/hợp nhất** từ metadata các member. Vì vậy dữ liệu nhìn qua group không nhất thiết bằng đúng một XML nằm trong hosted hoặc proxy riêng lẻ.

**Thứ tự member là quyết định kiến trúc:** nếu cùng tọa độ/phiên bản xuất hiện ở nhiều member, nhóm quản trị phải kiểm thử nội dung thực tế được chọn, tránh dependency confusion và tránh trùng namespace giữa gói nội bộ và công cộng.

Một sự cố phiên bản đáng biết:

> Sonatype ghi nhận ở Nexus Repository **3.90.x–3.92.x**, Maven group có **proxy làm member trực tiếp** có thể giữ merged `maven-metadata.xml` cũ và không kiểm tra lại upstream, làm bỏ sót SNAPSHOT mới. Vấn đề được sửa trong **3.93.0**. Nếu chạy bản bị ảnh hưởng, tham khảo release notes và cân nhắc nâng cấp; giải pháp tạm theo Sonatype là **invalidate cache** group sau khi upstream deploy. Không xóa blob hoặc sửa metadata trực tiếp. Xem [Nexus 3.92.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-92-0-release-notes.html).

### 5.4. Các trạng thái nhìn thấy cần phân biệt

| Trạng thái | Ý nghĩa và ảnh hưởng |
|---|---|
| Nexus Search có component | Database/index biết về component; chưa chứng minh Maven client lấy được mọi asset |
| Nexus Browse thấy POM/JAR | Nội dung được lưu/cached ở repo tương ứng; quyền truy cập thực tế có thể khác |
| GET metadata cấp A trả 200 | Metadata có sẵn ở endpoint; chưa bảo đảm version cụ thể có cả POM/JAR |
| GET metadata cấp V trả 200 | Resolver có bản ánh xạ SNAPSHOT; binary timestamped vẫn có thể lỗi |
| `mvn verify` pass trên runner cũ | Có thể hoàn toàn dùng cache local `.m2` |
| Publish vào hosted thành công | Artifact đã được nhận, nhưng group/CI consumer còn chịu tác động cache và quyền |

## 6. Cấu hình Maven client: đọc qua group, ghi vào hosted

### 6.1. Mirror endpoint đọc

Ví dụ `settings.xml` cho CI:

~~~xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-read</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

`external:*` mirror các remote repositories bên ngoài máy local; phạm vi mirror thực tế còn phụ thuộc resolver/settings và những repository được định nghĩa. Nên kiểm tra cấu hình hiệu lực với plugin và dependencies đặc biệt trước khi áp toàn tổ chức. Nếu mọi thứ phải đi qua Nexus, kết hợp quy tắc mạng và quyền để tránh CI bỏ qua mirror.

Ví dụ Maven command chạy trong CI:

~~~bash
mvn -B -ntp -s settings.xml verify
~~~

### 6.2. Khai báo hosted endpoint để publish

Trong `pom.xml` của dự án:

~~~xml
<project>
  <!-- Các trường groupId, artifactId, version và build khác -->
  <distributionManagement>
    <repository>
      <id>nexus-releases</id>
      <url>https://nexus.example.org/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshots</id>
      <url>https://nexus.example.org/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>
</project>
~~~

Đây là đoạn minh họa của POM, **không phải POM đầy đủ có thể build riêng**. Maven tự chọn `repository` hay `snapshotRepository` theo version của dự án khi chạy `deploy`.

Trong `settings.xml` do runner tạo **ở job được phép publish**, khai báo credentials theo ID:

~~~xml
<settings>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_TOKEN}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_TOKEN}</password>
    </server>
  </servers>
</settings>
~~~

Đây là **minh họa cách Maven đọc biến môi trường**, không có giá trị secret thật. Các ID phải khớp `distributionManagement`; dùng token/identity riêng cho snapshot và release khi có thể để giới hạn blast radius. Trong môi trường thật, ghép mirror và servers vào một cấu hình settings hợp lệ do CI quản lý. Không commit token vào Git, không cấp quyền publish cho job pull request và không hiển thị `settings.xml` chứa bí mật trong log.

Ví dụ:

~~~text
PR / test job:
  read Maven group; chạy mvn verify
  không có quyền publish

Integration job:
  đọc Maven group; phiên bản 2.8.0-SNAPSHOT
  publish vào maven-snapshots nếu workflow cho phép

Protected release job:
  build/test/scan theo release gate
  phiên bản 2.7.1 (không có -SNAPSHOT)
  publish vào maven-releases, kiểm tra URL và checksum
~~~

Nexus chịu trách nhiệm **xác thực và lưu** artifact. Maven Deploy Plugin chịu trách nhiệm **gửi** POM/JAR/metadata. CI chịu trách nhiệm **khi nào và bằng identity nào** bước publish được chạy.

### 6.3. Tác động của upload metadata và client song song

Nhiều CI job publish song song cho cùng một artifactId hoặc cùng `-SNAPSHOT` có thể tạo race về metadata, thứ tự version hoặc trạng thái deploy. Không dựa vào việc tự tay ghép/chỉnh `maven-metadata.xml`. Với release, đặt version bất biến và serialize bước phát hành khi cần. Với SNAPSHOT, dùng client Maven/Gradle được hỗ trợ, theo dõi `mvn deploy` status, kiểm tra metadata sau upload và điều chỉnh concurrency trên nhánh phát hành nếu phát sinh xung đột.

## 7. Quy trình kiểm tra URL và metadata an toàn

### 7.1. Tính trước đường dẫn kỳ vọng

Giả sử cần xác minh release `io.acme.platform:billing-sdk:2.7.1`:

~~~text
Repository base:
https://nexus.example.org/repository/maven-public/

Metadata A:
io/acme/platform/billing-sdk/maven-metadata.xml

POM:
io/acme/platform/billing-sdk/2.7.1/billing-sdk-2.7.1.pom

JAR:
io/acme/platform/billing-sdk/2.7.1/billing-sdk-2.7.1.jar
~~~

Với SNAPSHOT `2.8.0-SNAPSHOT`, đọc:

~~~text
io/acme/platform/billing-sdk/2.8.0-SNAPSHOT/maven-metadata.xml
~~~

Sau đó lấy `snapshotVersions` tương ứng với `jar`, `pom` hoặc classifier mong muốn để tính **tên file timestamped**, tránh tự đoán số build.

### 7.2. Dùng HTTP GET để phân biệt lỗi

Ví dụ từ máy có quyền truy cập vào Nexus (giả định public read hoặc môi trường đã có cấu hình xác thực hợp lệ):

~~~bash
NEXUS_BASE="https://nexus.example.org/repository/maven-public"

# Đọc danh sách phiên bản
curl -fsS \
  "$NEXUS_BASE/io/acme/platform/billing-sdk/maven-metadata.xml"

# Kiểm tra POM release; -I cũng có thể dùng nếu endpoint cho phép HEAD
curl -fsS \
  "$NEXUS_BASE/io/acme/platform/billing-sdk/2.7.1/billing-sdk-2.7.1.pom"

# Đọc ánh xạ snapshot
curl -fsS \
  "$NEXUS_BASE/io/acme/platform/billing-sdk/2.8.0-SNAPSHOT/maven-metadata.xml"
~~~

Nếu Nexus yêu cầu authentication, hãy dùng service account **read-only** và cách truyền credential an toàn của môi trường; không đặt password vào URL, command history hoặc log. Không dùng GET binary JAR bằng `curl` nếu mục đích là đọc nội dung ra terminal; hãy dùng Maven hoặc tải vào nơi thử nghiệm có kiểm soát.

Để thử resolver thực tế bằng một local cache **riêng**, có thể dùng Maven Dependency Plugin với `-Dmaven.repo.local` trỏ tới đường dẫn rỗng dành cho test:

~~~bash
mvn -B -ntp -U -s settings.xml \
  -Dmaven.repo.local=./.m2-test \
  dependency:get \
  -Dartifact=io.acme.platform:billing-sdk:2.7.1 \
  -Dtransitive=false
~~~

Lệnh này minh họa **GET từ Nexus qua resolver**, không xóa cache làm việc thật của developer. Sau khi test, cleanup thư mục `.m2-test` theo môi trường CI. Một repository bị giới hạn quyền hoặc upstream không có dependency có thể khiến lệnh lỗi; cần đối chiếu với log Nexus và response.

### 7.3. Đối chiếu metadata với nội dung thực

Khi Maven báo version không tìm thấy, kiểm tra theo thứ tự:

1. `groupId`, `artifactId`, `version`, extension/classifier có chính xác không?
2. URL group và repository ID trong `settings.xml` có đúng không? `mirrorOf` có được áp dụng?
3. Metadata cấp A có liệt kê version được yêu cầu không? Nếu không, bản release có thực sự publish vào member đang đọc?
4. Với SNAPSHOT, metadata cấp V có giá trị `snapshotVersions` khớp POM/JAR được yêu cầu không?
5. Thử tải đúng URL POM/JAR tương ứng. Trả 200 cho metadata **không đồng nghĩa** mọi asset tồn tại.
6. Kiểm tra local `.m2` và `.lastUpdated`, cache Nexus proxy/group, negative cache, thời hạn metadata, trạng thái upstream.
7. Kiểm tra quyền và mã HTTP; chỉ sau khi xác định nguyên nhân mới invalidate cache hoặc chạy task maintenance.

### 7.4. Phân biệt mã lỗi

| Dấu hiệu | Khả năng đáng kiểm tra | Trách nhiệm chính |
|---|---|---|
| `401 Unauthorized` | Credential thiếu/hết hạn, mirror sai endpoint, login bị từ chối | CI/secret owner + Nexus |
| `403 Forbidden` | Tài khoản không có privilege read hoặc publish ở repo đích | Nexus RBAC + CI |
| `404` khi tải POM | Sai GAV/version, group không chứa member, upstream không có hoặc negative cache | Developer + Nexus |
| `404` chỉ với JAR | Artifact `packaging=pom`, thiếu binary hoặc classifier/extension sai | Developer/publisher + Nexus |
| Metadata A có version, V-level metadata 404 | SNAPSHOT chưa publish đầy đủ, đi qua repo không chứa snapshot, cache | Publisher + Nexus |
| V-level metadata có timestamp nhưng JAR không tải được | Upload không đầy đủ, cache không nhất quán, backend blob lỗi | Nexus/platform + publisher |
| Build mới vẫn dùng SNAPSHOT cũ | Maven local update policy, Nexus metadata cache hoặc known issue phiên bản | CI + Nexus |
| `checksum`/`integrity` sai | Nội dung thay đổi, tải bị lỗi, artifact bị publish ghi đè hoặc corruption | Publisher + Nexus + security |
| `mvn deploy` thành công, client khác chưa thấy bản | Dùng sai group, cache, member order, policy truy cập | CI publish + Nexus |

`404` từ Nexus có thể là kết quả của upstream `404`, group member thiếu hoặc chính sách truy cập. Không sửa POM và đổi version tùy tiện trước khi biết **đang hỏi repository nào bằng tài khoản nào**.

## 8. Khắc phục metadata lỗi thời hoặc không nhất quán

### 8.1. Đừng xóa blob hoặc tự upload XML theo phản xạ

Việc cập nhật metadata liên quan cả client, Nexus repository manager và cache của proxy/group. Tự sửa file `maven-metadata.xml` trong blob store hay database có thể phá quan hệ asset và làm kết quả hiện tại không phản ánh những lần upload sau. Ngay cả upload một XML bằng HTTP không thông qua client/flow tương thích cũng có thể ghi đè thông tin version hợp lệ.

Thứ tự can thiệp **từ ít rủi ro đến nhiều rủi ro**:

1. Đọc metadata và asset qua URL thực; so sánh với repo member và upstream.
2. Xác nhận **version Nexus** và các known issues, nhất là lỗi Maven group/proxy metadata.
3. Với Maven client, xem `updatePolicy`, `.m2`, file `.lastUpdated`, dùng cache test sạch hoặc `-U` để kiểm tra.
4. Với Nexus proxy/group, kiểm tra `metadataMaxAge`, negative cache và thao tác **Invalidate Cache** phù hợp, theo tài liệu của bản đang chạy.
5. Nếu **Maven hosted** thật sự hỏng `maven-metadata.xml`, xem task **Repair - Rebuild Maven repository metadata (maven-metadata.xml)** và chạy **thủ công** theo runbook, sau backup/đánh giá tác động.
6. Nếu không khôi phục được asset/metadata, điều tra publish logs, repository state, database/blob consistency và trao đổi với Sonatype Support theo mức độ nghiêm trọng.

Sonatype ghi rõ task **Repair - Rebuild Maven repository metadata** là thao tác dành cho **maven-hosted bị hỏng**, không phải task bảo trì định kỳ cho mọi Maven repository. Task xây lại metadata và kiểm tra checksum `.md5`/`.sha1` theo phạm vi lọc; vì vậy không tùy tiện chạy toàn instance để chữa một lỗi của **group/proxy cache**. <https://help.sonatype.com/en/tasks.html>

### 8.2. Chẩn đoán ví dụ: snapshot đã publish nhưng chưa thấy

**Bối cảnh:** Pipeline A deploy `billing-sdk:2.8.0-SNAPSHOT` vào hosted. Pipeline B dùng `maven-public` nhưng vẫn nhận bản timestamp hôm qua.

~~~mermaid
flowchart TD
    A["CI A deploy SNAPSHOT"] --> Hosted["Nexus maven-snapshots hosted"]
    Hosted --> Group["Nexus maven-public group"]
    Group --> Cache["Maven B local .m2"]
    Cache --> Build["CI B resolve dependency"]
    Check{"B đang thấy metadata ở đâu?"} -->|Local stale| Refresh["Thử -U / cache test riêng"]
    Check -->|Group stale| Nexus["Xem group cache, proxy, version Nexus"]
    Check -->|Hosted chưa đủ| Publish["Xem mvn deploy log và asset XML"]
    Refresh --> Recheck["Kiểm tra URL snapshot và timestamp"]
    Nexus --> Recheck
    Publish --> Recheck
~~~

Từng bước:

1. Đọc metadata cấp V **trực tiếp** tại `maven-snapshots` và ghi lại `snapshotVersions` mới nhất theo extension.
2. Đọc **cùng path** qua `maven-public`. Nếu hosted mới mà group cũ, điều tra group member/cache/known issue.
3. Nếu group đã mới nhưng CI B vẫn cũ, thử `-U` hoặc local repository test độc lập; đối chiếu effective settings và các mirror.
4. Nếu metadata nêu JAR timestamp mới nhưng GET JAR thất bại, xem publish incomplete, asset/log và integrity của storage. **Không tự chép một binary vào blob store**.
5. Khi xử lý xong, bổ sung smoke test để bắt cả metadata và POM/JAR, tránh chỉ kiểm tra HTTP 200 của Nexus status.

### 8.3. Tránh rủi ro từ version động

- Pin version của dependency và Maven plugin trong `pom.xml`; tránh dùng giá trị động thiếu kiểm soát cho build phát hành.
- Release artifact nên bất biến. Cần sửa một release đã phát hành thì tạo version mới và cập nhật consumer.
- Với SNAPSHOT, đặt retention phù hợp để không xóa các bản pipeline còn cần khi CI/CD chạy không đồng bộ.
- Khi nhiều repo member có cùng GAV, đừng dựa vào `latest` để suy nguồn đáng tin: kiểm tra thứ tự group, provenance, signature/checksum và chính sách upstream.
- CI cần log tọa độ cụ thể đã resolve, timestamped SNAPSHOT/digest khi có yêu cầu truy vết.

## 9. Bài tập thực hành

### Bài 1 — Từ tọa độ ra URL

Với:

~~~text
repo-base  = https://nexus.example.org/repository/maven-public/
groupId    = org.acme.shared
artifactId = auth-client
version    = 4.1.3
classifier = sources
extension  = jar
~~~

Hãy viết URL của **POM**, **JAR chính**, **JAR sources** và **metadata cấp A**.

**Đáp án:**

~~~text
POM:
https://nexus.example.org/repository/maven-public/org/acme/shared/auth-client/4.1.3/auth-client-4.1.3.pom

JAR:
https://nexus.example.org/repository/maven-public/org/acme/shared/auth-client/4.1.3/auth-client-4.1.3.jar

Sources:
https://nexus.example.org/repository/maven-public/org/acme/shared/auth-client/4.1.3/auth-client-4.1.3-sources.jar

A-level metadata:
https://nexus.example.org/repository/maven-public/org/acme/shared/auth-client/maven-metadata.xml
~~~

### Bài 2 — Hiểu version SNAPSHOT trong metadata

Cho một phiên bản cơ sở `auth-client:4.2.0-SNAPSHOT` và metadata cấp V có:

~~~xml
<snapshotVersions>
  <snapshotVersion>
    <extension>jar</extension>
    <value>4.2.0-20261130.090012-8</value>
    <updated>20261130090012</updated>
  </snapshotVersion>
</snapshotVersions>
~~~

Hãy xác định **thư mục** và **tên JAR được chọn**, giải thích vì sao Maven có thể không tải file tên `auth-client-4.2.0-SNAPSHOT.jar`.

**Đáp án định hướng:** Thư mục `org/acme/shared/auth-client/4.2.0-SNAPSHOT/`, tên JAR timestamped `auth-client-4.2.0-20261130.090012-8.jar`. `4.2.0-SNAPSHOT` là baseVersion trong dependency; metadata cấp V ánh xạ tới tên phiên bản cụ thể.

### Bài 3 — Metadata khác nhau giữa hosted và group

CI publish SNAPSHOT mới; qua `maven-snapshots` thấy timestamp `-9`, qua `maven-public` chỉ thấy `-8`, còn Maven client vẫn dùng `-8`. Hãy mô tả:

1. Các URL cần đọc để so sánh.
2. Tại sao không nên xóa `.jar` hoặc `maven-metadata.xml` trong blob store.
3. Cách phân biệt lỗi ở client local cache, group cache và hosted metadata.
4. Sự cố đã được Sonatype xác nhận ở những bản Nexus nào và bản nào sửa lỗi?
5. Kiểm thử nào bảo đảm fix có hiệu quả?

**Đáp án định hướng:** So cấp V ở hosted/group, dùng local cache test và `-U`, xem group members/cache/known issue. Bản 3.90.x–3.92.x có thể giữ merged metadata lỗi thời khi group chứa proxy trực tiếp; lỗi được sửa ở 3.93.0. Sau khắc phục, verify metadata phiên bản mới và tải lại đúng POM/JAR của snapshot bằng CI credential.

### Bài 4 — Tìm sai sót trong chính sách publish

Một dự án Maven có version `4.3.0-SNAPSHOT` nhưng `distributionManagement.repository` trỏ `maven-releases`, không khai báo `snapshotRepository`. Job phát hành có token admin dùng chung; sau khi chạy `mvn deploy`, người vận hành muốn copy các file JAR vào blob store để sửa lỗi.

Hãy đề xuất thay đổi: thêm `snapshotRepository`, tạo service account với quyền ghi snapshot, tách release token, giữ đúng version policy, không sửa blob, và xác minh metadata cấp V sau khi publish.

## 10. Checklist vận hành Maven repository

- [ ] Tên và URL của Maven hosted, proxy, group rõ ràng; group member/order được phê duyệt.
- [ ] Release và SNAPSHOT được phân tách bằng version policy và quyền publish tương ứng.
- [ ] Layout policy phù hợp client, ưu tiên **Strict** khi sử dụng Maven chuẩn.
- [ ] CI đọc qua group, publish vào hosted, `server.id` trong settings khớp `distributionManagement`.
- [ ] Đường dẫn `groupId/artifactId/version/file` được tính theo Maven layout; đã thử POM, JAR và classifier cần thiết.
- [ ] Cả ba cấp metadata G/A/V được phân biệt rõ; đặc biệt có thể xác định tên file timestamped SNAPSHOT từ cấp V.
- [ ] Metadata cache của Maven client và Nexus proxy/group có giám sát và thao tác invalidate theo runbook.
- [ ] Không dùng `latest`/`release` làm ràng buộc duy nhất để deploy production; pin version thực.
- [ ] Có phương án xử lý publish trùng phiên bản, SNAPSHOT cũ, lỗi thiếu POM/JAR và xung đột GAV giữa các member.
- [ ] Không chỉnh trực tiếp blob/DB; repair metadata hosted chỉ thực hiện khi đã xác định hỏng và có backup.
- [ ] Chạy smoke test Maven bằng service account CI thật; kiểm tra cả metadata và binary qua endpoint thật.
- [ ] Cleanup SNAPSHOT không xóa bản đang cần cho test hoặc rollback; bản release được giữ theo chính sách.

## Tài liệu tham khảo

- [Apache Maven — Repository Layout](https://maven.apache.org/repositories/layout.html): quy tắc ánh xạ tọa độ thành đường dẫn.
- [Apache Maven — Maven Metadata](https://maven.apache.org/repositories/metadata.html): ba cấp G/A/V và ý nghĩa metadata.
- [Apache Maven — Maven Repository Metadata Model](https://maven.apache.org/ref/3-LATEST/maven-repository-metadata/repository-metadata.html): schema, trường `versioning`, `snapshotVersions`, thời gian UTC.
- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): hosted/proxy/group, release/snapshot/mixed, strict/permissive, cách cấu hình Maven.
- [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): các trường cấu hình Maven theo repository.
- [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): tác vụ **Repair - Rebuild Maven repository metadata**.
- [Sonatype — Nexus Repository 3.92.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-92-0-release-notes.html): sự cố Maven group merged metadata được sửa ở 3.93.0.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): mirrors, pluginGroups, servers và IDs.
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): Maven lifecycle, `verify` và `deploy`.
