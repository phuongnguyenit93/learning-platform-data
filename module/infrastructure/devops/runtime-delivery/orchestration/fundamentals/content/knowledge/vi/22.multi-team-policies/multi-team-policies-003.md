# Thiết lập quota, giới hạn mặc định và quy tắc sử dụng tài nguyên

Trong một Kubernetes cluster có nhiều nhóm phát triển, mỗi nhóm thường triển khai nhiều ứng dụng, Job và môi trường khác nhau. Nếu mọi nhóm đều có thể tạo Pod và yêu cầu tài nguyên không giới hạn, một workload tăng đột biến có thể chiếm hết CPU, memory, storage hoặc số lượng object của cluster. Các nhóm khác sẽ khó triển khai, Pod có thể Pending và dịch vụ quan trọng bị ảnh hưởng.

Kubernetes cung cấp **ResourceQuota** để giới hạn tổng tài nguyên và số object trong một namespace, cùng **LimitRange** để đặt giá trị mặc định và giới hạn cho từng container, Pod hoặc PersistentVolumeClaim. Hai cơ chế bổ sung cho nhau: quota đặt ngân sách tổng ở cấp namespace; LimitRange định hình mức sử dụng của từng workload khi object được tạo.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần biết cách thiết kế ngân sách tài nguyên cho từng nhóm, đặt requests/limits mặc định, giới hạn số Pod và PVC, kiểm soát tài nguyên mở rộng như GPU, và vận hành quota mà vẫn giữ được capacity cho workload quan trọng.

## 1. Vì sao cluster nhiều nhóm cần quota?

Một cluster thường phục vụ nhiều team và workload có đặc tính khác nhau:

- Nhóm API triển khai Deployment và cần CPU/memory ổn định để đáp ứng latency.
- Nhóm data chạy Job lớn, có thể tạo nhiều Pod cùng lúc để xử lý batch.
- Nhóm platform vận hành monitoring, logging, ingress và các thành phần hệ thống.
- Nhóm ML có thể yêu cầu GPU, bộ nhớ lớn hoặc storage dung lượng cao.
- Nhóm thử nghiệm thường tạo Pod tạm thời, PVC và Service trong thời gian ngắn.

Nếu không có giới hạn, một nhóm có thể vô tình hoặc cố ý sử dụng quá nhiều tài nguyên. Ví dụ một CronJob bị cấu hình chạy chồng, mỗi lần tạo 20 Pod; hoặc một người dùng tạo hàng trăm PVC và chiếm hết quota storage. Những workload khác có thể bị từ chối khi tạo object hoặc không còn node phù hợp để scheduling.

Quota tạo ra một hợp đồng sử dụng tài nguyên giữa nền tảng và nhóm:

- Nhóm biết giới hạn được cấp trong namespace.
- Nền tảng có thể dự báo tổng nhu cầu và phát hiện nhóm dùng vượt ngân sách.
- Admission control từ chối object mới khi quota không còn đủ.
- Nhóm phải chủ động đặt requests/limits và quản lý số lượng workload.
- Platform team có cơ sở để phân bổ capacity, theo dõi và điều chỉnh ngân sách.

Quota là một lớp quản trị và admission control. Nó không tự bảo đảm mỗi nhóm có CPU hoặc memory vật lý riêng, cũng không thay thế scheduling, node capacity hay cơ chế ưu tiên.

## 2. Phân biệt ResourceQuota và LimitRange

Hai tài nguyên này có phạm vi và mục tiêu khác nhau:

| Tiêu chí | ResourceQuota | LimitRange |
|---|---|---|
| Phạm vi | Tổng sử dụng trong một namespace | Từng container, Pod hoặc PVC được tạo trong namespace |
| Mục tiêu | Giới hạn ngân sách tổng và số lượng object | Đặt mặc định, mức tối thiểu/tối đa và tỷ lệ limit/request |
| Ví dụ | Namespace team-a được dùng tối đa 20 CPU request và 40Gi memory request | Mỗi container mặc định request 250m CPU, không được vượt 4 CPU |
| Thời điểm tác động | Admission kiểm tra tổng usage khi tạo/cập nhật object liên quan | Admission điền giá trị mặc định và kiểm tra object mới |
| Điều không làm | Không dành trước CPU trên node | Không giới hạn tổng tài nguyên toàn namespace |

Có thể hình dung:

~~~mermaid
flowchart TD
    A["Team gửi Pod / Job / PVC"] --> B["LimitRange"]
    B --> C["Điền default request/limit và kiểm tra min/max"]
    C --> D["ResourceQuota"]
    D --> E{"Namespace còn quota?"}
    E -->|"Không"| F["Admission từ chối object"]
    E -->|"Có"| G["Object được lưu"]
    G --> H["Scheduler tìm node đủ điều kiện"]
    H --> I{"Node capacity và policy phù hợp?"}
    I -->|"Không"| J["Pod Pending"]
    I -->|"Có"| K["Pod được đặt lên node"]
~~~

Một Pod có thể vượt qua LimitRange nhưng vẫn bị từ chối bởi ResourceQuota nếu tổng namespace đã chạm ngưỡng. Ngược lại, namespace còn quota nhưng một container yêu cầu CPU lớn hơn mức tối đa của LimitRange thì object vẫn bị từ chối.

## 3. Requests và limits là nền tảng để tính ngân sách

Kubernetes dùng requests và limits để mô tả nhu cầu và giới hạn tài nguyên của container.

- **CPU request:** lượng CPU scheduler dùng để tính khả năng đặt Pod; cũng ảnh hưởng trọng số tương đối khi node bị contention.
- **CPU limit:** mức CPU tối đa container được sử dụng theo quota/cgroup; vượt mức có thể dẫn đến throttling.
- **Memory request:** lượng memory scheduler dùng để tính khả năng đặt Pod.
- **Memory limit:** giới hạn memory của container; vượt ngưỡng có thể dẫn đến OOMKill.
- **Ephemeral storage request/limit:** khai báo nhu cầu và giới hạn cho writable layer, logs và emptyDir trên filesystem node, tùy cách cấu hình kubelet.

Ví dụ một container có:

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
~~~

Container yêu cầu 0.5 CPU và 512Mi memory để scheduler tính toán. Khi chạy, CPU có thể dùng tối đa 1 core theo quota; memory vượt 1Gi có thể bị OOMKill.

Requests và limits không đồng nghĩa với mức sử dụng thực tế. Một Pod request 1 CPU có thể thường chỉ dùng 200m; một Pod có limit 2 CPU có thể chỉ dùng 500m. Quota thường tính theo requests/limits đã khai báo, không đợi Pod thực sự tiêu thụ hết tài nguyên.

### 3.1. Quota theo requests và limits

ResourceQuota có thể giới hạn tổng CPU/memory requests và limits của Pod trong namespace:

- requests.cpu
- requests.memory
- limits.cpu
- limits.memory

Nếu quota đặt requests.cpu, Pod mới cần có CPU request được xác định để admission tính tổng usage. Nếu quota đặt limits.cpu, Pod mới cần có CPU limit. LimitRange có thể cung cấp defaultRequest và default để tránh người dùng phải khai báo mọi giá trị thủ công.

Cần quyết định rõ chính sách:

- Có bắt buộc mọi container phải khai báo request không?
- Có bắt buộc limit không?
- Có chấp nhận overcommit CPU hay memory ở mức namespace?
- Tỷ lệ limit/request tối đa là bao nhiêu?
- Workload nào được phép không đặt limit vì yêu cầu latency hoặc hiệu năng?

Không nên mặc định rằng CPU limit luôn cần bằng một giá trị thấp. CPU limit quá chặt có thể gây throttling và tăng latency. Memory limit cần được đặt cẩn thận vì vượt limit có thể làm container bị OOMKill.

## 4. ResourceQuota giới hạn tổng tài nguyên trong namespace

ResourceQuota là object namespaced. Nó theo dõi tổng usage của các tài nguyên được khai báo trong trường hard. Khi một request tạo hoặc cập nhật object làm usage vượt hard limit, admission control từ chối request.

Ví dụ ngân sách cho nhóm orders:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: orders-budget
  namespace: team-orders-prod
spec:
  hard:
    requests.cpu: "20"
    requests.memory: 40Gi
    limits.cpu: "40"
    limits.memory: 80Gi
    pods: "60"
    services: "20"
    secrets: "80"
    configmaps: "100"
    persistentvolumeclaims: "20"
    requests.storage: 500Gi
    count/jobs.batch: "30"
    count/cronjobs.batch: "10"
~~~

Quota này đặt giới hạn tổng requests/limits CPU và memory, số Pod, Service, Secret, ConfigMap, PVC, dung lượng storage được yêu cầu và số Job/CronJob. Các giá trị chỉ là ví dụ; cần tính theo capacity thực tế, mức độ quan trọng và số workload dự kiến.

### 4.1. Admission từ chối khi quota không còn đủ

Giả sử namespace có requests.cpu hard là 20 CPU và hiện đã dùng 19 CPU. Một Pod mới khai báo request 2 CPU sẽ làm tổng usage thành 21 CPU, vì vậy API server từ chối tạo Pod do vượt quota.

Thông báo thường cho biết quota nào bị vượt và usage hiện tại so với hard. Người vận hành có thể:

- Giảm requests của workload nếu request khai báo quá cao so với nhu cầu thực.
- Scale down hoặc xóa workload không còn sử dụng.
- Chờ Job/Pod hoàn tất và object được dọn dẹp nếu quota đang đếm object tương ứng.
- Xin điều chỉnh quota qua quy trình phân bổ capacity.
- Chọn namespace hoặc node pool khác nếu chính sách cho phép.

Không nên xóa Pod production hoặc giảm request chỉ để vượt qua quota mà chưa đánh giá ảnh hưởng SLO. Quota cần được điều chỉnh qua quyết định của nhóm sở hữu và platform team.

### 4.2. Thay đổi quota không tự xóa workload đang chạy

Khi giảm hard limit xuống thấp hơn usage hiện tại, Kubernetes không tự động xóa Pod hoặc giảm tài nguyên của container đang chạy. Usage có thể đang lớn hơn hard; những object mới làm usage tăng thêm sẽ bị từ chối cho đến khi usage giảm hoặc quota được điều chỉnh.

Vì vậy, giảm quota là thay đổi chính sách admission, không phải lệnh thu hồi tài nguyên đang dùng. Nếu cần giảm tải ngay, phải scale, pause hoặc dừng workload theo runbook riêng.

### 4.3. Một namespace có thể có nhiều ResourceQuota

Một namespace có thể có nhiều ResourceQuota, ví dụ quota chung và quota riêng theo PriorityClass hoặc scope. Một object cần thỏa tất cả quota áp dụng cho nó. Vì vậy, việc thêm quota mới có thể làm workload trước đây tạo được Pod nay bị từ chối.

Nên quản lý quota bằng template hoặc quy trình hạ tầng có kiểm soát, tránh tạo nhiều quota chồng lấn mà không hiểu tổng hợp usage.

## 5. Giới hạn số lượng object

Tài nguyên API cũng cần quota. Nếu một nhóm tạo quá nhiều object, control plane, scheduler, controller hoặc storage provisioner có thể chịu thêm tải.

ResourceQuota hỗ trợ giới hạn số lượng một số loại object:

| Resource quota key | Đối tượng được đếm |
|---|---|
| pods | Pod |
| services | Service |
| secrets | Secret |
| configmaps | ConfigMap |
| persistentvolumeclaims | PVC |
| replicationcontrollers | ReplicationController |
| count/deployments.apps | Deployment |
| count/statefulsets.apps | StatefulSet |
| count/jobs.batch | Job |
| count/cronjobs.batch | CronJob |
| count/ingresses.networking.k8s.io | Ingress |

Tên resource có nhóm API theo dạng count/resource.group. Cần dùng đúng tên resource mà API server hỗ trợ trong cluster.

Ví dụ, namespace có quota pods là 60. Nếu đã có 60 Pod, một Deployment mới có thể được tạo nhưng ReplicaSet không thể tạo thêm Pod cho đến khi quota còn chỗ. Trạng thái này dễ gây hiểu nhầm vì object Deployment tồn tại nhưng số replica thực tế không đạt mong muốn.

Giới hạn object hữu ích để ngăn vòng lặp tạo Job, CronJob hoặc Pod ngoài kiểm soát. Cần phân biệt quota cho số Job với quota cho số Pod: một Job có thể tạo nhiều Pod retry hoặc parallel, nên giới hạn cả hai khi cần.

## 6. Quota cho storage và PersistentVolumeClaim

Storage quota giúp giới hạn dung lượng PVC mà namespace yêu cầu. Hai key thường gặp:

- requests.storage: tổng dung lượng storage được yêu cầu qua PVC.
- persistentvolumeclaims: số lượng PVC.

Ví dụ:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: storage-budget
  namespace: team-data
spec:
  hard:
    requests.storage: 2Ti
    persistentvolumeclaims: "30"
~~~

Nếu tổng dung lượng PVC đã đạt 2Ti, PVC mới hoặc yêu cầu tăng dung lượng có thể bị từ chối khi làm vượt quota. Nếu đã tạo 30 PVC, yêu cầu PVC mới cũng bị từ chối dù tổng dung lượng chưa dùng hết.

Storage quota đo dung lượng được yêu cầu trong PVC, không nhất thiết là số byte thực tế đã ghi. Nó cũng không thay thế quota hoặc giới hạn ở storage backend. Một volume có thể có quota Kubernetes còn nhưng backend storage đã hết capacity, hoặc backend còn capacity nhưng namespace đã hết quota.

### 6.1. LimitRange cho PVC

LimitRange có thể đặt kích thước tối thiểu/tối đa cho từng PVC:

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: pvc-size-policy
  namespace: team-data
spec:
  limits:
    - type: PersistentVolumeClaim
      min:
        storage: 1Gi
      max:
        storage: 200Gi
~~~

Chính sách này từ chối PVC nhỏ hơn 1Gi hoặc lớn hơn 200Gi. ResourceQuota vẫn kiểm soát tổng storage và số PVC của namespace. Cần cân nhắc StorageClass, volume expansion, topology và chi phí backend khi đặt các giới hạn.

## 7. Quota cho GPU và extended resources

Một số workload yêu cầu tài nguyên mở rộng như GPU, FPGA hoặc thiết bị chuyên dụng. Kubernetes có thể quản lý các extended resources được node công bố và device plugin đăng ký.

Ví dụ quota GPU:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: ml-gpu-budget
  namespace: team-ml
spec:
  hard:
    requests.nvidia.com/gpu: "4"
    pods: "20"
~~~

Namespace team-ml được phép yêu cầu tổng cộng tối đa bốn GPU theo resource name mà cluster công bố. Resource key phụ thuộc device plugin; ví dụ trên giả định node quảng bá nvidia.com/gpu.

Extended resources thường được yêu cầu theo số nguyên và không hỗ trợ overcommit theo cách CPU thông thường. Quota chỉ giới hạn tổng yêu cầu; scheduler vẫn cần node có GPU phù hợp, driver/device plugin hoạt động và các ràng buộc node/taint/affinity được thỏa mãn.

Không đặt quota GPU lớn hơn khả năng node pool nếu mục tiêu là bảo đảm nhóm có thể chạy workload ngay. Ngược lại, nếu quota chỉ là trần admission và có thể chờ node provisioning, cần nói rõ điều đó với nhóm sử dụng.

## 8. LimitRange đặt mặc định và giới hạn cho từng workload

ResourceQuota kiểm soát tổng namespace, nhưng không ngăn một container đơn lẻ yêu cầu quá nhiều CPU hoặc memory nếu tổng quota vẫn còn. LimitRange giải quyết lớp này.

LimitRange hỗ trợ các loại:

- Container: default, defaultRequest, min, max và maxLimitRequestRatio cho container.
- Pod: min/max tổng resource của Pod.
- PersistentVolumeClaim: min/max storage của PVC.

Ví dụ chính sách mặc định cho nhóm API:

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: team-defaults
  namespace: team-orders-prod
spec:
  limits:
    - type: Container
      default:
        cpu: "1"
        memory: 1Gi
      defaultRequest:
        cpu: 250m
        memory: 256Mi
      min:
        cpu: 100m
        memory: 128Mi
      max:
        cpu: "4"
        memory: 8Gi
      maxLimitRequestRatio:
        cpu: "4"
        memory: "2"
    - type: Pod
      max:
        cpu: "8"
        memory: 16Gi
    - type: PersistentVolumeClaim
      min:
        storage: 1Gi
      max:
        storage: 200Gi
~~~

Chính sách minh họa có ý nghĩa:

- Container không khai báo limit sẽ được điền default.
- Container không khai báo request sẽ được điền defaultRequest.
- Request/limit phải nằm trong min và max.
- Limit không được lớn hơn request quá tỷ lệ maxLimitRequestRatio.
- Tổng requests/limits của Pod không vượt mức Pod max.
- PVC phải nằm trong dải storage được cho phép.

Giá trị thực tế cần dựa trên profile ứng dụng và loại workload. Một namespace có thể cần LimitRange riêng cho API, batch hoặc ML; không nên dùng cùng default cho mọi nhóm nếu nhu cầu khác nhau.

### 8.1. Default và defaultRequest khác nhau

- default là giá trị limit mặc định cho container nếu không khai báo limit.
- defaultRequest là giá trị request mặc định nếu không khai báo request.

Nên khai báo cả hai để tránh request và limit bị suy ra theo cách ngoài dự kiến. Nếu namespace có quota requests.cpu nhưng Pod không khai báo request và LimitRange không cung cấp defaultRequest, admission có thể từ chối Pod nếu không có quy tắc defaulting nào khác xác định được request. Khi limit được khai báo mà request bị bỏ trống, Kubernetes có thể dùng limit làm request theo quy tắc defaulting; vì vậy hãy kiểm tra giá trị cuối cùng trên Pod và khai báo defaultRequest rõ ràng nếu muốn ngân sách request thấp hơn limit.

Tương tự, nếu quota có limits.memory mà container không có memory limit, cần có limit trong Pod hoặc LimitRange default phù hợp.

### 8.2. LimitRange không thay đổi Pod đã chạy

LimitRange được áp dụng khi object được tạo hoặc cập nhật qua admission. Khi sửa default hoặc max, các Pod hiện tại không tự động được cập nhật lại. Pod mới sẽ nhận policy mới; Pod cũ cần được thay thế hoặc rollout có kiểm soát nếu muốn áp dụng cấu hình mới.

Nếu thay đổi max thấp hơn resource hiện tại, Pod cũ có thể tiếp tục chạy nhưng việc tạo Pod thay thế có thể bị từ chối. Cần kiểm tra các workload đang dùng trước khi siết policy.

### 8.3. Tránh nhiều LimitRange có default mâu thuẫn

Nếu namespace có nhiều LimitRange cùng đặt default cho một loại resource, không nên dựa vào thứ tự xử lý để dự đoán giá trị nào được áp dụng. Hãy duy trì một bộ default rõ ràng cho mỗi namespace và review thay đổi tập trung. Có thể dùng policy engine hoặc template để tạo LimitRange nhất quán.

## 9. Kết hợp ResourceQuota và LimitRange cho từng nhóm

Một mô hình phổ biến là cấp namespace riêng cho mỗi team hoặc mỗi môi trường, sau đó áp dụng một cặp ResourceQuota và LimitRange.

Ví dụ nhóm orders có hai namespace:

| Namespace | Mục tiêu | Quota minh họa |
|---|---|---|
| team-orders-dev | Phát triển và thử nghiệm | 4 CPU request, 8Gi memory request, tối đa 20 Pod |
| team-orders-prod | Dịch vụ production | 20 CPU request, 40Gi memory request, tối đa 60 Pod |

Namespace dev có ngân sách nhỏ hơn và có thể dùng PriorityClass thấp. Namespace production có ngân sách lớn hơn và cần capacity dự phòng. Không nên dùng chung namespace dev/prod nếu cần tách quyền, Secret, quota và policy vận hành.

Cặp policy cho namespace production có thể gồm:

1. ResourceQuota đặt tổng CPU/memory/storage/object.
2. LimitRange đặt default request/limit và min/max.
3. RBAC giới hạn nhóm nào được tạo workload và sửa quota.
4. ResourceQuota không cho nhóm tự sửa ngân sách của chính mình.
5. Monitoring cảnh báo khi usage tiến gần hard limit.
6. Quy trình request tăng quota có owner, lý do và thời hạn.

Namespace là đơn vị quản trị thuận tiện, nhưng không phải ranh giới bảo mật tuyệt đối. Vẫn cần RBAC, NetworkPolicy, Pod Security Admission, Secret policy và node isolation theo threat model.

## 10. Quota theo scope và PriorityClass

Một namespace có thể cần ngân sách khác nhau cho Pod thuộc các nhóm ưu tiên khác nhau. ResourceQuota hỗ trợ scope và scopeSelector để chỉ áp dụng quota cho một tập Pod phù hợp.

Ví dụ quota chỉ tính Pod có PriorityClass production-critical:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: critical-workload-budget
  namespace: team-orders-prod
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    pods: "20"
  scopeSelector:
    matchExpressions:
      - scopeName: PriorityClass
        operator: In
        values:
          - production-critical
~~~

Quota này chỉ áp dụng cho Pod có priorityClassName khớp production-critical. Pod thuộc PriorityClass khác không tiêu thụ quota scope này, nhưng vẫn có thể bị một ResourceQuota không có scope giới hạn.

Các scope thường dùng gồm:

- BestEffort: Pod không khai báo requests/limits.
- NotBestEffort: Pod không thuộc QoS BestEffort.
- Terminating: Pod có activeDeadlineSeconds.
- NotTerminating: Pod không có activeDeadlineSeconds.
- PriorityClass: Pod có PriorityClass tương ứng.

ScopeSelector cho phép chọn theo điều kiện như In, NotIn, Exists hoặc DoesNotExist tùy scope được hỗ trợ. Không phải mọi quota key đều có thể kết hợp tùy ý với mọi scope; cần kiểm tra API server và tài liệu phiên bản Kubernetes đang chạy.

PriorityClass không tự tạo quota và không tự dành trước CPU/memory. Nó ảnh hưởng thứ tự scheduling và khả năng preemption; ResourceQuota scope chỉ giới hạn mức sử dụng được phép của nhóm Pod có priority tương ứng.

## 11. Quota không phải reservation hoặc bảo đảm capacity

Đây là điểm quan trọng khi vận hành nhiều nhóm: ResourceQuota giới hạn tổng resource request/limit trong namespace, nhưng không dành riêng một phần CPU hoặc memory vật lý cho namespace đó.

Có ba lớp cần phân biệt:

| Lớp | Câu hỏi | Cơ chế |
|---|---|---|
| Admission budget | Nhóm có được phép tạo thêm workload theo ngân sách không? | ResourceQuota và LimitRange |
| Scheduling capacity | Pod có thể được đặt lên node nào còn đủ allocatable không? | Scheduler, requests, affinity, taints/tolerations |
| Runtime isolation | Workload có tranh chấp tài nguyên với workload khác không? | cgroups, limits, QoS, node pool và policy |

Ví dụ namespace có quota requests.cpu là 20 CPU nhưng cluster không còn node nào đủ capacity. Pod vẫn Pending dù namespace còn quota. Ngược lại, cluster có CPU trống nhưng namespace đã hết quota; admission vẫn từ chối Pod mới.

### 11.1. Tổng quota có thể lớn hơn capacity vật lý

Một tổ chức có thể cấp quota tổng cho các namespace lớn hơn tổng capacity cluster nếu chấp nhận overcommit và hiểu rằng không phải mọi nhóm dùng hết ngân sách cùng lúc. Tuy nhiên, nếu tất cả workload đồng thời đạt request, scheduler không thể đặt hết Pod.

Với dịch vụ quan trọng, cần tính kịch bản peak và failure domain:

- Bao nhiêu CPU/memory cần giữ cho system workload?
- Có bao nhiêu node allocatable sau khi trừ DaemonSet và platform components?
- Nếu mất một node hoặc zone, workload production còn đủ capacity không?
- HPA maxReplicas và Deployment maxSurge có làm vượt ngân sách không?
- Batch có thể bị trì hoãn hoặc preempt khi production cần capacity không?

Quota là giới hạn trên, không phải cam kết tài nguyên. Nếu cần reservation hoặc isolation mạnh, phải kết hợp node pool, node affinity, taints/tolerations, capacity planning và cơ chế cloud node provisioning.

### 11.2. Requests, limits và QoS

Kubernetes phân loại Pod thành Guaranteed, Burstable hoặc BestEffort dựa trên requests/limits CPU và memory của các container theo quy tắc QoS. QoS ảnh hưởng cách kubelet lựa chọn Pod khi node gặp memory pressure; nó không thay thế quota và không bảo đảm Pod Guaranteed luôn được chạy nếu node mất.

- Guaranteed: mọi container có CPU và memory request/limit, và request bằng limit cho từng resource tương ứng.
- BestEffort: không container nào khai báo CPU hoặc memory request/limit.
- Burstable: các trường hợp còn lại có request hoặc limit.

Một namespace có ResourceQuota requests.cpu/memory thường buộc workload khai báo request, qua đó tránh Pod BestEffort không được kiểm soát. Tuy nhiên, cần đặt quota và LimitRange phù hợp để không vô tình buộc mọi container phải có limit quá thấp.

## 12. Phân bổ quota theo team và môi trường

ResourceQuota tích hợp sẵn của Kubernetes chỉ áp dụng trong từng namespace; nó không tự cộng usage của nhiều namespace thành một ngân sách cấp tổ chức. Nếu cần giới hạn tổng cho cả một team có nhiều namespace hoặc cho toàn cluster, platform team cần thêm policy/controller, admission webhook hoặc cơ chế quản trị cấp nền tảng để tổng hợp và áp dụng ngân sách đó. Không nên giả định các ResourceQuota riêng lẻ tự chia sẻ một hard limit chung.

Một quy trình phân bổ có thể bắt đầu từ tổng capacity allocatable và mức ưu tiên dịch vụ:

1. Trừ capacity cho hệ điều hành, kubelet, runtime, DaemonSet và platform services.
2. Xác định headroom cho rollout, HPA burst và node failure.
3. Dành ngân sách cho workload production có SLO.
4. Cấp ngân sách cho staging/dev và batch theo mức độ quan trọng.
5. Đặt giới hạn storage, PVC, Job và object count.
6. Đặt ngưỡng cảnh báo trước khi usage chạm hard.
7. Review quota theo chu kỳ dựa trên usage và kế hoạch phát triển.

Ví dụ bảng phân bổ minh họa:

| Nhóm | CPU request quota | Memory request quota | Pods | PVC storage |
|---|---:|---:|---:|---:|
| Platform | 12 CPU | 24Gi | 40 | 200Gi |
| Orders production | 20 CPU | 40Gi | 60 | 500Gi |
| Orders development | 4 CPU | 8Gi | 20 | 100Gi |
| Data batch | 10 CPU | 32Gi | 50 | 1Ti |
| ML | 8 GPU requests* | 64Gi | 30 | 500Gi |

*GPU quota dùng extended resource key phù hợp với device plugin, không phải CPU quota. Các con số là ví dụ; cần đối chiếu capacity và tải thực tế trước khi áp dụng.

Không nên chia đều quota cho mọi team. Nhóm production có thể cần headroom lớn hơn; nhóm batch có thể được phép dùng capacity còn trống nhưng phải throttle khi online workload cần tài nguyên. Ngân sách cần dựa trên SLO, lịch sử sử dụng, mức độ quan trọng và khả năng scale.

### 12.1. Ai được thay đổi quota?

Thông thường, platform team hoặc cluster administrator sở hữu ResourceQuota và LimitRange. Team ứng dụng có thể được phép tạo Deployment, Job và PVC trong ngân sách nhưng không được tự nâng quota hoặc sửa LimitRange để vượt policy.

RBAC cần giới hạn quyền update/patch ResourceQuota và LimitRange. Nếu mọi developer đều có quyền sửa quota namespace, ngân sách không còn là cơ chế kiểm soát hữu hiệu.

Có thể dùng GitOps để quản lý quota/LimitRange dưới dạng manifest đã review. Quy trình thay đổi cần ghi nhận owner, lý do, phạm vi namespace, thời hạn và ảnh hưởng đến các team khác.

## 13. Quan sát usage và cảnh báo trước khi hết quota

ResourceQuota có status hard và used. Có thể kiểm tra:

~~~bash
kubectl get resourcequota -n team-orders-prod
kubectl describe resourcequota orders-budget -n team-orders-prod
kubectl get limitrange -n team-orders-prod
kubectl describe limitrange team-defaults -n team-orders-prod
~~~

Theo dõi các nhóm chỉ số:

- Tỷ lệ used/hard cho requests.cpu và requests.memory.
- Số Pod, Job, CronJob, Service và PVC so với quota.
- Storage requested và PVC pending.
- Số lần admission bị từ chối vì exceeded quota.
- Pod Pending do thiếu node capacity dù quota còn.
- HPA desired/current replicas và số Pod không schedule được.
- Quota usage theo thời gian để phát hiện tăng trưởng bất thường.

Nên đặt cảnh báo ở các ngưỡng như 70%, 85% và 95% tùy mức độ quan trọng, để team có thời gian điều chỉnh trước khi bị từ chối. Các ngưỡng này chỉ là gợi ý; cần dựa vào tốc độ tăng usage và thời gian phê duyệt quota.

### 13.1. Phân biệt hết quota với thiếu node capacity

Hai tình huống có biểu hiện khác nhau:

- Admission từ chối tạo Pod vì quota: Pod object có thể không được tạo; event/error trả về quota exceeded.
- Pod đã tạo nhưng Pending vì thiếu node: object tồn tại; scheduler báo FailedScheduling do Insufficient cpu/memory, taint, affinity hoặc topology constraint.

Đừng tăng quota để sửa lỗi thiếu node nếu cluster không có capacity hoặc node pool không thể mở rộng. Ngược lại, thêm node không giải quyết được namespace đã hết quota.

## 14. Quy trình xử lý khi workload bị từ chối vì quota

Khi developer báo không scale được Deployment hoặc không tạo được Job, hãy kiểm tra theo trình tự:

### Bước 1: Xác định object bị từ chối

Đọc thông báo từ API server hoặc CI/CD. Tìm tên ResourceQuota, resource key và usage/hard được báo. Xác định object là Pod, PVC, Job, Service hay object khác.

### Bước 2: Kiểm tra quota và LimitRange

~~~bash
kubectl describe resourcequota -n team-orders-prod
kubectl describe limitrange -n team-orders-prod
~~~

Xem hard, used và resource nào đã chạm giới hạn. Kiểm tra LimitRange có default hoặc max/min khiến object bị từ chối không.

### Bước 3: Kiểm tra requests/limits trong workload

~~~bash
kubectl get deployment orders-api -n team-orders-prod -o yaml
kubectl get jobs -n team-orders-prod
kubectl get pods -n team-orders-prod -o wide
~~~

Kiểm tra mỗi container có request/limit đúng không, sidecar có được tính không, replica hoặc parallelism có tăng đột biến không.

### Bước 4: Kiểm tra object cũ và workload không còn sử dụng

Xem Pod/Job/CronJob/PVC nào còn tồn tại. Object đã hoàn tất nhưng chưa được dọn dẹp có thể tiếp tục chiếm quota object count. Không xóa PVC hoặc Secret chỉ vì chúng chiếm quota nếu chưa xác nhận dữ liệu và owner.

### Bước 5: Xác định cần tối ưu hay tăng ngân sách

Nếu requests khai báo quá cao, điều chỉnh theo số đo. Nếu batch chạy chồng, giới hạn concurrency. Nếu nhu cầu hợp lệ đã tăng, yêu cầu platform team tăng quota sau khi kiểm tra cluster capacity.

### Bước 6: Xác minh sau thay đổi

Tạo lại workload hoặc scale theo mức tăng đã thống nhất. Kiểm tra quota used, Pod scheduling, HPA và SLO. Nếu Pod được admission nhưng Pending, tiếp tục điều tra scheduler và node capacity.

## 15. Ví dụ chính sách hoàn chỉnh cho một nhóm

Một nhóm orders có namespace production, cần API, worker nền và PVC. Có thể triển khai một ResourceQuota tổng và một LimitRange mặc định:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: team-orders-prod
spec:
  hard:
    requests.cpu: "20"
    requests.memory: 40Gi
    limits.cpu: "40"
    limits.memory: 80Gi
    pods: "60"
    count/deployments.apps: "20"
    count/jobs.batch: "30"
    count/cronjobs.batch: "10"
    services: "20"
    secrets: "80"
    configmaps: "100"
    persistentvolumeclaims: "20"
    requests.storage: 500Gi
---
apiVersion: v1
kind: LimitRange
metadata:
  name: team-defaults
  namespace: team-orders-prod
spec:
  limits:
    - type: Container
      default:
        cpu: "1"
        memory: 1Gi
      defaultRequest:
        cpu: 250m
        memory: 256Mi
      min:
        cpu: 100m
        memory: 128Mi
      max:
        cpu: "4"
        memory: 8Gi
      maxLimitRequestRatio:
        cpu: "4"
        memory: "2"
    - type: Pod
      max:
        cpu: "8"
        memory: 16Gi
    - type: PersistentVolumeClaim
      min:
        storage: 1Gi
      max:
        storage: 200Gi
~~~

Manifest này cần được review với workload thực tế. Ví dụ API có thể cần CPU request cao hơn default; worker batch có thể cần memory lớn hơn; sidecar cũng tiêu thụ quota. LimitRange max Pod 8 CPU có nghĩa tổng requests/limits của Pod phải nằm trong mức cho phép, nên phải kiểm tra tổng container và sidecar.

Nếu nhóm có nhiều loại workload rất khác nhau, có thể tách namespace hoặc dùng policy riêng thay vì tạo một LimitRange quá rộng. Việc tách namespace giúp tách quota và quyền quản trị, nhưng tăng số lượng policy cần quản lý.

## 16. Các lỗi thiết kế quota thường gặp

- **Chỉ đặt ResourceQuota mà không có LimitRange:** workload có thể không khai báo request/limit nhất quán; quota requests có thể khiến admission từ chối Pod thiếu request.
- **Chỉ đặt LimitRange mà không có ResourceQuota:** mỗi Pod bị giới hạn nhưng tổng số Pod vẫn có thể tăng không kiểm soát.
- **Đặt quota bằng tổng capacity danh nghĩa:** quên trừ system workload, DaemonSet và headroom.
- **Coi quota là reservation:** namespace còn quota nhưng scheduler vẫn có thể không tìm được node.
- **Đặt CPU limit quá thấp:** workload bị throttling và latency tăng dù quota còn.
- **Memory request/limit không thực tế:** request quá thấp gây scheduling dày, limit quá thấp gây OOM.
- **Quên object count:** Job, Secret, ConfigMap hoặc PVC tăng không kiểm soát.
- **Quên storage quota:** nhóm có thể tạo nhiều PVC hoặc yêu cầu dung lượng lớn.
- **Không giới hạn GPU:** một team có thể yêu cầu toàn bộ extended resource dù node pool có ít GPU.
- **Nhiều LimitRange đặt default khác nhau:** hành vi admission khó dự đoán.
- **Cho team quyền sửa quota của chính mình:** mất kiểm soát ngân sách và khả năng dự báo.
- **Tăng quota để sửa Pod Pending:** nếu nguyên nhân là thiếu node, taint hoặc affinity thì tăng quota không giúp.
- **Giảm quota mà không xem workload hiện tại:** Pod cũ vẫn chạy nhưng rollout hoặc scale mới có thể bị chặn.
- **Không theo dõi quota usage:** team chỉ phát hiện hết ngân sách khi deploy hoặc scale thất bại.

## 17. Checklist triển khai chính sách đa nhóm

- [ ] Mỗi team/environment có namespace và owner rõ ràng.
- [ ] ResourceQuota giới hạn CPU/memory requests và limits theo ngân sách.
- [ ] Có quota cho Pod, Job, CronJob, PVC, storage và object cần kiểm soát.
- [ ] Extended resources như GPU có quota riêng.
- [ ] LimitRange đặt defaultRequest/default phù hợp cho container.
- [ ] LimitRange min/max và maxLimitRequestRatio phản ánh profile workload.
- [ ] Team không có quyền tự nâng quota nếu không được ủy quyền.
- [ ] Tổng quota được so với node allocatable và capacity dự phòng.
- [ ] Có cảnh báo usage trước khi chạm hard limit.
- [ ] Có quy trình request tăng quota và review định kỳ.
- [ ] Kiểm tra HPA, rollout maxSurge và Job parallelism trong ngân sách.
- [ ] Kiểm tra quota object count để tránh rác API.
- [ ] Kiểm tra PVC/storage backend và volume topology.
- [ ] Thử nghiệm cả lỗi quota admission lẫn Pod Pending do scheduler.
- [ ] Có runbook xử lý quota exceeded và owner chịu trách nhiệm.

## 18. Câu hỏi tự kiểm tra

1. ResourceQuota và LimitRange khác nhau về phạm vi và thời điểm tác động như thế nào?
2. Vì sao ResourceQuota requests.cpu không đồng nghĩa nhóm đã được dành trước CPU vật lý?
3. Khi quota có requests.cpu nhưng Pod không khai báo request, điều gì có thể xảy ra?
4. default và defaultRequest trong LimitRange khác nhau ra sao?
5. ResourceQuota có tự xóa Pod đang chạy khi usage vượt hard sau khi quota bị giảm không?
6. Vì sao cần giới hạn cả số Job lẫn số Pod trong namespace?
7. requests.storage và persistentvolumeclaims kiểm soát hai khía cạnh nào của storage?
8. Quota GPU dựa trên resource name nào và scheduler còn cần điều kiện gì?
9. scopeSelector theo PriorityClass giúp tách ngân sách workload như thế nào?
10. Vì sao tổng quota của các namespace có thể lớn hơn capacity cluster nhưng vẫn tiềm ẩn rủi ro?
11. Làm sao phân biệt admission từ chối vì hết quota với Pod Pending do thiếu node?
12. Vì sao team ứng dụng không nên tự có quyền sửa ResourceQuota và LimitRange?

Thiết lập quota và giới hạn mặc định cho nhiều nhóm là cách biến capacity của cluster thành ngân sách có thể quản trị. ResourceQuota kiểm soát tổng requests, limits, storage và số object trong namespace; LimitRange đặt mặc định và giới hạn cho từng workload. Hai cơ chế chỉ phát huy hiệu quả khi đi cùng requests/limits hợp lý, RBAC, capacity planning, node scheduling và cảnh báo usage. Khi mỗi nhóm hiểu rõ ngân sách, quyền thay đổi và quy trình xin bổ sung tài nguyên, cluster có thể phục vụ nhiều workload hơn mà vẫn kiểm soát được tranh chấp và rủi ro ảnh hưởng chéo.

