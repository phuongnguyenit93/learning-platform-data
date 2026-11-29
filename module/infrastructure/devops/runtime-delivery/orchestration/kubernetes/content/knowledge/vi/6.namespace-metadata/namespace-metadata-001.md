# Tài nguyên có namespace và tài nguyên ở phạm vi toàn cụm

Một cluster Kubernetes có thể phục vụ nhiều ứng dụng, nhiều môi trường và nhiều đội triển khai. Để các đội có thể sử dụng những tên tài nguyên như `web`, `settings` hoặc `backend` mà không liên tục xung đột với nhau, Kubernetes cung cấp **namespace**: một phạm vi đặt tên logic cho một số loại tài nguyên. Tuy vậy, **không phải mọi tài nguyên Kubernetes đều thuộc namespace**. Các đối tượng đại diện cho hạ tầng chung như `Node`, `PersistentVolume` và bản thân đối tượng `Namespace` tồn tại ở **phạm vi toàn cụm** (*cluster-scoped*).

Trong chương **Namespace và metadata** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, phân biệt hai loại phạm vi là kỹ năng cần thiết để triển khai, cập nhật, giám sát và xử lý sự cố các workload từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling. Nếu hiểu nhầm phạm vi, bạn có thể tìm mãi không thấy Pod vừa tạo, cấp quyền rộng hơn cần thiết, tham chiếu sai Secret hoặc nghĩ hai Service cùng tên là cùng một đối tượng.

Sau bài học, bạn có thể:

- Phân biệt tài nguyên **namespaced** và **cluster-scoped**, nhận diện một số ví dụ phổ biến.
- Xác định phạm vi từ API server bằng `kubectl api-resources` thay vì đoán theo tên Kind.
- Giải thích vai trò của `metadata.name`, `metadata.namespace`, labels và các cách chọn namespace khi dùng `kubectl`.
- Triển khai cùng một manifest Deployment/Service vào hai namespace, kiểm tra định danh và cách phân giải tên Service.
- Phân biệt namespace với các cơ chế phân quyền, hạn mức tài nguyên, cách ly mạng và cô lập bảo mật.
- Tìm nguyên nhân khi một resource “biến mất”, lệnh báo `NotFound`/`Forbidden` hoặc workload bị chặn bởi quota.

## 1. Namespace là gì và giải quyết vấn đề nào?

**Namespace** là một đối tượng Kubernetes dùng để chia **phạm vi đặt tên** cho các tài nguyên có namespace trong cùng một cluster. Đối với tài nguyên namespaced, hai đối tượng có thể cùng `kind` và cùng `metadata.name` nếu nằm ở **hai namespace khác nhau**.

Ví dụ, hai đội có thể triển khai:

```text
Cluster
├── Namespace: team-a
│   ├── Deployment: web
│   ├── Service: web
│   └── ConfigMap: settings
└── Namespace: team-b
    ├── Deployment: web
    ├── Service: web
    └── ConfigMap: settings
```

`team-a/web` và `team-b/web` có thể biểu thị **hai Deployment khác nhau**, mặc dù cùng tên `web`. Tên `web` không được yêu cầu là duy nhất trên toàn cluster đối với Kind Deployment; nó chỉ phải duy nhất trong **namespace tương ứng**. Đồng thời, một Deployment và một Service vẫn có thể cùng tên `web` trong chính namespace đó vì chúng là **hai loại resource khác nhau**.

Namespace thường được dùng để:

1. **Tách phạm vi quản trị theo đội, sản phẩm hoặc môi trường**: ví dụ `team-a`, `team-b`, `staging`. Cách chia hợp lý phụ thuộc tổ chức.
2. **Giảm xung đột tên tài nguyên** khi nhiều workload cùng tồn tại trong một cluster.
3. **Khoanh vùng chính sách và quyền** cho các resource có namespace, thông qua RBAC `Role`/`RoleBinding`, `ResourceQuota`, `LimitRange` và `NetworkPolicy` khi các cơ chế tương ứng được cấu hình.
4. **Hỗ trợ quan sát và vận hành**: dùng namespace trong câu lệnh `kubectl`, dashboard, alert, phân bổ chi phí và quy trình triển khai.

**Giới hạn quan trọng:** namespace là ranh giới logic của Kubernetes API; nó **không mặc định là máy riêng, mạng riêng, cụm riêng hay ranh giới bảo mật tuyệt đối**. Các Pod ở nhiều namespace vẫn có thể được đặt trên cùng node; kết nối giữa chúng có thể được phép nếu không có chính sách mạng ngăn chặn.

## 2. Hai phạm vi tài nguyên: namespaced và cluster-scoped

### 2.1. Tài nguyên namespaced

**Namespaced resource** tồn tại trong một namespace cụ thể. Khi làm việc với nó, cần xét cả `kind`, `metadata.name` và `metadata.namespace`.

| Nhóm công việc | Kind namespaced thường gặp | Ví dụ sử dụng |
| --- | --- | --- |
| Chạy workload | `Pod`, `Deployment`, `ReplicaSet`, `StatefulSet`, `DaemonSet`, `Job`, `CronJob` | Triển khai ứng dụng, bản sao và tác vụ |
| Mạng ứng dụng | `Service`, `Ingress`, `NetworkPolicy`, `EndpointSlice` | Tìm Pod, công bố truy cập và chính sách kết nối |
| Cấu hình/định danh | `ConfigMap`, `Secret`, `ServiceAccount` | Cấu hình runtime, credential và danh tính Pod |
| Lưu trữ | `PersistentVolumeClaim` (PVC) | Yêu cầu volume cho workload trong namespace |
| Autoscaling và quota | `HorizontalPodAutoscaler`, `ResourceQuota`, `LimitRange` | Tăng giảm Pod và đặt giới hạn sử dụng |
| Phân quyền | `Role`, `RoleBinding` | Kiểm soát quyền đối với tài nguyên trong namespace |

Ví dụ, một `Secret` tên `db-password` trong namespace `team-a` **không phải** là Secret cùng tên ở `team-b`. Pod thường tham chiếu Secret/ConfigMap phục vụ cấu hình và image pull **trong namespace của chính Pod**, theo quy tắc của những API tham chiếu tương ứng.

### 2.2. Tài nguyên cluster-scoped

**Cluster-scoped resource** không thuộc namespace nào. Danh tính đối tượng thường gồm **loại tài nguyên và tên ở phạm vi cluster**; không gắn `metadata.namespace` khi khai báo.

| Kind cluster-scoped thường gặp | Ý nghĩa |
| --- | --- |
| `Namespace` | Chính đối tượng đại diện cho một namespace; namespace không nằm trong một namespace khác |
| `Node` | Worker/control-plane node được API quản lý ở phạm vi cluster |
| `PersistentVolume` (PV) | Tài nguyên volume được công bố cấp cluster, có thể được claim bởi PVC tương thích |
| `StorageClass` | Mô tả lớp cung cấp lưu trữ và các chính sách cấp phát |
| `ClusterRole`, `ClusterRoleBinding` | Định nghĩa/cấp quyền ở cấp cluster hoặc làm cơ sở để cấp quyền phạm vi hẹp |
| `CustomResourceDefinition` (CRD) | Đăng ký kiểu tài nguyên mở rộng và phạm vi cho loại đó |
| `MutatingWebhookConfiguration`, `ValidatingWebhookConfiguration` | Đăng ký admission webhook áp dụng theo cấu hình |
| `PriorityClass` | Lớp ưu tiên scheduling ở phạm vi cluster |

Một **CRD** là cluster-scoped, nhưng **các custom resource (CR) do CRD tạo ra có thể namespaced hoặc cluster-scoped**, tùy `spec.scope` của CRD. Vì vậy, không nên kết luận phạm vi của một Kind lạ chỉ dựa vào tên hoặc vì nó do operator tạo ra.

### 2.3. Những cặp dễ nhầm

| Đối tượng A | Phạm vi A | Đối tượng B | Phạm vi B | Cách hiểu đúng |
| --- | --- | --- | --- | --- |
| `Namespace` | Cluster | `Deployment` | Namespace | Namespace quản lý phạm vi tên của Deployment; bản thân Namespace không có namespace cha |
| `Node` | Cluster | `Pod` | Namespace | Pod thuộc namespace nhưng được scheduler đặt lên node chung của cluster |
| `PersistentVolume` | Cluster | `PersistentVolumeClaim` | Namespace | PVC namespaced có thể bind vào PV cluster-scoped tương thích |
| `StorageClass` | Cluster | `PersistentVolumeClaim` | Namespace | PVC chọn StorageClass, không làm StorageClass chuyển vào namespace |
| `ClusterRole` | Cluster | `RoleBinding` | Namespace | RoleBinding có thể tham chiếu ClusterRole nhưng giới hạn hiệu lực quyền namespaced vào namespace của binding |
| `ClusterRoleBinding` | Cluster | `RoleBinding` | Namespace | Hai loại binding có phạm vi cấp quyền khác nhau |

**Không phải cluster-scoped nghĩa là “mọi người đều truy cập được”**: quyền vẫn do xác thực, phân quyền RBAC và chính sách cluster quyết định. Ngược lại, tài nguyên namespaced không mặc nhiên bị cô lập khỏi truy cập từ namespace khác.

## 3. Cách xác định phạm vi từ chính API server

Không nên dựa hoàn toàn vào bảng ghi nhớ vì các bản Kubernetes và CRD có thể khác nhau. API discovery cho phép hỏi **cluster đang kết nối**.

Trước tiên, xác nhận context:

```bash
kubectl config current-context
kubectl cluster-info
```

Liệt kê tài nguyên có namespace:

```bash
kubectl api-resources --namespaced=true
```

Liệt kê tài nguyên ở phạm vi toàn cụm:

```bash
kubectl api-resources --namespaced=false
```

Hiển thị thông tin đầy đủ hơn:

```bash
kubectl api-resources -o wide
```

Đầu ra của `kubectl api-resources` thường có các cột:

```text
NAME           SHORTNAMES   APIVERSION   NAMESPACED   KIND
pods           po           v1           true         Pod
deployments    deploy       apps/v1      true         Deployment
namespaces     ns           v1           false        Namespace
nodes          no           v1           false        Node
```

Đây là **dữ liệu minh họa**; kết quả thực tế phụ thuộc cluster. **Cột `NAMESPACED`** là câu trả lời trực tiếp: `true` nghĩa là đối tượng có namespace, `false` nghĩa là đối tượng cấp cluster. Các cột `APIVERSION` và `KIND` cũng giúp chọn đúng manifest.

Một số lệnh để kiểm tra resource quen thuộc:

```bash
# Tìm tên resource và scope của API group apps
kubectl api-resources --api-group=apps

# Liệt kê đối tượng cấp cluster
kubectl get namespaces
kubectl get nodes
kubectl get storageclasses

# Liệt kê workload namespaced ở namespace hiện tại
kubectl get deployments
kubectl get pods

# Xem Pods của mọi namespace nếu RBAC cho phép
kubectl get pods --all-namespaces
```

`--all-namespaces` (viết tắt `-A`) dùng để liệt kê một loại **namespaced resource** trên toàn cluster. Quyền `list` trong một namespace chưa chắc cho phép `list` qua tất cả namespace. **`kubectl get all -A` không có nghĩa là lấy mọi loại tài nguyên Kubernetes**: `all` chỉ là một category của một số loại resource; để khám phá toàn bộ resource, sử dụng `kubectl api-resources`.

Nếu truy vấn discovery hoặc `get` báo `Forbidden`, đó có thể là lỗi quyền RBAC chứ không phải resource không tồn tại. Khi không kết nối được API server, kiểm tra context/kubeconfig và mạng trước khi suy luận về scope.

## 4. `metadata.namespace`, tên tài nguyên và cách chọn namespace

Manifest của một Deployment namespaced có thể khai báo:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: team-a
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
```

Trong ví dụ:

- `metadata.name: web` là tên **Deployment**.
- `metadata.namespace: team-a` xác định phạm vi tồn tại của Deployment; namespace đó phải tồn tại trước.
- `metadata.labels` (nếu khai báo) là nhãn hỗ trợ chọn, tìm, phân nhóm và chính sách; **không quyết định scope**. Hai resource có nhãn giống nhau ở hai namespace vẫn là hai đối tượng khác nhau.
- `spec.template.metadata.labels` là nhãn của **Pod được tạo**, có vai trò trong selector của Deployment/Service; nó không thay thế `metadata.namespace` của Deployment.

### 4.1. Ba cách xác định namespace khi dùng `kubectl`

**Cách 1 — Namespace viết trong manifest:**

```yaml
metadata:
  name: web
  namespace: team-a
```

**Cách 2 — Tham số lệnh, khi manifest không khai báo namespace:**

```bash
kubectl -n team-a get pods
kubectl -n team-a apply -f web.yaml
```

**Cách 3 — Namespace mặc định trong kubeconfig context:**

```bash
# Xem namespace của context đang chọn; có thể rỗng nếu chưa cấu hình
kubectl config view --minify -o jsonpath='{..namespace}'

# Thay namespace mặc định của CURRENT context trong kubeconfig cục bộ
kubectl config set-context --current --namespace=team-a
```

Nếu context không có namespace, các lệnh đối với tài nguyên namespaced thường dùng `default` khi bạn không chỉ rõ `-n`. Tham số `-n` giúp chọn namespace cho thao tác hiện tại. Khi manifest đã khai báo namespace cụ thể, **không nên dùng `-n` mâu thuẫn** với giá trị đó; tùy lệnh, API có thể từ chối hoặc client thực hiện hành vi không như mong đợi. Để tránh nhầm, trong CI/CD nên chọn một cách thống nhất và kiểm tra context trước khi áp dụng.

Lệnh `kubectl config set-context --current --namespace=team-a` thay đổi cấu hình **kubeconfig trên máy đang dùng**; nó không di chuyển tài nguyên nào giữa namespace và không tạo namespace. Nếu đang dùng chung kubeconfig nhiều công việc, cân nhắc truyền `-n` để giảm nhầm lẫn.

### 4.2. Scope của đối tượng khác scope của container bên trong

Trong manifest Deployment, `spec.template` là **Pod template**. Pod được ReplicaSet tạo ra sẽ nằm trong **cùng namespace** với Deployment. Kubernetes không dùng một Deployment namespaced để tự tạo Pod ở namespace khác.

Một Pod được scheduler đưa lên Node không vì vậy “chuyển” sang cluster scope. Node có thể đồng thời chạy Pod từ nhiều namespace, ví dụ:

```text
Node worker-1 (cluster-scoped)
├── Pod team-a/web-...
├── Pod team-b/api-...
└── Pod kube-system/coredns-...
```

Không thể “đổi namespace” một Deployment/Pod đã tồn tại bằng cách sửa `metadata.namespace` tại chỗ. Thông thường phải tạo đối tượng tương ứng trong namespace mới, kiểm tra dependencies (Secret, ConfigMap, PVC, ServiceAccount, quyền) và quản lý chuyển lưu lượng/trạng thái; cần cân nhắc di chuyển dữ liệu.

## 5. Namespace mặc định và namespace hệ thống

Một cluster Kubernetes thường có sẵn các namespace:

| Namespace | Mục đích điển hình | Lưu ý |
| --- | --- | --- |
| `default` | Namespace dùng khi chưa chỉ định namespace khác | Không phải vùng cô lập đặc biệt hoặc mặc định an toàn cho mọi team |
| `kube-system` | Chứa thành phần hệ thống Kubernetes và add-on | Không nên dùng làm nơi triển khai ứng dụng thực hành |
| `kube-public` | Chứa resource có thể được cấu hình để nhiều người, kể cả người chưa xác thực trong một số tình huống, đọc | Không nên đặt Secret hoặc dữ liệu nhạy cảm dựa vào tên namespace |
| `kube-node-lease` | Chứa đối tượng Lease phục vụ heartbeat/trạng thái node | Phục vụ cơ chế nội bộ; không dùng cho workload thông thường |

Các namespace hệ thống có thể bổ sung hoặc thay đổi tùy bản phân phối và nhà cung cấp. Nên tạo **namespace thực hành riêng** để dễ quan sát và dọn dẹp, thay vì áp dụng bài tập vào `default` hoặc `kube-system`.

Namespace có thể mang nhãn/annotation:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo-blue
  labels:
    environment: training
    owner: learning-team
  annotations:
    description: "Namespace for Kubernetes learning exercises"
```

Nhãn có thể được các policy hoặc công cụ quản trị dùng để chọn namespace; annotation thường dành cho metadata không dùng làm selector. Nhãn **tự nó không kích hoạt quyền RBAC, quota, hạn chế mạng hoặc cơ chế cách ly**: cần controller/chính sách thực sự sử dụng nhãn đó.

## 6. Thực hành: cùng tên Deployment và Service ở hai namespace

Mục tiêu là quan sát rằng **cùng manifest và cùng tên** có thể tạo ra hai nhóm workload độc lập về định danh API. Ví dụ yêu cầu cluster thử nghiệm có `kubectl` hoạt động, quyền tạo namespace/Deployment/Service/Pod và worker node kéo được image công khai. Nếu không có quyền tạo namespace, thay các lệnh tạo bằng hai namespace thử nghiệm do quản trị viên cấp.

### 6.1. Tạo hai namespace thử nghiệm

```bash
kubectl config current-context
kubectl create namespace demo-blue
kubectl create namespace demo-green

kubectl get namespaces demo-blue demo-green
```

Không chạy `create` nếu namespace cùng tên đã tồn tại và chứa workload của người khác. Chọn tên riêng phù hợp cluster của bạn và nhất quán thay tên trong toàn bộ ví dụ nếu cần.

### 6.2. Một manifest dùng cho cả hai namespace

Tạo file `web-lab.yaml` **không khai báo `metadata.namespace`**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-web
  labels:
    app: demo-web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: demo-web
  template:
    metadata:
      labels:
        app: demo-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: demo-web
  labels:
    app: demo-web
spec:
  type: ClusterIP
  selector:
    app: demo-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Triển khai:

```bash
# Kiểm tra manifest với API server trước khi lưu
kubectl -n demo-blue apply --dry-run=server -f web-lab.yaml
kubectl -n demo-green apply --dry-run=server -f web-lab.yaml

# Tạo cùng Kind và tên trong hai namespace
kubectl -n demo-blue apply -f web-lab.yaml
kubectl -n demo-green apply -f web-lab.yaml
```

**Vì sao không xung đột?** Cả hai lần apply tạo `Deployment/demo-web` và `Service/demo-web`, nhưng mỗi đối tượng thuộc namespace riêng. Đây là hai workload khác nhau, không phải một Deployment được chia sẻ cho cả hai namespace.

### 6.3. Quan sát trạng thái và metadata

```bash
kubectl -n demo-blue rollout status deployment/demo-web --timeout=120s
kubectl -n demo-green rollout status deployment/demo-web --timeout=120s

kubectl -n demo-blue get deployments,services,pods -o wide
kubectl -n demo-green get deployments,services,pods -o wide

# Xem namespace ngay trong kết quả, nếu danh tính có quyền list tất cả
kubectl get deployments -A
kubectl get pods -A

# Xem metadata.namespace của một đối tượng cụ thể
kubectl -n demo-blue get deployment demo-web \
  -o jsonpath='{.metadata.namespace}{" / "}{.metadata.name}{"\n"}'
```

Kết quả mong đợi sau khi rollout thành công:

| Namespace | Kind | Tên | Ý nghĩa |
| --- | --- | --- | --- |
| `demo-blue` | Deployment | `demo-web` | Quản lý một Pod trong `demo-blue` |
| `demo-blue` | Service | `demo-web` | Tìm Pod có label `app: demo-web` trong `demo-blue` |
| `demo-green` | Deployment | `demo-web` | Quản lý một Pod khác trong `demo-green` |
| `demo-green` | Service | `demo-web` | Tìm Pod có label phù hợp trong `demo-green` |

Đối chiếu thêm endpoint của hai Service:

```bash
kubectl -n demo-blue get endpointslices \
  -l kubernetes.io/service-name=demo-web
kubectl -n demo-green get endpointslices \
  -l kubernetes.io/service-name=demo-web
```

Hai Service có cùng selector `app: demo-web` **không gộp Pod của hai namespace**. Selector của Service thông thường tìm Pod **trong chính namespace của Service**. Địa chỉ ClusterIP và backend EndpointSlice riêng giúp bạn thấy sự khác biệt.

### 6.4. Tên DNS của Service ở hai namespace

Trong cluster dùng miền mặc định `cluster.local`, hai Service có tên DNS đầy đủ khác nhau:

```text
demo-web.demo-blue.svc.cluster.local
demo-web.demo-green.svc.cluster.local
```

Pod trong namespace `demo-blue` thường có thể dùng tên ngắn `demo-web` để gọi Service cùng namespace. Từ `demo-green`, muốn gọi Service của `demo-blue` nên dùng tên đủ phần namespace như `demo-web.demo-blue` hoặc tên miền đầy đủ. **Miền DNS của cluster có thể khác `cluster.local`**, cần kiểm tra cấu hình cụm nếu tên đầy đủ không phân giải.

Các namespace **không tự chặn traffic chéo nhau**. Nếu NetworkPolicy, service mesh, firewall hoặc cơ chế khác không giới hạn, một Pod ở `demo-green` vẫn có thể kết nối đến Service trong `demo-blue` qua tên DNS thích hợp. Việc truy cập thành công còn phụ thuộc port, NetworkPolicy, CNI và trạng thái ứng dụng.

### 6.5. Dọn dẹp trong phạm vi bài tập

Xóa **đúng các đối tượng** đã tạo trước:

```bash
kubectl -n demo-blue delete -f web-lab.yaml
kubectl -n demo-green delete -f web-lab.yaml
```

Chỉ xóa namespace nếu **chính bạn vừa tạo riêng cho bài này**, đã xác minh không chứa tài nguyên khác hoặc dữ liệu cần giữ:

```bash
kubectl delete namespace demo-blue demo-green
```

Xóa namespace có thể kéo theo xóa nhiều đối tượng namespaced, nên không thực hiện theo thói quen trên cluster dùng chung.

## 7. Namespace không đồng nghĩa với cô lập bảo mật

Namespace giúp phân chia phạm vi, nhưng **quyền, network và tài nguyên** là các lớp chính sách riêng phải cấu hình phù hợp.

| Mục tiêu | Cơ chế Kubernetes liên quan | Điều không tự xảy ra khi tạo Namespace |
| --- | --- | --- |
| Phân quyền truy cập API | `Role`, `RoleBinding`, `ClusterRole`, `ClusterRoleBinding` | Người dùng không tự bị giới hạn chỉ đọc namespace của mình |
| Giới hạn số Pod/CPU/RAM khai báo | `ResourceQuota`, `LimitRange` | Không tự có quota hoặc default requests/limits |
| Hạn chế kết nối đến/đi từ Pod | `NetworkPolicy` và CNI hỗ trợ enforcement | Không tự chặn kết nối xuyên namespace |
| Quy định bảo mật Pod | Pod Security Admission, policy admission phù hợp | Không tự cấm container đặc quyền hoặc hostPath |
| Tách tài nguyên máy tính | Node pool, taints/tolerations, affinity, quota và scheduling | Pod của hai namespace không tự được đặt trên các node khác nhau |
| Quản lý dữ liệu riêng | Secret/PVC/RBAC/storage backend/backup và chính sách hạ tầng | Không tự mã hóa, sao lưu hoặc cô lập volume vật lý |

### 7.1. RBAC: quyền theo namespace và quyền toàn cụm

Giả sử đội A chỉ được xem Deployment trong `demo-blue`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-reader
  namespace: demo-blue
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: deployment-reader-binding
  namespace: demo-blue
subjects:
  - kind: ServiceAccount
    name: viewer
    namespace: demo-blue
roleRef:
  kind: Role
  name: deployment-reader
  apiGroup: rbac.authorization.k8s.io
```

Ví dụ này chỉ minh họa chính sách: cần tạo `ServiceAccount/viewer` trong `demo-blue` riêng nếu muốn áp dụng binding. `RoleBinding` giới hạn hiệu lực của Role vào **namespace chứa binding**. Để tái sử dụng bộ quy tắc quyền, RoleBinding có thể tham chiếu **ClusterRole**; khi đó các quyền cho namespaced resource vẫn được cấp **trong namespace của RoleBinding**. Ngược lại, **ClusterRoleBinding** thường cấp các quyền mà ClusterRole mô tả ở phạm vi toàn cluster, tùy resource/verb.

Kiểm tra quyền của danh tính hiện tại:

```bash
kubectl auth can-i get deployments -n demo-blue
kubectl auth can-i list pods -n demo-green
kubectl auth can-i get nodes
```

Lệnh `kubectl auth can-i` kiểm tra quyền **Kubernetes API**, không xác nhận quyền truy cập registry, cơ sở dữ liệu hay kết nối mạng giữa Pod.

### 7.2. Quota và LimitRange trong namespace

`ResourceQuota` có thể đặt ngưỡng tổng số Pod hoặc tổng tài nguyên yêu cầu trong namespace. Ví dụ **minh họa, không áp dụng lên namespace dùng chung nếu chưa đánh giá workload**:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: demo-blue
spec:
  hard:
    pods: "10"
    requests.cpu: "2"
    requests.memory: 2Gi
```

`LimitRange` có thể áp dụng default/min/max cho tài nguyên container/Pod/PVC theo loại được hỗ trợ. Các cơ chế này **không tạo thêm CPU/RAM thực tế**: scheduler vẫn phải tìm node có tài nguyên phù hợp. Khi quota bị vượt, API có thể từ chối tạo Pod và Deployment không đạt số replica mong muốn.

Quan sát:

```bash
kubectl -n demo-blue get resourcequota
kubectl -n demo-blue describe resourcequota
kubectl -n demo-blue get limitrange
```

### 7.3. NetworkPolicy phải được cấu hình và thực thi

`NetworkPolicy` là một resource **namespaced**. Chính sách có `podSelector` để chọn Pod **trong namespace của NetworkPolicy**; `namespaceSelector` có thể được dùng trong rule để chọn nguồn hoặc đích ở namespace khác. Việc enforcement phụ thuộc CNI/network plugin của cluster có hỗ trợ NetworkPolicy hay không.

Ví dụ **chỉ để đọc**, chính sách sau nếu được áp dụng sẽ chọn tất cả Pod trong namespace `demo-blue` và không cho phép ingress nào tới các Pod đó (trừ các trường hợp ngoại lệ do dataplane/implementation áp dụng):

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress
  namespace: demo-blue
spec:
  podSelector: {}
  policyTypes:
    - Ingress
```

Không áp dụng chính sách “deny all” vào workload thật nếu chưa đánh giá luồng truy cập; có thể làm gián đoạn dịch vụ. Chính sách trên tập trung vào **ingress**, không tự đặt **egress default-deny**. NetworkPolicy không thay thế RBAC, TLS hoặc kiểm soát người dùng ứng dụng.

## 8. Các quan hệ xuyên namespace cần hiểu đúng

### 8.1. Secret, ConfigMap và ServiceAccount

Pod trong `demo-blue` không thể dùng một tham chiếu Secret thông thường như `secretKeyRef` để truy cập trực tiếp Secret cùng tên ở `demo-green`. Tương tự, `imagePullSecrets` và phần lớn tham chiếu cấu hình Pod được phân giải trong **namespace của Pod**. Nếu cần sử dụng credential tại nhiều namespace, hãy triển khai cơ chế đồng bộ cấp phát Secret được quản lý, giới hạn quyền và xoay vòng thay vì giả định Secret có phạm vi toàn cluster.

ServiceAccount cũng là namespaced. Khi tạo một Pod trong `demo-blue`, `serviceAccountName` tham chiếu ServiceAccount thuộc `demo-blue`; RoleBinding có thể tham chiếu một subject ServiceAccount của namespace khác nếu chính sách cấp quyền được định nghĩa rõ, nhưng bản thân ServiceAccount không “di chuyển” theo binding.

### 8.2. Storage: PVC theo namespace, PV theo cluster

`PersistentVolumeClaim` (PVC) được tạo trong namespace của workload; `PersistentVolume` (PV) là tài nguyên cluster-scoped. Một PVC được bind vào một PV tương thích, theo StorageClass, access mode, capacity và topology. Một PV đã bind thường không thể đồng thời bind tùy ý cho các PVC độc lập ở hai namespace.

```mermaid
flowchart LR
    subgraph A["Namespace demo-blue"]
       P["Pod app"]
       C["PVC data"]
       P --> C
    end
    subgraph CL["Cluster / storage backend"]
       PV["PV volume-01"]
       SC["StorageClass fast"]
    end
    C -->|"bind"| PV
    C -. "chọn lớp lưu trữ" .-> SC
```

Nếu xóa namespace và PVC, việc **giữ hay xóa dữ liệu vật lý** còn tùy vào `persistentVolumeReclaimPolicy` và nhà cung cấp lưu trữ. Không coi việc xóa namespace là thao tác dọn dẹp dữ liệu an toàn hoặc có thể đảo ngược. Với dữ liệu quan trọng, cần backup và thử restore trước mọi thay đổi liên quan.

### 8.3. Cluster resources được workload namespaced dùng chung

Pod của bất kỳ namespace nào có thể được scheduler xem xét để chạy trên node phù hợp, trừ khi có ràng buộc hoặc chính sách ngăn cản. Pod có thể tham chiếu StorageClass, PriorityClass và các cơ chế toàn cluster mà API cho phép. Vì vậy, phân chia namespace không tự chia node theo team, không bảo đảm chống tác động “noisy neighbor” và không bảo đảm một namespace được dành sẵn dung lượng node.

### 8.4. Service discovery và truy cập xuyên namespace

Service là namespaced. Từ một Pod ở namespace khác, dùng **tên có kèm namespace** để phân giải chính xác Service:

```text
http://demo-web.demo-blue:80/
http://demo-web.demo-blue.svc.cluster.local:80/
```

Ví dụ này giả định tên DNS cluster domain là `cluster.local`. Việc phân giải DNS chỉ tìm ra endpoint logic, không tự cho phép truy cập khi network policy, firewall, proxy, service mesh hoặc ứng dụng có kiểm soát khác.

## 9. Những lỗi thường gặp khi nhầm scope

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xác minh |
| --- | --- | --- |
| `kubectl get pod web` báo `NotFound` dù Pod tồn tại | Đang ở sai namespace, hoặc `web` không phải tên Pod thực tế | `kubectl get pods -n <namespace>`, hoặc `-A` nếu có quyền |
| `kubectl apply -f ...` tạo tài nguyên vào `default` | Thiếu `metadata.namespace` và context không đặt namespace khác | Kiểm tra namespace trong manifest, context và `-n` |
| API báo namespace không tồn tại | Namespace chưa tạo hoặc gõ sai tên | `kubectl get namespaces` và kiểm tra tên chính xác |
| YAML Node/PV chứa `metadata.namespace` | Đã hiểu nhầm resource cấp cluster là namespaced | `kubectl api-resources --namespaced=false`, sửa manifest |
| `Forbidden` khi `get -A` | Có quyền đọc từng namespace nhưng không có quyền list trên toàn cluster | `kubectl auth can-i list pods -A`; hỏi phạm vi quyền phù hợp |
| Deployment không tạo đủ Pod, Events báo `exceeded quota` | ResourceQuota trong namespace bị vượt | `kubectl -n <namespace> describe resourcequota`, Events/describe ReplicaSet |
| Pod không tìm thấy Secret/ConfigMap | Secret/ConfigMap ở namespace khác hoặc tên tham chiếu sai | `kubectl get secret/configmap -n <namespace>`, kiểm tra Pod spec |
| Service tồn tại nhưng không có backend | Selector không khớp nhãn Pod cùng namespace hoặc Pod chưa Ready | `kubectl get pods --show-labels -n ...` và `get endpointslices -n ...` |
| Pod giữa hai namespace vẫn kết nối được | Chưa có NetworkPolicy phù hợp hoặc CNI không thực thi | Kiểm tra policy, phạm vi selector và tính năng network plugin |
| Namespace bị kẹt `Terminating` | Có finalizer/tài nguyên còn chờ cleanup hoặc controller phụ thuộc chưa xong | `kubectl describe namespace`, API conditions/finalizers, log controller |

**Lệnh điều tra theo thứ tự:**

```bash
# 1. Đúng cluster và namespace?
kubectl config current-context
kubectl config view --minify -o jsonpath='{..namespace}'
kubectl get namespaces

# 2. Resource này có namespace không?
kubectl api-resources --namespaced=true

# 3. Resource nằm ở đâu? Cần quyền list phù hợp
kubectl get deployments -A
kubectl -n demo-blue get deployment demo-web -o yaml

# 4. Có bị quota/policy hoặc selector ảnh hưởng?
kubectl -n demo-blue get resourcequota,limitrange
kubectl -n demo-blue get networkpolicy
kubectl -n demo-blue get pods --show-labels
kubectl -n demo-blue get endpointslices \
  -l kubernetes.io/service-name=demo-web
```

Trong thực tế, “không tìm thấy” có thể do tên Pod được sinh bởi ReplicaSet, sai namespace, Kind sai, resource đã bị thay thế hoặc chưa có quyền xem. Hãy đọc rõ lỗi `NotFound`, `Forbidden` hay lỗi truy cập API để xác định nhóm nguyên nhân trước.

### 9.1. Xóa namespace là thao tác có phạm vi rộng

`kubectl delete namespace <name>` yêu cầu xóa đối tượng Namespace và thường kích hoạt quá trình xóa các tài nguyên namespaced bên trong qua cơ chế controller/garbage collection. Trạng thái `Terminating` có thể kéo dài nếu finalizer hoặc API extension không hoạt động. **Không xóa cưỡng bức finalizer để “dọn nhanh”** nếu chưa hiểu ảnh hưởng, vì có thể để lại tài nguyên bên ngoài cluster hoặc dữ liệu không được thu hồi đúng cách.

Tài nguyên **cluster-scoped** như Node, StorageClass, CRD không bị xóa chỉ vì một namespace bị xóa. Dữ liệu thực tế liên quan PV hoặc dịch vụ cloud vẫn phụ thuộc quy tắc reclaim và thành phần tích hợp của cluster. Hãy điều tra và có kế hoạch phục hồi trước khi xử lý namespace mắc kẹt.

## 10. Thiết kế namespace cho môi trường làm việc thực tế

Không có một mô hình đặt namespace áp dụng cho mọi tổ chức. Có thể đặt theo **đội**, **ứng dụng**, **môi trường** hoặc kết hợp chúng, miễn là ranh giới quyền và vận hành rõ ràng.

Ví dụ:

```text
app-catalog-dev
app-catalog-staging
app-catalog-prod
team-payments-dev
team-payments-prod
```

Khi thiết kế, cần giải đáp:

1. **Ai sở hữu namespace và workload?** Dùng tên nhất quán, labels/annotations và quy trình tạo/xóa.
2. **Ai được làm gì?** Dùng Role/RoleBinding theo nhu cầu; cấp ClusterRoleBinding chỉ khi thực sự cần quyền rộng.
3. **Quota bao nhiêu?** Tính dựa vào requests/limits, tải cực đại và sức chứa node; thêm LimitRange nếu phù hợp.
4. **Traffic nào được phép?** Thiết kế NetworkPolicy theo luồng dịch vụ, cân nhắc DNS và lối ra cần thiết.
5. **Credential/dữ liệu thuộc ai?** Thiết kế quyền Secret, ServiceAccount, PVC, backup và quy trình xoay vòng riêng.
6. **Mức độ cô lập cần đến đâu?** Với môi trường nhiều tenant không tin cậy nhau hoặc yêu cầu pháp lý/kiểm soát cao, có thể cần **cluster hoặc node pool riêng** và các biện pháp bổ sung ngoài namespace.
7. **Làm thế nào đo lường và khắc phục sự cố?** Chuẩn hóa logs/metrics theo namespace, owner và workload; có runbook cho quota, scheduling, networking, image pull và rollout.

Namespace là một lớp tổ chức rất hữu ích khi đi cùng chính sách và quan sát phù hợp. Thiết kế tốt giúp ứng dụng nhiều đội cùng vận hành an toàn trên cluster mà không nhầm lẫn tài nguyên hoặc quyền.

## 11. Bài tập tự kiểm tra

1. Vì sao `Namespace` là cluster-scoped trong khi `Deployment` là namespaced? Hai Deployment cùng tên có thể đồng thời tồn tại trong hai namespace không?
2. Lệnh nào cho biết một Kind bất kỳ có phải namespaced không, kể cả khi Kind đó do CRD định nghĩa?
3. Một Pod thuộc `team-a` được scheduler đặt lên `worker-2`. Node này có thuộc namespace `team-a` không?
4. Vì sao `kubectl get pods` và `kubectl get pods -A` có thể cho số lượng kết quả khác nhau? Khi nào `-A` bị từ chối?
5. `RoleBinding` trong `team-a` tham chiếu một ClusterRole có quy tắc `get/list pods`. Quyền đọc Pod được cấp trong phạm vi nào?
6. Nếu Service ở `team-a` có selector `app: web`, nó có chọn Pod `app: web` trong `team-b` không? Từ `team-b` gọi Service `web` của `team-a` qua DNS như thế nào?
7. Vì sao namespace mới tạo không tự bảo vệ Pod khỏi các kết nối từ namespace khác?
8. Khi xóa namespace chứa một PVC đã bind PV, có chắc cả PV và dữ liệu vật lý bị xóa cùng lúc không?
9. Một Deployment muốn chạy ba Pod nhưng namespace đã chạm `ResourceQuota`. Sự cố xuất hiện ở lớp nào và kiểm tra bằng lệnh gì?

**Gợi ý đáp án:** (1) Namespace đại diện một phạm vi đặt tên trên toàn cluster; Deployment được định danh trong namespace, nên có thể trùng tên ở namespace khác. (2) `kubectl api-resources --namespaced=true/false`. (3) Không; Node thuộc cluster, Pod thuộc namespace. (4) Lệnh đầu xem namespace đang chọn, `-A` xem nhiều namespace và cần quyền tương ứng. (5) Trong namespace của RoleBinding đối với namespaced resource. (6) Không; Service thông thường chỉ chọn Pod cùng namespace; dùng `web.team-a` hoặc FQDN phù hợp. (7) Cần NetworkPolicy/CNI và các chính sách bảo mật khác. (8) Không; phải xét reclaim policy, controller và storage backend. (9) API admission/quota có thể từ chối tạo Pod; xem Events, `kubectl describe resourcequota -n ...` và ReplicaSet.

**Ghi nhớ:** **Tài nguyên namespaced = Kind + namespace + tên; tài nguyên cluster-scoped = Kind + tên trong cluster.** Trước khi triển khai hoặc gỡ lỗi, hãy hỏi API server về phạm vi, kiểm tra context và namespace, rồi xác minh các lớp **RBAC → quota → scheduling → networking → readiness** tương ứng. Namespace làm rõ **nơi tài nguyên tồn tại**, còn khả năng vận hành an toàn cần được bảo đảm bằng chính sách và kiểm thử thực tế.
