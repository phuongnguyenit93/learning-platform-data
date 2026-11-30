# Request, limit và bố trí tài nguyên cho Pod trên Alibaba Cloud ACK

> **Chương:** Triển khai và vận hành Kubernetes  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Bối cảnh:** Triển khai Java/Spring Boot trên Alibaba Cloud Container Service for Kubernetes (ACK), kết hợp ECS node pools, VPC, ALB, RDS, OSS, RAM, giám sát và kiểm soát chi phí. Bài học tập trung vào cách khai báo **CPU, memory, ephemeral storage**, hiểu quyết định đặt Pod của scheduler, chọn node phù hợp và xử lý những xung đột giữa hiệu năng, độ sẵn sàng và mật độ tài nguyên.

## 1. Bài toán: Pod không chạy dù cụm còn máy

Một nhóm triển khai `order-service` Spring Boot lên ACK. Mỗi Pod có:

- `requests.cpu: 1500m` và `requests.memory: 3Gi`.
- `limits.cpu: 2` và `limits.memory: 4Gi`.
- Deployment yêu cầu 6 replicas.

Trong một cụm có nhiều node, dashboard hiển thị CPU đang dùng trung bình chỉ 20%, nhưng vài Pod vẫn báo `Pending` với event `Insufficient cpu` hoặc `Insufficient memory`. Nhóm định tăng CPU limit để “có thêm chỗ chạy”, nhưng điều đó không giải quyết vấn đề.

Nguyên nhân: **scheduler chủ yếu dựa vào tài nguyên đã yêu cầu (*requests*) và tài nguyên có thể cấp phát (*allocatable*) trên từng node**, không đơn thuần dựa vào CPU/RAM đang dùng tại thời điểm quan sát. Thêm vào đó còn có điều kiện về node selector, affinity, taints, volumes, topology và quotas.

Một Pod khác chạy được nhưng gặp `OOMKilled` khi xử lý file ảnh lớn dù máy chủ còn nhiều RAM: container đã chạm **memory limit**. Một Pod thứ ba chạy chậm do **CPU throttling** khi đụng CPU limit, mặc dù không bị restart.

Ba triệu chứng này đòi hỏi ba cách chẩn đoán khác nhau.

**Kết quả học tập:** sau bài học, bạn có thể:

1. Phân biệt `requests` và `limits` cho CPU, memory, ephemeral storage.
2. Hiểu cách scheduler tính khả năng đặt Pod trên node, bao gồm tài nguyên của container, init container và overhead.
3. Giải thích `Pending`, `OOMKilled`, `Evicted`, CPU throttling và lớp QoS của Pod.
4. Chọn request/limit cho Spring Boot với JVM container awareness, heap/native memory và thread pool.
5. Sử dụng node pools, node affinity, taints/tolerations, topology spread constraints và PDB để bố trí workload an toàn trên ACK.
6. Liên hệ HPA, Vertical Pod Autoscaler, Cluster Autoscaler và các cơ chế mở rộng node theo tính năng được bật.
7. Thiết kế lab, đo metric thực tế, tính sơ bộ capacity và kiểm soát chi phí.

**Phạm vi:** nguyên tắc Kubernetes phổ biến, minh họa trong ACK. Các add-on, thành phần autoscaling, cách tính resource cho một số tính năng mới, managed node pools, instance types, quota và phiên bản Kubernetes **phụ thuộc cấu hình/Region/phiên bản ACK thực tế**. Không tự coi các số liệu trong bài là giới hạn mặc định của Alibaba Cloud; kiểm chứng bằng `kubectl` và tài liệu chính thức của cụm đang dùng.

## 2. Các khái niệm nền tảng

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Node** | Máy có thể chạy Pod, thường là ECS hoặc hạ tầng compute do ACK quản lý | Node pool gồm các ECS thuộc VPC |
| **Pod** | Đơn vị được scheduler bố trí, gồm một hoặc nhiều container | Một Pod `order-service` với app và sidecar |
| **Resource request** | Mức tài nguyên dùng làm tín hiệu scheduling và một số cơ chế phân bổ | `cpu: 500m`, `memory: 1Gi` |
| **Resource limit** | Giới hạn mức sử dụng tài nguyên của container theo cơ chế runtime/kernel | `cpu: "1"`, `memory: 2Gi` |
| **Capacity** | Tổng tài nguyên node khai báo | 4 vCPU, 8 GiB RAM |
| **Allocatable** | Phần tài nguyên node có thể dùng để scheduling Pods sau khi trừ các phần dự trữ | Có thể nhỏ hơn 4 CPU/8 GiB |
| **Actual usage** | Tài nguyên tiến trình đang dùng tại thời điểm đo | CPU 0,3 core, memory working set 650 MiB |
| **Node pressure** | Điều kiện node thiếu tài nguyên thực như memory, disk hoặc PID | `MemoryPressure`, `DiskPressure` |
| **QoS class** | Nhóm chất lượng dịch vụ của Pod dựa trên CPU/memory requests và limits | `Guaranteed`, `Burstable`, `BestEffort` |

### 2.1. Request không phải lượng CPU/RAM được cấp cứng

`requests.cpu: 500m` nghĩa là container yêu cầu tương đương **0,5 CPU core** cho việc lên lịch; nó không có nghĩa kernel “đặt riêng vĩnh viễn một nửa CPU” và không được dùng thêm. Khi node còn tài nguyên, container có thể sử dụng nhiều CPU hơn request nếu không bị giới hạn bởi quota/CPU limit và cơ chế điều phối khác.

`requests.memory: 1Gi` là tín hiệu để scheduler và hệ thống đánh giá sức chứa. Nó **không phải giới hạn cứng**: nếu memory limit là `2Gi`, container có thể dùng hơn 1 GiB cho tới mức limit và tình trạng node. Khả năng bị OOM hoặc evict còn phụ thuộc nguồn áp lực, kernel/cgroup, QoS và priority.

### 2.2. Limit không thay scheduler request

CPU limit ảnh hưởng lượng CPU container được dùng theo quota khi hệ thống thực thi; memory limit ảnh hưởng ngưỡng bị xử lý khi dùng vượt. **Tăng limit không tự làm Pod Pending có nơi để chạy**, trừ khi có default request/điều chỉnh manifest kéo theo thay đổi request.

Một lưu ý đặc biệt: khi **có limit nhưng không khai báo request**, cơ chế admission/defaulting của Kubernetes có thể đặt request bằng limit nếu không có default khác được áp dụng. Khi đó việc tăng limit có thể **gián tiếp tăng request** và khiến Pod khó schedule hơn. Vì vậy luôn kiểm tra **Pod spec sau admission**, đừng chỉ nhìn manifest lưu trong Git.

## 3. Đơn vị CPU và memory

### 3.1. CPU: `m` là millicore

```yaml
resources:
  requests:
    cpu: "250m"    # 0,25 CPU
  limits:
    cpu: "1000m"   # 1 CPU
```

- `1000m = 1 CPU`.
- `500m = 0,5 CPU`.
- `250m = 0,25 CPU`.
- `cpu: "2"` nghĩa là 2 CPU.

CPU request/limit được tính bằng đơn vị xử lý logic theo quan điểm Kubernetes. Nó không bảo đảm một CPU vật lý chuyên biệt hay loại trừ hoàn toàn ảnh hưởng từ noisy neighbor, CPU topology hoặc cơ chế runtime.

### 3.2. Memory: `Mi` và `Gi`

```yaml
resources:
  requests:
    memory: "512Mi"
  limits:
    memory: "1Gi"
```

- `1Gi = 1024Mi`; `Mi` và `Gi` là đơn vị nhị phân.
- `1G` và `1M` theo hậu tố thập phân không bằng `1Gi`/`1Mi`.
- Không viết `memory: 1m` khi muốn 1 MiB: `m` ở quantity có nghĩa milli-unit, rất khác với `Mi`.
- JVM heap là một phần của bộ nhớ container; tổng dùng thực còn có metaspace, thread stacks, native/direct buffers, JIT, libc, agent và filesystem page cache được tính theo chính sách cgroup.

### 3.3. Ephemeral storage

Kubernetes có thể theo dõi và giới hạn `ephemeral-storage` dùng cho một số dữ liệu lưu cục bộ theo cơ chế kubelet/runtime, thường gồm writable container layers, logs và `emptyDir` dựa trên disk. Không đồng nghĩa mọi kiểu storage/PV đều được tính như nhau.

```yaml
resources:
  requests:
    ephemeral-storage: "1Gi"
  limits:
    ephemeral-storage: "3Gi"
```

Trong ACK/ECS, cần hiểu root disk của node, thư mục container runtime, log và volume loại `emptyDir`. Nếu một job ghi file tạm lớn, chỉ tăng memory limit không giải quyết được `ephemeral-storage` hoặc `DiskPressure`.

**Giới hạn theo khả năng node:** việc đo/giới hạn local ephemeral storage phụ thuộc filesystem layout và cấu hình kubelet. Đừng giả định mọi mount hay mọi `emptyDir` đều được đếm đúng nếu node có layout không được hỗ trợ.

## 4. Luồng scheduler: chọn node trước khi Pod chạy

```mermaid
flowchart TD
    Spec["Deployment / Pod spec\nrequests + affinity + volumes"] --> Admit["API admission\nLimitRange, ResourceQuota, policy"]
    Admit --> Pending["Pod chưa có node"]
    Pending --> Filter["Scheduler filter\nresource/taint/affinity/topology/PV"]
    Filter --> Fits{"Có node phù hợp?"}
    Fits -->|Không| Wait["Pending + Events\nvd: Insufficient memory"]
    Fits -->|Có| Score["Scheduler score\nưu tiên node phù hợp"]
    Score --> Bind["Bind Pod vào node"]
    Bind --> Kubelet["kubelet tạo container"]
    Kubelet --> Runtime["Container runtime + cgroups"]
    Runtime --> Ready["Startup/readiness/Service routing"]
```

Scheduler có nhiều plugin/chiến lược được cấu hình theo cụm. Sơ đồ là luồng **khái quát**, không phải danh sách đầy đủ thuật toán hoặc cam kết chọn node cố định.

### 4.1. Node Capacity khác Node Allocatable

Ví dụ một ECS có 4 vCPU và 8 GiB RAM. Một số tài nguyên được dành cho hệ điều hành, kubelet và các thành phần hệ thống. Node có thể quảng bá `allocatable` chỉ khoảng **3,5 CPU và 7 GiB** trong một cấu hình giả định.

```text
Node Capacity:
  cpu:        4
  memory:     8Gi

Node Allocatable (giả định minh họa):
  cpu:        3500m
  memory:     7Gi

Đã có các Pod khác trên node:
  sum(requests.cpu):     2600m
  sum(requests.memory):  5Gi

Khoảng còn cho scheduling (đơn giản hóa):
  cpu:        3500m - 2600m = 900m
  memory:     7Gi - 5Gi = 2Gi
```

Pod cần `cpu: 1` và `memory: 1Gi` vẫn **không đặt được** trên node này vì request CPU 1000m vượt 900m còn lại, dù mức sử dụng CPU thực đang thấp. Đừng lấy tổng CPU trống giữa nhiều node để kết luận một Pod lớn có thể được xếp; Pod phải đáp ứng constraints trên **một node phù hợp** trừ các cơ chế phân phối ứng dụng cấp cao.

### 4.2. Công thức kiểm tra sơ bộ

Với mỗi node ứng viên, một điều kiện về tài nguyên có thể mô tả:

```text
sum(effective Pod requests đã được xếp trên node)
+ effective requests của Pod mới
<= Node Allocatable
```

Thực tế có thêm extended resources (ví dụ GPU), `pods` capacity, ephemeral storage, init containers, Pod overhead, topology, volume affinity, taints, scheduling gates và các plugin khác. Đây là phép kiểm tra **cần**, chưa chắc **đủ** để Pod được bố trí.

### 4.3. Không dùng `kubectl top` để giải thích một mình trạng thái Pending

`kubectl top nodes` hiển thị usage quan sát theo Metrics Server, không phải bảng quyết định của scheduler. Khi Pod Pending:

```bash
kubectl get pods -n shop -o wide
kubectl describe pod <pending-pod-name> -n shop

# Xem Capacity, Allocatable, các request đã phân bổ và Events của node
kubectl describe node <node-name>
```

Cần đọc `Events` tại Pod và `Allocated resources` tại node. Nếu Metrics Server chưa sẵn sàng, `kubectl top` có thể không hoạt động; điều này không có nghĩa node không có tài nguyên.

## 5. Cách tính effective resource request của một Pod

Một Pod có thể gồm nhiều app containers, init containers và overhead theo RuntimeClass. Scheduler không chỉ nhìn requests của container Java đầu tiên.

### 5.1. Nhiều container thường chạy đồng thời

Giả sử Pod chứa:

| Container | CPU request | Memory request |
| --- | ---: | ---: |
| Spring Boot | 500m | 768Mi |
| Log/telemetry sidecar | 100m | 128Mi |
| **Tổng app containers** | **600m** | **896Mi** |

Với các app containers đồng thời, request thông thường được **cộng** ở cấp Pod. Nếu team quên resource của sidecar, số replica kỳ vọng sẽ không phù hợp thực tế.

### 5.2. Init container truyền thống

Init container thông thường chạy trước app và thường tuần tự theo thứ tự. Trong mô hình cơ bản, effective request từng resource được tính từ giá trị lớn hơn giữa:

- Tổng request các app containers.
- Request cao nhất của init containers thông thường.

Ví dụ:

```text
Tổng app requests:  cpu 600m, memory 896Mi
Init A requests:    cpu 200m, memory 256Mi
Init B requests:    cpu 900m, memory 1Gi

Effective request cơ bản:
  cpu    = max(600m, 900m) = 900m
  memory = max(896Mi, 1Gi) = 1Gi
```

Nếu có **native sidecar containers** sử dụng restartable init containers, hoặc Pod overhead từ RuntimeClass, cách tính effective request cần xét hành vi chồng lấn trong các phase init và quy tắc Kubernetes tương ứng. Không áp công thức `max` đơn giản cho mọi loại init/sidecar trong mọi phiên bản Kubernetes. Hãy kiểm tra **Pod spec được admission và scheduler xử lý** trên phiên bản ACK đang chạy.

### 5.3. Pod overhead và runtime

Khi RuntimeClass có `overhead`, Pod có thể cần cộng phần tài nguyên đó vào effective request. Điều này đặc biệt đáng chú ý với sandboxed runtime và khi tính mật độ Pod trên node. Nếu một Pod request 600m/896Mi và overhead khác 0, scheduler không thể tính như Pod chỉ dùng 600m/896Mi.

### 5.4. Namespace limits/quota không thay tính request

`ResourceQuota` và `LimitRange` là cơ chế admission ở namespace. Chúng có thể đặt mặc định, ràng buộc min/max hoặc từ chối Pod, **trước khi scheduler** tìm node. Khi Pod không tạo được do quota, điều tra `ReplicaSet`/`Deployment events` và API admission; không chỉ tìm Pod Pending vì Pod có thể chưa được tạo.

## 6. CPU request và CPU limit: hiệu năng khác nhau

### 6.1. CPU request và chia sẻ CPU

CPU request ảnh hưởng scheduling và trọng số chia sẻ CPU khi tranh chấp theo cơ chế cgroup/runtime. Khi node còn CPU, container có thể chạy cao hơn request nếu không gặp CPU limit và các ràng buộc khác.

Một container Java `requests.cpu: 500m`, `limits.cpu: 1` có thể dùng gần 1 CPU khi tải cao; nhưng nếu nó muốn dùng 1,5 CPU liên tục, CPU quota có thể khiến tiến trình bị throttle.

### 6.2. CPU limit và throttling

Kubernetes thường thực thi CPU limit bằng CPU CFS bandwidth quota hoặc cơ chế tương đương của cgroups. Khi container đạt quota trong một chu kỳ, các thread có thể phải chờ đến chu kỳ tiếp theo dù node còn tài nguyên.

Triệu chứng:

- p95/p99 latency API tăng đột ngột khi traffic tăng.
- Một số request chờ trong executor hoặc thread pool dù CPU node chưa đầy.
- JVM garbage collection, JIT hoặc worker threads phải tranh giành quota.
- CPU usage hiển thị gần limit; metric throttling tăng.

**Không phải mọi ứng dụng đều cần CPU limit giống nhau.** Một số hệ thống đặt CPU request để scheduler quản lý capacity và không đặt CPU limit nhằm cho phép burst, nhưng điều đó đòi hỏi kiểm soát noisy neighbor, policy namespace, quota và observability. Không bỏ CPU limits hàng loạt mà không đánh giá khả năng chịu tải của node, SLA và yêu cầu quản trị.

### 6.3. Ví dụ định cỡ CPU

Một Spring Boot service có 100 request/giây, đo tải ổn định khoảng 300m CPU/Pod và đỉnh 700m CPU/Pod. Một lựa chọn ban đầu **chỉ để thử**:

```yaml
resources:
  requests:
    cpu: "500m"
  limits:
    cpu: "1000m"
```

Đánh giá:

- `500m` phản ánh nhu cầu đảm bảo khi xếp lịch hay chưa?
- `1000m` có gây throttling trong peak workload không?
- Có cần thay số replicas/HPA thay vì tăng CPU cho một Pod?
- Node type/cost có phù hợp số replicas và vùng sẵn sàng không?

Không lựa chọn chỉ dựa vào CPU trung bình; cần p95/p99 utilization, burst concurrency và latency SLO.

## 7. Memory request/limit: không giống CPU

CPU quá limit thường bị throttle; memory vượt limit thường có thể bị kernel/cgroup xử lý với **OOM kill**, và container sẽ bị restart theo `restartPolicy`. Trong Kubernetes, Pod có thể hiển thị `OOMKilled`, exit code liên quan và số lần restart tăng.

### 7.1. Khi nào gặp OOMKilled?

Một Java process có:

```text
JVM heap peak:           650Mi
Metaspace, JIT, native:  160Mi
Direct buffers:          220Mi
Thread stacks/other:      90Mi
--------------------------------
Tổng gần đúng:          1120Mi
Container memory limit: 1024Mi
```

Dù `-Xmx` chỉ 650Mi, process có thể vượt container limit 1Gi do native allocations và thành phần khác. Bảng là ví dụ minh họa, không phải cách kernel/kubelet hạch toán memory chính xác cho mọi container.

### 7.2. Memory request liên quan eviction

Nếu node chịu `MemoryPressure` do tổng memory thực của Pods và system vượt khả năng, kubelet có thể **evict** Pods theo logic dựa vào mức vượt request, priority, áp lực và các tiêu chí khác. Pod QoS có ảnh hưởng tới khả năng bị xử lý; nhưng không có lớp nào bảo đảm “không bao giờ chết”.

Memory request quá thấp có thể khiến scheduler xếp quá nhiều Pod và tăng khả năng node pressure; quá cao làm Pod Pending và giảm mật độ sử dụng. Memory limit quá thấp gây OOM, quá cao hoặc bỏ limit có thể tạo rủi ro cho node khi nhiều Pod cùng tăng bộ nhớ.

### 7.3. Không dùng memory limit như cách sửa memory leak

Nếu heap/native memory tăng liên tục vì leak hoặc queue vô hạn, tăng limit chỉ trì hoãn lỗi và làm node có thể bị áp lực mạnh hơn. Cần đo heap, GC, thread count, direct buffers, off-heap, file cache và memory profile; điều chỉnh ứng dụng hoặc tài nguyên dựa vào kết quả.

## 8. Java/Spring Boot container awareness và heap sizing

JVM hiện đại có khả năng nhận biết nhiều ràng buộc container/cgroup ở các phiên bản được hỗ trợ, nhưng hành vi thực phụ thuộc **JDK vendor/version, cgroup v1/v2 và cấu hình runtime**.

Một Pod có memory limit `1536Mi` không nên để JVM chiếm trọn `1536Mi` cho heap. Spring Boot còn cần:

- Metaspace, code cache/JIT.
- Native memory, direct NIO buffers.
- Stack của HTTP threads, async executors, client pools.
- Instrumentation/observability agents.
- TLS, compression, cache nội bộ và memory map.
- Phần bộ nhớ khác theo kernel accounting/cgroup.

Ví dụ `JAVA_TOOL_OPTIONS`:

```yaml
env:
  - name: JAVA_TOOL_OPTIONS
    value: "-XX:MaxRAMPercentage=65.0 -XX:InitialRAMPercentage=20.0"
resources:
  requests:
    cpu: "500m"
    memory: "1Gi"
  limits:
    cpu: "1"
    memory: "1536Mi"
```

Với limit 1536Mi và MaxRAMPercentage 65%, heap max lý thuyết xấp xỉ 998Mi trong điều kiện JVM xác định giới hạn container như mong muốn. Phần còn lại **không phải bảo đảm đủ** cho native memory: cần test peak workload và đo container memory working set/RSS cùng JVM metrics.

### 8.1. Kiểm tra JVM thật trong container

```bash
# Exec trong Pod lab (tên Pod/container thay bằng giá trị thực)
kubectl exec -n shop <pod-name> -c app -- java -version

# Khi image có lệnh java và hỗ trợ cờ này:
kubectl exec -n shop <pod-name> -c app -- \
  java -XX:+PrintFlagsFinal -version
```

Có thể quan sát `MaxHeapSize` và các thông số JVM/container theo JDK, nhưng không giả định image production có shell hoặc bộ công cụ chẩn đoán đầy đủ. Tốt hơn dùng JFR, Micrometer/Actuator, JMX hoặc monitoring agent được thiết kế an toàn; không thêm debugger quyền cao vào Pod production chỉ để xem heap.

### 8.2. Threads và CPU quota

Nếu code tự tạo thread pool theo `Runtime.getRuntime().availableProcessors()`, kết quả CPU processor count có thể chịu ảnh hưởng quota/cpuset/JDK version. Cần kiểm thử với cấu hình thực. Với Spring Boot:

- Giới hạn HTTP worker pool và queue có chủ đích.
- Cấu hình JDBC connection pool (ví dụ HikariCP) theo workload và RDS capacity.
- Không tạo hàng trăm thread chỉ vì node ECS có nhiều vCPU khi Pod có CPU limit nhỏ.
- Đặt timeout/circuit breaker cho downstream, nhất là OSS/RDS.
- Quan sát GC pauses và CPU throttling cùng latency.

### 8.3. OOMKilled khác Java OutOfMemoryError

| Triệu chứng | Nguồn thường gặp | Bằng chứng |
| --- | --- | --- |
| `java.lang.OutOfMemoryError: Java heap space` | JVM heap không đủ hoặc leak | Java exception, heap metrics, có thể heap dump |
| `OOMKilled` / exit 137 | Container bị kernel/cgroup kill do memory hoặc nguyên nhân kill tương tự cần xác minh | `kubectl describe pod`, terminated reason, node events |
| `Evicted` vì memory pressure | Kubelet loại Pod do áp lực node | Pod status/events, node conditions |
| CPU cao/latency tăng | CPU-bound, lock, GC hoặc throttling | App trace + CPU/throttling metrics |
| `CrashLoopBackOff` | Backoff sau restart nhiều lần; nguyên nhân có thể là app config, OOM, probe failure | `kubectl logs --previous`, `describe` |

Exit code 137 không tự chứng minh mọi trường hợp là OOM; cần xem `reason` và events. Với readiness/liveness/startup probes cấu hình quá gắt, Pod cũng có thể restart vì liveness failure dù chưa đạt memory limit.

## 9. QoS: Guaranteed, Burstable và BestEffort

Kubernetes gán QoS class cho Pod dựa trên CPU và memory requests/limits của containers theo quy tắc hệ thống.

| QoS | Điều kiện điển hình | Ý nghĩa vận hành |
| --- | --- | --- |
| **Guaranteed** | Mọi container cần thiết có CPU và memory request/limit, mỗi request bằng limit tương ứng | Được ưu tiên hơn trong một số quyết định OOM/eviction, nhưng không bất tử |
| **Burstable** | Ít nhất một CPU/memory request/limit đã khai báo nhưng không đạt Guaranteed | Có mức yêu cầu và khả năng burst theo cấu hình |
| **BestEffort** | Không container nào có CPU/memory request hoặc limit | Dễ chịu rủi ro khi node thiếu tài nguyên |

Có những sắc thái về init/native sidecar và Pod-level resources theo phiên bản; kiểm tra class thực bằng:

```bash
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{.status.qosClass}{"\n"}'
```

### 9.1. Ví dụ Guaranteed

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "1Gi"
  limits:
    cpu: "500m"
    memory: "1Gi"
```

Nếu **tất cả** containers có cấu hình tương ứng như trên, Pod có thể đạt `Guaranteed`. Cái giá là CPU limit bằng request có thể khiến ứng dụng ít chỗ burst; QoS không nên là lý do duy nhất để áp CPU limit gắt.

### 9.2. Ví dụ Burstable

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
```

Đây là lựa chọn phổ biến cho các API có tải biến động. Tuy nhiên, memory request cần đủ sát thực tế để node không bị xếp quá dày.

### 9.3. QoS không thay PriorityClass

`PriorityClass` ảnh hưởng scheduling/preemption và một số quyết định xử lý áp lực; QoS dựa trên resource requests/limits. Không nhầm việc Pod `Guaranteed` với quyền scheduler preempt các Pod khác. Trong production, chỉ gán priority cao cho workload có lý do rõ, vì preemption có thể làm gián đoạn các dịch vụ khác.

## 10. YAML Deployment mẫu cho Spring Boot trên ACK

Đây là manifest **tham khảo**, cần điều chỉnh image registry, security context, Actuator paths, replica count, probes, ResourceQuota và node environment trước khi dùng thật.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: shop
spec:
  replicas: 3
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
        component: api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: app
          image: registry.example.com/shop/order-service:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
              name: http
          env:
            - name: JAVA_TOOL_OPTIONS
              value: "-XX:MaxRAMPercentage=65.0"
            - name: SPRING_PROFILES_ACTIVE
              value: "prod"
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
              ephemeral-storage: "512Mi"
            limits:
              cpu: "1"
              memory: "1536Mi"
              ephemeral-storage: "2Gi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            failureThreshold: 30
            periodSeconds: 5
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
```

**Điều kiện quan trọng:**

- Namespace `shop` phải tồn tại.
- Image `registry.example.com/...` là placeholder; trong ACK thường cần registry ACR hoặc registry được phép, cộng credentials nếu private.
- Spring Boot phải có Actuator và `management.endpoint.health.probes.enabled=true` hoặc cơ chế tương đương phù hợp phiên bản.
- App phải thực sự lắng nghe port 8080; nếu management port tách riêng, điều chỉnh probes.
- `startupProbe` giảm nguy cơ liveness giết JVM trong thời gian khởi động dài, nhưng không chữa app startup error.
- `maxSurge: 1` đòi hỏi cluster có chỗ cho **một Pod tăng thêm** trong rollout, nếu không rollout có thể bị kẹt.
- `maxUnavailable: 0` ưu tiên giữ các replicas hiện có trong rolling update, nhưng không bảo đảm availability tuyệt đối khi node chết hoặc app lỗi.
- `requests` và `limits` trong manifest là **giá trị bài tập**, không phải khuyến nghị chung cho mọi service.
- Cần kiểm tra security policy, service account/RAM workload identity và secret delivery của production riêng; không đặt RDS password trong manifest.

### 10.1. Spring Boot properties cho graceful shutdown và probes

```properties
server.port=8080
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=45s
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,info
```

Graceful shutdown là phần bổ sung cho bố trí tài nguyên: khi scale-in hoặc node drain, Pod nhận SIGTERM, readiness cần ngừng traffic và ứng dụng cần hoàn tất request/job phù hợp. `terminationGracePeriodSeconds` phải đủ cho các bước dừng, kể cả `preStop` nếu có. Nó **không** làm memory/CPU request nhỏ hơn.

## 11. LimitRange và ResourceQuota trong namespace

Một platform team dùng nhiều namespace cho `dev`, `staging` và `prod` có thể áp quy tắc admission để tránh workload không khai báo resource hoặc một nhóm chiếm hết cụm.

### 11.1. LimitRange

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: defaults-and-bounds
  namespace: shop
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "100m"
        memory: "256Mi"
      default:
        cpu: "500m"
        memory: "512Mi"
      min:
        cpu: "50m"
        memory: "64Mi"
      max:
        cpu: "4"
        memory: "8Gi"
```

Ví dụ này đặt mặc định và ràng buộc **cho mỗi container**. Một Pod không khai báo `resources` có thể được admission gán các giá trị mặc định; hãy kiểm tra Pod spec thực. Với production, default quá thấp có thể tạo OOM, default quá cao khiến Pending. Không tự cho rằng LimitRange sẽ sửa manifest xấu mà không cần sizing.

### 11.2. ResourceQuota

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: shop-compute-budget
  namespace: shop
spec:
  hard:
    requests.cpu: "12"
    requests.memory: "24Gi"
    limits.cpu: "24"
    limits.memory: "48Gi"
    pods: "40"
```

Quota hạn chế **tổng tài nguyên đã yêu cầu/giới hạn** của namespace, không phải hóa đơn Alibaba Cloud thực tế hoặc mức CPU tức thời. Một Deployment muốn tạo thêm replicas có thể bị chặn do quota ngay cả khi node còn chỗ. Khi một rollout đặt `maxSurge: 1`, quota phải có chỗ cho Pod bổ sung trong thời gian cập nhật.

### 11.3. Phân biệt các lớp giới hạn

| Hiện tượng | Thường kiểm tra trước |
| --- | --- |
| Deployment báo không tạo được Pod | Events: quota/LimitRange/admission |
| Pod được tạo nhưng Pending | Scheduling events, node allocatable, affinity/taints/PV |
| Pod Running nhưng app chậm | CPU throttling, JVM, network/RDS |
| Pod OOMKilled | Memory limit/heap/native usage |
| Pod Evicted | Node pressure, local ephemeral storage, memory |
| Pod bị restart vì health probe | Probe path/timing/startup dependencies |
| Số replicas tăng nhưng nodes chưa tăng | Cluster Autoscaler/scaler configuration, node pool capacity/quota |

## 12. Bố trí Pod theo node pool và loại compute của ACK

ACK có thể sử dụng các **node pools** (thường gắn với ECS instance types, Zones, image, OS và cấu hình capacity). Một workload Java cần memory lớn có thể phù hợp nhóm node memory-optimized; một worker xử lý batch CPU cao có thể phù hợp nhóm compute-optimized.

Nhưng việc đặt Pod lên đúng node **không tự xảy ra chỉ vì node pool tồn tại**. Phải có nhãn/selector, affinity, taints/tolerations và scheduler constraints tương thích.

### 12.1. Node labels và nodeSelector

Giả sử platform team đã gắn label được phê duyệt `workload-tier=java-api` lên các node cần sử dụng.

```yaml
spec:
  template:
    spec:
      nodeSelector:
        workload-tier: java-api
```

Điều này **lọc node**, không tự tạo thêm capacity nếu pool thiếu tài nguyên. Không dựa vào label do Pod có thể tự gắn để thực thi ranh giới bảo mật giữa tenant; isolation cần NodeRestriction/admission, RBAC và policy theo tổ chức.

### 12.2. Node affinity

Node affinity cho phép điều kiện linh hoạt hơn:

```yaml
affinity:
  nodeAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        preference:
          matchExpressions:
            - key: workload-tier
              operator: In
              values: ["java-api"]
```

`preferred...` chỉ là **ưu tiên**; scheduler có thể chọn node khác nếu điều kiện cho phép. Nếu cần chặn node không đúng pool, dùng `requiredDuringSchedulingIgnoredDuringExecution` hoặc node selector; nhưng hard constraint có thể làm Pod Pending khi pool hết chỗ.

### 12.3. Taints và tolerations

Node có taint:

```text
dedicated=java-api:NoSchedule
```

Pod muốn được phép schedule lên node phải có toleration tương ứng:

```yaml
tolerations:
  - key: dedicated
    operator: Equal
    value: java-api
    effect: NoSchedule
```

**Toleration không phải nodeSelector.** Nó chỉ cho phép Pod vượt qua taint tương ứng; Pod có thể vẫn được xếp lên node khác không bị taint nếu không có selector/affinity. Để “node pool dành cho API Java”, thường cần **cả** taint bảo vệ pool và selector/affinity định hướng workload đúng cách.

### 12.4. Hạn chế label theo Zone và instance type

Đừng hardcode một tên instance type vào bài lab hoặc manifest chung nếu Region/Zone không hỗ trợ. Khi triển khai thực tế, xem node labels Kubernetes chuẩn và labels do ACK/node pool cung cấp. Dùng nhãn ổn định do platform team quản lý; thay đổi thủ công trên một node Auto Scaling có thể bị mất khi node được thay thế.

## 13. Topology spread và tính sẵn sàng đa Zone

Đủ CPU/RAM vẫn chưa đủ nếu mọi Pod đều nằm cùng một node hoặc Zone. Một lỗi hạ tầng có thể làm toàn bộ API ngừng hoạt động.

### 13.1. Phân tán replicas theo hostname

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app: order-service
```

Với `ScheduleAnyway`, scheduler cố ưu tiên cân bằng nhưng có thể chấp nhận lệch khi cần. Nếu dùng `DoNotSchedule`, tính phân tán nghiêm ngặt hơn nhưng Pod có thể Pending khi node/Zone không đủ điều kiện. Chọn theo yêu cầu HA và capacity thực tế.

### 13.2. Phân tán đa Zone

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app: order-service
```

Manifest trên yêu cầu các node ứng viên có label Zone phù hợp. Trong ACK, phải xác nhận node pools có mặt ở những Zone mong muốn, ALB/backend/network có thể truy cập và dữ liệu RDS/OSS hỗ trợ nhu cầu vận hành. Chỉ khai báo topology spread không khiến ACK tự tạo một node ở Zone chưa có capacity.

### 13.3. Anti-affinity và PDB

Pod anti-affinity có thể tránh đặt hai replicas cùng node. `PodDisruptionBudget (PDB)` giúp kiểm soát một số **voluntary disruptions** qua Eviction API, ví dụ khi thực hiện một số thao tác drain/node maintenance.

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: order-service-pdb
  namespace: shop
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: order-service
```

Với 3 replicas, PDB `minAvailable: 2` nhằm giữ ít nhất 2 Pod available trong các thao tác voluntary eviction được tôn trọng. **PDB không bảo vệ khỏi node chết, OOM hoặc các gián đoạn ngoài phạm vi Eviction API**. Nếu Pod thứ ba bị Pending do thiếu resources, PDB có thể khiến maintenance/drain bị chặn, điều này cần được dự báo.

## 14. Request/limit và autoscaling

Các cấp autoscaling giải quyết vấn đề khác nhau:

```mermaid
flowchart TD
    Load["Traffic/queue load"] --> HPA["HPA: điều chỉnh replicas"]
    Metrics["CPU hoặc custom metrics"] --> HPA
    HPA --> Pods["Replica Pods mới"]
    Pods --> Fit{"Nodes có đủ allocatable?"}
    Fit -->|Có| Scheduled["Pod Scheduled"]
    Fit -->|Không| Pending["Unschedulable Pods"]
    Pending --> NodeScaler["Cluster/node autoscaler\nnếu cài và cấu hình"]
    NodeScaler --> ECS["Tạo thêm ECS/node capacity"]
    ECS --> Fit
    VPA["VPA/recommendations nếu cài"] --> Requests["Thay đổi/gợi ý requests"]
    Requests --> Pods
```

Đây là luồng khái niệm. ACK có thể cung cấp nhiều cơ chế node autoscaling khác nhau tùy loại cụm, add-on và cấu hình. Không mặc định HPA, VPA hoặc Cluster Autoscaler luôn được cài sẵn hay dùng cùng cách điều phối.

### 14.1. HPA CPU utilization dùng CPU request làm mẫu số

Một HPA sử dụng `averageUtilization` cho CPU thường tính theo tỷ lệ CPU usage / CPU request của container trong Pod theo thuật toán tương ứng.

Ví dụ:

- App request `500m` CPU.
- App thực dùng `350m` CPU.
- CPU utilization quan sát xấp xỉ `350/500 = 70%`.

Nếu đặt request quá thấp, HPA có thể nhìn utilization rất cao ngay cả khi CPU dùng thực ít. Nếu đặt request quá cao, cùng usage cho utilization thấp và HPA có thể không scale đúng nhu cầu.

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: order-service-hpa
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-service
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
```

HPA cần metrics pipeline phù hợp, thường là Metrics Server cho CPU metrics; việc thiếu CPU request ở các container liên quan có thể khiến tính utilization không xác định và HPA báo lỗi. Nên xem `kubectl describe hpa`, metrics và các thuật toán xử lý Pod mới/chưa ready, không coi phép chia minh họa là toàn bộ thuật toán HPA.

### 14.2. VPA (Vertical Pod Autoscaler)

VPA có thể đề xuất hoặc tự điều chỉnh requests theo khả năng triển khai/mode. Một số chế độ cập nhật resource có thể cần recreate Pod; các cơ chế in-place resource resize phụ thuộc phiên bản/tính năng và controller. Không bật VPA auto update cùng HPA CPU một cách tùy tiện khi chúng cùng điều chỉnh workload từ CPU usage; cần đánh giá xung đột vòng điều khiển.

Với Java, VPA recommendation cho memory có thể phản ánh working set nhưng vẫn cần đánh giá OOM, heap ratio, native memory và high-water mark. Không tự coi VPA biết chính xác SLA hoặc ngân sách RDS.

### 14.3. Node autoscaler và “chỗ thật” trên ECS

Pod Pending vì requests vượt node allocatable có thể kích hoạt node autoscaling nếu công cụ đó được cấu hình để đọc unschedulable Pods và có node pool phù hợp. Nhưng autoscaler có thể không cấp được node khi:

- ECS quota/tài nguyên của Zone không đủ.
- Node pool đạt max size.
- Constraints yêu cầu label/taint/instance type mà không pool nào đáp ứng.
- Một Pod request lớn hơn bất kỳ node type cho phép.
- RAM permission, vSwitch, subnet IP hoặc các điều kiện hạ tầng khác bị thiếu.
- Pod không schedulable vì lý do không giải quyết bằng thêm node (ví dụ PVC topology conflict).

Chỉ tăng maxReplicas HPA không giúp nếu không có capacity hoặc cấu hình node pool tương thích.

## 15. Tính mật độ Pod và chi phí trên ECS node pool

Một bài toán sơ bộ: node allocatable 3,5 CPU, 7 GiB RAM. Mỗi Pod `order-service` có app request 500m/1Gi và sidecar request 100m/128Mi. Không có init container lớn hơn hoặc overhead đáng kể.

```text
Effective request mỗi Pod:
  cpu    = 500m + 100m = 600m
  memory = 1024Mi + 128Mi = 1152Mi

Node Allocatable giả định:
  cpu    = 3500m
  memory = 7168Mi

Số Pod xét riêng CPU: floor(3500 / 600) = 5
Số Pod xét riêng memory: floor(7168 / 1152) = 6

Giới hạn từ hai tài nguyên: min(5, 6) = 5 Pod/node
```

**Chưa tính** DaemonSets, các Pod khác, init sidecars, Pod overhead, ephemeral storage, `pods` capacity, hệ điều hành, placement constraints, Zone, PDB, rollout surge và headroom. Trong production, nếu đã có DaemonSet quan trọng trên node, tài nguyên đó sẽ xuất hiện trong các Pod request đang được scheduling và phải được trừ tương ứng.

### 15.1. Công thức chi phí không chỉ là giá một ECS

```text
Chi phí vận hành gần đúng =
    số node × chi phí ECS theo loại/vòng đời
  + system/data disks và snapshots
  + ALB / NAT / EIP / network traffic
  + logging/metrics/ACR/image storage
  + dịch vụ downstream RDS/OSS và add-ons
```

Các loại instance ECS có tỷ lệ CPU:RAM khác nhau; một workload memory-heavy trên compute-optimized nodes có thể để CPU nhàn rỗi nhưng vẫn bị giới hạn RAM. Tối ưu **mật độ kết hợp CPU và memory**, không chỉ chọn giá rẻ nhất mỗi vCPU.

### 15.2. Headroom cho rolling update và lỗi node

Nếu production cần 6 replicas và node pool chỉ đủ đúng 6 Pod theo requests, rolling update `maxSurge: 1` sẽ cần thêm chỗ. Khi một node hỏng, các Pod trên node đó không thể thay thế ngay nếu cụm đã kín.

Dự trù headroom cho:

- Rolling update và rollout rollback.
- Một node hoặc Zone gặp sự cố tùy SLA.
- HPA scale-out trước khi node mới sẵn sàng.
- System DaemonSets/monitoring.
- Tăng memory đột biến và local disk pressure.
- Capacity thay đổi khi chọn instance type hoặc phát hành JDK mới.

## 16. Giám sát request, limit, usage và throttle đúng lớp

| Tầng | Metric/bằng chứng | Cách diễn giải |
| --- | --- | --- |
| Node | `capacity`, `allocatable`, allocated requests | Node còn chỗ scheduling không? |
| Pod events | `FailedScheduling`, `Insufficient cpu/memory` | Vì sao Pending? |
| Container CPU | Usage cores, throttled periods/seconds | CPU quota có làm tăng latency? |
| Container memory | Working set, RSS, max usage, OOM events | Memory có sát limit không? |
| Node pressure | `MemoryPressure`, `DiskPressure`, `PIDPressure` | Node có đang thiếu resource thực? |
| Pod lifecycle | Restarts, `OOMKilled`, `Evicted`, probe failures | Vì sao container ngừng? |
| JVM | Heap/non-heap, GC pause, thread count, direct buffers | Cần sửa heap, thread, leak hay resource? |
| Application | HTTP p95/p99, request rate, error rate | SLO có cải thiện khi thay resource? |
| Autoscaling | HPA desired/current, node autoscaler events | Control loops có phản hồi đúng không? |
| Chi phí | Node-hours, disk, network, logs | Cấp phát thừa có tạo chi phí lớn? |

Trong ACK, có thể tích hợp **CloudMonitor**, **Managed Service for Prometheus** hoặc công cụ quan sát khác theo gói và add-ons. Không giả định tất cả metrics Prometheus được thu thập sẵn; cần kiểm tra scrape config, permission, retention và monitoring bill.

### 16.1. Một số lệnh kiểm tra

```bash
# Tài nguyên và trạng thái hiện tại
kubectl get deploy,pods -n shop -o wide
kubectl describe deploy order-service -n shop
kubectl get pod <pod-name> -n shop -o yaml

# Scheduling và node allocatable
kubectl describe pod <pod-name> -n shop
kubectl get nodes -o wide
kubectl describe node <node-name>

# Usage nếu Metrics Server có sẵn
kubectl top pods -n shop --containers
kubectl top nodes

# HPA (nếu đã triển khai)
kubectl get hpa -n shop
kubectl describe hpa order-service-hpa -n shop

# Logs, kể cả lần chạy trước nếu container restart
kubectl logs -n shop <pod-name> -c app --tail=100
kubectl logs -n shop <pod-name> -c app --previous --tail=100
```

Không dùng `kubectl edit` thay đổi trực tiếp production không có GitOps/IaC record. Kiểm tra `context`/namespace của `kubectl` trước khi thực hiện bất kỳ thay đổi nào để tránh sửa nhầm cụm.

## 17. Các lỗi thường gặp và quy trình chẩn đoán

### 17.1. Pod Pending: FailedScheduling

**Triệu chứng:** `kubectl describe pod` báo `0/X nodes are available: Insufficient memory`.

Kiểm tra:

1. Request thực tế của Pod sau admission, gồm sidecars/init/overhead.
2. Node allocatable và tổng requests của Pods đã xếp.
3. Có node phù hợp node selector/affinity/taints/topology/PV không?
4. Node pool min/max, ECS quota, subnet IP và Zone capacity.
5. Quota namespace có từ chối Pod trước khi scheduler không?
6. Một Pod có yêu cầu vượt capacity node lớn nhất không?

**Không tăng limit để sửa**, và không giảm request xuống rất thấp chỉ để ép schedule khi memory thực không đủ.

### 17.2. OOMKilled hoặc CrashLoopBackOff

**Triệu chứng:** container restart, reason `OOMKilled`.

Kiểm tra:

- Memory limit và memory usage peak.
- JVM `-Xmx`/MaxRAMPercentage; native memory và direct buffers.
- Thread pool, cache, file upload buffering và memory leak.
- Probe/lifecycle events và node pressure.
- Đã có sidecar nào cũng bị OOM không?

Khắc phục có thể là tăng limit **cùng với điều chỉnh request và node capacity**, hoặc sửa ứng dụng để giảm peak memory. Nâng limit mà giữ request quá thấp có thể tăng memory overcommit và rủi ro eviction trên node.

### 17.3. CPU throttling và API chậm

**Triệu chứng:** Pod Running, CPU usage sát limit, p95 tăng nhưng node CPU tổng không đầy.

Kiểm tra metric throttling, Java GC/JIT, thread pool, workload CPU-bound và downstream latency. Có thể tăng CPU limit, điều chỉnh request, tăng replicas hoặc xem xét không đặt CPU limit nếu policy cho phép. Không quy kết mọi latency cao đều là CPU: RDS/OSS/network có thể là bottleneck.

### 17.4. Evicted do ephemeral storage

**Triệu chứng:** Pod bị evict với thông tin `ephemeral-storage` hoặc `DiskPressure`.

Kiểm tra writable layer, container logs, `emptyDir` disk, image/container runtime cleanup và node root disk. Có thể đặt request/limit ephemeral phù hợp, giới hạn log, dùng PV/OSS cho dữ liệu cần tồn tại và mở rộng node disk theo quy trình. Không coi `emptyDir` là lưu trữ bền vững cho dữ liệu nghiệp vụ.

### 17.5. Deployment không tạo được Pod do quota

Nếu ReplicaSet events báo `exceeded quota` hoặc lỗi LimitRange, phải sửa namespace quota/policy hoặc sizing theo quy trình, không tăng node pool. Cụm còn node rảnh không giúp vượt qua admission quota.

### 17.6. Node mới xuất hiện nhưng Pod vẫn Pending

Cần xem labels/taints trên node mới, Zone, `allocatable`, CNI/IP, storage topology và `FailedScheduling` events. Nếu node thêm thuộc pool không phù hợp, scheduler sẽ không chọn node đó cho Pod dù node đang ít tải.

### 17.7. Decision tree

```mermaid
flowchart TD
    A["Pod/app có vấn đề"] --> B{"Pod đã được tạo?"}
    B -->|Không| Quota["Admission/Quota/LimitRange"]
    B -->|Có| C{"Pod Pending?"}
    C -->|Có| Schedule["Describe events\nrequests/taints/affinity/PV"]
    C -->|Không| D{"Restart/OOM/Evicted?"}
    D -->|Có| Runtime["Container status + events\nmemory/ephemeral/probes"]
    D -->|Không| E{"Latency cao?"}
    E -->|Có| Metrics["CPU throttling/JVM/downstream"]
    E -->|Không| Ready["Kiểm tra probes/Service/ALB"]
    Schedule --> Node["Node allocatable / ACK scaling"]
    Runtime --> Fix["Sửa resource hoặc ứng dụng"]
    Metrics --> Fix
```

## 18. Thực hành: đo, điều chỉnh và xác minh trong ACK

**Mục tiêu:** hiểu requests/limits khác nhau thế nào, vì sao Pod Pending, cách chẩn đoán OOM/throttling và kiểm tra placement. Lab chỉ dùng **namespace và cụm được cho phép**, có giới hạn ngân sách. Không gây áp lực resource, OOM hoặc node drain trên production.

### 18.1. Chuẩn bị

- Cụm Alibaba Cloud ACK và kubectl context hợp lệ, namespace `shop` riêng cho lab.
- Một node pool có giới hạn min/max rõ; kiểm tra quota, Region, Zone và chi phí ECS/node.
- Image demo Java/Spring Boot có Actuator hoặc app thử nghiệm được kiểm soát.
- Metrics Server/Prometheus nếu muốn đo usage và throttling.
- Role/RBAC với quyền tối thiểu, không cần cluster-admin cho người học khi không cần.

Ghi lại baseline:

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl get resourcequota,limitrange -n shop
kubectl get pods -A -o wide
```

### 18.2. Tạo deployment với resource rõ ràng

Dùng YAML ở mục 10 sau khi sửa image, namespace và readiness. Apply theo quy trình GitOps/IaC của lab hoặc command:

```bash
kubectl apply -f order-service-deployment.yaml
kubectl rollout status deployment/order-service -n shop
kubectl get pods -n shop -o wide
kubectl describe deployment order-service -n shop
```

Kiểm tra Pod YAML sau admission có requests/limits đúng; nếu LimitRange gán default, ghi nhận chênh lệch với manifest nguồn.

### 18.3. Thử scheduling với request quá lớn

Trên namespace lab, tạo một Pod riêng với request vượt phần allocatable của mọi node (không thực hiện trên production):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: request-too-large-lab
  namespace: shop
spec:
  containers:
    - name: idle
      image: registry.example.com/lab/pause:1.0
      resources:
        requests:
          cpu: "100"
          memory: "200Gi"
        limits:
          cpu: "100"
          memory: "200Gi"
```

**Quan trọng:** manifest cố tình bất khả thi để quan sát scheduler, nhưng có thể bị từ chối ngay bởi ResourceQuota/LimitRange, hoặc node autoscaler cố tăng node theo cấu hình. Chỉ dùng khi platform team đã giới hạn autoscaling/budget và cho phép; có thể thay bằng giá trị nhỏ hơn được kiểm soát nếu cần. Image `registry.example.com` là placeholder.

Kỳ vọng: từ chối bởi admission hoặc Pod Pending/Unschedulable tùy policy. Đọc `kubectl describe pod request-too-large-lab -n shop`; sau đó xóa Pod lab, tránh để autoscaler liên tục phản ứng.

### 18.4. Thử CPU load và throttling

Với ứng dụng test CPU-bound có giới hạn QPS và thời gian, tải tăng nhẹ từng bước. Ghi CPU usage, throttling metrics (nếu thu thập), latency p95/p99, số replicas, JVM GC và lỗi API. So sánh khi đổi `limits.cpu` trong phạm vi được duyệt.

Đừng tạo vòng lặp vô hạn không giới hạn, benchmark lâu hoặc tải áp lực vào node dùng chung với production.

### 18.5. Thử memory sizing mà không phá node

Ưu tiên phân tích memory hiện hữu và tạo workload thử có giới hạn để quan sát khoảng trống JVM heap/native; nếu muốn thử OOM, chỉ làm trên namespace/node lab cô lập và có phương án dừng, budget/cảnh báo. Không có yêu cầu phải gây OOM thật để hiểu cơ chế `OOMKilled`.

### 18.6. Bố trí đa node/Zone

Thêm topology spread constraint `ScheduleAnyway`. Quan sát Pod placement bằng `kubectl get pods -o wide`, node labels và node pool distribution. Nếu đổi sang `DoNotSchedule`, cần bảo đảm node pool có đủ node/Zone; ghi nhận Pod Pending nếu ràng buộc không thể thỏa mãn.

### 18.7. Thử HPA

Dùng HPA ở mục 14 trên deployment lab nếu đã có metrics. Tăng tải bằng công cụ có kiểm soát, đo replicas từ 3 lên cao hơn, rồi giảm tải và quan sát scale-in. Nếu Pod Pending do thiếu node, đối chiếu thời gian node autoscaler tạo ECS và khả năng scheduling. Không tự kết luận HPA lỗi khi bottleneck thực là node capacity hoặc admission quota.

### 18.8. Ma trận nghiệm thu

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Requests/limits hiển thị trong Pod | Spec sau admission khớp thiết kế |
| 500m CPU trong request | Được hiểu là 0,5 CPU core |
| Limit CPU bị chạm | Có cơ sở đo throttling/latency, không mặc định restart |
| Memory vượt limit | Phân biệt OOMKilled với Java heap OOME/probe restart |
| Pod Pending | Events giải thích thiếu CPU/RAM hay placement |
| Có sidecar và init container | Tính effective requests phù hợp |
| Node allocatable | Phân biệt với capacity và usage |
| LimitRange/Quota | Xác định lỗi admission riêng với scheduling |
| Node selector/taint | Pod chỉ chọn node phù hợp, có bằng chứng placement |
| Topology spread | Phân tán được khi có khả năng, giải thích trường hợp Pending |
| HPA CPU | Đánh giá dựa vào request, không nhầm với limit |
| Node autoscaling | Biết lý do tạo hoặc không tạo được node |
| Java heap/native | Có sizing/headroom, không dùng limit=heap max |
| Cost | Ghi số node/replicas/disks/traffic và tổng tác động |
| Cleanup | Xóa resource lab không còn dùng, tránh phí phát sinh |

## 19. Nguyên tắc chọn request/limit theo SLO và dữ liệu đo

Một quy trình production khả thi:

1. **Đo ứng dụng:** lấy p50/p95/p99 CPU usage, RSS/working set, heap, GC, latency, throughput, memory peak và requests per Pod khi tải thực.
2. **Tách thành phần:** xem app, sidecar, init container và ephemeral file/log; không bỏ qua overhead.
3. **Đặt memory request:** phản ánh mức cần thiết và headroom để tránh node overcommit quá mức.
4. **Đặt memory limit:** chừa đủ peak heap/native/agent và có giám sát OOM; không quá cao so với node.
5. **Đặt CPU request:** phản ánh nhu cầu đảm bảo/khả năng scheduling; nếu dùng HPA CPU thì hiểu denominator.
6. **Đặt CPU limit hoặc bỏ limit có chủ đích:** dựa trên throttling, noisy neighbor và policy của platform.
7. **Tính capacity node pool:** dùng allocatable, DaemonSet, topology/Zone, rollout headroom, autoscaling limits.
8. **Phối hợp HPA/VPA/node autoscaling:** tránh các vòng điều khiển mâu thuẫn và cấu hình không thể scale.
9. **Thử nghiệm rolling update và một node bị drain:** kiểm tra PDB, readiness và ứng dụng không mất công việc.
10. **Theo dõi chi phí:** node-hours, số replica, resource fragmentation và phí hệ sinh thái, thay vì chỉ yêu cầu đẩy utilization lên tối đa.
11. **Review định kỳ:** khi JDK/version Spring Boot, traffic mix, container image hoặc sidecar đổi, số đo cũ có thể không còn phù hợp.

### 19.1. Không có “tỷ lệ request = 50% limit” đúng cho mọi ứng dụng

Một API bursty, một worker CPU-bound và một batch job memory-heavy cần các mức khác nhau. Các giá trị như `requests.memory: 1Gi` và `limits.memory: 1536Mi` chỉ có ý nghĩa sau khi đo. Memory request thấp nguy hiểm nếu workload thực duy trì sát limit; CPU limit thấp nguy hiểm khi Java cần burst để giảm tail latency.

### 19.2. Khi nào cần tách node pools?

Có thể tách khi:

- Workload API ưu tiên latency và đa Zone, worker batch chấp nhận chậm.
- App cần memory tối ưu hơn CPU, hoặc ngược lại.
- Workload có GPU hoặc extended resources.
- Có yêu cầu security isolation/taints/label và vận hành riêng.
- Instance types/cost model khác nhau rõ rệt.

Đánh đổi là tăng số nhóm quản trị và có thể tạo node nhàn rỗi nếu mỗi pool quá nhỏ; cần theo dõi resource fragmentation và capacity thực.

## 20. Checklist production: requests, limits và placement

- [ ] Mỗi container có resource configuration phù hợp; các defaults từ LimitRange được review.
- [ ] Requests phản ánh đo thực tế, không chỉ “đặt nhỏ để Pod lên lịch”.
- [ ] Memory limits đủ cho JVM heap + native/off-heap/threads/agents.
- [ ] CPU throttling được quan sát trước khi chọn limit quá thấp.
- [ ] Ephemeral storage/log/emptyDir có budget, retention và node disk monitoring.
- [ ] Node allocatable/DaemonSets/Pod overhead được tính trong capacity.
- [ ] Init containers và sidecars được tính đúng effective request.
- [ ] Có alert cho FailedScheduling, OOMKilled, Evicted, probe failure, restart rate.
- [ ] Quotas/LimitRanges của namespace không khiến rollout kẹt.
- [ ] Node selectors/affinity/taints/tolerations đúng với ACK node pools.
- [ ] Pod được phân tán node/Zone theo SLO và khả năng capacity.
- [ ] Có PDB cho voluntary disruptions quan trọng, không kỳ vọng nó bảo vệ mọi lỗi node.
- [ ] HPA CPU/Memory/custom metric phù hợp requests và mục tiêu nghiệp vụ.
- [ ] Node autoscaling có min/max, quota, vSwitch IP, instance types và quyền phù hợp.
- [ ] Rolling update có headroom cho maxSurge và thay thế Pod thất bại.
- [ ] Spring Boot readiness/startup/graceful shutdown phối hợp resource constraints.
- [ ] Secrets/RAM workload identity, RDS/OSS access được bảo vệ độc lập với resource settings.
- [ ] Monitoring/cost attribution được phân theo namespace/service/node pool/Region.
- [ ] Có quy trình rollback resource changes và kiểm chứng SLO sau deploy.
- [ ] Đã thử load, failure và scale trong staging không ảnh hưởng production.

## 21. Câu hỏi tự kiểm tra và bài tập

1. Khác biệt cốt lõi giữa `requests.cpu` và `limits.cpu`?
2. Vì sao node CPU usage chỉ 20% nhưng Pod vẫn Pending do `Insufficient cpu`?
3. Vì sao `requests.memory` không phải memory limit?
4. Khác biệt điển hình khi vượt CPU limit và memory limit?
5. Vì sao `-Xmx=1Gi` trên container limit 1Gi có thể gây OOMKilled?
6. `Mi` khác `M` và `m` như thế nào?
7. Tại sao phải tính request của sidecar và init container?
8. Khi nào `PodOverhead` cần được cộng vào effective request?
9. `ResourceQuota` gây lỗi ở admission hay scheduling?
10. Vì sao LimitRange defaulting có thể làm Pod thật khác manifest Git?
11. QoS `Guaranteed` có bảo đảm ứng dụng không bị OOM hay eviction không?
12. NodeSelector khác toleration thế nào?
13. Dùng `DoNotSchedule` để spread đa Zone có thể dẫn tới trường hợp gì?
14. PDB ngăn được một node bị hỏng vật lý không?
15. HPA target CPU 70% được tính theo request hay limit?
16. Tại sao tăng maxReplicas HPA chưa chắc tăng được serving capacity?
17. Làm sao nhận biết CPU throttling khác vấn đề RDS latency?
18. Khi nào VPA và HPA có thể mâu thuẫn?
19. Vì sao cần headroom cho rolling update và sự cố node?
20. Tại sao cấu hình `ephemeral-storage` không thay thế quản trị PV/OSS?
21. Một nhóm ECS node pool memory-optimized có thể giúp gì cho ứng dụng Java memory-heavy?
22. Các metric/bằng chứng nào chứng minh thay requests/limits đã cải thiện SLO mà không làm chi phí tăng ngoài dự kiến?

**Đồ án tổng hợp:** Thiết kế ACK cho `order-service` với ba thành phần: (a) Spring Boot API qua ALB, (b) worker nhận công việc từ hàng đợi, (c) sidecar telemetry. API cần phục vụ đều trong 2 Zone, worker có job kéo dài và ghi OSS, RDS là nơi lưu giao dịch. Người học phải:

1. Đặt requests/limits cho từng container theo dữ liệu tải thử (tự nêu giả định).
2. Tính effective requests và mật độ Pod/node với node allocatable đã cho.
3. Chọn node pool API/worker, labels, taints/tolerations, topology spread và PDB.
4. Đưa ra HPA scaling signal cho API và worker phù hợp, giải thích vì sao CPU chưa đủ cho queue worker.
5. Chọn JVM heap ratio, ghi headroom native memory, probes và shutdown.
6. Thiết kế dashboard Pending/OOM/throttling/latency/scale/cost.
7. Mô tả rollout mới khi maxSurge cần thêm một Pod, và case một Zone mất capacity.
8. Ghi lại kế hoạch rollback nếu tăng resource làm Pod Pending hoặc chi phí vượt dự toán.

**Tiêu chí đạt:** người học giải thích bằng dữ liệu **request quyết định khả năng đặt Pod**, **limit ảnh hưởng hành vi runtime**, **placement ràng buộc node**, **autoscaling phải có capacity thật**; đồng thời tính được headroom JVM, dự đoán lỗi scheduling/OOM/throttling và đo được tác động chi phí.

## 22. Tài liệu chính thức cần đối chiếu

Trước khi áp cấu hình production, kiểm tra tài liệu theo đúng phiên bản Kubernetes/ACK, Region và node pool:

- **Kubernetes Resource Management for Pods and Containers:** resource requests/limits, resource quantity, effective Pod requests, init/native sidecars và Pod overhead.
- **Kubernetes Scheduler / Assigning Pods to Nodes:** Node Allocatable, Pod scheduling, affinity/anti-affinity, taints/tolerations, topology spread.
- **Kubernetes Quality of Service / Node-pressure Eviction:** QoS, memory pressure, ephemeral storage, eviction signals.
- **Kubernetes LimitRange / ResourceQuota:** defaulting, admission rules và namespace policy.
- **Kubernetes HPA/VPA/Cluster Autoscaler:** metrics, control loops, CPU utilization, updates và limits.
- **Kubernetes PodDisruptionBudget / Probes / Lifecycle:** voluntary disruption, startup/readiness/liveness, graceful termination.
- **Alibaba Cloud ACK:** cluster and node pool operations, ECS instance types, Zones, managed node pools, node scaling và add-on compatibility.
- **Alibaba Cloud CloudMonitor / Managed Service for Prometheus:** metrics availability, dashboards/alerts, retention và monitoring cost.
- **Alibaba Cloud ECS / VPC / ALB / OSS / RDS:** instance capacity, subnet IP availability, network path, load balancing và downstream limits.
- **Spring Boot/Java container guidance:** JVM container memory, GC, Actuator probes, Micrometer và graceful shutdown.

**Nguyên tắc cuối cùng:** *Request* giúp Kubernetes quyết định **Pod có thể đặt ở đâu**; *limit* ảnh hưởng **Pod được dùng tài nguyên tới đâu**; *placement constraints* quyết định **node nào được phép nhận Pod**. Tối ưu ACK hiệu quả phải cân bằng cả ba với hiệu năng Java, độ sẵn sàng, autoscaling, tính an toàn dữ liệu và chi phí.
