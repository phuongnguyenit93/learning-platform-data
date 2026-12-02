# Kiểm thử giới hạn tài nguyên và cách ứng dụng phản ứng khi thiếu tài nguyên

Trong cluster Kubernetes, nhiều workload cùng chia sẻ CPU, memory, storage và tài nguyên của node. Một container có thể chạy tốt khi tải thấp nhưng trở nên chậm, bị OOMKilled hoặc bị eviction khi tải tăng hay node thiếu tài nguyên. Nếu không khai báo requests và limits hợp lý, một workload có thể chiếm phần lớn tài nguyên của node và làm ảnh hưởng các workload khác.

Kiểm thử giới hạn tài nguyên giúp xác nhận ba điều: scheduler có đủ thông tin để đặt workload đúng node; runtime có giới hạn mức tiêu thụ phù hợp; và ứng dụng vẫn phản ứng có kiểm soát khi bị throttling, thiếu memory, mất dung lượng đĩa hoặc bị giảm capacity. Mục tiêu không chỉ là làm container chạm limit, mà là đo hành vi của toàn hệ thống trước, trong và sau khi tài nguyên bị giới hạn.

## 1. Requests và limits điều khiển điều gì?

Kubernetes dùng `resources.requests` và `resources.limits` ở từng container để hỗ trợ scheduling và kiểm soát mức sử dụng tài nguyên khi chạy.

| Khai báo | Tác dụng chính | Không có nghĩa là |
| --- | --- | --- |
| CPU request | Scheduler dùng giá trị này để tính tài nguyên cần cho Pod; runtime dùng request trong một số cơ chế phân bổ CPU tương đối | CPU được dành riêng tuyệt đối và luôn có thể chạy đủ tốc độ trong mọi tình huống |
| CPU limit | Giới hạn lượng CPU container có thể dùng trong một khoảng thời gian; thường được thực thi bằng quota của Linux cgroups | Container sẽ bị kill khi vượt limit |
| Memory request | Scheduler dùng để tính khả năng đặt Pod; ảnh hưởng QoS và quyết định xử lý khi node thiếu memory | Container luôn được bảo đảm có đúng lượng memory này tại runtime |
| Memory limit | Giới hạn memory cgroup của container; vượt ngưỡng có thể kích hoạt OOM kill | Toàn bộ Pod được bảo đảm không bao giờ vượt tổng limit nếu có nhiều container |
| Ephemeral-storage request | Scheduler dùng để tính nhu cầu storage tạm của Pod trên node | Dung lượng filesystem được cấp riêng cho Pod |
| Ephemeral-storage limit | Kubelet theo dõi mức dùng storage tạm và có thể eviction Pod khi vượt giới hạn | Mọi loại ghi dữ liệu trên node đều được chặn tức thời như memory cgroup |

CPU được đo bằng đơn vị core: `1` tương đương một CPU logic theo cách Kubernetes biểu diễn, `500m` tương đương nửa CPU và `100m` tương đương một phần mười CPU. Memory thường khai báo theo byte với hậu tố nhị phân như `Mi`, `Gi`; `128Mi` là 128 mebibyte.

Ví dụ:

~~~yaml
resources:
  requests:
    cpu: "250m"
    memory: "256Mi"
  limits:
    cpu: "1"
    memory: "512Mi"
~~~

Trong ví dụ, scheduler tính Pod cần 250 millicore và 256 MiB memory cho container. Khi chạy, container có thể dùng CPU cao hơn request nếu node còn khả năng và không vượt limit 1 CPU; memory có thể tăng tới limit 512 MiB trước khi có nguy cơ OOM kill.

## 2. CPU thiếu: throttling và độ trễ

CPU là tài nguyên có thể chia sẻ theo thời gian. Khi container có CPU request thấp, scheduler vẫn có thể đặt nhiều workload lên cùng node dựa trên tổng request và allocatable. Khi tải tăng, các container cạnh tranh CPU thực tế.

Nếu container có CPU limit, cgroup quota giới hạn thời gian CPU được dùng trong mỗi chu kỳ. Khi dùng hết quota trước khi chu kỳ tiếp theo bắt đầu, tiến trình bị throttling và phải chờ. Container thường vẫn Running; biểu hiện dễ thấy là throughput giảm, latency tăng và queue dài hơn.

### Dấu hiệu CPU throttling

- CPU usage thường chạm gần mức limit trong thời gian tải cao.
- Số chu kỳ CPU bị throttling hoặc tỷ lệ thời gian throttled tăng.
- Request latency tăng dù process chưa crash.
- Queue hoặc số request đang chờ tăng.
- Liveness probe có thể timeout nếu ứng dụng không được cấp CPU đủ nhanh.
- Autoscaler có thể tăng replica nếu metric và policy được cấu hình phù hợp, nhưng scale mới cần thời gian.

CPU request không phải hard cap. Nếu node còn CPU rảnh, container có thể dùng vượt request tới giới hạn của nó hoặc phần CPU khả dụng khi không đặt limit. Tuy nhiên, không nên dựa vào CPU rảnh để đáp ứng SLO vì các workload khác có thể tăng tải bất kỳ lúc nào.

### CPU request và CPU limit khác nhau trong vận hành

| Cấu hình | Hành vi có thể thấy |
| --- | --- |
| Request thấp, limit cao | Dễ được schedule trên node đã có nhiều workload; có thể burst CPU khi còn dư nhưng cạnh tranh mạnh khi node bận |
| Request cao, limit cao | Scheduler dành nhiều capacity theo accounting; workload có vị trí scheduling tốt hơn nhưng có thể làm giảm khả năng đặt Pod khác |
| Request bằng limit | CPU được tính theo mức cao hơn khi schedule và có quota tương ứng; không đồng nghĩa CPU vật lý luôn rảnh |
| Có request, không có limit | Scheduler vẫn tính nhu cầu; container có thể dùng CPU rảnh vượt request và cạnh tranh với workload khác |
| Không có request | Scheduler có thể xem nhu cầu CPU là rất thấp hoặc nhận default từ LimitRange; dễ overcommit nếu namespace không đặt default |

Không có một quy tắc rằng CPU limit luôn phải bằng request. Với một số dịch vụ latency-sensitive, đội vận hành có thể chọn request đủ thực tế và không đặt CPU limit để tránh throttling, nhưng phải có capacity planning và cơ chế bảo vệ node. Với workload chia sẻ cluster nhiều tenant, CPU limit có thể cần thiết để hạn chế noisy neighbor.

## 3. Memory thiếu: OOMKilled và node MemoryPressure

Memory khác CPU ở chỗ tiến trình không thể bị “chờ tới chu kỳ sau” khi đã hết vùng nhớ được phép dùng. Khi container vượt memory limit, kernel có thể chọn tiến trình trong cgroup đó để OOM kill. Kubernetes thường ghi nhận trạng thái kết thúc có reason `OOMKilled`; container có thể được restart theo restart policy của Pod.

Một Pod có thể tiếp tục ở trạng thái Running sau khi container bị OOMKilled và khởi động lại. Vì vậy, chỉ nhìn `kubectl get pods` có thể không thấy đầy đủ vấn đề; cần xem restart count, last termination state và event.

### Memory request không phải memory reservation tuyệt đối

Scheduler dùng memory request để quyết định Pod có phù hợp với node hay không. Khi workload thực tế dùng nhiều hơn request, node có thể rơi vào MemoryPressure. Kubelet có thể eviction Pod để bảo vệ node.

Nếu container không có memory limit, nó có thể dùng nhiều memory hơn dự kiến và góp phần làm node thiếu memory. Nếu nhiều container cùng vượt request, node pressure có thể ảnh hưởng nhiều workload, kể cả workload không phải nguyên nhân duy nhất gây thiếu tài nguyên.

### Phân biệt OOMKilled và Evicted

| Trạng thái / dấu hiệu | Nguyên nhân thường gặp | Phạm vi |
| --- | --- | --- |
| Container reason `OOMKilled` | Container vượt memory cgroup limit hoặc bị kernel OOM killer chọn trong tình huống tương ứng | Container/cgroup; container có thể restart trong cùng Pod |
| Pod reason `Evicted` | Kubelet eviction manager giải phóng tài nguyên node khi vượt ngưỡng pressure | Pod bị kết thúc; controller có thể tạo Pod mới trên node khác |
| Node `MemoryPressure=True` | Node memory thấp theo ngưỡng kubelet | Có thể ảnh hưởng nhiều Pod trên node |
| Container `CrashLoopBackOff` | Container liên tục thoát và bị restart với backoff; nguyên nhân có thể là OOM hoặc lỗi ứng dụng | Trạng thái restart của container, không phải nguyên nhân gốc |

Không kết luận OOM chỉ từ `CrashLoopBackOff`. Hãy kiểm tra `lastState.terminated.reason`, exit code, events và log của lần chạy trước.

## 4. QoS classes và eviction

Kubernetes phân loại Pod theo Quality of Service (QoS): `Guaranteed`, `Burstable` hoặc `BestEffort`. QoS được xác định từ requests và limits CPU/memory của tất cả container trong Pod.

| QoS class | Điều kiện khái quát | Đặc điểm |
| --- | --- | --- |
| Guaranteed | Mọi container đều khai báo CPU và memory request/limit, và request bằng limit cho từng tài nguyên | Mức bảo đảm accounting cao nhất trong các QoS class; vẫn có thể bị ảnh hưởng bởi node failure hoặc các giới hạn khác |
| Burstable | Không đạt Guaranteed nhưng ít nhất một container có request hoặc limit CPU/memory | Có request để scheduler tính nhu cầu; mức dùng có thể dao động |
| BestEffort | Không container nào khai báo CPU hoặc memory request/limit | Không có nhu cầu CPU/memory được khai báo; dễ chịu tác động khi node thiếu tài nguyên |

QoS không phải thứ tự eviction duy nhất. Khi node-pressure eviction xảy ra, kubelet xếp hạng Pod theo các yếu tố: trước hết là Pod có đang dùng vượt request hay không; tiếp theo là Priority (Pod ưu tiên thấp hơn bị xếp trước); sau đó là mức sử dụng tương đối so với request (mức vượt cao hơn bị xếp trước khi các yếu tố trước tương đương). Workload BestEffort thường dễ bị ảnh hưởng vì không có request; nhưng không nên chỉ nhìn QoS để dự đoán chính xác Pod nào sẽ bị eviction.

### Priority và preemption không giống node-pressure eviction

`PriorityClass` cho phép scheduler ưu tiên Pod quan trọng hơn. Khi không có node đủ tài nguyên, scheduler có thể preempt Pod ưu tiên thấp để tạo chỗ cho Pod ưu tiên cao, nếu policy cho phép. Đây là hành vi scheduling.

Node-pressure eviction là hành động kubelet trên node để giải phóng tài nguyên khi node vượt ngưỡng pressure. Hai cơ chế có mục tiêu và điều kiện khác nhau. PodDisruptionBudget chủ yếu bảo vệ voluntary disruption qua eviction API; không nên xem PDB là bảo đảm ngăn node-pressure eviction hoặc node failure.

## 5. Ephemeral storage, inode và PID pressure

CPU và memory không phải nguồn tài nguyên duy nhất cần kiểm thử.

### Ephemeral storage

Pod có thể sử dụng dung lượng đĩa tạm cho writable container layer, log và `emptyDir` (trừ cấu hình memory-backed). Khi node filesystem hoặc image filesystem thiếu dung lượng, kubelet có thể đặt `DiskPressure=True` và eviction Pod.

Khai báo request/limit:

~~~yaml
resources:
  requests:
    ephemeral-storage: "1Gi"
  limits:
    ephemeral-storage: "2Gi"
~~~

`emptyDir.sizeLimit` có thể giới hạn dung lượng volume tạm cụ thể:

~~~yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 512Mi
~~~

Giới hạn và cách đo phụ thuộc filesystem layout, kubelet configuration và loại volume. `emptyDir.medium: Memory` sử dụng memory-backed tmpfs và tiêu thụ memory của Pod; không nên coi nó là disk quota.

### Inode pressure

Filesystem có thể còn nhiều byte trống nhưng hết inode do ứng dụng tạo hàng triệu file nhỏ. Khi đó, ghi file mới thất bại dù `df -h` vẫn hiển thị dung lượng còn. Cần theo dõi inode usage và số lượng file, không chỉ dung lượng byte.

### PID pressure

Một workload tạo quá nhiều process hoặc thread có thể làm node chạm giới hạn PID. Kubelet có thể báo `PIDPressure=True`; khi cgroup hoặc giới hạn PID của node bị chạm, thao tác tạo process mới có thể thất bại và workload hoặc node có thể mất ổn định. Kubernetes không có request/limit PID chuẩn trong trường `resources` như CPU và memory; giới hạn số process mỗi Pod thường được cấu hình ở kubelet/runtime, ví dụ `podPidsLimit`, cùng các giới hạn PID của host. Không giả định PID pressure được xử lý giống memory/disk eviction; cần kiểm tra cấu hình node và hành vi thực tế. Ứng dụng cần giới hạn worker/thread pool, child process và concurrency.

## 6. Khai báo resource cho workload và namespace

### Deployment với requests, limits và probes

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: commerce
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: example.com/commerce/checkout-api:1.2.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "256Mi"
              ephemeral-storage: "256Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
              ephemeral-storage: "1Gi"
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
~~~

Các giá trị trong ví dụ là điểm bắt đầu để thử nghiệm, không phải sizing mặc định cho mọi API. Cần đo mức dùng thực tế ở tải bình thường và tải đỉnh rồi điều chỉnh.

### ResourceQuota giới hạn tổng tài nguyên namespace

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: commerce-budget
  namespace: commerce
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    requests.ephemeral-storage: 20Gi
    limits.ephemeral-storage: 40Gi
    pods: "40"
~~~

ResourceQuota giới hạn tổng requests/limits hoặc số object trong namespace. Nếu quota cạn, API server có thể từ chối tạo hoặc cập nhật Pod/Workload template với lỗi quota exceeded. Đây là admission rejection, khác với container đang chạy bị OOM hoặc node bị eviction.

### LimitRange đặt default và biên cho container

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: commerce
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "100m"
        memory: "128Mi"
      default:
        cpu: "500m"
        memory: "512Mi"
      min:
        cpu: "50m"
        memory: "64Mi"
      max:
        cpu: "2"
        memory: "2Gi"
~~~

LimitRange có thể áp dụng default request/limit và kiểm tra min/max. Khi LimitRange tự thêm default, Pod có thể nhận giá trị tài nguyên mà manifest không khai báo trực tiếp. Cần kiểm tra object đã được admission mutate sau khi tạo.

ResourceQuota và LimitRange giúp quản trị multi-team, nhưng cấu hình quá thấp có thể khiến workload không schedule hoặc rollout bị chặn. Cần tính cả surge replicas trong rolling update và workload batch.

## 7. Ứng dụng nên phản ứng thế nào khi thiếu tài nguyên?

Giới hạn ở tầng container chỉ kiểm soát mức tiêu thụ. Ứng dụng cần tự bảo vệ để lỗi tài nguyên không lan thành sự cố toàn hệ thống.

### Khi CPU bị throttling

- Giới hạn concurrency theo số worker thực sự có thể chạy.
- Đặt queue có giới hạn; không giữ request chờ vô hạn.
- Dùng timeout và deadline cho request nội bộ.
- Trả response quá tải có kiểm soát khi queue đầy, ví dụ HTTP 429 hoặc 503 phù hợp contract.
- Ưu tiên request quan trọng và loại bỏ tác vụ phụ khi cần.
- Theo dõi latency và throttling ratio, không chỉ CPU utilization trung bình.

### Khi memory gần cạn

- Giới hạn kích thước cache và hỗ trợ eviction policy.
- Giới hạn request body, batch size, page size và số kết quả giữ trong memory.
- Dùng streaming hoặc xử lý theo chunk thay vì tải toàn bộ dữ liệu.
- Giới hạn số request đồng thời và số worker.
- Giải phóng buffer, object lớn và connection đúng vòng đời.
- Tránh retry làm giữ lại nhiều bản sao payload hoặc tạo thêm memory pressure.

### Khi queue hoặc dependency quá tải

- Áp dụng backpressure để producer giảm tốc độ khi consumer không theo kịp.
- Giới hạn queue depth và thời gian lưu message.
- Dùng circuit breaker khi dependency liên tục timeout hoặc trả lỗi.
- Dùng bulkhead để một dependency không chiếm hết thread/connection pool.
- Chuyển tác vụ phụ sang xử lý bất đồng bộ nếu semantics cho phép.
- Có dead-letter queue và retry policy có giới hạn cho message lỗi.

### Khi storage tạm cạn

- Giới hạn kích thước file upload và log rotation.
- Xóa file tạm theo TTL và khi tác vụ hoàn tất.
- Dùng streaming upload/download và tránh giữ bản sao không cần thiết.
- Giới hạn số file nhỏ và theo dõi inode.
- Ghi dữ liệu bền vững vào storage được thiết kế cho dữ liệu đó, không dùng container writable layer như kho lâu dài.

## 8. Readiness, liveness và startup probe khi tài nguyên thiếu

Khi CPU bị throttling hoặc node thiếu memory, probe có thể timeout dù ứng dụng chưa chết. Cấu hình probe quá chặt có thể tạo restart loop:

1. CPU bị throttling khiến event loop phản hồi chậm.
2. Liveness probe timeout.
3. Kubelet restart container.
4. Ứng dụng khởi động lại, tạo thêm CPU/memory pressure.
5. Các replica còn lại nhận thêm traffic và tiếp tục quá tải.

Readiness phù hợp để tạm ngừng gửi traffic tới Pod không thể phục vụ. Liveness chỉ nên kiểm tra tiến trình cần restart khi không thể tự phục hồi. Startup probe dành cho ứng dụng khởi động chậm để liveness/readiness không kiểm tra quá sớm.

Không tăng timeout probe vô hạn để che giấu thiếu tài nguyên. Hãy đo thời gian phản hồi ở tải bình thường và tải stress, sau đó đặt ngưỡng có khoảng dự phòng. Probe endpoint nên nhẹ, tránh truy vấn database nặng hoặc cấp phát memory lớn trong mỗi lần kiểm tra.

## 9. Autoscaling có thể giúp gì và không giải quyết được gì?

Horizontal Pod Autoscaler (HPA) tăng hoặc giảm replica dựa trên metric. Với CPU utilization dạng phần trăm request, CPU request cần được khai báo để HPA tính tỷ lệ sử dụng. Nếu request thiếu, metric utilization có thể không xác định cho container tương ứng.

HPA có thể giúp khi:

- Tải tăng có thể chia đều qua nhiều replica.
- Dependency phía sau còn capacity.
- Scheduler có node đủ tài nguyên hoặc Cluster Autoscaler có thể mở rộng node pool.
- Ứng dụng stateless hoặc có cơ chế chia sẻ state phù hợp.

HPA không tự giải quyết:

- Một request đơn lẻ cần nhiều memory hơn limit.
- Database hoặc broker đã quá tải.
- CPU throttling do node không còn CPU và cluster không thể scale node.
- Workload stateful không thể chia nhỏ.
- Queue không có backpressure hoặc retry storm.
- Thiếu quota namespace hoặc giới hạn node pool.

Khi HPA tăng replica, tổng requests tăng theo. Nếu ResourceQuota hoặc cluster capacity không đủ, Pod có thể Pending. Cần thử nghiệm cả giới hạn namespace, node allocatable và capacity của dependency.

VPA có thể đề xuất hoặc điều chỉnh requests/limits tùy mode và cấu hình; việc cập nhật có thể cần restart Pod. Không dùng VPA và HPA cùng điều khiển một metric CPU/memory theo cách gây xung đột. Phải hiểu rõ metric và ownership của từng autoscaler.

## 10. Thiết kế ma trận kiểm thử tài nguyên

Một kế hoạch test tốt cần mô tả giả thuyết, tải, giới hạn, tín hiệu quan sát và tiêu chí dừng.

| Kịch bản | Tác nhân thử nghiệm | Tín hiệu cần quan sát | Kết quả mong đợi |
| --- | --- | --- | --- |
| CPU saturation | Tăng request rate hoặc tạo CPU workload có kiểm soát | CPU usage, throttling, latency, queue depth | Throughput giảm có dự đoán; ứng dụng shed load trước khi sụp đổ |
| CPU limit quá thấp | Đặt limit thấp hơn mức cần ở peak | Throttling periods, p95/p99 latency | Xác định ngưỡng limit làm SLO không đạt |
| Memory vượt limit | Cấp phát memory vượt giới hạn trong Pod thử nghiệm riêng | Working set, OOMKilled, restart count | OOM được phát hiện, workload không làm sập node |
| Node MemoryPressure | Tạo tải memory trên node thử nghiệm tới ngưỡng được kiểm soát | Node condition, eviction events, Pod priority | Kubelet bảo vệ node và workload quan trọng được ưu tiên theo policy |
| Ephemeral storage gần đầy | Ghi file tạm trong giới hạn test | Filesystem bytes, inode, DiskPressure, Evicted | Ứng dụng xử lý lỗi ghi và dọn dữ liệu tạm |
| PID pressure | Tăng số process/thread có giới hạn | PID usage, PIDPressure, fork errors | Ứng dụng giới hạn worker/process và cảnh báo |
| Namespace quota cạn | Tạo workload đến ResourceQuota | Admission response, quota usage, Pending Pods | Tạo mới bị từ chối rõ ràng; workload hiện tại vẫn được quan sát |
| HPA scale out | Tăng tải theo bậc | Desired/current replicas, Pending Pods, node capacity | Replica tăng trong giới hạn và dependency không quá tải |
| Recovery | Bỏ tải hoặc xóa workload test | Recovery time, restart, queue drain, error rate | Ứng dụng trở lại baseline và không giữ backlog vô hạn |

### Tiêu chí thành công nên đo được

- p95/p99 latency không vượt SLO đã thống nhất quá thời gian cho phép.
- Error rate và số request bị shed nằm trong ngưỡng đã định.
- Không có OOM/eviction ngoài phạm vi workload thử nghiệm.
- Replica quan trọng tiếp tục Ready và node không mất khả năng phục vụ.
- Queue depth có giới hạn và backlog được xử lý sau khi tải giảm.
- Recovery time đạt RTO nội bộ.
- Không có dữ liệu mất hoặc xử lý trùng ngoài semantics đã chấp nhận.

## 11. Thực hiện kiểm thử CPU và memory trong namespace thử nghiệm

Tạo namespace riêng để giới hạn quota và tránh ảnh hưởng workload thật:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: resource-lab
~~~

Áp dụng ResourceQuota cho namespace:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: lab-budget
  namespace: resource-lab
spec:
  hard:
    requests.cpu: "2"
    requests.memory: 2Gi
    limits.cpu: "4"
    limits.memory: 3Gi
    requests.ephemeral-storage: 512Mi
    limits.ephemeral-storage: 1Gi
    pods: "10"
~~~

### Thử CPU throttling

Tạo Pod thử nghiệm có CPU limit thấp và chạy vòng lặp tính toán:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: cpu-pressure
  namespace: resource-lab
spec:
  restartPolicy: Never
  containers:
    - name: burn
      image: python:3.12-alpine
      command:
        - python
        - -c
        - "while True: pass"
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "200m"
          memory: "128Mi"
~~~

Quan sát CPU usage và throttling. Có thể tăng số Pod thử nghiệm hoặc chạy load test qua HTTP để đánh giá ảnh hưởng tới service thực. Không tăng số lượng vô hạn; dừng khi đạt tiêu chí dừng đã định.

### Thử OOM trong Pod riêng

Ví dụ dưới đây cấp phát khoảng 256 MiB trong container có memory limit 128 MiB. Container có thể bị OOMKilled. Chỉ chạy trong namespace và node pool dành cho test:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: memory-pressure
  namespace: resource-lab
spec:
  restartPolicy: Never
  containers:
    - name: allocate
      image: python:3.12-alpine
      command:
        - python
        - -c
        - "import time; data = bytearray(256 * 1024 * 1024); print(len(data)); time.sleep(300)"
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "500m"
          memory: "128Mi"
~~~

Sau khi chạy, kiểm tra reason kết thúc, exit code, event và restart count. Kết quả có thể khác đôi chút tùy kernel, runtime và overhead của process; mục tiêu là xác nhận hành vi OOM ở container đã giới hạn, không phải gây MemoryPressure cho node.

### Thử ephemeral-storage eviction

Pod sau ghi khoảng 160 MiB vào writable layer trong khi limit là 64 MiB. Kubelet theo dõi mức dùng ephemeral storage và có thể eviction Pod khi phát hiện vượt limit. Việc phát hiện không nhất thiết xảy ra tức thời; kết quả phụ thuộc local storage monitoring và filesystem layout của node.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: disk-pressure
  namespace: resource-lab
spec:
  restartPolicy: Never
  containers:
    - name: writer
      image: busybox:1.36
      command:
        - sh
        - -c
        - "dd if=/dev/zero of=/tmp/payload.bin bs=1M count=160; sleep 300"
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
          ephemeral-storage: "16Mi"
        limits:
          cpu: "200m"
          memory: "64Mi"
          ephemeral-storage: "64Mi"
~~~

Chỉ dùng trên node pool dành cho test và xác nhận kubelet đang đo local ephemeral storage theo filesystem layout của cluster. Nếu node không hỗ trợ accounting tương ứng, limit có thể không được thực thi như kỳ vọng; vẫn cần theo dõi dung lượng, inode và DiskPressure ở cấp node.

### Quan sát kết quả

~~~bash
kubectl get pods -n resource-lab -o wide
kubectl describe pod memory-pressure -n resource-lab
kubectl get events -n resource-lab --sort-by=.metadata.creationTimestamp
kubectl top pod -n resource-lab
kubectl top node
kubectl describe node <node-name>
kubectl get resourcequota,limitrange -n resource-lab
~~~

`kubectl top` cần Metrics Server hoặc nguồn metrics tương thích. Nó hiển thị snapshot usage, không thay thế metric lịch sử để phân tích throttling, peak memory hoặc p99 latency.

Sau khi ghi nhận kết quả, xóa workload test và namespace nếu không cần giữ lại:

~~~bash
kubectl delete pod cpu-pressure memory-pressure disk-pressure -n resource-lab --ignore-not-found
kubectl delete namespace resource-lab
~~~

## 12. Theo dõi metric và log

Nên kết hợp metric ở container, Pod, node và ứng dụng.

| Lớp | Metric/tín hiệu | Ý nghĩa |
| --- | --- | --- |
| CPU container | CPU usage, throttled periods, throttled seconds | Phân biệt thiếu CPU thực tế với throttling do limit |
| Memory container | Working set, RSS, memory limit, OOM count | Nhận biết memory tăng dần và khoảng cách tới limit |
| Pod | Restart count, last termination reason, phase, Ready condition | Phát hiện OOM, CrashLoopBackOff, Pending hoặc Evicted |
| Node | CPU/memory allocatable, MemoryPressure, DiskPressure, PIDPressure | Nhận biết node-level contention |
| Storage | Ephemeral bytes, inode usage, container log size | Phát hiện filesystem pressure trước khi ghi thất bại |
| Scheduler | Pending Pods, scheduling failures, insufficient cpu/memory | Phát hiện request vượt capacity hoặc constraint không thỏa |
| Application | p50/p95/p99 latency, error rate, throughput, queue depth, worker saturation | Xác định tác động thực tế tới người dùng |
| Autoscaling | HPA desired/current replicas, metric availability, scaling events | Kiểm tra scale có phản ứng đúng và kịp thời không |

Một số Prometheus metric phổ biến có thể gồm:

- `container_cpu_usage_seconds_total`
- `container_cpu_cfs_throttled_periods_total`
- `container_cpu_cfs_periods_total`
- `container_memory_working_set_bytes`
- `kube_pod_container_status_restarts_total`
- `kube_pod_container_status_last_terminated_reason`
- `kube_pod_status_reason`
- `kube_node_status_condition`

Tên và mức sẵn có phụ thuộc cAdvisor, kubelet, kube-state-metrics, runtime, cgroup version và cấu hình Prometheus. Không giả định mọi metric đều có trên mọi cluster.

### Alert nên dựa trên triệu chứng và xu hướng

- CPU throttling ratio cao kéo dài kèm p95/p99 latency tăng.
- Memory working set tiến sát limit và tăng liên tục.
- OOMKilled hoặc restart count tăng bất thường.
- Node MemoryPressure/DiskPressure/PIDPressure kéo dài.
- Pod Pending do insufficient resources.
- Ephemeral storage hoặc inode gần ngưỡng eviction.
- HPA không scale dù tải tăng hoặc replica mới Pending.
- Queue depth tăng liên tục và thời gian drain vượt mục tiêu.

CPU utilization cao đơn lẻ chưa chắc là sự cố nếu throughput và latency vẫn đạt SLO. Tương tự, memory usage cao nhưng ổn định dưới limit có thể là hành vi bình thường của cache. Cần kết hợp nhiều tín hiệu và ngữ cảnh workload.

## 13. Phân tích kết quả và điều chỉnh resource

Sau mỗi lần test, đối chiếu requests/limits với usage ở tải bình thường, tải đỉnh và khi dependency gặp lỗi.

### Khi CPU throttling làm SLO không đạt

1. Kiểm tra throttling ratio và latency có tương quan theo thời gian không.
2. Xác định CPU request có quá thấp khiến scheduler đặt quá nhiều workload trên node không.
3. Kiểm tra CPU limit có quá chặt so với burst cần thiết không.
4. Tối ưu thuật toán, concurrency và queue trước khi chỉ tăng limit.
5. Thử tăng request/limit hoặc bỏ limit trong môi trường kiểm soát rồi đo lại.
6. Xác nhận node pool có đủ allocatable CPU khi nhiều replica cùng tăng tải.

### Khi OOMKilled

1. Xác nhận reason trong `lastState.terminated`.
2. Đối chiếu working set, heap, cache, request concurrency và memory limit.
3. Tìm memory leak hoặc allocation không giới hạn.
4. Giảm batch size, cache cap hoặc concurrency.
5. Điều chỉnh request/limit theo số đo và capacity node.
6. Chạy lại test dài hơn để kiểm tra memory có tăng dần theo thời gian không.

### Khi bị Evicted

1. Kiểm tra Pod reason, event và Node condition.
2. Xác định memory, disk, inode hay PID pressure.
3. Xem usage so với requests, PriorityClass và các Pod cùng node.
4. Xác định Pod nào tạo pressure và liệu node có đủ capacity dự phòng.
5. Sửa resource requests/limits, dọn storage, giới hạn process hoặc mở rộng node pool.
6. Xác minh Pod thay thế được schedule và dữ liệu không bị hỏng.

Không tăng request cho mọi Pod một cách máy móc. Request quá cao làm scheduler khó đặt workload, gây Pending và tăng chi phí node. Request quá thấp làm overcommit và tăng nguy cơ pressure. Cần dùng dữ liệu quan sát và phân loại workload.

## 14. Kiểm thử theo từng giai đoạn

Một quy trình có thể lặp lại:

1. **Đặt giả thuyết:** ví dụ CPU limit 200m làm p99 vượt 500 ms khi tải đạt 100 request/giây.
2. **Ghi baseline:** số replica, node capacity, requests/limits, latency, throughput, error rate và queue depth.
3. **Giới hạn blast radius:** dùng namespace, quota, node pool và workload test riêng.
4. **Tăng tải theo bậc:** bắt đầu thấp, tăng từng bước và giữ mỗi bước đủ lâu để metric ổn định.
5. **Tạo fault có kiểm soát:** CPU throttling, memory allocation, disk fill nhỏ hoặc giảm replica/node capacity theo kịch bản.
6. **Quan sát:** ghi metric container, node, scheduler, application và event.
7. **Dừng theo tiêu chí:** ngừng khi đạt ngưỡng lỗi, node pressure hoặc giới hạn an toàn đã đặt.
8. **Khôi phục:** xóa workload test, giảm tải, chờ queue drain và xác nhận node condition trở lại bình thường.
9. **So sánh:** đối chiếu kết quả với SLO, RTO và giả thuyết ban đầu.
10. **Cập nhật cấu hình:** điều chỉnh requests/limits, concurrency, autoscaling và alert rồi chạy lại.

### Kiểm thử tăng tải và thiếu tài nguyên khác nhau

- Load test tăng request tới ứng dụng để đo năng lực thực tế.
- Stress test chủ động tiêu thụ một tài nguyên để kiểm tra giới hạn.
- Soak test giữ tải trong thời gian dài để phát hiện memory leak, file descriptor leak hoặc backlog tích tụ.
- Fault injection tạo lỗi có kiểm soát như OOM trong Pod test, node drain trong môi trường staging hoặc giảm capacity.

Không dùng một bài stress test đơn lẻ để kết luận workload production-ready. Cần kết hợp tải đại diện, thời gian đủ dài và tình huống phục hồi.

## 15. Bảo vệ cluster khi chạy thử

Kiểm thử thiếu tài nguyên có thể ảnh hưởng node và workload khác nếu blast radius không được giới hạn. Trước khi chạy:

- Dùng staging hoặc node pool dành riêng cho thử nghiệm.
- Đặt ResourceQuota và LimitRange cho namespace test.
- Giới hạn số Pod, CPU, memory và ephemeral storage tối đa.
- Đặt timeout và tự động dọn workload thử nghiệm.
- Không chạy thử OOM hoặc disk exhaustion trên node đang giữ replica duy nhất của dịch vụ quan trọng.
- Theo dõi node conditions và dừng ngay nếu pressure lan ra ngoài namespace test.
- Bảo đảm có đủ replica dự phòng và capacity để phục hồi.
- Không chạy thử nghiệm ghi/xóa dữ liệu trên volume production.

PodDisruptionBudget không phải cơ chế cô lập stress test và không ngăn mọi dạng node pressure. Quota cũng không bảo đảm mọi loại tài nguyên node đều được giới hạn hoàn toàn; cần theo dõi CPU, memory, disk, inode và PID ở cấp node.

## 16. Những nhầm lẫn thường gặp

- **CPU limit thấp làm container OOMKilled:** không đúng. CPU limit thường gây throttling; OOM liên quan memory pressure.
- **CPU request là CPU được dành riêng tuyệt đối:** không đúng. Scheduler dùng request để tính placement; CPU thực tế vẫn được chia sẻ.
- **Memory request là giới hạn memory runtime:** không đúng. Memory limit mới đặt ngưỡng cgroup cho container; request chủ yếu phục vụ scheduling và QoS.
- **Pod Running nghĩa là không có vấn đề tài nguyên:** không đúng. Container có thể bị restart nhiều lần hoặc đang throttled.
- **CrashLoopBackOff luôn do OOM:** không đúng. Cần kiểm tra reason, exit code, log và event.
- **OOMKilled và Evicted là cùng một lỗi:** không đúng. OOMKilled thường là container vượt memory cgroup limit; Evicted là Pod bị kubelet loại khỏi node do pressure.
- **Guaranteed Pod không bao giờ bị eviction:** không đúng. Node failure, pressure nghiêm trọng và các điều kiện khác vẫn có thể ảnh hưởng Pod.
- **PDB ngăn mọi Pod bị eviction:** không đúng. PDB chủ yếu điều khiển voluntary disruptions và không bảo vệ khỏi mọi sự cố node.
- **HPA luôn giải quyết được CPU/memory thiếu:** không đúng. Scale cần metric, API, scheduler capacity và dependency phía sau còn chịu tải.
- **Tăng limit luôn sửa được ứng dụng chậm:** không đúng. Bottleneck có thể là code, lock, I/O, database, network hoặc concurrency.
- **Node còn disk bytes thì không thể DiskPressure:** không đúng. Inode có thể cạn trước dung lượng byte.
- **ResourceQuota giới hạn mức dùng CPU tức thời của toàn namespace:** không đúng. Quota chủ yếu giới hạn tổng requests/limits và object count; runtime enforcement vẫn nằm ở cgroup/kubelet.

## Tự kiểm tra

**Tình huống 1:** Container có CPU request 100m và limit 200m. Khi tải tăng, CPU usage thường chạm 200m, p99 latency tăng và container không restart. Nguyên nhân có thể là gì? Cần kiểm tra metric nào?

**Tình huống 2:** Pod có memory request 256Mi và limit 512Mi. Container bị restart với reason `OOMKilled`. Những nguyên nhân và bước kiểm tra nào cần thực hiện?

**Tình huống 3:** Node báo `MemoryPressure=True`, một Pod bị `Evicted` dù container chưa vượt memory limit. Vì sao điều này có thể xảy ra?

**Tình huống 4:** Một Pod BestEffort và một Pod Burstable cùng node. Có thể kết luận chắc chắn Pod BestEffort sẽ luôn bị eviction trước không? Những yếu tố nào khác cần xét?

**Tình huống 5:** HPA tăng từ 3 lên 10 replica nhưng nhiều Pod Pending do insufficient memory. Vì sao tăng replica không làm throughput tăng?

**Tình huống 6:** Filesystem còn 20% dung lượng nhưng ứng dụng không tạo được file mới. Cần kiểm tra chỉ số nào ngoài disk bytes?

**Tình huống 7:** Liveness probe bắt đầu timeout khi CPU throttling tăng. Vì sao tăng failureThreshold đơn thuần có thể chưa giải quyết được nguyên nhân gốc?

Gợi ý trả lời:

1. Có thể CPU quota gây throttling. Kiểm tra CPU usage, throttled periods/seconds, throttling ratio, p95/p99 latency và queue depth.
2. Xem `lastState.terminated.reason`, exit code, event, working set, heap/cache, concurrency và memory limit. Tìm allocation đột biến hoặc leak; giảm batch/concurrency hoặc điều chỉnh sizing dựa trên số đo.
3. Node có thể thiếu memory tổng thể dù container chưa vượt limit riêng. Kubelet eviction manager xét node pressure và nhiều yếu tố như usage so với request, Priority và mức dùng tương đối.
4. Không thể kết luận chỉ từ QoS. Cần xét usage so với request, Pod Priority, node pressure và chính sách eviction.
5. Scheduler không tìm được node có allocatable memory đáp ứng requests; replica mới không chạy nên capacity phục vụ không tăng. Cần thêm node capacity, giảm request hợp lý hoặc giảm tải.
6. Kiểm tra inode usage, số lượng file, filesystem mount và giới hạn storage tạm.
7. Liveness timeout có thể do CPU thiếu hoặc probe quá nặng; tăng threshold chỉ trì hoãn restart. Cần xử lý throttling, concurrency, probe cost và capacity.

Kiểm thử resource limits phải xác nhận cả giới hạn của container lẫn cách ứng dụng và cluster phản ứng khi chạm giới hạn. Kết quả tốt là workload giảm tải hoặc phục hồi có kiểm soát, node vẫn ổn định, dữ liệu được bảo vệ và các chỉ số SLO trở về baseline sau khi thử nghiệm kết thúc.
