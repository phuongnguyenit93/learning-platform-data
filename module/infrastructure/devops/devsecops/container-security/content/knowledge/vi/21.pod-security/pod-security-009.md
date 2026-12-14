# Requests, limits, ResourceQuota và LimitRange

Một Pod có thể chạy ổn trên máy phát triển nhưng làm node thiếu CPU, cạn bộ nhớ hoặc chiếm hết dung lượng ghi tạm khi được triển khai vào cluster dùng chung. Kubernetes cung cấp các cơ chế **resource requests**, **resource limits**, **ResourceQuota** và **LimitRange** để lập kế hoạch tài nguyên, bảo vệ tính ổn định và phân chia năng lực giữa các namespace. Đây cũng là một phần của bảo mật container: workload cần có giới hạn phù hợp để giảm nguy cơ từ lỗi ứng dụng, vòng lặp tiêu thụ tài nguyên, noisy neighbor và một số kiểu từ chối dịch vụ ở cấp tài nguyên.

Trong mô-đun **DEVSECOPS_CONTAINER_SECURITY**, người học bảo vệ workload từ image và dependency tới runtime, danh tính, mạng, secrets, dữ liệu và ứng phó sự cố. Bài thuộc chương **Bảo vệ Pod** này tập trung vào cách khai báo và kiểm chứng ngân sách tài nguyên cho Pod/container, cũng như cách platform team áp dụng hạn mức cho namespace.

**Ba câu hỏi cần trả lời khi triển khai:**

1. Pod cần tối thiểu bao nhiêu tài nguyên để được scheduler đặt lên node? → **Requests**.
2. Một container được phép sử dụng tối đa bao nhiêu tài nguyên ở runtime? → **Limits**.
3. Một namespace/team được phép yêu cầu, giới hạn hoặc tạo bao nhiêu tài nguyên? → **ResourceQuota** và **LimitRange**.

Các cơ chế này bổ trợ nhau, không thay thế lẫn nhau. Requests/limits không phải là một cơ chế phân quyền API; quota không tự giới hạn lưu lượng mạng; LimitRange không thay thế việc thiết kế sizing và giám sát.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt requests và limits cho CPU, memory và ephemeral storage; giải thích tác động đến scheduler, cgroups, throttling, OOM kill và eviction.
2. Hiểu các đơn vị CPU, byte, Mi/Gi và cách ước lượng tài nguyên theo tải.
3. Giải thích QoS classes **Guaranteed**, **Burstable**, **BestEffort** và mối liên hệ với hành vi khi node chịu áp lực tài nguyên.
4. Viết resource requests/limits ở container/Pod, hiểu ảnh hưởng của init containers và Pod overhead.
5. Thiết kế ResourceQuota để giới hạn tổng requests/limits, storage và số lượng đối tượng trong namespace.
6. Dùng LimitRange để đặt min/max, default requests/limits và maxLimitRequestRatio; hiểu các giá trị mặc định được áp dụng lúc admission.
7. Phân biệt kiểm tra YAML, admission, quota accounting và trạng thái runtime; thực hiện lab dương/âm trong namespace riêng.
8. Theo dõi, điều tra và điều chỉnh ngân sách tài nguyên mà không tạo sự cố hoặc xóa workload của nhóm khác.

## 1. Requests và limits: hai mục đích khác nhau

### 1.1 Resource request — nhu cầu dùng cho scheduling

Requests mô tả lượng tài nguyên mà container **đăng ký cần được bảo đảm khi lập lịch**. Scheduler dùng tổng request hiệu dụng của Pod để đánh giá node nào còn đủ allocatable CPU/memory và các tài nguyên liên quan.

- Request CPU **500m** tương đương 0,5 CPU core.
- Request memory **256Mi** là 256 mebibyte, tương đương 268.435.456 byte.
- Pod có request lớn hơn phần tài nguyên còn có thể cấp trên các node đủ điều kiện sẽ ở trạng thái **Pending** với lý do như **Insufficient cpu** hoặc **Insufficient memory**.
- Request là cơ sở cho lập lịch và một số cơ chế quản trị/eviction; nó **không phải** một bộ giới hạn cứng cho mọi lần sử dụng thực tế.

Ví dụ: container yêu cầu 100m CPU. Scheduler tính nhu cầu này khi đặt Pod. Nếu không đặt CPU limit, container có thể sử dụng nhiều hơn 100m khi node còn tài nguyên và runtime cho phép.

### 1.2 Resource limit — mức trần runtime

Limits xác định mức tài nguyên tối đa mà runtime áp dụng cho container:

- **CPU limit:** là trần CPU theo cơ chế cgroup/quota. Khi tiến trình muốn dùng nhiều CPU hơn giới hạn trong chu kỳ, nó bị **throttling** (bị hạn chế thời gian chạy). Thường không bị OOM kill chỉ vì CPU vượt limit.
- **Memory limit:** là giới hạn bộ nhớ cgroup. Khi nhu cầu memory vượt mức, kernel/runtime có thể kích hoạt **OOM kill** trong container/cgroup; tiến trình bị kết thúc và container có thể restart tùy restart policy/loại workload.
- **Ephemeral storage limit:** giới hạn phần lưu trữ tạm trên node mà container/Pod tiêu thụ (ví dụ writable layer, log cục bộ, disk-backed emptyDir). Khi vượt mức và kubelet phát hiện, Pod có thể bị eviction. Cách đo/độ chính xác phụ thuộc filesystem layout và cấu hình node.

Limits không thay thế requests. Nếu chỉ đặt limit mà không đặt request, Kubernetes có thể lấy limit làm request khi không có request tương ứng (nếu không có defaultRequest khác từ LimitRange). Điều này có thể khiến scheduler dành nhiều tài nguyên hơn dự kiến.

### 1.3 Bảng so sánh nhanh

| Thuộc tính | Requests | Limits |
| --- | --- | --- |
| Mục tiêu chính | Lập lịch và khai báo nhu cầu | Hạn chế sử dụng runtime |
| CPU | Được tính vào năng lực đã đặt trước của node | Throttling khi đạt trần |
| Memory | Dùng để lập lịch và đánh giá áp lực/eviction | Vượt ngưỡng có thể OOM kill |
| Ephemeral storage | Khai báo nhu cầu local ephemeral storage | Giới hạn tiêu thụ; vượt có thể dẫn tới eviction |
| Namespace quota | requests.cpu, requests.memory, ... | limits.cpu, limits.memory, ... |
| Tự động giới hạn process? | Không | Có, theo resource/runtime |

**Ví dụ:** request CPU 250m, limit CPU 1 nghĩa là scheduler tính nhu cầu 0,25 CPU, còn container có thể chạy tới 1 CPU khi cần. Đây là một cách cấu hình phổ biến cho workload có burst, nếu node và quota cho phép.

## 2. Đơn vị tài nguyên và cách đọc giá trị

### 2.1 CPU

Kubernetes đo CPU theo đơn vị core:

| Cấu hình | Giá trị |
| --- | --- |
| 1 | 1 CPU core |
| 500m | 0,5 CPU |
| 250m | 0,25 CPU |
| 100m | 0,1 CPU |
| 10m | 0,01 CPU |

**m** là millicore. 1000m = 1. Kubernetes không hỗ trợ độ chính xác CPU nhỏ hơn 1m trong quantity chuẩn. CPU limit thấp có thể gây throttling, làm tăng latency dù CPU utilization trung bình nhìn có vẻ thấp.

### 2.2 Memory và storage

Memory/storage là số byte, có thể dùng đơn vị thập phân hoặc nhị phân:

| Đơn vị | Cách hiểu |
| --- | --- |
| 1K, 1M, 1G | Hệ thập phân: 1.000, 1.000.000, 1.000.000.000 byte |
| 1Ki, 1Mi, 1Gi | Hệ nhị phân: 1.024, 1.048.576, 1.073.741.824 byte |
| 512Mi | 512 × 1.048.576 byte |
| 2Gi | 2 × 1.073.741.824 byte |

Đừng nhầm Mi với M, Gi với G. Ví dụ 400M nhỏ hơn 400Mi. Với memory, đặt limit quá thấp có thể làm workload OOM; đặt request quá cao làm giảm mật độ scheduling. Cần đo working set, heap/native memory, cache, sidecars và peak thực tế.

### 2.3 Ephemeral storage

Ephemeral-storage là tài nguyên lưu trữ tạm trên node, không phải PersistentVolume:

- writable layer của container;
- log/container log trên node;
- emptyDir dùng filesystem node;
- các file tạm khác thuộc phạm vi kubelet theo dõi.

Đặt request/limit cho ephemeral storage nếu workload ghi file tạm hoặc log lớn. Một emptyDir dùng medium: Memory là tmpfs và tiêu thụ **memory**, không được tính như disk-backed ephemeral storage thông thường.

### 2.4 Ví dụ Pod có request/limit

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-budget-example
spec:
  containers:
    - name: api
      image: registry.example.com/team/api@sha256:<approved-digest>
      resources:
        requests:
          cpu: "250m"
          memory: "256Mi"
          ephemeral-storage: "256Mi"
        limits:
          cpu: "1"
          memory: "512Mi"
          ephemeral-storage: "1Gi"
```

Đây là cấu hình minh họa. Digest phải là giá trị thật đã được xác minh trong quy trình phát hành. Không sao chép <approved-digest> nguyên văn để deploy.

## 3. Scheduler và runtime sử dụng requests/limits ra sao?

### 3.1 Scheduler dựa trên request, không dựa vào CPU usage tức thời

Khi đặt Pod, scheduler so sánh request hiệu dụng với allocatable của node. Nó không đơn giản nhìn top hoặc CPU utilization hiện tại rồi đặt Pod vào node có vẻ đang rảnh.

Ví dụ node có allocatable.cpu=4, các Pod hiện tại có tổng CPU request 3.5. Một Pod mới request 1 có thể không được xếp vào node đó dù biểu đồ CPU usage lúc này chỉ là 10%, vì scheduler tính phần năng lực đã được cam kết bằng requests.

Điều này giúp tránh overcommit không kiểm soát ở góc nhìn scheduling. Tuy nhiên, nếu request được khai báo thấp hơn nhu cầu thực, node có thể bị oversubscribe trong thực tế.

### 3.2 Request hiệu dụng của Pod

Với Pod thông thường, request CPU/memory được tính từ các container:

- Tổng request của các application containers chạy đồng thời.
- So sánh với request lớn nhất của init container chạy tuần tự.
- Cộng thêm Pod overhead nếu runtime class/cấu hình có khai báo.

Scheduler dùng request hiệu dụng theo quy tắc Kubernetes của phiên bản đang chạy. Restartable init containers/sidecars có quy tắc tính riêng; khi sizing workload có sidecar hoặc init container lớn, cần kiểm tra tài liệu phiên bản và kết quả kubectl describe pod.

Ví dụ đơn giản, hai container ứng dụng lần lượt request 100m và 200m CPU thì phần tổng của application containers là 300m. Init container request 500m chạy riêng có thể làm request hiệu dụng bị chi phối bởi mức init container. Không cộng tất cả một cách máy móc nếu Pod có restartable init sidecars.

### 3.3 CPU limit: throttling và latency

CPU là tài nguyên có thể chia sẻ theo thời gian. Khi container chạm CPU limit, runtime/cgroup giới hạn lượng thời gian CPU mà nó được dùng trong chu kỳ. Triệu chứng thường gặp:

- latency tăng trong giờ cao điểm;
- throughput không tăng dù có thêm request;
- CPU throttling tăng, nhưng CPU usage không nhất thiết hiển thị liên tục ở mức limit;
- health check hoặc timeout do ứng dụng bị chậm.

CPU limit quá thấp có thể tạo ra tình trạng “tự DoS” ứng dụng. Không bỏ limit một cách tùy tiện; hãy xem profile tải, latency SLO, throttling và capacity node để chọn request/limit hợp lý.

### 3.4 Memory limit: OOM kill và restart

Memory không được throttle giống CPU. Nếu cgroup vượt memory limit, kernel có thể chọn process để OOM kill. Hậu quả có thể là:

- container bị OOMKilled;
- Pod restart nếu restart policy/controller yêu cầu;
- request đang xử lý mất hoặc phải retry;
- startup loop nếu limit thấp hơn nhu cầu khởi động;
- các container khác trong Pod bị ảnh hưởng nếu cấu hình bộ nhớ không hợp lý.

Memory request ảnh hưởng scheduling và đánh giá áp lực node; memory limit là trần runtime. Đặt request/limit bằng nhau có thể giúp tạo QoS Guaranteed khi đáp ứng đủ điều kiện, nhưng không bảo đảm ứng dụng không OOM vì limit vẫn là giới hạn.

### 3.5 Ephemeral storage và eviction

Kubelet theo dõi dung lượng ephemeral storage trên node và mức dùng của Pod/container. Nếu vượt limit hoặc node chịu áp lực disk/inode, Pod có thể bị eviction. Log tăng vô hạn, file tạm không được dọn, cache build hoặc emptyDir lớn là nguyên nhân phổ biến.

Hãy phân biệt:

- **PVC/PV:** lưu trữ bền vững, lifecycle riêng.
- **Ephemeral storage:** lưu trữ tạm gắn với node/container/Pod.
- **Memory-backed emptyDir:** sử dụng RAM, không phải disk budget.

Đặt emptyDir.sizeLimit và resource requests/limits phù hợp; vẫn cần log rotation, quota ở tầng storage và cảnh báo disk/inode của node.

## 4. QoS classes: Guaranteed, Burstable và BestEffort

Kubernetes gán QoS class cho Pod dựa trên requests/limits CPU và memory. QoS ảnh hưởng đến cách ưu tiên xử lý Pod khi node chịu áp lực tài nguyên, nhưng **không phải một ranh giới bảo mật hoặc bảo đảm availability tuyệt đối**.

| QoS class | Điều kiện khái quát | Đặc điểm |
| --- | --- | --- |
| Guaranteed | Mọi container trong Pod có CPU và memory request/limit, và request bằng limit cho từng loại | Mức bảo đảm tài nguyên khai báo rõ; thường ít bị chọn eviction hơn khi node pressure |
| Burstable | Có ít nhất một request/limit CPU hoặc memory nhưng không đáp ứng điều kiện Guaranteed | Có mức nhu cầu khai báo, có thể burst theo cấu hình |
| BestEffort | Không container nào khai báo CPU hoặc memory request/limit | Không có request/limit CPU/memory; dễ bị ảnh hưởng khi node thiếu tài nguyên |

Điều kiện Guaranteed áp dụng cho **tất cả container** trong Pod, gồm cả init containers. Nếu một sidecar thiếu request hoặc limit, Pod có thể không còn QoS Guaranteed.

QoS class được xác định từ requests/limits **CPU và memory**; khai báo ephemeral-storage không tự làm Pod chuyển từ BestEffort sang Burstable hoặc Guaranteed.

Ví dụ Guaranteed:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "256Mi"
  limits:
    cpu: "500m"
    memory: "256Mi"
```

Ví dụ Burstable:

```yaml
resources:
  requests:
    cpu: "100m"
    memory: "128Mi"
  limits:
    cpu: "500m"
    memory: "512Mi"
```

BestEffort không có requests/limits CPU và memory. Đừng cố ý để ứng dụng quan trọng ở BestEffort chỉ để tiết kiệm quota; khi node áp lực, workload này thường có rủi ro bị eviction cao hơn.

**Không nhầm:** QoS class không quyết định RBAC, network permissions, ServiceAccount hoặc Pod Security. Một Pod Guaranteed vẫn có thể chạy privileged hoặc dùng SA quá rộng nếu admission/RBAC cho phép.

## 5. ResourceQuota: ngân sách tổng của namespace

ResourceQuota giới hạn tổng lượng tài nguyên hoặc số lượng đối tượng mà một namespace có thể sử dụng. Nó giúp ngăn một team tạo quá nhiều workload, xin quá nhiều CPU/memory, tạo nhiều PVC hoặc tiêu thụ quota object trong cluster dùng chung.

### 5.1 ResourceQuota không phải CPU limiter

ResourceQuota **không throttling CPU của một container**. Nó kiểm tra tổng usage/quota khi đối tượng được tạo hoặc thay đổi theo các loại tài nguyên được theo dõi.

Ví dụ:

- requests.cpu: "4": tổng CPU requests của namespace không vượt 4 CPU.
- limits.memory: "8Gi": tổng memory limits không vượt 8 GiB.
- pods: "30": giới hạn số Pod theo quota.
- requests.storage: "100Gi": tổng storage requests của PVC.
- persistentvolumeclaims: "20": giới hạn số PVC.

Nếu namespace đã dùng hết quota, yêu cầu tạo thêm Pod/PVC có thể bị từ chối ở admission. Pod đang chạy không tự bị throttling vì quota vừa bị hạ; quota là rào cản đối với tài nguyên được admission quản lý.

### 5.2 Ví dụ ResourceQuota cho namespace ứng dụng

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: payments
spec:
  hard:
    requests.cpu: "4"
    requests.memory: "8Gi"
    limits.cpu: "8"
    limits.memory: "16Gi"
    requests.ephemeral-storage: "10Gi"
    limits.ephemeral-storage: "20Gi"
    requests.storage: "100Gi"
    persistentvolumeclaims: "20"
    pods: "40"
```

Đây là ví dụ cần điều chỉnh theo capacity cluster, nhu cầu team, node allocatable và chính sách storage. Quota namespace không nên được chọn bằng cách lấy tổng node CPU/memory rồi cấp hết cho mọi namespace; phải chừa capacity cho system workloads, daemonsets, overhead và dự phòng.

### 5.3 Các nhóm quota thường gặp

| Loại | ResourceQuota key ví dụ | Tác dụng |
| --- | --- | --- |
| CPU requests | requests.cpu | Tổng CPU request |
| CPU limits | limits.cpu | Tổng CPU limit |
| Memory requests | requests.memory | Tổng memory request |
| Memory limits | limits.memory | Tổng memory limit |
| Ephemeral storage | requests.ephemeral-storage, limits.ephemeral-storage | Tổng nhu cầu/giới hạn local ephemeral storage |
| Persistent storage | requests.storage | Tổng dung lượng PVC được yêu cầu |
| PVC count | persistentvolumeclaims | Số PVC |
| Pod count | pods hoặc count/pods | Số Pod |
| Object count | count/secrets, count/configmaps, count/services, ... | Số lượng đối tượng API theo resource |

Quota cho CPU, memory hoặc ephemeral-storage requests/limits có thể yêu cầu Pod khai báo các giá trị tương ứng. Nếu Pod không khai báo request/limit và không có LimitRange default phù hợp cho loại tài nguyên đó, admission có thể từ chối vì không thể tính usage cần áp vào quota.

### 5.4 Quota và phạm vi

ResourceQuota là đối tượng **namespace-scoped**. Một namespace không thể dùng quota để trực tiếp giới hạn tổng CPU của một nhóm namespace khác. Muốn phân chia ngân sách nhiều team, platform team cần:

- tạo quota riêng cho từng namespace;
- áp dụng policy tạo namespace để gắn quota/LimitRange mặc định;
- theo dõi tổng quota toàn cluster so với node allocatable;
- dùng cơ chế quản trị cấp tổ chức hoặc policy controller để giữ cấu hình đồng nhất.

ResourceQuota còn có scopes/scopeSelector để áp quota theo nhóm Pod, ví dụ BestEffort, NotBestEffort, Terminating, NotTerminating hoặc PriorityClass scope phù hợp. Cần xác minh tính năng và tên scope theo phiên bản Kubernetes.

### 5.5 Đọc trạng thái quota

```bash
kubectl describe resourcequota team-budget -n payments
kubectl get resourcequota team-budget -n payments -o yaml
```

status.hard là hạn mức đang được theo dõi; status.used là usage đã tính. Không chỉ nhìn manifest mà kết luận namespace còn quota. Đối chiếu cả quota object, trạng thái, workload hiện tại và các yêu cầu pending/rejected.

Nếu quota bị giảm thấp hơn mức đang dùng, các workload hiện hữu không tự động bị xóa chỉ vì usage vượt hard quota mới; những yêu cầu tạo/cập nhật tiếp theo có thể bị từ chối cho đến khi usage giảm hoặc quota được điều chỉnh.

## 6. LimitRange: quy tắc mặc định và giới hạn cho từng container/Pod

LimitRange áp dụng trong namespace, quy định min/max, default requests/limits và tỷ lệ limit/request. Nó giúp platform team tránh Pod không khai báo tài nguyên hoặc khai báo giá trị cực đoan.

### 6.1 Các trường quan trọng

| Trường | Ý nghĩa |
| --- | --- |
| min | Giá trị nhỏ nhất được phép |
| max | Giá trị lớn nhất được phép |
| default | Limit mặc định khi container không khai báo limit tương ứng |
| defaultRequest | Request mặc định khi container không khai báo request tương ứng |
| maxLimitRequestRatio | Giới hạn tỷ lệ limit / request cho từng resource |
| type: Container | Áp dụng cho từng container trong Pod |
| type: Pod | Áp dụng cho tổng tài nguyên Pod theo loại rule được hỗ trợ |
| type: PersistentVolumeClaim | Áp dụng min/max storage cho PVC |

### 6.2 Ví dụ LimitRange cho container

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-budget
  namespace: payments
spec:
  limits:
    - type: Container
      min:
        cpu: "50m"
        memory: "32Mi"
      max:
        cpu: "2"
        memory: "2Gi"
      defaultRequest:
        cpu: "100m"
        memory: "128Mi"
      default:
        cpu: "500m"
        memory: "512Mi"
      maxLimitRequestRatio:
        cpu: "5"
        memory: "4"
```

Ví dụ trên:

- Container không khai báo CPU request sẽ được gán default request 100m.
- Container không khai báo CPU limit sẽ được gán default limit 500m.
- Request CPU nhỏ hơn 50m hoặc limit CPU lớn hơn 2 bị từ chối.
- CPU limit/request không được vượt tỷ lệ 5.
- Các rule memory được kiểm tra tương tự.

### 6.3 Defaulting có thể thay đổi workload mà người viết YAML tưởng mình đã khai báo

Nếu Pod thiếu resources, LimitRange có thể bổ sung default request/limit tại admission. Vì vậy:

- Đọc Pod đã được API server lưu hoặc dùng server-side dry-run để xem kết quả defaulting.
- Không chỉ review Deployment template, vì defaulting được áp dụng khi Pod được tạo.
- Nếu chỉ cấu hình default mà không cấu hình defaultRequest, request có thể được suy ra từ limit khi không có request tương ứng; kiểm tra tài liệu phiên bản và kết quả thực tế.
- Nếu default request lớn hơn quota còn lại, Pod có thể bị từ chối dù YAML không khai báo resources.

LimitRange **không tự cập nhật lại các Pod đang chạy** khi policy thay đổi. Muốn chuẩn hóa workload hiện hữu cần rollout/recreate có kiểm soát và kiểm tra disruption.

### 6.4 Giới hạn theo Pod và PVC

LimitRange có thể định nghĩa type Pod để đặt min/max tổng tài nguyên Pod theo loại được hỗ trợ, hoặc type PersistentVolumeClaim để giới hạn storage request. Khi thiết kế, tránh khai báo chồng chéo khó hiểu giữa Container và Pod; thử admission với các ví dụ dương/âm trước khi rollout.

Ví dụ giới hạn storage PVC:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: pvc-size-range
  namespace: analytics
spec:
  limits:
    - type: PersistentVolumeClaim
      min:
        storage: "1Gi"
      max:
        storage: "200Gi"
```

LimitRange này giới hạn yêu cầu storage của PVC trong namespace. Nó không quyết định storage class, mã hóa, reclaim policy, snapshot retention hoặc quyền đọc dữ liệu.

## 7. Tương tác giữa ResourceQuota và LimitRange

Hai cơ chế thường được dùng cùng nhau:

- **LimitRange** kiểm tra/default giá trị trên từng container/Pod/PVC.
- **ResourceQuota** kiểm tra tổng usage của namespace.

```mermaid
flowchart TD
    A["Pod CREATE request"] --> B["Admission / defaulting"]
    B --> C["LimitRange: default, min, max, ratio"]
    C --> D["ResourceQuota: tổng usage namespace"]
    D --> E{"Các policy khác và admission pass?"}
    E -- "Có" --> F["API lưu Pod"]
    E -- "Không" --> G["Request bị từ chối"]
    F --> H["Scheduler dùng requests"]
    H --> I["Runtime áp limits"]
    I --> J["Metrics, OOM, throttling, eviction"]
```

Sơ đồ mô tả quan hệ khái niệm. Admission chain có thứ tự và tương tác cụ thể theo API server/plugin/version; không dùng sơ đồ này để suy đoán rằng mọi webhook luôn chạy sau quota. Kết quả cuối cùng phải được kiểm chứng bằng yêu cầu thực tế hoặc server-side dry-run.

### Một số trường hợp dễ bị từ chối

| Pod manifest | LimitRange | ResourceQuota | Kết quả có thể xảy ra |
| --- | --- | --- | --- |
| Không khai báo resources | Có defaultRequest/default | Quota tracking CPU/memory | Default được gán; quota kiểm tra giá trị sau defaulting |
| Không khai báo resources | Không có default | Quota yêu cầu requests.cpu | Admission có thể từ chối vì thiếu request |
| Request nhỏ hơn min | Có min | Còn quota | LimitRange từ chối |
| Limit lớn hơn max | Có max | Còn quota | LimitRange từ chối |
| Limit/request vượt ratio | Có maxLimitRequestRatio | Còn quota | LimitRange từ chối |
| Giá trị hợp lệ từng Pod | Min/max cho phép | Tổng namespace đã hết quota | ResourceQuota từ chối |
| PVC storage vượt max | LimitRange PVC max | Quota còn | LimitRange từ chối |
| PVC storage hợp lệ | LimitRange cho phép | Tổng requests.storage hết | ResourceQuota từ chối |

**Nguyên tắc xử lý:** tìm đúng admission reason trước khi thay YAML. Không tăng quota hoặc nới LimitRange chỉ để làm cho một Pod lỗi được chấp nhận.

## 8. Thiết kế ngân sách tài nguyên cho ứng dụng

### 8.1 Đo trước, khai báo sau

Đừng chọn request/limit chỉ theo cảm tính. Thu thập:

- CPU usage và throttling theo thời gian, gồm peak và tải cao điểm;
- memory working set, RSS, heap/native memory và peak trong lúc startup;
- ephemeral storage theo writable layer, logs, cache, temp và emptyDir;
- số replica, autoscaling min/max, init containers và sidecars;
- node allocatable sau khi trừ system/kubelet reservations;
- SLO latency/throughput và khả năng ứng dụng phục hồi khi OOM/restart.

Request quá thấp làm scheduler overpack node; request quá cao làm giảm mật độ và khiến Pod Pending. Limit CPU quá thấp gây throttling; memory limit quá thấp gây OOM; không có limit có thể khiến một workload chiếm tài nguyên node nếu không có lớp khác giới hạn.

### 8.2 Phân biệt request, limit và autoscaling

- HPA theo CPU utilization thường so sánh usage với **CPU request** để tính utilization phần trăm. Nếu không có CPU request phù hợp, metric utilization có thể không tính được theo cách mong muốn.
- VPA có thể gợi ý/chỉnh requests và limits tùy chế độ; phải đánh giá eviction/restart và quyền controller.
- Cluster Autoscaler nhìn Pod Pending và node capacity/requests; không tự giải quyết mọi tình trạng CPU throttling hoặc memory leak.
- ResourceQuota có thể chặn HPA tạo thêm replicas nếu tổng request vượt quota; cần để lại headroom.

### 8.3 Cân bằng quota với autoscaling

Ví dụ Deployment có request CPU 250m, HPA tối đa 10 replicas. Nhu cầu tối đa xấp xỉ 2.5 CPU cho container chính, chưa tính sidecars/init overhead và workload khác. Namespace quota chỉ còn 2 CPU requests thì HPA có thể không tạo đủ replicas; ứng dụng thiếu capacity đúng lúc cần scale.

Hãy thiết kế quota theo:

1. baseline replicas;
2. peak replicas theo HPA;
3. sidecars và init containers;
4. system workloads trong namespace;
5. headroom và kế hoạch rollout (surge replicas);
6. node capacity và giới hạn cloud.

### 8.4 Deployment mẫu có resource budget

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: payments
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/payments/api@sha256:<approved-digest>
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "256Mi"
              ephemeral-storage: "128Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
              ephemeral-storage: "512Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

Đây là ví dụ cấu hình tổng hợp, không phải sizing chuẩn cho mọi API. readOnlyRootFilesystem có thể yêu cầu thêm emptyDir cho /tmp hoặc cache; khi thêm volume, cần đưa dung lượng đó vào ngân sách ephemeral storage hoặc memory phù hợp.

## 9. Bảo mật và độ ổn định: những lỗi cấu hình thường gặp

| Lỗi | Hậu quả | Cách phát hiện/khắc phục |
| --- | --- | --- |
| Không đặt request | Scheduler thiếu thông tin; quota có thể từ chối; workload dễ bị overcommit | LimitRange default + yêu cầu sizing rõ |
| Chỉ đặt limit, không request | Request có thể được suy từ limit, làm scheduling khác dự kiến | Khai báo cả request và limit tường minh |
| Memory limit quá thấp | OOMKilled, crash loop, mất request đang xử lý | Đo peak và startup, điều chỉnh limit/request, profile memory |
| CPU limit quá thấp | Throttling, latency tăng, timeout | Xem throttling metrics và SLO, điều chỉnh CPU budget |
| CPU request quá cao | Pod Pending dù node có CPU usage thấp | So sánh requests với allocatable và phân bổ quota |
| Không có ephemeral limit | Log/cache/temp làm đầy node disk | Giới hạn, log rotation, emptyDir.sizeLimit, cảnh báo disk |
| LimitRange default không phù hợp | Pod được gán default lớn/nhỏ bất ngờ | Dry-run và kiểm tra Pod đã lưu |
| Quota quá chặt | HPA/rollout không tạo đủ replicas | Tính peak/surge/headroom và theo dõi quota used |
| Quota quá rộng | Một namespace có thể chiếm phần lớn cluster | Phân bổ theo team, cảnh báo usage, review định kỳ |
| Quota hạ dưới usage hiện tại | Tạo workload mới bị từ chối | Kiểm tra status.used, dọn/điều chỉnh theo kế hoạch |
| Chỉ giới hạn CPU/memory | Storage request/PVC hoặc object count vẫn có thể tăng | Thêm quota storage/PVC/pods và policy lifecycle |
| Coi QoS Guaranteed là bảo đảm không OOM | Limit vẫn có thể bị chạm, node vẫn có thể gặp sự cố | Theo dõi OOM/eviction và đặt capacity đúng |

### Tác động của QoS khi node pressure

Khi node thiếu memory hoặc ephemeral storage, kubelet có thể eviction Pod dựa trên nhiều yếu tố như Priority, việc container có vượt request hay không và mức dùng so với request. QoS class là một yếu tố giúp phân loại/ưu tiên trong các tình huống này, **không phải thứ tự eviction tuyệt đối trong mọi trường hợp**.

Pod Guaranteed vẫn có thể bị ảnh hưởng nếu node/system không còn khả năng đáp ứng hoặc có sự cố; Pod Burstable có thể bị eviction tùy usage/priority; Pod BestEffort thường có rủi ro cao hơn khi node chịu áp lực. Hãy đọc eviction events và node conditions thay vì chỉ nhìn QoS label.

## 10. Lab — Requests, limits, LimitRange và ResourceQuota trong namespace riêng

Lab dùng namespace **resource-budget-lab**, image **busybox:1.36.1**, Pod ngủ trong thời gian ngắn và không truy cập dữ liệu thật. Mục tiêu:

1. Quan sát LimitRange tự điền request/limit khi Pod không khai báo.
2. Tạo một Pod hợp lệ trong quota.
3. Thử Pod vượt tổng requests để chứng minh ResourceQuota từ chối.
4. Thử Pod có CPU limit/request ratio vượt giới hạn để chứng minh LimitRange từ chối.

**Điều kiện:** cluster thử nghiệm, kubectl, quyền tạo/xóa namespace riêng, LimitRange/ResourceQuota API hoạt động và image có thể pull từ registry được phê duyệt. Không chạy trên namespace production. Nếu namespace đã tồn tại, xác minh quyền sở hữu và dừng nếu không phải lab của bạn.

### 10.1 Tạo namespace

```bash
set -euo pipefail

if kubectl get namespace resource-budget-lab >/dev/null 2>&1; then
  printf '%s\n' 'STOP: namespace resource-budget-lab already exists; verify ownership and choose another lab name' >&2
  exit 1
fi

kubectl create namespace resource-budget-lab
kubectl label namespace resource-budget-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted

NS=resource-budget-lab
```

Nếu namespace đã tồn tại, không ghi đè label hoặc xóa tài nguyên. Dùng tên namespace riêng khác do tổ chức cho phép.

### 10.2 Tạo LimitRange

Lưu nội dung sau vào file cục bộ **limitrange.yaml** trong thư mục lab của bạn:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-budget
spec:
  limits:
    - type: Container
      min:
        cpu: "50m"
        memory: "32Mi"
      max:
        cpu: "500m"
        memory: "256Mi"
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "200m"
        memory: "128Mi"
      maxLimitRequestRatio:
        cpu: "4"
        memory: "2"
```

Áp dụng và xem cấu hình:

```bash
kubectl apply -n "$NS" -f limitrange.yaml
kubectl describe limitrange container-budget -n "$NS"
```

### 10.3 Tạo ResourceQuota

Lưu **resourcequota.yaml**:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: workload-budget
spec:
  hard:
    requests.cpu: "500m"
    limits.cpu: "1"
    requests.memory: "256Mi"
    limits.memory: "512Mi"
    pods: "4"
```

```bash
kubectl apply -n "$NS" -f resourcequota.yaml
kubectl describe resourcequota workload-budget -n "$NS"
```

Namespace lab cho phép tổng CPU requests 500m, memory requests 256Mi, CPU limits 1 và memory limits 512Mi, tối đa 4 Pod. Quota chỉ là ví dụ, không phải thông số đề xuất cho production.

### 10.4 Kiểm tra defaulting của LimitRange bằng server-side dry-run

Lưu **pod-defaults.yaml**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: defaults-preview
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Chạy:

```bash
kubectl create --dry-run=server -n "$NS" \
  -f pod-defaults.yaml -o yaml
```

**Kết quả mong đợi:** output đã được admission defaulting bổ sung resources.requests.cpu=100m, requests.memory=64Mi, limits.cpu=200m, limits.memory=128Mi cho container. Đây là server-side dry-run; Pod không được lưu và không chạy. Nếu output thiếu giá trị, kiểm tra namespace, LimitRange và admission; không kết luận defaulting hoạt động chỉ vì lệnh exit 0.

### 10.5 Tạo Pod hợp lệ trong quota

Lưu **pod-allowed.yaml**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: budget-ok
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 600"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "200m"
          memory: "128Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Tạo Pod và kiểm tra quota:

```bash
kubectl create -n "$NS" -f pod-allowed.yaml
kubectl get pod budget-ok -n "$NS" -o wide
kubectl describe resourcequota workload-budget -n "$NS"
```

**Kỳ vọng:** Pod được API chấp nhận, requests được cộng vào quota. Pod có thể Pending nếu cluster không có node phù hợp hoặc image pull thất bại; điều đó không có nghĩa quota đã từ chối. Lab tập trung vào admission/quota, không cần Pod phải phục vụ ứng dụng.

### 10.6 Chờ quota controller cập nhật usage

ResourceQuota status được controller cập nhật. Trước khi test âm, xác nhận quota đã ghi nhận CPU request của Pod:

```bash
USED_CPU=""
for attempt in 1 2 3 4 5 6 7 8 9 10; do
  USED_CPU="$(kubectl get resourcequota workload-budget -n "$NS" \
    -o jsonpath='{.status.used.requests\.cpu}')"
  if [ "$USED_CPU" = "100m" ]; then
    break
  fi
  sleep 2
done

if [ "$USED_CPU" != "100m" ]; then
  printf '%s\n' 'INCONCLUSIVE: quota usage did not reach expected value' >&2
  kubectl describe resourcequota workload-budget -n "$NS" >&2
  exit 1
fi
printf 'PASS: quota controller accounts requests.cpu=%s\n' "$USED_CPU"
```

Nếu cluster có admission controller khác hoặc namespace chưa sạch, usage có thể khác. Hãy xem toàn bộ status.used, hard, Pod và ResourceQuota; **không tiếp tục test âm dựa trên giả định**.

### 10.7 Negative test — vượt tổng requests của namespace

Lưu **pod-overquota.yaml**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: budget-overquota
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 600"]
      resources:
        requests:
          cpu: "450m"
          memory: "200Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Pod đầu đã sử dụng 100m CPU và 64Mi memory request. Pod thứ hai sẽ đưa tổng lên 550m CPU và 264Mi memory, vượt hard quota tương ứng. Các giá trị riêng của Pod vẫn nằm trong LimitRange min/max và CPU/memory ratio.

```bash
if kubectl create -n "$NS" -f pod-overquota.yaml > quota-denial.txt 2>&1; then
  printf '%s\n' 'FAIL: over-quota Pod was admitted' >&2
  kubectl delete pod budget-overquota -n "$NS" --ignore-not-found
  exit 1
elif grep -q 'exceeded quota' quota-denial.txt; then
  printf '%s\n' 'PASS: ResourceQuota rejected the aggregate request'
else
  printf '%s\n' 'INCONCLUSIVE: failure was not attributed to ResourceQuota' >&2
  cat quota-denial.txt >&2
  exit 1
fi
```

**Kết quả mong đợi:** API từ chối vì exceeded quota. Nếu lỗi vì PSA, image policy, YAML, RBAC hoặc API server thì không ghi PASS cho ResourceQuota. Nếu Pod thứ hai được tạo, dọn đúng Pod lab rồi kiểm tra usage/quota/controller; không tăng quota để làm cho test âm pass.

### 10.8 Negative test — vượt maxLimitRequestRatio của LimitRange

Lưu **pod-ratio-denied.yaml**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: ratio-denied
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "500m"
          memory: "128Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

CPU limit/request là 500m / 100m = 5, vượt tỷ lệ CPU tối đa 4 trong LimitRange. Tổng quota nếu Pod được chấp nhận vẫn nằm trong hard quota, vì vậy lỗi kỳ vọng là do LimitRange:

```bash
if kubectl create -n "$NS" -f pod-ratio-denied.yaml > ratio-denial.txt 2>&1; then
  printf '%s\n' 'FAIL: ratio-violating Pod was admitted' >&2
  kubectl delete pod ratio-denied -n "$NS" --ignore-not-found
  exit 1
elif grep -Eiq 'maximum.*cpu|cpu.*maximum|limit.*request.*ratio' ratio-denial.txt; then
  printf '%s\n' 'PASS: LimitRange rejected the CPU limit/request ratio'
else
  printf '%s\n' 'INCONCLUSIVE: failure was not attributed to LimitRange' >&2
  cat ratio-denial.txt >&2
  exit 1
fi
```

Thông báo cụ thể có thể khác theo phiên bản. Nếu Pod bị từ chối bởi một policy khác, hãy đọc nguyên văn reason và ghi INCONCLUSIVE; không suy ra LimitRange đã hoạt động chỉ vì lệnh thất bại.

### 10.9 Thu dọn đúng namespace lab

```bash
kubectl delete pod budget-ok budget-overquota ratio-denied \
  -n "$NS" --ignore-not-found
kubectl delete namespace resource-budget-lab
```

Chỉ chạy lệnh cuối nếu namespace do bạn tạo và không chứa tài nguyên của nhóm khác. Nếu dùng tên namespace khác, thay đúng tên đã xác minh. Không dùng kubectl delete pods -A, kubectl delete pvc -A hoặc kubectl delete namespace với namespace dùng chung để dọn lab.

### 10.10 Bảng kết quả cần ghi lại

| Bài thử | Kỳ vọng | Bằng chứng |
| --- | --- | --- |
| Pod không khai báo resources, server-side dry-run | Default request/limit được thêm | Output YAML sau admission |
| Pod budget-ok | ALLOW | API create thành công, quota status.used tăng |
| Pod budget-overquota | DENY | Error có exceeded quota, usage trước test được xác nhận |
| Pod ratio-denied | DENY | Error chỉ rõ CPU max/limit-request ratio |
| Cleanup | Namespace lab không còn | kubectl get namespace trả NotFound sau khi hoàn tất |

Lab không kiểm chứng CPU throttling, OOM kill, node eviction hoặc hiệu năng ứng dụng; những việc đó cần môi trường tải thử được phê duyệt và telemetry runtime.

## 11. Quan sát và chẩn đoán trong vận hành

### 11.1 Lệnh kiểm tra nhanh

```bash
kubectl get pods -n payments
kubectl describe pod <pod-name> -n payments
kubectl top pod -n payments
kubectl top node
kubectl describe resourcequota -n payments
kubectl describe limitrange -n payments
```

kubectl top cần Metrics Server hoặc nguồn metrics tương thích và cho số liệu usage gần thời điểm hiện tại; nó không thay profiling, historical monitoring hoặc cgroup telemetry. Để xem nguyên nhân Pending/OOM/Eviction, đọc Pod conditions, container status, events, node conditions và logs.

### 11.2 Tín hiệu cần theo dõi

| Tín hiệu | Có thể chỉ ra | Hành động |
| --- | --- | --- |
| Pending + Insufficient cpu | Requests vượt capacity node đủ điều kiện | Kiểm tra requests, affinity, taints, node allocatable và quota |
| Pending + Insufficient memory | Requests memory không được đáp ứng | Sizing, node pool capacity, autoscaler và quota |
| OOMKilled | Container vượt memory cgroup limit hoặc node/kernel OOM | Xem memory peak, limit, heap/native memory, restart pattern |
| CPU throttling tăng | CPU limit thấp hoặc workload burst | Đối chiếu latency/throughput, điều chỉnh limit/request |
| Evicted / DiskPressure | Node thiếu ephemeral storage hoặc disk/inode | Kiểm tra logs, writable layer, emptyDir, node disk và cleanup |
| ResourceQuota admission error | Tổng namespace usage vượt hard quota | Đọc status.used, hard, Pod/PVC mới và HPA/rollout |
| LimitRange validation error | Giá trị container/Pod/PVC không đạt min/max/ratio | Xem LimitRange, Pod sau defaulting và resource quantities |
| HPA không tăng replicas | Có thể bị quota, metrics hoặc scheduling chặn | Kiểm tra HPA conditions, events, quota, node capacity |

### 11.3 Phân biệt các lớp lỗi

| Thông báo | Nơi điều tra đầu tiên |
| --- | --- |
| exceeded quota | ResourceQuota và status.used/status.hard |
| must be less than or equal to hoặc thông báo min/max | LimitRange/policy admission |
| Insufficient cpu/memory | Scheduler, node allocatable, Pod requests |
| OOMKilled | Runtime/cgroup, memory limit, memory profile |
| Evicted với ephemeral-storage | Kubelet, disk usage, logs, emptyDir |
| Pod được tạo nhưng chưa chạy | Image pull, scheduling, volume, runtime và events |

Không tăng limit chỉ vì Pod restart; OOM có thể do memory leak hoặc traffic spike. Không tăng quota chỉ vì HPA thiếu replica; có thể requests bị khai báo quá cao, node pool không đủ hoặc metrics pipeline bị lỗi.

## 12. Quy trình thiết kế và thay đổi ngân sách tài nguyên

1. **Đo baseline:** tải bình thường, peak, startup, sidecars/init containers và ephemeral storage.
2. **Định nghĩa SLO:** latency, throughput, availability và thời gian phục hồi khi restart.
3. **Chọn request:** dựa trên usage profile và năng lực scheduler, có headroom hợp lý.
4. **Chọn limit:** CPU theo mức burst/latency chấp nhận được; memory theo peak/working set; ephemeral theo log/cache/temp.
5. **Kiểm tra QoS:** xác định workload cần Guaranteed/Burstable, không gán QoS theo cảm tính.
6. **Thiết lập LimitRange:** defaults phù hợp với loại workload, min/max/ratio không gây từ chối ngoài ý muốn.
7. **Thiết lập ResourceQuota:** tính tổng replicas, HPA max, surge, sidecars, PVC và system overhead.
8. **Kiểm thử admission:** positive và negative test trong namespace staging/lab.
9. **Rollout từng bước:** theo dõi Pending, OOM, throttling, eviction, quota usage và SLO.
10. **Review định kỳ:** cập nhật theo tải, version runtime, node type, autoscaling và thay đổi kiến trúc.

### Ngoại lệ và thay đổi khẩn cấp

Nếu workload cần vượt quota hoặc LimitRange:

- yêu cầu phải có owner, lý do nghiệp vụ, thời hạn và capacity analysis;
- đánh giá ảnh hưởng tới team khác, node/system reserve và autoscaling;
- thay đổi quota/LimitRange qua GitOps/change process;
- ghi lại trạng thái trước/sau và test hồi quy;
- đặt ngày hết hạn/điều kiện thu hồi ngoại lệ.

Không cấp quyền sửa ResourceQuota/LimitRange rộng cho đội ứng dụng nếu họ có thể tự tăng ngân sách của chính mình mà không có kiểm soát capacity.

## 13. Checklist trước khi phát hành Pod

- [ ] Mỗi container có CPU/memory requests được sizing từ số liệu hoặc benchmark hợp lý.
- [ ] CPU/memory limits được chọn theo hành vi ứng dụng và mục tiêu SLO; hiểu throttling và OOM.
- [ ] Ephemeral storage request/limit phù hợp logs, cache, temp và disk-backed emptyDir.
- [ ] Pod có sidecar/init containers đã tính vào tổng request và quota.
- [ ] QoS class đã được kiểm tra; không nhầm Guaranteed với bảo đảm không OOM/eviction.
- [ ] LimitRange default/defaultRequest không làm thay đổi resources ngoài dự kiến.
- [ ] Min/max/maxLimitRequestRatio được kiểm thử với ví dụ hợp lệ và không hợp lệ.
- [ ] ResourceQuota tính đủ CPU/memory requests/limits, ephemeral storage, PVC/storage và object counts cần thiết.
- [ ] Quota còn headroom cho HPA max replicas, rollout surge và system workloads.
- [ ] HPA/VPA/autoscaler không xung đột với quota và resource policies.
- [ ] Pod bị từ chối có reason được xác định rõ (quota, LimitRange, PSA, webhook, RBAC hay schema).
- [ ] Có metrics/alerts cho OOMKilled, CPU throttling, Pending, eviction, DiskPressure và quota saturation.
- [ ] Ngoại lệ có owner, thời hạn, lý do và kế hoạch quay về baseline.
- [ ] Lab/test chỉ chạy trên namespace được cấp phép; cleanup không ảnh hưởng workload khác.

## 14. Những hiểu lầm thường gặp

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “Request là mức CPU/memory tối đa.” | Request phục vụ scheduling; limit mới là trần runtime. |
| “CPU vượt request sẽ bị kill.” | CPU có thể dùng vượt request nếu không bị limit/cơ chế khác chặn; CPU limit gây throttling. |
| “Memory limit giống CPU limit.” | Memory vượt limit có thể OOM kill, không chỉ throttling. |
| “ResourceQuota throttling CPU toàn namespace.” | Quota kiểm soát aggregate usage/admission; không phải CPU runtime limiter. |
| “LimitRange tự cập nhật Pod cũ.” | LimitRange default/validation áp dụng khi admission; Pod hiện hữu không tự đổi. |
| “Quota có requests.cpu mà Pod thiếu request thì cứ mặc định là 0.” | Nếu không có LimitRange default phù hợp, admission có thể từ chối vì thiếu request. |
| “QoS Guaranteed nghĩa không bao giờ OOM.” | Limit vẫn có thể bị chạm; node/system cũng có thể gặp áp lực. |
| “Ephemeral storage là PVC.” | Đây là storage tạm của node; PVC/PV có lifecycle riêng. |
| “kubectl top là số liệu peak.” | Metrics Server thường cung cấp số liệu gần hiện tại; cần monitoring lịch sử/profile. |
| “Quota còn nhiều nên Pod chắc chắn schedule được.” | Node selectors, taints, topology, allocatable và capacity vẫn có thể làm Pod Pending. |

## 15. Câu hỏi tự kiểm tra

1. Requests và limits khác nhau thế nào trong scheduling và runtime?
2. Vì sao container không có CPU limit có thể sử dụng nhiều hơn CPU request?
3. CPU throttling và OOMKilled khác nhau ra sao?
4. 100m CPU tương đương bao nhiêu core? 1Gi khác 1G thế nào?
5. Pod có hai container và một init container thì request hiệu dụng được tính theo nguyên tắc nào?
6. Điều kiện để Pod được QoS Guaranteed là gì? Sidecar thiếu limit có ảnh hưởng không?
7. ResourceQuota requests.cpu có ý nghĩa gì? Nó có trực tiếp giới hạn CPU runtime không?
8. Khi namespace đã hết quota, điều gì xảy ra với Pod đang chạy và yêu cầu tạo Pod mới?
9. defaultRequest và default trong LimitRange khác nhau thế nào?
10. maxLimitRequestRatio ngăn cấu hình nào?
11. Vì sao ResourceQuota và LimitRange nên được dùng cùng nhau?
12. Tại sao HPA có thể không tạo đủ replicas dù ứng dụng cần scale?
13. Pod Pending vì Insufficient cpu khác Pod bị từ chối vì exceeded quota thế nào?
14. Nếu Pod bị OOMKilled nhưng quota còn nhiều, bạn cần điều tra những lớp nào?
15. Vì sao test âm trong lab cần xác nhận lỗi đúng từ ResourceQuota/LimitRange, không chỉ dựa vào lệnh trả exit code khác 0?

## Tài liệu tham khảo

- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests, limits, CPU, memory, ephemeral storage và Pod resource accounting.
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/): namespace quota, quota scopes và usage.
- [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/): min/max, defaults và tỷ lệ limit/request.
- [Kubernetes — Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/): Guaranteed, Burstable và BestEffort.
- [Kubernetes — Assign Memory Resources to Containers and Pods](https://kubernetes.io/docs/tasks/configure-pod-container/assign-memory-resource/): ví dụ memory request/limit và OOM.
- [Kubernetes — Assign CPU Resources to Containers and Pods](https://kubernetes.io/docs/tasks/configure-pod-container/assign-cpu-resource/): ví dụ CPU request/limit và throttling.
- [Kubernetes — Configure a Pod to Use a PersistentVolume for Storage](https://kubernetes.io/docs/tasks/configure-pod-container/configure-persistent-volume-storage/): phân biệt persistent storage với tài nguyên Pod.

**Ghi nhớ:** Requests giúp scheduler lập kế hoạch; limits kiểm soát mức sử dụng runtime; ResourceQuota bảo vệ ngân sách tổng của namespace; LimitRange áp quy tắc và giá trị mặc định cho từng đối tượng. Cần dùng cả bốn đúng mục đích, kiểm chứng admission và runtime bằng số liệu, đồng thời để headroom cho autoscaling và hệ thống. Một cấu hình chỉ an toàn khi workload vừa được cấp đủ tài nguyên để đáp ứng SLO, vừa không thể tiêu thụ vô hạn tài nguyên dùng chung.
