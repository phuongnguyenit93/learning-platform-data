# Bàn giao digest, cấu hình cần thiết và tiêu chí kiểm chứng cho bước triển khai

Trong chương **Đưa image vào quy trình tích hợp và phân phối liên tục**, bài học này giải thích hợp đồng bàn giao giữa pipeline build và bước triển khai. Pipeline build tạo và kiểm tra image; bước deploy nhận đúng artifact đã được xác định, cấu hình runtime cần thiết và bằng chứng để quyết định có được phép đưa artifact vào môi trường hay không. Một lần bàn giao tốt phải đủ thông tin để triển khai có thể lặp lại, kiểm chứng được và rollback về phiên bản đã biết.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Trong chuỗi phân phối container, digest xác định artifact; cấu hình mô tả cách chạy artifact trong một môi trường; tiêu chí kiểm chứng quyết định artifact và cấu hình có đáp ứng điều kiện phát hành hay không.

## 1. Hợp đồng bàn giao từ build sang deploy

Pipeline build và bước deploy có mục tiêu khác nhau:

- **Build pipeline** lấy source revision, build definition và dependency để tạo image; chạy test/scan; phát hành image cùng metadata và attestations.
- **Deploy step** nhận artifact đã phát hành, cấu hình dành cho môi trường đích và policy; xác minh các đầu vào; sau đó triển khai và kiểm tra ứng dụng đang chạy.

Không nên để deploy step tự đoán image mới nhất từ một tag mutable hoặc tự build lại một image khác. Nó cần nhận một bộ đầu vào cụ thể, có thể lưu lại và kiểm tra được.

Một hợp đồng bàn giao tối thiểu cần trả lời:

1. **Artifact nào?** Registry, repository và digest của image.
2. **Được tạo từ đâu?** Source repository, commit/revision, build run và builder identity.
3. **Đã kiểm chứng những gì?** Test results, vulnerability scan, SBOM, signature và provenance theo policy.
4. **Chạy như thế nào?** Runtime configuration, secret references, network, ports, mounts, resource limits và health/readiness settings.
5. **Triển khai ở đâu?** Environment, platform/architecture, namespace/project và deployment target.
6. **Điều kiện thành công là gì?** Các gate trước deploy, readiness, smoke test và ngưỡng quan sát sau deploy.
7. **Quay lui ra sao?** Digest, config version và migration/data compatibility của phiên bản trước.

```mermaid
flowchart LR
    SRC[Source revision] --> BUILD[Build pipeline]
    BUILD --> IMG[Image + digest]
    BUILD --> EVIDENCE[Tests / SBOM / provenance / signature]
    IMG --> HANDOFF[Release handoff manifest]
    EVIDENCE --> HANDOFF
    CFG[Environment config + secret references] --> HANDOFF
    HANDOFF --> VERIFY[Deploy preflight and policy gates]
    VERIFY -->|Pass| DEPLOY[Deploy exact digest]
    VERIFY -->|Fail| REJECT[Reject / hold release]
    DEPLOY --> RUNTIME[Health, readiness and smoke checks]
    RUNTIME -->|Pass| PROMOTE[Complete / promote]
    RUNTIME -->|Fail| ROLLBACK[Rollback or stop rollout]
```

## 2. Digest là định danh artifact cần triển khai

Image tag như `orders-api:1.5.0`, `stable` hoặc `latest` là tên tham chiếu. Registry có thể cập nhật tag để trỏ sang image khác. Nếu pipeline build hôm nay rồi deploy vào ngày mai chỉ bằng tag, deploy step có thể nhận nội dung khác với artifact đã được test.

Digest là hash của một đối tượng OCI cụ thể. Image có thể được tham chiếu theo dạng:

```text
registry.example.com/platform/orders-api@sha256:0123456789abcdef...
```

Chuỗi digest trong ví dụ là placeholder. Khi bàn giao thật, lấy digest từ kết quả push/build hoặc registry; không tự tạo digest từ tag.

### 2.1. Manifest digest và image index digest

Một image đơn platform thường được registry nhận diện bằng manifest digest. Image đa nền tảng có thể được phát hành dưới dạng OCI image index (hoặc Docker manifest list), trỏ đến manifest riêng cho từng platform như `linux/amd64` và `linux/arm64`.

Hợp đồng bàn giao cần ghi rõ digest được dùng là:

- Digest của OCI image index/multi-platform manifest; hoặc
- Digest của manifest cụ thể cho platform đích.

Khi deploy bằng index digest, runtime chọn manifest phù hợp với platform host. Khi policy yêu cầu xác minh theo platform manifest, cần đối chiếu digest con được chọn với attestation và policy tương ứng. Không thay index digest bằng một child manifest digest mà không ghi nhận rõ việc chọn platform.

### 2.2. Không nhầm image digest với image ID hoặc layer digest

| Giá trị | Vai trò trong bàn giao |
|---|---|
| Tag | Tên dễ đọc để tìm release; không phải định danh bất biến |
| Docker image ID | Thường định danh image configuration object trong local image store |
| Manifest digest | Định danh manifest của image/platform trên registry |
| Index digest | Định danh tập manifest cho nhiều platform |
| Layer digest | Định danh một filesystem blob, không đại diện toàn image |

Đối với deploy, dùng registry reference theo digest phù hợp với artifact đã được xác minh. Lưu cả tag để người vận hành dễ đọc, nhưng không dùng tag làm căn cứ duy nhất để quyết định artifact.

### 2.3. Kiểm tra digest trước khi deploy

Có thể inspect manifest/index:

```bash
docker buildx imagetools inspect registry.example.com/platform/orders-api:1.5.0
```

Sau khi xác định digest từ registry:

```bash
docker pull registry.example.com/platform/orders-api@sha256:0123456789abcdef...
```

Sau pull, ghi lại digest đã nhận và so sánh với digest trong release handoff. Nếu không khớp, dừng deploy và điều tra thay vì tự thay digest bằng giá trị mới nhất.

## 3. Nội dung của release handoff manifest

Release handoff manifest là một tài liệu có cấu trúc mô tả artifact, nguồn gốc, cấu hình và điều kiện triển khai. Tổ chức có thể dùng JSON, YAML, pipeline artifact hoặc một release record trong hệ thống quản lý phát hành. Không có một schema duy nhất bắt buộc cho mọi nền tảng; điều quan trọng là các trường cần thiết được định nghĩa rõ và có validation.

Một manifest có thể chứa các nhóm thông tin:

| Nhóm | Trường tiêu biểu | Mục đích |
|---|---|---|
| Artifact | Registry, repository, digest, media type | Chỉ rõ image cần deploy |
| Platform | OS, architecture, variant | Xác định image manifest tương thích |
| Source | Repository URI, commit ID, release ref | Truy vết source revision |
| Build | Build run ID, builder identity, build definition | Truy vết pipeline đã tạo image |
| Evidence | Signature, provenance, SBOM, scan report, test reports | Cung cấp bằng chứng cho policy gates |
| Runtime config | Config bundle/version, non-secret parameters | Mô tả cách chạy ở environment đích |
| Secrets | Secret references và version/rotation policy | Xác định credential cần cấp mà không gửi giá trị bí mật |
| Deployment | Target environment, ports, networks, mounts, resources | Xác định đích và runtime requirements |
| Validation | Readiness path, smoke tests, thresholds | Định nghĩa tiêu chí chấp nhận |
| Rollback | Previous digest, previous config version, migration notes | Hỗ trợ quay lui có kiểm soát |

### 3.1. Ví dụ manifest minh họa

```yaml
release:
  name: orders-api
  version: "1.5.0"
  artifact:
    image: registry.example.com/platform/orders-api
    digest: "sha256:0123456789abcdef..."
    reference: "registry.example.com/platform/orders-api@sha256:0123456789abcdef..."
    mediaType: "application/vnd.oci.image.index.v1+json"
    platforms:
      - "linux/amd64"
      - "linux/arm64"

  source:
    repository: "https://git.example.com/platform/orders-api"
    revision: "8f3a...c91d"
    releaseRef: "refs/tags/v1.5.0"

  build:
    runId: "build-18452"
    builderId: "https://ci.example.com/builders/container-release"
    buildDefinition: "pipelines/container-release.yml"

  evidence:
    signature: "required"
    provenance: "oci://registry.example.com/platform/orders-api-attestations"
    sbom: "oci://registry.example.com/platform/orders-api-sbom"
    testReport: "artifacts/test-results/orders-api.xml"
    vulnerabilityReport: "artifacts/security/orders-api.json"

  runtime:
    configVersion: "orders-api-prod-v12"
    environment:
      APP_PROFILE: "production"
      LOG_LEVEL: "INFO"
      DB_HOST: "orders-db.internal"
    secretRefs:
      - name: "orders-db-password"
        version: "current"
    ports:
      - "8080/tcp"
    resources:
      cpu: "1"
      memory: "768Mi"
    readinessPath: "/health/ready"

  deployment:
    environment: "production"
    platform: "linux/amd64"
    strategy: "rolling-or-blue-green"
    rollback:
      previousDigest: "sha256:fedcba9876543210..."
      previousConfigVersion: "orders-api-prod-v11"
```

Các giá trị digest, URI và tên version trong ví dụ chỉ minh họa cấu trúc, không phải artifact hoặc secret có thể sử dụng. Manifest thật cần được validate theo schema của tổ chức. Không đưa password, token, private key hoặc nội dung secret vào manifest; chỉ ghi reference đến secret provider và version/rotation metadata cần thiết.

## 4. Phân biệt artifact, runtime configuration và secret

Image nên chứa code, runtime và dependency cần thiết để chạy ứng dụng. Cấu hình phụ thuộc môi trường thường được cấp lúc deploy để cùng một image có thể chạy ở dev, staging và production.

### 4.1. Artifact bất biến

Artifact được xác định bằng digest và không nên bị sửa sau khi pipeline phát hành. Nếu cần đổi code, dependency hoặc file được đóng gói trong image, tạo artifact mới và digest mới.

### 4.2. Runtime configuration

Runtime configuration có thể gồm:

- Environment variables không nhạy cảm.
- Service endpoints, database host, feature flags và log level.
- Port, network, DNS alias và mount configuration.
- CPU/memory/PID limits và restart policy.
- User, capabilities, read-only filesystem và security options.
- Health check, readiness/liveness và shutdown grace period.
- Config bundle version hoặc reference đến cấu hình được quản lý.

Cần ghi rõ giá trị nào thuộc build-time và giá trị nào thuộc runtime. Không dùng Docker build `ARG` để truyền cấu hình môi trường production rồi kỳ vọng đổi được mà không build lại image.

### 4.3. Secret references

Secret như database password, API token, TLS private key và signing credential phải được cấp qua secret management mechanism. Handoff chỉ nên chứa tên/ID/version reference, quyền truy cập cần thiết và cách mount/inject.

Không đưa secret vào:

- Handoff manifest hoặc pipeline artifact công khai.
- Dockerfile `ARG`/`ENV` hoặc image layer.
- Build log, deployment log hoặc command line dễ bị ghi lại.
- Compose file được commit nếu giá trị là secret thật.

Deploy step cần xác nhận secret reference tồn tại, version được phép dùng và service identity có quyền đọc. Nếu secret bị rotate, cần biết container mới nhận version nào và ứng dụng có cần restart/reload để dùng credential mới hay không.

## 5. Bàn giao cấu hình theo từng môi trường

Cùng một image digest có thể được triển khai ở nhiều môi trường với cấu hình khác nhau. Handoff nên tách cấu hình chung khỏi cấu hình environment-specific và chỉ định version của từng bundle.

| Thành phần | Dev | Staging | Production |
|---|---|---|---|
| Image digest | Cùng digest được promote | Cùng digest | Cùng digest |
| Database endpoint | DB dev | DB staging | DB production |
| Secret reference | Secret dev | Secret staging | Secret production |
| Resource limits | Nhỏ theo lab | Gần production | Theo capacity/SLO |
| Ingress/hostnames | Nội bộ dev | Staging domain | Production domain |
| Feature flags | Có thể bật thử | Theo kịch bản test | Theo phê duyệt release |

Nếu môi trường cần một image khác nhau, pipeline phải tạo và kiểm chứng artifact tương ứng; không nên âm thầm thay image khi promote. Nguyên tắc phổ biến là build một lần, promote cùng digest, thay đổi runtime configuration theo environment.

### 5.1. Version hóa config bundle

Thay vì ghi “dùng config hiện tại”, handoff nên ghi một định danh version cụ thể, ví dụ `orders-api-prod-v12`. Điều này cho phép:

- Xác định cấu hình nào được dùng trong lần deploy.
- So sánh thay đổi giữa release trước và sau.
- Rollback config độc lập khi phù hợp.
- Điều tra config drift giữa các host/replica.

Nếu config bundle chứa secret, version reference có thể trỏ đến một secret provider; không cần đóng gói giá trị secret vào bundle văn bản.

### 5.2. Kiểm tra config trước khi deploy

Deploy preflight cần kiểm tra:

- Tất cả required keys đã được cấp.
- Giá trị có kiểu và định dạng hợp lệ.
- Endpoint/hostname thuộc environment đích.
- Port/network/mount không xung đột với host hoặc service khác.
- Secret references tồn tại và được cấp quyền.
- Config schema tương thích với image version.
- Không có secret plaintext hoặc cấu hình debug không được phép.

Không chỉ kiểm tra biến có tồn tại; cần validate range, URI, enum và mối liên hệ giữa các giá trị. Ví dụ `DB_HOST` có thể tồn tại nhưng trỏ nhầm sang database production từ một staging deployment.

## 6. Tiêu chí kiểm chứng trước khi deploy

Deploy step nên thực hiện các validation gates trước khi thay đổi workload. Mỗi gate cần có kết quả rõ ràng: pass, fail hoặc not applicable theo policy đã định nghĩa.

### 6.1. Artifact identity gate

- Image reference chứa digest hợp lệ.
- Digest có thể resolve từ registry được phép.
- Manifest/index có platform tương thích với target.
- Digest trong handoff khớp digest từ registry và pipeline output.
- Image không bị thay thế bằng tag khác trong quá trình promotion.

### 6.2. Authenticity và provenance gate

- Signature của image/attestation hợp lệ.
- Certificate identity hoặc signer thuộc trust policy.
- Provenance subject digest khớp image digest sẽ deploy.
- Source repository/revision và builder identity được cho phép.
- Build definition/workflow thuộc loại đã phê duyệt.
- Materials/base image/dependencies đáp ứng dependency policy.

Chữ ký hợp lệ không tự động chứng minh source an toàn. Verifier cần đọc predicate và áp dụng policy với repository, revision, builder, workflow và digest.

### 6.3. Security và quality gate

- Unit/integration/contract tests đạt yêu cầu.
- Vulnerability scan không có finding vượt ngưỡng policy.
- SBOM được tạo và có thể truy xuất nếu policy yêu cầu.
- License policy được đáp ứng.
- Image không chạy bằng quyền cao hơn yêu cầu; user/capabilities/security options phù hợp.
- Không có secret bị đóng gói trong image hoặc metadata.

Ngưỡng scan phải được version hóa hoặc ghi lại theo policy version và thời điểm scan. Một report cũ có thể không phản ánh vulnerability database mới nhất.

### 6.4. Runtime compatibility gate

- Target OS/architecture tương thích với image.
- Required ports, network, volume và mount paths được cấp.
- Resource requests/limits phù hợp capacity host.
- Secret/config references có sẵn.
- Database/schema migration tương thích.
- Health/readiness endpoint và shutdown behavior được định nghĩa.

### 6.5. Release policy gate

- Release được phê duyệt theo quy trình tổ chức.
- Target environment và rollout strategy đúng.
- Previous digest/config version được ghi nhận.
- Rollback criteria và người/role chịu trách nhiệm được xác định.
- Không có deployment khác đang thay đổi cùng target nếu hệ thống không hỗ trợ concurrency.

## 7. Tiêu chí kiểm chứng sau khi deploy

Pre-deploy gates xác nhận đầu vào có thể chấp nhận. Sau deploy, cần kiểm tra runtime thực tế:

1. Container/process đã khởi động.
2. Runtime đang chạy đúng image digest mong đợi.
3. Config version và secret references đúng environment.
4. Volume/network/port/security settings khớp manifest.
5. Readiness đạt trước khi nhận traffic.
6. Smoke test hoặc synthetic transaction thành công.
7. Error rate, latency và resource usage nằm trong ngưỡng.
8. Không có lỗi migration, dependency hoặc permission trong log.

Không coi container `Up` là bằng chứng deployment thành công. Một process có thể còn sống nhưng ứng dụng chưa ready hoặc dependency bắt buộc không truy cập được.

### 7.1. Readiness và smoke test

Ví dụ kiểm tra endpoint:

```bash
curl --fail --silent --show-error \
  --max-time 5 \
  https://orders.example.test/health/ready
```

Smoke test nên kiểm tra một luồng đại diện, không chỉ static health response. Với API xử lý đơn hàng, có thể dùng request kiểm thử có dữ liệu cô lập và xác minh kết quả. Tránh tạo giao dịch thật hoặc tác dụng phụ không thể đảo ngược trong probe.

### 7.2. Xác minh digest runtime

Sau khi container được tạo, kiểm tra image reference/config runtime:

```bash
docker inspect orders-api --format '{{.Config.Image}}'
docker inspect orders-api --format '{{.Image}}'
```

`.Config.Image` thể hiện reference được dùng lúc create; `.Image` là image ID trong local store. Để xác nhận registry artifact, đối chiếu digest đã resolve/pull và metadata image với release handoff. Không so sánh image ID local với registry manifest digest như thể chúng luôn là cùng loại định danh.

### 7.3. Theo dõi sau rollout

Trong cửa sổ quan sát, theo dõi:

- Tỷ lệ request 5xx và timeout.
- Latency p50/p95/p99.
- Readiness transition và restart count.
- CPU, memory, OOM events và disk usage.
- Database connection errors, queue lag và dependency health.
- Log lỗi ứng dụng và reverse proxy.

Ngưỡng thành công cần được xác định trước release. Nếu không có ngưỡng, quyết định giữ hay rollback dễ phụ thuộc cảm tính.

## 8. Promotion cùng digest qua các môi trường

Build một lần và promote cùng digest giúp giảm nguy cơ mỗi môi trường chạy một artifact khác nhau dù cùng version label.

```mermaid
flowchart LR
    BUILD[Build once] --> DIGEST[Immutable image digest]
    DIGEST --> DEV[Deploy dev]
    DEV -->|Gates pass| STAGE[Deploy staging]
    STAGE -->|Gates pass| PROD[Deploy production]
    DEV -. same digest .-> STAGE
    STAGE -. same digest .-> PROD
```

Ở mỗi môi trường, pipeline deploy dùng cùng image digest nhưng nhận config/secret references riêng. Có thể chạy thêm smoke test hoặc approval gate trước khi promotion tiếp theo.

Không rebuild image khi chuyển từ staging sang production chỉ để nhúng URL hoặc secret production. Hãy cung cấp runtime configuration. Nếu cần thay code hoặc dependency, đó là artifact mới và cần quay lại build/test/sign/attest.

### 8.1. Promotion record

Ghi lại:

- Digest đã deploy ở từng environment.
- Config bundle version.
- Release manifest version.
- Deployment run ID và thời điểm.
- Gate results và approval identity.
- Runtime verification result.
- Previous digest/config để rollback.

Record này tạo chuỗi truy vết từ artifact build đến từng môi trường đang chạy.

## 9. Rollback contract

Rollback cần đủ thông tin để tái tạo trạng thái đã biết:

- Previous image digest và registry reference.
- Previous runtime config version.
- Secret reference/version phù hợp hoặc quy trình cấp lại secret.
- Database/schema version và khả năng tương thích ngược.
- Migration state và backup/restore instructions nếu cần.
- Previous deployment manifest và routing settings.

Rollback không đơn giản chỉ là đặt tag về `latest` hoặc chạy lại container cũ. Nếu release mới đã thay đổi schema, dữ liệu hoặc message format, phiên bản cũ có thể không tương thích.

### 9.1. Rollback trigger

Ví dụ điều kiện rollback:

- Readiness không đạt trong startup deadline.
- Smoke test thất bại.
- Error rate vượt threshold trong cửa sổ quan sát.
- Latency p95/p99 vượt SLO.
- OOM/restart loop xuất hiện.
- Dependency connection hoặc business transaction thất bại.
- Runtime digest/config không khớp handoff.

Các ngưỡng và cửa sổ cần được xác định theo service. Không đặt một con số chung cho mọi workload.

### 9.2. Rollback và dữ liệu

Nếu migration là backward-compatible, có thể quay lại image/config trước. Nếu migration phá vỡ tương thích, cần forward-fix hoặc restore dữ liệu theo runbook đã kiểm thử. Handoff phải chỉ rõ migration có rollback được không và có cần backup/snapshot trước deploy không.

## 10. Ví dụ pipeline build phát hành handoff artifact

Một pipeline khái niệm có thể thực hiện:

```text
checkout approved commit
        |
run tests and policy checks
        |
build container image
        |
push image to registry
        |
capture immutable digest
        |
generate SBOM and provenance
        |
sign image / attestations
        |
validate evidence and release policy
        |
publish release handoff manifest
        |
deploy step consumes manifest
```

Ví dụ lệnh Buildx tạo image và metadata:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/platform/orders-api:1.5.0 \
  --push \
  --provenance=mode=max \
  --sbom=true \
  --metadata-file build-metadata.json \
  .
```

Pipeline đọc digest từ metadata/build output, lưu report test/scan, xác minh signature và provenance, sau đó phát hành handoff manifest. Deploy step chỉ tiêu thụ manifest đã publish và kiểm tra lại digest/evidence theo policy; không tự thay bằng tag khác.

## 11. Ví dụ deploy step tiêu thụ handoff

Một deploy script có thể thực hiện các bước khái niệm:

```bash
set -euo pipefail

IMAGE_REF="registry.example.com/platform/orders-api@sha256:0123456789abcdef..."
CONFIG_VERSION="orders-api-prod-v12"

# 1. Validate release manifest and target environment.
# 2. Verify image signature and provenance against policy.
# 3. Confirm required secret references are available.
# 4. Pull the exact digest, never resolve a mutable tag again.
docker pull "$IMAGE_REF"

# 5. Render/validate runtime configuration without printing secrets.
# 6. Apply deployment using the selected rollout strategy.
# 7. Verify runtime digest, readiness and smoke tests.
```

Các comment là vị trí cho policy/deployment tooling của tổ chức, không phải lệnh xác minh hoàn chỉnh. `IMAGE_REF` cần được lấy từ manifest đã validate, không hard-code placeholder. Không echo secret hoặc dump toàn bộ environment vào log.

## 12. Ví dụ Compose sử dụng digest và runtime configuration

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api@sha256:0123456789abcdef...
    restart: unless-stopped
    environment:
      APP_PROFILE: production
      LOG_LEVEL: INFO
      DB_HOST: orders-db.internal
    secrets:
      - db_password
    ports:
      - "127.0.0.1:8080:8080"
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://127.0.0.1:8080/health/ready"]
      interval: 15s
      timeout: 3s
      retries: 3
      start_period: 30s

secrets:
  db_password:
    file: ./secrets/db_password
```

Digest là placeholder. File secret trong ví dụ chỉ phù hợp với môi trường local/lab được bảo vệ; production nên dùng secret provider hoặc cơ chế quản lý credential của nền tảng. Compose secret mount không tự mã hóa hoặc quản lý vòng đời mọi loại secret theo cùng một cách trên tất cả nền tảng.

Handoff cần đảm bảo file/secret reference có mặt ở deploy target, quyền truy cập đúng và không bị commit vào source repository. Cũng cần xác minh image có `curl` nếu dùng health check này; nếu image tối giản không có, chọn probe binary/endpoint phù hợp.

## 13. Những gì không nên đưa vào handoff

Không đưa dữ liệu không cần thiết hoặc nhạy cảm vào release manifest:

- Password, API token, private key hoặc certificate private.
- Toàn bộ environment dump có thể chứa secret.
- Credential của registry hoặc CI runner.
- Dữ liệu production hoặc bản ghi người dùng.
- Nội dung log chưa lọc có thể chứa request body/authorization header.
- Giá trị runtime được phép thay đổi nhưng không có owner/version.

Chỉ đưa reference, metadata và bằng chứng tối thiểu để deploy step truy xuất thông tin qua hệ thống có kiểm soát. Nếu artifact chứa secret do build nhúng nhầm, phải xử lý như sự cố supply chain: thu hồi/rotate secret, tạo image mới và xác minh artifact cũ không còn được deploy.

## 14. Lỗi thường gặp trong bàn giao

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Deploy dùng image khác với image đã test | Dùng mutable tag và tag bị cập nhật sau build | Bàn giao và deploy theo digest |
| Digest trong manifest không resolve | Sai registry/repository, digest bị thiếu hoặc artifact đã bị xóa | Đối chiếu build output, registry retention và manifest |
| Digest index không có platform đích | Image không được build cho architecture/OS của host | Build/publish platform cần thiết hoặc chọn target tương thích |
| Signature hợp lệ nhưng release bị từ chối | Signer identity không thuộc trust policy | Xác minh certificate identity/issuer và workflow allowlist |
| Provenance subject khác digest deploy | Attestation gắn với artifact/index/platform khác | Kiểm tra đúng subject digest và platform selection |
| Deploy thiếu biến cấu hình | Handoff không liệt kê required runtime keys | Version hóa config schema và validate required fields |
| Secret không được mount | Reference sai, version không tồn tại hoặc identity thiếu quyền | Kiểm tra secret provider, ACL và version reference |
| Staging chạy được nhưng production lỗi | Config/environment hoặc dependency khác nhau | So sánh config version, endpoint, secret reference và runtime constraints |
| Runtime không đạt readiness | Dependency, port, mount hoặc config sai | Kiểm tra readiness, log, dependency và inspect runtime |
| Rollback không hoạt động | Không lưu previous digest/config hoặc schema không tương thích | Ghi rollback contract và kiểm thử restore/migration plan |
| Artifact bị xóa trước khi rollback | Registry retention không giữ digest đã deploy | Thiết lập retention cho release đang dùng và rollback window |
| Manifest chứa secret | Pipeline đưa giá trị nhạy cảm vào metadata | Xoay vòng secret, loại khỏi manifest và dùng secret references |

## 15. Checklist bàn giao build → deploy

**Artifact**

- Registry/repository chính xác.
- Image reference dùng digest, không chỉ tag.
- Ghi rõ index hay platform manifest digest.
- Platform/architecture tương thích với target.
- Artifact còn được lưu trong registry theo retention policy.

**Nguồn gốc và bằng chứng**

- Source repository và commit/revision.
- Build run ID, builder identity và build definition.
- Signature và signer identity theo trust policy.
- Provenance subject khớp digest.
- SBOM, test report và vulnerability report có thể truy xuất.
- Policy version và kết quả gate được ghi lại.

**Runtime configuration**

- Config bundle/version cụ thể cho environment.
- Required environment keys và schema.
- Secret references/version, không có secret plaintext.
- Ports, networks, mounts, resource limits và security settings.
- Health/readiness và shutdown behavior.
- Database/schema migration compatibility.

**Deployment và rollback**

- Target environment/platform rõ ràng.
- Rollout strategy và approval requirements.
- Post-deploy smoke test, readiness và metric thresholds.
- Previous digest/config version.
- Rollback trigger và data recovery plan.
- Deployment run ID và audit record.

## 16. Thực hành: tạo release handoff có thể kiểm chứng

Thực hiện trong repository/registry lab được phép, không dùng secret production.

### 16.1. Xác định source revision

```bash
git status --short
git rev-parse HEAD
git remote get-url origin
```

Ghi repository URI và commit ID. Xác nhận build context không chứa file local ngoài dự kiến.

### 16.2. Build/push image và lấy digest

```bash
docker buildx build \
  --tag registry.example.com/lab/orders-api:1.5.0 \
  --push \
  --provenance=mode=max \
  --sbom=true \
  --metadata-file build-metadata.json \
  .
```

Đọc digest từ build metadata hoặc registry inspect. Ghi rõ platform/index digest được chọn.

### 16.3. Tập hợp evidence

Thu thập test report, vulnerability scan report, SBOM, provenance và signature. Xác minh chữ ký, signer identity, provenance subject và source revision theo policy của lab.

### 16.4. Tạo handoff manifest

Tạo một manifest có artifact digest, source/build metadata, evidence references, config version, secret references, target environment, readiness check và previous digest. Validate manifest theo schema đã định nghĩa.

### 16.5. Chạy deploy preflight

Kiểm tra registry access, digest availability, platform compatibility, signature/provenance, config keys, secret permissions, port/network/volume và resource capacity. Nếu một gate bắt buộc fail, giữ release ở trạng thái rejected/hold; không thay digest bằng tag mới nhất để tiếp tục.

### 16.6. Deploy và xác minh

Pull đúng digest, triển khai với runtime config của lab, xác minh runtime image, readiness và smoke test. Ghi lại digest/config version thực tế cùng kết quả kiểm tra.

### 16.7. Thử rollback

Dùng previous digest/config version trong handoff để quay lại phiên bản trước. Xác minh data/schema compatibility và giữ lại evidence của lần deploy thất bại để điều tra.

## 17. Nguyên tắc vận hành

- Build pipeline phát hành artifact và bằng chứng; deploy step tiêu thụ đúng artifact đã phát hành.
- Dùng digest bất biến làm định danh triển khai; lưu tag như metadata dễ đọc.
- Ghi rõ index digest hay platform manifest digest.
- Promote cùng digest qua các môi trường; cung cấp runtime config riêng theo environment.
- Version hóa config bundle và schema; ghi secret references thay cho secret values.
- Xác minh signature, identity, provenance subject, source revision và builder theo policy.
- Kiểm tra SBOM, vulnerability report, test evidence và policy version.
- Kiểm tra platform, resource, ports, network, mounts, health/readiness và migration compatibility.
- Không deploy nếu digest/evidence/config không khớp release manifest.
- Sau deploy, xác minh runtime digest, config version, readiness, smoke test và metric.
- Lưu previous digest/config, registry retention và data rollback plan.
- Ghi audit record đủ để truy vết từ source commit đến environment đang chạy.

## 18. Kết luận

Bàn giao từ build sang deploy cần một hợp đồng rõ ràng gồm image digest, nguồn gốc build, bằng chứng xác minh, runtime configuration, secret references, target environment, tiêu chí chấp nhận và thông tin rollback. Digest xác định chính xác artifact; cấu hình mô tả cách chạy artifact trong môi trường cụ thể; các gate xác minh rằng artifact và cấu hình đáp ứng policy trước khi thay đổi workload.

Khi pipeline build một lần rồi promote cùng digest, đồng thời version hóa cấu hình theo từng môi trường, tổ chức có thể truy vết và tái lập release tốt hơn. Deploy step cần xác minh lại digest, signature/provenance, platform, secret/config availability và runtime readiness. Chỉ hoàn tất release khi image đang chạy, cấu hình thực tế và kết quả kiểm chứng đều khớp với handoff đã được phê duyệt.
