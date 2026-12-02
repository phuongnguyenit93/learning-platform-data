# Áp dụng quy tắc tiếp nhận workload trước khi cho phép chạy

## 1. Vì sao cần kiểm tra workload trước khi tạo Pod?

Trong một Kubernetes cluster dùng chung, nhiều nhóm có thể cùng triển khai ứng dụng nhưng có yêu cầu khác nhau về bảo mật, tài nguyên, mạng, image và quyền vận hành. Nếu mỗi nhóm tự chọn cấu hình mà không có quy tắc chung, cluster dễ xuất hiện workload chạy privileged, dùng image không rõ nguồn, thiếu resource requests, truy cập Secret quá rộng hoặc tiêu thụ hết tài nguyên của nhóm khác.

Admission control là lớp kiểm tra request tới Kubernetes API sau khi người gửi đã được xác thực và cấp quyền, nhưng trước khi object được lưu. Lớp này giúp cluster áp dụng quy tắc tiếp nhận nhất quán: request hợp lệ được chấp nhận, request vi phạm bị cảnh báo hoặc từ chối.

Trong module điều phối container, admission policy là một phần của vòng đời workload. Deployment có thể được tạo thành công nhưng Pod do controller sinh ra vẫn cần qua admission. Vì vậy, policy phải kiểm tra đúng loại object và đúng thời điểm.

Mục tiêu của chính sách đa nhóm:

- Dùng một baseline bảo mật và vận hành thống nhất cho cluster.
- Cho phép mỗi team có namespace, quota, danh tính và quyền triển khai phù hợp.
- Kiểm tra image, security context, metadata và tài nguyên trước khi Pod chạy.
- Ngăn một nhóm chiếm hết tài nguyên hoặc mở rộng quyền sang nhóm khác.
- Cung cấp ngoại lệ có kiểm soát cho workload hạ tầng hoặc nhu cầu đặc biệt.
- Giúp team hiểu lý do bị từ chối và tự sửa manifest.

Admission không thay thế RBAC, ResourceQuota, NetworkPolicy hay runtime security. Các cơ chế này giải quyết những câu hỏi khác nhau và cần được kết hợp.

## 2. Các lớp chính sách trong cluster nhiều nhóm

Một mô hình dễ vận hành chia chính sách thành nhiều lớp:

| Lớp | Câu hỏi cần trả lời | Cơ chế điển hình |
|---|---|---|
| Cluster baseline | Quy tắc tối thiểu nào áp dụng cho mọi workload? | Pod Security Admission, ValidatingAdmissionPolicy, policy engine |
| Namespace/team | Team nào sở hữu namespace và được dùng bao nhiêu tài nguyên? | Namespace labels, RBAC, ResourceQuota, LimitRange |
| Workload | Pod có cấu hình an toàn và khai báo tài nguyên đúng không? | securityContext, image policy, admission validation |
| Network | Workload được phép nói chuyện với thành phần nào? | NetworkPolicy, service mesh policy nếu có |
| Identity | Process/Pod được gọi API hoặc dùng credential nào? | ServiceAccount, RBAC, Secret policy |
| Node/runtime | Workload được phép dùng host resource hoặc node pool nào? | Pod security, taints/tolerations, node affinity, runtime policy |
| Exception | Ai phê duyệt ngoại lệ, vì sao và trong bao lâu? | Quy trình phê duyệt, labels, policy parameters, audit |

Baseline nên được quản lý tập trung bởi platform team. Team ứng dụng có thể bổ sung policy cho nghiệp vụ của mình trong phạm vi được giao, miễn là không làm yếu baseline của cluster.

Namespace là một ranh giới quản trị hữu ích cho RBAC, quota và một số policy. Tuy nhiên, namespace không tự tạo ra ranh giới bảo mật hoàn chỉnh. Cần kết hợp quyền API, network isolation, secret access, node/runtime controls và quy trình triển khai.

## 3. Admission diễn ra ở đâu trong request lifecycle?

Khi client gửi request tạo hoặc cập nhật object, API server xử lý qua nhiều bước. Có thể hình dung luồng tổng quát:

```mermaid
flowchart TD
    C[kubectl / CI / Controller] --> A[Authentication]
    A --> Z[Authorization: RBAC]
    Z --> M[Mutating admission]
    M --> D[Schema validation]
    D --> V[Validating admission]
    V -->|Accepted| S[Persist object]
    V -->|Rejected| R[Return admission error]
    S --> W[Controllers reconcile]
    W --> P[Create Pod request]
    P --> PM[Pod admission checks]
    PM -->|Accepted| K[Scheduler and kubelet]
    PM -->|Rejected| E[Pod creation denied]
```

Admission xảy ra sau authentication/authorization và trước khi object được lưu. Request có thể bị từ chối bởi schema validation, admission controller tích hợp sẵn, ValidatingAdmissionPolicy hoặc webhook.

Điểm quan trọng với workload do controller quản lý:

- Người dùng tạo Deployment, StatefulSet hoặc Job; API server tiếp nhận object workload đó.
- Controller quan sát object và gửi request riêng để tạo Pod.
- Pod request tiếp tục đi qua admission.
- Policy kiểm tra Pod có thể từ chối Pod dù Deployment đã được lưu thành công.
- Khi Pod bị từ chối, controller thường tiếp tục thử reconcile; cần xem event của workload và thông báo admission để tìm nguyên nhân.

Do đó, policy ở Pod resource là lớp kiểm soát quan trọng để bắt các Pod được sinh ra từ Deployment, StatefulSet, DaemonSet, Job hoặc controller khác. Nếu chỉ kiểm tra object Deployment, một số đường tạo Pod khác có thể không được bao phủ.

## 4. Mutating và validating admission khác nhau thế nào?

Kubernetes có hai nhóm admission webhook chính.

### Mutating admission

Mutating webhook có thể thay đổi object trước khi validation hoàn tất. Ví dụ:

- Thêm label mặc định như team hoặc environment.
- Bổ sung imagePullSecrets theo namespace.
- Điền security context mặc định.
- Thêm sidecar hoặc volume cần thiết.
- Chuẩn hóa annotation theo quy ước của nền tảng.

Mutation nên có tính xác định và idempotent: cùng một object qua nhiều lần xử lý không tạo ra thay đổi lặp hoặc xung đột. Nếu nhiều webhook cùng sửa một field, thứ tự và chính sách reinvocation có thể ảnh hưởng kết quả.

Không nên âm thầm thêm quyền rộng hoặc thay đổi image của workload mà không có tài liệu rõ ràng. Người triển khai cần biết object cuối cùng đã được biến đổi như thế nào.

### Validating admission

Validating webhook hoặc ValidatingAdmissionPolicy chỉ kiểm tra object và chấp nhận/từ chối. Chúng phù hợp để áp dụng điều kiện bắt buộc:

- Chỉ cho phép image từ registry được phê duyệt.
- Yêu cầu label owner/team.
- Không cho phép privileged container.
- Bắt buộc resource requests/limits theo chuẩn.
- Chặn hostPath hoặc host namespace trong namespace ứng dụng.
- Bắt buộc ServiceAccount theo quy ước.

Validation nên cho thông báo đủ rõ để team biết field nào cần sửa và vì sao.

| Tiêu chí | Mutating | Validating |
|---|---|---|
| Có thể sửa object? | Có | Không |
| Mục đích | Đặt default, chuẩn hóa | Kiểm tra và thực thi điều kiện |
| Rủi ro | Thay đổi ngoài dự kiến, xung đột mutation | Từ chối nhầm request hợp lệ |
| Cách kiểm thử | So sánh object trước/sau mutation | Positive và negative test |
| Ví dụ | Thêm label mặc định | Từ chối image ngoài registry cho phép |

Một quy trình thường dùng là mutation để bổ sung giá trị an toàn có thể dự đoán, sau đó validation để đảm bảo object cuối cùng tuân thủ policy.

## 5. Thiết kế baseline và policy riêng cho từng team

Không nên tạo một bộ policy hoàn toàn khác nhau cho từng team nếu các yêu cầu cơ bản giống nhau. Điều đó làm tăng số lượng rule, khó cập nhật và dễ tạo lỗ hổng do cấu hình lệch.

Một cách tổ chức thực tế:

1. **Baseline cluster:** yêu cầu bảo mật tối thiểu, image registry được phép, resource declarations và cấm truy cập host ngoài ngoại lệ.
2. **Namespace profile:** mỗi namespace có owner/team, environment, quota, default limits và mức Pod Security phù hợp.
3. **Workload profile:** ứng dụng có thể chọn profile như web, worker, batch hoặc stateful trong danh sách đã được platform team định nghĩa.
4. **Team-specific policy:** chỉ bổ sung điều kiện nghiệp vụ cần thiết, ví dụ service bắt buộc có label data-classification.
5. **Exception:** chỉ áp dụng cho workload được phê duyệt, có owner, lý do, phạm vi và thời hạn.

Ví dụ nhãn namespace:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-payments
  labels:
    platform.example.com/team: payments
    platform.example.com/environment: production
    platform.example.com/cost-center: fin-042
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

Các label team/environment/cost-center là quy ước của tổ chức; cần thống nhất tên và giá trị ở cấp platform. Các label Pod Security Admission là label chuẩn của Kubernetes.

Không cho team tự gắn label namespace để tự nâng mức ngoại lệ. Quyền tạo namespace và sửa label bảo mật nên thuộc platform/admin role có kiểm soát.

## 6. Pod Security Standards và Pod Security Admission

Pod Security Standards (PSS) định nghĩa ba profile:

- **Privileged:** gần như không hạn chế, dành cho workload cần quyền đặc biệt và được quản lý riêng.
- **Baseline:** ngăn nhiều cấu hình đặc quyền phổ biến.
- **Restricted:** profile chặt hơn, yêu cầu nhiều biện pháp như non-root, seccomp, drop capabilities và không cho privilege escalation.

Pod Security Admission (PSA) áp dụng các profile theo namespace bằng ba chế độ:

| Chế độ | Hành vi |
|---|---|
| `enforce` | Từ chối Pod không tuân thủ |
| `audit` | Ghi nhận vi phạm vào audit event/annotation theo cơ chế của API server |
| `warn` | Trả cảnh báo cho client tạo hoặc cập nhật Pod |

Ví dụ namespace team ứng dụng:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-orders
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.32
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.32
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.32
```

Version trong ví dụ cần được thay bằng phiên bản Kubernetes mà cluster muốn ghim. Nếu không ghim, profile có thể theo phiên bản mặc định của cluster; ghim version giúp giảm thay đổi hành vi bất ngờ khi nâng cấp.

Nên triển khai theo trình tự:

1. Bật `warn` và `audit` trước để tìm workload vi phạm.
2. Sửa image, securityContext, volume và host access.
3. Thử workload mới trong namespace staging.
4. Bật `enforce` theo từng namespace sau khi đã xử lý vi phạm.
5. Theo dõi Pod bị từ chối và chuẩn bị quy trình exception có giới hạn.

PSS không bao phủ mọi quy tắc của tổ chức. Ví dụ, policy về registry, label owner, resource budget, image digest hoặc workload tier có thể cần ValidatingAdmissionPolicy hoặc policy engine.

## 7. Dùng ValidatingAdmissionPolicy để áp dụng quy tắc tổ chức

ValidatingAdmissionPolicy (VAP) cho phép khai báo validation bằng CEL (Common Expression Language) trực tiếp trong Kubernetes API. Đây là lựa chọn phù hợp cho nhiều quy tắc đơn giản mà không cần vận hành webhook riêng.

Ví dụ: chỉ cho phép container image từ registry nội bộ được phê duyệt. Policy dưới đây kiểm tra container chính và init container của Pod:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: approved-image-registry
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: "object.spec.containers.all(c, c.image.startsWith('registry.example.com/'))"
      message: "Container image phải thuộc registry.example.com"
    - expression: "!has(object.spec.initContainers) || object.spec.initContainers.all(c, c.image.startsWith('registry.example.com/'))"
      message: "Init container image phải thuộc registry.example.com"
```

Policy chỉ định nghĩa điều kiện. Cần tạo binding để chọn phạm vi áp dụng và hành động khi validation thất bại:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: approved-image-registry-production
spec:
  policyName: approved-image-registry
  validationActions:
    - Warn
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        platform.example.com/environment: production
```

Trong giai đoạn đầu, binding dùng `Warn` và `Audit` để quan sát. Sau khi đã xử lý image ngoài registry, có thể đổi validation action thành `Deny` để thực thi. Kiểm tra API version và schema của cluster trước khi áp dụng binding.

VAP cần được hỗ trợ bởi phiên bản Kubernetes của cluster. Kiểm tra API resource và trạng thái policy/binding trước khi đưa vào pipeline triển khai.

### Một số quy tắc có thể áp dụng bằng CEL

- Bắt buộc label team hoặc owner.
- Chỉ cho phép registry/domain được phê duyệt.
- Bắt buộc requests/limits cho CPU và memory.
- Không cho phép privileged container.
- Cấm hostPath trong namespace ứng dụng.
- Yêu cầu image theo digest hoặc quy ước tag bất biến.
- Chỉ cho phép ServiceAccount thuộc namespace của team.

Với các trường lặp như containers, initContainers và ephemeralContainers, cần quyết định rõ policy có bao phủ từng loại hay không. Ví dụ trên chỉ kiểm tra containers và initContainers trong Pod request; nếu tổ chức cần kiểm soát ephemeral container, phải bổ sung rule cho subresource phù hợp.

## 8. Khi nào cần admission webhook hoặc policy engine?

VAP/CEL phù hợp với điều kiện đơn giản, nhưng một số chính sách cần dữ liệu ngoài object hoặc logic phức tạp hơn:

- Xác minh chữ ký image và provenance attestation.
- Kiểm tra CVE theo ngưỡng và ngoại lệ được phê duyệt.
- Đối chiếu ticket hoặc metadata từ hệ thống quản trị.
- Áp dụng policy có cấu trúc nhiều rule và tái sử dụng.
- Mutation phức tạp hoặc tạo resource bổ trợ.

Có thể dùng validating/mutating admission webhook hoặc policy engine như Kyverno hay Gatekeeper nếu cluster đã chọn và vận hành các thành phần đó.

Khi dùng webhook, cần đánh giá:

- **failurePolicy:** `Fail` làm request bị từ chối nếu webhook lỗi/timeout; `Ignore` cho phép request tiếp tục trong một số lỗi webhook. Chọn theo mức độ quan trọng của policy và rủi ro availability.
- **timeoutSeconds:** đặt ngắn và phù hợp với ngân sách latency của API server.
- **namespaceSelector/objectSelector:** giới hạn đúng phạm vi, tránh áp dụng nhầm lên kube-system hoặc thành phần nền tảng.
- **sideEffects:** khai báo chính xác để API server biết webhook có tác động ngoài hay không, đặc biệt khi dùng dry-run.
- **TLS và service availability:** certificate, endpoint, replica, PodDisruptionBudget và monitoring của webhook phải được vận hành.
- **idempotency:** mutation phải có thể chạy lặp mà không tạo thay đổi sai lệch.
- **version compatibility:** nâng cấp webhook và policy có kiểm thử tương thích với API versions đang dùng.

Webhook có thể trở thành điểm lỗi chung của cluster. Một webhook chậm hoặc mất kết nối với `failurePolicy: Fail` có thể làm nhiều request không liên quan bị từ chối. Ngược lại, `Ignore` có thể cho workload vi phạm đi qua khi webhook gặp lỗi. Đây là quyết định bảo mật và độ sẵn sàng cần được cân nhắc rõ.

## 9. Phân quyền team bằng RBAC

Admission quyết định object có tuân thủ policy hay không. RBAC quyết định danh tính nào được phép gửi request. Hai lớp cần đi cùng nhau.

Mỗi team nên có ServiceAccount hoặc nhóm người dùng riêng và chỉ được thao tác trong namespace được giao. Không cấp quyền cluster-admin cho nhóm phát triển ứng dụng.

Ví dụ Role cho nhóm phát triển quản lý Deployment, Service và ConfigMap trong namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: app-deployer
  namespace: team-orders
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
  - apiGroups: [""]
    resources: ["pods", "services", "configmaps"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-developers
  namespace: team-orders
subjects:
  - kind: Group
    name: team-orders-developers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: app-deployer
  apiGroup: rbac.authorization.k8s.io
```

Role này không cấp quyền đọc Secret hoặc tạo Pod trực tiếp theo mọi cách. Trong thực tế, quyền cần thiết phụ thuộc quy trình deploy, controller và công cụ CI/CD. Cấp quyền riêng cho Secret khi có nhu cầu và giới hạn resource name/namespace; tránh cấp list toàn bộ Secret nếu ứng dụng chỉ cần một số Secret cụ thể.

Cần đặc biệt kiểm soát:

- Ai được tạo hoặc sửa Namespace.
- Ai được sửa label PSA và policy scope.
- Ai được tạo/sửa Role, RoleBinding, ClusterRoleBinding.
- Ai được tạo ServiceAccount hoặc gắn quyền vào ServiceAccount.
- Ai được sửa admission policy, webhook và binding.
- Ai được phép dùng pods/exec, pods/attach, pods/portforward hoặc ephemeral container.

Nếu một team có thể tự sửa policy hoặc binding bao phủ chính namespace của họ, họ có thể vô hiệu hóa rào chắn. Quyền quản lý policy nên thuộc platform/security role riêng.

## 10. Quota và LimitRange ngăn một team chiếm tài nguyên

Admission policy có thể kiểm tra Pod có khai báo resource requests/limits. ResourceQuota và LimitRange thực thi ngân sách tài nguyên theo namespace.

### ResourceQuota

ResourceQuota giới hạn tổng tài nguyên mà namespace có thể yêu cầu hoặc tạo:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-orders-budget
  namespace: team-orders
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    requests.storage: 200Gi
    persistentvolumeclaims: "10"
    pods: "60"
```

Khi quota hết, request tạo Pod hoặc PVC có thể bị từ chối. Đây là hành vi mong đợi để bảo vệ phần ngân sách của team khác, nhưng cần dashboard và cảnh báo để team biết quota còn bao nhiêu.

Nếu quota quản lý requests/limits, workload cần khai báo các trường tương ứng. Nếu không có requests hoặc limits, một số request có thể bị từ chối do quota không thể tính phần sử dụng.

### LimitRange

LimitRange đặt mặc định hoặc giới hạn tối thiểu/tối đa cho từng container/Pod trong namespace:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: team-orders-defaults
  namespace: team-orders
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: "1"
        memory: 512Mi
      min:
        cpu: 50m
        memory: 64Mi
      max:
        cpu: "4"
        memory: 8Gi
```

LimitRange có thể điền default request/limit nếu workload bỏ trống. Tuy nhiên, default không thay thế việc team hiểu workload cần bao nhiêu tài nguyên. Giá trị quá thấp có thể gây throttling/OOM; quá cao làm giảm khả năng schedule và gây lãng phí.

ResourceQuota quản lý tổng ngân sách namespace; LimitRange quản lý giới hạn/default cho từng container hoặc Pod. Hai cơ chế bổ sung nhau.

## 11. NetworkPolicy và Secret policy trong môi trường nhiều team

Namespace và RBAC không tự ngăn Pod team A gửi traffic tới Pod team B. Nếu CNI hỗ trợ NetworkPolicy, nên xây dựng default-deny rồi chỉ mở luồng cần thiết.

Ví dụ chặn ingress và egress mặc định cho Pod trong namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: team-orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Sau đó tạo rule cho DNS, ingress từ gateway hoặc giao tiếp giữa các service cần thiết. NetworkPolicy có tính additive: traffic được cho phép nếu ít nhất một policy chọn Pod cho phép luồng đó. Một policy allow rộng có thể làm mất hiệu lực mong muốn của default-deny.

Secret cần được giới hạn theo namespace và danh tính:

- Không cho team đọc Secret của namespace khác.
- Chỉ mount Secret vào container cần sử dụng.
- Tránh đưa secret vào environment/log hoặc image.
- Tắt automount ServiceAccount token nếu workload không cần Kubernetes API.
- Dùng external secret manager nếu tổ chức có nền tảng phù hợp.
- Mã hóa Secret at rest trong control plane theo cấu hình cluster và giới hạn quyền quản trị etcd.
- Audit thao tác đọc Secret và quyền impersonation.

Admission có thể yêu cầu label phân loại dữ liệu hoặc cấm một số cách mount, nhưng quyền đọc Secret thực tế vẫn phụ thuộc RBAC và cơ chế secret distribution.

## 12. Kiểm tra image và nguồn cung phần mềm

Một workload hợp lệ về securityContext vẫn có thể không an toàn nếu image đến từ nguồn không đáng tin. Chính sách tiếp nhận nên xác định:

- Registry nào được phép.
- Repository nào được phê duyệt cho production.
- Có bắt buộc digest pinning hay không.
- Quy trình scan lỗ hổng và ngưỡng CVE.
- Cách xác minh chữ ký image và provenance.
- Cách quản lý imagePullSecrets và credential.
- Quy trình xử lý image bị thu hồi hoặc phát hiện compromise.

Không nên chỉ kiểm tra chuỗi prefix registry nếu quy tắc cần bảo đảm chữ ký, digest hoặc provenance. Prefix validation chỉ kiểm soát nơi khai báo image; nó không chứng minh image đã được scan hoặc do builder đáng tin tạo ra.

Với policy nâng cao, admission webhook/policy engine có thể xác minh chữ ký và attestation trước khi Pod được chấp nhận. Cần thiết kế cache và timeout để việc xác minh không làm API server phụ thuộc vào một dịch vụ ngoài có latency cao.

## 13. Mutation, defaulting và validation cần có thứ tự rõ

Một policy đa nhóm thường có một số bước:

1. Xác định namespace/team từ metadata đã được platform quản lý.
2. Bổ sung default có thể dự đoán như label hoặc resource defaults.
3. Kiểm tra image, securityContext, resource declarations và service account.
4. Kiểm tra namespace quota, Pod Security và các admission rule tích hợp.
5. Chấp nhận hoặc từ chối request.
6. Ghi nhận audit/metrics để team và platform theo dõi.

Không nên dùng mutation để che giấu vi phạm nghiêm trọng. Ví dụ, tự động sửa privileged: true thành false có thể làm workload hỏng hoặc khiến team không nhận ra cấu hình nguy hiểm. Với các trường bảo mật quan trọng, validation rõ ràng và thông báo lỗi thường phù hợp hơn.

Khi nhiều policy engine cùng chạy, cần lập bản đồ policy owner và thứ tự. Tránh hai webhook cùng sửa image hoặc securityContext theo cách xung đột.

## 14. Dry-run, warn và audit trước khi enforce

Policy mới có thể ảnh hưởng workload đang chạy trong production. Nên đánh giá tác động trước khi bật từ chối.

Quy trình an toàn:

- Tạo policy trong môi trường dev/staging.
- Dùng dry-run nếu webhook/policy hỗ trợ và khai báo side effects phù hợp.
- Dùng PSA warn/audit hoặc VAP validationActions Warn/Audit trong giai đoạn quan sát.
- Thu thập vi phạm theo namespace/team/workload.
- Gửi thông tin cho owner và xác định thời gian khắc phục.
- Chạy thử các manifest đại diện: Deployment, StatefulSet, Job, CronJob, DaemonSet và Pod trực tiếp.
- Chuyển sang Deny/Enforce theo từng nhóm namespace.
- Theo dõi denied request, webhook error/latency và lỗi reconcile sau khi bật enforce.

Dry-run không có nghĩa mọi loại webhook đều có thể chạy an toàn. Webhook phải khai báo side effects phù hợp và hỗ trợ dry-run; nếu không, API server có thể từ chối dry-run request.

Audit giúp nhìn thấy vi phạm nhưng không nhất thiết tự sửa workload hiện có. Khi policy mới được bật, các Pod đang chạy thường không tự bị xóa hoặc tái kiểm tra chỉ vì policy thay đổi. Cần rollout hoặc quy trình remediation riêng nếu muốn đưa workload hiện hữu về trạng thái tuân thủ.

## 15. Quản lý exception mà không tạo lỗ hổng lâu dài

Có những workload cần ngoại lệ hợp lệ: CNI/CSI agent, device plugin, monitoring agent hoặc ứng dụng legacy chưa thể chuyển ngay sang non-root.

Mỗi exception cần có:

- Owner chịu trách nhiệm.
- Lý do kỹ thuật và chức năng không thể đáp ứng bằng cấu hình chuẩn.
- Resource và namespace cụ thể được áp dụng.
- Phạm vi quyền cần mở.
- Biện pháp bù trừ như node pool riêng, network restriction, image pinning và audit.
- Người phê duyệt.
- Thời hạn hết hiệu lực hoặc ngày review.
- Kế hoạch loại bỏ ngoại lệ.

Không dùng label chung như skip-policy=true nếu bất kỳ team nào cũng có thể tự gắn. Nếu policy cần exception selector, quyền đặt label phải thuộc platform/security team và cần audit.

Với webhook, tránh bỏ qua toàn bộ namespace chỉ vì một workload cần ngoại lệ. Dùng selector hẹp theo namespace, service account hoặc workload identity nếu cơ chế hỗ trợ, đồng thời xác minh không có đường tạo object khác để vượt qua policy.

## 16. Theo dõi hiệu quả của admission policy

Một chính sách tốt cần quan sát được:

| Chỉ số | Ý nghĩa |
|---|---|
| Admission request latency | Thời gian policy làm tăng vào request API |
| Webhook timeout/error | Tính sẵn sàng của admission dependency |
| Denied request count | Số request bị từ chối theo policy |
| Warning/audit violation count | Mức độ workload chưa tuân thủ |
| Violation theo team/namespace | Nhóm cần hỗ trợ remediation |
| Quota utilization | Mức dùng ngân sách của namespace |
| Pod creation failure | Tác động của policy tới controller reconciliation |
| Exception count/age | Ngoại lệ còn hiệu lực và thời gian tồn tại |

Cần phân biệt request bị từ chối do policy với lỗi schema, quota, RBAC hoặc scheduler. Pod Pending do thiếu node capacity không phải admission denial; Pod bị admission từ chối có thể không được tạo object Pod để scheduler nhìn thấy.

Thông báo lỗi nên chứa tên policy, field vi phạm và hướng dẫn khắc phục. Không đưa secret, token hoặc dữ liệu nhạy cảm vào admission response.

## 17. Quy trình xử lý khi workload bị từ chối

Khi Deployment không có Pod Ready, không nên chỉ nhìn trạng thái Deployment. Hãy lần theo object và event:

1. Xem Deployment/StatefulSet/Job có được API server chấp nhận không.
2. Xem ReplicaSet hoặc controller event để biết Pod create request có bị từ chối không.
3. Đọc message admission để xác định policy name, field và rule.
4. Kiểm tra namespace labels và policy binding đang chọn namespace đó.
5. Kiểm tra Pod Security warning/denial, VAP, webhook và ResourceQuota.
6. Sửa manifest hoặc xin exception theo quy trình nếu nhu cầu là hợp lệ.
7. Apply lại và xác nhận Pod được tạo.
8. Kiểm tra scheduler, kubelet và readiness sau admission; admission pass không có nghĩa Pod chắc chắn chạy thành công.

Các lệnh hỗ trợ:

```bash
# Xem workload và ReplicaSet
kubectl get deployment,replicaset -n team-orders

# Xem Pod và trạng thái
kubectl get pods -n team-orders -o wide

# Xem event gần đây
kubectl get events -n team-orders --sort-by=.lastTimestamp

# Xem chi tiết Deployment
kubectl describe deployment orders-api -n team-orders

# Kiểm tra quota và LimitRange
kubectl describe resourcequota -n team-orders
kubectl get limitrange -n team-orders -o yaml

# Kiểm tra label namespace
kubectl get namespace team-orders --show-labels

# Xem admission policy và binding nếu API hỗ trợ
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings
```

Lệnh kubectl get validatingadmissionpolicies chỉ hoạt động khi API server hỗ trợ resource tương ứng. Nếu không có, kiểm tra phiên bản và tính năng admission mà cluster cung cấp; không giả định mọi cluster đều bật cùng policy engine.

## 18. Tình huống thực hành: team triển khai Pod privileged

Team analytics triển khai một Deployment trong namespace team-analytics. Container yêu cầu privileged: true, dùng image từ registry công cộng và không khai báo CPU/memory requests. Namespace đã áp dụng PSA Restricted, ResourceQuota và policy chỉ cho phép registry nội bộ.

Kết quả dự kiến:

1. Pod request bị Pod Security Admission từ chối do vi phạm Restricted.
2. Policy registry có thể từ chối image không nằm trong registry cho phép.
3. ResourceQuota có thể từ chối nếu request không khai báo hoặc không đáp ứng quota hiện hành.
4. Deployment object có thể vẫn tồn tại, nhưng ReplicaSet không tạo được Pod thành công.
5. Controller tiếp tục reconcile và ghi event thể hiện lỗi tạo Pod.

Cách xử lý:

1. Xác định ứng dụng có thật sự cần quyền privileged không.
2. Nếu chỉ cần đọc dữ liệu hoặc ghi file tạm, sửa image và securityContext theo least privilege.
3. Chuyển image sang registry được phê duyệt, pin digest nếu policy yêu cầu.
4. Khai báo requests/limits dựa trên đo đạc workload.
5. Nếu có yêu cầu đặc biệt thực sự cần quyền host, gửi exception có owner, lý do, node scope và thời hạn.
6. Apply lại và xác nhận admission pass, Pod được schedule và readiness đạt.

Không cấp exception chỉ để bỏ qua thông báo admission. Phải chứng minh chức năng cần quyền đó và xác định biện pháp bù trừ.

## 19. Checklist thiết kế chính sách đa nhóm

Trước khi áp dụng policy vào production, xác nhận:

- Namespace được tạo và quản lý bởi platform workflow.
- Team owner, environment và cost-center labels có chuẩn chung.
- RBAC chỉ cho team quản lý tài nguyên trong namespace được giao.
- Team không có quyền tự sửa PSA labels, admission policy hoặc binding.
- PSA profile phù hợp với loại workload.
- Registry/image/signature policy có thông báo lỗi rõ ràng.
- ResourceQuota và LimitRange có ngân sách hợp lý.
- NetworkPolicy có default-deny và allow rules theo luồng thực tế.
- ServiceAccount và Secret access được giới hạn.
- Host access, privileged và capabilities được kiểm soát.
- Mutating webhook có tính idempotent và không thêm quyền ngoài dự kiến.
- Validating policy có test cho request hợp lệ và request vi phạm.
- Webhook có timeout, TLS, replicas, monitoring và failurePolicy được chọn có chủ đích.
- Policy được triển khai qua warn/audit trước khi bật deny/enforce.
- Exception có owner, approval, scope và expiry.
- Có runbook xử lý Pod bị từ chối và cách rollback policy.

## 20. Nguyên tắc vận hành

- Quản lý baseline tập trung và cho team tự phục vụ trong phạm vi namespace.
- Áp dụng policy ở đúng resource và đúng giai đoạn admission.
- Dùng mutation cho default an toàn, validation cho điều kiện bắt buộc.
- Kết hợp PSA, VAP/webhook, RBAC, quota, LimitRange và NetworkPolicy.
- Kiểm tra Pod được controller tạo ra, không chỉ Deployment template.
- Dùng warn/audit và dry-run trước khi bật deny/enforce.
- Không để team tự sửa policy hoặc tự cấp ngoại lệ cho chính mình.
- Giữ webhook đơn giản, nhanh, sẵn sàng và có failure policy rõ ràng.
- Theo dõi denied requests, webhook latency, quota usage và policy violations.
- Cung cấp message có thể hành động để team tự sửa manifest.
- Định kỳ loại bỏ exception hết hạn và policy không còn cần thiết.

## 21. Tự kiểm tra

1. Admission control nằm ở đâu trong request lifecycle của Kubernetes?
2. Vì sao Deployment có thể được tạo thành công nhưng Pod không được tạo?
3. Mutating admission và validating admission khác nhau ở điểm nào?
4. Vì sao mutation cần idempotent?
5. Pod Security Standards có những profile nào? PSA có những chế độ nào?
6. VAP/CEL phù hợp với loại quy tắc nào?
7. Vì sao policy image registry nên kiểm tra cả init container?
8. RBAC và admission giải quyết hai câu hỏi nào khác nhau?
9. ResourceQuota khác LimitRange như thế nào?
10. Vì sao namespace không tự là ranh giới bảo mật hoàn chỉnh?
11. failurePolicy Fail và Ignore ảnh hưởng thế nào tới availability và enforcement?
12. Vì sao nên bắt đầu bằng warn/audit trước khi enforce?
13. Khi nào cần admission webhook hoặc policy engine thay vì chỉ dùng VAP?
14. Exception policy cần những thông tin và giới hạn nào?
15. Admission pass có đảm bảo Pod chạy và Ready không?

**Gợi ý trả lời:**

1. Admission diễn ra sau authentication/authorization và trước khi object được lưu vào API server.
2. Deployment là object riêng; controller gửi request tạo Pod sau đó. Pod request lại qua admission và có thể bị từ chối.
3. Mutating webhook có thể sửa object; validating webhook/policy chỉ kiểm tra và chấp nhận hoặc từ chối.
4. Một object có thể qua nhiều vòng mutation hoặc được gửi lại. Mutation không idempotent có thể tạo patch lặp, xung đột hoặc kết quả khó dự đoán.
5. PSS gồm Privileged, Baseline và Restricted. PSA có enforce, audit và warn.
6. VAP/CEL phù hợp với validation dựa trên nội dung object như label, image registry, securityContext và resource fields.
7. Init container cũng chạy trong Pod và có thể tải/chạy image riêng; nếu không kiểm tra, nó trở thành đường đi vòng qua image policy.
8. RBAC xác định ai được gửi request; admission xác định object được gửi có đáp ứng quy tắc hay không.
9. ResourceQuota giới hạn tổng tài nguyên/object trong namespace; LimitRange đặt default và min/max cho từng container hoặc Pod.
10. Namespace không tự giới hạn network, node access, secret exposure hoặc quyền cluster-wide; cần thêm RBAC, NetworkPolicy và runtime policy.
11. Fail từ chối request khi webhook lỗi, tăng độ chặt nhưng có thể làm API workflow bị gián đoạn. Ignore cho request tiếp tục trong một số lỗi webhook, tăng availability nhưng có thể bỏ qua policy.
12. Warn/audit giúp phát hiện workload vi phạm và sửa trước khi chính sách bắt đầu chặn deploy.
13. Khi cần xác minh chữ ký/provenance, dữ liệu ngoài object, logic phức tạp hoặc mutation đặc thù.
14. Cần owner, lý do, phạm vi tài nguyên/namespace, quyền mở, biện pháp bù trừ, người phê duyệt và thời hạn.
15. Không. Admission chỉ chấp nhận object. Scheduler còn phải tìm node phù hợp, kubelet/runtime phải khởi động container và readiness probe phải đạt.
