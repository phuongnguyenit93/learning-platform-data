# CustomResourceDefinition và cách bổ sung loại tài nguyên mới

## Mục tiêu

Kubernetes cung cấp các loại tài nguyên quen thuộc như `Pod`, `Deployment`, `Service`, `ConfigMap` và `HorizontalPodAutoscaler`. Tuy nhiên, nhiều hệ thống cần mô tả **khái niệm riêng của miền nghiệp vụ** — chẳng hạn một ứng dụng nội bộ đã cấu hình sẵn, một yêu cầu cấp database hay một dịch vụ theo tiêu chuẩn của tổ chức. **CustomResourceDefinition (CRD)** cho phép mở rộng Kubernetes API bằng một **loại tài nguyên mới** có tên, cấu trúc dữ liệu và phiên bản được khai báo.

Bài này thuộc chương **Mở rộng Kubernetes**, gắn với phạm vi module điều phối và vận hành an toàn Kubernetes: từ trạng thái mong muốn, RBAC, scheduling, networking và storage đến triển khai, giám sát và khắc phục sự cố workload.

Sau bài học, bạn có thể:

- Giải thích quan hệ giữa **CRD**, **Custom Resource (CR)**, **kube-apiserver**, **etcd** và **controller/operator**.
- Thiết kế `group`, `version`, `kind`, `plural`, `scope` và OpenAPI schema cho một loại tài nguyên.
- Tạo, kiểm tra, cập nhật và xóa CRD/CR trong môi trường lab được cấp quyền.
- Dùng `spec` và `status` đúng vai trò; hiểu `status subresource`, `metadata.generation` và `observedGeneration`.
- Nhận biết yêu cầu về schema validation, defaulting, RBAC, versioning/conversion và an toàn vòng đời dữ liệu.
- Phân biệt **“API đã chấp nhận resource”** với **“controller đã thực hiện trạng thái mong muốn”**.

## 1. Tại sao phải mở rộng Kubernetes API?

Giả sử nhóm nền tảng muốn người phát triển khai báo:

```yaml
apiVersion: platform.example.com/v1alpha1
kind: Widget
metadata:
  name: greeting
spec:
  message: "Xin chào Kubernetes"
  replicas: 2
```

Họ mong hệ thống đọc tài nguyên `Widget` rồi tạo Deployment/Service phù hợp với các quy tắc chuẩn của công ty. Kubernetes mặc định **không có Kind `Widget`**. Nếu gửi YAML trên khi chưa đăng ký loại tài nguyên, API server không biết phải xử lý đối tượng theo API nào.

CRD giải quyết bước đầu: đăng ký với API server rằng trong API group `platform.example.com` có Kind `Widget`, được truy cập qua một resource dạng `widgets` và có schema xác định.

**Nhưng CRD tự nó không tạo Deployment, Pod hoặc Service.** Muốn có hành vi tự động, cần một **controller/operator** theo dõi các `Widget` và đưa trạng thái thực tế về `spec` đã khai báo.

```mermaid
flowchart LR
    U["Người dùng / GitOps<br/>Widget YAML"] --> A["kube-apiserver"]
    C["CRD: định nghĩa<br/>Widget API và schema"] --> A
    A <-->|"lưu và đọc<br/>Custom Resource"| D["etcd"]
    A <-->|"watch / GET / PATCH"| O["Widget Controller"]
    O -->|"Tạo / cập nhật"| W["Deployment / Service / ConfigMap"]
    W -->|"Pod, networking, storage"| N["Kubernetes workload"]
    O -->|"Cập nhật status"| A
```

Tư duy quan trọng là **API tùy biến + reconciliation**:

- CRD khai báo *hình dạng và cách truy cập đối tượng*.
- Custom Resource là *một bản ghi cụ thể* thuộc loại đó.
- Controller có thể diễn giải bản ghi và thực thi *hành vi vận hành*.
- Etcd lưu dữ liệu đối tượng qua API server; nó không tự thực thi nghiệp vụ.

Đây là sự mở rộng mô hình **desired state** quen thuộc của Deployment sang loại tài nguyên riêng.

## 2. Phân biệt các thành phần

| Thành phần | Ví dụ | Chức năng |
| --- | --- | --- |
| **CRD** | `widgets.platform.example.com` | Định nghĩa kiểu `Widget`, versions, scope, schema, subresources |
| **Custom Resource (CR)** | `Widget/greeting` | Một đối tượng có `metadata`, `spec` và có thể có `status` |
| **Controller** | Một Pod chạy chương trình `widget-controller` | Watch `Widget`, tạo/sửa tài nguyên liên quan và cập nhật trạng thái |
| **Operator** | Controller + kiến thức vận hành chuyên biệt | Tự động hóa lifecycle của hệ thống phức tạp, chẳng hạn database |
| **Admission webhook** | Webhook kiểm tra/cấp giá trị | Tùy biến hoặc xác thực request khi đối tượng đi qua API |
| **Conversion webhook** | Chuyển `v1alpha1` sang `v1` | Hỗ trợ các hình dạng API khác nhau khi có nhiều phiên bản |
| **RBAC** | Quyền `get/list/watch/widgets` | Kiểm soát ai được đọc, tạo, cập nhật CR hoặc quản lý CRD |

Không phải mọi CRD đều cần controller; CRD có thể chỉ chứa dữ liệu khai báo cho công cụ bên ngoài đọc. Tuy nhiên, **không thể kỳ vọng hành vi tự động chỉ vì đã thêm CRD**.

Không nên nhầm `CustomResourceDefinition` với một file YAML chứa `kind: CustomResource`. Tên loại tài nguyên tùy biến là Kind do CRD chỉ định, ví dụ `kind: Widget`.

### CRD khác ConfigMap ở điểm nào?

`ConfigMap` phù hợp với cấu hình dạng key/value hoặc file cho ứng dụng. CRD thích hợp khi bạn cần **API có cấu trúc riêng**:

- Có Kind và API group riêng, quản lý bằng `kubectl get widgets`.
- Có trường bắt buộc, kiểu dữ liệu, giới hạn và validation.
- Có thể version API, cung cấp `status`, `scale`, printer columns.
- Phân quyền chi tiết cho chính loại tài nguyên qua RBAC.
- Có thể kết hợp controller, admission và hệ sinh thái Kubernetes.

Ngược lại, CRD tạo thêm trách nhiệm dài hạn về tương thích phiên bản, controller, backup, quan sát và dữ liệu. Không nên dùng CRD chỉ vì muốn có một nơi lưu vài chuỗi cấu hình đơn giản.

## 3. Cấu trúc tên và đường đi API

Một CRD được nhận diện bằng tên `<plural>.<group>`:

```text
CRD name:  widgets.platform.example.com
API group: platform.example.com
Version:   v1alpha1
Kind:      Widget
Plural:    widgets
Scope:     Namespaced
```

API server thường cung cấp tài nguyên qua đường dẫn:

```text
/apis/platform.example.com/v1alpha1/namespaces/<namespace>/widgets
/apis/platform.example.com/v1alpha1/namespaces/<namespace>/widgets/<name>
```

Bảng các trường quan trọng của CRD:

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `metadata.name` | Tên CRD theo `plural.group` | `widgets.platform.example.com` |
| `spec.group` | API group do tổ chức sở hữu | `platform.example.com` |
| `spec.names.kind` | Kind viết trong YAML của CR | `Widget` |
| `spec.names.plural` | Tên collection trong REST API | `widgets` |
| `spec.names.singular` | Dạng số ít | `widget` |
| `spec.names.shortNames` | Alias dùng với `kubectl`, nếu khai báo | `wgt` |
| `spec.scope` | Phạm vi `Namespaced` hoặc `Cluster` | `Namespaced` |
| `spec.versions[]` | Phiên bản có schema và cờ `served`/`storage` | `v1alpha1` |
| `spec.versions[].schema` | OpenAPI v3 structural schema của CR | `spec.message` kiểu string |
| `spec.versions[].subresources` | Bật `status` hoặc `scale` nếu phù hợp | `status: {}` |

Tên `platform.example.com` dùng trong bài là **miền ví dụ**, không phải API group dùng chung cho production. Khi triển khai thực tế, hãy chọn DNS subdomain mà nhóm nền tảng được phép quản lý; tránh trùng group/resource với sản phẩm/operator khác trong cluster.

`Namespaced` nghĩa là CR có namespace và có thể áp dụng các quy tắc namespace/RBAC tương ứng. `Cluster` nghĩa là CR có phạm vi toàn cluster, không có namespace. **Bản thân CRD là tài nguyên cluster-scoped** trong cả hai trường hợp.

## 4. Một CRD hoàn chỉnh: định nghĩa loại `Widget`

Ví dụ sau dùng `apiextensions.k8s.io/v1`, loại API ổn định của Kubernetes cho CRD. Lưu ý đây là **ví dụ dùng trong lab được cấp quyền**, không nên áp dụng nguyên xi lên cluster chung khi tên API group chưa được phê duyệt.

Lưu nội dung thành `widget-crd.yaml`:

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: widgets.platform.example.com
spec:
  group: platform.example.com
  scope: Namespaced
  names:
    kind: Widget
    plural: widgets
    singular: widget
    shortNames:
      - wgt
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
                - message
              properties:
                message:
                  type: string
                  minLength: 1
                replicas:
                  type: integer
                  minimum: 1
                  maximum: 5
                  default: 1
            status:
              type: object
              properties:
                observedGeneration:
                  type: integer
                  format: int64
                phase:
                  type: string
                  enum:
                    - Pending
                    - Ready
                    - Failed
      subresources:
        status: {}
      additionalPrinterColumns:
        - name: Phase
          type: string
          jsonPath: .status.phase
        - name: Replicas
          type: integer
          jsonPath: .spec.replicas
```

### 4.1. Giải thích các phần quyết định

**`apiVersion` của CRD** là `apiextensions.k8s.io/v1`; đây là API dùng để **đăng ký loại tài nguyên**. Nó khác với `apiVersion: platform.example.com/v1alpha1` của các đối tượng `Widget` được tạo sau này.

**`served: true`** cho biết API version `v1alpha1` được phục vụ qua API server. **`storage: true`** đánh dấu phiên bản lưu trữ của loại tài nguyên. Một CRD có thể khai báo nhiều version served, nhưng chỉ có **một phiên bản storage** được chọn tại một thời điểm.

**`openAPIV3Schema`** định nghĩa dạng dữ liệu: `spec.message` phải là chuỗi không rỗng, `spec.replicas` là số nguyên từ 1 đến 5 và có default bằng 1. Giá trị được kiểm tra khi API nhận yêu cầu; cụ thể về defaulting và trường không khai báo có thể phụ thuộc quá trình xử lý và cách các object cũ được lưu.

**`subresources.status: {}`** cho phép sử dụng đường API `/status` độc lập với cập nhật `spec`. Đây là mẫu quan trọng khi controller muốn ghi trạng thái mà không chạm vào mong muốn của người dùng.

**`additionalPrinterColumns`** ảnh hưởng kết quả `kubectl get widgets`. Nó **không thay thế schema** và không tạo điều kiện `phase` tự động.

### 4.2. Structural schema và xử lý trường không biết

`apiextensions.k8s.io/v1` yêu cầu schema có tính **structural** cho các version. Việc khai báo `type` rõ ràng trên các object và trường con giúp API server validation/pruning an toàn.

Ví dụ người dùng gửi CR có trường:

```yaml
spec:
  message: hello
  replcias: 2
```

Trường `replcias` bị gõ sai. Tùy chế độ kiểm tra request phía client/server và schema, nó có thể bị báo lỗi strict validation hoặc bị **prune** nếu là trường không được khai báo. Kết quả là `spec.replicas` có thể nhận default 1 thay vì giá trị người dùng nghĩ đã gửi.

Không dùng “cứ cho phép mọi trường” để né việc thiết kế schema. Khi thực sự cần giữ cấu trúc mở, Kubernetes có cơ chế `x-kubernetes-preserve-unknown-fields` ở phạm vi phù hợp, nhưng nó làm giảm khả năng validation và cần được đánh giá riêng.

## 5. Tạo Custom Resource sau khi đăng ký CRD

Khi CRD được cài và condition `Established=True`, API server có thể nhận đối tượng có `kind: Widget`.

Ví dụ CR, lưu thành `widget.yaml`:

```yaml
apiVersion: platform.example.com/v1alpha1
kind: Widget
metadata:
  name: greeting
  namespace: crd-lab
spec:
  message: "Hello from a custom resource"
  replicas: 2
```

Mối quan hệ có thể hình dung:

```mermaid
flowchart TD
    D["CRD<br/>widgets.platform.example.com"] --> K["Đăng ký Kind Widget<br/>group/version/scope/schema"]
    K --> A["API server nhận Widget/greeting"]
    A --> S["Validate/default và lưu CR"]
    S --> O{"Có controller Widget?"}
    O -- "Không" --> X["CR tồn tại trong API;<br/>không tự sinh Deployment"]
    O -- "Có" --> R["Controller đọc spec,<br/>tạo/sửa workload và ghi status"]
```

Sau khi tạo `Widget/greeting`, Kubernetes có thể lưu và trả về `spec`, `metadata`; **`status` có thể vẫn rỗng** nếu chưa có controller hoặc công cụ được phân quyền cập nhật. Điều này hoàn toàn bình thường.

### 5.1. Vì sao một Custom Resource không tự chạy gì?

Đối tượng `Widget` chỉ mô tả:

- `spec.message` và `spec.replicas` là dữ liệu mong muốn.
- `metadata` là định danh, labels, annotations và trường hệ thống.
- `status` là nơi controller có thể báo tiến độ xử lý.

Không có cơ chế Kubernetes tích hợp nào hiểu rằng `Widget.spec.replicas=2` phải tạo đúng hai Pod. Chính **controller của Widget** cần định nghĩa ý nghĩa “hai replica”, cách tạo Deployment, cách xử lý lỗi và cách cập nhật trạng thái.

Nếu chưa cài controller, `kubectl get widget greeting` thành công **chỉ chứng minh phần API registration/storage hoạt động**, không chứng minh nghiệp vụ đã được thực thi.

## 6. Mô hình reconcile khi xây controller/operator

Controller quan sát Custom Resource và các tài nguyên liên quan, rồi liên tục điều chỉnh trạng thái hiện tại để đạt `spec` mong muốn:

```mermaid
flowchart TD
    A["Widget được tạo / cập nhật"] --> Q["Watch / workqueue"]
    Q --> B["Reconcile Widget"]
    B --> C{"Widget còn tồn tại?"}
    C -- "Không" --> Z["Dọn tài nguyên theo ownerRef<br/>hoặc quy trình cleanup"]
    C -- "Có" --> D["Đọc spec + trạng thái workload"]
    D --> E["Create/Patch Deployment hoặc Service<br/>theo trạng thái mong muốn"]
    E --> F["Quan sát Pod / workload Ready"]
    F --> G["Cập nhật Widget /status<br/>conditions, observedGeneration"]
    G --> H{"Đã hội tụ?"}
    H -- "Chưa" --> Q
    H -- "Rồi" --> I["Chờ event tiếp theo;<br/>tiếp tục xử lý thay đổi"]
```

Pseudo-code minh họa (không phải controller có thể chạy ngay):

```text
reconcile(widgetName, namespace):
    widget = GET Widget
    if widget không tồn tại:
        return

    if widget đang được xóa và có finalizer:
        kiểm tra và dọn tài nguyên bên ngoài theo quy trình an toàn
        chỉ gỡ finalizer sau khi cleanup thành công
        return

    desired = widget.spec
    actual = GET workload liên quan

    CREATE hoặc PATCH workload để phản ánh desired
    quan sát trạng thái workload, retry khi lỗi tạm thời
    UPDATE Widget/status:
        observedGeneration = widget.metadata.generation
        phase = Pending/Ready/Failed theo kết quả thật
```

Các yêu cầu quan trọng khi thiết kế controller:

| Thuộc tính | Tại sao cần |
| --- | --- |
| **Idempotent reconcile** | Event/watch có thể lặp; chạy lại không nên tạo nhiều resource trùng lặp |
| **Không dựa vào một event duy nhất** | Watch có thể reconnect, cache cập nhật trễ; luôn đọc lại trạng thái cần thiết |
| **Retry/backoff** | API 429, lỗi mạng, webhook hoặc dependency có thể tạm thời thất bại |
| **Chỉ ghi trạng thái đã quan sát** | Không đánh dấu `Ready` khi workload chưa Ready hoặc dependency chưa kiểm tra |
| **Owner reference / finalizer** | Quản lý vòng đời tài nguyên phụ thuộc và cleanup an toàn |
| **RBAC tối thiểu** | Controller chỉ cần quyền trên CR và các loại workload mà nó quản lý |
| **Metrics/log/events** | Theo dõi reconcile latency, queue depth, error rate, trạng thái triển khai |
| **Concurrency và leader election** | Tránh cập nhật xung đột khi có nhiều replica controller |

Một controller thực tế thường dùng thư viện Kubernetes như `client-go` hoặc `controller-runtime`, nhưng CRD **không buộc** phải dùng một framework hoặc ngôn ngữ cụ thể.

### 6.1. Vai trò của `metadata.generation` và `status.observedGeneration`

Khi `spec` của CR thay đổi, `metadata.generation` thường tăng. Controller có thể đặt `status.observedGeneration` bằng generation **đã xử lý**.

Ví dụ:

```yaml
metadata:
  generation: 3
spec:
  replicas: 3
status:
  observedGeneration: 2
  phase: Pending
```

Ở đây, API chứa spec thế hệ 3, nhưng controller mới báo đã xử lý thế hệ 2. Điều đó gợi ý trạng thái chưa phản ánh yêu cầu mới. **`observedGeneration` không tự xuất hiện** chỉ nhờ CRD định nghĩa schema; controller phải cập nhật đúng.

Nên thiết kế `status.conditions` (với type, status, reason, message và observedGeneration tùy nhu cầu) để hiển thị lý do chưa sẵn sàng, thay vì chỉ một chuỗi `phase`. Các công cụ chờ như `kubectl wait` sẽ hữu ích khi controller thật sự viết conditions tương ứng.

### 6.2. Status subresource ngăn ghi đè spec như thế nào?

Khi bật `subresources.status`:

- Cập nhật đối tượng CR thông thường chủ yếu thay đổi spec/metadata; cập nhật status được quản lý qua đường `/status`.
- Controller có thể PATCH/UPDATE `widgets/status` để cập nhật trạng thái riêng.
- RBAC có thể cấp quyền `update`/`patch` trên `widgets/status` mà không cấp quyền sửa `spec`.

Ví dụ Role cho controller (rút gọn):

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: widget-controller
  namespace: crd-lab
rules:
  - apiGroups: ["platform.example.com"]
    resources: ["widgets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["platform.example.com"]
    resources: ["widgets/status"]
    verbs: ["get", "patch", "update"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "patch", "update"]
```

Đây là phần **Role**, chưa phải RoleBinding hoặc một controller hoàn chỉnh. Trong môi trường thật, gán Role cho ServiceAccount cụ thể bằng RoleBinding, thu hẹp tài nguyên/quyền khi có thể và thiết kế quyền bổ sung nếu controller còn quản lý Service, ConfigMap hay tài nguyên khác.

## 7. RBAC và bảo vệ API tùy biến

Quản trị CRD và thao tác CR là hai lớp phân quyền khác nhau.

**Cài hoặc sửa CRD:** tác động tới schema/API của **toàn cluster**, nên thường cần quyền cluster-admin hoặc quyền `customresourcedefinitions.apiextensions.k8s.io` được cấp tường minh.

**Tạo hoặc đọc CR:** đối tượng của CRD `Namespaced` có thể được kiểm soát qua Role/RoleBinding trong namespace, ví dụ resource `widgets` và API group `platform.example.com`.

Kiểm tra quyền trước khi lab:

```bash
kubectl auth can-i create customresourcedefinitions.apiextensions.k8s.io
kubectl auth can-i create widgets.platform.example.com -n crd-lab
kubectl auth can-i list widgets.platform.example.com -n crd-lab
```

Trước khi CRD được tạo, phép kiểm tra đối với `widgets` có thể không cho kết quả hữu ích do resource chưa được API discovery nhận biết; xem lại sau khi CRD Established.

Ví dụ Role **chỉ đọc CR**:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: widget-reader
  namespace: crd-lab
rules:
  - apiGroups: ["platform.example.com"]
    resources: ["widgets"]
    verbs: ["get", "list", "watch"]
```

Người dùng có quyền `get/list/watch` trên CR **không tự động có quyền** chỉnh CRD hoặc sửa `/status`. Controller cũng phải có các quyền API cụ thể để tạo hoặc cập nhật các tài nguyên mà nó quản lý.

**Rủi ro bảo mật:** Custom Resource có thể chứa dữ liệu cấu hình nhạy cảm. RBAC, admission và chính sách mã hóa/bảo vệ dữ liệu etcd cần được đánh giá. Không dùng CR như nơi lưu plaintext password/token nếu ứng dụng có thể tham chiếu Secret hoặc hệ thống quản lý bí mật phù hợp.

## 8. Validation, defaulting và các kiểu mở rộng

### 8.1. OpenAPI validation

Ở CRD `Widget` ví dụ, `spec.message` là bắt buộc và `spec.replicas` phải trong khoảng 1–5. Một request sau sẽ không hợp lệ:

```yaml
apiVersion: platform.example.com/v1alpha1
kind: Widget
metadata:
  name: invalid
  namespace: crd-lab
spec:
  message: ""
  replicas: 9
```

Kube-apiserver có thể từ chối request do `minLength: 1` và `maximum: 5`; lỗi thường nêu rõ đường dẫn trường vi phạm. Đây là **validation ở biên API**, không cần controller tự viết kiểm tra mọi trường căn bản.

Tuy vậy, validation CRD không tự kiểm tra được mọi điều kiện vận hành. Ví dụ “đã có đủ CPU để chạy replicas” hay “database bên ngoài truy cập được” là kiểm tra phụ thuộc trạng thái bên ngoài và thường thuộc controller/admission chuyên biệt.

### 8.2. Defaulting

Với schema `replicas.default: 1`, CR không khai báo `replicas` có thể được hệ thống áp default khi request được xử lý. Nên coi default là một phần của **API contract**, kiểm thử hành vi khi đọc/ghi và khi cập nhật schema.

Nếu sau này đổi default từ 1 thành 3, không nên giả định mọi đối tượng đã lưu sẽ được viết lại thành `replicas: 3`. Giá trị mặc định hiển thị hoặc được áp qua API không nhất thiết là quá trình migration dữ liệu lưu trữ.

### 8.3. CEL và admission webhook

Ngoài OpenAPI type/range validation, CRD trên các phiên bản Kubernetes hỗ trợ có thể dùng **CEL validation rules** qua `x-kubernetes-validations` để biểu đạt điều kiện giữa các trường hoặc điều kiện động trong phạm vi CEL cung cấp.

Khi cần quyết định dựa trên dữ liệu bên ngoài hoặc mutation phức tạp, có thể triển khai admission webhook. Nhưng webhook mang thêm độ trễ và điểm lỗi trên đường API request. Cần quan sát latency, timeout, TLS, fail-open/fail-closed policy và HA của chính webhook.

Không chọn webhook chỉ để làm những việc OpenAPI schema có thể biểu đạt đơn giản; schema có thể dễ vận hành và ít phụ thuộc hơn.

### 8.4. Printer columns và scale subresource

**Printer columns** giúp `kubectl get` hiển thị thông tin quan trọng của CR như `.spec.replicas` hoặc `.status.phase`.

**Scale subresource** là tính năng *tùy chọn* nếu CR đại diện cho workload có số replica và controller hiểu cách scale. CRD có thể ánh xạ các trường của CR sang API `/scale`. Điều này hữu ích để tích hợp công cụ như HPA, nhưng **khai báo `scale` không tự tạo Pod hoặc tự cài HPA/controller**.

Để hỗ trợ scale đúng, controller phải diễn giải số replicas, cập nhật status phù hợp và bảo đảm tính nhất quán giữa CR, workload và lượng replica thực tế. Không bật `scale` trong CRD demo vì bài lab không có controller.

## 9. Versioning: khi API tùy biến cần tiến hóa

Tên `v1alpha1`, `v1beta1`, `v1` là một phần của hợp đồng API của CRD. Khi thay đổi schema, cần xác định:

- Phiên bản nào được **served** để client có thể GET/CREATE/UPDATE?
- Phiên bản nào là **storage** để dữ liệu được lưu?
- Dữ liệu cũ có chuyển đổi được sang shape mới không?
- Có client/operator/GitOps manifest nào vẫn dùng version cũ?
- Khi đổi storage version, đã có kế hoạch xử lý những object còn lưu dưới dạng cũ chưa?

Ví dụ khai báo đa phiên bản rút gọn (không phải CRD đầy đủ):

```yaml
spec:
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
              properties:
                message:
                  type: string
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
                message:
                  type: string
```

Đoạn trên **chỉ minh họa cờ version**; khi cập nhật CRD thực tế, phải bảo đảm toàn bộ metadata/`names`/schema/`conversion` đáp ứng yêu cầu API và không làm hỏng object đang tồn tại.

### 9.1. Conversion strategy

Khi có nhiều API versions, Kubernetes phải có cách chuyển request/response qua các version. Các trường hợp thường gặp:

| Cách chuyển | Phù hợp khi |
| --- | --- |
| `conversion.strategy: None` | Các version có cấu trúc dữ liệu tương thích; conversion chủ yếu thay đổi `apiVersion` và không biến đổi ý nghĩa field |
| `conversion.strategy: Webhook` | Version mới/old có hình dạng khác nhau; cần logic chuyển đổi dữ liệu có chủ đích |

Đừng dùng `None` khi đổi tên field hoặc ý nghĩa dữ liệu không tương thích rồi kỳ vọng Kubernetes tự chuyển schema phức tạp. Conversion webhook cũng phải được triển khai HA, bảo vệ TLS và kiểm thử round-trip; webhook lỗi có thể làm request đọc/ghi CR thất bại.

### 9.2. Storage version và migration

Chuyển cờ `storage: true` sang version mới **không có nghĩa** toàn bộ CR đã tồn tại trong etcd tự động được viết lại sang format mới ngay lập tức. Việc quản lý `status.storedVersions` của CRD, conversion và migration cần kế hoạch riêng, kiểm thử và backup.

Không sửa thủ công `storedVersions` để “sạch dữ liệu” nếu chưa biết tất cả object cũ đã được chuyển đổi an toàn. Không xóa version đang được client dùng khi chưa hoàn thành giai đoạn tương thích.

### 9.3. Quy tắc tương thích thực tế

1. Ưu tiên thay đổi tương thích ngược nếu có thể.
2. Thêm trường tùy chọn có default/documentation rõ ràng trước khi bắt buộc hóa.
3. Không đổi ý nghĩa trường cũ trong cùng API version theo cách client không dự đoán được.
4. Kiểm tra schema validation, conversion round-trip và logic reconcile cho cả object cũ lẫn mới.
5. Theo dõi clients, manifests GitOps, controller versions và trạng thái storage.
6. Có kế hoạch rollback: CRD/controller không giống một Deployment có thể tùy ý rollback image là xong.

## 10. Vòng đời CRD và an toàn dữ liệu

### 10.1. Cập nhật CRD có ảnh hưởng toàn cluster

CRD là API cluster-scoped. Thay schema có thể ảnh hưởng mọi namespace đang dùng loại tài nguyên đó. Validation mới chặt hơn có thể khiến việc cập nhật **CR cũ** bị từ chối, dù CR đó từng hợp lệ; controller/client có thể gặp lỗi reconcile.

Cần thử nghiệm thay đổi bằng môi trường staging, có backup và theo dõi lỗi API của resource mới.

### 10.2. Xóa CRD không giống xóa một object đơn lẻ

**Xóa CRD có thể xóa toàn bộ Custom Resources thuộc loại đó khỏi cluster**, bao gồm ở mọi namespace (đối với CRD Namespaced). Vì vậy đây là thao tác phá hủy dữ liệu và API.

Các hậu quả cần lưu ý:

- Client/controller sử dụng Kind đó sẽ không còn truy cập được API tương ứng.
- Dữ liệu CR có thể bị xóa; việc khôi phục có thể cần backup/snapshot và quy trình tương thích version.
- Controller có thể đã tạo tài nguyên khác hoặc phụ thuộc bên ngoài; xóa CRD không bảo đảm những tài nguyên đó được dọn đúng mong đợi.
- Finalizer có thể khiến một số thao tác xóa bị treo nếu controller cleanup không hoạt động; không gỡ finalizer một cách tùy tiện.

**Không dùng `kubectl delete crd ...` trên cluster production chỉ để “dọn lab”.** Bài thực hành phải dùng cluster chuyên dụng và quyền sở hữu được xác nhận.

### 10.3. Finalizer và owner reference

Nếu controller cần xóa tài nguyên bên ngoài Kubernetes, nó có thể thêm **finalizer** vào CR. Khi CR bị xóa, API server đánh dấu `deletionTimestamp`, controller thực hiện cleanup rồi mới gỡ finalizer.

`ownerReferences` phù hợp cho một số tài nguyên phụ thuộc trong Kubernetes để garbage collector dọn chúng theo quan hệ sở hữu hợp lệ. Cần tuân thủ hạn chế namespace/scope của owner references. Đối với dịch vụ bên ngoài như database cloud, owner reference không đủ; thường cần finalizer và quy trình phục hồi nếu cleanup thất bại.

Finalizer bảo vệ tính toàn vẹn nhưng cũng có thể chặn xóa vô thời hạn nếu controller hỏng. Khi xử lý sự cố, đọc nguyên nhân và hậu quả trước khi can thiệp.

## 11. Bài thực hành: đăng ký và quan sát một Kind mới

> **Phạm vi:** Chỉ chạy các lệnh tạo/xóa CRD trên cluster lab riêng được cho phép. CRD là tài nguyên **toàn cluster**; việc cài/xóa tác động ra ngoài một namespace. Trong môi trường dùng chung hoặc thiếu quyền admin, chỉ thực hiện phần **quan sát** và không cài CRD mới.

### 11.1. Kiểm tra trước khi tạo tài nguyên

```bash
kubectl config current-context
kubectl cluster-info

kubectl auth can-i create customresourcedefinitions.apiextensions.k8s.io

# Kiểm tra tránh trùng tên CRD (NotFound là kết quả mong đợi trong lab mới)
kubectl get crd widgets.platform.example.com
```

Nếu `widgets.platform.example.com` đã tồn tại, **không ghi đè** vì đó có thể là API của hệ thống khác. Hãy chọn môi trường lab biệt lập hoặc một tên được cấp quyền sở hữu, đồng thời sửa nhất quán `metadata.name`, `spec.group` và `apiVersion` của CR ví dụ.

### 11.2. Cài CRD (thao tác thay đổi cluster trong lab)

Từ file `widget-crd.yaml` đã lưu ở mục 4:

```bash
kubectl apply -f widget-crd.yaml

# Chờ API registration hoàn thành
kubectl wait --for=condition=Established \
  crd/widgets.platform.example.com --timeout=60s

kubectl get crd widgets.platform.example.com -o wide
kubectl describe crd widgets.platform.example.com
```

Nếu chưa `Established`, xem conditions:

```bash
kubectl get crd widgets.platform.example.com \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" "}{.reason}{" "}{.message}{"\n"}{end}'
```

`NamesAccepted=False` có thể liên quan xung đột tên; `Established=False` cần xem validation/API registration. Lệnh `apply` thành công **không thay thế kiểm tra condition**.

### 11.3. Xem API discovery

```bash
kubectl api-resources --api-group=platform.example.com

kubectl explain widget \
  --api-version=platform.example.com/v1alpha1

kubectl get --raw='/apis/platform.example.com/v1alpha1'
```

Dự kiến có resource `widgets`, Kind `Widget`, scope Namespaced. `kubectl explain` có thể hiển thị schema và trường như `spec.message`/`spec.replicas`. Nếu `kubectl` dùng discovery cache cũ, chờ API registration/refresh trước khi kết luận lỗi.

### 11.4. Tạo namespace và một CR hợp lệ

```bash
kubectl create namespace crd-lab

# widget.yaml ở mục 5 khai báo namespace: crd-lab
kubectl apply -f widget.yaml

kubectl get widgets -n crd-lab
kubectl get widget greeting -n crd-lab -o yaml
kubectl describe widget greeting -n crd-lab
```

Kỳ vọng thấy CR `greeting` với `spec.message` và `spec.replicas`. Cột `PHASE` có thể trống vì **không có controller nào cập nhật `status.phase`**. Việc chưa tạo Deployment/Pod là đúng với phạm vi lab.

### 11.5. Xem kiểm tra schema mà không ghi object không hợp lệ

Lưu nội dung CR `invalid` ở mục 8.1 thành `widget-invalid.yaml`. Có thể sử dụng dry-run phía server:

```bash
kubectl apply --dry-run=server -f widget-invalid.yaml
```

Dự kiến request bị từ chối do `message` rỗng và `replicas` vượt giới hạn. `--dry-run=server` kiểm tra request thông qua API server mà không lưu CR mới, nhưng **vẫn có thể kích hoạt những bước admission/validation phù hợp**; chỉ chạy trên cluster lab và xác nhận môi trường an toàn.

Thử một CR hợp lệ không khai báo `replicas` để quan sát defaulting qua dry-run, sau đó so response và object đã tạo nếu cần. Không dùng defaulting như cách tránh validation tên trường bị gõ sai.

### 11.6. Thử thay đổi spec và quan sát generation

```bash
# Cập nhật trường hợp lệ, ví dụ message mới
kubectl patch widget greeting -n crd-lab \
  --type=merge -p '{"spec":{"message":"Widget updated"}}'

kubectl get widget greeting -n crd-lab \
  -o jsonpath='{.metadata.generation}{" generation; phase="}{.status.phase}{"\n"}'
```

Dự kiến generation có thể tăng sau khi cập nhật `spec`. **Đừng kỳ vọng `observedGeneration` cập nhật**: CRD demo không triển khai controller, nên status sẽ không tự hội tụ.

### 11.7. Dọn dẹp đúng phạm vi và nhận thức hậu quả

Chỉ khi chắc chắn đây là CRD bạn vừa tạo trên cluster lab riêng:

```bash
# Xóa Custom Resource lab trước
kubectl delete widget greeting -n crd-lab

# Xóa namespace lab nếu không có dữ liệu/tài nguyên khác cần giữ
kubectl delete namespace crd-lab

# Xóa CRD CHỈ ở cluster lab riêng, sau khi xác minh quyền sở hữu
kubectl delete crd widgets.platform.example.com
```

**Thứ tự có chủ đích:** xóa CR trước, xác minh namespace không chứa tài nguyên cần giữ, rồi mới cân nhắc xóa CRD toàn cluster. Đừng chạy lệnh cuối nếu CRD đã tồn tại trước bài lab hoặc được dùng bởi workload khác.

## 12. Chẩn đoán khi CRD hoặc Custom Resource không hoạt động

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra |
| --- | --- | --- |
| `no matches for kind "Widget" in version ...` | CRD chưa cài/chưa Established, group/version/Kind sai, discovery chưa cập nhật | `kubectl get crd`, `kubectl api-resources`, `kubectl describe crd` |
| `unknown field` hoặc field biến mất | Schema không khai báo, strict validation hoặc field pruning | `openAPIV3Schema`, YAML CR, phản hồi API |
| `field is invalid` | Kiểu dữ liệu, required, enum, range hoặc CEL validation không hợp lệ | Lỗi chi tiết API, schema CRD |
| `Forbidden` khi tạo CRD | Tài khoản thiếu quyền cluster-scoped | `kubectl auth can-i create customresourcedefinitions...` |
| `Forbidden` khi tạo CR | Role/RoleBinding chưa cấp đúng group/resource/namespace | RBAC `widgets` trong `platform.example.com` |
| CR được tạo nhưng không có Pod/Service | Không có controller hoặc controller chưa xử lý | Controller Deployment, log, Role, Event |
| CR status trống | Chưa có controller/status writer hoặc chưa bật subresource đúng | CRD `subresources.status`, quyền `widgets/status`, controller |
| CR stuck Terminating | Finalizer chưa được controller hoàn tất, cleanup thất bại | `metadata.finalizers`, `deletionTimestamp`, log controller |
| Sau upgrade version, GET/UPDATE lỗi | Conversion webhook, schema/version incompatibility, storedVersions | CRD versions/conversion/conditions, webhook logs |
| API request chậm khi áp CR | Admission/conversion webhook chậm hoặc API/etcd quá tải | API latency, webhook Service/EndpointSlice, controller metrics |
| Controller tạo nhiều workload trùng lặp | Reconcile không idempotent, owner refs/định danh thiếu ổn định | Logic controller, labels, ownerReferences, events |

### Quy trình chẩn đoán ngắn

```mermaid
flowchart TD
    A["Không dùng được Custom Resource"] --> B{"CRD có tồn tại<br/>và Established?"}
    B -- "Không" --> C["Kiểm tra schema/name/<br/>quyền cài đặt CRD"]
    B -- "Có" --> D{"API group/version/kind<br/>và scope đúng?"}
    D -- "Không" --> E["Sửa YAML CR và namespace"]
    D -- "Có" --> F{"CR được API chấp nhận?"}
    F -- "Không" --> G["Kiểm tra validation, RBAC,<br/>admission/conversion webhook"]
    F -- "Có" --> H{"Có controller xử lý không?"}
    H -- "Không" --> I["CR chỉ được lưu;<br/>chưa có tự động hóa"]
    H -- "Có" --> J["Xem reconcile logs, RBAC,<br/>status conditions và workload"]
```

Mấu chốt là khoanh vùng **registration → API validation/storage → controller reconciliation → workload readiness**. Không lẫn `CR được nhận qua API` với `operator đã tạo được tài nguyên vận hành`.

## 13. Chọn CRD hay API Aggregation?

Kubernetes có hai hướng mở rộng API phổ biến:

| Tiêu chí | CRD | API Aggregation |
| --- | --- | --- |
| Đăng ký loại API mới | Tạo `CustomResourceDefinition` | Đăng ký `APIService` trỏ tới API server mở rộng |
| Lưu trữ object | Kube-apiserver xử lý và lưu qua hệ thống storage chính | API server mở rộng có thể tự xử lý/storage |
| Schema/CRUD cơ bản | Kubernetes cung cấp cho CRD | Triển khai API server tùy biến chịu trách nhiệm |
| Độ phức tạp vận hành | Thấp hơn cho object API dạng khai báo | Cao hơn; cần vận hành API server riêng |
| Logic request/response phức tạp | Có thể cần controller, webhook và các giới hạn CRD API | Có quyền kiểm soát hành vi API sâu hơn |

Phần lớn use case khai báo một loại tài nguyên cấu trúc mới phù hợp với **CRD + controller**. API Aggregation hữu ích khi cần triển khai API server chuyên biệt với hành vi mà CRD không biểu đạt phù hợp. Cả hai đều đòi hỏi quan sát, phân quyền và kế hoạch tương thích phiên bản.

## 14. Checklist thiết kế một CRD sẵn sàng vận hành

| Câu hỏi | Tiêu chí chấp nhận |
| --- | --- |
| API group/tên có thuộc quyền quản lý? | Không xung đột, naming thống nhất |
| Scope đúng? | Namespaced hoặc Cluster phù hợp ranh giới sở hữu |
| Schema đủ chặt? | Types, required, range, enum, default và unknown field policy rõ ràng |
| `spec` và `status` tách biệt? | `status` do controller ghi, phản ánh trạng thái thực |
| Có cần controller không? | Nếu có, reconcile idempotent, retry, owner refs/finalizer an toàn |
| Phân quyền hợp lý? | Cấp RBAC tối thiểu cho CR, `/status` và workload liên quan |
| Có phụ thuộc webhook không? | HA, TLS, timeout, failure behavior và metrics được kiểm tra |
| Có chiến lược API versions? | Served/storage/conversion/migration/backward compatibility |
| Có an toàn dữ liệu? | Backup CR và phụ thuộc, không lưu secrets sai chỗ |
| Có giám sát không? | CRD Established, controller health, queue/retries, status conditions |
| Xóa/rollback như thế nào? | Biết hậu quả khi xóa CRD, finalizer, CR và dữ liệu ngoài cluster |
| Đã thử trên staging? | Apply/validation/upgrade/downgrade/cleanup được kiểm tra |

Một CRD tốt phải là một **hợp đồng API ổn định, có thể quan sát và vận hành**, không chỉ là YAML mà `kubectl apply` chấp nhận. Khi thiết kế cùng controller theo desired state, CRD giúp Kubernetes quản lý được khái niệm riêng của tổ chức nhưng cũng đưa trách nhiệm schema/versioning và an toàn dữ liệu vào vòng đời cluster.

### Tài liệu Kubernetes chính thức

- [Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/)
- [CustomResourceDefinition — Extend the Kubernetes API](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definitions/)
- [Versions in CustomResourceDefinitions](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definition-versioning/)
- [Extend the Kubernetes API with API Aggregation](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/apiserver-aggregation/)
- [Kubernetes Controllers](https://kubernetes.io/docs/concepts/architecture/controller/)
- [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/)
