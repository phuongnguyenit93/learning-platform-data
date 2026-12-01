# Gắn phiên bản mã nguồn, cấu hình và artifact vào cùng hồ sơ triển khai

> **Chương: Chuẩn bị triển khai.** Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, người học thực hành các chiến lược Recreate, Rolling Update, Blue-Green và Canary trên Kubernetes hoặc cloud. Trước khi chọn cách chuyển traffic, đội vận hành phải biết chính xác **mã nguồn nào đã tạo ra artifact nào, artifact đó sẽ chạy với cấu hình nào và bằng chứng nào xác nhận gói phát hành đã được kiểm tra**. Bài này hướng dẫn gom các thông tin đó thành một hồ sơ triển khai có thể truy vết, tái tạo và rollback.

## 1. Hồ sơ triển khai giải quyết vấn đề gì?

Một lần phát hành thường gồm nhiều thành phần được quản lý ở các nơi khác nhau:

- Mã nguồn ứng dụng nằm trong Git.
- Image container hoặc gói nhị phân được tạo bởi CI và lưu trong registry/artifact repository.
- Cấu hình theo môi trường nằm trong GitOps repository, Helm values, Kustomize overlay, ConfigMap hoặc hệ thống quản lý cấu hình.
- Secret nằm trong secret manager hoặc Kubernetes Secret.
- Database schema được thay đổi bởi migration.
- Hạ tầng, chart, manifest và chính sách mạng có thể được quản lý trong repository khác.
- Kết quả test, SBOM, chữ ký và build provenance được lưu trong hệ thống CI hoặc kho artifact.

Nếu chỉ ghi “đã deploy phiên bản 2.4.1”, đội vận hành chưa thể trả lời chắc chắn:

- Phiên bản 2.4.1 được build từ commit nào?
- Image đang chạy là image nào nếu tag bị ghi đè?
- Bản phát hành dùng cấu hình production ở revision nào?
- Cấu hình database, feature flag và migration nào đi cùng bản đó?
- Ai hoặc pipeline nào tạo artifact, bằng công cụ và dependency nào?
- Test, scan và chữ ký nào đã được xác minh trước khi phát hành?
- Nếu rollback, cần khôi phục cả ứng dụng, cấu hình và trạng thái dữ liệu nào?

**Hồ sơ triển khai (deployment/release manifest)** là bản ghi có cấu trúc liên kết các định danh trên bằng phiên bản bất biến hoặc tham chiếu có thể kiểm chứng. Nó tạo ra một câu trả lời thống nhất cho câu hỏi: “Môi trường này đang chạy chính xác tổ hợp thành phần nào?”

Hồ sơ có thể được lưu dưới dạng YAML/JSON trong artifact phát hành, gắn với release ID, hoặc được tạo bởi hệ thống GitOps/CI. Điều quan trọng là có thể truy xuất lại cùng một hồ sơ từ lần build đến lúc deploy và rollback.

## 2. Những định danh cần gắn vào cùng một release

### 2.1. Mã nguồn: commit đầy đủ và trạng thái repository

Ghi lại:

- Repository URL hoặc tên repository.
- Commit SHA đầy đủ, không chỉ vài ký tự đầu.
- Tag phát hành nếu có; tag giúp con người đọc nhưng có thể bị di chuyển nếu chính sách Git không bảo vệ.
- Branch tại thời điểm build để tham khảo, không dùng branch làm định danh duy nhất.
- Submodule hoặc dependency source revision nếu build phụ thuộc repository khác.
- Trạng thái working tree: build từ commit sạch hay có thay đổi chưa commit.

Commit SHA cho biết nội dung source được chọn. Nếu pipeline build từ working tree có file chưa commit, chỉ ghi SHA là chưa đủ để tái tạo kết quả. Pipeline nên build từ commit đã được review, ghi rõ nguồn đầu vào và từ chối thay đổi ngoài dự kiến.

Ví dụ:

```yaml
source:
  repository: https://git.example.com/platform/orders-api.git
  commit: 9f3a2b1c7d8e4f605a9b1c2d3e4f5061728394ab
  tag: orders-api-v2.4.1
  branch: main
  working_tree: clean
```

Tên tag và branch hữu ích cho việc đọc báo cáo, nhưng commit mới là mốc nội dung cụ thể. Với repository riêng tư, hồ sơ có thể dùng URL nội bộ hoặc định danh repository thay vì công khai địa chỉ.

### 2.2. Artifact: định danh bất biến thay cho tag có thể thay đổi

Artifact là đầu ra có thể triển khai của quá trình build, chẳng hạn container image, binary, package hoặc chart. Ghi lại:

- Tên artifact và registry/repository.
- Digest hoặc checksum, ví dụ SHA-256.
- Kiểu artifact, kiến trúc/nền tảng nếu có nhiều biến thể.
- Build run ID và pipeline đã tạo ra nó.
- Thời điểm build, phiên bản công cụ/toolchain và dependency lockfile.
- Provenance/attestation và chữ ký nếu tổ chức áp dụng.

Với container, tham chiếu theo digest có dạng:

```text
registry.example.com/team/orders-api@sha256:<64-ky-tu-hex>
```

Tag như `orders-api:2.4.1` dễ đọc, nhưng registry có thể cho phép đẩy image mới lên cùng tag. Khi đó, cùng một tên tag có thể trỏ tới nội dung khác nhau ở hai thời điểm. Digest xác định nội dung image cụ thể; có thể lưu cả tag và digest, nhưng triển khai production nên xác thực digest.

**Build một lần, promote cùng artifact qua các môi trường.** Dev, staging và production nên dùng cùng image digest nếu mục tiêu là kiểm chứng đúng artifact đã test. Nếu build lại image cho từng môi trường, kết quả có thể khác dù source commit giống nhau. Cấu hình môi trường được liên kết riêng, không cần tạo một image mới chỉ để đổi endpoint hoặc tham số runtime.

### 2.3. Cấu hình: ghi revision và nguồn, không chép bí mật vào hồ sơ

Cấu hình ảnh hưởng trực tiếp đến hành vi ứng dụng. Cần định danh tối thiểu:

| Loại cấu hình | Nên ghi vào hồ sơ | Không nên làm |
| --- | --- | --- |
| GitOps/manifest | Repository, commit SHA, đường dẫn overlay hoặc manifest | Chỉ ghi tên branch `main` |
| Helm | Chart name/version hoặc digest, values file revision | Chỉ ghi “Helm latest” |
| Kustomize | Revision và đường dẫn overlay của môi trường | Dùng cùng tên file nhưng không biết nội dung tại thời điểm deploy |
| ConfigMap | Tên versioned hoặc content hash, namespace | Sửa nội dung tại chỗ mà không tạo dấu vết thay đổi |
| Secret | Secret manager, secret ID, version/rotation version và quyền truy cập | Ghi password, token, private key hoặc giá trị secret vào release manifest |
| Feature flag | Bộ cấu hình/revision hoặc snapshot được quản lý | Chỉ ghi “flag bật” mà không biết trạng thái theo môi trường/đối tượng |

Một giá trị cấu hình có thể không nằm trong cùng repository với mã nguồn. Vì vậy, release manifest nên ghi tham chiếu chính xác đến nguồn và revision của nó. Với Secret, chỉ ghi định danh và version của secret, không ghi nội dung hoặc tạo checksum dễ đoán từ secret có entropy thấp. Bảo vệ quyền truy cập và audit log ở secret manager.

Phân biệt hai nhóm:

- **Cấu hình cần để tái tạo hành vi:** endpoint, timeout, giới hạn tài nguyên, feature flag, tên queue, tham số kết nối không bí mật.
- **Thông tin xác thực:** password, token, certificate private key và credential. Chúng được lấy khi runtime từ secret store theo danh tính/quyền hạn của workload.

Secret có thể được rotate độc lập với release ứng dụng. Khi đó, ghi lại secret version đang được workload tham chiếu tại thời điểm phát hành hoặc thời điểm kiểm tra, đồng thời có quy trình cập nhật/rollback phù hợp. Không đóng gói secret vào image.

### 2.4. Dependency, migration và hạ tầng

Một release có thể phụ thuộc nhiều hơn source và image:

- **Dependencies:** lockfile và phiên bản package đã resolve. Khai báo kiểu “>= 1.0” không xác định chính xác dependency được cài.
- **Database migration:** danh sách migration đã áp dụng, schema version trước/sau và trạng thái hoàn tất.
- **Infrastructure as Code:** commit của Terraform/Pulumi hoặc repository hạ tầng, module/provider version và plan đã được phê duyệt nếu cần.
- **Deployment package:** Helm chart, Kustomize base/overlay, manifest hoặc template version.
- **Runtime contract:** phiên bản API/event/message schema và các thành phần cần tương thích.
- **Feature flag:** revision và trạng thái liên quan đến lần phát hành, nhất là khi flag điều khiển hành vi mới.

Không phải hệ thống nào cũng cần ghi tất cả trường vào một file. Nhưng hồ sơ phải có liên kết đến đúng revision của thành phần liên quan, để người trực vận hành không phải đoán hoặc tìm “bản mới nhất”.

### 2.5. Bằng chứng build và kiểm thử

Release manifest nên dẫn tới các bằng chứng phù hợp với mức rủi ro:

- Unit, integration, contract và end-to-end test.
- Security scan, license scan và SBOM (Software Bill of Materials).
- Build provenance: source revision, builder, pipeline, dependency và quy trình tạo artifact.
- Chữ ký artifact hoặc attestation để xác minh nguồn gốc và tính toàn vẹn.
- Kết quả kiểm thử trên staging hoặc môi trường tương đương.
- Người/phê duyệt hoặc policy gate đã cho phép promotion.

Đường dẫn đến báo cáo phải ổn định và có quyền truy cập phù hợp. Một trường `tests: passed` do người viết tự nhập không thay thế bằng chứng từ pipeline đáng tin cậy.

## 3. Mẫu hồ sơ triển khai

Ví dụ sau minh họa một release của `orders-api`. Các URI, SHA, digest, version và tên secret đều là dữ liệu giả để mô tả cấu trúc; khi sử dụng thật, phải thay bằng định danh do hệ thống CI, Git, registry và secret manager cung cấp.

```yaml
apiVersion: delivery.example.com/v1
kind: ReleaseRecord
metadata:
  releaseId: orders-api-2.4.1-prod-20261130
  service: orders-api
  environment: production
  createdAt: "2026-11-30T08:30:00Z"

source:
  repository: https://git.example.com/platform/orders-api.git
  commit: 9f3a2b1c7d8e4f605a9b1c2d3e4f5061728394ab
  tag: orders-api-v2.4.1
  workingTree: clean

build:
  pipeline: orders-api-release
  runId: "build-18452"
  builderVersion: "ci-runner-4.8.0"
  dependencyLockfile: package-lock.json
  dependencyLockDigest: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa

artifact:
  type: oci-image
  repository: registry.example.com/team/orders-api
  tag: "2.4.1"
  digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
  platform: linux/amd64

deployment:
  configRepository: https://git.example.com/platform/orders-gitops.git
  configCommit: 3c2d1e0f9a8b7c6d5e4f3029182736455a6b7c8d
  manifestPath: clusters/prod/apps/orders-api
  chart:
    name: orders-api
    version: "5.6.2"
  configMap:
    name: orders-api-config-v17
    namespace: production
  secrets:
    - provider: company-secret-manager
      secretId: production/orders-api/database
      version: "42"
      kubernetesSecretName: orders-api-db-v42

data:
  migrationSet: orders-api-db-2026.11.30.1
  schemaCompatibility: expand-contract
  migrationStatus: completed

verification:
  unitTests: passed
  integrationTests: passed
  contractTests: passed
  imageScanReport: "ci://orders-api/build-18452/image-scan"
  sbom: "oci://registry.example.com/team/orders-api:2.4.1/sbom"
  provenance: "ci://orders-api/build-18452/provenance"
  signatureVerified: true

rollback:
  previousReleaseId: orders-api-2.4.0-prod-20261122
  previousArtifactDigest: sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
  previousConfigCommit: 7d6c5b4a39281706f5e4d3c2b1a09876543210fe
  databaseRollbackPlan: forward-fix-or-restore-approved-backup
```

Một hồ sơ thật cần được tạo tự động hoặc kiểm tra từ nguồn có thẩm quyền. Tránh để người triển khai tự gõ digest, commit hoặc trạng thái test vì lỗi sao chép có thể khiến hồ sơ không khớp với thứ đang chạy. Nếu một trường không áp dụng, đánh dấu rõ `not-applicable` theo schema đã thống nhất; không điền giá trị giả để làm hồ sơ trông đầy đủ.

## 4. Gắn hồ sơ với workload trên Kubernetes

Hồ sơ release là bản ghi tổng hợp; Pod cần nhận được định danh đủ để truy ngược đến bản ghi đó. Một Deployment có thể gắn release ID, source revision và config revision vào annotation/label, tham chiếu image bằng digest và sử dụng ConfigMap có tên versioned.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api-config-v17
  namespace: production
  labels:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/part-of: order-platform
data:
  LOG_LEVEL: "info"
  PAYMENT_TIMEOUT_MS: "2500"
immutable: true
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        app.kubernetes.io/name: orders-api
        app.kubernetes.io/version: "2.4.1"
      annotations:
        delivery.example.com/release-id: "orders-api-2.4.1-prod-20261130"
        delivery.example.com/source-revision: "9f3a2b1c7d8e4f605a9b1c2d3e4f5061728394ab"
        delivery.example.com/config-revision: "3c2d1e0f9a8b7c6d5e4f3029182736455a6b7c8d"
        delivery.example.com/config-map: "orders-api-config-v17"
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
          envFrom:
            - configMapRef:
                name: orders-api-config-v17
          env:
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-api-db-v42
                  key: password
```

Các điểm cần hiểu:

- Image được cố định bằng digest để tránh việc tag thay đổi nội dung sau khi đã kiểm thử.
- ConfigMap được đặt tên theo revision và đánh dấu `immutable: true`; thay đổi cấu hình sẽ tạo ConfigMap mới và cập nhật Pod template để kích hoạt rollout.
- Annotation trên Pod template giúp truy vết release/source/config từ Pod đang chạy. Annotation trên Deployment metadata đơn lẻ không tự thay đổi khi Pod template thay đổi; nên đặt thông tin cần gắn với phiên bản Pod trong `spec.template.metadata`.
- Secret được tham chiếu theo tên và key. Giá trị bí mật không xuất hiện trong manifest minh họa hoặc hồ sơ release.
- Ví dụ này không bao gồm toàn bộ probe, resource request/limit, Service, RBAC hay NetworkPolicy; các cấu hình đó vẫn cần được quản lý trong manifest thực tế.

Với Secret manager bên ngoài, workload thường lấy secret thông qua CSI driver, External Secrets Operator hoặc SDK được tổ chức phê duyệt. Hồ sơ ghi provider, secret ID và version theo khả năng truy xuất của hệ thống; không nhúng giá trị secret vào Pod annotation hoặc Git.

### 4.1. Kiểm tra định danh thực tế

Một vài lệnh có thể hỗ trợ đối chiếu workload:

```bash
# Xem image reference được khai báo trên Deployment
kubectl get deployment orders-api -n production \
  -o jsonpath='{.spec.template.spec.containers[*].image}'

# Xem release metadata trên Pod template
kubectl get deployment orders-api -n production \
  -o jsonpath='{.spec.template.metadata.annotations}'

# Xem image và imageID thực tế của các Pod
kubectl get pods -n production -l app=orders-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.containers[*].image}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'

# Xem revision và trạng thái rollout
kubectl rollout history deployment/orders-api -n production
kubectl rollout status deployment/orders-api -n production
```

`image` trong Pod spec cho biết reference được khai báo; `imageID` cho biết định danh image mà runtime báo đã chạy. Khi đối chiếu, cần lưu ý nền tảng multi-architecture có thể resolve index digest thành manifest digest theo kiến trúc. Quy trình xác minh phải so sánh đúng loại digest và platform mà pipeline đã ghi.

Các lệnh trên chỉ đọc trạng thái Kubernetes. Chúng không chứng minh cấu hình ngoài cluster, secret version, source commit hay test evidence là chính xác; phải đối chiếu với release manifest và hệ thống nguồn tương ứng.

## 5. Quy trình tạo và sử dụng hồ sơ xuyên suốt CI/CD

### Bước 1 — Chốt đầu vào của lần build

Pipeline lấy commit đã được review, kiểm tra working tree, submodule và lockfile. Ghi nhận repository, commit SHA, tag, phiên bản toolchain và tham số build có ảnh hưởng đến artifact.

Không dùng `latest` làm đầu vào không xác định. Nếu build có tham số phụ thuộc môi trường hoặc thời điểm, ghi rõ chúng hoặc loại bỏ để tăng tính tái lập.

### Bước 2 — Build một lần và định danh artifact

CI tạo image/package, đẩy vào registry và lấy digest từ registry. Tạo SBOM, provenance và chữ ký theo policy. Không tự tính digest của một file khác rồi gán thành digest image; lấy định danh từ artifact thực tế đã lưu.

### Bước 3 — Chạy kiểm thử và gắn bằng chứng

Chạy unit/integration/contract test, security scan và các kiểm tra phù hợp. Hồ sơ ghi kết quả, pipeline run ID và đường dẫn báo cáo. Chỉ artifact đã qua policy gate mới được phép promote.

### Bước 4 — Khóa cấu hình cho môi trường đích

Chọn revision của GitOps repository, Helm chart/values hoặc Kustomize overlay. Xác định ConfigMap version, secret reference/version, feature flag và các tham số phụ thuộc môi trường. Kiểm tra diff trước khi áp dụng.

**Cùng một artifact có thể chạy với cấu hình khác nhau theo môi trường**, nhưng mỗi môi trường phải có release record riêng để ghi đúng cấu hình thực tế.

### Bước 5 — Kiểm tra dữ liệu và hợp đồng tương thích

Ghi migration set, schema version và trạng thái đã áp dụng. Xác minh phiên bản cũ/mới có thể cùng hoạt động trong giai đoạn Rolling Update, Blue-Green hoặc Canary. Xác định rõ thao tác nào không thể rollback tự động.

### Bước 6 — Tạo release record và xác minh trước deploy

Tổng hợp các định danh từ hệ thống nguồn, không lấy từ nội dung do người triển khai nhập tay. Kiểm tra:

- Commit source và artifact digest khớp với build đã được phê duyệt.
- Artifact tồn tại, chữ ký/provenance hợp lệ theo policy.
- Config revision thuộc đúng môi trường đích.
- Secret reference/version tồn tại và workload có quyền truy cập.
- Migration tương thích với cách chuyển phiên bản đã chọn.
- Release trước đó và kế hoạch phục hồi được xác định.

### Bước 7 — Deploy và ghi nhận trạng thái thực tế

Triển khai theo chiến lược đã chọn. Lưu release ID vào Pod template, ghi thời điểm bắt đầu/kết thúc, cluster/namespace, rollout revision, người hoặc pipeline thực hiện và kết quả health check. Sau deploy, đối chiếu imageID, cấu hình đang mount/được tham chiếu và trạng thái migration.

### Bước 8 — Quan sát và đóng hồ sơ

Theo dõi error rate, latency, saturation, giao dịch nghiệp vụ, queue lag và metric theo phiên bản. Ghi quyết định tiếp tục, dừng, rollback hoặc hoàn tất cùng mốc thời gian và liên kết tới dashboard/log. Hồ sơ cần phản ánh **kết quả thực tế**, không chỉ trạng thái pipeline đã gửi lệnh deploy.

## 6. Hồ sơ giúp rollback chính xác như thế nào?

Rollback cần khôi phục một **tổ hợp tương thích**, không chỉ đổi image về tag cũ. Release record nên liên kết ít nhất:

1. Release ID hiện tại và release ID trước đó.
2. Artifact digest trước đó.
3. Config/GitOps revision trước đó.
4. Chart/manifest revision và secret reference/version cần thiết.
5. Schema/migration state và phương án xử lý dữ liệu.
6. Bằng chứng cho thấy phiên bản cũ vẫn có thể đọc/ghi dữ liệu hiện tại.

Ví dụ, nếu bản 2.4.1 thêm cột mới theo chiến lược expand-contract, bản 2.4.0 có thể vẫn chạy khi cột mới tồn tại nhưng chưa bị dùng bắt buộc. Khi đó có thể chuyển lại artifact và config cũ. Nếu migration đã xóa cột mà 2.4.0 cần, rollback ứng dụng sẽ không đủ; phải dùng forward-fix hoặc quy trình phục hồi dữ liệu đã được phê duyệt.

Secret rotation cũng ảnh hưởng rollback: secret version cũ có thể đã hết hạn hoặc bị thu hồi. Hồ sơ cần chỉ rõ version nào được workload sử dụng và cách cấp lại quyền/credential nếu rollback yêu cầu. Không tự động quay về credential đã bị thu hồi chỉ vì release trước tham chiếu nó.

### 6.1. Ví dụ chuỗi liên kết của hai release

| Thành phần | Release 2.4.0 | Release 2.4.1 |
| --- | --- | --- |
| Source commit | `7d6c5b4...` | `9f3a2b1...` |
| Image digest | `sha256:bbbb...` | `sha256:0123...` |
| Config revision | `7d6c5b4...` | `3c2d1e0...` |
| ConfigMap | `orders-api-config-v16` | `orders-api-config-v17` |
| Secret reference | `orders-api-db-v41` | `orders-api-db-v42` |
| Migration | `2026.11.22.1` | `2026.11.30.1` |
| Release ID | `orders-api-2.4.0-prod-20261122` | `orders-api-2.4.1-prod-20261130` |

Khi cần quay lại 2.4.0, đội vận hành có thể truy ra image, config, secret reference và migration tương ứng. Tuy nhiên, bảng chỉ giúp xác định tổ hợp; quyết định rollback còn phụ thuộc schema hiện tại, trạng thái dữ liệu, hiệu lực secret và khả năng phục vụ của bản cũ.

## 7. Những lỗi thường gặp khi quản lý phiên bản release

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Deploy bằng tag mutable như `latest` | Không biết chính xác image đã chạy | Dùng digest; giữ tag để đọc nếu cần |
| Ghi branch thay commit SHA | Branch tiến lên, không tái tạo được source tại thời điểm phát hành | Ghi commit SHA đầy đủ |
| Build lại image ở mỗi môi trường | Artifact đã test khác artifact production | Build một lần, promote cùng digest |
| Sửa ConfigMap tại chỗ | Pod mới/cũ có thể dùng cấu hình khác nhau, khó truy vết | Dùng versioned ConfigMap, rollout theo Pod template |
| Lưu secret trong Git hoặc release YAML | Lộ credential qua log, lịch sử hoặc quyền đọc hồ sơ | Chỉ ghi secret ID/version, lấy giá trị từ secret store |
| Chỉ lưu image mà quên chart/manifest | Không tái tạo được cách deploy | Ghi chart, GitOps revision và manifest path |
| Không ghi migration | Rollback app có thể không tương thích database | Ghi migration set/schema state và rollback constraints |
| Đánh dấu test passed bằng tay | Không có bằng chứng độc lập | Liên kết report và pipeline run |
| Hồ sơ chỉ ghi kế hoạch, không ghi kết quả | Không biết cluster đang chạy đúng release nào | Đối chiếu Pod imageID, config revision và rollout status |
| Ghi đè release record cũ | Mất lịch sử điều tra và khả năng rollback | Lưu record bất biến theo release ID; tạo record mới khi sửa |

## 8. Bài thực hành: lập hồ sơ cho một lần phát hành

### Bối cảnh

Nhóm chuẩn bị phát hành `orders-api` từ phiên bản 2.4.0 lên 2.4.1. Dịch vụ chạy trên Kubernetes, có ba replica. Image được build trong CI, cấu hình production nằm trong GitOps repository, database có migration và mật khẩu kết nối được quản lý trong secret manager.

Thông tin nhóm đã có:

- Source commit mới: `9f3a2b1c7d8e4f605a9b1c2d3e4f5061728394ab`.
- Image mới: `registry.example.com/team/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef`.
- GitOps revision: `3c2d1e0f9a8b7c6d5e4f3029182736455a6b7c8d`.
- ConfigMap mới: `orders-api-config-v17`.
- Secret reference: `production/orders-api/database`, version `42`.
- Migration: `orders-api-db-2026.11.30.1`.
- Integration và contract test đã chạy; báo cáo nằm trong CI run `build-18452`.
- Bản trước đang phục vụ là release `orders-api-2.4.0-prod-20261122`.

### Nhiệm vụ

1. Tạo release ID duy nhất cho production.
2. Ghi source repository, commit SHA và trạng thái working tree.
3. Ghi artifact repository, digest, platform và build run ID.
4. Liên kết GitOps revision, manifest path, chart version và ConfigMap.
5. Ghi secret provider/ID/version, không đưa password vào file.
6. Ghi migration set, trạng thái và điều kiện tương thích schema.
7. Liên kết test report, scan, SBOM và provenance.
8. Ghi release trước đó và điều kiện rollback.
9. Đề xuất cách xác minh sau deploy để biết Pod thực sự chạy đúng artifact/config đã khai báo.

### Tiêu chí hoàn thành

- Mỗi thành phần có định danh cụ thể, không dựa vào từ “latest”.
- Image được pin bằng digest và source bằng commit SHA.
- Cấu hình production có revision riêng.
- Secret chỉ xuất hiện dưới dạng tham chiếu được bảo vệ.
- Có bằng chứng kiểm thử và build.
- Có liên kết release trước và đánh giá tương thích dữ liệu.
- Có thể đối chiếu release record với trạng thái thực tế trong Kubernetes.

### Gợi ý lời giải

Release record trong mục 3 là khung tham khảo. Sau khi deploy, lấy image reference và imageID từ Pod, release annotations từ Pod template, rollout revision từ Deployment; đối chiếu GitOps commit, ConfigMap version và secret version với hệ thống quản lý tương ứng. Nếu một trường không khớp, dừng promotion tiếp theo và điều tra trước khi tăng traffic.

## 9. Checklist trước khi cho phép triển khai

| Kiểm tra | Câu hỏi cần trả lời |
| --- | --- |
| Source | Commit đầy đủ, tag và trạng thái working tree có được ghi nhận không? |
| Artifact | Digest có đến từ registry và khớp artifact đã test không? |
| Build | Pipeline, toolchain, dependency lockfile và provenance có thể truy xuất không? |
| Configuration | GitOps/Helm/Kustomize revision có đúng môi trường đích không? |
| ConfigMap | Có version hoặc hash xác định; thay đổi có kích hoạt rollout đúng cách không? |
| Secret | Secret ID/version hợp lệ, workload có quyền truy cập và hồ sơ không chứa giá trị bí mật không? |
| Database | Migration và schema có tương thích với các phiên bản cùng tồn tại/rollback không? |
| Verification | Test, scan, SBOM và chữ ký có bằng chứng theo policy không? |
| Deployment | Pod template có release ID; sau deploy có thể đối chiếu imageID và config không? |
| Recovery | Có release trước, artifact/config tương ứng và phương án dữ liệu/secret khả thi không? |

Nếu thiếu định danh của một thành phần có ảnh hưởng đến runtime, hồ sơ chưa đủ để chứng minh tổ hợp phát hành. Hãy bổ sung thông tin từ hệ thống nguồn hoặc đánh dấu blocker; không tự suy đoán version từ tên file hay thời điểm sửa gần nhất.

## Ghi nhớ

Một release có thể được mô tả bằng chuỗi liên kết:

```text
Source commit
    -> Build pipeline + locked dependencies
        -> Artifact digest + provenance + SBOM
            -> Environment config revision + secret references
                -> Migration/schema state
                    -> Deployment release ID
                        -> Runtime evidence + test/health observations
```

Khi mọi mắt xích có định danh rõ ràng, đội triển khai biết chính xác thứ mình sắp đưa lên môi trường; đội vận hành biết chính xác thứ đang chạy; và khi có sự cố, họ có thể tìm lại tổ hợp artifact, cấu hình và trạng thái dữ liệu phù hợp để phục hồi. Đây là nền tảng để thực hiện Recreate, Rolling Update, Blue-Green hoặc Canary một cách có kiểm soát.
