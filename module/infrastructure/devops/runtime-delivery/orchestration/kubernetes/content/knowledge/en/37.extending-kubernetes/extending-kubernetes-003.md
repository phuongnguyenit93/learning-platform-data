# Controller và vòng đối soát cho trạng thái mong muốn

> **Chương:** Mở rộng Kubernetes
>
> **Phạm vi:** Hiểu cơ chế controller quan sát tài nguyên qua Kubernetes API, đối chiếu trạng thái thực tế với **trạng thái mong muốn** và thực hiện thay đổi cho đến khi hệ thống hội tụ. Bài học gắn với Pod, Deployment, Service, scheduling, RBAC, autoscaling, lưu trữ, networking và cách viết custom controller/operator an toàn cho workload trên cluster.

## 1. Từ “chạy một lệnh” đến “duy trì một trạng thái”

Với cách vận hành thủ công, quản trị viên có thể thực hiện chuỗi lệnh: tạo ba container, kiểm tra chúng chạy, khởi động lại container lỗi và chuyển lưu lượng khi một node mất. Cách này phụ thuộc vào người quan sát và hành động đúng lúc.

Trong Kubernetes, chúng ta **khai báo trạng thái mong muốn**. Ví dụ: “Dịch vụ checkout-api phải có ba bản sao, dùng image v1.4, mỗi Pod đạt readiness trước khi nhận lưu lượng”. Những controller liên quan tiếp tục quan sát cluster và thực hiện những bước cần thiết để đưa trạng thái thực tế về gần mong muốn.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: checkout-api
          image: registry.example.org/shop/checkout-api:v1.4
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
~~~

Với manifest minh họa này, **replicas: 3** là ý định đã khai báo. Nếu mới chỉ có hai Pod, các controller tạo thêm Pod thứ ba. Nếu một Pod bị xóa, một Pod khác có thể được tạo để thay thế. Nếu image đổi, Deployment controller điều phối quá trình rollout thông qua ReplicaSet.

Nhưng controller **không thể bảo đảm mọi mong muốn đều đạt được**: không còn node đủ CPU, image registry không truy cập được, PVC không mount được, admission webhook lỗi hoặc container liên tục OOMKilled vẫn có thể làm Pod Pending/NotReady. Controller tiếp tục đối soát và phản ánh tình trạng qua **status, conditions, events và metrics**.

### Kết quả cần đạt

Sau bài học, người học có thể:

1. Giải thích **controller**, **reconciliation loop**, **desired state**, **observed state** và **eventual consistency**.
2. Mô tả quan hệ giữa Deployment controller, ReplicaSet controller, scheduler, kubelet và Service/EndpointSlice.
3. Hiểu cơ chế **LIST/WATCH → cache → workqueue → Reconcile**, vì sao reconcile có thể chạy nhiều lần và cần thiết kế **idempotent**.
4. Phân biệt **spec, status, metadata.generation, status.observedGeneration, resourceVersion và conditions**.
5. Thiết kế custom resource và controller ở mức cơ bản; xử lý ownership, update conflict, retry, finalizer, RBAC và các phụ thuộc bên ngoài.
6. Chẩn đoán controller không hội tụ và thực hành quan sát vòng đối soát trên cluster lab.

## 2. Controller là gì, khác scheduler và kubelet ra sao?

**Controller** là một tiến trình điều khiển liên tục theo dõi tài nguyên, so sánh trạng thái quan sát được với mục tiêu và thực hiện hành động thích hợp. Controller không nhất thiết chạy trong một Pod riêng; nhiều controller tích hợp nằm trong **kube-controller-manager** hoặc được vận hành bởi một thành phần chuyên biệt.

| Thành phần | Nguồn mong muốn | Hành động chính |
| --- | --- | --- |
| **Deployment controller** | Deployment spec: replicas, template, rollout strategy | Điều phối ReplicaSet cũ/mới để tiến đến template và số bản sao mong muốn |
| **ReplicaSet controller** | ReplicaSet spec.replicas và Pod selector/template | Tạo/xóa Pod để duy trì số bản sao phù hợp |
| **Scheduler** | Pod chưa được gán node và các ràng buộc scheduling | Chọn node đủ điều kiện; cập nhật việc gán node cho Pod |
| **Kubelet** | Pod đã được gán trên node, cấu hình từ API | Điều phối runtime tạo/chạy container, kiểm tra probes, phản ánh Pod/container status |
| **EndpointSlice controller** | Service selector cùng các Pod liên quan | Duy trì EndpointSlice để datapath Service tìm backend |
| **HPA controller** | Target metrics, min/max và scale target | Điều chỉnh trường scale của workload theo chính sách HPA |
| **Custom controller/operator** | CustomResource spec và tài nguyên liên quan | Tạo/quản lý workload hoặc dịch vụ tùy logic nghiệp vụ |

Không có một “siêu controller” tự xử lý mọi thứ. Kubernetes kết hợp nhiều controller độc lập nhưng liên quan thông qua **API objects**.

### Ví dụ Deployment ba replica

~~~mermaid
flowchart TD
    A["Người vận hành áp dụng Deployment: replicas=3"] --> API["Kubernetes API Server / etcd"]
    API --> DC["Deployment controller"]
    DC --> RS["ReplicaSet desired replicas=3"]
    RS --> RC["ReplicaSet controller"]
    RC --> P["Tạo các Pod chưa được schedule"]
    P --> SCH["Scheduler gán Pod tới node"]
    SCH --> K["Kubelet trên từng node"]
    K --> RT["Container runtime pull image và chạy container"]
    K --> STATUS["Pod Ready / Container status"]
    STATUS --> API
    API --> DC
    API --> RC
    API --> EP["EndpointSlice controller"]
    EP --> S["Service có backend đủ điều kiện"]
~~~

Nếu node đang chạy một Pod bị mất, quá trình thay thế **phụ thuộc vào việc hệ thống nhận biết Pod/node không còn phục vụ**, vòng lặp của các controller, điều kiện scheduling và khả năng truy cập API. Không có bảo đảm rằng Pod mới xuất hiện tức thì.

Điều này cũng giải thích vì sao **Service còn DNS/ClusterIP nhưng không có endpoint Ready**: một phần control loop chưa đạt yêu cầu, dù Service object vẫn tồn tại.

## 3. Vòng đối soát là thuật toán lặp, không phải tập lệnh chạy một lần

Một vòng đối soát (reconciliation loop) điển hình:

1. **Quan sát (Observe):** đọc tài nguyên hiện có và trạng thái cần thiết qua Kubernetes API hoặc cache.
2. **So sánh (Diff):** xác định phần chưa đáp ứng **spec** của tài nguyên nguồn.
3. **Hành động (Act):** tạo, patch, update hoặc xóa đúng tài nguyên thuộc quyền controller.
4. **Phản ánh (Report):** cập nhật **status/conditions** nếu trạng thái được quan sát thay đổi.
5. **Đợi và thử lại (Requeue):** xử lý event tiếp theo hoặc kiểm tra lại khi một tác vụ bất đồng bộ hoàn tất.

~~~mermaid
flowchart TD
    Q["Workqueue chứa khóa namespace/name"] --> G["Get đối tượng nguồn"]
    G --> N{"Đối tượng còn tồn tại?"}
    N -->|Không| X["Kết thúc thành công; dọn theo cơ chế ownership nếu áp dụng"]
    N -->|Có| DEL{"Có deletionTimestamp?"}
    DEL -->|Có| FIN["Xử lý finalizer/cleanup idempotent"]
    DEL -->|Không| O["Đọc trạng thái con và phụ thuộc"]
    O --> CMP{"Desired khác observed?"}
    CMP -->|Có| ACT["Tạo / patch tài nguyên đang sở hữu"]
    CMP -->|Không| ST["Chỉ cập nhật status nếu thực sự thay đổi"]
    ACT --> ST
    ST --> RES{"Đã hội tụ và đủ Ready?"}
    RES -->|Có| OK["Kết thúc lượt reconcile"]
    RES -->|Chưa| RETRY["Chờ event hoặc requeue phù hợp"]
    FIN --> OK
    RETRY --> Q
~~~

**Reconcile không đồng nghĩa một transaction nguyên tử.** Ví dụ controller tạo Deployment thành công nhưng thất bại khi tạo Service. Lượt tiếp theo phải nhận ra Deployment đã tồn tại, tiếp tục tạo Service và tiến tới hội tụ; không được tạo thêm các Deployment trùng lặp.

### Vì sao không lặp vô hạn bằng vòng while?

Controller hiện đại thường dùng **event-driven workqueue**:

- Khi đối tượng được thêm, sửa hoặc xóa, thông tin thay đổi được chuyển thành **khóa đối tượng**, chẳng hạn **shop/checkout-api**.
- Controller xử lý một khóa, đọc trạng thái hiện tại rồi tính toán cần làm gì; không dựa vào việc event chứa toàn bộ trạng thái mới nhất.
- Nếu gặp lỗi tạm thời, workqueue có thể retry với **rate limiting/backoff**.
- Nếu thao tác ngoài cluster chưa hoàn tất, controller có thể yêu cầu **kiểm tra lại sau một khoảng thời gian**, hoặc chờ event của đối tượng liên quan.
- Một đối tượng có thể được reconcile **nhiều lần** dù spec không đổi. Controller phải an toàn khi xử lý lặp lại.

Đừng coi mỗi event là một mệnh lệnh riêng phải thực thi. Nhiều thay đổi có thể được gộp; event có thể tới sau khi dữ liệu đã đổi thêm lần nữa. **Nguồn đúng để quyết định hành động là trạng thái API hiện hành kết hợp với trạng thái phụ thuộc**, không phải nội dung của một thông báo thay đổi cũ.

## 4. LIST, WATCH, informer, cache và workqueue

Kubernetes API hỗ trợ **LIST** để lấy tập đối tượng và **WATCH** để nhận các thay đổi liên quan. Nhiều controller dùng **shared informer** hoặc cache từ thư viện controller-runtime/client-go, thay vì liên tục GET toàn bộ object theo chu kỳ ngắn.

### Luồng quan sát điển hình

~~~mermaid
flowchart LR
    API["Kubernetes API"] --> LIST["LIST ban đầu"]
    API --> WATCH["WATCH thay đổi"]
    LIST --> CACHE["Informer / local cache"]
    WATCH --> CACHE
    CACHE --> HANDLER["Event handler / filter / mapping"]
    HANDLER --> QUEUE["Rate-limited workqueue"]
    QUEUE --> REC["Reconcile(namespace, name)"]
    REC --> API
~~~

**Ý nghĩa vận hành:**

- **Cache giảm tải API server** và cho phép nhiều sự kiện được xử lý hiệu quả.
- Cache có thể **chậm hơn API server** trong một khoảng ngắn, vì vậy GET qua cache đôi khi chưa phản ánh ngay kết quả create/update vừa hoàn tất.
- Nếu WATCH bị ngắt, resourceVersion cũ không còn dùng được hoặc mất kết nối, hệ thống theo dõi phải **khởi tạo lại LIST/WATCH và đồng bộ cache**. Không giả định controller nhận đủ mọi event liên tục trong mọi tình huống.
- Khi số lượng custom resources và đối tượng con rất lớn, cấu hình watch/cache phạm vi quá rộng có thể tăng **RAM, CPU, API QPS và số lượng event**.
- **Predicate/event filter** có thể giảm lượt reconcile không cần thiết, nhưng lọc sai có thể bỏ qua thay đổi ảnh hưởng readiness hoặc deletion. Không chỉ watch spec của đối tượng cha nếu controller còn phụ thuộc trạng thái Deployment/Service con.

### Reconcile được đánh thức bởi những thay đổi nào?

Ví dụ một WebApp controller quản lý Deployment và Service:

- **WebApp.spec.image thay đổi:** cần cập nhật Deployment template.
- **Deployment con đổi status.availableReplicas:** cần cập nhật WebApp.status.
- **Deployment con bị xóa:** cần tạo lại nếu WebApp còn tồn tại.
- **Service con bị sửa selector trái với mong muốn:** cần đưa selector về đúng giá trị controller quản lý.
- **WebApp bị yêu cầu xóa:** cần thực hiện cleanup hoặc để garbage collector xử lý nếu ownership phù hợp.
- **Kết nối tới hệ thống ngoài cluster thay đổi:** có thể cần poll có giới hạn hoặc một cơ chế event khác vì Kubernetes API không tự biết mọi thay đổi bên ngoài.

**Một event có thể không làm thay đổi kết quả reconcile.** Đó là hành vi bình thường; controller nên nhanh chóng kết thúc thành công khi desired và observed đã khớp.

## 5. Hiểu spec, status, generation, resourceVersion và conditions

Đây là nền tảng để chẩn đoán vì sao controller chưa hội tụ.

| Trường | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| **spec** | Trạng thái người dùng mong muốn hoặc cấu hình đầu vào | Controller đọc để quyết định tài nguyên cần tạo/cập nhật |
| **status** | Tình trạng đã quan sát/được controller báo cáo | UI, alert và người trực xem kết quả tiến trình |
| **metadata.generation** | Số thế hệ của thay đổi **spec** theo semantics resource | Phát hiện có cấu hình mới cần xử lý |
| **status.observedGeneration** | Thế hệ mà controller **đã xử lý hoặc quan sát** theo định nghĩa controller | So sánh với generation để biết status có cập nhật theo spec mới chưa |
| **metadata.resourceVersion** | Phiên bản đối tượng do API server dùng cho đồng bộ/concurrency | Hỗ trợ optimistic locking, LIST/WATCH; không coi là đồng hồ hoặc số revision có thể tính toán |
| **status.conditions** | Các nhận định có type/status/reason/message theo quy ước | Giải thích Ready, Progressing, Degraded hoặc lỗi nguyên nhân |

**generation khác resourceVersion.** Cập nhật status có thể làm thay đổi resourceVersion mà không làm tăng generation của spec. Không so sánh độ lớn hai field này như một công thức xác định readiness.

### Ví dụ custom resource có spec mới nhưng status chưa theo kịp

~~~yaml
apiVersion: platform.example.com/v1alpha1
kind: WebApp
metadata:
  name: storefront
  namespace: shop
  generation: 7
spec:
  image: registry.example.org/storefront:v7
  replicas: 3
  port: 8080
status:
  observedGeneration: 6
  readyReplicas: 2
  conditions:
    - type: Ready
      status: "False"
      reason: ReconciliationPending
      message: "Đang cập nhật theo thế hệ cấu hình mới"
      observedGeneration: 6
~~~

**Ví dụ chỉ minh họa cấu trúc dữ liệu**; trường status, các loại condition và schema thực phải do CRD/controller định nghĩa. Với **generation=7** nhưng **observedGeneration=6**, không nên diễn giải Ready condition cũ là kết luận cuối cho spec mới.

Ngay cả khi **observedGeneration=7**, hệ thống **chưa chắc Ready**: controller có thể đã nhận spec mới và đang đợi Pod tải image, scheduler tìm node hoặc dependency sẵn sàng. Vì vậy kiểm tra cả:

1. Generation hiện tại có được controller phản ánh trong observedGeneration chưa?
2. **Ready/Available/Progressing/Degraded condition** có ý nghĩa gì và áp dụng cho generation nào?
3. Các tài nguyên con có đạt readiness/số replica không?
4. Có sự kiện, lỗi hoặc quota làm quá trình không thể tiếp tục không?

### Conditions nên phản ánh điều gì?

Một condition chất lượng có:

- **type**: nhận định như Ready hoặc Progressing theo hợp đồng của custom resource.
- **status**: True, False hoặc Unknown.
- **reason**: mã nguyên nhân ngắn, ổn định và có thể lọc.
- **message**: mô tả cụ thể, không chứa secret hoặc thông tin nhạy cảm.
- **observedGeneration**: thế hệ mà nhận định phản ánh, nếu schema/semantics hỗ trợ.
- **lastTransitionTime**: thời điểm trạng thái condition thay đổi, không phải cập nhật mỗi lượt reconcile.

Tránh ghi status mỗi vài giây chỉ để thay timestamp khi không có thay đổi thực. Việc đó có thể tạo **vòng lặp cập nhật status → event mới → reconcile → cập nhật status** gây tải API và log lớn.

## 6. Khi nào cần tạo custom controller hoặc operator?

Không phải mọi tác vụ đều cần operator. Kubernetes đã có Deployment, Job/CronJob, StatefulSet, HPA, Service và nhiều controller khác. Hãy bắt đầu bằng controller tích hợp hoặc pipeline GitOps nếu chúng đáp ứng mục tiêu.

**Custom Resource Definition (CRD)** cho phép khai báo một kiểu resource mới trong Kubernetes API. **Custom controller** đọc resource đó và thực hiện logic tương ứng. Một **operator** thường kết hợp CRD và controller với kiến thức vận hành một hệ thống phức tạp, chẳng hạn database hoặc hệ thống messaging, gồm lifecycle/upgrade/backup/failover.

| Nhu cầu | Công cụ thường phù hợp |
| --- | --- |
| Chạy ba replica web app và rolling update | Deployment và các controller tích hợp |
| Chạy batch hằng đêm | CronJob |
| Giữ dữ liệu/identity riêng cho mỗi replica | StatefulSet kết hợp cơ chế dữ liệu của ứng dụng |
| Áp dụng manifest có version theo môi trường | Helm/GitOps/CI-CD |
| Quản lý vòng đời đối tượng nghiệp vụ mới bằng Kubernetes API | CRD + custom controller |
| Tự động khởi tạo DB, thay đổi schema, failover và backup có tri thức chuyên biệt | Operator được thiết kế và kiểm thử cho DB đó |

**Đặt câu hỏi trước khi thêm CRD:** “Người dùng cần một API trạng thái mong muốn mới, hay chỉ cần gói manifest có sẵn?” Một Helm chart mô tả Deployment/Service có thể đủ. Custom controller mang thêm chi phí vận hành: RBAC, vòng đời phiên bản, webhook, reconcile, observability và khả năng phục hồi.

### Case mẫu: WebApp

Nhóm platform muốn người phát triển khai báo:

> “WebApp storefront có ba replica, dùng image v7, phục vụ trên cổng 8080”.

Controller của nhóm platform sẽ tạo và duy trì **Deployment + Service** tương ứng, đồng thời công bố **readyReplicas** và conditions của WebApp. Người phát triển chỉ cần chỉnh **WebApp.spec** theo hợp đồng API đã thống nhất.

~~~yaml
apiVersion: platform.example.com/v1alpha1
kind: WebApp
metadata:
  name: storefront
  namespace: shop
spec:
  image: registry.example.org/storefront:v7
  replicas: 3
  port: 8080
~~~

**WebApp chưa phải resource có sẵn trong Kubernetes.** Nó chỉ có thể được tạo khi đã đăng ký CRD tương ứng và triển khai controller chịu trách nhiệm điều khiển. **Chỉ cài CRD mà chưa có controller** thường khiến đối tượng được API lưu nhưng không có Deployment/Service nào được tự động tạo ra.

## 7. CRD: định nghĩa API có schema rõ ràng

Ví dụ CRD tối giản cho WebApp có phạm vi **Namespaced**:

~~~yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: webapps.platform.example.com
spec:
  group: platform.example.com
  scope: Namespaced
  names:
    kind: WebApp
    plural: webapps
    singular: webapp
    shortNames:
      - wapp
  versions:
    - name: v1alpha1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              required:
                - image
                - replicas
                - port
              properties:
                image:
                  type: string
                  minLength: 1
                replicas:
                  type: integer
                  format: int32
                  minimum: 1
                  maximum: 20
                port:
                  type: integer
                  format: int32
                  minimum: 1
                  maximum: 65535
            status:
              type: object
              properties:
                observedGeneration:
                  type: integer
                  format: int64
                readyReplicas:
                  type: integer
                  format: int32
      subresources:
        status: {}
~~~

Đoạn CRD là **mẫu giáo dục giản lược**, chưa bao gồm conditions schema, validation giữa các trường, defaulting, conversion webhook, version migration, printer columns, RBAC và các yêu cầu production. Không cài CRD lên cluster dùng chung chỉ để thử. CRD là tài nguyên **cluster-scoped** dù các WebApp instance có scope **Namespaced**.

### Status subresource

Với **subresources.status** được bật:

- Người dùng chỉnh **spec** theo API chuẩn, còn controller cập nhật **status** qua status subresource.
- Update thông thường với resource chính không phải đường để ghi status như đối với trường spec.
- RBAC cho **webapps/status** được phân quyền riêng để controller có thể cập nhật trạng thái mà không cần toàn quyền đối với mọi phần khác.

Cấu hình schema trong ví dụ chỉ khai báo hai trường status; nếu muốn thêm **conditions**, phải mở rộng OpenAPI schema phù hợp. **Kubernetes sẽ không tự tạo logic conditions** chỉ vì CRD có status.

### API contract là trách nhiệm lâu dài

Khi nhiều nhóm đã sử dụng WebApp:

1. Không đổi semantics của spec một cách âm thầm.
2. Định nghĩa rõ trường mặc định, giới hạn replicas, timeout và cách versioning.
3. Thiết kế nâng cấp từ **v1alpha1** lên phiên bản ổn định, conversion khi cần và chiến lược lưu trữ version.
4. Theo dõi việc xóa field/phiên bản API để không phá tài nguyên đã lưu.
5. Ghi rõ hành vi khi phụ thuộc ngoài cluster không đáp ứng hoặc không thể rollback.
6. Giữ quyền owner và kế hoạch vận hành controller như một thành phần platform có SLA/SLO riêng.

CRD là hợp đồng API, còn **controller là phần thực thi hợp đồng đó**.

## 8. Thiết kế một Reconcile idempotent

**Idempotent** nghĩa là thực hiện logic reconcile nhiều lần với cùng desired/observed state không tạo thêm tác dụng phụ ngoài ý muốn. Đây là yêu cầu cốt lõi vì sự kiện có thể lặp, cache có thể trễ và controller có thể restart giữa chừng.

Ví dụ WebApp controller cần:

- Đọc WebApp.
- Tạo hoặc cập nhật một Deployment có tên ổn định.
- Tạo hoặc cập nhật một Service có tên ổn định.
- Gắn quan hệ sở hữu của các resource con đúng phạm vi.
- Đọc status con, cập nhật WebApp.status nếu có thay đổi.
- Retry nếu gặp lỗi tạm thời hoặc các tài nguyên con chưa Ready.

### Pseudocode của vòng đối soát

~~~go
// PSEUDOCODE: minh họa thuật toán, không phải mã Go build được nguyên trạng.
func Reconcile(key NamespaceName) (Result, error) {
    app, err := getWebApp(key)
    if isNotFound(err) {
        return Done(), nil
    }
    if err != nil {
        return RetryWithBackoff(), err
    }

    if app.DeletionTimestamp != nil {
        if hasFinalizer(app, "platform.example.com/cleanup") {
            if err := cleanupExternalDependenciesIdempotently(app); err != nil {
                return RetryWithBackoff(), err
            }
            if err := removeFinalizerWithConflictRetry(app); err != nil {
                return RetryWithBackoff(), err
            }
        }
        return Done(), nil
    }

    if needsExternalCleanup(app) {
        if err := ensureFinalizerWithConflictRetry(app); err != nil {
            return RetryWithBackoff(), err
        }
    }

    desiredDeployment := buildDeployment(app.Spec)
    desiredService := buildService(app.Spec)

    // Mỗi ensure chỉ sửa các field controller thực sự sở hữu.
    if err := ensureOwnedDeployment(app, desiredDeployment); err != nil {
        return RetryWithBackoff(), err
    }
    if err := ensureOwnedService(app, desiredService); err != nil {
        return RetryWithBackoff(), err
    }

    // Đọc lại child status; không giả định create thành công = Ready.
    state := observeDeploymentAndService(app)
    if err := patchWebAppStatusIfChanged(
        app, app.Generation, state
    ); err != nil {
        return RetryWithBackoff(), err
    }

    if !state.Ready {
        return RequeueAfterReasonableDelay(), nil
    }
    return Done(), nil
}
~~~

Đây là thiết kế **từng bước hội tụ**, không phải một transaction. Sau khi Deployment đã tạo, lần reconcile tiếp theo phải phát hiện nó đã tồn tại. Các hàm **ensureOwnedDeployment/Service** cần xác minh resource con đúng ownership, không nhận quyền sở hữu một resource lạ chỉ vì trùng tên.

Trong ứng dụng sử dụng **controller-runtime**, các phương thức như **CreateOrUpdate**, **Patch**, **SetControllerReference**, client có cache và **Status().Patch** có thể hỗ trợ một phần công việc, nhưng vẫn phải thiết kế semantics của các field và xử lý lỗi cẩn thận.

### Tránh ba lỗi thường gặp

**Lỗi 1 — Create mọi lần**

~~~text
Sai:
  mỗi lần Reconcile:
    create Deployment có tên ngẫu nhiên
    create Service có tên ngẫu nhiên
~~~

Kết quả là mỗi event tạo thêm tài nguyên, không hội tụ. Hãy dùng tên/khóa ổn định, kiểm tra tồn tại và chỉ cập nhật khi cần.

**Lỗi 2 — Ghi status không điều kiện**

~~~text
Sai:
  Reconcile:
    status.lastChecked = now()
    API.update(status)
~~~

Status đổi → phát sinh event mới → reconcile tiếp → status lại đổi. Dùng **patch nếu status thực sự đổi**; chỉ dùng timestamp/heartbeat khi có nhu cầu rõ, cadence được kiểm soát.

**Lỗi 3 — Cho rằng API trả thành công là hệ thống đã Ready**

~~~text
Sai:
  create Deployment thành công
  set WebApp.status.Ready = True ngay lập tức
~~~

API đã lưu Deployment, nhưng Pod có thể chưa được schedule, image chưa pull, readiness chưa đạt. Controller phải quan sát **availableReplicas, observedGeneration và conditions của resource con** để phản ánh trạng thái đáng tin.

## 9. Concurrency, conflict và eventual consistency

Kubernetes có nhiều actor cùng thao tác trên một API object: controller, HPA, GitOps, người quản trị và admission webhooks. Bởi vậy có thể gặp **Conflict (HTTP 409)** khi cố update dựa trên phiên bản cũ.

### Optimistic concurrency

**metadata.resourceVersion** giúp API server phát hiện cập nhật dựa vào trạng thái đã cũ. Nếu một controller đọc resourceVersion cũ, actor khác chỉnh sửa rồi controller update, API có thể trả **Conflict**.

Phương án thông thường:

1. Đọc lại object mới nhất theo đường đọc phù hợp.
2. Tính lại diff từ **trạng thái mới**.
3. Patch/update **chỉ các field thuộc quyền quản lý**.
4. Retry có giới hạn với backoff nếu vẫn xảy ra conflict.

**Không “chữa” conflict bằng cách ghi đè toàn bộ object** hoặc vô điều kiện dùng force ownership. Cách đó có thể phá thay đổi của người quản trị, HPA hoặc controller khác.

### Một ví dụ xung đột với HPA

Nếu WebApp controller liên tục ép **Deployment.spec.replicas = 3** trong khi HPA scale Deployment đó từ 3 lên 6, hai controller sẽ giành quyền điều chỉnh replica count. Hậu quả là dao động hoặc không đạt mục tiêu autoscaling.

Hãy quyết định hợp đồng rõ ràng:

- Nếu WebApp quản lý replicas cố định: không gắn HPA điều chỉnh cùng trường.
- Nếu WebApp có cấu hình autoscaling: tạo/quản lý HPA và **ngừng ép trường replicas** của Deployment sau khi HPA nhận quyền điều chỉnh theo thiết kế.
- Nếu dùng **Server-Side Apply**, xác định ownership của field và hành vi xử lý conflict; field manager giúp minh bạch nhưng không tự giải quyết mâu thuẫn nghiệp vụ.

Tương tự, một controller không nên liên tục ghi lại **Service selector** mà một controller khác cùng sở hữu mà không có hợp đồng điều phối.

### Eventual consistency và đọc qua cache

Sau lệnh **Create** thành công, một GET qua informer cache có thể tạm trả **NotFound** vì cache chưa đồng bộ. Reconcile phải xử lý tình huống này như một trạng thái trung gian có thể retry, tránh tạo resource thứ hai với tên khác hoặc báo lỗi không thể phục hồi.

Cũng không nên dựa vào thứ tự các event của **Deployment.status**, **Pod.status** và **EndpointSlice** để coi đó là một snapshot nguyên tử; chúng được cập nhật bởi những thành phần khác nhau.

### Workqueue và retry

| Tình huống | Chiến lược hợp lý |
| --- | --- |
| API tạm timeout hoặc 409 Conflict | Trả lỗi để controller retry/backoff; đọc lại và tính lại |
| Phụ thuộc ngoài cluster đang provision | Chờ event phù hợp hoặc **RequeueAfter** theo nhịp hợp lý |
| Spec sai không thể đáp ứng | Ghi condition **InvalidSpec/Degraded**, không retry gấp liên tục |
| Node không đủ capacity | Ghi condition kèm lý do; chờ thay đổi Pod/node hoặc kiểm tra định kỳ hợp lý |
| Tài nguyên con đã đạt desired và Ready | Kết thúc, chờ event mới |
| Đối tượng nguồn đã bị xóa | Kết thúc bình thường nếu không có công việc cleanup khác |

Các vòng lỗi liên tục không có backoff có thể gây tăng QPS, log flood và áp lực control plane. Phân biệt **lỗi tạm thời** với **trạng thái người dùng cần sửa**.

## 10. OwnerReferences, garbage collection và finalizer

### OwnerReferences: quản lý vòng đời đối tượng con

Khi custom controller tạo Deployment và Service cho WebApp, thường nên gắn **ownerReference** để Kubernetes biết chúng thuộc WebApp, có thể được garbage collector xử lý khi owner bị xóa.

Định hướng an toàn:

- Đối tượng owner phải tồn tại và controller phải ghi **UID thực** của owner, không tự đoán UID từ tên.
- Với resource namespaced, owner cùng scope phải tuân theo quy tắc scope/namespace của Kubernetes; **không tạo ownerReference xuyên namespace** tới namespaced owner.
- Chỉ **nhận quyền sở hữu** resource con đã được controller sở hữu hợp lệ hoặc resource mà quy trình adoption được thiết kế rõ.
- Khi xóa owner, phương thức garbage collection còn phụ thuộc **deletion propagation**, finalizers và trạng thái owner/dependent.
- OwnerReference không tự xóa tài nguyên **nằm ngoài Kubernetes API**, như DNS record hoặc database cloud.

### Finalizer: cleanup trước khi xóa hoàn toàn

Nếu WebApp tạo một resource bên ngoài cluster, chẳng hạn DNS record hoặc tài khoản dịch vụ chuyên dụng, garbage collector Kubernetes không biết resource đó. Controller có thể thêm **finalizer** để bảo đảm có cơ hội cleanup trước khi WebApp thực sự biến mất.

~~~mermaid
flowchart TD
    A["WebApp đang tồn tại có finalizer"] --> B["Người dùng yêu cầu Delete"]
    B --> C["API đặt deletionTimestamp"]
    C --> D["Reconcile thấy đang xóa"]
    D --> E["Cleanup resource ngoài cluster idempotent"]
    E --> F{"Cleanup hoàn tất?"}
    F -->|Không| R["Status/Events + retry với backoff"]
    R --> D
    F -->|Có| G["Remove finalizer bằng cập nhật hợp lệ"]
    G --> H["API hoàn tất xóa đối tượng"]
~~~

Một finalizer **không phải cơ chế chặn xóa vĩnh viễn**. Nếu controller chết, credentials mất, external API down hoặc cleanup logic có bug, đối tượng có thể mắc ở trạng thái **Terminating**. Cần dashboard, event, runbook và cách xử lý thủ công **có đánh giá rủi ro**.

**Không xóa finalizer một cách tùy tiện** để “hết Terminating”: nếu external resource chưa được cleanup, việc bỏ finalizer có thể gây rò rỉ tài nguyên, chi phí, dữ liệu hoặc quyền truy cập.

### Cleanup phải idempotent

Nếu xóa DNS record đã thành công nhưng controller chết trước khi remove finalizer, lần reconcile sau phải chấp nhận **DNS record đã không tồn tại** như trạng thái cleanup hoàn tất, thay vì fail mãi vì NotFound.

Nếu resource ngoài cluster có tên được tạo ngẫu nhiên, controller phải lưu identifier hoặc tag ownership an toàn để truy ra đúng resource; không được xóa mọi resource trùng prefix mà chưa xác minh chủ sở hữu.

## 11. RBAC và phạm vi quyền cho controller

Controller là một actor có thể tạo/sửa/xóa resource. Việc chạy operator thường có quyền lớn hơn workload ứng dụng; cần thiết kế quyền tối thiểu và kiểm soát blast radius.

Một WebApp controller namespace-scoped cần quyền cơ bản để:

- **get/list/watch** WebApp mà nó quản lý;
- **update/patch** WebApp.status và finalizers khi cần;
- **get/list/watch/create/update/patch/delete** Deployment và Service con đúng phạm vi;
- quan sát những tài nguyên liên quan tới điều kiện Ready;
- nếu dùng leader election qua **Lease**, có quyền tới Lease phù hợp.

Ví dụ Role tối giản minh họa trong một namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: webapp-controller
  namespace: shop
rules:
  - apiGroups: ["platform.example.com"]
    resources: ["webapps"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["platform.example.com"]
    resources: ["webapps/status"]
    verbs: ["get", "patch", "update"]
  - apiGroups: ["platform.example.com"]
    resources: ["webapps/finalizers"]
    verbs: ["update"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "patch", "update", "delete"]
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get", "list", "watch", "create", "patch", "update", "delete"]
~~~

**Đây là ví dụ để đọc hiểu**, chưa tạo ServiceAccount, RoleBinding hay Lease permissions và chưa xét yêu cầu API events. Kiểu quyền cụ thể tùy thư viện/controller và cách truy cập. **Role** giới hạn quyền trong namespace của nó; một controller quản lý nhiều namespace có thể cần nhiều RoleBinding hoặc mô hình quyền khác đã được review.

Không cấp **cluster-admin** chỉ vì controller cần sửa vài resource. Nếu cần Secrets, cloud IAM, cluster-scoped CRDs hoặc node-level thao tác, rà soát riêng quyền, nơi lưu credentials và audit. Controller không nên đọc/ghi tất cả Secrets nếu logic chỉ cần tham chiếu đến Secret do một đội khác quản lý.

### Giảm rủi ro khi chạy nhiều replica controller

Có thể chạy nhiều replica controller manager để tăng khả dụng. Nếu không có cơ chế **leader election** hoặc thiết kế concurrent reconcile phù hợp, nhiều instance có thể cùng hành động trên một resource. Leader election thường dùng Lease, nhưng nó không thay thế **idempotence và xử lý conflict**; leader có thể đổi đột ngột giữa một tác vụ.

Nếu controller thao tác external API có side effect như tạo tài khoản hoặc charge tiền, phải thiết kế **idempotency key**, đánh dấu ownership và khả năng retry khi mất kết nối trước khi nhận kết quả. Một kết nối timeout không chứng minh tác vụ phía ngoài chưa được thực hiện.

## 12. Theo dõi vòng đối soát và phát hiện controller không hội tụ

Controller khỏe về mặt Pod Running chưa có nghĩa tất cả custom resources đạt mục tiêu. Để quan sát, cần ít nhất:

| Tầng | Tín hiệu nên theo dõi | Câu hỏi vận hành |
| --- | --- | --- |
| **Controller process** | Replica Ready, restart, memory, CPU, leader election | Controller có chạy và có quyền hoạt động không? |
| **Workqueue** | Queue depth, enqueue rate, latency chờ, retry count | Có backlog hoặc hot loop không? |
| **Reconcile** | Count, duration, errors theo controller/result | Đối soát có kịp và lỗi ở bước nào? |
| **API server** | 429/throttling, timeout, 409 conflict, admission errors | Controller có làm quá tải hoặc bị chặn bởi API không? |
| **Custom resource** | generation/observedGeneration, Ready/Degraded, age | Spec mới đã được quan sát và hội tụ chưa? |
| **Resource con** | Deployment Available/Progressing, Service/EndpointSlice, PVC, Pod events | Tài nguyên đã tạo có thực sự phục vụ không? |
| **Người dùng** | HTTP error rate, p95/p99, synthetic transaction, business SLI | Việc controller hội tụ có đáp ứng mục tiêu dịch vụ không? |

Một số thư viện expose metrics như **controller_runtime_reconcile_total**, **controller_runtime_reconcile_errors_total** hoặc các biến thể tùy phiên bản/cấu hình. Đừng sao chép PromQL khi chưa xác nhận tên metric và labels thực tế trên hệ thống.

### Những câu hỏi cần có trên dashboard

- Có bao nhiêu WebApp với **metadata.generation lớn hơn status.observedGeneration** trong thời gian đáng kể?
- Có bao nhiêu WebApp **Ready=False** hoặc **Degraded=True** và reason phổ biến nhất?
- Số error/retry tăng sau rollout controller mới hay do API server?
- Có những resource **Terminating quá lâu vì finalizer** không?
- Có nhiều tài nguyên con bị tạo/xóa liên tục dù spec không thay đổi không?
- Deployment hoặc HPA có đang tranh chấp field với controller khác không?
- Khi một controller không hoạt động, **workload đang chạy có tiếp tục phục vụ** hay không và có thể tự khôi phục Pod mới tới đâu?

Không mặc định reconcile duration thấp là hệ thống khỏe: một controller luôn kết thúc nhanh vì bỏ qua tài nguyên có thể vẫn không đạt desired state. Ngược lại, retry có kiểm soát trong lúc tạo volume bên ngoài chưa xong có thể là hành vi hợp lệ.

### Tài liệu chẩn đoán tối thiểu trong alert

Một alert chất lượng nên có **kind/name/namespace, generation, observedGeneration, condition reason, thời gian chưa hội tụ, controller version, resource con bị ảnh hưởng, mức tác động SLI và runbook**. Hạn chế nhãn có cardinality cao trong metrics tổng hợp; định danh đối tượng cụ thể có thể nằm trong log hoặc event được liên kết.

## 13. Chẩn đoán bằng kubectl: desired và observed

### Bắt đầu từ Deployment có sẵn

Các lệnh dưới đây chỉ đọc. Thay namespace/tên theo resource thực tế.

~~~bash
kubectl -n shop get deployment checkout-api -o yaml
kubectl -n shop describe deployment checkout-api
kubectl -n shop get replicaset -l app=checkout-api
kubectl -n shop get pods -l app=checkout-api -o wide
kubectl -n shop get events --sort-by=.lastTimestamp
~~~

Để đọc generation và observedGeneration của Deployment:

~~~bash
kubectl -n shop get deployment checkout-api \
  -o jsonpath='{.metadata.generation}{"\n"}{.status.observedGeneration}{"\n"}'
~~~

Có thể đọc số replica mong muốn và các replica đang có:

~~~bash
kubectl -n shop get deployment checkout-api \
  -o jsonpath='{.spec.replicas}{" desired, "}{.status.readyReplicas}{" ready, "}{.status.availableReplicas}{" available\n"}'
~~~

**Chú ý:** Một số field status có thể không có giá trị khi chưa quan sát hoặc chưa có Pod; output trống khác với chắc chắn bằng 0. **readyReplicas** và **availableReplicas** cũng có semantics khác: available cần Ready đủ thời gian theo **minReadySeconds** nếu cấu hình.

### Phân loại lỗi từ status và events

| Biểu hiện | Giải thích khả dĩ | Bước điều tra |
| --- | --- | --- |
| Generation tăng nhưng observedGeneration cũ lâu | Controller chưa xử lý spec mới hoặc đang có backlog | Controller health, watch/cache, workqueue, API errors |
| observedGeneration mới nhưng available thấp | Đã xử lý intent, các resource con chưa đủ khỏe | Pod Pending, image pull, probes, capacity, PVC |
| ReplicaSet/Pod xuất hiện và biến mất liên tục | Nhiều actor tranh chấp hoặc spec/template dao động | Audit changes, managedFields, controller logs |
| CustomResource status không có conditions | Controller chưa cập nhật status hoặc schema/status code thiếu | CRD status subresource, RBAC, reconcile logs |
| Object Terminating mãi | Finalizer hoặc dependent cleanup không hoàn tất | finalizers, external resources, controller health |
| Reconcile logs báo 409 | Cập nhật dựa vào resourceVersion cũ hoặc tranh chấp field | Xác định actor cùng sửa; retry đọc mới |
| Controller báo Forbidden | Thiếu RBAC cho resource/subresource | Kiểm tra Role/RoleBinding và ServiceAccount thực |
| Pod controller Running nhưng WebApp không đổi | Không có watch/reconcile đúng resource, bug logic hoặc cache stale | Controller logs, namespace watch, CRD group/version, predicates |

Nếu cluster managed không expose logs của các controller tích hợp, ưu tiên các API status/events được phép và công cụ observability của nhà cung cấp. Đừng giả định có quyền truy cập trực tiếp kube-controller-manager hoặc etcd.

### Xem owner và finalizer

~~~bash
kubectl -n shop get deployment checkout-api \
  -o jsonpath='{.metadata.ownerReferences}{"\n"}'
kubectl -n shop get deployment checkout-api \
  -o jsonpath='{.metadata.finalizers}{"\n"}'
kubectl -n shop get deployment checkout-api \
  -o jsonpath='{.metadata.deletionTimestamp}{"\n"}'
~~~

Để xem quan hệ owner chính xác, dùng JSON/YAML có **UID**, **kind**, **apiVersion** và **controller**; tên hiển thị một mình không đủ tránh nhầm resource trùng tên qua thời gian.

## 14. Runbook khi custom controller không hội tụ

### Bước 1 — Xác định tác động

- Người dùng đang gặp **5xx, latency, giao dịch lỗi**, hay chỉ một resource chưa đạt status mong muốn?
- Vấn đề ở một WebApp, toàn namespace hay mọi đối tượng cùng loại?
- Controller mới được triển khai, CRD/webhook vừa nâng cấp, RBAC vừa thay đổi hoặc API server đang quá tải?
- Có mất dữ liệu hoặc yêu cầu thay đổi hạ tầng không? Nếu có, áp dụng incident workflow tương ứng trước khi cố retry.

### Bước 2 — So desired với observed

- Ghi **spec**, **generation**, **observedGeneration** và conditions.
- So cấu hình con mà controller sở hữu với spec mong muốn.
- Kiểm tra Pod/Service/EndpointSlice/PVC/Events để biết resource con có hoạt động thật không.
- Xác định lỗi đến từ **không tạo được child**, **child tồn tại nhưng không Ready**, hay **status không được cập nhật**.

### Bước 3 — Kiểm tra controller, queue và quyền

- Controller Deployment/Pod có Ready, log có lỗi, workqueue có backlog không?
- Có **Forbidden** do thiếu quyền status/finalizer/Deployment không?
- Có **Conflict** do GitOps, HPA hoặc người quản trị cùng sửa một field không?
- Có watch sai namespace, missing owner mapping, predicate lọc mất event hoặc cache chưa đồng bộ không?
- Có retry quá nhanh hoặc tạo tài nguyên mới mỗi lần khiến API throttling không?

### Bước 4 — Khôi phục có kiểm soát

- Khi spec không hợp lệ, sửa **spec đầu vào** thay vì controller liên tục cố tạo resource không thể chấp nhận.
- Khi node/capacity thiếu, sửa resource requests, topology, quota hoặc tăng capacity theo owner, không che lỗi bằng status Ready giả.
- Khi quyền RBAC thiếu, cấp đúng resource/subresource và namespace cần thiết qua quy trình review.
- Khi controller version gây lỗi, cân nhắc rollback controller và schema/CRD compatibility; không mặc định downgrade CRD đơn giản.
- Khi finalizer bị kẹt, xác nhận external cleanup và owner trước khi can thiệp.
- Khi cùng một field bị hai actor quản lý, thay đổi thiết kế ownership; tránh restart controller liên tục vì tranh chấp sẽ tái diễn.

### Bước 5 — Xác minh

- **generation và observedGeneration** khớp hoặc status mới giải thích rõ lý do chưa khớp;
- **Ready condition** tương ứng với trạng thái tài nguyên con, không chỉ với success của API write;
- Deployment có đủ available replicas, Service có endpoint phù hợp, HPA không tranh chấp;
- controller không còn retry storm, 409 hoặc 403 bất thường;
- SLI người dùng phục hồi và duy trì ổn định qua cửa sổ kiểm chứng;
- runbook, controller metrics và kiểm thử hồi quy được cập nhật nếu cần.

## 15. Lab: quan sát reconciliation với controller tích hợp

Bài lab này **không yêu cầu cài CRD/operator mới**, nên phù hợp để học vòng đối soát trước khi triển khai custom controller. Thực hiện trong cluster lab/staging với namespace riêng và quyền phù hợp; không thao tác trên workload production.

### Phần A — Tạo Deployment mong muốn

~~~bash
kubectl create namespace reconcile-lab
~~~

Lưu manifest dưới tên **reconcile-web.yml** trên máy lab:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: reconcile-web
  namespace: reconcile-lab
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: reconcile-web
  template:
    metadata:
      labels:
        app: reconcile-web
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: "50m"
              memory: "64Mi"
            limits:
              memory: "256Mi"
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: reconcile-web
  namespace: reconcile-lab
spec:
  selector:
    app: reconcile-web
  ports:
    - name: http
      port: 80
      targetPort: 80
~~~

**Image này chỉ dành cho lab.** Trong môi trường có registry riêng, thay bằng image tương thích và đã được cho phép. Đảm bảo không trùng namespace của nhóm khác.

~~~bash
kubectl apply -f reconcile-web.yml
kubectl -n reconcile-lab rollout status deployment/reconcile-web
kubectl -n reconcile-lab get deployment,replicaset,pods,svc -o wide
kubectl -n reconcile-lab get endpointslice \
  -l kubernetes.io/service-name=reconcile-web
~~~

Ghi lại **spec.replicas=2**, số Pod Ready, ReplicaSet và endpoint được tạo.

### Phần B — Quan sát khi một Pod bị xóa

~~~bash
kubectl -n reconcile-lab get pods -l app=reconcile-web -o wide
kubectl -n reconcile-lab delete pod RECONCILE_WEB_POD
kubectl -n reconcile-lab get pods -l app=reconcile-web -w
~~~

Thay **RECONCILE_WEB_POD** bằng một tên Pod thật từ lệnh trước. Đây là thao tác chỉ dành cho **namespace lab** bạn sở hữu.

**Kỳ vọng:** ReplicaSet controller quan sát số Pod đã giảm và tạo Pod thay thế để hội tụ về hai replica. Pod mới có UID và có thể có IP/node khác; kubelet khởi tạo container, readiness chuyển sang True khi dịch vụ sẵn sàng.

Ghi rõ **Pod deletion trực tiếp không phải mô phỏng đầy đủ node failure**. Việc tài nguyên được tạo lại phụ thuộc scheduling, image, quota và khả năng kết nối của cluster. Đừng suy ra rằng xóa một Pod thành công chứng minh chịu được mất cả zone.

### Phần C — Thay đổi spec và quan sát generation

~~~bash
kubectl -n reconcile-lab scale deployment/reconcile-web --replicas=3
kubectl -n reconcile-lab get deployment reconcile-web \
  -o jsonpath='{.metadata.generation}{"\n"}{.status.observedGeneration}{"\n"}'
kubectl -n reconcile-lab get pods -l app=reconcile-web -o wide
kubectl -n reconcile-lab describe deployment reconcile-web
~~~

So sánh **metadata.generation** và **status.observedGeneration** ngay sau scale và khi Deployment ổn định. Trên cluster nhỏ, controller có thể xử lý nhanh đến mức bạn không kịp nhìn thấy chênh lệch; điều đó không làm sai cơ chế eventual consistency.

Khi **replicas=3**, cần ba Pod Ready và EndpointSlice phản ánh backend mới khi các Pod đạt điều kiện. Nếu Pod thứ ba Pending, đọc Events và điều kiện scheduler thay vì coi đó là controller hỏng.

### Phần D — Quan sát controller xử lý rollout không thành công

Nếu muốn minh họa **spec được tiếp nhận nhưng thực tế chưa hội tụ**, trong lab có thể đặt image **cố ý không tồn tại** để Pod mới gặp lỗi pull. Phải đánh giá giới hạn pull registry và tác động tới Pod lab trước khi thực hiện.

~~~bash
kubectl -n reconcile-lab set image deployment/reconcile-web \
  web=registry.invalid.example/reconcile-web:no-such-tag
kubectl -n reconcile-lab get pods -l app=reconcile-web
kubectl -n reconcile-lab describe deployment reconcile-web
kubectl -n reconcile-lab get events --sort-by=.lastTimestamp
~~~

**registry.invalid.example** là hostname ví dụ không được cấu hình; kết quả lỗi có thể là DNS, pull timeout hoặc registry not found. Không có yêu cầu chờ Pod chuyển sang một trạng thái cố định trong thời gian ngắn. Quan sát Deployment generation mới, rollout không hoàn tất và lý do trong Events.

Khôi phục rõ ràng image và số replica trong namespace lab, rồi áp dụng lại manifest để đối chiếu:

~~~bash
kubectl -n reconcile-lab set image deployment/reconcile-web \
  web=nginx:stable-alpine
kubectl -n reconcile-lab scale deployment/reconcile-web --replicas=2
kubectl apply -f reconcile-web.yml
kubectl -n reconcile-lab rollout status deployment/reconcile-web
kubectl -n reconcile-lab get pods -l app=reconcile-web -o wide
~~~

**Lưu ý:** Nếu dùng client-side **kubectl apply**, việc áp dụng lại đúng file không phải lúc nào cũng đảo ngược các field đã được đổi bằng **kubectl scale/set image**, vì phép tính patch còn dựa trên last-applied configuration. Vì vậy lab khôi phục tường minh cả image lẫn số replica về **2**, rồi kiểm tra rollout. Nếu có GitOps, các thay đổi trực tiếp chỉ nên dùng trong lab; trên hệ thống thật, GitOps có thể ghi đè những thay đổi ngoài repository.

### Phần E — Bài tập thiết kế custom controller (không cài lên cluster)

Từ ví dụ WebApp, hãy viết pseudocode cho các câu hỏi:

1. Làm sao tránh tạo Service mới mỗi lần reconcile?
2. Khi Deployment con bị xóa nhưng WebApp vẫn tồn tại, controller cần hành động gì?
3. Khi image không pull được, WebApp.status nên phản ánh Ready, reason và observedGeneration như thế nào?
4. Khi HPA quản lý replicas của Deployment, cần làm gì để WebApp controller không tranh chấp?
5. Nếu WebApp quản lý DNS record ngoài cluster, cần finalizer và idempotency key ra sao?
6. Controller cần RBAC nào để patch WebApp/status nhưng không có quyền đọc mọi Secret?
7. Nếu cập nhật Service thành công rồi API lỗi, tại sao lượt reconcile sau vẫn phải hội tụ?
8. Nếu API server trả 409 hoặc 429, chiến lược retry phù hợp là gì?

### Phần F — Dọn lab

~~~bash
kubectl -n reconcile-lab delete deployment reconcile-web
kubectl -n reconcile-lab delete service reconcile-web
kubectl delete namespace reconcile-lab
~~~

Chỉ xóa khi namespace **reconcile-lab** do bài lab tạo, đã xác minh không chứa tài nguyên cần giữ. Các lệnh xóa là thay đổi có chủ ý trong môi trường thử nghiệm.

## 16. Case study: hai controller khiến replicas dao động

**Tình huống giả định:** đội platform tự viết WebApp controller. WebApp có **spec.replicas=3** và controller mỗi lượt reconcile đều cập nhật Deployment thành ba replica. Trong khi đó, ứng dụng có HPA với **minReplicas=3**, **maxReplicas=10**, target CPU 60%.

Khi traffic tăng, HPA scale Deployment từ 3 lên 7; WebApp controller nhận event, cho rằng trạng thái khác spec và ngay lập tức ép Deployment trở lại 3. HPA lại scale lên. Kết quả:

- Số Pod lên xuống bất thường; nhiều Pod đang khởi tạo/terminating.
- Workqueue và số API update tăng, logs chứa nhiều reconcile.
- p95/p99 latency tăng, CPU quá tải trong lúc số Pod chưa ổn định.
- Deployment metadata.resourceVersion thay đổi liên tục; đôi lúc xuất hiện Conflict.
- Hệ thống không thực sự “hội tụ” vì **hai actor có mong muốn mâu thuẫn trên cùng một field**.

**Giải pháp kiến trúc:**

1. Thống nhất API WebApp: **replicas cố định** hoặc **autoscaling config**, không để hai nguồn cùng điều khiển replicas vô điều kiện.
2. Nếu bật autoscaling, WebApp controller quản lý HPA theo cấu hình mong muốn và không liên tục áp replicas cho Deployment sau khi HPA nhận quyền điều chỉnh.
3. Rà soát owner/managedFields, điều kiện status và event mapping; đảm bảo controller không tạo hot loop qua status.
4. Kiểm thử với tải thay đổi, rollout và khi HPA không có metrics; đo latency, số Pod Ready, queue depth và API errors.
5. Đặt alert khi desired/observed không hội tụ quá thời gian hợp lý hoặc số lượng update bất thường.

Trọng tâm của case study là **quyền sở hữu trạng thái mong muốn**: controller tốt không phải controller ghi lại dữ liệu nhiều nhất, mà là controller quản lý đúng phần mình sở hữu và tôn trọng controller khác.

## 17. Sai lầm thường gặp

| Sai lầm | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Xem reconcile như script chỉ chạy một lần | Event lặp làm tạo resource trùng | Thiết kế idempotent, tên ổn định và ensure đúng ownership |
| Phụ thuộc nội dung từng WATCH event | Bỏ sót event gộp/cache trễ | Mỗi lượt đọc trạng thái hiện hành và tính diff |
| Ghi status dù không thay đổi | Hot loop, log flood, API QPS tăng | Patch status khi thật sự đổi |
| Coi API Create thành công là Pod Ready | Condition báo sai, alert không đáng tin | Quan sát trạng thái thực của child resources |
| So resourceVersion như timestamp hoặc generation | Suy luận sai về mức tiến triển | Dùng generation/observedGeneration và conditions đúng semantics |
| Không xử lý 409 Conflict | Lỗi cập nhật liên tục khi nhiều actor sửa | Đọc mới, patch đúng field, retry có backoff |
| Cho controller tự nhận Service trùng tên | Ghi đè resource của ứng dụng khác | Xác minh owner UID và adoption policy |
| HPA và custom controller cùng ép replicas | Scale dao động, giảm khả dụng | Phân tách quản lý field và hợp đồng autoscaling |
| Dùng finalizer nhưng thiếu cleanup retry | Object mắc Terminating lâu | Cleanup idempotent, alert, runbook và recovery |
| Bỏ finalizer khi chưa xác minh | Rò rỉ cloud resource, quyền hoặc dữ liệu | Điều tra external state, xử lý có phê duyệt |
| Cấp cluster-admin cho mọi operator | Tăng blast radius và rủi ro bảo mật | RBAC tối thiểu theo resource và namespace |
| Không watch resource con | WebApp status cũ dù Pod đã Ready | Map child events về owner và enqueue tương ứng |
| Retry tức thì mọi lỗi | Hot loop khi registry/API lỗi kéo dài | Rate limiting, backoff, condition rõ |
| Không tính capacity và readiness | Controller tạo Pod nhưng workload chưa phục vụ | Quan sát scheduler, kubelet, Service/EndpointSlice và SLO |
| Chỉ thử controller với tài nguyên mới tạo | Bỏ sót upgrade, delete, stale cache và retry | Thử lifecycle và failure scenarios trong staging |
| Cho rằng CRD tự vận hành logic | Resource tồn tại nhưng không tạo workload | Triển khai controller và giám sát tính sẵn sàng |

## 18. Checklist trước khi đưa controller vào vận hành

**API và desired state**

- CustomResource có schema, versioning, validation, defaulting và hợp đồng hành vi rõ.
- Phân biệt spec với status, công bố conditions có **reason/message** và **observedGeneration** đáng tin.
- Không đặt hai controller cùng quản lý một field mà không có cơ chế phối hợp đã thiết kế.

**Reconcile và vòng đời**

- Mỗi lượt reconcile an toàn khi chạy lặp, chỉ tạo/sửa resource mình sở hữu.
- Xử lý NotFound, cache stale, retryable errors, 409 Conflict và API throttling có kiểm soát.
- Theo dõi resource con, status và sự kiện deletion; không tạo hot loop bằng status update.
- OwnerReferences, finalizer, external cleanup và ownership được thiết kế theo phạm vi API.
- Có chiến lược leader election/concurrency khi chạy nhiều replica controller.

**Bảo mật và khả dụng**

- ServiceAccount/RBAC chỉ có quyền cần thiết; secrets/keys và audit được kiểm soát.
- Có requests/limits, readiness/liveness, PodDisruptionBudget, topology và capacity phù hợp cho controller manager.
- Quá trình controller down không làm các workload hiện hữu bị thay đổi ngoài ý muốn, và sau khi quay lại controller có thể bắt kịp trạng thái hiện tại.
- Có backup/restore hoặc chiến lược tái tạo CRD/CR/controller để tránh mất desired state.

**Quan sát và kiểm chứng**

- Dashboard đo reconciliation errors, duration, queue/backoff, số object chưa hội tụ, finalizer stuck và API errors.
- Runbook liên kết từ **CustomResource → resource con → Pod/Service → SLI người dùng**.
- Thử create, update, delete, rollback, HPA interaction, API outage, dependency failure và controller restart trên staging.
- Xác minh hệ thống hội tụ đúng **trạng thái mong muốn** và chất lượng dịch vụ trước khi đóng sự cố.

**Nguyên tắc cốt lõi:** Controller Kubernetes biến **một khai báo mong muốn** thành **quá trình quan sát và điều chỉnh liên tục**. Giá trị của một controller không nằm ở số lệnh nó thực thi, mà ở khả năng hội tụ ổn định, xử lý lặp và lỗi có kiểm soát, tôn trọng quyền sở hữu giữa nhiều thành phần và phản ánh trung thực mức sẵn sàng của dịch vụ.
