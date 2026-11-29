# Quản lý phụ thuộc tài nguyên và chờ điều kiện thực tế thay vì chỉ dựa vào thứ tự tệp

Một thư mục manifest có các tệp `00-namespace.yaml`, `10-config.yaml`, `20-database.yaml`, `30-api.yaml` và `40-ingress.yaml` trông có vẻ đã định nghĩa thứ tự triển khai. Tuy nhiên, Kubernetes là hệ thống **đối chiếu trạng thái mong muốn một cách bất đồng bộ**. Lệnh `kubectl apply` trả về thành công chủ yếu nói rằng API server đã chấp nhận thay đổi; nó **không** cam kết database đã khởi động, PersistentVolumeClaim (PVC) đã gắn volume, endpoint của Service đã sẵn sàng, hay Ingress đã phục vụ HTTPS đúng.

Ví dụ, API server có thể chấp nhận Deployment của ứng dụng chỉ trong vài phần giây. Sau đó scheduler mới tìm Node; kubelet kéo image; CSI xử lý attach/mount; container kết nối database; readiness probe mới báo thành công. Khi các điều kiện này chưa thỏa, tệp đứng “sau” trong danh sách vẫn có thể tạo thành công nhưng ứng dụng không hoạt động.

Bài thuộc chương **Quản lý manifest** của module Kubernetes. Mục tiêu là chuyển từ tư duy **“apply đúng thứ tự tên tệp”** sang **“khai báo phụ thuộc, có health signal đo được, chờ condition đúng và triển khai có khả năng retry/khôi phục”**. Những nguyên tắc này áp dụng từ Pod, Deployment, Service và storage đến CRD/operator, RBAC, HPA, networking, Helm, Kustomize và GitOps. Ví dụ chỉ minh họa với namespace `demo`, ứng dụng `orders-api` và các tên tài nguyên giả định; mọi lệnh thay đổi chỉ nên chạy trong môi trường được cấp phép.

## 1. Phân biệt bốn mốc của một tài nguyên

### 1.1. Tạo thành công không có nghĩa sử dụng được

```mermaid
flowchart LR
    A["Manifest được gửi"] --> B["API server chấp nhận / lưu desired state"]
    B --> C["Controller quan sát generation mới"]
    C --> D["Scheduler, kubelet, CSI, add-on reconcile"]
    D --> E["Status / Conditions cho thấy Ready hoặc Complete"]
    E --> F["Smoke test chứng minh chức năng thật"]
    B -.-> G["Apply thành công chỉ xác nhận bước này"]
```

Tùy loại tài nguyên, cần tách:

| Mốc | Ý nghĩa | Cách kiểm chứng |
| --- | --- | --- |
| **API accepted** | Manifest hợp lệ với API/admission và đã được lưu | `kubectl apply`/`kubectl get`, lỗi validation/RBAC/webhook |
| **Controller observed** | Controller đã đọc phiên bản mong muốn mới | `status.observedGeneration` nếu resource/controller có cung cấp; log reconcile |
| **Controller-reported state** | Controller tuyên bố một điều kiện như Available, Ready, Complete | `kubectl get/describe -o yaml`, `kubectl wait` với condition phù hợp |
| **Functional readiness** | Thành phần thật sự làm được nhiệm vụ cần thiết | HTTP/gRPC smoke test, DNS, EndpointSlice, kiểm tra DB/CSI/I/O, metric nghiệp vụ |

Không phải mọi resource đều có `Ready=True`. Namespace thường có `status.phase`; CRD có `Established`; Deployment có các condition `Available`/`Progressing`; Job có `Complete` hoặc `Failed`; PVC có phase `Bound`. Service nói chung **không có một condition Ready chuẩn** thể hiện backend đã hoạt động. Hãy chọn phép kiểm đúng **theo loại và mục tiêu**, không dùng `kubectl wait --for=condition=Ready` cho mọi thứ.

### 1.2. Vì sao thứ tự tệp không đủ?

Các điểm dễ nhầm:

- **Tên tệp không phải cơ chế scheduling của Kubernetes.** Đặt `01-`, `02-` không buộc kube-controller-manager, kubelet hay CSI thực hiện theo trình tự đó.
- `kubectl apply -f directory/` là thao tác gửi manifest; không tự chờ Deployment `Available` hoặc Job `Complete` theo dependency nghiệp vụ. Không dựa vào thứ tự duyệt tệp hoặc YAML document làm bảo đảm về health.
- Trong **một tệp nhiều tài liệu** (`---`), manifest có thể được API tiếp nhận theo trình tự xử lý của client, nhưng việc tài nguyên trước đã được ghi không có nghĩa controller đã hoàn thành.
- Một **Service có thể được tạo trước Pod**; điều đó hợp lệ. Service sẽ khám phá endpoint khi Pod phù hợp và sẵn sàng. Không phải mọi dependency đều yêu cầu “apply parent trước child”.
- Nhiều dependency chỉ tồn tại ở **runtime**, ví dụ Pod truy cập database, quyền cloud IAM, Secret đến từ external store hoặc DNS ngoài. API server thường không thể kiểm tra tất cả ngay lúc nhận manifest.

**Nguyên tắc:** thứ tự apply chỉ giải quyết phần phụ thuộc có tính **API/admission prerequisite**. Phụ thuộc về khả dụng và nghiệp vụ cần controller, probes, wait condition, retry và smoke test phù hợp.

## 2. Phân loại phụ thuộc: cần có object, cần controller hay cần chức năng?

### 2.1. Bốn nhóm phụ thuộc

| Nhóm | Ví dụ | Gate nên dùng |
| --- | --- | --- |
| **API discovery / schema** | Custom Resource (CR) chỉ hợp lệ sau khi CustomResourceDefinition (CRD) được đăng ký | Chờ CRD `Established`, discovery cập nhật rồi thử áp CR |
| **Đối tượng và quyền** | Pod dùng Secret/ConfigMap; operator cần ServiceAccount/RBAC; Ingress trỏ Service | Đảm bảo object và quyền thực sự tồn tại, reference chính xác |
| **Controller reconcile / infrastructure** | Deployment tạo Pod, Job chạy migration, PVC provision/attach, LoadBalancer cấp địa chỉ | Chờ condition/phase của controller và Event phù hợp; tính đến các trường hợp chờ hợp lệ |
| **Runtime / nghiệp vụ** | API cần database nhận kết nối, TLS hợp lệ, broker/quorum khỏe, endpoint truy cập được | Probe, init check có timeout, readiness và smoke test end-to-end |

Một resource có thể thuộc nhiều nhóm. Ví dụ cài operator:

1. CRD cần được đăng ký.
2. ServiceAccount/RBAC và Deployment operator cần được tạo.
3. Operator phải chạy, cache sync và bắt đầu reconcile.
4. Nếu operator dùng admission/conversion webhook, Service, EndpointSlice và chứng chỉ webhook phải sẵn sàng.
5. CR mới chỉ thực sự được xử lý khi controller đọc và cập nhật status/children.
6. Child workload sau đó lại cần Node, CNI, CSI, image, Secret và dependency ứng dụng.

### 2.2. Lập đồ thị DAG thay vì viết “tệp A trước tệp B”

```mermaid
flowchart TD
    NS["Namespace demo"] --> CM["ConfigMap cấu hình"]
    NS --> SA["ServiceAccount + RBAC"]
    NS --> PVC["PVC dữ liệu"]
    SC["StorageClass / CSI sẵn sàng"] -.-> PVC
    PVC --> DB["Stateful database"]
    CM --> DB
    DB --> DBREADY["Database thật sự nhận kết nối"]
    NS --> JOB["Job schema migration"]
    DBREADY --> JOB
    JOB --> DONE["Job Complete / schema đã tương thích"]
    CM --> API["Deployment orders-api"]
    SA --> API
    DONE --> API
    API --> RDY["Pods Ready"]
    SVC["Service orders-api"] --> EPS["EndpointSlice có backend Ready"]
    RDY --> EPS
    EPS --> INGRESS["Ingress/Gateway route"]
    INGRESS --> TEST["Smoke test từ client được phép"]
```

Đây là **đồ thị ý niệm**, không phải dependency engine mặc định của Kubernetes. Một số resource như Service có thể tạo sớm và để controller cập nhật endpoints về sau; một số gate như “database kết nối được” không có object Kubernetes biểu diễn trực tiếp.

Để tránh phụ thuộc vòng tròn, hãy hỏi: ai tạo object nào, ai chờ điều kiện nào và **điều kiện đó có bao giờ đạt nếu thành phần đang chờ chưa chạy không?** Ví dụ một webhook chặn mọi thao tác tạo Pod trong khi chính Pod phục vụ webhook chưa được tạo là vòng phụ thuộc bootstrap cần thiết kế cẩn trọng.

### 2.3. Tách phụ thuộc “hard” và “soft”

- **Hard prerequisite:** nếu chưa có, bước sau không thể được chấp nhận hoặc sẽ sai nghiêm trọng, ví dụ CRD chưa có mà apply CR, migration bắt buộc trước khi app mới đọc schema.
- **Runtime dependency có thể chờ:** app chờ database khởi động; có thể xử lý bằng retry/backoff, readiness và startup probe thay vì orchestrator đứng chờ vô hạn.
- **Soft/optional dependency:** cache hoặc metrics phụ trợ không nhất thiết ngăn app nhận mọi traffic, tùy cam kết dịch vụ. Không đưa tất cả dependency vào liveness khiến cả cụm restart khi dịch vụ ngoài chậm.
- **External dependency:** cloud load balancer, domain DNS, storage backend và hệ thống cấp credential cần quy trình kiểm chứng riêng vì không có condition chuẩn từ Kubernetes.

Phụ thuộc cần được mô tả bằng **điều kiện thành công quan sát được**, không phải bằng “sleep 30 giây”.

## 3. Đọc status và conditions đúng cách

### 3.1. Công cụ đọc state cơ bản

```bash
kubectl config current-context
kubectl -n demo get deployment,replicaset,pods,services
kubectl -n demo get jobs,pvc
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
kubectl -n demo describe deployment orders-api
kubectl -n demo get deployment orders-api -o yaml
```

Không mặc định namespace/tài nguyên có sẵn; các lệnh là ví dụ. Khi ứng dụng có nhiều loại workload, quan sát theo **object UID**, owner reference và generation để tránh nhầm phiên bản đã bị thay thế.

### 3.2. Generation và observedGeneration

Nhiều controller công bố:

- `metadata.generation`: thế hệ mong muốn của object (thường thay khi `spec` thay đổi).
- `status.observedGeneration`: thế hệ mà controller nói đã quan sát.
- `status.conditions`: trạng thái tổng hợp kèm `type`, `status`, `reason`, `message`, `lastTransitionTime`; một số condition có trường `observedGeneration` riêng.

Ví dụ một Deployment vừa được sửa:

```yaml
metadata:
  generation: 7
status:
  observedGeneration: 6
  availableReplicas: 3
  conditions:
    - type: Available
      status: "True"
      reason: MinimumReplicasAvailable
```

Dù có `Available=True`, controller có thể **chưa quan sát generation 7**; trạng thái có thể phản ánh phiên bản cũ. Vì vậy một gate đáng tin nên yêu cầu controller đã quan sát desired generation **và** condition/số replica phù hợp. Lệnh `kubectl rollout status` thường thuận tiện cho Deployment, nhưng vẫn cần smoke test nghiệp vụ sau đó.

Không phải mọi API group/CRD đều có `status.observedGeneration`. Không viết script đọc field không tồn tại rồi mặc định giá trị rỗng là đã sẵn sàng.

### 3.3. `kubectl wait` và giới hạn của nó

`kubectl wait` có thể chờ resource **đã tồn tại** đạt một condition hoặc một giá trị JSONPath cụ thể. Cú pháp thường dùng:

```bash
# Đợi CRD được đăng ký:
kubectl wait --for=condition=Established \
  crd/widgets.example.io --timeout=90s

# Đợi một Pod có Ready=True:
kubectl -n demo wait --for=condition=Ready \
  pod -l app=orders-api --timeout=180s

# Đợi Job đã Complete:
kubectl -n demo wait --for=condition=Complete \
  job/schema-migrate --timeout=300s

# Ví dụ kiểm tra phase của PVC, nếu phù hợp với workload:
kubectl -n demo wait --for=jsonpath='{.status.phase}'=Bound \
  pvc/data-orders --timeout=180s
```

**Hai cảnh báo:**

1. `kubectl wait` không phải engine phụ thuộc tổng quát. Nó không tự tìm/create resource, không xác nhận app logic và không kiểm tra được tình trạng ngoài API nếu không có status biểu diễn.
2. Chờ PVC `Bound` không đúng cho mọi giai đoạn: `volumeBindingMode: WaitForFirstConsumer` có thể giữ PVC Pending **theo thiết kế** cho đến khi có Pod tiêu thụ và được scheduler xét topology. Gate “PVC Bound trước khi tạo consumer Pod” có thể gây deadlock.

Với label selector, tập Pod được chọn và trạng thái của Pod có thể thay đổi trong rollout. Cần hiểu resource đang được chờ, cách selector hoạt động trong phiên bản client và liệu Pod mới có tiếp tục được tạo hay không. Đối với Deployment, dùng `kubectl rollout status` hoặc kiểm tra Deployment conditions thường tốt hơn chờ một tập Pod tên thay đổi.

### 3.4. Chờ Deployment bằng công cụ đúng

```bash
kubectl -n demo rollout status deployment/orders-api --timeout=180s
kubectl -n demo get deployment orders-api -o wide
kubectl -n demo describe deployment orders-api
kubectl -n demo get pods -l app=orders-api -o wide
```

`kubectl rollout status` theo dõi tiến độ rollout của Deployment (và một số workload loại phù hợp khi chỉ định đúng resource). Nó không:

- Tạo Service hoặc kiểm tra Service endpoint tự động.
- Đảm bảo đường Ingress/TLS hoạt động.
- Chứng minh mọi request hay transaction nghiệp vụ đã thành công.
- Đảm bảo database schema, queue hoặc volume dữ liệu đúng.
- Bảo đảm một workload có nhiều consumer bên ngoài đã sẵn sàng.

Với StatefulSet, cần quan sát `readyReplicas`/`currentRevision`/`updateRevision`, partition/update strategy và trạng thái ứng dụng. Với DaemonSet, xem `desiredNumberScheduled`, `numberReady`/`updatedNumberScheduled` và node placement. Không dùng cùng một predicate “Deployment available” cho mọi kind.

## 4. Ví dụ: từ Namespace đến Service của một API

### 4.1. Một bộ manifest tối giản

Giả sử ứng dụng có sẵn image hợp lệ và HTTP server ở cổng 8080 cung cấp `/readyz` và `/livez`. Các manifest bên dưới được dùng để **giải thích loại dependency**, không thể chạy nguyên xi nếu chưa có image thật và namespace phù hợp.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config
  namespace: demo
data:
  LOG_LEVEL: info
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:1.2.3
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: orders-config
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: demo
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

### 4.2. Phân tích dependency thực sự

- **Namespace:** ConfigMap, Deployment, Service có namespace `demo`. Namespace phải tồn tại để tạo object namespace-scoped; namespace `Active` không chứng minh app Ready.
- **ConfigMap:** được tham chiếu bởi Deployment. Nếu ConfigMap thiếu, Deployment/ReplicaSet vẫn có thể được tạo nhưng Pod có thể không khởi động container (Event như `CreateContainerConfigError`). Không dựa vào một lần `apply` thành công cho toàn bộ.
- **Deployment:** API chấp nhận object trước, sau đó controller tạo ReplicaSet, scheduler và kubelet tạo Pod. Readiness probe mới thể hiện Pod đã đủ điều kiện nhận traffic theo hợp đồng app.
- **Service:** có thể được tạo trước hoặc sau Deployment; selector và `targetPort` phải đúng. Service không đợi Pod Ready mới tồn tại.
- **EndpointSlice:** Service controller quản lý các endpoint phù hợp. Nếu Pod chưa Ready, chưa có backend ready tương ứng; khi Pod thay, EndpointSlice được cập nhật bất đồng bộ.
- **Client:** gọi Service từ một Pod được phép hoặc Ingress/Gateway sau khi ready mới xác nhận request đi được tới ứng dụng.

Một quy trình có ý nghĩa:

```bash
# Chỉ áp dụng trong cluster/namespace thử nghiệm được phép.
kubectl apply -f namespace.yaml
kubectl apply -f configmap.yaml
kubectl apply -f deployment.yaml
kubectl apply -f service.yaml

# Bước quan sát, không giả định apply đã chờ Pod.
kubectl -n demo rollout status deployment/orders-api --timeout=180s
kubectl -n demo get pods -l app=orders-api -o wide
kubectl -n demo get service orders-api -o yaml
kubectl -n demo get endpointslices \
  -l kubernetes.io/service-name=orders-api -o yaml
```

Việc chia thành nhiều lệnh apply có thể đáp ứng **prerequisite về object**, nhưng vẫn chưa phải phương án tổng quát cho phụ thuộc database hay controller bên ngoài. Lệnh `rollout status` và kiểm tra endpoint là hai bước **khác nhau**.

### 4.3. Thêm smoke test thay vì chỉ chờ Ready

Nếu có sẵn Pod thử nghiệm `netcheck` trong namespace `demo` với công cụ HTTP, có thể kiểm tra:

```bash
kubectl -n demo exec netcheck -- \
  curl -fsS --max-time 5 \
  http://orders-api.demo.svc.cluster.local/readyz
```

Điều kiện: cluster domain thực sự là `cluster.local`, endpoint tồn tại, NetworkPolicy cho phép và Pod `netcheck` được chuẩn bị sẵn. Cluster có thể dùng domain khác hoặc TLS/auth, khi đó phép thử phải theo giao thức thật. Với production, không mở endpoint không bảo vệ chỉ để cho smoke test chạy.

**Probe Ready chỉ đại diện cho hợp đồng do ứng dụng định nghĩa.** Nếu `/readyz` luôn trả 200 dù DB chưa sẵn sàng, kubectl wait/rollout thành công cũng không chứng minh database hoạt động. Cần thiết kế readiness đúng và kiểm thử nghiệp vụ không phá dữ liệu.

## 5. CRD, custom resource và operator: phụ thuộc về API discovery

### 5.1. CRD chưa Established thì CR có thể bị từ chối

Ví dụ operator quản lý resource `Widget`:

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: widgets.example.io
spec:
  group: example.io
  scope: Namespaced
  names:
    plural: widgets
    singular: widget
    kind: Widget
  versions:
    - name: v1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              properties:
                size:
                  type: integer
---
apiVersion: example.io/v1
kind: Widget
metadata:
  name: sample
  namespace: demo
spec:
  size: 2
```

Đây là **mẫu schema đơn giản cho bài học**; một CRD production cần validation, version lifecycle, status subresource và các đặc tính tương thích khác. Không apply nếu trong cluster chưa có cơ chế controller xử lý Widget và chưa có phép duyệt thay đổi CRD cluster-scoped.

Ngay sau khi API chấp nhận CRD, bộ phận discovery và registration có thể chưa sẵn sàng. Lệnh apply CR ngay có thể báo `no matches for kind "Widget" in version "example.io/v1"`. Quy trình an toàn:

```bash
# Thao tác tạo trong lab được phép:
kubectl apply -f widget-crd.yaml

# Chờ CRD established:
kubectl wait --for=condition=Established \
  crd/widgets.example.io --timeout=90s

# Kiểm tra API đã được nhận diện:
kubectl api-resources --api-group=example.io

# Chỉ sau đó gửi một CR hợp lệ:
kubectl -n demo apply -f widget-sample.yaml
```

Tên file là minh họa; CRD và CR được tách ra để thể hiện gate. Chờ `Established` giúp xử lý schema discovery, nhưng **không đảm bảo operator đã Ready hoặc đã xử lý Widget**.

### 5.2. Operator Ready cần nhiều hơn Deployment Ready

Giả sử bạn cài operator kèm CRD, ServiceAccount, RBAC và Deployment. Các gate có thể gồm:

1. CRD có `Established=True`.
2. ServiceAccount/Role/RoleBinding đã tồn tại, controller có quyền `list/watch` CR và cập nhật `status` nếu cần.
3. Deployment operator đã available; log không báo thiếu RBAC/cache sync.
4. Nếu có **admission hoặc conversion webhook**, endpoint, TLS/certificate và CA bundle của webhook đã phù hợp.
5. Custom resource được API chấp nhận, controller cập nhật `status.observedGeneration`/conditions nếu triển khai cung cấp.
6. Các Deployment/Service/PVC do operator tạo thực sự Ready/Bound hoặc đạt điều kiện đặc thù.
7. Hành vi nghiệp vụ (ví dụ dữ liệu, kết nối, trạng thái cluster con) đạt yêu cầu.

**Đừng dùng** `kubectl wait --for=condition=Ready widget/sample` **nếu CRD/controller không định nghĩa condition Ready**. Khi thiếu condition, xác minh tài nguyên phụ có thể là tiêu chí đáng tin hơn, hoặc phải bổ sung chuẩn status cho controller.

### 5.3. Webhook: trường hợp thứ tự apply có thể gây kẹt cluster

Một admission webhook có `failurePolicy: Fail` và rule rộng có thể chặn thao tác create/update nếu Service webhook chưa có endpoint, certificate/CA bundle sai, hoặc NetworkPolicy chặn kết nối API server→webhook. Thứ tự manifest “webhook trước Deployment webhook” có thể làm chính Deployment của webhook không được tạo.

Cần thiết kế bootstrap do **owner operator/webhook** hỗ trợ, chẳng hạn cài webhook server và chứng chỉ đúng trước khi bật cấu hình admission rộng, giới hạn selector/phạm vi có chủ đích, và kiểm chứng traffic trước. Không vô hiệu hóa policy hoặc chuyển sang `failurePolicy: Ignore` trên production khi chưa đánh giá rủi ro bảo mật và được phê duyệt.

CRD conversion webhook cũng liên quan **đọc/ghi CR hiện hữu**, không chỉ tạo CR mới. Thay version/schema không có kế hoạch migration có thể khiến restore hoặc rollback không đọc được dữ liệu cũ.

## 6. Job migration: điều kiện hoàn thành, không phải chỉ có object Job

### 6.1. Ví dụ dependency schema

Một ứng dụng mới có thể cần schema database phiên bản 12. Ta muốn:

1. Database thực sự chấp nhận kết nối với credentials/mạng đúng.
2. Job migration chạy, ghi thay đổi schema và báo thành công.
3. API triển khai bản mới, đọc schema đã tương thích.
4. Smoke test kiểm tra một truy vấn/transaction đúng.

```mermaid
sequenceDiagram
    participant CD as CD Pipeline
    participant K as Kubernetes API
    participant J as Migration Job
    participant DB as Database
    participant A as Orders API
    CD->>K: Apply Job schema-migrate
    K-->>CD: Object accepted
    K-->>J: Scheduler + kubelet chạy Job Pod
    J->>DB: Thực hiện migration, ghi checkpoint
    DB-->>J: Commit thành công
    J-->>K: Job Complete
    CD->>K: Chờ condition Complete
    CD->>K: Apply/update Deployment API
    K-->>A: Pod mới khởi động, readiness
    CD->>A: Smoke test nghiệp vụ
```

Nếu CD chỉ thấy Job object tồn tại, rồi triển khai ngay API, hai phiên bản code/schema có thể không tương thích. Với deployment rolling, còn cần kiểm tra **schema migration có backward-compatible với cả app cũ và mới** hay không; nhiều hệ thống dùng mô hình *expand → migrate → contract* thay vì migration phá vỡ tương thích trước rollout.

### 6.2. `kubectl wait` cho Job và đường thất bại

```bash
# Lệnh thay đổi: chạy trong lab hoặc theo change được phép.
kubectl -n demo apply -f schema-migrate-job.yaml

# Quan sát tiến độ:
kubectl -n demo get job schema-migrate -o wide
kubectl -n demo describe job schema-migrate
kubectl -n demo get pods -l job-name=schema-migrate -o wide

# Chờ condition Complete; timeout không có nghĩa tự retry Job.
kubectl -n demo wait --for=condition=Complete \
  job/schema-migrate --timeout=300s
```

Job có thể thất bại vĩnh viễn (`Failed`), vượt `backoffLimit`, không scheduling, thiếu Secret hoặc gặp policy. Một lệnh wait Complete có thể timeout trong khi Job đã Failed; sau timeout phải đọc `status.conditions`, Job Pods, logs và Event để biết lý do. Đừng tăng `--timeout` vô hạn hoặc xóa Job trong production rồi chạy lại migration không idempotent.

Một Job hoàn thành cũng chưa nhất thiết chứng minh migration **đúng toàn bộ** nếu script trả exit 0 sai hoặc transaction ngoài chưa commit. Cần marker/checksum/version từ database và công cụ migration phù hợp.

### 6.3. Không gắn Job vào mọi lần reconcile không kiểm soát

Nếu Helm hook hoặc GitOps hook tạo migration Job ở mỗi sync, cần quản lý:

- **Idempotency:** chạy lại không tạo duplicate DDL/data corruption.
- **Concurrency:** hai release/pipeline không chạy migration đồng thời khi không được phép.
- **Tên và retention:** Job completed được giữ/xóa theo chính sách; TTL controller có thể xóa Job sau khi kết thúc.
- **Tương thích hai chiều:** app version cũ còn phục vụ trong rolling update có đọc được schema mới không?
- **Rollback:** hạ image không mặc nhiên rollback schema/data.
- **Ownership:** controller nào sẽ tạo/dọn Job; không trộn cleanup hook với durable evidence nếu cần kiểm toán.

## 7. Storage và scheduling: đừng tạo gate gây deadlock

### 7.1. PVC Pending không luôn là lỗi

Ví dụ StorageClass có:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: zonal-block
provisioner: csi.example.com
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Delete
```

`csi.example.com` chỉ là **placeholder**; driver này không thể hoạt động nếu không có CSI provider tương ứng. `WaitForFirstConsumer` trì hoãn binding/provisioning đến khi scheduler có thông tin về Pod tiêu thụ để quyết định topology (zone/Node).

Nếu pipeline làm:

```bash
kubectl -n demo apply -f data-pvc.yaml
kubectl -n demo wait --for=jsonpath='{.status.phase}'=Bound \
  pvc/data-orders --timeout=180s
kubectl -n demo apply -f database-statefulset.yaml
```

thì có nguy cơ **kẹt do tự tạo vòng phụ thuộc**: PVC chưa Bound vì chưa có Pod; Pod chưa được tạo vì pipeline đợi PVC Bound. Giải pháp là apply PVC và workload tiêu thụ đúng quy trình, quan sát scheduler/CSI, sau đó kiểm tra Pod/PVC và dữ liệu. Với StorageClass `Immediate` hoặc PV tĩnh, gate có thể khác; cần đọc `StorageClass` và Event.

### 7.2. Ba giai đoạn cần kiểm chứng

| Giai đoạn | Dấu hiệu | Hướng kiểm tra |
| --- | --- | --- |
| **Provisioning/binding** | PVC `Pending`, `ProvisioningFailed`, `WaitForFirstConsumer` | StorageClass, PV matching, quota, driver, scheduler, topology |
| **Attach** | PVC `Bound` nhưng Pod `FailedAttachVolume`, `Multi-Attach` | Node cũ/mới, CSI controller, backend, VolumeAttachment nếu driver dùng |
| **Mount / I/O** | Pod `FailedMount` hoặc chạy rồi `Permission denied` | CSI node plugin, kubelet, filesystem/mount options, ACL/`fsGroup`, app I/O |

```bash
kubectl -n demo describe pvc data-orders
kubectl -n demo get pvc data-orders -o yaml
kubectl -n demo describe pod <database-pod>
kubectl get storageclasses
kubectl get csidrivers
kubectl get volumeattachments.storage.k8s.io
```

Không phải CSI driver nào cũng có VolumeAttachment; không vì thiếu object đó mà kết luận lỗi. Với StatefulSet/volume RWO trên Node `Unknown`, force delete Pod hay force detach có thể tạo hai writer; đó không phải cách “mở khóa dependency”. Cần bảo vệ dữ liệu và fencing theo runbook.

### 7.3. Node và network cũng có thể là điều kiện tiền đề thực tế

Pod chỉ chạy sau khi scheduler chọn Node phù hợp, kubelet/runtime/CNI/CSI hoàn tất. Một lệnh chờ API không sửa được:

- Node thiếu CPU/memory hoặc vượt giới hạn Pod/IP.
- Taint/toleration, nodeSelector, affinity, topology spread không tương thích.
- PV node affinity bị xung đột với Pod placement.
- CNI không tạo được Pod sandbox.
- Image pull thất bại, Secret thiếu hoặc registry từ chối.
- CSI node plugin không được schedule trên Node mới.

Dùng Event và `kubectl describe pod` để chỉ ra **điều kiện cụ thể chưa đạt**, thay vì tăng timeout của pipeline liên tục.

## 8. Readiness, startup và kết nối tới dependency ở tầng ứng dụng

### 8.1. Kubernetes không hiểu “database đã sẵn sàng cho nghiệp vụ” nếu app không nói

Ngay cả khi tất cả manifest được tạo thành công, application có thể cần thời gian mở connection pool, tải dữ liệu, warm cache hoặc đồng bộ consumer offset. **Readiness probe** cho biết container có thể nhận traffic mới theo định nghĩa của ứng dụng; **startup probe** bảo vệ quá trình khởi động dài; **liveness probe** xác định container cần restart.

| Probe | Khi fail | Sai lầm dễ gặp |
| --- | --- | --- |
| `startupProbe` | Nếu vượt ngưỡng, kubelet restart container; trong khi chưa thành công, liveness/readiness bị hoãn | Đặt ngưỡng quá nhỏ khi app bootstrap lâu |
| `readinessProbe` | Pod không được dùng như backend Ready thông thường cho Service | Đánh đồng Ready với mọi chức năng nghiệp vụ đã kiểm chứng |
| `livenessProbe` | Kubelet restart container khi vượt ngưỡng | Phụ thuộc cứng DB/đường mạng ngoài khiến nhiều Pod restart đồng loạt |

Không cho rằng “phải chờ database bằng một script trước khi tạo Deployment” trong mọi trường hợp. Nếu app có retry/backoff tốt và readiness đúng, controller có thể tạo Deployment sớm; Pod sẽ tự Ready khi dependency ổn định. Nhưng với **migration phá vỡ tương thích**, phải có gate triển khai cụ thể và kế hoạch dữ liệu.

### 8.2. Init container cho phụ thuộc trước khi start ứng dụng

Init container chạy **trước app containers trong cùng Pod**, thường hữu ích cho bootstrap filesystem hoặc kiểm tra service trước khi vào process chính.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: example-with-init
  namespace: demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: example-with-init
  template:
    metadata:
      labels:
        app: example-with-init
    spec:
      initContainers:
        - name: wait-for-schema
          image: registry.example.com/db-checker:1.0
          args: ["--database=orders", "--timeout=90s"]
      containers:
        - name: api
          image: registry.example.com/orders-api:1.2.3
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
```

Image `db-checker` và flags là placeholder, không phải công cụ chuẩn. Init container phải **timeout/retry có giới hạn** và kiểm tra đúng điều kiện; nếu chờ vô hạn, Pod sẽ mắc ở `Init:...`. Không nhét migration schema độc quyền chạy từ **mỗi replica** vào init container khi có thể tạo race; nên dùng Job hoặc một cơ chế migration có khóa và ownership rõ ràng.

### 8.3. Tránh chờ theo thời gian cố định

Các đoạn:

```bash
kubectl apply -f database.yaml
sleep 60
kubectl apply -f api.yaml
```

thất bại vì:

- Database có thể sẵn sàng sau 5 giây hoặc 5 phút.
- Một startup bị lỗi vĩnh viễn vẫn “được cho qua” sau 60 giây.
- Sleep không thu thập Event/condition nên khó chẩn đoán.
- Một thao tác cải thiện runtime có thể tạo thêm thời gian chờ không cần thiết.
- Hệ thống có Node hoặc load khác nhau khiến con số không ổn định.

Dùng deadline rõ, điều kiện kiểm chứng cụ thể và fail với bằng chứng. Một độ trễ nhỏ phục vụ lan truyền endpoint có thể bổ trợ trong một số runbook, nhưng **không được thay thế health signal**.

## 9. Service, EndpointSlice, Ingress và HPA: điều kiện “Ready” có nhiều tầng

### 9.1. Service object tồn tại không có nghĩa có backend

```bash
kubectl -n demo get service orders-api -o yaml
kubectl -n demo get pods -l app=orders-api -o wide
kubectl -n demo get endpointslices \
  -l kubernetes.io/service-name=orders-api -o yaml
```

Service selector phải khớp labels của Pod; `port`/`targetPort` phải đúng. EndpointSlice phản ánh endpoints và conditions như `ready`, `serving`, `terminating` khi áp dụng. Trong rolling update, endpoint terminating có thể vẫn đang phục vụ request cũ (theo dataplane/hành vi triển khai), nên một script chỉ đếm tổng số địa chỉ trong EndpointSlice chưa đủ xác nhận backend sẵn sàng cho request mới.

Một gate đáng tin nên kiểm tra:

- Số Pod **Ready** tối thiểu theo SLO.
- EndpointSlice có các endpoint phù hợp và tình trạng Ready/serving.
- Service routing thực sự đưa request tới app từ client đại diện.
- NetworkPolicy, mesh sidecar và DNS không chặn đường đi.
- Ingress/Gateway/LB nếu có tiếp tục route sau khi endpoint thay đổi.

### 9.2. Ingress/Gateway có thể cần thời gian reconcile ngoài cluster

Ingress object có thể được nhận bởi Kubernetes API trước khi Ingress controller tạo hoặc cập nhật cloud load balancer. Sau đó còn phụ thuộc DNS, TLS cert, ingress annotations/rules, external health check và backend Service.

```bash
kubectl -n demo get ingress
kubectl -n demo describe ingress <ingress-name>
kubectl -n demo get service orders-api
kubectl -n demo get endpointslices \
  -l kubernetes.io/service-name=orders-api
```

Nếu sử dụng Gateway API, cần có CRD và Gateway controller tương ứng; `HTTPRoute.status.parents[].conditions` hoặc Gateway conditions có thể cung cấp tín hiệu **Accepted/Programmed/ResolvedRefs** khi controller hỗ trợ. Nhưng `Programmed=True` cũng không tự chứng minh TLS/Internet/DNS ngoài đạt; cần phép thử từ client thực sự được phép.

### 9.3. HPA phụ thuộc metric và scale target nhưng không cần chờ app “đã đầy tải”

Một HorizontalPodAutoscaler có thể được tạo cùng Deployment; việc API chấp nhận HPA không nói rằng:

- `scaleTargetRef` trỏ đến workload tồn tại và có scale subresource hợp lệ.
- Resource metrics/custom metrics/external metrics đã sẵn sàng.
- CPU requests đã được khai báo phù hợp cho HPA theo utilization.
- Node đủ capacity để chạy Pod HPA tạo thêm.

```bash
kubectl -n demo get hpa
kubectl -n demo describe hpa orders-api
kubectl top pods -n demo
kubectl get apiservice v1beta1.metrics.k8s.io -o yaml
```

Các lệnh có thể thất bại nếu HPA, Metrics Server hay APIService không tồn tại trong cluster. Không ép HPA `ScalingActive=True` ngay sau create khi chưa có metric cần thiết; cần theo dõi conditions và các chu kỳ tính toán. Tạo HPA đúng thứ tự tên tệp không thay cho kiểm tra metric pipeline và scheduling thực tế.

## 10. Kustomize, Helm và GitOps có thể giải quyết phần nào?

### 10.1. Kustomize: dựng manifest nhất quán, không phải workflow engine

Kustomize giúp tổ chức base/overlay, common labels, namespace, patches và transformations:

```yaml
# kustomization.yaml minh họa
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - namespace.yaml
  - configmap.yaml
  - deployment.yaml
  - service.yaml
patches:
  - path: deployment-prod-patch.yaml
```

`kubectl apply -k ./overlays/prod` render và apply manifest. Thứ tự liệt kê `resources` không nên bị dùng làm tín hiệu rằng một resource đã **sẵn sàng** trước resource tiếp theo. Kustomize hỗ trợ cấu trúc và biến đổi manifest, không thay thế Job migration, readiness probe, CRD readiness hay runtime smoke test.

```bash
# Xem output trước khi apply, không thay đổi cluster:
kubectl kustomize ./overlays/prod

# Chỉ dùng sau khi review và có quyền:
kubectl apply -k ./overlays/prod
```

### 10.2. Helm: wait hữu ích nhưng không đồng nghĩa “mọi thứ thật sự hoạt động”

Helm chart nhóm các resource thành release và có cơ chế readiness/wait tùy phiên bản. Ví dụ Helm 3 thường dùng:

```bash
# Lệnh thay đổi: chỉ trên release/namespace được phê duyệt.
helm upgrade --install orders ./chart \
  -n demo \
  --wait \
  --wait-for-jobs \
  --timeout 10m
```

`--wait` chờ một số điều kiện readiness của Kubernetes objects theo định nghĩa của Helm; `--wait-for-jobs` liên quan việc chờ Job hoàn thành khi dùng wait trong những phiên bản Helm hỗ trợ. **Không suy ra tất cả CRD, custom resource, external LB, webhook, DB schema hoặc logic nghiệp vụ đã Ready** chỉ vì Helm báo successful. Cần kiểm tra chính xác semantics của phiên bản Helm dùng, đặc biệt nếu thay đổi major version.

Helm hooks như `pre-install`, `pre-upgrade` có thể chạy Job migration hay bootstrap, và annotations weight định thứ tự hooks. Nhưng:

- Hook resource có lifecycle riêng, không giống resource bình thường trong release.
- Hook thành công không tự bảo đảm migrate đúng hoặc tương thích ứng dụng cũ.
- Hook delete policy và tên Job có thể gây lỗi khi rerun.
- Helm rollback không đảo ngược CRD migration, database change hay external side effect.
- Chờ tất cả Job trong một chart có thể tạo nghẽn nếu Job lại đợi app mới mà app bị giữ cho tới khi Job xong.

Không coi hook weight là cách duy nhất để diễn tả mọi phụ thuộc runtime.

### 10.3. Argo CD: sync waves, hooks và health

Argo CD có thể sắp xếp việc đồng bộ dựa trên **sync phases, sync waves, kind và name**, và có cơ chế đánh giá health theo resource. Ví dụ annotation minh họa:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-wave: "-1"
```

Một mô hình có thể dành wave âm cho CRD/namespace, wave tiếp theo cho operator, rồi CR/dependent workload. Nhưng:

- **Sync order khác readiness.** Một wave chỉ thành gate hữu ích nếu Argo CD có health assessment có ý nghĩa cho resource trong wave, và thao tác không kẹt bởi resource không có health signal.
- CRD, CR và custom controller có thể cần **custom health check** hoặc resource-specific logic; không tự mặc định mọi custom resource đều có tình trạng Healthy đáng tin.
- Nếu webhook hoặc CRD discovery chưa Ready, sync có thể lỗi dù tên/wave đúng; cần xử lý bootstrap và API readiness.
- Argo CD có tùy chọn sync và hooks cụ thể, nhưng không thay thế kiểm thử nghiệp vụ hoặc migration strategy.

Cần đọc trạng thái Application sync **và** health, resource tree, events và log controller khi troubleshoot. `Synced` thường nói manifest desired state đã được áp dụng/khớp, không có nghĩa mỗi workload đạt SLO.

### 10.4. Flux: khai báo phụ thuộc Kustomization/HelmRelease

Flux có khả năng khai báo dependency giữa các đối tượng reconciliation như **Kustomization** qua `spec.dependsOn`, và kiểm tra readiness qua `healthChecks`, `wait` hoặc cơ chế tương ứng theo phiên bản. Ví dụ:

```yaml
# Minh họa cấu trúc Flux Kustomization; sourceRef/path phải tồn tại thật.
apiVersion: kustomize.toolkit.fluxcd.io/v1
kind: Kustomization
metadata:
  name: app-stack
  namespace: flux-system
spec:
  interval: 5m
  path: ./clusters/demo/app
  prune: true
  sourceRef:
    kind: GitRepository
    name: platform-config
  dependsOn:
    - name: platform-addons
  healthChecks:
    - apiVersion: apps/v1
      kind: Deployment
      name: orders-api
      namespace: demo
```

`dependsOn` chỉ tham chiếu **Flux Kustomization khác**, không phải tệp YAML bất kỳ và không tự suy ra toàn bộ các CR/Pod phụ thuộc nhau. Tùy phiên bản Flux và cách quản lý HelmRelease, phải hiểu sự khác nhau giữa Kustomization Ready, HelmRelease Ready và trạng thái ứng dụng thật. Nếu dependency tạo vòng hoặc bị unhealthy, downstream reconciliation sẽ không tiến triển; cần ghi rõ ownership và điều kiện phục hồi.

### 10.5. So sánh cách dùng

| Công cụ / cơ chế | Giỏi ở việc gì? | Không tự bảo đảm |
| --- | --- | --- |
| `kubectl apply` | Gửi desired state vào API | Controller hoàn tất và ứng dụng phục vụ |
| `kubectl wait` | Chờ condition/field của object cụ thể | Health của toàn hệ thống hoặc dependency bên ngoài |
| `kubectl rollout status` | Theo dõi rollout workload tương ứng | End-to-end traffic, database/queue correctness |
| Kustomize | Render/overlay manifest có cấu trúc | Phụ thuộc runtime, health gates |
| Helm wait/hooks | Chờ một số object và tổ chức hook lifecycle | Mọi custom resource/external dependency; rollback dữ liệu |
| Argo CD sync waves/health | Tổ chức waves và quan sát sync/health theo tài nguyên | Health nếu custom signal không được định nghĩa; SLO nghiệp vụ |
| Flux `dependsOn`/`healthChecks` | Điều phối reconciliation/ready giữa các tập tài nguyên | Phụ thuộc tự suy ra theo file; dữ liệu ngoài cluster |
| Init container + probes | Chờ bước startup bên trong Pod và điều khiển traffic readiness | Migration độc quyền toàn hệ thống; giao dịch phân tán |
| Job + condition Complete | Công việc một lần có trạng thái hoàn tất | Tính idempotent hoặc đúng dữ liệu nếu script không kiểm chứng |

**Chọn công cụ theo lớp dependency**, tránh dùng một cơ chế duy nhất để giải quyết mọi loại điều kiện.

## 11. Chiến lược triển khai dựa trên điều kiện thực tế

### 11.1. Mẫu runbook nhiều gate

Thứ tự được minh họa cho một hệ thống có CRD/operator, database, migration, API và Ingress. Không bắt mọi dịch vụ phải dùng đủ các bước này:

```mermaid
flowchart TD
    A["Review manifest, secret references, quyền và dependency DAG"] --> B["Tạo API prerequisite: Namespace, CRD, RBAC"]
    B --> C{"CRD Established / API discovery / quyền hợp lệ?"}
    C -->|Không| X["Dừng, đọc API/webhook/RBAC errors"]
    C -->|Có| D["Cài controller/operator và resource cần thiết"]
    D --> E{"Controller Ready và reconcile được?"}
    E -->|Không| X
    E -->|Có| F["Apply database/PVC/consumer workload"]
    F --> G{"Database sẵn sàng ở tầng I/O và connection?"}
    G -->|Không| Y["Điều tra scheduling/CSI/network/DB"]
    G -->|Có| H["Chạy Job migration được phê duyệt"]
    H --> I{"Job Complete và schema hợp lệ?"}
    I -->|Không| Z["Dừng API rollout; đánh giá dữ liệu"]
    I -->|Có| J["Apply/rollout API + Service + routing"]
    J --> K{"Ready replicas, endpoints, ingress và smoke test đạt?"}
    K -->|Không| W["Chẩn đoán rollout/traffic; rollback/roll-forward"]
    K -->|Có| L["Đo SLO, ghi bằng chứng và chốt"]
```

Một pipeline thực tế có thể áp manifest **song song** ở các nhánh độc lập. Không cần chờ ConfigMap được “Healthy” (vì thường không có health condition) trước khi tạo Service. Nhưng phải có gate rõ cho những dependency gây sai dữ liệu hoặc khiến API không thể tiến hành.

### 11.2. Quy tắc deadline và báo lỗi

Với mỗi gate, xác định:

1. **Tài nguyên cụ thể:** namespace/name, UID/generation hoặc selector có thể tin cậy.
2. **Điều kiện:** condition type/status, Job Complete, available replicas, API error, EndpointSlice Ready, smoke test.
3. **Deadline:** giá trị theo SLO và startup thực tế; không chờ vô hạn.
4. **Nguyên nhân lỗi:** khi timeout, thu thập status, Event, Pod logs, controller logs theo quyền.
5. **Phản ứng:** retry có backoff nếu lỗi tạm thời, dừng triển khai nếu thất bại cấu hình/data, gọi đúng owner.
6. **Idempotency:** chạy lại bước apply/sync không tạo side effect trùng.
7. **Rollback:** có đường quay về không, schema/storage/CRD có thể downgrade không.

Một gate đạt ở thời điểm t không bảo đảm sẽ luôn đạt; controller, Node hay dependency có thể lỗi ngay sau đó. Vì vậy ứng dụng vẫn cần **readiness, retry/backoff, graceful shutdown và observability**, kể cả khi CI/CD đã có wait condition.

### 11.3. Script minh họa và lưu ý an toàn

Một shell script đơn giản có thể tạo các checkpoint. Đây là **mẫu vận hành**, không phải script tự chạy cho môi trường production: cần thay đường dẫn, timeout, policy dữ liệu và quyền.

```bash
#!/usr/bin/env bash
set -euo pipefail

# Thao tác thay đổi, chỉ chạy trong namespace lab/được cấp phép.
kubectl apply -f namespace.yaml
kubectl apply -f widget-crd.yaml

# Chờ API resource đã đăng ký, nếu workload cần CRD đó.
kubectl wait --for=condition=Established \
  crd/widgets.example.io --timeout=90s

kubectl apply -f operator.yaml
kubectl -n demo rollout status deployment/widget-operator --timeout=180s

kubectl apply -f database.yaml

# Không chờ PVC Bound trước khi tạo Pod nếu StorageClass có WaitForFirstConsumer.
kubectl -n demo rollout status statefulset/orders-db --timeout=300s

kubectl apply -f migration-job.yaml
kubectl -n demo wait --for=condition=Complete \
  job/schema-migrate --timeout=300s

kubectl apply -f app.yaml
kubectl -n demo rollout status deployment/orders-api --timeout=180s

# Smoke test Service và Ingress chạy từ client được phê duyệt;
# chỉ sau các gate trên mới xác nhận change hoàn tất.
```

**Giới hạn của script:** không kiểm tra database connection/schema thật; rollout status StatefulSet không thay thế I/O, không bắt riêng Job Failed và không có cleanup khi một bước lỗi. Script cũng giả định operator/CRD là thành phần liên quan và các manifest không tự tạo vòng phụ thuộc. Trong production, thêm error trap thu thập bằng chứng, idempotency, dry-run/diff, phê duyệt và rollback policy.

## 12. Chẩn đoán những trường hợp “apply OK nhưng hệ thống chưa dùng được”

### 12.1. CR báo `no matches for kind`

**Dấu hiệu:** CRD manifest đã apply, nhưng client/apply custom resource thất bại vì chưa nhận diện kind/version.

**Khoanh vùng:** `kubectl get crd`, `describe crd`, `kubectl api-resources --api-group=...`, `Established`, API discovery cache và served version. Không thay đổi tên file để hy vọng giải quyết API discovery chưa sẵn sàng.

**Hướng xử lý:** tách CRD và CR qua gate `Established`, retry có giới hạn sau khi discovery cập nhật; đối chiếu đúng `apiVersion` và CRD schema.

### 12.2. Deployment Available nhưng app không gọi được database

**Dấu hiệu:** `rollout status` thành công, nhưng request nghiệp vụ trả 500/timeout hoặc log báo kết nối database thất bại.

**Khoanh vùng:** readiness có phản ánh DB không, network/DNS/Secret/IAM, database quorum/schema, connection pool; so sánh request qua Service và direct Pod endpoint khi được phép.

**Hướng xử lý:** sửa hợp đồng readiness và retry, thêm migration gate nếu cần, kiểm tra end-to-end. Không chỉ tăng sleep hoặc số replica.

### 12.3. Job migration chưa hoàn tất nhưng API đã nhận traffic

**Dấu hiệu:** Job Pod đang chạy hoặc Failed, app image mới đã Ready và tạo lỗi truy vấn schema.

**Khoanh vùng:** thời điểm apply Job/API, `Job.status.conditions`, migration log, DB version, trình tự rolling update.

**Hướng xử lý:** dừng rollout phiên bản không tương thích, bảo vệ dữ liệu, sửa gate Job Complete và kiểm tra schema thật; tránh tự động xóa Job rồi chạy lại migration không idempotent.

### 12.4. PVC Pending và pipeline đợi Bound mãi

**Dấu hiệu:** StorageClass `WaitForFirstConsumer`, PVC Pending, workflow chưa tạo StatefulSet vì đang `kubectl wait` PVC.

**Khoanh vùng:** `volumeBindingMode`, Event PVC, có consumer Pod chưa, scheduler/Node/PV topology.

**Hướng xử lý:** tạo Pod tiêu thụ trước theo thiết kế, rồi kiểm chứng scheduling và provisioning; đừng sửa StorageClass hoặc ép tạo PV chỉ để làm gate xanh.

### 12.5. Service tồn tại nhưng endpoint rỗng

**Dấu hiệu:** `kubectl get svc` bình thường nhưng request tới ClusterIP timeout hoặc 503 từ proxy.

**Khoanh vùng:** Service selector, Pod labels/Ready, `targetPort`, EndpointSlice, topology, NetworkPolicy, CNI và route.

**Hướng xử lý:** chờ/vận hành Pod Ready, sửa selector/port đúng, kiểm tra Service từ client đại diện; không dùng “Service Created” làm gate traffic.

### 12.6. GitOps báo Synced nhưng app chưa hoạt động

**Dấu hiệu:** Argo CD Application `Synced` hoặc Flux Kustomization đã apply manifest nhưng Pod chưa Ready, CR chưa reconcile hay external LB chưa cấp.

**Khoanh vùng:** health assessment và readiness logic, sync waves/dependency, custom CR condition, operator logs, Node/CSI/Ingress.

**Hướng xử lý:** bổ sung health/dependency phù hợp với công cụ, smoke test nghiệp vụ và rollout gates. Không cố áp nhiều lần liên tục mà không hiểu trạng thái chưa đạt.

### 12.7. Webhook bootstrap gây fail-closed

**Dấu hiệu:** apply Pod/Deployment/CR thất bại `failed calling webhook`, `no endpoints available` hoặc x509; Deployment webhook chưa sẵn sàng.

**Khoanh vùng:** Service/EndpointSlice, TLS CA bundle, selectors, `failurePolicy`, Namespace labels, RBAC, CNI/policy và thứ tự kích hoạt admission.

**Hướng xử lý:** theo bootstrap runbook do chủ add-on quản lý, bảo đảm webhook server/cert hoạt động trước khi enforce chính sách rộng; không tự ý vô hiệu hóa admission bảo mật.

### 12.8. HPA object tồn tại nhưng không tăng replica

**Dấu hiệu:** HPA đã apply, nhưng `ScalingActive=False`, metric unavailable hoặc replica vẫn Pending.

**Khoanh vùng:** Metrics Server/APIService, CPU requests, custom metric adapter, scale target, min/max, stabilization, Pod scheduling và node autoscaler.

**Hướng xử lý:** xác nhận pipeline metrics và capacity, không gộp lỗi HPA với lỗi tạo Deployment/Service chỉ vì manifest nằm cạnh nhau.

## 13. Thực hành có kiểm soát: xây quy trình từ apply đến smoke test

### 13.1. Chuẩn bị lab

Dùng namespace riêng, một ứng dụng test có health endpoint và một ConfigMap. Nếu muốn học CRD hoặc PVC, chỉ dùng cluster có quyền tạo CRD/storage sandbox và backup thích hợp. Không thực hành xóa PVC/CRD trên cluster có workload thật.

Mục tiêu:

- Dựng tài nguyên bằng manifest có version control.
- Quan sát lệnh apply trả thành công **trước** khi Pod Ready.
- Chờ đúng controller condition thay vì sleep cố định.
- Phát hiện trường hợp Service chưa có endpoint.
- Tạo một lỗi có thể hoàn nguyên trong lab (ví dụ sai `targetPort`) và đo khả năng chẩn đoán.
- Xác nhận smoke test thành công sau sửa lỗi.

### 13.2. Ghi baseline

```bash
kubectl config current-context
kubectl get namespaces
kubectl -n demo get all
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
```

`kubectl get all` không thực sự lấy **tất cả resource types** (ví dụ ConfigMap, Secret, PVC, CRD/CR không nhất thiết nằm trong tập); cần truy vấn những kind liên quan riêng.

### 13.3. Apply và quan sát thay đổi

Sau khi review các manifest ở mục 4 và thay image thực trong lab:

```bash
# Thay đổi cluster, chỉ trong lab được phép:
kubectl apply -f namespace.yaml
kubectl apply -f configmap.yaml
kubectl apply -f deployment.yaml
kubectl apply -f service.yaml

# Đọc trạng thái:
kubectl -n demo get deployment,replicaset,pods,service -o wide
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
kubectl -n demo rollout status deployment/orders-api --timeout=180s
kubectl -n demo get endpointslices \
  -l kubernetes.io/service-name=orders-api -o yaml
```

Quan sát các mốc: Deployment được API lưu, ReplicaSet/Pod xuất hiện, Pod Scheduling/Pulling/Started, Ready thay đổi, EndpointSlice có backend. Cùng một lần apply có thể trả ra sớm hơn tất cả bước đó.

### 13.4. Làm lỗi nhỏ để học cách chọn gate

Trong lab, cố ý khai báo Service `targetPort` khác container port (hoặc selector sai), sau đó:

- `kubectl apply` vẫn có thể thành công vì các field hợp lệ về schema.
- Deployment vẫn có thể Ready nếu readiness probe nội bộ của Pod đúng.
- EndpointSlice có thể có địa chỉ Ready nhưng proxy gửi tới sai port, hoặc trống nếu selector sai.
- Smoke test qua Service sẽ thất bại.

Sửa manifest ở nguồn cấu hình, áp lại và lặp phép thử. Bài học là **deployment condition và traffic functional test bổ sung nhau**, không có condition nào tự hiểu mọi dependency.

### 13.5. Báo cáo kết quả thử nghiệm

| Gate | Bằng chứng cần ghi | Kết quả |
| --- | --- | --- |
| API accepted | Output apply, object được lưu | Pass / Fail |
| Controller observed | Generation/observedGeneration nếu có | Pass / Fail / Không áp dụng |
| Deployment ready | Rollout status, ready/available replicas | Pass / Fail |
| Service routing | Selector, EndpointSlice, port đúng | Pass / Fail |
| End-to-end request | HTTP/gRPC smoke test từ client lab | Pass / Fail |
| Job nếu có | Complete condition, migration marker | Pass / Fail / Không áp dụng |
| Storage nếu có | PVC, CSI events, I/O test | Pass / Fail / Không áp dụng |
| Error handling | Timeout có Event/log và owner | Pass / Fail |

Không điền `Pass` cho gate chưa quan sát hoặc không có health signal đáng tin; ghi `Không áp dụng` hoặc `Chưa kiểm chứng` kèm lý do.

## 14. Những bẫy thiết kế và checklist vận hành

### 14.1. Các hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Tệp `00-` chạy xong nghĩa là controller đã tạo tài nguyên.” | Apply chỉ gửi desired state; controller reconcile bất đồng bộ |
| “`kubectl apply` trả 0 là ứng dụng đã healthy.” | Cần condition thực tế và smoke test theo chức năng |
| “Namespace/Service có sẵn thì Pod chắc chắn chạy.” | Pod còn phụ thuộc scheduler, Node, CNI, CSI, image, Secret, probes |
| “Dùng `kubectl wait --for=condition=Ready` cho mọi kind.” | Mỗi kind có condition/phase khác nhau; một số không có Ready |
| “PVC phải Bound trước khi tạo StatefulSet.” | `WaitForFirstConsumer` có thể cần consumer Pod trước khi bind |
| “Helm `--wait` thay thế mọi smoke test.” | Helm không biết logic DB, CR tùy biến hoặc đường ingress thực |
| “Argo CD Synced nghĩa là end-to-end service sẵn sàng.” | Sync là desired state; health assessment và functional tests tách biệt |
| “Kustomize resources list chính là dependency DAG.” | Kustomize render/overlay, không có engine điều kiện nghiệp vụ |
| “Thêm `sleep 60` sẽ sửa race condition.” | Delay cố định không phân biệt lỗi tạm với lỗi vĩnh viễn |
| “Job object có nghĩa migration xong.” | Phải kiểm tra Complete và schema/dữ liệu thực |
| “Service có ClusterIP thì chắc chắn có backend Ready.” | Cần selector/EndpointSlice/Pod Ready và kiểm tra traffic |
| “Thấy Deployment Available thì operator chắc chắn reconcile CR.” | Còn RBAC, watch/cache sync, webhook, custom resource status |
| “OwnerReference là cơ chế chờ dependency.” | OwnerReference chủ yếu phục vụ ownership/garbage collection, không chờ readiness |
| “Kubernetes hỗ trợ transaction toàn cluster cho nhiều manifest.” | Nhiều resource được reconcile riêng; không có commit nguyên tử toàn workflow |

### 14.2. Checklist trước triển khai

1. **Scope:** cluster, namespace, owner và các tài nguyên bị ảnh hưởng đã xác định?
2. **Nguồn cấu hình:** manifest/overlay/chart/GitOps revision được version control, review, kiểm tra diff?
3. **Hard prerequisites:** Namespace, CRD/version, RBAC, webhook/certificate và Secret references đúng?
4. **Dependency graph:** resource nào cần có, resource nào cần Ready, điều kiện nào thuộc external system?
5. **Gates:** mỗi điều kiện có tín hiệu đọc được (condition/phase/observedGeneration, Job, EndpointSlice, smoke test)?
6. **Deadlocks:** có vòng chờ do PVC WaitForFirstConsumer, Job chờ app mới, webhook bootstrap hoặc Secret controller không?
7. **Timeout/retry:** deadline, backoff, phân biệt lỗi tạm thời/vĩnh viễn và cách thu thập bằng chứng?
8. **Data safety:** migration idempotent, PVC không bị xóa nhầm, có backup/rollback phù hợp?
9. **Rollout:** replicas, readiness/startup/liveness, PDB, autoscaler, Node capacity và traffic transition đúng?
10. **Verification:** kiểm tra app từ client thực, dữ liệu và SLO sau khi controller báo Healthy?
11. **Handover:** ai xác nhận từng gate và ai xử lý khi một gate vẫn chưa đạt?

## 15. Câu hỏi tự kiểm tra

1. Vì sao tên `01-namespace.yaml`, `02-deployment.yaml` không bảo đảm Deployment đã Ready trước khi tạo Service?
2. Phân biệt API accepted, controller observed, controller-reported condition và functional readiness.
3. Tại sao cần xét `metadata.generation` và `status.observedGeneration` khi đang chờ trạng thái sau một lần đổi `spec`?
4. Khi nào `kubectl wait --for=condition=Established` là gate phù hợp, và vì sao vẫn chưa đủ để kết luận operator đã xử lý CR?
5. Với StorageClass `WaitForFirstConsumer`, pipeline có thể tạo deadlock như thế nào nếu chờ PVC Bound trước khi tạo Pod?
6. Một Job migration đã được apply nhưng chưa Complete. Có thể triển khai API dùng schema mới ngay không? Những điều kiện nào quyết định?
7. Vì sao chờ Pod Ready không thay thế kiểm thử request qua Service và Ingress?
8. Khi dùng Helm `--wait` và `--wait-for-jobs`, những phụ thuộc nào vẫn cần kiểm chứng riêng?
9. Argo CD sync wave và Flux `dependsOn` khác tên tệp sắp xếp bằng số ở điểm nào?
10. Nếu API gặp lỗi dependency tạm thời, nên dùng init container, startup/readiness probes, retry/backoff hay gate pipeline? Hãy giải thích theo từng trường hợp.
11. Vì sao `ownerReferences` không phải cơ chế khẳng định một resource đã sẵn sàng?
12. Một Service selector sai nhưng Deployment Available; gate nào phát hiện lỗi sớm và bằng chứng cần lấy là gì?
13. Khi webhook `failurePolicy: Fail` không có endpoint, tại sao thứ tự cài đặt có thể làm cả quá trình bootstrap bế tắc?
14. Điều kiện nào phù hợp cho custom resource nếu controller không cung cấp `Ready` condition?
15. Vì sao một quy trình CI/CD có nhiều gate vẫn cần ứng dụng thiết kế retry và graceful shutdown sau khi đã triển khai xong?

**Kết quả cần đạt:** người học nhìn manifest như **đồ thị tài nguyên và điều kiện**, không như một danh sách tệp tuần tự. Kubernetes chấp nhận desired state rồi controllers, scheduler, kubelet và add-ons mới làm việc bất đồng bộ; do đó cần phân biệt **object tồn tại → controller đã quan sát → condition đạt → chức năng thật hoạt động**. Quản lý phụ thuộc tốt là chọn đúng gate theo loại resource, tránh deadlock, có timeout và xử lý lỗi có bằng chứng, đồng thời luôn kiểm tra ứng dụng thực sự phục vụ an toàn sau triển khai.
