# Admission webhook, cấu hình TLS và phạm vi đối tượng áp dụng

> **Chương:** Admission và chính sách  
> **Phạm vi module:** Kubernetes điều phối workload theo trạng thái mong muốn, từ Pod/Deployment/Service tới networking, lưu trữ, scheduling, RBAC và autoscaling. Admission webhook là một điểm kiểm soát tại API server, có thể *biến đổi* hoặc *kiểm tra* đối tượng trước khi Kubernetes chấp nhận thao tác tạo, sửa, xóa hoặc kết nối tương ứng. Bài này tập trung vào **đường gọi admission webhook**, **TLS trust giữa API server và webhook server**, và **cách chọn chính xác đối tượng/request mà webhook áp dụng**, cùng thiết kế vận hành không biến policy thành điểm gây gián đoạn toàn cluster.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đặt **admission** đúng vị trí trong luồng API: sau authentication và authorization, trước khi đối tượng được lưu/thực thi ở bước liên quan.
2. Phân biệt `MutatingWebhookConfiguration` và `ValidatingWebhookConfiguration`, hiểu mutation, validation, reinvocation và thứ tự xử lý tổng quát.
3. Đọc `AdmissionReview` request/response, `uid`, `operation`, `kind`, `resource`, `subResource`, `object`, `oldObject`, `dryRun`, `userInfo`.
4. Hiểu khi nào webhook được API server gọi và khi nào **không** được gọi; admission không phải request proxy của mọi `GET`, `LIST`, `WATCH`.
5. Cấu hình `clientConfig.service` với `namespace`, `name`, `path`, `port`; phân biệt Service port, `targetPort`, Pod listener và network path từ control plane.
6. Giải thích TLS certificate, private key, CA, `caBundle`, SAN DNS, hostname validation, expiration và certificate rotation.
7. Phân tích `rules.operations`, `apiGroups`, `apiVersions`, `resources`, `scope` để tránh webhook vô ý bắt mọi object.
8. Phân biệt `namespaceSelector`, `objectSelector`, `matchConditions` (CEL), `matchPolicy` và thứ tự/phạm vi của chúng.
9. Dùng `failurePolicy: Fail` hoặc `Ignore` theo mức độ an toàn/availability, cùng `timeoutSeconds` hợp lý và quan sát lỗi.
10. Đánh giá `sideEffects`, dry-run, `reinvocationPolicy`, tương tác giữa nhiều mutating/validating webhooks và idempotency.
11. Thiết kế webhook không chặn chính Pod/Service/Secret/Endpoints cần để webhook hoạt động.
12. Thực hành đọc webhook configurations hiện hữu **chỉ đọc**, kiểm các selectors/TLS/reachability theo quyền.
13. Mô tả một webhook minh họa theo namespace lab, kiểm trạng thái Pod label bằng request/response hợp lệ, không yêu cầu thao tác production.
14. Chẩn đoán các lỗi `x509`, `certificate signed by unknown authority`, `context deadline exceeded`, `no endpoints available`, timeout và AdmissionReview malformed.
15. Xây runbook rollout, canary, observability, HA, break-glass/rollback và thay CA certificate an toàn.

---

## 1. Admission webhook nằm ở đâu?

Luồng xử lý khái niệm một request tạo Pod:

```mermaid
flowchart LR
    C["kubectl / GitOps / controller"] --> TLS["HTTPS tới kube-apiserver"]
    TLS --> AUTHN{"Authentication"}
    AUTHN -->|Sai| R401["401 Unauthorized"]
    AUTHN --> AUTHZ{"Authorization / RBAC"}
    AUTHZ -->|Không có quyền| R403["403 Forbidden"]
    AUTHZ --> MUT["Mutating admission: built-in + webhooks"]
    MUT --> VAL["Validating admission: built-in + webhooks"]
    VAL -->|Denied| REJECT["API request bị từ chối"]
    VAL -->|Allowed| STORE["Đối tượng được ghi / hành động API tiếp tục"]
    STORE --> RECON["Controller/scheduler/kubelet reconcile"]
```

Đây là sơ đồ để tư duy, không phải khẳng định mọi API/subresource đi cùng các bước persistence giống nhau. Kubernetes có nhiều admission plugins và tài nguyên không nhất thiết được lưu trong etcd, chẳng hạn một số review/connection subresources.

**Admission** không thay thế:

- **Authentication:** xác minh caller là ai.
- **Authorization (RBAC):** caller được `create pods`, `patch deployments`, `delete secrets`... hay không.
- **Runtime enforcement:** Pod Security, Linux capabilities, NetworkPolicy, image policy, node/kubelet protection...
- **Application authorization:** người dùng được xem/chỉnh bản ghi nghiệp vụ nào.

Một user có thể vượt qua RBAC nhưng bị admission từ chối vì Pod sai policy. Ngược lại, webhook trả `allowed: true` **không cấp thêm RBAC permission** cho user đã bị API server từ chối ở bước authorization.

### 1.1. Vì sao cần webhook khi đã có RBAC?

RBAC thường giới hạn **verb/resource/scope**, nhưng không mô tả mọi điều kiện trên trường bên trong object.

Ví dụ:

```text
Developer có create deployments trong namespace team-a.
```

Nhóm vận hành muốn thêm policy:

- Image phải lấy từ registry được phê duyệt.
- Pod phải có `resources.requests` hợp lý.
- Container không được privileged.
- Chỉ được dùng ServiceAccount thuộc allowlist.
- Không được mount những Secrets nhạy cảm.
- Object phải có labels phục vụ quản trị.

Những điều kiện này thường cần **admission policy hoặc controller/pipeline** bổ sung. Không cấp `cluster-admin` để giải quyết validation lỗi, và cũng không coi một admission webhook là biện pháp cô lập duy nhất nếu có paths khác tạo workload.

### 1.2. Tính chất đồng bộ

Admission webhook được gọi khi kube-apiserver đang xử lý request. Nếu webhook chậm, request API có thể phải **đợi** cho tới khi nhận kết quả hoặc hết timeout.

Điều này tạo thêm một dependency vận hành:

```text
Webhook server không Ready
  → API server không nhận được admission response
  → tùy failurePolicy, request có thể bị từ chối hoặc bỏ qua webhook
```

Một lỗi webhook có cấu hình quá rộng có thể ảnh hưởng Deployment rollouts, Jobs, Service updates hoặc việc vận hành của chính cluster.

### 1.3. Webhook không nhìn thấy mọi hành vi

- Những thao tác `get/list/watch` thông thường không đi qua admission webhooks.
- Một Pod đã Running không tự bị webhook "quay lại kiểm tra" chỉ vì policy mới được cài.
- Thay `MutatingWebhookConfiguration` không tự rewrite mọi object đang tồn tại.
- Update workload template được xử lý tại API request tương ứng; các Pods về sau khi controller tạo cũng có admission riêng.
- Xác nhận webhook allow không chứng minh application chạy đúng hoặc Pod được scheduler đặt node.

---

## 2. Hai loại admission webhooks

| Tiêu chí | Mutating webhook | Validating webhook |
| --- | --- | --- |
| Kubernetes configuration | `MutatingWebhookConfiguration` | `ValidatingWebhookConfiguration` |
| Mục tiêu chính | Sửa nội dung object/request bằng JSONPatch | Cho phép hoặc từ chối request |
| Có thể trả patch? | Có, với định dạng API hỗ trợ | Không dùng để mutate |
| Ví dụ | Thêm label/annotation, inject sidecar, default fields có kiểm soát | Cấm privileged Pod, kiểm image/ServiceAccount policy |
| Được gọi khi? | Trong mutating admission phase | Sau mutating phase, trong validating phase |
| Reinvocation? | Có `reinvocationPolicy` theo hỗ trợ | Không có cơ chế patch/reinvocation như mutating |
| Rủi ro | Side effects, conflict, patch thiếu idempotency | Lỗi scope/TLS/failurePolicy chặn API writes |

### 2.1. Mutating webhook: một ví dụ nhỏ

Request tạo Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo
  namespace: admission-lab
spec:
  containers:
    - name: app
      image: nginx:stable
```

Một mutating webhook có thể thêm:

```yaml
metadata:
  labels:
    platform.example.com/managed: "true"
```

Object mà bước validating admission nhìn thấy có thể đã chứa label đó. Nhưng mutation không có nghĩa Pod đã được lưu hoặc chạy; validating admission khác vẫn có thể từ chối.

### 2.2. Validating webhook: một ví dụ nhỏ

Chính sách:

```text
Trong namespace được quản lý,
mọi Pod mới phải có label environment=lab.
```

Webhook đọc `AdmissionReview` và nếu thiếu label thì trả:

```json
{
  "uid": "same-as-request-uid",
  "allowed": false,
  "status": {
    "code": 403,
    "message": "Pod phải có label environment=lab"
  }
}
```

Đây là nội dung **`response` nằm trong AdmissionReview**, không phải HTTP response body đứng riêng như JSON trên. Webhook thường trả HTTP `200` kèm `AdmissionReview.response.allowed=false` cho một **admission denial hợp lệ**.

### 2.3. Thứ tự xử lý và các webhook khác

Theo mô hình khái quát:

1. Authentication.
2. Authorization.
3. Mutating admission (built-in và dynamic).
4. Object/defaulting/conversion/validation steps liên quan tùy API.
5. Validating admission.
6. API request được chấp nhận hoặc từ chối.

Không thiết kế phụ thuộc vào **một thứ tự cố định giữa tất cả mutating webhooks** hay vào tên webhook theo thứ tự chữ cái. Validating webhooks có thể được gọi theo cách song song trong implementation; chính sách phải **không phụ thuộc** webhook A đã validate trước B.

### 2.4. Webhook nào nên chọn?

- **Có thể đặt mặc định hữu ích mà không che lỗi của người dùng?** Mutating.
- **Cần cưỡng chế quy tắc bảo mật, không cho ghi object sai?** Validating.
- **Chỉ cần quy tắc CEL đơn giản trên object?** Cân nhắc **ValidatingAdmissionPolicy** tích hợp API thay vì chạy webhook server.
- **Quy tắc đã có Pod Security Admission/ResourceQuota/LimitRange chuẩn?** Ưu tiên cơ chế sẵn có trước khi tự vận hành webhook.

Webhook tự viết nên là **ngoại lệ có mục đích rõ**, vì nó kéo theo TLS, network, HA, policy versioning và failure modes riêng.

---

## 3. Điều gì được gửi tới webhook? `AdmissionReview`

Kube-apiserver gửi HTTP POST với `AdmissionReview`, dùng API version đã thương lượng theo `admissionReviewVersions`.

Request minh họa **đã giản lược**:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "request": {
    "uid": "REQUEST-UID-123",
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
    "requestKind": {
      "group": "",
      "version": "v1",
      "kind": "Pod"
    },
    "requestResource": {
      "group": "",
      "version": "v1",
      "resource": "pods"
    },
    "name": "demo",
    "namespace": "admission-lab",
    "operation": "CREATE",
    "userInfo": {
      "username": "system:serviceaccount:admission-lab:deployer"
    },
    "object": {
      "apiVersion": "v1",
      "kind": "Pod",
      "metadata": {
        "name": "demo",
        "namespace": "admission-lab"
      },
      "spec": {
        "containers": [
          {
            "name": "app",
            "image": "nginx:stable"
          }
        ]
      }
    },
    "oldObject": null,
    "dryRun": false,
    "options": {}
  }
}
```

Không phải mọi field đều luôn xuất hiện hoặc có giá trị như trên; ví dụ này cho người học biết những thông tin thường hữu ích.

### 3.1. `uid` là correlation key

`request.uid` định danh **một admission call**, giúp client đối chiếu response tương ứng.

Webhook **phải trả đúng UID** trong `response.uid`. Không phải Pod UID, user UID hay phiên bản của object.

### 3.2. `operation` khác HTTP method

Các admission operations có thể bao gồm:

```text
CREATE
UPDATE
DELETE
CONNECT
```

Ví dụ, `PATCH` của kubectl có thể đi vào admission dưới dạng **`UPDATE`** tùy API semantics, không có operation `PATCH` riêng trong admission rules.

Lệnh `kubectl get pods` không phải `CONNECT`. Một số subresources streaming dùng `CONNECT`, với rules riêng nếu thật sự muốn bắt các operations ấy.

### 3.3. `object` và `oldObject`

| Operation | `object` | `oldObject` |
| --- | --- | --- |
| `CREATE` | Đối tượng mới | Thường null |
| `UPDATE` | Phiên bản đề xuất mới | Object đã tồn tại trước update |
| `DELETE` | Có thể null | Object hiện có/bị xóa theo API semantics |
| `CONNECT` | Có thể là options object theo subresource | Theo request/subresource semantics |

Không viết validation chỉ nhìn `request.object.metadata.labels` rồi crash trên `DELETE` khi `object=null`. Xử lý `operation`, nil/null và request kinds rõ ràng.

### 3.4. `kind/resource` và `requestKind/requestResource`

Khi `matchPolicy: Equivalent` và Kubernetes API có phiên bản tương đương, API server có thể convert object cho webhook; các field như `requestKind/requestResource` mô tả loại resource gốc của client, còn `kind/resource` mô tả loại gửi cho webhook.

Đừng dùng `requestKind` thay `kind` một cách tùy tiện trong logic schema của webhook. Hãy chọn version/schema được hỗ trợ và test API conversion.

### 3.5. `userInfo` có ích nhưng không thay authentication bên ngoài

`userInfo` là thông tin API server chuyển đến webhook **sau authentication**. Nhưng chính webhook phải bảo vệ endpoint khỏi những clients không được phép giả lập AdmissionReview, vì một HTTP caller độc lập có thể gửi JSON có `userInfo` giả.

Khi triển khai webhook:

- Không expose webhook endpoint công khai.
- Giới hạn network access/control-plane reachability.
- Dựa vào mối quan hệ trust với API server và chính sách kết nối phù hợp.
- Không dùng một webhook HTTP endpoint như public service cho khách hàng.

### 3.6. `dryRun`

Khi client gọi server-side dry-run:

```bash
kubectl apply --dry-run=server -f pod.yaml
```

AdmissionReview có thể mang:

```json
"dryRun": true
```

Webhook phải **không tạo side effects làm thay đổi thế giới bên ngoài** khi dry-run. `sideEffects` trong webhook config là cam kết mà API server dùng để xác định có thể gọi hay cần từ chối dry-run.

---

## 4. Response đúng chuẩn, denial và lỗi

Một validating admission webhook cho phép:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "REQUEST-UID-123",
    "allowed": true
  }
}
```

Từ chối có giải thích:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "REQUEST-UID-123",
    "allowed": false,
    "status": {
      "code": 403,
      "message": "Missing label environment=lab"
    }
  }
}
```

Các JSON trên dùng `REQUEST-UID-123` minh họa; code production phải lấy UID từ request thật.

### 4.1. Tại sao HTTP 200 vẫn là admission denied?

API server muốn nhận một **protocol response** hợp lệ. Do đó:

```text
HTTP 200 + AdmissionReview.response.allowed=false
    → request bị từ chối theo policy

HTTP timeout/TLS failure/connection refused/malformed response
    → lỗi gọi webhook; failurePolicy quyết định đường đi
```

Đây là khác biệt quan trọng khi đọc logs. `failurePolicy: Ignore` không phải "bỏ qua tất cả webhook denials": nếu webhook trả denial hợp lệ, request vẫn bị deny.

### 4.2. `status.message` dành cho người vận hành

Một denial tốt nên có:

- Tên policy/rule.
- Trường không hợp lệ.
- Hành động sửa lỗi cụ thể.
- Không in Secret values, bearer token hoặc thông tin nhạy cảm.
- Không tiết lộ chi tiết nội bộ không cần thiết.

Ví dụ:

```text
policy required-label: Pod cần metadata.labels["environment"] thuộc {lab, staging}
```

tốt hơn một message:

```text
permission denied
```

không có context.

### 4.3. Validating webhook không trả JSONPatch

Validating webhook dùng `allowed`, `status`, `warnings` hoặc `auditAnnotations` khi API hỗ trợ; nếu cần mutate, sử dụng **mutating webhook**.

Mutating webhook khi patch có thể trả:

```json
{
  "response": {
    "uid": "REQUEST-UID-123",
    "allowed": true,
    "patchType": "JSONPatch",
    "patch": "BASE64_ENCODED_JSON_PATCH"
  }
}
```

`patch` không phải YAML và không phải chuỗi JSONPatch thô; đây là **base64** của JSON Patch list theo RFC 6902. Webhook phải chỉ patch fields hợp lệ và giữ semantics của object.

### 4.4. `warnings` không phải denial

Có thể trả warning để người dùng biết policy sẽ thay đổi trong tương lai, ví dụ một image registry sắp bị hạn chế. Warning không chặn request khi `allowed: true`, và không tự thay audit policy.

Không dùng warnings thay validation nếu security requirements đòi hỏi enforcement.

---

## 5. Cấu trúc `ValidatingWebhookConfiguration`

Manifest minh họa cho **namespace lab được label**, chỉ kiểm `CREATE` Pod. Không áp trực tiếp vào cluster dùng chung nếu webhook Service/TLS chưa có và chưa được platform team phê duyệt.

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingWebhookConfiguration
metadata:
  name: require-lab-label.example.com
webhooks:
  - name: require-lab-label.example.com
    admissionReviewVersions:
      - v1
    sideEffects: None
    timeoutSeconds: 3
    failurePolicy: Ignore
    matchPolicy: Equivalent
    clientConfig:
      service:
        name: admission-policy
        namespace: admission-lab
        path: /validate
        port: 443
      caBundle: BASE64_ENCODED_CA_PEM
    rules:
      - operations: ["CREATE"]
        apiGroups: [""]
        apiVersions: ["v1"]
        resources: ["pods"]
        scope: Namespaced
    namespaceSelector:
      matchLabels:
        admission-policy.example.com/enabled: "true"
```

**Cảnh báo:** `caBundle: BASE64_ENCODED_CA_PEM` là placeholder, không phải certificate. Nếu apply nguyên văn, webhook sẽ có lỗi schema hoặc TLS. `failurePolicy: Ignore` chỉ là lựa chọn giảm blast radius cho **bài lab**, không phải recommendation cho mọi validating security policy.

### 5.1. Vì sao tên webhook thường là dạng DNS?

`webhooks[].name` thường cần tên duy nhất và theo định dạng DNS phù hợp, ví dụ:

```text
require-lab-label.example.com
```

Kubernetes dùng tên để nhận diện/log errors. `webhooks[].name` không phải hostname webhook server và không phải DNS mà TLS cần khớp.

### 5.2. `metadata.name` khác webhook name

```text
ValidatingWebhookConfiguration.metadata.name
  = require-lab-label.example.com

webhooks[0].name
  = require-lab-label.example.com
```

Hai tên có vai trò khác nhau. Một configuration có thể chứa nhiều `webhooks` entries, mỗi entry có selectors/rules/failurePolicy riêng.

Không bắt buộc chúng cùng giá trị, nhưng đặt tên nhất quán và có ownership giúp audit/debug.

### 5.3. Namespace là phạm vi object, không phải scope của configuration

`ValidatingWebhookConfiguration` bản thân là **cluster-scoped**. Nhưng một webhook entry có thể dùng:

```yaml
rules:
  - scope: Namespaced
namespaceSelector:
  ...
```

để chỉ chọn namespaced resources trong những namespaces có label phù hợp.

Điều này tạo khác biệt:

- Quyền **quản lý webhook configuration** là quyền cluster-level, rất nhạy cảm.
- Phạm vi **requests bị webhook bắt** có thể được giới hạn bằng selectors/rules.

### 5.4. Chỉ có `clientConfig` chưa đủ đảm bảo scope an toàn

Nếu cấu hình:

```yaml
rules:
  - operations: ["*"]
    apiGroups: ["*"]
    apiVersions: ["*"]
    resources: ["*"]
```

webhook có thể bắt rất nhiều API writes, gồm resources ngoài ý định. Một lỗi TLS/latency có thể gây ảnh hưởng rộng.

Cho bài học và ứng dụng mới, ưu tiên một tập rõ:

```yaml
operations: ["CREATE", "UPDATE"]
apiGroups: [""]
apiVersions: ["v1"]
resources: ["pods"]
scope: Namespaced
```

và `namespaceSelector`/`matchConditions` như cần thiết.

---

## 6. `MutatingWebhookConfiguration` và JSONPatch

Một mutating webhook có thể thêm label mặc định trong namespace lab:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: MutatingWebhookConfiguration
metadata:
  name: add-lab-label.example.com
webhooks:
  - name: add-lab-label.example.com
    admissionReviewVersions: ["v1"]
    sideEffects: None
    timeoutSeconds: 3
    failurePolicy: Ignore
    reinvocationPolicy: IfNeeded
    clientConfig:
      service:
        name: admission-policy
        namespace: admission-lab
        path: /mutate
        port: 443
      caBundle: BASE64_ENCODED_CA_PEM
    rules:
      - operations: ["CREATE"]
        apiGroups: [""]
        apiVersions: ["v1"]
        resources: ["pods"]
        scope: Namespaced
    namespaceSelector:
      matchLabels:
        admission-policy.example.com/enabled: "true"
```

Manifest này **chưa runnable** nếu không có webhook server và TLS CA tương ứng. Dùng nó để đọc cấu trúc, không áp vào cluster có workload thật.

### 6.1. JSONPatch thực hiện add vào labels

Một patch khái niệm:

```json
[
  {
    "op": "add",
    "path": "/metadata/labels",
    "value": {
      "environment": "lab"
    }
  }
]
```

Chỉ phù hợp khi `metadata.labels` chưa tồn tại. Nếu object đã có labels, việc replace toàn map có thể **xóa labels khác** và gây lỗi controller/service selector.

Một webhook tốt:

- Nếu labels chưa có, tạo map.
- Nếu labels đã có, add đúng key theo JSON Pointer escaping.
- Nếu key đã đúng, không patch nữa.
- Nếu key xung đột, áp chính sách rõ (reject hay giữ user value), không ghi đè im lặng.
- Không overwrite `ownerReferences`, namespace hoặc immutable fields.

### 6.2. `reinvocationPolicy: IfNeeded`

Một số mutating webhooks có thể được gọi lại khi các mutators khác thay object sau lần đầu. Khi cấu hình `IfNeeded`, webhook phải **idempotent**: chạy lần hai không thêm sidecar duplicate hoặc thay giá trị liên tục.

`Never` là lựa chọn khi không muốn reinvocation theo policy, còn `IfNeeded` không hứa webhook sẽ luôn được gọi chính xác hai lần.

### 6.3. Mutating không có nghĩa luôn an toàn

Một sidecar injection webhook có thể:

- Tăng CPU/memory requests khiến Pods Pending.
- Gắn volume chứa credential không mong đợi.
- Thay readiness/startup behavior.
- Thêm network proxy và certificate dependencies.
- Gây rollout failure khi conflict với app.
- Tạo loop nếu không idempotent.

Không triển khai mutating webhook cho "thêm label nhỏ" nếu một CI defaulting/ValidatingAdmissionPolicy phù hợp là đủ và an toàn hơn.

---

## 7. Server TLS: API server kết nối tới webhook qua đâu?

Với `clientConfig.service`, luồng thường là:

```mermaid
flowchart LR
    API["kube-apiserver process"] -->|"HTTPS (Service DNS/SAN)"| SVC["Service admission-policy.admission-lab.svc :443"]
    SVC -->|"targetPort 8443"| POD["Webhook Pod :8443"]
    POD --> CERT["TLS cert + private key"]
    API --> CA["caBundle trong webhook configuration"]
    CA -. "Xác minh chuỗi chứng chỉ của server" .-> CERT
```

`kube-apiserver` là **TLS client**, còn webhook Pod là **TLS server**. API server phải tin CA ký server certificate và xác minh danh tính endpoint phù hợp.

### 7.1. `clientConfig.service`

```yaml
clientConfig:
  service:
    name: admission-policy
    namespace: admission-lab
    path: /validate
    port: 443
```

Ý nghĩa:

- `namespace`: namespace chứa Kubernetes Service.
- `name`: tên Service, không phải tên Pod.
- `path`: HTTP URL path mà webhook server xử lý (phải bắt đầu bằng `/`).
- `port`: **Service port** API server gọi, không nhất thiết là port mà container listen.

Một Service tương ứng:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: admission-policy
  namespace: admission-lab
spec:
  type: ClusterIP
  selector:
    app: admission-policy
  ports:
    - name: https
      port: 443
      targetPort: 8443
```

Và webhook container:

```yaml
ports:
  - name: webhook-https
    containerPort: 8443
```

Phải có process thực sự **listen TLS trên 8443**. `containerPort` chỉ là metadata/khai báo port; nó không tự khởi động HTTPS server.

### 7.2. Ai cần network reachability?

Không chỉ các Pod khác trong namespace. **Control-plane kube-apiserver** phải truy cập được Service hoặc endpoint theo cách cluster/network implementation hỗ trợ.

Managed control planes có thể có đường routing/firewall rules đặc biệt. Một `curl` từ một Pod trong cluster thành công **không đủ chứng minh kube-apiserver** truy cập được webhook Service.

Ngược lại, NetworkPolicy do CNI enforce có thể ảnh hưởng endpoint từ control plane tùy topology. Phải đọc provider/kube-apiserver network docs, không đoán.

### 7.3. Service phải có endpoints Ready

Nếu Service selector trỏ nhầm label:

```yaml
selector:
  app: admission-policy
```

nhưng Pods chạy:

```yaml
labels:
  app: other-name
```

thì Service có thể không có endpoints khả dụng. API server sẽ gặp lỗi kết nối, dù `caBundle` đúng.

Kiểm:

```bash
kubectl -n admission-lab get service admission-policy

kubectl -n admission-lab get endpointslices \
  -l kubernetes.io/service-name=admission-policy

kubectl -n admission-lab get pods -l app=admission-policy -o wide
```

### 7.4. Không yêu cầu `hostNetwork` hoặc NodePort theo mặc định

Thông thường webhook chạy dưới ClusterIP Service, dùng HTTPS với TLS certificate phù hợp. Một số managed clusters yêu cầu network arrangement riêng, nhưng không bật `hostNetwork`, `hostPort` hoặc NodePort chỉ để chữa lỗi mà không xem trust/security implications.

### 7.5. `clientConfig.url` là lựa chọn khác

Thay vì Kubernetes Service reference, `clientConfig` có thể dùng URL HTTPS. URL phải tuân API schema và endpoint phải reachable từ kube-apiserver.

Nhưng:

- Service reference thường dễ vận hành hơn trong cluster.
- Webhook không nên phụ thuộc Internet public không có security review.
- `url` và `service` không khai báo cùng lúc.
- TLS hostname validation phải khớp URL hostname.
- Không dùng `http://` cho admission webhook.

---

## 8. CA, certificate, private key và `caBundle`

### 8.1. Bốn thành phần phải khớp nhau

| Thành phần | Nằm ở đâu? | Vai trò |
| --- | --- | --- |
| TLS server certificate | Webhook Pod/Secret mount | Chứng minh danh tính server |
| TLS private key | Webhook Pod/Secret mount | Dùng cho TLS handshake, phải giữ bí mật |
| CA certificate / trust bundle | `webhooks[].clientConfig.caBundle` | API server dùng để xác minh server certificate |
| DNS/SAN identity | Trong server certificate | Khớp hostname API server kỳ vọng từ Service/URL |

**Không nhầm** `caBundle` với server certificate/private key. `caBundle` là các certificate tin cậy công khai, không bao giờ chứa private key.

### 8.2. SAN cho Kubernetes Service

Với Service:

```text
admission-policy
namespace: admission-lab
```

cert thường cần DNS SAN như:

```text
admission-policy.admission-lab.svc
```

Có thể thêm:

```text
admission-policy.admission-lab.svc.cluster.local
```

nếu cluster DNS domain và kết nối thực đòi hỏi, nhưng **không mặc định tất cả clusters dùng `cluster.local`**.

Hostname mà kube-apiserver dùng để xác minh certificate theo Service reference phải được certificate SAN bảo phủ. Cài CA đúng nhưng SAN sai vẫn gây x509 hostname validation error.

### 8.3. `caBundle` là byte data trong Kubernetes API

Khi biểu diễn YAML:

```yaml
clientConfig:
  caBundle: BASE64_ENCODED_CA_PEM
```

`caBundle` là một `[]byte` field và xuất hiện trong JSON/YAML dạng base64-encoded bytes của PEM CA certificate(s).

Nó **không** phải:

- Certificate private key.
- Secret name.
- URL tới CA.
- SHA256 fingerprint.
- Một token Kubernetes API.
- Chuỗi PEM raw tùy ý khi API/YAML đang kỳ vọng base64 của bytes.

Nếu dùng cert-manager `cainjector` hoặc operator quản lý `caBundle`, hiểu ai sở hữu field và tránh GitOps overwrite làm bundle mất đồng bộ.

### 8.4. CA dùng ký webhook khác Kubernetes cluster root CA

Các CA phục vụ mục đích khác nhau:

```text
Kubernetes API server TLS CA
  ↔ kubectl / in-cluster client tin API server

Webhook server TLS CA
  ↔ kube-apiserver tin webhook server
```

Có cluster sử dụng cùng PKI hierarchy theo thiết kế, nhưng **không được giả định** `kube-root-ca.crt` trong namespace chính là CA dùng cho mọi webhook certificate.

Không lấy bất kỳ `ca.crt` nào ghép vào `caBundle` để "thử đến khi hết lỗi".

### 8.5. Private key phải được bảo vệ

Server TLS private key thường được mount từ Secret chỉ dành cho webhook workload:

```yaml
volumes:
  - name: serving-cert
    secret:
      secretName: admission-policy-serving-tls
```

Đề xuất:

- SA riêng và RBAC hẹp.
- Secret được quản lý qua cert-manager/platform PKI.
- File mode, non-root access được cấu hình phù hợp.
- Không log key/cert contents.
- Không đưa private key vào Git/plaintext Helm values.
- Chỉ mount Secret vào webhook container thực sự cần.
- Rotate key/cert theo policy và có telemetry về expiration.

---

## 9. TLS verification: các lỗi dễ nhầm

### 9.1. CA đúng, SAN sai

```text
API server kết nối Service admission-policy.admission-lab.svc
Server certificate SAN chỉ có other-service.admission-lab.svc
```

Kết quả có thể là x509 hostname mismatch. Sửa server certificate SAN theo Service DNS thực hoặc sửa Service reference; **không tắt hostname verification**.

### 9.2. SAN đúng, CA không tin

Webhook dùng certificate do CA A ký, nhưng `caBundle` chứa CA B. API server có thể báo:

```text
x509: certificate signed by unknown authority
```

Sửa CA/serving certificate chain đồng bộ và có kế hoạch rotation. Không thêm arbitrary root CA không được phê duyệt.

### 9.3. Certificate hết hạn

Ngay cả khi Service/Pod Ready, TLS handshake có thể thất bại khi server certificate đã hết hạn. Admission requests sẽ bị lỗi theo failurePolicy.

Cần cảnh báo trước ngày hết hạn và kiểm cả serving cert lẫn CA/cross-sign chain. Webhook Pod readiness đơn giản `200 OK` có thể **không phát hiện** TLS certificate expiration nếu probe không thực hiện TLS validation.

### 9.4. Sửa Secret không tự bảo đảm process reload TLS

Một số webhook servers chỉ đọc cert/key lúc startup. Kubelet có thể cập nhật Secret volume eventually nhưng process **không tự reload**.

Giải pháp:

- Dùng server TLS reload logic phù hợp.
- Hoặc controlled rollout/restart webhook Pods sau khi Secret được rotate.
- Kiểm rằng mỗi replica thực sự phục vụ **certificate mới** trước khi xóa CA cũ khỏi bundle.

### 9.5. Không dùng insecureSkipVerify

Admission webhook API không phải nơi để bypass TLS verification. Tránh việc vá kiểm tra bằng proxy không xác minh cert hoặc dùng certificate tự ký không có trust chain thống nhất.

Vận hành đúng là sửa DNS, Service, PKI và `caBundle`, không bỏ TLS.

---

## 10. Phạm vi đối tượng: `rules` là bộ lọc đầu tiên

Một webhook entry chỉ được xét khi request phù hợp với các rule và filters được cấu hình. `rules` sử dụng các trường:

```yaml
rules:
  - operations: ["CREATE", "UPDATE"]
    apiGroups: [""]
    apiVersions: ["v1"]
    resources: ["pods"]
    scope: Namespaced
```

### 10.1. `operations`

Các giá trị thường thấy:

| Operation | Khi nào có thể bắt | Ví dụ |
| --- | --- | --- |
| `CREATE` | Tạo đối tượng | `kubectl create pod`, controller tạo Pod |
| `UPDATE` | Thay đổi đối tượng | `kubectl apply` thay Pod template, `kubectl patch` |
| `DELETE` | Xóa đối tượng | API delete Pod/Secret theo resource rule |
| `CONNECT` | Connect subresource khi API hỗ trợ | Một số requests cho `pods/exec`, `pods/attach`, `pods/portforward` |
| `"*"` | Nhiều operations | Chỉ dùng với lý do rất rõ, không phải mặc định |

**Chú ý:** `PATCH` không phải một trong các giá trị của `operations` trong webhook rule. Kubernetes API patch thường được admission nhìn như `UPDATE` đối với resource được sửa.

### 10.2. `apiGroups`

Đây là API group trong request:

```yaml
apiGroups: [""]
```

cho **core group**, gồm Pods, Services, ConfigMaps, Secrets...

```yaml
apiGroups: ["apps"]
```

cho Deployments, StatefulSets, DaemonSets, ReplicaSets.

```yaml
apiGroups: ["batch"]
```

cho Jobs, CronJobs.

```yaml
apiGroups: ["networking.k8s.io"]
```

cho NetworkPolicies, Ingress ở versions thích hợp.

Không nhầm `apiGroups` với label hay namespace; `apps/v1` có group `apps` và version `v1`.

### 10.3. `apiVersions`

Ví dụ:

```yaml
apiVersions: ["v1"]
```

chỉ định version của tài nguyên trong admission matching theo `matchPolicy`. Với API có nhiều served versions, `Equivalent` và `Exact` có hành vi khác nhau, sẽ phân tích ở mục 13.

### 10.4. `resources` bao gồm subresources cụ thể

```yaml
resources: ["pods"]
```

không tự đồng nghĩa bắt các subresource như:

```text
pods/status
pods/exec
pods/log
pods/portforward
pods/ephemeralcontainers
```

Để chọn thêm `pods/status`:

```yaml
resources: ["pods", "pods/status"]
```

Để chọn một subresource thay vì toàn object:

```yaml
resources: ["deployments/scale"]
```

Không bắt các subresources không phục vụ policy chỉ vì muốn "đảm bảo không lọt". Ví dụ policy yêu cầu label trên Pod create thường không cần bắt `CONNECT` vào Pod exec.

### 10.5. `scope`

Các giá trị:

```yaml
scope: Namespaced
```

chọn resources có namespace.

```yaml
scope: Cluster
```

chọn cluster-scoped resources.

```yaml
scope: "*"
```

chọn cả hai scopes nếu rules khác cũng phù hợp.

`scope` là tính chất **resource**, không phải "webhook Service nằm ở namespace này". Webhook Service có thể nằm ở `admission-system`, trong khi resource nó kiểm tra là Pod tại `team-a`.

### 10.6. Đừng nhầm một Deployment `UPDATE` với Pod `CREATE`

Giả sử user:

```bash
kubectl -n app set image deployment/web web=nginx:stable
```

Kube-apiserver xử lý **UPDATE/PATCH trên Deployment**. Deployment controller có thể sau đó tạo ReplicaSet và Pods trong một chuỗi requests riêng.

Webhook chỉ bắt:

```yaml
resources: ["pods"]
operations: ["CREATE"]
```

sẽ không trực tiếp validate **chính request sửa Deployment template**. Nó có thể bắt các Pod CREATE tiếp theo do controller thực hiện, nhưng đến lúc đó Deployment spec sai đã được lưu; rollout có thể bị chặn nhiều lần.

Để có UX/giám sát tốt, cân nhắc validate cả Pod template của Deployment/Job/StatefulSet/CronJob theo policy tương ứng, đồng thời giữ Pod-level guard để ngăn bypass qua controllers khác.

### 10.7. Hạn chế wildcard và webhook recursion

Không dùng cấu hình rộng như sau nếu không có yêu cầu rõ:

```yaml
rules:
  - operations: ["*"]
    apiGroups: ["*"]
    apiVersions: ["*"]
    resources: ["*"]
    scope: "*"
```

Một webhook bắt cả Pods/Services/Endpoints/Secrets/ValidatingWebhookConfiguration có thể **chặn chính sự phục hồi của nó** khi TLS hoặc Service lỗi. Chọn resources cụ thể và exclude các đường phục hồi, theo blast-radius review.

### 10.8. Các rule được OR, các điều kiện trong rule phải phù hợp

Nhiều entries trong `rules` có thể áp dụng cho các resources khác nhau. Hãy xem chúng như các trường hợp **OR**, trong khi fields của một rule phải cùng match request.

Ví dụ:

```yaml
rules:
  - operations: ["CREATE"]
    apiGroups: [""]
    apiVersions: ["v1"]
    resources: ["pods"]
    scope: Namespaced
  - operations: ["CREATE", "UPDATE"]
    apiGroups: ["apps"]
    apiVersions: ["v1"]
    resources: ["deployments"]
    scope: Namespaced
```

Webhook có thể bắt Pod CREATE **hoặc** Deployment CREATE/UPDATE, nếu các filters còn lại cũng match.

---

## 11. `namespaceSelector`: chọn namespace được áp policy

Ví dụ:

```yaml
namespaceSelector:
  matchLabels:
    admission-policy.example.com/enabled: "true"
```

Webhook sẽ được xét với **namespaced resources** trong những namespaces có label tương ứng, khi rules cũng phù hợp.

### 11.1. Một ví dụ thực tế

Các namespaces:

```text
admission-lab:
  admission-policy.example.com/enabled=true

team-a:
  admission-policy.example.com/enabled=true

kube-system:
  không có label đó
```

Nếu webhook chỉ có rules `CREATE pods` `scope: Namespaced`, thì nó bắt Pod CREATE trong `admission-lab` và `team-a`, **không** bắt Pod CREATE trong `kube-system` theo namespaceSelector này.

### 11.2. NamespaceSelector dùng **labels của Namespace**

Không nhầm:

```yaml
namespaceSelector:
  matchLabels:
    environment: "staging"
```

với:

```yaml
metadata:
  labels:
    environment: "staging"
```

trên chính Pod. `namespaceSelector` so labels của **Namespace object**, không phải Pod labels.

Đối với **Namespace object** được admission xử lý, namespaceSelector có quy tắc đặc biệt sử dụng labels của Namespace được xem xét; đừng mặc định namespaceSelector xử lý cluster-scoped resources khác giống namespaced resources.

### 11.3. Có áp namespaceSelector cho Node không?

Node là cluster-scoped. Một `namespaceSelector` không tạo "namespace của Node" và không phải điều kiện lọc Node tương đương với lọc Pod namespaced.

Nếu webhook có rules bao phủ cluster-scoped resources, cần dùng `scope`, `matchConditions`/resource selectors được hỗ trợ và policy riêng; **không dựa vào namespaceSelector để bảo vệ Node/cluster-scoped changes**.

### 11.4. Dùng namespace label opt-in cho canary

Trước khi đưa policy thành enforcement toàn diện, cách an toàn hơn:

1. Webhook Service/Pods/TLS có sẵn và healthy.
2. Webhook rules hẹp, `failurePolicy` và timeout phù hợp.
3. Chỉ label **namespace lab** với một nhãn opt-in.
4. Dùng server-side dry-run và tài nguyên dummy.
5. Quan sát errors/latency/denials.
6. Mở rộng dần qua change review.

Không lập tức chọn toàn bộ namespace production trong lần triển khai đầu, đặc biệt nếu security policy fail-closed có thể chặn API writes.

### 11.5. Labels là một phần của trust boundary

Nếu một developer có quyền:

```text
patch namespaces
```

và được sửa label mà webhook dùng để chọn namespace, họ có thể **bật/tắt phạm vi policy**.

Do đó:

- Bảo vệ `metadata.labels` liên quan enforcement của Namespace bằng RBAC và admission/policy cấp cluster.
- Audit thay đổi labels opt-in/opt-out.
- Không coi "label không có" là lựa chọn an toàn nếu user có quyền gỡ label.
- Với policies bảo mật bắt buộc, xem xét phạm vi mặc định và chính sách không cho unlabel tùy tiện.

### 11.6. Namespace của webhook server nên ở ngoài phạm vi nguy hiểm

Nếu webhook kiểm `CREATE pods` trong chính namespace nơi webhook Pods chạy, một lỗi của webhook có thể ngăn tạo replacement Pod khi server chết.

Thiết kế thường nên:

```text
admission-system:
  nơi chạy webhook Service/Deployment
  không thuộc opt-in target namespaces

team-a, team-b:
  namespaces cần validate
```

Nhưng **exclude namespace webhook server không đủ** nếu webhook cũng bắt cluster-scoped webhooks, Services/EndpointSlices, hoặc policy chứa wildcard. Cần review toàn bộ rules/selectors.

---

## 12. `objectSelector`: chọn theo labels của đối tượng

Ví dụ:

```yaml
objectSelector:
  matchLabels:
    platform.example.com/injected: "true"
```

Khác namespaceSelector, `objectSelector` xét labels của **object** mà webhook xử lý. Với update/delete, Kubernetes có thể match nếu **oldObject hoặc newObject** có label phù hợp, nhằm tránh bỏ qua sự kiện chỉ vì đối tượng đang bỏ label.

### 12.1. Object labels khác namespace labels

```text
Namespace team-a:
  admission-policy.example.com/enabled=true

Pod web-a:
  platform.example.com/injected=true

Pod web-b:
  không có label đó
```

Webhook có cả:

```yaml
namespaceSelector:
  matchLabels:
    admission-policy.example.com/enabled: "true"
objectSelector:
  matchLabels:
    platform.example.com/injected: "true"
```

thì Pod `web-a` có thể match, Pod `web-b` có thể bị skip.

### 12.2. Tại sao không dùng objectSelector làm security boundary duy nhất?

Nếu người tạo Pod được tùy ý thêm/xóa labels, họ có thể:

```yaml
metadata:
  labels:
    platform.example.com/injected: "false"
```

hoặc không đưa label vào ngay từ lúc CREATE.

Kết quả: webhook vốn được cấu hình `objectSelector` để chỉ bắt các object có label opt-in có thể **không thấy request** cần bảo vệ.

Vì vậy:

- `objectSelector` rất hữu ích cho canary, opt-in mutation/injection.
- Với quy tắc bảo mật **bắt buộc cho mọi workload**, không để người dùng tự loại request khỏi policy chỉ bằng sửa label.
- Có thể kết hợp matchConditions theo namespace/SA/metadata bất biến và admission khác bảo vệ label.
- Review việc **old/new object matching** trên UPDATE để không có lỗ hổng khi một update xóa label.

### 12.3. Một tình huống UPDATE dễ gây nhầm

Pod cũ:

```yaml
metadata:
  labels:
    policy.example.com/validate: "true"
```

Request update muốn đổi thành:

```yaml
metadata:
  labels:
    policy.example.com/validate: "false"
```

Không nên suy webhook chắc chắn bị skip chỉ vì newObject không match. Quy tắc webhook objectSelector xét old/new phù hợp, nên update loại label có thể vẫn được gọi.

Nhưng một object **được CREATE ngay từ đầu không có label** có thể không được webhook chặn — đó là rủi ro lớn khi dùng objectSelector opt-in cho security enforcement.

### 12.4. Không phù hợp khi object thiếu metadata.labels

Không phải mọi admission request có đầy đủ object với labels; `DELETE` và một số subresources có representation khác. Nếu policy dùng label selector, hiểu behavior của API server theo object/oldObject và xem có cần rule/filter khác.

### 12.5. Selector rỗng và selector không match

```yaml
objectSelector: {}
```

và:

```yaml
objectSelector:
  matchLabels:
    key-that-no-one-has: "true"
```

không có nghĩa giống nhau. Selector rỗng thường match mọi objects phù hợp với rule, còn selector yêu cầu một key chưa có sẽ không match.

Tương tự với namespaceSelector. Khi config bị GitOps ghi đè selector thành `{}` do template render sai, blast radius có thể tăng đáng kể.

---

## 13. `matchPolicy`: `Exact` và `Equivalent`

Một webhook có:

```yaml
matchPolicy: Exact
```

chỉ match requests đúng API group/version/resource mà rules khai báo, theo semantics của `Exact`.

Với:

```yaml
matchPolicy: Equivalent
```

API server có thể xem các phiên bản API của cùng resource tương đương theo định nghĩa Kubernetes, convert đối tượng sang version webhook đã đăng ký khi phù hợp.

### 13.1. Ví dụ khái niệm

Giả sử một resource có hai served API versions:

```text
example.io/v1
example.io/v2
```

Webhook khai báo:

```yaml
apiGroups: ["example.io"]
apiVersions: ["v1"]
resources: ["widgets"]
```

Nếu các versions thực sự equivalent theo Kubernetes API registration/conversion:

- `Exact`: request `example.io/v2` có thể không match.
- `Equivalent`: request `example.io/v2` có thể được xem là equivalent và API server gửi object ở version phù hợp webhook.

**Không tự cho rằng mọi versions thuộc cùng group đều equivalent**; phải xem API server's resource conversion support.

### 13.2. Cần xử lý `requestKind` khác `kind`

Khi conversion xảy ra:

```text
client requested: v2 widget
webhook sees converted: v1 widget
```

`AdmissionReview.request.kind` và `request.requestKind` có thể khác nhau. Webhook nên parse version của object thực nhận, đồng thời dùng original request metadata khi cần audit.

### 13.3. Vì sao `Equivalent` thường hữu ích?

Khi các API versions thay đổi, policy có thể tiếp tục bảo vệ những phiên bản tương đương thay vì vô tình bỏ lọt API write thông qua version khác.

Nhưng conversion có cost/semantics riêng. Test các served versions trong staging và tránh logic dựa vào fields đã thay tên/meaning giữa versions.

### 13.4. API version đã bị loại bỏ

Khi một API version không còn served, việc khai báo version cũ trong rule không phải lúc nào cũng đảm bảo webhook được gọi với requests version mới. `Equivalent` hoạt động theo rules/API registration thực tế và khả năng convert.

Update webhook rules/servers kịp thời khi nâng Kubernetes versions, không dựa vĩnh viễn vào deprecated APIs.

---

## 14. `matchConditions`: lọc request bằng CEL

Các Kubernetes versions phù hợp hỗ trợ `webhooks[].matchConditions`, dùng **Common Expression Language (CEL)** để quyết định có gọi webhook hay không. Tính năng này được Kubernetes chuẩn hóa ở các versions mới; cần kiểm compatibility server trước khi dùng trong cluster cũ.

Ví dụ:

```yaml
matchConditions:
  - name: only-create
    expression: "request.operation == 'CREATE'"
  - name: only-training-namespace
    expression: "request.namespace == 'admission-lab'"
```

Những expressions này là **điều kiện phải thỏa**, không tạo quyền RBAC.

### 14.1. Thứ tự logic tổng quát

Một request được webhook xét thông qua:

```text
Rules group/version/resource/operation/scope
        +
NamespaceSelector (khi áp dụng)
        +
ObjectSelector (khi áp dụng)
        +
MatchConditions CEL (nếu có)
        ↓
Webhook có được gọi?
```

Đừng suy mỗi điều kiện chạy chính xác theo thứ tự text này trong implementation; đây là mô hình logic phù hợp để kiểm tra phạm vi.

### 14.2. `matchConditions` có thể kiểm operation/namespace

Ví dụ:

```yaml
matchConditions:
  - name: skip-system-namespace
    expression: "request.namespace != 'kube-system'"
```

Câu này không phải phương án bảo vệ toàn cluster khi webhook có rules bao phủ **cluster-scoped resources** và `request.namespace` không có giá trị như namespaced request.

Với policies quan trọng, **ưu tiên rules/scope/namespaceSelector rõ ràng** rồi dùng CEL cho điều kiện bổ sung.

### 14.3. Tránh null/error khi kiểm object labels

Ví dụ dễ lỗi trên DELETE hoặc object không có labels:

```yaml
matchConditions:
  - name: naive
    expression: "object.metadata.labels['protected'] == 'true'"
```

Nếu `object` null hoặc key không tồn tại, evaluation có thể lỗi. Với rule chỉ `CREATE pods`, và khi cần xem label, dùng điều kiện có kiểm `has`/`in` và short-circuit phù hợp schema:

```yaml
matchConditions:
  - name: selected-label
    expression: >
      has(object.metadata.labels) &&
      'policy.example.com/managed' in object.metadata.labels &&
      object.metadata.labels['policy.example.com/managed'] == 'true'
```

Một lần nữa, label do creator tự kiểm soát **không đủ bảo vệ quy tắc bắt buộc**. CEL code ở đây chỉ minh họa lọc có điều kiện.

### 14.4. `matchConditions` trả false, true hoặc error

Semantics quan trọng:

- Nếu **ít nhất một condition** trả **false**, webhook được skip.
- Nếu **không có false** và có **error**, `failurePolicy` có thể quyết định việc fail/ignore.
- Nếu **tất cả true**, webhook được gọi khi các filters khác match.

Không cố dùng CEL expression ném lỗi để loại request; error handling có thể biến chính policy thành lỗi API writes.

### 14.5. `matchConditions` không phải nơi để gọi HTTP/network

CEL chạy trong API server theo biểu thức cho phép, không phải shell/python tùy ý. Không thể mong biểu thức fetch registry metadata, truy cập database hay đọc Secret ở namespace khác.

Nếu validation cần external context, có thể cần webhook hoặc **ValidatingAdmissionPolicy** với parameter resources được hỗ trợ, nhưng phải cân nhắc availability/security và trust model.

### 14.6. `matchConditions` vs `ValidatingAdmissionPolicy`

Cùng sử dụng CEL ở các bối cảnh nhưng **khác vai trò**:

| Thành phần | CEL dùng làm gì? |
| --- | --- |
| Webhook `matchConditions` | Quyết định **có gọi webhook không** |
| ValidatingAdmissionPolicy validation expressions | Đánh giá **có chấp nhận object không**, không cần external HTTP webhook |
| MutatingAdmissionPolicy nếu cluster hỗ trợ | Biến đổi object theo tính năng/phiên bản cụ thể |
| Application CEL riêng | Logic riêng của ứng dụng, không tự nằm trong API server admission |

Một webhook matchCondition `true` không đồng nghĩa object được cho phép; nó chỉ khiến webhook server được gọi.

---

## 15. Cách các filters tương tác: bài toán tập hợp

Giả sử:

```yaml
rules:
  - operations: ["CREATE", "UPDATE"]
    apiGroups: [""]
    apiVersions: ["v1"]
    resources: ["pods"]
    scope: Namespaced

namespaceSelector:
  matchLabels:
    admission-policy.example.com/enabled: "true"

objectSelector:
  matchLabels:
    app: "frontend"

matchConditions:
  - name: no-system-sa
    expression: "request.userInfo.username != 'system:serviceaccount:kube-system:controller'"
```

Một request thường phải đáp ứng **đồng thời**:

1. Pod CREATE/UPDATE thuộc core/v1 namespaced.
2. Namespace có label opt-in.
3. Pod old/new object match `app=frontend`.
4. CEL matchCondition trả true.

### 15.1. Bảng tính các trường hợp

| Request | Rule | Namespace selector | Object selector | CEL | Webhook |
| --- | --- | --- | --- | --- | --- |
| CREATE Pod frontend ở namespace labeled | Có | Có | Có | True | Gọi |
| CREATE Pod backend ở namespace labeled | Có | Có | Không | True | Bỏ qua |
| CREATE Pod frontend ở namespace không labeled | Có | Không | Có | True | Bỏ qua |
| UPDATE Pod frontend ở namespace labeled | Có | Có | Có | True | Gọi |
| DELETE Pod frontend ở namespace labeled | Không | Có | Có thể | True | Bỏ qua |
| CREATE Deployment frontend ở namespace labeled | Không | Có | Có | True | Bỏ qua |
| CREATE Pod frontend bởi system SA bị CEL skip | Có | Có | Có | False | Bỏ qua |

### 15.2. Đừng để hai điều kiện bảo mật mâu thuẫn

Nếu policy bắt buộc yêu cầu mọi Pods mới có label `app`, nhưng webhook dùng:

```yaml
objectSelector:
  matchExpressions:
    - key: app
      operator: Exists
```

thì Pods **không có label `app`** bị skip ngay từ đầu. Webhook không thể từ chối những Pods mà nó không bao giờ thấy.

Cách phù hợp hơn cho yêu cầu **bắt buộc** là:

- Namespace opt-in từ cluster/admin.
- Rules `CREATE pods` không có objectSelector dựa trên label bắt buộc.
- Trong code validating webhook, nếu thiếu `app` → `allowed=false`.
- Hoặc dùng ValidatingAdmissionPolicy đúng scope để áp cùng quy tắc.

### 15.3. Negative scope tests quan trọng như positive tests

Không chỉ kiểm "Pod đúng policy được tạo thành công", mà còn kiểm:

- Pod sai policy ở target namespace **bị deny**.
- Pod sai policy ở namespace **ngoài scope** không bị policy này deny.
- UPDATE theo version/subresource khác có được/không được bắt như dự kiến.
- DELETE/Pod rollback có còn khả thi khi webhook server lỗi.
- Namespace của webhook Service có bị chính webhook bắt không.
- Các controller tạo Pods có đi qua policy như thiết kế không.

Một webhook không thể được xem là an toàn chỉ từ một lần `kubectl apply --dry-run=server` thành công.

---

## 16. `failurePolicy`: sự khác biệt giữa denial và lỗi gọi webhook

`failurePolicy` thường có hai giá trị:

```yaml
failurePolicy: Fail
```

hoặc:

```yaml
failurePolicy: Ignore
```

### 16.1. Fail: lỗi gọi webhook có thể chặn request

Nếu API server không thể gọi webhook, timeout hoặc xử lý response hợp lệ theo protocol:

```text
Webhook unavailable → request bị từ chối theo failurePolicy Fail
```

Ưu điểm: tránh bypass policy khi validation service chết.

Nhược điểm: webhook trở thành dependency cho API writes matching scope, có thể tạo **outage lớn** nếu Service/TLS/CA sai hoặc code server bị crash.

### 16.2. Ignore: lỗi gọi webhook có thể được bỏ qua

Nếu API server gọi không thành công:

```text
Webhook unavailable → API server có thể tiếp tục request
                       (qua các checks khác)
```

Ưu điểm: ít gây gián đoạn khả dụng hơn cho những chức năng không critical.

Nhược điểm: request có thể được chấp nhận **mà policy webhook chưa validate**, nên không thích hợp làm enforcement duy nhất cho kiểm soát bảo mật bắt buộc.

### 16.3. `allowed=false` không bị `Ignore` bỏ qua

| Tình huống | `failurePolicy: Fail` | `failurePolicy: Ignore` |
| --- | --- | --- |
| Webhook trả `allowed: true` hợp lệ | Cho qua webhook này | Cho qua webhook này |
| Webhook trả `allowed: false` hợp lệ | Deny | Deny |
| TLS x509 error | Deny request | Có thể bỏ qua webhook, tiếp tục |
| Connection refused/no endpoint | Deny request | Có thể bỏ qua webhook, tiếp tục |
| Timeout | Deny request | Có thể bỏ qua webhook, tiếp tục |
| Malformed/không parse được AdmissionReview response | Xử lý như call error/deny theo semantics | Có thể bỏ qua tùy error class/API semantics |
| MatchConditions false | Không gọi webhook | Không gọi webhook |

Không nhìn riêng một `failurePolicy` mà kết luận system "fail-open" hay "fail-closed" hoàn toàn. Các webhook khác, built-in admission, RBAC và validation của Kubernetes vẫn có hiệu lực.

### 16.4. Chọn theo threat model

**Validating policy bảo vệ privilege/Secret use:** Thường cần fail-closed, nhưng phải có HA, scope hẹp, plan phục hồi, metrics và exemptions được phê duyệt để không ngăn khôi phục control plane.

**Mutating webhook bổ sung annotation/sidecar không critical:** Có thể chọn `Ignore` khi availability quan trọng hơn tính đầy đủ mutation, song cần chấp nhận workload chạy thiếu injection và có detect/repair plan.

**Webhooks xử lý payment/security critical:** Không tự chọn `Ignore` chỉ vì dễ triển khai. Đồng thời không chọn `Fail` trên `resources: ["*"]` mà chưa chứng minh được HA/recovery.

### 16.5. Hãy kiểm giá trị live

Không suy `failurePolicy` từ chart values có trong Git khi mutating admission/operator có thể thay config. Đọc:

```bash
kubectl get validatingwebhookconfigurations \
  require-lab-label.example.com -o yaml
```

theo quyền được cấp và so với source of truth.

---

## 17. `timeoutSeconds` và thiết kế latency

Webhook registration cho phép đặt timeout (thường **1–30 giây**, nếu schema/version hỗ trợ; default thường là 10 giây khi không chỉ định).

```yaml
timeoutSeconds: 3
```

không bảo đảm request hoàn tất trong 3 giây; nó chỉ giới hạn thời gian chờ webhook cho một invocation theo behavior implementation.

### 17.1. Vì sao 30 giây là quá dài với policy thường xuyên?

Một controller có thể tạo hàng trăm Pods/Deployments trong một đợt rollout. Nếu mỗi request phải chờ một webhook đang bị nghẽn, các controller queues và API latency tăng rõ.

Một số validating webhooks có thể được gọi theo cách song song; mutating webhooks có thể có các vòng xử lý/reinvocation. Không cộng cơ học `N * timeoutSeconds` rồi coi đó là **cam kết** latency, nhưng nhiều slow webhooks có thể làm p99 API write latency xấu đi.

### 17.2. Không gọi external database mỗi request nếu không cần

Một policy server truy vấn registry/database/cloud API cho mọi Pod CREATE:

```text
API create Pod
  → webhook HTTPS
  → external database TLS
  → network timeout
  → Admission timeout
```

tạo dependency chain dài và khó điều tra. Tốt hơn:

- Rule đơn giản chạy local/in-memory.
- Cache dữ liệu chính sách có TTL/staleness policy.
- Dùng ValidatingAdmissionPolicy cho các checks CEL phù hợp.
- External dependency calls có timeout ngắn/circuit breaker.
- Limit concurrency, backpressure và có metric cache misses.
- Không thực hiện side effects business workflows trong admission request.

### 17.3. Trả response kịp thời và nhất quán

Một webhook nên:

- Parse request với giới hạn body size phù hợp.
- Validate schema/version.
- Hoàn thành policy check nhanh.
- Không blocking vì network calls không quan trọng.
- Trả HTTP status/AdmissionReview đúng protocol.
- Có request timeouts, graceful shutdown.
- Chạy nhiều replicas nếu là production critical.
- Expose metrics latency, request total, errors và denials **không lộ raw objects/Secrets**.

### 17.4. Khi timeout là lỗi policy hay hệ thống?

Nếu webhook trả `allowed=false` sau 20 ms, đó là **policy denial**, không phải timeout.

Nếu API server log:

```text
context deadline exceeded
```

đó là dấu hiệu webhook call hoặc network dependency vượt timeout, không phải bằng chứng object thiếu label.

Phải phân biệt hai nhóm để remediation đúng: sửa object/policy vs sửa webhook connectivity/latency.

---

## 18. `sideEffects`, dry-run và idempotency

`sideEffects` trong webhook config mô tả webhook có side effects ngoài trạng thái của object API hay không.

Các giá trị thường dùng trong admissionregistration v1:

```yaml
sideEffects: None
```

hoặc:

```yaml
sideEffects: NoneOnDryRun
```

### 18.1. `None`

Cam kết webhook **không gây side effects** ở external systems khi xử lý admission. Rất phù hợp cho validations và mutations chỉ tạo patch.

Ví dụ:

```text
Validate Pod label → trả allowed/deny
```

Không nên ghi database transaction "create account" khi request chỉ đang dry-run hoặc chưa qua các admission checks khác.

### 18.2. `NoneOnDryRun`

Cam kết webhook xử lý dry-run mà không có side effects. Nếu webhook có side effect trong normal request, phải tự đảm bảo dryRun mode không làm chúng xảy ra và hiểu concurrency/error conditions.

Nhiều webhook security policies **không cần side effects**; chọn `None` khi đúng sự thật.

### 18.3. API server có thể gọi webhook nhiều lần

Không đặt business side effects như:

```text
on AdmissionReview CREATE Pod:
  tạo tài khoản external
  trừ tiền cloud
  gửi email
```

trừ khi có kiến trúc reconciliation/idempotency phức tạp và được review. Request có thể bị deny ở bước sau, được retry, hoặc webhook được gọi lại; side effect có thể còn dù Pod chưa được tạo.

Các tác vụ lifecycle/phụ trợ nên do **Kubernetes controller** reconcile desired state thay vì biến admission webhook thành transaction coordinator.

### 18.4. Server-side dry-run không chạy workload

```bash
kubectl apply --dry-run=server -f pod.yaml
```

giúp gọi một phần authorization/admission/validation như API server triển khai, nhưng không:

- Tạo Pod thực để kubelet chạy.
- Pull image hoặc chạy init container.
- Kiểm kubelet volume mounts thật.
- Chứng minh webhook server HA dưới tải.
- Chứng minh tác dụng của runtime/NetworkPolicy.

Nếu dry-run bị từ chối vì webhook khai báo sideEffects không tương thích, phải sửa webhook contract/behavior, không tắt dry-run kiểm thử.

### 18.5. `reinvocationPolicy` và non-idempotent mutation

Một mutating webhook thêm sidecar không kiểm tên đã tồn tại có thể thêm hai sidecars khi được gọi lại. Khi `IfNeeded`, code phải detect:

```text
Sidecar đã tồn tại? → không thêm lần nữa
```

và không patch lại fields đã đúng. Tránh các patches sinh timestamp/random annotation mỗi lần admission, gây output không ổn định hoặc conflicts.

---

## 19. Lab A — Quan sát webhooks hiện hữu, không thay cluster

> **Mục tiêu:** Biết những admission webhooks nào đang được đăng ký, chúng gọi Service/URL nào, bắt resource/operation nào, dùng TLS trust thế nào và có thể ảnh hưởng request ra sao. Các lệnh ở đây **chỉ đọc**. Không export private key/Secret; không sửa webhook configuration trên production.

### 19.1. Xác nhận context và quyền

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info

kubectl auth can-i list validatingwebhookconfigurations.admissionregistration.k8s.io
kubectl auth can-i list mutatingwebhookconfigurations.admissionregistration.k8s.io
```

Nếu không có quyền `list/get` các cluster-scoped resources, không xin cluster-admin để làm bài. Hãy nhờ platform owner cung cấp **bản cấu hình đã ẩn metadata nhạy cảm** hoặc làm Lab B trên cluster cá nhân cô lập.

### 19.2. Liệt kê tên và số entry

```bash
kubectl get validatingwebhookconfigurations

kubectl get mutatingwebhookconfigurations
```

Tên có thể do cert-manager, service mesh, Pod Security add-ons, policy engines hoặc controllers khác sở hữu; không nhận diện chức năng chỉ từ tên mà thiếu labels/owner/docs.

### 19.3. Đọc một configuration cụ thể

```bash
kubectl get validatingwebhookconfiguration \
  WEBHOOK_CONFIGURATION_NAME -o yaml
```

Thay placeholder bằng tên thật **sau khi đã được phép xem**.

Checklist đọc:

```text
metadata.name
webhooks[].name
webhooks[].clientConfig.service.name/namespace/path/port
webhooks[].clientConfig.url
webhooks[].clientConfig.caBundle
webhooks[].admissionReviewVersions
webhooks[].rules[].operations/apiGroups/apiVersions/resources/scope
webhooks[].namespaceSelector
webhooks[].objectSelector
webhooks[].matchConditions
webhooks[].matchPolicy
webhooks[].failurePolicy
webhooks[].sideEffects
webhooks[].timeoutSeconds
```

Không cần giải mã CA private key; `caBundle` là dữ liệu public trust nhưng có thể chứa metadata của PKI nội bộ. Tránh paste toàn bộ config nội bộ lên kênh công khai.

### 19.4. Xác định Service/Endpoints khi có quyền namespace

Ví dụ webhook config trỏ tới:

```text
Service: policy-webhook.policy-system.svc
Port: 443
Path: /validate
```

Kiểm:

```bash
kubectl -n policy-system get service policy-webhook

kubectl -n policy-system get endpointslices \
  -l kubernetes.io/service-name=policy-webhook

kubectl -n policy-system get pods -o wide
```

Nếu không có quyền xem namespace đó, nhờ platform owner xác minh. Không dùng Pod privileged để nhìn network nội bộ.

### 19.5. Tạo bảng inventory

| Trường | Mẫu giá trị | Ý nghĩa khi lỗi |
| --- | --- | --- |
| Webhook name | `validate-image.example.com` | Nhận diện policy và owner |
| Configuration kind | Validating | Deny/allow, không mutate |
| Service | `policy-webhook.policy-system.svc:443` | TLS/network destination |
| API path | `/validate` | Route vào handler |
| Scope | `CREATE pods` | Requests nào có nguy cơ bị ảnh hưởng |
| NamespaceSelector | Opt-in label | Namespace nào là target |
| ObjectSelector | Rỗng | Có thể bao phủ mọi matching objects |
| MatchConditions | CEL operations/namespace | Logic bổ sung và error mode |
| FailurePolicy | `Fail` | Unavailable có thể block API writes |
| Timeout | `3` giây | Bound của invocation |
| CA bundle | CA certificate | API server phải tin serving chain |
| Owner/rollout | Platform team | Liên hệ người khôi phục |

### 19.6. Cách đọc khi thấy nhiều webhooks cùng bắt một resource

Ví dụ:

```text
Pod CREATE in team-a
  ↳ mutator sidecar.example.com
  ↳ mutator metadata.example.com
  ↳ validator image.example.com
  ↳ validator security.example.com
```

Không có "một webhook duy nhất" quyết định kết quả. Một webhook cho qua nhưng webhook khác deny thì request vẫn không được chấp nhận.

Đánh giá tổng thể phải xét mutation outputs và tất cả validators, cùng RBAC/admission built-ins.

---

## 20. Lab B — Thiết kế sandbox cô lập trước khi triển khai webhook

> **Phạm vi bắt buộc:** Chỉ dùng **cluster Kubernetes thử nghiệm độc lập** (ví dụ cluster `kind` riêng mà bạn sở hữu), không phải production hay cluster dùng chung. Lab B tạo **cluster-scoped `ValidatingWebhookConfiguration`**, do đó cần quyền và sự đồng ý của platform owner ngay cả khi chỉ match một namespace. Nếu không có cluster cô lập hoặc quyền phù hợp, **dừng sau Lab A** và chỉ đọc manifest như tài liệu.

### 20.1. Mục tiêu của Lab B

1. Tạo hai namespaces: `admission-webhook-system` để chạy webhook và `admission-target-lab` để thử policy.
2. Tạo CA tự ký **chỉ cho lab** và một TLS serving certificate có SAN `policy-webhook.admission-webhook-system.svc`.
3. Mount cert/key vào webhook Pod qua Secret.
4. Webhook nhận `AdmissionReview` và kiểm Pod mới phải có label `training.example.com/approved: "true"`.
5. Tạo Service ClusterIP port 443 → Pod 8443.
6. Đăng ký ValidatingWebhookConfiguration **chỉ match Pod CREATE tại namespace được label opt-in**.
7. Kiểm server-side dry-run của một Pod hợp lệ và một Pod thiếu label.
8. Xem logs/Events/latency và cleanup theo thứ tự không gây tự-block.

### 20.2. Không làm gì trong lab?

- Không cài ingress, LoadBalancer, hostNetwork hoặc NodePort.
- Không tạo privileged Pod hoặc hostPath.
- Không gắn ClusterRole/ClusterRoleBinding cho webhook Pod; webhook không cần gọi Kubernetes API.
- Không mount token ServiceAccount mặc định vào webhook Pod.
- Không dùng Secrets production hoặc chứng chỉ CA thật.
- Không patch system webhook configurations.
- Không gỡ/pause admission webhooks do platform khác quản lý.
- Không sửa `kube-system`, `default` namespace hay Kubernetes API server flags.

### 20.3. Hai namespaces tách biệt

File `lab-namespaces.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: admission-webhook-system
  labels:
    pod-security.kubernetes.io/enforce: restricted
---
apiVersion: v1
kind: Namespace
metadata:
  name: admission-target-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    admission-policy.example.com/enabled: "true"
```

Namespace chạy webhook **không** có label `admission-policy.example.com/enabled=true`, để webhook không chặn deployment/repair của chính nó theo scope ở ví dụ.

Trên cluster cô lập:

```bash
kubectl config current-context

kubectl apply --dry-run=server -f lab-namespaces.yaml

kubectl apply -f lab-namespaces.yaml

kubectl get namespace admission-webhook-system --show-labels

kubectl get namespace admission-target-lab --show-labels
```

Nếu cluster có security policy chặt hơn ví dụ, không override. Điều chỉnh lab cho phù hợp hoặc dừng.

### 20.4. Vì sao namespaceSelector chưa phải mọi biện pháp an toàn?

Cấu hình cluster-scoped vẫn có khả năng gây lỗi nếu:

- Bạn nhầm namespace label.
- Webhook rule có wildcard resources.
- Template render selector thành `{}`.
- Webhook version matching khác dự kiến.
- Namespace khác vô tình mang cùng label.
- Có script tự động label nhiều namespaces.

Vì thế trước khi apply, phải review file manifest live/rendered cùng platform owner và test với namespace đúng.

---

## 21. Lab B — Tạo CA và TLS serving certificate cho Service

> Các lệnh bên dưới được người học chạy **trên máy thực hành của họ**, trong một thư mục tạm dành cho **cluster sandbox**, không phải trong repository học liệu của worker. Chúng tạo private keys thật nhưng chỉ có giá trị cho **lab PKI**. Phải bảo vệ và xóa an toàn theo quy trình sau lab. **Không dùng CA tự ký lab làm root CA production.**

### 21.1. Yêu cầu công cụ

- Shell kiểu Bash trên Linux/macOS hoặc một môi trường tương đương.
- `openssl` phiên bản hỗ trợ tạo RSA keys, CSR, X.509 extensions.
- `kubectl` trỏ đúng cluster cô lập.
- Quyền tạo Secrets trong `admission-webhook-system`.
- Có khả năng lưu file private keys với permissions giới hạn trên workstation.

### 21.2. Tạo thư mục làm việc riêng

```bash
mkdir -p ./admission-webhook-lab-pki
cd ./admission-webhook-lab-pki

umask 077
```

`umask 077` hạn chế quyền của files mới tạo theo khả năng filesystem. Không chạy các lệnh này trong thư mục source code có Git tự động sync/push.

### 21.3. Tạo lab CA

```bash
openssl req -x509 -newkey rsa:2048 -nodes \
  -sha256 -days 7 \
  -keyout ca.key -out ca.crt \
  -subj "/CN=admission-webhook-lab-ca" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

Đây là một **lab self-signed CA** có thời hạn ngắn. Trong production, dùng CA/PKI do platform quản lý (cert-manager, managed webhook cert provisioning hoặc enterprise PKI) với key rotation và audit phù hợp.

### 21.4. Tạo serving key và CSR

```bash
openssl req -newkey rsa:2048 -nodes \
  -keyout tls.key -out tls.csr \
  -subj "/CN=policy-webhook.admission-webhook-system.svc"
```

CN chỉ là một phần certificate subject; hiện đại phải có **SAN** phù hợp. Không dựa vào CN khi certificate không có SAN.

### 21.5. Tạo SAN extensions

File `server.ext`:

```ini
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:policy-webhook.admission-webhook-system.svc,DNS:policy-webhook.admission-webhook-system.svc.cluster.local
```

Dòng `svc.cluster.local` chỉ minh họa domain phổ biến trong `kind`. Thành phần quan trọng theo Service reference là `policy-webhook.admission-webhook-system.svc`. Nếu cluster có DNS domain khác hoặc serving name khác, cấu hình phải khớp API server connectivity.

### 21.6. Ký serving certificate

```bash
openssl x509 -req -in tls.csr \
  -CA ca.crt -CAkey ca.key -CAcreateserial \
  -out tls.crt -days 7 -sha256 \
  -extfile server.ext
```

Server certificate `tls.crt` được ký bởi `ca.crt` và private key `ca.key`. **Không** upload `ca.key` vào cluster cho webhook server; Pod chỉ cần `tls.crt` và `tls.key`.

### 21.7. Kiểm tra chain và SAN

```bash
openssl verify -CAfile ca.crt tls.crt

openssl x509 -in tls.crt -noout \
  -subject -issuer -dates -ext subjectAltName
```

Kỳ vọng:

```text
tls.crt: OK
DNS:policy-webhook.admission-webhook-system.svc
```

Lệnh này kiểm signature chain và các trường hiển thị. Không chứng minh kube-apiserver sẽ truy cập được Service; network và endpoint readiness vẫn cần kiểm riêng.

### 21.8. Tạo TLS Secret trong namespace server

Trên cluster sandbox:

```bash
kubectl -n admission-webhook-system create secret tls \
  policy-webhook-tls \
  --cert=tls.crt \
  --key=tls.key
```

Chỉ tạo Secret khi nó chưa có; nếu đã tồn tại vì lab trước, không overwrite Secret không rõ owner. Dữ liệu Secret là private key thật của **lab**, nên không xuất:

```bash
# KHÔNG sử dụng để chia sẻ/log:
kubectl -n admission-webhook-system get secret policy-webhook-tls -o yaml
```

### 21.9. Tại sao không có `ca.crt` trong TLS Secret?

Webhook server phục vụ certificate/private key. API server tin certificate bằng `clientConfig.caBundle`. CA certificate công khai có thể được phân phối riêng, nhưng **không cần mount CA private key vào Pod**.

Với cert-manager/cainjector, việc inject CA bundle phải theo controller ownership, và webhook cert/key có thể được tự động renew. Không mix một CA mới vào Secret trong khi `caBundle` vẫn là CA cũ.

---

## 22. Lab B — Webhook HTTPS server mẫu bằng Python

> Đây là **mã mẫu chỉ chạy trong cluster cô lập**. Nó minh họa AdmissionReview protocol và kiểm một Pod label, không được thiết kế như production webhook với đầy đủ telemetry, concurrency limits, key reload, request authentication, DoS protection hay release process. Không expose service ra ngoài cluster.

### 22.1. ConfigMap chứa server code

File `lab-webhook-code.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: policy-webhook-code
  namespace: admission-webhook-system
data:
  server.py: |
    import json
    import ssl
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path != "/validate":
                self.send_error(404)
                return

            try:
                size = int(self.headers.get("Content-Length", "0"))
                if size <= 0 or size > 1024 * 1024:
                    self.send_error(413)
                    return

                review = json.loads(self.rfile.read(size))
                if (review.get("apiVersion") != "admission.k8s.io/v1"
                        or review.get("kind") != "AdmissionReview"):
                    self.send_error(400)
                    return

                request = review["request"]
                uid = request["uid"]
                operation = request["operation"]
                obj = request.get("object") or {}
                metadata = obj.get("metadata") or {}
                labels = metadata.get("labels") or {}

                allowed = (
                    operation == "CREATE"
                    and labels.get("training.example.com/approved") == "true"
                )

                result = {
                    "apiVersion": "admission.k8s.io/v1",
                    "kind": "AdmissionReview",
                    "response": {
                        "uid": uid,
                        "allowed": allowed
                    }
                }
                if not allowed:
                    result["response"]["status"] = {
                        "code": 403,
                        "message": (
                            "Lab policy: Pod must have "
                            "training.example.com/approved=true"
                        )
                    }

                data = json.dumps(result).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except (KeyError, TypeError, ValueError, json.JSONDecodeError):
                self.send_error(400)

        def log_message(self, fmt, *args):
            # Avoid logging AdmissionReview object or bearer data.
            return

    server = ThreadingHTTPServer(("0.0.0.0", 8443), Handler)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(
        certfile="/serving-cert/tls.crt",
        keyfile="/serving-cert/tls.key"
    )
    server.socket = tls.wrap_socket(server.socket, server_side=True)
    server.serve_forever()
```

**Quan trọng:** `json.JSONDecodeError` là một subclass của `ValueError`; đưa cả hai vào tuple là dư nhưng không làm thay logic. Server cố ý không log `AdmissionReview` body hoặc raw headers. Nó chỉ dành cho luyện protocol và scope.

### 22.2. Webhook server không cần Kubernetes API client

Mã chỉ:

1. Nhận HTTPS `POST /validate`.
2. Parse AdmissionReview.
3. Kiểm `CREATE` Pod có label `training.example.com/approved=true`.
4. Trả AdmissionReview response cùng request UID.

Nó không cần gọi Kubernetes API nên nên dùng:

```yaml
automountServiceAccountToken: false
```

và không RoleBinding cấp quyền đọc Secrets/Pods.

### 22.3. Hạn chế an toàn của ví dụ

- Không xác thực nguồn HTTP client bằng mTLS; dựa vào mạng sandbox và Service isolation. **Không dùng làm public webhook endpoint**.
- Không có metric counters/prometheus, structured error logs hoặc distributed tracing.
- Không đọc request `kind/resource` sâu; `rules` trên kube-apiserver mới là scope đầu tiên. Production server nên validate `kind/resource/operation` cẩn thận để chống direct HTTP spoofed requests.
- Không có per-IP rate limits và không có robust body stream parser.
- Không có cert hot-reload: cần restart Pod khi Secret key/cert đổi.
- Không có request deadline cancellation ở handler.
- Không có HTTP/2 tuning hoặc graceful shutdown.
- Chỉ là một rule label đơn giản, không thay thế Pod Security hoặc RBAC.

### 22.4. Nếu dùng webhook server khác

Go/Kubernetes `admission.Decoder`, controller-runtime webhook server hoặc những policy engines có thể hỗ trợ protocol, TLS, metrics và release lifecycle tốt hơn. Không tự chọn Python server này cho production vì nó "ít dòng code".

---

## 23. Lab B — Deployment, Service và policy registration

### 23.1. Deployment/Service

File `lab-webhook-runtime.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: policy-webhook
  namespace: admission-webhook-system
  labels:
    app: policy-webhook
spec:
  replicas: 2
  selector:
    matchLabels:
      app: policy-webhook
  template:
    metadata:
      labels:
        app: policy-webhook
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 2000
        fsGroup: 2000
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: webhook
          image: python:3.12-alpine
          command: ["python", "-B", "/app/server.py"]
          env:
            - name: PYTHONDONTWRITEBYTECODE
              value: "1"
          ports:
            - name: https
              containerPort: 8443
          readinessProbe:
            tcpSocket:
              port: https
            initialDelaySeconds: 2
            periodSeconds: 5
          livenessProbe:
            tcpSocket:
              port: https
            initialDelaySeconds: 5
            periodSeconds: 10
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
            limits:
              cpu: "150m"
              memory: "96Mi"
          volumeMounts:
            - name: code
              mountPath: /app
              readOnly: true
            - name: serving-cert
              mountPath: /serving-cert
              readOnly: true
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: code
          configMap:
            name: policy-webhook-code
        - name: serving-cert
          secret:
            secretName: policy-webhook-tls
            defaultMode: 0440
---
apiVersion: v1
kind: Service
metadata:
  name: policy-webhook
  namespace: admission-webhook-system
spec:
  type: ClusterIP
  selector:
    app: policy-webhook
  ports:
    - name: https
      port: 443
      targetPort: https
```

### 23.2. Những điểm cần hiểu

- Hai replicas phục vụ availability tốt hơn một replica, nhưng **không bảo đảm HA** nếu cùng node/failure domain hoặc cả hai dùng cert lỗi.
- `serviceAccountToken` mặc định bị tắt; app không gọi Kubernetes API.
- TLS private key nằm trong Secret volume dưới `/serving-cert`.
- `fsGroup` hỗ trợ group read cho Secret theo khả năng volume plugin/OS; nếu gặp `Permission denied`, không tự chạy privileged.
- `readOnlyRootFilesystem` khiến app không ghi tùy tiện vào image filesystem.
- Liveness/readiness TCP chỉ chứng minh port nhận kết nối, **không chứng minh TLS cert hợp lệ hoặc admission handler hoạt động**.
- Nếu Python image bị admission chính sách registry cấm, dùng một image được phê duyệt với script tương đương, không sửa cluster-wide admission policy.

### 23.3. Apply server workload **trước** khi đăng ký webhook

```bash
kubectl apply --dry-run=server -f lab-webhook-code.yaml
kubectl apply --dry-run=server -f lab-webhook-runtime.yaml

kubectl apply -f lab-webhook-code.yaml
kubectl apply -f lab-webhook-runtime.yaml

kubectl -n admission-webhook-system rollout status \
  deployment/policy-webhook --timeout=180s

kubectl -n admission-webhook-system get pods -l app=policy-webhook -o wide

kubectl -n admission-webhook-system get service policy-webhook

kubectl -n admission-webhook-system get endpointslices \
  -l kubernetes.io/service-name=policy-webhook
```

**Không đăng ký fail-closed validating webhook khi Service chưa Ready**. Nếu bạn không có permission thấy endpoints, nhờ platform owner xác nhận, đừng bỏ bước.

### 23.4. Policy configuration template

File `lab-validatingwebhook-template.yaml`:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingWebhookConfiguration
metadata:
  name: validate-pod-label.admission.example.com
webhooks:
  - name: validate-pod-label.admission.example.com
    admissionReviewVersions: ["v1"]
    sideEffects: None
    timeoutSeconds: 3
    failurePolicy: Fail
    matchPolicy: Equivalent
    clientConfig:
      service:
        name: policy-webhook
        namespace: admission-webhook-system
        path: /validate
        port: 443
      caBundle: REPLACE_CA_BUNDLE_BASE64
    rules:
      - operations: ["CREATE"]
        apiGroups: [""]
        apiVersions: ["v1"]
        resources: ["pods"]
        scope: Namespaced
    namespaceSelector:
      matchLabels:
        admission-policy.example.com/enabled: "true"
```

**Không apply nguyên văn** với placeholder `REPLACE_CA_BUNDLE_BASE64`.

### 23.5. Vì sao lab dùng `failurePolicy: Fail`?

Chúng ta muốn chứng minh một invalid Pod **không được tạo** nếu webhook không sẵn sàng. Nhưng phạm vi đã được giới hạn chỉ tới Pod CREATE tại namespace `admission-target-lab` (và namespaces khác có cùng opt-in label trong **cluster sandbox**).

Nếu webhook server lỗi, API CREATE Pod matching sẽ bị chặn. Đây là chủ đích test fail-closed; vì vậy không triển khai manifest này lên cluster dùng chung.

### 23.6. Thay placeholder CA bằng Bash

Từ thư mục có `ca.crt` và template:

```bash
CA_BUNDLE="$(base64 < ca.crt | tr -d '\r\n')"

sed "s|REPLACE_CA_BUNDLE_BASE64|${CA_BUNDLE}|g" \
  lab-validatingwebhook-template.yaml \
  | kubectl apply --dry-run=server -f -
```

Chỉ khi dry-run pass, Service có endpoints và context **là cluster sandbox**:

```bash
sed "s|REPLACE_CA_BUNDLE_BASE64|${CA_BUNDLE}|g" \
  lab-validatingwebhook-template.yaml \
  | kubectl apply -f -
```

`ca.crt` là **public CA cert** nhưng output có thể tiết lộ internal PKI metadata. Không đưa private key/token vào command line; `CA_BUNDLE` chỉ chứa public CA PEM đã base64.

### 23.7. Xác minh registration

```bash
kubectl get validatingwebhookconfiguration \
  validate-pod-label.admission.example.com

kubectl get validatingwebhookconfiguration \
  validate-pod-label.admission.example.com -o yaml
```

Kiểm đúng:

```text
rules = only CREATE core/v1 pods, scope Namespaced
namespaceSelector = admission-policy.example.com/enabled=true
clientConfig.service = policy-webhook.admission-webhook-system:443
clientConfig.service.path = /validate
caBundle = CA đã ký tls.crt
failurePolicy = Fail
timeoutSeconds = 3
```

Nếu thấy selector/rules bị render sai, **gỡ hoặc sửa trong cluster sandbox trước khi test**. Không mở rộng phạm vi để "đảm bảo webhook chạy".

### 23.8. Vì sao registration cần quyền cluster-level?

`ValidatingWebhookConfiguration` là cluster-scoped resource. Người có quyền sửa nó có thể thay cách xử lý **rất nhiều API writes**, nên đây là quyền nhạy cảm như thay admission policy, không phù hợp cấp cho app ServiceAccount.

Production deployment pipeline nên tách app rollout khỏi platform webhook registration với approval/audit.

---

## 24. Lab B — Positive và negative tests bằng server-side dry-run

### 24.1. Pod hợp lệ

File `lab-pod-valid.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-valid
  namespace: admission-target-lab
  labels:
    training.example.com/approved: "true"
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo lab-ok"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

### 24.2. Pod không có label cần thiết

File `lab-pod-invalid.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-invalid
  namespace: admission-target-lab
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo should-not-run"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

### 24.3. Kiểm trước khi gửi admission requests

```bash
kubectl config current-context

kubectl -n admission-webhook-system get deployment policy-webhook

kubectl -n admission-webhook-system get endpointslices \
  -l kubernetes.io/service-name=policy-webhook

kubectl get validatingwebhookconfiguration \
  validate-pod-label.admission.example.com
```

Nếu Pods webhook chưa Ready, không làm bài fail-closed ngoài cluster sandbox. Khắc phục TLS/network trước.

### 24.4. Positive test

```bash
kubectl apply --dry-run=server -f lab-pod-valid.yaml
```

Kỳ vọng server-side dry-run được chấp nhận (có thể kèm warning của admission khác), nhưng **không tạo Pod thật**.

### 24.5. Negative test

```bash
kubectl apply --dry-run=server -f lab-pod-invalid.yaml
```

Kỳ vọng lỗi admission với thông báo kiểu:

```text
Lab policy: Pod must have training.example.com/approved=true
```

Lỗi này xuất phát từ `AdmissionReview.response.allowed=false`, chứng minh webhook đã được gọi và policy có effect trong namespace target.

Nếu invalid Pod vẫn pass:

- Kiểm `namespaceSelector`/labels của Namespace.
- Kiểm `rules` có match Pod CREATE không.
- Kiểm Service/CA/TLS/handler trả gì.
- Kiểm `failurePolicy`: nếu `Ignore` và call lỗi, object có thể pass.
- Kiểm đã đăng ký đúng webhook configuration trong cluster context chưa.
- Kiểm request có thuộc target namespace đúng không.

### 24.6. Test namespace ngoài scope

Tạo một **Pod lab giả** trong `admission-webhook-system` hoặc namespace sandbox riêng **không có** opt-in label, rồi thử server-side dry-run.

Webhook `validate-pod-label.admission.example.com` **không nên được gọi** đối với Pod đó, theo namespaceSelector. Admission built-ins/Pod Security khác vẫn có thể từ chối Pod vì lý do riêng.

Không coi "Pod ngoài scope được dry-run thành công" là đủ bằng chứng webhook chắc chắn không bị gọi; để chắc chắn cần quan sát webhook invocations hoặc metrics/audit phù hợp, vì webhook khác có thể hoạt động.

### 24.7. Apply Pod hợp lệ nếu muốn thấy Pod Running/Succeeded

Chỉ trên **cluster cô lập**:

```bash
kubectl apply -f lab-pod-valid.yaml

kubectl -n admission-target-lab get pod admission-valid -o wide

kubectl -n admission-target-lab logs admission-valid -c app
```

Kỳ vọng container in `lab-ok` rồi Pod chuyển `Succeeded`. Không bắt buộc phải chạy Pod thật để học validation; server dry-run là đủ để kiểm policy trong nhiều tình huống.

### 24.8. Không chạy một Pod xấu bằng cách gỡ labels của Namespace

Nếu mục tiêu là chứng minh validation, không cần cố bypass webhook để tạo invalid Pod thật. Chỉ cần negative dry-run bị từ chối và có được AdmissionReview denial message.

Khi cần test policy bypass trong staging, phải có security owner, test scope và rollback plan.

---

## 25. Lab B — Chẩn đoán chứng chỉ, endpoints và failurePolicy

### 25.1. Xem Serving certificate metadata (không lộ private key)

Từ máy lab có `tls.crt`:

```bash
openssl x509 -in tls.crt -noout \
  -subject -issuer -dates -ext subjectAltName

openssl verify -CAfile ca.crt tls.crt
```

Nếu có lỗi, không tự thay TLS cert trong production. Trong sandbox có thể tạo lại lab PKI, cập nhật Secret/`caBundle` **theo đúng thứ tự** để không tạo giai đoạn trust bị lệch.

### 25.2. Xác minh CA bundle đã được đăng ký

Trong shell Bash có quyền đọc ValidatingWebhookConfiguration:

```bash
kubectl get validatingwebhookconfiguration \
  validate-pod-label.admission.example.com \
  -o jsonpath='{.webhooks[0].clientConfig.caBundle}' \
| base64 -d \
| openssl x509 -noout -subject -issuer -fingerprint -sha256
```

Lệnh chỉ in **metadata/fingerprint của public CA certificate**, không in private key.

So với local `ca.crt`:

```bash
openssl x509 -in ca.crt -noout -subject -issuer -fingerprint -sha256
```

Nếu fingerprints khác, bundle/serving chain có thể không đồng bộ. Nhưng fingerprint khớp **chưa** chứng minh SAN đúng hoặc API server có network reachability.

### 25.3. Xem Endpoints và labels

```bash
kubectl -n admission-webhook-system get service policy-webhook -o yaml

kubectl -n admission-webhook-system get endpointslices \
  -l kubernetes.io/service-name=policy-webhook -o wide

kubectl -n admission-webhook-system get pods \
  -l app=policy-webhook -o wide

kubectl -n admission-webhook-system describe deployment policy-webhook
```

Nếu Service endpoints trống, kiểm Pod Readiness/probes/selector. Không tăng timeout để sửa một Service không có endpoint.

### 25.4. Chẩn đoán x509

Các lỗi phổ biến:

| Lỗi | Nguồn có thể | Cách kiểm |
| --- | --- | --- |
| `certificate signed by unknown authority` | `caBundle` sai/thiếu, CA mới chưa inject | So certificate chain/fingerprint |
| `certificate is valid for X, not Y` | SAN thiếu Service DNS/API server expected name | `openssl x509 -ext subjectAltName` |
| `certificate has expired` | Serving cert/CA hết hạn | `-dates`, cert-manager status |
| `tls: private key does not match public key` | Secret cert/key bị trộn | Check signing key/cert matching theo PKI procedure |
| `remote error: tls: handshake failure` | Cipher/protocol/client auth config | TLS/server logs và cluster compatibility |
| `EOF` hoặc connection reset | Server crash / protocol mismatch | Pod logs, Service port/targetPort, runtime |
| `no endpoints available for service` | Pod NotReady/selector sai | Endpointslices/Pods/Deployment |
| `dial tcp: connect: connection refused` | Endpoint không listen TLS port | Service/targetPort/process listener |
| `context deadline exceeded` | Network/timeout/slow handler | API/webhook latency, firewall, DNS |

### 25.5. Kiểm đường mạng từ kube-apiserver

Một Pod có thể truy cập Service nhưng **kube-apiserver** chưa chắc truy cập được trong managed control plane. Nếu Service/Endpoints/TLS đều đúng mà calls vẫn timeout:

- Kiểm provider firewall/security groups/control-plane egress.
- Kiểm CNI/NetworkPolicy semantics ở Service destination.
- Kiểm routing từ control plane tới worker/pod CIDRs/Service network theo provider docs.
- Kiểm cloud-managed control plane constraints cho webhook port.
- Không bật hostNetwork hoặc mở API webhook ra Internet để né policy mà chưa có approval.

### 25.6. Không chủ động làm ngừng webhook production để test Fail

Việc `kubectl scale deployment/policy-webhook --replicas=0` hoặc thay TLS Secret thật có thể chặn các API writes khi `failurePolicy: Fail`. Trong bài, **không thực hiện outage injection**; chỉ phân tích lý thuyết và negative/positive dry-run khi Service healthy.

Nếu muốn kiểm fail-open/fail-closed trong môi trường staging có runbook, cần game day riêng và đảm bảo blast radius chặt.

### 25.7. Tại sao status của Pods webhook không đủ?

Pod Ready chỉ cho biết kubelet readiness policy pass. Những lỗi sau có thể vẫn xảy ra:

- CA bundle sai.
- Server cert SAN sai.
- AdmissionReview API version không tương thích.
- TLS listener tồn tại nhưng `/validate` 404.
- JSON serializer trả AdmissionReview malformed.
- Code deny nhầm resource/version.
- API server không route tới Service.
- Handler latency > timeoutSeconds.

Vì vậy cần **end-to-end server-side dry-run** và API server metrics/logs để xác nhận webhook thực được gọi và trả quyết định mong đợi.

---

## 26. Vận hành production: HA, bootstrap và tránh tự chặn phục hồi

### 26.1. Webhook là một phụ thuộc của API write path

Nếu `failurePolicy: Fail`, request matching phải có kết quả validation từ webhook. Vì vậy một webhook outage có thể biến thành:

```text
Deployment rollout muốn tạo Pod mới
  ↓
API server gọi validating webhook
  ↓
Webhook Service không có endpoints
  ↓
Pod CREATE bị từ chối
  ↓
ReplicaSet retries, Deployment rollout đình trệ
```

Hệ quả có thể nghiêm trọng hơn một service thông thường: webhook bị lỗi **có thể ngăn đối tượng cần để khôi phục chính webhook** được tạo nếu phạm vi rules/namespaceSelector bị cấu hình sai.

### 26.2. Tránh self-deadlock

Các biện pháp:

1. Chạy webhook server trong namespace riêng do platform sở hữu.
2. Với rules namespaced, loại namespace của webhook server khỏi target bằng selectors/policy đã review.
3. Không match các loại resource control-plane cần để sửa lỗi trừ khi thật sự có yêu cầu.
4. Không tự bắt request update webhook configuration/Secret/Service/Endpoints nếu không có thiết kế recovery.
5. Đảm bảo `Deployment`, `Service`, `Secret` và CA sẵn **trước** khi đăng ký fail-closed webhook.
6. Có documented emergency disable/rollback path cho **configuration cụ thể**.
7. Kiểm webhook Pod có thể restart/recreate khi policy server đang unavailable.
8. Test negative cases trong staging, kể cả object thiếu fields/DELETE, before enforcing.
9. Ghi owner/on-call của webhook và nơi chứa source of truth.
10. Không giả định namespaceSelector giúp bảo vệ mọi cluster-scoped resource.

### 26.3. Nhiều replicas và failure domains

Đối với webhook production critical, cân nhắc:

- Ít nhất hai healthy replicas tùy scale/SLO.
- Pod anti-affinity hoặc topology spread để tránh tất cả replicas cùng node/zone.
- Readiness kiểm hoạt động thực, không chỉ TCP.
- PodDisruptionBudget với mục tiêu phù hợp và capacity thực tế.
- CPU/memory requests đúng, HPA nếu traffic và startup profile phù hợp.
- Graceful termination/draining để không reset admission connections.
- Monitoring saturation khi Kubernetes tạo nhiều Pods đồng thời.
- Node priority/critical placement chỉ khi được platform phê duyệt.

**Hai replicas không đủ** nếu cả hai dùng cùng certificate sai, cùng container image crash hoặc cùng dependency chết. Phải kiểm shared failure modes.

### 26.4. Readiness nên gần với điều kiện hoạt động thật

Một readiness TCP probe:

```yaml
readinessProbe:
  tcpSocket:
    port: https
```

chỉ chứng minh port mở. Trong production, webhook có thể expose một HTTPS health endpoint trả trạng thái sẵn sàng, nhưng:

- Không dùng response đó thay end-to-end API server TLS validation.
- Readiness nên phản ánh cert/key đã load và handler sẵn.
- Nếu readiness dựa vào API server hoặc external dependency không cần thiết, có nguy cơ vòng phụ thuộc/outage.
- Khi cert rotate, probes và validation tests phải phát hiện CA/SAN mismatch.

### 26.5. Không để webhook thực hiện việc quá nặng

Admission request được gọi đồng bộ trong API path; không phù hợp để:

- Scan image toàn bộ bytes khi mỗi Pod CREATE.
- Provision cloud resources ngay tại request time.
- Gọi database không có latency budget.
- Chạy kiểm thử tích hợp dài nhiều phút.
- Thực hiện migration dữ liệu.
- Gửi thông báo/outbox khiến request nhiều side effects.

Có thể precompute signatures/metadata và cache policy data; dùng CI supply-chain scanning, image admission metadata hoặc controller reconcile cho tác vụ sau khi object được tạo.

### 26.6. API server load và batch operations

Các controllers có thể tạo nhiều objects song song. Webhook cần:

- Worker concurrency có giới hạn và queue/backpressure.
- HTTP server deadlines.
- Tránh thừa requests tới kube-apiserver từ chính webhook.
- Hạn chế memory allocation khi parse AdmissionReview lớn.
- Metrics và logs có sampling/redaction.
- Thử tải phù hợp với burst rollout.
- Client/server version compatibility.

Không mặc định một Python demo server phù hợp với production scale.

---

## 27. Xoay vòng TLS certificate và CA mà không gây outage

### 27.1. Hai kiểu rotation khác nhau

| Kiểu | Điều thay đổi | Cần cập nhật |
| --- | --- | --- |
| **Renew serving cert, giữ CA** | Server cert/key mới do cùng CA ký | Webhook Secret/server reload; `caBundle` có thể giữ |
| **Rotate CA** | CA trust anchor thay | Kế hoạch cập nhật `caBundle` và serving cert chain nhiều bước |

Với cert-manager/operator, controller có thể thực hiện các bước này, nhưng platform team vẫn phải hiểu failure modes và đảm bảo GitOps không ghi đè injected CA bundle.

### 27.2. Renew serving certificate cùng CA

Quy trình:

1. Kiểm CA hiện tại còn hợp lệ và dùng được.
2. Cấp certificate mới có SAN/`serverAuth` đúng, thời hạn hợp lý.
3. Đặt cert/key mới vào Secret được quản lý theo policy.
4. Webhook server reload certificate hoặc rolling restart/redeploy Pods.
5. Xác minh **từng replica** đang phục vụ certificate mới (theo đường kiểm được platform cho phép).
6. Chạy server-side dry-run Pod valid/invalid ở namespace canary.
7. Quan sát x509/timeout/denial rates và theo dõi trong thời gian chuyển đổi.

Không thay cert/key không đồng bộ: một Secret có `tls.crt` mới nhưng `tls.key` cũ sẽ gây TLS startup/handshake failure.

### 27.3. Rotate CA bằng trust overlap

Một trình tự khái niệm an toàn:

```mermaid
sequenceDiagram
    participant P as Platform operator
    participant W as WebhookConfiguration
    participant S as Webhook serving Pods
    participant A as kube-apiserver
    P->>W: Cập nhật caBundle để tin CA cũ + CA mới
    W-->>A: Admissionregistration update propagated
    P->>S: Roll serving cert sang cert do CA mới ký
    S-->>A: TLS now validates against new trusted CA
    P->>A: Canary AdmissionReview / monitor errors
    P->>W: Sau khi mọi replicas dùng CA mới, bỏ CA cũ
```

Chi tiết triển khai có thể khác theo cert-manager, managed platform, API server cache propagation và controller ownership. Tránh gỡ CA cũ **trước** khi các webhook Pods ngừng phục vụ cert do CA cũ ký.

### 27.4. Vì sao không update đồng thời một lần?

Nếu đổi serving cert sang CA mới trong khi API server chỉ tin CA cũ, sẽ có `unknown authority`. Ngược lại, thay `caBundle` chỉ còn CA mới khi Pods vẫn phục vụ cert cũ có thể gây cùng lỗi.

Trust overlap giảm cửa sổ mismatch, nhưng cần biết các replicas được rolling update, key caching và thời gian propagation.

### 27.5. Cảnh báo certificate expiry

Ít nhất theo dõi:

- Serving cert `NotAfter`.
- CA cert expiration.
- Webhook certificate reload state.
- cert-manager Certificate/CertificateRequest conditions nếu dùng.
- `caBundle` mismatch/error counts.
- Lỗi `x509: certificate has expired`.
- Mức độ sẵn sàng endpoints của webhook Service.

Đừng chỉ chờ tới ngày expiry; với `failurePolicy: Fail`, tới thời điểm đó admission có thể ngừng phục vụ requests đúng scope.

### 27.6. CA bundle ownership dưới GitOps

Nếu cert-manager `cainjector` sở hữu `caBundle` mà Helm/GitOps cứ apply placeholder hoặc CA cũ, controller có thể liên tục tranh field.

Cần:

- Chỉ định rõ field owner.
- Dùng annotation injection đúng chuẩn công cụ.
- Kiểm template/rendered config trước rollout.
- Tránh commit private keys.
- Thiết lập drift detection mà không ép revert CA đang được rotate hợp lệ.

### 27.7. Không dùng CA/key production để làm bài lab

CA thực của cluster là tài sản PKI. Mọi ví dụ OpenSSL trong bài chỉ áp dụng sandbox, không được copy private signing keys, kubeconfig admin hoặc webhook serving secrets của production.

---

## 28. Security review của chính webhook server

### 28.1. Webhook có thể nhìn thấy những gì?

`AdmissionReview.request.object` có thể chứa:

- Pod env variables, Secret references, image names.
- ConfigMap/Secret **object data** nếu webhook rules bắt trực tiếp các resources ấy.
- Metadata labels/annotations có thể nhạy cảm.
- User identity (`userInfo`) và operation details.
- Các dữ liệu chuyên ngành/CRD business payloads.

Vì vậy webhook không chỉ là thành phần "kiểm label"; nó có thể trở thành **điểm tập trung dữ liệu nhạy cảm** nếu scope rules rộng.

### 28.2. Không log raw AdmissionReview

Tránh:

```python
# KHÔNG dùng với production requests
print(request_body)
```

hoặc gửi toàn bộ JSON sang tracing vendor không có data protection contract.

Nên log các trường tối thiểu:

```text
policy_name, operation, resource, namespace,
decision, reason_code, duration_ms,
request_uid (theo retention/trace policy)
```

Không log Secret `data`, bearer tokens, private keys hoặc full object bodies.

### 28.3. Protect webhook endpoint

- Dùng TLS đúng server identity.
- Không expose ClusterIP webhook ra public Ingress.
- Tách namespace/nodepool khi cần.
- NetworkPolicy/cluster firewall giới hạn ingress tới nguồn cần thiết, theo CNI/control-plane architecture.
- `automountServiceAccountToken: false` nếu webhook không cần Kubernetes API.
- Nếu cần API, cấp ServiceAccount và RBAC tối thiểu.
- Non-root, read-only rootfs, drop capabilities, seccomp runtime default và resource limits.
- Chỉ image đã approved/signed; scan vulnerabilities.
- Hạn chế quyền get Secrets và exec vào webhook Pod.
- Harden availability và maintain alerting.

### 28.4. Webhook trust boundary hai chiều

**API server xác minh webhook:** Qua server certificate, CA bundle và hostname/SAN.

**Webhook xác minh nguồn request:** Không tự được đảm bảo chỉ vì nó nhận một JSON có `userInfo`. Nếu endpoint bị người ngoài reach, họ có thể gửi AdmissionReview giả.

Cần xác minh control-plane network isolation và các cơ chế client authentication/proxy được platform hỗ trợ; không tự giả định có mTLS client certificates từ kube-apiserver trong mọi deployment.

### 28.5. Tấn công DoS qua admission

Nếu webhook parse rất nhiều dữ liệu hoặc gọi external service chậm theo input, attacker có quyền tạo object có thể:

- Gây webhook CPU/memory exhaustion.
- Tạo nhiều requests khiến API server tốn thời gian chờ.
- Gây retry storms từ controllers.
- Làm fail-closed policy chặn các workloads hợp lệ khác.

Dùng request size limits, timeouts, concurrency limits, input validation, rate limits, resource quotas và capacity planning.

### 28.6. Denial message là một phần giao diện người dùng

Không đưa internal endpoint passwords, certificates, private keys hoặc full application spec vào `status.message`. Một message chỉ cần nêu lỗi policy và cách khắc phục.

Ví dụ:

```text
policy allowed-image-registry:
container "worker" phải dùng image trong registry đã phê duyệt
```

Không nên nêu credential source hay dump object ra response cho user không cần biết.

### 28.7. Đừng dùng webhook như một policy không thể bypass từ cluster admin

Một principal có quyền sửa `ValidatingWebhookConfiguration`, Namespace selectors hoặc admission controllers có thể ảnh hưởng phạm vi enforcement. Webhook không phải security boundary tuyệt đối trước **cluster administrator**.

Bảo vệ quyền update admission policies, audit các thay đổi và có independent controls khi cần, đặc biệt với cluster multi-tenant.

---

## 29. Troubleshooting: phân biệt rule miss, TLS, network và policy denial

### 29.1. Chuỗi kiểm tra có thứ tự

```mermaid
flowchart TD
    START["API create/update bị lỗi hoặc webhook không chạy"] --> RBAC{"Caller có RBAC đúng?"}
    RBAC -->|Không| AUTH["Sửa role/binding theo least privilege"]
    RBAC -->|Có| MATCH{"Rules/selectors/CEL có match?"}
    MATCH -->|Không| FILTER["Kiểm operation/group/version/resource/scope/namespace/object labels"]
    MATCH -->|Có| NET{"Webhook Service có endpoints và apiserver reachability?"}
    NET -->|Không| ENDPOINT["Kiểm Service selector, Pod Ready, CNI, routing, firewall"]
    NET -->|Có| TLS{"TLS trust và SAN đúng?"}
    TLS -->|Không| PKI["Kiểm caBundle, issuer chain, SAN, expiry, cert/key"]
    TLS -->|Có| RESP{"Webhook trả AdmissionReview đúng hạn?"}
    RESP -->|Không| SERVER["Kiểm handler, API version, UID, timeouts, errors"]
    RESP -->|Có| POLICY{"Webhook allowed?"}
    POLICY -->|false| DENY["Policy denial: sửa object/rule có approval"]
    POLICY -->|true| NEXT["Xem admission khác, API validation và controller/runtime"]
```

### 29.2. Bảng triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra đầu tiên |
| --- | --- | --- |
| Pod thiếu label vẫn tạo được | Namespace không match, operation/resource sai, fail-open | `rules`, `namespaceSelector`, `failurePolicy`, lab test |
| Webhook không thấy Deployment UPDATE | Chỉ đăng ký `CREATE pods` | `rules.apiGroups/resources/operations` |
| `namespaceSelector` dường như không lọc Node | Node cluster-scoped, không có namespace | `scope`, rules và selectors đúng loại resource |
| CREATE missing label bị skip | `objectSelector` yêu cầu chính label ấy | Remove unsafe objectSelector, validate trong handler |
| API báo `no endpoints available` | Service selector sai/Pods NotReady | EndpointSlice, Pods, readiness |
| API báo connection refused | Listener/targetPort sai | Service, container logs, listener |
| API báo context deadline exceeded | Network hoặc handler chậm | Timeout, control-plane routing, webhook CPU |
| API báo x509 unknown authority | `caBundle` sai hoặc cert chain khác | Fingerprints, issuer |
| API báo x509 hostname mismatch | SAN không khớp Service host | Certificate SAN |
| API báo cert expired | Cert/CA hết hạn | NotAfter, renewal controller |
| Webhook trả 404 | `clientConfig.service.path` sai | Handler routes, Service path |
| Webhook báo unsupported AdmissionReview | API version mismatch | `admissionReviewVersions`, server serializer |
| Webhook trả malformed response | Thiếu uid/allowed, sai content-type/body | Log safe protocol errors |
| `allowed=false` nhưng `failurePolicy=Ignore` | Denial hợp lệ, không phải call failure | Sửa object/policy, không dựa Ignore |
| Mutating patch gây duplicate sidecar | Không idempotent / reinvocation | Patch logic, `reinvocationPolicy` |
| Update API version mới lọt policy | `matchPolicy: Exact`, rules version cũ | `Equivalent`, API conversion tests |
| CEL matchCondition báo error | Null object/label missing/syntax/version | CEL guards, failurePolicy |
| Server-side dry-run bị từ chối | sideEffects không phù hợp hoặc policy denial | `sideEffects`, AdmissionReview.dryRun |
| Webhook không update khi Secret rotate | Process giữ TLS cert/key cũ | Reload/rollout Pods |
| Một replica hoạt động, replica khác lỗi | Stale cert/ConfigMap/rollout | So serving cert và readiness từng Pod |
| Policy đổi nhưng request dùng rule cũ | Admissionregistration cache/rollout | Kiểm live object, propagation/metrics |
| Webhook khiến namespace hệ thống ngừng tạo Pods | Rules/selectors quá rộng, fail-closed | Emergency scoped rollback theo runbook |
| HPA không scale Pods do webhook | Pod CREATE bị admission denied | ReplicaSet events, webhook denial |
| Admission request pass nhưng Pod vẫn Pending | Scheduler/volume/image errors | Pod Events, scheduler/kubelet |
| `kubectl get pods` không bị webhook bắt | GET không qua admission webhook | Đây là expected behavior |

### 29.3. Lệnh chẩn đoán read-only

```bash
kubectl config current-context

kubectl get validatingwebhookconfigurations

kubectl get mutatingwebhookconfigurations

kubectl get validatingwebhookconfiguration \
  WEBHOOK_CONFIGURATION_NAME -o yaml

kubectl -n WEBHOOK_NAMESPACE get service WEBHOOK_SERVICE -o wide

kubectl -n WEBHOOK_NAMESPACE get endpointslices \
  -l kubernetes.io/service-name=WEBHOOK_SERVICE

kubectl -n WEBHOOK_NAMESPACE get pods -o wide

kubectl -n WEBHOOK_NAMESPACE get events \
  --sort-by=.lastTimestamp
```

Thay placeholders bằng names đã xác thực. Không dùng `kubectl logs` để in raw AdmissionReview request nếu webhook application đang log Secrets; hãy giới hạn/chuyển redaction trước.

### 29.4. Đọc đúng lỗi `Forbidden`

Một create Pod có thể bị từ chối vì:

- RBAC caller không có `create pods`.
- Admission webhook trả `allowed=false`.
- Pod Security restricted từ chối.
- ResourceQuota/LimitRange.
- Built-in API schema/validation.
- Controller tạo Pod không được authz hoặc violation policy.

Hãy đọc **full error message và Events**. Không cố cấp `cluster-admin` khi một validation policy yêu cầu label hoặc registry đúng.

### 29.5. Chẩn đoán webhook không được gọi

Checklist:

```text
[ ] Resource group đúng? "" vs apps vs batch?
[ ] API version match Exact/Equivalent?
[ ] operations có CREATE/UPDATE/DELETE/CONNECT cần thiết?
[ ] resources gồm đúng subresource?
[ ] scope phù hợp Namespaced/Cluster?
[ ] Namespace có labels match namespaceSelector?
[ ] Object old/new có labels match objectSelector?
[ ] CEL matchConditions đều true, không error?
[ ] Webhook configuration live đã được API server nhận?
[ ] Không bị exclude namespace webhook server theo ý định?
```

Nếu vẫn chưa xác định, so request kind/resource/operation từ audit/AdmissionReview **đã redacted** với webhook registration. Không tăng rules thành wildcard toàn cluster để dễ quan sát.

---

## 30. Các tình huống vận hành và lựa chọn đúng

### 30.1. Tình huống A — CA bundle bị lệch sau cert rotation

**Hiện tượng:** Webhook Pods Ready nhưng Deployments trong một namespace không tạo được Pods; API báo unknown authority.

**Nguyên nhân:** Serving cert mới do CA B ký, `caBundle` chỉ chứa CA A.

**Hướng xử lý:** Platform owner xác nhận trust chain, sử dụng CA overlap theo runbook và cập nhật injection/rollout một cách có kiểm soát. Không tắt TLS hoặc đưa unrelated CA vào bundle.

### 30.2. Tình huống B — Webhook service đổi tên

**Hiện tượng:** Helm upgrade rename Service nhưng `clientConfig.service.name` vẫn là tên cũ.

**Nguyên nhân:** API server không tìm endpoint hợp lệ, `failurePolicy: Fail` chặn request.

**Hướng xử lý:** Kiểm rendered manifests, Service/EndpointSlices và API registration. Rollout đổi Service/cert/SAN và registration theo thứ tự có thể kiểm chứng.

### 30.3. Tình huống C — Pod policy không bắt Deployment update

**Hiện tượng:** User sửa Deployment image vi phạm policy, API update pass, rollout Pods bị reject.

**Nguyên nhân:** Webhook chỉ bắt `CREATE pods`; Deployment template UPDATE không match.

**Hướng xử lý:** Validate workload templates trên Deployment/Job/StatefulSet/CronJob khi cần UX fail-fast, đồng thời giữ Pod-level controls.

### 30.4. Tình huống D — ObjectSelector làm bỏ qua đối tượng sai

**Hiện tượng:** Policy bắt Pods có `security.example.com/checked=true`; Pod không có label được create.

**Nguyên nhân:** ObjectSelector là opt-in; Pod thiếu label không được webhook gọi.

**Hướng xử lý:** Bỏ selector dựa trên chính điều cần bắt buộc, hoặc dùng admin-controlled namespaceSelector và validate label trong webhook.

### 30.5. Tình huống E — NamespaceSelector không bảo vệ cluster resource

**Hiện tượng:** Webhook wildcard bắt Node hoặc ClusterRole updates dù dự định chỉ áp namespace `team-a`.

**Nguyên nhân:** `namespaceSelector` không có ý nghĩa namespace với nhiều cluster-scoped resources.

**Hướng xử lý:** Giới hạn `rules.scope: Namespaced`, resource/apiGroups cụ thể và `matchConditions` nếu cần. Không dùng wildcard scope.

### 30.6. Tình huống F — Dry-run chặn vì sideEffects

**Hiện tượng:** `kubectl apply --dry-run=server` thất bại do webhook không khai báo dry-run-safe.

**Nguyên nhân:** `sideEffects` không phù hợp với dry-run hoặc webhook tự tạo side effects.

**Hướng xử lý:** Tách side effects khỏi admission path; sửa implementation và khai báo sideEffects trung thực, không giả `None` khi code vẫn gọi external mutation.

### 30.7. Tình huống G — Validating webhook trả HTTP 403 thay vì AdmissionReview denial

**Hiện tượng:** API server nhận HTTP 403 từ webhook server, client không thấy policy message rõ ràng.

**Nguyên nhân:** Server nhầm HTTP transport status với `AdmissionReview.response.allowed=false`.

**Hướng xử lý:** Server trả HTTP 200 kèm AdmissionReview response UID phù hợp và allowed=false/status khi policy deny; xử lý transport errors riêng.

### 30.8. Tình huống H — Mutation thêm sidecar trùng lặp

**Hiện tượng:** Pod template có hai containers cùng tên hoặc duplicate proxy sidecar sau vài mutators.

**Nguyên nhân:** Mutating logic không idempotent, reinvocation/concurrent mutation conflicts.

**Hướng xử lý:** Detect existing containers, patch chỉ khi cần, kiểm schema và test nhiều webhook orderings. Không dựa vào thứ tự cố định.

### 30.9. Tình huống I — FailurePolicy Ignore giúp rollout nhưng bỏ policy

**Hiện tượng:** Webhook Service unavailable, Pods sai image vẫn được chấp nhận.

**Nguyên nhân:** `failurePolicy: Ignore` bỏ qua **call errors**.

**Hướng xử lý:** Nếu image policy mandatory, cần fail-closed với HA/monitoring và recovery plan, hoặc core/native policy tương đương; không bỏ qua admission availability risks.

### 30.10. Tình huống J — FailurePolicy Fail tạo vòng tự khóa

**Hiện tượng:** Webhook Pods bị mất, controller không tạo replacement Pods vì webhook bắt cả namespace của chính nó.

**Nguyên nhân:** Self-dependency giữa webhook workload và admission match scope.

**Hướng xử lý:** Dùng emergency runbook bởi platform admin để khôi phục config/Service với blast radius tối thiểu; thiết kế loại namespace server và essential recovery resources từ đầu.

### 30.11. Tình huống K — Webhook chậm vì truy vấn cloud API

**Hiện tượng:** HPA scale-out tạo Pods rất chậm, webhook latency p99 gần timeout.

**Nguyên nhân:** Handler phụ thuộc external network/registry call.

**Hướng xử lý:** Cache policies, precompute metadata, giới hạn dependencies và timeout, cân nhắc native ValidatingAdmissionPolicy khi policy đơn giản.

### 30.12. Tình huống L — Client chỉ thấy "Internal error"

**Hiện tượng:** Người dùng không hiểu vì sao admission fail.

**Nguyên nhân:** Malformed AdmissionReview, sai `uid`, response serialization hoặc handler 500.

**Hướng xử lý:** Kiểm protocol và log errors đã redacted, trả `status.message` có action khi deny; không in full object chứa Secrets.

### 30.13. Tình huống M — Certificate có CN đúng nhưng thiếu SAN

**Hiện tượng:** TLS x509 hostname error dù CN là tên Service.

**Nguyên nhân:** Modern TLS hostname verification yêu cầu SAN phù hợp.

**Hướng xử lý:** Cấp serving certificate với DNS SAN `service.namespace.svc`, không dùng CN-only trust assumptions.

### 30.14. Tình huống N — Namespace label đổi ngoài ý muốn

**Hiện tượng:** Một namespace production bất ngờ nằm trong target scope; API writes chậm/denied.

**Nguyên nhân:** Một actor/automation sửa opt-in namespace label.

**Hướng xử lý:** Audit Namespace label changes và bảo vệ quyền update Namespace/PSA labels; revert theo approved scope rollback. Không thay failurePolicy bừa bãi khi nguyên nhân chỉ là namespace selection.

### 30.15. Tình huống O — Webhook endpoint public bị request giả

**Hiện tượng:** Webhook server nhận AdmissionReview JSON từ các clients bên ngoài.

**Nguyên nhân:** Endpoint không có network isolation/source authentication.

**Hướng xử lý:** Private Service, network firewall, phù hợp mTLS/client authentication ở môi trường hỗ trợ, không tin `request.userInfo` do HTTP caller tùy ý gửi.

### 30.16. Tình huống P — CRD version mới không còn được policy bảo vệ

**Hiện tượng:** CRD object CREATE qua v2 không còn bị webhook nhận diện.

**Nguyên nhân:** Rules match `v1` với `Exact`, API group/version changes và thiếu conversion tests.

**Hướng xử lý:** Review served versions, chọn `Equivalent` khi tương đương được API hỗ trợ hoặc thêm versions rõ ràng, test requestKind/kind after conversion.

---

## 31. Bài tập và câu hỏi tự đánh giá

### Bài 1 — Admission ở giai đoạn nào?

**Hỏi:** Admission webhook chạy trước hay sau RBAC?

**Đáp án:** Dynamic admission thường chạy **sau authentication và authorization** ở API write/connect path. Một user bị RBAC từ chối không được webhook "cấp quyền" bằng `allowed: true`.

### Bài 2 — GET có bị validating webhook chặn không?

**Đáp án:** Không đối với GET/LIST/WATCH thông thường. Admission webhooks không phải bộ lọc đọc API cho mọi requests.

### Bài 3 — Mutating khác validating?

**Đáp án:** Mutating có thể trả JSONPatch để thay object; validating cho phép/từ chối. Mutating phase diễn ra trước validating phase trong luồng admission khái quát.

### Bài 4 — UID trong AdmissionReview có phải Pod UID?

**Đáp án:** Không. `request.uid` là correlation ID của admission request; response phải trả cùng `uid`.

### Bài 5 — HTTP 200 và allowed=false?

**Đáp án:** Webhook protocol call thành công, nhưng **policy từ chối** admission; HTTP 200 không đồng nghĩa object được tạo.

### Bài 6 — HTTP 500 và failurePolicy Ignore?

**Đáp án:** API server có thể xem là call failure và bỏ qua webhook khi `Ignore`, nhưng các checks khác vẫn có hiệu lực. Đừng dùng `Ignore` làm security enforcement duy nhất.

### Bài 7 — `failurePolicy: Ignore` có bỏ qua denial hợp lệ không?

**Đáp án:** Không. `allowed=false` là quyết định policy, không phải transport error.

### Bài 8 — Timeout 3 giây có bảo đảm Pod Ready trong 3 giây?

**Đáp án:** Không. Nó giới hạn thời gian chờ webhook call; scheduling/image pull/readiness xảy ra ở các giai đoạn khác.

### Bài 9 — Service port so với targetPort

```yaml
service:
  port: 443
```

và:

```yaml
ports:
  - port: 443
    targetPort: 8443
```

**Đáp án:** API server gọi Service port 443; Service chuyển traffic tới Pod listener 8443 theo dataplane.

### Bài 10 — Certificate SAN nào cần có?

Service là `policy-webhook` ở `admission-webhook-system`.

**Đáp án:** Phải có SAN DNS phù hợp, thường `policy-webhook.admission-webhook-system.svc`; không dùng chỉ CN.

### Bài 11 — `caBundle` chứa gì?

**Đáp án:** Base64-encoded bytes của CA PEM certificate(s) theo API serialization; không chứa private signing key.

### Bài 12 — Có thể dùng kube-root-ca.crt làm mọi webhook CA?

**Đáp án:** Không mặc định; Kubernetes API server CA và webhook serving CA có thể khác.

### Bài 13 — CA đúng mà x509 hostname mismatch?

**Đáp án:** Cert chain được tin nhưng SAN thiếu hostname expected. Cần cấp lại serving cert với SAN đúng.

### Bài 14 — Server Pod Ready nhưng webhook 404?

**Đáp án:** Xem `clientConfig.service.path` và HTTP handler route; port/probes có thể Ready dù API path sai.

### Bài 15 — `rules.operations: ["PATCH"]` hợp lệ không?

**Đáp án:** Không. Admission webhook operations dùng `CREATE`, `UPDATE`, `DELETE`, `CONNECT` hoặc wildcard; patch API thường được admission xem như UPDATE.

### Bài 16 — `apiGroups: [""]` bắt Deployment không?

**Đáp án:** Không. Deployment thuộc group `apps`, version thường `v1`.

### Bài 17 — Policy bắt Pod CREATE có bắt Deployment UPDATE không?

**Đáp án:** Không trực tiếp. Controller có thể tạo Pod mới sau đó, nhưng request Deployment update không match `CREATE pods`.

### Bài 18 — `resources: ["pods"]` có tự bắt `pods/exec` không?

**Đáp án:** Không. Subresource matching phải cấu hình theo API rule semantics; không gộp mặc định.

### Bài 19 — `namespaceSelector` nhìn Pod labels hay namespace labels?

**Đáp án:** Namespace labels đối với namespaced resources.

### Bài 20 — `objectSelector` nhìn namespace labels hay object labels?

**Đáp án:** Object labels; với update/delete, old/new object matching là điểm cần hiểu.

### Bài 21 — Có an toàn khi chỉ validate Pods có `verified=true`?

**Đáp án:** Không nếu Pod creator có thể bỏ label; objectSelector opt-in có thể làm policy bỏ qua Pod cần chặn.

### Bài 22 — namespaceSelector có lọc Node theo namespace không?

**Đáp án:** Node cluster-scoped, không có namespace. Phải thiết kế rules/scope phù hợp, không dùng namespaceSelector để suy Node protection.

### Bài 23 — `matchPolicy: Exact` và `Equivalent` khác gì?

**Đáp án:** Exact match API version/resource đúng rule; Equivalent có thể match/convert equivalent served versions theo Kubernetes semantics.

### Bài 24 — `requestKind` khác `kind` khi nào?

**Đáp án:** Có thể khác khi API server convert một equivalent request version để webhook nhận version nó đăng ký.

### Bài 25 — CEL matchCondition false hay error?

**Đáp án:** False làm skip webhook; khi không có false mà có error, `failurePolicy` ảnh hưởng xử lý; all true khiến webhook được gọi nếu filters khác match.

### Bài 26 — MatchCondition gọi external API được không?

**Đáp án:** Không. CEL không tự thực hiện HTTP/network request tùy ý.

### Bài 27 — `sideEffects: None` nghĩa là gì?

**Đáp án:** Webhook cam kết không tạo side effects ngoài admission state; phù hợp cho pure validation/mutation.

### Bài 28 — `NoneOnDryRun` để làm gì?

**Đáp án:** Webhook có thể có side effects ở requests thường nhưng bảo đảm không có side effects khi dry-run; phải thực hiện đúng contract.

### Bài 29 — Vì sao mutating webhook cần idempotent?

**Đáp án:** Reinvocation/retries và các mutators khác có thể dẫn tới gọi lại; patch không được duplicate sidecars hoặc thay object vô hạn.

### Bài 30 — CA rotate nên đổi bundle hay cert trước?

**Đáp án:** Khi CA thay, thường add CA mới vào trust bundle song song với CA cũ **trước**, rồi chuyển server cert và cuối cùng bỏ CA cũ sau khi đã xác minh mọi replicas.

### Bài 31 — Hai replicas đồng nghĩa webhook HA?

**Đáp án:** Không. Nếu cùng lỗi cert, image, namespace node failure hoặc downstream dependency, cả hai có thể chết. Cần failure-domain spread/monitoring/recovery.

### Bài 32 — Webhook Service có endpoints nhưng API server timeout?

**Đáp án:** Xem đường mạng/control-plane routing/firewall, listener, DNS, TLS handshake và handler latency. Pod-to-Pod curl success chưa chứng minh API server reachability.

### Bài 33 — Vì sao webhook không nên chạy trong namespace bắt buộc bởi chính nó?

**Đáp án:** Nếu fail-closed và server unavailable, Pod replacement/repair trong namespace ấy có thể bị chặn, tạo self-deadlock.

### Bài 34 — TLS certificate Secret đổi mà lỗi vẫn còn?

**Đáp án:** Server có thể chưa reload cert/key; cần controlled rollout/reload và verify certificate từng replica.

### Bài 35 — `kubectl apply --dry-run=server` có chạy container không?

**Đáp án:** Không. Nó đánh giá API/admission nhưng không chạy workload thật.

### Bài 36 — Một policy security critical nên luôn Ignore để tránh outage?

**Đáp án:** Không. `Ignore` có thể bỏ qua enforcement khi webhook call failed. Cần cân nhắc Fail + HA + scope hẹp + recovery path hoặc policy native.

### Bài 37 — Một validating webhook có thể từ chối object sau mutating webhook đã thêm label không?

**Đáp án:** Có. Mutating chỉ thay object; validating vẫn có thể deny theo policy khác.

### Bài 38 — Webhook có thể tin mọi `userInfo` trong JSON nhận từ public Internet?

**Đáp án:** Không. HTTP caller có thể giả AdmissionReview nếu endpoint public; cần bảo vệ network/trust và không expose công khai.

### Bài 39 — `roleRef`/RBAC có được webhook bypass không?

**Đáp án:** Admission webhook không tự bypass RBAC. Nếu caller không được quyền sửa object, admission allow không cấp thêm quyền.

### Bài 40 — Nên xóa Service hay configuration trước khi cleanup sandbox?

**Đáp án:** Gỡ đúng **ValidatingWebhookConfiguration** đã tạo trước, rồi Pods/Service/Secrets/namespaces, tránh fail-closed webhook còn đăng ký trỏ tới Service đã bị xóa.

---

## 32. Checklist review trước khi đưa webhook vào production

### 32.1. Schema và matching

| Mục | Câu hỏi bắt buộc |
| --- | --- |
| Owner | Ai sở hữu webhook code, configuration và PKI? |
| Purpose | Chỉ định policy nào mà built-in/CEL không giải quyết được? |
| Webhook type | Mutating hay validating; có mutation ngoài ý định? |
| Resource | API groups, versions, resources và subresources đúng chưa? |
| Operations | Chỉ CREATE/UPDATE/DELETE/CONNECT thật cần thiết? |
| Scope | `Namespaced` hay `Cluster`, có wildcard vô ý? |
| NamespaceSelector | Labels do admin kiểm soát, scope opt-in/ring rollout? |
| ObjectSelector | Có bị user bypass bằng bỏ label không? |
| MatchConditions | CEL guards/null safety; failurePolicy trên evaluation error? |
| MatchPolicy | Equivalent conversion đã test với served API versions? |
| Review protocol | `admissionReviewVersions`, UID, allowed/status/patch đúng? |
| Idempotency | Mutator reinvocation có sinh patch duplicate không? |
| Admission built-ins | PSA/ResourceQuota/LimitRange/native policies đã đủ chưa? |
| Backward compatibility | CRD/schema/platform versions khi upgrade? |

### 32.2. TLS và network

```text
[ ] Service name/namespace/path/port đúng và có owner rõ
[ ] Service port ↔ Pod targetPort ↔ TLS listener đúng
[ ] Endpointslices phản ánh Pod readiness thực
[ ] kube-apiserver có route/firewall reachability tới webhook
[ ] TLS certificate có DNS SAN đúng expected Service hostname
[ ] Certificate chain ký bởi CA đúng trong caBundle
[ ] Private keys chỉ trong Secret/PKI được bảo vệ; không trong Git
[ ] caBundle injection/field ownership đúng (cert-manager/GitOps)
[ ] Có cert/key reload hoặc controlled restart sau rotation
[ ] CA rotation có overlap và canary verification
[ ] Serving cert/CA expiry có alert trước hạn
[ ] Không public webhook endpoint nếu không có security design
[ ] Không dùng insecure TLS bypass
```

### 32.3. Availability và performance

```text
[ ] failurePolicy có lý do rõ (Fail vs Ignore)
[ ] timeoutSeconds phù hợp với API write latency/SLO
[ ] Có HA replicas và failure-domain spreading
[ ] Readiness thực, graceful termination, PDB nếu phù hợp
[ ] Webhook namespace/recovery resources được exclude đúng
[ ] Không có vòng phụ thuộc với API server/Secret/Endpoints
[ ] External dependencies có timeout/cache/circuit breaker
[ ] Server có concurrency/request size limits
[ ] Có monitoring admission duration/denials/errors
[ ] Load tests đối với burst Pod/Deployment creation
[ ] Có emergency rollback theo exact config/owner
[ ] Có rollout strategy và progressive namespace opt-in
```

### 32.4. Security và dữ liệu

```text
[ ] Chỉ nhận AdmissionReview qua network/trust path được phê duyệt
[ ] Không log raw object, Secret data, bearer tokens hoặc private key
[ ] Handler validate kind/resource/operation phù hợp khi cần
[ ] Input size, JSON parser và unexpected null values được xử lý
[ ] Pod webhook non-root, no privileged/hostPath, drop capabilities
[ ] Webhook ServiceAccount không được RBAC rộng nếu không cần
[ ] Token automount tắt khi server không gọi Kubernetes API
[ ] Có audit thay đổi webhook configurations và namespace labels
[ ] Có security review cho policy bypass cases
[ ] Native authorization/RBAC vẫn được thiết kế riêng
```

### 32.5. Trước khi rollout từng vòng

```text
1. Kiểm context và quyền cluster-scoped registration
2. Khởi tạo TLS/Service/healthy Pods trước
3. Kiểm rendered webhook config, CA, SAN và selectors
4. Dùng canary namespace được platform sở hữu
5. Test Pod valid bằng server-side dry-run
6. Test Pod invalid bằng server-side dry-run (kỳ vọng deny)
7. Test namespace ngoài scope (không bị policy đó chặn)
8. Test API version/UPDATE/DELETE/subresources theo contract
9. Theo dõi availability, latency, errors, audit và Events
10. Mở rộng namespace rings theo change approval
11. Kiểm self-recovery và cleanup/change rollback path
12. Ghi playbook cert rotation và incident response
```

---

## 33. Cleanup Lab B trong cluster sandbox

> **Trình tự là bắt buộc để tránh tự chặn:** Trước tiên xóa đúng webhook configuration đã đăng ký, sau đó mới xóa namespaces và webhook Service. Chỉ thực hiện trên **cluster độc lập bạn sở hữu**; không xóa bất kỳ validating/mutating webhook nào khác.

### 33.1. Xác nhận context

```bash
kubectl config current-context

kubectl get validatingwebhookconfiguration \
  validate-pod-label.admission.example.com

kubectl -n admission-webhook-system get deployment,service,secret,configmap

kubectl -n admission-target-lab get pods
```

Đảm bảo đúng tên/owner. Nếu configuration không có, không chạy delete wildcard.

### 33.2. Gỡ đúng một webhook configuration

```bash
kubectl delete validatingwebhookconfiguration \
  validate-pod-label.admission.example.com \
  --ignore-not-found
```

Vì API server không còn đăng ký webhook đó, nó không tiếp tục gọi Service của lab khi tạo Pod trong namespace target. Đợi registration changes propagate phù hợp nếu đang vận hành nhiều API servers.

### 33.3. Xóa Pod test, sau đó namespaces riêng

Nếu Namespace hoàn toàn thuộc lab và không có tài nguyên của người khác:

```bash
kubectl -n admission-target-lab delete pod admission-valid \
  --ignore-not-found

kubectl delete namespace admission-target-lab

kubectl delete namespace admission-webhook-system
```

Nếu namespace có resources khác cần giữ, **không** xóa namespace. Chỉ xóa exact Service/Deployment/ConfigMap/Secret/Pods mà bạn đã tạo theo resource ownership.

Không xóa certificates hoặc Secrets có tên tương tự thuộc platform policy trong namespace khác.

### 33.4. Xử lý private keys của lab

Các tệp máy thực hành:

```text
ca.key
ca.crt
ca.srl
tls.key
tls.csr
tls.crt
server.ext
```

chỉ dùng cho lab PKI. Không commit chúng vào source repository, không upload vào chat/ticket và không tái sử dụng làm CA production.

Xử lý/xóa tệp theo chính sách dữ liệu của máy và nhóm vận hành. Không chạy shell recursive deletion nhắm vào thư mục không được xác nhận.

### 33.5. Không xem cleanup là production rollback

Trên production:

- Webhook registration có thể do Helm/cert-manager/GitOps/operator quản lý.
- Xóa live configuration có thể bị GitOps tạo lại.
- Xóa webhook fail-closed có thể làm giảm enforcement security.
- Xóa Namespace server có thể ảnh hưởng nhiều controllers.
- Recreate Service/TLS có thể thay admission latency/availability.
- Rollback phải theo change/incident authority, có audit và validate policy coverage sau thay đổi.

Lab cleanup chỉ dành cho resources **do chính bài tạo trong cluster sandbox**.

---

## 34. Tổng kết, bảng nhớ nhanh và tài liệu tham khảo

### 34.1. Bảng tóm tắt

| Thuộc tính | Tác dụng | Lỗi dễ mắc |
| --- | --- | --- |
| `MutatingWebhookConfiguration` | Thay object bằng patch | Patch không idempotent/duplicate |
| `ValidatingWebhookConfiguration` | Allow/deny admission | Fail-closed gây outage nếu webhook chết |
| `AdmissionReview.request.uid` | Correlate request-response | Trả sai UID hoặc không trả |
| `AdmissionReview.response.allowed` | Quyết định policy | Nhầm HTTP 200 với `allowed=true` |
| `clientConfig.service` | Service DNS/port/path | Service selector/endpoints/targetPort sai |
| `clientConfig.caBundle` | Trust CA cho TLS | Chứa CA khác serving cert, ghi đè khi rotate |
| TLS SAN | Xác minh webhook server hostname | CN đúng nhưng SAN thiếu |
| `clientConfig.url` | HTTPS endpoint ngoài Service reference | Reachability/trust path không được kiểm |
| `rules.operations` | CREATE/UPDATE/DELETE/CONNECT | Dùng PATCH hoặc wildcard quá rộng |
| `rules.apiGroups/apiVersions` | API group/version matching | Nhầm core group và apps; bỏ version mới |
| `rules.resources` | Resource/subresource matching | Quên Pods/Deployment là requests khác |
| `rules.scope` | Namespaced hoặc Cluster | Cho wildcard bắt Node/ClusterRole |
| `namespaceSelector` | Namespace labels | Tin rằng nó lọc mọi cluster-scoped resources |
| `objectSelector` | Object labels | User bỏ label để skip policy |
| `matchConditions` | CEL quyết định có gọi webhook | Lỗi null/error và failurePolicy |
| `matchPolicy` | Exact vs Equivalent version matching | API version mới lọt qua |
| `failurePolicy` | Fail/Ignore khi call error | Tưởng Ignore bỏ qua explicit policy denial |
| `timeoutSeconds` | Timeout một invocation | Chờ quá lâu trên request write path |
| `sideEffects` | Cam kết hành vi dry-run | Khai None nhưng code tạo tác động ngoài |
| `reinvocationPolicy` | Có thể gọi lại mutating webhook | Duplicate sidecar/patch |
| Namespace canary | Giới hạn blast radius | Namespace label bị user tự sửa |
| Certificate rotation | Duy trì chain of trust | Bỏ CA cũ trước khi cập nhật toàn replicas |
| Pod Security/RBAC | Các lớp kiểm soát bổ sung | Coi webhook thay mọi security control |

### 34.2. Mô hình quyết định

```mermaid
flowchart TB
    START["Cần áp chính sách cho API writes?"] --> S{"Built-in PSA/Quota/LimitRange hoặc CEL native có đủ?"}
    S -->|Có| NATIVE["Ưu tiên cơ chế native, ít dependency"]
    S -->|Không| T{"Cần mutate hay validate?"}
    T -->|Mutate| M["MutatingWebhookConfiguration + idempotent JSONPatch"]
    T -->|Validate| V["ValidatingWebhookConfiguration + allowed/denied"]
    M --> TLS["TLS: Service, SAN, CA bundle, cert rotation"]
    V --> TLS
    TLS --> SCOPE["Scope: rules + selectors + matchConditions"]
    SCOPE --> FAIL["failurePolicy, timeout, sideEffects, HA/recovery"]
    FAIL --> CANARY["Canary namespace + dry-run positive/negative tests"]
    CANARY --> MONITOR["Monitoring + progressive rollout + rollback"]
```

### 34.3. Sáu nguyên tắc cốt lõi

1. **Admission webhook là một phần của write/connect API path**, không thay RBAC và không tự kiểm mọi GET/LIST/WATCH.
2. **Mutating thay đổi object; validating chấp nhận hoặc từ chối**. Response phải là AdmissionReview hợp lệ, có UID khớp request.
3. **Kube-apiserver là TLS client của webhook Service**: serving cert/key ở Pod phải có SAN đúng, `caBundle` phải chứa CA tin cậy; Service phải có endpoints và control plane phải reachable.
4. **Scope phải explicit** qua `operations/apiGroups/apiVersions/resources/scope`, rồi mới dùng `namespaceSelector`, `objectSelector`, `matchConditions` và `matchPolicy` để tinh chỉnh. Label tự kiểm soát không phải ranh giới security enforcement.
5. **`failurePolicy` quyết định xử lý call errors**, không cho phép bỏ qua `allowed=false`; chọn Fail/Ignore cùng HA, timeout, recovery và threat model.
6. **Không để webhook chặn chính công việc cứu webhook**. Bootstrap server/TLS trước registration, loại namespace/critical resources cần recovery, dùng canary và kiểm end-to-end trước mở rộng.

**Kết luận:** Một admission webhook được thiết kế tốt không chỉ là một hàm `if` cho phép/từ chối object. Nó là một thành phần có quyền ảnh hưởng đến API writes của Kubernetes: cần **TLS identity đúng**, **phạm vi áp dụng chính xác**, **AdmissionReview protocol đúng**, **failure/timeout behavior có chủ đích** và **quy trình vận hành/rollback đủ an toàn**. Chỉ khi kết hợp các yếu tố này với RBAC, Pod Security và observability, webhook mới giúp bảo vệ trạng thái mong muốn của cluster mà không trở thành điểm lỗi lớn hơn chính rủi ro nó cần chặn.

### Tài liệu tham khảo chính thức

- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — Mutating/validating webhooks, matching, selectors, TLS, failure/side effects và best practices.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — Vị trí admission trong Kubernetes API processing.
- [Kubernetes — Admission Webhook Good Practices](https://kubernetes.io/docs/concepts/cluster-administration/admission-webhooks-good-practices/) — Availability, idempotency, latency, loops và security review.
- [Kubernetes — Admissionregistration API Reference](https://kubernetes.io/docs/reference/kubernetes-api/extend-resources/validating-webhook-configuration-v1/) — Schema ValidatingWebhookConfiguration.
- [Kubernetes — MutatingWebhookConfiguration API Reference](https://kubernetes.io/docs/reference/kubernetes-api/extend-resources/mutating-webhook-configuration-v1/) — Schema MutatingWebhookConfiguration.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — CEL native admission policy.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Namespace Pod Security modes.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/restricted pod controls.
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/) — Service, endpoint resolution và network paths.
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — Backend discovery/readiness.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Authorization và quyền sửa webhook configurations.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API request tracing và audit policy.
- [Kubernetes — Certificates](https://kubernetes.io/docs/concepts/cluster-administration/certificates/) — Certificate management fundamentals.
- [cert-manager Documentation](https://cert-manager.io/docs/) — Certificate controllers, renewals và CA injection khi dùng cert-manager.
- [RFC 5280 — X.509 PKI](https://www.rfc-editor.org/rfc/rfc5280) — Certificate chain, identities, constraints.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902) — JSONPatch của mutating admission response.
