# Tránh dao động tăng giảm liên tục do chỉ số biến động

Horizontal Pod Autoscaler (HPA) điều chỉnh số replica dựa trên metric của workload. Khi tải tăng, HPA có thể tăng replica để chia tải; khi tải giảm, HPA có thể giảm replica để tiết kiệm tài nguyên. Tuy nhiên, metric thực tế luôn có nhiễu: CPU tăng trong một đợt ngắn, hàng đợi dao động, metric đến chậm hoặc Pod mới chưa phục vụ ổn định. Nếu phản ứng quá nhanh với mọi thay đổi, số replica có thể liên tục tăng rồi giảm, gây lãng phí tài nguyên, khởi động Pod không cần thiết và làm dịch vụ thiếu ổn định.

Để tránh hiện tượng này, cần hiểu HPA như một vòng điều khiển có độ trễ, sau đó kết hợp metric phù hợp, ngưỡng sai lệch, cửa sổ ổn định, giới hạn tốc độ scale và mức replica tối thiểu. HPA quyết định số replica mong muốn; scheduler và cluster autoscaler mới quyết định Pod có chỗ chạy hay không.

## 1. Vì sao autoscaling có thể dao động?

HPA liên tục so sánh metric hiện tại với mục tiêu. Nếu metric vượt mục tiêu, HPA đề xuất tăng replica; nếu thấp hơn mục tiêu, HPA có thể đề xuất giảm replica. Khi metric thay đổi quanh ngưỡng, các quyết định tăng và giảm có thể xen kẽ.

Ví dụ một API có CPU target 60%:

| Thời điểm | CPU utilization trung bình | Phản ứng nếu không làm mượt |
| --- | ---: | --- |
| 10:00 | 58% | Giữ nguyên |
| 10:01 | 72% | Tăng replica |
| 10:02 | 54% | Có thể giảm replica |
| 10:03 | 68% | Lại tăng replica |
| 10:04 | 49% | Lại đề xuất giảm replica |

Sự thay đổi này có thể đến từ một đợt request ngắn, batch job, cache miss, CPU throttling, metric scrape không đều hoặc một replica mới chưa nhận đủ traffic. Nếu HPA scale nhanh theo từng mẫu metric, hệ thống có thể tạo thêm Pod khi tải đã giảm hoặc xóa Pod ngay sau khi vừa khởi động.

### Những nguyên nhân thường gặp

- **Metric nhiễu:** CPU, request rate hoặc queue depth thay đổi nhanh theo từng đợt.
- **Metric đến trễ:** thời gian scrape, aggregation và đồng bộ API khiến HPA phản ứng với dữ liệu cũ.
- **Target quá sát tải bình thường:** workload thường xuyên dao động quanh ngưỡng scale.
- **Replica khởi động chậm:** Pod mới cần warm cache, load model hoặc kết nối dependency trước khi phục vụ.
- **Readiness thay đổi liên tục:** Pod bị loại khỏi Service rồi quay lại, khiến tải dồn lên các replica còn lại.
- **Scale down quá nhanh:** Pod bị xóa trước khi đợt tải tiếp theo tới hoặc trước khi metric ổn định.
- **Request cấu hình không phù hợp:** CPU utilization tính theo CPU request; request quá thấp hoặc quá cao làm tỷ lệ utilization khó diễn giải.
- **Nhiều cơ chế cùng điều chỉnh:** HPA, VPA, KEDA hoặc controller tự viết có thể tác động tới cùng workload mà không phối hợp.

## 2. HPA hoạt động theo vòng điều khiển

HPA là một controller chạy trong control plane. Theo chu kỳ đồng bộ, controller đọc metric, tính số replica đề xuất và cập nhật scale subresource của workload đích.

```mermaid
flowchart TD
    A[Workload và Pod metrics] --> B[Metrics API]
    B --> C[HPA controller]
    C --> D[So sánh metric với target]
    D --> E[Tính desired replicas]
    E --> F[Áp dụng stabilization và scaling policies]
    F --> G[Cập nhật scale subresource]
    G --> H[Deployment / StatefulSet controller]
    H --> I[Tạo hoặc xóa Pod]
    I --> J[Scheduler và kubelet]
    J --> K[Pod Ready và nhận traffic]
    K --> A
```

Luồng này có nhiều độ trễ: metric phải được thu thập, HPA phải tính toán, workload controller tạo Pod, scheduler chọn node, image được tải và ứng dụng khởi động. Vì vậy, HPA không phải bộ điều khiển phản ứng tức thời theo từng request.

### Công thức khái quát

Với một metric có giá trị hiện tại và giá trị mục tiêu, HPA ước tính số replica mới theo tỷ lệ:

\[
\text{desiredReplicas} = \left\lceil \text{currentReplicas} \times \frac{\text{currentMetric}}{\text{targetMetric}} \right\rceil
\]

Ví dụ có 4 replica, metric hiện tại bằng 90% target:

\[
\left\lceil 4 \times 0.9 \right\rceil = 4
\]

HPA còn áp dụng tolerance, xử lý metric thiếu hoặc Pod chưa sẵn sàng, giới hạn `minReplicas`/`maxReplicas`, stabilization và scaling policies. Công thức chỉ giải thích hướng tính; không nên dùng nó để dự đoán chính xác mọi quyết định của controller khi có metric lỗi hoặc dữ liệu chưa đầy đủ.

### Tolerance: bỏ qua dao động nhỏ quanh target

HPA dùng một vùng dung sai (tolerance) để tránh scale khi tỷ lệ giữa metric hiện tại và mục tiêu chỉ lệch nhẹ. Mặc định phổ biến là 10%, nhưng giá trị thực tế phụ thuộc phiên bản và cấu hình controller. Nếu metric nằm trong vùng dung sai quanh target, HPA giữ số replica hiện tại.

Tolerance giúp loại bỏ các thay đổi nhỏ do nhiễu đo lường. Nó không làm mượt một spike lớn kéo dài và không thay thế stabilization window. Khả năng cấu hình tolerance riêng theo HPA phụ thuộc phiên bản Kubernetes và feature gate/API đang bật; hãy kiểm tra schema cluster trước khi dùng trường cấu hình mới.

## 3. Chọn metric phản ánh đúng áp lực tải

HPA có thể dùng nhiều loại metric. Metric không phù hợp thường khiến HPA phản ứng sai dù controller hoạt động đúng.

| Loại metric | Nguồn và cách dùng | Ví dụ phù hợp |
| --- | --- | --- |
| Resource | CPU hoặc memory của Pod qua resource metrics API | API bị giới hạn bởi CPU hoặc bộ nhớ |
| ContainerResource | CPU/memory của một container cụ thể trong Pod | Pod có sidecar tiêu thụ tài nguyên khác biệt lớn |
| Pods | Metric tùy chỉnh được tính theo từng Pod | Request rate hoặc số tác vụ đang xử lý trên mỗi Pod |
| Object | Metric gắn với một object Kubernetes | Số request hoặc metric của một Ingress/Service |
| External | Metric ngoài Kubernetes | Queue depth, số message chờ hoặc metric từ hệ thống ngoài |

### CPU utilization và requests

CPU utilization trong HPA thường là tỷ lệ CPU sử dụng so với CPU request của container. Nếu CPU request không được khai báo cho các container liên quan, HPA không thể tính phần trăm utilization đáng tin cậy cho metric đó.

Ví dụ container có request 500m CPU và đang dùng trung bình 300m:

\[
\text{CPU utilization} = \frac{300m}{500m} \times 100\% = 60\%
\]

Nếu request bị đặt quá thấp, utilization có thể thường xuyên vượt target và làm HPA scale lên liên tục. Nếu request quá cao, utilization có thể thấp dù workload đang có latency cao. Hãy đặt request theo nhu cầu tài nguyên thực tế và quan sát cùng latency, throughput, throttling và error rate.

### Chọn metric theo nút thắt cổ chai

- CPU phù hợp khi xử lý request chủ yếu bị giới hạn bởi compute.
- Memory thường không phải tín hiệu scale down tốt vì bộ nhớ đã cấp phát có thể không giảm theo tải; tăng replica cũng không nhất thiết giải quyết leak.
- Queue depth phù hợp với worker xử lý hàng đợi, nhưng cần tính tốc độ đến, tốc độ xử lý và thời gian chờ mục tiêu.
- Request rate nên được chuẩn hóa theo số replica hoặc năng lực mỗi Pod để tránh chỉ nhìn tổng traffic.
- Latency và error rate là tín hiệu quan trọng để đánh giá SLO, nhưng cần thiết kế metric và scaling policy cẩn thận vì chúng có thể phản ánh hậu quả của quá tải hoặc dependency chậm.

Nếu HPA dùng nhiều metric, controller tính số replica đề xuất cho từng metric và thường chọn giá trị lớn nhất. Cách này cho phép một metric báo tải cao vẫn kích hoạt scale up. Nếu một metric bị lỗi trong khi metric khác đề xuất scale down, HPA có xu hướng không thực hiện scale down để tránh giảm năng lực khi chưa đủ dữ liệu.

## 4. Stabilization window: giữ quyết định ổn định theo thời gian

`behavior.scaleDown.stabilizationWindowSeconds` làm mượt quyết định giảm replica. Trong cửa sổ này, HPA xét các khuyến nghị scale gần đây và chọn khuyến nghị có số replica cao nhất, tức là giảm ít nhất trong các phương án đã quan sát. Nhờ đó, một lần metric giảm ngắn không lập tức khiến HPA xóa Pod.

`behavior.scaleUp.stabilizationWindowSeconds` có thể dùng để làm mượt scale up. Khi được cấu hình, HPA chọn khuyến nghị thấp nhất trong cửa sổ để tránh tăng mạnh chỉ vì một spike ngắn. Mặc định phổ biến là cửa sổ scale up bằng 0 giây và scale down bằng 300 giây.

Ví dụ:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders
  namespace: commerce
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders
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
    scaleDown:
      stabilizationWindowSeconds: 300
```

Với cấu hình này, HPA có thể tăng replica khi metric vượt target theo quy tắc scale up, nhưng khi metric giảm sẽ giữ lại khuyến nghị replica cao nhất trong 300 giây gần đây trước khi giảm. Điều đó tạo khoảng quan sát để xác nhận tải đã giảm ổn định.

### Chọn cửa sổ theo đặc tính workload

| Đặc tính workload | Hướng cấu hình |
| --- | --- |
| API có spike ngắn, khởi động Pod nhanh | Scale up phản ứng nhanh; scale down dùng cửa sổ dài hơn |
| Worker có thời gian warm-up dài | Giữ replica cao lâu hơn sau khi queue giảm; tránh scale down khi worker mới chưa ổn định |
| Batch workload có tải theo đợt | Chọn cửa sổ phù hợp chu kỳ batch; không scale xuống giữa các đợt xử lý |
| Dịch vụ nhạy cảm với cold start | Đặt `minReplicas` đủ cao và scale down thận trọng |
| Workload có chi phí tài nguyên cao | Cân bằng chi phí với SLO; dùng metric đã làm mượt và giới hạn tốc độ giảm |

Cửa sổ quá ngắn có thể vẫn dao động. Cửa sổ quá dài giữ nhiều Pod dư thừa và làm chậm giải phóng tài nguyên. Hãy đo chu kỳ tải, thời gian khởi động và thời gian phục vụ request trước khi chọn giá trị.

## 5. Scaling policies: giới hạn tốc độ tăng và giảm

Stabilization window quyết định khuyến nghị nào được giữ lại theo thời gian. Scaling policies giới hạn số replica được phép thay đổi trong một khoảng thời gian.

Một policy có:

- `type: Pods`: giới hạn thay đổi bằng số Pod.
- `type: Percent`: giới hạn thay đổi theo tỷ lệ phần trăm số replica hiện tại.
- `value`: số Pod hoặc phần trăm tối đa được thay đổi trong kỳ.
- `periodSeconds`: khoảng thời gian dùng để tính giới hạn thay đổi.

`selectPolicy` quyết định cách chọn giữa nhiều policy:

- `Max`: cho phép thay đổi lớn nhất trong các policy, phù hợp khi muốn phản ứng nhanh nhưng vẫn có giới hạn.
- `Min`: chọn thay đổi nhỏ nhất, phù hợp khi muốn scale từ từ.
- `Disabled`: tắt scale theo hướng đó.

### Ví dụ giới hạn tăng và giảm

```yaml
behavior:
  scaleUp:
    stabilizationWindowSeconds: 0
    selectPolicy: Max
    policies:
      - type: Pods
        value: 4
        periodSeconds: 60
      - type: Percent
        value: 100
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

Ở chiều scale up, `Max` chọn policy cho phép tăng nhiều hơn trong các giới hạn đã khai báo. Ở chiều scale down, `Min` chọn mức giảm nhỏ hơn, giúp giảm replica từ từ. Kết hợp cửa sổ 300 giây và policy giảm tối đa nhỏ giúp tránh xóa nhiều Pod ngay sau một lần metric giảm.

Policy là giới hạn tốc độ, không phải số replica đích. HPA vẫn tính desired replicas từ metric, rồi áp dụng stabilization và policy để quyết định thay đổi có thể thực hiện trong kỳ hiện tại.

### Khi nào dùng Max và Min?

| Mục tiêu | Lựa chọn thường phù hợp | Đánh đổi |
| --- | --- | --- |
| Scale up nhanh khi quá tải | `Max` với policy tăng đủ rộng | Có thể tạo nhiều Pod cùng lúc, cần capacity và image pull phù hợp |
| Scale up từ từ để tránh tạo burst | `Min` | Có thể phản ứng chậm với spike thật |
| Scale down thận trọng | `Min` với giới hạn giảm nhỏ | Giữ tài nguyên dư lâu hơn |
| Tắt scale down trong một thời gian | `Disabled` cho scaleDown | Replica không tự giảm; cần có kế hoạch bật lại |

Không chọn policy chỉ dựa trên chi phí. Nếu scale up quá chậm, dịch vụ có thể vi phạm latency SLO; nếu scale down quá nhanh, workload có thể mất capacity trước khi đợt tải tiếp theo đến.

## 6. Giữ baseline bằng minReplicas và maxReplicas

`minReplicas` đặt sàn số Pod HPA không được giảm thấp hơn. Với dịch vụ có cold start, traffic nền hoặc yêu cầu availability, baseline giúp luôn có một số bản sao sẵn sàng.

`maxReplicas` giới hạn quy mô tối đa để bảo vệ cluster và dependency. Không nên đặt max quá cao nếu database, connection pool, IP hoặc quota không thể chịu được số Pod tương ứng.

Ví dụ:

```yaml
spec:
  minReplicas: 3
  maxReplicas: 20
```

Nếu metric liên tục yêu cầu 30 replica nhưng `maxReplicas` là 20, HPA chỉ có thể scale tới 20 và condition `ScalingLimited` có thể cho biết giới hạn đã được chạm. Đây không nhất thiết là lỗi HPA; có thể là giới hạn được đặt có chủ đích. Cần đánh giá capacity, metric và dependency trước khi tăng trần.

Với dịch vụ quan trọng, `minReplicas` nên được chọn từ mức tải tối thiểu và mức dự phòng cần thiết khi bảo trì hoặc mất một node/zone. Không dùng PDB để thay thế baseline replica; PDB kiểm soát voluntary disruption, còn HPA điều chỉnh quy mô workload.

## 7. Readiness và metric thiếu trong quá trình scale

Pod mới không lập tức trở thành capacity phục vụ. Nó cần được schedule, tải image, khởi động, hoàn tất startup và vượt readiness probe. Nếu HPA chỉ nhìn CPU trong giai đoạn Pod đang khởi động, metric có thể gây quyết định scale không ổn định.

HPA xử lý Pod chưa sẵn sàng và metric thiếu theo hướng thận trọng. Trong một số tình huống tính CPU, Pod đang khởi tạo hoặc chưa Ready có thể được loại khỏi mẫu; với metric thiếu, controller giả định giá trị bảo thủ để tránh scale quá mức khi scale up và tránh scale down quá mức khi dữ liệu chưa đầy đủ. Chi tiết phụ thuộc loại metric và trạng thái Pod.

Các điểm cần cấu hình:

- Readiness probe phải phản ánh lúc Pod thực sự có thể nhận traffic.
- Startup probe nên cho ứng dụng đủ thời gian warm-up nếu khởi động lâu.
- CPU request phải được khai báo để HPA tính utilization.
- Tránh readiness flapping vì có thể làm thay đổi tập Pod được tính metric.
- Đo thời gian từ lúc HPA yêu cầu scale tới khi Pod mới Ready; đây là độ trễ thực tế của capacity mới.

Nếu Pod mới liên tục không Ready, tăng replica không tạo thêm năng lực phục vụ. Hãy kiểm tra image pull, scheduling, resource request, probe và dependency trước khi nới maxReplicas.

## 8. Ví dụ HPA hoàn chỉnh cho API

Ví dụ sau giữ tối thiểu ba replica, tối đa hai mươi replica, target CPU 65%, cho phép tăng nhanh hơn và giảm chậm hơn:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders
  namespace: commerce
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders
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
      selectPolicy: Max
      policies:
        - type: Pods
          value: 4
          periodSeconds: 60
        - type: Percent
          value: 100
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

Để HPA tính CPU utilization, Deployment cần khai báo CPU request cho container ứng dụng:

```yaml
resources:
  requests:
    cpu: 300m
    memory: 256Mi
  limits:
    cpu: "1"
    memory: 512Mi
```

Các giá trị trong ví dụ là điểm bắt đầu để thử nghiệm, không phải cấu hình tối ưu cho mọi workload. Cần đo tải thực tế, CPU throttling, latency, cold start và capacity cluster trước khi đưa vào production.

## 9. Kết hợp HPA với rollout và cluster autoscaler

HPA cập nhật số replica mong muốn của Deployment hoặc workload có scale subresource. Deployment controller tiếp tục tạo hoặc xóa Pod theo trạng thái mới. Trong rollout, `maxSurge` và `maxUnavailable` điều khiển số Pod tạm thời được tạo thêm hoặc cho phép không khả dụng; chúng không thay thế HPA stabilization hoặc scaling policies.

Cluster Autoscaler xử lý một bài toán khác: khi Pod không thể schedule vì thiếu tài nguyên, nó có thể tăng node trong node group phù hợp nếu cấu hình và hạ tầng cho phép. Luồng phối hợp:

1. HPA phát hiện metric cao và tăng desired replicas.
2. Deployment tạo thêm Pod.
3. Scheduler tìm node phù hợp; nếu không có, Pod ở Pending với lý do scheduling.
4. Cluster Autoscaler có thể mở rộng node group để cung cấp chỗ chạy.
5. Node mới khởi động, đăng ký vào cluster và Pod được schedule.
6. Pod tải image, khởi động và chuyển Ready.

Quá trình này mất thời gian. Nếu HPA tăng quá nhanh trong khi node khởi tạo chậm, có thể xuất hiện nhiều Pod Pending. Nếu scale down quá nhanh, HPA có thể giảm replica trước khi node mới vừa sẵn sàng hoặc trước khi tải ổn định.

Khi thiết kế cần phối hợp:

- HPA min/max và scaling policies.
- Node group min/max, quota, IP capacity và giới hạn cloud provider.
- Pod resource requests, affinity, taint/toleration và topology spread.
- Deployment rollout strategy và readiness.
- PDB và mức replica cần duy trì khi bảo trì.
- Capacity của database, queue, cache và dependency khác.

## 10. Tránh xung đột với các cơ chế autoscaling khác

Chỉ nên có một nguồn có thẩm quyền điều chỉnh số replica của cùng một workload. Nếu pipeline hoặc GitOps liên tục áp dụng `spec.replicas` trong khi HPA cũng cập nhật scale subresource, hai bên có thể ghi đè lẫn nhau.

Khi dùng HPA, thường nên để HPA quản lý replica và cấu hình GitOps/Helm theo hướng không liên tục reset số replica. Cần kiểm tra cách công cụ triển khai xử lý trường `spec.replicas` và trường hợp HPA được tạo sau Deployment.

### HPA và VPA

VPA điều chỉnh CPU/memory request hoặc limit; HPA có thể dùng CPU utilization dựa trên request làm metric. Nếu VPA thay đổi request, tỷ lệ utilization cũng thay đổi dù mức CPU tuyệt đối không đổi. Hai controller có thể tạo phản ứng không mong muốn nếu cùng tối ưu tài nguyên mà không phối hợp.

Một số cách phối hợp:

- Dùng HPA theo custom/external metric thay vì CPU utilization khi VPA cần thay đổi CPU request.
- Chỉ dùng VPA ở chế độ khuyến nghị để thu thập request phù hợp trước khi cố định cấu hình HPA.
- Tránh để HPA và VPA cùng điều khiển các chiều tài nguyên xung đột.
- Thử nghiệm thay đổi request trong staging và quan sát desired replicas.

KEDA có thể cung cấp event-driven metric và tạo HPA cho workload. Nếu dùng KEDA, hãy hiểu ai quản lý HPA và không tạo một HPA độc lập khác cùng điều khiển một scale target.

## 11. Chọn chiến lược theo dạng tải

| Dạng tải | Metric có thể phù hợp | Cách giảm dao động |
| --- | --- | --- |
| API có spike request ngắn | CPU hoặc request rate trên mỗi Pod | Scale up nhanh, scale down có stabilization window dài hơn |
| Worker xử lý queue | Queue depth, message age hoặc backlog trên mỗi worker | Dùng metric ổn định, giữ worker trong thời gian queue giảm bền vững |
| Batch job theo khung giờ | Số job đang chờ hoặc metric lịch chạy | Kết hợp lịch scale nền với HPA; không scale down giữa các batch |
| Ứng dụng có cold start dài | CPU/request rate cùng readiness | `minReplicas` đủ cao, scale up sớm và scale down chậm |
| Workload memory-bound | Memory hoặc metric nghiệp vụ | Kiểm tra leak; không giả định tăng Pod sẽ giải quyết memory của từng process |
| Dịch vụ phụ thuộc database giới hạn kết nối | Request rate hoặc queue metric kèm giới hạn connection | Đặt maxReplicas theo năng lực database, pool và quota |

Với queue worker, chỉ dùng tổng queue depth có thể làm số replica tăng mạnh dù mỗi worker xử lý rất nhanh. Metric như số message chờ trên mỗi worker hoặc tuổi của message có thể phản ánh mục tiêu tốt hơn. Cần xác định metric target từ năng lực xử lý và thời gian chờ mong muốn.

## 12. Quy trình tinh chỉnh để không scale quá mức

Một quy trình thực tế nên bắt đầu từ dữ liệu quan sát:

1. Đo tải nền, spike, chu kỳ tải và thời gian ứng dụng khởi động.
2. Xác định metric có quan hệ rõ với saturation hoặc SLO.
3. Đặt resource requests phù hợp, đặc biệt nếu dùng CPU utilization.
4. Chọn `minReplicas` để giữ baseline và `maxReplicas` theo năng lực dependency/cluster.
5. Đặt scale up đủ nhanh để bảo vệ SLO, nhưng giới hạn burst nếu node provisioning chậm.
6. Đặt scale down stabilization window để bỏ qua các đợt giảm tải ngắn.
7. Đặt scale down policy từ từ để tránh xóa nhiều Pod cùng lúc.
8. Thử nghiệm spike, metric delay, Pod startup chậm, dependency outage và mất node.
9. Theo dõi `currentReplicas`, `desiredReplicas`, `currentMetrics`, condition và event của HPA.
10. Điều chỉnh từng tham số một và so sánh kết quả trước/sau.

Không tinh chỉnh chỉ để đồ thị replica phẳng. Mục tiêu là giữ SLO trong khi dùng tài nguyên hợp lý; replica có thể thay đổi theo tải, miễn là thay đổi có kiểm soát và không gây gián đoạn.

## 13. Chẩn đoán HPA scale lên xuống liên tục

Khi replica dao động, hãy xác định metric nào đang kích hoạt quyết định, metric có nhiễu hay không và HPA đang áp dụng stabilization/policy thế nào.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Replica tăng rồi giảm sau vài phút | Metric dao động quanh target hoặc scale down window quá ngắn | Xem HPA currentMetrics, behavior và lịch sử metric |
| CPU utilization cao dù CPU dùng ít | CPU request quá thấp hoặc container request chưa khai báo đúng | Kiểm tra resource requests và metric utilization |
| HPA không scale dù CPU cao | Metrics API lỗi, target sai, HPA chạm maxReplicas hoặc metric không đủ dữ liệu | `kubectl describe hpa`; kiểm tra conditions và metrics-server |
| HPA scale lên nhưng Pod Pending | Cluster thiếu capacity, affinity/topology hoặc quota chặn schedule | `kubectl describe pod`; xem node allocatable và autoscaler events |
| HPA scale xuống quá nhanh | Stabilization window ngắn, policy giảm quá rộng hoặc metric giảm đột ngột | Kiểm tra `behavior.scaleDown` và lịch sử recommendation |
| HPA không scale down dù metric thấp | Stabilization window, PDB không liên quan tới HPA, minReplicas hoặc metric khác vẫn cao | Kiểm tra tất cả metrics, minReplicas và behavior |
| Replica dao động khi VPA thay request | CPU utilization thay đổi do mẫu số request đổi | Kiểm tra VPA recommendation/update và loại metric HPA |
| HPA báo `ScalingLimited` | Đã chạm min/max hoặc policy giới hạn tốc độ thay đổi | Kiểm tra HPA conditions, min/max và scaling policies |
| HPA báo metric unknown | Metrics server/custom metrics adapter hoặc quyền truy cập API lỗi | Kiểm tra APIService, adapter và controller events |

Các lệnh hữu ích:

```bash
# Xem số replica hiện tại, mong muốn và metric
kubectl get hpa -n commerce
kubectl get hpa orders -n commerce -o yaml
kubectl describe hpa orders -n commerce

# Theo dõi thay đổi replica và Pod
kubectl get hpa,pods -n commerce -w

# Kiểm tra CPU/memory metrics
kubectl top pods -n commerce
kubectl top nodes

# Kiểm tra Deployment và Pod Pending
kubectl get deployment orders -n commerce
kubectl describe deployment orders -n commerce
kubectl describe pod <pod-name> -n commerce

# Kiểm tra events
kubectl get events -n commerce --sort-by=.metadata.creationTimestamp
```

Hãy quan sát HPA conditions như `AbleToScale`, `ScalingActive` và `ScalingLimited`, cùng `currentReplicas`, `desiredReplicas` và `currentMetrics`. Khi metric là custom hoặc external, kiểm tra adapter/APIService và nguồn metric; `kubectl top` chỉ hiển thị resource metrics, không thay thế công cụ truy vấn metric tùy chỉnh.

## 14. Những nhầm lẫn thường gặp

- **HPA phản ứng tức thời với mọi spike:** không đúng. HPA chạy theo chu kỳ, phụ thuộc metric pipeline và có tolerance/stabilization/policy.
- **Stabilization window và scaling policy là một:** không đúng. Stabilization chọn recommendation theo lịch sử; policy giới hạn tốc độ thay đổi replica.
- **Tăng `maxReplicas` luôn làm hệ thống khỏe hơn:** không đúng. Database, queue, IP, quota hoặc node capacity có thể không chịu được số Pod lớn hơn.
- **CPU utilization không phụ thuộc CPU request:** không đúng. Utilization được tính theo request; request sai làm HPA quyết định sai.
- **Scale down nhanh luôn tiết kiệm chi phí:** không đúng. Nó có thể gây cold start, latency tăng và lại kích hoạt scale up.
- **HPA tạo node mới:** không đúng. HPA thay đổi số replica; Cluster Autoscaler hoặc hạ tầng node mới xử lý thiếu capacity.
- **PDB giới hạn mọi lần HPA scale down:** không đúng. PDB chủ yếu bảo vệ voluntary eviction; HPA điều chỉnh scale target theo metric và behavior.
- **Nhiều HPA có thể cùng điều khiển một Deployment:** không nên. Các controller có thể tranh chấp và ghi đè scale subresource.
- **HPA theo CPU luôn phù hợp cho queue worker:** không đúng. Queue depth hoặc message age có thể phản ánh backlog tốt hơn.
- **Pod chưa Ready vẫn là capacity phục vụ:** không đúng. Pod cần vượt readiness và có thể có độ trễ đáng kể trước khi nhận traffic.

## Tự kiểm tra

**Tình huống 1:** CPU của API dao động quanh target 60%, làm HPA tăng rồi giảm replica liên tục. Hãy giải thích vai trò của tolerance và scale-down stabilization window trong việc giảm dao động.

**Tình huống 2:** Một worker có queue depth tăng đột ngột trong 20 giây rồi giảm ngay. Vì sao HPA có thể tạo nhiều Pod không cần thiết? Hãy đề xuất metric hoặc cửa sổ phù hợp.

**Tình huống 3:** HPA đề xuất 30 replica nhưng `maxReplicas` là 20 và condition `ScalingLimited` xuất hiện. Điều đó có nghĩa gì và cần kiểm tra điều gì trước khi tăng giới hạn?

**Tình huống 4:** HPA scale up nhanh nhưng nhiều Pod ở Pending. Tại sao tăng replica chưa làm tăng capacity phục vụ? Thành phần nào cần kiểm tra?

**Tình huống 5:** VPA tăng CPU request từ 250m lên 500m trong khi mức CPU sử dụng không đổi. CPU utilization mà HPA nhìn thấy thay đổi thế nào và điều này có thể ảnh hưởng quyết định ra sao?

**Tình huống 6:** Một dịch vụ có cold start 90 giây và tải giảm ngắn giữa hai đợt request. Hãy chọn baseline, stabilization window và scale-down policy để tránh xóa Pod quá sớm.

Gợi ý trả lời:

1. Tolerance bỏ qua sai lệch nhỏ quanh target; scale-down stabilization giữ recommendation replica cao nhất trong cửa sổ gần đây, nên một lần giảm metric ngắn không lập tức xóa Pod.
2. Queue depth spike ngắn có thể khiến HPA scale up dù backlog đã được xử lý trước khi Pod mới Ready. Có thể dùng message age hoặc backlog trên mỗi worker, làm mượt metric và chọn scale-up policy phù hợp với thời gian khởi động.
3. HPA đã chạm trần cấu hình hoặc bị giới hạn theo policy. Kiểm tra capacity cluster, node group, quota, IP, database/queue connection và SLO trước khi tăng `maxReplicas`.
4. Pod mới cần được schedule, tải image, khởi động và Ready. Kiểm tra scheduler events, node allocatable, Cluster Autoscaler, quota, topology, image pull và readiness.
5. Utilization giảm vì mẫu số CPU request tăng gấp đôi. HPA có thể đề xuất ít replica hơn dù CPU tuyệt đối không đổi; cần phối hợp HPA/VPA hoặc chọn metric khác ổn định hơn.
6. Đặt `minReplicas` đủ cao để duy trì capacity nền, dùng scale-down stabilization dài hơn khoảng trống tải ngắn và giới hạn số Pod được giảm trong mỗi chu kỳ. Giá trị cụ thể cần dựa trên tải, cold start và SLO đo được.

Tránh dao động autoscaling bằng cách chọn metric phản ánh đúng nút thắt, loại bỏ nhiễu nhỏ bằng tolerance và stabilization, giới hạn tốc độ thay đổi bằng scaling policies, đồng thời giữ baseline phù hợp với thời gian khởi động và yêu cầu availability. Theo dõi cả replica mong muốn lẫn Pod Ready và capacity node để biết quyết định scale có thực sự tạo thêm năng lực phục vụ hay không.
