# Theo dõi phiên bản image, cấu hình và bằng chứng triển khai

Một Deployment Kubernetes báo `Available=True` chưa đủ để trả lời ba câu hỏi quan trọng của vận hành: **mã nguồn nào tạo ra image đang chạy, cấu hình nào đang được Pod sử dụng và có bằng chứng nào cho thấy đúng phiên bản đã tới môi trường đích?** Nếu image tag bị ghi đè, ConfigMap đổi nhưng Pod chưa khởi động lại, hoặc GitOps báo đồng bộ trong khi Service không có endpoint khỏe, rất dễ kết luận nhầm rằng bản phát hành đã hoàn tất.

Bài thuộc chương **Quản lý manifest** của học phần **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Trong phạm vi điều phối Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling, chúng ta thiết kế quy trình theo dõi **trạng thái mong muốn**, kiểm chứng **trạng thái thực tế** và lưu bằng chứng phục vụ kiểm toán, chẩn đoán sự cố, triển khai an toàn và rollback. Các tên `shop`, `catalog`, đường dẫn Git, image và digest trong ví dụ chỉ để minh họa, phải thay theo hệ thống thật.

Sau bài này, người học có thể:

- Phân biệt tag, digest, `imageID`, Git commit, Helm chart version, Kubernetes `generation`, Deployment revision và `resourceVersion`.
- Gắn danh tính bản phát hành và cấu hình vào manifest mà không làm lộ Secret; bảo đảm thay đổi cấu hình kích hoạt rollout khi cần.
- Thu thập chuỗi bằng chứng từ mã nguồn → CI build → manifest đã render → API server → Pod/Service thực tế → tín hiệu người dùng.
- Kiểm tra drift và sai khác giữa GitOps/Helm, Deployment, ReplicaSet, Pod, container image runtime và dữ liệu cấu hình.
- Thiết kế kiểm tra trước/sau triển khai, tiêu chí phát hành, lưu trữ bằng chứng và rollback không dựa vào một chỉ số đơn lẻ.

## 1. Chuỗi truy vết một lần triển khai

```text
Git commit + review/approval
          |
          v
CI build + test + SBOM + provenance
          |
          v
Container registry (immutable image digest)
          |
          v
GitOps/Helm/Kustomize render (manifest + config version)
          |
          v
Kubernetes API server (Deployment desired state)
          |
          v
Deployment -> ReplicaSet -> Pods -> container runtime
          |
          v
Service/Ingress/Gateway -> request thật -> SLO/metrics
          |
          v
Release evidence: ai/khi nào/cái gì/ở đâu/kết quả
```

Mỗi mũi tên là một **ranh giới cần xác minh**. Lệnh `helm upgrade` hoặc `kubectl apply` trả exit code 0 mới chứng minh API chấp nhận thao tác tương ứng, **chưa chứng minh** rollout đã hoàn tất, container chạy image kỳ vọng hay người dùng truy cập được dịch vụ.

| Loại bằng chứng | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Source | Ý định triển khai xuất phát từ đâu? | Git repository, commit SHA, pull request được duyệt |
| Build | Artifact được tạo bằng cái gì? | CI run ID, builder identity, source SHA, image digest, test/SBOM |
| Desired manifest | Bản phát hành yêu cầu Kubernetes làm gì? | Manifest render từ Helm/Kustomize, image digest, ConfigMap/Secret references |
| API accepted | API server có nhận cấu hình không? | Server-side validation, apply result, Deployment `generation` |
| Reconciled/ready | Controller có đưa workload tới trạng thái mong muốn không? | `observedGeneration`, ReplicaSet, số Pod updated/ready/available |
| Runtime | Container thực sự dùng image nào? | Pod `spec.containers[].image`, `status.containerStatuses[].imageID` |
| User impact | Bản mới phục vụ người dùng ra sao? | Smoke test, endpoint Service, p95/p99 latency, error rate, logs/traces |

Để điều tra sự cố một tháng sau, cần nối các lớp đó bằng **release ID** hoặc danh tính tương đương. Chỉ chụp screenshot dashboard hoặc nhớ rằng “đã deploy bản mới” không đủ truy vết.

## 2. Những khái niệm phiên bản dễ bị nhầm

| Giá trị | Đại diện cho | Không nên suy ra |
| --- | --- | --- |
| Git commit SHA | Phiên bản mã nguồn hoặc repository cấu hình | Không tự chứng minh image được build từ commit đó |
| Image tag như `v1.4.2` | Tên tham chiếu image trong registry, có thể bị ghi đè nếu registry/policy cho phép | Không mặc định bất biến hoặc đảm bảo mọi Pod nhận cùng bytes |
| Image digest `sha256:...` | Nội dung đối tượng OCI image/manifest được hash | Không tự chứng minh nguồn build đáng tin hoặc image không có lỗ hổng |
| Pod `imageID` | Định danh image runtime đã kéo/chạy theo CRI | Có thể không giống hệt digest của OCI manifest list đa kiến trúc |
| Helm chart `version` | Phiên bản gói chart và template | Không nhất thiết bằng application version hay digest của image |
| Helm `appVersion` | Metadata phiên bản ứng dụng do chart khai báo | Helm không tự bắt buộc image/tag phải trùng trường này |
| Deployment `metadata.generation` | Thế hệ cấu hình mong muốn của đối tượng | Không phải số lần CI phát hành hoặc bằng chứng Pods đã ready |
| Deployment `status.observedGeneration` | Thế hệ đã được Deployment controller quan sát | Không riêng nó chứng minh rollout hoàn tất và request thành công |
| Deployment/ReplicaSet revision | Thứ tự lịch sử Pod template do Deployment quản lý | Không phải phiên bản Git, không chứa đầy đủ ConfigMap/Secret/PV |
| Kubernetes `metadata.resourceVersion` | Token kiểm soát phiên bản tài nguyên trong API/storage | Không phải release ID, timestamp hoặc số tăng liên tục dùng để so business version |

**Khuyến nghị thực hành:** dùng **digest** làm định danh image trong manifest production, giữ **Git commit SHA** cho source và cấu hình, có **release ID** để nối CI/CD với thay đổi Kubernetes, rồi kiểm tra `imageID` cùng trạng thái thực tế. Mỗi giá trị trả lời một câu hỏi riêng.

### 2.1. Vì sao tag có thể làm lệch bản phát hành?

Giả sử manifest dùng `registry.example.org/platform/catalog:stable`. Hôm nay tag `stable` trỏ tới image A; ngày mai pipeline đẩy image B lên cùng tag. Pod cũ có thể vẫn chạy A, Pod mới do autoscaling có thể kéo B. Cùng một Deployment và cùng `spec.image: ...:stable` nhưng hai Pod chạy bytes khác nhau.

`imagePullPolicy: Always` yêu cầu runtime kiểm tra image khi tạo container, **không khóa tag** vào một digest cố định. `IfNotPresent` cũng không bảo đảm nhất quán nếu tag có thể đổi và cache image khác nhau giữa node. Vì vậy nên quản lý tag bất biến ở registry và/hoặc pin digest:

```yaml
# Digest giả dùng cho bài học; không phải image có thể triển khai.
image: registry.example.org/platform/catalog@sha256:1111111111111111111111111111111111111111111111111111111111111111
```

Trong registry hỗ trợ nhiều kiến trúc CPU, một reference digest có thể trỏ đến **OCI image index/manifest list**; container runtime sau đó chọn platform-specific image. `imageID` có thể thể hiện digest của manifest/platform hoặc hình thức do runtime quyết định. Khi đối soát, cần hiểu cấu trúc artifact và node architecture, **không ép so sánh chuỗi bằng nhau trong mọi trường hợp**.

### 2.2. Digest không thay thế xác thực chuỗi cung ứng

Digest chứng minh nội dung tham chiếu là nhất quán theo hash, không chứng minh **ai** đã build hay build từ source nào. Để nâng độ tin cậy, CI/CD có thể bổ sung:

- Chứng thực provenance/attestation chứa nguồn Git, builder identity, CI run ID, subject image digest và quy trình build.
- Chữ ký image/attestation được kiểm tra theo chính sách khóa hoặc identity đáng tin; không tin metadata tự khai báo trong image như bằng chứng độc lập.
- SBOM và kết quả quét lỗ hổng/giấy phép gắn với **đúng digest**; SBOM của tag cũ không chứng minh artifact hiện tại.
- Admission policy hoặc bước kiểm soát release để từ chối image không đạt yêu cầu; ghi lại policy version và kết quả kiểm chứng.

Các công cụ ký, SBOM hay attestations phụ thuộc chuỗi cung ứng của tổ chức, không mặc định có sẵn trong Kubernetes. Mục tiêu học là **gắn bằng chứng với artifact bất biến và kiểm tra nguồn tin**, không chỉ thêm một annotation `verified: true` do bất kỳ ai cũng có thể sửa.

## 3. Gắn danh tính bản phát hành vào manifest

Đặt metadata truy vết trên Deployment và **Pod template** giúp liên hệ cả controller lẫn Pod được tạo. Ví dụ phiên bản minh họa dưới đây cố ý sử dụng image digest giả, giá trị commit giả và một ConfigMap được đánh phiên bản; không chạy nguyên văn trên cluster thật.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config-v12
  namespace: shop
  labels:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/part-of: storefront
  annotations:
    delivery.example.org/config-revision: "12"
immutable: true
data:
  LOG_LEVEL: "info"
  FEATURE_SEARCH: "enabled"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
  labels:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/part-of: storefront
  annotations:
    delivery.example.org/release-id: "2026-11-29.1"
    delivery.example.org/git-revision: "0123456789abcdef0123456789abcdef01234567"
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog
        app.kubernetes.io/part-of: storefront
        app.kubernetes.io/version: "1.4.2"
      annotations:
        delivery.example.org/release-id: "2026-11-29.1"
        delivery.example.org/config-revision: "12"
    spec:
      containers:
        - name: catalog
          image: registry.example.org/platform/catalog@sha256:1111111111111111111111111111111111111111111111111111111111111111
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: catalog-config-v12
          env:
            - name: API_TOKEN
              valueFrom:
                secretKeyRef:
                  name: catalog-credentials
                  key: api-token
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
```

Manifest giả định namespace `shop` và Secret `catalog-credentials` đã tồn tại. Endpoint `/ready` phải được ứng dụng triển khai thật. Một Service `catalog` riêng cần selector trỏ tới `app.kubernetes.io/name: catalog` và `targetPort: 8080` để kiểm tra end-to-end; YAML này tập trung vào image/cấu hình và không tạo Service.

Những điểm cần đọc từ ví dụ:

- **`spec.template` là mốc rollout:** thay image, tên ConfigMap hoặc annotation trên Pod template thường tạo Pod template mới, từ đó Deployment tạo ReplicaSet mới. Chỉ đổi annotation trên `metadata` của Deployment **không nhất thiết** tạo Pod mới.
- **Release ID và Git SHA** là nhãn truy vết do pipeline ghi, không là chứng thực bảo mật độc lập. CI phải kiểm tra chúng khớp source/artifact đã duyệt.
- **`ConfigMap` có tên versioned và `immutable: true`:** muốn thay nội dung, tạo `catalog-config-v13` rồi sửa tham chiếu trong Pod template. Không cố update nội dung ConfigMap bất biến.
- **Secret chỉ được tham chiếu bằng tên/khóa:** không chép token vào ConfigMap, annotation, log hay manifest public. Chính sách quản lý phiên bản Secret cần độc lập.
- **Selector của Deployment phải ổn định:** không đổi `spec.selector` cho mỗi release; chỉ đổi các trường trong Pod template phù hợp, vì selector là trường bất biến ở `apps/v1` đối với Deployment đang tồn tại.

### 3.1. Những annotation nên và không nên có

Một số metadata có ích: `release-id`, Git commit SHA, CI run ID, cấu hình phiên bản, tên artifact hoặc URL tới bản ghi release nội bộ đã xác thực. Nên giữ độ dài hợp lý, không lưu URL chứa bearer token/credential và không ghi toàn bộ nội dung Secret vào annotation.

Khi dùng nhãn/annotation để giúp truy vết, cần nhớ chúng **có thể được sửa bởi người có quyền ghi Kubernetes object**. Nguồn đáng tin hơn phải là audit trail, log CI có bảo vệ, chữ ký/attestation đã kiểm tra và chính sách RBAC/admission phù hợp. Kubernetes không tự xác nhận Git commit ghi trong annotation tương ứng với nội dung container.

## 4. Quản lý thay đổi ConfigMap và Secret một cách có thể tái hiện

Image cố định chưa đủ nếu cấu hình thay đổi ngoài luồng. Một Pod khởi chạy image digest X nhưng dùng ConfigMap/Secret khác có thể hoạt động khác hoàn toàn. Với cấu hình, cần theo dõi **phiên bản tham chiếu, cách cập nhật, lúc Pod nhận cấu hình và cách kiểm chứng**.

| Cách dùng cấu hình | Khi cập nhật ConfigMap/Secret | Điều phải theo dõi |
| --- | --- | --- |
| `env`/`envFrom` | Giá trị môi trường được chụp khi container bắt đầu; đổi object không tự đổi env của container đang chạy | Phải rollout/restart Pod khi cần dùng bản mới |
| Volume mount thông thường | Nội dung projected volume có thể được kubelet cập nhật sau một độ trễ; ứng dụng có thể cần reload | Không mặc định ứng dụng tự nạp lại config; kiểm thử cache/reload |
| Mount bằng `subPath` | Không nhận các cập nhật tự động của ConfigMap/Secret theo cách mount thông thường | Cần tạo Pod mới nếu muốn nhận file mới |
| ConfigMap/Secret `immutable: true` | Không cập nhật `data`/`binaryData` của object đã tạo theo cách thông thường | Tạo object phiên bản mới, đổi reference và giữ retention/cleanup |
| External Secrets/CSI/provider | Dữ liệu có thể được đồng bộ hoặc rotate theo controller riêng | Đối chiếu version provider, đồng bộ Secret/Kubernetes và thời điểm ứng dụng reload |

### 4.1. Chiến lược versioned name

Với dữ liệu không nhạy cảm, dùng `catalog-config-v12`, `catalog-config-v13` khiến manifest chỉ ra chính xác cấu hình nào được tham chiếu. Nếu thay đổi ConfigMap nhưng Deployment vẫn chỉ `envFrom: catalog-config-v12`, các Pod cũ và mới vẫn lấy cùng bản `v12`. Khi nâng lên `v13`, sửa tham chiếu của Pod template, làm cho rollout được quản lý.

Helm/Kustomize có thể sinh tên ConfigMap có hậu tố hash dựa trên nội dung nếu được cấu hình tương ứng. Với Kustomize `configMapGenerator`, generator có thể tạo tên chứa hash và tự viết lại một số tham chiếu được nhận diện. Cần **kiểm tra manifest cuối sau render**, nhất là với CRD hoặc cấu trúc reference tùy biến; không giả định mọi tham chiếu đều được cập nhật tự động.

### 4.2. Chiến lược checksum trên Pod template

Một cách khác là giữ tên ConfigMap/Secret rồi thay annotation của Pod template khi dữ liệu cấu hình đổi:

```yaml
spec:
  template:
    metadata:
      annotations:
        delivery.example.org/config-revision: "sha256-of-rendered-nonsecret-config"
```

Chuỗi trong ví dụ là **placeholder**, không phải digest thực. Pipeline cần tính phiên bản/checksum một cách ổn định từ đúng cấu hình đã render. Nếu cấu hình nằm trong Helm template, `checksum/config` là mẫu thường thấy; nhưng khi template/render biến đổi theo môi trường, hash phải bám vào **đầu ra thực tế được triển khai**, không bám nhầm file nguồn chưa được thay giá trị.

Với Secret, tránh công khai hash của giá trị bí mật có entropy thấp vì hash có thể tạo tín hiệu để dò đoán. Có thể dùng **version ID không tiết lộ nội dung**, tên Secret phiên bản hoặc metadata xác minh nội bộ được bảo vệ. Dù dùng chiến lược nào, phải bảo đảm việc rotate Secret đến được Pod và ứng dụng có thể sử dụng giá trị mới mà không tạo gián đoạn ngoài ý muốn.

### 4.3. Source of truth cho Secret

Không đưa Secret plaintext vào Git, log CI, issue, annotation, Docker build ARG hoặc file manifest chia sẻ rộng. Những mô hình có thể áp dụng tùy tổ chức gồm Secret manager bên ngoài, External Secrets Operator, Sealed Secrets hoặc giải pháp mã hóa Git có quy trình quản lý khóa. Mỗi giải pháp có **phụ thuộc và độ trễ đồng bộ riêng**, cần tính vào việc xác minh release và kế hoạch phục hồi.

Ngoài việc hạn chế đọc Secret bằng RBAC, cân nhắc mã hóa dữ liệu tại API server/etcd, quyền truy cập registry/build pipeline, audit và vòng đời rotation. **Không in `kubectl get secret -o yaml` vào release log** để chứng minh cấu hình đúng. Bằng chứng an toàn chỉ nên ghi secret reference, phiên bản/ID đã được phê duyệt, thời điểm đồng bộ và kiểm tra chức năng không làm lộ giá trị.

## 5. Helm, Kustomize và YAML thuần: bản nào mới là bản thực sự triển khai?

Với môi trường dùng template/overlay, Git có thể chứa template chứ không phải manifest cuối cùng. Ví dụ file `values-prod.yaml` khai báo image/tag, nhưng template chọn nhánh khác theo capabilities của cluster; hoặc Kustomize overlay thêm annotation khiến Pod template thay đổi. Do đó cần theo dõi **source revision và rendered manifest**.

### 5.1. Kiểm tra Kustomize

```bash
# Chạy trong repository quản lý cấu hình, đường dẫn ví dụ.
kubectl kustomize ./deploy/overlays/prod

# Nếu pipeline cho phép, kiểm tra thay đổi trên staging đúng phiên bản:
kubectl --context staging -n shop diff -k ./deploy/overlays/prod
```

Lệnh `kubectl kustomize` chỉ render; `kubectl diff -k` so cấu hình dự định với trạng thái trên **cluster đã chọn**, nên phải xác minh context. Kết quả `kubectl diff` có thể trả exit code khác 0 khi phát hiện khác biệt, không đồng nghĩa lỗi kỹ thuật. Với tài nguyên có dữ liệu nhạy cảm, kết quả diff có thể lộ giá trị; chỉ lưu trong hệ thống artifact hạn chế truy cập hoặc dùng bản đã được redact phù hợp.

### 5.2. Kiểm tra Helm

```bash
# Render chart tại source; dùng đúng values của môi trường thật.
helm template catalog ./charts/catalog --namespace shop \
  --values ./environments/prod/values.yaml

# Chỉ quan sát release đang được Helm quản lý khi đã xác định namespace:
helm -n shop list
helm -n shop status catalog
helm -n shop history catalog
```

Helm chart version, `appVersion`, values, dependency chart và capabilities của cluster đều có thể ảnh hưởng render. Để **tái hiện chính xác**, phải ghi chart package/digest hoặc commit của chart, phiên bản Helm, release name, namespace, values version và phiên bản Kubernetes đích nếu template phụ thuộc vào nó. `helm get manifest`/`helm get values` có thể chứa thông tin nhạy cảm; không đưa trực tiếp vào log công khai.

Helm release history giúp biết release revision và trạng thái Helm ghi nhận; **không tự chứng minh Pod đang chạy đúng image**. Tương tự, một trạng thái GitOps `Synced` thường biểu thị việc bộ điều khiển đồng bộ desired objects theo tiêu chí của chính công cụ đó; nó khác với `Healthy`, readiness hoặc việc request người dùng thành công. Khi trình bày bằng chứng, ghi rõ định nghĩa trạng thái theo tool đang dùng.

### 5.3. Kiểm tra ở API server trước khi ghi

```bash
kubectl config current-context

# Trên cluster staging thích hợp, kiểm tra manifest đã render.
kubectl --context staging -n shop apply \
  --dry-run=server -f ./rendered/

# So với trạng thái đang có; lệnh xem diff không tự apply.
kubectl --context staging -n shop diff -f ./rendered/
```

`./rendered/` là thư mục đầu ra minh họa của CI (có thể được sinh tạm trong pipeline). `--dry-run=server` xác thực với **API server của cluster kết nối tới**, gồm phần admission có hỗ trợ dry-run; nó không xác nhận image tồn tại, ứng dụng khởi động được hay rollout giữ SLO. Kết quả cần được chạy trong môi trường tương thích phiên bản Kubernetes, CRD và admission webhooks của production. Nếu namespace được khai báo trong YAML khác `-n shop`, phải xử lý nhất quán; đừng dựa vào `-n` để tự sửa namespace trong manifest.

## 6. Thu bằng chứng theo từng giai đoạn phát hành

Một release evidence record nên là tập thông tin có cấu trúc đủ để trả lời **ai triển khai cái gì, từ nguồn nào, vào đâu, khi nào, có đạt tiêu chí hay không**. Đừng nhầm bản ghi phát hành với cả tập hợp dữ liệu nhạy cảm từ cluster.

| Giai đoạn | Bằng chứng nên lưu | Kiểm chứng bắt buộc |
| --- | --- | --- |
| Review | Pull request/change request ID, reviewer, merge commit | Đúng branch/repository được phê duyệt |
| Build | CI run ID, builder, source commit, dependency lock, digest image | Digest push lên registry khớp artifact build; tests/scan/attestation theo chính sách |
| Manifest | GitOps commit, Helm chart revision/values, Kustomize overlay, rendered manifest hash | Image và config reference đúng digest/version; validation pass |
| Pre-deploy | Cluster identity, namespace, phiên bản API, quota/capacity, health baseline | Không nhầm cluster; có điều kiện tiến hành và rollback |
| Apply/sync | Tool, operator/service account, thời điểm, API response, diff/desired generation | API server nhận manifest; field ownership không conflict bất thường |
| Rollout | Deployment generation, observedGeneration, ReplicaSet revision, updated/ready/available pods | Pod mới thực sự ready, số replica và strategy đạt yêu cầu |
| Runtime | Spec image, runtime `imageID` cho từng Pod/container, config reference, node/zone | Không có Pod ngoài kỳ vọng hoặc image khác do tag mutable |
| User verification | Smoke test, route/TLS, Service endpoint, latency/error/trace trước và sau | SLO đạt qua thời gian quan sát đủ dài |
| Closure | Kết quả release, link tới log/metrics có hạn chế quyền, rollback decision | Bản ghi có retention, audit và tính toàn vẹn phù hợp |

Tránh lưu token của CI, kubeconfig, private key, nội dung Secret hoặc YAML chứa plaintext vào hệ thống evidence. Với dữ liệu có retention ngắn như Events/Pod logs, cần chuyển bản ghi **được lọc/redact** tới kho quan sát/audit đã được phê duyệt nếu yêu cầu truy vết lâu dài.

### 6.1. Mẫu bản ghi phát hành tối thiểu

```yaml
# Đây là định dạng minh họa cho hệ thống release evidence, KHÔNG phải Kubernetes API object.
releaseId: "2026-11-29.1"
service: catalog
environment: prod
clusterId: "prod-cluster-example"
namespace: shop
source:
  repository: "git.example.org/platform/catalog"
  commit: "0123456789abcdef0123456789abcdef01234567"
build:
  ciRunId: "ci-2841"
  imageDigest: "sha256:1111111111111111111111111111111111111111111111111111111111111111"
desired:
  manifestRevision: "gitops-commit-example"
  configRevision: "12"
  helmChartVersion: "2.3.0"
observed:
  deploymentGeneration: 18
  observedGeneration: 18
  updatedReplicas: 3
  readyReplicas: 3
  availableReplicas: 3
verification:
  rolloutStatus: "passed"
  smokeTest: "passed"
  sloCheck: "passed"
result: "accepted"
```

Các giá trị trên là **dữ liệu giả**, không phải bằng chứng đã thực hiện một deploy thật. `clusterId` là định danh nội bộ ổn định do tổ chức đặt; tên context có thể đổi và không nên là chứng cứ duy nhất. Với runtime digest, bằng chứng chi tiết nên ghi theo danh sách Pod/container thay vì chỉ một giá trị nếu workload có sidecar hoặc đa kiến trúc.

Một bản ghi do pipeline tự đánh dấu `passed` vẫn cần **log kiểm chứng hoặc liên kết tới hệ thống đáng tin**. Tùy yêu cầu kiểm toán, lưu checksum/chữ ký của manifest render và evidence bundle ở kho bất biến hoặc có audit trail để phát hiện chỉnh sửa sau này.

## 7. Lệnh kiểm chứng bản đang chạy trên Kubernetes

Ví dụ Deployment tên `catalog` trong namespace `shop`, sau khi đã xác nhận cluster context và quyền read. Các lệnh dưới đây đều quan sát; không làm thay đổi workload.

### 7.1. Chứng minh API server đã nhận desired state

```bash
kubectl config current-context
kubectl -n shop get deployment catalog -o wide
kubectl -n shop describe deployment catalog

# So thế hệ mong muốn với thế hệ Deployment controller đã quan sát.
kubectl -n shop get deployment catalog \
  -o jsonpath='{.metadata.generation}{"\t"}{.status.observedGeneration}{"\t"}{.status.updatedReplicas}{"\t"}{.status.readyReplicas}{"\t"}{.status.availableReplicas}{"\n"}'

kubectl -n shop rollout status deployment/catalog --timeout=5m
```

`observedGeneration` bằng `generation` cho thấy Deployment controller đã xử lý cấu hình hiện hành; riêng điều đó **chưa chứng minh** 3/3 replica đã ready hoặc request end-to-end thành công. `rollout status` có thể theo dõi một rollout đang thay đổi nếu không khóa rõ revision; trong kịch bản có pipeline cạnh tranh, cần lưu thêm identity/revision và kiểm tra không có triển khai khác chen vào.

### 7.2. Truy vết Deployment → ReplicaSet → Pod

```bash
kubectl -n shop get replicasets -l app.kubernetes.io/name=catalog -o wide
kubectl -n shop get pods -l app.kubernetes.io/name=catalog -o wide

# Đọc image được yêu cầu và imageID mà runtime báo cho từng container.
kubectl -n shop get pods -l app.kubernetes.io/name=catalog \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .spec.containers[*]}{.name}{"="}{.image}{" "}{end}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'

kubectl -n shop rollout history deployment/catalog
```

Hãy xác minh Pod thực sự là **child của Deployment/ReplicaSet mong muốn** bằng owner references và Pod labels, không chỉ tin nhãn có thể trùng giữa workload. Trong rolling update, Pod cũ và mới có thể cùng tồn tại; các Pod đã `Terminating` hoặc chưa ready không nên bị tính như năng lực ổn định.

`rollout history` và annotation `deployment.kubernetes.io/revision` hỗ trợ truy vết lịch sử Pod template còn được giữ. Chúng không giữ vô hạn: `revisionHistoryLimit` và cleanup có thể loại ReplicaSet cũ, và lịch sử Deployment không chứa đầy đủ giá trị ConfigMap/Secret đang tham chiếu. Để khôi phục đúng release, cần lưu manifest render/config references ngoài cluster.

### 7.3. Chứng minh Pod mới thực sự phục vụ qua Service

```bash
kubectl -n shop get service catalog
kubectl -n shop get endpointslice \
  -l kubernetes.io/service-name=catalog
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl -n shop get hpa
```

Kiểm tra EndpointSlice có endpoint **ready**, đúng Pod và cổng, và thực hiện smoke test với hostname/path/TLS thực tế từ góc nhìn client. `kubectl get endpointslice` cho thấy một phần trạng thái phân phối traffic nhưng không chứng minh firewall, DNS, ingress hoặc ứng dụng ngoài đều hoạt động. Đối chiếu latency, error rate, throughput và logs/traces với baseline trước deploy.

HPA có thể thay đổi số replica trong khi release đang diễn ra; `spec.replicas` không nên được hiểu là giá trị cố định mà GitOps phải liên tục ép về nếu HPA có quyền quản lý. `kubectl get hpa` và điều kiện Deployment giúp phân biệt biến động replica hợp lệ với drift thật.

### 7.4. Ghi nhận bằng chứng mà không lộ dữ liệu bí mật

Thu metadata như namespace, UID, generation, owner references, release annotations, image references và kết quả kiểm thử. Nếu cần archive output `kubectl get -o yaml` hoặc `helm get manifest`, phải lọc/redact trường nhạy cảm và bảo vệ kho lưu trữ; nội dung Secret `data` được base64 **không phải mã hóa an toàn**. Không coi lệnh `kubectl describe` là đầu ra mặc định luôn an toàn để công khai: annotations hoặc Events có thể chứa thông tin nhạy cảm do ứng dụng/công cụ khác ghi.

## 8. Phân biệt drift có hại với thay đổi hợp lệ từ controller

**Configuration drift** là sai khác giữa desired state đã phê duyệt và observed state đang chạy. Nhưng Kubernetes là hệ thống nhiều controller cùng ghi dữ liệu; không phải mọi khác biệt trong YAML đều là vi phạm.

| Trường hợp | Có phải drift cần xử lý? | Lý do |
| --- | --- | --- |
| Image Deployment bị sửa thủ công từ digest X sang Y ngoài pipeline | Thường có | Sai khác source of truth, có thể vượt quy trình phê duyệt |
| HPA tăng replica theo CPU trong phạm vi đã thiết kế | Thường không | Đây là hành vi autoscaling hợp lệ nếu quyền sở hữu replica đã được quy định |
| API server thêm giá trị mặc định/field `status` | Không tự động coi là drift | Admission và controller có quyền quản lý trường của mình |
| Sidecar injected bởi admission webhook được cho phép | Cần đối chiếu policy, không chỉ diff text | Actual Pod có thêm container theo chính sách; vẫn phải truy vết phiên bản sidecar |
| ConfigMap được sửa ngoài Git nhưng Pod vẫn dùng env cũ | Có nguy cơ cao | Desired configuration, object hiện tại và runtime đã lệch nhau |
| Người vận hành `kubectl set image` để chữa sự cố nhưng không đưa về Git | Có nếu Git là nguồn chuẩn | GitOps có thể ghi đè lại; phải đưa thay đổi khẩn cấp về source |

Sử dụng `managedFields` và Server-Side Apply để hiểu **field manager nào quản lý trường nào** khi cần. `kubectl.kubernetes.io/last-applied-configuration` chỉ là annotation của kiểu apply phía client trong một số workflow, có thể thiếu, cũ hoặc chứa dữ liệu nhạy cảm; không phải nguồn bằng chứng phát hành đáng tin duy nhất.

### 8.1. Kiểm tra sai lệch theo ba lớp

1. **Source ↔ rendered:** kết quả Helm/Kustomize có đúng image digest, config references, namespace, labels, probes và policy như commit đã duyệt không?
2. **Rendered ↔ API object:** các trường do GitOps/CI sở hữu có khớp Deployment/ConfigMap/Service hiện tại không? Đã tính defaulting, admission mutation, SSA ownership và trường do HPA quản lý chưa?
3. **API object ↔ Pod runtime:** ReplicaSet mới đã tạo Pod chưa, `imageID` nào đang chạy, biến cấu hình nào được đọc lúc container khởi động, endpoint đã ready chưa?

Khi gặp drift, điều tra **nguồn ghi** trước khi bấm đồng bộ hoặc ép apply lại. Với GitOps, nên xác định mức auto-sync/self-heal/prune và loại tài nguyên được quản lý; dùng prune bừa bãi có thể xóa ConfigMap/Secret cũ vẫn được Pod hoặc Job tham chiếu.

## 9. Rollback có thể tái hiện cả image lẫn cấu hình

Rollback bằng image cũ nhưng để ConfigMap mới có thể không phục hồi hành vi cũ. Ngược lại, rollback cấu hình mà image hiện tại không tương thích cũng gây lỗi. Một bản phát hành nên được xem là **tập hợp artifact và dependency**:

```text
Release R17:
  source commit       = S17
  image digest        = I17
  rendered manifest   = M17
  config references   = C17
  secret version      = K17 (không lưu giá trị)
  database schema     = D17 / compatibility policy
  controller/policy    = các phiên bản phụ thuộc liên quan
```

Khi cần rollback, phải biết thành phần nào **thực sự có thể quay lại**. Một migration database phá vỡ tương thích, dữ liệu đã ghi sau phát hành, schema CRD đã đổi hoặc Secret đã rotate có thể khiến việc trở về image cũ không an toàn.

| Cơ chế | Hữu ích | Giới hạn quan trọng |
| --- | --- | --- |
| `kubectl rollout undo deployment/catalog` | Quay lại Pod template revision còn được lưu | Không tự restore nội dung ConfigMap/Secret, Service, HPA, database hoặc chart; có thể bị GitOps ghi đè |
| Helm rollback revision | Áp lại trạng thái Helm release được lưu | Phụ thuộc manifest/CRD/API còn tương thích; không tự hoàn tác dữ liệu ngoài Helm |
| Git revert/chọn commit manifest đã duyệt | Phù hợp workflow GitOps, có lịch sử review/audit | Cần render/validate lại theo cluster hiện tại; phải kiểm tra image digest và config reference vẫn tồn tại |
| Canary/traffic rollback | Giảm lưu lượng tới bản đang lỗi | Chỉ hoạt động khi bản trước và các dependency vẫn có khả năng phục vụ |

Một kế hoạch khôi phục tốt ghi **trước deploy**: release trước có image digest nào, manifest/config nào, đường dẫn rollback theo source of truth, thời gian dự kiến, khả năng mở lại traffic, test cần chạy và ai được phép quyết định. Nếu hệ thống dùng GitOps, tránh thao tác rollback bằng `kubectl` rồi để GitOps tự đổi nó trở lại ngay sau đó; cần phối hợp nguồn mong muốn.

## 10. Runbook xác nhận một release trên production

Ví dụ runbook dành cho release `catalog` có ba replica và một Service cùng tên; các giá trị ngưỡng/SLO phải đặt dựa trên hệ thống thật.

### Bước 1 — Xác nhận đầu vào và baseline

Ghi cluster identity, context, namespace, release ID, người phê duyệt, source SHA, image digest, chart/overlay và phiên bản cấu hình. Đối chiếu CI run/artifact chữ ký theo chính sách. Kiểm tra quota, node headroom cho rollout surge, PDB và phụ thuộc bên ngoài. Chụp các metric p95/p99 latency, error rate, success rate, queue/backlog và số replica available trước thay đổi.

### Bước 2 — Xác minh manifest đã render và API schema

Render với đúng values/overlay, kiểm tra không còn image tag mutable ngoài chính sách, ConfigMap/Secret reference đúng, không chứa Secret plaintext và có `metadata` truy vết. Chạy validation/diff trên staging tương thích; khi triển khai production, xác nhận lại context/identity trước khi ghi. Lưu **hash và bản sao bảo vệ** của manifest render, thay vì chỉ nhớ source template.

### Bước 3 — Apply hoặc đồng bộ bằng một cơ chế chủ quản

Để GitOps hoặc pipeline triển khai đã được ủy quyền thực hiện thay đổi; không để nhiều tác nhân cùng cập nhật các trường khác nhau ngoài thiết kế. Ghi tool run ID, timestamp, kết quả admission và trường hợp conflict. Khi API server nhận manifest, chuyển sang chờ controller thay vì tuyên bố release thành công ngay.

### Bước 4 — Kiểm tra generation và runtime image

Quan sát Deployment/ReplicaSet/Pod theo lệnh ở mục 7: `generation`, `observedGeneration`, số updated/ready/available replica; không có Pod `Pending`, `ImagePullBackOff`, `CrashLoopBackOff` hoặc ứng dụng chưa sẵn sàng kéo dài. Đối soát Pod `spec.image` và `imageID` với digest/attestation đã duyệt, tính đến khác biệt manifest list và platform digest nếu có. Xác nhận config revision được Pod template tham chiếu.

### Bước 5 — Kiểm tra lưu lượng và SLO

Đọc Service/EndpointSlice và thực hiện smoke test từ đường vào thực, kiểm tra hostname/TLS/route đúng. Theo dõi một khoảng đủ dài sau rollout để phát hiện lỗi chỉ xuất hiện dưới tải: latency, request error, DB saturation, queue lag, HPA behavior và lỗi tại ingress. Chỉ đánh dấu accepted nếu **tín hiệu dịch vụ** đạt tiêu chí, không chỉ khi Pod đã ready.

### Bước 6 — Đóng release hoặc rollback

Nếu đạt, lưu evidence bundle có timestamp, release ID, đường dẫn audit/CI/metrics và thông tin các Pod/digest đã quan sát, cùng thời điểm đóng. Nếu SLO xấu, dừng đợt tiếp theo/canary, điều tra lỗi theo tầng, thực hiện rollback đã chuẩn bị và đo phục hồi. Không xóa bằng chứng sự cố hoặc sửa release record thành `passed` khi chưa có kiểm chứng.

## 11. Chẩn đoán các sai lệch phổ biến

### 11.1. Hai Pod cùng image tag nhưng hành vi khác nhau

**Triệu chứng:** `kubectl get deployment` hiển thị `catalog:stable`, nhưng một Pod cũ phục vụ khác Pod vừa được HPA tạo. **Giải thích:** tag đã bị ghi đè; runtime kéo digest khác nhau vào những thời điểm khác nhau. **Kiểm tra:** xem `status.containerStatuses[].imageID` từng Pod và lịch sử registry/CI. **Khắc phục:** pin digest vào manifest, dùng tag bất biến và chính sách phát hành bảo vệ registry; rollout được quản lý để đồng nhất Pod.

### 11.2. ConfigMap đã đổi nhưng ứng dụng không nhận tính năng mới

**Triệu chứng:** `kubectl get configmap` cho thấy `FEATURE_SEARCH=enabled`, nhưng Pod vẫn xử lý theo cấu hình cũ. **Giải thích:** ứng dụng đọc giá trị qua biến môi trường khi container bắt đầu; không được cập nhật nóng. **Kiểm tra:** Pod `spec.envFrom`/`env` và thời điểm khởi động, ConfigMap đang tham chiếu, Pod template generation. **Khắc phục:** tạo ConfigMap phiên bản mới/đổi annotation template, thực hiện rolling update có headroom và kiểm tra hành vi sau rollout.

### 11.3. Helm báo deployed nhưng `catalog` không sẵn sàng

**Triệu chứng:** trạng thái Helm hiện `deployed`, Deployment chỉ `1/3` available. **Giải thích:** Helm release và điều kiện sẵn sàng ứng dụng là các lớp khác nhau; tùy cờ triển khai, Helm có thể hoàn tất khi tài nguyên được tạo nhưng workload chưa ready. **Kiểm tra:** `describe deployment`, Pod events, image pull, readiness probes, quota, scheduling và EndpointSlice. **Khắc phục:** khắc phục theo nguyên nhân, đặt wait/timeout/atomic phù hợp cho pipeline, nhưng vẫn kiểm chứng SLO ngoài Kubernetes.

### 11.4. GitOps luôn ghi đè thay đổi khẩn cấp

**Triệu chứng:** người vận hành chạy `kubectl set image` để ứng phó, vài phút sau image quay về phiên bản cũ. **Giải thích:** GitOps tiếp tục đối soát theo Git commit đã duyệt. **Khắc phục:** dùng quy trình emergency change trong source of truth, có audit và phê duyệt; khi cần tạm dừng sync phải có giới hạn thời gian/owner rõ ràng. Đừng coi việc chống lại controller bằng lệnh thủ công lặp lại là chiến lược ổn định.

### 11.5. Release mới đúng image nhưng sai cấu hình Secret

**Triệu chứng:** Pod chạy đúng digest nhưng kết nối database bị từ chối. **Giải thích:** Secret trong cluster hoặc provider đã rotate; env của Pod không được nạp lại hay Secret reference trỏ sai version. **Kiểm tra an toàn:** tên/UID/resourceVersion nếu cần chẩn đoán, trạng thái sync của Secret controller, timestamps rotation và thử chức năng; **không xuất nội dung Secret vào log**. **Khắc phục:** đồng bộ reference và tiến trình reload/rollout, đánh giá credential nào đã hết hiệu lực và kiểm tra lại bằng thử nghiệm ứng dụng.

### 11.6. Rollback Deployment xong nhưng lỗi vẫn còn

**Triệu chứng:** `kubectl rollout undo` hoàn tất, image trở về bản cũ nhưng request vẫn lỗi. **Giải thích:** ConfigMap, Secret, DB schema, Service rule hoặc state ngoài Pod template không tự rollback. **Khắc phục:** so evidence của release trước với hệ thống hiện tại, chỉ phục hồi những phần tương thích, kiểm tra quyền/route/storage/downstream và phối hợp GitOps để giữ desired state đã được phê duyệt.

## 12. Checklist thực hành và bài tập

| Câu hỏi kiểm tra | Điều kiện hoàn thành |
| --- | --- |
| Đã biết Git source và CI run nào tạo image chưa? | Có commit, builder, artifact digest và liên kết audit đáng tin |
| Image được tham chiếu bất biến không? | Digest được pin hoặc registry có chính sách tag bất biến tương đương và được kiểm chứng |
| Manifest cuối đã được lưu/kiểm tra chưa? | Có bản render đúng môi trường, hash/validation/diff có kiểm soát |
| ConfigMap/Secret có thể truy vết không? | Có reference/ID/version, không công khai giá trị Secret, cơ chế rollout/reload rõ |
| API server đã nhận desired state đúng thế hệ chưa? | Generation và observedGeneration phù hợp, không có lỗi admission/conflict |
| Pod chạy artifact mong đợi chưa? | Owner/ReplicaSet đúng, Pod spec.image và runtime imageID được đối chiếu |
| Service đang phục vụ đúng bản chưa? | Endpoint ready và smoke test, latency/error/SLO đạt |
| Drift được xử lý đúng nguồn chưa? | Phân biệt field của HPA/admission với thay đổi trái phép, source of truth nhất quán |
| Rollback có tái hiện được không? | Có image, manifest, config, Secret version/reference, điều kiện dữ liệu và test phục hồi |
| Bằng chứng có an toàn và tra cứu được không? | Metadata/attestation/metrics có audit, retention, không lộ khóa hoặc Secret |

### Câu hỏi tự luyện

1. Hai Pod có cùng `spec.image: catalog:stable` nhưng `imageID` khác nhau. Điều gì có thể đã xảy ra, và vì sao `imagePullPolicy: Always` không bảo đảm bản phát hành nhất quán?
2. Một Deployment có `metadata.generation=18` và `status.observedGeneration=18`, nhưng `availableReplicas=1/3`. Có thể đánh dấu release thành công chưa? Cần điều tra những tầng nào?
3. Một ConfigMap dùng qua `envFrom` được cập nhật tại API server. Vì sao Pod đang chạy vẫn đọc giá trị cũ? Hãy nêu hai chiến lược đổi cấu hình có khả năng truy vết.
4. Helm chart `version=2.3.0`, `appVersion=1.4.2`, image digest `sha256:...` và Git commit `S17` thể hiện những gì khác nhau? Những trường nào cần có trong bản ghi phát hành?
5. GitOps báo `Synced` nhưng Service không có endpoint ready. Bạn cần đối chiếu bằng chứng gì từ Deployment, ReplicaSet, Pod, Service và quan sát người dùng?
6. Vì sao dùng `kubectl rollout undo` chưa đủ để hoàn tác ConfigMap, Secret và schema database? Khi nào cần dùng Git revert hoặc traffic rollback?
7. Nếu muốn lưu bằng chứng một lần rotation Secret mà không làm lộ giá trị, nên lưu thông tin nào? Những đầu ra nào tuyệt đối không nên xuất vào log CI công khai?
8. Hãy thiết kế một release evidence record cho hai môi trường `staging` và `prod` sao cho biết được cùng image digest được triển khai với các config revision khác nhau và kết quả smoke test tương ứng.

### Tài liệu tham khảo

- [Kubernetes: Images](https://kubernetes.io/docs/concepts/containers/images/) — tag, digest, pull policy và việc dùng image container.
- [Kubernetes: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rollout, ReplicaSet, revision và trạng thái Deployment.
- [Kubernetes: ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) — cách cấu hình được đưa vào Pod và cơ chế cập nhật.
- [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — quản lý dữ liệu nhạy cảm và tham chiếu trong workload.
- [Kubernetes: Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/) — quản lý trường và xung đột quyền sở hữu manifest.
- [Kubernetes: Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/) — render/transform và cấu hình theo môi trường.

**Tiêu chí hoàn thành:** một bản phát hành có thể được truy vết từ **source commit và image digest bất biến**, qua **manifest/config version đã được phê duyệt**, tới **Deployment/Pod runtime thực sự chạy** và **bằng chứng người dùng được phục vụ ổn định**. Khi gặp drift hoặc sự cố, đội vận hành có đủ dữ liệu để giải thích điều đã thay đổi và khôi phục một trạng thái phù hợp, thay vì chỉ biết rằng lệnh deploy từng báo thành công.
