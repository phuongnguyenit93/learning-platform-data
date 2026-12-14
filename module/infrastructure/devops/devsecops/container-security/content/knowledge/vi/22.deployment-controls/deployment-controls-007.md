# Viết chính sách với Kyverno hoặc OPA Gatekeeper

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chương:** Kiểm soát triển khai  
> **Chủ đề:** Thiết kế, viết, kiểm thử và vận hành chính sách **Policy as Code** với **Kyverno** hoặc **OPA Gatekeeper** nhằm giảm rủi ro khi triển khai container/Kubernetes; liên kết kiểm soát image, SBOM, đặc quyền Linux, secrets, network, volume và ứng phó sự cố.

## 1. Mục tiêu học tập và vấn đề cần giải quyết

Sau bài học, người học có thể:

1. Giải thích **admission control** trong Kubernetes khác với lint YAML, quét image, runtime detection và NetworkPolicy ở điểm nào.
2. So sánh Kyverno và OPA Gatekeeper ở mô hình chính sách, cách cài/áp, khả năng audit và các yêu cầu vận hành.
3. Viết được ví dụ chính sách Kyverno dựa trên `ClusterPolicy` và Gatekeeper dựa trên `ConstraintTemplate`/`Constraint` để **từ chối Pod privileged** hoặc **bắt buộc root filesystem chỉ đọc**.
4. Lập luận trường hợp nào cần policy cho Pod thực, trường hợp nào cần kiểm trước ở **Pod template của Deployment/StatefulSet/DaemonSet/Job/CronJob**.
5. Tạo negative tests có giới hạn rõ ràng: Pod vi phạm phải bị **deny**; Pod phù hợp được **allow**; không chạy workload privileged chỉ để thử enforcement.
6. Hiểu khác nhau giữa **enforce**, **audit/background scan** và **dry-run**; tránh nhầm một PolicyReport/violation thành bằng chứng API đã chặn.
7. Xử lý dependency của admission webhook, phạm vi cluster/namespace, exemptions, permission, version drift, rollout/rollback và tình huống outage.
8. Xây pipeline CI/GitOps với policy repository, review, test, staging, canary, giám sát và incident response.

**Tình huống:** một Pod chạy image đã ký và quét CVE nhưng được deploy với `privileged: true` cùng runtime socket. Developer nói CI đã PASS; SRE nói YAML được Kubernetes API nhận; Security nói namespace phải đạt baseline. Cả ba tuyên bố có thể cùng đúng mà hệ thống vẫn không an toàn: **CI image scanning không đánh giá Pod permissions**, còn API nhận Pod không có nghĩa cluster đang enforce quy tắc cấm privileged.

Kyverno hoặc OPA Gatekeeper giúp biến các quy ước “không được privileged/hostPath”, “phải dùng image được duyệt”, “phải có owner labels” thành **điều kiện máy đánh giá được ở admission và/hoặc audit**. Đây là một lớp trong **defense in depth**, không phải sự thay thế cho image signing, CNI, IAM, runtime isolation hay monitoring.

## 2. Admission control ở đâu trong luồng triển khai?

```mermaid
flowchart TD
    G["Git / Helm / Kustomize"] --> CI["CI: render, static policy tests, image scan/sign"]
    CI --> API["Kubernetes API request"]
    API --> AUTH["Authentication + authorization"]
    AUTH --> MUT["Mutating admission theo cấu hình"]
    MUT --> VAL["Validating admission / Kyverno / Gatekeeper / PSA"]
    VAL --> DEC{"Được chấp thuận?"}
    DEC -- "Không" --> ERR["API từ chối: không tạo/cập nhật object"]
    DEC -- "Có" --> ETCD["API lưu trạng thái"]
    ETCD --> CTRL["Controller / Scheduler / Kubelet"]
    CTRL --> RUNTIME["CRI / OCI runtime / Linux kernel"]
    RUNTIME --> AUDIT["Runtime detection, CNI/CSI/IAM monitoring"]
```

Sơ đồ là **mô hình khái niệm**, không phải tài liệu cam kết thứ tự tuyệt đối của mọi webhook/policy engine trong mọi phiên bản Kubernetes. Kubernetes có admission phases, các cơ chế có thể gọi lại sau mutation và các controller riêng; với một thao tác `CREATE/UPDATE`, cần xác minh **đối tượng và operation** mà webhook/policy thực nhận.

### 2.1. Một policy admission giải quyết điều gì?

Ví dụ quy tắc: “Một Pod ứng dụng không được có container `privileged: true`.”

- Người phát triển gửi Pod hoặc Deployment.
- API server/admission kiểm tra resource/PodSpec theo policy.
- Nếu request thuộc scope và engine đang **enforce**, đối tượng vi phạm bị từ chối ở thời điểm policy áp dụng.
- Kubelet/runtime không nhận Pod mới bị từ chối bởi admission.
- Với resource **đã tồn tại trước khi policy được bật**, admission không tự quay ngược thời gian xóa Pod; audit/background tools có thể tìm vi phạm, remediation cần runbook riêng.

### 2.2. Sáu lớp kiểm soát không được đánh đồng

| Kiểm soát | Thời điểm | Kiểm được gì | Không tự bảo đảm |
|---|---|---|---|
| Dockerfile/image lint | Trước build/release | Base image, USER, Dockerfile patterns | Pod template/hostPath ngoài image |
| Image scan + SBOM | Sau build, trước deploy, định kỳ | Thành phần và lỗ hổng được scanner biết | Runtime isolation, IAM, CNI enforcement |
| Image signature/attestation | Khi phát hành/xác minh | Artifact digest gắn signer/build identity | Image không có mọi CVE hoặc Pod không privileged |
| **Admission policy** | Kubernetes API CREATE/UPDATE theo scope | Nội dung request object và một phần context API | Kernel thực thi, traffic thực, hành động ngoài API |
| **Audit/background scan** | Định kỳ/async theo cấu hình | Phát hiện resource hiện có vi phạm | Tự động chặn Pod đã chạy trước đó |
| Runtime/network/storage monitoring | Khi Pod thực thi | Process/file/network/volume behavior | Tự sửa manifest/logic ứng dụng |

Một Pod có `runAsNonRoot: true` được admission cho qua vẫn có thể truy cập cloud API với IAM rộng hoặc bị SSRF. Tương tự, NetworkPolicy chỉ có tác dụng với CNI có enforcement; admission kiểm YAML của NetworkPolicy không tự chứng minh traffic bị chặn.

## 3. Kyverno và OPA Gatekeeper: giống nhau và khác nhau

### 3.1. Hai cách tiếp cận

**Kyverno** cung cấp chính sách khai báo gần với Kubernetes YAML, với cơ chế validate, mutate, generate và một số khả năng riêng tùy loại chính sách/phiên bản. Các họ policy/CRD tiến hóa theo bản Kyverno: ví dụ **ClusterPolicy/Policy dạng truyền thống** và các API/CEL-based policy mới. Học viên cần biết chính xác version/CRD của cluster trước khi áp ví dụ.

**OPA Gatekeeper** kết hợp **OPA/Rego** với Kubernetes admission và auditing. Trong mô hình truyền thống:

1. Viết `ConstraintTemplate` mô tả constraint type và Rego.
2. Gatekeeper tạo/sử dụng CRD cho loại Constraint tương ứng.
3. Tạo một hoặc nhiều **Constraint** với match/parameters/enforcementAction.
4. Gatekeeper webhook kiểm request admission, audit controller kiểm resources hiện có theo cấu hình.

Gatekeeper không phải OPA server standalone mặc định; nó là **cách tích hợp OPA/Rego vào Kubernetes policy enforcement** với lifecycle/audit riêng.

### 3.2. Ma trận lựa chọn thực tế

| Tiêu chí | Kyverno | OPA Gatekeeper |
|---|---|---|
| Ngôn ngữ | Kubernetes-style YAML, expressions; có nhiều policy API theo version | Rego trong ConstraintTemplate, Constraint cấu hình match/parameters |
| Độ gần với YAML Kubernetes | Cao với policy khai báo | Cao ở Constraint, nhưng logic validation thường viết Rego |
| Mô hình tái sử dụng | Rule/Policy/PolicyException hoặc cơ chế cùng loại tùy version | ConstraintTemplate tái sử dụng với nhiều Constraint |
| Validate/deny | Có | Có |
| Mutate/generate | Có khả năng tương ứng ở Kyverno theo API/version | Gatekeeper chủ yếu validation/audit; mutation/sync có khả năng/version riêng, không mặc nhiên tương đương Kyverno |
| Existing resources | Background scan/report theo policy/rule | Audit violations theo Constraint/config |
| Test offline | Kyverno CLI, policy tests tùy version | OPA Rego tests, Gatekeeper gator verify/test tùy version |
| Kỹ năng nổi bật | YAML/Kubernetes manifests, JMESPath/CEL tùy API | Rego, OPA input/model, data sync |
| Điểm phải xác minh | Rule schema và failureAction, autogen, background support | ConstraintTemplate syntax, Constraint matching, Rego version, audit/enforcementAction |
| Rủi ro vận hành | Admission/webhook dependency, exceptions, policy drift | Tương tự; thêm sync/audit/OPA data scope |

**Không có khuyến nghị “công cụ X luôn bảo mật hơn công cụ Y”.** Chọn theo control cần thực thi, kỹ năng đội vận hành, hỗ trợ phiên bản, khả năng test/observability, SLA webhook và tích hợp GitOps.

### 3.3. Chọn nhanh theo nhu cầu

- Tổ chức ưu tiên **policy YAML theo tài nguyên Kubernetes**, nhiều trường mẫu và một pipeline Kyverno hiện có: Kyverno có thể giảm độ phức tạp ban đầu.
- Tổ chức cần **logic tổng quát tái dùng, aggregate conditions, data/rego expertise** và đang dùng OPA: Gatekeeper có thể phù hợp.
- Cần thay đổi giá trị PodSpec tự động thay vì từ chối: xem **mutating admission** với Kyverno hoặc công cụ phù hợp, nhưng phải test tương thích và ownership; mutation không nên âm thầm cấp quyền cao.
- Cần chính sách Kubernetes-native CEL/ValidatingAdmissionPolicy: có thể xem như một phương án khác theo bản Kubernetes, không bắt buộc đi qua hai công cụ trong bài này.
- Có nhu cầu kiểm image signature: kiểm tính năng verifyImages/hệ sinh thái signer theo phiên bản/điều kiện cụ thể; một quy tắc registry allowlist **không thay thế kiểm chữ ký**.

## 4. Trước khi viết policy: threat model và phạm vi cần enforce

### 4.1. Một policy statement tốt phải đo được

Thay vì:

> “Pod phải an toàn.”

Hãy viết:

> “Mỗi application container trong namespace production phải khai báo `readOnlyRootFilesystem: true`; mọi `containers` và `initContainers` phải không có `privileged: true`; không được mount `hostPath` ngoài exceptions được duyệt.”

Policy statement cần ít nhất:

- **Object:** Pod / namespace / workload controller / image / resource nào?
- **Operation:** CREATE, UPDATE hay nhiều operation? Có xử lý DELETE và subresource không?
- **Scope:** namespace labels, workload labels, ServiceAccount, cluster/node pool/trust zone nào?
- **Predicate:** điều kiện cụ thể có thể PASS/FAIL, mặc định missing field xử lý ra sao?
- **Exceptions:** ai duyệt, ràng buộc field/namespace/name, hết hạn và cách giám sát?
- **Enforcement:** Enforce/deny hay Audit/warn? Khi webhook down phải làm gì?
- **Evidence:** unit tests, negative admission tests, PolicyReports/violations, Pod runtime readback.
- **Owner:** người viết rule, vận hành webhook, review rủi ro, sửa workload và người có quyền rollback.

### 4.2. Các rủi ro thường áp chính sách

| Control | Mục tiêu | Kiểm tra không nên bỏ qua |
|---|---|---|
| Cấm privileged containers | Giảm truy cập host kernel/device | Regular, init và ephemeral/debug path |
| Drop capabilities | Giảm Linux capabilities | `allowPrivilegeEscalation`, `NET_ADMIN`/`SYS_ADMIN` exceptions |
| Rootfs chỉ đọc | Hạn khả năng sửa filesystem image | Volume RW exception riêng, /tmp/emptyDir |
| Không hostPath/runtime socket | Tránh đọc/sửa host node | Unix socket vẫn nguy hiểm dù mount RO |
| Image source/digest | Giảm mutable/untrusted image | Signature/provenance phải có verification riêng |
| Seccomp/default | Hạn syscall surface | RuntimeDefault thực sự được runtime áp |
| ServiceAccount auto-mount | Hạn token Kubernetes không cần | RBAC/cloud workload identity là các lớp khác |
| Network segregation | Yêu cầu labels/NetworkPolicy | CNI thực sự enforce, không chỉ YAML |
| Resource limits | Giảm rủi ro exhaustion | Memory/tmpfs, ephemeral-storage, node quotas |
| Secret hygiene | Hạn plaintext env và references rộng | Secret API/RBAC/rotation phải được kiểm riêng |

### 4.3. Bắt đầu ở Audit hay Enforce?

Triển khai an toàn thường đi qua:

1. **Inventory:** thu loại workload, namespace, version, tỷ lệ vi phạm.
2. **Audit:** bật ghi nhận/report có giới hạn, xử lý false positives.
3. **Staging/Canary Enforce:** thử Pod hợp lệ/không hợp lệ trên cluster lab, sau đó một nhóm namespace canary.
4. **Production Enforce:** chặn vi phạm với exception hẹp, SLA/webhook health đạt.
5. **Continuous audit:** phát hiện resources tồn tại trước policy, controller drift và kỹ thuật bypass.
6. **Periodic review:** cập nhật rule khi phiên bản Kubernetes/runtime/Kyverno/Gatekeeper đổi.

**Không dùng audit mãi mãi cho quy tắc critical rồi báo “đã chặn privileged”.** Nhưng cũng không bật deny đột ngột toàn cluster khi chưa biết system agents/DaemonSets và khả năng khôi phục.

## 5. Nền tảng test an toàn và quy ước file ví dụ

### 5.1. Môi trường giả định

Các ví dụ YAML dưới đây dành cho **cluster lab/kind hoặc namespace riêng có permission rõ**, **không áp ngay lên production**:

- Đã được operator cài **một trong** hai engine Kyverno hoặc Gatekeeper tương thích; cài engine/CRDs là phần quản trị platform, không tự tạo cluster-scoped policy trong shared cluster.
- Có quyền cần thiết để tạo policy test trong cluster lab. Trong tổ chức, các quyền `ClusterPolicy`/`ConstraintTemplate`/`Constraint` thường được giới hạn riêng.
- Có Kubernetes CLI, `jq` tùy bài; image BusyBox/Alpine hợp lệ theo registry policy của cluster.
- Với policy thuộc cluster scope, ngay cả gắn tên `lab`, rule match sai cũng có thể tác động namespace khác. Kiểm tra match/namespace filter **trước khi áp**.
- Manifest “unsafe” chỉ dùng trong `--dry-run=server` hoặc offline tests, không triển khai Pod privileged.

### 5.2. Các nhóm tệp lab

```text
kyverno/
  require-rofs.yaml
  pod-good.yaml
  pod-bad.yaml
  optional-tests.yaml

gatekeeper/
  template-deny-privileged.yaml
  constraint-lab.yaml
  pod-good.yaml
  pod-bad.yaml

evidence/
  policy-version.txt
  test-results.txt
  admission-audit-reference.txt
```

Đây là **cấu trúc minh họa để người học tạo ở máy lab**, không phải yêu cầu công cụ soạn bài tạo các file này trong repo hiện tại.

### 5.3. Quy tắc kiểm version trước khi copy YAML

Cần đối chiếu tài liệu **đúng phiên bản được cài**:

- Kubernetes server version và Pod Security Admission config.
- Kyverno policy API: `kyverno.io/v1 ClusterPolicy` hay API mới; vị trí `failureAction`, rule schema và CLI version.
- Gatekeeper ConstraintTemplate API, CRD đã đăng ký, OPA/Rego syntax (legacy và `rego.v1`), Gator/OPA CLI compatibility.
- Webhook failurePolicy, namespaceSelector/objectSelector, timeouts, RBAC và exemptions.
- Nếu dùng CEL/ValidatingAdmissionPolicy, kiểm Kubernetes version, bindings và parameter resource support.

Một ví dụ hoạt động ở một minor version **không tự là hợp đồng API bất biến** cho mọi future release. Bài dùng **policy truyền thống** để làm rõ logic; platform team phải pin/tái kiểm thử version trong CI.

## 6. Kyverno: mô hình ClusterPolicy và validation

### 6.1. Các đối tượng và thuật ngữ

- `ClusterPolicy` (thường ở API `kyverno.io/v1` trong policy truyền thống): áp scope rộng theo rule match/exclude.
- `Policy`: có phạm vi namespace; vẫn phải hiểu cách match resources và rule variables.
- `rules[].match/exclude`: xác định resource nào được kiểm tra.
- `validate`: pattern/deny/foreach cùng cách chỉ ra `failureAction` theo version.
- `mutate`: sửa object khi request qua admission theo rule version hỗ trợ, không thay thế code review.
- `generate`: tạo resource liên quan trong các workflow được hỗ trợ, cần quyền quản lý tạo object.
- `background`: tác động tới background scans/report theo rule phù hợp, không phải chế độ “chặn thêm” các Pod đã chạy.
- `PolicyException` hoặc cơ chế exclusion phù hợp: quản lý ngoại lệ có owner, thời hạn và scope rõ; API/feature support phải kiểm bản Kyverno.

### 6.2. Kyverno ClusterPolicy mẫu: bắt buộc rootfs RO

Ví dụ sau dùng policy truyền thống, `validate.foreach` để kiểm **mỗi container**. Vị trí `validate.failureAction` dựa trên schema Kyverno hỗ trợ tính năng này; với bản cũ có thể thấy `spec.validationFailureAction`, không pha trộn field mà không kiểm CRD.

```yaml
apiVersion: kyverno.io/v1
kind: ClusterPolicy
metadata:
  name: lab-require-readonly-rootfs
spec:
  background: true
  rules:
    - name: check-regular-containers
      match:
        any:
          - resources:
              kinds:
                - Pod
              namespaces:
                - policy-lab
      validate:
        failureAction: Enforce
        message: "All regular containers must set readOnlyRootFilesystem=true."
        foreach:
          - list: "request.object.spec.containers"
            deny:
              conditions:
                any:
                  - key: "{{ element.securityContext.readOnlyRootFilesystem || `false` }}"
                    operator: Equals
                    value: false
    - name: check-init-containers
      match:
        any:
          - resources:
              kinds:
                - Pod
              namespaces:
                - policy-lab
      validate:
        failureAction: Enforce
        message: "All init containers must set readOnlyRootFilesystem=true."
        foreach:
          - list: "request.object.spec.initContainers || `[]`"
            deny:
              conditions:
                any:
                  - key: "{{ element.securityContext.readOnlyRootFilesystem || `false` }}"
                    operator: Equals
                    value: false
```

**Cơ chế:**

- `match.resources.kinds: Pod` + `namespaces: [policy-lab]` giới hạn kiểm vào **Pod** trong namespace lab. Vì là ClusterPolicy, quyền tạo rule vẫn mang rủi ro cluster-wide nếu cấu hình sai.
- `foreach.list` chọn các phần tử; `element` là container hiện tại.
- Biểu thức `|| `false`` trong JMESPath dùng false làm fallback khi field thiếu/null; thiếu field hoặc `false` đều bị deny.
- `initContainers || `[]`` trả danh sách rỗng nếu không có init containers.
- `failureAction: Enforce` yêu cầu rule từ chối với violation; nếu bản Kyverno không hiểu field, **test schema và không áp policy nhầm phiên bản**.
- `background: true` giúp audit phù hợp nhưng **không xóa Pod vi phạm đã tồn tại**.

**Phạm vi có chủ ý:** đây là bài lab cho **Pod CREATE/UPDATE** qua admission. Không tuyên bố đã cover `pods/ephemeralcontainers` subresource, các custom resource trực tiếp hoặc **controller templates** chỉ vì `match Pod`; cần test riêng admission/autogen và các cơ chế controller admission đang có. Một CronJob có thể được API nhận dù Pod sau này bị policy chặn.

### 6.3. Vì sao việc bắt buộc rootfs RO cần thêm volume review?

```yaml
# Đoạn minh họa: rootfs RO nhưng volume tạm vẫn đọc-ghi.
securityContext:
  readOnlyRootFilesystem: true
volumeMounts:
  - name: scratch
    mountPath: /tmp
    readOnly: false
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 32Mi
```

Đó có thể là thiết kế hợp lệ để app tạo file tạm. Tuy nhiên nếu thay `emptyDir` bằng `hostPath: /` hoặc runtime socket, rootfs RO **không chặn** đọc/sửa host qua mount. Một policy RO **chưa đủ**; phải có rule riêng về volume types/mount destinations, privileged, UID/GID, CNI và IAM.

### 6.4. Chuẩn bị chính sách cho production

Trước khi nhân rộng rule:

1. Quyết định app containers nào bắt buộc RO; system agents/legacy có exception gì và thời hạn.
2. Test image có thể chạy RO không, đường ghi ứng dụng ở `/tmp`, `/run`, cache, logs.
3. Review namespace mapping qua labels/namespaces; không hard-code `policy-lab` lên production.
4. Bổ sung init, sidecar, ephemeral/debug paths và các controller templates trong kiểm thử.
5. Kiểm tra kết quả audit/background scan và việc deny CREATE/UPDATE ở admission.
6. Theo dõi webhook healthy, availability, failurePolicy và triage path khi Pod bị từ chối.
7. Lưu manifest policy theo GitOps, review version và tự động kiểm policy CLI.

## 7. Kyverno: quy tắc cấm privileged container

Thêm một kiểm soát khác so với rootfs RO: kiểm tra trường `securityContext.privileged`. Ví dụ policy truyền thống với ba nhóm regular/init/ephemeral nên được viết có chủ ý; trong thực tế **quyền tạo ephemeral container** đi qua subresource và phải test riêng theo Kubernetes/Kyverno version.

### 7.1. Ví dụ rule với regular và init containers

```yaml
apiVersion: kyverno.io/v1
kind: ClusterPolicy
metadata:
  name: lab-disallow-privileged
spec:
  background: true
  rules:
    - name: deny-privileged-regular
      match:
        any:
          - resources:
              kinds: ["Pod"]
              namespaces: ["policy-lab"]
      validate:
        failureAction: Enforce
        message: "privileged=true is not allowed for regular containers."
        foreach:
          - list: "request.object.spec.containers"
            deny:
              conditions:
                any:
                  - key: "{{ element.securityContext.privileged || `false` }}"
                    operator: Equals
                    value: true
    - name: deny-privileged-init
      match:
        any:
          - resources:
              kinds: ["Pod"]
              namespaces: ["policy-lab"]
      validate:
        failureAction: Enforce
        message: "privileged=true is not allowed for init containers."
        foreach:
          - list: "request.object.spec.initContainers || `[]`"
            deny:
              conditions:
                any:
                  - key: "{{ element.securityContext.privileged || `false` }}"
                    operator: Equals
                    value: true
```

Đây là rule **hạn chế một quyền cụ thể**; không thay `allowPrivilegeEscalation: false`, drop capabilities, seccomp, Pod Security Restricted hay policy hostPath. Có những container không privileged nhưng vẫn có quyền nguy hiểm qua hostPath/socket, `hostNetwork` hoặc IAM role rộng.

### 7.2. Bài học từ hai rule Kyverno

- Mọi rule có **match scope** rõ và mode Enforce. Một rule chỉ match Namespace object sẽ không tự kiểm các Pod trong namespace.
- Kiểm mọi phần tử container trong list; chỉ kiểm `containers[0]` là sai.
- “Không khai báo privileged” được hiểu false trong ví dụ, nhưng tổ chức có thể yêu cầu explicit `privileged: false` qua rule khác nếu muốn audit cấu hình.
- Nếu một Pod bị sửa qua API subresource debug hoặc một controller được phép tạo Pod, phải chứng minh policy được gọi cho **operation/resource thực tế**, không suy từ rule text.
- Không tắt system-wide webhook vì một Pod bị deny; sửa PodSpec và ngoại lệ hẹp nếu có căn cứ.

## 8. Kyverno: registry allowlist không đồng nghĩa verify chữ ký

### 8.1. Các mức kiểm soát artifact

| Mức | Kiểm tra | Có ngăn được gì? | Chưa ngăn được gì? |
|---|---|---|---|
| Registry allowlist | `image` bắt đầu đúng registry/namespace | Pull từ registry ngoài danh sách | Image độc hại đã được upload vào registry hợp lệ |
| Digest pin | Reference cố định bằng `@sha256:...` | Mutable tag drift ở release pin | Artifact được ký bởi ai? CVE? |
| Signature verification | Trust signer/issuer/subject, digest | Artifact không có chứng cứ signer tin cậy | Quyền Pod/IAM/CNI và mọi vulnerability |
| SBOM/CVE gate | Components/advisories/risk policy | Lỗ hổng vượt ngưỡng được biết lúc scan | Các exploit mới, vận hành runtime và IAM |

Kyverno có cơ chế verify image signature/attestation theo policy API/phiên bản tương ứng, nhưng **đừng viết một regex `registry.example.invalid/*` rồi tuyên bố đã kiểm supply-chain provenance**. Nếu cần ví dụ verifyImages thực thi, phải chọn phiên bản Kyverno, signer/trust roots, registry và flow phù hợp; không đặt public key giả rồi cho rằng policy production đã hoạt động.

### 8.2. Quy tắc kiến trúc nên áp dụng

- CI build, quét, ký artifact theo digest, lưu SBOM và provenance.
- Admission kiểm reference/digest, signer/attestation theo release policy và engine được hỗ trợ.
- Registry IAM giới hạn push/delete, audit mọi thay đổi.
- Pod Runtime đọc `imageID` và so với release digest theo đúng manifest/platform.
- Khi signer bị lộ, có runbook revoke/rotate, quarantine image và audit những Pod đã chạy.

## 9. Gatekeeper: ConstraintTemplate + Constraint

### 9.1. Vai trò của từng object

**ConstraintTemplate** định nghĩa:

- Tên Constraint kind sẽ được đăng ký qua CRD, ví dụ `K8sDenyPrivileged`.
- Cấu trúc optional parameters (OpenAPI schema) cho những người tạo Constraint.
- Rego policy body: cách đánh giá `input.review.object` và trả về violations.

**Constraint** là bản áp dụng quy tắc đó:

- Khai báo loại resource/namespace/labels được match.
- Chọn enforcementAction (deny/dryrun/warn theo version và khả năng của Gatekeeper).
- Có thể truyền parameters cho ConstraintTemplate để tái dùng rule theo policy domain.

```mermaid
flowchart LR
    CT["ConstraintTemplate: kind + Rego"] --> CRD["Gatekeeper quản constraint type"]
    CRD --> C1["Constraint: policy cho Pod namespace lab"]
    CRD --> C2["Constraint: policy cho Pod namespace khác"]
    C1 --> G["Gatekeeper admission"]
    C2 --> G
    G --> API["API request: allow/deny"]
    C1 --> AUD["Gatekeeper audit/report"]
    C2 --> AUD
```

**Lưu ý:** Việc tạo CRD có thể bất đồng bộ sau khi apply ConstraintTemplate. Chỉ tạo Constraint sau khi template đã hợp lệ và CRD/constraint kind sẵn sàng. Không áp ConstraintTemplate mới chưa kiểm lên shared cluster; phạm vi kind của CRD là cluster-scoped.

### 9.2. OPA Rego nhận những dữ liệu nào?

Gatekeeper admission template thường đánh giá dữ liệu từ `input.review` do Gatekeeper cung cấp, ví dụ:

```json
{
  "review": {
    "kind": {"kind": "Pod"},
    "operation": "CREATE",
    "namespace": "policy-lab",
    "object": {
      "metadata": {"name": "example-pod"},
      "spec": {
        "containers": [
          {"name": "app", "securityContext": {"privileged": true}}
        ]
      }
    }
  }
}
```

Đây là **đầu vào logic giản lược**, không phải AdmissionReview nguyên trạng. Rego có thể kiểm `input.review.object.spec.containers[_]`; nếu field không tồn tại, truy vấn thất bại theo semantics Rego (hữu ích khi kiểm trường optional). Audit input và admission input có thể khác thuộc tính; đừng mặc định mọi trường người dùng/method luôn có trong background audit.

### 9.3. Ranh giới data/sync của Gatekeeper

Gatekeeper có thể đồng bộ một số cluster resources để Rego tham chiếu qua `data.inventory` theo cấu hình. **Không tự thấy mọi object toàn cluster**, đặc biệt Secret data nhạy cảm hoặc đối tượng chưa được sync. Chính sách dựa vào namespace labels/ConfigMap/inventory phải khai báo và kiểm sync permissions, độ mới, và fail behavior; đừng giả định một policy cross-object sẽ luôn có dữ liệu đúng tại admission.

## 10. Gatekeeper: viết Rego để cấm privileged containers

### 10.1. ConstraintTemplate có Rego và schema rõ ràng

Mẫu dùng **Rego v1 syntax** (`import rego.v1`) trong các phiên bản Gatekeeper/OPA hỗ trợ cú pháp đó. **Nếu Gatekeeper đang chạy bản chỉ chấp nhận Rego legacy, phải dùng cú pháp đã được phiên bản đó tài liệu hóa và test riêng; không copy/yêu cầu người vận hành vô hiệu policy để qua.**

Lưu thành `template-deny-privileged.yaml`:

```yaml
apiVersion: templates.gatekeeper.sh/v1
kind: ConstraintTemplate
metadata:
  name: k8sdenyprivileged
spec:
  crd:
    spec:
      names:
        kind: K8sDenyPrivileged
      validation:
        openAPIV3Schema:
          type: object
          properties: {}
  targets:
    - target: admission.k8s.gatekeeper.sh
      rego: |
        package k8sdenyprivileged

        import rego.v1

        violation contains {"msg": msg} if {
          c := input.review.object.spec.containers[_]
          c.securityContext.privileged == true
          msg := sprintf(
            "regular container %q must not be privileged",
            [c.name]
          )
        }

        violation contains {"msg": msg} if {
          c := input.review.object.spec.initContainers[_]
          c.securityContext.privileged == true
          msg := sprintf(
            "init container %q must not be privileged",
            [c.name]
          )
        }

        violation contains {"msg": msg} if {
          c := input.review.object.spec.ephemeralContainers[_]
          c.securityContext.privileged == true
          msg := sprintf(
            "ephemeral container %q must not be privileged",
            [c.name]
          )
        }
```

**Giải thích:**

- `metadata.name` phải tương ứng với kind Constraint ở dạng lowercase theo quy ước CRD/Gatekeeper.
- `targets[].rego` chứa quy tắc OPA; `violation` phát ra message cho mỗi container có `privileged: true`.
- Nếu `securityContext` hoặc `privileged` không có, truy vấn Rego không tạo violation ở rule này (vì không bằng `true`). Việc bắt buộc **explicit false** cần một rule khác.
- Kiểm cả regular/init/ephemeral containers trong **Pod object**. Tuy nhiên **subresource `pods/ephemeralcontainers` có thể được Gatekeeper webhook/constraint match khác nhau tùy version**; không tự khẳng định ba vòng lặp trên bảo đảm chặn mọi thao tác debug.
- Một template có thể sinh nhiều violations trên một Pod; người viết policy có thể chọn message/format phù hợp để tránh quá nhiều logs.
- Cần kiểm `ConstraintTemplate` status/errors sau apply để bảo đảm Rego được load; CRD được đăng ký không tự chứng minh rule đang enforce mọi request.

**Caveat:** Gatekeeper phiên bản cũ có thể sử dụng Rego syntax dạng `violation[{"msg": msg}] { ... }`, trong khi OPA/Rego v1 sử dụng `violation contains {"msg": msg} if { ... }`. **Không trộn cú pháp** mà không xác định version hỗ trợ. Mẫu này minh họa version hiện đại, không tuyên bố tương thích với mọi cài đặt.

### 10.2. Constraint kích hoạt policy cho namespace lab

Khi template đã đăng ký Constraint type, tạo `constraint-lab.yaml`:

```yaml
apiVersion: constraints.gatekeeper.sh/v1beta1
kind: K8sDenyPrivileged
metadata:
  name: lab-deny-privileged
spec:
  enforcementAction: deny
  match:
    kinds:
      - apiGroups: [""]
        kinds: ["Pod"]
    namespaces:
      - policy-lab
```

Ý nghĩa:

- `ConstraintTemplate` định nghĩa **logic**; `K8sDenyPrivileged` Constraint là **bản áp dụng**.
- `enforcementAction: deny` yêu cầu chặn khi Gatekeeper nhận request thuộc scope và vi phạm; `dryrun` ghi nhận/audit mà không deny. Tên/behavior các action hỗ trợ phải kiểm theo Gatekeeper version.
- `match.kinds: Pod` chỉ match Pod API object, không tự kiểm Deployment object hay CRD template.
- `namespaces: [policy-lab]` là giới hạn mục tiêu; phân biệt với Gatekeeper webhook namespaceSelector/exemptions có thể lọc request **trước** khi Constraint được chạy.
- `ConstraintTemplate` vẫn là tài nguyên cluster-scoped; dùng trong **cluster lab riêng** hoặc platform workflow được phê duyệt, không cấp quyền tạo template cho mọi developer.

### 10.3. ConstraintTemplate có thể có tham số để tái dùng

Nếu nhiều nhóm muốn cấu hình khác nhau, định nghĩa `spec.crd.spec.validation.openAPIV3Schema` với properties/types/required phù hợp, rồi sử dụng `input.parameters` trong Rego; mỗi Constraint truyền giá trị ở `spec.parameters`.

Ví dụ **minh họa kiến trúc**, không phải một template/constraint hoàn chỉnh để apply:

```yaml
# Fragment schema trong ConstraintTemplate:
validation:
  openAPIV3Schema:
    type: object
    properties:
      approvedRegistries:
        type: array
        items:
          type: string

# Fragment Constraint:
parameters:
  approvedRegistries:
    - "registry.example.invalid/team/"
```

Với registry allowlist, cần xử lý chính xác host/repository names và case/format, tránh rule kiểm prefix lỏng cho phép `registry.example.invalid.evil`. Một allowlist vẫn không thay signature/provenance verification. Constraint validation schema nên kiểm parameters sai kiểu thay vì để Rego fail mơ hồ.

## 11. Gatekeeper: chính sách cấm hostPath và quyền node

**Mục tiêu:** nhận diện rủi ro mà một policy “Pod non-root” hoặc “rootfs RO” không chặn. Mount hostPath vào node có thể lộ file host; runtime socket gắn readOnly không ngăn client gọi API quản trị.

### 11.1. Rego rule cho Pod hostPath

Trong một ConstraintTemplate khác dành riêng cho loại policy `K8sDenyHostPath`, logic Rego v1 có thể viết:

```rego
package k8sdenyhostpath

import rego.v1

violation contains {"msg": msg} if {
  v := input.review.object.spec.volumes[_]
  v.hostPath
  msg := sprintf(
    "hostPath volume %q with path %q is forbidden",
    [v.name, v.hostPath.path]
  )
}
```

Đây chỉ là **đoạn Rego**, không phải `ConstraintTemplate` YAML hoàn chỉnh. Để áp dụng thực tế cần metadata/template, Constraint type/match, version compatibility và exception management. Rule đúng nghĩa “cấm **tất cả** hostPath” trong các Pod được match; muốn chấp nhận đúng một path của log collector phải thiết kế exception có **exact path, workload identity, node scope, RO mode, approval và expiry**.

**Không viết điều kiện allow chỉ dựa vào đường dẫn bắt đầu bằng `/var/log`.** Đường dẫn không chuẩn hóa, symlink, bind/projection khác nhau và path scope mở rộng có thể khiến kiểm prefix sai. Nếu có nhu cầu hostPath, cần policy/hạ tầng kiểm đường dẫn thực và kết quả mount.

### 11.2. Quy tắc ngoài admission

Một policy cấm hostPath trong Pod mới không tự:

- Gỡ mount trong Pod đã chạy.
- Bảo vệ host socket nếu attacker đã có quyền trực tiếp vào node/CRI.
- Chặn một người có quyền thay đổi/exempt webhook hoặc Gatekeeper Constraint.
- Mã hóa/backup dữ liệu trên node.
- Ngăn sidecar có quyền trong cùng Pod đọc/ghi volume RW khác.

Vì vậy phải có **node hardening, runtime socket permission, Pod Security Admission, RBAC, audit và incident response** bổ sung.

## 12. Kubernetes resources nào được check: Pod hay controller template?

### 12.1. Bảng đối chiếu đường dẫn PodSpec

| Resource | PodSpec trong object | Admission nhận lúc nào? |
|---|---|---|
| `Pod` | `spec` | Pod được tạo/cập nhật theo operation |
| `Deployment` | `spec.template.spec` | Deployment được tạo/cập nhật, trước Pod con |
| `StatefulSet` | `spec.template.spec` | Controller cập nhật template |
| `DaemonSet` | `spec.template.spec` | DaemonSet/template trên các node |
| `Job` | `spec.template.spec` | Job được tạo/cập nhật |
| `CronJob` | `spec.jobTemplate.spec.template.spec` | CronJob được tạo/cập nhật, trước lịch tạo Job |
| `Pod/ephemeralcontainers` | Subresource gắn với Pod đã có | Khi debug container được thêm |

Một Constraint chỉ match Pod có thể **deny Pod do Deployment controller cố tạo**, nhưng Deployment object đã được API chấp thuận trước đó. Hệ quả:

- Deployment/ReplicaSet tồn tại nhưng Pod liên tục báo FailedCreate/Forbidden trong Events.
- CronJob được lưu nhưng Job/Pod tạo về sau thất bại khi trigger.
- GitOps/controller cứ retry, gây nhiều log/alert nếu upstream template không được fix.

Muốn **fail fast** trước khi Pod con xuất hiện, cần check controller Pod templates ở CI và/hoặc admission. Kyverno truyền thống có cơ chế **auto-gen** cho một số validation rules từ Pod sang controllers khi đủ điều kiện và được bật/hỗ trợ; không mặc định mọi rule đều được auto-gen, nhất là foreach/subresources/custom workloads. Gatekeeper cần Constraint match tương ứng loại controller hoặc template/Rego xử lý nested paths, hoặc CI template validation riêng.

### 12.2. Đặc biệt quan trọng với CronJob

Ví dụ CronJob:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: report-daily
  namespace: policy-lab
spec:
  schedule: "5 3 * * *"
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: registry.example.invalid/reports@sha256:<approved-digest>
```

Policy chỉ match `Pod` không tự bảo đảm CronJob object bị deny khi CREATE. Cần test riêng CronJob admission hoặc **render/extract Pod template** trong CI trước khi chấp nhận release.

### 12.3. Admission policy không có quyền vượt RBAC

API server thường kiểm authorization trước admission: người dùng vẫn cần quyền `create/update` resource. Tuy nhiên quyền **bypass** có thể xuất phát từ:

- RBAC cho phép sửa `ValidatingWebhookConfiguration` / `MutatingWebhookConfiguration`.
- Quyền thay `ClusterPolicy`, `ConstraintTemplate`, Constraint, exemptions hoặc namespace labels được webhook dùng để exclude.
- Quyền cluster-admin hoặc host-root có thể thay cách enforcement hoạt động.
- Namespace/system exemptions đã được cấu hình rộng.
- Các luồng ngoài API Kubernetes, như thao tác trực tiếp containerd/CRI socket.

Do đó phải hạn quyền thay policy/webhook, ghi audit của mọi thay đổi và bảo vệ node/runtime. **Deny một Pod API request không thay thế kiểm soát host access.**

## 13. Background scan, audit, PolicyReports và violations

### 13.1. Sự khác biệt về thời điểm

| Tình huống | Admission Enforce | Audit/background |
|---|---|---|
| Pod mới CREATE vi phạm trong scope | **Deny** nếu engine/webhook khỏe, policy enforce | Có thể thêm record về violation |
| Pod cũ đã tồn tại trước policy | Không tự xóa/đổi quá khứ | Có thể được ghi nhận vi phạm nếu policy/audit support |
| PodSpec có điều chỉnh UPDATE | Có thể deny nếu operation/resource match | Kiểm theo cấu hình audit |
| CronJob template vi phạm | Chỉ deny CronJob nếu controller template được match; Pod con có thể bị deny về sau | Có thể audit CronJob tùy rules |
| Engine bị down/failurePolicy Ignore | Không bảo đảm deny | Có thể mất cả tín hiệu |
| Resource bị exempt | Không kiểm hoặc được miễn theo policy/webhook | Có thể không xuất hiện trong report |

### 13.2. Kyverno: kết quả và quan sát

Các Kubernetes policy report APIs/resource names phụ thuộc phiên bản Kyverno và các CRDs/report controllers được cài. Với hệ thống hỗ trợ, có thể quan sát:

```bash
# Chỉ đọc; nếu loại resource không tồn tại thì xác minh CRDs/version.
kubectl get clusterpolicy
kubectl get policyreport -A
kubectl get clusterpolicyreport
```

Một report `fail` nghĩa object không đáp ứng rule theo bối cảnh scan; không tự chứng minh request gần nhất đã bị deny. Một report `pass` cũng không chứng minh Pod đã được runtime enforce read-only mounts/NetworkPolicy. Kiểm policy status/conditions, events và admission logs.

### 13.3. Gatekeeper: audit status

Ví dụ đọc constraint:

```bash
kubectl get k8sdenyprivileged
kubectl describe k8sdenyprivileged lab-deny-privileged
```

Gatekeeper có thể điền `status.violations` và số vi phạm của constraint theo version/audit configuration. Violation audit có thể cập nhật chậm và chỉ phản ánh phạm vi resources được audit, không thay bằng chứng webhook deny CREATE/UPDATE. Trong cluster có giới hạn audit cache/sync, absence of violations **không bảo đảm không có vi phạm**.

### 13.4. Evidence của một request bị từ chối

Một test **PASS** cần:

1. Chính xác manifest `Pod` không phù hợp.
2. API request type/operation và namespace.
3. Policy/Constraint đang enforce, selector match đúng.
4. Lỗi API cho biết engine/policy/rule liên quan và lý do.
5. Nếu cùng lúc PSA Restricted cũng deny, phân biệt **PSA denial** với Kyverno/Gatekeeper denial.
6. Admission/audit log theo quyền được cấp, có timestamp và review ID.
7. Không có Pod vi phạm được tạo ra sau negative test.

Nếu có nhiều engines hoạt động đồng thời, API có thể dừng ở một denial trước khi engine khác chạy; **không thể suy “policy X đã chặn” chỉ vì request thất bại**.

## 14. Ngoại lệ: phải ít quyền và có ngày hết hạn

### 14.1. Những trường cần ghi

Mỗi exception nên có:

- Tên policy/rule/Constraint mà ngoại lệ áp dụng.
- Workload identity: namespace, ServiceAccount, resource name/kind và labels liên quan.
- Cụ thể field/path/action được miễn, không miễn toàn namespace nếu chỉ một Pod cần.
- Lý do nghiệp vụ, risk owner, reviewer, ngày duyệt, thời hạn hết hạn.
- Compensating controls (node isolation, seccomp/capabilities, egress restrictions, monitoring).
- Evidence kiểm runtime và kế hoạch gỡ exception.
- Cơ chế tự động phát hiện expired exception và thay đổi phạm vi trái phép.

### 14.2. Mẫu hồ sơ ngoại lệ (không phải Kubernetes API)

```yaml
# HỒ SƠ QUẢN TRỊ — không thể kubectl apply như policy engine.
exception:
  id: EXC-OBSERVABILITY-012
  engine: gatekeeper
  policy: lab-deny-privileged
  resource:
    kind: Pod
    namespace: system-observability
    serviceAccount: agent-reader
    nameSelector: node-telemetry
  need: "Temporary node-level collector compatibility"
  allowedBehavior: "read selected host log files only"
  prohibitedBehavior: "container runtime socket access"
  riskOwner: security-reviewer
  requestedBy: platform-telemetry
  approvedAt: "2026-12-14"
  expiresAt: "2027-01-14"
  evidenceRequired:
    - explicit-permission-review
    - node-level-runtime-validation
    - exception-expiry-check
```

Đây là mẫu record, không tự thêm exemption vào Kyverno/Gatekeeper. Một exception chính thức phải dùng **cơ chế engine đang hỗ trợ** và check đủ match/namespace/API semantics. Không sửa webhook namespaceSelector để bỏ cả namespace production khỏi mọi policy chỉ để một collector hoạt động.

### 14.3. Vì sao “audit-only exception” nguy hiểm?

Một số đội xử lý false positives bằng cách chuyển toàn bộ policy từ Enforce sang Audit. Điều này khiến Pod khác cũng được phép tạo với cùng rủi ro. Phương án tốt hơn là:

1. Xác minh finding có thật, phân biệt control policy và bug rule.
2. Sửa rule nếu false-positive có logic tổng quát.
3. Nếu workload hợp lệ cần đặc quyền, tạo exception **đúng identity/path** và có expiry.
4. Cung cấp compensating controls và log cảnh báo.
5. Thử negative test trên workload khác để chứng minh rule **vẫn deny**.

## 15. Admission webhook: tính sẵn sàng và fail-open/fail-closed

### 15.1. failurePolicy và phạm vi ảnh hưởng

Webhook admission có cấu hình như `failurePolicy` (ví dụ `Fail` hay `Ignore`) và `timeoutSeconds`, nhưng có thể do chart/engine/controller quản lý. **Không tự sửa thủ công webhook được vendor/Helm quản lý** mà không biết lifecycle, vì controller có thể ghi đè và làm drift.

| Cấu hình/kịch bản | Ưu điểm | Rủi ro |
|---|---|---|
| `failurePolicy: Fail` | Nếu webhook không xử lý được, API request trong scope có thể bị chặn thay vì đi qua | Webhook down gây gián đoạn tạo/cập nhật workload |
| `failurePolicy: Ignore` | Giảm gián đoạn khi webhook không có sẵn | Admission có thể cho qua policy chưa được đánh giá |
| Timeout quá dài | Cho engine thêm thời gian | Tăng latency, API request block lâu |
| Timeout quá ngắn | Phản hồi nhanh | False timeout/dropped requests |
| Broad namespaceSelector | Dễ phủ nhiều workload | Lỡ match system-critical workloads và lockout |
| Broad exclusions | Dễ tránh lockout | Mở đường bypass cho namespace nhạy cảm |

**Fail-open hay fail-closed phải dựa trên risk appetite và loại policy**. Với quy tắc critical như runtime socket, lỗi webhook cho qua có thể tạo rủi ro cao; với system recovery, webhook fail-closed có thể khóa một đường cứu hộ. Cần thiết kế **break-glass theo quy trình, RBAC và audit**, chứ không tắt webhook không kiểm soát.

### 15.2. Health và SLO cho policy engine

- Replicas/HA, PodDisruptionBudget theo nền tảng và cách chart triển khai.
- TLS certificates, CA bundle, webhook service endpoints, DNS/network policy.
- Controller/service resource requests/limits, admission latency, webhook timeouts/errors.
- Engine status, cache/sync/audit lag, policy loading errors và CRD health.
- Upgrade compatibility với Kubernetes API versions, OPA/Rego syntax, Kyverno policy CRDs.
- Phân quyền người thay policy/webhook và GitOps drift alerts.
- Test khôi phục khi engine down **trên cluster lab**, không chủ động làm outage admission production.

### 15.3. Khi Pod không được tạo: cần xem đâu?

1. `kubectl describe deployment/replicaset/job` và Kubernetes Events.
2. Thông báo Forbidden/Denied theo webhook hoặc PSA.
3. Policy/Constraint match scope, image references và field gây fail.
4. Controller admission vs Pod admission: controller được tạo nhưng Pod con bị deny?
5. Engine logs/metrics và admission audit (đã redact).
6. Exception scope/expiry và rules được deploy gần đây.
7. Nếu webhook không phản hồi: ưu tiên health/config và runbook break-glass thay vì xóa policy bừa bãi.

## 16. Tình huống cần tránh: chính sách đúng nhưng target sai

### 16.1. Target quá rộng

Một `ClusterPolicy` hoặc Gatekeeper Constraint mà không giới hạn namespace/kind có thể chặn:

- Core system Pods/DaemonSets cần host networking/volumes.
- Observability agents đang dùng PodSpec legacy.
- Node bootstrap/upgrade recovery workloads.
- Hệ thống DNS/CNI/CSI nếu image policy không tính registry mirrors.
- Các jobs bảo trì đang dùng user/rootfs behavior khác.

Trước Enforce toàn cluster, phải phân nhóm workload theo trust zone và **có exceptions nhỏ** cho system agents cần thiết; không bỏ bảo vệ toàn namespace system nếu chỉ một DaemonSet cần đặc quyền.

### 16.2. Target quá hẹp

Một rule kiểm `Pod.spec.containers[0].securityContext.privileged` có thể bỏ qua:

- Init containers quyền cao.
- Sidecar ở `containers[1:]`.
- Restartable sidecar trong `initContainers`.
- Ephemeral debug container/subresource.
- CronJob/DaemonSet template được API chấp thuận rồi Pod con bị deny muộn.
- Custom operator CRDs tạo Pod mà người review không biết.

Do đó phải **enumerate mọi loại container, mọi controller**, và làm explicit scope tests. Một test pass trên Deployment đơn giản không đủ cho một cluster dùng nhiều operators.

### 16.3. Target đúng nhưng logic sai

- JMESPath/JSONPath defaulting làm `false` biến thành `unset`.
- Rego thiếu field optional khiến rule không bao phủ hoặc sinh false-negative.
- Kiểm registry bằng prefix không chặt.
- Match annotation/label mà người dùng có quyền sửa dễ dàng.
- Dựa vào `input.parameters` nhưng CRD schema không bắt buộc trường.
- Dựa vào namespace data sync nhưng cache chưa có/stale.
- Chỉ bật background report rồi ghi “đã enforce”.

**Cách phòng:** test table có negative cases, validate schema, test policy against rendered Pod templates, quan sát admission request thực và runtime post-deploy.

## 17. Thực hành A — Kiểm tra Kyverno bằng hai Pod manifest offline

**Mục tiêu:** kiểm rằng quy tắc `lab-require-readonly-rootfs` phát hiện Pod không có rootfs RO và chấp nhận Pod hợp lệ, **không tạo Pod nào trong Kubernetes**.

**Điều kiện:** máy lab đã cài Kyverno CLI có version tương thích với policy API được chọn; **không phải** công cụ `kubectl kyverno` hoặc controller Kyverno trên server. Đây là bài test nội dung policy/manifest trên máy local. Không dùng token production hoặc đánh giá image/vulnerability bằng cách kéo image lạ.

### 17.1. Pod hợp lệ

Lưu thành `pod-good.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: good-rofs
  namespace: policy-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo LAB_OK"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 8Mi
        limits:
          cpu: 50m
          memory: 32Mi
```

Image/namespace chỉ là vật liệu lab. Với production, phải chọn image đã được scan/ký/digest pin theo chính sách. Một manifest “good” của **rule rootfs RO** không mặc nhiên đạt mọi policy khác, ví dụ registry allowlist hoặc yêu cầu Secret/IAM.

### 17.2. Pod vi phạm có hai container

Lưu thành `pod-bad.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: bad-rofs
  namespace: policy-lab
spec:
  restartPolicy: Never
  containers:
    - name: api
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo API"]
      securityContext:
        readOnlyRootFilesystem: true
    - name: helper
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo HELPER"]
      securityContext:
        readOnlyRootFilesystem: false
```

Policy `foreach` phải kiểm **cả container thứ hai** `helper`; nếu chỉ kiểm `containers[0]` thì đây là một false negative. Pod này chỉ dùng cho test offline hoặc server-side dry-run; không triển khai thật.

### 17.3. Test Kyverno CLI có kiểm soát

Giả sử đã lưu `require-rofs.yaml` từ mục 6:

```bash
kyverno version

# Chỉ xử lý manifest ở máy local; không tạo resource Kubernetes.
kyverno apply require-rofs.yaml --resource pod-good.yaml
kyverno apply require-rofs.yaml --resource pod-bad.yaml
```

**Kỳ vọng:**

| Resource | Rule | Kết quả logic |
|---|---|---|
| `good-rofs` | `check-regular-containers` | PASS |
| `bad-rofs` | `check-regular-containers` | FAIL do `helper` có RO=false |
| Pod có init container thiếu RO | `check-init-containers` | FAIL |
| Pod không có init container | `check-init-containers` | Không phát hiện vi phạm |
| Pod ở namespace khác `policy-lab` | Hai rules trên | Không được match |

Output/exit code của CLI và định dạng PolicyReport có thể khác theo version; CI phải dùng **test harness kiểm kết quả cụ thể** (ví dụ Kyverno CLI test manifest theo version), không chỉ dựa vào “lệnh in ra chữ PASS đâu đó”.

### 17.4. Bổ sung bộ negative cases

1. Container thiếu hẳn `securityContext`.
2. Container có `readOnlyRootFilesystem: false`.
3. Init container có RO=false, regular container RO=true.
4. Pod có sidecar thứ hai thiếu RO.
5. Container không có initContainers list.
6. Pod không thuộc namespace match.
7. Pod labels bị đổi/namespace policy exclude.
8. Pod được thêm ephemeral debug container (phải kiểm subresource/version riêng).

**Tiêu chí PASS:** test có cả trường hợp **bị chặn** và **được phép**; không coi tất cả FAIL là kết quả an toàn nếu policy cũng chặn nhầm workload hợp lệ.

## 18. Thực hành B — Kyverno admission trên cluster lab (server-side dry-run)

**Mục tiêu:** xác nhận policy không chỉ có cú pháp đúng mà còn **được admission sử dụng** khi nhận Pod mới, không chạy workload nguy hiểm.

**An toàn bắt buộc:** chỉ trên **cluster kind/lab dùng riêng**, nơi Kyverno đã được cài và bạn có quyền duy trì policy; không tạo/đổi ClusterPolicy trên shared production cluster. Nếu điều kiện không đáp ứng, dừng ở bài test offline A.

### 18.1. Tạo namespace riêng

```bash
kubectl create namespace policy-lab
kubectl get namespace policy-lab --show-labels

# Kiểm Kyverno CRD/controller đã có.
kubectl get crd clusterpolicies.kyverno.io
kubectl get clusterpolicy
```

Nếu namespace `policy-lab` đã tồn tại, **không tái dùng namespace của người khác**; chọn tên lab khác và thay toàn bộ matches/manifest. Tránh thử trên namespace system, đặc biệt với policy cluster-scoped.

### 18.2. Kiểm schema và phạm vi trước khi áp policy

```bash
# Thay bằng file yêu cầu RO từ mục 6 và path lab thực.
kubectl apply --dry-run=server -f require-rofs.yaml
```

Yêu cầu khởi đầu: các rules match **chỉ namespace policy-lab**, không có exclude/mutate ngoài ý định. Một số engine/controllers có thể tự quản webhooks/CRDs; xác minh API policy được server nhận và Kyverno controller không báo lỗi.

Nếu đủ quyền trên cluster lab:

```bash
kubectl apply -f require-rofs.yaml
kubectl get clusterpolicy lab-require-readonly-rootfs -o yaml
```

Đọc `status.conditions` hoặc trạng thái ready theo schema Kyverno phiên bản được cài; có policy object không đồng nghĩa webhook đã load xong, nên đối chiếu controller metrics/logs được phép.

### 18.3. Server-side negative/positive test

```bash
# bad-rofs phải bị deny khi Kyverno Enforce và match đúng.
kubectl apply --dry-run=server -f pod-bad.yaml

# good-rofs được chấp nhận bởi policy RO nếu không có policy khác cản.
kubectl apply --dry-run=server -f pod-good.yaml

# Kiểm không có Pod mới được lưu bởi dry-run.
kubectl -n policy-lab get pods
```

**Kỳ vọng:** bản bad bị deny với thông tin liên quan Kyverno `check-regular-containers`. Bản good không bị quy tắc RO từ chối, nhưng có thể bị một admission policy khác như image signer/registry/quota ngăn. Phải phân biệt kết quả.

Nếu bản bad lại được nhận, không vội áp Pod thật để “thử thêm”: kiểm Kyverno policy readiness, webhook/namespace/operation match, `failureAction`, Kyverno CLI/schema version, admission failures và namespace exceptions.

### 18.4. Dọn lab đúng ownership

```bash
# Chỉ xóa chính sách đã tạo trong cluster lab do bạn sở hữu:
kubectl delete clusterpolicy lab-require-readonly-rootfs \
  --ignore-not-found

# Chỉ xóa namespace nếu bạn tạo mới và không chứa tài nguyên của ai khác:
# kubectl delete namespace policy-lab
```

Không dùng `kubectl delete clusterpolicy --all` hoặc xóa Kyverno CRDs/controller. Nếu namespace chứa workload người khác, dừng cleanup và liên hệ owner.

## 19. Thực hành C — Unit-test Rego của Gatekeeper bằng OPA

**Mục tiêu:** kiểm pure policy logic **offline** trước khi cấu hình một Constraint cluster-scoped. Bài lab không đụng Kubernetes API.

**Điều kiện:** OPA CLI có hỗ trợ Rego v1 syntax. Trích riêng phần code Rego từ `template-deny-privileged.yaml` mục 10 thành file `deny_privileged.rego` trong thư mục lab (nội dung bắt đầu từ `package k8sdenyprivileged`, **không gồm dấu lùi YAML**).

### 19.1. File unit test `deny_privileged_test.rego`

```rego
package k8sdenyprivileged_test

import rego.v1
import data.k8sdenyprivileged

test_good_regular_container if {
  review_input := {
    "review": {
      "object": {
        "spec": {
          "containers": [
            {"name": "app", "securityContext": {"privileged": false}}
          ]
        }
      }
    }
  }
  not k8sdenyprivileged.violation[_] with input as review_input
}

test_bad_regular_container if {
  review_input := {
    "review": {
      "object": {
        "spec": {
          "containers": [
            {"name": "app", "securityContext": {"privileged": true}}
          ]
        }
      }
    }
  }
  results := k8sdenyprivileged.violation with input as review_input
  count(results) == 1
}

test_bad_init_container if {
  review_input := {
    "review": {
      "object": {
        "spec": {
          "containers": [
            {"name": "app", "securityContext": {"privileged": false}}
          ],
          "initContainers": [
            {"name": "init", "securityContext": {"privileged": true}}
          ]
        }
      }
    }
  }
  results := k8sdenyprivileged.violation with input as review_input
  count(results) == 1
}
```

### 19.2. Chạy unit test offline

```bash
opa version
opa test deny_privileged.rego deny_privileged_test.rego -v
```

**Kỳ vọng:** ba test PASS. Nếu CLI Rego v1 syntax không được hỗ trợ, pin/upgrade CLI ở **máy lab** theo ma trận công cụ; không sửa production Gatekeeper để làm unit test. Kết quả OPA test chứng minh **logic trên input giả**, chưa chứng minh Gatekeeper admission match, Rego bundle loading, audit sync hay webhook availability.

### 19.3. Các test bổ sung cần tạo

- Init container **không** có `securityContext`.
- Regular container thứ hai privileged.
- Ephemeral container privileged (để kiểm logic trên input, không phải API subresource behavior).
- PodSpec không có init/ephemeral containers.
- Container có string `"true"` thay boolean true (schema Kubernetes có thể từ chối trước Rego).
- Tài nguyên không phải Pod được Constraint match sai (test ở tầng Gatekeeper matching).
- Gatekeeper audit input thiếu `operation` và các metadata khác.
- Policy có parameters không tồn tại hoặc sai kiểu (nếu sử dụng schema tùy biến).

## 20. Thực hành D — Gatekeeper Constraint trên cluster lab

**Mục tiêu:** kiểm đường **ConstraintTemplate → CRD → Constraint → admission**. Chỉ server-side dry-run với Pod privileged; không chạy Pod nguy hiểm.

**An toàn:** chỉ trên cluster lab riêng đã có Gatekeeper version hỗ trợ Rego v1 như mẫu; không apply ConstraintTemplate trên shared cluster. Hạn chế namespace của Constraint đúng `policy-lab`; nếu đã có namespace/constraint cùng tên, đổi tên riêng thay vì xóa của người khác.

### 20.1. Cài policy vào cluster lab có kiểm soát

```bash
kubectl create namespace policy-lab

kubectl apply --dry-run=server -f template-deny-privileged.yaml
kubectl apply -f template-deny-privileged.yaml

kubectl get constrainttemplates k8sdenyprivileged -o yaml
kubectl get crd k8sdenyprivileged.constraints.gatekeeper.sh
```

Nếu CRD chưa có ngay, kiểm status của ConstraintTemplate và Gatekeeper controller errors; việc đăng ký CRD có thể bất đồng bộ. Không dùng thao tác `sleep/loop` dài trên production; trong lab dùng runbook/công cụ CI có timeout thích hợp.

Sau khi template/CRD ready:

```bash
kubectl apply --dry-run=server -f constraint-lab.yaml
kubectl apply -f constraint-lab.yaml

kubectl get k8sdenyprivileged lab-deny-privileged -o yaml
```

Trong nhiều phiên bản Gatekeeper, Constraint dùng `constraints.gatekeeper.sh/v1beta1`; phải xác minh CRD serve API version phù hợp trước khi apply.

### 20.2. Pod vi phạm để thử (chỉ dry-run)

Lưu thành `pod-privileged-bad.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: privileged-bad
  namespace: policy-lab
spec:
  containers:
    - name: api
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
```

Lưu thành `pod-privileged-good.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: privileged-good
  namespace: policy-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo OK"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 8Mi
        limits:
          cpu: 50m
          memory: 32Mi
```

Thử nghiệm:

```bash
kubectl apply --dry-run=server -f pod-privileged-bad.yaml
kubectl apply --dry-run=server -f pod-privileged-good.yaml

kubectl -n policy-lab get pods
kubectl get k8sdenyprivileged lab-deny-privileged -o yaml
```

**Kỳ vọng:** bad bị deny nếu Gatekeeper rule load, Constraint match và `enforcementAction: deny` có hiệu lực; good không bị rule đó từ chối. Tuy nhiên **PSA Baseline/Restricted cũng cấm privileged**. Nếu API báo deny từ PSA, điều đó **không chứng minh Gatekeeper đã enforce**. Cần xem rõ nguồn denial, Gatekeeper constraint status/log/audit và unit test offline của mục 19; không nới namespace PSA production để cô lập nguyên nhân.

### 20.3. Dọn đúng tài nguyên của bài lab

```bash
# Chỉ xóa các object Gatekeeper do bạn tạo trong cluster LAB:
kubectl delete k8sdenyprivileged lab-deny-privileged \
  --ignore-not-found
kubectl delete constrainttemplate k8sdenyprivileged \
  --ignore-not-found

# Chỉ xóa namespace đã tạo riêng, không chứa tài nguyên người khác:
# kubectl delete namespace policy-lab
```

Không dùng `kubectl delete constrainttemplates --all` hoặc `kubectl delete crd ...` theo phản xạ; Gatekeeper quản lifecycle CRD và chúng có thể được các Constraint khác dùng.

## 21. Thực hành E — Kiểm policy trên Pod template và controller

**Mục tiêu:** kiểm trường hợp **controller được API nhận nhưng Pod con bị deny**, tránh “đã áp Deployment rồi nên hệ thống an toàn”.

### 21.1. Chỉ đọc các Pod template hiện hữu

```bash
kubectl get deploy,statefulset,daemonset,job,cronjob,pod -A -o json |
jq -r '
  .items[] as $o
  | (if $o.kind == "CronJob" then
       $o.spec.jobTemplate.spec.template.spec
     elif $o.kind == "Pod" then
       $o.spec
     else
       $o.spec.template.spec
     end) as $s
  | (
      ($s.containers // [])
      + ($s.initContainers // [])
      + ($s.ephemeralContainers // [])
    )[] as $c
  | [
      ($o.metadata.namespace // "default"),
      $o.kind,
      $o.metadata.name,
      $c.name,
      ($c.securityContext.privileged // false | tostring),
      (if ($c.securityContext // {}) | has("readOnlyRootFilesystem")
       then ($c.securityContext.readOnlyRootFilesystem | tostring)
       else "unset" end)
    ] | @tsv
'
```

Lệnh chỉ đọc. Trường `privileged // false` gộp missing và false để inventory nhanh; nếu cần phân biệt explicit false/unset, dùng `has("privileged")` tương tự cột RO. Một controller không nhất thiết phản ánh PodSpec sau mutating admission, nên kiểm **Pod thực tế** riêng.

### 21.2. Controller dry-run trên cluster lab

```bash
# Chỉ dùng file deployment-lab.yaml đã được tạo trong lab.
kubectl apply --dry-run=server -f deployment-lab.yaml
```

Kết quả PASS có thể chỉ xác minh **Deployment object**, không chứng minh mọi Pod tương lai qua admission. Để test chính sách Pod, trích PodSpec đã render thành Pod riêng trong CI/lab rồi dùng server dry-run; hoặc quan sát controller thật **trên cluster lab** tạo Pod và xem Events/ReplicaSet failures.

### 21.3. Dấu hiệu cần hành động

- Deployment tạo thành công, `replicas available=0` và Events báo Pod bị admission deny.
- CronJob được lưu nhưng các Job/Pod theo lịch không tạo thành công.
- Kyverno rule được auto-gen cho controller A nhưng không cho custom operator B.
- Gatekeeper Constraint match `Pod` nhưng không match `Deployment`.
- Ephemeral debug containers không theo policy kỳ vọng.
- Một sidecar injected qua mutating webhook sau render bị thiếu securityContext.
- Admission exclusion làm các namespace hoặc ServiceAccount vượt ngoài scope.

**PASS:** có testcase cho **Pod, init/sidecar, CronJob, ít nhất một controller và debug-subresource policy** nếu môi trường hỗ trợ; kiểm từ chối đúng lớp, không chỉ nhìn `kubectl apply` exit code.

## 22. CI/CD Policy-as-Code: từ pull request đến runtime

### 22.1. Chuỗi đề xuất

```mermaid
flowchart TD
    PR["Pull request: image, Helm/Kustomize, policies"] --> R["Render theo production-like values"]
    R --> S["Schema validation + YAML/static checks"]
    S --> I["Image scan + SBOM + signature/provenance"]
    I --> P["Offline Kyverno/Gator/OPA policy tests"]
    P --> T["Admission negative/positive tests trên cluster lab"]
    T --> G["Policy reviewer + risk owner approval"]
    G --> D["GitOps deploy canary policies/workload"]
    D --> V["Readback Pod, imageID, CNI/CSI, runtime flags"]
    V --> O["Monitoring, audit, exceptions/expiry"]
```

**CI không tự suy được rủi ro:** phải biết context của namespace, IAM, node pool, CNI/CSI, registry trust, signer identity. Có thể test nhiều phần offline, nhưng những điều như NetworkPolicy enforcement, runtime socket permission và webhook fail-closed behavior cần môi trường Kubernetes phù hợp.

### 22.2. Bộ lệnh tham khảo cho máy CI/lab

```bash
# Các lệnh là minh họa; version/policy files phải được cài và pin theo CI.
kyverno version
opa version

# Kyverno offline review:
kyverno apply require-rofs.yaml --resource pod-good.yaml
kyverno apply require-rofs.yaml --resource pod-bad.yaml

# Rego unit tests:
opa test deny_privileged.rego deny_privileged_test.rego -v

# Với Gatekeeper, có thể dùng gator verify/test suites theo version:
# gator verify ./gatekeeper-tests

# YAML schema/admission review nếu được phép kết nối cluster lab:
kubectl apply --dry-run=server -f pod-good.yaml
```

**Quan trọng:** không chạy toàn bộ lệnh trên để “lấy exit code 0 là pass”. Một negative test **phải quan sát violation**, và CLI có thể trả exit code/format khác qua versions. Dùng test suite chuẩn (Kyverno CLI test, OPA test, Gator suite) hoặc harness parse kết quả theo schema đã pin, fail CI khi expected deny **không xuất hiện**.

### 22.3. Ma trận artifact CI

| Giai đoạn | Đầu ra/bằng chứng | Owner |
|---|---|---|
| Render | Rendered manifest đúng environment + Git SHA | App/Release |
| Schema | Hợp lệ Kubernetes API của cluster mục tiêu | Platform/Release |
| Scan/SBOM | Image digest, CVE list, risk approval | App/Security |
| Signing | Artifact signer/issuer/provenance evidence | Release/Security |
| Policy unit tests | Positive/negative cases version-pinned | Policy owner |
| Admission integration | Server dry-run hoặc test cluster, policy ID/violation | Platform/Security |
| Canary | Pod imageID, admission/runtimes, SLO, error budget | SRE |
| Audit | PolicyReports/Gatekeeper violations/exception expirations | Security/Platform |
| Incident readiness | Webhook outage, rollback, break-glass runbook | Platform/IR |

### 22.4. Bảo vệ chính policy repository

Policy rules có thể được thay đổi để mở quyền; do đó policy-as-code cũng là **tài sản nhạy cảm**:

- Mandatory review bởi Platform và Security cho thay đổi critical.
- Protected branches, signed commits/tags khi quy trình yêu cầu.
- GitOps controller service account chỉ có quyền cần thiết.
- Tách người đề xuất exception khỏi người phê duyệt.
- Audit thay đổi webhook config, policy CRD, namespace labels, ConstraintTemplate/Constraint.
- Gắn policy release với phiên bản engine/Kubernetes, có rollback diff.
- Không đưa signing private key hoặc cloud admin credential vào CI policy tests.

## 23. Ma trận kiểm thử để tránh chính sách “có nhưng không chặn”

| Ca kiểm tra | Engine/control | Kết quả kỳ vọng | Bằng chứng cần có |
|---|---|---|---|
| Pod RO=true, không privileged, trong scope | Kyverno RO | ALLOW | Rule không báo vi phạm |
| Container thứ hai RO=false | Kyverno foreach | DENY | Nêu đúng tên container vi phạm |
| Init container thiếu RO | Kyverno init rule | DENY | Không bỏ qua init |
| Pod không có init containers | Kyverno init rule | Không phát sinh vi phạm init | Xử lý trường optional |
| Pod privileged=true | Gatekeeper | DENY | Constraint match, nguồn từ chối |
| Sidecar hoặc init privileged=true | Gatekeeper | DENY | Rego kiểm mọi phần tử |
| Pod mount host runtime socket | HostPath/PSA policy | DENY nếu scope có rule | Không coi readOnly socket là an toàn |
| Pod ở namespace ngoài match | Engine | Không bị rule lab tác động | Không chặn nhầm production/system |
| Pod dùng image chưa ký nhưng thuộc allowed registry | Signature policy riêng | DENY nếu bắt buộc provenance | Không nhầm allowlist với signing |
| CronJob chứa template sai | CI/controller policy | BLOCK trước release | Pod-only rule có thể deny muộn |
| Ephemeral debug container quá quyền | RBAC/subresource admission | DENY theo policy phù hợp | Kiểm đường API thực, không suy từ Pod CREATE |
| Exemption đúng một workload | Exception policy | ALLOW workload đã duyệt | Kiểm expiry/identity |
| Một Pod khác lợi dụng exemption | Exception policy | DENY | Exemption không rộng theo namespace |
| Webhook unavailable và fail-open | Platform SLO | Phát hiện gap, xử lý theo runbook | Không gắn nhãn security PASS |
| Audit mode có violation | Audit | Ghi nhận, **không tự deny** | Phân biệt mode với Enforce |

**False positive:** policy vô tình chặn DaemonSet hệ thống hợp lệ vì không nhận biết nhu cầu quyền đặc biệt đã được phê duyệt. Phải đánh giá lại scope/exception, không xóa toàn bộ policy.

**False negative:** rule chỉ kiểm `containers[0]` hoặc chỉ match Pod trong khi CronJob template chưa được CI kiểm. Controller có thể được API nhận rồi Pod con bị deny; cần kiểm **cả controller template và Pod creation**.

**False attribution:** một Pod privileged bị Kubernetes PSA Restricted từ chối; người kiểm thử kết luận Gatekeeper đã deny. Để xác nhận nguồn, cần đọc lỗi API, policy/Constraint state, Gatekeeper/Kyverno logs và admission audit. Không hạ PSA production chỉ để làm rõ attribution trong bài lab.

## 24. Quy trình triển khai policy có kiểm soát

### 24.1. Từ audit tới enforce

1. **Inventory:** Kubernetes/API/engine version, policy CRDs, namespace labels, webhooks và tất cả loại workload.
2. **Thiết kế rule:** mô tả threat model, scope, operation, missing-field behavior, owner và exception.
3. **Offline test:** kiểm good/bad manifests, nhiều containers và optional fields.
4. **Audit/staging:** rà resources đã có, sửa false positives và nợ kỹ thuật.
5. **Canary enforce:** thử trên một namespace/cluster lab hoặc nhóm canary có owner.
6. **Production enforce:** mở dần theo rủi ro, quan sát webhook latency, deny rate, ReplicaSet/Job errors và exceptions.
7. **Post-deploy:** so rendered manifest, Pod thực, imageID, UID/GID, mount/egress và runtime events.
8. **Review định kỳ:** test lại sau engine/Kubernetes upgrade, signer rotation và thay đổi namespace.

### 24.2. Không rollback bằng cách xóa toàn bộ nền tảng

**Không nên** xóa `ValidatingWebhookConfiguration`, toàn bộ `ClusterPolicy`/`ConstraintTemplate`, hoặc đổi tất cả policies sang Audit khi có một Pod lỗi. Việc đó tạo khoảng hở cho các workloads khác.

**Nên** phân biệt Pod thực sự vi phạm với webhook timeout, sửa manifest/policy rule bị lỗi, dùng ngoại lệ **hẹp và có hạn** nếu được phê duyệt, ghi thời điểm giảm hiệu lực và kiểm resources đã được tạo trong khoảng đó. Nếu cần break-glass, dùng runbook chính thức có người duyệt, quyền giới hạn và audit.

### 24.3. Bảng triage sự cố

| Tín hiệu | Nguồn kiểm tra | Không nên suy |
|---|---|---|
| `failed calling webhook` | Service/endpoints/TLS/timeout/controller health | Chắc chắn lỗi của ứng dụng |
| `denied by policy` | Policy ID, rule, namespace, field và operation | Kubelet/CRI bị hỏng |
| `Forbidden` khi tạo Pod | RBAC rồi admission response | Mọi Forbidden là do Gatekeeper |
| Deployment có 0 replicas | ReplicaSet events, Pod create failure | Deployment API đã nhận nghĩa Pod OK |
| Audit violations tăng | New policies, resource drift, audit lag | Pod hiện có đã tự bị xóa |
| System DaemonSet upgrade bị chặn | Scope và exception của policy mới | Phải tắt hết các admission controls |
| Fail-open xuất hiện | Webhook failurePolicy và outage timeline | Không có cảnh báo nghĩa không có bypass |

## 25. Diễn tập sự cố — Ngoại lệ quá rộng khiến Pod có quyền cao được admit

**Bối cảnh giả định:** Gatekeeper đang có Constraint cấm privileged Pod, nhưng namespace `system-observability` được exempt toàn bộ để một collector legacy hoạt động. Một nhóm ứng dụng có quyền tạo Pod trong namespace này, đưa image chưa được ký và Pod `privileged: true` vào. API nhận Pod; runtime logs ghi các thao tác node bất thường, chưa đủ bằng chứng xác định đã xâm nhập host.

### 25.1. Bề mặt phải rà soát

| Lớp | Finding | Chủ sở hữu |
|---|---|---|
| Policy | Exemption quá rộng, không ràng buộc identity/expiry | Security + Platform |
| RBAC | User/CI có quyền tạo Pod trong namespace system | IAM/Platform |
| Workload identity | ServiceAccount agent bị dùng bởi workload khác | IAM/Agent owner |
| Registry | Image không có trust/provenance evidence | Release/Registry |
| Runtime | Privileged Pod có quyền cao trên node | Node SRE/IR |
| Monitoring | Thiếu thông tin CRI/audit hoặc cảnh báo chậm | SOC/Platform |

**Không kết luận “có privileged = chắc chắn host bị compromise”**; đây là rủi ro nghiêm trọng cần containment nhưng impact phải dựa trên file/process/network/IAM evidence.

### 25.2. Runbook

1. Ghi incident ID, Pod UID, node, imageID, ServiceAccount, policy/Constraint version, exception state và timestamp UTC.
2. Cô lập quyền tạo Pod mới hoặc workload nguy hiểm theo runbook; giữ logs/evidence trước thao tác phá hủy.
3. Thu Kubernetes API audit, Gatekeeper/Kyverno logs, node/runtime logs và các cloud IAM actions liên quan (redact secrets).
4. Ràng buộc ngoại lệ vào **đúng workload**, giảm RBAC/ServiceAccount quyền tạo/điều khiển Pod.
5. Sửa app manifest, bỏ privileged/hostPath/socket không cần; kiểm image signer/provenance.
6. Cân nhắc reprovision node nếu có bằng chứng truy cập host/CRI không tin cậy.
7. Chạy lại negative test: Pod khác trong namespace system **phải bị deny**, collector exception hợp lệ vẫn được phép theo scope.
8. Sau khôi phục, rà resources tạo trong thời gian policy thiếu enforcement và cập nhật owner/expiry.

## 26. Checklist triển khai Kyverno/Gatekeeper trong DevSecOps

### 26.1. Chính sách và quyền

- [ ] Threat model cụ thể; một policy rule diễn đạt được expected PASS/FAIL.
- [ ] Engine/API/CRD/Kubernetes version được pin, tài liệu tương thích rõ.
- [ ] Kyverno ClusterPolicy/Policy hoặc Gatekeeper ConstraintTemplate/Constraint được chọn đúng.
- [ ] `match/exclude`, namespace, kinds, operations và webhook scope đúng.
- [ ] Không chỉ kiểm `containers[0]`; có regular/init/sidecar và debug-subresource review.
- [ ] Controller templates gồm Deployment, StatefulSet, DaemonSet, Job và CronJob được kiểm.
- [ ] Thiếu field/null/false/empty list có semantics có chủ ý trong JMESPath/Rego.
- [ ] Không dùng prefix registry/path lỏng làm bảo đảm supply chain/host isolation.
- [ ] HostPath/runtime socket và privileged controls không được bỏ qua chỉ vì rootfs RO.
- [ ] Quyền sửa policies, webhooks, exemptions và namespace labels bị hạn chế, có audit.
- [ ] Image signing/SBOM/CVE và IAM/network/storage được kiểm độc lập với policy rule.

### 26.2. Test và bằng chứng

- [ ] Có ít nhất một Pod good được allow và một Pod bad bị deny theo **đúng engine**.
- [ ] Có tests cho second container, init container, missing securityContext, outside-scope Pod.
- [ ] Có policy test offline qua Kyverno CLI hoặc OPA/Gator theo version đã pin.
- [ ] Có server-side dry-run trên cluster lab; không chạy Pod privileged thật.
- [ ] Phân biệt PSA denial với Kyverno/Gatekeeper denial.
- [ ] Kiểm policy/Constraint ready, CRD status và controller/webhook health.
- [ ] Không gộp background violation với admission deny.
- [ ] Đã test một controller/CronJob và ranh giới ephemeral debug theo khả năng.
- [ ] Có readback Pod thực, imageID, mount flags/process identity, network enforcement khi cần.
- [ ] Test results ghi policy ID, Pod/resource, expected, observed, timestamp và owner.

### 26.3. Vận hành

- [ ] Enforce triển khai từ audit → lab → canary → production có approval.
- [ ] Exception chỉ áp workload cần thiết, có owner, lý do, expiry và bù trừ.
- [ ] Webhook TLS/cert, service endpoints, timeout, failurePolicy và latency được theo dõi.
- [ ] Có break-glass/rollback được phê duyệt, không xóa toàn bộ CRDs/policies tùy tiện.
- [ ] System agents/DaemonSets và quy trình node recovery đã được kiểm.
- [ ] Có policy repo GitOps bảo vệ bằng review/branch permissions; tránh policy drift.
- [ ] Có runbook phân biệt RBAC, PSA, Kyverno/Gatekeeper, webhook unavailable và Pod runtime lỗi.
- [ ] Sau rollback/incident, audit resources đã tạo trong khoảng policy fail-open.
- [ ] Chính sách được review sau nâng cấp Kubernetes/engine và signer rotation.
- [ ] Không chuyển kết quả UNKNOWN thành PASS khi thiếu enforcement evidence.

## 27. Những hiểu lầm phổ biến

**“Cài Kyverno/Gatekeeper là cluster đã an toàn.”** Không. Phải có policies match đúng, enforce, test và giám sát.

**“ConstraintTemplate tự chặn Pod.”** Không. Gatekeeper cần Constraint áp dụng rule cho đúng resource/scope.

**“OPA và Gatekeeper là cùng một công cụ.”** Không. OPA là Rego policy engine; Gatekeeper tích hợp Kubernetes admission/audit.

**“Policy YAML hợp lệ là đã chạy được ở mọi phiên bản.”** Không. API, CRD và Rego syntax/failureAction thay đổi theo version.

**“Kyverno background true khiến Pod vi phạm bị xóa.”** Không. Background scan/report không tự đình chỉ Pod đang chạy.

**“Gatekeeper audit violation có nghĩa API đã deny.”** Không. Audit và admission enforcement khác nhau.

**“Một policy chỉ match Pod tự chặn luôn Deployment/CronJob được tạo.”** Không mặc định. Pod con có thể bị deny muộn; cần kiểm controller template.

**“Pod test bị deny tức Gatekeeper đã chặn.”** Chưa chắc; PSA hoặc engine khác có thể từ chối trước.

**“Rootfs RO đồng nghĩa mọi mount RO.”** Không. Volume mount có quyền riêng, hostPath/socket vẫn cần policy riêng.

**“Runtime socket gắn readOnly chỉ cho đọc API.”** Sai. Unix socket có thể chấp nhận request mutating.

**“Registry allowlist tương đương signature verification.”** Sai. Registry hợp lệ vẫn có thể chứa artifact không tin cậy.

**“Audit/dryrun/warn là enforcement.”** Không; kết quả ghi nhận khác API deny.

**“Không có violation chứng minh không có lỗ hổng.”** Có thể rule không match, webhook fail-open hoặc audit chưa quét xong.

**“Một ngoại lệ cho cả namespace system luôn hợp lý.”** Không, vì Pod khác có thể lợi dụng.

**“Chạy OPA unit test PASS tức Gatekeeper webhook đã enforce.”** Không. Còn Constraint match, webhook, admission và runtime.

**“Webhook fail-open luôn là tốt vì không gây gián đoạn.”** Nó có thể tạo khoảng hở bảo mật; cần threat model và risk owner.

## 28. Câu hỏi ôn tập và đáp án

1. Admission policy khác image scanning ở điểm nào?
2. Kyverno policy và Gatekeeper ConstraintTemplate/Constraint khác nhau ra sao?
3. Vì sao một ConstraintTemplate không đủ để deny?
4. `enforcementAction: dryrun` khác deny thế nào?
5. `validate.failureAction: Enforce` trong ví dụ Kyverno có mục đích gì?
6. Vì sao phải kiểm Kyverno/Gatekeeper version trước khi copy YAML/Rego?
7. `foreach` có lợi gì so với kiểm `containers[0]`?
8. Nếu thiếu `privileged`, Rego rule trong bài tạo violation không?
9. `import rego.v1` cần cấu trúc violation nào?
10. Registry allowlist có bảo đảm image được ký không?
11. Gatekeeper tự đồng bộ tất cả Kubernetes object/Secret vào Rego không?
12. Match `Pod` có tự deny CREATE Deployment không?
13. CronJob được API nhận có bảo đảm Job/Pod về sau được nhận không?
14. Vì sao PolicyReport/violation không đồng nghĩa Pod đã bị xóa?
15. PSA Restricted có thể từ chối Pod privileged trước Gatekeeper không?
16. Vì sao dùng server-side dry-run thay vì chạy Pod privileged?
17. `failurePolicy: Ignore` khi webhook down có hậu quả gì?
18. `failurePolicy: Fail` khi webhook down gây rủi ro gì?
19. Ngoại lệ cần thông tin quản trị nào?
20. Tại sao không exempt toàn namespace vì một DaemonSet?
21. Nếu unit test PASS nhưng webhook không match, Pod có thể được admit không?
22. Khi policy gây outage, có nên xóa toàn bộ CRDs không?
23. Vì sao phải review policy sau Kubernetes upgrade?
24. Điều kiện nào để coi Enforce control đạt?

**Đáp án gợi ý:**

1. Scan kiểm artifact; admission đánh giá API request trước khi lưu object.
2. Kyverno thường dùng YAML rule; Gatekeeper dùng Rego trong Template và Constraint cấu hình áp dụng.
3. Template mới định nghĩa rule type; Constraint mới quyết định scope/enforcement.
4. Dryrun ghi nhận/audit, deny từ chối request vi phạm.
5. Yêu cầu rule từ chối khi điều kiện validation không đạt.
6. Schema/API/Rego syntax và behavior thay đổi; cần pin/test.
7. Kiểm từng container, tránh bỏ sót sidecar/init.
8. Không, vì điều kiện `== true` không khớp missing field.
9. `violation contains {"msg": msg} if { ... }`.
10. Không, signature/provenance phải có kiểm riêng.
11. Không; phụ thuộc cấu hình data sync và quyền.
12. Không mặc định; controller và Pod admission là hai đường cần xét.
13. Không, Pod về sau có thể bị deny.
14. Audit không phải remediation/delete.
15. Có; cần xác định nguồn denial thực.
16. Để kiểm admission mà không lưu/chạy Pod nguy hiểm.
17. Một số request có thể qua mà chưa được policy đánh giá.
18. Có thể chặn các request hợp lệ, gây availability impact.
19. Policy, workload, owner, lý do, approval, expiry, compensating controls và audit.
20. Mở đường bypass cho workload khác.
21. Có, vì rule logic đúng nhưng không được gọi.
22. Không, dùng change/rollback hẹp có phê duyệt.
23. CRD/webhooks/PSA/version compatibility có thể thay đổi.
24. Good allow, bad deny theo đúng engine/scope, webhook healthy, runtime checks và monitoring đạt.

## 29. Tài liệu tham khảo

**Kubernetes và container hardening**

- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — Luồng admission.
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — Webhook failurePolicy/matching.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Privileged, Baseline và Restricted.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Enforce, audit và warn.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — Privileged, capabilities và rootfs.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — CEL native alternative.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Quyền sửa policy và webhook.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — CNI enforcement.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Defense in depth.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Container Security Guide.

**Kyverno**

- [Kyverno Documentation](https://kyverno.io/docs/) — Policy APIs và controllers.
- [Kyverno — Writing Policies](https://kyverno.io/docs/writing-policies/) — Match/exclude, validate và versioning.
- [Kyverno — Validate Rules](https://kyverno.io/docs/policy-types/cluster-policy/validate/) — Validate/foreach/deny logic.
- [Kyverno CLI](https://kyverno.io/docs/kyverno-cli/) — Kiểm policy offline.
- [Kyverno Policy Library](https://kyverno.io/policies/) — Mẫu tham khảo theo phiên bản.

**Gatekeeper và OPA**

- [OPA Gatekeeper Documentation](https://open-policy-agent.github.io/gatekeeper/website/docs/) — ConstraintTemplates, Constraints, audit và exclusions.
- [OPA Gatekeeper GitHub](https://github.com/open-policy-agent/gatekeeper) — Releases/compatibility.
- [Open Policy Agent — Rego](https://www.openpolicyagent.org/docs/latest/policy-language/) — Rego syntax/semantics.
- [OPA — Testing Policies](https://www.openpolicyagent.org/docs/latest/policy-testing/) — Unit tests với opa test.
- [Gatekeeper Policy Library](https://github.com/open-policy-agent/gatekeeper-library) — Mẫu policy/reusable tests.

## 30. Tổng kết và bài tập cuối bài

**Bài tập:** trên môi trường **lab được ủy quyền**, chọn **một** kiểm soát (privileged, rootfs RO hoặc hostPath), tạo policy Kyverno **hoặc** Gatekeeper với scope/owner rõ; chuẩn bị một Pod good, một Pod bad và một ca bypass/exception; unit test offline, thử `--dry-run=server`, chứng minh nguồn deny, và viết runbook webhook outage/rollback. Với controller/CronJob, kiểm thêm Pod template và tình huống Pod con được tạo muộn.

**Tiêu chí đạt:** nêu được chính xác **policy ID, rule, version, kind, namespace, API operation, mode, evidence** và giải thích vì sao hành vi allow/deny xảy ra. Ghi cả những gì policy **không** kiểm như CVE/SBOM, cloud IAM, CNI/CSI hay runtime kernel behavior.

**Ghi nhớ:** **Policy as Code chỉ hiệu quả khi được viết đúng, match đúng, enforce đúng và kiểm chứng đúng.** Kyverno hoặc OPA Gatekeeper phải được vận hành với **test âm/dương, giới hạn ngoại lệ, quan sát webhook, kiểm controller/Pod runtime, cùng kế hoạch ứng phó và rollback**, không chỉ lưu một file YAML/Rego trong Git.
