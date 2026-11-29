# API chậm, webhook lỗi và control plane quá tải

Khi Kubernetes API Server trả lời chậm, tác động không chỉ nằm ở lệnh `kubectl get`. Controller có thể cập nhật trạng thái chậm, scheduler nhận thông tin muộn, Horizontal Pod Autoscaler (HPA) khó cập nhật replica, thao tác rollout treo lâu và hệ thống triển khai qua GitOps hoặc CI/CD có thể báo lỗi. Một nguyên nhân thường gặp là **admission webhook** không phản hồi hoặc phản hồi quá chậm; những nguyên nhân khác gồm **etcd chậm**, **API Priority and Fairness (APF) phải xếp hàng/throttling**, **lưu lượng client quá lớn** hay **thiếu tài nguyên control plane**.

Bài thuộc chương **Chẩn đoán hạ tầng** trong module Kubernetes. Mục tiêu là phân biệt nguồn gây trễ, giảm tác động lên dịch vụ và khôi phục luồng điều phối theo nguyên tắc **trạng thái mong muốn**. Việc xử lý API chậm phải dựa trên các tín hiệu đo được, hiểu ranh giới giữa API Server, webhook, etcd và controller, đồng thời hạn chế các thay đổi khẩn cấp làm suy yếu chính sách an toàn.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Mô tả đường đi cơ bản của một yêu cầu Kubernetes API, từ client đến xác thực, phân quyền, admission, lưu trữ và các controller.
2. Phân biệt API Server **không khả dụng**, API Server **còn phục vụ nhưng chậm**, webhook **timeout/deny**, APF **xếp hàng/từ chối** và etcd **ghi/đọc chậm**.
3. Kiểm tra `readyz`, trạng thái webhook configuration, Service/EndpointSlice, chứng chỉ và kết nối từ control plane.
4. Đọc các metric về độ trễ request, error rate, APF, webhook, etcd và tài nguyên control plane để khoanh vùng nút thắt.
5. Áp dụng runbook điều tra theo mức độ ảnh hưởng, có bước xác minh và phương án rollback.
6. Tránh các hành động rủi ro như xóa webhook, vô hiệu hóa admission hoặc nâng quyền toàn cluster khi chưa xác định nguyên nhân.

## 2. Một yêu cầu API đi qua những gì?

Một lệnh `kubectl apply` gửi yêu cầu đến Kubernetes API Server. Ở mức khái quát, API Server xác thực danh tính và kiểm tra phân quyền, áp dụng các chính sách admission tương ứng, sau đó xử lý tài nguyên và ghi trạng thái vào hệ thống lưu trữ (với tài nguyên Kubernetes thông thường, là **etcd**). Những controller quan sát trạng thái mới và thực hiện vòng đối chiếu giữa **desired state** với **observed state**.

```mermaid
flowchart TD
    C["kubectl / GitOps / CI / controller"] --> L["Load balancer / API endpoint"]
    L --> A["kube-apiserver<br/>xác thực + phân quyền"]
    A --> Q["API Priority and Fairness<br/>phân luồng và xếp hàng"]
    Q --> M{"Request có cần<br/>admission webhook?"}
    M -->|"Có"| W["Mutating/Validating webhook<br/>qua Service hoặc URL"]
    W --> H["Kiểm tra và xử lý đối tượng"]
    M -->|"Không"| H
    H --> E["etcd / cơ chế storage"]
    E --> R["API response"]
    E -.-> O["Controller / scheduler qua watch"]
    O --> N["Node và workload được đối chiếu"]
    W -.-> P["DNS, Service endpoint, TLS,<br/>network từ control plane"]
```

Đây là sơ đồ đơn giản hóa để khoanh vùng, không phải biểu diễn thứ tự chính xác của mọi handler nội bộ. Với các **aggregated APIs** (`APIService`), API Server có thể chuyển tiếp yêu cầu đến một API server mở rộng; không phải mọi GET/LIST đều gọi webhook và không phải mọi yêu cầu đều đi vào etcd theo cùng một cách. Webhook admission đặc biệt quan trọng với thao tác **CREATE, UPDATE, DELETE và CONNECT** nếu rule của webhook khớp; thông thường lệnh GET/LIST không phải nguồn kích hoạt admission webhook.

### Phân biệt ba loại trễ

| Dấu hiệu | Khả năng nổi bật | Gợi ý đầu tiên |
|---|---|---|
 Nhiều lệnh `kubectl get` hoặc `kubectl list` đều chậm | API Server, APF, etcd, mạng đến API endpoint hoặc quá nhiều đối tượng | So sánh health endpoint, thời gian GET/LIST nhỏ, metric API Server và client |
 Chỉ `kubectl apply`, tạo/sửa tài nguyên hoặc rollout báo `failed calling webhook` | Admission webhook, Service/EndpointSlice, TLS, timeout hoặc policy deny | Đọc chính xác `webhook name`, `service`, `operation`, `timeout`, `failurePolicy` |
 HTTP `429 Too Many Requests` hoặc APF queue tăng | Hết khả năng xử lý ở priority level/flow tương ứng | Kiểm tra APF rejected/queued, lưu lượng client, fairness và log/metric |
 Lỗi `500`, `503`, `context deadline exceeded` lan rộng | API/etcd/network/control plane quá tải hoặc gián đoạn | `readyz`, request rate/latency, etcd, tài nguyên, log và thay đổi mới |
 `kubectl get --raw /readyz` thành công nhưng request mutating chậm | API sống nhưng một số tuyến xử lý bị nghẽn | Độ trễ theo `verb`/`resource`, webhook, APF, etcd |

**Quan trọng:** `readyz` chỉ phản ánh kiểm tra khả năng sẵn sàng của API Server, không phải cam kết mọi API đều đáp ứng đúng SLO. Một lần probe trả HTTP 200 không bác bỏ hiện tượng p99 cao hoặc webhook chậm có tính chọn lọc.

## 3. Xác nhận mức độ ảnh hưởng trước khi sửa

Hỏi ba câu đầu tiên:

1. **Có bao nhiêu người dùng và thành phần bị ảnh hưởng?** Chỉ CLI của một máy trạm, hay cả controllers, HPA, rollout, operator và GitOps?
2. **Lỗi ở thao tác nào?** GET/LIST/WATCH; POST/PATCH/UPDATE/DELETE; tài nguyên Kubernetes core hay một CRD/API mở rộng?
3. **Lỗi bắt đầu khi nào?** Sau khi nâng cấp cluster, cài webhook, tăng số replica, tạo một operator mới, thay đổi network policy/TLS, hoặc khi tải hệ thống tăng?

Chạy các phép đo **nhẹ, có timeout**, từ môi trường được phép:

```bash
# Xác định context để không thao tác nhầm cluster.
kubectl config current-context

# API Server readiness/liveness; endpoint có thể bị chặn bởi RBAC/ACL.
kubectl --request-timeout=8s get --raw='/readyz?verbose'
kubectl --request-timeout=8s get --raw='/livez?verbose'

# Một phép đọc nhỏ, tách khỏi các danh sách lớn.
kubectl --request-timeout=8s get namespace default

# Nếu quyền cho phép, kiểm tra API aggregation.
kubectl --request-timeout=8s get apiservice
```

Không mặc định dùng `kubectl get pods -A`, `kubectl get all -A` hoặc các vòng `watch` liên tục khi API đang quá tải. Truy vấn toàn cluster có thể làm tình hình xấu hơn. Nếu `default` không tồn tại hoặc bạn thiếu quyền GET namespace, chọn một tài nguyên nhỏ mà mình có quyền truy cập; lỗi `Forbidden` không phải bằng chứng API không hoạt động.

### Đọc kết quả theo từng lớp

- **Kết nối chưa đến API Server:** lỗi DNS, TCP timeout, TLS handshake, certificate mismatch; kiểm tra `kubeconfig`, proxy, VPN, load balancer hoặc endpoint API.
- **HTTP 401/403:** lớp xác thực hoặc phân quyền đã trả lời; đừng kết luận API “chết”. Đọc lại danh tính và RBAC.
- **HTTP 429:** client bị giới hạn/đẩy khỏi hàng đợi; kiểm tra APF, lưu lượng và quyền ưu tiên.
- **HTTP 500/503/504 hoặc timeout:** kiểm tra dấu vết phía API Server, webhook, etcd và đường mạng. Lỗi 504 trong thông điệp webhook còn có thể đến từ chính request của API Server đến backend webhook.
- **Chỉ lệnh tạo/sửa thất bại:** nghiêng về admission/policy; một lệnh GET thành công không chứng minh webhook backend khỏe.

Ghi nhận thời điểm, endpoint, verb/resource, response code, thông điệp lỗi, retry, độ trễ và phạm vi namespace. **Không** đưa bearer token, cookie, client certificate, `kubeconfig` nguyên vẹn hoặc nội dung secret vào ticket/log. Bật mức verbose CLI quá cao có thể làm lộ thông tin nhạy cảm; chỉ dùng khi có quy trình che dữ liệu.

## 4. Admission webhook: nơi CREATE/UPDATE có thể bị chặn

### 4.1. Mutating và Validating webhook

Admission webhook là thành phần mở rộng được kube-apiserver gọi để kiểm tra một request đang tạo, sửa hoặc xóa tài nguyên. Có hai loại:

| Thành phần | Chức năng | Ví dụ |
|---|---|---|
 **MutatingAdmissionWebhook** | Có thể thay đổi đối tượng được gửi trước khi lưu | Chèn sidecar, thêm label, chuẩn hóa cấu hình |
 **ValidatingAdmissionWebhook** | Chấp nhận hoặc từ chối theo chính sách; không trực tiếp sửa đối tượng | Kiểm tra cấu hình mạng, policy image, yêu cầu bảo mật |

Các rule của webhook giới hạn `operations`, `apiGroups`, `apiVersions`, `resources` và `scope`. `namespaceSelector`, `objectSelector` và `matchConditions` (nếu phiên bản/config hỗ trợ) có thể thu hẹp request mà webhook xử lý. Vì thế **một webhook có lỗi không nhất thiết làm mọi request trên cluster bị lỗi**.

Các mutating webhook và validating webhook có điểm khác nhau về thứ tự và khả năng gây trễ. Nhiều webhook mutating áp dụng nối tiếp có thể cộng dồn độ trễ; validating webhooks có thể được thực hiện theo cơ chế đồng thời tùy đường xử lý. Không tự lấy tổng các timeout của tất cả webhook để suy ra thời gian request chính xác: kết quả thực tế còn phụ thuộc thời điểm gọi, đường đi, retry và timeout ở các lớp.

### 4.2. `failurePolicy` và `timeoutSeconds`

```yaml
# Trích đoạn thuộc một phần tử trong webhooks[] của cấu hình admission.
name: policy.example.internal
failurePolicy: Fail
timeoutSeconds: 5
clientConfig:
  service:
    name: policy-webhook
    namespace: policy-system
    path: /validate
    port: 443
  caBundle: <base64-ca-bundle>
```

- `timeoutSeconds` giới hạn thời gian chờ của lời gọi webhook; giá trị hợp lệ thông thường từ **1 đến 30 giây**, mặc định là **10 giây** nếu không khai báo.
- `failurePolicy: Fail` làm request matching thất bại khi không thể gọi/nhận kết quả webhook theo các điều kiện lỗi được hỗ trợ. Đây là hành vi **fail closed**; có thể bảo vệ policy nhưng cũng có thể chặn thao tác tạo/sửa workload diện rộng.
- `failurePolicy: Ignore` cho phép request đi tiếp khi webhook gặp lỗi gọi/timeout tương ứng (**fail open**); không có nghĩa một webhook chủ động trả về quyết định **deny** sẽ bị bỏ qua.
- `caBundle` phải phù hợp với certificate server của webhook, trong đó hostname được kiểm tra phải khớp với tên dùng trong cấu hình service.

**Đừng đổi toàn bộ webhook sang `Ignore` để giảm lỗi ngay.** Điều đó có thể bỏ qua kiểm soát admission về bảo mật, dữ liệu hoặc chính sách triển khai. Nếu thật sự phải dùng ngoại lệ khẩn cấp, cần xác định rõ webhook nào, phạm vi request, tác động, người phê duyệt, thời hạn và cách khôi phục policy.

### 4.3. Đọc cấu hình webhook

```bash
# Liệt kê tên cấu hình webhook; cần quyền đọc cấp cluster.
kubectl get mutatingwebhookconfigurations
kubectl get validatingwebhookconfigurations

# Chọn chính xác cấu hình chứa tên webhook xuất hiện trong lỗi.
kubectl get validatingwebhookconfiguration <config-name> -o yaml
kubectl describe validatingwebhookconfiguration <config-name>

# Nếu lỗi đến từ mutating webhook:
kubectl get mutatingwebhookconfiguration <config-name> -o yaml
```

Phân biệt **tên đối tượng configuration** (`metadata.name`) với **tên webhook** nằm bên trong `webhooks[].name`: một configuration có thể chứa nhiều webhook và mỗi phần tử có Service, timeout, failurePolicy, rules khác nhau.

Đối chiếu đủ bảy điểm: webhook name; operations/resources được match; namespace/object selectors; `failurePolicy`; `timeoutSeconds`; `clientConfig.service` hoặc `clientConfig.url`; và TLS trust (`caBundle`). Nếu webhook không match request bị lỗi thì không nên đổ nguyên nhân cho webhook đó.

### 4.4. Kiểm tra backend Service, EndpointSlice và mạng control plane

Nếu `clientConfig.service` trỏ đến `policy-webhook.policy-system.svc`, chạy:

```bash
kubectl -n policy-system get service policy-webhook -o yaml
kubectl -n policy-system get endpointslice \
  -l kubernetes.io/service-name=policy-webhook

# Tên Deployment là ví dụ: xác định controller thực tế trước khi chạy.
kubectl -n policy-system get deployment
kubectl -n policy-system get pods -o wide
kubectl -n policy-system get events --sort-by=.lastTimestamp
```

Nếu Service không có **endpoint ready**, kiểm tra readiness probe, crash, image pull, port của Service so với port thực của container, selector và tình trạng rollout. Nếu endpoint có sẵn nhưng API Server vẫn `timeout`, kiểm tra liệu **control plane có kết nối được đến Service/backend** hay không. Đây là đường gọi từ kube-apiserver tới webhook, khác với việc một Pod thông thường `curl` được Service.

Trong cluster managed, control plane có thể nằm trên mạng riêng của nhà cung cấp; firewall, routing, security group hoặc chính sách kết nối giữa control plane và Node/Service có thể gây lỗi. Test từ Pod ứng dụng tới webhook **không chứng minh** đường gọi từ control plane hoạt động. Cần log, metric, công cụ chẩn đoán và tài liệu tương ứng của nền tảng để xác minh.

Với lỗi `x509: certificate signed by unknown authority`, `certificate has expired` hoặc hostname mismatch, kiểm tra luồng cấp/rotate certificate và `caBundle`. Không bỏ TLS verification hoặc cấu hình tin cậy rộng chỉ để vượt qua lỗi; hãy sửa certificate/CA đúng nguồn.

## 5. Chẩn đoán API Server chậm khi không có webhook báo lỗi

### 5.1. Phân biệt request latency, hàng đợi APF và storage latency

Một request có thể chậm vì:

1. **Mạng client ↔ endpoint/API Server:** DNS, load balancer, TLS, packet loss.
2. **APF:** request phải chờ tại hàng đợi, bị giới hạn hoặc bị từ chối khi mức concurrency của priority level cạn.
3. **Admission:** webhook trả lời chậm, timeout hoặc có nhiều rule áp dụng.
4. **Xử lý trong kube-apiserver:** CPU throttling, thiếu memory, GC, lock/queue nội bộ hoặc xử lý object quá lớn.
5. **etcd và storage:** WAL fsync, backend commit, leader election, mạng tới etcd, quota/disk gần đầy.
6. **Aggregated API:** proxy tới extension API server bị chậm hoặc không available.
7. **Client/controller:** một actor liên tục LIST/PATCH hoặc retry không có backoff, gây thêm tải lên API.

Không có phép đo duy nhất xác định được tất cả các nhánh. Đo đồng thời **tốc độ request**, **độ trễ theo verb/resource**, **tỷ lệ lỗi**, **APF queue**, **webhook duration**, **etcd latency** và **tài nguyên control plane**.

### 5.2. Đọc metric từ hệ thống giám sát

Trong cluster có Prometheus/monitoring stack thu metric của control plane, một số metric thường gặp:

| Metric | Ý nghĩa | Lưu ý khi diễn giải |
|---|---|---|
 `apiserver_request_total` | Counter request đến API Server, phân loại bằng label như `verb`, `resource`, `code` | Tăng đột biến do client/controller nào? Cần ghép với audit/log hoặc client metrics để biết nguồn |
 `apiserver_request_duration_seconds_bucket` | Histogram độ trễ request API | Tính p95/p99 bằng `histogram_quantile`; gồm nhiều thành phần xử lý, không tự quy nguyên nhân cho etcd |
 `apiserver_current_inflight_requests` | Số request đang xử lý tại API Server | Đọc cùng traffic, APF và saturation |
 `apiserver_flowcontrol_rejected_requests_total` | Request bị APF từ chối | Phân loại priority level/flow schema nếu label có sẵn |
 `apiserver_flowcontrol_request_wait_duration_seconds_bucket` | Histogram thời gian chờ do APF | Queue wait cao gợi ý congestion tại lớp phân luồng |
 `apiserver_admission_webhook_admission_duration_seconds_bucket` | Độ trễ lời gọi webhook | So sánh theo webhook và operation, kiểm tra khả năng xuất metric ở bản cluster |
 `apiserver_admission_webhook_rejection_count` | Số lần admission webhook từ chối, theo các nhãn có sẵn | Phân biệt policy deny hợp lệ và lỗi gọi webhook |
 `etcd_request_duration_seconds_bucket` | Độ trễ tương tác etcd từ phía API Server | So sánh theo operation, kiểm tra thêm metric của chính etcd |
 `etcd_disk_wal_fsync_duration_seconds_bucket` | Độ trễ ghi đồng bộ WAL của etcd | Cao kéo dài có thể gắn với I/O storage chậm |
 `etcd_disk_backend_commit_duration_seconds_bucket` | Độ trễ commit backend của etcd | Dấu hiệu bottleneck tại disk/backend |

Tên/label metric và khả năng truy cập khác nhau theo phiên bản Kubernetes, cấu hình Prometheus, managed control plane và hệ thống lưu metric. Một số metric là **alpha/ẩn mặc định** ở phiên bản nhất định. Hãy xác nhận metric thực sự có sẵn trong môi trường đang điều tra, không tạo dashboard giả định rằng mọi cluster đều xuất đủ.

Các PromQL mẫu sau chạy **trong Prometheus hoặc Grafana có kết nối nguồn metric**, không phải câu lệnh `kubectl`.

**Tỷ lệ request bị từ chối/lỗi API Server theo mã HTTP:**

```promql
sum by (code, verb, resource) (
  rate(apiserver_request_total{code=~"429|5.."}[5m])
)
```

**Độ trễ p99 theo verb và resource:**

```promql
histogram_quantile(
  0.99,
  sum by (le, verb, resource) (
    rate(apiserver_request_duration_seconds_bucket[5m])
  )
)
```

**Thời gian chờ p99 tại lớp APF (nếu metric được expose):**

```promql
histogram_quantile(
  0.99,
  sum by (le, priority_level) (
    rate(apiserver_flowcontrol_request_wait_duration_seconds_bucket[5m])
  )
)
```

**Độ trễ p99 của admission webhook:**

```promql
histogram_quantile(
  0.99,
  sum by (le, name) (
    rate(apiserver_admission_webhook_admission_duration_seconds_bucket[5m])
  )
)
```

**Độ trễ p99 tương tác etcd:**

```promql
histogram_quantile(
  0.99,
  sum by (le, operation) (
    rate(etcd_request_duration_seconds_bucket[5m])
  )
)
```

Kiểm tra danh sách label thực tế trước khi dùng `priority_level`, `name` hoặc `operation`. Nếu query trống, có thể metric chưa được thu, đã đổi tên/label, bị lọc hoặc không có quyền xem — **không mặc định kết luận bằng 0**. Độ trễ histogram có đơn vị **giây**. Khi số lượng request rất ít trong cửa sổ 5 phút, p99 có thể kém ổn định; kết hợp sample count và thông tin thực tế.

### 5.3. API Priority and Fairness (APF)

APF là cơ chế phân loại và điều tiết yêu cầu API theo **FlowSchema** và **PriorityLevelConfiguration**. Những flow có priority khác nhau được phân bổ khả năng xử lý, xếp hàng hoặc bị từ chối theo cấu hình. Khi tải lớn, client có thể nhận **429** với hướng dẫn retry; một số client cũng bị rate limit ngay ở phía client.

```bash
kubectl get flowschemas
kubectl get prioritylevelconfigurations

# Chỉ đọc chi tiết khi thực sự liên quan, không chỉnh trong lúc chưa hiểu tác động.
kubectl describe flowschema <flow-schema-name>
kubectl describe prioritylevelconfiguration <priority-level-name>
```

Đọc cùng `apiserver_flowcontrol_rejected_requests_total`, thời gian chờ và `apiserver_current_inflight_requests`. Một controller retry dồn dập khi API chậm có thể tăng tải và kéo dài sự cố. Client nên áp dụng backoff có jitter, tôn trọng `Retry-After` khi có, tránh polling dày và sử dụng watch/informer phù hợp. **Tăng `--kube-api-qps` hoặc `--burst` ở mọi controller không tự sửa congestion**; nó có thể làm tải API nặng thêm.

Không tự nâng toàn bộ luồng lên priority được miễn trừ hoặc tăng concurrency của APF trong sự cố. Thay đổi thiếu đánh giá có thể khiến tác vụ quan trọng bị đói tài nguyên hoặc làm APIServer quá tải hơn. Ưu tiên xác định client gây bão request và bảo vệ các luồng thiết yếu.

## 6. etcd chậm: nút thắt lưu trạng thái mong muốn

**etcd** lưu trữ các đối tượng Kubernetes và trạng thái tương ứng. Khi etcd có vấn đề về leader/quorum, disk latency, WAL fsync, backend commit, snapshot/defrag, quota hoặc mạng giữa thành viên, nhiều thao tác API có thể chậm hoặc lỗi. Với ứng dụng workload đang chạy, một phần lưu lượng vẫn có thể phục vụ bình thường, nhưng thay đổi desired state qua API, scheduling và reconciliation sẽ chịu ảnh hưởng.

Các dấu hiệu đáng chú ý:

- `etcd_request_duration_seconds` tăng kéo dài cùng thời điểm độ trễ API tăng.
- `etcd_disk_wal_fsync_duration_seconds` hoặc `etcd_disk_backend_commit_duration_seconds` cao, đặc biệt ở p99.
- Log etcd báo `leader changed`, `request timed out`, `failed to commit proposal`, `database space exceeded` hoặc vấn đề quorum/health.
- Các thao tác ghi như POST/PATCH/UPDATE bị ảnh hưởng rộng, không chỉ một resource có webhook.

### Kiểm tra theo mô hình triển khai

**Cluster tự quản lý:** thành phần control plane/etcd thường nằm trên control-plane nodes; người vận hành có quyền thích hợp có thể đọc dashboard, log kube-apiserver/etcd và chỉ số ổ đĩa, CPU, RAM, network.

```bash
# Các lệnh dưới đây chỉ có ý nghĩa nếu control plane hiển thị
# dưới dạng mirror Pod/static Pod trong kube-system.
kubectl -n kube-system get pods -l component=kube-apiserver
kubectl -n kube-system get pods -l component=etcd
```

**Managed Kubernetes:** nhà cung cấp có thể không cho thấy Pod hoặc log trực tiếp của API Server/etcd. Dùng control-plane metrics, audit/log được nền tảng cung cấp, trạng thái dịch vụ và kênh hỗ trợ thay vì kết luận “không có etcd” khi `kubectl get pod` không trả kết quả.

Không chạy `etcdctl` tùy tiện với chứng chỉ không xác minh, không xóa dữ liệu etcd, không defrag/compact/restore trong một sự cố mà chưa có quy trình an toàn. Backup, snapshot, thay đổi member/quorum hoặc phục hồi etcd là tác vụ có thể gây gián đoạn lớn và phải do nhóm có quyền quản trị thực hiện theo runbook riêng.

## 7. Control plane quá tải: đừng chỉ nhìn CPU

Control plane thường gồm API Server, scheduler, controller manager và etcd; cách chúng được triển khai phụ thuộc cluster. Khi API Server hoặc storage chậm, scheduler và controller có thể nhận watch/event trễ, hàng đợi reconcile tích tụ, rollout/HPA phản ứng muộn. Nhưng cần phân biệt:

- **API Server bottleneck:** request latency/error, inflight/queue cao, CPU throttling, memory pressure.
- **etcd bottleneck:** latencies tại storage, disk fsync/backend commit, leader/quorum issues.
- **Webhook bottleneck:** mutating/validating operations chậm có chọn lọc; backend webhook không đủ replica, image crash, GC hoặc cạn kết nối.
- **Controller/scheduler bottleneck:** queue reconcile hoặc scheduling kéo dài dù API Server có thể đang phục vụ GET ổn; xem log/metric riêng của controller và scheduler.
- **Client-side congestion:** GitOps/operator hoặc ứng dụng tự viết liên tục LIST/PATCH, tăng request rate và áp lực APF/API.

### Tình huống phổ biến khi tải tăng

| Nguồn tải | Triệu chứng | Cách điều tra |
|---|---|---|
 Operator dùng `list` liên tục thay vì watch, hoặc retry quá nhanh | GET/LIST rate cao, APF queue tăng | Audit/client metrics, tần suất reconcile, backoff |
 Một Deployment/Job tạo hàng nghìn Pod trong thời gian ngắn | Tăng POST/UPDATE/DELETE, Event churn, controller backlog | Thời điểm scale, Job concurrency, autoscaler, quota |
 Webhook không scale theo số request | Admission latency tăng trong đợt rollout | HPA của webhook, endpoint readiness, CPU/memory, latency/request count |
 CRD chứa object rất lớn hoặc số lượng resource/label cực lớn | LIST lớn, serialized payload và etcd/storage tốn thời gian | Kích thước object, phân trang, thiết kế resource, watch |
 APIService tới aggregated server lỗi | Chỉ một nhóm API discovery/GET bị chậm hoặc `APIService Available=False` | `kubectl get apiservice`, Service/EndpointSlice/log extension server |
 etcd disk/network chậm | Ghi/đọc trạng thái chậm trên nhiều nhóm tài nguyên | etcd metrics, storage latency, leader/quorum |

Tăng số replica của API Server có thể giúp phân phối request nếu kiến trúc cho phép, nhưng **không sửa được** một etcd đang nghẽn hoặc webhook bất khả dụng. Tăng webhook replica chỉ hiệu quả khi điểm nghẽn nằm ở năng lực backend và có endpoint/network/TLS lành mạnh. Thay đổi cần đi cùng phép đo trước và sau.

## 8. Quy trình chẩn đoán webhook lỗi theo lớp

Giả sử `kubectl apply -f deployment.yaml` thất bại:

```text
Error from server (InternalError): error when creating "deployment.yaml":
Internal error occurred: failed calling webhook "validate.policy.example":
failed to call webhook: Post "https://policy-webhook.policy-system.svc:443/validate":
context deadline exceeded
```

Đừng bỏ qua các phần quan trọng trong thông báo. Ở đây **request tạo tài nguyên** đã đến API Server, nhưng việc gọi webhook `validate.policy.example` bị timeout. Điều này khác với webhook chủ động `deny` và khác với việc user không có quyền RBAC.

### Bước 1 — kiểm tra phạm vi

Xác định request nào bị ảnh hưởng, namespace và operation; xem các webhook trong cluster có cùng tên `validate.policy.example` hay không. Có thể cả mutating và validating webhook cùng được match một request; nếu thông báo đã nêu tên webhook cụ thể, bắt đầu tại cấu hình đó.

### Bước 2 — truy ra backend

```bash
kubectl get validatingwebhookconfigurations
kubectl get validatingwebhookconfiguration <config-name> -o yaml
kubectl -n policy-system get svc policy-webhook -o yaml
kubectl -n policy-system get endpointslice \
  -l kubernetes.io/service-name=policy-webhook
kubectl -n policy-system get pods -o wide
```

Kiểm tra Service `port` và `targetPort`; pod labels, selector, readiness và số endpoint; có rollout hoặc Node failure nào làm mất toàn bộ backend không? Nếu có endpoint ready, cần thêm bằng chứng về **đường đi từ API Server đến Service**, bao gồm network policy, firewall giữa control plane và worker nodes, DNS, TLS và khả năng phục vụ request của webhook.

### Bước 3 — đọc log và metric webhook

```bash
# Chỉ là tên ví dụ; thay bằng Deployment đúng của webhook.
kubectl -n policy-system logs deployment/policy-webhook --tail=100
kubectl -n policy-system describe deployment policy-webhook
```

Quan sát request count, latency và HTTP errors của chính webhook (nếu có instrumentation), CPU throttling, memory/OOM, readiness/liveness probe và log TLS/serialization. Có thể backend đã healthy nhưng `timeoutSeconds` quá ngắn cho một operation nặng; khi đó cần đánh giá hiệu năng admission, tránh chỉ tăng timeout làm các request bị treo lâu hơn.

### Bước 4 — chọn sửa chữa nhỏ nhất

- Endpoint rỗng: sửa lỗi Pod, readiness, Service selector hoặc rollout của webhook.
- Certificate/CA sai: sửa certificate và trust theo quy trình rotate của webhook.
- Mạng control plane → backend bị chặn: khôi phục routing/firewall phù hợp, kiểm tra giới hạn nền tảng.
- Backend quá tải: giảm khối lượng xử lý trên mỗi admission, tối ưu cache, scale webhook có kiểm soát.
- Rule match quá rộng: sửa các selector/rule để webhook chỉ xử lý tài nguyên cần thiết, **sau khi kiểm tra không làm hở chính sách**.

Nếu đang cần khôi phục khẩn cấp và webhook `Fail` chặn triển khai rộng, ưu tiên phục hồi backend. Bất kỳ thay đổi `failurePolicy` hoặc tạm bypass admission nào phải được phê duyệt theo runbook bảo mật, có phạm vi/hạn chót và xác minh lại. **Không xóa cả MutatingWebhookConfiguration hoặc ValidatingWebhookConfiguration chỉ để vượt lỗi**.

### Bước 5 — xác minh kết quả

Thử lại request có kiểm soát, kiểm tra webhook không còn timeout, `kubectl apply` thành công, Deployment/Job đạt trạng thái mong muốn, không có chính sách bắt buộc bị bỏ qua, và lỗi/độ trễ API giảm trong metric. Kiểm tra cả các request được phép lẫn request phải bị từ chối nếu sửa webhook liên quan policy.

## 9. Runbook điều tra API/control plane quá tải

Đây là trình tự thực hành dành cho sự cố có tác động sản xuất. Tất cả bước đọc và đo đều cần tôn trọng RBAC; các bước thay đổi phụ thuộc quy trình vận hành.

### Giai đoạn A — khoanh vùng và giữ hệ thống ổn định

1. Ghi nhận thời điểm sự cố, lỗi HTTP, độ trễ request và ảnh hưởng đến workload/Service. Quan sát các replica Available, ingress/API application error rate và trải nghiệm người dùng.
2. Đánh giá phạm vi: chỉ từ một máy trạm hay toàn cluster; chỉ mutating operations hay GET/LIST/WATCH; một namespace/CRD hay các resource core.
3. Dùng một số phép đọc nhỏ có `--request-timeout` và so sánh `readyz` với request thực, không tạo vòng poll hàng loạt.
4. Xem dashboard `apiserver_request_total`, latency p99, inflight/APF, webhook admission latency và etcd metrics trên cùng mốc thời gian.

### Giai đoạn B — quyết định nhánh

```mermaid
flowchart TD
    A["API request chậm hoặc lỗi"] --> B{"Chỉ CREATE/UPDATE/PATCH<br/>hoặc DELETE bị ảnh hưởng?"}
    B -->|"Có, báo webhook"| W["Kiểm tra webhook rule, Service,<br/>EndpointSlice, TLS, network, backend"]
    B -->|"Không, nhiều loại request"| C{"429 hoặc APF queue/rejected tăng?"}
    C -->|"Có"| F["Khoanh nguồn request, rate limit,<br/>FlowSchema/priority level"]
    C -->|"Không"| D{"etcd latency hoặc health bất thường?"}
    D -->|"Có"| E["Điều tra disk, network,<br/>quorum, quota theo runbook etcd"]
    D -->|"Không"| G["Kiểm tra API Server CPU/memory,<br/>LB/network, aggregated APIs,<br/>controllers và client retries"]
    W --> H["Sửa nguyên nhân + verify"]
    F --> H
    E --> H
    G --> H
```

Nếu webhook lỗi và APF congestion **cùng tồn tại**, cả hai có thể là hậu quả hoặc nguyên nhân của nhau. Đừng buộc tất cả triệu chứng vào một nhánh khi metric cho thấy có nhiều điểm nghẽn.

### Giai đoạn C — giảm tải và khôi phục

Các hành động có kiểm soát theo nguyên nhân:

- Giảm polling/retry từ những controller/CI job bất thường, áp dụng backoff và giới hạn concurrency.
- Tạm hoãn rollout/Job tạo lượng Pod lớn nếu đây là nguồn tải và hoạt động kinh doanh cho phép; cần kiểm tra hậu quả với hệ thống dữ liệu.
- Khôi phục webhook backend để giải quyết admission timeout hoặc lỗi TLS; điều chỉnh năng lực và thuật toán kiểm tra khi thực sự cần.
- Xử lý storage/etcd theo runbook quản trị chuyên biệt, bảo đảm có backup/quorum và phương án phục hồi.
- Kiểm tra công cụ/autoscaler đang tăng workload hoặc Node làm phát sinh thêm request; thay đổi cần đánh giá không gây dao động liên tục.

Đừng sửa đồng thời webhook, APF, requests của control plane và etcd khi chưa có bằng chứng. Mỗi thay đổi nên có mục tiêu đo được, thời điểm đánh dấu trên dashboard và tiêu chí hoàn tác.

### Giai đoạn D — xác nhận đã phục hồi

Khả dụng API được khôi phục khi:

- GET/LIST và yêu cầu tạo/sửa quan trọng hoàn tất trong SLO hoặc mức bình thường đã xác định.
- HTTP 429/5xx giảm, APF queue/rejection và webhook timeout trở về baseline.
- etcd latency, CPU/memory và trạng thái health không còn dấu hiệu bất thường.
- Scheduler/controller bắt kịp trạng thái mong muốn; Pod/Deployment/Service thực sự hoạt động, không chỉ `readyz = OK`.
- Những chính sách admission bắt buộc vẫn hoạt động và mọi ngoại lệ khẩn cấp đã được hoàn tác/ghi nhận.

## 10. Một số tình huống thực tế

### Tình huống A — lệnh GET ổn nhưng apply thất bại

**Hiện tượng:** `kubectl get pods -n demo` trả lời nhanh; `kubectl apply` tạo Deployment báo `failed calling webhook`, `context deadline exceeded`.

**Giả thuyết:** mutating hoặc validating webhook bị timeout cho resource/operation tương ứng. Kiểm tra chính xác webhook được nêu trong lỗi; đối chiếu cấu hình và Service/EndpointSlice, log backend, TLS và network control plane → Service.

**Không nên làm:** kết luận etcd quá tải chỉ vì HTTP 500 từ `kubectl apply`; xóa webhook configuration hoặc đổi `failurePolicy: Ignore` không kiểm soát.

**Xác minh:** yêu cầu tạo/sửa thành công; webhook latency/timeout về mức bình thường; policy deny vẫn từ chối những manifest không hợp lệ.

### Tình huống B — tất cả controller báo 429

**Hiện tượng:** GitOps, operator và autoscaler báo `Too Many Requests`, `apiserver_flowcontrol_rejected_requests_total` tăng, nhưng `readyz` đôi lúc vẫn OK.

**Giả thuyết:** APF bị nghẽn do concurrency và một số client gọi API quá nhiều. Kiểm tra `FlowSchema`/`PriorityLevelConfiguration`, xác định nguồn request rate tăng qua audit/client metrics; đối chiếu đợt scale/Job hoặc retry storm.

**Khắc phục:** giảm request burst, điều chỉnh cơ chế watch/retry/backoff của client gây tải. Chỉ cân nhắc tuning APF và năng lực API Server sau khi hiểu tài nguyên vật lý và mức ưu tiên của các luồng.

**Xác minh:** 429 giảm, queue wait giảm, các controller bắt kịp reconcile và rollout tiến triển bình thường.

### Tình huống C — chỉ một số API group bị lỗi discovery

**Hiện tượng:** Truy vấn API core vẫn ổn; những công cụ thao tác một API mở rộng báo `ServiceUnavailable` hoặc chậm tại discovery.

**Giả thuyết:** API aggregation extension không khỏe. Dùng `kubectl get apiservice`, xem `Available`, backend Service/EndpointSlice và log extension API server; không gộp ngay với admission webhook vì đây là cơ chế khác.

**Xác minh:** APIService trở lại Available, truy vấn API group cụ thể thành công; không làm mất quyền hoặc chính sách khác.

### Tình huống D — độ trễ mọi loại request tăng sau sự cố storage

**Hiện tượng:** API GET/POST/PATCH chậm đồng loạt, `etcd_request_duration_seconds`, WAL fsync và backend commit cùng tăng; một số thành phần báo mất leadership hoặc timeout.

**Giả thuyết:** etcd/storage/IO hoặc mạng thành viên là điểm nghẽn. Thu log/metrics của control plane qua kênh phù hợp, kiểm tra dung lượng và độ trễ ổ đĩa, trạng thái member/quorum; với managed cluster làm việc theo phạm vi công cụ nhà cung cấp.

**Khắc phục:** thực hiện runbook etcd được phê duyệt. Không tự thao tác xóa DB, thay quorum, phục hồi snapshot hoặc giảm độ bền ghi khi chưa có phương án an toàn.

**Xác minh:** etcd health/latency phục hồi và request API trở lại baseline; controller đã bắt kịp trạng thái.

## 11. Các bẫy chẩn đoán thường gặp

| Cách hiểu sai | Vì sao sai? | Điều nên làm |
|---|---|---|
 `readyz` trả 200 nên API hoàn toàn bình thường | Probe readiness không đảm bảo request latency hay webhook path | Đo GET và mutating request thực, p99/error theo verb/resource |
 `kubectl get` nhanh nên webhook chắc chắn khỏe | GET/LIST thường không kích hoạt admission webhook | Kiểm tra lỗi CREATE/UPDATE và cấu hình webhook match |
 HTTP 403 nghĩa là API Server down | 403 có thể là phản hồi authorization đúng | Kiểm tra RBAC/identity và response body |
 Tất cả HTTP 500 đều do etcd | Admission webhook/aggregation/network có thể gây 5xx | Đọc thông điệp lỗi và metric theo tuyến xử lý |
 429 nghĩa là thiếu RBAC | 429 thường do rate limit/APF | Xem APF, retry/backoff và nguồn request tăng |
 Webhook có Pod Running nên hoạt động tốt | Pod có thể không Ready, Service thiếu endpoint hoặc control plane không kết nối được | Xem EndpointSlice, port, TLS, log, network path |
 Tăng timeout webhook luôn chữa được lỗi | Tăng timeout có thể kéo dài thời gian treo và che bottleneck | Tối ưu backend và kiểm soát độ trễ trước |
 `failurePolicy: Ignore` là cách sửa vô hại | Có thể làm request bỏ qua kiểm soát admission bắt buộc | Khôi phục backend, ngoại lệ chỉ theo phê duyệt và thời hạn |
 Mọi metric trống nghĩa là giá trị 0 | Có thể scrape/permission/version không cung cấp series | Xác minh target và metric thực tế |
 Thêm nhiều API Server chắc chắn hết chậm | Nút thắt có thể nằm ở etcd, webhook hoặc LB/network | Xác định điểm nghẽn từ metric rồi mới scale |

## 12. Quan sát dài hạn và cảnh báo dựa trên tác động

Một dashboard điều phối nên trả lời cả **sức khỏe control plane** và **ảnh hưởng đến dịch vụ**:

| Nhóm | Chỉ số nên theo dõi | Cách dùng |
|---|---|---|
 Khả dụng API | `readyz`, lỗi HTTP, timeout của client/control plane | Cảnh báo mất khả năng điều phối thực sự |
 Độ trễ API | p50/p95/p99 theo verb/resource, GET/LIST và write riêng | Phát hiện regression trước khi lỗi lan rộng |
 APF | queued/rejected requests, wait duration, inflight | Phát hiện overload và request starvation |
 Admission | webhook duration, timeout/rejection, backend endpoint readiness | Phân biệt policy deny với webhook hỏng |
 etcd | request duration, WAL fsync, backend commit, leader/quorum, disk space | Xác định rủi ro lưu trạng thái |
 Workload | Deployment desired/available replicas, Job backlog, HPA/controller errors | Liên hệ sự cố control plane với khả năng phục vụ |
 Dịch vụ | HTTP 5xx, p99 latency, traffic, SLO/SLA của ứng dụng | Đặt ưu tiên xử lý theo tác động người dùng |

Thiết kế cảnh báo có thời gian duy trì phù hợp để tránh tạo bão alert vì một spike ngắn. Ví dụ, API request error rate cao trong nhiều phút cùng với rollout bị treo là tín hiệu nghiêm trọng hơn việc một CLI client timeout đơn lẻ. Cảnh báo mất scrape target cũng quan trọng: thiếu metric không được hiểu nhầm thành control plane khỏe.

Khi thiết lập SLO, phân biệt request của client điều phối **critical** với request đọc thống kê hoặc batch. Một webhook deny hợp lệ do policy không phải lúc nào cũng là lỗi availability của API; cách phân loại phải dựa vào mục tiêu của hệ thống và labels/log thực tế.

## 13. Câu hỏi tự kiểm tra

**1.** Vì sao `kubectl get deployment` có thể chạy nhanh nhưng `kubectl apply` cùng Deployment bị `context deadline exceeded`?  
**Đáp án:** GET thường không gọi admission webhook. CREATE/UPDATE có thể match một webhook không phản hồi hoặc phản hồi chậm; cần truy ra webhook, Service/EndpointSlice, TLS, backend và đường mạng từ control plane.

**2.** `kubectl --request-timeout=8s get --raw='/readyz?verbose'` trả HTTP 200. Điều đó có chứng minh API Server p99 vẫn đạt SLO không?  
**Đáp án:** Không. Readiness là tín hiệu khả dụng của endpoint, không đo p99 của mọi đường xử lý. Cần request latency histogram và phép thử thực tế.

**3.** Một webhook cấu hình `failurePolicy: Fail`, `timeoutSeconds: 5` và backend không có endpoint ready. Với request matching, chuyện gì có thể xảy ra?  
**Đáp án:** API Server có thể không gọi được webhook và request bị từ chối khi lời gọi lỗi/timeout. Khôi phục backend hoặc Service là ưu tiên; không tự động chuyển `Fail` sang `Ignore`.

**4.** Request từ operator trả 429, APF rejected counter tăng mạnh sau khi operator bắt đầu polling 1 giây/lần trên hàng nghìn đối tượng. Giải pháp đầu tiên nên đánh giá?  
**Đáp án:** Giảm tải của operator bằng watch/informer, caching, backoff và concurrency hợp lý; đo queue/rejection sau thay đổi. Không nên đơn giản tăng QPS/burst cho tất cả client.

**5.** Vì sao `kubectl -n kube-system get pods -l component=etcd` không thấy Pod không chứng minh cluster thiếu etcd?  
**Đáp án:** Managed control plane có thể ẩn các Pod nội bộ; ngay cả cluster tự quản lý cũng có cách triển khai và nhãn khác nhau. Cần dựa vào quyền, kiến trúc và kênh observability thực tế.

**6.** Nếu webhook backend từ Pod ứng dụng truy cập được nhưng kube-apiserver vẫn timeout khi gọi webhook, nhánh nào còn phải kiểm tra?  
**Đáp án:** Đường mạng từ **control plane** tới Service/backend, firewall/routing, TLS trust, port và khả năng xử lý của webhook. Đường mạng Pod → Service khác với API Server → Service.

**7.** Trong dashboard thấy `apiserver_request_duration_seconds_bucket` tăng, nhưng không có metric webhook; nên kết luận webhook không liên quan?  
**Đáp án:** Chưa. Metric có thể không được expose/scrape. Xác minh dữ liệu, thông báo lỗi, cấu hình webhook và backend trước khi loại trừ.

## 14. Ghi nhớ khi vận hành

- **API chậm là triệu chứng xuyên lớp:** client/network, APF, admission webhook, kube-apiserver, etcd và aggregated APIs đều có thể tham gia.
- **Chỉ một số thao tác bị lỗi là manh mối mạnh:** `GET/LIST` so với `CREATE/UPDATE`, một API group so với toàn cluster, một namespace so với nhiều namespace.
- **Webhook yêu cầu kiểm tra cả cấu hình và đường đi:** rule match, `failurePolicy`, `timeoutSeconds`, Service/EndpointSlice, TLS và kết nối control plane.
- **Metric cần đọc cùng nhau:** request rate, latency, errors, APF wait/rejections, webhook duration và etcd/storage latency.
- **Quản lý rủi ro khi sửa sự cố:** bảo vệ admission policy, RBAC và độ bền dữ liệu etcd; thay đổi có mục tiêu, có kiểm chứng, có phương án rollback.
- **Phục hồi phải nhìn đến workload và dịch vụ:** API `readyz` ổn chưa đủ; controller cần reconcile thành công, Deployment đạt replica Available và Service đáp ứng người dùng.

### Tài liệu tham khảo

- [Kubernetes — Admission Webhook Good Practices](https://kubernetes.io/docs/concepts/cluster-administration/admission-webhooks-good-practices/)
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/)
- [Kubernetes — API Priority and Fairness](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/)
- [Kubernetes — API Server Health Endpoints](https://kubernetes.io/docs/reference/using-api/health-checks/)
- [Kubernetes — API Aggregation Layer](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/apiserver-aggregation/)
- [etcd — Monitoring](https://etcd.io/docs/v3.5/metrics/)
