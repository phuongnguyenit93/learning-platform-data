# Khôi phục ứng dụng bằng artifact đã phát hành và xác minh được

## 1. Mục tiêu và phạm vi

Khi một release gây lỗi production, đội vận hành cần đưa ứng dụng về trạng thái ổn định bằng artifact đã được phát hành, có định danh rõ ràng và có thể xác minh. Sonatype Nexus Repository lưu trữ, quản lý và phân phối artifact; pipeline triển khai chịu trách nhiệm chọn phiên bản, tải đúng asset, xác minh tính toàn vẹn/nguồn gốc và triển khai trở lại môi trường.

Bài học thuộc chương **Quản lý phát hành**, tập trung **khôi phục ứng dụng bằng artifact đã phát hành và xác minh được**. Nội dung mô tả quy trình phục hồi có thể kiểm toán từ release manifest, GAV hoặc Docker digest, kiểm tra checksum/signature/provenance, tải artifact từ Nexus, triển khai canary/rollback, xử lý database compatibility và xác minh dịch vụ sau khôi phục.

Sau bài học, bạn có thể:

1. Xác định release known-good từ metadata và bằng chứng production trước sự cố.
2. Chọn artifact đúng repository, coordinates, version, asset và digest.
3. Phân biệt checksum, cryptographic signature, provenance và manifest.
4. Tải component/asset từ Nexus qua URL repository hoặc REST API.
5. Khôi phục Maven, Docker và các package release theo format.
6. Kiểm tra tính tương thích của schema/database/config trước khi rollback binary.
7. Triển khai lại theo canary/blue-green hoặc rollback có kiểm soát.
8. Xác minh health, smoke tests, dependency và behavior sau deployment.
9. Ghi lại incident timeline, artifact identity và kết quả phục hồi.

> **Phạm vi:** Nexus Repository là nguồn artifact đã phát hành. Bài học giả định ứng dụng và hạ tầng triển khai có pipeline/Orchestrator riêng. Nexus không tự rollback ứng dụng production chỉ bằng việc chọn một component; cần phối hợp với Kubernetes, VM deployment, application server hoặc công cụ release của tổ chức.

## 2. Nguyên tắc phục hồi: chọn artifact đã biết là tốt

Không nên chọn phiên bản chỉ vì nó có số version thấp hơn hoặc là tag latest. Bản khôi phục phải có bằng chứng cho thấy đã từng được phê duyệt và hoạt động trong môi trường mục tiêu.

Nguồn bằng chứng có thể gồm:

- Release manifest được pipeline lưu cùng release.
- Git tag và commit source tương ứng.
- Build ID, workflow run và approval record.
- GAV/version, repository và đường dẫn asset trong Nexus.
- SHA-256 hoặc Docker image digest.
- Signature, SBOM và provenance attestation nếu tổ chức yêu cầu.
- Lịch sử deploy và health metrics của lần phát hành trước.

Chọn phiên bản gần nhất đã chạy ổn định, có thể tương thích với database và cấu hình hiện tại. Nếu release lỗi chỉ xảy ra ở một service, đánh giá phạm vi dependency trước khi rollback toàn bộ hệ thống.

### 2.1. Mô hình luồng khôi phục

~~~mermaid
flowchart TD
    A["Phát hiện incident / release lỗi"] --> B["Đóng băng rollout và ghi nhận trạng thái"]
    B --> C["Chọn release known-good từ manifest"]
    C --> D["Định danh artifact trong Nexus"]
    D --> E["Tải asset / image theo version hoặc digest"]
    E --> F["Kiểm tra checksum, signature, provenance"]
    F --> G{"Bằng chứng hợp lệ?"}
    G -->|Không| H["Dừng phục hồi, điều tra artifact/source"]
    G -->|Có| I["Kiểm tra DB/config/runtime compatibility"]
    I --> J["Deploy canary hoặc rollback theo runbook"]
    J --> K["Health + smoke + business tests"]
    K --> L{"Dịch vụ ổn định?"}
    L -->|Không| M["Rollback tiếp / chuyển traffic về bản an toàn"]
    L -->|Có| N["Mở traffic và theo dõi"]
    N --> O["Lưu evidence, timeline và post-incident review"]
~~~

### 2.2. Phân biệt các bằng chứng

| Bằng chứng | Câu hỏi được trả lời | Giới hạn |
|---|---|---|
| Version/GAV/tag | Đây là release nào? | Tên định danh có thể bị tái sử dụng nếu policy yếu |
| SHA-256 | Nội dung tải về có giống nội dung được hash không? | Cần nguồn hash đáng tin cậy |
| Docker digest | Manifest/image content được định danh nào? | Không tự chứng minh ai phát hành |
| Digital signature | Có khóa ký được tin cậy ký nội dung này không? | Cần quản lý trust/key/revocation |
| Provenance attestation | Artifact được build từ source/workflow nào? | Cần xác minh signer, identity và policy |
| SBOM | Artifact khai báo thành phần phụ thuộc nào? | Không tự chứng minh artifact an toàn |
| Release approval | Phiên bản đã được phép phát hành chưa? | Cần liên kết đúng artifact digest/version |

Checksum phát hiện thay đổi nội dung so với giá trị tham chiếu; signature/provenance tăng khả năng xác định nguồn phát hành. Không dùng checksum do cùng một kênh không tin cậy cung cấp làm bằng chứng duy nhất.

## 3. Chuẩn hóa release manifest trước khi có incident

Mỗi release nên tạo manifest bất biến và lưu cùng release record hoặc hệ thống quản lý triển khai. Ví dụ:

~~~yaml
release:
  service: orders-api
  environment: production
  version: 2.7.4
  source:
    repository: https://github.com/acme/orders-api
    commit: 7c3a91e7d9...
    tag: v2.7.4
  build:
    workflow: release.yml
    run_id: 18420571
    built_at: "2026-10-18T09:32:00Z"
  artifact:
    format: maven2
    repository: maven-releases
    group_id: com.acme.platform
    artifact_id: orders-api
    version: 2.7.4
    assets:
      - path: com/acme/platform/orders-api/2.7.4/orders-api-2.7.4.jar
        sha256: "REPLACE_WITH_REAL_SHA256"
      - path: com/acme/platform/orders-api/2.7.4/orders-api-2.7.4.pom
        sha256: "REPLACE_WITH_REAL_SHA256"
  verification:
    signature: "signature-or-attestation-reference"
    sbom: "sbom-reference"
  deployment:
    image_digest: null
    config_revision: "prod-config-9f17"
    database_schema: "orders-schema-42"
~~~

Đây là cấu trúc minh họa do tổ chức quản lý, không phải schema bắt buộc của Nexus. Không để placeholder REPLACE_WITH_REAL_SHA256 trong manifest production; phải thay bằng digest thực được pipeline tính tại thời điểm publish.

Manifest cần liên kết release identity với asset thực trong Nexus: repository name và format; component identity (Maven GAV, package name/version hoặc Docker image); asset path và checksum từng file; Docker manifest digest; source commit/tag, build run và build time; signature/SBOM/provenance reference; approval/change record và môi trường đã deploy; config revision và database schema compatibility.

Lưu manifest ở vị trí có retention phù hợp, backup độc lập với release đang deploy và bảo vệ quyền sửa/xóa.

## 4. Chọn artifact known-good từ lịch sử phát hành

### 4.1. Thu thập trạng thái trước incident

Trước khi thay đổi deployment, ghi service/pod/VM hiện tại và artifact version/digest đang chạy; release gần nhất và thời điểm bắt đầu lỗi; deployment ID, Git commit, configuration revision; database schema version và migration đã chạy; image tag/digest hoặc Maven coordinates; số instance, traffic routing, health/error rate; cùng thay đổi đồng thời ở secret, network, dependency và feature flags.

Không xóa deployment cũ hoặc release bị lỗi trước khi thu thập log/metrics và giữ bằng chứng phục vụ điều tra.

### 4.2. Chọn release

| Tiêu chí | Release đang lỗi | Candidate rollback |
|---|---|---|
| Version | 2.7.5 | 2.7.4 |
| Source commit | Commit mới | Commit đã deploy ổn định |
| Artifact identity | GAV/digest cụ thể | GAV/digest cụ thể |
| Production history | Phát hành gần đây | Đã chạy ổn định |
| DB schema | Có migration mới | Tương thích schema hiện tại? |
| Config | Revision mới | Có tương thích config đang dùng? |
| Verification | Checksum/signature | Checksum/signature/provenance có sẵn |
| Decision | Stop rollout | Chọn nếu đạt compatibility |

Candidate chỉ được chọn khi người vận hành xác minh đủ identity và điều kiện runtime. Không đoán tên version từ dashboard hoặc tag có thể thay đổi.

## 5. Định danh component và asset trong Nexus

Nexus phân biệt **component** và **asset**. Một component có thể gồm nhiều asset liên quan:

- Maven component có thể gồm POM, JAR, source JAR, javadoc và checksum/signature files cùng GAV.
- Docker component là manifest/tag; layers là blob được manifest tham chiếu.
- Raw component có thể tương ứng một file/object tùy format.

Vì vậy, chỉ tải JAR mà bỏ qua POM hoặc file metadata/signature có thể làm release không đầy đủ. Kiểm tra release manifest để biết tất cả asset bắt buộc.

### 5.1. Maven coordinates

~~~text
groupId    = com.acme.platform
artifactId = orders-api
version    = 2.7.4
packaging  = jar
~~~

Đường dẫn thường có cấu trúc:

~~~text
com/acme/platform/orders-api/2.7.4/orders-api-2.7.4.jar
com/acme/platform/orders-api/2.7.4/orders-api-2.7.4.pom
~~~

Kiểm tra classifier và extension nếu release có sources, javadoc, test fixtures hoặc signature. Không lấy nhầm snapshot cùng version base.

### 5.2. Docker image

Không chỉ ghi image tag. Tag là alias có thể thay đổi; digest định danh nội dung manifest:

~~~text
repo.example.com/docker-release/orders-api:2.7.4
repo.example.com/docker-release/orders-api@sha256:<manifest-digest>
~~~

Release record nên lưu cả tag để dễ đọc và digest để triển khai đúng nội dung. Nếu tag đã bị cập nhật, digest vẫn cho biết content cần khôi phục, miễn registry còn giữ manifest/layers tương ứng.

### 5.3. Kiểm tra search result

Search API có thể tìm component hoặc asset theo repository, group, name, version và format-specific fields. Kết quả asset gồm repository, path, download URL và checksum được Nexus cung cấp. Với một asset duy nhất, endpoint Search and Download Asset có thể redirect tới download URL của asset đó.

Các endpoint cần đối chiếu trong runtime OpenAPI của instance:

~~~text
GET /service/rest/v1/search
GET /service/rest/v1/search/assets
GET /service/rest/v1/search/assets/download
GET /service/rest/v1/components
GET /service/rest/v1/assets
GET /service/rest/v1/assets/{id}
GET /service/rest/v1/components/{id}
~~~

Không giả định tất cả endpoint hoặc query parameter giống nhau trên mọi build. Xem spec runtime trước khi automation.

## 6. Tải artifact từ Nexus

### 6.1. Tải qua repository URL

Đây là cách đơn giản cho known path:

~~~bash
NEXUS_BASE="https://repo.example.com"
REPOSITORY="maven-releases"
ASSET_PATH="com/acme/platform/orders-api/2.7.4/orders-api-2.7.4.jar"

curl --fail --location --silent --show-error \
  --connect-timeout 10 \
  --max-time 300 \
  --output orders-api-2.7.4.jar \
  "${NEXUS_BASE}/repository/${REPOSITORY}/${ASSET_PATH}"
~~~

Nếu repository yêu cầu authentication, cung cấp credential từ secret manager bằng cơ chế phù hợp. Không ghi username/password literal trong script, URL hoặc command log.

### 6.2. Tải asset qua REST Search API

Khi chỉ biết coordinates và muốn xác nhận asset, dùng Search API để thu hẹp kết quả. Ví dụ minh họa Maven:

~~~bash
curl --fail --silent --show-error --get \
  --user "$NEXUS_READ_USER:$NEXUS_READ_PASSWORD" \
  --data-urlencode "repository=maven-releases" \
  --data-urlencode "group=com.acme.platform" \
  --data-urlencode "name=orders-api" \
  --data-urlencode "version=2.7.4" \
  --data-urlencode "maven.extension=jar" \
  "https://repo.example.com/service/rest/v1/search/assets"
~~~

Đọc response và kiểm tra chỉ có đúng asset cần khôi phục. Không chọn item đầu tiên nếu search trả nhiều classifier/extension hoặc nhiều repository.

Có thể dùng Search and Download Asset nếu operation được công bố trong runtime spec và filter đảm bảo chỉ có một kết quả:

~~~bash
curl --fail --location --silent --show-error --get \
  --user "$NEXUS_READ_USER:$NEXUS_READ_PASSWORD" \
  --data-urlencode "repository=maven-releases" \
  --data-urlencode "group=com.acme.platform" \
  --data-urlencode "name=orders-api" \
  --data-urlencode "version=2.7.4" \
  --data-urlencode "maven.extension=jar" \
  "https://repo.example.com/service/rest/v1/search/assets/download" \
  --output orders-api-2.7.4.jar
~~~

Search and Download Asset chuyển hướng tới asset download URL. Dùng --location để curl theo redirect. Nếu filter match nhiều assets, endpoint không thể xác định duy nhất asset mong muốn; refine query.

### 6.3. Pagination khi inventory lớn

Assets API có thể trả từng trang và continuation token. Khi kiểm kê hoặc tìm asset trên repository lớn:

1. Gọi endpoint theo repository và filters.
2. Xử lý items trong trang hiện tại.
3. Lưu continuationToken.
4. Gọi trang kế tiếp theo đúng API contract.
5. Dừng khi token null/không còn.
6. Chống duplicate và ghi tổng số trang/items.

Không coi trang đầu là toàn bộ repository. Pagination default/behavior có thể khác theo endpoint và version.

## 7. Xác minh integrity và provenance trước deploy

### 7.1. Kiểm tra checksum

Tính checksum file tải về:

~~~bash
sha256sum orders-api-2.7.4.jar
~~~

So sánh với SHA-256 trong release manifest đã được lưu/approval. Nếu Nexus response cung cấp SHA-1 hoặc MD5, có thể dùng như thông tin bổ sung để phát hiện hỏng dữ liệu khi truyền, nhưng ưu tiên SHA-256 hoặc thuật toán mạnh hơn theo security policy.

Ví dụ kiểm tra file bằng manifest:

~~~bash
printf '%s  %s\n' "$EXPECTED_SHA256" "orders-api-2.7.4.jar" | sha256sum --check
~~~

Kết quả phải là OK. Nếu checksum không khớp, không deploy artifact đó; kiểm tra manifest, repository metadata và audit log; so sánh checksum từ independent release record/signature; mở incident integrity; không tự cập nhật expected checksum để làm test pass.

### 7.2. Verify digital signature

Nếu release có detached signature, verify bằng public key hoặc trust policy được quản lý ngoài artifact:

~~~bash
gpg --verify orders-api-2.7.4.jar.asc orders-api-2.7.4.jar
~~~

Xác minh fingerprint signer nằm trong trust store/key inventory được phê duyệt, thời hạn/revocation và ý nghĩa signature. Không tải public key cùng thư mục artifact rồi tin nó ngay mà không xác minh fingerprint độc lập.

### 7.3. Verify provenance và SBOM

Nếu tổ chức phát hành provenance/SBOM, kiểm tra subject digest trong attestation trùng SHA-256/image digest; xác minh signer/workflow identity và repository/source commit; kiểm tra build workflow nằm trong policy; đối chiếu Git tag và commit với release manifest; xem SBOM để đánh giá dependency/vulnerability liên quan incident.

Artifact có checksum đúng vẫn có thể được build từ source không đáng tin. Integrity và provenance trả lời hai câu hỏi khác nhau.

## 8. Khôi phục Maven release

Maven release gồm GAV và một hoặc nhiều assets. Quy trình:

1. Xác minh GAV từ release manifest.
2. Tìm component trong Release Hosted.
3. Liệt kê các assets của component.
4. Tải JAR/POM/classifier/signature cần thiết.
5. Kiểm tra checksum của từng asset.
6. Kiểm tra dependency/POM có resolve qua Maven Group.
7. Triển khai JAR hoặc dùng Maven/Gradle deployment pipeline để deploy app.

Nếu ứng dụng được đóng gói thành executable JAR:

~~~bash
java -jar orders-api-2.7.4.jar
~~~

Ví dụ này chỉ phù hợp khi ứng dụng được thiết kế chạy trực tiếp. Trong production, dùng service manager/container/orchestrator hiện hữu, config externalized, secret injection và health checks chuẩn.

### 8.1. Không chỉ khôi phục mỗi JAR

Maven component có thể có POM, sources, javadoc, signatures và các asset khác. Runtime cần đúng POM/dependency graph nếu build hoặc deploy phụ thuộc metadata. Lưu checksum từng asset và xác minh asset set không thiếu.

Không sửa POM release trong Nexus để workaround dependency. Nếu release metadata sai, xử lý bằng release mới hoặc quy trình correction có audit.

## 9. Khôi phục Docker image

Docker image được nhận diện bằng registry path và manifest digest:

1. Đọc image name, tag và digest từ deployment/release manifest.
2. Kiểm tra registry/repository còn manifest và layers.
3. Xác minh digest trước khi pull/deploy.
4. Pull bằng digest thay vì chỉ tag.
5. Deploy image digest đã chọn.
6. Chạy health/smoke checks trước khi chuyển traffic.

Ví dụ:

~~~bash
docker pull repo.example.com/docker-release/orders-api@sha256:REPLACE_WITH_DIGEST
~~~

Thay REPLACE_WITH_DIGEST bằng digest thực lấy từ manifest tin cậy. Không dùng placeholder trong lệnh production.

Nếu deployment chỉ cho phép tag, xác minh tag đang trỏ tới digest kỳ vọng trước khi dùng và khóa redeploy/mutable alias theo policy. Tag latest không phải bằng chứng release identity.

### 9.1. Image multi-architecture

Với manifest list/index nhiều architecture, xác minh digest của index và platform manifest tương ứng. Một digest index có thể tham chiếu manifest amd64/arm64. Đảm bảo runner/node target kéo đúng platform và các layer vẫn tồn tại trong registry.

Không xóa tag cũ hoặc chạy cleanup trong khi đang khôi phục; manifest/layer được dùng chung có thể ảnh hưởng nhiều image.

## 10. Database và backward compatibility

Rollback binary không đảm bảo rollback toàn bộ ứng dụng. Database migration có thể tiến về schema mà binary cũ không hiểu.

| Migration pattern | Khả năng rollback binary | Cách xử lý |
|---|---|---|
| Additive, backward-compatible | Thường có thể | Cũ và mới cùng đọc/ghi theo contract đã test |
| Expand-contract | Có thể trong giai đoạn expand | Chưa loại bỏ cột/API cũ trước khi hết rollback window |
| Destructive (drop/rename/change type) | Có thể không | Cần forward fix hoặc restore DB backup đã kiểm thử |
| Data transformation một chiều | Rủi ro cao | Có backup, reversible migration hoặc recovery plan |

### 10.1. Expand-contract

1. **Expand:** thêm cột/index/API mới mà vẫn giữ schema cũ.
2. Deploy phiên bản có thể đọc cả schema cũ và mới.
3. Chuyển traffic/ghi dữ liệu theo kế hoạch.
4. Xác minh không còn binary cũ phụ thuộc cấu trúc cũ.
5. **Contract:** chỉ xóa/đổi cấu trúc cũ sau rollback window.

Nếu release lỗi sau destructive migration, dừng và đánh giá DB backup/PITR. Không tự chạy migration ngược chưa được kiểm thử trên dữ liệu bản sao.

### 10.2. Cấu hình và secret

Artifact chỉ nên chứa executable/package đã build; environment-specific config và secrets được inject từ hệ thống quản lý cấu hình/secret manager.

Khi rollback, đồng bộ config revision phù hợp với binary cũ; feature flags và compatibility mode; secret/schema/API contract; runtime/JDK/base image và sidecar dependencies; network route, service discovery và message schema.

Không rollback secret/password về giá trị đã bị compromise chỉ vì release trước dùng giá trị đó.

## 11. Deployment rollback có kiểm soát

### 11.1. Stop the bleeding

1. Dừng rollout đang chạy.
2. Giữ lại deployment/pod/log/metrics và event gần nhất.
3. Tắt feature flag hoặc route lỗi nếu đây là cách giảm tác động ít rủi ro.
4. Xác định service và traffic bị ảnh hưởng.
5. Thông báo incident commander/owner theo runbook.

Không cùng lúc thay binary, config, DB và network nếu chưa hiểu nguyên nhân; thay đổi đồng thời sẽ làm mất khả năng xác định yếu tố khắc phục.

### 11.2. Canary hoặc blue-green

~~~mermaid
flowchart LR
    T["Verified artifact"] --> C["Deploy canary"]
    C --> H["Health + smoke + metrics"]
    H --> Q{"Pass?"}
    Q -->|No| R["Stop canary / retain current traffic"]
    Q -->|Yes| P["Progressive traffic shift"]
    P --> M["Monitor error rate and latency"]
    M --> F{"Stable?"}
    F -->|No| R
    F -->|Yes| A["Complete rollback"]
~~~

Khi blue-green khả thi, deploy artifact đã xác minh vào green environment, chạy test, rồi chuyển traffic. Giữ blue version để có đường quay lại nếu green không đạt.

### 11.3. Kubernetes ví dụ

Nếu release triển khai bằng Deployment và image identity đã kiểm chứng:

~~~bash
kubectl set image deployment/orders-api \
  orders-api=repo.example.com/docker-release/orders-api@sha256:EXPECTED_DIGEST

kubectl rollout status deployment/orders-api --timeout=180s
~~~

Lệnh là ví dụ; thay namespace, container name và digest thực tế. Trước khi chạy, xác minh cluster/context đúng, quyền RBAC và rollout strategy. Có thể dùng GitOps controller thay đổi manifest trong source of truth thay vì thay trực tiếp bằng kubectl.

Không coi kubectl rollout undo luôn chọn đúng artifact đã verify; nó phụ thuộc revision history và có thể trỏ tới tag mutable. So manifest image digest trước khi chấp nhận.

## 12. Xác minh sau khôi phục

Chỉ coi recovery hoàn tất sau khi bằng chứng vận hành đạt:

### 12.1. Health checks

- Process/pod ready và đủ replica.
- Dependency như database/cache/message broker reachable.
- Error rate và restart/crash rate trở lại ngưỡng.
- CPU/memory/latency không bất thường.
- Liveness/readiness endpoint phản hồi đúng.

### 12.2. Smoke tests

Kiểm thử luồng business quan trọng, không chỉ HTTP 200:

| Nhóm | Ví dụ |
|---|---|
| Authentication | Token/session hợp lệ, authorization đúng |
| Read path | Truy vấn dữ liệu hiện hữu |
| Write path | Tạo bản ghi test có thể cleanup |
| Integration | Gửi/nhận message, gọi downstream |
| Artifact dependency | Module/service tải đúng release dependency |
| Background jobs | Scheduler/consumer tiếp tục xử lý |
| Data integrity | Không mất/trùng dữ liệu vượt ngưỡng |

Không dùng thao tác có side effect production trong smoke test nếu không có dữ liệu/đường cleanup được chuẩn bị.

### 12.3. So khớp deployment identity

Sau deploy, lấy image digest hoặc application version từ runtime và đối chiếu recovery manifest. Lưu artifact version, digest/checksum và repository; deployment ID/environment/cluster; start time/rollout result/traffic-shift timestamps; health metrics trước/sau; smoke-test result và người xác minh.

Nếu runtime báo version đúng nhưng digest khác, không coi recovery pass.

## 13. Nếu artifact không còn trong Nexus

Có thể asset đã bị cleanup, xóa nhầm hoặc blob/database issue. Thực hiện:

1. Tìm kiếm theo coordinates/path/version và repository chính xác.
2. Kiểm tra release manifest, artifact retention và audit records.
3. Kiểm tra Hosted repository, không chỉ Group/Proxy.
4. Kiểm tra asset pagination và search filters.
5. Kiểm tra backup/restore của Nexus theo runbook riêng.
6. Tìm bản phát hành ở mirror/replica hoặc immutable registry backup được tổ chức phê duyệt.

Không lấy artifact từ cache local của developer hoặc CI runner làm nguồn thay thế mặc định. Chỉ dùng bản đó nếu có provenance độc lập, checksum/signature hợp lệ và approval incident.

Không ghi trực tiếp vào blob store filesystem hoặc tự sửa metadata database để đưa artifact trở lại. Thực hiện restore qua quy trình hỗ trợ bởi Nexus/backup system; kiểm tra consistency database/blob store sau phục hồi.

## 14. Troubleshooting recovery

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Search không thấy release | Sai repository/filter/version hoặc asset đã cleanup | Kiểm tra manifest, Hosted repository, pagination và audit |
| Search có nhiều asset cùng tên | Classifier/extension hoặc repository khác nhau | Chọn bằng coordinates + path + repository; không lấy item đầu |
| Download trả 401 | Credential thiếu/sai/hết hạn | Dùng read-only recovery principal hợp lệ |
| Download trả 403 | Thiếu read privilege | Cấp read/browse đúng repository scope |
| Download 404 | Sai path/context hoặc asset không tồn tại | Dùng downloadUrl từ Search/Assets API |
| SHA-256 mismatch | Tải nhầm file, artifact corruption hoặc manifest sai | Dừng deploy, điều tra nguồn checksum và asset |
| Signature invalid | Sai key, file thay đổi hoặc signature không tương ứng | Xác minh signer/fingerprint và lấy lại asset |
| Docker digest unavailable | Manifest/layer đã bị cleanup hoặc sai registry | Kiểm tra retention, replication và manifest inventory |
| Image tag đúng nhưng content sai | Tag mutable đã đổi digest | Pull/deploy theo digest được manifest xác minh |
| Maven dependency resolve fail | POM/assets thiếu hoặc Group membership/cache | Kiểm tra toàn component và repository member |
| App cũ không start sau rollback | JDK/runtime/config incompatibility | Khôi phục runtime/config compatible; xem startup logs |
| Binary cũ lỗi với database | Migration không backward-compatible | Forward fix hoặc restore DB theo approved recovery plan |
| Rollout healthy nhưng business flow fail | Chỉ kiểm tra liveness, chưa smoke business | Chạy integration/synthetic tests và giữ traffic hạn chế |
| Nexus Group không thấy artifact vừa publish | Group membership/order/cache hoặc wrong Hosted | Kiểm tra member, component path và cache metadata |

## 15. Bài thực hành: rollback release lỗi về artifact đã xác minh

**Bối cảnh:** orders-api version 2.7.5 vừa được deploy và phát sinh lỗi tăng mạnh. Release 2.7.4 đã chạy ổn định trước đó. Nexus có Maven Release Hosted và Docker Release Hosted. Hệ thống dùng PostgreSQL; bản 2.7.5 đã thêm migration schema additive.

### Nhiệm vụ A — xác định candidate

1. Dừng rollout 2.7.5 và ghi trạng thái hiện tại.
2. Tìm release manifest 2.7.4.
3. Đối chiếu Git tag, commit, GAV và image digest.
4. Kiểm tra 2.7.4 từng chạy ở production và có approval.
5. Xác nhận migration 2.7.5 là additive, giữ backward compatibility.

### Nhiệm vụ B — tải và xác minh

1. Tải JAR/POM hoặc image 2.7.4 từ Nexus Release Hosted.
2. Kiểm tra đúng repository/path/version.
3. Tính SHA-256 hoặc kiểm tra Docker digest.
4. Verify signature/provenance nếu release có.
5. Ghi lại bằng chứng và người xác minh.

### Nhiệm vụ C — triển khai

1. Kiểm tra config revision và runtime JDK/base image.
2. Deploy 2.7.4 vào canary/green environment.
3. Chạy health, smoke và business integration tests.
4. Chuyển traffic từng bước.
5. Theo dõi error rate, latency, saturation và database errors.
6. Giữ lại deployment 2.7.5/logs để phân tích nguyên nhân.

### Nhiệm vụ D — hoàn tất incident

1. Ghi version/digest thực tế sau rollback.
2. Ghi deployment start/finish và traffic shift.
3. Lưu checksum/signature evidence.
4. Kiểm tra không còn job tự động rollout lại 2.7.5.
5. Mở follow-up để xử lý release 2.7.5, test coverage và migration policy.

### Kết quả cần nộp

| Bằng chứng | Yêu cầu |
|---|---|
| Incident timeline | Phát hiện, stop rollout, rollback và phục hồi |
| Known-good manifest | Release 2.7.4 với source/build identity |
| Artifact evidence | Repository, GAV/tag, path và digest |
| Integrity evidence | SHA-256/signature/provenance verification |
| Compatibility review | DB/config/runtime tương thích |
| Deployment evidence | Canary/blue-green rollout và traffic shift |
| Validation | Health, smoke và business test pass |
| Audit | Người thực hiện, người phê duyệt và outcome |

**Tiêu chí đạt:** khôi phục đúng artifact đã từng được phát hành và có thể truy nguyên; checksum/digest hợp lệ; database/config tương thích; dịch vụ vượt health và business tests; deployment record phản ánh chính xác version thực tế.

## 16. Checklist production recovery

- [ ] Incident commander/owner và phạm vi dịch vụ đã xác định.
- [ ] Rollout mới đã dừng; trạng thái/log/metrics trước thay đổi được lưu.
- [ ] Known-good release được chọn từ manifest và lịch sử deploy.
- [ ] Version, GAV/path hoặc Docker digest được xác định chính xác.
- [ ] Repository là nguồn được phê duyệt và có retention phù hợp.
- [ ] Đã tải đầy đủ asset cần thiết của component.
- [ ] SHA-256 hoặc digest khớp manifest tin cậy.
- [ ] Signature/provenance được kiểm tra theo policy nếu có.
- [ ] SBOM/vulnerability impact được xem xét khi liên quan incident.
- [ ] Database migration backward compatibility đã được xác minh.
- [ ] Config revision, secrets và runtime tương thích artifact cũ.
- [ ] Backup/PITR được kiểm tra nếu DB rollback có thể cần.
- [ ] Deploy qua canary/blue-green hoặc runbook có kiểm soát.
- [ ] Health, smoke và business tests đạt.
- [ ] Runtime version/digest khớp recovery manifest.
- [ ] Traffic và metrics ổn định trong observation window.
- [ ] Release lỗi và evidence được giữ lại cho điều tra.
- [ ] Incident timeline, approval và recovery outcome đã ghi.
- [ ] Cleanup không xóa artifact/deployment cần cho rollback tiếp theo.

## 17. Tài liệu tham khảo chính thức

1. [Sonatype — Assets API](https://help.sonatype.com/en/assets-api.html): list asset, continuation token, download URL và checksum metadata.
2. [Sonatype — Components API](https://help.sonatype.com/en/components-api.html): component/asset identity và upload/component format behavior.
3. [Sonatype — Search API](https://help.sonatype.com/en/search-api.html): tìm components/assets và Search and Download Asset.
4. [Sonatype — Download Artifacts Using URI](https://help.sonatype.com/en/download-artifacts-using-uri.html): download trực tiếp qua repository-specific URI.
5. [Sonatype — How Components are Defined](https://help.sonatype.com/en/nexus-repository-component-definitions.html): component, asset, Maven GAV và Docker manifest/tag/layer.
6. [Sonatype — Repository Actions](https://help.sonatype.com/en/repository-actions.html): invalidate cache và rebuild search index; phân biệt cache với dữ liệu lưu trữ.
7. [Sonatype — API Reference](https://help.sonatype.com/en/api-reference.html): xác minh endpoint và schema của Nexus instance/build.
8. [SLSA — Provenance](https://slsa.dev/spec/v1.1/provenance): mô hình provenance và subject digest.
9. [NIST — Secure Software Development Framework (SSDF)](https://csrc.nist.gov/Projects/ssdf): quản lý phát hành phần mềm an toàn và bằng chứng quy trình.

**Ghi nhớ:** Khôi phục bắt đầu từ một release known-good có manifest, source/build identity và lịch sử triển khai. Tìm đúng component/asset trong Nexus, tải từ repository đã phê duyệt, xác minh checksum/digest và signature/provenance trước khi deploy. Kiểm tra database migration, configuration và runtime compatibility; triển khai qua canary/blue-green; xác minh health cùng business flows và đối chiếu digest/version đang chạy. Giữ lại evidence và release lỗi cho điều tra; không xóa hoặc ghi đè artifact để che sự cố.
