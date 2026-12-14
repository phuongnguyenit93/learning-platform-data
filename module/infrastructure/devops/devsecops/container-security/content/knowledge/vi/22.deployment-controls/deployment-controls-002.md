# Pod Security Admission với enforce, audit và warn

## 1. Bài toán triển khai: không để Pod nguy hiểm lọt qua cửa admission

Một nhóm phát triển chuẩn bị đưa API lên Kubernetes. Ứng dụng đã được build bằng image có digest cố định, quét lỗ hổng và xác minh nguồn gốc; tuy nhiên manifest còn chứa `privileged: true`, một `hostPath` trỏ vào filesystem node và process chạy UID 0. CI có cảnh báo nhưng lúc triển khai, một tài khoản có quyền tạo Pod vẫn có thể gửi cấu hình nguy hiểm tới kube-apiserver.

Để bảo vệ ranh giới **trước khi Pod được chấp nhận**, Kubernetes cung cấp **Pod Security Admission (PSA)**, cơ chế admission tích hợp nhằm áp các **Pod Security Standards (PSS)** ở cấp namespace. PSA có ba chế độ độc lập:

- **`enforce`**: từ chối Pod không đáp ứng mức PSS được cấu hình.
- **`audit`**: thêm annotation vào **API audit event** cho vi phạm; **không tự từ chối**.
- **`warn`**: gửi cảnh báo tới client/API requester; **không tự từ chối**.

Một triển khai trưởng thành thường không bật `restricted` ở chế độ `enforce` cho tất cả namespaces ngay lập tức. Cách tiếp cận an toàn hơn là kiểm kê workload, chạy **`warn` và `audit` ở mức mục tiêu**, sửa các Pod templates không phù hợp, thử nghiệm server-side dry-run, canary, rồi nâng dần `enforce`. Quan trọng: thay labels ở namespace không tự tái khởi động hay trục xuất Pods cũ; nó ảnh hưởng chủ yếu đến **những yêu cầu admission tương lai**.

Bài thuộc chương **Kiểm soát triển khai** của module **DEVSECOPS_CONTAINER_SECURITY**: hình thành tư duy bảo mật container từ thiết kế image, SBOM/CVE và registry đến quyền Linux, secrets, kiểm soát Pod/Kubernetes, runtime monitoring và ứng phó sự cố. Bài học tập trung **một cơ chế cụ thể: PSA và cách dùng phối hợp enforce/audit/warn**, có ví dụ cấu hình, cách kiểm chứng, lab không gây tác động và runbook vận hành.

> **Điểm mấu chốt:** `enforce` quyết định **có cho Pod đi qua admission hay không**; `warn` cho người yêu cầu thấy vấn đề; `audit` phục vụ giám sát và kiểm toán. Cả ba cùng dựa trên PSS, nhưng **không thay** Kubernetes RBAC, image verification, network policies, secret management, policy nghiệp vụ hay sự bảo vệ thực tế của kernel/container runtime.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt PSS (bộ tiêu chuẩn), PSA (cơ chế admission), các policy engines khác và PodSecurityPolicy cũ.
2. Giải thích chính xác sự khác biệt giữa `enforce`, `audit` và `warn`, kể cả khi chúng được cấu hình ở **các mức khác nhau**.
3. Gắn và đọc các namespace labels `pod-security.kubernetes.io/<mode>` cùng `<mode>-version`, hiểu `latest` so với pin version.
4. Phân biệt kết quả admission của **Pod trực tiếp** và của **Deployment, StatefulSet, DaemonSet, Job/CronJob templates**.
5. Dự đoán tác động khi nâng policy trên namespace đang có Pods, controllers, rollout và auto-scaling.
6. Thiết kế quy trình chuyển từ quan sát sang enforce, có dry-run và rollback không mở rộng đặc quyền.
7. Hiểu cluster-wide defaults, exemptions theo usernames/runtimeClasses/namespaces và rủi ro exempt nhầm controller identities.
8. Áp dụng PSS Baseline và Restricted theo đúng phiên bản Kubernetes, không suy PSA kiểm tra toàn bộ bảo mật container.
9. Hoàn thành lab mô phỏng logic, kiểm tra metadata read-only, server-side dry-run có kiểm soát, diễn tập audit/incident.
10. Tạo checklist và bằng chứng cho việc triển khai policy có thể kiểm toán.

## 2. PSS, PSA và admission chain: ba khái niệm cần phân biệt

### 2.1. Pod Security Standards (PSS)

PSS mô tả **những cấu hình Pod được phép** theo ba mức tiêu chuẩn:

| Mức | Ý nghĩa | Ví dụ sử dụng |
|---|---|---|
| `privileged` | Mức gần như không giới hạn bởi PSS | Workload hệ thống đặc thù được quản trị riêng |
| `baseline` | Chặn những cấu hình có khả năng tạo privilege escalation rõ rệt | Bước tối thiểu cho phần lớn ứng dụng |
| `restricted` | Áp các thực hành hardening mạnh hơn, giảm tương thích với app cũ | Workloads ứng dụng thông thường sau khi đã sửa manifest |

Đây là **các tập quy tắc tích lũy**: `restricted` bao gồm các hạn chế `baseline` và thêm các điều kiện như non-root, seccomp, Linux capabilities, privilege escalation và volume types, tùy phiên bản PSS.

### 2.2. Pod Security Admission (PSA)

PSA là **admission controller tích hợp** của Kubernetes (ổn định từ v1.25), áp PSS ở **namespace** cho requests liên quan Pod/workload. Nó được cấu hình bằng namespace labels và tùy chọn control-plane defaults/exemptions. PSA **không tự chỉnh sửa** Pod để nó tuân policy; nó đánh giá và trả các kết quả phù hợp với mode.

### 2.3. Policy engines khác

Kyverno, OPA/Gatekeeper, ValidatingAdmissionPolicy, image-signature policies, IAM/RBAC và security scanners có thể bổ trợ PSA với các quy tắc riêng, chẳng hạn:

- Chỉ cho phép image registry/digest/signer đáng tin.
- Bắt buộc requests/limits, labels, owner hoặc NetworkPolicy.
- Chặn unapproved `ServiceAccount` hoặc external secret provider.
- Giới hạn `hostPath` chính xác hơn theo workload và platform policy.

**PSA không được xem là công cụ thay tất cả admission policies khác.** Nó là bộ tiêu chuẩn có chủ đích, không có “viết rule Python tùy ý” trong namespace labels.

### 2.4. PodSecurityPolicy (PSP) đã bị loại bỏ

PSP là cơ chế admission cũ bị loại khỏi Kubernetes từ v1.25. PSA/PSS là cơ chế built-in kế nhiệm để áp mức Pod security chung, nhưng **không tương đương đầy đủ mọi khả năng của PSP**. Khi migrate, phải kiểm kê policy đặc thù và dùng admission giải pháp khác nếu PSS không bao phủ.

## 3. Luồng admission của Pod

~~~mermaid
flowchart TD
  SOURCE["GitOps / kubectl / controller"] --> API["kube-apiserver nhận request"]
  API --> AUTHN["Authentication"]
  AUTHN --> AUTHZ["RBAC / authorization"]
  AUTHZ --> MUT["Mutating admission / defaults theo cấu hình"]
  MUT --> PSA["Pod Security Admission đánh giá PSS"]
  PSA --> ENF{"enforce policy đạt?"}
  ENF -->|"Không"| REJECT["Reject Pod request"]
  ENF -->|"Có"| OTHER["Các admission controllers còn lại theo pipeline"]
  OTHER --> STORE["Persist accepted Pod object"]
  PSA -. "warn violations" .-> WARN["Warning tới API client"]
  PSA -. "audit violations" .-> AUDIT["API audit event annotation"]
  STORE --> KUBELET["Scheduler, kubelet, CRI và runtime"]
~~~

Sơ đồ khái niệm, **không cam kết thứ tự chính xác của mọi admission webhook/plugin** ở tất cả phiên bản hoặc clusters. RBAC, mutating webhooks, policy validation và storage là những thành phần khác nhau. PSA được đánh giá trong **quá trình xử lý request**; nó không gắn seccomp/SELinux vào kernel hay đợi container chạy để rồi mới quyết định.

### 3.1. Hai kết quả khác nhau

- **Admission result:** Pod spec có thỏa PSS và được phép tạo/sửa theo request hay không?
- **Runtime security result:** Pod thực sự chạy với image, seccomp, AppArmor/SELinux, non-root, mounts và permissions như kỳ vọng hay không?

Pod có thể **PASS PSA** nhưng không chạy được vì image không tồn tại, image architecture sai, scheduler không tìm được node, CSI volume không mount được hoặc runtime không hỗ trợ một security feature. Ngược lại, Pod đang chạy có thể là legacy workload được tạo **trước** khi namespace bị siết policy.

## 4. Ba chế độ: `enforce`, `audit`, `warn`

### 4.1. Bảng hành vi

| Mode | Khi Pod vi phạm policy của mode | Pod có bị PSA từ chối bởi mode này? | Ai quan sát? |
|---|---|---|---|
| `enforce` | Admission từ chối Pod vi phạm | **Có** | API requester/controller, API response |
| `audit` | Ghi annotation mô tả vi phạm vào Kubernetes audit event | **Không** | Security/Platform qua API audit pipeline |
| `warn` | Trả warning cho API client | **Không** | Developer/CI/kubectl/GitOps client nếu surfaced |

Một Pod có thể hợp lệ theo `enforce=baseline` nhưng đồng thời **vi phạm** `warn=restricted` và `audit=restricted`. Pod đó được chấp nhận (giả sử không có admission khác từ chối), client thấy warning và audit event có vi phạm; đây là chiến lược chuyển đổi có chủ đích, **không phải policy conflict**.

### 4.2. `enforce` không phải remediation engine

PSA từ chối request, **không tự sửa**:

- `privileged: true` thành false.
- `hostPath` thành `emptyDir`.
- Một process chạy root thành non-root.
- Seccomp `Unconfined` thành `RuntimeDefault`.

Developer phải sửa PodSpec hoặc cách build/runtime tương ứng rồi thử lại. Mutating webhook khác nếu có thể đổi cấu hình, nhưng không phải chức năng của PSA.

### 4.3. `warn` không phải security barrier

Warning có thể xuất hiện trong `kubectl` hoặc công cụ API client, nhưng Pod vẫn có thể được chấp nhận khi chỉ bật `warn`. Không xây hệ thống compliance dựa vào giả định người triển khai sẽ luôn đọc và làm theo warning.

### 4.4. `audit` không đồng nghĩa một event trong `kubectl get events`

Vi phạm `audit` được ghi thành **annotation trên Kubernetes API audit event** theo audit configuration, không nhất thiết xuất hiện như một Kubernetes **Event object** trong namespace. Nếu audit logging chưa bật/không lưu đúng event stage hoặc pipeline không ingest audit annotations, operator có thể không nhìn thấy kết quả dù mode đã cấu hình.

### 4.5. Ba mode hoạt động độc lập nhưng có cùng nền tảng PSS

Tổ chức có thể chọn:

~~~text
enforce = baseline
audit   = restricted
warn    = restricted
~~~

Không nên nhầm `audit=restricted` thành **enforce Restricted**. Quyền từ chối do `enforce` quyết định. Cũng không cần cấu hình tất cả mode cùng một level để chúng hoạt động.

## 5. Namespace labels: cú pháp chính xác

PSA sử dụng một cặp label tùy mode:

~~~text
pod-security.kubernetes.io/<MODE>: <LEVEL>
pod-security.kubernetes.io/<MODE>-version: <VERSION>
~~~

Trong đó:

- `MODE` là `enforce`, `audit` hoặc `warn`.
- `LEVEL` là `privileged`, `baseline` hoặc `restricted`.
- `VERSION` có thể là `latest` hoặc **một minor Kubernetes version hợp lệ** theo dạng `v1.XX`.
- Version label **không bắt buộc**; nếu không set, behavior theo mặc định của admission configuration/phiên bản hiện có.

### 5.1. Mẫu namespace an toàn cho lộ trình chuyển đổi

~~~yaml
# TEMPLATE: chỉ để review; không áp lên production namespace chưa kiểm kê.
apiVersion: v1
kind: Namespace
metadata:
  name: training-psa
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/enforce-version: v1.34
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.34
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.34
~~~

`v1.34` là **giá trị minh họa**, phải chọn version được API server đang chạy hỗ trợ và đã được kiểm thử với PSS của phiên bản đó. Nếu cluster đang dùng Kubernetes cũ hơn, không sao chép phiên bản mới vào manifests. Với organization, quản lý version pin qua GitOps và quy trình upgrade.

### 5.2. Sáu nhãn có vai trò riêng

| Label | Ví dụ | Tác dụng |
|---|---|---|
| `.../enforce` | `baseline` | Chặn Pod vi phạm Baseline |
| `.../enforce-version` | `v1.34` | Pin phiên bản policy của enforce |
| `.../audit` | `restricted` | Ghi audit cho Restricted violations |
| `.../audit-version` | `v1.34` | Pin phiên bản policy của audit |
| `.../warn` | `restricted` | Hiển thị warning cho Restricted violations |
| `.../warn-version` | `v1.34` | Pin phiên bản policy của warn |

Các chuỗi `...` trong bảng chỉ viết tắt tiền tố `pod-security.kubernetes.io`; khi cấu hình thật phải dùng **đầy đủ label key**.

### 5.3. Namespace labels khác Pod labels

Đây là nhãn **trên Namespace object**. Đặt `pod-security.kubernetes.io/enforce: restricted` vào `metadata.labels` của **Pod** không chuyển Pod hoặc namespace sang Restricted. Nếu một developer có quyền sửa Namespace labels, họ có thể thay đổi security posture của toàn namespace; vì thế phải bảo vệ quyền cập nhật namespace và GitOps reconciliation.

## 6. Kết hợp ba chế độ để triển khai từng giai đoạn

### 6.1. Lộ trình từ Baseline đến Restricted

| Giai đoạn | `enforce` | `audit` | `warn` | Mục tiêu |
|---|---|---|---|---|
| Khảo sát có kiểm soát | Theo cluster default hoặc mức đã duyệt | `baseline` | `baseline` | Nhìn thấy vi phạm, không đột ngột chặn |
| Chuẩn hóa tối thiểu | `baseline` | `restricted` | `restricted` | Chặn các nguy cơ cơ bản, xây backlog nâng cấp |
| Thử nghiệm canary | `restricted` | `restricted` | `restricted` | Kiểm tra chức năng và rollout |
| Production mục tiêu | `restricted` | `restricted` | `restricted` | Enforce có monitoring/exception governance |

Đây là **lộ trình tham khảo**, không phải yêu cầu nâng mọi namespace lên Restricted. Workload hạ tầng đôi khi cần những quyền PSS Restricted không cho phép; nên tách các workloads đó trong namespace/trust domain được quản trị, không nới lỏng toàn bộ apps.

### 6.2. Quan sát trước khi cưỡng chế

Khi chỉ bật `warn`/`audit` ở mức Restricted:

- Hai mode đó **không từ chối** Pod.
- Warning có thể xuất hiện ở `kubectl` hoặc API client biết hiển thị warnings.
- Audit annotation được ghi theo API audit configuration.
- Đội DevSecOps thống kê workload vi phạm và sửa manifest trước nâng `enforce`.

Nếu control plane đang có **cluster-wide `enforce` defaults** hoặc một validating webhook khác, request vẫn có thể bị từ chối. “Warn/audit không chặn” là tác động riêng của **hai mode**, không bảo đảm toàn bộ admission cho qua.

### 6.3. Rủi ro nâng enforce

Từ `enforce=baseline` sang `enforce=restricted`, các Pod mới có thể bị chặn vì thiếu non-root, `allowPrivilegeEscalation: false`, seccomp, drop capabilities hoặc dùng volume/host settings không phù hợp. Hệ quả thường **xuất hiện muộn**: khi ReplicaSet thay Pod, HPA scale-out, CronJob chạy hoặc node drain.

### 6.4. Vì sao audit Privileged thường ít ích?

PSS `privileged` không đặt các ràng buộc Pod security thông thường, nên `audit=privileged` thường không giúp tìm các workloads cần hardening. Chọn Baseline/Restricted theo mục tiêu quan sát.

### 6.5. Cùng level không tạo ba lớp kernel enforcement

Ba mode cùng `restricted` không có nghĩa kernel thực hiện ba lượt confinement. PSA đánh giá cấu hình admission; việc kernel/container runtime thực thi seccomp, AppArmor, SELinux hoặc capabilities là quá trình khác.

## 7. Pod trực tiếp khác Deployment/Job templates

### 7.1. Ma trận đối tượng request

| API request | `enforce` | `warn` / `audit` |
|---|---|---|
| Tạo Pod trực tiếp | Có thể **reject Pod** vi phạm | Có thể cảnh báo/ghi audit |
| Tạo Deployment có Pod template vi phạm | Không dùng enforce để chặn chính Deployment chỉ vì template | Có thể cảnh báo/ghi audit cho template |
| ReplicaSet controller tạo Pod | **Pod bị kiểm tra và có thể reject** | Có thể cảnh báo/ghi audit |
| Tạo Job/CronJob template vi phạm | Workload object có thể được lưu nếu admission khác cho phép | Có thể cảnh báo/ghi audit |
| Job controller tạo Pod | **Pod có thể bị reject** | Audit/warnings theo request |

Do đó **“kubectl apply deployment.yaml thành công” không chứng minh Pods sẽ khởi động**. Deployment/Job controllers tạo Pod sau đó có thể nhận `Forbidden`; phải kiểm tra `FailedCreate`, Ready replicas, rollout status và API audit.

### 7.2. Sơ đồ hai request

~~~mermaid
sequenceDiagram
  participant CI as Developer / CI
  participant API as kube-apiserver
  participant RS as ReplicaSet Controller
  participant PSA as Pod Security Admission
  CI->>API: Create Deployment with Pod template
  API->>PSA: warn/audit template
  PSA-->>CI: Warning if template violates warn policy
  API-->>CI: Deployment accepted if other checks pass
  RS->>API: Create Pod from template
  API->>PSA: enforce on actual Pod
  PSA-->>RS: Forbidden if Pod violates enforce
  Note over RS: Desired replicas != Ready replicas
~~~

Tài liệu mô tả logic; chuỗi controller thật còn Deployment/ReplicaSet reconciliation và admission hooks khác. `warn`/`audit` ở workload template nhằm bắt lỗi sớm, **không** thay Pod admission.

### 7.3. Bằng chứng phải theo dõi

- `kubectl rollout status deployment/NAME -n NAMESPACE` với quyền phù hợp.
- ReplicaSet events như `FailedCreate`.
- `Progressing`/`Available` conditions và số replicas mong muốn/Ready.
- Job/CronJob Pod creation failures.
- API audit event chứa PodSecurity annotations hoặc admission rejection.

Không cấp exemption cho tất cả ReplicaSet/Job controllers để giải quyết Pod không tạo được. Điều đó có thể cho phép mọi user tạo template cho controller tương ứng vượt kiểm soát.

## 8. Policy namespace đổi nhưng các Pods đang chạy thì sao?

### 8.1. PSA không trục xuất Pods cũ

Namespace có Pod A chạy `privileged: true`. Platform đổi nhãn thành `enforce=restricted`. PSA **không tự xóa, eviction, restart hoặc sửa** Pod A; Pod cũ có thể tiếp tục chạy. Pod **mới** với spec tương tự sẽ bị từ chối khi tạo.

### 8.2. Đổi enforce có thể phát warning với Pods hiện có

Khi thêm hoặc thay `enforce`/`enforce-version` label, PSA có thể kiểm tra Pods đang tồn tại theo policy mới và trả các warnings. Đây là **tín hiệu inventory/remediation**, không phải bằng chứng Pod cũ đã được harden.

### 8.3. Tác động xảy ra muộn

Những sự kiện có thể tạo Pod mới:

- Rollout/rollback Deployment hoặc StatefulSet.
- Autoscaling HPA hoặc một manual scale-out.
- Pod crash/eviction, node failure hoặc node drain.
- CronJob lịch tiếp theo và Job retries.
- Tái tạo Pod sau disaster recovery/cluster upgrade.

Một cluster trông vẫn “xanh” ngay sau thay label nhưng **mất khả năng tự phục hồi** do Pod replacements bị reject. Phải test rollout/scale và tình huống failover trước khi enforce.

### 8.4. Các cập nhật Pod không bị đánh giá lại theo cách thông thường

Tài liệu PSA nêu một số updates được miễn policy re-check như thay metadata (ngoại trừ những legacy seccomp/AppArmor annotations), thay hợp lệ `activeDeadlineSeconds` hoặc `tolerations`. Đây là compatibility behavior, không phải lối vượt policy để tạo Pod nguy hiểm mới.

### 8.5. Kết quả tuân thủ theo thời gian

Không nên đo “100% compliant” chỉ bằng current namespace labels. Cần tách:

1. **Policy coverage**: namespace nào bật chế độ nào?
2. **Admission efficacy**: Pod create requests có bị chặn đúng không?
3. **Running posture**: Pods hiện có có còn vi phạm PSS hay không?
4. **Recovery readiness**: Pod replacements có tạo lại được dưới current enforce?

## 9. Pin phiên bản PSS: `latest` và `v1.XX`

### 9.1. Vì sao PSS có phiên bản?

Các PSS checks thay đổi theo Kubernetes releases: điều kiện cho Linux/Windows workloads, sysctls được phép, SELinux types, một số runtime/security fields và những kiểm soát khác. Cùng một nhãn `restricted` nhưng `latest` có thể đánh giá tập checks khác sau khi nâng kube-apiserver.

### 9.2. So sánh cách chọn

| Version | Ưu điểm | Rủi ro hoặc công việc |
|---|---|---|
| `latest` | Theo các cập nhật PSS mới nhất mà API server hỗ trợ | Có thể phát sinh warnings/rejections mới sau cluster upgrade |
| `v1.XX` cố định | Tách việc nâng cluster và nâng bộ PSS checks | Phải lập kế hoạch thử/ nâng chính sách theo lịch |

Khi dùng `latest` cho labs, cần ghi rõ Kubernetes version đang chạy. Với production, thường nên pin version đã được kiểm chứng và chuyển lên version mới có chủ đích.

### 9.3. Enforce và quan sát có thể dùng versions khác nhau

~~~yaml
# TEMPLATE: chỉ dùng phiên bản mà cluster/API server hiện có hỗ trợ.
metadata:
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/enforce-version: v1.34
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.35
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.35
~~~

Ý tưởng là giữ enforce Baseline version đã thử, nhưng thu thập evidence cho Restricted version mới. Không sao chép `v1.35` nếu cluster đang chạy phiên bản cũ hơn hoặc chưa hỗ trợ policy tương ứng.

### 9.4. Pinning không giữ nguyên mọi chính sách

Pin PSS version **không** giữ nguyên runtime/seccomp profile, admission webhooks khác, kubelet behavior hay image digest; tất cả có vòng đời riêng. CI và observability cần ghi cả cluster version, PSS level/version và effective admission configuration.

### 9.5. Kế hoạch upgrade

1. Chọn target Kubernetes minor và PSS version tương ứng.
2. Kiểm tra release notes/PSS diff, đặc biệt Linux/Windows behavior.
3. Thử `warn/audit` ở target version trong staging.
4. Fix Pod templates, custom admission conflicts và rollout tests.
5. Review exemptions/cluster defaults trên control plane.
6. Nâng enforce-version có change approval và monitoring.

## 10. Cluster-wide defaults và namespace không có nhãn

### 10.1. Không có mode label không đồng nghĩa unrestricted

Kube-apiserver có thể được cấu hình `PodSecurityConfiguration.defaults` cho `enforce`, `audit` và `warn`. Khi namespace không set mode label, hiệu lực có thể theo cluster defaults. Mẫu upstream cho mặc định `privileged/latest` khi chưa tùy chỉnh; **managed clusters/organizations có thể khác**.

~~~bash
# Read-only: xem namespace chưa đặt explicit enforce label.
kubectl get namespaces --selector='!pod-security.kubernetes.io/enforce'
~~~

Danh sách đó **không tự chứng minh** namespaces không bị enforce, vì còn cluster defaults và exemptions.

### 10.2. Control-plane config tham khảo

~~~yaml
# CONTROL PLANE CONFIGURATION SKETCH, KHÔNG dùng kubectl apply.
apiVersion: pod-security.admission.config.k8s.io/v1
kind: PodSecurityConfiguration
defaults:
  enforce: baseline
  enforce-version: v1.34
  audit: restricted
  audit-version: v1.34
  warn: restricted
  warn-version: v1.34
exemptions:
  usernames: []
  runtimeClasses: []
  namespaces: []
~~~

Đây là **cấu hình PodSecurity admission controller**, không phải Pod/Namespace API object. Phương pháp quản trị khác tùy kube-apiserver self-managed, distribution hoặc managed Kubernetes. Không chạy thay control plane bằng bài lab ứng dụng.

### 10.3. Effective configuration

Để kết luận namespace N đang enforce policy nào, cần:

- Namespace labels cho mỗi mode và version.
- Cluster-wide defaults theo từng mode/version.
- Kubernetes control-plane version và PSS policy version support.
- Danh sách exemptions thực tế (namespace, runtimeClass, usernames).
- Những admission components khác và RBAC.

Không chỉ nhìn một dòng `kubectl get ns -L .../enforce` rồi tuyên bố cluster đã an toàn.

### 10.4. Ai quản lý?

Platform owner quản trị admission defaults/exemptions; namespace/team owner đề xuất levels; Security đưa baseline và target; GitOps giữ labels nhất quán; SRE xác minh rollout/SLO. **RBAC cho quyền update namespace metadata** phải được hạn chế vì hạ enforce xuống `privileged` là thay đổi security posture.

## 11. Exemptions: quyền miễn trừ rất rộng

### 11.1. Ba loại exemption có trong PSA

PSA hỗ trợ exemptions cấu hình ở admission controller:

| Loại | Đối tượng | Nguy cơ |
|---|---|---|
| `usernames` | Authenticated hoặc impersonated username của API request | Exempt controller identity có thể gián tiếp exempt mọi workloads nó tạo |
| `runtimeClasses` | Pod/workload chọn runtimeClassName được exempt | Nếu user có thể tự chọn runtimeClass, có thể lách controls |
| `namespaces` | Namespace được exempt | Mọi request trong namespace đó bỏ qua PSA |

Exemption không phải annotation tự do mà developer có thể gắn lên Pod. Chúng được **liệt kê tường minh trong cấu hình control plane** hoặc tương đương theo nhà cung cấp.

### 11.2. Exempt có thể bỏ qua cả ba mode

Request được miễn trừ khỏi PSA theo điều kiện được cấu hình sẽ bỏ qua **enforce, audit và warn** của PSA cho request đó. Vì thế một exempt request có thể **không tạo audit-violations annotation** như team Security dự đoán. Cần theo dõi exemptions riêng và giữ Kubernetes API audit logging/monitoring khác.

### 11.3. Tại sao không exempt ReplicaSet controller?

Nếu một human user tạo Deployment, chính ReplicaSet controller tạo Pod. Exempt username của end user (nếu có) không nhất thiết exempt request do controller gửi. Nhưng nếu exempt **controller principal**, mọi người có thể tạo workload template được controller đó xử lý có thể gián tiếp tạo Pods không qua PSA. Đây là nguyên nhân chỉ nên exempt controller trong trường hợp cực kỳ đặc biệt, với risk review toàn control plane.

### 11.4. RuntimeClass exemption cũng cần governance

Một runtimeClassName được exempt có thể được chọn trong PodSpec nếu không có validation hạn chế. Nếu user có quyền tạo Pod và chọn runtimeClass exempt, họ có đường vượt PSA mặc dù namespace đặt Restricted. Cần kiểm tra quyền và các admission validations bổ sung đối với lựa chọn RuntimeClass.

### 11.5. Exemption không thay namespace exception strategy

Một system DaemonSet cần quyền node-level nên được đặt trong namespace và trust domain được quản lý riêng, với owner, least privileges, image provenance, node isolation và audit. Không nâng toàn namespace ứng dụng lên `privileged` chỉ để chạy một agent.

### 11.6. Phiếu duyệt ngoại lệ

~~~text
Exception ID:
Requester / owner:
Workload and namespace:
Reason Baseline/Restricted is not compatible:
Exact blocked PSS fields:
Why code/manifests cannot be fixed now:
Chosen mechanism (namespace / runtimeClass / username):
Who can use or choose this exemption:
Compensating controls:
Approver:
Expiry and re-review date:
Telemetry and rollback plan:
~~~

Không ghi token, kubeconfig, private key hoặc thông tin nhạy cảm không cần vào phiếu.

## 12. RBAC và GitOps: ai được đổi namespace labels?

### 12.1. Hai quyền khác nhau

Một principal có quyền tạo Deployment trong namespace không nhất thiết có quyền `update/patch namespaces`. Đó là phân tách quan trọng: **developer** thay Pod template, **platform/security** kiểm soát posture của namespace. Nếu một role có quyền viết Namespace metadata rộng, người đó có thể hạ `enforce` và vô hiệu policy cho workloads kế tiếp.

### 12.2. Quy tắc quản lý

- Hạn chế quyền `patch/update namespaces` và chỉ định nhóm owner rõ.
- Quản lý namespace labels bằng GitOps hoặc một controller được ủy quyền, bảo vệ PR approval.
- Audit mọi thay đổi `enforce`, `audit`, `warn` và version labels.
- Phát hiện drift giữa namespace thực tế và policy trong repository.
- Có thời hạn và lý do cho mọi thay đổi xuống mức yếu hơn.
- Bảo vệ control-plane exemptions từ thay đổi ngoài quy trình.

### 12.3. Ví dụ Role chỉ dùng để xem

~~~yaml
# EXAMPLE: ClusterRole chỉ cho phép đọc namespace metadata.
# Chưa có binding; không áp nếu chưa được platform duyệt.
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: read-namespace-policy-labels
rules:
  - apiGroups: [""]
    resources: ["namespaces"]
    verbs: ["get", "list"]
~~~

Đây không phải policy tự giới hạn việc sửa labels. Kubernetes RBAC mặc định không hỗ trợ chỉ cấp `patch` cho **một tập namespace label keys**. Muốn kiểm soát chi tiết việc thay labels, cần admission policy và quy trình quản lý phù hợp.

### 12.4. Nguy cơ khi workflow tự động hạ enforce

Một script CD tự đổi namespace từ Restricted sang Privileged trước apply, rồi đổi lại, tạo **security window** để workload khác cũng được tạo không qua Restricted. Đây không phải workaround an toàn. Sửa manifest hoặc thiết kế riêng trust domain và ngoại lệ có phê duyệt.

## 13. Baseline và Restricted yêu cầu những gì?

### 13.1. Baseline: ngăn rủi ro phổ biến

Các PSS Baseline checks thường chặn hoặc giới hạn:

- Privileged containers.
- Host namespaces (hostNetwork, hostPID, hostIPC) không cần thiết.
- HostPath volumes, host process/low-level host accesses.
- HostPorts/host networking và capability configurations không được phép theo PSS version.
- AppArmor/SELinux/seccomp explicit unsafe values theo phiên bản hỗ trợ.
- Những loại sysctls/proc mounts hoặc volume modes không an toàn.

Danh sách và Allowed Values **phải đối chiếu PSS chính thức đúng phiên bản**, đặc biệt khi cluster chạy Windows/Linux mixed workloads.

### 13.2. Restricted: chặt hơn Baseline

Restricted bổ sung các ràng buộc phổ biến cho Linux Pods:

| Kiểm soát | Ý tưởng của Restricted | Phải kiểm nơi nào? |
|---|---|---|
| Non-root | `runAsNonRoot: true`, không khai báo UID 0 | Pod-level và tất cả containers |
| Privilege escalation | `allowPrivilegeEscalation: false` | Mỗi container/init/ephemeral phù hợp |
| Linux capabilities | `drop: ["ALL"]`; add capabilities được giới hạn | Container securityContext |
| Seccomp | Explicit `RuntimeDefault` hoặc approved `Localhost` | Pod-level hoặc mỗi container theo rules |
| Volumes | Cho những loại như `emptyDir`, `projected`, `secret`, `configMap`, `persistentVolumeClaim`, `csi` theo PSS | `spec.volumes` |
| Không nâng đặc quyền/host exposures | Những ràng buộc đã có ở Baseline | Pod spec hiệu lực |

**Không phải** tất cả các best practices đều được Restricted kiểm tra: PSS Restricted **không mặc định bắt buộc** `readOnlyRootFilesystem: true`, image signature, resource limits, NetworkPolicy hoặc secret rotation. Các kiểm soát đó cần policy khác khi tổ chức yêu cầu.

### 13.3. Phải xem init và ephemeral containers

Một Pod có app container compliant nhưng init container `privileged` vẫn có thể bị chặn. Các checks áp tới `containers[*]`, `initContainers[*]` và, theo PSS field cụ thể, `ephemeralContainers[*]`. Không chỉ review một container vì nó là entrypoint chính.

### 13.4. Windows Pod nuance

Linux-specific restrictions như seccomp, Linux capabilities và `allowPrivilegeEscalation` có điều kiện dựa trên `spec.os.name` ở PSS version hỗ trợ. Không cố gán seccomp cho Windows Pod như thể node Windows dùng Linux LSM. PSS policy version phải tương ứng với OS mix trong cluster.

### 13.5. “Policy allowed” không tự làm container an toàn

PSS Restricted chấp nhận một số `Localhost` seccomp/AppArmor profiles, nhưng **không đánh giá nội dung từng profile**. Một profile named “approved” có thể rất rộng hoặc không tồn tại trên node. Cần kiểm tra node provisioning, runtime evidence, image validation và application-level protections.

## 14. Manifest tham chiếu: Pod ở mức Restricted

### 14.1. Mẫu Pod Linux chỉ phục vụ bài học

~~~yaml
# TEMPLATE ONLY, image digest là placeholder, không chạy nguyên mẫu.
apiVersion: v1
kind: Pod
metadata:
  name: restricted-reader
  namespace: training-psa
  labels:
    app: restricted-reader
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: reader
      image: registry.example.invalid/approved/reader@sha256:VERIFIED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
        limits:
          cpu: 250m
          memory: 128Mi
      volumeMounts:
        - name: temporary
          mountPath: /tmp
  volumes:
    - name: temporary
      emptyDir:
        sizeLimit: 16Mi
~~~

### 14.2. Mẫu này giúp gì?

- Explicit seccomp `RuntimeDefault` đáp ứng yêu cầu thông thường của Restricted.
- Non-root UID/GID và `allowPrivilegeEscalation: false`.
- Drop ALL Linux capabilities.
- Không privileged, không hostPath, không host namespaces.
- Writable path chỉ là `emptyDir` được giới hạn, rootfs read-only là kiểm soát bổ sung.
- `automountServiceAccountToken: false` tránh token API mặc định nếu app không cần.

### 14.3. Trước khi dùng thật

Phải có approved image digest thực (64 hex digest) và kiểm tra image có chạy được UID 10001, write paths/ports, volume permissions, resource requirements và admission policy khác. `registry.example.invalid` không phải registry thật. Pod không chứa entrypoint nên phụ thuộc Docker image CMD. **Không dùng `kubectl apply` với template này trong production.**

### 14.4. Có phải PASS Restricted 100% không?

Không thể khẳng định nếu chưa kiểm đúng **Kubernetes/PSS version**, các mutations, OS-specific fields và actual admission result. Cấu hình trên được **thiết kế để minh họa nguyên tắc**, không phải certifier. AppArmor/SELinux có thể chịu chi phối node/runtime; PSA không validate runtime enforcement.

## 15. Manifest phản ví dụ: cấu hình nên bị chặn

### 15.1. Anti-pattern để phân tích, không áp dụng

~~~yaml
# ANTI-PATTERN — KHÔNG DEPLOY, KHÔNG CẦN PRIVILEGED LAB.
apiVersion: v1
kind: Pod
metadata:
  name: unsafe-training-fixture
  namespace: training-psa
spec:
  hostPID: true
  containers:
    - name: unsafe
      image: registry.example.invalid/demo/unsafe@sha256:INVALID_DIGEST
      securityContext:
        privileged: true
        runAsUser: 0
      volumeMounts:
        - name: host-files
          mountPath: /host-files
  volumes:
    - name: host-files
      hostPath:
        path: /host/unused-training-path
~~~

`INVALID_DIGEST` cố ý khiến image reference không usable; **cấm thử deploy mẫu vào host/cluster thật**. Bài học chỉ sử dụng các trường để phân tích:

- Baseline/Restricted có lý do chặn `privileged: true`, `hostPID` và `hostPath`.
- Restricted còn có thể chặn UID 0, thiếu no-privilege-escalation, seccomp hoặc capabilities theo PSS version.
- `warn`/`audit` tạo feedback nhưng không có nhiệm vụ chặn.
- `enforce` ở level phù hợp sẽ chặn **Pod create**.

### 15.2. Một trường nguy hiểm đủ khiến cả Pod không đạt

Pod có bốn containers compliant và một init container `privileged` vẫn có thể bị từ chối. PSS đánh giá toàn Pod, không “lấy trung bình điểm” theo số containers.

### 15.3. Đường sửa đúng

Loại bỏ nhu cầu quyền nguy hiểm bằng thay đổi kiến trúc/chạy non-root, dùng PVC/`emptyDir` thay hostPath nếu phù hợp, drop capabilities, dùng seccomp default và explicit volume permissions. Chỉ xin ngoại lệ khi thực sự không thể thay, với owner, scope và expiry.

## 16. PSA không thay các lớp kiểm soát khác

| Lớp | PSA làm gì | Phải bổ sung bằng gì |
|---|---|---|
| Image supply chain | Không xác minh signer/digest/SBOM của image | Signature/provenance validation, SBOM/CVE/secret scan |
| Runtime syscalls | Kiểm vài `securityContext` values | Kubelet/CRI seccomp, AppArmor/SELinux profile enforcement |
| Privileges | Kiểm Pod spec theo PSS | Non-root runtime test, capabilities audit, node hardening |
| Network | Không tự tạo NetworkPolicy | Egress/ingress policy và CNI enforcement |
| Secrets | Không tự bảo vệ credential trong image/logs | Secret manager, RBAC, rotation, redaction |
| Tenant isolation | Không xét user ID/data ownership trong app | Application authorization và storage access controls |
| Availability | Không giới hạn CPU/memory, không bảo đảm replicas | ResourceQuota, requests/limits, PDB/HPA, SLO |
| Audit | Có annotation theo `audit` mode | API audit policy, log pipeline, alerting |
| Namespace governance | Chỉ đọc labels/config | RBAC, GitOps, admission kiểm namespace metadata |

### 16.1. PSA PASS không là bảo đảm CVE-free

Một image chứa CVE critical vẫn có thể PASS Restricted nếu PodSpec tuân PSS. Scan/patch image và runtime policies phải tồn tại riêng. Ngược lại, image ký đúng digest không bù cho Pod `privileged: true`.

### 16.2. PSA không mã hóa dữ liệu hay giới hạn egress

Một container non-root có network access rộng vẫn có thể làm rò dữ liệu mà nó được quyền đọc. Các controls thêm như egress NetworkPolicy, TLS và application-level authorization vẫn quan trọng.

## 17. Đọc warnings, Forbidden responses và audit annotations

### 17.1. `warn` xuất hiện như thế nào?

Một `kubectl` client hoặc tool hỗ trợ Kubernetes API warning headers có thể hiển thị nội dung tương tự:

~~~text
Warning: would violate PodSecurity "restricted:v1.34":
  allowPrivilegeEscalation != false
  unrestricted capabilities
  runAsNonRoot != true
~~~

Đây là **mẫu minh họa**, không phải log đã lấy từ cluster thật. Warnings nói các trường nào vi phạm target PSS checks, không tự ngăn API request nếu `enforce` ở mức yếu hơn. Output thay đổi theo version, resource type và admission path.

### 17.2. Khi `enforce` từ chối

Ví dụ **giả**:

~~~text
Error from server (Forbidden): pods "unsafe-training-fixture"
is forbidden: violates PodSecurity "baseline:v1.34":
  privileged
  host namespaces
  hostPath volumes
~~~

HTTP/API status chính xác và thông điệp có thể khác. Phải đọc **PodSecurity violation details** và tách khỏi RBAC `Forbidden` (không có quyền tạo Pod), resource quota, namespace termination hoặc webhook rejection.

### 17.3. `audit` gắn vào API audit event

Với PSA audit mode, log API audit có thể có annotations:

~~~json
{
  "auditID": "FAKE-AUDIT-ID",
  "objectRef": {
    "resource": "pods",
    "namespace": "training-psa",
    "name": "demo"
  },
  "annotations": {
    "pod-security.kubernetes.io/audit-violations": "would violate PodSecurity \"restricted:v1.34\": allowPrivilegeEscalation != false"
  }
}
~~~

Trong production phải xem **Kubernetes API audit event** từ audit pipeline phù hợp, không chỉ `kubectl get events`. Trường annotation/format tùy version; mock trên không có giá trị điều tra sự cố.

### 17.4. Audit event có thể có annotations khác

Theo API audit reference, những annotations liên quan có thể gồm:

- `pod-security.kubernetes.io/audit-violations`.
- `pod-security.kubernetes.io/enforce-policy`.
- `pod-security.kubernetes.io/exempt` (trong bối cảnh exemption).

Không coi sự vắng mặt `audit-violations` là “mọi Pod compliant”: request có thể nằm ngoài phạm vi, được exempt, bị drop bởi audit policy/collection hoặc workload không tạo lại Pod.

### 17.5. Chứng cứ an toàn

Audit records có thể chứa username, namespace, resource name, PodSpec, labels/annotations hoặc metadata nhạy cảm. Không in raw request objects chứa credentials, Secret `data` hay token. Dùng annotation reason, request ID, resource IDs, time và minimal context được redacted.

## 18. Những nguyên nhân lỗi dễ bị nhầm là PSA

| Lỗi quan sát | Có thể do | Cách phân biệt |
|---|---|---|
| `Forbidden` khi tạo Pod | RBAC hoặc PSA hoặc webhook | API error message và Kubernetes audit |
| `FailedCreate` ở ReplicaSet | PSA chặn Pod, quota, admission khác | ReplicaSet events + error reason |
| `Pending` | Scheduler, resource shortage, PVC, affinity | Pod conditions/events; PSA đã nhận Pod |
| `ImagePullBackOff` | Registry auth/TLS/image reference | Image pull events, PSA không kiểm image content |
| `CrashLoopBackOff` | App/runtime/volume/permissions | Container logs, exit reason, node/CRI info |
| `Permission denied` lúc chạy | DAC, AppArmor/SELinux, seccomp, fs permissions | Node/runtime audit, UID/GID/caps |
| Không thấy warn output | Client không hiển thị, request exempt, mode chưa bật | Namespace/defaults, API warnings, audit |
| Không thấy audit record | Audit policy/pipeline thiếu, request exempt | Audit config, exemptions, collector status |
| Deployment tạo được nhưng 0 Ready | Pod creation bị deny hoặc Pod scheduling/start lỗi | ReplicaSet events + Pod list |
| HPA scale nhưng không có Pod mới | Pod admission deny, scheduling/quota | HPA/ReplicaSet events và audit |

### 18.1. Không phân tích chỉ bằng HTTP status code

Kubernetes admission/RBAC cùng có thể trả `403 Forbidden`. Cần so error text, API audit user, `objectRef`, `responseStatus`, policy version và resource name. Một nguyên nhân có thể xuất hiện cùng nguyên nhân khác; remediation phải theo evidence.

### 18.2. `Pod Running` không chứng minh admission posture hiện tại

Pod có thể được chấp nhận **trước** khi namespace nâng enforce. Vì vậy running noncompliant Pods là một loại debt cần được đo và loại bỏ qua rollout có kiểm soát; không hạ nhãn để “làm metric xanh”.

## 19. Observability: đo đúng những gì PSA đang làm

### 19.1. Kube-apiserver metrics liên quan

Các metrics được Kubernetes tài liệu hóa gồm:

| Metric | Nội dung | Cần hiểu đúng |
|---|---|---|
| `pod_security_evaluations_total` | Số lần đánh giá policy theo các dimensions metric được cung cấp | Không đồng nghĩa số Pod bị từ chối hay số Pod đang chạy |
| `pod_security_exemptions_total` | Requests được exempt khỏi PSA | Tăng bất thường là tín hiệu quản trị cần xem |
| `pod_security_errors_total` | Lỗi cản trở quá trình đánh giá bình thường | Không gộp chung với violation count |

Prometheus labels và metric availability phụ thuộc Kubernetes version/control-plane monitoring. **Không giả định mọi managed cluster cấp quyền scrape metric kube-apiserver cho app team**.

### 19.2. Hai lớp số liệu

**Admission control-plane:** mode/version theo namespace, evaluations, exemptions, errors, violations và denied requests.

**Running workload posture:** số Pods đang chạy không đạt target PSS, privileged host access, violations theo owner, rollout blocked và số workloads chưa migrate.

Một dashboard chỉ đếm `enforce rejects` có thể “xanh” dù mọi Pod đang chạy được tạo trước policy change hoặc tất cả requests đi qua exemptions.

### 19.3. Các SLO/alerts hữu ích

- Tỷ lệ Pod `FailedCreate` do PSA trong namespaces enforce.
- Namespace enforce label giảm từ Restricted xuống Baseline/Privileged ngoài approval.
- Số audit violations theo team và policy version tăng bất thường.
- Exemptions mới hoặc usage của `runtimeClasses` exempt.
- GitOps policy drift: namespaces không có effective controls theo organizational baseline.
- Pod creations bị deny sau rollout/deployment update.
- API audit ingestion failures hoặc `pod_security_errors_total` tăng.
- Pod readiness/replica availability giảm sau nâng enforce.

Không biến việc có một violation warning thành sự cố Sev-1 ngay lập tức; ưu tiên theo mức đặc quyền, khả năng khai thác, exposure và ảnh hưởng dịch vụ.

### 19.4. Bảo mật audit logs

Kubernetes API audit data có thể chứa thông tin tài khoản và Pod metadata; chỉ thu những fields cần, áp quyền đọc chặt, retention, encryption và redaction. Không gửi nguyên audit log chứa raw tokens/Secret object data vào tài liệu học.

## 20. Lộ trình chuyển đổi an toàn sang `enforce=restricted`

### 20.1. Trước khi nâng policy

1. **Inventory:** namespace, owners, running Pods, controllers, init/sidecars, hostPath, privileged, SELinux/seccomp.
2. **Effective policy:** xác định labels, defaults, exemptions và PSS versions.
3. **Quan sát:** bật `warn/audit` mục tiêu (theo approval) và kiểm pipeline.
4. **Backlog:** phân loại violations theo nguồn manifest, owner, mức rủi ro.
5. **Remediation:** sửa Dockerfiles, non-root images, volume mounts và securityContext.
6. **Test:** server dry-run và integration/staging với cùng API server policy version.
7. **Canary:** áp enforce Restricted cho namespace/workload lab tương đương, đo errors.
8. **Change window:** nâng policy ở production theo change-control và rollback strategy.
9. **Verify:** kiểm Pods tạo lại, rollout, HPA, CronJob, persistence/backup.
10. **Handover:** ghi exception debt, monitoring, incident owner và lịch PSS version nâng kế tiếp.

### 20.2. Quy trình minh họa

~~~mermaid
flowchart TD
  INV["Inventory workloads and current PSA defaults"] --> OBS["warn/audit at target Restricted"]
  OBS --> TRIAGE["Classify violations by owner and PSS field"]
  TRIAGE --> FIX["Fix app/image/manifest; minimize exceptions"]
  FIX --> DRY["Server-side dry-run and staging tests"]
  DRY --> OK{"Ready for enforce?"}
  OK -->|"Không"| FIX
  OK -->|"Có"| CAN["Canary enforce Restricted"]
  CAN --> SLO{"Pods recreate and service SLO pass?"}
  SLO -->|"Không"| ROLLBACK["Investigate/rollback approved changes"]
  SLO -->|"Có"| PROMOTE["Promote enforce with version pin"]
  PROMOTE --> MON["Audit, monitor, verify recovery scenarios"]
~~~

### 20.3. Không nâng enforce trước khi kiểm CronJobs

CronJob chỉ tạo Job/Pod khi có schedule; một việc batch chạy hàng tuần có thể thất bại lần đầu sau policy change. Phải inventory và dry-run Pod templates của batch jobs, scheduled tasks, migrations, hooks và autoscalers, không chỉ Deployments có traffic liên tục.

### 20.4. Phân tích rollout failure

Nếu deployment update bị kẹt vì PSA:

- Đọc reason, không giả định lỗi registry/network.
- Giữ ReplicaSet/Pod spec và policy version làm bằng chứng.
- Khôi phục known-good manifest đã compliant nếu có.
- Sửa fields vi phạm theo PSS, thử lại trên staging.
- Không tắt `enforce` cả namespace để cứu một workload trừ khi có risk approval rõ ràng và kế hoạch thay thế.

## 21. Quy tắc lab: dữ liệu giả và namespace được phép

### 21.1. Môi trường thực hành

Các lab A/B/E/F/H chỉ dùng **Python standard library, cấu hình giả trong bộ nhớ**. Lab C xem metadata từ Kubernetes cluster test **đã cấp quyền**. Lab D thử server dry-run chỉ ở **namespace lab có approval**. Lab G là diễn tập tình huống.

Mọi kết quả phải ghi `PASS`, `FAIL` hoặc `NOT_EXECUTED` với phạm vi rõ. Một fixture PASS không chứng minh Kubernetes API server hoặc PSS version thực tế đã enforce.

### 21.2. Không được làm

- Không thay labels namespace production để “thử”.
- Không tạo `privileged` Pod, hostPID, hostNetwork hoặc hostPath trên node.
- Không xin `cluster-admin` hoặc exempt controller identity để làm lab pass.
- Không chỉnh API server PodSecurityConfiguration, kubelet hay admission plugin.
- Không tắt validating webhooks, PSS hoặc control-plane audit pipeline.
- Không xóa/rollout tất cả Pods, Deployments hoặc PVCs để “dọn”.
- Không sao chép kubeconfig/token hay dữ liệu Secret vào code/log.
- Không dùng `--dry-run=client` rồi tuyên bố đã được **PSA server** đánh giá.

### 21.3. Tách kết quả kiểm thử

| Phép kiểm | Có thể chứng minh | Không chứng minh |
|---|---|---|
| Python fixture | Logic được lập trình trong bài | Behavior PSA thật |
| YAML review | Thiết kế manifest | Admission server thực thi |
| `kubectl get` | Metadata trong phạm vi quyền | Runtime profiles đang enforce |
| `kubectl label --dry-run=server` | Server đánh giá thay nhãn thế nào | Namespace thực được sửa hay Pods được thay |
| `kubectl create --dry-run=server` | Admission kiểm thử một Pod request | Pod đã được schedule hay chạy |
| API audit event | Tín hiệu PSA theo audit configuration | Toàn bộ running Pods compliant |
| Integration test | App/Pod chạy dưới policy test | Không còn CVE trong image/app |

## 22. Lab A — Mô phỏng ba chế độ `enforce`, `audit`, `warn`

### 22.1. Mục tiêu

Pod có thể PASS Baseline nhưng FAIL Restricted và vẫn được chấp nhận nếu `enforce=baseline`, trong khi `warn/audit=restricted` đưa ra signals. Script **không gọi cluster**.

### 22.2. Python fixture

~~~python
# Python 3 standard library only; KHÔNG PHẢI PSA engine.
PSS = {
    "privileged": set(),
    "baseline": {"privileged", "hostPID", "hostPath"},
    "restricted": {
        "privileged", "hostPID", "hostPath",
        "missingNonRoot", "missingSeccomp",
        "missingDropAll", "allowPrivilegeEscalation",
    },
}
pod = {
    "name": "legacy-web",
    "violations": {"missingNonRoot", "missingSeccomp"},
}
modes = {
    "enforce": "baseline",
    "audit": "restricted",
    "warn": "restricted",
}

def evaluate(pod_data, policies):
    results = {}
    for mode in ("enforce", "audit", "warn"):
        level = policies[mode]
        violations = sorted(pod_data["violations"] & PSS[level])
        results[mode] = {"level": level, "violations": violations}
    results["admitted_by_fixture"] = not bool(results["enforce"]["violations"])
    results["warning"] = bool(results["warn"]["violations"])
    results["audit_annotation"] = bool(results["audit"]["violations"])
    return results

result = evaluate(pod, modes)
assert result["admitted_by_fixture"] is True
assert result["warning"] is True
assert result["audit_annotation"] is True

stronger = dict(modes, enforce="restricted")
strict_result = evaluate(pod, stronger)
assert strict_result["admitted_by_fixture"] is False
assert strict_result["enforce"]["violations"] == [
    "missingNonRoot", "missingSeccomp"
]
print("BASELINE_ENFORCE:", result)
print("RESTRICTED_ENFORCE:", strict_result)
~~~

### 22.3. Kết quả mong đợi

Ban đầu `admitted_by_fixture=True`, `warning=True`, `audit_annotation=True`. Khi đổi `enforce` sang Restricted, `admitted_by_fixture=False`. Script là **giả lập**, không thể chứng minh Pod chạy trong Kubernetes thật.

### 22.4. Câu hỏi

1. Vì sao `warn=restricted` không đủ chặn Pod thiếu `runAsNonRoot`?
2. Khi `enforce=baseline` nhưng `audit=restricted`, đội nào giám sát audit?
3. `enforce=privileged` cùng `warn=restricted` có nên là production target lâu dài không?
4. Nếu validating webhook khác reject request, kết quả tổng thể có giống `admitted_by_fixture`?

## 23. Lab B — Kiểm tra namespace labels và policy version

### 23.1. Mục tiêu

Tự kiểm sáu namespace labels, invalid level, version chưa pin và `latest`. Lab này không cần thư viện YAML hoặc Kubernetes cluster.

### 23.2. Python fixture

~~~python
PREFIX = "pod-security.kubernetes.io/"
MODES = ("enforce", "audit", "warn")
LEVELS = {"privileged", "baseline", "restricted"}
labels = {
    PREFIX + "enforce": "baseline",
    PREFIX + "enforce-version": "v1.34",
    PREFIX + "audit": "restricted",
    PREFIX + "audit-version": "v1.34",
    PREFIX + "warn": "restricted",
    PREFIX + "warn-version": "v1.34",
}

def check_namespace_labels(values):
    findings = []
    for mode in MODES:
        level = values.get(PREFIX + mode)
        version = values.get(PREFIX + mode + "-version")
        if level not in LEVELS:
            findings.append(mode + ":MISSING_OR_INVALID_LEVEL")
        if version is None:
            findings.append(mode + ":VERSION_NOT_PINNED")
        elif version == "latest":
            findings.append(mode + ":LATEST_VERSION_DRIFT_REVIEW")
        elif not (version.startswith("v1.") and version[3:].isdigit()):
            findings.append(mode + ":BAD_VERSION_FORMAT")
    return findings

assert check_namespace_labels(labels) == []
missing = dict(labels)
del missing[PREFIX + "warn-version"]
assert check_namespace_labels(missing) == ["warn:VERSION_NOT_PINNED"]
latest = dict(labels, **{PREFIX + "audit-version": "latest"})
assert check_namespace_labels(latest) == [
    "audit:LATEST_VERSION_DRIFT_REVIEW"
]
print("LAB_B_PASS_LABEL_FORMAT_FIXTURE")
~~~

### 23.3. Giới hạn quan trọng

Script chỉ kiểm **format theo policy lab**, không truy vấn PSS thật, cluster defaults, exemptions hoặc version support. Chuỗi `v1.99` có thể qua regex nhưng Kubernetes cluster đang dùng không hỗ trợ. Lúc triển khai thật cần kiểm tra API server version.

### 23.4. Bài tập

Thay `enforce=restricted` nhưng `warn/audit=baseline`. Pod chỉ vi phạm Restricted có thể bị enforce từ chối nhưng warnings/audit mode Baseline **không báo cùng vi phạm**. Vì vậy quan sát cần theo đúng level và version mục tiêu.

## 24. Lab C — Quan sát cấu hình PSA bằng lệnh Kubernetes chỉ đọc

### 24.1. Điều kiện và phạm vi

Chỉ dùng kubeconfig đã được tổ chức cấp cho **cluster/namespace training**. Các lệnh chỉ `get` metadata, không đọc Secret contents, không sửa namespace và không cần `pods/exec`. Nếu không có Kubernetes lab, ghi `NOT_EXECUTED`.

### 24.2. Kiểm tra client/server versions

~~~bash
kubectl version --client
kubectl version
~~~

Lệnh thứ hai có thể cần quyền truy cập discovery của API server; chỉ thực hiện nếu được cấp quyền. Output là dữ kiện về client/server, không bảo đảm default config PSS.

### 24.3. Đọc nhãn namespace

~~~bash
kubectl get namespace training-psa --show-labels

kubectl get namespace training-psa \
  -o jsonpath='{.metadata.labels.pod-security\.kubernetes\.io/enforce}{"\n"}'

kubectl get namespaces --selector='!pod-security.kubernetes.io/enforce'
~~~

Đường JSONPath có escape cho dấu chấm là ví dụ về cú pháp `kubectl jsonpath`; client variants có thể xử lý escaping khác. Nếu kết quả trống, kiểm tra bằng `kubectl get ns training-psa -o json` và xem **metadata.labels** đã redacted phù hợp, không tự suy namespace không enforce.

### 24.4. Xem PodSpec và controllers

~~~bash
kubectl -n training-psa get pods -o wide
kubectl -n training-psa get deployments,replicasets,jobs,cronjobs
kubectl -n training-psa get events --sort-by=.lastTimestamp
~~~

`get events` có thể chứa object names, internal paths và messages nhạy cảm; không đăng nguyên output lên public ticket. Một số clusters giới hạn quyền xem controller/events; không xin quyền cao hơn chỉ để lab pass.

### 24.5. Cách đọc kết quả

| Quan sát | Có thể suy | Chưa được suy |
|---|---|---|
| Namespace `enforce=baseline` | Nhãn yêu cầu baseline | Mọi running Pods đều compliant |
| Không có enforce label | Không set explicit enforce | Cluster default = privileged |
| `warn=restricted` | Client có thể nhận cảnh báo Restricted | Pod bị chặn bởi warn |
| Deployment Ready 0/2 | Pod không phục vụ đủ replicas | PSA là nguyên nhân duy nhất |
| Không có Kubernetes Event | Chưa thấy event theo quyền/retention | API audit không có violation |
| Pod có `RuntimeDefault` | PodSpec đã khai seccomp | Kernel filter cụ thể đã được xác minh |

### 24.6. Câu hỏi

1. Làm sao biết effective policy nếu label trống mà không được xem control-plane defaults?
2. Một Deployment hiện có 2 Pods chạy có chứng minh nó vẫn scale-out được sau nâng enforce không?
3. Vì sao `kubectl get events` không thay được API audit logs?

## 25. Lab D — Server-side dry-run trước khi nâng enforce

### 25.1. Điều kiện

Chỉ thực hiện ở **cluster test, namespace `training-psa` đã được Platform phê duyệt**. Cần quyền read/patch Namespace cho việc thử thay label (dù là dry-run) và create Pod để thử admission. Nếu không có, ghi `NOT_EXECUTED`. Không tìm cách nâng quyền, không đổi production.

### 25.2. Dry-run namespace label

~~~bash
# MẪU BASH: không ghi thay đổi vào API datastore.
# Chỉ dùng namespace test đã được xác nhận đúng context.
kubectl config current-context

kubectl label --dry-run=server --overwrite \
  namespace training-psa \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=v1.34
~~~

Khi thêm/thay enforce labels, API server có thể cảnh báo nếu **Pods hiện tại** không tuân mức/phiên bản mới. Lệnh dry-run **không làm namespace đổi nhãn**, không xóa Pod. Bản v1.34 chỉ phù hợp nếu cluster hỗ trợ; thay theo version đã được Platform duyệt.

### 25.3. Dry-run một Pod tối thiểu

~~~bash
# BASH/HEREDOC — server-side admission check nhưng không tạo Pod.
kubectl -n training-psa create --dry-run=server -f - <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: psa-compliant-dryrun
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: pause
      image: registry.k8s.io/pause:3.10
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
YAML
~~~

Lệnh này **không kéo image hay chạy container** khi dry-run được API server hỗ trợ đúng. Vì Namespace có thể vẫn đang `enforce=baseline`, Pod được kiểm theo **policy đang hiệu lực tại thời điểm request**, **không phải** Restricted chỉ vì lệnh `kubectl label --dry-run=server` trước đó đã PASS. Để thử thực tế Restricted, dùng namespace test đã **thật sự** được tạo/cấu hình Restricted bởi owner được phép hoặc dùng một admission simulation riêng đã được quản trị.

### 25.4. Negative test an toàn bằng dry-run

Nếu namespace test thực sự đang `enforce=restricted` và có approval, có thể gửi **chỉ dry-run** một manifest thiếu `runAsNonRoot`/`seccompProfile` để xem rejection. Không cần chứa privileged/hostPath hoặc chạy syscall nguy hiểm. Ví dụ Pod **cố ý không đạt**:

~~~yaml
# CHỈ GỬI VỚI --dry-run=server TRONG LAB; KHÔNG APPLY.
apiVersion: v1
kind: Pod
metadata:
  name: psa-negative-fixture
  namespace: training-psa
spec:
  containers:
    - name: pause
      image: registry.k8s.io/pause:3.10
~~~

Lệnh tạo negative Pod không được cung cấp dạng `kubectl apply` để tránh accidental deployment. Chỉ dùng manifest để phân tích hoặc đưa vào `kubectl create --dry-run=server -f -` sau khi **xác minh context/namespace/test quyền**.

### 25.5. Giới hạn của server dry-run

- Admission/validation xảy ra trên server; không ghi object nếu dry-run được xử lý đúng.
- Mutating/validating webhooks có thể được gọi theo semantics dry-run; webhook được cấu hình đúng phải khai báo `sideEffects` tương thích.
- Nó không khẳng định Pod sẽ schedule, image pull, mount volume, chạy thành công hoặc giữ availability sau rollout.
- Một dry-run Namespace label và một dry-run Pod là **hai request độc lập**; request thứ hai không tự dùng labels giả của request thứ nhất.
- `--dry-run=client` chủ yếu là client-side generation/validation, **không thay server admission**.
- Không dùng API client/namespace production để giả lập nếu có rủi ro side effects từ webhooks.

### 25.6. Evidence cần nộp

Chỉ ghi tên context đã được redacted, namespace lab, PSS level/version đang hiệu lực, result `ALLOWED/DENIED`, warning reason không chứa secrets và trạng thái `NOT_EXECUTED` nếu thiếu quyền.

## 26. Lab E — Mô phỏng Deployment được nhận nhưng Pod bị chặn

### 26.1. Mục tiêu

Minh họa hai admission requests khác nhau. Không triển khai Deployment thực và không tạo Pod.

### 26.2. Python fixture

~~~python
requests = [
    {
        "resource": "deployments",
        "name": "legacy-web",
        "templateViolatesRestricted": True,
    },
    {
        "resource": "pods",
        "name": "legacy-web-xyz",
        "templateViolatesRestricted": True,
    },
    {
        "resource": "pods",
        "name": "fixed-web-abc",
        "templateViolatesRestricted": False,
    },
]

def simulate_psa_request(request):
    violating = request["templateViolatesRestricted"]
    if request["resource"] == "deployments":
        return {
            "accepted_by_psa_fixture": True,
            "warning": violating,
            "audit": violating,
            "enforce_checked_on_template": False,
        }
    return {
        "accepted_by_psa_fixture": not violating,
        "warning": violating,
        "audit": violating,
        "enforce_checked_on_template": True,
    }

results = [simulate_psa_request(item) for item in requests]
assert results[0]["accepted_by_psa_fixture"] is True
assert results[0]["warning"] is True
assert results[0]["enforce_checked_on_template"] is False
assert results[1]["accepted_by_psa_fixture"] is False
assert results[2]["accepted_by_psa_fixture"] is True
print(results)
~~~

### 26.3. Bài học

`kubectl apply deployment` thành công không chứng minh Pod creation sẽ thành công. ReplicaSet controller tạo Pod request riêng và có thể bị `enforce` reject. Theo dõi controller events/conditions chứ không chỉ GitOps sync status.

### 26.4. Điều fixture không mô phỏng

Đây không phải mô phỏng đầy đủ ReplicaSet/Job controller, API admission order, webhook/RBAC, PSS policy version hoặc các exemptions. Một validating webhook **khác** có thể chặn Deployment template ngay khi apply, nên không khẳng định Deployment luôn PASS ở mọi cluster.

## 27. Lab F — Phân loại Kubernetes API audit-violation fixture

### 27.1. Mục tiêu

Nhận diện audit annotations đúng nguồn và phân biệt warning trên client với API audit event. Lab sử dụng Python dict giả, không đọc control-plane logs thật.

### 27.2. Python fixture

~~~python
# Fake audit events; no production API tokens or raw request bodies.
events = [
    {
        "id": "req-1",
        "verb": "create",
        "objectRef": {"resource": "pods", "namespace": "training"},
        "annotations": {
            "pod-security.kubernetes.io/audit-violations":
                'would violate PodSecurity "restricted:v1.34": runAsNonRoot != true',
            "pod-security.kubernetes.io/enforce-policy": "baseline:v1.34",
        },
    },
    {
        "id": "req-2",
        "verb": "create",
        "objectRef": {"resource": "pods", "namespace": "training"},
        "annotations": {
            "pod-security.kubernetes.io/enforce-policy": "restricted:v1.34",
        },
    },
    {
        "id": "req-3",
        "verb": "create",
        "objectRef": {"resource": "pods", "namespace": "system"},
        "annotations": {
            "pod-security.kubernetes.io/exempt": "namespace",
        },
    },
]

VIOLATIONS_KEY = "pod-security.kubernetes.io/audit-violations"
EXEMPT_KEY = "pod-security.kubernetes.io/exempt"

def classify(event):
    annotations = event.get("annotations") or {}
    if EXEMPT_KEY in annotations:
        return "EXEMPT_REQUEST_REVIEW"
    if VIOLATIONS_KEY in annotations:
        return "PSS_AUDIT_VIOLATION"
    return "NO_AUDIT_VIOLATION_ANNOTATION"

results = {item["id"]: classify(item) for item in events}
assert results == {
    "req-1": "PSS_AUDIT_VIOLATION",
    "req-2": "NO_AUDIT_VIOLATION_ANNOTATION",
    "req-3": "EXEMPT_REQUEST_REVIEW",
}
print("LAB_F_PASS", results)
~~~

### 27.3. Giới hạn bắt buộc

`NO_AUDIT_VIOLATION_ANNOTATION` không chứng minh Pod hoàn toàn an toàn. Có thể event bị cấu hình thiếu, request không thuộc phạm vi, miễn trừ, audit collector drop hoặc chỉ xuất những policy-specific fields khác. Không lấy JSON mock làm evidence control-plane.

### 27.4. Câu hỏi

1. Một `Forbidden` từ RBAC có chắc sẽ có `audit-violations` không?
2. `kubectl get events` có tương đương API audit annotation không?
3. Nếu exemption bỏ qua cả enforce/audit/warn, tổ chức cần đo gì ngoài violations?

## 28. Lab G — Tabletop nâng `enforce` và mất khả năng tự phục hồi

### 28.1. Kịch bản giả

~~~text
08:00 Namespace payments có 4 Pods legacy đang Running.
08:15 Security thấy warn/audit Restricted violations: non-root, seccomp.
08:30 Team chưa sửa Deployment template nhưng đổi enforce=restricted.
08:45 Hệ thống vẫn 4/4 Ready, release dashboard xanh.
10:00 Node drain có kế hoạch, ReplicaSet cần tạo 2 Pods mới.
10:01 PSA reject Pod creates do template vẫn vi phạm Restricted.
10:05 Deployment chỉ còn 2/4 Ready, SLO bắt đầu lỗi.
10:10 Ops muốn gỡ toàn bộ PSA labels để service phục hồi.
~~~

Không chạy drain, scale hoặc patch namespace ngoài thực tế. Đây là diễn tập.

### 28.2. Vai trò

| Vai | Trách nhiệm |
|---|---|
| App owner | Sửa image/container runtime cho non-root và seccomp |
| SRE | Rollout/ReplicaSet events, availability, failover testing |
| Security | Triage violations, quyết định controls được phép |
| Platform | Namespace labels, admission defaults, exception policy |
| Release owner | Canary/rollback của image và policy versions |
| Incident lead | Severity, communication, evidence, recovery |

### 28.3. Quyết định khuyến nghị

1. Dừng rollout/drain tiếp theo khi có dấu hiệu chặn Pod creations.
2. Ghi audit IDs, namespace labels, current enforce-version, ReplicaSet/Deployment images và affected Pod templates.
3. Kiểm tra lý do Pod creation `Forbidden` có thật do PSA hay quota/webhook/RBAC.
4. Nếu có known-good **Restricted-compliant** image/Pod template, rollout lại bản đó theo change policy.
5. Nếu chưa có, thực hiện risk-approved containment/rollback **nhỏ nhất** với owner/expiry; tránh hạ toàn cluster hoặc miễn trừ controllers.
6. Sửa manifest và test positive/negative cases trong namespace Restricted lab.
7. Tăng replicas, diễn tập node replacement và kiểm tra SLO sau remediation.
8. Bổ sung kiểm tra rollout readiness vào future policy change gate.

### 28.4. Điều cần nộp

Một bảng timeline/decision:

~~~text
Time | Request type | PSS level/version | Pod status |
Cause hypothesis | Evidence | Containment |
Approval | Remediation | Runtime verification | Residual risk
~~~

### 28.5. Câu hỏi

1. Vì sao 4/4 Ready lúc 08:45 không chứng minh khả năng phục hồi?
2. Việc sửa Deployment template hiện tại có tạo lại Pod mới qua enforce không?
3. Nếu cần ngoại lệ, vì sao không exempt ReplicaSet controller?
4. Cần kiểm CronJob, StatefulSet hay Jobs trước policy change như thế nào?

## 29. Lab H — Mô phỏng rủi ro exemption

### 29.1. Mục tiêu

Hiểu ba exemption dimensions và vì sao một controller exemption có blast radius lớn. Lab **không truy cập** kube-apiserver.

### 29.2. Python fixture

~~~python
exemptions = {
    "usernames": {"system:serviceaccount:system:example-controller"},
    "runtimeClasses": {"trusted-special-runtime"},
    "namespaces": {"system-maintenance"},
}

requests = [
    {"id": "a", "user": "alice", "namespace": "payments", "runtimeClass": None},
    {"id": "b", "user": "alice", "namespace": "system-maintenance", "runtimeClass": None},
    {"id": "c", "user": "bob", "namespace": "payments", "runtimeClass": "trusted-special-runtime"},
    {
        "id": "d",
        "user": "system:serviceaccount:system:example-controller",
        "namespace": "payments",
        "runtimeClass": None,
    },
]

def exemption_reasons(request, policy):
    reasons = []
    if request["user"] in policy["usernames"]:
        reasons.append("USERNAME")
    if request["namespace"] in policy["namespaces"]:
        reasons.append("NAMESPACE")
    if request["runtimeClass"] in policy["runtimeClasses"]:
        reasons.append("RUNTIMECLASS")
    return reasons

observed = {r["id"]: exemption_reasons(r, exemptions) for r in requests}
assert observed == {
    "a": [],
    "b": ["NAMESPACE"],
    "c": ["RUNTIMECLASS"],
    "d": ["USERNAME"],
}
print("LAB_H_EXEMPTION_FIXTURE", observed)
~~~

### 29.3. Giải thích

Đối với request được exempt, ba mode PSA **đều bị bỏ qua** theo cơ chế exemption. Tuy nhiên Python fixture không mô phỏng authentication, impersonation, controller request principals, RuntimeClass API semantics hoặc cluster audit logging.

### 29.4. Bài tập quản trị

- Một user có quyền tạo Pod và chọn `runtimeClassName: trusted-special-runtime` thì có thể phát sinh lối vượt PSA nào?
- Exempt một namespace chứa nhiều ứng dụng có thể ảnh hưởng phạm vi nào?
- Exempt username của controller tạo Pods thay người dùng có nguy hiểm hơn exempt username human developer trong Pod trực tiếp không?
- Nên dùng monitoring nào khi `audit-violations` vắng trên exempt requests?

## 30. Lab I — So sánh hai policy versions trước upgrade

### 30.1. Mục tiêu

Diễn tập sự khác nhau giữa một bộ PSS checks đã pin và bộ mới sau upgrade; **không cần lấy tài liệu policy thật của cluster** và không đổi API server.

### 30.2. Python fixture

~~~python
# Example only: fake rule IDs, NOT actual Kubernetes v1.34/v1.35 changes.
policy_old = {"noPrivileged", "noHostPath", "nonRoot", "seccomp"}
policy_new = policy_old | {"approvedSysctlListChange", "newVolumeFieldReview"}

workload = {
    "name": "legacy-writer",
    "violations": {"newVolumeFieldReview"},
}

def policy_failures(pod, rules):
    return sorted(pod["violations"] & rules)

old_fail = policy_failures(workload, policy_old)
new_fail = policy_failures(workload, policy_new)
assert old_fail == []
assert new_fail == ["newVolumeFieldReview"]
print("OLD_POLICY_ERRORS:", old_fail)
print("NEW_POLICY_ERRORS:", new_fail)
print("LAB_I_VERSION_DELTA_FIXTURE_ONLY")
~~~

### 30.3. Rút kinh nghiệm

Từ một version cũ PASS đến version mới FAIL là tình huống có thể xảy ra khi PSS phát triển. Nhưng **`newVolumeFieldReview` và `approvedSysctlListChange` hoàn toàn là tên giả**, không có nghĩa Kubernetes đã thêm chính các rules đó ở v1.35. Cần xem PSS diff/release notes đúng cluster version và chạy warn/audit/dry-run.

### 30.4. Làm sao dùng lab trong upgrade plan?

1. Pin versions hiện tại trong namespaces quan trọng.
2. Xác định target minor Kubernetes và PSS.
3. Xem thay đổi thực của các checks; gắn owner cho nhóm workloads liên quan.
4. Thu warning/audit ở target version.
5. Fix non-compliant templates và test scale/rollout trong staging.
6. Nâng enforce-version theo change window, không chỉ sửa `latest` tự động.

## 31. Runbook khi Pod tạo mới bị PSA từ chối

### 31.1. Phân luồng điều tra

~~~mermaid
flowchart TD
  ERR["Pod/ReplicaSet creation fails"] --> RB{"API denied? Forbidden?"}
  RB -->|"Không"| OTHER["Check scheduler, image, quota, PVC, runtime"]
  RB -->|"Có"| MSG{"Error states violates PodSecurity?"}
  MSG -->|"Không"| AUTH["Review RBAC and other admission webhooks"]
  MSG -->|"Có"| POL["Read namespace enforce level/version/defaults/exemption"]
  POL --> FIELD["Identify PSS fields causing denial"]
  FIELD --> FIX{"Can fix manifest/image?"}
  FIX -->|"Có"| REPAIR["Non-root, seccomp, capabilities, volumes, etc."]
  FIX -->|"Không"| EX["Risk-approved scoped exception design"]
  REPAIR --> TEST["Server dry-run / staging / canary"]
  EX --> TEST
  TEST --> READY{"Pod recreation and SLO pass?"}
  READY -->|"Có"| CLOSE["Record evidence and close"]
  READY -->|"Không"| ERR
~~~

### 31.2. Thu thập evidence tối thiểu

~~~text
Incident/Change ID:
Cluster context, namespace:
Effective enforce/audit/warn levels and versions:
API server version and admission defaults known?:
Resource type requested (Pod/Deployment/Job):
Pod UID (nếu tồn tại) / request audit ID:
ServiceAccount/controller identity:
Image digest, workload owner:
PSS violation reason fields (redacted):
Other RBAC/webhook/quota errors:
ReplicaSet/Job controller events:
Ready/desired replicas, user-facing SLO:
Approved fix/rollback and verifier:
~~~

Không dán full Pod request body nếu chứa Secret data/token, credentials trong env hoặc internal sensitive URLs.

### 31.3. Khoanh vùng lỗi và impact

Nếu Pod bị từ chối khi tạo, Pod thường **không có object để `kubectl describe pod NAME`**; tra controller events và audit event request. Nếu Deployment resource được tạo, xem ReplicaSet `FailedCreate`/conditions thay vì chỉ tìm Pod không tồn tại.

### 31.4. Sửa theo nguyên nhân

| Vi phạm | Hướng sửa thường phù hợp |
|---|---|
| `privileged: true` | Loại yêu cầu privileged, tách privileged platform component nếu thật cần |
| `hostPID/hostNetwork/hostIPC` | Dùng namespaces mặc định hoặc cơ chế platform có kiểm soát |
| `hostPath` | Dùng PVC/`emptyDir`/CSI thích hợp, tránh host filesystem |
| `runAsNonRoot` chưa đúng | Sửa image/user, file permissions và process port |
| `allowPrivilegeEscalation` thiếu/true | Đặt false khi workload tương thích và test setuid behavior |
| `capabilities.drop` thiếu ALL | Drop ALL và thêm lại tối thiểu nếu PSS/version cho phép |
| `seccompProfile` thiếu | Dùng `RuntimeDefault` hoặc approved `Localhost` trên Linux |
| SELinux/AppArmor unsafe type | Dùng runtime/default hoặc profile/type được duyệt |
| Bị chặn bởi PSS version mới | Đọc policy diff và sửa manifest; không tự lùi version vĩnh viễn |

### 31.5. Rollback theo change control

Ưu tiên khôi phục **known-good compliant image/manifest** và policy version đã duyệt, thay vì hạ `enforce` toàn namespace. Nếu buộc phải thay posture vì khẩn cấp, ghi rõ scope, approve, monitoring, thời hạn và kế hoạch khôi phục policy; không “hạ xuống privileged rồi quên”.

### 31.6. Kiểm chứng kết thúc

- Pod mới được tạo trong namespace enforce phù hợp.
- Deployment/Job đạt số replicas/completions kỳ vọng.
- Warnings/audit Restricted violations được xử lý hoặc quản lý có hạn.
- Không còn drift labels hoặc unreviewed exemptions.
- Canary/scale/node-drain path đã được thử.
- SLO ứng dụng và security controls đều đáp ứng.

## 32. Runbook khi warnings/audit tăng nhưng không có Pod bị từ chối

### 32.1. Kiểm effective modes

Tình huống có `warn=restricted`/`audit=restricted` nhưng `enforce=baseline` là **có chủ đích** trong giai đoạn migrate. Đừng tự kết luận PSA không hoạt động vì không có rejection. Việc cần làm là triage warnings, thống kê mức rủi ro và lên kế hoạch sửa.

### 32.2. Tách “vi phạm mới” và “đã tồn tại”

- Template mới vừa deploy vi phạm Target Restricted.
- Pods chạy từ trước khi namespace bị siết.
- Workload ít hoạt động (CronJob, migration Job) chưa tạo Pod mới.
- Một client retry liên tục cùng request bị reject, tạo nhiều audit events.
- Một namespace dùng exemption và không tạo violation annotations.

Thiết kế deduplication theo workload/namespace/policy field/version để cảnh báo không bị ngập khi controller retry.

### 32.3. Xử lý theo mức ưu tiên

| Vi phạm | Mức quan tâm thường cao hơn vì |
|---|---|
| Privileged / hostPath / host namespaces | Blast radius tới node |
| Unapproved capabilities / seccomp Unconfined | Kernel attack surface |
| Không non-root / privilege escalation | Nâng quyền process |
| Unsafe SELinux/AppArmor settings | Confinement suy giảm |
| Missing securityContext trong một init container | Tránh kiểm thiếu một phase của Pod |
| Mismatch PSS version | Có thể chặn Pod khi nâng policy dù hiện chưa chặn |

Mức độ ưu tiên cuối cùng tùy dữ liệu/trust domain, exposure và có controls bù trừ hay không; không chỉ đếm số policy findings.

### 32.4. Không bỏ audit để đẹp dashboard

Thay `audit=privileged` hoặc tắt API audit pipeline để số violations xuống 0 là **mất khả năng quan sát**, không phải remediation. Duy trì source evidence và SLA cho owners, đồng thời lọc/dedup một cách đúng đắn.

## 33. GitOps, drift detection và kiểm soát change

### 33.1. Hai nguồn cấu hình cần reconcile

Một Repo có:

~~~yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.34
~~~

Nhưng Namespace thật có thể bị người khác thay thành `baseline` hoặc có cluster default/exemption bất ngờ. GitOps sync PASS không bảo đảm effective admission nếu GitOps không quản lý namespace đó hoặc quyền bị can thiệp.

### 33.2. Phân tích drift

Đối chiếu ít nhất:

1. Git namespace labels và **live Namespace labels**.
2. Cluster defaults + exemptions theo nguồn từ Platform.
3. PSS version được kiểm bởi API server.
4. Running Pods không đạt target.
5. Admission result từ canary/server dry-run.
6. Controller reconciliation và availability.

### 33.3. Phân quyền theo change

| Thay đổi | Ai duyệt | Bằng chứng |
|---|---|---|
| `warn/audit` tăng target level | Platform + Security | Backlog, audit ingestion healthy |
| `enforce` nâng mức | App owner + Platform + SRE | Canary, rollout, recovery paths |
| PSS version bump | Platform + Security | Release diff, integration test |
| Exemption mới | Security/risk owner | Exception scope/TTL/monitoring |
| Hạ `enforce` | Incident/change approver | Impact, alternatives, rollback expiry |
| Tắt API audit | Không coi là mitigation thông thường | Risk/governance đặc biệt |

### 33.4. Không cho workload tự thay policy

Một Helm chart của app không nên tự hạ namespace enforce để “đảm bảo installation”. Namespace posture là tài sản quản trị; app chart nên yêu cầu người vận hành chuẩn bị namespace đạt policy hoặc đưa ra lỗi cấu hình rõ, không giành quyền sửa control plane.

## 34. Exemptions và break-glass không được tạo đường bypass lâu dài

### 34.1. Khi thực sự cần ngoại lệ

Một CNI/CSI/node agent có thể cần host access ngoài Restricted. Chọn namespace hạ tầng có owner rõ và chính sách khác ở mức cần thiết, kết hợp trusted image, node admission, host privileges minimization, seccomp/LSM đúng thực tế và audit bổ sung.

### 34.2. Break-glass checklist

- Có incident ID/approver.
- Xác định chính xác workload, namespace, đường yêu cầu privilege.
- Ưu tiên remediation/known-good rollback trước.
- Nếu phải hạ policy, phạm vi và thời gian tối thiểu.
- Có automation/scheduled review của exception expiry.
- Monitor mọi Pod create trong khoảng ngoại lệ.
- Reapply intended labels và verify sau xử lý.
- Postmortem nêu vì sao normal release gate không phát hiện.

### 34.3. Exempt user khác exempt controller

User trực tiếp tạo Pod và controller thay user tạo Pod thường là **hai authenticated identities khác nhau**. Exempt end-user có thể không giúp Deployment pods tạo được; exempt ReplicaSet controller thì lại mở phạm vi vượt PSA rất rộng. Không giải quyết bằng miễn trừ controller toàn cluster.

### 34.4. Kế hoạch triệt tiêu ngoại lệ

Mỗi exception cần remediation ticket, owner, deadline, định kỳ xác minh còn cần hay không. “Temporary privileged namespace” tồn tại nhiều năm mà không audit riêng có thể trở thành đường leo thang quyền cho workloads khác.

## 35. Tình huống thực tế: dự đoán đúng kết quả của PSA

### Tình huống 1 — `enforce=baseline`, `warn=restricted`

Pod không privileged/hostPath, nhưng thiếu `runAsNonRoot` và `seccompProfile`. **Kết quả dự kiến:** có thể được PSA Baseline cho qua, nhưng nhận warning Restricted. **Không** kết luận Pod đã an toàn theo Restricted.

### Tình huống 2 — Chỉ bật `audit=restricted`

Nhóm nói mọi Pod vi phạm đã bị chặn. **Đáp án:** sai; audit không reject. Phải biết enforce defaults/labels và admission khác mới xác định request có được chấp nhận.

### Tình huống 3 — Audit không xuất hiện trong `kubectl get events`

PSA audit annotations nằm trên API audit events, không nhất thiết xuất hiện ở Events API. Kiểm audit policy/collector và quyền truy cập, không sửa PSS ngay vì “không có event”.

### Tình huống 4 — Thêm label vào **Pod** thay vì Namespace

Developer gắn `pod-security.kubernetes.io/enforce: restricted` vào Pod metadata. **Đáp án:** không thay namespace PSA mode. Policy labels phải ở Namespace (hoặc defaults từ control plane).

### Tình huống 5 — Namespace không có `enforce` label

Platform bảo đảm `enforce=baseline` qua cluster defaults. Một script cho rằng namespace unrestricted. **Đáp án:** script đã suy sai; phải tra defaults và exemptions.

### Tình huống 6 — Deployment được lưu nhưng Pod không tạo

Deployment manifest có `hostPath`; API request tạo Deployment thành công, ReplicaSet báo `FailedCreate` khi tạo Pod. **Đáp án:** enforce đánh giá actual Pod create, workload template thường được warn/audit trước. Kiểm controller events.

### Tình huống 7 — CronJob chỉ lỗi khi tới lịch

Namespace được nâng enforce vào thứ Hai; CronJob chạy Chủ nhật tuần sau mới tạo Pod và bị reject. **Đáp án:** inventory các workloads hiếm chạy, test templates trước change.

### Tình huống 8 — Pod `privileged` vẫn Running sau nâng Restricted

**Đáp án:** PSA không trục xuất Pods đã có. Đây là remediation debt. Khi bị recreate, Pod có thể bị từ chối. Không coi Running là compliant.

### Tình huống 9 — `warn` hiển thị mà `kubectl apply` vẫn thành công

**Đáp án:** đúng chức năng warn. Pod/Deployment được nhận nếu enforce/other admission cho phép; warning để developer sửa trước lúc Restricted thành enforce.

### Tình huống 10 — `Forbidden` không ghi PodSecurity

Một user thiếu RBAC `create pods`. **Đáp án:** đừng quy cho PSA. Xem API error, audit user/authorization và webhook responses.

### Tình huống 11 — `Forbidden: violates PodSecurity`

Pod thiếu drop ALL Linux capabilities trong Restricted. **Đáp án:** sửa `securityContext.capabilities.drop` theo PSS version và image requirements; không xin `cluster-admin` vì RBAC không phải nguyên nhân.

### Tình huống 12 — Image được ký, Pod vẫn bị PSA reject

**Đáp án:** image signature xác minh artifact/trust identity theo policy, không thay Pod security constraints. Phải sửa manifest.

### Tình huống 13 — Pod PASS Restricted nhưng image có CVE

**Đáp án:** PSA không scan image. Giữ admission + SBOM/CVE scanning, signature/provenance và runtime protections riêng.

### Tình huống 14 — Pod PASS Restricted nhưng không có `readOnlyRootFilesystem`

**Đáp án:** PSS Restricted không mặc định bắt buộc read-only rootfs. Nếu tổ chức yêu cầu, bổ sung ValidatingAdmissionPolicy/Kyverno/OPA/Gatekeeper tương đương.

### Tình huống 15 — Một init container privileged

App chính non-root và seccomp RuntimeDefault, init container vẫn privileged. **Đáp án:** policy xét toàn Pod; init/ephemeral containers liên quan cũng phải đạt, không “trung bình” giữa containers.

### Tình huống 16 — Cluster upgrade và `latest`

Sau nâng Kubernetes, một Pod template bắt đầu nhận PSS warnings mới dù Git không thay. **Đáp án:** `latest` tham chiếu policy version mới hơn. Xem PSS diff, pin nếu cần và migrate có kiểm soát.

### Tình huống 17 — `audit-version` mới, `enforce-version` cũ

Audit violations tăng nhưng enforce vẫn nhận Pod. **Đáp án:** đây có thể là cơ chế đo readiness cho policy upgrade, không nhất thiết là drift.

### Tình huống 18 — Exempt username của ReplicaSet controller

Platform muốn “hết FailedCreate” bằng exempt controller principal. **Đáp án:** rủi ro cao vì controller có thể tạo Pods thay mọi users tạo Deployment tương ứng. Không dùng shortcut này.

### Tình huống 19 — Exempt một RuntimeClass có thể tự chọn

User có quyền tạo Pod và tự đặt `runtimeClassName` exempt. **Đáp án:** có thể bypass PSA; cần bảo vệ RuntimeClass selection/privilege via admission governance.

### Tình huống 20 — Exempt namespace system

Namespace chứa CNI/CSI node agents được exempt toàn PSA. **Đáp án:** có thể có lý do, nhưng phải hạn người tạo workload, image provenance, audit và monitor `pod_security_exemptions_total`.

### Tình huống 21 — Exempt request không có `audit-violations`

**Đáp án:** exemption bỏ qua enforce/audit/warn; không coi missing annotation là compliant. Cần exemption monitoring riêng.

### Tình huống 22 — Server dry-run nhãn trả warning

`kubectl label --dry-run=server` báo Pods hiện tại vi phạm Restricted. **Đáp án:** chưa có namespace label update và Pods chưa bị sửa. Dùng kết quả làm backlog, không tự tuyên bố enforcement triển khai.

### Tình huống 23 — Pod dry-run PASS sau namespace-label dry-run

Request Pod vẫn dùng live policy cũ, không phải nhãn được dry-run ở request trước. **Đáp án:** hai requests độc lập; chỉ namespace test thực có mode/version đúng mới xác nhận enforcement trong lab.

### Tình huống 24 — API audit pipeline bị tắt

Team bật `audit=restricted` và báo “không có vi phạm trong ba ngày”. **Đáp án:** không đủ bằng chứng khi audit policy/pipeline không ingest annotations. Khôi phục observability và đánh giá backlog.

### Tình huống 25 — Trạng thái GitOps Synced nhưng 0 Ready

Deployment template đã được lưu, nhưng ReplicaSet không tạo Pod do PSA. **Đáp án:** phân biệt resource sync với runtime health, kiểm `FailedCreate` và ReplicaSet conditions.

### Tình huống 26 — Dev được quyền sửa Namespace

Một Helm release tự hạ enforce về Privileged rồi đổi lại. **Đáp án:** security window, nguy cơ bypass cho workloads khác. Hạn quyền namespace update và yêu cầu sửa chart.

### Tình huống 27 — Windows Pod và Restricted Linux controls

Một admission linter tự viết yêu cầu `seccompProfile` cho cả Windows Pod. **Đáp án:** không phù hợp với PSS OS-specific fields; xem `spec.os.name` và PSS version, dùng policy Windows riêng.

### Tình huống 28 — AppArmor Localhost profile được phép theo PSS

Pod khai báo Localhost profile nhưng node chưa load profile; PSA không chặn nhưng runtime không chạy. **Đáp án:** PSS checks không bảo đảm profile tồn tại/thực thi. Cần node inventory và canary.

### Tình huống 29 — One namespace dùng chung nhiều trust domains

Một agent cần hostPath, các API thông thường không cần. Team hạ toàn namespace xuống Privileged. **Đáp án:** tách system agent/namespace theo owner và policy, áp compensating controls; không mở privilege cho mọi ứng dụng.

### Tình huống 30 — Pod `Running` nhưng data exfiltration

Pod Restricted vẫn có quyền đọc một Secret và egress không giới hạn. **Đáp án:** PSA không thay secrets RBAC, mTLS, egress NetworkPolicy và application authorization. Bổ sung defense-in-depth.

## 36. Checklist triển khai PSA đáng tin cậy

### A. Governance và phạm vi

- [ ] Có inventory namespaces, owners, workload classes và data sensitivity.
- [ ] Đã biết cluster version, API server admission configuration và PSS versions được hỗ trợ.
- [ ] Đã xác định cluster-wide defaults/exemptions và người quản lý.
- [ ] Có baseline minimum cho các namespaces ứng dụng.
- [ ] Không cho app teams tùy ý hạ `enforce` hoặc sửa control-plane exemptions.
- [ ] Namespace labels được quản lý bằng change-control/GitOps và drift checks.
- [ ] RuntimeClasses exempt (nếu có) được bảo vệ khỏi lựa chọn không kiểm soát.
- [ ] Không exempt controller usernames trên toàn cluster chỉ để giải quyết Pod creation failures.

### B. Nhãn và phiên bản

- [ ] `pod-security.kubernetes.io/enforce` có level được duyệt.
- [ ] `pod-security.kubernetes.io/audit` đo level mục tiêu (thường Restricted).
- [ ] `pod-security.kubernetes.io/warn` đủ rõ để developer nhận feedback.
- [ ] `enforce-version` được pin/test nếu tổ chức yêu cầu ổn định.
- [ ] `audit-version` và `warn-version` không vô tình drift ngoài change plan.
- [ ] Mọi labels đặt đúng Namespace object, không phải Pod.
- [ ] Không suy namespace thiếu label nghĩa không có enforce nếu control plane có defaults.
- [ ] Có kế hoạch nâng PSS version song song Kubernetes release review.

### C. Workload templates

- [ ] Đã kiểm Deployment, StatefulSet, DaemonSet, Job, CronJob và Pods tạo trực tiếp.
- [ ] Đã kiểm app, init, sidecar và ephemeral containers theo PSS version.
- [ ] Không privileged/hostPID/hostNetwork/hostIPC/hostPath trừ trường hợp được phê duyệt riêng.
- [ ] Workloads Restricted chạy non-root và `allowPrivilegeEscalation: false` khi Linux policy yêu cầu.
- [ ] Linux capabilities giảm tối thiểu; drop ALL khi Restricted.
- [ ] Explicit `seccompProfile` ở mức phù hợp; Localhost profile được quản trị.
- [ ] AppArmor/SELinux settings tuân PSS và node support.
- [ ] Volume types và sysctls tuân chính sách theo PSS version.
- [ ] Không nhầm PSS Restricted với bắt buộc read-only rootfs hoặc signed image.
- [ ] Không đổi labels để che lỗi ứng dụng thiếu permission/image compatibility.

### D. Admission và audit

- [ ] Hiểu enforce chỉ reject Pod request vi phạm, không tự sửa Pod.
- [ ] Hiểu warn không reject, audit ghi **API audit annotation**.
- [ ] Audit policy/collector giữ được PSA annotations theo quyền/retention.
- [ ] `pod_security_evaluations_total`, `pod_security_exemptions_total`, `pod_security_errors_total` được giám sát nếu có.
- [ ] Đã định nghĩa cách nhận cảnh báo từ CI/GitOps API clients.
- [ ] Không dùng `kubectl get events` thay toàn bộ API audit.
- [ ] Exempt requests được giám sát riêng, không giả định có violation annotations.
- [ ] Có cách phân biệt PSA denial, RBAC denial, validating webhook/quota error.
- [ ] Security logs không lưu raw credentials, Secrets hoặc private tokens không cần.

### E. Chuyển đổi và availability

- [ ] Trước enforce đã dùng warn/audit target level để kiểm backlog.
- [ ] Đã chạy server-side dry-run ở namespace/cluster test.
- [ ] Đã sửa image/manifest, thử functional integration với non-root, seccomp và volumes.
- [ ] Đã rà soát existing non-compliant Pods; thay label không tự evict chúng.
- [ ] Đã kiểm ReplicaSet `FailedCreate` và Deployment desired/Ready replicas.
- [ ] Đã kiểm CronJob/Job templates ít hoạt động.
- [ ] Đã thử HPA scale-out, rolling update, node drain/replacement và recovery.
- [ ] Có canary namespace hoặc workload đại diện trước production.
- [ ] Có documented rollback về known-good compliant release.
- [ ] Emergency exception có owner, risk approval, expiry và monitoring.

### F. Defense-in-depth

- [ ] Image digest/provenance/signature/SBOM/CVE được kiểm bởi pipeline/phần mềm riêng.
- [ ] Kubernetes RBAC/ServiceAccount tối thiểu, tránh token mặc định không cần.
- [ ] Secret management, credential rotation, audit và encryption at rest có owner.
- [ ] CNI NetworkPolicy/egress restrictions được kiểm hiệu lực nếu cần.
- [ ] Runtime seccomp/AppArmor/SELinux/node hardening có evidence riêng.
- [ ] Application authorization không dựa vào PSA để phân quyền tenant/data.
- [ ] Resources/quotas, readiness/liveness và observability được quản trị.
- [ ] Pod mới PASS admission nhưng Pod runtime fail vẫn được ghi nhận đúng lớp lỗi.

### G. Hậu kiểm và học hỏi

- [ ] Live Namespace labels khớp Git source và cluster-default policy.
- [ ] Không có unapproved `enforce=privileged` hoặc exemption drift.
- [ ] Running Pod posture được đánh giá bên cạnh admission evaluation metrics.
- [ ] Có dashboard về violations theo namespace/owner/PSS version.
- [ ] Có runbook cho Pod `Forbidden`, ReplicaSet `FailedCreate` và audit gap.
- [ ] Đã review các incidents sau nâng PSS version và cập nhật test suite.
- [ ] Không tuyên bố PASS production khi chỉ chạy Python fixture.

## 37. Rubric đánh giá và báo cáo lab

### 37.1. Rubric

| Tiêu chí | Đạt khi | Chưa đạt khi |
|---|---|---|
| PSS vs PSA | Phân biệt policy specification và admission mechanism | Gọi cả hai là một syscall security tool |
| Ba modes | Nêu rõ enforce reject, audit annotation, warn client | Tin warn/audit chặn Pod |
| Namespace labels | Đúng sáu keys và level/version values | Đặt mode labels lên Pod |
| Defaulting | Biết cluster defaults/exemptions khi label trống | Kết luận thiếu enforce label = unrestricted |
| Version | Hiểu `latest`/pinned và upgrade delta | Hard-code PSS version cao hơn cluster |
| Pod vs controller | Biết Deployment template có thể được nhận, Pod bị reject | Báo deployment accepted = ready |
| Legacy Pods | Không tự evict sau nâng enforce | Nghĩ đổi nhãn sửa tất cả Pods đang chạy |
| RBAC governance | Giới hạn quyền đổi Namespace và exemptions | Cho app Helm chart hạ enforce |
| Exemption scope | Hiểu usernames/runtimeClasses/namespaces và controller risk | Exempt ReplicaSet controller để chữa lỗi |
| Audit evidence | Phân biệt API audit annotations và Kubernetes Events | Chỉ xem `kubectl get events` |
| PSS Restricted | Nắm các kiểm soát chính và giới hạn | Khẳng định Restricted bắt buộc image signatures |
| Lab A/B | Policy/mode/version fixture đúng | Báo đã test API server thật khi chỉ chạy Python |
| Lab C | Kiểm metadata read-only, ghi giới hạn | Lấy toàn kubeconfig/secrets |
| Lab D | Server-side dry-run và hiểu requests độc lập | Tin dry-run nhãn đã thay Namespace |
| Lab E/F | Phân biệt Pod admission và audit annotation | Dùng mocked outputs làm audit production evidence |
| Lab G | Có kế hoạch rollback/canary/scale test | Hạ namespace toàn cluster để rescue |
| Lab H/I | Đánh giá exempt scope và policy version drift | Bỏ monitor vì miễn trừ |
| Incident response | Gắn owner/SLO/security posture và evidence | Tắt PSA không kiểm soát |
| Delivery | Chỉ sửa scoped manifest và labels theo change approval | Xóa Pods toàn namespace để test |

### 37.2. Mẫu báo cáo thực hành

~~~text
Assignment: deployment-controls-002
Topic: Pod Security Admission với enforce, audit và warn
Module: DEVSECOPS_CONTAINER_SECURITY
Mode: Python fixtures / authorized Kubernetes test namespace
Production policy changes made: NO

Cluster and namespace context:
  kube-apiserver version:
  namespace:
  responsible owner:
  effective cluster PSA defaults (if known):
  configured exemptions (if known):

Current namespace labels:
  enforce / version:
  audit / version:
  warn / version:
  Kubernetes/PSS version:

Workload inventory:
  Deployment/StatefulSet/DaemonSet/Job/CronJob templates:
  initializers/sidecars/ephemeral containers:
  running noncompliant Pods:
  target Restricted violation categories:
  expected Pod recreation paths:

Lab results:
  A mode fixture: PASS / FAIL / NOT_EXECUTED
  B labels/version fixture: PASS / FAIL / NOT_EXECUTED
  C metadata-only kubectl: PASS / FAIL / NOT_EXECUTED
  D server-side dry-run in test cluster: PASS / FAIL / NOT_EXECUTED
  E Deployment vs Pod simulation: PASS / FAIL / NOT_EXECUTED
  F API audit annotation fixture: PASS / FAIL / NOT_EXECUTED
  G rollout incident tabletop: PASS / FAIL / NOT_EXECUTED
  H exemption fixture: PASS / FAIL / NOT_EXECUTED
  I version upgrade fixture: PASS / FAIL / NOT_EXECUTED

Security and availability evidence:
  denied Pod requests and reason:
  warning/audit signal and retention:
  ReplicaSet/Job FailedCreate incidents:
  currently Ready and expected replicas:
  HPA/CronJob/rollout/node-drain test scope:
  RBAC and namespace label change approval:
  exception owner / deadline:
  rollback and next action:
  unknowns:
~~~

### 37.3. Chấm phần chưa chạy

Không có Kubernetes lab không phải lý do bịa kết quả. Người học có thể hoàn thành fixtures và phân tích chính xác `NOT_EXECUTED` cho server dry-run. Chất lượng lập luận về **mode, request type, namespace/defaults, PSS version và tác động vận hành** quan trọng hơn việc có quyền production.

### 37.4. Cleanup

Các lab Python chỉ tạo dữ liệu trong RAM, không phát sinh Kubernetes resources. Lab C chỉ xem metadata. Lab D dùng `--dry-run=server`, không cần xóa Pod/Namespace sau thực hiện đúng. Nếu tổ chức tạo thêm namespace lab thật, chỉ cleanup resources **có xác nhận owner**, không dùng `kubectl delete --all`, `docker system prune` hoặc xóa PVCs dùng chung.

## 38. Tài liệu tham khảo và cách tra đúng phiên bản

PSA/PSS và Kubernetes API behavior cần được đối chiếu theo **kube-apiserver version của cluster thực tế**. Các nguồn chính thức dưới đây bao phủ labels, modes, phiên bản policy, exemptions, admission và các ranh giới bảo mật liên quan:

1. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — ba modes, namespace labels, workload templates, exemptions, metrics.
2. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — đặc tả Privileged/Baseline/Restricted và các allowed fields theo phiên bản.
3. [Kubernetes — Enforce Pod Security Standards with Namespace Labels](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/) — examples và server-side dry-run để khảo sát.
4. [Kubernetes — Enforce Pod Security Standards by Configuring the Built-in Admission Controller](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-admission-controller/) — control-plane defaults và exemptions.
5. [Kubernetes — Apply Pod Security Standards at the Namespace Level](https://kubernetes.io/docs/tutorials/security/ns-level-pss/) — lab từng giai đoạn `warn/audit/enforce`.
6. [Kubernetes — Audit Annotations](https://kubernetes.io/docs/reference/labels-annotations-taints/audit-annotations/) — `pod-security.kubernetes.io/audit-violations`, `enforce-policy` và `exempt`.
7. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — audit policies, event stages, backend/logging và retention.
8. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — admission chain, PodSecurity controller và các built-in controllers.
9. [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — mutating/validating webhooks và side effects.
10. [Kubernetes — Declarative Management of Kubernetes Objects](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/) — Git-managed manifests và reconciliation.
11. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — quyền tạo Pods, sửa Namespace metadata và cluster-scoped resources.
12. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Pods/ReplicaSets, rollout và conditions.
13. [Kubernetes — ReplicaSet](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/) — Pod creation qua controller.
14. [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) và [CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/) — scheduled/batch Pod creation.
15. [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — non-root, `allowPrivilegeEscalation`, seccomp và Linux capabilities.
16. [Kubernetes — Restrict a Container's Syscalls with seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/) — runtime syscall filters và `RuntimeDefault`.
17. [Kubernetes — AppArmor](https://kubernetes.io/docs/tutorials/security/apparmor/) — AppArmor profile integration.
18. [Kubernetes — Linux Kernel Security Constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/) — defense-in-depth ngoài admission.
19. [Kubernetes — Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) — tổng quan security controls bổ sung.
20. [Kubernetes — API Server Dry Run](https://kubernetes.io/blog/2019/01/14/apiserver-dry-run-and-kubectl-diff/) — khác biệt server dry-run và apply; kiểm version/flags.
21. [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — quotas không phải PSS.
22. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — network isolation ngoài phạm vi PSA.
23. [Kubernetes — ServiceAccounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity và RBAC khác PSA.
24. [OWASP — Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — các controls bổ sung.

### 38.1. Cách sử dụng nguồn khi môi trường khác nhau

- Dùng documentation version tương ứng với **cluster minor version** của tổ chức; nếu URL chính đang hiển thị Kubernetes mới hơn, chọn version ở documentation selector.
- Kiểm `pod-security.kubernetes.io/*-version` để biết chính sách **được pin**, không đoán chỉ theo kube-apiserver version.
- Đọc release notes khi nâng Kubernetes/PodSecurityAdmission.
- Dùng vendor/platform docs để xác nhận control-plane config access, RBAC, audit availability và limitations.
- Không suy các Docker/kubelet runtime settings từ PSA labels: phải kiểm riêng.

### 38.2. Giới hạn nội dung

Các manifests có `registry.example.invalid` hoặc `VERIFIED_DIGEST` là templates, chưa thể triển khai. Các Python fixtures chỉ chứng minh logic giả lập; các lệnh Kubernetes được trình bày **với giả định quyền và namespace lab**, chưa chạy thực tế. Tài liệu không chứng nhận một cluster hoặc production namespace cụ thể đã an toàn.

## 39. Tổng kết: dùng `enforce` để bảo vệ, `warn` và `audit` để cải tiến

Pod Security Admission là **cửa kiểm soát cấu hình Pod** trong kube-apiserver. Nó giúp chặn Pod có cấu hình đặc quyền nguy hiểm theo Pod Security Standards, nhưng chỉ phát huy hiệu quả khi có governance cho Namespace labels, kiểm soát ngoại lệ, policy version, đánh giá workload templates, khả năng phục hồi và audit pipeline.

Mười nguyên tắc thực hành:

1. **Phân biệt PSS và PSA.** PSS định nghĩa Privileged/Baseline/Restricted, PSA áp các mức đó bằng enforce/audit/warn trong admission.
2. **`enforce` mới từ chối Pod vì vi phạm mode.** `warn` cung cấp client feedback; `audit` thêm API audit annotation. Hai mode quan sát **không** là barrier.
3. **Namespace là phạm vi cấu hình.** Labels đặt trên Namespace object; effective behavior còn tùy cluster defaults, exemptions và server version.
4. **Ba mode có thể dùng levels/versions khác nhau.** `enforce=baseline` kết hợp `warn/audit=restricted` là cách đo readiness an toàn trước khi nâng Restricted.
5. **Không nhầm Deployment accepted với Pod accepted.** Workload templates được warn/audit; enforce chủ yếu đánh vào actual Pod admission của controllers.
6. **Nâng namespace policy không tự sửa Pods cũ.** Vi phạm có thể chỉ lộ lúc rollout, HPA scale-out, node failure hoặc CronJob; test recovery trước khi enforce.
7. **Pin PSS version có chủ đích.** `latest` có thể thay checks sau Kubernetes upgrade; version pinning cần quản lý cùng rollout/release notes.
8. **Exemptions là đường ngoại lệ nhạy cảm.** Username/runtimeClass/namespace exemptions bỏ qua cả ba mode; miễn trừ controller có thể mở phạm vi rất rộng.
9. **Kiểm chứng bằng evidence.** Dùng server dry-run, audit annotations, controller events, `pod_security_*` metrics, live namespace labels, Pods đang chạy và integration tests. Không báo PASS nếu chỉ chạy fixture.
10. **PSA không thay defense-in-depth.** Tiếp tục quản lý image signatures/SBOM/CVEs, ServiceAccount/RBAC, secrets, network policies, seccomp/AppArmor/SELinux và runtime incident response.

Trong **DEVSECOPS_CONTAINER_SECURITY**, câu hỏi cần trả lời trước mỗi lần đổi policy là: **“Namespace hiện đang enforce mức/phiên bản nào, audit và warn sẽ phát hiện gì, ai có thể miễn trừ hoặc hạ policy, Pod mới và Pod do controller tạo có còn chạy được, và bằng chứng nào cho thấy cả security lẫn availability được duy trì?”**













