# Thiết lập giới hạn tối thiểu, tối đa và tốc độ thay đổi

Autoscaling giúp workload thích ứng với tải thay đổi, nhưng tăng hoặc giảm replica quá nhanh đều có thể gây vấn đề. Nếu giới hạn tối thiểu quá thấp, dịch vụ có thể thiếu năng lực trong lúc tải tăng. Nếu giới hạn tối đa quá cao, ứng dụng có thể tạo quá nhiều kết nối đến database hoặc vượt quota của cluster. Nếu scale up chậm, hàng đợi và độ trễ tăng trước khi Pod mới sẵn sàng; nếu scale down quá nhanh, hệ thống có thể mất các bản sao vừa khởi động hoặc đang xử lý request.

Kubernetes Horizontal Pod Autoscaler (HPA) cho phép đặt số replica tối thiểu, tối đa và chính sách điều chỉnh tốc độ scale. HPA đọc metric, tính số replica mong muốn rồi cập nhật scale subresource của workload. Các tham số trong phần behavior giúp kiểm soát mức thay đổi theo thời gian và tránh dao động giữa scale up với scale down.

Trong module **DevOps Orchestration Fundamentals**, người học tìm hiểu cách điều phối workload, tự phục hồi và autoscaling trên cluster. Bài học này tập trung vào cách thiết lập giới hạn tối thiểu, tối đa và tốc độ thay đổi, đồng thời đánh giá ảnh hưởng của metric, thời gian khởi động Pod, capacity node và giới hạn của dependency.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của minReplicas và maxReplicas trong HPA.
- Ước lượng số replica dựa trên metric và mục tiêu tải.
- Cấu hình scaleUp và scaleDown bằng stabilization window và scaling policies.
- Phân biệt chính sách giới hạn theo số Pod với giới hạn theo phần trăm.
- Chọn tốc độ tăng/giảm phù hợp với thời gian khởi động và khả năng của dependency.
- Kiểm tra trạng thái HPA, metric, Pod Pending và capacity khi autoscaling không đạt mục tiêu.

## 1. HPA điều chỉnh số replica như thế nào?

HPA là controller trong Kubernetes control plane. Nó định kỳ đọc metric của workload, so sánh giá trị hiện tại với mục tiêu rồi tính số replica mong muốn. Nếu số replica hiện tại khác số replica mong muốn, HPA cập nhật scale subresource của Deployment, StatefulSet hoặc đối tượng hỗ trợ cơ chế scale.

Một vòng điều khiển tổng quát:

1. HPA đọc metric từ Metrics API hoặc custom/external metrics API.
2. HPA so sánh metric hiện tại với target đã khai báo.
3. HPA tính số replica mong muốn.
4. Giới hạn min/max và scaling behavior quyết định mức thay đổi được phép.
5. HPA cập nhật số replica của workload.
6. Workload controller tạo hoặc xóa Pod; scheduler và node thực hiện phần còn lại.
7. Ở chu kỳ sau, HPA đọc metric mới và tiếp tục điều chỉnh.

~~~mermaid
flowchart TD
    A[Metric hien tai] --> B[HPA so sanh voi target]
    B --> C[Tinh desired replicas]
    C --> D[Ap dung minReplicas va maxReplicas]
    D --> E[Ap dung stabilization va scaling policies]
    E --> F[Cap nhat scale subresource]
    F --> G[Deployment/StatefulSet tao hoac xoa Pod]
    G --> H[Scheduler va node chay Pod]
    H --> I[Metric thay doi]
    I --> A
~~~

HPA không trực tiếp tạo node và không bảo đảm Pod mới lập tức phục vụ. Nó chỉ điều chỉnh số replica. Workload controller, scheduler, kubelet, image registry, network và storage cần hoàn thành các bước tiếp theo.

## 2. Đặt giới hạn tối thiểu: minReplicas

minReplicas là số replica thấp nhất HPA được phép duy trì. Giá trị này tạo mức năng lực nền ngay cả khi metric thấp.

Ví dụ, một API có thể cần ít nhất ba replica để:

- Phân bố qua nhiều node hoặc zone.
- Duy trì khả năng phục vụ khi một Pod restart.
- Giữ đủ worker để xử lý tải nền và các tác vụ định kỳ.
- Tránh thời gian khởi động lại từ một replica duy nhất khi lưu lượng tăng đột ngột.

Nếu đặt minReplicas bằng 1, workload có thể co về một Pod khi metric thấp. Điều này tiết kiệm tài nguyên nhưng làm giảm khả năng chịu lỗi Pod hoặc node và có thể kéo dài thời gian phục hồi khi tải tăng.

Không nên chọn minReplicas chỉ dựa trên tải trung bình. Hãy xem xét tải nền, thời gian khởi động, yêu cầu availability, phân bố topology và số replica tối thiểu để xử lý một lỗi đơn lẻ.

### Scale to zero

Không nên mặc định đặt minReplicas bằng 0 cho mọi HPA. Khả năng scale về zero phụ thuộc phiên bản Kubernetes, feature gate và loại metric; trong cấu hình Kubernetes phổ biến, HPA scale-to-zero cần hỗ trợ phù hợp và metric Object hoặc External. Với CPU/Memory resource metrics, không nên giả định workload có thể tự khởi động từ zero bằng HPA thông thường.

Nếu workload cần scale-to-zero, phải xác minh khả năng của cluster và có nguồn metric hoạt động khi không còn Pod, ví dụ hàng đợi hoặc sự kiện bên ngoài. Cần tính cả thời gian tạo Pod, tải image và warm-up trước khi dịch vụ có thể xử lý request.

## 3. Đặt giới hạn tối đa: maxReplicas

maxReplicas là số replica tối đa HPA được phép yêu cầu. Đây là giới hạn bảo vệ workload và các hệ thống phụ thuộc khỏi việc mở rộng không kiểm soát.

Trong HPA, maxReplicas là trường bắt buộc và phải lớn hơn hoặc bằng minReplicas. Nếu cấu hình hai giới hạn không hợp lệ, API server sẽ từ chối manifest.

Giá trị tối đa cần dựa trên nhiều yếu tố:

- **Capacity cluster:** CPU, memory, ephemeral storage, Pod slots, IP và node quota.
- **Khả năng của dependency:** số kết nối database, throughput broker, quota API bên ngoài và năng lực cache.
- **Chi phí:** số node có thể cần cấp thêm, chi phí compute và storage.
- **Giới hạn ứng dụng:** số worker, connection pool, license hoặc giới hạn đồng thời.
- **Topology:** số zone/node phù hợp và khả năng phân bố replica.
- **Mục tiêu dịch vụ:** mức tải cần đáp ứng trong thời gian cao điểm và yêu cầu availability.

Nếu maxReplicas quá thấp, HPA có thể không tăng đủ replica để đáp ứng tải. Nếu quá cao, HPA có thể yêu cầu nhiều Pod hơn cluster có thể chạy. Khi đó Pod ở trạng thái Pending và năng lực phục vụ không tăng dù HPA đã đạt giới hạn mong muốn.

HPA có thể báo condition ScalingLimited=True khi desired replica bị giới hạn bởi min/max hoặc scaling policy. Hãy kiểm tra condition và reason thay vì chỉ nhìn số replica hiện tại.

### Ví dụ xác định maxReplicas theo năng lực dependency

Giả sử mỗi Pod tạo tối đa 20 kết nối database, database dành ngân sách 400 kết nối cho dịch vụ này và cần giữ 20% dự phòng. Số Pod tối đa theo giới hạn kết nối được ước lượng:

\[
N_{\text{max}} =
\left\lfloor
\frac{400 \times (1-0.20)}{20}
\right\rfloor = 16
\]

Theo giả định này, maxReplicas không nên vượt 16 nếu mỗi Pod thực sự có thể dùng đủ 20 kết nối. Con số cuối cùng cần kiểm tra thêm connection pooling, số kết nối thực tế, các consumer khác và tải tăng đột biến.

## 4. HPA tính replica mong muốn từ metric

Với một metric có target, công thức ước lượng phổ biến là:

\[
\text{desiredReplicas} =
\left\lceil
\text{currentReplicas}
\times
\frac{\text{currentMetricValue}}{\text{desiredMetricValue}}
\right\rceil
\]

Ví dụ, hiện có bốn Pod, CPU utilization trung bình là 90% và target là 60%:

\[
\left\lceil 4 \times \frac{90}{60} \right\rceil = 6
\]

HPA có thể đề xuất sáu replica trước khi áp dụng giới hạn và behavior. Đây là mô hình giải thích; HPA còn xét tolerance, metric thiếu, Pod chưa Ready và các trường hợp đặc biệt để tránh phản ứng quá nhạy.

### CPU utilization cần requests

Với metric CPU dạng Utilization, tỷ lệ sử dụng được tính so với CPU requests. Nếu container thiếu CPU request, HPA không thể tính utilization chính xác cho metric đó. Requests quá cao có thể làm utilization thấp hơn tương đối so với target; requests quá thấp có thể khiến HPA scale mạnh.

Do đó, sizing requests là một phần của thiết kế autoscaling. Hãy dùng số liệu tải thực tế, kiểm thử và quan sát CPU throttling để đặt requests hợp lý.

### Resource metrics, custom metrics và external metrics

- **Resource metrics:** CPU hoặc memory của Pod/container, thường được cung cấp qua Metrics Server.
- **Custom metrics:** metric gắn với Kubernetes object hoặc Pod, ví dụ số request đang xử lý trên mỗi Pod.
- **External metrics:** metric từ hệ thống ngoài cluster, ví dụ số message trong queue hoặc số request đang chờ ở dịch vụ gateway.

Với nhiều metric, HPA tính recommendation từ từng metric và thường chọn số replica lớn nhất để đáp ứng metric có yêu cầu cao nhất. Nếu một metric không lấy được, HPA có thể vẫn scale up theo metric hợp lệ khác, nhưng thường tránh scale down khi không đủ dữ liệu để kết luận an toàn.

CPU utilization phù hợp với workload CPU-bound; queue length hoặc request concurrency có thể phù hợp hơn với worker hoặc dịch vụ xử lý bất đồng bộ. Chọn metric phải phản ánh nút thắt thực tế, không chỉ vì metric dễ lấy.

## 5. Điều khiển tốc độ scale bằng behavior

HPA autoscaling/v2 cho phép khai báo behavior với hai nhánh:

- scaleUp: giới hạn và làm mượt tốc độ tăng replica.
- scaleDown: giới hạn và làm mượt tốc độ giảm replica.

Mỗi nhánh có thể cấu hình:

- stabilizationWindowSeconds: khoảng thời gian dùng các recommendation gần đây để tránh phản ứng theo một đỉnh hoặc một lần giảm metric ngắn.
- policies: giới hạn số replica được thay đổi trong một khoảng thời gian.
- selectPolicy: cách chọn policy khi có nhiều policy cùng áp dụng.

Các tham số này kiểm soát tốc độ thay đổi số Pod. Chúng không thay thế min/max và cũng không thay thế capacity planning.

## 6. Stabilization window: tránh dao động

Metric có thể tăng giảm liên tục. Nếu HPA phản ứng ngay với mọi thay đổi, số replica có thể dao động: scale up khi tải tăng ngắn, rồi scale down ngay khi tải giảm, sau đó lại scale up.

stabilizationWindowSeconds giúp HPA cân nhắc các recommendation trong một cửa sổ thời gian:

- Khi **scale down**, HPA sử dụng recommendation cao nhất trong cửa sổ để tránh giảm replica quá sớm sau một đợt tải cao.
- Khi **scale up**, nếu cấu hình cửa sổ lớn hơn zero, HPA sử dụng recommendation thấp nhất trong cửa sổ để tránh tăng quá nhanh do một đỉnh metric ngắn.

Giá trị mặc định phổ biến của scaleDown stabilization window là 300 giây; scaleUp mặc định là 0 giây. Có thể thay đổi theo đặc tính tải và thời gian khởi động ứng dụng.

Ví dụ, nếu tải giảm trong 30 giây rồi tăng trở lại, cửa sổ scaleDown 300 giây giúp giữ replica ở mức cao nhất được đề xuất trong cửa sổ thay vì thu hẹp ngay. Nếu tải tăng đột ngột, scaleUp window bằng 0 cho phép HPA phản ứng theo recommendation mới mà không chờ cửa sổ ổn định.

Stabilization window quá dài giữ nhiều Pod nhàn rỗi và tăng chi phí. Quá ngắn có thể khiến workload co giãn liên tục. Hãy lựa chọn dựa trên chu kỳ tải, thời gian warm-up và độ trễ của metric.

## 7. Scaling policies: giới hạn theo số Pod hoặc phần trăm

Một policy có ba thành phần chính:

- type: Pods hoặc Percent.
- value: số Pod tối đa hoặc tỷ lệ phần trăm tối đa được thay đổi.
- periodSeconds: khoảng thời gian dùng để đánh giá mức thay đổi.

### Policy theo số Pod

Policy Pods đặt giới hạn tuyệt đối. Ví dụ value bằng 4 với periodSeconds bằng 60 cho phép thay đổi tối đa bốn replica trong khoảng 60 giây theo hướng scale đang xét.

Kiểu này hữu ích khi muốn giới hạn tốc độ thay đổi tuyệt đối, bất kể workload đang có bao nhiêu replica.

### Policy theo phần trăm

Policy Percent giới hạn mức thay đổi theo tỷ lệ của số replica hiện tại trong khoảng đánh giá. Ví dụ value bằng 50 cho phép thay đổi tối đa 50% số replica trong 60 giây.

Kiểu này thích ứng tốt hơn khi workload có quy mô khác nhau: bốn Pod có thể tăng thêm ít Pod, còn 40 Pod có thể tăng nhiều hơn theo tỷ lệ.

### Chọn policy khi có nhiều quy tắc

selectPolicy quyết định cách kết hợp các policy:

- Max: chọn policy cho phép thay đổi nhiều replica nhất, tức hướng linh hoạt hơn.
- Min: chọn policy cho phép thay đổi ít replica nhất, tức hướng thận trọng hơn.
- Disabled: tắt scale theo hướng đó.

Nếu không khai báo, Max thường là lựa chọn mặc định. Có thể dùng Max cho scaleUp để phản ứng nhanh và Min cho scaleDown để giảm replica từ từ.

periodSeconds là khoảng thời gian giới hạn được tính, không phải chu kỳ HPA chạy. HPA có vòng reconcile riêng; vì vậy không nên hiểu policy 60 giây là HPA chỉ kiểm tra metric mỗi 60 giây.

HPA có behavior mặc định nếu người vận hành không khai báo. Cấu hình mặc định phổ biến cho scaleUp cho phép tăng theo policy 100% hoặc bốn Pod trong 15 giây và chọn mức thay đổi lớn hơn. ScaleDown mặc định cho phép giảm tối đa 100% trong 15 giây, nhưng được bảo vệ bởi stabilization window mặc định 300 giây. Khi đặt behavior riêng, hãy xem đây là chính sách thay thế các mặc định tương ứng và kiểm thử tác động trên tải thật.

## 8. Ví dụ HPA có giới hạn và tốc độ thay đổi

Manifest sau giữ tối thiểu ba replica, tối đa 30 replica, nhắm CPU utilization trung bình 65%. Khi scale up, HPA có thể tăng tối đa theo policy cho phép nhiều hơn giữa 50% hoặc bốn Pod trong 60 giây. Khi scale down, policy thận trọng hơn sẽ giới hạn mức giảm theo giá trị nhỏ hơn giữa hai Pod hoặc 25% trong 60 giây.

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog
  minReplicas: 3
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
          value: 50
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
~~~

Deployment được scale cần khai báo CPU requests cho container để HPA tính CPU utilization. Ví dụ phần resource trong Pod template:

~~~yaml
resources:
  requests:
    cpu: 250m
    memory: 256Mi
  limits:
    cpu: "1"
    memory: 512Mi
~~~

Với cấu hình trên:

- HPA không giảm workload dưới ba replica.
- HPA không yêu cầu quá 30 replica.
- Scale up có thể chọn mức thay đổi lớn hơn giữa hai policy, nhưng vẫn bị giới hạn bởi maxReplicas.
- Scale down chọn mức thay đổi nhỏ hơn giữa hai policy và sử dụng cửa sổ ổn định 300 giây.
- Nếu metric tiếp tục tăng nhanh, HPA có thể tăng theo từng bước; Pod mới vẫn cần thời gian schedule và khởi động.

## 9. Chọn giới hạn và tốc độ theo đặc tính workload

Không có một cấu hình min/max/behavior phù hợp cho mọi ứng dụng. Hãy xem xét các yếu tố:

| Đặc tính workload | Cách đặt min/max và behavior cần cân nhắc |
|---|---|
| API stateless, khởi động nhanh | Min đủ replica nền; scaleUp có thể nhanh; scaleDown có stabilization để tránh dao động |
| API cần warm-up cache lâu | Min cao hơn để giữ bản sao ấm; scaleUp cần dự phòng thời gian warm-up; scaleDown thận trọng |
| Worker xử lý queue | Dùng queue depth hoặc số message chờ; max dựa trên throughput broker và dependency; scaleDown tránh cắt worker đang xử lý |
| Consumer có partition cố định | Max nên xét số partition hữu ích; nhiều consumer hơn partition có thể không tăng throughput |
| Database hoặc workload stateful | Không dùng HPA tùy tiện; cần cơ chế scale và replication riêng của database |
| Tác vụ batch | Min có thể thấp; max dựa trên quota và khả năng downstream; cần kiểm soát retry và side effect |

### Tính minReplicas từ tải nền

Giả sử mỗi Pod xử lý ổn định 100 request/giây và tải nền thường xuyên là 180 request/giây. Nếu muốn duy trì utilization không quá 70%, số Pod nền ước lượng:

\[
N_{\min} =
\left\lceil
\frac{180}{100 \times 0.70}
\right\rceil = 3
\]

Ba replica có năng lực danh nghĩa 300 request/giây; mức tải 180 request/giây tương đương 60% năng lực theo giả định. Cần xác minh bằng load test và tính thêm headroom khi một Pod hoặc node gặp lỗi.

### Tính maxReplicas từ tải đỉnh và dependency

Nếu tải đỉnh dự báo là 1.800 request/giây, cùng giả định mỗi Pod xử lý 100 request/giây ở mức tải chấp nhận được, cần khoảng 18 Pod. Tuy nhiên, nếu database chỉ chịu được 12 Pod cùng hoạt động do giới hạn connection hoặc IOPS, maxReplicas cần giới hạn theo dependency hoặc phải cải thiện database trước khi tăng số Pod.

Giới hạn tối đa nên thỏa đồng thời nhu cầu ứng dụng và giới hạn hệ thống phía sau. Không đặt max cao chỉ vì cluster còn CPU.

## 10. Tương tác với Cluster Autoscaler và capacity node

HPA và Cluster Autoscaler giải quyết hai tầng khác nhau:

- HPA điều chỉnh số Pod của workload.
- Cluster Autoscaler hoặc cơ chế node autoscaling điều chỉnh số node khi có Pod không thể schedule do thiếu tài nguyên và các điều kiện khác.

Nếu HPA tăng replica từ 10 lên 20 nhưng node pool không còn chỗ, một số Pod có thể Pending. Cluster Autoscaler có thể thêm node nếu được cài đặt, node group có thể mở rộng và quota cloud còn đủ. Thời gian cấp máy, bootstrap node, tải image và mount volume làm chậm thời điểm Pod sẵn sàng.

Khi đặt maxReplicas, cần tính:

- Tổng CPU/memory requests ở maxReplicas.
- DaemonSet và phần tài nguyên dành riêng cho hệ thống trên node.
- Pod slots, IP, volume attach limits và topology constraints.
- Node pool min/max và quota của cloud provider.
- Thời gian scale node và thời gian warm-up ứng dụng.
- Capacity còn lại sau khi mất một node hoặc zone.

Nếu cần đáp ứng burst tức thì, có thể giữ node headroom hoặc minReplicas đủ cao. Chỉ dựa vào node autoscaling có thể không đáp ứng được tải tăng trong vài giây đầu.

## 11. Những tương tác cần kiểm tra

### HPA và VPA

Vertical Pod Autoscaler (VPA) điều chỉnh CPU/memory requests hoặc giới hạn của Pod theo chính sách. Nếu HPA scale theo CPU utilization dựa trên requests, VPA thay đổi requests sẽ làm thay đổi mẫu số của utilization và có thể ảnh hưởng quyết định scale.

Không nên để HPA và VPA cùng điều khiển CPU theo cách không được thiết kế. Có thể dùng HPA dựa trên custom metric hoặc phân tách tài nguyên mà mỗi cơ chế quản lý, nhưng phải kiểm thử tác động và cấu hình VPA update mode phù hợp.

### HPA và PodDisruptionBudget

PDB bảo vệ một số voluntary disruption thông qua Eviction API, ví dụ drain node. PDB không thay thế minReplicas, maxReplicas hoặc HPA behavior. Không nên coi PDB là giới hạn scaleDown của HPA; hãy cấu hình giới hạn replica và tốc độ scale trong HPA, còn PDB phục vụ mục tiêu bảo vệ khi bảo trì.

### HPA và rollout

Rolling update có thể tạo thêm Pod tạm thời theo maxSurge. Khi HPA đồng thời scale, tổng số Pod và resource usage có thể cao hơn số replica thông thường. Cần tính headroom cho cả maxReplicas và surge, đồng thời kiểm tra maxUnavailable, readiness và capacity.

### HPA và metric pipeline

Nếu Metrics Server hoặc custom metrics adapter lỗi, HPA có thể không tính được recommendation chính xác. Cần theo dõi metric freshness, API availability và condition của HPA. Một giá trị metric cũ hoặc thiếu không nên bị hiểu là tải thấp.

## 12. Quan sát và chẩn đoán autoscaling

Các lệnh cơ bản:

~~~bash
kubectl get hpa -n shop
kubectl describe hpa catalog -n shop
kubectl get hpa catalog -n shop -o yaml
kubectl get deployment catalog -n shop
kubectl get pods -n shop -l app=catalog -o wide
kubectl top pods -n shop
kubectl top nodes
kubectl get events -n shop --sort-by=.lastTimestamp
~~~

Khi HPA không scale như dự kiến, kiểm tra:

- currentMetrics có giá trị và được cập nhật không.
- desiredReplicas có thay đổi theo tải không.
- currentReplicas có tiến gần desiredReplicas không.
- AbleToScale, ScalingActive và ScalingLimited có condition hoặc reason bất thường không.
- CPU requests có được khai báo đầy đủ không.
- Pod mới có Pending do Insufficient CPU/Memory, quota, affinity, taint hoặc volume không.
- Cluster Autoscaler có thể mở node group và quota còn đủ không.
- Dependency có chạm giới hạn khiến tăng Pod không cải thiện throughput không.

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| HPA không có metric | Metrics Server/adapter lỗi hoặc thiếu requests | HPA conditions, metric API, Pod resources |
| Replica không tăng dù CPU cao | MaxReplicas đạt, metric target sai hoặc HPA không tính được | describe hpa, ScalingLimited, current/target metric |
| Desired tăng nhưng Pod Pending | Cluster thiếu capacity hoặc placement không phù hợp | Pod Events, node Allocatable, quota, topology |
| Scale up quá chậm | Policy hạn chế, stabilization hoặc metric cập nhật chậm | HPA behavior, sync period, metric pipeline |
| Scale up/down liên tục | Target, metric nhiễu hoặc cửa sổ ổn định quá ngắn | Stabilization windows, threshold và metric smoothing |
| Scale down làm lỗi request | Giảm replica quá nhanh hoặc ứng dụng cần drain lâu | ScaleDown policy, readiness, graceful shutdown |
| Nhiều Pod nhưng throughput không tăng | Dependency đã nghẽn hoặc workload không song song hóa | Database, broker, lock, connection pool và trace |

## 13. Kiểm thử giới hạn và tốc độ thay đổi

Trước khi áp dụng production, hãy kiểm thử các tình huống:

1. **Tải thấp kéo dài:** HPA có giảm về minReplicas và giữ ổn định không?
2. **Tải tăng đột ngột:** số replica tăng theo policy và có đủ nhanh để đáp ứng không?
3. **Tải dao động:** stabilization window có giảm hiện tượng scale up/down liên tục không?
4. **Đạt maxReplicas:** HPA có báo ScalingLimited và dịch vụ xử lý tải trong giới hạn không?
5. **Thiếu node capacity:** Pod Pending có được phát hiện, node autoscaler có mở rộng được không?
6. **Dependency chạm giới hạn:** tăng Pod có làm database/broker quá tải không?
7. **Giảm tải sau burst:** scaleDown có giữ đủ Pod trong thời gian warm-up/backlog drain không?
8. **Mất một node:** số replica còn lại và headroom có đủ để giữ SLO không?

Ghi nhận thời gian từ lúc metric vượt target đến khi Pod mới Ready và xử lý được request. Đây là số liệu quan trọng để chọn minReplicas và scaleUp policy. Tương tự, đo thời gian drain request và xử lý backlog để chọn scaleDown window.

Không nên kiểm thử bằng cách tăng tải trực tiếp trên production nếu chưa có giới hạn và kế hoạch an toàn. Dùng môi trường staging hoặc bài load test được kiểm soát để xác định ngưỡng trước.

## 14. Những lỗi cấu hình thường gặp

**MinReplicas quá thấp.** Dịch vụ có thể thiếu bản sao dự phòng hoặc không kịp tăng khi tải tăng nhanh. Hãy tính tải nền, thời gian khởi động và yêu cầu availability.

**MaxReplicas chỉ dựa trên CPU node.** Database, broker, IP, quota hoặc volume attach có thể trở thành giới hạn trước CPU. Tính max theo toàn bộ dependency.

**ScaleUp policy quá chậm.** HPA có recommendation lớn nhưng policy chỉ cho tăng ít Pod mỗi phút. Đo thời gian đáp ứng và điều chỉnh rate nếu SLO yêu cầu.

**ScaleDown không có stabilization.** Replica giảm ngay sau khi metric tụt tạm thời, dẫn đến dao động hoặc thiếu capacity khi tải quay lại. Dùng stabilization và policy phù hợp.

**Dùng Percent ở quy mô nhỏ mà không xét số Pod.** Một tỷ lệ nhỏ có thể làm thay đổi rất ít replica ở quy mô thấp; cân nhắc kết hợp Pods và Percent.

**Không khai báo CPU requests.** HPA không tính được CPU utilization đúng cách cho container thiếu requests.

**Cho rằng HPA tự tạo node.** HPA chỉ tăng Pod; node autoscaler là cơ chế riêng và có thể không mở rộng được do quota hoặc giới hạn node pool.

**Không tính maxSurge khi rollout.** Rollout và HPA có thể cùng làm số Pod tăng tạm thời, gây thiếu headroom.

## 15. Nguyên tắc vận hành

- **Đặt minReplicas theo tải nền và availability:** giữ đủ năng lực để xử lý tải bình thường và lỗi đơn lẻ.
- **Đặt maxReplicas theo giới hạn thực tế:** tính CPU, memory, quota, node capacity và dependency.
- **Scale up đủ nhanh:** chọn policy và metric để đáp ứng thời gian phản ứng của dịch vụ.
- **Scale down thận trọng:** dùng stabilization window và giới hạn giảm để tránh dao động, mất request hoặc cắt worker đang bận.
- **Hiểu rõ Pods và Percent:** dùng số tuyệt đối cho giới hạn cụ thể, phần trăm cho quy mô thay đổi theo kích thước workload.
- **Đo thời gian end-to-end:** từ metric đến Pod Ready và xử lý được request, không chỉ đến lúc replica count tăng.
- **Theo dõi condition và metric pipeline:** phân biệt HPA không có recommendation với Pod không thể schedule.
- **Phối hợp HPA với node autoscaling, rollout và dependency:** bảo đảm tầng bên dưới có thể đáp ứng số replica mà HPA yêu cầu.
- **Kiểm thử theo kịch bản tải:** xác nhận cả min, max, tốc độ tăng, tốc độ giảm và tình huống mất node.

Thiết lập minReplicas, maxReplicas và tốc độ thay đổi là cách xác định biên hoạt động của autoscaling. Min giữ năng lực nền, max bảo vệ cluster và dependency khỏi mở rộng quá mức, còn stabilization window cùng scaling policies quyết định workload thay đổi nhanh hay chậm. Khi các giới hạn được tính từ tải thực tế, thời gian khởi động, capacity và SLO, HPA có thể mở rộng có kiểm soát và giảm tài nguyên mà vẫn duy trì khả năng phục vụ.
