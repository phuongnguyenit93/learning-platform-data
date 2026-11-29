# Tạo tài nguyên bằng manifest và phân biệt thao tác khai báo với lệnh trực tiếp

> **Chương:** kubectl và kubeconfig  
> **Bối cảnh:** Kubernetes nhận trạng thái mong muốn qua API, sau đó các controller, scheduler và kubelet phối hợp đưa workload tới trạng thái đó. Một cách phổ biến để truyền trạng thái mong muốn là viết **manifest YAML/JSON** và dùng `kubectl apply`. Bạn cũng có thể tạo hay sửa tài nguyên bằng các **lệnh trực tiếp** như `kubectl create`, `run`, `scale`, `set image`, `edit`. Hai cách có điểm chung là đều thay đổi đối tượng qua Kubernetes API, nhưng khác nhau đáng kể về cách quản lý cấu hình, khả năng lặp lại, kiểm tra thay đổi và làm việc nhóm.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả cấu trúc một Kubernetes manifest, từ `apiVersion`, `kind`, `metadata` đến `spec`, và giải thích tại sao một file có thể chứa nhiều đối tượng.
2. Tạo và cập nhật Deployment/Service bằng `kubectl apply -f`, sau đó quan sát quá trình controller hội tụ từ khai báo đến Pod `Ready`.
3. Phân biệt cách làm **khai báo** (*declarative*) với cách làm **mệnh lệnh/trực tiếp** (*imperative*), kể cả khi cả hai cùng sử dụng file YAML.
4. Hiểu sự khác nhau của `kubectl create -f`, `apply -f`, `replace -f`, `patch`, `scale`, `set image`, `edit`, `delete`.
5. Dùng `kubectl diff`, `--dry-run=client`, `--dry-run=server`, `rollout status`, `describe`, Events để kiểm tra thay đổi và lỗi.
6. Nhận diện cấu hình bị lệch giữa manifest trong Git với cluster (*configuration drift*), và biết cách phối hợp với HPA, controller khác và GitOps.
7. Vận hành an toàn qua kiểm tra `kubeconfig` context, namespace, quyền RBAC, chính sách admission và kế hoạch khôi phục.

---

## 1. Manifest là bản mô tả trạng thái mong muốn

Kubernetes manifest thường là một tài liệu YAML/JSON mô tả **đối tượng API mà cluster phải quản lý**. Ví dụ một Deployment mô tả số bản sao, image, nhãn Pod, tài nguyên yêu cầu và cách kiểm tra tình trạng ứng dụng.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo-manifest
  labels:
    app: web
spec:
  replicas: 2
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
          ports:
            - containerPort: 80
```

Bảng dưới đây giúp đọc manifest đúng lớp:

| Trường | Ý nghĩa | Điều cần nhớ |
| --- | --- | --- |
| `apiVersion` | Group và version của API kiểu tài nguyên | `apps/v1` cho Deployment; `v1` cho Pod, Service, ConfigMap |
| `kind` | Loại đối tượng Kubernetes | `Deployment`, `Service`, `Namespace`... |
| `metadata.name` | Tên object trong phạm vi tài nguyên | Hai Deployment cùng namespace không được có cùng tên |
| `metadata.namespace` | Namespace của đối tượng nếu tài nguyên có scope namespaced | Không dùng để đưa Node/Namespace/StorageClass vào namespace |
| `metadata.labels` | Nhãn phục vụ lựa chọn, nhóm và truy vấn | Phải khớp selector liên quan |
| `spec` | Cấu hình/hành vi mong muốn theo schema của từng resource | Trường hợp lệ phụ thuộc `apiVersion` và `kind` |
| `status` | Trạng thái được hệ thống quan sát và cập nhật | Thường do controller/kubelet quản lý, không cần chép vào manifest |

**Manifest không phải shell script.** YAML mô tả **đối tượng và giá trị trường**, không phải dãy lệnh chạy tuần tự trong Pod. Việc Deployment tạo ReplicaSet, ReplicaSet tạo Pod, scheduler chọn node và kubelet khởi chạy container diễn ra sau khi API server chấp nhận đối tượng.

Một đối tượng hợp lệ về schema không bảo đảm workload chạy tốt: image có thể không tải được, node thiếu RAM, readiness probe thất bại hoặc Service không chọn được endpoint. Vì thế cần kiểm tra **`spec`** và **`status`** riêng.

### 1.1. Manifest không bắt buộc chỉ có một đối tượng

Một file YAML có thể chứa nhiều tài liệu, phân cách bằng dòng `---`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config
  namespace: demo-manifest
data:
  LOG_LEVEL: info
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: demo-manifest
spec:
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
```

`kubectl apply -f file.yaml` xử lý các đối tượng bên trong file. Các tài nguyên được API server tiếp nhận và controller xử lý bất đồng bộ. **Không coi thứ tự nhiều tài liệu là một transaction nguyên tử**: một đối tượng có thể được chấp nhận trước khi đối tượng khác bị lỗi. Cần đọc thông báo từng tài nguyên và xác minh kết quả sau khi áp dụng.

### 1.2. Bản khai báo là nguồn cấu hình, không phải trạng thái chạy

Dữ liệu mà bạn thường nên quản lý trong manifest gồm:

- Image và phiên bản phát hành của workload.
- Số replicas mục tiêu hoặc cơ chế xác định replicas.
- Labels, selectors, port, Service type.
- Requests/limits, probes, volume mounts.
- ServiceAccount, security context, policies cần thiết.
- Các tham số cấu hình ứng dụng không nhạy cảm.

Ngược lại, các trường như `status`, `metadata.resourceVersion`, `metadata.uid`, timestamp hoặc `managedFields` thường do API server và controller tạo. Khi lấy kết quả `kubectl get -o yaml`, bạn đang đọc **đối tượng hiện tại trên cluster**, không nhất thiết là một manifest nguồn sạch có thể đưa lại vào Git.

---

## 2. Vòng đời của một thay đổi khai báo

Khi gọi:

```bash
kubectl apply -f web.yaml
```

`kubectl` đọc nội dung khai báo, xác định API resource tương ứng, kết nối API server theo `kubeconfig` hiện tại và tạo/cập nhật đối tượng. Sau đó các controller độc lập quan sát sự thay đổi.

```mermaid
flowchart TB
    G["Manifest trong thư mục dự án / Git"] --> K["kubectl apply -f"]
    K --> API["kube-apiserver: xác thực, phân quyền, admission, kiểm tra"]
    API --> ETCD[("Trạng thái API được lưu")]
    ETCD --> CTRL["Deployment/ReplicaSet controller"]
    CTRL --> POD["Đối tượng Pod được tạo / cập nhật"]
    POD --> SCH["Scheduler chọn node"]
    SCH --> KUBELET["Kubelet + runtime chạy container"]
    KUBELET --> READY["Probe / Pod readiness / trạng thái"]
    READY -. "Status và Events" .-> API
    READY --> CHECK["Người vận hành đọc rollout và log"]
```

Các trách nhiệm trong ví dụ:

1. **Người vận hành/CI-CD** quyết định khai báo mong muốn và gửi qua API.
2. **API server** tiếp nhận hoặc từ chối yêu cầu theo quyền, admission và validation.
3. **Controller** phát hiện số Pod/phiên bản cần duy trì, tạo hoặc thay thế các đối tượng liên quan.
4. **Scheduler** chọn node phù hợp với requests/ràng buộc.
5. **Kubelet và container runtime** chạy container trên node đã chọn.
6. **Readiness/Service** quyết định khi nào backend phù hợp để nhận lưu lượng qua Service.
7. **Người vận hành** đối chiếu `spec`, `status`, Events và kết quả kiểm tra ứng dụng.

`kubectl apply` trả về thành công **chỉ có nghĩa yêu cầu API tương ứng đã được chấp nhận**, không có nghĩa mọi Pod đã `Ready` hay dịch vụ đã hoạt động trên Internet.

### 2.1. Trạng thái mong muốn và trạng thái quan sát

Giả sử:

```yaml
spec:
  replicas: 3
```

nhưng `kubectl get deployment web` cho thấy 2/3 Pod sẵn sàng.

- **Desired state:** Deployment yêu cầu ba replica.
- **Observed state:** chỉ hai replica sẵn sàng tại thời điểm đọc.
- **Bằng chứng:** `kubectl describe deployment`, `kubectl describe pod`, Events, logs và node capacity sẽ giải thích vì sao chưa hội tụ.

Khi manifest thay đổi, Kubernetes xử lý **theo thời gian**. Vì vậy quy trình vận hành cần `apply` **và** bước xác minh rollout/sức khỏe, không dừng ở dòng `configured`.

---

## 3. Bài thực hành: tạo Namespace, Deployment và Service bằng manifest

Thực hành này dùng NGINX trên namespace riêng `demo-manifest`. Chỉ chạy trên cluster thử nghiệm có quyền tạo Namespace, Deployment và Service. Xác nhận đúng context trước khi thao tác.

### 3.1. Tạo manifest tự chứa

Lưu toàn bộ đoạn sau vào file `web-demo.yaml` trên máy đang dùng `kubectl`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo-manifest
  labels:
    purpose: kubectl-learning
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo-manifest
  labels:
    app: web
spec:
  replicas: 2
  revisionHistoryLimit: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      terminationGracePeriodSeconds: 30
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
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: demo-manifest
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Giải thích từng phần:

| Phần | Mục đích | Thành phần tiếp nhận/xử lý |
| --- | --- | --- |
| `Namespace` | Tạo vùng tên riêng cho bài thử | API server và namespace controller |
| `Deployment.spec.replicas: 2` | Yêu cầu hai Pod ứng dụng | Deployment/ReplicaSet controllers |
| `selector.matchLabels` và Pod template labels | Gắn Pod với Deployment và Service | Controller và endpoint discovery |
| `resources.requests` | Dữ liệu scheduler dùng khi đặt Pod | Scheduler |
| `resources.limits` | Giới hạn tài nguyên khi thực thi | Kubelet/runtime/OS |
| `readinessProbe` | Xác định Pod sẵn sàng nhận traffic | Kubelet và endpoint handling |
| `livenessProbe` | Phát hiện container cần được khởi động lại | Kubelet |
| `Service.type: ClusterIP` | Điểm truy cập nội bộ ổn định | Service API, EndpointSlice và dataplane |

**Lưu ý image:** `nginx:stable-alpine` tiện dùng trong phòng lab nhưng là tag có thể thay đổi. Với quy trình phát hành production, cần dùng image đã kiểm thử và cân nhắc **pin theo digest** để có artifact tái lập.

**Lưu ý Service:** `ClusterIP` là kiểu truy cập nội bộ cluster trong cấu hình thông thường. File này **không** tự tạo domain public, Ingress controller hay LoadBalancer bên ngoài.

### 3.2. Kiểm tra kubeconfig/context

Trước mọi lệnh có thể tạo, sửa hoặc xóa đối tượng:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
```

Cần xác minh `current-context` trỏ đến **đúng cluster**. Một context chứa tham chiếu tới cluster, user và namespace mặc định. Thay context sẽ thay đích của các lệnh `kubectl` tiếp theo; cùng một `web-demo.yaml` có thể tạo đối tượng ở **cluster khác** nếu context đang sai.

Ví dụ từ đây luôn ghi rõ namespace `demo-manifest` trong các lệnh đọc/ghi workload.

### 3.3. Kiểm tra nhanh manifest trước khi áp dụng

```bash
kubectl apply --dry-run=client -f web-demo.yaml
```

`--dry-run=client` giúp kiểm tra một phần thao tác ở phía client và chuẩn bị yêu cầu **mà không lưu tài nguyên**; không chứng minh RBAC, admission, node capacity hay image pull sẽ thành công.

Có thể kết hợp với giải thích schema:

```bash
kubectl explain deployment.spec.template.spec.containers --api-version=apps/v1
kubectl api-resources --api-group=apps
```

Nếu bạn cần kiểm tra với server, dùng `--dry-run=server` sau khi namespace cần thiết đã **thực sự tồn tại**:

```bash
kubectl apply --dry-run=server -f web-demo.yaml
```

**Cạm bẫy quan trọng:** Nếu `web-demo.yaml` đồng thời tạo Namespace mới và các tài nguyên bên trong nó, server-side dry-run không lưu Namespace. Vì thế các đối tượng Deployment/Service trong namespace chưa tồn tại **có thể bị từ chối**, dù khi áp dụng thông thường theo quy trình phù hợp chúng có thể hoạt động. Cách chính xác để kiểm thử server là dùng một namespace thử nghiệm đã tồn tại, hoặc tách bước tạo namespace khỏi bước kiểm tra resource namespaced; không đọc lỗi này như bằng chứng manifest Deployment sai.

### 3.4. Gửi manifest đến cluster

```bash
kubectl apply -f web-demo.yaml
```

Đầu ra có thể tương tự:

```text
namespace/demo-manifest created
deployment.apps/web created
service/web created
```

Lần chạy sau với nội dung không đổi thường trả `unchanged` cho các đối tượng không cần cập nhật. Trạng thái xuất ra là **phản hồi thao tác API**, không phải kiểm thử end-to-end.

### 3.5. Quan sát tài nguyên và controller hội tụ

```bash
kubectl -n demo-manifest get deployment,replicaset,pod,service -o wide
kubectl -n demo-manifest rollout status deployment/web
kubectl -n demo-manifest get pods -l app=web -o wide
kubectl -n demo-manifest get endpointslices \
  -l kubernetes.io/service-name=web
```

Các tín hiệu cần quan sát:

- Một Deployment yêu cầu hai replica.
- ReplicaSet do Deployment quản lý sinh các Pod.
- Cột `NODE` cho biết scheduler gán Pod vào node nào; cả hai có thể cùng một node.
- Pod có trạng thái `Running` và `READY 1/1` khi container/probe đáp ứng.
- Service chọn Pod theo label `app=web`; EndpointSlice phản ánh backend liên quan.
- `rollout status` có thể chờ hoặc báo lỗi nếu Pod chưa sẵn sàng. Khi đó xem Events, không cứ lặp lại `apply`.

### 3.6. Kiểm tra đường truy cập không cần public IP

Trong một terminal, mở:

```bash
kubectl -n demo-manifest port-forward service/web 8080:80
```

Trong terminal khác trên cùng máy:

```bash
curl -fsS http://127.0.0.1:8080/
```

Kết quả trang mặc định NGINX cho thấy đường thử qua `kubectl port-forward` và container đang hoạt động. Cách thử này **không chứng minh** Ingress public, LoadBalancer, DNS nội bộ hay NetworkPolicy đều hoạt động. Dừng `port-forward` bằng `Ctrl+C` sau khi kiểm tra.

---

## 4. Declarative và imperative: khác ở cách điều khiển trạng thái

### 4.1. Cách khai báo (*declarative*)

Bạn lưu cấu hình mong muốn vào file, sau đó dùng công cụ đưa cluster phù hợp với cấu hình:

```bash
kubectl apply -f web-demo.yaml
```

Câu hỏi người vận hành đặt ra: **“Đối tượng này nên có trạng thái gì?”**

Ví dụ bản nguồn luôn muốn hai replica và image đã được phê duyệt. Mỗi lần thay đổi tính năng, ta sửa manifest, review, kiểm tra diff, áp dụng và xác minh. File là tài liệu có thể lưu Git, so sánh lịch sử và phát lại theo quy trình.

Declarative đặc biệt phù hợp khi:

- Cần lặp lại nhiều lần qua dev/staging/production.
- Nhiều người cùng review thay đổi.
- Có GitOps hoặc pipeline quản lý trạng thái.
- Muốn kiểm soát rollback, audit và drift.
- Phải duy trì nhiều tài nguyên phụ thuộc như Deployment, Service, ConfigMap, HPA và NetworkPolicy.

### 4.2. Cách mệnh lệnh/trực tiếp (*imperative*)

Bạn ra một lệnh cụ thể để tạo hoặc sửa đối tượng đang tồn tại:

```bash
kubectl -n demo-manifest scale deployment/web --replicas=3
```

Câu hỏi ở thời điểm thao tác: **“Hãy thực hiện thay đổi này ngay.”**

Lệnh sẽ cập nhật trạng thái mong muốn trong Kubernetes API; controller tiếp tục xử lý. Tuy nhiên thay đổi có thể **không được ghi trở lại file nguồn** nên tạo khác biệt giữa cluster và Git.

Các lệnh trực tiếp phổ biến:

```bash
kubectl create deployment temp-web \
  --image=nginx:stable-alpine -n demo-manifest

kubectl -n demo-manifest scale deployment/temp-web --replicas=2

kubectl -n demo-manifest set image deployment/temp-web \
  nginx=nginx:1.29-alpine

kubectl -n demo-manifest delete deployment/temp-web
```

Các lệnh trên là **ví dụ thao tác lên `temp-web`**, một Deployment khác với `web` trong bài thực hành. Chỉ chạy khi namespace đã tồn tại và bạn chủ động muốn tạo/sửa/xóa tài nguyên demo. Image phải được kiểm tra trong registry thực tế trước khi áp dụng ở môi trường quan trọng.

Imperative thích hợp cho thử nghiệm nhanh, quan sát trong quá trình debug hoặc một thao tác khẩn cấp có kiểm soát. Nếu đối tượng thuộc pipeline GitOps, thay đổi trực tiếp có thể bị hệ thống điều phối cấu hình phát hiện hoặc hoàn tác theo chính sách reconciliation.

### 4.3. Bảng đối chiếu hành vi

| Tiêu chí | Declarative (`kubectl apply`) | Imperative (`create`, `run`, `scale`, `set image`...) |
| --- | --- | --- |
| Điểm bắt đầu | Bản mô tả trạng thái mong muốn | Hành động người vận hành chỉ định |
| Nguồn tái tạo | File YAML/JSON hoặc cấu hình sinh từ công cụ | Lịch sử lệnh, trừ khi được ghi lại thành cấu hình |
| Khả năng lặp | Có thể áp dụng lại cùng khai báo để tiếp tục hội tụ | Phụ thuộc lệnh: `create` lại sẽ gặp `AlreadyExists`; `scale` lần nữa thường đặt cùng giá trị |
| Review trong nhóm | Thuận tiện qua Git/diff/PR | Khó review nếu thay đổi trực tiếp ngoài pipeline |
| Cập nhật nhiều tài nguyên | File hoặc thư mục khai báo nhiều object | Thường thao tác từng mục tiêu hoặc nhóm theo lệnh |
| Xử lý drift | Có cơ sở so sánh với mong muốn đã version hóa | Thay đổi live có thể chưa phản ánh vào nguồn |
| Tình huống phù hợp | Vận hành lặp lại, release, GitOps | Tạo thử, điều tra, thao tác nhanh có kiểm soát |
| Rủi ro chủ yếu | Manifest sai, xung đột field manager, thiếu kiểm thử rollout | Quên ghi lại thay đổi, xung đột GitOps/HPA, khó tái lập |

**Điểm dễ nhầm:** “Có YAML tức là declarative” là kết luận sai. `kubectl create -f file.yaml` sử dụng manifest làm **đầu vào** nhưng lệnh `create` là thao tác tạo **một lần**. Ngược lại, `kubectl apply -f file.yaml` diễn đạt ý định tạo/cập nhật đối tượng theo cấu hình nguồn.

---

## 5. So sánh từng lệnh khi làm việc với cùng tài nguyên

### 5.1. `kubectl create -f`: tạo đối tượng mới

```bash
kubectl create -f web-demo.yaml
```

`create` gửi yêu cầu tạo các đối tượng trong file. Nếu đối tượng đã tồn tại, server có thể trả `AlreadyExists`; lệnh không mang ý nghĩa “làm cho cấu hình hiện tại khớp file” theo cơ chế của `apply`.

Ví dụ người vận hành đã tạo `deployment/web` bằng `apply`. Gọi lại `create -f web-demo.yaml` sẽ không tự cập nhật Deployment lên cấu hình mới chỉ vì file được sửa.

`create` vẫn hữu ích khi muốn **chủ động chỉ tạo mới** và phát hiện tên bị trùng. Các lệnh generator như `kubectl create configmap ...` cũng mang tính imperative.

### 5.2. `kubectl apply -f`: tạo hoặc điều chỉnh theo khai báo

```bash
kubectl apply -f web-demo.yaml
```

Với đối tượng chưa tồn tại, `apply` có thể tạo mới. Với đối tượng đang tồn tại, `apply` tính thay đổi cần gửi theo chế độ apply tương ứng, thay vì yêu cầu tạo lại từ đầu.

Tuy nhiên:

- `apply` **không tự xóa mọi resource bị bỏ khỏi file** theo mặc định; việc prune/xóa cần quy trình được kiểm soát riêng.
- `apply` **không tự chờ ứng dụng ready**; hãy kết hợp `rollout status`, trạng thái Pod, Events và kiểm tra dịch vụ.
- `apply` **không sửa được mọi trường immutable**; một số thay đổi cần kế hoạch tạo resource mới hoặc migration.
- Tính lặp có chủ đích của apply **không** xóa bỏ các xung đột với controller, admission hay phần mềm khác cùng quản lý field.

### 5.3. `kubectl replace -f`: thay nội dung đối tượng

```bash
kubectl replace -f updated-resource.yaml
```

`replace` thực hiện cập nhật đối tượng bằng cách **thay thế biểu diễn tài nguyên** theo yêu cầu API, khác với apply kiểu quản lý tập field. Công cụ thường cần `metadata.resourceVersion` phù hợp để cập nhật đối tượng hiện có; yêu cầu có thể bị từ chối nếu object đã thay đổi đồng thời.

Thay toàn bộ đối tượng bằng bản YAML thiếu trường cần thiết có thể làm mất cấu hình hoặc áp dụng mặc định không mong muốn. Không lấy `kubectl get -o yaml`, sửa tùy ý rồi `replace` trên production khi chưa hiểu owner và ý nghĩa các field.

Không nhầm với `kubectl replace --force`: kiểu thao tác force có thể **xóa rồi tạo lại đối tượng**, làm thay đổi identity và gây gián đoạn; không phải cách cập nhật mặc định.

### 5.4. `kubectl patch`: cập nhật một phần

```bash
kubectl -n demo-manifest patch deployment web \
  --type=merge -p '{"spec":{"replicas":3}}'
```

Ví dụ trên gửi JSON Merge Patch cho trường replicas. Nó không cập nhật file `web-demo.yaml`. Trên các cấu trúc phức tạp như danh sách containers/ports, mỗi patch type có quy tắc merge khác nhau; cần đọc schema và tài liệu tương ứng.

`patch` hữu ích khi phải can thiệp chính xác một phần API hoặc tự động hóa có chủ đích. Tuy nhiên một patch thành công vẫn có thể tạo drift so với Git hoặc xung đột với field manager khác.

### 5.5. `kubectl scale`: thay số replica qua API

```bash
kubectl -n demo-manifest scale deployment/web --replicas=3
```

Đây là thao tác imperative chuyên biệt. Deployment controller vẫn sẽ quản lý Pod theo replica mới; lệnh không trực tiếp tạo container. Nếu HPA đang quản lý replicas hoặc hệ thống GitOps duy trì manifest khác, phải xác định cơ chế nào nên sở hữu giá trị đó.

Trong môi trường có HPA, thông thường **để HPA điều khiển số replica** và quản lý các giới hạn `minReplicas`, `maxReplicas` trong HPA, tránh liên tục ghi đè `.spec.replicas` từ nhiều công cụ.

### 5.6. `kubectl set image`: đổi image trực tiếp

```bash
kubectl -n demo-manifest set image \
  deployment/web nginx=nginx:1.29-alpine
```

Lệnh trên đổi image cho container tên `nginx` trong Pod template của Deployment và có thể kích hoạt rollout. **File nguồn vẫn chứa image cũ** cho đến khi bạn sửa và commit lại.

Không giả định phiên bản image mẫu luôn tồn tại ở mọi registry hoặc thỏa yêu cầu bảo mật. Với release được quản lý qua Git, sửa manifest nguồn và cho pipeline triển khai là quy trình dễ truy vết hơn.

### 5.7. `kubectl edit`: sửa đối tượng live trong trình soạn thảo

```bash
kubectl -n demo-manifest edit deployment/web
```

`edit` mở bản biểu diễn live của object để bạn sửa rồi gửi thay đổi. Đây là một hành động trực tiếp; nó **không tự sửa** manifest nguồn đang được Git theo dõi.

Dùng để điều tra hoặc can thiệp khi đã có quy trình ghi nhận thay đổi. Không nên xem `kubectl edit` là cách release chính nếu tổ chức quản lý cấu hình bằng PR và CI/CD.

### 5.8. `kubectl delete -f`: xóa tài nguyên được chỉ định

```bash
kubectl delete -f web-demo.yaml
```

Lệnh này có thể xóa các tài nguyên có tên/loại được liệt kê trong file. Đây là **hành động xóa**, có hậu quả thực tế đến workload và dữ liệu liên quan. Nó không phải “undo” an toàn của mọi thứ `apply` từng thay đổi.

Vì `web-demo.yaml` có đối tượng Namespace, thao tác xóa file có thể dẫn tới **xóa toàn bộ namespace** và các tài nguyên bên trong. Khi học, hãy chỉ xóa namespace đã xác minh là dành riêng cho bài thực hành và không có dữ liệu cần giữ.

### 5.9. Bảng lệnh tóm tắt

| Lệnh | Ý nghĩa chính | Có yêu cầu tài nguyên đã tồn tại? | Có tự cập nhật file YAML nguồn? |
| --- | --- | --- | --- |
| `create -f` | Tạo object | Không; tên trùng thường lỗi | Không |
| `apply -f` | Tạo/cập nhật theo cấu hình được apply | Không; có thể tạo nếu thiếu | Đọc file, không tự sửa file |
| `replace -f` | Thay biểu diễn object hiện có | Thông thường có | Không |
| `patch` | Cập nhật một phần object | Có | Không |
| `scale` | Điều chỉnh replica của workload hỗ trợ | Có | Không |
| `set image` | Đổi image trong Pod template | Có | Không |
| `edit` | Sửa live object qua editor | Có | Không |
| `delete` | Yêu cầu xóa đối tượng | Mục tiêu cần được xác định | Không |

---

## 6. `kubectl apply` quản lý các thay đổi như thế nào?

Cơ chế apply quan trọng vì nhiều người, HPA, admission webhook và các controller có thể tương tác với **cùng một object**. Không phải chỉ có một người thay đổi YAML rồi ghi lên cluster.

### 6.1. Client-side apply

Trong chế độ **client-side apply** truyền thống, `kubectl apply` dùng thông tin từ:

1. Cấu hình đang được gửi (*modified*).
2. Cấu hình đã apply trước đó (*last-applied configuration*), thường lưu trong annotation `kubectl.kubernetes.io/last-applied-configuration`.
3. Trạng thái live hiện tại đọc từ API server.

Từ đó client tính patch thích hợp để gửi. Mục đích là xử lý sự khác biệt giữa điều khai báo, cấu hình đã apply và object hiện hành, giảm việc thay thế toàn bộ object một cách mù quáng.

Ví dụ:

```bash
kubectl -n demo-manifest apply view-last-applied deployment/web
```

Lệnh trên đọc cấu hình last-applied nếu có. Không phải mọi đối tượng đều có annotation này: đối tượng được tạo bằng `create`, được controller tạo, hoặc được quản lý bằng server-side apply có thể khác.

Khi dùng client-side apply trên object đã tồn tại nhưng chưa có last-applied, `kubectl` có thể bổ sung thông tin để quản lý cấu hình và đưa ra cảnh báo. Vì vậy chuyển từ hệ thống quản lý khác sang `apply` cần cân nhắc quyền sở hữu các trường và thay đổi ngoài ý muốn.

### 6.2. Server-side apply

Kubernetes còn hỗ trợ **server-side apply (SSA)**:

```bash
kubectl apply --server-side \
  --field-manager=lesson-manifest \
  -f web-demo.yaml
```

Ở đây API server xử lý khai báo apply và quản lý **field ownership** qua `metadata.managedFields`. Field manager giúp biết tác nhân nào đang sở hữu trường nào.

Ví dụ nếu một controller khác sở hữu trường mà bạn muốn thay đổi, API có thể báo **field conflict** thay vì tự động ghi đè. Điều này đặc biệt quan trọng với HPA hoặc nhiều công cụ cùng thao tác Deployment.

**Không tự ý dùng `--force-conflicts`** để giải quyết mọi lỗi: ép nhận ownership có thể ghi đè ý định của controller khác. Cần xác định tác nhân nào nên sở hữu trường, rồi điều chỉnh manifest/quy trình quản lý phù hợp.

### 6.3. CSA và SSA không phải hai kiểu object khác nhau

Cả client-side apply và server-side apply đều thao tác **đối tượng Kubernetes API** như nhau. Khác biệt nằm ở cách tính cập nhật, metadata quản lý field và xử lý xung đột.

| Nội dung | Client-side apply | Server-side apply |
| --- | --- | --- |
| Tính toán apply | Chủ yếu phía `kubectl` client | Chủ yếu phía API server |
| Dấu vết cấu hình | Annotation last-applied truyền thống | `managedFields` và field manager |
| Chia sẻ quyền sở hữu field | Không biểu diễn chi tiết ownership như SSA | API server theo dõi ownership và phát hiện conflict |
| Kích hoạt | `kubectl apply -f ...` theo chế độ mặc định truyền thống | `kubectl apply --server-side -f ...` |
| Khi chuyển đổi | Cần xem object và annotation hiện có | Cần lập kế hoạch migration field ownership |

Không nên trộn hai chế độ ngẫu nhiên trên cùng workload do nhiều controller quản lý. Với cluster đã có GitOps, hãy theo cơ chế apply/field manager mà công cụ đó định nghĩa.

### 6.4. Thay đổi manifest và thay đổi ngoài manifest

Giả sử manifest ghi `replicas: 2`; người vận hành sau đó chạy:

```bash
kubectl -n demo-manifest scale deployment/web --replicas=4
```

Cluster có thể có 4 replica, trong khi file nguồn vẫn ghi 2. Điều xảy ra khi bạn chạy `apply` lại **phụ thuộc chế độ apply, field ownership, field đã thay đổi, controller và công cụ quản lý cấu hình**. Không nên hứa rằng mọi lần apply đều ghi đè mọi thay đổi imperative ngay lập tức.

Cách kiểm tra đúng:

```bash
kubectl -n demo-manifest get deployment web \
  -o jsonpath='{.spec.replicas}{"\n"}'

kubectl diff -f web-demo.yaml
kubectl -n demo-manifest describe deployment web
```

Sau đó quyết định giá trị nào là nguồn đúng, sửa file hoặc cơ chế quản lý replicas, rồi áp dụng/đồng bộ bằng quy trình phù hợp.

### 6.5. Server-side apply không giải quyết logic ứng dụng

Dù SSA quản lý field conflicts tốt, nó không xác minh:

- Image có chạy được hoặc không chứa lỗi.
- Container có thể nối database/broker hay không.
- Service selector có backend `Ready` thực tế hay không.
- Migration schema có tương thích với cả phiên bản cũ và mới hay không.
- Rollout có đạt SLO sau triển khai không.

Field ownership là cơ chế quản lý **API field**, không phải kiểm thử hành vi dịch vụ.

---

## 7. Workflow an toàn: sửa file, xem diff, áp dụng, kiểm tra

Quy trình quản lý manifest tốt thường có dạng:

```mermaid
flowchart TD
    E["Sửa manifest trong repository"] --> V["Lint/schema check và dry-run"]
    V --> D["kubectl diff / review thay đổi"]
    D --> P{"Thay đổi và quyền phù hợp?"}
    P -->|Chưa| E
    P -->|Đã duyệt| A["kubectl apply hoặc GitOps sync"]
    A --> R["Quan sát rollout, Pods, Events"]
    R --> H{"Ứng dụng đạt kiểm tra sức khỏe/SLI?"}
    H -->|Có| G["Ghi nhận release và theo dõi"]
    H -->|Không| I["Khoanh vùng, sửa manifest hoặc rollback theo quy trình"]
    I --> E
```

### 7.1. Trước khi apply: xác định đích

```bash
kubectl config current-context
kubectl config get-contexts
kubectl auth can-i create deployments -n demo-manifest
kubectl auth can-i patch deployments -n demo-manifest
```

Cần hiểu:

- **Context** xác định cluster/user/namespace mặc định.
- **Namespace** trong manifest quyết định vị trí tạo tài nguyên namespaced.
- **RBAC** có thể cho phép `get` nhưng không cho `create`, `patch`, `update` hay `delete`.
- **Admission/policy** có thể từ chối dù RBAC cho phép.
- **Quota và LimitRange** có thể cản trở workload nếu yêu cầu tài nguyên vi phạm.

`kubectl auth can-i` là phép kiểm tra quyền, **không** là đảm bảo manifest sẽ được chấp nhận hoặc ứng dụng sẽ chạy.

### 7.2. `--dry-run=client` và `--dry-run=server` khác nhau

```bash
kubectl apply --dry-run=client -f web-demo.yaml
```

- Chủ yếu kiểm tra tại client; không ghi resource.
- Không chứng minh admission, RBAC, quota, scheduling hay runtime.
- Không thay thế validation chuyên sâu schema/policy.

```bash
kubectl apply --dry-run=server -f web-demo.yaml
```

- Gửi yêu cầu mô phỏng đến API server với dry-run, cho kiểm tra phía server mà không lưu các thay đổi của request.
- Có thể thực thi xác thực, phân quyền, validation và các cơ chế admission hỗ trợ dry-run.
- Có thể thất bại nếu admission webhook không tương thích dry-run hoặc namespace/phụ thuộc chưa tồn tại.
- Không tạo Pod thật hay chứng minh Service, image, volume hoạt động.

**Tình huống namespace mới:** Nếu server-side dry-run đồng thời “tạo” Namespace và các đối tượng trong đó, Namespace không được lưu giữa các request; hãy tách bước hoặc kiểm tra trong namespace có sẵn, như đã lưu ý ở mục 3.3.

### 7.3. `kubectl diff -f`: xem khác biệt trước khi cập nhật

Khi namespace và các đối tượng đã tồn tại:

```bash
kubectl diff -f web-demo.yaml
```

`diff` giúp xem chênh lệch mà apply dự kiến tạo ra, thường bằng cơ chế dry-run phía server. Cần quyền tương ứng; output có thể chứa thông tin cấu hình, nên thận trọng với Secret và log CI.

Một số môi trường dùng **exit code khác không** để biểu thị có khác biệt, và lỗi API cũng có mã khác. Khi tự động hóa, phân biệt **có diff** với **lệnh thực sự lỗi** theo tài liệu phiên bản `kubectl`, thay vì coi mọi exit code khác 0 đều giống nhau.

### 7.4. Apply và giám sát trạng thái

```bash
kubectl apply -f web-demo.yaml
kubectl -n demo-manifest rollout status deployment/web \
  --timeout=180s
kubectl -n demo-manifest get deployments,pods,services -o wide
kubectl -n demo-manifest get events --sort-by=.lastTimestamp
```

Cách đọc:

- `created`/`configured`/`unchanged` mô tả thao tác API.
- `rollout status` theo dõi Deployment rollout, không phải health check mọi chức năng nghiệp vụ.
- `get pods` chỉ ra `Pending`, `Running`, `Ready` và node.
- Events giúp đọc `FailedScheduling`, `FailedMount`, `ImagePullBackOff`, probe failure.
- `logs` và HTTP tests cần thiết để đánh giá hành vi ứng dụng.

### 7.5. Rollout khác với apply

Một Deployment cập nhật Pod template (ví dụ image) sẽ sinh đợt rollout. Nhưng thay label ngoài Pod template, sửa ConfigMap hoặc một số trường của Service **không nhất thiết** tạo rollout Deployment.

Ví dụ:

```bash
kubectl -n demo-manifest rollout history deployment/web
kubectl -n demo-manifest rollout status deployment/web
kubectl -n demo-manifest describe deployment web
```

`kubectl rollout undo` có thể quay về một revision Deployment cũ theo lịch sử ReplicaSet còn lưu, nhưng nó **không tự hoàn nguyên mọi đối tượng** như Service, ConfigMap, Secret, PVC hay database schema. Nếu GitOps đang quản lý image trong Git, phải đồng bộ nguồn với chiến lược rollback để tránh tái áp dụng bản lỗi.

---

## 8. Cập nhật Deployment bằng manifest: một ví dụ có kiểm soát

### 8.1. Thay số replica qua file

Trong `web-demo.yaml`, sửa:

```diff
 spec:
-  replicas: 2
+  replicas: 3
```

Đây là **minh họa diff**, không phải manifest YAML hoàn chỉnh. Các bước:

```bash
kubectl diff -f web-demo.yaml
kubectl apply -f web-demo.yaml
kubectl -n demo-manifest rollout status deployment/web
kubectl -n demo-manifest get pods -o wide
```

Controller sẽ cố tạo đủ ba Pod. Nếu không đủ CPU/memory hay quota, Pod có thể `Pending`. Giải pháp là kiểm tra requests, node capacity, scheduling, autoscaler nếu có; không nên tăng số replicas liên tục khi Pod còn không được đặt chỗ.

### 8.2. Thay image qua file

Sửa trường `spec.template.spec.containers[].image` trong manifest:

```diff
-          image: nginx:stable-alpine
+          image: nginx:1.29-alpine
```

Đây là ví dụ thay phiên bản cần **xác minh tag thực sự tồn tại** và đã được kiểm thử trên registry của bạn. Khi apply, Deployment controller tạo revision mới do Pod template thay đổi:

```bash
kubectl diff -f web-demo.yaml
kubectl apply -f web-demo.yaml
kubectl -n demo-manifest rollout status deployment/web
kubectl -n demo-manifest rollout history deployment/web
```

Bản cũ và mới có thể cùng chạy trong một giai đoạn rolling update. Ứng dụng thực tế phải bảo đảm readiness đúng, graceful shutdown, tính tương thích API/schema, khả năng xử lý request trong lúc chuyển phiên bản và kiểm thử nghiệp vụ sau release.

### 8.3. Cảnh báo trường immutable

Không phải mọi giá trị trong manifest đều thay đổi trực tiếp được. Ví dụ `Deployment.spec.selector` thường là trường **không thể cập nhật** sau khi đã tạo. Nếu bạn thay selector tùy tiện, API server có thể trả lỗi invalid/immutable.

Cách tiếp cận:

1. Đọc thông báo API để xác định field gây lỗi.
2. Kiểm tra liệu có cần tạo resource mới với selector khác hay không.
3. Lập kế hoạch chuyển traffic, Service labels, owner, và xóa resource cũ theo quy trình.
4. Kiểm chứng dữ liệu/stateful dependencies nếu thay đổi liên quan volume hoặc danh tính.

Tránh xóa và tạo lại resource production một cách tự động chỉ để vượt qua lỗi immutable.

---

## 9. Imperative dùng được trong những trường hợp nào?

### 9.1. Tạo thử nhanh trên namespace cô lập

Khi muốn xem cơ chế Pod mà chưa cần viết nhiều YAML:

```bash
kubectl -n demo-manifest run hello \
  --image=nginx:stable-alpine --restart=Never

kubectl -n demo-manifest get pod hello -o wide
kubectl -n demo-manifest describe pod hello

kubectl -n demo-manifest delete pod hello
```

`kubectl run` tạo một Pod thử nghiệm theo các tham số command. Khi Pod đó lỗi hoặc bị xóa, **không có Deployment/ReplicaSet nào bảo đảm tạo lại** trừ khi bạn thực sự tạo controller quản lý nó. Nếu cần application lifecycle, dùng Deployment hoặc controller phù hợp.

### 9.2. Tạo Deployment nhanh rồi chuyển thành manifest được quản lý

```bash
kubectl -n demo-manifest create deployment quick-web \
  --image=nginx:stable-alpine
```

Lệnh hữu ích cho demo, nhưng khi workload trở thành thành phần vận hành lâu dài, nên mô tả cấu hình trong manifest nguồn được review.

Bạn có thể xem object thực tế:

```bash
kubectl -n demo-manifest get deployment quick-web -o yaml
```

**Đừng copy nguyên output này làm manifest nguồn** mà không loại bỏ các metadata do cluster sinh (`uid`, `resourceVersion`, `managedFields`, `status`...) và xem xét các trường mặc định. Cần kiểm tra quyền field và cách quản lý rollout trước khi chuyển sang apply.

Xóa đối tượng thử nghiệm sau khi đã ghi nhận bài học:

```bash
kubectl -n demo-manifest delete deployment quick-web
```

### 9.3. Xử lý khẩn cấp có kiểm soát

Giả sử API đang quá tải và đội vận hành quyết định tăng replicas tạm thời:

```bash
kubectl -n demo-manifest scale deployment/web --replicas=4
```

Việc tăng replicas có thể giảm áp lực **nếu** node đủ tài nguyên và backend hỗ trợ; cũng có thể không giúp nếu nghẽn ở database/queue. Sau thao tác:

1. Quan sát Pod mới có được schedule và `Ready` không.
2. Xem latency/error rate và capacity.
3. Ghi nhận thao tác/tác động trong nhật ký sự cố.
4. Cập nhật manifest/Git hoặc cơ chế autoscaler theo quyết định cuối cùng.
5. Xác nhận GitOps/HPA có phản ứng cạnh tranh hay không.

Điểm quan trọng là **lệnh trực tiếp vẫn có chỗ đứng**, nhưng cần phối hợp với hệ thống quản lý desired state và bằng chứng vận hành.

### 9.4. Nhận biết và quản lý configuration drift

Ví dụ:

```text
Manifest trong Git:
  Deployment/web spec.replicas = 2

Cluster live sau kubectl scale:
  Deployment/web spec.replicas = 4
```

Đây là **drift giữa nguồn và cluster**. Không nên giả định nó luôn tự biến mất; điều xảy ra khi công cụ đồng bộ chạy lại phụ thuộc chiến lược apply, field manager và chính sách GitOps.

Để quản lý:

- Xác định nguồn cấu hình nào được quyền điều khiển trường.
- Kiểm tra `kubectl diff -f`, `kubectl get -o yaml` và lịch sử thay đổi.
- Với workloads dùng HPA, tránh công cụ release liên tục ép `spec.replicas` xung đột với autoscaler.
- Với GitOps, sửa pull request và đồng bộ trạng thái mong muốn bằng quy trình đã đặt.
- Với incident, ghi chú mọi thay đổi imperative và đưa thay đổi cần giữ vào nguồn đã version hóa.

---

## 10. Quản lý nhiều manifest bằng thư mục và Kustomize

Khi hệ thống lớn hơn một file, bạn thường chia thành nhiều đối tượng:

```text
k8s/
  base/
    deployment.yaml
    service.yaml
    kustomization.yaml
  overlays/
    dev/
      kustomization.yaml
    prod/
      kustomization.yaml
```

Đây là **cấu trúc ví dụ để minh họa**, không phải những file được tạo kèm bài này.

### 10.1. Apply một thư mục

```bash
kubectl apply -f ./k8s/base/
```

Lệnh đọc các file manifest được hỗ trợ trong thư mục theo cơ chế của `kubectl`. Nếu cần đi vào thư mục con, có thể dùng tùy chọn `-R`/`--recursive` theo phiên bản công cụ và cấu trúc file thực tế:

```bash
kubectl apply -R -f ./k8s/
```

Hãy cẩn thận vì apply đệ quy có thể đưa cả cấu hình **dev và prod** vào cùng cluster nếu cách tổ chức thư mục không phù hợp. Không dùng cách này khi các overlay chỉ được chọn từng môi trường.

### 10.2. Kustomize: sinh manifest từ base và overlay

Kustomize giúp thay một số tham số mà không cần sao chép toàn bộ YAML. Ví dụ file `k8s/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
```

Overlay `k8s/overlays/dev/kustomization.yaml` có thể được cấu hình như:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
namespace: demo-manifest
replicas:
  - name: web
    count: 1
```

Đây là **mẫu thành phần Kustomize**, giả sử `deployment.yaml` và `service.yaml` ở `base` đã được viết hợp lệ và đặt tên `web`.

Xem kết quả cấu hình đã kết xuất:

```bash
kubectl kustomize ./k8s/overlays/dev
```

Áp dụng kết quả:

```bash
kubectl apply -k ./k8s/overlays/dev
```

Kustomize không làm controller Kubernetes hoạt động khác đi: nó **kết xuất** manifest cuối cùng rồi `kubectl` gửi đối tượng đến API. Cần review bản kết xuất trong pipeline để biết thực sự sẽ áp dụng gì.

### 10.3. Helm, GitOps và ranh giới trách nhiệm

Helm giúp dùng template/chart để sinh và quản lý một release; GitOps controller như Argo CD hoặc Flux (nếu được cài) liên tục đồng bộ tài nguyên theo nguồn cấu hình. Dù công cụ khác nhau, các câu hỏi vẫn giống:

- Nguồn mong muốn ở đâu?
- Ai được phép thay đổi nguồn đó?
- Ai sở hữu trường trên object live?
- Làm cách nào so sánh diff, triển khai, xác minh và rollback?
- Khi có thay đổi manual, công cụ đồng bộ sẽ cảnh báo, giữ lại hay hoàn tác?

Không nhầm *declarative manifest* với việc có sẵn GitOps: `kubectl apply` thủ công là thao tác khai báo, nhưng **không tự tạo vòng đồng bộ liên tục từ Git**. Kubernetes controller điều chỉnh các Pod theo Deployment `spec`; GitOps controller mới có trách nhiệm đồng bộ manifest từ Git nếu tổ chức triển khai cơ chế đó.

---

## 11. Vận hành an toàn: context, quyền, dữ liệu và idempotency

### 11.1. Luôn xác định context và namespace

Một câu lệnh đúng cú pháp nhưng chạy sai context có thể ảnh hưởng cluster production. Quy trình tối thiểu:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl -n demo-manifest get deployments
```

Bạn có thể dùng `--context` để chọn context một cách tường minh cho câu lệnh khi cần. Chỉ đổi context mặc định nếu chủ động, nhất là trên máy có nhiều kubeconfig.

Namespace trong manifest cho một resource namespaced cũng cần được kiểm tra. Không nhập nhằng giữa `dev`, `staging` và `prod` khi tự động hóa.

### 11.2. Quyền Kubernetes API khác với quyền của ứng dụng

Để tạo Deployment, chủ thể cần quyền API tương ứng, thường `create` trên `deployments` thuộc group `apps` trong namespace đích; apply cập nhật cần verb phù hợp như `patch`. Để tạo Namespace cần quyền với resource **cấp cluster** `namespaces`.

```bash
kubectl auth can-i create namespaces
kubectl auth can-i create deployments -n demo-manifest
kubectl auth can-i patch deployments -n demo-manifest
kubectl auth can-i create services -n demo-manifest
```

Kubernetes RBAC không bảo đảm người dùng cuối có quyền gọi endpoint nghiệp vụ của ứng dụng; ứng dụng phải có cơ chế authentication/authorization riêng.

### 11.3. Admission, ResourceQuota và LimitRange

Ngay cả khi RBAC cho phép, API server có thể từ chối manifest bởi:

- YAML sai schema/field không hợp lệ.
- Admission policy yêu cầu label, resource requests, image registry, security context...
- `ResourceQuota` giới hạn số Pod, CPU, memory hoặc các tài nguyên khác.
- LimitRange quy định request/limit mặc định hoặc phạm vi cho phép.
- Trường immutable hoặc xung đột cập nhật.

Đọc thông báo từ API server trước khi sửa bừa cấu hình. Việc đặt `--validate=false` không tạo thêm quyền và không bỏ qua admission server-side.

### 11.4. Không đưa bí mật vào manifest công khai

Một Secret manifest có thể chứa dữ liệu dạng Base64 trong `data`, nhưng **Base64 là mã hóa biểu diễn, không phải mã hóa bảo mật**. Đưa Secret vào repository công khai hoặc log CI vẫn làm lộ dữ liệu. Sử dụng giải pháp quản lý Secret phù hợp tổ chức, cấp quyền tối thiểu, kiểm soát audit/rotation và mã hóa dữ liệu lưu trữ ở tầng cluster khi cần.

`kubectl diff` và một số lệnh xuất YAML có thể tiết lộ thông tin nhạy cảm. Chỉ chia sẻ output sau khi đã kiểm tra nội dung.

### 11.5. Idempotency của apply có giới hạn

Trong phạm vi API, áp dụng lặp lại cùng một manifest có mục tiêu hội tụ về trạng thái tương ứng. Nhưng:

- Admission webhook có thể bổ sung mặc định hoặc thay đổi đối tượng.
- Controllers khác có thể cập nhật field của họ.
- Giao diện API và schema có thể thay đổi theo version.
- Pod có thể bị thay thế vì node hỏng, liveness fail hoặc rollout.
- Không thể bảo đảm dữ liệu nghiệp vụ, database migration, job side effects sẽ idempotent chỉ vì đã dùng `apply`.

Idempotency của cập nhật **cấu hình Kubernetes** và idempotency của **xử lý nghiệp vụ** là hai yêu cầu riêng.

---

## 12. Troubleshooting: thông báo lỗi cho biết lỗi ở bước nào

| Triệu chứng | Nguyên nhân thường gặp | Cách tiếp cận |
| --- | --- | --- |
| `error validating data` hoặc sai schema | Field sai tên/kiểu, indentation, `apiVersion` | `kubectl explain`, schema, `--dry-run=server` nếu phù hợp |
| `no matches for kind ... in version ...` | API group/version không được phục vụ hoặc CRD chưa cài | `kubectl api-versions`, `api-resources`, kiểm tra CRD |
| `Forbidden` | RBAC không cho verb/resource/namespace hoặc policy chặn | `kubectl auth can-i`, đọc thông báo đầy đủ |
| `AlreadyExists` khi `create -f` | Đối tượng đã tồn tại | Xác minh object, dùng `apply` nếu mục tiêu là cập nhật |
| `Conflict` khi cập nhật | ResourceVersion hoặc ownership conflict | Đọc lại object, đánh giá manager, xử lý có chủ đích |
| `field is immutable` | Đang thay giá trị không thể sửa trực tiếp | Lập kế hoạch resource mới/migration |
| `configured` nhưng Deployment chưa Ready | Scheduler/image/probe/volume/app | `rollout status`, `describe`, Events, logs |
| `unchanged` nhưng ứng dụng trả lỗi | Manifest không đổi, lỗi runtime/dependency | Đọc Pod, Service, readiness, application logs |
| Scale xong vẫn chỉ có ít Pod | Thiếu node/quota, scheduler constraints, Pod lỗi | So sánh desired với ready, xem Pod Events |
| Bản sửa live biến mất | GitOps hoặc controller khác đồng bộ theo nguồn | Xác định owner, sửa nguồn và chính sách sync |
| Tăng replica không cải thiện latency | Bottleneck ở database, queue, CPU throttling, networking | Kiểm tra metrics và dependency ứng dụng |
| `kubectl diff` báo lỗi | Quyền, namespace không tồn tại, schema hoặc API | Phân biệt exit code có khác biệt với lỗi API |
| Service tồn tại nhưng không truy cập được | Selector/endpoint/port, readiness, dataplane | `get endpointslices`, `describe svc`, test request |

### 12.1. Một chuỗi lệnh khoanh vùng nhanh

```bash
kubectl -n demo-manifest get deployment,replicaset,pod,service -o wide
kubectl -n demo-manifest describe deployment web
kubectl -n demo-manifest get events --sort-by=.lastTimestamp
kubectl -n demo-manifest get endpointslices \
  -l kubernetes.io/service-name=web

# Lấy Pod thực trước khi kiểm tra:
kubectl -n demo-manifest get pods -l app=web

# Thay TEN_POD bằng tên cụ thể:
kubectl -n demo-manifest describe pod TEN_POD
kubectl -n demo-manifest logs TEN_POD -c nginx --tail=100
```

Nếu container từng bị restart và có log phiên trước:

```bash
kubectl -n demo-manifest logs TEN_POD -c nginx \
  --previous --tail=100
```

`--previous` chỉ có ích khi có phiên container trước đó. Sự kiện cũng có thể hết hạn; cần kết hợp log ứng dụng, kubelet/runtime và metrics khi có.

### 12.2. Ví dụ: apply thành công nhưng một Pod `Pending`

Triệu chứng:

```text
deployment.apps/web configured
NAME                      READY   STATUS
web-aaaaaaaaaa-11111      1/1     Running
web-aaaaaaaaaa-22222      0/1     Pending
```

Phân tích:

1. API đã nhận manifest, Deployment controller đã tạo đối tượng Pod.
2. Đọc `kubectl describe pod` để xác định Pod chưa có node hay đã gán node nhưng chờ volume/image.
3. Nếu Events ghi `FailedScheduling`/`Insufficient memory`, vấn đề thuộc requests, capacity, quota hoặc scheduling constraints, không phải YAML `kind: Deployment` sai.
4. Nếu Pod đã có node và `ImagePullBackOff`, xem image/registry/credential.
5. Nếu container `Running` nhưng `0/1 Ready`, xem readiness probe và ứng dụng.

**Kết luận kỹ thuật:** Thành công ở lớp Kubernetes API khác với thành công ở lớp runtime và ứng dụng.

### 12.3. Ví dụ: `apply` không thay một field như mong đợi

Một số khả năng cần xem:

- File đang sửa không phải file vừa apply; có overlay/Kustomize làm thay đổi bản kết xuất.
- Bạn đang trỏ nhầm context hoặc namespace.
- Field có default/admission mutation hoặc immutable.
- Field được controller/HPA hay field manager khác cập nhật.
- Client-side/server-side apply có khác biệt về field ownership hoặc patch tính toán.
- GitOps nhanh chóng đồng bộ trở lại cấu hình từ nguồn.

Cách kiểm tra:

```bash
kubectl config current-context
kubectl diff -f web-demo.yaml
kubectl -n demo-manifest get deployment web -o yaml
kubectl -n demo-manifest describe deployment web
```

Nếu cần điều tra field ownership, `metadata.managedFields` trong đối tượng có thể cung cấp manh mối; cần đọc cùng hành vi apply và controller. Không cưỡng ép ownership trước khi xác định tác nhân đang chịu trách nhiệm.

---

## 13. Bài tập đối chiếu declarative và imperative

Thực hiện trong namespace `demo-manifest` đã tạo ở mục 3. Có thể làm theo ba vòng để tự quan sát sự khác nhau.

### Vòng A — Tạo bằng khai báo

1. Dùng `web-demo.yaml` với `replicas: 2`.
2. Chạy `kubectl apply -f web-demo.yaml`.
3. Kiểm tra `kubectl -n demo-manifest get deployment web -o jsonpath='{.spec.replicas}{"\n"}'`.
4. Xác nhận các Pod đã `Ready`, Service có endpoint.

**Câu hỏi:** Nếu chạy lại `apply` với file giống hệt, hành vi dự kiến là gì?  
**Gợi ý:** Không có thay đổi cấu hình cần thiết thì output thường là `unchanged`. Pod vẫn có thể đổi vì các điều kiện vận hành khác, nên đọc trạng thái thực tế.

### Vòng B — Thao tác trực tiếp

Chạy:

```bash
kubectl -n demo-manifest scale deployment/web --replicas=3
kubectl -n demo-manifest get deployment web -o wide
```

Sau đó **chưa sửa** file `web-demo.yaml`. So sánh:

- `.spec.replicas` live trên cluster.
- `spec.replicas` trong manifest.
- Kết quả `kubectl diff -f web-demo.yaml`.

**Câu hỏi:** Tại sao cần một nguồn cấu hình chính thức khi nhiều người cùng quản lý?  
**Gợi ý:** Nếu không, cấu hình ở Git và cluster có thể khác; khó xác định ai sở hữu giá trị và lúc nào thay đổi được thực hiện.

### Vòng C — Trả quyết định về nguồn khai báo

Quyết định trạng thái mong muốn cuối cùng là ba replica hay hai replica. Sửa manifest phù hợp, kiểm tra diff, rồi đồng bộ theo quy trình của bạn:

```bash
kubectl diff -f web-demo.yaml
kubectl apply -f web-demo.yaml
kubectl -n demo-manifest rollout status deployment/web
kubectl -n demo-manifest get pods -o wide
```

**Câu hỏi:** Nếu `apply` không đưa live state về giá trị mong muốn, cần điều tra gì?  
**Gợi ý:** Chế độ apply, annotation last-applied, managedFields, ownership conflicts, HPA/GitOps, namespace/context và field immutable.

### Bài mở rộng — So sánh `create -f` với `apply -f`

Trên một đối tượng demo **chưa tồn tại** (dùng tên khác để không đụng `web`), thử:

```bash
kubectl -n demo-manifest create configmap temporary-info \
  --from-literal=mode=lab

kubectl -n demo-manifest get configmap temporary-info -o yaml
```

Lặp `kubectl create configmap temporary-info ...` sẽ gặp tên trùng. Đây là hành vi tạo đối tượng imperative; manifest apply có cơ chế quản lý cập nhật khác. Đừng ghi Secret hay token thật vào `--from-literal`.

Dọn riêng ConfigMap ví dụ:

```bash
kubectl -n demo-manifest delete configmap temporary-info
```

---

## 14. Các nguyên tắc làm việc nhóm và GitOps

### 14.1. Lưu và review manifest trong repository

Một thay đổi release nên có:

- File nguồn và môi trường đích rõ ràng.
- Commit/PR mô tả thay image, replicas, resource limits hay Service.
- Kiểm tra schema, policy, diff và tác động đến phụ thuộc.
- Người chịu trách nhiệm duyệt và phương án rollback.
- Theo dõi rollout và SLI/SLO sau triển khai.

Nếu manifest sinh từ template Helm/Kustomize, **bản đã render** mới là dữ liệu API server nhận. Đừng chỉ review giá trị template mà bỏ qua YAML sau kết xuất.

### 14.2. Giữ ranh giới với HPA

HPA là controller điều chỉnh số replica của workload dựa trên metrics theo cấu hình. Khi một Deployment được HPA quản lý, hãy thiết kế rõ **ai sở hữu trường replicas**.

Ví dụ có HPA quản lý `web`, một công cụ release liên tục ghi `spec.replicas: 2` có thể tạo hành vi tranh chấp hoặc dao động ngoài ý muốn. Cách xử lý phụ thuộc công cụ: có thể không quản lý replicas trong manifest đã được HPA kiểm soát, dùng chính sách ignore-differences hoặc cấu hình field management phù hợp; cần kiểm thử theo cluster/GitOps thực tế.

### 14.3. Không sửa trực tiếp Pod do Deployment quản lý để release

Pod được sinh từ Pod template của Deployment thông qua ReplicaSet. Nếu bạn sửa Pod live, controller có thể thay Pod bằng bản khác theo template đang quản lý. Cập nhật đúng cấp:

```text
Git/manifest Deployment
   ↓
Deployment.spec.template
   ↓
ReplicaSet mới / rollout
   ↓
Pod mới với cấu hình tương ứng
```

Với StatefulSet, DaemonSet, Job, CronJob cần dùng controller/workload thích hợp; không dùng một chuỗi lệnh `kubectl run` làm cơ chế tự phục hồi production.

### 14.4. Rollback phải cùng hiểu về nguồn cấu hình

Nếu phát hành mới gặp lỗi:

1. Dựa vào logs, metrics và tiến độ rollout để xác nhận nguyên nhân.
2. Chọn phương án quay lại image/config tương thích; cân nhắc database migration và side effects.
3. Nếu dùng GitOps, revert hoặc chỉnh nguồn rồi để controller đồng bộ theo chính sách.
4. Nếu dùng `kubectl rollout undo` như thao tác khẩn cấp, sau đó đồng bộ manifest/Git để tránh phiên bản lỗi quay lại.
5. Kiểm thử hành vi nghiệp vụ và quan sát sau rollback; không coi `rollout status` là toàn bộ xác nhận.

---

## 15. An toàn khi dọn tài nguyên thực hành

Khi đã học xong và **xác nhận context, namespace và dữ liệu**:

```bash
kubectl config current-context
kubectl -n demo-manifest get all
kubectl -n demo-manifest get persistentvolumeclaims
```

Nếu namespace `demo-manifest` chỉ được dùng cho bài này, không có tài nguyên chung hoặc dữ liệu cần lưu:

```bash
kubectl delete namespace demo-manifest
```

Việc xóa Namespace sẽ xóa toàn bộ các tài nguyên namespaced bên trong theo cơ chế Kubernetes, **kể cả những loại không được `kubectl get all` liệt kê**. PVC/PV có thể kéo theo xử lý dữ liệu theo reclaim policy. Không thực hiện trên namespace chung, staging hoặc production.

Để dọn một tài nguyên cụ thể khi muốn giữ namespace, dùng lệnh xác định chính xác:

```bash
kubectl -n demo-manifest delete deployment web
kubectl -n demo-manifest delete service web
```

Những lệnh trên cũng là thay đổi imperative; nếu manifest/GitOps vẫn yêu cầu hai resource, chúng có thể được tạo lại khi quy trình đồng bộ chạy. Luôn đảm bảo **nguồn mong muốn** phản ánh kết quả xóa đã được phê duyệt.

---

## 16. Các nhầm lẫn phổ biến

**“Có file YAML nghĩa là thao tác declarative.”**  
Không hẳn. `create -f` dùng YAML để tạo một lần; `apply -f` dùng YAML để diễn đạt cấu hình sẽ được hội tụ qua các lần áp dụng. Tính declarative thuộc **cách quản lý trạng thái**, không chỉ định dạng file.

**“`kubectl apply` thành công nghĩa là ứng dụng đã chạy.”**  
Không. API đã chấp nhận thay đổi; controller, scheduler, kubelet, CNI, volume và ứng dụng vẫn còn việc để làm. Kiểm tra `rollout status`, `get pods`, readiness, Events và request thực tế.

**“Chạy lại apply sẽ xóa mọi resource không còn trong file.”**  
Không theo mặc định. Xóa tài nguyên cần thao tác hoặc cơ chế prune được cấu hình, phải đặc biệt chú ý volume và tài nguyên chia sẻ.

**“Chỉnh live bằng `scale` hoặc `edit` cũng là sửa file Git.”**  
Không. Những lệnh này thay object trên cluster. Muốn giữ thay đổi lâu dài trong quy trình GitOps, cập nhật nguồn theo cách được tổ chức quy định.

**“Client-side dry-run đã bảo đảm được RBAC/admission và runtime.”**  
Không. Client dry-run chủ yếu kiểm tra phía client; server dry-run kiểm tra thêm lớp server nhưng cũng chưa chạy Pod thật. Cần kiểm thử sau rollout.

**“Scale nhiều replica luôn giúp hệ thống nhanh hơn.”**  
Không nếu thiếu node hoặc nghẽn tại database, network, queue, disk. HPA/node autoscaling và sizing phải phối hợp với giới hạn ứng dụng.

**“Khi `kubectl diff` không hiện thay đổi, mọi thứ khỏe.”**  
Diff chỉ so sánh cấu hình theo cơ chế apply; runtime có thể lỗi và các điều kiện nghiệp vụ không được kiểm tra bởi diff.

**“`kubectl replace --force` là một cách apply mạnh hơn.”**  
Không. Force replace có thể xóa/tạo lại object, làm thay đổi identity và gây gián đoạn. Dùng đúng API update/apply và thiết kế migration khi gặp immutable field.

**“Server-side apply có field manager thì không cần phân quyền RBAC.”**  
Không. SSA vẫn đi qua API server và yêu cầu xác thực, ủy quyền, admission. Field ownership và RBAC giải quyết hai vấn đề khác nhau.

---

## 17. Câu hỏi tự kiểm tra

**Câu 1.** `kubectl create -f web-demo.yaml` và `kubectl apply -f web-demo.yaml` khác nhau thế nào khi Deployment đã tồn tại?

**Định hướng:** `create` thường bị từ chối vì `AlreadyExists`; `apply` tính thay đổi theo khai báo và có thể cập nhật resource hiện có.

**Câu 2.** Manifest ghi `replicas: 2`, nhưng cluster đang có ba replica do `kubectl scale`. Đây là vấn đề gì?

**Định hướng:** Có sự khác biệt giữa cấu hình nguồn và trạng thái live (drift). Cần xác định owner của field, HPA/GitOps, loại apply và giá trị mong muốn cuối cùng.

**Câu 3.** Vì sao apply thành công không bảo đảm Pod nhận được traffic qua Service?

**Định hướng:** Phải có Pod được schedule, container chạy, probe `Ready`, Service selector và endpoint phù hợp, dataplane/mạng hoạt động và ứng dụng nghe đúng cổng.

**Câu 4.** Khi nào dùng `--dry-run=client`, khi nào dùng `--dry-run=server`?

**Định hướng:** Client phù hợp kiểm tra sơ bộ mà không ghi; server giúp kiểm tra API/admission/validation ở cluster thật nhưng không thực thi workload, có thể cần namespace tồn tại và quyền server.

**Câu 5.** Nếu dùng HPA, tại sao không nên để hai hệ thống liên tục ghi `.spec.replicas` không phối hợp?

**Định hướng:** HPA cập nhật replica mục tiêu theo metrics; công cụ khác ép giá trị có thể tạo xung đột hoặc scale không như mong muốn. Cần phân định quyền sở hữu.

**Câu 6.** `kubectl apply -f` có xóa Deployment nếu bạn xóa đoạn Deployment khỏi file không?

**Định hướng:** Không mặc định. Cần một quy trình xóa/prune có kiểm soát và xem xét tài nguyên phụ thuộc.

**Câu 7.** Đổi `Deployment.spec.selector` gây lỗi immutable. Nên làm gì?

**Định hướng:** Xác định trường immutable, thiết kế resource/migration mới nếu cần; tránh xóa production vội vàng và kiểm tra Service selector/traffic.

**Câu 8.** Vì sao `kubectl get deployment -o yaml` không nên chép nguyên làm manifest nguồn?

**Định hướng:** Output chứa metadata/status do cluster tạo, field mặc định và managedFields; cần chuẩn hóa spec mong muốn và quyền field management.

**Câu 9.** `kubectl diff` có thể thay thế smoke test và kiểm tra SLO không?

**Định hướng:** Không; diff chỉ cho thấy chênh lệch cấu hình dự kiến. Phải kiểm tra trạng thái runtime, request path và metrics nghiệp vụ.

**Câu 10.** Khi lỗi sau rollout, tại sao `kubectl rollout undo` chưa phải rollback hoàn chỉnh?

**Định hướng:** Nó xử lý revision Deployment; ConfigMap, Secret, Service, database schema, dữ liệu và nguồn Git có thể vẫn ở phiên bản khác.

---

## 18. Bảng ghi nhớ và quy trình đề xuất

| Mục tiêu | Thao tác phù hợp | Xác minh |
| --- | --- | --- |
| Xem đích cluster | `kubectl config current-context` | Đúng cluster/user/namespace |
| Khai báo ứng dụng | Viết Deployment/Service YAML | API schema, labels/selectors, image/port |
| Kiểm tra trước | `apply --dry-run=client`, khi phù hợp `--dry-run=server` | Không có lỗi schema/policy rõ ràng |
| Review thay đổi | `kubectl diff -f ...` hoặc review manifest render | Field thay đổi đúng ý định |
| Tạo/cập nhật khai báo | `kubectl apply -f ...` | Output API và trạng thái object |
| Chờ rollout | `kubectl rollout status deployment/...` | Pod template đã rollout theo điều kiện Deployment |
| Kiểm tra ứng dụng | `get`, `describe`, `logs`, Events, request test | `Ready`, endpoint, SLI/SLO phù hợp |
| Tạo demo nhanh | `kubectl run`, `create deployment` | Đặt tên/namespace riêng, dọn sau |
| Chỉnh runtime trực tiếp | `scale`, `set image`, `patch`, `edit` | Xác nhận kết quả và đồng bộ nguồn |
| Kiểm tra drift | Diff, live object, GitOps status, field ownership | Nguồn quản lý và cluster thống nhất |
| Khôi phục/xóa | Revert nguồn/rollout theo kế hoạch; `delete` có kiểm soát | Dịch vụ và dữ liệu vẫn đáp ứng yêu cầu |

**Điểm cần nhớ:** `kubectl` là công cụ gửi yêu cầu tới Kubernetes API. Với **manifest + apply**, bạn quản lý trạng thái mong muốn qua cấu hình có thể review và tái sử dụng. Với **lệnh trực tiếp**, bạn thao tác nhanh lên cluster nhưng cần ghi nhận và xử lý drift khi có nguồn cấu hình chính thức. Cả hai đều phải đi qua RBAC/admission và được xác minh bằng trạng thái workload thực tế. Trong triển khai an toàn, hãy duy trì chu trình: **kiểm tra context → sửa manifest → kiểm tra và xem diff → apply → quan sát rollout → kiểm thử dịch vụ → ghi nhận kết quả**.

### Tài liệu tham khảo

- [Kubernetes Objects](https://kubernetes.io/docs/concepts/overview/working-with-objects/) — Đối tượng API và trạng thái mong muốn.
- [Declarative Management of Kubernetes Objects Using Configuration Files](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/) — Quản lý đối tượng bằng `apply`.
- [Imperative Management of Kubernetes Objects Using Configuration Files](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/imperative-config/) — `create`, `replace`, `delete` với file.
- [Imperative Management of Kubernetes Objects Using Commands](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/imperative-command/) — Các lệnh trực tiếp.
- [Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/) — Field management, conflicts và migration.
- [kubectl apply](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/) — Cú pháp và tùy chọn `apply`.
- [kubectl diff](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_diff/) — So sánh thay đổi trước apply.
- [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Rollout, rollout status và revision.
- [Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/) — Tổ chức base và overlays.
- [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Quyền thao tác API.
