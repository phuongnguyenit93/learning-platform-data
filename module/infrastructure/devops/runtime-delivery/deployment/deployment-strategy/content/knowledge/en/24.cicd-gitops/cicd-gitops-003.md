# Chuyển cùng artifact đã kiểm chứng giữa các môi trường

Một bản phát hành an toàn cần bảo đảm artifact được kiểm thử ở môi trường trước chính là artifact được triển khai ở môi trường sau. Nếu CI build một image cho Dev, build lại từ cùng source cho Staging rồi build thêm lần nữa cho Production, ba môi trường có thể chạy các binary khác nhau dù cùng ghi một Git commit. Khác biệt từ dependency resolution, build argument, base image, timestamp, toolchain hoặc network có thể khiến lỗi chỉ xuất hiện sau khi promote.

Nguyên tắc cốt lõi là **build một lần, kiểm chứng artifact, rồi promote chính artifact đó**. CI tạo artifact bất biến và gắn identity có thể xác minh; các bước test, security scan và quality gate tạo bằng chứng cho identity đó; CD/GitOps chỉ thay đổi trạng thái triển khai theo môi trường, không âm thầm build lại binary. Cấu hình môi trường, secret và policy có thể khác nhau, nhưng phải được quản lý rõ ràng và liên kết với release record.

Bài học đặt nguyên tắc này trong quy trình CI/CD và GitOps cho Kubernetes hoặc cloud. Nội dung áp dụng cho container image, package, Helm chart và các artifact triển khai liên quan; đồng thời chỉ ra cách xử lý cấu hình, migration, approval, rollback và audit khi cùng một release đi qua Dev, Staging và Production.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao cần build một lần và promote cùng artifact qua các môi trường.
2. Phân biệt source commit, build, package version, image tag, digest và deployment revision.
3. Thiết kế CI tạo artifact bất biến cùng test report, SBOM, provenance và chữ ký.
4. Kiểm tra artifact trước khi promote bằng policy, scan và attestation.
5. Tách binary/artifact khỏi cấu hình, secret và tham số riêng từng môi trường.
6. Dùng GitOps để thay đổi desired state có review và audit.
7. Đảm bảo Dev, Staging và Production đủ tương đồng để kết quả kiểm thử có ý nghĩa.
8. Thiết kế promotion gate, approval, rollback và quy trình xử lý khi artifact bị thu hồi.

## 1. Build once, promote many

### 1.1. Vấn đề khi build lại ở mỗi môi trường

Giả sử cùng source commit `abc123` được build ba lần:

| Môi trường | Cách làm | Rủi ro |
| --- | --- | --- |
| Dev | CI build image `orders-api:dev` | Dependency hoặc base image có thể khác lần build sau |
| Staging | Build lại từ commit `abc123` thành `orders-api:staging` | Binary không nhất thiết giống Dev dù source giống nhau |
| Production | Build lần nữa thành `orders-api:prod` | Artifact chưa từng được kiểm thử đúng identity có thể chạy production |

Source commit giống nhau không chứng minh binary giống nhau. Build có thể phụ thuộc vào package registry thay đổi, base image tag mutable, compiler/toolchain, build timestamp, generated code, environment variable, network download hoặc script không deterministic. Một lỗi build chỉ xuất hiện ở Production có thể không tái hiện được trên artifact đã test ở Staging.

### 1.2. Quy trình build một lần

Một pipeline tốt có thể thực hiện:

1. Lấy source tại commit bất biến.
2. Build artifact trong môi trường build được kiểm soát.
3. Tạo image/package và tính digest/checksum.
4. Chạy unit, integration, contract, security và performance test phù hợp.
5. Tạo SBOM, provenance và chữ ký/attestation.
6. Lưu artifact vào registry/repository có quyền và retention phù hợp.
7. Promote đúng digest đã kiểm chứng sang Staging rồi Production.
8. Thay cấu hình môi trường và desired state theo review, không build lại binary.

```mermaid
flowchart TD
    A[Source commit bất biến] --> B[CI build một lần]
    B --> C[Artifact + digest]
    C --> D[Tests, scans, SBOM, provenance, signature]
    D --> E{Artifact policy pass?}
    E -- Không --> F[Reject / quarantine]
    E -- Có --> G[Deploy Dev bằng cùng digest]
    G --> H[Smoke và integration gate]
    H --> I[Promote cùng digest lên Staging]
    I --> J[Acceptance / security / performance gate]
    J --> K[Approval + GitOps change]
    K --> L[Promote cùng digest lên Production]
    L --> M[Observe SLO và business checks]
```

### 1.3. “Cùng artifact” có nghĩa gì?

Với container image, identity mạnh là OCI image digest, ví dụ:

```text
registry.example.com/commerce/orders-api@sha256:0123456789abcdef...
```

Digest xác định nội dung manifest/image theo chuẩn registry; tag như `2.8.1`, `staging` hoặc `latest` chỉ là tên tham chiếu có thể bị thay đổi nếu registry cho phép. Tag hữu ích cho con người nhưng không nên là căn cứ duy nhất để xác định artifact production.

Với image đa kiến trúc, digest được promote có thể là OCI image index trỏ tới manifest riêng cho từng platform. Node `linux/amd64` và `linux/arm64` có thể chạy child manifest digest khác nhau dù cùng được tham chiếu bởi một index digest đã kiểm chứng. Khi đối chiếu, ghi declared index digest trong release record và xác minh platform manifest/imageID thuộc index đó; không mặc định chuỗi `imageID` phải giống hệt giữa mọi kiến trúc.

Với package, dùng package version bất biến và checksum. Với Helm chart, dùng chart package/version cùng checksum hoặc OCI digest. Với binary, lưu checksum và build metadata. Với static frontend, lưu bundle artifact và manifest/hash của các file. Mỗi loại artifact cần identity phù hợp với định dạng phân phối.

### 1.4. Artifact và deployment configuration là hai thứ khác nhau

Promote cùng artifact không có nghĩa mọi giá trị cấu hình phải giống nhau. Ví dụ:

- Dev dùng endpoint database Dev; Production dùng endpoint database Production.
- Staging dùng payment sandbox; Production dùng payment provider thật.
- Replica count, resource request/limit và autoscaling khác theo capacity.
- Secret, certificate và identity binding riêng từng môi trường.
- Feature flag có thể bật theo cohort hoặc môi trường.

Các khác biệt này phải được quản lý như deployment configuration có version, review và audit. Không nhúng secret hoặc URL môi trường vào binary để buộc phải build lại image cho từng nơi.

## 2. Phân biệt source, build, artifact và deployment

### 2.1. Các identity cần theo dõi

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Source revision | Trạng thái source code đã commit | Git SHA `abc123...` |
| Build ID | Một lần thực thi pipeline build | `build-2026-0421` |
| Artifact version | Tên/version dễ đọc | `orders-api:2.8.1` |
| Artifact digest | Identity nội dung bất biến | `sha256:...` |
| Provenance | Bằng chứng artifact được tạo từ source/build nào | Builder, source, parameters, timestamp |
| SBOM | Danh mục component/dependency trong artifact | Package, version, license |
| Deployment revision | Lần thay đổi desired state/workload | Kubernetes Deployment revision hoặc GitOps commit |
| Release ID | Định danh lần phát hành xuyên môi trường | `rel-2026-04-21-03` |

Một source commit có thể có nhiều build ID; một build có thể tạo nhiều artifact; một artifact digest có thể được triển khai nhiều lần với config khác nhau; một Deployment revision có thể thay đổi mà không đổi image. Release record cần liên kết các identity này.

### 2.2. Tag không thay thế digest

Ví dụ:

```yaml
image: registry.example.com/commerce/orders-api:2.8.1
```

Nếu registry cho phép ghi đè tag, manifest trên có thể trỏ tới image khác ở lần pull sau. Khi cần pin chính xác, khai báo digest:

```yaml
image: registry.example.com/commerce/orders-api@sha256:0123456789abcdef...
```

Có thể giữ tag trong annotation hoặc release metadata để dễ đọc, nhưng workload production nên triển khai digest đã kiểm chứng hoặc dùng cơ chế admission policy xác minh tag được resolve thành digest cho phép.

### 2.3. Build metadata cần liên kết được

Build record tối thiểu nên có:

- Repository và source commit.
- Builder identity và pipeline definition/version.
- Build parameters không chứa secret.
- Base image digest và dependency lockfile.
- Artifact digest và package version.
- Test report, scan report và SBOM.
- Provenance/attestation và chữ ký.
- Thời điểm build và môi trường build.

Không đưa token, password, private key hoặc secret build argument vào provenance/log. Nếu build cần credential, dùng secret mount/short-lived identity và tránh lưu giá trị secret trong layer image.

## 3. Tạo artifact có thể tái lập và kiểm chứng

### 3.1. Kiểm soát build input

Để giảm sai khác giữa các lần build:

- Pin base image bằng digest thay vì tag mutable.
- Dùng lockfile cho dependency và package manager.
- Pin version compiler, SDK, builder image và plugin.
- Tránh tải dependency không pin trực tiếp từ URL không kiểm soát.
- Lưu generated artifact hoặc xác định rõ quy trình generate.
- Kiểm soát build arguments và environment ảnh hưởng output.
- Hạn chế network access trong build khi có thể.
- Dùng builder pipeline có version và quyền rõ ràng.

Reproducible build nghĩa là có thể tái tạo cùng output từ cùng input trong điều kiện đã xác định. Không phải mọi toolchain đều tạo binary bit-for-bit deterministic mặc định; cần kiểm thử và cấu hình nếu yêu cầu reproducibility. Dù vậy, build-once/promote-same-digest vẫn bảo đảm các môi trường nhận cùng artifact đã được kiểm chứng, kể cả khi build không hoàn toàn deterministic.

### 3.2. Multi-stage container build

Ví dụ Dockerfile minh họa:

```dockerfile
FROM golang:1.24@sha256:<pinned-builder-digest> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/orders-api ./cmd/orders-api

FROM gcr.io/distroless/static-debian12:nonroot@sha256:<pinned-runtime-digest>
COPY --from=build /out/orders-api /orders-api
USER nonroot:nonroot
ENTRYPOINT ["/orders-api"]
```

Digest trong ví dụ là placeholder, cần thay bằng digest đã xác minh từ registry thực tế. Multi-stage build giữ toolchain ở stage build và chỉ đưa binary/runtime cần thiết vào image cuối. Không copy `.env`, credential, kubeconfig hoặc file build tạm vào final image.

### 3.3. Artifact không nên chứa cấu hình môi trường

Không nên tạo `orders-api-dev`, `orders-api-staging` và `orders-api-prod` chỉ khác nhau ở endpoint hoặc secret. Cách này làm ba digest khác nhau và phá nguyên tắc promote cùng artifact.

Thay vào đó, đọc config từ environment variable, mounted config, secret manager hoặc service discovery. Cần có schema/config validation khi khởi động để phát hiện thiếu key hoặc giá trị sai trước khi nhận traffic.

### 3.4. Tách build-time và runtime configuration

Build-time configuration có thể ảnh hưởng nội dung artifact: compiler flags, feature compile-time, dependency selection, static frontend public API base URL được bake vào bundle. Nếu các giá trị này thay đổi theo môi trường, bundle sẽ khác và không còn cùng artifact.

Ưu tiên runtime configuration nếu kiến trúc cho phép. Với frontend tĩnh không thể đọc runtime env trực tiếp, có thể dùng một config document được phục vụ riêng lúc khởi chạy; document đó được version, kiểm soát và ghi trong release record. Nếu bắt buộc build khác nhau vì kiến trúc, cần ghi rõ đó là artifact khác và kiểm thử đúng artifact cho từng môi trường; không tuyên bố là promote cùng binary.

## 4. Kiểm chứng artifact trước khi promote

### 4.1. Test trên đúng digest

Test report cần liên kết với artifact digest, không chỉ source commit. Ví dụ, CI build image `sha256:abc...`, sau đó test container đúng digest này. Nếu sau test có bước rebuild image hoặc thay layer, kết quả test trước không còn chứng minh artifact mới.

Các nhóm test thường gồm:

- Unit và static analysis.
- Integration với database, cache, queue và service dependency.
- Contract/API compatibility.
- End-to-end/smoke trên luồng nghiệp vụ chính.
- Security scan, dependency/license scan và secret scan.
- Container/image configuration scan.
- Performance/load test với workload đại diện.
- Migration test, backfill và rollback compatibility.
- Business invariant và reconciliation checks.

Test nào bắt buộc phụ thuộc risk profile và release policy. Kết quả skipped hoặc không có bằng chứng phải được thể hiện là chưa xác minh, không tự động coi là pass.

### 4.2. SBOM

Software Bill of Materials (SBOM) liệt kê component và dependency có trong artifact. SBOM giúp:

- Xác định artifact có chứa package bị ảnh hưởng bởi CVE không.
- Phân tích tác động của license hoặc dependency bị thu hồi.
- So sánh dependency giữa các release.
- Hỗ trợ audit và incident response.

SBOM phải được gắn với digest cụ thể. Nếu artifact thay đổi, SBOM cũ không còn đại diện cho nội dung mới. Các định dạng phổ biến gồm SPDX và CycloneDX; chọn format phù hợp với toolchain và consumer.

### 4.3. Provenance và attestation

Provenance ghi nhận artifact được build từ source nào, bởi builder nào và với các tham số nào. Attestation là tuyên bố có thể xác minh về artifact hoặc quy trình tạo artifact, ví dụ test đã chạy hoặc policy đã đạt.

Một policy promotion có thể yêu cầu:

- Provenance từ builder/identity được tin cậy.
- Source repository và branch/tag được phép.
- Build pipeline đã qua review.
- SBOM có mặt và scan không vi phạm policy.
- Test attestation gắn đúng digest.
- Chữ ký artifact/attestation hợp lệ.

Không tin provenance chỉ vì file JSON tồn tại. Cần xác minh chữ ký, signer identity, subject digest và builder identity theo trust policy.

### 4.4. Ký và xác minh image

Ví dụ với Cosign minh họa:

```bash
# Ký image theo digest sau khi build và kiểm thử
cosign sign --key cosign.key \
  registry.example.com/commerce/orders-api@sha256:<digest>

# Xác minh chữ ký bằng public key đã tin cậy
cosign verify --key cosign.pub \
  registry.example.com/commerce/orders-api@sha256:<digest>
```

Trong production, ưu tiên keyless signing hoặc KMS/HSM/secret manager phù hợp với hệ thống identity và policy của tổ chức. Không lưu private key trong repository hoặc container image. Cú pháp và trust model phụ thuộc phiên bản Cosign/cấu hình; xác minh signer, issuer và subject theo policy, không chỉ kiểm tra command exit code.

### 4.5. Admission policy

Kubernetes admission policy có thể từ chối Pod nếu:

- Image không được pin bằng digest theo policy.
- Digest không có chữ ký hợp lệ.
- Provenance thiếu hoặc builder không nằm trong allowlist.
- Artifact có critical vulnerability chưa được chấp nhận.
- Namespace production không được phép dùng registry ngoài danh sách.

Admission control là lớp bảo vệ khi deploy; nó không thay thế CI test hoặc approval. Cần có quy trình cập nhật trust roots, xử lý key rotation và break-glass có audit.

## 5. Promote artifact qua Dev, Staging và Production

### 5.1. Dev: kiểm tra tích hợp sớm

Dev thường dùng để:

- Kiểm tra image có khởi động với config môi trường không.
- Xác minh kết nối service, database, cache và queue.
- Chạy smoke/integration test nhanh.
- Phát hiện lỗi wiring, permission và network policy.
- Kiểm tra migration ở dữ liệu thử nghiệm.

Dev có thể không giống Production về scale, nhưng vẫn phải dùng cùng artifact digest. Nếu Dev yêu cầu build lại vì khác endpoint hoặc secret, hãy kiểm tra cách tách config.

### 5.2. Staging: kiểm chứng gần Production

Staging nên gần Production về:

- Kubernetes/cloud version và admission policy.
- Ingress, service mesh, DNS, network policy và identity.
- Database engine/version, schema và migration path.
- Cache/queue topology và client behavior.
- Resource requests/limits, autoscaling và deployment strategy.
- Observability, alert và quality gate.

Staging không nhất thiết có cùng quy mô hoặc dữ liệu production. Dùng dữ liệu synthetic/masked và workload đại diện; bảo đảm không sao chép PII trái policy. Staging khác Production quá nhiều sẽ làm giảm giá trị của test.

### 5.3. Production: promote có kiểm soát

Trước khi promote:

1. Xác minh đúng digest đã test ở Staging.
2. Kiểm tra signature, provenance, SBOM và vulnerability policy.
3. Xác nhận integration/acceptance/performance gate.
4. Review cấu hình production, secret reference, resource và routing.
5. Xác minh migration tương thích và rollback constraint.
6. Có approval theo risk/ownership policy.
7. Cập nhật GitOps desired state trỏ tới cùng digest.
8. Theo dõi rollout, SLO, business invariant và quality gate.

### 5.4. Cùng digest, khác deployment revision

Dev, Staging và Production có thể có Deployment revision khác nhau vì values, replica count, config reference, labels hoặc routing khác nhau. Điều đó không vi phạm nguyên tắc cùng artifact nếu container image/package digest giống nhau và mọi khác biệt cấu hình được ghi nhận.

Release record nên có bảng:

| Environment | Artifact digest | Config revision | Deployment revision | Gate |
| --- | --- | --- | --- | --- |
| Dev | `sha256:abc...` | `dev-config-42` | `rev-18` | Integration pass |
| Staging | `sha256:abc...` | `staging-config-16` | `rev-31` | Acceptance pass |
| Production | `sha256:abc...` | `prod-config-27` | `rev-54` | Approved + Canary pass |

Digest trong bảng phải là cùng một giá trị thực tế. Các giá trị config/revision là ví dụ; cần ghi lại từ hệ thống triển khai.

## 6. Quản lý cấu hình và secret theo môi trường

### 6.1. Configuration as code

Lưu cấu hình không nhạy cảm theo môi trường trong repository hoặc config store có version:

- Replica count, resource request/limit và autoscaling.
- Service endpoint và feature flag default.
- Timeout, retry, connection pool và rate limit.
- Ingress, routing weight, network policy và service account.
- Observability sampling và alert threshold.

Mọi thay đổi production cần review, diff và audit. Không dùng một file values chứa tất cả môi trường mà không có kiểm soát quyền; có thể tách folder/branch hoặc repository theo policy.

### 6.2. Secret management

Secret nên được cung cấp từ secret manager hoặc cơ chế mã hóa được phê duyệt. GitOps repository không nên chứa secret plaintext. Các lựa chọn có thể gồm:

- External Secrets Operator kết nối secret manager.
- Secrets Store CSI Driver.
- Sealed Secrets hoặc SOPS với key management phù hợp.
- Cloud workload identity để tránh lưu credential dài hạn.

Secret reference có thể khác theo môi trường nhưng cần cùng schema/contract. Ghi secret version/reference ID nếu policy cho phép; không ghi secret value vào log, annotation, provenance hoặc release note.

### 6.3. Config validation trước khi nhận traffic

Ứng dụng cần validate config khi startup:

- Key bắt buộc có mặt.
- Kiểu dữ liệu và range hợp lệ.
- URL/endpoint thuộc môi trường đúng.
- Timeout/retry không vượt budget.
- Feature flag và mode tương thích với schema.
- Identity có quyền tối thiểu cần thiết.

Config sai nên làm startup/readiness fail có thông báo an toàn và rõ nguyên nhân. Không để ứng dụng khởi động Ready rồi mới phát hiện production endpoint đang trỏ nhầm sang Staging.

### 6.4. Config drift

Config drift xảy ra khi cấu hình thực tế khác desired state hoặc khác release record. Nguyên nhân có thể là sửa tay, controller không sync, secret rotation, default chart thay đổi hoặc operator tự mutate resource.

Theo dõi:

- Git commit/values revision đã promote.
- Live manifest diff.
- ConfigMap/Secret version hoặc checksum.
- Admission mutation và controller reconciliation.
- Manual change/audit event.

Không giả định cùng image digest nghĩa là môi trường giống nhau. Cấu hình sai có thể khiến cùng artifact hoạt động khác nhau.

## 7. GitOps: promote bằng thay đổi desired state

### 7.1. Git là nguồn desired state

Trong GitOps, repository chứa mô tả trạng thái mong muốn của cluster. Controller như Argo CD hoặc Flux quan sát repository và reconcile cluster để khớp desired state. Promotion thường là thay đổi image digest/config reference trong Git, được review và merge theo quy trình.

Điều này tạo audit trail:

- Ai thay đổi artifact/config?
- Commit nào được review/approve?
- Môi trường nào đã được promote?
- Controller sync lúc nào và trạng thái ra sao?
- Live cluster có drift không?

### 7.2. Không sửa live cluster rồi quên Git

Nếu thay image bằng `kubectl set image` nhưng Git vẫn khai báo digest cũ, GitOps controller có thể reconcile ngược lại. Với sự cố khẩn cấp, có thể dùng break-glass theo policy nhưng cần cập nhật Git desired state ngay sau đó và lưu audit. Trạng thái cuối phải thống nhất giữa Git và cluster.

### 7.3. Promotion qua Pull Request

Một cách triển khai:

1. CI tạo artifact digest và release metadata.
2. CI cập nhật file môi trường Dev trỏ tới digest mới.
3. Sau khi gate Dev pass, tạo PR cập nhật Staging với cùng digest.
4. Sau acceptance/security/performance gate, tạo PR Production với cùng digest.
5. Reviewer kiểm tra digest, config diff, migration và rollout plan.
6. Merge commit; GitOps controller sync cluster.
7. Ghi lại sync result và quality gate sau deploy.

CI có thể tự mở PR hoặc tạo release manifest; quyền merge/approve vẫn tuân thủ policy. Tránh để một job có credential rộng tự thay production desired state mà không có audit/approval phù hợp.

### 7.4. GitOps sync và health status

Sync thành công chỉ chứng minh controller đã áp dụng desired state ở mức nó quản lý; không chứng minh ứng dụng đáp ứng SLO hoặc dữ liệu nghiệp vụ đúng. Cần quan sát:

- Controller sync/health status.
- Pod readiness/startup/restart.
- Rollout progress và endpoint routing.
- Error/latency/saturation theo version.
- Business checks và migration status.

Có thể dùng progressive delivery controller phối hợp với GitOps để điều khiển Canary/Blue-Green. Xác định rõ controller nào sở hữu traffic weight và cách pause/rollback để tránh hai hệ thống cùng sửa trạng thái.

## 8. Cấu trúc repository và manifest tham khảo

### 8.1. Tách artifact khỏi values

Một cấu trúc minh họa:

```text
deploy/
  base/
    deployment.yaml
    service.yaml
    hpa.yaml
  overlays/
    dev/
      kustomization.yaml
      values.yaml
    staging/
      kustomization.yaml
      values.yaml
    production/
      kustomization.yaml
      values.yaml
```

`base` mô tả workload chung; overlay chỉ chứa cấu hình khác theo môi trường. Cần review để tránh overlay vô tình thay image digest hoặc thay behavior quan trọng mà không có gate.

### 8.2. Kustomize image digest

Ví dụ `kustomization.yaml` của một overlay:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
images:
  - name: registry.example.com/commerce/orders-api
    digest: sha256:0123456789abcdef...
```

Digest phải được lấy từ release artifact record, không tự tạo từ tag. Kustomize version và schema có thể ảnh hưởng cách render; nên render manifest trong CI rồi review diff.

### 8.3. Deployment manifest dùng image digest

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
      annotations:
        release.example.com/id: "rel-2026-04-21-03"
        release.example.com/source-revision: "abc123..."
    spec:
      containers:
        - name: api
          image: registry.example.com/commerce/orders-api@sha256:0123456789abcdef...
          envFrom:
            - configMapRef:
                name: orders-api-runtime-config
```

Manifest không chứa secret value. ConfigMap nên có version/checksum để thay đổi config tạo rollout có chủ đích; secret được inject từ nguồn quản lý phù hợp. Annotation release ID/source revision hỗ trợ điều tra nhưng không thay thế digest và provenance verification.

### 8.4. Render và diff trước khi sync

Trước khi promote, render manifest với đúng chart/Kustomize version và values của môi trường đích. Review diff gồm:

- Image digest có giữ nguyên không?
- Replica/resource/autoscaling có phù hợp không?
- Service account, RBAC và network policy có thay đổi không?
- Secret reference có trỏ đúng môi trường không?
- Ingress/traffic weight/probe có thay đổi không?
- Migration Job/Hook có được chạy đúng thứ tự không?

Một PR chỉ thay digest nhưng chart version hoặc base manifest cũng thay đổi có thể tạo nhiều thay đổi ngoài ý muốn. Tách change nếu cần để review và rollback dễ hơn.

## 9. CI/CD pipeline và promotion gate

### 9.1. Giai đoạn CI

Một pipeline tham khảo:

| Stage | Công việc | Output/bằng chứng |
| --- | --- | --- |
| Source | Checkout commit, kiểm tra branch/protection | Commit SHA, source metadata |
| Verify | Lint, unit test, static analysis | Test/lint report |
| Build | Build package/image một lần | Artifact digest |
| Inspect | SBOM, vulnerability/license/secret scan | Scan report, SBOM |
| Attest | Provenance, signature, test attestation | Signed attestations |
| Integration | Test đúng artifact với dependency test | Integration/contract report |
| Publish | Push vào registry có immutable policy | Registry reference + digest |
| Release record | Liên kết artifact, test, source và release ID | Release manifest |

Thứ tự publish có thể khác theo hệ thống; có thể push trước rồi test bằng digest trong registry. Điều quan trọng là mọi test/attestation phải trỏ đúng digest cuối cùng được promote.

### 9.2. Giai đoạn CD/promotion

| Môi trường | Gate tiêu biểu | Hành động sau khi pass |
| --- | --- | --- |
| Dev | Startup, smoke, integration và permission | Cho phép tạo promotion request lên Staging |
| Staging | Contract, E2E, acceptance, performance, migration rehearsal | Tạo PR/approval cho Production |
| Production | Approval, policy verification, capacity, rollout plan | Deploy Canary/Blue-Green/Rolling theo risk |
| Post-deploy | SLO, business invariant, error/latency, reconciliation | Promote hoàn tất hoặc pause/rollback |

Không phải test nào cũng phải chạy lại toàn bộ ở mọi môi trường. Tuy nhiên, mỗi bước cần bằng chứng phù hợp với môi trường và cùng artifact identity.

### 9.3. Promotion không phải copy tag tùy tiện

Một số registry hỗ trợ copy artifact giữa repository/registry. Khi copy, cần xác minh digest giữ nguyên và signature/attestation vẫn liên kết đúng subject. Nếu registry chuyển đổi manifest hoặc tạo artifact mới, digest có thể thay đổi; lúc đó phải xem đây là artifact mới và xác minh lại theo policy.

Thường có thể giữ một registry trung tâm và cấp quyền pull theo môi trường. Nếu cần replicate sang registry vùng/air-gapped, dùng cơ chế replication giữ nguyên OCI content và kiểm tra digest sau khi nhận.

### 9.4. Không build lại trong deploy stage

Deploy stage nên nhận artifact reference đã có từ CI. Tránh:

- Chạy `docker build` lần nữa khi deploy Staging/Production.
- Dùng `latest` để lấy image mới nhất.
- Chạy script download binary mới từ URL mutable trong init container.
- Cài package không pin lúc Pod khởi động.
- Dùng Helm hook để compile/build lại ứng dụng.

Nếu môi trường đích cần biến đổi artifact, ví dụ frontend bundle substitution hoặc binary patch, hãy xem xét lại thiết kế; transformation phải được coi là bước tạo artifact mới, được kiểm thử, ký và ghi nhận riêng.

### 9.5. Cùng artifact trong từng deployment strategy

Nguyên tắc build-once/promote-same-digest áp dụng cho cả bốn chiến lược; cách chuyển traffic và cách giữ release record khác nhau:

| Chiến lược | Cách dùng artifact đã kiểm chứng | Gate và bằng chứng cần lưu |
| --- | --- | --- |
| Recreate | Dừng workload cũ rồi triển khai digest đã promote; có thể có khoảng gián đoạn khi Pod mới khởi động | Ghi digest trước/sau, thời gian không có endpoint, startup/readiness và smoke test sau khi mở traffic |
| Rolling Update | Thay Pod từng phần; ReplicaSet cũ và mới có thể cùng chạy nhưng Pod mới dùng đúng digest đã promote | Ghi digest từng ReplicaSet, rollout revision, readiness, error/latency theo version và compatibility trong giai đoạn hai version cùng tồn tại |
| Blue-Green | Deploy cùng digest vào slot Green, kiểm tra rồi chuyển routing từ Blue sang Green | Ghi slot, digest, config revision, traffic cutover, health/quality gate và khả năng Blue đọc dữ liệu sau cutover để rollback |
| Canary | Dùng digest candidate đã kiểm chứng cho nhóm Pod/route/cohort nhỏ trước khi tăng traffic | Ghi digest, traffic weight thực tế, sample floor, observation window, error/latency và business guardrail ở mỗi lần promotion |

Không build riêng một image “canary” hoặc “production” chỉ để đổi routing. Canary/Blue-Green là cách triển khai và phân phối traffic; chúng không phải lý do tạo binary khác sau khi test. Nếu cần thay config hoặc feature flag theo stage, version hóa thay đổi đó và ghi vào release record.

## 10. Migration và dữ liệu trong promotion

### 10.1. Cùng image không có nghĩa schema giống nhau

Database schema có thể được quản lý theo migration và môi trường có thể đang ở version khác nhau. Một artifact được test ở Staging nhưng Production có dữ liệu lớn hơn, transaction dài hơn hoặc extension/version khác. Vì vậy:

- Migration phải version hóa và checksum.
- Kiểm thử trên schema/data representative.
- Dùng expand-migrate-contract khi code cũ/mới cùng chạy.
- Ước lượng lock, runtime, disk, WAL/binlog và replica lag.
- Có backup/PITR theo policy và rollback constraint rõ.
- Không để CI deploy application trước khi migration prerequisite đạt.

### 10.2. Thứ tự migration và application

Với thay đổi additive, có thể expand schema trước, deploy cùng artifact mới, backfill rồi contract ở release sau. Migration destructive không nên chạy trước khi consumer cũ và rollback window đã kết thúc.

Nếu migration là một artifact/job riêng, cần version hóa và promote cùng release record. Không chạy migration ngẫu nhiên từ mỗi Pod startup; dùng job/controller có ownership, idempotency và quan sát riêng.

### 10.3. Staging data không giống Production

Staging cần kiểm thử với kích thước/phân bố dữ liệu gần thực tế khi có thể, nhưng dùng dữ liệu synthetic hoặc masked. Với thay đổi query/index/migration, benchmark trên bản sao có kiểm soát. Ghi rõ các giới hạn nếu staging không mô phỏng được tải hoặc dữ liệu production.

## 11. Approval, separation of duties và bảo mật chuỗi cung ứng

### 11.1. Ai được promote?

Quyền promotion nên gắn với vai trò và mức độ rủi ro:

- Developer có thể tạo build và mở promotion request.
- CI service identity có thể ký/publish artifact theo policy.
- Reviewer xác nhận diff và test evidence.
- Release manager/on-call/owner approve production theo quy định.
- GitOps controller có quyền sync đúng repository/path/cluster được cấp.

Không dùng một credential dùng chung có quyền build, ký, approve và deploy mọi môi trường. Separation of duties giảm nguy cơ một pipeline hoặc tài khoản bị xâm nhập có thể tự đưa artifact chưa kiểm chứng vào production.

### 11.2. Quyền registry

- CI được push artifact vào repository được chỉ định.
- Môi trường deploy chỉ cần pull artifact.
- Registry production có thể chỉ cho phép digest đã ký/attested.
- Artifact cũ được retention/quarantine theo policy.
- Không cho phép overwrite tag release hoặc xóa digest đang được tham chiếu.

### 11.3. Supply-chain policy

Policy có thể kiểm tra:

- Builder identity và source repository được tin cậy.
- Commit đã qua branch protection/review.
- SBOM có mặt và scan đạt ngưỡng.
- Provenance ký đúng subject digest.
- Image base và dependency không vi phạm policy.
- Artifact chưa bị revoke/quarantine.
- Manifest production dùng digest và namespace/registry được phép.

Policy cần có version và audit. Khi CVE mới xuất hiện, có thể cần đánh giá lại artifact đã deploy, block promotion mới hoặc yêu cầu rebuild; không tự động xóa bằng chứng build cũ.

## 12. Rollback và xử lý khi artifact không còn được phép dùng

### 12.1. Rollback về artifact đã kiểm chứng

Rollback nên tham chiếu digest của release trước đã được xác minh, không chỉ dùng tag `previous`. Release catalog hoặc Git history cần lưu mapping giữa version, digest, config revision và migration.

Trước rollback, kiểm tra:

- Artifact cũ còn được phép dùng và signature/provenance hợp lệ không?
- Schema hiện tại có tương thích với code cũ không?
- Config/secret contract có thay đổi không?
- Queue/message và background job có payload mới không?
- Side effect đã xảy ra cần reconciliation không?
- GitOps desired state đã được sửa để không reconcile lại candidate lỗi chưa?

### 12.2. Artifact bị revoke hoặc có lỗ hổng

Nếu digest bị phát hiện có lỗ hổng nghiêm trọng, không promote lại chỉ vì nó từng pass test. Cần đánh dấu revoked/quarantined trong release catalog hoặc policy, xác định môi trường đang chạy digest đó và lập kế hoạch thay thế. Có thể cần giữ artifact để điều tra nhưng chặn quyền deploy.

### 12.3. Roll-forward bằng artifact mới

Hotfix tạo build ID và digest mới. Chạy test/security/provenance lại trên digest mới; không sửa image cũ hoặc gắn nội dung khác vào cùng digest. Promote hotfix theo gate, giữ release record liên kết tới incident và artifact bị thay thế.

## 13. Quan sát cùng artifact ở mọi môi trường

### 13.1. Release manifest

Một release manifest có thể chứa:

```yaml
release:
  id: rel-2026-04-21-03
  service: orders-api
  source:
    repository: commerce/orders-api
    commit: abc123def456
  artifact:
    type: oci-image
    reference: registry.example.com/commerce/orders-api@sha256:0123456789abcdef...
    version: 2.8.1
  evidence:
    sbom: sbom.spdx.json
    provenance: provenance.json
    signature: verified
    tests:
      unit: passed
      integration: passed
      contract: passed
      security: passed
  promotions:
    dev:
      config_revision: dev-config-42
      result: passed
    staging:
      config_revision: staging-config-16
      result: passed
    production:
      config_revision: prod-config-27
      result: pending
```

Đây là cấu trúc minh họa; không nhất thiết dùng một file YAML cho toàn bộ hệ thống. Artifact reference và test evidence cần liên kết bằng digest/attestation có thể xác minh. Không nhúng secret hoặc private endpoint nhạy cảm vào release manifest công khai.

### 13.2. Telemetry theo version và environment

Logs/traces/metrics nên ghi:

- `service.name` và `service.version`.
- Image digest hoặc release ID qua resource/annotation phù hợp.
- Environment, cluster, namespace và region.
- Config revision/feature flag variant khi cần điều tra.
- Deployment event và thời điểm promote.

Điều này cho phép so sánh cùng digest giữa Staging và Production, phát hiện cùng artifact nhưng hành vi khác do config, traffic hoặc dependency. Tránh dùng digest/trace ID làm metric label có cardinality cao; dùng log/trace hoặc release metadata cho định danh chi tiết.

### 13.3. Kiểm tra drift giữa môi trường

So sánh các yếu tố có thể ảnh hưởng behavior:

- Image digest và entrypoint.
- Chart/base manifest version.
- Config schema và non-secret values.
- Secret reference/version, identity và RBAC.
- Database engine/schema/migration level.
- Network policy, service mesh và ingress.
- Resource limit, autoscaling và node architecture.
- Feature flag, routing và dependency endpoint.

Không phải mọi khác biệt đều phải bị loại bỏ; một số khác biệt là chủ đích do capacity/security. Cần ghi rõ khác biệt, owner và lý do, đồng thời bảo đảm không thay đổi semantics cần kiểm thử.

## 14. Tình huống vận hành

### Tình huống A — Staging pass nhưng Production chạy binary khác

Staging dùng image được build lúc 09:00. Production deploy stage build lại cùng commit lúc 10:00 và dependency registry đã cập nhật một package minor version.

**Cách xử lý:** thay deploy stage để dùng digest đã test ở Staging. Pin dependency/base image, tạo release record và xác minh imageID/digest thực tế trong Pod production.

### Tình huống B — Cùng tag nhưng digest khác

Tag `orders-api:2.8.1` bị push lại. Pod Staging và Production cùng hiển thị tag nhưng chạy hai image digest khác nhau.

**Cách xử lý:** dùng digest trong desired state, bật registry tag immutability, kiểm tra `imageID` của container và quarantine digest không được phê duyệt. Không coi tag là bằng chứng cùng artifact.

### Tình huống C — GitOps ghi đè rollback thủ công

On-call dùng `kubectl rollout undo`, nhưng repository vẫn khai báo candidate lỗi. GitOps sync chạy lại và đưa candidate trở lại.

**Cách xử lý:** cập nhật desired state qua commit revert/rollback, pause promotion phù hợp, xác minh sync và chỉ mở lại controller khi repository đã trỏ tới digest an toàn.

### Tình huống D — Runtime config làm cùng image hoạt động khác nhau

Dev và Staging pass, Production timeout vì connection pool và endpoint khác. Image digest giống nhau nhưng production config có timeout 30 giây và pool quá lớn.

**Cách xử lý:** review config revision, validate budget và capacity, kiểm thử config production trong môi trường tương đồng. Giữ artifact, sửa config qua GitOps với review và rollout riêng nếu phù hợp.

### Tình huống E — SBOM/provenance không khớp digest

Pipeline tạo SBOM cho image trước bước tối ưu layer, sau đó build lại image và promote image mới. SBOM và signature không còn gắn đúng artifact.

**Cách xử lý:** tạo SBOM, provenance và signature sau khi artifact cuối cùng được tạo; mọi attestation phải chỉ rõ subject digest. Nếu artifact thay đổi, chạy lại các bước kiểm chứng liên quan.

### Tình huống F — Migration chỉ pass trên dữ liệu nhỏ

Staging có 100.000 row nên migration hoàn tất nhanh. Production có hàng trăm triệu row, DDL gây lock và replica lag.

**Cách xử lý:** rehearsal trên bản sao dữ liệu có quy mô/phân bố đại diện, đo lock/runtime/WAL/disk/replica lag, dùng expand-migrate-contract và backfill theo batch. Artifact giống nhau không thay thế việc kiểm tra khác biệt dữ liệu/môi trường.

## 15. Runbook promote cùng artifact

| Bước | Hành động | Bằng chứng cần lưu |
| --- | --- | --- |
| 1. Identify | Chọn source commit và release ID | Repository, commit, pipeline run |
| 2. Build | Build artifact một lần trong builder được tin cậy | Artifact digest, build metadata |
| 3. Verify | Test, scan, SBOM, provenance và signature | Reports/attestations gắn digest |
| 4. Publish | Push vào registry có immutable/retention policy | Registry reference và digest |
| 5. Dev | Deploy đúng digest với Dev config | Live imageID, smoke/integration result |
| 6. Staging | Promote cùng digest, chạy acceptance/performance/migration gate | Digest match, test result và config revision |
| 7. Review | Render diff, kiểm tra migration/secret/routing và approval | PR, reviewer, policy decision |
| 8. Production | GitOps sync desired state trỏ tới digest đã kiểm chứng | Git commit, sync result, imageID |
| 9. Observe | Theo dõi SLO, business invariant và rollout health | Metrics, traces, alerts và gate result |
| 10. Record | Cập nhật release manifest và artifact mapping | Release record hoàn chỉnh |

### 15.1. Nếu digest không khớp

Nếu môi trường đích chạy digest khác với release record:

1. Dừng promotion hoặc traffic expansion.
2. Xác minh imageID thực tế và registry resolution.
3. Kiểm tra tag mutable, mirror/copy, admission mutation và manifest render.
4. Nếu artifact không được phê duyệt, chuyển workload về digest đã kiểm chứng theo rollback policy.
5. Giữ logs, registry audit và pipeline evidence.
6. Sửa pipeline/registry policy trước khi thử lại.

Không coi deployment thành công chỉ vì Pod Ready nếu digest không đúng.

## 16. Checklist CI/CD và GitOps

### Build và artifact

- [ ] Source commit và pipeline definition được xác định bất biến.
- [ ] Base image, toolchain và dependency được pin phù hợp.
- [ ] Artifact được build một lần và có digest/checksum.
- [ ] Deploy stage không build lại hoặc tải dependency mutable.
- [ ] Registry có immutable tag/digest retention và access policy.
- [ ] SBOM, provenance và signature gắn đúng digest.

### Test và security

- [ ] Test chạy trên đúng artifact cuối cùng.
- [ ] Unit, integration, contract và smoke test đạt.
- [ ] Security/license/secret scan đạt policy.
- [ ] Performance/migration test phù hợp rủi ro.
- [ ] Attestation và signer identity được xác minh.
- [ ] Admission policy chặn artifact không được phép.

### Environment promotion

- [ ] Dev, Staging và Production dùng cùng artifact digest.
- [ ] Config/secret được quản lý riêng, có version và audit.
- [ ] Staging đủ tương đồng về engine, network, identity và runtime behavior.
- [ ] Manifest được render/diff với đúng tool/chart version.
- [ ] Migration compatibility và rollback constraints đã được review.
- [ ] Approval và separation of duties đúng policy.

### GitOps và vận hành

- [ ] Git là nguồn desired state hoặc break-glass được ghi nhận.
- [ ] Promotion PR thể hiện rõ digest/config diff.
- [ ] Controller sync và live imageID được xác minh.
- [ ] Telemetry có version, release ID và environment.
- [ ] Có quality gate, pause/rollback và release record.
- [ ] Artifact bị revoke có thể bị chặn ở registry/admission/promotion.

## 17. Bài tập thực hành

### Bài tập 1 — Phân tích build lại theo môi trường

CI build từ commit `abc123` ba lần cho Dev, Staging và Production. Vì sao cùng commit không bảo đảm cùng binary? Hãy đề xuất cách sửa pipeline.

**Gợi ý:** dependency/base image/toolchain/network/build args có thể thay đổi. Build một lần, pin input, lưu digest, test đúng digest và promote reference đó qua các môi trường.

### Bài tập 2 — Phân biệt tag và digest

Staging và Production đều khai báo `orders-api:2.8.1`, nhưng `imageID` của Pod khác nhau. Hãy giải thích nguyên nhân có thể xảy ra và các bước xác minh.

**Gợi ý:** tag có thể mutable hoặc registry mirror không đồng bộ. Kiểm tra digest trong registry/audit, Pod imageID, pipeline push và manifest. Chuyển desired state sang digest và bật tag immutability.

### Bài tập 3 — Thiết kế promotion policy

Đề xuất gate từ Dev sang Staging và Staging sang Production cho một API thanh toán. Nêu test, security evidence, business invariant, approval và quality gate cần có.

**Gợi ý:** contract/integration/E2E, scan/SBOM/signature, idempotency/payment amount reconciliation, migration compatibility, SLO và Canary gate; production approval có separation of duties.

### Bài tập 4 — GitOps reconcile sau rollback

On-call rollback live Deployment về digest cũ nhưng GitOps vẫn trỏ digest lỗi. Hãy mô tả cách controller có thể gây tái phát hành và quy trình xử lý.

**Gợi ý:** reconcile đưa cluster về desired state trong Git. Sửa desired state qua commit review, kiểm tra sync, pause promotion nếu cần và giữ audit cho break-glass.

### Bài tập 5 — Cùng artifact nhưng config khác nhau

Image digest giống nhau ở Staging và Production. Staging pass, Production bị timeout do pool/timeout config. Hãy xác định dữ liệu cần so sánh và cách khắc phục mà không build lại image.

**Gợi ý:** so sánh config revision, endpoint, pool, timeout, resource, network và dependency capacity. Sửa runtime config qua GitOps, validate và rollout có kiểm soát; ghi config revision trong release record.

## Ghi nhớ

- Build một lần, kiểm chứng artifact cuối cùng và promote đúng digest đó qua các môi trường.
- Source commit, build ID, image tag, digest và deployment revision là các identity khác nhau.
- Tag có thể mutable; digest/checksum mới xác định chính xác nội dung artifact.
- Test report, SBOM, provenance, signature và attestation phải gắn với digest được promote.
- Binary/artifact nên tách khỏi runtime config và secret; cấu hình khác môi trường cần version, review và audit.
- GitOps promotion là thay đổi desired state có review; sửa live cluster mà quên Git có thể bị reconcile ngược.
- Staging cần đủ tương đồng để test có ý nghĩa; cùng artifact không có nghĩa dữ liệu, capacity và dependency giống nhau.
- Migration, queue và side effect vẫn cần compatibility/rollback plan riêng.
- Production promotion cần policy, approval, admission verification và quality gate sau deploy.
- Khi digest không khớp hoặc artifact bị revoke, dừng promotion, giữ evidence và chỉ cho phép artifact mới đã được kiểm chứng.
