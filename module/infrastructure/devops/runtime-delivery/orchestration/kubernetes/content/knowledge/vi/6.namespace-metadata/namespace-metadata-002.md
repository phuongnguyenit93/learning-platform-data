# Tạo namespace và tổ chức môi trường, nhóm hoặc ứng dụng

> **Chương: Namespace và metadata.** Mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` giúp nắm cơ chế Kubernetes điều phối Pod, Deployment và Service, cùng networking, lưu trữ, scheduling, RBAC và autoscaling. Bài này hướng dẫn phân chia tài nguyên theo môi trường, nhóm và ứng dụng để triển khai, cập nhật, giám sát, xử lý sự cố workload theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích namespace phân chia **phạm vi tên** và tài nguyên Kubernetes như thế nào, nhận ra giới hạn của namespace trong cách ly bảo mật và hạ tầng.
2. Chọn quy ước tổ chức namespace theo **môi trường**, **nhóm** hoặc **ứng dụng**, đánh giá ưu điểm và hệ quả khi dùng kết hợp.
3. Tạo namespace bằng `kubectl` hoặc manifest YAML, đặt nhãn/annotation và triển khai workload vào đúng namespace.
4. Truy cập và chẩn đoán Deployment, Pod, ConfigMap và Service trong nhiều namespace; hiểu cách phân giải DNS và phạm vi tham chiếu.
5. Áp dụng các lớp quản trị thường đi cùng namespace như **RBAC**, **ResourceQuota**, **LimitRange** và **NetworkPolicy**; tránh nhầm namespace với một biên giới bảo mật tuyệt đối.
6. Xây dựng quy trình đặt tên, cấp quyền, giới hạn tài nguyên, quan sát, bàn giao và dọn dẹp namespace an toàn.

## 1. Namespace là gì và giải quyết vấn đề nào?

**Namespace** là tài nguyên Kubernetes giúp tổ chức các tài nguyên có phạm vi namespace (*namespaced resources*) trong cùng một cluster. Namespace tạo ra một phạm vi tên riêng: có thể có Deployment `web` trong `commerce-dev` và một Deployment khác cũng tên `web` trong `commerce-prod`, vì đó là hai đối tượng ở **hai namespace khác nhau**.

Kubernetes thường dùng namespace để hỗ trợ nhiều nhóm hoặc nhiều hệ thống cùng chia sẻ một cluster, phân quyền riêng, quản lý quota, áp dụng chính sách và lọc dữ liệu giám sát. Namespace **không tạo cluster mới**, không tự cung cấp node/CPU riêng, không tự tách mạng hay dữ liệu và không đồng nghĩa với ranh giới an ninh hoàn chỉnh.

```mermaid
flowchart TB
    C["Một Kubernetes cluster\nControl plane và hạ tầng dùng chung"]
    C --> D["Namespace commerce-dev\nDeployment web, Service web, ConfigMap"]
    C --> S["Namespace commerce-staging\nDeployment web, Service web"]
    C --> P["Namespace commerce-prod\nDeployment web, Service web, PVC"]
```

Sơ đồ mô tả ba namespace **trong cùng cluster**. Dù tên tài nguyên không xung đột, control plane, node pool, mạng nền, storage backend và các thành phần cấp cluster vẫn có thể là tài nguyên chung. Muốn cách ly mạnh hơn có thể cần node pool riêng, chính sách mạng, admission, RBAC, giới hạn tài nguyên hoặc **cluster riêng**.

### 1.1 Tài nguyên nào thuộc namespace?

| Có phạm vi namespace | Có phạm vi toàn cluster (*cluster-scoped*) |
|---|---|
| `Pod`, `Deployment`, `StatefulSet`, `DaemonSet` | `Node`, `Namespace` |
| `Service`, `Ingress`, `NetworkPolicy` | `PersistentVolume`, `StorageClass` |
| `ConfigMap`, `Secret`, `ServiceAccount` | `ClusterRole`, `ClusterRoleBinding` |
| `Role`, `RoleBinding`, `ResourceQuota`, `LimitRange` | `CustomResourceDefinition` (CRD) |
| `PersistentVolumeClaim` (PVC), `Job`, `CronJob` | Một số tài nguyên do CRD định nghĩa có thể là cluster-scoped |

Đừng suy ra phạm vi chỉ từ `kind` nếu đang dùng **custom resources**: mỗi CRD quy định `spec.scope` là `Namespaced` hoặc `Cluster`. Có thể kiểm tra trực tiếp API mà cluster đang phục vụ:

```bash
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
kubectl api-resources -o wide
```

Đối tượng cluster-scoped như `Node` hoặc chính `Namespace` **không** khai báo `metadata.namespace`; lệnh `kubectl -n ...` không biến nó thành đối tượng namespaced. Ngược lại, một `Deployment` hoặc `ConfigMap` thuộc **một** namespace cụ thể, và tên đầy đủ cần hiểu theo loại tài nguyên + namespace + tên.

### 1.2 Những namespace thường có sẵn

| Namespace | Công dụng thông thường | Khuyến nghị |
|---|---|---|
| `default` | Namespace mặc định của nhiều thao tác khi chưa chỉ định namespace. | Hạn chế đưa ứng dụng production vào đây; dùng namespace rõ ràng để tránh thao tác nhầm. |
| `kube-system` | Chứa nhiều thành phần hoặc add-on hệ thống của Kubernetes. | Không tùy tiện sửa/xóa; phụ thuộc cách cluster được triển khai. |
| `kube-public` | Có thể chứa dữ liệu công khai với phạm vi đọc cụ thể tùy quyền và đối tượng. | Không coi đây là nơi mặc định cho ứng dụng. |
| `kube-node-lease` | Chứa Lease phục vụ thông tin heartbeat của node. | Không dùng cho workload ứng dụng. |

Tùy môi trường, có thể xuất hiện namespace do nhà cung cấp, operator hoặc nền tảng tạo thêm. Hãy nhận diện người sở hữu trước khi thay đổi. Một namespace không chứa trực tiếp máy chủ/VM; `Node` vẫn là tài nguyên cấp cluster.

## 2. Nên tổ chức namespace theo môi trường, nhóm hay ứng dụng?

Một chiến lược tốt cần trả lời: ai sở hữu namespace, vòng đời triển khai nào cần tách, ai có quyền cập nhật, chính sách/quota được áp vào đâu và môi trường nào phải cách ly khỏi phần còn lại.

### 2.1 Ba cách tổ chức phổ biến

| Cách tổ chức | Ví dụ | Phù hợp khi | Đánh đổi |
|---|---|---|---|
| **Theo môi trường** | `development`, `staging`, `production` | Ít nhóm, chính sách và chu kỳ triển khai phân theo môi trường. | Nhiều ứng dụng trong một namespace có thể chia sẻ quota/quyền và ảnh hưởng nhau; khó quy trách nhiệm. |
| **Theo nhóm** | `team-commerce`, `team-search` | Mỗi nhóm tự quản một tập workload và quyền truy cập của mình. | Dev và prod của cùng nhóm có thể trộn trong một namespace; quy trình bảo vệ prod trở nên khó hơn. |
| **Theo ứng dụng/dịch vụ** | `checkout`, `catalog`, `billing` | Cần ownership, quan sát, chính sách riêng theo hệ thống. | Có thể lẫn môi trường nếu không có quy ước; số namespace tăng. |
| **Kết hợp các chiều** | `commerce-dev`, `commerce-staging`, `commerce-prod` hoặc `checkout-prod` | Nhiều nhóm/môi trường cùng cluster, muốn RBAC/quota/network policy rõ ràng. | Cần quy tắc đặt tên và tự động hóa, tránh tạo quá nhiều namespace không có người sở hữu. |

Không có quy ước duy nhất đúng cho mọi tổ chức. Với hệ thống có nhiều nhóm và nhiều môi trường, **namespace theo đơn vị sở hữu + môi trường** thường là điểm xuất phát dễ vận hành; với ứng dụng lớn cần chính sách độc lập, có thể tách thêm theo ứng dụng. Quyết định phụ thuộc mức độ tin cậy giữa nhóm, sự cố có thể chấp nhận, số lượng workload, quota và cơ chế cấp quyền.

### 2.2 Ví dụ một sơ đồ sở hữu

Giả sử nhóm `commerce` phụ trách `web` và `checkout`:

| Namespace | Chủ sở hữu | Mục đích | Chính sách đề xuất |
|---|---|---|---|
| `commerce-dev` | Nhóm Commerce | Thử tính năng, tích hợp hằng ngày. | Quota nhỏ, quyền cập nhật cho nhóm, vòng đời ngắn, dữ liệu thử. |
| `commerce-staging` | Nhóm Commerce và QA | Kiểm thử trước triển khai. | Tăng tương đồng với prod, quyền triển khai giới hạn, môi trường kiểm thử ổn định. |
| `commerce-prod` | Nhóm Commerce và vận hành | Chạy workload phục vụ người dùng. | RBAC chặt, quota rõ, NetworkPolicy có kiểm thử, giám sát/cảnh báo, backup và quy trình thay đổi. |
| `search-dev`, `search-prod` | Nhóm Search | Phạm vi sở hữu tương tự cho hệ thống tìm kiếm. | Chính sách theo nhu cầu từng workload. |

Lưu ý: tách `commerce-prod` khỏi `commerce-dev` trong cùng cluster **vẫn chia sẻ khả năng xảy ra sự cố ở control plane, node, mạng và các add-on**. Nếu prod cần mức cô lập cao (yêu cầu an toàn, tuân thủ, blast radius, SLA, quyền cluster-admin độc lập), hãy đánh giá **cluster riêng** cho prod thay vì chỉ đổi tên namespace.

### 2.3 Quy tắc tên và metadata nhất quán

Tên namespace nên ngắn gọn, dễ đọc, tránh đổi thường xuyên, dùng chữ thường, số và dấu gạch ngang theo ràng buộc tên DNS mà API server áp dụng; ví dụ `commerce-dev`, `commerce-prod`, `payments-staging`. Không dùng tên mang nội dung bí mật, định danh cá nhân hay những giá trị thường xuyên thay đổi như tag image.

Một hệ thống nhãn/annotation mẫu:

| Metadata | Ví dụ | Mục đích |
|---|---|---|
| `platform.example.com/team` | `commerce` | Xác định nhóm chịu trách nhiệm. |
| `platform.example.com/environment` | `dev`, `staging`, `prod` | Phân loại chính sách và dashboard theo môi trường. |
| `app.kubernetes.io/part-of` | `storefront` | Xác định nhóm hệ thống nghiệp vụ liên quan. |
| `platform.example.com/cost-center` | `cc42` | Hỗ trợ tổng hợp chi phí hoặc phân bổ nguồn lực nếu công cụ sử dụng nhãn. |
| `platform.example.com/owner-contact` (annotation) | `commerce-oncall` | Ghi mã kênh/bộ phận hỗ trợ, tránh ghi thông tin nhạy cảm. |

Các khóa `platform.example.com/...` ở đây là **quy ước minh họa**, phải được thay bằng domain/key mà tổ chức kiểm soát và áp dụng nhất quán. **Nhãn không tự cấp quyền hoặc cưỡng chế quota**: cần RBAC, admission, policy và công cụ quản trị đọc nhãn đó thì nó mới có tác dụng vận hành. Người có quyền sửa nhãn namespace cũng có thể ảnh hưởng những chính sách dựa vào nhãn; vì vậy phải kiểm soát quyền thay đổi nhãn nhạy cảm.

## 3. Tạo namespace: cách khai báo và cách thao tác

Kubernetes hỗ trợ tạo namespace trực tiếp bằng `kubectl`, nhưng với môi trường cần quản trị nhất quán nên lưu manifest trong Git để có lịch sử thay đổi và cơ chế review.

### 3.1 Tạo nhanh bằng `kubectl`

Trước hết xác minh đang trỏ đúng cluster:

```bash
kubectl config current-context
kubectl get namespaces

# Chỉ chạy trên cluster/lab mà bạn được phép tạo tài nguyên:
kubectl create namespace commerce-dev

kubectl get namespace commerce-dev
kubectl describe namespace commerce-dev
```

Lệnh `kubectl create namespace` **ghi lên cluster**; nếu namespace cùng tên đã tồn tại, lệnh tạo có thể trả lỗi `AlreadyExists`. Khi cần quản trị lâu dài, dùng manifest với `kubectl apply` thay vì chạy lại `create` mỗi lần.

### 3.2 Khai báo namespace bằng YAML

Lưu nội dung sau thành `namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: commerce-dev
  labels:
    platform.example.com/team: commerce
    platform.example.com/environment: dev
    app.kubernetes.io/part-of: storefront
  annotations:
    platform.example.com/owner-contact: commerce-oncall
```

Chạy kiểm tra trước rồi mới áp dụng:

```bash
kubectl apply --dry-run=server -f namespace.yaml
kubectl diff -f namespace.yaml

# Lệnh sau tạo/cập nhật namespace thật:
kubectl apply -f namespace.yaml

kubectl get namespace commerce-dev --show-labels
kubectl get namespaces -l platform.example.com/team=commerce
kubectl get namespace commerce-dev -o yaml
```

`Namespace` là **cluster-scoped** nên không thêm `metadata.namespace` vào `namespace.yaml`. Ở đây `kubectl apply` có thể tạo namespace chưa tồn tại hoặc cập nhật các trường người dùng quản lý của namespace đã có; nếu đã `create` từ bước trước thì `apply` dùng để đưa nhãn/annotation vào trạng thái mong muốn.

`--dry-run=server` cần kết nối và quyền tương ứng, phụ thuộc admission webhook/policy; `kubectl diff` so sánh dự kiến và có thể trả mã thoát `1` khi có khác biệt. Cả hai không xác nhận rằng những workload sẽ chạy khỏe sau khi tạo namespace. Không `apply` lên cluster production chỉ để thử bài học.

### 3.3 Namespace có trạng thái không?

Đối tượng Namespace cũng có `metadata`, `spec` và `status` do Kubernetes quản lý. Khi hoạt động bình thường, `status.phase` thường là `Active`; khi bị yêu cầu xóa và đang dọn tài nguyên phụ thuộc, namespace có thể ở `Terminating`.

```bash
kubectl get namespace commerce-dev -o jsonpath='{.status.phase}'
kubectl describe namespace commerce-dev
```

Không sửa thủ công `status` để ép namespace hoạt động, và không xóa finalizer chỉ vì thấy trạng thái `Terminating`: phải điều tra tài nguyên còn tồn tại, APIService/CRD liên quan và controller chịu trách nhiệm dọn dẹp.

## 4. Đưa workload vào đúng namespace

Một namespace chỉ có ích khi **các tài nguyên liên quan được tạo đúng chỗ**. Namespace không tự chuyển Pod hoặc Service đang ở `default` sang namespace mới.

### 4.1 Manifest thực hành: ConfigMap, Deployment và Service

Giả sử đã có `commerce-dev`, lưu tệp `web.yaml` sau. Manifest chứa ba đối tượng trong **cùng namespace**; các ví dụ image và giới hạn tài nguyên được dùng để minh họa, cần điều chỉnh theo chính sách cluster thật.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: web-settings
  namespace: commerce-dev
data:
  FEATURE_MODE: "demo"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: commerce-dev
  labels:
    app.kubernetes.io/name: web
    platform.example.com/team: commerce
spec:
  replicas: 2
  selector:
    matchLabels:
      app: commerce-web
  template:
    metadata:
      labels:
        app: commerce-web
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
          env:
            - name: FEATURE_MODE
              valueFrom:
                configMapKeyRef:
                  name: web-settings
                  key: FEATURE_MODE
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: commerce-dev
spec:
  type: ClusterIP
  selector:
    app: commerce-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Đọc các mối liên hệ:

- `metadata.namespace: commerce-dev` được đặt ở **cấp metadata của từng đối tượng**, không phải ở cấp `Deployment.spec` hay `spec.template.spec`.
- Pod do Deployment tạo sẽ thuộc **cùng namespace với Deployment**. `spec.template.metadata.labels.app: commerce-web` phải khớp bộ chọn của Deployment và Service.
- ConfigMap `web-settings` được container tham chiếu qua `configMapKeyRef`. Với kiểu tham chiếu này, ConfigMap phải nằm **cùng namespace với Pod**; không thể thay bằng tên của một ConfigMap cùng tên ở `commerce-staging`.
- `Service` tên `web` chọn Pod có nhãn `app: commerce-web` trong namespace `commerce-dev`; Service không dùng selector để chọn Pod của namespace khác.
- `Deployment` và `Service` có thể cùng `name: web` trong một namespace vì chúng thuộc **hai loại tài nguyên khác nhau**.

### 4.2 Kiểm tra rồi triển khai trên lab

```bash
# Đảm bảo namespace tồn tại và đúng context.
kubectl config current-context
kubectl get namespace commerce-dev

# Dry-run trước khi ghi tài nguyên.
kubectl apply --dry-run=server -f web.yaml
kubectl diff -f web.yaml

# Chỉ áp dụng trên cluster lab được phép thay đổi.
kubectl apply -f web.yaml
kubectl rollout status deployment/web -n commerce-dev --timeout=120s
```

Nếu lệnh `kubectl apply -n commerce-dev -f web.yaml` có cờ `-n`, cờ đó phải **phù hợp** với `metadata.namespace` đã khai báo. Để pipeline lặp lại và khó áp dụng nhầm, nên thống nhất cách xác định namespace, tránh phụ thuộc namespace mặc định của context.

### 4.3 Quan sát đúng namespace

```bash
kubectl get deployments,services,configmaps -n commerce-dev
kubectl get pods -n commerce-dev -l app=commerce-web -o wide
kubectl describe deployment web -n commerce-dev
kubectl get service web -n commerce-dev -o yaml
kubectl get endpointslices -n commerce-dev -l kubernetes.io/service-name=web

# Tìm Pod trên toàn cluster theo quyền hiện có.
kubectl get pods --all-namespaces -o wide
```

`kubectl get all -n commerce-dev` **không** liệt kê mọi tài nguyên (ví dụ không đầy đủ ConfigMap, Secret, NetworkPolicy, RoleBinding, PVC). Khi kiểm kê hoặc kiểm tra cấp quyền, nên chỉ rõ các `kind` cần xem hoặc dùng API discovery để xác định tài nguyên có thể đọc.

### 4.4 Namespace mặc định của context và cờ `-n`

```bash
# Truy vấn rõ ràng và chỉ đọc:
kubectl get deployments -n commerce-dev

# Thao tác này ghi vào kubeconfig của máy người vận hành:
kubectl config set-context --current --namespace=commerce-dev

# Các lệnh không có -n về sau sẽ dùng namespace đã chọn trong context.
kubectl get deployments
```

`kubectl config set-context` **không tạo hay di chuyển tài nguyên cluster**; nó đổi namespace mặc định của context trong cấu hình client. Điều này tiện cho thao tác thủ công nhưng dễ gây nhầm môi trường nếu quên đã đổi context. Script, CI/CD và hướng dẫn sản xuất nên chỉ định context/namespace minh bạch qua cơ chế cấu hình được review; khi quan trọng, kiểm tra cả `current-context` trước khi chạy lệnh ghi.

## 5. Truy cập giữa các namespace: Service, DNS và tài nguyên phụ thuộc

**Tách tên không đồng nghĩa chặn kết nối.** Trong mạng Kubernetes thông thường, Pod ở namespace A có thể giao tiếp với endpoint tại namespace B nếu định tuyến mạng, Service và NetworkPolicy cho phép. Namespace tự nó không phải firewall.

### 5.1 Tên Service trong DNS

Giả sử Service `web` thuộc namespace `commerce-dev`. Một Pod **cùng namespace** thường có thể truy cập hostname ngắn `web`; Pod **namespace khác** nên dùng tên có chứa namespace:

```text
web
web.commerce-dev
web.commerce-dev.svc
web.commerce-dev.svc.cluster.local
```

`cluster.local` là **cluster domain mặc định thường gặp**, có thể khác tùy cluster. Ví dụ Pod trong `commerce-staging` gọi `http://web.commerce-dev.svc:80` sẽ nhắm đến Service của **dev**, nếu DNS và mạng cho phép. Vì vậy phải cấu hình endpoint chính xác để staging/prod không vô tình gửi dữ liệu hoặc request tới dev.

### 5.2 Tham chiếu config, Secret và lưu trữ

| Quan hệ | Phạm vi cần nhớ |
|---|---|
| Pod tham chiếu `ConfigMap` hoặc `Secret` qua `env`, `envFrom`, volume | Tham chiếu tên trực tiếp thông thường tìm đối tượng **trong namespace của Pod**. |
| Pod dùng `serviceAccountName` | ServiceAccount được chọn trong **cùng namespace** với Pod. |
| Pod dùng PVC trong `volumes.persistentVolumeClaim` | PVC được tham chiếu trong **cùng namespace** với Pod; PV là tài nguyên cấp cluster. |
| Service có `spec.selector` | Chọn các Pod theo nhãn **trong namespace của Service**. |
| HTTP client gọi Service từ namespace khác | Có thể gọi theo DNS chứa namespace nếu mạng/chính sách cho phép. |
| RBAC `RoleBinding` | Có hiệu lực cấp quyền trong namespace chứa RoleBinding; `ClusterRoleBinding` có phạm vi khác. |

Đối tượng namespaced hiện có nhìn chung không thể “chuyển namespace” bằng cách sửa `metadata.namespace`. Khi chuyển ứng dụng, phải **tái tạo đối tượng ở namespace đích**, xử lý ConfigMap, Secret, ServiceAccount, RoleBinding, PVC, DNS/Ingress và dữ liệu liên quan; lập kế hoạch chuyển dịch thay vì chỉ đổi một dòng YAML.

## 6. Namespace là điểm gắn chính sách, không tự tạo lớp cô lập

Trong cluster dùng chung, mỗi namespace thường cần tối thiểu ba câu trả lời: **ai có quyền gì**, **được tiêu thụ bao nhiêu**, và **các Pod được giao tiếp với ai**. Các cơ chế sau giải quyết các câu hỏi khác nhau và không thay thế nhau.

### 6.1 RBAC: giới hạn quyền truy cập tài nguyên

`Role` định nghĩa các quyền trên tài nguyên **trong một namespace**; `RoleBinding` gắn Role (hoặc một `ClusterRole` thích hợp) cho User, Group hoặc ServiceAccount trong phạm vi của RoleBinding. Ví dụ chỉ cho nhóm xác thực `commerce-observers` đọc Pod, logs, Service và Deployment ở `commerce-dev`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: commerce-observer
  namespace: commerce-dev
rules:
  - apiGroups: [""]
    resources: ["pods", "services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: commerce-observers
  namespace: commerce-dev
subjects:
  - kind: Group
    name: commerce-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: commerce-observer
  apiGroup: rbac.authorization.k8s.io
```

Nhóm `commerce-observers` phải **tồn tại trong hệ thống xác thực được kết nối với cluster** và các danh tính phải thực sự mang claim/group đó; manifest RoleBinding không tự tạo user hay nhóm đăng nhập. Có thể kiểm tra quyền của danh tính đang sử dụng:

```bash
kubectl auth can-i list pods -n commerce-dev
kubectl auth can-i get pods --subresource=log -n commerce-dev
kubectl auth can-i create deployments.apps -n commerce-dev
```

Quyền có thể đến từ **nhiều** RoleBinding hoặc ClusterRoleBinding; tạo một Role hạn chế không tự xóa quyền rộng đã được cấp ở nơi khác. Không cấp `cluster-admin` cho nhóm ứng dụng chỉ để giải quyết một lỗi `Forbidden`; hãy xác định thao tác, resource, namespace và quyền tối thiểu cần thiết.

### 6.2 ResourceQuota: ngân sách tài nguyên theo namespace

`ResourceQuota` hạn chế tổng mức tiêu thụ/request hoặc số lượng loại đối tượng trong một namespace. Ví dụ `quotas.yaml` dành cho môi trường dev:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: dev-budget
  namespace: commerce-dev
spec:
  hard:
    requests.cpu: "2"
    requests.memory: 4Gi
    limits.cpu: "4"
    limits.memory: 8Gi
    pods: "20"
    services: "10"
```

Khi có quota về tổng CPU/memory requests/limits, Pod thiếu khai báo tài nguyên cần thiết có thể bị từ chối nếu không được cung cấp giá trị mặc định phù hợp. **Quota không bảo đảm cluster có sẵn đủ node**, không trực tiếp khống chế lưu lượng mạng và không phải cơ chế chia mỗi nhóm một máy riêng.

Quan sát thực tế:

```bash
kubectl get resourcequota -n commerce-dev
kubectl describe resourcequota dev-budget -n commerce-dev
```

Trong một namespace, nhiều quota áp dụng đồng thời; các giới hạn có thể gây lỗi `exceeded quota` khi tạo Pod hoặc tài nguyên mới. Hãy cân đối `requests`, `limits`, autoscaling, nhu cầu rollout và ngân sách tài nguyên dự phòng khi đặt quota.

### 6.3 LimitRange: giá trị mặc định và giới hạn trên từng container

`LimitRange` bổ sung chính sách mặc định, giới hạn thấp/cao và quan hệ request/limit tùy loại tài nguyên. Ví dụ:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: commerce-dev
spec:
  limits:
    - type: Container
      default:
        cpu: 500m
        memory: 256Mi
      defaultRequest:
        cpu: 100m
        memory: 64Mi
      min:
        cpu: 50m
        memory: 32Mi
      max:
        cpu: "1"
        memory: 1Gi
```

`LimitRange` và `ResourceQuota` thường phối hợp: LimitRange cung cấp mặc định cho container thiếu cấu hình, ResourceQuota giới hạn tổng tài nguyên namespace. Default thường được áp dụng khi tạo đối tượng mới; **không phải cơ chế chỉnh tất cả Pod đã chạy**. Các giá trị trong ví dụ chỉ để thực hành, phải kiểm tra yêu cầu hiệu năng và policy trước khi dùng thật.

### 6.4 NetworkPolicy: quy tắc lưu lượng cho Pod

Mặc định namespace **không** đảm bảo chặn kết nối giữa các Pod. `NetworkPolicy` quy định ingress/egress cho các Pod được chọn, nhưng cần **CNI có hỗ trợ thực thi NetworkPolicy**. Chính sách mặc định chặn ingress trong `commerce-dev` được biểu diễn như sau:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: commerce-dev
spec:
  podSelector: {}
  policyTypes:
    - Ingress
```

Chính sách trên chọn **tất cả Pod trong `commerce-dev`** và cô lập **ingress** của chúng; không tự chặn egress, và không có nghĩa mọi kết nối bị chặn nếu còn các NetworkPolicy khác cho phép. Khi thực thi chính sách này, lưu lượng đến ứng dụng có thể ngừng nếu chưa tạo các quy tắc `allow` cần thiết. Chỉ áp dụng trong lab hoặc sau khi đã xác định và kiểm tra đường vào của ứng dụng. Nếu chặn **egress** nữa, phải tính cả DNS, API và các phụ thuộc mạng cần thiết.

NetworkPolicy hoạt động theo tập luật cho phép cộng gộp; **không có “deny rule” mang thứ tự ưu tiên** như nhiều loại firewall truyền thống. Nó không thay RBAC, không mã hóa lưu lượng và không tự ngăn truy cập Kubernetes API khi danh tính đã có quyền. Nếu muốn chính sách theo namespace, có thể chọn namespace qua `namespaceSelector` dựa trên nhãn được quản trị đáng tin cậy.

### 6.5 Một namespace vẫn cần các biện pháp khác

| Mục tiêu | Cơ chế thường cần |
|---|---|
| Đội A không được đọc/sửa Secret của đội B | Xác thực + RBAC đúng phạm vi; kiểm soát quyền cluster-admin và service account. |
| Môi trường dev không dùng hết tài nguyên cluster | ResourceQuota, LimitRange, requests/limits, capacity planning và có thể tách node pool. |
| Pod dev không truy cập dịch vụ prod | NetworkPolicy thực thi bởi CNI, kiểm soát egress/ingress, kiểm thử phân đoạn mạng. |
| Pod không được chạy với quyền quá cao | Pod Security Admission/policy, admission controller và cấu hình Pod phù hợp. |
| Sự cố ở dev không làm ảnh hưởng production | Thiết kế độc lập hạ tầng/cluster khi yêu cầu đủ mạnh; namespace một mình không bảo đảm. |
| Dữ liệu ứng dụng có thể khôi phục | Backup/snapshot và kiểm thử restore cho database/PV; namespace không tự sao lưu. |

Ví dụ, các nhãn `pod-security.kubernetes.io/enforce` trên Namespace có thể điều khiển chính sách Pod Security Admission khi cluster hỗ trợ/cấu hình cơ chế này; thay đổi nhãn có thể khiến Pod mới bị từ chối. Chỉ cấu hình theo hướng dẫn của phiên bản cluster và sau khi kiểm thử workload. Đặc biệt, không nên coi việc đặt nhãn `environment: prod` là một kiểm soát bảo mật nếu nhãn đó chưa được kiểm chứng/áp dụng bởi chính sách tương ứng.

## 7. Giám sát và vận hành nhiều namespace

Khi đã có nhiều namespace, vấn đề thường gặp không còn là “tạo được chưa” mà là tìm đúng workload, đo tài nguyên, phân quyền và theo dõi thay đổi theo môi trường.

### 7.1 Các lệnh đọc trạng thái hữu ích

```bash
# Danh sách namespace, trạng thái, nhãn.
kubectl get namespaces --show-labels
kubectl get namespace commerce-dev -o yaml

# Chỉ xem workload ở môi trường dev.
kubectl get pods,deployments,services -n commerce-dev
kubectl get events -n commerce-dev --sort-by=.metadata.creationTimestamp

# Tra nhóm công việc trên các namespace (phụ thuộc RBAC).
kubectl get deployments -A
kubectl get pods -A -o wide

# Kiểm tra ngân sách và chính sách đã áp trong namespace.
kubectl get resourcequota,limitrange,networkpolicy -n commerce-dev
kubectl get role,rolebinding -n commerce-dev
```

Nếu không thấy một Deployment, trước hết kiểm tra **context, namespace, loại tài nguyên và nhãn bộ lọc**. Việc không nhìn thấy tài nguyên trong kết quả cũng có thể do quyền RBAC hoặc lỗi truy cập API, cần đọc thông báo cụ thể. Với sự cố rollout, đọc `status.conditions`, events, log Pod và chỉ số ứng dụng để hiểu nguyên nhân; Namespace `Active` **không có nghĩa** mọi Pod trong namespace đang Ready.

### 7.2 Cấu trúc quản trị nên thống nhất

Mỗi namespace nên có thông tin có thể truy vết: **owner/team**, môi trường, mức độ quan trọng, người/nhóm trực, ngân sách tài nguyên, quy tắc RBAC, chính sách mạng, thời hạn lưu trữ, loại dữ liệu, dashboard/alert và kế hoạch backup nếu chứa dữ liệu. Quản lý phần này bằng manifest trong Git/GitOps hoặc cơ chế hạ tầng khai báo giúp các namespace có cùng quy chuẩn và dễ review.

Với namespace dùng cho preview/CI tạm thời, cần quy định thời hạn và quyền xóa; với namespace production, cần quy trình chuyển giao ownership và phê duyệt thay đổi phù hợp. Label/annotation giúp khám phá và báo cáo, nhưng nên có nơi quản trị thông tin sở hữu đáng tin cậy để phòng trường hợp metadata lỗi thời.

## 8. Vòng đời namespace, xóa và chuyển môi trường

### 8.1 Xóa namespace có thể xóa nhiều tài nguyên cùng lúc

Xóa một Namespace kích hoạt quy trình dọn dẹp **các tài nguyên namespaced thuộc Namespace đó**. Việc này có thể kéo theo mất Pod, Service, Secret, ConfigMap, Job, RoleBinding, PVC hoặc các đối tượng do operator quản lý; hậu quả dữ liệu phụ thuộc chính sách reclaim của PV, storage backend và cơ chế backup. Vì vậy, **không dùng lệnh xóa namespace như một cách dọn Pod lỗi**.

Trước khi dọn một namespace trong môi trường được phép, nên rà soát ownership, liệt kê các loại tài nguyên, kiểm tra PVC/PV, finalizer, backup, workload phụ thuộc qua DNS và quy trình khôi phục. Sau khi yêu cầu xóa, Namespace có thể nằm ở `Terminating` trong lúc controller dọn tài nguyên. Trạng thái này là tín hiệu cần điều tra, **không phải lời mời xóa cưỡng bức finalizer**. Việc ép xóa có thể để lại tài nguyên mồ côi hoặc dữ liệu còn tồn tại ngoài dự kiến.

### 8.2 Chuyển workload sang namespace khác

Kubernetes không hỗ trợ đổi namespace của một đối tượng hiện hữu chỉ bằng cập nhật `metadata.namespace`. Muốn chuyển `web` từ `commerce-dev` sang `commerce-staging`, hãy chuẩn bị manifest tại namespace đích, tạo ConfigMap/Secret/ServiceAccount, kiểm tra RBAC, quota, NetworkPolicy, PVC, Service/DNS và hạ tầng liên quan; sau đó triển khai, xác thực readiness và lưu lượng, chuyển routing theo kế hoạch trước khi dọn tài nguyên cũ.

Nếu workload có dữ liệu bền vững hoặc external client, cần có kế hoạch di chuyển/cutover và rollback phù hợp RPO/RTO. Đừng giả định sao chép YAML của PVC sẽ sao chép nội dung volume. Không dùng việc chuyển namespace như một biện pháp thay thế cho chuyển dữ liệu.

### 8.3 Những lỗi phổ biến

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/xử lý |
|---|---|---|
| `namespaces "commerce-dev" not found` | Namespace chưa tạo hoặc nhập sai tên/context. | `kubectl config current-context`; `kubectl get ns`; tạo namespace đúng cluster nếu được phép. |
| `Forbidden` khi tạo Deployment | RBAC hoặc admission không cho phép trên namespace đích. | `kubectl auth can-i ... -n`; xem thông báo chính xác, điều chỉnh quyền tối thiểu. |
| Pod `Pending`, báo `exceeded quota` | ResourceQuota bị vượt hoặc Pod thiếu request/limit cần thiết. | `kubectl describe resourcequota`, `kubectl describe pod`, xem LimitRange. |
| Service đã có nhưng client gọi thất bại từ namespace khác | Dùng hostname ngắn sai namespace, Service không có endpoint sẵn sàng, DNS hoặc NetworkPolicy chặn. | Dùng tên DNS có namespace; kiểm tra Service, EndpointSlice, policy và readiness. |
| Pod không đọc được ConfigMap/Secret | Tên sai hoặc object ở namespace khác; thiếu key yêu cầu. | Kiểm tra object trong **namespace của Pod**, tên/key và events. |
| `kubectl get all` không thấy Secret/NetworkPolicy | `all` không đại diện tất cả resource types. | Truy vấn rõ `kubectl get secrets,networkpolicies -n ...` theo quyền truy cập. |
| Không đổi được `metadata.namespace` của tài nguyên hiện hữu | Namespace là phần định danh/phạm vi đối tượng, không phải trường di chuyển tùy ý. | Lập kế hoạch tạo lại ở namespace đích và di chuyển phụ thuộc/dữ liệu. |
| Namespace nằm lâu ở `Terminating` | Finalizer, tài nguyên còn sót hoặc API/discovery/controller gặp lỗi. | Điều tra tài nguyên và controller liên quan; khôi phục cơ chế dọn đúng cách trước khi dùng can thiệp đặc biệt. |

## 9. Bài tập áp dụng

**Bối cảnh:** Nhóm Commerce có ứng dụng web, cần môi trường dev và staging trong cùng cluster lab. Production có yêu cầu kiểm soát chặt hơn và chưa quyết định dùng cluster riêng. Hãy lập quy ước `commerce-dev`, `commerce-staging` và đề xuất phương án `commerce-prod`.

1. **Thiết kế:** ghi rõ ai là owner mỗi namespace, môi trường, ràng buộc quyền, quota, kết nối mạng và thời hạn lưu tài nguyên.
2. **Thực hành khai báo:** tạo `commerce-dev` từ `namespace.yaml` ở phần 3, xác minh bằng `kubectl get ns -l platform.example.com/team=commerce`.
3. **Triển khai:** chỉ trong lab, tạo các đối tượng từ `web.yaml` ở phần 4; xem Deployment, Pod, Service và EndpointSlice bằng `-n commerce-dev`.
4. **Phân tích:** giải thích tại sao Service `web` ở `commerce-dev` và Service `web` ở `commerce-staging` không xung đột tên; Pod ở namespace staging cần gọi hostname nào để truy cập Service dev?
5. **Quản trị:** đề xuất Role/RoleBinding chỉ đọc cho nhóm QA; chọn quota dev và chỉ ra cơ chế nào phải bổ sung để chặn kết nối chéo namespace.
6. **Đánh giá production:** trình bày khi nào `commerce-prod` ở cùng cluster là đủ và khi nào nên tách thành cluster riêng theo blast radius, vận hành, quyền và độ sẵn sàng.

**Gợi ý tự kiểm tra:** Tên đối tượng được phân biệt theo namespace và loại tài nguyên; Pod ở staging nên gọi `web.commerce-dev.svc` (phụ thuộc DNS/mạng/policy). RoleBinding cấp quyền trong namespace nhưng cần kết hợp các quyền có thể được cấp nơi khác; quota giới hạn ngân sách tổng, NetworkPolicy với CNI phù hợp mới kiểm soát traffic. Production tách namespace vẫn có thể chịu sự cố chung ở cấp cluster.

## 10. Câu hỏi ôn tập

1. Namespace có thể chứa các Namespace con không? Nếu không, làm sao biểu diễn cấu trúc môi trường và nhóm?
2. `Node`, `PersistentVolume`, `RoleBinding` và `Secret` là namespaced hay cluster-scoped?
3. Vì sao `metadata.labels` trên Namespace chưa đủ để chặn nhóm dev truy cập production?
4. Khi nào chọn `kubectl -n commerce-dev` thay vì thay namespace mặc định của context?
5. Tại sao cùng một `name: web` có thể xuất hiện ở nhiều namespace, và khi nào vẫn có thể có xung đột tên?
6. `ResourceQuota`, `LimitRange` và `NetworkPolicy` lần lượt giải quyết bài toán nào?
7. Tại sao cần kiểm tra ConfigMap, ServiceAccount và PVC khi chuyển Deployment sang namespace mới?
8. Xóa namespace có thể ảnh hưởng gì đến tài nguyên namespaced và dữ liệu nằm trên PV?

**Đáp án tóm tắt:** (1) Không có namespace lồng nhau; dùng quy ước tên, labels/annotations và chính sách nền tảng. (2) Node/PV cluster-scoped; RoleBinding/Secret namespaced. (3) Phải dùng RBAC, admission và chính sách phù hợp; labels tự thân không cấp/chặn quyền. (4) Khi cần câu lệnh rõ ràng, lặp lại trong script/CI và tránh sai môi trường. (5) Tên duy nhất theo loại và namespace; hai Deployment cùng tên trong cùng namespace xung đột, nhưng Deployment và Service có thể cùng tên. (6) Quota tổng ngân sách, LimitRange mặc định/giới hạn từng đối tượng, NetworkPolicy kiểm soát traffic Pod khi CNI hỗ trợ. (7) Tham chiếu trực tiếp thường cùng namespace; dữ liệu PVC không tự di chuyển. (8) Có thể xóa workload, cấu hình, Secret, PVC và ảnh hưởng dữ liệu tùy reclaim policy/backup.

## Tài liệu tham khảo

- [Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/) — khái niệm namespace, phạm vi tài nguyên và tên truy cập Service.
- [Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — giới hạn ngân sách tài nguyên theo namespace.
- [Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — giới hạn và giá trị mặc định của Pod/container trong namespace.
- [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Role/RoleBinding và phạm vi hiệu lực của quyền.
- [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — cách dùng NetworkPolicy và yêu cầu CNI hỗ trợ.

## Kết luận

Namespace là công cụ **tổ chức tài nguyên và phạm vi tên** trong một Kubernetes cluster. Hãy chọn quy ước môi trường, nhóm hoặc ứng dụng theo ownership và yêu cầu vận hành; tạo namespace bằng manifest có nhãn nhất quán; chỉ định rõ namespace trong Deployment, Service, ConfigMap và thao tác `kubectl`. Sau đó dùng **RBAC, ResourceQuota, LimitRange, NetworkPolicy, admission, giám sát và backup** để hình thành chính sách thực tế. Khi cần ranh giới chịu lỗi hoặc bảo mật mạnh hơn, đánh giá thêm node pool/cluster riêng thay vì trông chờ namespace tự cung cấp cách ly.
