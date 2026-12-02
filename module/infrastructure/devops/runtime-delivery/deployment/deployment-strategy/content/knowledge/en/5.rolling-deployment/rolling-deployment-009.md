# Phối hợp Rolling Update với tự động mở rộng quy mô

> **Chương:** Triển khai cuốn chiếu  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Rolling Update thay thế Pod của phiên bản cũ theo từng đợt. Horizontal Pod Autoscaler (HPA) có thể đồng thời thay đổi số replica của Deployment khi tải tăng hoặc giảm. Hai bộ điều khiển này phối hợp thông qua số replica mong muốn: HPA quyết định quy mô cần có, còn Deployment controller phân bổ Pod giữa ReplicaSet cũ và mới theo tiến độ rollout.

Sự phối hợp đó giúp dịch vụ vừa phát hành phiên bản mới vừa phản ứng với tải thực tế. Tuy nhiên, nếu chỉ tính tài nguyên theo số replica ban đầu, rollout có thể tạo thêm Pod vượt capacity; nếu HPA scale down quá nhanh, số Pod phục vụ có thể giảm trong lúc phiên bản mới chưa ổn định. Một release an toàn cần lập ngân sách cho cả **replica do autoscaling yêu cầu** và **Pod surge do Rolling Update tạo ra**.

Sau bài học, người học có thể:

- Giải thích vai trò của Deployment controller, ReplicaSet, HPA và Cluster Autoscaler.
- Cấu hình `maxSurge`, `maxUnavailable`, HPA và resource requests phù hợp với tải.
- Ước lượng số Pod và tài nguyên đỉnh khi HPA scale trong lúc rollout.
- Kiểm soát scale-up, scale-down, metric và thời gian ổn định của Pod mới.
- Phát hiện rollout bị nghẽn do thiếu capacity, readiness, quota hoặc metric.
- Quan sát tiến độ, dừng rollout và rollback trong khi autoscaling đang hoạt động.

## 1. Các bộ điều khiển phối hợp như thế nào?

### 1.1. Deployment và ReplicaSet

Deployment quản lý lịch sử phiên bản và trạng thái mong muốn của ứng dụng. Khi image hoặc Pod template thay đổi, Deployment tạo ReplicaSet mới. Trong Rolling Update, controller tăng dần số Pod của ReplicaSet mới và giảm dần ReplicaSet cũ theo `maxSurge` và `maxUnavailable`.

`spec.replicas` là tổng số replica mong muốn tại thời điểm hiện tại. Khi không có autoscaler, người vận hành hoặc hệ thống quản lý cấu hình đặt giá trị này. Trong quá trình rollout, Deployment controller duy trì tổng số Pod theo mục tiêu và phân phối chúng giữa ReplicaSet cũ/mới.

### 1.2. Horizontal Pod Autoscaler

HPA theo dõi metric của workload rồi cập nhật số replica mong muốn thông qua scale subresource của Deployment. Ví dụ, nếu CPU trung bình vượt mục tiêu, HPA có thể tăng `spec.replicas`; khi tải giảm ổn định, HPA có thể giảm số replica đến `minReplicas`.

Với metric CPU theo phần trăm utilization, Kubernetes so sánh mức sử dụng CPU trung bình với **CPU request** của Pod. Vì vậy, container cần khai báo `resources.requests.cpu`; nếu thiếu request cần thiết, utilization không thể được tính đúng cho metric đó và HPA có thể không đưa ra quyết định scale như mong muốn.

HPA không thay thế Rolling Update. HPA điều chỉnh quy mô của Deployment; Deployment controller tiếp tục điều phối các ReplicaSet cũ và mới. Trong thời gian rollout, HPA có thể tăng hoặc giảm số replica, nên số Pod thực tế có thể thay đổi ngay cả khi người vận hành không chỉnh manifest.

### 1.3. Cluster Autoscaler và capacity của node

HPA tạo nhu cầu về Pod. Nếu các Pod mới không thể schedule vì node hết CPU, memory, IP hoặc quota, chúng ở trạng thái `Pending`. Cluster Autoscaler có thể bổ sung node khi phát hiện Pod không schedule được và có node group phù hợp, nhưng việc cấp node cần thời gian và có thể bị giới hạn bởi quota hoặc cấu hình cloud.

Do đó cần phân biệt:

- **Pod autoscaling:** thay đổi số replica của workload, thường do HPA hoặc KEDA thực hiện.
- **Node autoscaling:** tăng/giảm số node để cung cấp capacity cho Pod, do Cluster Autoscaler hoặc cơ chế tương đương thực hiện.
- **Surge của rollout:** số Pod tạm thời vượt số replica mong muốn để thay phiên bản mà vẫn duy trì availability theo cấu hình.

HPA có thể yêu cầu thêm Pod nhanh hơn tốc độ node mới sẵn sàng. Nếu không có headroom, rollout có thể chậm hoặc dừng tiến độ dù metric đã yêu cầu scale-up.

## 2. Hiểu `maxSurge` và `maxUnavailable` trước khi bật autoscaling

Hai tham số này điều khiển mức thay thế Pod trong Rolling Update:

| Tham số | Ý nghĩa | Đánh đổi |
|---|---|---|
| `maxSurge` | Số Pod được phép tạo thêm vượt số replica mong muốn trong rollout | Surge lớn giúp có thêm Pod mới sẵn sàng trước khi xóa Pod cũ, nhưng cần thêm capacity |
| `maxUnavailable` | Số Pod tối đa được phép unavailable so với số replica mong muốn trong rollout | Giá trị lớn giảm nhu cầu surge nhưng có thể giảm số endpoint phục vụ |

Giá trị có thể là số nguyên hoặc phần trăm. Với phần trăm:

- `maxSurge` được làm tròn lên.
- `maxUnavailable` được làm tròn xuống.
- Không thể đặt cả hai bằng 0; ít nhất một trong hai phải cho phép tiến trình thay thế diễn ra.

Ví dụ Deployment có 6 replica:

| Cấu hình | `maxSurge` thực tế | `maxUnavailable` thực tế | Tổng Pod có thể có trong rollout |
|---|---:|---:|---:|
| `maxSurge: 25%`, `maxUnavailable: 0` | 2 | 0 | Khoảng tối đa 8 theo ngân sách surge |
| `maxSurge: 1`, `maxUnavailable: 25%` | 1 | 1 | Khoảng tối đa 7; có thể giảm xuống 5 Pod available theo ngân sách unavailable |
| `maxSurge: 0`, `maxUnavailable: 1` | 0 | 1 | Thay theo kiểu xóa một Pod cũ rồi tạo Pod mới; cần chấp nhận giảm capacity |

Đây là giới hạn điều phối của rollout, không phải cam kết rằng ứng dụng luôn có đúng số endpoint khỏe. Node failure, readiness lỗi, phụ thuộc quá tải hoặc tiến trình ứng dụng trả kết quả sai vẫn có thể gây gián đoạn.

`maxUnavailable: 0` thường phù hợp khi yêu cầu duy trì số Pod available trong lúc rollout và cluster có đủ capacity cho surge. Nếu không có chỗ schedule Pod mới, controller không thể tiến hành xóa Pod cũ theo nhịp mong muốn và rollout có thể bị kẹt.

## 3. Autoscaling thay đổi quy mô trong lúc rollout

### 3.1. Khi tải tăng

Giả sử Deployment đang có 8 replica và bắt đầu Rolling Update. Traffic tăng làm CPU vượt mục tiêu, HPA nâng số replica mong muốn lên 12. Deployment controller phải điều chỉnh tổng số Pod theo quy mô mới, đồng thời tiếp tục tiến trình thay thế phiên bản. Với `maxSurge: 25%`, surge ở quy mô 12 tương đương tối đa 3 Pod bổ sung theo cách tính phần trăm.

Vì vậy, ngân sách capacity phải được tính lại theo số replica HPA có thể yêu cầu, không chỉ theo `replicas` ban đầu. Nếu HPA có `maxReplicas: 30` và rollout dùng `maxSurge: 25%`, cần xem xét khả năng có khoảng 38 Pod trong giai đoạn surge ở quy mô tối đa (30 replica mong muốn cộng tối đa 8 Pod surge), ngoài các tài nguyên hệ thống và sidecar.

### 3.2. Khi tải giảm

Sau một đợt tăng tải, CPU có thể giảm trong lúc rollout vẫn đang diễn ra. HPA có thể giảm số replica mong muốn. Nếu scale down quá sớm, hệ thống giảm bớt Pod trong lúc phiên bản mới chưa có đủ thời gian phục vụ ổn định hoặc metric của bản mới chưa đủ mẫu.

Có thể giảm dao động bằng `behavior.scaleDown.stabilizationWindowSeconds` và giới hạn tốc độ scale-down. Cửa sổ ổn định giữ lại các khuyến nghị replica cao hơn trong khoảng thời gian cấu hình trước khi giảm quy mô. Đây là cơ chế làm chậm scale-down, không phải khóa autoscaling trong suốt release.

Với release quan trọng, nhóm có thể tạm thời nâng `minReplicas` hoặc điều chỉnh chính sách scale-down theo quy trình vận hành đã duyệt. Sau khi rollout hoàn tất và metric ổn định, trả chính sách về mức bình thường. Cần ghi lại thay đổi để tránh quên cấu hình tạm thời.

### 3.3. Khi metric bị ảnh hưởng bởi hai phiên bản

Trong rollout, HPA gắn với Deployment thường quan sát các Pod thuộc workload đó, bao gồm Pod của ReplicaSet cũ và mới. Nếu hai phiên bản có mức CPU, memory hoặc request xử lý khác nhau, metric trung bình có thể che khuất khác biệt giữa chúng.

Ví dụ v2 tiêu thụ CPU cao hơn v1 do thêm bước mã hóa. CPU trung bình toàn Deployment tăng và HPA scale out. Đây có thể là phản ứng đúng để bảo vệ latency, nhưng cũng có thể làm tăng tải database hoặc chi phí. Ngược lại, nếu v2 bị treo và không tạo đủ CPU usage, CPU trung bình có thể không phản ánh đúng lỗi nghiệp vụ.

Trong lúc phát hành, hãy tách dashboard theo `version` hoặc ReplicaSet để quan sát lỗi, latency và metric nghiệp vụ của từng phiên bản. HPA dựa trên metric scale của workload; release gate cần thêm metric phát hành để quyết định tiếp tục hay rollback.

## 4. Tính capacity cho autoscaling kết hợp surge

### 4.1. Công thức ước lượng

Gọi:

- (N): số replica mong muốn hiện tại do HPA hoặc cấu hình đặt ra.
- (S): `maxSurge` thực tế, sau khi làm tròn theo quy tắc Kubernetes.
- (R_c): CPU request của một Pod.
- (R_m): memory request của một Pod.

Ước lượng số Pod cần có thể schedule trong giai đoạn surge:

\[
N_{peak} \approx N + S
\]

Nhu cầu tài nguyên request ở mức đỉnh:

\[
CPU_{peak} \approx N_{peak} \times R_c
\]

\[
Memory_{peak} \approx N_{peak} \times R_m
\]

Đây là phép tính lập ngân sách cho một workload đơn giản. Khi lập capacity thực tế, cộng thêm sidecar, init container, DaemonSet, Pod overhead, topology constraint, system reserve và workload khác trên node. Nếu có nhiều container, tính tổng request của các container theo quy tắc scheduling của Kubernetes.

`N + S` là ước lượng cho số Pod mong muốn và surge đang được rollout controller quản lý. Pod cũ đã bắt đầu Terminating vẫn có thể tiếp tục chạy trong `terminationGracePeriodSeconds` và tiêu thụ tài nguyên sau khi Pod thay thế được tạo. Khi shutdown kéo dài, hãy cộng thêm phần tài nguyên chồng lấn này vào ngân sách thực tế; `maxSurge` không phải giới hạn tuyệt đối cho số tiến trình còn đang tiêu thụ CPU/memory tại một thời điểm.

### 4.2. Ví dụ tính toán

Một API có HPA `minReplicas: 6`, `maxReplicas: 30`; `maxSurge: 25%`, `maxUnavailable: 0`. Mỗi Pod request 250m CPU và 512 MiB memory.

Khi HPA cần 12 replica:

| Thành phần | Cách tính | Kết quả |
|---|---|---:|
| Replica mong muốn | (N=12) | 12 Pod |
| Surge | (ceil(12 \times 25\%)) | 3 Pod |
| Pod đỉnh ước lượng | (12+3) | 15 Pod |
| CPU request | (15 \times 250m) | 3.75 vCPU |
| Memory request | (15 \times 512\ MiB) | 7,680 MiB (7.5 GiB) |

Ở mức HPA tối đa 30 replica:

| Thành phần | Cách tính | Kết quả |
|---|---|---:|
| Replica mong muốn | (N=30) | 30 Pod |
| Surge | (ceil(30 \times 25\%)) | 8 Pod |
| Pod đỉnh ước lượng | (30+8) | 38 Pod |
| CPU request | (38 \times 250m) | 9.5 vCPU |
| Memory request | (38 \times 512\ MiB) | 19,456 MiB (19 GiB) |

Cluster cần đủ allocatable capacity để schedule các Pod theo requests, cộng headroom cho hệ thống và các workload khác. Nếu chỉ chuẩn bị capacity cho 30 Pod, 8 Pod surge có thể Pending và rollout bị chậm.

### 4.3. Capacity của dependency cũng phải scale được

Thêm Pod không chỉ tăng CPU và memory của ứng dụng. Nó có thể làm tăng:

- Số kết nối database và connection pool.
- Số request đồng thời đến cache, search service hoặc upstream API.
- Số consumer và mức concurrency của queue worker.
- Số IP Pod, load balancer target và giới hạn network.
- Chi phí log, trace, metric và license theo instance.

Ví dụ mỗi Pod mở tối đa 20 kết nối database. 38 Pod có thể yêu cầu đến 760 kết nối, chưa tính worker và dịch vụ khác. Nếu database chỉ chịu được 400 kết nối, scale-out làm tăng tải có thể khiến dependency quá tải. Cần đặt giới hạn pool theo ngân sách toàn hệ thống, dùng connection proxy/pooling khi phù hợp và theo dõi saturation trước khi tăng replica.

## 5. Cấu hình mẫu Deployment và HPA

Ví dụ dưới đây minh họa một API stateless. Cần thay image, namespace, resource request, probe và ngưỡng CPU theo số đo thực tế.

### 5.1. Deployment Rolling Update

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: prod
spec:
  # HPA sẽ quản lý số replica thông qua scale subresource.
  # Trong hệ thống dùng HPA, tránh đồng bộ một giá trị replicas cố định.
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 25%
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/catalog-api:v2
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            failureThreshold: 3
```

Khi dùng HPA, nên để HPA quản lý số replica và tránh khai báo một giá trị `spec.replicas` cố định bị công cụ triển khai đồng bộ ghi đè ở mỗi lần apply. Với GitOps hoặc Helm, cấu hình bỏ qua khác biệt ở trường replicas hoặc dùng cách tích hợp HPA được công cụ hỗ trợ.

### 5.2. HPA autoscaling/v2

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog-api
  namespace: prod
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-api
  minReplicas: 6
  maxReplicas: 30
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      selectPolicy: Max
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
        - type: Pods
          value: 4
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Min
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
        - type: Pods
          value: 2
          periodSeconds: 60
```

HPA trên giữ tối thiểu 6 Pod, có thể tăng đến 30, nhắm CPU utilization trung bình 65% của CPU request. Scale-up được phép tăng nhanh hơn scale-down; scale-down chờ 5 phút và bị giới hạn tốc độ để tránh giảm replica ngay sau một đợt tải ngắn.

Các giá trị này chỉ là ví dụ. Nếu CPU không phản ánh tốt tải, có thể dùng custom/external metric như request rate, queue depth hoặc số job đang chờ thông qua adapter phù hợp. Với queue-based workload, KEDA là một lựa chọn thường gặp để tích hợp sự kiện và metric queue với HPA.

## 6. Quy trình release khi HPA đang hoạt động

### 6.1. Trước rollout

1. Kiểm tra HPA có metric hợp lệ, không ở trạng thái `<unknown>` và số replica hiện tại nằm trong dự kiến.
2. Xác nhận `minReplicas`, `maxReplicas`, scale behavior và giới hạn quota.
3. Tính capacity cho `maxReplicas + maxSurge` hoặc một giới hạn release đã thống nhất.
4. Kiểm tra Cluster Autoscaler có node group phù hợp, quota cloud và thời gian tạo node.
5. Kiểm tra CPU/memory requests, startup/readiness probe, thời gian khởi động và graceful shutdown.
6. Xác nhận phiên bản cũ và mới tương thích với schema, API, event và dữ liệu dùng chung.
7. Ghi baseline metric theo version và metric phụ thuộc như database connection, queue lag, latency.

### 6.2. Trong rollout

1. Theo dõi số replica HPA mong muốn, số Pod tổng, số Pod Ready/Available và số Pod Pending.
2. Theo dõi tiến độ ReplicaSet mới tăng lên và ReplicaSet cũ giảm xuống.
3. Nếu tải tăng, xác minh HPA scale-up có capacity tương ứng; nếu Pod Pending, kiểm tra scheduling event và Cluster Autoscaler.
4. Nếu tải giảm, quan sát chính sách scale-down và cửa sổ ổn định; tránh giảm capacity quá nhanh khi release gate chưa hoàn tất.
5. So sánh metric kỹ thuật và nghiệp vụ giữa version cũ/mới; không dùng CPU trung bình toàn Deployment làm tiêu chí duy nhất.
6. Chỉ tiếp tục khi Pod mới Ready/Available, lỗi và latency nằm trong ngưỡng, dependency còn headroom và số mẫu đủ.

### 6.3. Sau rollout

- Xác nhận Deployment hoàn tất và ReplicaSet cũ đã về 0 theo kế hoạch.
- Tiếp tục quan sát metric sau khi 100% traffic vào phiên bản mới.
- Xác nhận HPA trở về hoạt động bình thường và số replica phù hợp với tải.
- Kiểm tra queue backlog, database connections, error rate, latency và kết quả nghiệp vụ.
- Gỡ capacity tạm thời hoặc trả `minReplicas`/behavior về chính sách chuẩn sau khi qua cửa sổ theo dõi.

## 7. Quan sát và xử lý tình huống bất thường

Các lệnh sau giúp xem trạng thái HPA, Deployment, ReplicaSet, Pod và sự kiện scheduling:

```bash
kubectl -n prod get hpa catalog-api -w
kubectl -n prod describe hpa catalog-api
kubectl -n prod get deployment catalog-api -w
kubectl -n prod get rs -l app=catalog-api
kubectl -n prod get pods -l app=catalog-api -o wide
kubectl -n prod get events --sort-by=.lastTimestamp
kubectl -n prod rollout status deployment/catalog-api --timeout=10m
kubectl -n prod rollout history deployment/catalog-api
```

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra và xử lý |
|---|---|---|
| HPA hiện `<unknown>` | Metrics Server/adapter lỗi, thiếu request hoặc metric không truy cập được | `describe hpa`, kiểm tra metrics API, resource requests và adapter |
| HPA tăng replica nhưng Pod Pending | Node thiếu CPU/memory, quota, IP hoặc constraint không phù hợp | `describe pod`, events, Cluster Autoscaler và quota cloud; bổ sung capacity hoặc điều chỉnh giới hạn |
| Rollout đứng ở phiên bản mới | Readiness fail, image pull lỗi, thiếu surge capacity hoặc Pod không schedule được | Kiểm tra Pod events, logs, probe và ReplicaSet; không xóa Pod cũ khi chưa có capacity phục vụ |
| CPU tăng đột ngột khi rollout | v2 tốn CPU hơn, cold start, cache warm-up hoặc tải thật tăng | Phân tích metric theo version, kiểm tra throttling và dependency; điều chỉnh scale target nếu có bằng chứng |
| HPA scale up/down liên tục | Metric dao động, thiếu stabilization hoặc threshold không phù hợp | Điều chỉnh `behavior`, cửa sổ quan sát và metric; kiểm tra baseline |
| Pod mới Ready nhưng lỗi nghiệp vụ tăng | Readiness chỉ xác nhận khả năng nhận traffic, không xác nhận kết quả nghiệp vụ | Dừng rollout, kiểm tra metric nghiệp vụ, đưa traffic về bản ổn định và rollback khi cần |
| Database quá tải sau scale-out | Connection pool/concurrency tăng theo số Pod | Giới hạn pool, concurrency, dùng proxy phù hợp và đặt ngưỡng scale theo năng lực DB |
| Rollout báo `ProgressDeadlineExceeded` | Deployment không tiến triển trong `progressDeadlineSeconds` | Kiểm tra nguyên nhân; dừng/rollback theo runbook. Trạng thái này tự nó không tự rollback Deployment |

### 7.1. Những điều không nên nhầm lẫn

- **HPA không tự bảo đảm capacity của node.** HPA có thể tăng desired replicas trong khi Pod vẫn Pending.
- **`maxSurge` không phải giới hạn tổng số Pod của cả cluster.** Nó giới hạn phần tăng thêm của rollout so với số replica mong muốn hiện tại; HPA và workload khác vẫn có thể làm nhu cầu tài nguyên tăng.
- **PDB không thay thế `maxUnavailable`.** PodDisruptionBudget chủ yếu bảo vệ trước các thao tác eviction tự nguyện qua Eviction API, chẳng hạn drain node. Nó không phải cơ chế điều khiển tiến độ rollout của Deployment; dùng `maxSurge`/`maxUnavailable` để kiểm soát Rolling Update.
- **Readiness không phải kiểm tra nghiệp vụ toàn diện.** Pod Ready có thể vẫn trả kết quả sai hoặc làm quá tải dependency.
- **Scale-out không tự giảm rủi ro.** Nhiều Pod hơn có thể làm tăng concurrency và tải lên database hoặc queue.

## 8. Rollback khi HPA đang điều chỉnh replica

Nếu phát hiện bản mới gây lỗi, trước tiên ngăn rollout tiếp tục tăng mức phơi nhiễm. Theo runbook, có thể rollback Deployment:

```bash
kubectl -n prod rollout undo deployment/catalog-api
kubectl -n prod rollout status deployment/catalog-api --timeout=10m
```

HPA có thể tiếp tục thay đổi số replica trong lúc rollback. Đây thường là hành vi mong muốn để duy trì capacity theo tải, nhưng cần kiểm soát nếu metric đang bị lỗi phiên bản mới làm sai lệch. Nhóm vận hành cần:

1. Xác nhận revision trước có thể chạy với dữ liệu và cấu hình hiện tại.
2. Đưa workload về phiên bản ổn định; theo dõi ReplicaSet cũ/mới và Pod Ready.
3. Giữ `minReplicas` đủ để phục vụ tải trong thời gian rollback và warm-up.
4. Kiểm tra HPA metric, tránh để metric lỗi hoặc mất dữ liệu gây quyết định scale sai.
5. Đối soát request, transaction và message đã được xử lý bởi phiên bản mới.
6. Chỉ trả autoscaling policy về mức chuẩn sau khi service và dependency ổn định.

Nếu HPA metric không đáng tin cậy hoặc scale-down có nguy cơ làm thiếu capacity trong rollback, người có trách nhiệm có thể tạm thời điều chỉnh chính sách hoặc replica theo runbook đã duyệt. Ghi nhận thay đổi và khôi phục cấu hình sau sự cố. Không xóa HPA một cách tùy tiện vì việc đó có thể để workload ở quy mô cố định ngoài dự kiến.

Rollback ứng dụng không tự hoàn tác schema migration, message đã phát hoặc side effect. Nếu dữ liệu mới không tương thích bản cũ, cần sửa dữ liệu, bù trừ hoặc roll-forward theo kế hoạch đã chuẩn bị.

## 9. Bài thực hành: phối hợp HPA và Rolling Update

Thực hiện trên staging với tải giả lập, không dùng production. Dùng hai image có thể phân biệt version và một endpoint thử nghiệm trả metric theo version.

1. **Chuẩn bị baseline.** Tạo Deployment v1 với resource requests, readiness/startup probe và Service. Đo CPU, memory, latency, request rate và kết nối database.
2. **Bật HPA.** Cấu hình min/max replicas và CPU target; tạo tải để xác nhận HPA scale-up, giảm tải để quan sát scale-down.
3. **Tính surge.** Chọn `maxSurge`/`maxUnavailable`; tính Pod đỉnh tại min, tải bình thường và maxReplicas. Đối chiếu với allocatable capacity và quota.
4. **Kiểm tra node autoscaling.** Tạo tình huống thiếu capacity trong staging; quan sát Pod Pending, event và thời gian Cluster Autoscaler bổ sung node.
5. **Bắt đầu rollout v2.** Giữ tải ổn định, theo dõi ReplicaSet, Pod Ready, HPA desired replicas và số Pod thực tế.
6. **Tăng tải giữa rollout.** Tạo spike có kiểm soát; xác minh HPA tăng replicas và rollout vẫn duy trì số Pod available theo chính sách.
7. **Giảm tải giữa rollout.** Giảm tải và quan sát scale-down stabilization; kiểm tra rollout có đủ Pod mới Ready trước khi thu hẹp quy mô.
8. **Tạo lỗi có kiểm soát.** Cho v2 tăng latency hoặc trả lỗi trên endpoint lab; quan sát metric theo version, dừng rollout và thực hiện rollback.
9. **Kiểm tra dependency.** Theo dõi connection pool, DB saturation, queue lag và giới hạn concurrency khi số Pod tăng.
10. **Báo cáo.** So sánh downtime, Pod đỉnh, CPU/memory request, thời gian scale, thời gian rollout, lỗi và thời gian rollback.

Bảng ghi nhận:

| Chỉ số | Giá trị |
|---|---|
| HPA min / max replicas | … |
| CPU target và CPU request mỗi Pod | … |
| `maxSurge` / `maxUnavailable` | … |
| Desired replicas lớn nhất trong rollout | … |
| Pod đỉnh thực tế và Pod Pending | … |
| CPU/memory request đỉnh | … |
| Thời gian từ HPA scale-up đến Pod Ready | … |
| Thời gian rollout hoàn tất | … |
| Latency p95 và error rate theo version | … |
| Database connections / queue lag đỉnh | … |
| Thời gian phát hiện và rollback | … |
| Số lần scale up/down trong release | … |

**Tiêu chí hoàn thành:** người học tính được capacity theo HPA maxReplicas cộng surge; giải thích được vai trò từng controller; chứng minh HPA và Deployment không làm mất điều kiện availability đã đặt trong tình huống lab; nhận diện được metric theo version và dependency; và thực hiện rollback trong khi HPA vẫn quản lý quy mô.

## 10. Checklist trước production

- [ ] HPA metric hoạt động và có resource requests phù hợp.
- [ ] `minReplicas` đáp ứng mức capacity tối thiểu của dịch vụ.
- [ ] `maxReplicas` được giới hạn theo năng lực ứng dụng và dependency.
- [ ] `maxSurge` và `maxUnavailable` phù hợp với SLO và capacity.
- [ ] Đã tính Pod đỉnh tại HPA maxReplicas cộng surge.
- [ ] Node Autoscaler, quota, IP và thời gian cấp node đủ cho nhu cầu dự kiến.
- [ ] Có startup/readiness/liveness probe và graceful shutdown phù hợp.
- [ ] Scale-down stabilization không làm giảm capacity quá sớm trong release.
- [ ] Dashboard phân tách version và có metric nghiệp vụ.
- [ ] Database, cache, queue và upstream chịu được concurrency tăng thêm.
- [ ] Hệ thống quản lý cấu hình không ghi đè replica do HPA điều khiển.
- [ ] Có ngưỡng dừng, người trực, runbook rollback và cách xử lý dữ liệu.
- [ ] Đã diễn tập tình huống HPA scale trong rollout và rollback.

**Nguyên tắc phối hợp:** HPA quyết định cần bao nhiêu replica theo tải; Deployment controller quyết định thay thế các replica đó giữa phiên bản cũ và mới; Cluster Autoscaler cung cấp node khi cần. Muốn Rolling Update ổn định, phải dự trù capacity cho cả quy mô HPA có thể yêu cầu lẫn surge, đồng thời kiểm soát scale-down và quan sát riêng từng phiên bản trong suốt release.
