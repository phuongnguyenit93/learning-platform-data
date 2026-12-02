# Cấu trúc manifest với `apiVersion`, `kind`, `metadata`, `spec` và `status`

> **Chương: API và đối tượng.** Trong mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học tìm hiểu cách Kubernetes điều phối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling; sau đó triển khai, cập nhật, giám sát, khắc phục sự cố workload theo **trạng thái mong muốn** và các nguyên tắc vận hành an toàn. Bài này đặt nền tảng để đọc, viết và kiểm tra các đối tượng Kubernetes qua API.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện cấu trúc manifest YAML và ý nghĩa của `apiVersion`, `kind`, `metadata`, `spec`, `status`.
2. Chọn đúng **API group/version** và **kind**, hiểu sự khác nhau giữa tài nguyên có namespace và tài nguyên toàn cụm.
3. Giải thích cách `metadata.labels`, `metadata.annotations`, `spec.selector` liên kết các đối tượng; phân biệt **trạng thái mong muốn** với **trạng thái quan sát được**.
4. Đọc ví dụ Deployment và Service, nhận biết các trường do người dùng khai báo và các trường do API server/controller quản lý.
5. Dùng `kubectl` kiểm tra schema, xác thực manifest, xem thay đổi dự kiến và quan sát trạng thái sau khi áp dụng.

## 1. Manifest và Kubernetes API object là gì?

Kubernetes quản lý hệ thống thông qua **API objects**. Mỗi object đại diện cho một tài nguyên như Pod, Deployment, Service hoặc ConfigMap. **Manifest** là tệp khai báo mô tả object muốn tạo hoặc cập nhật, thông dụng nhất ở định dạng YAML (Kubernetes API cũng làm việc với JSON).

Một manifest thường mô tả **trạng thái mong muốn**. Sau khi yêu cầu được chấp nhận, API server lưu đối tượng; các controller, scheduler, kubelet và các thành phần liên quan quan sát rồi thực hiện thay đổi để đưa hệ thống về gần trạng thái đó. Kubernetes không chỉ chạy các dòng YAML theo thứ tự như một script.

Ví dụ khung tổng quát:

```yaml
apiVersion: <group/version-hoac-v1>
kind: <LoaiDoiTuong>
metadata:
  name: <ten-doi-tuong>
  namespace: <namespace-neu-co>
  labels:
    app: <nhan-ung-dung>
spec:
  # Cấu hình mong muốn, nếu loại tài nguyên có trường spec
  ...
```

Các giá trị trong dấu `<...>` chỉ là **chỗ điền dữ liệu**, không phải YAML dùng để triển khai. Khung trên không thể áp dụng nguyên xi: cấu trúc bên dưới `spec` phụ thuộc từng `kind`; một số tài nguyên, chẳng hạn ConfigMap, lưu nội dung trong `data` thay vì `spec`.

| Trường ở cấp gốc | Công dụng | Ai thường cung cấp/quản lý? |
|---|---|---|
| `apiVersion` | Xác định phiên bản API và API group chứa kiểu tài nguyên. | Tác giả manifest chọn theo API được cluster hỗ trợ. |
| `kind` | Định danh **loại đối tượng** cần tạo, ví dụ `Deployment`, `Service`. | Tác giả manifest. |
| `metadata` | Định danh, namespace, nhãn, chú thích và một số metadata hệ thống. | Tác giả khai báo `name`, `namespace`, `labels`, `annotations`; API server/controller cấp thêm các trường quản lý vòng đời. |
| `spec` | Mô tả **mong muốn** của tài nguyên, với cấu trúc riêng theo `kind`. | Người dùng, công cụ triển khai hoặc controller sở hữu các trường cấu hình liên quan. Không phải loại nào cũng có `spec`. |
| `status` | Phản ánh thông tin **quan sát được**, thường do controller và thành phần vận hành cập nhật. | Kubernetes cập nhật theo tiến trình thực thi; thông thường không khai báo trong manifest ứng dụng. Không phải loại nào cũng có `status`. |

Không phải manifest nào cũng chứa đủ năm trường. `apiVersion`, `kind` và `metadata` là phần nhận diện quen thuộc của một đối tượng Kubernetes; `spec` và `status` có hay không, chứa những gì, phụ thuộc **schema của tài nguyên**.

## 2. `apiVersion`: chọn đúng nhóm API và phiên bản

`apiVersion` cho API server biết phải dùng schema nào để diễn giải object. Có hai hình thức phổ biến:

- **Nhóm API lõi (core group):** ghi trực tiếp `v1`, ví dụ Pod, Service, ConfigMap, Secret.
- **Nhóm API được đặt tên:** ghi `ten-nhom/phien-ban`, ví dụ `apps/v1` cho Deployment hoặc `batch/v1` cho Job.

| `apiVersion` | `kind` minh họa | Vai trò |
|---|---|---|
| `v1` | `Pod`, `Service`, `ConfigMap` | Các tài nguyên thuộc nhóm API lõi. |
| `apps/v1` | `Deployment`, `StatefulSet`, `DaemonSet` | Các controller quản lý workload. |
| `batch/v1` | `Job`, `CronJob` | Công việc thực thi hữu hạn hoặc theo lịch. |
| `networking.k8s.io/v1` | `Ingress`, `NetworkPolicy` | Các tài nguyên liên quan networking. |
| `rbac.authorization.k8s.io/v1` | `Role`, `RoleBinding` | Phân quyền truy cập API. |
| `autoscaling/v2` | `HorizontalPodAutoscaler` | Tự động thay đổi số replica dựa trên các metric. |

`apiVersion` **không phải** phiên bản cluster, phiên bản ứng dụng hoặc tag container image. Ví dụ Deployment có thể dùng `apiVersion: apps/v1` trong khi container sử dụng `image: nginx:1.27`; hai thông tin này độc lập. Một API version từng được hỗ trợ có thể bị ngừng phục vụ ở các phiên bản Kubernetes mới; đừng sao chép manifest cũ mà không kiểm tra API thực tế.

Khi làm việc với một cluster, có thể truy vấn những gì nó đang phục vụ:

```bash
kubectl api-versions
kubectl api-resources
kubectl api-resources --api-group=apps
kubectl explain deployment --api-version=apps/v1
```

Một số công cụ dùng chữ **GVK** (Group, Version, Kind) để chỉ bộ ba nhận diện schema của đối tượng. Với `apiVersion: v1`, group là chuỗi rỗng (core group). **Kind** là tên loại như `Deployment`, còn **resource name** dùng trong API/`kubectl` thường có dạng số nhiều như `deployments`.

## 3. `kind`: đối tượng nào sẽ được quản lý?

`kind` trả lời câu hỏi “Kubernetes đang đọc đối tượng gì?”. Một vài kiểu thường gặp:

| `kind` | Được dùng khi |
|---|---|
| `Pod` | Mô tả đơn vị chạy một hoặc nhiều container chia sẻ mạng và storage của Pod. |
| `Deployment` | Quản lý nhiều Pod bản sao, cập nhật và rollback thông qua ReplicaSet. |
| `Service` | Cung cấp tên/địa chỉ truy cập ổn định để hướng lưu lượng đến các endpoint được chọn. |
| `ConfigMap` | Lưu dữ liệu cấu hình không bí mật dạng key-value. |
| `Secret` | Lưu dữ liệu nhạy cảm qua API (cần kết hợp RBAC, chính sách mã hóa và quản trị truy cập thích hợp). |
| `PersistentVolumeClaim` | Yêu cầu dung lượng lưu trữ theo lớp và thuộc tính được hỗ trợ. |

Tên `kind` phân biệt chữ hoa/chữ thường theo schema: viết `kind: Deployment`, không viết `kind: deployments`. Cùng một tên gần giống có thể mang ý nghĩa khác nếu khác `apiVersion`; **CustomResourceDefinition (CRD)** còn có thể bổ sung `kind` do nền tảng tự định nghĩa. Vì vậy không đoán cấu trúc `spec` chỉ từ tên gọi.

## 4. `metadata`: định danh và thông tin đi kèm

```yaml
metadata:
  name: web-demo
  namespace: demo
  labels:
    app.kubernetes.io/name: web-demo
    app.kubernetes.io/component: frontend
    environment: lab
  annotations:
    example.com/owner-team: platform
```

### 4.1 `name`, `namespace` và phạm vi tài nguyên

- `metadata.name` là tên của object trong phạm vi tương ứng. Với đa số tài nguyên có namespace, đối tượng được phân biệt bởi **loại tài nguyên + namespace + name**; ở cấp API, group cũng góp phần xác định loại tài nguyên. Tên thường phải theo các quy tắc DNS mà từng loại áp dụng.
- `metadata.namespace` xác định namespace chứa object **nếu đó là tài nguyên namespaced**. Cùng một tên Deployment có thể xuất hiện ở hai namespace khác nhau.
- Một số tài nguyên có phạm vi **cluster-scoped**, ví dụ `Node`, `Namespace`, `PersistentVolume`, `ClusterRole`; chúng **không thuộc** một namespace và không khai báo `metadata.namespace`.
- Nếu một tài nguyên namespaced không chỉ định namespace, thao tác `kubectl` thường dùng namespace trong context hiện tại hoặc `default` tùy context; nên đặt namespace rõ ràng khi triển khai cần tính lặp lại.

`metadata.generateName` cho phép API server sinh một tên khi tạo object bằng thao tác phù hợp, nhưng không phải cách thay thế trực tiếp cho `name` trong quy trình `kubectl apply` khai báo thông thường. Đừng dùng `generateName` nếu bài toán yêu cầu quản lý ổn định một object theo tên.

### 4.2 `labels` và `annotations` khác nhau ở đâu?

| `metadata.labels` | `metadata.annotations` |
|---|---|
| Cặp key/value ngắn, dùng để **nhóm, lọc và lựa chọn** đối tượng. | Metadata bổ sung dành cho người dùng, công cụ và controller, như ghi chú hoặc thông tin tích hợp. |
| Có thể được truy vấn qua `-l` và dùng trong `labelSelector`. | Không dùng làm bộ chọn nhãn thông thường. |
| Ví dụ: `app: web-demo`, `environment: lab`. | Ví dụ: `example.com/owner-team: platform`, mô tả build hoặc tài liệu liên quan. |

Trong YAML, giá trị của label và annotation cần phù hợp schema chuỗi; nếu giá trị giống số hoặc boolean, hãy ghi trong dấu nháy khi cần đảm bảo nó được hiểu là chuỗi. Không đưa mật khẩu, token hay khóa bí mật vào labels/annotations vì metadata có thể hiển thị rộng rãi qua API và hệ thống quan sát.

### 4.3 Metadata do hệ thống sinh

Khi chạy `kubectl get ... -o yaml`, bạn có thể thấy các trường **không có trong manifest đã viết**:

| Trường | Ý nghĩa khái quát |
|---|---|
| `metadata.uid` | Định danh duy nhất của **lần tồn tại** của object; xóa và tạo lại cùng tên sẽ có UID khác. |
| `metadata.resourceVersion` | Phiên bản nội bộ dùng cho đồng bộ/watch và kiểm soát cập nhật đồng thời; không phải số phiên bản để người dùng tự tăng. |
| `metadata.generation` | Thế hệ thể hiện các thay đổi cấu hình mong muốn theo quy tắc của loại tài nguyên; đặc biệt hữu ích khi so với `status.observedGeneration` nếu có. |
| `metadata.creationTimestamp` | Thời điểm tạo object. |
| `metadata.managedFields` | Theo dõi việc quản lý/chiếm hữu các trường bởi các field manager trong cơ chế API tương ứng. |
| `metadata.ownerReferences` | Quan hệ sở hữu giúp garbage collector xử lý tài nguyên phụ thuộc theo các quy tắc Kubernetes. |
| `metadata.finalizers` | Ngăn việc hoàn tất xóa object cho tới khi quy trình dọn dẹp liên quan được hoàn thành. |

Không nên sao chép toàn bộ dữ liệu `kubectl get -o yaml` vào manifest Git: những trường server-managed như `uid`, `resourceVersion`, `managedFields`, `creationTimestamp` và `status` thường không phải phần cấu hình mong muốn để dùng lại.

## 5. `spec`: mô tả trạng thái mong muốn

Nội dung `spec` là **hợp đồng cấu hình** dành riêng cho từng `kind`:

- Với **Deployment**, `spec.replicas` định số replica mong muốn, `spec.selector` chọn Pod do Deployment quản lý, `spec.template` là mẫu Pod mà controller tạo. Bên trong `spec.template.spec` mới chứa các trường như `containers`, `volumes`, `serviceAccountName`, các ràng buộc scheduling.
- Với **Pod**, `spec.containers` mô tả container chạy trong Pod; không có cấu trúc lồng `template` như Deployment.
- Với **Service**, `spec.selector` chọn Pod có nhãn phù hợp, `spec.ports` mô tả cổng Service và đích, `spec.type` chọn cách phơi bày Service.
- Với **PersistentVolumeClaim**, `spec.resources.requests.storage`, `spec.accessModes` và `spec.storageClassName` liên quan nhu cầu lưu trữ.

Không phải mọi trường trong `spec` đều sửa tự do sau khi tạo: một số có tính **immutable** hoặc bị giới hạn cập nhật, ví dụ `spec.selector` của Deployment `apps/v1`. Nếu thay nhãn định danh của ứng dụng, cần đánh giá cả bộ chọn trước khi đổi.

**Cẩn thận với cách đặt trường:** `spec.replicas` của Deployment khác với `spec.template.spec.containers`; nếu để `containers` trực tiếp dưới `Deployment.spec`, manifest sai schema. YAML có thụt lề hợp lệ vẫn có thể không hợp lệ đối với Kubernetes API.

## 6. `status`: trạng thái mà hệ thống quan sát được

`status` phản ánh việc Kubernetes **đã thực hiện đến đâu** so với `spec`; nó được cập nhật qua các vòng đối soát và không nhất thiết thay đổi tức thời sau khi `kubectl apply` thành công.

| Manifest mong muốn (`spec`) | Trạng thái quan sát (`status`) |
|---|---|
| `Deployment.spec.replicas: 3` | Deployment có thể báo `status.readyReplicas: 2` trong lúc Pod thứ ba chưa sẵn sàng. |
| Mẫu Pod `spec.template.spec.containers` chỉ định image mới. | Controller cập nhật ReplicaSet/Pod dần dần; `status.conditions` mô tả tiến trình và lỗi. |
| Pod có container và cấu hình chạy hợp lệ. | `Pod.status.phase`, `Pod.status.conditions` và `containerStatuses` cho biết thông tin điều hành quan sát được. |
| PVC yêu cầu dung lượng lưu trữ. | PVC có thể ở `Pending` hoặc `Bound`, tùy tình trạng cấp phát và gắn volume. |

Nhiều tài nguyên có **status subresource** (`/status`) để thành phần được cấp quyền cập nhật trạng thái độc lập với cấu hình mong muốn. Vì vậy **không nên thêm `status` vào manifest ứng dụng rồi kỳ vọng `kubectl apply` sẽ ép Kubernetes coi object là Ready**. Dữ liệu `status` chỉ có ý nghĩa khi hiểu nguồn cập nhật và thời điểm quan sát.

Một số controller dùng `status.observedGeneration` để ghi nhận generation cấu hình mà chúng đã quan sát/xử lý. Nếu `metadata.generation` lớn hơn `status.observedGeneration`, controller có thể chưa bắt kịp thay đổi mới; nhưng **bằng generation không bảo đảm workload đã sẵn sàng** — còn cần xem `conditions`, `readyReplicas` và sức khỏe thật của ứng dụng. Không phải mọi kind đều có trường `observedGeneration`.

### Dòng đối soát từ `spec` đến `status`

```mermaid
flowchart LR
    A["Manifest YAML\napiVersion + kind + metadata + spec"] --> B["kubectl / API request"]
    B --> C["API server\nAuthn/Authz + admission + validation"]
    C --> D["Lưu object trong etcd"]
    D --> E["Controller / scheduler / kubelet"]
    E --> F["Workload và trạng thái thực tế"]
    F --> G["Cập nhật status qua API"]
    G --> D
    D -.->|watch và đối soát tiếp| E
```

API server có thể áp dụng **defaulting** và các admission policy khi nhận object, nên dữ liệu đọc lại có thể có thêm giá trị mặc định. Controller liên tục quan sát sự chênh lệch giữa trạng thái mong muốn và thực tế; đây là cơ chế trung tâm của Kubernetes, đồng thời giải thích vì sao vừa `apply` xong chưa chắc Pod hoặc Service đã sẵn sàng phục vụ.

## 7. Ví dụ hoàn chỉnh: một Deployment và một Service

Giả sử namespace `demo` **đã tồn tại** và bạn muốn ứng dụng web chạy hai Pod, truy cập nội bộ qua Service tên `web-demo`. Manifest sau là một tệp `web-demo.yaml` chứa **hai tài liệu YAML**, ngăn cách bằng `---`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
  namespace: demo
  labels:
    app: web-demo
    environment: lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web-demo
  template:
    metadata:
      labels:
        app: web-demo
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web-demo
  namespace: demo
  labels:
    app: web-demo
spec:
  type: ClusterIP
  selector:
    app: web-demo
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

Điểm cần đọc đúng:

1. Deployment dùng `apps/v1`, Service dùng `v1`: **mỗi tài liệu YAML là một API object** với GVK riêng; hai object được phép cùng tên `web-demo` trong một namespace vì khác loại tài nguyên.
2. `Deployment.spec.replicas: 2` là số Pod mong muốn; Deployment controller quản lý ReplicaSet và Pod để tiến tới số đó.
3. `Deployment.spec.selector.matchLabels.app` phải khớp với nhãn `spec.template.metadata.labels.app`; nếu không, Deployment không thể quản lý đúng Pod. Nhãn ở **Deployment.metadata.labels** chỉ gắn lên bản thân Deployment, không tự truyền xuống Pod.
4. `Service.spec.selector.app` chọn **các Pod** mang `app: web-demo`; nó không dùng `metadata.labels` của Deployment làm bộ chọn trực tiếp.
5. `containerPort: 80` là thông tin cổng của container; `Service.spec.ports[].port: 80` là cổng Service; `targetPort: http` trỏ đến **cổng có tên `http`** trong Pod. `ClusterIP` cung cấp điểm truy cập nội bộ trong cluster.
6. `readinessProbe` báo Pod có sẵn sàng nhận lưu lượng hay chưa. Pod chưa Ready thường không được đưa vào tập endpoint sẵn sàng của Service trong cấu hình thông thường.
7. Không có `status` trong cả hai tài liệu: Kubernetes sẽ tự cập nhật trạng thái thực tế sau khi API chấp nhận yêu cầu.

Trong môi trường thật, nên chốt image theo digest, quy định đầy đủ tài nguyên, bảo mật container, chính sách rollout và lựa chọn Storage/Network theo yêu cầu; ví dụ trên ưu tiên minh họa chính xác **vị trí các trường**.

### Minh họa thông tin trạng thái được trả về

Giả sử Deployment đã chạy ổn định, một phần kết quả của `kubectl get deployment web-demo -n demo -o yaml` **có thể** giống dưới đây (số liệu và các trường thay đổi theo thời điểm/cluster):

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
  namespace: demo
  generation: 1
spec:
  replicas: 2
  # ... selector, template và các trường khác ...
status:
  observedGeneration: 1
  replicas: 2
  readyReplicas: 2
  availableReplicas: 2
  conditions:
    - type: Available
      status: "True"
      reason: MinimumReplicasAvailable
```

Đây là **trích đoạn minh họa**, không phải manifest cần áp dụng. Nếu rollout chưa hoàn thành, `status.readyReplicas` có thể nhỏ hơn `spec.replicas`, `observedGeneration` có thể chậm hơn `metadata.generation`, và `conditions` sẽ cho biết các dấu hiệu liên quan. Với Service, status có thể rất ít thông tin khi dùng `ClusterIP`, còn loại `LoadBalancer` có thể được cập nhật `status.loadBalancer` sau khi cấp địa chỉ.

## 8. Đọc schema và kiểm tra trước khi triển khai

Thao tác bên dưới được chia rõ giữa **kiểm tra** và **thay đổi cluster**. Luôn kiểm tra context đang dùng trước khi áp dụng manifest; ví dụ yêu cầu namespace `demo` tồn tại và bạn có quyền truy cập tương ứng.

**Bước 1 — Xác định cluster/context và schema (chỉ đọc):**

```bash
kubectl config current-context
kubectl get namespace demo
kubectl explain deployment.spec --api-version=apps/v1
kubectl explain deployment.spec.template.spec.containers --api-version=apps/v1
kubectl explain service.spec --api-version=v1
```

Nếu `kubectl get namespace demo` cho biết namespace chưa tồn tại, hãy **tạo trước khi kiểm tra với API server**, nhưng chỉ trên cluster lab bạn được phép thay đổi:

```bash
kubectl create namespace demo
```

Nếu không có quyền tạo namespace, hãy dùng namespace lab đã được cấp và sửa `metadata.namespace` tương ứng trong cả hai tài liệu YAML.

**Bước 2 — Kiểm tra manifest cục bộ và thông qua API server:**

```bash
# Kiểm tra tạo object thử ở phía client; không lưu object vào cluster.
kubectl apply --dry-run=client -f web-demo.yaml -o yaml

# Kiểm tra qua API server (bao gồm validation/admission tùy môi trường),
# không lưu thay đổi bền vững; vẫn cần quyền và namespace hợp lệ.
kubectl apply --dry-run=server -f web-demo.yaml

# Xem khác biệt dự kiến. Mã thoát 1 có thể chỉ ra có sự khác biệt.
kubectl diff -f web-demo.yaml
```

`--dry-run=client` không thể thay thế toàn bộ kiểm tra của API server, webhook, quota hay chính sách của cluster. `--dry-run=server` có thể thất bại nếu admission webhook không hỗ trợ dry-run hoặc quyền RBAC không đủ; việc dry-run qua API cũng không chứng minh ứng dụng chạy khỏe sau triển khai.

**Bước 3 — Chỉ thực hiện trên môi trường lab được phép thay đổi:**

```bash
# Tạo/cập nhật hai object được khai báo.
kubectl apply -f web-demo.yaml

# Chờ Deployment rollout theo giới hạn thời gian đã chọn.
kubectl rollout status deployment/web-demo -n demo --timeout=120s
```

`kubectl apply` là thao tác **ghi** có thể thay đổi workload thật; tuyệt đối đối chiếu context/namespace và xem diff trước khi áp dụng trên cluster quan trọng.

**Bước 4 — Quan sát trạng thái sau triển khai (chỉ đọc):**

```bash
kubectl get deployment web-demo -n demo -o wide
kubectl get deployment web-demo -n demo -o yaml
kubectl describe deployment web-demo -n demo
kubectl get pods -n demo -l app=web-demo -o wide
kubectl get service web-demo -n demo -o yaml
kubectl get endpointslices -n demo -l kubernetes.io/service-name=web-demo
```

`kubectl get -o yaml` cho thấy **object hiện tại** từ API, gồm các trường mặc định và trạng thái hệ thống; `kubectl describe` tóm tắt trạng thái/sự kiện hỗ trợ chẩn đoán; `EndpointSlice` giúp quan sát endpoint được Service sử dụng. Các lệnh không trực tiếp đo chất lượng phản hồi của ứng dụng nên cần bổ sung kiểm thử phù hợp.

## 9. Các lỗi phổ biến khi viết manifest

| Triệu chứng | Nguyên nhân có thể gặp | Cách kiểm tra/sửa |
|---|---|---|
| `no matches for kind ... in version ...` | Sai `kind`, dùng `apiVersion` không được phục vụ, hoặc CRD chưa được cài. | Dùng `kubectl api-resources`, `kubectl api-versions`, đối chiếu GVK tài nguyên. |
| API báo `unknown field`, `strict decoding error` hoặc lỗi kiểu dữ liệu. | Sai thụt lề, sai vị trí trường (`containers` nhầm cấp), tên field hoặc kiểu giá trị. | `kubectl explain` theo đường dẫn và kiểm tra schema với server-side dry-run. |
| `namespaces "demo" not found` | Namespace đích chưa tồn tại. | Kiểm tra `kubectl get ns demo`; tạo trong môi trường được phép hoặc đổi namespace đúng. |
| Deployment có `READY 0/2` dù apply thành công. | Pod chưa Ready, image không kéo được, thiếu tài nguyên, selector/template sai hoặc lỗi ứng dụng. | Kiểm tra `kubectl describe deployment/pod`, Pod events, logs, readiness và quota. |
| Service tồn tại nhưng không có endpoint sẵn sàng. | `Service.spec.selector` không khớp nhãn Pod, Pod chưa Ready hoặc sai namespace. | So sánh `spec.selector` với nhãn Pod và đọc EndpointSlice. |
| Sửa `status` trong tệp nhưng không thay đổi tình trạng thật. | `status` do hệ thống quản lý, không phải lệnh buộc Pod trở thành Ready. | Sửa nguyên nhân tại `spec`/hạ tầng/ứng dụng, rồi quan sát controller cập nhật trạng thái. |
| Cập nhật Deployment bị từ chối vì trường bất biến. | Đổi `spec.selector` sau khi object đã tạo. | Xác định trường immutable và lập kế hoạch thay đổi tài nguyên phù hợp; tránh xóa/tạo lại tùy tiện. |
| Manifest sao chép từ `get -o yaml` chứa metadata lạ. | Copy cả `uid`, `resourceVersion`, `managedFields`, `status`. | Chỉ giữ các trường cấu hình cần quản lý; để API server cấp lại metadata hệ thống. |

### Quy tắc rà soát nhanh trước khi `apply`

1. **Đúng GVK:** `apiVersion` và `kind` có được API server hỗ trợ và thuộc đúng tài nguyên cần tạo?
2. **Đúng danh tính:** `metadata.name` và `metadata.namespace` có đúng môi trường, có bỏ namespace với cluster-scoped object?
3. **Đúng schema:** các khóa trong `spec` có nằm đúng đường dẫn, đúng kiểu và đúng điều kiện cập nhật không?
4. **Đúng liên kết:** các selector có khớp nhãn Pod/template, tên cổng Service có khớp tên cổng container?
5. **Đúng quyền và chính sách:** tài khoản thao tác có RBAC phù hợp, request có qua validation/admission/quota không?
6. **Đúng cách quan sát:** sau triển khai sẽ kiểm tra `status`, conditions, events và sức khỏe ứng dụng bằng gì?

## 10. Câu hỏi tự luyện

1. `apiVersion: apps/v1` khác gì `image: nginx:1.27`? Vì sao `Deployment` không khai báo với `apiVersion: v1`?
2. Trong một Deployment, điểm khác nhau giữa `metadata.labels`, `spec.selector.matchLabels` và `spec.template.metadata.labels` là gì?
3. Có thể khai báo `status.readyReplicas: 3` để buộc ba Pod sẵn sàng không? Vì sao?
4. Một Service có `selector: {app: frontend}`, còn các Pod chỉ có `app: backend`. Điều gì xảy ra và cần sửa phần nào?
5. Vì sao `kubectl apply --dry-run=server` thành công vẫn chưa chứng minh rollout và endpoint ứng dụng hoạt động tốt?
6. ConfigMap có nhất thiết phải có `spec` và `status` như Deployment không?

**Gợi ý đáp án:** (1) `apps/v1` là schema API của Deployment, còn `nginx:1.27` là image tag; Deployment thuộc nhóm `apps`. (2) Nhãn trên Deployment định danh chính Deployment; selector chọn Pod; nhãn trên Pod template phải khớp selector. (3) Không, controller cập nhật status theo trạng thái quan sát. (4) Service không chọn được các Pod đó; cần thống nhất nhãn Pod và selector đúng ý đồ. (5) Dry-run kiểm tra yêu cầu API, chưa chạy containers, readiness hay lưu lượng thật. (6) Không: ConfigMap thường dùng `data`/`binaryData` và không có `spec`/`status` như Deployment.

## Kết luận

Khi đọc một manifest, hãy đi theo thứ tự: **`apiVersion` + `kind` cho biết kiểu API**, **`metadata` cho biết danh tính và các nhãn**, **`spec` khai báo điều mong muốn** nếu kiểu đó hỗ trợ, còn **`status` phản ánh điều Kubernetes quan sát được** nếu kiểu đó cung cấp. Đọc đúng ranh giới này giúp triển khai lặp lại, phân tích chênh lệch giữa cấu hình và thực tế, và vận hành workload an toàn trên Kubernetes.
