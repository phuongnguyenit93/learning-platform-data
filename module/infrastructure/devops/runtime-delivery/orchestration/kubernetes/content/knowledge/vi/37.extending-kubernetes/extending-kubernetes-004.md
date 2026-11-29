# Phân biệt CRD, custom controller và Operator

> **Chương:** Mở rộng Kubernetes
>
> **Bối cảnh:** Kubernetes điều phối workload dựa trên trạng thái mong muốn (*desired state*). Ngoài những tài nguyên có sẵn như Pod, Deployment, Service và StatefulSet, tổ chức có thể mở rộng API và tự động hóa vận hành ứng dụng phức tạp bằng **CustomResourceDefinition (CRD)**, **custom controller** và **Operator**. Ba thuật ngữ liên quan chặt chẽ nhưng **không đồng nghĩa**.

## 1. Bài toán: muốn Kubernetes hiểu một đối tượng nghiệp vụ mới

Giả sử nhóm nền tảng muốn nhà phát triển chỉ cần khai báo:

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: WebApp
metadata:
  name: storefront
  namespace: shops
spec:
  image: registry.example.invalid/storefront:1.4.0
  replicas: 3
~~~

Nhóm nền tảng kỳ vọng Kubernetes tự tạo Deployment với ba Pod, Service kết nối tới Pod, theo dõi readiness, xử lý thay đổi `spec.replicas` và báo trạng thái vào `status` của `WebApp`.

Tuy nhiên, **Kubernetes không tự thực hiện tất cả những hành động đó chỉ vì đã thấy một YAML có `kind: WebApp`**. Cần tách ba phần:

1. **CRD** khai báo Kubernetes API có loại tài nguyên `WebApp` mới, schema nào hợp lệ và tài nguyên có phạm vi namespace hay toàn cluster.
2. **Custom resource (CR)** là một đối tượng `WebApp` cụ thể như `shops/storefront`, chứa trạng thái mong muốn do người dùng khai báo.
3. **Custom controller** đọc và theo dõi các đối tượng đó, so sánh trạng thái mong muốn với trạng thái thực tế rồi tạo, sửa hoặc xóa các tài nguyên liên quan.
4. **Operator** là một kiểu thiết kế và triển khai controller nhằm tự động hóa kiến thức vận hành cho một hệ thống, có thể bao gồm khởi tạo, nâng cấp, backup, phục hồi và xử lý lỗi.

Vì thế, **CRD là phần định nghĩa API, controller là phần thực thi điều khiển, Operator là cách đóng gói kiến thức vận hành vào quá trình điều khiển**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt CRD, CR, custom controller và Operator bằng vai trò và ví dụ.
- Giải thích cơ chế `watch → reconcile → cập nhật trạng thái` và tính hội tụ về desired state.
- Đọc ví dụ CRD với OpenAPI schema, custom resource, controller và `status`.
- Nhận biết RBAC, finalizer, ownerReference, API version và điều kiện vận hành quan trọng.
- Chẩn đoán các tình huống “CR được tạo nhưng không có Pod”, “Operator không reconcile”, hoặc “xóa CR bị kẹt Terminating”.
- Thực hành quan sát API extension an toàn trước khi quyết định cài một Operator trên cluster.

## 2. Bức tranh tổng thể

~~~mermaid
flowchart TD
    C["CRD: định nghĩa kind WebApp,<br/>schema, versions, scope"] --> A["API server phục vụ<br/>WebApp API"]
    U["Người dùng / GitOps"] --> R["Custom resource:<br/>WebApp storefront"]
    A --> R
    R --> W["Custom controller<br/>WATCH / reconcile"]
    W --> D["Deployment"]
    W --> S["Service"]
    D --> P["ReplicaSet / Pod"]
    P --> H["Readiness, endpoints,<br/>trạng thái thực tế"]
    H --> W
    W --> T["WebApp.status<br/>conditions, readyReplicas"]
    T --> R
    O["Operator pattern:<br/>domain knowledge + controller(s)"] -.-> W
~~~

Sơ đồ biểu diễn một kiến trúc thường gặp, không phải nghĩa vụ của mọi CRD: có những CRD chỉ lưu dữ liệu cho hệ thống khác đọc, và cũng có custom controller **không cần CRD** vì nó quan sát tài nguyên Kubernetes có sẵn.

Bảng tóm tắt:

| Khái niệm | Trả lời câu hỏi | Là gì? | Tự tạo Pod không? |
|---|---|---|---|
| **CRD** | “Có thể tạo kiểu tài nguyên nào?” | Định nghĩa API resource mới | Không |
| **CR (custom resource)** | “Người dùng muốn một đối tượng cụ thể thế nào?” | Instance của kiểu tài nguyên do CRD cung cấp | Không, nếu không có logic điều khiển |
| **Custom controller** | “Làm gì để trạng thái thực tế giống trạng thái mong muốn?” | Chương trình theo dõi API và reconcile | Có thể, nếu được lập trình để làm vậy |
| **Operator** | “Làm sao tự động vận hành hệ thống chuyên biệt?” | Mẫu hình đóng gói kiến thức vận hành, thường gồm controller + CRD + quy trình vòng đời | Có thể, tùy thiết kế |
| **Admission webhook** | “Request API này có được sửa/chấp nhận không?” | Extension kiểm tra/chỉnh request tại thời điểm admission | Không thay thế reconcile liên tục |

Hãy nhớ sự khác biệt **khai báo dữ liệu** và **thực thi hành vi**. Một tài nguyên mới có thể được API server lưu thành công nhưng không có thành phần nào hành động dựa vào nó.

## 3. CRD: mở rộng tập loại tài nguyên Kubernetes

### 3.1. CustomResourceDefinition định nghĩa những gì?

`CustomResourceDefinition` là tài nguyên cluster-scoped thuộc API group `apiextensions.k8s.io`. Khi CRD hợp lệ được tạo và đã được API server thiết lập, Kubernetes có thể phục vụ một loại tài nguyên mới qua REST API, ví dụ:

~~~text
/apis/platform.example.org/v1alpha1/namespaces/shops/webapps/storefront
~~~

Những phần chính của CRD gồm:

| Trường | Ý nghĩa |
|---|---|
| `metadata.name` | Thường có dạng `<plural>.<group>`, ví dụ `webapps.platform.example.org` |
| `spec.group` | API group mới, ví dụ `platform.example.org` |
| `spec.names.plural` | Tên số nhiều dùng trên API path, ví dụ `webapps` |
| `spec.names.singular` | Tên số ít, ví dụ `webapp` |
| `spec.names.kind` | Kind được dùng trong YAML, ví dụ `WebApp` |
| `spec.names.shortNames` | Bí danh tùy chọn cho lệnh `kubectl` |
| `spec.scope` | `Namespaced` hoặc `Cluster` |
| `spec.versions[]` | Các API version được phục vụ, đánh dấu `served` và `storage` |
| `schema.openAPIV3Schema` | Cấu trúc kiểu dữ liệu, quy tắc validate/default của resource |
| `subresources.status` | Cho phép cập nhật `status` qua endpoint riêng nếu được bật |
| `subresources.scale` | Hỗ trợ giao diện `scale` nếu được định nghĩa đúng |

**CRD là cluster-scoped ngay cả khi custom resource do nó tạo có phạm vi Namespaced.** Tạo/sửa/xóa CRD vì thế là thao tác ảnh hưởng khả năng phục vụ một loại tài nguyên trên cả cluster.

### 3.2. CRD đem lại tính năng API nào?

Sau khi CRD được thiết lập đúng, API server có thể:

- Nhận `CREATE`, `GET`, `LIST`, `WATCH`, `UPDATE`, `PATCH`, `DELETE` cho custom resource.
- Lưu và truy xuất CR qua backend lưu trữ API (thường là etcd).
- Áp dụng schema validation, field pruning/defaulting theo khả năng của CRD.
- Tích hợp với cơ chế authentication, authorization/RBAC và API discovery.
- Hỗ trợ watch, metadata, finalizer, ownerReference và một số subresource tùy khai báo.
- Công bố cấu trúc để các client có thể khám phá và sử dụng tài nguyên.

**CRD không tự biết phải tạo Deployment, Service, database, tài khoản cloud hoặc backup.** Những hành vi đó phải do controller, Operator hoặc một hệ thống bên ngoài thực hiện.

### 3.3. CRD khác API server binary ra sao?

Với tài nguyên built-in như `Deployment`, Kubernetes cung cấp API definition và controller tích hợp. Với CRD, có thêm API definition nhưng **controller riêng không tự xuất hiện**.

Nếu cần một API với semantics phức tạp mà CRD không đáp ứng, Kubernetes còn có **API aggregation** để phục vụ API group từ một API server extension riêng. Đây là cơ chế khác với CRD và thường có chi phí triển khai/vận hành lớn hơn. Không nên mặc định CRD và aggregated API giống nhau.

## 4. Ví dụ CRD có schema rõ ràng

CRD dưới đây là **ví dụ thiết kế**, chỉ dùng để giải thích cấu trúc. Nó sẽ đăng ký API kind `WebApp` trong toàn cluster khi được cài; không apply lên cluster dùng chung hoặc production chỉ để thử.

~~~yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: webapps.platform.example.org
spec:
  group: platform.example.org
  scope: Namespaced
  names:
    plural: webapps
    singular: webapp
    kind: WebApp
    shortNames:
      - wapp
  versions:
    - name: v1alpha1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          required:
            - spec
          properties:
            spec:
              type: object
              required:
                - image
                - replicas
              properties:
                image:
                  type: string
                  minLength: 1
                replicas:
                  type: integer
                  format: int32
                  minimum: 0
                  maximum: 20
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

### 4.1. Phân tích từng phần

- `webapps.platform.example.org` là tên CRD theo plural và API group.
- `kind: WebApp` là kiểu mà manifest người dùng sẽ khai báo.
- `scope: Namespaced` giúp mỗi custom resource thuộc một namespace.
- `v1alpha1` cho biết API version của ví dụ; tên alpha chưa nói rõ mức ổn định thực tế, nhưng theo quy ước biểu thị API đang được phát triển.
- `served: true` cho phép API server tiếp nhận request version này.
- `storage: true` chọn version lưu trữ; một CRD có nhiều version được phục vụ nhưng chỉ một storage version được chỉ định.
- Schema yêu cầu `spec.image` là chuỗi không rỗng và `spec.replicas` là số nguyên từ 0 tới 20.
- `subresources.status: {}` tạo con đường cập nhật status riêng, cho phép controller cập nhật tình trạng quan sát mà không ghi đè `spec` theo thao tác thường.

**Điểm đáng lưu ý:** `maximum: 20` chỉ kiểm tra contract của CR trong ví dụ. Nó không tự cấp quota CPU/RAM, không bảo đảm scheduler có capacity và không bảo đảm ứng dụng có thể chịu 20 replica.

### 4.2. API validation khác business validation

Schema có thể kiểm tra dữ liệu như kiểu số, min/max, chuỗi, trường bắt buộc, cấu trúc object. Nhưng một CR `WebApp` hợp lệ về schema vẫn có thể bị lỗi vận hành:

~~~yaml
spec:
  image: registry.example.invalid/storefront:not-found
  replicas: 3
~~~

Image name là chuỗi hợp lệ, nhưng registry/tag có thể không tồn tại. API server có thể lưu CR, còn controller tạo Deployment rồi Pod gặp `ImagePullBackOff`. Tương tự, CR có thể tham chiếu một Secret chưa có; đây thường là lỗi cần controller phát hiện và thể hiện qua `status.conditions`.

Nếu muốn kiểm tra logic giữa các trường hoặc thông tin từ hệ thống khác, có thể dùng validation rules được CRD hỗ trợ (như CEL trong các phiên bản thích hợp), admission webhook hoặc validation bên controller. Cần chọn cơ chế theo phạm vi validation và khả năng vận hành.

## 5. Custom resource: một instance cụ thể của CRD

Sau khi CRD `WebApp` đã được cài hợp lệ, người dùng có thể tạo CR:

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: WebApp
metadata:
  name: storefront
  namespace: shops
spec:
  image: registry.example.invalid/storefront:1.4.0
  replicas: 3
~~~

`WebApp/shops/storefront` là **một đối tượng** của loại `WebApp`, tương tự như `Deployment/shops/storefront` là một đối tượng của loại `Deployment`. CRD là định nghĩa loại, CR là instance.

Với CRD này, những lệnh đọc có thể sử dụng:

~~~bash
kubectl -n shops get webapps
kubectl -n shops get webapp storefront -o yaml
kubectl -n shops describe webapp storefront
kubectl api-resources --api-group=platform.example.org
~~~

Các lệnh chỉ hoạt động nếu cluster thực sự có CRD/API group và tài khoản có quyền tương ứng. Dùng `kubectl get webapps` khi chưa cài CRD có thể báo `the server doesn't have a resource type "webapps"`; đây là thiếu API type, không phải lỗi của Pod.

### 5.1. Desired state nằm trong spec, observed state nằm trong status

Một CR đang hoạt động có thể có status do controller cập nhật:

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: WebApp
metadata:
  name: storefront
  namespace: shops
  generation: 3
spec:
  image: registry.example.invalid/storefront:1.4.0
  replicas: 3
status:
  observedGeneration: 3
  readyReplicas: 2
~~~

Ví dụ trạng thái trên minh họa controller đã quan sát desired-state generation 3 nhưng mới thấy 2/3 replica Ready. Kubernetes **không tự sinh `observedGeneration`, `readyReplicas` cho CR tùy chỉnh** theo ý nghĩa nghiệp vụ này; đó là các field do tác giả CRD định nghĩa và controller có trách nhiệm cập nhật.

Khi CR dùng `status` subresource, client thường sửa `spec` qua endpoint chính; controller sửa `status` qua endpoint `/status`, với RBAC cho phép `update`/`patch` subresource đó. Tách hai luồng tránh controller vô tình ghi đè ý định của người dùng.

### 5.2. CRD và CR ở những namespace nào?

- CRD `metadata.name=webapps.platform.example.org` là cluster-scoped.
- CR `metadata.namespace=shops` tồn tại trong namespace `shops` vì CRD có `scope: Namespaced`.
- Nếu CRD có `scope: Cluster`, instance CR không có namespace.
- Controller có thể watch một namespace hoặc nhiều namespace; **phạm vi watch của controller không được quyết định tự động chỉ bởi CRD scope**.
- RBAC của controller phải phù hợp phạm vi watch. Controller watch tất cả namespace thường cần quyền cluster-scoped; controller chỉ xem một namespace có thể dùng Role/RoleBinding cho quyền namespaced tương ứng.

## 6. Custom controller: vòng lặp reconcile

### 6.1. Controller làm công việc gì?

Một **controller** là chương trình quan sát các tài nguyên Kubernetes, xác định sự khác biệt giữa desired state và observed state, rồi thực hiện những hành động cần thiết để đưa hệ thống dần hội tụ.

Với `WebApp`, controller được viết riêng có thể:

1. Watch CR `WebApp` và những Deployment/Service mà nó quản lý.
2. Khi có thay đổi, đưa khóa `namespace/name` vào workqueue.
3. Lấy CR hiện tại từ API/cache để biết `spec`.
4. Tính Deployment/Service mong muốn.
5. Tạo hoặc cập nhật các object phụ thuộc bằng Kubernetes API.
6. Đọc status Deployment/Pod hoặc EndpointSlice để đánh giá readiness.
7. Cập nhật `WebApp.status` bằng kết quả quan sát.
8. Retry/backoff hoặc lên lịch reconcile lại khi chưa hội tụ.

~~~mermaid
flowchart TD
    S["WebApp spec thay đổi<br/>hoặc resource liên quan đổi"] --> W["WATCH / informer"]
    W --> Q["Workqueue: namespace/name"]
    Q --> R["Reconcile WebApp"]
    R --> G{"CR còn tồn tại<br/>và không đang xóa?"}
    G -- "Có" --> D["Tính Deployment/Service<br/>mong muốn"]
    D --> A["Create/patch/apply<br/>chênh lệch cần thiết"]
    A --> H["Đọc observed state,<br/>Ready replicas, lỗi"]
    H --> T["Cập nhật WebApp.status"]
    T --> Z{"Đã hội tụ?"}
    Z -- "Chưa" --> B["Requeue / backoff"]
    B --> Q
    Z -- "Rồi" --> X["Chờ sự kiện thay đổi mới"]
    G -- "Đang xóa" --> F["Cleanup theo finalizer/<br/>ownerReferences"]
    F --> X
~~~

**Điểm then chốt:** reconcile là cơ chế **liên tục**, không chỉ một script chạy một lần lúc CR được tạo. Controller phải xử lý cả việc người khác sửa/xóa Deployment, Pod crash, scheduling chưa thành công hoặc readiness chưa đạt.

### 6.2. Pseudocode reconcile

Ví dụ logic minh họa (không phải chương trình có thể chạy trực tiếp):

~~~text
reconcile(namespace, name):
    app = get_WebApp(namespace, name)

    if app_not_found:
        return_success()  # CR đã bị xóa

    if app.deletionTimestamp is not null:
        cleanup_external_resources_if_needed(app)
        remove_finalizer_after_success(app)
        return_success()

    ensure_finalizer_if_external_cleanup_needed(app)

    desired_deployment = render_Deployment(app.spec)
    desired_service = render_Service(app.spec)

    apply_deployment_with_owned_fields(desired_deployment)
    apply_service_with_owned_fields(desired_service)

    actual = read_deployment_status(app.namespace, app.name)

    patch_WebApp_status(
        observedGeneration=app.metadata.generation,
        readyReplicas=actual.readyReplicas,
        conditions=conditions_from_actual(actual)
    )

    if not converged:
        return_requeue_after(backoff)
    return_success()
~~~

Logic thực tế cần xử lý trường hợp cập nhật bị `409 Conflict`, eventual consistency của informer cache, lỗi API tạm thời, phân quyền, rate limiting và khả năng mất kết nối. Không ghi status `Ready=True` chỉ vì lệnh tạo Deployment trả thành công.

### 6.3. Idempotent là yêu cầu thiết yếu

Một reconcile **idempotent** nghĩa là có thể chạy lại nhiều lần mà không tạo tác dụng phụ không mong muốn cho cùng desired state.

Ví dụ lỗi:

~~~text
Mỗi lần reconcile WebApp:
    create Deployment tên ngẫu nhiên mới
    create LoadBalancer Service mới
~~~

Sau vài lần retry, cluster có nhiều Deployment/LoadBalancer thừa. Controller tốt nên tạo object theo tên ổn định, so sánh thay đổi, cập nhật khi cần và nhận diện các object mình sở hữu.

Với tài nguyên ngoài Kubernetes như database cloud, idempotency còn quan trọng hơn: request tạo database bị timeout không đồng nghĩa database chưa được tạo. Controller phải dùng resource identifier, external operation token hoặc phương pháp reconciliation có thể kiểm chứng.

### 6.4. Level-triggered khác event-triggered một lần

Event của watch chủ yếu **báo rằng cần kiểm tra lại**. Controller không nên giả định nhận đủ mọi event theo đúng thứ tự tuyệt đối hoặc dùng event như nguồn dữ liệu duy nhất.

Lối làm bền vững:

- Khi reconcile, đọc trạng thái hiện tại từ API/cache.
- Chỉ dựa vào trạng thái hiện tại và `spec` để quyết định chênh lệch.
- Khôi phục sau restart bằng `LIST/WATCH`, resync hoặc cơ chế requeue phù hợp.
- Dùng queue có rate limiting để tránh vòng retry nhanh gây quá tải API server.
- Nếu nhiều resource liên quan, watch cả child resources và ánh xạ event về CR chủ.

Một controller đúng phải có thể khởi động lại và **tái dựng trạng thái điều khiển** từ dữ liệu API cùng external state đã quản lý, không phụ thuộc event chỉ tồn tại trong RAM.

## 7. Operator: đưa kiến thức vận hành vào controller

### 7.1. Operator không phải một Kubernetes kind bắt buộc

**Operator** là một *mẫu hình* (*pattern*) tự động hóa kiến thức của người vận hành hệ thống. Một Operator thường bao gồm:

- Một hoặc nhiều **custom controller**.
- Một hoặc nhiều **CRD** thể hiện API cho người dùng.
- Deployment/ServiceAccount/RBAC và cấu hình chạy bộ điều khiển.
- Logic xử lý cài đặt, nâng cấp, cấu hình, backup, restore, failover hoặc điều phối vòng đời của hệ thống chuyên biệt.
- Cơ chế status, logging, metrics, Events và quy trình nâng cấp Operator.

Kubernetes **không có yêu cầu** rằng một chương trình phải đăng ký `kind: Operator` để trở thành Operator. Tên “Operator” phản ánh trách nhiệm và kiến trúc vận hành, không phải một nhãn API kỹ thuật tự động cấp thêm quyền.

### 7.2. Ví dụ Operator cho PostgreSQL

Giả sử người dùng khai báo một CR:

~~~yaml
apiVersion: database.example.org/v1alpha1
kind: DatabaseCluster
metadata:
  name: orders-db
  namespace: orders
spec:
  instances: 3
  storageSize: 100Gi
  backup:
    enabled: true
~~~

Một Operator chuyên PostgreSQL có thể hiểu:

1. Cần StatefulSet hoặc tập Pod database với identity và PVC ổn định.
2. Khi mở rộng replica, phải chọn vai trò leader/replica và thiết lập replication hợp lệ.
3. Khi nâng cấp database, phải xem tương thích phiên bản, thứ tự rolling update và khả năng rollback.
4. Khi Pod/database fail, cần phân biệt restart thông thường với failover, tránh split-brain.
5. Khi backup, phải phối hợp dữ liệu thực tế, WAL/transaction log và địa điểm lưu.
6. Khi xóa CR, không nhất thiết được phép xóa sạch dữ liệu; phải tuân chính sách retention.

CRD chỉ định nghĩa `DatabaseCluster` và schema. **Những quyết định về quorum, migration, backup và failover nằm trong logic Operator**, không nằm trong Kubernetes API server chỉ vì có CRD.

### 7.3. Một controller thường hay một Operator?

Đường biên không phải phép phân loại cứng; có Operator nhỏ và controller rất phức tạp. Có thể dùng mức độ hiểu biết nghiệp vụ để so sánh:

| Tiêu chí | Custom controller | Operator theo pattern |
|---|---|---|
| Mục đích điển hình | Tự động reconcile một quan hệ resource hoặc quy tắc cụ thể | Tự động vận hành vòng đời hệ thống chuyên biệt |
| API tùy chỉnh | Có thể dùng CRD hoặc chỉ tài nguyên built-in | Thường dùng CRD để mô tả hệ thống cần quản lý |
| Hành vi | Tạo/sửa resource, đồng bộ policy, phát hiện drift | Có thể thêm upgrade, backup, restore, failover, version compatibility |
| Độ phức tạp | Từ đơn giản đến rất phức tạp | Thường mang logic domain và trạng thái vận hành phức tạp |
| Rủi ro | Loop sai, quyền quá rộng, tạo resource thừa | Ngoài các rủi ro trên còn có dữ liệu bền vững, nâng cấp, rollback, split-brain |
| Cách đánh giá | Reconcile đúng, idempotent, không gây tải quá mức | Thêm tính an toàn của thao tác nghiệp vụ và khả năng DR |

Không phải cứ có CRD + controller là tự động có một Operator chất lượng. Operator phải xử lý đúng các trường hợp lỗi và vòng đời mà nó hứa sẽ quản lý.

### 7.4. Custom controller không nhất thiết cần CRD

Ví dụ controller nội bộ chỉ watch các Namespace có label `environment=development` rồi tạo ResourceQuota theo policy tổ chức. Nó có thể hoạt động hoàn toàn trên các tài nguyên built-in:

~~~text
Watch Namespace
   ↓
Nếu namespace mang label environment=development
   ↓
Ensure ResourceQuota phù hợp
~~~

Không có lý do bắt buộc tạo CRD trong trường hợp này. Chỉ thêm API type khi người dùng thật sự cần khai báo một đối tượng hoặc contract mới.

## 8. Ví dụ end-to-end: ai làm gì khi tạo WebApp?

Giả sử có CRD `WebApp` (mục 4), một CR `WebApp/storefront` (mục 5) và controller do nhóm nền tảng viết. Controller có thể tạo Deployment và Service sau:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storefront
  namespace: shops
  labels:
    app.kubernetes.io/name: storefront
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: storefront
  template:
    metadata:
      labels:
        app.kubernetes.io/name: storefront
    spec:
      containers:
        - name: app
          image: registry.example.invalid/storefront:1.4.0
          ports:
            - containerPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: storefront
  namespace: shops
spec:
  selector:
    app.kubernetes.io/name: storefront
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

**Đây là output dự kiến của controller, không phải kết quả tự động từ CRD.** Nếu controller chưa được cài hoặc chưa chạy, không có thành phần nào cam kết tạo các resource trên.

### 8.1. Chuỗi tương tác

~~~mermaid
sequenceDiagram
    participant U as User/GitOps
    participant API as Kubernetes API
    participant ETCD as etcd
    participant C as WebApp controller
    participant D as Deployment/ReplicaSet
    U->>API: Create WebApp storefront
    API->>API: Validate CRD schema, authn/authz/admission
    API->>ETCD: Lưu custom resource
    API-->>U: Đã chấp nhận object
    API-->>C: Watch event WebApp
    C->>API: Get WebApp và các object liên quan
    C->>API: Ensure Deployment/Service
    API-->>D: Resource mới / thay đổi
    D->>API: Pod/replica status dần cập nhật
    C->>API: Cập nhật WebApp /status
    U->>API: Get WebApp
    API-->>U: spec và status mới nhất
~~~

`Create WebApp` thành công chỉ cho biết API đã chấp nhận/lưu đối tượng. Nó **không** bảo đảm Deployment đã tồn tại, image đã pull được, ba Pod đã Ready hay Service đã phục vụ traffic.

### 8.2. Nếu người dùng sửa replicas từ 3 xuống 2

Khi `spec.replicas` thay đổi:

1. API server lưu spec mới và cập nhật `metadata.generation` theo semantics tài nguyên.
2. Watch/informer đưa CR vào queue.
3. Controller tính Deployment mong muốn với `spec.replicas=2`.
4. Controller patch/apply Deployment.
5. Deployment/ReplicaSet thực hiện scale, theo dõi Pod.
6. Controller cập nhật `WebApp.status.observedGeneration` và `readyReplicas` tương ứng khi quan sát trạng thái mới.

Không sửa `status.readyReplicas` bằng tay để “ép” số Pod chạy; `status` là phản ánh quan sát, còn `spec` thể hiện ý định. Trường hợp controller lỗi, status có thể **cũ hơn thực tế**, vì vậy nên so sánh `observedGeneration` với `metadata.generation`.

### 8.3. Ai có trách nhiệm duy trì các Pod?

- **Custom controller `WebApp`**: duy trì cấu hình Deployment/Service tương ứng với CR.
- **Deployment controller**: duy trì ReplicaSet và tiến trình rollout theo `strategy`.
- **ReplicaSet controller**: duy trì số Pod mong muốn.
- **Scheduler và kubelet**: đặt Pod và quản lý container trên node.
- **Service/EndpointSlice controllers và dataplane**: kết nối Service đến backend phù hợp.

Controller tốt **tận dụng built-in controller**, không tự viết lại scheduler hoặc điều phối Pod thấp tầng khi Deployment đã cung cấp cơ chế cần thiết.

## 9. OwnerReference, finalizer và vòng đời xóa

### 9.1. OwnerReference để garbage collection xử lý resource con

Controller có thể đặt `metadata.ownerReferences` trên Deployment/Service mà nó tạo để liên kết chúng với CR `WebApp`. Kubernetes garbage collector dùng quan hệ owner/dependent để xử lý tài nguyên phụ thuộc theo chính sách xóa.

Với CR Namespaced như `WebApp/shops/storefront`, những dependent namespaced như Deployment/Service nên ở **cùng namespace** nếu dùng ownerReference. Cross-namespace ownerReferences không hợp lệ theo semantics Kubernetes; không thiết kế cleanup bằng liên kết owner vượt namespace.

**OwnerReference không đảm bảo dữ liệu bên ngoài Kubernetes được xóa.** Ví dụ cloud database hoặc bucket được Operator tạo không phải API object chỉ cần garbage collector là xóa đúng.

### 9.2. Finalizer dùng khi cần dọn dẹp có điều kiện

Giả sử Operator tạo database bên ngoài Kubernetes. Khi người dùng xóa CR:

1. API server đặt `deletionTimestamp` trên CR nếu CR có finalizer.
2. Controller thấy CR đang xóa và thực hiện cleanup hoặc chính sách retain dữ liệu.
3. Khi cleanup an toàn thành công, controller xóa finalizer của mình.
4. API server mới hoàn tất xóa CR khi không còn finalizer chặn.

Ví dụ metadata minh họa:

~~~yaml
metadata:
  name: orders-db
  namespace: orders
  finalizers:
    - database.example.org/protect-external-resources
~~~

**Finalizer không phải một callback được API server tự chạy.** Chính controller chịu trách nhiệm quan sát và gỡ finalizer khi điều kiện đã thỏa mãn.

Nếu controller hỏng hoặc không có quyền cập nhật CR, tài nguyên có thể kẹt ở trạng thái `Terminating`. Xóa finalizer thủ công có thể để lại tài nguyên cloud, gây rò rỉ chi phí hoặc mất quyền xử lý dữ liệu. Chỉ can thiệp theo runbook sau khi hiểu logic cleanup.

### 9.3. Phân biệt delete resource và delete dữ liệu

Một Operator tốt có thể định nghĩa chính sách:

- Xóa CR thì xóa Deployment/Service nhưng **giữ PVC**.
- Xóa cluster database nhưng giữ snapshot, cần xác nhận bằng quy trình vận hành.
- Xóa hẳn external resource khi đã có backup hoặc được owner phê duyệt.
- Dừng controller tạo lại resource nếu CR đang được xóa.

Tùy domain, xóa dữ liệu có thể không thể đảo ngược. Đừng mặc định một `kubectl delete <custom-kind>` tương đương xóa một Deployment bình thường.

## 10. RBAC và an toàn khi cài controller/Operator

### 10.1. Controller cần quyền gì?

Controller không thể tạo Deployment chỉ vì có CRD. Pod controller chạy bằng ServiceAccount và phải có RBAC phù hợp:

- `get/list/watch` custom resources mà nó quản lý.
- Quyền cập nhật `<resource>/status` nếu cần ghi status.
- Quyền `create/get/list/watch/update/patch/delete` lên resource con đúng phạm vi.
- Quyền leader election qua Lease nếu controller dùng leader election.
- Quyền tạo Event hoặc đọc Secret khi thực sự cần; quyền Secret đặc biệt nhạy cảm.

Ví dụ Role **chỉ minh họa cho một controller chạy namespace `shops`**:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: webapp-controller
  namespace: shops
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: webapp-controller
  namespace: shops
rules:
  - apiGroups: ["platform.example.org"]
    resources: ["webapps"]
    verbs: ["get", "list", "watch", "patch", "update"]
  - apiGroups: ["platform.example.org"]
    resources: ["webapps/status"]
    verbs: ["get", "patch", "update"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "patch", "update", "delete"]
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get", "list", "watch", "create", "patch", "update", "delete"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: webapp-controller
  namespace: shops
subjects:
  - kind: ServiceAccount
    name: webapp-controller
    namespace: shops
roleRef:
  kind: Role
  name: webapp-controller
  apiGroup: rbac.authorization.k8s.io
~~~

Ví dụ này **chưa có Deployment để chạy code controller**, cũng chưa bao quát tất cả quyền có thể cần để xử lý event, finalizer hoặc leader election. Nó cho thấy controller là một workload cần ServiceAccount/RBAC chứ không được tự cấp quyền từ CRD.

Nếu controller watch toàn cluster, Role/RoleBinding tại `shops` không đủ; có thể cần ClusterRole/ClusterRoleBinding. Hãy giới hạn quyền theo nhu cầu thay vì dùng `cluster-admin` mặc định.

### 10.2. Đọc quyền thực tế khi chẩn đoán

~~~bash
kubectl -n shops get serviceaccount webapp-controller
kubectl -n shops get role,rolebinding
kubectl auth can-i get webapps.platform.example.org \
  -n shops \
  --as=system:serviceaccount:shops:webapp-controller
kubectl auth can-i patch webapps/status \
  --api-group=platform.example.org \
  -n shops \
  --as=system:serviceaccount:shops:webapp-controller
~~~

Những lệnh `--as` có thể yêu cầu quyền impersonation; kết quả không phù hợp nếu tài khoản không được phép impersonate. Không tự kết luận controller đủ quyền chỉ từ kết quả của tài khoản quản trị đang chạy `kubectl`.

**Lưu ý:** RBAC API resource và subresource phải được viết đúng tên; quyền `patch webapps` không tự động thay cho quyền `patch webapps/status`.

### 10.3. Rủi ro khi cài Operator

Operator có thể mang quyền rất rộng vì quản lý resource liên namespace, Secret, PVC và thậm chí external cloud credentials. Trước khi cài:

1. Kiểm tra nguồn phát hành, image digest, phiên bản và lịch sử security.
2. Review RBAC, ServiceAccount, pod security và network egress.
3. Xem CRD và conversion/mutating/validating webhooks có được cài không.
4. Xác định Operator watch những namespace nào và có quản lý resource ngoài cluster không.
5. Kiểm tra backup/restore của CRD/CR và dữ liệu mà Operator sở hữu.
6. Có kế hoạch nâng cấp/rollback và loại bỏ Operator không gây orphan/mất dữ liệu.
7. Thử nghiệm trên cluster cô lập trước khi bật ở production.

Không vì một Operator “được community sử dụng nhiều” mà bỏ qua phân tích quyền và lifecycle của dữ liệu.

## 11. API version, schema evolution và tương thích

### 11.1. Served version và storage version

Một CRD có thể khai báo nhiều version:

~~~yaml
versions:
  - name: v1alpha1
    served: true
    storage: false
    schema:
      openAPIV3Schema:
        type: object
        properties:
          spec:
            type: object
  - name: v1
    served: true
    storage: true
    schema:
      openAPIV3Schema:
        type: object
        properties:
          spec:
            type: object
~~~

Đoạn này **chỉ minh họa các trường version, không phải CRD hoàn chỉnh**. Một version `storage: true` được chọn để lưu trữ CR. Nhiều version có thể được phục vụ, nhưng khi dữ liệu giữa các version khác nhau về cấu trúc thì cần chiến lược conversion, migration và compatibility phù hợp. Đừng mặc định API server tự dịch những thay đổi schema nghiệp vụ phức tạp.

Ví dụ: `v1alpha1.spec.size` chuyển thành `v1.spec.replicas` có ý nghĩa chuyển đổi; nếu không có conversion logic hoặc quá trình migrate được kiểm chứng, dữ liệu có thể không được diễn giải như tác giả kỳ vọng.

### 11.2. Conversion webhook là thành phần vận hành quan trọng

Khi dùng conversion webhook:

- API server gọi webhook để chuyển đổi object giữa các version.
- Webhook phải sẵn sàng, có certificate hợp lệ và được định tuyến đúng.
- Nếu conversion webhook lỗi, thao tác đọc/ghi/list CR phiên bản khác có thể thất bại.
- Nâng cấp cluster hoặc Operator cần tính đến tuổi thọ của các version đã lưu trong storage.
- Restore etcd/CR vào cluster mới có thể phụ thuộc webhook cũ để đọc dữ liệu.

CRD có thể dùng conversion strategy không cần webhook khi schema tương thích trong phạm vi được hỗ trợ; nhưng cấu trúc khác biệt thực sự cần conversion logic hoặc migration được thiết kế, không chỉ thay tên version trong manifest.

### 11.3. Giữ API contract rõ ràng

Nên thiết kế CRD như một API công khai nội bộ:

- Có tài liệu ý nghĩa của từng field, default và giới hạn.
- Phân biệt field người dùng được chỉnh trong `spec` và field controller ghi trong `status`.
- Không tùy tiện đổi tên/ý nghĩa field sau khi có nhiều CR trong production.
- Bảo đảm schema structural hợp lệ, xác định hành vi với unknown fields.
- Có chiến lược deprecate, migrate stored versions và thử upgrade/rollback.
- Với nhiều tenant, kiểm soát namespace, quota, RBAC và khả năng một tenant tạo resource tiêu thụ nhiều tài nguyên.

Một CRD tốt không chỉ “apply được”, mà còn dễ dùng, dễ nâng cấp và không gây bất ngờ khi reconcile.

## 12. Status và khả năng quan sát controller

### 12.1. Conditions có ích hơn một boolean đơn lẻ

Một Operator có thể báo status:

~~~yaml
status:
  observedGeneration: 7
  readyReplicas: 2
  conditions:
    - type: Ready
      status: "False"
      reason: ReplicasNotReady
      message: "2/3 replicas are Ready"
      observedGeneration: 7
      lastTransitionTime: "2026-11-29T10:00:00Z"
~~~

Đây là ví dụ **một CRD khác có schema khai báo `conditions`**; CRD `WebApp` tối giản ở mục 4 mới định nghĩa `observedGeneration` và `readyReplicas`, nên phải mở rộng schema trước khi sử dụng mẫu điều kiện này. Không áp dụng một field `status.conditions` chỉ vì nó quen thuộc ở tài nguyên built-in nếu CRD không khai báo.

Thông tin nên có trong status của controller phức tạp:

- `observedGeneration` cho biết controller đã đọc version spec nào.
- `Ready` hoặc điều kiện có ý nghĩa domain thể hiện mức sẵn sàng.
- `reason` là mã ổn định để máy và người vận hành phân loại sự cố.
- `message` giải thích vấn đề (không chứa Secret).
- `lastTransitionTime` giúp xác định thời điểm thay đổi trạng thái.
- Thống kê desired/ready/updated replicas khi phù hợp.

Một CR hiện `Ready=True` nhưng `status.observedGeneration` cũ hơn `metadata.generation` có thể nghĩa là thông tin Ready chưa áp dụng cho cấu hình mới.

### 12.2. Logs, metrics, Events và health

Khi vận hành custom controller/Operator, cần quan sát:

| Tín hiệu | Câu hỏi cần trả lời |
|---|---|
| Controller Pod Ready/Restart | Process có hoạt động ổn định không? |
| Leader election/Lease | Instance nào đang chủ động reconcile, có tranh chấp leader không? |
| Reconcile success/error rate | Những CR nào gặp lỗi, retry có quá nhanh không? |
| Workqueue depth/latency | Số lượng CR tồn đọng và thời gian chờ hội tụ có tăng không? |
| Kubernetes API 403/409/429 | Thiếu RBAC, update conflict, API server throttling? |
| CR `status.conditions` | Resource đã sẵn sàng chưa; controller đã quan sát generation mới chưa? |
| Child Deployment/Pod/PVC | Controller đã tạo đúng resource chưa; resource con có Ready không? |
| External dependency | Cloud API, database, DNS, secret manager hoặc storage có lỗi không? |

Tên metrics cụ thể phụ thuộc framework/operator (ví dụ controller-runtime, client-go) và cấu hình export; không mặc định metric của hai Operator khác nhau cùng tên.

### 12.3. Theo dõi quá trình reconcile, không chỉ sự tồn tại của CR

Một CR `WebApp` có thể xuất hiện trong `kubectl get webapps` dù controller không chạy. Vì vậy muốn kết luận hệ thống khỏe phải kiểm tra cả:

1. CR có hợp lệ theo schema không?
2. Controller có quan sát thế hệ hiện tại không?
3. Tài nguyên con được tạo/cập nhật theo spec chưa?
4. Pod/Service/EndpointSlice có phục vụ được không?
5. Error rate, latency và hành vi nghiệp vụ có đạt mục tiêu không?

Một vòng reconcile thành công ở cấp API object chưa chắc đồng nghĩa ứng dụng đã khỏe; image có thể không kéo được, Secret có thể thiếu hoặc Pod có thể bị scheduler chặn.

## 13. Runbook xử lý sự cố CRD/controller/Operator

### 13.1. Triệu chứng: kubectl báo “no matches for kind”

Ví dụ:

~~~text
error: resource mapping not found ... no matches for kind "WebApp" in version "platform.example.org/v1alpha1"
~~~

Khả năng thường gặp:

- CRD chưa được cài.
- CRD có group/version/kind khác manifest.
- Version đang dùng có `served: false`.
- API discovery cache trên client chưa cập nhật hoặc CRD chưa Established.
- API server không phục vụ CRD do lỗi hệ thống.

Các lệnh đọc:

~~~bash
kubectl get crds
kubectl get crd webapps.platform.example.org -o yaml
kubectl api-resources --api-group=platform.example.org
kubectl get crd webapps.platform.example.org \
  -o jsonpath='{.status.conditions}{"\n"}'
~~~

Nếu CRD mới tạo chưa `Established=True`, cần xem conditions và chờ API registration hội tụ. **Đừng khắc phục bằng cách sửa trực tiếp etcd**.

### 13.2. Triệu chứng: tạo CR thành công nhưng không có Deployment

Quy trình:

1. Xác minh CR tồn tại và `spec` đúng.
2. Xác minh controller/Operator đã cài và Pod controller đang Running/Ready.
3. Kiểm tra controller có watch namespace chứa CR không.
4. Xem RBAC và log lỗi `Forbidden` / `403`.
5. Xem reconcile error, queue backlog, leader election và API 429.
6. Kiểm tra controller có xác định tên resource con đúng và có lỗi admission không.
7. Xem `status.conditions`/`observedGeneration`, Deployment/Service nếu đã tạo.

Các lệnh minh họa khi controller tên `webapp-controller` ở namespace `platform-system`:

~~~bash
kubectl -n shops get webapp storefront -o yaml
kubectl -n platform-system get deployments,pods
kubectl -n platform-system logs deployment/webapp-controller --tail=100
kubectl -n shops get deployments,services -o wide
kubectl -n shops get events --sort-by=.lastTimestamp
~~~

Đây là tên ví dụ; thực tế cần thay theo cấu hình Operator. Không kết luận CRD lỗi chỉ vì controller không tạo Pod: CRD và controller là hai lớp độc lập.

### 13.3. Triệu chứng: status không đổi sau khi spec thay đổi

Kiểm tra:

- `metadata.generation` có lớn hơn `status.observedGeneration` không?
- Controller có nhận được event/watcher đúng namespace và đúng kind không?
- Có conflict `409` khi cập nhật status hoặc thiếu quyền `webapps/status` không?
- Controller đang đợi một điều kiện chưa đạt hay đang retry với backoff?
- Logic cập nhật status có bị bỏ qua khi không phát hiện child resource thay đổi không?

Nếu status cũ nhưng Deployment/Pod đã thay đổi, có thể controller chưa ghi được status; nếu cả child resource không đổi, nguyên nhân có thể nằm ở phía reconcile.

### 13.4. Triệu chứng: CR kẹt ở Terminating

Kiểm tra:

~~~bash
kubectl -n shops get webapp storefront -o yaml
kubectl -n shops describe webapp storefront
~~~

Xem `deletionTimestamp` và `metadata.finalizers`, log cleanup, external resource, quyền patch/update và kết nối hệ thống phụ thuộc. Không xóa finalizer khi chưa xác minh tác động với dữ liệu và tài nguyên ngoài cluster.

### 13.5. Triệu chứng: Operator chạy nhưng ứng dụng vẫn lỗi

Kiểm tra các thành phần mà Operator quản lý:

- Deployment/StatefulSet và Pod conditions.
- Scheduling, image, liveness/readiness, ConfigMap/Secret.
- PVC/PV binding, CSI và khả năng mount.
- Service selectors, EndpointSlice và network policy.
- Backup, replication/failover và trạng thái dữ liệu nghiệp vụ nếu Operator quản lý database.

Operator không biến lỗi Pod, DNS hay storage thành điều không thể xảy ra; nó phải báo và xử lý trong phạm vi đã thiết kế.

### 13.6. Triệu chứng: nhiều controller tranh chấp cùng resource

Nếu nhiều controller cùng sửa một Deployment hoặc field `spec.replicas`, có thể thấy status “nhảy qua lại”, `409 Conflict` hoặc update liên tục. Nguyên nhân có thể gồm:

- Owner hoặc field ownership không rõ ràng.
- GitOps áp dụng manifest con trong khi controller cũng quản lý chúng.
- HPA/VPA hoặc công cụ autoscaling và Operator cùng thay field.
- Controller không kiểm tra diff trước khi patch.

Cần xác định **nguồn chân lý của từng field** và thiết kế phối hợp: ai sở hữu Deployment, ai sở hữu replicas, ai ghi annotations, ai là người cập nhật status. Server-side apply và field management có thể giúp phát hiện/điều phối ownership nhưng không thay thế thiết kế contract.

## 14. Những sai lầm triển khai phổ biến

| Hiểu nhầm | Vì sao sai? | Cách làm đúng |
|---|---|---|
| “Cài CRD là tự chạy ứng dụng.” | CRD chỉ đăng ký API type | Cần controller/Operator với logic reconcile phù hợp |
| “CRD và custom resource là cùng một object.” | CRD định nghĩa loại, CR là instance | Phân biệt CRD cluster-scoped và CR namespaced/cluster-scoped |
| “Mọi controller đều là Operator.” | Nhiều controller chỉ đồng bộ tài nguyên đơn giản | Dùng từ Operator cho giải pháp mang kiến thức vận hành domain |
| “Operator luôn có sẵn backup và failover.” | Tính năng phụ thuộc từng Operator | Đọc API contract, tài liệu và kiểm thử thực tế |
| “Controller nhận một event rồi xử lý một lần là đủ.” | Có thể bỏ lỡ event, lỗi API hoặc drift | Reconcile dựa trên trạng thái hiện tại, retry/backoff |
| “CR có status Ready=True thì spec mới đã áp dụng.” | Status có thể phản ánh generation cũ | So sánh `observedGeneration` với `metadata.generation` |
| “CRD schema hợp lệ là Pod sẽ Ready.” | Schema không xác minh image, Secret, capacity | Kiểm tra controller/child resources và app health |
| “Cho controller cluster-admin cho nhanh.” | Quyền quá rộng, tăng blast radius | Thiết kế least privilege và phạm vi watch phù hợp |
| “Xóa CRD chỉ xóa định nghĩa, CR vẫn còn.” | Xóa CRD có thể xóa toàn bộ CR thuộc loại đó | Backup/đánh giá data trước; không xóa CRD trên production tùy tiện |
| “OwnerReference xóa mọi external resource.” | Kubernetes GC chỉ xử lý Kubernetes objects theo semantics | Dùng finalizer và cleanup ngoài cluster có kiểm soát |
| “Xóa finalizer để sửa lỗi Terminating không có rủi ro.” | Có thể bỏ qua cleanup, làm orphan/mất dữ liệu | Điều tra controller và external state trước |
| “Upgrade CRD version chỉ cần sửa v1alpha1 thành v1.” | Có storage version, conversion, migration và compatibility | Thiết kế, thử upgrade/rollback và migration |
| “Operator chạy Healthy nên database có dữ liệu đúng.” | Health controller khác integrity dữ liệu ứng dụng | Kiểm tra backup, replication, schema và giao dịch |

## 15. Bài thực hành an toàn

### 15.1. Bài lab mặc định: chỉ đọc một CRD sẵn có

Bài lab này **không yêu cầu cài Operator, tạo CRD hay thay đổi control plane**. Áp dụng nếu cluster đã có CRD do nền tảng quản lý và tài khoản được cấp quyền đọc.

Liệt kê:

~~~bash
kubectl get crds
kubectl api-resources --api-group=apiextensions.k8s.io
~~~

Chọn một CRD mà bạn có quyền xem và thay `<TEN_CRD>`:

~~~bash
kubectl get crd <TEN_CRD> -o yaml
kubectl describe crd <TEN_CRD>
~~~

Ghi lại các phần:

- `spec.group`, `spec.names.kind`, `spec.names.plural`.
- `spec.scope`: Namespaced hay Cluster.
- `spec.versions[]`: version nào `served` và `storage`.
- `spec.versions[].schema.openAPIV3Schema`: những trường `spec` quan trọng.
- `spec.versions[].subresources`: có `status` và `scale` không.
- `status.conditions` của **CRD**: có `Established=True` không.

Dùng `kubectl api-resources` để tìm resource tương ứng, rồi đọc một CR thực tế nếu được phép. **Không giả định CRD có controller**: hỏi nhóm sở hữu CRD xem ai tiêu thụ hoặc reconcile những CR đó.

### 15.2. Bài lab suy luận bằng WebApp manifest

Không cần apply YAML. Dựa vào CRD ở mục 4 và CR dưới đây:

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: WebApp
metadata:
  name: demo
  namespace: lab-extensions
spec:
  image: nginx:stable-alpine
  replicas: 2
~~~

Trả lời:

1. CRD nào cho phép API server chấp nhận `kind: WebApp`?
2. Tài nguyên `demo` có phạm vi cluster hay namespace?
3. Ai chịu trách nhiệm tạo Deployment và Service?
4. Nếu chưa chạy controller, `kubectl get webapp demo` có thể trả resource trong khi `kubectl get deployment demo` báo NotFound không?
5. Nếu sửa replicas từ 2 thành 3, field nào biểu diễn ý định và field nào biểu diễn kết quả quan sát?
6. Nếu image lỗi, API server có nhất thiết từ chối CR không?
7. Nếu xóa CR có finalizer, thành phần nào thực hiện cleanup?

Đáp án ngắn: CRD `webapps.platform.example.org`; CR thuộc `lab-extensions`; custom controller; có; `spec` và `status`; không; controller tương ứng với finalizer.

### 15.3. Thử tạo CRD chỉ trên cluster thực hành tách biệt (tùy chọn)

Nếu bạn có **cluster dùng riêng cho lab**, được quản trị đầy đủ và không có resource khác phụ thuộc `webapps.platform.example.org`, có thể lưu CRD ở mục 4 vào file `webapp-crd.yaml` và CR ở mục 15.2 vào file `webapp-demo.yaml`, rồi làm:

~~~bash
kubectl create namespace lab-extensions
kubectl apply -f webapp-crd.yaml
kubectl get crd webapps.platform.example.org
kubectl api-resources --api-group=platform.example.org
kubectl apply -f webapp-demo.yaml
kubectl -n lab-extensions get webapps -o yaml
kubectl -n lab-extensions get deployments,services
~~~

Nếu thiếu CRD permission hoặc cluster không chấp nhận schema, **dừng lại** và kiểm tra message/conditions; không tìm cách vượt quyền. Kỳ vọng khi **chưa có custom controller**: CR `WebApp/demo` được lưu và đọc qua API, nhưng **không tự có Deployment/Service do CRD tạo**. Cluster có thể có resource unrelated trùng tên; không dùng riêng tên `demo` để xác định resource có phải do controller tạo.

**Quan trọng:** cài CRD là hành động cluster-wide. Chỉ làm trên cluster riêng, không dùng production, staging dùng chung hoặc cluster do nhà cung cấp quản lý khi không được phép.

Dọn dẹp sau lab nếu chắc chắn CRD và tất cả CR thuộc nó chỉ được tạo riêng cho bài:

~~~bash
kubectl -n lab-extensions delete webapp demo
kubectl delete namespace lab-extensions
kubectl delete crd webapps.platform.example.org
~~~

Lệnh xóa CRD **có thể xóa mọi custom resource thuộc kind đó trên cluster**. Không dùng lệnh dọn dẹp này nếu bạn không sở hữu toàn bộ CRD và các instance; dừng và nhờ administrator kiểm tra. Trong cluster thử nghiệm chỉ dùng một lần, hủy toàn bộ cluster lab theo quy trình nền tảng còn an toàn hơn việc chạy script xóa không kiểm soát.

### 15.4. Tiêu chí hoàn thành

- Bạn có thể chỉ vào CRD và nêu được group/kind/versions/scope/schema.
- Bạn phân biệt CRD definition với custom resource instance.
- Bạn giải thích được vì sao một CR có thể tồn tại mà không tạo workload.
- Bạn mô tả được reconcile loop và cách controller biểu diễn trạng thái.
- Bạn biết Operator bổ sung logic vận hành domain ra sao và cần kiểm tra những nguy cơ nào khi cài đặt.
- Bạn không thay đổi CRD/Operator của cluster dùng chung chỉ để thử nghiệm.

## 16. Khi nào nên tạo CRD, controller hay Operator?

| Nhu cầu | Lựa chọn nên cân nhắc | Vì sao |
|---|---|---|
| Khai báo một object nghiệp vụ mới và lưu/truy vấn qua Kubernetes API | CRD + CR | Có API type, schema, validation, RBAC và watch |
| Chỉ cần điều khiển dựa trên Namespace, Pod hoặc Deployment có sẵn | Custom controller trên built-in resources | Không cần thêm loại resource mới |
| CR mới phải tự sinh Deployment/Service | CRD + custom controller | API definition không tự tạo tài nguyên con |
| Tự động vận hành database, message broker hoặc hệ thống stateful phức tạp | Operator có logic domain/CRD phù hợp | Cần xử lý backup, upgrade, failover, phục hồi |
| Chỉ muốn kiểm tra/chỉnh request lúc được tạo hoặc cập nhật | Validating/Mutating admission webhook, CEL policy phù hợp | Admission khác với reconcile liên tục |
| Chỉ muốn chuẩn hóa manifest và triển khai release có cấu hình | Helm/Kustomize/GitOps có thể đã đủ | Không cần viết controller nếu không có nhu cầu liên tục reconcile domain riêng |
| Cần API behavior phức tạp hơn khả năng CRD | Xem xét API aggregation | Cần extension API server và vận hành riêng |

**Không phải lúc nào “Operator hóa” cũng là phương án tốt nhất.** Một chart Helm, Deployment và quy trình CI/CD có thể đủ cho ứng dụng stateless đơn giản. CRD/controller/Operator mang thêm chi phí API lifecycle, RBAC, controller reliability, version conversion và backup.

## 17. Checklist thiết kế và vận hành

### A. Thiết kế API

- [ ] Tên group/plural/kind rõ ràng, không xung đột.
- [ ] Chọn `Namespaced` hay `Cluster` theo ranh giới sở hữu và multi-tenancy.
- [ ] OpenAPI schema có types, required fields, giới hạn và tài liệu hành vi.
- [ ] Phân biệt `spec` với `status`, có `observedGeneration` khi hữu ích.
- [ ] Đã thiết kế versioning, migration và conversion strategy.
- [ ] Có chính sách backup CRD/CR và external dependencies.

### B. Thiết kế reconcile

- [ ] Reconcile idempotent, level-triggered, xử lý retry/backoff.
- [ ] Watch cả parent và các child resources phù hợp.
- [ ] Không tạo object trùng khi API timeout hoặc controller restart.
- [ ] Ownership và field management rõ ràng với GitOps/HPA/những controller khác.
- [ ] Finalizer và ownerReference tuân phạm vi namespace và chính sách dữ liệu.
- [ ] Status phản ánh lỗi domain, readiness và generation đã quan sát.
- [ ] Có giới hạn tải API, queue metrics, logs và health.

### C. Vận hành Operator

- [ ] ServiceAccount/RBAC đúng phạm vi, không dùng cluster-admin vô cớ.
- [ ] Biết Operator quản lý Secret/PVC/database hoặc cloud resource nào.
- [ ] Có nâng cấp/rollback và compat matrix cho CRD, Operator, Kubernetes.
- [ ] Có DR plan cho CRD/CR và **dữ liệu ứng dụng** do Operator quản lý.
- [ ] Đã kiểm thử failover, finalizer cleanup và tình huống controller ngừng chạy.
- [ ] Đã thử trên môi trường tách biệt trước production.

## 18. Câu hỏi tự kiểm tra

**Tình huống A:** CRD `WebApp` đã `Established=True`. Người dùng tạo `WebApp/demo` thành công, nhưng không có Deployment nào xuất hiện.

**Trả lời:** CRD chỉ cho API server biết cách lưu/kiểm tra resource. Cần một controller thực sự watch `WebApp` và tạo Deployment.

**Tình huống B:** Một controller chỉ quan sát Namespace có label `department=analytics` để bảo đảm ResourceQuota.

**Trả lời:** Có thể viết custom controller mà không cần CRD vì input và output đều là tài nguyên built-in.

**Tình huống C:** Một hệ thống cài CRD `DatabaseCluster` và controller tự động backup, upgrade, failover PostgreSQL.

**Trả lời:** Đây là trường hợp điển hình của Operator pattern, nhưng chất lượng cần được xác minh bằng các kịch bản lỗi, tính nhất quán dữ liệu, backup/restore và RBAC.

**Tình huống D:** `metadata.generation=12` nhưng `status.observedGeneration=10` và `Ready=True`.

**Trả lời:** Trạng thái Ready có thể đang phản ánh cấu hình cũ; chưa được dùng nó làm bằng chứng thế hệ 12 đã hội tụ.

**Tình huống E:** CR bị xóa nhưng kẹt ở `Terminating`, có finalizer của Operator.

**Trả lời:** Kiểm tra controller cleanup, quyền và external dependencies. Không gỡ finalizer một cách mù quáng vì có thể orphan tài nguyên hoặc gây mất dữ liệu.

**Tình huống F:** Operator được cấp `cluster-admin` mặc dù chỉ cần quản lý Deployment trong namespace `shops`.

**Trả lời:** Đây là quyền quá rộng. Nên thiết kế Role/RoleBinding và phạm vi watch cụ thể nếu workload/domain cho phép.

**Tình huống G:** Có CRD version `v1alpha1` và muốn chuyển sang `v1` với field đổi cấu trúc.

**Trả lời:** Cần đánh giá conversion, storage version, migration của CR đã lưu và tương thích controller/client; không chỉ đổi `apiVersion` trong YAML.

**Tình huống H:** Hai controller cùng liên tục sửa `Deployment.spec.replicas` và HPA cũng hoạt động.

**Trả lời:** Có xung đột ownership. Phải quy định nguồn chân lý cho replicas và cơ chế phối hợp field/scale; không tăng tốc reconcile để “thắng” controller khác.

## 19. Ghi nhớ

1. **CRD định nghĩa API type; CR là đối tượng cụ thể.** Tạo một CRD không tạo sẵn logic điều khiển ứng dụng.
2. **Custom controller thực thi reconcile**: quan sát, tính desired state, cập nhật resource, theo dõi observed state rồi retry an toàn.
3. **Operator là pattern vận hành** dùng một hoặc nhiều controller để tự động hóa kiến thức domain; thường dùng CRD nhưng không phải một Kubernetes kind đặc biệt.
4. **Spec và status có trách nhiệm khác nhau.** Spec do người dùng khai báo, status do controller cập nhật theo trạng thái quan sát; kiểm tra `observedGeneration`.
5. **Idempotency, RBAC, ownerReference và finalizer** quyết định độ an toàn của hệ thống mở rộng khi retry, xóa và khôi phục.
6. **Versioning và conversion phải được thiết kế sớm.** CRD/CR là API contract có thể tồn tại qua nhiều lần nâng cấp cluster và Operator.
7. **Không đánh đồng khả năng tạo object với khả dụng ứng dụng.** CRD và CR có thể khỏe trong khi Pod, storage, network hoặc dữ liệu ứng dụng vẫn lỗi.
8. **Chỉ cài hoặc gỡ CRD/Operator trên cluster phù hợp và có quyền.** Thay đổi CRD ảnh hưởng mọi instance của loại tài nguyên đó.

Mô hình tư duy cuối cùng: **CRD định nghĩa “hệ thống hiểu loại tài nguyên gì” → CR nói “người dùng muốn gì” → custom controller điều phối “cần thay đổi gì” → Operator áp dụng “kiến thức vận hành nào để hệ thống an toàn suốt vòng đời”**. Phân biệt đúng bốn tầng sẽ giúp bạn lựa chọn cơ chế mở rộng Kubernetes phù hợp, chẩn đoán chính xác và vận hành workload theo trạng thái mong muốn.
