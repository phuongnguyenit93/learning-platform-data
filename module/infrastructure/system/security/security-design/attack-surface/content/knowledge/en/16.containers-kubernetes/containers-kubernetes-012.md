# Admission controller: kiểm soát tài nguyên trước khi Kubernetes lưu chúng

Kubernetes API server là cổng quản lý trung tâm của một cluster. Người dùng, CI/CD pipeline, controller và workload gửi request đến API server để tạo hoặc thay đổi Pod, Deployment, Service, Secret, Role, NetworkPolicy và nhiều tài nguyên khác. Trước khi một object được lưu vào etcd, Kubernetes có thể áp dụng **admission control** để kiểm tra hoặc điều chỉnh request. Thành phần thực hiện các bước kiểm soát đó được gọi là **admission controller**.

Admission controller là một phần quan trọng của container và Kubernetes attack surface vì nó nằm trên đường tạo và thay đổi tài nguyên. Một policy phù hợp có thể ngăn Pod chạy privileged, chặn image từ registry không được phép, yêu cầu security context, giới hạn cấu hình nguy hiểm hoặc ngăn workload sử dụng service account không phù hợp. Ngược lại, một webhook bị chiếm quyền, cấu hình fail-open quá rộng hoặc policy có ngoại lệ không được kiểm soát có thể trở thành đường bỏ qua bảo vệ hoặc làm gián đoạn toàn bộ hoạt động triển khai.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, admission controller cần được xem là một ranh giới thực thi policy ở control plane của Kubernetes. Cần kiểm kê loại controller, rule match, webhook endpoint, identity, chứng thư, failure policy, namespace exemption, quyền sửa policy và cách xác minh request hợp lệ/bị từ chối. Mục tiêu là áp dụng guardrail nhất quán trước khi tài nguyên đi vào cluster, đồng thời bảo đảm lớp kiểm soát luôn sẵn sàng, có thể audit và không tạo đường bypass.

## 1. Admission control nằm ở đâu trong request flow?

Một request điển hình đến Kubernetes API server trải qua các bước:

1. **Transport/TLS:** API server nhận kết nối và thiết lập kênh bảo vệ.
2. **Authentication:** xác định danh tính caller, ví dụ user, group hoặc service account.
3. **Authorization:** kiểm tra caller có quyền thực hiện verb trên resource trong namespace/scope tương ứng hay không, thường qua RBAC hoặc authorizer khác.
4. **Mutating admission:** các admission controller có quyền thay đổi object có thể áp dụng default hoặc chỉnh object.
5. **Validating admission:** các controller kiểm tra object cuối cùng và chấp nhận hoặc từ chối request.
6. **Persistence:** nếu request được chấp nhận, API server lưu trạng thái mới vào storage của cluster.

~~~mermaid
flowchart TD
    Caller["kubectl / CI/CD / Controller / Workload"] --> API["Kubernetes API server"]
    API --> Authn["Authentication"]
    Authn --> Authz["Authorization (RBAC / authorizer)"]
    Authz --> Mutate["Mutating admission"]
    Mutate --> Validate["Validating admission"]
    Validate --> Decision{"Request hợp lệ?"}
    Decision -->|No| Deny["Reject response"]
    Decision -->|Yes| Store["Persist object"]
    Store --> Controllers["Kubernetes controllers reconcile"]
~~~

Admission control diễn ra sau authentication và authorization, trước khi object được lưu. Nó không thay thế RBAC: RBAC trả lời caller có được phép gửi thao tác đó hay không; admission policy kiểm tra nội dung và điều kiện của object/request. Một caller có quyền tạo Pod vẫn có thể bị admission từ chối vì Pod yêu cầu host networking hoặc dùng image không được phép.

Admission controller thường áp dụng cho request tới Kubernetes API server. Một số thao tác không phải resource request hoặc không khớp rule của webhook sẽ không đi qua một policy cụ thể. Vì vậy, không nên nói rằng một webhook tự động kiểm tra mọi hoạt động trong cluster; cần xem chính xác operations, API groups, resources, subresources và scope mà nó match.

## 2. Các loại admission controller

Kubernetes có các admission plugin tích hợp và cơ chế mở rộng bằng webhook hoặc policy.

| Loại | Cách hoạt động | Ví dụ sử dụng |
|---|---|---|
| Built-in admission plugin | Chạy trong API server, được cấu hình theo khả năng của cluster | NamespaceLifecycle, LimitRanger, ResourceQuota, ServiceAccount, NodeRestriction, PodSecurity |
| Mutating admission webhook | Gọi dịch vụ webhook để sửa object trước giai đoạn validation | Thêm label, inject sidecar, đặt default hoặc bổ sung cấu hình bắt buộc |
| Validating admission webhook | Gọi webhook để kiểm tra và cho phép/từ chối request | Kiểm tra image registry, security context, metadata hoặc policy nghiệp vụ |
| ValidatingAdmissionPolicy | Dùng policy và biểu thức CEL được API server đánh giá | Kiểm tra thuộc tính object mà không cần một webhook service riêng |
| Policy engine bên thứ ba | Thường triển khai bằng mutating/validating webhook hoặc cơ chế tích hợp khác | Quản lý policy tập trung, image verification, policy reporting và exception |

Danh sách plugin tích hợp và cách bật/tắt có thể thay đổi theo phiên bản Kubernetes và loại cluster. Managed Kubernetes có thể giới hạn quyền cấu hình admission plugin ở tầng API server. Luôn xác minh tính năng được hỗ trợ trong phiên bản và dịch vụ đang vận hành.

### 2.1. Mutating và validating khác nhau thế nào?

- **Mutating controller** có thể thay đổi object, ví dụ thêm default, sidecar, volume, label hoặc security setting.
- **Validating controller** đánh giá object và quyết định chấp nhận hay từ chối; nó không nên được dùng để sửa object.

Mutating admission chạy trước validating admission để validator có thể kiểm tra object sau khi các mutation cần thiết đã được áp dụng. Các mutating webhook được gọi theo thứ tự do API server xử lý, nhưng không nên dựa vào một thứ tự ổn định giữa nhiều webhook độc lập. Nếu có reinvocation, webhook có thể được gọi lại theo chính sách cấu hình. Thiết kế mutation nên idempotent: chạy lại không được tạo sidecar, volume hoặc annotation trùng lặp.

Validating webhook được gọi sau mutation; các validating webhook có thể được xử lý song song. Không thiết kế validator dựa trên giả định một validator khác đã chạy trước và tạo side effect. Mỗi policy nên tự kiểm tra những điều kiện cần thiết từ object nhận được.

### 2.2. Admission controller không phải runtime security

Admission kiểm tra request tại thời điểm tạo hoặc cập nhật resource. Nó không tự phát hiện mọi hành vi xảy ra sau khi container chạy, chẳng hạn process bất thường, kết nối mạng trái phép hoặc đọc file nhạy cảm. Các kiểm soát admission cần kết hợp với:

- Runtime detection và audit sự kiện container.
- NetworkPolicy, service mesh hoặc firewall phù hợp.
- RBAC và workload identity.
- Image scanning, signing và provenance verification.
- Node hardening, seccomp, AppArmor hoặc SELinux khi nền tảng hỗ trợ.
- Logging, metrics và incident response.

## 3. Built-in admission plugin và Pod Security Admission

Built-in plugin thực thi trong API server và có thể cung cấp các kiểm soát nền tảng. Một số ví dụ:

- **NamespaceLifecycle:** ngăn tạo tài nguyên trong namespace đã kết thúc vòng đời theo quy tắc của Kubernetes.
- **LimitRanger:** áp dụng hoặc kiểm tra giới hạn tài nguyên ở cấp namespace theo cấu hình.
- **ResourceQuota:** giới hạn mức sử dụng tài nguyên và một số object count trong namespace.
- **ServiceAccount:** hỗ trợ hành vi liên quan đến service account của Pod.
- **NodeRestriction:** giới hạn một số thao tác của kubelet đối với node và Pod liên quan.
- **PodSecurity:** thực thi Pod Security Standards thông qua Pod Security Admission.

Không phải mọi cluster đều có cùng cấu hình plugin. Một số plugin được bật mặc định, một số phụ thuộc cấu hình API server và một số hành vi thay đổi theo phiên bản.

### 3.1. Pod Security Admission

Pod Security Admission (PSA) là admission controller tích hợp để áp dụng Pod Security Standards ở cấp namespace. Các mức policy chính:

| Mức | Mục tiêu |
|---|---|
| **privileged** | Không áp dụng các giới hạn Pod Security Standards; phù hợp namespace hệ thống hoặc workload cần đặc quyền đã được phê duyệt |
| **baseline** | Chặn các cấu hình đặc quyền đã biết có thể làm tăng nguy cơ vượt ranh giới container |
| **restricted** | Áp dụng tập yêu cầu chặt hơn, khuyến khích cấu hình Pod an toàn và least privilege |

PSA hỗ trợ các chế độ **enforce**, **audit** và **warn**:

- **enforce:** request vi phạm policy bị từ chối.
- **audit:** request được chấp nhận nhưng vi phạm được ghi vào audit event theo cấu hình.
- **warn:** client nhận cảnh báo về vi phạm.

Ví dụ label namespace:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: payments
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
~~~

Ví dụ này áp dụng mức **restricted** cho cả enforce, audit và warn. Trước khi triển khai, cần xác minh workload hiện tại có đáp ứng policy không, chọn phiên bản policy phù hợp với cluster và lập kế hoạch xử lý Pod vi phạm. Namespace hệ thống hoặc workload cần đặc quyền phải có ngoại lệ hẹp, owner và review định kỳ.

PSA kiểm soát một tập cấu hình Pod theo chuẩn bảo mật Kubernetes. Nó không thay thế mọi policy về image registry, chữ ký image, label, resource naming, network hoặc quy tắc nghiệp vụ riêng của tổ chức.

## 4. Mutating admission webhook

Mutating webhook nhận AdmissionReview request từ API server, kiểm tra object và có thể trả về patch để thay đổi object trước khi tiếp tục. Một số trường hợp sử dụng:

- Thêm default security context nếu workload chưa khai báo.
- Gắn label/annotation phục vụ inventory và policy.
- Inject sidecar cho service mesh hoặc telemetry.
- Bổ sung volume/configuration được nền tảng quản lý.
- Chuẩn hóa thuộc tính theo chuẩn của tổ chức.

Mutation có thể làm thay đổi đáng kể workload. Ví dụ sidecar có thể thêm container, volume, init container, network rule hoặc quyền truy cập secret. Vì vậy, webhook injector là một thành phần trong supply chain và runtime configuration attack surface.

### 4.1. Yêu cầu đối với mutating webhook

- **Idempotent:** cùng một object được xử lý nhiều lần không tạo mutation lặp.
- **Deterministic:** cùng input và policy version tạo kết quả nhất quán.
- **Minimal patch:** chỉ thay đổi field cần thiết; không ghi đè cấu hình không thuộc quyền sở hữu.
- **No external side effects:** không gửi email, tạo tài khoản hoặc thực hiện giao dịch bên ngoài trong lúc admission.
- **Fast:** xử lý nhanh, không gọi chuỗi dịch vụ phụ thuộc dài.
- **Version-aware:** xử lý đúng API version và schema được cluster hỗ trợ.
- **Auditable:** có thể giải thích vì sao object được sửa và policy version nào đã áp dụng.

Khi dùng reinvocation, webhook có thể được gọi lại nếu mutation của controller khác làm thay đổi object liên quan. Do đó, patch cần kiểm tra trạng thái hiện tại trước khi thêm field và không giả định chỉ được gọi đúng một lần.

### 4.2. Rủi ro của sidecar injection

Sidecar được inject có thể nhận network traffic, chia sẻ volume, đọc token hoặc truy cập metadata của Pod tùy cấu hình. Nếu webhook hoặc image sidecar bị xâm phạm, nhiều workload có thể nhận code hoặc cấu hình độc hại cùng lúc.

Kiểm soát:

- Chỉ inject vào namespace/workload được xác định rõ.
- Dùng image từ registry tin cậy, pin digest và xác minh provenance/signature theo policy.
- Giới hạn service account và quyền của sidecar.
- Không mount secret hoặc service account token nếu không cần.
- Đặt security context, resource limit và network policy cho sidecar.
- Kiểm tra diff của Pod sau mutation trong staging.
- Audit thay đổi webhook, image, certificate và namespace selector.

## 5. Validating admission webhook

Validating webhook nhận object sau giai đoạn mutation và trả kết quả allow hoặc deny. Nó phù hợp để kiểm tra các điều kiện cần quyết định theo policy của tổ chức hoặc dữ liệu không được thể hiện đầy đủ trong built-in plugin.

Ví dụ kiểm tra:

- Chỉ cho phép image từ registry đã phê duyệt.
- Yêu cầu image dùng digest thay vì tag mutable cho workload production.
- Chặn container privileged hoặc hostPath ngoài ngoại lệ.
- Bắt buộc label owner, cost center hoặc data classification.
- Chặn Service type LoadBalancer ở namespace không được phép.
- Giới hạn hostNetwork, hostPID, hostIPC hoặc hostPort.
- Yêu cầu resource requests/limits.
- Kiểm tra service account và automount token.
- Chặn thay đổi policy, RoleBinding hoặc webhook configuration ngoài workflow.

Validator cần dựa trên object thực tế và ngữ cảnh request đã được xác thực. Không tin một annotation hoặc label do caller tự khai báo như bằng chứng rằng workload đã được scan hoặc phê duyệt, trừ khi giá trị đó được bảo vệ và gắn với một hệ thống chứng thực tin cậy.

### 5.1. Ví dụ cấu hình webhook

Đoạn YAML dưới đây minh họa một validating webhook áp dụng cho thao tác tạo/cập nhật Pod. Tên service, CA bundle và namespace cần được thay bằng cấu hình thực tế đã kiểm soát:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingWebhookConfiguration
metadata:
  name: pod-policy.example.test
webhooks:
  - name: pod-policy.example.test
    admissionReviewVersions:
      - v1
    sideEffects: None
    failurePolicy: Fail
    matchPolicy: Equivalent
    timeoutSeconds: 2
    clientConfig:
      service:
        namespace: security-system
        name: pod-policy-webhook
        path: /validate
        port: 443
      caBundle: BASE64_ENCODED_CA_BUNDLE
    rules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
        scope: "Namespaced"
~~~

Các điểm cần lưu ý:

- **admissionReviewVersions** khai báo phiên bản AdmissionReview mà webhook hỗ trợ.
- **sideEffects: None** khai báo webhook không gây side effect; giá trị phải đúng với hành vi thực tế.
- **failurePolicy: Fail** khiến API server từ chối request nếu không gọi/nhận được kết quả webhook theo điều kiện lỗi được định nghĩa.
- **timeoutSeconds** giới hạn thời gian chờ; timeout ngắn giúp hạn chế request bị treo nhưng cần phù hợp tải và độ trễ thực tế.
- **clientConfig** xác định endpoint và CA để API server xác minh TLS server của webhook.
- **rules** xác định loại operation/resource được gửi đến webhook.

Không sao chép nguyên cấu hình ví dụ vào production. Cần bổ sung selectors, namespace scope, policy version, monitoring, certificate lifecycle và kế hoạch rollback theo kiến trúc cluster.

## 6. ValidatingAdmissionPolicy và CEL

Kubernetes cung cấp ValidatingAdmissionPolicy để đánh giá policy bằng Common Expression Language (CEL) trong API server. Cách này phù hợp với các kiểm tra object có thể biểu diễn bằng expression và không cần gọi một dịch vụ webhook bên ngoài. Tính năng, API version và mức độ hỗ trợ cần được kiểm tra theo phiên bản Kubernetes; ValidatingAdmissionPolicy ổn định từ Kubernetes v1.30.

Ưu điểm:

- Không cần duy trì một webhook service riêng cho các rule đơn giản.
- Policy được đánh giá gần API server và không phụ thuộc network đến một service bên ngoài.
- CEL có kiểu và giới hạn biểu thức theo môi trường Kubernetes.
- Có thể gắn policy vào phạm vi resource qua binding và chọn hành động validation.

Hạn chế:

- CEL policy không phải nơi thực hiện truy vấn tùy ý ra Internet hoặc side effect.
- Không thay thế một hệ thống xác minh chữ ký/image provenance phức tạp nếu policy cần nguồn dữ liệu bên ngoài.
- Cần kiểm tra API version, match constraints, binding và hành vi của cluster cụ thể.
- Expression phải được kiểm thử với object thiếu field, null, list rỗng và các phiên bản schema khác nhau.

### 6.1. Ví dụ policy chặn Pod dùng hostNetwork

Policy sau minh họa việc từ chối Pod nếu bật host networking:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: deny-host-network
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
    - expression: "!has(object.spec.hostNetwork) || object.spec.hostNetwork == false"
      message: "Pod không được bật hostNetwork trong namespace này."
~~~

Tạo policy chưa đủ để nó áp dụng. Cần tạo ValidatingAdmissionPolicyBinding trỏ đến policy:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: deny-host-network-binding
spec:
  policyName: deny-host-network
  validationActions:
    - Deny
~~~

Ví dụ áp dụng cho Pod trong phạm vi match của policy. Trước khi dùng, kiểm tra phiên bản API server, CEL expression, binding và các namespace cần ngoại lệ. Policy này chỉ minh họa một thuộc tính; nó không thay thế Pod Security Admission hoặc các kiểm tra về hostPID, hostIPC, hostPath, capabilities, user identity và các cấu hình khác.

## 7. Thiết kế policy cho Pod và workload

Admission policy thường được dùng để bảo đảm cấu hình Pod an toàn trước khi workload được tạo. Các thuộc tính nên được xem xét theo threat model, yêu cầu nền tảng và mức độ nhạy cảm của workload.

| Thuộc tính | Hướng kiểm soát | Rủi ro khi cấu hình quá rộng |
|---|---|---|
| **privileged** | Từ chối theo mặc định; ngoại lệ chỉ cho workload được phê duyệt | Container có quyền cao hơn và có thể tương tác sâu với kernel/device |
| **hostNetwork** | Chặn hoặc giới hạn namespace/node agent cần thiết | Bỏ qua một phần network isolation của Pod |
| **hostPID / hostIPC** | Không cho phép nếu không có nhu cầu đặc biệt | Chia sẻ namespace với host và tăng khả năng quan sát/tác động tiến trình |
| **hostPath** | Allowlist path rất hẹp hoặc cấm | Mount filesystem node, có thể lộ secret/socket hoặc sửa dữ liệu host |
| **Linux capabilities** | Chỉ cấp capability thực sự cần | Tăng quyền của process trong container |
| **runAsNonRoot** | Yêu cầu process không chạy root nếu workload hỗ trợ | Giảm rủi ro khi ứng dụng bị khai thác |
| **allowPrivilegeEscalation** | Đặt false khi phù hợp | Process có thể tăng quyền qua cơ chế hệ điều hành |
| **readOnlyRootFilesystem** | Bật khi ứng dụng không cần ghi root filesystem | Giảm khả năng sửa binary/config trong container đang chạy |
| **seccompProfile** | Yêu cầu profile phù hợp, thường là RuntimeDefault hoặc profile được phê duyệt | Mở rộng syscall có thể gọi |
| **automountServiceAccountToken** | Tắt nếu workload không cần gọi Kubernetes API | Giảm khả năng lấy token từ filesystem của Pod |
| **Image reference** | Allowlist registry và ưu tiên digest pinning | Image mutable hoặc không rõ nguồn có thể thay đổi sau review |
| **Resource requests/limits** | Yêu cầu giá trị hợp lý | Một Pod có thể tiêu thụ quá nhiều CPU/RAM hoặc làm cạn node |

Không áp dụng một rule cứng cho mọi workload nếu có thành phần hệ thống cần quyền đặc biệt. Hãy định nghĩa baseline theo namespace/owner, tạo ngoại lệ hẹp và đánh giá cả workload mới lẫn workload đang chạy.

### 7.1. Kiểm soát image

Admission có thể kiểm tra image reference trước khi Pod được lưu. Các policy thường dùng:

- Chỉ cho phép registry nội bộ hoặc registry đối tác đã phê duyệt.
- Từ chối image dùng tag mutable như latest trong môi trường yêu cầu reproducibility.
- Yêu cầu digest pinning để xác định chính xác image content.
- Kiểm tra chữ ký, provenance và attestations bằng hệ thống xác minh phù hợp.
- Từ chối image không có owner hoặc metadata supply chain cần thiết.
- Có quy trình exception cho image khẩn cấp và image hệ thống.

Kiểm tra chuỗi registry trong admission chưa chứng minh image an toàn. Cần xác minh digest, chữ ký, build provenance, scan result và policy của registry. Nếu webhook truy vấn registry hoặc hệ thống attestation bên ngoài, cần giới hạn timeout, cache có kiểm soát và xử lý outage.

### 7.2. Security context và Pod Security Standards

Security context có thể được khai báo ở cấp Pod và container. Cần hiểu quy tắc kế thừa và override giữa hai cấp. Một policy chỉ kiểm tra spec.securityContext ở cấp Pod có thể bỏ sót cấu hình container-level. Tương tự, một rule kiểm tra container thường nhưng bỏ qua init container hoặc ephemeral container có thể tạo lỗ hổng coverage.

Pod Security Admission cung cấp baseline theo chuẩn; policy riêng cần kiểm tra tất cả container class liên quan và subresource phù hợp. Không giả định một field ở cấp Pod luôn áp dụng đồng nhất nếu container có thể override field đó.

## 8. Match rules, selectors và phạm vi áp dụng

Một policy chỉ bảo vệ request mà nó thực sự match. Với webhook, các thuộc tính quan trọng gồm:

- **operations:** CREATE, UPDATE, DELETE hoặc CONNECT.
- **apiGroups** và **apiVersions:** nhóm/version API.
- **resources:** resource và subresource.
- **scope:** Namespaced hoặc Cluster.
- **namespaceSelector:** chọn namespace dựa trên label.
- **objectSelector:** chọn object dựa trên label.
- **matchPolicy:** cách xử lý tương đương giữa các API version.
- **matchConditions:** điều kiện bổ sung nếu API version hỗ trợ.

### 8.1. Namespace selector và ngoại lệ

Namespace selector thường được dùng để áp dụng policy theo môi trường hoặc loại workload. Tuy nhiên, nếu developer có quyền sửa label namespace, họ có thể tự đưa namespace ra khỏi selector. Ví dụ, một selector loại trừ policy=disabled sẽ không an toàn nếu nhiều người có quyền gắn label đó.

Kiểm soát:

- Hạn chế ai được tạo namespace và sửa label nhạy cảm.
- Không dùng label do workload owner tự quản lý làm ngoại lệ cho policy quan trọng.
- Dùng namespace riêng cho system component và ngoại lệ được phê duyệt.
- Audit mọi thay đổi label ảnh hưởng policy match.
- Rà soát selector sau khi đổi tên namespace, label hoặc team ownership.

### 8.2. Object selector không phải ranh giới tin cậy

Object selector chọn object dựa trên label của chính object. Nếu caller có thể tự thêm hoặc sửa label dùng làm điều kiện loại trừ, họ có thể khiến object không match webhook. Với policy bảo mật quan trọng, tránh tạo ngoại lệ dựa trên label do chính caller kiểm soát. Nếu cần label attestation, phải bảo vệ nguồn tạo label và quyền sửa.

### 8.3. Subresource và operation coverage

Một rule chỉ match pods có thể không tự bao phủ mọi subresource hoặc thao tác liên quan đến Pod. Các subresource như pods/exec, pods/ephemeralcontainers, pods/status hoặc các resource con khác có hành vi và operation riêng. Cần xem API request thực tế và khai báo rule cụ thể. Admission không thay thế authorization đối với exec, attach, port-forward hoặc thao tác truy cập container.

## 9. Failure policy: Fail-closed và Fail-open

Webhook cần có cách xử lý khi API server không gọi được webhook, webhook timeout hoặc trả response lỗi.

| Cấu hình | Hành vi khái quát | Đánh đổi |
|---|---|---|
| **failurePolicy: Fail** | Request phù hợp bị từ chối khi webhook gặp lỗi theo điều kiện được định nghĩa | Bảo vệ policy mạnh hơn nhưng webhook outage có thể chặn triển khai hoặc thao tác cluster |
| **failurePolicy: Ignore** | API server bỏ qua lỗi gọi webhook và tiếp tục request | Tăng khả năng sẵn sàng nhưng có thể cho request đi qua khi policy không được đánh giá |

Với policy bảo mật cốt lõi, fail-closed thường phù hợp hơn nếu tổ chức chấp nhận tác động availability và có webhook HA. Với policy không thiết yếu hoặc giai đoạn rollout, có thể cân nhắc fail-open cùng biện pháp bù trừ và monitoring. Không chọn Ignore chỉ để tránh lỗi triển khai mà không đánh giá đường bypass.

### 9.1. Thiết kế webhook có tính sẵn sàng cao

- Chạy nhiều replica ở node/zone khác nhau khi nền tảng hỗ trợ.
- Có readiness/liveness probe đúng mục đích và resource requests/limits.
- Dùng PodDisruptionBudget và topology spread phù hợp để giảm gián đoạn bảo trì.
- Tránh webhook phụ thuộc vào workload mà chính webhook đang kiểm tra theo cách tạo vòng phụ thuộc.
- Đảm bảo API server có network path đến webhook service.
- Đặt timeout ngắn, phù hợp độ trễ thực tế và xử lý request đồng thời.
- Theo dõi latency, error rate, timeout, rejected request và replica health.
- Có kế hoạch certificate rotation và rollout config không gây gián đoạn.
- Kiểm tra webhook hoạt động trong tình huống node drain, scale, DNS delay và network disruption.

Webhook không nên thực hiện tác vụ chậm như quét toàn bộ image từ đầu hoặc gọi nhiều API ngoài. Có thể đưa kết quả scan/attestation vào hệ thống trước đó rồi admission chỉ xác minh bằng dữ liệu tin cậy đã sẵn có.

## 10. Bảo vệ webhook endpoint và TLS

API server cần xác minh danh tính TLS server của webhook. Nếu CA bundle hoặc endpoint bị thay đổi trái phép, API server có thể gửi AdmissionReview đến dịch vụ không đáng tin. Ngược lại, certificate hết hạn hoặc CA rotation sai có thể khiến webhook không được gọi và làm request bị fail theo failure policy.

Các kiểm soát:

- Dùng endpoint service nội bộ và port được kiểm soát khi có thể.
- Chỉ định CA bundle tin cậy; không tắt TLS verification.
- Quản lý private key của webhook như secret, hạn chế quyền đọc và rotation.
- Kiểm tra DNS/service name khớp certificate SAN.
- Theo dõi thời hạn certificate và cảnh báo trước khi hết hạn.
- Hạn chế network access đến webhook; chỉ API server và thành phần vận hành cần thiết được kết nối.
- Không expose webhook service public nếu không có yêu cầu kiến trúc rõ ràng.
- Bảo vệ RBAC cho Secret, Service, Deployment và WebhookConfiguration.
- Ghi audit thay đổi clientConfig, caBundle, service reference và rules.

AdmissionReview request chứa object đang được tạo/cập nhật và có thể có dữ liệu nhạy cảm. Webhook cần bảo vệ request trong bộ nhớ, không ghi toàn bộ object vào log và không gửi payload sang hệ thống ngoài nếu không cần.

### 10.1. AdmissionReview response

Webhook nhận AdmissionReview với request UID, operation, resource, object/oldObject và thông tin caller. Response phải khớp UID, dùng phiên bản được khai báo và trả kết quả hợp lệ. Với mutating webhook, patch cần đúng định dạng và khai báo patch type phù hợp. Lỗi parse hoặc response sai có thể khiến API server từ chối request theo failure policy.

Không tin dữ liệu do webhook client gửi qua HTTP nếu không có TLS và network restriction. Webhook nên kiểm tra request structure, xử lý API version tương thích và tránh lưu trữ object nhạy cảm ngoài thời gian cần thiết.

## 11. Side effects, dry-run và tính lặp lại

API server có thể nhận request ở chế độ dry-run để kiểm tra trước khi ghi object. Webhook cần khai báo sideEffects chính xác để API server biết có thể gọi webhook trong dry-run hay không.

Các giá trị khai báo thường gặp:

- **None:** webhook không gây side effect.
- **NoneOnDryRun:** webhook có thể có side effect trong request thường nhưng không gây side effect khi request dry-run.
- Các giá trị legacy/khác có thể tồn tại tùy API version; cần theo tài liệu cluster.

Không khai báo None nếu webhook thực tế tạo tài nguyên bên ngoài, gửi notification, thay đổi database hoặc thực hiện thao tác không thể hoàn tác. Tốt nhất, admission webhook chỉ đánh giá và trả quyết định/patch, không thực hiện side effect bên ngoài.

Một request có thể được retry do network hoặc control-plane behavior. Vì vậy, không dùng admission làm nơi thực hiện giao dịch nghiệp vụ không idempotent. Nếu cần side effect, hãy thiết kế controller riêng với cơ chế reconcile, retry và idempotency.

## 12. Quyền sửa admission configuration

Admission policy chỉ có hiệu lực nếu cấu hình không bị principal ngoài thẩm quyền thay đổi. Các tài nguyên nhạy cảm gồm:

- MutatingWebhookConfiguration và ValidatingWebhookConfiguration.
- ValidatingAdmissionPolicy và ValidatingAdmissionPolicyBinding.
- Namespace labels ảnh hưởng selector hoặc Pod Security Admission.
- Service, Deployment, ConfigMap và Secret chứa webhook.
- RBAC Role/ClusterRole và Binding của security namespace.
- Certificate/CA bundle và nguồn cấp certificate.
- API server admission plugin configuration trong cluster tự quản lý.

Chỉ nhóm platform/security được chỉ định mới nên có quyền sửa policy và webhook config. Tách quyền deploy webhook service khỏi quyền thay đổi match rules/failure policy nếu kiến trúc cho phép. Bảo vệ namespace chứa webhook, không cho workload thông thường ghi Secret hoặc sửa Deployment/Service ở đó.

### 12.1. Self-lockout và đường khôi phục

Một policy có thể vô tình chặn chính thao tác cần để sửa hoặc xóa policy đó. Ví dụ, webhook không sẵn sàng nhưng fail-closed, hoặc rule áp dụng lên namespace chứa webhook và ngăn rollout bản sửa. Đây là tình huống self-lockout.

Chuẩn bị:

- Kiểm thử policy và webhook trong staging trước khi áp dụng cluster-wide.
- Có quy trình break-glass theo quyền quản trị cluster và chính sách tổ chức.
- Giữ cấu hình bootstrap tối thiểu có thể khôi phục.
- Tránh để webhook phụ thuộc vào một thành phần mà nó đang kiểm soát.
- Có rollback manifest/config đã review.
- Theo dõi API server rejection và webhook availability ngay sau rollout.
- Tài liệu hóa cách khôi phục khi certificate, service hoặc policy bị cấu hình sai.

Không tạo một tài khoản hoặc webhook bypass bí mật không có audit. Đường khẩn cấp cần giới hạn owner, quyền, thời gian và ghi nhận mọi lần sử dụng.

## 13. Kết hợp admission với RBAC và namespace governance

RBAC kiểm soát ai có thể thao tác resource; admission kiểm soát nội dung hoặc điều kiện của request. Hai lớp cần được thiết kế cùng nhau.

Ví dụ:

- Developer có quyền tạo Deployment trong namespace của team nhưng không có quyền sửa ClusterRole hoặc webhook configuration.
- Team owner có thể cập nhật một số label ứng dụng nhưng không được sửa label namespace dùng làm policy exemption.
- Platform controller có quyền tạo resource hệ thống nhưng chỉ trong namespace và resource được xác định.
- CI/CD identity chỉ deploy image đã được build và scan theo pipeline được phê duyệt.
- Security team quản lý policy và ngoại lệ; application team chịu trách nhiệm cấu hình workload tuân thủ.

Nếu mọi developer đều có quyền tạo namespace, sửa label và thay đổi admission policy, policy tập trung có thể bị vô hiệu hóa. Cần kiểm tra quyền tạo namespace, update namespace labels, impersonation, escalation và bind role, không chỉ quyền tạo Pod.

## 14. Image supply chain và admission

Admission có thể là điểm cưỡng chế cuối cùng trước khi image được chạy. Một policy tốt có thể yêu cầu:

- Image đến từ registry được phê duyệt.
- Image reference dùng digest cố định trong môi trường nhạy cảm.
- Image có chữ ký hợp lệ từ signer được tin cậy.
- Provenance/attestation chứng minh image được tạo bởi pipeline được phép.
- Scan result đáp ứng ngưỡng severity và thời hạn.
- Base image và dependency đáp ứng chính sách vòng đời.

Có hai cách triển khai phổ biến:

1. **Precomputed evidence:** pipeline scan/sign/attest trước; admission kiểm tra evidence đã được lưu hoặc có thể xác minh nhanh.
2. **Admission-time verification:** webhook gọi hệ thống xác minh để kiểm tra signature/attestation; cần timeout, cache, retry và failure policy cẩn thận.

Không chỉ kiểm tra image tag hoặc registry prefix rồi kết luận image đáng tin. Tag có thể thay đổi; registry hợp lệ vẫn có thể chứa image không an toàn. Digest xác định nội dung image nhưng không chứng minh ai build hoặc nội dung có an toàn. Cần kết hợp signature, provenance, policy và scan.

Nếu admission-time verifier không sẵn sàng, phải có quyết định rõ về fail-closed/fail-open. Với workload nhạy cảm, không nên âm thầm bỏ qua xác minh chỉ vì dịch vụ attest tạm thời không phản hồi.

## 15. Policy rollout: audit, warn rồi enforce

Áp dụng policy nghiêm ngặt ngay trên cluster đang chạy có thể làm hỏng deployment hợp lệ hoặc chặn hệ thống cần đặc quyền. Nên rollout theo giai đoạn:

1. **Inventory:** xác định workload, namespace, owner và cấu hình hiện tại.
2. **Observe:** bật audit hoặc warn để phát hiện vi phạm mà chưa chặn.
3. **Remediate:** làm việc với owner để sửa security context, image, resource limit và metadata.
4. **Pilot:** enforce trên namespace thử nghiệm hoặc nhóm workload nhỏ.
5. **Expand:** mở rộng theo nhóm và theo môi trường sau khi theo dõi kết quả.
6. **Enforce:** bật policy bắt buộc ở phạm vi mục tiêu.
7. **Review exceptions:** kiểm tra ngoại lệ, owner, expiry và bằng chứng sử dụng.
8. **Regression:** kiểm thử lại sau khi nâng cấp cluster, webhook hoặc policy.

Với Pod Security Admission, có thể dùng warn và audit trước khi chuyển enforce. Với ValidatingAdmissionPolicy, kiểm tra validationActions như Warn, Audit và Deny theo API version và mục tiêu rollout. Với webhook, cần thiết kế chế độ quan sát riêng nếu không có hành vi audit-only tích hợp tương ứng.

Không giữ chế độ warn/audit vô thời hạn mà không có owner và deadline. Nếu không có kế hoạch chuyển sang enforce hoặc xử lý ngoại lệ, policy có thể chỉ tạo log mà không giảm rủi ro.

## 16. Kiểm thử admission controller

Kiểm thử cần xác minh cả đường hợp lệ và đường bị từ chối. Dùng namespace thử nghiệm, image không chứa dữ liệu thật và request có thể xóa/rollback.

### 16.1. Server-side dry-run

Kubernetes hỗ trợ server-side dry-run cho nhiều API request. Ví dụ:

~~~bash
kubectl apply --dry-run=server -f pod-example.yaml
~~~

Dry-run gửi request đến API server để thực hiện các bước validation/admission có thể chạy an toàn mà không persist object. Webhook phải khai báo sideEffects phù hợp để được gọi trong dry-run. Dry-run không chứng minh mọi hành vi runtime hoặc controller reconciliation đều thành công; nó chỉ kiểm tra đường request được hỗ trợ.

### 16.2. Ma trận kiểm thử

| Trường hợp | Kết quả mong đợi |
|---|---|
| Pod đáp ứng policy | Được admission chấp nhận |
| Pod bật hostNetwork trong namespace bị cấm | Bị từ chối với message rõ ràng |
| Pod chạy privileged ngoài ngoại lệ | Bị từ chối |
| Image từ registry không được phép | Bị từ chối |
| Image tag mutable trong môi trường yêu cầu digest | Bị từ chối |
| Pod thiếu resource limit theo policy | Bị từ chối hoặc cảnh báo trong giai đoạn rollout |
| Namespace label exemption do developer sửa | Bị chặn bởi RBAC hoặc phát hiện qua audit |
| Webhook endpoint không sẵn sàng với failurePolicy Fail | Request phù hợp bị từ chối và có alert |
| Webhook endpoint không sẵn sàng với failurePolicy Ignore | Hành vi fail-open được ghi nhận và có biện pháp bù trừ |
| Webhook certificate hết hạn/CA sai | Lỗi TLS được phát hiện; alert và quy trình khôi phục hoạt động |
| Webhook trả AdmissionReview sai UID/version | API server xử lý lỗi theo failure policy; lỗi được giám sát |
| Mutating webhook được gọi lại | Không tạo mutation trùng lặp |
| Dry-run request | Không phát sinh side effect ngoài dự kiến |
| Request đến subresource không nằm trong rule | Được nhận diện là ngoài coverage của policy và có kiểm soát khác |
| Policy update không có quyền | Bị RBAC từ chối |
| Cluster upgrade/API version change | Policy và webhook vẫn hoạt động hoặc lỗi được phát hiện trong staging |

### 16.3. Bằng chứng kiểm thử

Lưu:

- Cluster/version và namespace thử nghiệm.
- Policy/webhook name và version.
- Request manifest đã loại bỏ dữ liệu nhạy cảm.
- Kết quả dry-run hoặc response API server.
- Admission audit annotation/event nếu được cấu hình.
- Webhook latency, error, certificate status và failure policy.
- Owner, thời điểm và kết quả remediation.

Không lưu Secret, token, certificate private key hoặc toàn bộ object có dữ liệu nhạy cảm trong báo cáo.

## 17. Logging, metrics và cảnh báo

Admission là nơi có thể quan sát policy decision và thay đổi object. Cần ghi nhận đủ thông tin để biết request bị từ chối vì lý do gì, nhưng tránh log toàn bộ Pod spec hoặc Secret data.

Metadata hữu ích:

- Request UID, user/group/service account đã xác thực.
- Operation, API group/version, resource, namespace và object name.
- Policy/webhook name và policy version.
- Decision: allow, deny, warn, mutate hoặc error.
- Violation code/field path đã chuẩn hóa.
- Failure policy, timeout và webhook endpoint health.
- Latency, request count, rejection rate và retry.
- Image registry/digest ở mức phù hợp.
- Thay đổi selector, binding, CA bundle, service endpoint và failure policy.

Không ghi giá trị Secret, token, private key hoặc toàn bộ environment variable. Nếu cần lưu object để điều tra, phải redaction, giới hạn quyền và retention.

Các cảnh báo nên có:

- Tăng đột biến admission deny hoặc timeout.
- Webhook replica không sẵn sàng hoặc certificate sắp hết hạn.
- Thay đổi MutatingWebhookConfiguration/ValidatingWebhookConfiguration.
- Thay đổi policy, binding hoặc namespace exemption label.
- Tăng request từ principal không thường xuyên tạo workload.
- Pod privileged, hostPath hoặc hostNetwork được tạo trong namespace nhạy cảm.
- Thay đổi image registry, digest hoặc signature policy.
- Tắt Pod Security enforcement hoặc hạ mức policy.
- Admission failure gây ảnh hưởng rollout hoặc system component.

Kết hợp audit event với Kubernetes events, API server metrics, webhook logs và deployment history. Không dựa vào webhook log riêng vì attacker có quyền quản trị có thể xóa hoặc thay đổi chính thành phần đó.

## 18. Những lỗi thiết kế thường gặp

- **Coi admission thay thế RBAC:** caller vẫn cần quyền hợp lệ; admission kiểm tra nội dung và điều kiện của request.
- **Chỉ kiểm tra Pod mà bỏ qua workload controller:** Deployment/Job/CronJob template có thể tạo Pod sau đó; policy cần coverage phù hợp ở resource hoặc Pod cuối cùng.
- **Không xét init/ephemeral containers:** một số kiểm tra chỉ duyệt containers có thể bỏ sót container class khác.
- **Dùng namespace selector có thể tự sửa:** owner workload tự gỡ namespace khỏi policy.
- **Tin object label do caller tự đặt:** label không phải attestation nếu không được bảo vệ.
- **Đặt failurePolicy Ignore cho policy quan trọng:** webhook outage trở thành đường bỏ qua kiểm soát.
- **Đặt failurePolicy Fail mà không có HA:** một webhook đơn lẻ có thể chặn thao tác toàn cluster khi gặp sự cố.
- **Webhook không idempotent:** reinvocation tạo sidecar hoặc patch lặp.
- **Webhook gây side effect:** retry/dry-run có thể tạo tác động ngoài dự kiến.
- **Không kiểm tra TLS/certificate rotation:** CA hoặc certificate lỗi làm webhook không thể được gọi.
- **Cho quá nhiều người sửa webhook config:** policy có thể bị thay đổi để bỏ qua kiểm soát.
- **Không bảo vệ namespace webhook:** workload khác có thể sửa service, secret hoặc deployment của policy engine.
- **Chỉ kiểm tra image registry:** không xác minh digest, signature, provenance hoặc scan result.
- **Không test dry-run và failure mode:** chỉ biết policy hoạt động khi mọi dịch vụ đều bình thường.
- **Không quản lý ngoại lệ:** exception trở thành cấu hình vĩnh viễn và khó audit.
- **Không kiểm tra sau upgrade:** thay đổi API version hoặc schema làm policy ngừng match.

## 19. Quy trình review admission controller có kiểm soát

Một đợt review nên đi từ cấu hình API server đến policy và webhook runtime:

1. **Chốt phạm vi:** cluster, Kubernetes version, namespaces, resource types và môi trường được phép kiểm tra.
2. **Lập danh mục controller:** built-in plugin, Pod Security Admission, mutating/validating webhook, ValidatingAdmissionPolicy và policy engine bên thứ ba.
3. **Kiểm tra request coverage:** operations, apiGroups, versions, resources, subresources, scope, selectors và match conditions.
4. **Đánh giá policy:** Pod security, image, identity, resource limits, metadata và ngoại lệ.
5. **Kiểm tra RBAC:** ai có thể sửa policy, binding, webhook config, namespace label, service, deployment và secret.
6. **Kiểm tra webhook trust:** endpoint, TLS, CA bundle, certificate lifecycle, network access và AdmissionReview handling.
7. **Kiểm tra availability:** replica, timeout, failurePolicy, readiness, PDB, dependency và recovery path.
8. **Kiểm tra mutation:** idempotency, reinvocation, patch scope, sideEffects và dry-run.
9. **Kiểm tra rollout:** audit/warn, pilot, enforce, exception owner và expiry.
10. **Kiểm tra telemetry:** audit, metrics, logs, alert và redaction.
11. **Kiểm thử có kiểm soát:** server-side dry-run và request mẫu hợp lệ/không hợp lệ trong namespace thử nghiệm.
12. **Ưu tiên remediation:** sửa bypass selector, quyền sửa policy, fail-open không phù hợp, webhook single point of failure và coverage thiếu.
13. **Xác minh lại:** kiểm tra effective policy, request decision, webhook health và cập nhật inventory.

Chỉ kiểm thử trên cluster thuộc phạm vi được giao. Không cố tình làm webhook production ngừng hoạt động, không tạo Pod privileged hoặc mount hostPath nguy hiểm trên node thật để chứng minh policy. Dùng staging hoặc manifest thử nghiệm không có khả năng truy cập dữ liệu/node nhạy cảm.

## 20. Ví dụ: chặn workload privileged và quản lý ngoại lệ

Một cluster dùng chung cho nhiều nhóm. Một số agent hệ thống cần hostNetwork hoặc quyền đặc biệt, nhưng ứng dụng thông thường không cần. Ban đầu, nhóm vận hành tạo validating webhook kiểm tra Pod và dùng namespace selector loại trừ namespace có label admission=skip. Developer có quyền sửa label namespace nên có thể đưa workload của mình ra khỏi policy.

Thiết kế cải thiện:

- Dùng Pod Security Admission ở mức phù hợp cho namespace ứng dụng.
- Tách namespace hệ thống cần đặc quyền và gán owner rõ ràng.
- Hạn chế quyền tạo namespace và sửa label liên quan đến policy.
- Không dùng label do application team tự sửa làm bằng chứng miễn trừ.
- Với rule riêng, dùng ValidatingAdmissionPolicy/CEL nếu đủ khả năng hoặc webhook được quản lý bởi platform/security team.
- Dùng ngoại lệ theo namespace/workload cụ thể, có lý do, owner, expiry và audit.
- Bảo vệ webhook service, secret, certificate và configuration bằng RBAC hẹp.
- Chạy nhiều replica, đặt timeout hợp lý và chọn failurePolicy theo mức độ quan trọng.
- Bật audit/warn trước, sửa workload vi phạm rồi mới enforce.
- Test server-side dry-run và các tình huống webhook timeout/certificate rotation trong staging.

Kết quả là workload ứng dụng không thể tự gỡ policy bằng cách thay label; ngoại lệ được quản lý như một quyết định có owner và thời hạn. Webhook cũng không trở thành điểm lỗi đơn lẻ làm dừng toàn cluster.

## 21. Checklist kiểm soát admission controller

| Miền | Câu hỏi xác minh |
|---|---|
| Inventory | Có danh sách đầy đủ built-in plugin, webhook, policy và binding không? |
| Coverage | Rule có bao phủ đúng operations, resources, versions, subresources và scope không? |
| RBAC | Chỉ principal được phép mới sửa policy, webhook, binding và exemption label không? |
| Pod security | Có baseline cho privileged, host namespaces, hostPath, capabilities, seccomp và runAsNonRoot không? |
| Image | Registry, digest, signature/provenance và scan policy có được kiểm tra không? |
| Mutation | Webhook idempotent, deterministic, minimal và không tạo side effect không? |
| Validation | Validator kiểm tra object sau mutation và không phụ thuộc thứ tự webhook không? |
| TLS | API server xác minh certificate webhook; CA bundle và rotation có owner không? |
| Availability | Replica, timeout, failurePolicy, PDB, network và alert có phù hợp không? |
| Exemptions | Ngoại lệ có hẹp, có owner, expiry và audit không? |
| Dry-run | Webhook khai báo sideEffects đúng và server-side dry-run hoạt động không? |
| Observability | Có audit, metric, log redaction và alert cho thay đổi policy không? |
| Recovery | Có rollback/break-glass được kiểm soát khi policy gây self-lockout không? |
| Lifecycle | Policy được review sau upgrade, thay đổi API version và thay đổi workload không? |

## 22. Tự kiểm tra

1. Admission control được thực hiện ở giai đoạn nào trong request flow của Kubernetes?
2. Authentication, authorization và admission trả lời những câu hỏi khác nhau như thế nào?
3. Mutating webhook khác validating webhook ra sao, và vì sao mutation cần idempotent?
4. Pod Security Admission có những mức và chế độ thực thi nào?
5. Vì sao ValidatingAdmissionPolicy cần cả policy và binding?
6. failurePolicy Fail và Ignore tạo ra đánh đổi bảo mật/availability nào?
7. Namespace selector có thể bị vô hiệu hóa như thế nào nếu developer được sửa label?
8. Webhook cần khai báo sideEffects chính xác vì sao dry-run và retry có thể gọi webhook?
9. Vì sao admission-time image verification cần xem cả digest, signature và provenance?
10. Những thành phần nào phải được bảo vệ để ngăn principal không được phép sửa admission policy?

Khi trả lời được các câu hỏi này, bạn có thể kiểm kê admission controller như một điểm thực thi policy của Kubernetes, phân biệt vai trò của RBAC và admission, thiết kế mutating/validating rule, bảo vệ webhook và quản lý ngoại lệ. Admission control hiệu quả cần có coverage rõ, quyền sửa hạn chế, policy được rollout có kiểm soát, webhook sẵn sàng và telemetry đủ để phát hiện khi guardrail bị thay đổi hoặc không còn được áp dụng.
