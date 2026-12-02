# Lập kế hoạch chuyển endpoint mà không làm gián đoạn công cụ build

## 1. Bối cảnh và mục tiêu

Một tổ chức đang dùng Sonatype Nexus Repository để phục vụ Maven, npm, Docker, NuGet, PyPI và các artifact nội bộ. Qua thời gian, nhiều pipeline và máy developer đã lưu URL repository trực tiếp, ví dụ hostname cũ, port riêng hoặc path của từng repository. Khi chuyển Nexus sang instance mới, thay đổi DNS, reverse proxy, domain hoặc repository layout, các client có thể đồng loạt lỗi resolve dependency hoặc publish artifact.

Bài toán không chỉ là đổi một URL. Nhóm vận hành phải chuyển toàn bộ đường đi từ consumer/producer tới repository mới, đồng thời giữ được:
- Dependency resolution trong lúc hai hệ thống cùng tồn tại.
- Publish vào đúng hosted repository.
- Authentication, TLS và quyền truy cập.
- Docker registry host/port hoặc subdomain routing.
- Các endpoint Maven/npm/NuGet/PyPI/Raw đang được công cụ build sử dụng.
- Cache và metadata của client.
- Khả năng quay lại endpoint cũ nếu cutover gặp lỗi.

Bài học này hướng dẫn lập kế hoạch endpoint migration theo giai đoạn: kiểm kê client, thiết kế URL đích, chuẩn bị tương thích, chạy song song, chuyển traffic, giám sát và rollback. Mục tiêu là giữ endpoint công khai ổn định trong khi thay backend hoặc repository implementation phía sau.

Bài thuộc chương **Nâng cấp và di chuyển** trong module vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành. Đề bài trực tiếp là **lập kế hoạch chuyển endpoint mà không làm gián đoạn công cụ build**.

Sau bài này, bạn có thể:
1. Phân biệt repository name/path, public endpoint, reverse proxy và backend URL.
2. Kiểm kê endpoint trong Maven, Gradle, npm, Docker, NuGet, pip, CI và deploy manifests.
3. Chọn stable hostname/path để giảm số client phải sửa khi backend thay đổi.
4. Dùng group repository làm endpoint đọc thống nhất.
5. Thiết kế coexistence giữa Nexus cũ và mới.
6. Đánh giá các phương án migrate Nexus 2 sang Nexus 3, bao gồm proxy-on-demand.
7. Kiểm tra DNS, TLS, authentication, network, path và repository format trước cutover.
8. Chuyển từng nhóm consumer/producer bằng canary và rollout theo đợt.
9. Xác minh download, publish, metadata, checksum và Docker registry behavior.
10. Chuẩn bị rollback có điều kiện và tránh split-brain khi ghi vào hai hệ thống.
11. Dùng Configuration API/Migrator đúng version và privilege.
12. Hoàn tất decommission endpoint cũ chỉ sau khi có bằng chứng không còn consumer.

> Đây là quy trình migration cho deployment tự quản lý. Tên miền, repository, port, DNS TTL và thời gian cutover là ví dụ. Cấu hình thực tế phụ thuộc Nexus version/edition, database, reverse proxy, client version và kiến trúc mạng. Không giả định mọi client đều theo redirect HTTP; phải kiểm tra từng package manager và Docker client.

## 2. Xác định endpoint nào đang được sử dụng

### 2.1. Phân biệt các lớp URL

Một client thường truy cập URL công khai như:

~~~text
https://repo.example.internal/repository/maven-public/
~~~

Đường đi có thể gồm:

~~~text
Maven / npm / Docker / CI
          |
          v
repo.example.internal
          |
          v
DNS / Load Balancer / Reverse Proxy
          |
          v
Nexus backend
          |
          v
repository name and format
~~~

Các lớp cần kiểm kê:

| Lớp | Ví dụ | Chủ sở hữu |
| --- | --- | --- |
| Client config | Maven mirror URL, npm registry | Dev/build team |
| Public hostname | repo.example.internal | Platform/Network |
| TLS certificate | SAN cho hostname | Security/PKI |
| Reverse proxy path | /repository/ | Platform |
| Nexus base URL | host:port/context path | Nexus operator |
| Repository endpoint | maven-public, npm-all, docker-proxy | Nexus operator |
| Backend instance | old Nexus/new Nexus | Platform |

Nếu client trỏ trực tiếp tới backend hostname:port, việc đổi server sẽ buộc sửa nhiều file. Một hostname ổn định qua reverse proxy hoặc load balancer giúp chuyển backend mà consumer không phải đổi URL.

### 2.2. Repository name là một phần của endpoint

Nexus dùng repository name trong URL công khai. Ví dụ:

~~~text
/repository/maven-public
/repository/npm-all
/repository/docker-proxy
~~~

Đổi tên repository có thể làm path thay đổi. Nếu client dùng repository URL trực tiếp, đổi tên là thay đổi API đối với client.

Tài liệu Sonatype mô tả Name là identifier dùng trong URL; URL là địa chỉ mà Maven và công cụ khác có thể truy cập. Vì vậy, khi migration cần quyết định rõ:
- Giữ nguyên repository name và path.
- Tạo group endpoint mới rồi migrate client.
- Duy trì alias/route cũ ở reverse proxy trong giai đoạn chuyển.
- Không để cùng path trỏ tới nội dung khác mà client không được thông báo.

Nguồn: [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).

### 2.3. Kiểm kê repository và endpoint

Lập bảng từ:
- Nexus repository catalog.
- Maven settings.xml và pom.xml.
- Gradle init scripts/build.gradle(.kts)/gradle.properties.
- npm .npmrc/project config.
- NuGet.Config.
- pip.conf/requirements/index configuration.
- Docker daemon/credential helper/compose/Helm values.
- CI variables và reusable workflows.
- Deployment manifests, Dockerfiles và automation scripts.
- Developer bootstrap scripts, IDE settings và local cache config.

Ghi cả endpoint trong source repo lẫn endpoint injected từ CI secret/variable group. Không đọc hoặc xuất giá trị secret vào inventory.

Mẫu inventory:

| Team/system | Format | Current URL | Intended URL | Auth | Owner | Status |
| --- | --- | --- | --- | --- | --- | --- |
| billing-api CI | Maven | old URL | stable Maven group | Service token | Billing | Not tested |
| web-ui CI | npm | old URL | stable npm group | Service token | Web | Not tested |
| platform deploy | Docker | old registry | stable registry host | Robot identity | Platform | Not tested |

### 2.4. Tìm endpoint hard-coded và endpoint được sinh động

Một số client cấu hình URL từ environment variable; số khác hard-code trong file. Tìm kiếm cả:
- Hostname và IP cũ.
- Port cũ.
- Context path.
- Repository name.
- Docker registry host.
- HTTP URL còn tồn tại.
- URL trong shell script, pipeline template và build plugin.

Không dựa riêng một lần search source code; các endpoint có thể tồn tại trong CI settings, secret stores, agent image, cache hoặc máy local không nằm trong Git.

## 3. Chọn kiến trúc endpoint đích

### 3.1. Giữ hostname ổn định

Ví dụ:

~~~text
Trước:
  repo.example.internal -> nexus-old.internal:8081

Sau:
  repo.example.internal -> load balancer -> nexus-new.internal
~~~

Client vẫn truy cập cùng HTTPS hostname/path. DNS hoặc reverse proxy điều khiển backend. Đây là chiến lược giảm blast radius vì chỉ cần đổi routing ở một lớp tập trung, miễn là path/repository behavior tương thích.

Điều kiện:
- Public hostname không đổi.
- Certificate hợp lệ cho hostname.
- Reverse proxy giữ đúng Host header và forwarded headers.
- Context path khớp.
- Upload size, request timeout và streaming đủ cho artifact lớn.
- Docker routing được hỗ trợ nếu có.
- Nexus base URL/URL generation phù hợp với public endpoint.

Tài liệu: [Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html).

### 3.2. Group repository làm endpoint ổn định cho consumer

Sonatype khuyến nghị build server dùng group repository làm component registry. Group cung cấp một URL cho consumer; operator có thể thêm hoặc bỏ member mà không cần thay cấu hình client.

Ví dụ:

~~~text
maven-public
  - maven-releases
  - maven-snapshots
  - maven-central
~~~

Consumer dùng:

~~~text
https://repo.example.internal/repository/maven-public/
~~~

Khi thêm hosted/proxy member vào group, consumer vẫn dùng URL cũ. Tuy nhiên:
- Group member order quan trọng.
- Nexus tìm component theo thứ tự member.
- Hosted thường nên đứng trước proxy phù hợp để tránh request remote không cần thiết.
- Group privilege chỉ áp dụng khi request đi qua group URL; direct member URL cần quyền riêng.
- Group không hỗ trợ cho tất cả format; kiểm tra format support.
- Không đưa repository candidate chưa duyệt vào production group.

Nguồn: [Repository Types](https://help.sonatype.com/en/repository-types.html), [Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html).

### 3.3. Tách read endpoint và publish endpoint

Consumer và producer có nhu cầu khác:
- Read endpoint thường là group.
- Publish endpoint thường là hosted repository cụ thể.
- Docker pull và push có thể dùng routing riêng.
- Release và snapshot nên tách policy/version.

Ví dụ:

~~~text
Read:
  /repository/maven-public/

Publish release:
  /repository/maven-releases/

Publish snapshot:
  /repository/maven-snapshots/
~~~

Không cấu hình publish vào group chỉ vì consumer đã dùng group URL. Kiểm tra writable repository setting nếu dùng Docker/npm group với khả năng route upload; không mặc định mọi group hỗ trợ publish.

### 3.4. Reverse proxy và base path

Reverse proxy có thể:
- Terminate TLS.
- Expose Nexus trên HTTPS 443.
- Giữ hostname public.
- Route vào Nexus backend port nội bộ.
- Áp dụng allowlist, rate limit và access log.
- Hỗ trợ HA/load balancing theo kiến trúc.

Nếu Nexus được expose dưới base path khác, cấu hình base URL/context path phải tương ứng. Rewrite path sai có thể tạo redirect, absolute link hoặc download URL trỏ vào hostname/path nội bộ.

Không để reverse proxy remove các path segment repository hoặc REST API. Kiểm tra cả:
- UI.
- /repository/...
- /service/rest/...
- Blob download URL.
- Docker registry v2 endpoints.
- Upload PUT/POST lớn.

### 3.5. DNS cutover hay proxy cutover?

| Phương án | Ưu điểm | Rủi ro |
| --- | --- | --- |
| DNS alias đổi target | Đơn giản, ít hop | DNS cache/TTL và resolver propagation không đồng nhất |
| Load balancer backend switch | Điều khiển tập trung, rollback nhanh | Cần health checks và connection draining |
| Reverse proxy path routing | Có thể route endpoint cũ/mới song song | Rule phức tạp, cần kiểm soát Host/path |
| Client config migration | Rõ ràng theo nhóm và dễ quan sát | Tốn effort sửa nhiều consumer |
| HTTP redirect | Có thể hỗ trợ một số URL GET | Không bảo đảm với PUT/publish, Docker và mọi client |

Ưu tiên dùng DNS/LB/proxy cho endpoint ổn định khi kiến trúc cho phép. Không coi HTTP redirect là cơ chế migration chung cho mọi package manager.

## 4. Chuẩn bị repository trên Nexus đích

### 4.1. Repository name và format

Tạo repository đích với:
- Cùng format hoặc format mapping đã được thiết kế.
- Name/path tương thích nếu giữ nguyên client endpoint.
- Type phù hợp (hosted/proxy/group).
- Version policy phù hợp snapshot/release.
- Deployment policy phù hợp publish.
- Remote storage đúng cho proxy.
- Cleanup policy và routing rules đúng.
- Blob store đã sizing/backup.
- Group member order đã review.

Một repository có tên giống nhau chưa có nghĩa behavior giống nhau. Cần so cả policy, metadata, group members, cache age, remote URL, authentication và deployment policy.

### 4.2. Repository settings cần so sánh

| Cấu hình | Điều cần xác minh |
| --- | --- |
| Format/type | Client protocol có tương thích không? |
| Name/path | Endpoint có giữ nguyên không? |
| Group members/order | Có lấy cùng metadata/artifact không? |
| Remote URL | Upstream có đúng host/namespace không? |
| Version policy | Release/snapshot có tương thích không? |
| Deployment policy | Upload và redeploy behavior có giống không? |
| Authentication | Realm, service account/token và role |
| Content selectors | Có chặn/cho phép cùng phạm vi không? |
| Routing rules | Có giới hạn remote path không? |
| Cleanup policy | Không xóa nhầm nội dung vừa import |
| Blob store | Capacity, latency, backup và retention |
| Docker connector/routing | Port/subdomain/HTTPS có đúng không? |

Tài liệu: [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).

### 4.3. Cẩn trọng khi thay Remote Storage của npm proxy

Sonatype cảnh báo sau khi tạo npm proxy repository, không nên đổi remote server URL trên repository hiện có; việc đổi có thể dẫn tới 404 khi Nexus cố phục vụ dữ liệu đã cache. Nếu phải chuyển upstream, tạo proxy repository mới và điều chỉnh group member/client theo kế hoạch.

Trong migration endpoint, không gộp hai thay đổi rủi ro (đổi hostname public và đổi remote upstream) trong cùng một bước nếu không cần thiết. Tách thay đổi giúp xác định nguyên nhân khi request lỗi.

### 4.4. Cấu hình authentication và authorization

Trước cutover:
- Tạo identity riêng cho consumer và publisher.
- Cấp quyền read trên group consumer.
- Cấp add/deploy trên hosted endpoint cho pipeline publish.
- Kiểm tra quyền delete/edit/admin không bị cấp rộng.
- Kiểm tra token/password mới trong secret manager.
- Xác minh client auth scheme.
- Kiểm tra anonymous policy nếu dùng.

Không copy administrator password hoặc user token từ Nexus cũ sang client production chỉ để rút ngắn thời gian chuyển.

## 5. Coexistence: chạy hai Nexus song song

### 5.1. Vì sao cần giai đoạn song song?

Hai hệ thống chạy cùng lúc giúp:
- Test repository đích với workload thật có kiểm soát.
- Di chuyển client từng nhóm.
- So sánh artifact, checksum, response và latency.
- Giữ endpoint cũ làm phương án fallback.
- Tránh chuyển toàn tổ chức trong một lần.

Song song không có nghĩa mọi writer được tự do publish vào cả hai hệ thống. Nếu hai Nexus nhận writes độc lập, package cùng tọa độ có thể khác binary hoặc metadata. Cần chọn một source of truth cho mỗi repository/path.

### 5.2. Quy tắc single writer

Trong giai đoạn migration:
- Chỉ một Nexus nhận publish cho mỗi namespace/repository release.
- Consumer có thể đọc cả source và target nếu group/proxy được thiết kế cẩn thận.
- Nếu target proxy source, read có thể lazy-fetch từ source.
- Nếu mirror dữ liệu, ghi rõ cutover freeze và delta sync.
- Không dual-publish cùng tọa độ vào hai hosted repositories nếu không có quy trình xác minh digest.

Một release coordinate phải có một artifact binary được xác nhận. Nếu rebuild cùng version ở hai hệ thống, có thể tạo khác biệt không thể nhìn thấy từ version string.

### 5.3. Chia nhóm canary

Chọn nhóm:
1. Một developer workstation.
2. Một CI project ít quan trọng.
3. Một pipeline của format khác.
4. Một team/namespace.
5. Nhóm consumer production có phê duyệt.

Mỗi nhóm chỉ chuyển sau khi nhóm trước hoàn thành smoke test và không có regression.

### 5.4. Đường đọc và đường ghi có thể chuyển khác thời điểm

Ví dụ:
- Read group chuyển trước, nhưng publisher tiếp tục upload vào Nexus cũ.
- Sau khi xác minh target có artifact và permission, publisher được chuyển.
- Sau đó freeze write trên source và đồng bộ delta.
- Cuối cùng chuyển production consumers.

Mô hình này cho phép test read path trước khi đổi write ownership. Tuy nhiên, cần đảm bảo target có toàn bộ artifact private mà client yêu cầu; nếu không, build sẽ miss khi source không còn được proxy hoặc có artifact không được migrate.

## 6. Các phương pháp chuyển dữ liệu và endpoint

### 6.1. Copy/import đầy đủ

Dùng quy trình backup/restore hoặc migration tool phù hợp để chuyển database, blob store và configuration theo version/architecture hỗ trợ.

Ưu điểm:
- Có thể chuyển nội dung hiện có đầy đủ hơn.
- Consumer không phụ thuộc request lazy import.
- Dễ định nghĩa cutover completeness nếu migration tool cung cấp báo cáo.

Cần đánh giá:
- Tương thích database/edition/version.
- Data size, downtime và delta changes.
- Blob store backend và credentials.
- Node ID, base URL, certificates và secrets.
- Repository configuration, roles, users, realms, tasks.
- Backup consistency và restore rehearsal.

Không copy riêng thư mục blob store và kỳ vọng database tự nhận biết mọi nội dung. Dùng procedure được hỗ trợ cho deployment.

### 6.2. Proxy-on-demand từ Nexus 2 sang Nexus 3

Sonatype mô tả cách dùng proxy repository trên Nexus Repository 3 để truy cập hosted repository của Nexus Repository 2 trong giai đoạn chuyển:
- Tạo proxy trên Nexus 3, remote URL trỏ đến hosted repository trên Nexus 2.
- Thêm các proxy đó vào group trên Nexus 3.
- Consumer dùng group endpoint của Nexus 3.
- Khi component được request nhưng chưa có trong Nexus 3, proxy fetch từ Nexus 2 và cache vào Nexus 3.
- Chỉ content được request mới được nhập theo cách này.
- Nexus 2 phải tiếp tục chạy và truy cập được đủ lâu để các nội dung đang dùng được fetch.
- HTTP(S) proxy fetch có thể chậm.
- Proxy repository trên Nexus 3 không thể chuyển thành hosted repository sau khi migration hoàn tất.

Phương án này phù hợp với lazy migration của nội dung đang dùng. Nó không bảo đảm toàn bộ nội dung đã được migrate. Tạo proxy cho từng repository cần chuyển và group chúng thành endpoint consumer thống nhất.

Nguồn: [Upgrade from Nexus Repository 2](https://help.sonatype.com/en/upgrade-from-nexus-repository-2.html).

### 6.3. Giới hạn của proxy-on-demand

Trước khi chọn phương án:
- Xác định repository type/format có proxy tương ứng.
- Kiểm tra Nexus 2 vẫn sẵn sàng trong migration window.
- Kiểm tra credentials và network giữa hai Nexus.
- Kiểm tra metadata/format behavior.
- Xác định nội dung ít được request có thể chưa bao giờ được import.
- Lập kế hoạch chuyển nội dung cần giữ đầy đủ sang hosted repository đích.
- Không tắt Nexus 2 trước khi audit usage và hoàn tất import.

Không thể chuyển proxy target thành hosted repository chỉ bằng cách đổi Type. Phải có quy trình tạo hosted destination và chuyển nội dung theo công cụ/method được hỗ trợ.

### 6.4. Configuration API và Migrator

Nexus Repository từ 3.87.0 có Configuration API cho export/import cấu hình:
- GET /service/rest/v1/configuration để export configuration.
- PUT /service/rest/v1/configuration để upload/import repository configuration.
- Export yêu cầu nexus:settings:read.
- Import yêu cầu nexus:settings:write.
- Request cần header X-Nexus-Migration-Protocol-Version: 1 theo tài liệu API.

Configuration API không phải backup/restore binary repository content. Phân biệt cấu hình repository với artifact data. Tài liệu cũng nêu các entity trả về có thể khác theo version và edition.

Ví dụ export:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_ADMIN_USER:$NEXUS_ADMIN_TOKEN" \
  --header "X-Nexus-Migration-Protocol-Version: 1" \
  "https://nexus.example.internal/service/rest/v1/configuration" \
  --output nexus-configuration.json
~~~

Ví dụ này cần quyền settings read và credential được lấy từ secret store. Không commit file export nếu chứa hostname, configuration hoặc thông tin nhạy cảm.

Nexus Migrator CLI/Instance Migrator có khả năng và giới hạn riêng theo version, database và edition. Đọc release notes hiện hành, đặc biệt các thay đổi về nguồn/đích H2 và target support, trước khi chọn công cụ.

Nguồn: [Configuration API](https://help.sonatype.com/en/configuration-api.html), [2026 Nexus Repository Cloud Release Notes](https://help.sonatype.com/en/2026-nexus-repository-cloud-release-notes.html).

## 7. Client migration theo format

### 7.1. Maven

Maven thường có mirror trong settings.xml và server credentials theo server ID.

~~~xml
<settings>
  <servers>
    <server>
      <id>nexus-public</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_TOKEN}</password>
    </server>
  </servers>
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://repo.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Kiểm tra:
- Mirror ID trùng server ID.
- mirrorOf có scope phù hợp, không vô tình chặn repository cần thiết.
- Snapshot/release behavior giữ đúng.
- Maven metadata và checksums resolve.
- Deploy plugin dùng hosted release/snapshot URL riêng.
- Credentials không được lưu trong Git.

Chạy bằng local repository trống hoặc cache riêng để tránh artifact đã cache che lỗi endpoint.

### 7.2. Gradle

Gradle repository có thể được khai báo trong:
- settings.gradle/settings.gradle.kts.
- build.gradle/build.gradle.kts.
- init scripts.
- convention plugins.
- pluginManagement repositories.
- dependencyResolutionManagement repositories.
- gradle.properties và environment variables.

Đừng chỉ thay một URL trong build.gradle. Kiểm tra plugin portal, buildscript dependencies và dependency repositories riêng. Với credentials, dùng environment/secret provider của CI.

### 7.3. npm

Cấu hình .npmrc:

~~~ini
registry=https://repo.example.internal/repository/npm-all/
always-auth=true
~~~

Nếu private, auth config cần gắn đúng hostname/path scope và được inject runtime. Không đưa token vào repository.

Kiểm tra:
- npm registry URL.
- Scope-specific registry.
- Lockfile resolved URLs nếu có absolute registry host.
- npm install và package metadata.
- npm publish trỏ vào hosted endpoint phù hợp, không phải read group.
- Lifecycle scripts không làm lộ credential trong migration job.

Một số lockfile có thể giữ tarball URL của endpoint cũ. Cần kiểm tra và quyết định regenerate/update lockfile theo quy trình review, không sửa máy móc.

### 7.4. Docker/OCI

Docker endpoint có thể khác repository path thông thường. Nexus hỗ trợ routing qua reverse proxy bằng subdomain hoặc port strategy tùy cấu hình.

Ví dụ subdomain:

~~~text
docker.repo.example.internal
~~~

Cần kiểm tra:
- DNS wildcard/subdomain nếu dùng.
- TLS certificate SAN.
- Reverse proxy route cho Registry API v2.
- Docker connector/port mapping.
- Registry authentication/token flow.
- Blob upload streaming và request size.
- Docker login, pull và push.
- Image digest sau pull.
- Client daemon trust store và credential helper.

Không giả định reverse proxy path rewrite đơn giản hoạt động với mọi Docker client. Sonatype khuyến nghị Docker subdomain routing thay cho legacy ports trong best practices hiện hành.

Nguồn: [Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html), [Best Practices for Nexus Repository](https://www.sonatype.com/resources/guides/best-practices-for-nexus-repository).

### 7.5. NuGet

NuGet.Config có thể chứa source URL và credentials. Kiểm tra solution-level và user-level config, source mapping, API key và push endpoint. Restore và push có thể dùng endpoint/quyền khác nhau.

Không export file NuGet.Config chứa password clear vào migration artifact.

### 7.6. pip/PyPI và Raw

Kiểm tra index-url/extra-index-url, trusted host (nếu có) và credentials của pip. Không giữ HTTP hoặc tắt TLS validation để tạm thời thông đường.

Raw client thường lưu URL/path tùy chỉnh trong deployment scripts. Tìm mọi link download/upload, webhook và documentation dùng path cũ.

## 8. Cutover theo giai đoạn

### 8.1. Giai đoạn 0 — Discover

- Tập hợp endpoint inventory.
- Phân loại consumer, publisher và automation.
- Xác định owner.
- Thu thập request logs để tìm client còn hoạt động.
- Xác định endpoint hard-coded và secret references.
- Lập danh sách artifact critical và test coordinates.

### 8.2. Giai đoạn 1 — Prepare target

- Tạo Nexus đích và repository/group layout.
- Kiểm tra repository policies và permissions.
- Đồng bộ/nhập nội dung theo chiến lược.
- Cấu hình reverse proxy, DNS và TLS.
- Test direct backend URL trong network nội bộ.
- Thiết lập monitoring/logging và backup.
- Tạo client smoke tests.

### 8.3. Giai đoạn 2 — Shadow/canary

Chọn một số consumer ít rủi ro:
1. Chỉ read trước.
2. Dùng cache mới/trống để test thực sự.
3. Resolve một artifact public và private.
4. Resolve metadata/version listing.
5. Download một artifact lớn.
6. Kiểm tra checksum.
7. Đo latency và error rate.
8. Chạy build lặp lại.
9. Canary publish trong hosted lab/repository test riêng.

Không publish cùng tọa độ production đồng thời vào cả hai Nexus để so sánh.

### 8.4. Giai đoạn 3 — Client rollout

Chuyển theo team/format:
- Dev workstation và local configuration.
- CI service/reusable runner images.
- Build agents và containerized runners.
- Deployment automation.
- Release pipelines.
- Production consumers.

Mỗi đợt cần có:
- Change ID.
- Owner.
- Client inventory hoàn thành.
- Credential update.
- Test result.
- Rollback owner.
- Monitoring window.

### 8.5. Giai đoạn 4 — Traffic cutover

Nếu giữ public hostname:
1. Đảm bảo backend mới healthy.
2. Xác nhận TLS và URL generation.
3. Chốt source of truth cho writes.
4. Cập nhật LB/proxy backend.
5. Drain connections/cache nếu cần theo khả năng platform.
6. Theo dõi requests và status.
7. Kiểm tra download/publish.
8. Duy trì fallback route có kiểm soát trong rollback window.

Nếu đổi hostname, cần rollout client config trước hoặc dùng alias/redirect có test tương thích. DNS TTL thấp chỉ giúp resolver cập nhật nhanh hơn ở lần lookup tiếp theo; nó không xóa cache DNS của mọi JVM, daemon, container hoặc corporate resolver.

### 8.6. Giai đoạn 5 — Freeze, delta sync và final switch

Nếu dữ liệu được copy song song:
- Đặt thời điểm freeze publisher.
- Chờ các upload đang chạy hoàn tất.
- Đồng bộ delta cuối.
- Đối chiếu component/asset inventory.
- Kiểm tra checksum.
- Chuyển writer sang target.
- Bật read/write policy theo role.
- Chỉ sau đó mới cho production consumer chuyển hoàn toàn.

Không mở lại writer ở source sau cutover nếu target đã trở thành source of truth, trừ khi có quy trình reverse synchronization được thiết kế và kiểm thử.

## 9. Kiểm thử tương thích endpoint

### 9.1. Connectivity và TLS

Kiểm tra từ đúng network context của client:
- DNS resolve.
- TCP/TLS connect.
- Certificate chain/hostname.
- HTTP status.
- Proxy/LB response.
- Redirect behavior.
- Response headers và timeout.

Ví dụ:

~~~bash
curl --fail --silent --show-error \
  --head \
  "https://repo.example.internal/repository/maven-public/"
~~~

HEAD có thể không được format/repository hỗ trợ giống GET. Dùng request GET tới artifact test đã biết để xác minh end-to-end.

Không dùng curl -k hoặc --insecure như giải pháp migration. Sửa CA chain và hostname.

### 9.2. Download test

Với mỗi format:
- Chọn artifact đã biết.
- Tải qua endpoint public.
- So checksum với manifest nguồn.
- Kiểm tra metadata/index.
- Kiểm tra response status và content type.
- Kiểm tra artifact private bằng identity tương ứng.

Dùng cache directory trống hoặc cache key mới để test routing thật.

### 9.3. Publish test

Dùng repository test hoặc namespace lab:
- Maven deploy.
- npm publish.
- Docker push/pull theo digest.
- NuGet push.
- Raw upload.
- PyPI upload theo client được hỗ trợ.

Xác minh file được lưu đúng hosted repository, không bị định tuyến vào proxy/group hoặc backend cũ.

### 9.4. Kiểm thử negative authorization

Đảm bảo:
- Consumer read identity không thể publish.
- Publisher chỉ ghi đúng hosted repository.
- Direct member URL không vô tình cấp quyền rộng qua group role.
- Admin endpoint không public.
- Anonymous read chỉ áp dụng nội dung được duyệt.
- Credential cũ bị revoke sau khi chốt migration.

### 9.5. Client-specific cache

| Client | Cache có thể che lỗi |
| --- | --- |
| Maven | Local repository ~/.m2 |
| Gradle | Gradle dependency cache |
| npm | npm cache |
| Docker | Local image/layer store |
| NuGet | Global packages cache |
| pip | pip cache |
| CI | Shared workspace/artifact cache |

Smoke test phải dùng cache riêng hoặc artifact chưa được cache. Build pass bằng cache cũ không chứng minh Nexus endpoint mới hoạt động.

## 10. Rollback plan

### 10.1. Rollback trigger

Xác định trigger trước cutover:
- Download error rate vượt ngưỡng SLO.
- Build success rate giảm.
- Publish failed hoặc artifact đi nhầm repository.
- Checksum mismatch.
- Docker push/pull failure.
- Authentication/authorization failure diện rộng.
- p95/p99 latency tăng kéo dài.
- Nexus target health hoặc backend storage không ổn định.

Ngưỡng lấy từ baseline và change plan, không dùng số cố định cho mọi tổ chức.

### 10.2. Rollback khi chỉ đổi routing

Nếu public hostname giữ nguyên và backend target được đổi:
1. Dừng rollout client mới nếu có.
2. Đổi LB/proxy backend về Nexus cũ.
3. Giữ DNS/hostname/certificate ổn định.
4. Kiểm tra source Nexus còn healthy.
5. Xác nhận read path.
6. Nếu publisher đã ghi vào target, xác định artifact mới đã publish và cách đồng bộ ngược.
7. Không mở write ở cả hai nơi mà chưa có single-writer rule.
8. Ghi lại request window, affected pipeline và artifact.

### 10.3. Rollback khi đổi client URL

- Revert config/variable/secret theo batch đã ghi.
- Khôi phục URL cũ.
- Clear hoặc isolate client caches chỉ khi cần và có quy trình.
- Kiểm tra TLS và credentials cũ còn hợp lệ.
- Dừng publisher ở target nếu source được khôi phục.
- Đồng bộ artifact phát sinh ở target trước khi tiếp tục release.

### 10.4. Không rollback mù quáng sau khi target nhận writes

Nếu target đã nhận package mới, rollback traffic về source cũ có thể làm mất visibility của artifact mới hoặc tạo hai version khác nhau cùng tọa độ.

Trước rollback:
- Lập danh sách artifact chỉ có ở target.
- Lưu checksum.
- Xác định pipeline đã publish.
- Quyết định delta sync ngược hay giữ target làm writer.
- Xác nhận release owners.

Rollback endpoint không tự động rollback dữ liệu.

## 11. Theo dõi sau cutover

### 11.1. Metrics và logs

Theo dõi:
- Request rate.
- 4xx/5xx.
- p95/p99 latency.
- Upload/download bytes.
- Repository hit/miss/cache warm-up.
- Upstream proxy errors.
- Auth failures.
- Blob store capacity.
- Task queue.
- Client build success rate.
- Docker registry push/pull failures.

So sánh trước/sau cùng workload, không chỉ nhìn một thời điểm thấp tải.

### 11.2. Request log và consumer inventory

request.log có thể giúp xác định IP, user, User-Agent, status, bytes và response duration theo cấu hình/log format. Dùng log để nhận diện endpoint cũ còn được gọi.

Không coi không có traffic trong vài phút là bằng chứng endpoint cũ không còn consumer. Tính cả nightly build, release job, backup, scheduled scan và consumer theo mùa.

### 11.3. Xác minh endpoint cũ không còn được dùng

Trước decommission:
- Quan sát ít nhất một chu kỳ workload đầy đủ.
- Tìm request cũ trong reverse proxy/Nexus logs.
- Hỏi owner của pipeline ít chạy.
- Kiểm tra CI templates và golden runner images.
- Kiểm tra developer docs/bootstrap scripts.
- Kiểm tra external integrations và partner clients.
- Xác minh DNS cache/alias không còn phụ thuộc.

Giữ endpoint cũ ở read-only/maintenance landing page hoặc tắt theo change plan sau khi đã xác minh không còn consumer. Không xóa bản cũ chỉ vì dashboard hôm nay ít request.

## 12. Những lỗi migration thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Maven 401/403 sau cutover | Token/realm/role khác | Kiểm tra identity và read privilege |
| Maven 404 | Path/repository name sai | Kiểm tra URL và group endpoint |
| Maven build pass nhưng artifact cũ | Local cache che route | Cache riêng, request log và checksum |
| npm 404 sau đổi upstream | npm proxy remote URL đã đổi hoặc cache metadata | Tạo proxy mới, kiểm tra cache và group |
| npm lockfile gọi host cũ | Resolved URL ghi trong lockfile | Review/regenerate lockfile có kiểm soát |
| Docker login thành công nhưng pull fail | Registry route/manifest/token scope | Kiểm tra Registry API v2, subdomain và token realm |
| Docker push timeout | Reverse proxy body size/streaming/timeout | Kiểm tra proxy buffering và upload path |
| NuGet restore được nhưng push lỗi | Source và publish endpoint khác quyền | Cấu hình NuGet push endpoint/credential |
| pip tải từ Internet trực tiếp | index-url/extra-index-url chưa thay | Kiểm tra pip config ở mọi scope |
| Một số client còn về IP cũ | DNS cache, hard-coded URL hoặc hosts file | Inventory và rollout config |
| HTTP redirect loop | Base URL/forwarded headers/context path | Kiểm tra reverse proxy và Nexus base URL |
| Download URL trả hostname nội bộ | Proxy forwarded headers/base URL sai | Sửa public URL/header config |
| Publish vào source cũ sau cutover | Runner/secret template chưa cập nhật | Freeze writes, identify publisher, delta sync |
| Artifact khác digest giữa hai hệ thống | Dual-write/rebuild hoặc copy sai | Chọn source of truth, compare checksum |
| Upstream Nexus 2 bị tắt quá sớm | Proxy-on-demand chưa fetch đủ content | Khôi phục source hoặc hoàn tất data migration |
| Target proxy không thể thành hosted | Đặc tính proxy-on-demand | Tạo hosted destination và chuyển nội dung theo supported process |
| Config API import 400 | Header/protocol version/schema/version mismatch | Kiểm tra API docs và required migration header |
| Migrator không hỗ trợ target | Database/version/edition không tương thích | Đọc compatibility matrix/release notes trước transfer |

## 13. Kế hoạch migration mẫu

### 13.1. Bảng workstream

| Workstream | Owner | Deliverable | Gate |
| --- | --- | --- | --- |
| Endpoint inventory | Build/platform | Client URL inventory | Không còn unknown critical consumers |
| Target design | Nexus/network | Repository mapping, DNS/LB, TLS | Architecture review |
| Data/config migration | Nexus team | Artifacts, settings, roles, policies | Count/checksum validation |
| Client config | Build teams | Maven/npm/Docker/NuGet/pip config | Canary build pass |
| AuthN/AuthZ | Security/Nexus | Service identities and scopes | Positive/negative auth tests |
| Cutover | Platform | Routing or client rollout | SLO and health checks pass |
| Rollback readiness | Operations | Backout runbook and data delta plan | Rehearsal complete |
| Decommission | Service owners | Old endpoint shutdown evidence | No traffic across full workload cycle |

### 13.2. Timeline minh họa

~~~text
T-21 days  Inventory and architecture
T-14 days  Target repositories, TLS, auth, import
T-7 days   Canary builds and format tests
T-3 days   Full client configuration rollout
T-1 day    Freeze plan, backup, final readiness review
T0         Switch routing / endpoint
T+1 day    SLO review and artifact verification
T+7 days   Review old endpoint traffic and stragglers
T+30 days  Decommission old endpoint after approval
~~~

Mốc thời gian phải theo dung lượng data, số client, release calendar và yêu cầu business. Không phải migration nào cũng cần 21 hoặc 30 ngày.

### 13.3. Go/no-go checklist

**Go** khi:
- Target Nexus healthy và backup verified.
- Repository mapping, group order và permissions đã review.
- TLS/base URL/Docker routes hợp lệ.
- Data sync/import có báo cáo.
- Canary test tất cả format critical pass.
- Download checksum đúng.
- Publish test vào hosted target pass.
- Single-writer plan đã kích hoạt.
- Monitoring/alert/owner có mặt.
- Rollback route và data recovery đã rehearsal.

**No-go** nếu:
- Chưa biết endpoint nào còn dùng.
- Database/blob backup không nhất quán.
- Còn publisher có thể ghi đồng thời vào hai hệ thống.
- Docker push/pull chưa được test qua proxy.
- Target thiếu artifact private critical.
- Authentication/authorization chưa test.
- Không có owner/on-call ở cutover.

## 14. Bài thực hành: chuyển endpoint bằng stable alias

### 14.1. Bối cảnh lab

Có:
- Nexus-old tại nexus-old.internal.
- Nexus-new tại nexus-new.internal.
- Public alias repo.lab.example.internal.
- Một Maven group, npm group và Docker endpoint.
- Reverse proxy/load balancer có thể đổi backend.
- Một CI project test và một developer workstation.

### 14.2. Phần A — Inventory

1. Liệt kê repository name, format, type, URL.
2. Tìm URL trong Maven, Gradle, npm, Docker và CI.
3. Xác định read/publish endpoint.
4. Ghi owner và frequency của client.
5. Xác định hard-coded URL và secret references.

### 14.3. Phần B — Chuẩn bị target

1. Tạo repository/group tương ứng trên Nexus-new.
2. So sánh group member order và policies.
3. Cấu hình user/service identity.
4. Cấu hình TLS certificate cho alias.
5. Cấu hình reverse proxy path/headers.
6. Kiểm tra /repository và /service/rest paths.
7. Đồng bộ/import artifact hoặc thiết lập proxy-on-demand nếu use case phù hợp.
8. Lưu backup/rollback reference.

### 14.4. Phần C — Canary

1. Đưa alias tới Nexus-new trong lab hoặc route riêng.
2. Test Maven dependency resolve bằng cache trống.
3. Test npm install và lockfile.
4. Test Docker login/pull/push bằng image test.
5. Test artifact private và public.
6. Test publisher vào hosted test repository.
7. So checksum, digest, latency và log.

### 14.5. Phần D — Cutover rehearsal

1. Freeze publisher.
2. Chụp backup/manifest trạng thái source.
3. Đồng bộ delta cuối.
4. Xác minh component counts/checksums.
5. Chuyển alias backend.
6. Chạy smoke tests.
7. Kiểm tra logs và SLO.
8. Thực hành rollback backend về old.
9. Xác định artifact được publish sau cutover và cách reconcile nếu rollback.

### 14.6. Phần E — Decommission decision

1. Kiểm tra request log endpoint cũ qua một chu kỳ build.
2. Hỏi owner của scheduled jobs.
3. Kiểm tra lockfile, docs, runner images.
4. Ghi consumer còn sót.
5. Quyết định giữ, disable read-only hay decommission old endpoint.
6. Chỉ đóng source sau approval và data completeness evidence.

### 14.7. Phiếu bằng chứng

~~~text
Source Nexus version/edition:
Target Nexus version/edition:
Source endpoint:
Target endpoint:
Stable public alias:
DNS TTL/resolver plan:
Reverse proxy/LB configuration:
TLS certificate/SAN:
Repository mapping:
Group member order:
Read endpoint:
Publish endpoint:
Authentication changes:
Data migration method:
Backup reference:
Canary clients:
Maven test:
Gradle test:
npm/lockfile test:
Docker login/pull/push test:
NuGet/PyPI/Raw test:
Checksum/digest evidence:
Client cache state:
Publisher freeze time:
Final delta sync:
Cutover time:
SLO before/after:
Rollback route:
Target-only writes:
Old endpoint residual traffic:
Decommission approval:
Owner/reviewer:
~~~

### 14.8. Checklist nghiệm thu

| Hạng mục | Bằng chứng đạt |
| --- | --- |
| Endpoint inventory | Có URL, format, client, owner |
| Stable endpoint | Hostname/path được giữ hoặc rollout rõ |
| Repository mapping | Name/type/format/policy được đối chiếu |
| Group endpoint | Member order và RBAC đúng |
| Reverse proxy | Host/path/forwarded headers đúng |
| TLS | Certificate hợp lệ, không bypass verify |
| Data/config | Backup/import/copy có evidence |
| Single writer | Không dual-write ngoài kiểm soát |
| Canary | Mọi format critical test pass |
| Client cache | Test bằng cache sạch/riêng |
| Docker | Registry v2, subdomain/port, pull/push đều pass |
| Cutover | Có freeze, delta sync, switch và monitoring |
| Rollback | Route và data plan đã rehearsal |
| Old endpoint | Có bằng chứng consumer còn/không còn |
| Decommission | Approval, retention và audit đầy đủ |

## 15. Câu hỏi tự đánh giá

1. Endpoint public khác backend Nexus URL thế nào?
2. Vì sao giữ hostname ổn định qua reverse proxy có thể giảm thay đổi phía client?
3. Repository name ảnh hưởng URL ra sao?
4. Group repository giúp giảm số endpoint client phải cấu hình thế nào?
5. Vì sao group member order ảnh hưởng kết quả và latency?
6. Vì sao read group endpoint và publish hosted endpoint cần tách?
7. DNS TTL thấp có bảo đảm mọi client chuyển ngay không?
8. Vì sao HTTP redirect không phải giải pháp migration phù hợp cho mọi format?
9. Proxy-on-demand từ Nexus 2 sang Nexus 3 chỉ migrate nội dung nào?
10. Vì sao phải giữ Nexus 2 hoạt động trong quá trình proxy migration?
11. Proxy repository trên Nexus 3 có thể đổi thành hosted sau migration không?
12. Configuration API từ Nexus 3.87 hỗ trợ phần nào và không thay thế phần nào?
13. Vì sao không dual-publish cùng tọa độ vào hai hosted repositories?
14. Cache Maven/npm/Docker có thể che lỗi endpoint mới thế nào?
15. Bằng chứng nào đủ để decommission endpoint cũ?

**Tiêu chí hoàn thành:** người học kiểm kê được endpoint và client, chọn kiến trúc stable alias/group phù hợp, chuẩn bị repository/auth/TLS, chọn chiến lược data migration có hiểu giới hạn, chuyển từng nhóm client qua canary, kiểm tra download/publish/checksum, cutover có single-writer và rollback plan, rồi chỉ decommission endpoint cũ khi chứng minh không còn consumer.
