# Thực hiện Recreate có cửa sổ bảo trì và kiểm chứng thời gian gián đoạn

## 1. Mục tiêu capstone

Capstone này mô phỏng một lần nâng cấp dịch vụ production bằng chiến lược **Recreate** trong cửa sổ bảo trì đã được thông báo. Người học lập kế hoạch downtime, chuẩn bị release và dữ liệu, đưa dịch vụ vào maintenance mode, dừng toàn bộ workload cũ, khởi chạy phiên bản mới, kiểm tra sức khỏe rồi mở lại traffic.

Bài thực hành tập trung vào Recreate trên Kubernetes Deployment và mở rộng quy trình tương đương cho VM/cloud server group. Người học cần chứng minh được thời gian gián đoạn thực tế bằng timestamp và evidence, so sánh nó với downtime budget, xử lý tình huống vượt cửa sổ và diễn tập rollback.

Sau capstone, người học có thể:

- Giải thích vì sao Recreate tạo khoảng trống giữa việc dừng workload cũ và khởi chạy workload mới.
- Phân biệt downtime của ứng dụng, downtime của một instance và thời gian maintenance window.
- Lập timeline, downtime budget, buffer và tiêu chí go/no-go.
- Chuẩn bị artifact, cấu hình, database, backup, traffic routing và rollback target.
- Thực hiện Recreate theo đúng trình tự trên Kubernetes hoặc VM/cloud.
- Kiểm tra startup, readiness, dependency, synthetic transaction và business flow.
- Ghi nhận downtime thực tế, nguyên nhân chênh lệch và biện pháp cải thiện.
- Giải thích trade-off giữa Recreate, Rolling Update, Blue-Green và Canary.

## 2. Bối cảnh bài thực hành

Một dịch vụ Orders API chạy trên Kubernetes, nhận traffic qua Ingress/Load Balancer và ghi dữ liệu vào database dùng chung.

| Thuộc tính | Giá trị giả lập |
| --- | --- |
| Service | orders-api |
| Namespace | production |
| Phiên bản hiện tại | v2.7.4 |
| Phiên bản đích | v2.8.0 |
| Artifact cũ | image digest sha256:old... |
| Artifact mới | image digest sha256:new... |
| Replicas | 3 |
| Database | PostgreSQL dùng chung |
| Traffic | HTTP API qua Ingress/Load Balancer |
| Background work | Queue consumer xử lý OrderCreated |
| Maintenance window | 30 phút |
| Downtime objective | Không quá 20 phút |
| Rollback target | v2.7.4 và config revision cũ |

Các giá trị chỉ là dữ liệu mô phỏng. Trong môi trường thật, thay bằng release ID, image digest, capacity, SLO và thời gian migration đã đo của dịch vụ.

**Tình huống:** release v2.8.0 nâng runtime và thay đổi một số truy vấn Orders. Đội vận hành chọn Recreate vì chấp nhận downtime có kế hoạch, muốn thay toàn bộ instance theo cùng một image/configuration revision và không cần duy trì hai nhóm application cùng lúc. Cửa sổ bảo trì được thông báo trước.

## 3. Recreate hoạt động như thế nào?

Recreate là chiến lược thay toàn bộ workload cũ bằng workload mới. Với Kubernetes Deployment, khi Pod template thay đổi và strategy là Recreate, Deployment controller kết thúc các Pod cũ trước khi tạo Pod mới của ReplicaSet mới.

~~~mermaid
flowchart TD
    A[Service v2.7.4 đang phục vụ] --> B[Đưa endpoint vào maintenance]
    B --> C[Drain request và dừng background work]
    C --> D[Terminate toàn bộ Pod cũ]
    D --> E[Khoảng trống: chưa có Pod phục vụ]
    E --> F[Tạo Pod v2.8.0]
    F --> G[Startup và readiness checks]
    G --> H[Synthetic và business smoke tests]
    H --> I[Đưa endpoint trở lại]
    I --> J[Service v2.8.0 phục vụ]
~~~

Điểm quan trọng:

- Các Pod cũ của Deployment được kết thúc trước khi Pod mới được tạo.
- Không có giai đoạn overlap giữa hai ReplicaSet của Deployment đó như Rolling Update.
- Trong khoảng chuyển đổi, Deployment có thể không có Pod sẵn sàng để phục vụ.
- Thời gian khởi động, migration, readiness và routing đều góp phần vào downtime.
- Rollback bằng Recreate cũng cần dừng workload mới trước khi tạo lại workload cũ, nên có thể tạo thêm một khoảng gián đoạn.

Recreate không tự động đưa toàn bộ hệ thống về maintenance. Nó chỉ điều khiển lifecycle của workload thuộc Deployment đó. Ingress, database, queue, scheduled jobs và các service khác có thể tiếp tục hoạt động nếu không được điều phối riêng.

### 3.1. Recreate trên Kubernetes khác RollingUpdate

Ví dụ cấu hình:

~~~yaml
spec:
  strategy:
    type: Recreate
~~~

Với Recreate, không cấu hình `maxSurge` hoặc `maxUnavailable`; các tham số đó thuộc RollingUpdate. Không giả định Deployment sẽ giữ lại một số Pod cũ để phục vụ trong khi Pod mới khởi động.

Recreate áp dụng cho Kubernetes Deployment. StatefulSet có cơ chế update strategy riêng; không đổi StatefulSet sang Deployment Recreate hoặc suy luận rằng hành vi của chúng giống nhau.

### 3.2. Recreate không luôn đồng nghĩa downtime toàn hệ thống

Nếu hệ thống có một service độc lập khác, static maintenance page, failover region hoặc endpoint dự phòng, người dùng có thể vẫn thấy một phản hồi có kiểm soát. Tuy vậy, chức năng Orders API được thay thế vẫn có khoảng thời gian không thể thực hiện nghiệp vụ.

Trong capstone này, downtime nghiệp vụ được đo từ lúc endpoint ngừng nhận request nghiệp vụ tới request nghiệp vụ hợp lệ đầu tiên được phục vụ lại. Smoke test và business verification được ghi thành mốc riêng để không nhầm thời điểm có traffic với thời điểm release đã được xác minh.

## 4. So sánh nhanh bốn chiến lược triển khai

| Tiêu chí | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Cách thay thế | Dừng toàn bộ bản cũ rồi tạo bản mới | Thay instance theo từng đợt | Tạo nhóm mới song song, sau đó chuyển traffic | Chuyển một phần traffic tới candidate rồi tăng dần |
| Downtime | Có khoảng gián đoạn nếu không có đường phục vụ dự phòng | Thường thấp nếu capacity/readiness đủ | Có thể gần như không gián đoạn khi cutover tốt | Thường không cần dừng toàn bộ traffic |
| Tài nguyên overlap | Thấp | Thấp đến vừa | Cao, thường cần hai nhóm | Tăng theo quy mô candidate |
| Version coexistence | Không trong cùng Deployment ở thời điểm thay | Có | Có | Có |
| Quan sát trước khi mở toàn bộ | Hạn chế, chủ yếu test trước khi mở endpoint | Quan sát trong rollout | Test Green trước cutover | Quan sát candidate dưới traffic thật |
| Rollback | Tạo lại bản cũ, thường có downtime lần nữa | Rollout ngược từng đợt | Chuyển traffic về nhóm cũ nếu còn sẵn sàng | Đưa traffic candidate về 0 |
| Rủi ro chính | Downtime kéo dài, startup/migration thất bại | Version skew và capacity trong rollout | Data/session incompatibility và chi phí overlap | Sample không đại diện hoặc gate thiếu tín hiệu |

Recreate phù hợp khi downtime có thể lên lịch và chi phí giữ hai phiên bản song song không hợp lý. Không nên chọn Recreate chỉ vì cấu hình đơn giản; phải chứng minh cửa sổ bảo trì đủ dài và có phương án phục hồi dữ liệu.

## 5. Định nghĩa downtime và downtime budget

### 5.1. Chọn mốc đo trước khi triển khai

Để so sánh kế hoạch với kết quả, thống nhất các mốc:

- **T_last_good:** thời điểm request nghiệp vụ cuối cùng được phục vụ thành công trước maintenance.
- **T_maintenance_on:** thời điểm endpoint bắt đầu trả maintenance response hoặc từ chối request nghiệp vụ.
- **T_new_ready:** thời điểm workload mới đạt readiness.
- **T_route_open:** thời điểm endpoint nhận lại traffic nghiệp vụ.
- **T_first_good:** thời điểm request nghiệp vụ đầu tiên thành công sau release.
- **T_verified:** thời điểm smoke test và business verification hoàn tất.

Trong capstone, downtime người dùng cảm nhận được tính từ T_maintenance_on tới T_first_good. Thời gian maintenance tới T_verified cũng được ghi riêng vì endpoint có thể mở lại nhưng chưa hoàn tất xác minh.

Nếu SLI của dịch vụ định nghĩa availability khác, phải dùng đúng SLI đó để báo cáo. Không đổi định nghĩa sau khi thấy kết quả thực tế.

### 5.2. Công thức ước lượng

Nếu các công đoạn chạy tuần tự:

```text
Planned downtime =
    traffic drain / maintenance activation
  + old workload shutdown
  + database migration (nếu nằm trong downtime)
  + new workload provision and startup
  + readiness and dependency checks
  + route registration / traffic reopen
  + first successful business request
```

Nếu một số công đoạn chạy song song, downtime phụ thuộc critical path: lấy tổng thời lượng của chuỗi phụ thuộc dài nhất thay vì cộng tất cả thời gian một cách máy móc.

**Downtime budget** là mức gián đoạn tối đa được chấp nhận. **Maintenance window** là khoảng thời gian đã đặt lịch, có thể bao gồm pre-check, downtime, verification và buffer. Hai giá trị không giống nhau.

### 5.3. Ví dụ downtime budget

| Công đoạn | Thời lượng ước lượng | Có nằm trong downtime? |
| --- | ---: | --- |
| Bật maintenance và drain traffic | 2 phút | Có |
| Dừng queue consumer và workload cũ | 1 phút | Có |
| Migration đã diễn tập | 4 phút | Có |
| Tạo Pod mới, pull image, startup | 5 phút | Có |
| Readiness và dependency checks | 2 phút | Có |
| Đăng ký endpoint và mở traffic | 1 phút | Có |
| Synthetic/business smoke test | 2 phút | Sau khi route mở; vẫn tính vào recovery verification |
| Buffer vận hành | 5 phút | Không phải thời gian thực hiện dự kiến |

Ước lượng downtime tới request đầu tiên thành công là khoảng 15 phút. Nếu tính tới khi verification hoàn tất, khoảng 17 phút. Với objective 20 phút, còn 3 phút dự phòng trong downtime budget và 5 phút buffer trong maintenance window 30 phút.

Không dùng bảng mẫu thay cho số đo. Hãy đo image pull, startup, migration, drain và health check trên môi trường tương đương production.

## 6. Tiêu chí go/no-go và điều kiện dừng

Trước khi mở maintenance window, xác định rõ:

**Go khi:**

- Change đã được duyệt đúng service, environment và artifact digest.
- Có rollback target và image/config cũ còn khả dụng.
- Backup/snapshot hoặc phương án phục hồi dữ liệu đã được xác minh.
- Migration đã chạy thử với dữ liệu đại diện và nằm trong budget.
- Cloud quota, node capacity, image registry và dependency sẵn sàng.
- Health checks, synthetic tests và maintenance route đã được kiểm tra.
- Có người điều phối, người thực thi và người xác minh.

**No-go hoặc dừng promotion khi:**

- Artifact digest không khớp approval.
- Backup không hoàn tất hoặc không có bằng chứng có thể khôi phục.
- Migration duration vượt budget hoặc có lock nguy hiểm.
- Database/dependency đang ở trạng thái degraded.
- Image pull hoặc startup trên staging vượt thời gian dự kiến.
- Không xác định được cách rollback sau migration.
- Cửa sổ bảo trì không còn đủ thời gian cho recovery và verification.

Khi đã dừng workload cũ, quyết định tiếp tục hay rollback phải dựa trên data compatibility và thời gian còn lại. Không mở traffic chỉ để kịp hết maintenance window khi business smoke test chưa đạt.

## 7. Chuẩn bị trước maintenance window

### 7.1. Chốt release identity

Ghi lại:

- Service, namespace, cluster/account, region và owner.
- Source commit SHA.
- Image tag và digest bất biến.
- Config/Helm values revision.
- Database migration version.
- Secret reference/version (không ghi secret value).
- Release ID và deployment ID.
- Phiên bản hiện tại và rollback target.

Không chỉ ghi tag như `latest`; tag có thể trỏ sang image khác sau này.

### 7.2. Kiểm tra artifact và cấu hình

- Xác minh image digest tồn tại trong registry.
- Kiểm tra signature/provenance nếu tổ chức sử dụng.
- Xác nhận runtime, port, probes, resource requests/limits.
- Kiểm tra env vars, config map và secret references.
- Kiểm tra service account, RBAC, network policy và certificate.
- Kiểm tra startup không phụ thuộc thao tác thủ công ngoài runbook.

### 7.3. Kiểm tra database và dữ liệu

- Xác định migration là additive, compatible hay destructive.
- Đo thời gian migration trên dữ liệu có quy mô gần production.
- Kiểm tra lock, transaction duration, index build và replication lag.
- Xác nhận code cũ có thể chạy với schema sau migration nếu cần rollback.
- Xác định backup/snapshot, thời điểm, retention và người có quyền restore.
- Chuẩn bị data reconciliation nếu có thao tác không thể rollback.

Recreate không tự làm cho migration an toàn. Nếu migration xóa cột hoặc đổi semantics, binary cũ có thể không hoạt động sau khi rollback. Ưu tiên expand-contract: thêm cấu trúc mới, deploy code tương thích, backfill và chỉ contract khi rollback window đã đóng.

### 7.4. Kiểm tra queue và background jobs

Xác định producer, consumer, scheduler và cron job nào có thể chạy trong lúc API ngừng:

- Tạm dừng consumer theo cơ chế an toàn.
- Không xóa queue để giảm backlog.
- Xác nhận message đã nhận/in-flight được hoàn tất hoặc retry đúng cách.
- Đảm bảo không chạy hai scheduler/worker trùng ngoài dự kiến.
- Ghi backlog, oldest message age và checkpoint trước khi dừng.
- Có kế hoạch resume và drain backlog sau khi release.

Nếu API ngừng nhưng producer vẫn phát event, cần bảo đảm event được lưu bền vững và consumer sẽ xử lý sau khi service sẵn sàng.

## 8. Chuẩn bị maintenance mode và traffic drain

### 8.1. Thông báo và maintenance response

Thông báo thời gian bắt đầu/kết thúc, service bị ảnh hưởng, chức năng thay thế và kênh cập nhật. Trên ingress/load balancer, có thể trả maintenance page hoặc mã HTTP phù hợp thay vì để client nhận connection reset liên tục.

Phải phân biệt:

- Endpoint public trả maintenance response.
- Health endpoint nội bộ vẫn cho phép operator kiểm tra trạng thái.
- Monitoring/synthetic probe được cấu hình để hiểu maintenance window, tránh tạo alert giả nhưng vẫn phát hiện lỗi ngoài dự kiến.

### 8.2. Drain request và connection

Trước khi terminate workload:

1. Ngừng nhận request mới hoặc route sang maintenance backend.
2. Chờ request đang xử lý hoàn tất trong drain timeout.
3. Theo dõi active connections, long-lived sessions và in-flight requests.
4. Dừng background scheduler/consumer theo runbook.
5. Ghi nhận request bị từ chối hoặc retry để đối chiếu.

Termination grace period giúp process hoàn tất shutdown trong giới hạn đã cấu hình, nhưng không đảm bảo mọi request đều thành công. Client timeout và retry policy cũng phải phù hợp để tránh tạo request trùng.

## 9. Ví dụ Kubernetes Deployment dùng Recreate

Manifest rút gọn:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
  labels:
    app: orders-api
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        release: v2-8-0
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: orders-api
          image: registry.example.internal/orders-api@sha256:new...
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
~~~

Đây là ví dụ để học. Thay image digest, probe path, resource sizing và namespace bằng cấu hình thực tế. Không đưa secret plaintext vào manifest.

### 9.1. Vai trò của probes

- Startup probe cho ứng dụng đủ thời gian khởi động; trong thời gian đó liveness chưa nên restart container.
- Readiness probe quyết định Pod có đủ điều kiện nhận traffic qua Service hay chưa.
- Liveness probe phát hiện process bị kẹt cần restart.

Readiness không thay thế synthetic business test. Một endpoint /health/ready có thể trả 200 dù payment hoặc database query quan trọng đang lỗi nếu ứng dụng không kiểm tra dependency đó.

### 9.2. Giới hạn của manifest

Manifest Deployment không tự cấu hình maintenance page, dừng producer, drain queue, backup database hoặc approval. Những việc này phải nằm trong runbook/pipeline và được xác minh riêng.

## 10. Lệnh kiểm tra Kubernetes trước khi thay đổi

Thực hiện trong đúng cluster/context và namespace đã được duyệt:

~~~bash
# Xác nhận context và namespace
kubectl config current-context
kubectl get namespace production

# Lưu trạng thái Deployment và lịch sử rollout
kubectl get deployment orders-api -n production -o wide
kubectl describe deployment orders-api -n production
kubectl rollout history deployment/orders-api -n production

# Kiểm tra Pod, ReplicaSet và image đang chạy
kubectl get pods -n production -l app=orders-api -o wide
kubectl get rs -n production -l app=orders-api
kubectl get deployment orders-api -n production -o yaml

# Kiểm tra Service và EndpointSlice
kubectl get service orders-api -n production
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api

# Kiểm tra event gần đây
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Lưu output hoặc reference vào deployment record theo chính sách. Không chia sẻ output có thể chứa thông tin nhạy cảm ra kênh công khai.

### 10.1. Xác minh old release

Ghi số replicas, Pod UID, image digest, config revision, node/zone và readiness. Kiểm tra tất cả Pod thuộc đúng release cũ; nếu đã có drift hoặc Pod chạy image khác, dừng để điều tra.

### 10.2. Kiểm tra cluster capacity

Xác nhận node có đủ CPU/memory để tạo lại 3 Pod mới, image registry truy cập được, quota không bị cạn và scheduler có thể đặt Pod. Recreate không cần giữ capacity cho hai ReplicaSet cùng phục vụ, nhưng vẫn cần capacity để tạo đủ Pod mới sau khi Pod cũ đã kết thúc.

## 11. Timeline triển khai mẫu trong cửa sổ 30 phút

| Mốc tương đối | Hành động | Gate |
| --- | --- | --- |
| T-30 phút | Xác nhận approver, incident bridge, owner và change ID | Approval còn hiệu lực |
| T-20 phút | Kiểm tra backup, artifact, migration, capacity và rollback target | Preflight PASS |
| T-10 phút | Thông báo maintenance, kiểm tra maintenance route và synthetic monitor | Maintenance path sẵn sàng |
| T+00 | Chuyển ingress/LB sang maintenance response | Request nghiệp vụ mới không vào Pod cũ |
| T+02 | Drain request, dừng consumer/scheduler theo kế hoạch | In-flight được xử lý |
| T+03 | Bắt đầu migration nếu migration nằm trong cửa sổ downtime | Migration gate PASS |
| T+07 | Cập nhật Pod template với Recreate | Old Pod bắt đầu terminate |
| T+08 | Xác nhận không còn Pod cũ | Không có version cũ nhận traffic |
| T+08 đến T+13 | Pod mới được tạo và startup | Startup/Readiness PASS |
| T+13 đến T+15 | Dependency và synthetic tests | Business smoke PASS |
| T+15 | Đăng ký target và mở traffic | Ingress/LB health PASS |
| T+15 đến T+17 | Theo dõi SLI, business KPI và queue | Không có regression |
| T+17 | Đóng maintenance và cập nhật trạng thái | Service owner xác nhận |
| T+17 đến T+30 | Buffer và theo dõi tăng cường | Không retire rollback evidence |

Các mốc là kế hoạch mẫu, không phải cam kết. Nếu migration hoặc startup kéo dài, người điều phối phải cập nhật ETA và quyết định theo downtime budget.

## 12. Thực hiện Recreate trên Kubernetes

### Bước 1 – Mở change và chốt trạng thái ban đầu

Ghi change ID, release ID, commit SHA, image digest, config revision, migration version, approver, executor và rollback target. Xác nhận maintenance window đang mở và không có change freeze khác.

### Bước 2 – Bật maintenance mode

Chuyển route public sang maintenance backend hoặc bật maintenance mode của ingress/gateway. Kiểm tra từ bên ngoài rằng request nghiệp vụ nhận đúng maintenance response. Giữ đường quản trị và health check nội bộ để theo dõi.

### Bước 3 – Drain và dừng công việc nền

Chờ request đang chạy hoàn tất. Dừng consumer/scheduler theo đúng semantics của queue. Ghi backlog, in-flight count và checkpoint. Xác nhận không còn job singleton đang chạy trên workload cũ.

### Bước 4 – Thực hiện migration đã được duyệt

Chạy migration job theo runbook, ghi migration ID và start/end time. Kiểm tra lock, row count, schema version và replication lag. Nếu migration vượt budget hoặc tạo lỗi, dừng và đánh giá rollback/data recovery trước khi tiếp tục.

### Bước 5 – Áp dụng Pod template mới

Cập nhật image digest/config revision trong Deployment đã cấu hình Recreate. Ví dụ:

~~~bash
kubectl apply -f deploy/orders-api.yaml
kubectl rollout status deployment/orders-api -n production --timeout=8m
~~~

Deployment controller sẽ terminate Pod cũ trước khi tạo Pod mới theo Recreate. Theo dõi ReplicaSet và Pod theo release label; xác nhận Pod cũ đã kết thúc và Pod mới đang được tạo.

### Bước 6 – Xác minh startup và readiness

~~~bash
kubectl get deployment orders-api -n production -o wide
kubectl get pods -n production -l app=orders-api -o wide
kubectl describe pods -n production -l app=orders-api
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Xác nhận:

- Desired replicas bằng 3.
- Updated/available replicas đạt 3.
- Pod mới dùng đúng image digest và config revision.
- Startup/readiness probe pass liên tục.
- Không có CrashLoopBackOff, ImagePullBackOff hoặc OOMKilled.
- EndpointSlice thể hiện condition readiness của target; chỉ target có condition Ready mới được Service đưa vào luồng traffic bình thường.

Nếu Pod mới chưa Ready, không mở traffic nghiệp vụ chỉ vì đã hết thời gian dự kiến.

### Bước 7 – Chạy synthetic và business smoke tests

Thực hiện test có kiểm soát:

- GET health/version endpoint nội bộ.
- Đọc một order test đã chuẩn bị.
- Tạo một order synthetic với idempotency key riêng trong môi trường phù hợp.
- Kiểm tra ghi/đọc database và event phát ra.
- Kiểm tra dependency như pricing/inventory.
- Xác nhận không gửi payment/email/shipment thật ngoài kế hoạch.

Lưu request ID, test run ID và kết quả. Dọn dữ liệu synthetic theo chính sách test.

### Bước 8 – Mở lại traffic

Chỉ khi health, smoke và business gates đạt:

1. Đưa target mới vào backend pool nếu chưa tự động.
2. Xác nhận load balancer health.
3. Chuyển route khỏi maintenance response.
4. Gửi một lượng request kiểm tra.
5. Theo dõi error rate, p95/p99, database, queue và business KPI.
6. Đóng maintenance khi service owner xác nhận.

## 13. Thực hiện Recreate tương đương trên VM/cloud

Trên VM hoặc server group, Recreate thường được mô phỏng bằng việc dừng nhóm instance cũ rồi tạo instance mới từ image/template đã pin. Tên API và thứ tự thao tác tùy nền tảng.

Quy trình tổng quát:

1. Ghi image ID, application artifact digest, launch template revision và config revision.
2. Chuyển load balancer sang maintenance response hoặc gỡ backend cũ.
3. Drain connection và dừng background work.
4. Stop/terminate nhóm VM cũ theo kế hoạch.
5. Chạy migration được duyệt.
6. Tạo VM mới từ machine image/template revision.
7. Bootstrap, lấy secret reference, đăng ký monitoring agent.
8. Chờ application health và synthetic tests.
9. Đăng ký backend mới, xác minh target health rồi mở traffic.
10. Giữ image/artifact cũ và release record trong rollback window.

Không xóa image cũ hoặc snapshot trước khi rollback window kết thúc. Nếu dùng autoscaling group/managed instance group, kiểm tra controller có tự tạo lại instance cũ do desired capacity hoặc template chưa cập nhật hay không.

## 14. Kiểm tra sức khỏe sau release

Health verification nên có nhiều lớp:

| Lớp | Kiểm tra | Điều kiện đạt |
| --- | --- | --- |
| Infrastructure | Node/VM, CPU, memory, disk, network | Không có saturation hoặc lỗi hệ thống |
| Process | Container/process khởi động | Không crash/restart bất thường |
| Startup | Initialization hoàn tất | Startup probe pass |
| Readiness | Có thể nhận request | Tất cả target mới Ready |
| Dependency | DB, cache, queue, service khác | Kết nối và thao tác cần thiết thành công |
| Synthetic | Request nghiệp vụ đại diện | Luồng test thành công |
| Business | Order completion, payment state, inventory consistency | Không vi phạm invariant |
| SLO | Error rate, latency, availability | Nằm trong guardrail |

Theo dõi tối thiểu một khoảng bake time sau khi mở traffic. Recreate không có candidate traffic để quan sát trước cutover, vì vậy cần smoke test và theo dõi chặt ngay khi traffic trở lại.

### 14.1. Theo dõi queue sau khi mở traffic

Resume consumer theo thứ tự và concurrency đã định. Theo dõi backlog, oldest message age, retry rate, DLQ và duplicate. Không tăng concurrency đột ngột nếu database vừa trải qua migration hoặc đang warm up.

### 14.2. Theo dõi business state

Kiểm tra order được tạo mới có trạng thái hợp lệ, không thiếu event, không tạo duplicate side effect và có thể đọc bởi downstream consumer. HTTP 200 không đủ để kết luận release thành công.

## 15. Đo downtime thực tế

Sau khi hoàn tất, điền timestamp thực tế:

| Mốc | Timestamp UTC | Evidence |
| --- | --- | --- |
| T_last_good |  | Access log/SLI |
| T_maintenance_on |  | Ingress/LB config event |
| T_old_pods_terminated |  | Kubernetes events/audit |
| T_migration_start/end |  | Migration log |
| T_new_pods_ready |  | Deployment/Pod conditions |
| T_route_open |  | LB/Ingress event |
| T_first_good |  | Request log/synthetic |
| T_verified |  | Smoke/business test report |

Tính:

```text
User-visible downtime = T_first_good - T_maintenance_on
Verification duration = T_verified - T_route_open
Total recovery duration = T_verified - T_maintenance_on
Budget variance = Actual downtime - Planned downtime
Window remaining = Window end - T_verified
```

Nếu có nhiều region hoặc endpoint, đo từng vùng và báo cáo worst-case cùng median. Không chỉ lấy thời điểm Pod Ready làm downtime end; endpoint có thể chưa được route hoặc business flow vẫn lỗi.

### 15.1. Phân tích variance

Nếu thực tế dài hơn kế hoạch, phân tách:

- Drain lâu hơn do request/connection kéo dài.
- Migration chậm do lock, index hoặc dữ liệu lớn.
- Image pull hoặc scheduling chậm.
- Startup probe/readiness cần nhiều thời gian.
- Dependency chưa sẵn sàng hoặc connection pool warm-up.
- Load balancer health check có interval/threshold lớn.
- Smoke test hoặc business verification phát hiện lỗi.

Không rút ngắn health check hoặc bỏ smoke test chỉ để làm số downtime đẹp hơn. Cải thiện bottleneck bằng đo đạc và thay đổi được kiểm chứng.

## 16. Rollback khi Recreate thất bại

Rollback cần được chuẩn bị trước khi dừng workload cũ. Với Recreate, rollback về image cũ vẫn là một lần thay workload: Pod mới bị kết thúc trước khi Pod cũ được tạo lại, do đó có thể có thêm downtime.

### 16.1. Trigger rollback

Ví dụ tiêu chí:

- Không có đủ Pod Ready trước rollback decision deadline.
- CrashLoopBackOff hoặc startup failure vượt ngưỡng.
- Synthetic/business test thất bại.
- Error rate/latency vượt SLO guardrail.
- Database migration làm code mới không thể phục vụ an toàn.
- Dependency hoặc data integrity bị ảnh hưởng.

Ngưỡng cụ thể phải được thống nhất trong change plan.

### 16.2. Trình tự rollback

1. Giữ maintenance mode để tránh request nghiệp vụ vào workload chưa ổn định.
2. Ghi trạng thái Pod, log, migration và database trước khi thay đổi tiếp.
3. Xác minh schema/data sau migration có tương thích với v2.7.4 không.
4. Nếu tương thích, áp dụng manifest cũ đã pin image/config revision.
5. Chờ Recreate tạo lại toàn bộ Pod cũ và readiness pass.
6. Chạy smoke/business tests trên bản cũ.
7. Mở traffic khi đạt gate.
8. Kiểm tra queue, event, retry và side effect.
9. Ghi rollback duration và incident/change record.

Ví dụ quay lại manifest đã lưu:

~~~bash
kubectl apply -f deploy/orders-api-v2.7.4.yaml
kubectl rollout status deployment/orders-api -n production --timeout=8m
kubectl get pods -n production -l app=orders-api -o wide
~~~

Có thể dùng `kubectl rollout undo` nếu revision history và cấu hình phù hợp, nhưng phải xác minh image/config/migration thực tế. Reapply manifest cũ được pin rõ ràng thường dễ audit hơn. Cả hai cách đều không tự rollback database data.

### 16.3. Khi rollback binary không an toàn

Nếu migration đã xóa/đổi semantics dữ liệu, code cũ có thể không đọc được schema mới. Khi đó:

- Không chạy down migration phá hủy một cách tự động.
- Cân nhắc roll-forward bằng bản sửa tương thích.
- Dùng feature flag hoặc adapter nếu có thể.
- Khôi phục backup chỉ khi đã hiểu RPO, dữ liệu phát sinh sau backup và quy trình replay.
- Đối soát event/payment/order side effects trước khi mở lại traffic.

Rollback deployment và rollback dữ liệu là hai quyết định khác nhau.

## 17. Kết thúc maintenance window

Chỉ đóng maintenance khi:

- Endpoint nghiệp vụ hoạt động và target health ổn định.
- Tất cả business smoke tests đạt.
- Error rate/latency trong guardrail.
- Database migration và replication state được xác minh.
- Queue consumer/scheduler đã resume theo kế hoạch.
- Backlog đang giảm hoặc trong mức bình thường.
- Không có duplicate hoặc data invariant bị vi phạm.
- Rollback target và release evidence còn được giữ theo policy.
- Service owner/incident commander xác nhận.

Gửi thông báo kết thúc maintenance, ghi downtime thực tế, trạng thái release và sự cố phát sinh. Nếu chưa đạt, cập nhật ETA và tiếp tục maintenance hoặc kích hoạt rollback theo tiêu chí đã duyệt.

## 18. Lỗi thường gặp trong capstone Recreate

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Không đo thời gian drain | Downtime vượt kế hoạch | Đo active request/connection trước maintenance |
| Chỉ dùng tag image thay vì digest | Không tái tạo chính xác bản cũ | Pin image digest và config revision |
| Dừng API nhưng quên queue consumer | Job chạy vào dependency đang migration | Inventory và pause/resume worker |
| Chạy migration destructive quá sớm | Rollback code cũ không còn tương thích | Expand-contract và test old code/new schema |
| Mở traffic ngay khi Pod Running | Request lỗi do app chưa Ready | Startup/readiness và smoke tests |
| Dùng liveness để kiểm tra mọi dependency | Restart loop khi dependency chập chờn | Tách startup, readiness và liveness |
| Không giữ old artifact/config | Rollback không thể tái tạo | Giữ release bundle trong rollback window |
| Không có maintenance route đã thử | Người dùng thấy connection reset | Test maintenance backend trước cửa sổ |
| Không kiểm tra EndpointSlice/target health | Traffic đi vào target chưa Ready | Xác minh routing sau khi mở |
| Đo downtime tới Pod Ready | Báo cáo thấp hơn gián đoạn thực | Đo tới first successful business request |
| Hết window nên bỏ qua verification | Release lỗi lọt production | Có buffer và go/no-go deadline |

## 19. Bài tập capstone theo từng giai đoạn

### Giai đoạn A – Lập kế hoạch

1. Ghi release ID, old/new image digest và config revision.
2. Xác định downtime objective và maintenance window.
3. Vẽ dependency graph Orders API, database, queue, inventory và pricing.
4. Ước lượng từng công đoạn trong downtime budget.
5. Xác định go/no-go, rollback trigger và người quyết định.

**Deliverable:** change plan, downtime budget và dependency map.

### Giai đoạn B – Preflight

1. Kiểm tra image digest, config, probes và resource requests.
2. Kiểm tra backup/snapshot và thử restore theo môi trường phù hợp.
3. Chạy migration rehearsal và đo duration.
4. Kiểm tra cloud/Kubernetes capacity, quota và registry.
5. Kiểm tra maintenance route, drain timeout và queue pause/resume.
6. Chốt rollback manifest và compatibility matrix.

**Deliverable:** preflight checklist với evidence cho từng mục.

### Giai đoạn C – Maintenance và Recreate

1. Bật maintenance response.
2. Drain request và connection.
3. Pause background consumer/scheduler.
4. Chạy migration đã được duyệt.
5. Cập nhật Deployment dùng strategy Recreate và image digest mới.
6. Xác nhận Pod cũ đã kết thúc trước khi Pod mới Ready.

**Deliverable:** deployment timeline và resource state before/after.

### Giai đoạn D – Verification và mở traffic

1. Chờ đủ replicas Ready.
2. Kiểm tra image/config revision.
3. Chạy dependency, synthetic và business smoke tests.
4. Đăng ký backend và mở traffic.
5. Theo dõi SLI/SLO, database, queue và business KPI.

**Deliverable:** health report, smoke test report và traffic reopen timestamp.

### Giai đoạn E – Diễn tập rollback

Trong môi trường lab, giả lập candidate không Ready hoặc business smoke test thất bại:

1. Giữ maintenance mode.
2. Kiểm tra data compatibility.
3. Chọn rollback hoặc roll-forward theo trạng thái schema.
4. Nếu rollback an toàn, áp dụng manifest cũ và chờ Recreate.
5. Chạy smoke tests và mở traffic.
6. Đo thời gian rollback và ghi evidence.

**Deliverable:** rollback decision record, rollback timeline và verification.

### Giai đoạn F – Báo cáo kết quả

1. Tính downtime thực tế và budget variance.
2. Phân tích công đoạn chiếm thời gian lớn nhất.
3. Nêu khác biệt giữa planned và actual timeline.
4. Ghi lỗi, nguyên nhân và contributing factors.
5. Đề xuất tối ưu có thể kiểm chứng.

**Deliverable:** capstone report có timeline, metrics, evidence và corrective actions.

## 20. Bộ dữ liệu ghi nhận kết quả

Người học có thể dùng bảng sau trong báo cáo:

| Nhóm | Trường cần ghi |
| --- | --- |
| Change | Change ID, approver, executor, maintenance window |
| Release | Old/new release ID, commit SHA, image digest, config revision |
| Database | Schema version, migration ID, backup/snapshot reference |
| Traffic | Maintenance start, drain complete, route open, target health |
| Kubernetes | Deployment revision, old/new ReplicaSet, Pod UID, readiness |
| Queue | Consumer state, backlog, oldest age, retry/DLQ |
| Verification | Startup, readiness, synthetic, business smoke result |
| Timing | T_last_good, T_maintenance_on, T_first_good, T_verified |
| Recovery | Rollback trigger, decision, target, duration, data reconciliation |
| Learning | Root cause, contributing factors, action owner, due date, verification |

Không ghi secret hoặc payload nhạy cảm vào báo cáo. Dùng ID/reference tới hệ thống evidence có phân quyền.

## 21. Tiêu chí đánh giá

| Tiêu chí | Điểm | Bằng chứng |
| --- | ---: | --- |
| Giải thích đúng Recreate và khác biệt với Rolling Update | 10 | Sơ đồ và mô tả lifecycle |
| Downtime budget và timeline hợp lý | 15 | Công thức, critical path, buffer |
| Preflight, approval, artifact và backup | 15 | Checklist có evidence |
| Maintenance, drain và dừng background work | 10 | Timeline và trạng thái queue |
| Thực hiện Recreate đúng thứ tự | 15 | Old workload terminated trước new workload Ready |
| Health, smoke và business verification | 10 | Test report và metric |
| Rollback/data compatibility | 15 | Decision record và rollback verification |
| Báo cáo downtime thực tế và bài học | 10 | Timestamp, variance và corrective actions |

**Điều kiện không đạt:** mở traffic khi workload chưa Ready; không biết artifact digest; không có rollback target; migration có thể phá dữ liệu mà không có recovery plan; hoặc báo cáo downtime không có timestamp/evidence.

## 22. Checklist cuối capstone

### Trước maintenance

- [ ] Change được duyệt đúng environment và artifact digest.
- [ ] Downtime objective, maintenance window và buffer đã xác định.
- [ ] Old/new image, config và migration revision đã pin.
- [ ] Backup/restore và rollback target đã xác minh.
- [ ] Database compatibility và migration duration đã test.
- [ ] Queue, scheduler, producer và consumer có kế hoạch pause/resume.
- [ ] Capacity, quota, registry và dependency đã kiểm tra.
- [ ] Maintenance route, health probes và smoke tests đã thử.

### Trong Recreate

- [ ] Maintenance response được bật và xác minh.
- [ ] Request/connection đã drain.
- [ ] Background work được dừng an toàn.
- [ ] Migration chạy đúng kế hoạch và có log.
- [ ] Pod cũ đã kết thúc trước khi Pod mới được tạo/Ready.
- [ ] Pod mới dùng đúng image digest/config revision.
- [ ] Readiness, dependency và synthetic checks đạt.

### Mở traffic và kết thúc

- [ ] Load balancer/Service chỉ route traffic bình thường tới target có health/readiness đạt.
- [ ] Business smoke test đạt.
- [ ] Error rate, latency, database và queue ổn định.
- [ ] Consumer/scheduler được resume có kiểm soát.
- [ ] T_first_good và T_verified được ghi.
- [ ] Downtime thực tế được so với budget.
- [ ] Rollback target/evidence được giữ trong rollback window.
- [ ] Change record và thông báo kết thúc được cập nhật.

### Sau capstone

- [ ] Có timeline với UTC, source và actor.
- [ ] Có phân tích variance và bottleneck.
- [ ] Có rollback decision/diễn tập và data compatibility evidence.
- [ ] Có corrective action với owner, due date và verification.
- [ ] Có bài học để quyết định lần sau nên dùng Recreate hay strategy khác.

**Ghi nhớ:** Recreate thay toàn bộ workload cũ trước khi tạo workload mới, nên cần một cửa sổ bảo trì có downtime budget rõ ràng. Thành công không chỉ là Pod mới Running; phải chứng minh traffic đã trở lại, business flow hoạt động, dữ liệu nhất quán và thời gian gián đoạn thực tế nằm trong mục tiêu đã thống nhất.
