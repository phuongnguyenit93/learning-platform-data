# Quản lý ngoại lệ, kiểm thử policy và tránh webhook tự gây bế tắc

Một tổ chức muốn mọi Deployment có nhãn owner, chỉ được dùng image từ registry nội bộ và không chạy container đặc quyền. Đội platform triển khai **ValidatingAdmissionWebhook** với **failurePolicy: Fail** để từ chối request không đạt yêu cầu. Ngay sau đó, certificate của webhook hết hạn và controller của chính webhook cần rollout Pod mới, cập nhật Secret TLS hoặc sửa Service. Nếu webhook cũng chặn các thao tác dùng để khôi phục nó, cluster có thể rơi vào **vòng phụ thuộc tự gây bế tắc**: phải sửa webhook mới tạo được Pod, nhưng phải tạo Pod mới để sửa webhook.

Mặt khác, chuyển tất cả policies sang **failurePolicy: Ignore** để thoát sự cố cũng không phải giải pháp tốt: có thể mở một khoảng thời gian bỏ qua kiểm soát bảo mật, thậm chí không ai biết quy tắc đã bị bypass. Bài này tập trung vào ba năng lực vận hành phối hợp: **ngoại lệ có quản trị**, **kiểm thử hành vi policy theo nhiều tình huống**, và **thiết kế webhook không trở thành điểm lỗi duy nhất hoặc tự chặn đường sửa chữa**.

Bài thuộc chương **Admission và chính sách** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Kiến thức phục vụ triển khai, cập nhật, giám sát và xử lý sự cố workload Pod/Deployment/Service, networking, RBAC, lưu trữ và autoscaling, theo nguyên tắc **desired state**, least privilege và vận hành an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **authorization** với **admission** và thứ tự mutating/validating của một Kubernetes API request.
- Giải thích cơ chế **MutatingAdmissionWebhook**, **ValidatingAdmissionWebhook** và **ValidatingAdmissionPolicy** dùng CEL ở mức phù hợp.
- Hiểu phạm vi **ValidatingWebhookConfiguration**, **MutatingWebhookConfiguration**, Service backend, TLS CA bundle, timeout, selectors và failurePolicy.
- Giải thích **failurePolicy: Fail** so với **Ignore**, các rủi ro fail-closed/fail-open, và vì sao Ignore không có nghĩa “mọi request đều được phép”.
- Thiết kế **ngoại lệ tối thiểu** theo namespace, resource, operation, user/service identity và điều kiện; có owner, lý do, thời hạn, giám sát và quy trình thu hồi.
- Phân biệt ngoại lệ ở **match conditions/selector**, ngoại lệ chính sách của engine, exemption tại API server và RBAC; không coi annotation tùy ý là quyền bypass.
- Nhận diện **self-deadlock** khi webhook chặn Pods/Services/Secrets/Namespaces/CRDs cần cho chính webhook, cùng các vòng phụ thuộc qua CNI/DNS/certificates.
- Thiết kế **bootstrap path** và **break-glass procedure** có phê duyệt, không phải cấp cluster-admin đại trà.
- Viết ma trận kiểm thử **allow/deny/warn/audit/error/unavailable**, gồm CREATE/UPDATE/DELETE, namespace và object selectors, oldObject, API versions và dry-run.
- Phân biệt **server-side dry-run** với client dry-run và vì sao webhook phải khai báo sideEffects tương thích.
- Kiểm thử **ValidatingAdmissionPolicy** ở chế độ **Warn/Audit** rồi mới áp **Deny** trong phạm vi được kiểm soát.
- Giám sát độ trễ, timeout, lỗi TLS, request matching, rejection và tỉ lệ fail-open của admission webhooks.
- Dùng lệnh quan sát để tìm nguyên nhân **webhook call failed**, **x509**, **no endpoints**, **timeout**, **Forbidden** mà không sửa cluster bừa bãi.
- Viết runbook khôi phục khi policy chặn release hoặc webhook unavailable, giữ an toàn workload đang chạy.
- Hiểu vai trò của GitOps/CI/CD, Pod Security Admission, RBAC, NetworkPolicy và các policy engines bổ sung.

## 2. Admission nằm ở đâu trong Kubernetes API?

~~~mermaid
flowchart TD
    CLI["kubectl / GitOps / controller"] --> AUTHN["Authentication: danh tính"]
    AUTHN --> AUTHZ{"Authorization: RBAC / authorizer"}
    AUTHZ -->|Bị từ chối| RB["403 Forbidden về quyền API"]
    AUTHZ -->|Được phép| MUT["Mutating admission phase"]
    MUT --> VLD["Validation: schema, validating admission và các kiểm tra"]
    VLD -->|Bị từ chối| DENY["Request thất bại: object không được thay đổi"]
    VLD -->|Thành công| STORE["API Server lưu/cập nhật object"]
    STORE --> REC["Controllers reconcile desired state"]
    REC --> POD["Pod scheduling, CNI/CSI, kubelet, readiness"]
~~~

**Authentication** trả lời ai gửi request. **Authorization** trả lời danh tính đó có quyền thực hiện verb trên API resource/namespace hay không. **Admission** tiếp tục kiểm tra hoặc mutate nội dung request đã được authorize. **Scheduler** chỉ xem xét Pods đã được API Server tiếp nhận và tồn tại trong trạng thái mong muốn.

Một API request có thể không vượt qua bất kỳ lớp nào trong số này; cần đọc **lỗi chính xác** trước khi thay chính sách.

| Dấu hiệu | Nơi cần xem | Không nên làm |
| --- | --- | --- |
| 401 Unauthorized | Token, TLS client, authentication | Thêm RoleBinding bừa bãi |
| 403 cannot create pods | Authorization/RBAC | Sửa failurePolicy của webhook |
| Denied by admission policy | Policy expression/webhook và object | Tăng CPU node |
| Failed calling webhook | Webhook Service/TLS/network/timeout/config | Coi luôn là Pod vi phạm bảo mật |
| 422 invalid field | API schema/validation | Bỏ policy để hợp thức hóa field |
| Pod Pending/FailedScheduling | Scheduler, requests/affinity/PV | Sửa TLS webhook |
| CrashLoopBackOff | Image/app/runtime | Coi là admission từ chối request |

### 2.1. Admission không quyết định workload Ready

Một Deployment tạo thành công **không bảo đảm** các Pod do ReplicaSet tạo sau đó cũng được admission cho phép. Một webhook chỉ match **pods CREATE** có thể cho qua Deployment nhưng chặn Pod được controller tạo. Nếu webhooks match **deployments CREATE/UPDATE**, nó có thể kiểm tra Pod template ngay lúc submit; hai hành vi khác nhau và phải kiểm thử cả hai.

### 2.2. Policy không phải controller runtime

Admission thường được gọi khi có API write/connection operations tương ứng, **không liên tục quét và xóa các Pod đang Running** chỉ vì policy mới thay. Muốn bảo đảm migration không phá cluster cần đánh giá **new/replacement Pods**, rollout và các controllers tạo Pods sau này.

### 2.3. Fail ở admission xảy ra trước scheduler

Khi Pod creation bị admission deny, **Pod object có thể không tồn tại** để describe. Trường hợp Deployment, xem ReplicaSet Events, Controller logs và thông điệp API; không mặc định nguyên nhân là thiếu node.

## 3. Ba họ công cụ policy thường gặp

| Giải pháp | Chạy ở đâu? | Điểm mạnh | Phụ thuộc đáng chú ý |
| --- | --- | --- | --- |
| **MutatingAdmissionWebhook** | HTTP(S) service do controller vận hành, API Server gọi | Bổ sung/chuẩn hóa fields theo policy | Service endpoints, TLS, network, controller availability |
| **ValidatingAdmissionWebhook** | HTTP(S) service do controller vận hành | Xác nhận object theo quy tắc phức tạp hoặc dữ liệu ngoài | Webhook availability, timeout, cert, policy engine |
| **ValidatingAdmissionPolicy (CEL)** | API Server đánh giá expression theo policy/binding được cài | Tránh phụ thuộc external webhook round-trip cho những validation phù hợp | API/feature/version, CEL semantics, params/binding, API Server policy lifecycle |
| **Pod Security Admission** | API Server built-in plugin | Mức privileged/baseline/restricted theo namespace | Namespace labels, defaults, exemptions, Kubernetes version |
| **Policy engines** (Gatekeeper, Kyverno...) | Controller + webhooks/CRDs tùy implementation | Policy library, context và tooling quản trị | Engine health, CRDs, webhook configuration, version |

Mọi cluster không nhất thiết có cùng policy engines. **RBAC và admission policy là hai lớp kiểm soát khác nhau**. Một người có quyền patch Deployments vẫn phải đáp ứng validation; người không có quyền create Deployment sẽ bị từ chối trước.

### 3.1. Khi nào chọn validation native thay webhook?

Ưu tiên cân nhắc **ValidatingAdmissionPolicy** nếu quy tắc chỉ cần những fields của request và những dữ liệu CEL/API có thể biểu diễn: ví dụ bắt buộc nhãn owner, validate annotation format, giới hạn một số giá trị cấu hình.

Webhook ngoài có thể phù hợp khi cần logic thực sự phức tạp hoặc tích hợp với hệ thống ngoài. Nhưng mỗi external dependency thêm rủi ro **latency, downtime, TLS, network và self-deadlock**. Nếu rule rất đơn giản, không nên mặc định phải triển khai một HTTP service để kiểm tra một nhãn.

### 3.2. Mutating webhook cần đặc biệt cẩn thận

Mutating webhooks có thể thêm sidecar, volumes, environment variables, securityContext hoặc mặc định hóa fields. Sai mutation có thể:

- Làm container không còn đạt Pod Security Standards.
- Gắn sidecar tiêu tốn resource hoặc không có image phù hợp architecture.
- Phá checksum/rollout logic ứng dụng.
- Gây conflict với Server-Side Apply field ownership.
- Tạo request không hợp lệ, hoặc không idempotent khi reinvocation.

**Mutation phải xác định trước scope, có idempotency, kiểm tra old/new specs và rollback plan.** Không giả định controller sẽ chỉ gọi mutation đúng một lần trong mọi luồng admission.

## 4. Webhook được API Server gọi như thế nào?

~~~mermaid
flowchart LR
    API["kube-apiserver"] -->|HTTPS AdmissionReview| SVC["Service: policy-webhook"]
    SVC --> EP["Ready endpoints"]
    EP --> POD["Webhook Pods"]
    POD --> RULES["Policy logic / config / external dependency"]
    POD -->|AdmissionReview.response| API
    CERT["caBundle + serving cert"] --> API
    DNS["Service discovery / network"] --> SVC
~~~

Một webhook thường được đăng ký qua **MutatingWebhookConfiguration** hoặc **ValidatingWebhookConfiguration**, với danh sách webhooks, clientConfig, rules và selectors.

Các khối quan trọng:

- **clientConfig.service**: namespace, name, path, port của Service backend.
- **clientConfig.caBundle**: CA tin cậy để API Server xác minh TLS của webhook Service.
- **admissionReviewVersions**: version AdmissionReview mà hai bên có thể trao đổi (thường có **v1**).
- **rules**: operations, API groups, versions, resources và scope.
- **matchPolicy**: cách xử lý API versions tương đương theo khả năng API Server.
- **namespaceSelector** và **objectSelector**: giới hạn đối tượng mà webhook nhận.
- **matchConditions**: điều kiện CEL bổ sung khi phiên bản/hạ tầng hỗ trợ.
- **failurePolicy**: Fail hoặc Ignore khi webhook không thể được gọi hoặc xảy ra lỗi theo semantics.
- **timeoutSeconds**: giới hạn chờ mỗi webhook invocation.
- **sideEffects**: ảnh hưởng bên ngoài và khả năng tương thích dry-run.
- **reinvocationPolicy**: áp dụng cho mutating webhook ở phiên bản/API hỗ trợ.

### 4.1. Không phải network traffic tới mọi Pod đều qua webhook

Admission webhooks nhận những **Kubernetes API requests khớp cấu hình**, không tự trở thành proxy HTTP của Service, Ingress hoặc Gateway traffic.

Một **webhook backend bị lỗi** có thể chặn create/update resources, nhưng không trực tiếp ngắt tất cả TCP requests của các Pods đang hoạt động. Outage thường xuất hiện khi controllers cần tạo/rollout/replace Pods hoặc thay cấu hình khác bị webhook kiểm tra.

### 4.2. Request matching cần thực tế

Một rule:

~~~yaml
rules:
  - operations: ["CREATE", "UPDATE"]
    apiGroups: ["apps"]
    apiVersions: ["v1"]
    resources: ["deployments"]
    scope: "Namespaced"
~~~

chỉ match các request **Deployment** trong group apps/version v1 cho CREATE/UPDATE, nếu selectors/conditions cũng khớp. Nó **không tự match** Pod CREATE, Job CREATE, Secret UPDATE hoặc DELETE.

Các operations ở WebhookConfiguration thường viết **chữ hoa** (CREATE/UPDATE/DELETE/CONNECT), khác các verbs **create/update/patch** thường thấy trong RBAC PolicyRule. PATCH một object thường được admission nhìn như **UPDATE operation** cho object đó, nhưng muốn hiểu chính xác hành vi hãy xem tài liệu API và request thực, không suy theo tên lệnh kubectl.

### 4.3. API groups và subresources

Cần phân biệt:

- **pods** thuộc core API group **""**.
- **deployments** thuộc **apps**.
- **jobs** thuộc **batch**.
- **deployments/scale** hay **pods/ephemeralcontainers** là những subresources riêng; webhook rules có thể cần match chính xác khi muốn áp cho endpoints đó.

Không dùng **resources: ["*"]** chỉ vì chưa tìm đúng plural resource, vì wildcard có thể mở phạm vi tới những API resources và subresources không dự kiến theo pattern/version.

## 5. FailurePolicy: Fail hay Ignore?

| Thiết lập | Khi webhook gọi bị lỗi/timeout | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| **failurePolicy: Fail** | Request khớp có thể bị từ chối | Không bỏ qua validation chỉ vì policy service hỏng | Nếu webhook là critical dependency, sự cố có thể chặn thao tác phục hồi |
| **failurePolicy: Ignore** | Cho qua lỗi gọi/evaluation webhook theo semantics, các kiểm tra khác vẫn áp dụng | Giảm nguy cơ tạo điểm lỗi availability duy nhất | Có thể fail-open, bỏ qua policy nhạy cảm trong thời gian lỗi |

**Ignore không có nghĩa API request luôn thành công.** RBAC, schema, quota, PSA và những webhooks khác vẫn có thể từ chối. Nếu webhook thực sự trả **allowed=false** một cách hợp lệ, failurePolicy Ignore **không có nghĩa bỏ qua quyết định deny bình thường đó**; nó xử lý lỗi gọi/evaluation theo cơ chế tương ứng.

### 5.1. Fail-closed phù hợp khi nào?

Với policy không thể cho qua vi phạm (ví dụ bắt buộc image provenance ở production), có thể cần **Fail**. Nhưng chỉ nên dùng khi:

- Webhook có replicas/availability phù hợp.
- API Server có đường network tin cậy tới Service.
- Cert rotation và caBundle được kiểm thử.
- Không match bừa resources thiết yếu để khôi phục chính webhook.
- Có timeout ngắn hợp lý, alerts và break-glass runbook.
- Có canary/rollback cấu hình nhanh nhưng được kiểm soát.

**Fail-closed là lựa chọn bảo mật có chi phí availability**; phải đánh giá cả hai, không mặc định là luôn đúng.

### 5.2. Fail-open phù hợp khi nào?

**Ignore** có thể phù hợp cho một số mutating/defaulting hoặc policy telemetry không phải rào cản bảo mật tuyệt đối, nếu tổ chức chấp nhận rủi ro khi webhook không sẵn sàng.

Cần đo **fail-open events** và có policy bù trừ. Đừng dùng Ignore cho mọi policy rồi tuyên bố enforce 100%.

### 5.3. Timeout không nên quá dài

Một webhook chờ 20-30 giây có thể làm chậm nhiều API writes khi Service backend chết. Giá trị phù hợp phụ thuộc workload, SLO API Server và số webhooks trong chain.

~~~yaml
timeoutSeconds: 3
failurePolicy: Fail
~~~

là một ví dụ ranh giới timeout ngắn cần thử trong staging; **không phải giá trị phổ quát**. Webhook gọi dịch vụ ngoài chậm có thể cần thiết kế cache/async thay vì tăng timeout vô hạn.

### 5.4. Rủi ro phối hợp nhiều webhooks

Nếu một request đi qua nhiều admission webhooks, độ trễ/tỉ lệ lỗi chung có thể bị ảnh hưởng từ mỗi webhook. Một webhook **Ignore** không làm mất hiệu lực deny của webhook khác, và một webhook **Fail** lỗi có thể chặn toàn request dù tất cả validations khác đều đúng.

**Cần kiểm kê tất cả webhooks/policies** trong cluster; debug một webhook mà không biết những webhook khác cũng đang match dễ gây kết luận sai.

## 6. Ngoại lệ là một phần của policy lifecycle

Ngoại lệ hợp lệ có thể cần cho hạ tầng cấp cluster (CNI/CSI agent, cert bootstrap), workload legacy có deadline remediation hoặc request kỹ thuật đặc thù. Nhưng **ngoại lệ không phải bản quyền bỏ qua security**.

Một hồ sơ ngoại lệ tối thiểu gồm:

| Trường | Cần ghi |
| --- | --- |
| **ID/owner** | Ai chịu trách nhiệm quyết định và theo dõi? |
| **Resource/workload** | Namespace, Kind, tên/labels và operation được miễn |
| **Policy/rule** | Quy tắc cụ thể nào được nới, không nới toàn admission chain |
| **Lý do** | Vì sao workload không thể đạt policy ngay? |
| **Risk assessment** | Dữ liệu, network, Secrets, privileges và blast radius |
| **Compensating controls** | RBAC, NetworkPolicy, node isolation, audit, approvals |
| **Thời hạn** | Expiry/review date rõ ràng, có kế hoạch thu hồi |
| **Rollback** | Cách áp lại validation khi đã sửa workload |
| **Evidence** | Tests, issue/ticket, người duyệt, commit/change record |

### 6.1. Ưu tiên ngoại lệ hẹp

Thứ tự cân nhắc:

1. **Sửa workload** để đạt policy.
2. Nếu chưa thể, nới **một rule cụ thể** cho một tập resources nhỏ.
3. Giới hạn **namespace** và các operations phù hợp.
4. Giới hạn theo **identity/selector/matchCondition** nếu engine hỗ trợ và không thể giả mạo.
5. Dùng namespace riêng hoặc dedicated node pool với bù trừ bảo mật.
6. Chỉ dùng exclusion toàn cục khi đã được đánh giá khẩn cấp, có timeline và logging.

**Không dùng wildcard namespace exemption** như cách mặc định để “cho platform components hoạt động”.

### 6.2. Label dùng để chọn ngoại lệ phải đáng tin

Nếu policy bỏ qua mọi Pod có annotation **example.com/skip-policy=true** mà người có **create pods** được tự đặt annotation này, họ có thể tự vô hiệu hóa policy. Ngoại lệ chỉ an toàn khi:

- Chỉ nhóm có thẩm quyền có thể đặt/duy trì dấu hiệu exemption, **hoặc**
- Có admission/authorization khác bảo vệ việc gắn dấu hiệu đó,
- Và phạm vi/tác động đã được review.

**Một nhãn/annotation không tự trở thành bí mật hoặc chứng cứ đáng tin chỉ vì tên có chữ approved**.

### 6.3. Ngoại lệ theo danh tính cần quản trị quyền thay danh tính

Nếu cho phép một ServiceAccount hoặc username bypass policy, phải kiểm tra ai có thể:

- Tạo/patch RoleBinding hoặc cấp quyền impersonate.
- Tạo Pod sử dụng ServiceAccount đó.
- Yêu cầu token qua **serviceaccounts/token**.
- Gửi request dưới danh tính controller khác.

Một exemption danh tính cấp cao có thể trở thành đường leo thang quyền. Không tự tin rằng “ServiceAccount nội bộ” luôn an toàn.

## 7. Scope ngoại lệ: API rules, selectors và matchConditions

Một webhook chỉ nên được gọi cho **những request mà chính sách có trách nhiệm kiểm tra**. Mỗi scope rộng hơn cần justification và testing.

### 7.1. Dùng resourceRules đúng thay vì wildcard

Nếu policy chỉ kiểm tra nhãn Deployment ở namespaces do ứng dụng quản lý:

~~~yaml
rules:
  - operations: ["CREATE", "UPDATE"]
    apiGroups: ["apps"]
    apiVersions: ["v1"]
    resources: ["deployments"]
    scope: "Namespaced"
~~~

Không cần match:

- **pods/exec**, **pods/portforward**.
- **secrets** hoặc **serviceaccounts/token**.
- **namespaces**, **nodes**, **customresourcedefinitions**.
- **validatingwebhookconfigurations** và **mutatingwebhookconfigurations**.
- **leases**, **events** hoặc controller bookkeeping resources.

**Giới hạn đúng API surface** vừa giảm latency vừa hạn chế rủi ro webhook vô tình chặn các tài nguyên cần khôi phục cluster.

### 7.2. namespaceSelector: tập namespaces được áp dụng

Ví dụ một webhook áp cho namespaces có nhãn do platform quản lý:

~~~yaml
namespaceSelector:
  matchLabels:
    platform.example.com/admission-enabled: "true"
~~~

Nếu policy chỉ match namespaced resources, webhook không được gọi đối với resources trong namespaces thiếu nhãn tương ứng. Nhưng để dùng selector này như **security boundary**, phải kiểm soát **ai được patch Namespace labels**. Nếu tenant được tự xóa nhãn, họ có thể tự opt-out khỏi policy.

Một cách khác là exclude một namespace system bằng **matchConditions** dựa trên identity/scope đáng tin, nhưng cũng phải đánh giá ai có thể tạo workloads trong namespace được exempt.

**Lưu ý quan trọng:** **namespaceSelector** có cách xử lý riêng khi request nhằm tới chính **Namespace object**; với cluster-scoped resources khác, không thể coi selector này là lọc namespace theo cách thông thường. Không dùng một namespaceSelector đơn lẻ để nghĩ rằng nó bảo vệ mọi ClusterRole, Node hay CRD requests.

### 7.3. objectSelector: hữu ích nhưng dễ bị giả mạo

~~~yaml
objectSelector:
  matchLabels:
    app.kubernetes.io/part-of: checkout
~~~

ObjectSelector phù hợp để **tối ưu scope, chọn nhóm workloads** hoặc opt-in những kiểm tra không phải rào cản bảo mật toàn cục.

Tuy nhiên:

- Người có quyền tạo object thường có thể đặt labels từ request.
- Khi UPDATE, selector có thể được đánh giá dựa trên **oldObject và newObject** theo semantics của API; không suy thay label sẽ luôn tránh webhook.
- Một đối tượng không có label cũng có thể bị skip nếu rule chỉ match label.
- Đây **không phải cơ chế chống bypass** đáng tin nếu actor không bị kiểm soát quyền thay labels.

Với policy bảo mật bắt buộc, ưu tiên scope bằng **namespace được quản trị**, **resource type** và validation bảo vệ các selectors hoặc dùng ranh giới admission phù hợp, thay vì cho workload tự quyết “không cần kiểm tra”.

### 7.4. matchConditions với CEL

Các Kubernetes versions có hỗ trợ **matchConditions** cho admission webhooks có thể đánh giá expression CEL trước khi gọi webhook. Ví dụ một điều kiện chọn namespace:

~~~yaml
matchConditions:
  - name: exclude-webhook-system-namespace
    expression: "request.namespace != 'policy-system'"
~~~

Đoạn này **chỉ là một fragment WebhookConfiguration**, không phải manifest hoàn chỉnh và chỉ thích hợp khi rule match **namespaced requests** có request.namespace xác định. Nếu webhook còn match **Namespace objects hoặc cluster-scoped requests**, phải viết và thử điều kiện riêng.

Một exemption theo điều kiện nên:

- Rõ tên, mục đích và phạm vi.
- Không phụ thuộc field do người gửi tùy ý sửa được.
- Có tests cho **CREATE và UPDATE**, cả object cũ và object mới.
- Có hành vi rõ khi expression lỗi, thiếu field hoặc trả false.
- Được quản lý GitOps/audit như security policy.

Không dùng matchConditions như “mẹo bỏ qua tất cả requests khi policy service lỗi”; đó sẽ thành fail-open khó quan sát.

### 7.5. matchPolicy: Equivalent và Exact

~~~yaml
matchPolicy: Equivalent
~~~

cho phép webhook matching những API versions được xem là tương đương theo cơ chế API Server. **Exact** cần match đúng phiên bản/endpoint được khai báo.

Chọn **Exact** cho một version cụ thể không tự đảm bảo “bảo mật hơn” nếu clients vẫn có thể ghi tài nguyên qua API versions khác mà policy không match. Ngược lại, **Equivalent** có thể giúp tránh bỏ sót request do API version, nhưng webhook phải xử lý AdmissionReview đúng version và semantic object hợp lệ.

**Kiểm thử mọi API versions thực tế trong phạm vi cluster**; không suy một rule apps/v1 tự bảo vệ một CRD cùng Kind name ở group khác.

### 7.6. Một cấu hình webhook thu hẹp phạm vi

Dưới đây là **ví dụ khung thiết kế**, không phải manifest có thể áp dụng trực tiếp:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingWebhookConfiguration
metadata:
  name: deployment-label-guard.example.com
webhooks:
  - name: deployment-label-guard.example.com
    admissionReviewVersions: ["v1"]
    sideEffects: None
    failurePolicy: Fail
    timeoutSeconds: 3
    matchPolicy: Equivalent
    clientConfig:
      service:
        namespace: policy-system
        name: deployment-label-guard
        path: /validate
        port: 443
      caBundle: BASE64_CA_BUNDLE_PLACEHOLDER
    rules:
      - operations: ["CREATE", "UPDATE"]
        apiGroups: ["apps"]
        apiVersions: ["v1"]
        resources: ["deployments"]
        scope: Namespaced
    namespaceSelector:
      matchLabels:
        platform.example.com/admission-enabled: "true"
    matchConditions:
      - name: do-not-call-for-own-system
        expression: "request.namespace != 'policy-system'"
~~~

**Cảnh báo trước khi dùng:** webhook Service/TLS, namespace, CA bundle, expression syntax, API version và backend **chưa được cài** trong ví dụ. Không apply cấu hình này lên cluster thật; với failurePolicy Fail, một webhook không có backend có thể chặn Deployment creates/updates trong namespaces match. Đây là **đối tượng tham khảo** để xem cấu trúc và rủi ro, không phải một phép thử lab.

Nếu platform quyết định vận hành, cần có **controller health, Service endpoints, TLS cert rotation, RBAC, NetworkPolicy, rollout strategy, monitoring và break-glass** trước khi cài registration.

## 8. Tự gây bế tắc: vòng phụ thuộc vòng đời webhook

**Self-deadlock** xuất hiện khi một thành phần kiểm soát admission **chặn chính thao tác cần để sửa hoặc khôi phục nó**.

~~~mermaid
flowchart TD
    A["Webhook service unavailable"] --> B["API Server gọi webhook cho Pod CREATE"]
    B --> C["failurePolicy=Fail -> reject"]
    C --> D["Deployment webhook không tạo được replacement Pod"]
    D --> E["Webhook service vẫn không có Ready endpoint"]
    E --> A
~~~

Ví dụ:

1. Webhook Deployment có một Pod và certificate đã hết hạn.
2. Platform rollout certificate/Pod mới.
3. Admission configuration match **mọi Pod CREATE**, kể cả Pod webhook ở namespace policy-system.
4. API Server cố gọi webhook nhưng TLS handshake thất bại.
5. **failurePolicy: Fail** từ chối Pod replacement.
6. Không có Pod mới để phục hồi Service; việc rollout lặp lại vẫn bị chặn.

### 8.1. Các dạng vòng phụ thuộc thường gặp

| Vòng phụ thuộc | Vì sao nguy hiểm? | Hướng phòng tránh |
| --- | --- | --- |
| Webhook match Pod tạo chính webhook | Không có Pod mới khi service down | Exclude riêng namespace/backend bằng rule được quản trị |
| Webhook kiểm tra Secret TLS của chính nó | Cert rotation có thể bị block | Không match Secret renewals của backend; quản lý cert độc lập |
| Webhook kiểm tra Service/EndpointSlice của chính nó | Không sửa được Service khi đã hỏng | Scope chỉ workload resources cần thiết |
| Mutating sidecar webhook inject vào chính Pod của injector | Injector cần injector để khởi động | Không inject vào namespace/Pods của chính nó; kiểm soát exemption |
| Webhook cần CNI/DNS/NetworkPolicy đang lỗi | Control plane không reach được backend | Đảm bảo routing và dependencies; network reachability tests |
| Webhook cần CRD/policy data mà chính webhook chặn tạo | CRD/policy setup không hoàn tất | Bootstrap theo giai đoạn, exclude self-owned config resources |
| Webhook chỉ có một replica trên node vừa bị mất | Không có endpoints trong lúc reschedule | HA replicas, PDB/placement, restart plan |
| Webhook có TLS cert không khớp service DNS | Toàn bộ calls lỗi x509 | CA rotation, serving cert SAN testing |
| Webhook gọi lại API Server rồi yêu cầu một API write match chính nó | Có thể phát sinh nested admission/request dependencies | Tách request path, cache data, tránh API writes đồng bộ trong handler |
| Webhook đợi hệ thống ngoài trong admission handler | API requests bị giữ khi dependency chậm | Timeout ngắn, cache và graceful degraded behavior theo policy |

Không phải mọi nested API call là deadlock: **một webhook đọc một ConfigMap cache hợp lệ** khác với **handler đồng bộ tạo object bị webhook chính nó chặn**. Phải xác định dependency graph theo operation thực.

### 8.2. Điểm chặn có thể ở network, không chỉ controller

Kubernetes API server có thể gọi webhook qua Service routing do platform cung cấp. Sự cố có thể do:

- Không có Ready endpoints.
- kube-apiserver không route tới Service/Pod IP.
- CNI/network security policy chặn đường control-plane-to-webhook.
- Service port/targetPort/path cấu hình sai.
- TLS SAN thiếu tên DNS của Service.
- CA bundle không khớp chain của serving certificate.
- Backend trả không đúng AdmissionReview version/schema.
- Backend quá tải, timeout, hết connections.
- Storage/Secret mount certificate không thành công.
- Webhook Pod image không pull được.

**Đừng kết luận backend healthy chỉ vì Pod Running**; phải xem readiness, endpoints và khả năng thực sự nhận HTTPS từ control plane theo công cụ platform.

### 8.3. Một webhook lỗi có thể chặn nhiều controllers cùng lúc

Nếu webhook match Pod CREATE ở nhiều namespaces, một sự cố Service 2 phút có thể khiến:

- Deployment không tạo replacement Pods.
- Job controller không tạo Pod thực thi.
- StatefulSet không scale/failover.
- DaemonSet không đưa agent lên node mới.
- Cluster Autoscaler/Karpenter tạo node nhưng Pods vẫn không tạo được vì admission.
- Rollout của chính webhook bị mắc kẹt.

**Điều này là failure amplification**: một Service nhỏ trở thành dependency quan trọng của cả API write path. Ràng buộc phạm vi là cơ chế kiểm soát độ lan truyền lỗi, không chỉ tối ưu latency.

## 9. Thiết kế bootstrap path và tránh vòng lặp

### 9.1. Không bắt webhook phụ thuộc vào webhook khi bootstrap

Một quy trình có thể:

1. Tạo namespace **policy-system** với RBAC/NetworkPolicy đã review.
2. Cài ServiceAccount, Secrets TLS, ConfigMaps, Service, Deployment backend.
3. Đảm bảo webhook Pods/Service **Ready** với nhiều replicas và TLS hợp lệ.
4. Kiểm tra API server có thể gọi backend trên cluster được phép.
5. Đăng ký webhook **chỉ với namespaces opt-in**, ban đầu quan sát hoặc phạm vi hẹp.
6. Chạy tests allow/deny/unavailable/rollout trong staging.
7. Mở rộng scope từng giai đoạn, theo dõi error budget.
8. Bật fail-closed với những policy bắt buộc sau khi đã sẵn sàng recovery path.

**Đăng ký webhook Fail trên toàn cluster trước khi Service backend Ready** là một anti-pattern. Nó có thể khiến những resources thiết yếu bị chặn trước khi hệ thống chính sách sẵn sàng phục vụ.

### 9.2. Không match chính namespace hoặc resources cần để phục hồi

Phạm vi ngoại lệ có thể là:

- Namespace chỉ chứa chính backend webhook và supporting components, được quản trị riêng.
- Operations/Resources cụ thể dùng để sửa Deployment, Service, Endpoint, Secret TLS.
- Quy trình bootstrap/rotation được kiểm soát bằng identity/approval.

Nhưng **đừng miễn luôn một namespace chung chứa nhiều ứng dụng tenant**, vì họ có thể đặt workloads không tuân thủ vào vùng được bỏ kiểm tra. Nên tạo namespace system riêng, RBAC chặt và có audit.

### 9.3. Đảm bảo controller availability

Các thực hành thường có ích:

- Tối thiểu hai replicas webhook backend nếu workload quan trọng và provider cho phép.
- **PodDisruptionBudget** và phân bố replicas qua nodes/failure domains.
- **readinessProbe** kiểm tra handler đã load policy và TLS, không chỉ process lắng nghe socket.
- Requests/limits đúng để tránh OOM.
- Graceful shutdown/drain in-flight requests.
- Image digest và securityContext phù hợp.
- Tự bảo đảm không bị sidecar injection hoặc policy mutation của chính mình tạo vòng lặp.
- Quan sát certificate expiry, TLS CA bundle và Service DNS.
- Có node/headroom đủ để webhook Pods phục hồi nếu hạ tầng thiếu capacity.

**PDB không chống được node crash hoặc cloud zone outage**; HA phải xét node/zone, endpoints, Service routing và bootstrap.

### 9.4. TLS certificate rotation không được thành single point of failure

Webhook serving cert cần:

- SAN phù hợp hostname Service mà API server gọi, ví dụ **policy-webhook.policy-system.svc**.
- CA chain thống nhất với **clientConfig.caBundle**.
- Thời hạn hợp lệ và đồng hồ hệ thống chính xác.
- Rotation có overlap/two-phase trust phù hợp, tránh window API Server tin CA mới nhưng backend chỉ dùng cert cũ.
- Sẵn sàng rollback cert/config nếu API calls bắt đầu báo x509.
- Alert trước hạn expiry, test handshake.

**Đừng disable TLS verification** hay nhúng private key vào admission config để “giúp gọi được”. CA bundle chứa public CA certificates, còn private key phải được bảo vệ tại backend.

### 9.5. GitOps ownership và tác động lên rollback

Một người có thể patch **ValidatingWebhookConfiguration** bằng tay khi khẩn cấp nhưng GitOps reconcile ngay và ghi đè cấu hình. Ngược lại, một thay đổi GitOps sai có thể liên tục kích hoạt webhook lỗi.

Trước production cần định nghĩa:

- Nguồn desired state cho WebhookConfiguration, Namespace labels, policies, certificates.
- Chủ thể nào được phép tạm override và trong thời hạn nào.
- Cách **pause/reconcile** một đối tượng theo quy trình có audit.
- Kiểm tra webhook backend/Service đã khỏe trước khi re-enable enforcement.
- Khi nào phải rollback commit thay vì chỉ edit API object.

**Không sửa live object và bỏ mặc source of truth sai**. Break-glass cần có quy trình trở về trạng thái được quản lý.

## 10. Phục hồi khẩn cấp có kiểm soát (break-glass)

### 10.1. Khi nào cân nhắc?

Chỉ khi có bằng chứng admission webhook đang chặn recovery/availability quan trọng:

- Lỗi API requests hàng loạt với **failed calling webhook**.
- Backend không có endpoints, TLS expired, timeout lan rộng.
- Không tạo được replacement Pods của thành phần thiết yếu.
- Không có phương án khôi phục backend bình thường do chính webhook chặn thao tác.

**Không dùng break-glass chỉ để bypass một policy deny hợp lệ** (ví dụ Deployment thiếu owner label). Trường hợp đó cần sửa manifest hoặc xin ngoại lệ có phê duyệt.

### 10.2. Các bước điều phối

1. Kích hoạt incident, xác định commander/platform/security owner.
2. Thu thập log, timestamps, tên WebhookConfiguration, backend Service và request classes bị ảnh hưởng.
3. Phân biệt **backend unavailability** với **valid policy denial**.
4. Kiểm tra bản sao cấu hình trước sự cố và GitOps ownership.
5. Chọn thay đổi **ít mở rộng nhất** để phục hồi: sửa Service/cert/Deployment nếu có thể; nếu không, tạm exclude **những operations/namespaces thiết yếu** hoặc điều chỉnh failurePolicy cho webhook bị lỗi theo phê duyệt.
6. Đặt thời hạn rất ngắn, ticket, audit trail và người phụ trách theo dõi.
7. Kiểm tra Pod/Service phục hồi và admission errors giảm.
8. Khôi phục validation và failurePolicy/scope tiêu chuẩn, xác minh lại negative policy tests.
9. Postmortem và giảm dependency cycle để không cần break-glass lần sau.

**Thay đổi failurePolicy sang Ignore có thể tạo cửa sổ fail-open**. Trong thời gian đó phải theo dõi các requests vượt chính sách và những policy bù trừ; không coi đây là cách vận hành bình thường.

### 10.3. Quyền break-glass phải được chuẩn bị từ trước

Người xử lý có thể cần quyền **get/patch ValidatingWebhookConfigurations hoặc MutatingWebhookConfigurations**, namespace labels, Deployment/Service/Secret của backend, và các quyền liên quan cloud/provider. Những quyền này **cluster-scoped và nhạy cảm**.

Không cấp cho mọi developer quyền sửa WebhookConfiguration để phòng sự cố. Dùng nhóm được ủy quyền, xác thực mạnh, audit và quy trình khẩn cấp rõ; thử recovery drill ở staging.

### 10.4. Không phải lúc nào patch webhook cũng khả thi

Nếu chính admission chain đang chặn updates vào WebhookConfiguration hoặc API server không hoạt động/không route, có thể không thể áp dụng patch qua API. Khi đó cần **out-of-band cluster control plane recovery** của platform/provider theo runbook phù hợp, không hứa một lệnh kubectl sẽ luôn cứu được.

Một thiết kế tốt **tránh policy match/khóa chính API requests thiết yếu dùng để sửa chính sách** ngay từ đầu.

## 11. Khi nào ngoại lệ được chấp nhận?

Ngoại lệ cần được đánh giá theo **tính cần thiết, phạm vi, rủi ro, thời gian và khả năng kiểm chứng**.

### 11.1. Ngoại lệ phục vụ hạ tầng

Ví dụ một CSI node plugin cần quyền đặc biệt, một cert-controller bootstrap cần tạo Secret khi policy webhook chưa sẵn sàng. Nếu không thể harden ngay:

- Chỉ riêng system namespace hoặc ServiceAccount được quản trị.
- Policy exception được mô tả rõ tài nguyên, operation.
- Network/RBAC/Secret controls bù trừ.
- Không để application team tạo workload tự do vào vùng ngoại lệ.
- Có telemetry cho mọi đối tượng được miễn.

### 11.2. Ngoại lệ tạm thời cho legacy app

Ví dụ ứng dụng Java cũ còn ghi ra image filesystem hoặc thiếu label chuẩn. Thay vì miễn cả production namespace:

- Gắn issue/remediation owner.
- Dành namespace/selector hẹp, cân nhắc selector có bị tenant sửa được không.
- Kiểm thử application và image mới.
- Ghi thời hạn ngắn và yêu cầu auto-reminder/review.
- Thu hồi exemption qua pull request, chạy lại tests.

### 11.3. Ngoại lệ rollout canary

Một policy mới có thể áp **Warn/Audit** ở namespace canary trước, rồi **Deny** sau. Đây là **triển khai từng giai đoạn**, không đồng nghĩa bỏ qua kiểm soát vĩnh viễn. Đội security cần biết rõ trạng thái và điều kiện promotion.

### 11.4. Ngoại lệ không bao giờ là cách sửa schema/app bug

Nếu request tạo object không đúng schema, hoặc ServiceAccount không có quyền RBAC, ngoại lệ policy không giải quyết đúng lớp lỗi. Trước tiên xác định lỗi thuộc **authorization**, **admission**, **validation**, **network**, **storage** hay **runtime**.

## 12. Kiểm thử phải bao gồm cả khi webhook thất bại

Một bộ policy tests không chỉ chứng minh một object hợp lệ được allow và một object sai bị deny. Nó còn phải kiểm tra **failure mode của chính admission infrastructure**.

| Tình huống | Kết quả cần xác minh | Rủi ro nếu bỏ sót |
| --- | --- | --- |
| Object hợp lệ/đúng namespace | Được phép (nếu các policies khác cũng cho) | False positive chặn release |
| Object vi phạm rule | Deny hoặc Warn/Audit như policy định nghĩa | Policy bypass |
| Namespace không thuộc scope | Không gọi policy không áp dụng | Scope lan rộng |
| Namespace exempt được duyệt | Hành vi chính xác theo exception | Exemption mở quá rộng |
| Object thiếu label/field | Expression xử lý null/absent an toàn | CEL error/false deny |
| CREATE | Policy match operation cần bảo vệ | Bỏ sót object mới |
| UPDATE/PATCH | Policy không bị né qua update | Bypass sau create |
| DELETE | Có chủ đích cho phép/chặn? | Khóa recovery/cleanup |
| Subresource UPDATE | Endpoint đúng được đánh giá? | /scale hoặc /status bị bỏ sót |
| oldObject/newObject | Mutation/update không vô tình bypass | Object selector race |
| API versions khác | Equivalent/Exact đúng | Một version không được bảo vệ |
| Server dry-run | sideEffects và warnings phù hợp | Pipeline test sai |
| Webhook backend unavailable | Fail/Ignore đúng theo mục tiêu | Outage hoặc fail-open |
| TLS cert expired/CA mismatch | Phát hiện và recovery path hoạt động | Dừng toàn API writes |
| Timeout/slow dependency | API latency trong SLO | Queue/choke control plane |
| Webhook rollout/cert rotation | Không tự chặn Pod/Secret sửa nó | Self-deadlock |
| Multiple policies cùng match | Không bị conflict hoặc unintended deny | Khó debug/operation break |
| Managed provider upgrade | API/schema/CRD compatibility | Policy drift |
| Namespace label bị thay | Scope có bypass được không | Tenant escape |
| Controller retries | Không tạo loops hoặc spam logs | Error amplification |
| Emergency rollback | Restore enforcement và kiểm thử lại | Quên mở lại kiểm soát |

**Kiểm thử lỗi backend phải thực hiện trong cluster staging/fault-injection được phê duyệt**, không tự tắt production webhook, scale xuống 0 hay xóa Service của controller đang phục vụ cả cluster.

## 13. Lab hai cấp: kiểm thử admission mà không phá webhook

Lab chia thành hai cấp độc lập:

1. **Cấp A — chỉ đọc và phân tích:** xem những admission APIs/policies hiện có, đọc Events/errors và chạy dry-run object thử nghiệm trong namespace được phép. Không cần tạo webhook hay thay cluster policy.
2. **Cấp B — tùy chọn khi được platform phê duyệt:** tạo một **ValidatingAdmissionPolicy** và **ValidatingAdmissionPolicyBinding** giới hạn **ConfigMaps trong namespace lab được gắn nhãn đặc biệt**, bắt đầu bằng **Warn/Audit**. Sau khi có tests, mới có thể chuyển **Deny/Audit** trong staging, rồi cleanup.

**Không cài một ValidatingWebhookConfiguration có Service backend không tồn tại để kiểm tra Fail/Ignore.** Một webhook fail-closed chưa có backend có thể chặn API writes của workloads khác, trái mục tiêu lab.

### 13.1. Quy tắc an toàn của lab

- Chỉ trên cluster **staging/lab** đã được tổ chức cho phép.
- Không thay **kube-system**, **production**, Namespaces của người khác hoặc webhooks đang chạy.
- Không tạo Pod privileged, không mount hostPath, không dùng token hay Secret thật.
- Không tạo LoadBalancer hoặc cloud resources tính phí.
- **Cấp A** chỉ đọc/tạo một số ConfigMaps thử qua server-side dry-run, không đổi cluster policy.
- **Cấp B** cần quyền tạo cluster-scoped ValidatingAdmissionPolicy/Binding; **không được tự cấp quyền này** nếu account không có.
- Phải xác minh không có policy objects trùng tên, namespace mới thuộc quyền và nhãn scope là duy nhất.
- Ghi nhận GitOps ownership; nếu policy được GitOps quản lý, sửa source of truth thay vì thao tác thủ công.
- Không thử nghiệm backend-unavailable bằng cách tắt production admission controller.

### 13.2. Bước 1 — Xác minh context và API support

~~~bash
kubectl config current-context
kubectl version

kubectl api-resources --api-group=admissionregistration.k8s.io
kubectl auth can-i get validatingwebhookconfigurations.admissionregistration.k8s.io
kubectl auth can-i get mutatingwebhookconfigurations.admissionregistration.k8s.io
kubectl auth can-i create namespaces
~~~

Nếu VAP không có trong kết quả discovery, **không tự cài CRDs**. ValidatingAdmissionPolicy là API do Kubernetes phục vụ trên những phiên bản hỗ trợ; thiếu resource có thể do phiên bản/feature configuration/provider. Học ở Cấp A và hỏi platform team.

Nếu không có quyền **get** cluster-scoped WebhookConfigurations, chỉ xem namespace/policy thông tin đã được owner cấp; không tăng RBAC để xem tất cả security configurations.

### 13.3. Bước 2 — Quan sát webhooks hiện có (read-only)

Khi được cho phép:

~~~bash
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get validatingadmissionpolicies.admissionregistration.k8s.io
kubectl get validatingadmissionpolicybindings.admissionregistration.k8s.io
~~~

Chọn một webhook **được platform xác nhận cho phép quan sát**:

~~~bash
kubectl get validatingwebhookconfiguration <approved-name> -o yaml
~~~

Đối chiếu:

- **webhooks[].name** và **clientConfig.service**.
- API versions và resource rules.
- **failurePolicy**, **timeoutSeconds**, **sideEffects**.
- namespaceSelector/objectSelector/matchConditions.
- Cert CA bundle presence (không cần in hoặc chia sẻ mọi dữ liệu).
- Backend namespace/Service owner.
- Admission controller có phương án recovery khi Service hỏng không.

**Đọc config không cho thấy backend thực sự healthy**. Quan sát Service/EndpointSlice và health theo phạm vi được phép ở phần runbook.

### 13.4. Bước 3 — Namespace thử nghiệm có nhãn duy nhất

Nếu platform phê duyệt, dùng tên **admission-lab-008**. Trước khi tạo:

~~~bash
kubectl get namespace admission-lab-008
kubectl auth can-i create namespaces
~~~

Nếu đã tồn tại và không thuộc quyền bạn, **không ghi đè**; chọn namespace thử nghiệm khác và đổi đồng bộ các tên/selector trong bài.

Lưu file **namespace-lab.yaml**:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: admission-lab-008
  labels:
    training.example.com/policy-lab: "admission008"
    app.kubernetes.io/part-of: policy-training
~~~

Nhãn **training.example.com/policy-lab** đóng vai trò **selector của policy lab**. Nó chỉ có tác dụng khi policy/binding Cấp B được cài. Đây không phải bypass label; không dùng nó trên namespaces production.

~~~bash
kubectl apply --dry-run=server -f namespace-lab.yaml
kubectl apply -f namespace-lab.yaml

kubectl auth can-i create configmaps -n admission-lab-008
kubectl get namespace admission-lab-008 --show-labels
~~~

Nếu không được phép create namespace, sử dụng namespace được cấp với label policy được đội platform quản lý; **đừng patch namespace dùng chung** để lôi workload khác vào phạm vi test.

### 13.5. Bước 4 — Hai ConfigMaps mẫu

Lưu **cm-valid.yaml**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: reviewed-config-008
  namespace: admission-lab-008
  labels:
    training.example.com/owner: "platform-lab"
data:
  note: "non-sensitive-test-data"
~~~

Lưu **cm-invalid.yaml**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: missing-owner-008
  namespace: admission-lab-008
data:
  note: "non-sensitive-test-data"
~~~

Cả hai chỉ chứa dữ liệu giả, không có credentials. Chúng khác nhau ở label **training.example.com/owner**.

**Ở Cấp A**, chưa có policy lab thì **cả hai có thể được API server chấp nhận** nếu các policies khác cho phép. Điều đó **không phải thất bại**: policy lab chưa tồn tại nên không có rào cản cần kiểm thử.

~~~bash
kubectl create --dry-run=server -f cm-valid.yaml
kubectl create --dry-run=server -f cm-invalid.yaml
~~~

**Dry-run không tạo ConfigMap thật**. Nếu cluster có webhooks không hỗ trợ dry-run, API server có thể từ chối; đừng chuyển sang create thật chỉ để “bypass lỗi dry-run”.

## 14. Lab Cấp B: ValidatingAdmissionPolicy có scope hẹp

### 14.1. Điều kiện bắt buộc trước khi cài policy

Chỉ tiếp tục khi:

- Platform team **đã phê duyệt** cài cluster-scoped test policy và Binding.
- Kubernetes hỗ trợ **admissionregistration.k8s.io/v1** cho **ValidatingAdmissionPolicy**.
- Không có object cùng tên thuộc tenant/người khác.
- Namespace **admission-lab-008** chỉ chứa object học tập.
- Tài khoản có quyền tạo policy/binding, hoặc admin được ủy quyền thực hiện.
- Source-of-truth và kế hoạch cleanup/rollback rõ.
- Phạm vi policy **chỉ ConfigMaps namespaced**, không match Pods, Secrets, Nodes, Namespaces hoặc chính policy/webhook resources.

Kiểm tra quyền:

~~~bash
kubectl auth can-i create validatingadmissionpolicies.admissionregistration.k8s.io
kubectl auth can-i create validatingadmissionpolicybindings.admissionregistration.k8s.io
kubectl get validatingadmissionpolicy owner-label-lab-008
kubectl get validatingadmissionpolicybinding owner-label-lab-binding-008
~~~

**Có quyền create không có nghĩa bạn được phép tự quyết thay đổi security controls**; cần governance approval và kiểm tra admission policies khác có thể tác động cluster-scoped objects.

### 14.2. Bước 5 — Lưu vap-owner-lab.yaml

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: owner-label-lab-008
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["configmaps"]
        scope: Namespaced
  validations:
    - expression: "has(object.metadata.labels) && 'training.example.com/owner' in object.metadata.labels && object.metadata.labels['training.example.com/owner'] != ''"
      message: "ConfigMap trong namespace lab phải có label training.example.com/owner không rỗng"
~~~

Điểm cần học:

- Policy là **cluster-scoped**, nhưng được Binding giới hạn phạm vi theo namespace trong bước sau.
- Kiểm tra trên **ConfigMap CREATE/UPDATE**, không match Pods/Secrets/Namespaces.
- Biểu thức CEL xử lý **thiếu labels** bằng **has(object.metadata.labels)** trước khi kiểm tra key.
- Có label **training.example.com/owner** và value khác chuỗi rỗng sẽ đạt kiểm tra.
- **failurePolicy: Fail** áp khi evaluation/error theo semantics của VAP; khi Binding chỉ Warn/Audit, không có Deny action để chặn những validations thông thường.
- Không dùng biểu thức có API call hoặc network dependency; CEL được đánh giá trong API Server.
- Nếu cluster còn admission policy khác, ConfigMap hợp lệ theo rule này vẫn có thể bị từ chối ở lớp khác.

### 14.3. Bước 6 — Lưu vap-binding-warn.yaml

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: owner-label-lab-binding-008
spec:
  policyName: owner-label-lab-008
  validationActions:
    - Warn
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        training.example.com/policy-lab: "admission008"
~~~

Binding chỉ áp dụng cho những request **ConfigMap namespaced** có namespace mang label lab. **Warn/Audit** giúp quan sát mà không dùng **Deny** làm mất availability trong giai đoạn đầu.

**Cảnh báo về namespace selector:** Kubernetes đánh giá Namespace labels, nên ai được phép sửa namespace labels cũng có thể ảnh hưởng policy scope. Trong production phải bảo vệ việc sửa nhãn chọn policy, nếu không actor có thể tự opt-out.

### 14.4. Bước 7 — Dry-run policy object rồi mới cài

~~~bash
kubectl apply --dry-run=server -f vap-owner-lab.yaml
kubectl apply --dry-run=server -f vap-binding-warn.yaml
~~~

**Dry-run policy chỉ xác minh các policy objects có thể được API Server chấp nhận**, không kích hoạt một quy tắc mới để các ConfigMaps ở bước 4 tự động được kiểm tra. Chỉ khi policy và Binding **được cài thật**, chúng mới ảnh hưởng requests sau đó.

Nếu được admin phê duyệt:

~~~bash
kubectl apply -f vap-owner-lab.yaml
kubectl apply -f vap-binding-warn.yaml

kubectl get validatingadmissionpolicy owner-label-lab-008 -o yaml
kubectl get validatingadmissionpolicybinding owner-label-lab-binding-008 -o yaml
~~~

Xem **status/type conditions** nếu API/version cung cấp. Không vội tuyên bố test thành công nếu Binding chưa liên kết đúng Policy hoặc policy chưa được API server thực thi.

### 14.5. Bước 8 — So sánh valid và invalid dry-run

~~~bash
kubectl create --dry-run=server -f cm-valid.yaml
kubectl create --dry-run=server -f cm-invalid.yaml
~~~

Kỳ vọng trong môi trường không có policies khác xung đột:

| Manifest | VAP expression | Binding Warn/Audit | Kết quả dry-run |
| --- | --- | --- | --- |
| **cm-valid.yaml** | true | Không violation | Request có thể thành công |
| **cm-invalid.yaml** | false | Warning/audit | Request vẫn có thể thành công và báo warning |
| ConfigMap ở namespace không match | Policy không áp | Không có warning từ policy lab | Không chịu policy lab |
| Pod CREATE trong admission-lab-008 | Policy không match resource | Không ảnh hưởng bởi VAP lab | Vẫn chịu policies khác |

Nếu **cm-invalid.yaml** không hiển thị warning, đừng đoán policy không hoạt động: xác minh Binding, namespace selector, v1 API support, client warning output, policy status và audit/warn behavior. Nếu API server trả lỗi validation, xem YAML/CEL error và admission policies khác.

### 14.6. Warn và Audit không giống kết quả Deny

Trong giai đoạn này **không có Deny action**. Một validation trả false được phát tín hiệu, nhưng Binding không dùng nó để từ chối (trừ lỗi/điều kiện khác). Bài học:

~~~text
Expression false
  + validationActions: [Warn, Audit]
  -> warning/audit, request có thể thành công

Expression false
  + validationActions: [Deny, Audit]
  -> admission deny, request thất bại
~~~

Tùy schema, **Deny và Warn có thể không được kết hợp trong cùng một Binding**, nên không sửa thành **[Deny, Warn, Audit]** rồi kỳ vọng API luôn chấp nhận. Hãy đối chiếu schema và chọn actions theo mẫu được hỗ trợ.

## 15. Lab Cấp B tùy chọn: chuyển Warn/Audit sang Deny/Audit

**Đây là bước chỉ dành cho staging đã được phê duyệt**. Nó làm thay đổi hành vi admission đối với ConfigMaps mới/updates trong namespace lab.

### 15.1. Chuẩn bị rollback và phạm vi

Trước khi nâng:

- Đã xác minh namespace selector không match bất kỳ namespace production nào.
- Các objects Cấp B tên **owner-label-lab-008** là do team lab tạo.
- Đã thu thập warning từ invalid ConfigMap.
- Có thể phục hồi Binding về **Warn/Audit** bằng source-of-truth.
- Có người chịu trách nhiệm cleanup sau thử nghiệm.
- Không có controller production phụ thuộc vào ConfigMaps trong namespace lab.

### 15.2. File binding-deny dành riêng lab

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: owner-label-lab-binding-008
spec:
  policyName: owner-label-lab-008
  validationActions:
    - Deny
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        training.example.com/policy-lab: "admission008"
~~~

Chỉ khác Binding Warn/Audit ở **validationActions**. Nó vẫn chỉ match ConfigMap CREATE/UPDATE theo Policy và namespace label đã chọn.

**Không apply file này vào cluster dùng chung nếu chưa có approval.** Dù scope hẹp, VAPBinding là cluster-scoped API object có tác động thực đến admission.

### 15.3. Thử server-side dry-run theo pha

Sau khi admin áp dụng Binding Deny/Audit đúng namespace lab:

~~~bash
kubectl create --dry-run=server -f cm-valid.yaml

# Kỳ vọng bị admission deny (test âm tính có chủ đích):
kubectl create --dry-run=server -f cm-invalid.yaml
~~~

Bảng kết quả:

| Test | Kỳ vọng |
| --- | --- |
| ConfigMap có owner label không rỗng | Được phép qua policy lab |
| ConfigMap thiếu owner label | Bị deny bởi policy lab |
| Một Pod ở namespace lab | Không bị policy lab này chặn |
| ConfigMap ở namespace khác không có nhãn chọn | Không bị policy lab này tác động |
| ConfigMap trong namespace lab update để xóa owner | Phải được kiểm tra theo UPDATE operation |
| Bindings bị xóa sau cleanup | Policy không còn áp dụng qua Binding đó |

**Đừng tạo Pod privileged hoặc Secret thật để thử Deny.** Chính sách lab chỉ kiểm tra một label ConfigMap, không cần workload đặc quyền.

### 15.4. Kiểm thử UPDATE chứ không chỉ CREATE

Một policy chỉ bảo vệ CREATE có thể bị bypass khi object đã tồn tại và bị sửa. Vì vậy cần kiểm tra UPDATE/patch. Có thể làm trên một **ConfigMap giả đã được tạo thật trong namespace lab** khi được cho phép, hoặc phân tích tương ứng bằng test cases.

**Đừng patch ConfigMap production** để thử policy. Với dry-run UPDATE, cần đảm bảo object target tồn tại ở API server và request được thực thi với đúng API operation; nếu target không tồn tại, lỗi NotFound không chứng minh validation đúng.

### 15.5. Rollback về Warn/Audit

Sau khi có kết quả:

~~~bash
kubectl apply -f vap-binding-warn.yaml
kubectl get validatingadmissionpolicybinding owner-label-lab-binding-008 -o yaml
~~~

Thực hiện bởi người có quyền, theo source-of-truth. Kiểm tra warning test lại một lần để xác nhận Deny đã được thu hồi, **không chỉ nhìn file local**.

### 15.6. Cleanup theo đúng thứ tự

Khi lab hoàn tất và không có controller phụ thuộc:

~~~bash
kubectl delete validatingadmissionpolicybinding \
  owner-label-lab-binding-008 --ignore-not-found

kubectl delete validatingadmissionpolicy \
  owner-label-lab-008 --ignore-not-found
~~~

**Delete Binding trước** để policy không còn áp dụng trong namespace lab. Sau khi kiểm tra namespace chỉ có resources do chính bạn tạo:

~~~bash
kubectl get all,configmaps -n admission-lab-008
kubectl delete namespace admission-lab-008
~~~

**Xóa Namespace có thể xóa mọi objects bên trong.** Chỉ dùng lệnh nếu namespace do bạn tạo riêng, không có tài nguyên của nhóm khác. Nếu không chắc, **dừng cleanup và báo platform owner**, không delete.

### 15.7. Những kết luận được phép rút ra

Lab chứng minh **VAP validationAction Warn/Audit so với Deny/Audit cho một ConfigMap trong một namespace được gắn nhãn**. Nó **không chứng minh** webhook TLS, NetworkPolicy, controller readiness hay failover đã được kiểm thử.

Muốn test webhook unavailable/self-deadlock, cần **cluster staging/fault-injection riêng** và test plan với platform team; không dùng lab VAP này để suy external webhook luôn an toàn.

## 16. Runbook: nhận diện lỗi admission và khoanh vùng

Khi CI/CD báo lỗi sau một thay đổi policy, cần xác định **policy trả deny hợp lệ** hay **API server không thể gọi webhook**. Hai tình huống có hướng xử lý rất khác.

~~~mermaid
flowchart TD
    A["API write thất bại"] --> B{"Lỗi thuộc RBAC/authentication?"}
    B -->|Có| C["Xem danh tính, RoleBinding, token"]
    B -->|Không| D{"Thông điệp denied by policy?"}
    D -->|Có| E["Rule, object, namespace, version, exemption"]
    D -->|Không| F{"failed calling webhook / timeout / x509?"}
    F -->|Có| G["WebhookConfig, Service, endpoints, TLS, connectivity"]
    F -->|Không| H["Schema, quota, other admission, API health"]
    G --> I{"Đường sửa backend còn hoạt động?"}
    I -->|Có| J["Sửa service/cert/deployment theo GitOps"]
    I -->|Không| K["Break-glass được phê duyệt, phạm vi nhỏ"]
    J --> V["Regression positive/negative tests"]
    K --> V
    E --> V
~~~

### 16.1. Đọc trọn thông điệp lỗi

Ví dụ deny hợp lệ:

~~~text
Error from server (Forbidden): admission webhook
"require-owner.example.com" denied the request:
Deployment must have owner label
~~~

Ví dụ webhook unavailable:

~~~text
Error from server (InternalError):
Internal error occurred: failed calling webhook
"require-owner.example.com": Post
"https://policy-webhook.policy-system.svc:443/validate":
context deadline exceeded
~~~

Ví dụ chứng chỉ:

~~~text
failed calling webhook "...":
x509: certificate signed by unknown authority
~~~

**Các thông điệp là minh họa**, không phải logs được đọc từ cluster thực. Chúng cho thấy một lỗi policy validation và một lỗi infrastructure **không nên được sửa bằng cùng hành động**.

### 16.2. Kiểm tra webhook configuration (chỉ đọc)

Với tên đã xác định từ lỗi và quyền được cấp:

~~~bash
kubectl get validatingwebhookconfiguration <webhook-config-name> -o yaml
kubectl get mutatingwebhookconfiguration <webhook-config-name> -o yaml
~~~

Không nhất thiết cả hai command đều có resource trùng tên; dùng đúng loại và tên đã xác minh.

Đọc:

- **webhooks[].name** khớp tên trong lỗi.
- **clientConfig.service.namespace/name/path/port**.
- **caBundle** có tồn tại/hợp lệ theo quy trình cert platform.
- **admissionReviewVersions** backend có hỗ trợ không.
- **rules**, **matchPolicy**, **namespaceSelector/objectSelector**, **matchConditions**.
- **failurePolicy**, **timeoutSeconds**, **sideEffects**.
- Có policy khác cùng match resource không.

**Không chia raw configuration với internal hostnames, selectors hoặc thông tin bảo mật ra kênh công khai.** caBundle thông thường chứa public CA, nhưng bản dump có thể chứa metadata infrastructure nhạy cảm.

### 16.3. Kiểm tra Service, EndpointSlice và backend

Sau khi xác định Service là **policy-webhook** ở **policy-system**:

~~~bash
kubectl -n policy-system get service policy-webhook -o wide

kubectl -n policy-system get endpointslices \
  -l kubernetes.io/service-name=policy-webhook

kubectl -n policy-system get deployments,pods -o wide
kubectl -n policy-system describe deployment <webhook-deployment>
~~~

Nếu quyền cho phép:

~~~bash
kubectl -n policy-system logs deployment/<webhook-deployment> \
  --since=15m --tail=200
~~~

Cần trả lời:

1. Service tên/namespace/port có khớp clientConfig không?
2. EndpointSlices có endpoints **Ready** phù hợp?
3. Deployment backend có đủ replicas/Ready?
4. Pod bị OOM, ImagePullBackOff, FailedScheduling, FailedMount hay cert Secret mount lỗi?
5. NetworkPolicy/firewall có chặn **kube-apiserver → Service backend** theo kiến trúc cluster không?
6. Backend có nhận AdmissionReview v1 và trả response đúng UID/schema không?
7. Có lỗi config policy hoặc external API timeout trong logs không?

**Port-forward thành công từ laptop đến webhook Pod chỉ chứng minh một đường kết nối khác**, không bảo đảm kube-apiserver control plane có thể gọi Service qua tuyến network mà cluster thực sự dùng. Khi nghi network/control-plane routing cần phối hợp platform/provider.

### 16.4. TLS: xác minh đúng người sở hữu

Những nguyên nhân thường thấy:

| Lỗi | Kiểm tra | Không nên làm |
| --- | --- | --- |
| **x509 unknown authority** | caBundle có khớp CA ký serving cert? | Disable TLS verification |
| **x509 expired/not yet valid** | Cert validity, clock, rotation controller | Copy private key ra workstation tùy tiện |
| **certificate valid for X, not Y** | SAN có đúng Service DNS mà API Server gọi? | Đổi Service random để “khớp” |
| **TLS handshake timeout** | Network path, server load, ports | Chỉ tăng timeoutSeconds lên tối đa |
| **connection refused** | Ready endpoints, targetPort, process listener | Đổi failurePolicy không review |
| **no endpoints available** | Readiness, Service selector, Pods | Force delete EndpointSlices |
| **HTTP 404/invalid AdmissionReview** | Webhook path/handler/schema/version | Mở toàn rules wildcard |

Cert rotation cần owner, CA overlap/rollover plan và monitoring. Không in token hoặc private key trong ticket.

### 16.5. Controller template bị từ chối nhưng Pod không tồn tại

~~~bash
kubectl -n production get deployments,replicasets,pods -o wide
kubectl -n production describe replicaset <rs-name>
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Nếu ReplicaSet **FailedCreate** ghi webhook deny, sửa **Deployment template/source**, không chỉnh Pod đã không được tạo. Nếu error là webhook timeout, xử lý backend và scope trước.

Tương tự, Job/CronJob/StatefulSet/DaemonSet controllers có thể gặp admission rejection ở bước tạo Pod.

### 16.6. Khi nào là lỗi policy CEL?

Với **ValidatingAdmissionPolicy**:

- **Expression false:** validation failure được xử lý theo validationActions của Binding.
- **CEL type error/unknown field:** xem API schema và failurePolicy; có thể trở thành policy evaluation failure.
- **Param binding absent:** nếu dùng paramKind/paramRef, xem parameterNotFoundAction và param availability.
- **Binding scope sai:** namespaceSelector/objectSelector/matchResources có thể không match như kỳ vọng.
- **Resource API khác:** CRD không có hoặc API version khác.

**VAP không có external Service/backend để inspect**, nên lỗi của nó không có cùng root cause TLS/webhook endpoint. Đừng tìm Service khi policy là CEL native.

## 17. Giám sát webhook như một dịch vụ phụ thuộc control plane

### 17.1. Các SLI quan trọng

| Chỉ số | Ý nghĩa |
| --- | --- |
| **Admission request rate** theo webhook/policy | Sức tải API request path |
| **Admission decision allow/deny** | Mức vi phạm thật, false positive |
| **Admission webhook call errors** | Network/TLS/endpoint errors |
| **Admission latency p50/p95/p99** | Chi phí thêm vào API write |
| **Timeout count** | Webhook/dependency quá chậm |
| **Fail-open count hoặc tỷ lệ** | Requests được cho qua vì error khi policy Ignore |
| **Backend available replicas** | Sức khỏe Deployment policy service |
| **Ready EndpointSlice endpoints** | Service có backend sẵn sàng |
| **Certificate days-to-expiry** | Nguy cơ TLS outage |
| **Policy/exemption count** | Diện tích bảo mật bị nới |
| **Denied requests theo namespace/resource** | Tác động release và mức độ tuân thủ |
| **API server write error/latency** | Tác động lên cluster khi webhook hỏng |

Một số Kubernetes versions/managed services xuất các metrics như **apiserver_admission_webhook_admission_duration_seconds** hoặc **apiserver_admission_webhook_rejection_count**. **Tên/labels và khả năng truy cập thay đổi theo phiên bản/provider**; hãy dùng telemetry contract được platform xác minh, không xây alerts dựa trên tên metric đoán trước.

### 17.2. Khi nào cần alert?

Những tín hiệu đáng báo:

- Webhook backend không có Ready endpoints nhưng registration còn **Fail** và vẫn match production requests.
- Admission webhook timeout/rejections tăng đột ngột sau deploy.
- TLS certificate sắp hết hạn hoặc CA bundle chưa được cập nhật.
- API write latency vượt SLO trên resources do webhook kiểm tra.
- FailurePolicy Ignore đang cho qua lỗi gọi webhook liên tục.
- Exemptions tăng bất thường, thiếu expiry/owner.
- CI/CD releases bị block theo nhiều namespaces cùng một webhook.
- Webhook pods không thể rollout/scale vì chính admission errors.
- ConfigMap/Secret của webhook bị cập nhật ngoài GitOps, audit trail có bất thường.

**Không alert chỉ dựa vào deny count tuyệt đối**: một policy đang chặn request xấu đúng mục tiêu cũng tăng deny count. Cần phân biệt expected denial với service failure và impact SLO.

### 17.3. Correlation ID và audit

AdmissionReview request có **UID** để backend phản hồi đúng request. Khi vận hành, logging có thể gắn:

- AdmissionReview UID hoặc request correlation ID đã được scrub.
- Webhook name, policy revision.
- Namespace, API group/resource/operation.
- Admission decision và lý do dạng ngắn.
- Thời gian xử lý, dependency latency.
- Error kind/timeout count.

Tránh log nguyên Pod spec/Secret data/token; chúng có thể chứa credentials. Một **policy denial log** nên đủ chẩn đoán nhưng không lộ thông tin nhạy cảm của workloads.

### 17.4. Load testing đúng nơi

Thử performance admission ở **staging**:

- Batch CREATE/UPDATE những objects giả không nhạy cảm.
- Đo p95/p99 latency và throughput.
- Thử webhook backend rolling restart khi request load hợp lý.
- Thử certificate rotation theo runbook.
- Test timeout/Unavailable với fault injection **chỉ trong cluster cô lập**.
- Xác nhận HA pod distribution, readiness và autoscaling nếu áp dụng.
- Kiểm tra những requests dùng để sửa backend vẫn hoạt động khi webhook unavailable.

**Không tạo flood API requests trên production** để kiểm thử admission throughput; nó có thể ảnh hưởng cả cluster control plane.

## 18. Tính đúng đắn của webhook handler

### 18.1. AdmissionReview phải được xử lý chuẩn

Một validating webhook backend thường nhận JSON kiểu:

~~~json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "request": {
    "uid": "example-uid",
    "operation": "CREATE",
    "namespace": "admission-lab-008",
    "kind": {"group": "", "version": "v1", "kind": "ConfigMap"},
    "resource": {"group": "", "version": "v1", "resource": "configmaps"},
    "name": "example-config",
    "object": {
      "apiVersion": "v1",
      "kind": "ConfigMap",
      "metadata": {"name": "example-config", "namespace": "admission-lab-008"}
    }
  }
}
~~~

Đây là **JSON tối giản minh họa**, không mô tả đầy đủ mọi trường AdmissionReview thực. Backend phải kiểm tra schema/fields an toàn và trả response tương ứng, ví dụ:

~~~json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "example-uid",
    "allowed": false,
    "status": {
      "code": 403,
      "message": "Missing required owner label"
    }
  }
}
~~~

**response.uid phải khớp request.uid**. Lý do denial nên cụ thể và không chứa Secret, token, thông tin cá nhân hoặc dữ liệu nhạy cảm.

### 18.2. Validating webhook không được mutate object

Validating webhook đưa ra decision allow/deny và có thể truyền warnings/audit annotations theo API. Nó **không dùng JSONPatch để thay Pod** như mutating webhook.

Nếu validation đòi thêm label, hãy:

- Hướng dẫn tác giả thêm label vào manifest;
- Hoặc dùng **mutating webhook** riêng với giới hạn và idempotency rõ;
- Hoặc dùng admission policy mặc định hóa được platform hỗ trợ, nếu phù hợp.

**Không gọi Kubernetes API để patch object đang được validate trong handler**; đây là đường vòng dễ gây race/deadlock và khó kiểm toán.

### 18.3. Mutating webhook và reinvocation

Mutating webhook cần trả JSONPatch đúng schema, xử lý repeated invocations và không thêm trùng sidecar/volume/environment variable.

Một handler không idempotent có thể tạo:

~~~text
Lần 1: thêm sidecar
Lần 2: lại thêm sidecar cùng tên
=> Pod invalid, admission failure hoặc conflict
~~~

Chính sách **reinvocationPolicy** phụ thuộc API/version và không nên được dùng để biện minh handler thiếu idempotency.

### 18.4. sideEffects và dry-run

Trong WebhookConfiguration:

~~~yaml
sideEffects: None
~~~

có nghĩa webhook tuyên bố không gây side effects ngoài phạm vi admission. Nếu webhook có side effects cho requests bình thường nhưng **không có side effects khi dry-run**, kiểu **NoneOnDryRun** có thể phù hợp theo API semantics và phải được implement đúng.

**Không khai báo None chỉ để kubectl --dry-run=server chạy được** nếu backend thực sự ghi DB, tạo cloud resource hoặc gửi notifications trong admission handler. Những hành vi đó có thể vi phạm hợp đồng dry-run và gây hậu quả không mong muốn.

Webhook khai báo sideEffects không hỗ trợ dry-run có thể khiến API server từ chối dry-run request thay vì gọi webhook; cần xử lý đúng thiết kế, không bỏ qua tests.

### 18.5. Không gọi external dependency đồng bộ nếu không bắt buộc

Một webhook query registry/network policy API/secret store đồng bộ cho mỗi Pod CREATE có thể trở thành bottleneck và tạo dependency outage. Một số cách giảm rủi ro:

- Cache policy data với TTL đã đánh giá rủi ro freshness.
- Tách validation thuần từ dữ liệu ngoài thành background attestation khi được policy cho phép.
- Định nghĩa timeout/bulkhead/circuit breaker phù hợp.
- Giữ response nhanh; có observability khi fallback xảy ra.
- Không tạo nested API writes trong critical admission handler.
- Có kế hoạch khi cache stale hoặc external service unavailable: fail-open/fail-closed theo risk policy.

**Không được biến webhook thành công cụ gọi hàng chục dịch vụ khác trước mỗi request** nếu chưa có latency/error budget và dependency review.

## 19. GitOps, RBAC và phân tách ownership

### 19.1. Admission configuration là tài nguyên bảo mật cấp cluster

**MutatingWebhookConfigurations**, **ValidatingWebhookConfigurations**, **ValidatingAdmissionPolicies**, **ValidatingAdmissionPolicyBindings** thường là cluster-scoped. Quyền create/patch/delete chúng ảnh hưởng nhiều namespaces và workloads.

Application team thường nên:

- Viết manifest tuân thủ policy.
- Đề nghị exemption có lý do/hạn.
- Kiểm thử dry-run trong namespace được cấp.
- Xem lỗi/Events liên quan workload của mình.

Platform/security team thường giữ quyền:

- Quản lý admission configuration và backend identity.
- Sửa CA bundle, certificate rotation, scopes, failurePolicy.
- Duyệt exceptions/break-glass.
- Thiết kế bootstrap, kiểm thử fault injection và giám sát control plane.

**Không cấp cho CI/CD ứng dụng quyền patch WebhookConfiguration toàn cluster** chỉ vì pipeline bị policy deny.

### 19.2. Cẩn thận với vai trò GitOps controller

Một GitOps controller quản lý chính webhook backend/config có thể bị webhook chặn khi cần restore. Thiết kế tránh vòng lặp:

- Không match API writes thiết yếu của GitOps controller nếu bị policy service down.
- Tách bootstrap stage cho admission infrastructure.
- Cho phép admin được ủy quyền sửa cluster-scoped policy qua recovery path.
- Kiểm soát roleRef, ServiceAccounts, token access và secret rotation.
- Duy trì source-of-truth chính xác và khả năng rollback.
- Kiểm thử GitOps sync khi webhook fail trong staging.

Một **GitOps drift fix** không thể cứu hệ thống nếu chính nó không tạo/patch được objects vì webhook unavailable.

### 19.3. Lịch sử thay đổi và audit

Mỗi thay đổi về exception/failurePolicy/selectors nên có:

- Pull request hoặc change ticket.
- Security owner/approver.
- Policy revision và impacted namespaces.
- Positive/negative tests.
- Risk về availability/fail-open.
- Ngày bắt đầu/kết thúc exemption.
- Dashboards/logs theo dõi.
- Rollback commit hoặc runbook.
- Kết quả hậu kiểm sau rollout.

Không chỉ ghi “đã sửa admission” rồi bỏ qua những objects được cho qua trong thời gian fail-open.

### 19.4. Tách identity vận hành và identity ứng dụng

Một ServiceAccount dùng cho webhook backend có thể cần đọc ConfigMaps/CRDs policy, nhưng **không nên có cluster-admin** mặc định. Người triển khai app không cần có quyền sửa TLS Secret hoặc WebhookConfiguration.

Kiểm tra:

- RBAC get/list/watch đúng resources, namespace.
- Có cần create/patch bất kỳ Kubernetes object nào trong handler không? Nếu có, đánh giá lại kiến trúc.
- Network egress của backend chỉ tới dependencies hợp lệ.
- Secret CA/private key được bảo vệ bằng RBAC/volume permissions và rotation.
- PodSecurity/securityContext cho webhook Pods.
- Audit hoạt động khi identity quản trị policy được sử dụng.

## 20. Kiểm thử mutation, validation và server-side apply

### 20.1. Server-side dry-run đi qua admission pipeline

~~~bash
kubectl create --dry-run=client -f cm-valid.yaml
kubectl create --dry-run=server -f cm-valid.yaml
~~~

**Client dry-run** chủ yếu kiểm tra và hiển thị object ở phía client, không chứng minh admission của cluster hiện tại sẽ chấp nhận. **Server dry-run** gửi request tới API Server, chạy những kiểm tra thích hợp nhưng không persist object.

Tuy nhiên server-side dry-run vẫn có thể:

- Bị RBAC từ chối do người gọi không có quyền.
- Bị webhook từ chối do **sideEffects** không hỗ trợ dry-run.
- Bị validation/admission deny.
- Bị lỗi dependency của external webhook.
- Không chứng minh Pod có thể được scheduler đặt hoặc container chạy.

### 20.2. Đừng dùng apply để nhầm CREATE và UPDATE

**kubectl apply --dry-run=server** có thể phát những request khác nhau tùy object đã tồn tại, client mode và server-side apply. Nếu muốn test **CREATE**, dùng một object name chưa tồn tại và command rõ ràng:

~~~bash
kubectl create --dry-run=server -f cm-invalid.yaml
~~~

Để test **UPDATE**, cần object thật trong namespace lab và một request update/patch thích hợp; lỗi **NotFound** không chứng minh policy đã chặn UPDATE.

### 20.3. CRD/policy version compatibility

Khi chuyển CRD schema, API version hoặc webhooks:

- Test clients dùng API versions đang được cluster phục vụ.
- Test object field khi schema thêm/bớt defaults.
- Test matchPolicy và equivalent versions.
- Test oldObject/newObject ở UPDATE.
- Test subresources riêng nếu policy có match.
- Test invalid fields theo validation, không lẫn admission.
- Test errors khi webhook chưa hỗ trợ AdmissionReview version của API Server.

Một policy chỉ test create object với một version chưa đủ để tuyên bố **không thể bypass qua update hoặc API endpoint khác**.

### 20.4. Dry-run không thay chaos/recovery drill

Server dry-run kiểm tra request path tại một thời điểm, nhưng không chứng minh:

- Webhook Pods có thể rollout khi chính webhook unavailable.
- TLS cert rotation không tạo downtime.
- API Server có route tới webhook khi node pool bị mất.
- PDB/graceful shutdown giữ đủ endpoints trong node drain.
- GitOps có thể phục hồi WebhookConfiguration khi policy lỗi.
- Multi-webhook chain không deadlock trong outage.

Những trường hợp này cần **staging fault-injection plan** và đội platform, không thể chứng minh bằng một lần kubectl apply --dry-run.

## 21. Case study: ngoại lệ sai scope làm policy bị bypass

Một đội security triển khai policy bắt buộc nhãn **security.example.com/reviewed=true** cho tất cả Pods. Để tránh chặn một application legacy, họ thêm:

~~~yaml
objectSelector:
  matchExpressions:
    - key: security.example.com/reviewed
      operator: Exists
~~~

**Hậu quả:** Webhook chỉ nhận các Pods **đã có nhãn reviewed**, còn Pods thiếu nhãn có thể không được gọi validation. Đây là một cấu hình selector phản tác dụng: rule cần **kiểm tra sự tồn tại nhãn** nhưng chỉ được gọi **khi nhãn tồn tại**.

### 21.1. Vì sao kết quả không như mong muốn?

- **ObjectSelector chọn đối tượng để gọi webhook**, không phải biểu thức validation.
- Pod mới thiếu nhãn có thể **không match**.
- Pod có nhãn **reviewed=true** được gọi webhook và qua validation.
- Một actor có quyền create Pod có thể chọn không đặt nhãn, nên bypass kiểm tra.
- Khi UPDATE, phải xét semantics oldObject/newObject; không thể suy bằng một case CREATE duy nhất.

### 21.2. Thiết kế lại

Một phương án có thể:

1. Match **pods CREATE/UPDATE** trong namespaces được quản trị.
2. Đánh giá nhãn reviewed trong **webhook validation logic** hoặc VAP CEL.
3. Chỉ nới một exception theo namespace/identity mà tenant không tự kiểm soát được.
4. Test **Pod có nhãn**, **Pod không nhãn**, **Pod nhãn sai**, **update xóa nhãn**, **Pod ở ngoài scope**, **Pod trong namespace exempt**.
5. Đảm bảo policy không vô tình chặn Pod backend webhook và components bootstrap.

**Bài học:** một selector không đáng tin có thể biến “must have label” thành “only check when label exists”.

## 22. Case study: certificate rotation làm webhook tự khóa

Một webhook **require-image-signature** được vận hành trong namespace **policy-system** với Fail, match Pod CREATE của mọi namespace. Serving certificate hết hạn cùng lúc một node chứa webhook Pod bị mất.

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant API as kube-apiserver
    participant WH as Webhook Service
    participant CTRL as Deployment controller
    P->>API: Apply new TLS Secret
    API-->>P: Secret update có thể thành công
    P->>API: Rollout webhook Deployment
    CTRL->>API: Create replacement webhook Pod
    API->>WH: AdmissionReview Pod CREATE
    WH--xAPI: TLS expired / no endpoint
    API-->>CTRL: failed calling webhook, Fail
    Note over CTRL,WH: Không có replacement Pod; webhook vẫn lỗi
~~~

### 22.1. Nguyên nhân gốc

- Registration match **Pod CREATE** của cả **policy-system**.
- Không có exclusion được quản trị cho webhook backend.
- **Fail** biến lỗi TLS thành deny.
- Backend replicas/failure domains/cert rotation không đủ để tránh outage.
- Recovery path chưa được kiểm thử.

**Sửa Secret TLS không luôn đủ** nếu Pod hiện tại cần reload/restart mà Pod mới bị admission chặn. Cần khôi phục theo runbook.

### 22.2. Phòng ngừa

- Chỉ match namespaces/workloads cần kiểm soát; bảo vệ opt-in labels.
- Exclude self-owned backend namespace nếu cần, kèm RBAC/audit nghiêm ngặt.
- HA replicas, readiness, PDB, node distribution.
- Cert rotation overlap và alert trước expiry.
- Tránh admission webhooks khác cũng chặn cùng Pod backend.
- Trong staging, thử mất một webhook replica, đổi cert và rollout theo flow.
- Chuẩn bị break-glass path không phụ thuộc backend đang chết.

### 22.3. Hành động không nên dùng

- Không tắt cả admission chain trên production khi chưa biết tác động.
- Không xóa WebhookConfiguration bừa bãi; bỏ bảo vệ trên mọi namespaces.
- Không xóa certificates/private keys khi chưa có backup/rotation plan.
- Không force delete Pod hoặc node để “buộc” webhook phục hồi.
- Không tăng timeoutSeconds như cách chữa certificate expired.

## 23. Case study: quy tắc valid nhưng gây false-positive trên UPDATE

Một VAP kiểm tra nhãn owner cho ConfigMaps. Nó match cả CREATE/UPDATE. Một ConfigMap legacy chưa có nhãn owner; ứng dụng cần sửa một trường không liên quan.

Một rule không có migration policy có thể **chặn UPDATE** của object legacy. Điều này có thể là yêu cầu bảo mật đúng, nhưng cũng có thể vô tình ngăn sửa cấu hình khẩn cấp. Cần quyết định có cho phép **sửa để tiến gần compliance** hay phải hoàn thành migration trước khi bật Deny.

### 23.1. Thiết kế chiến lược thay đổi

- Trong giai đoạn quan sát, dùng Warn/Audit thay Deny.
- Kiểm kê objects legacy thiếu nhãn.
- Bổ sung owner labels qua source-of-truth.
- Không cho mọi người tự bỏ nhãn sau khi policy bật.
- Thử UPDATE không thay labels, UPDATE thêm nhãn, UPDATE xóa nhãn.
- Nếu cần cơ chế grandfathering, phải có thời hạn và rule rõ, không mở toàn bộ namespace vô thời hạn.
- Xem UPDATE subresources khác nếu policy có trách nhiệm kiểm soát chúng.

### 23.2. Tránh lệ thuộc vào actor-supplied exception

Một exception annotation có thể tiện cho migration, nhưng nếu bất kỳ người có quyền UPDATE ConfigMap cũng được đặt annotation đó, policy sẽ có lỗ hổng. Nên dùng:

- Nguồn danh sách ngoại lệ do platform quản trị.
- Namespace được kiểm soát nghiêm ngặt.
- Identities có quyền hạn chế và audit.
- Automation để xóa exemption khi hết hạn.

**Ngoại lệ là dữ liệu bảo mật**: nếu dữ liệu ngoại lệ không được bảo vệ, policy không còn bảo đảm hành vi đã thiết kế.

## 24. Checklist vận hành trước, trong và sau triển khai

### 24.1. Thiết kế policy

- [ ] Quy tắc có thật sự cần external webhook, hay CEL ValidatingAdmissionPolicy đủ?
- [ ] Đã xác định rõ **apiGroups/resources/versions/operations** cần match?
- [ ] Có cần match subresources riêng không?
- [ ] **namespaceSelector** giới hạn đúng scope và labels được platform bảo vệ?
- [ ] **objectSelector** có thể bị actor giả mạo hoặc làm thiếu validation không?
- [ ] **matchConditions** xử lý null/missing fields và namespace-less requests đúng?
- [ ] **matchPolicy** chọn Equivalent/Exact có cover những API versions được phép?
- [ ] Có ưu tiên allowlist nhỏ thay wildcard khắp cluster?
- [ ] Mutating webhook có idempotent và hỗ trợ reinvocation không?
- [ ] Validating webhook không có API writes trong handler hoặc external blocking dependencies không cần thiết?
- [ ] **failurePolicy** và timeoutSeconds phù hợp rủi ro bảo mật/availability?
- [ ] **sideEffects** khai báo đúng để server-side dry-run đáng tin?
- [ ] AdmissionReview versions, UID, response schema, TLS cert SAN được thử nghiệm?

### 24.2. Ngoại lệ có kiểm soát

- [ ] Mỗi ngoại lệ có owner, approval, issue/ticket và phạm vi rõ?
- [ ] Ngoại lệ có thời hạn, lịch review và điều kiện gỡ bỏ?
- [ ] Có compensating controls RBAC, NetworkPolicy, node isolation hoặc audit?
- [ ] Có ngăn tenant tự gắn label/annotation để bypass không?
- [ ] Có kiểm tra ServiceAccount/username exemptions và impersonation/token paths?
- [ ] Namespace exemption có bị ứng dụng khác lợi dụng không?
- [ ] Policy exception không vô tình mở quyền trên Secrets, CRDs, RBAC resources?
- [ ] Có dashboards ghi nhận requests thuộc scope exempt?
- [ ] Có test xác nhận namespace không exempt vẫn bị Deny khi vi phạm?
- [ ] Có cơ chế thu hồi exception trong GitOps/source-of-truth?

### 24.3. Phòng self-deadlock

- [ ] Webhook có match Pod/Service/Secret của chính nó không?
- [ ] Backend webhook có namespace riêng và boundary hợp lệ?
- [ ] Hệ thống cert rotation có hoạt động khi webhook unavailable không?
- [ ] Webhook có nhiều replicas/placement, readiness và PDB phù hợp?
- [ ] Kube-apiserver có thể route HTTPS tới webhook Service theo kiến trúc provider?
- [ ] EndpointSlices/Service selectors có được kiểm tra định kỳ?
- [ ] CNI/DNS, Secret volumes, admission webhooks khác có tạo dependency cycle không?
- [ ] Startup/rollout của webhook không phải đợi chính webhook chạy?
- [ ] GitOps controller có thể khôi phục cấu hình policy khi backend bị lỗi?
- [ ] Có break-glass owner, approval, audit, timebox và restoration tests?
- [ ] Có kiểm thử cảnh báo cert expiry, fail-open errors, timeout spikes?
- [ ] Có runbook out-of-band nếu API server không thể patch webhook?

### 24.4. Ma trận kiểm thử

- [ ] Positive test object hợp lệ?
- [ ] Negative test object vi phạm và message rõ?
- [ ] Warn/Audit test trước khi Deny?
- [ ] CREATE, UPDATE/PATCH, DELETE nếu scope áp dụng?
- [ ] Test policy khi object thiếu labels hoặc nested field?
- [ ] Test object old/new và selectors trên UPDATE?
- [ ] Test các API versions tương đương và subresources?
- [ ] Test namespace không match và namespace exempt?
- [ ] Test workload/controller create Pod sau khi Deployment object được nhận?
- [ ] Test server-side dry-run với sideEffects đúng?
- [ ] Test webhook outage/TLS timeout **trong staging riêng**, không phá production?
- [ ] Test multiple webhooks và admission policy combinations?
- [ ] Test rollback và re-enable enforcement sau break-glass?
- [ ] Test SLO API latency, controller readiness và volume/network behavior?

### 24.5. Triển khai và hậu kiểm

- [ ] Policy/Binding/WebhookConfiguration qua PR review, không patch live đơn lẻ?
- [ ] Có nguồn desired state và ownership cho certificates, Secrets và Namespace labels?
- [ ] Controller Pods/Service Ready trước khi tăng scope/Fail?
- [ ] Có canary namespace và rollout nhiều giai đoạn?
- [ ] Có phiên bản API/CRD/CEL tương thích cluster?
- [ ] Có metrics webhook errors, duration, rejects, fail-open và exemptions?
- [ ] Có cảnh báo nếu rollout Deployments bị ReplicaSet FailedCreate?
- [ ] Có audit logs với retention và redaction phù hợp?
- [ ] Có cost/SLO assessment khi policy thêm latency vào API write path?
- [ ] Có nguồn dữ liệu đối chiếu requests bị allow trong thời gian fail-open?
- [ ] Có plan nâng Kubernetes/provider và revalidate policy semantics?
- [ ] Có postmortem để loại dependency cycles khi từng xảy ra sự cố?

## 25. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Policy deny và webhook timeout là cùng lỗi” | Deny là quyết định, timeout là lỗi gọi backend |
| “failurePolicy Ignore nghĩa bỏ qua mọi deny” | Ignore xử lý failure semantics, không đảo ngược deny hợp lệ |
| “Fail luôn là tốt nhất” | Fail-closed cần HA, scope hẹp và recovery path |
| “Ignore luôn an toàn vì không downtime” | Có thể fail-open và bỏ qua bảo mật |
| “Một webhook down không ảnh hưởng các controllers” | Controller tạo Pods/API writes có thể bị chặn |
| “Pod đang Running sẽ bị webhook tự xóa khi đổi policy” | Admission không tự evict tất cả Pods cũ |
| “Deployment tạo được nghĩa Pod tạo được” | Controller Pod CREATE bị policy kiểm tra riêng |
| “ObjectSelector là điều kiện bảo mật đáng tin” | Labels có thể do actor sửa, dễ bypass |
| “Rule bắt buộc nhãn owner chỉ nên match objects đã có nhãn owner” | Sai: thiếu nhãn sẽ không được webhook gọi |
| “NamespaceSelector luôn áp cho mọi cluster-scoped request” | Namespace selection có semantics riêng, không áp tùy ý |
| “matchConditions có thể dùng không cần kiểm tra missing fields” | CEL error có thể đổi quyết định, cần tests |
| “CREATE policy cũng tự bảo vệ UPDATE/PATCH” | Operations phải được match rõ |
| “Exact luôn an toàn hơn Equivalent” | Có thể bỏ sót API versions khác |
| “Đặt resources: [*] chỉ ảnh hưởng một Deployment” | Wildcard có thể mở scope nhiều resources |
| “External webhook giống ValidatingAdmissionPolicy CEL” | VAP chạy API Server; webhook có dependency Service/TLS |
| “Mutating webhook được gọi đúng một lần” | Có thể reinvocation theo mechanics/version |
| “Mutating webhook không cần idempotent” | Thiếu idempotency gây duplicate fields/conflicts |
| “Validating webhook nên patch object bị thiếu field” | Nên validate/return decision; mutation là luồng khác |
| “sideEffects: None chỉ là nhãn để dry-run thành công” | Phải phản ánh behavior thật, tránh side effects |
| “Client dry-run kiểm chứng policy của API server” | Cần server-side dry-run |
| “Dry-run policy object đồng nghĩa policy đã được cài” | Không: chỉ validate manifest, chưa áp cho resources |
| “Audit violation chắc chắn xuất hiện trong kubectl get events” | Kubernetes audit khác Events |
| “Có policy object là tự áp vào mọi namespace” | VAP cần Binding/scope thích hợp |
| “Có VAP Binding Warn là request sai bị deny” | Warn/Audit không có Deny action |
| “Deny, Warn, Audit có thể luôn kết hợp tùy ý” | Schema có giới hạn valid combinations |
| “Một label approved có nghĩa người dùng không thể tự đặt” | Cần bảo vệ label bằng RBAC/admission |
| “Exception không cần ngày hết hạn” | Phải có owner, expiry, review và rollback |
| “Có annotation skip-policy là được miễn PSA/webhook” | Chỉ có tác dụng nếu policy đã lập cơ chế, và dễ bypass |
| “RuntimeClass/namespace exception đều an toàn cho mọi tenant” | Phải kiểm soát ai được deploy và tác động phụ |
| “Có Service endpoint nghĩa TLS cert còn hợp lệ” | Cert SAN/CA/expiry có thể sai |
| “Pod Running là chứng minh kube-apiserver kết nối Service được” | Control-plane route là đường khác |
| “Port-forward thành công chứng minh API Server webhook call ổn” | Hai đường mạng khác nhau |
| “PDB bảo đảm không bao giờ mất webhook endpoints” | Không bảo vệ mọi node failure/zone outage |
| “Scale webhook Deployment sẽ giải quyết lỗi gọi webhook” | Nếu self-deadlock, Pod replacement có thể bị chặn |
| “Tắt webhook là cách tốt nhất sửa cert” | Ưu tiên sửa backend/cert; break-glass có phê duyệt |
| “Thay caBundle không cần kiểm tra cert SAN” | Cần cả chain trust và hostname |
| “Kéo timeout lên rất cao sẽ chữa DNS/TLS” | Làm API writes chậm hơn, root cause vẫn còn |
| “GitOps tự sửa được policy dù webhook chặn mọi API writes” | GitOps cũng dùng API write, có thể bị chặn |
| “Có cluster-admin tự nhiên bypass mọi policy” | Authorization quyền không đồng nghĩa admission exemption |
| “Có quyền tạo VAP nghĩa được sửa production policy” | Còn governance/approval và scope |
| “Mọi webhook logs có thể lưu nguyên object” | Có thể lộ Secrets/tokens/dữ liệu nhạy cảm |
| “VAP expression false khác hoàn toàn webhook allowed=false về tác động policy” | Cả hai là validation outcomes nhưng action/scope khác |
| “Policy mới chỉ cần test một Pod CREATE hợp lệ” | Cần âm/dương, update, scope, errors và recovery |
| “Kubernetes nâng cấp không ảnh hưởng match/version” | API schema/semantics thay đổi, cần regression |
| “Tăng node sẽ sửa lỗi failed calling webhook” | Lỗi trước scheduler, có thể liên quan backend/TLS/network |
| “Không thấy warning nghĩa object chắc chắn compliant” | Có thể policy không match hoặc client không hiển thị |
| “Xóa namespace lab là cleanup luôn an toàn” | Chỉ khi ownership và tài nguyên được xác minh |

## 26. Câu hỏi tự kiểm tra

1. Admission khác RBAC authorization và scheduler ở điểm nào?
2. Mutating webhook và validating webhook khác nhau về tác động lên object?
3. ValidatingAdmissionPolicy bằng CEL có thể tránh những phụ thuộc nào của external webhook?
4. Vì sao một rule kiểm tra nhãn owner có thể hợp lý hơn trong VAP thay vì HTTP service?
5. Những trường chính của ValidatingWebhookConfiguration quyết định API Server gọi webhook như thế nào?
6. **failurePolicy: Fail** và **Ignore** xử lý webhook errors ra sao?
7. Với Ignore, một webhook trả **allowed=false** hợp lệ có bị API Server bỏ qua mặc định không?
8. Vì sao Fail có thể tạo outage dù mục tiêu bảo mật đúng?
9. Vì sao quá nhiều webhooks tăng latency/rủi ro cho API writes?
10. TimeoutSeconds nên được chọn theo những tín hiệu nào?
11. **namespaceSelector**, **objectSelector** và **matchConditions** khác nhau ra sao?
12. Tại sao một objectSelector match nhãn cần kiểm tra có thể tạo bypass?
13. NamespaceSelector có dùng như filter cho mọi cluster-scoped objects không?
14. Điều kiện CEL cần xử lý field absent/null như thế nào?
15. **matchPolicy: Equivalent** có ý nghĩa gì khác **Exact**?
16. Vì sao webhook match CREATE nhưng không UPDATE có thể bị bypass?
17. Subresource nào phải được kiểm tra riêng nếu quy tắc liên quan **deployments/scale**?
18. Vì sao không cấp wildcard resources cho một policy chỉ kiểm tra Deployment?
19. Một ngoại lệ tối thiểu cần owner, hạn dùng và risk assessment ra sao?
20. Nếu label exemption do tenant tự đặt, có vấn đề gì?
21. Vì sao miễn namespace system chung chứa nhiều apps có thể nguy hiểm?
22. Một username/ServiceAccount exception liên quan quyền impersonate/token như thế nào?
23. Những vòng phụ thuộc nào làm webhook không thể khởi động khi chính nó down?
24. Điều gì xảy ra khi fail-closed webhook kiểm tra Pod CREATE của chính backend?
25. Vì sao certificate rotation có thể bị khóa bởi webhook đang lỗi TLS?
26. Cần xác minh gì về Service DNS name, SAN và caBundle?
27. Vì sao port-forward từ laptop không chứng minh API Server route được tới webhook?
28. Những lỗi **no endpoints**, **x509**, **context deadline exceeded** có nguyên nhân gốc khác nhau thế nào?
29. Làm sao phân biệt denial hợp lệ với lỗi backend unavailable?
30. Vì sao ReplicaSet **FailedCreate** có ích hơn Pod describe khi Pod chưa tồn tại?
31. Kube-system hoặc policy-system có nên tự động exempt khỏi mọi webhook không?
32. Bootstrap policy service trước khi đăng ký webhook Fail nên theo thứ tự nào?
33. Backend webhook nên có bao nhiêu replicas, readiness, PDB và node placement theo SLO?
34. SideEffects **None** và **NoneOnDryRun** khác nhau thế nào về hợp đồng handler?
35. Nếu mutating webhook thêm sidecar mỗi lần reinvocation, lỗi gì có thể xảy ra?
36. Vì sao không nên gọi Kubernetes API write đồng bộ từ admission handler?
37. AdmissionReview response phải dùng UID như thế nào?
38. Những dữ liệu nào không nên lưu nguyên văn trong webhook logs?
39. Cấp A của lab làm được những gì khi không có cluster-scoped quyền?
40. Vì sao server dry-run một policy object không làm nó có hiệu lực?
41. Vai trò ValidatingAdmissionPolicy khác ValidatingAdmissionPolicyBinding ra sao?
42. Trong lab, tại sao Binding bắt đầu bằng **Warn/Audit** thay vì Deny?
43. Khi chuyển sang **Deny/Audit**, ConfigMap thiếu nhãn owner có kết quả gì?
44. Vì sao test UPDATE cần một object hiện có và request operation phù hợp?
45. Nếu policy lab không warning, những nguyên nhân nào cần kiểm tra trước khi cho là policy sai?
46. Quy trình break-glass cần người phê duyệt, timebox và rollback vì sao?
47. Khi webhook down, patch failurePolicy Ignore có thể tạo khoảng trống bảo mật thế nào?
48. Nếu GitOps liên tục ghi đè bản patch khẩn cấp, cần làm gì với source of truth?
49. Làm sao chứng minh sau recovery policy Deny vẫn chặn requests vi phạm?
50. Ba chỉ số vận hành nào quan trọng nhất để phát hiện webhook có nguy cơ tự bế tắc?
51. Một Pod đã Running có bị admission policy mới tự xóa không?
52. Admission exception khác annotation tự tuyên bố approved như thế nào?
53. Vì sao tăng HPA replicas hoặc node autoscaling không sửa lỗi admission deny?
54. Test nào nên chạy trong staging riêng thay vì cluster production dùng chung?
55. Hãy mô tả một kế hoạch triển khai policy từ quan sát tới enforcement và phương án phục hồi nếu webhook TLS lỗi.

**Ghi nhớ:** **Admission policies chỉ đáng tin khi có cả kiểm tra đúng và đường phục hồi an toàn.** Với external webhooks, phải xác định chính xác **resources/operations/namespace scope**, thiết kế **timeout và failurePolicy** theo rủi ro, duy trì **Service/TLS/backend HA**, và **không để webhook match các API writes thiết yếu để khôi phục chính nó**. Ngoại lệ cần **phạm vi hẹp, owner, approval, thời hạn, audit và bù trừ bảo mật**; object labels tùy ý không phải nền tảng exception đáng tin nếu tenant có thể sửa chúng. Kiểm thử phải bao gồm **positive/negative, CREATE/UPDATE, selectors, server dry-run, unavailable/TLS errors và rollback**. Khi có thể, dùng **ValidatingAdmissionPolicy CEL** để giảm phụ thuộc webhook cho validation đơn giản; triển khai **Warn/Audit trước Deny** và chỉ mở rộng trên môi trường đã kiểm chứng. Khi xảy ra sự cố, phân biệt **policy deny hợp lệ** với **webhook unavailable**; break-glass phải có quyền được cấp trước, phê duyệt và kế hoạch khôi phục enforcement.



