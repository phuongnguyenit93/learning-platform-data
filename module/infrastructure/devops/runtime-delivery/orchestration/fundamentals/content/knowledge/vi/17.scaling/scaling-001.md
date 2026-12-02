# Phân biệt mở rộng ngang, mở rộng dọc và mở rộng số nút

## 1. Vì sao cần phân biệt các cách mở rộng?

Khi lưu lượng tăng hoặc workload cần nhiều tài nguyên hơn, một cluster Kubernetes có thể được mở rộng theo nhiều cách. Ta có thể tăng số Pod để chia tải, tăng CPU và memory cho từng Pod, hoặc bổ sung worker node để cluster có thêm năng lực chạy workload. Ba thao tác này liên quan với nhau nhưng giải quyết các giới hạn khác nhau.

Ba khái niệm chính:

- **Mở rộng ngang (horizontal scaling):** tăng hoặc giảm số bản sao của ứng dụng, thường là số Pod. Nhiều replica cùng xử lý công việc để tăng tổng năng lực phục vụ.
- **Mở rộng dọc (vertical scaling):** tăng hoặc giảm tài nguyên được cấp cho một Pod/container, thường là CPU và memory requests/limits. Mỗi replica có thể xử lý công việc lớn hơn hoặc có nhiều tài nguyên hơn.
- **Mở rộng số nút (node/cluster scaling):** thêm hoặc bớt worker node để tăng hoặc giảm tổng capacity của cluster. Node mới cung cấp nơi đặt Pod; nó không tự tạo thêm replica ứng dụng.

Một dịch vụ có thể cần cả ba. Ví dụ, khi request tăng, Horizontal Pod Autoscaler (HPA) tăng số Pod; nếu các Pod mới không có node để chạy, Cluster Autoscaler hoặc công cụ provisioning node bổ sung worker node. Nếu mỗi Pod thiếu memory vì kích thước dữ liệu xử lý tăng, đội vận hành có thể điều chỉnh tài nguyên theo chiều dọc.

## 2. Nhìn ba tầng scale trong cùng một kiến trúc

```mermaid
flowchart TB
    U[Traffic / workload tăng] --> H[Horizontal scaling\nTăng số Pod replicas]
    H --> P[Pods mới cần được lập lịch]
    P --> Q{Node còn đủ capacity?}
    Q -- Có --> R[Scheduler đặt Pod lên node hiện có]
    Q -- Không --> N[Node scaling\nBổ sung worker node]
    N --> R
    U --> V[Vertical scaling\nĐiều chỉnh CPU / memory mỗi Pod]
    V --> W[Pod có năng lực xử lý lớn hơn\nhoặc mức cấp phát phù hợp hơn]
    R --> S[Service phân phối traffic tới replicas Ready]
    W --> S
```

Sơ đồ mô tả mối liên hệ thường gặp. Vertical scaling có thể cần thay đổi Pod hoặc resize tài nguyên theo khả năng của cluster; node scaling cần thời gian cấp phát máy và khởi tạo node. Trong thực tế, các cơ chế có thể chạy song song nhưng cần được cấu hình để tránh scale quá mức hoặc dao động liên tục.

## 3. Mở rộng ngang: tăng hoặc giảm số Pod

### 3.1. Cách hoạt động

Với ứng dụng stateless, mỗi replica thường có thể thay thế cho nhau. Khi số replica tăng, Kubernetes tạo thêm Pod từ cùng Pod template. Service và EndpointSlice cập nhật tập backend để traffic có thể được gửi tới các Pod Ready mới.

Mở rộng ngang phù hợp khi:

- Có thể chia request hoặc công việc thành nhiều phần độc lập.
- Ứng dụng stateless hoặc trạng thái được lưu ở hệ thống dùng chung/bên ngoài.
- Năng lực tổng tăng tương đối theo số replica.
- Có thể phân phối traffic hoặc queue message tới nhiều replica.

Mở rộng ngang không luôn làm hiệu năng tăng tuyến tính. Nếu tất cả replica cùng phụ thuộc vào một database đơn lẻ, một lock toàn cục, một API bên ngoài có quota thấp hoặc một storage dùng chung đã bão hòa, thêm Pod có thể chỉ làm tăng cạnh tranh và tải lên dependency.

### 3.2. Scale thủ công

Có thể thay đổi số replica của Deployment bằng lệnh:

```bash
# Tăng workload lên 5 replica
kubectl scale deployment/orders-api --replicas=5 -n production

# Kiểm tra tiến trình scale
kubectl get deployment orders-api -n production
kubectl get pods -l app=orders-api -n production -o wide
```

Đây là thay đổi số bản sao tại thời điểm thao tác. Nếu manifest hoặc hệ thống GitOps tiếp tục khai báo `replicas: 3`, một lần đồng bộ sau có thể đưa số replica trở về ba. Trong môi trường quản lý bằng GitOps, nên cập nhật nguồn cấu hình theo quy trình của đội vận hành hoặc giao quyền điều khiển replica cho autoscaler theo thiết kế.

### 3.3. Horizontal Pod Autoscaler

HPA tự điều chỉnh số replica của một workload như Deployment hoặc StatefulSet dựa trên metric. HPA có thể sử dụng:

- **Resource metrics:** CPU hoặc memory của Pod/container, thường được cung cấp qua Metrics Server.
- **Custom metrics:** metric do ứng dụng hoặc hệ thống monitoring cung cấp, ví dụ số request đang chờ hoặc số message trong queue.
- **External metrics:** metric bên ngoài Kubernetes, ví dụ độ dài queue của dịch vụ message broker hoặc số tác vụ đang chờ ở hệ thống SaaS.

Với metric CPU dạng utilization, HPA so sánh CPU usage trung bình với CPU request. Ví dụ, nếu một Pod có CPU request 500m và usage trung bình 250m, mức utilization xấp xỉ 50%. Nếu mục tiêu là 70%, HPA có thể tăng hoặc giảm replica tùy số liệu tổng hợp và thuật toán điều khiển.

Công thức khái quát cho số replica mong muốn:

\[
R_{desired} = \left\lceil R_{current} \times \frac{M_{current}}{M_{target}} \right\rceil
\]

Trong đó \(M_{current}\) là metric hiện tại, \(M_{target}\) là metric mục tiêu và \(R\) là số replica. Công thức là cách hiểu trực quan; HPA còn áp dụng tolerance, giới hạn min/max, trạng thái metric, hành vi scale và các quy tắc xử lý Pod chưa sẵn sàng.

### 3.4. Ví dụ HPA theo CPU

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
        - type: Pods
          value: 4
          periodSeconds: 60
      selectPolicy: Max
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
      selectPolicy: Max
```

Ví dụ đặt tối thiểu ba và tối đa mười hai replica. HPA theo dõi CPU utilization trung bình với mục tiêu 70%. Khi tải tăng, policy cho phép tăng nhanh theo một trong hai giới hạn được chọn; khi tải giảm, stabilization window 300 giây giúp tránh giảm replica ngay sau một khoảng metric thấp ngắn. Các giá trị là ví dụ, cần điều chỉnh theo đặc điểm traffic và SLO.

HPA không tạo node. Nó chỉ thay đổi scale subresource của workload mục tiêu. Nếu scheduler không tìm được node đủ capacity cho Pod mới, Pod có thể ở trạng thái Pending cho tới khi có tài nguyên phù hợp.

### 3.5. Chọn metric phù hợp

CPU utilization phù hợp với workload mà mức tiêu thụ CPU tăng theo tải. Nhưng không phải dịch vụ nào cũng tăng CPU khi quá tải. Một worker có thể chờ queue và dùng CPU thấp dù backlog tăng. Một API có thể bị giới hạn bởi database connection hoặc latency của dịch vụ ngoài.

Metric nên phản ánh yếu tố thực sự cần scale:

| Loại workload | Metric có thể hữu ích | Lưu ý |
| --- | --- | --- |
| API nhận request | Request rate, concurrency, CPU, latency hoặc số request đang xử lý | Latency thường là chỉ báo SLO; cần tránh scale chỉ theo một metric nhiễu |
| Worker xử lý queue | Queue length, message age, số message chưa xử lý | Xem thêm tốc độ xử lý mỗi replica và giới hạn consumer của broker |
| Consumer stream | Consumer lag, partition assignment, throughput | Số replica có thể bị giới hạn bởi số partition |
| Batch worker | Số job chờ, thời gian hoàn thành dự kiến | Cần giới hạn concurrency và bảo đảm tác vụ an toàn khi retry |
| Cache/service đọc dữ liệu | Request rate, cache hit ratio, CPU, network | Thêm replica có thể làm tăng áp lực lên cache backend hoặc nguồn dữ liệu |

Không nên dùng latency làm metric duy nhất nếu chưa xác định nguyên nhân. Latency tăng do database lỗi không nhất thiết được giải quyết bằng cách thêm API Pod.

## 4. Mở rộng dọc: thay đổi tài nguyên của từng Pod

### 4.1. Requests và limits quyết định điều gì?

Mở rộng dọc thường thay đổi CPU và memory trong `resources.requests` và `resources.limits` của container:

- **Request** là nhu cầu được scheduler dùng để tính khả năng đặt Pod lên node. Với CPU, request cũng tham gia xác định trọng số tương đối khi các container cạnh tranh CPU.
- **Limit** là ngưỡng sử dụng được thực thi theo loại tài nguyên. CPU limit có thể gây throttling; memory limit có thể dẫn đến OOM kill nếu container vượt giới hạn.

Ví dụ, tăng memory request từ 512Mi lên 1Gi giúp scheduler tính Pod cần nhiều memory hơn. Tăng CPU limit từ 500m lên 1 CPU cho phép container có quota CPU cao hơn. Thay đổi request không tự tăng số Pod và thay đổi limit không làm node có thêm capacity.

### 4.2. Khi nào nên scale dọc?

Vertical scaling phù hợp khi:

- Một replica cần nhiều memory hơn để xử lý dataset hoặc cache lớn.
- Ứng dụng không dễ chia nhỏ thành nhiều replica.
- Tăng số Pod không giúp vì công việc cần chạy trong một tiến trình lớn.
- Workload bị throttling CPU hoặc OOM do request/limit quá thấp.
- Cần giảm cấp phát dư thừa sau khi đo mức sử dụng thực tế.

Ví dụ, một bộ xử lý báo cáo chỉ có thể xử lý một file lớn trong một tiến trình. Thêm nhiều replica không giúp chia file nếu ứng dụng chưa hỗ trợ partitioning; tăng memory cho Pod có thể là giải pháp phù hợp hơn.

### 4.3. Giới hạn của mở rộng dọc

Một Pod chỉ có thể được đặt lên node đáp ứng tổng requests và các ràng buộc scheduling. Tăng request quá lớn có thể khiến Pod Pending vì không node nào đủ allocatable resource, dù tổng tài nguyên trống trên nhiều node cộng lại có vẻ đủ. Đây là hiện tượng phân mảnh tài nguyên.

Thay đổi CPU/memory của Pod đang chạy có thể cần tạo lại Pod, tùy công cụ và khả năng in-place resize của phiên bản Kubernetes, runtime và loại tài nguyên. VPA ở chế độ `Recreate` có thể thay Pod để áp dụng request mới. Một số cluster hỗ trợ cập nhật tài nguyên tại chỗ với các điều kiện cụ thể; không nên giả định mọi workload đều resize được mà không gián đoạn.

Memory không thể co giãn tùy ý như CPU quota. Nếu mức dùng vượt memory limit, container có thể bị OOM kill. Giảm memory request/limit khi ứng dụng đang sử dụng nhiều có thể làm tăng rủi ro OOM hoặc eviction.

## 5. Vertical Pod Autoscaler

Vertical Pod Autoscaler (VPA) là thành phần bổ sung cho Kubernetes, phân tích lịch sử sử dụng và đưa ra khuyến nghị CPU/memory requests. Tùy cấu hình `resourcePolicy` và `controlledValues`, VPA có thể quản lý requests hoặc cả requests và limits.

Các thành phần thường gặp:

- **Recommender:** tính toán mức tài nguyên khuyến nghị từ metric lịch sử.
- **Updater:** xác định Pod cần được cập nhật theo chính sách.
- **Admission controller:** điều chỉnh request khi Pod được tạo mới dựa trên khuyến nghị.

VPA có thể hiển thị các trường như `target`, `lowerBound`, `upperBound` và `uncappedTarget`. Đây là thông tin khuyến nghị, không phải cam kết rằng workload sẽ đạt SLO ở mọi mức tải.

### 5.1. Ví dụ VPA chỉ đưa ra khuyến nghị

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: orders-api
  namespace: production
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  updatePolicy:
    updateMode: "Off"
```

`Off` cho phép quan sát khuyến nghị mà không tự cập nhật Pod. Cần cài đặt VPA và CRD tương ứng trước khi áp dụng. Sau khi đánh giá dữ liệu đủ đại diện, người vận hành có thể cập nhật manifest hoặc chọn chế độ tự động phù hợp.

### 5.2. Các chế độ cập nhật

| `updateMode` | Hành vi khái quát |
| --- | --- |
| `Off` | Chỉ đưa ra khuyến nghị, không tự cập nhật request của Pod |
| `Initial` | Áp dụng khuyến nghị khi tạo Pod mới |
| `Recreate` | Có thể xóa và tạo lại Pod để áp dụng tài nguyên mới |
| `InPlaceOrRecreate` | Ưu tiên resize tại chỗ nếu cluster hỗ trợ; nếu không có thể recreate Pod |

Khả năng và tên chế độ hỗ trợ phụ thuộc phiên bản VPA/Kubernetes. Cần xem tài liệu của phiên bản đang cài, đặc biệt khi sử dụng in-place resize. Nếu VPA recreate Pod, phải tính tới replica, readiness, PodDisruptionBudget, rollout và capacity để tránh giảm khả năng phục vụ.

## 6. Mở rộng số nút: tăng capacity của cluster

### 6.1. Node scaling là gì?

Node scaling trong phần này tập trung vào việc thay đổi số worker node hoặc số node trong node pool. Khi thêm node, cluster có thêm CPU, memory, storage cục bộ và năng lực mạng để scheduler đặt Pod. Khi bớt node, Pod trên node cần được di chuyển hoặc kết thúc theo quy trình drain/eviction và controller tạo lại ở nơi khác nếu desired state yêu cầu. Thay đổi kích thước máy của từng node (ví dụ chuyển sang instance có nhiều CPU/RAM hơn) là một dạng vertical scaling ở tầng hạ tầng; thao tác đó thường cần thay node hoặc node pool theo khả năng của nhà cung cấp và không đồng nghĩa với tăng số node.

Node scaling thường do nhà cung cấp cloud, managed node group, Cluster Autoscaler hoặc công cụ provisioning như Karpenter thực hiện. Cách cấu hình cụ thể phụ thuộc nền tảng; Kubernetes API không có một tài nguyên chuẩn duy nhất để mô tả mọi node pool của mọi cloud provider.

### 6.2. Cluster Autoscaler

Cluster Autoscaler thường quan sát Pod chưa thể lập lịch do thiếu tài nguyên hoặc ràng buộc node. Nếu có node group phù hợp và chính sách cho phép, nó yêu cầu hạ tầng bổ sung node. Khi node mới tham gia cluster và trở thành Ready, scheduler có thể đặt Pod Pending lên đó.

Cluster Autoscaler không đơn giản thêm node chỉ vì CPU usage trung bình của cluster cao. Tín hiệu quan trọng thường là Pod không thể được scheduler đặt lên node hiện có do requests hoặc ràng buộc scheduling. Vì vậy, requests quá thấp có thể làm cluster không nhận ra thiếu capacity, còn requests quá cao có thể khiến node được tạo nhiều hơn cần thiết.

Cluster Autoscaler cũng có thể giảm node khi node đủ điều kiện được xem là underutilized và các Pod trên đó có thể được chuyển sang node khác. Scale-down chịu ảnh hưởng bởi PDB, Pod local storage, DaemonSet, node affinity, topology, taints, giới hạn node group và các điều kiện bảo vệ khác.

### 6.3. Node pool và loại máy

Không phải Pod nào cũng chạy được trên mọi node. Cluster có thể có nhiều node pool với loại máy và đặc tính khác nhau:

- Node CPU general-purpose cho API và worker thông thường.
- Node memory-optimized cho cache hoặc workload dùng nhiều RAM.
- Node GPU cho workload machine learning hoặc xử lý tăng tốc.
- Node có local SSD hoặc network throughput cao cho workload chuyên biệt.
- Node theo vùng/zone để đáp ứng topology và yêu cầu lưu trữ.

Node selector, node affinity, taints/tolerations và topology spread constraints giúp Pod được đặt lên nhóm node phù hợp. Nếu Cluster Autoscaler không có node group đáp ứng các ràng buộc, Pod có thể tiếp tục Pending dù cluster đang có thể thêm node ở nhóm khác.

### 6.4. Scale-down node cần cẩn trọng

Khi giảm node, công cụ autoscaler thường phải xác định các Pod có thể di chuyển, yêu cầu eviction và chờ Pod được tạo lại ở node khác. Các Pod dùng local storage, workload đơn replica, PDB quá chặt hoặc affinity không phù hợp có thể ngăn scale-down.

Node scale-down không nên được xem là xóa máy đơn thuần. Cần bảo đảm:

- Pod có controller quản lý để được tạo lại nếu bị evict.
- Có đủ capacity ở node còn lại.
- PDB cho phép disruption tự nguyện.
- Stateful workload có quy trình detach/attach và bảo vệ dữ liệu.
- Graceful termination hoàn tất trước khi node bị xóa.
- DaemonSet và workload hệ thống được tính vào capacity còn lại.

## 7. So sánh ba kiểu mở rộng

| Tiêu chí | Mở rộng ngang | Mở rộng dọc | Mở rộng số nút |
| --- | --- | --- | --- |
| Thay đổi chính | Số Pod replica | CPU/memory mỗi Pod | Số worker node hoặc node pool |
| Đối tượng thường điều khiển | Deployment/StatefulSet | Container/Pod resources | Hạ tầng node group |
| Cơ chế tự động phổ biến | HPA | VPA | Cluster Autoscaler/node provisioner |
| Điều kiện hiệu quả | Có thể chia tải qua nhiều replica | Một replica cần thêm tài nguyên | Cluster thiếu nơi đặt Pod hoặc cần capacity khác loại |
| Giới hạn thường gặp | Dependency chung, giới hạn partition hoặc concurrency | Kích thước node, quota, phân mảnh và restart | Thời gian cấp node, quota cloud, vùng lỗi và chi phí |
| Tác động khi scale-up | Tạo thêm Pod, tăng tổng request | Pod cần nhiều tài nguyên hơn | Có thêm capacity để scheduler đặt Pod |
| Tác động khi scale-down | Kết thúc bớt Pod | Giảm request/limit hoặc resize Pod | Drain và xóa node |
| Rủi ro chính | Thêm tải lên dependency, cold start | Pod Pending, OOM hoặc gián đoạn khi recreate | Eviction, thiếu capacity hoặc node provisioning chậm |

## 8. Phối hợp HPA, VPA và Cluster Autoscaler

Ba cơ chế có thể tạo thành một chuỗi phản ứng:

1. Traffic tăng làm CPU usage hoặc queue backlog tăng.
2. HPA tăng số replica của Deployment.
3. Scheduler thử đặt Pod mới lên node hiện có.
4. Nếu không node nào đủ requests và ràng buộc, Pod ở trạng thái Pending.
5. Cluster Autoscaler hoặc node provisioner yêu cầu thêm node phù hợp.
6. Node mới Ready, scheduler đặt Pod lên node.
7. Pod hoàn tất startup và readiness; Service đưa endpoint vào tập backend sẵn sàng.

VPA có thể cung cấp khuyến nghị để điều chỉnh CPU/memory request cho mỗi Pod trong chuỗi này. Nhưng nếu VPA tăng request trong khi HPA đồng thời scale theo CPU utilization, hai cơ chế có thể tác động lẫn nhau.

### 8.1. HPA và VPA cùng điều khiển CPU

CPU utilization của HPA thường được tính tương đối so với CPU request. Nếu VPA thay đổi CPU request, cùng một mức CPU usage sẽ tạo ra tỷ lệ utilization khác. Ví dụ, container dùng 400m CPU:

- Với request 500m, utilization là 80%.
- Với request 1 CPU, utilization là 40%.

Nếu HPA đặt mục tiêu 70%, thay đổi request có thể làm HPA giảm hoặc tăng replica dù mức CPU tuyệt đối của ứng dụng không đổi. Vì vậy, cần xác định rõ cơ chế nào quản lý số replica và cơ chế nào quản lý tài nguyên mỗi Pod.

Một cách triển khai thường dùng là:

- HPA điều khiển số replica theo CPU hoặc metric nghiệp vụ.
- VPA ở chế độ `Off` để khuyến nghị request, sau đó người vận hành rà soát và cập nhật.
- Hoặc chỉ dùng VPA tự động cho workload không có HPA điều khiển cùng metric tài nguyên, theo hướng dẫn tương thích của phiên bản.

### 8.2. HPA và Cluster Autoscaler bổ sung cho nhau

HPA quyết định cần bao nhiêu Pod. Cluster Autoscaler quyết định có cần thêm node để đặt các Pod đó hay không. Nếu HPA tăng replica nhưng requests không phản ánh nhu cầu thực, Cluster Autoscaler có thể không mở rộng đúng lúc hoặc mở rộng quá mức.

Ví dụ, HPA tạo thêm bốn Pod, mỗi Pod request 1 CPU. Nếu node hiện tại không còn đủ allocatable CPU, các Pod mới Pending và Cluster Autoscaler có thể thêm node. Nếu request chỉ là 10m dù ứng dụng thường cần 500m, scheduler có thể xếp quá nhiều Pod lên node cũ; node không được thêm dù CPU thực tế đã bão hòa.

### 8.3. Scale đồng thời có thể tạo dao động

Nếu HPA scale nhanh, VPA tăng request, node autoscaler thêm node chậm và HPA lại giảm replica trước khi node mới Ready, cluster có thể lãng phí tài nguyên hoặc dao động. Cần điều chỉnh stabilization window, scale policies, min/max replicas, node provisioning limits và thời gian startup phù hợp.

## 9. Các yếu tố quyết định tốc độ và độ an toàn khi scale

### 9.1. Startup time và readiness

Pod mới không tạo capacity phục vụ ngay khi được tạo. Nó còn phải được schedule, pull image, khởi động tiến trình, nạp cấu hình, warm cache và vượt qua readiness probe. Nếu thời gian startup dài, HPA cần phản ứng sớm hoặc duy trì một mức replica tối thiểu đủ để hấp thụ burst.

Readiness probe cần phản ánh khả năng nhận traffic. Không nên đưa Pod vào Service chỉ vì tiến trình đã mở cổng nếu ứng dụng còn đang nạp dữ liệu hoặc kết nối dependency.

### 9.2. Scale-down và graceful shutdown

Khi giảm replica, Pod bị chọn để kết thúc cần có thời gian hoàn tất request, ngừng nhận công việc mới, commit dữ liệu và đóng kết nối. Dùng `terminationGracePeriodSeconds`, `preStop` hook và cơ chế graceful shutdown của ứng dụng phù hợp với thời gian xử lý thực tế.

Với worker, cần ngừng nhận message mới trước khi thoát và hoàn tất hoặc trả lại message đang xử lý. Với API, cần xử lý connection draining để load balancer không tiếp tục gửi request tới Pod đang dừng.

### 9.3. PDB và khả năng bảo trì

PodDisruptionBudget giới hạn một số voluntary disruptions thông qua Eviction API. PDB có thể ảnh hưởng tới drain node hoặc node scale-down; nó không bảo vệ trước mọi lỗi bất ngờ như node crash. PDB phải phù hợp với replica và SLO, nếu đặt quá chặt có thể khiến node không thể được drain.

### 9.4. Requests, limits và quota

Requests quyết định khả năng scheduling và là cơ sở cho một số metric autoscaling. Limits ảnh hưởng cách container sử dụng tài nguyên khi chạy. Namespace ResourceQuota, LimitRange, node allocatable và quota hạ tầng có thể giới hạn scale dù HPA muốn tăng replica.

## 10. Chọn chiến lược scale theo workload

| Kiểu workload | Chiến lược thường phù hợp | Lý do và lưu ý |
| --- | --- | --- |
| Web/API stateless | HPA + node autoscaling | Tăng replica theo request/CPU; kiểm tra database và connection pool |
| Queue worker | HPA theo queue length hoặc message age + node autoscaling | Tăng consumer khi backlog tăng; giới hạn concurrency và kiểm soát retry |
| In-memory cache | HPA hoặc VPA tùy kiến trúc | Replica ngang có thể phân tán cache; scale dọc tăng cache mỗi Pod nhưng cần xét memory limit |
| Batch job lớn | VPA hoặc chọn node lớn; có thể tăng số worker nếu tác vụ partition được | Một job có thể cần nhiều memory/CPU; kiểm soát số job chạy đồng thời |
| Stateful database | Thường scale dọc trước; scale ngang theo cơ chế replication/sharding của database | Tăng replica không tự chia dữ liệu hoặc bảo đảm consistency |
| GPU workload | Node pool GPU + scheduling constraints; scale Pod theo hàng đợi | Cần node đúng loại GPU và quota; Pod không thể chạy trên node CPU thông thường |
| DaemonSet | Node scaling quyết định số Pod theo node | Thêm node sẽ tạo thêm Pod DaemonSet; không scale replica độc lập như Deployment |

Không có chiến lược duy nhất tối ưu cho mọi workload. Cần dựa trên khả năng chia tải, đặc tính state, bottleneck, SLO, thời gian khởi động và giới hạn hạ tầng.

## 11. Quy trình thiết kế và kiểm chứng autoscaling

Một quy trình có thể áp dụng:

1. **Xác định bottleneck:** CPU, memory, queue, network, storage hay dependency đang giới hạn throughput?
2. **Định nghĩa mục tiêu:** SLO latency/error, thời gian xử lý queue, throughput hoặc thời gian hoàn thành batch.
3. **Đo baseline:** usage theo container, requests/limits, replica, node capacity, startup time và metric nghiệp vụ.
4. **Chọn tầng scale:** tăng Pod, tăng tài nguyên mỗi Pod hay thêm node; xác định có cần kết hợp nhiều tầng không.
5. **Đặt min/max và headroom:** bảo đảm replica tối thiểu, giới hạn chi phí và capacity node pool.
6. **Cấu hình metric và behavior:** chọn metric có quan hệ với bottleneck; điều chỉnh stabilization và scale policies.
7. **Kiểm thử tăng tải:** đo thời gian HPA phản ứng, thời gian node Ready, Pod startup và thời điểm endpoint được đưa vào Service.
8. **Kiểm thử giảm tải:** xác nhận scale-down không gây mất request, message hoặc dữ liệu.
9. **Quan sát và hiệu chỉnh:** kiểm tra Pending, throttling, OOM, queue age, PDB, node utilization và SLO.
10. **Ghi lại giới hạn:** quota cloud, max node, giới hạn partition, connection pool và chi phí.

## 12. Thực hành quan sát trạng thái scale

```bash
# Xem HPA và metric hiện tại
kubectl get hpa -n production
kubectl describe hpa orders-api -n production

# Xem số replica Deployment
kubectl get deployment orders-api -n production

# Xem Pod mới có Pending hay chưa
kubectl get pods -n production -l app=orders-api -o wide
kubectl describe pod <pod-name> -n production

# Xem CPU/memory hiện tại (cần Metrics Server)
kubectl top pods -n production -l app=orders-api --containers
kubectl top nodes

# Xem tài nguyên node và request đã được đặt
kubectl describe node <node-name>

# Xem sự kiện scheduling và autoscaling
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Xem trạng thái rollout và số replica sẵn sàng
kubectl rollout status deployment/orders-api -n production
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=orders-api
```

Với HPA dùng custom/external metrics, cần kiểm tra API aggregation layer và adapter tương ứng. Với Cluster Autoscaler, xem log và event của autoscaler hoặc giao diện node pool của nhà cung cấp; không phải mọi cluster đều cho người dùng truy cập trực tiếp thành phần này.

## 13. Lỗi thường gặp khi mở rộng

| Lỗi | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| HPA không có CPU request | Không tính được CPU utilization như mong muốn | Khai báo requests cho container và kiểm tra metric |
| HPA tăng Pod nhưng Pod Pending | Không đủ node capacity hoặc ràng buộc scheduling | Kiểm tra events, requests, node pool, quota và Cluster Autoscaler |
| HPA không phản ứng khi queue tăng | Đang dùng metric CPU không phản ánh backlog | Dùng custom/external metric như queue length hoặc message age |
| Thêm Pod làm database quá tải | Dependency chung là bottleneck | Giới hạn concurrency, connection pool, cache hoặc scale dependency |
| VPA tăng request khiến HPA giảm replica | HPA utilization thay đổi theo request | Phân định quyền điều khiển, dùng VPA Off hoặc metric phù hợp |
| Pod lớn không schedule được | Không node nào đủ tài nguyên hoặc bị phân mảnh | Chọn node pool lớn hơn, điều chỉnh request hoặc chia workload |
| Node mới lên chậm | Pod Pending lâu dù autoscaler đã yêu cầu node | Duy trì headroom, min node phù hợp và tối ưu image/startup |
| Scale-down gây lỗi request | Thiếu graceful shutdown hoặc connection draining | Dùng preStop, termination grace và readiness phù hợp |
| Node không scale-down được | PDB, local storage, affinity hoặc Pod không di chuyển được | Kiểm tra lý do autoscaler không thể drain/evict |
| Scale liên tục lên xuống | Metric nhiễu, ngưỡng quá nhạy hoặc thiếu stabilization | Điều chỉnh target, stabilization window và policies |

## 14. Câu hỏi tự kiểm tra

1. Mở rộng ngang thay đổi thành phần nào? Khi nào nó phù hợp với ứng dụng stateless?
2. Mở rộng dọc khác thay đổi số replica như thế nào?
3. Node scaling cung cấp điều gì cho scheduler và vì sao nó không tự tạo replica ứng dụng?
4. HPA sử dụng CPU request như thế nào khi tính CPU utilization?
5. Vì sao HPA có thể tăng replica nhưng các Pod mới vẫn Pending?
6. VPA `Off` khác `Recreate` như thế nào?
7. Vì sao HPA và VPA cùng điều khiển CPU có thể tác động lẫn nhau?
8. Cluster Autoscaler thường dựa vào tín hiệu nào để scale-up node?
9. PDB và graceful shutdown ảnh hưởng ra sao tới scale-down?
10. Một queue worker nên dùng metric nào nếu CPU thấp nhưng backlog tăng?

Mở rộng ngang tăng số bản sao để chia công việc; mở rộng dọc tăng tài nguyên cho từng bản sao; mở rộng số nút tăng capacity hạ tầng để chạy workload. HPA, VPA và Cluster Autoscaler giải quyết các phần khác nhau của bài toán. Khi metric phản ánh đúng bottleneck, requests được khai báo sát thực tế và các cơ chế scale phối hợp có giới hạn, cluster có thể đáp ứng tải thay đổi mà vẫn giữ được SLO và kiểm soát chi phí.
