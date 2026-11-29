# Mục tiêu CPU hoặc memory và quan hệ với requests

## 1. Vì sao HPA target 60% không phải 60% CPU của node?

Giả sử một Deployment `checkout-api` có ba Pod, mỗi Pod khai báo:

```yaml
resources:
  requests:
    cpu: 100m
    memory: 256Mi
  limits:
    cpu: 500m
    memory: 512Mi
```

Người vận hành tạo HorizontalPodAutoscaler (HPA) với mục tiêu CPU `averageUtilization: 60`. Nhiều người hiểu nhầm rằng khi CPU node đạt 60% thì HPA sẽ tạo Pod mới, hoặc khi container sử dụng 60% giới hạn `500m` thì HPA scale. **Cả hai đều sai với metric `Resource/Utilization`.**

Đối với **CPU utilization của HPA**, mẫu số là **CPU request của container/Pod liên quan**, không phải CPU capacity của node và không phải CPU limit. Một Pod dùng 90 millicore khi request 100 millicore sẽ có mức sử dụng **90% so với request**; HPA target 60% đánh giá giá trị đó là cao.

Tương tự, memory target 70% thường là **mức memory usage được metrics API báo cáo so với memory request**, không phải phần trăm memory limit và cũng không phải phần trăm RAM của node.

Chủ đề này thuộc chương **Tự động mở rộng** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Bài học kết nối quản lý Pod, Deployment, Service, metrics, requests/limits, scheduling và autoscaling với nguyên tắc **trạng thái mong muốn** và vận hành an toàn trên Kubernetes.

### Sau bài học, bạn sẽ làm được

1. Phân biệt `requests`, `limits`, CPU/memory usage và mục tiêu HPA `Utilization` hoặc `AverageValue`.
2. Tính ví dụ số replica mong muốn từ mức sử dụng hiện tại và target, đồng thời hiểu sai số, làm tròn và các giới hạn thực tế.
3. Viết HPA `autoscaling/v2` theo CPU hoặc memory cho Deployment, biết điều kiện có Metrics Server.
4. Giải thích vì sao thiếu requests có thể khiến HPA không tính được utilization, và vì sao limit không phải mẫu số.
5. Phân biệt đặc tính CPU dễ giảm sau khi scale với memory có cache, heap, working set và các mức sử dụng khó co lại.
6. Đọc `kubectl describe hpa`, `kubectl top`, Pod resources và Events để chẩn đoán `<unknown>`, `FailedGetResourceMetric`, Pod Pending hoặc scale dao động.
7. Thực hành HPA CPU trong namespace lab với mức tải nhỏ và giới hạn rõ, quan sát scale-out/scale-down, rồi dọn dẹp đúng tài nguyên.

## 2. Requests, limits và usage là ba khái niệm khác nhau

Kubernetes dùng `resources.requests` và `resources.limits` để điều phối và quản lý tài nguyên. HPA là một controller điều chỉnh **số replica** của workload khi metric thay đổi. Cần hiểu ranh giới:

| Thuộc tính | Vai trò đối với scheduler/runtime | Quan hệ với HPA Resource Utilization |
| --- | --- | --- |
| `requests.cpu` | CPU được yêu cầu để scheduler tính khả năng xếp Pod lên node; đồng thời ảnh hưởng phân chia CPU khi tranh chấp | **Mẫu số** để tính CPU utilization |
| `limits.cpu` | Giới hạn CPU qua cơ chế throttling của cgroup theo runtime | **Không phải mẫu số** của CPU utilization |
| `requests.memory` | Memory được yêu cầu để scheduler tính capacity cho Pod | **Mẫu số** để tính memory utilization |
| `limits.memory` | Giới hạn memory; vượt ngưỡng có thể khiến container bị OOMKilled | **Không phải mẫu số** của memory utilization |
| CPU usage đo thực tế | CPU đã tiêu thụ trong cửa sổ metric | **Tử số** của CPU utilization |
| Memory usage đo thực tế | Giá trị memory mà Metrics API cung cấp, thường là working set | **Tử số** của memory utilization |

### 2.1. CPU request không phải “trần CPU”

`requests.cpu: 100m` nghĩa là 0,1 CPU core được **yêu cầu** cho scheduling và chia sẻ tài nguyên. Container có thể dùng **nhiều hơn 100m** khi có capacity và không bị limit thấp hơn. Ví dụ `requests.cpu: 100m`, `limits.cpu: 500m` cho phép usage tăng tới gần 500m tùy CPU quota/throttling.

Nếu usage là 250m, CPU utilization theo request sẽ là:

\[
\frac{250m}{100m}\times100\%=250\%.
\]

**HPA utilization lớn hơn 100% là bình thường về mặt toán học**, không chứng minh lỗi metrics. Nó cho thấy container đang dùng CPU vượt giá trị request.

### 2.2. Memory request không phải lượng RAM đã cấp riêng

`requests.memory: 256Mi` không tạo sẵn một vùng RAM bất khả xâm phạm đúng 256Mi cho ứng dụng. Scheduler dùng request để xét tổng mức yêu cầu theo node; runtime/cgroup và chính sách memory điều khiển thực thi. Container có thể dùng hơn request nhưng dưới limit trong một số điều kiện.

Nếu memory metric báo 192Mi:

\[
\frac{192Mi}{256Mi}\times100\%=75\%.
\]

HPA target memory 70% có thể đánh giá Pod này đang cao hơn mục tiêu, nhưng việc có tăng replica ngay hay không còn chịu **tolerance, số Pod hợp lệ, metrics availability và thuật toán controller**.

### 2.3. Khi requests và limits bằng nhau

Nếu Pod khai báo `requests.cpu: 500m` và `limits.cpu: 500m`, CPU utilization ở mức gần 100% khi chạm limit. Tuy nhiên, kết quả trùng nhau **không có nghĩa HPA đo theo limit**; request và limit chỉ tình cờ có cùng giá trị.

Nếu một ứng dụng giữ usage 90m mà bạn tăng CPU request từ 100m lên 300m thì utilization giảm từ **90% xuống 30%** mà **không cần usage thay đổi**. Điều chỉnh request là thay đổi cả scheduling lẫn hành vi autoscaling, không chỉ là cập nhật metadata.

### 2.4. Đơn vị CPU và memory

`1000m CPU = 1 CPU`, `250m = 0,25 CPU`. CPU được Metrics Server báo dưới dạng số core/millicore tiêu thụ trung bình trong cửa sổ đo, không phải “một tiến trình sử dụng 250% của một node” theo định nghĩa của HPA.

Memory `Mi` là mebibyte (2²⁰ byte), `Gi` là gibibyte (2³⁰ byte). Đừng lẫn `250Mi` với `250m`: cái trước là dung lượng memory, cái sau khi dùng cho CPU là phần nghìn core.

## 3. HPA lấy số liệu ở đâu và điều chỉnh thành phần nào?

HPA `autoscaling/v2` theo dõi workload có **Scale subresource** như Deployment, cập nhật số replica mong muốn dựa trên metric. Với CPU/memory resource metrics thông thường, luồng có dạng:

```mermaid
flowchart LR
    A["Kubelet / container runtime"] --> B["Metrics Server"]
    B -->|"metrics.k8s.io API"| C["HPA controller"]
    R["Deployment Pod template: requests"] --> C
    T["HPA target: CPU/memory"] --> C
    C -->|"Update Scale subresource"| D["Deployment spec.replicas"]
    D --> E["ReplicaSet tạo/xóa Pod"]
    E --> F["Scheduler xếp Pod lên node"]
    F --> A
```

Các bước có tính **bất đồng bộ**: metrics được lấy mẫu theo chu kỳ; HPA controller tính toán theo khoảng đồng bộ; Deployment/ReplicaSet tạo Pod; scheduler phải còn capacity; Pod mới cần khởi động và Ready. HPA **không tự tạo node** hoặc làm Metrics Server xuất hiện nếu cluster chưa cài.

### 3.1. Metrics Server là yêu cầu thường gặp

CPU/memory HPA Resource metrics cần Metrics API, thường do **Metrics Server** cung cấp tại `metrics.k8s.io`. Lệnh:

```bash
kubectl --context LAB_CONTEXT top pods -n LAB_NAMESPACE
```

có thể giúp kiểm tra khả năng đọc usage, nhưng **không phải bảo đảm HPA sẽ hoạt động hoàn hảo**. Ví dụ Metrics Server có metric Pod khác nhưng Pod của workload mới chưa có mẫu, hoặc HPA không tính utilization vì requests thiếu.

Kiểm tra API bằng quyền đọc khi được cho phép:

```bash
kubectl --context LAB_CONTEXT get apiservice v1beta1.metrics.k8s.io
kubectl --context LAB_CONTEXT top nodes
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE top pods
```

Tên APIService `v1beta1.metrics.k8s.io` phổ biến ở nhiều cluster; bản phân phối có thể quản lý metrics theo cách khác. Nếu bị `Forbidden`, xin quyền đọc tối thiểu hoặc hỏi nền tảng, **không cấp cluster-admin** chỉ để học HPA. Nếu Metrics API chưa hoạt động, lab HPA sẽ không có CPU/memory metric để phản hồi.

### 3.2. HPA điều chỉnh replica, không chỉnh request/limit

HPA không tự tăng `requests.cpu` từ 100m thành 200m hay đổi `limits.memory`. HPA tăng/giảm **số Pod replica** qua Scale subresource.

Ví dụ:

```text
Deployment:
  replicas hiện tại = 2
  mỗi Pod request cpu = 100m
  HPA target CPU = 60%

Khi HPA đề xuất 4 replicas:
  Deployment.spec.replicas được cập nhật thành 4
  ReplicaSet tạo thêm Pod
  Scheduler cố gắng đặt Pod lên node
```

Nếu node không có đủ chỗ, Pod mới có thể **Pending**. HPA đã ra quyết định scale thành công về mặt API nhưng ứng dụng chưa có thêm khả năng phục vụ. Đây là lý do cần quan sát scheduler, ResourceQuota, Cluster Autoscaler/Node autoscaling nếu cluster có, readiness và Service endpoints.

### 3.3. Không cấu hình hai HPA độc lập cùng điều khiển một Deployment

Hai HPA cùng trỏ tới một Deployment có thể tranh chấp cập nhật `spec.replicas`, tạo kết quả không mong muốn. Nếu muốn scale theo **CPU và memory**, cấu hình **hai resource metrics trong cùng một HPA** để controller đánh giá thống nhất.

Khi dùng GitOps/Helm, tránh một controller luôn cố ép `Deployment.spec.replicas` về giá trị cố định trong lúc HPA cũng thay nó. Xác định rõ thành phần nào sở hữu replica field theo quy trình triển khai.

## 4. CPU `averageUtilization`: requests là mẫu số

Một HPA CPU dùng metric `Resource` với target `Utilization`:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-cpu
  namespace: storefront
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-api
  minReplicas: 2
  maxReplicas: 8
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
```

**Ý nghĩa:** HPA cố điều chỉnh số Pod để CPU usage trung bình tương ứng khoảng **60% request CPU** của workload được đo. Đây là target điều khiển gần đúng, **không phải cam kết mọi Pod sẽ luôn ở đúng 60%**.

### 4.1. Công thức cơ bản

Trong điều kiện đơn giản, khi các Pod có CPU request giống nhau, metrics hợp lệ và bỏ qua các cơ chế điều chỉnh đặc biệt:

\[
\text{desiredReplicas}=
\left\lceil
\text{currentReplicas}\times
\frac{\text{currentMetricValue}}{\text{desiredMetricValue}}
\right\rceil.
\]

Với resource utilization, `currentMetricValue` là mức utilization hiện tại, `desiredMetricValue` là target utilization.

Ví dụ ba Pod, mỗi Pod request 100m và cùng sử dụng CPU tương ứng gần 90m:

\[
\text{CPU utilization}=\frac{90m}{100m}\times100\%=90\%.
\]

\[
\text{desiredReplicas}=
\left\lceil 3\times\frac{90}{60}\right\rceil
=\left\lceil4.5\right\rceil=5.
\]

HPA có thể đề xuất 5 replicas, **nếu không bị ràng buộc bởi `minReplicas`, `maxReplicas`, tolerance, scale policies và các điều kiện khác**. Trong HPA ví dụ có `maxReplicas: 8`, kết quả 5 nằm trong giới hạn.

### 4.2. Ví dụ không cần scale

Hai Pod có request 100m, mỗi Pod dùng 60m:

\[
\text{currentUtilization}=60\%, \quad
\text{desiredReplicas}=\lceil2\times60/60\rceil=2.
\]

Nếu CPU tăng rất nhẹ, ví dụ từ 60% lên 63%, HPA có thể giữ nguyên do **tolerance** và chính sách ổn định. Không nên giả định chênh 1% là một yêu cầu scale-out ngay lập tức.

### 4.3. Nếu requests giữa Pod khác nhau?

Trong rollout, Pod revision cũ và mới có thể đặt requests khác nhau. Khi đó việc tính utilization từ các mẫu Pod, thiếu metric và readiness phức tạp hơn ví dụ đồng nhất; **không lấy CPU trung bình của một Pod rồi suy ra chính xác kết quả HPA cho cả Deployment**. Đọc HPA status, requests của từng Pod revision, metrics thực tế và Events để chẩn đoán.

**Thực hành tốt:** giữ CPU requests nhất quán giữa các replica trong cùng revision và điều chỉnh request dựa trên profiling/resource planning, không đổi request tùy tiện chỉ để làm HPA tăng hoặc giảm replicas.

## 5. Memory `averageUtilization`: requests vẫn là mẫu số nhưng tín hiệu khó diễn giải hơn

HPA memory `Utilization` cũng dùng **memory request** làm mẫu số:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-memory
  namespace: storefront
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-api
  minReplicas: 2
  maxReplicas: 8
  metrics:
    - type: Resource
      resource:
        name: memory
        target:
          type: Utilization
          averageUtilization: 70
```

**Đây là HPA ví dụ để học cú pháp, không áp dụng đồng thời với HPA CPU ở mục 4 lên cùng Deployment.** Để dùng hai metric, ghép chúng vào **một HPA** như mục 7.

### 5.1. Ví dụ tính memory utilization

Với `requests.memory: 256Mi` và metric memory hiện tại khoảng `224Mi`:

\[
\text{memory utilization}=
\frac{224Mi}{256Mi}\times100\%
=87.5\%.
\]

Nếu có 3 replicas, target 70%:

\[
\text{desiredReplicas}=
\left\lceil3\times\frac{87.5}{70}\right\rceil
=\left\lceil3.75\right\rceil=4.
\]

Đó là **ước tính cơ bản** trong điều kiện dữ liệu hợp lệ. Nếu mỗi Pod có requests khác nhau, có Pod thiếu metric hoặc HPA chưa qua thời gian ổn định, kết quả thật có thể khác.

### 5.2. Vì sao memory không phản ánh tải như CPU?

CPU usage của request xử lý thường có thể tăng/giảm cùng khối lượng công việc. Memory khó hơn:

- **Cache:** ứng dụng giữ cache ngay cả khi traffic giảm, nên memory usage không giảm tương ứng.
- **Heap/JVM:** ứng dụng có thể giữ heap đã cấp, memory working set không trở lại mức thấp sau garbage collection.
- **Leak:** memory tăng dần do lỗi; thêm replica không chữa leak mà có thể khiến nhiều Pod cùng tiêu thụ memory.
- **Warm-up:** Pod mới cần tải model, cache, kết nối; memory tăng ngay cả trước khi nhận traffic.
- **OOM:** memory limit quá thấp khiến Pod bị OOMKilled; HPA không phải cơ chế thay thế giới hạn an toàn và profiling.

Ví dụ, mỗi Pod giữ cache 220Mi gần như cố định. HPA thêm Pod nhưng những Pod mới cũng giữ cache 220Mi. Mức memory utilization **không giảm**, controller có thể tiếp tục scale tới `maxReplicas`, làm **tăng tổng memory toàn cluster** chứ không làm Pod bớt áp lực.

### 5.3. Khi nào memory HPA phù hợp?

Memory utilization có thể hữu ích khi memory usage **thật sự tỷ lệ với khối lượng công việc phân chia được** và giảm sau khi thêm replica. Với JVM, hệ thống giữ cache lớn hoặc workload stateful, cân nhắc đo thêm request rate, queue length, in-flight requests, latency hoặc custom/external metrics theo kiến trúc. Nhưng những metric ngoài resource là chủ đề mở rộng và cần metrics adapter tương ứng.

**Không chọn memory target 70% chỉ vì muốn luôn còn 30% so với memory limit.** 70% được tính **trên request**, không phải limit. Nếu `request=256Mi` và `limit=1Gi`, 70% target tương ứng khoảng 179Mi usage theo tỷ lệ đơn giản, rất khác 70% của 1Gi.

## 6. `Utilization` và `AverageValue`: hai cách đặt target

Trong `autoscaling/v2`, CPU/memory metric kiểu `Resource` có thể khai báo target theo **tỷ lệ requests** hoặc theo **giá trị usage tuyệt đối trung bình mỗi Pod**.

| Target type | Trường cấu hình | Mẫu số/đơn vị | Tác động của thay đổi requests |
| --- | --- | --- | --- |
| `Utilization` | `averageUtilization: 60` | CPU/memory usage **so với requests**, theo % | Request đổi làm % đổi, ngay cả khi usage không đổi |
| `AverageValue` | `averageValue: 80m` (CPU) | CPU usage **tuyệt đối trung bình mỗi Pod**, millicore | Không dùng request làm mẫu số của target này |
| `AverageValue` | `averageValue: 256Mi` (memory) | Memory usage **tuyệt đối trung bình mỗi Pod** | Không dùng request làm mẫu số của target này |

### 6.1. Ví dụ CPU AverageValue

```yaml
metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: AverageValue
        averageValue: 80m
```

HPA cố đưa CPU usage bình quân về khoảng **80m CPU mỗi Pod**, không phụ thuộc toán học vào request 100m hay 200m. **Requests vẫn cực kỳ quan trọng** cho scheduling, CPU shares và tính toán capacity của cluster.

### 6.2. Ví dụ memory AverageValue

```yaml
metrics:
  - type: Resource
    resource:
      name: memory
      target:
        type: AverageValue
        averageValue: 256Mi
```

Mục tiêu ở đây là memory usage tuyệt đối trung bình khoảng 256Mi/Pod. Nó **không phải 256Mi memory limit** và không có nghĩa HPA bảo đảm usage mỗi Pod luôn thấp hơn 256Mi.

### 6.3. Điều gì xảy ra nếu thiếu requests?

Với `Utilization`, HPA cần **requests của tài nguyên được đo** từ các container thuộc tập Pod mục tiêu để tính phần trăm. Nếu một container không khai báo CPU request trong khi HPA đo CPU utilization của Pod, controller có thể không xác định được utilization và báo lỗi (ví dụ `FailedGetResourceMetric` hoặc thông báo thiếu request).

Với `AverageValue`, HPA đo giá trị tuyệt đối nên **không cần request làm mẫu số** của metric đó. Tuy nhiên:

- API metrics vẫn phải cung cấp usage hợp lệ;
- scheduler vẫn cần request hợp lý để bố trí Pod;
- LimitRange/admission có thể đặt request mặc định;
- nếu có metric `Utilization` khác trong cùng HPA, metric ấy vẫn cần request tương ứng;
- cấu hình thiếu request có thể tạo scheduling/capacity không dự đoán được.

**Không dùng `AverageValue` như cách né resource planning.** Nó giải quyết cách định nghĩa target, không làm CPU/memory trở nên vô hạn.

## 7. HPA dùng nhiều metric, giới hạn replica và hành vi ổn định

### 7.1. CPU và memory trong cùng một HPA

Nếu ứng dụng thực sự cần scale theo cả CPU và memory, khai báo **hai resource metrics trên cùng một HPA**:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-autoscale
  namespace: storefront
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-api
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
    - type: Resource
      resource:
        name: memory
        target:
          type: Utilization
          averageUtilization: 75
```

Thông thường controller tính **đề xuất số replica theo từng metric**, rồi chọn **đề xuất lớn nhất** trong các metric hợp lệ. Ví dụ CPU đề xuất 4, memory đề xuất 6, controller có thể chọn 6, sau đó áp dụng min/max, stabilization và scale policies.

**Cẩn trọng với metric lỗi:** nếu một metric không lấy được và các metric hợp lệ chỉ đề xuất scale-down, HPA có thể **không scale-down** để tránh giảm năng lực dựa trên dữ liệu thiếu. Trong một số trường hợp các metric hợp lệ đề xuất scale-up, controller vẫn có thể scale-up. Phải đọc Events/conditions thật, không coi `currentMetrics` một dòng là tất cả.

### 7.2. `minReplicas` và `maxReplicas` là ranh giới, không phải capacity thật

`minReplicas: 2` duy trì ít nhất 2 replica theo HPA khi scale target hoạt động bình thường. `maxReplicas: 10` giới hạn HPA không đề xuất vượt quá 10. Nhưng cả hai không bảo đảm scheduler có đủ node để đặt Pod, image có pull được, Pod có Ready hay Service có endpoint phục vụ.

Với CPU utilization gần 200% request, HPA có thể muốn tăng rất mạnh; nếu `maxReplicas=4`, nó dừng ở 4 dù CPU còn cao. Cần phân biệt **HPA bị giới hạn** với **HPA không hoạt động**.

### 7.3. Cơ chế tolerance và các khoảng ổn định

HPA không nhất thiết phản ứng với mọi dao động nhỏ:

- **Tolerance** là ngưỡng bỏ qua thay đổi tỷ lệ quanh target; nhiều controller sử dụng mặc định khoảng 10%, nhưng đây là cấu hình/phiên bản phụ thuộc cluster.
- **Metrics sampling** và thời gian đồng bộ controller khiến số liệu trễ, nhất là khi Pod vừa được tạo.
- **CPU initialization/readiness windows** có thể khiến các mẫu CPU từ Pod mới/chưa Ready được xử lý thận trọng.
- **Missing metrics** làm thuật toán ước tính lại một cách bảo thủ nhằm tránh scale sai.
- **Scale-down stabilization** thường giữ đề xuất cao trong một khoảng thời gian để hạn chế scale lên-xuống liên tục. Khoảng 5 phút là cấu hình mặc định thường gặp, không phải bảo đảm cho mọi cluster.

Vì vậy, từ lúc bật tải đến khi số Pod tăng thường có độ trễ; sau khi tắt tải, Pod có thể **không giảm ngay**. Không coi đó là lỗi nếu status/Events cho thấy controller đang ổn định hoặc đợi metrics.

### 7.4. `behavior` trong HPA v2

Có thể tùy chỉnh giới hạn tốc độ tăng/giảm replica:

```yaml
behavior:
  scaleUp:
    stabilizationWindowSeconds: 0
    selectPolicy: Min
    policies:
      - type: Pods
        value: 2
        periodSeconds: 60
      - type: Percent
        value: 100
        periodSeconds: 60
  scaleDown:
    stabilizationWindowSeconds: 300
    policies:
      - type: Pods
        value: 1
        periodSeconds: 60
```

Đây là **đoạn `HPA.spec` minh họa**, không phải HPA hoàn chỉnh. `selectPolicy: Min` ở scaleUp chọn chính sách tăng **ít quyết liệt hơn** trong các policies được khai báo; không nên dùng giá trị này mà chưa xét nhu cầu hồi phục sau spike. `scaleDown.stabilizationWindowSeconds: 300` giữ khoảng ổn định 5 phút theo cấu hình, giảm rủi ro flap nhưng có thể giữ Pod dư trong một thời gian.

Không thiết kế behavior chỉ dựa trên một lần test ngắn. Cần xem traffic pattern, startup time, Service readiness, latency SLO, resource/quota và rủi ro chi phí.

## 8. Requests sai hoặc thiếu làm HPA hành xử bất ngờ thế nào?

### 8.1. Requests quá thấp

Giả sử service thường dùng 150m CPU mỗi Pod, nhưng request chỉ 25m:

\[
\text{utilization}=\frac{150m}{25m}\times100\%=600\%.
\]

HPA target 60% có thể đề xuất scale rất mạnh. Nhưng sau khi scale, mỗi Pod vẫn có thể cần 150m do xử lý công việc không chia sẻ được, do startup cost hoặc CPU background cố định. Kết quả là **nhiều Pod hơn mà CPU toàn cluster tăng**, chưa chắc latency giảm.

Request 25m cũng khiến scheduler đánh giá tài nguyên cần cho mỗi Pod rất nhỏ, có nguy cơ xếp quá nhiều Pod trên node và tăng cạnh tranh CPU. **Không cố tình hạ request để “HPA scale sớm”** thay cho đo đạc và phân tích workload.

### 8.2. Requests quá cao

Ứng dụng dùng 150m CPU nhưng request 1000m:

\[
\text{utilization}=\frac{150m}{1000m}\times100\%=15\%.
\]

HPA target 60% không có lý do scale-out theo CPU metric đó, dù người dùng có thể thấy latency cao do dependency khác, queue backlog hoặc throttling ở nơi khác. Request quá cao còn có thể làm Pod **Pending vì scheduler không đủ allocatable CPU**, gây lãng phí capacity.

### 8.3. CPU limit thấp hơn nhu cầu

Nếu request 100m, CPU limit 100m, workload muốn dùng 300m thì bị throttling theo cơ chế cgroup. CPU usage quan sát có thể quanh 100m (utilization khoảng 100%) dù demand thực tế còn cao hơn. HPA có thể tăng replica nếu traffic chia được; tuy nhiên **một Pod vẫn có thể bị throttled** và request latency tăng.

Quan sát CPU throttling/latency của runtime hoặc monitoring phù hợp. HPA không thay thế lựa chọn CPU limit đúng và không khắc phục một critical section đơn luồng không thể chia nhỏ.

### 8.4. Memory request và limit không phù hợp

Nếu request 64Mi nhưng process cần 300Mi và limit 512Mi, memory utilization có thể vượt 400%. HPA memory target 70% có thể scale tới max ngay cả khi memory demand là cố định per-process. Nếu limit chỉ 128Mi, Pod có thể bị OOMKilled trước khi HPA kịp phản ứng.

Không dùng HPA như cơ chế ngăn OOM duy nhất. Cần memory profiling, heap sizing, limit phù hợp, graceful handling và alerts độc lập.

### 8.5. Sidecar và nhiều container trong Pod

Resource metric `type: Resource` thường đo **tổng usage tương ứng Pod** của tài nguyên mục tiêu, trong khi request được tính từ các container thuộc Pod. Nếu một sidecar tiêu thụ 80m CPU còn container app chỉ dùng 20m, HPA CPU pod-level có thể bị chi phối bởi sidecar.

Với các cluster/API controller hỗ trợ, `type: ContainerResource` có thể đo metric của **một container theo tên**:

```yaml
metrics:
  - type: ContainerResource
    containerResource:
      name: cpu
      container: app
      target:
        type: Utilization
        averageUtilization: 60
```

Đây là đoạn `HPA.spec` để giải thích, không áp dụng trực tiếp. Container `app` cần tồn tại nhất quán trên các Pod được đo và có requests phù hợp. Tên container đổi giữa rollout có thể làm metric thiếu. **Không giả định mọi cluster/phiên bản hỗ trợ ContainerResource như nhau**; kiểm tra API và driver/metrics setup.

### 8.6. LimitRange có thể đặt request mặc định

Một Pod template bỏ `requests.cpu` nhưng namespace có `LimitRange` có thể được admission gán request mặc định. Khi đó HPA có thể tính utilization từ **Pod spec thực tế** chứ không phải những gì người vận hành nhớ đã khai báo.

Ngược lại, nếu chỉ khai báo limit và không có request mặc định phù hợp, Kubernetes có thể dùng limit làm request theo cơ chế defaulting, làm request cao hơn dự kiến. Vì vậy khi điều tra hãy đọc:

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get limitranges
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pod LAB_POD -o yaml
```

**Nguồn sự thật tại thời điểm HPA tính** là resources của Pod đã được admission/chạy thực tế, cùng metrics quan sát, không chỉ file Deployment chưa qua admission.

## 9. Lab: quan sát CPU HPA 60% so với CPU request 50m

### 9.1. Điều kiện và phạm vi an toàn

Lab tạo một Deployment BusyBox trong namespace riêng, mỗi Pod request **50m CPU**, limit **100m CPU**. HPA target CPU **60% request** và có `minReplicas=1`, `maxReplicas=4`. Lúc đầu Pod chỉ ngủ; khi bật một vòng lặp CPU nhỏ, HPA có thể tăng replica. Tắt vòng lặp bằng cách cập nhật environment, rồi quan sát scale-down và dọn namespace.

**Điều kiện bắt buộc:**

- Chỉ chạy trên **kind/minikube/cluster thử nghiệm được phép**, không chạy trên production.
- Metrics Server/`metrics.k8s.io` phải hoạt động, CNI/scheduler bình thường.
- Có sẵn tổng CPU/memory cho tối đa 4 Pod, quota cho Deployment/HPA; 4 Pod bị limit mỗi Pod 100m, **tổng CPU quota danh nghĩa tối đa ~400m** cho các container demo.
- Không có HPA khác quản lý cùng Deployment; không có GitOps controller ép `replicas` của lab.
- Lệnh áp dụng chỉ được thao tác với namespace `hpa-resource-lab` do bạn tạo, không thay kube-controller-manager, Metrics Server hoặc node settings.

**Giới hạn học thuật:** vòng lặp CPU trong lab là công việc nhân tạo **không chia nhỏ được theo traffic**. Khi HPA tạo thêm Pod, **mỗi Pod mới cũng chạy vòng lặp riêng**, nên tổng CPU có thể tăng và HPA có thể chạm maxReplicas. Điều này **cố ý để quan sát cơ chế**, không phải mô hình scaling hiệu quả cho ứng dụng thật.

### 9.2. Xác minh context và Metrics API

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT top nodes
kubectl --context LAB_CONTEXT get namespace hpa-resource-lab
```

`LAB_CONTEXT` là placeholder phải thay bằng context thật sau khi xác minh. Nếu `top nodes` báo Metrics API unavailable hoặc `Forbidden`, cần xác nhận cấu hình/quyền metrics trước khi làm lab; không tự cài Metrics Server trên cluster chia sẻ chỉ để tạo HPA.

Nếu namespace `hpa-resource-lab` đã có tài nguyên của người khác, **không apply đè và không xóa namespace**; chọn tên khác và thay nhất quán mọi manifest/lệnh.

### 9.3. Manifest đầy đủ: Namespace, Deployment và HPA

Lưu thành `hpa-resource-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: hpa-resource-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: hpa-cpu-demo
  namespace: hpa-resource-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: hpa-cpu-demo
  template:
    metadata:
      labels:
        app: hpa-cpu-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65534
        runAsGroup: 65534
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: cpu-demo
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              if [ "$LOAD_CPU" = "on" ]; then
                while :; do :; done
              else
                while :; do sleep 30; done
              fi
          env:
            - name: LOAD_CPU
              value: "off"
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: hpa-cpu-demo
  namespace: hpa-resource-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: hpa-cpu-demo
  minReplicas: 1
  maxReplicas: 4
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
```

**Giải thích:**

- `replicas: 1` là trạng thái khởi đầu; sau khi HPA hoạt động, **HPA điều khiển số replicas**.
- Vòng lặp `while :; do :; done` dùng CPU cho bài thử; `limits.cpu: 100m` giới hạn CPU mỗi container theo runtime; `requests.cpu: 50m` là mẫu số HPA.
- Với usage gần 100m do CPU throttling, utilization có thể xấp xỉ **200% request**, cao hơn target 60%.
- Memory request/limit vẫn được cấu hình đầy đủ cho scheduling và giới hạn an toàn, nhưng **HPA lab chỉ dùng CPU**.
- Pod Security `restricted`, non-root, seccomp RuntimeDefault, tắt tự mount API token, không privileged/hostNetwork/hostPath/Service/Secret.
- Lúc baseline `LOAD_CPU=off`, tiến trình chỉ ngủ; sau khi bật tải, rollout tạo **những Pod mới có vòng lặp CPU**.

Do image BusyBox có nhiều applet tùy build, lab chỉ dùng built-in shell `:` và `sleep` thường có trong `busybox:1.36`. Không dùng lệnh `stress` không có sẵn hoặc mở network service public.

### 9.4. Apply và kiểm tra metrics ban đầu

```bash
kubectl --context LAB_CONTEXT apply -f hpa-resource-demo.yaml
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  rollout status deployment/hpa-cpu-demo --timeout=180s
kubectl --context LAB_CONTEXT -n hpa-resource-lab get deployments,pods,hpa -o wide
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  top pods -l app=hpa-cpu-demo
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  describe hpa hpa-cpu-demo
```

Ban đầu HPA có thể hiển thị `cpu: <unknown>/60%` hoặc metric chưa xuất hiện cho Pod vừa tạo; **chờ vài chu kỳ metric** và đọc Events/conditions thay vì thay requests/limits ngay. Khi metrics ổn, CPU usage của Pod đang ngủ thường rất thấp và HPA duy trì `minReplicas: 1`.

Nếu `top pods` không thể lấy metric, không tiếp tục giả định HPA sẽ phản ứng; cần xử lý Metrics Server trước hoặc kết thúc lab bằng phần đọc YAML.

### 9.5. Bật tải CPU nhỏ để HPA scale-out

Chỉ trong namespace lab:

```bash
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  set env deployment/hpa-cpu-demo LOAD_CPU=on
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  rollout status deployment/hpa-cpu-demo --timeout=180s
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  get hpa hpa-cpu-demo -w
```

Sau khi quan sát, nhấn `Ctrl+C` để kết thúc `watch`. Trong một terminal khác (hoặc sau khi dừng watch):

```bash
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  top pods -l app=hpa-cpu-demo
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  get deployment hpa-cpu-demo -o wide
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  get pods -l app=hpa-cpu-demo -o wide
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  describe hpa hpa-cpu-demo
```

Kỳ vọng khi metrics và scheduler ổn định: CPU usage vượt khoảng 30m/Pod (vì 60% của 50m là **30m**) và HPA có thể tăng replicas từ 1 lên 2–4. **Không có cam kết số replica tăng ngay hay đúng chu kỳ**, vì CPU sampling, readiness/initialization, tolerance, stabilization và scheduling.

**Quan trọng:** với vòng lặp CPU của lab, workload tăng theo từng Pod tạo mới. Ngay cả khi tăng từ 1 lên 4 Pod, CPU utilization của mỗi Pod có thể vẫn cao, nên chạm `maxReplicas: 4` là kết quả có thể xảy ra, không phải bằng chứng thuật toán HPA sai.

### 9.6. Đối chiếu requests với số liệu HPA

Đọc request thực tế trên một Pod (thay `LAB_POD` bằng tên từ `get pods`):

```bash
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  get pod LAB_POD -o jsonpath='{.spec.containers[0].resources}{"\n"}'
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  top pod LAB_POD
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  get hpa hpa-cpu-demo -o yaml
```

Ví dụ đọc số liệu:

```text
Pod request cpu: 50m
Observed cpu usage: 90m
CPU utilization = 90 / 50 * 100% = 180%
Target CPU utilization: 60%
```

Giá trị 90m chỉ minh họa; số thật phụ thuộc node, runtime quota và thời điểm đo. Khi nhiều Pod khác nhau có usage khác nhau, HPA dùng tập metric và quy tắc xử lý của controller, không chỉ một dòng `top pod`.

Nếu `current CPU utilization` gần 180%, phép tính cơ bản với 2 Pod là `ceil(2 * 180/60) = 6` nhưng HPA **giới hạn tối đa 4**. Trong thực tế, rate policies, missing metrics và timing có thể khiến nó đi qua các mức trung gian.

### 9.7. Tắt tải và quan sát scale-down

```bash
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  set env deployment/hpa-cpu-demo LOAD_CPU=off
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  rollout status deployment/hpa-cpu-demo --timeout=180s
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  get hpa hpa-cpu-demo -w
```

Nhấn `Ctrl+C` sau khi quan sát. Do **scale-down stabilization window** và metrics delay, HPA có thể giữ 2–4 replicas trong vài phút trước khi giảm về 1; đó có thể là hành vi bình thường. Không sửa `maxReplicas` hoặc xóa Pod để ép HPA giảm ngay.

Lúc tắt tải, Deployment rollout có thể thay toàn bộ Pod, tạo giai đoạn metrics chưa đủ. Theo dõi:

```bash
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  get deployments,pods,hpa
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  describe hpa hpa-cpu-demo
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  top pods -l app=hpa-cpu-demo
```

Nếu Pod Pending do không đủ CPU, không dùng việc tăng `maxReplicas` làm cách xử lý; cần kiểm tra scheduling/quota/cluster capacity.

### 9.8. Dọn dẹp

Chỉ xóa namespace `hpa-resource-lab` nếu **do bạn tạo và không chứa tài nguyên của người khác**:

```bash
kubectl --context LAB_CONTEXT get namespace hpa-resource-lab
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  get deployments,pods,hpa
kubectl --context LAB_CONTEXT delete namespace hpa-resource-lab --wait=false
kubectl --context LAB_CONTEXT \
  wait --for=delete namespace/hpa-resource-lab --timeout=180s
```

Nếu namespace được chia sẻ, **không xóa namespace**; chỉ xóa HPA `hpa-cpu-demo` và Deployment `hpa-cpu-demo` do lab tạo sau khi xác minh owner. Không đụng Metrics Server, Node, controller-manager, HPA khác hoặc ResourceQuota của tổ chức.

## 10. Runbook: khi HPA CPU/memory không scale như kỳ vọng

### 10.1. Thứ tự kiểm tra ít rủi ro

1. **Xác minh target:** HPA đúng namespace? `scaleTargetRef` trỏ đúng Deployment? `minReplicas/maxReplicas` thế nào?
2. **Kiểm tra Metrics API:** `kubectl top` có usage mới không? `metrics.k8s.io` có healthy không?
3. **Kiểm tra Pod resources:** container nào thiếu `requests.cpu`/`requests.memory`? LimitRange có default? Sidecar có requests?
4. **Đọc HPA status/Events:** `currentMetrics`, `desiredReplicas`, `ScalingActive`, `AbleToScale`, `ScalingLimited` và error message.
5. **Kiểm tra thuật toán:** target là `Utilization` hay `AverageValue`? Current ratio đủ vượt tolerance không? Metrics Pod mới/missing có ảnh hưởng?
6. **Kiểm tra Scale subresource:** HPA có cập nhật Deployment `replicas` không? Có công cụ GitOps/Helm/operator nào ghi đè không?
7. **Kiểm tra scheduler và availability:** Pod mới Pending vì request/quota, image pull, probe, node capacity hay PV không? Service có EndpointSlice Ready?
8. **Đánh giá thực tế:** traffic/error rate/latency có cải thiện? CPU throttling, OOM, memory cache hoặc dependency bottleneck có khiến scale vô ích không?

### 10.2. Các lệnh thu thập bằng chứng

Thay placeholders trước khi chạy ở cluster được phép:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get hpa -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe hpa LAB_HPA
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get hpa LAB_HPA -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get deployment LAB_DEPLOYMENT -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pods -l app=LAB_APP -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE top pods
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
```

Với Pod được xác định thực:

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  get pod LAB_POD -o jsonpath='{.spec.containers[*].resources}{"\n"}'
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pod LAB_POD
```

Không cấp quyền `cluster-admin` để đọc metrics hoặc debug HPA. Tài khoản chỉ cần RBAC phù hợp cho resource/namespace, và nếu có quyền đọc Metrics API thì sử dụng nó; xin quyền tối thiểu qua quản trị viên khi cần.

### 10.3. Bảng triệu chứng và giả thuyết

| Hiện tượng | Nguyên nhân có thể | Bằng chứng cần tìm |
| --- | --- | --- |
| `TARGETS <unknown>/60%` | Metrics Server chưa có dữ liệu, quyền API hoặc metric không lấy được | `kubectl top`, HPA Events/conditions |
| `FailedGetResourceMetric` | Metric thiếu hoặc request của container liên quan chưa được khai báo | HPA message, Pod resources thực tế |
| HPA CPU luôn thấp dù ứng dụng chậm | CPU request quá cao hoặc bottleneck không nằm ở CPU | `top`/request ratio, latency, queue, DB |
| CPU utilization vượt 100% | CPU usage vượt request; không nhất thiết lỗi | `requests.cpu`, `top`, HPA status |
| HPA scale-out nhưng Pod mới Pending | Node allocatable/quota/taint/PV không đủ | `describe pod`, scheduler Events, quota |
| HPA chạm `maxReplicas` | Load còn cao nhưng HPA bị cấu hình giới hạn | HPA `ScalingLimited`, max, per-Pod usage |
| HPA không scale-down sau khi tải giảm | Stabilization window, metrics delay hoặc metric memory giữ cao | HPA behavior, Events, từng metric |
| Pod mới OOMKilled dù HPA memory đã bật | Memory limit quá thấp, spike/leak hoặc HPA không kịp | Container lastState, OOM, memory metrics |
| Scale-out làm CPU toàn cluster tăng mà latency không tốt | Công việc cố định per replica, sidecar/background load, dependency bottleneck | Per-container usage, traffic/RPS/queue |
| Metric CPU đo sidecar thay vì app | HPA pod-level Resource metric cộng usage các container | Pod container usage, `ContainerResource` nếu hỗ trợ |
| CPU metric hoạt động, memory metric lỗi | Requests/metrics memory thiếu; một metric lỗi ảnh hưởng scale decision | `currentMetrics`, Conditions, Events |
| Replicas tự nhảy giữa các giá trị | Hai HPA hoặc GitOps/operator tranh chấp, tolerance/behavior chưa hợp lý | HPA targets, Deployment managed fields, rollout timeline |
| `kubectl top` không ra dữ liệu sau khi tạo Pod | Metrics sample chưa có hoặc Metrics API lỗi | Đợi sampling, xem metrics-server/controller |
| HPA tăng replicas nhưng Service không thêm endpoint | Pod chưa Ready, selector sai hoặc startup lâu | Deployment/Pod/EndpointSlice/readiness |

### 10.4. Những cách “sửa nhanh” không nên dùng

- Không xóa và cài lại Metrics Server toàn cluster khi chưa có bằng chứng.
- Không hạ `requests.cpu` xuống `1m` để làm utilization cao hơn rồi gọi đó là autoscaling đúng.
- Không nâng `limits.memory` vô hạn hoặc xóa memory limit để che OOM mà không hiểu workload.
- Không tạo thêm một HPA độc lập để scale memory cùng Deployment đã có CPU HPA.
- Không sửa replicas trực tiếp liên tục khi HPA đang sở hữu Scale subresource.
- Không tăng `maxReplicas` quá mức làm vượt budget/resource quota/khả năng backend.
- Không tắt readiness/health probe chỉ để Pod được coi là Ready và làm metrics đẹp.
- Không coi một biểu đồ CPU bình quân là bằng chứng đáp ứng SLO; phải kiểm tra request latency, error rate, throughput và capacity.

## 11. Thiết kế autoscaling đáng tin cậy trong môi trường vận hành

### 11.1. Đặt requests dựa trên đo đạc

Một quy trình hợp lý:

1. Đo CPU/memory của Pod qua các trạng thái idle, traffic thường, peak, startup và batch.
2. Phân biệt CPU dùng cho request processing với CPU sidecar, logging, metrics và garbage collection.
3. Chọn request giúp scheduler đặt Pod an toàn mà không tạo quá nhiều Pod cạnh tranh trên cùng node.
4. Chọn limit theo chính sách nền tảng và đặc tính throttling/OOM của ứng dụng.
5. Chọn HPA target theo **mối quan hệ giữa usage và năng lực phục vụ**, không chỉ theo một tỷ lệ quen thuộc.
6. Thử tải ở staging có Metrics Server, CNI và node capacity tương đương.
7. Theo dõi số replica thực, Pending/Ready, error rate/latency và ngân sách trước khi rollout production.

### 11.2. Tính công suất ở góc nhìn cluster

Ví dụ Deployment có `requests.cpu: 200m` và `maxReplicas: 20`. Nếu đạt 20 replicas, scheduler phải tính khoảng **4 CPU core được request** cho những container app đó, chưa kể sidecars và workload khác:

\[
20 \times 200m = 4000m = 4\ \text{CPU}.
\]

Nếu mỗi Pod có memory request `512Mi`, tổng memory request cho 20 Pod là:

\[
20\times512Mi = 10240Mi = 10Gi.
\]

Đây là tổng **resource requests**, không phải usage thật, không bao gồm daemon overhead hoặc phần dự phòng node. Nếu cluster chỉ có chỗ cho 10 Pod, HPA có thể đặt desired replicas = 20 nhưng 10 Pod còn lại Pending. Khi đó cần capacity planning hoặc node autoscaling phù hợp, không chỉ tuning HPA target.

### 11.3. Kết hợp HPA và VPA phải có chủ đích

Vertical Pod Autoscaler (VPA) có thể khuyến nghị/thay đổi requests. Khi HPA dùng `Resource/Utilization`, việc thay đổi request làm **mẫu số** biến đổi, có thể khiến hai controller tác động qua lại nếu cùng tối ưu CPU/memory.

Không bật VPA tự động thay CPU/memory requests và HPA utilization trên cùng workload mà chưa đánh giá chính sách, phiên bản và khuyến cáo của nền tảng. Một số kiến trúc dùng HPA theo custom/external metrics thay vì cùng resource khi VPA tự chỉnh request. Nếu dùng VPA để gợi ý `requests` thay vì tự cập nhật, review thay đổi trước khi triển khai.

### 11.4. HPA khác Cluster Autoscaler và KEDA

| Thành phần | Nó quyết định điều gì? | Metric/điều kiện thường dùng |
| --- | --- | --- |
| **HPA** | Tăng/giảm **số Pod replica** của workload | CPU/memory, custom/external metrics theo adapter |
| **VPA** | Khuyến nghị hoặc điều chỉnh **requests/limits** theo cấu hình | Lịch sử/ước tính nhu cầu container |
| **Cluster Autoscaler / node autoscaler** | Tăng/giảm **capacity node** theo khả năng scheduling, triển khai | Pod Pending, node groups, capacity/policy |
| **KEDA** | Event-driven scaling cho workload theo nguồn sự kiện, thường phối hợp cơ chế HPA | Queue depth, message lag, event sources |

Một HPA CPU được cấu hình đúng vẫn có thể bị giới hạn bởi thiếu node, quota, tốc độ start hoặc phụ thuộc database. HPA là **một tầng điều khiển**, không thay thế capacity planning và load testing.

### 11.5. CPU vs memory: chọn metric theo đặc tính thực

| Workload | CPU utilization | Memory utilization | Chú ý bổ sung |
| --- | --- | --- | --- |
| Stateless HTTP CPU-bound | Thường là tín hiệu hữu ích nếu traffic chia đều | Có thể dùng kiểm soát bổ sung | Quan sát latency, connection pool, CPU throttling |
| Java service có heap/cache lớn | Hữu ích nếu CPU phản ánh load | Có thể khó giảm sau khi traffic giảm | JVM heap, GC, working set, OOM và warm-up |
| Queue consumer | CPU có thể phản ánh công việc, nhưng không luôn | Thường không phải metric chính | Queue lag/depth, tốc độ xử lý, concurrency |
| Image/video batch | CPU có thể cao ở mọi Pod độc lập | Tùy memory mỗi job | Job concurrency, quota, node resources |
| Memory leak | CPU không phản ánh leak | Scale có thể che tạm, không chữa leak | Sửa leak và giữ OOM/alerts |
| GPU inference | CPU có thể thấp dù GPU bận | Memory chưa đủ đại diện | GPU/device metrics và request rate |

Với mọi trường hợp, chỉ scale khi **thêm replica thực sự làm tăng thông lượng hoặc giảm latency**. Một service bị khóa bởi database duy nhất sẽ không nhất thiết tốt hơn khi tăng Pod.

## 12. Câu hỏi tự kiểm tra

1. **HPA CPU `averageUtilization: 60` có nghĩa CPU node đạt 60% không?** Không. Đây là CPU usage so với **CPU requests** của workload được đo.
2. **CPU request 100m, usage 90m: HPA CPU utilization bao nhiêu?** 90%.
3. **CPU request 100m, limit 500m, usage 250m: utilization bao nhiêu?** 250%, không phải 50%.
4. **Memory request 256Mi, usage 192Mi: utilization bao nhiêu?** 75%.
5. **Target CPU 60%, 3 replicas, current utilization 90%: công thức đơn giản đề xuất bao nhiêu replicas?** `ceil(3*90/60)=5`, trước min/max/behavior.
6. **Thay CPU request 100m → 200m, usage giữ 100m: utilization đổi thế nào?** Từ 100% xuống 50%.
7. **Có thể có CPU utilization trên 100% không?** Có, khi usage vượt requests.
8. **`AverageValue: 80m` dùng request làm mẫu số không?** Không, target này đo CPU usage tuyệt đối bình quân mỗi Pod.
9. **Thiếu CPU request có thể ảnh hưởng HPA CPU `Utilization` không?** Có; controller có thể không tính được tỷ lệ.
10. **`limits.cpu` có được dùng làm mẫu số CPU utilization không?** Không; limit giới hạn runtime qua throttling.
11. **Vì sao memory HPA đôi khi không scale-down dù traffic giảm?** Memory heap/cache/working set có thể vẫn cao, cộng với stabilization window.
12. **Memory HPA có tự chữa memory leak không?** Không; thêm replica có thể tăng tổng usage.
13. **Hai HPA CPU và memory cùng điều khiển một Deployment có an toàn không?** Không nên; ghép metrics trong **một HPA**.
14. **Hai metric trong cùng HPA đề xuất 3 và 5 replicas: thường chọn gì?** Đề xuất lớn nhất là 5 trước các giới hạn/chính sách.
15. **HPA `maxReplicas: 4` có bảo đảm luôn có bốn Pod Ready khi cần không?** Không; scheduler, quota, image, readiness và node capacity có thể chặn.
16. **`kubectl top` chưa có metric cho Pod mới có phải luôn Metrics Server hỏng không?** Không; có thể chưa đủ thời gian lấy mẫu hoặc Pod chưa Ready.
17. **HPA vừa giảm CPU usage nhưng không scale-down ngay: nên kiểm tra gì?** Stabilization window, tolerance, missing metrics, conditions và `behavior`.
18. **Đổi `requests.memory` có thể làm memory utilization đổi ngay cả khi usage không đổi không?** Có.
19. **Một sidecar dùng nhiều CPU có thể ảnh hưởng HPA `Resource` không?** Có, vì metric pod-level tính usage các container liên quan.
20. **`ContainerResource` khác `Resource` ở đâu?** Có thể nhắm metric một container được chỉ tên thay vì tổng metric Pod; cần API/controller hỗ trợ.
21. **Khi HPA scale nhưng Pod Pending, nên chỉ tăng maxReplicas?** Không. Cần xem scheduler, quota, node capacity và các autoscaler tầng node nếu có.
22. **Cách nào đo HPA hoạt động đúng hơn số replicas?** Theo dõi throughput, latency, error rate, readiness, usage, Pending và ngân sách.
23. **Tại sao CPU-bound loop trong lab có thể khiến HPA chạm maxReplicas?** Mỗi Pod mới tạo thêm CPU background cố định; scale không làm giảm usage per-Pod.
24. **Có nên hạ request xuống 1m để “kích hoạt HPA” không?** Không; làm méo tín hiệu và ảnh hưởng scheduling/capacity.

## 13. Checklist vận hành và tổng kết

### 13.1. Checklist trước khi triển khai HPA Resource

| Câu hỏi | Tiêu chí PASS |
| --- | --- |
| Scale target đúng chưa? | `scaleTargetRef` trỏ đúng Deployment/Scale subresource, namespace chính xác |
| Metric có sẵn chưa? | Metrics API hoạt động; `kubectl top` có usage hợp lệ |
| Requests đã khai báo chưa? | Tất cả container liên quan có CPU/memory request phù hợp với metric Utilization |
| Target type đúng chưa? | Hiểu `Utilization` so với request, `AverageValue` là usage tuyệt đối |
| Limits hợp lý chưa? | CPU throttling và memory OOM đã được đánh giá riêng |
| Có nhiều metric không? | Trong **một HPA**, hiểu max recommendation và hành vi metric lỗi |
| Replica bounds đúng chưa? | `minReplicas/maxReplicas` phù hợp availability và quota/budget |
| Node capacity có đủ? | Scheduler có thể đặt max replicas hoặc node autoscaler có chính sách phù hợp |
| Readiness/startup phù hợp? | Pod mới sớm Ready, tránh traffic tới Pod chưa phục vụ được |
| Có tranh chấp field không? | Không có HPA khác/GitOps ép replicas hoặc VPA thay request ngoài kế hoạch |
| Test đúng workload chưa? | Load test cho thấy thêm replicas thật sự tăng năng lực phục vụ |
| Có rollback/observability? | Theo dõi HPA Events, metrics, latency, error rate, chi phí và source-of-truth |

### 13.2. Checklist khi HPA không đạt mục tiêu

| Triệu chứng | Kiểm tra đầu tiên |
| --- | --- |
| `<unknown>` metric | Metrics API, requests, Events/conditions và Pod readiness |
| HPA không scale-out | Ratio so với target, tolerance, min/max và thiếu metrics |
| HPA không scale-down | Stabilization, memory cache/heap, missing metrics, multi-metric |
| Scale quá mạnh | Requests quá thấp, workload CPU nền, target/behavior/maxReplica |
| Pod mới Pending | ResourceQuota, scheduler, node autoscaler/taints/requests |
| OOMKilled dù HPA đã bật | Memory limit, workload spikes, heap/leak, speed of scale |
| Service không tăng capacity | Pod Ready, Service selector, EndpointSlice, startup latency |
| Cost tăng nhưng SLO không tốt | Dependency bottleneck, queue, per-Pod fixed cost, load test |

### Ghi nhớ

- **CPU/memory HPA `Utilization` luôn liên hệ với `requests`**, không phải `limits` hay % tài nguyên node.
- **`averageUtilization` là phần trăm**, còn **`AverageValue` là usage tuyệt đối** bình quân mỗi Pod.
- **Không có request phù hợp, HPA Utilization có thể không tính được metric**; hãy đọc Pod resources thực tế sau admission.
- **CPU thường thay đổi theo traffic rõ hơn memory**, trong khi cache/heap/leak có thể khiến memory HPA scale không hiệu quả.
- **HPA điều chỉnh replica, không chỉnh CPU/memory requests/limits**, và không tự thêm node để cứu Pod Pending.
- **Tính replica theo tỷ lệ là mô hình cơ bản**; kết quả thật chịu tolerance, Pod readiness, missing metrics, multiple metrics, stabilization, policies và min/max.
- **Đo thành công bằng SLO và khả năng phục vụ**, không chỉ bằng số Pod đang Running.
- **Lab chỉ dùng namespace cô lập, Metrics Server sẵn có và giới hạn CPU nhỏ**; không thay controller/metrics stack toàn cluster chỉ để chạy bài.

Khi cấu hình autoscaling trong Kubernetes, hãy bắt đầu từ **requests được đo đạc đúng**, sau đó chọn **metric phản ánh khả năng phục vụ** và target phù hợp. Chỉ khi hiểu rõ quan hệ giữa **usage, requests, giới hạn runtime, số replica và node capacity**, bạn mới có thể giải thích được vì sao HPA scale lên, scale xuống hoặc giữ nguyên—và liệu quyết định đó có thật sự giúp ứng dụng vận hành ổn định hay không.
