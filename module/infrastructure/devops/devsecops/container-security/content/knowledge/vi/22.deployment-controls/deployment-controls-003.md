# Admission controller và vị trí trong luồng tạo tài nguyên

> **Chương:** Kiểm soát triển khai  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY  
> **Phạm vi:** Kubernetes API server, authentication, authorization/RBAC, admission control, built-in admission controllers, Mutating/Validating Admission Webhooks, ValidatingAdmissionPolicy (CEL), Pod Security Admission, workload controllers, CI/CD, policy-as-code và xác minh vận hành.  
> **Nguyên tắc thực hành:** Không thay các webhook/cluster-wide policies đang hoạt động trên production; không cấp quyền cluster-admin để chạy lab; không lấy Secret, ServiceAccount token hoặc credentials làm bằng chứng. Các hostname, certificate, image digest và tên cluster trong ví dụ chỉ mang tính minh họa.

Một lệnh `kubectl apply -f deployment.yaml` không đồng nghĩa Kubernetes lập tức chạy container. Lệnh gửi yêu cầu tới **Kubernetes API server**; yêu cầu phải được xác thực, phân quyền, qua các bước xử lý admission/validation phù hợp và lưu thành tài nguyên trước khi các controllers, scheduler, kubelet tiếp tục công việc. Trong chuỗi đó, **admission controller** là điểm kiểm soát chính sách ở **thời điểm API tiếp nhận thay đổi tài nguyên**: nó có thể đặt giá trị mặc định, bổ sung metadata/cấu hình, cảnh báo hoặc từ chối một yêu cầu không đạt tiêu chuẩn.

Đối với DevSecOps container, hiểu chính xác vị trí admission controller giúp trả lời: “Ai ngăn Pod privileged xuất hiện?”, “Tại sao YAML ban đầu không có sidecar nhưng Pod thực có?”, “Tại sao một Deployment được tạo nhưng Pod con bị từ chối?”, “Webhook lỗi gây gián đoạn những request nào?”, và “Admission có thay image scanning, RBAC hay runtime security được không?”.

**Thông điệp cốt lõi:** Admission control hoạt động trong luồng yêu cầu **API server**, sau những bước xác thực/phân quyền phù hợp và trước khi tài nguyên được lưu. Nó **không** chạy bên trong container, không tự quét tất cả image, không bảo đảm workload đã chạy an toàn và không thay các cơ chế bảo vệ node/runtime.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Vẽ được vị trí admission trong luồng từ client/GitOps đến Kubernetes API server, etcd, controllers, scheduler và kubelet.
2. Phân biệt **authentication** (ai?), **authorization** (được phép làm gì?), **admission** (đối tượng được đề nghị có đáp ứng policy không?) và **runtime enforcement**.
3. Trình bày vai trò của mutating admission, validating admission, schema/object validation và lưu tài nguyên; nhận biết thứ tự cùng những điểm không bảo đảm.
4. Nêu ví dụ controllers tích hợp như `NamespaceLifecycle`, `LimitRanger`, `ResourceQuota` và `PodSecurity`.
5. Hiểu `MutatingWebhookConfiguration`, `ValidatingWebhookConfiguration`, `AdmissionReview` và cấu trúc request/response.
6. Thiết kế lựa chọn `failurePolicy`, `timeoutSeconds`, `sideEffects`, `admissionReviewVersions`, TLS/CA và availability theo mức độ rủi ro.
7. Phân tích `rules`, `matchPolicy`, `namespaceSelector`, `objectSelector`, `matchConditions` và cách scoped policy tránh ảnh hưởng cluster ngoài ý muốn.
8. Hiểu `ValidatingAdmissionPolicy` dùng CEL để validation trong API server, khác với external webhook và policy engine bên thứ ba.
9. Đọc `enforce`/`warn`/`audit` của Pod Security Admission, phân biệt với Pod Security Standards và với policy cho image signature/RBAC.
10. Phân tích các thao tác `CREATE`, `UPDATE`, `DELETE`, `CONNECT`, subresources, dry-run, server-side apply và các request không qua admission.
11. Viết/đọc được manifest mẫu và thử các trường hợp pass/fail bằng **static review** hoặc sandbox dry-run không phá hủy.
12. Xác minh policy ở cả nguồn IaC, manifest sau render, tài nguyên được admission và trạng thái runtime, không công bố compliance chỉ vì một webhook tồn tại.
13. Xây runbook cho outage admission webhook, policy regression, mismatch/mutation conflict, sự cố privilege escalation và rollback an toàn.
14. Đề xuất pipeline DevSecOps kết hợp image scanning, SBOM, chữ ký/provenance, admission, Pod/RBAC/NetworkPolicy và runtime monitoring.

## 1. Bức tranh tổng thể: Kubernetes nhận yêu cầu như thế nào?

### 1.1. Phân biệt ý định, tài nguyên đã lưu và workload thực thi

Xét ba thời điểm:

1. **Ý định** — developer/GitOps có manifest khai báo Deployment/Pod.
2. **Tài nguyên được chấp nhận** — API server đã xử lý yêu cầu, admission/validation đạt và trạng thái mong muốn được lưu trong Kubernetes storage.
3. **Thực thi** — controller tạo/điều chỉnh Pods; scheduler chọn node; kubelet dùng container runtime để tạo container và mount volumes; app thực sự chạy.

Đạt bước (2) không có nghĩa bước (3) thành công. Pod có thể chờ image pull, thiếu quota/node capacity, CSI mount không hoạt động, liveness lỗi hoặc chính sách runtime chặn. Ngược lại, một Deployment object có thể được chấp nhận nhưng các Pod do ReplicaSet tạo về sau **bị admission từ chối**.

### 1.2. Sơ đồ luồng điển hình

```mermaid
flowchart TD
  C["Developer / kubectl / CI / GitOps controller"]
  API["Kubernetes API server"]
  AUTHN["Authentication: ai đang gọi?"]
  AUTHZ["Authorization: được phép thao tác?"]
  MUT["Mutating admission: default/inject/change theo policy"]
  VAL["Validating admission: allow / deny / warn / audit"]
  SCHEMA["Object/schema validation và xử lý lưu"]
  ETCD["Storage backend / etcd"]
  CTRL["Controllers: Deployment / ReplicaSet / StatefulSet"]
  SCHED["Scheduler: gán node cho Pod"]
  NODE["Kubelet + runtime + CNI / CSI"]
  APP["Container workload thực thi"]
  C --> API --> AUTHN --> AUTHZ --> MUT --> VAL --> SCHEMA --> ETCD
  ETCD -->|"watch + reconcile, bất đồng bộ"| CTRL
  CTRL -->|"tạo Pod qua API (quay lại các bước kiểm tra)"| API
  ETCD --> SCHED
  SCHED --> NODE --> APP
```

Sơ đồ là **mô hình học tập**: các thao tác defaulting, conversion, admission, built-in checks và object validation có chi tiết/điểm thực thi phụ thuộc API/resource/version; không suy rằng mọi controller chạy thành một hàm tuyến tính duy nhất. Điều không đổi về bản chất: **mutating admission trước validating admission**, và yêu cầu ghi tài nguyên chỉ được persist nếu các kiểm tra bắt buộc thành công. Workload controllers phản ứng với tài nguyên sau đó theo cơ chế reconciliation bất đồng bộ.

### 1.3. Có hai vòng admission khi tạo Deployment

```mermaid
sequenceDiagram
  participant User as kubectl / GitOps
  participant API as API server
  participant Adm as Admission
  participant Store as Kubernetes storage
  participant Ctrl as Deployment/ReplicaSet controllers
  User->>API: CREATE Deployment
  API->>Adm: Admission cho Deployment
  Adm-->>API: Allow
  API->>Store: Lưu Deployment
  Store-->>Ctrl: Watch/reconcile
  Ctrl->>API: CREATE ReplicaSet và Pods
  API->>Adm: Admission cho ReplicaSet, rồi Pod
  Adm-->>API: Allow / Deny Pod
  API->>Store: Chỉ lưu resources được chấp nhận
```

Một webhook chỉ match resource `pods` **không nhất thiết kiểm tra toàn bộ Pod template khi tạo Deployment**. Deployment có thể được lưu, nhưng khi controller tạo Pods, Pod admission mới từ chối và Deployment hiển thị rollout failure/events. Kiểm tra ở **CI/template-level** giúp fail sớm hơn; Pod-level admission vẫn cần để bảo vệ những Pod tạo trực tiếp hoặc từ controllers khác.

### 1.4. Authentication, authorization và admission trả lời ba câu hỏi

| Giai đoạn | Câu hỏi | Ví dụ | Không giải quyết |
|---|---|---|---|
| Authentication | Client/SA nào đang gọi? | OIDC, TLS client cert, ServiceAccount bearer token | User có được tạo Pod hay không |
| Authorization | Identity có quyền gọi verb/resource/namespace? | RBAC cho phép `create pods` ở `team-a` | Pod requested có `privileged: true` hay không |
| Admission | Yêu cầu **sửa/ghi/kết nối** này có đáp ứng policy? | Reject Pod hostPID, mutate labels, validate resource limits | Container sau start có bị RCE không |
| Object validation/storage | Đối tượng hợp schema/quy tắc và có thể lưu? | Type field đúng, required fields, resourceVersion conflict | Bảo đảm image không có CVE |
| Runtime | Process/node thực thi ra sao? | seccomp, Linux capabilities, cgroup, CNI, CSI, LSM | Tự sửa YAML đã được lưu |

Nếu RBAC trả `Forbidden` trước admission, webhook không được dùng làm “cơ chế cấp thêm quyền”. Admission **không thể cho phép** một request mà authorization đã từ chối.

### 1.5. HTTP response không đồng nghĩa Pod healthy

Ví dụ minh họa:

```text
POST /apis/apps/v1/namespaces/team-a/deployments
  Authentication = OK
  Authorization = ALLOW
  Deployment admission = ALLOW
  Storage = SUCCESS
  => Client nhận success khi tạo Deployment.

Sau đó:
  ReplicaSet tạo Pod với privileged=true
  Pod admission = DENY
  => Deployment object vẫn tồn tại, nhưng chưa có Pod đạt desired replicas.
```

Review phải xem Events, Deployment conditions, ReplicaSet messages và Pod admissions, chứ không chỉ exit code của `kubectl apply`.

## 2. Admission controller là gì và áp dụng ở đâu?

### 2.1. Định nghĩa làm việc

Admission controllers là các thành phần xử lý yêu cầu tới Kubernetes API server **sau authentication/authorization**, trước khi resource changes được lưu. Chúng có thể:

- **Mutate**: gắn defaults, labels/annotations, thay/thêm fields trong giới hạn API và policy.
- **Validate**: chấp nhận hoặc từ chối đối tượng theo chính sách.
- **Warn/Audit**: phát tín hiệu không block trong cơ chế hỗ trợ.
- **Giới hạn môi trường**: quota, namespace lifecycle, security standards, policy về resource.

Chúng không phải CronJob quét YAML sau deploy và không phải agent giám sát syscall trên node.

### 2.2. Admission xử lý các API operations nào?

Admission thường liên quan các API requests có thể thay đổi trạng thái hoặc mở kết nối tới một số subresources:

- `CREATE` — tạo tài nguyên.
- `UPDATE` — sửa/patch/apply tài nguyên đã có.
- `DELETE` — xóa resource theo admission rules hỗ trợ.
- `CONNECT` — một số request tới connect subresources, ví dụ exec/attach/port-forward trong các trường hợp rule phù hợp.

**Các read requests như `GET`, `LIST`, `WATCH` thường không được admission xử lý.** Đó là lý do admission không phải bộ lọc dữ liệu trả về cho người đọc; phải dùng RBAC/authorization và các control khác để hạn chế đọc Secrets hoặc thông tin cluster.

### 2.3. Admission có phải controller chạy vòng lặp?

Không theo nghĩa của Deployment controller. Admission xử lý **một request trong đường đi của API server**; phản hồi allow/deny/mutation trước khi request ghi thành công. Controller reconciliation hoạt động bất đồng bộ, quan sát trạng thái đã lưu và tạo/cập nhật requests mới.

Sự khác biệt giải thích:

- Admission webhook down có thể khiến **CREATE/UPDATE** bị chặn ngay, tùy `failurePolicy`.
- Controller down có thể khiến resource đã lưu nhưng trạng thái thực không được điều chỉnh.
- Runtime alert nhận ra hành vi bất thường **sau khi container chạy**, admission không giám sát từng syscall.

### 2.4. Một chính sách có thể áp ở nhiều tầng

Ví dụ yêu cầu “không cho Pod privileged”:

1. **Source/CI** — linter phát hiện manifest/controller Pod template có `privileged`.
2. **Admission** — chặn Pod cuối cùng đã được mutate nếu không đáp ứng policy.
3. **Runtime/host** — Pod Security, Linux capabilities, seccomp/LSM, node hardening vẫn cần.
4. **Monitoring** — phát hiện namespace có exception, privileged process và drift.

Mỗi tầng phục vụ khác nhau; không cần chọn chỉ một.

### 2.5. Admission không hồi tố lên tài nguyên cũ

Khi policy mới bắt đầu enforce, tài nguyên đã lưu **không tự bị xóa/sửa** chỉ vì vi phạm policy mới. Với update/rollout sau đó, những đối tượng có thể bị kiểm tra lại theo rule. Để xử lý trạng thái cũ, cần inventory/audit và remediation có owner, không dùng một policy admission như cơ chế migrate dữ liệu cũ.

### 2.6. Cảnh báo về đường không đi qua API admission

Không phải mọi thứ trên node đều bắt đầu từ API server:

- **Static Pods** do kubelet đọc manifest trên node có thể chạy **không trải qua admission khi được tạo cục bộ**, dù mirror Pod được hiển thị trên API.
- Thay đổi trực tiếp host/container runtime hoặc storage/backend ngoài Kubernetes API không được webhook Pod admission nhìn thấy.
- Admission không đánh giá syscall, network packet hoặc file được process tạo sau start.
- Một principal có quyền sửa cluster admission configuration có thể thay/bỏ guardrails nếu RBAC/operations không được kiểm soát.

Không dùng admission để thay host hardening, separation of duties, audit hay detection.

## 3. Phân loại: mutating, validating, built-in và dynamic

### 3.1. Mutating admission

**Mutating** admission có thể sửa nội dung resource request, ví dụ:

- Bổ sung label `team` hoặc `cost-center`.
- Thêm sidecar telemetry/mesh khi namespace opt-in.
- Đặt security defaults có kiểm soát.
- Bổ sung `imagePullSecrets` hoặc cấu hình identity injection theo kiến trúc.

Rủi ro mutation:

- Pod spec sau admission khác YAML source.
- Một webhook có thể thêm container, volume, projected token hoặc quyền không mong muốn.
- Hai webhooks cùng sửa một field có thể tạo conflict/non-determinism.
- Thay default ngầm khiến app bị lỗi hoặc tạo đường cấp quyền khác.

Mutation nên **tối thiểu, idempotent, có owner, test trên object đã mutate và có log/audit**.

### 3.2. Validating admission

**Validating** admission có thể:

- Cho phép request khi điều kiện đạt.
- Từ chối với thông báo dễ hiểu khi vi phạm.
- Trong những cơ chế hỗ trợ, cảnh báo/audit khi rollout policy.

Ví dụ:

- Không chấp nhận Pod có `hostNetwork: true` trong namespace restricted.
- Không chấp nhận container privileged hoặc `allowPrivilegeEscalation: true` trong một lớp workload cụ thể.
- Yêu cầu label ownership và resource limits.
- Buộc image từ approved registry hoặc image signature verification bằng controller tích hợp được thiết kế để xác minh thật, không chỉ so string.

Validation thường diễn ra **sau mutations**, nên có thể kiểm tra resource đã được bổ sung sidecar/defaults, dù nhiều rule/source checks vẫn cần để bảo đảm yêu cầu end-to-end.

### 3.3. Built-in admission controllers

Kubernetes API server có nhiều admission controllers tích hợp, tùy distribution/version và cấu hình enable/disable. Một số ví dụ:

| Built-in | Vai trò tiêu biểu | Loại điều khiển |
|---|---|---|
| `NamespaceLifecycle` | Ngăn thao tác không phù hợp khi namespace đang terminating, xử lý tồn tại namespace | Validation/lifecycle |
| `LimitRanger` | Áp defaults và kiểm tra constraints resource requests/limits ở namespace có LimitRange | Mutation + validation |
| `ResourceQuota` | Kiểm tra/quản lý quota sử dụng tài nguyên theo namespace | Validation/quota |
| `ServiceAccount` | Gắn ServiceAccount mặc định và xử lý token/volume admission theo semantics | Mutation + validation |
| `PodSecurity` | Kiểm tra Pod theo Pod Security Standards ở các mode enforce/warn/audit | Validation/warnings/audit |
| `MutatingAdmissionWebhook` | Gọi các dynamic mutating webhooks đã đăng ký | Mutation |
| `ValidatingAdmissionWebhook` | Gọi các dynamic validating webhooks đã đăng ký | Validation |
| `ValidatingAdmissionPolicy` | Thực thi policy CEL trong API server nếu được hỗ trợ/bật | Validation/warnings/audit |

Tên và cấu hình của các controller có thể thay đổi qua Kubernetes releases. Không giả định một cluster đã bật/tắt controller chỉ vì tính năng được tài liệu đề cập; cần đọc cấu hình API server/distribution và xác minh bằng các lệnh/chứng cứ được cấp phép.

### 3.4. Dynamic admission webhooks

Thay vì chạy logic trong API server, webhook là **HTTPS endpoint** của một dịch vụ, thường nằm trong cluster, mà API server gọi thông qua `AdmissionReview`. Webhook được đăng ký bằng:

- `MutatingWebhookConfiguration` cho mutation.
- `ValidatingWebhookConfiguration` cho validation.

API server quyết định có gọi webhook hay không dựa trên operation, resource, namespace/object selectors, scope, match conditions và settings; nó gửi object/review metadata phù hợp để webhook phản hồi allow/deny hoặc JSONPatch (mutating).

Webhook có thể được cung cấp bởi platform team hoặc sản phẩm như policy engine, service mesh injection, secret integration. **Webhook endpoint là thành phần bảo mật cao** vì có thể ảnh hưởng khả năng deploy của nhiều workloads.

### 3.5. ValidatingAdmissionPolicy dùng CEL

`ValidatingAdmissionPolicy` là API native cho việc định nghĩa validation expression bằng **Common Expression Language (CEL)**, được đánh giá ngay tại API server thay vì gọi HTTPS webhook ngoài. Có thể đi cùng `ValidatingAdmissionPolicyBinding` để quyết định nơi áp policy và hành động `Deny`, `Warn` hoặc `Audit` theo phiên bản hỗ trợ.

Nó phù hợp các quy tắc validation **biểu diễn được từ request object/parameters/authorizer context**; không phải lựa chọn thay thế trực tiếp cho tất cả logic cần truy vấn hệ thống external như registry signature verification, image scanning database hoặc hệ thống approvals riêng.

### 3.6. Bảng so sánh cơ chế

| Cơ chế | Chạy ở đâu? | Sửa object? | Từ chối? | Trường hợp phù hợp |
|---|---|---|---|---|
| Built-in mutating admission | API server | Có | Theo logic controller | Defaults, SA handling, LimitRange |
| Mutating webhook | HTTPS service ngoài API server | Có bằng patch | Có | Injection/normalization động |
| Built-in validating admission | API server | Không ở bước validation | Có | Quota, Pod Security |
| Validating webhook | HTTPS service ngoài API server | Không | Có | Policy cần logic/integration bên ngoài |
| ValidatingAdmissionPolicy/CEL | API server | Không | Có/Warn/Audit | Điều kiện object policy gọn, giảm phụ thuộc webhook |
| CI static scanner | Pipeline trước apply | Không ảnh hưởng trực tiếp admission | Chặn pipeline, không tự chặn API | Fail sớm, kiểm tra rendered Pod templates |
| Controller/runtime agent | Sau khi resource lưu/chạy | Có thể reconcile riêng | Không phải admission decision của cùng request | Drift, detection, remediation |

Không gọi một OPA/Gatekeeper/Kyverno deployment “bản thân API server admission built-in” chỉ vì nó đăng ký webhook; đó là giải pháp mở rộng sử dụng cơ chế admission của Kubernetes theo architecture/version của sản phẩm.

## 4. Thứ tự xử lý: defaulting, mutation, validation và persistence

### 4.1. Mô hình sáu bước để debug

| Bước | Điều xảy ra ở mức khái niệm | Nếu thất bại |
|---|---|---|
| 1. Nhận request | API server nhận HTTP request cho resource/verb/subresource | Network/TLS/path/API discovery error |
| 2. Authentication | Xác minh user, ServiceAccount hoặc identity của client | Thường nhận `401 Unauthorized` hoặc cơ chế auth tương ứng |
| 3. Authorization | Kiểm tra quyền của identity bằng RBAC/authorizer | `403 Forbidden`; admission không cấp quyền thay |
| 4. Mutation/defaulting | API machinery/built-in mutating controllers/dynamic webhooks sửa object phù hợp | Request bị từ chối, mutation/patch lỗi, webhook không khả dụng |
| 5. Validation | Validating controllers/webhooks/CEL cùng các validation của API/resource | `Forbidden`/`Invalid`/violation messages, request không được persist |
| 6. Persist/return | API server kiểm tra điều kiện lưu, version/conflict, ghi vào backend; client nhận kết quả | `409 Conflict`, storage/quota/consistency errors, không bảo đảm workload chạy |

Thứ tự chi tiết giữa internal defaulting, conversion, schema/type validation và các admission plugins phụ thuộc Kubernetes API machinery và resource. Cần tránh khẳng định mọi defaulting chỉ xảy ra sau authorization hoặc mọi validation đều nằm trong cùng một “hộp” vật lý. Với security reasoning, bảo đảm quan trọng là **mutating phase trước validating phase của admission**, và không persist một yêu cầu bị validation bắt buộc từ chối.

### 4.2. Không dựa vào thứ tự tuyệt đối của nhiều webhooks

Một cluster có thể có nhiều mutating webhooks:

```text
Input Pod from CI:
  containers: [app]
  annotations: {}

Mutation A: add labels
Mutation B: add sidecar with volume
Mutation C: set securityContext defaults

Validation:
  PodSecurity / CEL / webhooks inspect resulting Pod
```

Không thiết kế để webhook B bắt buộc chạy “thứ hai” dựa trên tên hoặc thứ tự trong YAML. Kubernetes dynamic mutation, ordering/reinvocation và registration có đặc điểm không thích hợp làm hợp đồng thứ tự tuyệt đối. Mỗi webhook nên idempotent, chỉ sửa trường nó sở hữu và **kiểm tra object state**, không kiểm tra vị trí trong một chuỗi định trước.

### 4.3. Reinvocation của mutating webhooks

`MutatingWebhookConfiguration` có trường `reinvocationPolicy` như `Never` hoặc `IfNeeded` trên từng webhook. `IfNeeded` cho phép API server gọi lại webhook trong một số trường hợp khi admission mutations khác làm object thay đổi. Không nên:

- Giả định callback luôn đúng một lần.
- Giả định callback sẽ được gọi lại mỗi khi một field bất kỳ thay đổi.
- Ghi external side effects như trừ tiền/phát hành credential ở mỗi lần gọi.
- Tạo JSONPatch không idempotent, ví dụ append một sidecar mới vào mỗi lần re-invoke.
- Dựa vào thứ tự invocation để đánh giá hợp lệ của final Pod.

Khi cần đảm bảo property cuối cùng, dùng **validating admission** để kiểm tra object sau mutation thay vì tin một mutating webhook đã thực thi logic cuối cùng.

### 4.4. “Admission allowed” không phải “kubelet accepted”

Một Pod đã được lưu có thể bị:

- Scheduler chưa tìm được node phù hợp.
- Registry auth/image pull lỗi.
- Container runtime hoặc kubelet áp seccomp/capability constraints khác spec.
- CSI không attach/mount được volume.
- CNI chưa cấp network.
- Resource limits/OOMKilled hoặc app startup failure.
- Node policy, LSM, kernel capability hoặc device permissions chặn.

Admission giúp chặn **cấu hình rủi ro trước khi lưu**, không thay đối chiếu desired-vs-actual runtime.

### 4.5. Admission chỉ kiểm tra request được match

Nếu webhook chỉ match `CREATE pods`, thì:

- Nó không tự kiểm tra thay đổi `UPDATE pods`.
- Nó không kiểm tra `CREATE deployments` hoặc Pod templates ở Deployment.
- Nó có thể không kiểm tra `pods/ephemeralcontainers` nếu rules bỏ qua subresource này.
- Nó không tự đọc tài nguyên cũ và đánh giá lại khi policy thay đổi.

Security rule phải liệt kê đúng **resource kind, API group/version, operation, subresources và namespace scope**. Một string `pods` trong rule không bảo đảm mọi API path phụ thuộc Pod đều được kiểm tra.

## 5. Các built-in admission controls trong triển khai an toàn

### 5.1. `ServiceAccount` và default token

Khi Pod không nêu `serviceAccountName`, admission theo cấu hình chuẩn có thể chọn ServiceAccount `default` trong namespace; cơ chế cũng có thể thêm projected token volume khi auto-mount được bật. Vì vậy, Pod được lưu có thể khác manifest ban đầu:

```text
Source:
  spec:
    containers: [...]

Admitted Pod (minh họa):
  spec:
    serviceAccountName: default
    volumes:
      - name: kube-api-access-<suffix>
        projected: ...
```

Để giảm rủi ro, workload không dùng Kubernetes API nên khai báo `automountServiceAccountToken: false` tại Pod template/ServiceAccount và kiểm tra actual volumes sau admission. **Không** suy rằng mutating webhook thêm projected token thủ công cũng bị chặn bởi field này.

### 5.2. `LimitRanger`: bổ sung/giới hạn requests và limits

Namespace có `LimitRange` có thể đặt mặc định hoặc ràng buộc resource requests/limits. Ví dụ một container trong manifest thiếu `resources.requests` có thể được xử lý theo defaults của namespace (khi có admission plugin/config phù hợp).

```yaml
# CHỈ DÙNG PHÂN TÍCH. Namespace lab thực tế phải có LimitRange trước.
apiVersion: v1
kind: LimitRange
metadata:
  name: lab-container-limits
  namespace: admission-lab
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 50m
        memory: 64Mi
      default:
        cpu: 200m
        memory: 128Mi
```

**Giới hạn:** Không tuyên bố những values này tự áp trong mọi cluster. Nếu một namespace không có LimitRange và controller không được cấu hình/enable như mong đợi, kết quả khác. LimitRange không phải image policy hoặc runtime antivirus.

### 5.3. `ResourceQuota`: kiểm soát tổng tài nguyên namespace

`ResourceQuota` có thể từ chối thêm resources nếu namespace vượt quota. Đây là admission control có tính **khả dụng và tài nguyên**, không trực tiếp kiểm tra image signature hay seccomp.

```yaml
# MẪU ĐỂ REVIEW, KHÔNG APPLY VÀO NAMESPACE DÙNG CHUNG.
apiVersion: v1
kind: ResourceQuota
metadata:
  name: quota-lab
  namespace: admission-lab
spec:
  hard:
    pods: "10"
    requests.cpu: "2"
    requests.memory: 2Gi
    limits.cpu: "4"
    limits.memory: 4Gi
```

Nếu Pod bị từ chối quota, **không** cấp `cluster-admin` hoặc tắt validating webhook để sửa. Cần kiểm tra quota usage/request/limit, owner và capacity plan.

### 5.4. `NamespaceLifecycle`

Khi namespace đang terminating, việc tạo thêm tài nguyên có thể bị chặn nhằm giữ lifecycle nhất quán. Không coi lỗi đó là webhook bị lỗi và không sửa finalizer/namespace state trên production khi chưa có owner.

### 5.5. `PodSecurity` và policy cho Pod

Pod Security Admission (PSA) dùng **Pod Security Standards (PSS)** như `privileged`, `baseline`, `restricted` theo cơ chế namespace modes. Nó tập trung vào đặc quyền Pod, không tự:

- Verify image được ký.
- Quét CVE trong image.
- Kiểm soát tất cả Kubernetes RBAC grants.
- Cấm mọi ServiceAccount token mounts.
- Chứng minh PVC đã mã hóa hoặc có ACL đúng.

Admission riêng cho image signature, registry allowlist, secrets, volume access có thể bổ sung, nhưng cần triển khai/verify và có kế hoạch failure riêng.

### 5.6. Bộ điều khiển có thể tương tác

Một Pod với `requests/limits` thiếu có thể được LimitRanger bổ sung, sau đó ResourceQuota đánh giá usage; PSA xác minh security posture; validating webhook có thể chặn image từ registry không được duyệt. **Không** kết luận pass một control nghĩa toàn pipeline pass. Khi lỗi, đọc response message/audit để xác định control nào quyết định, không thử tắt từng plugin trên production.

## 6. Webhook registration: đối tượng và trường cấu hình

### 6.1. Khi nào cần webhook?

Webhook phù hợp khi policy cần một **service có logic riêng**:

- Mutate workload để thêm sidecar hoặc metadata.
- Validate tài nguyên với rule phức tạp hơn CEL/PodSecurity built-in có thể biểu diễn.
- Liên hệ một trust database hoặc external decision service theo thiết kế (đánh giá latency/availability).
- Tích hợp policy engine như Kyverno/Gatekeeper theo kiến trúc tương ứng.

Không dựng HTTPS webhook mới chỉ để kiểm tra `hostNetwork == false` nếu ValidatingAdmissionPolicy/CEL hoặc Pod Security Admission đã phù hợp. Mỗi webhook là một dependency trong **đường đi critical của API writes**.

### 6.2. Mutating/Validating webhook configurations là cluster-scoped

`MutatingWebhookConfiguration` và `ValidatingWebhookConfiguration` là Kubernetes resources **cluster-scoped**. Chúng đăng ký webhook endpoints và match rules; không tự chứa toàn bộ logic bên server.

Do cluster-scoped nature:

- Tạo/sửa một webhook có thể ảnh hưởng nhiều namespaces, kể cả control-plane add-ons.
- RBAC tạo/sửa webhook configs phải giới hạn cho platform/security operators.
- Cần code review, change approval, staged rollout, monitor latency và rollback.
- Không làm bài lab bằng cách `kubectl apply` trực tiếp một webhook config lên cluster shared/production.

### 6.3. ValidatingWebhookConfiguration minh họa

```yaml
# MẪU MINH HỌA KHÔNG TRIỂN KHAI.
# caBundle PLACEHOLDER và Service không tồn tại; webhook là cluster-scoped.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingWebhookConfiguration
metadata:
  name: validate-pods-lab.example.invalid
webhooks:
  - name: pods.validate.example.invalid
    admissionReviewVersions: ["v1"]
    sideEffects: None
    failurePolicy: Fail
    matchPolicy: Equivalent
    timeoutSeconds: 3
    namespaceSelector:
      matchLabels:
        admission-lab: "enabled"
    rules:
      - operations: ["CREATE", "UPDATE"]
        apiGroups: [""]
        apiVersions: ["v1"]
        resources: ["pods"]
        scope: Namespaced
    clientConfig:
      service:
        name: validating-webhook
        namespace: admission-platform
        path: /validate
        port: 443
      caBundle: "PLACEHOLDER_BASE64_CA"
```

Lưu ý:

1. Webhook server phải thực sự phục vụ HTTPS và xác thực được bằng CA bundle hợp lệ.
2. `admissionReviewVersions` phải tương thích phiên bản Kubernetes/webhook.
3. `sideEffects: None` là cam kết webhook **không tạo side effects**, không chỉ là cách bỏ qua dry-run restrictions.
4. `failurePolicy: Fail` fail closed khi webhook call phù hợp gặp lỗi/timeout; một outage có thể chặn request.
5. `namespaceSelector` cần namespace labels và review scope; user có quyền sửa labels có thể thay phạm vi policy nếu không được kiểm soát.
6. `rules` chỉ match core API group `""`, version `v1`, resource `pods`, operations CREATE/UPDATE, phạm vi namespaced; các requests khác không được bảo vệ bởi ví dụ này.
7. **Không áp dụng:** Endpoint/CA chưa tồn tại, rule match có thể ảnh hưởng cluster shared, và không có recovery design.

### 6.4. MutatingWebhookConfiguration minh họa

```yaml
# MINH HỌA, không triển khai; mutator phải idempotent.
apiVersion: admissionregistration.k8s.io/v1
kind: MutatingWebhookConfiguration
metadata:
  name: mutate-lab-labels.example.invalid
webhooks:
  - name: labels.mutate.example.invalid
    admissionReviewVersions: ["v1"]
    sideEffects: None
    failurePolicy: Fail
    matchPolicy: Equivalent
    timeoutSeconds: 2
    reinvocationPolicy: IfNeeded
    namespaceSelector:
      matchLabels:
        admission-lab: "enabled"
    rules:
      - operations: ["CREATE"]
        apiGroups: [""]
        apiVersions: ["v1"]
        resources: ["pods"]
        scope: Namespaced
    clientConfig:
      service:
        name: mutating-webhook
        namespace: admission-platform
        path: /mutate
        port: 443
      caBundle: "PLACEHOLDER_BASE64_CA"
```

Khi mutation cần thêm label, webhook có thể trả về JSONPatch. Không dùng append/replace thiếu kiểm tra khiến mỗi lần re-invoke lại thêm phần tử hay xóa giá trị hợp lệ. `IfNeeded` cho phép reinvocation trong một số trường hợp, **không bảo đảm vòng lặp cho đến khi đạt trạng thái mong muốn**.

### 6.5. Các trường cần hiểu

| Trường | Ý nghĩa | Sai cấu hình thường gặp |
|---|---|---|
| `name` | FQDN-style unique webhook name trong config | Trùng tên hoặc đặt thiếu ownership |
| `clientConfig.service` | Service/namespace/path/port API server gọi | Service không có endpoint, TLS SAN sai |
| `clientConfig.caBundle` | CA trust cho HTTPS webhook | CA quá hạn/sai cert chain hoặc placeholder |
| `admissionReviewVersions` | Versions webhook hỗ trợ | Không có version API server negotiate được |
| `rules` | Operations/groups/versions/resources/scope | Match quá rộng hoặc bỏ subresources quan trọng |
| `namespaceSelector` | Filter theo namespace labels | Label có thể do tenant chỉnh để bypass |
| `objectSelector` | Filter theo labels của resource/object liên quan | Object label tự chọn có thể tránh kiểm tra |
| `matchPolicy` | `Exact` hoặc `Equivalent` cho API resources | Quên version/subresource equivalence |
| `timeoutSeconds` | Giới hạn thời gian webhook call | Quá dài làm chậm hàng loạt writes |
| `failurePolicy` | `Fail` hoặc `Ignore` khi webhook call lỗi | Fail-open trên policy critical hoặc fail-close không có HA |
| `sideEffects` | Khả năng tương tác với dry-run | Khai `None` nhưng thực hiện side effect |
| `reinvocationPolicy` | Với mutating webhook, có thể được gọi lại | Không idempotent |
| `matchConditions` | Điều kiện lọc bổ sung khi hỗ trợ | Expression sai hoặc bỏ qua operation cần enforce |

### 6.6. Webhook chạy với trust boundary riêng

Webhook server nhận một phần nội dung resource và thông tin request theo AdmissionReview. Nó là thành phần có thể thấy metadata nhạy cảm; tùy loại resource, **object có thể chứa Kubernetes Secret.data hoặc env config nhạy cảm** nếu webhook match rộng. Cần:

- Chỉ match đúng kinds/operations cần.
- Bảo vệ server, image, ServiceAccount/RBAC và đường TLS.
- Không log toàn bộ AdmissionReview hoặc raw Secret values.
- Dùng network policies/host hardening và hạn chế người thay deployment/cert.
- Có audit, latency metrics, SLO và kế hoạch nâng cấp.

Không cấu hình một webhook “match tất cả CREATE/UPDATE trên mọi resources” chỉ vì triển khai dễ.

## 7. AdmissionReview: giao thức giữa API server và webhook

### 7.1. Request/response có UID để ghép đúng giao dịch

API server gọi HTTPS webhook bằng một `AdmissionReview` object. Server phải phản hồi với `response.uid` tương ứng với `request.uid` của review, và `allowed` cho biết có chấp nhận request hay không.

```mermaid
sequenceDiagram
  participant Client as kubectl / controller
  participant API as API server
  participant Hook as HTTPS validating webhook
  Client->>API: CREATE Pod (UserInfo + requested object)
  API->>API: Authenticate, authorize, mutate
  API->>Hook: AdmissionReview(request.uid, operation, object)
  Hook->>Hook: Policy evaluation
  Hook-->>API: AdmissionReview(response.uid, allowed, status)
  API-->>Client: Allowed & stored, hoặc Denied
```

Webhook không được tự lưu Pod vào etcd. Nó chỉ trả quyết định cho **request đang được xử lý**. Nếu webhook cần thay resource ngoài scope, đó là một API request riêng có authentication/authorization/admission khác và phải được thiết kế cẩn trọng.

### 7.2. AdmissionReview request mô phỏng

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "request": {
    "uid": "lab-request-123",
    "kind": {"group": "", "version": "v1", "kind": "Pod"},
    "resource": {"group": "", "version": "v1", "resource": "pods"},
    "requestKind": {"group": "", "version": "v1", "kind": "Pod"},
    "requestResource": {"group": "", "version": "v1", "resource": "pods"},
    "name": "demo-web",
    "namespace": "admission-lab",
    "operation": "CREATE",
    "userInfo": {"username": "system:serviceaccount:admission-lab:deployer"},
    "object": {
      "apiVersion": "v1",
      "kind": "Pod",
      "metadata": {"name": "demo-web", "namespace": "admission-lab"},
      "spec": {
        "containers": [{"name": "app", "image": "registry.example.invalid/team/app:demo"}],
        "hostNetwork": true
      }
    },
    "oldObject": null,
    "dryRun": false
  }
}
```

Đây là **JSON minh họa giản lược**, không phải request do API server thực tạo hoặc API test fixture hoàn chỉnh. Một request thật có thể chứa `options`, `subResource`, `requestSubResource`, `userInfo.groups/extra`, metadata/defaults và các trường khác; `requestKind`/`requestResource` có thể liên quan version conversion và không luôn xuất hiện cùng ý nghĩa trong mọi tình huống. Không dùng JSON mẫu để gọi API.

### 7.3. Validating webhook phản hồi từ chối

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "lab-request-123",
    "allowed": false,
    "status": {
      "code": 403,
      "message": "Policy deny-host-network: hostNetwork=true is not allowed in admission-lab"
    }
  }
}
```

Webhook nên trả thông báo có thể hành động: policy ID, object field, lý do và hướng khắc phục. **Không đưa token, Secret values, full Pod environment hoặc nội dung image/private registry credentials vào error message.**

Nếu `response.uid` khác UID request, API server không thể tin phản hồi đúng giao dịch; nếu response sai format/version, call có thể bị coi là lỗi và xử lý theo `failurePolicy`.

### 7.4. Mutating webhook trả JSONPatch

Mutating webhook có thể dùng `JSONPatch` được Base64 encode trong AdmissionReview response, với `patchType: JSONPatch`. Ví dụ **patch trước khi encode**:

```json
[
  {
    "op": "add",
    "path": "/metadata/labels/owner",
    "value": "team-platform"
  }
]
```

Để tránh overwrite/xung đột, mutator phải:

- Kiểm tra `metadata.labels` đã tồn tại trước khi thêm label.
- Kiểm tra label `owner` có sẵn giá trị do user cung cấp và policy yêu cầu xử lý như thế nào.
- Idempotent: chạy lại không tạo bản sao sidecar/volume/annotation.
- Không tự thay image digest hoặc ServiceAccount nếu policy không cho phép.
- Trả HTTP/TLS/AdmissionReview response đúng format và thời hạn.

**Khác biệt:** Validating webhook không dùng JSONPatch để chỉnh object; nó chỉ đưa allow/deny/status/warnings/audit annotations theo capabilities hỗ trợ.

### 7.5. Những dữ liệu trong AdmissionReview cần bảo vệ

Các trường như `object` và `oldObject` có thể mang resource metadata hoặc payload nhạy cảm. Nếu webhook match `secrets`:

- `Secret.data` chứa nội dung secret dạng Base64 encoded; **không phải mã hóa**.
- Logging toàn bộ AdmissionReview có thể làm lộ credential vào log collector.
- Webhook server và operators của nó trở thành một phần trust boundary xử lý secrets.

Để bảo vệ:

1. Chỉ match resources cần thiết (đừng match `secrets` nếu policy chỉ áp Pods).
2. Log `request.uid`, operation, GVR, namespace, policy ID, result, latency — không log toàn bộ object.
3. Dùng TLS và cấu hình CA/server identity chính xác.
4. Hạn chế access log và retention; không log Authorization headers.
5. Audit changes của webhook configurations và deployments.

### 7.6. Một webhook quyết định chỉ dựa trên request hiện tại

Webhook có thể cần thông tin bên ngoài object như namespace labels, approved registry rules hoặc policy parameters. Nếu webhook truy vấn API server/registry/external database trong đường xử lý:

- Latency sẽ cộng vào admission latency.
- Network/dns/RBAC/outage có thể ảnh hưởng availability.
- Dữ liệu nguồn có thể race với request đang xử lý.
- Có thể gây vòng dependency nếu một webhook call phải tạo resources mà chính nó sẽ validate.

Ưu tiên thiết kế **deterministic, bounded latency, available**, tránh side effects và phụ thuộc external API không cần thiết. Nếu có cache, xác định TTL/consistency/security tradeoff; cache stale có thể cho phép quyết định dựa trên policy cũ.

## 8. ValidatingAdmissionPolicy (CEL): validation gọn trong API server

### 8.1. Khi nào dùng CEL?

Một số quy tắc như:

- Pod không được bật `hostNetwork`.
- Mọi containers phải có labels/requests cụ thể.
- Mỗi resource cần annotation owner theo format có kiểm soát.
- Field của object không vượt một giá trị/hành vi quy định.

... có thể biểu diễn bằng CEL và thực thi bằng `ValidatingAdmissionPolicy`, không phải vận hành server webhook độc lập. Tính năng này là GA trong các bản Kubernetes hiện đại (từ v1.30), nhưng vẫn cần kiểm tra version/distribution/feature gate khi áp dụng.

### 8.2. Một chính sách tối thiểu để học

```yaml
# CHỈ DÙNG REVIEW; ValidatingAdmissionPolicy là cluster-scoped.
# Không chạy kubectl apply lên production/shared cluster.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: lab-deny-host-network
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
        scope: Namespaced
  validations:
    - expression: "!object.spec.hostNetwork"
      message: "Pod must use hostNetwork=false in the selected lab namespace"
      reason: Forbidden
```

**Diễn giải:** Request Pods được match được kiểm tra field `spec.hostNetwork`; nếu true thì không đạt. Khi policy được bind với action `Deny`, nó sẽ từ chối theo cấu hình.

**Quan trọng:** `ValidatingAdmissionPolicy` chỉ là **policy definition**. Phải có `ValidatingAdmissionPolicyBinding` phù hợp để áp dụng. Thêm object policy mà không bind không tương đương bật enforcement.

### 8.3. Binding giới hạn vào namespace có label lab

```yaml
# MẪU KHÔNG APPLY: Binding cũng cluster-scoped.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: lab-deny-host-network-binding
spec:
  policyName: lab-deny-host-network
  validationActions: ["Deny"]
  matchResources:
    namespaceSelector:
      matchLabels:
        admission-lab: "enabled"
```

Binding scope có ý nghĩa bảo mật:

- Chỉ namespaces có label được chọn mới nằm trong policy bind này, theo selector semantics.
- Một namespace không có label sẽ **không được bảo vệ bởi binding này**; không nên coi “policy exists” là coverage toàn cluster.
- User có quyền sửa namespace labels có thể làm thay đổi policy scope nếu không có guardrail.
- Cluster cần hỗ trợ API v1 và policy binding; nếu version cũ hơn, schema/feature behavior có thể khác.

Trong lab bài này, **không tạo/label namespace thật và không apply các cluster-scoped policies**. Chỉ dùng để phân tích và thảo luận trong change review.

### 8.4. `Deny`, `Warn` và `Audit`

| Validation action | Đặc điểm | Khi dùng |
|---|---|---|
| `Deny` | Từ chối request không đạt, khi policy được match và evaluable theo behavior/failure policy | Enforce sau khi có coverage/test/rollback |
| `Warn` | Tạo cảnh báo tới client mà không chặn vì riêng action đó | Giai đoạn migration/audit người dùng |
| `Audit` | Ghi dấu để audit pipeline xem xét, không chặn vì riêng action đó | Đánh giá tác động chính sách trên cluster |

Các actions trên là cơ chế của ValidatingAdmissionPolicyBinding. Không nhầm hoàn toàn với Pod Security Admission namespace labels có tên tương tự hoặc một webhook `warnings`. `failurePolicy` xử lý lỗi evaluation/call khác với hành vi intentionally deny khi biểu thức false.

### 8.5. CEL có giới hạn

CEL cho policy là sandboxed expression language với tập fields/functions được Kubernetes cung cấp. Nó không:

- Tự gửi HTTP request đến registry scanning service.
- Tự tải image manifest/SBOM hoặc xác minh chữ ký cosign từ registry.
- Tự đọc mọi file trong PVC.
- Tự thực hiện mutation/add sidecar.
- Tự đảm bảo runtime Pod đã được scheduling.

Nếu cần chính sách dựa trên **bằng chứng external** (image provenance, registry signature/attestation, approvals), dùng admission integration/provider phù hợp và thiết kế caching/latency/failure handling. Nhưng kể cả khi có external validator, image policy still needs supply-chain verification trước admission.

### 8.6. Một rule CEL đúng field vẫn có thể hở scope

Ví dụ policy match `pods CREATE` nhưng bỏ `UPDATE` và `pods/ephemeralcontainers`. Một số thay đổi sau Pod creation có thể sử dụng APIs/subresources khác, tùy field mutability và Kubernetes restrictions. Hãy review chính xác:

- Resource GVR và verbs/operations.
- Subresources (nếu threat model yêu cầu).
- User identity/tenant labels và exceptions.
- API versions/conversion/match semantics.
- Namespaces có được bind.
- Warnings/audits có collected không.

Không dùng một rule CEL đơn độc để tuyên bố mọi đường privileged execution bị chặn.

### 8.7. Phân biệt native CEL và policy engine

| Tiêu chí | Native VAP/CEL | External webhook / policy engine |
|---|---|---|
| Logic | CEL expressions, parameters, authorizer context trong API server | Go/Java/CEL/Rego/engine logic và integrations bên ngoài |
| Network dependency | Không cần HTTPS callback riêng cho rule CEL | API server gọi webhook service |
| Mutation | Không | Mutating webhook có thể |
| External registry/signature lookup | Không trực tiếp | Có thể nếu được triển khai đúng |
| Availability concern | Policy evaluation/schema/version trong API server | Thêm service endpoints/TLS/network/timeout |
| Rollout | Policy + Binding, actions | WebhookConfiguration, server rollout, admission availability |

Không kết luận VAP luôn “an toàn hơn” trong mọi trường hợp: một biểu thức sai hoặc binding quá rộng vẫn có thể chặn triển khai; cần audit/warn trước, review scope và có break-glass process.

## 9. Pod Security Admission (PSA) và Pod Security Standards

### 9.1. PSA là admission controller tích hợp

Kubernetes Pod Security Admission cung cấp cơ chế đánh giá Pod với các profile từ **Pod Security Standards**:

- **Privileged:** Ít hạn chế hơn, dành cho thành phần hệ thống có quyền cao được quản trị.
- **Baseline:** Ngăn một số hành vi có rủi ro nâng quyền rõ ràng, vẫn hỗ trợ nhiều use cases phổ biến.
- **Restricted:** Quy tắc mạnh hơn về host namespace, privileged, capabilities, seccomp và container user/securityContext theo version.

Chi tiết các checks thay đổi theo PSS version; có thể pin version qua namespace labels thay vì luôn lấy `latest` khi rollout production.

### 9.2. Ba mode enforce/warn/audit

```yaml
# MINH HỌA LABELS — không apply vào namespace production.
apiVersion: v1
kind: Namespace
metadata:
  name: admission-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: latest
```

| Mode | Tác dụng khái niệm | Dùng trong rollout |
|---|---|---|
| `enforce` | Chặn Pod creation/updates bị đánh giá vi phạm theo admission semantics | Sau migration đủ và testing |
| `warn` | Gửi warning cho client khi request vi phạm | Early feedback, không thay backend logs |
| `audit` | Bổ sung audit annotations về vi phạm trong phạm vi audit setup | Đo coverage trước khi enforce |

**Đừng đưa labels này vào namespace hệ thống hoặc shared production để thử**. Việc đổi namespace labels có thể ảnh hưởng các Pods mới/recreated, Job/CronJob và controllers, gây outage nếu không có exceptions/rollback.

### 9.3. Enforce không hồi tố sửa tất cả Pods cũ

Khi thay namespace label sang `enforce: restricted`, existing Pods không tự bị terminate. Khi workload controller tạo Pod mới, update/thay thế Pod có thể bị chặn nếu template chưa đạt. Điều đó tạo tình huống rollout:

```text
Old ReplicaSet Pods: vẫn đang chạy.
New Deployment image rollout: controller tạo Pods mới.
PSA restricted: denied new Pods vì thiếu securityContext.
Deployment: chưa đạt desired replicas, rollout stalled.
```

Vì vậy cần inventory templates và đánh giá `warn`/`audit` trước, không dùng “enforce là đủ” để dọn security debt cũ.

### 9.4. Pod Security Admission không thay toàn bộ policy tổ chức

PSA/PSS không đảm bảo:

- Chỉ image đã ký và không có CVE critical được chạy.
- ServiceAccount RBAC không quá rộng.
- NetworkPolicy đã có default deny.
- Secret được bảo vệ trên etcd/KMS hoặc workload không tự mount token.
- PVC thuộc encrypted storage, fsGroup/ACL và tenant isolation đúng.
- Registry có digest allowlist hoặc provenance.

PSA nên là **baseline Pod privilege control**, bổ sung bởi image/signature policy, RBAC, NetworkPolicy, storage controls, supply-chain gates và runtime monitoring.

### 9.5. PSA và webhooks có thể chồng lên nhau

Một namespace `enforce: restricted` cùng một validating webhook cấm `hostNetwork: true` sẽ có phần overlap. Việc overlap không nhất thiết sai nhưng cần:

- Biết policy owner nào là nguồn chuẩn.
- Thông báo lỗi rõ để developer sửa đúng field.
- Test workload controllers/sidecar injections.
- Tránh yêu cầu mâu thuẫn (ví dụ mutator thêm container privileged mà validator/PSA luôn từ chối).
- Giữ deployment với các exceptions hẹp, time-bound, có approval.

### 9.6. Một manifest Pod đơn giản để review PSA

```yaml
# Không deploy nguyên xi: image digest placeholder, test template only.
apiVersion: v1
kind: Pod
metadata:
  name: restricted-demo
  namespace: admission-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/team/app@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 250m
          memory: 128Mi
```

Manifest cho thấy các **ý định** giảm đặc quyền. Không tuyên bố nó luôn vượt qua mọi PSS `restricted` version/distribution hoặc chạy được ngay; các capabilities, volumes, init/sidecar containers, image UID/entrypoint, runtime support và application writes phải được kiểm tra trong cluster mục tiêu.

## 10. Match scope: chọn đúng request để tránh bỏ sót hoặc chặn nhầm

### 10.1. Rule matching bắt đầu từ GVR và operation

Webhook rules dùng:

- `apiGroups` — `""` là core API group (Pods, Services, ConfigMaps...), `"apps"` là Deployment/StatefulSet...
- `apiVersions` — version được đăng ký/match, ví dụ `"v1"`.
- `resources` — ví dụ `"pods"`, `"deployments"` hoặc subresource path `"pods/ephemeralcontainers"`.
- `operations` — `CREATE`, `UPDATE`, `DELETE`, `CONNECT` hoặc wildcard tùy schema.
- `scope` — `Namespaced`, `Cluster` hoặc `*` khi phù hợp.

Đọc chính xác `Pod` là resource thuộc core API group `""`; `Deployment` thuộc `apps/v1`. Một policy dành cho Pod template ở Deployment không tương đương policy kiểm tra từng Pod.

### 10.2. Ví dụ match matrix

| Rule | CREATE Pod | UPDATE Pod | CREATE Deployment | UPDATE Pod subresource |
|---|---|---|---|---|
| Core `pods` + `CREATE` | Có | Không | Không | Không mặc nhiên |
| Core `pods` + `CREATE/UPDATE` | Có | Có | Không | Không mặc nhiên |
| `apps` `deployments` + `CREATE/UPDATE` | Không | Không | Có | Không |
| Core `pods/ephemeralcontainers` + `UPDATE` | Không | Không | Không | Có nếu đúng API path |

Subresource matching cần test với API paths mà cluster thực dùng. Ví dụ `pods/exec` là connect subresource; cách match `CONNECT` khác `CREATE Pod` và phải được review riêng nếu threat model yêu cầu. Không dùng một policy Pods CREATE để khẳng định đã chặn tất cả đường tương tác với container.

### 10.3. `matchPolicy: Exact` và `Equivalent`

`Exact` chỉ match API version/resource theo đăng ký cụ thể; `Equivalent` có thể match các API resource versions tương đương và API server chuyển object tới version phù hợp trước khi gọi webhook theo semantics.

**Không có nghĩa**:

- Tự match Deployment khi rule chỉ `pods`.
- Tự match mọi subresources.
- Match custom resources không có phiên bản tương đương.
- Bảo đảm version conversion không thể lỗi.

Khi cluster nâng cấp API versions/CRDs, test equivalence và webhook code xử lý đúng GVK/GVR chuyển đổi.

### 10.4. `namespaceSelector`: scope theo namespace labels

Ví dụ:

```yaml
namespaceSelector:
  matchLabels:
    platform.example.invalid/policy-level: restricted
```

Nếu namespace không có label hoặc label được thay bởi một actor có quyền `update namespaces`, webhook có thể không được gọi cho requests khác. Do đó:

- Chỉ platform operators được thay policy scope labels.
- Có audit/alert cho namespace label changes.
- Namespace provisioning áp labels trước khi workloads được tạo.
- Định nghĩa baseline cho namespaces mới/chưa phân loại.
- Test policy trên đúng namespace labels sau admission.

Các rules/selector semantics cho Namespace resource có trường hợp riêng; không dùng selector để tự cho rằng namespace policy scope đã được bảo vệ khỏi mọi bypass.

### 10.5. `objectSelector`: dễ tạo opt-out do client điều khiển

Ví dụ filter theo label:

```yaml
objectSelector:
  matchLabels:
    security.example.invalid/validate: "true"
```

Nếu developer/tenant có thể bỏ label khỏi Pod, webhook có thể bị **bỏ qua** theo thiết kế. Đối với policy security bắt buộc, đừng dùng objectSelector như một cơ chế opt-in mà requester tự quyết định. Nếu cần ngoại lệ:

- Sử dụng policy object/namespace scope do platform kiểm soát.
- Validate ownership của annotation/label.
- Có exception ID/owner/expiry và approval.
- Không để user tự đặt label `skip-validation=true` và được trust vô điều kiện.

### 10.6. `matchConditions` và CEL filter

Trong phiên bản API hỗ trợ, webhook có thể dùng `matchConditions` CEL để bỏ qua requests không thuộc scope hoặc tránh workload không liên quan. Cần test:

1. Expression có truy cập fields luôn tồn tại không?
2. Trường missing/null và conversion có làm evaluation error?
3. Điều kiện có chấp nhận actor tự điều khiển labels/annotations để bypass?
4. Trên CREATE và UPDATE, `object` và `oldObject` khác nhau thế nào?
5. `failurePolicy` xử lý evaluation error ra sao?

**Không đồng nhất** “match condition false” (chủ ý skip) với “webhook error” (failurePolicy) hoặc “validation denies”. Đây là ba nguyên nhân có tác động bảo mật khác nhau.

### 10.7. Exception cho namespace hệ thống

Nhiều platform loại trừ một số namespace hệ thống khỏi webhook do bootstrap/failure-dependency, nhưng một loại trừ quá rộng có thể biến chúng thành điểm yếu lớn. Review:

- Vì sao cần exempt namespace/controller?
- Ai được tạo Pod trong namespace exempt?
- Có cách giới hạn chỉ một số resources/service accounts không?
- Có monitor privileged changes và image admission riêng cho system workloads?
- Exemption có owner, approval, expiry/review định kỳ?

Đặc biệt tránh quy tắc “exclude all kube-* namespaces” nếu cluster có namespace tenant với tên gần giống.

### 10.8. Test coverage ngoài happy path

Một bộ test đủ cần có:

- CREATE Pod đúng/sai.
- UPDATE Pod fields mutable và update subresource nếu scope yêu cầu.
- CREATE/UPDATE Deployment, ReplicaSet/Job/CronJob templates tại CI.
- Pod do controller tạo từ template.
- Pod sau mutating injection.
- CREATE/UPDATE ở namespaces có/không có policy label.
- User/ServiceAccount có/không có RBAC phù hợp.
- Dry-run, webhook outage/timeout, malformed AdmissionReview.
- API versions/CRDs/subresources như đã đăng ký.

## 11. Availability và bảo mật của admission webhook

### 11.1. `failurePolicy: Fail` và `Ignore`

`failurePolicy` là quyết định đối với **lỗi gọi webhook/evaluation** (timeout, network/TLS errors, response invalid, v.v. theo API semantics), không phải nút “bỏ qua tất cả phản hồi deny”.

| Cấu hình | Khi webhook không thể trả quyết định hợp lệ | Tradeoff |
|---|---|---|
| `Fail` | Request được match có thể bị từ chối/không hoàn tất | Bảo vệ fail-closed nhưng có thể gây deployment outage |
| `Ignore` | API server có thể bỏ qua lỗi gọi webhook và tiếp tục pipeline | Giữ availability nhưng một security check có thể không áp khi webhook down |

**Phản hồi hợp lệ `allowed: false`** từ webhook vẫn là từ chối theo decision; `failurePolicy: Ignore` **không có nghĩa** biến explicit policy denial thành allow.

### 11.2. Chọn failure policy theo rủi ro

Ví dụ:

- **Image signature/provenance policy bắt buộc:** Thường ưu tiên fail-closed, nhưng phải có HA, monitoring, break-glass và rollout/cert renewal plan.
- **Không có annotation phụ/telemetry:** Có thể cân nhắc fail-open nếu business risk cho phép; không nên làm mất metadata critical một cách âm thầm.
- **Sidecar injection cần cho auth/network:** Fail-open có thể làm Pod chạy **thiếu security sidecar**; cần validating check cuối cùng hoặc cơ chế đảm bảo workload không thiếu control.
- **Optional labels không nhạy cảm:** Ignore có thể hợp lý với rõ ràng về risk/monitoring.

Một giá trị chung cho tất cả webhooks không phải best practice. Ghi threat model, availability SLO và consequence của missing policy.

### 11.3. `timeoutSeconds`: bảo vệ latency và tài nguyên API server

Timeout của admission webhook thường được cấu hình trong phạm vi hỗ trợ (ví dụ 1–30 giây theo API). Mỗi webhook phù hợp có thể ảnh hưởng request latency; nhiều webhooks nối tiếp/parallel theo behavior có thể làm request chậm đáng kể.

Không giải quyết webhook chậm bằng cách luôn đặt timeout tối đa:

- Hạn chế external calls, dùng caching và bounded resources.
- Optimize matcher, chỉ gọi khi cần.
- Dùng metrics phân vị p50/p95/p99 và error rates.
- Đặt SLO phù hợp số webhooks/policy criticality.
- Stress test trên staging với realistic request rates.
- Có rollback/failover khi API server webhook calls timeout.

### 11.4. High availability của webhook server

Vận hành một webhook service critical cần:

1. ≥2 replicas nếu workload/architecture support.
2. Anti-affinity/topology spread để không cùng một node/zone.
3. PodDisruptionBudget phù hợp maintenance, không coi PDB chống mọi node failure.
4. Readiness/liveness/startup probes kiểm chứng khả năng trả AdmissionReview.
5. TLS cert rotation và `caBundle` management có kiểm tra expiry/SAN.
6. Service/EndpointSlice/DNS/NetworkPolicy bảo đảm API server reachability.
7. Capacity sizing theo QPS, timeout budget, concurrency và upgrade spikes.
8. Chính sách tránh webhook tự chặn tài nguyên của mình hoặc gây dependency cycles.
9. Metrics, alerts và rollback được luyện tập.

Một webhook có replicas nhưng Service không có endpoints, TLS trust sai hoặc network policy chặn control plane vẫn có thể làm admission thất bại.

### 11.5. Bootstrap và self-dependency

Ví dụ xấu:

```text
Validating webhook Fail:
  match: tất cả Pods và Deployments trong toàn cluster
  service: admission-platform/validator

Webhook Deployment update:
  tạo Pod mới cho validator
  webhook down do certificate expired
  chính request tạo Pod để phục hồi validator lại bị webhook chặn
```

Đây là vòng dependency. Mitigation có thể gồm scope-exclusion có kiểm soát cho chính webhook/controller, nhiều replicas/rolling updates, cert monitoring, break-glass procedures và khác biệt failPolicy theo risk. Không miễn trừ cả cluster không giới hạn chỉ để tránh một vòng.

### 11.6. TLS và certificate trust

API server cần xác minh server certificate của webhook service theo cấu hình `clientConfig.caBundle` hoặc trust model phù hợp. Cần:

- DNS service name/port phù hợp certificate SAN.
- CA bundle chứa đúng issuing CA và cập nhật đồng bộ khi rotate.
- Key material/TLS private keys nằm trong secret manager/Kubernetes Secret được bảo vệ phù hợp.
- Không dùng `insecureSkipTLSVerify` như workaround; admissionregistration webhook clientConfig không phải chỗ “tắt TLS validation tùy tiện”.
- Theo dõi handshake errors, cert expiration và revocation lifecycle.

Webhook TLS là phần đường tin cậy của API writes; attacker chiếm server hoặc CA có thể đưa quyết định sai hoặc phá availability.

### 11.7. `sideEffects` và server-side dry-run

Khi user gọi `kubectl apply --dry-run=server`, API server có thể chạy admission nhưng **không persist resource**. Webhooks phải tuân thủ `sideEffects`:

- `None`: webhook không tạo side effect.
- `NoneOnDryRun`: webhook không tạo side effect khi request có `dryRun=true` (và phải xử lý đúng).
- Nếu webhook không hỗ trợ dry-run theo registration, API server có thể từ chối dry-run request match webhook đó.

**Không** khai `sideEffects: None` nếu webhook thật sự ghi dữ liệu bên ngoài, phát hành credential hoặc tạo ticket mỗi invocation. Dry-run không được biến thành cơ chế thay đổi production external systems.

### 11.8. Phân biệt dry-run và replay

- `--dry-run=client` kiểm tra ở phía client, **không thực thi server admission**.
- `--dry-run=server` gửi request tới API server; authentication, authorization và admission phù hợp có thể chạy, nhưng resource không được persist.
- Một request server dry-run có thể fail vì RBAC, PSA/webhook, schema, network/TLS; không phải bằng chứng resource được tạo.
- Server dry-run không thay full runtime test, controller reconciliation, scheduling hoặc image pull.

Không xem exit code của client dry-run là bằng chứng admission policy đã enforce.

### 11.9. Webhook outage runbook

Khi nhiều requests bị báo `failed calling webhook`:

1. Xác định exact webhook name/config và operation/namespace/resource bị ảnh hưởng.
2. Thu thập sanitized error message, timestamps, audit/request IDs và p95/p99 admission latency.
3. Kiểm tra webhook Deployment/Pods, Service/EndpointSlice, readiness, resource pressure và cluster DNS.
4. Kiểm tra TLS certificate SAN, expiry, CA bundle và API server tới webhook connectivity.
5. Xác nhận `failurePolicy`, matcher scope, timeout và loại policy critical.
6. Khôi phục service/certificate qua change process đã duyệt.
7. Nếu phải bypass tạm, dùng **break-glass** có approver, scope/thời hạn, audit và remediation plan; không tự xóa toàn bộ validating webhooks.
8. Kiểm tra denied/allowed decisions trên sandbox sau sửa.
9. Đánh giá những resource được tạo trong thời gian policy fail-open và scan drift.
10. Viết postmortem, bổ sung tests và monitor.

Một sự cố webhook không phải lý do cấp `cluster-admin` cho developer; authorization và admission là các lớp khác nhau.

## 12. DevSecOps pipeline: kiểm soát trước, trong và sau admission

### 12.1. CI/CD, API admission và runtime có nhiệm vụ riêng

```mermaid
flowchart TD
  SRC["Source code / Dockerfile / IaC"]
  BUILD["Build image, SAST/SCA, SBOM, scan"]
  SIGN["Sign/attest provenance and image digest"]
  RENDER["Helm/Kustomize render final manifests"]
  PRE["Static OPA/CEL/schema/security checks"]
  APPLY["kubectl / GitOps -> API server"]
  ADMIT["Admission: mutate + validate"]
  STORE["Persist to Kubernetes storage"]
  CTRL["Controllers, scheduler, kubelet, runtime"]
  OBS["Runtime audit, eBPF/Falco-like monitoring, drift"]
  SRC --> BUILD --> SIGN --> RENDER --> PRE --> APPLY --> ADMIT --> STORE --> CTRL --> OBS
```

Không chạy image scan lần đầu **chỉ** trong một remote admission webhook: webhook có timeout và request-rate constraints, còn scanner có thể chậm, cần SBOM/context và database CVE liên tục cập nhật. Pipeline phù hợp thường:

- Scan/SBOM trong build và trước promotion.
- Ký image/attest provenance theo chính sách.
- Pin image digest trong Pod spec.
- Admission kiểm tra các claims/signatures hoặc approved artifact evidence thông qua integration được quản trị.
- Runtime monitor behavior, image drift, new vulnerabilities và policy bypass.

### 12.2. Review trước khi tạo resource

| Kiểm tra | Tầng thích hợp | Vì sao |
|---|---|---|
| YAML schema/required fields | CI + API validation | Fail sớm, tránh lỗi type |
| Image build vulnerabilities | CI/build pipeline | Có thời gian phân tích CVEs/SBOM |
| Image signature/provenance | CI + admission integration | Ngăn deploy artifact không được duyệt |
| `privileged/hostNetwork/hostPID` | CI + PSA/CEL/webhook | Chặn spec tăng đặc quyền ở API |
| SA automount/RBAC | CI + admission + RBAC review | Control identity exposure/authorization |
| Resource limits/quota | LimitRange/ResourceQuota + CI | Ngăn oversubscription/abuse theo policy |
| Storage/PVC encryption evidence | Platform provisioning + CI/attestation | Admission Pod không tự chứng minh encrypted backend |
| Secrets ở etcd và trong Pods | Platform/KMS + admission + runtime | Base64 không là encryption |
| Runtime syscall anomaly | Node/runtime monitoring | Admission không nhìn syscall sau start |
| Cluster-wide policy drift | Audit/reconciliation | Existing objects và provider changes |

### 12.3. Policy-as-code từ source tới admitted Pod

**Nguồn** và **sau admission** có thể khác nhau:

```text
Git Deployment template:
  containers: [app]
  seccomp: RuntimeDefault

Helm render:
  containers: [app]
  image: registry.example.invalid/team/app@sha256:...

Mutating admission:
  containers: [app, sidecar]
  volumes: [config, projected-token]

Validating admission:
  checks both app AND sidecar

Stored Pod:
  contains final mutation and defaults.
```

CI nên kiểm tra rendered Pod templates. Admission validation nên nhìn final Pod object, bao gồm injected sidecars, privileged flags, SA tokens, hostPath và resource limits. Runtime verification lại đối chiếu containers/mounts/identities thật.

### 12.4. Quản lý exceptions

Một hệ thống có thể cần privileged Pod cho CSI/CNI/operator. Không dùng label `skip-policy: "true"` mà bất kỳ user nào có thể tự đặt.

Mẫu exception:

```yaml
# DOCUMENTATION FIXTURE, không phải policy object apply được.
exception_id: SEC-ADMISSION-LAB-001
workload: csi-node-agent
namespace: platform-storage
service_account: csi-node
requested_exception:
  policy: deny-host-path
  resource: pods
  allowed_paths: ["/var/lib/kubelet/plugins"]
justification: "CSI node plugin integration"
owner: platform-storage-team
approver: security-team
expiry: "2027-03-31"
validation:
  - "least-privileged-volume-and-host-path-review"
  - "signed-image-and-runtime-audit"
```

Exception nên được bind tới identity/namespace/resource và thời hạn, có audit. Mỗi phiên bản driver hoặc thay đổi capability quan trọng cần review lại. Một nhu cầu hợp lệ không đồng nghĩa miễn trừ toàn bộ security checks.

### 12.5. Một pipeline an toàn không phụ thuộc “một webhook duy nhất”

Nếu admission policy service tạm down và `failurePolicy: Ignore`, CI vẫn cung cấp một lớp giảm rủi ro cho deployments đi qua pipeline. Nhưng attacker/automation có quyền gọi API trực tiếp có thể bỏ qua CI, nên **CI không thay admission**. Ngược lại, admission không đảm bảo source code hoặc SBOM luôn được scan trước build.

Mô hình phòng thủ gồm:

1. Protected branches/PR reviews.
2. Reproducible build, SBOM, vulnerability policy.
3. Registry/image signature/provenance.
4. CI static checks rendered manifests.
5. API RBAC/least privilege.
6. Native PSA/CEL hoặc validated webhook controls.
7. Audit/monitoring, patching và incident response.

## 13. RBAC, quyền quản trị policy và những giới hạn bypass

### 13.1. Admission không thay authorization

Một actor không có `create pods` sẽ bị authorizer từ chối trước khi Pod admission có thể cho phép request. Một actor có `create pods` vẫn có thể bị admission từ chối vì `hostNetwork: true`.

```text
User A: cannot create Pods due to RBAC.
  Authentication OK -> RBAC DENY -> admission cannot grant.

User B: can create Pods due to RBAC.
  Authentication OK -> RBAC ALLOW -> PodSecurity DENY -> no Pod stored.

User C: can create Pods, manifest is compliant.
  Authentication OK -> RBAC ALLOW -> admission ALLOW -> persisted.
```

Khi debug, phân biệt `Forbidden: user cannot create resource` với `admission webhook denied the request`. Dù đôi khi cùng HTTP 403, nguyên nhân và owner khắc phục khác nhau.

### 13.2. Ai có thể thay admission security posture?

Những quyền đặc biệt cần guard:

- `create/update/patch/delete` `ValidatingWebhookConfiguration`, `MutatingWebhookConfiguration`.
- `create/update/patch/delete` `ValidatingAdmissionPolicy` và bindings.
- Thay Namespace labels được dùng làm PSA/policy scope.
- Thay Deployment/Service/certificate của webhook server.
- Thay Role/ClusterRole/RoleBinding/ClusterRoleBinding hoặc impersonation rights.
- Thay API server admission/plugin settings trên control plane.

Một tenant không nên vừa có quyền tạo privileged Pod **vừa** có quyền tự disable policy kiểm soát Pod đó. Tách nhiệm vụ security platform với application deployment.

### 13.3. Subresource và operation được bỏ sót

Nếu threat model cần chặn addition của ephemeral containers, Pod template scanning hoặc `CREATE pods` policy có thể không đủ; phải review `pods/ephemeralcontainers` update subresource và policy/PSA behavior của cluster version. Tương tự, cần xem `CONNECT` requests cho exec/attach/port-forward và authorization của các subresources.

Không đồng nghĩa “webhook match pods” với “mọi đường thực thi code trên node đã bị kiểm soát”; một người có `pods/exec` có thể chạy command trong Pod hợp lệ mà không tạo resource Pod mới.

### 13.4. Existing resources, controllers và direct API access

- Existing Pods không tự bị đánh giá lại khi policy mới được đăng ký.
- Controller được phép tạo Pods sẽ tiếp tục cố reconcile; nếu admission từ chối, nó báo lỗi/đợi/retry.
- GitOps policy chỉ chặn changes qua GitOps path; nếu actor có API credentials đủ quyền, họ có thể submit trực tiếp.
- Static Pod/host changes bypass Pod CREATE admission.
- Runtime compromise không tạo API request mới có thể không bị admission phát hiện.

Vì vậy, audit và monitoring phải bao phủ cả resource drift và process/runtime behavior.

### 13.5. Policy dependency chain có thể tự khóa control plane

Đừng xây một webhook Fail có policy phụ thuộc vào:

- Một dịch vụ DNS chỉ khởi động sau khi webhook server được admit.
- Image registry chỉ reachable khi sidecar injection đã hoạt động.
- KMS/Secret provider được quản lý bởi Pod cũng phải qua chính webhook.
- External database đòi network service mà webhook Pod đang phụ thuộc.

Phân tích failure graph, chọn break-glass scope hẹp và kiểm chứng cold-start/region outage. API server availability là tài sản cần bảo vệ, không chỉ compliance ratio.

## 14. Bảng chính sách mẫu: cùng một Pod, nhiều kết quả khác nhau

### 14.1. Giả định một namespace có policy cụ thể

Giả định platform đã triển khai trên **một sandbox**:

```text
Namespace admission-lab:
  label admission-lab=enabled
  RBAC: developer có quyền CREATE Pods
  Validating policy: từ chối Pod hostNetwork=true
  Mutating policy: thêm label team=training nếu thiếu
  Other built-ins: mặc định theo cluster (không giả định luôn pass)
```

Các policy ở đây là **giả lập để học logic**, không phải xác nhận một cluster thật đã cấu hình như vậy.

### 14.2. Pod có cấu hình cơ bản

```yaml
# FILE FIXTURE. Không dùng image digest placeholder để chạy workload.
apiVersion: v1
kind: Pod
metadata:
  name: api-demo
  namespace: admission-lab
  labels:
    app: api-demo
spec:
  hostNetwork: false
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/team/demo@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

**Kỳ vọng theo policy giả định:** Nếu xác thực/phân quyền và các validation khác pass, mutator thêm label `team=training` rồi validator thấy `hostNetwork=false` và cho phép. Nếu image placeholder được dùng deploy thật, container sẽ không chạy được; bài chỉ phân tích admission.

### 14.3. Biến thể cố ý vi phạm

```yaml
# CHỈ DÙNG PHÂN TÍCH. hostNetwork=true phải bị chặn theo policy giả định.
apiVersion: v1
kind: Pod
metadata:
  name: api-demo-bad
  namespace: admission-lab
spec:
  hostNetwork: true
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
```

Khi request được match, validating policy mẫu từ chối. Nếu không có policy, Kubernetes **có thể chấp nhận hostNetwork** (còn phụ thuộc PSA/other controls). Không dùng trạng thái trên cluster chưa xác minh để khẳng định policy đã bật.

### 14.4. Ma trận quyết định theo tầng

| Request | AuthN | RBAC | Admission match | Kết quả khái niệm |
|---|---|---|---|---|
| User chưa xác thực tạo Pod tốt | Fail | Không tới | Không tới | `401/auth error` |
| User không có `create pods` tạo Pod tốt | Pass | Fail | Không tới | `403 Forbidden` từ authorization |
| User hợp lệ tạo Pod `hostNetwork=false` tại namespace lab | Pass | Pass | Có | Allow nếu các checks khác đạt |
| User hợp lệ tạo Pod `hostNetwork=true` tại namespace lab | Pass | Pass | Có | Deny bởi hostNetwork validation |
| User hợp lệ tạo Pod `hostNetwork=true` ở namespace không match label | Pass | Pass | Không | HostNetwork policy mẫu không kiểm tra; policy khác có thể deny |
| User hợp lệ tạo Deployment template `hostNetwork=true` | Pass | Pass | Pod-only policy **không match Deployment** | Deployment có thể lưu; Pod con bị deny khi controller tạo |
| User hợp lệ `GET Pod` | Pass | Đọc theo RBAC | Admission thường không áp | Trả data/deny theo authorization, không dựa Pod CREATE validator |
| Controller `CREATE Pod` khi webhook Fail đang timeout | Pass | Pass | Có | Request có thể fail-closed |
| Controller `CREATE Pod` khi webhook Ignore timeout | Pass | Pass | Có nhưng không có decision hợp lệ | Call error được bỏ qua; các checks khác vẫn áp |

**Lưu ý:** Một môi trường thực còn có ResourceQuota/LimitRange/PSA/webhooks khác và schema validation; “Allow” trong ma trận chỉ nói về **chính sách đang mô hình**, không bảo đảm toàn pipeline pass.

### 14.5. Vì sao cần nhìn cả request identity?

Controller tạo Pod không chạy dưới identity developer ban đầu; nó gọi API với **Kubernetes controller/service identity** có RBAC tương ứng. Admission có thể kiểm tra object và request userInfo, nhưng đừng gắn quy tắc security vào một username duy nhất mà không hiểu:

- GitOps controller apply Deployment bằng ServiceAccount nào.
- Deployment/ReplicaSet controller tạo Pod dưới principal nào.
- Admission policy có match user groups/service accounts hoặc exemptions không.
- Nếu policy bỏ qua `system:serviceaccount:*` rộng, controller requests có thể bypass.

Không xây allowlist kiểu “all system service accounts trusted” nếu tenant controllers/automation cũng có thể sử dụng identities thuộc nhóm đó.

### 14.6. Quyết định tốt hơn bằng rule cụ thể

Một mẫu security gate nên ghi:

```text
Policy ID: POD-HOST-NET-001
Intent: Không cho workloads bình thường dùng host network.
Scope: Pod CREATE/UPDATE trong namespaces managed.
Required evidence: Pod spec hostNetwork=false; admission enabled;
                   namespace labels protected; Pod status reviewed.
Exception: CNI/system Pod chỉ khi owner/approver và expiry rõ.
Failure mode: Fail nếu call/error và có HA + runbook.
CI companion: kiểm tra hostNetwork trong templates của mọi controller.
Runtime companion: audit host network users trên nodes.
```

**Không biến policy ID thành một chuỗi “magic” trong annotation do developer tự đặt**; policy implementation phải thực thi được điều kiện và approval.

## 15. Lab A — Vẽ luồng admission và phân loại lỗi (hoàn toàn offline)

### 15.1. Mục tiêu

Lab A không cần cluster, Docker, internet, Kubernetes token hay công cụ. Học viên sử dụng giấy/Markdown để mô tả đúng các giai đoạn request và chỉ ra **bước đầu tiên** từ chối yêu cầu.

### 15.2. Sơ đồ chưa hoàn chỉnh

```text
Client --(1)--> API server --(2)--> ? --(3)--> ?
                                       |
                              Mutating admission
                                       |
                              Validating admission
                                       |
                                  Persist ?
                                       |
                                 Controllers
                                       |
                              Scheduler / kubelet
```

Hãy điền:

1. Authentication.
2. Authorization.
3. Admission mutation/validation.
4. Object validation/storage.
5. Controller reconciliation và Pod creation requests mới.

Sau đó ghi **đường từ chối** cho mỗi case:

- User bị RBAC deny.
- Validating webhook trả allowed false.
- Webhook timeout với failurePolicy Fail.
- Deployment được tạo nhưng Pod privileged bị PSA deny.
- Pod được admit nhưng không có node fit.

### 15.3. Bảng tình huống luyện tập

| Case | Dữ liệu | Câu hỏi |
|---|---|---|
| A | User không có RoleBinding `create pods` | Admission webhook có sửa RBAC được không? |
| B | Developer có RBAC nhưng Pod hostPID=true | Policy nào có thể deny? |
| C | Webhook mutator thêm sidecar privileged; validator kiểm tra tất cả containers | Validator nên nhìn object nào? |
| D | Pod admitted, CNI không tạo network | Admission có fail hay runtime fail? |
| E | Namespace có PSA `warn` chứ không `enforce` | Yêu cầu có bị reject chỉ vì PSA warn không? |
| F | Existing Pod vi phạm policy mới | Pod có tự bị terminate không? |
| G | Controller tạo Pod từ Deployment | Có request admission mới cho Pod không? |
| H | User chỉ `GET secrets` | Có cần RBAC để chặn; admission Pod policy có can thiệp không? |

### 15.4. Gợi ý đáp án

- **A:** RBAC từ chối trước admission; webhook không cấp quyền thay.
- **B:** PSA khi scope/profile phù hợp, VAP/CEL hoặc validating webhook có thể deny Pod request.
- **C:** Validating admission đánh giá object sau mutation, gồm sidecar thêm mới.
- **D:** Resource được chấp nhận; network failure xảy ra trong thực thi/scheduling/node.
- **E:** `warn` không tự deny; checks khác vẫn có thể deny.
- **F:** Không tự terminate; cần audit/migration và kiểm tra requests mới.
- **G:** Có; controller gọi API để tạo Pod và Pod admission sẽ xử lý nếu match.
- **H:** Reads chủ yếu do authentication/authorization; Pod CREATE admission không bảo vệ `GET secrets`.

### 15.5. Bài nộp

Một sơ đồ lifecycle, ma trận 8 cases, bảng chọn control cho từng policy và một đoạn giải thích **vì sao không thể dùng admission thay RBAC hoặc runtime monitoring**. Không cần in cluster config hay token.

## 16. Lab B — Mô phỏng admission pipeline bằng Python standard library

### 16.1. Mục tiêu

Script dưới đây chạy **offline**, chỉ xử lý fixture dictionaries trong bộ nhớ. Nó không gọi Kubernetes API, webhook, cloud/KMS, registry hoặc filesystem. Kết quả mô phỏng riêng:

- AuthN fail.
- AuthZ fail.
- Policy không match vì resource/namespace.
- Mutating default label.
- Validating reject Pod hostNetwork.
- Webhook error + Fail/Ignore.
- Server dry-run accepted nhưng không persist.
- Deployment được accept dù child Pod có thể bị deny.

Không dùng script này làm policy enforcement production; đó là **mô hình giảng dạy**, không tái hiện toàn bộ Kubernetes request handling.

### 16.2. Script

Lưu vào `admission_flow_lab.py` trong thư mục lab riêng (không phải thư mục bài học). Không có token, credentials, file writes hoặc network:

```python
#!/usr/bin/env python3
"""Static admission simulator. No Kubernetes API, network, or file writes."""

def evaluate(req):
    if not req.get("authenticated", False):
        return "AUTHN_REJECT"
    if not req.get("authorized", False):
        return "AUTHZ_REJECT"

    # Simulator intentionally scopes policy to CREATE Pod in opted-in namespace.
    matched = (
        req["kind"] == "Pod"
        and req.get("operation") == "CREATE"
        and req["namespace_enabled"]
    )
    if not matched:
        return "NOT_MATCHED_BY_THIS_POLICY"

    if not req.get("webhook_healthy", True):
        if req.get("failure_policy", "Fail") == "Fail":
            return "WEBHOOK_CALL_FAILED_CLOSED"
        return "WEBHOOK_CALL_IGNORED"

    # Mock mutating admission: add owner label if missing.
    obj = {
        "hostNetwork": req.get("hostNetwork", False),
        "labels": dict(req.get("labels", {})),
    }
    obj["labels"].setdefault("owner", "team-training")

    # Mock validating admission inspects mutated object.
    if obj["hostNetwork"]:
        return "VALIDATION_DENIED"

    if req.get("dry_run", False):
        return "DRY_RUN_ALLOWED_NOT_PERSISTED"
    return "STORED_BY_SIMULATOR"


base = {
    "authenticated": True,
    "authorized": True,
    "kind": "Pod",
    "operation": "CREATE",
    "namespace_enabled": True,
    "hostNetwork": False,
    "webhook_healthy": True,
}


def variant(**changes):
    result = dict(base)
    result.update(changes)
    return result


cases = {
    "no_identity": variant(authenticated=False),
    "no_permission": variant(authorized=False),
    "safe_pod": variant(hostNetwork=False),
    "bad_pod": variant(hostNetwork=True),
    "unlabeled_namespace": variant(namespace_enabled=False,
                                    hostNetwork=True),
    "deployment": variant(kind="Deployment", hostNetwork=True),
    "webhook_down_fail": variant(webhook_healthy=False,
                                 failure_policy="Fail"),
    "webhook_down_ignore": variant(webhook_healthy=False,
                                   failure_policy="Ignore"),
    "server_dry_run": variant(dry_run=True),
    "pod_update": variant(operation="UPDATE", hostNetwork=True),
}

expected = {
    "no_identity": "AUTHN_REJECT",
    "no_permission": "AUTHZ_REJECT",
    "safe_pod": "STORED_BY_SIMULATOR",
    "bad_pod": "VALIDATION_DENIED",
    "unlabeled_namespace": "NOT_MATCHED_BY_THIS_POLICY",
    "deployment": "NOT_MATCHED_BY_THIS_POLICY",
    "webhook_down_fail": "WEBHOOK_CALL_FAILED_CLOSED",
    "webhook_down_ignore": "WEBHOOK_CALL_IGNORED",
    "server_dry_run": "DRY_RUN_ALLOWED_NOT_PERSISTED",
    "pod_update": "NOT_MATCHED_BY_THIS_POLICY",
}

for name, req in cases.items():
    result = evaluate(req)
    print(f"{name}: {result}")
    assert result == expected[name], (name, result, expected[name])

assert len(cases) == 10
print("LAB PASS")
```

### 16.3. Kết quả kỳ vọng

```text
no_identity: AUTHN_REJECT
no_permission: AUTHZ_REJECT
safe_pod: STORED_BY_SIMULATOR
bad_pod: VALIDATION_DENIED
unlabeled_namespace: NOT_MATCHED_BY_THIS_POLICY
deployment: NOT_MATCHED_BY_THIS_POLICY
webhook_down_fail: WEBHOOK_CALL_FAILED_CLOSED
webhook_down_ignore: WEBHOOK_CALL_IGNORED
server_dry_run: DRY_RUN_ALLOWED_NOT_PERSISTED
pod_update: NOT_MATCHED_BY_THIS_POLICY
LAB PASS
```

### 16.4. Phải hiểu đúng ý nghĩa “NOT_MATCHED”

`NOT_MATCHED_BY_THIS_POLICY` **không đồng nghĩa** request được Kubernetes chấp nhận. Một PSA, webhook hoặc CEL policy khác, RBAC/validation của API server, quota, schema hoặc storage condition vẫn có thể chặn.

Đặc biệt:

- `deployment`: policy Pod-only không kiểm tra Deployment; khi controller tạo Pod từ template, Pod CREATE có thể bị deny.
- `pod_update`: mô hình policy cố ý chỉ match CREATE, cho thấy **gap** nếu thiết kế thật quên UPDATE/subresources.
- `unlabeled_namespace`: selector bị bỏ qua; nếu untrusted actor có quyền sửa labels, đây là bypass risk.
- `webhook_down_ignore`: callback không có kết quả nhưng mô hình vẫn tiếp tục; trong cluster thật, các validations khác vẫn chạy.

### 16.5. Negative tests

Người học làm trên bản sao script:

1. Đổi `bad_pod.hostNetwork` thành false → result chuyển sang STORED_BY_SIMULATOR.
2. Đổi `webhook_down_fail.failure_policy` thành Ignore → result chuyển sang WEBHOOK_CALL_IGNORED.
3. Thêm một case UPDATE và sửa matcher để hỗ trợ UPDATE → kết quả validation có thể deny.
4. Thêm policy cho Deployment templates trong mô hình riêng → trả về DENY sớm nếu template hostNetwork=true.
5. Thêm namespace selector invariant: namespace không có label phải NEEDS_REVIEW thay vì auto PASS.
6. Phân biệt một webhook trả explicit denial với webhook call error; đừng dùng failurePolicy Ignore để ghi đè explicit denial.
7. Bổ sung kiểm tra sau mutation rằng label `owner` được thêm đúng một lần (idempotence).

Không xóa assertions chỉ để in `LAB PASS`. Script chỉ dùng fixtures, không tạo tài nguyên.

## 17. Lab C — Đọc ValidatingAdmissionPolicy/CEL trên manifest tĩnh

### 17.1. Điều kiện

Không cần cluster hoặc quyền cluster-admin. Người học review hai YAML mẫu ở mục 8, **không apply**. Các tài nguyên `ValidatingAdmissionPolicy`/`Binding` là cluster-scoped; thay chúng trên cluster shared có thể ảnh hưởng deployments khác.

### 17.2. Sáu câu hỏi về policy

1. Vì sao `ValidatingAdmissionPolicy` cần `Binding` để áp dụng?
2. `matchConstraints.resourceRules` có cover `CREATE Deployment` không?
3. `validationActions: ["Deny"]` khác `["Warn"]` thế nào?
4. Nếu namespace không có label `admission-lab: enabled`, điều gì xảy ra với binding?
5. Nếu Pod hostNetwork true nhưng thiếu quyền RBAC create, bước nào chặn trước?
6. Nếu Pod được tạo trước khi policy enforce, nó có bị terminate?

### 17.3. Tự xây bảng dự đoán

| Request | Namespace label | `hostNetwork` | Action | Dự đoán |
|---|---|---|---|---|
| CREATE Pod | enabled | false | Deny | Policy hostNetwork cho phép |
| CREATE Pod | enabled | true | Deny | Policy từ chối |
| CREATE Pod | disabled/absent | true | Deny | Binding không match, **không có kết luận về policies khác** |
| CREATE Pod | enabled | true | Warn | Cảnh báo, không deny chỉ bởi rule Warn |
| CREATE Deployment | enabled | template true | Deny | Pod rule không match Deployment |
| GET Pod | enabled | true | Deny | Không phải operation do policy đăng ký |

### 17.4. Thay đổi rule trên giấy

Nếu tổ chức muốn cấm cả `hostPID`:

```yaml
# PSEUDO FRAGMENT của validations; yêu cầu review schema/version trước dùng.
validations:
  - expression: "!object.spec.hostNetwork && !object.spec.hostPID"
    message: "hostNetwork and hostPID must be false"
```

Hãy phân tích:

- Pod API fields mặc định boolean false ra sao và có giá trị missing không?
- Có nên tách thành hai messages dễ sửa lỗi hơn?
- Template của Deployment/CronJob có được kiểm tra chưa?
- Có namespace/system exceptions đúng phạm vi?
- Việc thêm field khác có cần policy revision/rollback?

Trong cluster mục tiêu có CEL schema version khác hoặc CRDs, expressions phải được type-checked/test đúng version; không copy một string CEL chưa kiểm tra rồi enforce toàn cluster.

### 17.5. Đáp án trọng tâm

Policy definition + binding + scope + action + RBAC + resource version mới tạo security behavior cụ thể. Một policy object tồn tại mà binding không match không bảo vệ Pod. Ngược lại, một binding rộng với `Deny` có thể ngăn những system Pods cần hostNetwork trừ khi có scope/exception hợp lệ.

## 18. Lab D — Quan sát admission bằng lệnh chỉ đọc và dry-run trong sandbox

### 18.1. Điều kiện

Chỉ thực hiện khi có **cluster/namespace sandbox** được operator cấp, kubeconfig với quyền tối thiểu và Pod manifests không chứa secrets. Lab này **không** tạo MutatingWebhookConfiguration/ValidatingWebhookConfiguration/ValidatingAdmissionPolicy thật; không sửa namespace labels, không tác động workload production.

Nếu không có cluster hoặc quyền đọc admission metadata, chỉ làm Lab A–C và kết luận theo case giả định.

### 18.2. Bước D1 — Kiểm tra API access theo quyền được cấp

```bash
# Chỉ kiểm tra quyền của principal đang dùng; không thay RBAC.
kubectl auth can-i get pods -n admission-lab
kubectl auth can-i create pods -n admission-lab
kubectl auth can-i get namespace admission-lab

# Chỉ lấy metadata namespace và policy labels.
kubectl get namespace admission-lab --show-labels
```

Nếu nhận `Forbidden`, **không** mượn token cluster-admin, không impersonate user khác trái phép và không sửa RoleBinding. Xin sanitized evidence từ platform owner hoặc chuyển sang lab offline.

### 18.3. Bước D2 — Quan sát policy registrations ở mức metadata

Chỉ với quyền đọc cluster-scoped resources:

```bash
# Chỉ liệt kê tên; không dump certificate bundle hoặc full configs.
kubectl get mutatingwebhookconfigurations -o name
kubectl get validatingwebhookconfigurations -o name
kubectl get validatingadmissionpolicies -o name
kubectl get validatingadmissionpolicybindings -o name
```

Một cluster version/distribution không hỗ trợ ValidatingAdmissionPolicy v1 có thể trả lỗi resource type; không suy “cluster không có admission” từ đó. PodSecurity, ResourceQuota và các controllers tích hợp có thể vẫn hoạt động.

Khi được phân quyền và có một policy name được platform owner giao:

```bash
# Trường chỉ đọc, không lấy CEL policy/params ngoài phạm vi.
kubectl get validatingadmissionpolicy POLICY_NAME \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.failurePolicy}{"\n"}'

kubectl get validatingadmissionpolicybinding BINDING_NAME \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.policyName}{"\t"}{.spec.validationActions}{"\n"}'
```

**Giới hạn:** Danh sách có policy không chứng minh policy match một request. Cần đọc resourceRules, namespace selectors, binding matchResources, operations và effective admission behavior qua dry-run/sandbox tests.

### 18.4. Bước D3 — Tạo manifest hợp lệ để thử dry-run

```yaml
# pod-safe.lab.yaml — KHÔNG có credentials, không tạo workload ở lab mức này.
apiVersion: v1
kind: Pod
metadata:
  name: dryrun-safe-demo
  namespace: admission-lab
spec:
  automountServiceAccountToken: false
  hostNetwork: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: pause
      image: registry.k8s.io/pause:3.10
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

**Lưu ý:** Container image tag chỉ để dry-run syntax/admission trong sandbox, không pin digest nên không phải production deployment. Nếu cluster có policy registry/digest, dry-run có thể deny đúng chính sách đó.

### 18.5. Bước D4 — So sánh client và server dry-run

```bash
# Không gửi request tạo resource tới API server ở nhánh client dry-run.
kubectl create --dry-run=client -f pod-safe.lab.yaml -o yaml

# Gửi tới API server (cần RBAC và webhook dry-run support),
# nhưng yêu cầu KHÔNG persist Pod.
kubectl create --dry-run=server -f pod-safe.lab.yaml -o yaml
```

**Khác nhau:**

- Client dry-run: schema/client validation theo khả năng và phiên bản; không kiểm tra admission cluster.
- Server dry-run: API server có thể thực hiện defaulting, mutation, admission/policy, schema validation; trả object dự kiến, **không persist** resource.
- Server dry-run vẫn cần identity/quyền; webhook không hỗ trợ dry-run có thể làm request bị từ chối.
- Output có thể chứa injected metadata/sidecar, internal paths hoặc sensitive env nếu manifest chứa secret literals; mẫu trên không có secrets. Không paste full output vào public ticket.
- Server dry-run không scheduler, image pull, network CNI hoặc chạy container.

Nếu sandbox chưa được cấu hình policy `hostNetwork`, Pod safe được accept không chứng minh policy chặn hostNetwork=true.

### 18.6. Bước D5 — Fixture vi phạm để đánh giá policy scope

```yaml
# pod-hostnetwork.lab.yaml — chỉ dùng dry-run khi platform owner cho phép.
apiVersion: v1
kind: Pod
metadata:
  name: dryrun-hostnetwork-demo
  namespace: admission-lab
spec:
  hostNetwork: true
  restartPolicy: Never
  containers:
    - name: pause
      image: registry.k8s.io/pause:3.10
```

Chỉ khi cluster sandbox cho phép server dry-run và có policies được xác minh:

```bash
kubectl create --dry-run=server -f pod-hostnetwork.lab.yaml -o yaml
```

Nếu bị deny, xác định **controller/policy nào** chặn (PodSecurity, ValidatingAdmissionPolicy, external webhook, namespace policy hoặc một rule khác). Nếu được allow, không khẳng định policy không hoạt động: policy có thể không match namespace/resource, binding action chỉ Warn/Audit, hoặc policy thật kiểm tra thuộc tính khác.

**Không** thay lệnh thành `kubectl create -f ...` hoặc `kubectl apply -f ...` chỉ để có “bằng chứng deny”. Bài này không yêu cầu tạo Pod hostNetwork trên cluster thật.

### 18.7. Bước D6 — Đọc warning/errors an toàn

Đối với response denied:

- Ghi sanitized message, resource/namespace, policy ID nếu có, timestamp.
- Xác định status code và giai đoạn (RBAC, schema, PSA, webhook, quota).
- Kiểm tra webhook endpoint status **qua platform owner**, không dùng curl đến private service với credentials.
- Không ghi kubeconfig/Authorization headers hoặc ServiceAccount token trong bài nộp.
- Không tự đổi namespace label để bypass selector.

### 18.8. Bảng kết quả nộp

| Kiểm tra | Output cần lưu | Giới hạn |
|---|---|---|
| `kubectl auth can-i` | yes/no cho exact action/namespace | Không chứng minh admission policy |
| Namespace labels | Labels và owner redacted | Label có thể bị thay trong tương lai |
| Admission registrations | Names/policy IDs, version | Tồn tại không nghĩa match hay healthy |
| Client dry-run | Pass/fail syntax | Không gọi server admission |
| Server dry-run | Allowed/denied/warn, mutation metadata | Không persist hoặc chạy Pod |
| Live controller status (nếu đã có workload lab) | Sanitized conditions/events | Cần phân biệt Pod admission với runtime |

## 19. Lab E — Tabletop webhook outage, mutation conflicts và rollback

### 19.1. Bối cảnh

Một organization có:

```text
Namespaces: dev, staging, production, platform-ops
Mutating webhook:
  adds observability sidecar to selected Pods
Validating webhook:
  denies unknown image registries
Pod Security Admission:
  staging enforce=baseline; production enforce=restricted
CEL policy:
  denies hostNetwork=true for standard apps

Incident:
  webhook TLS certificate expired
  Validating webhook failurePolicy=Fail
  Deployment rollouts start failing
  Existing production Pods are still running
```

Không có quyền hoặc yêu cầu nào để sửa cluster; lab là tabletop trên giấy.

### 19.2. Câu hỏi cho học viên

1. Vì sao existing Pods vẫn chạy trong khi ReplicaSet không tạo được Pod mới?
2. Lỗi sẽ xuất hiện trước hay sau API storage khi `CREATE Pod`?
3. Làm sao phân biệt failure do TLS và explicit policy denial?
4. Tác động nếu security team tạm chuyển `failurePolicy: Ignore`?
5. Có thể giảm downtime bằng HA/cert automation mà không bỏ policy không?
6. Nếu webhook Fail cũng match chính Pods của webhook service, có self-dependency không?
7. Một mutating webhook inject sidecar không idempotent có thể gây gì khi reinvocation?
8. Trong thời gian fail-open, có tài nguyên nào đã bypass validation cần audit lại?
9. Quyền nào được phép thay webhook configs/namespace labels?
10. Khi nào có thể kết luận incident được khắc phục?

### 19.3. Kế hoạch phản ứng đề xuất

**P0 — Nhận biết:** Ghi exact webhook name, request error, namespace, operation, timestamps, latency metrics và production rollout impact.

**P1 — Khoanh vùng:** Xác minh webhook TLS/SAN/CA expiry, Service/EndpointSlice, Pods/readiness, API server reachability và failurePolicy/rules.

**P2 — Khôi phục bình thường:** Ưu tiên rotation/redeployment certificate đúng trust chain, phục hồi endpoint/replicas qua change process; không xóa webhook config toàn cluster.

**P3 — Break-glass nếu cần:** Có owner/approver/expiry và scope hẹp, đánh giá rủi ro fail-open; ghi mọi request có khả năng bypass.

**P4 — Verification:** Thử canary dry-run trong sandbox, một request allow và một deny theo policy, quan sát latency, cert validity và controller recovery.

**P5 — Postmortem:** Audit changes trong khoảng mất policy, xác minh resource drift, bổ sung cert expiry alerts và stress/rollback test.

### 19.4. Bảng quyết định Fail/Ignore

| Trường hợp | Ưu tiên thường gặp | Vì sao |
|---|---|---|
| Webhook kiểm tra image signature bắt buộc | Fail, với HA/runbook | Bypass có thể cho image không tin cậy |
| Webhook chỉ thêm optional non-sensitive label | Có thể Ignore, có monitoring | Availability quan trọng hơn metadata phụ |
| Sidecar security thiết yếu cho outbound auth | Không thể chọn Ignore mù quáng | Pod thiếu sidecar có thể giảm security posture |
| Optional telemetry sidecar | Cân nhắc theo business impact | Fail làm cản API writes, Ignore thiếu telemetry |
| PSA restricted built-in | Policy/modes khác failurePolicy của external webhook | Không dùng webhook failurePolicy để mô tả PSA |

Không có lựa chọn “đúng cho mọi cluster”; risk owner phải chấp nhận tradeoff và có plan.

### 19.5. Đầu ra tabletop

Một incident timeline, bảng dependency graph, root-cause hypotheses, lựa chọn containment/failPolicy có phê duyệt, test plan cho allowing/denying và kế hoạch audit resources tạo trong thời gian fail-open.

## 20. Kiểm thử kỹ thuật: đừng chỉ thử một Pod hợp lệ

### 20.1. Các dimensions cần bao phủ

| Dimension | Positive test | Negative/edge test |
|---|---|---|
| Identity/RBAC | Authorized SA create hợp lệ | Unauthorized actor bị RBAC deny trước admission |
| Mutation | Default label/sidecar đúng một lần | Reinvocation không nhân đôi sidecar |
| Validation | Pod đúng policy được allow | Pod `privileged/hostNetwork` bị deny |
| Scope | Namespace managed được match | Namespace exempt/unknown có hành vi đúng chủ đích |
| Resource kind | Pod CREATE được kiểm tra | Deployment template và Pod con được đánh giá đúng |
| Subresources | Rule bảo vệ đúng operation | `pods/ephemeralcontainers`/`pods/exec` được review riêng |
| Version | API version đã đăng ký | Converted version/matchPolicy |
| Dry-run | Server dry-run phản hồi đúng | Webhook sideEffects config sai bị phát hiện |
| FailurePolicy | Webhook healthy ra quyết định | Timeout/TLS failure chọn Fail/Ignore đúng |
| Performance | p95/p99 latency đạt SLO | Burst rollout và external service slow |
| Supply chain | Signed image được cho phép | Untrusted/unsigned image bị chặn khi policy có tích hợp thật |
| Runtime | Pod admitted và healthy | Image pull/CSI errors không bị nhầm admission |

### 20.2. Khi nào phải rollback policy?

Các tín hiệu:

- Admission error rate tăng đột biến sau policy rollout.
- Controllers quan trọng không tạo được Pods do rule match quá rộng.
- Mutation làm thiếu app mount/sidecar hoặc phá securityContext hợp lệ.
- Latency API writes vượt SLO.
- Policy binding áp nhầm namespace/tenant.
- Webhook TLS/endpoint fail và không có recovery capacity.
- ValidatingAdmissionPolicy expression/type errors trên resource versions.

Rollback phải có scope/approver. Có thể rollback policy revision/binding/actions hoặc phục hồi endpoint; không mặc định “delete toàn bộ ValidatingWebhookConfiguration” vì có thể gỡ các guardrails không liên quan.

### 20.3. Mutation drift trước và sau admission

Ví dụ khác biệt cần review:

```text
Source Pod:
  containers: [api]
  volumes: [data]
  automountServiceAccountToken: false

Admitted Pod:
  containers: [api, mesh-proxy]
  volumes: [data, proxy-config, projected-identity]
  automountServiceAccountToken: false

Question:
  projected-identity có serviceAccountToken không?
  audience, TTL, container mount nào?
  mesh-proxy có permissions và policy scope đúng không?
  validator kiểm tra securityContext của cả hai containers chưa?
```

**Đặt `automountServiceAccountToken: false` không tự loại bỏ token volume khai báo/injected thủ công.** Admission security review phải nhìn final Pod, không chỉ source field.

### 20.4. Kiểm tra object update và server-side apply

`kubectl apply` có thể tạo object mới hoặc cập nhật object đang tồn tại; server-side apply qua PATCH có thể được API server xử lý tương ứng với **CREATE hoặc UPDATE** trong admission semantics. Vì vậy:

- Đừng chỉ test CREATE nếu policy cần kiểm soát UPDATE.
- Đừng chỉ test UPDATE nếu tạo mới có defaulting khác.
- Xem field ownership/managedFields/conflicts khi dùng server-side apply.
- Check webhook idempotence với repeated apply.
- Không sửa Pod immutable fields trực tiếp chỉ để chứng minh policy, vì request có thể bị API validation từ chối trước/ngoài expected rule.

### 20.5. Regression tests khi nâng cấp Kubernetes

Một Kubernetes/CSI/CNI/policy-engine upgrade có thể thay:

- API versions, validation/defaulting và CEL type checking.
- PSA PSS versions/requirements.
- Admission webhook matching/reinvocation behavior trong phạm vi tài liệu.
- Workload controller generated Pod shape.
- Token injection/ServiceAccount admission.
- Runtime restrictions làm Pod đã được admit nhưng không chạy.

Phải test bằng staging cluster version tương ứng, pin policy versions khi cần và có release notes/rollback. Không copy behavior từ cluster khác rồi coi như chuẩn.

## 21. Troubleshooting: tìm đúng giai đoạn gây lỗi

### 21.1. Ma trận triệu chứng

| Triệu chứng | Giai đoạn/nguồn có thể | Kiểm tra an toàn |
|---|---|---|
| `Unauthorized` khi `kubectl apply` | Authentication/kubeconfig/token | Principal, issuer, expiry, endpoint; **không in token** |
| `Forbidden: cannot create pods` | RBAC/authorization | `kubectl auth can-i` và RoleBinding theo namespace |
| `admission webhook denied the request` | Validating webhook trả deny | Policy name, status/message, object field và owner |
| `failed calling webhook` | HTTPS/network/TLS/endpoint/timeout | Webhook name, service/endpoints, CA/cert, timeout |
| `context deadline exceeded` trong webhook call | Timeout/latency/availability | p95/p99, service load, dependency timeout |
| `x509: certificate ...` | TLS trust/SAN/expiry mismatch | CA bundle, cert lifecycle, service DNS name |
| `no endpoints available for service` | Webhook Service/Pods not ready | EndpointSlice, readiness, deployment status |
| `no matches for kind` | API version/schema/CRD chưa có | Kubernetes version, CRDs, discovery |
| `unknown field` hoặc `Invalid value` | Schema/object validation | YAML schema, resource version, field placement |
| `exceeded quota` | ResourceQuota | Quota usage/limits, namespace owner |
| `violates PodSecurity` | PSA/PSS mode & version | Namespace labels, Pod/sidecar securityContext |
| CEL expression evaluation error | VAP expression/schema/field missing | Policy/binding version, type checking, failPolicy |
| CREATE Deployment success, no Pods | Pod CREATE denied hoặc reconcile/scheduler failure | Deployment conditions, ReplicaSet events, Pod admission |
| Pod Running nhưng image không từ registry approved | Policy matcher/bypass/gap hoặc image rewritten | Check actual image digest, webhook rules, namespace labels |
| Mutating webhook thêm hai sidecars | Không idempotent/reinvocation conflict | Admitted Pod, webhook logs (sanitized), JSONPatch |
| `--dry-run=client` pass nhưng server deny | Client không chạy admission server | Server dry-run trong sandbox, policy/namespace scope |
| `--dry-run=server` bị từ chối “dry-run unsupported” | Webhook `sideEffects`/version | Config review, server/provider behavior |
| Policy Deny không chạy ở namespace khác | `namespaceSelector`/Binding match | Labels, matchResources, exceptions |
| Policy có `failurePolicy: Ignore`, webhook down mà Pod được tạo | Fail-open path | Audit resources tạo khi outage và giảm grants |
| Pod bị từ chối sau webhook upgrade | Policy behavior/schema/CA version regression | Compare configs/versions, staged rollback |
| Existing Pod vẫn privileged sau bật PSA | Admission không hồi tố | Inventory/migration/approved rollout |
| `pods/exec` vẫn được phép dù Pod CREATE policy strict | CONNECT subresource/RBAC scope | RBAC for pods/exec, webhook matching, runtime controls |
| Tạo Pod từ static manifest trên node bỏ qua policy | Kubelet static Pod path | Node/admin control, static Pod audit, runtime |
| ImagePullBackOff sau khi Pod admitted | Registry/auth/network ở runtime | kubelet events, imagePullSecrets, registry permissions |
| PVC mount timeout sau khi Pod admitted | CSI/storage/runtime | CSI events, volume mapping, encryption/key IAM |

### 21.2. Dùng response message để phân tầng

Khi có lỗi:

1. **Client có tới API server không?** DNS/TLS/network trước auth.
2. **Authn có thành công?** Caller/SA/kubeconfig.
3. **RBAC có quyền đúng GVR/operation/namespace không?**
4. **Một admission controller cụ thể có từ chối?** Message/webhook name/policy ID/PSA version.
5. **Webhook call error hay explicit denial?** `Fail/Ignore` chỉ liên quan xử lý call errors.
6. **Schema/storage conflict?** Invalid field, immutable field, resourceVersion conflict.
7. **Nếu persisted, controller/scheduler/kubelet có vấn đề gì?**

Không kết luận chỉ từ HTTP code: các triển khai/các lỗi admission có thể được bọc bằng `Forbidden`, `InternalError` hoặc thông điệp khác theo API server/version/proxy. Đọc **message và request context**.

### 21.3. Quan sát metadata không cần Secret/token

Trong sandbox có quyền đọc:

```bash
# Chỉ kiểm tra quyền hiện tại, không sửa RoleBinding.
kubectl auth can-i create pods -n admission-lab

# Xem điều kiện của deployment cụ thể và workload state.
kubectl get deployment DEPLOYMENT_NAME -n admission-lab \
  -o jsonpath='{.metadata.name}{"\t"}{.status.conditions}{"\n"}'

# Events có thể chứa metadata nội bộ; xem trong phạm vi được cấp.
kubectl get events -n admission-lab --sort-by=.lastTimestamp
```

Nếu thiếu quyền, yêu cầu platform owner cung cấp sanitized evidence. Không dùng `kubectl get secrets -A -o yaml` hoặc dump webhook AdmissionReview full objects để debug policy.

### 21.4. Các nguồn telemetry

**API server** (theo monitoring/exporter version):

- Admission webhook latency distribution, theo webhook name/operation nếu có.
- Admission webhook rejection/error counts.
- API request duration/error rates/response codes.
- Audit events với request user, GVR, namespace, decision/status.

**Webhook service:**

- HTTPS request availability, certificate expiry, readiness.
- AdmissionReview parse/validation errors.
- Policy evaluation latency, decision allow/deny, policy revision.
- Reinvocation/idempotence anomalies.

**Controllers/Pods:**

- Deployment/ReplicaSet/Job conditions và Events.
- Controller retries/failed create.
- Scheduler/node/runtime events sau admission.

Tên metrics cụ thể (ví dụ `apiserver_admission_webhook_admission_duration_seconds`) cần được xác minh theo Kubernetes version/managed provider. Đừng hardcode một metric name rồi coi missing metric là chứng minh không có webhook.

### 21.5. Phân biệt policy denial với webhook outage

| Dấu hiệu | Policy denial hợp lệ | Webhook call error |
|---|---|---|
| HTTPS webhook có trả AdmissionReview hợp lệ? | Có | Không hoặc response invalid |
| `response.allowed` | `false` | Không có quyết định hợp lệ |
| Policy message | Có, cụ thể field/rule | TLS/timeout/connection/error |
| `failurePolicy: Ignore` | Không biến explicit deny thành allow | Có thể bỏ qua call error |
| Cần sửa gì? | Manifest/policy exception nếu justified | Endpoint, CA, TLS, timeout, HA, network |

Một lỗi network không nên được “sửa” bằng thay field `hostNetwork`; một policy denial không nên được “sửa” bằng tăng timeout hoặc restart webhook server.

### 21.6. API server upgrade và schema errors

Khi webhook đăng ký `admissionReviewVersions: ["v1"]` nhưng server chỉ xử lý response sai version hoặc missing required fields, API server có thể coi là lỗi. Với VAP, CEL expression dựa trên field đã thay đổi API version có thể lỗi evaluation. Cần:

- Kiểm tra compatibility matrix Kubernetes/webhook/chart version.
- Chạy integration tests trên staging.
- Giữ sample AdmissionReview v1 fixtures đã cập nhật.
- Test API versions/CRDs conversion và matchPolicy.
- So sánh policy revision/cert configs.
- Có rollback trước khi cutover.

Không downgrade cluster hoặc bỏ validation production theo cảm tính để tránh một schema error.

## 22. Incident response: admission bị bypass, thay đổi trái phép hoặc outage

### 22.1. Những sự cố khác nhau

| Loại | Ví dụ | Rủi ro chính |
|---|---|---|
| Policy bypass | Namespace label bị sửa khiến webhook không match | Privileged/unapproved workloads được tạo |
| Webhook compromise | Attacker sửa webhook server code hoặc certificate | Cho phép/mutate sai theo attacker |
| Webhook outage | TLS expired, Service endpoints unavailable | Deployment/upgrade gián đoạn nếu Fail |
| Fail-open window | Ignore khi service down | Các resource không được kiểm tra policy critical |
| Mutation regression | Sidecar injection thêm quyền cao/volume token | Mở rộng blast radius và identity exposure |
| Policy misconfiguration | CEL Deny all hoặc match system namespaces | Outage của add-ons/controllers |
| Incomplete scope | Pod CREATE policy bỏ subresource/update | Một số đường không được kiểm soát |
| Runtime compromise | Container bị RCE sau admit | Admission không phát hiện hành vi tại runtime |

### 22.2. Runbook 10 bước

1. **Phát hiện:** Audit webhook config changes, policy violation, API errors, deployment delays, privileged Pods hoặc drift.
2. **Phân loại:** Confidentiality/integrity/availability; outage hay unauthorized change?
3. **Xác định phạm vi:** Policy names, namespace labels, operations/GVR, admission controller, cluster version, tids/request IDs.
4. **Containment:** Hạn chế quyền thay policy, khoanh vùng workloads/namespace; không xóa webhook production khi chưa review.
5. **Bảo toàn chứng cứ:** Git/IaC revisions, audit records, webhook decision metadata, cert hashes/IDs, admitted Pod specs đã redacted.
6. **Khôi phục đường control:** Cert rotation/service recovery hoặc rollback policy revision/binding có approval.
7. **Đánh giá cửa sổ bypass:** Tìm resources tạo/updated trong thời gian webhook fail-open hoặc label scope bị sửa.
8. **Remediate resources:** Review image/RBAC/Pod security/runtime; sửa hoặc thay workloads qua change process.
9. **Xác minh:** Canary dry-run allow/deny, health/latency metrics, controller rollouts và resource drift.
10. **Postmortem:** Làm rõ root cause, dependency graph, missing tests, alert/ownership/exception expiry và preventive controls.

### 22.3. Nếu namespace label bị sửa để né policy

Xem:

- Ai có `patch/update namespaces`?
- Label từ `restricted` đổi thành gì, lúc nào?
- Có controller/automation thay labels định kỳ không?
- Trong khoảng bị bypass có Pods mới nào được tạo, images nào và SA nào?
- Các Pods đó có `privileged`, hostPath, `hostNetwork`, serviceAccount token hay image registry lạ?
- Có audit/controller logs xác minh reads/writes không?

Containment có thể gồm khôi phục label qua owner approval, giảm RBAC và tạm dừng deployment path bị compromise. **Chỉ sửa label không thu hồi Pod đã tạo trong cửa sổ bypass**; cần inventory/remediation.

### 22.4. Nếu webhook server bị chiếm

Server có thể:

- Luôn trả `allowed: true` cho requests vi phạm.
- Mutate Pod để thêm credential volume/privileged container.
- Exfiltrate metadata/request objects nó nhận nếu match nhạy cảm.
- Từ chối hàng loạt requests gây denial of service.

Thực hiện:

1. Cô lập/giới hạn webhook server và rotation credentials/cert theo incident commander.
2. Bảo vệ API server continuity bằng phương án recovery đã duyệt.
3. So sánh webhook image digest, deployment configs, CA bundle, policy revision với approved baseline.
4. Review resources đã admission khi server compromise.
5. Kiểm tra Secret exposure nếu webhook match Secret objects.
6. Reconcile các Pods bị mutate trái phép và điều tra token exfiltration.

Không công khai full AdmissionReview hoặc raw Secrets trong forensic report.

### 22.5. Sau fail-open cần backfill checks

Ví dụ webhook signature policy dùng `Ignore` trong outage:

```text
Outage interval: T1 -> T2
Affected namespaces: production and staging
Affected operations: CREATE Pods
Evidence:
  API audit CREATE requests
  Deployment/ReplicaSet revisions
  Image digest/inventory
  Policy service health timeline
Action:
  Re-validate images against trusted provenance
  Identify untrusted Pods created in window
  Quarantine/rollout as approved, investigate access
```

Không thể đơn giản “retry admission cho all existing Pods” bằng một flag; policy không hồi tố tự động. Dùng inventory/audit/controller reconciliation hoặc admission policy tooling để đánh giá lại, trong ranh giới quyền và change control.

### 22.6. Không xóa toàn bộ admission security để khôi phục

Một lệnh phá cấu hình admission cluster-scoped có thể khiến:

- App containers privileged, hostPath, unsigned images được tạo.
- Namespace tenant mất guardrails.
- Auditing/sidecar injection/identity controls thay đổi.
- Khó truy vết policy nào đã bị gỡ và khi nào.

Break-glass phải có scope hạn chế, approver, thời hạn, immutable audit và kế hoạch khôi phục, thay vì chỉ “tắt hết để deploy kịp”.

### 22.7. Mẫu incident record không có secrets

```yaml
# DOCUMENTATION FIXTURE — không phải Kubernetes/incident API thực.
incident_id: ADMISSION-LAB-IR-001
type: webhook-tls-outage
cluster: sandbox-cluster
webhook: pods.validate.example.invalid
policy_scope: "namespaces labeled admission-lab=enabled"
first_failure: "2026-12-14T09:00:00Z"
failure_policy: Fail
affected_actions:
  - CREATE-pods
  - UPDATE-pods
suspected_root_cause: expired-webhook-server-certificate
containment: approved-platform-recovery
evidence:
  - "sanitized-api-request-ids"
  - "webhook-service-health"
  - "certificate-expiration-metadata"
verification:
  - "dryrun-safe-pod-allowed"
  - "dryrun-hostnetwork-pod-denied"
  - "api-latency-returned-to-baseline"
owner: platform-security
status: investigating
```

Mọi thời gian, endpoint và status là **fixture giả**, không thể dùng như bằng chứng incident thật.

## 23. Mười bốn tình huống thực tế: hiểu đúng giai đoạn và nguyên nhân

### Tình huống A — RBAC từ chối trước khi webhook được gọi

Một developer nhận `Forbidden: cannot create resource pods` và yêu cầu webhook security “cho phép tài khoản ngoại lệ”.

**Phân tích:** Authenticated user không có quyền `create pods`. Authorization kết thúc request trước admission; validating webhook **không thể override RBAC deny**.

**Xử lý:** Review Role/RoleBinding và nhu cầu thật theo least privilege, không cấp cluster-admin. Nếu cần tạo Pod, người quản trị authorization cấp đúng verb/resource/namespace; sau đó Pod admission vẫn phải kiểm tra spec.

### Tình huống B — Deployment accepted nhưng Pods bị deny

GitOps apply Deployment thành công; rollout không đạt replicas. ReplicaSet events ghi Pod bị từ chối vì hostNetwork.

**Phân tích:** Admission của Deployment CREATE và Pod CREATE là **hai requests khác nhau**. Pod-only webhook/CEL policy kiểm tra Pod do ReplicaSet tạo, không bắt buộc chặn Deployment template ngay lúc source được apply.

**Xử lý:** Review ReplicaSet/Deployment conditions/events và Pod template; bổ sung CI render+validate hoặc policy cho controller templates nếu cần, giữ Pod admission để chặn mọi Pod creation paths.

### Tình huống C — Sidecar mutation làm Pod vi phạm restricted

App Pod ban đầu không privileged. Một mutating webhook thêm sidecar có `privileged: true`; validating policy/PSA restricted từ chối Pod.

**Phân tích:** Validator phải kiểm tra **final mutated object**, gồm containers vừa được inject. Một source linter chỉ xem app container có thể bỏ sót.

**Xử lý:** Sửa sidecar injector để dùng securityContext phù hợp hoặc xin exception hẹp nếu thực sự cần, test admission với cả main/init/sidecar containers. Không hạ `restricted` cho toàn namespace.

### Tình huống D — Webhook TLS expired làm gián đoạn rollout

Webhook quan trọng có `failurePolicy: Fail`. Certificate hết hạn, API server báo `x509` khi CREATE Pod.

**Phân tích:** Không có valid webhook decision vì TLS handshake thất bại; API server xử lý call error theo fail-closed. Existing Pods có thể vẫn chạy.

**Xử lý:** Khôi phục cert/CA/service trust theo change process; thêm cert expiry metrics, HA, canary dry-run, audit các failed requests. Không xóa webhook configuration toàn cluster như workaround mặc định.

### Tình huống E — Fail-open bỏ qua policy khi webhook chết

Image signature validating webhook đặt `failurePolicy: Ignore`. Service down vài phút, có Pods dùng image digest không được allowlist.

**Phân tích:** `Ignore` cho phép API server tiếp tục khi webhook call lỗi; **không** có nghĩa image thực sự đã được xác minh. Các admission controls khác vẫn có thể chặn.

**Xử lý:** Xác định outage window và audit Pods/image digests tạo trong thời gian đó; đánh giá nguồn/signatures và thay resources trái policy. Sửa HA/failure policy theo risk owner.

### Tình huống F — Object label làm webhook không match

Webhook chỉ kiểm tra Pods có label `security.example.invalid/validate=true`. Tenant xóa label khỏi Pod manifest và không còn bị kiểm tra.

**Phân tích:** `objectSelector` lấy label từ resource có thể do requester điều khiển, tạo opt-out. Đó là design risk cho mandatory security rules.

**Xử lý:** Dùng namespace/identity scope được quản trị, protect policy labels và không tin unvalidated user opt-in. Negative test case thiếu label.

### Tình huống G — Namespace label được thay để né admission

Một actor có `update namespaces` bỏ label `admission-lab=enabled`; webhook không được gọi cho Pods trong namespace đó.

**Phân tích:** Scope label là security-control input, có thể bị sửa khi không bảo vệ authorization/admission/audit.

**Xử lý:** Giới hạn quyền sửa namespace labels, monitor changes, xét resource creations trong bypass window, khôi phục baseline và review owner exceptions.

### Tình huống H — CEL policy tồn tại nhưng không có Binding

`kubectl get validatingadmissionpolicies` hiển thị policy cấm `hostNetwork`, nhưng Pods hostNetwork vẫn tạo được ở sandbox.

**Phân tích:** Có thể policy chưa được bind, Binding chỉ `Warn`/`Audit`, namespace selector không match, operations không match hoặc một nguyên nhân khác. **Policy definition alone does not enforce.**

**Xử lý:** Review Policy/Binding, `validationActions`, `matchResources`, Kubernetes version và actual admitted Pods. Không sửa cluster-scoped objects trong lab.

### Tình huống I — Pod Security Admission chỉ ở `warn`

Namespace có `pod-security.kubernetes.io/warn=restricted`, nhưng không có `enforce` restricted tương ứng. Developer thấy warning rồi Pod vẫn được tạo.

**Phân tích:** `warn` nhằm thông báo; nó không tự từ chối request. Một admission controller khác có thể deny, nhưng không được suy from warning.

**Xử lý:** Đo warning coverage, sửa workloads/sidecars, rollout enforce theo owner phê duyệt, có pinned policy version và exception cho system components phù hợp.

### Tình huống J — Client dry-run pass, server dry-run fail

`kubectl create --dry-run=client` không báo lỗi; `--dry-run=server` bị từ chối vì PSA hoặc validating webhook.

**Phân tích:** Client dry-run không đi qua authentication/authorization/admission thật của API server. Server dry-run đi qua các bước phù hợp mà không persist resource.

**Xử lý:** Đọc sanitized policy error, kiểm tra namespace/SA/field, sửa manifest. Đừng tuyên bố client validation đủ chứng minh compliance.

### Tình huống K — Sidecar được inject hai lần

Một mutating webhook luôn append sidecar mỗi khi được gọi. Sau thay đổi platform webhook chain/reinvocation, Pod xuất hiện duplicate named containers/volume conflicts và bị API validation từ chối.

**Phân tích:** Mutator không idempotent, dựa vào “chỉ gọi đúng một lần”. Mutation ordering không nên làm hợp đồng cứng.

**Xử lý:** Kiểm tra container/volume đã có trước JSONPatch, quản lý ownership of injected fields, test repeated mutation và validation final object. Rollback mutator version nếu cần.

### Tình huống L — Existing privileged Pods vẫn chạy sau policy

Security team bật PSA restricted hôm nay; Pods privileged từ tuần trước chưa bị xóa.

**Phân tích:** Admission thường áp lên new requests, không tự retroactively restart/terminate Pods. Controllers có thể bị chặn tạo replacement Pods nếu template cũ.

**Xử lý:** Inventory/approve exceptions/remediate legacy workloads, test new Pods và rollout an toàn, không dùng admission policy như bộ dọn tự động.

### Tình huống M — Static Pod không đi qua CREATE Pod admission

Một admin có quyền trên node thêm manifest vào static Pod path của kubelet. Workload chạy dù namespace admission policy cấm cấu hình tương tự.

**Phân tích:** Static Pods do kubelet quản lý từ host, **không yêu cầu CREATE Pod API thông thường để chạy**, nên Admission Pod CREATE không là boundary cho node admin. Mirror Pod trên API không thay sự thật đó.

**Xử lý:** Host access controls, kubelet/static Pod directory protection, node security monitoring, RBAC/OS permissions và policy quản trị node. Không quảng cáo admission chống mọi thao tác root host.

### Tình huống N — Policy match Pods CREATE nhưng không match subresource

Một tổ chức dùng webhook chỉ đăng ký `pods`/`CREATE` rồi tuyên bố đã kiểm soát mọi đường chạy process. Developer có `pods/exec` hoặc `pods/ephemeralcontainers` quyền phù hợp.

**Phân tích:** CREATE Pod admission không tự bao phủ CONNECT/UPDATE subresources. Đường exec/ephemeral container và runtime access cần review riêng theo API semantics.

**Xử lý:** Giới hạn RBAC subresources, audit, áp PSA/admission matching phù hợp với threat model, kiểm tra actual runtime. Không xem Pod spec đã pass là “không ai chạy thêm code được”.

## 24. Mười lăm bài tập tự đánh giá

### Bài tập 1 — Vẽ luồng request theo ba tầng

Một CI pipeline gọi `kubectl apply -f deployment.yaml`. Vẽ luồng:

- User identity/authentication.
- RBAC authorization.
- Mutating/validating admission.
- API validation và persist.
- Deployment/ReplicaSet controller tạo Pods.
- Scheduler/kubelet/runtime chạy container.

Chỉ rõ **hai request admission khác nhau** cho Deployment và Pod con.

### Bài tập 2 — Phân loại 401, 403, policy deny và image pull

Với các error messages “unauthorized”, “user cannot create pods”, “admission webhook denied” và “ImagePullBackOff”, xác định tầng xử lý, owner sửa lỗi và những thay đổi **không** nên thử (ví dụ cluster-admin để chữa image pull).

### Bài tập 3 — Phân biệt mutating và validating

Một yêu cầu bảo mật cần:

1. Tự thêm owner label.
2. Chặn privileged containers.
3. Chặn image registry ngoài allowlist.
4. Cảnh báo nếu thiếu annotation vận hành.

Phân loại control phù hợp, trường hợp cần webhooks/CEL/CI, và vì sao validating policy phải thấy final mutated Pod.

### Bài tập 4 — Review AdmissionReview response

Một webhook trả `allowed: false` nhưng `response.uid` khác `request.uid`; một webhook khác trả allowed true nhưng patchType JSONPatch không hợp lệ.

Hãy giải thích vì sao response phải khớp request và well-formed; dự đoán hướng xử lý lỗi theo `failurePolicy`, audit và các bước debug không in raw secrets.

### Bài tập 5 — Thiết kế webhook match rules

Viết một rule (trên giấy) chỉ match:

- `CREATE`/`UPDATE` Pods ở namespace có label managed.
- Core API `v1`.
- Phạm vi namespaced.

Giải thích điều gì **không match**: Deployment, GET Secrets, pods/exec, namespace không label. Nêu cách bổ sung kiểm tra template trong CI.

### Bài tập 6 — `objectSelector` bypass

Security webhook opt-in nếu Pod có label `validate=true`. Developer bỏ label, Pod được tạo.

Hãy thiết kế scope control không để tenant tự opt-out, phân quyền namespace labels và các negative tests cần thêm.

### Bài tập 7 — Native ValidatingAdmissionPolicy/CEL

Dùng policy mẫu `lab-deny-host-network`:

1. Giải thích `matchConstraints` và `validations.expression`.
2. Viết lý do vì sao cần Binding.
3. So sánh `Deny`/`Warn`/`Audit`.
4. Dự đoán kết quả Pod hostNetwork=true ở namespace có/không có label.
5. Nêu giới hạn khi muốn xác minh image signature bằng CEL.

### Bài tập 8 — Pod Security Admission

Một namespace đặt `warn=restricted`, `audit=restricted` nhưng `enforce=baseline`. Hãy giải thích ba mode, behavior Pod vi phạm Restricted nhưng đạt Baseline, nguy cơ chuyển enforce quá nhanh và lý do nên pin/check PSS version.

### Bài tập 9 — `failurePolicy` và availability

Đặt hai webhook:

- Webhook A xác minh image signature critical.
- Webhook B thêm optional telemetry label.

Đề xuất Fail/Ignore, timeout, replicas, readiness, TLS rotation, break-glass, metrics và lý do business/security cho từng lựa chọn.

### Bài tập 10 — Dry-run

Giải thích khác nhau giữa `--dry-run=client` và `--dry-run=server`. Nếu cả hai pass, có chắc Pod sẽ chạy không? Vì sao dry-run webhook `sideEffects` phải được khai báo trung thực?

### Bài tập 11 — Mutating sidecar và credential injection

Source Pod có `automountServiceAccountToken: false`, sau admission có sidecar và projected token volume.

Hãy lập checklist review volume source, token audience, TTL, mount ở container nào, RBAC/cloud workload identity và validating policy scope. Không đọc token.

### Bài tập 12 — Controller reconciliation và policy error

Deployment object tồn tại nhưng không có Pods mới. Hãy ghi các bước kiểm tra Deployment/ReplicaSet conditions, Pod CREATE admission, quota, PSA, webhook call error, scheduler và image pull để xác định đúng giai đoạn.

### Bài tập 13 — Lab Python

Chạy `admission_flow_lab.py` trên máy lab riêng hoặc giải thích bằng tay:

1. Vì sao có 10 cases và tất cả assertions pass?
2. Vì sao case `deployment` không match policy Pods CREATE?
3. Đổi matcher để cover UPDATE, rồi cập nhật expected results.
4. Đổi `failure_policy` từ Fail sang Ignore, phân biệt call error với explicit denial.
5. Nêu 5 hành vi Kubernetes thật mà simulator **không** tái hiện.

### Bài tập 14 — Tabletop webhook outage

Viết timeline điều tra khi CA/cert webhook hết hạn khiến API writes thất bại. Phân biệt restore endpoint, break-glass và resource backfill sau fail-open. Yêu cầu một approval decision và 5 test conditions trước khi đóng incident.

### Bài tập 15 — Viết security review trước production

Một hệ thống gồm Deployment frontend, controller, CronJob, privileged CSI node agent, PSA Baseline/Restricted và image signature webhook. Hãy:

- Lập identity/RBAC/namespace scope.
- Phân biệt checks cho Pod và controller templates.
- Tạo policy matrix mutating/validating/PSA/CEL/CI/runtime.
- Chọn Fail/Ignore có lý do và HA/cert plan.
- Thiết kế exceptions có owner, approver và expiry.
- Kiểm tra TLS/AdmissionReview/selector/subresource coverage.
- Soạn test set positive/negative/dry-run.
- Ghi runbook khi webhook down hoặc Pod create denied.
- Xác định bằng chứng `PASS_CONFIG`, `PASS_ADMISSION` và `PASS_OPERATIONAL`.

**Tiêu chí chấm:** Không dùng admission như thay RBAC/runtime; không coi Deployment accepted là Pod đã chạy; không apply webhook cluster-scoped vào production để thử một rule.

## 25. Checklist thiết kế, vận hành và phê duyệt

Checklist dùng cho từng **policy, webhook, namespace scope và workload class**. “Không áp dụng” phải có lý do; “UNKNOWN” không được tính là PASS. Phân biệt các tầng `CONFIG` → `ADMISSION` → `OPERATIONAL`.

### 25.1. Threat model và ownership

- [ ] Xác định policy owner, approver và người vận hành webhook/control plane.
- [ ] Phân loại data/workload: standard app, controller, CSI/CNI, system component hay exception.
- [ ] Nêu control muốn bảo vệ gì: privileged, host access, identity token, image trust, quota, resource usage.
- [ ] Xác định attacker có thể thao tác qua GitOps, trực tiếp Kubernetes API, host/static Pod hay runtime compromise.
- [ ] Đã biết ai có quyền thay Namespace labels, webhook configs, VAP bindings và policy engine deployments.
- [ ] Không coi admission là chốt chặn duy nhất; có RBAC, runtime/host hardening và audit.
- [ ] Đã xác định downtime/false-deny/false-allow impact.
- [ ] Có security controls bù trừ cho exceptions và API paths không qua admission.

### 25.2. Kubernetes API request lifecycle

- [ ] Phân biệt authentication, authorization, admission, schema validation và persistence.
- [ ] Người review hiểu admission không override RBAC deny.
- [ ] Controller-generated Pods là requests riêng và phải test Pod admission.
- [ ] Source template và final admitted Pod đều được đánh giá khi cần.
- [ ] Existing resources không bị coi là tự retroactively sửa sau policy rollout.
- [ ] Static Pods/host changes và API read requests được bảo vệ bằng controls khác.
- [ ] Mọi operation cần được liệt kê: CREATE, UPDATE, DELETE, CONNECT, subresources.
- [ ] Không coi `kubectl apply` success đồng nghĩa container đang Running/Healthy.

### 25.3. Mutating admission

- [ ] Mutator có chủ đích rõ, thay đổi ít fields nhất.
- [ ] JSONPatch hợp lệ và idempotent, không tạo sidecars/volumes trùng khi gọi lại.
- [ ] Có test reinvocation/multiple webhook interactions.
- [ ] Không ghi persistent/external side effects khi đã khai `sideEffects: None`.
- [ ] Các labels/annotations do webhook bổ sung có owner và không override user data tùy tiện.
- [ ] Injected containers/volumes/identity tokens được phân loại bảo mật.
- [ ] Mutation và validation không mâu thuẫn, final object được kiểm tra.
- [ ] Không dựa vào webhook order tuyệt đối làm điều kiện policy.

### 25.4. Validating admission và CEL

- [ ] Rule kiểm tra đúng GVR/API versions/resource/subresource/operation.
- [ ] Namespace/object selectors không cho tenant tự bypass mandatory policy.
- [ ] `matchPolicy`/version conversion được kiểm thử.
- [ ] `matchConditions` nếu dùng được test với missing fields/errors.
- [ ] `ValidatingAdmissionPolicy` được gắn Binding đúng scope và action.
- [ ] `Deny`/`Warn`/`Audit` được dùng theo rollout stage phù hợp.
- [ ] CEL schema/type expressions được test trên Kubernetes version đích.
- [ ] Policy không đòi external lookups mà native CEL không hỗ trợ.
- [ ] Sidecars/ephemeral container cases được kiểm tra khi policy có scope tương ứng.
- [ ] Có unit/integration tests cho allow, deny, Warn/Audit và unavailable dependency.

### 25.5. Pod Security Admission (PSA)

- [ ] Namespace có `enforce`/`warn`/`audit` được định nghĩa theo workload risk.
- [ ] PSS version được ghi/pin hoặc consciously dùng latest.
- [ ] Cluster/system namespaces có exceptions chỉ theo nhu cầu được duyệt.
- [ ] Sidecar/init containers và Pod template đáp ứng profile được chọn.
- [ ] Staging warn/audit được review trước production enforce.
- [ ] Existing privileged Pods và rolling replacements được inventory.
- [ ] PSA không bị dùng như tuyên bố “image đã ký”, “RBAC an toàn” hoặc “storage mã hóa”.
- [ ] Review rollout failure modes của Deployment/StatefulSet/Job/CronJob.

### 25.6. Webhook configuration và HTTPS service

- [ ] WebhookConfiguration được version control, review và chỉ platform/security owner sửa được.
- [ ] AdmissionReview versions phù hợp với API server.
- [ ] Service/DNS/port/path/EndpointSlice và API server connectivity được kiểm tra.
- [ ] TLS certificate SAN/expiry/CA bundle hợp lệ; có rotation automation/alert.
- [ ] Webhook server có HA/capacity/topology spread/readiness theo SLO.
- [ ] Timeout budget thấp phù hợp, có p95/p99 latency và error monitoring.
- [ ] `failurePolicy` được chọn theo threat model, không copy “Ignore” vì dễ deploy.
- [ ] Có self-dependency/bootstrap exemption hẹp khi cần.
- [ ] Dry-run semantics và `sideEffects` được khai báo trung thực.
- [ ] AdmissionReview logs không chứa Secrets, token, kubeconfig, private key hoặc raw object nhạy cảm.
- [ ] Endpoint/service account và network security của webhook được harden.
- [ ] Rollback/cert recovery/break-glass được thử ở staging.

### 25.7. Scope và multi-tenancy

- [ ] Namespace label owners được kiểm soát; user không thể tự opt-out policy.
- [ ] Object selectors tránh dùng nhãn tự chọn làm mandatory security gate.
- [ ] Có baseline cho namespace mới, namespace unlabeled và API groups mới.
- [ ] Resource rules không bỏ CREATE/UPDATE/subresource cần thiết.
- [ ] Không exemption tất cả `system:*`/`kube-*` users/namespaces một cách mù quáng.
- [ ] PodSecurity policy và custom webhook không tạo conflicting requirements.
- [ ] GitOps và direct API requests được đánh giá phù hợp.
- [ ] Tenant không có quyền tạo/sửa webhook/policy/binding hoặc đổi scope labels.
- [ ] Exceptions có owner, resource/SA/namespace scope, approval, expiry và audit.

### 25.8. CI/CD và software supply chain

- [ ] Build image có SCA/CVE scan, SBOM và vulnerability remediation process.
- [ ] Image digest/provenance/signature policy được xác định theo data/risk class.
- [ ] CI render Helm/Kustomize với đúng production values và scan Pod templates.
- [ ] Không rely vào webhook remote để thay toàn bộ build security pipeline.
- [ ] Có static schema/type validation trước apply.
- [ ] Admission ở API server bảo vệ direct API paths bỏ qua GitOps.
- [ ] Provider image attestation policy có cache/timeout/revocation design.
- [ ] Có policy cho ServiceAccount RBAC, secrets, volumes, host privileges và registry.
- [ ] Có post-admission/runtime verification để bắt sidecar injection hoặc drift.

### 25.9. Safe testing

- [ ] Các lab có fixtures/digest placeholder và rõ ràng không deploy production.
- [ ] Unit simulation offline không bị diễn giải thành kết quả Kubernetes thật.
- [ ] Client dry-run không được tính là server admission test.
- [ ] Server dry-run chỉ chạy sandbox có permission và webhook side-effects đã review.
- [ ] Không apply cluster-scoped WebhookConfiguration/VAP chỉ để thử logic.
- [ ] Positive và negative tests bao phủ allow/deny/scope/sidecar/reinvocation.
- [ ] Webhook timeout/cert invalid và Fail/Ignore được kiểm tra qua tabletop hoặc sandbox được cấp, không phá production service.
- [ ] Tests không in ServiceAccount token, Secrets, Auth headers hoặc private keys.
- [ ] Runtime/Deployment conditions được kiểm tra riêng sau admission.
- [ ] QA ghi Kubernetes/API/version/namespace selectors và giới hạn evidence.

### 25.10. Monitoring, incident, disaster recovery

- [ ] Admission latency/error/rejection metrics có baseline và alert.
- [ ] Webhook service/cert CA/Endpoint readiness được theo dõi.
- [ ] Audit thay webhook configuration, policy/binding và namespace labels.
- [ ] Có policy drift detection cho namespaces/resources không còn coverage.
- [ ] Fail-open windows có log/audit và quy trình backfill image/spec checks.
- [ ] Fail-closed outage có runbook restore và break-glass có approval/expiry.
- [ ] Existing non-compliant resources được inventory/migrate riêng.
- [ ] Controller retries/rollout failures được liên kết tới admission errors.
- [ ] Có backup/versioned manifests và procedure rollback đúng policy owner.
- [ ] Secrets và AdmissionReview payloads trong observability pipeline được bảo vệ.

### 25.11. Quyết định release

| Kết quả | Tiêu chí | Hành động |
|---|---|---|
| **BLOCK** | Policy có bypass rõ, privilege elevation, webhook TLS không hợp lệ, mandatory checker fail-open trái risk decision | Dừng rollout, khắc phục trước |
| **NEEDS_REVIEW** | Không biết binding/action/scope, thiếu webhook SLO hoặc chưa test sidecars/subresources | Yêu cầu owner và evidence |
| **CONDITIONAL_APPROVAL** | Exception hẹp, có owner/approver/expiry, controls bù trừ và monitoring | Release hạn chế theo change control |
| **PASS_CONFIG** | YAML/Helm/Kustomize, policy/bindings, RBAC và TLS manifests được review | Chuyển sang admission testing |
| **PASS_ADMISSION** | Positive/negative server-side tests, mutation, denial/scope và availability đạt | Chuyển sang runtime/controller tests |
| **PASS_OPERATIONAL** | Pods healthy, rollback/incident/monitoring/supply-chain controls phù hợp | Cho phép deploy theo quy trình |

**Không đánh đồng** `PASS_CONFIG` với `PASS_OPERATIONAL`. Một policy được tạo nhưng không bind/match hoặc một webhook healthy chưa có negative tests vẫn chưa đủ bằng chứng enforce.

## 26. Câu hỏi thường gặp

**1. Admission controller nằm ở đâu trong luồng Kubernetes?**

Trong đường xử lý request của API server, sau authentication và authorization phù hợp, trước khi thay đổi resource được persist. Nó không chạy bên trong container.

**2. Admission controller khác RBAC như thế nào?**

RBAC quyết định identity được phép gọi verb/resource nào; admission kiểm tra/điều chỉnh nội dung request được phép gọi. Admission không override một RBAC deny.

**3. Admission có áp cho `kubectl get` và `kubectl list` không?**

Thông thường không; GET/LIST/WATCH chủ yếu chịu authentication/authorization. Admission rules dành cho các operations như CREATE/UPDATE/DELETE/CONNECT và subresource phù hợp.

**4. CREATE Deployment success có chứng minh Pod con đạt policy?**

Không. Pod do controller tạo là request khác và có thể bị Pod admission từ chối hoặc lỗi scheduler/runtime.

**5. Mutating và validating khác nhau?**

Mutating admission có thể chỉnh object (default/sidecar/label); validating admission đưa allow/deny/warn/audit mà không sửa object trong bước validation.

**6. Thứ tự nhiều mutating webhooks có được bảo đảm tuyệt đối không?**

Không nên dựa vào một thứ tự hardcoded. Hãy viết idempotent mutators và validating rule kiểm tra final object, test reinvocation khi có.

**7. `reinvocationPolicy: IfNeeded` có gọi webhook đúng hai lần không?**

Không có bảo đảm số lần cố định. Nó cho phép reinvocation trong điều kiện API server xác định; code phải an toàn nếu được gọi lại.

**8. `AdmissionReview` chứa những gì?**

Request UID, operation, resource/kind, namespace/name, userInfo, object/oldObject/dryRun và metadata khác; response có matched UID, allowed/status, mutation patch nếu mutating.

**9. Có nên log toàn bộ AdmissionReview không?**

Không. Nó có thể chứa Secret.data, env literals hoặc metadata nhạy cảm. Chỉ log fields cần cho audit và redaction chặt chẽ.

**10. Validating webhook có thể chỉnh image reference bằng JSONPatch không?**

Không trong validating phase. Mutation bằng mutating webhook; validating webhook chỉ cho phép/từ chối. Thay image digest tùy tiện còn làm mất trust/provenance.

**11. `ValidatingAdmissionPolicy` là gì?**

API Kubernetes dùng CEL để validate resources trong API server, không cần HTTPS webhook riêng cho rule đơn giản. Cần Binding/validationActions/match scope để thực sự áp dụng.

**12. Có VAP policy nhưng thiếu Binding thì sao?**

Policy definition tồn tại nhưng không được bind để áp vào requests. Không coi “kubectl get policy thấy object” là enforcement evidence.

**13. `Deny`/`Warn`/`Audit` trong VAP Binding có khác PSA modes không?**

Chúng là actions của VAP Binding; PSA cũng có enforce/warn/audit namespace labels nhưng là cơ chế khác. Cần đọc đúng policy owner/type và behavior.

**14. CEL có tự truy vấn registry CVE database không?**

Không trực tiếp. Cần supply-chain CI scanning và provider/webhook integration phù hợp nếu policy cần external evidence.

**15. Pod Security Admission có tự cấm images unsigned không?**

Không. PSA kiểm tra Pod spec theo PSS profile; image signing/provenance cần control khác.

**16. PSA `warn` có chặn Pod không?**

Không chỉ vì warning. Chế độ `enforce` hoặc control khác có thể deny; `warn` nhằm feedback, `audit` nhằm ghi nhận.

**17. Nếu bật PSA restricted, existing Pods privileged có bị xóa không?**

Không tự động. Existing resources phải audit/remediate riêng; Pod replacements/new requests có thể bị deny.

**18. Webhook được khai báo bằng tài nguyên gì?**

`MutatingWebhookConfiguration` hoặc `ValidatingWebhookConfiguration` (cluster-scoped), trỏ tới HTTPS service/URL và match rules.

**19. `failurePolicy: Ignore` có bỏ qua cả allowed=false không?**

Không. Nó xử lý webhook call/evaluation errors phù hợp; một explicit denial hợp lệ vẫn từ chối request.

**20. `failurePolicy: Fail` có luôn tốt hơn không?**

Không tuyệt đối. Nó fail-closed nhưng có thể gây deployment outage nếu webhook down. Phải cân bằng threat model, HA, timeout, bootstrap và recovery.

**21. `timeoutSeconds` càng lớn càng an toàn?**

Không. Timeout dài có thể làm API writes bị treo và khuếch đại outage. Chọn bounded latency, đo SLO và tối ưu webhook/external calls.

**22. Vì sao API server cần `caBundle` cho webhook?**

Để xác minh TLS server identity/trust chain của HTTPS webhook endpoint. CA/SAN/expiry sai có thể làm webhook calls thất bại.

**23. `sideEffects: None` có ý nghĩa gì?**

Webhook tuyên bố không tạo side effects, quan trọng cho dry-run và correctness. Không khai None nếu thực tế nó thay hệ thống ngoài.

**24. `--dry-run=client` và `--dry-run=server` khác nhau thế nào?**

Client dry-run không gọi API server admission; server dry-run gọi xử lý server theo quyền và admission phù hợp nhưng không persist resource.

**25. Server dry-run pass có đảm bảo container sẽ chạy không?**

Không. Scheduler, node resource, image pull, CNI, CSI, app startup và runtime policies có thể thất bại sau đó.

**26. `namespaceSelector` có dễ bị bypass không?**

Có nguy cơ nếu tenant được sửa labels quyết định scope. Giới hạn `update namespaces` và audit/policy protect labels.

**27. `objectSelector` có thể làm security policy yếu đi không?**

Có. Nếu Pod label opt-in do requester tự đặt, họ có thể bỏ label. Đừng dùng requester-controlled opt-in cho mandatory policies.

**28. `matchPolicy: Equivalent` có tự match mọi resource không?**

Không. Nó liên quan API versions/resources tương đương; không tự mở rộng từ Pod sang Deployment hoặc mọi subresources.

**29. Admission có tự bảo vệ `pods/exec` hoặc `pods/ephemeralcontainers` không?**

Không chỉ từ một rule `CREATE pods`. Cần review RBAC và exact operations/subresource matching, PSA và runtime controls theo API semantics.

**30. Webhook down có ngăn Deployment rollout dù Deployment còn tồn tại không?**

Có thể. Controller cần CREATE Pod mới qua API; nếu Pod admission fail-closed, resource đã lưu vẫn tồn tại nhưng replicas không được tạo.

**31. Static Pods có đi qua Pod CREATE admission không?**

Kubelet tạo static Pod từ host manifest; nó không cần API Pod CREATE để chạy. Node access/OS hardening phải bảo vệ đường đó.

**32. Có nên dùng một webhook match tất cả resources không?**

Không trừ khi có thiết kế/giám sát rất rõ. Match quá rộng làm tăng latency, quyền truy cập dữ liệu nhạy cảm và outage blast radius.

**33. Tại sao CI schema validation pass mà Pod bị admission deny?**

CI có thể không biết namespace labels, PSA/profile, webhook runtime, quota, RBAC hoặc final mutation. CI và API admission là các tầng khác nhau.

**34. Nếu webhook mutator thêm sidecar privileged, ai chặn?**

PodSecurity, VAP/CEL hoặc validating webhook kiểm tra final object theo scope/policy. CI cũng cần test injector/template.

**35. Có thể dùng `cluster-admin` để vượt admission deny không?**

RBAC cluster-admin không tự bỏ qua validating admission của API server; và việc cấp cluster-admin làm tăng rủi ro. Sửa policy violation/exception chính đáng, không tăng quyền vô cớ.

**36. Một Pod “Running” có chứng minh image an toàn không?**

Không. Nó chỉ phản ánh trạng thái runtime; image scan/signatures, SBOM, runtime access và vulnerability remediation cần evidence khác.

**37. Khi policy có lỗi, có nên xóa webhook config cho nhanh?**

Không mặc định. Cần phân loại outage vs denial, phục hồi service/TLS hoặc rollback scope hẹp có approval; xóa toàn bộ config có thể mở đường bypass.

**38. Có cần kiểm tra cả Pod template lẫn actual Pod không?**

Có. Rendered templates giúp phát hiện trước deploy; actual admitted Pod cho thấy mutation/defaults và containers/volumes cuối cùng.

**39. Một webhook healthy có chứng minh các namespaces đã được bảo vệ không?**

Không. Cần match rules, namespace/object selectors, policy bindings, operations, versions và negative tests đúng scope.

**40. Khi nào coi admission control “đạt” về vận hành?**

Khi policy coverage/identity/selector đúng, mutations/validations có positive-negative tests, TLS/HA/failure modes đạt SLO, rollback/audit hoạt động và workload/runtime được kiểm tra riêng.

## 27. Tài liệu tham khảo chính thức và thuật ngữ

Các nguồn sau giúp xác minh chính xác hành vi theo **Kubernetes minor version, distribution, API server flags, admission plugin settings và policy engine version**. Khi áp dụng production, kiểm tra tài liệu chính thức của **cluster đang vận hành**, không suy từ một manifest minh họa trong bài.

### 27.1. Kubernetes request lifecycle và admission

- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): khái niệm admission, built-in plugins và luồng xử lý request.
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/): Mutating/Validating webhook configurations, AdmissionReview, matching, failurePolicy, sideEffects, reinvocation và các lưu ý vận hành.
- [Kubernetes — API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/): REST API operations, resources, resourceVersion, dry-run và các khái niệm lưu/đọc Kubernetes objects.
- [Kubernetes — API Reference](https://kubernetes.io/docs/reference/kubernetes-api/): kiểm tra đúng trường/schemas cho Kubernetes version hiện hành.
- [Kubernetes — Authenticating](https://kubernetes.io/docs/reference/access-authn-authz/authentication/): identity của users và ServiceAccounts trong API requests.
- [Kubernetes — Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/): authorization decisions trước admission.
- [Kubernetes — Using RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role/RoleBinding/ClusterRole và verbs/subresources.

### 27.2. ValidatingAdmissionPolicy, CEL và Pod Security

- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): native CEL policies, Bindings, matchConstraints, actions và rollout.
- [Kubernetes — CEL in Kubernetes](https://kubernetes.io/docs/reference/using-api/cel/): semantics, type-checking/expressions trong API machinery.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): namespace labels và `enforce`/`warn`/`audit`.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): privileged/baseline/restricted versioned requirements.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): Pod/container runtime securityContext, capabilities/seccomp/privilege escalation.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): identity admission và token volume implications.
- [Kubernetes — Audit Logging](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): API audit policy, stages, privacy và data protection.

### 27.3. Controllers, namespace resources và dry-run

- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): desired-vs-actual reconciliation và rollout conditions.
- [Kubernetes — ReplicaSets](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/): controller tạo Pods và lỗi FailedCreate.
- [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/): Pod creation for batch workloads.
- [Kubernetes — CronJobs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): templates tạo Jobs/Pods sau khi lịch chạy.
- [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/): namespace lifecycle và labeling.
- [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/): defaulting và resource constraints.
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/): admission quota checks.
- [Kubernetes — Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/): field management, patch/apply semantics.
- [Kubernetes — Static Pods](https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/): kubelet-managed Pods ngoài Pod CREATE admission path thông thường.

### 27.4. Policy engines và container software supply chain

- [Open Policy Agent](https://www.openpolicyagent.org/docs/latest/): policy evaluation concepts và Rego; kiểm tra tích hợp Kubernetes cụ thể trước triển khai.
- [OPA Gatekeeper](https://open-policy-agent.github.io/gatekeeper/website/docs/): constraints, templates và validating admission integration.
- [Kyverno](https://kyverno.io/docs/): Kubernetes policy-as-code, validation/mutation/reporting và exceptions theo phiên bản.
- [SLSA](https://slsa.dev/): supply-chain integrity và provenance levels.
- [Sigstore](https://docs.sigstore.dev/): signatures, verification và software supply-chain ecosystem.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): image/runtime/orchestrator risks và defense-in-depth.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): Kubernetes workload/admission/RBAC security review.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes): control-plane/node security configuration baseline.

### 27.5. Bảng thuật ngữ

| Thuật ngữ | Định nghĩa dùng trong bài |
|---|---|
| **API server** | Cổng REST/API xử lý requests tới Kubernetes cluster |
| **Authentication/AuthN** | Xác định danh tính caller |
| **Authorization/AuthZ** | Quyết định danh tính có được thao tác verb/resource hay không |
| **Admission** | Kiểm soát request được authorized trước khi thay đổi resource được lưu |
| **Mutating admission** | Có thể thêm/sửa fields resource request |
| **Validating admission** | Kiểm tra policy để allow/deny/warn/audit |
| **Built-in controller** | Admission plugin tích hợp vào API server, ví dụ PodSecurity/ResourceQuota |
| **Admission webhook** | HTTPS service nhận AdmissionReview và đưa quyết định/patch |
| **AdmissionReview** | Request/response giao thức admission giữa API server và webhook |
| **JSONPatch** | Định dạng patch cho mutating webhook response |
| **CEL** | Common Expression Language dùng trong Kubernetes policy/expression checks |
| **ValidatingAdmissionPolicy** | Native Kubernetes validation policy definition |
| **ValidatingAdmissionPolicyBinding** | Ràng buộc policy với phạm vi và validation actions |
| **PSS** | Pod Security Standards: Privileged, Baseline, Restricted |
| **PSA** | Pod Security Admission: enforce/warn/audit theo PSS |
| **GVR** | Group/Version/Resource của Kubernetes API |
| **Subresource** | API endpoint con như `pods/exec` hoặc `pods/ephemeralcontainers` |
| **matchPolicy** | Cách webhook match Exact hoặc Equivalent resources/versions |
| **namespaceSelector** | Filter request theo namespace labels |
| **objectSelector** | Filter theo object labels; nguy cơ opt-out do requester |
| **failurePolicy** | Quy định khi webhook call/evaluation lỗi: Fail hoặc Ignore |
| **sideEffects** | Tuyên bố webhook có side effects hay không, quan trọng cho dry-run |
| **reinvocationPolicy** | Cấu hình gọi lại mutating webhook khi cần theo semantics |
| **Dry-run client** | Preview ở phía client, không chứng minh admission server |
| **Dry-run server** | API server xử lý request phù hợp nhưng không persist resource |
| **Reconciliation** | Controller điều chỉnh actual state về desired state bất đồng bộ |
| **Fail-open** | Cho request tiếp tục khi policy check không khả dụng theo configured behavior |
| **Fail-closed** | Từ chối request khi policy check không thể hoàn tất theo configured behavior |
| **Break-glass** | Quy trình xử lý khẩn cấp được giới hạn và có audit/approval |

### 27.6. Mẫu phiếu review policy

```yaml
# DOCUMENTATION FIXTURE — không phải Kubernetes resource.
policy_id: ADMISSION-LAB-HOST-NET-001
intent: "deny-host-network-for-standard-workloads"
owner: platform-security
kubernetes_version: "VERIFY_FOR_TARGET_CLUSTER"
resource_scope:
  group: core
  version: v1
  resource: pods
  operations: [CREATE, UPDATE]
  namespaces: "managed-by-platform-label"
mechanism:
  kind: ValidatingAdmissionPolicy
  expression: "!object.spec.hostNetwork"
  binding_action: Deny
  failure_policy: Fail
identity_controls:
  policy_admins: restricted
  namespace_label_owners: restricted
verification:
  positive: "safe-pod-server-dryrun"
  negative: "host-network-pod-server-dryrun"
  mutation_check: "all-admitted-containers"
  controller_check: "deployment-generates-compliant-pod"
  scope_check: "namespace-label-and-subresource-matrix"
availability:
  latency_budget: "per-cluster-slo"
  break_glass: "approved-procedure"
exceptions:
  owner_and_expiry_required: true
status: NEEDS_RUNTIME_VERIFICATION
```

**Đây chỉ là biểu mẫu evidence:** Không suy rằng policy đã được triển khai hay kiểm chứng trên bất kỳ cluster nào. Bản ghi thật phải có policy revision, cluster/version, scope, audit reference, expected failure mode và kết quả positive/negative tests.

## Tổng kết

**Admission controller là một chốt kiểm soát ở đúng điểm giao giữa “người muốn thay đổi Kubernetes resource” và “trạng thái được API server chấp nhận”.** Client request phải vượt authentication, authorization và các bước admission/validation phù hợp trước khi được persist; sau đó các controllers, scheduler, kubelet và runtime mới dần đưa workload vào trạng thái chạy. Vì vậy, **Deployment được tạo không đảm bảo Pod được tạo**, và **Pod được admit không đảm bảo container an toàn hoặc hoạt động tốt**.

Kubernetes cung cấp nhiều lớp admission: built-in controllers như ServiceAccount, LimitRanger, ResourceQuota, PodSecurity; dynamic mutating/validating HTTPS webhooks dùng AdmissionReview; và ValidatingAdmissionPolicy/CEL được ràng buộc qua Binding. Những cơ chế này giải quyết các bài toán khác nhau: mutation phải idempotent, validation phải kiểm tra final object, matcher phải bao phủ đúng operations/GVR/subresources, và exception phải có owner/scope/expiry.

**Một admission policy chỉ tốt khi vừa đúng về bảo mật vừa có thể vận hành.** Webhook critical phải có TLS trust, bounded latency, high availability, lựa chọn Fail/Ignore có cơ sở, dry-run honesty, telemetry và break-glass. Namespace/object selectors không được cho requester tự bypass; CI phải kiểm tra rendered templates, admission phải bảo vệ direct API paths, và runtime security phải tiếp tục sau khi resource được lưu.

Quy trình khuyến nghị là **threat model → policy ownership/scope → kiểm tra manifest và image provenance → admission allow/deny tests → HA/failure-mode testing → staged rollout → post-admission Pod verification → runtime/audit monitoring → incident response**. Kết luận cuối cùng không phải “webhook đang chạy”, mà là **policy có hiệu lực ở đúng requests, từ chối vi phạm, không phá workload hợp lệ, có thể phục hồi và có bằng chứng kiểm chứng an toàn**.
