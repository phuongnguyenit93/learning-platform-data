# Kiểm tra plugin, API và công cụ tích hợp sau nâng cấp

## 1. Mục tiêu và phạm vi

Nâng cấp Nexus Repository không kết thúc khi process khởi động và giao diện đăng nhập được. Một thay đổi version có thể ảnh hưởng tới plugin, Java runtime, truststore, REST API, authentication, repository format, reverse proxy, CI clients, database và blob storage. Vì vậy, đội vận hành cần một kế hoạch post-upgrade compatibility validation để chứng minh các tích hợp quan trọng vẫn hoạt động trước khi mở traffic production.

Bài học thuộc chương **Nâng cấp và di chuyển**, tập trung **kiểm tra plugin, API và công cụ tích hợp sau nâng cấp**. Nội dung hướng dẫn tạo compatibility inventory, phân loại thay đổi theo version, kiểm tra plugin, so sánh OpenAPI trước/sau, xác minh auth/permissions, kiểm thử Maven/npm/Docker/Gradle clients, đánh giá TLS và repository behavior, chạy smoke/contract tests, theo dõi canary và xác định điều kiện rollback.

Sau bài học, bạn có thể:

1. Lập danh sách plugin, API consumer, CI tool và integration đang phụ thuộc Nexus.
2. Xác định các upgrade threshold và migration step bắt buộc.
3. Kiểm tra compatibility của plugin bên thứ ba và plugin do vendor quản lý.
4. So sánh runtime OpenAPI của instance trước/sau nâng cấp.
5. Phát hiện endpoint bị thêm, bỏ, thay đổi schema, auth hoặc behavior.
6. Kiểm tra credential, role, token, TLS truststore và reverse proxy.
7. Kiểm thử Maven, Gradle, npm, Docker/OCI và các client tool.
8. Chạy functional/contract tests trên staging và canary.
9. Quyết định go/no-go dựa trên bằng chứng, không chỉ dựa vào startup status.

> **Mốc tài liệu:** 30/11/2026. Sonatype Self-Hosted Release Notes hiện liệt kê nhánh 3.98.x; hãy xác minh patch release mới nhất, known issues và upgrade guidance ngay trước mỗi đợt nâng cấp. Ví dụ version trong bài dùng các mốc thay đổi kiến trúc có ảnh hưởng lớn, không thay thế release notes của target build.

## 2. Vì sao phải kiểm tra sau nâng cấp?

Nexus đứng giữa developer, CI/CD, package manager, container runtime, proxy upstream, identity provider và hệ thống deploy. Chỉ một thay đổi ở REST contract, Java truststore hoặc repository URL validation cũng có thể khiến một phần pipeline hỏng trong khi UI vẫn hoạt động.

Các nhóm tích hợp cần kiểm tra:

| Nhóm | Ví dụ | Rủi ro sau nâng cấp |
|---|---|---|
| Plugin | Plugin bên thứ ba, custom plugin, extension | Không load, binary/API incompatibility, unsupported |
| REST API | Script, GitHub Actions, Jenkins, Terraform/provider | Endpoint/schema/auth behavior thay đổi |
| Build clients | Maven, Gradle, npm, pip, NuGet | Authentication, metadata, TLS, publish/resolve failure |
| Container clients | Docker, containerd, Helm/OCI tooling | Registry auth, manifest, token realm, path behavior |
| Identity | LDAP, SAML, OIDC, user tokens, service accounts | Truststore/realm/claim/role mapping lỗi |
| Network edge | Reverse proxy, load balancer, WAF, ingress | URL parsing, context path, timeout, request size |
| Storage/DB | PostgreSQL, H2, file/S3 blob store | Driver/runtime, schema, query, SDK compatibility |
| Operations | Monitoring, backup, cleanup, replication | Metrics, task name, status/alert contract |

### 2.1. Nguyên tắc kiểm chứng

1. **Inventory trước khi upgrade:** biết ai gọi API nào, plugin nào được load và client nào dùng repository.
2. **Runtime contract:** dùng OpenAPI tải từ chính instance, không chỉ dựa vào tài liệu latest.
3. **Representative workload:** test những flow thực tế có giá trị, theo format và mức quyền khác nhau.
4. **One change at a time:** tách lỗi do Nexus upgrade khỏi đổi plugin/client/config cùng lúc.
5. **Evidence:** lưu log, request/response, checksum, workflow run và pass/fail.
6. **Rollback boundary:** biết phiên bản và data state có thể quay lại; không giả định binary downgrade luôn an toàn sau schema/database migration.

## 3. Xây dựng compatibility inventory

Trước maintenance window, lập một inventory có owner:

| Trường | Nội dung cần ghi |
|---|---|
| Integration ID | Tên hệ thống/client |
| Owner | Team/cá nhân phụ trách |
| Source version | Nexus version/build hiện tại |
| Target version | Version/build dự kiến |
| Repository | Hosted/Proxy/Group và format |
| Base URL | Public URL, context path, registry endpoint |
| API usage | Method/path, version, request/response fields |
| Authentication | Basic, User Token, service token, LDAP/SSO |
| Authorization | Principal, roles, privileges, content selector |
| Client version | Maven/Gradle/npm/Docker/SDK/plugin version |
| TLS trust | CA, JVM truststore, proxy certificates |
| Criticality | Blocker/high/medium/low |
| Test owner | Người chạy và xác nhận sau upgrade |

### 3.1. Thu thập từ nhiều nguồn

- CI pipeline definitions và reusable workflow.
- Build scripts, Maven settings, Gradle properties, npmrc, pip config.
- Container deployment manifests, imagePullSecrets và registry mirrors.
- Reverse proxy/ingress/load balancer route configuration.
- API client source, scripts và scheduled jobs.
- SSO/LDAP configuration và certificate inventory.
- Nexus plugin directories, installed extensions và plugin vendor documentation.
- Monitoring exporters, backup jobs, cleanup/replication automation.

Tìm integration trong source/config repository, không ghi credential vào inventory. Lưu secret reference hoặc secret name, không copy secret value.

### 3.2. Ưu tiên theo criticality

Phân loại:

- **P0:** publish/resolve release production, authentication, database/blob access, registry pull đang chạy.
- **P1:** CI build, proxy upstream, API automation quản trị, monitoring/backup.
- **P2:** reporting, developer convenience, ít dùng hoặc có workaround.

Không mở traffic khi P0 integration chưa pass hoặc có workaround được owner và change authority chấp thuận.

## 4. Kiểm tra upgrade path và breaking-change thresholds

Trước khi nâng cấp, đọc:

1. Nexus Repository Upgrade Guide.
2. Nexus Repository Upgrade Paths.
3. Release notes của từng threshold và target patch.
4. Known Issues & Upgrade Guidance.
5. System Requirements, Java compatibility và database requirements.
6. Plugin vendor compatibility matrix.
7. REST API changelog/deprecation notes.

Không chỉ xem release note của target version nếu upgrade nhảy qua nhiều threshold. Từng threshold có thể yêu cầu migration, task hoặc thay đổi configuration riêng.

### 4.1. Các mốc Nexus quan trọng

| Mốc | Thay đổi cần kiểm tra |
|---|---|
| 3.70.x → sau 3.70.x | OrientDB không còn được hỗ trợ từ 3.71.0; phải migrate sang H2 hoặc PostgreSQL trước khi vượt mốc |
| H2 1.x → H2 2.x | Cần export/import database theo workflow nâng cấp H2; có giới hạn version hỗ trợ import |
| 3.71.0+ | Java 8/11 không còn được hỗ trợ; kiểm tra Java runtime theo version |
| 3.85.0+ | Phải chạy Repair - Rebuild repository search sau nâng cấp theo upgrade guidance |
| 3.87.0+ | Official installers/images bundle Java 21; truststore Java trước đó không tự được tái sử dụng |
| 3.87.0+ | AWS SDK cho S3 blob store chuyển từ AWS SDK for Java 1.x sang 2.x; kiểm tra tương thích S3-compatible providers |
| 3.90.2+ | Với migration từ OrientDB self-hosted, Instance Migrator có thể là lựa chọn theo upgrade path |
| 3.93.2 | Nexus 2 Upgrade Wizard là target được hỗ trợ cho workflow nêu trong tài liệu |
| 3.94.0+ | Không dùng làm target Upgrade Wizard từ Nexus 2 |
| 3.96.0+ | Upgrade Wizard không còn khả dụng |

Các mốc trên không tự động áp dụng cho mọi deployment path. Ví dụ H2 import workflow chỉ hỗ trợ một khoảng Nexus cụ thể; nếu vượt quá range, phải đọc upgrade path hiện hành thay vì tiếp tục theo bài hướng dẫn cũ.

### 4.2. Java runtime và truststore từ 3.87

Nexus 3.87.0+ official packages include bundled Java 21 runtime. Nếu instance đang dùng external JVM thông qua APP_JAVA_HOME hoặc INSTALL4J_JAVA_HOME_OVERRIDE, cần xác định runtime thực tế sau nâng cấp.

Đặc biệt, Java truststore của installation trước không được tự tái sử dụng. Các CA đã import để trust:

- Maven/npm proxy upstream qua HTTPS.
- LDAP/LDAPS identity provider.
- SAML/OIDC endpoints hoặc reverse proxy certificate.
- S3-compatible object store dùng custom CA.
- Internal API integrations.

phải được cấu hình lại cho runtime mới theo cách được Sonatype hỗ trợ. Kiểm tra certificate chain, SAN/hostname, expiry, issuer và trust anchor. Không xử lý lỗi TLS bằng cách tắt certificate verification.

Metrics xuất từ JVM cũng có thể đổi giữa Java versions; điều chỉnh dashboard/alert nếu metric name/label/behavior thay đổi.

### 4.3. PostgreSQL và S3 compatibility

Với PostgreSQL:

- Kiểm tra version vẫn được PostgreSQL support và tương thích Nexus target.
- Xác nhận database user là owner của database theo yêu cầu Sonatype.
- Xác nhận module pg_trgm có mặt.
- Kiểm tra database connectivity, TLS, pool, migration completion và query behavior.
- Không đưa pgpool/load balancing tới nhiều PostgreSQL writer vào topology nếu không được hỗ trợ.

Với S3-compatible blob store, Nexus 3.87+ sử dụng AWS SDK for Java 2.x. Kiểm tra vendor endpoint, signature/auth behavior, path-style/virtual-hosted style nếu cấu hình, multipart upload, bucket encryption, versioning, lifecycle và error response. Không mặc định mọi implementation tương thích AWS SDK v1 vẫn hoạt động nguyên trạng với v2.

## 5. Kiểm tra plugin sau nâng cấp

### 5.1. Phân loại plugin

| Loại | Ví dụ | Cách kiểm tra |
|---|---|---|
| Built-in capability | Thành phần đi kèm Nexus distribution | Xác nhận trong release notes và UI/API target |
| Sonatype-supported extension | Extension có support matrix/vendor support | Xác minh version, edition và license |
| Third-party community plugin | Plugin GitHub/Marketplace cộng đồng | Kiểm tra maintainer release, compatibility matrix, source/build và Nexus support policy |
| Custom plugin nội bộ | Plugin do tổ chức phát triển | Rebuild/test với API và Java runtime mới |

Sonatype nêu community plugins không được hỗ trợ chính thức; nhiều plugin không hoạt động với version Nexus mới hoặc chế độ PostgreSQL. Không coi plugin load thành công là bằng chứng tương thích.

### 5.2. Plugin inventory

Ghi:

- Plugin ID/name và version.
- Source/vendor và license.
- Nexus versions đã test.
- Java version/toolchain dùng để build.
- Nexus APIs/SPI/internal classes mà plugin phụ thuộc.
- Database mode và edition assumptions.
- Config, scheduled jobs, REST endpoints hoặc UI contributions do plugin thêm.
- Security privileges và data mà plugin truy cập.
- Owner, replacement plan và rollback method.

### 5.3. Kiểm tra plugin sau upgrade

1. Kiểm tra plugin directory/package và trạng thái load trong startup logs.
2. Kiểm tra plugin có xuất hiện trong UI/API theo tài liệu vendor.
3. Kiểm tra class loading, missing dependency, NoSuchMethodError, linkage error và Java module/runtime issues.
4. Kiểm tra repository format/provider behavior mà plugin mở rộng.
5. Kiểm tra task do plugin đăng ký và quyền chạy.
6. Kiểm tra endpoint/plugin API riêng, auth và response schema.
7. Chạy use case end-to-end với principal tối thiểu.
8. Kiểm tra log/metrics và resource overhead.

Không sửa jar/plugin binary trực tiếp trong Nexus installation directory để làm plugin load được. Nếu vendor không cung cấp build tương thích, disable/remove theo quy trình và thay bằng tính năng được hỗ trợ hoặc giải pháp ngoài.

### 5.4. Go/no-go với plugin

| Tình huống | Quyết định |
|---|---|
| Vendor xác nhận target Nexus/Java/DB và test pass | Cho phép tiếp tục |
| Plugin load nhưng chức năng chưa test | Chưa đủ bằng chứng |
| Plugin phụ thuộc API nội bộ đã thay đổi | Chặn cho đến khi rebuild/replace |
| Community plugin không tương thích PostgreSQL | Disable hoặc thay thế trước upgrade |
| Plugin không còn maintainer/security fixes | Lập kế hoạch loại bỏ |

## 6. Kiểm tra REST API contract

### 6.1. Lưu OpenAPI trước và sau nâng cấp

Trước nâng cấp, tải OpenAPI từ instance cũ:

~~~bash
curl --fail --silent --show-error \
  --output nexus-before-openapi.json \
  "https://repo.example.com/service/rest/swagger.json"
~~~

Sau upgrade, tải lại từ cùng public URL/context path:

~~~bash
curl --fail --silent --show-error \
  --output nexus-after-openapi.json \
  "https://repo.example.com/service/rest/swagger.json"
~~~

Ghi version/build/edition, timestamp và SHA-256 cho từng file. OpenAPI runtime là contract do chính target instance công bố. API Reference online có thể phản ánh phiên bản mới hơn.

### 6.2. Diff contract

Dùng OpenAPI diff tool hoặc parser đã được phê duyệt để so:

- Paths và HTTP methods được thêm/bỏ.
- OperationId, tags, summary và deprecated fields.
- Path/query/header parameters, required flag, type, enum và default.
- Request body, media type và required fields.
- Response status codes, schema và nullable/optional behavior.
- Security schemes và security requirements.
- Pagination/continuation token fields.
- Format-specific search/upload/download schemas.

Phân loại:

| Thay đổi | Rủi ro |
|---|---|
| Thêm endpoint độc lập | Thường additive, vẫn phải kiểm tra auth |
| Bỏ endpoint đang được consumer gọi | Breaking |
| Required field mới trong request | Có thể breaking với client cũ |
| Response field đổi type/enum | Có thể làm parser thất bại |
| Security scheme/privilege thay đổi | Có thể làm integration mất quyền |
| Pagination semantics đổi | Có thể làm inventory/backup script thiếu dữ liệu |
| URL/parser validation chặt hơn | Request malformed cũ có thể trả 400/404 |

Không chỉ diff JSON text; thứ tự fields hoặc generated operation IDs có thể đổi mà không ảnh hưởng contract. Phải diff semantic.

### 6.3. Test API consumers

Lập test mapping:

| Consumer | API sử dụng | Kiểm tra |
|---|---|---|
| CI inventory script | GET repositories/search/assets | Response schema, pagination, auth |
| Release automation | Upload/promote/tag | Request body, permissions, idempotency |
| Monitoring | Status/metrics | Path, privilege, metric labels |
| Cleanup automation | Policies/tasks | Criteria schema, task state/polling |
| Backup/DR tooling | Database/blob/task APIs nếu có | Contract, authentication, recovery evidence |
| Internal portal | Search/components/users | Field mapping và error handling |

### 6.4. Test auth và authorization riêng

Với mỗi API consumer:

1. Test credential hợp lệ.
2. Test token hết hạn/credential invalid.
3. Test principal thiếu quyền và xác nhận 403/denied phù hợp.
4. Kiểm tra role mapping, group membership và content selector.
5. Kiểm tra response không lộ data ngoài scope.
6. Kiểm tra token rotation mà không downtime pipeline.

Endpoint hiển thị trong Swagger/OpenAPI không đồng nghĩa principal được phép thực thi.

## 7. Kiểm tra API URL parsing và reverse proxy

Nexus 3.81.0 chuyển sang Jetty 12 và URL parsing chặt hơn. Request malformed từng hoạt động ở version cũ có thể trả 404 sau nâng cấp. Theo RFC 3986, dấu nháy kép trong query parameter cần percent-encode thành %22.

Ví dụ:

~~~text
?repository=maven-releases
?repository=%22maven-releases%22
~~~

Kiểm tra:

- Query parameters được URL encode đúng một lần.
- Không double-encode percent thành %25.
- Client không thêm dấu nháy không cần thiết.
- Context path và reverse proxy rewrite không mất /service/rest.
- Forwarded headers, scheme, host và base URL đúng.
- Request body size/timeouts phù hợp upload artifact.
- Redirect/download URL hoạt động qua public URL.
- Proxy/WAF không rewrite hoặc decode path ngoài ý muốn.

Sau upgrade, chạy lại test URL từ chính CI runner/network segment gọi production. Browser administrator thành công không chứng minh agent runner có cùng DNS, TLS hoặc route.

## 8. Kiểm tra Maven, Gradle và Java tooling

### 8.1. Maven

Test các luồng:

1. Resolve dependency từ Maven Group.
2. Resolve parent POM/BOM và plugin.
3. Download snapshot và release.
4. Publish snapshot vào Snapshot Hosted.
5. Publish release vào Release Hosted.
6. Kiểm tra POM, classifier, sources/javadoc và checksum nếu dùng.
7. Xác minh redeploy policy vẫn đúng.

Kiểm tra Maven settings.xml server ID khớp distributionManagement. Nếu Java runtime/truststore thay đổi, xác minh CA của Nexus và upstream repository.

### 8.2. Gradle

Test:

- Plugin resolution và dependency resolution.
- Maven publication và generated POM.
- Credentials provider/environment variables.
- Repository content filtering và metadata sources.
- Configuration cache/build cache nếu pipeline sử dụng.
- Task naming và behavior của publication.

Không dùng một project đơn giản để đại diện mọi multi-project build; chọn service/library thực tế có plugin và dependency nội bộ.

### 8.3. JDK truststore

Đối chiếu certificate chain dùng bởi:

- Java process Nexus.
- Maven/Gradle clients.
- Plugin/custom Java tools.
- Jenkins/GitHub self-hosted runners.

Nexus 3.87+ bundled Java 21 có thể dùng truststore mới. Đừng giả định CA import ở JRE cũ đã có trong runtime mới.

## 9. Kiểm tra npm, Python, NuGet và các package client

### 9.1. npm

- npm login/auth token format.
- .npmrc registry/group URL và scope routing.
- Install package từ hosted/group.
- Publish package tới hosted.
- Dist-tag/version behavior.
- Integrity metadata và package tarball.
- TLS CA/trust và proxy config.

### 9.2. Python/pip

- index-url/extra-index-url.
- Credential/token handling.
- Wheel/sdist download.
- Upload qua twine nếu dùng.
- Package version resolution và metadata.
- CA bundle/truststore.

### 9.3. NuGet

- nuget.config sources và credentials.
- Restore package và symbol package nếu dùng.
- Push/delete policy theo repository.
- TLS, API key/credential mapping.
- NuGet client/tool version trên runner.

Không chỉ kiểm tra GET package. Thực hiện cả restore và publish trong staging với artifact version test riêng để xác nhận write path.

## 10. Kiểm tra Docker/OCI và Helm

Container integration có nhiều điểm khác Maven:

- Registry hostname/port và connector mapping.
- Docker login/token realm/challenge headers.
- Docker v2 manifest và multi-architecture manifest list.
- Layer upload/download và Range requests.
- Tag/digest identity.
- OCI artifact/media types.
- Reverse proxy path/timeout/body buffering.
- containerd, Kubernetes imagePullSecrets và Helm OCI registry support.

### 10.1. Test matrix

| Client/flow | Test |
|---|---|
| Docker CLI | login, pull existing tag, push test tag, inspect digest |
| containerd/crictl | Pull image trong cluster/node runtime |
| Kubernetes | ImagePullSecret, rollout và image digest verification |
| Helm OCI | login, push chart, pull/install chart |
| BuildKit | Build/push multi-layer image và cache behavior |
| OCI client | Artifact media type/manifest compatibility nếu sử dụng |

Sau nâng cấp, kiểm tra connector/port mapping nếu dùng Docker connector riêng; registry URL và reverse proxy không nhất thiết giống Maven repository URL.

### 10.2. S3-compatible blob store

Nếu nâng lên 3.87+, kiểm thử upload/download/delete và multipart behavior với S3-compatible provider do AWS SDK v2 thay đổi. Test object store từ Nexus process context, không chỉ chạy CLI từ một máy khác. Theo dõi provider errors, authentication signature, timeout và throttling.

## 11. Identity, certificates và security integrations

Kiểm tra theo từng principal:

- Local user/password và User Token.
- Service account/token scope/expiry.
- LDAP bind, user/group search và LDAPS certificate.
- SAML metadata, IdP certificate, assertion audience/claims.
- OIDC issuer/JWKS, redirect URI, scopes và claim mapping.
- Anonymous access policy.
- Realm order và fallback behavior.
- Role/privilege mapping và content selectors.

### 11.1. Test theo role

| Principal | Read Hosted/Group | Publish Hosted | Admin API |
|---|---:|---:|---:|
| Consumer | Có | Không | Không |
| CI publisher | Theo nhu cầu | Chỉ repository được giao | Không |
| Auditor | Có, theo scope | Không | Read-only theo policy |
| Retention operator | Theo nhu cầu | Không | Cleanup/task scope được giao |
| Nexus administrator | Theo role | Có | Có |

Tái chạy negative tests để bảo đảm upgrade không vô tình mở rộng quyền. Không cấp nx-admin làm workaround cho lỗi auth.

## 12. Kiểm tra UI, task và monitoring integrations

Nexus có thể thay đổi UI navigation, task names, API fields hoặc metric labels:

- Kiểm tra One UI/Classic UI route mà operator runbook đang mô tả.
- Kiểm tra scheduled tasks tồn tại, enabled và lịch không bị đổi.
- Kiểm tra custom task/plugin được load và có privilege phù hợp.
- Kiểm tra Status API và writable status.
- Kiểm tra Metrics endpoint và quyền metrics-read.
- Kiểm tra Prometheus/JMX/Support ZIP ingestion nếu dùng.
- Kiểm tra alerts, dashboards và SLO queries sau Java/runtime change.

Đặc biệt, task hoặc repair workflow có thể thay đổi tên/semantics qua release. Automation dựa trên display name dễ hỏng; xác minh task type/ID và runtime API của target.

## 13. Bộ kiểm thử sau nâng cấp

### 13.1. Smoke test cấp service

~~~bash
curl --fail --silent --show-error \
  "https://repo.example.com/service/rest/v1/status"
~~~

Kiểm tra writable status theo policy:

~~~bash
curl --fail --silent --show-error \
  "https://repo.example.com/service/rest/v1/status/writable"
~~~

Status 200 chỉ chứng minh Nexus endpoint phản hồi; nó không thay thế test database, blob store hoặc client workflows.

### 13.2. Functional matrix

| Flow | Expected result | Evidence |
|---|---|---|
| Login/SSO | User xác thực đúng | Login event, principal identity |
| Browse repositories | Danh sách đúng scope | API/UI output |
| Maven resolve | Tải được dependency known-good | Build log |
| Maven publish | Test artifact xuất hiện trong Hosted | Component/asset record |
| npm install/publish | Install và publish thành công | npm output |
| Docker pull/push | Manifest/layers hoạt động | Digest và registry response |
| REST automation | Schema và authorization đúng | Contract test report |
| Proxy cache miss | Fetch upstream thành công | Proxy log/cache asset |
| TLS integrations | Trusted endpoint handshake | Certificate chain check |
| Monitoring | Metrics/status có dữ liệu | Dashboard/alert test |
| Backup task | Backup hoàn thành và restore test | Backup/restore record |

### 13.3. Contract test có thể tái chạy

Test nên có:

- Version/build ghi trong test result.
- Endpoint/operation và test identity.
- Request sanitized, không chứa credential.
- Expected status/schema/semantic behavior.
- Repository test riêng và artifact version không trùng production.
- Cleanup test data theo policy.
- Log, timestamp và correlation/request ID nếu có.

Không dùng API destructive hoặc upload vào release Hosted production để làm smoke test.

## 14. Canary rollout và tiêu chí go/no-go

Sau staging validation:

1. Chọn nhóm client/service ít rủi ro.
2. Trỏ canary sang upgraded Nexus hoặc node mới theo kiến trúc.
3. Chạy một lượt build/download/upload/search thực tế.
4. Theo dõi auth failures, 4xx/5xx, latency, DB/storage và proxy cache.
5. Mở rộng từng nhóm consumer.
6. Chỉ hoàn tất rollout sau khi P0/P1 integrations pass và owner xác nhận.

### 14.1. Go criteria

- Startup/health và database/blob store ổn định.
- Upgrade-required tasks hoàn tất.
- Plugin critical có compatibility evidence.
- API contract diff đã review và mọi consumer P0 pass.
- Auth/SSO/TLS/permissions pass.
- Maven/Gradle/npm/Docker/OCI flows trọng yếu pass.
- Backup/restore safety và rollback boundary đã xác nhận.
- Monitoring/alerts hoạt động.

### 14.2. No-go criteria

- Plugin P0 không load hoặc có hành vi sai.
- CI publish/resolve release production thất bại.
- Docker/Kubernetes không pull được image đang deploy.
- API consumer P0 nhận 401/403/404 hoặc parse schema sai.
- Truststore khiến upstream proxy/LDAP/SAML/S3 TLS thất bại.
- Search results sai sau upgrade nhưng repair/rebuild task chưa hoàn thành.
- Database/blob store có inconsistency hoặc backup recovery point chưa đảm bảo.
- Không có phương án rollback/recovery đã được thử.

## 15. Rollback và giới hạn downgrade

Rollback không đồng nghĩa thay binary bằng bản Nexus cũ. Upgrade có thể thay đổi database schema, H2 database format, index hoặc state không tương thích ngược.

Trước maintenance window:

- Chụp backup application-consistent theo runbook.
- Lưu Nexus install/version, config, DB, blob store và node identity.
- Ghi API/plugin inventory và OpenAPI trước upgrade.
- Có deployment package/container image cũ.
- Đặt rollback decision deadline và owner.
- Xác định có cần restore database/blob đồng bộ thay vì chỉ downgrade binary.

Nếu target version đã migrate DB:

1. Không khởi động binary cũ trực tiếp trên database đã upgrade nếu Sonatype không hỗ trợ đường downgrade đó.
2. Stop rollout và giữ evidence.
3. Restore database và blob store từ cùng pre-upgrade recovery point nếu cần quay lại state cũ.
4. Khôi phục config/node identity tương ứng.
5. Verify old Nexus health và integration smoke tests.
6. Ghi rõ dữ liệu phát sinh sau backup có thể mất theo RPO.

Nếu không thể rollback an toàn, cân nhắc forward fix trên target version theo vendor guidance. Không tự reverse schema hoặc sửa database bằng SQL thủ công.

## 16. Troubleshooting sau upgrade

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Plugin không load | Java/API incompatibility, missing dependency | Startup logs, plugin compatibility matrix, vendor build |
| Plugin load nhưng endpoint lỗi | Internal SPI/API behavior thay đổi | Contract test, logs và plugin source/vendor |
| REST client nhận 404 | Endpoint chưa có/đã bỏ, context path hoặc URL encoding | Runtime OpenAPI, reverse proxy mapping |
| REST client nhận 400 | Request schema hoặc URL parser nghiêm ngặt hơn | Parameter/body schema, RFC 3986 encoding |
| REST client nhận 401 | Credential/token/realm/trust issue | Principal, token, auth realm, client config |
| REST client nhận 403 | Effective privilege/content selector đổi | Role mapping và endpoint permission |
| Search result thiếu/sai | Upgrade threshold yêu cầu rebuild repository search | Chạy Repair - Rebuild repository search theo guidance |
| Maven/npm proxy TLS fail | Java truststore mới thiếu CA | Import/reconfigure CA cho runtime target |
| LDAP/SAML fail | Truststore hoặc endpoint certificate/metadata | Trust chain, IdP/LDAP config và clock |
| Docker pull fail | Connector/port/realm/manifest behavior | Registry challenge, proxy/ingress và client logs |
| S3 upload fail sau 3.87 | AWS SDK v2 không tương thích provider | S3-compatible API, signature, multipart và provider logs |
| PostgreSQL upgrade error | pg_trgm thiếu, DB owner không đúng hoặc version không support | PostgreSQL requirements và database logs |
| Workflow publish fail | Credential scope/server endpoint/policy | Client config, role, Hosted URL và deployment policy |
| Metrics dashboard mất series | Java/JVM metrics name/label thay đổi | So metrics before/after và update dashboard |

## 17. Bài thực hành: kiểm tra tương thích sau khi nâng Nexus

**Bối cảnh:** tổ chức nâng Nexus từ một bản 3.8x lên target 3.98.x self-hosted. Deployment dùng PostgreSQL, S3-compatible blob store, Maven/npm/Docker repositories, LDAP và hai community plugins. CI có GitHub Actions, Jenkins và một script Python gọi REST API.

### Nhiệm vụ A — inventory và upgrade thresholds

1. Ghi source/target version/build/edition và database type.
2. Xác định threshold phải vượt: 3.85 search rebuild, 3.87 Java 21/truststore/AWS SDK và các mốc khác theo đường nâng cấp.
3. Lập danh sách plugin, API consumers, client versions và owners.
4. Lưu OpenAPI trước upgrade và plugin inventory.
5. Đánh giá community plugin support và replacement plan.

### Nhiệm vụ B — staging upgrade

1. Restore backup vào staging theo cùng kiến trúc DB/blob.
2. Chạy upgrade procedure và required tasks.
3. Kiểm tra startup logs, database migration và blob store.
4. Reconfigure truststore/runtime CA nếu cần.
5. Xác minh PostgreSQL pg_trgm và S3-compatible storage.
6. Lưu OpenAPI sau upgrade và semantic diff.

### Nhiệm vụ C — integration validation

1. Test plugin load và chức năng quan trọng.
2. Test REST consumers theo endpoint/role.
3. Test Maven/Gradle resolve và publish.
4. Test npm install/publish.
5. Test Docker login/pull/push và Kubernetes pull.
6. Test LDAP/SSO/TLS, monitoring, backup và cleanup tasks.
7. Ghi test evidence và phân loại P0/P1/P2.

### Nhiệm vụ D — canary và go/no-go

1. Chuyển một nhóm CI consumer sang target.
2. Chạy build/release test và theo dõi latency/error/auth.
3. Xác nhận search rebuild hoàn tất.
4. Kiểm tra tất cả P0/P1 pass.
5. Diễn tập rollback bằng snapshot pre-upgrade trong staging.
6. Lập go/no-go report cho change authority.

### Kết quả cần nộp

| Bằng chứng | Nội dung |
|---|---|
| Compatibility inventory | Plugin/API/client/owner/criticality |
| Upgrade threshold matrix | Các migration step và mốc version |
| OpenAPI diff | Paths/schema/security changes |
| Plugin validation | Load status, function tests và support evidence |
| Client test report | Maven/Gradle/npm/Docker/REST |
| Identity/TLS report | LDAP/SSO/token/truststore |
| Canary report | Build, publish, latency và errors |
| Rollback rehearsal | Restore point, thời gian, test kết quả |
| Go/no-go decision | Owner, risks và exceptions |

**Tiêu chí đạt:** mọi integration critical được kiểm kê; plugin/API/client có compatibility evidence; P0/P1 tests pass trên staging/canary; breaking changes và upgrade tasks được xử lý; rollback đã diễn tập hoặc có forward recovery được phê duyệt.

## 18. Checklist production

- [ ] Source/target Nexus version, build, edition và database đã ghi.
- [ ] Đã đọc upgrade path và release notes của mọi threshold.
- [ ] Backup/restore point trước upgrade đã được xác minh.
- [ ] Inventory plugin/community plugin/custom extension có owner.
- [ ] Plugin P0/P1 có compatibility evidence hoặc replacement plan.
- [ ] Java runtime, bundled JVM và custom truststore đã được kiểm tra.
- [ ] PostgreSQL version, owner privilege và pg_trgm đã được xác minh.
- [ ] S3-compatible provider đã test với AWS SDK v2 nếu qua 3.87+.
- [ ] Required repair/rebuild search tasks đã hoàn tất.
- [ ] OpenAPI runtime trước/sau đã lưu và semantic diff được review.
- [ ] API consumer P0 đã chạy contract/authorization tests.
- [ ] URL parsing, reverse proxy và context path đã test từ CI network.
- [ ] Maven/Gradle/npm/Python/NuGet clients đã test theo phạm vi dùng.
- [ ] Docker/OCI/Helm/containerd/Kubernetes flows đã test nếu sử dụng.
- [ ] LDAP/SAML/OIDC/service tokens và TLS trust đã xác minh.
- [ ] Monitoring/metrics/task/backup/cleanup integrations hoạt động.
- [ ] Canary tests đạt với error rate/latency trong ngưỡng.
- [ ] Không còn P0/P1 blocker chưa được chấp thuận.
- [ ] Rollback boundary và data-loss/RPO được phê duyệt.
- [ ] Test logs, OpenAPI diff và go/no-go record đã lưu.

## 19. Tài liệu tham khảo chính thức

1. [Sonatype — Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html): quy trình nâng cấp self-hosted và known issue guidance.
2. [Sonatype — Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html): các threshold và bước nâng cấp bắt buộc.
3. [Sonatype — 2026 Self-Hosted Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html): release highlights, known issues và upgrade guidance.
4. [Sonatype — System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): Java, PostgreSQL, pg_trgm, storage và compatibility requirements.
5. [Sonatype — Upgrade Nexus Repository Java Version](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html): bundled Java 21 từ 3.87 và external JVM/truststore.
6. [Sonatype — Upgrading to 3.71.0 and Beyond](https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html): OrientDB/H2 migration và Java transition.
7. [Sonatype — Nexus Repository 3 Versions Status](https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html): supported/sunset versions và community plugin caveats.
8. [Sonatype — Upgrade from Nexus Repository 2](https://help.sonatype.com/en/upgrade-from-nexus-repository-2.html): Upgrade Wizard scope và restrictions.
9. [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): runtime operation/schema đối chiếu.
10. [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): semantic API contract model.

**Ghi nhớ:** UI khởi động được không chứng minh plugin, API hoặc CI clients tương thích. Lập inventory trước upgrade, đọc mọi upgrade threshold và known issues, lưu OpenAPI runtime trước/sau, kiểm tra Java/truststore, database và blob store, rồi chạy contract/functional tests cho từng integration P0/P1. Chỉ mở rộng traffic khi plugin, authentication, Maven/Gradle/npm/Docker/REST workflows và monitoring đã pass; giữ backup cùng rollback boundary có thể khôi phục, không downgrade binary tùy tiện sau database migration.
