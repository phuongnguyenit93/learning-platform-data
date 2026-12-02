# Tìm tài nguyên, schema và phiên bản API được cụm hỗ trợ

Một manifest Kubernetes chỉ có ý nghĩa khi **API server của cụm đích nhận biết loại tài nguyên, phiên bản API và cấu trúc field mà bạn khai báo**. Ví dụ, `Deployment` dùng `apiVersion: apps/v1` và `kind: Deployment`, trong khi `Service` dùng `apiVersion: v1` và `kind: Service`. Một Custom Resource của operator lại có thể sử dụng group/version khác và **chỉ tồn tại sau khi phần mở rộng tương ứng được cài vào cluster**.

Trong chương **API và đối tượng** thuộc mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, việc tra cứu API là kỹ năng nền tảng để triển khai, cập nhật, giám sát và khắc phục sự cố Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling theo cơ chế **trạng thái mong muốn**. Thay vì lấy một YAML trên mạng rồi thử đến khi chạy được, người vận hành cần biết cách **hỏi chính cluster**: “Có những resource nào?”, “Chúng hỗ trợ API version nào?”, “Field này có đúng schema không?” và “Tôi có quyền thao tác không?”.

**Sau bài này, bạn có thể:**

- Sử dụng `kubectl api-resources` và `kubectl api-versions` để khám phá resource, group, scope và version mà API server công bố.
- Phân biệt `apiVersion`, `kind`, tên resource (thường ở dạng số nhiều), API group và phạm vi namespace/cluster.
- Dùng `kubectl explain` và các endpoint discovery/OpenAPI để tra schema thay vì phỏng đoán field.
- Phân biệt API có thể **được khám phá**, API **được phục vụ**, schema **hợp lệ** và **quyền/khả năng** triển khai workload thực tế.
- Kiểm tra manifest với server-side dry-run, xử lý lỗi `no matches for kind`, unknown field, quyền RBAC và sự khác biệt giữa các cụm.

## 1. Cơ chế API discovery trong Kubernetes

Kubernetes lưu và quản lý tài nguyên qua **kube-apiserver**. Các client như `kubectl` không cần hardcode danh sách loại tài nguyên cho mọi cluster; chúng hỏi API server thông qua các endpoint *discovery*. Nhờ đó, khi cluster bổ sung CustomResourceDefinition (CRD) hoặc một extension API, client có thể nhận diện resource mới.

```mermaid
flowchart LR
    U["Người vận hành"] --> K["kubectl"]
    K --> D["Discovery API: /api và /apis"]
    D --> G["Group / Version / Resource / Scope"]
    K --> O["OpenAPI schema"]
    O --> F["Field, type, mô tả, ràng buộc"]
    K --> R["Gửi manifest hoặc request"]
    R --> A["Authentication / Authorization / Admission / Validation"]
    A --> S["Tài nguyên được lưu và reconcile"]
```

Đây là các công việc **khác nhau**:

| Câu hỏi | Nguồn thông tin chính | Không nên suy luận |
| --- | --- | --- |
| Cluster có khai báo resource `deployments` không? | Discovery, `kubectl api-resources` | Không chứng minh bạn có quyền tạo Deployment |
| Group/version `apps/v1` có được công bố không? | `kubectl api-versions`, `/apis/apps/v1` | Không có nghĩa mọi manifest cũ của version đó đều hợp lệ |
| Field `spec.strategy` thuộc kiểu nào? | OpenAPI, `kubectl explain` | Không có nghĩa mọi giá trị đều vượt qua admission policy |
| Tôi có được tạo Deployment không? | RBAC và `kubectl auth can-i` | Không có nghĩa quota, policy hoặc image pull sẽ thành công |
| Manifest có được server chấp nhận không? | Server-side dry-run hoặc request thực | Không chứng minh Pod đã được scheduler gán node, khởi chạy và Ready |

**Nguồn sự thật cần tra là đúng cluster/context đang triển khai.** Hai cụm khác nhau có thể khác phiên bản Kubernetes, CRD, admission policy hoặc API bị tắt. Một tài liệu trên internet hay danh sách lệnh từ môi trường thử nghiệm khác không đủ chứng minh cụm hiện tại có API đó.

## 2. Hiểu đúng Group, Version, Kind và Resource

Một đối tượng Kubernetes thường khai báo:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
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
```

Đây là ví dụ minh họa cú pháp. Namespace `demo` phải có thật và các quyền/policy phù hợp trước khi triển khai.

| Thành phần | Trong ví dụ | Ý nghĩa |
| --- | --- | --- |
| **API group** | `apps` | Nhóm API chứa tài nguyên Deployment |
| **Version** | `v1` | Phiên bản biểu diễn API trong group |
| **`apiVersion`** | `apps/v1` | Tổ hợp group và version mà manifest yêu cầu |
| **`kind`** | `Deployment` | Kiểu đối tượng trong API, viết dạng số ít, chữ hoa theo quy ước |
| **Resource name** | `deployments` | Tên collection ở dạng số nhiều; dùng trong đường dẫn REST và thường dùng với `kubectl get` |
| **Short name** | `deploy` | Alias tiện dùng do API công bố; không phải phần bắt buộc của manifest |
| **Scope** | Namespaced | Deployment tồn tại trong một namespace |
| **Object name** | `web` | Tên thực thể trong namespace, ghi ở `metadata.name` |

### 2.1. Core API group có cách viết đặc biệt

Tài nguyên thuộc **core/legacy group** như Pod, Service, ConfigMap và Secret sử dụng **`apiVersion: v1`**, *không* phải `core/v1`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
```

Đường API của core group là `/api/v1`; các API group có tên thường ở đường `/apis/<group>/<version>`, ví dụ `/apis/apps/v1`.

### 2.2. Những nhóm thường gặp

| Kind | `apiVersion` thường gặp | Phạm vi điển hình | Liên hệ vận hành |
| --- | --- | --- | --- |
| Pod, Service, ConfigMap, Secret, PersistentVolumeClaim | `v1` | Namespace | Workload cơ bản, mạng, cấu hình và volume claim |
| Namespace, Node, PersistentVolume | `v1` | Cluster | Phân vùng logic, sức chứa node, volume cấp cluster |
| Deployment, ReplicaSet, StatefulSet, DaemonSet | `apps/v1` | Namespace | Điều phối replica, cập nhật và phân phối workload |
| Job, CronJob | `batch/v1` | Namespace | Batch và công việc định kỳ |
| Ingress, NetworkPolicy | `networking.k8s.io/v1` | Namespace | Điều hướng HTTP/HTTPS và kiểm soát kết nối |
| HorizontalPodAutoscaler | `autoscaling/v2` | Namespace | Điều chỉnh số replica theo metric |
| Role, RoleBinding | `rbac.authorization.k8s.io/v1` | Namespace | Cấp quyền trong namespace |
| ClusterRole, ClusterRoleBinding | `rbac.authorization.k8s.io/v1` | Cluster | Cấp quyền ở phạm vi cluster hoặc ràng buộc quyền |
| StorageClass | `storage.k8s.io/v1` | Cluster | Khai báo lớp cung cấp lưu trữ |
| CustomResourceDefinition | `apiextensions.k8s.io/v1` | Cluster | Đăng ký loại tài nguyên mở rộng |

Đây là **các ví dụ phổ biến**, không phải cam kết mọi version trên đều khả dụng ở mọi cluster. Hãy sử dụng discovery của cluster cụ thể để xác nhận.

### 2.3. Namespaced và cluster-scoped

- Với resource **namespaced**, danh tính đối tượng được phân biệt bởi **namespace + tên**. `kubectl -n team-a get deployments` chỉ tìm Deployment trong `team-a`.
- Resource **cluster-scoped** không thuộc một namespace, ví dụ Node và Namespace. Không đặt `metadata.namespace` vào manifest Node.
- Một tên có thể lặp lại ở nhiều namespace khác nhau; đừng giả định `-A` áp dụng được cho mọi resource.

## 3. Xác nhận mình đang hỏi đúng cluster

Trước khi khám phá API, kiểm tra ngữ cảnh kết nối:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl version
```

`kubectl version` cung cấp thông tin client/server nếu truy cập thành công; nó **không thay thế** discovery vì cluster có thể cài CRD hoặc bật/tắt API độc lập với phiên bản Kubernetes cơ bản. Các lệnh khám phá và đọc schema sau đây mặc định là **read-only**; tuy nhiên kết quả vẫn phụ thuộc danh tính và quyền truy cập API server.

Khi thực hành trên nhiều cluster (development, staging, production), nên ghi lại context trước mỗi thao tác thay đổi tài nguyên. Nếu không kết nối được API server, phải sửa kubeconfig, DNS, TLS hoặc quyền trước khi kết luận một API bị thiếu.

## 4. Liệt kê resource bằng `kubectl api-resources`

### 4.1. Khám phá toàn bộ resource được công bố

```bash
kubectl api-resources
```

Một bảng đầu ra thường có những cột tương tự:

```text
NAME           SHORTNAMES   APIVERSION   NAMESPACED   KIND
pods           po           v1           true         Pod
services       svc          v1           true         Service
deployments    deploy       apps/v1      true         Deployment
nodes          no           v1           false        Node
```

Các dòng này **chỉ là đầu ra minh họa**; danh sách, short name và thứ tự thực tế lấy từ cluster bạn truy vấn. Ý nghĩa các cột:

| Cột | Dùng để trả lời |
| --- | --- |
| `NAME` | Tên resource collection dùng với `kubectl get`, ví dụ `deployments` |
| `SHORTNAMES` | Bí danh được công bố (nếu có), như `deploy` và `po` |
| `APIVERSION` | Group/version được discovery công bố cho resource |
| `NAMESPACED` | `true` nếu resource có namespace, `false` nếu là cluster scope |
| `KIND` | Giá trị `kind` cho manifest và đối tượng API |

### 4.2. Lọc theo group, scope và verb

```bash
# Chỉ tài nguyên trong API group apps
kubectl api-resources --api-group=apps

# Những resource namespaced
kubectl api-resources --namespaced=true

# Những resource cấp cluster
kubectl api-resources --namespaced=false

# Resource công bố hỗ trợ động từ list
kubectl api-resources --verbs=list

# Xem thêm verbs, categories và các thông tin từ discovery
kubectl api-resources -o wide
```

Các option này **lọc theo mô tả API**, không lọc theo quyền RBAC của người dùng. Ví dụ, `deployments` có thể xuất hiện trong danh sách nhưng `kubectl get deployments -A` vẫn trả `Forbidden` nếu tài khoản thiếu quyền `list` tương ứng.

### 4.3. Chọn đúng resource khi tên dễ gây nhầm

Trong cluster có CRD, tên Kind hoặc tên viết tắt có thể giống nhau ở các API group. Nên chỉ rõ group khi cần, ví dụ:

```bash
kubectl api-resources --api-group=apps
kubectl get deployments.apps -n default
```

`deployments.apps` chỉ định resource `deployments` của group `apps`. Cú pháp này tránh phụ thuộc vào suy đoán của alias/short name. Nếu resource thật thuộc extension khác, thay group bằng group mà discovery trả về.

**Không có resource trong bảng** có thể vì chưa cài CRD/APIService, API version chưa được phục vụ hoặc discovery gặp lỗi. Hãy kiểm tra context, khả năng truy cập và các API endpoint trước khi sửa manifest.

## 5. Tìm group/version được cluster hỗ trợ

### 5.1. Dùng `kubectl api-versions`

```bash
kubectl api-versions
```

Đầu ra là tập các **group/version** được công bố, có thể gồm:

```text
v1
apps/v1
batch/v1
networking.k8s.io/v1
rbac.authorization.k8s.io/v1
```

Đây là ví dụ, không phải đầu ra được bảo đảm. Kiểm tra chính xác version cần dùng trước khi áp dụng manifest, chẳng hạn `autoscaling/v2` có trong danh sách của cluster mục tiêu hay không.

### 5.2. Đọc các endpoint discovery trực tiếp

`kubectl get --raw` gọi đường dẫn API bằng thông tin kết nối và xác thực từ kubeconfig hiện tại:

```bash
# Khám phá core group
kubectl get --raw /api
kubectl get --raw /api/v1

# Khám phá các nhóm có tên
kubectl get --raw /apis
kubectl get --raw /apis/apps/v1
```

Trong phản hồi khám phá một group, bạn thường thấy thông tin phiên bản được công bố và `preferredVersion`. Trong phản hồi một group/version, trường `resources` mô tả các resource, `kind`, `namespaced` và những động từ API như `get`, `list`, `create` (tùy loại tài nguyên).

Nếu có `jq` trên máy, có thể lọc tài nguyên từ dữ liệu `/apis/apps/v1` để tránh đọc toàn bộ JSON:

```bash
kubectl get --raw /apis/apps/v1 \
  | jq -r '.resources[] | [.name, .kind, (.namespaced | tostring)] | @tsv'
```

`jq` ở đây là công cụ **tùy chọn**, không phải điều kiện của Kubernetes. Một số resource đặc biệt có đường dẫn dạng `deployments/status` hoặc `deployments/scale`, đại diện cho *subresource*, không phải Kind độc lập để khai báo như Deployment.

### 5.3. Preferred, served và storage version khác nhau

| Khái niệm | Diễn giải |
| --- | --- |
| **Preferred version** | Phiên bản group được discovery gợi ý để client lựa chọn mặc định |
| **Served version** | Phiên bản API server **nhận và trả** request trên đường tương ứng; chỉ sử dụng khi cluster thực sự phục vụ |
| **Storage version** | Phiên bản biểu diễn nội bộ khi lưu tài nguyên vào hệ thống lưu trữ; không nhất thiết trùng `apiVersion` người dùng gửi |
| **Deprecated version** | Phiên bản vẫn có thể được phục vụ nhưng đã có lịch trình thay thế/xóa; cần theo dõi cảnh báo |
| **Removed/disabled version** | Phiên bản không còn được API server phục vụ trong cluster đích; manifest sử dụng nó sẽ không ánh xạ được tới API mong muốn |

Với **CRD**, `spec.versions[]` có các thuộc tính `served` và `storage`; `status.storedVersions` cho biết các storage version liên quan dữ liệu đã được ghi. Khi thay đổi version và cơ chế conversion, có thể cần quy trình **storage version migration**. Không tự coi việc đổi chuỗi `apiVersion` trong YAML là đã di chuyển được dữ liệu lưu trữ.

**Quan trọng:** `v1`, `v1beta1` và `v1alpha1` trong tên version nói về cấp độ ổn định API theo quy ước Kubernetes, không phải số thứ tự phiên bản ứng dụng hay bản Kubernetes đang chạy. Đừng suy ra một API cụ thể đã được hỗ trợ chỉ từ cách đặt tên.

## 6. Tra schema và mô tả field bằng `kubectl explain`

### 6.1. Bắt đầu từ Kind rồi đi xuống từng cấp

`kubectl explain` sử dụng thông tin schema API (OpenAPI) mà kubectl lấy từ cluster:

```bash
# Kind Deployment và danh sách field cấp cao
kubectl explain deployment

# Spec của Deployment
kubectl explain deployment.spec

# Một field lồng nhau
kubectl explain deployment.spec.strategy

# Pod template và containers
kubectl explain deployment.spec.template.spec.containers
```

Kết quả thường cung cấp mô tả, loại dữ liệu (string, integer, object, array...), các field con và đôi khi thông tin bắt buộc. Ví dụ, với Deployment:

- `spec.replicas` là số replica mong muốn.
- `spec.selector` chọn những Pod thuộc Deployment và phải phù hợp nhãn Pod template.
- `spec.template` mô tả Pod được tạo.
- `spec.strategy` mô tả cách cập nhật Pod.

**Không phải mọi giá trị/ràng buộc nghiệp vụ đều được thể hiện đầy đủ trong phần mô tả của `explain`.** Một số điều kiện phụ thuộc vào validation server, admission webhook, feature gate hoặc controller.

### 6.2. Chỉ định phiên bản API để tránh hiểu nhầm

```bash
kubectl explain deployment.spec --api-version=apps/v1
kubectl explain service.spec.ports --api-version=v1
kubectl explain horizontalpodautoscaler.spec --api-version=autoscaling/v2
```

Nếu lệnh cuối thất bại vì không tìm thấy resource/schema, kiểm tra discovery và các phiên bản HPA được cluster thực sự phục vụ trước. **Không dùng schema của `autoscaling/v2` để xác nhận một manifest `autoscaling/v1`**: cách biểu diễn metric và các field có thể khác nhau giữa các phiên bản.

Khi muốn xem sâu toàn bộ cấu trúc, có thể thêm `--recursive`:

```bash
kubectl explain deployment.spec --api-version=apps/v1 --recursive
```

Đầu ra đệ quy có thể dài; dùng truy vấn path cụ thể để xác minh field quan trọng trong các bài thực hành. Với CRD, khả năng hiển thị field phụ thuộc việc CRD/extension có công bố schema tương thích cho công cụ hay không.

### 6.3. OpenAPI endpoint hữu ích khi cần kiểm tra sâu

API server công bố tài liệu schema OpenAPI. Ở những cluster hỗ trợ, có thể khám phá tập tài liệu OpenAPI v3 bằng:

```bash
kubectl get --raw /openapi/v3
```

Phản hồi chứa đường dẫn tới các tài liệu theo group/version; client có thể tải tài liệu tương ứng để kiểm tra schema chi tiết. Một số môi trường/công cụ cũ sử dụng endpoint OpenAPI v2:

```bash
kubectl get --raw /openapi/v2
```

Nội dung OpenAPI có thể rất lớn. Thông thường, `kubectl explain` đủ cho nhu cầu tra field; dùng OpenAPI khi cần viết công cụ sinh/kiểm tra manifest hoặc chẩn đoán thông tin schema. OpenAPI mô tả tài nguyên được công bố, **không thay thế** quá trình authorization/admission trong request thực tế.

## 7. Kiểm tra manifest trên server mà không lưu tài nguyên

Sau khi tìm được API group/version và schema, bước tiếp theo là hỏi API server có chấp nhận bản khai báo dự kiến hay không.

### 7.1. Manifest minh họa

Lưu nội dung sau thành `schema-check.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: schema-review-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: schema-review-demo
  template:
    metadata:
      labels:
        app: schema-review-demo
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
```

Không khai báo namespace trong file để chủ động chọn namespace qua tham số `-n`. Ví dụ sử dụng namespace `default`, nhưng nếu tổ chức cấp namespace riêng, hãy thay `default` bằng namespace mà bạn được phép dùng.

### 7.2. Kiểm tra theo hai cấp

```bash
# Kiểm tra schema từ phía client; có thể cần tải thông tin OpenAPI
kubectl -n default apply --dry-run=client -f schema-check.yaml

# Gửi request dry-run tới API server, không lưu Deployment
kubectl -n default apply --dry-run=server -f schema-check.yaml
```

| Chế độ | Tác dụng | Giới hạn |
| --- | --- | --- |
| `--dry-run=client` | Chuẩn bị và kiểm tra thao tác trên client, không tạo đối tượng trên server | Không kiểm tra đầy đủ admission/policy của cluster |
| `--dry-run=server` | Yêu cầu API server xử lý validation, authentication/authorization và admission ở chế độ dry-run; **không lưu đối tượng vào cluster** | Có thể bị từ chối nếu thiếu quyền hoặc webhook không hỗ trợ dry-run; không chạy scheduler, pull image hay probe ứng dụng |

Nếu bản dry-run client thành công nhưng server báo `Forbidden`, không nên kết luận manifest sai schema: có thể là người dùng thiếu `create`/`patch` hoặc bị policy chặn. Nếu server báo field không hợp lệ, hãy tra schema chính xác theo group/version rồi sửa manifest.

**Phân biệt validation với readiness:** server-side dry-run chỉ xác nhận request ở lớp API/admission. Nó không chứng minh image tồn tại, Pod có thể xếp lịch, đủ tài nguyên node, volume mount được hoặc Service có endpoint Ready.

### 7.3. Kiểm tra field bị viết sai

Giả sử bạn viết nhầm trong Deployment:

```yaml
spec:
  replica: 3   # sai: Deployment sử dụng "replicas"
```

Một công cụ có thể báo field `replica` không được nhận diện hoặc bị loại bỏ tùy chế độ kiểm tra và cấu hình server. Cách xử lý:

1. Xác nhận `apiVersion` và `kind` qua `kubectl api-resources`.
2. Chạy `kubectl explain deployment.spec --api-version=apps/v1`.
3. Đổi `replica` thành `replicas` và kiểm tra lại bằng `--dry-run=server`, ưu tiên cơ chế field validation nghiêm ngặt khi cluster/kubectl hỗ trợ.

**Không dựa vào việc không có thông báo lỗi** để khẳng định mọi field đã được áp dụng. Khi server hỗ trợ, có thể dùng `--validate=strict` để yêu cầu kiểm tra chặt chẽ các field được khai báo:

```bash
kubectl -n default apply --dry-run=server \
  --validate=strict -f schema-check.yaml
```

Độ chặt và cách báo lỗi phụ thuộc phiên bản client/server và hỗ trợ server-side field validation. Đối với CRD, hãy kiểm tra schema được CRD công bố và các policy/admission liên quan.

## 8. Tìm hiểu CRD và API extension

**CustomResourceDefinition (CRD)** cho phép đăng ký loại tài nguyên mới. Ví dụ, một operator quản lý certificate có thể định nghĩa `kind: Certificate` với `apiVersion: cert-manager.io/v1`. Kubernetes cơ bản **không mặc định** chứa mọi CRD của các operator.

Nếu cluster đã cài extension tương ứng và bạn có quyền khám phá:

```bash
# Tìm resource thuộc group mở rộng
kubectl api-resources --api-group=cert-manager.io

# Liệt kê các group/version được phục vụ
kubectl api-versions

# Tìm schema của Kind trong group/version thực tế có sẵn
kubectl explain certificates.spec --api-version=cert-manager.io/v1
```

Nếu được cấp quyền đọc CRD, có thể kiểm tra metadata và các phiên bản được khai báo:

```bash
kubectl get crd
kubectl get crd certificates.cert-manager.io \
  -o jsonpath='{.spec.group}{"\n"}{range .spec.versions[*]}{.name}{" served="}{.served}{" storage="}{.storage}{"\n"}{end}'
```

Ví dụ trên chỉ áp dụng **nếu** có CRD `certificates.cert-manager.io`. Không tự cài operator hoặc CRD lên cluster production chỉ để thử lệnh. Với một CRD thực tế khác, thay tên resource/group bằng giá trị lấy từ discovery.

### CRD khác gì với API server tích hợp?

- CRD mở rộng API bằng cách đăng ký resource và schema; controller/operator độc lập thường đảm nhiệm hành vi reconcile thực tế.
- Một extension còn có thể dùng **aggregated API server** được đăng ký qua `APIService` thay vì CRD. Discovery có thể liệt kê resource của cả hai cách.
- Một resource xuất hiện trong discovery **không bảo đảm** operator/controller tương ứng đang hoạt động khỏe. Request có thể được API chấp nhận nhưng status không hội tụ; cần quan sát controller và sự kiện.

## 9. Những lỗi thường gặp và cách khoanh vùng

| Thông báo/triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| `no matches for kind "..." in version "..."` | Sai `apiVersion`/`kind`; thiếu CRD; API version không được phục vụ; lỗi discovery | `kubectl api-resources`, `kubectl api-versions`, `kubectl get --raw /apis` |
| `the server could not find the requested resource` | Sai đường API, group/version không được phục vụ hoặc extension không khả dụng | Kiểm tra URL discovery và extension/APIService liên quan |
| `unknown field "spec...."` | Sai tên field hoặc field không có ở version đã khai báo | `kubectl explain ... --api-version=...`, OpenAPI và server dry-run |
| `strict decoding error` | Server không nhận một hoặc nhiều field | Xác định đường field lỗi, so với schema đúng version |
| `Forbidden` | RBAC hoặc policy từ chối request | `kubectl auth can-i`, namespace, Events/response server |
| `Unauthorized` | Credential hoặc xác thực API thất bại | Kubeconfig, token, certificate, thời hạn credential |
| `resource mapping not found` | Client không ánh xạ được Kind/group/version tới resource qua discovery | Xác minh API được phục vụ, CRD đã cài và discovery không lỗi |
| API hiện trong `api-resources` nhưng `get` bị từ chối | Discovery và quyền truy cập resource là hai lớp khác nhau | Kiểm tra `kubectl auth can-i get/list ...` và RBAC |
| API version cũ biến mất sau nâng cấp cluster | Phiên bản bị ngừng phục vụ hoặc extension thay đổi | Đối chiếu API hiện có, lộ trình deprecated/removed, migration manifest và dữ liệu |
| `kubectl explain` không có field của CRD | CRD không cung cấp schema chi tiết cho field đó, hoặc client/endpoint schema hạn chế | Kiểm tra CRD schema/OpenAPI và tài liệu của operator |

### 9.1. RBAC không giống hỗ trợ API

Giả sử `kubectl api-resources` cho thấy `secrets` là resource namespaced nhưng:

```bash
kubectl auth can-i list secrets -n default
kubectl auth can-i create deployments.apps -n default
```

Lệnh có thể trả `no` vì danh tính hiện tại không được phép. Việc danh sách resource được công bố không cấp thêm bất kỳ quyền truy cập dữ liệu nào. Đừng dùng quyền cluster-admin để “lách” sai sót trong quy trình thử nghiệm; hãy yêu cầu vai trò đúng phạm vi công việc.

### 9.2. Lỗi version sau nâng cấp

Giả sử manifest cũ dùng:

```yaml
apiVersion: extensions/v1beta1
kind: Ingress
```

Trên cluster Kubernetes hiện đại, version đó đã bị loại bỏ. Không thể sửa bằng cách tăng số replica hay khởi động lại Pod; cần chuyển manifest sang API Ingress được cluster phục vụ (thường là `networking.k8s.io/v1`) và **kiểm tra lại cấu trúc schema**. Ví dụ, biểu diễn backend của Ingress đã thay đổi qua các thế hệ API; đổi riêng dòng `apiVersion` có thể chưa đủ.

Kiểm tra trước khi triển khai:

```bash
kubectl api-resources --api-group=networking.k8s.io
kubectl explain ingress.spec --api-version=networking.k8s.io/v1
```

Tương tự, khi chuyển HPA giữa các version, cần xác minh các field `metrics` và các cấu trúc tương ứng. Với hệ thống có CRD, hãy đọc quy trình nâng cấp operator, conversion webhook và lưu trữ trước khi sửa phiên bản API.

## 10. Quy trình đề xuất khi làm việc với tài nguyên chưa quen

Thay vì nhớ mọi Kind và field, hãy dùng một chuỗi kiểm chứng có thể lặp lại:

1. **Đúng cluster:** kiểm tra `kubectl config current-context` và kết nối API server.
2. **Đúng resource:** chạy `kubectl api-resources` hoặc lọc theo group/scope để xác định `NAME`, `KIND` và `NAMESPACED`.
3. **Đúng version:** chạy `kubectl api-versions`, cần thì `kubectl get --raw /apis/<group>/<version>`.
4. **Đúng field:** chạy `kubectl explain <kind>.<field> --api-version=<group/version>` và kiểm tra schema sâu hơn khi cần.
5. **Đúng quyền:** hỏi `kubectl auth can-i` đối với namespace/verb mục tiêu.
6. **Đúng yêu cầu API:** chạy `kubectl apply --dry-run=server -f <manifest>` với chế độ validation phù hợp.
7. **Đúng trạng thái thực tế sau triển khai:** chỉ sau khi được phép triển khai, kiểm tra `kubectl get`, `describe`, Events, status/conditions và luồng traffic; API hợp lệ không bảo đảm ứng dụng Ready.

### Ví dụ truy vấn nhanh khi cần sửa một Deployment

```bash
kubectl config current-context
kubectl api-resources --api-group=apps
kubectl api-versions
kubectl explain deployment.spec.strategy --api-version=apps/v1
kubectl auth can-i update deployments.apps -n default
kubectl -n default apply --dry-run=server \
  --validate=strict -f schema-check.yaml
```

Lệnh `can-i update` chỉ kiểm tra verb `update`, trong khi `kubectl apply` còn có thể yêu cầu các verb khác tùy resource đã tồn tại, cách apply và quyền hiện có. Luôn kiểm tra **đúng hành động** định thực hiện.

## 11. Bài tập tự kiểm tra

1. Trong manifest `apiVersion: apps/v1`, `kind: Deployment`, đâu là group và đâu là version? Tên resource dùng khi gọi REST API thường là gì?
2. Vì sao `kubectl api-resources` nhìn thấy `secrets` nhưng `kubectl get secrets -n team-a` vẫn có thể trả `Forbidden`?
3. Cách nào giúp biết Service là namespaced hay cluster-scoped mà không dựa vào trí nhớ?
4. Tại sao không thể kết luận CRD `certificates.cert-manager.io` tồn tại chỉ vì đã thấy ví dụ `Certificate` trong tài liệu?
5. Khi API group/version được liệt kê, điều đó có bảo đảm mọi field của manifest đều hợp lệ không? Dùng lệnh nào để kiểm chứng?
6. `--dry-run=server` thành công đã đủ chứng minh Deployment sẽ có hai Pod Ready chưa? Vì sao?
7. Khi chuyển Ingress từ `extensions/v1beta1` sang `networking.k8s.io/v1`, tại sao sửa mỗi giá trị `apiVersion` có thể gây lỗi?
8. Một CRD công bố hai version, trong đó một version `served: true` và `storage: false`. Client có thể dùng version đó thế nào, và vì sao cần quan tâm storage version?

**Gợi ý trả lời:** (1) `apps` là group, `v1` là version, resource là `deployments`. (2) Discovery không thay thế authorization. (3) Xem cột `NAMESPACED` từ `kubectl api-resources`. (4) CRD do extension cài đặt; phải hỏi cluster đích. (5) Không; dùng `kubectl explain`, OpenAPI và server-side dry-run. (6) Không; scheduler, image pull, runtime, probes và network còn là các chặng khác. (7) Schema backend/path đã thay đổi; phải cập nhật field phù hợp. (8) Client có thể gọi API version được phục vụ; storage version là cách đối tượng được lưu, cần chú ý conversion/migration khi nâng cấp.

**Chuỗi cần ghi nhớ:** **Context → API discovery → group/version/Kind → schema → RBAC/admission → server dry-run → kiểm tra trạng thái thật**. Nắm chuỗi này giúp bạn lựa chọn manifest tương thích với **cụm đang vận hành**, tránh lỗi do phiên bản API, namespace hoặc field không phù hợp và xử lý sự cố có căn cứ.
