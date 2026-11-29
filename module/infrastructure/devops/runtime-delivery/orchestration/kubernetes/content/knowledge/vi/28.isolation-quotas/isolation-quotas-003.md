# LimitRange đặt giá trị mặc định cùng giới hạn cho từng đối tượng

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học tìm hiểu cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo **trạng thái mong muốn** và **vận hành an toàn**.

Ở chương **Cách ly và hạn mức**, bài này tập trung vào tài nguyên API **`LimitRange`**: một chính sách **theo namespace** giúp Kubernetes đặt **CPU/memory requests và limits mặc định**, đồng thời chặn những đối tượng vi phạm **mức tối thiểu, tối đa hoặc tỷ lệ limit/request**. Không chỉ là một file YAML đặt “quota”, `LimitRange` ảnh hưởng trực tiếp đến khả năng scheduler đặt Pod, cách HPA tính CPU utilization, rủi ro CPU throttling/OOM và trải nghiệm triển khai ứng dụng.

Sau bài học, bạn có thể:

1. Giải thích `LimitRange` là gì, được áp trong phạm vi nào và vì sao nó **khác** `ResourceQuota`.
2. Phân biệt ba loại `spec.limits[].type` thường gặp: `Container`, `Pod` và `PersistentVolumeClaim`.
3. Hiểu `default`, `defaultRequest`, `min`, `max` và `maxLimitRequestRatio`, biết field nào có ý nghĩa với từng loại đối tượng.
4. Tính tay CPU/memory mặc định, so sánh requests/limits với min/max và phát hiện tỷ lệ limit/request vượt policy.
5. Mô tả luồng `LimitRanger` admission: **điền defaults khi thiếu** và **kiểm tra/từ chối cấu hình vi phạm** ở các API operations áp dụng.
6. Hiểu tại sao policy mới **không tự chỉnh lại các Pod/PVC cũ**, và tại sao nhiều LimitRange trong cùng namespace có thể gây khó dự đoán defaults.
7. Phân tích tương tác với ResourceQuota, HPA/VPA, QoS, scheduler, init containers, Pod overhead, PVC/StorageClass và các quota theo storage class.
8. Dùng `kubectl create --dry-run=server -o yaml` để quan sát object được bổ sung resource defaults; dùng các manifest sai có chủ đích để kiểm tra admission denial **mà không tạo Pod/PVC thật**.
9. Chẩn đoán lỗi `minimum`, `maximum`, `maxLimitRequestRatio`, `exceeded quota`, Pod `Pending` và các cấu hình mặc định thiếu nhất quán.
10. Thiết kế chính sách theo từng môi trường, có owner, kiểm thử canary, GitOps và rollback an toàn.

> **Giới hạn thực hành:** Lab chỉ tạo một namespace riêng và một `LimitRange` có giới hạn nhỏ; các Pod/PVC đều được gửi qua **server-side dry-run**, không chạy tải thật hay provision storage. Không tự đổi LimitRange/ResourceQuota trên namespace production, không chạy privileged Pods, không tăng quyền RBAC để né lỗi admission và không xóa namespace có dữ liệu của nhóm khác.

## 1. Vì sao namespace cần một chính sách giới hạn theo từng đối tượng?

Hãy xét một cluster nhiều nhóm cùng dùng. Team A deploy một API với CPU request `50m`, team B deploy worker với memory request `32Mi`, team C quên khai báo `resources`. Nếu không có chính sách:

- Container thiếu request có thể được scheduler đánh giá rất khác so với nhu cầu thực.
- Một Pod có thể yêu cầu CPU/memory quá lớn, làm scheduler khó tìm node hoặc đẩy chi phí tăng.
- Một container có limit quá thấp có thể bị CPU throttling/OOM khi tải bình thường.
- Cùng một namespace xuất hiện cấu hình resource không nhất quán, khó dự báo quota và autoscaling.
- PVC có thể yêu cầu dung lượng vượt mức hợp lý cho môi trường sandbox.

`LimitRange` giúp tổ chức định nghĩa một **hợp đồng tài nguyên tối thiểu** áp cho các đối tượng trong namespace.

Ví dụ chính sách của namespace `team-sandbox`:

```text
Mỗi container:
  CPU request mặc định   = 100m
  CPU limit mặc định     = 200m
  Memory request mặc định= 64Mi
  Memory limit mặc định  = 128Mi
  CPU tối thiểu          = 50m
  CPU tối đa             = 500m
  Memory tối thiểu       = 32Mi
  Memory tối đa          = 512Mi
  Limit / request        <= 4, nếu được áp

Mỗi PVC:
  Storage request        từ 100Mi đến 2Gi
```

Đây **không phải** cấu hình khuyến nghị cho mọi workload. Một database, batch processor hoặc ứng dụng Java với heap lớn cần policy riêng phù hợp với khả năng node và SLO.

### 1.1. Ba lớp kiểm soát thường phối hợp

```mermaid
flowchart TD
    A["Workload manifest\nPod / Deployment / PVC"]
    B["API server / LimitRanger\nmặc định và kiểm tra per-object"]
    C["ResourceQuota admission\ntổng hạn mức namespace"]
    D["Object được lưu\nsau khi qua admission"]
    E["Scheduler / CSI / kubelet\nphân bổ và chạy thực tế"]
    F["Metrics / HPA / VPA\nquan sát và điều chỉnh theo thiết kế"]
    A --> B --> C --> D --> E --> F
    B -. "Không hợp lệ" .-> X["API request bị từ chối"]
    C -. "Vượt quota" .-> X
```

Sơ đồ là luồng **khái niệm** của các cơ chế liên quan, không phải mọi trường hợp đều chạy đúng các bước theo một thứ tự đơn giản. `LimitRanger` có thể default/validate object; `ResourceQuota` áp constraints namespace; scheduler/CSI/kubelet chỉ làm việc tiếp khi object cần thiết đã được chấp nhận.

### 1.2. LimitRange không đặt ngân sách tổng cho namespace

Nếu namespace có:

```text
Mỗi container được phép request tối đa 500m CPU.
Deployment có 30 replica.
```

Chính sách per-container vẫn có thể chấp nhận **từng container 500m** theo giới hạn. Tổng CPU requests có thể tới:

```text
30 × 500m = 15 CPU
```

Để kiểm soát **tổng requests/limits**, số Pod, PVC và storage trong namespace, dùng **`ResourceQuota`**. Việc chỉ cấu hình LimitRange **không ngăn** một team tạo rất nhiều Pods phù hợp giới hạn từng container.

### 1.3. Namespace không phải ranh giới bảo mật đầy đủ

LimitRange bảo vệ **resource policy**, không thay:

- Kubernetes RBAC và admission cho ServiceAccount/Pod privileges.
- Pod Security Admission và chính sách runtime.
- NetworkPolicy và cloud IAM.
- Node isolation, priority/preemption và resource reservations của hệ thống.
- ResourceQuota, Cluster Autoscaler và observability.

Một container có CPU request/limit hợp lệ vẫn có thể chứa mã nguy hiểm hoặc gọi API trái phép nếu những lớp khác cấu hình yếu. Đừng dùng LimitRange như bằng chứng rằng namespace đã được **cách ly an toàn tuyệt đối**.

## 2. LimitRange là tài nguyên gì?

`LimitRange` là API object thuộc nhóm core `apiVersion: v1`, được tạo **trong một namespace**. Nó chứa danh sách một hoặc nhiều `LimitRangeItem` dưới `spec.limits`. Mỗi item đặt constraints theo `type`.

Một ví dụ đọc cấu trúc:

```yaml
# CHỈ MINH HỌA; không apply vào namespace đang chạy production.
apiVersion: v1
kind: LimitRange
metadata:
  name: workload-resource-guardrails
  namespace: team-sandbox
spec:
  limits:
    - type: Container
      min:
        cpu: "50m"
        memory: "32Mi"
      max:
        cpu: "500m"
        memory: "512Mi"
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "200m"
        memory: "128Mi"
      maxLimitRequestRatio:
        cpu: "4"
        memory: "4"
    - type: PersistentVolumeClaim
      min:
        storage: "100Mi"
      max:
        storage: "2Gi"
```

Các trường quan trọng:

| Trường | Vai trò | Điều cần nhớ |
| --- | --- | --- |
| `metadata.namespace` | Namespace chứa chính sách | Không tự áp toàn cluster |
| `spec.limits[]` | Danh sách các rule theo loại đối tượng | Có thể có nhiều item với types khác nhau |
| `type` | Chọn `Container`, `Pod`, `PersistentVolumeClaim` | Xác định đối tượng và resource fields có ý nghĩa |
| `min` | Giá trị thấp nhất được cho phép cho resource tương ứng | Request/limit theo loại và cách enforcement |
| `max` | Giá trị cao nhất được cho phép | Tránh từng object yêu cầu quá lớn |
| `defaultRequest` | Request mặc định cho **container** nếu không khai báo | Không dùng để tự đặt tổng Pod/PVC request |
| `default` | Limit mặc định cho **container** nếu không khai báo | Không có nghĩa “node chỉ dành bấy nhiêu CPU” |
| `maxLimitRequestRatio` | Tỷ lệ tối đa limit/request cho resource hỗ trợ | Cần có mẫu số request hợp lệ, không dùng thay quota |

Không nhất thiết phải khai báo **tất cả** các trường. Nhưng một policy có các giá trị mặc định **mâu thuẫn** với min/max/ratio có thể làm những Pod thiếu `resources` bị từ chối ngay khi được default.

### 2.1. LimitRange được kiểm soát bởi admission plugin nào?

API object `LimitRange` chỉ lưu cấu hình. Các hành vi áp vào Pod/PVC được thực hiện bởi cơ chế admission **`LimitRanger`** trên API server.

Khi plugin được bật và request match:

1. Xác định namespace và policy liên quan.
2. Với container thiếu requests/limits tương ứng, áp defaults được khai báo theo các điều kiện hỗ trợ.
3. Kiểm tra min/max/maxLimitRequestRatio theo rule áp dụng.
4. Nếu vi phạm, trả lỗi và **không chấp nhận object**.

Trên managed clusters, plugin này thường có sẵn, nhưng thực tế còn phụ thuộc phiên bản/distribution/cấu hình. Không suy rằng LimitRange đang có hiệu lực chỉ vì resource đã tạo thành công; hãy xác minh bằng **server-side dry-run** và quyền xem policy.

### 2.2. LimitRange áp trong cùng namespace, không qua namespace khác

Ví dụ:

```text
Namespace team-a có LimitRange A.
Namespace team-b có LimitRange B.
Namespace kube-system có policy riêng của platform.
```

Một Pod trong `team-b` **không nhận** defaults của `team-a`. Đối với mỗi namespace, policy phải được quản lý theo requirements và ownership riêng.

Một `ClusterRole` hoặc `ClusterRoleBinding` có thể trao quyền quản lý LimitRange nhiều namespaces, nhưng **bản thân LimitRange vẫn namespaced**. Không có `kind: ClusterLimitRange` chuẩn tương đương.

### 2.3. Không giống runtime throttling

`LimitRange` là **admission-time policy**. Giá trị `resources.limits.cpu` được nó default/validate sau đó được kubelet/container runtime áp theo khả năng hệ thống khi Pod chạy.

Phân biệt:

```text
LimitRange:
  Quy định request/limit nào được chấp nhận khi tạo/sửa object.

Scheduler:
  Xét requests để tìm node đủ capacity theo lịch.

Kubelet/container runtime:
  Áp CPU quota/weights, memory limits và các cơ chế tài nguyên thực thi.
```

Nếu ứng dụng bị CPU throttling, phải điều tra CPU usage/limit và nhu cầu thật; chỉnh LimitRange **không trực tiếp sửa Pod đang chạy**.

## 3. Ba loại LimitRangeItem

### 3.1. Type `Container` — chính sách cho từng container

Thường dùng nhất:

```yaml
spec:
  limits:
    - type: Container
      min:
        cpu: "50m"
        memory: "32Mi"
      max:
        cpu: "500m"
        memory: "512Mi"
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "200m"
        memory: "128Mi"
      maxLimitRequestRatio:
        cpu: "4"
        memory: "4"
```

Ý nghĩa với Pod có nhiều containers:

```text
Pod api-pod
  container app     → phải phù hợp Container LimitRange
  container sidecar → cũng được đánh giá theo policy liên quan
```

**Không được cộng defaults của cả Pod rồi cho rằng đó là giá trị của từng container.** Mỗi container cần phù hợp constraints; tổng hợp resources của Pod là một bài toán khác.

Khi Pod có init containers, cơ chế tính **effective Pod requests/limits** phải xét đến mô hình init container: nó không đơn giản luôn bằng tổng tất cả init + app containers. Những cơ chế native sidecar, Pod overhead hoặc Pod-level resources ở các phiên bản mới có thêm sắc thái. Do đó hãy đọc **Pod resource spec thực sau admission** và phiên bản Kubernetes, thay vì tự nhân mọi container theo một công thức không kiểm chứng.

### 3.2. Type `Pod` — giới hạn tài nguyên ở mức Pod

Một LimitRangeItem khác có thể đặt min/max tổng tài nguyên Pod:

```yaml
spec:
  limits:
    - type: Pod
      min:
        cpu: "50m"
        memory: "32Mi"
      max:
        cpu: "2"
        memory: "2Gi"
```

Đây là **giới hạn được kiểm tra ở mức Pod**. Với Pod chỉ gồm các app containers chạy đồng thời thông thường, có thể hình dung tổng CPU/memory request/limit của chúng. Nhưng:

- Có init containers thì effective Pod resources cần xét các giai đoạn init.
- Có Pod overhead/runtime class thì tài nguyên được tính thêm theo cơ chế scheduling/quotas tương ứng.
- Pod-level resource declarations (nếu API/version hỗ trợ) có semantics riêng.
- Kubernetes versions/distributions có thể khác về chi tiết enforcement.

**Phải test trên đúng cluster** nếu bạn áp cả `type: Pod` cùng `Container` hoặc workload có init/native sidecar. Không tự khẳng định mọi Pod effective request là `sum(containers)` mà không xét các yếu tố này.

### 3.3. Type `PersistentVolumeClaim` — hạn mức storage trên từng PVC

Ví dụ:

```yaml
spec:
  limits:
    - type: PersistentVolumeClaim
      min:
        storage: "100Mi"
      max:
        storage: "2Gi"
```

Khi client yêu cầu:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: reports
  namespace: team-sandbox
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: "1Gi"
```

`1Gi` nằm giữa `100Mi` và `2Gi` nên **phù hợp riêng phần constraint storage của LimitRange**; PVC còn phải qua các validation/admission khác, StorageClass/provisioner và quyền lưu trữ của cluster.

Nếu đổi `requests.storage` thành `3Gi`:

```text
3Gi > max.storage 2Gi
→ API request có thể bị LimitRanger từ chối.
```

Lưu ý:

- PVC request **không được `defaultRequest` của Container tự điền**.
- `LimitRange` storage không thay `StorageClass`, `PersistentVolume`, `CSI driver` hoặc storage quota namespace.
- Một PVC được API server chấp nhận chưa bảo đảm đã `Bound` hay dữ liệu được provision.
- Giới hạn `max` của PVC không tự kiểm soát **số lượng PVC**; dùng ResourceQuota cho việc ấy.

### 3.4. Ma trận hỗ trợ nên nhớ

| Loại item | Đối tượng | Fields thường có ý nghĩa | Ví dụ |
| --- | --- | --- | --- |
| `Container` | Resources của từng container | `min`, `max`, `default`, `defaultRequest`, `maxLimitRequestRatio` | 100m CPU request mặc định, CPU limit tối đa 500m |
| `Pod` | Resources hiệu lực ở mức Pod | `min`, `max`, và các constraints theo API/version được hỗ trợ | Pod không vượt 2 CPU |
| `PersistentVolumeClaim` | Storage request của PVC | `min.storage`, `max.storage` | Mỗi PVC từ 100Mi đến 2Gi |

Không copy mọi trường vào mọi loại item mà chưa kiểm chứng **API schema và điều kiện của LimitRanger**. Việc YAML được nhận không chứng minh trường đó có đúng ý nghĩa mà người thiết kế policy mong muốn.

## 4. Hiểu `default` và `defaultRequest` qua ví dụ tính tay

Giả sử `LimitRange` của namespace quy định:

```yaml
defaultRequest:
  cpu: "100m"
  memory: "64Mi"
default:
  cpu: "200m"
  memory: "128Mi"
```

### 4.1. Container không khai báo resources

Manifest đầu vào:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: no-resources
  namespace: team-sandbox
spec:
  containers:
    - name: api
      image: busybox:1.36
      command: ["sleep", "60"]
```

Trong cluster bật LimitRanger và không có mutation khác can thiệp, object Pod sau admission có thể tương đương:

```yaml
# TRÍCH ĐOẠN minh họa resources SAU ADMISSION
spec:
  containers:
    - name: api
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "200m"
          memory: "128Mi"
```

**Không phải Deployment/Git file của bạn được Kubernetes tự sửa trên đĩa.** Đây là thay đổi API object trong lúc admission. Pod thực có thể chứa fields do các mutating webhooks/defaulting khác thêm.

### 4.2. Container đã khai báo request

Đầu vào:

```yaml
resources:
  requests:
    cpu: "150m"
    memory: "96Mi"
```

Nếu thiếu limits và có `default` trong LimitRange, defaults có thể được thêm:

```yaml
resources:
  requests:
    cpu: "150m"
    memory: "96Mi"
  limits:
    cpu: "200m"
    memory: "128Mi"
```

Đây là ví dụ request/limit vẫn hợp lệ với `request <= limit`. Nếu request CPU người dùng đặt `400m` nhưng default CPU limit chỉ `200m`, object có thể **không hợp lệ** do request vượt limit; LimitRange **không hứa sẽ tự tăng limit để phù hợp request**. Cần xem kết quả admission và chỉnh cả requests/limits có chủ đích.

### 4.3. Container đã khai báo limit

Đầu vào:

```yaml
resources:
  limits:
    cpu: "300m"
    memory: "256Mi"
```

Nếu LimitRange cung cấp `defaultRequest`, nó có thể thêm CPU/memory request mặc định:

```yaml
resources:
  requests:
    cpu: "100m"
    memory: "64Mi"
  limits:
    cpu: "300m"
    memory: "256Mi"
```

Nếu **không** có defaultRequest tương ứng, Kubernetes có cơ chế điền request từ limit trong một số trường hợp request bị bỏ trống và không có defaulting khác áp dụng. Vì thế, nếu muốn đảm bảo policy rõ ràng, hãy khai báo **cả `default` lẫn `defaultRequest`** thích hợp, và xác minh server-side dry-run.

### 4.4. Container đã khai báo đầy đủ

Đầu vào:

```yaml
resources:
  requests:
    cpu: "200m"
    memory: "128Mi"
  limits:
    cpu: "400m"
    memory: "256Mi"
```

Defaults **không phải công cụ overwrite mọi giá trị do developer khai báo**. `LimitRanger` kiểm tra tính hợp lệ theo `min`/`max`/ratio thay vì thay request/limit đã khai báo thành mức mặc định. Những policy mutating khác có thể có hành vi riêng, nên nên đọc kết quả **Pod thực** khi debug.

### 4.5. Bảng quyết định defaults

| Container gửi lên | `defaultRequest` | `default` | Kết quả cơ bản |
| --- | --- | --- | --- |
| Thiếu request và limit | Có | Có | Điền cả requests và limits theo policy |
| Có request, thiếu limit | Có | Có | Giữ request khai báo, điền limit còn thiếu |
| Thiếu request, có limit | Có | Có | Điền request thiếu, giữ limit khai báo |
| Có đủ request và limit | Có | Có | Giữ giá trị khai báo, kiểm tra constraints |
| Thiếu request, có limit | Không | Không | Có thể có Kubernetes limit-to-request defaulting theo semantics API |
| Thiếu request và limit | Không | Không | Không có defaults từ LimitRange này |

**Bảng là mô hình cơ bản với một policy**. Nhiều LimitRange, admission webhooks, resource-level Pod fields hoặc cấu hình API khác có thể khiến kết quả cụ thể khác.

## 5. CPU, memory và resource quantity: đọc đúng trước khi giới hạn

### 5.1. CPU tính theo cores/millicores

```text
1 CPU      = 1000m
500m       = 0,5 CPU
250m       = 0,25 CPU
100m       = 0,1 CPU
50m        = 0,05 CPU
```

Ví dụ với default CPU request `100m`, limit `200m`:

```text
request = 100m = 0,1 CPU
limit   = 200m = 0,2 CPU
limit/request = 200/100 = 2
```

Đây không phải “ứng dụng luôn dùng 0,1 CPU”. Request là tín hiệu scheduler/reservation và cân chia CPU; CPU usage thay đổi theo tải. Limit CPU có thể dẫn tới **throttling** nếu container muốn dùng CPU nhiều hơn mức được cấp trong khoảng điều tiết.

### 5.2. Memory dùng binary và decimal SI

Các suffix thường gặp:

| Viết | Nghĩa | Ví dụ |
| --- | --- | --- |
| `Ki` | Kibibyte (1024 bytes) | `1024Ki = 1Mi` |
| `Mi` | Mebibyte (1024 Ki) | `64Mi` |
| `Gi` | Gibibyte (1024 Mi) | `1Gi = 1024Mi` |
| `M` | Megabyte, hệ thập phân | `64M` khác `64Mi` |
| `G` | Gigabyte, hệ thập phân | `1G` khác `1Gi` |

Ví dụ:

```text
memory request = 64Mi
memory limit   = 128Mi
limit/request  = 128/64 = 2
```

**Cảnh báo lỗi đơn vị:** `400m` trong trường `memory` nghĩa là **0,4 byte theo đơn vị thập phân**, không phải `400Mi`. Giá trị như vậy sai ý định và có thể bị validation/schema từ chối. Luôn dùng `Mi/Gi` rõ ràng cho memory/storage nếu không có lý do đặc biệt.

### 5.3. CPU và memory không có cùng cơ chế giới hạn runtime

- Vượt **CPU limit** thường dẫn tới throttling, container không đơn giản bị kill chỉ vì muốn dùng thêm CPU.
- Vượt **memory limit** có thể dẫn tới OOM kill, hoặc eviction khi node chịu memory pressure theo cơ chế Kubernetes.
- Memory requests ảnh hưởng scheduling và eviction prioritization; không phải bảo đảm dùng đủ memory dưới mọi sự cố.
- CPU requests ảnh hưởng scheduling và CPU shares/weights; không phải ràng buộc CPU usage luôn bằng request.

LimitRange chỉ kiểm soát giá trị **được khai báo/được default**; nó không thay việc đo latency, GC, working set, OOM và saturation của ứng dụng.

## 6. `min`, `max` và `maxLimitRequestRatio`

### 6.1. Min và max không phải defaults

Giả sử:

```yaml
min:
  cpu: "50m"
  memory: "32Mi"
max:
  cpu: "500m"
  memory: "512Mi"
```

Một container có request/limit thấp hơn min hoặc vượt max theo kiểm tra tương ứng có thể bị **từ chối**. LimitRanger không “cắt về 500m” một limit `700m` như Kubernetes autoscaler; nó phản hồi lỗi để caller sửa yêu cầu.

Ví dụ:

```text
CPU request = 600m
CPU limit   = 800m
CPU max     = 500m

→ vượt max; admission phải từ chối theo rule.
```

Với memory:

```text
memory request = 16Mi
memory limit   = 64Mi
memory min     = 32Mi

→ request dưới min; không nên được chấp nhận nếu kiểm tra tương ứng áp dụng.
```

Đừng gộp `min` với `defaultRequest`: `min` quy định một **ngưỡng kiểm tra**, không tự động điền mọi request thiếu.

### 6.2. Tỷ lệ limit/request là gì?

`maxLimitRequestRatio` đặt tỷ lệ tối đa giữa **giới hạn (limit)** và **mức yêu cầu (request)** cho một tài nguyên áp dụng.

Ví dụ:

```yaml
maxLimitRequestRatio:
  cpu: "4"
  memory: "4"
```

Khi container có:

```text
CPU request = 100m
CPU limit   = 400m
Ratio       = 400m / 100m = 4

→ ratio = 4, bằng mức tối đa → phù hợp phần ratio.
```

Nếu:

```text
CPU request = 100m
CPU limit   = 500m
Ratio       = 500m / 100m = 5

→ ratio = 5 > 4 → bị từ chối theo policy ratio.
```

Mức `500m` không vượt `max.cpu: 500m`, nhưng **vẫn vi phạm ratio**. Đây là hai constraints **độc lập**: phải thỏa mãn cả ngưỡng tuyệt đối và ngưỡng tương quan.

### 6.3. Memory ratio cũng phải kiểm tra

Ví dụ:

```text
Memory request = 64Mi
Memory limit   = 512Mi
Ratio          = 512 / 64 = 8
Allowed max ratio = 4

→ vượt ratio, dù limit = max.memory (512Mi).
```

Giới hạn ratio giúp tránh kiểu Pod khai báo **request cực nhỏ** để schedule được nhiều Pod, nhưng lại cho phép **limit rất lớn**. Tuy nhiên ratio không tự đảm bảo node capacity và không biến memory overcommit thành an toàn.

### 6.4. Nếu request bằng 0 hoặc thiếu?

Tỷ lệ limit/request cần một mẫu số có ý nghĩa. Khi `maxLimitRequestRatio` được áp, những cấu hình thiếu request/limit hoặc chứa giá trị làm tỷ lệ không xác định có thể bị admission từ chối tùy trường hợp/defaulting của resource. **Đừng giả định để trống request luôn hợp lệ**; thiết kế `defaultRequest`, `default`, `min` và ratio thành một policy nhất quán rồi test.

Với namespace dùng quota, thiếu requests/limits còn có thể bị ResourceQuota admission từ chối trước khi chạy workload nếu không có defaults phù hợp.

### 6.5. Tính tay bốn trường hợp

Giả sử:

```text
min.cpu = 50m
max.cpu = 500m
defaultRequest.cpu = 100m
default.cpu = 200m
maxLimitRequestRatio.cpu = 4
```

| Request | Limit | Tỷ lệ | Theo min/max | Theo ratio | Kết luận riêng CPU |
| ---: | ---: | ---: | --- | --- | --- |
| `100m` | `200m` | 2 | Hợp lệ | Hợp lệ | Hợp lệ |
| `200m` | `500m` | 2,5 | Hợp lệ | Hợp lệ | Hợp lệ |
| `100m` | `500m` | 5 | Hợp lệ | **Vượt 4** | Từ chối |
| `600m` | `800m` | 1,33 | **Vượt max** | Hợp lệ | Từ chối |
| `25m` | `100m` | 4 | **Dưới min** | Hợp lệ | Từ chối |
| `200m` | `150m` | 0,75 | Có thể nằm trong ngưỡng | Không hợp lý vì limit thấp hơn request | Object không hợp lệ |

**Thận trọng với hàng cuối:** các constraints của API về requests/limits còn phải hợp lệ, không chỉ thỏa min/max/ratio. Một checklist chỉ tính `maxLimitRequestRatio` không đủ.

### 6.6. Không chọn tỷ lệ theo một công thức cho mọi workload

- CPU-heavy batch job có bursty CPU usage khác service ít biến động.
- JVM cần memory headroom theo heap, native memory, GC và OOM margin.
- Sidecar/agent có profile tài nguyên khác app container.
- Namespace dev sandbox có mục tiêu chi phí khác production.
- CPU throttling có thể gây latency dù không vượt memory limit.

Chọn min/max/ratio dựa trên **measurements và SLO**, đồng thời có phương án ngoại lệ được review thay vì yêu cầu tất cả các nhóm dùng cùng một bộ số.

## 7. LimitRange và ResourceQuota: theo từng đối tượng hay tổng namespace?

Hai cơ chế thường được triển khai cùng nhau nhưng giải quyết **hai bài toán khác nhau**.

### 7.1. Bảng so sánh

| Câu hỏi | LimitRange | ResourceQuota |
| --- | --- | --- |
| Scope | Trong **một namespace** | Trong **một namespace** |
| Đơn vị kiểm soát | Container, Pod, PVC và các resource fields được hỗ trợ | Tổng mức tiêu thụ tài nguyên/số lượng objects của namespace |
| Điền request/limit mặc định? | Có với `Container` qua `default`/`defaultRequest` | **Không** phải chức năng defaulting |
| Giới hạn request CPU của một container? | Có thể dùng `max.cpu` loại Container | Quota giới hạn **tổng requests.cpu** |
| Giới hạn tổng requests CPU mọi Pod? | Không trực tiếp bằng một per-container rule | Dùng `requests.cpu` |
| Giới hạn tổng số Pods? | Không | Dùng `pods` hoặc count quota phù hợp |
| Giới hạn kích thước một PVC? | `PersistentVolumeClaim` `min.storage`/`max.storage` | Tổng `requests.storage` và số PVC, có thể scope theo StorageClass |
| Xử lý khi yêu cầu vượt policy | API admission có thể từ chối | API admission có thể từ chối |
| Thay policy có tự rewrite Pod cũ? | Không | Không; quota kiểm soát yêu cầu/usage, không resize tự động |

### 7.2. Ví dụ namespace quota

Giả sử một ResourceQuota:

```yaml
# MINH HỌA, không apply vào production.
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: team-sandbox
spec:
  hard:
    requests.cpu: "4"
    limits.cpu: "8"
    requests.memory: "8Gi"
    limits.memory: "16Gi"
    pods: "20"
    persistentvolumeclaims: "8"
    requests.storage: "20Gi"
```

Ý nghĩa:

- Tổng CPU requests namespace không vượt **4 CPU** theo resource quota accounting.
- Tổng CPU limits không vượt **8 CPU**.
- Giới hạn tổng memory requests/limits và số Pod/PVC.
- Tổng storage requested của PVC không vượt **20Gi**.

Một LimitRange có thể chặn **một container** request `900m` nếu max là `500m`, dù ResourceQuota còn dư. Ngược lại, một container request `100m` hợp lệ với LimitRange vẫn có thể bị ResourceQuota chặn nếu namespace đã hết quota CPU.

### 7.3. Vì sao defaultRequest ảnh hưởng ResourceQuota?

Giả sử namespace quota:

```text
requests.cpu hard = 2 CPU
requests.cpu used = 1,8 CPU
remaining          = 0,2 CPU
```

Một Pod có **hai containers**, cả hai không khai báo CPU requests. Với Container LimitRange:

```text
defaultRequest.cpu = 150m / container

2 containers × 150m = 300m = 0,3 CPU
```

Yêu cầu tạo Pod có thể vượt quota còn lại:

```text
1,8 CPU + 0,3 CPU = 2,1 CPU > quota 2 CPU
```

Vì vậy Pod có thể bị ResourceQuota admission từ chối **ngay cả khi từng container đều thỏa LimitRange**.

**Đừng giảm defaultRequest chỉ để ép Pod lọt quota** nếu workload thật cần nhiều CPU hơn. Điều đó có thể làm scheduler oversubscribe và ứng dụng chậm. Cần phân tích sizing, số replicas và budget của namespace.

### 7.4. ResourceQuota yêu cầu requests/limits và vai trò của defaults

Một số cấu hình quota khiến Pod phải có requests hoặc limits cho các resource được quota theo dõi; khi container bỏ trống, admission có thể từ chối nếu không có defaulting phù hợp.

LimitRange giúp:

1. Đặt một nền requests/limits cho workload chưa khai báo.
2. Giảm các lỗi quota do thiếu resource fields trong một số cấu hình.
3. Tạo mức tối thiểu để scheduler biết tương đối tài nguyên cần dành.

Nhưng defaults cũng có mặt trái: người phát triển có thể **không nhận ra Git manifest đang thiếu resources** vì API tự điền khi Pod được tạo. Trong production, tổ chức thường yêu cầu khai báo resources tường minh trong source of truth rồi vẫn giữ LimitRange như **lớp phòng vệ**.

### 7.5. Storage quota khác PVC size limit

Ví dụ:

```text
PVC max.storage theo LimitRange = 2Gi
ResourceQuota requests.storage = 10Gi
ResourceQuota persistentvolumeclaims = 5
```

- Một PVC xin `3Gi`: vượt **LimitRange**.
- Năm PVC mỗi PVC `2Gi`: tổng `10Gi` và 5 PVC, phù hợp những constraints này nếu không có các policy khác.
- PVC thứ sáu dù chỉ `100Mi`: có thể vượt **quota số PVC**.
- Một PVC size `1Gi` được chấp nhận chưa bảo đảm đã có StorageClass/CSI driver/PV phù hợp.

Đây là ví dụ giới hạn **số lượng và tổng dung lượng** khác **kích thước của từng PVC**.

## 8. Ảnh hưởng tới Scheduler, HPA, VPA và QoS

### 8.1. Defaults thay CPU requests mà scheduler dùng

Giả sử Deployment có 10 replicas, mỗi Pod một container và trước đó không có CPU request. Khi LimitRange điền `100m`:

```text
10 Pods × 100m = 1000m = 1 CPU requests
```

Scheduler dùng requests để xét fit với node allocatable. Nếu policy sau đó tăng `defaultRequest.cpu` lên `500m`, **Pod mới được tạo** có thể yêu cầu nhiều CPU hơn; nhưng 10 Pod đã tồn tại không tự đổi theo.

Trong một rolling update, có thể tạm xuất hiện:

```text
Pod cũ: CPU request = 100m
Pod mới: CPU request = 500m
```

Nếu node pool không có capacity cho Pod mới, Deployment có thể rollout chậm hoặc Pod Pending với `FailedScheduling`, dù LimitRange policy hợp lệ.

### 8.2. CPU HPA utilization lấy request làm mẫu số

HPA `averageUtilization` theo CPU **không phải** % CPU node. Trong tình huống cơ bản:

```text
CPU utilization = observed CPU usage / CPU request × 100%
```

Ví dụ:

```text
Pod thực dùng 80m CPU.
LimitRange default request = 100m.
CPU utilization = 80/100 = 80%.

Nếu Pod mới có request = 200m, vẫn dùng 80m:
CPU utilization = 80/200 = 40%.
```

HPA có thể đề xuất **số replicas khác** chỉ vì mẫu số khác. Đây là lý do thay LimitRange defaults cần được xem là **thay đổi policy tác động autoscaling**, không phải sửa YAML vô hại.

### 8.3. VPA và LimitRange có thể không đồng thuận

Vertical Pod Autoscaler (VPA) có thể đề xuất requests cao hơn để phản ánh sử dụng thực. Nhưng nếu namespace Container LimitRange có:

```text
max.cpu = 500m
VPA recommendation CPU = 900m
```

Pod mới/admission update theo VPA có thể bị **từ chối do vượt LimitRange**, tùy cách VPA áp requests/limits và trạng thái version/cluster.

Tương tự, VPA hạ request quá thấp có thể vi phạm `min` hoặc `maxLimitRequestRatio` nếu limit giữ cao. Khi dùng VPA, cần phối hợp:

- VPA `resourcePolicy.minAllowed/maxAllowed` theo container.
- Namespace LimitRange min/max/default/ratio.
- ResourceQuota còn dư cho số Pods và mức requests mới.
- HPA metric type, tránh controller tự động điều chỉnh chính mẫu số CPU utilization của HPA.
- Scheduler/node capacity và PodDisruptionBudget với VPA update modes.

Không tự tăng `max` lên vô hạn chỉ để VPA recommendation được chấp nhận.

### 8.4. QoS class không được suy từ một field

Kubernetes phân loại Pods theo **Guaranteed**, **Burstable**, **BestEffort** dựa trên requests/limits và các rules QoS tương ứng.

Ví dụ container được default:

```yaml
resources:
  requests:
    cpu: "100m"
    memory: "64Mi"
  limits:
    cpu: "200m"
    memory: "128Mi"
```

Với một Pod thông thường chỉ có container này, request khác limit nên Pod thường thuộc **Burstable**, không phải Guaranteed. Nếu muốn Guaranteed theo các điều kiện áp dụng cho tất cả container/resources liên quan, CPU/memory requests và limits phải được khai báo đúng bằng nhau.

**Cảnh báo:** QoS không tự quyết định mọi eviction outcome; Pod priority, node pressure, usage so với requests và các cơ chế khác cũng quan trọng. LimitRange mặc định có thể làm thay QoS class của **Pod mới**, nhưng không chuyển QoS của Pod đã chạy khi chỉ sửa LimitRange.

### 8.5. CPU throttling và memory OOM

Nếu mặc định CPU limit quá thấp:

```text
default.cpu = 100m
Ứng dụng cần burst CPU 400m trong peak
```

Container có thể bị CPU throttling, tăng latency và backlog dù CPU request không quá lớn. Nếu memory limit quá thấp, Pod có thể `OOMKilled`. Đừng coi `default` là “giới hạn an toàn cho ứng dụng”; nó chỉ là giá trị chính sách, phải kiểm chứng bằng telemetry.

### 8.6. Một image pull hay readiness failure không phải LimitRange violation

Nếu Pod **đã tồn tại trong API** nhưng `ImagePullBackOff`, `CrashLoopBackOff`, `FailedMount` hoặc `FailedScheduling`, request tạo Pod đã qua những checks admission áp dụng. Điều tra kubelet/runtime/scheduler/CSI/app trước; không đổ mọi trạng thái không Ready cho LimitRange.

Ngược lại, nếu ReplicaSet có Event `FailedCreate` với message vi phạm LimitRange, **Pod chưa được tạo**. Khi ấy sửa PodTemplate resources hoặc policy có owner là hướng xử lý đúng.

## 9. LimitRange mới không thay đổi đối tượng cũ

### 9.1. Admission không phải vòng reconciliation tự resize

Timeline:

```text
Ngày 1: Pod A được tạo với request 50m, limit 100m.
Ngày 2: Admin áp LimitRange defaultRequest=150m, default=300m.
Ngày 3: Pod A vẫn có requests/limits theo spec cũ.
Ngày 4: Deployment tạo Pod B mới; Pod B có thể nhận defaults mới.
```

Điều đó dẫn tới **workload không đồng nhất tạm thời** trong rollout:

- Replica cũ và mới có resource requests khác nhau.
- HPA tính utilization theo requests **thực tế** của Pod.
- Scheduler xét Pod mới theo request lớn hơn.
- Pod số lượng không đổi nhưng quota `used` có thể thay đổi khi scale/recreate.

Nếu tổ chức muốn áp default mới cho toàn workload, cần một kế hoạch **rollout/recreate** do owner kiểm soát, không phải chỉ sửa LimitRange và kỳ vọng Pod cũ tự đổi.

### 9.2. Sửa LimitRange không rollback Pod đã mutate

Nếu một admission default sai khiến Pod mới CPU limit `50m` rồi bạn sửa LimitRange thành `200m`:

```text
Pod đã tồn tại:
  resources.limits.cpu vẫn là 50m (trừ khi resource được cập nhật theo
  cơ chế được hỗ trợ và có quyền/cấu hình phù hợp).

Pod mới:
  default mới có thể là 200m.
```

Một số phiên bản Kubernetes hỗ trợ in-place Pod resize với điều kiện/giới hạn riêng, nhưng **LimitRange change không tự kích hoạt resize**. Không áp dụng `kubectl edit pod` hàng loạt trong production khi chưa kiểm tra API/version, owner controller và availability.

### 9.3. PVC cũ cũng không tự co/giãn theo LimitRange

Nếu LimitRange PVC max mới thấp hơn dung lượng request của một PVC đã Bound:

- PVC cũ không tự co xuống max mới.
- Những thao tác **cập nhật/expand PVC** sau đó có thể phải qua các kiểm tra admission/policy hiện hành; cluster/CSI còn có điều kiện StorageClass và online/offline expansion riêng.
- Không thể xem đổi LimitRange như cách reclaim storage đã được provision.

Dung lượng thực của PV và dữ liệu đang lưu phải được quản trị bằng storage lifecycle/backup/reclaim policies.

## 10. Nhiều LimitRange trong cùng namespace: bẫy khó dự đoán

### 10.1. Hai chính sách cùng đặt defaults

Giả sử trong namespace `test` có:

```text
LimitRange A:
  Container defaultRequest.cpu = 100m

LimitRange B:
  Container defaultRequest.cpu = 250m
```

Kubernetes **không cung cấp quy tắc priority ổn định** để người dùng dựa vào khi có nhiều LimitRange cùng định nghĩa defaults. Tài liệu Kubernetes lưu ý việc chọn default giữa nhiều LimitRanges **không mang tính xác định để dựa vào**.

Không thiết kế mô hình kiểu:

```text
LimitRange A có name "00-defaults" nên luôn thắng.
LimitRange B có name "99-overrides" nên chỉ dùng khi A thiếu.
```

Thứ tự tên YAML/creation timestamp không phải hợp đồng giải quyết conflict.

### 10.2. Constraints khác nhau có thể cùng được áp

Hai LimitRange có thể đặt các min/max/ratio không tương thích:

```text
LimitRange A: max.cpu = 200m
LimitRange B: min.cpu = 300m
```

Không thể chọn CPU request/limit đáp ứng đồng thời các ràng buộc mâu thuẫn này cho đối tượng áp dụng. Thực tế có thể dẫn đến admission errors khó hiểu, nhất là khi Pod đã bị default bởi một LimitRange rồi bị validate bởi một rule khác.

### 10.3. Khuyến nghị quản trị

- Ưu tiên **một LimitRange authoritative** cho mỗi nhóm resource/namespace theo thiết kế của platform.
- Nếu cần nhiều LimitRange, ghi rõ ownership, không trùng các defaults, kiểm tra constraints có giao nhau.
- Theo dõi mọi LimitRanges bằng GitOps/IaC và cảnh báo drift.
- Test `kubectl create --dry-run=server -o yaml` sau mỗi thay đổi policy.
- Không tự xóa một LimitRange chưa biết owner khi gặp kết quả lạ; kiểm tra inventory và phương án rollback.

### 10.4. Namespace được tạo mới có thể có default policy khác

Một cluster có controller/template automation tự tạo LimitRange khi namespace được cấp. Nếu bạn tự tạo thêm policy “để chắc chắn”, bạn có thể tạo **nhiều nguồn default**.

Trước khi áp:

```bash
kubectl get limitranges -n YOUR_NAMESPACE
kubectl describe limitrange LIMITRANGE_NAME -n YOUR_NAMESPACE
```

Nếu đã có policy, phải xem owner/điều kiện trước khi thêm; không giả định namespace trống chỉ vì bạn chưa tự tạo LimitRange.

## 11. Tính hợp lệ của chính sách và những sai lầm cấu hình

### 11.1. Defaults phải nằm trong min/max

Ví dụ **mâu thuẫn**:

```yaml
# Phản ví dụ, KHÔNG APPLY.
spec:
  limits:
    - type: Container
      min:
        cpu: "200m"
      defaultRequest:
        cpu: "100m"
      default:
        cpu: "300m"
```

Policy default request `100m` thấp hơn `min.cpu: 200m`, dẫn tới một container thiếu request sau default có thể bị validation từ chối.

**Thiết kế lại**:

```yaml
# Ví dụ nhất quán hơn.
spec:
  limits:
    - type: Container
      min:
        cpu: "100m"
      max:
        cpu: "500m"
      defaultRequest:
        cpu: "150m"
      default:
        cpu: "300m"
```

### 11.2. Defaults phải thỏa ratio

Sai về ý định:

```text
maxLimitRequestRatio.cpu = 2
defaultRequest.cpu       = 100m
default.cpu              = 500m

ratio defaults = 500/100 = 5 > 2
```

Đừng sửa bằng cách loại `maxLimitRequestRatio` mà không hỏi tại sao cần ratio. Có thể tăng request default phù hợp với demand, giảm limit hoặc chọn ratio được chứng minh bằng số liệu.

### 11.3. Requests không được lớn hơn limits

Phản ví dụ:

```yaml
resources:
  requests:
    cpu: "400m"
  limits:
    cpu: "200m"
```

Object không hợp lệ do CPU request lớn hơn CPU limit. Nếu manifest chỉ khai báo request `400m` nhưng LimitRange tự thêm limit `200m`, lỗi có thể xuất hiện **sau mutation**, dù input ban đầu không chứa limit.

### 11.4. Sai đơn vị gây tác động lớn

Ví dụ:

```text
cpu: "500"    = 500 CPU (không phải 500m)
cpu: "500m"   = 0,5 CPU
memory: "64M" = 64.000.000 bytes
memory: "64Mi"= 67.108.864 bytes
memory: "400m" không có nghĩa 400Mi
```

Đặt CPU max `500` thay vì `500m` có thể cho phép đối tượng request tài nguyên cực lớn. Dùng unit tests/schema và review diff cho policy quan trọng.

### 11.5. Giá trị hợp lệ cú pháp nhưng không hợp lý cho SLO

Một LimitRange có thể qua API validation nhưng vẫn hại workload:

- CPU request default quá cao làm Pod Pending vì thiếu node.
- CPU limit default quá thấp gây throttling ở peak.
- Memory limit default quá thấp làm OOM.
- PVC max quá thấp khiến database không đủ chỗ lưu dữ liệu.
- MaxLimitRequestRatio quá thấp không cho phép CPU bursting hợp lý.
- Min quá cao làm scale out tốn quota/chi phí không cần thiết.

**Server dry-run xác minh admission policy**, không thay load test, capacity planning, performance profiling hoặc storage sizing.

### 11.6. Policy khác có thể chen vào

Ngay cả khi LimitRange hợp lệ:

- ResourceQuota có thể chặn tổng resources.
- Pod Security Admission có thể chặn securityContext.
- Validating webhook/CEL policy có thể yêu cầu label/registry/requests cụ thể.
- Mutating webhook khác có thể inject sidecar, làm tổng requests/limits thay đổi.
- Namespace-specific operator có thể thêm annotations hoặc defaults khác.

Do đó khi gặp `Forbidden` phải **đọc nguyên văn lỗi API** để xác định **cơ chế đang từ chối**, không chỉ sửa LimitRange theo cảm tính.

## 12. Lab an toàn: một LimitRange, nhiều loại constraint và server-side dry-run

### 12.1. Mục tiêu và điều kiện trước khi bắt đầu

Lab chứng minh năm tình huống:

1. Pod **không khai báo resources** được admission điền `defaultRequest`/`default` theo `type: Container`.
2. Container vượt `max.cpu` bị từ chối.
3. Container không vượt max nhưng có `limit/request > maxLimitRequestRatio` vẫn bị từ chối.
4. Pod có nhiều containers có thể vượt `type: Pod.max.cpu` dù từng container phù hợp.
5. Một PVC storage `1Gi` phù hợp mức min/max, PVC `3Gi` vượt max bị từ chối.

**Phạm vi thực hành:**

- Chỉ chạy trong sandbox/cluster được phê duyệt.
- Namespace riêng tên `limitrange-guardrail-lab` chưa thuộc người khác.
- Chỉ **một LimitRange mới** áp vào namespace lab; không tạo ResourceQuota khác để tránh nhiễu.
- Các Pod/PVC chỉ dùng `kubectl create --dry-run=server`, **không tạo resource thật**.
- Không dùng production StorageClass, không mount volumes thật, không tạo Service LoadBalancer hay request tài nguyên lớn thật.
- Nếu cluster có Pod Security/OPA/Kyverno/webhook policies khác, chúng có thể khiến request bị từ chối vì lý do **không liên quan LimitRange**; đọc error trước khi kết luận.
- Không tắt admission controls hoặc xin cluster-admin để làm lab.

Preflight:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get namespace limitrange-guardrail-lab
```

Chỉ nếu tên namespace chưa được người khác dùng và bạn được phép:

```bash
kubectl create namespace limitrange-guardrail-lab
```

Nếu đã có namespace trùng tên thuộc team khác, **không dùng và không xóa**. Chọn một tên riêng khác, sửa nhất quán mọi `metadata.namespace` và các câu lệnh trong lab.

Sau khi namespace được cấp:

```bash
kubectl auth can-i create limitranges \
  -n limitrange-guardrail-lab
kubectl auth can-i create pods \
  -n limitrange-guardrail-lab
kubectl auth can-i create persistentvolumeclaims \
  -n limitrange-guardrail-lab

kubectl get limitranges \
  -n limitrange-guardrail-lab
kubectl get resourcequotas \
  -n limitrange-guardrail-lab
```

Nếu namespace có sẵn một LimitRange khác, **dừng thay vì thêm policy trùng defaults**. Nếu bạn không có quyền tạo LimitRange, nhờ platform cung cấp namespace lab được quản lý hoặc làm bài tập tính tay, không tự nới RBAC.

### 12.2. Tạo file LimitRange cho lab

Lưu thành `lr-lab-limits.yaml`:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: per-object-limits
  namespace: limitrange-guardrail-lab
  labels:
    lesson: limitrange-guardrails
spec:
  limits:
    - type: Container
      min:
        cpu: "50m"
        memory: "32Mi"
      max:
        cpu: "500m"
        memory: "512Mi"
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "200m"
        memory: "128Mi"
      maxLimitRequestRatio:
        cpu: "4"
        memory: "4"
    - type: Pod
      min:
        cpu: "50m"
        memory: "32Mi"
      max:
        cpu: "1"
        memory: "1Gi"
    - type: PersistentVolumeClaim
      min:
        storage: "100Mi"
      max:
        storage: "2Gi"
```

Hợp đồng policy:

| Đối tượng | Quy tắc |
| --- | --- |
| Container CPU | Request/limit theo constraints 50m–500m và ratio tối đa 4 |
| Container memory | Constraints 32Mi–512Mi và ratio tối đa 4 |
| Container defaults | Request 100m/64Mi, limit 200m/128Mi |
| Pod resources | CPU min 50m, max 1 CPU; memory min 32Mi, max 1Gi |
| PVC storage | Từ 100Mi đến 2Gi |

Defaults đáp ứng được min/max/ratio:

```text
CPU default ratio    = 200m / 100m = 2 <= 4
Memory default ratio = 128Mi / 64Mi = 2 <= 4
Pod một container mặc định:
  CPU effective request/limit phù hợp 50m–1 CPU
  Memory effective request/limit phù hợp 32Mi–1Gi
```

Kiểm tra YAML với API server rồi áp **đúng namespace lab**:

```bash
kubectl apply --dry-run=server \
  -f lr-lab-limits.yaml

kubectl apply -f lr-lab-limits.yaml

kubectl get limitrange per-object-limits \
  -n limitrange-guardrail-lab -o yaml

kubectl describe limitrange per-object-limits \
  -n limitrange-guardrail-lab
```

Nếu apply thất bại vì RBAC/validation, dừng và ghi nguyên nhân; **không tự sửa policy production**.

### 12.3. Test A — Container thiếu resources: mutation

Tạo file `lr-lab-pod-defaults.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lr-defaults
  namespace: limitrange-guardrail-lab
  labels:
    lesson: limitrange-guardrails
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 60"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
```

Pod không có `resources` trong manifest; đây là điều **cố ý**.

Đầu tiên dùng client dry-run:

```bash
kubectl create --dry-run=client \
  -f lr-lab-pod-defaults.yaml -o yaml
```

Phần xử lý của client không áp **namespace LimitRange admission defaults** nên không dùng output này để kết luận requests/limits cuối.

Sau đó dùng server dry-run:

```bash
kubectl create --dry-run=server \
  -f lr-lab-pod-defaults.yaml -o yaml
```

Nếu `LimitRanger` và policy hoạt động đúng, phần resource của container sau admission sẽ có dạng tương tự:

```yaml
# CHỈ TRÍCH ĐOẠN KỲ VỌNG TỪ SERVER RESPONSE.
spec:
  containers:
    - name: demo
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 200m
          memory: 128Mi
```

Các trường Pod khác có thể được API server default/normalize. Không cần output trùng từng dòng; điều cần xem là **resources.requests và resources.limits** đúng giá trị dự kiến.

Kiểm tra **không lưu Pod**:

```bash
kubectl get pod lr-defaults \
  -n limitrange-guardrail-lab
```

Nếu trước test chưa tồn tại Pod cùng tên, lệnh `get` sẽ trả `NotFound`: đây là kết quả đúng của server-side dry-run. Nếu Pod đã tồn tại, dừng và kiểm tra owner; không xóa Pod không phải của bạn.

### 12.4. Test B — Vượt Container CPU max

Tạo file `lr-lab-pod-max-rejected.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lr-max-rejected
  namespace: limitrange-guardrail-lab
  labels:
    lesson: limitrange-guardrails
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sleep", "60"]
      resources:
        requests:
          cpu: "600m"
          memory: "64Mi"
        limits:
          cpu: "800m"
          memory: "128Mi"
```

Giá trị CPU vượt `max.cpu: 500m`. Vì đây **chỉ là dry-run và không chạy Pod**, manifest dùng image mẫu với command đơn giản; các Pod tests này không phục vụ traffic hay sử dụng credentials.

Gửi tới API server:

```bash
kubectl create --dry-run=server \
  -f lr-lab-pod-max-rejected.yaml -o yaml
```

Kỳ vọng **request bị từ chối** do CPU max. Ví dụ message có thể chứa:

```text
maximum cpu usage per Container is 500m
```

Thông điệp chính xác phụ thuộc phiên bản/plugin và có thể báo về request hoặc limit; bạn cần đọc toàn bộ message, không khẳng định một chuỗi lỗi cố định trên mọi cluster.

**Giải thích:** `LimitRanger` không tự hạ CPU limit `800m` còn `500m` rồi tiếp tục; hành vi ở đây là **validation deny**.

### 12.5. Test C — Không vượt max nhưng vượt ratio

Tạo file `lr-lab-pod-ratio-rejected.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lr-ratio-rejected
  namespace: limitrange-guardrail-lab
  labels:
    lesson: limitrange-guardrails
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sleep", "60"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "500m"
          memory: "128Mi"
```

Tính:

```text
CPU request 100m >= min 50m
CPU limit   500m <= max 500m

CPU limit/request = 500/100 = 5
maxLimitRequestRatio.cpu = 4

5 > 4 ⇒ VI PHẠM RATIO
```

Lệnh:

```bash
kubectl create --dry-run=server \
  -f lr-lab-pod-ratio-rejected.yaml -o yaml
```

Kỳ vọng admission từ chối **theo ratio**, dù container không vượt CPU max. Đây là lý do quan trọng để đọc **cả `max` và `maxLimitRequestRatio`** khi gặp Forbidden.

### 12.6. Test D — Pod nhiều containers vượt Pod-level max

Một container riêng lẻ request `400m` và limit `400m` vẫn phù hợp `Container.max.cpu: 500m`. Nhưng nếu có **ba app containers** cùng chạy:

```text
3 × 400m = 1200m = 1,2 CPU
Pod.max.cpu = 1 CPU
```

Tạo file `lr-lab-pod-aggregate-rejected.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lr-aggregate-rejected
  namespace: limitrange-guardrail-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: app-a
      image: busybox:1.36
      command: ["sleep", "60"]
      resources:
        requests:
          cpu: "400m"
          memory: "64Mi"
        limits:
          cpu: "400m"
          memory: "128Mi"
    - name: app-b
      image: busybox:1.36
      command: ["sleep", "60"]
      resources:
        requests:
          cpu: "400m"
          memory: "64Mi"
        limits:
          cpu: "400m"
          memory: "128Mi"
    - name: app-c
      image: busybox:1.36
      command: ["sleep", "60"]
      resources:
        requests:
          cpu: "400m"
          memory: "64Mi"
        limits:
          cpu: "400m"
          memory: "128Mi"
```

Gửi:

```bash
kubectl create --dry-run=server \
  -f lr-lab-pod-aggregate-rejected.yaml -o yaml
```

Với ba app containers thông thường, tổng CPU request/limit `1200m` vượt `Pod.max.cpu: 1`; Kubernetes có thể từ chối theo Pod-level LimitRange.

**Cần phân biệt:** đây là phép tính đơn giản của các app containers chạy đồng thời. Khi có init containers, native sidecars, Pod overhead hoặc Pod-level resource semantics mới, công thức resource hiệu lực có nhiều điều kiện. Không tự copy bài toán 3 containers này làm công thức tổng quát cho mọi Pod.

### 12.7. Test E — PVC storage trong phạm vi cho phép

Tạo file `lr-lab-pvc-valid.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: lr-pvc-valid
  namespace: limitrange-guardrail-lab
  labels:
    lesson: limitrange-guardrails
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: ""
  resources:
    requests:
      storage: "1Gi"
```

`storageClassName: ""` trong ví dụ này tránh chọn default StorageClass theo cơ chế thông thường. Đây là **bài test admission**, không yêu cầu tạo PV hay provisioner thực.

Kiểm tra:

```bash
kubectl create --dry-run=server \
  -f lr-lab-pvc-valid.yaml -o yaml
```

`1Gi` nằm giữa `100Mi` và `2Gi` nên phù hợp phần LimitRange PVC. Nếu resource vẫn bị deny, kiểm tra các policy khác — ví dụ ResourceQuota hoặc admission webhook của cluster. **Không tạo PVC thật** để giải thích LimitRange.

### 12.8. Test F — PVC vượt max.storage

Tạo file `lr-lab-pvc-rejected.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: lr-pvc-rejected
  namespace: limitrange-guardrail-lab
  labels:
    lesson: limitrange-guardrails
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: ""
  resources:
    requests:
      storage: "3Gi"
```

`3Gi > 2Gi` nên policy dự kiến từ chối:

```bash
kubectl create --dry-run=server \
  -f lr-lab-pvc-rejected.yaml -o yaml
```

Một PVC storage lớn không mặc nhiên là nguy hiểm trong mọi môi trường, nhưng **vượt mức được chính sách lab cho phép**. Trong production, thay vì tăng `max` không kiểm soát, hãy làm storage sizing, capacity review, budget và approval.

### 12.9. Test G — Pod hợp lệ đã khai báo đủ resources

Tạo file `lr-lab-pod-valid.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lr-explicit-valid
  namespace: limitrange-guardrail-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 60"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: "150m"
          memory: "96Mi"
        limits:
          cpu: "300m"
          memory: "192Mi"
```

Tính:

```text
CPU request 150m, limit 300m → ratio 2
Memory request 96Mi, limit 192Mi → ratio 2
Mọi giá trị nằm trong Container min/max.
Một container cũng nằm trong Pod min/max.
```

Lệnh:

```bash
kubectl create --dry-run=server \
  -f lr-lab-pod-valid.yaml -o yaml
```

Nếu request được chấp nhận, các giá trị `150m/300m` và `96Mi/192Mi` khai báo tường minh **không cần bị đổi thành defaults 100m/200m hoặc 64Mi/128Mi**.

### 12.10. Bảng kết quả đối chiếu

| Test | Tính chất đầu vào | Kết quả kỳ vọng | Ý nghĩa |
| --- | --- | --- | --- |
| A — `lr-defaults` | Container không khai resources | **Allow**, output có defaults | Mutating defaulting |
| B — `lr-max-rejected` | CPU request/limit vượt 500m | **Deny** | Container max |
| C — `lr-ratio-rejected` | CPU ratio 5 dù limit bằng max | **Deny** | maxLimitRequestRatio |
| D — `lr-aggregate-rejected` | 3 app containers × 400m | **Deny** | Pod-level max |
| E — `lr-pvc-valid` | Storage request 1Gi | **Allow** | PVC storage trong phạm vi |
| F — `lr-pvc-rejected` | Storage request 3Gi | **Deny** | PVC storage max |
| G — `lr-explicit-valid` | Explicit requests/limits hợp lệ | **Allow** | Defaults không overwrite |

Kết quả **thực tế** có thể chịu ảnh hưởng admission plugins khác, RBAC, webhook policies, namespace ownership hoặc phiên bản cluster. Chỉ kết luận nguyên nhân sau khi đọc thông báo server.

### 12.11. Xác nhận lab không tạo Pods/PVC

```bash
kubectl get pods -n limitrange-guardrail-lab
kubectl get persistentvolumeclaims -n limitrange-guardrail-lab
kubectl get limitranges -n limitrange-guardrail-lab
```

Nếu namespace mới tạo chỉ chứa LimitRange, bạn không nên thấy Pod/PVC nào được persist từ các bước dry-run. Không nhầm **response server dry-run** với tài nguyên đã tồn tại.

### 12.12. Dọn lab theo owner

```bash
kubectl delete -f lr-lab-limits.yaml

# Chỉ khi namespace do bạn tạo riêng và không chứa resource của người khác:
kubectl delete namespace limitrange-guardrail-lab
```

Không xóa namespace nếu không nắm ownership, không xóa các LimitRange/ResourceQuota của platform. Nếu bạn chỉ được cấp một namespace shared, cần dùng tên resource riêng và dọn đúng item theo quy trình owner.

### 12.13. Những gì lab **chưa** chứng minh

- Không đo được CPU throttling hay OOM vì không chạy Pod thật.
- Không chứng minh scheduler tìm được node, vì Pod không được persist.
- Không chứng minh PVC được provision/Bound, vì chỉ dùng dry-run.
- Không chứng minh ResourceQuota đủ cho workload thật khi namespace thay đổi theo thời gian.
- Không chứng minh default policy phù hợp production SLO/chi phí.
- Không chứng minh Pod mới và Pod cũ có requests giống nhau sau khi đổi LimitRange.

Lab chỉ nhằm **quan sát admission defaulting và validation** theo policy per-object, an toàn trước khi đưa thay đổi vào GitOps/production.

## 13. Troubleshooting: phân biệt lỗi LimitRange với quota và scheduler

### 13.1. Cây chẩn đoán

```mermaid
flowchart TD
    A["Workload/PVC apply không đạt kỳ vọng"]
    B{"API request được nhận,\nobject đã tồn tại?"}
    C["Đọc response Forbidden/Invalid\nvà xác định admission policy"]
    D{"Lỗi cụ thể từ LimitRanger?"}
    E["min/max/default/ratio,\nmultiple LimitRanges"]
    F{"Vượt namespace ResourceQuota?"}
    G["ResourceQuota used/hard,\nrequests/limits, PVC counts"]
    H["RBAC, PodSecurity,\nwebhook, schema, dry-run"]
    I{"Pod có Pending /\nPVC chưa Bound?"}
    J["Scheduler, node allocatable,\nStorageClass/CSI, topology"]
    K["Kubelet/runtime/app:\nImagePull, CrashLoop, OOM"]
    A --> B
    B -->|"Không"| C --> D
    D -->|"Có"| E
    D -->|"Không"| F
    F -->|"Có"| G
    F -->|"Không"| H
    B -->|"Có"| I
    I -->|"Có"| J
    I -->|"Không"| K
```

Kết quả của câu hỏi đầu tiên cực kỳ quan trọng:

- **Object chưa tồn tại** vì API server từ chối create: điều tra RBAC/admission/schema.
- **Pod đã tồn tại nhưng Pending**: admission đã cho phép tạo Pod; xét scheduler/node constraints.
- **PVC tồn tại nhưng Pending**: xét StorageClass/provisioner/PV/binding mode/topology.
- **Pod chạy nhưng throttling/OOM**: xét limits và nhu cầu runtime, không chỉ sửa policy.

### 13.2. Các triệu chứng thường gặp

| Triệu chứng | Khả năng | Hướng kiểm tra |
| --- | --- | --- |
| `maximum cpu usage per Container is ...` | Container CPU limit/request vượt `max` | Đọc giá trị đã khai/default trong Pod và LimitRange |
| `minimum ...` | Request/limit dưới `min` | Kiểm tra unit `m`, `Mi` và defaultRequest |
| `max limit to request ratio ...` | Limit/request vượt ratio | Tính đúng từng resource sau mutation |
| `must specify ... requests/limits` | Quota/policy yêu cầu khai báo tài nguyên | ResourceQuota, LimitRange defaults, policy khác |
| `exceeded quota` | Tổng namespace đã vượt `hard` | `kubectl describe resourcequota`, used/hard |
| Pod thiếu `resources` nhưng vẫn có requests sau khi tạo | LimitRanger/admission mutation | So Git manifest và Pod spec |
| Pod mới request khác Pod cũ | LimitRange thay sau khi Pod cũ tạo, admission/webhook mới | So Pod creation timestamps và resources |
| HPA scale bất thường sau rollout | Requests của Pod mới đổi, CPU utilization denominator đổi | HPA metrics, Pod requests/usage, LimitRange changes |
| VPA Pod update bị deny | VPA recommendation vượt LimitRange/Quota | VPA policy, Pod Events, LimitRange constraints |
| `FailedScheduling: Insufficient cpu` | CPU requests không fit node | Node allocatable, scheduling constraints, Cluster Autoscaler |
| `OOMKilled` | Memory limit/workload demand | Container status, memory usage, application behavior |
| CPU throttling | CPU limit thấp so với nhu cầu burst | Runtime metrics, latency, limit sizing |
| PVC size 3Gi bị reject | PVC `max.storage` nhỏ hơn request | `describe limitrange`, PVC manifest |
| PVC được tạo nhưng không Bound | CSI/PV/StorageClass/topology khác vấn đề admission | PVC Events/StorageClass/CSI |
| LimitRange mới không tác động Pod cũ | Admission không retroactive | Pod spec hiện có, rollout plan |
| Defaults không như mong đợi | Có nhiều LimitRanges hoặc mutating webhook khác | Inventory policies trong namespace |
| Client dry-run allow, server dry-run deny | Client không chạy server admission | Đọc lỗi server, không bypass |
| `Forbidden: User cannot create limitranges` | RBAC thiếu quyền trên LimitRange | `kubectl auth can-i`, owner policy |

### 13.3. Lệnh quan sát theo quyền

```bash
kubectl config current-context

kubectl get limitranges -n YOUR_NAMESPACE
kubectl describe limitrange LIMITRANGE_NAME \
  -n YOUR_NAMESPACE
kubectl get resourcequotas -n YOUR_NAMESPACE
kubectl describe resourcequota QUOTA_NAME \
  -n YOUR_NAMESPACE

kubectl get deployment,pods -n YOUR_NAMESPACE
kubectl get pvc -n YOUR_NAMESPACE
kubectl get events -n YOUR_NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

Với HPA/Pod runtime:

```bash
kubectl get hpa -n YOUR_NAMESPACE
kubectl describe hpa HPA_NAME -n YOUR_NAMESPACE
kubectl top pods -n YOUR_NAMESPACE
kubectl describe pod POD_NAME -n YOUR_NAMESPACE
```

`kubectl top` có thể thiếu Metrics Server hoặc bị RBAC từ chối. **Không yêu cầu cluster-admin** chỉ để đọc một chỉ số cho lab. Dùng monitoring nguồn được phê duyệt.

### 13.4. Từ chối vì giới hạn request hoặc limit?

Khi thấy message dạng:

```text
maximum cpu usage per Container is 500m, but limit is 800m
```

không nên chỉ xem `requests.cpu`. LimitRanger có thể kiểm tra nhiều trường: `requests`, `limits`, `maxLimitRequestRatio` và tổng resource ở mức Pod. Có thể giá trị **do admission default** chứ không phải do Git manifest khai báo.

Quy trình:

1. Đọc message đầy đủ.
2. Đọc LimitRange theo namespace và mọi item `Container`/`Pod`.
3. Kiểm tra resources của **từng container** trong PodTemplate.
4. Dùng server-side dry-run để xem defaults nếu request được allow; nếu denied, so trực tiếp input với policy và kiểm tra webhooks/defaulting khác.
5. Sửa request/limit có chủ đích theo profile tải và SLO.

Đừng chỉ “đặt max cao hơn” khi nguyên nhân là request quá thấp và ratio vượt ngưỡng.

### 13.5. Vượt quota không phải vượt per-object max

Giả sử:

```text
Container LimitRange max.cpu = 500m
Pod mới request.cpu = 100m
ResourceQuota requests.cpu used = 3,95 CPU
ResourceQuota requests.cpu hard = 4 CPU
```

Pod mới request `100m` làm tổng `4,05 CPU > 4 CPU`: bị quota từ chối dù từng container chỉ cần 100m. Đó là **namespace budget exhaustion**.

Hướng xử lý:

- Có Pods/Jobs không cần nữa nhưng vẫn giữ requests?
- Replica count và HPA min/max có vượt ngân sách?
- VPA có tăng requests so với trước?
- Có namespace quota policy được platform cấp quá thấp so với yêu cầu?
- Có sai unit làm quota `used` tăng bất ngờ?

Không tăng ResourceQuota nếu node pool không có capacity, ngân sách cloud không được duyệt hoặc workload thực chưa sizing.

### 13.6. Deployment apply thành công nhưng Pods bị `FailedCreate`

Một Deployment có thể được API server chấp nhận vì LimitRange match **Pod creation** do ReplicaSet controller thực hiện, không nhất thiết kiểm tra toàn bộ PodTemplate ở bước Deployment admission.

```text
Developer create Deployment  → success
ReplicaSet create Pods       → admission LimitRanger deny
Deployment available replicas=0
```

Kiểm tra:

```bash
kubectl get deployments,replicasets,pods -n YOUR_NAMESPACE
kubectl describe deployment DEPLOYMENT_NAME \
  -n YOUR_NAMESPACE
kubectl describe replicaset REPLICASET_NAME \
  -n YOUR_NAMESPACE
kubectl get events -n YOUR_NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

Nếu ReplicaSet Events báo lỗi `exceeded quota` hoặc vi phạm LimitRange, sửa **Deployment PodTemplate** và pipeline nguồn. **Đừng sửa trực tiếp một Pod do Deployment quản lý** rồi mong rollout kế tiếp giữ thay đổi.

### 13.7. LimitRange làm Pod Pending sau khi được chấp nhận?

Một Pod với request CPU cao hơn sau defaults vẫn có thể **pass admission** nếu request <= `max`; nhưng node không đủ capacity để schedule.

```text
Container max.cpu=1000m
Container defaultRequest.cpu=800m
Node còn allocatable CPU=400m cho Pod mới

Admission: có thể allow 800m (trong max).
Scheduler: không fit node có 400m available.
```

Lúc này `FailedScheduling` là tín hiệu scheduler. Có thể cần điều chỉnh requests dựa trên demand, giảm đồng thời Pods, mở rộng node pool có kiểm soát hoặc sửa affinity/taints, **không chỉ đổi max**.

### 13.8. Hai LimitRanges có defaults khác nhau

Nếu:

```text
LimitRange A default.cpu=200m
LimitRange B default.cpu=500m
```

không có quy tắc đáng tin để nói A chắc chắn luôn thắng B. Trong môi trường nhiều controllers, Pod của hai thời điểm có thể có resource values khác ý định của team.

Ưu tiên:

1. Inventory policy/owners.
2. Tạo một nguồn defaults được phê duyệt.
3. Kiểm tra policies conflict.
4. Canary Pod bằng server dry-run.
5. Rollout/chỉnh GitOps manifests nếu cần.

**Không xóa bừa** một LimitRange chưa rõ owner để “giải quyết ngẫu nhiên”.

## 14. Thiết kế LimitRange cho môi trường thật

### 14.1. Bắt đầu bằng đo đạc và phân loại workload

Không nên thiết kế policy dựa trên một con số duy nhất cho mọi namespace. Tập hợp:

| Nhóm workload | Dữ liệu nên xem | Hướng policy |
| --- | --- | --- |
| API stateless | CPU p95, latency, rps, memory working set, HPA target | Requests ổn định và limits không làm throttling quá mức |
| Batch/Job | CPU burst, runtime, concurrency, retry cost | Ratio/limits cho burst có kiểm soát, quota tổng Job |
| JVM app | Heap, non-heap, GC, OOM, startup spike | Memory margin phù hợp thay vì default quá nhỏ |
| Service mesh sidecar | Sidecar requests/limits, network overhead | Tính cả tài nguyên agent/injection |
| Data/stateful app | PVC size/growth, backup/RPO, IOPS, storage topology | PVC bounds và quota storage có kế hoạch |
| Sandbox dev/test | Chi phí, môi trường dùng ngắn, TTL | Defaults nhỏ, per-object max vừa phải, namespace quota |
| Platform/system | Critical components, priority, availability | Chính sách tách biệt, không copy sandbox limits |

Mục tiêu của LimitRange không phải “làm mọi Pod nhỏ nhất có thể”, mà là **tránh những cấu hình tài nguyên phi lý** và cho workload hợp lệ một đường chạy có thể dự đoán.

### 14.2. Chọn defaultRequest và default từ đo đạc

Ví dụ:

```text
API bình thường:
  CPU usage p50 = 60m
  CPU usage p95 = 180m
  Memory working set = 90Mi

Policy gợi ý để bắt đầu test:
  request.cpu = 100m
  limit.cpu   = 400m
  request.memory = 128Mi
  limit.memory   = 256Mi
```

Đây **chỉ là ví dụ thiết kế**, không đủ để xác nhận production. Cần test request rate/latency, GC, throttling, OOM, CPU bursts, node overcommit, cost và HPA behavior trước khi áp. CPU limit có thể không được chọn trong một số môi trường/cấu hình vì throttling; policy LimitRange nên phản ánh lựa chọn tổ chức thay vì bắt mọi container có limit CPU.

### 14.3. LimitRange không thể thay thế sizing của từng ứng dụng

Một default giúp ứng dụng **không khai** resources vẫn có giá trị nào đó. Nhưng nếu API server tự điền mà developer không biết, họ có thể tưởng ứng dụng có đủ memory cho peak.

Khuyến nghị:

- Trong sandbox, defaults giúp khởi đầu dễ hơn.
- Trong staging/prod, ưu tiên manifests/GitOps khai báo requests/limits minh bạch.
- LimitRange làm **guardrail**, không phải nguồn sizing duy nhất.
- Có ngoại lệ được quản lý cho workload lớn/đặc thù.
- Review thay đổi defaults như thay đổi hành vi scheduling/HPA.

### 14.4. Chọn `maxLimitRequestRatio` theo loại tài nguyên

CPU ratio lớn có thể cho phép burst hơn nhưng dễ khiến node runtime tranh CPU khi nhiều workloads đồng thời burst. Memory ratio lớn có thể khiến Pod có memory limit cao so với request, tăng áp lực memory overcommit khi nhiều Pods cùng tăng usage.

Không mặc định ratio giống nhau:

```yaml
# MINH HỌA lựa chọn cần được chứng minh bằng số liệu.
maxLimitRequestRatio:
  cpu: "5"
  memory: "2"
```

Một namespace latency-sensitive hoặc workload JVM có thể cần thiết kế khác, không có ratio “thần kỳ” cho mọi trường hợp.

### 14.5. Thiết kế policy theo namespace ownership

Ví dụ:

```text
Namespace team-a-dev
  owner=team-a
  LimitRange=dev-defaults
  ResourceQuota=small-budget

Namespace team-a-prod
  owner=team-a-platform
  LimitRange=prod-guardrails
  ResourceQuota=prod-budget

Namespace platform-system
  owner=platform
  policy riêng, không copy sandbox defaults
```

Phạm vi namespace tách biệt là điều kiện quan trọng, nhưng cần phối hợp RBAC, Pod Security và cloud/network isolation. Quyền sửa `LimitRange` có thể tác động tới việc workload khác **được tạo hay bị từ chối**, do đó nên do owner/platform quản lý.

### 14.6. Ai có quyền chỉnh LimitRange?

Một principal có quyền:

```text
create/update/patch/delete limitranges
```

trong namespace có thể thay chính sách sizing/admission của workloads trong đó. Hành vi nguy hiểm:

- Xóa LimitRange để bỏ giới hạn mặc định và max.
- Đặt max quá thấp khiến rollout bị chặn.
- Đặt default request quá cao khiến quota nhanh hết.
- Làm defaultRequest/limit mâu thuẫn gây FailedCreate hàng loạt.

**RBAC review phải xem quyền quản lý LimitRange**, không chỉ quyền sửa Deployment/Pod. Quản lý policy trong GitOps/IaC với protected branches, approvals, change history và audit.

### 14.7. Cân nhắc namespace/system workloads khi rollout

Không áp default CPU/memory sandbox lên:

- CoreDNS hoặc các hệ thống cluster networking quan trọng.
- Admission webhook/control plane support workloads.
- CSI/CNI/node agents.
- Monitoring và log ingestion services.
- Các controller đặc thù có resource needs riêng.

Mỗi môi trường có critical services và capacity constraints riêng. Nếu policy mới khiến Pod hệ thống không tạo được, nó có thể làm **cluster recovery** khó khăn đúng lúc sự cố.

### 14.8. Canaries, rollback và nguồn chân lý

Quy trình đề xuất:

1. **Inventory** workloads/requests/limits/quota hiện tại trong namespace.
2. **Đo** CPU/memory/storage usage và tình huống peak.
3. **Thiết kế** min/max/defaultRequest/default/ratio nhất quán.
4. **Test bằng server-side dry-run** với Pod có đủ/thiếu resources, ratio max, init/sidecars và PVC.
5. **Canary** trên namespace không chứa workload production.
6. **Apply qua GitOps/IaC** sau review owner/security/platform.
7. **Theo dõi** FailedCreate, quota used/hard, Pending Pods, HPA/VPA, OOM, CPU throttling và PVC failures.
8. **Mở rộng scope** sau khi xác minh không gây regression.
9. **Rollback** policy nếu cần và review các Pod đã được tạo với defaults trong thời gian policy mới có hiệu lực.

Rollback file LimitRange **không tự rollback resources đã được admission gắn vào Pod cũ**. Nếu phải khôi phục workload, cần kế hoạch rollout/Pod lifecycle và đủ capacity.

## 15. Những tình huống thực tế cần suy luận

### 15.1. API nhàn rỗi nhưng HPA scale-out quá sớm

**Bối cảnh:** HPA dùng CPU `averageUtilization: 60`, CPU request mặc định của Pod giảm từ `200m` xuống `100m` sau khi LimitRange đổi; CPU usage thực mỗi Pod khoảng `90m`.

```text
Với request 200m: CPU utilization = 45%
Với request 100m: CPU utilization = 90%
```

**Hệ quả:** HPA có thể đề xuất tăng replica dù traffic chưa tăng, do utilization denominator thay đổi. Cần kiểm tra Pod requests thực, rollout thời điểm tạo Pod và HPA metrics trước khi sửa target hay maxReplicas.

### 15.2. Worker batch cần CPU burst

**Bối cảnh:** batch worker thường dùng 100m nhưng khi xử lý lô dữ liệu cần burst 600m. Namespace LimitRange CPU max 300m.

**Lựa chọn:** đo lượng công việc/SLO/cost, xác định quyền thay đổi workload limits trong sandbox riêng hoặc chấp nhận longer runtime. Không nâng max lên nhiều CPU mà bỏ qua node/quota. Có thể thiết kế namespace/policy riêng cho batch jobs.

### 15.3. JVM Pod liên tục OOMKilled dù LimitRange hợp lệ

**Bối cảnh:** default memory limit `128Mi`, app JVM thực cần heap/native memory tổng vượt mức này.

**Hệ quả:** Pod được admission allow nhưng runtime OOM. Sửa sizing của ứng dụng và memory limit/requests có chủ đích, xem GC logs/OOM metrics, không kết luận LimitRange admission bị lỗi.

### 15.4. PVC request vượt max nhưng storage quota còn dư

**Bối cảnh:** ResourceQuota storage còn `30Gi`, LimitRange cho mỗi PVC tối đa `2Gi`, app cần một PVC `5Gi`.

**Diễn giải:** Dư quota tổng **không** làm hợp lệ một PVC vượt per-object max. Cần approved exception/policy theo application/class hoặc thiết kế storage phù hợp; không ghép nhiều PVC một cách tùy tiện nếu ứng dụng yêu cầu một filesystem riêng nhất quán.

### 15.5. Nhiều PVC nhỏ hợp lệ nhưng namespace hết quota

**Bối cảnh:** Mỗi PVC là `500Mi`, đều dưới max `2Gi`; namespace quota tối đa 10 PVC và đã có 10.

**Hệ quả:** PVC tiếp theo bị quota từ chối. Dọn tài nguyên không dùng theo đúng reclaim policy, hoặc xin tăng quota có ngân sách/owner; không sửa LimitRange vì không liên quan số PVC.

### 15.6. Team thêm sidecar và Pod vượt Pod max

**Bối cảnh:** Pod app dùng request `800m`, sidecar mới cần `300m`, Pod max CPU `1`.

```text
800m + 300m = 1100m > 1000m
```

**Hệ quả:** Pod mới có thể bị admission deny dù app container tự nó không vượt per-container max. Cần xét sidecar sizing và Pod-level policy; server-side dry-run Pod thật sau injection khi có thể.

### 15.7. Team đổi LimitRange nhưng rolling update tắc

**Bối cảnh:** Defaults tăng CPU request mỗi Pod từ 100m lên 400m, node pool không có capacity cho surge Pods.

**Hệ quả:** ReplicaSet tạo Pod mới được admission allow nhưng scheduler FailedScheduling; Deployment rollout không hoàn tất. Cần xem node allocatable, rollout maxSurge/maxUnavailable, quota, PDB và autoscaler; không đổ lỗi LimitRange check.

### 15.8. Nhiều LimitRanges cùng default memory

**Bối cảnh:** Một LimitRange đặt memory limit 128Mi, một LimitRange khác đặt 256Mi. Những Pods mới có thể xuất hiện resource values khác kỳ vọng.

**Hành động:** Inventory tất cả LimitRanges trong namespace, giảm trùng defaults và test admission sau thay đổi. Không chọn “file tên A sẽ chạy trước B” làm cơ chế precedence.

### 15.9. Quota yêu cầu resource fields nhưng app không khai

**Bối cảnh:** Namespace có `requests.cpu` và `limits.memory` quota; app YAML không khai resources.

**Lựa chọn:** Dùng LimitRange defaults nếu chính sách tổ chức cho phép, hoặc yêu cầu khai requests/limits tường minh qua validation/GitOps. Kiểm tra kết quả server-side dry-run và quota budget.

### 15.10. PVC đã Bound không tự co khi policy đổi

**Bối cảnh:** PVC 10Gi đã Bound, admin hạ LimitRange max.storage còn 2Gi.

**Kết luận:** Policy không tự co PVC/PV hay xóa dữ liệu. Những yêu cầu mới và operations được admission kiểm tra theo policy; storage migration/reclaim phải có kế hoạch riêng. Không khẳng định đổi LimitRange là phương pháp giải phóng storage.

### 15.11. Một “default CPU limit” nhỏ làm SLO xấu đi

**Bối cảnh:** API không khai CPU limits; LimitRange tự gắn `100m`. Ứng dụng trước đó có thể burst vài trăm millicores để xử lý peak.

**Hệ quả:** CPU throttling tăng, p95 latency và backlog xấu dù CPU usage dashboard không cao. Cần kiểm tra throttling metrics, request/limit và SLO; chọn policy CPU limit phù hợp kiến trúc.

### 15.12. Pod có init container dùng nhiều tài nguyên

**Bối cảnh:** app container dùng 200m, init container chạy migration cần 1 CPU trong thời gian khởi động.

**Rủi ro:** Với per-container max nhỏ, init container có thể bị admission chặn; với Pod-level max cần xét effective Pod resources và tính không đồng thời giữa init/app. Đừng cộng máy móc tổng init và app khi tính scheduling; dùng Kubernetes semantics theo phiên bản và server dry-run/Events.

### 15.13. HPA tăng replicas khiến namespace hết quota

**Bối cảnh:** HPA maxReplicas=30, mỗi Pod sau LimitRange có CPU request 200m, namespace ResourceQuota `requests.cpu=4`.

```text
30 × 200m = 6000m = 6 CPU requests
6 CPU > quota 4 CPU
```

HPA có thể muốn 30 replicas nhưng Pods mới bị quota từ chối; HPA desired replicas không đồng nghĩa tất cả Pods được tạo/Ready. Cần căn HPA limits, quota và node capacity theo budget.

### 15.14. VPA recommendation cao hơn per-container max

**Bối cảnh:** VPA đề xuất CPU request 800m, LimitRange max.cpu 500m.

**Rủi ro:** VPA update/recreate có thể tạo Pod không được admission chấp nhận, hoặc recommendation không được áp theo policy. Cần đồng bộ VPA minAllowed/maxAllowed với LimitRange và quota, không tăng cluster-wide max tùy tiện.

### 15.15. Policy tự điền resources khiến GitOps drift khó diễn giải

**Bối cảnh:** Pod manifest ở Git không chứa resources, Pod thực có requests/limits từ admission.

**Diễn giải:** Đây có thể là API mutation bình thường, không phải user tự chỉnh Deployment. Khi so source of truth với Pod cuối:

```text
Git Deployment PodTemplate
  → Admission khi Deployment create/update
  → ReplicaSet tạo Pod
  → LimitRanger/admission mutate Pod resources
  → Pod spec được lưu
```

Quản trị GitOps nên phân biệt **server-side defaults/admission mutation** với drift do actor ngoài ý muốn, nhưng vẫn khuyến khích resources tường minh trong manifest production.

## 16. Những ngộ nhận phổ biến

| Ngộ nhận | Thực tế |
| --- | --- |
| “LimitRange là quota tổng của namespace.” | LimitRange đặt defaults/constraints theo Container, Pod hoặc PVC; ResourceQuota quản lý tổng ngân sách. |
| “Giới hạn 500m/container tức namespace không dùng quá 500m.” | Nhiều containers/replicas có thể cộng requests vượt con số đó. |
| “`defaultRequest` bằng `min`.” | Default điền khi thiếu; min là ngưỡng admission validation. |
| “`default` là CPU request mặc định.” | `default` biểu diễn limit mặc định cho container; `defaultRequest` là request mặc định. |
| “Min/max tự sửa resource về ngưỡng hợp lệ.” | Vi phạm thường bị admission từ chối, không được tự clamp đến max/min. |
| “Ratio là limit chia CPU usage thực.” | `maxLimitRequestRatio` so limit với **request được khai/được default**, không phải usage. |
| “Limit không vượt max thì chắc hợp lệ.” | Có thể vi phạm min, ratio, request<=limit, Pod-level bounds, quota hoặc policy khác. |
| “Giảm request không thể có hại vì tiết kiệm CPU.” | Request quá thấp có thể làm scheduler overpack và HPA utilization biến động. |
| “CPU request 500m nghĩa container dùng cố định 0,5 CPU.” | Request là reservation/scheduling signal; usage thay đổi theo tải. |
| “CPU limit 500m là giới hạn toàn Pod.” | Container limit khác Pod-level constraint và tổng các container. |
| “CPU limit nhỏ chỉ giảm chi phí, không ảnh hưởng latency.” | CPU throttling có thể tăng latency và backlog. |
| “Memory vượt limit chỉ bị throttle.” | Memory pressure/limit có thể dẫn tới OOM kill hoặc eviction. |
| “`400m` memory nghĩa 400Mi.” | `m` là milli unit, không phải `Mi`. |
| “PVC max 2Gi đồng nghĩa namespace chỉ có 2Gi storage.” | Đó là per-PVC constraint; tổng storage dùng ResourceQuota. |
| “PVC được admission allow là chắc Bound.” | Còn StorageClass, provisioner, PV, CSI và topology. |
| “Pod được admission allow là chắc schedule.” | Scheduler còn phải tìm node đủ allocatable và phù hợp constraints. |
| “LimitRange mới sẽ cập nhật mọi Pods đang chạy.” | Admission không tự resize Pods cũ. |
| “Hạ max.storage sẽ tự co PVC Bound.” | LimitRange không shrink volume hoặc xóa dữ liệu. |
| “Tôi đặt hai LimitRanges, file tên nhỏ hơn sẽ thắng.” | Default selection giữa nhiều LimitRanges không có thứ tự đáng tin để dựa vào. |
| “ResourceQuota tự điền CPU requests cho Pod.” | ResourceQuota enforce totals; defaults thuộc LimitRanger hoặc cơ chế khác. |
| “Có LimitRange là không cần ResourceQuota.” | Per-object max không ngăn tạo quá nhiều Pods/PVC. |
| “Tăng LimitRange max sẽ sửa lỗi `exceeded quota`.” | Quota tổng là nguồn deny khác. |
| “Pod Pending vì LimitRange sai.” | Nếu Pod đã được tạo, cần xét scheduler/resources khác; admission có thể đã pass. |
| “Kubernetes phải lấy default.cpu của LimitRange cho cả Pod.” | `type: Container` điền theo container; Pod resource tổng là riêng. |
| “Init container luôn cộng vào tổng app containers.” | Effective Pod resources có semantics riêng cho init/native sidecars. |
| “Một LimitRange tạo ở namespace A áp cho namespace B.” | LimitRange là namespaced. |
| “Namespace có LimitRange thì an toàn như sandbox tuyệt đối.” | Còn RBAC, Pod Security, NetworkPolicy, IAM, node/runtime isolation. |
| “Khi HPA scale lạ, chỉ cần chỉnh target.” | Thay CPU request default có thể làm utilization denominator đổi. |
| “VPA recommendation phải thắng mọi giới hạn.” | LimitRange/Quota vẫn có thể chặn Pod update/recreation. |
| “Server dry-run pass là production workload chắc hoạt động.” | Dry-run không chứng minh readiness, CSI binding, capacity hay SLO. |
| “Client dry-run pass là server admission pass.” | Client dry-run không chạy LimitRanger trên API server. |
| “LimitRange trong Git chỉ là metadata nên không cần review.” | Defaults/constraints có thể thay đổi scheduling, HPA và availability. |
| “RBAC cho phép create Pods tức LimitRange phải chấp nhận.” | RBAC và admission là hai lớp độc lập. |
| “Xóa LimitRange là cách nhanh nhất khôi phục cluster.” | Xóa policy có thể bỏ guardrail và ảnh hưởng nhiều workloads; cần owner/approval/rollback. |

## 17. Checklist trước khi áp LimitRange

### 17.1. Policy scope và ownership

- [ ] Đã xác nhận đúng kubeconfig context, cluster và namespace.
- [ ] Namespace có owner, môi trường và loại workload rõ ràng.
- [ ] Không áp sandbox defaults lên namespaces hệ thống/production ngoài phạm vi.
- [ ] Đã liệt kê **tất cả LimitRanges** trong namespace để tránh trùng defaults.
- [ ] Đã liệt kê ResourceQuota và các admission policies khác liên quan.
- [ ] Đã xác nhận quyền tạo/sửa/xóa LimitRange được giới hạn cho người chịu trách nhiệm.
- [ ] Policy được quản lý trong IaC/GitOps với review và rollback plan.
- [ ] Các ngoại lệ resource lớn có quy trình phê duyệt thay vì xóa guardrail.

### 17.2. Kiểm tra Container defaults

- [ ] `defaultRequest.cpu` và `default.cpu` dùng đơn vị millicore chính xác.
- [ ] `defaultRequest.memory` và `default.memory` dùng đơn vị `Mi/Gi` phù hợp.
- [ ] Mọi default nằm trong min/max tương ứng.
- [ ] Request mặc định không vượt limit mặc định.
- [ ] `default / defaultRequest <= maxLimitRequestRatio` cho từng resource có ratio.
- [ ] Defaults không tạo CPU throttling nghiêm trọng theo profile tải.
- [ ] Memory limit có headroom cho heap/native memory và peak usage.
- [ ] HPA CPU utilization vẫn phù hợp với CPU requests thực được tạo.
- [ ] VPA minAllowed/maxAllowed được đồng bộ với LimitRange nếu dùng VPA.
- [ ] Sidecars/init containers được đưa vào bài toán sizing.

### 17.3. Kiểm tra Pod và PVC limits

- [ ] Pod-level min/max phù hợp khả năng node và effective Pod resources.
- [ ] Đã đánh giá initContainers, native sidecars và Pod overhead nếu workload dùng.
- [ ] `PersistentVolumeClaim.min/max.storage` phù hợp sizing/backup/storage growth.
- [ ] PVC bounds không bị nhầm với tổng `requests.storage` quota.
- [ ] Không giả định LimitRange tự cấp StorageClass/PV/CSI hoặc tự giải phóng storage.
- [ ] Đã thử PVC request vừa hợp lệ vừa vượt max bằng server dry-run.
- [ ] Đã xét storage class quotas hoặc topology đặc biệt nếu cluster có.

### 17.4. Quota, capacity và autoscaling

- [ ] ResourceQuota có đủ requests.cpu/memory và limits.cpu/memory cho số Pods tối đa.
- [ ] HPA min/max replicas phù hợp quota và node capacity.
- [ ] Đã phân tích tổng requests khi có nhiều containers và replicas.
- [ ] Node allocatable, taints/affinity, PodDisruptionBudget và Cluster Autoscaler được xem xét.
- [ ] Khi thay defaults, có kế hoạch cho Pod cũ và Pod mới khác resources.
- [ ] Không cho rằng admission allow bảo đảm Pod Ready hoặc PVC Bound.
- [ ] Có telemetry CPU throttling, OOM, working set, scheduling failures và storage usage.
- [ ] Có budget/alerts cho quota exhaustion và chi phí workload.

### 17.5. Tests và troubleshooting

- [ ] Dùng server-side dry-run với Pod thiếu resources để quan sát mutation.
- [ ] Dùng server-side dry-run với CPU/memory vượt min/max để quan sát denial.
- [ ] Dùng test ratio riêng ngay cả khi values không vượt max.
- [ ] Dùng test Pod nhiều containers nếu có Pod-level bounds.
- [ ] Positive test với requests/limits đã khai đủ và hợp lệ.
- [ ] Đọc nguyên văn error admission, không quy mọi `Forbidden` cho LimitRanger.
- [ ] Phân biệt `exceeded quota`, `FailedScheduling`, `OOMKilled`, `FailedMount`.
- [ ] Đọc Pod spec **sau admission**, không chỉ Deployment template.
- [ ] Có rollback và xác nhận policy mới không phá rollout của workload cốt lõi.
- [ ] Không nâng quyền RBAC, tắt admission, xóa ResourceQuota hay xóa namespace không phải của mình để “hoàn thành test”.

## 18. Câu hỏi tự kiểm tra

1. `LimitRange` và `ResourceQuota` khác nhau ở đơn vị kiểm soát nào?
2. `LimitRange` là tài nguyên namespaced hay cluster-scoped?
3. `LimitRange` dùng `apiVersion` và `kind` gì?
4. Ba giá trị `spec.limits[].type` phổ biến là gì?
5. Field nào đặt CPU request mặc định cho một container?
6. Field nào đặt CPU limit mặc định?
7. Nếu container khai đủ request và limit hợp lệ, LimitRange có mặc định thay tất cả thành values ở `default` không?
8. `min` là request mặc định hay ngưỡng tối thiểu để kiểm tra?
9. `maxLimitRequestRatio.cpu=4`, request 100m, limit 500m có hợp lệ theo ratio không?
10. Vì sao limit 500m bằng max 500m vẫn có thể bị từ chối?
11. Memory request 64Mi, limit 512Mi có ratio bao nhiêu?
12. `defaultRequest.cpu=100m` và `default.cpu=200m` tạo ratio bao nhiêu?
13. `defaultRequest.cpu=100m` nhưng `min.cpu=200m` có vấn đề gì?
14. Request CPU 400m và limit CPU 200m có hợp lệ không?
15. `cpu: "500m"` tương đương bao nhiêu CPU?
16. `cpu: "500"` có giống `cpu: "500m"` không?
17. `memory: "400m"` có phải 400Mi không?
18. `LimitRanger` có thể làm những việc gì khi nhận Pod CREATE?
19. Có thể dùng `LimitRange` mà không bật admission plugin `LimitRanger` rồi mặc định nó đang enforce không?
20. Tại sao Pod mới có thể nhận requests khác Pod đã chạy sau khi policy thay đổi?
21. Sửa LimitRange có tự cập nhật resources của Pod cũ không?
22. `type: Container` và `type: Pod` khác nhau như thế nào?
23. Với ba app containers 400m, tổng CPU request là bao nhiêu?
24. Nếu Pod.max.cpu là 1 CPU, ba app containers 400m có vượt không?
25. Tại sao không cộng init containers và app containers máy móc để tính effective Pod requests?
26. Một PVC request 3Gi với PVC max.storage 2Gi có được accept theo constraint này không?
27. Nếu PVC 1Gi được accept, điều đó có chứng minh PVC đã Bound không?
28. `ResourceQuota.requests.storage` kiểm soát gì khác với `LimitRange` PVC max?
29. Nếu namespace có quota tối đa 5 PVC, từng PVC đều trong limit thì PVC thứ sáu có thể bị từ chối không?
30. Một Pod có request CPU 100m nhưng namespace hết quota CPU có được tạo không?
31. Vì sao mỗi container dưới 500m không có nghĩa tổng namespace dưới 500m?
32. HPA CPU `averageUtilization` dùng CPU usage chia cho giá trị nào?
33. CPU usage 80m, request từ 100m tăng lên 200m thì utilization từ bao nhiêu sang bao nhiêu?
34. Nếu VPA đề xuất request 900m trong khi LimitRange max.cpu=500m, rủi ro gì?
35. Nếu CPU limit mặc định quá thấp, ứng dụng có thể gặp triệu chứng nào?
36. Nếu memory limit mặc định quá thấp, container có thể bị gì?
37. LimitRange defaultRequest/limit khác nhau có thể tạo QoS class gì với Pod đơn giản?
38. Nhiều LimitRanges cùng default CPU có được đảm bảo một policy luôn thắng theo tên không?
39. Những điều gì cần kiểm tra khi defaults của Pod không như Git manifest?
40. Client dry-run và server dry-run khác nhau ra sao khi kiểm tra LimitRange?
41. Server-side dry-run Pod không khai resources có thể chứng minh điều gì?
42. Vì sao server dry-run Pod hợp lệ không chứng minh scheduler có node?
43. Nếu Deployment apply thành công nhưng ReplicaSet `FailedCreate`, kiểm tra ở đâu?
44. `FailedScheduling: Insufficient cpu` là lỗi admission hay scheduler?
45. `exceeded quota` có nhất thiết là lỗi `maxLimitRequestRatio` không?
46. LimitRange PVC max thay đổi có tự shrink PVC đã Bound không?
47. Một developer có quyền sửa LimitRange có thể tác động rollout team khác thế nào?
48. Những nhóm workloads nào không nên copy một LimitRange sandbox nguyên xi?
49. Vì sao quan sát `kubectl top` và SLO vẫn cần thiết dù mọi object hợp lệ?
50. Khi muốn tăng max cho một ứng dụng lớn, cần review thêm quota/node capacity/chi phí nào?

**Gợi ý trả lời:** (1) per-object so với tổng namespace; (2) namespaced; (3) `v1`/`LimitRange`; (4) Container/Pod/PersistentVolumeClaim; (5) `defaultRequest.cpu`; (6) `default.cpu`; (7) không, giữ explicit fields và validate; (8) ngưỡng; (9) không, ratio 5; (10) ratio vượt 4; (11) 8; (12) 2; (13) default request thấp hơn min, dễ bị deny; (14) không; (15) 0,5 CPU; (16) không, 500 CPU khác 0,5 CPU; (17) không; (18) điền defaults và kiểm tra min/max/ratio; (19) không, phải xác minh thực tế; (20) policy áp lúc Pod mới được tạo; (21) không; (22) per-container so với tổng/effective Pod; (23) 1,2 CPU; (24) có; (25) init có semantics tài nguyên theo lifecycle; (26) không; (27) không; (28) tổng storage requested; (29) có; (30) có thể bị quota deny; (31) tổng nhiều containers/replicas; (32) CPU request; (33) 80% xuống 40%; (34) VPA-created Pod có thể bị admission deny; (35) CPU throttling/latency; (36) OOMKilled; (37) thường Burstable khi requests khác limits; (38) không; (39) LimitRanger, multiple LimitRanges, mutating webhooks, Pod spec và thời điểm tạo; (40) client không chạy API admission, server có; (41) resource defaults được admission thêm; (42) scheduler/node là giai đoạn khác; (43) `describe replicaset` và Events; (44) scheduler; (45) không, ResourceQuota khác LimitRange; (46) không; (47) có thể làm Pod mới bị deny hoặc thay requests/limits mặc định; (48) control plane/CSI/CNI/monitoring và ứng dụng production có nhu cầu khác; (49) admission hợp lệ không đảm bảo hiệu năng; (50) quota tổng, allocatable/node autoscaler, budget, IAM/owner approval nếu liên quan.

## Tổng kết

**`LimitRange` là cơ chế admission bảo vệ tính hợp lý của requests/limits theo từng đối tượng trong một namespace.** Với `type: Container`, nó có thể điền **`defaultRequest`** và **`default`** khi thiếu; với `Container`/`Pod`, nó giới hạn tài nguyên theo `min`/`max` và những constraints phù hợp; với `PersistentVolumeClaim`, nó có thể giới hạn **kích thước storage của một PVC**. `maxLimitRequestRatio` đặt tỷ lệ limit/request tối đa, nên một container **không vượt max** vẫn có thể bị từ chối nếu request quá thấp so với limit.

**LimitRange khác ResourceQuota.** LimitRange kiểm soát mức khai báo **per-container/per-Pod/per-PVC**; ResourceQuota kiểm soát **tổng** requests/limits, số Pods/PVC và storage requested của namespace. Defaults do LimitRanger thêm ảnh hưởng scheduler, QoS, HPA/VPA và quota accounting, nhưng **không tự thay đổi Pod/PVC cũ**. Nếu có nhiều LimitRanges cùng đặt defaults, thứ tự lựa chọn không phải hợp đồng đáng tin để ứng dụng dựa vào.

Thực hành an toàn là **đọc đúng CPU/memory units → thiết kế defaults nhất quán với min/max/ratio → kiểm tra ResourceQuota và node capacity → quan sát bằng server-side dry-run → rollout namespace canary qua GitOps → theo dõi FailedCreate, Pending, CPU throttling, OOM và PVC binding**. Khi gặp lỗi, hãy xác định rõ yêu cầu bị **LimitRanger deny**, bị **ResourceQuota từ chối**, hay đã tạo object nhưng **scheduler/CSI/kubelet** chưa xử lý xong. Sự phân biệt ấy giúp áp chính sách tài nguyên có kiểm soát mà không làm mất tính sẵn sàng của workload.




