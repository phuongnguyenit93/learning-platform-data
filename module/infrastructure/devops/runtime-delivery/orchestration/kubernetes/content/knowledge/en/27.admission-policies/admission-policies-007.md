# Triển khai chính sách Admission từ chế độ quan sát tới chặn thay đổi trong Kubernetes

## Mục tiêu học tập

Một chính sách admission hợp lý trên giấy vẫn có thể trở thành **sự cố triển khai** nếu được bật chế độ chặn ngay trên cluster đang phục vụ người dùng. Chẳng hạn, một yêu cầu bắt buộc mọi Pod chạy non-root có thể ngăn ReplicaSet tạo Pod sau khi Deployment rollout, hoặc khiến CronJob thất bại ở lần chạy tiếp theo. Trong khi đó, những Pod đã tồn tại có thể vẫn Running, che đi sự cố cho tới khi cần mở rộng hay khôi phục.

Bài học thuộc chương **Admission và chính sách** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, với mục tiêu hiểu cơ chế điều phối Kubernetes từ Pod, Deployment, Service, networking, storage, scheduling, RBAC đến autoscaling; triển khai, cập nhật, giám sát và khắc phục sự cố workload theo trạng thái mong muốn và nguyên tắc vận hành an toàn.

**Đề bài trọng tâm:** biến một yêu cầu quản trị thành chính sách có thể đo lường, cho chạy ở **chế độ quan sát trước**, sửa vi phạm hợp lệ, thử trên nhóm nhỏ, rồi **kích hoạt chặn thay đổi có kiểm soát**, đi kèm phương án rollback. Không đồng nhất “đã cài policy” với “policy đã đúng hoặc đang bảo vệ”.

Sau bài này, bạn có thể:

1. Mô tả luồng authentication → authorization → mutation → validation/admission và vị trí policy có hiệu lực.
2. Phân biệt **audit, warn, dry-run và deny/enforce** ở Pod Security Admission (PSA), ValidatingAdmissionPolicy (VAP) dùng CEL, admission webhook và các policy engines.
3. Thiết kế một policy với **đối tượng, thao tác API, phạm vi namespace, ngoại lệ và người sở hữu** được định nghĩa chính xác.
4. Lập một lộ trình **inventory → observe → remediate → canary → enforce → monitor**, kèm điều kiện go/no-go và phương án dừng khẩn cấp.
5. Hiểu `ValidatingAdmissionPolicy` và `ValidatingAdmissionPolicyBinding`: `validations`, `matchConstraints`, `matchResources`, `validationActions`, `failurePolicy`.
6. Phân biệt lỗi logic rule, lỗi không liên lạc được webhook, lỗi RBAC và lỗi ứng dụng sau khi Pod đã được admission chấp nhận.
7. Thực hành trên namespace lab: thử PSA ở mức warn/audit trước khi enforce; và, nếu có quyền platform, minh họa chuyển VAP từ `Warn/Audit` sang `Deny/Audit` với ConfigMap.
8. Đo ảnh hưởng lên Deployment, Job/CronJob, HPA, API latency và khả năng khôi phục thay vì chỉ xem kết quả một lệnh `kubectl apply`.

## 1. Admission là bước kiểm soát nào?

### 1.1. Đặt admission vào chuỗi xử lý Kubernetes API

~~~mermaid
flowchart LR
    A["kubectl / Operator / Controller"]
    B["Authentication<br/>Xác định danh tính"]
    C["Authorization<br/>RBAC và authorizer"]
    D["Mutating admission<br/>default/patch"]
    E["Validating admission<br/>kiểm tra policy"]
    F["Persist object<br/>trạng thái mong muốn"]
    G["Controller / Scheduler / Kubelet<br/>thực thi reconcile"]
    A --> B --> C --> D --> E --> F --> G
~~~

Đây là **sơ đồ khái niệm**, không biểu diễn mọi chi tiết thứ tự của API server và từng loại admission plugin. Ý nghĩa:

- **Authentication** xác định người gửi request hoặc ServiceAccount.
- **Authorization** quyết định identity có được gọi verb/resource/namespace đó không.
- **Mutating admission** có thể điều chỉnh object theo quy tắc (ví dụ thêm sidecar hoặc default fields).
- **Validating admission** xem trạng thái đề xuất có thỏa điều kiện quản trị không.
- Khi request được chấp nhận và ghi vào API storage, **controller** mới tiếp tục reconcile để tạo Pod, mount volume hoặc schedule workload.

Một admission policy **không** phải controller tự đổi tất cả object đã tồn tại. Nó thường được đánh giá khi **request API phù hợp** đi qua, ví dụ CREATE/UPDATE Pod hoặc ConfigMap; hành vi đối với DELETE/CONNECT phụ thuộc rules và khả năng của loại policy.

### 1.2. Quyền API và tính hợp lệ là hai câu hỏi riêng

Ví dụ:

~~~text
User có RBAC "create pods" trong namespace A
  └─ Authorization: allow
       └─ Admission policy yêu cầu runAsNonRoot
            ├─ PodSpec đạt: object có thể được chấp nhận
            └─ PodSpec vi phạm: request bị deny khi enforce
~~~

Do đó, `kubectl auth can-i create pods -n A` trả `yes` **không** chứng minh Pod sẽ được admission chấp nhận; và một lỗi `Forbidden` không mặc nhiên do RBAC. Phải đọc message từ API server hoặc Events của controller.

### 1.3. Những mục tiêu thường được thực thi ở admission

| Mục tiêu chính sách | Đối tượng cần xét | Rủi ro nếu enforce thiếu kiểm thử |
|---|---|---|
| Pod không chạy privileged/hostPath | PodSpec và mọi container slots | Node agents hoặc init containers không tạo lại được. |
| Image phải từ registry được duyệt | Pods/templates sau mutation | Rollout/Job bị từ chối do image phụ trợ hoặc sidecar. |
| Bắt buộc labels/annotations theo ownership | ConfigMap, Deployment, Pod, CRD | Controller không tạo được object vì không mang label đúng. |
| Giới hạn số replicas | Deployment/StatefulSet UPDATE | HPA hoặc quy trình scale/rollout bị chặn. |
| Chặn LoadBalancer ngoài môi trường được phép | Service CREATE/UPDATE | Ingress/Gateway phụ thuộc Service không triển khai được. |
| Bắt buộc requests/limits | Containers và init containers | Quota/Resource policies xung đột với chart hiện tại. |
| Cấm dùng `:latest` hoặc yêu cầu image digest | Pod CREATE/UPDATE | Image tag trong sidecar/Job chưa được cập nhật. |
| Hạn chế PVC/StorageClass | PVC/Pod volume refs | Stateful workload không khởi động sau failover. |

**Chọn policy theo rủi ro thật**, không gom tất cả vào một rule duy nhất. Mỗi rule cần thông báo lỗi dễ hiểu, người sở hữu, test suite và quy trình xử lý vi phạm.

## 2. Các cơ chế hỗ trợ quan sát và chặn

### 2.1. Tổng quan

| Cơ chế | Định nghĩa policy | Quan sát trước khi chặn | Chế độ chặn | Giới hạn đáng lưu ý |
|---|---|---|---|---|
| **Pod Security Admission (PSA)** | Các mức Pod Security Standards theo namespace | `warn`/`audit` labels | `enforce` label | Chỉ các mức PSS, không viết điều kiện bất kỳ; chính sách ở cấp namespace. |
| **ValidatingAdmissionPolicy (CEL)** | `ValidatingAdmissionPolicy` + `ValidatingAdmissionPolicyBinding` | `validationActions: [Warn, Audit]` | `[Deny, Audit]` hoặc `[Deny]` | Phụ thuộc API/version; không tự mutation, scope phải thiết kế đúng. |
| **Validating admission webhook** | Service/webhook và admission configuration | Webhook **do đội triển khai xây chế độ quan sát**, hoặc công cụ bên trên hỗ trợ Audit | Trả `allowed: false` khi rule vi phạm | Timeout, TLS, availability, mạng control plane; `failurePolicy` chỉ quyết định lỗi gọi webhook. |
| **Kyverno** (nếu cài) | Policy CRDs theo version của Kyverno | Audit/background reporting tùy loại policy/version | Enforce theo policy/version | Phụ thuộc controller, webhook/CRD và cơ chế exception cụ thể. |
| **OPA Gatekeeper** (nếu cài) | ConstraintTemplate + Constraint | `dryrun`/audit theo version | `deny` theo constraint | Có inventory/constraint scope và lifecycle riêng, phải kiểm tra version. |

Không mặc định cluster đã cài Kyverno, Gatekeeper hoặc custom admission webhooks. Có thể dùng PSA hoặc VAP **mà không cài thêm một policy engine** nếu tính năng Kubernetes đang dùng đáp ứng mục tiêu.

### 2.2. “Quan sát” có thể là nhiều dạng tín hiệu khác nhau

| Tín hiệu | Nguồn | Điều nó chứng minh | Điều nó **không** chứng minh |
|---|---|---|---|
| **HTTP Warning** | PSA `warn` hoặc VAP `Warn` | Một request được đánh giá và có vi phạm | Không có nghĩa request bị chặn hoặc cảnh báo đã được lưu tập trung. |
| **Audit annotation** | PSA `audit` hoặc VAP `Audit` | Hệ thống có thể ghi nhận vi phạm vào audit event | Không bảo đảm người vận hành đọc được nếu audit pipeline không bật/lưu. |
| **Policy report** | Policy engine có reporting | Snapshot/đánh giá policy trong phạm vi controller quản lý | Không thay kết quả kiểm tra API request thật ở admission. |
| **Server-side dry-run** | `kubectl apply --dry-run=server` | Request mẫu được kiểm tra bởi API server và những admission handlers tương thích dry-run | Không bảo đảm image pull/runtime/Pod readiness sau create. |
| **Deny error** | PSA enforce/VAP Deny/validating webhook | Một request cụ thể đã bị từ chối | Không chứng minh tài nguyên đang chạy trước đó đã được sửa hoặc xóa. |
| **Events/Status** | ReplicaSet/Job/Controller | Controller không tạo/cập nhật được resource như mong muốn | Không thay audit nguyên nhân ban đầu hoặc chứng minh lỗi do một rule duy nhất. |

Trong lộ trình rollout, “đã bật Audit” **không đủ**: phải chứng minh có người nhìn thấy, phân loại và xử lý được báo cáo; không để vi phạm ngập trong log vô hạn.

### 2.3. Audit/Warn không phải kiểm thử của mọi trạng thái tồn tại

Một policy được bật chế độ quan sát **không tự quét lại mọi object đang lưu** với cùng semantics của một request CREATE/UPDATE, trừ khi policy engine có cơ chế background scan riêng. Vì vậy:

- Kiểm kê workloads và template (Deployment/StatefulSet/CronJob/Operator), không chỉ Pods hiện tại.
- Tạo request **đại diện** trong staging hoặc dùng server dry-run đúng quyền và API version.
- Đo những thao tác hiếm gặp: scale-out, failover, CronJob định kỳ, certificate rotation, upgrade.
- Nếu policy kiểm tra chỉ `CREATE` mà không kiểm tra `UPDATE`, object cũ sửa sau đó có thể không bị đánh giá như dự kiến.

### 2.4. Admission policies không đồng nghĩa sự an toàn hoàn chỉnh

Một Pod qua Restricted hay một ConfigMap có label `owner` vẫn có thể chứa dữ liệu nhạy cảm, image có lỗ hổng, ServiceAccount RBAC quá rộng hoặc egress không được giới hạn. Admission là một phần **defense in depth** bên cạnh RBAC, NetworkPolicy, image provenance, Secret management, node hardening, backups và runtime monitoring.

## 3. Quy trình triển khai theo từng giai đoạn

### 3.1. Lộ trình sáu bước

~~~mermaid
flowchart LR
    A["1. Inventory<br/>phạm vi và owner"]
    B["2. Observe<br/>warn/audit"]
    C["3. Remediate<br/>sửa vi phạm"]
    D["4. Canary<br/>nhóm nhỏ"]
    E["5. Enforce<br/>deny có gate"]
    F["6. Monitor<br/>SLO và rollback"]
    A --> B --> C --> D --> E --> F
~~~

| Giai đoạn | Thực hiện | Bằng chứng phải có trước khi qua cổng |
|---|---|---|
| **Inventory** | Liệt kê loại API, namespaces, owners, controllers, các đối tượng hiện hữu và ngoại lệ | Có danh sách tài nguyên/flow ảnh hưởng và chủ chịu trách nhiệm. |
| **Observe** | Bật Warn/Audit hoặc dryrun; chưa Deny | Có dashboard/log mẫu, số request được kiểm tra, false positives và vi phạm được phân loại. |
| **Remediate** | Sửa image, manifest, labels, webhook/policy logic; lập exceptions có thời hạn | Các workload hợp lệ vượt policy, các thao tác nguy hiểm dự định bị chặn. |
| **Canary** | Đặt Deny ở namespace/test tenant được phê duyệt, theo đúng selectors | Deployment/Job/HPA và các thao tác API nhạy cảm hoạt động, rollback diễn tập được. |
| **Enforce** | Mở rộng theo namespace/nhóm sau approval | Không tăng lỗi API, FailedCreate, rollout duration hoặc SLO vượt ngưỡng. |
| **Monitor** | Theo dõi policy denials, audit, latency, exceptions, drift | Có alert, runbook và chu kỳ review/version nâng policy. |

Với các chính sách có **mức độ rủi ro cao** (image signature, workload security, quyền Secret, hệ thống storage), có thể cần rollout nhiều vòng giữa các giai đoạn, không phải một cửa sổ đổi nhãn rồi hoàn tất.

### 3.2. Định nghĩa chính sách bằng hợp đồng kiểm thử

Trước khi viết CEL/YAML, ghi:

~~~text
Policy ID: require-owner-label
Objective: mọi ConfigMap do nhóm lab quản lý có label owner=team-lab
Resource: core/v1 configmaps
Operations: CREATE, UPDATE
Namespace scope: chỉ namespace lab có label policy-lab.example.com/selected=true
Expected valid: ConfigMap owner=team-lab
Expected invalid: owner missing/wrong
Excluded: resources khác, DELETE, namespace không được chọn
Rollout: Warn+Audit -> Deny+Audit
Owner: platform-policy team
Observation: admission warnings/audit events + dashboard
Rollback: Binding đổi về Warn+Audit hoặc vô hiệu hóa phạm vi được duyệt
Acceptance: không chặn request hợp lệ; request vi phạm bị chặn trong canary
~~~

Tại production, phải bổ sung tiêu chí SLO, số lượng affected namespaces, change ticket, on-call và thời gian review ngoại lệ. Không sao chép một policy rộng hơn những use cases đã được kiểm thử.

### 3.3. Kiểm soát nguồn dữ liệu quan sát

Một policy có thể thấy ít vi phạm vì:

- Hầu hết workloads chưa được rollout trong cửa sổ đo.
- Controller tạo Pod bằng một đường khác với request được simulate.
- Request bị RBAC/admission khác từ chối **trước** khi rule cần đo có cơ hội kiểm tra.
- Namespace/object selector không match do label sai.
- Audit pipeline không lưu annotations hoặc dashboard lọc mất warning.
- Webhook không khả dụng và đang `failurePolicy: Ignore`.
- Một nhóm identity/namespace nằm trong exemption/ngoại lệ.

Vì vậy “0 violations trong 24 giờ” **không mặc nhiên** nghĩa là 100% workload tương thích. Cần đo **coverage** (bao nhiêu request/object/phân đoạn đã được kiểm tra), không chỉ số violation.

## 4. Thiết kế phạm vi, ngoại lệ và rủi ro rollout

### 4.1. Ghi rõ ai, tài nguyên nào và thao tác nào

| Chiều phạm vi | Câu hỏi cần xác minh |
|---|---|
| API group/version/kind | Rule áp cho `pods`, `deployments.apps` hay CRD nào? |
| Operation | `CREATE`, `UPDATE`, `DELETE`, `CONNECT` có cần bị kiểm tra? |
| Scope | Namespaced hay Cluster-scoped? Có các namespace hệ thống phải loại trừ? |
| Namespace selector | Label nằm trên **Namespace**, có thể bị ai sửa? |
| Object selector | Label nằm trên resource; resource có thể **né policy bằng cách bỏ label** không? |
| User/Group/ServiceAccount | Có cần ngoại lệ runtime identity, controller hay pipeline? |
| Admission order | Có mutating webhook thêm label/sidecar **trước** validation không? |
| Failure behavior | Rule false, CEL error, webhook timeout và backend down được xử lý khác nhau thế nào? |
| Existing objects | Rule có được kiểm tra khi update? Có background scan không? |
| Controllers | HPA, ReplicaSet, Job, CronJob và Operator sẽ tạo/update object theo cách nào? |

Một policy chọn bằng `objectSelector` trên label do user tự khai báo có thể **bị lách bằng cách không đặt label đó**. Nếu mục tiêu “mọi ConfigMap trong namespace phải có owner”, scope nên dựa trên **namespaceSelector** được platform quản lý và kiểm tra nhãn của chính object trong biểu thức validation.

### 4.2. Ngoại lệ cần nhỏ, có owner và hạn dùng

Không dùng:

~~~text
except namespace "*"
except user "system:serviceaccounts"
skip all DELETE/UPDATE without investigation
~~~

Chỉ vì muốn ít cảnh báo. Nếu có workload hạ tầng không thể tuân thủ, hãy ghi danh tính/namespace/resource cụ thể, lý do kỹ thuật, điều kiện và **ngày review**. Namespace system không phải mặc nhiên đáng tin; một admission policy sai phạm vi có thể chặn chính controllers đang phục hồi cluster.

### 4.3. Phân biệt policy violation và hỏng hạ tầng policy

**Policy violation:** đánh giá đúng, ví dụ `owner != team-lab`; theo ý định thì `Deny` nên từ chối request.

**Policy evaluation/call error:** CEL thiếu field không được xử lý, policy cấu hình sai, webhook timeout, TLS lỗi hoặc service unreachable. Tùy `failurePolicy` và validationActions, lỗi có thể được bỏ qua, cảnh báo hoặc làm request bị từ chối.

Đây là hai loại tín hiệu phải báo cáo riêng: không tính một webhook outage là “ứng dụng vi phạm policy”, và không gọi một request bị explicit deny là “webhook fail-open”.

## 5. ValidatingAdmissionPolicy (CEL): giữ nguyên rule, đổi hành động từng giai đoạn

### 5.1. Khi nào nên cân nhắc VAP?

`ValidatingAdmissionPolicy` là một cơ chế admission built-in sử dụng **Common Expression Language (CEL)** để kiểm tra object mà không yêu cầu triển khai một webhook HTTP service riêng. API `admissionregistration.k8s.io/v1` đã ổn định trong các phiên bản Kubernetes hỗ trợ VAP (GA từ Kubernetes v1.30); vẫn cần **xác minh API và admission controller** trên cluster thực tế.

VAP thường thích hợp với các rule tương đối rõ ràng dựa trên thông tin có trong admission request, ví dụ:

- ConfigMap/Deployment phải có nhãn owner.
- Số replica của Deployment không vượt giới hạn được phê duyệt.
- Một vài trường của Pod spec không được sử dụng trong phạm vi nhất định.
- Các giá trị trong object/oldObject tuân một ràng buộc có thể diễn đạt bằng CEL.

Với policy cần gọi external service, truy vấn dữ liệu động hoặc có mutation phức tạp, phải đánh giá giải pháp phù hợp; đừng ép mọi quy tắc nghiệp vụ vào một biểu thức CEL dài và khó audit.

### 5.2. Tách policy definition và binding

~~~mermaid
flowchart LR
    P["ValidatingAdmissionPolicy<br/>matchConstraints + CEL rule"]
    B["ValidatingAdmissionPolicyBinding<br/>scope + validationActions"]
    N["Namespace lab được chọn"]
    Obj["ConfigMap CREATE/UPDATE"]
    R["Warn/Audit hoặc Deny/Audit"]
    P --> B
    B --> N
    N --> Obj
    B --> R
~~~

**`ValidatingAdmissionPolicy`** định nghĩa rule và tập request mà nó có thể xét. **`ValidatingAdmissionPolicyBinding`** chọn policy đó, có thể **thu hẹp phạm vi** thông qua `matchResources` và quyết định cách xử lý khi validation fail qua `validationActions`.

Mỗi policy và binding đều là **cluster-scoped resources**. Một policy chỉ ảnh hưởng namespace lab khi **rules và binding selectors** được thiết kế/kiểm thử đúng; điều này **không** đồng nghĩa nó là một tài nguyên namespaced cho phép ai cũng tạo được.

### 5.3. Ví dụ policy kiểm tra nhãn owner của ConfigMap

**Ví dụ sau chỉ dành cho cluster thử nghiệm và người có quyền quản lý admission policy cluster-scoped**. Không tự áp policy trong production để học lệnh.

Lưu thành `policy.yaml`:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: require-owner-label.admission-lab.example.com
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
    - expression: >-
        has(object.metadata.labels) &&
        'owner' in object.metadata.labels &&
        object.metadata.labels['owner'] == 'team-lab'
      message: "ConfigMap phải có metadata.labels.owner=team-lab"
~~~

Phân tích theo từng phần:

| Trường | Vai trò |
|---|---|
| `metadata.name` | Tên policy **cluster-scoped**, cố tình dùng domain riêng cho lab. |
| `failurePolicy: Fail` | Đánh giá CEL/policy lỗi có thể được xử lý như failure khi binding action cho phép; **không tự biến Warn thành Deny**. |
| `matchConstraints.resourceRules` | Chỉ xét core/v1 `configmaps` trong các request `CREATE`/`UPDATE` và scope `Namespaced`. |
| `validations[].expression` | Trả boolean, kiểm tra label tồn tại và bằng `team-lab`. |
| `validations[].message` | Thông báo cho người tạo object biết cách sửa. |

Biểu thức dùng toán tử `&&` để không truy cập map labels khi field đó vắng mặt. Khi ConfigMap không có label owner hoặc mang giá trị khác, validation trả `false`.

**Không nhầm với việc xét Deployment/Pod template:** policy này match **ConfigMap object trực tiếp**. Nó không kiểm tra Pod, không kiểm tra toàn bộ Kubernetes resource và không thực hiện quét các ConfigMap đang lưu trữ.

### 5.4. Binding quan sát: `Warn` và `Audit`

Lưu thành `binding-observe.yaml`:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: require-owner-label-lab-binding
spec:
  policyName: require-owner-label.admission-lab.example.com
  validationActions:
    - Warn
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        policy-lab.example.com/selected: "true"
~~~

Chỉ những request ConfigMap phù hợp `matchConstraints` **và** đối tượng namespaced nằm trong namespace có nhãn `policy-lab.example.com/selected=true` mới thuộc phạm vi của binding. Vì vậy việc bật nhãn cho namespace khác là **một thay đổi phạm vi bảo vệ** cần được review.

Ý nghĩa hành động:

- `Warn`: một validation fail được báo cho client như cảnh báo; tự nó không chặn request.
- `Audit`: đưa thông tin validation fail vào audit event để hệ thống audit có thể thu thập.
- Không có `Deny` ở giai đoạn này, để những request noncompliant **có thể tiếp tục**, đồng thời quan sát tần suất và lý do.

**Cảnh báo:** nếu một admission component khác đã chặn request (RBAC, PSA, webhook hoặc policy engine khác), việc VAP đang Warn/Audit không đảm bảo request được chấp nhận.

### 5.5. Binding chặn: `Deny` và `Audit`

Sau khi đã thử và có phép duyệt, dùng cùng `policyName` và giữ nguyên selectors, nhưng đổi hành động:

Lưu thành `binding-enforce.yaml`:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: require-owner-label-lab-binding
spec:
  policyName: require-owner-label.admission-lab.example.com
  validationActions:
    - Deny
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        policy-lab.example.com/selected: "true"
~~~

Kết quả mong đợi:

- ConfigMap có `owner: team-lab`: vượt validation, vẫn phải qua những admission/authorization khác.
- ConfigMap thiếu hoặc sai owner: request `CREATE`/`UPDATE` **bị từ chối** trong namespace match.
- ConfigMap ở namespace không match label: không nhận grant/chặn từ **binding này** (có thể có policy khác).
- `DELETE`: không thuộc `operations` của policy ví dụ; không bị rule này chặn.

Không dùng `validationActions: [Deny, Warn]`: Kubernetes không cho kết hợp `Deny` và `Warn` trong **cùng binding**, vì sẽ trùng thông điệp lỗi trong response và warning headers. `Deny + Audit` là cấu hình hợp lệ và hữu ích để tiếp tục ghi lại vi phạm khi enforce.

### 5.6. `failurePolicy` không phải `validationActions`

Đây là điểm dễ gây lỗi nhất khi rollout:

| Tình huống | `validationActions: [Warn, Audit]` | `validationActions: [Deny, Audit]` |
|---|---|---|
| CEL đánh giá đúng, kết quả `true` | Không báo vi phạm; các lớp khác vẫn xử lý | Không chặn; các lớp khác vẫn xử lý |
| CEL đánh giá đúng, kết quả `false` | Phát cảnh báo/audit; không chặn từ VAP này | **Từ chối request**, có audit nếu pipeline hỗ trợ |
| CEL/config gặp lỗi và `failurePolicy: Fail` | Xử lý lỗi theo Warn/Audit | **Có thể từ chối** theo Deny/Audit |
| CEL/config gặp lỗi và `failurePolicy: Ignore` | Bỏ qua lỗi của VAP này | Bỏ qua lỗi của VAP này, **không** có nghĩa bỏ qua validation false |

`failurePolicy: Fail` **không làm mọi request bị từ chối khi binding chỉ là Warn/Audit**. Nó quyết định lỗi đánh giá có được đưa vào cơ chế validation actions hay không; chính `Deny` mới là hành động chặn khi rule fail.

Ngược lại, `failurePolicy: Ignore` **không biến** một validation trả `false` thành pass. Nó liên quan các **lỗi** (parse/type/runtime/misconfiguration), không phải kết quả bool false hợp lệ.

Khi chuyển sang Deny, một lỗi CEL ít gặp, rule tham chiếu field không tồn tại hoặc cấu hình parameters sai có thể dẫn đến từ chối request nếu chọn Fail. Vì vậy cần test cả **đường lỗi rule**, không chỉ một object sai label.

### 5.7. Các lựa chọn về parameters và nhiều binding

VAP có thể dùng `paramKind` và binding `paramRef` để cấu hình ngưỡng theo môi trường, như max replicas theo tier. Đây là cách linh hoạt hơn hardcode nhiều CEL expressions nhưng tăng các trường hợp lỗi: resource parameter vắng mặt, namespace tham chiếu sai, authorization hoặc cấu hình không tương thích.

Với lab đầu tiên, **không dùng parameters** để tránh pha trộn lỗi tham chiếu với logic validation. Khi dùng ở production:

- Định nghĩa owner của parameter CRD/object và policy thay đổi giá trị.
- Kiểm tra `parameterNotFoundAction`, behavior khi thiếu tham số, quyền đọc và scope.
- Nếu có **nhiều bindings** cùng match một request, hiểu rằng nhiều lần evaluation có thể cùng áp dụng. Một binding Deny có thể chặn request dù binding khác chỉ Warn/Audit.
- Không tạo một binding mới để “bật Deny” mà quên binding cũ, nếu cần một chuyển đổi có thể audit rõ ràng; đảm bảo inventory các bindings cùng policy.

### 5.8. CEL có giới hạn, và vấn đề sau mutation

Một expression truy cập `object` là trạng thái object tại lúc admission evaluation được thực hiện. Mutating admission trước đó có thể thay đổi labels hoặc bổ sung fields, nên:

- Kiểm tra **manifest gốc** và **object thực được admission xét** sau mutation theo những công cụ/tín hiệu có sẵn.
- Với webhook inject labels, cần quyết định policy kiểm tra trạng thái cuối hay yêu cầu người dùng khai báo nguồn.
- Không viết CEL phụ thuộc một field có thể absent mà không xét `has()`/điều kiện hợp lý.
- Test CREATE/UPDATE khi field được set, unset, mang type khác, hoặc resource version cũ.
- Tránh biểu thức dài và tốn tính toán; CEL có giới hạn chi phí/độ phức tạp để bảo vệ API server.

**VAP là validating policy, không sửa object**. Nếu muốn tự động thêm labels trước khi validate, đó là bài toán mutation với một cơ chế được hỗ trợ riêng, không phải tác dụng của `validationActions`.

## 6. Pod Security Admission: quan sát Restricted trước khi bật enforce

### 6.1. Một cơ chế khác, cùng tư duy rollout

Pod Security Admission (PSA) dùng **Pod Security Standards** ở các mức `privileged`, `baseline`, `restricted`, được cấu hình theo namespace. PSA không yêu cầu người vận hành viết CEL cho từng trường Pod; nó kiểm tra theo bộ chuẩn của Kubernetes.

Ví dụ cấu hình:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: admission-rollout-lab
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: latest
~~~

Ở trạng thái này:

- Các Pod không đạt **Baseline** thuộc diện kiểm tra sẽ bị từ chối bởi `enforce=baseline`.
- Pod đạt Baseline nhưng vi phạm **Restricted** vẫn có thể được chấp nhận, kèm warning/audit vì `warn/audit=restricted`.
- Không có kết luận từ labels rằng pod image đáng tin, RBAC an toàn, egress giới hạn hoặc volume có đúng permissions.

Khi workload đã được sửa và thử nghiệm, nâng `enforce=restricted` theo change control. Nên xem xét **pin `*-version` vào Kubernetes minor được hỗ trợ** thay vì để `latest` trên production, bởi rule set có thể thay đổi khi nâng phiên bản API server.

### 6.2. Khác biệt về phạm vi so với VAP

| Nội dung | PSA namespace labels | VAP Binding namespaceSelector |
|---|---|---|
| Ai viết rule? | Kubernetes công bố Pod Security Standards | Platform team viết CEL expression. |
| Đối tượng chính | Pod security fields theo PSS | Resource/request do VAP match, có thể là ConfigMap/Deployment/CRD. |
| Cách bật quan sát | `warn` và `audit` | `validationActions: [Warn, Audit]` |
| Cách bật chặn | `enforce` level | `validationActions: [Deny, Audit]` |
| Đơn vị policy | Namespace và cấu hình PSA API server | Policy + Binding cluster-scoped, selectors/matchConstraints |
| Rủi ro thay đổi phạm vi | Đổi labels namespace hoặc exemptions | Đổi policy, binding selectors hoặc thêm bindings |

Không bê `pod-security.kubernetes.io/enforce` sang ConfigMap để áp rule owner label: PSA không làm việc đó. Không bê `validationActions: [Deny]` vào Namespace labels: đó là trường VAP Binding.

### 6.3. Đổi nhãn có thể cảnh báo về Pod hiện hữu, nhưng không evict

Khi chỉnh `enforce`/version labels, PSA có thể đánh giá các Pod đang có và trả warning tương ứng cho người thực hiện thay đổi namespace. Tuy vậy **đổi nhãn không tự động xóa Pod cũ** chỉ vì nó không hợp PSS mới.

Rủi ro xuất hiện khi:

- Deployment rollout và ReplicaSet cần tạo Pod.
- HPA tăng replicas khi traffic dâng.
- CronJob chạy sau thời gian dài chưa chạy.
- Node mất kết nối, Pod được scheduler/controller tạo lại.
- Operator reconcile và sinh Pod/Job với init container chưa tương thích.

Đó là lý do pilot phải bao gồm **tạo Pod mới từ template controller**, không chỉ đọc trạng thái các Pods đang Running.

### 6.4. Không dùng chế độ warn làm lá chắn bảo mật

`warn=restricted` **không từ chối** Pod vi phạm Restricted nếu `enforce` vẫn là Baseline hoặc Privileged, trừ khi một admission layer khác từ chối. Một namespace có warn/audit tốt nhưng không bao giờ remediate/enforce sẽ còn **policy debt**; cần deadlines, owner và tiêu chí nâng chế độ.

Nếu có exception cho node agents, tách namespace/security domain; không giảm toàn bộ namespace ứng dụng về `enforce=privileged` chỉ để duy trì một Pod đặc thù.

## 7. Admission webhooks và policy engines: lưu ý khi đi từ audit tới deny

### 7.1. Webhook có hai loại thất bại rất khác nhau

Một validating admission webhook nhận AdmissionReview từ API server và trả response. Có hai tình huống:

1. **Webhook hoạt động đúng và trả `allowed: false`.** Đây là **explicit policy denial**. `failurePolicy: Ignore` không biến denial này thành allow.
2. **Webhook không trả được response hợp lệ**: timeout, TLS/network failure, lỗi server, response malformed. `failurePolicy: Ignore` hoặc `Fail` quyết định API server có tiếp tục request hay từ chối khi **lỗi gọi webhook**.

~~~mermaid
flowchart TD
    A["API request match webhook"]
    B{"Webhook trả lời<br/>hợp lệ?"}
    C{"AdmissionReview<br/>allowed?"}
    D["Request bị deny<br/>theo policy"]
    E["Request tiếp tục các bước<br/>admission còn lại"]
    F{"failurePolicy?"}
    G["Ignore: tiếp tục<br/>fail-open với lỗi gọi"]
    H["Fail: từ chối<br/>fail-closed với lỗi gọi"]
    A --> B
    B -->|"Có"| C
    C -->|"false"| D
    C -->|"true"| E
    B -->|"Không"| F
    F -->|"Ignore"| G
    F -->|"Fail"| H
~~~

**Đừng khuyên đổi `failurePolicy: Fail` thành `Ignore` để biến một validating webhook đang chặn vì rule false thành “audit mode”.** Nó chỉ khiến lỗi gọi webhook fail-open, trong khi explicit deny vẫn có hiệu lực. Một webhook tự xây muốn chạy shadow/audit phải được thiết kế để **report vi phạm nhưng trả allow** trong giai đoạn quan sát, hoặc sử dụng policy engine có chế độ dry-run chính thức.

### 7.2. Cấu hình minh họa webhook: không phải toàn bộ policy

~~~yaml
# CHỈ LÀ TRÍCH ĐOẠN của ValidatingWebhookConfiguration,
# không triển khai riêng vào cluster chỉ để học.
webhooks:
  - name: validate.example.com
    failurePolicy: Fail
    timeoutSeconds: 3
    admissionReviewVersions: ["v1"]
    sideEffects: None
    matchPolicy: Equivalent
~~~

Giải thích:

- `failurePolicy`: lỗi gọi webhook được fail-open hay fail-closed; **không** chọn audit hay deny cho rule trả false.
- `timeoutSeconds`: thời hạn đợi callout, quá dài có thể làm tăng latency của API khi service lỗi; quá ngắn có thể tăng lỗi timeout.
- `sideEffects: None`: webhook cam kết không có side effects, cho phép dry-run tương thích; một số webhook có `NoneOnDryRun` cần bảo đảm không gây tác dụng phụ trong dry-run.
- `matchPolicy`, `rules`, `namespaceSelector`, `objectSelector` và `matchConditions` quyết định request nào gọi webhook. Không có các trường quan trọng này thì snippet **không phải manifest hợp lệ đầy đủ**.

Webhook phải phục vụ qua TLS hợp lệ, có khả năng HA, connectivity từ API server và giới hạn latency/timeouts; không được coi là một bộ lọc stateless vô hại khi áp cho nhiều request Kubernetes.

### 7.3. Mutating webhook phải được thiết kế idempotent

Mutating admission có thể thêm defaults/labels/sidecar. Một mutating webhook có thể được gọi lại trong những tình huống nhất định, nên logic không được liên tục thêm trùng container, biến đổi dữ liệu lặp lại hoặc gây side effect ngoài cluster.

Ví dụ lỗi thiết kế:

~~~text
Request lần 1: thêm init container "policy-helper"
Reinvoke: lại thêm một "policy-helper" nữa
Kết quả: duplicate names hoặc spec không hợp lệ
~~~

Một validating policy sau mutation là cách kiểm tra trạng thái cuối nếu cần. Không dùng một webhook mutation không ổn định để “sửa” mọi vi phạm trong production; phải có test create/update/dry-run/reinvocation.

### 7.4. Kiến trúc fail-open và fail-closed theo mức độ rủi ro

| Lựa chọn | Lợi ích | Đánh đổi |
|---|---|---|
| Validating webhook `failurePolicy: Fail` | Không cho request đi qua khi webhook lỗi | Webhook outage có thể chặn cả workload hợp lệ, tăng incident blast radius. |
| Validating webhook `failurePolicy: Ignore` | Bảo vệ availability API khi webhook tạm hỏng | Những request vi phạm có thể đi qua nếu webhook không đánh giá được. |
| Mutating webhook fail-open + validation độc lập | Mutation lỗi có thể bỏ qua, validation kiểm tra trạng thái cuối | Cần rule validation thực sự chặn object không phù hợp. |
| VAP CEL cho rule đơn giản | Không cần network call tới webhook service riêng | CEL giới hạn phạm vi dữ liệu/logic; policy lỗi có thể ảnh hưởng API nếu Deny + Fail. |
| PSA warn/audit trước enforce | Thử mức PSS theo namespace mà không cần custom engine | Không đáp ứng mọi policy tùy biến của tổ chức. |

Không có một `failurePolicy` đúng cho mọi webhook. Security owner phải chọn theo **mức độ đe dọa nếu bỏ lọt request** và **rủi ro chặn những request khôi phục cluster**.

### 7.5. Kyverno/Gatekeeper: phải kiểm tra API version thực

Một số tổ chức triển khai policy engine thay vì VAP hoặc bên cạnh VAP:

- **Kyverno** có những chính sách kiểm tra/mutation/generation/verification, report và các chế độ audit/enforce tùy loại policy và phiên bản. Tên field chính xác có thể thay đổi theo policy CRD/version.
- **OPA Gatekeeper** dùng `ConstraintTemplate` và `Constraint`, có thể cấu hình mode kiểu `dryrun` hoặc `deny` cùng các khả năng reporting theo phiên bản; hệ thống audit kiểm tra object hiện hữu không nhất thiết đồng nhất với request-time enforcement.

Khi triển khai:

1. Ghi rõ **tool version, CRD kind và schema**.
2. Xác định rule nào được đánh giá **trong admission** và rule nào chỉ được report qua background scan.
3. Thử exceptions, namespace selectors và các operations đúng.
4. Đo availability/latency của webhook/controller.
5. Chuyển mode theo tính năng **thực sự có trong phiên bản đang cài**, không sao chép field cũ từ blog.

**Không dùng nhiều policy engines để cùng chặn một lỗi mà không có thiết kế ownership**: request có thể bị từ chối ở lớp bất kỳ và người vận hành khó xác định nguyên nhân. Nếu phải phối hợp, định nghĩa thứ tự ưu tiên và cách ghi vết rõ ràng.

## 8. Chuẩn bị quan sát trước khi kích hoạt chặn

### 8.1. Bốn loại số liệu không thể bỏ qua

| Nhóm metric | Ví dụ cần đo | Mục đích |
|---|---|---|
| **Coverage** | Request match policy / request thuộc scope; namespaces/tier đã thử | Chứng minh quan sát bao trùm đúng đối tượng. |
| **Violations** | Số violation theo policy, verb, resource, namespace, owner và reason | Xác định ai cần remediation, tránh dùng số tổng không có bối cảnh. |
| **False positives** | Request đúng nghiệp vụ nhưng CEL/webhook đánh giá sai | Tránh bật deny phá chức năng hợp lệ. |
| **Impact** | API latency, 4xx/5xx, webhook timeout, ReplicaSet `FailedCreate`, Job failures, Ready replicas, SLO | Định lượng blast radius và quyết định rollback. |

Một biểu đồ “policy denied 0” có thể trông rất đẹp khi policy **không match request nào**. Luôn có **positive test** và **negative test** để chứng minh matching hoạt động.

### 8.2. Dữ liệu audit có ràng buộc bảo mật

Đối với VAP dùng `Audit`, API server có thể đưa một annotation với thông tin validation failures vào audit event, ví dụ key:

~~~text
validation.policy.admission.k8s.io/validation_failure
~~~

Đối với PSA `audit`, audit pipeline cũng có metadata chỉ ra policy violation theo định dạng hệ thống. Không mặc định cả hai dùng cùng một key hoặc cùng cách hiển thị.

**Audit annotation không đồng nghĩa audit event đã được lưu vào nơi bạn truy vấn được.** Cần kiểm tra audit policy, sink, retention, parser và quyền truy cập. Audit logs có thể chứa metadata nhạy cảm như user, namespace, resource names; chỉ truy xuất theo RBAC/chính sách dữ liệu của tổ chức.

### 8.3. Tín hiệu từ API server và controllers

Nếu cluster có observability được phép, xem:

- Số lượng admission rejects phân theo webhook/policy/reason.
- Latency/timeout của admission webhook, phần trăm requests bị fail-open nếu được export.
- API server request count và latency theo verb/resource.
- Controller Events `FailedCreate`, `FailedUpdate` và rollout status.
- HPA desiredReplicas so với Deployment readyReplicas khi scale-out.
- Job/CronJob creations bị từ chối vào lịch chạy.
- GitOps drift khi một policy chặn controller reconcile.

Một metric chính thức có thể hữu ích là `apiserver_admission_webhook_rejection_count` cho webhook rejections; có trường phân loại lỗi gọi webhook so với explicit deny tùy bộ metrics của Kubernetes. Tên metric/labels có thể thay theo phiên bản, nên **không suy đoán dashboards từ ví dụ**.

### 8.4. Quy tắc không báo động quá mức

Đừng chỉ tạo một alert cho “Warning > 0”. Nên phân nhóm:

- **Security violation thật**: yêu cầu không tuân chuẩn, có rủi ro cần remediation.
- **Rule logic bug**: request hợp lệ bị gắn sai do expression hoặc schema.
- **Exemption intended**: một namespace có policy riêng được phê duyệt.
- **Operational error**: webhook unavailable, timeout, TLS, config drift.
- **Test traffic**: request của pipeline kiểm chứng đã định danh.

Quan sát theo giai đoạn giúp xác định **tỷ lệ vi phạm thuộc nhóm nào** trước khi chọn enforcement.

### 8.5. Gate chuyển từ Warn sang Deny

Ví dụ bảng quyết định được thống nhất **trước** khi thử:

| Tiêu chí | Trạng thái yêu cầu |
|---|---|
| Phạm vi | List of namespaces/resources/operations đã kiểm kê, không match nhầm hệ thống. |
| Coverage | Mọi request flow quan trọng có test CREATE/UPDATE/rollback. |
| False positives | Không còn false positives chưa xử lý trong các request hợp lệ được kiểm thử. |
| Remediation | Các vi phạm thật có owner hoặc exception được phê duyệt, có thời hạn. |
| Observability | Audit/Warn có thể truy vấn, tỷ lệ rejection/latency được cảnh báo. |
| Safety | Có lệnh rollback **đã test trên canary**, quyền thao tác và on-call rõ. |
| Reliability | Không ảnh hưởng SLO, rollout, HPA scale, Job schedules trong staging/canary. |
| Security | Không mở quyền RBAC, exception hoặc namespace selectors rộng để làm “đẹp” dashboard. |

Không dùng một ngưỡng số vi phạm cố định như “dưới 10 thì bật Deny” cho mọi policy. Ví dụ một request bị từ chối sai là tạo Pod hệ thống có thể nghiêm trọng hơn hàng trăm cảnh báo thiếu label không liên quan production.

## 9. Thực hành A: quan sát trước khi enforce với Pod Security Admission

### 9.1. Mục đích và điều kiện

Đây là phần lab phù hợp với cluster Kubernetes có **PSA bật sẵn**, không yêu cầu học viên tạo ValidatingAdmissionPolicy cluster-scoped. Học viên phải được phép tạo/quản lý một namespace thử nghiệm riêng.

Ta sẽ:

1. Tạo namespace `admission-rollout-lab`.
2. Áp `enforce=baseline`, `warn=restricted`, `audit=restricted` chỉ trên namespace đó.
3. Dùng **server-side dry-run** để kiểm tra một Pod root (thường phù hợp Baseline nhưng không đạt Restricted).
4. Chuyển `enforce=restricted` chỉ trong lab, rồi thử request đó một lần nữa để thấy khác biệt.
5. Kiểm chứng một Pod Restricted-compatible bằng server-side dry-run, sau đó tùy quyền và nhu cầu mới tạo Pod thực.

**Không thực hiện trên production/shared namespace.** Lệnh lab chỉ ảnh hưởng namespace do bạn sở hữu; nếu không có quyền tạo/sửa namespace, nhờ platform cấp môi trường cô lập thay vì tự xin `cluster-admin`.

### Bước 1 — Xác minh context và RBAC trước khi chạy

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Chỉ khi context trỏ tới cluster thử nghiệm đã được phép:

~~~bash
kubectl create namespace admission-rollout-lab
kubectl auth can-i update namespaces
kubectl auth can-i create pods -n admission-rollout-lab
kubectl get namespace admission-rollout-lab --show-labels
~~~

Hạn chế chạy `kubectl label` nếu namespace đã tồn tại trước lab hoặc thuộc người khác. Nếu cluster có policy bắt buộc khác, không tự gỡ policy đó để hoàn thành bài.

### Bước 2 — Gắn mức quan sát Restricted

~~~bash
kubectl label namespace admission-rollout-lab \
  pod-security.kubernetes.io/enforce=baseline \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/warn-version=latest \
  pod-security.kubernetes.io/audit=restricted \
  pod-security.kubernetes.io/audit-version=latest \
  --overwrite

kubectl get namespace admission-rollout-lab --show-labels
~~~

Trong **lab**, `latest` giúp dùng PSS theo phiên bản hiện tại của API server. Với production, cần cân nhắc pin một **Kubernetes minor được hỗ trợ** và test trước cluster upgrade để tránh rule set thay đổi không lường trước.

### Bước 3 — Pod chỉ hợp Baseline để quan sát

Lưu thành `baseline-only.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: baseline-only-sample
  namespace: admission-rollout-lab
spec:
  restartPolicy: Never
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "echo example"]
      securityContext:
        runAsUser: 0
~~~

**Chỉ server-side dry-run, không tạo Pod root này:**

~~~bash
kubectl apply --dry-run=server -f baseline-only.yaml
~~~

Trong một cluster PSA hoạt động bình thường và không có webhook khác chặn:

- Baseline không cấm một container chỉ vì `runAsUser: 0`.
- `warn=restricted` có thể gửi cảnh báo do Pod thiếu `runAsNonRoot`, `allowPrivilegeEscalation: false`, `seccompProfile`, `capabilities.drop: ALL` và `runAsUser: 0`.
- `audit=restricted` có thể thêm thông tin violation vào audit event nếu audit pipeline được cấu hình.

Nếu server dry-run bị từ chối, hãy đọc **reason chính xác**: có thể là một webhook khác, Pod Security Restricted đã enforce từ cấu hình khác, image policy hoặc RBAC. Không tự thay nhãn namespace ngoài phạm vi để ép lệnh chạy.

### Bước 4 — Bật Restricted enforce trên namespace lab

~~~bash
kubectl label namespace admission-rollout-lab \
  pod-security.kubernetes.io/enforce=restricted \
  --overwrite

kubectl get namespace admission-rollout-lab --show-labels
kubectl apply --dry-run=server -f baseline-only.yaml
~~~

Kỳ vọng request dry-run **bị từ chối** vì Pod vi phạm Restricted. Đây là minh họa rõ nhất cho thay đổi từ **cảnh báo** sang **chặn**, không phải do image thay đổi.

**Không** dùng `--dry-run=client` để kiểm tra admission. Client dry-run không đi qua những policy tại API server, nên không chứng minh policy đã bật đúng.

### Bước 5 — Manifest đạt Restricted

Lưu thành `restricted-sample.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: restricted-sample
  namespace: admission-rollout-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "id; echo accepted"]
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
~~~

Kiểm tra trước:

~~~bash
kubectl apply --dry-run=server -f restricted-sample.yaml
~~~

Nếu được phép chạy Pod demo trong cluster lab:

~~~bash
kubectl apply -f restricted-sample.yaml
kubectl -n admission-rollout-lab get pod restricted-sample
kubectl -n admission-rollout-lab logs pod/restricted-sample
~~~

Pod có thể sớm chuyển `Succeeded` vì command kết thúc; đây là hành vi đúng cho `restartPolicy: Never`. Nếu Pod không chạy, xem `describe pod` để phân biệt lỗi image pull, node scheduling, security profile/runtime với admission.

### Bước 6 — Dọn lab và diễn giải kết quả

~~~bash
kubectl config current-context
kubectl -n admission-rollout-lab get pods
kubectl get namespace admission-rollout-lab --show-labels
~~~

Chỉ nếu namespace **do bạn tự tạo riêng** và không có tài nguyên/dữ liệu của người khác:

~~~bash
kubectl delete namespace admission-rollout-lab
~~~

Nếu namespace được cấp chung, **không xóa namespace hoặc hạ nhãn PSA**: chỉ dọn đúng resource lab được phê duyệt và nhờ owner khôi phục cấu hình policy.

| Phép thử | Kết quả kỳ vọng |
|---|---|
| Baseline enforce + Restricted warn: Pod root dry-run | Request có thể được chấp nhận với warning Restricted. |
| Restricted enforce: cùng Pod root dry-run | Bị PSA từ chối, không tạo Pod. |
| Restricted enforce: Pod non-root đúng securityContext | Server dry-run có thể được chấp nhận; chạy thật còn phụ thuộc node/image. |
| Audit | Vi phạm có thể xuất hiện trong audit event nếu backend bật; không phải một Pod hay ConfigMap mới. |

Mục tiêu lab A chỉ là **chứng minh sự khác biệt giữa modes và kiểm tra tác động**. Nó không chứng minh cluster hoàn toàn an toàn khi chỉ bật Restricted.

## 10. Thực hành B: VAP chuyển Warn/Audit sang Deny/Audit có giới hạn

### 10.1. Điều kiện đặc biệt: VAP/Binding là cluster-scoped

Lab B cần **quyền quản trị admission resources cấp cluster**. Vì vậy chỉ thực hiện khi platform owner đã duyệt trên **cluster sandbox riêng**, có change window và kiểm chứng API hỗ trợ `admissionregistration.k8s.io/v1`:

~~~bash
kubectl config current-context
kubectl version
kubectl api-resources --api-group=admissionregistration.k8s.io
kubectl auth can-i create validatingadmissionpolicies.admissionregistration.k8s.io
kubectl auth can-i create validatingadmissionpolicybindings.admissionregistration.k8s.io
~~~

Nếu `can-i` trả `no`: **dừng tại đây**, vẫn có thể học ý nghĩa của manifest và thử lab PSA ở mục 9. Không tạo ClusterRoleBinding, không xin quyền `cluster-admin` chỉ để xem rule hoạt động, không chạy apply trên cluster chung.

### Bước 1 — Chuẩn bị namespace và nhãn scope

Trên cluster sandbox được phép:

~~~bash
kubectl create namespace admission-vap-lab
kubectl label namespace admission-vap-lab \
  policy-lab.example.com/selected=true
kubectl get namespace admission-vap-lab --show-labels
~~~

Binding của bài chỉ match **namespace có label `policy-lab.example.com/selected=true`**. Trước khi triển khai, platform owner phải kiểm tra **không có namespace khác** đang mang label này. Không tái sử dụng label selector quá chung trong production.

### Bước 2 — Xác nhận hai file policy và binding quan sát

Sử dụng **chính xác** manifest `policy.yaml` ở mục 5.3 và `binding-observe.yaml` ở mục 5.4. Không thay rule expression, namespace selector hoặc resourceRules trong lúc so sánh mode.

~~~bash
kubectl apply --dry-run=server -f policy.yaml
kubectl diff -f policy.yaml
~~~

**Lưu ý:** một binding tham chiếu policy chưa tồn tại có thể chưa kiểm chứng được toàn bộ behavior. Do đó cần xác nhận policy schema và quyền trước, sau đó **apply policy trước**, rồi mới dry-run/diff/apply Binding. Mỗi bước đều chỉ ở cluster sandbox được duyệt.

Chỉ khi đã review và đúng cluster sandbox:

~~~bash
kubectl apply -f policy.yaml
kubectl apply --dry-run=server -f binding-observe.yaml
kubectl diff -f binding-observe.yaml
kubectl apply -f binding-observe.yaml
kubectl get validatingadmissionpolicy \
  require-owner-label.admission-lab.example.com -o yaml
kubectl get validatingadmissionpolicybinding \
  require-owner-label-lab-binding -o yaml
~~~

`kubectl diff` trả exit code 1 khi có khác biệt là thường gặp; phân biệt với API validation error. Không chờ một vài giây rồi vội kết luận failure nếu policy/binding chưa reconcile; quan sát API output và thử một request cụ thể.

### Bước 3 — Hai ConfigMaps làm positive/negative test

Lưu thành `cm-no-owner.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: no-owner
  namespace: admission-vap-lab
data:
  demo: "missing owner label"
~~~

Lưu thành `cm-owned.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: owned
  namespace: admission-vap-lab
  labels:
    owner: team-lab
data:
  demo: "valid owner"
~~~

Các file chỉ chứa dữ liệu giả; không ghi credential/Secret vào ConfigMap. Cả hai đều có scope namespace đúng; sự khác biệt duy nhất phục vụ policy là label owner.

### Bước 4 — Quan sát ở chế độ Warn/Audit

~~~bash
kubectl apply --dry-run=server -f cm-no-owner.yaml
kubectl apply --dry-run=server -f cm-owned.yaml
~~~

Kết quả kỳ vọng nếu VAP được cài, binding match và không có admission layer khác chặn:

- `cm-no-owner.yaml`: server dry-run có **warning**, nhưng request không bị Deny từ VAP này.
- `cm-owned.yaml`: không có warning của policy đó.
- `Audit` có thể tạo annotation trong audit event cho request vi phạm nếu audit pipeline có ghi; không mặc định có audit entry khi chỉ dùng client dry-run.
- **Không có ConfigMap nào được tạo trong API storage**, vì cả hai request dùng server dry-run.

Nếu không thấy warning, kiểm tra namespace label, resource match, policy/binding status, selector và có đang dùng đúng cluster không; **không nâng Deny** khi chưa chứng minh rule được thực thi.

### Bước 5 — Chỉ khi gate đạt, chuyển binding sang Deny/Audit

Trước khi đổi, owner phải xác minh bảng gate tại mục 8.5 và phạm vi đúng namespace sandbox. Lưu manifest `binding-enforce.yaml` ở mục 5.5.

~~~bash
kubectl diff -f binding-enforce.yaml
kubectl apply --dry-run=server -f binding-enforce.yaml
kubectl apply -f binding-enforce.yaml

kubectl get validatingadmissionpolicybinding \
  require-owner-label-lab-binding -o yaml
~~~

Đọc lại `spec.validationActions`: mong đợi `Deny` và `Audit`; không được có `Warn` cùng `Deny`.

**Chỉ dry-run các ConfigMaps để xác minh:**

~~~bash
kubectl apply --dry-run=server -f cm-no-owner.yaml
kubectl apply --dry-run=server -f cm-owned.yaml
~~~

Kỳ vọng:

- ConfigMap thiếu owner **bị VAP Deny từ chối**.
- ConfigMap đúng label owner **qua VAP**, nhưng request vẫn chịu các authorization/admission khác.
- Không có ConfigMap nào được tạo vì dùng dry-run.

### Bước 6 — Kiểm tra negative scope

Để chứng minh rule không chặn mọi ConfigMap toàn cluster, tạo một namespace thử nghiệm **không mang label chọn policy**, sau khi được duyệt, và kiểm tra một ConfigMap thiếu owner bằng server dry-run. Có thể tránh tạo namespace mới bằng cách dùng một namespace sandbox khác **do platform cung cấp** và không có policy khác ảnh hưởng.

**Không được chọn namespace production làm negative test chỉ vì nó không có label**. Việc dry-run không sửa tài nguyên nhưng vẫn có thể kích hoạt logging/webhooks và chứa metadata cần bảo vệ; chỉ dùng tài nguyên sandbox.

Nếu outside-scope request cũng bị từ chối, kiểm tra các policy/bindings khác và RBAC trước khi kết luận VAP selector sai.

### Bước 7 — Rollback mode rồi dọn dẹp

Để dừng chặn trong sandbox:

~~~bash
# Sau xác nhận context và approval của owner
kubectl apply -f binding-observe.yaml
kubectl get validatingadmissionpolicybinding \
  require-owner-label-lab-binding -o yaml
~~~

Quan sát lại `validationActions: [Warn, Audit]`. Với một VAP Binding, **đổi actions về Warn/Audit** là rollback hẹp thường rõ ràng hơn xóa cả policy khi đang có request; nhưng phải kiểm tra xem **binding khác** còn `Deny` không.

Nếu policy và binding là **tài nguyên riêng do lab tạo** và không có người khác tham chiếu, theo kế hoạch đã duyệt:

~~~bash
kubectl delete validatingadmissionpolicybinding \
  require-owner-label-lab-binding
kubectl delete validatingadmissionpolicy \
  require-owner-label.admission-lab.example.com
kubectl delete namespace admission-vap-lab
~~~

Đừng xóa admission policies cluster-scoped của hệ thống/tenant khác. Việc xóa một VAP hay Binding có thể bỏ một rào chắn bảo mật, nên chỉ được làm theo change control của owner; nếu đang dùng một namespace được cấp chung, không xóa namespace.

### 10.2. Bảng ghi kết quả thí nghiệm

| Test | Observe `[Warn,Audit]` | Enforce `[Deny,Audit]` |
|---|---|---|
| ConfigMap thiếu owner trong namespace match | Allowed (có thể warning) | **Denied** |
| ConfigMap có owner=team-lab trong namespace match | Allowed | Allowed |
| ConfigMap thiếu owner trong namespace ngoài scope | Policy này không match | Policy này không match |
| DELETE ConfigMap trong namespace match | Policy này không match DELETE | Policy này không match DELETE |
| CEL expression gặp lỗi với `failurePolicy: Fail` | Xử lý qua Warn/Audit | Có thể Deny do evaluation error |

Lab B cho thấy **không nhất thiết phải thay policy rule khi kích hoạt chặn**. Ta đổi **hành động của binding** sau khi scope/logic được chứng minh, dễ audit và rollback hơn việc sửa đồng thời expression, selectors và Deny.

## 11. Runbook: policy chặn nhầm hoặc làm gián đoạn API

### 11.1. Chẩn đoán theo tầng, không lập tức tắt toàn bộ admission

~~~mermaid
flowchart TD
    A["CREATE/UPDATE thất bại"]
    B{"Lỗi authentication<br/>hoặc RBAC?"}
    C["Kiểm tra identity, verb,<br/>resource, namespace"]
    D{"Thông báo policy deny<br/>hay webhook call error?"}
    E["Kiểm tra PSA/VAP/<br/>policy engine rule"]
    F["Kiểm tra TLS, timeout,<br/>service/endpoint, failurePolicy"]
    G{"Rule/selector đúng<br/>với request?"}
    H["Sửa scope/CEL/exception<br/>qua change review"]
    I["Đánh giá SLO, gate và<br/>rollback hẹp nếu cần"]
    A --> B
    B -->|"Có"| C
    B -->|"Không"| D
    D -->|"Deny"| E --> G
    D -->|"Lỗi gọi"| F --> I
    G -->|"Không"| H --> I
    G -->|"Có"| I
~~~

Thông tin cần ghi **ngay khi incident bắt đầu**:

- Timestamp, cluster/context, namespace, request verb/resource và actor ServiceAccount/User.
- Lỗi API **nguyên văn đã được loại dữ liệu nhạy cảm**.
- Policy name, binding name, matching selector, actions và source-of-truth revision.
- Các controllers/Deployments/Jobs bị ảnh hưởng, desired/ready replicas, API request error rate và SLO.
- Thời điểm thay `validationActions` hoặc `enforce`/policy version gần nhất.
- Quyền và quy trình rollback đã được owner phê duyệt.

### 11.2. Nhận diện các lỗi thường gặp

| Triệu chứng | Nguyên nhân có khả năng | Hướng điều tra |
|---|---|---|
| `User ... cannot create resource ...` | Authorization/RBAC | Kiểm tra identity, RoleBinding, verb/resource/namespace. |
| `violates PodSecurity "restricted"` | PSA `enforce` | Namespace PSS labels/version và PodSpec/containers. |
| `ValidatingAdmissionPolicy ... denied request` | VAP `Deny` đánh giá false hoặc evaluation error với `Fail` | Đọc policy expression, binding actions, scope và audit. |
| `admission webhook ... denied the request` | Webhook trả explicit deny | Xem webhook policy logic và request phù hợp. |
| `failed calling webhook`/`context deadline exceeded` | Webhook timeout/network/TLS/backing service | Xem service endpoints, cert, timeout, failurePolicy và API server metrics. |
| VAP Warn nhưng request vẫn bị 403 | RBAC, PSA enforce hoặc policy khác Deny | Xem toàn bộ admission chain; Warn không bảo đảm allow. |
| Không thấy warning khi test thiếu label | Selector không match, binding chưa cài, policy không hỗ trợ, client không hiển thị | Kiểm tra namespace label, policy/binding, API version và test cả positive/negative. |
| Policy chặn cả resource ở namespace khác | Namespace selector rộng, binding khác match, policy engine khác | Inventory toàn bộ bindings/constraints và namespace labels. |
| Chỉ UPDATE bị deny, CREATE qua | Rule version khác, oldObject logic, operations/filter | So CREATE/UPDATE, admission object state và CEL expression. |
| Một số Pod Running nhưng rollout thất bại | Controller tạo Pod mới bị admission deny | ReplicaSet `FailedCreate`, Pod template và policy rollout. |
| HPA desired tăng, ready replicas không tăng | Pod create bị deny hoặc scheduling/readiness lỗi | Deployment/ReplicaSet Events, metrics, SLO. |
| CronJob tạo Job nhưng không tạo được Pod | Admission chặn Pod template | Job Events và CronJob spec; test lịch trước khi enforce. |
| API latency tăng sau policy | Webhook chậm, timeout/retries, CEL đắt | API latency metrics, webhook duration, load/metrics pipeline. |
| Deny chỉ xảy ra khi parameter biến mất | VAP paramRef/parameterNotFoundAction hoặc CEL evaluation error | Kiểm tra binding paramRef và policy failurePolicy. |
| Request chạy sau khi webhook outage dù policy nghiêm | `failurePolicy: Ignore` với call error | Kiểm tra fail-open logs/metrics và risk exception. |
| Đổi `failurePolicy` nhưng explicit denial vẫn xảy ra | Webhook đã trả `allowed:false` | Phân biệt rule violation với lỗi gọi webhook. |
| GitOps apply liên tục thất bại | Policy mới không cho field do chart render | Xem manifest render, CI logs, policy reason; không tự nới selectors. |
| Đã rollback binding mà vẫn bị Deny | Binding khác, PSA enforce hoặc webhook còn chặn | Tìm từng policy/enforcement source; RBAC và admission kết hợp. |

### 11.3. Các lệnh quan sát không phá hoại

~~~bash
kubectl config current-context
kubectl version
kubectl -n TEN_NAMESPACE get deployments,replicasets,jobs,cronjobs
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
kubectl -n TEN_NAMESPACE describe deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE describe replicaset TEN_REPLICASET

# Nếu có quyền đọc Namespace:
kubectl get namespace TEN_NAMESPACE --show-labels
~~~

Với VAP, các lệnh cluster-scoped sau **chỉ dành cho người được cấp quyền**:

~~~bash
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings
kubectl get validatingadmissionpolicy TEN_POLICY -o yaml
kubectl get validatingadmissionpolicybinding TEN_BINDING -o yaml
~~~

Với webhook:

~~~bash
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get validatingwebhookconfiguration TEN_CONFIG -o yaml
~~~

Đọc `failurePolicy`, `timeoutSeconds`, `namespaceSelector`, `objectSelector`, `rules`, `matchConditions` và service/URL đúng theo phạm vi. Không tự in toàn bộ TLS Secret hay kubeconfig của webhook ra log/ticket.

### 11.4. Khi rollout controller bị chặn, quan sát owner resource

~~~bash
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE get replicasets -l app=TEN_APP
kubectl -n TEN_NAMESPACE describe replicaset TEN_RS
kubectl -n TEN_NAMESPACE rollout status \
  deployment/TEN_DEPLOYMENT --timeout=120s
~~~

Nếu Deployment tồn tại, nhưng Pod không được tạo do admission:

- Một lệnh `kubectl apply deployment.yaml` thành công có thể chỉ chứng minh Deployment object được nhận.
- ReplicaSet controller tạo Pod bằng một **request mới** và có thể bị PSA/VAP/webhook chặn.
- Những Pods cũ vẫn Running không đồng nghĩa việc tự hồi phục/rollout sau này còn hoạt động.
- Điều chỉnh HPA maxReplicas không giúp nếu mọi Pod mới bị từ chối bởi cùng một rule.

Giải pháp đúng là sửa Pod template/policy logic hoặc rollback một cách có kiểm soát **nguồn chặn cụ thể**, không force-delete Pods đang khỏe để “test lại”.

### 11.5. Kịch bản webhook mất kết nối

Giả sử một webhook được cài với `failurePolicy: Fail`, service backend bị mất endpoint trong lúc GitOps apply Deployment. API server có thể từ chối các request match và tăng latency vì phải đợi timeout.

Thứ tự ưu tiên:

1. Xác định có phải **call error** (timeout/TLS/unreachable) thay vì explicit rule violation.
2. Nếu có thể, **khôi phục webhook service, TLS, endpoints và replicas** mà không mở policy.
3. Kiểm tra match rules có vô tình bao gồm cả resources cần để khôi phục chính webhook không (bootstrap/deadlock risk).
4. Theo runbook platform, giảm phạm vi match hoặc dùng cơ chế bypass/rollback **đã được phê duyệt**, giới hạn thời gian và audit đầy đủ nếu availability bị ảnh hưởng nghiêm trọng.
5. Sau khôi phục, thử positive/negative cases, xác nhận enforcement đã quay lại.

Không chỉ đổi `failurePolicy: Ignore` vô thời hạn: sự cố availability có thể biến thành **lỗ hổng policy** mà không có tín hiệu khi webhook không còn hoạt động. Một cơ chế fail-open phải được lựa chọn dựa trên threat model và có giám sát.

### 11.6. Khi VAP CEL chặn object hợp lệ

Một biểu thức quá đơn giản:

~~~cel
object.metadata.labels['owner'] == 'team-lab'
~~~

có thể gây evaluation error khi `labels` không tồn tại. Quy tắc mẫu đã thêm kiểm tra `has(object.metadata.labels)` và membership `'owner' in object.metadata.labels` để đưa trường hợp thiếu label về kết quả **false có chủ đích**.

Khi một request hợp lệ bị Deny:

- Lưu request manifest đã loại Secrets và thông tin nhạy cảm.
- Reproduce bằng `--dry-run=server` trong sandbox với policy/Binding cùng version.
- Xác định request là CREATE hay UPDATE; nếu update, xét `oldObject` theo ngữ nghĩa CEL nếu policy có dùng.
- Kiểm tra object bị mutating webhooks thay đổi trước validation.
- Nếu policy có parameters, đối chiếu paramRef và existence/namespace.
- Rollback **Binding action** hoặc selector trong phạm vi được phê duyệt khi cần; không sửa cùng lúc expression và selectors làm mất khả năng giải thích nguyên nhân.

**Mục tiêu là biến một lỗi không dự kiến thành test case**, tránh lặp lại khi đổi từ Audit sang Deny ở những namespaces còn lại.

## 12. Canary, rollback và ownership trong hệ thống nhiều namespace

### 12.1. Canary đúng phải giới hạn cả policy và blast radius

Một canary tốt có:

- Namespace thử nghiệm/tenant có owner và dữ liệu giả hoặc có backup.
- Label/selector riêng do platform quản lý, không thể bị app team tự bật/tắt tùy ý.
- Chỉ những resourceKinds/verbs cần kiểm chứng.
- Mốc thời gian, on-call và CI change request rõ ràng.
- Có bằng chứng cả request **hợp lệ** và **vi phạm**.
- Có test controller recreate/rollout, không chỉ lệnh `kubectl apply --dry-run=server`.
- Có lệnh rollback với quyền thực tế đã được kiểm tra.

Nếu cluster nhiều tenant, nên tiến từng **nhóm namespace tương đồng về workload/risk**, không dựa vào thứ tự alphabet.

### 12.2. Một kế hoạch rollout theo cohorts

| Đợt | Đối tượng | Gate cần đạt |
|---|---|---|
| **0 — Sandbox** | Namespace test, chỉ data giả | Policy match đúng, false positives = 0 trong test suite, rollback chạy được. |
| **1 — Internal noncritical** | Một dịch vụ nội bộ chấp nhận thời gian gián đoạn nhỏ | Không có FailedCreate/FailedUpdate ngoài dự kiến, SLO ổn. |
| **2 — Stateless APIs** | Nhóm API cùng pattern chart/image | HPA scale-out, rollout và traffic đã thử, policy logs đủ. |
| **3 — Stateful/batch** | StatefulSets, Jobs/CronJobs có dữ liệu | Storage/migration, schedules và rollback dữ liệu được xác minh. |
| **4 — Broad enforce** | Những namespaces đã đủ chứng cứ | Monitor và exemption inventory đầy đủ, không còn vi phạm chưa được xử lý. |

**Không** áp công thức này cứng nhắc cho node agents hoặc CRD controllers. Những thành phần có ảnh hưởng cluster-wide có thể cần nhánh riêng và nhiều tầng phê duyệt.

### 12.3. Rollback mode khác rollback policy rule

Giả sử VAP Binding từ `[Warn, Audit]` chuyển thành `[Deny, Audit]` rồi gây false positive.

Ưu tiên, nếu đúng nguyên nhân và có quyền:

1. Giữ nguyên CEL expression để còn điều tra, đổi **validationActions về Warn/Audit** cho canary bị ảnh hưởng.
2. Nếu chỉ một namespace bị ảnh hưởng, thu hẹp đúng **selector cohort** theo change control thay vì nới rộng cho tất cả.
3. Kiểm tra những bindings khác vẫn Deny trên cùng request không.
4. Ghi lại thời gian bắt đầu/kết thúc ngoại lệ và các requests có thể đã bypass trong cửa sổ này.
5. Sửa/test CEL, rồi đưa policy qua Observe → Canary → Deny một lần nữa.

**Đừng xóa ClusterRoleBinding hoặc thay ServiceAccount RBAC của hệ thống** để khắc phục admission denial; đây là lớp kiểm soát khác và có thể tạo rủi ro lớn hơn.

### 12.4. Dữ liệu hiện hữu không tự sạch sau khi bật Deny

Ví dụ một policy chặn ConfigMap thiếu `owner`:

- Những ConfigMap cũ thiếu owner có thể **tiếp tục tồn tại** vì policy không retroactively xóa chúng.
- Nếu policy match `UPDATE`, việc cập nhật một ConfigMap cũ có thể bị từ chối cho tới khi thêm owner.
- Nếu sửa label chính là một UPDATE làm object đạt policy, thao tác đó có thể qua validation.
- Một policy engine có background audit có thể báo tồn đọng ở object cũ, nhưng cách quét đó khác **request-time validation**.
- Các pipelines reconcile có thể kẹt khi object cũ không đạt rule; cần chiến lược remediation cho existing objects trước enforce.

Vì thế inventory phải bao gồm **read state lẫn future write paths**; policy “deny future writes” không thay migration dữ liệu/tài nguyên.

### 12.5. Nhiều policy cùng match: không có “allow override” phổ thông

Nếu PSA enforce Restricted cho Pod, thêm một VAP Binding có `Warn` với cùng Pod **không làm PSA ngừng chặn**. Nếu có nhiều VAP Bindings cho một policy, một binding `Deny` khác vẫn có thể chặn request.

Tương tự, một validating webhook trả `allowed:true` không ghi đè explicit deny của webhook khác hoặc một admission controller khác. Do đó:

- Inventory **toàn bộ admission mechanisms** có thể tác động resource.
- Đặt policy IDs/owners và message phân biệt được.
- Định nghĩa cách phối hợp như PSA cho Pod security, VAP cho labels/replica bounds, webhook cho trường hợp cần external attestation.
- Tránh policy xung đột khiến không một manifest nào đáp ứng đồng thời.

### 12.6. Ngoại lệ phải có ngày hết hạn

Một ngoại lệ nên có:

~~~text
Exception ID: EX-2026-001 (minh họa)
Policy: require-owner-label
Scope: namespace app-migration-tenant
Reason: Controller cũ chưa phát label owner khi cập nhật ConfigMap
Owner: app-team + security approver
Controls: audit on, review logs daily, no expansion to other namespaces
Expiration: ngày do change control quy định
Remediation: nâng chart/operator, thử UPDATE, xóa exception
Rollback: policy binding cohort rollback nếu SLO lỗi
~~~

Đừng tạo ngoại lệ không thời hạn cho namespace mặc định hoặc toàn bộ ServiceAccounts; đó có thể trở thành đường bypass khi đội khác triển khai workload mới.

## 13. Tình huống thực tế: thử nghiệm policy mà không đánh đổi độ tin cậy

### 13.1. Tình huống A — Bắt buộc mọi workload có nhãn owner

**Mục tiêu:** truy ra đội chịu trách nhiệm cho các ConfigMap/Deployment mới.

Nguy cơ nếu Deny sớm: một Operator hoặc Helm chart tạo ConfigMap không có owner, khiến rollout thất bại. Nếu policy match tất cả ConfigMap hệ thống, một controller hạ tầng có thể không cập nhật được config.

Kế hoạch:

1. Scope chỉ namespaces ứng dụng được quản lý; exclude infra theo phân tích, không wildcard.
2. Observe Warn/Audit, thu thập owner của request thật theo audit identity và source-of-truth.
3. Sửa Helm templates/Operators/CI để tự khai báo owner.
4. Test CREATE và UPDATE object không/đúng nhãn; kiểm tra tác động tới existing objects.
5. Deny ở một namespace canary, rồi mở dần theo cohorts.
6. Duy trì dashboard vi phạm theo team và rollback về Warn/Audit nếu false positive.

**Không dùng** `objectSelector` yêu cầu `owner=team-lab` để quyết định match, vì object thiếu owner sẽ **không match và lọt policy**. Dùng namespaceSelector xác định tenant, CEL kiểm tra object label.

### 13.2. Tình huống B — Chặn privileged Pod

**Mục tiêu:** đưa application namespaces lên PSS Restricted.

Rủi ro:

- Init container cần root để đổi permissions của PVC.
- Service mesh sidecar có capabilities chưa tương thích.
- HPA scale-out hoặc Deployment rollout sau khi nâng enforce làm ReplicaSet `FailedCreate`.

Lộ trình:

- Đặt `enforce=baseline`, `warn/audit=restricted` để phân loại violations.
- Test Pod templates từ Deployment/StatefulSet/DaemonSet/CronJob trong staging.
- Sửa UID/GID, seccomp, capabilities, volume mounts, image entrypoint, sidecars.
- Tạo lại Pod trong canary, đo Ready replicas và request SLO.
- Chỉ sau khi pass mới nâng `enforce=restricted` tại namespace ứng dụng được duyệt.

**Không đổi** cả namespace thành Privileged chỉ vì một node agent cần hostPath. Tách workload hạ tầng và quản trị ngoại lệ riêng.

### 13.3. Tình huống C — Replica limit ảnh hưởng HPA

Một VAP muốn từ chối Deployment có `spec.replicas > 10` để kiểm soát chi phí. Nhưng khi HPA muốn tăng lên 12 vì tải lớn, update qua scale subresource có thể gặp vấn đề nếu policy match những thao tác liên quan mà không được thiết kế đúng.

Phải quyết định:

- Rule áp vào `deployments`, `deployments/scale` hay cả hai? Kubernetes subresource có dạng schema/request khác và phải test cụ thể.
- `oldObject` và admission object của scale update có giống Deployment spec không? Không mặc định được đọc `object.spec.template` trong một Scale object.
- HPA `maxReplicas`, node pool cap và resource quota đã cung cấp guardrail khác chưa?
- Nếu chặn scale-up khi SLO bị đe dọa, ai chấp nhận trade-off reliability vs cost?
- Tín hiệu `ScalingLimited`/Events có làm rõ việc scale bị chặn không?

**Không dùng biểu thức CEL của Deployment trực tiếp cho `deployments/scale` mà không thử API shape.** Một giới hạn chi phí tốt cần phối hợp HPA, quotas và ngân sách, không tự phá phản ứng scale trong incident.

### 13.4. Tình huống D — Admission webhook chậm làm API server tăng latency

Một webhook xác minh image registry gọi service HTTP bên ngoài. Sau sự cố mạng, request Pod CREATE bị treo theo `timeoutSeconds`; khi `failurePolicy: Fail`, request có thể bị từ chối.

Đánh giá:

- Webhook service có HA/PodDisruptionBudget/readiness và kết nối control plane tin cậy không?
- Có thể dùng cache, signature metadata hoặc cơ chế validation nội bộ thay gọi Internet trên request path không?
- Timeout/matchRules có đang quá rộng, bao gồm tài nguyên không cần kiểm tra không?
- Việc fail-closed có phải yêu cầu security bắt buộc, và có lối khôi phục được giám sát?
- Nếu dùng fail-open với validation độc lập, cơ chế bảo vệ cuối được xác minh như thế nào?

Một webhook làm chậm API request không chỉ ảnh hưởng user deploy mà còn ảnh hưởng controllers tự hồi phục hệ thống. Admission availability là một phần của **control-plane reliability**.

### 13.5. Tình huống E — Rule bảo mật đúng nhưng Operator không tương thích

Operator tạo StatefulSet có init container root và CRD riêng. Policy chặn Pod trên namespace application; CRD và Operator status vẫn báo reconcile, nhưng Pod không xuất hiện.

Cách xử lý:

1. Thu thập object được Operator render **sau mutation** và Events từ controller.
2. Kiểm tra vendor/operator version mới đã hỗ trợ non-root/Restricted hay chưa.
3. Test PVC ownership migration và backup/restore nếu init container phải bỏ quyền root.
4. Nếu chưa hỗ trợ, mở ngoại lệ **nhỏ có thời hạn** theo security review hoặc giữ workload trong namespace tương thích.
5. Đo SLO và kiểm tra Pod recreation trước khi mở rộng enforcement.

Không sửa trực tiếp generated StatefulSet rồi bỏ qua operator source-of-truth; operator có thể reconcile lại spec cũ.

### 13.6. Tình huống F — Rollback Deny nhưng request vẫn bị chặn

Một team rollback VAP Binding từ `[Deny, Audit]` về `[Warn, Audit]`, nhưng request CREATE vẫn lỗi.

Lý do có thể:

- PSA `enforce=restricted` đang chặn một Pod vi phạm PSS.
- Một VAP Binding **khác** còn `Deny` cho cùng policy hoặc rule khác.
- Webhook của Kyverno/Gatekeeper trả explicit deny.
- RBAC không cho subject tạo object.
- VAP policy đó không phải nguồn deny, mà là lỗi quota/validation mặc định.

Runbook yêu cầu đọc **message của nguồn từ chối** và inventory policy chain trước khi đổi thêm cấu hình. Nếu mọi lớp được “tắt tạm” trong lúc debug, security posture có thể suy giảm ngoài dự kiến.

## 14. Checklist trước và sau khi bật chế độ chặn

### 14.1. Scope và ownership

- [ ] Policy ID, owner và business/security objective rõ ràng.
- [ ] Biết resource API group/version, namespaced/cluster scope và mọi operations match.
- [ ] Đã kiểm thử namespaceSelector/objectSelector không tạo bypass ngoài dự kiến.
- [ ] Không match nhầm namespaces hệ thống, controller bootstrap hoặc khối recovery.
- [ ] Các exceptions được phê duyệt, giới hạn và có ngày review.
- [ ] Source-of-truth GitOps/Helm/operator chỉ có owner quản lý policy.
- [ ] Nếu policy/binding cluster-scoped, có approval và kiểm tra blast radius tương ứng.

### 14.2. Rule, actions và failure behavior

- [ ] Positive case đúng nghiệp vụ trả pass.
- [ ] Negative case (thiếu/sai trường) bị báo vi phạm.
- [ ] CEL có kiểm tra optional fields/null/missing labels phù hợp.
- [ ] Test CREATE và UPDATE, các subresources cần thiết và hành vi với DELETE.
- [ ] VAP `validationActions` đổi `Warn/Audit` → `Deny/Audit`, không chứa đồng thời `Deny` và `Warn`.
- [ ] Hiểu `failurePolicy` xử lý evaluation/webhook call errors, không phải explicit denial.
- [ ] Nếu dùng webhook, TLS/timeouts/availability/sideEffects/dry-run đã được thử.
- [ ] Nếu dùng nhiều engines, có policy ownership và messages phân biệt được.
- [ ] Với PSS/PSA, đã chọn `enforce/audit/warn` level và policy version rõ ràng.

### 14.3. Chế độ quan sát và remediation

- [ ] Audit pipeline thực sự nhận, giữ và cho phép truy vấn kết quả vi phạm.
- [ ] Warning có thể nhìn thấy từ CI/kubectl hoặc có cơ chế thu thập thích hợp.
- [ ] Coverage đo được, không suy zero violations = zero problems.
- [ ] False positives đã được xử lý bằng test case.
- [ ] Existing objects/templates và cron workloads đã được kiểm kê.
- [ ] Có owner và kế hoạch sửa vi phạm còn tồn tại trước enforcement.
- [ ] Đã thử đúng Kubernetes/controller version dùng cho canary.

### 14.4. Canary, enforcement và rollback

- [ ] Canary namespace/tenant có owner, dữ liệu không nhạy cảm hoặc backup.
- [ ] Có server-side dry-run **và** test tạo/cập nhật resource thật khi được phép.
- [ ] Đã thử Deployment/ReplicaSet, HPA scale-out, Job/CronJob, operator reconciliation nếu nằm trong scope.
- [ ] SLO/availability, API request latency và failures không vượt ngưỡng đã định trước.
- [ ] Người phụ trách rollback biết chính xác **binding/namespace/policy** cần đổi.
- [ ] Đã thử rollback về Warn/Audit hoặc scope an toàn trong sandbox.
- [ ] Không dùng xóa policy cluster-wide hoặc nâng RBAC cho người dùng làm cách phản ứng mặc định.
- [ ] Ghi nhận thời gian exception/fail-open và review bảo mật sau incident.

### 14.5. Vận hành dài hạn

- [ ] Admission denials được phân loại rule failure, evaluation error, webhook unavailable, RBAC và admission khác.
- [ ] Có alert cho API server latency, webhook timeouts và controller `FailedCreate`.
- [ ] CI/CD kiểm tra policy drift và thay đổi CEL/selectors/actions có review.
- [ ] Cluster upgrades có regression tests và policy version pinning khi cần.
- [ ] Exceptions không tồn tại vĩnh viễn và không bị mở rộng âm thầm.
- [ ] Mỗi đợt rollout có retrospective về false positives, remediation và SLO.

## 15. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Bật Audit nghĩa là mọi vi phạm đều được lưu trong dashboard.” | Audit cần API server audit config, sink, retention và parser phù hợp; không có pipeline có thể không quan sát được. |
| “Warn đồng nghĩa policy đã chặn request.” | `Warn` thường chỉ cảnh báo; denial phải đến từ `Deny`/`enforce` hoặc policy khác. |
| “`failurePolicy: Fail` là bật chế độ Deny.” | Với VAP, `validationActions` định cách xử lý validation false; `failurePolicy` định cách xử lý lỗi evaluation. |
| “`failurePolicy: Ignore` làm explicit webhook deny thành allow.” | Explicit `allowed:false` vẫn từ chối; Ignore chỉ áp cho lỗi gọi webhook. |
| “`validationActions: [Deny, Warn, Audit]` hợp lệ.” | VAP không cho `Deny` và `Warn` trong cùng một binding. |
| “VAP là một webhook HTTP tự triển khai.” | VAP CEL là built-in policy, không yêu cầu webhook service HTTP riêng. |
| “Chỉ cần policy object tồn tại là policy có hiệu lực.” | VAP cần binding match với actions; không phải cứ có policy là request bị Deny. |
| “Một binding Warn override binding Deny.” | Nhiều matching bindings/policies có thể cùng áp dụng; một denial khác vẫn chặn. |
| “Namespace selector đặt trên policy có thể tự sửa bởi mọi app.” | Namespace metadata quyền sửa cần quản trị; selector rộng/sai có thể tạo bypass/blast radius. |
| “ObjectSelector chọn object mang label owner bảo vệ được object thiếu owner.” | Không: object thiếu label có thể không match; phải thiết kế scope không tự bypass. |
| “0 violations nghĩa mọi workload đều đạt.” | Có thể không có request match hoặc audit chưa được thu; phải đo coverage và positive/negative tests. |
| “`kubectl apply --dry-run=client` kiểm thử được admission API server.” | Client dry-run không đi qua admission server; dùng server dry-run và test tích hợp khi được phép. |
| “Server dry-run qua thì Pod chắc chắn Running.” | Image pull, scheduling, CSI, init/sidecar, readiness và app logic chưa được thực thi. |
| “Deployment apply thành công chứng minh Pod có thể tạo.” | ReplicaSet Pod creation có request admission riêng; có thể `FailedCreate`. |
| “Nâng PSA enforce Restricted sẽ tự xóa Pod cũ vi phạm.” | Pod hiện có không tự bị evict chỉ do đổi level; Pod mới có thể bị từ chối. |
| “Một policy CREATE đủ bảo vệ mọi UPDATE/DELETE.” | Rule operations phải match thực; mỗi operation/subresource có semantics riêng. |
| “CEL của Deployment dùng nguyên được cho `deployments/scale`.” | Subresource có shape khác; cần kiểm thử riêng để không chặn HPA. |
| “Webhook timeout luôn là vi phạm nghiệp vụ.” | Là operational/evaluation error, khác một validation trả false. |
| “Tăng timeoutSeconds luôn giảm sự cố.” | Timeout dài có thể kéo tăng API request latency và incident blast radius. |
| “Khôi phục webhook bằng cách tắt mọi admission policies.” | Ưu tiên khôi phục service, rollback phạm vi hẹp có approval và audit. |
| “Các policy engines đều dùng chung field Audit/Enforce.” | CRD/schema/phương thức reporting khác nhau theo engine và version. |
| “Deny chỉ ảnh hưởng resource mới, không ảnh hưởng dữ liệu cũ.” | UPDATE object cũ có thể bị Deny; cần remediation trước enforce. |
| “PSA thay mọi policy tùy biến về image/labels.” | PSA áp bộ Pod Security Standards; VAP/webhook/policy engine dùng cho nhu cầu khác. |
| “Rollback Deny về Warn tự làm request của policy khác hợp lệ.” | RBAC, PSA enforce hoặc binding khác có thể vẫn từ chối. |
| “Tắt chặn vĩnh viễn là giải pháp an toàn cho sự cố rollout.” | Đây có thể là bypass kéo dài; exception phải có owner, phạm vi và thời hạn. |
| “Admission policy bảo vệ cả workload runtime và Secret không cần RBAC.” | Admission không thay authentication, authorization, network isolation và runtime security. |
| “Tạo VAP trên cluster sandbox là tác vụ namespaced.” | VAP/Binding là cluster-scoped; chỉ platform owner được phép triển khai. |
| “Mỗi lần thấy `Forbidden` đều phải tăng RoleBinding.” | Cần phân biệt RBAC, PSA/VAP/webhook và validation API bằng message. |

## 16. Câu hỏi tự kiểm tra

1. Admission nằm ở đâu trong chuỗi authentication, RBAC, mutation, validation và controller reconcile?
2. Vì sao một người có quyền `create pods` chưa chắc tạo được Pod?
3. Khác biệt giữa `Warn`, `Audit` và `Deny` của VAP Binding?
4. Vì sao `Deny` và `Warn` không được dùng chung trong một VAP Binding?
5. Nếu VAP policy chưa có Binding, có thể suy rằng mọi request sẽ bị deny không?
6. Tác dụng của `matchConstraints.resourceRules` khác `matchResources.namespaceSelector` thế nào?
7. Khi kiểm tra nhãn owner, vì sao chọn object bằng label owner lại có thể tạo bypass?
8. Một ConfigMap đã tồn tại trước khi Deny được bật có tự bị xóa không? Điều gì xảy ra khi UPDATE?
9. Phân biệt `failurePolicy: Fail` và `validationActions: [Deny, Audit]`.
10. Nếu CEL expression có runtime error, `failurePolicy: Ignore` và `Fail` dẫn đến điều gì?
11. Khi webhook trả `allowed: false`, `failurePolicy: Ignore` có làm request được phép không?
12. Webhook timeout khác lỗi policy rule false ở đâu?
13. Vì sao webhook cần timeout, TLS, HA, sideEffects và hỗ trợ dry-run đúng?
14. Một mutating webhook được gọi lại có thể gây lỗi gì nếu không idempotent?
15. Vì sao có warning mà vẫn có thể nhận lỗi Forbidden từ PSA hoặc RBAC?
16. PSA `enforce=baseline` và `warn=restricted` có tác dụng gì khi Pod chỉ đạt Baseline?
17. Vì sao khi bật Restricted cần thử controller Pod recreation chứ không chỉ kiểm tra Pods cũ?
18. `kubectl apply --dry-run=server` chứng minh điều gì và không chứng minh điều gì?
19. Nêu các bước kiểm tra khi một VAP được cài nhưng negative test không có warning.
20. Vì sao một biểu đồ không có violations cần đi kèm thông tin coverage?
21. Một policy chặn Deployment replicas trên 10 cần lưu ý gì với HPA và `deployments/scale`?
22. Khi HPA desiredReplicas tăng mà readyReplicas không tăng, cần phân biệt lỗi admission với lỗi scheduling ra sao?
23. Khi policy engine có background audit, tại sao các findings có thể khác admission-time Deny?
24. Những trường hợp nào yêu cầu ngoại lệ policy và phải có những metadata quản trị gì?
25. Khi rollout từ audit sang deny cho nhiều namespace, nên chọn thứ tự canary theo tiêu chí nào?
26. Nếu một binding đã rollback sang Warn nhưng request vẫn bị từ chối, bạn điều tra những lớp nào?
27. Vì sao không nên tự tạo ClusterRoleBinding `cluster-admin` chỉ để triển khai VAP lab?
28. Hãy thiết kế một bảng go/no-go cho policy bắt buộc image registry nội bộ, gồm observability, false positives, workload recovery và rollback.
29. Vì sao một webhook outage có thể trở thành sự cố control plane dù ứng dụng Pods vẫn Running?
30. Với policy kiểm tra nhãn ConfigMap, hãy chỉ ra positive case, negative case, out-of-scope case, UPDATE case và rollback test cần có.

## 17. Tài liệu tham khảo và giới hạn theo phiên bản

Tài liệu chính thức cần đối chiếu trước khi áp dụng trên một cluster cụ thể:

1. [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): `ValidatingAdmissionPolicy`, `ValidatingAdmissionPolicyBinding`, CEL expressions, selectors, `failurePolicy` và `validationActions`.
2. [Kubernetes — ValidatingAdmissionPolicyBinding v1 API](https://kubernetes.io/docs/reference/kubernetes-api/admissionregistration/validating-admission-policy-binding-v1/): cấu trúc Binding, `Deny`/`Warn`/`Audit` và điều kiện enforcement.
3. [Kubernetes — ValidatingAdmissionPolicy v1 API](https://kubernetes.io/docs/reference/kubernetes-api/admissionregistration/validating-admission-policy-v1/): `matchConstraints`, `validations`, `failurePolicy` và types.
4. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): namespace labels `enforce`, `warn`, `audit` và policy version.
5. [Kubernetes — Enforce Pod Security Standards with Namespace Labels](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/): cách cấu hình/migrate PSS và tác động tới Pods hiện hữu.
6. [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/): admission webhooks, `failurePolicy`, selectors, timeout, dry-run và metrics.
7. [Kubernetes — Admission Webhook Good Practices](https://kubernetes.io/docs/concepts/cluster-administration/admission-webhooks-good-practices/): fail-open/fail-closed, idempotency, high availability và rủi ro self-deadlock.
8. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): các plugins built-in và tính năng theo Kubernetes version.
9. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): audit policy, log backend và privacy.
10. [Kubernetes — API Access Control](https://kubernetes.io/docs/reference/access-authn-authz/controlling-access/): authentication, authorization và admission.
11. [Kyverno — Documentation](https://kyverno.io/docs/): chế độ report/audit/enforce tùy CRD/version.
12. [OPA Gatekeeper — Documentation](https://open-policy-agent.github.io/gatekeeper/website/docs/): constraint enforcement/audit và template lifecycle theo version.

**Giới hạn cần kiểm tra:** VAP/CEL, PSA và webhook APIs có semantics tương đối ổn định trong các Kubernetes versions hỗ trợ, nhưng các feature gates, policy evaluation cost limits, mutation features, default admission configs, policy engine CRDs và audit backends có thể khác theo **cluster, minor version, provider và tổ chức**. Các ví dụ chỉ dùng namespace sandbox; tạo VAP/Binding và webhook configurations là thay đổi **cluster-scoped** cần quyền/phê duyệt platform. Bài học này mô tả cách triển khai policy, **chưa thay thế content QA chuyên môn hoặc security review** trước production.

**Ghi nhớ:** chuyển từ **quan sát** sang **chặn thay đổi** là một dự án kiểm soát rủi ro chứ không phải đổi một dòng YAML rồi hoàn tất. Phải xác định phạm vi và owner, **đo coverage + violations + false positives**, sửa workloads, kiểm thử cả request hợp lệ lẫn request vi phạm, bật Deny trên cohort nhỏ, rồi mở rộng có giám sát SLO và rollback hẹp. Với VAP, tách **rule CEL** khỏi **Binding actions**; với PSA, tách `warn/audit` khỏi `enforce`; với webhook, tách **explicit deny** khỏi **call error/failurePolicy**. Nếu các điểm này được chứng minh bằng test và audit, policy mới bảo vệ cluster mà không cản trở khả năng triển khai và tự phục hồi của Kubernetes.
