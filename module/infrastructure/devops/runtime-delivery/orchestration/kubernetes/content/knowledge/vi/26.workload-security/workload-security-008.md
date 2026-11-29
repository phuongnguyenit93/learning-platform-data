# Quản lý phiên bản chính sách cùng ngoại lệ được kiểm soát

> **Chương:** Bảo mật workload  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Phạm vi:** Quản lý chính sách bảo mật workload Kubernetes như mã nguồn có phiên bản, đưa chính sách vào thực thi an toàn qua kiểm thử và triển khai theo giai đoạn, kiểm soát ngoại lệ tối thiểu có người chịu trách nhiệm và ngày hết hạn, quan sát sai lệch, khôi phục khi có sự cố và duy trì nguyên tắc trạng thái mong muốn.

Kubernetes điều phối Pod, Deployment, Service, lưu trữ, networking, scheduling, RBAC và autoscaling theo trạng thái mong muốn. Tuy nhiên, một workload có thể **chạy thành công nhưng không đáp ứng yêu cầu bảo mật**: container chạy root, được cấp Linux capabilities dư thừa, dùng image không kiểm soát, tự động mount ServiceAccount token, sử dụng `hostPath` hoặc thay đổi cấu hình để vượt chính sách. Hệ thống cần những **chính sách bảo mật workload** được định nghĩa, kiểm thử và áp dụng nhất quán.

Vấn đề khó nhất thường không phải viết ra câu “cấm container privileged”, mà là vận hành chính sách qua thời gian:

- Một phiên bản chính sách mới có thể làm Pod của hệ thống cũ không deploy được.
- Một ứng dụng cần thời gian sửa image hoặc thư viện để đáp ứng `restricted`.
- Một ngoại lệ được duyệt cho một workload có thể vô tình mở ra quyền cho cả namespace.
- Người phụ trách rời nhóm; ngoại lệ không có ngày hết hạn trở thành “cửa hậu” tồn tại nhiều năm.
- Một chính sách đã được sửa trực tiếp trên cluster không còn khớp bản trong Git.
- Một control đang ở chế độ `Audit` bị hiểu nhầm là đang **chặn** vi phạm.
- Kubernetes nâng phiên bản, nhưng phiên bản Pod Security Standards (PSS) không được rà soát, dẫn tới chính sách khác giữa các clusters.

**Nguyên tắc xuyên suốt:** chính sách là một phần của hệ thống sản xuất. Mỗi lần sửa quyền được phép/không được phép phải có **phiên bản, owner, bằng chứng kiểm thử, phạm vi rollout, giám sát và phương án rollback**. Ngoại lệ phải có **mục đích, đối tượng chính xác, người phê duyệt, mức rủi ro, thời hạn và cơ chế thu hồi**. Nếu thiếu các yếu tố đó, “ngoại lệ tạm thời” rất dễ trở thành nới lỏng vĩnh viễn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích các lớp chính sách liên quan workload: Pod Security Standards/Admission, RBAC, NetworkPolicy, admission policy, image provenance và chính sách tổ chức; xác định lớp nào **không thể thay lớp nào**.
2. Phân biệt phiên bản **mã chính sách trong Git**, phiên bản **Pod Security Standards**, phiên bản **API/engine/controller**, và phiên bản **gói triển khai chính sách**.
3. Thiết kế GitOps policy-as-code có owner, pull request, review, version tag, tests, changelog và rollback.
4. Hiểu các chế độ `enforce`, `warn`, `audit` trong Pod Security Admission (PSA), và sự khác nhau giữa cảnh báo, ghi nhận, từ chối admission.
5. Giải thích ảnh hưởng của nhãn namespace `pod-security.kubernetes.io/*-version` khi nâng phiên bản Kubernetes và PSS.
6. Áp dụng rollout theo giai đoạn: inventory → baseline → warn/audit → sửa vi phạm → pilot enforce → mở rộng → theo dõi.
7. Thiết kế ngoại lệ theo tiêu chí **nhỏ nhất có thể** về workload, control, namespace, thời gian và đối tượng được phép sử dụng.
8. Phân biệt ngoại lệ được **khai báo** với ngoại lệ thực sự được **enforce** bởi admission/controller; biết cách rà soát định kỳ và tự động hết hạn.
9. Dùng server-side dry-run, Pod Security warnings, kiểm tra manifest và policy test cases để hạn chế việc thử nghiệm lên workload thật.
10. Có runbook xử lý Pod bị từ chối, policy drift, exception quá hạn, upgrade thay đổi hành vi và trường hợp phải rollback khẩn cấp.
11. Thực hành lab trong namespace sở hữu riêng: pin một phiên bản PSS được hỗ trợ, thử Pod tuân thủ và Pod vi phạm bằng dry-run, so sánh `warn/audit/enforce` mà không chạy container nguy hiểm.
12. Dùng checklist, bài tập và mô hình phê duyệt ngoại lệ để vận hành workload theo nguyên tắc đặc quyền tối thiểu.

## 1. Chính sách bảo mật workload là gì, và ai thực thi?

### 1.1. Từ yêu cầu an ninh đến cơ chế thực thi

Ví dụ nhóm bảo mật yêu cầu:

> “Pod ứng dụng không được chạy đặc quyền, phải dùng seccomp và không được tự động dùng host filesystem nếu không có phê duyệt.”

Không nên chỉ đưa câu này vào wiki. Cần xác định **control** được áp ở đâu:

~~~mermaid
flowchart TD
    SPEC["Yêu cầu bảo mật / threat model"] --> GIT["Policy-as-code trong Git"]
    GIT --> TEST["Validation + policy tests + approval"]
    TEST --> GITOPS["GitOps/Deployment controller"]
    GITOPS --> ADM["Kubernetes admission / policy engine"]
    ADM -->|Cho phép| API["API Server lưu object"]
    ADM -->|Từ chối| DENY["Admission rejected + event/feedback"]
    API --> CONTROLLER["Deployment/ReplicaSet/Job controller"]
    CONTROLLER --> POD["Pod được tạo và chạy"]
    POD --> OBS["Audit, security telemetry, runtime monitoring"]
    OBS --> SPEC
~~~

**Admission** giúp kiểm tra object khi API request được xử lý. Nó **không thay thế giám sát runtime**: một Pod đã chạy có thể vi phạm ý định bảo mật sau thay đổi trạng thái hệ thống, hoặc chính sách admission không kiểm tra nội dung image, kernel exploit hay dữ liệu network trong runtime.

### 1.2. Các lớp bảo vệ không tương đương nhau

| Lớp | Điều kiểm soát | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **Pod Security Standards (PSS)** | Tập các kiểm soát Pod securityContext/host access phổ biến | `restricted` yêu cầu cấu hình giảm đặc quyền | Không kiểm tra nguồn gốc image/permission ứng dụng |
| **Pod Security Admission (PSA)** | Thực thi PSS theo namespace, chế độ enforce/warn/audit | Từ chối Pod privileged trong namespace enforce restricted | Không hỗ trợ ngoại lệ tùy ý theo từng Pod chỉ bằng namespace labels |
| **ValidatingAdmissionPolicy** | Logic xác thực đối tượng qua CEL ở admission | Yêu cầu labels/fields hoặc điều kiện trong manifest | Phụ thuộc API/cluster version và policy design |
| **Policy engines** | Mở rộng rule/exception qua Gatekeeper, Kyverno, engine khác | Image registry allowlist, require runAsNonRoot | API và exception semantics khác nhau theo engine/version |
| **RBAC** | Ai được gọi API verbs trên resources | Chỉ release bot được patch Deployment | Không quyết định mọi trường securityContext hợp lệ |
| **NetworkPolicy** | Kết nối Pod theo L3/L4 nếu CNI hỗ trợ | Chỉ frontend gọi API backend | Không chặn Pod chạy privileged |
| **Supply-chain controls** | Nguồn gốc/signer/digest/scan của image | Chỉ image đã ký/được phê duyệt | Signature không chứng minh ứng dụng không có lỗi |
| **Runtime/host hardening** | Quan sát/hạn chế hành vi container, node, kernel | Seccomp, AppArmor, runtime alerts | Không thay admission hoặc RBAC |
| **Audit & observability** | Ghi nhận ai đổi gì, vi phạm xuất hiện ở đâu | API audit, policy reports, alerts | Chỉ ghi nhận không tự chặn nếu không có enforcement |

Không có một YAML duy nhất thay thế tất cả lớp bảo vệ. Đặc biệt:

- `PodSecurity restricted` không tự yêu cầu image digest cố định hoặc chữ ký hợp lệ.
- `NetworkPolicy default-deny` không cấm tạo Pod với `hostPath`.
- `RBAC get pods` không cho biết user có đang chạy root trong container hay không.
- Một policy engine ở chế độ `Audit` chỉ phát hiện vấn đề, **không tạo rào chặn trực tiếp**.

### 1.3. Bốn mức chính sách cần phân biệt

1. **Tiêu chuẩn tổ chức:** “Tất cả ứng dụng Internet-facing phải dùng non-root và không mount hostPath”.
2. **Quy tắc máy kiểm tra được:** “Các Pod không được có `securityContext.privileged: true`”.
3. **Cấu hình rollout:** “Dự án A đang `warn/audit`, staging đã `enforce`”.
4. **Ngoại lệ có kiểm soát:** “Agent giám sát cần quyền đặc biệt X trên node pool Y, chỉ tới ngày Z, bởi owner A”.

Lỗi quản trị xảy ra khi nhóm **đổi rule mà quên rollout** hoặc **phê duyệt ngoại lệ nhưng không gắn nó vào cơ chế thực thi**.

### 1.4. Phân biệt “chính sách viết ra” và “chính sách thực thi”

~~~text
Desired policy:
  "Namespace payments phải restricted từ bản đã phê duyệt"

Actual policy:
  label namespace payments vẫn baseline hoặc missing

Reported policy:
  CI report cho biết mọi manifest mẫu đều pass

Reality:
  một Pod mới vẫn được admit theo baseline.
~~~

**Chỉ pass CI chưa chứng minh cluster đã enforce.** Cần kiểm tra trạng thái thực tế của namespace, admission controller/engine, sự kiện violation và GitOps reconciliation.

## 2. Quản lý phiên bản: không chỉ có một con số version

### 2.1. Bốn loại phiên bản khác nhau

| Loại | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Policy source version** | Git commit `a1b2c3`, release tag `policy-pack-v2.4.0` | Rules/exception definitions đã qua review trong repository |
| **Policy engine/API version** | `admissionregistration.k8s.io/v1`, Kyverno/Gatekeeper controller release | Khả năng nhận manifest và thực thi rule |
| **PSS version** | `pod-security.kubernetes.io/enforce-version: v1.30` | Phiên bản chuẩn kiểm soát Pod Security được PSA dùng |
| **Deployment revision/config** | GitOps application revision, Helm chart version | Những object/labels nào đang áp vào cluster nào |

**Không đồng nhất “policy-pack-v2.4.0” với “PSS v1.30”**. Một là quy ước phát hành source của tổ chức, một là version của chuẩn Pod Security. Controller và API version lại là ràng buộc tương thích riêng.

### 2.2. Version hóa từ Git

Một quy trình cơ bản:

~~~text
Branch feature/tighten-pod-security
  ↓
Pull request sửa policy + tests + notes
  ↓
Review bởi platform/security và owner ứng dụng bị ảnh hưởng
  ↓
CI validate syntax, policy tests, negative tests, expected violations
  ↓
Merge vào main, tạo commit/tag bất biến theo release
  ↓
Rollout môi trường thử → canary → production
  ↓
Theo dõi violations/denied requests, rollback hoặc nâng phiên bản
~~~

Git log cung cấp lịch sử **ý định thay đổi**; Kubernetes API audit/GitOps status cung cấp lịch sử **thực tế triển khai**. Cần liên kết cả hai, vì người có quyền vẫn có thể sửa resource trực tiếp ngoài GitOps.

### 2.3. Gợi ý cấu trúc repository để minh họa

Đây là **ví dụ cấu trúc khái niệm trong tài liệu**, không yêu cầu tạo các file/thư mục đó:

~~~text
security-policies/
├── README.md
├── CHANGELOG.md
├── base/
│   ├── pod-security/
│   ├── image-provenance/
│   └── required-labels/
├── overlays/
│   ├── sandbox/
│   ├── staging/
│   └── production/
├── exceptions/
│   ├── active/
│   └── archive/
├── tests/
│   ├── accepted/
│   ├── rejected/
│   └── exception-boundaries/
└── releases/
    └── policy-pack-v2.4.0.yaml
~~~

Mỗi policy cần một ID ổn định như `WS-POD-001`, mô tả control, severity, owner, scope và test cases. Đừng dựa vào **đường dẫn file hoặc tên resource duy nhất** để biết policy có phải revision mới hay không; cần commit/release thông tin và các bước compatibility.

### 2.4. Một thay đổi nhỏ có thể là thay đổi lớn về quyền

Ví dụ chính sách có:

~~~text
v1:
  Chỉ cảnh báo Pod thiếu readOnlyRootFilesystem

v2:
  Từ chối Pod thiếu readOnlyRootFilesystem
~~~

Đây không đơn thuần là đổi một boolean. Nó có thể làm Deployment rollout bị kẹt, Job không tạo được Pod mới hoặc operator không reconcile. **Thay `warn` sang `enforce` là thay đổi hành vi production**, cần đánh giá blast radius như một thay đổi ứng dụng lớn.

### 2.5. Version và compatibility

Khi nâng cluster hoặc policy engine, trả lời:

- Rule syntax/CRD/API của phiên bản mới còn tương thích không?
- Có thay đổi cách nhận diện securityContext hoặc container types không?
- PSS version trong namespace đang được **pin** hay tự theo `latest`?
- Các image của DaemonSets/Jobs/controller có khai báo securityContext phù hợp không?
- Những object cũ đang tồn tại có được re-evaluate/reject khi update không?
- Ngoại lệ engine-specific còn hiệu lực hay bị bỏ qua do nâng phiên bản?
- Có kiểm thử `create` và `update`/`patch`, không chỉ creation?

**Đừng nâng policy engine và policy bundle đồng thời trên mọi cluster khi chưa thử compatibility**; khi có lỗi sẽ khó phân biệt lỗi migration CRD với sự thay đổi rules.

## 3. Pod Security Standards và Pod Security Admission: ví dụ về version

### 3.1. Ba cấp độ của Pod Security Standards (PSS)

Kubernetes định nghĩa ba mức PSS phổ biến:

| Cấp độ | Ý tưởng | Phù hợp điển hình | Rủi ro cần quản trị |
| --- | --- | --- | --- |
| **Privileged** | Gần như không hạn chế ở lớp PSS | Một số thành phần hệ thống cần quyền host, chỉ khi được phê duyệt | Bề mặt tấn công lớn, không dùng mặc định cho ứng dụng |
| **Baseline** | Ngăn một số đường leo thang đặc quyền phổ biến trong Pod | Workload legacy chưa đáp ứng restricted | Không có nghĩa đã đáp ứng mọi yêu cầu least privilege |
| **Restricted** | Hardening Pod theo thực hành bảo mật hiện đại | Phần lớn ứng dụng không cần quyền host đặc biệt | Có thể phải sửa image, UID/GID, seccomp, capabilities |

Chọn cấp độ **không thay cho threat modeling**. Pod đạt restricted vẫn có thể chứa mã độc, lộ Secret qua logs hoặc có quyền ServiceAccount quá rộng. PSS không kiểm soát mọi mặt của image supply chain, runtime network hay ứng dụng.

### 3.2. Ba chế độ Pod Security Admission (PSA)

PSA sử dụng nhãn namespace:

| Chế độ | Nhãn namespace | Hành vi chính |
| --- | --- | --- |
| **Enforce** | `pod-security.kubernetes.io/enforce` | **Từ chối** Pod vi phạm cấp PSS khai báo khi admission tương ứng |
| **Warn** | `pod-security.kubernetes.io/warn` | Trả **cảnh báo** cho client; không chặn chỉ vì warn |
| **Audit** | `pod-security.kubernetes.io/audit` | Gắn thông tin vi phạm vào **audit event**; không tự chặn |

Ví dụ namespace:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: app-staging
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
~~~

Đây chỉ là **ví dụ**, không apply lên namespace có ứng dụng thực khi chưa review. Trong ví dụ:

- Pod vi phạm baseline có thể bị chặn theo enforce.
- Pod qua baseline nhưng không đạt restricted có thể được admit kèm cảnh báo.
- Audit có thể ghi nhận vi phạm restricted nếu cluster có pipeline audit phù hợp.

**Có cảnh báo không đồng nghĩa đã bị chặn.** Nếu mục tiêu là buộc Pod mới đáp ứng restricted, cần enforce restricted hoặc cơ chế admission tương đương.

### 3.3. PSS version pin có ý nghĩa gì?

PSA cho phép ghim phiên bản chuẩn dùng để đánh giá:

~~~yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.30
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.30
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.30
~~~

`v1.30` **chỉ là phiên bản ví dụ**, cần thay bằng phiên bản PSS mà API server hiện tại hỗ trợ và đã được phê duyệt. Không copy vào cluster cũ hoặc giả định đây là bản mới nhất. Pin giúp kết quả kiểm tra tái lập tốt hơn khi PSS thay đổi qua các bản Kubernetes.

Chọn `latest` có thể giúp dùng chuẩn mới khi cluster upgrade, nhưng cũng tạo **rủi ro policy drift theo phiên bản Kubernetes** khi chưa có compatibility tests. Không mặc định latest hay pin luôn đúng hơn; chọn theo chiến lược nâng cấp.

### 3.4. PSS version khác phiên bản cluster

~~~text
Kubernetes API server: v1.32 (ví dụ)
PSA enforce level: restricted
PSA enforce-version: v1.30
~~~

Ví dụ cho thấy cluster có thể chạy bản Kubernetes mới hơn phiên bản PSS đang enforce. Đây không phải lời khuyên pin v1.30 mãi mãi. Sau nâng cấp, nhóm bảo mật lên kế hoạch nâng PSS version, chạy compatibility tests rồi cập nhật có kiểm soát.

**Không pin PSS version chưa được API server hỗ trợ.** Khi thay labels, API validation có thể báo lỗi; phải kiểm tra cluster hiện hành và kết quả policy thực tế.

### 3.5. Vì sao warn/audit trước enforce?

~~~text
Giai đoạn 1:
  enforce = baseline
  warn    = restricted
  audit   = restricted

Giai đoạn 2:
  sửa Pod templates và images vi phạm restricted

Giai đoạn 3:
  pilot namespace đạt restricted
  enforce = restricted

Giai đoạn 4:
  rollout các namespaces còn lại
  monitor denials và application SLO
~~~

Không nên bật restricted trên tất cả namespaces rồi chờ xem cái gì hỏng. Pod cũ có thể tiếp tục chạy, nhưng **Pod mới, Pod thay thế, Jobs và rollouts** có thể bị từ chối; hậu quả đôi khi chỉ xuất hiện khi node failure hoặc autoscaling.

### 3.6. Existing Pods và controllers

PSA là **admission control**, không phải agent liên tục xóa Pod cũ không hợp lệ:

- Pod đang chạy có thể tiếp tục tồn tại khi namespace nâng mức policy.
- Pod mới do Deployment/DaemonSet/Job tạo có thể bị chặn.
- Một số update operations có xử lý đặc biệt theo quy tắc PSA; cần test hành động cụ thể.
- Warnings có thể xuất hiện khi xét Pod template qua workload controller nhưng không bảo đảm mọi client hiển thị giống nhau.

**Thấy Pod cũ Running không chứng minh policy mới không hiệu lực.** Cần test Pod mới qua server-side dry-run ở namespace lab.

### 3.7. PSA không cho ngoại lệ tùy ý qua annotation

~~~yaml
metadata:
  annotations:
    security.example.com/skip-psa: "true"
~~~

Annotation trên **không phải cú pháp PSA**. Người tạo Pod không thể tự bỏ restricted chỉ bằng annotation không được admission controller công nhận.

PSA có cơ chế **exemptions trong cấu hình admission ở API server** cho các scope như usernames, namespaces, runtimeClasses. Đây là cấu hình cấp control plane, không phải RoleBinding hoặc annotation do developer tự tạo. Nó có thể mở rộng rất lớn và cần security review/owner.

### 3.8. Rủi ro khi dùng namespace ngoại lệ

Tách workload legacy vào namespace riêng với `enforce=baseline`, `warn/audit=restricted` đôi khi là lộ trình chuyển tiếp hợp lý. Tuy nhiên:

- Tất cả Pods trong namespace chịu ngưỡng baseline, không chỉ một Pod legacy.
- User có quyền create Pods có thể tận dụng namespace ngoại lệ.
- Workload mới dễ chạy lẫn vào namespace nới lỏng.
- RBAC, NetworkPolicy, Quota, ServiceAccount và Secret isolation phải được quản trị bổ sung.

**Namespace ngoại lệ chỉ là một ranh giới thô.** Nếu cần ngoại lệ một Deployment/container và một control cụ thể, dùng admission mechanism có scope phù hợp hoặc thay thiết kế workload để bỏ nhu cầu ngoại lệ.

## 4. Tạo chính sách có thể kiểm thử và phát hành

### 4.1. Viết mục tiêu an toàn trước cú pháp YAML

Ví dụ control `WS-POD-001`:

~~~text
Policy ID: WS-POD-001
Control: Chặn containers chạy privileged
Business risk: Escalation vào host/node
Protected scope: Application namespaces
Exclusions: Chỉ system agents có kiến trúc và approval riêng
Test positive: Pod privileged false/omitted và đạt các kiểm tra liên quan
Test negative: Container privileged true
Owner: Platform Security
Rollout stage: Audit → pilot enforce → enforce eligible namespaces
Rollback: Quay về policy release đã được phê duyệt trước đó
~~~

Từ mục tiêu này mới viết implementation phù hợp engine: PSS baseline/restricted nếu đủ nhu cầu, hoặc validating policy chuyên biệt nếu control nằm ngoài PSS.

### 4.2. Policy tests phải có cả hai chiều

| Loại test | Ví dụ manifest | Kỳ vọng |
| --- | --- | --- |
| **Positive** | Pod non-root, không privileged, seccomp hợp lệ | Được admit |
| **Negative** | Pod `privileged: true` | Bị từ chối khi enforce |
| **Boundary** | Pod có hai container, chỉ một container vi phạm | Bị từ chối |
| **Update** | Patch template của Deployment thành cấu hình vi phạm | Cơ chế kiểm tra phù hợp phải nhận ra |
| **Scope** | Pod thuộc namespace nằm ngoài phạm vi rule | Không bị policy áp nhầm |
| **Exception positive** | Đúng workload/identity, ngoại lệ còn hạn | Chỉ control được duyệt được nới |
| **Exception negative** | Workload khác, namespace khác, ngoại lệ hết hạn | Không được miễn |
| **Engine failure** | Webhook/adapter không sẵn sàng | Hành vi fail-open/fail-closed theo quyết định rủi ro |

Chỉ có test “Pod vi phạm bị từ chối” chưa đủ. **Test ngoại lệ không lan rộng** là điều bắt buộc khi vận hành bảo mật workload.

### 4.3. Bản phát hành nên có bằng chứng đi kèm

~~~text
Policy release: policy-pack-v2.4.0
Git commit: <reviewed-commit>
Included controls:
  WS-POD-001 v3: privileged prohibition
  WS-POD-002 v2: require seccomp
  WS-IMG-004 v1: image registry allowlist
Enforcement:
  staging: enforce
  production canary: enforce
  production general: warn/audit pending clearance
Tests:
  schema: pass
  positive/negative: pass
  exception boundaries: pass
Approval:
  Platform Security + service owners
Rollback:
  reviewed prior policy pack revision
~~~

Đây là **mẫu ghi chép**, không phải API resource của Kubernetes. Nó gắn rules được phát hành với scope, trạng thái triển khai, bằng chứng và phê duyệt.

### 4.4. Tương thích giữa policy, engine và workloads

Một thay đổi policy code có thể pass staging nhưng fail production nếu:

- Engine admission khác version hoặc thiếu CRD/schema.
- Pod Security Standards pinned version khác nhau.
- Pod templates được render khác do Helm values/Kustomize overlay.
- Policy dùng API mới chưa được cluster cũ hỗ trợ.
- Webhook `failurePolicy` hoặc timeout khác.
- Image mới dùng UID/capability/seccomp khác image cũ.

Nên có **ma trận tương thích policy pack ↔ Kubernetes version ↔ policy engine ↔ workload template versions**. Test đúng tổ hợp sẽ rollout, không chỉ một cluster tiện dụng.

### 4.5. Rollback một rule không có nghĩa tắt toàn bộ bảo mật

Ví dụ policy yêu cầu seccomp bị bật enforce quá sớm và chặn một Job quan trọng. Cách phản ứng chuẩn là:

1. Xác minh rule nào từ chối Pod và impact thực.
2. Sửa Job hoặc chọn bản policy trước đã phê duyệt cho scope bị ảnh hưởng.
3. Nếu cần ngoại lệ, chỉ cấp cho workload/control đó và có thời hạn.
4. Đảm bảo mọi control khác vẫn được thực thi.
5. Ghi incident/change record, kiểm thử lại sau rollback.

Không nên “chữa” bằng cách đổi tất cả production namespaces sang `privileged`. Cách ấy có thể mở rộng rủi ro vượt xa vấn đề seccomp ban đầu.

## 5. Ngoại lệ được kiểm soát là gì?

### 5.1. Ngoại lệ khác bỏ qua quy định

**Ngoại lệ chính sách** là quyết định tạm thời, được phê duyệt sau đánh giá rủi ro, cho phép một **đối tượng xác định** không phải tuân thủ **một phần control cụ thể** trong **thời hạn đã định**, với biện pháp bù trừ và kế hoạch khắc phục.

Ngoại lệ **không** phải:

- Một annotation bất kỳ mà ai tạo Pod cũng tự gắn.
- Một namespace để mọi workload không đạt chuẩn vào chạy vô thời hạn.
- Một wildcard exemption vì chưa biết workload nào sẽ lỗi.
- Một lời hứa “sẽ sửa sau” không có owner/ticket/expiry.
- Một rule `exclude: *` để dập toàn bộ cảnh báo.
- Một tệp YAML có `expiresAt` nhưng **không có controller/CI nào kiểm tra hiệu lực hoặc thu hồi**.

### 5.2. Năm chiều thu hẹp phạm vi

~~~mermaid
flowchart TD
    E["Yêu cầu ngoại lệ"] --> W["Workload cụ thể\nDeployment/Job/SA/Image"]
    E --> C["Control cụ thể\nWS-POD-002, không phải toàn policy pack"]
    E --> N["Namespace/environment\nchỉ scope được phê duyệt"]
    E --> T["Timebox\nexpiresAt + automatic review"]
    E --> A["Authority\nowner, approver, ticket, risk acceptance"]
    W --> G["Admission engine thực thi scope"]
    C --> G
    N --> G
    T --> G
    A --> G
~~~

Một ngoại lệ tốt giảm thiểu đồng thời **ai, ở đâu, vi phạm gì, đến khi nào, được phê duyệt bởi ai**. Nếu một chiều quá rộng, blast radius sẽ lớn dù bốn chiều còn lại hẹp.

### 5.3. Các trường dữ liệu tối thiểu nên quản lý

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| **exceptionId** | `EX-2026-042` | ID duy nhất, dễ audit |
| **policyId/control** | `WS-POD-002 / require-seccomp` | Chỉ xác định control được nới |
| **scope** | Namespace `telemetry-system`, Deployment `legacy-agent` | Không mở cho workload khác |
| **identity** | ServiceAccount `telemetry-system/agent` | Chống dùng lại ngoại lệ bằng Pod bất kỳ |
| **reason/risk** | Image vendor chưa hỗ trợ seccomp config mới | Phân tích rủi ro được chấp nhận |
| **compensatingControls** | Node pool riêng, NetworkPolicy, giảm RBAC | Giảm rủi ro còn lại |
| **requester/owner** | Chủ ứng dụng | Người chịu trách nhiệm sửa |
| **approver** | Security owner + platform owner | Phê duyệt độc lập |
| **createdAt/expiresAt** | ISO 8601 UTC | Cửa sổ hiệu lực rõ ràng |
| **remediationPlan** | Nâng image/vendor version trong sprint X | Đường thoát khỏi ngoại lệ |
| **ticket/PR/release** | Change request và Git commit | Dễ đối chiếu lịch sử |
| **status** | Proposed/Approved/Active/Expired/Revoked | Không nhầm đã đề xuất với đang được phép |

### 5.4. Biểu mẫu ngoại lệ mang tính tài liệu, không phải Kubernetes CRD

~~~yaml
# TÀI LIỆU NGHIỆP VỤ — KHÔNG PHẢI KUBERNETES API RESOURCE.
exceptionId: EX-2026-042
status: Approved
policy:
  id: WS-POD-002
  control: require-seccomp
scope:
  cluster: cluster-staging
  namespace: telemetry-system
  workloadKind: Deployment
  workloadName: legacy-agent
  serviceAccount: telemetry-system/legacy-agent
  imageDigest: sha256:PLACEHOLDER_APPROVED_DIGEST
reason: "Image vendor cần nâng cấp để khai báo seccomp phù hợp"
risk: "Giảm bảo vệ syscall cho một workload"
compensatingControls:
  - "Node pool giới hạn"
  - "NetworkPolicy egress tối thiểu"
  - "ServiceAccount không có cluster-admin"
owner: telemetry-team
approver:
  - platform-security
  - platform-operations
createdAt: "2026-11-01T00:00:00Z"
expiresAt: "2026-12-01T00:00:00Z"
remediationPlan: "Nâng image và loại bỏ ngoại lệ trước expiry"
trackingTicket: "SEC-EXAMPLE-042"
~~~

**Định dạng này chỉ dùng để giải thích**. Không thể `kubectl apply` vì không có `apiVersion/kind` Kubernetes. Nếu dùng Kyverno, Gatekeeper, ValidatingAdmissionPolicy hoặc admission webhook custom, phải chuyển yêu cầu này sang schema thực **theo phiên bản của engine** và có controller xử lý expiry/scope; không copy một CRD tưởng tượng vào cluster.

### 5.5. Ngoại lệ phải thật sự có khả năng hết hạn

Nếu chỉ ghi:

~~~yaml
expiresAt: "2026-12-01T00:00:00Z"
~~~

thì Kubernetes **không tự động thu hồi** tất cả ngoại lệ có trường đó. Cần một trong các cơ chế được kiểm thử:

- Admission rule kiểm tra timestamp/TTL theo dữ liệu tin cậy nếu engine hỗ trợ.
- Controller/reconciler gỡ hoặc vô hiệu hóa ngoại lệ khi hết hạn.
- CI/CD policy-as-code chặn merge/deploy nếu exception đã hết hạn, kết hợp reconciler với trạng thái cluster.
- Automation tạo cảnh báo trước expiry, PR/approval để renew hoặc revoke, kèm kiểm tra thực sau thời điểm hạn.

**Chỉ gửi email nhắc không được coi là enforcement.** Nếu không có tự động gỡ, phải nêu rõ kiểm soát thủ công, owner trực chiến, lịch chạy và bằng chứng thu hồi; ghi nhận rủi ro “có thể quá hạn”.

### 5.6. Không dùng labels/annotations tự do như chứng nhận phê duyệt

Ví dụ một policy engine được thiết kế sai:

~~~text
if Pod.metadata.annotations["security.example.com/exception"] == "yes":
    skip all security checks
~~~

Nếu người dùng có quyền tạo Pod, họ có thể tự thêm annotation và bỏ kiểm tra. Kết quả là ngoại lệ trở thành **quyền tự khai báo**.

Để ngoại lệ đáng tin, admission engine cần kiểm tra ít nhất:

- Exception object/record được security workflow kiểm soát, **không do subject tạo Pod tự sửa**.
- Object identity thực: namespace, serviceAccount, workload owner/UID hoặc dữ liệu không thể giả mạo dễ dàng.
- Control ID được phép nới; các controls khác vẫn áp.
- Expiry còn hiệu lực và status Approved/Active.
- Chữ ký/approval/revision nếu workflow yêu cầu.
- Quyền RBAC đối với resource ngoại lệ phải phân tách khỏi quyền deploy app.

**Không tin tuyệt đối vào Pod label có thể do developer tự đặt**. Workload name/labels có thể bị giả; thiết kế exception phải xét quyền create/patch workload của người gửi, Pod ownership và các trường có thể thay đổi.

### 5.7. Biện pháp bù trừ không biến rủi ro thành bằng không

Một legacy agent cần host networking hoặc volume host đặc biệt. Có thể dùng:

- Node pool/taints dành riêng với Pod placement có kiểm soát.
- SA ít quyền, token automount chỉ khi cần.
- NetworkPolicy egress giới hạn và kiểm tra CNI hỗ trợ với loại Pod tương ứng.
- Image digest/signature/vulnerability review, minimal filesystem permissions.
- Runtime alerts, syscalls monitoring, resource limits, audit retention.
- Kế hoạch nâng image và bỏ ngoại lệ.

Tuy nhiên **NetworkPolicy có thể không bảo vệ hostNetwork Pods như Pods mạng thông thường**, tùy CNI; taints/tolerations cũng không phải cơ chế bảo mật tuyệt đối. Compensating controls phải được **kiểm thử thực trên kiến trúc đó**, không chỉ viết thành checklist.

## 6. Vòng đời ngoại lệ: đề xuất, phê duyệt, triển khai, giám sát, thu hồi

### 6.1. State machine của ngoại lệ

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Rejected: Risk vượt mức / scope thiếu
    Proposed --> Approved: Đủ bằng chứng và approvers
    Approved --> Active: Reconciler áp vào đúng scope
    Active --> ReviewDue: Gần tới ngày hết hạn
    ReviewDue --> Active: Renewal được duyệt lại
    ReviewDue --> Expired: Không renewal
    Active --> Revoked: Phát hiện misuse / fix hoàn tất
    Approved --> Revoked: Kế hoạch thay đổi hủy
    Expired --> VerifiedClosed: Đã gỡ exception thực tế
    Revoked --> VerifiedClosed: Đã gỡ exception thực tế
    Rejected --> [*]
    VerifiedClosed --> [*]
~~~

**Chú ý trạng thái `Expired` khác `VerifiedClosed`.** Một record hết hạn trên giấy chưa chứng minh admission engine đã thôi cho phép vi phạm. Quy trình phải có bước xác minh thực tế.

### 6.2. Bước 1 — Người yêu cầu đưa bằng chứng

Trước khi duyệt, yêu cầu:

1. **Manifest/rendered Pod template** nào vi phạm control?
2. Policy ID và version nào đang enforce?
3. Tác động nếu không cấp ngoại lệ là gì: Deployment không rollout, agent mất chức năng, SLO hay SLA nào bị ảnh hưởng?
4. Tại sao sửa code/image ngay không khả thi?
5. Có phương án kiến trúc ít rủi ro hơn: chạy non-root, dùng port cao, bỏ hostPath, dùng volume CSI, tách component?
6. Scope tối thiểu: namespace, workload, image digest, serviceAccount, control, thời gian?
7. Remediation owner và deadline nào?
8. Compensating controls nào đã được test?

**Không nhận lý do “để CI xanh”, “không kịp thử”, “mọi workload đều cần”** nếu thiếu chứng cứ nghiệp vụ và đánh giá rủi ro.

### 6.3. Bước 2 — Đánh giá mức rủi ro

Một ma trận thực hành:

| Yêu cầu | Rủi ro sơ bộ | Hướng xử lý |
| --- | --- | --- |
| Image thiếu khai báo seccomp, vẫn chạy non-root và không có host access | Trung bình, tùy workload | Có thể ngoại lệ ngắn hạn kèm migration |
| Container muốn `privileged: true` trên worker nodes dùng chung | Cao | Ưu tiên thay kiến trúc, nếu không cần isolated nodes và phê duyệt đặc biệt |
| DaemonSet security agent cần đọc host logs có giới hạn | Cao/đặc thù | Đánh giá quyền hostPath cụ thể, read-only và runtime isolation |
| Application muốn quyền `get/list secrets` toàn namespace | Cao | Xem xét Secret projection/identity; hạn chế quyền theo use case |
| Pod yêu cầu hostNetwork chỉ để mở port HTTP thông thường | Không hợp lý | Dùng Service/Ingress/Gateway; từ chối ngoại lệ |
| Workload muốn bỏ image signature verification vì không có provenance | Cao | Yêu cầu ký/verify image hoặc registry kiểm soát; exception chỉ khi có risk approval |

Đây là **gợi ý đánh giá**, không phải thang severity cố định của Kubernetes. Quyết định cần bối cảnh threat model và policy tổ chức.

### 6.4. Bước 3 — Phê duyệt độc lập

Người viết/triển khai workload không nên là người duy nhất phê duyệt ngoại lệ của chính mình. Pattern:

~~~text
Requester: Service owner
Reviewer 1: Platform security
Reviewer 2: Kubernetes platform operator
Optional: Compliance/data owner cho dữ liệu nhạy cảm
Implementation: GitOps/reconciler với service identity có quyền giới hạn
Evidence: PR, change ticket, risk record, automated tests
~~~

**Đừng cấp cho developer quyền sửa toàn bộ admission exceptions CRD** chỉ để họ có thể tự mở khóa. RBAC, CODEOWNERS, branch protections và admission policy trên chính exception resources phải hạn chế đối tượng có thể activate.

### 6.5. Bước 4 — Kích hoạt có kiểm soát

Một ngoại lệ đã Approved chỉ thành Active khi:

- Configuration được merge từ PR đã review.
- Controller policy/exception tồn tại trong cluster đích và **được reconcile thành công**.
- Phạm vi match đúng workload và control.
- Có test **positive** (đúng workload được phép) và **negative** (Pod khác không được phép).
- Có audit/metrics và owner biết thời điểm kích hoạt.
- Có expiry thực được engine hoặc automation quản lý.

Nếu record đã Approved nhưng controller chưa nhận object (schema lỗi, RBAC thiếu, reconcile fail), **không báo ngoại lệ Active**.

### 6.6. Bước 5 — Rà soát trong thời hạn

Ngoại lệ đang hoạt động phải được theo dõi:

- Policy violation volume theo ngày/namespace/control.
- Pod/Deployment thực dùng ngoại lệ, image digest và ServiceAccount.
- Các cập nhật image/Pod template có thể bỏ được ngoại lệ chưa.
- Workload mới xuất hiện trong cùng namespace có lợi dụng scope rộng không.
- Runtime alerts/Node security incidents liên quan.
- Số ngày còn lại trước expiry.
- Chủ sở hữu còn làm việc tại nhóm đó không.

Không cần công bố dữ liệu Secret/credential để chứng minh một rule bị vi phạm; ghi metadata có kiểm soát và redaction.

### 6.7. Bước 6 — Gia hạn là một quyết định mới

Đối với ngoại lệ còn 7 ngày:

~~~text
EX-2026-042
Status: ReviewDue
Current expiry: 2026-12-01
Requested renewal: +14 days
Evidence:
  vendor image release đã chậm
  interim controls đã được kiểm chứng
Approvers:
  security + platform
Next review:
  trước ngày hết hạn mới
~~~

**Không tự gia hạn vô hạn khi không có người phản đối.** Nếu chủ ứng dụng không nộp bằng chứng hoặc rủi ro không còn được chấp nhận, automation phải thu hồi/khóa ở thời điểm hạn theo thiết kế; nếu việc thu hồi có thể chặn workload quan trọng, phải có kế hoạch operational và escalation **trước khi expiry**, không âm thầm kéo dài ngoại lệ.

### 6.8. Bước 7 — Thu hồi, kiểm chứng âm tính, lưu hồ sơ

Khi ứng dụng đã đáp ứng policy:

1. Thay image/manifest loại bỏ cấu hình cần ngoại lệ.
2. Kiểm tra manifest pass policy enforce **không còn exception**.
3. Gỡ exception từ source of truth và cluster bằng reconciler có quyền.
4. Test workload khác tiếp tục bị chặn nếu vi phạm control.
5. Test workload từng ngoại lệ cũng bị chặn khi tái đưa manifest cũ vào **server-side dry-run**.
6. Xác minh không có stale exception CRD/annotations/namespace labels.
7. Archive risk record, commit, thời gian đóng và bằng chứng.

**Chỉ xóa tệp exception trong Git chưa chứng minh ngoại lệ đã được gỡ trên cluster** nếu sync fail hoặc controller đang dừng.

## 7. Rollout chính sách theo giai đoạn: tránh “bật một lần cho tất cả”

### 7.1. Chuỗi rollout khuyến nghị

~~~mermaid
flowchart LR
    INV["Inventory & threat model"] --> DRY["CI tests và server dry-run"]
    DRY --> WARN["Warn/Audit ở môi trường mục tiêu"]
    WARN --> FIX["Remediate workload và exceptions"]
    FIX --> PILOT["Enforce một namespace canary"]
    PILOT --> WAVES["Wave rollout theo mức rủi ro"]
    WAVES --> VERIFY["SLO + admission metrics + audit"]
    VERIFY -->|Ổn| RELEASE["Đóng release và lên kế hoạch version sau"]
    VERIFY -->|Không ổn| BACK["Tạm dừng wave / rollback scope hẹp"]
    BACK --> FIX
~~~

### 7.2. Inventory trước thay đổi

Lập danh sách:

- Namespaces và owner/team.
- Workloads: Deployments, StatefulSets, DaemonSets, Jobs, CronJobs, operator Pods.
- Images và securityContext của Pod + initContainers + ephemeralContainers nếu có.
- ServiceAccount, RBAC, admission exemptions hiện hành.
- Policy engines và phiên bản.
- PSA enforce/warn/audit labels, version pin.
- Pods có hostNetwork/hostPID/hostIPC/hostPath/privileged/capabilities đặc biệt.
- Workloads cần node/system access có thật và lý do.
- Cluster version, node runtime/CNI/CSI và Pod Security defaults.

Không cần **đọc Secret values** để kiểm kê Pod securityContext; tối thiểu chỉ đọc metadata/Pod specs trong phạm vi được phép.

### 7.3. Phân nhóm theo rủi ro và hành vi deployment

| Nhóm | Ví dụ | Wave gợi ý |
| --- | --- | --- |
| **Ứng dụng stateless chuẩn** | API non-root, no host access, seccomp mặc định | Pilot restricted sớm |
| **Batch jobs** | CronJob chạy ít, không tái tạo liên tục | Test cả lịch chạy khi policy thay đổi |
| **Stateful workloads** | Database PVC/RBAC/CSI, maintenance windows | Kiểm thử riêng, rollback nghiêm ngặt |
| **DaemonSets/platform agents** | Logging, monitoring, CNI/CSI | Tách policy scope, security review đặc thù |
| **Legacy image** | Chạy root, ghi vào rootfs, thêm capabilities | Remediation plan trước enforce |
| **Third-party operators** | Tự tạo Pod/CRDs nhiều loại | Test manifests do controller sinh, không chỉ Operator Deployment |

Một Deployment template pass policy chưa đủ nếu operator/Job runtime tự sinh Pod khác securityContext. Cần nhìn **đường sinh Pod thực tế**.

### 7.4. Canary là kiểm thử ranh giới thật

Canary policy nên gồm:

- Một namespace thử thuộc owner rõ, đại diện workload đủ loại.
- Policy release version cụ thể.
- Positive/negative test cases.
- Ứng dụng có health/SLO và metric admission denials.
- Thời gian quan sát đủ bao phủ **rolling update, autoscaling, restart, Job schedules**, không chỉ một phút sau apply.
- Khả năng rollback không ảnh hưởng toàn cluster.

Chỉ thấy các Pod cũ Running không chứng minh rollout thành công; phải chủ động thử tạo Pod mới đáp ứng policy và Pod mới vi phạm trong phạm vi lab bằng dry-run.

### 7.5. “Freeze” đúng nghĩa

Trong một đợt policy rollout có nhiều applications, nên tránh đồng thời:

- Nâng Kubernetes control plane.
- Nâng CNI/CSI lớn.
- Đổi toàn bộ images sang tag mới.
- Đổi image registry/signing.
- Triển khai bản policy engine mới.
- Thêm nhiều ngoại lệ khẩn cấp không review.

Không nhất thiết cấm mọi thay đổi; mục tiêu là **giảm biến số** để khi có failure có thể xác định do policy revision hay hạ tầng/ứng dụng.

### 7.6. Đo đủ cả security và reliability

Một policy release tốt cần đạt:

| Trục | Bằng chứng |
| --- | --- |
| **Security** | Pod vi phạm bị từ chối tại enforce; tỷ lệ vi phạm giảm |
| **Correctness** | Pod hợp lệ được nhận, không có false positives quan trọng |
| **Operational** | Deployment/Job/DaemonSet tiếp tục reconcile |
| **Availability** | Ready/Available replicas, SLO latency/error không xuống quá ngưỡng |
| **Change control** | GitOps revision khớp cluster, approvals đầy đủ |
| **Exception hygiene** | Ngoại lệ active đều còn hạn, scoped đúng, có owner |
| **Rollback** | Có thể quay về release trước mà không làm mất kiểm soát khác |

Policy đã chặn được Pod không an toàn nhưng **làm hệ thống liên tục mất khả năng tạo Pod thay thế** cần xử lý như sự cố availability, không tuyên bố thành công chỉ vì quy tắc chặn đang hoạt động.

## 8. GitOps, drift và bảo vệ nguồn chân lý chính sách

### 8.1. Desired vs actual policy

Trong Kubernetes, nguyên tắc trạng thái mong muốn cũng áp dụng cho cấu hình bảo mật:

~~~text
Git source:
  namespace app-prod enforce=restricted, version=v1.30

Rendered manifests:
  namespace app-prod enforce=restricted, version=v1.30

Live cluster:
  namespace app-prod enforce=baseline, version=latest

→ Drift: cluster đang bảo vệ yếu hơn cấu hình đã được review.
~~~

GitOps/controller có thể phát hiện hoặc reconcile drift tùy cài đặt. Nhưng người vận hành cũng cần:

- Quan sát trạng thái sync/health của ứng dụng GitOps.
- Tìm modifications trực tiếp qua API audit.
- So sánh resource YAML thực với rendered manifests.
- Xác định ai có quyền patch Namespace labels/ValidatingAdmissionPolicy/engine CRDs.
- Tách quyền deploy workload khỏi quyền sửa admission policies.

**Không chỉ tin Git đang có `enforce: restricted`** nếu API server thực vẫn áp `baseline` hoặc policy engine đang lỗi.

### 8.2. Policy lifecycle không nên dựa vào cluster-admin của mọi developer

Một mô hình quyền:

~~~text
Developer:
  - Đề xuất policy change/exception bằng PR
  - Deploy workload trong namespace được phép
  - Không được tự sửa enforce labels hoặc exception bindings

Security reviewer:
  - Review control, risk, exception scope, expiry

Platform operator/GitOps identity:
  - Reconcile policy bundle và admission resources theo quyền tối thiểu
  - Có thể sửa namespace policy labels thuộc phạm vi quản trị

Audit automation:
  - Read-only inventory, báo drift và exception expiry
~~~

Nếu mọi developer có quyền `patch namespaces` hoặc modify các exception policies, việc review trên Git có thể bị bypass. **Bảo vệ đường triển khai policy là một phần của policy**.

### 8.3. Source of truth cho ngoại lệ

Ngoại lệ cần nằm trong cùng quy trình code review với policy, hoặc trong hệ quản lý rủi ro có linkage được kiểm chứng:

~~~text
Exception request EX-2026-042
  ↓ approved
PR thay exception registry
  ↓ CI kiểm tra scope/TTL/approvers
GitOps apply exception resource hợp lệ
  ↓ reconcile
Cluster admission áp ngoại lệ đúng scope
  ↓ telemetry
Expiry automation remove
  ↓ verification
Policy test xác minh deny trở lại
~~~

Không đặt ngoại lệ ở một wiki riêng rồi kỳ vọng policy engine tự biết. Không sửa trực tiếp CRD live nếu source Git sẽ overwrite hoặc không có lịch sử phê duyệt.

### 8.4. Dùng commit hash và release tag để điều tra

Khi một Pod bị từ chối đột ngột, cần trả lời:

1. Policy release nào đang active tại thời điểm request?
2. Commit/review nào đổi rule hoặc scope?
3. Controller/CRD version hiện tại?
4. Pod template image digest/Helm values nào đã được render?
5. Có ngoại lệ nào vừa hết hạn hoặc bị revoke?
6. Cấu hình live có drift so với release không?

Thông tin này thường quan trọng hơn việc một file có tên `policy-final-v3-new.yaml`. **Tên file không phải định danh phiên bản đáng tin cậy**.

### 8.5. Chống thay đổi ngoài luồng

Kiểm soát bổ sung:

- Branch protections/CODEOWNERS cho thư mục policy/exception.
- Required CI policy tests trước merge.
- Chữ ký commit/release hoặc provenance theo khả năng tổ chức.
- RBAC giới hạn patch/delete các admission resources và namespace labels.
- API audit cho thay đổi policies, bindings, exception resources.
- Drift alert, không chỉ sync một lần sau deploy.
- Thủ tục emergency change có owner, TTL và post-incident review.

Một break-glass action hợp lệ vẫn phải được audit và **reconcile thành thay đổi được phê duyệt hoặc revert** sau khi xử lý sự cố.

## 9. CI/CD kiểm thử policy và ngoại lệ

### 9.1. Những bước tối thiểu của pipeline

~~~mermaid
flowchart TD
    PR["Pull request policy hoặc exception"] --> SCHEMA["Schema/YAML validation"]
    SCHEMA --> UNIT["Policy unit tests: allow/deny"]
    UNIT --> SCOPE["Exception scope + TTL + ownership tests"]
    SCOPE --> RENDER["Render Helm/Kustomize manifests"]
    RENDER --> SIM["Policy evaluation với manifests thực"]
    SIM --> APPROVAL["Code review + security sign-off"]
    APPROVAL --> CANARY["GitOps canary rollout"]
    CANARY --> VERIFY["Live policy/admission kiểm chứng"]
~~~

Không có một CLI universal cho mọi engine. Kyverno CLI, Gatekeeper/OPA `conftest`, CEL/unit test tooling và server-side admission dry-run có **cú pháp, coverage, phiên bản và giới hạn riêng**. Thiết kế pipeline từ engine thực tế, không copy lệnh chưa xác minh.

### 9.2. Test manifest sau khi render

Helm/Kustomize có thể tạo securityContext khác với template trong repository vì:

- Values theo environment làm `privileged` bật ở production.
- Chart dependency/sidecar injector thêm container thiếu `allowPrivilegeEscalation: false`.
- Kustomize patch bỏ `seccompProfile` ở một overlay.
- Job hooks và CronJob Pod templates không được test cùng Deployment.
- Init containers/ephemeral containers có controls riêng bị quên.

Nên test **rendered Pod template** của:

~~~text
Deployment
StatefulSet
DaemonSet
Job
CronJob
Pod
Helm hooks / operator-generated workloads khi có thể
~~~

Đừng chỉ scan một tệp Deployment mẫu rồi coi toàn namespace tuân thủ.

### 9.3. Test âm tính phát hiện lỗi policy bị vô hiệu hóa

Khi policy engine/cluster nâng phiên bản, test positive có thể vẫn pass dù rule **không còn được áp**. Ví dụ:

~~~text
Valid Pod → admitted
Invalid privileged Pod → admitted  ← REGRESSION nghiêm trọng
~~~

Negative tests phải giữ những manifest vi phạm đã biết và xác minh **deny** khi scope enforce. Với scope warn/audit, kỳ vọng warning/audit evidence thay vì deny. Điều này giúp phân biệt “policy không còn thực thi” với “tất cả workload giờ đều an toàn”.

### 9.4. Test ngoại lệ ngoài phạm vi

Một ngoại lệ đúng cho `namespace A / Deployment X / control C` cần test:

| Test | Ngoại lệ có hiệu lực? |
| --- | --- |
| Namespace A, đúng workload X, đúng control C, còn hạn | **Có** nếu engine thực hiện đúng |
| Namespace B, cùng tên X, control C | **Không** |
| Namespace A, workload Y, control C | **Không** |
| Namespace A, workload X, control D khác | **Không** |
| Namespace A, workload X, control C, hết hạn | **Không** |
| Namespace A, copy annotation từ X sang Pod bất kỳ | **Không** |
| Exception đã bị revoke nhưng cache chưa đồng bộ | Phải phát hiện, không coi success |

Với mỗi hàng, cần xác định **identity/ownership** và cách engine match. Dựa riêng vào tên Pod hoặc label do user tự đặt có thể tạo lỗ hổng mạo danh.

### 9.5. Điều kiện từ chối CI theo exception governance

Những kiểm tra hữu ích:

~~~text
Reject if:
  policyId không tồn tại
  namespace/workload scope dùng wildcard không được phép
  approver trùng requester trong nhóm rủi ro cao
  expiresAt đã ở quá khứ
  thời hạn vượt giới hạn quy định mà không có approval
  không có owner hoặc remediationPlan
  exception không gắn ticket/PR đã review
  imageDigest hoặc ServiceAccount scope bị bỏ trống khi bắt buộc
  control "all" thay vì control ID cụ thể
  ngoại lệ vào production nhưng chỉ có staging approval
~~~

Đây là **quy tắc policy-as-code đề xuất**, không phải default validators của Kubernetes. Phải triển khai chúng bằng CI/controller thực và test chặn đúng.

### 9.6. Không biến CI log thành đường lộ dữ liệu

CI có thể render Kubernetes manifests chứa:

- Image pull credentials hoặc Secret references.
- Environment variables/ConfigMaps có dữ liệu nhạy cảm.
- Private registry locations, hostname nội bộ, cert information.
- ServiceAccount token nếu triển khai sai.

Khi chạy policy tests:

- Dùng dummy fixtures thay vì credentials thật.
- Không in toàn bộ Secret YAML hoặc Helm `--debug` output vào logs công khai.
- Redact request payload có token, authorization headers.
- Giới hạn retention và access đối với policy test artifacts.
- Không lưu admission audit response bodies có Secret data khi không cần.

Policy compliance không được xây dựng bằng cách **làm rò dữ liệu nhạy cảm trong pipeline compliance**.

### 9.7. Server-side dry-run có ích nhưng không phải bản sao production

~~~bash
kubectl apply --dry-run=server -f pod-example.yaml
~~~

Server-side dry-run hỏi API server kiểm tra request mà **không lưu đối tượng**. Nó có thể chạy admission checks phù hợp và trả lỗi vi phạm. Nhưng:

- Phụ thuộc API version, scope, namespace labels và admission configuration hiện tại.
- Một số webhooks có `sideEffects` không tương thích dry-run sẽ khiến request dry-run không được xử lý như apply thật.
- Không tạo Pod, nên không phát hiện được lỗi image pull, scheduling, CSI mount hoặc app readiness.
- Không thay thế kiểm thử policy engine CLI và GitOps rendered manifests.
- Không dự đoán chính xác mọi thao tác do controller thực hiện về sau.

**Dry-run an toàn hơn apply trực tiếp Pod vi phạm**, nhưng nếu bạn kiểm thử trên namespace production, vẫn cần quyền và quy trình được phê duyệt; không dùng lab để dò quy tắc bảo mật trên cluster người khác.

## 10. Quan sát chính sách, vi phạm và trạng thái ngoại lệ

### 10.1. Tối thiểu cần ba lớp tín hiệu

| Lớp | Tín hiệu | Câu hỏi |
| --- | --- | --- |
| **Desired** | Git revision, policy pack version, exception registry | Ta đã phê duyệt policy gì? |
| **Actual admission** | Namespace labels, policy resources, controller health, admission result | Cluster đang thực thi cái gì? |
| **Outcome** | Denied requests, warnings, audit annotations, Deployment Available, incidents | Policy có ngăn vi phạm và giữ workload khỏe? |

Chỉ đếm denials không đủ: số denials về 0 có thể vì mọi workload đã sửa, **hoặc** policy engine đã tắt. Cần kết hợp canary negative test để biết engine vẫn hoạt động.

### 10.2. Dashboard vận hành

Các chỉ số nên theo dõi:

- Tổng policy violations theo policy ID/severity/namespace/owner.
- Admission deny count và tỉ lệ false positive sau release.
- Số namespace ở `warn/audit/enforce` theo PSS version.
- Policy engine/webhook availability, latency, timeouts và failurePolicy.
- Số exceptions đang Active, sắp hết hạn trong 7/14/30 ngày, quá hạn.
- Exceptions được gia hạn nhiều lần hoặc thiếu remediation owner.
- Policy drift giữa GitOps và cluster.
- Deployment/StatefulSet/DaemonSet/Job failures do admission.
- SLO/latency/5xx sau mỗi policy wave.

Metric names chính xác phụ thuộc admission provider, kube-state-metrics, API audit pipeline và policy engine. **Không giả định một Prometheus metric có ở mọi cluster**; cần tra exporter/version đang dùng.

### 10.3. Báo động quan trọng

Ví dụ các sự kiện cần cảnh báo:

~~~text
CRITICAL:
  Policy engine unavailable và configured fail-open
  Namespace production bị đổi enforce=restricted → privileged
  ClusterRoleBinding mới cho policy exception editors quá rộng

HIGH:
  Exception quá hạn nhưng vẫn match workload
  Policy pack drift so với Git sau hơn một chu kỳ reconcile
  Tỷ lệ admission deny tăng đột biến sau policy rollout

WARNING:
  Ngoại lệ sắp hết hạn trong 7 ngày
  Có manifest mới cảnh báo restricted tại staging
  Workload tự tăng các flags host access/capabilities
~~~

Severity và ngưỡng phải được tổ chức hiệu chỉnh. **Một lượng cảnh báo lớn không tự bảo đảm policy nghiêm ngặt**; cần kiểm tra signal-to-noise và false negatives.

### 10.4. Audit log ghi gì và không nên ghi gì?

Metadata hữu ích:

~~~text
timestamp
cluster / namespace
authenticated user / groups / ServiceAccount
verb, API group, resource, name
policy ID, policy version
decision (allowed / warning / audit / denied)
exception ID nếu áp dụng
GitOps revision và rollout wave
~~~

Tránh lưu plaintext Secret values, full request bodies chứa credentials, private keys, tokens hoặc payload người dùng khi không cần. Kubernetes audit levels như `RequestResponse` có thể ghi dữ liệu nhạy cảm nếu cấu hình quá rộng. Security telemetry phải có **least privilege, retention và redaction**.

### 10.5. Admission webhook lỗi: fail-open hay fail-closed?

Một validating webhook có thể có `failurePolicy` quyết định hành vi khi webhook **không thể được gọi hoặc trả lỗi thuộc nhóm failure**. Hai lựa chọn thường gặp:

- `Fail`: request phù hợp có thể bị từ chối khi webhook không đánh giá được, ưu tiên không để lọt vi phạm nhưng ảnh hưởng availability.
- `Ignore`: một số failure được bỏ qua, giảm nguy cơ outage do webhook nhưng có thể mất enforcement tạm thời.

**Đây không phải chế độ warn/audit/enforce của PSA**. Chúng thuộc các cơ chế/cấu hình khác nhau. Đánh giá theo criticality, availability của webhook, timeout, HA, phạm vi match và cơ chế phát hiện bypass. Không chuyển toàn bộ webhook production sang `Ignore` chỉ để làm deploy xanh.

### 10.6. Khi policy engine chết, phải biết còn gì đang chặn

Ví dụ:

~~~text
PSA restricted vẫn chạy ở API server
Kyverno image provenance policy webhook mất kết nối

→ PSA có thể vẫn chặn privileged Pods,
  nhưng image provenance checks có thể không còn hiệu lực
  tùy failurePolicy và engine health.
~~~

**Đừng đánh đồng “có PSA” với “mọi admission security controls còn hoạt động”**. Kiểm tra từng policy type và cơ chế enforcement thực.

## 11. Lab an toàn: ghim phiên bản PSS và chuyển từ cảnh báo sang từ chối

### 11.1. Mục tiêu lab

Bạn sẽ thực hiện **trên namespace lab thuộc quyền sở hữu**:

1. Xác nhận Kubernetes version, quyền tạo/đọc namespace và PSA đã được bật.
2. Chọn một **PSS version đã được API server hỗ trợ** và ghim vào nhãn namespace thử.
3. Dùng `enforce=baseline`, `warn/audit=restricted` để nhận biết vi phạm mà **không tạo Pod vi phạm**.
4. Dùng `kubectl apply --dry-run=server` kiểm tra hai manifest: một Pod đạt restricted và một Pod không đạt restricted.
5. Nâng `enforce=restricted` cho namespace lab, chạy lại test âm tính và quan sát admission deny.
6. Ghi lại evidence gồm namespace labels, policy version, command, status/reason và kết quả dự kiến.
7. Dọn đúng tài nguyên tự tạo; không chạm tới namespace ứng dụng thật.

**Tất cả manifest cố ý vi phạm đều chỉ được server-side dry-run.** Không triển khai privileged Pod, hostPath Pod, hostNetwork Pod hoặc bất kỳ container có quyền host đặc biệt để “chứng minh” policy.

### 11.2. Điều kiện và cảnh báo

- Cluster sandbox/staging được tổ chức cho phép; không sử dụng production.
- Có quyền tạo namespace riêng hoặc namespace lab được cấp, và quyền cập nhật nhãn Pod Security của **chính namespace đó**.
- PSA đã được bật và không có cấu hình exemptions làm mất hiệu lực với danh tính/namespace lab.
- Kubernetes version hỗ trợ PSS version dự định pin; ví dụ bên dưới dùng `v1.30` **chỉ nếu cluster phù hợp**. Cluster cũ hơn phải dùng bản được hỗ trợ và kiểm tra policy semantics.
- Có quyền tạo/check Pod trong lab, không cần quyền sửa kube-apiserver admission configuration.
- Admission policies khác của tổ chức có thể từ chối manifest vì lý do khác PSS; cần đọc message, không quy mọi failure về PSA.
- Không thay labels ở namespace không thuộc quyền sở hữu hoặc namespace có workloads người khác.

**Lab này không chạy Kubernetes cluster thật trong phạm vi soạn tài liệu.** Đây là các bước được người học thực hiện sau khi có phê duyệt môi trường.

### 11.3. Kiểm tra trước khi thay namespace

Các lệnh chỉ đọc:

~~~bash
kubectl config current-context
kubectl version
kubectl get namespace pss-policy-lab
kubectl get namespaces --show-labels
kubectl auth can-i create namespaces
kubectl auth can-i update namespaces
kubectl auth can-i create pods -n pss-policy-lab
~~~

`kubectl version` cho biết client/server khi kết nối được, nhưng không tự chứng minh toàn bộ cơ chế policy đã bật. `get namespaces --show-labels` có thể hiển thị metadata namespace; chỉ dùng khi được phép và không công bố tên/môi trường nội bộ.

Nếu không có quyền tạo/label namespace, **dừng lab thay đổi**. Có thể thực hiện phần phân tích YAML và nhờ platform owner cung cấp kết quả trên sandbox. Không cần xin cluster-admin.

### 11.4. Tạo namespace thực hành

Chỉ khi namespace chưa tồn tại, quyền tạo đã có và tên này thuộc sở hữu riêng của bạn:

~~~bash
kubectl create namespace pss-policy-lab
kubectl get namespace pss-policy-lab --show-labels
~~~

Đừng tạo lại nếu tên đã tồn tại do người khác quản lý. Phải kiểm tra namespace rỗng hoặc được cấp chỉ dành cho bài; nếu không, chọn tên riêng và thay đồng bộ trong lệnh/manifests.

### 11.5. Bắt đầu `baseline enforce`, `restricted warn/audit`

Ví dụ sau **giả định cluster hỗ trợ PSS v1.30**; trong môi trường khác hãy thay tất cả `v1.30` bằng version đã được phê duyệt, và kiểm tra compatibility:

~~~bash
kubectl label namespace pss-policy-lab \
  pod-security.kubernetes.io/enforce=baseline \
  pod-security.kubernetes.io/enforce-version=v1.30 \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/warn-version=v1.30 \
  pod-security.kubernetes.io/audit=restricted \
  pod-security.kubernetes.io/audit-version=v1.30 \
  --overwrite

kubectl get namespace pss-policy-lab --show-labels
kubectl get namespace pss-policy-lab -o yaml
~~~

**Scope:** các labels ở trên áp cho **namespace `pss-policy-lab`**, không phải một Pod. Với Pod vi phạm restricted nhưng vẫn thỏa baseline, request có thể được chấp nhận theo enforce và kèm warning; audit có thể ghi violation khi audit pipeline phù hợp.

### 11.6. Manifest Pod đạt restricted

Lưu thành `pod-compliant.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: compliant-sample
  namespace: pss-policy-lab
  labels:
    app.kubernetes.io/name: pss-policy-lab
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 300"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Phân tích:

- Chạy `runAsNonRoot` và UID/GID không phải root.
- Seccomp `RuntimeDefault` được khai báo ở Pod.
- Container không được privilege escalation, bỏ toàn bộ Linux capabilities theo yêu cầu restricted liên quan.
- Không dùng host namespaces, hostPath, privileged container hoặc mount credentials mặc định.
- CPU/memory requests/limits nhỏ, không có Service/Ingress/public port.

**Đây là mẫu phù hợp với các yêu cầu PSS restricted liên quan được mô tả**, nhưng admission khác vẫn có thể yêu cầu image signature, registry allowlist, label, scan status hoặc các trường bổ sung. Không bảo đảm pass mọi cluster.

### 11.7. Manifest Pod cố tình không đạt restricted, nhưng không chạy thật

Lưu thành `pod-noncompliant.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: noncompliant-dryrun-only
  namespace: pss-policy-lab
  labels:
    app.kubernetes.io/name: pss-policy-lab
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 300"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: true
        capabilities:
          drop: ["ALL"]
~~~

Manifest này **cố ý thiếu** `runAsNonRoot` và `seccompProfile`, đồng thời bật `allowPrivilegeEscalation: true`. Nó không đáp ứng một số kiểm soát restricted; điều đó **không đồng nghĩa nó là Pod exploit**. Mục tiêu chỉ là tạo điều kiện test admission mà **không lưu object hay chạy container**.

**Chỉ chạy với `--dry-run=server`. Không `kubectl apply` thông thường manifest này ngay cả khi namespace đang `enforce=baseline`.**

### 11.8. Kiểm thử với baseline enforce

~~~bash
kubectl config current-context
kubectl get namespace pss-policy-lab --show-labels

# Pod compliant, chỉ hỏi admission, không tạo resource:
kubectl apply --dry-run=server -f pod-compliant.yaml

# Pod cố tình không restricted, vẫn chỉ dry-run:
kubectl apply --dry-run=server -f pod-noncompliant.yaml

# Xác minh không có Pod nào được tạo bởi dry-run:
kubectl -n pss-policy-lab get pods
~~~

Kết quả có thể:

- `compliant-sample` được đánh giá hợp lệ.
- `noncompliant-dryrun-only` qua `baseline` nhưng có **warnings** về `restricted`, nếu PSA warn được cấu hình và không bị admission policy khác chặn.
- `kubectl get pods` không có những Pod thử trên, vì server-side dry-run không persist object.

**Không khẳng định message cụ thể tuyệt đối**: version PSS, client, API server và các admission webhooks khác có thể ảnh hưởng warning/deny. Nếu có lỗi `Forbidden` do RBAC hoặc engine policy khác, ghi đúng nguyên nhân.

### 11.9. Nâng riêng namespace lab lên restricted enforce

Sau khi xác nhận đúng namespace và chỉ có tài nguyên lab:

~~~bash
kubectl label namespace pss-policy-lab \
  pod-security.kubernetes.io/enforce=restricted \
  --overwrite

kubectl get namespace pss-policy-lab --show-labels

# Positive test:
kubectl apply --dry-run=server -f pod-compliant.yaml

# Negative test: kỳ vọng PSA từ chối do restricted:
kubectl apply --dry-run=server -f pod-noncompliant.yaml
~~~

Với PSA restricted được bật đúng và manifest vi phạm, request thứ hai **được kỳ vọng bị từ chối**, thường báo rằng Pod vi phạm PodSecurity standard. **Exit code khác 0 ở negative test là kết quả mong đợi** nếu reason đúng; không “sửa cho xanh” bằng cách tắt enforce.

Nếu Pod vi phạm vẫn được admit trong dry-run:

1. Kiểm tra namespace của request có đúng `pss-policy-lab` không.
2. Kiểm tra namespace labels và pinned version.
3. Kiểm tra PSA admission có bật/exemptions tương ứng không.
4. Kiểm tra manifest thực gửi lên API và lỗi có bị bỏ qua bởi tool wrapper không.
5. Nhờ platform owner kiểm tra cấu hình nếu có khác biệt.

**Đây là tín hiệu cần điều tra policy enforcement, không phải lý do thử chạy Pod nguy hiểm thật.**

### 11.10. Ghi bảng kết quả và phiên bản

| Trường | Giá trị cần ghi |
| --- | --- |
| Cluster/context | Sandbox context đã được phê duyệt |
| Kubernetes server version | Kết quả `kubectl version` |
| PSS pinned version | Version thực trên namespace, ví dụ `v1.30` |
| Test 1 | Compliant Pod dry-run pass/fail và reason |
| Test 2 | Noncompliant Pod ở baseline enforce + restricted warn |
| Test 3 | Noncompliant Pod ở restricted enforce |
| Admission alternatives | Có webhooks/constraints khác ảnh hưởng không |
| Evidence | Command, timestamp, redacted output, owner |

Ghi kết quả cụ thể thay vì chỉ chép “PASS”. Negative test chỉ pass khi failure **đến từ chính control cần kiểm tra** hoặc lý do được phân tích rõ.

### 11.11. Dọn lab

Nếu chỉ dùng dry-run, không có Pod nào do lab tạo. Xác minh:

~~~bash
kubectl config current-context
kubectl -n pss-policy-lab get pods
kubectl get namespace pss-policy-lab --show-labels
~~~

Nếu **chính bạn tạo** namespace chỉ cho lab, được phép xóa và đã xác minh không có resources ngoài phạm vi:

~~~bash
kubectl delete namespace pss-policy-lab
~~~

**Lệnh xóa namespace có thể xóa mọi resource bên trong và gây mất dữ liệu.** Không chạy nếu namespace thuộc người khác, có PVC/Secret/workload thật hoặc không có approval. Nếu một namespace riêng đã được platform cấp để tái sử dụng, để platform owner quản lý labels/cleanup thay vì xóa.

### 11.12. Nếu không có quyền namespace update: bài đọc hiểu thay thế

Trên giấy, phân tích bảng:

| Namespace labels | Pod compliant | Pod không restricted nhưng đạt baseline |
| --- | --- | --- |
| `enforce=baseline, warn=restricted` | Thường được admit | Có thể admit + warning restricted |
| `enforce=restricted, warn=restricted` | Thường được admit | Bị deny khi vi phạm restricted |
| `enforce=privileged, audit=restricted` | Thường được admit | Không bị PSA enforce chặn; violation có thể audit |

Giả định PSA được bật, không có exemption, không có admission policy khác và version phù hợp. **Bài toán lý thuyết không thay bằng chứng đã test trên cluster thực**.

## 12. Lab tư duy: kiểm chứng ngoại lệ đúng scope và hết hạn

**Không triển khai một exception CRD giả** vì schema thực phụ thuộc engine. Lab này là bộ kiểm thử tư duy mà người học có thể đưa vào CI khi sử dụng engine đã được phê duyệt.

### 12.1. Đề bài

Giả sử policy `WS-POD-002` yêu cầu `seccompProfile: RuntimeDefault`. Một vendor agent chưa nâng image, được phê duyệt ngoại lệ:

~~~text
Exception ID: EX-2026-042
Scope:
  cluster: staging-cluster
  namespace: telemetry-system
  workload: Deployment/legacy-agent
  serviceAccount: telemetry-system/legacy-agent
  imageDigest: digest được phê duyệt
Control:
  chỉ require-seccomp
Validity:
  01/11/2026 00:00 UTC → 01/12/2026 00:00 UTC
Approvers:
  platform-security + platform-operations
~~~

### 12.2. Ma trận kiểm thử

| Request | Kỳ vọng |
| --- | --- |
| Legacy agent đúng image/SA/namespace, trong hạn, thiếu seccomp | Được miễn **duy nhất** kiểm tra seccomp nếu engine thực thi đúng |
| Legacy agent đồng thời `privileged: true` | Vẫn bị từ chối bởi rule cấm privileged |
| Pod `another-app` cùng namespace, thiếu seccomp | Bị từ chối |
| Pod có cùng tên ở namespace khác, thiếu seccomp | Bị từ chối |
| Pod copy annotation exception nhưng sai ServiceAccount | Bị từ chối |
| Legacy agent đổi image digest không được duyệt | Ngoại lệ không khớp, bị từ chối |
| Request vào ngày hết hạn hoặc sau hạn theo quy ước | Bị từ chối, ngoại lệ không còn Active |
| Ngoại lệ bị revoke trước hạn | Bị từ chối sau khi controller xác nhận gỡ |
| Engine không reachable | Theo failurePolicy được phê duyệt, có alert tương ứng |

### 12.3. Những lỗi test dễ mắc

- Chỉ test “đúng Pod được admit”, không thử Pod khác.
- Không kiểm tra rằng control **khác** vẫn được enforce.
- Dùng namespace label do app tự đặt làm căn cứ duy nhất.
- Test trong CI nhưng bỏ qua actual engine/controller behavior.
- Không test expiry sau thời điểm timeout, chỉ test trước hạn.
- Không test khi có một RoleBinding/deployment permission khác có thể impersonate workload.
- Không kiểm tra GitOps thực đã gỡ exception sau revoke.

### 12.4. Nếu exception không có TTL enforcement thực

Kết quả phải ghi **“chưa đạt yêu cầu quản trị ngoại lệ”**, dù YAML có `expiresAt`. Kế hoạch khắc phục:

1. Xác định controller/CI/reconciler nào chịu trách nhiệm expiry.
2. Thiết kế cách fail-safe khi control không thể biết thời gian.
3. Test expiry bằng thời gian giả lập trong test harness, không thay clock cluster.
4. Kiểm tra quyền sửa exception resources và scope matching.
5. Chứng minh sau expiry, negative test thực **bị deny**.

Không tự chỉnh đồng hồ hệ thống hay dừng admission webhook trên cluster dùng chung để test TTL.

## 13. Chọn nơi triển khai ngoại lệ theo engine mà không mở quyền quá rộng

### 13.1. Pod Security Admission: thuận tiện cho baseline nhưng scope ngoại lệ thô

Với PSA, quản trị viên có thể:

- Đặt mức `enforce/warn/audit` của từng namespace.
- Pin PSS version qua namespace labels.
- Cấu hình admission exemptions ở control plane theo các thuộc tính được hỗ trợ như username, namespace, runtimeClass.

PSA **không có trường Pod annotation chuẩn** cho phép miễn một rule restricted duy nhất trong một Deployment theo thời hạn. Nếu cần chính xác “workload X được thiếu seccomp tới ngày Y”, một giải pháp PSA-only thường không diễn đạt hết yêu cầu. Có thể cần:

1. **Sửa workload** để đáp ứng PSS và không cần ngoại lệ — phương án ưu tiên.
2. **Tách namespace riêng** với PSS mức khác nếu có approval, kiểm soát tenancy và nhận thức được phạm vi ngoại lệ rộng hơn.
3. **Dùng admission engine/policy bổ sung** có scoping và governance đúng, hiểu rằng engine bổ sung **không tự vô hiệu hóa PSA enforce restricted**. Nếu PSA vẫn deny, một engine khác “allow” không thể override được deny này.
4. Thay đổi PSA control-plane exemptions **chỉ bởi platform owner**, khi blast radius và khả năng audit cho phép.

Điểm cuối rất quan trọng: **một ngoại lệ được thêm vào Kyverno/Gatekeeper không giúp Pod vượt qua PSA restricted nếu PSA vẫn từ chối cùng Pod**. Phải thiết kế các lớp admission đồng bộ, không coi exception engine này là quyền vượt mọi engine khác.

### 13.2. ValidatingAdmissionPolicy và binding

Trong các Kubernetes version hỗ trợ, `ValidatingAdmissionPolicy` dùng CEL để diễn đạt điều kiện validation trên Kubernetes objects; một `ValidatingAdmissionPolicyBinding` nối policy với phạm vi/đối tượng và cấu hình cách áp dụng. Một số hành vi hỗ trợ các action như `Deny`, `Warn`, `Audit` theo API version.

Ví dụ **minh họa ý tưởng, không phải tài nguyên đủ để apply**:

~~~text
Policy:
  Rule: yêu cầu Pod có annotation owner được chấp nhận

Binding cho staging:
  validationActions = [Warn, Audit]

Binding cho production canary:
  validationActions = [Deny, Audit]

Exception:
  cần logic/scoping có chứng cứ và controller quản lý
  không phải thêm skip=true do app owner tự đặt
~~~

**Không nhầm các action của ValidatingAdmissionPolicy với nhãn PSA**: cùng từ Warn/Audit/Deny nhưng API/schema/scope/semantics thuộc các cơ chế khác nhau. Khả năng ngoại lệ qua CEL params, bindings hoặc match conditions cần được thiết kế theo phiên bản Kubernetes cụ thể.

### 13.3. Kyverno: policy/exception phải theo version thực

Kyverno là một policy engine cho Kubernetes có khả năng validate/mutate/generate theo phiên bản và cấu hình. Một số phiên bản cung cấp cơ chế exception riêng như `PolicyException` và các lựa chọn scope/match. Nhưng:

- CRD/schema/feature flags và tên trường thay đổi giữa versions.
- Tác động của exception lên rules/phạm vi admission phải được test.
- Quyền tạo/sửa exception là quyền nhạy cảm.
- Không nên cho exception match toàn cluster khi chỉ cần một Pod/Deployment.
- Không giả định field `expiresAt` tự được thực thi nếu controller không hỗ trợ hoặc không có automation.

**Không copy từ một blog YAML PolicyException của version khác vào production**. Pin engine version, đọc schema CRD tại cluster được phê duyệt và có tests đã review. Bài này cố ý **không cung cấp một exception CRD giả có thể vô tình bị apply**.

### 13.4. Gatekeeper/OPA: constraint scope và exception riêng

Gatekeeper cho phép định nghĩa constraints/policy logic dựa trên OPA/Rego với CRDs/templates. Có thể kiểm soát namespace selectors, excluded namespaces hoặc logic exclusion tùy version/implementation.

Nhưng:

- Không phải mọi “exclude namespace” là một exception có owner/TTL.
- Nếu người triển khai có thể tự chỉnh labels dùng cho exclusion, scope có thể bị bypass.
- Một constraint nới cho namespace có thể ảnh hưởng tất cả workloads của namespace.
- Audit và admission có thể chạy theo lịch/bối cảnh khác nhau; cần kiểm chứng cả hai.
- Rego/unit tests và version controller/CRD phải được pin/test như policy code.

**Bỏ một namespace khỏi webhook thông qua match/exclude quá rộng** có thể khiến các controls khác cùng engine không được áp. Phải xét ngoại lệ ở cấp rule/policy đúng thay vì vô hiệu hóa toàn bộ admission.

### 13.5. Policy engines chồng lắp: quy tắc “cho phép” không phủ quyết “từ chối”

~~~text
Pod legacy không đạt restricted
    │
    ├─ PSA enforce=restricted → DENY
    │
    └─ Policy engine X có exception → ALLOW riêng rule X

Kết quả request vẫn bị DENY do PSA.
~~~

Các validating admission mechanisms có thể cùng tham gia. Một rule không từ chối không cho quyền vượt qua rule khác đang từ chối. Nên có **bản đồ policy coverage** để biết control nào chạy ở PSA, CEL, webhook, runtime; giải quyết ngoại lệ tại đúng lớp hoặc thay workload.

### 13.6. Đặt failure policy theo mức rủi ro và khả năng hồi phục

Khi policy engine là webhook:

| Yếu tố | Câu hỏi |
| --- | --- |
| **Criticality** | Control bắt buộc không được fail-open hay có thể tạm audit? |
| **Availability** | Webhook có HA, request timeout, node placement và PDB phù hợp? |
| **Scope** | Webhook có match đúng loại resource/namespace hay tất cả API calls? |
| **FailurePolicy** | `Fail` hay `Ignore` trong trường hợp webhook gọi lỗi? |
| **Audit** | Khi không đánh giá được, có cảnh báo thiếu enforcement không? |
| **Rollback** | Có thể revert policy bundle mà không disable mọi webhook? |
| **Bootstrap** | Webhook có tự chặn Pod/controller cần để nó hồi phục không? |

Đây là quyết định platform-level cần thay đổi có kiểm soát. Một webhook `Fail` match mọi resource mà không có HA có thể gây outage lớn; một webhook `Ignore` cho control bảo mật quan trọng có thể tạo bypass không được phát hiện.

### 13.7. Một ngoại lệ tốt ở tầng policy engine phải có kiểm chứng bên ngoài YAML

Đừng kết luận ngoại lệ hoạt động chỉ vì:

~~~text
kubectl get policyexceptions
NAME           STATUS
legacy-agent   Active
~~~

Kết quả trên có thể đến từ CRD/engine cụ thể và chỉ nói object tồn tại. Cần chứng minh:

- Pod đúng match ngoại lệ nhưng vẫn bị kiểm tra các controls khác.
- Pod khác không match.
- Source Git và live object không drift.
- Expiry được thực thi.
- Audit record ghi nhận exception ID khi Pod được admit.
- Reconcile và policy engine health tốt.

**Ngoại lệ có status Active nhưng hiệu lực quá rộng hoặc quá hạn vẫn là vi phạm bảo mật.**

## 14. Runbook xử lý sự cố policy và ngoại lệ

### 14.1. Sơ đồ phân loại sự cố

~~~mermaid
flowchart TD
    A["Workload không tạo được Pod / policy không như kỳ vọng"] --> B{"API request bị từ chối?"}
    B -->|Có| C{"Có chỉ ra PSA hoặc admission policy?"}
    C -->|Có| D["Tìm policy ID/version, namespace labels, violation fields"]
    C -->|Không| E["RBAC 403, quota, API validation, webhook failure, image/other"]
    D --> F{"Workload có thể sửa manifest ngay?"}
    F -->|Có| G["Remediate + dry-run + rollout"]
    F -->|Không| H["Risk review + exception hẹp + owner/TTL/approval"]
    B -->|Không| I{"Manifest vi phạm đáng lẽ phải bị deny?"}
    I -->|Có| J["Kiểm tra enforce mode, policy scope, engine health, exemptions"]
    I -->|Không| K["Quan sát warnings/audit + performance/SLO"]
    H --> L["CI boundary tests + canary + live verification"]
    J --> L
    L --> M["GitOps reconcile + audit + remediation deadline"]
~~~

### 14.2. Trường hợp A — Pod bị từ chối sau rollout

Triệu chứng:

~~~text
ReplicaSet/Job controller không tạo được Pod mới.
Status/Events có thể chứa "violates PodSecurity" hoặc
thông điệp từ validating webhook/policy engine.
~~~

Lệnh kiểm tra trong phạm vi quyền:

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get deploy,statefulset,daemonset,job,cronjob
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
kubectl -n TEN_NAMESPACE describe deployment TEN_DEPLOYMENT

# Namespace labels có thể cho thấy PSA enforce/warn/audit/version:
kubectl get namespace TEN_NAMESPACE --show-labels
kubectl get namespace TEN_NAMESPACE -o yaml
~~~

Không phải Pod bị từ chối sẽ tồn tại để bạn `kubectl describe pod`: admission deny có thể xảy ra **trước khi object được persist**. Vì vậy cần xem ReplicaSet/Job events, controller logs khi được phép và output lệnh apply/CI.

Quy trình:

1. Ghi chính xác policy ID/condition/reason.
2. Xác định source manifest và rendered Pod template, kể cả sidecars/init containers.
3. So sánh policy version thực trên cluster với release Git.
4. Sửa securityContext/image/template nếu khả thi.
5. Test positive và negative bằng dry-run/policy CLI.
6. Chỉ nếu không thể sửa, mở request ngoại lệ có owner/TTL và phê duyệt.
7. Rollout lại có kiểm soát, kiểm tra Pods Ready và SLO.

**Không hạ toàn namespace xuống privileged như bước debug mặc định.**

### 14.3. Trường hợp B — YAML hợp lệ nhưng admission vẫn từ chối

Có thể do:

- Chính sách image signature/registry ngoài PSA.
- Sidecar injector thêm container không đạt restricted.
- Một init container không khai báo capabilities drop.
- Pod Security rule thay đổi theo pinned PSS version.
- RuntimeClass/OS-specific policy hoặc một rule khác trong engine.
- ValidatingAdmissionPolicy/custom webhook áp dụng rules riêng.
- Webhook timeout/failurePolicy=Fail, không phải manifest vi phạm.
- RBAC, quota hoặc schema validation trước/sau admission.

**Đọc message từ source thực**, không đoán chỉ vì Pod có `runAsNonRoot: true`. Restricted còn nhiều điều kiện khác như seccomp, capabilities, privilege escalation, host access.

### 14.4. Trường hợp C — Policy báo Audit nhưng không chặn Pod

Đây có thể là **đúng thiết kế** nếu policy đang ở warn/audit. Kiểm tra:

~~~bash
kubectl get namespace TEN_NAMESPACE -o yaml
kubectl get namespace TEN_NAMESPACE --show-labels
~~~

Với PSA:

~~~text
enforce=baseline
warn=restricted
audit=restricted
~~~

Pod đạt baseline nhưng không restricted **có thể được admit**. Nếu chương trình bảo mật yêu cầu chặn restricted, cần lên kế hoạch **chuyển enforce=restricted**, sau khi test và sửa workload, không chỉ tăng audit level.

Nếu thiếu warning trong terminal, đừng kết luận audit không hoạt động; cảnh báo và audit annotations được phát qua các đường khác nhau, client/CI và audit pipeline có thể không hiển thị giống nhau.

### 14.5. Trường hợp D — Pod vi phạm vẫn được admit ngoài dự kiến

Đây là dấu hiệu có thể nghiêm trọng. Câu hỏi:

1. Namespace đúng không, hay workload chạy ở namespace policy thấp hơn?
2. PSA có enforce đúng level, version và không exemption quá rộng không?
3. Engine có bị lỗi hoặc có `failurePolicy: Ignore` không?
4. Policy đang ở warn/audit thay vì enforce không?
5. Policy match có lọt ra namespace/label/owner khiến Pod không được kiểm tra không?
6. Có GitOps drift/override trực tiếp không?
7. Ngoại lệ đã hết hạn nhưng còn live, hay exception scope quá rộng?
8. Có admission webhook khác mutate Pod trước khi validate, làm kết quả khác kỳ vọng?

Chạy negative test **qua server-side dry-run trong sandbox có policy tương đương**; không thử tạo Pod privileged thật trong production để chứng minh.

### 14.6. Trường hợp E — Ngoại lệ quá hạn nhưng Pod mới vẫn qua

Các bước:

~~~text
1. Đọc record exception: ID, expiresAt, status, owner.
2. Xác định thời gian UTC hiện tại và timezone của hệ thống.
3. Xem object exception live và controller reconcile health.
4. Kiểm tra Git source và bản deploy có trùng không.
5. Kiểm tra có exception khác phủ cùng policy/scope không.
6. Chạy negative policy test đúng workload/control trên môi trường được phép.
7. Tạm dừng policy wave nếu expiry enforcement chưa tin cậy.
8. Thu hồi exception qua owner/change process, audit impact.
9. Xác minh request sau expiry bị từ chối khi vi phạm.
~~~

**Không sửa đồng hồ node/control plane để ép expired.** Nếu TTL tính theo thời gian UTC nhưng business workflow ghi giờ địa phương, cần thống nhất ISO 8601/timezone rõ ràng.

### 14.7. Trường hợp F — App được cấp ngoại lệ nhưng vẫn bị chặn

Khả năng:

- Exception được Approved nhưng chưa Active/reconcile.
- Engine-specific schema/CRD không hợp version.
- PSA enforce restricted vẫn deny dù engine khác đã cho ngoại lệ.
- Workload image digest, SA, namespace, owner hoặc policy ID không match.
- Exception đã hết hạn hoặc revoke.
- Pod vi phạm thêm **control khác** không nằm trong ngoại lệ.
- Admission webhook fail-closed do outage.
- GitOps overwrite exception object.

**Không nới wildcard scope để “cho đúng Pod qua”** trước khi phân tích mismatch. Giữ ngoại lệ hẹp và sửa record theo yêu cầu thật cùng approval.

### 14.8. Trường hợp G — GitOps liên tục sửa namespace labels

Triệu chứng:

~~~text
Admin gắn enforce=restricted thủ công.
GitOps vài phút sau reconcile về enforce=baseline.
Admin lại gắn restricted.
→ Drift và chiến tranh giữa hai nguồn cấu hình.
~~~

Hướng xử lý:

1. Xác định source of truth đã được phê duyệt.
2. Kiểm tra GitOps application/revision và namespace manifest/overlay.
3. Tạo PR sửa đúng source, có security approval.
4. Dừng thao tác patch tay không kiểm soát.
5. Khi GitOps reconcile, xác nhận labels live và negative tests.
6. Audit ai đã sửa trực tiếp và vì sao.

Không cố disable GitOps controller toàn cluster để giữ một patch cục bộ nếu không có change authorization.

### 14.9. Trường hợp H — Policy engine mất kết nối trong lúc deploy

Nếu policy webhook bị outage, trước hết kiểm tra **khả năng hoạt động của API server và các workloads cần thiết**, không restart bừa:

- Webhook Service/Endpoints có healthy và có certificate hợp lệ không?
- Policy controller Pods/replicas/PDB/tolerations có Ready không?
- NetworkPolicy, DNS, node placement có chặn API server gọi webhook không?
- `failurePolicy`/timeout/match scope đang có behavior gì?
- Có policy dependency circular: admission chặn Pod phục hồi chính engine?
- Có release vừa thay webhook configuration/CA bundle không?

Phải phân biệt **lỗi policy đánh giá “deny”** và **lỗi không gọi được engine**. Rollback thay policy engine cần platform owner, plan và bảo vệ security controls còn lại.

### 14.10. Trường hợp I — HPA scale nhưng Pod mới bị policy chặn

Ví dụ HPA yêu cầu Deployment từ 3 lên 8 replicas, ReplicaSet muốn tạo Pod mới. Sau khi namespace chuyển sang enforce restricted, template cũ bị từ chối:

~~~text
HPA desiredReplicas = 8
Deployment spec.replicas = 8
Pods Ready vẫn = 3
ReplicaSet Events = FailedCreate do policy violation
~~~

**Đây không phải lỗi tính HPA**. Cần sửa Pod template hoặc ngoại lệ có kiểm soát; tăng `maxReplicas` không giúp. Tương tự với DaemonSet khi node mới xuất hiện, Job/CronJob khi đến lịch và Pod restart sau node failure.

### 14.11. Trường hợp J — Policy mới làm operator không tạo được Pod

Operator Deployment có thể chạy tốt nhưng **custom resources mà operator xử lý** lại sinh Pods thiếu securityContext. Vì vậy:

- Kiểm tra cả operator Pod và **workload Pods do operator tạo**.
- Nắm API/operator version và khả năng cấu hình securityContext cho children.
- Nếu third-party chart không hỗ trợ, liên hệ vendor/maintainer, không patch live Pods do controller liên tục thay.
- Test upgrades/rollouts theo operator reconciliation, không chỉ `helm lint`.
- Ngoại lệ nếu có phải scoped đúng generated workload và có remediation deadline.

### 14.12. Incident response khi phát hiện ngoại lệ bị lạm dụng

Nếu có dấu hiệu bất kỳ workload nào đang lợi dụng exemption rộng:

1. Ghi nhận incident, policy/exception ID, scope, owner, thời gian, live revisions.
2. Giới hạn quyền sửa exception resources, giữ audit evidence.
3. Xác minh Pods nào đã được admit nhờ ngoại lệ; kiểm tra logs/runtime/SA/Secrets theo quyền hợp lệ.
4. Thu hẹp hoặc revoke exception theo change/incident process; tránh làm mất ngay khả năng vận hành hệ thống quan trọng mà không có kế hoạch.
5. Nếu credential/Secret có nguy cơ bị lộ, phối hợp revoke/rotate; không chỉ sửa policy.
6. Khắc phục root cause ở quy trình approvals, match scope, automated expiry tests.
7. Chạy lại negative tests và xác minh policy đang enforce thực.
8. Viết postmortem tập trung vào cách ngăn tái diễn, không chỉ lỗi của một cá nhân.

Không gửi full Secret hoặc private registry credentials vào ticket/chat, kể cả để chứng minh phạm vi vi phạm.

## 15. Case study: ngoại lệ legacy agent vô tình làm yếu cả namespace

### 15.1. Kiến trúc ban đầu

Một đội vận hành có ba nhóm workload:

~~~text
Namespace payments:
  payment-api (Deployment, non-root)
  payment-worker (Deployment, non-root)

Namespace telemetry-system:
  telemetry-agent (DaemonSet, image vendor cũ)
  telemetry-collector (Deployment, non-root)

Namespace platform-system:
  CSI/CNI/system controllers theo phân quyền riêng
~~~

Security team chuẩn bị policy release `policy-pack-v2.4.0`:

~~~text
Target:
  application namespaces enforce=restricted
  warn/audit=restricted trước khi enforce

Goal:
  chặn hostPath không được duyệt,
  privilege escalation, thiếu seccomp và capabilities dư thừa
~~~

`telemetry-agent` của vendor phải đọc host logs bằng `hostPath` read-only. **PSS restricted không cho hostPath**, nên Pod mới sẽ bị admission từ chối khi namespace enforce restricted. Đây có thể là nhu cầu ngoại lệ hợp lý, **không** có nghĩa mọi Pod trong namespace cần privileged.

### 15.2. Thay đổi sai

Một kỹ sư muốn “đừng cản rollout” và đổi nhãn namespace:

~~~yaml
# MẪU PHÂN TÍCH RỦI RO — KHÔNG ÁP DỤNG.
metadata:
  name: telemetry-system
  labels:
    pod-security.kubernetes.io/enforce: privileged
~~~

Hậu quả:

- `telemetry-agent` có thể qua PSA, nhưng **mọi Pod trong telemetry-system** cũng chịu enforce privileged.
- Workload mới có thể dùng securityContext yếu hơn mà PSA không ngăn.
- Policy engines khác có thể chặn một số vi phạm, nhưng **không được giả định** chúng phủ hết PSS.
- User có quyền tạo Pod có thể tận dụng scope nới lỏng.
- Không có expiry tự động; label có thể bị quên sau khi vendor nâng image.

Sai lầm là **đổi phạm vi toàn namespace để giải quyết nhu cầu một workload** mà không đánh giá blast radius.

### 15.3. Phương án nửa đúng: exception trong engine khác

Đội thử tạo exception `EX-2026-042` trong một policy engine:

~~~text
policy engine exemption:
  workload=telemetry-agent
  control=deny-hostPath
  expiry=2026-12-01
~~~

Nhưng PSA ở namespace vẫn `enforce=restricted`. Admission outcome vẫn **DENY** do PSA cấm hostPath độc lập với engine kia. Đây không nhất thiết là bug của exception engine: **hai lớp admission phải được thiết kế đồng bộ**.

### 15.4. Khắc phục theo hai hướng

**Hướng A — Ưu tiên loại bỏ ngoại lệ:**

1. Kiểm tra vendor có API logs, CSI mount hoặc phương án thu logs không cần hostPath.
2. Nâng image/agent đáp ứng restricted nếu khả thi.
3. Test DaemonSet ở node pool canary và kiểm tra logging coverage.
4. Giữ PSA restricted, đóng exception request khi không còn lý do.

**Hướng B — Ngoại lệ có kiểm soát khi chưa sửa được ngay:**

1. Tách `telemetry-agent` vào **namespace riêng** do platform quản lý nếu kiến trúc cho phép; không trộn app thông thường.
2. Chọn cấp PSS hẹp nhất đáp ứng tính năng. Với hostPath read-only và không có yêu cầu đặc biệt khác, đánh giá **baseline thay vì privileged** nếu rules/backend thực cho phép.
3. Giữ `warn/audit=restricted` để tiếp tục có tín hiệu và remediation roadmap.
4. Hạn chế **ai có thể tạo Pods/DaemonSets** trong namespace ngoại lệ qua RBAC/admission.
5. Giới hạn ServiceAccount permissions, node placement và runtime/network exposure; kiểm tra CNI/hostNetwork behavior.
6. Tạo record có ID, owner, approval, expiry, image digest và ticket.
7. Cảnh báo khi scope vẫn nới lỏng gần expiry; có automation/owner chịu trách nhiệm thu hồi.
8. Test workload legacy được phép và workload không thuộc ngoại lệ **không lợi dụng được scope quá rộng** theo cơ chế admission/tenancy thực.

**Với PSA baseline ở namespace riêng, mức bảo vệ vẫn nới cho mọi Pod trong namespace ấy**. Không mô tả đây là “ngoại lệ một Pod” nếu thực tế namespace là đơn vị bảo vệ; phải ghi residual risk và controls bổ sung.

### 15.5. Một bản release sửa lỗi có thể được ghi như sau

~~~text
Policy pack v2.4.0:
  application namespaces = enforce restricted
  telemetry-agent namespace = baseline + warn/audit restricted
  temporary exception record EX-2026-042

Controls:
  namespace RBAC giới hạn
  ServiceAccount riêng
  image digest được duyệt
  logging/network controls đã test
  dedicated node pool nếu cần

Review:
  vendor remediation deadline
  expiry at 2026-12-01 UTC
  weekly metrics + alert before expiry
  verify removal from Git and live after fix
~~~

Khi vendor nâng agent và bỏ hostPath:

1. Deploy image mới ở staging/canary với restricted.
2. Kiểm tra telemetry đầy đủ và performance ổn định.
3. Rollout, xóa ngoại lệ khỏi Git và xác minh gỡ khỏi cluster.
4. Đưa namespace về mức enforce phù hợp hoặc di chuyển workload sang namespace chuẩn.
5. Test Pod hostPath mới lại **bị deny** ở scope restricted.
6. Archive risk record với bằng chứng, audit và commit.

### 15.6. Nếu không kịp sửa trước expiry

Không được lén gia hạn chỉ vì ứng dụng còn chạy. Các lựa chọn phải có trách nhiệm:

- Sửa image/thiết kế theo kế hoạch.
- Gia hạn có approval mới và đánh giá compensating controls, thời hạn ngắn.
- Nếu rủi ro không được chấp nhận, lên kế hoạch ngừng/di chuyển workload theo incident/change process.
- Đảm bảo TTL thực sự được enforce hoặc quy trình kiểm soát thủ công có bằng chứng.

**Availability và security đều cần owner**. Ngoại lệ hết hạn làm Pod quan trọng không được tạo có thể là sự cố vận hành; âm thầm nới toàn cluster vì sợ outage cũng là sự cố an ninh tiềm tàng.

### 15.7. Bài học

- Enforce của namespace là **phạm vi bảo vệ** chứ không phải cờ cho riêng một DaemonSet.
- Một engine allow không phủ quyết PSA deny ở lớp khác.
- Vị trí ngoại lệ và cách match scope quan trọng ngang nội dung.
- Thời hạn trên giấy chỉ có ý nghĩa nếu có enforcement và owner.
- Khôi phục bảo mật cần xác minh **deny tests** sau thu hồi, không chỉ đóng ticket.

## 16. Những hiểu nhầm phổ biến về phiên bản chính sách và ngoại lệ

**“Policy ở Git có nghĩa cluster đã enforce.”** Không. Phải kiểm tra GitOps sync, live resources/labels và admission result.

**“Có version trong tên file là đủ để audit.”** Không. Cần commit/tag, stable rule ID, change approval, engine compatibility và deployment revision.

**“PSS version luôn giống Kubernetes version.”** Không. PSA có thể pin PSS version được hỗ trợ để tránh thay đổi bất ngờ.

**“Dùng latest luôn an toàn nhất.”** Không. Cluster upgrade có thể đổi semantics chuẩn; cần compatibility test và rollout.

**“Pin PSS mãi mãi là an toàn tuyệt đối.”** Không. Chuẩn cũ có thể bỏ lỡ controls mới; cần roadmap nâng policy version.

**“PSA warn chặn Pod không đạt restricted.”** Không. Warn chỉ cảnh báo; enforce mới xác định hành vi chặn.

**“PSA audit làm Pod bị reject.”** Không. Audit chỉ ghi nhận violation, không tự deny.

**“Đã bật restricted, các Pod cũ không đạt sẽ tự bị xóa.”** Không. PSA kiểm soát admission; Pod cũ có thể tiếp tục chạy.

**“Chỉ cần annotation skip-psa trên một Pod.”** Không. PSA không có annotation ngoại lệ tùy ý như vậy.

**“Ngoại lệ của một engine có thể vượt mọi deny từ PSA.”** Không. Các admission controls cùng có thể từ chối request.

**“enforce=privileged chỉ miễn cho legacy Pod.”** Không. Nó nới scope của cả namespace.

**“Một namespace ngoại lệ nghĩa là ngoại lệ chính xác một Pod.”** Không. Phải kiểm soát ai khác có thể deploy ở đó.

**“Annotation do developer tự đặt chứng minh ngoại lệ được phê duyệt.”** Không. Dữ liệu do actor không tin cậy tự ghi không phải authorization.

**“Ghi expiresAt thì Kubernetes tự thu hồi.”** Không. Phải có controller, admission logic hoặc automation thực thi.

**“Ticket đã Expired nghĩa exception không còn active trên cluster.”** Không chắc. Cần xác minh live state và deny tests.

**“Gia hạn mặc định không cần review vì chưa sửa kịp.”** Sai. Cần risk acceptance và remediation deadline mới.

**“Positive policy test pass chứng minh engine đang enforce.”** Không. Một engine bị tắt cũng có thể cho Pod hợp lệ qua; cần negative tests.

**“Tất cả warnings đều lưu thành Kubernetes Events.”** Không. Client warnings, audit annotations và events đi theo cơ chế khác nhau.

**“Webhook failurePolicy=Ignore giống PSA warn.”** Không. Một cái xử lý lỗi gọi webhook, cái kia là chế độ PSS.

**“failurePolicy=Fail luôn tốt trong mọi tình huống.”** Không. Phải cân đối availability, scope, HA và recovery.

**“Test Deployment là đủ cho workload security.”** Không. Jobs, CronJobs, DaemonSets, init/ephemeral containers và operator-generated Pods cũng cần kiểm thử.

**“Phải đọc Secret values để audit securityContext.”** Không. Kiểm tra Pod specs/metadata với quyền tối thiểu, bảo vệ credentials.

**“Rollback policy có nghĩa mọi Pods đang vi phạm được sửa.”** Không. Cần kiểm tra live objects, scope, exceptions và SLO.

**“Bật enforce toàn cluster ngay giúp policy nhanh hoàn thành.”** Có thể gây outage khi replacement Pods/scale-up bị từ chối.

**“Ngoại lệ không liên quan RBAC.”** Sai. Ai được sửa admission policies/namespace labels/exception objects là vấn đề bảo mật cốt lõi.

**“Policy code không cần test theo engine version.”** Sai. CRD/API/semantics có thể thay đổi sau upgrade.

**“Pod đạt restricted nghĩa image không có vulnerability.”** Sai. PSS không thay image scanning, signing, runtime protection.

**“HPA đã tăng desired nhưng Pods Pending chắc do thiếu node.”** Không chắc. ReplicaSet có thể bị admission từ chối Pod mới.

**“Taints và NetworkPolicy bảo vệ hoàn toàn hostNetwork/privileged Pod.”** Không. Cần test CNI/runtime/host access và defense-in-depth.

**“Xóa exception khỏi Git chắc cluster thu hồi ngay.”** Không. Nếu sync/controller lỗi hoặc có grant khác, exception có thể còn hiệu lực.

**“Thêm một policy deny-all sẽ xóa cần ngoại lệ.”** Không nên. Có thể làm vỡ workload, hơn nữa policy engines có semantics khác nhau; cần thiết kế đúng thứ tự và scope.

**“Một ngoại lệ có chữ Approved là đủ để app chạy.”** Không. Controller chưa reconcile, PSA khác còn deny, hoặc app vẫn lỗi startup.

**“Security compliance bằng số lượng deny càng nhiều càng tốt.”** Không. Mục tiêu là giảm rủi ro, tránh false positives, giữ SLO và chứng minh controls đang hiệu lực.

## 17. Bài tập tự kiểm tra có đáp án gợi ý

### Bài tập 1 — Policy source version khác PSS version

Policy pack trong Git gắn tag `v2.4.0`, namespace PSA có `enforce-version: v1.30`. Hai con số này có phải cùng hệ phiên bản?

**Gợi ý đáp án:** Không. `v2.4.0` là revision gói chính sách tổ chức, `v1.30` là phiên bản PSS mà PSA dùng. Engine/controller và Kubernetes server có versions riêng.

### Bài tập 2 — Tại sao cần pin PSS?

Cluster được nâng Kubernetes version. Namespace dùng `enforce-version: latest`. Vì sao behavior có thể khác sau upgrade dù YAML không đổi?

**Gợi ý đáp án:** `latest` lấy phiên bản PSS mới hơn theo server; controls có thể tiến hóa. Pin version được hỗ trợ giúp kiểm soát rollout, nhưng cần roadmap nâng pin sau tests.

### Bài tập 3 — Cách đọc ba labels

Namespace có:

~~~yaml
pod-security.kubernetes.io/enforce: baseline
pod-security.kubernetes.io/warn: restricted
pod-security.kubernetes.io/audit: restricted
~~~

Pod đạt baseline nhưng vi phạm restricted có chắc bị deny không?

**Gợi ý đáp án:** Không do PSA enforce này. Có thể được admit, kèm warning/audit evidence. Admission khác vẫn có thể deny.

### Bài tập 4 — Enforce restricted

Namespace lab đổi `enforce=restricted`; Pod cố ý bật `allowPrivilegeEscalation: true` và không khai báo seccomp. Kỳ vọng?

**Gợi ý đáp án:** Bị PSA deny nếu cluster/version/exemptions phù hợp, vì vi phạm restricted. Test an toàn bằng `kubectl apply --dry-run=server`.

### Bài tập 5 — Pod cũ vẫn Running

Sau khi chuyển namespace sang restricted, Pod cũ chạy root vẫn Running. Có phải PSA bị vô hiệu hóa?

**Gợi ý đáp án:** Không đủ kết luận. PSA là admission control, không tự xóa mọi Pod cũ. Kiểm thử Pod mới bị từ chối và xem rollout behavior.

### Bài tập 6 — Exception annotation tự chế

Developer thêm `security.example.com/skip-psa: "true"` vào Pod. Điều đó có làm PSA bỏ restricted không?

**Gợi ý đáp án:** Không. PSA không nhận annotation đặc biệt này. Một cơ chế ngoại lệ tùy chỉnh cần admission engine có logic đáng tin và policy ownership.

### Bài tập 7 — Ai quản ngoại lệ?

Nhóm phát triển được phép tạo Deployment nhưng cũng có quyền sửa tất cả exception objects. Điểm yếu là gì?

**Gợi ý đáp án:** Người cần vượt policy có thể tự phê duyệt/bypass bằng chỉnh exception. Phân tách requester và security/platform approver; RBAC hạn chế quyền activate exception.

### Bài tập 8 — Ngoại lệ đã ghi ngày hết hạn

YAML có `expiresAt: 2026-12-01`, nhưng controller không đọc field đó. Ngày 2/12 ngoại lệ còn tác dụng. Đánh giá?

**Gợi ý đáp án:** Ngoại lệ **chưa được kiểm soát hết hạn thực**. Cần admission/controller/CI+reconciler kiểm tra TTL và test deny sau expiry.

### Bài tập 9 — Hai lớp admission

Kyverno (ví dụ) có exception cho Pod thiếu seccomp nhưng PSA `enforce=restricted` vẫn áp. Pod có được admit không?

**Gợi ý đáp án:** Có thể vẫn bị PSA deny; allow/exception của engine kia không phủ quyết PSA. Phải sửa Pod hoặc thiết kế scope của cả hai lớp chính sách hợp lệ.

### Bài tập 10 — Ngoại lệ theo namespace

Một DaemonSet cần hostPath nên nhóm đổi cả namespace sang `enforce=privileged`. Nêu ba rủi ro.

**Gợi ý đáp án:** Mọi Pod trong namespace được nới PSA; user được create Pod có thể lợi dụng; không có TTL/owner kiểm soát; các security controls khác có thể không phủ hết. Ưu tiên loại bỏ hostPath hoặc namespace/cơ chế ngoại lệ hẹp hơn.

### Bài tập 11 — Negative test

Policy không cho `privileged: true`. Test một Pod thường được admit. Có chứng minh policy đang hoạt động không?

**Gợi ý đáp án:** Không. Cần Pod intentionally invalid được **deny** khi enforce, cộng với test scope/engine health.

### Bài tập 12 — CI test exception boundaries

Ngoại lệ áp cho Deployment X trong namespace A. Hãy liệt kê ba negative tests.

**Gợi ý đáp án:** Workload Y ở A bị deny; cùng tên X ở namespace B bị deny; Pod X với control khác không được miễn; kiểm tra expiry và annotation giả mạo.

### Bài tập 13 — Role của GitOps

Git chứa `enforce=restricted` nhưng namespace live là baseline. Chỉ xem PR merged có đủ xác nhận enforcement không?

**Gợi ý đáp án:** Không. Kiểm tra GitOps sync/health, revision, live labels, API audit và negative admission test; đây là drift.

### Bài tập 14 — Kỳ vọng sau khi xóa exception khỏi Git

Xóa file exception, GitOps controller đã dừng. Có thể báo “revoked” không?

**Gợi ý đáp án:** Không. Cluster vẫn có thể giữ resource exception. Cần reconcile/thu hồi live rồi verify negative test và audit.

### Bài tập 15 — Pin phiên bản không hỗ trợ

Lab chạy Kubernetes cũ hơn PSS version được copy `v1.30`. Nên làm gì?

**Gợi ý đáp án:** Xác minh server version, chọn PSS version thực được hỗ trợ và được owner phê duyệt; không ép nhãn invalid hoặc suy policy test thành công.

### Bài tập 16 — Dry-run có giới hạn gì?

`kubectl apply --dry-run=server` Pod pass admission. Có thể kết luận Pod sẽ Ready trên node không?

**Gợi ý đáp án:** Không. Dry-run không chạy image pull, scheduling, CSI mount, network init hoặc readiness. Cần lab/workload test riêng trên cluster được phép.

### Bài tập 17 — Admission mode trong rollout

Một namespace legacy hiện `warn/audit=restricted`, người vận hành thấy nhiều vi phạm. Có nên bật enforce ngay không?

**Gợi ý đáp án:** Phải inventory, sửa Pod templates, test operator-generated Pods, pilot canary, đo SLO và ngoại lệ được duyệt. Bật enforce rộng có thể làm Pod replacement/Jobs bị chặn.

### Bài tập 18 — Khi tăng HPA replicas

HPA desired=10, Deployment Available=4; ReplicaSet Events báo PodSecurity violation. Nên tăng maxReplicas thêm không?

**Gợi ý đáp án:** Không xử lý nguyên nhân. HPA đã yêu cầu scale; admission deny Pod mới. Sửa securityContext hoặc ngoại lệ hẹp có review, rồi quan sát Available.

### Bài tập 19 — Workload tạo Pod không trực tiếp

Operator Deployment pass restricted nhưng Pods do operator sinh lại bị deny. Vì sao CI có thể bỏ sót?

**Gợi ý đáp án:** Chỉ test manifest Operator Deployment, không test generated Pod templates hoặc CRD-driven workloads. Cần test trong sandbox và đối chiếu operator version/values.

### Bài tập 20 — Cấp độ PSS

Một team nói `baseline` nghĩa ứng dụng đã đạt toàn bộ nguyên tắc bảo mật tối thiểu của tổ chức. Có chắc không?

**Gợi ý đáp án:** Không. Baseline có phạm vi riêng; security policy có thể cần restricted, image signatures, RBAC, NetworkPolicy, runtime logging và application controls bổ sung.

### Bài tập 21 — Policy scope bị mở do label

Một admission engine bỏ qua Pods có label `security-reviewed=true`, nhưng mọi developer có quyền set label. Vì sao đây không phải ngoại lệ an toàn?

**Gợi ý đáp án:** Người deploy có thể tự cấp nhãn và bypass. Match scope phải dựa identity/ownership/exception object được bảo vệ và approval không tự sửa được.

### Bài tập 22 — Ngoại lệ chỉ một control

Pod được miễn yêu cầu seccomp trong 14 ngày nhưng đồng thời yêu cầu `privileged: true`. Nên cho qua vì exception đã Approved không?

**Gợi ý đáp án:** Không. Ngoại lệ chỉ áp vào seccomp, control cấm privileged vẫn phải enforce; test âm tính giúp xác minh.

### Bài tập 23 — Chọn format thời gian

Ngoại lệ ghi `expiresAt: 2026-12-01 09:00` không timezone. Rủi ro?

**Gợi ý đáp án:** Dễ hiểu khác nhau giữa UTC và giờ địa phương; dùng ISO 8601 với offset/Z và xác định quy tắc thời điểm hết hạn, không đổi node clock để test.

### Bài tập 24 — Phê duyệt ngoại lệ

Service owner tự mở PR, tự approve và tự sửa exception CRD production. Có điểm kiểm soát nào thiếu?

**Gợi ý đáp án:** Thiếu phê duyệt độc lập, phân tách trách nhiệm, giới hạn RBAC trên exception resources, kiểm chứng scope/TTL và audit.

### Bài tập 25 — Hết hạn nhưng app quan trọng

Ngoại lệ sắp hết hạn, workload vẫn chưa sửa kịp và sẽ không tạo được Pod thay thế nếu exception thu hồi. Hành động đúng?

**Gợi ý đáp án:** Escalate trước hạn; risk re-review, remediation hoặc gia hạn ngắn có approval, kế hoạch availability/rollback. Không tự renew vô hạn hoặc tắt enforce toàn cluster.

### Bài tập 26 — Rollback policy release

Policy release mới chặn nhầm Job production. Có nên hạ mọi namespace thành privileged?

**Gợi ý đáp án:** Không. Xác định rule/version/scope, revert release hẹp đã phê duyệt hoặc sửa Job; giữ các controls còn lại, kiểm tra SLO và tests.

### Bài tập 27 — Webhook Fail vs Ignore

Policy webhook không reachable. `failurePolicy: Ignore` bảo đảm bảo mật không giảm không?

**Gợi ý đáp án:** Không. Một số failures có thể bị bỏ qua, giảm enforcement; cần cảnh báo, HA/recovery và risk decision phù hợp. `Fail` ưu tiên chặn nhưng có nguy cơ availability.

### Bài tập 28 — PSA audit không có log

Namespace có `audit=restricted` nhưng người dùng không thấy warning trong terminal. Có thể kết luận audit không hoạt động?

**Gợi ý đáp án:** Không. Audit evidence và client warnings là hai kênh khác; cần xem cấu hình audit pipeline và sự kiện kiểm thử phù hợp.

### Bài tập 29 — Engine controller upgrade

Nâng policy engine, một số exception CRDs không còn match như cũ. Vì sao cần pin versions trong test matrix?

**Gợi ý đáp án:** Schema/behavior/feature gates thay đổi; cần test policy pack + engine/CRD + Kubernetes + workload versions trước rollout.

### Bài tập 30 — Pod template render khác Helm values

Staging Pod đã đạt restricted, production vẫn bị deny sau render. Nêu hai nguyên nhân.

**Gợi ý đáp án:** Values khác khiến securityContext thiếu; sidecar/init container khác; version PSS/engine khác; Helm hooks/operator-generated workloads chưa được test.

### Bài tập 31 — Security telemetry

Denial count giảm về 0 sau policy deploy. Có chắc an toàn hơn không?

**Gợi ý đáp án:** Không. Có thể mọi workloads đã tuân thủ, nhưng cũng có thể engine fail-open/tắt/không match scope. Cần negative tests, live policy health và drift detection.

### Bài tập 32 — Audit nhạy cảm

Người kiểm thử bật audit `RequestResponse` trên tất cả Secrets để ghi bằng chứng policy. Tại sao rủi ro?

**Gợi ý đáp án:** Request/response bodies có thể chứa Secret values hoặc tokens. Cần audit metadata tối thiểu, redaction, RBAC và retention phù hợp.

### Bài tập 33 — Ngoại lệ của một namespace và quyền tạo Pod

Legacy component được tách vào namespace baseline; group dev khác cũng được create Pods trong namespace này. Vì sao exception vẫn chưa hẹp?

**Gợi ý đáp án:** Toàn namespace ở baseline cho tất cả Pods, group khác có thể lợi dụng. Cần hạn chế tenancy/permissions, admission bổ sung và documented residual risk.

### Bài tập 34 — Cần bảo vệ policy controller

Webhook cấu hình Fail, Pod của webhook cũng bị chính policy mới deny lúc restart. Hệ quả và cách phòng?

**Gợi ý đáp án:** Có thể bootstrap deadlock/outage admission. Cần test recovery path, controller HA và scope chính sách, không tự disable toàn bộ validation trong production.

### Bài tập 35 — Phân tích chuỗi thay đổi

Ngày 1 merge policy pack mới; ngày 2 GitOps sync fail; ngày 3 một engineer patch namespace trực tiếp thành privileged; ngày 4 Pod privileged được admit. Những bằng chứng nào cần tập hợp?

**Gợi ý đáp án:** Git commit/tag và approvals; GitOps sync/reconcile logs; namespace labels live/history; API audit actor/timestamp; policy engine/PSA health; workloads được admit và risk assessment. Cần khôi phục source of truth và test deny.

### Bài tập 36 — Test thu hồi ngoại lệ

Đội xóa exception CRD và xác nhận object không còn. Có thể bỏ negative test không?

**Gợi ý đáp án:** Không. Có thể còn exception khác, namespace nới lỏng hoặc engine fail-open. Cần test Pod cũ vi phạm bị deny và workload hợp lệ vẫn được admit.

### Bài tập 37 — Warnings không phải compliance score

Một namespace warn restricted có 100 warnings do một Job lặp, namespace khác có 1 warning privileged workload. Ưu tiên theo số lượng warnings tuyệt đối có hợp lý không?

**Gợi ý đáp án:** Không. Phải xét severity, blast radius, dữ liệu nhạy cảm, workload type, actual exposure và remediation feasibility.

### Bài tập 38 — Có thể bỏ admission khi đã có runtime?

Một cluster có runtime detection rất tốt, nhóm vận hành định tắt PSA. Có hợp lý không?

**Gợi ý đáp án:** Runtime detection và admission là các lớp bổ sung. Admission ngăn cấu hình nguy hiểm trước khi chạy; runtime phát hiện hành vi. Không thay thế nhau.

### Bài tập 39 — Source ký số nhưng rule mở rộng

Policy pack được ký hợp lệ, nhưng người sửa đã thay scope từ namespace A thành tất cả namespaces và PR được merge. Signature có chứng minh policy an toàn không?

**Gợi ý đáp án:** Không. Chữ ký xác nhận provenance/integrity theo trust model, không chứng minh logic phù hợp. Cần semantic diff, tests, security review và approval.

### Bài tập 40 — Tình huống tổng hợp

Cluster A đang PSA restricted v1.30; cluster B mới hơn dùng latest; policy pack v2.4.0 phát hành cùng ngoại lệ legacy agent. Ở cluster A test positive pass, ở B operator tạo Pod bị deny, trong khi exception registry ghi Active. Bạn xử lý theo thứ tự nào?

**Gợi ý đáp án:** Xác định manifest và policy/engine/PSS versions thực từng cluster; đọc deny reason; kiểm tra PSA có deny độc lập exception engine không; xem Pod do operator sinh khác template không; kiểm tra GitOps drift/exception scope/expiry; sửa workload hoặc policy scope đã được phê duyệt; test positive/negative ở staging tương đương trước production rollout. Không hạ privileged hoặc cấp exception wildcard để vượt lỗi.

## 18. Checklist phát hành chính sách và quản lý ngoại lệ

### 18.1. Trước khi sửa policy

- [ ] Policy có ID, control description, severity, owner và business rationale rõ.
- [ ] Đã xác định phạm vi API/admission: Pod Security Standards, CEL policy, engine riêng hay RBAC/NetworkPolicy.
- [ ] Có inventory workloads/Pod templates bị ảnh hưởng theo namespace và owner.
- [ ] Đã rà soát Pod, Deployment, StatefulSet, DaemonSet, Job, CronJob, operator-generated Pod và init/ephemeral containers nếu liên quan.
- [ ] Biết những namespaces nào đang ở `enforce`, `warn` và `audit`, PSS version pinned là gì.
- [ ] Xác định cluster/Kubernetes version, policy engine/API/CRD version và workload image versions.
- [ ] Có kế hoạch upgrade version PSS, không tự để `latest` gây drift ngoài ý định.
- [ ] Không dùng wildcard scope hoặc privileged nếu không có lý do và approval đặc biệt.
- [ ] Chỉ đọc metadata cần thiết, không dump Secret values khi audit.

### 18.2. Khi sửa policy-as-code

- [ ] Mã nguồn chính sách ở source of truth, có Git revision/tag rõ ràng.
- [ ] PR có security/platform review, change description và linked risk/ticket.
- [ ] Rule tests gồm positive, negative và boundary cases.
- [ ] CI kiểm tra Helm/Kustomize rendered manifests, không chỉ template đầu vào.
- [ ] Test đúng Kubernetes + engine + CRD + policy pack versions sẽ rollout.
- [ ] Chứng minh negative test vẫn bị deny khi enforce, tránh engine tắt mà không biết.
- [ ] Kiểm tra update/patch paths và workload controller behavior tương ứng.
- [ ] Có release notes, changelog, migration notes và rollback target.
- [ ] Không có credential/Secret/token thật trong test fixtures, CI logs và artifacts.
- [ ] Có bản đồ controls nào do PSA và controls nào do engine khác thực thi.

### 18.3. Trước khi chuyển warn/audit sang enforce

- [ ] Cảnh báo và audit violations đã được inventory, phân loại severity.
- [ ] Các Pod templates phổ biến đã sửa để đáp ứng policy.
- [ ] Có canary namespace/wave thực để thử new Pod admission và SLO.
- [ ] Đã test khi rolling update, autoscaling, Pod restart, node failure, Job schedule.
- [ ] Có kế hoạch với legacy agents/third-party operators và các exceptions được phê duyệt.
- [ ] Không có rủi ro policy webhook tự chặn Pod hồi phục của chính engine.
- [ ] Webhook HA, failurePolicy, timeout và audit monitoring đã được đánh giá.
- [ ] Owner biết thời điểm chuyển enforce và có on-call contact.
- [ ] Có khả năng revert scope hẹp, không phải tắt security toàn cluster.
- [ ] Quá trình áp dụng live được xác minh bằng namespace labels, policy resources và dry-run negative tests.

### 18.4. Trước khi duyệt ngoại lệ

- [ ] Yêu cầu chỉ rõ policy ID/control cụ thể, không miễn toàn bộ gói chính sách.
- [ ] Chứng minh không thể sửa workload/image ngay bằng giải pháp ít rủi ro hơn.
- [ ] Scope giới hạn cluster/namespace/workload/image/ServiceAccount theo thiết kế engine.
- [ ] Không dùng label/annotation do actor tạo Pod tự chỉnh làm bằng chứng approval duy nhất.
- [ ] Owner, risk acceptance, người phê duyệt độc lập và ticket rõ ràng.
- [ ] Có expiry ISO 8601 UTC/offset, thời hạn ngắn và remediation deadline.
- [ ] Có compensating controls đã được kiểm thử, không chỉ mô tả.
- [ ] RBAC trên exception resources chỉ cho identity được ủy quyền.
- [ ] Có automation/controller thực sự **enforce expiry**, không chỉ gửi email nhắc.
- [ ] Có lịch review trước hạn và quy trình emergency renewal.
- [ ] Đã kiểm tra PSA/engine khác không tiếp tục deny một control cần ngoại lệ.
- [ ] Không dùng namespace privileged chung khi chỉ một workload cần nới.

### 18.5. Khi ngoại lệ đang Active

- [ ] Exception record ở Git/registry khớp live resource và policy engine đã reconcile.
- [ ] Test workload đúng scope được phép **chỉ control đã phê duyệt**.
- [ ] Test workload khác/namespace khác/image khác/control khác **không được miễn**.
- [ ] Có audit về policy ID + exception ID, thời điểm và scope áp dụng.
- [ ] Monitoring có alert nearing expiry, orphan owner, repeated renewals.
- [ ] Có kiểm tra policy engine health và fail-open conditions.
- [ ] Workload replacement/rollout đã được thử, không chỉ Pod cũ Running.
- [ ] Mọi thay đổi ngoại lệ qua PR/approval, không patch live ngoài quy trình.
- [ ] Nếu incident, có cách thu hồi ngoại lệ mà vẫn quản lý availability impact.

### 18.6. Khi thu hồi hoặc hết hạn

- [ ] Workload đã sửa để pass policy enforce mà không cần exception.
- [ ] Đã gỡ record khỏi source of truth qua PR đã duyệt.
- [ ] Reconciler đã gỡ/disable exception live; không chỉ đổi status ticket.
- [ ] Có negative test: manifest cũ vi phạm bị deny sau expiry/revoke.
- [ ] Có positive test: manifest mới hợp lệ vẫn được admit.
- [ ] Không còn grant/exception chồng lắp đang cho phép vi phạm.
- [ ] Namespace labels đã trả về policy level/version được phê duyệt.
- [ ] Không còn Pod mới được tạo theo cấu hình cũ ngoài ý định.
- [ ] Audit trail có thời điểm closure, approver và bằng chứng.
- [ ] Có xử lý chi phí/rủi ro tài nguyên tồn dư nếu tạo namespace/node pool ngoại lệ.

### 18.7. Khi có sự cố do policy

- [ ] Xác nhận context/namespace chính xác trước khi chỉnh.
- [ ] Đọc output admission, events của ReplicaSet/Job/controller, không chỉ tìm Pod đã bị deny.
- [ ] Phân biệt PSA deny, webhook deny, webhook outage, RBAC Forbidden, quota và validation.
- [ ] Xác định policy pack, PSS pinned version, engine version, GitOps revision.
- [ ] Không tự hạ enforce thành privileged toàn cluster để xử lý nhanh.
- [ ] Không xóa admission webhooks hoặc control-plane settings khi không được phê duyệt.
- [ ] Chọn sửa Pod template hoặc rollback scoped policy release có review.
- [ ] Nếu cần ngoại lệ, tạo timebox/owner/approval và positive/negative tests.
- [ ] Sau khắc phục, kiểm tra Deployment Available, HPA behavior và request SLO.
- [ ] Postmortem gồm root cause về release/test/exception governance, không chỉ symptom.

## 19. Tổng kết và mô hình vận hành bền vững

### 19.1. Bốn câu hỏi phải trả lời ở mọi policy release

| Câu hỏi | Bằng chứng tối thiểu |
| --- | --- |
| **Chính sách nào?** | Policy ID, Git commit/tag, PSS/engine/API version |
| **Áp ở đâu và ở chế độ nào?** | Namespace/cluster scope, enforce/warn/audit, live resources |
| **Ai được miễn, miễn điều gì, đến khi nào?** | Exception ID, workload/SA/control scope, owner, approvers, expiry enforcement |
| **Làm sao biết đang hoạt động đúng?** | Positive/negative tests, GitOps sync, admission telemetry, application SLO |

Thiếu một câu trả lời khiến thay đổi khó audit, khó rollback và dễ gây bất ngờ trong rolling update hoặc node failure.

### 19.2. Công thức suy nghĩ về ngoại lệ

Một ngoại lệ không nên được đánh giá bằng số lượng trường có trong YAML mà bằng:

~~~text
Ngoại lệ được kiểm soát =
  scope nhỏ nhất khả thi
  + control cụ thể
  + nguồn phê duyệt đáng tin
  + thời gian hữu hạn
  + compensating controls đã test
  + enforcement thật tại admission/engine
  + evidence sau khi thu hồi
~~~

Nếu chỉ có ID/approval/expiry text nhưng **không có enforcement**, đó vẫn là một hồ sơ quản trị chưa hoàn chỉnh; nếu exception match mọi Pod, nó không có scope nhỏ nhất dù thời gian chỉ một ngày.

### 19.3. Mối liên hệ với mô hình trạng thái mong muốn Kubernetes

Policy-as-code và ngoại lệ phải có chu trình reconcile giống các tài nguyên ứng dụng:

~~~mermaid
flowchart TD
    SOURCE["Git: reviewed policy + exceptions"] --> CI["Tests, risk approvals, version"]
    CI --> RELEASE["Policy release"]
    RELEASE --> RECON["GitOps / controller reconcile"]
    RECON --> LIVE["Admission live state"]
    LIVE --> WORKLOAD["Pod/Deployment/Job lifecycle"]
    WORKLOAD --> SIGNAL["Policy violations + SLO + audit"]
    SIGNAL --> REV["Review / remediation / expiry"]
    REV --> SOURCE
~~~

**Desired policy** chỉ có giá trị nếu **actual admission** hội tụ, không drift, và **outcomes** được quan sát. Một exception có ngày kết thúc phải được thu hồi khỏi actual cluster, không chỉ đóng ticket.

### 19.4. Kết luận

Quản lý phiên bản chính sách và ngoại lệ có kiểm soát là **quản trị thay đổi bảo mật**, không chỉ viết các rules trong YAML. Kubernetes cung cấp Pod Security Standards/Admission với cấp độ `privileged`, `baseline`, `restricted` cùng các chế độ `enforce`, `warn`, `audit`; các engine khác có thể bổ sung các quy tắc đặc thù. Mỗi cơ chế có **phạm vi, version, cách thực thi và giới hạn riêng**, nên một ngoại lệ được một engine chấp nhận **không tự vượt qua** policy deny từ engine khác.

Một chính sách vận hành tốt được **version hóa trong Git**, kiểm thử với manifest đã render, triển khai qua canary/waves, quan sát policy denials lẫn SLO, có rollback và kiểm soát drift. Ngoại lệ chỉ đáng tin khi **đúng workload, đúng control, đúng namespace, được phê duyệt độc lập, có expiry thực thi và có kiểm chứng thu hồi**. Không dùng annotation tự khai, wildcard, namespace privileged hoặc xóa webhook để xử lý nhanh một Pod legacy.

Trong hệ thống Kubernetes nơi Pod liên tục được thay do Deployment rollout, HPA, scheduling, node failure và Job controllers, thay đổi policy có thể tác động đến **khả năng phục hồi ứng dụng** vào thời điểm không ngờ tới. Kết hợp policy-as-code, RBAC, admission, networking, storage, Secret management, audit và vận hành theo trạng thái mong muốn sẽ giúp bảo vệ workloads mà vẫn giữ **khả năng triển khai, giám sát, khắc phục sự cố và thu hồi ngoại lệ một cách an toàn, có thể kiểm chứng**.












