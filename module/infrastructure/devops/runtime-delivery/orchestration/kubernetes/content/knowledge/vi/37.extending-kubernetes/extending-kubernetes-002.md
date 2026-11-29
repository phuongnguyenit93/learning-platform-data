# Schema, validation, phiên bản cùng chuyển đổi custom resource

Kubernetes cung cấp nhiều tài nguyên sẵn có như Pod, Deployment, Service, PersistentVolumeClaim và HorizontalPodAutoscaler. Nhưng một nền tảng nội bộ đôi khi cần khai báo một đối tượng nghiệp vụ cao hơn, chẳng hạn **Widget** mô tả image, số replica và chiến lược triển khai. **CustomResourceDefinition (CRD)** giúp mở rộng Kubernetes API bằng loại đối tượng mới; **custom resource (CR)** là một instance của loại đó, còn **controller/operator** (nếu có) đọc CR và điều phối các tài nguyên thực tế để đạt **trạng thái mong muốn**.

Vấn đề bắt đầu khi API mở rộng được sử dụng rộng rãi: làm thế nào ngăn cấu hình sai bằng **schema và validation**, thêm trường mới mà không phá client cũ, lưu một **storage version** trong etcd nhưng phục vụ nhiều **served versions**, và chuyển đổi đối tượng khi tên trường thay đổi? Thiết kế sai có thể làm field bị xóa do pruning, một operator nhận dữ liệu không đúng ý nghĩa, hoặc conversion webhook lỗi khiến cả thao tác đọc/sửa CR bị gián đoạn.

Bài thuộc chương **Mở rộng Kubernetes** của module điều phối và vận hành Kubernetes. Mục tiêu là thiết kế API mở rộng **rõ hợp đồng, có kiểm chứng và nâng cấp an toàn**, phù hợp với mô hình RBAC, admission, monitoring, rollout và xử lý sự cố mà một nền tảng Kubernetes thực tế cần.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **CRD**, **CR**, **schema**, **admission validation**, **conversion webhook** và **operator/controller**.
2. Tạo CRD `apiextensions.k8s.io/v1` có OpenAPI v3 schema, enum, required, default, giới hạn kiểu và `status` subresource.
3. Giải thích **structural schema**, pruning, field validation, schema cho map/list và ảnh hưởng đến Server-Side Apply.
4. Dùng **CEL validation** cho ràng buộc liên trường khi phiên bản cluster hỗ trợ.
5. Đọc đúng ý nghĩa `spec.versions[].served`, `storage`, `spec.conversion.strategy` và `status.storedVersions`.
6. Phân biệt conversion `None` với `Webhook`, hiểu các yêu cầu của `ConversionReview`, TLS và khả dụng backend.
7. Lập kế hoạch phát hành API version mới, di chuyển đối tượng đã lưu, loại bỏ version cũ và rollback có kiểm soát.
8. Khoanh vùng sự cố API do lỗi schema, conversion, quyền RBAC hoặc operator, tránh đánh đồng mọi CRD lỗi với lỗi scheduler.

## 2. Bức tranh tổng thể: CRD không tự vận hành workload

CRD đăng ký một **loại tài nguyên và đường API mới** trong Kubernetes API Server. Khi CRD `widgets.apps.training.example.com` được thiết lập, client có thể tạo tài nguyên:

```yaml
apiVersion: apps.training.example.com/v1
kind: Widget
metadata:
  name: store-front
  namespace: demo
spec:
  image: nginx:1.27
  replicas: 3
  mode: Rolling
```

Đối tượng Widget này **không tự sinh Deployment**. Phải có một controller/operator theo dõi Widget và tạo/cập nhật Deployment, Service hoặc các thành phần khác tương ứng. Controller thực hiện vòng reconcile, rồi ghi `status` phản ánh tiến độ, lỗi và generation đã quan sát.

```mermaid
flowchart TD
    User["GitOps / kubectl / API client"] --> API["kube-apiserver"]
    CRD["CRD: group, versions,<br/>OpenAPI schema"] --> API
    API --> Check["Schema/defaulting/validation<br/>+ admission nếu có"]
    Check --> Convert["Conversion nếu API version<br/>khác storage version"]
    Convert --> Etcd["etcd lưu CR<br/>ở storage version"]
    Etcd -.->|"watch/list qua API"| Operator["Widget controller/operator"]
    Operator --> Workload["Deployment / Service / Pod<br/>desired state"]
    Workload --> Status["Trạng thái workload"]
    Status -->|"update widgets/status"| API
```

Sơ đồ trên giản lược đường xử lý API: việc default, pruning, admission và conversion còn phụ thuộc thao tác và phiên bản. Mục đích là nhận diện **trách nhiệm từng thành phần**.

| Thành phần | Chịu trách nhiệm | Không tự làm |
|---|---|---|
 **CRD** | Đăng ký API group, kind, scope, version, schema, conversion và subresources | Không tạo workload chỉ vì CR tồn tại |
 **CR** | Chứa cấu hình mong muốn của một instance, ví dụ `spec.replicas` | Không tự chạy reconcile |
 **OpenAPI schema** | Kiểm tra cấu trúc, kiểu, giới hạn và nhiều quy tắc hợp lệ | Không thay kiểm tra quyền RBAC hay nghiệp vụ bên ngoài |
 **CEL validation** | Quy tắc logic khai báo trên giá trị của CR | Không dùng để gọi HTTP hay đọc trạng thái hệ thống ngoài |
 **Conversion webhook** | Chuyển biểu diễn của cùng một CR giữa các API versions | Không nên dùng làm policy deny/authorization |
 **Admission webhook** | Có thể mutate/validate request theo policy ở thời điểm admission | Không thay thế version conversion |
 **Controller/operator** | Biến CR thành trạng thái tài nguyên thực tế, ghi status | Không đảm bảo API contract đúng nếu CRD/schema thiết kế sai |

## 3. Cấu trúc của CustomResourceDefinition

Tên CRD theo quy tắc **`<plural>.<group>`**, ví dụ `widgets.apps.training.example.com`. Trong ví dụ:

- **Group:** `apps.training.example.com`, phân biệt với API group Kubernetes tích hợp `apps`.
- **Kind:** `Widget`, được khai báo trong manifest custom resource.
- **Plural:** `widgets`, dùng trong URL REST và lệnh `kubectl get widgets`.
- **Scope:** `Namespaced`; một Widget thuộc một namespace. `Cluster` là lựa chọn khác nếu đối tượng không gắn namespace.
- **Version:** `v1`, dùng trong `apiVersion: apps.training.example.com/v1`.
- **Schema:** định nghĩa phần `spec`, `status` và các ràng buộc.
- **Subresources:** `status` cho phép controller cập nhật trạng thái qua đường API tách biệt.

API resource thường có dạng:

```text
GET  /apis/apps.training.example.com/v1/namespaces/demo/widgets
GET  /apis/apps.training.example.com/v1/namespaces/demo/widgets/store-front
POST /apis/apps.training.example.com/v1/namespaces/demo/widgets
PUT  /apis/apps.training.example.com/v1/namespaces/demo/widgets/store-front
```

Không tạo CRD trong production chỉ để thử. CRD là **cluster-scoped resource**, ảnh hưởng API discovery và có thể phục vụ người dùng ở nhiều namespace. Chỉ thao tác trong cluster thử nghiệm đã được cấp quyền.

## 4. Ví dụ CRD đầy đủ với OpenAPI v3 validation

Giả sử tổ chức muốn một Widget khai báo image, replicas và mode, đồng thời operator báo ready replicas. Đây là **CRD đơn phiên bản** để minh họa rõ schema:

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: widgets.apps.training.example.com
spec:
  group: apps.training.example.com
  scope: Namespaced
  names:
    kind: Widget
    plural: widgets
    singular: widget
    shortNames:
      - wdg
  versions:
    - name: v1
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
              properties:
                image:
                  type: string
                  minLength: 1
                replicas:
                  type: integer
                  format: int32
                  minimum: 0
                  maximum: 10
                  default: 1
                mode:
                  type: string
                  enum:
                    - Rolling
                    - Recreate
                  default: Rolling
            status:
              type: object
              properties:
                readyReplicas:
                  type: integer
                  format: int32
                  minimum: 0
      subresources:
        status: {}
      additionalPrinterColumns:
        - name: Ready
          type: integer
          jsonPath: .status.readyReplicas
```

Đọc các phần quan trọng:

1. `apiextensions.k8s.io/v1` là **phiên bản của đối tượng CRD**, không phải `apiVersion` của Widget.
2. `metadata.name` khớp với `plural.group`; sai quy tắc này khiến CRD không hợp lệ.
3. `spec.versions` chứa các version của Widget. Ở ví dụ chỉ có `v1`, vừa `served: true` vừa `storage: true`.
4. `schema.openAPIV3Schema` xác định loại dữ liệu của `spec` và `status`. Các trường không được mô tả có thể bị **prune** hoặc bị từ chối theo chế độ field validation.
5. `required: [spec]` buộc có object `spec`; `required: [image]` ở `spec` buộc phải có `spec.image`.
6. `replicas` chỉ được là integer từ 0 đến 10. `default: 1` chỉ áp dụng khi không có giá trị phù hợp và theo cơ chế defaulting của API.
7. `mode` chỉ nhận `Rolling` hoặc `Recreate`, không nhận giá trị khác dù là chuỗi.
8. `subresources.status` giúp tách writer của trạng thái ứng dụng khỏi người sửa spec; `additionalPrinterColumns` thêm cột Ready khi liệt kê Widget.

### CR hợp lệ và CR không hợp lệ

```yaml
# widget-valid.yaml
apiVersion: apps.training.example.com/v1
kind: Widget
metadata:
  name: store-front
  namespace: demo
spec:
  image: nginx:1.27
  replicas: 3
  mode: Rolling
```

```yaml
# widget-invalid.yaml: lỗi kiểu, miền giá trị và field bắt buộc
apiVersion: apps.training.example.com/v1
kind: Widget
metadata:
  name: invalid-widget
  namespace: demo
spec:
  replicas: "lots"  # Sai: phải là integer và image bị thiếu
  mode: BlueGreen   # Sai: ngoài enum
```

Với CRD đã tạo trong cluster lab và namespace `demo` đã tồn tại, bạn có thể thử **server-side dry-run**:

```bash
kubectl apply --dry-run=server --validate=strict -f widget-valid.yaml
kubectl apply --dry-run=server --validate=strict -f widget-invalid.yaml
```

File `widget-valid.yaml` và `widget-invalid.yaml` là **tên file minh họa** phải do người học tạo trong môi trường thử nghiệm; bài này không tự tạo các file đó. Server-side dry-run gửi request đến API Server nhưng không lưu object mới. Admission webhook liên quan cũng cần hỗ trợ dry-run đúng quy tắc; một cluster có webhook không tương thích có thể từ chối dry-run. Không dùng dry-run như bằng chứng operator chạy tốt: nó chỉ kiểm tra một phần đường admission/API.

## 5. Structural schema, pruning và các trường không biết trước

CRD `apiextensions.k8s.io/v1` yêu cầu **structural OpenAPI schema** cho mỗi version. Nói đơn giản, API Server cần hiểu rõ cấu trúc dữ liệu để thực hiện validation, pruning, defaulting và các thao tác cập nhật có ngữ nghĩa ổn định.

Schema thông thường khai báo:

| Từ khóa | Tác dụng | Ví dụ |
|---|---|---|
 `type` | Kiểu dữ liệu chính | `object`, `array`, `string`, `integer`, `boolean` |
 `properties` | Các field của object | `spec.image`, `spec.replicas` |
 `required` | Field bắt buộc phải có | `required: [image]` |
 `minimum`/`maximum` | Khoảng số hợp lệ | `0 <= replicas <= 10` |
 `minLength`/`maxLength`/`pattern` | Giới hạn của chuỗi | Image tag, tên tài nguyên |
 `enum` | Tập giá trị được phép | `Rolling`, `Recreate` |
 `items` | Schema của phần tử trong array | Danh sách endpoint |
 `additionalProperties` | Schema cho các key động của map | Map tên header → giá trị |
 `default` | Giá trị mặc định được API xử lý | `replicas: 1` |
 `nullable` | Cho phép giá trị `null` trong điều kiện schema hỗ trợ | Field tùy chọn có semantics null |

### Pruning: dữ liệu có thể bị loại bỏ một cách âm thầm

Ví dụ manifest có:

```yaml
spec:
  image: nginx:1.27
  replicaz: 3  # Gõ nhầm tên trường replicas
```

Khi schema không khai báo `replicaz`, Kubernetes có cơ chế **prune unknown fields** theo cấu hình CRD (mặc định thông thường với CRD v1). Nếu client không bật chế độ field validation chặt, field gõ nhầm có thể bị loại bỏ thay vì được lưu; kết quả operator nhìn thấy giá trị `replicas` mặc định, không phải 3.

Ở client/server hỗ trợ, `kubectl apply --validate=strict` hoặc tùy chọn server-side field validation tương ứng có thể giúp báo **unknown field** thay vì bỏ qua. Tuy nhiên, hành vi cụ thể phụ thuộc phiên bản client/server, admission, chế độ strict/warn/ignore và cấu hình CRD. Khi kiểm tra, **đọc lại object đã lưu** để chắc rằng trường mong muốn còn nguyên.

Nếu thực sự cần một map có key động, **định nghĩa nó là map có giá trị theo schema**, thay vì cho phép cả một object không được kiểm soát:

```yaml
# Trích đoạn schema của spec.labelsForWorkload
labelsForWorkload:
  type: object
  additionalProperties:
    type: string
```

Với dữ liệu JSON nhúng có cấu trúc do thành phần ngoài kiểm soát, Kubernetes có `x-kubernetes-preserve-unknown-fields: true` cho một subtree phù hợp. Chỉ dùng tại phạm vi cần thiết: nó giảm khả năng validate/prune và dễ giữ lại dữ liệu sai định dạng. Đừng bật giữ mọi trường lạ trên toàn CRD chỉ để tránh viết schema.

### Structural schema không phải JSON Schema đầy đủ

OpenAPI schema của Kubernetes có một số quy tắc và extension riêng như `x-kubernetes-int-or-string`, `x-kubernetes-embedded-resource`, `x-kubernetes-preserve-unknown-fields`, `x-kubernetes-list-type`, `x-kubernetes-map-type`. Không phải mọi cú pháp JSON Schema tùy ý đều được API Server chấp nhận như khi dùng một JSON Schema validator độc lập.

Điều nên làm là kiểm tra CRD bằng **API Server của phiên bản mục tiêu** và xem conditions/Errors thay vì suy luận schema hợp lệ chỉ vì một trình kiểm tra YAML báo “syntax OK”.

## 6. Defaulting, validation và sự khác biệt giữa tạo mới với cập nhật

Schema ở mục 4 quy định `replicas.default: 1`. Khi người dùng tạo:

```yaml
apiVersion: apps.training.example.com/v1
kind: Widget
metadata:
  name: small-widget
  namespace: demo
spec:
  image: nginx:1.27
```

API Server có thể trình bày `spec.replicas: 1` qua cơ chế **defaulting**. Nhưng có một chi tiết quan trọng: default thêm trong quá trình đọc từ etcd **không nhất thiết được ghi trở lại ngay vào dữ liệu đã lưu**; giá trị có thể được persist khi đối tượng được update. Vì vậy không viết controller dựa trên giả định mọi object cũ đều đã có trường default trên disk. Nếu một giá trị có tác động nghiệp vụ lớn, controller cũng cần có cách diễn giải nhất quán khi field vắng mặt.

`required` và `default` không đồng nghĩa: một field có default thường không cần client nhập, nhưng một field `required` không có default sẽ bị từ chối nếu thiếu. Nếu schema sau này thêm field bắt buộc vào version cũ, **CR cũ** có thể trở nên khó cập nhật hoặc bất tương thích. Tốt hơn là thêm field tùy chọn có default và có giai đoạn migration.

### Phân biệt ba cấp độ validation

| Cấp | Dùng để | Ví dụ |
|---|---|---|
 **OpenAPI schema** | Kiểu, required, enum, range, cấu trúc | `replicas` là integer từ 0 đến 10 |
 **CEL trong CRD** | Logic khai báo liên trường hoặc giữa giá trị mới và cũ ở những trường hợp được hỗ trợ | Mode `Recreate` chỉ cho phép replicas <= 1 trong API mẫu |
 **Validating admission webhook / policy khác** | Quy tắc cần dữ liệu ngoài request/schema, tích hợp chính sách tổ chức | Kiểm tra image registry đã được phê duyệt |

Conversion webhook **không phải validator**. Khi conversion thất bại, thao tác API cần chuyển đổi cũng có thể bị chặn; không lợi dụng cơ chế chuyển đổi để từ chối yêu cầu theo policy.

## 7. CEL validation: ràng buộc liên trường

Nếu cluster hỗ trợ `x-kubernetes-validations` bằng **Common Expression Language (CEL)**, ta có thể viết một quy tắc đơn giản cho object `spec`:

```yaml
# Trích đoạn gắn bên trong schema của spec (type: object).
x-kubernetes-validations:
  - rule: "!has(self.mode) || self.mode != 'Recreate' || !has(self.replicas) || self.replicas <= 1"
    message: "mode Recreate chỉ cho phép tối đa một replica"
```

Trong ví dụ này, rule sẽ chặn cấu hình `mode: Recreate` với `replicas: 3`. Cú pháp `self` tham chiếu đến phần object đặt rule; `has(self.replicas)` cho phép biểu diễn trường tùy chọn khi chưa có giá trị. Kiểm tra cách defaulting tương tác với rule trên **API Server thật**, vì field có default có thể đã hiện diện ở thời điểm validation.

Một số quy tắc CEL còn dùng `oldSelf` để kiểm tra chuyển tiếp trạng thái khi UPDATE (ví dụ không cho đổi một ID đã được sử dụng), nhưng phải thiết kế cẩn thận với create/update, field optional và giới hạn chi phí thực thi. Không dùng CEL để gọi HTTP, truy vấn database hay đọc một Secret khác; đây là biểu thức đánh giá trên dữ liệu có sẵn, không phải code tùy ý.

**Lưu ý tương thích:** Đừng chèn CEL rules mới vào CRD production trước khi đối chiếu phiên bản Kubernetes và tính năng cluster hiện có. Với các cluster cũ hơn, cần chiến lược validation tương ứng và đường nâng cấp phù hợp.

## 8. Map/list semantics và Server-Side Apply

Schema còn quyết định cách Kubernetes **merge** dữ liệu khi nhiều field manager dùng Server-Side Apply (SSA). Một list thiếu cấu hình semantics có thể bị coi là một giá trị atomic, khiến sửa một phần tử tác động lên cả list hoặc tạo field ownership conflicts ngoài dự kiến.

Ví dụ cấu hình danh sách endpoint được xác định duy nhất bằng `name`:

```yaml
# Trích đoạn schema nằm dưới spec.properties.endpoints.
endpoints:
  type: array
  x-kubernetes-list-type: map
  x-kubernetes-list-map-keys:
    - name
  items:
    type: object
    required:
      - name
      - url
    properties:
      name:
        type: string
      url:
        type: string
```

Với `x-kubernetes-list-type: map`, trường `name` làm khóa định danh các phần tử, hỗ trợ merge/ownership theo phần tử. Nếu list có semantics **set** (không quan tâm thứ tự, phần tử không trùng), có thể xét `x-kubernetes-list-type: set` trong điều kiện phù hợp; nếu muốn cả list được quản lý nguyên khối, `atomic` có thể hợp lý. Map object cũng có `x-kubernetes-map-type: granular` hoặc `atomic`.

**Lựa chọn list/map semantics là một phần của API contract.** Thay đổi sau khi người dùng đang SSA có thể làm đổi ownership/merge semantics và tạo conflict. Với các API quan trọng, viết test cho hai field manager cùng quản lý các phần tử khác nhau.

## 9. Một CRD có thể phục vụ nhiều phiên bản API

Ví dụ API Widget ban đầu phát hành `v1alpha1`, sau đó bổ sung `v1`. CRD hỗ trợ nhiều `spec.versions` để client nâng cấp dần. Hai cờ dễ nhầm nhất:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
 `name` | Tên phiên bản API, dùng trong `apiVersion` | `v1alpha1`, `v1beta1`, `v1` |
 `served: true` | Kubernetes API Server tiếp nhận/phục vụ request tại version này | Client cũ vẫn có thể gọi `.../v1alpha1` |
 `served: false` | Không còn endpoint API cho version này | Client gọi version cũ sẽ lỗi; chưa nhất thiết xóa object lưu ở version cũ |
 `storage: true` | Version được dùng để **lưu object mới/được ghi lại vào etcd** | Chỉ **một** version là storage version tại một thời điểm |
 `status.storedVersions` | Danh sách những version đã từng được dùng để lưu và có thể còn object lưu ở version đó | Phục vụ quy trình storage migration và loại bỏ version cũ |

Trích đoạn khái niệm khi hai version có cùng cấu trúc trường:

```yaml
# Trích đoạn spec của CRD. Mỗi version vẫn cần schema hợp lệ riêng.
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
            properties:
              image:
                type: string
  - name: v1
    served: true
    storage: false
    schema:
      openAPIV3Schema:
        type: object
        properties:
          spec:
            type: object
            properties:
              image:
                type: string
conversion:
  strategy: None
```

Đây là **trích đoạn để minh họa version flags**, không phải CRD hoàn chỉnh để áp dụng. Hai version được giữ schema giống nhau chỉ nhằm làm rõ trường hợp `conversion.strategy: None`.

### Một sơ đồ version và storage

```mermaid
flowchart LR
    C1["Client cũ<br/>v1alpha1"] --> API["kube-apiserver<br/>served: v1alpha1 và v1"]
    C2["Client mới<br/>v1"] --> API
    API --> Conv["None hoặc Webhook<br/>nếu cần chuyển version"]
    Conv --> Data["etcd<br/>storage version: duy nhất một"]
    Data --> Conv
    Conv --> C1
    Conv --> C2
```

**Điều bất biến:** Thêm version mới không tự tạo bản sao riêng của mỗi CR. Đây vẫn là **một object logic** được truy cập qua các biểu diễn API version khác nhau, với storage version được cấu hình.

## 10. Khi nào dùng `conversion.strategy: None`?

`None` chỉ đổi chuỗi `apiVersion` khi cần phục vụ object qua phiên bản khác; nó **không tự đổi tên trường hay diễn giải lại cấu trúc dữ liệu**. Do đó, nó phù hợp khi các version có schema và semantics tương thích, chẳng hạn việc quảng bá một API ổn định mà không thay đổi các field thực tế.

Ví dụ an toàn về ý tưởng:

```yaml
# Cùng dữ liệu và schema, hai cách biểu diễn API version.
apiVersion: apps.training.example.com/v1alpha1
kind: Widget
spec:
  image: nginx:1.27
```

```yaml
apiVersion: apps.training.example.com/v1
kind: Widget
spec:
  image: nginx:1.27
```

Nếu version cũ chứa `spec.size` nhưng version mới chỉ hiểu `spec.replicas`, dùng `None` sẽ **không biến size thành replicas**. Khi schema mới prune trường cũ hoặc default khác nhau, đối tượng được đọc/ghi có thể mất thông tin hoặc thay đổi ý nghĩa. Khi cần chuyển biểu diễn thực, hãy dùng **conversion webhook** hoặc một kế hoạch migration khác đã chứng minh an toàn.

### Không nhầm `served` với `storage`

Một API version có thể vẫn `served: true` trong khi `storage: false`. Client cũ có thể đọc/ghi qua endpoint của version đó; API Server chuyển sang storage version khi cần. Ngược lại, đổi `storage: true` sang v1 **không tự rewrite toàn bộ object đã tồn tại trong etcd**. Đây là nguyên nhân `status.storedVersions` có thể liệt kê nhiều version dù chỉ một version hiện có `storage: true`.

## 11. Khi nào cần conversion webhook?

Nếu Widget v1alpha1 có cấu trúc:

```yaml
apiVersion: apps.training.example.com/v1alpha1
kind: Widget
metadata:
  name: store-front
  namespace: demo
spec:
  size: 3
```

và Widget v1 đổi sang:

```yaml
apiVersion: apps.training.example.com/v1
kind: Widget
metadata:
  name: store-front
  namespace: demo
spec:
  replicas: 3
```

thì hệ thống cần quy tắc chuyển **`size ↔ replicas`**. Conversion webhook là một HTTPS endpoint do đội phát triển/operator quản lý, được kube-apiserver gọi khi object cần đổi từ version đang có sang version đích.

Trích đoạn cấu hình gắn trong `spec` của CRD:

```yaml
conversion:
  strategy: Webhook
  webhook:
    conversionReviewVersions:
      - v1
    clientConfig:
      service:
        namespace: widget-system
        name: widget-conversion
        path: /convert
        port: 443
      caBundle: <base64-encoded-ca-bundle>
```

Các field trên minh họa cơ chế chứ **chưa phải cấu hình có thể chạy**: `caBundle` phải là CA bundle mã hóa base64 thực, Service và backend phải được tạo, HTTPS certificate phải hợp lệ, các schema của hai version phải hoàn chỉnh, và webhook server phải triển khai logic chuyển đổi.

Điều kiện tối thiểu:

1. **API Server gọi được Service/backend**: Service, EndpointSlice, readiness, port, TLS, DNS/routing từ control plane đều hoạt động.
2. **TLS hợp lệ**: certificate của webhook được CA trong `caBundle` xác thực, SAN phù hợp tên truy cập; có quy trình rotate certificate.
3. **Các version ConversionReview tương thích** với kube-apiserver, server phản hồi đúng phiên bản nhận được.
4. **Backend có HA và độ trễ thấp**: nếu backend không có endpoint ready hoặc quá tải, nhiều thao tác với CR có thể timeout.
5. **Logic chuyển đổi đúng và không mất thông tin**: bảo toàn `metadata` được phép, `status`, semantics của trường và backward/forward conversion.
6. **Tính độc lập khi lỗi**: webhook không nên phụ thuộc vòng lặp vào chính các CR cần chuyển để có thể chạy; chuẩn bị đường phục hồi nếu API gặp lỗi.

**Khác biệt với admission webhook:** CRD conversion không cung cấp một công tắc `failurePolicy: Ignore` tương đương để bỏ qua lỗi chuyển đổi. Nếu object phải chuyển version mà webhook hỏng, lệnh GET/LIST/WATCH hoặc cập nhật CR có thể thất bại. Không dùng conversion như một cơ chế cố ý từ chối dữ liệu không phù hợp; validation mới là nơi đặt policy.

## 12. Giao thức ConversionReview: cần đổi những gì?

Webhook nhận một **ConversionReview** chứa `request.uid`, `request.desiredAPIVersion` và `request.objects` (có thể gồm nhiều object). Nó trả `response.uid` **đúng bằng UID của request**, `result.status` và `convertedObjects` theo **đúng thứ tự và số lượng**.

Ví dụ request tối giản về hình dạng JSON:

```json
{
  "apiVersion": "apiextensions.k8s.io/v1",
  "kind": "ConversionReview",
  "request": {
    "uid": "request-123",
    "desiredAPIVersion": "apps.training.example.com/v1",
    "objects": [
      {
        "apiVersion": "apps.training.example.com/v1alpha1",
        "kind": "Widget",
        "metadata": {
          "name": "store-front",
          "namespace": "demo",
          "uid": "resource-uid-xyz",
          "resourceVersion": "1001"
        },
        "spec": {
          "size": 3
        }
      }
    ]
  }
}
```

Response tương ứng:

```json
{
  "apiVersion": "apiextensions.k8s.io/v1",
  "kind": "ConversionReview",
  "response": {
    "uid": "request-123",
    "result": {
      "status": "Success"
    },
    "convertedObjects": [
      {
        "apiVersion": "apps.training.example.com/v1",
        "kind": "Widget",
        "metadata": {
          "name": "store-front",
          "namespace": "demo",
          "uid": "resource-uid-xyz",
          "resourceVersion": "1001"
        },
        "spec": {
          "replicas": 3
        }
      }
    ]
  }
}
```

Đây là JSON **minh họa giao thức**, không phải code webhook server hay dump đầy đủ một đối tượng Kubernetes thật. `request.uid` là UID của **lần chuyển đổi**, khác với `metadata.uid` là UID của custom resource.

Các quy tắc quan trọng:

- Tất cả object trả về phải đặt `apiVersion` thành `desiredAPIVersion`, giữ `kind` phù hợp và số lượng/thứ tự tương ứng.
- Không đổi `metadata.name`, `namespace`, `uid` hoặc các trường metadata không được phép. Conversion webhook chỉ được thay đổi `metadata.labels` và `metadata.annotations` trong phạm vi Kubernetes cho phép; phải bảo toàn các giá trị quan trọng khác.
- Chuyển `spec` và `status` sao cho semantics được bảo toàn; nếu v1 có trường mới không biểu diễn trực tiếp ở phiên bản cũ, phải thiết kế cách round-trip an toàn (ví dụ lưu dữ liệu bổ sung ở annotation trong trường hợp được chấp nhận, hoặc tránh hỗ trợ song song khi không thể bảo toàn).
- Không đưa tác dụng phụ như tạo Deployment, ghi database ngoài hay gọi API tạo tài nguyên vào conversion; chuyển đổi cần xác định và có thể lặp lại.
- Khi lỗi thực sự xảy ra, trả `result.status: Failed` và thông báo hữu ích, nhưng không coi lỗi conversion là cơ chế kiểm tra cấu hình hợp lệ.

### Kiểm thử vòng chuyển đổi

Với mỗi fixture đầu vào, cần so sánh:

```text
v1alpha1 -> v1 -> v1alpha1
v1       -> v1alpha1 -> v1
```

Kiểm tra `metadata`, `spec`, `status`, trường có default, nullable/missing fields và các giá trị ở biên. Với việc thêm/đổi trường có thể gây mất dữ liệu, **round-trip test** quan trọng hơn chỉ thử một chiều thành công.

## 13. Lộ trình phát hành version mới an toàn

Giả sử ban đầu `v1alpha1` là storage version. Muốn đưa `v1` vào sử dụng rồi loại bỏ `v1alpha1`:

1. **Khảo sát trạng thái hiện tại.** Kiểm tra `spec.versions`, `status.storedVersions`, số CR, client/operator đang dùng version nào và các chính sách admission liên quan.

2. **Thiết kế schema và conversion.** Xác định trường được giữ, đổi tên, bỏ, default, nullable, field ownership và cách biến đổi status. Viết các test hai chiều và trường hợp data cũ.

3. **Triển khai conversion webhook trước khi cần gọi.** Xác minh Service/TLS/endpoint từ control plane, HA, readiness và metric. Nếu chỉ đổi nhãn version với schema giống nhau, có thể dùng `None`.

4. **Thêm `v1` với `served: true`, ban đầu `storage: false`.** Duy trì `v1alpha1` được phục vụ. Đọc cùng một object qua hai API version để kiểm tra biểu diễn dữ liệu và status.

5. **Chuyển client và operator dần sang `v1`.** Triển khai theo đợt; quan sát errors, latency, tỷ lệ gọi version cũ và các CR vẫn được reconcile bình thường.

6. **Đổi storage version sang `v1`.** Chỉ một version có `storage: true`; từ đó object **mới hoặc được ghi lại** lưu ở v1. Object cũ chưa được rewrite vẫn có thể lưu ở v1alpha1.

7. **Migrate các object đang lưu bằng quy trình storage version migration.** Dùng tính năng `StorageVersionMigration` nếu được cluster hỗ trợ hoặc quy trình đọc/ghi lại từng CR có kiểm soát. Không chạy script patch hàng nghìn đối tượng trong production khi chưa đánh giá tải API/etcd, SSA field ownership và ảnh hưởng của operator.

8. **Xác nhận `status.storedVersions` không còn version cũ.** Không sửa status để che trạng thái thực nếu chưa chứng minh mọi object đã được ghi ở version mới.

9. **Dừng phục vụ `v1alpha1` bằng `served: false` sau khi mọi client đã migrate.** Quan sát lỗi của client còn dùng version cũ; cần có kế hoạch tạm bật lại `served` nếu phát hiện phụ thuộc chưa chuyển.

10. **Loại version cũ khỏi `spec.versions`** sau khi storage migration hoàn tất và không còn client phụ thuộc; chỉ lúc đó mới bỏ logic conversion cho version cũ nếu an toàn.

```mermaid
flowchart TD
    Start["v1alpha1: served=true, storage=true"] --> Add["Thêm v1 served=true<br/>storage=false"]
    Add --> Clients["Client/operator chuyển dần sang v1<br/>test đọc/ghi hai version"]
    Clients --> Switch["v1: storage=true<br/>v1alpha1: storage=false"]
    Switch --> Migrate["Migrate object lưu ở version cũ"]
    Migrate --> Verify{"storedVersions chỉ còn v1?<br/>Client cũ đã hết?"}
    Verify -->|"Chưa"| Migrate
    Verify -->|"Rồi"| Sunset["v1alpha1 served=false<br/>sau đó gỡ version cũ"]
```

### Đọc `storedVersions` đúng cách

Trích đoạn trạng thái có thể xuất hiện:

```yaml
status:
  storedVersions:
    - v1alpha1
    - v1
```

Đây không có nghĩa **hai storage versions được chọn đồng thời**. Trong `spec.versions` vẫn chỉ có **một** entry `storage: true`; `status.storedVersions` cho biết object đã từng được lưu bằng các phiên bản đó và API Server cần giữ khả năng đọc/chuyển. Thay `storage: true` từ version cũ sang mới không tự di chuyển object cũ. Đổi hoặc gỡ `storedVersions` chỉ sau khi xác minh migration thực sự hoàn thành.

### Không dựa vào downgrade như một nút Undo

Đổi storage version hoặc nâng version CRD/operator có thể khiến client cũ không hiểu object mới. Giữ snapshot/backup có kiểm chứng của CR, CRD, Secret, phụ thuộc và artifact trước thay đổi. Nhưng restore snapshot etcd hoặc hạ cấp toàn cluster là **quy trình DR riêng có rủi ro revision và mất state**, không phải thao tác rollback thường ngày cho lỗi CRD. Đường phục hồi ưu tiên thường là sửa conversion/schema hoặc roll-forward với compatibility.

## 14. Những thay đổi API tương thích và không tương thích

| Thay đổi schema/API | Khả năng tương thích | Cần làm |
|---|---|---|
 Thêm field tùy chọn có default nhất quán | Thường an toàn hơn | Test object cũ, defaulting và operator logic |
 Thêm field bắt buộc không có default | Có thể làm object cũ/update không hợp lệ | Migration dữ liệu và giai đoạn chuyển tiếp |
 Đổi `integer` sang `string` | Không tương thích trực tiếp | Version mới + conversion có kiểm chứng |
 Đổi `spec.size` thành `spec.replicas` | `None` không xử lý được | Webhook mapping hai chiều, tránh mất dữ liệu |
 Thu hẹp enum/range | Có thể chặn CR hiện hữu | Audit dữ liệu, migration rồi mới enforce |
 Xóa field còn được client/operator dùng | Có thể làm mất semantics hoặc bị pruning | Deprecation, compatibility window, version mới |
 Đổi list từ atomic sang map | Thay ownership/merge semantics của SSA | Test apply/conflicts và cân nhắc version mới |
 Chuyển `Namespaced` thành `Cluster` | Thay scope và API path, ảnh hưởng RBAC | Thường cần chiến lược migration lớn, không coi như đổi field |
 Thay hoặc xóa CRD | Có thể làm mất toàn bộ CR của loại đó | Backup, kiểm tra finalizers/owner dependencies và kế hoạch khôi phục |

### Version naming là cam kết API, không chỉ số thứ tự

`v1alpha1` gợi ý thử nghiệm và có thể thay đổi, `v1beta1` gợi ý giao diện đã tiến triển nhưng chưa ổn định, còn `v1` thường được kỳ vọng có mức tương thích cao. Tuy nhiên, **nhãn phiên bản không tự bảo đảm chất lượng**. Thực hiện deprecation policy rõ ràng, thông báo vòng đời version, ghi changelog, test backward compatibility và theo dõi client cũ trước khi sunset endpoint.

## 15. `status` subresource và vòng đời controller

CRD ở mục 4 khai báo:

```yaml
subresources:
  status: {}
```

Điều này tạo subresource API `/status`. Khi có status subresource, thao tác ghi vào đường chính của object hướng tới `spec`; `status` được cập nhật riêng qua `/status`. Một controller thường:

1. Watch `Widget`, lấy `metadata.generation` và `spec`.
2. Đối chiếu Deployment/Service tương ứng với desired state.
3. Quan sát `readyReplicas`, điều kiện lỗi và các tài nguyên phụ thuộc.
4. Ghi `status.readyReplicas`, `status.conditions` và `status.observedGeneration` nếu schema cho phép.

Nếu muốn thêm `status.conditions` hoặc `observedGeneration`, schema phải mô tả đầy đủ những field này trước khi controller bắt đầu ghi. Nếu không, pruning hoặc validation có thể làm status không được giữ như kỳ vọng.

Đừng nhầm **conversion webhook** với controller: conversion phải đổi hình dạng object theo API version; controller quyết định tài nguyên thực nào cần tạo. Không để conversion webhook chạy reconciliation hoặc tạo Deployment để tránh tác dụng phụ bất ngờ trong một lệnh chỉ đọc CR.

## 16. RBAC, admission và an toàn bảo mật của CRD

CRD là cluster-scoped resource. Tạo/sửa/xóa CRD cần quyền cao hơn việc tạo một CR namespaced. Khi CRD đã đăng ký, RBAC cho Widget tham chiếu đến API group và resource mới, không phải `apiGroups: ["apps"]` của Deployment.

Role minh họa trong namespace `demo` cho người dùng được phép đọc và sửa Widget:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: widget-editor
  namespace: demo
rules:
  - apiGroups:
      - apps.training.example.com
    resources:
      - widgets
    verbs:
      - get
      - list
      - watch
      - create
      - update
      - patch
```

Với controller cần cập nhật trạng thái, thiết kế quyền **riêng** cho `widgets/status` (thường `get`, `update`, `patch`) và gán bằng ServiceAccount/RoleBinding phù hợp. Không đưa quyền sửa CRD, Secret hay cluster-admin cho tất cả người được phép chỉnh `spec.replicas`.

Kiểm tra authorization cho danh tính hiện tại:

```bash
kubectl auth can-i get widgets.apps.training.example.com -n demo
kubectl auth can-i create widgets.apps.training.example.com -n demo
kubectl auth can-i update widgets.apps.training.example.com/status -n demo
kubectl auth can-i update customresourcedefinitions.apiextensions.k8s.io
```

Một `yes` từ `kubectl auth can-i` cho biết authorization hiện tại chấp nhận kiểm tra đó, nhưng không bảo đảm schema, admission webhook, conversion và controller đều khỏe. Admission policy/PSS nếu áp dụng vào các tài nguyên liên quan vẫn có thể chặn thao tác.

**Không lưu secret thô trong custom resource** chỉ vì có thể tạo field `spec.password`. CRD/CR có thể xuất hiện trong API dump, audit, log và backup etcd. Thiết kế trường tham chiếu Secret theo namespace, giới hạn RBAC, kiểm tra khả năng cross-namespace theo policy và tránh lộ giá trị nhạy cảm qua status hoặc thông báo lỗi.

## 17. Quy trình kiểm tra và đọc trạng thái CRD

Các lệnh sau dùng trong cluster được phép, không sửa đối tượng trừ khi bạn chủ động áp dụng manifest:

```bash
kubectl config current-context
kubectl version

# Xem loại custom resource đã đăng ký.
kubectl get crd widgets.apps.training.example.com
kubectl describe crd widgets.apps.training.example.com
kubectl get crd widgets.apps.training.example.com -o yaml

# Xem group/version/resource và thông tin OpenAPI discovery.
kubectl api-resources --api-group=apps.training.example.com
kubectl explain widget.spec --api-version=apps.training.example.com/v1

# Xem các CR trong namespace đã cấp quyền.
kubectl get widgets -n demo
kubectl get widgets -n demo -o yaml
```

Các lệnh cuối chỉ thành công khi CRD và namespace đã có, version được `served: true` và RBAC cho phép. `kubectl explain` dựa trên schema/discovery API, không chứng minh controller đã deploy hay reconcile được.

Để xem phiên bản phục vụ và phiên bản đã từng lưu:

```bash
kubectl get crd widgets.apps.training.example.com \
  -o jsonpath='{range .spec.versions[*]}{.name}{" served="}{.served}{" storage="}{.storage}{"\n"}{end}'

kubectl get crd widgets.apps.training.example.com \
  -o jsonpath='{.status.storedVersions}{"\n"}'
```

Với CRD hai version đang được phục vụ, có thể đọc cùng một object qua đường API tương ứng (đây là **đường dẫn ví dụ**):

```bash
kubectl get --raw \
  '/apis/apps.training.example.com/v1alpha1/namespaces/demo/widgets/store-front'

kubectl get --raw \
  '/apis/apps.training.example.com/v1/namespaces/demo/widgets/store-front'
```

So sánh schema/field values giữa hai kết quả. Nếu `v1alpha1` không còn served, endpoint cũ trả lỗi là hành vi bình thường; đừng kết luận resource đã bị xóa chỉ vì không thể đọc qua version đã sunset.

## 18. Chẩn đoán lỗi liên quan schema và conversion

| Triệu chứng | Nguyên nhân thường gặp | Bước kiểm tra tiếp |
|---|---|---|
 `no matches for kind "Widget"` | CRD chưa tồn tại/Established, sai group/version hoặc discovery cache | `get crd`, `api-resources`, `status.conditions`, `apiVersion` |
 CR hợp lệ ở local nhưng API trả lỗi kiểu/enum | Schema khác với giả định hoặc thiếu field required | Đọc `spec.versions[].schema`, lỗi API và manifest |
 Field có trong YAML nhưng đọc lại bị mất | Pruning unknown field, schema thiếu property, conversion sai | `--validate=strict`, đọc CR lưu, kiểm tra từng version schema |
 `unknown field` khi apply strict | Gõ sai field hoặc API version chưa khai báo field đó | Sửa tên field/schema; không tắt validation vô điều kiện |
 `failed calling webhook` khi đọc custom resource | Conversion webhook/backend/TLS/network lỗi khi cần chuyển version | Phân biệt lỗi conversion với admission; xem CRD `spec.conversion`, Service/EndpointSlice/log |
 Cùng CR nhưng hai version trả giá trị khác nhau | Conversion không đối xứng, default/pruning hoặc semantics khác | Test round-trip, đọc schema hai version, status |
 Đã đổi `storage: true` nhưng `storedVersions` còn version cũ | Object cũ chưa được rewrite/migrate | Quy trình StorageVersionMigration và kiểm chứng |
 Gỡ version cũ bị từ chối | Version cũ vẫn nằm trong `status.storedVersions` hoặc còn phụ thuộc | Hoàn tất migration, không patch status để che lỗi |
 `Forbidden` khi tạo/sửa Widget | Thiếu RBAC cho API group mới hoặc subresource | `kubectl auth can-i`, Role/RoleBinding đúng namespace |
 Widget tạo thành công nhưng không có Deployment | Controller/operator chưa có, lỗi reconcile hoặc thiếu quyền | Log/Events/status của operator, RBAC Deployment và ownerRef |
 `status` không cập nhật | Chưa bật `status` subresource, thiếu RBAC hoặc schema prune field | CRD subresources, controller logs, `widgets/status` RBAC |
 GET/LIST Widget timeout sau nâng cấp webhook | Conversion backend mất endpoint, TLS hết hạn hoặc phụ thuộc vòng lặp | Service, EndpointSlice, cert, network từ control plane và rollback webhook |

### Một ví dụ phân loại lỗi nhanh

Nếu `kubectl apply` tạo Widget bị:

```text
The Widget "store-front" is invalid:
spec.replicas: Invalid value: 50: must be less than or equal to 10
```

đây là **schema validation**; tăng replica thực tế không liên quan đến scheduler vì CR chưa được chấp nhận. Ngược lại, nếu Widget lưu thành công nhưng Deployment do operator tạo ra có Pod Pending, cần chuyển sang chẩn đoán scheduling/Node/PVC, không tiếp tục sửa CRD chỉ vì Pod chưa chạy.

## 19. Lab an toàn: từ schema đến version migration trên staging

**Điều kiện:** Có cluster/namespace thử nghiệm, quyền tạo CRD (cluster-scoped), không trùng group/kind/resource với môi trường khác, có cách dọn dữ liệu và quyền đọc log. Các tên file chỉ là ví dụ; bài này không tạo manifest ngoài file Markdown kiến thức đang được viết.

### Phần A — kiểm tra schema

1. Tạo file `widget-crd.yaml` từ CRD đầy đủ ở mục 4 và apply vào **cluster lab**.
2. Kiểm tra CRD `Established=True` và API discovery hiển thị `widgets`.
3. Tạo namespace `demo` nếu chưa có và được phép.
4. Chạy server-side dry-run với `widget-valid.yaml` và `widget-invalid.yaml` ở mục 4.
5. Tạo một Widget hợp lệ, đọc lại `spec.replicas` và `spec.mode`, xác minh defaulting và các giá trị đã lưu.
6. Thử thêm `spec.replicaz` và dùng `--validate=strict`; đối chiếu phản hồi cùng kết quả đọc lại object, không chỉ dựa vào exit code.
7. Kiểm tra rằng tạo Widget **không tự tạo Deployment** nếu chưa cài operator.

```bash
# Thực hiện chỉ trong cluster lab; tên file do người học chuẩn bị.
kubectl apply -f widget-crd.yaml
kubectl get crd widgets.apps.training.example.com
kubectl api-resources --api-group=apps.training.example.com

kubectl apply --dry-run=server --validate=strict -f widget-valid.yaml
kubectl apply --dry-run=server --validate=strict -f widget-invalid.yaml
```

### Phần B — kiểm tra validation và status

Mở rộng CRD bằng CEL rule của mục 7 nếu cluster hỗ trợ, kiểm tra `Recreate` với `replicas: 1` được chấp nhận và `Recreate` với `replicas: 3` bị từ chối. Nếu thêm `status.conditions`, khai báo schema tương ứng trước. Kiểm tra Role của người tạo Widget **không tự có** quyền update `widgets/status` nếu chỉ cấp quyền trên `widgets`.

### Phần C — diễn tập versioning trên staging

1. Clone CRD/CR vào **cluster staging cô lập** hoặc giữ bài lab chưa có dữ liệu production.
2. Đổi ví dụ thành hai version có cùng schema, kiểm tra `conversion: None` và đọc một object qua cả hai URL.
3. Ghi nhận `spec.versions` và `status.storedVersions`; chuyển storage version khi đã hiểu vì sao object cũ chưa tự rewrite.
4. Mô phỏng đổi tên `size` → `replicas` bằng một **conversion webhook server thực sự**, có TLS, Service và tests hai chiều. Không apply cấu hình webhook trỏ đến một Service chưa tồn tại: điều đó có thể làm request tới CR thất bại.
5. Kiểm tra migration/khả năng phục hồi, các client vẫn dùng version cũ và API error trước khi thử `served: false`.
6. Ghi lại kịch bản rollback compatibility thay vì xóa CRD để “reset”.

**Dọn dẹp:** Chỉ xóa tài nguyên của lab và sau khi đã xác nhận dữ liệu không cần giữ. Xóa CRD có thể xóa **toàn bộ custom resource instances của loại đó trên cluster**, ở mọi namespace, nên không thực hiện trên môi trường chung hoặc production. Việc xóa một namespace thử nghiệm cũng có thể kích hoạt controller/finalizer; kiểm tra phụ thuộc trước khi dọn.

## 20. Runbook phát hành CRD/operator trong môi trường thực

Một thay đổi API extension ảnh hưởng cả GitOps, client và controller. Trước khi rollout, chuẩn bị:

1. **Inventory và khả năng tương thích:** liệt kê CRD versions, `storedVersions`, số CR theo namespace, operator release, GitOps manifests, CRD conversion/admission webhooks và client đang dùng.
2. **Backup trạng thái:** giữ version trước của CRD, backup CR/Secret cần thiết, Git commit/chart/image digest, quy trình khôi phục qua API; kiểm tra snapshot etcd nếu phạm vi thay đổi lớn và nền tảng cho phép.
3. **Schema tests:** invalid type/required/enum, unknown fields, defaults, CEL, SSA ownership và API server-side dry-run.
4. **Conversion tests:** cả hai chiều, metadata/status, round-trip, race với update, object cũ thiếu field, migration toàn bộ object và lỗi TLS/timeouts.
5. **Webhook availability:** multiple replicas nếu cần, readiness, Service/EndpointSlice, certificate rotation, đường mạng từ kube-apiserver tới backend, monitoring độ trễ/lỗi.
6. **Deploy theo pha:** triển khai webhook trước, bật served version mới, migrate client/operator, đổi storage, chạy storage migration, xác minh, sau đó sunset version cũ.
7. **Quan sát và tiêu chí dừng:** HTTP 4xx validation vs 5xx conversion, webhook latency, CR reconciliation failures, resourceVersion conflicts, Pod/Deployment availability và tác động SLO dịch vụ.
8. **Phục hồi:** nếu version mới có lỗi, ưu tiên giữ cả hai version được served và sửa converter/schema; không xóa CRD hoặc chỉnh `status.storedVersions` bằng tay nếu migration chưa hoàn tất.

### Đặt cảnh báo theo tác động

Một số tín hiệu hữu ích:

- Tỷ lệ request thất bại và p95/p99 latency đối với API group `apps.training.example.com`, tách theo verb/resource/version khi metric có nhãn đó.
- Lỗi hoặc timeout khi API Server gọi conversion webhook, trạng thái endpoint/TLS và thời gian chuyển đổi đối tượng.
- Số CR mà operator chưa reconcile tới `observedGeneration`, số CR có Condition `Degraded` hoặc tài nguyên Deployment liên quan thiếu Available replica.
- Xu hướng client gọi version cũ trước khi `served: false`; có thể dùng audit logs nếu được phép và có đủ dữ liệu.
- Tình trạng backup, số phiên bản còn tồn trong `storedVersions` và tiến trình storage migration.

Không mặc định mọi cluster xuất cùng một tên metric cho conversion webhook. Hãy kiểm tra control-plane metrics, operator instrumentation và audit tùy nền tảng; một metric không có dữ liệu **không tương đương giá trị bằng 0**.

## 21. Những hiểu lầm thường gặp

| Hiểu lầm | Điều đúng cần nhớ |
|---|---|
 “CRD tạo ra workload ngay khi apply CR.” | CRD tạo API; **controller/operator** phải reconcile để sinh Deployment/Service. |
 “YAML hợp lệ là CR hợp lệ.” | Cần schema validation, CEL/admission, version và quyền RBAC. |
 “Unknown fields luôn được giữ.” | Pruning hoặc field validation có thể loại bỏ/từ chối field không khai báo. |
 “Default luôn được ghi ngay vào etcd.” | Default trên đường đọc có thể chỉ hiển thị; được persist khi cập nhật theo cơ chế API. |
 “Conversion webhook dùng để deny dữ liệu sai.” | Conversion đổi biểu diễn version; policy/validation phải đặt ở đúng tầng. |
 “`strategy: None` tự chuyển tên field.” | `None` chỉ đổi `apiVersion`, không map `size` sang `replicas`. |
 “Thêm served version mới làm bản copy dữ liệu.” | Hai API versions có thể cùng tham chiếu một object logic, được lưu ở storage version. |
 “Đổi storage flag sẽ tự rewrite tất cả CR cũ.” | Object cũ giữ encoding cũ tới khi được ghi lại hoặc chạy storage migration. |
 “`storedVersions` có 2 mục nghĩa là đang có 2 storage=true.” | Chỉ một version có `storage: true` tại một thời điểm. |
 “Webhook hết hạn TLS chỉ ảnh hưởng lệnh ghi.” | Conversion có thể được gọi cả khi đọc/list/watch, nên lỗi có thể lan sang nhiều thao tác. |
 “Cứ gỡ old API version khỏi CRD là xong.” | Phải migrate client và stored objects, kiểm tra `storedVersions` trước. |
 “Xóa CRD để tạo lại không mất dữ liệu.” | Xóa CRD có thể xóa toàn bộ CR instances của loại đó; rủi ro rất lớn. |
 “RBAC cho `apps` cũng cho phép Widget ở `apps.training.example.com`.” | Đây là **hai API group khác nhau** và cần phân quyền riêng. |
 “Có `kubectl get widget` thành công chứng minh operator hoạt động.” | API có thể lưu CR tốt nhưng controller chưa reconcile hoặc thiếu quyền. |

## 22. Câu hỏi tự kiểm tra

**1.** CRD `widgets.apps.training.example.com` có `spec.versions[].name: v1`. `apiVersion` đúng trong CR là gì?  
**Đáp án:** `apps.training.example.com/v1`. Phiên bản `apiextensions.k8s.io/v1` thuộc chính đối tượng CRD, không thuộc Widget.

**2.** Một Widget được apply với `spec.replicaz: 3`, nhưng schema chỉ định nghĩa `spec.replicas` với default 1. Vì sao operator thấy replicas = 1?  
**Đáp án:** `replicaz` là unknown field, có thể bị prune; `replicas` bị thiếu nên defaulting đưa về 1. Nên bật strict field validation và đọc lại object đã lưu.

**3.** CRD có hai version `v1alpha1` và `v1`, cả hai `served: true`, nhưng `v1` có `storage: true`. Đối tượng cũ đã chắc chắn được lưu dưới v1 chưa?  
**Đáp án:** Chưa. Đổi storage flag không tự rewrite object cũ. Phải migrate stored objects và kiểm tra `status.storedVersions`.

**4.** Trước đây `spec.size: 3`, version mới là `spec.replicas: 3`. Có thể dùng `conversion.strategy: None` không?  
**Đáp án:** Không, nếu muốn bảo toàn ý nghĩa của trường đổi tên. Cần webhook conversion hoặc một kế hoạch migration có kiểm chứng.

**5.** Conversion webhook có Pod Running nhưng GET Widget v1 vẫn timeout. Nên kiểm tra gì?  
**Đáp án:** Service/EndpointSlice ready, port, TLS CA/SAN, thời hạn certificate, đường mạng từ kube-apiserver tới webhook, response ConversionReview và log/metric backend. Pod Running chưa chứng minh webhook khả dụng.

**6.** Tại sao version cũ không nên bị `served: false` ngay sau khi version mới được bổ sung?  
**Đáp án:** Client/operator/GitOps cũ có thể còn dùng endpoint cũ; dữ liệu có thể chưa migrate. Cần giai đoạn phục vụ đồng thời và quan sát usage trước khi sunset.

**7.** Một controller chỉ có Role cho `widgets`, nhưng update `widgets/status` bị `Forbidden`. Điều này có hợp lý không?  
**Đáp án:** Có. Khi CRD bật status subresource, quyền trên `widgets/status` là subresource riêng và cần được cấp có chủ đích.

**8.** Tại sao không nên xóa CRD để sửa một conversion webhook đang hỏng?  
**Đáp án:** Xóa CRD có thể xóa toàn bộ CR instances, làm mất trạng thái điều phối của operator. Nên phục hồi backend/TLS hoặc cấu hình conversion an toàn trước.

**9.** Một nhóm dùng SSA để hai field manager thay các endpoint khác nhau trong `spec.endpoints`. Vì sao schema listType quan trọng?  
**Đáp án:** Nó quyết định list được merge/owned theo phần tử hay như một giá trị atomic. List map với khóa `name` giúp quản lý theo phần tử khi phù hợp.

## 23. Ghi nhớ khi vận hành

- **CRD = hợp đồng API mở rộng; CR = dữ liệu khai báo; operator = vòng điều phối.** Cần cả ba để vận hành một custom workload theo trạng thái mong muốn.
- **Schema phải rõ kiểu và semantics.** Required/enum/range/default, structural schema, pruning, CEL và list/map semantics giúp ngăn cấu hình sai cũng như hành vi SSA bất ngờ.
- **`served` là phiên bản client gọi; `storage` là phiên bản ghi dữ liệu.** Chỉ một storage version hiện hành, nhưng `storedVersions` có thể chứa nhiều version lịch sử.
- **`None` chỉ phù hợp khi biểu diễn tương thích.** Khi schema đổi tên/ý nghĩa field, conversion webhook phải chuyển an toàn cả spec, status và metadata cần thiết.
- **Chuyển storage không tự migrate dữ liệu cũ.** Phải có giai đoạn song song, storage migration, xác minh và sunset version cũ đúng thứ tự.
- **Webhook là thành phần phụ thuộc quan trọng của control plane.** TLS/network/readiness lỗi có thể chặn API CR; cần giám sát, HA, kiểm thử khôi phục và giữ quyền tối thiểu.
- **Đừng xóa CRD để chữa lỗi versioning.** Bảo toàn dữ liệu CR và kiểm tra tác động của thay đổi tới operator, Deployment, Service và SLO của ứng dụng.

### Tài liệu tham khảo chính thức

- [Kubernetes — Extend the Kubernetes API with CustomResourceDefinitions](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definitions/)
- [Kubernetes — Versions in CustomResourceDefinitions](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definition-versioning/)
- [Kubernetes — Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/)
- [Kubernetes — API concepts và server-side field validation](https://kubernetes.io/docs/reference/using-api/api-concepts/)
- [Kubernetes — Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/)
- [Kubernetes — Admission controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/)
- [Kubernetes — RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
