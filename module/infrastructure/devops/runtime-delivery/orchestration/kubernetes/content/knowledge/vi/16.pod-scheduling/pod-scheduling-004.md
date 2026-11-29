# Pod affinity và anti-affinity theo quan hệ giữa workload

> **Chương:** Lập lịch Pod  
> **Phạm vi:** Kubernetes không chỉ chọn node theo CPU, memory hay nhãn của chính node. Trong nhiều hệ thống, **vị trí của một Pod còn phụ thuộc vào những Pod khác đang chạy**: một worker muốn gần cache để giảm độ trễ; các replica API cần tránh cùng một node để giảm nguy cơ gián đoạn đồng thời; một nhóm thành viên có thể được trải giữa các zone. **Pod affinity** và **pod anti-affinity** cho phép diễn đạt các quan hệ đó trong Pod spec và để scheduler tính toán nơi chạy phù hợp. Bài này giải thích cú pháp, điều kiện bắt buộc/ưu tiên, topology, phạm vi namespace, giới hạn và cách kiểm chứng bằng thực hành.

## Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Phân biệt **pod affinity**, **pod anti-affinity**, **node affinity** và **topology spread constraints** theo đúng câu hỏi mà mỗi công cụ giải quyết.
2. Hiểu Pod affinity/anti-affinity dùng **Pod labels** để nhận diện workload liên quan, sau đó dùng **node topology labels** để xác định miền đặt Pod.
3. Viết `requiredDuringSchedulingIgnoredDuringExecution` và `preferredDuringSchedulingIgnoredDuringExecution` với `labelSelector`, `topologyKey`, `weight`.
4. Giải thích **hard constraint** ở bước lọc node và **soft preference** ở bước chấm điểm, không nhầm “ưu tiên” với “bảo đảm”.
5. Dùng `kubernetes.io/hostname` để co-locate hoặc tách replica theo node; biết khi nào `topology.kubernetes.io/zone` phù hợp hơn.
6. Xác định mặc định namespace, sử dụng `namespaces` hoặc `namespaceSelector` có chủ đích, tránh match quá rộng giữa các ứng dụng.
7. Tạo lab hai Deployment `placement-backend` và `placement-frontend`, quan sát frontend bị buộc chạy cùng node với backend.
8. Thử Deployment có hard anti-affinity tách các replica, biết lý do Pod `Pending` khi chỉ có một node đủ điều kiện.
9. Chẩn đoán quan hệ affinity bất khả thi khi kết hợp với nodeSelector, taints, resource requests, zone và rollout surge.
10. Thiết kế yêu cầu availability thực tế thay vì suy ra “đặt cách nhau” đồng nghĩa workload luôn highly available.

---

## 1. Tại sao vị trí Pod khác nhau lại quan trọng?

Giả sử hệ thống có các thành phần:

```text
frontend API → backend API → cache
           ↘ database
```

Về mặt service discovery, frontend có thể gọi backend qua Service, không nhất thiết biết Pod nào chạy trên node nào. Nhưng placement vẫn tác động đến:

- **Độ trễ:** Hai workload trao đổi dữ liệu lớn hoặc gọi nhau nhiều có thể được hưởng lợi khi cùng node/zone, tùy kiến trúc mạng.
- **Khả năng chịu lỗi:** Nếu ba replica đều đặt trên một node, mất node đó có thể làm cả ba Pod cùng mất.
- **Tài nguyên:** Co-location hai ứng dụng CPU/memory nặng có thể khiến node quá tải dù đường mạng ngắn hơn.
- **Failure domain:** Nhiều node trong cùng availability zone vẫn có thể chịu sự cố chung.
- **Ràng buộc đặc thù:** Pod xử lý dữ liệu có thể cần gần một data service hoặc ở nơi thỏa yêu cầu network/storage.

Kubernetes hỗ trợ mô tả **quan hệ giữa Pod với Pod** qua `.spec.affinity.podAffinity` và `.spec.affinity.podAntiAffinity`.

```mermaid
flowchart TB
    NEW["Pod mới: placement-frontend"] --> SCHED["kube-scheduler"]
    SCHED --> SELECT["Tìm Pod đã tồn tại khớp labelSelector + namespace"]
    SELECT --> TOPO["Lấy topologyKey trên node của các Pod khớp"]
    TOPO --> FILTER["required: lọc node đủ điều kiện"]
    FILTER --> SCORE["preferred: chấm điểm node còn lại"]
    SCORE --> BIND["Gán Pod lên node được chọn"]
    BIND --> RUN["Kubelet khởi tạo container"]
```

Sơ đồ là mô hình khái niệm, không phải toàn bộ chuỗi scheduler plugins. Các điều kiện khác như resource requests, taints, node affinity, volumes và quota cũng ảnh hưởng kết quả.

### 1.1. Bốn công cụ placement cần phân biệt

| Cơ chế | Đối tượng được đối chiếu | Câu hỏi điển hình |
| --- | --- | --- |
| `nodeSelector` | Nhãn **node** | Chỉ chạy trên node có `disktype=ssd` |
| `nodeAffinity` | Nhãn **node** với quy tắc phong phú hơn | Bắt buộc/ưu tiên node thuộc pool hoặc vùng phù hợp |
| `podAffinity` | Nhãn **Pod khác**, sau đó topology của node chứa Pod đó | Muốn đặt gần Pod backend/cache |
| `podAntiAffinity` | Nhãn **Pod khác**, sau đó topology | Muốn tránh đặt cùng node/zone với replica tương tự |
| `topologySpreadConstraints` | Phân bố số Pod khớp selector qua các domain | Muốn cân bằng replica giữa node hoặc zone |

`podAntiAffinity` không phải từ đồng nghĩa với `nodeAffinity` có operator `NotIn`. Một cơ chế nói về **Pod khác**, một cơ chế nói về **node label**.

### 1.2. Scheduling là một quyết định tại thời điểm đặt Pod

Tên đầy đủ thường thấy:

```yaml
requiredDuringSchedulingIgnoredDuringExecution:
```

Ý nghĩa:

- **RequiredDuringScheduling:** Điều kiện phải đạt khi scheduler quyết định node.
- **IgnoredDuringExecution:** Sau khi Pod đã được đặt, việc những Pod khác bị xóa/chuyển node hoặc nhãn thay đổi **không tự động khiến Pod đang chạy bị evict** chỉ vì quan hệ này không còn đúng.

Affinity/anti-affinity không phải một controller liên tục “kéo Pod sang node tốt hơn”. Muốn thay vị trí Pod đang chạy thường cần replacement/rescheduling theo cơ chế workload, cùng quy trình an toàn ứng dụng.

---

## 2. Pod labels, node labels và `topologyKey`

Cơ chế inter-pod affinity dùng **hai hệ nhãn** khác nhau:

1. `labelSelector` tìm **Pod** liên quan, ví dụ các Pod có `app=placement-backend`.
2. `topologyKey` chỉ một **nhãn trên node**, ví dụ `kubernetes.io/hostname`, nhằm xác định nhóm node cùng domain.

Ví dụ:

```yaml
podAffinity:
  requiredDuringSchedulingIgnoredDuringExecution:
    - labelSelector:
        matchLabels:
          app: placement-backend
      topologyKey: kubernetes.io/hostname
```

Scheduler tìm những Pod `app=placement-backend` trong phạm vi namespace phù hợp, xem node của những Pod đó, rồi chỉ chấp nhận node nằm trong cùng domain `kubernetes.io/hostname` với ít nhất một Pod khớp, nếu không có ràng buộc khác cản trở.

### 2.1. Pod label không phải Deployment name

Trong manifest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backend-release
spec:
  selector:
    matchLabels:
      app: placement-backend
  template:
    metadata:
      labels:
        app: placement-backend
```

Pod affinity tìm nhãn ở **Pod template được áp dụng lên Pod**, chứ không tìm tên `backend-release` và không suy luận rằng Service nào đó có tên `backend-release`.

Nếu Pod không có `app=placement-backend`, rule trên sẽ không match, dù Pod có liên quan về mặt nghiệp vụ.

### 2.2. Node topology labels

Hai key phổ biến:

| `topologyKey` | Domain được phân biệt | Cách diễn giải |
| --- | --- | --- |
| `kubernetes.io/hostname` | Thường đại diện từng node | “Cùng node” hoặc “khác node” |
| `topology.kubernetes.io/zone` | Availability zone | “Cùng zone” hoặc “khác zone” |
| `topology.kubernetes.io/region` | Region | Quy tắc quan hệ ở vùng địa lý lớn hơn |
| Label node do tổ chức quản lý | Rack, pool, failure-domain tùy thiết kế | Chỉ đáng tin nếu label được gán nhất quán |

Ví dụ hai node:

```text
worker-a: hostname=worker-a, zone=zone-1
worker-b: hostname=worker-b, zone=zone-1
worker-c: hostname=worker-c, zone=zone-2
```

- Anti-affinity theo **hostname**: hai Pod không nằm cùng node nếu có đủ node hợp lệ.
- Anti-affinity theo **zone**: hai Pod không nằm cùng availability zone nếu đủ zone hợp lệ.
- Affinity theo **zone**: Pod mới có thể nằm trên một node **khác** nhưng cùng zone với Pod tham chiếu.

**Cùng zone không đồng nghĩa cùng node.** Nếu mục tiêu là giảm mất toàn bộ replicas khi một zone ngừng hoạt động, chỉ tách theo hostname chưa đủ.

### 2.3. Kiểm tra nhãn node thật trước khi thiết kế

```bash
kubectl get nodes -o wide

kubectl get nodes \
  -L kubernetes.io/hostname,topology.kubernetes.io/zone,topology.kubernetes.io/region

kubectl describe node TEN_NODE
```

Không đoán cluster có đủ hai hoặc ba zone. Cluster một node, kind/minikube, on-premise hay bare metal có thể thiếu `topology.kubernetes.io/zone`.

Trong lab chỉ **đọc** node labels, không cần gán nhãn mới lên node thuộc người khác. Việc gán sai label zone có thể làm scheduler đưa ra quyết định dựa trên một topology **không phản ánh failure domain thật**.

### 2.4. `labelSelector` dùng cú pháp Kubernetes LabelSelector

Có thể dùng `matchLabels`:

```yaml
labelSelector:
  matchLabels:
    app: backend
    environment: staging
```

Hai điều kiện cùng phải đúng (*AND*).

Hoặc `matchExpressions`:

```yaml
labelSelector:
  matchExpressions:
    - key: app
      operator: In
      values:
        - backend
        - cache
    - key: environment
      operator: NotIn
      values:
        - production
```

Các operator LabelSelector thông dụng gồm `In`, `NotIn`, `Exists`, `DoesNotExist`. Cần chú ý semantics của key vắng mặt khi sử dụng phủ định, và kiểm thử selector với nhãn Pod live; không suy luận “NotIn” là cách thay thế hoàn toàn của điều kiện bắt buộc tồn tại key.

---

## 3. `podAffinity`: muốn Pod ở gần workload khác

**Pod affinity** diễn đạt điều kiện: “Node của Pod mới nên/được yêu cầu nằm trong cùng topology domain với Pod thỏa selector”.

Các tình huống:

- Worker xử lý lượng dữ liệu lớn muốn cùng node với local cache.
- Adapter cần chạy trong cùng zone với một dịch vụ dữ liệu.
- Một Pod hỗ trợ batch cần gần nhóm coordinator do sản phẩm quy định.
- Một thành phần phụ thuộc vào latency liên vùng và đã đo lợi ích từ co-location.

Tuy vậy, **cùng node không bắt buộc là tốt hơn**: hai workload có thể tranh CPU/memory, NIC và disk, làm giảm performance. Cần đo cả network latency lẫn resource contention.

### 3.1. Hard pod affinity

Ví dụ mảnh Pod spec:

```yaml
affinity:
  podAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: placement-backend
        topologyKey: kubernetes.io/hostname
```

Kết quả mong đợi:

- Nếu có Pod backend khớp selector đang được đặt trên `worker-a`, node thuộc domain hostname tương ứng có thể là candidate.
- Nếu node đó đủ capacity và đáp ứng những điều kiện scheduling khác, Pod frontend có thể được đặt trên đó.
- Nếu backend chưa được schedule ở đâu, không node nào có quan hệ cần thiết, Pod frontend có thể `Pending` tới khi backend xuất hiện.
- Nếu backend chỉ trên node bị taint mà frontend không tolerates, hard affinity không “bỏ qua” taint; Pod vẫn có thể `Pending`.

**Hard affinity là một ràng buộc để tạo Pod mới, không phải một quyền được bỏ qua tất cả quy tắc khác.**

### 3.2. Một Pod tham chiếu là đủ trong trường hợp selector match nhiều Pod

Giả sử backend có Pod ở `worker-a` và `worker-b`:

```text
backend-1 → worker-a
backend-2 → worker-b
```

Frontend với `required` theo hostname có thể được đặt cùng **một trong những domain của các Pod backend khớp**, nếu đáp ứng điều kiện còn lại. Nó không có yêu cầu bất khả thi kiểu “phải cùng node với tất cả backend” khi các backend nằm trên node khác nhau.

Nếu cần quan hệ tới một **member cụ thể**, phải thiết kế nhãn/selector định danh rõ ràng; không nhầm một selector rộng với một điểm đích cố định.

### 3.3. Hard affinity có thể tạo phụ thuộc khởi tạo

Nếu một Pod ứng dụng chỉ được chạy khi Pod cache đã tồn tại trên node phù hợp:

```text
Cache chưa có Pod → ứng dụng chờ schedule
Cache có Pod trên node A → ứng dụng có thể chạy trên node A
```

Đây là một **phụ thuộc scheduling**. Nó không bảo đảm cache đã `Ready`, nhận TCP hoặc phục vụ dữ liệu đúng. Nếu app cần cache thực sự khỏe, vẫn phải có cơ chế startup/retry, Service discovery, health probes và timeout.

### 3.4. Không lấy hard affinity thay cơ chế quản lý dữ liệu

Co-location không đồng nghĩa chia sẻ filesystem, session hoặc data durability. Hai Pod cùng node **không tự chia sẻ `emptyDir`**, vì `emptyDir` thuộc vòng đời từng Pod. Nếu cần chia sẻ dữ liệu, dùng network protocol hoặc volume phù hợp và kiểm soát consistency/permission.

---

## 4. Soft pod affinity: ưu tiên gần nhau nhưng cho phép linh hoạt

Nếu “gần backend” chỉ là tối ưu hiệu năng, không phải điều kiện để app chạy, sử dụng:

```yaml
affinity:
  podAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        podAffinityTerm:
          labelSelector:
            matchLabels:
              app: placement-backend
          topologyKey: topology.kubernetes.io/zone
```

Ở đây:

- `preferredDuringSchedulingIgnoredDuringExecution` là **ưu tiên**.
- `weight` là trọng số cho một preference, thường trong khoảng **1–100**.
- `podAffinityTerm` chứa `labelSelector` và `topologyKey`.
- Scheduler ưu tiên node ở zone chứa backend, nhưng có thể chọn node khác nếu tổng điểm và ràng buộc khác dẫn tới lựa chọn đó.

### 4.1. Vì sao `preferred` không phải bảo đảm?

Scheduler thường áp dụng hai ý tưởng:

1. **Lọc:** Node phải đạt các điều kiện bắt buộc như resource requests, taints/tolerations, node affinity hard và pod affinity/anti-affinity hard.
2. **Chấm điểm:** Các node còn lại được đánh giá bằng nhiều plugin/chính sách; preferences là một phần.

Trọng số 100 trong một term **không biến term thành hard constraint**. Một node không đúng preference vẫn có thể được chọn.

### 4.2. Khi nào ưu tiên tốt hơn bắt buộc?

| Tình huống | Hard affinity | Preferred affinity |
| --- | --- | --- |
| Chạy không được nếu thiếu một Pod điều phối tại cùng topology domain | Có thể hợp lý khi đã hiểu rủi ro | Có thể quá lỏng |
| Muốn giảm độ trễ nhưng vẫn chạy được từ node khác | Dễ tạo `Pending` không cần thiết | Thường phù hợp |
| Backend có thể bị scale về 0 | Có thể chặn startup frontend | Cho phép fallback |
| Chỉ có một node mà app cần HA nhiều replica | Hard không cải thiện HA | Cần kết hợp spread/anti-affinity tùy mục tiêu |
| Cluster nhỏ, capacity thường thay đổi | Dễ làm scheduler thiếu lựa chọn | Linh hoạt hơn |
| Mọi tương tác đã qua Service và có latency tốt | Cần chứng cứ trước khi buộc co-location | Có thể không cần affinity |

Lựa chọn constraint phải phản ánh **yêu cầu hệ thống thật**, không phải “càng hard càng an toàn”.

---

## 5. `podAntiAffinity`: muốn tránh một Pod hoặc nhóm Pod khác

Pod anti-affinity diễn đạt: “Pod mới không nên/không được nằm trong cùng topology domain với những Pod có label phù hợp”.

Một trường hợp rất phổ biến là **tách các replica của cùng ứng dụng ra các node khác nhau**:

```text
web-0 → worker-a
web-1 → worker-b
web-2 → worker-c
```

Với điều kiện cluster có ít nhất ba node đủ điều kiện.

### 5.1. Hard anti-affinity theo hostname

```yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: web
        topologyKey: kubernetes.io/hostname
```

Mỗi Pod `app=web` mới sẽ không được đặt trên node thuộc hostname domain đã có Pod phù hợp. Trong mô hình nhãn hostname phản ánh node riêng, thông thường có **tối đa một Pod `app=web` mỗi node** theo hard rule này.

Nếu Deployment yêu cầu ba Pod nhưng chỉ có hai node đủ điều kiện:

```text
worker-a → web-A
worker-b → web-B
Pod web-C → Pending
```

Không có “fallback chạy chung node” trong hard rule. Với availability, điều này là **đánh đổi**: giảm nguy cơ đặt hai replicas cùng một node nhưng có thể không đạt số replicas mong muốn khi capacity ít.

### 5.2. Soft anti-affinity theo hostname

```yaml
affinity:
  podAntiAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        podAffinityTerm:
          labelSelector:
            matchLabels:
              app: web
          topologyKey: kubernetes.io/hostname
```

Scheduler sẽ **cố** chọn node chưa có Pod `app=web`, nhưng nếu node khác không phù hợp hoặc scoring tổng thể ưu tiên lựa chọn khác, các Pod có thể được đặt cùng node.

**Preferred anti-affinity không bảo đảm hai replica ở hai node.** Muốn kiểm chứng, phải xem `NODE` của từng Pod sau khi scheduler hoàn thành.

### 5.3. Anti-affinity đối với workload khác

Không chỉ replica cùng app. Ví dụ muốn ứng dụng `api` tránh colocate với một workload xử lý dữ liệu nặng:

```yaml
affinity:
  podAntiAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 70
        podAffinityTerm:
          labelSelector:
            matchLabels:
              workload-class: high-cpu-batch
          topologyKey: kubernetes.io/hostname
```

Đây là ưu tiên dựa trên Pod labels. Nếu muốn một mức tài nguyên tách biệt chắc chắn hơn giữa workload classes, nên cân nhắc **node pools, taints/tolerations, node affinity, ResourceQuota và giới hạn tài nguyên**, thay vì dùng pod anti-affinity như lớp bảo đảm cách ly tuyệt đối.

### 5.4. Anti-affinity không phải một chính sách bảo mật

Ngay cả khi hai Pod không nằm cùng node, chúng vẫn có thể gọi nhau qua mạng, dùng chung namespace, storage backend hoặc quyền ServiceAccount nếu được cấp.

Dùng RBAC, NetworkPolicy, Pod Security, node isolation và chính sách bảo mật hạ tầng khi cần kiểm soát truy cập; affinity chỉ là một **ràng buộc placement**.

---

## 6. `required` và `preferred`: hiểu đúng logic kết hợp

### 6.1. Cấu trúc YAML khác nhau

Hard term được viết trực tiếp trong danh sách:

```yaml
requiredDuringSchedulingIgnoredDuringExecution:
  - labelSelector:
      matchLabels:
        app: cache
    topologyKey: kubernetes.io/hostname
```

Soft term được bọc bởi trọng số:

```yaml
preferredDuringSchedulingIgnoredDuringExecution:
  - weight: 75
    podAffinityTerm:
      labelSelector:
        matchLabels:
          app: cache
      topologyKey: kubernetes.io/hostname
```

Nếu dùng `weight` trong required term hoặc quên `podAffinityTerm` trong preferred term, YAML có thể không hợp schema.

### 6.2. Nhiều PodAffinityTerm trong danh sách

Với **`podAffinity.requiredDuringSchedulingIgnoredDuringExecution`**, nhiều terms là các lựa chọn **OR**: candidate node thỏa **ít nhất một term** thì đạt phần yêu cầu pod affinity. Ngược lại, với **`podAntiAffinity.requiredDuringSchedulingIgnoredDuringExecution`**, các yêu cầu tránh colocate phải được **thỏa đồng thời**: candidate node không được nằm trong topology domain có Pod khớp **bất kỳ** term cấm nào. Trong **một** `labelSelector.matchLabels`, mọi cặp nhãn được kết hợp theo AND.

Ví dụ:

```yaml
podAffinity:
  requiredDuringSchedulingIgnoredDuringExecution:
    - labelSelector:
        matchLabels:
          app: cache
      topologyKey: kubernetes.io/hostname
    - labelSelector:
        matchLabels:
          app: coordinator
      topologyKey: kubernetes.io/hostname
```

Bằng cách diễn giải các term, Pod mới có thể colocate với cache **hoặc** coordinator theo một domain phù hợp. **Không** dùng cấu trúc này nếu business yêu cầu đồng thời cả cache **và** coordinator trên cùng node; cần thiết kế ràng buộc với hiểu biết chính xác về cách kết hợp các điều kiện.

### 6.3. Hai loại hard constraint có thể xung đột

Ví dụ frontend có:

```text
Hard podAffinity:
  Cần cùng hostname với backend

Hard podAntiAffinity:
  Không được cùng hostname với frontend khác
```

Nếu backend chỉ có một Pod trên `worker-a`, **mọi** frontend đều bị giới hạn vào `worker-a`, nhưng hard anti-affinity chỉ cho một frontend cùng node. Với `replicas: 2`, một Pod có thể `Pending` mặc dù `worker-b` và `worker-c` còn CPU.

Đây không phải lỗi scheduler: cấu hình đã tạo **tập node hợp lệ rỗng** cho replica thứ hai.

### 6.4. Existing Pods cũng có thể mang hard anti-affinity

Khi đánh giá một Pod mới, scheduler còn phải xét ràng buộc anti-affinity hard của các Pod đã tồn tại để tránh đặt Pod mới làm vi phạm các quan hệ bắt buộc áp dụng tới nhóm Pod cũ.

Vì vậy, đôi khi Pod mới **không có** podAntiAffinity nhưng vẫn không đặt được trên một node đang có Pod khác với hard anti-affinity phù hợp. Khi phân tích placement cần nhìn **cả Pod mới lẫn các Pod đã tồn tại** trên những node liên quan.

---

## 7. Phạm vi namespace: một bẫy rất thường gặp

Mỗi Pod affinity term gồm `labelSelector` cùng phạm vi namespace. Nếu không chú ý, có thể tưởng scheduler đang tìm toàn cluster trong khi nó chỉ tìm Pod ở một namespace.

### 7.1. Mặc định là namespace của Pod đang được schedule

Ví dụ Pod frontend ở `shop`:

```yaml
podAffinity:
  requiredDuringSchedulingIgnoredDuringExecution:
    - labelSelector:
        matchLabels:
          app: cache
      topologyKey: kubernetes.io/hostname
```

Khi không chỉ định `namespaces` hoặc `namespaceSelector`, phạm vi thường là **namespace `shop`** của Pod frontend.

Nếu `app=cache` chỉ tồn tại ở namespace `shared-cache`, Pod frontend có thể `Pending` vì selector không tìm thấy cache trong phạm vi mặc định.

### 7.2. Chọn một hoặc nhiều namespace theo tên

Ví dụ:

```yaml
podAffinity:
  requiredDuringSchedulingIgnoredDuringExecution:
    - labelSelector:
        matchLabels:
          app: shared-cache
      namespaces:
        - platform-data
      topologyKey: topology.kubernetes.io/zone
```

Điều này tạo quan hệ với các Pod có nhãn `app=shared-cache` thuộc namespace `platform-data`, theo zone topology của node chứa chúng.

**Không cần Pod nằm cùng namespace để có cùng topology domain**, nếu scope của term đã mở rộng có chủ đích. Nhưng việc chọn placement **không tự cấp phép** network, Secret, Service discovery, RBAC hoặc volume cross-namespace.

### 7.3. `namespaceSelector` chọn namespace qua nhãn Namespace

Ví dụ:

```yaml
podAffinity:
  preferredDuringSchedulingIgnoredDuringExecution:
    - weight: 60
      podAffinityTerm:
        labelSelector:
          matchLabels:
            app: shared-cache
        namespaceSelector:
          matchLabels:
            placement.example.invalid/group: shared-services
        topologyKey: topology.kubernetes.io/zone
```

Quan hệ tìm:

1. Namespace có label `placement.example.invalid/group=shared-services`.
2. Pod `app=shared-cache` trong những namespace được chọn.
3. Zone/hostname domain của node chạy các Pod đó.

Nhãn trong `namespaceSelector` nằm trên **Namespace object**, không nằm trên Pod.

### 7.4. `namespaceSelector: {}` không có nghĩa “không namespace nào”

Trong Kubernetes LabelSelector, selector rỗng có thể **chọn tất cả** namespace khi được đặt ở trường namespaceSelector:

```yaml
namespaceSelector: {}
```

Hãy cân nhắc rất kỹ trước khi sử dụng với selector Pod phổ biến như `app: api`, nhất là ở cluster nhiều team. Một Pod không liên quan trong namespace khác có thể vô tình ảnh hưởng placement.

Khi cần ràng buộc chính xác, đặt `namespaces` rõ hoặc namespace labels có ownership và quy ước ổn định.

### 7.5. Nếu dùng cả `namespaces` và `namespaceSelector`

Kubernetes có quy tắc kết hợp các phạm vi được khai báo; đừng tự đoán đó là phép AND/OR giống `matchLabels`. Khi dùng cấu hình phức tạp, tra schema và kiểm tra trên đúng phiên bản cluster. Về thực hành, **ưu tiên một cơ chế chọn namespace đơn giản, tường minh** nếu đã đủ đáp ứng yêu cầu.

### 7.6. Scope rộng làm dependency ngầm

Một Pod có hard affinity phụ thuộc nhãn Pod ở namespace khác có thể `Pending` khi team kia scale workload về 0 hoặc đổi labels. Đây là coupling giữa các team mà manifest review/monitoring phải nhận diện.

Hãy ghi owner và hợp đồng labels; hạn chế hard cross-namespace placement nếu workload vẫn hoạt động bình thường qua Service và không có yêu cầu locality nghiêm ngặt.

---

## 8. Topology failure domain: node, zone và region

### 8.1. Tách node có lợi gì?

Ba Pod của một Deployment được đặt:

```text
api-0 → worker-a
api-1 → worker-b
api-2 → worker-c
```

Nếu **một node** lỗi và các node còn lại cùng dependencies khỏe, ít nhất các Pod ở node khác có cơ hội tiếp tục phục vụ.

Tuy nhiên, nếu `worker-a`, `worker-b`, `worker-c` cùng zone, một sự cố toàn zone vẫn có thể làm mất cả ba.

### 8.2. Tách zone có lợi gì?

Ví dụ hai availability zones:

```text
Zone A: worker-a, worker-b
Zone B: worker-c, worker-d
```

Hard podAntiAffinity theo `topology.kubernetes.io/zone` cho các Pod `app=api` sẽ yêu cầu mỗi Pod mới ở zone khác một Pod matching đã có, nếu các labels và điều kiện khác thỏa.

Với ba replicas nhưng chỉ có hai zones, replica thứ ba có thể **Pending** vì không còn zone thứ ba hợp lệ, dù có bốn node.

**Không đặt hard zone anti-affinity cho ba replicas trên cluster hai zone mà kỳ vọng cả ba sẽ chạy.**

### 8.3. Một topologyKey chỉ có ý nghĩa khi labels đúng

Nếu node không có `topology.kubernetes.io/zone` hoặc giá trị zone bị gắn sai, scheduler không có topology map đáng tin như người vận hành kỳ vọng.

Kiểm tra:

```bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get pods -A -o wide
```

Đừng chỉ quan sát `Ready` để suy ra node thuộc zone nào. Các label phản ánh hạ tầng cần được platform team quản lý đồng nhất.

### 8.4. Hard anti-affinity khác với “cân bằng tải giữa zone”

Hard anti-affinity có thể cấm colocate, nhưng nó không tự đảm bảo **tỉ lệ 50/50** hay mức skew cân bằng giữa các zone khi có nhiều Pod và policy hỗn hợp.

Nếu mục tiêu chính là **phân bố số lượng replica tương đối đều**, `topologySpreadConstraints` thường thể hiện ý định tốt hơn. Nếu mục tiêu là tránh từng Pod cụ thể có nhãn nào đó, podAntiAffinity là công cụ trực tiếp.

### 8.5. Ràng buộc chính sách đối với hard anti-affinity

Một số cluster bật admission plugin **`LimitPodHardAntiAffinityTopology`**, có thể hạn chế `topologyKey` của hard podAntiAffinity ở `kubernetes.io/hostname`. Nếu hard anti-affinity theo zone bị từ chối, đọc error admission và policy của cluster; **không tắt admission** chỉ để qua validation.

Soft anti-affinity hoặc topology spread constraints có thể là lựa chọn khác tùy yêu cầu và khả năng cluster.

---

## 9. Scheduling quan hệ Pod không thay thế các ràng buộc khác

Một Pod chỉ được schedule khi **tất cả ràng buộc hard cần thiết** có thể cùng thỏa.

### 9.1. Resource requests và node allocatable

Một Pod có hard affinity yêu cầu cùng node với backend, nhưng node backend chỉ còn 100m CPU allocatable chưa phân bổ; Pod frontend cần 500m.

Kết quả: Node backend là node đúng quan hệ, nhưng **không đủ requests**, frontend `Pending`.

```text
Hard affinity      → chỉ worker-a hợp lệ
Resource requests  → worker-a không đủ CPU
Giao của hai tập   → rỗng
```

Giảm requests sai thực tế chỉ để “qua scheduler” có thể chuyển lỗi `Pending` thành CPU contention/memory pressure. Cần capacity hoặc thay mô hình locality.

### 9.2. Taints và tolerations

Nếu backend chạy trên node tainted dành riêng cho data team, frontend không có toleration phù hợp, hard affinity **không tự cho phép** frontend vào node đó.

Ví dụ tình huống:

```text
Node A: taint dedicated=data:NoSchedule
Backend: có toleration dedicated=data
Frontend: không có toleration
Frontend hard affinity với Backend theo hostname
→ Frontend có thể Pending
```

Toleration cho phép scheduler **xem xét** node bị taint, không bảo đảm Pod sẽ được chọn node đó. Cần kết hợp ownership và node affinity chính sách nếu muốn dedicated placement.

### 9.3. Node affinity có thể xung đột với Pod affinity

Ví dụ frontend:

```text
nodeAffinity: chỉ node-pool=frontend
podAffinity: phải cùng node với app=backend
```

Nếu backend chỉ chạy ở node-pool=data, không node nào cùng lúc thuộc cả hai tập theo hostname. Không chỉnh selector ngẫu nhiên: cần quyết định thiết kế app có thật sự phải colocate hay không, hoặc thay node pool có chủ đích.

### 9.4. Volumes, zone và topology

PVC có PV ràng buộc zone hoặc node có thể khiến Pod phải chạy trên một tập node. Hard podAffinity/antiAffinity khác zone sẽ làm scheduling bất khả thi, dù requests còn dư.

Điều tra cùng lúc:

- Node labels và volume topology.
- `WaitForFirstConsumer`/PV binding nếu sử dụng.
- Pod Events `FailedScheduling`, `FailedMount`, `FailedAttachVolume`.
- PVC/PV access modes và CSI driver.

Không coi một Event `Insufficient cpu` là nguyên nhân duy nhất nếu scheduler báo nhiều lý do khác nhau.

### 9.5. Priority và preemption không bảo đảm giải quyết anti-affinity

Một Pod có PriorityClass cao có thể kích hoạt preemption trong những tình huống scheduler hỗ trợ. Nhưng preemption không tạo node/zone mới, không sửa sai labels và không biến một cấu hình topology bất khả thi thành khả thi.

Cẩn trọng với hard anti-affinity trên workloads critical: đưa replica thứ ba lên bằng cách đẩy một workload khác ra không tự đảm bảo SLO của toàn cluster.

---

## 10. Chuẩn bị lab: quan sát node trước, không chỉnh node chung

> Phần thực hành dùng namespace `pod-placement-lab` và ba Deployment minh họa. Không thay node labels/taints, không tạo LoadBalancer công khai và không dùng PVC. Thao tác chỉ nên thực hiện trên cluster học tập hoặc namespace có quyền rõ ràng. Quy trình cố tình minh họa Pod `Pending` với hard constraints trong một số cấu hình; đó là kết quả chẩn đoán, không phải lý do ép node.

### 10.1. Kiểm tra kubeconfig

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl version --client
```

Không suy ra một lệnh đúng namespace có thể bù cho context sai cluster. Nếu context hiện hành trỏ production, **không** chạy lab trên đó.

### 10.2. Kiểm tra quyền

```bash
kubectl auth can-i create namespaces
kubectl auth can-i create deployments.apps -n pod-placement-lab
kubectl auth can-i get pods -n pod-placement-lab
kubectl auth can-i get events -n pod-placement-lab
kubectl auth can-i list nodes
```

Một số môi trường không cấp quyền list nodes cho người học. Khi đó nhờ platform team cung cấp topology/capacity hoặc dùng một cluster cá nhân cho lab; không cố vượt RBAC.

### 10.3. Tạo namespace riêng

```bash
kubectl create namespace pod-placement-lab
kubectl get namespace pod-placement-lab
```

Nếu namespace đã tồn tại và không rõ ai đang dùng, **không ghi đè và không xóa**. Chọn namespace học tập khác được cấp quyền rồi thay tên nhất quán trong tất cả manifest/lệnh.

### 10.4. Xem node và topology

```bash
kubectl get nodes -o wide

kubectl get nodes \
  -L kubernetes.io/hostname,topology.kubernetes.io/zone

kubectl get nodes --show-labels
```

Xác nhận:

- Có ít nhất **một node** Ready và có thể schedule các Pod lab.
- Node có `kubernetes.io/hostname`, thường được Kubernetes cung cấp.
- Nếu dự định thử hard anti-affinity hai replicas: có **ít nhất hai node đủ điều kiện**, không chỉ hai node object.
- Đủ CPU/memory requests và quota cho các Pod rất nhỏ trong ví dụ.
- Image BusyBox được cluster cho phép; nếu image pull bị chặn, thay bằng image được tổ chức phê duyệt.

**Không phụ thuộc vào zone labels** để hoàn thành bài lab chính. Thực hành đầu tiên sử dụng hostname nên có thể chạy trên cả cluster một node.

---

## 11. Bài lab A: backend một Pod, frontend bắt buộc chạy cùng node

Mục tiêu:

```text
Backend 1 replica → được scheduler đặt trên một node bất kỳ phù hợp
Frontend 2 replicas → yêu cầu cùng hostname với Backend
```

Nếu cluster đủ capacity, cả hai frontend sẽ **cùng node với backend**. Một soft anti-affinity giữa các frontend sẽ được khai báo đồng thời để chứng minh **hard co-location thắng một preference không thể thực hiện**.

### 11.1. Manifest đầy đủ `pod-relations.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: placement-backend
  namespace: pod-placement-lab
  labels:
    app: placement-backend
    lab: pod-relations
spec:
  replicas: 1
  selector:
    matchLabels:
      app: placement-backend
      lab: pod-relations
  template:
    metadata:
      labels:
        app: placement-backend
        lab: pod-relations
        role: upstream
    spec:
      containers:
        - name: sleeper
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "backend pod=$HOSTNAME started"
              while true; do sleep 3600; done
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: placement-frontend
  namespace: pod-placement-lab
  labels:
    app: placement-frontend
    lab: pod-relations
spec:
  replicas: 2
  selector:
    matchLabels:
      app: placement-frontend
      lab: pod-relations
  template:
    metadata:
      labels:
        app: placement-frontend
        lab: pod-relations
        role: client
    spec:
      affinity:
        podAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: placement-backend
                  lab: pod-relations
              topologyKey: kubernetes.io/hostname
        podAntiAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 100
              podAffinityTerm:
                labelSelector:
                  matchLabels:
                    app: placement-frontend
                    lab: pod-relations
                topologyKey: kubernetes.io/hostname
      containers:
        - name: sleeper
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "frontend pod=$HOSTNAME started"
              while true; do sleep 3600; done
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

Tại sao dùng `lab: pod-relations` ngoài `app`?

- Giảm khả năng vô tình match Pod của bài khác trong cùng namespace.
- Giúp `kubectl -l lab=pod-relations` xem đúng tài nguyên.
- Selector của Deployment và Pod template khớp nhau.
- `podAffinity` và `podAntiAffinity` mô tả quan hệ theo hai label phù hợp, không dựa vào tên Pod sinh động.

### 11.2. Phân tích chính xác hai constraints

Hard PodAffinity của frontend:

```yaml
podAffinity:
  requiredDuringSchedulingIgnoredDuringExecution:
    - labelSelector:
        matchLabels:
          app: placement-backend
          lab: pod-relations
      topologyKey: kubernetes.io/hostname
```

Nghĩa là backend phải đã có Pod phù hợp trên hostname domain của node được chọn, trừ các tình huống đặc biệt liên quan inter-pod affinity; trong lab backend là một Pod độc lập được tạo trước hoặc cùng lúc.

Soft PodAntiAffinity của frontend:

```yaml
podAntiAffinity:
  preferredDuringSchedulingIgnoredDuringExecution:
    - weight: 100
      podAffinityTerm:
        labelSelector:
          matchLabels:
            app: placement-frontend
            lab: pod-relations
        topologyKey: kubernetes.io/hostname
```

Nghĩa là frontend **ưu tiên** node không có frontend khác. Nhưng tất cả frontend phải cùng node với **một backend duy nhất** theo hard term. Do đó soft preference không thể làm frontend thứ hai chuyển sang node khác không có backend.

### 11.3. Dry-run và apply

```bash
kubectl apply --dry-run=client -f pod-relations.yaml
kubectl apply --dry-run=server -f pod-relations.yaml
kubectl apply -f pod-relations.yaml
```

Server-side dry-run kiểm tra schema, RBAC, admission tương ứng khi khả dụng; nó **không thực sự chạy scheduler** nên không chứng minh topology/capacity có thể đáp ứng.

Chờ backend:

```bash
kubectl -n pod-placement-lab rollout status \
  deployment/placement-backend --timeout=180s
```

Chờ frontend:

```bash
kubectl -n pod-placement-lab rollout status \
  deployment/placement-frontend --timeout=180s
```

Nếu frontend timeout, trước hết xem Pod Events và node resources. Cluster một node **vẫn có thể** chạy cả ba Pod trong lab này, vì anti-affinity chỉ là preferred; không yêu cầu hai node.

### 11.4. Kiểm chứng node placement

```bash
kubectl -n pod-placement-lab get deployments

kubectl -n pod-placement-lab get pods \
  -l lab=pod-relations -o wide

kubectl -n pod-placement-lab get pods \
  -l lab=pod-relations \
  -o custom-columns='NAME:.metadata.name,APP:.metadata.labels.app,NODE:.spec.nodeName,PHASE:.status.phase'
```

Đầu ra minh họa:

```text
NAME                              APP                  NODE       PHASE
placement-backend-abc123-x01      placement-backend    worker-a   Running
placement-frontend-def456-y01     placement-frontend   worker-a   Running
placement-frontend-def456-y02     placement-frontend   worker-a   Running
```

Tên hash/suffix và node chỉ là ví dụ, không phải tên cố định. **Cả ba Pod cùng node là đúng kỳ vọng** khi backend chỉ có một replica và frontend dùng hard affinity theo hostname.

### 11.5. Kiểm tra nhãn và affinity của Pod mới

```bash
kubectl -n pod-placement-lab get pods \
  -l lab=pod-relations --show-labels

kubectl -n pod-placement-lab get deployment placement-frontend \
  -o yaml

kubectl -n pod-placement-lab describe deployment placement-frontend
```

Nếu cluster có webhook tự thêm sidecar hoặc scheduler khác, Pod live có thể có các field bổ sung; kiểm tra object thực tế sau admission, không chỉ file trên đĩa.

### 11.6. Từ kết quả rút ra điều gì?

**Chứng minh được:**

- Scheduler đã đặt frontend trên node thỏa hard podAffinity.
- Preferred anti-affinity không được bảo đảm nếu xung đột với một hard constraint.
- Labels/hostname topology quyết định quan hệ, không phải tên Deployment hoặc Pod IP.

**Chưa chứng minh được:**

- Frontend thực sự gọi backend thành công qua network.
- Cùng node mang lại latency tốt hơn.
- Các replicas chịu được node failure; thực tế cả hai frontend cùng node nên chịu rủi ro chung.
- Hard affinity tự di chuyển frontend khi backend bị xóa hoặc được tạo lại trên node khác.

Đây là lab **scheduling**, không phải bài load balancing/Service.

---

## 12. Bài lab B: hard anti-affinity cho hai replicas

Lab thứ hai minh họa yêu cầu **tách các replicas của cùng workload ra hai node**.

> Chỉ chạy phần này nếu bạn đã xác nhận cluster lab có ít nhất **hai node schedulable** phù hợp và đủ capacity. Nếu chỉ có một node, Pod thứ hai `Pending` là kết quả **dự đoán trước**; có thể đọc để học nhưng không nên ép cluster hay chỉnh labels trên node dùng chung.

### 12.1. Manifest `hard-spread.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: placement-spread-hard
  namespace: pod-placement-lab
  labels:
    app: placement-spread-hard
    lab: pod-relations
spec:
  replicas: 2
  selector:
    matchLabels:
      app: placement-spread-hard
      lab: pod-relations
  template:
    metadata:
      labels:
        app: placement-spread-hard
        lab: pod-relations
    spec:
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: placement-spread-hard
                  lab: pod-relations
              topologyKey: kubernetes.io/hostname
      containers:
        - name: sleeper
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "spread-hard pod=$HOSTNAME started"
              while true; do sleep 3600; done
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

Rule này chỉ match Pod `app=placement-spread-hard` trong namespace của Pod mới (mặc định). Nó **không** cấm các Pod `placement-backend` hoặc `placement-frontend` cùng node.

### 12.2. Triển khai và quan sát

```bash
kubectl apply --dry-run=server -f hard-spread.yaml
kubectl apply -f hard-spread.yaml

kubectl -n pod-placement-lab get deployment placement-spread-hard
kubectl -n pod-placement-lab get pods \
  -l app=placement-spread-hard -o wide
```

Đợi khi cluster có thể đáp ứng:

```bash
kubectl -n pod-placement-lab rollout status \
  deployment/placement-spread-hard --timeout=180s
```

Khi hai node đủ điều kiện, mong đợi:

```text
placement-spread-hard-<hash>-a   worker-a
placement-spread-hard-<hash>-b   worker-b
```

Nếu cả hai Pods đang chạy trên cùng node, **không vội tuyên bố rule sai**: kiểm tra Pod spec thật, nhãn `kubernetes.io/hostname`, scope selector, admission, thời điểm Pod được schedule và việc Pod có còn giữ rule hard không. Trong lab thuần mới tạo với rule hard đúng, chúng thường được phân ra hai hostname domains khác nhau.

### 12.3. Nếu cluster chỉ một node thì sao?

Một Pod có thể chạy trước, Pod thứ hai thường `Pending`:

```bash
kubectl -n pod-placement-lab get pods \
  -l app=placement-spread-hard -o wide

kubectl -n pod-placement-lab describe pod TEN_POD_PENDING

kubectl -n pod-placement-lab get events \
  --sort-by=.lastTimestamp
```

Trong Events có thể thấy thông tin rằng Pod không thỏa pod anti-affinity, song thông báo chính xác phụ thuộc phiên bản và scheduler plugin.

**Đừng bỏ hard anti-affinity chỉ để làm `READY 2/2`** nếu failure-domain isolation thực sự là yêu cầu. Hãy cân nhắc thêm node, điều chỉnh số replicas hoặc thiết kế lại độ sẵn sàng.

### 12.4. So sánh với preferred anti-affinity

Nếu chuyển:

```yaml
requiredDuringSchedulingIgnoredDuringExecution:
  - labelSelector:
      matchLabels:
        app: placement-spread-hard
        lab: pod-relations
    topologyKey: kubernetes.io/hostname
```

thành:

```yaml
preferredDuringSchedulingIgnoredDuringExecution:
  - weight: 100
    podAffinityTerm:
      labelSelector:
        matchLabels:
          app: placement-spread-hard
          lab: pod-relations
      topologyKey: kubernetes.io/hostname
```

Deployment có thể cho cả hai Pod chạy trên một node khi không có node khác phù hợp. **Đây là thay đổi thiết kế availability**, không chỉ thay lỗi cú pháp. Khi làm thật, cần review bằng PR và chạy lại kết quả scheduling/availability.

---

## 13. Một bài toán bất khả thi: buộc vừa cùng backend vừa tách mọi frontend

Giả sử:

```text
Backend:
  backend-0 → worker-a

Frontend:
  replicas=2
  hard podAffinity với backend-0 theo hostname
  hard podAntiAffinity với frontend khác theo hostname
```

Điều kiện:

- Frontend phải nằm trên `worker-a` vì backend chỉ ở đó.
- Hai frontend không được cùng `worker-a`.
- Node khác không có backend nên vi phạm podAffinity.

Kết quả mong đợi:

```text
frontend-0 → worker-a
frontend-1 → Pending
```

**Không thêm điều kiện cứng mà không kiểm tra tính khả thi của giao các điều kiện.**

### 13.1. Sơ đồ miền hợp lệ

```mermaid
flowchart LR
    ALL["Nodes: A, B, C"] --> AFF["Hard affinity với backend: chỉ A"]
    AFF --> ANTI["Hard anti-affinity với frontend-0 trên A"]
    ANTI --> EMPTY["Tập candidate rỗng → frontend-1 Pending"]
    FIX["Giải pháp"] --> X["Tăng backend replicas phân bố nhiều node"]
    FIX --> Y["Đổi anti-affinity thành preferred"]
    FIX --> Z["Đổi hard affinity thành preferred nếu locality chỉ tối ưu"]
```

Một điểm tinh tế: tăng backend từ một lên hai Pod **không đủ nếu cả hai backend vẫn cùng node**. Muốn mở thêm candidate domain, cần kiểm soát cách backend phân bố hoặc dùng quy tắc cấu trúc khác.

### 13.2. Cách khắc phục dựa trên yêu cầu

| Mục tiêu thật | Thiết kế có thể phù hợp |
| --- | --- |
| Frontend chỉ **ưu tiên** gần backend | Preferred podAffinity + anti-affinity tùy mức |
| Frontend **bắt buộc** cùng node với backend, chấp nhận nhiều frontend/node | Hard podAffinity, soft anti-affinity |
| Frontend **bắt buộc** tách node, backend có thể trên nhiều node | Phân bố backend + hard podAffinity/antiAffinity có kiểm thử |
| Muốn cân đều replicas, không phụ thuộc backend Pod | Topology spread constraints |
| Cần cô lập app theo lớp tài nguyên | Dedicated node pool, taints/tolerations, node affinity |
| Cần tránh mất cả hệ thống khi một zone lỗi | Multi-zone capacity + topology constraints + ứng dụng chịu lỗi |

Đừng ưu tiên tăng độ cứng YAML hơn tính sẵn sàng thực tế. Một dịch vụ `2/2 Ready` cùng node có thể kém chịu lỗi, nhưng một dịch vụ `1/2 Ready` vì hard anti-affinity cũng có thể kém năng lực phục vụ. Cần quyết định theo SLO và failure model.

---

## 14. Rolling update, `maxSurge` và anti-affinity

Anti-affinity liên quan trực tiếp tới việc cập nhật Deployment.

### 14.1. Tình huống hard anti-affinity khiến rollout khó tiến triển

Một Deployment có:

```text
replicas: 3
hard podAntiAffinity: mỗi hostname tối đa một Pod cùng app
```

Cluster có đúng ba node đủ điều kiện và mỗi node đã chạy một Pod cũ. Khi thay Pod template, Deployment rolling update có thể cố **tạo Pod mới trước** khi giảm Pod cũ do `maxSurge`/`maxUnavailable`.

Pod mới mang cùng label `app` như Pod cũ, nên trên cả ba nodes đều có Pod khớp hard anti-affinity:

```text
Node A: app-v1
Node B: app-v1
Node C: app-v1

app-v2 Pod mới → không node nào còn domain hợp lệ
```

Không có vấn đề CPU nếu nodes còn tài nguyên: **vấn đề là hard anti-affinity**.

### 14.2. Thay đổi rollout strategy cần đánh đổi

Giả sử:

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
```

Controller muốn giữ đủ ba replica available trong khi tạo thêm Pod mới. Nhưng hard anti-affinity chỉ cho tối đa ba Pod trên ba node; nếu không có node thứ tư, Pod mới có thể Pending và rollout không tiến triển.

Các hướng xử lý:

1. **Bổ sung node/domain** trong giai đoạn rollout.
2. Chấp nhận `maxUnavailable` phù hợp để Pod cũ rời node trước khi Pod mới schedule, sau khi đánh giá SLO.
3. Dùng soft anti-affinity hoặc topology spread tùy độ cứng thực tế.
4. Dùng chiến lược blue/green/canary có capacity và labels/revision scope rõ ràng.
5. Kiểm tra `maxSurge`/`maxUnavailable`, `terminationGracePeriodSeconds` và Pod termination trước khi kết luận scheduler lỗi.

Không tự đổi `maxUnavailable: 0` thành 1 trên production nếu ứng dụng không chịu được giảm capacity tạm thời.

### 14.3. Label revision và anti-affinity

Khi Pod cũ và mới cùng có `app=web`, một anti-affinity selector quá rộng chọn **cả hai revision**, dễ ngăn Pod mới co-locate với Pod cũ trong rollout.

Một số phiên bản Kubernetes hỗ trợ các trường như `matchLabelKeys`/`mismatchLabelKeys` để dùng nhãn của Pod được schedule khi xây quan hệ chọn Pod theo revision/tenant. Tính năng và semantics cần xác nhận với **API/version và feature gates của cluster**; đừng sao chép cấu hình nâng cao vào manifest production nếu chưa hiểu lifecycle của labels.

Giải pháp đơn giản hơn có thể là quy trình rollout/capacity riêng, hoặc quyết định rõ có cho phép hai revision cùng node hay không.

### 14.4. `IgnoredDuringExecution` trong rolling update

Sau khi Pod mới được đặt, những Pod cũ bị thay/xóa không làm scheduler tự tái bố trí Pod mới chỉ để tối ưu lại affinity. Controller workload có thể thay Pod khi rollout, còn scheduler chỉ đặt **Pod mới cần scheduling**.

Không có cơ chế “tự re-balance liên tục” chỉ vì bật preferred podAntiAffinity.

---

## 15. `topologySpreadConstraints`: khi mục tiêu là phân bố tương đối đều

PodAntiAffinity phù hợp diễn đạt **tránh Pod có nhãn nhất định**. Khi mục tiêu là phân bố replicas tương đối đều giữa các miền, `topologySpreadConstraints` thường là công cụ chính xác hơn.

### 15.1. Ví dụ spread theo zone

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: web
```

Đây là **mảnh Pod spec**, cần đặt trong `spec.template.spec` của Deployment. Các trường:

- `maxSkew: 1`: ngưỡng chênh lệch cho phép theo quy tắc tính skew.
- `topologyKey`: miền phân bố, ở đây là zone.
- `whenUnsatisfiable: DoNotSchedule`: scheduler không đặt Pod nếu việc đặt làm vi phạm ràng buộc.
- `labelSelector`: tập Pod dùng để đếm khi phân bố.

Không tự tin rằng manifest sẽ hoạt động nếu node thiếu zone labels hoặc không đủ eligible domains. Cần xem `minDomains`/node inclusion policy tùy yêu cầu và khả năng version khi topology phức tạp.

### 15.2. Soft spread

Có thể đặt:

```yaml
whenUnsatisfiable: ScheduleAnyway
```

Khi đó scheduler có thể ưu tiên các lựa chọn giảm skew nhưng vẫn cho phép placement khi không thể giữ phân bố. Tương tự soft anti-affinity, đây không phải bảo đảm phân bố.

### 15.3. So sánh nhanh

| Yêu cầu | PodAntiAffinity | Topology spread |
| --- | --- | --- |
| Tránh Pod `app=database` cùng node | Diễn đạt trực tiếp bằng selector | Không phải use case chính |
| Mỗi replica web ở node khác nếu đủ node | Hard anti-affinity có thể đáp ứng | Có thể dùng constraint skew/eligible domains phù hợp |
| Cân bằng 10 Pods giữa 3 zones | Hard anti-affinity theo zone quá cứng | Thường phù hợp hơn |
| Prefer không cùng node nhưng vẫn phục vụ khi cluster nhỏ | Preferred anti-affinity | `ScheduleAnyway` spread |
| Chọn quan hệ với workload *khác* | Pod affinity/anti-affinity | Cơ chế spread chủ yếu đếm group Pod của selector |
| Điều tiết mức chênh lệch domain | Không có `maxSkew` | Có `maxSkew` |

Các cơ chế có thể kết hợp, nhưng càng nhiều hard constraints càng dễ tạo Pending hoặc khó rollout. **Thử tính khả thi trước khi triển khai**.

---

## 16. Dùng affinity cho StatefulSet, Job và workload khác

### 16.1. StatefulSet và các thành viên có identity riêng

StatefulSet có các Pod `db-0`, `db-1`, `db-2`, mỗi Pod có PVC riêng và có thể thực hiện replication/quorum.

Có thể dùng podAntiAffinity theo hostname để giảm xác suất nhiều replica nằm chung một node. Tuy nhiên:

- Ordinal ổn định không làm chúng luôn nằm node cố định.
- PVC/PV topology có thể khiến một thành viên không thể schedule tới node/zone khác.
- Quorum và leader không được Kubernetes suy ra từ labels.
- Hard anti-affinity trên cluster ít node có thể khiến StatefulSet không đạt đủ replicas.
- Khi Pod được thay, storage attach/detach và replication có thể làm startup lâu.

**Anti-affinity giúp hạn chế tương quan lỗi hạ tầng; không thay thế thiết kế sao chép dữ liệu và failover của database.**

### 16.2. Job/CronJob và workers

Với một Job có `parallelism: 10`, người vận hành có thể muốn nhiều Pods trên nhiều nodes để tránh contention. Soft anti-affinity trên label của Job hoặc topology spread có thể hữu ích.

Nhưng:

- Lượng node thực tế phải đủ.
- Hard one-pod-per-node có thể khiến Job không đạt mức song song mong muốn.
- Job không có đủ slots vẫn có thể hoàn thành theo thời gian nếu mức parallelism thấp hơn, tùy workload.
- Không nhầm `parallelism` với số nodes.
- Nếu task cần local data hoặc GPU, node affinity và volume topology có thể chi phối mạnh hơn.

### 16.3. DaemonSet khác mục tiêu anti-affinity

DaemonSet có controller riêng để chạy Pod trên các node phù hợp theo chính sách. Đừng tạo Deployment với hard anti-affinity rồi kỳ vọng nó trở thành DaemonSet hoặc tự có một Pod trên **mọi** node.

Nếu cần một node agent chạy trên từng node, sử dụng **DaemonSet** và ràng buộc node/tolerations thích hợp.

### 16.4. CNI/Service không tự thực thi placement

NetworkPolicy và Service giải quyết giao tiếp, không phải các quy tắc đặt Pod cùng node/zone. Một Service có Endpoints từ nhiều zones không chứng minh pods đã được spread đúng; cần xem `NODE` và node labels.

Nếu mục tiêu giảm chi phí cross-zone traffic, phải đo **traffic path, Service routing policy, actual latency, locality settings** và tình trạng backend; podAffinity chỉ là một phần.

---

## 17. Những góc cạnh trong scheduling cần biết

### 17.1. Pod tham chiếu bị xóa sau khi Pod mới đã schedule

Nếu frontend có `required` affinity với backend trên Node A, rồi backend bị xóa hoặc được tạo lại trên Node B:

- Frontend đang chạy trên Node A **không tự bị di chuyển/evict** bởi `IgnoredDuringExecution`.
- Backend mới có thể trên Node B.
- Quan hệ “cùng node” lúc đó không còn đúng.
- Scheduler sẽ áp dụng rule đối với **Pod frontend mới được tạo**, không tự tái phân phối frontend cũ.

Nếu business luôn cần co-location, cần một controller/operational workflow có thể tái tạo Pods hoặc đưa ra cơ chế khác; affinity đơn thuần không duy trì bất biến sau mọi thay đổi.

### 17.2. Pod labels thay đổi khi đang chạy

Nếu Pod backend mất label `app=placement-backend`, những frontend cũ vẫn có thể tiếp tục chạy. Frontend mới có thể không tìm thấy backend phù hợp và `Pending`.

Vì vậy, Pod labels dùng cho scheduling là **hợp đồng cấu hình**. Không thay nhãn của running Pod tùy tiện bằng lệnh thủ công khi nhiều workload phụ thuộc vào selector đó.

### 17.3. Self-affinity và tình huống “Pod đầu tiên”

Một nhóm Pod có **hard pod affinity với chính nhóm của mình** có vẻ tạo vòng phụ thuộc: Pod đầu tiên chưa có Pod cùng nhóm để match. Kubernetes scheduler có cơ chế xử lý đặc biệt đối với **self-affinity của Pod đầu tiên** trong điều kiện phù hợp, giúp tránh deadlock tự nhiên của nhóm tự-affine.

Tuy nhiên, không được suy ra mọi vòng phụ thuộc đều tự được giải quyết. Ví dụ workload A hard-affine tới B và B hard-affine tới A, nhưng cả hai chỉ tìm một workload **khác** chưa tồn tại, vẫn có thể không có Pod nào được schedule. Cần thiết kế seed/bootstrap hoặc chuyển một điều kiện thành preferred.

### 17.4. Pod `Pending` không nhất thiết vì affinity

Một Pod ở trạng thái Pending có thể do:

- Scheduler chưa tìm được node theo CPU/memory requests.
- Node affinity/nodeSelector không khớp.
- Taint `NoSchedule` không được toleration.
- Pod affinity/anti-affinity không thỏa.
- PVC/PV topology không phù hợp.
- Scheduler chưa kịp xử lý hoặc Pod chưa được bind.
- Admission/Quota chặn controller tạo Pod mới (khi đó Pod có thể **không tồn tại**).

Đọc Events và `PodScheduled` condition để xác định tầng lỗi, không chỉ dựa vào tên bài học.

---

## 18. Performance, quy mô lớn và chính sách labels

### 18.1. Inter-pod affinity có chi phí tính toán

Khác với kiểm tra một node label đơn giản, inter-pod affinity có thể cần quan sát nhiều Pod và topology domains để tính quan hệ.

Ở cluster rất lớn hoặc nhiều rule phức tạp:

- Nhiều PodSelectors và namespaces rộng có thể khiến scheduling tốn công hơn.
- Hard anti-affinity giữa nhiều group có thể giảm mạnh tập node hợp lệ.
- Cross-namespace selectors tạo coupling khó debug.
- Rule không còn phù hợp workload có thể tiếp tục làm tăng scheduling latency.

Tài liệu Kubernetes khuyến nghị cân nhắc hiệu năng của inter-pod affinity/anti-affinity ở cluster có quy mô hàng trăm node trở lên. Không mặc định mọi rule nhỏ đều gây vấn đề, nhưng cần đo scheduling latency và thảo luận với platform team.

### 18.2. Thiết kế labels dành cho placement

Nên chọn nhãn:

```yaml
metadata:
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/component: api
    app.kubernetes.io/instance: checkout-prod
    placement.example.invalid/group: checkout-api
```

Tùy hệ thống, nhóm có thể chọn key khác. Quan trọng là:

- Có ownership và quy tắc thay đổi.
- Không dùng selector quá rộng `app=web` nếu nhiều team chia sẻ namespace.
- Không gắn vào Pod các nhãn mang ý nghĩa topology không thực tế.
- Phân biệt labels dùng cho Service selector, controller selector và scheduling.
- Kiểm tra thay đổi release/version có làm selector tìm nhầm/mất Pod không.

### 18.3. Label mutation và security

Quyền sửa Pod/Namespace labels có thể làm thay đổi kết quả placement của workload khác. Nhãn do người dùng kiểm soát **không phù hợp làm ranh giới bảo mật** nếu một workload có thể tự thêm nhãn để được chọn hoặc kéo workload khác đến gần.

Ở cluster multi-tenant, cần RBAC, admission policy, namespace ownership và label validation. Nếu cần isolation mạnh, triển khai node pools/chính sách phần cứng/namespace và network rules phù hợp.

### 18.4. Scheduler profile và provider differences

Các plugin scoring/filtering, custom scheduler profiles, admission controls và policy cluster có thể ảnh hưởng chính xác node nào được chọn, đặc biệt với **preferred** affinity.

Không khẳng định “weight 100 chắc chắn thắng một ưu tiên khác” khi chưa biết scheduler profile. Để giải thích kết quả:

1. Xác minh đúng Pod spec live.
2. Xác minh node labels và constraints.
3. Xem Pod Events và schedulerName.
4. So với behavior controller/cluster policy thực tế.
5. Sử dụng test lab trên topology tương đương production trước khi rollout.

---

## 19. Troubleshooting: đọc nguyên nhân thay vì đoán

### 19.1. Bộ lệnh điều tra chuẩn

```bash
# Chọn đúng cluster và namespace
kubectl config current-context

# Xem Pod và nơi chúng đã được bind
kubectl -n pod-placement-lab get pods -o wide
kubectl -n pod-placement-lab get deployments

# Xem Pod cụ thể
kubectl -n pod-placement-lab describe pod TEN_POD
kubectl -n pod-placement-lab get pod TEN_POD -o yaml

# Xem node topology
kubectl get nodes \
  -L kubernetes.io/hostname,topology.kubernetes.io/zone

# Xem events trong namespace lab
kubectl -n pod-placement-lab get events \
  --sort-by=.lastTimestamp
```

Thay `TEN_POD` bằng tên thật, đặc biệt khi một Deployment tạo Pod tên có hash/suffix. Không dựa vào tên giả từ ví dụ minh họa.

### 19.2. Các trường Pod cần đọc

```yaml
spec:
  schedulerName: default-scheduler
  nodeName: worker-a
  affinity:
    podAffinity: ...
    podAntiAffinity: ...
status:
  conditions:
    - type: PodScheduled
      status: "True"
```

Đây là **trích đoạn minh họa**, không phải manifest độc lập. Khi Pod chưa schedule, `.spec.nodeName` có thể rỗng và `PodScheduled` có thể False cùng reason/message phù hợp.

Đọc:

- `spec.affinity`: Rule thực tế sau admission.
- `metadata.labels`: Nhãn của chính Pod.
- `spec.nodeName`: Node đã được bind, nếu có.
- `status.conditions`: Điều kiện scheduling.
- Events: Thông báo scheduler cho từng lần thử.
- Node labels/taints và allocated resource requests.
- Pods khác đã được đặt trên các node liên quan.

### 19.3. Bảng triệu chứng → hướng điều tra

| Dấu hiệu | Khả năng đáng kiểm tra | Công cụ/gợi ý |
| --- | --- | --- |
| Frontend hard-affinity Pending | Backend Pod chưa schedule hoặc selector không khớp | `get pods --show-labels`, `describe frontend` |
| Backend có nhưng frontend vẫn Pending | Backend ở namespace khác, selector scope sai | `namespaces`, `namespaceSelector`, Pod labels |
| Có node đủ CPU nhưng không đặt được | Hard affinity chọn node khác | So topology của backend và candidate nodes |
| Preferred affinity không được thỏa | Scheduler còn xét scoring khác | `get pod -o yaml`, node constraints; đây có thể là expected |
| Hai frontend cùng node dù preferred anti-affinity | Preferred không bắt buộc hoặc bị hard co-location lấn át | So hard affinity và node placement |
| Hard anti-affinity chỉ có 1/2 Ready | Một node hợp lệ hoặc thiếu capacity | Đếm eligible hostnames và Events |
| Ba replicas trên hai zones, anti-affinity hard theo zone | Không đủ zone domains | Zone labels, đổi chiến lược/scale |
| Rollout Pod v2 Pending dù Pod v1 đủ Ready | `maxSurge` + hard anti-affinity/không đủ domain | `describe deployment`, RS và Pod Events |
| Pod cũ vẫn chạy sau backend đổi node | `IgnoredDuringExecution` | Xem NODE hiện tại của cả hai workload |
| Match sang workload team khác | Selector quá rộng hoặc namespace scope mở | Labels, `namespaceSelector` |
| Rule bị API từ chối | Sai YAML schema hoặc admission topology restriction | `apply --dry-run=server`, error message |
| Pod Pending vì taint | Node có taint không được toleration | `describe node`, Pod tolerations |
| Pod Pending do PV/CSI | Volume topology hoặc node affinity PV | Pod Events, PVC/PV |
| HPA tăng replicas nhưng replicas mới Pending | Hard anti-affinity không đủ domains | Node count, HPA desired, PodScheduled |
| Node labels bị thay, Pod không di chuyển | Scheduler chỉ xét rule lúc đặt Pod | `IgnoredDuringExecution` |
| Pod thiếu `kubernetes.io/hostname` trên node | Node topology label thiếu/không đúng | `kubectl get nodes -L ...` |
| Một Pod có hard anti-affinity chặn Pod khác | Existing Pod anti-affinity rules | Xem affinity của cả hai nhóm Pod |
| `kubectl get pods` không thấy Pod được yêu cầu | Controller tạo Pod thất bại vì quota/admission | `describe deployment/replicaset`, Events |

### 19.4. Một quy trình chẩn đoán tuần tự

```mermaid
flowchart TD
    A["Pod Pending?"] --> B{"Pod object đã tồn tại?"}
    B -->|Không| C["Controller Events / admission / ResourceQuota"]
    B -->|Có| D{"PodScheduled condition?"}
    D -->|True| E["Xem image, CNI, volume, kubelet và startup"]
    D -->|False| F["Đọc FailedScheduling reason"]
    F --> G{"Affinity/anti-affinity?"}
    G -->|Có| H["Kiểm Pod labels, namespace scope, topologyKey và nodes"]
    G -->|Không| I["Requests, node affinity, taints, PV, priority"]
    H --> J["Tính giao tập nodes thỏa mọi hard constraints"]
    J --> K{"Có eligible node?"}
    K -->|Không| L["Sửa thiết kế/capacity có review"]
    K -->|Có| M["Kiểm capacity, scheduler profile và trạng thái đồng bộ"]
```

### 19.5. Đừng chỉ chạy `kubectl describe deployment`

Deployment status cho biết desired/ready replicas, nhưng chi tiết **vì sao một Pod không được schedule** thường nằm ở Pod Events và scheduler messages. Cần xem ReplicaSet và Pod cụ thể:

```bash
kubectl -n pod-placement-lab describe deployment placement-frontend
kubectl -n pod-placement-lab get replicaset
kubectl -n pod-placement-lab describe pod TEN_POD_PENDING
```

Nếu admission không tạo Pod, ReplicaSet Events có thể hữu ích hơn Pod Events vì **Pod chưa tồn tại**.

### 19.6. Dùng snapshot Pod placement khi so sánh

Khi kiểm tra sự kiện scale/rollout:

```bash
kubectl -n pod-placement-lab get pods \
  -l lab=pod-relations -o wide

kubectl get nodes \
  -L kubernetes.io/hostname,topology.kubernetes.io/zone
```

Lưu lại thời điểm và Pod UID/name nếu cần điều tra sâu. Pod được thay có thể có cùng app label nhưng UID và NODE khác; không suy diễn từ một snapshot tại thời điểm t1 rằng lịch sử placement t0 giống hệt.

---

## 20. Thiết kế vận hành: áp dụng constraint nào cho workload nào?

### 20.1. Trước khi thêm affinity, xác định failure model

Những câu hỏi nên trả lời:

1. Điều gì là failure domain thật: container, Pod, node, rack hay zone?
2. Ứng dụng có tối thiểu bao nhiêu replicas để chịu sự cố của một domain?
3. Cluster hiện có bao nhiêu **eligible** domains, chưa tính các node thiếu CPU/PVC/topology?
4. Pod có đòi colocate vì **chức năng bắt buộc** hay chỉ tối ưu latency?
5. Có nguồn dữ liệu/leader/quorum khiến việc tách zone vẫn không đủ HA?
6. Khi giảm node capacity, ưu tiên **đủ Pod chạy** hay **giữ phân bố nghiêm ngặt**?
7. Rolling update có đủ surge capacity theo hard anti-affinity?
8. Các workloads và Pod labels có được thay đổi bởi controller/operator khác?
9. Có kiểm thử outage node/zone và capacity thật không?
10. Ai sở hữu rule và chịu trách nhiệm khi nó làm Pod Pending?

Không nên thêm `required` chỉ vì YAML có vẻ đúng tinh thần “best practice”. Hard constraint có tác động khả dụng và vận hành dài hạn.

### 20.2. Bảng lựa chọn

| Mục tiêu | Gợi ý ban đầu | Bằng chứng cần có |
| --- | --- | --- |
| API replicas ưu tiên tách node nhưng phải chạy trên cluster nhỏ | Preferred podAntiAffinity theo hostname | Test khi cluster chỉ có một node |
| Mỗi replica bắt buộc trên node khác để giảm correlated failure | Hard podAntiAffinity theo hostname | Đủ eligible nodes cả lúc rollout |
| Phân bố nhiều replicas tương đối đều giữa zones | Topology spread constraints | Skew, eligible zones, SLO |
| Worker phải cùng node với Pod upstream thật sự | Hard podAffinity theo hostname | Upstream placement ổn định, đủ capacity |
| Worker thích gần cache nhưng vẫn chạy từ nơi khác | Preferred podAffinity | Latency measurement |
| Muốn Pod chỉ trên SSD/GPU node | Node affinity/selector và resource request | Node labels, device plugin, allocatable |
| Muốn tách workload teams vì bảo mật | Dedicated nodes, taints/RBAC/network policy | Threat model và policy enforcement |
| Có PVC zonal | Storage topology/volume-aware scheduling | PV/PVC, CSI constraints |
| Một node agent trên mọi node | DaemonSet | Agent health, node eligibility |

### 20.3. Review manifest trước production

- `labelSelector` có chọn đúng nhóm Pod không, có vô tình match workload khác?
- Namespace scope có đúng không?
- `topologyKey` node label có tồn tại trên toàn bộ candidate nodes?
- `required` thực sự bắt buộc về chức năng hay chỉ đang tối ưu?
- `preferred.weight` có được hiểu là điểm ưu tiên thay vì hard guarantee?
- Requests, taints, node affinity và PVC topology có tạo giao rỗng?
- Có đủ node/zone cho max replicas, HPA peak và rolling update?
- Pod labels có được ổn định giữa các revision?
- App có xử lý cross-node/cross-zone networking và reconnect?
- Có cảnh báo Pending/FailedScheduling và kiểm tra rollout?
- Có phương án rollback constraint nếu gây mất capacity không?
- Có người phụ trách policy và runbook xử lý outage?

### 20.4. Kiểm chứng sau rollout

Đừng chỉ nhìn `kubectl rollout status`:

```bash
kubectl -n pod-placement-lab get deployments
kubectl -n pod-placement-lab get pods -o wide
kubectl get nodes -L kubernetes.io/hostname,topology.kubernetes.io/zone
```

Đối với production, bổ sung metrics về số Pods/zone, availability của Service endpoints, error rate, latency, resource pressure, scheduler latency và các sự cố node/zone. **Đặt Pod đúng topology không tự chứng minh ứng dụng đang phục vụ đúng SLO.**

---

## 21. Bài tập tình huống để tự luyện

### Bài 1 — Cùng node với cache

Backend cache có một Pod ở `worker-b`; frontend có hard podAffinity theo `kubernetes.io/hostname` với selector cache.

**Hỏi:** Frontend được đặt trên node nào nếu chỉ xét quan hệ affinity?

**Định hướng:** Node thuộc cùng hostname domain với cache, thông thường là `worker-b`, nhưng vẫn phải qua resource requests, taints, node affinity và các ràng buộc khác.

### Bài 2 — Hai replicas trên một node

Deployment có hai replicas và hard podAntiAffinity cùng `app=web` theo hostname, cluster chỉ có một node schedulable.

**Hỏi:** Có bao nhiêu Pod có thể chạy?

**Định hướng:** Thường một Pod schedule được, Pod còn lại Pending. Đừng giảm hard rule nếu yêu cầu failure isolation là bắt buộc.

### Bài 3 — Hai zones, ba replicas

Node trải trên zone A/B, Deployment ba replicas có hard podAntiAffinity theo zone.

**Hỏi:** Có chắc ba Pod đều Ready không?

**Định hướng:** Không. Với chỉ hai eligible zones, một replica có thể không có zone thứ ba thỏa hard rule.

### Bài 4 — Preferred weight 100

Pod ưu tiên colocate với cache, `weight: 100`, nhưng được đặt ở zone không chứa cache.

**Hỏi:** Scheduler có nhất thiết lỗi?

**Định hướng:** Không. Preferred là scoring, node khác có thể thắng sau khi xét các plugin/constraints khác.

### Bài 5 — Namespace khác nhau

Frontend ở `shop`, backend ở `data`, cùng có nhãn phù hợp nhưng PodAffinityTerm không khai báo namespace.

**Hỏi:** Vì sao frontend Pending?

**Định hướng:** Mặc định tìm Pod trong namespace của frontend. Cần scope có chủ đích.

### Bài 6 — `namespaceSelector: {}`

Một Pod có hard affinity với `app=cache` và namespaceSelector rỗng.

**Hỏi:** Nó có thể bị ảnh hưởng bởi namespace team khác không?

**Định hướng:** Có, vì selector namespace rỗng có thể match mọi namespace; dùng namespace labels/explicit names hẹp hơn.

### Bài 7 — Backend đổi node nhưng frontend không đổi

Backend Pod ở Node A được thay và chạy ở Node C; frontend đã được đặt trên Node A theo hard affinity.

**Hỏi:** Vì sao frontend vẫn chạy ở Node A?

**Định hướng:** `IgnoredDuringExecution` không ép Pod hiện tại bị evict khi quan hệ thay đổi.

### Bài 8 — HPA tăng replicas nhưng không đạt Ready

HPA tăng từ 3 lên 5; hard anti-affinity mỗi node chỉ một replica, cluster chỉ có bốn eligible nodes.

**Hỏi:** HPA có tạo thêm capacity vật lý không?

**Định hướng:** Không. HPA tăng desired replicas; scheduler vẫn phải tìm node. Có thể cần thêm node hoặc chỉnh chính sách.

### Bài 9 — Rolling update bị chặn

Ba Pod v1 chiếm hết ba hostname domains theo hard anti-affinity; Deployment `maxSurge: 1`, `maxUnavailable: 0`.

**Hỏi:** Tại sao Pod v2 Pending dù CPU/memory còn nhiều?

**Định hướng:** Các node đã có Pod match; Pod mới không được colocate, trong khi controller chưa muốn giảm Pod cũ.

### Bài 10 — Node affinity và podAffinity mâu thuẫn

Node A chứa cache và có `pool=data`; frontend bị ràng buộc vào `pool=web`, nhưng hard podAffinity với cache theo hostname.

**Hỏi:** Scheduler có node hợp lệ không?

**Định hướng:** Không, nếu không node nào vừa mang pool web vừa cùng hostname với cache. Cần review lại yêu cầu locality hoặc node pool.

### Bài 11 — Không nên dùng hard anti-affinity ở workload nào?

Một Job `parallelism=100` chạy ngắn, cluster chỉ có 20 nodes.

**Hỏi:** Hard one-Pod-per-node có phù hợp không?

**Định hướng:** Nó giới hạn khả năng chạy đồng thời; cân nhắc soft anti-affinity, topology spread hoặc Job parallelism theo capacity thực.

### Bài 12 — Có nhiều backend ở nhiều nodes

Backend có ba Pod nằm trên ba nodes khác nhau; frontend hard podAffinity tới `app=backend` theo hostname.

**Hỏi:** Frontend phải nằm cùng node với **cả ba** backend không?

**Định hướng:** Không; chỉ cần một quan hệ match phù hợp theo semantics term. Nếu muốn member cụ thể, selector phải đủ rõ.

### Bài 13 — Zone labels chưa được gán

Cluster bare-metal không có `topology.kubernetes.io/zone`. Bạn áp dụng anti-affinity theo zone rồi các Pod không schedule như kỳ vọng.

**Hỏi:** Nên sửa gì?

**Định hướng:** Kiểm tra topology thật; nhờ platform team quản lý node labels chuẩn. Không tự gắn các zone giả chỉ để Pod chạy.

### Bài 14 — Hard affinity nhưng app vẫn lỗi 503

Frontend được đặt cùng node với backend Pod, nhưng gọi Service backend nhận 503.

**Hỏi:** Có phải affinity bị lỗi?

**Định hướng:** Chưa đủ bằng chứng. Affinity kiểm tra placement, không bảo đảm readiness, Service endpoints, network route hoặc nghiệp vụ backend.

### Bài 15 — Có nên dùng PodAntiAffinity như lớp cô lập Secret?

**Định hướng:** Không. Nó không kiểm soát RBAC, NetworkPolicy, ServiceAccount, host access hay tenant isolation.

---

## 22. Câu hỏi tự đánh giá và đáp án

**1. Pod affinity xét nhãn của ai?**  
Chọn **Pod khác** qua `labelSelector`, sau đó xét topology label của node chứa Pod matching.

**2. Node affinity và Pod affinity có giống nhau không?**  
Không. Node affinity đối chiếu nhãn node trực tiếp; Pod affinity tìm Pod matching và topology domain của chúng.

**3. `topologyKey: kubernetes.io/hostname` tương ứng quan hệ gì?**  
Thông thường là **cùng node/khác node**, nếu mỗi node có hostname label đúng và riêng biệt.

**4. `topologyKey: topology.kubernetes.io/zone` có buộc cùng node không?**  
Không. Nó xét cùng/khác **zone**; nhiều node có thể cùng zone.

**5. `requiredDuringSchedulingIgnoredDuringExecution` có tự evict Pod khi topology đổi không?**  
Không. Nó bắt buộc lúc schedule; sau đó không tự yêu cầu evict vì affinity không còn thỏa.

**6. `preferred...weight: 100` có bảo đảm scheduler chọn node đúng preference không?**  
Không. Đây là preference được scoring cùng các yếu tố khác.

**7. Vì sao hai frontend trong lab A đều ở cùng node dù có preferred anti-affinity?**  
Vì hard podAffinity giới hạn chúng vào hostname chứa backend duy nhất; soft anti-affinity không thể vượt qua hard constraint.

**8. Khi hard anti-affinity tách replicas theo hostname, cần bao nhiêu node cho ba replicas?**  
Thông thường cần ít nhất **ba eligible hostname domains** với đủ capacity; số node object không đồng nghĩa số node thực sự đủ điều kiện.

**9. Khi không khai báo namespace trong PodAffinityTerm, scope mặc định là đâu?**  
Namespace của Pod đang được schedule.

**10. `namespaceSelector` match Pod labels hay Namespace labels?**  
Match **Namespace labels**; `labelSelector` match **Pod labels**.

**11. `namespaceSelector: {}` thường mang ý nghĩa gì?**  
Chọn mọi namespace theo LabelSelector rỗng, nếu trường được cấu hình như vậy.

**12. Nếu backend chưa schedule, frontend hard podAffinity có chắc được đặt không?**  
Không. Có thể chưa có Pod matching với topology domain, nên frontend phải chờ.

**13. Pod frontend Running có bảo đảm backend ứng dụng Ready không?**  
Không. Affinity không thay readiness/liveness, Service và kiểm thử kết nối.

**14. Có thể kết hợp nodeAffinity và podAffinity không?**  
Có, nhưng các hard constraints cần có **giao node hợp lệ**; mâu thuẫn sẽ gây Pending.

**15. Vì sao hard podAntiAffinity có thể chặn rolling update với `maxSurge: 1`?**  
Pod cũ chiếm tất cả topology domains; Pod mới cùng selector không có domain hợp lệ cho tới khi có node mới hoặc Pod cũ được gỡ.

**16. `podManagementPolicy: Parallel` của StatefulSet có thay ý nghĩa podAffinity không?**  
Không. Nó là chính sách quản lý thứ tự tạo/xóa Pod của StatefulSet, không thay semantics `required`/`preferred` của scheduler.

**17. Khi mục tiêu là phân bố mười Pod tương đối đều qua ba zones, nên cân nhắc cơ chế nào?**  
`topologySpreadConstraints` với skew và domain policy phù hợp, thay vì chỉ hard anti-affinity one-Pod-per-zone.

**18. Nếu Pod bị `FailedScheduling`, nên đọc gì đầu tiên?**  
`kubectl describe pod`, `PodScheduled` condition, Events, live Pod spec và node labels/resources.

**19. Anti-affinity có bảo đảm workload an toàn trước node/zone outage không?**  
Không tuyệt đối. Nó chỉ tác động placement; availability còn phụ thuộc số replicas, health, storage, quorum, network và capacity phục hồi.

**20. Khi nào soft podAffinity hợp lý hơn hard?**  
Khi co-location chỉ là tối ưu latency/cost và ứng dụng vẫn có thể hoạt động từ node/zone khác.

**21. Có phải tăng node từ hai lên ba luôn giúp Pod Pending do affinity được schedule?**  
Không. Node mới còn cần đúng topology labels, capacity, taints, node affinity, volume topology và mọi ràng buộc hard khác.

**22. Vì sao không nên dùng selector `app=api` quá rộng trong multi-tenant cluster?**  
Có thể vô tình match Pod không liên quan, tạo dependency placement và tác động tới scheduling ở team khác.

---

## 23. Tổng kết, quy trình kiểm tra và dọn lab

### 23.1. Bảng ghi nhớ cốt lõi

| Bạn muốn... | Dùng... | Bằng chứng |
| --- | --- | --- |
| Đặt Pod gần workload backend | `podAffinity` | Pod labels, node topology, `NODE` |
| Tránh colocate với workload khác | `podAntiAffinity` | Pod labels và `NODE`/zone |
| Ràng buộc bắt buộc lúc schedule | `requiredDuringSchedulingIgnoredDuringExecution` | Pod `Pending` nếu không có node hợp lệ |
| Chỉ gợi ý vị trí | `preferredDuringSchedulingIgnoredDuringExecution` + `weight` | Node scoring, có thể không được thỏa |
| Cùng node | `topologyKey: kubernetes.io/hostname` | Hostname label của node |
| Cùng/khác zone | `topologyKey: topology.kubernetes.io/zone` | Zone label của node |
| Quan hệ chỉ trong namespace | Bỏ trống trường namespace scope | Pod matching cùng namespace |
| Quan hệ tới namespace cụ thể | `namespaces` hoặc `namespaceSelector` | Namespace metadata/labels |
| Cân bằng số replica giữa zones | `topologySpreadConstraints` | Skew và eligible domains |
| Khắc phục Pod Pending | Đọc `FailedScheduling` và tính giao hard constraints | Events, spec live, node capacity |

### 23.2. Quy trình kiểm tra nhanh

```text
1. Xác định mục tiêu thật: latency, failure domain, HA, cost?
2. Chọn Pod labels và namespace scope không match nhầm
3. Chọn topologyKey đúng: hostname hoặc zone có nhãn thật
4. Quyết định hard vs preferred theo SLO và fallback
5. Tính eligible nodes khi kết hợp requests, taints, PVC và node affinity
6. Kiểm tra scale peak, HPA và rolling update maxSurge
7. Dry-run schema/admission, apply trên lab, xem PodScheduled/Events
8. Đối chiếu node của từng Pod với topology/node labels
9. Test ứng dụng, Service, readiness và fault tolerance độc lập với placement
10. Ghi nguồn manifest, monitoring, runbook và phương án rollback
```

### 23.3. Dọn dẹp tài nguyên lab

Xác nhận đúng cluster, namespace, các resource trước khi xóa:

```bash
kubectl config current-context

kubectl -n pod-placement-lab get deployments,pods,services
kubectl -n pod-placement-lab get persistentvolumeclaims
```

Xóa riêng Deployment của bài:

```bash
kubectl -n pod-placement-lab delete deployment placement-backend
kubectl -n pod-placement-lab delete deployment placement-frontend
kubectl -n pod-placement-lab delete deployment placement-spread-hard \
  --ignore-not-found
```

Nếu namespace **hoàn toàn do bạn tạo và không chứa tài nguyên dùng chung/dữ liệu cần giữ**, có thể xóa toàn bộ:

```bash
kubectl delete namespace pod-placement-lab
```

**Cảnh báo:** Xóa namespace sẽ xóa các tài nguyên namespaced bên trong, kể cả các loại không được `kubectl get all` liệt kê. Không dùng trên namespace shared/production và không xóa PVC/PV của workload dữ liệu ngoài kế hoạch.

### 23.4. Kết luận

**Pod affinity** diễn đạt quan hệ “đặt gần Pod có đặc điểm X”; **pod anti-affinity** diễn đạt “tránh cùng topology domain với Pod có đặc điểm X”. Hai cơ chế sử dụng **Pod labels, namespace scope và node topology labels**, không dựa trên tên Deployment hay Service. `required` là điều kiện scheduling bắt buộc; `preferred` là scoring có thể không đạt; `IgnoredDuringExecution` không tự re-balance Pod sau khi chúng đã chạy.

Với workload cần HA, hãy coi placement là **một lớp của thiết kế chịu lỗi**, bên cạnh replica count, capacity, storage/quorum, Service endpoints, readiness, observability và rollout strategy. Những ràng buộc hard không khả thi có thể làm Pod Pending, nhất là khi HPA tăng replicas hoặc rolling update cần surge. Chọn đúng công cụ theo mục tiêu: **podAffinity để gần workload khác, podAntiAffinity để tránh workload khác, nodeAffinity để chọn node, topologySpreadConstraints để phân bố**.

### Tài liệu tham khảo

- [Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — Pod affinity, anti-affinity, node affinity và điều kiện scheduling.
- [Inter-Pod Affinity and Anti-Affinity](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/#inter-pod-affinity-and-anti-affinity) — Hard/preferred terms, namespaceSelector, topologyKey.
- [Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/) — Skew, eligible domains, zone/node spreading.
- [Kubernetes Scheduler](https://kubernetes.io/docs/concepts/scheduling-eviction/kube-scheduler/) — Filter và score.
- [Well-Known Labels, Annotations and Taints](https://kubernetes.io/docs/reference/labels-annotations-taints/) — Topology/hostname labels.
- [Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/) — Tương tác với eligible nodes.
- [Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — Requests và node capacity.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Rolling update, surge và Pod templates.
- [StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — Pod identity và scheduling trong stateful workloads.
- [Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — PDB và voluntary disruptions.
- [kubectl describe](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_describe/) — Xem Pod Events, scheduler messages.
