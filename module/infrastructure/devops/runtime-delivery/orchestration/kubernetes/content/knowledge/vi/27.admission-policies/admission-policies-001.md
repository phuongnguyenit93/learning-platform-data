# Phân biệt mutating admission với validating admission

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

Chương **Admission và chính sách** đặt một lớp kiểm soát quan trọng giữa việc **người dùng có quyền gửi request** và việc **object được lưu trong Kubernetes API**. Bài học này phân biệt hai loại xử lý cốt lõi:

- **Mutating admission:** có thể **sửa hoặc bổ sung object** đang được gửi lên API server, ví dụ đặt tài nguyên mặc định, gắn label/annotation hay inject một sidecar theo thiết kế.
- **Validating admission:** kiểm tra object/request có tuân thủ chính sách không, rồi **cho phép hoặc từ chối**; không được dùng để sửa object.

Sau bài học, bạn có thể:

1. Vẽ lại luồng cơ bản **authentication → authorization → mutating admission → validating admission → persistence**, phân biệt với API defaulting và schema validation.
2. Mô tả rõ input/output của mutating webhook so với validating webhook; biết mutating webhook **cũng có thể từ chối**, nhưng validating webhook **không thể mutate**.
3. Phân biệt những thành phần built-in như `LimitRanger`, `ResourceQuota`, `PodSecurity` với dynamic admission webhooks và chính sách CEL.
4. Hiểu `MutatingWebhookConfiguration`, `ValidatingWebhookConfiguration`, `AdmissionReview`, `JSONPatch`, `ValidatingAdmissionPolicy` và `ValidatingAdmissionPolicyBinding`.
5. Giải thích `failurePolicy`, `timeoutSeconds`, `sideEffects`, `namespaceSelector`, `objectSelector`, `matchPolicy`, `matchConditions` và tác động đến tính sẵn sàng API server.
6. Biết vì sao webhook mutation cần **idempotence**, không dựa vào thứ tự gọi; khi nào `reinvocationPolicy: IfNeeded` có ích nhưng không phải bảo đảm gọi đúng một lần.
7. Dùng `kubectl apply --dry-run=server -o yaml` để phân biệt **đối tượng sau mutation** với **request bị validation từ chối**, không làm thay đổi workload production.
8. Thiết kế quy trình rollout chính sách theo hướng **audit/warn → canary → deny**, chừa đường khôi phục an toàn cho control plane và system workloads.

> **An toàn:** Lab chỉ tạo một namespace và một `LimitRange` trong môi trường được phép, sử dụng **server-side dry-run** với Pod chứa dữ liệu giả; không cài webhook cluster-scoped, không tắt admission plugins, không dùng `failurePolicy: Ignore` trên hệ thống thật để né lỗi và không chỉnh policy áp dụng lên namespace hệ thống khi chưa có owner/phê duyệt.

## 1. Admission là gì và nằm ở đâu trong Kubernetes API?

Khi một client chạy:

```bash
kubectl apply -f app.yaml
```

API server không lưu YAML nguyên văn ngay lập tức. Nó xử lý request, xác định danh tính, kiểm tra quyền, giải mã/default/kiểm tra object theo API, chạy các cơ chế admission tương ứng, rồi mới ghi thay đổi hợp lệ vào storage trạng thái cluster.

Một mô hình đơn giản hóa:

```mermaid
flowchart TD
    A["kubectl / controller / SDK\nCREATE, UPDATE, PATCH..."]
    B["kube-apiserver\nAuthentication"]
    C["Authorization\nRBAC và authorizer khác"]
    D["Decode / defaulting / conversion\nvà các kiểm tra API phù hợp"]
    E["Mutating admission\nbổ sung/sửa object hoặc deny"]
    F["Validating admission\nallow hoặc deny"]
    G["Persistence\nlưu object đã được chấp nhận"]
    H["Response\nobject hoặc lỗi"]
    X["Forbidden / Invalid / Denied"]
    A --> B --> C --> D --> E --> F --> G --> H
    B -. "thất bại" .-> X
    C -. "không đủ quyền" .-> X
    D -. "schema/format lỗi" .-> X
    E -. "bị từ chối" .-> X
    F -. "vi phạm chính sách" .-> X
```

**Lưu ý về sơ đồ:** Đây là **mô hình khái niệm**, không phải liệt kê chính xác mọi bước nội bộ API server theo thứ tự tuyệt đối. Việc decode, API defaulting, conversion, chuẩn hóa, admission, field validation và storage có nhiều chi tiết theo resource/version/operation. Điểm cần nhớ: **mutation xảy ra trước pha validation admission**, và cả hai hoạt động **sau khi request đã qua những kiểm tra xác thực/phân quyền cần thiết**.

### 1.1. Admission không phải authentication

Authentication xác định **ai gọi API**:

```text
system:serviceaccount:payments:processor
user@example.invalid
system:kube-controller-manager
```

Admission không tạo Kubernetes identity cho caller. Một webhook có thể nhận thông tin requester trong `AdmissionReview.request.userInfo` để quyết định chính sách, nhưng nó **không thay thế** việc API server xác thực credentials.

### 1.2. Admission không phải RBAC authorization

Authorization quyết định **caller được làm action trên resource đó hay không**.

Ví dụ:

```text
User alice được RBAC cho phép create Pods trong namespace team-a.
Admission policy yêu cầu Pod không chạy privileged.

alice gửi Pod privileged:
  Authentication: PASS
  RBAC authorization: PASS
  Admission validation: DENY
  Kết quả: Pod không được tạo.
```

RBAC **cho phép gửi yêu cầu** không có nghĩa policy admission phải chấp nhận nội dung. Ngược lại, admission không nên được xem là cách “cấp thêm quyền RBAC” khi caller chưa được phép.

### 1.3. Admission không phải scheduler

Admission kiểm tra hoặc mutate **API object**, không chọn node thực thi Pod. Scheduler xét node resources, taints/tolerations, affinity, topology và những ràng buộc khác sau khi Pod được tạo.

Ví dụ:

```text
Mutating admission đặt CPU request = 500m.
Validating admission xác nhận request hợp lệ theo policy.
Pod được lưu.
Scheduler vẫn có thể không tìm được node đủ allocatable CPU.
Pod ở Pending với FailedScheduling.
```

Một admission allow không bảo đảm workload **Ready** hay ứng dụng hoạt động.

### 1.4. Admission không phải reconciliation controller

Admission đánh giá request tại thời điểm nó đi qua API server; nó không mặc nhiên quay lại kiểm tra và **sửa toàn bộ object cũ** đã tồn tại trước khi policy được tạo. Một Deployment cũ có Pod vi phạm policy có thể tiếp tục chạy cho đến khi được cập nhật/tạo lại hoặc bị controller/policy engine có cơ chế kiểm tra nền riêng xử lý.

**Đừng nhầm** admission enforcement tại create/update với background audit hay drift remediation của một policy engine — các tính năng này tùy công cụ và cấu hình.

## 2. Sự khác nhau ở input, output và thời điểm

| Tiêu chí | Mutating admission | Validating admission |
| --- | --- | --- |
| Mục tiêu | **Chuẩn hóa/bổ sung/sửa** object trước khi lưu | **Đánh giá chấp nhận/từ chối** object/request |
| Tác động tới object | Có thể tạo patch/thay đổi theo cơ chế được hỗ trợ | **Không được sửa** object |
| Có thể deny request? | **Có**, mutating admission cũng có thể từ chối | **Có**, đây là tác dụng chính |
| Vai trò trong luồng | Diễn ra trước validating admission | Diễn ra sau các mutation admission tương ứng |
| Trường hợp điển hình | Thêm labels, resource defaults, inject sidecar | Cấm privileged Pod, kiểm tra registry, ràng buộc team labels |
| Hậu quả khi lỗi | Có thể không bổ sung được dữ liệu bắt buộc hoặc chặn admission | Có thể không xác thực policy hoặc chặn admission |
| API dynamic webhook | `MutatingWebhookConfiguration` | `ValidatingWebhookConfiguration` |
| Admission webhook response | `allowed`, có thể có `patch` kiểu `JSONPatch` | `allowed` / lý do deny, **không có mutation patch** |
| Idempotence | **Rất quan trọng**, vì có thể gọi lại hoặc gặp các webhook khác | Không cần idempotence của mutation, nhưng policy nên deterministic |
| Tối ưu phù hợp | Điền mặc định, thêm metadata an toàn | Enforce bất biến/guardrails, bảo vệ security boundary |
| Ví dụ built-in | `LimitRanger` có thể điền default requests/limits | `PodSecurity` và `ResourceQuota` có thể chặn request |

Điểm tinh tế: **mutating admission không đồng nghĩa “luôn sửa”**. Nó có thể để object nguyên trạng rồi allow, hoặc deny request. Còn **validating admission đúng nghĩa không trả patch để sửa object** — nếu muốn tự bổ sung nhãn, phải làm ở mutation/defaulting hoặc pipeline trước admission.

### 2.1. Ví dụ quy tắc “Pod phải có label team”

Yêu cầu:

```text
Mọi Pod ứng dụng cần metadata.labels.team.
```

Có ít nhất hai phương án:

**Phương án A — mutation:**

```text
Pod gửi lên chưa có label team.
Mutating policy biết team sở hữu từ nguồn đáng tin cậy.
Policy thêm team=payments.
Validating policy kiểm tra label hợp lệ.
Kubernetes lưu Pod đã có label.
```

**Phương án B — validation thuần:**

```text
Pod gửi lên chưa có label team.
Validating policy từ chối với thông báo "missing team label".
Developer sửa manifest/GitOps.
Apply lại khi đủ label.
```

Hai phương án giải quyết cùng yêu cầu nhưng **ownership khác nhau**. Mutation giúp giảm thao tác lặp lại; validation bắt người dùng thể hiện ý định trong source of truth.

### 2.2. Tại sao không tự mutate giá trị nhạy cảm?

Một webhook tự gán:

```yaml
metadata:
  labels:
    security.example.invalid/trust-level: high
```

cho mọi Pod chỉ vì chúng nằm trong namespace nào đó có thể tạo nhầm **chỉ dấu tin cậy**. Những labels/annotations được các policy khác dùng để cấp quyền, chọn NetworkPolicy, định tuyến, bypass kiểm tra hoặc liên kết workload identity cần có **nguồn xác thực và validation chặt chẽ**.

Mutation chỉ nên tự điền giá trị **thực sự xác định được một cách đáng tin cậy** từ context và policy. Với security-sensitive fields, kiểm tra cuối bằng validation là rất quan trọng.

## 3. Những yêu cầu nào được admission xử lý?

Admission controllers liên quan đến các **thao tác thay đổi hoặc kết nối** theo API và plugin, điển hình:

- `CREATE`: tạo object mới.
- `UPDATE`: thay đổi object; thao tác patch thường được xử lý ở API server theo update path cho admission.
- `DELETE`: một số admission policies/webhooks có thể kiểm soát việc xóa theo các điều kiện áp dụng.
- `CONNECT`: một số subresources kết nối như exec/attach/portforward có semantics riêng.

Các request **`GET`, `LIST`, `WATCH` không đi qua admission như một cơ chế kiểm soát đọc**. Nếu muốn hạn chế đọc Secret, phải dùng RBAC/authorization, encryption, bảo vệ audit/runtime và các lớp tương ứng, **không** chỉ viết validating webhook cho Secret.

### 3.1. Admission ở API request, không phải file YAML trên đĩa

Ví dụ:

```bash
kubectl apply -f pod.yaml
kubectl apply --server-side -f pod.yaml
kubectl create -f pod.yaml
```

Các cách gửi có thể khác field management/conflict behavior, nhưng đối tượng sau đó vẫn được API server xử lý theo validation/admission áp dụng. Không có “lối tắt” qua admission chỉ vì dùng một cách `kubectl` khác.

**Không nhầm client-side dry-run với server-side dry-run:**

```bash
kubectl apply --dry-run=client -f pod.yaml -o yaml
kubectl apply --dry-run=server -f pod.yaml -o yaml
```

`--dry-run=client` giúp xử lý phía client, **không chứng minh admission server sẽ chấp nhận**. `--dry-run=server` gửi request tới API server, yêu cầu xử lý như admission mà **không persist** object nếu request và các webhooks cho phép dry-run.

### 3.2. Admission và subresources

Không phải mọi subresource giống nhau:

- `pods/exec`, `pods/attach` và `pods/portforward` thường được xử lý theo `CONNECT`.
- `pods/status` cập nhật trạng thái, không đồng nghĩa mutate Pod spec của developer.
- `deployments/scale` có API riêng và kết quả admission phụ thuộc tài nguyên/subresource được policy match.
- `serviceaccounts/token` có semantics cấp token; không nên coi webhook Pod CREATE sẽ tự chặn mọi TokenRequest.

**Đọc `rules.operations` và `resources` thật của policy**. Một webhook chỉ match `resources: ["pods"]` với `CREATE` không có nghĩa nó áp cho mọi subresource hay mọi controller.

### 3.3. Admission và controller-created objects

Một Deployment được tạo có thể kéo theo ReplicaSet/Pod được controller tạo sau đó:

```mermaid
flowchart LR
    U["Developer apply Deployment"]
    D["Deployment admitted"]
    C["Deployment/ReplicaSet controllers"]
    P["Pod CREATE request"]
    M["Mutating admission cho Pod"]
    V["Validating admission cho Pod"]
    S["Pod được lưu và schedule"]
    U --> D --> C --> P --> M --> V --> S
```

Nếu chỉ có validating policy match `pods`, Deployment **có thể tạo thành công** nhưng Pods do controller tạo **bị admission từ chối**. Kết quả Deployment không Ready, ReplicaSet Events báo FailedCreate. Đây là điểm thiết yếu khi troubleshooting.

## 4. Mutating admission: điền mặc định, chèn sidecar và chuẩn hóa object

### 4.1. Các use case hợp lý

Một mutating admission policy/webhook có thể:

1. Bổ sung nhãn owner/team theo ánh xạ được phê duyệt.
2. Gắn annotation cho audit/cost tracking.
3. Điền `resources.requests` và `resources.limits` mặc định trong giới hạn policy.
4. Inject sidecar/agent quan sát hoặc proxy khi ứng dụng/cluster cần.
5. Gắn volumes/volumeMounts và env vars cần thiết cho một integration đáng tin cậy.
6. Thêm scheduling hints hoặc runtime defaults có owner rõ ràng.
7. Chuẩn hóa pod template metadata theo policy công ty.

Điểm chung: webhook thay đổi **object được gửi**, nhưng vẫn phải giữ object hợp lệ, tôn trọng ownership và tránh làm ứng dụng không chạy.

### 4.2. Ví dụ default resource limits bằng LimitRange

Một `LimitRange` namespaced có thể khai báo:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: app
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "200m"
        memory: "128Mi"
```

Đây là manifest **minh họa**, không apply vào `app` production. Trong môi trường bật `LimitRanger` admission plugin, khi Pod không có resources, defaults có thể được **thêm vào container resources**. Sau đó admission còn có thể kiểm tra min/max, ResourceQuota và các chính sách khác.

**Điều đáng chú ý:** `LimitRanger` có **cả hành vi mutation (điền default) và validation (enforce giới hạn)**. Vì vậy không nên ép mọi built-in admission plugin vào hai nhóm hoàn toàn tách rời theo tên.

### 4.3. Mutating webhook thường trả JSONPatch

Kubernetes dynamic mutating webhook thường nhận `AdmissionReview` và có thể trả `response.patch` dạng **JSONPatch (RFC 6902) được base64 encode** cùng `patchType: JSONPatch`.

Ví dụ một Pod đã có:

```yaml
metadata:
  name: api
  namespace: app
  annotations:
    owner: "payments"
```

Webhook có thể sinh **nội dung JSONPatch trước khi encode**:

```json
[
  {
    "op": "add",
    "path": "/metadata/annotations/policy.example.invalid~1reviewed",
    "value": "true"
  }
]
```

Trong JSON Pointer, dấu `/` nằm trong **tên annotation** phải được escape thành `~1`. Patch này giả định `metadata.annotations` đã tồn tại, không thay thế toàn bộ map annotation hiện hữu. Khi viết webhook thật, phải xử lý trường hợp map chưa tồn tại và **tránh ghi đè field của controller khác**.

Mẫu response trên wire có dạng:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "example-request-123",
    "allowed": true,
    "patchType": "JSONPatch",
    "patch": "<base64-encoded-JSONPatch>"
  }
}
```

Giá trị `<base64-encoded-JSONPatch>` là **placeholder**, không phải patch hợp lệ để dùng trực tiếp; ở implementation thật phải encode mảng JSONPatch và trả đúng `request.uid` từ AdmissionReview. Nếu không cần mutate, webhook có thể trả `allowed: true` mà **không có patch**.

### 4.4. Mutating admission vẫn có thể từ chối request

Mặc dù mục tiêu chính là mutate, mutating webhook cũng có thể trả:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "example-request-123",
    "allowed": false,
    "status": {
      "message": "Mutation policy cannot safely handle this object"
    }
  }
}
```

Vì vậy câu “mutating chỉ sửa, validating mới deny” là **sai**. Sự khác nhau quan trọng là **mutating có thể đưa ra thay đổi object**; validating không có khả năng này.

### 4.5. Injection không luôn là thay đổi vô hại

Inject sidecar có thể ảnh hưởng:

- CPU/memory requests/limits và scheduling.
- Startup/readiness/liveness probes.
- Thứ tự khởi tạo các container, lifecycle hooks và termination.
- Network proxying, DNS, mTLS và traffic path.
- Pod Security restrictions, filesystem permissions.
- Volumes, projected tokens, ServiceAccounts và credentials.
- HPA resource utilization vì tổng CPU requests/usage của Pod thay đổi.

Không coi sidecar injection là “chỉ thêm một container”. Khi rollout một mutating webhook, cần **test ứng dụng, resource quotas, readiness và rollback**, không chỉ nhìn Pod YAML thay đổi.

### 4.6. Tại sao idempotence quan trọng?

Một mutation **idempotent** là khi chạy lại trên object đã được mutate, kết quả **không thay đổi tiếp một cách bất ngờ**.

Ví dụ tốt:

```text
Nếu annotation policy.example.invalid/reviewed chưa có:
  thêm reviewed=true.
Nếu đã có reviewed=true:
  không tạo patch.
```

Ví dụ xấu:

```text
Mỗi lần webhook chạy:
  thêm một sidecar cùng chức năng với tên mới
  hoặc tăng CPU request thêm 100m
```

Nếu webhook được gọi lại, mutation kiểu xấu có thể tạo duplicate sidecars, cấu hình sai hoặc tài nguyên ngày càng tăng. Điều này đặc biệt quan trọng vì trong chuỗi admission có thể có **nhiều mutating webhooks** cùng tác động một object.

## 5. Validating admission: kiểm tra ràng buộc và từ chối request không hợp lệ

### 5.1. Use case điển hình

Validation thích hợp cho các yêu cầu mà vi phạm phải được **phản hồi cho caller**, ví dụ:

- Pod không được chạy `privileged: true`.
- Images phải thuộc registry được phê duyệt.
- Không được dùng hostPath hoặc hostNetwork trừ ngoại lệ đã duyệt.
- Workload phải có labels bắt buộc.
- CPU/memory requests/limits phải nằm trong khoảng hợp lệ.
- Không được tạo `LoadBalancer` trong một số namespaces.
- Không được đặt Ingress annotation/method không phù hợp.
- Không được xóa resource có chủ sở hữu/protection policy khi chưa qua điều kiện.

Validation nên có **thông báo lỗi đủ rõ** để developer sửa YAML và không tiết lộ dữ liệu nhạy cảm trong output.

### 5.2. Ví dụ deny Pod privileged

Đối tượng gửi lên:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: privileged-demo
  namespace: team-a
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
```

Nếu namespace có validating admission policy cấm privileged containers, request bị từ chối. **Không apply manifest này vào production**, kể cả để “test policy”; kiểm tra trước bằng server-side dry-run trong namespace lab được phép.

Ví dụ response minh họa:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "example-request-456",
    "allowed": false,
    "status": {
      "message": "Privileged containers are not allowed in this namespace",
      "reason": "Forbidden",
      "code": 403
    }
  }
}
```

Webhook không đưa ra bản Pod đã sửa `privileged: false` rồi lưu; đó sẽ là mutation, **khác** validation.

### 5.3. Chọn sửa tự động hay từ chối

Giả sử công ty yêu cầu:

```text
Container phải khai báo cpu/memory requests.
```

**Mutation-oriented:** mặc định requests cho container thiếu field, giúp ứng dụng đơn giản hơn. Nhưng nếu mặc định quá thấp/cao, HPA CPU utilization, scheduler và quota có thể bị ảnh hưởng bất ngờ.

**Validation-oriented:** từ chối và yêu cầu team khai báo giá trị thực sau đo đạc. Dễ review trong GitOps nhưng tăng ma sát phát triển.

**Kết hợp:** mutation điền defaults **an toàn**; validation kiểm tra min/max, requests <= limits, policy môi trường, owner và những exceptions. Đây là mẫu thực tế thường phù hợp.

### 5.4. Validation diễn ra sau mutation, phải kiểm tra object cuối

Một policy validation có thể thấy **object đã bị mutate** bởi những webhook trước đó. Ví dụ:

```text
Input: Pod không có label owner.
Mutating webhook: gắn owner=team-a.
Validating policy: yêu cầu owner hợp lệ và không dùng label đặc quyền.
Final object: chỉ được lưu nếu toàn bộ validation phù hợp.
```

Nếu validation chỉ kiểm tra **input ban đầu** và bỏ qua thay đổi do mutation, một mutating webhook lỗi/cấu hình xấu có thể đưa field không hợp lệ vào object cuối. Do đó security invariant nên được **enforce ở validating stage**, không chỉ hy vọng mọi mutator luôn chạy đúng.

### 5.5. Validating admission không tự “sửa hộ”

Nếu validating webhook trả `allowed: true`, object được phép tiếp tục qua các kiểm tra còn lại, nhưng không nhận patch từ validating webhook. Không có cơ chế “validating response patch” tương đương mutating JSONPatch.

Nếu cần:

- **Mặc định:** dùng defaulting/mutation.
- **Chặn:** dùng validation.
- **Quay lại chỉnh object cũ đã lưu:** controller/reconciliation hoặc workflow migration có quyền và audit, **không** xem validation là bộ máy sửa object nền.

## 6. Built-in admission controllers, dynamic webhooks và CEL policy

### 6.1. Built-in admission controllers

API server có những admission plugins được cung cấp cùng Kubernetes. Một số ví dụ thường gặp:

| Plugin | Tác dụng minh họa | Kiểu hành vi |
| --- | --- | --- |
| `LimitRanger` | Đặt default requests/limits và enforce min/max theo `LimitRange` | **Mutation + validation** |
| `ResourceQuota` | Chặn tạo/thay đổi resource khi vượt quota namespace | Chủ yếu **validation/quota enforcement** |
| `PodSecurity` | Kiểm tra Pod theo Pod Security Standards với chế độ `enforce`/`audit`/`warn` | **Validation** theo policy |
| `ServiceAccount` | Gắn thông tin ServiceAccount/kiểm tra quan hệ cần thiết trong Pod admission | Có hành vi defaulting/validation tùy cơ chế |
| `DefaultStorageClass` | Chỉ định StorageClass mặc định cho PVC thiếu class theo điều kiện | **Mutation/defaulting** |

Danh sách và trạng thái enable của admission plugins phụ thuộc **kube-apiserver flags, distribution, version và cấu hình cluster**. Đừng khẳng định mọi cluster có mọi plugin đang bật chỉ vì Kubernetes hỗ trợ tên ấy.

### 6.2. Dynamic admission webhooks

Hai loại configuration thường thấy:

```text
MutatingWebhookConfiguration
    └── webhooks[] → HTTPS endpoint có quyền mutate/allow/deny

ValidatingWebhookConfiguration
    └── webhooks[] → HTTPS endpoint có quyền allow/deny
```

Một webhook là **HTTP(S) service thực** nhận `AdmissionReview` từ API server. Configuration object không phải webhook code. Tạo `MutatingWebhookConfiguration` trỏ tới một Service không tồn tại **không** cài tự động service đó; nếu `failurePolicy: Fail`, bạn có thể vô tình chặn API operations đang match.

Thông thường webhook server cần:

- TLS certificate được API server tin qua `clientConfig.caBundle` hoặc trust cấu hình tương ứng.
- Kubernetes Service / endpoint có thể được API server truy cập.
- Đúng `admissionReviewVersions`, content type và response schema.
- Đủ replicas, readiness, scaling, resource requests và disruption controls.
- Network path từ **control plane tới webhook** (khác với chỉ Pod-to-Pod).
- Logging/audit có kiểm soát: `AdmissionReview` có thể chứa **Secret values hoặc thông tin nhạy cảm** trong object.
- Policy owner, giới hạn phạm vi, rollout, rollback và monitoring.

### 6.3. CEL ValidatingAdmissionPolicy

Kubernetes cung cấp **`ValidatingAdmissionPolicy`** và **`ValidatingAdmissionPolicyBinding`** để diễn đạt nhiều quy tắc validation bằng **CEL (Common Expression Language)** trực tiếp trong cơ chế Kubernetes, không phải tự vận hành một HTTPS validating webhook cho mỗi rule.

Các điểm khác biệt quan trọng:

- **`ValidatingAdmissionPolicy`** mô tả điều kiện và biểu thức CEL.
- **`ValidatingAdmissionPolicyBinding`** chỉ định chính sách nào được áp, phạm vi áp và các `validationActions` như `Deny`, `Warn`, `Audit` theo API/phiên bản.
- CEL validation không tự sinh JSONPatch để sửa object.
- Policy/binding là tài nguyên **cluster-scoped**, dù có thể match namespace riêng.
- Phải kiểm tra cluster/version và API availability trước khi tạo.

`ValidatingAdmissionPolicy` đạt mức stable trong Kubernetes 1.30; trên cluster thực vẫn cần kiểm tra API/resource availability, quyền và cách phân phối Kubernetes quản lý tính năng.

### 6.4. Mutation bằng policy engine hoặc CEL tùy nền tảng

Một số nền tảng có các policy engines như Kyverno, Gatekeeper hoặc tính năng mutation bằng CEL/CRD tùy **phiên bản và cấu hình**. Không nên coi mọi cluster đã có cùng một loại `MutatingAdmissionPolicy` với schema và lifecycle giống nhau. Hãy đọc API thật trên cluster trước khi lựa chọn implementation.

Đối với mục tiêu của bài, hãy phân biệt **hành vi mutation/validation** trước, rồi mới chọn **cơ chế triển khai**: built-in plugin, webhook hay policy API/engine được hỗ trợ.

## 7. Ví dụ MutatingWebhookConfiguration — chỉ đọc, không apply

Ví dụ dưới đây là cấu trúc điển hình, **không hoàn chỉnh để vận hành**: Kubernetes Service, webhook server, CA certificate, endpoint và security review chưa được cung cấp. **Không áp nó lên cluster**, kể cả lab.

```yaml
# MINH HỌA CẤU TRÚC; KHÔNG APPLY.
apiVersion: admissionregistration.k8s.io/v1
kind: MutatingWebhookConfiguration
metadata:
  name: mutate-pods.policy.example.invalid
webhooks:
  - name: mutate-pods.policy.example.invalid
    admissionReviewVersions:
      - v1
    sideEffects: None
    timeoutSeconds: 3
    failurePolicy: Fail
    matchPolicy: Equivalent
    reinvocationPolicy: IfNeeded
    namespaceSelector:
      matchLabels:
        admission.example.invalid/managed: "true"
    rules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations:
          - CREATE
        resources:
          - pods
        scope: Namespaced
    clientConfig:
      service:
        name: policy-webhook
        namespace: policy-system
        path: /mutate-pods
        port: 443
      caBundle: BASE64_CA_CERT_PLACEHOLDER
```

### 7.1. Các trường quan trọng

| Field | Ý nghĩa | Rủi ro/câu hỏi khi vận hành |
| --- | --- | --- |
| `webhooks[].name` | Tên duy nhất theo định dạng DNS của webhook | Dùng cho audit/quan sát và truy vết |
| `admissionReviewVersions` | Phiên bản `AdmissionReview` webhook hỗ trợ | API server và server phải hiểu cùng version |
| `clientConfig.service` | Service/path/port được API server gọi qua HTTPS | Service thiếu endpoint/TLS lỗi có thể chặn request |
| `caBundle` | CA để API server xác minh TLS server | Chứng chỉ lỗi/hết hạn làm webhook unreachable |
| `rules.operations` | CREATE/UPDATE/DELETE/CONNECT nào được xem | Không match thao tác thì webhook không được gọi |
| `rules.resources` | Loại resource/subresource được match | `pods` khác `pods/exec` |
| `namespaceSelector` | Chọn namespace theo labels | Đừng dùng label tự chỉnh làm ranh giới security duy nhất |
| `objectSelector` | Chọn object theo labels, nếu cấu hình | Người gửi có thể thay label để né policy nếu không có lớp chặn |
| `matchPolicy` | `Equivalent` hoặc `Exact` theo matching của API | Version conversion/coverage phải được thử |
| `failurePolicy` | Fail hoặc Ignore khi webhook call lỗi theo semantics hỗ trợ | Fail có rủi ro availability; Ignore có rủi ro fail-open |
| `timeoutSeconds` | Giới hạn thời gian chờ webhook | Quá ngắn dễ timeout, quá dài làm API latency cao |
| `reinvocationPolicy` | Cho phép cân nhắc gọi lại mutating webhook | Mutation phải idempotent và không giả định thứ tự |
| `sideEffects` | Khai báo side effects/dry-run support | Sai khai báo có thể làm dry-run nguy hiểm hoặc bị từ chối |

**Không copy `BASE64_CA_CERT_PLACEHOLDER` vào policy thật:** phải có CA hợp lệ khớp certificate server, phương án rotate cert và network reachability. Một configuration hợp lệ cú pháp nhưng endpoint chưa hoạt động vẫn có thể làm create/update Pods fail.

### 7.2. Namespace selector không tự là cơ chế bảo mật

Ví dụ:

```yaml
namespaceSelector:
  matchLabels:
    admission.example.invalid/managed: "true"
```

Chỉ namespaces có label ấy được match. Nếu actor không đáng tin có quyền sửa namespace labels, họ có thể thay label làm scope policy đổi. Vì vậy muốn dùng label để enforce an toàn cần:

- Quản lý quyền `update/patch namespaces`.
- Kiểm soát label ownership và admission/authorization cho Namespace.
- Không cho app team tự đổi label policy enforcement.
- Có guardrail khác cho trường hợp Namespace không được label hoặc policy configuration bị xóa.

`namespaceSelector` giúp rollout theo phạm vi; **đừng giả định nó tự ngăn bypass**.

### 7.3. Object selector có thể bị né bằng label

`objectSelector` thường chọn object theo labels. Nếu người submit có quyền đặt/xóa labels trong object, họ có thể khiến object **không match** webhook. Do đó đây là công cụ tốt cho **opt-in mutation** hoặc test, nhưng không nên là hàng rào duy nhất để thực thi một chính sách bảo mật bắt buộc.

Với validation quan trọng, cần thiết kế matching dựa trên những thuộc tính caller không thể tự đổi, hoặc có policy khác kiểm soát chính thuộc tính lựa chọn đó.

### 7.4. Reinvocation không có nghĩa thứ tự cố định

Ví dụ:

```text
Webhook A: inject sidecar theo annotation.
Webhook B: thêm annotation bật sidecar.
```

Nếu A chạy trước B mà không có cơ chế reinvocation phù hợp, A có thể không thấy annotation do B thêm. `reinvocationPolicy: IfNeeded` cho phép hệ thống cân nhắc gọi lại một mutating webhook trong các điều kiện hỗ trợ, nhưng:

- **Không bảo đảm gọi lại đúng một lần.**
- Không được dựa vào thứ tự tuyệt đối giữa các webhooks.
- Webhook phải an toàn nếu cùng một object được xử lý nhiều lần.
- Validation cuối cần kiểm tra object sau mutation.
- Không dùng webhook order như cơ chế phân quyền hoặc trust boundary.

Thiết kế tốt: mutate idempotently, tránh phụ thuộc webhook khác và giữ mọi thay đổi có thể giải thích được.

## 8. Ví dụ ValidatingWebhookConfiguration — chỉ đọc, không apply

```yaml
# MINH HỌA CẤU TRÚC; KHÔNG APPLY.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingWebhookConfiguration
metadata:
  name: validate-pods.policy.example.invalid
webhooks:
  - name: validate-pods.policy.example.invalid
    admissionReviewVersions:
      - v1
    sideEffects: None
    timeoutSeconds: 3
    failurePolicy: Fail
    matchPolicy: Equivalent
    namespaceSelector:
      matchLabels:
        admission.example.invalid/managed: "true"
    rules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations:
          - CREATE
          - UPDATE
        resources:
          - pods
        scope: Namespaced
    clientConfig:
      service:
        name: policy-webhook
        namespace: policy-system
        path: /validate-pods
        port: 443
      caBundle: BASE64_CA_CERT_PLACEHOLDER
```

So với mutating configuration:

- Dùng `kind: ValidatingWebhookConfiguration`.
- Không có `reinvocationPolicy` cho validating webhook.
- Handler chỉ trả allowed/denied hoặc các metadata tương ứng, **không được mutate object**.
- Dù gọi HTTP endpoint giống nhau, implementation của `/validate-pods` phải kiểm tra object và trả response theo `AdmissionReview`.

### 8.1. Validating webhooks không có ordering contract theo ý developer

Kubernetes có thể gọi các validating webhooks theo cách tối ưu hóa, không cung cấp thứ tự để webhook A xác định “đã chạy trước webhook B”. Một validating webhook không nên phụ thuộc side effect hay trạng thái tạm do validating webhook khác tạo ra.

Nếu một policy cần dữ liệu do mutator thêm, validation kiểm tra **object đã qua mutation** hoặc dùng nguồn có hợp đồng rõ. **Không dùng validating webhook để ghi trạng thái ngoại vi rồi mong webhook tiếp theo đọc**; admission cần phản hồi nhanh và lý tưởng không tạo side effects.

### 8.2. Webhook deny nên nói chính xác điều cần sửa

Ví dụ response:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "example-request-999",
    "allowed": false,
    "status": {
      "message": "Containers must define CPU and memory requests",
      "reason": "Forbidden",
      "code": 403
    }
  }
}
```

Thông báo cần đủ cụ thể nhưng không phơi dữ liệu nhạy cảm của incoming object. Không dump mọi `request.object` vào log để “dễ debug”: nếu object là Secret, Webhook có thể nhận **Secret data**.

## 9. ValidatingAdmissionPolicy bằng CEL: không cần tự chạy HTTPS webhook

### 9.1. Ví dụ policy yêu cầu Pod có label owner

Đây là **manifest minh họa** không nên apply trực tiếp lên cluster dùng chung. Chính sách này yêu cầu mọi Pod trong phạm vi binding có label `team` không rỗng; nó **không xác thực** giá trị team với identity nguồn, nên chỉ thích hợp làm ví dụ về metadata, **không phải cơ chế cấp quyền**.

```yaml
# MINH HỌA, KHÔNG APPLY lên cluster khi chưa có owner/review.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: require-team-label.example.invalid
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: >-
        has(object.metadata.labels) &&
        'team' in object.metadata.labels &&
        object.metadata.labels['team'] != ''
      message: "Pod phải có metadata.labels.team khác rỗng"
```

Giải thích biểu thức CEL:

1. `has(object.metadata.labels)`: kiểm tra map labels hiện diện.
2. `'team' in object.metadata.labels`: kiểm tra key cần có.
3. `object.metadata.labels['team'] != ''`: giá trị không phải chuỗi rỗng.

Trong môi trường thực, cần kiểm thử defaulting, oldObject/update semantics, schema của object và behavior khi labels bị xóa/sửa. Nếu dùng label như phân quyền tenant, phải bổ sung kiểm tra **owner identity/trusted source** chứ không cho người dùng tự dán `team=security` rồi được xem là đáng tin.

### 9.2. Binding chọn phạm vi và action

```yaml
# MINH HỌA, KHÔNG APPLY.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: require-team-label-in-lab
spec:
  policyName: require-team-label.example.invalid
  validationActions:
    - Warn
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        admission.example.invalid/enforce-team-label: "true"
```

Chính sách và binding là **cluster-scoped**, dù binding match namespaced Pods bằng selector.

Ý nghĩa actions:

- `Deny`: từ chối request khi validation thất bại.
- `Warn`: gửi cảnh báo cho client tương ứng mà không nhất thiết chặn.
- `Audit`: ghi thông tin theo cơ chế audit, nếu audit pipeline được cấu hình để thu thập.

Trong `ValidatingAdmissionPolicyBinding`, cách kết hợp `validationActions` có ràng buộc theo API; đặc biệt **không cấu hình `Deny` và `Warn` cùng nhau trong một binding**. Để rollout an toàn, có thể bắt đầu bằng `Warn`/`Audit`, quan sát violations, rồi chuyển theo quy trình sang `Deny` khi đủ confidence.

### 9.3. CEL hữu ích nhưng không thay mọi webhook

CEL phù hợp với nhiều điều kiện **trên object** và parameters có schema/trust rõ, giúp tránh vận hành một webhook HTTPS riêng cho mỗi policy. Tuy nhiên:

- Không gọi API bên ngoài để kiểm chứng động như webhook service tùy thiết kế.
- Không mutate object khi sử dụng **ValidatingAdmissionPolicy**.
- Không thay authorization RBAC hay business-level permission.
- Biểu thức phức tạp cần kiểm thử error behavior, short-circuit và chi phí tính toán theo limits.
- Namespace selectors, params, binding, failurePolicy và permission to modify policy đều có thể tạo risk nếu thiếu ownership.

Nếu cần lookups ngoài cluster, signature validation logic đặc thù hoặc side effect kiểm soát, phải đánh giá có thật sự cần webhook không và bù rủi ro availability, network, secret exposure.

## 10. FailurePolicy, timeout và tác động tới cluster availability

### 10.1. `failurePolicy: Fail` — bảo vệ enforcement, tăng phụ thuộc

Với một webhook đang match request:

```yaml
failurePolicy: Fail
timeoutSeconds: 3
```

Nếu API server không gọi được webhook theo semantics lỗi/timeout liên quan, request **có thể bị từ chối**. Điều này có thể đúng cho security policy cần fail-closed, nhưng cũng khiến:

- Pods không được tạo khi webhook server unavailable.
- Deployment rollout/Job scheduling bị dừng dù cluster còn capacity.
- Pod replacement khó khăn đúng lúc có node outage.
- API latency tăng do chờ webhook timeout.
- Webhook control plane dependency tự gây deadlock nếu deployment của webhook lại bị chính webhook chặn.

Vì vậy webhook fail-closed **phải vận hành như thành phần hạ tầng quan trọng**: HA, resources, readiness, TLS rotation, network tests, exclude/guardrails cho bootstrap và runbook khôi phục.

### 10.2. `failurePolicy: Ignore` — giảm coupling availability nhưng fail-open

```yaml
failurePolicy: Ignore
```

Khi **webhook invocation gặp lỗi** theo cơ chế được hỗ trợ, Kubernetes có thể tiếp tục xử lý admission mà **bỏ qua lỗi gọi webhook**. Với policy thuần telemetry hoặc mutation không bắt buộc, một số thiết kế chọn `Ignore` để tránh làm block workload.

Nhưng:

- Nếu đó là **validating security policy duy nhất**, fail-open có thể cho object vi phạm lọt qua khi webhook chết.
- Nếu đó là **mutating webhook inject thành phần bắt buộc**, object không có injection có thể được tạo và chạy sai.
- `Ignore` không có nghĩa “bỏ qua mọi deny”: webhook **đã được gọi và trả `allowed:false` hợp lệ** vẫn từ chối request.
- Không được bật `Ignore` chỉ để che chứng chỉ/TLS/endpoint lỗi mà không đánh giá security outcome.

**Không có một giá trị failurePolicy tối ưu cho mọi admission webhook.** Quyết định cần gắn với mục tiêu an toàn, availability, blast radius và biện pháp phòng thủ khác.

### 10.3. Timeout ngắn không thay một webhook khỏe

`timeoutSeconds` có giới hạn hợp lệ theo API (thường 1–30 giây với admissionregistration v1). Ví dụ timeout 3 giây có thể giúp tránh request bị treo lâu, nhưng nếu webhook thường mất 5 giây do gọi dịch vụ ngoài, nó sẽ tạo lỗi liên tục.

Nguyên tắc:

1. Handler phản hồi nhanh; tránh phụ thuộc một external service chậm cho mỗi API request.
2. Cache những dữ liệu policy **được phép cache**, với TTL/invalidation đúng.
3. Dự phòng replicas và network path từ API server.
4. Quan sát latency p95/p99, error rate, timeout và saturation.
5. Không tăng timeout lên cực đại rồi coi là sửa được deadlock.

### 10.4. Webhook là một phần đường tạo Pod, không chỉ một API phụ

Giả sử cluster gặp incident và Deployment cần tạo Pod thay thế:

```text
Node A hỏng → controller muốn tạo Pod mới
    ↓
Mutating webhook nằm trên chính Node A
    ↓
Không có endpoint khỏe + failurePolicy Fail
    ↓
Pod CREATE bị từ chối
    ↓
Ứng dụng không thể hồi phục dù scheduler/node B còn capacity
```

Đây là **failure dependency** có thể tránh bằng HA và bootstrap-exemption hợp lý, không bằng cách bỏ toàn bộ admission security.

### 10.5. Tự chặn workload vận hành webhook

Nếu webhook dùng chính policy của mình để mutate/validate mọi Pod mà **Pod webhook của nó cũng match**, một lỗi cấu hình có thể khiến webhook **không thể rollout bản sửa chữa**.

Chiến lược:

- Phân tách namespaces hệ thống và application; các exemptions phải được bảo vệ khỏi actor không tin cậy.
- Đảm bảo webhook deployment/Service/CA được tạo **trước** khi bật Fail cho phạm vi rộng.
- Thử rollout trên namespace canary.
- Cung cấp runbook khôi phục cho platform team có quyền rõ ràng, audit khi dùng.
- Không dùng label trên namespace người dùng có thể tự sửa như một bypass security policy.

### 10.6. SideEffects và dry-run

Webhook configuration cần khai báo `sideEffects` phù hợp. Hai giá trị thường được dùng trong `admissionregistration.k8s.io/v1` là:

- `None`: webhook không thực hiện side effects ngoài admission response.
- `NoneOnDryRun`: webhook có thể có side effects trong request thực nhưng **không** có side effects khi `dryRun` được yêu cầu.

Khi client gọi `--dry-run=server`, API server phải bảo đảm các webhook phù hợp hỗ trợ dry-run theo khai báo. Nếu configuration không hỗ trợ dry-run hoặc webhook vi phạm hợp đồng, server dry-run có thể bị chặn hoặc gây kết quả không như mong đợi.

**Một webhook nên tránh side effects ngay cả khi xử lý request thật.** Vì admission có thể bị retry, policy reject hoặc transaction không persist, việc webhook gọi external API để tạo tài nguyên có thể để lại **trạng thái ngoài ý muốn**. Tách side effects sang controller/reconciliation có ownership/idempotency thường an toàn hơn.

### 10.7. Không dùng dry-run để làm test phá hoại

Server-side dry-run không persist object Kubernetes, nhưng vẫn **gửi request tới admission hooks được match**. Bạn cần đảm bảo webhook khai báo và thực hiện đúng sideEffects; đừng dùng dry-run để gửi credentials thật hoặc các object nhạy cảm tới webhook chưa được review.

Trong lab của bài, chỉ dùng dữ liệu giả và built-in LimitRange, không triển khai webhook tự viết hay gọi external services.

## 11. Lab: quan sát mutation và validation với LimitRange

Lab này dùng **một namespace riêng, một LimitRange namespaced và Pod server-side dry-run**. Nó giúp phân biệt:

1. **Mutating behavior:** API server điền `resources.requests`/`limits` từ LimitRange khi container bỏ trống.
2. **Validating behavior:** API server từ chối Pod có resource vượt `min`/`max` của LimitRange.
3. **Không persist Pod:** `--dry-run=server` kiểm tra mà không tạo Pod thật.
4. **Không dùng webhook cluster-scoped:** tránh rủi ro ảnh hưởng workloads của nhóm khác.

Đây là **lab mô tả hai hành vi admission trong một built-in plugin**, không chứng minh mutating webhook tự viết có cùng cơ chế implement.

### 11.1. Preflight: context, permissions và phạm vi

Điều kiện:

- Cluster lab được cho phép tạo Namespace hoặc đã cấp namespace riêng.
- Bạn có quyền tạo `LimitRange` trong namespace lab hoặc platform sẵn sàng chuẩn bị một LimitRange mẫu theo phê duyệt.
- Admission plugin `LimitRanger` có hoạt động (thường có trong nhiều distributions, nhưng **cần xác nhận kết quả trên cluster thật**).
- API server hỗ trợ server-side dry-run và các admission webhooks đang hoạt động cho phép dry-run.
- Không có policy khác từ chối Pod demo trước khi bạn quan sát được hành vi LimitRange.
- Dữ liệu giả, không có Secret/credential thật, không có Pod privileged hay host access.

Kiểm tra:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace admission-diff-lab
kubectl auth can-i create limitranges -n admission-diff-lab
```

**Lưu ý:** Khi namespace chưa tồn tại, kết quả `can-i` trước khi tạo có thể không phản ánh đầy đủ policy/admission của namespace mới. Chỉ dùng làm bước tham khảo quyền; hãy xác minh sau khi namespace được tạo.

Nếu namespace `admission-diff-lab` chưa được ai sở hữu và bạn được phép tạo:

```bash
kubectl create namespace admission-diff-lab
```

Nếu namespace đã tồn tại và không thuộc bạn, **không sử dụng hoặc xóa** namespace đó. Chọn một namespace duy nhất riêng, đổi đồng bộ tên trong mọi manifest/lệnh hoặc nhờ platform chuẩn bị nơi lab.

Sau khi tạo namespace:

```bash
kubectl auth can-i create limitranges -n admission-diff-lab
kubectl auth can-i create pods -n admission-diff-lab
kubectl get limitranges -n admission-diff-lab
```

Nếu `create limitranges` không được phép, dừng phần tạo LimitRange; **không cấp thêm quyền cho bản thân**, chỉ làm bài tập phân tích lý thuyết hoặc dùng môi trường sandbox được cấp.

### 11.2. Tạo LimitRange có defaults và min/max

Tạo file `admission-lab-limitrange.yaml`:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: pod-resource-guardrails
  namespace: admission-diff-lab
  labels:
    lesson: admission-diff
spec:
  limits:
    - type: Container
      min:
        cpu: "50m"
        memory: "32Mi"
      max:
        cpu: "400m"
        memory: "256Mi"
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "200m"
        memory: "128Mi"
```

Giải thích:

| Field | Giá trị | Ý nghĩa |
| --- | --- | --- |
| `min.cpu` | `50m` | Container resource thấp hơn mức tối thiểu có thể bị từ chối |
| `max.cpu` | `400m` | Container resource vượt mức tối đa bị từ chối theo kiểm tra phù hợp |
| `defaultRequest.cpu` | `100m` | Mặc định CPU request khi chưa khai báo |
| `default.cpu` | `200m` | Mặc định CPU limit khi chưa khai báo |
| `min.memory` | `32Mi` | Ngưỡng tối thiểu bộ nhớ |
| `max.memory` | `256Mi` | Ngưỡng tối đa bộ nhớ |
| `defaultRequest.memory` | `64Mi` | Memory request mặc định |
| `default.memory` | `128Mi` | Memory limit mặc định |

Các giá trị đều dành cho **lab nhỏ**, không phải sizing khuyến nghị cho mọi ứng dụng production.

Áp:

```bash
kubectl apply --dry-run=server -f admission-lab-limitrange.yaml
kubectl apply -f admission-lab-limitrange.yaml

kubectl get limitrange pod-resource-guardrails \
  -n admission-diff-lab -o yaml
kubectl describe limitrange pod-resource-guardrails \
  -n admission-diff-lab
```

Khi `LimitRanger` được bật, nó dùng LimitRange để default resources và enforce các ngưỡng đã định. Đừng hiểu LimitRange object “tự patch tất cả Pods đang chạy”; admission defaults áp theo **những request được xử lý**, không phải tự động rewrite toàn bộ Pod cũ.

### 11.3. Pod thiếu resources để quan sát mutation

Tạo file `admission-lab-pod-defaults.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-defaults-demo
  namespace: admission-diff-lab
  labels:
    lesson: admission-diff
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 60"]
```

Container **không khai báo `resources`**. Đây là điều cố ý để nhìn rõ admission mutation.

Trước tiên xem client-side dry-run:

```bash
kubectl apply --dry-run=client \
  -f admission-lab-pod-defaults.yaml -o yaml
```

Thông thường output phía client vẫn phản ánh resource manifest không có CPU/memory requests/limits **do LimitRange**, vì client-side không chạy admission của API server.

Tiếp theo yêu cầu API server dry-run:

```bash
kubectl apply --dry-run=server \
  -f admission-lab-pod-defaults.yaml -o yaml
```

Trên cluster bật LimitRanger và không bị policy khác sửa cùng field, trong object được trả về bạn nên thấy đoạn tương tự:

```yaml
# TRÍCH ĐOẠN OUTPUT MINH HỌA, KHÔNG PHẢI MANIFEST GỐC.
spec:
  containers:
    - name: app
      resources:
        limits:
          cpu: 200m
          memory: 128Mi
        requests:
          cpu: 100m
          memory: 64Mi
```

**Kết luận được phép rút ra:** API server đã áp default resources vào object **trong request admission**. Không cần chạy Pod trên node để chứng minh, và `--dry-run=server` **không tạo Pod thật**.

Kiểm tra không có Pod lưu lại:

```bash
kubectl get pod admission-defaults-demo -n admission-diff-lab
```

Kết quả `NotFound` là **bình thường** khi mới chỉ dry-run. Nếu Pod đã tồn tại từ thao tác trước, không được suy ra dry-run vừa tạo nó; phải kiểm tra owner/timestamp và dừng thay vì xóa nhầm object.

### 11.4. Pod vượt mức tối đa để quan sát validation

Tạo file `admission-lab-pod-rejected.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-rejected-demo
  namespace: admission-diff-lab
  labels:
    lesson: admission-diff
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 60"]
      resources:
        requests:
          cpu: "600m"
          memory: "64Mi"
        limits:
          cpu: "800m"
          memory: "128Mi"
```

Request/limit CPU **lớn hơn max `400m`** của LimitRange. Thực hiện **chỉ server-side dry-run**:

```bash
kubectl apply --dry-run=server \
  -f admission-lab-pod-rejected.yaml -o yaml
```

Trong cluster áp LimitRanger đúng như cấu hình, request **bị từ chối** với message tương tự:

```text
Error from server (Forbidden): ... maximum cpu usage per Container
is 400m, but limit is 800m ...
```

Lời văn lỗi chính xác có thể khác theo phiên bản Kubernetes/admission plugins. Hành vi cốt lõi:

- Object gửi lên chứa CPU vượt chính sách.
- API server **không sửa lại `800m` thành `400m` để “cứu” object** ở bước validation.
- Request bị từ chối; Pod không được lưu.

Một lỗi server-side dry-run có thể đến từ **chính sách khác** (Pod Security, webhook, quota) trước khi thấy LimitRanger. Đọc lỗi và Events/audit theo quyền, không quy mọi `Forbidden` cho LimitRange.

### 11.5. Pod hợp lệ với resources khai báo rõ

Tạo file `admission-lab-pod-valid.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-valid-demo
  namespace: admission-diff-lab
  labels:
    lesson: admission-diff
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 60"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "200m"
          memory: "128Mi"
```

Kiểm tra:

```bash
kubectl apply --dry-run=server \
  -f admission-lab-pod-valid.yaml -o yaml
```

Nếu request được chấp nhận, bạn đã thấy **cả ràng buộc min/max và khai báo resources hợp lệ**. Nhưng đây **chưa** chứng minh scheduler tìm được node, image pull thành công hoặc container chạy khỏe.

**Không bắt buộc tạo Pod thật.** Nếu platform yêu cầu một demo chạy thật, phải có quyền/phê duyệt, chỉ tạo Pod `admission-valid-demo` mới trong namespace lab và dọn đúng resource của mình; bài học này đủ dùng dry-run.

### 11.6. Bảng kết quả để ghi nhận

| Test | Input | Expected nếu LimitRanger hoạt động | Điều chứng minh |
| --- | --- | --- | --- |
| Client dry-run, thiếu resources | Không có requests/limits | Không thấy defaults từ API admission | Client validation khác admission server |
| Server dry-run, thiếu resources | Không có requests/limits | Thấy `100m/64Mi` requests và `200m/128Mi` limits | Mutation/defaulting |
| Server dry-run, vượt CPU max | `request=600m`, `limit=800m` | Request bị deny vì max `400m` | Validation/enforcement |
| Server dry-run, resources hợp lệ | `100m/64Mi`, `200m/128Mi` | Được chấp nhận | Validation allow |
| `kubectl get pod` sau dry-run | Không persist | `NotFound` với Pod chưa có trước đó | Dry-run không tạo workload |

Điều cần chú ý: với `Pod defaults`, **LimitRanger vừa mutate vừa validate**. Không nên kết luận có một dynamic `MutatingWebhookConfiguration` chỉ từ việc thấy Pod được thêm `resources`.

### 11.7. Nếu kết quả khác mong đợi

| Triệu chứng | Khả năng | Cách kiểm tra |
| --- | --- | --- |
| Server dry-run Pod thiếu resources không được default | LimitRanger chưa bật, policy khác can thiệp, LimitRange chưa lưu đúng | `describe limitrange`, cluster admission config do platform xác nhận |
| Server dry-run bị deny trước khi nhìn mutation | Pod Security, ResourceQuota, webhook, schema hoặc namespace policy khác | Đọc đầy đủ lỗi API server, namespace labels/policies |
| `dry-run=server` báo unsupported side effects | Một matching webhook không hỗ trợ dry-run đúng schema/config | Platform review `sideEffects`; không sửa webhook toàn cluster từ lab |
| Apply LimitRange bị Forbidden | RBAC không có `create limitranges` hoặc policy chặn | `kubectl auth can-i`, platform owner |
| Pod valid vẫn Pending nếu được tạo thật | Scheduler/node/quota/image hoặc runtime | `kubectl describe pod`, không đổ lỗi admission sau khi Pod đã lưu |
| CPU request khác expected | Nhiều LimitRanges hoặc mutating webhooks khác | Inventory namespace/policies, xem admission chain |
| Cùng file client dry-run pass, server dry-run fail | Admission server enforce policy | Đây có thể là kết quả hoàn toàn đúng |

### 11.8. Cleanup đúng đối tượng lab

Chỉ khi bạn là owner của những resource vừa tạo:

```bash
# Lab không tạo Pods thật, chỉ xóa LimitRange đã tạo.
kubectl delete -f admission-lab-limitrange.yaml

# Chỉ xóa namespace do chính bạn tạo và xác nhận không có tài nguyên khác.
kubectl delete namespace admission-diff-lab
```

**Không xóa LimitRange của nhóm khác hoặc namespace đã có dữ liệu.** Nếu lab diễn ra trong namespace dùng chung do platform cấp, chỉ xóa đúng `LimitRange` lab theo owner approval và **không xóa namespace**.

### 11.9. Lab đã và chưa chứng minh

| Quan sát | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| Server dry-run xuất requests/limits | Admission/defaulting đã thêm field trong request | Có mutating webhook HTTP tự viết |
| Vượt max bị deny | Có validation enforcement trên API request | Mọi policy security khác đều đang đúng |
| Pod valid được dry-run allow | Admission chấp nhận payload theo phạm vi kiểm tra | Pod Ready hoặc workload an toàn mọi mặt |
| Không có Pod sau dry-run | Request không được persist | External webhook side effects tự viết chắc chắn không tồn tại |
| LimitRange trong namespace riêng | Policy resource applies theo scope namespaced | Namespace labels/permissions tự cô lập tất cả workload khác |

## 12. Triển khai admission webhook an toàn trên cluster thật

### 12.1. Không bắt đầu bằng Fail cho toàn cluster

Một lộ trình phù hợp với nhiều tổ chức:

1. **Inventory:** liệt kê API resources/operations/namespaces cần policy.
2. **Threat model:** quy định nào bắt buộc, cái nào chỉ nên gợi ý?
3. **Prototype:** viết mutation idempotent và validation deterministic.
4. **Unit/contract tests:** AdmissionReview, JSONPatch, lỗi malformed request, timeout, TLS, sideEffects.
5. **Staging:** namespace sandbox có workloads đại diện, đo latency/error.
6. **Canary:** chỉ match namespace có owner, theo dõi object đã được mutate và denies.
7. **Observe:** nếu công cụ hỗ trợ audit/warn, thu thập violations trước khi enforce.
8. **Enforce có điều kiện:** mở rộng phạm vi theo review và kiểm tra bootstrap/control plane dependency.
9. **Monitor:** HPA/rollout/Job FailedCreate, admission latency, webhook endpoints, CA rotation.
10. **Rollback:** khôi phục policy/configuration theo runbook có người phê duyệt.

Đây là nguyên tắc rollout, **không phải hướng dẫn tạo webhook cluster-wide cho mọi học viên**.

### 12.2. Kiểm tra HTTPS endpoint từ phía API server

Một webhook chạy tốt từ Pod debug tới Service chưa chứng minh **kube-apiserver → webhook Service** hoạt động, nhất là managed control planes/network private endpoints.

Platform cần kiểm tra:

- Service DNS/name/namespace/port/path.
- TLS cert SAN khớp service hostname và CA bundle.
- Control-plane-to-node/Service routing, firewall, proxy.
- Endpoints/EndpointSlices và readiness của webhook Pods.
- PodSecurity/NetworkPolicy ảnh hưởng mạng webhook.
- Bootstrap scheduling khi webhook chưa có replicas.
- Tự phục hồi nếu certificate hết hạn hoặc node outage.

### 12.3. Không để webhook gọi API server gây vòng phụ thuộc

Trong handler admission, nếu webhook gọi API server để tra cứu nhiều objects:

```text
API server chờ webhook A
  → webhook A gọi API server để GET dữ liệu
  → request phụ có thể bị chặn bởi policy khác hoặc dependency
  → timeout hoặc deadlock gián tiếp
```

Thiết kế tốt:

- Tránh API lookups trong critical path khi có thể.
- Dùng informer/cache đồng bộ có đánh giá stale data.
- Không mutate external state trong admission request.
- Timeout hợp lý, retries có kiểm soát.
- Test sự cố API server/network một phần.
- Không dùng policy yêu cầu chính nó phải đang khỏe để triển khai bản sửa khi nó bị lỗi.

### 12.4. Đảm bảo idempotence và tránh cạnh tranh field ownership

Hai mutating webhooks cùng chỉnh:

```text
metadata.labels.owner
spec.containers[]
spec.tolerations[]
spec.volumes[]
```

có thể ghi đè hoặc tạo giá trị xung đột. Mỗi webhook nên:

- Chỉ sửa những trường thật sự sở hữu.
- Không xóa/ghi lại toàn bộ map/list nếu chỉ cần một phần tử.
- Dùng JSONPatch path chuẩn và kiểm tra parent path.
- Không thêm duplicate sidecar/volume khi được gọi lại.
- Có test chung với service mesh injector, security agent và platform defaulting.
- Đảm bảo validation cuối không mâu thuẫn với mutation.

### 12.5. Giới hạn phạm vi trước khi tối ưu code

Với security policy:

```text
Những namespaces nào được bảo vệ?
Ai có quyền đổi namespace labels?
Pods/Deployments/Jobs hay cả CRDs nào cần match?
CREATE hay UPDATE/DELETE cũng phải kiểm tra?
Pod subresource nào cần scope riêng?
Webhook có vô tình áp lên kube-system/control-plane workloads?
Có exception namespace nào? Ai quản trị exception?
```

Scope sai có thể nguy hiểm hơn một biểu thức validation sai. Ví dụ webhook chỉ match Pod CREATE không tự chặn người có quyền sửa Deployment template nếu Pod được tạo bởi controller khác và webhook bị bypass qua selector label dễ chỉnh.

### 12.6. Mutate hợp lý, validate bất biến

Một kiến trúc policy thường bền vững:

```mermaid
flowchart TD
    A["Request object"]
    B["Mutation:\nđiền defaults hợp lệ,\nmetadata/injection"]
    C["Validation:\nsecurity invariants,\nquota, bounds"]
    D["Object được lưu"]
    E["Denied với message cụ thể"]
    A --> B --> C
    C -->|"Pass"| D
    C -->|"Fail"| E
```

Đừng dùng mutation đơn thuần làm guardrail bảo mật khi một field có thể bị actor chỉnh hoặc webhook lỗi/fail-open. Và đừng dùng validation để sửa những field app không chủ động khai báo rồi hy vọng controller khác sẽ tự bổ sung.

## 13. Troubleshooting: API request bị chặn ở đâu?

### 13.1. Quy trình đọc lỗi theo lớp

```mermaid
flowchart TD
    A["kubectl apply / rollout thất bại"]
    B{"Đúng cluster/namespace\nvà đã authenticate?"}
    C["Kubeconfig context\ncredentials, API reachability"]
    D{"Caller được RBAC cho phép\nverb/resource này?"}
    E["kubectl auth can-i,\nrolebindings, authorizers"]
    F{"Object qua schema/defaulting\nvà API validation?"}
    G["Manifest version/field types,\nserver-side dry-run"]
    H{"Mutating admission\ntrả lỗi hoặc timeout?"}
    I["Webhook endpoint/TLS/CA,\npatch hợp lệ, namespaceSelector"]
    J{"Validating admission\nhoặc policy khác deny?"}
    K["LimitRange/Quota/PodSecurity,\nVAP/CEL/webhook deny message"]
    L["Object được lưu:\nkiểm tra scheduler/controller/runtime"]
    A --> B
    B -->|"Không"| C
    B -->|"Có"| D
    D -->|"Không"| E
    D -->|"Có"| F
    F -->|"Không"| G
    F -->|"Có"| H
    H -->|"Có lỗi"| I
    H -->|"Không"| J
    J -->|"Có deny"| K
    J -->|"Không"| L
```

Điểm mấu chốt: **Pod đã xuất hiện nhưng Pending** có thể là vấn đề scheduler/volume; **Pod không được tạo do webhook deny** là vấn đề admission. Đừng dùng cùng một cách khắc phục cho hai trường hợp.

### 13.2. Các lỗi thường gặp

| Dấu hiệu | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `Forbidden: User cannot create pods` | RBAC authorization deny | Kiểm tra `auth can-i`, Role/RoleBinding, không nới admission |
| `admission webhook ... denied the request` | Webhook trả `allowed:false` | Đọc deny message, sửa manifest/policy theo owner |
| `failed calling webhook`, timeout | Service không có endpoint, TLS, network, overload | Kiểm tra control-plane connectivity và webhook health |
| `x509: certificate signed by unknown authority` | `caBundle` hoặc chain TLS sai | Rotate CA/cert theo quy trình, không tắt TLS |
| `jsonpatch ... invalid` | Mutator trả patch lỗi, path không tồn tại, wrong patchType | Test webhook code/idempotence; không bypass security |
| `no endpoints available for service` | Webhook Pods không Ready hoặc Service selector sai | Xem Service/EndpointSlice/readiness theo quyền |
| `Pod is forbidden: violates PodSecurity` | Pod Security admission deny | Sửa securityContext/host settings, không tắt PSA tùy tiện |
| `exceeded quota` | ResourceQuota chặn | Kiểm tra namespace quota/requests/limits |
| `maximum cpu usage ...` | LimitRanger max validation | Giảm requests/limits theo policy hoặc đề nghị chỉnh quota có phê duyệt |
| `dry-run ... side effects` | Webhook không hỗ trợ dry-run đúng cách | Review webhook `sideEffects`, không tự đổi cluster config |
| Deployment tạo được, Pods không | Pod CREATE admission deny sau đó | Xem ReplicaSet Events/`FailedCreate` |
| Pod có sidecar không mong muốn | Mutating webhook inject, rollout config | Xem Pod spec thực, webhook matches, injector policy |
| Pod không có sidecar như mong muốn | Selector không match, webhook unavailable/fail-open | Kiểm tra labels/`failurePolicy`/endpoint logs |
| Pod có defaults khác file Git | API defaulting/LimitRange/mutator | So client/server dry-run và Pod spec |
| Webhook CPU/latency tăng | Traffic API spike, handler chậm, external lookup | Capacity, HPA/metrics, caching, timeout |
| Policy CEL không áp | Chưa có binding, namespaceSelector không match, API/version | Đọc policy/binding/params và validationActions |
| `Warn` xuất hiện nhưng không deny | Binding chọn warn/audit thay deny | Đây có thể là rollout chủ đích |
| Pod cũ vẫn vi phạm policy mới | Admission không tự rewrite object cũ | Migration/rollout/scan theo runbook |

### 13.3. Lệnh đọc cấu hình phù hợp phạm vi

Trong namespace bạn được phép:

```bash
kubectl config current-context
kubectl get namespace YOUR_NAMESPACE --show-labels
kubectl get limitranges -n YOUR_NAMESPACE
kubectl get resourcequotas -n YOUR_NAMESPACE
kubectl get pods -n YOUR_NAMESPACE
kubectl get events -n YOUR_NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

Nếu reviewer/platform được quyền đọc admission resources toàn cluster:

```bash
kubectl get mutatingwebhookconfigurations
kubectl get validatingwebhookconfigurations
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings
```

Một số resource types không có trên cluster/version chưa hỗ trợ. **Không tự cài CRD hoặc thay kube-apiserver flags** để sửa việc không đọc được những tài nguyên này.

### 13.4. Kiểm tra các điểm match của webhook

Khi biết webhook nào đã deny:

```text
Configuration name?
Webhook name?
CREATE/UPDATE/DELETE/CONNECT?
apiGroup/resource/subresource/version?
Namespace labels và object labels?
matchPolicy, namespaceSelector, objectSelector, matchConditions?
failurePolicy, sideEffects, timeoutSeconds?
Endpoint/CA còn hợp lệ?
```

Chỉ cần một điều kiện không match, webhook có thể **không được gọi**. Ngược lại, một webhook match rộng hơn dự kiến có thể chặn system namespaces.

### 13.5. Cần xem controller Events sau khi apply workload

Nếu Deployment apply thành công nhưng không Ready:

```bash
kubectl describe deployment DEPLOYMENT_NAME -n YOUR_NAMESPACE
kubectl get replicasets -n YOUR_NAMESPACE
kubectl describe replicaset REPLICASET_NAME -n YOUR_NAMESPACE
```

Một ReplicaSet có Event `FailedCreate` với message admission webhook deny cho thấy controller **không tạo được Pod**. Cách khắc phục khác với Pod đã tạo nhưng bị `ImagePullBackOff`, `FailedScheduling`, `FailedMount` hoặc `CrashLoopBackOff`.

### 13.6. Audit và log không được chứa Secret data

`AdmissionReview.request.object` có thể chứa **toàn bộ Secret object** hoặc credentials nếu webhook match resources nhạy cảm. Handler không nên log raw JSON request, JWT hoặc environment values.

Thay vào đó log có kiểm soát:

- AdmissionReview UID, webhook name, operation.
- Resource kind/namespace/name nếu được phép công bố nội bộ.
- Policy ID/version, outcome, reason code.
- Latency và error category.
- Correlation với API audit ID khi có.

Mask/redact dữ liệu nhạy cảm; giới hạn quyền xem log, lưu trữ theo retention. Một webhook bảo mật làm rò Secret vào observability system có thể gây hại hơn lỗi mà nó cố ngăn.

### 13.7. Khi webhook làm nghẽn cluster

Runbook incident dành cho platform:

1. Xác định webhook/policy **gây ảnh hưởng thật** dựa trên errors, audit và metrics.
2. Xác nhận webhook Pods/Service/TLS/Network path và bản rollout gần nhất.
3. Đánh giá tác động của `failurePolicy: Fail` đối với create/update Pods/critical resources.
4. Nếu cần thay policy để khôi phục, dùng tài khoản break-glass đã được duyệt với thay đổi **tối thiểu và có thời hạn**, có audit.
5. Khôi phục HA/certificate/endpoint rồi reenforce policy; không để fail-open kéo dài ngoài ý định.
6. Chạy negative tests để chắc chắn security invariants vẫn được bảo vệ.
7. Tổng kết root cause, chỉnh selector/timeout/monitoring để sự cố không lặp lại.

**Không hướng dẫn học viên xóa đại trà MutatingWebhookConfiguration/ValidatingWebhookConfiguration** trên cluster shared. Việc xóa policy có thể làm mất bảo vệ supply chain, mTLS, tenant isolation và admission authorization của cả tổ chức.

## 14. Hiểu AdmissionReview trước khi viết webhook thật

### 14.1. Những dữ liệu webhook nhận được

Để viết handler đúng, cần hiểu cấu trúc ý tưởng của `AdmissionReview.request`:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "request": {
    "uid": "demo-uid-001",
    "kind": {
      "group": "",
      "version": "v1",
      "kind": "Pod"
    },
    "resource": {
      "group": "",
      "version": "v1",
      "resource": "pods"
    },
    "operation": "CREATE",
    "namespace": "admission-diff-lab",
    "dryRun": true,
    "userInfo": {
      "username": "system:serviceaccount:admission-diff-lab:deployer"
    },
    "object": {
      "apiVersion": "v1",
      "kind": "Pod",
      "metadata": {
        "name": "demo-pod",
        "namespace": "admission-diff-lab"
      },
      "spec": {
        "containers": [
          {
            "name": "app",
            "image": "busybox:1.36"
          }
        ]
      }
    }
  }
}
```

Đây là **request rút gọn để học cấu trúc**, không phải dump API request từ cluster. Một AdmissionReview thật có thể có các trường bổ sung: `requestKind`, `requestResource`, `subResource`, `requestSubResource`, `name`, `oldObject`, `options`, `userInfo.groups` và `userInfo.extra`. Không giả định field nào luôn có cùng giá trị cho mọi API operation.

### 14.2. Những trường bắt buộc phải xử lý cẩn thận

| Field | Cách dùng hợp lý | Lỗi cần tránh |
| --- | --- | --- |
| `uid` | Trả đúng UID request vào `response.uid` | Trả UID cố định cho mọi request |
| `operation` | Phân biệt CREATE/UPDATE/DELETE/CONNECT | Cố đọc `object.spec` trong DELETE khi object có thể null |
| `object` | Đọc đối tượng mới cho CREATE/UPDATE khi thích hợp | Giả định không có Secret values |
| `oldObject` | So sánh trước/sau khi UPDATE/DELETE nếu API cung cấp | Không xử lý null hoặc version conversion |
| `namespace` | Kết hợp với matching và policy ownership | Tin namespace label là security boundary tuyệt đối |
| `userInfo` | Audit/validate quyền theo dữ liệu được API server cung cấp khi thích hợp | Nhận identity từ annotation do user tự đặt |
| `dryRun` | Tránh side effects và kiểm thử đúng | Ghi vào external database trong dry-run |
| `kind/resource` | Match đúng API group/version/resource | Nhầm Pod với Deployment template hoặc subresource |

**Không viết logic kiểu “nếu name bắt đầu bằng system- thì luôn allow”** mà chưa chứng minh namespace/ownership và threat model. Tên resource có thể do requester tự chọn.

### 14.3. Response của validating webhook

Cho phép:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "demo-uid-001",
    "allowed": true
  }
}
```

Từ chối:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "demo-uid-001",
    "allowed": false,
    "status": {
      "reason": "Forbidden",
      "message": "Missing required team label"
    }
  }
}
```

Không tạo `response.patch` cho validating webhook. Một response `allowed:true` không tự cấp quyền RBAC và không vượt validation policies khác.

### 14.4. Response của mutating webhook

Nếu cần mutation, response `allowed:true` có thể mang:

```text
response.patchType = JSONPatch
response.patch     = base64(JSON encode(JSONPatch operations))
```

Ví dụ patch logic:

```json
[
  {
    "op": "add",
    "path": "/metadata/annotations/policy.example.invalid~1reviewed",
    "value": "true"
  }
]
```

Phải chắc map `annotations` tồn tại và patch không phá annotations khác; trong code thật cần xử lý nulls/defaulting, escaping và JSON Patch paths. **Không dùng JSON MergePatch làm `patchType` cho Kubernetes admission webhook khi API đòi `JSONPatch`.**

### 14.5. Kiểm thử webhook không được bỏ qua trường hợp đối nghịch

Ngoài happy path, cần kiểm tra:

1. Object thiếu labels/annotations/resources.
2. Object đã được mutate trước đó.
3. Object nhiều containers, initContainers và sidecars.
4. CREATE và UPDATE có `oldObject`/`object` khác nhau.
5. DELETE hoặc CONNECT mà request body không giống CREATE.
6. Namespace/object selector không match.
7. Dry-run và request thật.
8. TLS/chứng chỉ hết hạn.
9. Webhook server timeout/unavailable.
10. Kube-apiserver gọi lại hoặc nhiều webhooks chỉnh cùng field.
11. Thông báo deny không lộ dữ liệu nhạy cảm.
12. Cluster rollback khi policy mới chặn workload thiết yếu.

**Không thử các trường hợp phá hoại trên production API server.** Dùng unit tests với AdmissionReview giả, kind cluster sandbox và staging canary.

## 15. Tình huống thực tế để chọn mutation hay validation

### 15.1. Mọi container phải có CPU/memory requests

**Phương án mutation:** dùng `LimitRange` điền requests/limits mặc định. Hữu ích với môi trường học, công cụ sinh Pod hoặc team chưa có resource sizing đầy đủ.

**Phương án validation:** từ chối container thiếu requests để developer đo đạc và khai báo trong GitOps. Hữu ích khi ứng dụng có profile tài nguyên khác biệt.

**Phối hợp:** cấp defaults nhỏ an toàn và kiểm tra min/max, quota, HPA behavior. Đừng mặc định values vô lý khiến autoscaling đo CPU utilization sai nhu cầu.

### 15.2. Pod phải chạy dưới image registry được duyệt

**Phương án validation thường thích hợp:** policy deny image reference không thuộc allowlist. Mutation để tự rewrite `image` sang registry khác có thể thay đổi **artifact được thực thi** và phá reproducibility.

Cần xem cả initContainers, ephemeral containers, image digests/signatures và các đường khởi chạy khác theo policy; một biểu thức chỉ kiểm tra container chính có thể thiếu coverage.

### 15.3. Tự inject service mesh sidecar

**Mutation phù hợp:** injector bổ sung proxy container/volumes/annotations theo cấu hình. Nhưng cần:

- Opt-in/opt-out rõ, selectors được bảo vệ nếu ảnh hưởng security.
- Compatibility với Pod Security/requests/limits.
- Idempotence, không duplicate sidecar sau reinvocation.
- Kiểm tra readiness, startup, mTLS và traffic intercept.
- Exemptions có kiểm soát cho chính control plane của mesh/injector.

Validation có thể yêu cầu những workload thuộc scope phải có cấu hình mesh hợp lệ **sau mutation**. Không giả định mọi Pod phải được sidecar inject để an toàn nếu kiến trúc mesh dùng sidecarless/ambient mode.

### 15.4. Cấm privileged container trong namespace ứng dụng

**Validation phù hợp**: deny `securityContext.privileged: true` theo Pod Security Standard/admission policy. Tự mutate `privileged: true` thành `false` có thể khiến ứng dụng fail không rõ nguyên nhân và che đi ý định vi phạm.

Trước tiên đánh giá **Pod Security Admission** built-in đã đáp ứng đủ chưa; không cần tự viết webhook nếu policy có sẵn và đúng yêu cầu.

### 15.5. Namespace cần label chủ sở hữu

Mutation có thể thêm label cho namespace mới từ một registry owner **đáng tin**, nhưng nếu requester tự chọn team label, nhãn ấy **không chứng minh authorization**.

Validation có thể yêu cầu label/annotation; admission/RBAC riêng phải ngăn users tự thay label được dùng để bypass chính sách. Một mutator không nên tự gán “security-approved=true” chỉ vì namespace được tạo.

### 15.6. Sidecar cần thêm token projected volume

Mutation có thể inject token projection và env configuration cho workload identity hoặc agent. Rủi ro:

- Token audience sai, SDK không refresh, credentials bị mount cho container không cần.
- `automountServiceAccountToken: false` hoặc Pod Security policy gây khác biệt.
- Namespace không đủ IAM trust, Pod chạy nhưng cloud API trả 403.

Validation nên kiểm tra KSA/annotation/Pod security theo hợp đồng được phê duyệt, không chỉ thấy token file xuất hiện là coi authorization cloud đúng.

### 15.7. Default StorageClass cho PVC

Kubernetes có thể điền `storageClassName` mặc định cho PVC trong các điều kiện tương ứng. Đây là **mutation/defaulting**, có ảnh hưởng lớn tới chi phí và `reclaimPolicy` của PV được provision động.

Policy validation có thể ngăn một số storage classes không phù hợp với dữ liệu production. Nhưng không nên tự mutate PVC sang class mới rồi giả định volume đang Bound sẽ tự di chuyển dữ liệu.

### 15.8. Developer thấy GitOps manifest không có sidecar nhưng Pod thực tế có

Đó có thể là mutation tại **Pod CREATE** do webhook. Không nhất thiết là “Git drift” do người dùng tự sửa.

Khi debug, so:

```text
GitOps desired Deployment template
  → Deployment object sau admission
  → ReplicaSet template
  → Pod object sau mutation
  → Running containers
```

Nếu webhook chỉ match Pod CREATE, Deployment template có thể không chứa sidecar, nhưng Pod cuối lại chứa. Đừng xóa sidecar trực tiếp trên Pod rồi kỳ vọng fix bền vững.

### 15.9. Admission webhook lỗi vào lúc node outage

Mutating webhook injector chỉ có một replica; node chứa nó hỏng. Một loạt Pod mới không được tạo vì `failurePolicy: Fail`.

**Bài học:** mutation bắt buộc phải được vận hành với HA như thành phần hạ tầng. Nếu chức năng injection chỉ là optional metadata, cân nhắc failure semantics phù hợp; nếu bắt buộc cho security, cần fail-closed có HA/khôi phục chặt.

### 15.10. ValidatingAdmissionPolicy Warn/Audit trước khi bật Deny

Team muốn yêu cầu label team trên mọi Pod nhưng hiện có nhiều workloads cũ chưa khai báo. Nếu bật `Deny` ngay, rollout có thể hỏng.

**Hướng an toàn:** triển khai binding chỉ match canary, `Warn`/`Audit` để đo violations nếu API hỗ trợ; cập nhật manifests; mở rộng scope và `Deny` sau khi đã có owners/exceptions được review.

### 15.11. Webhook chỉ match CREATE nhưng policy yêu cầu không bị bỏ label sau đó

Object có label hợp lệ lúc tạo, nhưng updater có thể đổi/xóa label qua UPDATE nếu webhook không match UPDATE.

**Bài học:** policy enforce invariant phải bao phủ **những operations cần thiết**, xét cả subresources và old/new object. Không tự tin vào policy chỉ match CREATE nếu actor có quyền sửa field quan trọng sau đó.

### 15.12. Webhook nhận Secret và log nguyên request

Một validating webhook tổng quát match mọi resources được triển khai và log đầy đủ `AdmissionReview.request.object` để debug. Khi user tạo Secret, log chứa data encoded/credentials.

**Bài học:** data exposure là rủi ro riêng của admission. Giảm scope resource, redact logs, bảo vệ transport/retention, đánh giá lý do cần nhận Secret object.

## 16. Những ngộ nhận phổ biến

| Ngộ nhận | Thực tế |
| --- | --- |
| “Mutating chỉ sửa, không bao giờ deny.” | Mutating webhook cũng có thể trả `allowed:false`. |
| “Validating webhook có thể trả JSONPatch sửa Pod.” | Validation chỉ allow/deny, không mutate object. |
| “Admission chạy trước RBAC.” | Admission thường nằm sau authentication/authorization trong luồng yêu cầu. |
| “RBAC cho phép create thì admission luôn allow.” | Admission có thể chặn request đã qua RBAC. |
| “Admission có thể ngăn GET/LIST/WATCH Secrets.” | GET/LIST/WATCH không qua admission theo cơ chế này; cần authorization. |
| “Một policy match pods sẽ tự kiểm soát mọi PodTemplate của Deployment.” | Pod và Deployment là các API resources khác; controller có Pod CREATE riêng. |
| “Pod CREATE allow nghĩa Pod chắc Ready.” | Scheduler/kubelet/image/volume/network vẫn có thể lỗi. |
| “LimitRange chỉ là validating policy.” | `LimitRanger` vừa default/mutate vừa enforce limits. |
| “ResourceQuota tự điền CPU requests.” | Quota chủ yếu kiểm soát tổng nhu cầu, không phải cơ chế defaulting cho mọi container. |
| “VPA/HPA và admission là cùng một controller.” | Admission xử lý request, autoscaler reconcile workload/replicas/resources qua API. |
| “Client dry-run pass nghĩa production apply pass.” | Client dry-run không chứng minh server admission. |
| “Server dry-run luôn vô tác động ngoài cluster.” | Webhook phải khai báo và thực hiện đúng `sideEffects`; không tin webhook lỗi. |
| “Tạo MutatingWebhookConfiguration là tự có webhook server.” | Cần endpoint TLS/service/implementation đang chạy. |
| “Mọi webhook được gọi đúng một lần theo thứ tự cố định.” | Không dựa vào order; mutation có thể reinvoke. |
| “`reinvocationPolicy: IfNeeded` bảo đảm A luôn chạy sau B.” | Chỉ hỗ trợ cơ chế có điều kiện, không định nghĩa thứ tự cố định. |
| “`failurePolicy: Ignore` bỏ cả explicit deny.” | Explicit `allowed:false` vẫn deny; Ignore liên quan lỗi webhook invocation. |
| “`failurePolicy: Fail` luôn tốt nhất.” | Có rủi ro outage nếu webhook không HA, phải cân bằng security/availability. |
| “Webhook cần log full AdmissionReview để audit.” | Có thể chứa Secret/PII; phải redact và hạn chế logs. |
| “`objectSelector` là security boundary chắc chắn.” | User có thể chỉnh labels nếu không bị bảo vệ. |
| “`namespaceSelector` không thể bị bypass.” | Namespace labels/ownership phải được bảo vệ. |
| “ValidatingAdmissionPolicy cần viết HTTPS server.” | CEL VAP là cơ chế native validation, không cần tự vận hành validating webhook cho rule ấy. |
| “Mọi cluster đều có sẵn MutatingAdmissionPolicy CEL giống nhau.” | API/tính năng mutation tùy version/distribution, phải kiểm tra. |
| “Policy mới sẽ tự sửa Pods cũ.” | Admission đánh giá request, không tự reconcile toàn bộ object cũ. |
| “Webhook fail thì chỉ một ứng dụng bị ảnh hưởng.” | Match rộng và Fail có thể chặn tạo Pods trên nhiều namespaces. |
| “Chỉ sửa failurePolicy thành Ignore là xong incident.” | Có thể làm fail-open security hoặc bỏ injection bắt buộc. |
| “Pod không có sidecar là lỗi ứng dụng.” | Có thể webhook selector/failurePolicy/endpoint bị lỗi. |
| “`Warn` có nghĩa request bị deny.” | Warning và denial là actions khác nhau. |
| “Validation allow có nghĩa cloud IAM và Kubernetes RBAC đều đúng.” | Admission không thay authorization và external identity. |

## 17. Checklist thiết kế, triển khai và review admission

### 17.1. Hiểu đúng chính sách

- [ ] Xác định policy cần **mutate** hay **validate**, và lý do chọn.
- [ ] Biết mutator có thể deny; validator không được trả patch.
- [ ] Đã phân biệt API defaulting, schema validation, RBAC, admission, scheduler và controller reconciliation.
- [ ] Xác định operations CREATE/UPDATE/DELETE/CONNECT và resource/subresource cần match.
- [ ] Kiểm tra liệu built-in admission như LimitRange/ResourceQuota/PodSecurity đã đáp ứng chưa.
- [ ] Không sử dụng admission thay cho quyền read `GET/LIST/WATCH`.
- [ ] Xác định nguồn dữ liệu tin cậy cho các field được mutate.
- [ ] Không tự gán security-sensitive labels/annotations từ dữ liệu user tự khai.
- [ ] Nếu nhiều mutators cùng sửa object, thiết kế idempotence và field ownership.
- [ ] Có validating guardrail kiểm tra object sau mutation.

### 17.2. Webhook/API và vận hành

- [ ] Webhook service/endpoint hoạt động và có HTTPS CA/certificate rotation.
- [ ] API server có đường mạng tới webhook Service, không chỉ Pod-to-Pod.
- [ ] `AdmissionReview`, `request.uid`, `patchType`, JSONPatch và các null fields được xử lý đúng.
- [ ] `admissionReviewVersions` tương thích API server và webhook.
- [ ] `sideEffects` đúng contract, server-side dry-run được kiểm thử.
- [ ] `failurePolicy` có threat model: fail-close cần HA, fail-open có guardrail phù hợp.
- [ ] `timeoutSeconds` được chọn theo latency SLO, không che handler chậm.
- [ ] Có nhiều replicas, requests/limits, readiness, PDB và bootstrap/repair path.
- [ ] `namespaceSelector`/`objectSelector` không bị actor không tin cậy tự chỉnh để bypass.
- [ ] `matchPolicy`/`matchConditions` được kiểm chứng trên resources/version thực.
- [ ] Không phụ thuộc thứ tự mutating/validating webhooks.
- [ ] Không bật `reinvocationPolicy` mà quên idempotence tests.
- [ ] Admission logs không chứa Secret/token/PII raw.
- [ ] Có alert latency, timeout, reject rate và webhook availability.

### 17.3. Phạm vi và rollout

- [ ] Namespace owner/labels, exception controls và hệ thống namespaces được review.
- [ ] Policy deployment sử dụng IaC/GitOps có code review và rollback.
- [ ] Canary dùng namespace không chứa workload production trước.
- [ ] Có test positive và negative cho policy.
- [ ] Có test client vs server dry-run, không chỉ lint YAML.
- [ ] Nếu dùng VAP CEL, có ValidatingAdmissionPolicyBinding và `validationActions` đúng.
- [ ] Đã quan sát Warn/Audit trước khi chuyển sang Deny khi phù hợp.
- [ ] Đã test Deployment→ReplicaSet→Pod admission và các controller-created objects.
- [ ] Đã test Update/Delete và những subresources được yêu cầu.
- [ ] Có đường break-glass được duyệt không phụ thuộc webhook đang hỏng.
- [ ] Sau rollout, verify ứng dụng Ready, không chỉ object admission allow.
- [ ] Có kế hoạch kiểm soát drift trên Pods cũ không tự bị admission policy mới sửa.

### 17.4. Troubleshooting

- [ ] Đã xác nhận kubeconfig context, caller, namespace và verb/resource RBAC.
- [ ] Phân biệt Forbidden vì RBAC với deny từ webhook/policy.
- [ ] Xem ReplicaSet Events khi Deployment apply thành công nhưng Pod không được tạo.
- [ ] Xem LimitRange, ResourceQuota, PodSecurity labels và admission webhooks theo quyền.
- [ ] Khi timeout, kiểm tra endpoint/TLS/CA/NetworkPolicy từ phía control plane.
- [ ] Không chỉnh `failurePolicy: Ignore` trên production như workaround tự phát.
- [ ] Không xóa MutatingWebhookConfiguration/ValidatingWebhookConfiguration hàng loạt.
- [ ] Có audit/log đã redact đủ để truy vết UID/policy/outcome.
- [ ] Nếu policy làm nghẽn control plane, recovery chỉ do platform owner với thay đổi tối thiểu và có audit.

## 18. Câu hỏi tự kiểm tra

1. Mutating admission và validating admission khác nhau ở **khả năng sửa object** như thế nào?
2. Mutating webhook có thể trả `allowed:false` không?
3. Validating webhook có thể trả JSONPatch để sửa Pod không?
4. Admission nằm trước hay sau các kiểm tra authentication/authorization cơ bản?
5. Một user có RBAC `create pods` có bị admission chặn Pod privileged không?
6. Admission có phải công cụ chính để chặn `get secrets` không?
7. Server-side dry-run khác client-side dry-run ở điểm nào?
8. Vì sao việc thấy `resources.requests` xuất hiện sau server-side dry-run chưa chứng minh có mutating webhook HTTP?
9. Built-in plugin nào có thể vừa default resources vừa enforce min/max?
10. `ResourceQuota` khác `LimitRange` về mục tiêu kiểm soát?
11. MutatingWebhookConfiguration có tự cài server handler không?
12. Một webhook cần những thành phần TLS/network/Service nào để API server gọi được?
13. `AdmissionReview.request.uid` phải được trả về thế nào?
14. Mutating webhook thường dùng định dạng patch nào?
15. Vì sao JSON Pointer trong tên annotation cần escape dấu slash?
16. Tại sao mutation cần idempotent?
17. `reinvocationPolicy: IfNeeded` có bảo đảm đúng một lần gọi và thứ tự webhook cố định không?
18. Vì sao validation cần kiểm tra object **sau mutation**?
19. Một validating webhook có được dựa vào side effect của validating webhook khác không?
20. `failurePolicy: Fail` có thể gây ảnh hưởng gì khi webhook endpoint không khỏe?
21. `failurePolicy: Ignore` có bỏ qua một explicit `allowed:false` hợp lệ không?
22. `timeoutSeconds` lớn có tự chữa được webhook external dependency chậm không?
23. Hai giá trị `sideEffects` nào thường được khai báo để hỗ trợ dry-run trong admissionregistration v1?
24. Vì sao server-side dry-run vẫn cần đánh giá sideEffects của webhook?
25. `namespaceSelector` và `objectSelector` có thể bị actor không tin cậy lạm dụng ra sao?
26. Nếu webhook chỉ match Pod CREATE, nó có chặn trực tiếp Deployment object mới không?
27. Deployment được tạo nhưng ReplicaSet báo `FailedCreate` do admission deny, bạn kiểm tra ở đâu?
28. Pod đã tồn tại nhưng `FailedScheduling` có phải admission đang chặn Pod CREATE không?
29. ValidatingAdmissionPolicy dùng ngôn ngữ biểu thức nào?
30. ValidatingAdmissionPolicyBinding quyết định những yếu tố gì?
31. Có nên dùng `Warn`/`Audit` trước `Deny` khi rollout policy lớn không?
32. Policy CEL validation có thể inject sidecar không?
33. Khi policy yêu cầu image registry được duyệt, mutation rewrite image hay validation deny thường dễ audit hơn?
34. Vì sao một webhook có thể trở thành điểm lỗi chung của nhiều workloads?
35. Vì sao không nên log raw `AdmissionReview.request.object`?
36. Một Pod được inject sidecar có thể ảnh hưởng HPA/scheduler như thế nào?
37. Khi cluster có policies cũ, admission policy mới có tự sửa tất cả Pods đã chạy không?
38. Trong lab, giá trị CPU nào từ LimitRange được thêm cho Pod thiếu resources?
39. Pod request CPU `600m` và limit `800m` so với `max.cpu=400m` sẽ xảy ra gì?
40. Tại sao server dry-run Pod hợp lệ chưa chứng minh ứng dụng sẵn sàng phục vụ traffic?
41. Một mutator tự gán `security-approved=true` theo namespace không được bảo vệ có nguy cơ gì?
42. Vì sao cần review quyền thay đổi WebhookConfigurations, VAP và namespace labels?
43. Khi webhook fail-closed và chính nó không thể rollout, platform cần chuẩn bị điều gì?
44. Ngoài chính sách admission, cần những lớp nào để bảo vệ Secret và danh tính workload?
45. Cách phân biệt error do RBAC, admission và runtime dựa vào tín hiệu nào?

**Gợi ý trả lời:** (1) Mutating có thể sửa, validating không; (2) có; (3) không; (4) sau; (5) có; (6) không, dùng RBAC/authorization; (7) server gọi admission mà không persist, client không; (8) built-in defaulting/LimitRanger cũng có thể thêm; (9) LimitRanger; (10) quota tổng so với defaults/min/max; (11) không; (12) endpoint HTTPS/Service/CA/network/readiness; (13) copy đúng request.uid; (14) base64-encoded JSONPatch; (15) JSON Pointer dùng `~1` thay dấu `/`; (16) có thể reinvoke/nhiều mutators; (17) không; (18) kiểm soát object sẽ được lưu; (19) không nên; (20) block create/update, ảnh hưởng availability; (21) không; (22) không; (23) None và NoneOnDryRun; (24) webhook vẫn được gọi và không được tạo tác động ngoài ý muốn; (25) tự đổi labels để né matching; (26) không, nhưng Pod do controller tạo sẽ bị kiểm tra; (27) `describe replicaset`/Events; (28) không, scheduler khác admission; (29) CEL; (30) policy, matching scope và validationActions; (31) có khi policy/tool hỗ trợ; (32) không; (33) validation deny thường rõ trách nhiệm hơn; (34) API server phụ thuộc webhook trên critical path; (35) có thể chứa Secret/PII; (36) tăng resource requests/usage, thay scheduling/HPA; (37) không; (38) CPU request 100m, limit 200m; (39) deny; (40) còn scheduler/kubelet/image/volume/app; (41) attacker có thể được gắn trust label không hợp lệ; (42) có thể bypass/đổi security controls; (43) HA, bootstrap exemptions và break-glass runbook; (44) RBAC, Pod Security, network, encryption, IAM, audit; (45) `auth can-i`, error/status/event admission và Pod runtime/controller events.

## Tổng kết

**Mutating admission và validating admission bổ trợ nhau nhưng không làm cùng một việc.** Mutating admission có thể **bổ sung hoặc sửa** object trước khi lưu — chẳng hạn điền CPU/memory defaults, gắn metadata hoặc inject sidecar — và cũng có thể deny nếu không xử lý an toàn. Validating admission **đánh giá object/request và cho phép hoặc từ chối**, không tự đưa JSONPatch để sửa. Cả hai nằm trong quá trình xử lý Kubernetes API **sau những kiểm tra xác thực/phân quyền thích hợp**, không thay RBAC, scheduler hay controller reconciliation.

Trong thực tế, Kubernetes có cả **built-in admission** (như LimitRanger, ResourceQuota, PodSecurity), **dynamic webhooks** qua MutatingWebhookConfiguration/ValidatingWebhookConfiguration và **ValidatingAdmissionPolicy bằng CEL**. Không phải mọi thay đổi object đều do HTTP mutating webhook; API defaulting và LimitRanger cũng có thể điền field. Không phải mọi deny đều do validating webhook; schema validation, RBAC, built-in plugins hoặc mutating webhook deny cũng có thể từ chối.

Thiết kế an toàn là **mutate những defaults có nguồn đáng tin cậy → validate những bất biến bắt buộc → test server-side dry-run với dữ liệu giả → rollout canary có monitoring → bảo vệ webhook HA/TLS/network và phạm vi selector → có runbook rollback**. Khi lỗi xảy ra, cần xác định request bị từ chối **trước khi object được lưu** hay Pod đã được tạo nhưng không schedule/khởi động được. Cách phân biệt đúng hai pha admission giúp giữ chính sách nhất quán mà không biến webhook thành điểm nghẽn của cả cluster.



