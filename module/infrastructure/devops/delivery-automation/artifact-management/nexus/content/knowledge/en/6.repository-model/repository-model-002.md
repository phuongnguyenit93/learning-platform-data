# Proxy: truy cập và lưu đệm artifact từ kho nguồn

> **Chương:** Mô hình repository
> **Học phần:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`
> **Phạm vi:** Sonatype Nexus Repository dùng để quản lý và phân phối artifact trong quy trình build/phát hành. Bài tập trung vào loại **proxy repository**: kết nối kho nguồn (upstream), lưu đệm dependency/artifact, kiểm soát thời gian làm mới cache và tích hợp Maven, npm, Docker vào CI/CD.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **proxy**, **hosted** và **group repository**, đồng thời xác định proxy nằm ở đâu trong chuỗi cung ứng phần mềm.
2. Mô tả luồng **cache miss → tải upstream → lưu cache → cache hit** và vai trò của metadata, artifact bytes, blob store.
3. Cấu hình các tham số của proxy: URL nguồn, blob store, xác thực upstream, TLS, **Maximum Component Age**, **Maximum Metadata Age**, **Negative Cache TTL** và **auto-blocking**.
4. Thiết lập cách Maven, npm và Docker tải dependency hoặc image thông qua Nexus.
5. Xử lý tình huống dependency mới chưa xuất hiện, upstream mất kết nối, cache lỗi thời, lỗi 401/403/404/429/5xx và sự cố dung lượng.
6. Xác định giới hạn bảo mật và tính sẵn sàng của cache, kết hợp proxy với kiểm soát phiên bản, quyền, kiểm tra dependency và backup.

## 2. Proxy repository là gì?

**Proxy repository** là một repository trong Nexus đại diện cho một **kho từ xa**. Khi công cụ build yêu cầu một artifact, Nexus kiểm tra dữ liệu đã được cache. Nếu chưa có nội dung phù hợp hoặc cần kiểm tra lại theo chính sách cache, Nexus liên hệ kho nguồn, nhận dữ liệu và phục vụ cho client. Nội dung đã tải được lưu trong hệ thống lưu trữ của Nexus để các yêu cầu sau có thể dùng lại.

Ví dụ, một dự án Java phụ thuộc `org.apache.commons:commons-lang3:3.14.0`. Thay vì để mỗi Jenkins runner hoặc máy phát triển kết nối trực tiếp Maven Central, nhóm DevOps cấu hình một Maven proxy trong Nexus trỏ đến kho công cộng. Build dùng URL nội bộ của Nexus để tải artifact.

Khái niệm cần phân biệt:

| Thuật ngữ | Nghĩa trong bài | Ví dụ |
| --- | --- | --- |
| **Upstream / remote repository** | Kho gốc mà proxy truy vấn khi cần dữ liệu | Maven Central, npm registry, Docker Hub, kho artifact đối tác |
| **Nexus proxy repository** | Kho trung gian theo một format, có cấu hình URL remote và cache | `maven-central-proxy`, `npmjs-proxy`, `dockerhub-proxy` |
| **Client / downstream** | Công cụ gửi yêu cầu đến Nexus | Maven, Gradle, npm, Docker CLI, pipeline CI |
| **Artifact/component** | Gói hoặc sản phẩm mà client cần tải | JAR/POM, npm tarball, Docker image manifest/layer |
| **Metadata** | Thông tin mô tả gói, phiên bản, index, quan hệ hoặc manifest theo định dạng | `maven-metadata.xml`, npm package metadata, Docker manifest |
| **Blob store** | Backend lưu bytes của asset được Nexus quản lý | File blob store hoặc storage được Nexus hỗ trợ |
| **Cache hit** | Nội dung có thể được phục vụ từ cache theo trạng thái hiện tại | CI tải lại JAR đã được cache |
| **Cache miss** | Nội dung chưa có/không sẵn dùng tại cache, cần xử lý yêu cầu upstream nếu được phép | Lần đầu tải một phiên bản npm package |

### So sánh ba loại repository

| Loại | Vai trò | Ai là nơi giữ bản gốc trong thiết kế thông thường? | Có dùng để publish artifact nội bộ? |
| --- | --- | --- | --- |
| **Hosted** | Tổ chức lưu và phân phối artifact do mình quản lý | Nexus hosted là nơi lưu bản được publish | **Có**; CI/CD hoặc người có quyền đẩy vào hosted |
| **Proxy** | Truy cập và cache nội dung từ một nguồn bên ngoài | Upstream là nơi phát hành nguồn; Nexus giữ cache | **Không phải đích publish** thông thường |
| **Group** | Cung cấp endpoint đọc chung từ nhiều repository cùng format | Thành viên hosted/proxy quyết định nội dung | Dùng để **đọc**; publish vào hosted tương ứng |

Một dự án thường đọc từ group gồm proxy và hosted. Chẳng hạn `maven-public` có thành viên `maven-releases`, `maven-snapshots` và `maven-central-proxy`. Pipeline Maven lấy dependency qua group, nhưng deploy bản JAR nội bộ đến `maven-releases` hoặc `maven-snapshots`.

**Proxy không phải bản sao đầy đủ của upstream.** Nexus thường chỉ tải những nội dung được yêu cầu; nếu một package chưa từng được tải hoặc phần dữ liệu cần thiết chưa có trong cache, việc upstream mất kết nối vẫn có thể khiến build thất bại.

## 3. Kiến trúc luồng request và dữ liệu cache

```mermaid
flowchart LR
    DEV["Máy phát triển / CI"] -->|"GET dependency"| GROUP["Nexus group (tùy chọn)"]
    GROUP --> PROXY["Nexus proxy"]
    HOST["Hosted nội bộ"] --> GROUP
    PROXY --> CHECK{"Cache đủ hợp lệ?"}
    CHECK -->|"Có"| LOCAL["Metadata + blob store"]
    LOCAL --> PROXY
    CHECK -->|"Chưa / cần refresh"| REMOTE["Upstream repository"]
    REMOTE -->|"Metadata + artifact bytes"| PROXY
    PROXY -->|"Lưu dữ liệu theo format"| LOCAL
    PROXY -->|"Artifact/metadata"| GROUP
    GROUP -->|"Response"| DEV
```

Đây là sơ đồ logic. Với từng định dạng và từng thời điểm, Nexus có thể kiểm tra metadata khác với file artifact, dùng HTTP conditional request hoặc quyết định không truy cập upstream theo cache TTL. Không có nghĩa là **mỗi cache hit** đều gửi request ra Internet.

### 3.1. Lần tải đầu: cache miss

Giả sử Maven client yêu cầu `commons-lang3-3.14.0.jar` lần đầu:

1. Maven gọi URL Nexus, có thể là group endpoint.
2. Nexus xác định proxy phù hợp, kiểm tra cache và metadata liên quan.
3. Nếu chưa có asset và proxy được phép liên hệ remote, Nexus gửi request đến upstream.
4. Nếu upstream trả về nội dung hợp lệ và chính sách cho phép, Nexus lưu bytes vào blob store và thông tin mô tả/tham chiếu vào metadata store.
5. Nexus phục vụ nội dung cho Maven. Lần gọi sau có thể dùng cache nếu còn hợp lệ.

### 3.2. Lần tải tiếp: cache hit

Khi một runner khác tải cùng phiên bản, Nexus có thể phục vụ nội dung đã cache. Hiệu quả phụ thuộc vào định dạng, trạng thái TTL, cache local của chính Maven/npm/Docker và các chính sách của Nexus. Một dependency đã có trong cache client **không tạo request đến Nexus**, nên không thể đo cache hit của Nexus chỉ bằng số lần build thành công.

### 3.3. Cache hết tuổi: xác minh lại upstream

Khi nội dung quá tuổi cache, Nexus có thể truy vấn upstream để xem metadata/file có thay đổi. Upstream có thể trả nội dung mới, phản hồi rằng nội dung chưa đổi hoặc báo lỗi. Hành vi chi tiết phụ thuộc định dạng, điều kiện HTTP, cấu hình cache và phiên bản Nexus.

**Kết quả quan trọng:** cache giúp giảm lưu lượng và phụ thuộc mạng trong nhiều trường hợp, nhưng không tự bảo đảm artifact bất biến. Một upstream cho phép ghi đè cùng tọa độ/version có thể tạo vấn đề nhất quán giữa build ở các thời điểm khác nhau. Cần kết hợp với version pinning, checksum, digest và chính sách không ghi đè bản release.

### 3.4. Luồng xử lý bằng sequence diagram

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / CI
    participant N as Nexus proxy
    participant S as Metadata + blob store
    participant U as Upstream
    C->>N: GET artifact A
    N->>S: Tra cache / trạng thái TTL
    alt Cache có thể phục vụ
        S-->>N: Nội dung A
        N-->>C: 200 + A
    else Chưa cache hoặc cần kiểm tra lại
        N->>U: GET / conditional request
        alt Upstream trả nội dung
            U-->>N: 200 + artifact/metadata
            N->>S: Lưu nội dung + metadata
            N-->>C: 200 + A
        else Upstream xác nhận chưa đổi
            U-->>N: 304 (nếu áp dụng)
            S-->>N: A đã cache
            N-->>C: 200 + A
        else Upstream không có nội dung
            U-->>N: 404
            N->>S: Ghi negative cache nếu bật
            N-->>C: 404
        end
    end
```

Đây là luồng minh họa nhằm giải thích quyết định cache, không phải mô tả chính xác từng HTTP request của mọi format. Docker, npm và Maven có nhiều loại asset/metadata khác nhau; một client có thể phát sinh nhiều request cho một dependency hoặc image.

## 4. Ba cơ chế cache cần hiểu rõ

Nexus cho phép điều chỉnh cache của proxy repository bằng các thiết lập có tác động khác nhau. **Đơn vị thông dụng của ba trường bên dưới là phút.**

| Cấu hình | Áp dụng cho | Ý nghĩa | Ví dụ |
| --- | --- | --- | --- |
| **Maximum Component Age** | Các file/component được cache | Bao lâu trước khi Nexus xem xét kiểm tra remote để biết component đã thay đổi | `1440` = 24 giờ |
| **Maximum Metadata Age** | Metadata phiên bản/index | Bao lâu trước khi refresh metadata từ remote | `60` = 1 giờ |
| **Negative Cache / Not Found Cache TTL** | Kết quả không tìm thấy nội dung | Tạm nhớ phản hồi thiếu artifact nhằm tránh lặp truy vấn upstream | `30` = 30 phút |

**Lưu ý:** Sonatype mô tả rằng với **component metadata**, Nexus có thể áp dụng **giá trị lớn hơn** giữa Maximum Component Age và Maximum Metadata Age để quyết định thời điểm kiểm tra lại. Do đó đặt metadata age rất thấp nhưng component age rất cao không nhất thiết khiến tất cả loại metadata được refresh theo thời gian mong đợi. Cần thử với định dạng thực tế và đối chiếu tài liệu phiên bản.

### 4.1. Maximum Component Age

Với thư viện phát hành ổn định, thường mong muốn byte của version không thay đổi. Nếu nguồn phát hành thực hiện quy ước immutable tốt, việc giữ component cache trong thời gian dài giảm truy cập remote.

- `1440` phút: ví dụ kiểm tra nội dung quá tuổi sau 24 giờ.
- `0`: có thể buộc Nexus kiểm tra khả năng thay đổi ở mỗi yêu cầu tương ứng; tăng request ra upstream.
- `-1`: trong các cấu hình/phiên bản hỗ trợ, tắt việc kiểm tra lại component bị redeploy.

**Không áp `0` cho mọi repository mà không đo tải**: Maven/npm/CI chạy đồng thời có thể khiến lượng request upstream tăng, gây timeout, rate-limit hoặc tạo phụ thuộc vào Internet. Khi cần đảm bảo bất biến release, ưu tiên chính sách/version pinning và xác minh digest thay vì kỳ vọng TTL giải quyết hoàn toàn tính toàn vẹn.

### 4.2. Maximum Metadata Age

Metadata thường biến động nhiều hơn file artifact: upstream có thể thêm version mới, đổi dist-tag npm, cập nhật snapshot metadata hoặc sửa thông tin index.

Ví dụ, Maven project phụ thuộc `1.2-SNAPSHOT` có thể cần metadata mới để thấy build snapshot vừa publish; npm client muốn biết dist-tag `latest` có thể cần package metadata hiện hành. Nếu TTL metadata cao, Nexus có thể tiếp tục trả thông tin cũ.

Tối ưu dựa vào tình huống:

- **Release bất biến:** cache metadata tương đối lâu nếu danh sách phiên bản không thay đổi thường xuyên.
- **Snapshot hoặc kho nội bộ publish liên tục:** dùng TTL phù hợp với tần suất phát hành và độ tươi cần thiết; nhóm kho có thể yêu cầu invalidate sau publish.
- **Nguồn công cộng bị giới hạn request:** tránh làm mới không cần thiết.

### 4.3. Negative cache: lưu kết quả “không tìm thấy”

Giả sử lúc 10:00 pipeline yêu cầu `com.acme:billing-sdk:2.5.0` qua proxy, nhưng upstream chưa publish, trả `404`. Nếu bật negative cache với TTL 30 phút, các yêu cầu trùng lặp có thể tiếp tục nhận “không tìm thấy” từ Nexus đến khi negative cache hết hạn. Upstream có thể đã publish lúc 10:05 nhưng client vẫn báo thiếu đến khi cache âm được làm mới.

Cơ chế này hữu ích để tránh cùng một dependency sai tên/version liên tục gây request ra remote, nhất là với registry công cộng có giới hạn kết nối. Khi version mới đã publish nhưng Nexus vẫn trả `404`:

1. Xác minh upstream **thực sự đã có** package/version và URL/format đúng.
2. Kiểm tra repository proxy có bị block/offline, cache negative còn hiệu lực hay không.
3. Chọn **Invalidate Cache** đúng repository khi cần cập nhật ngay; tính đến ảnh hưởng tới workload khác.
4. Kiểm tra metadata của group và cache phía client nếu client vẫn thấy thông tin cũ.

**Invalidate Cache không đồng nghĩa xóa toàn bộ artifact đã cache.** Thao tác này làm các mục cache hết hiệu lực và xóa kết quả negative cache để yêu cầu tiếp theo có thể kiểm tra remote lại; nó không tự động tải lại toàn bộ asset hoặc xóa sạch blob.

### 4.4. Timeline minh họa

| Thời điểm | Yêu cầu | Trạng thái cache | Kết quả dự kiến |
| --- | --- | --- | --- |
| 09:00 | `GET lib:1.0` lần đầu | Miss | Nexus truy vấn upstream, lưu nội dung nếu thành công |
| 09:05 | `GET lib:1.0` lần hai | Nội dung còn hợp lệ | Trả từ cache theo chính sách |
| 09:10 | `GET lib:1.1` chưa publish | Miss, upstream `404` | Trả `404` và lưu negative cache nếu bật |
| 09:12 | Upstream publish `lib:1.1` | Negative cache có thể còn hạn | Client vẫn có thể thấy `404` |
| 09:15 | Admin invalidate đúng proxy | Negative cache bị xóa/hết hạn | Lần request tiếp theo được thử remote |
| 09:16 | `GET lib:1.1` | Cache miss và remote có dữ liệu | Nexus tải, cache và trả bản `1.1` |

Timeline giả định upstream và network hoạt động; cache phía Maven/npm/Gradle cũng cần tính đến khi quan sát kết quả.

## 5. Thiết lập proxy repository trong Nexus

### 5.1. Chuẩn bị trước khi tạo

Tối thiểu cần biết:

- **Format:** Maven 2, npm, Docker hoặc định dạng khác mà Nexus hỗ trợ. Proxy của mỗi format hiểu metadata/API tương ứng.
- **Remote storage URL:** endpoint chính thức của registry/kho gốc, có TLS và cấu hình đường dẫn đúng.
- **Blob store:** nơi dữ liệu đã cache sẽ được ghi; cần đủ dung lượng và backup/retention theo chính sách.
- **Cơ chế truy cập upstream:** công cộng, token, basic authentication hoặc chứng chỉ/CA nội bộ.
- **Cách client truy cập:** URL trực tiếp proxy hoặc group; với Docker cần thiết kế connector, hostname/cổng hoặc path routing theo phiên bản.
- **Chính sách cache:** độ tươi metadata, immutable component, negative TTL, auto-blocking.
- **Quyền người dùng:** ai được đọc package qua proxy, ai được thay đổi URL, credentials, cache, blocked state.

Trong giao diện quản trị Nexus Repository 3, vào **Settings → Repositories → Create Repository**, chọn format và loại **proxy** phù hợp. Các màn hình chi tiết có thể khác giữa giao diện Nexus Classic/Nexus One và các phiên bản; nguyên tắc vẫn là cấu hình tên, remote storage, blob store và các trường proxy cần thiết.

### 5.2. Cấu hình mẫu theo từng format

| Repository | Type / format | Remote storage minh họa | Client đọc |
| --- | --- | --- | --- |
| `maven-central-proxy` | Maven 2 / proxy | `https://repo.maven.apache.org/maven2/` | `https://nexus.example.internal/repository/maven-central-proxy/` |
| `npmjs-proxy` | npm / proxy | `https://registry.npmjs.org` | `https://nexus.example.internal/repository/npmjs-proxy/` |
| `dockerhub-proxy` | Docker / proxy | `https://registry-1.docker.io`, Docker Index = **Use Docker Hub** | Docker registry endpoint được cấu hình riêng |
| `maven-partner-proxy` | Maven 2 / proxy | URL repository của đối tác, có thể yêu cầu auth | Qua group Maven nội bộ nếu thích hợp |

**Không coi URL remote là URL mà client dùng.** URL remote do **Nexus** truy cập từ phía server. Client tải từ URL của **Nexus proxy/group**. Hãy kiểm tra firewall outbound, DNS, HTTP proxy doanh nghiệp, certificate chain và chính sách TLS của Nexus server nếu remote là dịch vụ ngoài Internet.

### 5.3. Một quy trình cấu hình thực tế

1. Tạo `maven-central-proxy`, chọn **Maven 2 (proxy)**.
2. Đặt `Remote storage` tới Maven Central được cho phép và chọn blob store.
3. Chọn version/layout policy phù hợp upstream; Maven Central thường dùng release với strict layout.
4. Chọn cache ages/negative TTL dựa trên nhu cầu và năng lực upstream; bật auto-blocking nếu cần giảm lặp request khi nguồn mất kết nối.
5. Lưu và xác minh trạng thái repository (online, available, auto-blocked hay unavailable).
6. Nếu dùng group, thêm proxy vào group Maven cùng các hosted repository hợp lệ; kiểm soát **thứ tự thành viên** và tên package.
7. Cấu hình Maven client trỏ tới endpoint group hoặc proxy, tải một dependency đã biết, rồi thử lại bằng runner khác.
8. Theo dõi log, request upstream, cache và metadata để xác minh hành vi; bảo đảm account client chỉ có quyền cần thiết.

**Đối với npm:** Sonatype lưu ý không nên đổi `Remote storage URL` của một npm proxy đã hoạt động vì tham chiếu/cache metadata cũ có thể dẫn đến `404`. Khi chuyển upstream, nên tạo npm proxy mới rồi thay membership/config client theo kế hoạch migration.

### 5.4. Upstream có xác thực và chứng chỉ nội bộ

Nếu remote yêu cầu tài khoản:

- Lưu credential ở cấu hình HTTP authentication của proxy và hệ thống quản trị secret; giới hạn người có quyền xem/sửa.
- Dùng tài khoản service chỉ có quyền đọc upstream nếu mô hình hỗ trợ.
- Khi remote dùng CA nội bộ hoặc certificate đặc biệt, cấu hình truststore được Sonatype hỗ trợ thay vì tắt xác thực TLS tùy tiện.
- Kiểm tra `401` do upstream trả về với `401` khi client gọi Nexus: đây là hai vùng xác thực độc lập.
- Nếu tổ chức có HTTP proxy outbound, cấu hình network proxy ở cấp server theo cơ chế Nexus hỗ trợ; không thay remote URL thành URL của HTTP proxy một cách máy móc.

## 6. Maven: proxy dependency qua Nexus

### 6.1. Mô hình khuyến nghị

```text
maven-releases       hosted   ← CI publish bản release nội bộ
maven-snapshots      hosted   ← CI publish snapshot nội bộ
maven-central-proxy  proxy    ← Proxy tới Maven Central
maven-public         group    ← Endpoint build đọc các thành viên trên
```

Trong Maven, có thể dùng `settings.xml` với mirror để yêu cầu dependency qua Nexus:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

Chạy thử:

```bash
mvn -B -s settings.xml dependency:resolve
```

- `mirrorOf=*` chuyển các yêu cầu remote repository tương ứng qua một mirror Nexus. Group phải bao gồm các upstream được phép để plugin/dependency có thể resolve.
- Nếu group yêu cầu xác thực, khai báo `<server>` có `id` khớp với `nexus-maven` trong settings và lấy credential từ secret của CI; không commit password.
- Khi `mvn deploy`, artifact nội bộ phải **publish vào Maven hosted repository** qua `distributionManagement` và credential deploy riêng. Mirror là cấu hình **đọc dependency**, không phải đích publish.
- Chọn package/version thực tế hợp lệ để thử cache. Chạy nhiều lần trên **client cache mới** nếu muốn quan sát proxy chứ không phải cache cục bộ `~/.m2/repository`.

### 6.2. Snapshot và metadata

Snapshot Maven là trường hợp đặc biệt vì `maven-metadata.xml` và tọa độ snapshot có thể cập nhật theo lần publish. Nếu proxy trỏ tới **remote Nexus nội bộ** đang phát hành snapshot, metadata max age và negative cache có thể khiến pipeline downstream nhìn thấy chậm. Điều chỉnh TTL dựa trên tần suất phát hành hoặc invalidate có chủ đích sau publish; kiểm tra thêm cách group merge metadata.

Không suy ra artifact release đã đổi chỉ vì có metadata mới; với release, sử dụng version cố định và không cho redeploy tùy tiện là nguyên tắc đáng tin cậy hơn.

## 7. npm: package metadata và tarball qua proxy

### 7.1. Cấu hình registry cho cài đặt

Tạo `npmjs-proxy` trỏ tới `https://registry.npmjs.org` và một `npm-group` kết hợp proxy với `npm-hosted`. Trong dự án Node.js:

```ini
# .npmrc dùng cho download/install
registry=https://nexus.example.internal/repository/npm-group/
```

Sau đó:

```bash
npm ci
```

`npm ci` sử dụng lockfile và kiểm tra ràng buộc của dự án; khi kết hợp với `integrity` trong lockfile, nó giúp phát hiện khác biệt nội dung của package. Tuy nhiên, giá trị `resolved` trong lockfile có thể ghi URL registry cụ thể, và thiết lập registry/auth trong môi trường vẫn phải tương thích; đừng giả định đổi mỗi `registry=...` luôn thay mọi URL đã khóa.

Nếu dự án có package nội bộ theo scope `@acme/*`, cần quy hoạch registry của scope, hosted repository và thứ tự group để tránh trùng tên với public registry.

### 7.2. Metadata khác tarball

npm client thường yêu cầu **package metadata** để chọn version/dist-tag, rồi tải **tarball**. Có thể xảy ra các tình huống:

- Metadata mới chưa cập nhật nên npm không thấy version vừa phát hành dù tarball đã có upstream.
- Tarball đã cache nhưng metadata trỏ sai hoặc chứa URL không phù hợp, dẫn đến lỗi download.
- Metadata đã refresh nhưng package tarball mới chưa có, Nexus phải liên hệ upstream.
- Client lockfile có dữ liệu `resolved` hoặc cache tại máy; thay TTL Nexus không sửa toàn bộ vấn đề phía client.

Khi lỗi `404` xảy ra sau khi upstream chuyển URL, Sonatype khuyến nghị tạo npm proxy mới thay vì sửa remote URL của proxy cũ đang có cache. Tách quá trình migration và kiểm tra `npm ci` trên workspace sạch trước khi thay production.

### 7.3. Publish npm package nội bộ

Để phát hành `@acme/client@1.0.0`, CI cấu hình `publishConfig.registry` hoặc `npm publish --registry` trỏ tới **npm hosted**, với credential chỉ có quyền publish cần thiết. npm group/proxy được dùng làm endpoint đọc phù hợp. Cache của npm proxy không nên được coi là cơ chế phát hành package nội bộ.

## 8. Docker: cache registry image và phân biệt tag/digest

Docker proxy giúp giảm tải lại layer/manifest từ registry ngoài khi nhiều runner dùng cùng base image. Cơ chế API khác Maven/npm: Docker client làm việc với **registry endpoint** và không thể giả định đường dẫn `/repository/docker-proxy/` hoạt động trực tiếp như URL Maven/npm trong mọi cấu hình.

### 8.1. Cấu hình Docker Hub proxy

Ví dụ:

- Format/type: **Docker (proxy)**.
- Repository name: `dockerhub-proxy`.
- Remote storage: `https://registry-1.docker.io`.
- Docker Index: **Use Docker Hub**.
- Blob store: backend đã chọn.
- Client route: hostname, connector port hoặc path-based routing mà phiên bản Nexus đang dùng hỗ trợ.

Giả sử reverse proxy hoặc connector đã cấu hình `docker-proxy.example.internal` là endpoint Docker pull:

```bash
docker login docker-proxy.example.internal
docker pull docker-proxy.example.internal/library/alpine:3.20
```

**Đây là ví dụ về định tuyến**, không đảm bảo mọi mapping Nexus đều giữ nguyên đường dẫn `library/...`; tên image mà Docker client dùng phải khớp cấu hình connector/routing thực tế.

### 8.2. Tag có thể thay đổi; digest giúp pin nội dung

`alpine:3.20` là **tag**. Dù nhiều registry vận hành tag ổn định, không nên mặc định tag bất biến. Digest dạng `sha256:...` định danh manifest/image content cụ thể; trong quy trình CI/CD cần ghi lại digest của image đã kiểm định.

Ưu tiên tham chiếu image production theo digest được duyệt, ví dụ:

```text
docker-proxy.example.internal/library/alpine@sha256:<digest-thuc-te>
```

Digest ở đây là placeholder, không phải digest tải được. Với multi-platform image, cần hiểu sự khác nhau giữa digest của index/manifest list và manifest của từng kiến trúc. Pin digest không thay thế xác minh provenance, chữ ký hoặc đánh giá CVE.

### 8.3. Giới hạn và trường hợp lỗi

- Base image chưa từng được pull qua Nexus có thể thiếu khi upstream không truy cập được.
- Docker Hub có cơ chế xác thực, rate limit và API riêng; cấu hình Docker Index/credential không phù hợp có thể gây lỗi ngay cả khi DNS/TLS hoạt động.
- Docker proxy là luồng **pull**. CI phải push image nội bộ tới **Docker hosted** với endpoint và quyền ghi riêng.
- Cache metadata/manifests khác với cache layer: “đã từng pull image” chưa chắc đồng nghĩa mọi nền tảng/manifest/layer cần thiết đều đã được cache.
- Cấu hình registry HTTP, TLS certificate và port routing phải chính xác, nhất là khi đặt Nexus sau ingress/reverse proxy.

## 9. Cache trong các tình huống upstream không sẵn sàng

### 9.1. Auto-blocking và blocked state

Nexus có chế độ **Auto Blocking** cho proxy: khi upstream không sẵn sàng, Nexus có thể tạm ngừng gửi request tới remote và thử kiểm tra lại theo cơ chế của sản phẩm. Trong thời gian bị block, **nội dung đã cache có thể vẫn được phục vụ**; nội dung chưa có sẽ không được tự động tìm thấy trên upstream.

Phân biệt trạng thái thường gặp:

| Trạng thái/điều kiện | Ý nghĩa vận hành | Bước xử lý |
| --- | --- | --- |
| `Online - Remote Available` | Đã kết nối được tới upstream | Kiểm tra cache/TTL nếu client vẫn thấy bản cũ |
| `Online - Ready to Connect` | Proxy sẵn sàng nhưng chưa xác nhận kết nối trong phiên tương ứng | Thử một artifact đã biết và theo dõi trạng thái |
| `Online - Remote Auto Blocked and Unavailable` | Proxy bị auto-block do remote không sẵn sàng | Kiểm tra DNS, TLS, firewall, remote status và thời gian retest |
| `Online - Remote Manually Blocked` | Admin đã chặn kết nối outbound | Xác nhận mục đích chặn; cached asset có thể vẫn dùng |
| `Online - Remote Unavailable` | Không kết nối được nhưng chưa/không auto-block | Kiểm tra lỗi kết nối/auth upstream và log |
| `Offline - Repository Offline` | Repository bị đặt offline | Xác minh thao tác quản trị; client có thể không đọc được repository |

Tên trạng thái có thể được biểu diễn khác nhau giữa UI/phiên bản. Đừng nhầm **online của Nexus server** với **upstream khả dụng**.

### 9.2. Kịch bản hai đội cùng phụ thuộc một kho bên ngoài

Đội A đã tải `commons-lang3:3.14.0` qua proxy trước khi Maven Central xảy ra sự cố. Đội B cần `commons-lang3:3.13.0` nhưng chưa từng tải qua proxy và runner Maven có cache cục bộ rỗng.

Trong nhiều trường hợp, đội A tiếp tục đọc bản đã cache; đội B có thể thất bại vì Nexus cần truy vấn upstream cho phiên bản chưa có. **Proxy cache không phải backup hoặc mirror offline toàn bộ kho nguồn**. Nếu yêu cầu phục hồi/build khi hoàn toàn ngắt Internet, phải lập kế hoạch prefetch/warm cache cho dependency được phê duyệt, xác minh bằng bài thử offline và có lưu trữ/phân phối nội bộ phù hợp.

### 9.3. Chính sách dành cho build có tính tái lập

Để giảm phụ thuộc vào upstream theo thời điểm:

1. Pin phiên bản dependency và image digest theo mức mà hệ sinh thái hỗ trợ.
2. Dùng lockfile và cơ chế integrity/checksum, không phụ thuộc vào `latest` hoặc version range không được kiểm soát trong phát hành.
3. Quản lý nguồn upstream được phép, thông qua proxy/group phù hợp.
4. Lưu bản build phát hành trong **hosted** và ghi provenance/SBOM/kết quả kiểm thử.
5. Đảm bảo retention của bản release/rollback; cân nhắc các dependency quan trọng phải giữ được nếu upstream ngừng phục vụ.
6. Thử build và restore từ cache/backend trong điều kiện mạng bị hạn chế, ghi rõ giới hạn của kết quả.

## 10. Bảo mật và quản trị nguồn cung qua proxy

### 10.1. Proxy tăng kiểm soát nhưng không tự quét mã độc

Nexus proxy cho tổ chức điểm tập trung để quản lý endpoint truy cập và lưu dependency, giảm kết nối trực tiếp của hàng trăm runner tới Internet. Điều này hữu ích cho việc ghi nhận phiên bản, kiểm soát role, audit truy cập và áp dụng các dịch vụ kiểm định **nếu đã được tích hợp**.

**Cache không biến package upstream thành đáng tin cậy.** Nếu upstream bị tấn công hoặc package công cộng chứa mã độc, việc proxy tải về không mặc nhiên phát hiện hay chặn. Các kiểm soát bổ sung gồm review dependency, SCA/vulnerability scanning, SBOM, pin version/digest, verify signature/provenance và theo dõi lỗ hổng sau khi phát hành.

### 10.2. Quyền truy cập tối thiểu và phân tách định danh

- **Client → Nexus:** máy dev và runner CI cần quyền **read/browse** phù hợp với repository/group và chính sách tổ chức. Không cấp quyền admin cho account build.
- **Nexus → Upstream:** khi remote private cần auth, dùng credential upstream riêng với quyền chỉ đọc; bảo vệ tại Nexus.
- **CI → Hosted:** tài khoản publish nội bộ cần quyền deploy vào hosted cụ thể. Không dùng cùng credential upload để tải dependency công cộng nếu không cần.
- **Admin:** quyền đổi remote URL, blob store, cache, cleanup và role cần giới hạn; những thay đổi này tác động diện rộng.

### 10.3. Repository Firewall và thành phần bị quarantine

Trong các gói/triển khai **có Sonatype Repository Firewall được cấu hình**, một component mới truy cập qua proxy có thể được đánh giá theo policy và bị **quarantine**, khiến client không tải được cho tới khi quy trình review/waiver phù hợp hoàn tất. Tính năng này tùy edition/license và tích hợp; không mặc định Nexus Repository cơ bản đã cung cấp.

Đừng hiểu lỗi `403` luôn là sai quyền. Với Firewall, một package vi phạm policy có thể bị chặn dù account client có quyền đọc repository. Cần xem kết quả kiểm định và log/kết quả quarantine nếu dịch vụ đó được bật; việc waive policy là một quyết định chấp nhận rủi ro có dấu vết, không phải sửa lỗi kỹ thuật thông thường.

### 10.4. Dependency confusion và nguồn trùng tên

Khi `maven-public` hoặc `npm-group` kết hợp hosted nội bộ và proxy công cộng, package trùng tên/version ở nhiều thành viên có thể gây kết quả resolve không như mong muốn, tùy thứ tự và quy tắc của format. Cần:

- Sử dụng namespace/scope riêng cho nội bộ, ví dụ Maven `com.acme` hoặc npm `@acme`.
- Hạn chế nguồn upstream được thêm vào group; kiểm soát thứ tự member và các quy tắc routing nếu có.
- Pin dependency và xác minh nội dung/nguồn theo pipeline.
- Quản trị quyền publish internal hosted và bảo vệ package name ở public registry khi cần.

**Thứ tự group là một phần của thiết kế**, nhưng không thay thế mô hình bảo mật đầy đủ cho dependency confusion.

## 11. Dung lượng, hiệu năng, retention và backup

### 11.1. Vì sao cache lớn dần?

Mỗi khi dự án tải phiên bản mới hoặc Docker pull layer chưa có, blob store có thể tăng. Metadata, index, log và tác vụ khác cũng dùng dung lượng. Khi nhiều pipeline tải các version khác nhau, proxy cache lớn dần ngay cả khi code hiện tại không còn dùng package cũ.

Các chỉ số vận hành cần quan sát:

| Nhóm chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| Dung lượng blob store và disk/inode | Cache có vượt ngân sách storage, tốc độ tăng như thế nào? |
| Số request/cache-related indicators, upstream traffic | Có giảm tải được upstream hay nhiều miss/refresh bất thường? |
| Độ trễ download/publish và lỗi HTTP | Nexus, mạng, upstream hay client cache đang tạo chậm? |
| Trạng thái proxy: blocked/available/offline | Upstream có đang hoạt động và được phép kết nối? |
| Lỗi của scheduled task | Cleanup/compact/reconcile có chạy đúng theo phiên bản/backend? |
| CPU, RAM, I/O, database latency | Cache hit vẫn chậm vì backend có nghẽn hay không? |

Không phải mọi edition/phiên bản đều có sẵn metric cache hit rate trực tiếp. Nếu không có, dùng access log, request từ client, traffic upstream và công cụ quan sát phù hợp để đánh giá; tránh tự gán một tỷ lệ dựa vào số lần build.

### 11.2. Cleanup policy khác cache invalidation

| Thao tác | Mục tiêu | Có nên dùng để sửa “vừa publish mà client vẫn 404”? |
| --- | --- | --- |
| **Invalidate Cache** | Làm stale cache metadata/component, xóa negative cache để lần sau kiểm tra upstream | **Có thể**, sau khi xác định đúng nguyên nhân |
| **Cleanup Policy + task** | Xác định và dọn những artifact cached không còn cần theo chính sách | **Không**; đây là quản trị vòng đời/dung lượng |
| **Blob compaction/thu hồi dung lượng** | Thu hồi bytes đã xóa vật lý theo storage/backend hỗ trợ | **Không**; tác vụ bảo trì storage |
| **Rebuild search index** | Sửa/đồng bộ kết quả tìm kiếm UI/API với dữ liệu repository | **Không** để tải version mới chưa cache |
| **Xóa toàn bộ repository/cache** | Thay đổi lớn, có thể mất nội dung cached và gây spike tải upstream | Không áp dụng cho sự cố TTL thông thường |

**Cache invalidate không xóa asset đang lưu** và không phải thao tác “download lại tất cả”. Nếu muốn giảm disk, phải dùng cleanup policy và các tác vụ storage phù hợp; việc xóa logic không chắc đã giải phóng dung lượng vật lý ngay.

### 11.3. Proxy có cần backup không?

Proxy là cache nên về nguyên tắc nhiều artifact có thể tải lại từ remote, nhưng trong vận hành doanh nghiệp có ba rủi ro:

1. Upstream xóa/yank component, di chuyển registry hoặc ngừng hoạt động; dữ liệu cache có thể là bản còn dùng được.
2. Mất cache khiến nhiều pipeline đồng thời tải lại, tạo spike traffic, rate-limit và thời gian phục hồi dài.
3. Metadata/blob cần nhất quán; chỉ restore một phần có thể khiến UI thấy package nhưng download bị lỗi.

Chính sách backup cần phân biệt **hosted artifact gốc do doanh nghiệp giữ** với **proxy cache có thể hoặc không thể tái tạo**. Với những dependency quan trọng cho rollback/offline builds, hãy thiết kế retention/backup tương ứng. Nếu dùng database/blob store bên ngoài, sao lưu chúng cùng trạng thái Nexus theo cách nhất quán được hỗ trợ; không tự sửa blob/database.

## 12. Tình huống lỗi và hướng điều tra

| Triệu chứng | Khả năng nguyên nhân | Hành động ưu tiên |
| --- | --- | --- |
| `404` ngay sau khi package mới publish | Negative cache còn TTL, metadata/group cũ, sai URL/version | Xác nhận upstream có thật, kiểm tra TTL, invalidate đúng repository, thử client cache sạch |
| `404` chỉ với npm sau khi đổi remote URL | Metadata/tarball URL của npm proxy cũ không tương thích nguồn mới | Tạo npm proxy mới theo hướng dẫn Sonatype, migration group/client có kiểm chứng |
| `401 Unauthorized` từ Nexus | Thiếu/sai credential client, auth realm, endpoint | Xem account client và quyền read tương ứng; không in token vào log |
| `401/403` khi Nexus truy vấn remote | Credential upstream hết hạn, thiếu quyền hoặc policy nguồn | Kiểm tra auth remote, TLS, allowlist và log |
| `403` với package cụ thể | Privilege hoặc Repository Firewall quarantine | Xác định lỗi quyền hay policy/quarantine bằng log và báo cáo |
| `429 Too Many Requests` | Upstream rate-limit hoặc vượt quota/token | Giảm refresh quá thường xuyên, kiểm tra Docker Hub/npm quota, tránh job đồng loạt |
| `502/503/504` hoặc timeout | DNS, TLS, proxy outbound, firewall, upstream ngừng hoạt động | Kiểm tra đường đi Nexus → upstream và status online/blocked, log/timeout |
| Remote bị auto-block | Hệ thống ghi nhận upstream unavailable | Kiểm tra connectivity, cơ chế retest và sửa nguyên nhân thay vì tắt auto-block vội |
| Maven snapshot mới không xuất hiện | Metadata TTL, negative cache hoặc metadata hợp nhất từ group | Kiểm tra remote thật, TTL của proxy/group, invalidate có chọn lọc, release notes phiên bản |
| Docker base image pull thất bại | Docker index, registry route, auth/TLS, tag hoặc manifest chưa cache | Kiểm tra connector/path routing, remote Docker Index, digest, platform, logs |
| Cache hit vẫn chậm | Disk I/O, DB/metadata, quá tải server, network Nexus→client | Đo từng chặng, storage latency, CPU/RAM, concurrency và client cache |
| Disk vẫn đầy sau cleanup | Xóa logic chưa đi kèm thu hồi blob, file log, backend khác đầy | Kiểm tra task cleanup/compaction được hỗ trợ và dung lượng các storage |
| Client không thấy phiên bản mới dù proxy đã có | Cache địa phương Maven/npm/Gradle, lockfile, dist-tag, group metadata | Thử từ client cache sạch, xem `resolved`/index/metadata và group member order |

### Quy trình điều tra có thứ tự

1. **Tái hiện bằng tọa độ cụ thể:** tên package, version, URL client, repo/group, thời điểm và HTTP status.
2. **Xác nhận nguồn:** có artifact đó trên upstream không? Upstream trả gì từ mạng của Nexus?
3. **Xác nhận Nexus proxy:** trạng thái online/auto-block/blocked, remote URL, TLS/auth, cache/negative TTL, log request.
4. **Xác nhận group:** thành viên, thứ tự, metadata, có version trùng giữa hosted và proxy không?
5. **Xác nhận client:** Maven local cache, npm lockfile/`resolved`, Docker tag/digest và registry route.
6. **Chọn hành động nhỏ nhất:** chỉnh auth/remote routing hoặc invalidate đúng cache; tránh xóa repository/metadata thủ công.
7. **Theo dõi sau sửa:** xác nhận một request thành công và lần tải kế tiếp; so sánh log, metric và tác động tới upstream.

## 13. Bài thực hành: dựng Maven proxy và quan sát cache

**Yêu cầu:** Có Nexus Repository 3 trên môi trường học/lab, quyền quản trị repository, kết nối đến Maven Central, một máy chạy Maven và storage đủ dung lượng. Ví dụ dùng hostname `nexus.example.internal`; thay bằng URL thật.

### Phần A — Tạo proxy và group

1. Vào **Settings → Repositories → Create Repository → maven2 (proxy)**.
2. Đặt tên `maven-central-proxy`, Remote storage `https://repo.maven.apache.org/maven2/`, chọn blob store và version/layout policy phù hợp.
3. Ghi lại Maximum Component Age, Maximum Metadata Age và Not Found Cache TTL ban đầu; trong lab có thể dùng `1440`/`60`/`30` phút để quan sát khác biệt, nhưng phải kiểm tra hành vi theo phiên bản.
4. Tạo group Maven `maven-public` và thêm `maven-central-proxy` làm thành viên, cùng hosted repository nội bộ nếu đã có.
5. Xác nhận proxy ở trạng thái cho phép kết nối remote.

### Phần B — Tải dependency qua Nexus

Tạo một project Maven nhỏ hoặc dùng project hiện có có dependency `org.apache.commons:commons-lang3:3.14.0`. Dùng `settings.xml` như phần 6 để trỏ client tới `maven-public`.

```bash
mvn -B -s settings.xml dependency:resolve
```

Ghi nhận log client, HTTP request qua Nexus (nếu log/quan sát có sẵn) và component trong Browse. Chạy lần hai với **Maven local repository mới** nếu cần quan sát một lượt request độc lập; nếu dùng chính `~/.m2`, Maven có thể đã đáp ứng từ cache client nên không có lượt tải qua Nexus.

### Phần C — Quan sát negative cache

Dùng một tọa độ không có thật, ví dụ `com.acme.training:nonexistent-demo:0.0.0-lab`, và kiểm tra kết quả `404` trong thời gian negative TTL. Không dùng version có thể xuất hiện thật trên public registry cho bài lab. Khi invalidate cache, kiểm tra yêu cầu kế tiếp có thử upstream lại hay không qua log phù hợp.

**Lưu ý:** không thực hiện invalidation trên proxy production dùng chung chỉ để làm bài tập. Thao tác có thể tăng đột biến truy vấn tới remote khi nhiều client đồng thời tải dependency.

### Phần D — Thử upstream outage có kiểm soát

Trong môi trường lab, tạm chặn truy cập upstream hoặc dùng proxy thử nghiệm độc lập. So sánh hai yêu cầu:

- Artifact đã cache và vẫn đủ điều kiện phục vụ.
- Artifact chưa từng được tải qua proxy.

Quan sát kết quả và trạng thái auto-blocking, sau đó khôi phục kết nối. Ghi lại **điều kiện nào cache phục vụ được và điều kiện nào vẫn phụ thuộc upstream**. Không thử bằng cách thay DNS/firewall của Nexus production.

### Bảng kết quả cần nộp

| Yêu cầu thử | Cache local client | Cache Nexus dự kiến | Kết quả | Bài học |
| --- | --- | --- | --- | --- |
| Dependency hợp lệ, lần đầu | Mới | Miss | Điền sau khi thử | Khi nào liên hệ upstream |
| Dependency hợp lệ, lần hai | Mới | Hit hoặc revalidate theo TTL | Điền sau khi thử | Cache Nexus khác cache client |
| Dependency không tồn tại, yêu cầu lặp | Mới | Negative cache | Điền sau khi thử | Vì sao `404` có thể được lưu |
| Artifact đã cache khi upstream lỗi | Mới | Có | Điền sau khi thử | Phụ thuộc cache, auto-block và trạng thái TTL |
| Artifact chưa cache khi upstream lỗi | Mới | Không | Điền sau khi thử | Giới hạn của proxy khi offline |

## 14. Tình huống áp dụng trong CI/CD

### Tình huống 1: Release npm mới chưa thấy sau khi publish

Đội UI publish `@acme/design-kit@2.3.0` lên registry upstream lúc 14:05. Pipeline đọc qua npm proxy vẫn thấy `404` lúc 14:07. Negative TTL là 30 phút.

**Cách phân tích:** kiểm tra package trên upstream và endpoint đúng; nếu upstream đã có, xem negative cache, metadata cache và group. Invalidate đúng proxy/group theo quy trình có kiểm soát có thể giúp request tiếp theo kiểm tra remote; xác minh cả npm lockfile/client cache. Nếu gói nội bộ thuộc tổ chức, cần đánh giá thiết kế dùng **hosted repository** thay vì phát hành gián tiếp từ registry ngoài.

### Tình huống 2: Docker Hub bị rate-limit trong giờ build cao điểm

Hàng chục runner đồng thời pull base image từ Docker Hub. Nexus Docker proxy được cấu hình nhưng mỗi build vẫn liên hệ remote thường xuyên và trả `429`.

**Cách phân tích:** xem tất cả runner có thực sự dùng registry endpoint Nexus không; kiểm tra định tuyến/image names, metadata cache, danh sách tag/digest và nền tảng, quyền/quota upstream. Lưu layer qua proxy giúp giảm tải lại, nhưng khác tag/digest/platform có thể làm tăng miss. Kết hợp pin digest, phân bổ lịch build và credential upstream hợp lệ; không tự khẳng định tăng `Max Component Age` luôn giải quyết được quota.

### Tình huống 3: Pipeline Maven mất dependency khi upstream mất mạng

Nexus vẫn truy cập được từ Jenkins, nhưng kho đối tác ngừng hoạt động. Dependency `partner-sdk:1.2.0` đã từng tải qua proxy thành công; `partner-sdk:1.3.0` thì chưa.

**Cách phân tích:** kiểm tra cache của từng version và remote blocked state. Version `1.2.0` có thể dùng lại; `1.3.0` thiếu cache có thể không resolve. Để tăng khả năng build/rollback độc lập upstream, cần kế hoạch giữ những version quan trọng, approval provenance và thử khôi phục dependency từ storage nội bộ.

## 15. Checklist cho một proxy repository dùng chung

- [ ] **Đúng format và URL:** Maven/npm/Docker proxy tới remote chính thức đã được tổ chức chấp thuận.
- [ ] **Đúng network:** DNS, outbound firewall/HTTP proxy, TLS trust, certificate, credential upstream được kiểm tra từ Nexus server.
- [ ] **Blob store rõ ràng:** Có dự trù dung lượng, I/O, cleanup, retention và backup theo yêu cầu.
- [ ] **Cache age được hiểu:** Phân biệt component, metadata và negative TTL; ghi nhận đơn vị phút và lý do chọn.
- [ ] **Auto-blocking được quan sát:** Có cảnh báo remote unavailable và hiểu cached content nào có thể phục vụ.
- [ ] **Group được thiết kế:** Thành viên cùng format, thứ tự phù hợp, namespace nội bộ tránh trùng package công cộng.
- [ ] **Client cấu hình đúng:** Maven mirror, npm registry/lockfile, Docker connector/registry route; thử trên client cache sạch.
- [ ] **Publish tách riêng:** CI push artifact nội bộ đến hosted, proxy chỉ phục vụ nội dung từ upstream.
- [ ] **Quyền tối thiểu:** Định danh read của client và định danh read upstream tách biệt; admin/publish hạn chế.
- [ ] **Kiểm định dependency:** SCA/SBOM, checksum/digest, policy/quarantine nếu có license/tích hợp phù hợp.
- [ ] **Quan sát thực tế:** Log request, lỗi 4xx/5xx, upstream quota, disk/DB/I/O, tác vụ cleanup và thời gian download.
- [ ] **Có kế hoạch mất upstream:** Biết giới hạn cache, kiểm thử offline/khả năng khôi phục dependency quan trọng.
- [ ] **Có quy trình xử lý stale/404:** Xác minh upstream → negative/metadata cache → group → cache client trước khi invalidate.
- [ ] **Không thao tác trực tiếp lên blob/database:** Sử dụng UI/API và task được Nexus hỗ trợ.

## 16. Tài liệu tham khảo chính thức

Tham khảo các trang Sonatype Nexus Repository hiện hành để đối chiếu trường cấu hình theo phiên bản/edition:

1. [Repository Types](https://help.sonatype.com/en/repository-types.html) — khái niệm proxy, hosted, group; luồng cache; độ tuổi component/metadata.
2. [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — remote storage, auto-blocking, Maximum Component Age, Maximum Metadata Age và Negative Cache TTL.
3. [Repository Actions](https://help.sonatype.com/en/repository-actions.html) — Invalidate Cache, negative cache, index và thao tác quản trị.
4. [Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — proxy Maven Central, version/layout policy, hosted và group.
5. [Configuring npm](https://help.sonatype.com/en/configuring-npm.html) và [npm Registry](https://help.sonatype.com/en/npm-registry.html) — cấu hình registry, npm group, lưu ý khi đổi remote URL.
6. [Proxy Repository for Docker](https://help.sonatype.com/en/proxy-repository-for-docker.html) — Docker Hub remote storage, Docker Index và cách định tuyến.
7. [Repository Management](https://help.sonatype.com/en/repository-management.html) — trạng thái repository, endpoint, blob store.
8. [Firewall Quarantine](https://help.sonatype.com/en/firewall-quarantine.html) — cách policy/quarantine hoạt động khi có sản phẩm và license phù hợp.

## 17. Tổng kết

Proxy repository biến Nexus thành một điểm truy cập dependency và image được quản lý tập trung: có thể **tải nội dung từ upstream khi cần**, **lưu cache để tái sử dụng**, **áp chính sách TTL/negative cache**, và **giảm phụ thuộc mạng** cho nhiều pipeline. Giá trị thực tế đến từ cấu hình format/remote đúng, hiểu ranh giới của cache, phân tách publish hosted với download proxy và kiểm soát bảo mật phù hợp.

Khi một build lỗi, hãy phân biệt: **upstream chưa có dữ liệu**, **Nexus đang giữ metadata/negative cache cũ**, **proxy bị chặn**, **group định tuyến sai** hay **client tự cache**. Khả năng xác định đúng lớp gây lỗi giúp khôi phục build nhanh hơn và tránh làm gián đoạn những nhóm khác đang sử dụng kho artifact chung.
