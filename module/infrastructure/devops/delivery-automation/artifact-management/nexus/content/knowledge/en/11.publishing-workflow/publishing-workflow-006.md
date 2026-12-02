# Xử lý lần tải lên thất bại hoặc chỉ hoàn tất một phần

> **Chương:** Quy trình xuất bản. **Học phần:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS` — vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact qua hosted/proxy/group repository, Maven, npm, Docker registry và CI/CD, kèm chính sách lưu giữ, phân quyền, sao lưu và xử lý sự cố.

## 1. Tình huống thực tế: CI báo lỗi nhưng artifact đã nằm trong Nexus?

Một pipeline build thư viện Java `com.acme:pricing-core:1.4.2` rồi gọi `mvn deploy` để tải lên Nexus `maven-releases`. Job bị ngắt mạng đúng lúc upload; giao diện CI báo **FAILED**. Khi chạy lại, Nexus trả lỗi không cho ghi đè vì `Disable redeploy`. Câu hỏi không phải “làm thế nào tắt chống ghi đè”, mà là:

- POM, JAR, checksum và các classifier (sources/Javadoc) **đã được lưu đầy đủ chưa**?
- Lần chạy đầu có hoàn tất nhưng **response bị mất** trên đường về, hay chỉ một phần asset đã đến Nexus?
- Có đang đụng vào phiên bản release thật mà consumer đã sử dụng không?
- Có thể **retry an toàn** hay phải dừng để kiểm tra và đưa ra quyết định sửa lỗi?

Vấn đề tương tự xuất hiện khi `npm publish` ngắt giữa chừng hoặc `docker push` tải được vài layer nhưng chưa hoàn tất manifest/tag. Không nên coi thông báo lỗi phía client là bằng chứng Nexus **chưa nhận gì**, và cũng không coi một dòng HTTP `200`/`201` thành công là bằng chứng **toàn bộ release nhiều thành phần** đã sẵn sàng.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt lỗi client/network, từ chối có chủ đích, lỗi máy chủ và **trạng thái commit chưa rõ**.
2. Kiểm tra repository hosted, đường dẫn asset, metadata, checksum/digest và khả năng tải qua group trước khi retry.
3. Thiết kế retry có giới hạn, tránh ghi đè release, tránh chạy hai publisher cho cùng version.
4. Áp dụng quy trình xử lý phù hợp cho Maven multi-file deployment, npm package và Docker layer/manifest.
5. Vận hành việc cleanup upload dở dang và phục hồi an toàn, không xóa thủ công blob hay metadata.
6. Tạo runbook CI/CD với tiêu chí xác nhận thành công và đường chuyển xử lý thủ công khi trạng thái không chắc chắn.

**Phạm vi:** ví dụ dùng Sonatype Nexus Repository 3 self-hosted với endpoint giả định `https://nexus.example.internal`. Tên repository, tọa độ và tài khoản chỉ mang tính minh họa. Hãy đối chiếu bản phần mềm, edition, chính sách repository và tài liệu chính thức trước khi xử lý dữ liệu production.

## 2. Định nghĩa đúng “upload thành công” và “chỉ hoàn tất một phần”

Một lượt phát hành có nhiều bước, và không phải định dạng nào cũng có cùng mức **atomicity** (tính nguyên tử):

| Lớp | Điều kiện hoàn tất | Điều gì vẫn có thể sai? |
| --- | --- | --- |
| **Request HTTP** | Client nhận response thành công cho request tương ứng | Có thể còn request khác trong lượt publish |
| **Một asset/blob** | Binary đã được server lưu và gắn metadata thích hợp | POM/manifest/classifier hoặc metadata liên quan có thể chưa có |
| **Một component/version** | Tập asset cần thiết cho version và metadata hợp lệ | Consumer có thể trỏ sai endpoint, thiếu quyền, thấy cache cũ |
| **Một release ứng dụng** | Tất cả package/image cần dùng đã được kiểm chứng, ký/scan/duyệt và sẵn sàng phân phối | Các artifact của nhiều repository có thể chỉ hoàn tất một phần |
| **Deploy tới runtime** | Runtime dùng đúng checksum/digest đã được duyệt | Tag mutable, môi trường hoặc chính sách vận hành vẫn có thể gây lệch |

**Nexus không cung cấp một giao dịch “all-or-nothing” tự động bao trùm Maven, npm, Docker và mọi repository trong cùng một pipeline.** Phải định nghĩa tiêu chí **complete** ở tầng pipeline/release record. Một request dùng Components API có thể upload nhiều asset của một component, nhưng điều đó không cho phép suy ra toàn bộ quy trình phát hành gồm nhiều request/pipeline stage là atomic.

### 2.1. Các trạng thái cần phân loại

| Trạng thái quan sát | Ý nghĩa | Phản ứng mặc định |
| --- | --- | --- |
| **Không có asset** | Không thấy dữ liệu sau khi xác minh đúng repo/version; có thể chưa gửi tới server | Kiểm tra log rồi retry có giới hạn nếu an toàn |
| **Có một phần asset** | Một số file/metadata tồn tại, còn thiếu thành phần bắt buộc | **Dừng tự động**, đánh giá có thể hoàn tất theo giao thức hay cần sửa thủ công |
| **Có đầy đủ và nội dung khớp** | Asset/manifest và checksum/digest đã đủ, consumer đọc được | **Đánh dấu thành công sau xác minh**, không đẩy lại chỉ vì client báo timeout |
| **Đã tồn tại nhưng khác nội dung** | Trùng version/tag với artifact hiện có không khớp bản định phát hành | **Xung đột nguy hiểm**, không ghi đè; điều tra hoặc tăng version |
| **Không xác định** | Server trả 5xx/timeout, UI/search chưa phản ánh, network/log không đủ | Không retry vô hạn, không xóa; chuyển trạng thái **UNKNOWN / NEEDS_RECONCILIATION** |

Đặc biệt, một response `502` từ reverse proxy có thể đến **sau khi** Nexus đã ghi xong nhưng proxy không nhận/trả kịp response. Cần kiểm tra thực tế phía server trước khi ra quyết định tiếp.

## 3. Luồng xử lý an toàn: xác minh trước, hành động sau

```mermaid
flowchart TD
    A["Publish Maven / npm / Docker"] --> B{"Client báo thành công?"}
    B -- "Có" --> C["Xác minh asset + metadata + checksum/digest"]
    B -- "Không" --> D["Thu thập HTTP code, request ID, log, repo/version"]
    D --> E["Kiểm tra Nexus server-side và tải lại từ consumer"]
    C --> F{"Artifact complete và khớp?"}
    E --> F
    F -- "Có" --> G["Ghi release record, đánh dấu VERIFIED"]
    F -- "Không; hoàn toàn vắng" --> H{"Lỗi có thể retry?"}
    H -- "Có" --> I["Retry giới hạn, backoff, cùng input bất biến"]
    I --> D
    H -- "Không" --> J["Sửa auth/config/dung lượng, rồi đánh giá lại"]
    F -- "Thiếu hoặc xung đột" --> K["Quarantine / hold / xử lý có phê duyệt"]
    F -- "Chưa xác định" --> L["UNKNOWN; điều tra log và dừng tự động"]
```

Quy trình thực tế nên gồm **năm hành động**:

1. **Dừng thao tác gây thay đổi:** không bấm retry hàng loạt, không tắt `Disable redeploy`, không xóa component/manifest.
2. **Ghi bằng chứng:** định dạng, repository đích, tọa độ/tag/digest, build ID, commit, người publish, thời điểm, mã HTTP, thông báo client, request ID từ gateway (nếu có), log Nexus liên quan.
3. **Xác định trạng thái trên Nexus:** kiểm tra Browse/Search/API và **direct download từ đúng hosted**, kiểm tra metadata và file binary. Search index có thể cập nhật trễ, nên không chỉ dựa vào kết quả Search.
4. **So sánh với nguồn chuẩn:** checksum SHA-256 (Maven/JAR), thông tin `dist.integrity` (npm), digest manifest/image (Docker), expected asset inventory.
5. **Quyết định:** verify success, retry an toàn, sửa cấu hình, mở phiên bản phát hành mới, hoặc escalation để xóa/sửa đúng phần dữ liệu trong change window.

Trong toàn bộ quy trình, **artifact đã được production hoặc đội khác sử dụng phải được giữ nguyên** cho đến khi xác nhận rõ phạm vi ảnh hưởng và có phương án rollback. Không biến một lỗi publish thành sự cố dữ liệu toàn công ty.

## 4. Phân loại lỗi để chọn biện pháp

### 4.1. HTTP và lỗi mạng

| Dấu hiệu | Nhóm vấn đề | Có nên retry ngay? |
| --- | --- | --- |
| `400 Bad Request` | Sai format, metadata, version policy hoặc payload | **Không**; sửa request/client |
| `401 Unauthorized` | Không xác thực được, token thiếu hoặc hết hạn | **Không**; sửa auth/realm/secret |
| `403 Forbidden` | Có danh tính nhưng thiếu quyền publish | **Không**; sửa RBAC cho đúng hosted |
| `404 Not Found` | Sai repository URL, đường dẫn routing hoặc đối tượng không tồn tại | Không; kiểm tra đúng endpoint và trạng thái |
| `405 Method Not Allowed` | Sai endpoint/HTTP method hoặc đặc thù registry/proxy | Không; kiểm tra giao thức/client |
| `409 Conflict` hoặc lỗi “already exists” | Xung đột version/tag/asset; response cụ thể tùy format | **Không ghi đè**; kiểm chứng nội dung cũ |
| `413 Payload Too Large` | Reverse proxy/client/server giới hạn kích thước request | Không; sửa giới hạn và luồng upload có kiểm soát |
| `429 Too Many Requests` | Throttling hoặc hạn chế lưu lượng | Có thể retry **sau khi** kiểm tra trạng thái và tuân theo `Retry-After` nếu có |
| `500/502/503/504` | Server/gateway/upstream/bộ nhớ/storage quá tải hoặc kết quả commit không rõ | **Chưa rõ**; xác minh server trước khi retry |
| TCP reset, timeout, mất mạng | Response có thể mất dù server đã lưu | **Không mặc định coi là chưa upload**; đọc lại trạng thái |
| TLS/PKIX, DNS | Kết nối/chứng chỉ hoặc định tuyến | Sửa chain, CA, hostname, network; không bỏ kiểm tra TLS |

HTTP code trên chỉ là hướng chẩn đoán, **không phải cam kết mã lỗi cố định của mọi endpoint Nexus**. Đọc phần body, response headers và log tương ứng theo Maven plugin, npm CLI, Docker CLI hoặc REST API. Ví dụ policy `Disable redeploy` có thể xuất hiện dưới dạng `400` hay thông điệp từ chối khác chứ không nhất thiết `409`.

### 4.2. Lỗi hệ thống trước khi lỗi dữ liệu

Các dấu hiệu cần kiểm tra trên máy chạy Nexus:

- Dung lượng filesystem, inode, quyền ghi của OS service account, trạng thái blob store và mount.
- Database (H2/PostgreSQL tùy kiến trúc): connection pool, transaction, tình trạng read-only và log liên quan.
- JVM heap/GC, CPU, file descriptor, request timeout và tình trạng reverse proxy/load balancer.
- Cert/CA và khả năng đi qua TLS proxy, upload-body buffering/max body size, kết nối mạng từ runner.
- Role Nexus: quyền `add`, `edit`, `browse` và `read` theo định dạng/repository; upload qua UI yêu cầu thêm `nx-component-upload`.

Ví dụ kiểm tra trên Linux **chỉ đọc** (đổi đường dẫn theo môi trường):

```bash
df -h /opt/sonatype-work/nexus3
df -i /opt/sonatype-work/nexus3
sudo journalctl -u nexus.service -n 100 --no-pager
sudo tail -n 100 /opt/sonatype-work/nexus3/log/nexus.log
```

File log, mount và tên service có thể khác nếu Nexus chạy Docker/Kubernetes/Cloud. Đừng cấp quyền `root` cho Nexus hoặc `chmod -R 777` để “giải quyết” lỗi access. Đặc biệt, **soft quota chỉ cảnh báo, không tự chặn ghi**; theo dõi dung lượng thật của blob store và database.

## 5. Maven: POM/JAR/metadata có thể chỉ đến Nexus một phần

### 5.1. Vì sao `mvn deploy` có thể tạo trạng thái không đồng nhất?

Một bản Maven release không chỉ có file `.jar`. Tùy build, nó có thể có:

```text
com/acme/pricing-core/1.4.2/
  pricing-core-1.4.2.pom
  pricing-core-1.4.2.jar
  pricing-core-1.4.2-sources.jar  # nếu được publish
  pricing-core-1.4.2-javadoc.jar  # nếu được publish
  *.sha1 / *.md5 / metadata liên quan tùy công cụ
```

Ngoài thư mục version còn có metadata cấp artifact/nhóm, và Gradle có thể publish file `.module`. Quá trình deploy thông thường của Maven/Gradle có thể sử dụng **nhiều request upload**. Nếu job chết giữa chừng, một số file có thể xuất hiện nhưng những file còn lại chưa có. Một lượt `POST /service/rest/v1/components` của Nexus API cho một Maven component có thể chứa **nhiều asset**, song nó không bảo đảm các bước khác của pipeline cùng thành công.

Ví dụ cụ thể:

| Tình huống | Kết quả server | Hành động an toàn |
| --- | --- | --- |
| Không thấy POM/JAR sau khi kiểm chứng | Lần trước có thể chưa ghi | Sửa lỗi mạng/auth; retry có giới hạn khi chắc chắn không trùng version |
| Có POM nhưng thiếu JAR | Release **chưa hoàn chỉnh** | Không quảng bá tới consumer; xác minh policy và mở sự cố |
| JAR và POM đầy đủ, checksum đúng; CI timeout | Có thể đã commit thành công | Test consumer, ghi nhận **VERIFIED** thay vì deploy lại |
| Đủ JAR/POM nhưng thiếu sources/Javadoc bắt buộc | Release chưa đáp ứng checklist nội bộ | Dừng promotion, xử lý bản thiếu theo runbook đã duyệt |
| Version đã tồn tại nhưng checksum khác | Xung đột hoặc có build khác sử dụng GAV | Không `Allow redeploy`; điều tra owner/build ID và tạo version mới nếu cần |

### 5.2. Cách kiểm tra đúng bằng Maven và HTTP

Đầu tiên xác minh trên Nexus **hosted repository đích** (ví dụ `maven-releases`), không chỉ group `maven-public`. Kiểm tra tọa độ, số asset và bản ghi component. Sau đó sử dụng Maven consumer **với local cache mới** để tránh thành công giả từ file đã tải trước.

```bash
# settings-ci.xml chứa mirror đến Nexus group và credential đọc
# được CI cấp qua secret manager; không chứa mật khẩu thật trong Git.
mvn -B -s settings-ci.xml \
  -Dmaven.repo.local=/tmp/maven-verify-1 \
  dependency:get \
  -Dartifact=com.acme:pricing-core:1.4.2 \
  -Dtransitive=false

# Kiểm tra POM bằng cách phân giải packaging pom.
mvn -B -s settings-ci.xml \
  -Dmaven.repo.local=/tmp/maven-verify-1 \
  dependency:get \
  -Dartifact=com.acme:pricing-core:1.4.2:pom \
  -Dtransitive=false

sha256sum /tmp/maven-verify-1/com/acme/pricing-core/1.4.2/pricing-core-1.4.2.jar
```

So SHA-256 của JAR tải về với **bản build đã lưu** (build artifact từ CI hoặc release manifest có bảo vệ). Maven consumer tải từ group giúp xác minh khả năng sử dụng; để kiểm tra **store đích**, xem đúng hosted repository. Nếu HTTP GET trả 200 nhưng binary khác nội dung dự kiến, không coi là thành công.

Với artifact công khai đọc được trong lab, có thể dùng trực tiếp `curl --fail --location` để tải file từ đường dẫn hosted. Nếu repository yêu cầu auth, dùng cơ chế secret/token phù hợp và tránh ghi credential ra command line, log hoặc lịch sử shell. Không dùng `HEAD` làm phép thử duy nhất vì một số reverse proxy hoặc định dạng có cách xử lý method khác.

### 5.3. Phục hồi Maven release không hoàn chỉnh

Đặc biệt với `maven-releases` dùng `Disable redeploy`:

1. Nếu tất cả asset đã có và **khớp bản build**, xác minh download từ consumer và hoàn tất release record. Không retry chỉ vì `mvn deploy` báo timeout.
2. Nếu **hoàn toàn vắng** và lỗi có tính tạm thời, retry **cùng artifact đầu vào** có giới hạn, sau khi chắc chắn không còn job khác đang publish cùng GAV.
3. Nếu **một phần asset đã tồn tại**, retry toàn bộ `deploy` có thể đụng `Disable redeploy`. Không tắt policy toàn repository hoặc ghi đè đích một cách tự động.
4. Chọn phương án có phê duyệt: **publish version mới** từ cùng source/build nếu có thể, hoặc quản trị viên xử lý **chính xác component/version hỏng** khi không ai phụ thuộc vào nó và có backup/audit. Chỉ dùng API delete ở phạm vi đã xác minh; không xóa tất cả thành phần của một group.
5. Nếu release đã được tiêu thụ hoặc ảnh hưởng production, giữ bằng chứng, dừng promotion, phối hợp với owner/SRE/security để quyết định sửa chữa và thông báo thay đổi tới consumer.

**Không xóa artifact qua blob store filesystem**. Dữ liệu repository gồm database metadata và blob bytes; xóa file trực tiếp có thể để lại tham chiếu hỏng.

Sonatype có **Nexus Repository Maven Plugin** với workflow staging/tag và `nxrm3:staging-delete` cho rollback một lượt phát hành. Chức năng này phụ thuộc plugin/edition/quy trình đã cấu hình; lệnh **có thể xóa các package mang cùng tag qua nhiều repository và format**, không phải thao tác xóa an toàn theo riêng một GAV. Không chạy lệnh này như một bước “cleanup” tự động nếu chưa kiểm tra phạm vi tag.

## 6. npm: package có thể tồn tại nhưng metadata hoặc lần xác nhận bị lỗi

Với npm, package có `name`, `version`, tarball và metadata/dist-tag được registry quản lý. Một pipeline có thể:

```bash
# Chỉ là ví dụ; npmrc và credential cần được cấp an toàn.
npm pack --dry-run
npm publish --registry=https://nexus.example.internal/repository/npm-hosted/
```

Nếu `npm publish` báo timeout, **đừng chạy publish lại theo phản xạ**. Hãy kiểm tra trên **npm hosted** rồi xác minh bằng npm client ở endpoint đọc:

```bash
npm view @acme/ui-kit@2.1.0 \
  version dist.tarball dist.integrity \
  --registry=https://nexus.example.internal/repository/npm-hosted/

# Tải tarball về thư mục lab riêng để kiểm tra nội dung.
mkdir -p /tmp/npm-verify
npm pack @acme/ui-kit@2.1.0 \
  --registry=https://nexus.example.internal/repository/npm-hosted/ \
  --pack-destination /tmp/npm-verify
```

Lệnh `npm view` trả về metadata registry; `npm pack` tải bytes. Với package riêng tư, cần npm auth được cấu hình cho **đúng registry URL**, không in token ra log. Kiểm tra tên scoped package, version, `dist.integrity` và tarball so với bản được đóng gói trong CI.

| Trường hợp | Xử lý |
| --- | --- |
| Version đã có, metadata và tarball đúng | Kiểm tra cài từ consumer/npm group rồi đánh dấu verified |
| Version chưa thấy, client báo lỗi kết nối | Sau khi kiểm tra Nexus và không có job trùng, retry có giới hạn |
| Package/version đã tồn tại nhưng không đúng | Xem là xung đột, không xóa/ghi đè bằng token publisher |
| Metadata đã có nhưng tarball không tải được | Hold release; kiểm tra logs/storage/format và báo quản trị |
| `npm group` chưa phản ánh version mới | Kiểm tra trực tiếp hosted, cache/index và membership group trước khi kết luận publish hỏng |

Nhiều registry không cho publish lại **cùng `name@version`** theo cách một người dùng mong muốn. Tính bất biến và chính sách redeploy còn phụ thuộc Nexus hosted/version. Khi đã phát hành sai một package, phương án an toàn thông thường là **tạo bản version mới**, không sửa âm thầm tarball cũ; mọi thao tác unpublish/delete phải theo policy và đánh giá consumer hiện có.

## 7. Docker: layer upload, manifest và tag phải được xác minh riêng

Docker Registry HTTP API v2 cho phép **upload layer theo từng phần**, có thể tiếp tục những chunk đang tải nếu client/registry hỗ trợ trạng thái upload. Sau các layer, client đẩy **manifest** và tag. Nếu mạng rớt, server có thể còn những dữ liệu dở dang hoặc unreferenced blobs mà chưa có image/tag hoàn chỉnh.

Ví dụ với Nexus đã cấu hình **path-based routing**, TLS và `docker-hosted` (có thể dùng connector host/port khác tùy version):

```bash
docker build -t payment-api:1.8.0 .
docker tag payment-api:1.8.0 \
  nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0

docker login nexus.example.internal
docker push nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0
```

Nếu push thất bại, kiểm tra log để xác định có phải:

- Đứt kết nối khi tải một **layer/chunk**.
- Tải layer xong nhưng upload **manifest** không hoàn tất.
- Manifest đã được ghi nhưng client không nhận được xác nhận.
- Tag hiện trỏ tới manifest khác do một job khác ghi đồng thời.

Một số layer có thể đã có trên server mà **tag chưa tồn tại**. Chỉ kiểm tra dung lượng blob store tăng không đủ để chứng minh image publish thành công.

### 7.1. Kiểm chứng Docker image đã publish

Từ tài khoản consumer **chỉ đọc**, thử:

```bash
docker pull \
  nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0

docker image inspect \
  nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0 \
  --format '{{json .RepoDigests}}'
```

Đối chiếu digest được trả về với manifest/digest đã ghi ở pipeline xuất bản. Nếu có Docker Buildx, có thể dùng `docker buildx imagetools inspect <image-reference>` để kiểm tra manifest/index trên registry; không giả định mọi runner đều cài Buildx. Đối với multi-platform image, phân biệt digest **index/manifest list** với digest manifest của từng platform. Nếu tag mutable và khác digest dự kiến, đó là **xung đột nội dung**, không phải thành công.

**Không kéo trực tiếp thông qua `/repository/docker-hosted/` theo cú pháp Maven/npm** trừ khi đã kiểm tra routing phù hợp cho Docker client. Với Docker port connector, image reference và `docker login` phải trỏ đúng hostname/port của registry.

### 7.2. Retry và dọn upload Docker dở dang

1. Xác minh tag/manifest đã có chưa và digest có khớp không.
2. Nếu đã có, digest khớp và consumer pull thành công: không push lại chỉ vì CI timeout.
3. Nếu chưa có tag, có thể retry `docker push` với **cùng image digest**, sau khi sửa lỗi và bảo đảm không có publisher cạnh tranh. Client có thể dùng lại layer sẵn có hoặc tiếp tục upload theo giao thức, nhưng không được giả định mọi lần retry tự động resume đúng chỗ.
4. Nếu tag tồn tại nhưng trỏ manifest khác: **stop** và điều tra, không ép ghi đè production.
5. Theo lịch vận hành, quản trị viên có thể tạo task **Docker - Delete incomplete uploads** để xóa file upload tạm bị bỏ dở. Sonatype cho cấu hình **Age in Hours** nhằm tránh tác động tới những upload còn đang chạy. Chỉ bật ngưỡng phù hợp với kích thước image và thời gian push lâu nhất thực tế.
6. Task **Docker - Delete unused manifests and images** là việc khác: có thể xóa manifest/layer không còn được tag tham chiếu. **Rất nguy hiểm với workflow chỉ dùng digest**: những image/manifest không có tag tham chiếu có thể bị dọn dù runtime pull bằng digest. Phải xác minh policy giữ tag/digest trước khi bật.

Không được xóa file `/blobs` hoặc thư mục upload tạm bằng `rm -rf`; hãy dùng task chính thức và giám sát dung lượng.

## 8. Retry an toàn trong CI/CD

### 8.1. “Retry” không đồng nghĩa “chạy lại mọi thứ”

Một retry đúng phải có **input và identity bất biến**:

- `release_id` hoặc `build_id` ổn định, gắn với commit Git đã chốt.
- GAV Maven, `name@version` npm hoặc Docker reference + **digest** dự kiến.
- Checksum của artifact được build **một lần**, không rebuild bản khác dưới cùng version.
- Repository hosted và account publisher chính xác.
- Giới hạn số lần retry, thời gian backoff và timeout có thể quan sát được.
- Cơ chế **single publisher** (lock/concurrency group) để không có hai job đồng thời phát hành cùng tọa độ.

Không retry tự động cho lỗi `400`, `401`, `403`, conflict version hoặc checksum khác. Với `429`/`503`/timeout, **phải kiểm tra trạng thái server trước** rồi mới xét retry. Có thể dùng exponential backoff kèm jitter để tránh nhiều runner cùng làm quá tải Nexus, nhưng backoff **không giải quyết** một partial upload đã tạo ra xung đột với deployment policy.

### 8.2. Mẫu state machine cho một pipeline

```text
BUILD_OK
  -> PUBLISHING
  -> [sau mỗi kết quả client] VERIFYING
       -> VERIFIED            nếu đầy đủ + checksum/digest khớp
       -> ABSENT              nếu chắc chắn chưa tồn tại
       -> PARTIAL             nếu thiếu asset/manifest
       -> CONFLICT            nếu cùng version/tag khác nội dung
       -> UNKNOWN             nếu không đủ bằng chứng

ABSENT + RETRYABLE + retry_count < max_retry
  -> BACKOFF -> PUBLISHING

PARTIAL / CONFLICT / UNKNOWN
  -> HOLD + ALERT + MANUAL_REVIEW

VERIFIED
  -> MARK_RELEASE_READY -> CONSUME/DEPLOY
```

```yaml
# Pseudocode có tính mô tả; KHÔNG phải syntax của một CI cụ thể.
release:
  id: "pricing-core-1.4.2-build-381"
  immutable_inputs:
    git_commit: "<commit-sha>"
    gav: "com.acme:pricing-core:1.4.2"
    artifact_sha256: "<sha256-from-build>"
  publish:
    target: "maven-releases"
    max_retries: 2
    retry_only_if: ["ABSENT", "TRANSIENT_ERROR"]
    on_partial: "HOLD"
    on_conflict: "HOLD"
    on_unknown: "HOLD"
  verify:
    required_assets: ["pom", "jar"]
    consumer_download: true
    checksum_match: true
    repository: "maven-releases"
  promote_only_if: "VERIFIED"
```

Trong các CI thực tế, trạng thái `TRANSIENT_ERROR` phải được phân biệt với trạng thái **artifact trên server**. Điều kiện retry ở trên chỉ đúng khi **ABSENT được kiểm chứng**, không phải chỉ vì HTTP tạm lỗi. Đối với pipeline có nhiều package/image, cần lưu **trạng thái độc lập cho từng artifact** và gate toàn bộ release cho đến khi tất cả mục bắt buộc đạt.

### 8.3. Chống “thành công giả” và “thất bại giả”

| Tình huống | Sai lầm | Kiểm chứng đúng |
| --- | --- | --- |
| Maven build pass ngay sau timeout | Đã có local Maven cache nên tưởng Nexus có artifact | Consumer dùng cache sạch; GET từ Nexus hosted/group |
| Docker blob store tăng dung lượng | Tưởng image/tag đã publish | Manifest/tag tồn tại và digest/pull trùng |
| npm `npm view` trả version | Tưởng tarball hoàn chỉnh | `npm pack` hoặc consumer install, xác minh integrity |
| Nexus UI Search chưa ra artifact | Kết luận server chưa lưu | Kiểm tra Browse/asset/direct URL/log; search index có thể chậm |
| CI mất response 2xx | Retry ngay vào release bất biến | Xác minh server; đánh dấu verified nếu nội dung khớp |
| Có JAR nhưng không có POM | Cho phép consumer tự dùng | Hold, xử lý partial; Maven consumer có thể mất transitive dependency |

## 9. Xử lý dữ liệu dở dang: chỉ thay đổi sau khi có kiểm soát

Không phải dữ liệu “dở dang” nào cũng nên xóa ngay:

- **Temporary Docker uploads:** phù hợp task `Docker - Delete incomplete uploads` với ngưỡng tuổi an toàn.
- **Maven component thiếu asset:** cần xác minh component ID/repository/version, ai đang sử dụng, có backup và phương án phát hành mới. Xóa nhầm một version đang dùng có thể làm pipeline khác hỏng.
- **npm version không hợp lệ:** xử lý theo policy unpublish/deprecate và bảo vệ consumers; phát hành version mới thường dễ truy vết hơn.
- **Blob/DB không nhất quán:** đây là **sự cố dữ liệu**, không phải tình huống dùng cleanup thông thường. Cần backup và quy trình repair có kiểm soát.

**Cảnh báo theo phiên bản Nexus:** Sonatype công bố một lỗi ở các bản **3.83.0–3.89.1**: task `Verify and Repair`/`Data Repair Plan` có thể **xóa nhầm asset hợp lệ**. Vấn đề được sửa ở **3.90.0**. Vì vậy **không chạy các task repair trên các bản bị ảnh hưởng** để “sửa” upload thất bại; cần nâng cấp theo hướng dẫn chính thức, kiểm tra patch/release notes và chỉ chạy repair khi thật sự có bài toán khôi phục dữ liệu, backup và quy trình phê duyệt. Các task này **không thay thế** việc xử lý lỗi publish tại tầng client.

Đối với blob store cleanup/compact, nhớ rằng soft-deleted blob có thể vẫn dùng dung lượng cho tới khi compact; không tự xóa file trong backend storage. Việc backup phải gồm **database và blob store nhất quán** để có thể khôi phục nếu xử lý sự cố làm mất dữ liệu.

## 10. Runbook xử lý sự cố trong production

### 10.1. Thông tin tối thiểu trong incident ticket

| Nhóm | Trường cần ghi |
| --- | --- |
| Định danh | Incident ID, thời gian và timezone, người xử lý, CI run, commit/tag |
| Đích publish | Nexus version/edition, hosted repository, URL, format Maven/npm/Docker |
| Artifact | GAV hoặc npm `name@version` hoặc Docker image/tag/digest, SHA-256/Integrity |
| Client | Maven/Gradle/npm/Docker version, flags, timeout, proxy, account/role (không ghi secret) |
| Triệu chứng | HTTP status/body đã lọc bí mật, request ID, gateway log, Nexus `nexus.log` |
| Trạng thái server | Component/asset hiện có, manifest/tag, metadata, checksum, khả năng tải từ consumer |
| Hành động | Có retry không, đã đổi policy chưa, đã mở ticket phê duyệt xóa/sửa chưa |
| Kết quả | VERIFIED / ABSENT / PARTIAL / CONFLICT / UNKNOWN, người phê duyệt, bước tiếp theo |

### 10.2. Quy trình 12 bước

1. **Khoanh vùng:** xác nhận chính xác format, hosted đích, version và thời điểm. Nếu pipeline nhiều module, xác định module nào thành công/thất bại.
2. **Tạm dừng retry tự động** và chặn thêm job dùng cùng version; kiểm tra khóa concurrency.
3. **Thu thập bằng chứng** từ CI và Nexus/gateway, che token và thông tin nhạy cảm.
4. **Kiểm tra hệ thống:** Nexus online, dung lượng, blob store, database, reverse proxy, TLS và auth/RBAC.
5. **Kiểm tra phía hosted:** file/metadata/manifest của artifact định xuất bản.
6. **Kiểm tra consumer:** thử GET/Maven dependency, `npm pack` hoặc Docker pull từ một môi trường có quyền phù hợp.
7. **So nội dung chuẩn:** checksum/digest từ build record và phiên bản thật ở Nexus.
8. **Phân loại trạng thái:** VERIFIED, ABSENT, PARTIAL, CONFLICT hoặc UNKNOWN.
9. **Chọn đường xử lý:** verified thì kết thúc; absent + transient mới retry; partial/conflict/unknown thì hold và escalations.
10. **Nếu cần sửa/xóa:** xác nhận scope repository/component chính xác, tình trạng tiêu thụ, backup/restore, change approval và người thực hiện có quyền.
11. **Sau xử lý:** phát hành version mới hoặc sửa theo quy trình; kiểm tra lại từ cache/consumer sạch và ghi kết quả audit.
12. **Phòng tái diễn:** chỉnh timeout/body-size, quota/disk alert, policy CI, release manifest, retry logic và cleanup task có giám sát.

**Đầu ra bắt buộc:** một release chỉ chuyển trạng thái `READY` khi mọi artifact cần thiết đã được consumer đọc, kiểm tra checksum/digest và khớp release manifest; nếu không xác minh được thì giữ `HOLD`. Không “approve tạm” một package chỉ vì CI đã bấm deploy.

## 11. Bài thực hành có tiêu chí nghiệm thu

**Bối cảnh lab:** môi trường Nexus Repository riêng, hosted `maven-releases-lab` có `Disable redeploy`, hosted `npm-hosted-lab` và `docker-hosted-lab` với TLS/routing, một runner CI có quyền publish, một consumer chỉ đọc. Không gây mất mạng hoặc chạy cleanup trên production.

### Thử nghiệm 1 — Maven đa asset bị gián đoạn

1. Chuẩn bị thư viện `com.acme:pricing-core:1.4.2`, sinh và lưu checksum JAR/POM.
2. Trong **lab**, mô phỏng lỗi mạng hoặc publish thủ công một tập asset thiếu; ghi chính xác bản nào đã được Nexus nhận. Không chỉnh filesystem nội bộ blob store.
3. Quan sát phản hồi Maven/HTTP, kiểm tra trực tiếp hosted và download từ consumer cache sạch.
4. Chạy lại `mvn deploy` chỉ nếu trạng thái đã được đánh giá và có phê duyệt. Quan sát chính sách `Disable redeploy` khi một asset đã tồn tại.
5. Phân loại case PARTIAL, viết quyết định **HOLD**; giải thích khi nào tạo version `1.4.3` hoặc cần admin xử lý component sai.

### Thử nghiệm 2 — npm timeout sau publish

1. Trong lab, publish `@acme/ui-kit@2.1.0` với `npm publish`.
2. Mô phỏng việc CI **không nhận được xác nhận** sau khi server đã lưu thành công bằng cách cho stage CI đánh dấu thất bại giả định (không cần can thiệp mạng production).
3. Kiểm tra `npm view`, `npm pack` và `dist.integrity`. Nếu khớp với tarball build thì quyết định **VERIFIED**; không publish lại chỉ vì stage giả định lỗi.
4. Thử consumer cài package qua group và ghi nhận sự khác nhau giữa hosted và group/cache nếu có.

### Thử nghiệm 3 — Docker layer đã tải nhưng tag chưa sẵn sàng

1. Build image nhỏ, lưu tag và digest chuẩn từ pipeline.
2. Trên registry lab, mô phỏng một lượt push ngắt quãng; phân biệt log tải layer và bước publish manifest/tag.
3. Thử `docker pull` và đối chiếu digest. Không kết luận thành công chỉ vì thấy layer chiếm dung lượng.
4. Xem task `Docker - Delete incomplete uploads` và tham số **Age in Hours**; **không chạy xóa** nếu chưa đảm bảo không có upload thật đang tiếp diễn.

### Phiếu nghiệm thu

| Mã | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| `PUB-01` | Phân biệt lỗi client với trạng thái server | HTTP/client logs, asset inventory, quyết định ghi trong ticket |
| `PUB-02` | Maven multi-asset được kiểm chứng đầy đủ | GAV, POM/JAR và checksum, kết quả cache sạch |
| `PUB-03` | Không ghi đè release đang tồn tại | Chính sách Disable redeploy và hành vi HOLD khi conflict |
| `PUB-04` | npm metadata và tarball khớp | `npm view`, `npm pack`, integrity |
| `PUB-05` | Docker manifest/tag và digest được xác minh | `docker pull`, `RepoDigests` và log push |
| `PUB-06` | Retry giới hạn và không tạo xung đột | Sơ đồ state machine, mock run, single publisher |
| `PUB-07` | Cleanup an toàn | Task được chọn đúng; không xóa blob thủ công hoặc GC nhầm digest-only image |
| `PUB-08` | Có runbook và release gate | Trạng thái VERIFIED/HOLD, người duyệt, release record |

### Câu hỏi tự kiểm tra

1. Vì sao `mvn deploy` bị timeout không đủ để kết luận JAR/POM đều chưa có trên server?
2. Điều gì có thể xảy ra khi retry bản release đang có POM nhưng chưa có JAR dưới `Disable redeploy`?
3. Tại sao `npm view` trả một version vẫn chưa đủ để đánh dấu release hoàn thành?
4. Vì sao Docker push được tất cả layer nhưng chưa upload manifest vẫn chưa có image hoàn chỉnh?
5. Khi nào dùng `Docker - Delete incomplete uploads` và vì sao không thay bằng `Delete unused manifests and images`?
6. Tại sao dùng task Verify and Repair để chữa lỗi publish thông thường là nguy hiểm, đặc biệt ở phiên bản Nexus có advisory?
7. Một bản release có hai Maven module và một Docker image, nếu hai module thành công nhưng image thất bại thì trạng thái release tổng thể là gì?

Người học đạt khi có thể **xác minh trạng thái trước khi retry, giữ nguyên release hợp lệ và khôi phục luồng publish/consume mà không làm mất dữ liệu khác**, đồng thời có bằng chứng checksum/digest và quyết định vận hành rõ ràng.

## 12. Tài liệu tham khảo chính thức

- [Sonatype — Uploading Components](https://help.sonatype.com/en/uploading-components.html): upload UI, quyền `nx-component-upload` và các format hỗ trợ.
- [Sonatype — Components API](https://help.sonatype.com/en/components-api.html): `POST /service/rest/v1/components`, upload nhiều asset Maven và response thành công.
- [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): `Disable redeploy`, `Allow redeploy` và `Read-only`.
- [Sonatype — Pushing Images](https://help.sonatype.com/en/pushing-images.html): Docker push, interrupted upload và task dọn upload chưa hoàn tất.
- [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): `Docker - Delete incomplete uploads`, `Docker - Delete unused manifests and images` và cảnh báo về digest-only images.
- [Sonatype — Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html): Docker tag, manifest, layer và resumable upload.
- [Sonatype — Nexus Repository Maven Plugin](https://help.sonatype.com/en/nexus-repository-maven-plugin.html): staging/tag, rollback và giới hạn `nxrm3:staging-delete`.
- [Sonatype — Nexus Repository 3.90.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-90-0-release-notes.html) và [Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html): bản vá lỗi repair dữ liệu và quy trình khôi phục có kiểm soát.
- [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html) và [Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): dung lượng, metadata/blob và backup.
