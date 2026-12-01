# Xây dựng phương án khôi phục khi phiên bản mới không khởi động được

> **Chương:** Triển khai Recreate  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`  
> **Phạm vi:** xây dựng phương án phục hồi khi phiên bản mới không khởi động hoặc không đạt trạng thái sẵn sàng; khôi phục image, cấu hình và phụ thuộc, xác minh dữ liệu, khôi phục traffic và theo dõi dịch vụ trên Kubernetes hoặc cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao Recreate có thể làm dịch vụ gián đoạn khi phiên bản mới không khởi động.
2. Phân loại lỗi Pending, ImagePullBackOff, CreateContainerConfigError, CrashLoopBackOff và readiness failure.
3. Chuẩn bị phiên bản tốt gần nhất, cấu hình, secret, schema và lệnh khôi phục.
4. Thực hiện runbook trên Kubernetes mà vẫn giữ bằng chứng phục vụ điều tra.
5. Xác định khi nào có thể rollback ứng dụng, khi nào phải forward-fix hoặc phục hồi dữ liệu.
6. Xác minh traffic, endpoint, nghiệp vụ và background worker sau khi dịch vụ chạy lại.

## 2. Đặc điểm Recreate và lý do phải chuẩn bị recovery

Với chiến lược **Recreate**, khi cập nhật Deployment, Kubernetes dừng các Pod của phiên bản cũ trước khi tạo Pod cho phiên bản mới. Trong khoảng chuyển đổi, Service có thể không có endpoint sẵn sàng để phục vụ request. Chiến lược này phù hợp với workload chấp nhận cửa sổ bảo trì hoặc không thể chạy hai phiên bản cùng lúc, nhưng đổi lại có thể gây downtime.

Tình huống điển hình:

1. `checkout-api:v1` đang phục vụ giao dịch.
2. Đội vận hành cập nhật Deployment sang `checkout-api:v2`.
3. Các Pod v1 được kết thúc theo chiến lược Recreate.
4. Pod v2 được tạo nhưng không khởi động vì thiếu secret hoặc image không tải được.
5. Service không có endpoint Ready; request của người dùng thất bại hoặc timeout.
6. Đội vận hành cần khôi phục phiên bản đã biết tốt hoặc sửa lỗi cấu hình để dịch vụ hoạt động lại.

Nếu không có image cũ, cấu hình tương ứng và phương án tương thích dữ liệu, thời gian gián đoạn có thể kéo dài hơn nhiều so với thời gian triển khai dự kiến.

**Nguyên tắc quan trọng:** Recreate không xóa lịch sử ReplicaSet mặc định ngay lập tức. Nếu Deployment còn lưu revision và artifact cũ vẫn tồn tại, có thể đổi Pod template về revision trước để Kubernetes tạo lại Pod phiên bản cũ. Tuy nhiên, rollback ứng dụng không tự khôi phục ConfigMap/Secret đã sửa riêng, database schema, dữ liệu đã ghi hoặc side effect bên ngoài.

### Recreate và thời gian phục hồi

Thời gian người dùng bị ảnh hưởng có thể gồm:

```text
Downtime thực tế
  = thời gian dừng phiên bản cũ
  + thời gian scheduling / tải image
  + thời gian startup và warm-up
  + thời gian khắc phục nếu phiên bản mới lỗi
  + thời gian xác minh và mở lại traffic
```

Hai chỉ số cần phân biệt:

- **RTO (Recovery Time Objective):** mục tiêu thời gian tối đa để khôi phục dịch vụ.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian dữ liệu.

RTO của ứng dụng có thể đạt được bằng rollback image nhanh, nhưng RPO vẫn không đạt nếu phiên bản mới đã ghi dữ liệu sai hoặc migration làm mất dữ liệu. Phải lập kế hoạch cho cả hai.

## 3. Chuẩn bị trước khi bắt đầu Recreate

Recovery tốt nhất bắt đầu trước khi dừng phiên bản cũ. Mỗi lần triển khai nên có một gói thông tin đủ để người trực khôi phục mà không phải tìm kiếm trong lúc sự cố.

### 3.1. Lưu phiên bản đã biết tốt

Ghi lại:

- Image digest bất biến của phiên bản đang chạy tốt, ví dụ `registry.example.com/checkout-api@sha256:...`.
- Deployment revision và manifest đã được phê duyệt.
- Phiên bản ConfigMap, Secret reference và các biến môi trường liên quan.
- Phiên bản runtime, sidecar, init container và service account.
- Các tham số startup, readiness, liveness, resource requests/limits và termination grace period.
- Phiên bản chart hoặc commit Git nếu triển khai qua Helm/GitOps.
- Lệnh hoặc quy trình để quay về trạng thái đã biết tốt.

Không nên chỉ ghi tag như `latest` hoặc một tag có thể bị ghi đè. Nếu tag bị tái sử dụng, lệnh rollback có thể tải một image khác với image đã chạy trước đó. Image digest giúp xác định chính xác artifact.

### 3.2. Xác nhận lịch sử Deployment được giữ lại

Kubernetes Deployment có trường `revisionHistoryLimit` để giới hạn số ReplicaSet cũ được giữ. Nếu đặt bằng 0, không còn lịch sử ReplicaSet để dùng cho cách rollback dựa trên revision sau khi rollout hoàn tất.

Ví dụ:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 3
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 300
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/checkout-api@sha256:REPLACE_WITH_DIGEST
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /startup
              port: 8080
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /live
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
```

Đây là manifest minh họa. Thay digest và endpoint bằng giá trị thực tế. `progressDeadlineSeconds` giúp controller báo rollout không tiến triển trong thời gian quy định; trạng thái `ProgressDeadlineExceeded` **không tự động rollback Deployment**. Hệ thống cảnh báo hoặc runbook phải phản ứng với trạng thái đó.

### 3.3. Chuẩn bị cấu hình và secret có phiên bản

Deployment revision chủ yếu ghi nhận thay đổi trong Pod template. Nếu ConfigMap hoặc Secret được sửa riêng nhưng Pod template không thay đổi, rollback Deployment không nhất thiết đưa nội dung cấu hình cũ trở lại.

Nên:

- Quản lý cấu hình theo version hoặc immutable object khi phù hợp.
- Gắn checksum của ConfigMap vào Pod template để thay đổi cấu hình tạo revision mới.
- Dùng secret manager có version và biết cách chọn version trước đó.
- Ghi rõ biến môi trường/secret mới nào là bắt buộc với v2.
- Kiểm tra service account, RBAC, IAM và quyền truy cập secret.

Không đưa giá trị bí mật vào runbook, log hoặc command history. Runbook chỉ ghi tên secret và cách xác minh sự tồn tại/quyền truy cập.

### 3.4. Đánh giá migration và tương thích dữ liệu

Trước Recreate, xác định v2 có thay đổi database, cache, queue hoặc format file không. Trả lời:

- v1 có đọc được schema sau migration không?
- v2 có ghi dữ liệu mà v1 không hiểu không?
- Có message mới trong queue mà worker cũ không xử lý được không?
- Có migration phá hủy dữ liệu hoặc không thể đảo ngược không?
- Có backup và quy trình restore đã thử chưa?

Ưu tiên Expand–Migrate–Contract: mở rộng schema trước, deploy code tương thích, chuyển dữ liệu, rồi chỉ xóa cấu trúc cũ sau khi hết cửa sổ rollback. Nếu v2 đã thực hiện thay đổi không tương thích, rollback code có thể khiến dịch vụ tiếp tục lỗi.

### 3.5. Xác nhận khả năng cấp tài nguyên

Kiểm tra trước:

- Node còn đủ allocatable CPU/memory để chạy lại nhóm Pod cũ.
- Quota namespace và cloud chưa chạm giới hạn.
- Image cũ vẫn có trong registry và node có thể tải.
- PersistentVolume, mount, DNS, network policy và dependency vẫn sẵn sàng.
- Autoscaler, registry credentials và image pull secret hoạt động.

Recreate thường không cần giữ hai nhóm Pod cùng lúc, nhưng vẫn cần đủ capacity để khởi động lại phiên bản cũ sau khi dừng bản mới.

## 4. Nhận diện trạng thái lỗi khi phiên bản mới không khởi động

Không phải mọi lỗi đều là lỗi ứng dụng. Cần phân biệt Pod chưa được tạo, container không thể chạy, tiến trình crash hay ứng dụng chạy nhưng chưa Ready.

| Trạng thái / dấu hiệu | Nguyên nhân thường gặp | Nơi kiểm tra đầu tiên |
|---|---|---|
| `Pending` | Thiếu CPU/memory, quota, node selector, taint/toleration, PVC chưa bind | Pod events, scheduler events, quota và node |
| `ErrImagePull` / `ImagePullBackOff` | Sai image/tag/digest, registry unavailable, thiếu imagePullSecret | Pod events, registry và image reference |
| `CreateContainerConfigError` | ConfigMap/Secret không tồn tại, key sai, volume/config không hợp lệ | Pod describe, Pod spec và resource được tham chiếu |
| `CrashLoopBackOff` | Ứng dụng exit liên tục, lỗi startup, thiếu biến môi trường, migration fail | Container logs, previous logs, exit code |
| `Running` nhưng `0/1 Ready` | Readiness endpoint fail, dependency chưa sẵn sàng, warm-up quá lâu | Probe events, app logs, dependency health |
| `OOMKilled` | Memory limit quá thấp, leak hoặc startup spike | Container status, memory metrics, logs |
| `ProgressDeadlineExceeded` | Deployment không đạt tiến triển trong thời gian cấu hình | Deployment conditions, ReplicaSet và Pod |

Pod phase `Running` không có nghĩa ứng dụng phục vụ được traffic. Service thường chỉ đưa endpoint Ready vào tập backend phục vụ. Hãy kiểm tra cả Pod condition và EndpointSlice.

### Lệnh kiểm tra ban đầu

```bash
kubectl get deployment checkout-api
kubectl get replicasets -l app=checkout-api
kubectl get pods -l app=checkout-api -o wide
kubectl describe deployment checkout-api
kubectl get events --sort-by=.lastTimestamp
```

Chọn Pod mới bị lỗi để xem nguyên nhân:

```bash
kubectl describe pod <new-pod-name>
kubectl logs <new-pod-name> -c api
kubectl logs <new-pod-name> -c api --previous
```

`--previous` hữu ích khi container đã restart và cần đọc log của lần chạy trước. Thu thập log, event, image digest, exit code và thời điểm lỗi trước khi xóa Pod hoặc thay manifest để không mất bằng chứng.

## 5. Quy trình phản ứng khi Recreate thất bại

Một runbook thực tế nên được thực hiện theo thứ tự để giảm thời gian gián đoạn mà vẫn giữ đủ dữ liệu chẩn đoán.

### Bước 1 — Tuyên bố sự cố và dừng thay đổi tiếp theo

- Xác nhận dịch vụ đang gián đoạn hoặc chưa đạt readiness.
- Dừng pipeline/automation đang tiếp tục áp dụng cùng phiên bản.
- Chỉ định người điều phối sự cố và người thao tác cluster.
- Thông báo theo quy trình nội bộ nếu downtime ảnh hưởng người dùng.
- Không đồng thời chạy nhiều lệnh deploy/rollback từ nhiều phiên làm việc.

Mục tiêu là tránh trạng thái Deployment liên tục bị ghi đè trong lúc đang chẩn đoán.

### Bước 2 — Thu thập bằng chứng tối thiểu

Ghi lại:

- Namespace, Deployment, ReplicaSet và Pod mới.
- Revision hiện tại, image digest và thời điểm rollout.
- Deployment conditions, Pod events, exit code và restart count.
- Log ứng dụng, log init container và log lần chạy trước.
- Trạng thái Service, EndpointSlice và probe.
- Thay đổi ConfigMap/Secret, schema migration và dependency gần thời điểm deploy.

Không xóa ReplicaSet cũ hoặc dọn resource trước khi xác nhận thông tin cần thiết đã được lưu.

### Bước 3 — Phân loại lỗi và quyết định rollback hay sửa tại chỗ

**Có thể sửa tại chỗ** nếu nguyên nhân rõ ràng, thay đổi nhỏ và thời gian khắc phục nằm trong RTO. Ví dụ: bổ sung một key cấu hình bị thiếu, sửa imagePullSecret hoặc khôi phục quyền truy cập đã bị thay đổi.

**Nên rollback sớm** nếu lỗi nằm trong image, startup logic, runtime hoặc thay đổi phức tạp chưa rõ nguyên nhân; phiên bản trước còn tương thích với schema và dữ liệu hiện tại.

**Không rollback code một cách mù quáng** nếu migration đã xóa/đổi schema, v2 đã phát message mới mà v1 không hiểu, hoặc dữ liệu bị biến đổi không thể đảo ngược. Khi đó cần forward-fix để khôi phục tương thích, hoặc thực hiện kế hoạch restore/compensation đã được đánh giá RPO.

### Bước 4 — Khôi phục phiên bản đã biết tốt

Nếu Deployment có revision trước và history còn được giữ, xem lịch sử:

```bash
kubectl rollout history deployment/checkout-api
kubectl rollout history deployment/checkout-api --revision=<revision>
```

Sau khi xác nhận revision đích là bản đã biết tốt, có thể rollback:

```bash
kubectl rollout undo deployment/checkout-api --to-revision=<revision>
kubectl rollout status deployment/checkout-api --timeout=5m
```

Nếu dùng GitOps hoặc Helm làm nguồn trạng thái chuẩn, thực hiện revert commit hoặc rollback release qua chính quy trình đó. Thao tác sửa trực tiếp bằng kubectl có thể bị reconciler ghi đè trở lại trạng thái lỗi.

Rollback Deployment sẽ thay Pod template về revision trước và tạo Pod mới theo chiến lược Recreate. Các Pod v1 cũ không được “bật lại” từ bộ nhớ; Kubernetes khởi tạo Pod mới từ template cũ. Vì vậy, image cũ, cấu hình và phụ thuộc phải vẫn sẵn sàng.

Nếu revision history không còn hoặc cần khôi phục chính xác artifact, cập nhật manifest về image digest đã lưu và cấu hình version đã biết tốt qua nguồn quản lý triển khai. Không đoán tag từ tên release.

### Bước 5 — Khôi phục cấu hình và phụ thuộc đi kèm

Kiểm tra riêng:

- ConfigMap/Secret reference và version.
- Service account, RBAC/IAM và imagePullSecret.
- DNS, certificate, network policy và endpoint phụ thuộc.
- Database connection, cache, broker và queue.
- Init container, migration job hoặc startup script đã chạy.

Nếu cấu hình được quản lý riêng, đưa cấu hình về version tương thích với image đã rollback. Cần restart Pod nếu ứng dụng chỉ đọc cấu hình lúc startup; cập nhật ConfigMap không tự đảm bảo tiến trình đang chạy nạp lại nội dung.

### Bước 6 — Xác minh endpoint và mở lại traffic

Không coi việc Pod ở trạng thái Running là bằng chứng phục hồi. Kiểm tra:

```bash
kubectl get pods -l app=checkout-api
kubectl get endpointslices -l kubernetes.io/service-name=checkout-api
kubectl rollout status deployment/checkout-api --timeout=5m
```

Sau đó chạy smoke test từ đúng đường đi của người dùng hoặc qua ingress/gateway:

- Health endpoint và một request nghiệp vụ đọc.
- Một luồng ghi thử an toàn trong môi trường/tenant kiểm thử.
- Authentication/authorization.
- Kết nối database và dependency.
- Request timeout, HTTP 5xx, queue lag và log lỗi.

Chỉ mở lại traffic hoặc kết thúc maintenance mode khi endpoint Ready và kiểm tra nghiệp vụ đạt tiêu chí. Nếu có queue được buffer trong lúc downtime, tăng lưu lượng xử lý trở lại từ từ để tránh tạo spike ở downstream.

### Bước 7 — Theo dõi sau phục hồi

Theo dõi trong khoảng thời gian phù hợp với tải và SLO:

- Số replica Ready và restart count.
- HTTP 5xx, timeout, latency p95/p99.
- Tỷ lệ giao dịch thành công và lỗi nghiệp vụ.
- Database connection, query latency, lock và replication lag.
- Queue backlog, consumer lag và job retry.
- CPU/memory, OOM và autoscaling.
- Dấu hiệu dữ liệu trùng, mất hoặc xử lý hai lần.

Ghi thời điểm bắt đầu downtime, thời điểm có endpoint Ready, thời điểm smoke test đạt và thời điểm dịch vụ trở lại bình thường để tính RTO thực tế.

## 6. Ví dụ runbook Kubernetes từ Recreate đến rollback

Giả sử Deployment `checkout-api` đã chạy tốt với image digest cũ, sau đó được cập nhật sang image mới. Pod v2 không khởi động và Deployment không tiến triển.

### 6.1. Xem trạng thái

```bash
kubectl get deployment checkout-api -o yaml
kubectl get rs -l app=checkout-api
kubectl get pods -l app=checkout-api -o wide
kubectl describe deployment checkout-api
kubectl get events --sort-by=.lastTimestamp
```

Nếu Pod báo `CreateContainerConfigError`, đọc phần Events để xác định Secret/ConfigMap hoặc key bị thiếu. Nếu `CrashLoopBackOff`, lấy log hiện tại và log lần chạy trước. Nếu `Pending`, kiểm tra scheduler và quota trước khi kết luận image lỗi.

### 6.2. Xem revision và chọn bản tốt

```bash
kubectl rollout history deployment/checkout-api
kubectl rollout history deployment/checkout-api --revision=4
```

Revision 4 chỉ là ví dụ. Người vận hành phải đối chiếu image digest, thời điểm và thay đổi cấu hình để xác nhận đó là bản đã biết tốt.

### 6.3. Rollback

```bash
kubectl rollout undo deployment/checkout-api --to-revision=4
kubectl rollout status deployment/checkout-api --timeout=5m
kubectl get pods -l app=checkout-api -o wide
```

Nếu không chỉ định revision, `kubectl rollout undo deployment/checkout-api` thường chọn revision trước đó theo lịch sử rollout. Trong sự cố production, chỉ định revision đã xác minh giúp giảm nhầm lẫn.

### 6.4. Kiểm tra Service sau rollback

```bash
kubectl get endpointslices -l kubernetes.io/service-name=checkout-api
kubectl get deployment checkout-api
kubectl get pods -l app=checkout-api
```

EndpointSlice phải có endpoint sẵn sàng phù hợp với Service selector. Nếu Pod Ready nhưng không có endpoint, kiểm tra label selector, namespace, port và readiness condition.

### 6.5. Nếu rollback bằng GitOps

Với GitOps, quy trình phù hợp là:

1. Xác định commit/release đã biết tốt.
2. Revert thay đổi image/config trong Git bằng một commit theo quy trình sự cố.
3. Chờ controller đồng bộ.
4. Quan sát Deployment và xác minh endpoint.
5. Không tiếp tục sửa tay cùng resource nếu controller đang reconcile.

Không thay đổi hoặc xóa dữ liệu quản lý trạng thái của GitOps để ép rollback. Giữ lịch sử thay đổi để có thể điều tra sau sự cố.

## 7. Phân tích nguyên nhân theo từng nhóm lỗi

### 7.1. ImagePullBackOff

Nguyên nhân thường gặp:

- Image tag/digest không tồn tại hoặc registry chưa nhận artifact.
- Node không truy cập được registry do DNS, network hoặc TLS.
- Image pull secret sai, hết hạn hoặc thiếu quyền.
- Registry rate limit hoặc outage.

Cách xử lý:

1. Xác minh chính xác image reference trong Pod spec.
2. Kiểm tra event có thông tin lỗi pull.
3. Kiểm tra imagePullSecret được tham chiếu và quyền của node/service account.
4. Xác minh registry có artifact.
5. Nếu image mới không thể lấy trong RTO, rollback về digest cũ còn truy cập được.

Không thay bằng tag khác tùy tiện vì có thể chạy sai binary so với bản đã kiểm thử.

### 7.2. CreateContainerConfigError

Nguyên nhân thường là tham chiếu Secret/ConfigMap sai, key không tồn tại, volume hoặc cấu hình container không hợp lệ.

Cách xử lý:

- Dùng `kubectl describe pod` để xem Events.
- Đối chiếu tên resource và key với manifest đã phê duyệt.
- Kiểm tra namespace và quyền truy cập.
- Khôi phục config version tương thích hoặc rollback Pod template.

Không in nội dung Secret ra terminal/log khi kiểm tra. Chỉ xác minh resource/key có tồn tại và quyền đọc có hiệu lực.

### 7.3. CrashLoopBackOff

Nguyên nhân có thể là:

- Lỗi parse config hoặc thiếu biến môi trường.
- Ứng dụng yêu cầu runtime/library không có trong image.
- Startup migration thất bại.
- Không kết nối được DB hoặc service bắt buộc.
- Memory limit quá thấp gây OOM.
- Lỗi logic trong khởi tạo hoặc dependency injection.

Cách xử lý:

1. Thu thập log hiện tại và `--previous`.
2. Đọc exit code, reason và restart count.
3. Đối chiếu config, dependency và image digest.
4. Nếu lỗi không thể sửa nhanh, rollback image/config đã biết tốt khi dữ liệu tương thích.
5. Nếu migration đã thay đổi dữ liệu, đánh giá riêng trước khi khởi chạy bản cũ.

### 7.4. Running nhưng không Ready

Container có thể khởi động thành công nhưng readiness probe thất bại. Khi đó Pod không được coi là backend sẵn sàng của Service.

Kiểm tra:

- Endpoint readiness có đúng path/port và trả mã thành công không?
- Ứng dụng đã warm-up xong chưa?
- Dependency cần thiết có thể truy cập không?
- Readiness timeout/threshold có phù hợp startup thực tế không?
- Service selector và container port có khớp không?

Không tắt readiness probe chỉ để làm Deployment xanh. Làm vậy có thể đưa request vào ứng dụng chưa phục vụ an toàn và biến lỗi startup thành lỗi người dùng.

### 7.5. Migration hoặc dependency làm phiên bản mới thất bại

Nếu startup chạy migration rồi thất bại giữa chừng, cần biết migration có transaction hay checkpoint không, có chạy lặp an toàn không, và schema hiện tại đang ở trạng thái nào. Không chạy migration lần nữa hoặc down migration khi chưa hiểu tác động.

Nếu downstream service chưa hỗ trợ API mới, có thể cần rollback app hoặc khôi phục endpoint/config tương thích. Kiểm tra cả timeout, TLS, auth scope, rate limit và connection pool, không chỉ kiểm tra DNS.

## 8. Những trường hợp không nên rollback ngay

Rollback ứng dụng là lựa chọn tốt khi phiên bản cũ còn tương thích với trạng thái dữ liệu. Có những tình huống việc rollback có thể làm sự cố nặng hơn:

- v2 đã xóa hoặc đổi tên cột mà v1 cần.
- v2 đã ghi giá trị enum hoặc serialization mà v1 không hiểu.
- v2 đã phát message mới cho consumer cũ.
- v2 đã thực hiện giao dịch thanh toán, gửi email hoặc side effect bên ngoài.
- Migration có thay đổi dữ liệu không thể đảo ngược.
- Config/secret mới là bắt buộc cho mọi phiên bản sau khi rotate.

Trong các trường hợp này, lựa chọn có thể là:

1. **Forward-fix:** sửa v2 để có thể khởi động và tiếp tục phục vụ trong schema hiện tại.
2. **Khôi phục tương thích:** thêm lại cấu trúc/adapter để v1 chạy được.
3. **Restore:** phục hồi backup hoặc snapshot theo RPO, đánh giá tác động tới giao dịch phát sinh sau snapshot.
4. **Compensation/reconciliation:** sửa dữ liệu hoặc bù giao dịch đã phát sinh, có audit và idempotency.

Quyết định cần dựa trên trạng thái dữ liệu thực tế. Không chạy restore DB chỉ vì ứng dụng không khởi động; restore có thể làm mất giao dịch hợp lệ đã phát sinh.

## 9. Thiết kế giảm thời gian gián đoạn của Recreate

Recreate vẫn có khoảng trống phục vụ, nhưng có thể rút ngắn và làm cho khoảng đó dễ dự đoán hơn.

### 9.1. Hoàn tất chuẩn bị trước khi dừng bản cũ

- Build image, scan, test và đẩy image trước cửa sổ bảo trì.
- Xác minh image pull từ node/registry.
- Kiểm tra manifest bằng server-side dry-run.
- Kiểm tra secret/config/dependency và quota.
- Chạy migration tương thích trước nếu có thể.
- Chuẩn bị image digest và config version rollback.
- Chạy thử recovery trên staging với lỗi có chủ đích.

### 9.2. Giảm thời gian startup

- Tối ưu image size và startup path.
- Không chạy migration lớn đồng bộ trong quá trình app startup nếu có thể tách thành job.
- Đặt startup probe theo thời gian khởi động đo được.
- Warm-up cache hoặc connection pool theo kế hoạch.
- Tránh readiness quá sớm hoặc quá chặt.
- Đặt resource request đủ để scheduler cấp Pod nhanh và ứng dụng không bị throttling quá mức.

### 9.3. Giảm tác động tới người dùng

- Chọn cửa sổ bảo trì theo lưu lượng thấp.
- Thông báo thời gian bảo trì và hành vi khi request thất bại.
- Nếu phù hợp, đưa traffic sang trang bảo trì tĩnh hoặc endpoint fallback độc lập.
- Buffer job vào queue nếu nghiệp vụ hỗ trợ và kiểm soát idempotency.
- Drain request đang chạy trước khi dừng Pod; cấu hình graceful shutdown phù hợp.

Không thể biến Recreate thành zero-downtime chỉ bằng readiness probe. Nếu yêu cầu nghiệp vụ không chấp nhận khoảng trống backend, cần đánh giá chiến lược triển khai khác như Rolling Update hoặc Blue-Green.

## 10. Diễn tập recovery có kiểm soát

Không nên chờ sự cố production mới kiểm tra lệnh rollback. Có thể diễn tập trên staging hoặc namespace thử nghiệm:

1. Triển khai phiên bản v1 và xác nhận smoke test.
2. Lưu image digest, Deployment revision và cấu hình.
3. Chuẩn bị v2 có lỗi startup có chủ đích, ví dụ trỏ tới ConfigMap test không tồn tại.
4. Chuyển Deployment sang Recreate và áp dụng v2.
5. Quan sát Pod failure, events, Deployment condition và thời gian endpoint mất.
6. Thu thập logs/events trước khi thay đổi.
7. Rollback về revision v1 đã xác minh.
8. Đợi Pod v1 Ready, kiểm tra EndpointSlice và chạy smoke test.
9. Đo RTO từ lúc bắt đầu gián đoạn đến khi nghiệp vụ phục hồi.
10. Ghi lại bước nào gây chậm, thiếu quyền, thiếu artifact hoặc thiếu thông tin.

### Mẫu ghi nhận diễn tập

| Mốc | Thời điểm | Bằng chứng |
|---|---|---|
| Bắt đầu Recreate | | Change record / rollout timestamp |
| Pod v1 kết thúc | | Pod events |
| Pod v2 lỗi startup | | Pod status, exit code, logs |
| Phát hiện sự cố | | Alert / người trực |
| Bắt đầu rollback | | Revision và lệnh/commit |
| Pod v1 Ready | | Deployment/Pod conditions |
| Endpoint phục hồi | | EndpointSlice |
| Smoke test PASS | | Kết quả test |
| Dịch vụ bình thường | | SLO/metric dashboard |

RTO thực tế cần so với mục tiêu đã thống nhất. Nếu vượt mục tiêu, cập nhật runbook, giảm bước thủ công hoặc chuẩn bị artifact/config tốt hơn.

## 11. Mẫu recovery checklist cho người trực

**Trước khi deploy**

- [ ] Xác định image digest và revision đang phục vụ tốt.
- [ ] Xác nhận ReplicaSet history còn đủ để rollback.
- [ ] Lưu manifest và version ConfigMap/Secret reference.
- [ ] Xác nhận DB migration tương thích với bản cũ.
- [ ] Xác minh image, registry, quota, node capacity và dependency.
- [ ] Xác định RTO/RPO, cửa sổ bảo trì và người điều phối.

**Khi phiên bản mới không khởi động**

- [ ] Dừng pipeline/automation tiếp tục deploy.
- [ ] Lấy Deployment conditions, ReplicaSet, Pod status và Events.
- [ ] Lưu log hiện tại và log `--previous`.
- [ ] Phân loại Pending, ImagePullBackOff, config error, CrashLoop hoặc readiness failure.
- [ ] Xác định migration/side effect đã chạy chưa.
- [ ] Chọn sửa tại chỗ, rollback, forward-fix hoặc restore theo tình trạng dữ liệu.

**Sau khôi phục**

- [ ] Pod đã Ready và Service có EndpointSlice hợp lệ.
- [ ] Image digest và cấu hình đúng phiên bản đã chọn.
- [ ] Smoke test và luồng nghiệp vụ thành công.
- [ ] Queue, DB, cache và downstream ổn định.
- [ ] Metric lỗi, latency, saturation và restart trở lại ngưỡng.
- [ ] Ghi RTO thực tế, nguyên nhân và hành động phòng ngừa.

## 12. Câu hỏi tự kiểm tra

1. **Vì sao Recreate có thể làm Service không có endpoint trong lúc triển khai?**  
   *Vì Pod cũ đã bị dừng trước khi Pod mới đạt trạng thái Ready; Service không có backend sẵn sàng để nhận request.*

2. **`ProgressDeadlineExceeded` có tự động rollback Deployment không?**  
   *Không. Đây là condition cho biết rollout không tiến triển trong thời hạn; hệ thống cảnh báo hoặc người vận hành phải thực hiện recovery.*

3. **`kubectl rollout undo` có khôi phục ConfigMap, Secret và database không?**  
   *Không. Nó khôi phục Pod template theo revision; cấu hình quản lý riêng và dữ liệu cần quy trình riêng.*

4. **Khi nào không nên rollback ngay về v1?**  
   *Khi schema/message/data đã thay đổi theo cách v1 không hiểu hoặc side effect không thể đảo ngược; cần forward-fix hay khôi phục tương thích trước.*

5. **Pod ở trạng thái Running có đủ để kết thúc sự cố không?**  
   *Không. Phải đạt Ready, xuất hiện trong EndpointSlice, qua smoke test và có metric nghiệp vụ bình thường.*

**Kết luận:** phương án phục hồi cho Recreate phải chuẩn bị sẵn artifact đã biết tốt, cấu hình có version, lịch sử Deployment, đánh giá migration và runbook có thể thực hiện trong RTO. Khi phiên bản mới không khởi động, người vận hành cần giữ bằng chứng, phân loại nguyên nhân, chọn rollback hoặc forward-fix dựa trên tương thích dữ liệu, rồi xác minh Pod Ready, endpoint, nghiệp vụ và metric trước khi kết thúc sự cố.

