# Tôn trọng tài nguyên đã cam kết khi quyết định đặt workload

Kubernetes scheduler quyết định đặt Pod lên node nào bằng cách kiểm tra tài nguyên mà Pod yêu cầu và tài nguyên còn có thể phân bổ trên từng node. Thông tin quan trọng nhất trong quyết định này là **resources.requests**. Scheduler cộng các request đã được phân bổ trên node, so sánh với phần tài nguyên **allocatable**, rồi loại các node không đáp ứng điều kiện. Sau đó scheduler chấm điểm các node còn lại và chọn node phù hợp.

Cần phân biệt request với mức sử dụng thực tế và với giới hạn **resources.limits**. Request là lượng tài nguyên scheduler dùng để tính khả năng nhận thêm workload; nó không phải cam kết rằng một lượng CPU hoặc bộ nhớ vật lý luôn được dành riêng độc quyền cho Pod. Limits kiểm soát mức sử dụng của container khi chạy, còn scheduler không dùng CPU/memory limit để tính khả năng đặt Pod theo cách dùng request.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, hiểu cách scheduler tôn trọng request giúp người học thiết kế workload vừa đủ tài nguyên, giải thích vì sao Pod Pending dù node có vẻ nhàn rỗi, và dự đoán tác động của quota, autoscaling, QoS cùng tình trạng quá tải trên cluster.

## 1. Scheduler nhìn vào tài nguyên nào?

Một node có tổng tài nguyên phần cứng gọi là **capacity**. Tuy nhiên, không phải toàn bộ capacity đều có thể cấp cho Pod. Kubernetes công bố lượng tài nguyên có thể phân bổ cho workload qua **status.allocatable** của node.

Allocatable thường thấp hơn capacity vì node cần giữ lại tài nguyên cho hệ điều hành, kubelet, container runtime và các thành phần hệ thống. Cấu hình như kubeReserved, systemReserved và evictionHard có thể ảnh hưởng đến phần tài nguyên được dành cho hoạt động của node.

~~~mermaid
flowchart TD
    A["Node Capacity"] --> B["Trừ phần dành cho hệ điều hành và Kubernetes"]
    B --> C["Node Allocatable"]
    C --> D["Trừ tổng requests của Pod đã được đặt"]
    D --> E["Phần còn có thể phân bổ"]
    E --> F["So sánh với request của Pod mới"]
    F --> G["Node đủ điều kiện hoặc bị loại"]
~~~

Scheduler quan tâm đến lượng tài nguyên đã được request bởi các Pod đang được tính trên node, không chỉ nhìn CPU hoặc memory đang dùng tại thời điểm truy vấn. Đây là chủ ý: workload có thể tăng tải đột ngột sau khi được đặt. Nếu scheduler chỉ nhìn mức sử dụng tức thời, nhiều Pod có thể cùng được xếp vào node vì lúc lập lịch chúng đang nhàn rỗi, sau đó đồng thời tăng tải và gây thiếu tài nguyên.

Ví dụ một node có:

- CPU capacity: 8 vCPU.
- CPU allocatable: 7.5 vCPU.
- Tổng CPU requests của Pod đã đặt: 5.5 vCPU.
- CPU còn có thể phân bổ theo scheduler: 2 vCPU.

Một Pod mới yêu cầu 1.5 vCPU có thể vượt qua kiểm tra CPU của node đó. Một Pod yêu cầu 2.5 vCPU sẽ không vừa, dù lệnh đo CPU tại thời điểm đó cho thấy các Pod hiện tại chỉ đang dùng tổng cộng 2 vCPU.

### 1.1. Allocatable khác capacity và usage

| Khái niệm | Ý nghĩa | Dùng để làm gì? |
|---|---|---|
| Capacity | Tổng tài nguyên node báo cáo, ví dụ CPU, memory, ephemeral storage và số lượng thiết bị. | Cho biết quy mô tài nguyên của node. |
| Allocatable | Phần tài nguyên có thể phân bổ cho Pod sau khi tính phần dành cho hệ thống và chính sách node. | Là giới hạn cơ sở để scheduler kiểm tra request. |
| Requested | Tổng lượng tài nguyên được Pod khai báo yêu cầu và scheduler tính cho node. | Thể hiện ngân sách tài nguyên đã được workload đăng ký. |
| Actual usage | Tài nguyên đang được tiến trình sử dụng tại thời điểm đo. | Hữu ích cho monitoring, capacity planning và điều tra hiệu năng. |
| Limit | Mức sử dụng tối đa được cấu hình cho container đối với tài nguyên hỗ trợ limit. | Kiểm soát hành vi khi container chạy. |

Allocatable không phải lời hứa rằng node luôn còn đúng lượng CPU hoặc memory trống. Node vẫn có thể chịu áp lực do kernel, tiến trình hệ thống, page cache, daemon hoặc workload sử dụng vượt request. Request là cơ sở cho quyết định lập lịch; theo dõi usage và node pressure vẫn cần thiết trong vận hành.

## 2. Requests là ngân sách để scheduler tính khả năng đặt Pod

### 2.1. Khai báo requests

Một container có thể khai báo CPU, memory và ephemeral storage request:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-api
spec:
  containers:
    - name: api
      image: registry.example.com/report-api:1.2.0
      resources:
        requests:
          cpu: "500m"
          memory: "512Mi"
          ephemeral-storage: "1Gi"
~~~

Các đơn vị thường gặp:

| Tài nguyên | Ví dụ | Cách hiểu |
|---|---|---|
| CPU | 1 | Một CPU logic theo đơn vị Kubernetes (thường tương đương một vCPU hoặc core). |
| CPU | 500m | Nửa CPU; m là milliCPU, 1000m = 1 CPU. |
| Memory | 512Mi | 512 mebibyte, dựa trên lũy thừa của 1024 byte. |
| Memory | 1Gi | 1 gibibyte, bằng 1024 Mi. |
| Ephemeral storage | 2Gi | Ngân sách lưu trữ tạm trên node cho container writable layer, log và emptyDir thuộc phạm vi đo lường của kubelet. |

Request phải phản ánh nhu cầu tài nguyên hợp lý của ứng dụng. Nếu khai báo quá thấp, scheduler có thể đặt quá nhiều workload lên node so với nhu cầu thực tế khi tải tăng. Nếu khai báo quá cao, cluster có thể từ chối đặt Pod dù tài nguyên vật lý vẫn còn, khiến node bị phân bổ kém hiệu quả và workload ở Pending.

### 2.2. Pod nhiều container

Một Pod có thể chứa container chính và sidecar. Với các container chạy đồng thời thông thường, request của Pod được tính bằng tổng request của các container cho từng loại tài nguyên.

Ví dụ:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-with-sidecar
spec:
  containers:
    - name: api
      image: example/api:1.0
      resources:
        requests:
          cpu: "500m"
          memory: "512Mi"
    - name: proxy
      image: example/proxy:2.0
      resources:
        requests:
          cpu: "200m"
          memory: "128Mi"
~~~

Pod này cần được tính với request CPU 700m và memory 640Mi, trước khi tính các yếu tố bổ sung như Pod overhead. Vì vậy, một sidecar nhỏ cũng làm tăng ngân sách tài nguyên của mỗi replica. Khi workload có nhiều replica, phần request tăng thêm được nhân theo số Pod.

Đối với init container thông thường không chạy đồng thời với container ứng dụng, Kubernetes tính effective request theo quy tắc riêng: so sánh tổng request của các container ứng dụng với request lớn nhất của init container cho từng loại tài nguyên, rồi cộng Pod overhead nếu có. Các restartable init container (native sidecar) có quy tắc tính khác vì chúng có thể tiếp tục chạy cùng container ứng dụng. Khi workload dùng các tính năng này, nên kiểm tra tài liệu phiên bản Kubernetes đang vận hành thay vì tự cộng mọi container theo một công thức đơn giản.

### 2.3. Những loại tài nguyên ngoài CPU và memory

Scheduler có thể xét nhiều loại tài nguyên, tùy node và cấu hình cluster:

- CPU và memory.
- Ephemeral storage.
- Số lượng Pod tối đa trên node.
- Extended resources như GPU hoặc thiết bị chuyên dụng được device plugin công bố.
- Các ràng buộc khác như node selector, affinity, taints/tolerations và topology spread.

Ví dụ, một Pod yêu cầu 1 GPU không thể được đặt trên node không công bố GPU khả dụng, kể cả khi CPU và memory còn nhiều. Tương tự, Pod có thể bị loại khỏi node do ràng buộc vùng, nhãn node hoặc taint dù tài nguyên tính toán đủ.

## 3. Requests và limits có vai trò khác nhau

Requests và limits thường được khai báo cạnh nhau nhưng phục vụ hai giai đoạn khác nhau.

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
~~~

- **Request** giúp scheduler quyết định Pod có thể được đặt lên node hay không. Nó cũng tham gia vào một số cơ chế runtime và tính toán autoscaling.
- **Limit** giới hạn mức sử dụng của container khi chạy. Limit không làm tăng hoặc giảm ngân sách request mà scheduler dùng để kiểm tra node fit.

### 3.1. CPU request và CPU limit

CPU là tài nguyên có thể chia sẻ và bị điều tiết:

- CPU request ảnh hưởng đến cách scheduler tính chỗ đặt Pod và mức CPU tương đối mà container được phân bổ khi tranh chấp CPU.
- CPU limit đặt mức trần sử dụng CPU; container có thể bị throttling khi vượt mức này trong khoảng thời gian điều khiển của kernel.
- CPU limit quá thấp có thể làm tăng latency dù node vẫn còn CPU chưa sử dụng.

Ví dụ, container request 500m và limit 1 CPU được scheduler tính theo request 500m. Khi chạy, container có thể sử dụng cao hơn 500m nếu có năng lực và không vượt limit 1 CPU.

### 3.2. Memory request và memory limit

Memory có cách thực thi khác CPU:

- Memory request được scheduler dùng để tính khả năng đặt Pod.
- Memory limit được áp dụng thông qua cơ chế giới hạn bộ nhớ của kernel/cgroup.
- Khi container vượt memory limit, tiến trình trong container có thể bị OOMKilled.
- Nếu node thiếu memory, kubelet có thể phải evict Pod dựa trên chính sách và các yếu tố như priority, mức sử dụng so với request và QoS.

Memory không được throttling như CPU. Vì vậy, không nên xem memory limit như một ngưỡng có thể vượt qua tạm thời vô hại.

### 3.3. Điều gì xảy ra nếu chỉ đặt limit?

Nếu một container đặt limit nhưng không đặt request tương ứng, Kubernetes có thể tự gán request bằng limit cho tài nguyên đó nếu không có giá trị mặc định khác áp dụng. LimitRange admission cũng có thể điền request/limit mặc định cho Pod.

Nếu không có request, limit hay giá trị mặc định nào được áp dụng, request hiệu dụng có thể là 0 cho tài nguyên đó. Điều này khiến scheduler tính thiếu ngân sách so với nhu cầu thực tế, vì vậy cần hiểu rõ defaulting của cluster và kiểm tra Pod spec sau admission.

Không nên dựa vào việc Kubernetes tự điền request bằng limit như một cách quản lý tài nguyên chung cho mọi workload. Hãy khai báo request rõ ràng để việc lập lịch và autoscaling có cơ sở nhất quán.

## 4. Scheduler quyết định node theo hai giai đoạn

Quá trình scheduling thường gồm một vòng chọn node chưa được gán cho Pod.

~~~mermaid
flowchart TD
    A["Pod ở trạng thái Pending, chưa được gán node"] --> B["Filter: loại node không đáp ứng"]
    B --> C{"Có node phù hợp?"}
    C -->|"Không"| D["Pod tiếp tục Pending và phát sinh sự kiện"]
    C -->|"Có"| E["Score: chấm điểm node còn lại"]
    E --> F["Chọn node có điểm phù hợp"]
    F --> G["Bind Pod vào node"]
    G --> H["Kubelet khởi chạy container"]
~~~

### 4.1. Filter: kiểm tra node có đáp ứng không

Scheduler loại node không đáp ứng các điều kiện bắt buộc. Những kiểm tra thường gặp gồm:

- Đủ allocatable CPU, memory và các tài nguyên được request.
- Đủ số slot Pod trên node.
- Node đáp ứng nodeSelector hoặc node affinity.
- Taints trên node được Pod toleration phù hợp.
- Pod affinity/anti-affinity và topology spread cho phép vị trí đó.
- Volume có thể được gắn hoặc đáp ứng ràng buộc topology của storage.
- Các plugin scheduling và policy đang bật không loại node.

Một node có đủ CPU nhưng không đủ memory vẫn bị loại. Một node có đủ cả CPU và memory nhưng không có GPU mà Pod yêu cầu cũng bị loại.

### 4.2. Score: chọn node tốt nhất trong số node hợp lệ

Nếu còn nhiều node qua được Filter, scheduler dùng các plugin scoring để xếp hạng. Tùy cấu hình và phiên bản, các tiêu chí có thể cân bằng mức sử dụng tài nguyên, ưu tiên phân tán hoặc gom workload, đáp ứng topology và các chính sách khác.

Scoring không biến một node không đủ tài nguyên thành node hợp lệ. Nó chỉ chọn trong tập node đã vượt qua bước Filter. Vì vậy, nếu mọi node đều bị loại do thiếu request capacity, scheduler không thể “chọn node ít xấu nhất” để bỏ qua request.

### 4.3. Binding và trạng thái sau scheduling

Khi chọn được node, scheduler bind Pod vào node bằng cách cập nhật đối tượng qua Kubernetes API. Kubelet trên node đó tiếp nhận Pod và khởi tạo sandbox, network, volume và container theo cấu hình.

Được gán node chưa đồng nghĩa container đã chạy hoặc Pod đã Ready. Pod có thể chuyển qua các trạng thái như ContainerCreating, ImagePullBackOff, CrashLoopBackOff hoặc không vượt qua readiness probe. Scheduling giải quyết việc chọn nơi chạy; kubelet và ứng dụng còn phải hoàn thành các bước khởi động.

## 5. Ví dụ tính request và xác định node phù hợp

Giả sử cluster có hai node:

| Tài nguyên | node-a | node-b |
|---|---:|---:|
| CPU allocatable | 4 CPU | 8 CPU |
| CPU requests đã phân bổ | 3 CPU | 5 CPU |
| CPU còn theo scheduler | 1 CPU | 3 CPU |
| Memory allocatable | 16Gi | 32Gi |
| Memory requests đã phân bổ | 12Gi | 20Gi |
| Memory còn theo scheduler | 4Gi | 12Gi |

Một Pod mới yêu cầu:

~~~yaml
resources:
  requests:
    cpu: "1500m"
    memory: "6Gi"
  limits:
    cpu: "2"
    memory: "8Gi"
~~~

- node-a còn 1 CPU và 4Gi memory nên bị loại: thiếu cả CPU lẫn memory.
- node-b còn 3 CPU và 12Gi memory nên vượt qua kiểm tra tài nguyên cơ bản.
- Scheduler vẫn phải kiểm tra affinity, taints/tolerations, topology, storage và các điều kiện khác trước khi bind.

Giả sử CPU usage thực tế trên node-a chỉ là 1 CPU và memory usage là 7Gi. Những số liệu usage thấp này không làm thay đổi kết quả request fit của ví dụ. Scheduler vẫn thấy node-a chỉ còn 1 CPU và 4Gi theo ngân sách request.

### 5.1. Khi sidecar làm Pod không còn vừa node

Giả sử ứng dụng chính request 700m CPU và 1Gi memory. Nếu thêm sidecar request 500m CPU và 512Mi memory, request hiệu dụng của hai container chạy đồng thời tăng thành 1.2 CPU và 1.5Gi memory, chưa kể overhead.

Nếu có 10 replica, sidecar làm tổng CPU request của workload tăng thêm 5 CPU và memory tăng thêm 5Gi so với cấu hình chỉ có ứng dụng chính. Một thay đổi tưởng nhỏ ở mỗi Pod có thể khiến rollout hoặc autoscaling không còn đủ chỗ trên cluster.

## 6. Vì sao Pod Pending dù nhìn node vẫn còn tài nguyên?

Pod ở Pending không nhất thiết do scheduler gặp lỗi. Một nguyên nhân phổ biến là không có node nào đáp ứng đồng thời toàn bộ request và ràng buộc của Pod.

Các trường hợp thường gặp:

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Insufficient cpu | Tổng CPU requests trên node đã gần allocatable hoặc request Pod mới quá lớn. | So sánh requests, allocatable và Pod đã đặt trên từng node. |
| Insufficient memory | Ngân sách memory requests không còn đủ. | Kiểm tra memory request, node allocatable và sidecar/init container. |
| Insufficient ephemeral-storage | Request lưu trữ tạm vượt phần allocatable còn lại. | Kiểm tra ephemeral-storage request, node disk và cấu hình eviction. |
| Too many pods | Node đã đạt giới hạn số Pod hoặc CNI có giới hạn riêng. | Kiểm tra số Pod, maxPods và cấu hình mạng node. |
| Untolerated taint | Pod không có toleration phù hợp với node. | Xem taints của node và tolerations của Pod. |
| Node affinity/selector mismatch | Không node nào có label đáp ứng điều kiện. | Kiểm tra nodeSelector, affinity và label thực tế. |
| Volume node affinity conflict | PV hoặc storage topology không tương thích với node được xét. | Kiểm tra PV, StorageClass, zone và CSI events. |
| Quota exceeded | Admission từ chối tạo Pod do ResourceQuota. | Kiểm tra quota và sự kiện của workload/namespace. |

Có một khác biệt quan trọng: ResourceQuota thường được thực thi khi tạo hoặc cập nhật đối tượng trong namespace thông qua admission, trước khi scheduler nhận Pod để lập lịch. Nếu quota vượt ngưỡng, request tạo Pod có thể bị từ chối thay vì tạo ra Pod Pending do scheduler. LimitRange có thể áp dụng default hoặc min/max cho request và limit. Vì thế, hãy kiểm tra cả lỗi khi tạo đối tượng lẫn sự kiện scheduling.

Lệnh chẩn đoán:

~~~bash
kubectl describe pod <pod-name> -n production
kubectl get events -n production --sort-by=.lastTimestamp
kubectl describe node <node-name>
kubectl get nodes -o wide
kubectl get pods -A -o wide
~~~

Trong phần Events của Pod, tìm thông điệp từ scheduler như **FailedScheduling** và nội dung nguyên nhân. Thông điệp thường cho biết bao nhiêu node bị loại vì thiếu CPU, memory, taint hoặc ràng buộc khác.

## 7. Requests ảnh hưởng đến QoS và khả năng sống sót khi node thiếu tài nguyên

Kubernetes phân loại Pod vào các QoS class dựa trên request và limit CPU/memory của các container trong Pod.

| QoS class | Điều kiện cơ bản | Ý nghĩa vận hành |
|---|---|---|
| Guaranteed | Mọi container có CPU và memory request/limit, và request bằng limit cho từng tài nguyên. | Có mức khai báo rõ ràng, thường được ưu tiên hơn trong một số tình huống eviction so với BestEffort/Burstable. |
| Burstable | Không thỏa Guaranteed nhưng ít nhất một container có request hoặc limit CPU/memory. | Có request làm cơ sở, nhưng cấu hình có thể cho phép sử dụng vượt request đến limit. |
| BestEffort | Không container nào khai báo request hoặc limit CPU/memory. | Không có ngân sách CPU/memory khai báo; dễ bị ảnh hưởng khi node chịu áp lực tài nguyên. |

QoS class không phải thứ tự tuyệt đối duy nhất quyết định Pod bị evict. Khi node thiếu tài nguyên, kubelet còn xét Pod priority, mức sử dụng so với request và các yếu tố liên quan. Một Pod Burstable sử dụng vượt request nhiều có thể bị xem xét trước Pod cùng class sử dụng gần request hơn.

Requests giúp scheduler tránh đặt quá nhiều workload theo ngân sách đã khai báo, nhưng không ngăn ứng dụng sử dụng vượt request. Ví dụ, một Pod request 500Mi và limit 2Gi có thể sử dụng gần 2Gi nếu node cho phép. Nếu nhiều Pod cùng tăng memory, node có thể rơi vào MemoryPressure và kubelet phải evict một số Pod.

Đối với CPU, container có thể dùng vượt request khi CPU nhàn rỗi, nhưng khi node tranh chấp tài nguyên, request ảnh hưởng đến phần CPU tương đối được chia sẻ. Với memory, vượt request không bị throttling; memory limit và cơ chế eviction mới quyết định điều gì xảy ra khi thiếu bộ nhớ.

## 8. Quota, default và chính sách namespace

Scheduler không phải thành phần duy nhất ảnh hưởng đến việc một workload được nhận vào cluster.

### 8.1. LimitRange

LimitRange có thể áp dụng giá trị mặc định và kiểm soát min/max cho request và limit trong namespace. Ví dụ, nếu người dùng quên khai báo request, admission có thể điền giá trị mặc định theo chính sách namespace.

Điều này giúp ngăn workload không khai báo tài nguyên hoặc yêu cầu vượt quá mức cho phép. Tuy nhiên, default request quá cao có thể khiến Pod khó được lập lịch; default quá thấp làm ngân sách cluster không phản ánh đúng nhu cầu.

### 8.2. ResourceQuota

ResourceQuota giới hạn tổng lượng tài nguyên được yêu cầu hoặc sử dụng trong namespace, ví dụ tổng CPU/memory requests và limits hoặc số lượng Pod. Một Pod có thể vừa về mặt node nhưng không tạo được do namespace đã chạm quota.

Ví dụ:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-compute
  namespace: production
spec:
  hard:
    requests.cpu: "20"
    requests.memory: "40Gi"
    limits.cpu: "40"
    limits.memory: "80Gi"
    pods: "50"
~~~

Quota là giới hạn ở phạm vi namespace; allocatable và requests là cơ sở lập lịch trên từng node. Hai kiểm tra này độc lập: quota còn dư không bảo đảm có node phù hợp, và node còn tài nguyên không bảo đảm namespace còn quota.

Có thể kiểm tra:

~~~bash
kubectl describe resourcequota -n production
kubectl describe limitrange -n production
~~~

## 9. Mối liên hệ giữa requests, HPA và Cluster Autoscaler

Requests còn ảnh hưởng đến autoscaling.

HorizontalPodAutoscaler (HPA) có thể dùng CPU utilization để điều chỉnh số replica. Với metric CPU utilization dạng phần trăm request, request là mẫu số để tính mức sử dụng. Nếu container không có CPU request phù hợp, HPA có thể không tính được utilization cho metric đó hoặc không đưa ra quyết định như mong đợi.

Khi HPA tăng replica, tổng CPU/memory requests của workload tăng theo. Nếu cluster không có node đủ allocatable, Pod mới sẽ Pending. Cluster Autoscaler (nếu được cài đặt và cấu hình) có thể thêm node khi có Pod không thể lập lịch và việc thêm node được đánh giá là giúp Pod có chỗ chạy. Autoscaler không thể giải quyết mọi trường hợp Pending: node mới cũng không giúp nếu Pod có affinity không phù hợp, quota namespace đã hết, request vượt kích thước node tối đa hoặc cấu hình storage/policy không cho phép.

Ví dụ, một API có 3 replica, mỗi Pod request 500m CPU và 512Mi memory. Tổng request là 1.5 CPU và 1.5Gi memory. Nếu HPA tăng lên 8 replica, tổng request tăng thành 4 CPU và 4Gi memory, chưa kể sidecar, init container và overhead. Kế hoạch capacity phải tính theo số replica tối đa dự kiến, không chỉ số replica ban đầu.

### 9.1. Chọn request dựa trên số liệu

Một cách tiếp cận thực tế:

1. Đo CPU và memory của workload qua các chu kỳ tải đại diện.
2. Xác định baseline, mức sử dụng ở giờ cao điểm và biến động khi xử lý burst.
3. Đặt CPU request đủ để scheduler phân bổ workload và HPA có mẫu số hợp lý.
4. Đặt memory request phản ánh nhu cầu ổn định, có xét đến heap, native memory và cache.
5. Đặt limits theo chính sách và hành vi ứng dụng; tránh CPU limit quá thấp làm tăng throttling.
6. Theo dõi Pod Pending, throttling, OOMKilled, node pressure và chi phí để điều chỉnh.
7. Tính thêm sidecar, init container, daemon workload và replica tăng do HPA.

Không có một tỷ lệ request/limit tối ưu cho mọi ứng dụng. API CPU-bound, database memory-heavy, worker xử lý batch và proxy sidecar có đặc tính khác nhau. Request nên dựa trên số liệu vận hành và mục tiêu dịch vụ.

## 10. Quy trình kiểm tra trước khi đặt workload

Trước khi triển khai workload hoặc tăng replica, có thể dùng quy trình sau:

1. **Đọc request của Pod:** tính tổng theo container, init container và overhead nếu có.
2. **Xác định node allocatable:** kiểm tra CPU, memory, ephemeral storage và extended resources.
3. **Tính request đã phân bổ:** xem Pod hiện có trên node và request của chúng.
4. **Kiểm tra điều kiện ngoài tài nguyên:** affinity, taints/tolerations, topology, volume và maxPods.
5. **Kiểm tra chính sách namespace:** LimitRange, ResourceQuota và admission policy.
6. **Ước lượng tải khi scale:** nhân request mỗi Pod với số replica tối đa và tính cả sidecar.
7. **Theo dõi sau khi đặt:** kiểm tra scheduling events, container status, usage, throttling, OOM và node pressure.

Lệnh xem request của Pod và node:

~~~bash
kubectl get pods -n production -o wide
kubectl describe node <node-name>
kubectl top nodes
kubectl top pods -n production
~~~

Lưu ý: kubectl top hiển thị mức sử dụng hiện tại dựa trên Metrics API, không phải ngân sách request mà scheduler đang dùng. Hãy dùng nó để so sánh usage với request, không dùng riêng nó để kết luận node còn chỗ cho Pod mới.

## 11. Những hiểu lầm thường gặp

- **“Node CPU usage thấp thì Pod nào cũng đặt được.”** Scheduler xét requests và allocatable cùng các ràng buộc; usage thấp không làm tăng ngân sách request còn lại.
- **“Request là tài nguyên được giữ độc quyền.”** Request là ngân sách lập lịch và cơ sở cho một số cơ chế runtime; nó không bảo đảm một phần CPU/memory vật lý luôn được dành riêng.
- **“Limit quyết định Pod có vừa node không.”** Scheduler chủ yếu dùng request để kiểm tra fit; limit kiểm soát mức sử dụng khi container chạy.
- **“Có request là ứng dụng không thể vượt request.”** Container có thể dùng vượt request nếu có năng lực và không vượt limit; đặc biệt CPU có thể dùng phần nhàn rỗi.
- **“Pod Pending luôn có nghĩa cluster hết CPU.”** Pod có thể bị loại do memory, ephemeral storage, GPU, maxPods, affinity, taints, topology hoặc volume.
- **“Quota còn dư nghĩa là Pod sẽ schedule được.”** Quota namespace và tài nguyên allocatable trên từng node là hai điều kiện riêng.
- **“Thêm node luôn giải quyết Pending.”** Node mới không giải quyết được quota, ràng buộc sai, storage topology hoặc request lớn hơn năng lực node mới.
- **“HPA chỉ cần CPU usage.”** Với utilization theo phần trăm, CPU request ảnh hưởng phép tính; request thiếu hoặc không phù hợp làm autoscaling khó hoạt động đúng.

## 12. Câu hỏi tự kiểm tra

1. Vì sao scheduler dùng allocatable và tổng requests thay vì chỉ nhìn CPU/memory usage hiện tại?
2. Một Pod có hai container request lần lượt 500m và 200m CPU sẽ được tính CPU request như thế nào?
3. CPU request và CPU limit ảnh hưởng đến scheduling và runtime khác nhau ra sao?
4. Vì sao memory limit có thể dẫn đến OOMKilled, trong khi CPU limit thường dẫn đến throttling?
5. Pod có đủ request fit nhưng bị node affinity loại thì có được scheduler đặt lên node đó không?
6. ResourceQuota và node allocatable kiểm soát hai phạm vi khác nhau như thế nào?
7. Khi HPA tăng replica, tổng request của workload thay đổi ra sao và vì sao có thể xuất hiện Pod Pending?
8. Vì sao kubectl top không đủ để kết luận node còn khả năng nhận Pod mới?

Scheduler tôn trọng ngân sách tài nguyên mà workload khai báo để tránh đặt Pod vượt quá phần tài nguyên có thể phân bổ theo mô hình của cluster. Requests là cơ sở cho quyết định đó; limits kiểm soát hành vi container khi chạy; allocatable mô tả phần node có thể cấp cho Pod. Khi kết hợp các thông tin này với affinity, quota, topology, storage và số replica dự kiến, đội ngũ có thể dự đoán khả năng lập lịch, giảm Pending và vận hành cluster ổn định hơn.

