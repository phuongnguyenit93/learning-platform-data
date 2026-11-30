# Xử lý snapshot hoặc metadata thay đổi ở kho nguồn trong Sonatype Nexus Repository

## 1. Mục tiêu và tình huống điển hình

Sonatype Nexus Repository quản lý và phân phối artifact cho Maven, npm, Docker registry và các pipeline CI/CD thông qua **hosted**, **proxy** và **group repository**. Với proxy repository, một vấn đề thường gặp là **kho nguồn (upstream) đã thay đổi nhưng client vẫn nhìn thấy trạng thái cũ**. Điều này đặc biệt dễ nhận thấy khi upstream cập nhật Maven `-SNAPSHOT`, metadata danh sách phiên bản hoặc một package/tag có tính động.

Giả sử nhà cung cấp có kho Maven snapshot và publish bản build mới:

```text
com.vendor:payment-client:3.2.0-SNAPSHOT
Upstream đã có bản timestamped mới và maven-metadata.xml mới.
```

Tuy nhiên, một job CI tải qua Nexus `vendor-snapshots-proxy` vẫn nhận bản cũ hoặc thông báo không tìm thấy. Người vận hành có thể nghĩ “Nexus không đồng bộ”, nhưng nguyên nhân có thể nằm ở nhiều nơi:

- Maven client đã lưu metadata/asset trong `~/.m2/repository` và chưa tới lúc kiểm tra lại.
- Nexus proxy đang phục vụ metadata đã cache theo **Maximum metadata age**.
- Một lần request trước đó bị 404 và Nexus còn giữ **negative cache**.
- Upstream chưa thực sự cập nhật đầy đủ metadata và asset hoặc đang gặp sự cố phân phối/CDN.
- URL, version policy, quyền, group membership, proxy authentication hoặc đường mạng khác dự kiến.
- Artifact mới có nhưng Maven dùng nhầm repository ID, mirror hoặc profile.

Mục tiêu bài học:

1. Mô tả luồng Maven snapshot và metadata đi từ upstream qua Nexus proxy tới client.
2. Phân biệt cache nội dung, metadata và kết quả “không tìm thấy”.
3. Tạo playbook chẩn đoán **đúng tầng**, so sánh bằng chứng mà không xóa dữ liệu tùy tiện.
4. Biết lúc nào dùng `mvn -U`, refresh/invalidate cache Nexus và khi nào **không** nên làm vậy.
5. Thiết kế cache policy, kiểm thử CI/CD và quan sát vận hành cho snapshot thay đổi thường xuyên.
6. Phân biệt bản chất Maven snapshot với npm dist-tag và Docker/OCI tag, không áp dụng một quy tắc cho mọi format.

> **Giới hạn áp dụng:** Ví dụ dùng Maven 2 proxy của Nexus Repository 3. Tên menu, tham số cache, giá trị đặc biệt, REST API và tính năng khả dụng tùy phiên bản/edition. Khi vận hành thực, phải xem tài liệu đúng bản đang chạy. Các URL `nexus.example.org` và `snapshots.vendor.example` chỉ là địa chỉ giả định.

## 2. Sơ đồ: ba tầng lưu trữ và kiểm tra cập nhật

Client Maven hiếm khi truy cập trực tiếp upstream khi tổ chức dùng Nexus group/proxy. Một request có thể đi qua:

```mermaid
flowchart LR
    CI["CI / Developer Maven"] --> LC[("Maven local repository\n~/.m2/repository")]
    CI --> GR["Nexus maven-public / dev-group"]
    GR --> PX["Nexus vendor-snapshots-proxy"]
    PX --> NMC[("Nexus metadata / cache state")]
    PX --> NBL[("Nexus blob store")]
    PX --> UP["Upstream Maven snapshot repository"]
    UP --> UMD["maven-metadata.xml / timestamped files"]
```

Các tầng cần phân biệt:

| Tầng | Quản lý bởi | Nội dung liên quan | Cách quan sát |
| --- | --- | --- | --- |
| **Maven local repository** | Maven trên developer/CI runner | POM/JAR/plugin đã tải, metadata, thông tin tải lỗi | Lệnh Maven, log, đường `maven.repo.local`, `.lastUpdated` |
| **Nexus proxy cache** | Nexus Repository | Metadata và asset đã fetch, negative cache, trạng thái revalidation | Repository settings, UI/API, logs, metrics và blob store qua giao diện hỗ trợ |
| **Upstream repository** | Maven Central, vendor hoặc hệ thống bên ngoài | Metadata/asset gốc, khả năng publish và chính sách version | Endpoint upstream, log nhà cung cấp, HTTP response, timestamp, checksum |
| **Nexus group** | Nexus Repository | Danh sách hosted/proxy members, thứ tự và quyền | Group membership và URL client thực gọi |

**Group repository không phải một bản sao đầy đủ của upstream**. Nếu group chứa proxy và hosted, artifact cùng tọa độ có thể xuất hiện ở nhiều member; cần phân biệt **member nào được chọn** trước khi kết luận rằng cache proxy sai.

Cũng cần nhớ rằng Nexus dùng metadata database và blob store để quản lý dữ liệu. **Không chỉnh trực tiếp bảng database, file metadata nội bộ hoặc blob file** để làm mới cache.

### 2.1. Có cache không đồng nghĩa offline hoàn toàn

Khi upstream tạm ngừng, Nexus có thể phục vụ một số asset đã cache nếu phiên bản, chính sách và trạng thái hệ thống cho phép. Điều đó **không bảo đảm** mọi dependency hoặc snapshot mới sẽ sẵn có. Một build đã có đủ file trong Maven local cache còn có thể thành công mà không hề gọi Nexus.

### 2.2. Thế nào là “mới”?

Có ít nhất ba khái niệm:

- **Version logic:** `3.2.0-SNAPSHOT`, còn giữ nguyên dù publish nhiều build.
- **Bản timestamped cụ thể:** ví dụ `payment-client-3.2.0-20261130.081500-8.jar`, đại diện một lần publish.
- **Nội dung byte và checksum:** dùng để chứng minh đã tải đúng asset của lần build mong muốn.

“Lấy được `3.2.0-SNAPSHOT`” không đủ để khẳng định đó là **build vừa publish**. Phải đối chiếu metadata, tên timestamped artifact hoặc checksum/build ID.

## 3. Maven snapshot cập nhật những gì tại upstream?

### 3.1. Release và snapshot có ngữ nghĩa khác nhau

Với Maven release:

```text
com.vendor:payment-client:3.1.0
payment-client-3.1.0.jar
```

Một chính sách release tốt giữ cùng version gắn với một nội dung cố định. Nếu upstream ghi đè byte của release đã có, đây là **vấn đề bất biến và nguồn cung ứng**, không nên coi như cập nhật cache bình thường.

Với Maven snapshot:

```text
com.vendor:payment-client:3.2.0-SNAPSHOT
```

Upstream thường lưu các bản timestamped, ví dụ:

```text
.../com/vendor/payment-client/3.2.0-SNAPSHOT/
    payment-client-3.2.0-20261130.081500-8.pom
    payment-client-3.2.0-20261130.081500-8.jar
    payment-client-3.2.0-20261130.093500-9.pom
    payment-client-3.2.0-20261130.093500-9.jar
    maven-metadata.xml
```

Tên/timestamp/build number trên chỉ minh họa. Maven metadata có thể ánh xạ version logic sang tên snapshot cụ thể. Theo format, classifier và extension, metadata có thể chứa nhiều mục snapshotVersion.

### 3.2. Ví dụ metadata version-level

Minh họa giản lược, **không phải phản hồi lấy từ server thực**:

```xml
<metadata>
  <groupId>com.vendor</groupId>
  <artifactId>payment-client</artifactId>
  <version>3.2.0-SNAPSHOT</version>
  <versioning>
    <snapshot>
      <timestamp>20261130.093500</timestamp>
      <buildNumber>9</buildNumber>
    </snapshot>
    <lastUpdated>20261130093500</lastUpdated>
    <snapshotVersions>
      <snapshotVersion>
        <extension>jar</extension>
        <value>3.2.0-20261130.093500-9</value>
        <updated>20261130093500</updated>
      </snapshotVersion>
      <snapshotVersion>
        <extension>pom</extension>
        <value>3.2.0-20261130.093500-9</value>
        <updated>20261130093500</updated>
      </snapshotVersion>
    </snapshotVersions>
  </versioning>
</metadata>
```

Nếu Nexus proxy vẫn có metadata cho build 8, Maven qua Nexus có thể chưa tìm ra build 9 mặc dù byte build 9 đã tồn tại trên upstream. Ngược lại, nếu metadata upstream đã trỏ build 9 nhưng file tương ứng chưa được publish/đồng bộ đầy đủ, Maven có thể nhận 404 cho timestamped file mới.

Trong Maven repository, metadata có thể nằm ở **cấp artifact** (danh sách versions, latest/release tùy trường hợp) và **cấp snapshot version** (timestamp/buildNumber và snapshotVersions). Vì vậy cần kiểm tra **đúng đường dẫn metadata** đang được client yêu cầu.

### 3.3. Thứ tự publish không hoàn toàn nguyên tử với mọi người đọc

Một quá trình publish snapshot có thể tạo nhiều asset và cập nhật metadata. Trong khoảng thời gian ngắn, client đi qua cache, CDN, proxy hoặc group có thể thấy những trạng thái khác nhau. Đặc biệt nếu upstream tự xây cơ chế publish thay vì dùng Maven deploy đúng chuẩn, việc publish metadata trước khi file tồn tại có thể tạo lỗi 404 tạm thời.

Vì vậy khi thấy lỗi giữa hai lần publish:

1. Xác nhận job publish upstream **hoàn tất thành công**, không chỉ “đã upload một file”.
2. Kiểm tra metadata và tất cả asset POM/JAR/classifier liên quan có tồn tại.
3. Ghi timestamp, checksum và thời điểm request để phân biệt race condition ngắn với cache stale kéo dài.

## 4. Hiểu các cache policy liên quan trong Nexus proxy

Khi tạo **maven2 (proxy)**, Nexus có các thiết lập cache tùy phiên bản. Không phải thông số nào cũng tác động cùng một đối tượng.

| Cơ chế | Câu hỏi mà nó trả lời | Khi đặt không phù hợp |
| --- | --- | --- |
| **Maximum metadata age** | Khi nào metadata cached cần được kiểm tra lại với upstream? | Snapshot/phiên bản mới xuất hiện chậm |
| **Maximum component age** | Khi nào nội dung/thành phần cached cần xem xét revalidation theo quy tắc sản phẩm? | Tăng request không cần thiết hoặc giữ component cũ ngoài ý muốn |
| **Negative cache** | Có nên nhớ một kết quả “không tìm thấy” để giảm request lặp lại? | Package vừa publish nhưng Nexus còn phản hồi “not found” |
| **HTTP request timeout/retry** | Nexus chờ upstream trong bao lâu, xử lý kết nối lỗi ra sao? | Build chậm, 502/503/504 hoặc nhiều retry khi upstream lỗi |
| **Cleanup policy** | Khi nào nội dung cache ít dùng có thể bị xóa để tiết kiệm storage? | Asset cần rollback/debug không còn local proxy cache |

**Không đồng nhất “metadata age” với “component age”.** Nếu symptom là Maven vẫn thấy timestamp snapshot cũ thì ưu tiên kiểm tra metadata và local Maven update policy. Nếu metadata mới đã chứa tên asset nhưng download tệp đó không thành công, cần kiểm tra nội dung, negative cache hoặc upstream.

Không có một giá trị TTL chuẩn duy nhất cho mọi tổ chức. Giá trị phù hợp phụ thuộc nhu cầu nhận snapshot mới, lượng CI requests, giới hạn upstream, tốc độ publish, cách dùng group và khả năng mạng. Đặc biệt, ý nghĩa của giá trị `0` hoặc các giá trị đặc biệt phải đối chiếu đúng Nexus version; không tự suy rằng `0` luôn là “tắt cache” hoặc “refresh ở mọi request”.

### 4.1. Positive cache

Khi Nexus lấy một POM/JAR hoặc metadata thành công, hệ thống có thể lưu nội dung và trạng thái liên quan. Một request sau có thể được phục vụ từ cache nếu còn hợp lệ. Việc revalidation có thể chịu ảnh hưởng từ Nexus policy và HTTP response/upstream behavior; không nên giả định mọi GET tới Nexus đều dẫn tới một GET tới upstream.

Trong trường hợp upstream hỗ trợ HTTP caching headers/conditional requests, kết quả có thể là nội dung mới hoặc xác nhận chưa đổi. Điều đó giải thích vì sao chỉ đếm số request chưa chắc đủ xác định đã tải lại byte.

### 4.2. Negative cache

Luồng thường gặp:

1. Client yêu cầu `com.vendor:payment-client:3.2.0-SNAPSHOT` hoặc một timestamped asset trước khi upstream publish.
2. Upstream trả `404`.
3. Nexus có thể lưu trạng thái không tồn tại trong **negative cache**.
4. Upstream publish thành công.
5. Client thử lại khi trạng thái âm chưa hết hạn và vẫn bị báo không tìm thấy.

Cần phân biệt negative cache **Nexus** với cache thất bại của **Maven client** (ví dụ tệp `.lastUpdated`). Invalidate cache Nexus có thể không buộc Maven bỏ trạng thái thất bại cục bộ; ngược lại `mvn -U` có thể chưa vượt qua negative cache phía Nexus.

### 4.3. Cleanup không phải invalidate

- **Invalidate cache/refresh**: thao tác nhằm làm hệ thống xem xét lại thông tin từ upstream khi cần, theo khả năng Nexus.
- **Cleanup/delete nội dung cache**: loại bỏ dữ liệu đã lưu theo policy; có thể ảnh hưởng nhiều build và khiến Nexus tải lại asset.
- **Compact blob store**: tác vụ bảo trì dung lượng vật lý theo cách backend/Nexus hỗ trợ.

Chúng không đồng nghĩa. **Không chạy cleanup hoặc xóa blob để giải quyết một metadata snapshot cũ** nếu invalidate/revalidation đúng tầng đã đủ.

## 5. Cấu hình một Maven snapshot proxy có chủ đích

### 5.1. Chọn đúng loại repository và upstream

Giả sử upstream của vendor cung cấp Maven snapshots riêng:

```text
Upstream:    https://snapshots.vendor.example/repository/maven-snapshots/
Nexus name:  vendor-snapshots-proxy
Format:      maven2 (proxy)
Policy:      Snapshot (hoặc chính sách được upstream/bản Nexus hỗ trợ)
Layout:      Strict nếu upstream dùng chuẩn Maven 2
```

Đây là ví dụ giả định; phải lấy **Maven repository URL thực** từ vendor. Maven Central tại `https://repo.maven.apache.org/maven2/` chủ yếu dành cho release, không phải nguồn cho snapshot nội bộ của doanh nghiệp. Khi upstream cần cả release và snapshot, cân nhắc tách repository và cấu hình version policy phù hợp thay vì vô điều kiện dùng Mixed.

### 5.2. Các bước cấu hình qua UI

Trên bản Nexus có giao diện quản trị quen thuộc:

1. Đăng nhập bằng quản trị viên được ủy quyền, tới **Administration → Repository → Repositories**.
2. Chọn **Create repository → maven2 (proxy)**.
3. Nhập name `vendor-snapshots-proxy` và **Remote storage** đúng endpoint.
4. Chọn version/layout policy tương thích upstream; bảo đảm repository ở trạng thái **Online**.
5. Chọn blob store bền vững, có dung lượng và quyền ghi.
6. Kiểm tra **Maximum metadata age**, **Maximum component age** và negative cache theo nhu cầu cập nhật snapshot.
7. Nếu upstream cần auth, cấu hình credential **Nexus → upstream** bằng cơ chế được sản phẩm hỗ trợ.
8. Kiểm tra DNS, outbound HTTPS, CA/trust store và forward proxy (nếu có).
9. Lưu và xác minh một snapshot đã tồn tại trước khi thêm vào group dùng chung.

Để giảm độ trễ nhận snapshot mới, có thể đánh giá **metadata TTL ngắn hơn** trên repository snapshot so với proxy release, nhưng phải đo ảnh hưởng tới upstream load và tham khảo semantics đúng phiên bản. Không điều chỉnh đại trà production ngay khi chỉ một artifact lỗi.

### 5.3. Group dùng chung cần phù hợp phiên bản

Một group phát triển có thể gồm:

```text
maven-development (group)
  - maven-releases        (hosted)
  - maven-snapshots       (hosted)
  - vendor-snapshots-proxy (proxy)
  - maven-central-proxy  (proxy)
```

Thứ tự member và khả năng có cùng tọa độ ở nhiều kho cần được kiểm soát. Nếu Maven client dùng `maven-development` nhưng người vận hành chỉ invalidate `vendor-snapshots-proxy`, kết quả vẫn có thể khác mong đợi nếu group đang phục vụ asset từ **member khác**.

Đối với môi trường production, tổ chức thường ưu tiên **group chỉ có nguồn release được phê duyệt**, không cho snapshot động đi vào luồng triển khai chính.

## 6. Phương pháp điều tra theo ba câu hỏi

Một điều tra hiệu quả bắt đầu bằng ba câu hỏi trước khi thay đổi cache policy.

### Câu hỏi A: Upstream thực sự đã thay đổi chưa?

- Bản publish đã thành công và hoàn tất chưa?
- Đúng namespace, artifactId, version `-SNAPSHOT` và repository URL không?
- Metadata upstream ở **đúng path** đã trỏ tới build timestamped mới chưa?
- POM/JAR tương ứng đã có chưa, có thể tải được bằng tài khoản được phép không?
- Có CDN, mirror upstream hoặc load balancer khiến nhiều node trả trạng thái khác nhau không?

Nếu upstream **chưa hoàn tất publish**, invalidate Nexus sẽ không tạo ra nội dung mới.

### Câu hỏi B: Nexus đang phục vụ metadata nào?

- Client thực gọi direct proxy hay một group?
- Group đang dùng member nào? Có tọa độ trùng giữa hosted và proxy không?
- Proxy có Online, có thể kết nối/đăng nhập upstream và xác minh TLS không?
- Metadata TTL/negative cache đang đặt ra sao?
- Có request mới đến upstream theo log/metrics được phiên bản hỗ trợ không?
- Byte metadata/asset do Nexus trả về có cùng checksum với upstream khi kiểm tra trong cùng điều kiện quyền không?

### Câu hỏi C: Maven client đang dùng cache và settings nào?

- Maven đang chạy với `-s`/`-gs` nào, `mirrorOf` và `server id` nào?
- `help:effective-settings` và `help:active-profiles` có phù hợp không?
- Local Maven repository của runner đã giữ bản snapshot nào?
- Có `-o` (offline), update policy như `daily`/`interval:X`, hoặc cached failure?
- Đã thử `-U` hoặc một local repo **cô lập** chưa?

### Bản đồ quyết định

```mermaid
flowchart TD
    A["Client nhận snapshot/metadata cũ"] --> B{"Upstream có metadata và asset mới?"}
    B -- Không --> C["Kiểm tra publish, path, asset, CDN/upstream"]
    B -- Có --> D{"Nexus trực tiếp trả metadata mới?"}
    D -- Có --> E["Kiểm tra Maven local cache, -U, profile, mirror, group"]
    D -- Không --> F{"Request đi đúng Nexus proxy/member?"}
    F -- Không --> G["Kiểm tra group membership, endpoint, role"]
    F -- Có --> H["Kiểm tra metadata age, negative cache, TLS/auth/upstream logs"]
    H --> I["Invalidate đúng cache khi cần, rồi kiểm chứng"]
    E --> J["Đối chiếu timestamp/build ID và checksum"]
    I --> J
```

## 7. Xác minh bằng HTTP mà không sửa dữ liệu

### 7.1. Ghi nhận một mẫu metadata tại Nexus

Giả sử URL **đúng version-level metadata**:

```text
https://nexus.example.org/repository/vendor-snapshots-proxy/com/vendor/payment-client/3.2.0-SNAPSHOT/maven-metadata.xml
```

Trên máy chẩn đoán có quyền đọc, tải về một bản sao trong thư mục thử:

```bash
curl --fail --show-error --location \
  --output nexus-snapshot-metadata.xml \
  --write-out 'HTTP %{http_code}\n' \
  'https://nexus.example.org/repository/vendor-snapshots-proxy/com/vendor/payment-client/3.2.0-SNAPSHOT/maven-metadata.xml'
```

Kiểm tra `snapshotVersions`, `lastUpdated`, timestamp và buildNumber. Nếu cần đối chiếu checksum của file metadata đã tải:

```bash
sha256sum nexus-snapshot-metadata.xml
```

`sha256sum` là ví dụ trên Linux/GNU; trên môi trường khác có thể dùng công cụ hash tương ứng. Không lấy độ mới chỉ từ `Last-Modified` của proxy mà bỏ qua nội dung XML thực tế.

Nếu Nexus yêu cầu Basic Auth, có thể dùng `curl --user USERNAME` để nhập mật khẩu tương tác theo client; **không chèn password trong URL, command line hoặc log**. Không vô hiệu hóa TLS verification chỉ để lệnh chạy thành công.

### 7.2. So sánh trực tiếp với upstream khi được phép

Nếu người vận hành có quyền và được phép truy cập upstream từ môi trường kiểm tra, tải **cùng path**:

```bash
curl --fail --show-error --location \
  --output upstream-snapshot-metadata.xml \
  --write-out 'HTTP %{http_code}\n' \
  'https://snapshots.vendor.example/repository/maven-snapshots/com/vendor/payment-client/3.2.0-SNAPSHOT/maven-metadata.xml'

sha256sum upstream-snapshot-metadata.xml
```

Đây là ví dụ endpoint giả định: thay URL bằng repository vendor **thực**. Upstream có thể yêu cầu credential khác với Nexus; quyền truy cập, VPN, CA, egress và chính sách bảo mật phải phù hợp. Không copy upstream secret từ Nexus ra laptop chỉ để kiểm thử.

Nếu hai metadata khác nhau, kiểm tra tiếp: request có đi đúng path/host không; có cache trung gian/CDN khác không; Nexus đã đến hạn revalidation chưa; có lỗi TLS/401/403 từ upstream không. **Chênh lệch hash là bằng chứng khác byte, không tự xác nhận nguyên nhân là TTL**.

### 7.3. Đối chiếu artifact thật

Metadata mới có thể trỏ tới:

```text
payment-client-3.2.0-20261130.093500-9.jar
```

Thử tải đúng timestamped asset qua Nexus bằng tài khoản đọc và so sánh checksum/digest với bản upstream được phê duyệt. Nếu metadata đã mới nhưng asset 404, khả năng là upstream chưa hoàn tất, negative cache còn trạng thái cũ, path/classifier sai hoặc quyền/format không phù hợp.

Đừng chỉnh `maven-metadata.xml` bằng tay hoặc copy JAR vào blob store để “sửa” kết quả.

### 7.4. HTTP 200 chưa chứng minh cache đã refresh

Một phản hồi HTTP 200 từ Nexus có thể lấy từ cache hoặc upstream. Để xác định revalidation có xảy ra, kết hợp:

- Thời gian kiểm tra và version nội dung XML.
- Log request/response của Nexus, trạng thái upstream nếu sản phẩm hỗ trợ.
- Metrics cache hoặc quan sát outbound network phù hợp chính sách.
- Các HTTP headers có ích khi được server cung cấp, nhưng không coi một header đơn lẻ là nguồn chân lý về cache.

Không tự thêm query string ngẫu nhiên vào Maven repository URL để “cache bust” nếu chưa biết server/upstream có chấp nhận và cache key hoạt động thế nào.

## 8. Kiểm tra lớp Maven client và update policy

### 8.1. Maven settings và mirror thực sự dùng

Một settings mẫu hướng dependency qua group Nexus:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-development</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-development/</url>
    </mirror>
  </mirrors>
</settings>
```

Nếu group yêu cầu auth, `server id` cần khớp **mirror id** `nexus-development`. Khi tác vụ Maven thất bại với 401, phải xác minh thông tin xác thực và quyền, không kết luận metadata stale.

Một project có thể khai báo upstream khác trong POM nhưng bị `mirrorOf=*` chuyển sang Nexus group. Hãy kiểm tra:

```bash
mvn -B -ntp -s settings.xml help:effective-settings
mvn -B -ntp -s settings.xml help:active-profiles
```

Các lệnh Help Plugin cũng cần Maven resolve plugin nếu chưa được cache. Đầu ra effective settings/debug có thể chứa cấu hình nội bộ hoặc secrets do plugin hiển thị, cần bảo vệ/redact trước khi chia sẻ.

### 8.2. Maven updatePolicy

Một khai báo repository Maven cho phép snapshot có thể là:

```xml
<repository>
  <id>vendor-snapshots</id>
  <url>https://nexus.example.org/repository/vendor-snapshots-proxy/</url>
  <releases><enabled>false</enabled></releases>
  <snapshots>
    <enabled>true</enabled>
    <updatePolicy>interval:15</updatePolicy>
  </snapshots>
</repository>
```

Ở đây, `interval:15` là ví dụ Maven kiểm tra cập nhật theo phút; các giá trị thường gặp gồm `always`, `daily`, `interval:X` và `never`. Cấu hình này chỉ là ví dụ khi repository trực tiếp có hiệu lực. Nếu Maven được mirror sang group, phải kiểm tra **effective settings/POM và chính sách thực sự dùng**, tránh kết luận URL gốc trong POM là URL request.

**Maven updatePolicy khác Maximum metadata age của Nexus**: một cái kiểm soát lúc client kiểm tra remote; cái còn lại kiểm soát hành vi proxy với upstream. Hai TTL cùng tồn tại có thể tạo độ trễ tích lũy tùy thời điểm request.

### 8.3. Thử với -U và local repository riêng

```bash
mvn -B -ntp -U -s settings.xml \
  -Dmaven.repo.local=./.m2-proxy-snapshot-test \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:get \
  -Dartifact=com.vendor:payment-client:3.2.0-SNAPSHOT
```

Lệnh chỉ là ví dụ: artifact vendor phải tồn tại, plugin version được tổ chức cho phép và Nexus group có thể phục vụ plugin/parent/dependency bắc cầu. `-Dmaven.repo.local=...` giúp tránh cache đã có ở máy developer. `-U` yêu cầu Maven cập nhật theo cơ chế của Maven, nhưng **không trực tiếp invalidate cache của Nexus**.

Không xóa `~/.m2/repository` hoặc directory cache CI được chia sẻ để làm phép thử. Hãy sử dụng local repository cô lập và xóa thư mục thử sau khi bảo đảm không có job khác sử dụng.

### 8.4. Lỗi cache cục bộ sau một lần 404

Maven có thể ghi nhận một lần download thất bại vào metadata/trạng thái cục bộ, thường thấy tệp `.lastUpdated`. Vì thế khi upstream/Nexus đã có artifact, Maven vẫn có thể chưa thử lại ngay theo update policy. Sử dụng `-U` hoặc local repository cô lập để phân biệt; không tự sửa file `.lastUpdated` như một giải pháp chuẩn trong CI.

### 8.5. Offline mode

Nếu Maven chạy với `-o`, nó không truy cập remote repository. Điều này có thể làm job sử dụng snapshot cũ hoặc báo thiếu artifact dù Nexus và upstream hoàn toàn khỏe. Kiểm tra lệnh thực thi, `.mvn/maven.config` và cấu hình CI trước khi đụng đến cache Nexus.

## 9. Khi nào dùng Invalidate cache tại Nexus?

Đây là thao tác **có tác động đến trạng thái cache**, cần xác định phạm vi và được phép thực hiện.

### 9.1. Tiêu chí nên cân nhắc

Nên cân nhắc invalidate/refresh khi:

- Đã xác nhận **upstream có metadata/asset mới và đang truy cập được**.
- Đã xác nhận request client đi đúng proxy (không phải hosted/member khác).
- Nexus trả metadata cũ hoặc trạng thái không tìm thấy được nghi do cache.
- Đã kiểm tra TTL/negative cache và chính sách sản phẩm.
- Có quyền vận hành repository, hiểu ảnh hưởng tới các pipeline dùng chung.

Không invalidate nếu upstream chưa có artifact, request 401/403 do quyền, DNS/TLS lỗi, hoặc Maven offline chưa hề gọi Nexus.

### 9.2. Quy trình thao tác thận trọng

1. **Ghi bằng chứng trước thao tác:** repository URL, artifact path, mốc publish, nội dung metadata/hash, trạng thái HTTP, lỗi Maven/Nexus.
2. **Đánh giá phạm vi:** proxy này có bao nhiêu client/CI đang sử dụng, có gây bùng lưu lượng tới upstream không?
3. **Kiểm tra hành động trong UI** của phiên bản Nexus: chọn **repository proxy chính xác** và chức năng **Invalidate cache** hoặc thao tác làm mới được hỗ trợ; tên và phạm vi tác động có thể khác phiên bản.
4. **Không chọn cleanup/delete all cached content** nếu mục tiêu chỉ là làm mới metadata.
5. **Thử lại có kiểm soát:** kiểm tra XML qua Nexus direct proxy trước; sau đó thử bằng group và Maven local repository cô lập.
6. **Đối chiếu timestamp/checksum:** xác nhận đã tới bản timestamped mong muốn và download POM/JAR thành công.
7. **Theo dõi tác động:** request upstream, error rate, latency và số lượng pipeline bị ảnh hưởng.
8. **Ghi nhận nguyên nhân:** nếu lặp lại, điều chỉnh metadata TTL/negative cache policy theo dữ liệu và chính sách thay vì invalidate thủ công mỗi lần publish.

**Invalidate cache không bảo đảm xóa mọi byte artifact khỏi blob store**, cũng không tự xóa local Maven cache. Đừng quảng bá thao tác này như một nút “synchronize toàn bộ Maven Central/vendor repository”.

### 9.3. Nếu invalidate xong vẫn cũ?

Quay lại xác minh **đúng group/member**, negative cache, URL upstream, auth/TLS, CDN của nhà cung cấp và Maven settings. Có thể Nexus vẫn trả metadata cũ vì chính upstream của Nexus phản hồi cũ, hoặc client tiếp tục tải từ hosted/member khác. Khi cần, thu thập log và hỗ trợ vendor/Sonatype đúng kênh, không can thiệp database/blob trực tiếp.

## 10. Các tình huống lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Maven vẫn dùng snapshot build 8 dù upstream đã có build 9 | Maven local cache hoặc Nexus metadata cache | Đối chiếu version-level metadata, thử local repo riêng và `-U`, kiểm tra TTL tại proxy |
| Nexus trả 404 ngay sau upstream publish | Negative cache hoặc upstream chưa hoàn tất publish | Xác minh file/metadata gốc; kiểm tra negative TTL và refresh phù hợp |
| Metadata tại Nexus đã trỏ build 9, JAR 404 | Artifact chưa sẵn sàng ở upstream, negative cache cho asset, path/classifier sai | Kiểm tra timestamped URL ở upstream, lỗi HTTP và policy |
| Client tải qua group vẫn cũ nhưng direct proxy mới | Group đang chọn member khác, ID/path trùng hoặc cache client | Kiểm tra group membership, thứ tự, URL trong log Maven |
| Developer nhận bản mới, CI runner vẫn cũ | CI settings/profile, offline/updatePolicy hoặc local cache khác | So sánh Maven version/lệnh, effective settings, local repo |
| `-U` không có tác dụng | Nexus proxy cache vẫn stale hoặc client đang offline/sai URL | Kiểm tra Nexus cache và luồng request; không giả định `-U` xóa cache server |
| 401/403 ở Nexus | Credential hoặc quyền read không hợp lệ | Server ID/mirror ID, role Nexus, auth realm |
| Nexus nhận 401/403 từ upstream vendor | Credential Nexus → upstream hết hạn hoặc thiếu quyền | Cấu hình proxy HTTP auth, rotate secret theo quy trình |
| TLS/PKIX error | CA/trust store sai ở client hoặc phía Nexus tới upstream | Phân biệt hướng lỗi, sửa chain chứng chỉ; không bỏ qua TLS |
| 502/503/504 và timeout | Upstream/network/forward proxy/Nexus resource gặp vấn đề | Kiểm tra DNS, route, log, timeout, health, disk |
| Cached metadata nhìn thấy nhưng checksum khác | Có thể nhầm build, asset bị ghi đè, upstream thay byte cùng tên | Dừng promote; kiểm tra provenance, checksum và chính sách bất biến |
| Snapshot cũ biến mất sau cleanup | Retention/cleanup policy loại bỏ nội dung | Kiểm tra task/log, backup, điều chỉnh retention theo nhu cầu |
| Invalidate nhiều lần vẫn lỗi | Sai repo/group, upstream chưa có package hoặc lỗi ngoài cache | Đi lại playbook 3 tầng, không invalidate vô hạn |

### 10.1. Cẩn thận với release thay byte ở cùng URL

Maven release lý tưởng **bất biến**. Nếu upstream thay JAR `1.0.0` bằng byte mới ở cùng path, việc invalidate proxy để lấy byte mới có thể khiến các client/cache nhận những bản khác nhau dưới cùng tọa độ.

Đây là sự cố **tính toàn vẹn nguồn artifact**. Không coi là “cập nhật snapshot bình thường”; ghi nhận checksum, đóng băng promote nếu cần, liên hệ upstream và chọn một **version release mới** được phê duyệt. Chính sách bất biến tại hosted nội bộ và kiểm tra nguồn gốc là biện pháp phòng ngừa.

## 11. Mở rộng tư duy sang npm và Docker/OCI

Bài này tập trung Maven snapshot, nhưng trường hợp **metadata thay đổi ở upstream** cũng xuất hiện ở định dạng khác. Tuy nhiên ngữ nghĩa không giống nhau.

### npm: package version và dist-tag

Một npm package có thể có version cố định như `@example/client@2.4.0` và dist-tag như `latest` hoặc `next`. Dist-tag là **nhãn động** có thể trỏ sang version khác. Một proxy npm có thể bị ảnh hưởng bởi cách Nexus cache package metadata và upstream publish, trong khi npm client còn có cache riêng.

Khi `npm install @example/client@latest` vẫn chọn bản cũ:

- Xác minh dist-tag trên upstream thật.
- Kiểm tra metadata của npm proxy và cache policy được Nexus version hỗ trợ.
- Kiểm tra npm client cache, lockfile `package-lock.json` và registry URL.
- Không xóa toàn bộ npm proxy blob để cập nhật một dist-tag.

**npm dist-tag không tương đương Maven `-SNAPSHOT`**: cơ chế versioning và metadata khác nhau; không áp dụng giá trị Maven TTL/câu lệnh `mvn -U` cho npm.

### Docker/OCI: tag và manifest digest

Docker tag như `service:stable` có thể được cập nhật để trỏ tới manifest digest mới theo quy trình registry; digest `sha256:...` nhận diện nội dung manifest cụ thể. Khi `docker pull nexus.example.org/service:stable` vẫn ra nội dung cũ, cần phân biệt:

- Tag upstream đã thực sự trỏ digest mới chưa?
- Nexus Docker proxy cache/tag metadata của version đó vận hành ra sao?
- Docker client có dùng đúng registry/host, namespace và credentials không?
- Client/deployment có thực sự pull mới hay vẫn dùng image local theo pull policy?
- Các giá trị digest ở đúng registry/architecture có khớp không?

Không áp dụng trực tiếp `maven-metadata.xml` hoặc cache policy Maven cho Docker. Với triển khai cần tái lập, ưu tiên pin digest hoặc version immutable theo chính sách; tag động là công cụ chỉ thị kênh phát hành chứ không phải bằng chứng byte bất biến.

## 12. Thiết kế quy tắc cache và xuất bản để giảm lỗi

### 12.1. Tách kho release và snapshot

Với Maven, nên cân nhắc:

- Hosted release có **Version policy Release** và **Disable redeploy** để giữ artifact đã duyệt bất biến.
- Hosted snapshot có **Version policy Snapshot** và deployment policy đáp ứng luồng cập nhật metadata/timestamped assets, giới hạn publisher.
- Proxy tới upstream snapshot với metadata/negative cache policy phù hợp tần suất publish.
- Proxy release có thể chọn cache TTL khác vì release kỳ vọng ổn định.
- Group chỉ chứa snapshot khi consumer **thật sự được phép** dùng artifact động.

Không để production vô tình resolve một alias snapshot mới nhất khi yêu cầu một bản đã được kiểm thử và phê duyệt.

### 12.2. Phối hợp với CI/CD

Một luồng CI có thể:

1. Publish snapshot lên đúng hosted/upstream.
2. Chờ job publish hoàn tất và xác minh XML/asset ở **repository nguồn**.
3. Ghi build ID, commit SHA, timestamped version và checksum.
4. Consumer build qua Nexus xác minh nhận đúng bản đã được phép; sử dụng local Maven cache riêng hoặc chiến lược update phù hợp.
5. Chỉ promote release sau khi kiểm tra thành công, tạo version release mới có định danh bất biến.

Không thiết kế pipeline dựa trên giả định “publish xong thì mọi runner tức thì thấy snapshot mới”. Cần hợp đồng về độ trễ chấp nhận được, cache TTL và kiểm chứng artifact thực đã nhận.

### 12.3. Khi nào nên giảm TTL?

Nếu nhóm thường xuyên cần dùng snapshot mới trong vài phút, metadata TTL quá dài có thể không phù hợp. Tuy nhiên giảm TTL làm tăng request upstream, tác động băng thông và tải server. Để ra quyết định:

- Đo tần suất publish snapshot, lượng client, request metadata và p95/p99 thời gian nhìn thấy build mới.
- Thống nhất **mục tiêu độ trễ cập nhật** (freshness SLO) và giới hạn upstream.
- Thử cache policy trên proxy phù hợp, đo lỗi/cache hit-rate và latency.
- Chỉ thay production qua quản lý thay đổi, có phương án rollback thông số.
- Theo dõi negative cache: nếu package thường được request trước khi publish, negative TTL có thể là nguyên nhân riêng với metadata TTL.

Không đặt cùng một TTL cho Maven release, Maven snapshots, npm dist-tag và Docker tag vì chúng khác bản chất.

## 13. Metrics, audit và xử lý sự cố vận hành

Một bộ chỉ số/nhật ký hữu ích:

| Nhóm quan sát | Ví dụ |
| --- | --- |
| Freshness | Thời gian từ lúc upstream publish metadata mới đến lúc Nexus/client thấy build mới |
| Chất lượng truy xuất | HTTP 2xx/4xx/5xx ở Nexus và, nếu có, upstream |
| Cache | Metadata age, negative cache hits hoặc cache metrics nếu phiên bản cho phép |
| Hiệu năng | Request latency, timeout, retry, network egress tới upstream |
| Dung lượng | Kích thước cache, blob store utilization, lỗi ghi, cleanup task |
| Bảo mật | Thay đổi quyền, proxy remote URL, credential upstream và audit actions |
| Chất lượng CI | Build dùng đúng timestamped artifact, checksum, thời gian resolve package |

Có thể chuẩn hóa một **mẫu ghi nhận sự cố**:

```text
Incident: SNAPSHOT-METADATA-STALE
Client Maven version / command:
Nexus version / repository / group:
Upstream URL và timestamp publish:
Artifact coordinates:
Upstream metadata timestamp/build ID/hash:
Nexus metadata timestamp/build ID/hash:
Client resolved version/checksum:
HTTP status/credential scope (không lưu secret):
Cache policy, negative TTL, thời điểm kiểm tra:
Hành động đã thực hiện và ảnh hưởng:
Kết quả cuối, thời gian khôi phục, bước phòng ngừa:
```

Nếu cần sự hỗ trợ từ nhà cung cấp, giữ bằng chứng log đã ẩn secrets và thông tin môi trường phù hợp; không công khai access token, upstream credential hoặc dữ liệu artifact độc quyền.

## 14. Bài tập tình huống

**Tình huống A.** Upstream đã có Maven snapshot timestamped build 12. Nexus direct proxy vẫn trả `maven-metadata.xml` chỉ nhắc build 11. Maven local cache đã bị cô lập.

**Đáp án:** Khả năng nằm ở Nexus proxy cache hoặc hướng kết nối upstream. Kiểm tra metadata age, quyền, upstream URL, log và negative cache. Sau khi xác nhận nguồn đúng, có thể invalidate đúng proxy theo quy trình rồi xác minh XML.

**Tình huống B.** Direct proxy đã trả metadata build 12, nhưng Maven qua group vẫn tải build 11.

**Đáp án:** Kiểm tra group membership, thứ tự member và artifact cùng coordinates ở hosted/proxy khác, cùng Maven mirror/settings và local update policy. Không tiếp tục invalidate proxy nếu nó đã trả metadata mới.

**Tình huống C.** Maven client đã dùng `-U` nhưng vẫn 404 cho asset snapshot vừa publish.

**Đáp án:** `-U` tác động hành vi cập nhật phía Maven, không trực tiếp xóa Nexus negative cache. Kiểm tra asset thật ở upstream, negative cache của proxy, path/timestamp, quyền và trạng thái publish.

**Tình huống D.** Vendor publish metadata build 13 nhưng file JAR của build 13 vẫn 404 trên upstream.

**Đáp án:** Upstream chưa hoàn chỉnh hoặc publish/CDN không nhất quán. Không cố sửa Nexus metadata bằng tay; liên hệ vendor, chờ asset có thật và xử lý retry phù hợp.

**Tình huống E.** Để “fix nhanh”, một admin đề xuất xóa toàn bộ blob store của Maven proxy.

**Đáp án:** Không phù hợp. Xóa blob thủ công gây rủi ro lệch metadata/data, phá cache của nhiều pipeline và không chữa nguyên nhân. Ưu tiên điều tra đúng tầng và invalidate cache bằng chức năng hỗ trợ khi cần.

**Tình huống F.** CI report một Maven release `1.0.0` có checksum khác nhau trước và sau invalidate.

**Đáp án:** Đây là sự cố toàn vẹn release hoặc khác nguồn trả artifact, không phải cập nhật snapshot bình thường. Cần kiểm tra repository/member, nguồn phát hành và chính sách bất biến; dừng promote, lưu bằng chứng và phát hành version mới nếu cần sửa.

**Tình huống G.** npm dist-tag `latest` ở upstream đã đổi nhưng app vẫn lấy version cũ theo `package-lock.json`.

**Đáp án:** Lockfile có thể ghim version, không phải chỉ do Nexus. Kiểm tra registry URL, npm cache, dist-tag metadata và lockfile; không áp giải pháp Maven snapshot cho npm.

**Tình huống H.** Docker upstream đã thay tag `stable`, nhưng deployment Kubernetes vẫn dùng image cũ.

**Đáp án:** Kiểm tra manifest digest upstream/proxy, imagePullPolicy, hành vi rollout và cache node; pin digest khi cần tái lập. Không dùng `mvn -U` hoặc `maven-metadata.xml` để xử lý Docker.

## 15. Checklist nghiệm thu

- [ ] Xác định chính xác artifact coordinates/version/classifier, upstream URL và thời điểm publish.
- [ ] Upstream `maven-metadata.xml` và timestamped assets thật sự có bản mới, có thể tải được.
- [ ] Biết client đang đọc qua direct proxy hay group; xác minh member và quyền.
- [ ] Kiểm tra Maven local repository, settings, mirror, active profile, update policy và offline flag.
- [ ] Hiểu sự khác nhau giữa **Maximum metadata age**, **Maximum component age**, **negative cache** và cleanup.
- [ ] Có bằng chứng HTTP/log/checksum từ upstream, Nexus và client trước khi sửa cấu hình.
- [ ] Chỉ dùng chức năng invalidate/refresh được hỗ trợ trên đúng repository khi cần.
- [ ] Đã thử lại với local Maven repository cô lập và xác minh timestamp/checksum.
- [ ] Không xóa thủ công blob/database, không vô hiệu TLS, không lộ credential trong log.
- [ ] Cache policy được chọn dựa trên freshness SLO, tần suất publish và năng lực upstream.
- [ ] CI ghi build provenance; release giữ bất biến và snapshot có quy tắc cập nhật rõ ràng.
- [ ] Biết phân biệt Maven snapshot với npm dist-tag và Docker tag/digest.

## 16. Kết luận

Khi một **snapshot hoặc metadata ở upstream thay đổi**, Nexus proxy có thể chưa hiển thị ngay vì metadata TTL, negative cache, chính sách kiểm tra lại hoặc lỗi kết nối. Đồng thời, Maven client có cache và update policy **riêng**, nên xử lý chỉ ở server hoặc chỉ dùng `mvn -U` có thể chưa đủ.

Quy trình an toàn là **xác minh upstream đã publish đủ → xác định Nexus direct proxy/group phục vụ gì → loại trừ Maven local cache/profile/endpoint → invalidate đúng cache nếu thực sự cần → kiểm tra metadata, timestamped artifact và checksum**. Tư duy này bảo vệ hiệu năng proxy, độ tin cậy của CI/CD và tính toàn vẹn của artifact, đồng thời áp dụng được về mặt nguyên lý cho các metadata động của npm và Docker mà không nhầm lẫn ngữ nghĩa từng định dạng.

