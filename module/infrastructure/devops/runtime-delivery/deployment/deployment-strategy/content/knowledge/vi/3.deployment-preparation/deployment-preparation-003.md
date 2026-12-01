# Kiểm tra tính nhất quán giữa môi trường kiểm thử và môi trường đích

> **Chương:** Chuẩn bị triển khai  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao một bản phát hành chạy tốt ở môi trường kiểm thử vẫn có thể lỗi khi triển khai vào môi trường đích.
2. Xác định các nhóm cấu hình và điều kiện cần đối chiếu: artifact, runtime, hạ tầng, tài nguyên, dữ liệu, dịch vụ phụ thuộc, mạng, quyền truy cập, bảo mật và quan sát.
3. Phân biệt **tính nhất quán cần thiết** với việc sao chép nguyên trạng mọi dữ liệu và bí mật từ production sang test.
4. Phát hiện và xử lý configuration drift bằng Infrastructure as Code, cấu hình theo môi trường, kiểm tra tự động và quy trình phê duyệt thay đổi.
5. Lập preflight checklist phù hợp với Recreate, Rolling Update, Blue-Green và Canary.
6. Thực hành đối chiếu cấu hình Kubernetes/cloud, đánh giá sai khác và quyết định có đủ điều kiện phát hành hay phải dừng rollout.

## 1. Vì sao phải đối chiếu môi trường trước khi triển khai?

Một bản build vượt qua kiểm thử chỉ chứng minh rằng nó hoạt động trong **những điều kiện đã được kiểm thử**. Nếu môi trường đích khác ở runtime, quyền truy cập, cấu hình mạng, phiên bản database, giới hạn tài nguyên hoặc cách định tuyến traffic, hành vi của cùng một artifact có thể thay đổi.

Ví dụ, API chạy ổn ở staging vì:

- Staging dùng PostgreSQL phiên bản mới, còn production đang ở phiên bản cũ hơn.
- Service account ở staging có quyền đọc object storage rộng hơn quyền thật ở production.
- Staging gọi endpoint sandbox của cổng thanh toán; production dùng endpoint thật và có TLS/client certificate khác.
- Staging chỉ có 20 request/giây; production có giờ cao điểm 1.500 request/giây.
- Staging có đủ CPU nhờ node rảnh; production bị giới hạn bởi quota hoặc node pressure.
- Secret staging chứa khóa kiểm thử hợp lệ, nhưng secret production thiếu một trường hoặc sắp hết hạn.
- Ingress ở staging chuyển tiếp header đúng; proxy production thay đổi header, timeout hoặc giới hạn body.

Những khác biệt này thường không làm build thất bại. Chúng xuất hiện khi ứng dụng khởi động, kết nối dependency, nhận tải thật hoặc thực hiện một nghiệp vụ hiếm gặp.

**Kiểm tra tính nhất quán môi trường** là việc xác nhận môi trường kiểm thử đại diện đủ tốt cho môi trường đích ở các điều kiện có ảnh hưởng đến kết quả triển khai. Mục tiêu là làm cho kết quả kiểm thử có giá trị dự báo, đồng thời phát hiện sai khác đã biết trước khi chuyển traffic.

Sơ đồ luồng kiểm soát:

```mermaid
flowchart TD
    A[Build artifact bất biến] --> B[Định nghĩa cấu hình bằng IaC]
    B --> C[Triển khai vào môi trường kiểm thử]
    C --> D[Kiểm tra chức năng, tải, bảo mật, vận hành]
    D --> E[Đối chiếu với môi trường đích]
    E --> F{Sai khác có ảnh hưởng?}
    F -->|Không, đã có giải trình| G[Preflight PASS]
    F -->|Có hoặc chưa rõ| H[Khắc phục / kiểm thử bổ sung]
    H --> D
    G --> I[Phê duyệt và rollout]
    I --> J[Quan sát health và business metrics]
    J --> K{Đạt ngưỡng phát hành?}
    K -->|Có| L[Tiếp tục / hoàn tất]
    K -->|Không| M[Pause, rollback hoặc forward fix]
```

## 2. Môi trường nhất quán nghĩa là gì?

### 2.1. Tính tương đương có kiểm soát

Các môi trường thường có mục đích và quy mô khác nhau:

| Môi trường | Mục đích thường gặp | Đặc điểm có thể khác |
|---|---|---|
| Development | Phát triển nhanh, debug | Dữ liệu nhỏ, logging chi tiết, dependency giả lập |
| Integration / QA | Kiểm tra tích hợp và hồi quy | Dữ liệu kiểm thử, dịch vụ sandbox, tải vừa phải |
| Staging / Pre-production | Diễn tập gần production | Hạ tầng, topology, policy và quy trình release gần giống production |
| Production | Phục vụ người dùng thật | Dữ liệu thật, tải thật, yêu cầu bảo mật và độ sẵn sàng cao |

Không cần tất cả môi trường có cùng kích thước hoặc cùng dữ liệu. Điều cần giữ nhất quán là **các đặc tính có thể làm thay đổi hành vi** của ứng dụng và quy trình triển khai.

Ví dụ:

- Có thể staging chỉ có 3 node thay vì 20 node, nhưng phải kiểm thử được quota, autoscaling, topology và giới hạn scheduling quan trọng.
- Có thể dùng dữ liệu giả thay dữ liệu production, nhưng phải giữ phân bố kích thước, quan hệ, cardinality và các trường hợp biên có ý nghĩa.
- Có thể dùng payment sandbox, nhưng phải xác nhận giao thức TLS, timeout, retry, định dạng response và xử lý lỗi tương ứng production.
- Có thể dùng ít replica hơn, nhưng phải có bài kiểm tra riêng cho capacity, rolling surge, quorum và failover nếu staging không tái hiện được quy mô thật.

**Nguyên tắc:** khác biệt được phép phải có chủ đích, có người chịu trách nhiệm, có cách kiểm chứng và được ghi lại. Khác biệt không được biết đến là rủi ro.

### 2.2. Bốn cấp độ cần đối chiếu

1. **Artifact parity:** cùng một image/package đã kiểm thử sẽ được đưa đến môi trường đích. Không build lại một artifact khác chỉ vì đổi môi trường.
2. **Configuration parity:** biến môi trường, ConfigMap, Secret, feature flag, tham số runtime, endpoint và policy tương ứng với môi trường đích.
3. **Platform parity:** runtime, hệ điều hành, kiến trúc CPU, Kubernetes/cloud service, ingress, storage, network và phiên bản dependency đủ tương đồng.
4. **Operational parity:** quy trình deploy, health check, quyền truy cập, monitoring, alert, backup, rollback và cách xử lý sự cố đã được diễn tập.

Một môi trường có thể đạt artifact parity nhưng không đạt platform parity. Ví dụ image giống nhau, nhưng production chạy trên kiến trúc CPU khác, runtime kernel khác hoặc có giới hạn syscall chặt hơn. Vì vậy chỉ so sánh tag image là chưa đủ.

### 2.3. Environment parity không phải sao chép production

Không nên sao chép nguyên trạng dữ liệu nhạy cảm hoặc bí mật production sang staging chỉ để làm hai môi trường giống nhau. Thay vào đó:

- Dùng dữ liệu tổng hợp hoặc dữ liệu đã masking/tokenization.
- Cấp secret riêng cho từng môi trường, quản lý bằng secret manager.
- Dùng endpoint sandbox hoặc test tenant cho dịch vụ bên ngoài.
- Giữ cùng cơ chế xác thực, TLS, quyền và luồng truy cập; thay credential theo môi trường.
- Ghi rõ khác biệt về quy mô, dữ liệu, dịch vụ ngoài và cách bù bằng kiểm thử bổ sung.

Parity là **tương đương về hành vi và ràng buộc**, không phải chia sẻ cùng tài khoản, cùng khóa bí mật hay cùng database.

## 3. Những nhóm thành phần phải kiểm tra

### 3.1. Artifact và chuỗi cung ứng phần mềm

Kiểm tra:

- Image/package được kiểm thử có đúng là artifact sẽ phát hành không?
- Image được tham chiếu bằng digest bất biến hay tag có thể bị ghi đè?
- Kiến trúc image có phù hợp node đích (amd64/arm64) không?
- Base image, runtime, thư viện native và chứng thư CA có được đóng gói đúng không?
- SBOM, chữ ký image, provenance và kết quả quét lỗ hổng có đáp ứng policy không?
- Có sidecar, init container, migration job hoặc agent nào dùng version khác không?

Ví dụ, **orders-api:latest** có thể trỏ tới image khác nhau ở hai thời điểm. Dùng digest giúp xác định chính xác artifact:

```yaml
spec:
  template:
    spec:
      containers:
        - name: orders-api
          image: registry.example.com/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
```

Digest trên chỉ là giá trị minh họa. Pipeline phải thay bằng digest thực do registry trả về và lưu lại trong release record.

**Quy tắc phát hành:** build một lần, kiểm thử artifact đó, rồi promote cùng digest qua staging và production. Cấu hình môi trường được inject khi deploy; không rebuild source với các biến môi trường khác nhau nếu việc đó tạo ra binary/image khác.

### 3.2. Runtime và nền tảng thực thi

Đối chiếu:

- Phiên bản Kubernetes, container runtime và API resource đang sử dụng.
- Phiên bản ngôn ngữ/runtime: Java/JDK, .NET, Node.js, Python, Go hoặc runtime tương ứng.
- Kiến trúc CPU, hệ điều hành, kernel feature, timezone và locale.
- Cấu hình DNS, service discovery, ingress controller, gateway và load balancer.
- StorageClass, CSI driver, access mode, encryption và snapshot policy.
- CNI, NetworkPolicy, service mesh, sidecar injection và egress gateway.
- Admission policy, Pod Security, seccomp, AppArmor hoặc cơ chế tương đương.
- CRD/operator và version của controller có quản lý workload.

Một manifest có thể hợp lệ trên cluster test nhưng bị từ chối ở cluster đích do API version đã bị loại bỏ, admission policy nghiêm hơn hoặc CRD chưa được cài đặt. Cần kiểm tra cả **khả năng được chấp nhận** lẫn hành vi lúc chạy.

### 3.3. Cấu hình ứng dụng và feature flag

Đối chiếu từng cấu hình có ảnh hưởng đến logic:

- Endpoint database, cache, queue, object storage và dịch vụ bên ngoài.
- Connection pool, timeout, retry, circuit breaker và concurrency.
- CORS, trusted proxy, callback URL, redirect URI và public base URL.
- Feature flag, rollout percentage, allowlist và cấu hình theo tenant.
- Locale, timezone, định dạng tiền tệ và quy tắc xử lý ngày giờ.
- Log level, sampling, tracing, metrics exporter và tên service.
- Giới hạn upload, kích thước message, pagination và batch size.

Không chỉ kiểm tra “biến có tồn tại”. Hãy kiểm tra **giá trị có hợp lệ và phù hợp** với môi trường đích hay không. Ví dụ timeout staging 60 giây trong khi production gateway timeout 30 giây có thể khiến request bị cắt trước khi ứng dụng hoàn tất.

Feature flag cần được quản lý như cấu hình phát hành: biết giá trị ở mỗi môi trường, ai thay đổi, thay đổi lúc nào và có thể khôi phục ra sao. Một flag bật ở staging nhưng tắt ở production có thể khiến bài kiểm thử không bao phủ đúng code path sẽ chạy sau release.

### 3.4. Dữ liệu, schema và dependency

Kiểm tra:

- Phiên bản database, extension, collation, isolation level và timezone.
- Migration đã chạy đến version nào; có tương thích với code cũ và mới không?
- Index, constraint, trigger, stored procedure và quyền database có giống yêu cầu không?
- Cache có cùng eviction policy, TTL và serialization format không?
- Queue/stream có cùng retention, partition, ordering, consumer group và schema registry policy không?
- Object storage có cùng versioning, encryption, lifecycle, ACL và kích thước object giới hạn không?
- Dữ liệu test có đủ các trường hợp null, trùng lặp, bản ghi lớn, lịch sử dài và trạng thái hiếm không?

Không dùng bản dump production không masking. Có thể dùng dữ liệu tổng hợp theo phân bố tương tự, hoặc dữ liệu đã ẩn danh và được phép sử dụng. Cần kiểm thử migration và rollback trên bản sao dữ liệu đại diện trước khi thực hiện ở môi trường đích.

### 3.5. Mạng, bảo mật và quyền truy cập

Các sai khác về quyền và network thường khiến ứng dụng “chạy được ở test nhưng không chạy được ở production”.

Đối chiếu:

- DNS resolution và endpoint thực tế.
- Ingress/egress, firewall, route table, NAT, proxy và NetworkPolicy.
- TLS version, certificate chain, SNI, client certificate và thời hạn chứng thư.
- IAM role, Kubernetes ServiceAccount, RBAC và cloud workload identity.
- Quyền đọc/ghi secret, object, database, queue và registry.
- Cơ chế rotate secret và hành vi khi credential hết hạn.
- Egress allowlist, rate limit, WAF và chính sách bảo vệ API.

Thực hiện kiểm tra bằng danh tính tương đương với workload ở môi trường đích. Kiểm tra bằng tài khoản admin của người vận hành không chứng minh Pod có quyền cần thiết.

### 3.6. Tài nguyên, tải và khả năng mở rộng

Đối chiếu:

- CPU/memory requests và limits, ephemeral storage, file descriptor.
- Node pool, quota, autoscaler, taint/toleration, affinity và topology spread.
- HPA/VPA, metrics adapter, scale-up delay và scale-down stabilization.
- Số replica tối thiểu/tối đa, PodDisruptionBudget và capacity khi rollout.
- Connection pool, số kết nối database, thread pool và queue consumer concurrency.
- Giới hạn cloud service, API rate limit, storage IOPS và network bandwidth.

Staging nhỏ hơn production vẫn có thể kiểm tra logic autoscaling nếu có bài test riêng. Nhưng không thể kết luận capacity production an toàn chỉ dựa vào một bài load test với tải nhỏ. Cần quy đổi theo mục tiêu throughput, concurrency, dữ liệu và headroom.

### 3.7. Health check, logging và khả năng quan sát

Đảm bảo staging và production có cách quan sát tương đương:

- Startup/readiness/liveness probe phản ánh đúng trạng thái.
- Metrics có cùng định nghĩa, label và đơn vị.
- Log có correlation ID, trace ID và thông tin version.
- Dashboard thể hiện error rate, latency p95/p99, saturation và dependency health.
- Alert có ngưỡng, routing, owner và runbook.
- Có thể phân biệt traffic phiên bản cũ/mới trong Blue-Green hoặc Canary.
- Có business metrics: đơn hàng hoàn tất, thanh toán thành công, job xử lý, dữ liệu sai lệch.

Nếu staging không có metrics cần thiết, không thể diễn tập quyết định pause/canary promotion một cách đáng tin cậy.

## 4. Quản lý sai khác bằng Infrastructure as Code

### 4.1. Tách phần dùng chung và phần theo môi trường

Infrastructure as Code (IaC) giúp mô tả hạ tầng và cấu hình có thể xem xét, review, version control và tái tạo. Cách tổ chức phổ biến là:

- **Base/module dùng chung:** Deployment, Service, probe, policy và cấu trúc cấu hình chuẩn.
- **Overlay/environment values:** replica, domain, resource, endpoint, secret reference, autoscaling và tham số theo môi trường.
- **Secret manager:** lưu credential riêng; repo chỉ chứa tên tham chiếu hoặc cấu trúc khai báo.
- **Policy:** kiểm tra image digest, resource limits, label, probe, quyền và cấu hình bắt buộc.

Ví dụ cấu trúc Kustomize:

```text
deploy/
  base/
    deployment.yaml
    service.yaml
    configmap.yaml
    kustomization.yaml
  overlays/
    staging/
      kustomization.yaml
      replica-patch.yaml
      config-patch.yaml
    production/
      kustomization.yaml
      replica-patch.yaml
      config-patch.yaml
```

Base mô tả cấu trúc chung; overlay chỉ chứa các sai khác được phê duyệt. Tránh copy toàn bộ manifest thành hai bản độc lập vì chúng dễ trôi lệch theo thời gian.

### 4.2. Ví dụ Kustomize: dùng chung workload, khác cấu hình có chủ đích

Base:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:placeholder
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
```

Overlay production có thể tăng replica và resource theo tải thực tế, đồng thời tham chiếu cấu hình/secret production:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 6
  template:
    spec:
      containers:
        - name: api
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 1Gi
```

Đây là ví dụ patch minh họa, cần được đặt trong Kustomize overlay và kiểm tra cấu trúc trước khi dùng. Không đặt giá trị secret thật trong file YAML commit vào repository.

### 4.3. Render và so sánh trước khi apply

Với Kustomize:

```bash
kubectl kustomize deploy/overlays/staging
kubectl kustomize deploy/overlays/production
kubectl diff -k deploy/overlays/production
kubectl apply --dry-run=server -k deploy/overlays/production
```

Với Helm, có thể render manifest từ values của môi trường đích trước khi phát hành:

```bash
helm template catalog-api ./chart -f values-production.yaml
helm lint ./chart
kubectl diff -f rendered-production.yaml
```

Các lệnh này giúp nhìn thấy cấu hình sẽ được gửi tới API server. **kubectl diff** không thay thế kiểm tra policy, kiểm thử runtime, dependency hoặc phê duyệt thay đổi. **--dry-run=server** kiểm tra khả năng xử lý request theo API server và admission hiện tại; nó không chứng minh ứng dụng chạy thành công.

### 4.4. Drift detection

**Configuration drift** xảy ra khi trạng thái thực tế khác trạng thái mong muốn trong IaC hoặc release manifest. Drift có thể đến từ:

- Người vận hành sửa trực tiếp bằng **kubectl edit** hoặc console cloud.
- Pipeline khác cập nhật cùng resource.
- Controller/operator thay đổi field do nó quản lý.
- Tham số mặc định thay đổi theo version của chart hoặc platform.
- Secret/ConfigMap được cập nhật ngoài quy trình release.
- Hạ tầng thay đổi thủ công mà không cập nhật code IaC.

Cách quản lý:

1. Chọn một nguồn sự thật cho từng loại cấu hình (GitOps, IaC pipeline hoặc quy trình quản trị tương ứng).
2. Bật audit log và ghi nhận actor, thời điểm, lý do thay đổi.
3. Chạy diff định kỳ và trước release.
4. Phân loại drift: thay đổi hợp lệ do controller, thay đổi được phê duyệt, hay thay đổi ngoài quy trình.
5. Đồng bộ trạng thái mong muốn sau khi xác nhận thay đổi; không tự động ghi đè thay đổi chưa được hiểu rõ.
6. Đưa drift quan trọng thành điều kiện chặn release.

Không phải mọi khác biệt giữa manifest và live object đều là lỗi. Kubernetes controller có thể bổ sung field hoặc cập nhật trạng thái. Cần so sánh đúng phần cấu hình do nhóm sở hữu và hiểu field nào được controller quản lý.

## 5. Ma trận kiểm tra môi trường trước khi phát hành

Dùng ma trận dưới đây làm mẫu; bổ sung owner và bằng chứng theo hệ thống thực tế.

| Nhóm | Kiểm tra ở staging | Đối chiếu môi trường đích | Bằng chứng / tiêu chí đạt |
|---|---|---|---|
| Artifact | Chạy đúng image đã test | Cùng digest, kiến trúc tương thích | Release manifest, digest, SBOM |
| Runtime | Kiểm tra version runtime và API | Version/policy được hỗ trợ | Cluster inventory, runtime report |
| Config | Validate đủ biến và flag | Endpoint/timeout/feature flag đúng | Config diff đã review |
| Secret | Kiểm tra secret reference và quyền đọc | Secret riêng, còn hạn, đúng scope | Secret manager metadata, access test |
| Database | Chạy migration và test tương thích | Version/schema/extension tương thích | Migration report, backup proof |
| Queue/cache | Test retry, TTL, schema | Retention, partition, policy tương ứng | Contract test, config diff |
| Network | Test DNS, TLS, ingress/egress | Route, firewall, certificate, proxy đúng | Connectivity test từ workload identity |
| IAM/RBAC | Chạy bằng service identity | Least privilege đủ cho nghiệp vụ | Access test, policy review |
| Capacity | Load test và rollout thử | Đủ quota, node và headroom | Load report, quota/capacity report |
| Storage | Test mount, access mode, IOPS | StorageClass, encryption, backup | PVC/snapshot/restore test |
| Observability | Dashboard, metrics, alert | Có cùng tín hiệu và routing | Dashboard link, alert test |
| Rollback | Diễn tập về version trước | Đường quay lại và dữ liệu khả thi | Runbook, kết quả diễn tập |
| Change control | Review manifest và approval | Đúng cửa sổ, owner, freeze policy | Change record, approval |

Mỗi hàng nên có trạng thái **PASS**, **FAIL**, **WAIVED** hoặc **NOT APPLICABLE**. WAIVED phải kèm lý do, người phê duyệt, phạm vi ảnh hưởng và biện pháp bù. Không chuyển NOT APPLICABLE thành PASS để làm đẹp báo cáo.

## 6. Liên hệ tính nhất quán môi trường với chiến lược deployment

Các chiến lược khác nhau về cách thay phiên bản và chuyển traffic, nhưng tất cả đều phụ thuộc vào độ chính xác của cấu hình môi trường.

| Chiến lược | Sai khác môi trường dễ gây lỗi | Kiểm tra bổ sung trước rollout |
|---|---|---|
| **Recreate** | Bản mới không khởi động ở runtime đích; thiếu secret hoặc endpoint; downtime dài hơn dự kiến | Smoke test trên cấu hình đích, xác nhận cửa sổ downtime, migration và quy trình khôi phục |
| **Rolling Update** | Cũ/mới cùng chạy nhưng config/schema/protocol không tương thích; surge thiếu quota | Kiểm tra coexistence, capacity cho surge, readiness, drain, API/schema compatibility |
| **Blue-Green** | Green khác production ở network/IAM/data hoặc không tương đương dependency; route switch lỗi | Diễn tập chuyển route, kiểm tra green từ đường truy cập thật, kiểm soát ghi dữ liệu và rollback |
| **Canary** | Traffic canary không đại diện; metrics thiếu hoặc config flag khác; tỷ lệ traffic không đúng | Kiểm tra router, phân đoạn người dùng, metrics theo version, ngưỡng pause/promotion |

### 6.1. Recreate

Recreate dừng bản cũ rồi tạo bản mới. Tính nhất quán môi trường giúp dự báo chính xác thời gian khởi động, migration, kết nối và smoke test. Nếu staging có dữ liệu nhỏ hoặc startup nhanh hơn nhiều, thời gian downtime production có thể vượt cửa sổ bảo trì.

Preflight cần xác nhận:

- Image và config đã được thử với runtime/endpoint đích.
- Database migration không khiến bản mới không khởi động hoặc mất dữ liệu.
- Có backup/restore hoặc forward-fix plan phù hợp.
- Downtime được thông báo và được chấp nhận.
- Có người theo dõi startup, readiness và nghiệp vụ ngay sau khi mở traffic.

### 6.2. Rolling Update

Rolling Update tạo giai đoạn bản cũ và mới cùng tồn tại. Vì vậy parity phải bao gồm **khả năng chạy đồng thời**, không chỉ việc mỗi phiên bản chạy riêng lẻ.

Preflight cần xác nhận:

- Hai phiên bản dùng được cùng schema, message format, cache key và API contract.
- Resource requests/limits và maxSurge không vượt quota production.
- Readiness probe và graceful shutdown hoạt động giống staging.
- PDB, HPA, topology và node capacity không cản rollout.
- Không có thay đổi config khiến một phần replica hoạt động khác phần còn lại ngoài dự kiến.

### 6.3. Blue-Green

Blue-Green cần hai môi trường có khả năng phục vụ cùng loại traffic. Green phải được kiểm tra với các dependency, network policy, identity và cấu hình gần như khi nó nhận traffic thật.

Preflight cần xác nhận:

- Blue và green dùng artifact/config đã định danh rõ ràng.
- Green truy cập đúng dependency, nhưng không phát sinh tác dụng phụ ngoài dự kiến trong lúc smoke test.
- DNS, ingress, load balancer, certificate và route switch đã được thử.
- Database chung hỗ trợ cả hai version cùng tồn tại.
- Quy trình chuyển traffic ngược có thể thực hiện trong giới hạn RTO.
- Nếu green đã ghi dữ liệu, xác định blue có thể đọc dữ liệu đó hay cần quy trình phục hồi riêng.

Không bật hai môi trường cùng ghi vào một database độc lập hoặc dùng cùng một consumer group nếu chưa thiết kế rõ quyền sở hữu dữ liệu và xử lý duplicate.

### 6.4. Canary

Canary chỉ có ý nghĩa khi traffic thử nghiệm đại diện cho người dùng/công việc thực và được đo riêng theo phiên bản.

Preflight cần xác nhận:

- Router/service mesh/ingress có thể điều hướng tỷ lệ hoặc cohort đúng.
- Canary và stable dùng cấu hình tương ứng với môi trường đích.
- Metrics có label/version để phân biệt lỗi canary.
- Ngưỡng dừng và khoảng quan sát đã xác định.
- Feature flag, tenant allowlist và dữ liệu thử không vô tình làm sai kết quả.
- Có cách giảm canary về 0 hoặc đưa traffic về stable.
- Các tác dụng phụ của canary (email, thanh toán, message, ghi dữ liệu) được kiểm soát.

Một canary 5% Pod không đảm bảo nhận 5% request. Nếu request có phân bố không đều hoặc một Pod xử lý nhiều kết nối dài, tỷ lệ traffic có thể khác đáng kể. Cần đo traffic thực tế và chọn cơ chế định tuyến phù hợp.

## 7. Quy trình preflight thực tế

### Bước 1 — Khóa release candidate

Ghi lại:

- Commit/source revision.
- Image digest và package version.
- Chart/manifests hoặc IaC revision.
- Migration version.
- Feature flag dự kiến.
- Người chịu trách nhiệm và change window.

Không thay artifact sau khi đã chạy kiểm thử cuối mà không chạy lại các kiểm tra liên quan.

### Bước 2 — Render cấu hình cho môi trường đích

Render manifest/values đúng overlay production. Kiểm tra diff với phiên bản đang chạy và xác định từng thay đổi:

- Tạo mới, sửa, xóa resource nào?
- Có đổi selector, port, volume, service account, network policy hoặc ingress không?
- Có thay đổi replica, resource, probe, autoscaling hoặc PDB không?
- Có xóa ConfigMap/Secret hoặc thay key đang được version cũ sử dụng không?
- Có thay đổi CRD, cluster-scoped resource hoặc shared dependency không?

Các thay đổi không giải thích được là lý do dừng preflight.

### Bước 3 — Kiểm tra dependency bằng danh tính thật của workload

Chạy connectivity/authorization test từ Pod hoặc job kiểm thử có service identity tương đương workload đích. Kiểm tra DNS, TLS, database, cache, queue và object storage.

Không in secret ra log hoặc terminal. Chỉ ghi kết quả đạt/không đạt, tên secret reference và metadata an toàn cần thiết.

### Bước 4 — Kiểm tra dữ liệu và migration

- Xác nhận schema hiện tại và schema sau migration.
- Kiểm tra migration có chạy lặp an toàn không.
- Đánh giá lock, thời gian chạy, dung lượng và tác động tới traffic.
- Xác nhận code cũ/mới có thể cùng chạy trong cửa sổ rollout.
- Kiểm tra backup và khả năng restore, không chỉ sự tồn tại của file backup.
- Xác định dữ liệu hoặc tác dụng phụ không thể rollback bằng cách đổi image.

### Bước 5 — Diễn tập chiến lược triển khai

Dùng cùng chiến lược dự kiến và cấu hình tương ứng:

- Recreate: đo downtime thực tế và xác nhận thứ tự dừng/khởi động.
- Rolling: thử maxSurge/maxUnavailable, readiness và drain dưới tải.
- Blue-Green: diễn tập switch/restore route, kiểm tra green trước khi mở traffic.
- Canary: xác nhận phân bổ traffic, metrics theo version, pause và rollback.

### Bước 6 — Kiểm tra quan sát và điều kiện dừng

Xác định dashboard và người trực. Ngưỡng ví dụ cần được hiệu chỉnh theo SLO thực tế:

| Tín hiệu | Điều cần theo dõi | Hành động khi vượt ngưỡng |
|---|---|---|
| HTTP 5xx / lỗi nghiệp vụ | Tăng so với baseline hoặc vượt SLO | Pause rollout, xác định phạm vi |
| Latency p95/p99 | Tăng rõ rệt theo version | Giảm traffic canary hoặc rollback |
| CPU/memory saturation | Throttle, OOMKilled, node pressure | Dừng rollout, đánh giá capacity |
| Dependency health | Connection errors, timeout, pool exhaustion | Dừng mở rộng và xử lý dependency |
| Queue backlog | Depth/oldest message age tăng nhanh | Giảm tốc rollout, kiểm tra consumer |
| Database | Lock, replication lag, error, connection count | Dừng bước tiếp theo, theo runbook DB |
| Business metric | Thanh toán, đơn hàng, job hoàn tất bất thường | Dừng traffic mới và đối soát |

Không đặt một ngưỡng phần trăm chung cho mọi hệ thống. Dùng baseline, SLO, error budget, mức tải và độ nhạy nghiệp vụ để định nghĩa ngưỡng trước release.

### Bước 7 — Quyết định Go / No-Go

**GO** khi các kiểm tra bắt buộc PASS, sai khác đã được giải trình và phê duyệt, có người trực, có đường rollback/forward fix, và có đủ bằng chứng.

**NO-GO** khi artifact không xác định, config drift chưa giải thích, thiếu quyền hoặc dependency, migration chưa rõ tương thích, thiếu capacity, không quan sát được health, hoặc rollback chưa khả thi.

Không hạ mức nghiêm trọng của một sai khác chỉ để kịp change window. Nếu phải chấp nhận rủi ro, cần người có thẩm quyền phê duyệt, thời hạn và biện pháp giảm thiểu cụ thể.

## 8. Ví dụ thực hành Kubernetes

### 8.1. Đối chiếu cấu hình đang chạy với cấu hình mong muốn

Lệnh sau minh họa việc render và xem diff trước khi apply:

```bash
kubectl kustomize deploy/overlays/staging
kubectl kustomize deploy/overlays/production
kubectl diff -k deploy/overlays/production
kubectl apply --dry-run=server -k deploy/overlays/production
```

Khi kiểm tra một workload đang chạy:

```bash
kubectl get deployment catalog-api -n production -o yaml
kubectl describe deployment catalog-api -n production
kubectl get pods -n production -l app=catalog-api -o wide
kubectl get events -n production --sort-by=.lastTimestamp
```

Kết quả live YAML có thể chứa field do API server/controller thêm vào và có thể chứa dữ liệu nhạy cảm trong một số resource. Không đưa output thô vào ticket/log công khai; lọc và che thông tin trước khi chia sẻ.

### 8.2. Xác nhận image digest và rollout status

```bash
kubectl get deployment catalog-api -n production -o jsonpath="{.spec.template.spec.containers[*].image}"
kubectl rollout status deployment/catalog-api -n production --timeout=5m
kubectl rollout history deployment/catalog-api -n production
```

Đối chiếu image đang khai báo với digest được pipeline phê duyệt. Kiểm tra cả init container và sidecar nếu chúng ảnh hưởng đến release.

### 8.3. Kiểm tra probe, resource và rollout policy

Một phần manifest có thể trông như sau:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/catalog-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
          startupProbe:
            httpGet:
              path: /health/startup
              port: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
          livenessProbe:
            httpGet:
              path: /health/live
              port: 8080
          resources:
            requests:
              cpu: 300m
              memory: 384Mi
            limits:
              cpu: "2"
              memory: 768Mi
```

Đây là ví dụ cấu trúc để review. Cần đặt **periodSeconds**, **timeoutSeconds**, **failureThreshold**, **initialDelaySeconds** hoặc **successThreshold** phù hợp với ứng dụng; xác nhận endpoint probe không báo healthy trước khi dependency và ứng dụng thật sự sẵn sàng.

**maxUnavailable: 0** và **maxSurge: 1** có thể giữ đủ replica trong rollout, nhưng yêu cầu cluster còn capacity để tạo Pod mới. Nếu production quota không đủ cho surge, rollout có thể không tiến triển dù staging chạy tốt.

### 8.4. Kiểm tra cấu hình mà không làm lộ secret

Không dùng lệnh in toàn bộ Secret ra console để chứng minh parity. Thay vào đó:

- Xác minh Pod tham chiếu đúng tên Secret và key cần dùng.
- Kiểm tra secret tồn tại và workload identity có quyền đọc.
- Kiểm tra metadata như thời hạn chứng thư hoặc version secret qua secret manager.
- Thực hiện một kết nối kiểm thử có kết quả boolean, không log credential.
- Xác nhận cơ chế rotation và reload/restart khi secret thay đổi.

Ví dụ chỉ kiểm tra sự tồn tại của Secret:

```bash
kubectl get secret catalog-api-runtime -n production
kubectl describe serviceaccount catalog-api -n production
kubectl auth can-i get secrets --as=system:serviceaccount:production:catalog-api -n production
```

Lệnh **kubectl auth can-i** kiểm tra quyền Kubernetes API theo subject được chỉ định; nó không chứng minh ứng dụng có thể đọc secret từ external secret manager hoặc kết nối dependency thành công. Hãy kiểm tra đúng cơ chế phân phối secret mà hệ thống đang dùng.

## 9. Thực hành: phát hiện sai khác trước khi rollout

### Bối cảnh

Nhóm chuẩn bị phát hành **catalog-api** từ staging lên production. Artifact đã được kiểm thử. Khi đối chiếu phát hiện:

1. Staging dùng image tag, production pipeline đã có digest.
2. Staging timeout gọi catalog database là 5 giây, production là 2 giây.
3. Staging có 2 replica; production có 6 replica nhưng quota chỉ đủ tạo thêm 1 Pod.
4. Staging dùng secret sandbox; production secret reference đã tồn tại nhưng chưa kiểm tra quyền đọc.
5. Staging có metrics theo version; production dashboard chưa phân biệt canary và stable.
6. Migration thêm cột nullable và bản cũ vẫn đọc được schema mới.

### Cách phân tích

| Sai khác | Rủi ro | Cách xử lý trước phát hành |
|---|---|---|
| Tag so với digest | Không chắc chạy đúng artifact đã test | Promote đúng digest và lưu release record |
| Timeout khác nhau | Production có thể timeout sớm hơn | Xác nhận timeout end-to-end, test với cấu hình production |
| Quota và surge | Rolling có thể Pending hoặc không đủ capacity | Kiểm tra quota/node headroom; điều chỉnh capacity hoặc rollout policy có phê duyệt |
| Chưa xác minh secret access | Pod có thể không kết nối dependency | Kiểm tra bằng workload identity, không in secret |
| Thiếu metric theo version | Không biết canary có lỗi riêng hay không | Bổ sung label/dashboard/alert trước canary |
| Migration tương thích | Có vẻ hỗ trợ coexistence nhưng cần xác nhận thực tế | Test code cũ/mới trên schema sau migration và chuẩn bị backup/forward plan |

### Quyết định

Chưa nên bắt đầu Canary nếu dashboard production chưa phân biệt được version và secret access chưa được xác minh. Hai điểm này làm mất khả năng kiểm soát và quan sát bản phát hành. Sau khi xử lý, chạy lại smoke/integration test bằng cấu hình đích, kiểm tra capacity và xác nhận migration, rồi mới phê duyệt rollout.

Bài tập yêu cầu người học ghi lại: sai khác nào được chấp nhận, sai khác nào phải sửa, ai phê duyệt, bằng chứng nào chứng minh đã xử lý và điều kiện nào khiến rollout phải dừng.

## 10. Rollback và tính nhất quán môi trường

Rollback chỉ đáng tin khi biết trạng thái nào cần quay lại:

- **Artifact:** image/package version trước.
- **Configuration:** ConfigMap, feature flag, endpoint và policy trước.
- **Infrastructure:** route, ingress, service mesh, resource và autoscaling.
- **Data:** schema, record, message, file hoặc tác dụng phụ đã được ghi.
- **Traffic:** tỷ lệ, route, DNS hoặc load balancer đang trỏ tới version nào.

Một bản rollback có thể chạy được ở staging nhưng không chạy được ở production nếu môi trường đã thay đổi kể từ lần deploy trước. Vì vậy release record nên lưu artifact digest, IaC revision, config revision, migration version và trạng thái rollout.

### 10.1. Đường rollback theo chiến lược

| Chiến lược | Hành động ứng dụng | Điều cần xác minh thêm |
|---|---|---|
| Recreate | Triển khai lại version cũ | Downtime, startup, schema/data tương thích |
| Rolling Update | Rollout revision trước hoặc deploy image cũ | Version cũ có đọc được dữ liệu mới và config hiện tại không |
| Blue-Green | Chuyển traffic về blue | Blue có còn khỏe, route còn hiệu lực và dữ liệu green đã ghi có tương thích không |
| Canary | Đưa tỷ lệ canary về 0, giữ stable | Request/job đã vào canary, tác dụng phụ và dữ liệu đã tạo cần đối soát |

### 10.2. Rollback không phải lúc nào cũng là undo

Ví dụ migration đổi **price** từ số nguyên sang cấu trúc mới và code mới bắt đầu ghi định dạng mới. Nếu code cũ không đọc được định dạng đó, quay lại image cũ có thể làm lỗi toàn bộ request.

Cần thiết kế migration theo hướng tương thích và triển khai theo pha:

1. Mở rộng schema mà code cũ vẫn hoạt động.
2. Phát hành code có thể đọc cả dạng cũ và mới.
3. Backfill và kiểm tra tính toàn vẹn.
4. Chuyển đọc/ghi theo kế hoạch.
5. Chỉ loại bỏ cấu trúc cũ sau khi hết cửa sổ rollback và xác nhận không còn consumer phụ thuộc.

Nếu không thể rollback an toàn, chuẩn bị forward fix hoặc quy trình restore/PITR được thử nghiệm. Không chạy migration ngược tùy tiện trên production.

## 11. Mẫu biên bản preflight

Có thể dùng mẫu sau trong pull request hoặc change record:

```text
Release ID:
Service:
Environment nguồn kiểm thử:
Environment đích:
Artifact digest:
Source / IaC revision:
Migration version:
Deployment strategy:
Change window:
Release owner:
On-call owner:

[ ] Artifact digest đã xác minh
[ ] Runtime/platform/API tương thích
[ ] Config diff đã review
[ ] Secret reference và quyền truy cập đã kiểm tra
[ ] Database/schema/dependency tương thích
[ ] Network/DNS/TLS/egress đã kiểm tra
[ ] Capacity/quota/surge đã xác nhận
[ ] Probe, dashboard, metrics và alert sẵn sàng
[ ] Chiến lược rollout đã diễn tập
[ ] Rollback/forward-fix và data recovery đã xem xét
[ ] Sai khác được ghi nhận và có người phê duyệt

Sai khác được chấp nhận:
Rủi ro còn lại:
Biện pháp bù:
Bằng chứng:
Quyết định: GO / NO-GO
Người phê duyệt:
Thời điểm:
```

Không đánh dấu checklist chỉ dựa trên lời xác nhận. Đính kèm kết quả pipeline, diff, test report, dashboard, backup/restore evidence hoặc change approval phù hợp.

## 12. Lỗi thường gặp và cách phòng tránh

1. **Chỉ so sánh file YAML trong Git.** Live environment có thể đã drift do thao tác thủ công hoặc controller. Cần diff với trạng thái thực tế và phân loại field do controller quản lý.
2. **Dùng image tag có thể thay đổi.** Tag không bảo đảm cùng artifact; promote theo digest và lưu release record.
3. **Copy production secret sang staging.** Tạo rủi ro lộ credential và tác dụng phụ thật; dùng secret riêng và kiểm tra cùng cơ chế truy cập.
4. **Dùng dữ liệu test quá nhỏ hoặc quá sạch.** Không phát hiện vấn đề cardinality, dữ liệu null, record lớn, duplicate và lịch sử dài; tạo dataset đại diện hoặc masking phù hợp.
5. **Chỉ kiểm tra ứng dụng khởi động.** Pod Ready không chứng minh nghiệp vụ, dependency, tải hoặc migration đúng; cần smoke test và business metrics.
6. **Không kiểm tra capacity của rollout.** Staging ít Pod nên không gặp quota; production có thể Pending khi maxSurge cần thêm tài nguyên.
7. **Không thử đường rollback.** Image cũ còn trong registry không chứng minh nó đọc được schema hoặc config hiện tại.
8. **Không ghi lại sai khác đã chấp nhận.** Người trực ca sau không biết rủi ro và điều kiện phê duyệt; cần owner, lý do, thời hạn và biện pháp bù.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Staging và production có số node khác nhau. Điều đó có nghĩa là môi trường không nhất quán và không thể phát hành?

*Gợi ý trả lời:* Không nhất thiết. Quy mô có thể khác nếu đã kiểm tra các hành vi quan trọng như quota, scheduling, autoscaling, topology, capacity và rollout surge. Sai khác phải được ghi nhận và có kiểm thử bù.

**Câu 2.** Vì sao nên promote cùng image digest từ staging sang production thay vì build lại image với biến môi trường production?

*Gợi ý trả lời:* Cùng digest xác nhận artifact đã kiểm thử chính là artifact được phát hành. Cấu hình nên được inject lúc deploy; rebuild tạo artifact khác và làm giảm độ tin cậy của kết quả test.

**Câu 3.** Một Pod chạy tốt khi kiểm tra bằng tài khoản admin nhưng lỗi khi chạy trong cluster production. Cần kiểm tra gì?

*Gợi ý trả lời:* Kiểm tra bằng ServiceAccount/workload identity thực tế, RBAC/IAM, NetworkPolicy, DNS, egress, TLS và quyền tới dependency. Quyền admin của người vận hành không đại diện quyền của workload.

**Câu 4.** Blue-Green đã chuyển traffic sang green thành công. Vì sao vẫn cần kiểm tra khả năng rollback?

*Gợi ý trả lời:* Green có thể đã ghi dữ liệu hoặc message mà blue không hiểu; route switch ngược không khôi phục trạng thái dữ liệu. Phải xác minh schema/protocol compatibility và đối soát tác dụng phụ.

**Câu 5.** Có thể dùng **kubectl diff** làm bằng chứng duy nhất rằng production an toàn để deploy không?

*Gợi ý trả lời:* Không. Diff chỉ giúp xem thay đổi manifest. Còn phải kiểm tra runtime, quyền, dependency, dữ liệu, capacity, health, observability, policy và rollback.

**Câu 6.** Khi nào một sai khác môi trường được chấp nhận?

*Gợi ý trả lời:* Khi có chủ đích, được ghi rõ, đánh giá ảnh hưởng, có người phê duyệt, có biện pháp bù và có bằng chứng rằng mục tiêu kiểm thử vẫn được đáp ứng.

## Kết luận

Tính nhất quán giữa môi trường kiểm thử và môi trường đích giúp kết quả kiểm thử dự báo đúng hơn hành vi sau phát hành. Hãy đối chiếu **cùng artifact**, cấu hình, runtime, hạ tầng, dữ liệu, dependency, quyền, mạng, capacity và khả năng quan sát; quản lý sai khác bằng IaC, diff, drift detection và release record.

Mỗi chiến lược cần thêm điều kiện riêng: Recreate cần dự báo downtime và startup; Rolling Update cần tương thích khi hai version cùng chạy và đủ capacity surge; Blue-Green cần green tương đương, route switch và dữ liệu có thể quay lại; Canary cần phân luồng cùng metrics theo version. Chỉ bắt đầu rollout khi sai khác quan trọng đã được xử lý hoặc chấp nhận đúng thẩm quyền, có bằng chứng, người trực và phương án rollback/forward fix rõ ràng.

