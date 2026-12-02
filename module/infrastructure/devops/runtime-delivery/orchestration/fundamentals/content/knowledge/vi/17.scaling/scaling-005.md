# Xử lý độ trễ khởi động và thời gian ổn định của vòng lặp mở rộng

Autoscaling không làm số Pod tăng lên ngay khi tải bắt đầu tăng. Kubernetes cần thu thập metrics, tính số replica mong muốn, cập nhật workload, chờ scheduler tìm node, kéo image, khởi động ứng dụng và đợi Pod đạt readiness. Sau khi tải giảm, hệ thống cũng không nên thu nhỏ ngay lập tức vì metrics có thể dao động trong thời gian ngắn.

Độ trễ từ lúc tải thay đổi đến khi capacity mới thực sự phục vụ được gọi là scaling latency. Nếu chỉ nhìn vào thời điểm HPA tăng `spec.replicas`, ta sẽ đánh giá thấp thời gian mở rộng thực tế. Cần xem toàn bộ chuỗi từ metrics pipeline đến Pod Ready, đồng thời cấu hình stabilization để tránh scale lên xuống liên tục.

## 1. Vòng lặp autoscaling hoạt động như thế nào?

HorizontalPodAutoscaler (HPA) là controller định kỳ đọc metrics, tính số replica cần thiết và cập nhật scale subresource của workload như Deployment hoặc StatefulSet. Controller không trực tiếp tạo Pod; ReplicaSet hoặc StatefulSet controller mới thực hiện việc điều chỉnh Pod theo số replica mong muốn.

Với một metric dạng utilization, phép tính cơ bản có thể biểu diễn như sau:

\[
desiredReplicas = \left\lceil currentReplicas \times \frac{currentMetric}{targetMetric} \right\rceil
\]

Ví dụ workload đang có 4 Pod, CPU utilization trung bình là 90% và mục tiêu là 60%:

\[
desiredReplicas = \left\lceil 4 \times \frac{90}{60} \right\rceil = 6
\]

HPA có thể đề xuất tăng từ 4 lên 6 Pod. Đây là phép tính cơ sở; tolerance, metrics thiếu, Pod chưa sẵn sàng, giới hạn min/max replica và scaling behavior có thể làm kết quả thực tế khác đi.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Workload nhận tải tăng] --> B[Metrics được thu thập]
    B --> C[HPA đọc metrics theo chu kỳ]
    C --> D[Tính số replica mong muốn]
    D --> E[Áp dụng min/max và scaling behavior]
    E --> F[Cập nhật scale subresource]
    F --> G[Workload controller tạo Pod]
    G --> H[Scheduler chọn node]
    H --> I[Kéo image, mount volume, chạy init containers]
    I --> J[Ứng dụng khởi động và warm-up]
    J --> K[Readiness thành công]
    K --> L[Endpoint nhận traffic]
```

HPA chỉ điều khiển số replica. Thời gian Pod mới có thể phục vụ còn phụ thuộc scheduler, node capacity, image registry, storage, startup time và readiness.

## 2. Các thành phần tạo ra scaling latency

Scaling latency thường là tổng của nhiều khoảng thời gian nối tiếp hoặc chồng lấp:

| Giai đoạn | Điều gì xảy ra? | Nguyên nhân gây chậm thường gặp |
| --- | --- | --- |
| Thu thập metrics | Metrics được scrape, lưu và cung cấp qua Metrics API | Scrape interval, metrics-server/adapter chậm, dữ liệu cũ hoặc thiếu |
| HPA reconcile | Controller đọc metrics, tính replica và cập nhật scale | Chu kỳ sync, API server tải cao, tolerance hoặc stabilization |
| Tạo Pod | ReplicaSet/StatefulSet tạo Pod mới | Admission webhook, quota, API server hoặc controller backlog |
| Scheduling | Scheduler tìm node thỏa mãn requests và ràng buộc | Thiếu CPU/memory, taints, affinity, topology spread, quota hoặc PVC topology |
| Chuẩn bị node | Cluster Autoscaler yêu cầu node mới nếu cần | Cloud provisioning, node boot, CNI, kubelet registration và autoscaler scan interval |
| Chuẩn bị container | Runtime kéo image, mount volume và chạy init container | Image lớn, registry chậm, volume attach, init job kéo dài |
| Startup và warm-up | Ứng dụng đọc cấu hình, mở connection pool, nạp cache/model | Cold start, dependency chậm, cache miss hoặc warm-up quá nặng |
| Readiness | Pod được xác nhận có thể nhận traffic | Readiness phụ thuộc chưa sẵn sàng hoặc probe timeout/threshold cao |

Nếu node còn capacity, Pod có thể được schedule ngay. Nếu không có node phù hợp, HPA vẫn có thể tăng replica mong muốn nhưng Pod ở trạng thái `Pending` cho tới khi Cluster Autoscaler bổ sung node hoặc có tài nguyên được giải phóng.

### 2.1. Đo thời gian tới khi capacity thực sự sẵn sàng

Nên đo ít nhất các mốc sau:

- `t0`: tải hoặc queue depth bắt đầu vượt ngưỡng.
- `t1`: metrics phản ánh mức tải mới.
- `t2`: HPA cập nhật số replica mong muốn.
- `t3`: Pod mới được tạo.
- `t4`: Pod được gán node.
- `t5`: container bắt đầu chạy.
- `t6`: Pod đạt Ready và xuất hiện trong endpoint phục vụ.

Tổng scaling latency tới capacity phục vụ là `t6 - t0`. Các khoảng `t1 - t0`, `t2 - t1`, `t4 - t3` và `t6 - t4` giúp xác định nút thắt nằm ở metrics, controller, scheduling hay startup.

Không dùng thời điểm `HPA desiredReplicas` tăng làm bằng chứng rằng capacity đã sẵn sàng. Hãy đối chiếu Pod Ready, EndpointSlice, request latency và queue backlog.

## 3. Metrics pipeline và chu kỳ HPA

### 3.1. HPA cần metrics mới và đúng

HPA có thể sử dụng:

- Resource metrics như CPU và memory, thường được cung cấp qua Metrics Server.
- Custom metrics của Kubernetes object hoặc Pod, ví dụ request rate, active requests hoặc queue depth được expose qua adapter.
- External metrics từ hệ thống bên ngoài cluster, ví dụ số message đang chờ hoặc số job cần xử lý.

Metrics Server không phải hệ thống lưu trữ metrics dài hạn. Nó cung cấp resource metrics hiện thời cho các thành phần như HPA và `kubectl top`. Custom/external metrics cần adapter tương ứng và phải được cấu hình đúng API.

Nếu metrics bị trễ, HPA phản ứng muộn. Nếu metrics thiếu hoặc không đại diện cho tải thực, HPA có thể tính replica sai hoặc không thể điều chỉnh như mong muốn.

### 3.2. Chu kỳ reconcile

HPA controller chạy theo chu kỳ đồng bộ được cấu hình trong controller manager. Giá trị mặc định thường gặp là 15 giây, nhưng có thể thay đổi theo phiên bản và cấu hình cluster. Chu kỳ ngắn hơn không tự động làm hệ thống scale nhanh hơn nếu metrics vẫn được cập nhật chậm hoặc Pod cần vài phút để startup.

Khi đo latency, cần phân biệt:

- Metrics scrape interval của nguồn dữ liệu.
- Độ trễ từ nguồn tới Metrics API/Custom Metrics API.
- Chu kỳ HPA reconcile.
- Thời gian controller tạo Pod và scheduler xử lý.

Giảm chu kỳ HPA quá mức có thể tăng tải lên control plane mà chỉ cải thiện ít nếu nút thắt nằm ở khởi động Pod hoặc cấp node.

### 3.3. Chọn metric phù hợp với loại tải

CPU utilization hữu ích khi tải xử lý tăng làm CPU của Pod tăng tương ứng. Tuy nhiên, CPU không phải tín hiệu tốt cho mọi hệ thống:

- Worker bất đồng bộ có thể cần scale theo queue depth hoặc số message chưa xử lý.
- API có thể cần scale theo request rate, concurrency hoặc số request đang chờ.
- Workload bị giới hạn bởi database connection hoặc external API có thể không cải thiện khi thêm Pod.
- Memory usage có thể giữ cao do cache dù request rate đã giảm; scale theo memory có thể khó scale down.

Với nhiều metrics, HPA tính đề xuất cho từng metric và chọn số replica lớn nhất để đáp ứng metric có nhu cầu cao nhất. Nếu một metric không lấy được, HPA có thể xử lý thận trọng và ghi event/condition; cần kiểm tra metric API thay vì giả định controller không hoạt động.

## 4. CPU requests, readiness và giai đoạn khởi động

### 4.1. CPU utilization được tính dựa trên requests

Khi HPA dùng CPU utilization, phần trăm utilization được tính so với CPU requests của container. Nếu container không khai báo CPU request, utilization của Pod có thể không tính được cho metric đó và HPA không có cơ sở đầy đủ để ra quyết định.

Ví dụ:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
```

Nếu container sử dụng trung bình 300m CPU với request 500m, utilization là 60%. Nếu thay request thành 1 CPU mà usage vẫn 300m, utilization giảm còn 30% dù lượng CPU thực tế không đổi. Vì vậy, thay đổi CPU requests có thể làm HPA scale khác đi.

Đặt request dựa trên quan sát tải thực tế và đặc tính ứng dụng. Request quá thấp làm utilization luôn cao và có thể khiến HPA scale quá nhiều; request quá cao làm utilization thấp và có thể trì hoãn scale out. Request cũng ảnh hưởng scheduling, nên phải cân bằng giữa hành vi autoscaling và khả năng đặt Pod lên node.

### 4.2. Pod mới có thể tạo CPU spike lúc startup

Một Pod mới thường tiêu thụ CPU cao khi nạp thư viện, biên dịch JIT, khôi phục cache hoặc mở nhiều kết nối. Nếu HPA đưa các mẫu CPU startup vào tính toán như tải phục vụ bình thường, controller có thể phản ứng quá mức và tạo thêm Pod trong khi các Pod mới cũng đang warm-up.

Kubernetes HPA có các cơ chế xử lý CPU initialization:

- `--horizontal-pod-autoscaler-cpu-initialization-period` xác định khoảng thời gian đầu mà CPU samples của Pod có thể bị bỏ qua trong tính toán, nếu được xem là trước khi Pod sẵn sàng. Giá trị mặc định thường gặp là 5 phút.
- `--horizontal-pod-autoscaler-initial-readiness-delay` xác định khoảng thời gian đầu sau khi Pod bắt đầu mà các lần chuyển readiness được xử lý theo quy tắc khởi tạo. Giá trị mặc định thường gặp là 30 giây.

Đây là tham số của HPA controller manager, không phải field đặt trực tiếp trong từng HPA resource. Giá trị thực tế phụ thuộc cấu hình control plane và phiên bản Kubernetes.

### 4.3. Readiness probe cần phản ánh thời điểm có thể phục vụ

Readiness quá sớm có thể đưa Pod vào endpoint khi ứng dụng chưa nạp cấu hình, cache hoặc connection pool thiết yếu. Readiness quá muộn khiến Pod đã có thể phục vụ nhưng chưa nhận traffic, kéo dài scaling latency và dồn tải lên các replica cũ.

Thiết kế readiness theo khả năng phục vụ thực tế:

- Kiểm tra listener và các thành phần nội bộ đã khởi tạo.
- Kiểm tra phụ thuộc thật sự bắt buộc cho request chính.
- Không chờ mọi cache không thiết yếu hoặc mọi dịch vụ ngoài phải hoàn hảo.
- Dùng timeout/threshold phù hợp và tránh health check quá nặng.
- Khi warm-up có thể thực hiện song song, tránh buộc mọi Pod nạp toàn bộ dữ liệu lớn trước khi phục vụ bất kỳ request nào.

`startupProbe` cho phép ứng dụng khởi động lâu mà không bị liveness probe kết luận lỗi quá sớm. Startup probe không tự đánh dấu Pod Ready; readiness vẫn là tín hiệu quyết định Pod có thể nhận traffic.

## 5. Stabilization window giúp tránh scale dao động

Metrics có thể tăng giảm nhanh theo burst, batch job hoặc dao động ngắn. Nếu HPA scale lên ngay khi metric tăng và scale xuống ngay khi metric vừa giảm, replica count sẽ dao động liên tục, gây cold start, cache churn và tải lên control plane.

`behavior` trong HPA v2 cho phép điều khiển scale up và scale down riêng biệt. Trường `stabilizationWindowSeconds` giữ lại các đề xuất replica trong một cửa sổ thời gian và chọn đề xuất thận trọng:

- Với scale down, controller dùng đề xuất cao nhất trong cửa sổ để tránh thu nhỏ quá sớm sau một đợt giảm metric ngắn.
- Với scale up, controller dùng đề xuất thấp nhất trong cửa sổ nếu có cấu hình stabilization, nhằm tránh tăng quá nhanh vì một spike ngắn.

Giá trị mặc định thường gặp là cửa sổ scale up 0 giây và scale down 300 giây. Các giá trị có thể được cấu hình khác đi trong HPA `behavior`.

Ví dụ HPA với CPU target và thời gian ổn định khi scale down:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: order-api
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-api
  minReplicas: 3
  maxReplicas: 20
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

Ví dụ này cho phép scale up theo mức tăng lớn hơn trong hai policy: tối đa 100% số replica hoặc 4 Pod trong 60 giây. Scale down dùng cửa sổ ổn định 300 giây và giới hạn tốc độ giảm tối đa 25% mỗi 60 giây. Giá trị cần được hiệu chỉnh theo tốc độ startup, tải và năng lực hệ thống.

### 5.1. Stabilization window khác với scaling rate policy

Hai nhóm cấu hình giải quyết hai vấn đề khác nhau:

| Cấu hình | Tác dụng | Câu hỏi cần trả lời |
| --- | --- | --- |
| `stabilizationWindowSeconds` | Làm mượt quyết định bằng cách xét các đề xuất trong một cửa sổ thời gian | Có nên phản ứng ngay với thay đổi metric ngắn hạn không? |
| `policies` | Giới hạn số Pod hoặc phần trăm replica thay đổi trong một khoảng thời gian | Có thể tăng/giảm nhanh tới mức nào? |
| `selectPolicy` | Chọn policy áp dụng khi có nhiều policy | Dùng tốc độ thay đổi nhanh nhất, chậm nhất hay tắt hướng scale đó? |

`selectPolicy: Max` thường chọn mức thay đổi lớn nhất trong các policy đang áp dụng; `Min` chọn mức nhỏ nhất; `Disabled` tắt hướng scale tương ứng. Cần kiểm tra default và hành vi theo phiên bản cluster nếu không khai báo rõ.

PodDisruptionBudget không phải giới hạn cho HPA scale down. PDB được kiểm tra khi một thao tác dùng Eviction API; khi HPA giảm `replicas`, workload controller thực hiện scale theo số lượng mong muốn và không dùng PDB làm cơ chế chặn. Vì vậy, cần đặt scale-down stabilization và policies phù hợp, đồng thời bảo đảm ứng dụng chịu được việc giảm replica.

### 5.2. Chọn cửa sổ ổn định theo đặc tính tải

- Dịch vụ API có tải burst ngắn nhưng Pod khởi động nhanh: giữ scale down đủ lâu để tránh co cụm ngay sau spike.
- Worker xử lý queue: cân nhắc queue depth và thời gian backlog; scale down khi queue giảm bền vững và worker đã xử lý xong message đang giữ.
- Ứng dụng có warm-up cache lâu: scale down quá sớm có thể xóa Pod vừa nạp cache, rồi lại phải tạo Pod mới khi tải tăng.
- Workload có chi phí node cao: scale down cần cân bằng chi phí với thời gian dự phòng để chịu burst kế tiếp.

Không đặt cửa sổ quá dài chỉ để tránh dao động. Điều đó giữ nhiều replica nhàn rỗi và tăng chi phí. Hãy chọn dựa trên phân bố thời gian của tải, thời gian startup và SLO.

## 6. Scale up nhanh nhưng không vượt khả năng phục vụ

Scale-up policy có thể giới hạn tốc độ tăng replica. Nếu giới hạn quá chặt, HPA không kịp đáp ứng tải; nếu quá rộng, nhiều Pod cùng khởi động có thể gây áp lực lên image registry, database, DNS, cache hoặc control plane.

Khi chọn tốc độ scale up, xem xét:

- Thời gian một Pod cần để đạt Ready.
- Mức tải hiện tại và tốc độ tăng tải.
- Năng lực node còn trống.
- Tốc độ mở rộng connection pool và giới hạn kết nối database.
- Tải warm-up lên cache hoặc dịch vụ ngoài.
- Tỷ lệ request có thể retry và mức độ idempotent.

Nếu một Pod cần 90 giây để khởi động nhưng traffic tăng gấp đôi trong 20 giây, HPA phản ứng sau khi metrics được thu thập sẽ không thể bù ngay capacity. Cần giữ `minReplicas` đủ lớn, dùng tải dự báo hoặc scale theo tín hiệu sớm hơn nếu hệ thống hỗ trợ.

### 6.1. Giữ baseline bằng minReplicas

`minReplicas` duy trì một mức capacity tối thiểu. Với dịch vụ có yêu cầu availability hoặc startup lâu, không nên đặt min quá thấp chỉ để tiết kiệm chi phí. Baseline giúp xử lý tải thông thường và burst ngắn trong lúc autoscaling bổ sung Pod.

`maxReplicas` cũng cần được chọn có chủ đích. Giá trị quá cao có thể làm quá tải database hoặc dependency, trong khi node quota hoặc cloud quota không đủ để cấp capacity tương ứng.

### 6.2. Dùng metric dẫn dắt phù hợp

CPU thường là metric phản ứng sau khi request đã tạo tải. Với worker, queue depth hoặc số message chờ có thể báo trước lượng công việc cần xử lý. Với API, request rate, concurrency hoặc latency có thể phản ánh áp lực sớm hơn CPU, nhưng phải tránh scale chỉ vì latency tăng do dependency bên ngoài đã chậm.

Nếu dùng queue depth, cần chọn metric theo số message trên mỗi worker hoặc tổng backlog kết hợp mục tiêu thời gian xử lý. Ví dụ một worker xử lý trung bình 10 message/giây, backlog 6.000 message tương đương khoảng 600 giây xử lý trên một worker. Để xử lý trong 120 giây, cần xấp xỉ 5 worker ở giả định throughput tuyến tính; thực tế phải kiểm tra concurrency, giới hạn downstream và thời gian startup.

## 7. Cluster Autoscaler và độ trễ cấp node

HPA tăng replica không đồng nghĩa cluster có node để chạy Pod. Khi Pod mới không schedule được do thiếu tài nguyên hoặc ràng buộc node, Cluster Autoscaler (CA) có thể phát hiện Pod unschedulable và yêu cầu tăng node group nếu có cấu hình phù hợp.

Chuỗi mở rộng có thể gồm:

1. HPA tăng số replica mong muốn.
2. ReplicaSet tạo Pod mới.
3. Scheduler thử đặt Pod nhưng không tìm thấy node phù hợp.
4. Pod chuyển `Pending` với event `FailedScheduling`.
5. CA đánh giá node group có thể đáp ứng requests và ràng buộc của Pod.
6. Cloud provider cấp máy ảo, node khởi động và đăng ký vào cluster.
7. Scheduler đặt Pod lên node mới.
8. Runtime kéo image, mount volume và khởi động container.
9. Pod đạt Ready và bắt đầu nhận traffic.

CA không scale node chỉ vì CPU cluster cao; nó chủ yếu phản ứng với Pod không thể schedule và khả năng mở rộng node group. Nếu Pod Pending do sai affinity, PVC topology, quota, taint không được tolerate hoặc request vượt cấu hình node group, CA có thể không giải quyết được.

### 7.1. Phân biệt HPA và Cluster Autoscaler

| Thành phần | Đối tượng điều chỉnh | Tín hiệu chính | Giới hạn |
| --- | --- | --- | --- |
| HPA | Số Pod của workload | Resource/custom/external metrics | Không cấp node và không bảo đảm Pod schedule được |
| Cluster Autoscaler | Số node trong node group | Pod unschedulable và khả năng mở rộng node group | Không quyết định số Pod ứng dụng cần có |
| VPA | CPU/memory requests và có thể limits theo cấu hình | Resource usage và recommendation | Có thể gây restart/recreate Pod khi áp dụng update; tương tác với HPA cần thiết kế |

### 7.2. Scale down node có độ trễ riêng

Khi HPA giảm replica, node có thể còn Pod khác nên chưa thể thu nhỏ. CA cần đánh giá node có thể drain an toàn, Pod có thể chuyển đi, PDB có cho phép eviction và local storage/affinity có cản trở không.

CA thường có thời gian chờ trước khi xóa node để tránh scale down ngay sau một đợt giảm tải ngắn. Thời gian này được cấu hình riêng và có thể khác theo phiên bản/triển khai. Vì vậy, scale-down latency của hạ tầng có thể dài hơn stabilization window của HPA.

## 8. Tương tác giữa HPA, VPA và requests

HPA dựa trên CPU utilization so với CPU requests. VPA có thể thay đổi requests theo usage. Nếu cả hai tự động thay đổi CPU request và HPA cùng dùng CPU utilization, mẫu số của metric thay đổi theo VPA và có thể khiến HPA phản ứng khác đi dù CPU usage không đổi.

Một số cách phối hợp:

- Dùng VPA ở chế độ recommendation để quan sát request phù hợp, còn HPA quản lý replica.
- Dùng HPA theo custom/external metric khi VPA cần tự điều chỉnh CPU requests.
- Nếu kết hợp cả hai, xác định rõ tài nguyên nào do thành phần nào quản lý và kiểm thử tương tác trước khi triển khai.

Không để nhiều controller cùng ghi đè cùng một trường resource hoặc scale subresource mà không có quy ước rõ ràng.

## 9. Workload stateful và scale có kiểm soát

HPA có thể thay đổi replica count của một StatefulSet, nhưng việc tăng/giảm Pod không tự động bảo đảm ứng dụng stateful gia nhập hoặc rời cluster an toàn. Database có thể cần bootstrap, replication catch-up, quorum, leader election hoặc shard rebalance.

Trước khi autoscale StatefulSet, cần xác định:

- Ứng dụng có hỗ trợ thay đổi số thành viên tự động không?
- Pod mới có thể join cluster mà không làm gián đoạn leader/quorum không?
- Pod bị scale down có quy trình drain shard/partition và rời cụm không?
- PVC có được giữ lại, tái sử dụng hoặc xóa theo chính sách đúng không?
- Readiness phản ánh replication catch-up và vai trò thực tế chưa?

Nếu database/operator có cơ chế scale riêng, nên dùng quy trình mà operator hỗ trợ thay vì chỉ tăng `replicas` theo CPU. Với một số workload stateful, scale theo số job hoặc shard có thể phù hợp hơn HPA CPU thuần túy.

## 10. Chẩn đoán scaling chậm hoặc dao động

### 10.1. HPA không tăng replica dù tải cao

```bash
kubectl get hpa -n <namespace>
kubectl describe hpa <hpa-name> -n <namespace>
kubectl top pods -n <namespace>
kubectl get --raw /apis/metrics.k8s.io/v1beta1/namespaces/<namespace>/pods
```

Kiểm tra:

- HPA có đọc được metrics không?
- CPU request đã khai báo cho mọi container liên quan chưa?
- Current metric có vượt target đủ để vượt tolerance không?
- HPA có chạm `maxReplicas` không?
- Metric adapter có lỗi hoặc dữ liệu quá cũ không?
- HPA có event/condition báo thiếu metrics hoặc không thể cập nhật scale không?

### 10.2. HPA tăng replica nhưng Pod Pending

```bash
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pending-pod> -n <namespace>
kubectl get nodes
kubectl describe nodes
```

Tìm event `FailedScheduling`, `Insufficient cpu`, `Insufficient memory`, taint, affinity, topology spread, PVC binding và quota. Nếu dự kiến CA xử lý, kiểm tra log/metrics của CA, node group min/max, cloud quota và loại instance có thể thỏa mãn Pod requests.

### 10.3. Pod chạy nhưng lâu đạt Ready

```bash
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> -c <container-name>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

Kiểm tra image pull, init container, volume mount, startup probe, readiness probe, cache warm-up, DNS và kết nối dependency. Đo thời gian từ container start tới Ready thay vì chỉ tăng probe timeout một cách tùy tiện.

### 10.4. Replica tăng giảm liên tục

```bash
kubectl describe hpa <hpa-name> -n <namespace>
kubectl get hpa <hpa-name> -n <namespace> -o yaml
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

Kiểm tra metric dao động, tolerance, `stabilizationWindowSeconds`, scale policies, request/limit, VPA và tải burst. Xem cả queue depth, latency và error rate để bảo đảm scale không khuếch đại lỗi ở dependency.

### 10.5. Scale down node quá chậm

Kiểm tra Pod còn lại trên node, PDB, local storage, node affinity, topology spread và thời gian chờ scale-down của CA. Một node có thể không được xóa dù CPU thấp nếu còn Pod không thể di chuyển hoặc việc drain vi phạm disruption budget.

## 11. Ví dụ đo và xử lý một đợt tăng tải

Giả sử API có ba Pod ban đầu, mỗi Pod có CPU request 500m. Tải tăng khiến CPU utilization trung bình lên 90%, trong khi HPA target là 60%. HPA tính đề xuất khoảng năm Pod (làm tròn lên từ 4,5), nhưng scale policy và giới hạn replica có thể làm số đích thực tế khác đi.

Một timeline minh họa:

| Mốc | Sự kiện | Ý nghĩa |
| --- | --- | --- |
| 00:00 | Request rate tăng gấp đôi | Tải thực tế bắt đầu tăng |
| 00:10 | Metrics phản ánh CPU cao | Có độ trễ scrape/ingest |
| 00:15 | HPA reconcile và tăng desired replicas | Quyết định scale đã được ghi |
| 00:20 | Pod mới được tạo nhưng Pending | Node hiện tại không đủ CPU |
| 01:10 | Node mới đăng ký vào cluster | CA và cloud provisioning hoàn tất |
| 01:25 | Pod được schedule và image kéo xong | Container bắt đầu chạy |
| 01:55 | Startup hoàn tất, readiness thành công | Capacity mới bắt đầu nhận traffic |

Các mốc chỉ minh họa cách phân tích, không phải thời gian mặc định. Nếu SLO không cho phép chờ gần hai phút, cần tăng baseline replicas, duy trì node headroom, giảm image/startup time hoặc dùng tín hiệu dự báo sớm hơn.

Khi tải giảm, HPA có thể giữ replica trong stabilization window rồi giảm dần theo scale policy. CA chỉ xóa node sau khi có thể di chuyển Pod an toàn và hết thời gian chờ tương ứng.

## 12. Quy trình thiết kế scaling behavior

1. **Đo baseline:** thu thập request rate, concurrency, CPU, memory, queue depth, startup time và thời gian đạt Ready.
2. **Xác định SLO:** chọn latency/error objective và thời gian tối đa có thể chờ capacity mới.
3. **Chọn metric:** dùng CPU khi CPU phản ánh tải; dùng custom/external metric khi queue hoặc concurrency phù hợp hơn.
4. **Đặt requests:** khai báo CPU requests đầy đủ và hợp lý để HPA tính utilization và scheduler đặt Pod.
5. **Đặt baseline:** chọn `minReplicas` và node headroom đủ cho tải thường ngày và burst ngắn.
6. **Thiết kế startup/readiness:** tránh nhận traffic trước khi sẵn sàng, nhưng không giữ Pod NotReady lâu hơn cần thiết.
7. **Cấu hình behavior:** đặt stabilization window và scale policies cho hai hướng tăng/giảm.
8. **Kiểm tra node autoscaling:** bảo đảm node group có loại máy phù hợp, quota và capacity dự phòng.
9. **Kiểm tra dependency:** giới hạn database connections, queue consumers và downstream rate để scale không làm quá tải hệ thống phụ thuộc.
10. **Diễn tập tải:** tạo burst có kiểm soát, đo từng mốc scaling latency và tinh chỉnh theo dữ liệu.

## 13. Những lỗi cấu hình thường gặp

- **CPU request thiếu:** HPA không thể tính CPU utilization đầy đủ cho Pod.
- **CPU request quá thấp:** utilization luôn cao, dẫn tới scale quá mức.
- **CPU request quá cao:** utilization thấp giả tạo, scale out chậm.
- **Readiness quá sớm:** Pod nhận traffic khi chưa warm-up hoặc chưa kết nối dependency thiết yếu.
- **Readiness quá muộn:** capacity mới tồn tại nhưng không được dùng, tải dồn lên Pod cũ.
- **Liveness kiểm tra dependency ngoài:** dependency lỗi khiến Pod restart hàng loạt.
- **Scale up policy quá chậm:** HPA không bổ sung kịp Pod trong burst.
- **Scale up policy quá nhanh:** startup storm, image pull storm hoặc database connection storm.
- **Scale down stabilization quá ngắn:** replica dao động và cache warm-up bị lặp.
- **Scale down stabilization quá dài:** giữ capacity nhàn rỗi và tăng chi phí.
- **HPA maxReplicas quá cao:** workload có thể gây quá tải database hoặc downstream.
- **Chỉ nhìn desired replicas:** bỏ qua Pod Pending, startup và thời điểm endpoint thực sự nhận traffic.
- **Kỳ vọng CA cấp node tức thời:** cloud provisioning và node bootstrap có độ trễ riêng.
- **HPA và VPA cùng thay đổi CPU requests thiếu phối hợp:** utilization target thay đổi ngoài dự kiến.
- **Autoscale StatefulSet như stateless workload:** có thể làm mất quorum hoặc rời cụm không an toàn.

## 14. Bài thực hành

### Bài 1: Đo HPA control loop

Triển khai một Deployment lab có CPU requests và HPA target 60%. Tạo tải tăng dần, ghi thời điểm metrics thay đổi, HPA cập nhật desired replicas, Pod được tạo, Pod được schedule và Pod Ready.

Trả lời: Giai đoạn nào chiếm phần lớn scaling latency? HPA có tăng replica ngay khi request rate tăng không?

### Bài 2: Quan sát startup CPU và readiness

Tạo ứng dụng lab có CPU spike khi startup và warm-up kéo dài. So sánh hành vi HPA khi readiness phản ánh đúng trạng thái với trường hợp readiness thành công quá sớm.

Trả lời: Startup probe và readiness probe ảnh hưởng tới quyết định nào? Vì sao cần CPU initialization handling?

### Bài 3: So sánh stabilization window

Tạo tải burst ngắn rồi giảm. So sánh HPA có `scaleDown.stabilizationWindowSeconds` bằng 0 với cấu hình 300 giây. Quan sát replica count, cache warm-up và chi phí Pod.

Trả lời: Cấu hình nào tránh scale down ngay sau spike? Tác động tới chi phí và khả năng đáp ứng burst kế tiếp là gì?

### Bài 4: HPA và Cluster Autoscaler

Tăng replica vượt capacity node hiện có trong cluster lab. Quan sát Pod Pending, event FailedScheduling, hành vi CA, node mới và thời điểm Pod Ready.

Trả lời: HPA điều chỉnh tài nguyên nào? CA điều chỉnh tài nguyên nào? Vì sao desired replicas tăng nhưng capacity phục vụ chưa tăng ngay?

### Bài 5: Chọn metric cho worker

Triển khai worker xử lý queue thử nghiệm. So sánh HPA theo CPU với HPA theo queue depth/custom metric. Đo thời gian backlog được xử lý và mức tải lên database/downstream.

Trả lời: Metric nào báo hiệu nhu cầu sớm hơn? Điều kiện nào khiến scale thêm worker không cải thiện throughput?

## 15. Checklist vận hành autoscaling

- [ ] Đã đo thời gian từ tải tăng tới Pod Ready, không chỉ thời điểm desired replicas thay đổi?
- [ ] Metrics API/adapter có dữ liệu mới và ổn định?
- [ ] CPU requests được khai báo đầy đủ nếu dùng CPU utilization?
- [ ] Request values phản ánh đúng nhu cầu và scheduling capacity?
- [ ] Startup probe và readiness probe phản ánh đúng warm-up và khả năng phục vụ?
- [ ] HPA behavior có stabilization window phù hợp cho scale up/down?
- [ ] Scale policies có giới hạn tốc độ thay đổi hợp lý?
- [ ] `minReplicas` đủ để chịu tải trong thời gian chờ Pod mới?
- [ ] `maxReplicas` không vượt khả năng của dependency và quota?
- [ ] Cluster Autoscaler có node group phù hợp, quota và capacity để mở rộng?
- [ ] Có theo dõi Pod Pending, image pull, volume attach và startup duration?
- [ ] HPA, VPA và requests có phối hợp, tránh thay đổi metric target ngoài dự kiến?
- [ ] Workload stateful có quy trình join/leave, quorum và volume an toàn khi scale?
- [ ] Có kiểm tra queue backlog, latency, error rate và business throughput sau scale?
- [ ] Đã diễn tập scale burst, scale down và node provisioning trong môi trường lab?

Người học nắm vững chủ đề khi có thể phân tích scaling latency theo từng giai đoạn, cấu hình startup/readiness phù hợp, chọn metrics và requests đúng, điều chỉnh stabilization window cùng scaling policies, và giải thích tương tác giữa HPA với Cluster Autoscaler. Mục tiêu là bổ sung capacity đủ sớm để bảo vệ SLO mà vẫn tránh replica dao động, startup storm và scale vượt khả năng của dependency.
