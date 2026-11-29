# Đơn vị CPU, bộ nhớ và lỗi khai báo thường gặp

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học nắm cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; đồng thời thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

Thuộc chương **Tài nguyên tính toán**, bài này đi sâu vào một nhóm lỗi tưởng nhỏ nhưng có thể làm Pod `Pending`, CPU bị giới hạn quá mức, ứng dụng `OOMKilled` hoặc một namespace hết quota: **khai báo sai đơn vị CPU và memory**.

Sau bài học, bạn sẽ:

1. Đổi đúng giữa **CPU cores**, **millicores** (`m`) và giá trị thập phân.
2. Phân biệt đơn vị bộ nhớ **decimal SI** (`M`, `G`) với **binary SI** (`Mi`, `Gi`); nhận biết vì sao `m` trong memory rất nguy hiểm.
3. Giải thích `resources.requests` và `resources.limits` tác động khác nhau lên **scheduler**, **kubelet**, **CPU throttling**, **OOM** và **eviction**.
4. Nhận diện sai sót về YAML, chữ hoa/chữ thường, precision, admission default, `LimitRange` và `ResourceQuota`.
5. Viết manifest hợp lệ, đọc tài nguyên đã được API chấp nhận và dùng `kubectl` điều tra lỗi về scheduling hoặc memory.
6. Thiết kế quy trình đo đạc, đặt requests/limits và điều chỉnh tài nguyên theo số liệu thay vì sao chép tùy ý.

> **Bối cảnh:** Ví dụ dùng Kubernetes hiện đại và lệnh `kubectl` kiểu Bash. Các đơn vị Quantity có quy tắc phân tích nhất quán, nhưng việc kiểm soát tài nguyên thực tế còn tùy Linux/Windows, container runtime, kubelet, policy CPU/memory và cấu hình cluster. Lệnh thay đổi workload chỉ dùng trong namespace **lab**, không áp dụng tùy tiện lên production.

## 1. Tài nguyên tính toán đi qua các lớp nào?

Khi bạn khai báo CPU và memory trong Pod template, ít nhất ba lớp cần đọc tách biệt:

1. **API server/admission** nhận manifest, kiểm tra schema/giá trị Quantity và có thể bổ sung mặc định hoặc từ chối do policy.
2. **Scheduler** xét **requests** và khả năng cấp phát của node (`Allocatable`), cùng node affinity, taints, topology, volume và các điều kiện khác, để quyết định node phù hợp.
3. **Kubelet + runtime** áp dụng những cơ chế giới hạn và phân chia tài nguyên cho container trên node; hệ điều hành quyết định CPU scheduling và xử lý áp lực bộ nhớ.

```mermaid
flowchart TD
    A["Manifest\nresources.requests / resources.limits"] --> B["API server + admission\nQuantity, LimitRange, ResourceQuota"]
    B --> C["Pod spec đã được chấp nhận"]
    C --> D["Scheduler\nrequests so với Node Allocatable"]
    D -->|"Phù hợp"| E["Kubelet + container runtime\ncgroups / cơ chế OS"]
    D -->|"Không phù hợp"| F["Pod Pending\nFailedScheduling"]
    E --> G["Ứng dụng chạy\nCPU usage / memory usage"]
    G --> H["Throttling, OOM hoặc eviction\nnếu xảy ra"]
```

**Requests không phải phép đo mức sử dụng**, và **limits không có nghĩa scheduler sẽ dành sẵn từng ấy tài nguyên**. Có thể gặp một Pod dùng CPU thấp hơn requests, hoặc một Pod dùng memory lớn hơn requests nhưng chưa vượt limits.

Một cấu hình tài nguyên thông thường:

```yaml
containers:
  - name: api
    image: nginx:1.27-alpine
    resources:
      requests:
        cpu: "250m"
        memory: "128Mi"
      limits:
        cpu: "500m"
        memory: "256Mi"
```

Đây là **đoạn trích Pod spec**, chưa phải manifest hoàn chỉnh. Nó diễn đạt: container xin scheduler tính nhu cầu **0,25 CPU và 128 MiB**, còn hạn mức chạy là **0,5 CPU và 256 MiB**.

## 2. Đơn vị CPU: core, millicore và decimal

Trong Kubernetes, CPU là tài nguyên có đơn vị dựa trên **CPU core**. Một đơn vị CPU tương ứng khoảng một vCPU/core logic theo cách node quảng bá năng lực; hiệu năng thực tế vẫn tùy loại CPU, virtualization và tải hệ thống.

**Quy tắc chuyển đổi chính:**

```text
1 CPU = 1 core logic tương đương = 1000m
0.5 CPU = 500m
0.25 CPU = 250m
0.1 CPU = 100m
0.001 CPU = 1m
2 CPU = 2000m
```

Chữ `m` là **milli**, nghĩa là 1/1000 đơn vị. Nó **không phải** chữ viết tắt của “megabyte”, “million cores” hay “mức sử dụng CPU tính theo phần trăm”.

| Khai báo CPU | Giá trị CPU | Có thể đọc là |
| --- | ---: | --- |
| `cpu: "1"` | 1 | Một CPU tương đương |
| `cpu: "1000m"` | 1 | Một nghìn millicore |
| `cpu: "500m"` | 0,5 | Nửa CPU |
| `cpu: "0.5"` | 0,5 | Nửa CPU |
| `cpu: "250m"` | 0,25 | Một phần tư CPU |
| `cpu: "100m"` | 0,1 | Một phần mười CPU |
| `cpu: "10m"` | 0,01 | Một phần trăm CPU |
| `cpu: "1m"` | 0,001 | Một phần nghìn CPU |

`cpu: "500m"` và `cpu: "0.5"` có cùng **giá trị yêu cầu**. Kubernetes có thể chuẩn hóa cách hiển thị Quantity khi bạn đọc lại từ API; không cần so chuỗi text từng ký tự để biết tài nguyên có bằng nhau hay không.

### 2.1. CPU request không có nghĩa container được dùng đúng bấy nhiêu

Nếu container yêu cầu `100m`:

- Scheduler tính **0,1 CPU** vào nhu cầu của Pod.
- Khi node có đủ CPU rảnh, container có thể dùng **nhiều hơn 0,1 CPU**, nếu chưa bị limit và các điều kiện runtime cho phép.
- Khi nhiều container tranh CPU, request ảnh hưởng trọng số/phân chia tương đối theo cơ chế của kubelet/runtime.
- Request **không tự cấp riêng một CPU core vật lý** cho container.

Nếu container có `limit: 500m`, mức tiêu thụ CPU trung bình bị runtime kiểm soát theo cơ chế quota/period khi loại giới hạn đó được hỗ trợ. Các khoảng CPU có thể bị **throttling**, ngay cả khi node trông còn tài nguyên rảnh.

### 2.2. Precision của CPU

Kubernetes không chấp nhận khai báo CPU có độ chính xác nhỏ hơn **1 millicore** theo quy tắc CPU resource. Ví dụ:

```yaml
# Không nên dùng: nhỏ hơn 1m, không hợp lệ về độ chính xác CPU.
resources:
  requests:
    cpu: "0.5m"
```

Nếu ứng dụng nhỏ, nên đo tải thực tế rồi chọn ít nhất `1m` cho CPU request nếu chính sách cluster cho phép; trên thực tế request quá thấp thường khiến scheduler đánh giá thiếu nhu cầu và tăng cạnh tranh khi nhiều Pod cùng node.

### 2.3. Không nhầm CPU Quantity với phần trăm

`cpu: "100m"` là **0,1 CPU**, không phải “100% CPU”, cũng không phải 10% **của toàn bộ node bất kể node có bao nhiêu core**. Trên node 8 CPU, 100m vẫn là 0,1 CPU tương đương; tỷ lệ với tổng Allocatable của node sẽ nhỏ hơn trên node 2 CPU.

Đặc biệt, `requests.cpu: "1"` không đồng nghĩa một core được pin độc quyền. Chế độ CPU Manager và QoS có thể cấp CPU riêng cho một số container đủ điều kiện theo cấu hình chuyên biệt, nhưng đó là cơ chế **khác**, không phải mặc định chỉ vì khai báo request 1 CPU.

## 3. Đơn vị memory: decimal SI và binary SI

Khác CPU, Kubernetes biểu diễn **memory như số byte**, có thể dùng hậu tố hỗ trợ cả hệ thập phân (decimal SI) lẫn nhị phân (binary SI). Các hậu tố **phân biệt chữ hoa, chữ thường và ký tự `i`**.

### 3.1. Decimal SI

| Hậu tố | Giá trị | Ví dụ |
| --- | --- | --- |
| Không có hậu tố | 1 byte | `memory: "1024"` là 1024 byte |
| `k` | 1000 byte | `memory: "100k"` là 100.000 byte |
| `M` | 1.000.000 byte | `memory: "128M"` là 128.000.000 byte |
| `G` | 1.000.000.000 byte | `memory: "1G"` là 1.000.000.000 byte |
| `T` | 10¹² byte | `memory: "1T"` là 1.000.000.000.000 byte |

### 3.2. Binary SI

| Hậu tố | Giá trị | Ví dụ |
| --- | --- | --- |
| `Ki` | 2¹⁰ = 1024 byte | `memory: "1Ki"` là 1024 byte |
| `Mi` | 2²⁰ = 1.048.576 byte | `memory: "128Mi"` là 134.217.728 byte |
| `Gi` | 2³⁰ = 1.073.741.824 byte | `memory: "1Gi"` là 1.073.741.824 byte |
| `Ti` | 2⁴⁰ byte | `memory: "1Ti"` là 1024 GiB |

So sánh:

```text
1G    = 1.000.000.000 bytes
1Gi   = 1.073.741.824 bytes
1Gi   = 1024Mi

128M  = 128.000.000 bytes
128Mi = 134.217.728 bytes

512Mi = 536.870.912 bytes
0.5Gi = 536.870.912 bytes
```

Chênh lệch giữa `G` và `Gi` có thể nhỏ với một workload thử nghiệm, nhưng với nhiều Pod, sizing sát ngưỡng và node pressure, sai lệch cộng dồn có thể gây `OOMKilled` hoặc `FailedScheduling`.

### 3.3. Bẫy kinh điển: chữ `m` trong memory

Trong Kubernetes Quantity, `m` vẫn là **milli**. Vì memory tính bằng byte, khai báo:

```yaml
# SAI VỀ Ý NGHĨA: 400m không phải 400 MB hoặc 400 MiB.
resources:
  requests:
    memory: "400m"
```

có nghĩa **0,4 byte**, không phải 400 MB. Kubernetes có thể chấp nhận cú pháp Quantity này và làm tròn/canonicalize khi diễn giải giá trị, nhưng kết quả hoàn toàn không giống nhu cầu thực. Lỗi này nguy hiểm hơn một lỗi cú pháp vì bạn có thể tưởng mình đã yêu cầu rất nhiều memory trong khi scheduler chỉ thấy lượng cực nhỏ.

Viết đúng theo nhu cầu:

```yaml
resources:
  requests:
    memory: "400Mi"  # 400 × 1.048.576 byte
```

hoặc:

```yaml
resources:
  requests:
    memory: "400M"   # 400 × 1.000.000 byte
```

**Mẹo ghi nhớ:** `m` phù hợp khi nói **millicore CPU**, còn với memory kích thước thường gặp hãy dùng `Mi`, `Gi` hoặc `M`, `G` theo quy ước đã chọn của team.

### 3.4. Case-sensitive và hậu tố không hợp lệ

Những cách viết dưới đây dễ gây lỗi:

| Khai báo | Vấn đề | Cách viết đúng hơn |
| --- | --- | --- |
| `memory: "256m"` | Chỉ là 0,256 byte trước khi xử lý Quantity, không phải 256 MiB | `"256Mi"` |
| `memory: "1g"` | `g` thường không phải hậu tố Quantity hợp lệ | `"1G"` hoặc `"1Gi"` |
| `memory: "512MB"` | `MB` không phải hậu tố Quantity của Kubernetes | `"512M"` hoặc `"512Mi"` |
| `memory: "2GiB"` | `GiB` không phải hậu tố Quantity | `"2Gi"` |
| `memory: "1024M"` | Hợp lệ nhưng không bằng 1 GiB | `"1Gi"` hoặc `"1024Mi"` nếu muốn 1 GiB |
| `cpu: "100M"` | `M` là hệ số 10⁶, không phải 100m; yêu cầu CPU khổng lồ nếu được parse | `"100m"` |
| `cpu: "0.5m"` | Độ chính xác nhỏ hơn 1m CPU | `"1m"` hoặc chọn request phù hợp |

Không dùng “B” ở cuối đơn vị Kubernetes resource chỉ vì tài liệu hệ điều hành viết MB/GB. Bộ phân tích Quantity của Kubernetes có cú pháp riêng.

## 4. YAML, Quantity và dữ liệu thực sự được API chấp nhận

### 4.1. Nên đặt Quantity trong dấu nháy

Kubernetes Quantity được biểu diễn linh hoạt, nhưng trong manifest và template có nhiều tầng YAML/JSON, **dùng chuỗi trích dẫn** giúp dễ đọc và tránh parser/coercion ngoài ý muốn:

```yaml
resources:
  requests:
    cpu: "100m"
    memory: "64Mi"
  limits:
    cpu: "500m"
    memory: "256Mi"
```

Những giá trị như `cpu: "0.5"`, `cpu: "1"` hoặc `memory: "1Gi"` đều thể hiện đúng ý nghĩa Quantity. Việc trích dẫn **không làm giá trị trở thành bí mật**, chỉ giúp manifest rõ ràng.

Một số kiểu viết thường sai:

```yaml
# Sai vị trí: requests/limits phải nằm trong resources của container.
containers:
  - name: api
    image: nginx:1.27-alpine
    requests:
      cpu: "100m"

# Đúng cấu trúc:
containers:
  - name: api
    image: nginx:1.27-alpine
    resources:
      requests:
        cpu: "100m"
```

Đoạn YAML trên chỉ để so sánh cấu trúc; **không** nên lưu hai khóa `containers` vào cùng một mapping rồi áp dụng. Trong manifest hoàn chỉnh, chỉ có một mảng `containers` đúng vị trí `spec.containers` của Pod hoặc `spec.template.spec.containers` của Deployment.

### 4.2. Giá trị sau admission có thể khác giá trị ban đầu

Khi trong namespace có `LimitRange` hoặc admission chính sách khác, API server có thể bổ sung giá trị mặc định. Do đó:

- Manifest không ghi request/limit không có nghĩa Pod cuối cùng chắc chắn không có request/limit.
- Khi một container khai báo **limit** của tài nguyên nhưng bỏ **request**, và admission **không cung cấp request mặc định**, Kubernetes có thể dùng **limit đó làm request** cho cùng tài nguyên.
- Quy tắc mặc định của `LimitRange` có thể làm giá trị khác với mong đợi nếu bạn chỉ nhìn manifest gốc.
- `ResourceQuota` hoặc `LimitRange` có thể từ chối object ngay lúc tạo, trước khi scheduler nhìn thấy Pod.

Ví dụ có thể gây bất ngờ:

```yaml
resources:
  limits:
    cpu: "2"
    memory: "2Gi"
```

Trong namespace **không có admission default request khác**, các request tương ứng có thể trở thành **2 CPU và 2 GiB**. Pod lúc ấy cần node đủ Allocatable cho lượng request lớn này, dù container bình thường chỉ tiêu thụ ít. **Đừng dựa vào việc bỏ `requests` như một cách tự động “xin ít, giới hạn nhiều”.**

Kiểm tra **Pod đã được admission chấp nhận**, không chỉ manifest nguồn:

```bash
kubectl get pod POD_NAME -n NAMESPACE -o yaml
kubectl describe pod POD_NAME -n NAMESPACE
```

### 4.3. Schema validation và server dry-run

Có thể kiểm tra manifest theo các lớp:

```bash
# Kiểm tra qua API server nhưng không lưu thay đổi (cần quyền thích hợp).
kubectl apply --dry-run=server -f resource-demo.yaml

# Quan sát đối tượng đã tạo và giá trị sau admission.
kubectl get deployment resource-demo -n resource-lab -o yaml
kubectl get pods -n resource-lab -l app=resource-demo -o yaml
```

`--dry-run=server` giúp nhận lỗi schema, Quantity và một số admission rule, nhưng **không** chứng minh Pod sẽ được lập lịch thành công hoặc container sẽ không OOM khi chạy. Nếu lỗi bị từ chối ngay, đọc thông báo API và sửa manifest; nếu object được tạo nhưng Pod còn `Pending`, kiểm tra scheduler.

## 5. Requests và limits giải quyết hai bài toán khác nhau

### 5.1. Requests: scheduler tính nhu cầu ở node

`resources.requests.cpu` và `resources.requests.memory` là nhu cầu được dùng trong bài toán lập lịch. Scheduler đánh giá tổng requests của Pod (theo quy tắc Kubernetes về container, init container, sidecar và Pod overhead nếu có) với **Node Allocatable**, không chỉ so với tổng dung lượng phần cứng.

Giả sử một node có:

```text
Capacity CPU:           4 CPU
Allocatable CPU:        3500m  (sau phần dự trữ cho hệ thống)
Tổng request đang tính: 3200m
Một Pod mới request:     500m
```

Tổng 3200m + 500m = 3700m vượt Allocatable 3500m. Scheduler có thể từ chối đặt Pod trên node đó, **ngay cả khi dashboard báo CPU hiện chỉ sử dụng 10%**. Metrics tức thời là dữ liệu **usage**; scheduler dùng **requests** và các constraint.

CPU và memory cần được xét riêng: còn CPU nhưng thiếu memory request cũng có thể khiến Pod `Pending`. Dù đủ CPU/memory, Pod vẫn có thể kẹt vì PVC topology, taints, node affinity, quota hoặc yếu tố khác.

### 5.2. Limits: runtime kiểm soát sử dụng

| Tài nguyên | Request tác động chính | Limit tác động chính | Triệu chứng điển hình |
| --- | --- | --- | --- |
| CPU | Scheduling và trọng số chia CPU khi tranh chấp | Giới hạn CPU time theo quota/throttling khi được runtime áp dụng | Latency tăng, CPU throttling |
| Memory | Scheduling, một phần tín hiệu về cam kết/eviction | Giới hạn memory sử dụng được áp dụng ở runtime | Container có thể `OOMKilled` |

**CPU limit** không có nghĩa Pod sẽ bị `OOMKilled` do CPU cao. Khi vượt ngân sách CPU, container thường bị hạn chế thời gian thực thi (**throttle**) thay vì bị kill vì CPU.

**Memory limit** không hoạt động như CPU throttle. Khi container sử dụng bộ nhớ vượt giới hạn áp dụng và không reclaim được, kernel/runtime có thể kết thúc tiến trình; Kubernetes thường hiển thị `reason: OOMKilled` cho container tương ứng. Trường hợp node bị thiếu memory tổng thể còn có thể xảy ra **eviction**, một cơ chế khác với container vượt memory limit.

### 5.3. Không phải requests/limits là dự báo hiệu năng tuyệt đối

Khai báo:

```yaml
requests:
  cpu: "500m"
  memory: "256Mi"
limits:
  cpu: "1"
  memory: "512Mi"
```

không chứng minh ứng dụng luôn đạt 500m CPU trong mọi điều kiện lỗi node, cũng không đảm bảo 512 MiB đủ để vượt mọi spike. Requests giúp scheduler phân bổ, limits bảo vệ node và các workload khác theo cơ chế OS, nhưng còn phải đo actual demand, traffic burst, GC, page cache, runtime overhead và workload dependencies.

### 5.4. Requests lớn hơn limits thường bị từ chối

Ví dụ cấu hình tự mâu thuẫn:

```yaml
resources:
  requests:
    cpu: "1000m"
    memory: "512Mi"
  limits:
    cpu: "500m"
    memory: "256Mi"
```

Request CPU là 1 CPU nhưng limit chỉ 0,5 CPU; memory request 512 MiB nhưng limit 256 MiB. Với tài nguyên có limit, Kubernetes không chấp nhận requests lớn hơn limits tương ứng. Hãy sửa yêu cầu hoặc hạn mức theo nhu cầu thực tế; **đừng cố làm cho validation qua bằng cách xóa request một cách mù quáng**.

## 6. CPU throttling, OOMKilled và Evicted

Ba hiện tượng này xuất hiện thường xuyên khi khai báo tài nguyên sai, nhưng nguyên nhân và hướng xử lý khác nhau.

### 6.1. CPU throttling: ứng dụng chậm mà container không chết

Giả sử một API cần 1 CPU trong đợt tải cao nhưng đặt:

```yaml
resources:
  requests:
    cpu: "100m"
  limits:
    cpu: "200m"
```

Container có thể bị CPU limit hạn chế xuống mức tương đương 0,2 CPU dù node còn CPU trống. Hệ quả là response latency tăng, timeout hoặc tiến trình GC kém hiệu quả. CPU throttling không nhất thiết xuất hiện thành sự kiện Kubernetes cảnh báo trong `kubectl describe pod`.

Hướng điều tra:

- Đo CPU usage và CPU throttling metrics (ví dụ qua cgroup/Prometheus đã cấu hình).
- So request/limit với p95/p99 latency và mức tải đồng thời.
- Kiểm tra ứng dụng có thật sự tiêu thụ CPU hay đang chờ I/O, network hoặc lock.
- Cân nhắc tăng CPU limit hoặc quản lý policy **không đặt CPU limit** khi phù hợp với chuẩn tài nguyên và capacity của tổ chức; vẫn cần requests hợp lý.

Không kết luận “CPU đang 200m nên app chỉ cần 200m” khi chính limit đang **ngăn app sử dụng thêm CPU**.

### 6.2. OOMKilled: bộ nhớ quá mức

Nếu container giới hạn `memory: "128Mi"` nhưng ứng dụng có peak heap, stack và page cache cần nhiều hơn mức đó, nó có thể bị OOM kill. Kiểm tra:

```bash
kubectl describe pod POD_NAME -n NAMESPACE

kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.lastState.terminated.reason}{"\t"}{.restartCount}{"\n"}{end}'

kubectl logs POD_NAME -n NAMESPACE -c CONTAINER_NAME --previous
```

`--previous` chỉ có tác dụng khi runtime còn log của lần container trước. Nếu Pod đã bị thay thế/xóa, cần hệ thống log tập trung để điều tra.

Giải pháp có thể là sửa memory leak, giảm cache, cấu hình heap phù hợp cgroup, kiểm soát batch size hoặc tăng memory limit theo nhu cầu có đo đạc. Không tăng bừa vì tổng memory của node vẫn có hạn.

### 6.3. Evicted: node chịu áp lực tài nguyên

Pod có thể bị `Evicted` khi kubelet cần giải phóng tài nguyên dưới **node pressure** (memory, disk/ephemeral storage hoặc tín hiệu eviction khác). Một Pod bị evict không đồng nghĩa nó tự vượt memory limit.

```bash
kubectl describe pod POD_NAME -n NAMESPACE
kubectl describe node NODE_NAME
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

Đọc `Reason`/`Message` của Pod, các condition `MemoryPressure`, `DiskPressure` trên node và tình trạng request/usage của workload. QoS, requests so với usage, Pod priority và chính sách eviction ảnh hưởng thứ tự xử lý; **không có một câu “Guaranteed sẽ không bao giờ bị evict”** đúng trong mọi sự cố.

### 6.4. Memory-backed volume cũng tiêu thụ memory

Một `emptyDir` với `medium: Memory` dùng bộ nhớ thay vì disk tạm thông thường. Dữ liệu trong volume loại này có thể được tính vào memory usage theo cgroup áp dụng; nếu ghi không giới hạn, ứng dụng có thể gây memory pressure/OOM dù heap của tiến trình không lớn.

Ví dụ:

```yaml
volumes:
  - name: scratch
    emptyDir:
      medium: Memory
      sizeLimit: "64Mi"
```

`sizeLimit` giúp hạn chế dung lượng volume, nhưng không thay thế requests/limits của các container hoặc giám sát tổng memory. Nếu ứng dụng cần scratch lớn, cân nhắc thiết kế storage và `ephemeral-storage` riêng, thay vì giả định mọi file tạm đều miễn phí.

## 7. QoS: BestEffort, Burstable và Guaranteed

Kubernetes có những **Quality of Service (QoS) classes** quan trọng cho quản lý tài nguyên và hành vi eviction. Phân loại dựa vào requests/limits CPU và memory của các container theo các quy tắc hiện hành.

| QoS class | Ví dụ đặc trưng | Ý nghĩa vận hành |
| --- | --- | --- |
| **BestEffort** | Không khai báo CPU/memory requests hoặc limits cho các container liên quan | Không yêu cầu bảo đảm cấp phát; dễ gặp bất lợi khi thiếu tài nguyên |
| **Burstable** | Có request/limit CPU hoặc memory nhưng chưa đạt điều kiện Guaranteed | Nhu cầu có ràng buộc, có thể sử dụng vượt request đến hạn mức khi được phép |
| **Guaranteed** | Mọi container cần CPU **và** memory request/limit đều được khai báo, và request bằng limit cho cả hai tài nguyên | Có mức cam kết tài nguyên rõ; vẫn phải xử lý node failure và các giới hạn khác |

Ví dụ container thường trong Pod Guaranteed:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "256Mi"
  limits:
    cpu: "500m"
    memory: "256Mi"
```

**Đừng chỉ nhìn một container để khẳng định cả Pod là Guaranteed.** Nếu Pod nhiều container hoặc có init/sidecar, cần xét quy tắc QoS trên **toàn Pod** và giá trị sau admission. Ngoài ra, Guaranteed không có nghĩa pod sẽ không bị OOM nếu dùng vượt memory limit, cũng không bảo đảm tránh tất cả nguyên nhân eviction.

Kiểm tra QoS thật:

```bash
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{.status.qosClass}{"\n"}'

kubectl describe pod POD_NAME -n NAMESPACE
```

### 7.1. Bẫy khi chỉ khai báo limits

Trong namespace không có default request khác, một container chỉ ghi `limits.cpu=500m`, `limits.memory=256Mi` có thể được API cấp `requests` đúng bằng limits. Kết quả là **QoS hoặc scheduling khác với dự đoán “bỏ request thì Pod vẫn BestEffort”**.

Vì vậy luôn đọc **Pod đã được chấp nhận** và kiểm tra `status.qosClass` nếu cần phân tích eviction.

## 8. Nhiều container, init container và Pod effective requests

Khi một Pod có nhiều container, scheduler không chỉ đọc requests của container đầu tiên.

### 8.1. Các app container chạy đồng thời

Ví dụ trong cùng một Pod:

| Container | CPU request | Memory request |
| --- | ---: | ---: |
| `application` | 200m | 128Mi |
| `log-sidecar` thông thường | 50m | 64Mi |
| **Tổng app containers** | **250m** | **192Mi** |

Hai container dùng chung node và cùng hoạt động, nên scheduler cần tính tổng requests phù hợp. Nếu có ba replica của Pod này, tổng requests các app container là **750m CPU và 576Mi memory**, chưa tính init containers hoặc Pod overhead.

### 8.2. Init container và native sidecar không có phép cộng đơn giản duy nhất

Init container **thông thường** chạy lần lượt trước các app container. Với Pod chỉ có init container thông thường, một phần effective request được tính dựa trên **mức lớn nhất** của các init container so với **tổng app container requests**, chứ không đơn giản cộng tất cả init container lại như thể chúng chạy đồng thời.

Tuy nhiên, **native sidecar** ở `initContainers` với `restartPolicy: Always` có thể tiếp tục hoạt động cùng các bước init sau và app containers. Kế hoạch tài nguyên phải tính giai đoạn **chạy chồng lấn** đó; không được xem sidecar như một init container ngắn chỉ xuất hiện rồi biến mất.

Ngoài ra, Kubernetes có thể tính **Pod overhead** hoặc các tài nguyên cấp Pod trên các phiên bản/tính năng phù hợp. Vì vậy khi sizing chính xác, hãy tham khảo Pod spec thực tế và quy tắc tài nguyên theo phiên bản cluster, thay vì áp một công thức cộng đơn giản cho mọi trường hợp.

### 8.3. CPU/memory khác ephemeral-storage và hugepages

`resources.requests`/`limits` còn có thể chứa những loại tài nguyên khác, chẳng hạn `ephemeral-storage` hoặc hugepages. `ephemeral-storage` là dung lượng lưu trữ cục bộ tạm, sử dụng đơn vị byte tương tự memory nhưng **không phải memory RAM**.

Ví dụ:

```yaml
resources:
  requests:
    cpu: "100m"
    memory: "128Mi"
    ephemeral-storage: "256Mi"
  limits:
    cpu: "500m"
    memory: "512Mi"
    ephemeral-storage: "1Gi"
```

Không nhầm `memory: 512Mi` với dung lượng ổ đĩa của `emptyDir` mặc định. Vấn đề `DiskPressure` hoặc vượt local ephemeral storage có cơ chế eviction/giám sát riêng tùy cluster, nên cần quan sát cả disk và memory.

## 9. LimitRange và ResourceQuota: chính sách namespace

### 9.1. LimitRange định nghĩa mặc định và giới hạn container

Một namespace có thể có `LimitRange` để đặt request/limit mặc định hoặc giới hạn min/max:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: demo-container-limits
  namespace: resource-lab
spec:
  limits:
    - type: Container
      min:
        cpu: "25m"
        memory: "16Mi"
      max:
        cpu: "2"
        memory: "1Gi"
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "500m"
        memory: "256Mi"
```

Đây là **manifest minh họa**, không bắt buộc áp vào namespace lab của bài học. Khi thực sự được áp dụng, những Pod mới có thể nhận requests/limits mặc định, hoặc bị admission từ chối nếu vượt min/max.

Quan sát:

```bash
kubectl get limitrange -n resource-lab
kubectl describe limitrange demo-container-limits -n resource-lab
```

Nếu namespace đã có LimitRange của tổ chức, không ghi đè nó chỉ để thử. Hãy tạo namespace riêng và đọc hiệu ứng sau admission.

### 9.2. ResourceQuota giới hạn ngân sách namespace

Ví dụ:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: example-compute-budget
  namespace: resource-lab
spec:
  hard:
    requests.cpu: "2"
    requests.memory: "2Gi"
    limits.cpu: "4"
    limits.memory: "4Gi"
    pods: "20"
```

ResourceQuota kiểm soát **tổng nhu cầu/giới hạn theo namespace**. Nó không đặt riêng hai core CPU vào một node cố định cho namespace và không bảo đảm hiệu năng “2 CPU độc quyền” giữa các team.

Nếu tổng requests của các Pod mới làm vượt quota, API có thể từ chối tạo Pod. Triệu chứng có thể xuất hiện trong Events của ReplicaSet/Deployment như lỗi tạo Pod do `exceeded quota`, khác với một Pod đã tạo rồi `Pending` vì `Insufficient cpu` trong scheduler.

Kiểm tra:

```bash
kubectl get resourcequota -n resource-lab
kubectl describe resourcequota -n resource-lab
kubectl get events -n resource-lab \
  --sort-by=.metadata.creationTimestamp
```

### 9.3. Liên hệ với HPA

Khi HPA dựa trên **CPU utilization percentage**, mức utilization liên quan đến CPU usage **so với CPU requests**, không phải tỷ lệ CPU của toàn node hay CPU limits. Ví dụ usage 200m với request 100m tương ứng **200% utilization theo request**, dù limit CPU là 1 core.

Nếu CPU requests quá nhỏ, HPA có thể nhìn thấy utilization cao và scale mạnh; nếu requests quá lớn, utilization trông thấp. Nhưng HPA còn phụ thuộc metrics, tolerance, readiness, policy và số replica có thể cấp phát.

Không thay requests chỉ để “làm đẹp” phần trăm HPA; phải xác định nhu cầu thật và mục tiêu autoscaling. Nếu container liên quan không có CPU request, một số phép tính HPA theo CPU utilization có thể không thực hiện được theo cách mong muốn.

## 10. Thực hành: khai báo và xác minh CPU/memory

Lab minh họa một Deployment nhẹ gồm hai Pod BusyBox, không cần quyền host hay dữ liệu nhạy cảm. Mục tiêu là phân biệt **declared resources**, **admitted resources**, **observed usage**, không cố tình tạo OOM hoặc tải CPU nặng trên node dùng chung.

### 10.1. Chuẩn bị

Chỉ chạy trong cluster lab có quyền tạo namespace/Deployment và có node chạy được image `busybox:1.36`:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get storageclass
kubectl create namespace resource-lab
```

Lệnh `get storageclass` chỉ để quan sát môi trường; bài lab này **không cần PVC**. Nếu `resource-lab` đã tồn tại và thuộc nhóm khác, **không tái sử dụng hay xóa namespace ấy**; chọn namespace riêng và thay thống nhất trong manifest/lệnh.

### 10.2. Viết manifest có đơn vị tường minh

Tạo file `resource-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: resource-demo
  namespace: resource-lab
  labels:
    app: resource-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: resource-demo
  template:
    metadata:
      labels:
        app: resource-demo
    spec:
      terminationGracePeriodSeconds: 15
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "resource-demo heartbeat"
                sleep 30
              done
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "250m"
              memory: "128Mi"
```

Mỗi Pod gồm một container có:

- CPU request **100m = 0,1 CPU** và CPU limit **250m = 0,25 CPU**.
- Memory request **64Mi = 67.108.864 byte** và limit **128Mi = 134.217.728 byte**.
- Hai replica có tổng **200m CPU request** và **128Mi memory request**, chưa kể overhead nếu có.

Manifest có vòng lặp `sleep` nên CPU usage thật thường thấp hơn request. Đây là ví dụ cố ý để bạn thấy request không phải phép đo ứng dụng đang dùng bao nhiêu CPU.

### 10.3. Kiểm tra trước khi tạo

```bash
kubectl apply --dry-run=server -f resource-demo.yaml
```

Nếu bị từ chối do `LimitRange`, `ResourceQuota` hoặc schema, đọc lỗi và sửa đúng nguyên nhân. Không gỡ policy của namespace dùng chung chỉ để demo.

### 10.4. Áp manifest và xem trạng thái

```bash
kubectl apply -f resource-demo.yaml

kubectl rollout status deployment/resource-demo \
  -n resource-lab --timeout=180s

kubectl get deployments,pods -n resource-lab -o wide
kubectl describe deployment resource-demo -n resource-lab
```

Nếu Pod `Pending`, dùng `kubectl describe pod` và Events trước khi suy ra lỗi resource request. Chỉ khi Pod đã được tạo, scheduler mới có thể báo `Insufficient cpu` hoặc `Insufficient memory` cụ thể cho Pod đó.

### 10.5. Đọc giá trị Pod được admission chấp nhận

Liệt kê Pod:

```bash
kubectl get pods -n resource-lab -l app=resource-demo
```

Thay `POD_NAME` bằng một tên từ output:

```bash
kubectl get pod POD_NAME -n resource-lab \
  -o jsonpath='{range .spec.containers[*]}{.name}{" CPU request="}{.resources.requests.cpu}{" CPU limit="}{.resources.limits.cpu}{" Memory request="}{.resources.requests.memory}{" Memory limit="}{.resources.limits.memory}{"\n"}{end}'

kubectl get pod POD_NAME -n resource-lab \
  -o jsonpath='{.status.qosClass}{"\n"}'

kubectl describe pod POD_NAME -n resource-lab
```

Với manifest không bị admission sửa, Pod có CPU/memory request và limit khác nhau, nên QoS thường là **Burstable**. Nếu cluster có admission rule thay đổi cấu hình, hãy tin vào Pod spec thực tế thay vì giả định kết quả.

### 10.6. Phân biệt usage với requests/limits

Nếu Metrics Server hoặc metrics pipeline tương ứng đang hoạt động:

```bash
kubectl top pods -n resource-lab --containers
kubectl top nodes
```

Output `kubectl top` thường biểu diễn CPU bằng `m` và memory bằng `Mi` hoặc đơn vị phù hợp. Số này là **usage ở thời điểm quan sát**, không phải request/limit. Nếu gặp lỗi `Metrics API not available`, bài lab vẫn có thể tiếp tục: đây là thiếu nguồn metrics, không tự động là lỗi Pod hoặc resources.

`kubectl top` không hiển thị trực tiếp tất cả chỉ số CPU throttling hay peak memory. Khi cần right-sizing chuẩn production, hãy dùng monitoring có chuỗi thời gian và metrics cgroup phù hợp.

### 10.7. Thay request/limit theo kế hoạch

Trên Deployment **lab** này, thử thay CPU request và limit:

```bash
kubectl set resources deployment/resource-demo \
  -n resource-lab -c worker \
  --requests=cpu=150m,memory=64Mi \
  --limits=cpu=400m,memory=128Mi

kubectl rollout status deployment/resource-demo \
  -n resource-lab --timeout=180s

kubectl get pods -n resource-lab -l app=resource-demo -o wide
```

Sửa resources trong **Pod template** của Deployment sẽ tạo một lần rollout mới; Pod cũ được thay theo chiến lược controller. Kiểm tra resources ở Pod mới, vì chỉnh Deployment không thay đổi trực tiếp cgroup của Pod cũ theo thao tác thông thường này.

Quan sát sự khác biệt: scheduler sẽ dùng **150m CPU request** của mỗi Pod mới, trong khi limit mới là **400m**. Không nên lấy kết quả lab nhẹ để kết luận giá trị này phù hợp production.

### 10.8. Dọn lab

```bash
kubectl delete deployment resource-demo -n resource-lab

# Chỉ xóa namespace nếu chính bạn đã tạo riêng và không có dữ liệu cần giữ.
kubectl delete namespace resource-lab
```

Không xóa namespace dùng chung. Xóa namespace có thể xóa mọi tài nguyên namespaced của người khác, bao gồm Secret, PVC và workload ngoài bài lab.

## 11. Bảng lỗi khai báo phổ biến và cách sửa

| Triệu chứng / lỗi | Nguyên nhân điển hình | Hướng xử lý |
| --- | --- | --- |
| Pod `Pending` với `Insufficient cpu` | Tổng CPU requests không vừa Node Allocatable | Kiểm tra requests, allocatable, quota, autoscaling; không chỉ nhìn CPU usage |
| Pod `Pending` với `Insufficient memory` | Memory requests vượt năng lực node phù hợp | Giảm nhu cầu dựa trên số liệu, tăng capacity, xét node constraints |
| Pod bị `OOMKilled` | Container dùng quá memory limit hoặc có lỗi bộ nhớ | Đọc lastState, logs, metrics; kiểm tra heap/cache/volume memory |
| Pod `Evicted` | Node memory/disk pressure, kubelet eviction | Đọc Pod message, Node conditions và usage |
| API từ chối vì quantity invalid | Hậu tố sai `GB`/`GiB`/`1g`, hoặc CPU precision quá nhỏ | Dùng `Mi`/`Gi` và millicore hợp lệ, server dry-run |
| Pod tạo được nhưng request memory bé bất thường | Nhập `400m` thay vì `400Mi` hoặc `400M` | Kiểm tra YAML và Pod spec; sửa đơn vị |
| CPU request rất lớn ngoài dự kiến | Nhập `100M` thay vì `100m` | Sửa chữ hoa/thường của suffix |
| Container chậm, restart count không tăng | Có thể CPU throttling do limit quá thấp | Đo cgroup throttling, CPU usage và latency |
| API từ chối vì exceeded quota | ResourceQuota namespace không đủ ngân sách | Đọc ResourceQuota used/hard và controller Events |
| Pod spec tự có requests dù manifest bỏ trống | LimitRange default hoặc request được suy từ limit | Đọc Pod đã admission, LimitRange |
| Bỏ request nhưng Pod vẫn không chạy được | Request được mặc định bằng limit lớn | Đặt request hợp lý và xem LimitRange |
| Pod Ready nhưng app bị timeout | CPU limit/throttling, memory GC, network/DB khác | Dùng metrics và traces; readiness không chứng minh SLO |
| CPU metrics là `5m` dù request `100m` | Usage nhỏ hơn request là bình thường | Không “sửa” request chỉ dựa vào một snapshot |
| HPA CPU utilization quá cao | Requests CPU quá nhỏ hoặc workload thực sự thiếu CPU | So usage/request và load test, không chỉnh mù |
| Sidecar làm Pod khó schedule | Quên cộng requests nhiều container hoặc native sidecar | Xem toàn Pod và quy tắc effective resource |
| Pod có volume `emptyDir.medium: Memory` gây áp lực RAM | Dữ liệu file trong RAM và container usage tăng | Giới hạn volume, đánh giá tổng memory/cgroup |

## 12. Quy trình điều tra từng lớp

### Bước 1 — Xác minh API/admission trước

```bash
kubectl config current-context
kubectl describe deployment DEPLOYMENT_NAME -n NAMESPACE
kubectl get limitrange,resourcequota -n NAMESPACE
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

Nếu controller báo không tạo được Pod vì quota/LimitRange, scheduler chưa có Pod để sắp lịch. Sửa admission policy hoặc resource sizing theo quyền hạn và quy trình, không khởi động lại kubelet vô cớ.

### Bước 2 — Nếu Pod đã có nhưng Pending, đọc scheduler

```bash
kubectl get pod POD_NAME -n NAMESPACE -o wide
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get nodes -o wide
kubectl describe node NODE_NAME
```

Đọc `FailedScheduling`, CPU/memory Allocatable, tổng requests, node affinity, tolerations, taints, volume topology và trạng thái node. **Không đủ CPU/memory** là một khả năng, không phải nguyên nhân duy nhất.

### Bước 3 — Nếu Pod chạy nhưng chậm hoặc crash, đọc kubelet/runtime

```bash
kubectl get pod POD_NAME -n NAMESPACE -o yaml
kubectl describe pod POD_NAME -n NAMESPACE
kubectl logs POD_NAME -n NAMESPACE -c CONTAINER_NAME --tail=100
kubectl logs POD_NAME -n NAMESPACE -c CONTAINER_NAME --previous

# Chỉ dùng khi Metrics Server có sẵn:
kubectl top pod POD_NAME -n NAMESPACE --containers
```

Phân biệt:

- `OOMKilled`: xem memory limits, peak, leaks, heap, page cache và memory-backed volume.
- `Evicted`: xem Pod events, node pressure và policy eviction.
- Latency tăng mà không có restart: xem CPU throttling metrics, lock/IO/network trước khi tăng limits.
- Pod `CrashLoopBackOff`: có thể do command/args, dependencies, probes hoặc ứng dụng, không mặc định là OOM.

### Bước 4 — Xác nhận lại khi thay đổi

Nếu sửa requests/limits của một Deployment, Pod template đổi và controller thực hiện rollout. Dùng:

```bash
kubectl rollout status deployment/DEPLOYMENT_NAME \
  -n NAMESPACE --timeout=180s
kubectl get pods -n NAMESPACE -l app=APP_LABEL -o wide
```

Đánh giá kết quả bằng CPU throttling, memory peak, Pod Ready, latency, error rate và HPA behavior. Không coi `rollout status` thành công là bằng chứng đã right-size đúng.

## 13. Quy trình chọn request và limit có căn cứ

### 13.1. Lấy baseline trước khi đặt giá trị

Đối với workload mới:

1. Xác định traffic/profile: idle, typical load, peak burst, batch và thời gian xử lý yêu cầu.
2. Thu thập CPU usage theo thời gian, đặc biệt trong đợt tải thật; đo memory **working set**, peak, RSS hoặc chỉ số phù hợp với runtime.
3. Đối chiếu số liệu với số replica và khả năng autoscale.
4. Dự phòng cho burst, GC, cache, log buffers, sidecar và init container.
5. Chọn requests đủ phản ánh nhu cầu mà scheduler cần cấp phát, thay vì tối thiểu hóa request để “nhét nhiều Pod hơn”.
6. Chọn limits theo policy bảo vệ node và đặc tính ứng dụng; đánh giá chi phí CPU throttling và rủi ro memory OOM.
7. Load test, quan sát, sửa theo vòng lặp và theo dõi sau triển khai.

### 13.2. Khi nào cân nhắc không đặt CPU limit?

Một số hệ thống ưu tiên tránh throttling quá mức đối với workload latency-sensitive. Trong phạm vi policy cluster và khi node được quản trị capacity tốt, có thể cân nhắc **đặt CPU requests hợp lý mà không đặt CPU limit**. Container vẫn bị cạnh tranh CPU khi node bận; đây không phải quyền dùng CPU vô hạn được bảo đảm.

Ngược lại, môi trường multi-tenant cần hạn chế mức độ chiếm CPU của workload không tin cậy có thể yêu cầu CPU limit. Không có một đáp án chung cho mọi team; quyết định dựa trên chính sách, metrics, ưu tiên latency và isolation.

### 13.3. Memory limit cần tính peak và hành vi OOM

Memory usage của runtime (ví dụ JVM, Node.js, Python, Go) không chỉ gồm một biến “heap”:

- Heap, stack, native buffers, runtime metadata, JIT, thread stacks.
- Cache và page cache được tính theo cơ chế cgroup.
- Dữ liệu `emptyDir` trong memory, memory map, xử lý file lớn.
- Sidecar cùng Pod có memory limit/usage riêng.

Nếu memory limit đặt quá sát working set bình thường, container có thể crash dưới đợt tải vừa phải. Nếu để quá cao trên node nhỏ, Pod khác và node có thể bị ảnh hưởng bởi memory pressure. Đo peak và dùng **safety margin có căn cứ**, không sao chép limit CPU/memory của dịch vụ khác.

### 13.4. Đo sau rollout và quay lại source of truth

Khi thay resources bằng `kubectl set resources` trong sự cố, hãy đồng bộ manifest Git/Helm/GitOps để tránh reconciler khôi phục số cũ. Cập nhật alert về CPU throttle, OOM, Pending, quota và node pressure. Mỗi lần right-sizing nên có tiêu chí thành công và cách quay về cấu hình cũ nếu latency/availability xấu đi.

## 14. Checklist trước khi đưa resource manifest vào production

- [ ] Mọi CPU Quantity dùng đơn vị nhất quán như `m` hoặc số core, không nhầm `m` với `M`.
- [ ] Mọi memory Quantity dùng `Mi`/`Gi` hoặc `M`/`G` nhất quán; không dùng `m` khi muốn MB.
- [ ] Không dùng hậu tố `MB`, `GB`, `GiB` và đã kiểm tra chữ hoa/thường.
- [ ] CPU request không có độ chính xác nhỏ hơn 1m.
- [ ] `requests` nằm đúng trong `resources.requests`, `limits` nằm đúng trong `resources.limits` của container.
- [ ] Request không vượt limit cùng tài nguyên; giá trị tương thích LimitRange và ResourceQuota của namespace.
- [ ] Đã xét **toàn bộ container**, init containers, native sidecars và Pod overhead theo phiên bản cluster.
- [ ] Requests dựa trên số liệu đủ đại diện cho scheduler; không nhầm với usage tức thời.
- [ ] CPU limits được cân nhắc theo yêu cầu latency và isolation, có theo dõi throttling.
- [ ] Memory limits đủ cho peak có dự phòng, có alert OOMKilled và eviction.
- [ ] Đã kiểm tra Node Allocatable, quota, autoscaling, topology và headroom cho rollout.
- [ ] Đã server dry-run manifest và đọc Pod sau admission để xem defaults/policies thực tế.
- [ ] HPA CPU utilization được hiệu chỉnh cùng requests, không nhầm với % CPU node.
- [ ] Có dashboard/alert cho CPU, memory, application latency/error, OOM, Pending và quota.
- [ ] Đã xác nhận đúng kubeconfig context/namespace và source of truth sẽ không ghi đè thay đổi.

## 15. Câu hỏi tự kiểm tra

1. `cpu: "500m"` bằng bao nhiêu CPU? Có bằng `cpu: "0.5"` không?
2. `cpu: "100m"` là 10% của một CPU hay 10% **của toàn bộ node**?
3. `memory: "128M"` và `memory: "128Mi"` có cùng số byte không?
4. Vì sao `memory: "400m"` là một lỗi cực kỳ nguy hiểm dù Quantity có thể parse được?
5. Khai báo `memory: "1GB"` có phải cú pháp Quantity đúng của Kubernetes không?
6. `cpu: "100M"` khác `cpu: "100m"` thế nào?
7. Vì sao Pod có CPU usage thấp vẫn có thể `Pending` với `Insufficient cpu`?
8. CPU limit quá thấp thường dẫn tới throttling hay OOMKilled?
9. Khác nhau giữa `OOMKilled` và `Evicted` là gì?
10. Khi chỉ đặt `limits.memory` mà không có request, vì sao scheduler có thể tính request bằng limit?
11. Vì sao cấu hình resources ở container thứ nhất chưa đủ để kết luận tổng resource request của một Pod nhiều container?
12. Pod `Guaranteed` có tuyệt đối không thể OOM hoặc evict không?
13. HPA CPU utilization dựa trên usage so với CPU request hay CPU limit?
14. `kubectl top` đo request, limit hay usage?
15. Nếu bạn sửa resources của Deployment, cần kiểm tra gì sau khi Pod mới rollout?

**Gợi ý:** (1) 0,5 CPU, bằng nhau; (2) 10% của một CPU tương đương; (3) không, `M` thập phân và `Mi` nhị phân; (4) `m` là milli của một byte, không phải MiB; (5) không, dùng `G` hoặc `Gi`; (6) `M` là 10⁶ còn `m` là 10⁻³; (7) scheduler dùng requests/Allocatable, không phải usage tức thời; (8) throttling; (9) container vượt limit so với node pressure/eviction; (10) quy tắc mặc định khi không có admission request default; (11) cần tổng app + effective init/native sidecar/overhead; (12) không; (13) CPU request; (14) usage; (15) Pod spec sau admission, Ready, latency, CPU throttle, OOM và node pressure.

## Tổng kết

Trong Kubernetes, **`1000m CPU = 1 CPU`**, còn bộ nhớ được khai báo bằng **byte và các hậu tố Quantity**. `M/G` là thập phân, `Mi/Gi` là nhị phân; đặc biệt, **`memory: "400m"` không phải 400 MiB**. Chữ hoa/thường, hậu tố và precision là một phần của ý nghĩa tài nguyên, không phải chỉ là hình thức YAML.

**Requests** giúp scheduler quyết định đặt Pod và ảnh hưởng phân chia tài nguyên; **limits** được kubelet/runtime dùng để giới hạn mức tiêu thụ. CPU quá limit có thể bị **throttling**, memory quá limit có thể dẫn tới **OOMKilled**, còn node pressure có thể dẫn tới **Evicted**. Admission qua `LimitRange`/`ResourceQuota`, nhiều container, QoS và HPA làm bài toán thực tế phức tạp hơn một cặp con số CPU/memory.

Vận hành an toàn đòi hỏi đọc **manifest, Pod spec sau admission, Node Allocatable và metrics** cùng nhau. Dùng unit chính xác, thử manifest bằng server dry-run, giám sát throttling/OOM, điều chỉnh dựa trên tải thực và đồng bộ source of truth sẽ giúp workload ổn định hơn, tránh lãng phí tài nguyên và hạn chế các sự cố do lỗi khai báo đơn vị.
