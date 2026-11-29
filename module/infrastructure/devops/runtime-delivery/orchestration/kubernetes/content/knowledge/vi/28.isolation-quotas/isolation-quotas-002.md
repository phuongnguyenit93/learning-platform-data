# ResourceQuota giới hạn tổng tài nguyên và số lượng đối tượng trong namespace

Một Kubernetes cluster thường phục vụ nhiều ứng dụng, nhóm phát triển và môi trường cùng lúc. Nếu không có hạn mức, một nhóm có thể vô tình tạo hàng trăm Pod, khai báo quá nhiều CPU/memory, yêu cầu PVC dung lượng rất lớn hoặc sinh ra hàng nghìn Secret/ConfigMap. Sự việc có thể làm cạn tài nguyên hạ tầng, tăng chi phí hoặc khiến những nhóm khác không thể phát hành workload.

**`ResourceQuota`** là một tài nguyên **có namespace** cho phép quản trị viên đặt giới hạn về **tổng lượng tài nguyên được khai báo/tiêu thụ theo quy tắc quota** và **số lượng một số loại đối tượng API** trong namespace. Nó không chỉ giới hạn từng Pod, mà còn kiểm tra phần cộng dồn của nhiều Pod, PVC hay object đang thuộc namespace ấy. Nếu một yêu cầu tạo/cập nhật đối tượng làm vượt hạn mức, **admission có thể từ chối yêu cầu** trước khi thay đổi được ghi vào API.

Ví dụ: namespace `team-orders` có quota `requests.cpu: "2"`. Ba Pod đang chiếm tổng CPU request 1,8 core. Một Pod mới yêu cầu 500m CPU sẽ làm tổng tăng thành 2,3 core, vượt hạn mức 2 core nên yêu cầu tạo Pod có thể bị từ chối. Điều này **không đồng nghĩa node đang sử dụng 1,8 core CPU thực**, và cũng không đảm bảo namespace có sẵn 2 core CPU vật lý để chạy tất cả Pod.

Bài học thuộc chương **Cách ly và hạn mức** trong mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Mục tiêu của mô-đun là nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo nguyên tắc **trạng thái mong muốn và vận hành an toàn**. Vì vậy bài này liên hệ quota với việc tạo Pod từ Deployment/Job, HPA, PersistentVolumeClaim, admission, phân quyền và khả năng phục hồi của hệ thống.

**Sau bài học, bạn có thể:**

- Giải thích `ResourceQuota.spec.hard`, `status.hard` và `status.used`; hiểu cách quota được theo dõi theo namespace.
- Phân biệt hạn mức **requests/limits của CPU, memory, ephemeral storage**, hạn mức **storage/PVC** và hạn mức **số lượng đối tượng**.
- Hiểu khác biệt quan trọng giữa `pods` và `count/pods`, giữa `requests.storage` và dung lượng dữ liệu thực, giữa quota và khả năng còn trống của node.
- Đọc và thiết kế manifest ResourceQuota theo nhu cầu môi trường, tránh nhầm CPU `m`, memory `Mi/Gi` và object count.
- Biết vai trò của `LimitRange`, default requests/limits, `ResourceQuota` scopes và `scopeSelector`.
- Giải thích vì sao một Deployment tồn tại nhưng Pod mới bị `FailedCreate` khi hết quota; HPA/Job/CronJob/PVC có thể gặp tình huống tương tự.
- Thực hành trong namespace sandbox: xem `used/hard`, tạo một Deployment nhỏ, kiểm tra request vượt CPU quota và object-count quota bằng **server-side dry-run**.
- Chẩn đoán lỗi quota mà không tự nâng `hard`, xóa dữ liệu của người khác hoặc nhầm lỗi quota với lỗi scheduler, RBAC hay LimitRange.

## 1. ResourceQuota giải quyết vấn đề gì?

Kubernetes dùng nhiều tầng để kiểm soát workload:

```mermaid
flowchart TD
    DEV["Developer / GitOps / controller"] --> API["Kubernetes API server"]
    API --> AUTH["Authentication + RBAC authorization"]
    AUTH --> MUT["Mutation/defaulting, ví dụ LimitRange"]
    MUT --> QUOTA{"ResourceQuota admission"}
    QUOTA -- "Vượt quota" --> REJECT["Từ chối CREATE / UPDATE thích hợp"]
    QUOTA -- "Trong quota" --> STORE["Lưu object / thay đổi mong muốn"]
    STORE --> CTRL["Deployment / StatefulSet / Job controllers"]
    CTRL --> POD["Tạo và quản lý Pod"]
    POD --> SCHED["Scheduler tìm node đủ requests"]
    SCHED --> KUBE["Kubelet thực thi cgroups, runtime, volumes"]
```

Sơ đồ mang tính khái niệm: các admission plugins, validation và controller có chi tiết thứ tự riêng theo loại request/phiên bản. Điều cần nhớ là **quota kiểm soát những yêu cầu API đủ điều kiện**, còn scheduler/kubelet xử lý việc đặt và chạy Pod sau đó.

### 1.1. Trọng tâm là *ngân sách chung* của namespace

Giả sử ba ứng dụng cùng namespace:

| Workload | Số Pod | CPU request mỗi Pod | Tổng CPU request |
| --- | ---: | ---: | ---: |
| `orders-api` | 3 | 200m | 600m |
| `orders-worker` | 2 | 300m | 600m |
| `orders-cron` đang chạy | 1 | 100m | 100m |
| **Tổng** | **6** | — | **1.300m** |

Nếu quota `requests.cpu: "1500m"`, namespace còn khoảng **200m CPU request budget** theo ví dụ, trước khi xét Pod khác và các quota scope. Không ứng dụng nào được cấp một phần ngân sách cố định chỉ vì tên Deployment của nó; quota này áp lên **tổng tài nguyên thuộc namespace**.

### 1.2. ResourceQuota không phải bộ lập lịch CPU

**Quota** xét tổng requests/limits đã khai báo và tài nguyên/object được tính theo quy tắc admission.

**Scheduler** xem Pod có thể đặt trên node nào, dựa trên requests, node allocatable, taints/affinity/topology và các điều kiện liên quan.

**Kubelet/container runtime** áp giới hạn và theo dõi mức sử dụng runtime.

```text
Quota còn:              có thể được phép tạo Pod
Node không đủ chỗ:      Pod vẫn Pending/Unschedulable
Node còn nhiều CPU:     Pod vẫn bị từ chối nếu namespace vượt quota
CPU usage thực thấp:    không tự làm tăng quota requests.cpu
```

Hệ quả: **quota không đảm bảo cluster capacity**, không dự trữ node riêng cho tenant và không tự phân bổ CPU thực giữa các namespace.

### 1.3. ResourceQuota không phải công cụ cách ly mọi lớp

| Vấn đề | Công cụ chính |
| --- | --- |
| Tổng CPU/memory request/limit của namespace | ResourceQuota |
| Số Pod/PVC/Service/Secret/Deployment trong namespace | ResourceQuota theo resource được hỗ trợ |
| Min/max/default resources của từng container/Pod | LimitRange và admission tương ứng |
| Phân quyền ai tạo/sửa/xóa object | RBAC/authorization |
| Pod có được privileged, hostPath hoặc host namespace không | Pod Security Admission và validating policy |
| Pod nào được kết nối mạng tới đâu | NetworkPolicy/CNI và egress controls |
| Pod chạy node nào | Scheduler, node labels, taints/tolerations, affinity |
| Hạn CPU/memory thực tại runtime | Cgroups/kubelet/container runtime |
| SLO, backlog, replica theo metric | HPA và ứng dụng |
| Công bằng lưu lượng API request | API Priority and Fairness, không phải ResourceQuota |

**Một namespace có ResourceQuota chưa phải một sandbox bảo mật đầy đủ.** Cần áp dụng các lớp trên tùy mô hình multi-tenant.

## 2. Cấu trúc `ResourceQuota` và các trường quan trọng

Một manifest dễ đọc:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: team-orders
spec:
  hard:
    requests.cpu: "2"
    requests.memory: 4Gi
    limits.cpu: "4"
    limits.memory: 8Gi
    requests.ephemeral-storage: 10Gi
    limits.ephemeral-storage: 20Gi
    requests.storage: 50Gi
    persistentvolumeclaims: "10"
    pods: "20"
    count/deployments.apps: "8"
    count/configmaps: "30"
    count/secrets: "20"
```

Đây là **ví dụ thiết kế**, không phải thông số cần áp dụng cho mọi nhóm. Các giá trị giả định về ngân sách, không phản ánh capacity thực tế của cluster.

### 2.1. `spec.hard` là ngân sách tối đa được khai báo

`spec.hard` là một map `resourceName: quantity`. Các nhóm resource khác nhau dùng đơn vị khác nhau:

- `requests.cpu`, `limits.cpu`: số core CPU, có thể dùng millicore như `500m`.
- `requests.memory`, `limits.memory`: byte, thông thường `Mi`/`Gi`.
- `requests.ephemeral-storage`, `limits.ephemeral-storage`: số byte lưu trữ tạm theo resource model.
- `requests.storage`: tổng dung lượng **được yêu cầu bởi PVC** phù hợp.
- `pods`, `count/deployments.apps`, `count/secrets`: số lượng object/Pod thuộc phạm vi quota, là số nguyên.

CPU `"2"` nghĩa là **2 CPU cores** theo đơn vị Kubernetes; `"2000m"` tương đương. `4Gi` khác `4G`: hậu tố nhị phân `Gi = 2^30 bytes`, hậu tố thập phân `G = 10^9 bytes`.

### 2.2. `status.hard` và `status.used`

Sau khi ResourceQuota được xử lý, API server/controller trình bày trạng thái:

```yaml
# Ví dụ status minh họa, KHÔNG phải kết quả một cluster đã kiểm tra.
status:
  hard:
    requests.cpu: "2"
    requests.memory: 4Gi
    pods: "20"
  used:
    requests.cpu: 1300m
    requests.memory: 1792Mi
    pods: "6"
```

Ý nghĩa:

| Trường | Trả lời |
| --- | --- |
| `spec.hard` | Quản trị viên yêu cầu giới hạn gì? |
| `status.hard` | Hạn mức đang được hệ thống báo theo trạng thái quota |
| `status.used` | Bao nhiêu ngân sách đang được tính vào quota? |
| `hard - used` | Phần còn lại **theo resource và trạng thái quan sát**, không tự bảo đảm đủ node |

Đối với `requests.cpu` trong ví dụ: `2000m - 1300m = 700m`. Một Pod cần `800m` có thể vượt quota dù node có capacity. Một Pod cần `500m` có thể qua quota nhưng vẫn Pending do scheduler.

### 2.3. Không sửa `status.used` bằng tay

`status` được quản lý bởi Kubernetes. Nếu thấy giá trị không khớp với dự đoán, hãy kiểm tra object đang tồn tại, những Pod chưa kết thúc, PVC, admission updates và trạng thái controller.

**Không patch `status.used` để “giải phóng tài nguyên”.** Cần làm rõ nguyên nhân tồn đọng và thay đổi workload/object theo quy trình; quota bookkeeping sẽ được hệ thống cập nhật.

### 2.4. Một namespace có thể có nhiều ResourceQuota

Ví dụ có:

- `compute-budget` giới hạn `requests.cpu` và `requests.memory`.
- `object-budget` giới hạn `count/secrets` và `count/configmaps`.
- `storage-budget` giới hạn `requests.storage`/`persistentvolumeclaims`.

Các quota này được **đánh giá độc lập theo phạm vi chúng áp dụng**, không phải “ba quota 2 CPU sẽ cộng thành 6 CPU”. Nếu nhiều quota đồng thời giới hạn cùng tài nguyên và request match tất cả, request phải thỏa **các giới hạn tương ứng**.

**Đừng tạo quota trùng lặp chỉ để tăng capacity**; nó có thể khiến kết quả khó giải thích hơn.

## 3. Giới hạn tổng CPU và memory: requests khác limits

Đối với Pod, Kubernetes phân biệt:

- **`requests`**: lượng tài nguyên được khai báo cho scheduling và tính toán tài nguyên theo resource model.
- **`limits`**: giới hạn runtime mà container chịu theo cgroup/runtime; CPU có thể bị throttling, memory có thể dẫn đến OOM khi vượt giới hạn áp dụng.

ResourceQuota có thể áp ngân sách riêng cho tổng **requests** và **limits**.

### 3.1. Ví dụ kiểm tra tổng `requests.cpu`

Quota:

```yaml
spec:
  hard:
    requests.cpu: "1000m"
    limits.cpu: "2000m"
```

Hai Pod đã chạy:

| Pod | CPU request | CPU limit |
| --- | ---: | ---: |
| A | 300m | 600m |
| B | 400m | 800m |
| **Tổng used** | **700m** | **1.400m** |

Một Pod C khai báo `requests.cpu: 400m` và `limits.cpu: 700m` sẽ làm tổng:

```text
requests.cpu: 700m + 400m = 1100m > 1000m
limits.cpu:  1400m + 700m = 2100m > 2000m
```

Yêu cầu Pod C có thể bị từ chối vì **vượt cả hai hard limits**, trước khi scheduler quyết định node nào phù hợp.

### 3.2. CPU actual usage không giải phóng quota request

Nếu Pod A chỉ đang sử dụng 5m CPU thực tế, `requests.cpu` của Pod A vẫn được tính theo **request khai báo** trong quota. Kubernetes không tự giảm `status.used.requests.cpu` xuống 5m vì Pod nhàn rỗi.

Điều đó có chủ đích: quota đặt **ngân sách cam kết/khai báo**, tránh tenant khai báo vô hạn rồi trông chờ việc “trong lúc này CPU thực vẫn thấp”.

Để đánh giá đúng requests, dùng metrics CPU thực và biểu đồ sử dụng nhiều ngày; thay đổi requests cần test, review hiệu năng, không giảm bừa để vượt quota.

### 3.3. Memory quota không bảo đảm tránh OOM

Quota:

```yaml
hard:
  requests.memory: 2Gi
  limits.memory: 4Gi
```

giới hạn tổng requests và limits của các Pod match quota. Nó **không** bảo đảm app trong giới hạn memory luôn không OOM, vì runtime memory pressure, memory limit từng container, kernel/eviction và hành vi ứng dụng còn tác động.

Đồng thời, một Pod đặt request thấp quá mức nhu cầu có thể **qua quota** nhưng khiến scheduler xếp dày và tăng rủi ro eviction/latency khi node bị áp lực.

### 3.4. Tại sao thiếu requests/limits có thể bị từ chối?

Nếu namespace đặt quota cho `requests.cpu`/`limits.cpu` hoặc memory và Pod không khai báo phần tương ứng, ResourceQuota admission thường yêu cầu các **giá trị tài nguyên cần thiết có mặt** để tính ngân sách.

Ví dụ Pod:

```yaml
resources: {}
```

có thể không qua admission trong namespace đang giới hạn CPU/memory. Trong một số trường hợp, **`LimitRange` đã cấu hình default requests/limits** sẽ bổ sung giá trị phù hợp trước khi quota được đánh giá.

Vì vậy khi gặp thông báo kiểu “must specify requests.cpu / limits.memory”, đừng tăng quota hard. Cần **khai báo requests/limits đúng** hoặc thiết kế LimitRange defaults có chủ đích.

### 3.5. Có `limits` nhưng không có `requests`: chú ý defaulting

Trong những tình huống Kubernetes áp dụng defaulting, nếu container khai báo limit mà bỏ request tương ứng, request có thể được **mặc định bằng limit** nếu không có cơ chế khác đã đặt request.

Ví dụ:

```yaml
resources:
  limits:
    cpu: 500m
    memory: 256Mi
```

Pod có thể được tính requests lớn hơn dự kiến nếu không tường minh đặt requests, làm quota `requests.cpu`/`requests.memory` hết nhanh. **Không giả định missing request được tính là 0**.

Nên khai báo requests/limits rõ, phù hợp đo tải và policy môi trường.

### 3.6. Những trường ít gặp cần nhận biết

Tùy khả năng cluster, quota còn hỗ trợ các nhóm tài nguyên như:

- `requests.ephemeral-storage`, `limits.ephemeral-storage`.
- Huge pages theo page size như `hugepages-2Mi`.
- Extended resources như GPU, thường được quota bằng resource key dạng `requests.nvidia.com/gpu` khi thiết bị đó được cluster công bố.

Không sao chép tài nguyên GPU/huge pages vào YAML nếu cluster không có resource tương ứng; trước hết xem API/hạ tầng và quy tắc quota của phiên bản đang dùng.

## 4. Quota số Pod và object count — không giống nhau

ResourceQuota còn giới hạn **số lượng** Pod và object trong namespace. Đây là cách ngăn lạm dụng API object/etcd, giảm bùng nổ tài nguyên khi một pipeline hoặc controller bị lỗi.

### 4.1. `pods` giới hạn Pod ở trạng thái chưa kết thúc

```yaml
spec:
  hard:
    pods: "10"
```

Theo quota `pods` thông thường, Kubernetes tính số Pod trong namespace **chưa ở trạng thái kết thúc (non-terminal)**. Pod ở phase `Succeeded` hoặc `Failed` được coi là terminal, nên không tiếp tục chiếm quota `pods` theo ngữ nghĩa này; Pod ở `Pending`, `Running` hoặc trạng thái chưa kết thúc vẫn có thể chiếm quota.

**Pod Pending vẫn chiếm chỗ quota** dù chưa được schedule/chạy. Điều này khác với việc tính CPU usage thực.

### 4.2. `count/pods` là quota số object Pod

```yaml
spec:
  hard:
    count/pods: "15"
```

`count/pods` là **object count quota**, khác `pods`. Nó tính số **Pod API objects** phù hợp, kể cả Pod terminal vẫn còn tồn tại, theo cơ chế count quota của cluster.

| Loại | Đơn vị chính | Pod `Succeeded` còn tồn tại có thể chiếm? |
| --- | --- | --- |
| `pods` | Non-terminal Pod | **Không** theo semantics pods quota |
| `count/pods` | Pod API object | **Có** khi object chưa bị xóa |

**Kết luận vận hành:** namespace có nhiều Job đã hoàn thành nhưng chưa dọn Pod có thể còn ngân sách `pods`, trong khi quota `count/pods` đã đầy.

### 4.3. Object count theo loại API

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: objects-budget
  namespace: team-orders
spec:
  hard:
    count/deployments.apps: "10"
    count/statefulsets.apps: "3"
    count/jobs.batch: "20"
    count/cronjobs.batch: "5"
    count/configmaps: "50"
    count/secrets: "30"
    count/services: "20"
    count/persistentvolumeclaims: "10"
```

ResourceQuota có thể giới hạn nhiều loại namespaced API objects bằng key `count/<resource>[.<group>]` khi resource được hỗ trợ.

**Hãy dùng tên API resource dạng plural đúng**. `count/deployment.apps` (số ít) không phải cách viết tương đương `count/deployments.apps`. Trước khi chọn object-count quota cho CRD, cần xác minh resource đó được API server hỗ trợ cho count quota và quy tắc của nền tảng.

### 4.4. Object count không liên quan trực tiếp số container

Một Deployment object có `replicas: 15` vẫn chỉ là **một đối tượng Deployment** trong `count/deployments.apps`. Nhưng nó có thể dẫn tới ReplicaSet và 15 Pod:

```text
count/deployments.apps: +1
count/replicasets.apps:  +1 hoặc thêm khi rollout
pods:                    +15 non-terminal Pods nếu được tạo
requests.cpu:            +15 × CPU request mỗi Pod
```

Vì vậy giới hạn `count/deployments.apps: 3` **không thay thế** quota `pods` hoặc `requests.cpu`. Đây là các ngân sách độc lập.

### 4.5. Đối tượng đã xóa nhưng finalizer chưa hoàn tất

Một object có `deletionTimestamp` nhưng bị finalizer giữ lại có thể vẫn tồn tại trong API và tiếp tục chiếm object-count quota cho đến khi bị xóa thực tế. Khi thấy `used` không giảm:

- Kiểm tra object còn tồn tại và finalizers.
- Xác định controller sở hữu finalizer đã hoạt động chưa.
- Không xóa finalizer tùy tiện nếu có nguy cơ để lại hạ tầng/volume/cloud resource mồ côi.

### 4.6. Hạn mức Service type đặc thù

Kubernetes cũng hỗ trợ các quota kiểu cũ/đặc thù như:

```yaml
hard:
  services: "20"
  services.loadbalancers: "2"
  services.nodeports: "4"
```

Những quota này hữu ích để kiểm soát nhu cầu tạo LoadBalancer/NodePort, nhưng không bảo đảm chi phí hoặc số địa chỉ IP thực ngoài cluster sẽ đúng tuyệt đối; hành vi provider và provisioning controller còn ảnh hưởng.

## 5. Storage quota: PVC request khác dung lượng đã ghi

### 5.1. `requests.storage` giới hạn tổng dung lượng PVC được yêu cầu

```yaml
spec:
  hard:
    requests.storage: 100Gi
    persistentvolumeclaims: "10"
```

Ví dụ namespace đang có:

| PVC | Requested storage |
| --- | ---: |
| `db-data` | 40Gi |
| `uploads` | 25Gi |
| `reports` | 10Gi |
| **Tổng quota used** | **75Gi** |

Nếu ứng dụng xin PVC mới 30Gi, tổng yêu cầu 105Gi sẽ vượt quota `requests.storage: 100Gi` và request PVC có thể bị từ chối.

**Quota tính dung lượng yêu cầu**, không đo tổng số byte dữ liệu thật đang được ghi trong filesystem. PVC 40Gi mới chỉ chứa 1Gi dữ liệu vẫn thường tính **40Gi** vào requests.storage.

### 5.2. Số PVC cũng là ngân sách

`persistentvolumeclaims: "10"` giới hạn số PVC theo cơ chế quota legacy; `count/persistentvolumeclaims` là dạng object-count quota tổng quát nếu cluster hỗ trợ. Không cần cấu hình cả hai trùng lặp khi chưa có lý do vận hành rõ ràng.

PVC `Pending` thường vẫn là object trong namespace, vẫn có request dung lượng; đừng nghĩ PVC chưa bind PV sẽ không ảnh hưởng quota.

### 5.3. Giới hạn theo StorageClass

Một namespace dùng cả storage nhanh và storage tiết kiệm có thể muốn ngân sách riêng theo StorageClass:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: fast-storage-budget
  namespace: team-orders
spec:
  hard:
    fast-ssd.storageclass.storage.k8s.io/requests.storage: 20Gi
    fast-ssd.storageclass.storage.k8s.io/persistentvolumeclaims: "4"
```

**`fast-ssd` là tên StorageClass minh họa**: phải thay bằng StorageClass thật do nền tảng cung cấp. Những key dạng `<storage-class>.storageclass.storage.k8s.io/requests.storage` chỉ áp dụng theo class phù hợp; một quota `requests.storage` chung có thể đồng thời áp vào mọi PVC match.

### 5.4. Quota storage không đồng nghĩa storage đã provision thành công

Một PVC 5Gi có thể qua quota nhưng vẫn Pending do:

- StorageClass không tồn tại hoặc không có default.
- CSI provisioner lỗi/không có capacity.
- Binding mode `WaitForFirstConsumer` cần Pod được schedule trước.
- Topology/zone/node affinity không phù hợp.
- RBAC/quyền của CSI controller hoặc giới hạn cloud provider.

Ngược lại, PV/StorageClass có capacity không có nghĩa namespace được bỏ qua ResourceQuota.

### 5.5. Mở rộng PVC cũng cần tính quota

Khi tăng `spec.resources.requests.storage` của PVC từ 10Gi lên 30Gi, admission có thể xem **phần yêu cầu tăng thêm** so với ngân sách namespace. Thao tác có thể bị từ chối nếu tổng requests.storage vượt hard, ngay cả khi StorageClass/CSI hỗ trợ volume expansion.

Không giảm `requests.storage` trong YAML và giả định PVC filesystem sẽ thu nhỏ: resize/shrink semantics phụ thuộc Kubernetes/storage driver, và giảm kích thước volume không phải đường giải phóng quota an toàn.

### 5.6. Ephemeral storage là tài nguyên khác PVC

`requests.ephemeral-storage` và `limits.ephemeral-storage` của Pod/containers liên quan đến local ephemeral storage do kubelet quản lý, như writable layers, logs và `emptyDir` thuộc phạm vi tính toán phù hợp. Chúng **không đồng nghĩa** `requests.storage` của PersistentVolumeClaim.

Với ứng dụng ghi nhiều file tạm:

- Khai báo resources ephemeral-storage phù hợp.
- Cấu hình `emptyDir.sizeLimit` khi cần giới hạn volume cụ thể.
- Theo dõi node disk pressure và eviction.
- Đừng dùng hostPath để né quota storage nếu dữ liệu cần persistence.

**ResourceQuota không thay thế giám sát thực tế dung lượng ổ đĩa node hoặc backend storage.**

## 6. Cơ chế quota admission: yêu cầu nào bị kiểm tra?

ResourceQuota được tích hợp vào đường xử lý admission của API server. Khi yêu cầu CREATE/UPDATE phù hợp được xử lý, Kubernetes kiểm tra hạn mức có được khai báo và namespace có đủ ngân sách theo resource/đối tượng được tính hay không.

### 6.1. Dòng xử lý một Pod mới

```text
Client/ReplicaSet gửi CREATE Pod
       ↓
Authentication và authorization
       ↓
Mutation/defaulting phù hợp:
requests/limits, ServiceAccount, admission khác
       ↓
ResourceQuota admission kiểm tra:
pods used + 1 <= hard?
requests.cpu used + request mới <= hard?
limits.memory used + limit mới <= hard?
       ↓
Không đủ quota → request CREATE bị từ chối
Đủ quota      → tiếp tục admission/validation/storage
       ↓
Pod tồn tại; scheduler và kubelet xử lý tiếp
```

Đây là mô hình khái niệm. **Không dựa vào thứ tự chi tiết trong sơ đồ để giải thích mọi webhook mutation hoặc version**. Quan trọng là object được dùng cho kiểm tra quota có các resource values sau các bước defaulting thích hợp.

### 6.2. `Quota exceeded` thường là lỗi API admission

Ví dụ thông điệp có thể gặp:

```text
Error from server (Forbidden):
pods "over-budget" is forbidden:
exceeded quota: team-budget,
requested: requests.cpu=600m,
used: requests.cpu=100m,
limited: requests.cpu=500m
```

Đây là **ví dụ thông điệp**, không phải output thực của lab. Nội dung lỗi có thể thay đổi theo API version, resource và cách hệ thống trình bày.

Đừng thấy chữ `Forbidden` rồi mặc định là thiếu RoleBinding. Cần đọc cụm **`exceeded quota`**, `requested`, `used` và `limited`.

### 6.3. Quota kiểm tra khi UPDATE phù hợp

Những trường hợp thường cần tính lại:

- Tăng CPU/memory requests hoặc limits trong Pod template tạo Pod mới.
- Tạo thêm Pod qua scale-out.
- Tạo hoặc mở rộng PVC.
- Tạo thêm Service/Secret/ConfigMap/Deployment/Job thuộc object-count quota.
- Thay thuộc tính Pod làm nó chuyển vào/ra một quota scope khi được phép.

Không phải mọi UPDATE của một Deployment đều làm phát sinh kiểm tra quota Pod ngay lập tức. Ví dụ sửa `Deployment.spec.replicas` thành 10 có thể được lưu, rồi **ReplicaSet CREATE Pod mới bị quota từ chối**. Cần đọc Events của controller, không chỉ success của lệnh scale.

### 6.4. Khi nào quota used giảm?

Tùy loại quota:

- Xóa Pod non-terminal thành công có thể giải phóng ngân sách `pods` và CPU/memory requests/limits sau khi quota accounting cập nhật.
- Pod chuyển phase terminal thường không còn thuộc non-terminal `pods` quota; object Pod còn tồn tại vẫn ảnh hưởng `count/pods`.
- Xóa ConfigMap/Secret/PVC thực sự có thể giải phóng object count/requests storage tương ứng khi các quy tắc áp dụng và bookkeeping hội tụ.
- Deployment xóa không tự giải phóng ngay mọi khoản quota nếu Pod/PVC do controller khác giữ hoặc finalizers vẫn tồn tại.

**Quota status có thể có độ trễ quan sát.** Cần kiểm tra object còn tồn tại, namespace events và chờ controller/cache cập nhật trước khi kết luận Kubernetes tính sai.

### 6.5. API request rate không phải ResourceQuota

`ResourceQuota` giới hạn **tài nguyên/object tồn tại**, không trực tiếp đặt “tối đa 50 request API/giây” cho user.

Nếu ứng dụng liên tục gửi request tạo/xóa hợp lệ nhưng không vượt object count tại một thời điểm, ResourceQuota không thay thế **API Priority and Fairness**, audit và rate limiting dành cho control plane.

## 7. ResourceQuota và LimitRange bổ sung cho nhau

### 7.1. So sánh phạm vi

| Cơ chế | Phạm vi chính | Ví dụ |
| --- | --- | --- |
| **ResourceQuota** | Tổng ngân sách trong namespace | Tổng requests.cpu không vượt 2 core, tối đa 10 PVC |
| **LimitRange** | Giới hạn/default trên một container, Pod hoặc PVC tùy loại hỗ trợ | Container tối đa 500m CPU, default request 100m |
| **Scheduler** | Node placement dựa trên requests | Pod 100m có thể xếp vào node còn allocatable phù hợp |
| **Runtime** | Resource usage từng container | CPU throttling khi vượt CPU limit |

Quota và LimitRange **không cùng một định nghĩa hard**. Một container có limit 500m và 20 replica vẫn có thể đòi tổng 10 core limit, phải được kiểm soát bằng namespace quota nếu không muốn vượt ngân sách.

### 7.2. Ví dụ LimitRange cấp mặc định

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: sensible-defaults
  namespace: team-orders
spec:
  limits:
    - type: Container
      default:
        cpu: 300m
        memory: 256Mi
      defaultRequest:
        cpu: 100m
        memory: 64Mi
      min:
        cpu: 20m
        memory: 16Mi
      max:
        cpu: "1"
        memory: 1Gi
```

Đây là **mẫu chính sách** cần review trước production. Với một Pod không khai báo resource values, LimitRange có thể bổ sung default phù hợp, để ResourceQuota tính ngân sách chính xác.

**Không coi defaults là đúng cho mọi ứng dụng**. Một batch Job dùng 20m CPU khác với web server cần 500m/giới hạn latency nghiêm ngặt. Với workload production nên khai báo requests/limits rõ ràng và đo thực tế.

### 7.3. Tại sao default quá cao làm hết quota nhanh?

Giả sử quota `requests.cpu: "2"`, LimitRange đặt default request CPU `500m` mỗi container. Chỉ cần 4 container không khai báo request là tổng CPU request đã bằng 2 core, chưa tính Pod khác.

```text
4 container × 500m default request = 2000m
Tổng quota requests.cpu              = 2000m
Tạo container thứ 5                 → có thể vượt quota
```

Điều này thường gây bất ngờ khi một Deployment nhiều sidecar/injected containers được rollout. **Quota cộng request của tất cả container có liên quan**, không chỉ app container.

### 7.4. LimitRange không tự giới hạn tổng số Pod

Nếu LimitRange đặt mỗi container `max.cpu: 500m`, một Deployment có thể yêu cầu 100 replica, tức nhiều CPU tổng cộng. Cần ResourceQuota `pods`/`requests.cpu` hoặc các guardrails khác để kiểm soát tập workload.

### 7.5. Chi phí khi hai policy mâu thuẫn

Ví dụ:

- LimitRange `min.cpu: 100m` mỗi container.
- Namespace ResourceQuota `requests.cpu: 50m`.

Không thể tạo một container đáp ứng cả **minimum 100m** và ngân sách tổng **50m**. Đây là một cấu hình **không khả thi về mặt vận hành**. Trước khi đặt quota hãy tính tối thiểu cho những ứng dụng bắt buộc phải có, replicas dự phòng và sidecar.

## 8. Scopes và `scopeSelector`: hạn mức chỉ cho một nhóm Pod

Không phải quota nào cũng áp cho toàn bộ Pod trong namespace. `ResourceQuota` có `scopes` hoặc `scopeSelector` để giới hạn đối tượng phù hợp một tập điều kiện do Kubernetes hỗ trợ.

### 8.1. Một số scope thường gặp

| Scope | Ý nghĩa khái quát |
| --- | --- |
| `BestEffort` | Pod thuộc QoS BestEffort theo tiêu chí liên quan |
| `NotBestEffort` | Pod không thuộc BestEffort |
| `Terminating` | Pod được đặt `activeDeadlineSeconds` theo định nghĩa scope |
| `NotTerminating` | Pod không thuộc Terminating |
| `PriorityClass` | Pod có PriorityClass phù hợp biểu thức lựa chọn |
| `CrossNamespacePodAffinity` | Phân biệt Pod sử dụng affinity liên namespace theo semantics quota |

Danh sách scope, resource quota nào tương thích với từng scope và cách match cụ thể phụ thuộc Kubernetes API/phiên bản. **Không áp một scope không hỗ trợ với `hard` bất kỳ** rồi kỳ vọng được admission chấp nhận.

### 8.2. Ví dụ giới hạn số Pod BestEffort

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: best-effort-pods
  namespace: team-orders
spec:
  scopes:
    - BestEffort
  hard:
    pods: "3"
```

Quota này nhắm tới Pod BestEffort trong namespace, không phải mọi Pod. Cần hiểu QoS classification và các constraints môi trường; chỉ đặt quota kiểu này nếu tổ chức có lý do cho phép BestEffort workload.

**BestEffort không phải pod “dùng ít CPU”.** QoS được suy từ requests/limits theo quy tắc Kubernetes. Một Pod không khai báo tài nguyên thường thuộc BestEffort, nhưng việc defaulting từ LimitRange có thể thay đổi QoS.

### 8.3. Ví dụ `PriorityClass` qua `scopeSelector`

```yaml
# MẪU chỉ dùng khi cluster có PriorityClass "business-critical".
apiVersion: v1
kind: ResourceQuota
metadata:
  name: critical-pods-budget
  namespace: team-orders
spec:
  hard:
    pods: "4"
    requests.cpu: "2"
  scopeSelector:
    matchExpressions:
      - scopeName: PriorityClass
        operator: In
        values: ["business-critical"]
```

Đây là một quota có scope cho Pod dùng PriorityClass `business-critical`, **không phải toàn bộ Pod**. PriorityClass là resource cluster-scoped; tên chỉ mang tính minh họa, và ai được phép sử dụng PriorityClass nhạy cảm phải được kiểm soát theo chính sách admission/RBAC của nền tảng.

### 8.4. Scopes không phải quota theo Deployment

Quota API không mặc định hiểu “Deployment orders-api được 1 CPU, Deployment billing-api được 2 CPU” trong cùng namespace. Nó dùng resource/namespace và các scope được hỗ trợ, **không phải một bộ ngân sách theo label/owner arbitrary**.

Nếu cần ngân sách tách biệt đáng tin cậy cho hai team, **tạo namespace riêng** thường đơn giản và có ranh giới rõ hơn việc cố dùng tên Deployment hay label tự do để biểu diễn quota.

### 8.5. Nhiều scope phải được thiết kế cẩn thận

Một ResourceQuota có thể sử dụng các quy tắc scope theo mô hình được hỗ trợ; không ghép các scope **mâu thuẫn logic** như `BestEffort` và `NotBestEffort` trong cùng phạm vi với kỳ vọng “áp cho tất cả”.

Nếu nhiều ResourceQuota theo scope cùng match một Pod, các hạn mức tương ứng vẫn được kiểm tra. Khi debug, luôn xem **cả `spec.scopes`, `spec.scopeSelector`, `status.used`**, không chỉ `spec.hard`.

## 9. HPA, Deployment, Job và StatefulSet: quota trong luồng reconciliation

Các workload controllers điều chỉnh số object theo **desired state**. ResourceQuota lại kiểm tra việc tạo/cập nhật object. Hai cơ chế độc lập nên tình huống quota cạn có thể làm controller **không đạt được trạng thái mong muốn**.

### 9.1. Deployment có thể tồn tại nhưng Pod tạo mới bị chặn

Giả sử:

```yaml
# Mảnh Deployment.spec
replicas: 5
```

Namespace có quota `pods: "3"` và đã có 3 Pod non-terminal.

```text
Deployment.spec.replicas = 5
           ↓
ReplicaSet muốn tạo thêm Pod
           ↓
ResourceQuota admission: pods used=3, hard=3
           ↓
Pod CREATE bị từ chối
           ↓
Deployment vẫn desired=5 nhưng Ready có thể chỉ 3
           ↓
ReplicaSet Events: FailedCreate / exceeded quota
```

**Thao tác tăng `spec.replicas` không nhất thiết bị quota Pod từ chối ngay**. Lỗi thường xuất hiện ở bước controller CREATE Pod mới. Cần kiểm tra Events của ReplicaSet, Deployment conditions và quota, không chỉ `kubectl scale` trả thành công.

### 9.2. HPA không tự tăng ResourceQuota

Khi CPU tăng, HPA có thể yêu cầu Deployment nâng replica từ 3 lên 6. Nhưng nếu namespace đã dùng hết CPU request/pods quota:

- HPA có thể cập nhật `desiredReplicas`/scale subresource thành công.
- Deployment/ReplicaSet thử tạo thêm Pod.
- ResourceQuota từ chối những Pod vượt hạn mức.
- Ứng dụng vẫn thiếu capacity, request latency/queue backlog có thể xấu đi.

**`maxReplicas: 20` của HPA không có nghĩa quota cho phép 20 Pod**, càng không có nghĩa cluster đủ node chạy chúng.

### 9.3. Rollout Deployment có thể cần thêm ngân sách tạm

RollingUpdate có `maxSurge` cho phép tạo Pod phiên bản mới trước khi xóa Pod cũ. Ví dụ desired=4, `maxSurge=1`, một thời điểm có thể cần tới **5 Pod non-terminal** để đảm bảo không gián đoạn.

Nếu quota `pods: "4"` hoặc `requests.cpu` chỉ đủ cho đúng 4 Pod hiện tại, rollout có thể bị kẹt ở bước tạo Pod mới, ngay cả khi Deployment đã ổn định ở 4 replica trong thời gian dài.

**Capacity planning cho quota phải tính rollout surge**, không chỉ `replicas` tại trạng thái ổn định. Cùng xem `maxUnavailable`, readiness và cơ chế dọn Pod khi tiến hành update.

### 9.4. Job/CronJob và quota objects

Một CronJob chạy mỗi phút có thể tạo nhiều Job/Pod. Nếu:

- `count/jobs.batch` giới hạn số Job objects.
- `count/pods` giới hạn số Pod objects (kể cả Pod terminal còn tồn tại).
- `pods` giới hạn số Pod chưa kết thúc.

thì một lịch chạy dày hoặc Job thất bại có thể khiến quota bị lấp đầy. Các biện pháp phù hợp:

- `concurrencyPolicy` để tránh chồng lần chạy khi nghiệp vụ cho phép.
- `successfulJobsHistoryLimit`/`failedJobsHistoryLimit` của CronJob.
- `ttlSecondsAfterFinished` của Job khi phù hợp vòng đời dữ liệu.
- Backoff/timeouts, quan sát Failed/Succeeded Pod và policy cleanup.

Không xóa hàng loạt Job lịch sử trong production chỉ để hạ quota nếu còn yêu cầu audit, điều tra hoặc retention.

### 9.5. StatefulSet và PVC

StatefulSet thường tạo PVC theo `volumeClaimTemplates` cho từng replica. Scale từ 3 lên 5 có thể yêu cầu:

- Thêm Pod và CPU/memory requests.
- Thêm PVC objects.
- Thêm `requests.storage` theo kích thước claim và StorageClass.

Một trong các quota bị đầy có thể làm Pod không tạo được hoặc PVC không provision được. Khi scale down StatefulSet, **PVC có thể được giữ lại** theo retention policy và cấu hình controller; không tự suy rằng giảm replica đã giải phóng storage quota.

### 9.6. Controller failure có thể có nhiều tầng

```text
HPA desired tăng
     ↓
Deployment spec cập nhật
     ↓
ReplicaSet Pod CREATE bị quota từ chối? → admission quota
     ↓ nếu Pod tồn tại
Pod Pending do node thiếu chỗ?          → scheduling/capacity
     ↓ nếu scheduled
ImagePull/PVC/CNI lỗi?                   → kubelet/runtime/storage
     ↓ nếu Running
Pod chưa Ready?                          → readiness/application
```

**Đừng tăng quota trước khi xác định tầng thất bại.** Cấp thêm `requests.cpu` không sửa lỗi cert registry, image pull, affinity hay missing PVC driver.

## 10. Thiết kế ngân sách namespace thay vì chọn con số tùy ý

Một quota quá rộng không còn chức năng giới hạn tenant; quota quá chặt có thể ngăn rollout và tự phục hồi. Cần xác định **mức tiêu thụ hiện tại**, **đỉnh tải**, **dự phòng rollout** và **nguồn capacity thực** trước khi chọn `spec.hard`.

### 10.1. Bắt đầu từ inventory workload

Ví dụ namespace ứng dụng có:

| Loại | Số replica chạy ổn định | CPU request / Pod | Memory request / Pod |
| --- | ---: | ---: | ---: |
| Web API | 4 | 200m | 256Mi |
| Worker | 2 | 300m | 512Mi |
| Metrics sidecar đã tính trong Pod | — | +50m mỗi Pod web | +64Mi mỗi Pod web |
| CronJob chạy đồng thời tối đa | 1 | 100m | 128Mi |

**Không cộng sidecar hai lần**. Khi tính:

```text
Web API mỗi Pod: 200m + 50m = 250m CPU request
4 Pod web:       4 × 250m = 1000m
2 Pod worker:    2 × 300m = 600m
1 Pod CronJob:   1 × 100m = 100m

Tổng requests.cpu ở steady state ≈ 1700m
```

Memory:

```text
Web mỗi Pod: 256Mi + 64Mi = 320Mi
4 Pod web:   4 × 320Mi = 1280Mi
2 worker:    2 × 512Mi = 1024Mi
CronJob:     1 × 128Mi = 128Mi
Tổng ≈ 2432Mi
```

Đây là tính toán với workload minh họa. Trong Pod có **init containers** và có thể có Pod overhead (RuntimeClass) hoặc các quy tắc tính requests/limits riêng; cần dùng **effective Pod resource accounting** phù hợp phiên bản Kubernetes, không chỉ cộng container chạy song song rồi mặc định luôn đúng.

### 10.2. Dự phòng HPA và rollout

Nếu HPA có `maxReplicas: 8` cho web API, số Pod tối đa ở trạng thái scale ổn định có thể gấp đôi từ 4 lên 8. Nếu Deployment RollingUpdate dùng `maxSurge: 25%`, thời điểm rollout có thể cần thêm Pod tạm theo cách tính integer rounding của Deployment.

Giả sử tối đa 8 web Pods và có thể surge thêm 2:

```text
Web lúc scale peak + rollout: 10 Pod × 250m = 2500m CPU request
Worker:                    2 Pod × 300m  =  600m
CronJob:                   1 Pod × 100m  =  100m
Tổng peak lý thuyết                         3200m
```

Vì vậy quota `requests.cpu: "2"` sẽ thấp hơn nhu cầu peak mong muốn trong ví dụ, dù steady-state chỉ khoảng 1,7 CPU core.

**Không đặt `requests.cpu` bằng đúng steady-state consumption khi ứng dụng yêu cầu HA/rollout không gián đoạn.** Cần có headroom được tính toán, không phải một tỷ lệ 30% áp dụng mù quáng.

### 10.3. Requests cao không đồng nghĩa hiệu năng cao

Nếu đặt request của Pod gấp nhiều lần mức sử dụng hợp lý để “tránh bị throttling”, quota sẽ bị tiêu thụ nhanh, scheduler cũng khó tìm node có capacity. CPU **limit** và request có vai trò khác; mức throttling phải được đo qua cgroups/metrics, không dựa vào suy đoán từ quota.

Ngược lại, khai báo request quá thấp để “nhét thêm Pod qua quota” có thể khiến:

- Scheduler xếp quá nhiều workload lên node.
- CPU contention và memory pressure tăng.
- QoS/eviction behavior không phù hợp yêu cầu.
- HPA CPU utilization tính trên requests bị thay đổi mẫu số, gây scale theo tín hiệu méo.

**ResourceQuota phải dựa trên requests được sizing có trách nhiệm**, không khuyến khích khai báo sai để “lách” ngân sách.

### 10.4. Quota và capacity cluster nên được review cùng nhau

Ví dụ cluster có tổng node allocatable CPU 40 cores, nhưng:

- Một phần bị system daemons/monitoring sử dụng.
- Workload namespace khác cũng có requests.
- Node affinity hoặc taints làm chỉ một nhóm node phù hợp.
- Một zone có thể mất trong tình huống DR.

Do đó không thể kết luận “10 namespace × quota 4 CPU = 40 CPU, vậy cluster chắc chắn đủ”. Tổng quota **có thể lớn hơn cluster capacity** theo chiến lược overcommit có kiểm soát, nhưng khi nhiều namespace cùng đạt đỉnh sẽ xuất hiện Pod Pending/latency. Cần capacity model, node autoscaling và SLO/priority riêng.

### 10.5. Một ví dụ phân tầng ngân sách

| Namespace | Mục tiêu | Quota minh họa |
| --- | --- | --- |
| `team-a-dev` | Dev thử nghiệm, chi phí thấp | `requests.cpu: 1`, `pods: 10` |
| `team-a-staging` | Thử nghiệm rollout gần production | `requests.cpu: 4`, `pods: 30` |
| `team-a-prod` | SLO cao và HPA/rollout headroom | `requests.cpu: 16`, `pods: 100` |
| `team-a-batch` | Job ngắn, concurrency có giới hạn | `pods: 20`, `count/jobs.batch: 50` |

Số liệu **hoàn toàn minh họa**, cần đo lại theo CPU/memory/network/storage, account quota và ngân sách tổ chức. Production namespace không tự được bảo đảm tài nguyên vật lý chỉ vì quota lớn.

## 11. ResourceQuota trong mô hình đa tenant và bảo mật

### 11.1. Namespace là phạm vi tính quota, không phải ranh giới bảo mật đầy đủ

Nếu các team dùng chung namespace, họ chia sẻ ngân sách tổng:

```text
namespace shared:
  ├─ team A tạo 10 Pod → dùng CPU/pods quota
  ├─ team B tạo 1 Job → có thể bị quota từ chối
  └─ quota không tự biết “team B nên được giữ 20%”
```

Khi cần cô lập ngân sách rõ, hãy tách namespace theo tenant/team/environment rồi gán quota riêng. Nhưng tách namespace còn cần:

- RBAC riêng cho người dùng/ServiceAccount.
- NetworkPolicy cô lập lưu lượng nếu phù hợp.
- Pod Security Admission/admission rules hạn chế privileged/hostPath.
- Quyền sử dụng storage, image registry và cloud identity theo nhu cầu.
- Chiến lược audit/quota/LimitRange thống nhất và capacity tổng.

**ResourceQuota không hạn chế truy cập Secret của namespace khác** nếu RBAC/admission/identity được thiết kế sai. Nó chỉ giới hạn những resource/object thuộc phạm vi quota.

### 11.2. Ai được quyền tạo/sửa quota?

Quota thường do platform/SRE quản lý. Với tài khoản developer, nên phân biệt:

```bash
kubectl auth can-i get resourcequotas -n team-orders
kubectl auth can-i create resourcequotas -n team-orders
kubectl auth can-i update resourcequotas -n team-orders
kubectl auth can-i patch resourcequotas -n team-orders
kubectl auth can-i delete resourcequotas -n team-orders
```

Nếu người dùng có quyền thay `ResourceQuota.spec.hard` tùy ý, họ có thể **tự tăng ngân sách** mà không được duyệt. Nếu có quyền xóa ResourceQuota, họ có thể làm mất kiểm soát quota với những request tiếp theo.

Vì vậy:

1. Platform quản lý quota bằng GitOps/CI có review.
2. Developer có thể được quyền `get/list` quota để tự theo dõi.
3. Quyền `create/patch/update/delete resourcequotas` được giới hạn và audit.
4. Namespace labels, LimitRange, admission và RoleBindings cũng cần owner phù hợp.

### 11.3. Có quota không ngăn resource abuse trong một object

Giả sử `count/secrets: "20"`, một người có quyền tạo Secret có thể đặt nội dung nhạy cảm/không hợp lệ trong một Secret, hoặc `count/configmaps: "20"` không thay việc kiểm soát kích thước/validation/config data.

Tương tự, `count/deployments.apps: "5"` không cấm một Deployment tạo rất nhiều Pod; phải có quota `pods`/CPU/memory và policy giới hạn replica khi cần.

**Số lượng không thay cho chất lượng hoặc mức đặc quyền của đối tượng.** Vẫn cần RBAC/Pod Security/validation và kiểm soát dữ liệu.

### 11.4. Quota có thể tạo cạnh tranh trong cùng namespace

Một workload chiếm gần hết quota có thể khiến workload khác không tạo Pod mới:

```text
Namespace budget: requests.cpu 2 core
Workload A requests: 1.8 core
Workload B rollout cần +400m
→ B bị từ chối dù A đang CPU usage rất thấp
```

Đây là **resource starvation ở mức namespace budget**, không nhất thiết là CPU starvation thực trên node. Giải pháp có thể gồm:

- Phân namespace theo owner/criticality.
- Tối ưu requests hợp lý và quy hoạch headroom.
- Review fairness/priorities giữa workloads theo chính sách nền tảng.
- Điều chỉnh quota được phê duyệt kèm capacity planning.

Không giải quyết bằng cách cho team B quyền tự tăng quota vô hạn.

### 11.5. Quota là một guardrail, không phải cost accounting đầy đủ

Hạn mức `requests.cpu` giúp kiểm soát ngân sách khai báo, nhưng **không phải hóa đơn**. Chi phí thực có thể theo node uptime, cloud PV, LoadBalancer, network egress, snapshots hoặc dịch vụ bên ngoài.

Muốn chargeback/showback cần tổng hợp:

- CPU/memory requests, limits và actual usage.
- PVC/PV provisioned capacity, class, snapshots/backup.
- Node, cluster, zone, idle capacity và autoscaling.
- Network/load balancer/cloud managed service costs.
- Owner labels, namespace allocation, thời gian sử dụng.

**Quota giúp chặn vượt ngân sách kỹ thuật; cost management cần dữ liệu rộng hơn.**

## 12. Thiết kế quota theo nhóm tài nguyên

Một chiến lược quota hoàn chỉnh nên xét ít nhất ba nhóm.

### 12.1. Compute budget

```yaml
# Mảnh ResourceQuota.spec.hard
requests.cpu: "4"
requests.memory: 8Gi
limits.cpu: "8"
limits.memory: 16Gi
pods: "30"
```

Cần trả lời:

- Tổng Pod thường và peak là bao nhiêu?
- HPA max replicas và rollout surge tối đa?
- Pod có bao nhiêu containers/sidecars/init containers?
- Workload nào cần PriorityClass hoặc có SLO đặc biệt?
- Namespace có GPU/hugepages/ephemeral-storage không?

### 12.2. Storage budget

```yaml
# Mảnh ResourceQuota.spec.hard
requests.storage: 200Gi
persistentvolumeclaims: "15"
fast-ssd.storageclass.storage.k8s.io/requests.storage: 40Gi
```

Cần trả lời:

- Bao nhiêu PVC dự kiến từ StatefulSet/Job/app?
- Khi HPA/scale StatefulSet, có tạo thêm PVC không?
- StorageClass nào có cost/performance/zone riêng?
- Backup/snapshot có kế hoạch quản lý capacity không?
- PVC nào cần giữ khi Pod/StatefulSet bị xóa?

### 12.3. Object/API inventory budget

```yaml
# Mảnh ResourceQuota.spec.hard
count/deployments.apps: "15"
count/jobs.batch: "50"
count/cronjobs.batch: "10"
count/secrets: "40"
count/configmaps: "80"
count/services: "30"
```

Cần trả lời:

- Có pipeline tạo ConfigMap/Secret **theo phiên bản** mà không dọn cũ không?
- CronJob có retention/TTL hợp lý không?
- Operator có tạo nhiều CRD objects hoặc Jobs phụ không?
- Hạn mức có chặn hoạt động khôi phục khi outage không?
- Có đủ ngân sách cho temporary rollout objects và canary?

### 12.4. Đừng đặt quota `count/resourcequotas` quá chặt vô ý

Quota object count có thể áp cho một số resource quản trị, trong đó có `resourcequotas` hoặc `limitranges` nếu nền tảng hỗ trợ. Nếu ngăn platform tạo quota/LimitRange cần thiết trong namespace mới, quy trình onboarding có thể tự chặn.

Các object hạ tầng sinh tự động sau khi namespace được tạo (như ServiceAccount `default` hoặc ConfigMap CA) cũng có thể ảnh hưởng object-count quota. **Đừng đặt `count/configmaps: "0"` rồi kỳ vọng các thành phần mặc định luôn tạo thành công.**

### 12.5. ResourceQuota không tự mặc định limit cho mọi Pod

Một ResourceQuota:

```yaml
hard:
  limits.memory: 4Gi
```

không có nghĩa mỗi container được tự gán `memory limit: 4Gi`. Nó đặt **trần tổng giới hạn khai báo** trong namespace.

Giá trị mặc định và giới hạn từng container cần được xác định bằng **LimitRange** hoặc admission mặc định phù hợp. Nhầm hai cơ chế có thể khiến manifest thiếu resources bị reject dù quota còn rất nhiều.

## 13. Quy trình vận hành quota: inventory, rollout và quan sát

### 13.1. Inventory trước khi áp quota

Một namespace đã có nhiều workload có thể đang chạy Pod không có requests/limits. Trước khi bật quota CPU/memory, cần:

1. Kiểm kê Pod templates/containers hiện có.
2. Đo CPU/memory/ephemeral usage theo tải thực.
3. Xác định requests/limits và LimitRange defaults phù hợp.
4. Tính peak replica, rollout surge và Jobs concurrency.
5. Kiểm kê PVC size/class, object count, finalizers và retention.
6. Kiểm tra controllers/operator tạo object ngầm.
7. Tính tổng ngân sách theo tenant và node/pool capacity.
8. Chuẩn bị cảnh báo/sandbox test trước khi enforce quota.

Một quota mới **không nhất thiết giết Pod đang chạy**, nhưng có thể chặn **lần CREATE/UPDATE tiếp theo**. Điều này đặc biệt nguy hiểm khi node bị lỗi và controller cần tạo Pod thay thế.

### 13.2. Đọc trạng thái quota với quyền tối thiểu

```bash
kubectl -n team-orders get resourcequotas
kubectl -n team-orders describe resourcequota team-budget
kubectl -n team-orders get resourcequota team-budget -o yaml
```

Ví dụ kiểu bảng:

```text
Resource                 Used      Hard
--------                 ----      ----
requests.cpu             1300m     2
requests.memory          1792Mi    4Gi
limits.cpu               2700m     4
limits.memory            3584Mi    8Gi
pods                     6         20
count/deployments.apps   3         8
```

Các con số chỉ để minh họa. **`Used` phản ánh khoản quota được tính**, không phải CPU top/working set memory.

### 13.3. Đọc quota cùng trạng thái workload

```bash
kubectl -n team-orders get deployments,replicasets,pods
kubectl -n team-orders get jobs,cronjobs
kubectl -n team-orders get persistentvolumeclaims
kubectl -n team-orders get events \
  --sort-by=.metadata.creationTimestamp
```

Lưu ý quyền RBAC: tài khoản chỉ được xem resource quota có thể không được `list pods/jobs/secrets`. Không yêu cầu cluster-admin chỉ để điều tra; dùng dữ liệu từ nhóm owner hoặc platform nếu thiếu quyền.

### 13.4. Chỉ báo cần giám sát

| Chỉ báo | Cảnh báo vận hành |
| --- | --- |
| `used.requests.cpu / hard.requests.cpu` | Headroom cho HPA/rollout sắp cạn |
| `used.requests.memory / hard.requests.memory` | Memory request budget thấp |
| `used.pods / hard.pods` | Đỉnh replicas/Job concurrency sát hạn |
| `used.count/jobs.batch / hard` | Lịch sử Job có thể tích tụ |
| `used.count/configmaps / hard` | Config versioning có thể làm cạn số object |
| `used.requests.storage / hard` | PVC expansion/restore/StatefulSet scale có nguy cơ bị từ chối |
| Quota denial Events | Thao tác tạo/cập nhật object thật sự bị chặn |
| Deployment desired vs Ready | Controller có thể kẹt vì quota/scheduling |
| PVC Pending và CSI Events | Phân biệt quota với provisioning |

Một ngưỡng cảnh báo như “trên 80%” chỉ hữu ích khi gắn với tốc độ tăng/đỉnh tải và nhu cầu rollout. Với namespace có HPA cần tăng gấp đôi, **80% quota used đã có thể là quá muộn**.

### 13.5. Quy trình tăng quota có kiểm soát

Khi một team yêu cầu tăng:

1. Ghi rõ resource quota nào thiếu và lỗi API/Events liên quan.
2. Xác nhận requests/limits đã được sizing hợp lý, không phải lỗi default quá cao.
3. Xem object count dư thừa có thể cleanup theo retention không.
4. Tính phần tăng so với capacity cluster/node pool/storage/cloud budget.
5. Đánh giá tác động lên tenant khác và SLO.
6. Sửa `spec.hard` qua GitOps với approval, review và rollback.
7. Theo dõi quota status, Pod Ready, PVC Pending, node capacity và chi phí sau thay đổi.

**Không xóa ResourceQuota tạm thời để “thông” một đợt deploy**: request mới có thể tràn vào giữa lúc quota không được enforce.

## 14. Lab sandbox: tạo ResourceQuota và một workload có giới hạn

Lab này tạo **namespace riêng**, một `ResourceQuota` nhỏ và một Deployment mẫu có resources đầy đủ. Sau đó gửi **hai request server-side dry-run** để xem admission phản ứng khi vượt `requests.cpu` và `count/deployments.apps`.

**Nguyên tắc an toàn:**

- Chỉ thực hành trong cluster sandbox hoặc namespace do platform cấp riêng.
- Không sửa quota/LimitRange của dự án đang chạy và không xóa object thuộc người khác.
- Không tạo workload có quyền `privileged`, hostPath, hostNetwork hoặc image không được duyệt.
- Workload mẫu có **1 replica**, request CPU 100m, limit CPU 200m, memory nhỏ và token automount tắt.
- Hai manifest dùng để chứng minh vượt quota **chỉ chạy với `--dry-run=server`**, không tạo Pod/Deployment vi phạm thật.
- Nếu cluster không có quota admission tương thích hoặc có chính sách khác, ghi nhận kết quả thực tế và hỏi platform; không cố tạo object vượt hạn mức.

### 14.1. Kiểm tra context và quyền

```bash
kubectl config current-context
kubectl cluster-info

# Đây là các phép hỏi quyền, không thực hiện hành động đích.
kubectl auth can-i create namespaces
kubectl auth can-i create resourcequotas -n default
kubectl auth can-i create deployments.apps -n default
kubectl auth can-i get resourcequotas -n default
```

Nếu không có quyền tạo namespace, dùng namespace sandbox được **cấp riêng** và thay tên trong toàn bộ manifest/lệnh. Phép hỏi quyền trên namespace `default` không có nghĩa bạn nên dùng namespace đó để ghi lab.

### 14.2. Tạo namespace mới được phép sở hữu

```bash
kubectl create namespace rq-budgets-lab

kubectl auth can-i create resourcequotas -n rq-budgets-lab
kubectl auth can-i create deployments.apps -n rq-budgets-lab
kubectl auth can-i create pods -n rq-budgets-lab
kubectl auth can-i get pods -n rq-budgets-lab
```

Nếu namespace cùng tên đã tồn tại và **không do bạn sở hữu**, không tiếp tục áp quota vào đó. Hãy dùng một tên riêng được phê duyệt để tránh ảnh hưởng resource người khác.

### 14.3. Lưu file `01-resourcequota.yaml`

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: lab-budget
spec:
  hard:
    requests.cpu: "500m"
    requests.memory: 512Mi
    limits.cpu: "1000m"
    limits.memory: 1Gi
    pods: "2"
    count/deployments.apps: "1"
    persistentvolumeclaims: "2"
    requests.storage: 2Gi
```

Giải thích từng giá trị:

| Resource | Hard | Ý nghĩa trong lab |
| --- | --- | --- |
| `requests.cpu` | 500m | Tổng request CPU Pod được tính không vượt 0,5 core |
| `requests.memory` | 512Mi | Tổng request memory không vượt 512Mi |
| `limits.cpu` | 1000m | Tổng CPU limit khai báo không vượt 1 core |
| `limits.memory` | 1Gi | Tổng memory limit khai báo không vượt 1Gi |
| `pods` | 2 | Tối đa 2 Pod non-terminal theo quota |
| `count/deployments.apps` | 1 | Chỉ một Deployment object trong namespace |
| `persistentvolumeclaims` | 2 | Tối đa 2 PVC theo quota tương ứng |
| `requests.storage` | 2Gi | Tổng requested storage của PVC |

Trong lab **không tạo PVC**, các trường storage giúp quan sát cấu trúc quota; không cần cấp StorageClass hay chạy CSI provisioning.

**Vì sao không hạn chế `count/configmaps` trong lab này?** Một số cluster tự tạo ConfigMap như `kube-root-ca.crt` trong namespace và có admission/controller quản lý riêng. Để bài có thể lặp lại mà không vô tình chặn object hệ thống do platform tạo, mẫu chủ ý chỉ thử **Deployment object count**.

### 14.4. Dry-run và tạo ResourceQuota

```bash
kubectl -n rq-budgets-lab apply --dry-run=server \
  -f 01-resourcequota.yaml

kubectl -n rq-budgets-lab apply -f 01-resourcequota.yaml

kubectl -n rq-budgets-lab get resourcequota
kubectl -n rq-budgets-lab describe resourcequota lab-budget
kubectl -n rq-budgets-lab get resourcequota lab-budget -o yaml
```

Ở namespace mới chưa có workload thử nghiệm, nhiều giá trị `used` dự kiến bắt đầu bằng 0 sau khi quota status được khởi tạo. Nếu `status.used` chưa hiển thị ngay, cần đợi controller cập nhật và kiểm tra Events/quota, **không tự patch status**.

### 14.5. Lưu file `02-small-deployment.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: quota-web
  labels:
    app: quota-web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: quota-web
  template:
    metadata:
      labels:
        app: quota-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args: ["echo 'quota lab pod is running'; sleep 900"]
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 128Mi
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

**Tại sao manifest này an toàn cho sandbox?**

- Chỉ một Deployment với một Pod, không mở Service hoặc Ingress ra ngoài.
- Không có `hostPath`, privileged, host namespaces hay Secret dữ liệu thật.
- Container dùng non-root, seccomp RuntimeDefault, drop capabilities, root filesystem read-only.
- Requests/limits rõ ràng, thấp hơn ngân sách quota.
- `automountServiceAccountToken: false` tránh cấp token Kubernetes API khi container chỉ `sleep`.

Image có thể bị chặn bởi registry policy hoặc không tải được; khi đó lỗi image pull/Pod readiness **khác với lỗi quota**. Nếu nền tảng yêu cầu image được mirror/phê duyệt, thay bằng image tương đương và giữ toàn bộ security/resources fields.

### 14.6. Dry-run, tạo Deployment và đợi Pod

```bash
kubectl -n rq-budgets-lab apply --dry-run=server \
  -f 02-small-deployment.yaml

kubectl -n rq-budgets-lab apply -f 02-small-deployment.yaml

kubectl -n rq-budgets-lab rollout status deployment/quota-web \
  --timeout=180s

kubectl -n rq-budgets-lab get deployments,replicasets,pods -o wide
kubectl -n rq-budgets-lab describe resourcequota lab-budget
```

Kỳ vọng sau khi Pod được tạo và quota status cập nhật:

```text
count/deployments.apps → used khoảng 1 / hard 1
pods                   → used khoảng 1 / hard 2
requests.cpu           → used khoảng 100m / hard 500m
requests.memory        → used khoảng 64Mi / hard 512Mi
limits.cpu             → used khoảng 200m / hard 1000m
limits.memory          → used khoảng 128Mi / hard 1Gi
```

Đây là **giá trị lý thuyết** cho một Pod đơn giản, chưa xét Pod overhead/injection của cluster. Nếu mutating webhook tự thêm sidecar hoặc RuntimeClass overhead, các tổng có thể khác. Đọc **Pod đã được tạo và `status.used` thực tế** để biết cơ chế hạch toán trong môi trường.

## 15. Lab tiếp: hai request vượt quota, quan sát và dọn dẹp

### 15.1. Trường hợp A — CPU request của một Pod lớn hơn toàn bộ quota

Lưu file `03-over-cpu-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: over-cpu-pod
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
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 60"]
      resources:
        requests:
          cpu: 600m
          memory: 64Mi
        limits:
          cpu: 700m
          memory: 128Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Pod yêu cầu **600m CPU**, cao hơn cả `requests.cpu` quota **500m** cho toàn namespace. Nó chắc chắn **không thể vừa ngân sách CPU request** của quota mẫu, ngay cả khi Deployment ban đầu đã bị xóa.

**Chỉ chạy server-side dry-run:**

```bash
kubectl -n rq-budgets-lab apply --dry-run=server \
  -f 03-over-cpu-pod.yaml
```

Kỳ vọng khi ResourceQuota admission hoạt động: request **bị từ chối** và thông điệp chỉ ra `requests.cpu` vượt `hard`. Không cần và **không được thử apply thật** manifest này chỉ để xác minh.

Giải thích kết quả:

- **Quota rejection**: yêu cầu CPU vượt budget, trước khi scheduling.
- **Không phải CPU throttling**: Pod chưa tồn tại để kubelet áp CPU limit.
- **Không phải node thiếu CPU**: node có 100 cores cũng không giúp request qua quota 500m.
- **Không phải RBAC thiếu quyền** nếu message ghi `exceeded quota`; đọc thông báo đầy đủ để phân biệt.

### 15.2. Trường hợp B — Object count của Deployment đã đạt hard

Lưu file `04-second-deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: second-quota-web
  labels:
    app: second-quota-web
spec:
  replicas: 0
  selector:
    matchLabels:
      app: second-quota-web
  template:
    metadata:
      labels:
        app: second-quota-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: busybox:1.36
          command: ["sleep", "60"]
          resources:
            requests:
              cpu: 20m
              memory: 16Mi
            limits:
              cpu: 50m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

**Vì sao `replicas: 0`?** Để minh họa quota số **Deployment objects** mà không tạo thêm Pod thực tế. Quota `count/deployments.apps: "1"` đã được dùng bởi `quota-web`; tạo Deployment thứ hai có thể bị từ chối **ngay lúc tạo Deployment object**, không phụ thuộc số replica của nó.

**Chỉ chạy server-side dry-run:**

```bash
kubectl -n rq-budgets-lab apply --dry-run=server \
  -f 04-second-deployment.yaml
```

Kỳ vọng khi quota status/controller đã ghi nhận một Deployment và quota admission hoạt động: bị từ chối vì `count/deployments.apps` đã đạt giới hạn **1**. Nếu request không bị từ chối, **không apply thật**; kiểm tra ResourceQuota `spec.hard`/`status.used`, resource name và admission configuration trong sandbox.

### 15.3. Xác nhận hai request dry-run không tạo object

```bash
kubectl -n rq-budgets-lab get pod over-cpu-pod \
  --ignore-not-found

kubectl -n rq-budgets-lab get deployment second-quota-web \
  --ignore-not-found

kubectl -n rq-budgets-lab get resourcequota lab-budget -o yaml
kubectl -n rq-budgets-lab get deployments,replicasets,pods
```

Theo kế hoạch lab, **chỉ Deployment `quota-web` và Pod của nó được tạo thật**. Hai file kiểm thử quota sử dụng server-side dry-run nên không nên để lại hai object mang tên `over-cpu-pod` và `second-quota-web`.

Nếu chúng đã tồn tại từ trước hoặc do người khác tạo, không xóa tùy tiện. Cần bảo đảm tên/namespace lab không bị chia sẻ với workload khác.

### 15.4. Quan sát quota used trước và sau kiểm thử

```bash
kubectl -n rq-budgets-lab describe resourcequota lab-budget
kubectl -n rq-budgets-lab get resourcequota lab-budget \
  -o jsonpath='{.status.used}'
```

Server-side dry-run **không persist object đích**, nên không có quota used dài hạn do riêng hai request này để lại. Nếu thấy các con số thay đổi cùng lúc, hãy xem những controller/webhook khác và độ trễ cập nhật status, không suy ra dry-run tạo object.

### 15.5. Kiểm chứng giả thuyết về HPA/rolling update trên giấy

Với `pods hard=2` và Deployment hiện có 1 replica:

| Hành động giả định | Pod non-terminal tối đa cần có | Kết luận cần cân nhắc |
| --- | ---: | --- |
| Giữ 1 replica | 1 | Trong ngân sách Pod |
| HPA yêu cầu 2 replicas | 2 | Có thể vừa quota Pod, còn phải xét CPU/memory và node |
| HPA yêu cầu 3 replicas | 3 | Pod CREATE thứ 3 có thể bị quota `pods` từ chối |
| RollingUpdate từ 2 replica với `maxSurge: 1` | 3 tạm thời | Có nguy cơ kẹt rollout dù steady state 2 vừa quota |

**Không cần thật sự scale lên 3 để chứng minh**. Bảng cho thấy vì sao cần thiết kế `pods` và resource budget theo peak/HPA/rollout thay vì chỉ trạng thái ổn định.

### 15.6. Thực hành đọc lỗi controller (không chủ động gây lỗi)

Nếu trong **một sandbox khác đã có lỗi quota tự nhiên**, operator có thể kiểm tra:

```bash
kubectl -n rq-budgets-lab describe deployment quota-web
kubectl -n rq-budgets-lab get replicasets -o wide
kubectl -n rq-budgets-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Các reason thường cần nhận diện:

- `FailedCreate` ở ReplicaSet/Job controller với message `exceeded quota`.
- `FailedScheduling` nếu Pod đã tạo nhưng node không có capacity.
- `FailedMount` hoặc provisioning events nếu PVC/CSI có lỗi.
- `FailedGetResourceMetric`/HPA conditions nếu autoscaler không lấy metric.

**Không gom tất cả reason “Failed…” thành một lỗi quota.** Đọc message, namespace, object và thời điểm.

### 15.7. Dọn đúng phạm vi

```bash
kubectl -n rq-budgets-lab delete -f 02-small-deployment.yaml \
  --ignore-not-found

kubectl -n rq-budgets-lab delete -f 01-resourcequota.yaml \
  --ignore-not-found
```

Chỉ xóa namespace khi **chính bạn tạo riêng** và chắc chắn không có đối tượng của người khác:

```bash
kubectl delete namespace rq-budgets-lab
```

**Không cần xóa hai file dry-run bằng kubectl**, vì chúng chưa tạo object Kubernetes. Nếu namespace lab dùng chung theo chính sách platform, chỉ xóa object do bạn sở hữu và không xóa namespace.

### 15.8. Nếu không có quyền tạo ResourceQuota

Trong nhiều cluster, developer không được tạo `ResourceQuota` vì đó là tài nguyên quản lý của platform. Khi đó:

1. **Không xin cluster-admin chỉ để hoàn thành lab**.
2. Có thể dùng manifest làm bài tập đọc cấu hình và tính ngân sách trên giấy.
3. Dùng `kubectl get resourcequotas -n YOUR_NAMESPACE` nếu tài khoản được phép xem.
4. Xin platform cung cấp một namespace sandbox đã có quota và hướng dẫn dry-run an toàn.
5. Tuyệt đối không áp quota vào namespace production của team khác chỉ vì nơi đó có quyền tạo.

Lab thành công không nhất thiết phải gây một lỗi quota thực tế; mục tiêu là hiểu cơ chế và **kiểm chứng khi có điều kiện an toàn**.

## 16. Troubleshooting: triệu chứng, bằng chứng và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Bằng chứng và hành động |
| --- | --- | --- |
| `exceeded quota: ... requests.cpu` | Tổng CPU request vượt hard | Xem `describe quota`, CPU requests Pod và headroom |
| `exceeded quota: ... limits.memory` | Tổng memory limits vượt hard | Xem limits từng container, sidecars và quota |
| `must specify requests.cpu` | Quota yêu cầu resource values, Pod thiếu và không có default phù hợp | Khai báo requests hoặc review LimitRange defaults |
| `must specify limits.memory` | Tương tự với memory limit | Khai báo limits phù hợp, không tự bỏ quota |
| `pods quota exceeded` | Quá nhiều Pod non-terminal | Xem Pod Pending/Running, HPA/Job concurrency |
| `count/pods quota exceeded` dù phần lớn Job đã xong | Terminal Pod objects vẫn còn | Xem Job TTL/retention và objects, dọn có kiểm soát |
| `count/deployments.apps` đã đầy | Quá nhiều Deployment objects | Inventory/decommission theo ownership, không xóa app đang phục vụ |
| `count/secrets` đã đầy | Secret versioning/rotation không dọn cũ hoặc workload quá nhiều | Audit ownership và rotate/delete an toàn |
| `count/configmaps` hết nhanh | Mỗi release tạo ConfigMap mới nhưng không cleanup | Versioning/retention và object inventory |
| `requests.storage quota exceeded` | Tổng PVC requested storage vượt hard | Xem PVC sizes, retention và storage budget |
| PVC `Pending` mà quota còn | CSI/StorageClass/topology/node capacity | `describe pvc`, events và StorageClass |
| PVC expand bị từ chối | Yêu cầu tăng vượt storage quota | Tính tổng mới, xin tăng ngân sách có review |
| Deployment apply thành công, Pod không có | ReplicaSet Pod CREATE bị quota chặn | `describe rs` và `get events` |
| HPA desired replicas tăng, Ready không tăng | Quota Pod/CPU hoặc scheduler/readiness | HPA conditions, quota, ReplicaSet Events, Pods |
| Rollout kẹt ở bước tạo Pod mới | Quota không đủ `maxSurge` | Tính peak Pod/request budget, review Deployment strategy |
| Job/CronJob không tạo run mới | Object count Jobs hoặc Pod quota | CronJob Events, Job history, TTL, concurrency |
| StatefulSet scale lên lỗi PVC | PVC count/storage quota hoặc CSI | Events của StatefulSet/PVC, class/binding |
| Quota `used` không giảm sau xóa | Object chưa xóa thực, finalizer, accounting delay | Kiểm tra finalizers/deletionTimestamp và đợi hội tụ |
| Pod Pending nhưng quota còn dư | Node allocatable, taints/affinity, quota khác không liên quan | `describe pod`, scheduler Events |
| Pod OOM dù quota không đầy | Memory limit/runtime ứng dụng, node pressure | Container status/metrics và memory sizing |
| App CPU chậm dù quota dư | Throttling, contention, app/database bottleneck | CPU usage/throttling và request latency |
| Một Namespace qua quota, namespace khác bị chặn | Quota riêng từng namespace, scopes khác | So namespace/ResourceQuota/LimitRange |
| Một Pod bị quota A từ chối dù quota B còn | Nhiều ResourceQuota áp độc lập | Xem tất cả quotas và scopes trong namespace |
| `Forbidden` nhưng không có chữ quota | RBAC, admission policy khác hoặc request malformed | Đọc message gốc và `kubectl auth can-i` |
| ResourceQuota tạo rồi nhưng `status.used` rỗng | Quota controller/status chưa hội tụ hoặc vấn đề control plane | Xem status/events, nhờ platform nếu kéo dài |
| Pod dùng PriorityClass bị quota riêng chặn | ScopeSelector PriorityClass hoặc nhiều quotas | Đọc `scopeSelector` và Pod PriorityClass |
| Quota storage không tính đúng theo dữ liệu thực | Quota dựa PVC requests, không dựa file usage | Xem PVC requests/backend usage độc lập |

### 16.1. Runbook 1 — Xác nhận đúng cluster và namespace

```bash
kubectl config current-context
kubectl -n rq-budgets-lab get resourcequotas
kubectl -n rq-budgets-lab get limitranges
```

Đừng lấy quota của namespace `default` làm kết luận cho namespace `orders-prod`. Nếu team có nhiều cluster/stage, cần ghi context và timestamp trong ticket.

### 16.2. Runbook 2 — Đọc toàn bộ quotas và scopes

```bash
kubectl -n rq-budgets-lab get resourcequotas -o yaml
kubectl -n rq-budgets-lab describe resourcequota lab-budget
```

Kiểm tra:

- `spec.hard` loại tài nguyên nào được giới hạn?
- `status.used` hiện đang được tính bao nhiêu?
- Có **nhiều ResourceQuota** cùng match không?
- `spec.scopes` và `spec.scopeSelector` có lọc theo Pod nào?
- Có storage-class quota cho PVC cụ thể không?
- Có default requests/limits từ LimitRange làm tổng lớn hơn dự đoán không?

### 16.3. Runbook 3 — Xác định request bị từ chối ở bước nào

```text
Lệnh tạo object trả exceeded quota
  → ResourceQuota admission

Lệnh tạo Deployment thành công, ReplicaSet FailedCreate Pod
  → Quota/admission ở Pod CREATE của controller

Pod có object và Pending: FailedScheduling
  → Scheduler/capacity/affinity/taints

PVC đã tạo và Pending
  → CSI/StorageClass/provisioning/topology, hoặc lỗi khác trong Events

Pod Running nhưng OOM/latency cao
  → Runtime/resource sizing/app, không mặc định do quota
```

Đừng chỉ nhìn `kubectl get deployment` và kết luận ResourceQuota đúng/sai. Controller có thể đang cố tạo object khác và bị API server từ chối.

### 16.4. Runbook 4 — Tìm object nào đang giữ budget

```bash
kubectl -n rq-budgets-lab get pods -o wide
kubectl -n rq-budgets-lab get deployments,replicasets,jobs,cronjobs
kubectl -n rq-budgets-lab get persistentvolumeclaims
kubectl -n rq-budgets-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Với storage, xem `PVC.spec.resources.requests.storage` và StorageClass, không chỉ `df -h` trong container. Với compute, xem **Pod resource requests/limits thực tế sau admission**, bao gồm sidecars/Pod overhead khi có.

### 16.5. Runbook 5 — Chọn remediation ít rủi ro nhất

1. Nếu chỉ thiếu request/limit: khai báo resource values đúng hoặc sửa LimitRange default sau review.
2. Nếu còn objects lịch sử: áp chính sách retention/TTL hợp lệ, không xóa tài nguyên chưa rõ owner.
3. Nếu HPA/rollout thiếu headroom: tính toán peak và xin điều chỉnh quota theo capacity.
4. Nếu PVC dư thừa: review ownership/backup/retention trước khi xóa dữ liệu.
5. Nếu quota status không hội tụ: nhờ platform kiểm tra quota controller/admission, không patch status.
6. Nếu scheduler/PVC/registry lỗi: sửa đúng tầng thay vì tăng quota.

**Không tự vô hiệu hóa ResourceQuota trong production** vì một request lỗi; đó là thay đổi control-plane policy ảnh hưởng toàn namespace.

## 17. Các tình huống thiết kế và đánh đổi vận hành

### 17.1. Case A — HPA cần 12 Pod nhưng quota chỉ đủ 8

**Bối cảnh:** ứng dụng stateless có `HPA.maxReplicas: 12`, mỗi Pod request 200m CPU. Quota có `requests.cpu: "1600m"` và những workload khác chưa tính ở đây.

**Suy luận:**

```text
12 Pod × 200m = 2400m requests.cpu
Quota tổng       = 1600m
→ Budget không đủ ngay cả khi không có workload khác
```

**Hành động:** tính peak CPU/memory/pods, sizing lại HPA target/requests theo đo đạc và capacity; xin quota hợp lý hoặc phân workload ra namespace riêng. Không giảm requests vô căn cứ để ép 12 Pod qua admission.

### 17.2. Case B — Deployment rolling update bị treo dù replicas không đổi

**Bối cảnh:** desired replicas=4, quota `pods: 4`, rollout `maxSurge: 1`.

**Suy luận:** tạo Pod mới trước khi xóa cũ có thể yêu cầu tối đa 5 Pod non-terminal. Quota chỉ 4 nên Pod mới bị chặn; nếu chiến lược và điều kiện readiness không cho giải phóng Pod cũ, rollout có thể bị đình trệ.

**Hành động:** review headroom quota, CPU/memory requests, `maxSurge`/`maxUnavailable` và SLO. Nếu đổi rollout strategy, phải tính tác động availability; không giảm `minReplicas`/xóa Pod production bừa bãi.

### 17.3. Case C — CronJob tích lũy object và không tạo Job mới

**Bối cảnh:** CronJob chạy thường xuyên, Job completed còn nhiều, `count/jobs.batch: 30` đã đầy.

**Suy luận:** `count/jobs.batch` đếm Job API objects chưa được dọn; hoàn thành processing không tự xóa Job object.

**Hành động:** xác định retention/audit requirements, đặt `successfulJobsHistoryLimit`/`failedJobsHistoryLimit` và `ttlSecondsAfterFinished` thích hợp. Không xóa lịch sử đang cần điều tra lỗi/đối soát.

### 17.4. Case D — PVC Pending vì CSI, team xin tăng quota

**Bối cảnh:** quota `requests.storage` còn 50Gi; PVC 10Gi được API server tạo nhưng cứ Pending vì StorageClass không provision được.

**Suy luận:** nếu PVC đã tồn tại, quota cho request ấy có thể đã được tính; vấn đề nằm ở CSI/topology/provisioner, không phải “quota quá nhỏ”.

**Hành động:** `describe pvc`, Events, StorageClass, CSI controller/node plugin, capacity/topology. Không tăng quota khi lỗi thực là thiếu provisioner.

### 17.5. Case E — Namespace mới chặn Pod vì thiếu requests

**Bối cảnh:** platform vừa áp quota `requests.cpu`/`limits.memory`; manifest app thiếu `resources`.

**Suy luận:** quota admission không có đủ resource values để tính, có thể từ chối CREATE. Đây không phải HPA bug hay node thiếu CPU.

**Hành động:** thêm explicit `resources.requests`/`resources.limits` và/hoặc LimitRange defaults phù hợp. Test trong staging trước khi rollout.

### 17.6. Case F — Namespace quota rất cao nhưng Pod vẫn Pending

**Bối cảnh:** `requests.cpu` quota 100 core, `used=20`; Pod request 8 core Pending vì không node nào có 8 core allocatable còn trống.

**Suy luận:** quota không chia nhỏ CPU request của một Pod, và scheduler phải tìm node phù hợp với **toàn bộ Pod request**. Tổng quota còn 80 core không giúp một node thiếu capacity.

**Hành động:** review requests thực, node flavors, scheduler Events, node autoscaler pools/quota, taints/affinity; không dùng quota làm bằng chứng đủ hạ tầng.

### 17.7. Case G — Hai quota cùng giới hạn CPU

**Bối cảnh:** `compute-a.spec.hard.requests.cpu=2` và `compute-b.spec.hard.requests.cpu=3` cùng áp namespace/scope. Team nghĩ có tổng 5 CPU budget.

**Suy luận:** quota không cộng thành pool. Request phải thỏa **từng quota match**, vì vậy quota 2 CPU có thể là ràng buộc chặt hơn.

**Hành động:** hợp nhất/trình bày ngân sách minh bạch; loại quota trùng lặp không cần thiết bằng change review nếu phù hợp. Không tự xóa quota khi chưa biết nguồn quản lý.

### 17.8. Case H — Team chia namespace nhưng không chia được node capacity

**Bối cảnh:** team A và B có hai namespace, mỗi namespace quota 8 CPU trên một node pool chỉ còn 10 CPU allocatable.

**Suy luận:** mỗi namespace có quyền request tối đa 8 CPU theo quota, nhưng tổng peak 16 CPU có thể vượt capacity 10 CPU. Scheduler sẽ để một số Pod Pending nếu không có node autoscaling/capacity khác.

**Hành động:** capacity planning theo cluster, peak concurrency, priorities, node autoscaling và cost controls; namespace quota là **budget policy**, không phải hard reservation của node.

## 18. Checklist production và câu hỏi tự kiểm tra

### 18.1. Checklist triển khai ResourceQuota

1. **Xác định tenant và namespace owner** trước khi gán quota; không trộn ngân sách của nhiều nhóm không cùng trách nhiệm nếu không có lý do.
2. **Inventory toàn bộ Pod templates**, kể cả sidecars/init containers, Job, CronJob và operators có thể tạo Pod.
3. **Khai báo requests/limits có cơ sở**, dựa trên đo đạc chứ không làm nhỏ giả để tránh quota.
4. **Tính tổng `requests.cpu`/`requests.memory`** của steady state, peak HPA và concurrency Job.
5. **Tính surge khi rollout** và headroom để Pod mới có thể được tạo trước khi Pod cũ bị thay.
6. **Xem CPU/memory limits tổng**, không nhầm quota requests với giới hạn runtime.
7. **Xem Pod QoS và LimitRange defaults**, vì defaulting có thể làm quota used lớn hơn dự kiến.
8. **Tính `pods` và `count/pods` khác nhau**; Pod terminal còn tồn tại có thể ảnh hưởng object count.
9. **Giới hạn object-count phù hợp** với Deployment, Job, CronJob, ConfigMap, Secret, Service và CRD khi được hỗ trợ.
10. **Dự kiến objects nền tảng tự tạo** trong namespace, tránh hạn mức quá chặt làm lỗi bootstrap.
11. **Kiểm tra `requests.storage`/PVC count** theo StatefulSet, snapshot/restore và kế hoạch mở rộng volume.
12. **Tách ngân sách StorageClass** khi class nhanh/chậm có cost và capacity khác nhau.
13. **Cân nhắc ephemeral storage riêng** và node disk pressure, không gộp với PVC request.
14. **Không cộng nhiều ResourceQuota thành một pool**; kiểm tra từng quota/scopes áp lên request.
15. **Review `scopes`/`scopeSelector`** trước khi suy từ Used/Hard ra toàn bộ namespace.
16. **Bảo vệ quyền sửa quota**: giới hạn `create/patch/update/delete resourcequotas` và quản lý qua GitOps.
17. **Không coi namespace là sandbox bảo mật tuyệt đối**; cần RBAC, NetworkPolicy, Pod Security và admission khác.
18. **Cân đối tổng quotas với node/storage capacity**, kể cả peak đồng thời giữa nhiều namespace.
19. **Theo dõi `status.used`/`status.hard`** và báo cáo headroom; không chỉ theo dõi CPU usage thực.
20. **Theo dõi lỗi admission quota và controller Events**, nhất là `FailedCreate` ở ReplicaSet/Job.
21. **Phân biệt Pod Pending với request bị từ chối**: nếu Pod đã tồn tại thì chuyển sang scheduler/CSI/runtime analysis.
22. **Xử lý object đã hoàn thành và finalizers** theo quy trình retention; không xóa dữ liệu người khác để giải phóng quota.
23. **Kiểm thử trong sandbox** với resources nhỏ, và dùng server-side dry-run cho request vượt quota.
24. **Có quota change workflow** với owner, capacity/cost review, phê duyệt, audit và rollback.
25. **Không xóa quota/tăng hard vội khi có lỗi**, trước hết xác định nguồn vượt ngân sách và tác động phụ.
26. **Kiểm tra trạng thái sau rollout**: Pod Ready, HPA desired, Jobs completed, PVC bound và quota headroom.
27. **Đánh giá định kỳ nhu cầu thực**: quota của namespace không hoạt động có thể khác namespace peak SLO cao.
28. **Ghi rõ giới hạn của quota**: nó không bảo đảm CPU trên node, data durability, network isolation hoặc quyền truy cập API.

### 18.2. Bài tập tính toán nhanh

**Bài A — CPU request budget:**

Namespace có `requests.cpu: "2500m"`. Đang có hai Deployment: 4 Pod × 300m và 2 Pod × 400m. Một Job mới cần 700m. Giả sử không có Pod nào khác, requests tính theo số liệu trên, không có quota scope đặc biệt:

```text
Đã dùng: 4 × 300m + 2 × 400m = 2000m
Ngân sách còn: 2500m - 2000m = 500m
Job mới cần: 700m > 500m
→ Yêu cầu Pod Job có thể bị quota từ chối.
```

**Bài B — Pod count và rollout:**

Namespace quota `pods: "6"`. Deployment hiện có 6 Pod non-terminal, strategy dự kiến cần một Pod surge. Điều gì xảy ra nếu chưa xóa Pod cũ? **Gợi ý:** Pod CREATE mới có thể bị quota từ chối; cần review rollout strategy/headroom.

**Bài C — Storage budget:**

`requests.storage: 80Gi`. PVC A: 30Gi; PVC B: 20Gi; PVC C: 10Gi. Một PVC mới 25Gi có vừa không?

```text
Đã yêu cầu: 30Gi + 20Gi + 10Gi = 60Gi
Sau PVC mới: 60Gi + 25Gi = 85Gi > 80Gi
→ Có thể bị admission từ chối vì requests.storage.
```

**Bài D — Object count:**

Namespace có `count/jobs.batch: "3"`. Ba Job đều `Complete` nhưng vẫn còn object. CronJob sắp tạo Job tiếp theo. **Gợi ý:** quota object count có thể chặn Job CREATE dù Job cũ đã xong; xem retention/TTL, không chỉ `pods`.

### 18.3. Câu hỏi tự kiểm tra

1. ResourceQuota là tài nguyên namespaced hay cluster-scoped?
2. `spec.hard` khác `status.used` ở điểm nào?
3. `requests.cpu: "2"` bằng bao nhiêu millicore?
4. Memory `1Gi` có bằng `1G` chính xác không?
5. ResourceQuota kiểm soát CPU usage thực theo từng giây hay tổng requests/limits đã được khai báo/tính quota?
6. CPU request của một Pod có tự giảm khi `kubectl top` báo Pod gần như không dùng CPU không?
7. Vì sao Pod có thể qua quota nhưng vẫn `Pending`?
8. Vì sao Pod có thể bị quota từ chối khi node vẫn còn nhiều tài nguyên?
9. `limits.memory` quota có đảm bảo không container nào OOM không?
10. Khi namespace dùng quota `requests.cpu`, Pod không khai báo resource request có thể bị sao?
11. Một LimitRange có thể giúp namespace xử lý thiếu requests/limits thế nào?
12. Vì sao LimitRange default request quá lớn khiến quota hết nhanh?
13. ResourceQuota và LimitRange khác nhau về phạm vi tác động ra sao?
14. `pods` khác `count/pods` thế nào với Pod phase `Succeeded` còn tồn tại?
15. Pod `Pending` có thể chiếm `pods` quota không?
16. `count/deployments.apps: "2"` có tự bảo đảm namespace chỉ chạy tối đa 2 Pod không?
17. Vì sao một Deployment object có thể kéo theo nhiều Pod/ReplicaSet và tiêu thụ nhiều loại quota?
18. `count/jobs.batch` có giảm ngay khi Job `Complete` không?
19. `count/secrets` giới hạn loại chi phí/tài nguyên nào, có thay thế bảo mật dữ liệu Secret không?
20. `requests.storage` đo PVC requested capacity hay byte file thực đã sử dụng?
21. PVC `Pending` có thể vẫn chiếm quota storage không?
22. Tăng `spec.resources.requests.storage` của PVC có thể bị quota chặn không?
23. Vì sao một PVC có thể qua quota nhưng CSI vẫn không provision được?
24. Quota theo StorageClass có dạng key tổng quát như thế nào?
25. `requests.ephemeral-storage` khác `requests.storage` ở điểm nào?
26. Khi HPA tăng desired replicas nhưng quota `pods` đã đầy, controller nào thường nhận lỗi khi tạo Pod?
27. Vì sao rollout với `maxSurge` cần ngân sách cao hơn steady state?
28. Nếu `kubectl scale` thành công nhưng Pod mới không xuất hiện, cần đọc những Events nào?
29. StatefulSet scale lên có thể làm tăng những khoản quota nào?
30. Quota `pods` có thay thế giới hạn `CronJob.concurrencyPolicy` không?
31. `BestEffort`, `NotBestEffort` và `PriorityClass` trong quota dùng để làm gì?
32. `scopeSelector` có nghĩa tự tạo quota riêng cho bất cứ label Deployment nào không?
33. Hai ResourceQuota cùng giới hạn 2 CPU và 3 CPU trong một namespace có cộng thành 5 CPU không?
34. Nếu namespace A chưa dùng quota, namespace B có tự động mượn quota còn trống đó không?
35. ResourceQuota có tự bảo đảm tổng quota các namespace nằm trong node allocatable không?
36. Có quota `requests.cpu: 4` có nghĩa nhóm đó được dành riêng 4 CPU cores trên node không?
37. Lỗi `exceeded quota` với mã HTTP Forbidden có nhất thiết là thiếu RoleBinding không?
38. Vì sao không nên sửa tay `ResourceQuota.status.used`?
39. Vì sao quota used có thể chưa giảm ngay sau khi người dùng xóa một object?
40. `resourcequotas` nên do ai quản lý và vì sao quyền patch/delete cần giới hạn?
41. Một policy quota object count có giới hạn quyền truy cập mạng của Pod không?
42. Vì sao không nên giảm requests vô căn cứ để “qua quota”?
43. Bài lab chỉ dùng `--dry-run=server` cho hai manifest vượt quota để tránh điều gì?
44. Nếu server-side dry-run thành công bất ngờ khi nghĩ đã vượt quota, cần kiểm tra các nguồn nào?
45. Để quyết định tăng quota production, cần những dữ liệu và chủ sở hữu nào cùng review?

### 18.4. Gợi ý đáp án

1. **Namespaced**.
2. `hard` là ngân sách, `used` là phần đang được hệ thống tính.
3. **2000m**.
4. Không: `Gi` nhị phân, `G` thập phân.
5. Chủ yếu các **requests/limits khai báo** và đối tượng được tính theo resource quota model, không phải live CPU usage.
6. Không.
7. Scheduler/node/taints/affinity/capacity có thể không đủ.
8. Quota là ngân sách namespace, độc lập capacity node.
9. Không, OOM/eviction/runtime vẫn có thể xảy ra.
10. Có thể bị admission từ chối vì thiếu request để tính quota.
11. Cấp default requests/limits theo policy.
12. Nhiều Pod/container cộng dồn defaults, quota hết nhanh.
13. ResourceQuota là ngân sách tổng namespace; LimitRange giới hạn/default theo object/container/PVC được hỗ trợ.
14. `pods` đếm non-terminal Pod, `count/pods` đếm Pod objects chưa bị xóa.
15. Có, Pending chưa terminal.
16. Không; mỗi Deployment có thể có nhiều replicas.
17. Controller tạo ReplicaSet/Pod; mỗi object/request chiếm ngân sách riêng.
18. Không; Job object chưa xóa vẫn chiếm object count.
19. Số Secret objects, không thay thế RBAC/Secret protection.
20. Requested capacity, không phải actual bytes.
21. Có.
22. Có, khi tổng requested storage vượt hard.
23. CSI/StorageClass/capacity/topology/binding còn độc lập.
24. `<storage-class>.storageclass.storage.k8s.io/requests.storage` và các key storage-class quota được hỗ trợ.
25. Ephemeral storage gắn filesystem tạm của Pod/node; requests.storage là PVC.
26. ReplicaSet/controller tạo Pod nhận lỗi admission `FailedCreate`.
27. Surge cho phép tồn tại Pod cũ + mới đồng thời.
28. ReplicaSet/Deployment Events, `FailedCreate` và thông điệp quota; thêm scheduler Events nếu Pod đã tồn tại.
29. Pod count, CPU/memory requests/limits, PVC count và requested storage.
30. Không, quota không tự điều phối lần chạy chồng.
31. Chọn nhóm Pod match quota theo scope.
32. Không; scope selectors theo các scope Kubernetes hỗ trợ.
33. Không, quota được áp độc lập; request phải thỏa cả hai.
34. Không có cơ chế “mượn quota” tự động như một ngân sách toàn cluster.
35. Không.
36. Không, quota không cấp dedicated node/guaranteed physical CPU.
37. Không; admission `exceeded quota` khác RBAC denial.
38. Đó là trạng thái do hệ thống quản lý, không phải cách giải phóng resource.
39. Finalizers/object lifecycle/status controller cần thời gian hội tụ.
40. Platform/SRE/GitOps có review, vì patch/delete có thể bỏ hoặc tăng giới hạn.
41. Không; cần NetworkPolicy/CNI.
42. Scheduler/HPA/hiệu năng bị đánh lừa, có thể gây contention/eviction.
43. Không tạo thêm workload vượt ngân sách hoặc gây side effect không cần thiết.
44. Kiểm tra `spec.hard`/`status.used`, quota scopes, request attributes, namespace, admission/defaulting và trạng thái hội tụ.
45. Nhu cầu peak/HPA/rollout/Job/PVC, actual usage, node/storage capacity, chi phí và phê duyệt của application/platform/SRE owners.

### 18.5. Tổng kết

**ResourceQuota là một ngân sách cộng dồn theo namespace**. Nó kiểm soát tổng CPU/memory requests và limits, ephemeral/storage requests, số Pod và số lượng nhiều loại Kubernetes objects; việc vượt hạn mức có thể khiến API server **từ chối CREATE/UPDATE phù hợp** ngay cả khi còn capacity node. Hai khác biệt quan trọng là **`pods` (Pod chưa terminal) so với `count/pods` (Pod objects)** và **`requests.storage` của PVC so với dung lượng dữ liệu thực**. Quota cần kết hợp với LimitRange, RBAC, Pod Security, NetworkPolicy, capacity planning và đo đạc; nó **không** tự cấp node, phân chia CPU vật lý hoặc tạo security boundary toàn diện.

**Ghi nhớ:** **Đặt ResourceQuota theo peak thực tế của workload, tính cả HPA, rollout surge, Jobs và PVC, đồng thời theo dõi `status.used`/`status.hard` và controller Events.** Khi một Deployment đã được lưu nhưng Pod không xuất hiện, hãy kiểm tra `FailedCreate / exceeded quota` trước khi kết luận scheduler lỗi. Khi Pod đã tạo nhưng Pending, hãy chuyển sang năng lực node/CSI. Trong mọi trường hợp, **không xóa quota hoặc tự tăng hard để “chữa nhanh”** khi chưa phân tích ngân sách, quyền sở hữu và tác động tới những workload khác. Thực hành bằng **namespace riêng, resources nhỏ và server-side dry-run đối với request vượt quota**.
