# Chặn image và cấu hình vi phạm bằng admission policy

> **Chương:** Thực hành tổng hợp  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Phạm vi:** Tích hợp bảo mật từ build và phân phối image đến Kubernetes admission. Người học xây dựng một chuỗi quyết định có thể kiểm chứng: image phải đến từ registry được phê duyệt và được tham chiếu bằng digest; chữ ký/provenance phải được xác minh bởi trust root phù hợp; Pod phải tuân thủ hardening policy; admission từ chối yêu cầu vi phạm trước khi workload được tạo; các kết quả allow/deny, ngoại lệ và khoảng trống được ghi nhận.

## Mục tiêu thực hành

Sau bài học, người học có thể:

1. Giải thích vị trí của admission trong Kubernetes API request lifecycle và phân biệt authentication/authorization, mutating admission và validating admission.
2. Phân biệt kiểm tra image reference/digest, kiểm tra chữ ký/provenance/SBOM và kiểm tra cấu hình Pod; không nhầm một điều kiện với các điều kiện còn lại.
3. Chọn policy mechanism phù hợp: Pod Security Admission, ValidatingAdmissionPolicy/CEL, Kyverno, Gatekeeper/OPA hoặc admission webhook chuyên dụng.
4. Xây policy để chặn image ngoài registry allowlist, tag mutable, digest sai định dạng, Pod privileged, quyền nâng privilege, thiếu seccomp/capability hardening, hostPath và host namespaces.
5. Tạo positive/negative tests để chứng minh policy cho phép workload hợp lệ và từ chối workload vi phạm với đúng lý do.
6. Tích hợp kiểm tra chữ ký image bằng verifier/admission engine có hỗ trợ cryptographic verification; hiểu vì sao CEL validation đơn thuần không xác minh được chữ ký OCI.
7. Thiết kế fail-open/fail-closed, rollout policy theo audit/warn/enforce, quản lý namespace scope, ngoại lệ và availability của admission.
8. Thu evidence đủ để trả lời image nào được phép, signer nào được tin, policy version nào áp dụng, request nào bị chặn và ai chịu trách nhiệm khắc phục.

**Điều kiện an toàn:** Các lab cluster chỉ dùng `kind` mới do người học tạo và sở hữu; các lệnh thay đổi chỉ chạy trong context lab đã xác minh. Image registry `.invalid` trong ví dụ là tên miền dành cho tài liệu, không thể pull và chỉ dùng để kiểm admission bằng server-side dry-run. Không tạo Pod privileged, không mount hostPath/socket, không dùng production credentials, không áp policy lên cluster production và không cấp cluster-admin cho workload. Nếu một lệnh dry-run bị từ chối vì RBAC/API/network thay vì đúng policy message, ghi FAIL/UNKNOWN, không tuyên bố policy PASS.

## 1. Admission policy đứng ở đâu trong chuỗi DevSecOps?

Admission là một giai đoạn của Kubernetes API request processing, diễn ra **sau authentication và authorization**, trước khi object được lưu bền vững trong API storage. Đây là một điểm kiểm soát quan trọng để chặn cấu hình/image vi phạm trước khi controller tạo workload.

### 1.1. Request lifecycle rút gọn

~~~mermaid
flowchart TD
  U["kubectl / GitOps / controller / user"] --> A["API authentication"]
  A --> Z["Authorization: RBAC / authorizer"]
  Z --> M["Mutating admission<br/>defaults, inject approved fields"]
  M --> V["Validating admission<br/>PSA, VAP, Kyverno, Gatekeeper, webhooks"]
  V -->|Allowed| S["API storage"]
  V -->|Denied| D["Request rejected<br/>status + audit evidence"]
  S --> C["Controllers / scheduler / kubelet"]
  C --> R["Container runtime pulls image and starts workload"]
  R --> O["Runtime monitoring / FIM / audit"]
~~~

**Authentication** trả lời principal là ai; **authorization** trả lời principal có quyền gửi request đó không; **admission** đánh giá object/request có đáp ứng policy không. Một user có RBAC create pods vẫn có thể bị admission từ chối vì PodSpec privileged. Ngược lại, admission policy đúng không cứu được một request đã vượt qua authorization nếu policy không kiểm trường quyền liên quan.

### 1.2. Mutating và validating admission

- **Mutating admission:** Có thể thêm sidecar, labels, defaults hoặc các fields đã được tổ chức phê duyệt. Mutator phải được bảo vệ, có version và audit; một mutator bị chiếm có thể làm suy giảm cấu hình trước bước validation.
- **Validating admission:** Kiểm tra object cuối cùng sau mutation và chấp nhận/từ chối. Nên xác minh các thuộc tính an ninh trên object đã được biến đổi.
- **Reinvocation/order:** Nhiều admission plugins/webhooks có thứ tự và khả năng reinvoke khác nhau. Không thiết kế hai policy phụ thuộc vào thứ tự ngẫu nhiên; test với phiên bản cluster thật.
- **Dry-run:** Server-side dry-run có thể đi qua admission và validation nhưng không lưu object. Webhook phải khai báo hỗ trợ dry-run phù hợp; side effect không an toàn không được thực hiện.

### 1.3. Admission không phải runtime monitor

Admission thường đánh giá request tạo/sửa API object. Nó không trực tiếp nhìn thấy:

- Một process đã ghi file vào writable layer hoặc PVC sau khi container chạy;
- Một Node/kernel/CRI bị thay đổi ngoài Kubernetes API;
- Một external cloud IAM policy bị sửa nếu không có request tương ứng trong cluster;
- Traffic thực tế khi CNI không enforce NetworkPolicy;
- Một signing key bị đánh cắp hoặc code độc hại nằm trong image nhưng policy chỉ kiểm registry/digest.

Vì vậy, admission cần kết hợp với CI verification, registry controls, Kubernetes API audit, runtime monitoring, host/Node inventory và incident response.

## 2. Threat model: những gì policy phải chặn

| Threat | Ví dụ request | Điều kiện chặn phù hợp | Evidence cần |
| --- | --- | --- | --- |
| Mutable image tag | `app:latest`, `app:prod` | Bắt buộc digest hoặc registry immutability policy | Request image string, release catalog |
| Registry ngoài danh sách | `attacker.invalid/evil:1` | Registry/repository allowlist | Namespace/workload owner, registry identity |
| Digest sai hoặc thiếu | `team/app@sha256:abc` | Kiểm đúng format/algorithm/length | Admission deny reason |
| Image chưa được ký | Digest hợp lệ nhưng không có signature | Signature verifier + trusted signer/issuer policy | Verify report, signer identity |
| Provenance không đạt | Image có chữ ký nhưng builder/source không approved | Attestation/provenance verification | Builder identity, source commit/materials |
| Pod privileged | `securityContext.privileged: true` | PSA Restricted hoặc validating policy | Policy version, request audit |
| Privilege escalation | `allowPrivilegeEscalation: true` | Pod/container security policy | Denied field path |
| Linux capabilities quá rộng | Không drop ALL, thêm capability không được duyệt | SecurityContext validation | Allowed capabilities |
| Host escape surface | `hostPath`, `hostPID`, `hostNetwork`, runtime socket | Admission deny hoặc exception hẹp | Mount path, namespace flags, owner |
| Workload token dư thừa | ServiceAccount token tự động mount dù không cần | Require explicit `automountServiceAccountToken: false` | SA/RBAC review |
| Policy bypass | Namespace không có label selector hoặc mutator bị tắt | Namespace governance, protected RBAC, policy health | Namespace audit, admission config |

### 2.1. Ba câu hỏi riêng cho image

1. **Image reference có hợp lệ theo policy không?** Ví dụ registry/repository allowlist, tag hay digest.
2. **Bytes nào được định danh?** OCI digest xác định nội dung manifest/index; với multi-platform image cần hiểu index digest và platform-specific manifest.
3. **Ai tạo và phát hành bytes đó?** Signature, signer identity, issuer, build provenance/attestation và trust roots.

Một regex chỉ kiểm tra `@sha256:` không xác minh digest đó thuộc release được duyệt. Một digest có thể định danh chính xác image độc hại. Một chữ ký tồn tại cũng không đủ nếu signer/issuer không được tin hoặc builder bị compromise.

### 2.2. Ba câu hỏi riêng cho cấu hình

- Pod có chạy non-root, seccomp, drop capabilities, no privilege escalation và root filesystem phù hợp không?
- Pod có mở host namespaces/hostPath, mount runtime socket, dùng ServiceAccount/IAM quá quyền hoặc bypass network/data boundary không?
- Những trường đã được mutation/defaulting sau khi gửi request có còn đáp ứng policy không?

Một Pod có image tốt vẫn có thể nguy hiểm nếu cấu hình mở quyền host; một Pod Restricted vẫn có thể chạy image chưa được verify nếu policy image không được triển khai.

## 3. Chọn công cụ admission đúng phạm vi

| Cơ chế | Kiểm soát phù hợp | Giới hạn/điểm cần biết |
| --- | --- | --- |
| Pod Security Admission (PSA) | PSS Privileged/Baseline/Restricted cho Pod security fields | Không verify image signature, provenance, SBOM hoặc mọi RBAC/IAM/network policy |
| ValidatingAdmissionPolicy (VAP) + CEL | Validation native theo object/request; registry prefix, digest format, Pod fields, labels | Không tự gọi registry hoặc xác minh cryptographic signature/attestation; cần Kubernetes hỗ trợ API/version |
| Kyverno | Declarative policies, validation/mutation/generation và verifyImages theo tính năng/phiên bản | Phụ thuộc controller/webhook, version, key/trust configuration và failure behavior |
| OPA Gatekeeper | ConstraintTemplate/Constraint và Rego policy | Không tự verify OCI signature nếu không có integration; quản lý CRDs/controller/webhook |
| Custom admission webhook | Logic tích hợp nội bộ/third-party verifier | Phải vận hành TLS, HA, timeout, failurePolicy, cache, supply chain và security của webhook |

**Khuyến nghị thiết kế:** Dùng PSA cho các PSS Pod controls; VAP/CEL cho những field validation đơn giản, native; dùng verifier như Kyverno `verifyImages` hoặc admission integration tương đương cho chữ ký/attestation; giữ CI kiểm tra sớm để developer nhận lỗi trước deploy. Tránh nhiều policy engines cùng kiểm một điều nhưng thông báo không thống nhất.

### 3.1. Nguyên tắc policy

- **Deny by default cho hard gates:** Không cho image ngoài trust registry hoặc Pod privileged nếu không có exception được quản trị.
- **Scope chính xác:** Namespace/workload/cluster, resource kinds, operations, subresources và profile rõ ràng.
- **Explicit over implicit:** Yêu cầu khai báo rõ các controls quan trọng thay vì dựa vào default chưa kiểm.
- **Protect the policy itself:** RBAC/approval cho ClusterPolicy, VAP, bindings, webhooks, Namespace labels và exception records.
- **Version policy:** Lưu version/revision, owner, test cases, release window và rollback.
- **Fail behavior có chủ đích:** Xác định khi verifier/webhook unavailable thì block hay allow; hard gates production nhạy cảm thường không nên âm thầm fail-open.
- **Positive và negative tests:** Chứng minh object hợp lệ được nhận, object vi phạm bị từ chối và lỗi hạ tầng không bị nhầm là policy enforcement.

## 4. Image policy: registry, digest, chữ ký và provenance

### 4.1. Allowlist registry và repository

Không nên cho phép image từ mọi registry công khai chỉ vì tên trông quen thuộc. Chính sách có thể giới hạn:

- Hostname/registry đã được quản trị;
- Repository/path theo team hoặc trust domain;
- Image được promote qua protected release pipeline;
- Digest bất biến và platform architecture phù hợp;
- Signer/issuer/build workflow cụ thể;
- SBOM/vulnerability gate và exception có hạn.

Không dùng allowlist kiểu wildcard hoặc suffix matching mơ hồ có thể cho attacker tạo hostname giả. So sánh registry/repository cần parse image reference đúng semantics OCI/Docker (hostname có port, namespace, tag, digest), tránh regex quá rộng.

### 4.2. Digest pinning

Ví dụ reference:

~~~text
registry.example.invalid/team/api:release-42
registry.example.invalid/team/api@sha256:0123... (64 ký tự hex)
~~~

Tag có thể thay đổi theo thời gian; digest là content-addressed identifier. Trong manifest production, dùng digest đã resolve và được promotion gate phê duyệt. Với image index đa kiến trúc, xác định release policy cho index digest và manifest digest theo platform. Đừng tự so hai chuỗi khác nhau rồi kết luận image bị tráo khi chưa biết runtime/registry đang báo index hay platform manifest.

### 4.3. Chữ ký và attestation

Verifier cần kiểm:

1. Digest của artifact được verify đúng với image được yêu cầu;
2. Signature hợp lệ theo cryptographic trust root;
3. Signer identity/issuer nằm trong allowlist, ví dụ workflow cụ thể;
4. Key/certificate/identity không bị revoke hoặc nghi compromise;
5. Provenance/attestation có source repo, commit, builder và materials đáp ứng policy;
6. Nếu policy yêu cầu, SBOM và vulnerability result được gắn đúng digest/release.

**VAP/CEL không tự xác minh Cosign signature** chỉ vì image string có digest. CEL validation không phải một registry client/cryptographic verifier. Cần một admission component có hỗ trợ verify image, chẳng hạn Kyverno `verifyImages` hoặc webhook được đánh giá tương đương.

### 4.4. Ví dụ Kyverno verifyImages — cấu trúc tham khảo

~~~yaml
apiVersion: kyverno.io/v1
kind: ClusterPolicy
metadata:
  name: verify-approved-training-images
spec:
  validationFailureAction: Enforce
  background: false
  webhookTimeoutSeconds: 10
  failurePolicy: Fail
  rules:
    - name: verify-image-signature
      match:
        any:
          - resources:
              kinds:
                - Pod
      verifyImages:
        - imageReferences:
            - "registry.example.invalid/team/*"
          required: true
          verifyDigest: true
          mutateDigest: true
          attestors:
            - entries:
                - keys:
                    publicKeys: |-
                      -----BEGIN PUBLIC KEY-----
                      <PUBLIC_KEY_FROM_TRUSTED_KEY_MANAGEMENT>
                      -----END PUBLIC KEY-----
~~~

Đây là **mẫu cấu trúc để đọc và review**, không thể apply nguyên xi: domain `.invalid` và public key placeholder không tồn tại. Kyverno schema/cấu hình attestor có thể thay đổi theo phiên bản; phải đối chiếu tài liệu phiên bản đang cài, test image signature thật bằng key/identity trong trust management, và kiểm cả initContainers/ephemeralContainers/registry mirrors theo policy. Không commit private signing key vào repo hay manifest.

## 5. Pod configuration policy: hardening baseline

### 5.1. Những trường nên xem xét

| Field | Baseline thường dùng cho app | Vì sao |
| --- | --- | --- |
| `runAsNonRoot` | `true` | Hạn quyền UID 0 |
| `runAsUser` | UID khác 0 khi phù hợp | Tránh chạy root trong container |
| `allowPrivilegeEscalation` | `false` | Hạn setuid/file capability escalation |
| `privileged` | `false` | Không cấp gần như quyền host |
| `capabilities.drop` | `["ALL"]`, thêm tối thiểu nếu cần | Thu hẹp Linux capabilities |
| `seccompProfile.type` | `RuntimeDefault` hoặc profile được duyệt | Hạn syscall surface |
| `readOnlyRootFilesystem` | `true` khi app hỗ trợ | Hạn ghi vào root layer |
| `hostPath` | Cấm với app thông thường | Tránh đọc/ghi host files |
| `hostNetwork/hostPID/hostIPC` | Cấm mặc định | Hạn chia sẻ namespace host |
| `automountServiceAccountToken` | `false` nếu app không cần API | Giảm lộ token |
| `hostPort` | Tránh/cấm nếu không có lý do | Tránh bind port trên Node |

Không phải mọi platform agent đều có thể tuân thủ app baseline; CNI/CSI/node security agents có thể cần ngoại lệ. Ngoại lệ phải hẹp, có owner, đường deploy riêng và được audit. Không đổi toàn bộ namespace ứng dụng sang Privileged chỉ để một DaemonSet chạy.

### 5.2. Pod Security Standards

PSA hỗ trợ PSS levels **Privileged**, **Baseline** và **Restricted**. Dùng `enforce` để từ chối Pod không đạt, `warn` để cảnh báo client và `audit` để thêm thông tin vào audit annotations theo cơ chế PSA. PSA không đồng nghĩa Kubernetes API audit backend/SIEM đã được cấu hình. Nó cũng không kiểm image signer/provenance hay workload IAM.

### 5.3. Kiểm tra container lists đầy đủ

Policy không chỉ xét `spec.containers`; phải xem cả:

- `initContainers`: có thể chạy trước app và có quyền/mount nguy hiểm;
- `ephemeralContainers`: thường dùng debug, có thể tạo qua subresource và cần được bảo vệ;
- `volumes/volumeMounts`: hostPath, PVC, projected Secrets, CSI;
- Pod-level securityContext và container-level override;
- RuntimeClass, node placement, serviceAccountName, token automount.

Nếu chỉ kiểm app container chính, một init container hoặc ephemeral debug container có thể là đường bypass.

## 6. Xây policy native bằng ValidatingAdmissionPolicy và CEL

VAP là API Kubernetes native để khai báo validation expressions bằng CEL. VAP phù hợp với các điều kiện có thể kiểm từ object/request, chẳng hạn registry prefix, digest syntax, Pod securityContext và volume type. Nó **không** tự tải image, gọi registry, xác minh signature hoặc kiểm SBOM.

### 6.1. Yêu cầu phiên bản và scope

- VAP API `admissionregistration.k8s.io/v1` stable từ Kubernetes 1.30; cluster cũ hơn có thể không có API này hoặc cần feature gates/phiên bản phù hợp.
- Policy và Binding là cluster-scoped resources; policy có thể được bind theo namespace selector.
- Kiểm `pods` và subresource `pods/ephemeralcontainers` nếu muốn bảo vệ cả request thêm ephemeral container.
- Test đúng CREATE/UPDATE, namespace selector, resource scope và các admission policies khác đang chạy.
- Một namespace không có label selector có thể không chịu policy này. Vì vậy việc tạo namespace, gán/xóa label và quản lý binding phải được bảo vệ bằng RBAC/policy riêng.

### 6.2. Ví dụ VAP strict baseline

Policy minh họa dưới đây yêu cầu:

- Image đến từ `registry.example.invalid` và được pin bằng SHA-256 digest;
- Tất cả regular/init/ephemeral containers có privileged=false, allowPrivilegeEscalation=false, readOnlyRootFilesystem=true và drop ALL capabilities;
- Pod-level runAsNonRoot=true và seccomp RuntimeDefault; container không được override về cấu hình yếu hơn;
- Không dùng hostPath, hostNetwork, hostPID, hostIPC hoặc hostPort;
- ServiceAccount token automount phải tắt.

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: container-baseline
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources:
          - pods
          - pods/ephemeralcontainers
        scope: Namespaced
  validations:
    - expression: >-
        object.spec.containers.all(c,
          c.image.startsWith("registry.example.invalid/") &&
          c.image.matches("^.+@sha256:[a-f0-9]{64}$"))
        &&
        (!has(object.spec.initContainers) ||
          object.spec.initContainers.all(c,
            c.image.startsWith("registry.example.invalid/") &&
            c.image.matches("^.+@sha256:[a-f0-9]{64}$")))
        &&
        (!has(object.spec.ephemeralContainers) ||
          object.spec.ephemeralContainers.all(c,
            c.image.startsWith("registry.example.invalid/") &&
            c.image.matches("^.+@sha256:[a-f0-9]{64}$")))
      message: "Every container image must use the approved registry and a full sha256 digest."
    - expression: >-
        object.spec.containers.all(c,
          has(c.securityContext) &&
          has(c.securityContext.privileged) &&
          c.securityContext.privileged == false &&
          has(c.securityContext.allowPrivilegeEscalation) &&
          c.securityContext.allowPrivilegeEscalation == false &&
          has(c.securityContext.readOnlyRootFilesystem) &&
          c.securityContext.readOnlyRootFilesystem == true &&
          has(c.securityContext.capabilities) &&
          has(c.securityContext.capabilities.drop) &&
          c.securityContext.capabilities.drop.exists(x, x == "ALL"))
        &&
        (!has(object.spec.initContainers) ||
          object.spec.initContainers.all(c,
            has(c.securityContext) &&
            has(c.securityContext.privileged) &&
            c.securityContext.privileged == false &&
            has(c.securityContext.allowPrivilegeEscalation) &&
            c.securityContext.allowPrivilegeEscalation == false &&
            has(c.securityContext.readOnlyRootFilesystem) &&
            c.securityContext.readOnlyRootFilesystem == true &&
            has(c.securityContext.capabilities) &&
            has(c.securityContext.capabilities.drop) &&
            c.securityContext.capabilities.drop.exists(x, x == "ALL")))
        &&
        (!has(object.spec.ephemeralContainers) ||
          object.spec.ephemeralContainers.all(c,
            has(c.securityContext) &&
            has(c.securityContext.privileged) &&
            c.securityContext.privileged == false &&
            has(c.securityContext.allowPrivilegeEscalation) &&
            c.securityContext.allowPrivilegeEscalation == false &&
            has(c.securityContext.readOnlyRootFilesystem) &&
            c.securityContext.readOnlyRootFilesystem == true &&
            has(c.securityContext.capabilities) &&
            has(c.securityContext.capabilities.drop) &&
            c.securityContext.capabilities.drop.exists(x, x == "ALL")))
      message: "All containers must be non-privileged, non-escalating, read-only and drop ALL capabilities."
    - expression: >-
        has(object.spec.securityContext) &&
        has(object.spec.securityContext.runAsNonRoot) &&
        object.spec.securityContext.runAsNonRoot == true &&
        has(object.spec.securityContext.seccompProfile) &&
        object.spec.securityContext.seccompProfile.type == "RuntimeDefault" &&
        (!has(object.spec.securityContext.runAsUser) ||
          object.spec.securityContext.runAsUser > 0)
      message: "Pod securityContext must set runAsNonRoot and seccomp RuntimeDefault; runAsUser must be non-zero."
    - expression: >-
        object.spec.containers.all(c,
          (!has(c.securityContext) ||
            !has(c.securityContext.runAsNonRoot) ||
            c.securityContext.runAsNonRoot == true) &&
          (!has(c.securityContext) ||
            !has(c.securityContext.runAsUser) ||
            c.securityContext.runAsUser > 0) &&
          (!has(c.securityContext) ||
            !has(c.securityContext.seccompProfile) ||
            c.securityContext.seccompProfile.type == "RuntimeDefault"))
        &&
        (!has(object.spec.initContainers) ||
          object.spec.initContainers.all(c,
            (!has(c.securityContext) ||
              !has(c.securityContext.runAsNonRoot) ||
              c.securityContext.runAsNonRoot == true) &&
            (!has(c.securityContext) ||
              !has(c.securityContext.runAsUser) ||
              c.securityContext.runAsUser > 0) &&
            (!has(c.securityContext) ||
              !has(c.securityContext.seccompProfile) ||
              c.securityContext.seccompProfile.type == "RuntimeDefault")))
        &&
        (!has(object.spec.ephemeralContainers) ||
          object.spec.ephemeralContainers.all(c,
            (!has(c.securityContext) ||
              !has(c.securityContext.runAsNonRoot) ||
              c.securityContext.runAsNonRoot == true) &&
            (!has(c.securityContext) ||
              !has(c.securityContext.runAsUser) ||
              c.securityContext.runAsUser > 0) &&
            (!has(c.securityContext) ||
              !has(c.securityContext.seccompProfile) ||
              c.securityContext.seccompProfile.type == "RuntimeDefault")))
      message: "A container must not override the Pod non-root or seccomp requirements."
    - expression: >-
        !has(object.spec.volumes) ||
        object.spec.volumes.all(v, !has(v.hostPath))
      message: "hostPath volumes are not allowed in this application profile."
    - expression: >-
        (!has(object.spec.hostNetwork) || object.spec.hostNetwork == false) &&
        (!has(object.spec.hostPID) || object.spec.hostPID == false) &&
        (!has(object.spec.hostIPC) || object.spec.hostIPC == false) &&
        (!has(object.spec.shareProcessNamespace) ||
          object.spec.shareProcessNamespace == false)
      message: "Host namespaces and shared process namespace are not allowed."
    - expression: >-
        has(object.spec.automountServiceAccountToken) &&
        object.spec.automountServiceAccountToken == false
      message: "Set automountServiceAccountToken to false unless a separately approved policy is used."
    - expression: >-
        object.spec.containers.all(c,
          !has(c.ports) ||
          c.ports.all(p, !has(p.hostPort) || p.hostPort == 0))
      message: "hostPort is not allowed in this application profile."
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: container-baseline
spec:
  policyName: container-baseline
  validationActions:
    - Deny
  matchResources:
    namespaceSelector:
      matchLabels:
        security.example.invalid/admission: enforce
~~~

**Phạm vi của ví dụ:** Đây là baseline nghiêm cho application Pods, có thể cần điều chỉnh theo phiên bản Kubernetes và nhu cầu thực tế. Một ứng dụng thật có thể cần ServiceAccount token hoặc writable volume; thay vì âm thầm nới policy, thiết kế profile riêng/exception hẹp có owner. Policy này chưa kiểm signature, provenance, vulnerability, RBAC, cloud IAM, NetworkPolicy/CNI hay Node attestation.

### 6.3. Đọc CEL expression và tránh false assumptions

- `all(c, ...)` kiểm từng container trong list. Regular containers, init containers và ephemeral containers được xét riêng.
- `has(...)` phân biệt field có mặt với field vắng. Ví dụ policy cố ý yêu cầu explicit `false` cho privileged/allowPrivilegeEscalation thay vì chỉ tin default.
- `matches(...)` dùng regular expression RE2. Prefix registry và digest format là kiểm tra cú pháp; không phải cryptographic digest verification.
- `failurePolicy: Fail` khiến evaluation error có thể fail closed. Cần kiểm cost, version compatibility và API availability; lỗi policy có thể làm ảnh hưởng các request.
- `validationActions: [Deny]` khiến validation failure từ chối request. Có thể dùng `Warn`/`Audit` trong giai đoạn đánh giá nếu cluster hỗ trợ và policy rollout plan yêu cầu.
- Namespace selector chỉ match namespace có label. Phải kiểm soát ai có quyền tạo namespace, sửa/xóa label hoặc sửa binding.

**Chú ý về CEL:** Đây là ví dụ để học và review trên một Kubernetes version cụ thể, không phải chứng nhận tương thích với mọi API release. Trước khi dùng, kiểm tra policy compile/admission trên cluster đúng phiên bản; đặc biệt với optional fields, subresources, CEL cost limits và các fields mới của PodSpec.
## 7. Policy rollout: quan sát trước, enforce sau

Một policy mới có thể chặn cả workloads hợp lệ nếu selector, defaults, initContainers, sidecars hoặc exception chưa được hiểu. Không chuyển một policy phức tạp từ zero sang Enforce trên toàn production mà không có inventory và test.

### 7.1. Các pha triển khai

| Pha | Cách vận hành | Điều kiện chuyển pha |
| --- | --- | --- |
| 0 — Design | Threat model, owner, policy scope, non-waivable controls, test cases | Có policy owner và rollback |
| 1 — Unit/CI | Test manifests với CEL/Conftest/Kyverno CLI phù hợp | Positive/negative tests pass |
| 2 — Audit/Warn | Thu findings trên workload thật, không block hoặc chỉ warn theo khả năng engine | False positives được phân loại; exception có owner |
| 3 — Enforce canary | Enforce ở namespace/canary group, theo dõi deny/latency/API errors | Không có blocker ngoài dự kiến; rollback tested |
| 4 — Enforce rộng | Mở rộng theo nhóm workload/profile | Coverage, support, incident response đủ |
| 5 — Continuous review | Version, regression, CVE, namespace labels, exception expiry | Owner định kỳ xác nhận policy vẫn phù hợp |

PSA hỗ trợ label modes enforce/warn/audit; VAP dùng Binding validationActions phù hợp; Kyverno/Gatekeeper có mode và semantics riêng theo version. Không giả định các mode của engine này ánh xạ một-một sang engine khác.

### 7.2. Fail-open hay fail-closed?

- **Fail-closed** phù hợp với hard gates như cấm privileged Pod, bắt buộc signer đã xác minh cho workload nhạy cảm hoặc từ chối registry không tin cậy. Nếu policy engine không đánh giá được, request bị chặn.
- **Fail-open** có thể được cân nhắc cho kiểm soát không critical khi outage của webhook gây rủi ro availability lớn hơn, nhưng phải có compensating controls và giới hạn scope.
- **Timeout/availability:** Webhook hoặc verifier cần HA, TLS, resource limits, timeout hợp lý, cache được bảo vệ và quan sát health. Một verifier gọi registry bên ngoài cho mỗi request có thể tạo dependency/latency.
- **Emergency path:** Break-glass phải ngắn hạn, audit, owner và post-review; không tắt tất cả admission hoặc bỏ chữ ký toàn cluster chỉ vì một release bị lỗi.

Với VAP, `failurePolicy: Fail` xử lý evaluation errors theo API semantics. Với admission webhooks, `failurePolicy` và timeout nằm trong webhook configuration. Kyverno có các cấu hình policy/webhook riêng. Phải đọc tài liệu đúng phiên bản, không copy một trường sang engine khác.

### 7.3. Namespace scope là một ranh giới bảo mật

Một Binding có `namespaceSelector` chỉ áp dụng với namespace match labels. Cần bảo vệ:

1. Ai được `create` Namespace và gán label lúc tạo;
2. Ai được `patch/update` Namespace labels;
3. Ai được sửa VAP/Binding/ClusterPolicy/ConstraintTemplate/Webhook;
4. Namespace mới mặc định có policy hay có thời gian trống trước khi gán label;
5. Namespace bị đổi label trong lúc workload đang chạy được phát hiện ra sao.

Một cách thiết kế an toàn là kiểm soát Namespace creation bằng platform automation/Admission, chỉ cấp quyền tạo namespace cho platform, và có policy bảo vệ các labels điều khiển security. Không để tenant tự xóa label để né Binding.

### 7.4. Mutating webhook không được “sửa để qua” một violation

Mutation có thể tự động thêm seccomp/defaults hoặc inject approved sidecar. Nhưng nếu image ngoài registry hoặc chữ ký sai, mutator không nên đổi tên image/label để che lỗi. Validating policy phải kiểm object cuối sau mutation và phải từ chối security downgrade. Mọi mutation cần có version, owner và audit record.

## 8. Policy signature: tách kiểm cú pháp khỏi kiểm chữ ký

### 8.1. Các lớp xác minh

| Lớp | Câu hỏi | Cơ chế |
| --- | --- | --- |
| Reference syntax | Có registry/path/digest đúng dạng? | VAP/CEL, Kyverno validation, OPA |
| Registry authorization | Ai được pull/push/promote? | Registry ACL, workload identity, cloud IAM |
| Content identity | Bytes nào được yêu cầu? | OCI digest và manifest/index resolution |
| Cryptographic signature | Artifact được ký bởi trust identity nào? | Cosign/Sigstore hoặc verifier phù hợp |
| Build provenance | Source/builder/materials có đáp ứng policy? | Attestation verifier và trusted builder policy |
| Vulnerability/SBOM | Components/CVEs và policy exception? | SBOM scanner, vulnerability gate gắn digest |
| Runtime correspondence | Pod/container thực dùng image nào? | PodSpec, status imageID, runtime/Node evidence |

### 8.2. Ví dụ workflow build-to-admission

~~~mermaid
flowchart LR
  G["Reviewed Git commit"] --> B["Isolated CI builder"]
  B --> S["SBOM + vulnerability scan"]
  B --> P["Build provenance"]
  S --> I["Immutable OCI digest"]
  P --> I
  I --> R["Protected registry"]
  R --> K["Sign / attest with approved identity"]
  K --> V["Admission verifier"]
  V -->|Verified| A["Pod configuration validation"]
  V -->|Denied| X["Reject request + audit"]
  A -->|Pass| D["Create workload"]
  A -->|Fail| X
~~~

Một release pipeline nên tạo một release record gắn source commit, builder identity, image digest, signature/attestation, SBOM/scan decision và approval. Admission verifier so image reference với release trust policy; Pod validation kiểm cấu hình. Nếu một thành phần thiếu bằng chứng, xử lý theo hard gate/exception policy thay vì tự giả định pass.

### 8.3. Keyless và key-based verification

Với key-based signing, bảo vệ private key, rotation/revocation và quyền ký là trọng tâm. Với keyless signing, verifier phải kiểm issuer/certificate identity, OIDC subject/workflow claims, transparency/verification bundle theo hệ thống dùng và trust roots. Không tin “có signature” nếu identity không nằm trong allowlist.

### 8.4. Admission verifyImages cần được kiểm thử cả failure modes

- Image digest không có signature;
- Signature đúng nhưng signer/issuer không được phép;
- Signature hợp lệ cho digest A nhưng Pod yêu cầu digest B;
- Provenance có builder không approved hoặc source branch không được duyệt;
- Registry unavailable/timeout;
- Verifier controller unavailable hoặc webhook certificate hết hạn;
- InitContainer/ephemeralContainer/reference từ registry mirror;
- Exception có scope/TTL đã hết hạn.

Với mỗi trường hợp, xác định deny/warn/audit theo policy, log có chứa digest/identity nhưng không lộ credential, và ai chịu trách nhiệm điều tra.

## 9. Ngoại lệ và profile riêng cho workload cần quyền đặc biệt

Không phải tất cả container có thể dùng một Pod profile. Platform CNI/CSI/Node agents đôi khi cần host mounts/capabilities; một app có thể cần token để gọi Kubernetes API. Điều đó không cho phép một exception toàn cluster.

### 9.1. Hồ sơ ngoại lệ

~~~yaml
exception_id: ADMISSION-EXC-TRAINING-008
workload: approved-node-agent
namespace: platform-agents
owner: platform-security-team
policy: disallow-hostpath
requested_deviation:
  field: spec.volumes[].hostPath
  allowed_path: /var/log/containers
  readOnly: true
justification: collect-container-logs
compensating_controls:
  - signed-pinned-image
  - dedicated-service-account
  - platform-managed-namespace
  - node-pool-restriction
  - audit-and-runtime-monitoring
approval:
  security_reviewer: approved-reviewer
  platform_owner: approved-owner
ticket: SEC-TRAINING-008
expires_at: "2027-01-15T00:00:00Z"
~~~

Đây là record tham khảo, không phải policy exception CRD có hiệu lực. Cần kiểm đường dẫn, quyền đọc host data, khả năng truy cập token, Node placement và data sensitivity. Read-only mount vẫn có thể làm lộ dữ liệu; nó không phải biện pháp giảm mọi rủi ro.

### 9.2. Quy tắc ngoại lệ

- Một workload/namespace/field/path cụ thể; không dùng wildcard.
- Owner, security reviewer độc lập, lý do kỹ thuật và business necessity.
- TTL rõ, tự hết hạn nếu công cụ hỗ trợ; review khi image/SA/node/policy thay.
- Compensating controls có test evidence và người chịu trách nhiệm.
- Exit plan, ticket, audit và số lần exception được dùng.
- Không override non-waivable control hoặc incident containment.

### 9.3. Không tạo “policy shadow” ngoài Git

Nếu ai đó patch trực tiếp Binding/ClusterPolicy để cho release chạy, policy state đã drift. Bảo vệ admission objects bằng RBAC, GitOps protected repository, approval độc lập và audit. Giám sát policy engine/controller health và alert khi policy/binding/webhook bị xóa, đổi mode, scope hoặc failure behavior.

## 10. Evidence và thông báo deny phải hữu ích

Một denial record hữu ích nên có:

~~~json
{
  "event_type": "admission_denied",
  "cluster": "training-cluster",
  "namespace": "payments",
  "kind": "Pod",
  "name": "api",
  "request_uid": "synthetic-request-008",
  "policy": "container-baseline",
  "policy_version": "git-commit-abc123",
  "rule": "image-digest-and-security-context",
  "denied_field": "spec.containers[0].image",
  "reason": "image_not_from_approved_registry_or_not_digest_pinned",
  "principal": "system:serviceaccount:payments:release-controller",
  "time": "2026-12-14T08:00:00Z",
  "decision": "DENY"
}
~~~

Đây là schema giả lập. Kubernetes API audit, admission response, PSA audit annotations và policy engine reports có format khác nhau. Correlate theo auditID/request UID, object/namespace, principal, digest, policy version và thời gian. Không đưa raw Secret, token, kubeconfig hoặc full environment variables vào log.

### 10.1. Phân biệt policy deny với lỗi hệ thống

| Kết quả | Cách phân loại |
| --- | --- |
| Denial message đúng rule/policy | Policy đã chặn request theo dự kiến |
| RBAC 403 trước admission | Authorization failure; chưa chứng minh admission chạy |
| API unavailable/timeout | Infrastructure/availability failure; policy result UNKNOWN |
| CEL evaluation error | Policy evaluation error; xử lý theo failurePolicy |
| Webhook timeout/unavailable | Webhook failure; xử lý theo failurePolicy và incident plan |
| ImagePullBackOff sau khi Pod được tạo | Runtime pull failure, không phải admission denial |
| Pod Running | Request đã được nhận; không chứng minh image/runtime an toàn |

### 10.2. Theo dõi chính policy engine

Theo dõi webhook/controller availability, certificates, latency, timeout/error rates, rejected requests, cache freshness, policy synchronization, exception expiry và số namespace đang được cover. Một policy chỉ được coi hoạt động khi có bằng chứng positive/negative tests và coverage source healthy.

## 11. Quy trình remediation sau admission denial

1. **Đọc đúng rule và field:** Lấy deny reason, namespace, resource, principal, image reference, policy version.
2. **Xác minh change request:** Có release ticket/PR/approval không? Có phải request cũ từ controller hoặc debug process?
3. **Xác minh image:** Resolve digest, registry owner, signer/issuer, provenance, SBOM/CVE và release record.
4. **Sửa nguồn:** Cập nhật Dockerfile/build pipeline/manifest ở Git; không chỉ sửa local Pod hoặc đổi tag tùy tiện.
5. **Chạy CI tests:** Policy unit tests, image verification, vulnerability gate, manifest render và positive/negative tests.
6. **Promote artifact:** Publish digest, ký/attest theo trust policy, bảo vệ registry ACL.
7. **Deploy qua GitOps/CI:** Dùng immutable reference và policy version được duyệt.
8. **Verify live state:** PodSpec, imageID, service account, Node placement, runtime telemetry, readiness và data/network controls.
9. **Ghi nhận:** Lưu deny evidence, root cause, exception nếu có và regression test.

Nếu request bị từ chối do hard gate, không sửa policy để “cho qua” chỉ vì release deadline. Nếu policy sai, review policy code, test, approve và phát hành phiên bản mới qua đường governance.

## 12. Lab A — kind: chặn image ngoài allowlist và Pod configuration vi phạm bằng VAP

**Mục tiêu:** Dựng một cluster local có ValidatingAdmissionPolicy và Binding. Kiểm một Pod hợp lệ bằng server-side dry-run, từ chối image tag/mutable hoặc registry ngoài danh sách, từ chối Pod privileged/hostPath và chứng minh namespace selector có thể tạo khoảng trống nếu không được bảo vệ. **Không tạo Pod nguy hiểm hoặc pull image .invalid.**

**Điều kiện:** Docker/engine hỗ trợ kind, kind, kubectl, Bash/WSL và jq; Kubernetes server version từ 1.30 trở lên để dùng VAP v1. Mọi thao tác chỉ trên cluster kind riêng. Nếu version thấp hơn, dừng lab và ghi NOT_EXECUTED; không đổi context sang cluster khác.

### Bước 1. Tạo cluster và kiểm API

~~~bash
set -euo pipefail
LAB_CLUSTER="admission-integrated-lab"
CTX="kind-$LAB_CLUSTER"
LAB_DIR="$(mktemp -d /tmp/admission-lab.XXXXXX)"
cd "$LAB_DIR"

if kind get clusters | grep -Fxq "$LAB_CLUSTER"; then
  echo "STOP: this kind cluster already exists; do not overwrite" >&2
  exit 1
fi

kind create cluster --name "$LAB_CLUSTER"
kubectl --context "$CTX" get nodes -o wide

SERVER_MINOR="$(
  kubectl --context "$CTX" version -o json |
  jq -r '.serverVersion.minor' | tr -cd '0-9'
)"
if [ "$SERVER_MINOR" -lt 30 ]; then
  echo "STOP: ValidatingAdmissionPolicy v1 requires Kubernetes 1.30+" >&2
  exit 1
fi

kubectl --context "$CTX" api-resources \
  --api-group=admissionregistration.k8s.io |
  grep -i validatingadmission
~~~

Nếu API resource không có, dừng và kiểm cluster version/features. Không tiếp tục với một policy resource không được hỗ trợ.

### Bước 2. Tạo namespace có scope được bảo vệ trong lab

~~~bash
cat > namespace.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: admission-enforced
  labels:
    owner: admission-integrated-lab
    security.example.invalid/admission: enforce
YAML

kubectl --context "$CTX" apply -f namespace.yaml
kubectl --context "$CTX" get namespace admission-enforced --show-labels
~~~

Label security.example.invalid/admission là selector của Binding trong bài. Trong production, không để tenant tự xóa/sửa label này; cần policy bảo vệ Namespace, quyền tạo namespace có kiểm soát và audit.

### Bước 3. Tạo policy native cho image và cấu hình

~~~bash
cat > policy.yaml <<'YAML'
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: integrated-container-guard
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
    - expression: >-
        object.spec.containers.all(c,
          c.image.startsWith("registry.example.invalid/") &&
          c.image.matches("^.+@sha256:[a-f0-9]{64}$"))
        &&
        (!has(object.spec.initContainers) ||
          object.spec.initContainers.all(c,
            c.image.startsWith("registry.example.invalid/") &&
            c.image.matches("^.+@sha256:[a-f0-9]{64}$")))
      message: "Images must come from the approved registry and use a full sha256 digest."
    - expression: >-
        has(object.spec.securityContext) &&
        has(object.spec.securityContext.runAsNonRoot) &&
        object.spec.securityContext.runAsNonRoot == true &&
        has(object.spec.securityContext.seccompProfile) &&
        object.spec.securityContext.seccompProfile.type == "RuntimeDefault" &&
        has(object.spec.automountServiceAccountToken) &&
        object.spec.automountServiceAccountToken == false
      message: "Pod must use non-root, seccomp RuntimeDefault and disable token automount."
    - expression: >-
        object.spec.containers.all(c,
          has(c.securityContext) &&
          c.securityContext.privileged == false &&
          c.securityContext.allowPrivilegeEscalation == false &&
          c.securityContext.readOnlyRootFilesystem == true &&
          has(c.securityContext.capabilities) &&
          c.securityContext.capabilities.drop.exists(x, x == "ALL"))
        &&
        (!has(object.spec.initContainers) ||
          object.spec.initContainers.all(c,
            has(c.securityContext) &&
            c.securityContext.privileged == false &&
            c.securityContext.allowPrivilegeEscalation == false &&
            c.securityContext.readOnlyRootFilesystem == true &&
            has(c.securityContext.capabilities) &&
            c.securityContext.capabilities.drop.exists(x, x == "ALL")))
      message: "All containers must be non-privileged, non-escalating, read-only and drop ALL capabilities."
    - expression: >-
        !has(object.spec.volumes) ||
        object.spec.volumes.all(v, !has(v.hostPath))
      message: "hostPath volumes are not allowed."
    - expression: >-
        (!has(object.spec.hostNetwork) || object.spec.hostNetwork == false) &&
        (!has(object.spec.hostPID) || object.spec.hostPID == false) &&
        (!has(object.spec.hostIPC) || object.spec.hostIPC == false)
      message: "Host network, PID and IPC namespaces are not allowed."
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: integrated-container-guard
spec:
  policyName: integrated-container-guard
  validationActions:
    - Deny
  matchResources:
    namespaceSelector:
      matchLabels:
        security.example.invalid/admission: enforce
YAML

kubectl --context "$CTX" apply -f policy.yaml
kubectl --context "$CTX" get validatingadmissionpolicy integrated-container-guard
kubectl --context "$CTX" get validatingadmissionpolicybinding integrated-container-guard
~~~

Policy này chỉ là baseline lab, không thay thế PSA hoặc signature verifier. Nó kiểm image reference và một số Pod fields; không verify cryptographic signature, provenance, SBOM, RBAC/IAM, CNI enforcement hay Node integrity.

### Bước 4. Tạo Pod hợp lệ chỉ để server-side dry-run

~~~bash
cat > good.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: allowed-training-pod
  namespace: admission-enforced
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
      image: registry.example.invalid/team/app@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML

kubectl --context "$CTX" create --dry-run=server -f good.yaml
echo "PASS: compliant Pod request accepted by admission"
~~~

Image là synthetic reference với digest giả. Server-side dry-run không lưu Pod và không pull image; nó chỉ kiểm policy/admission trên request. Không được apply manifest này như một image production đã verify.

### Bước 5. Negative test: image không được phê duyệt

~~~bash
cat > bad-image.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: denied-image
  namespace: admission-enforced
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: docker.io/library/busybox:latest
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML

if output="$(kubectl --context "$CTX" create --dry-run=server \
    -f bad-image.yaml 2>&1)"; then
  echo "FAIL: unapproved image unexpectedly accepted" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -Fq \
      'approved registry and use a full sha256 digest'; then
    echo "PASS: admission rejected an unapproved mutable image reference"
  else
    echo "FAIL: denial reason was not the intended image policy" >&2
    exit 1
  fi
fi
~~~

### Bước 6. Negative test: cấu hình privileged và hostPath

~~~bash
cat > bad-security.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: denied-security
  namespace: admission-enforced
spec:
  automountServiceAccountToken: true
  hostNetwork: true
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/team/app@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: true
        readOnlyRootFilesystem: false
        capabilities:
          add: ["SYS_ADMIN"]
  volumes:
    - name: host-files
      hostPath:
        path: /var/log
        type: Directory
YAML

if output="$(kubectl --context "$CTX" create --dry-run=server \
    -f bad-security.yaml 2>&1)"; then
  echo "FAIL: insecure Pod unexpectedly accepted" >&2
  exit 1
else
  printf '%s\n' "$output"
  for expected in \
    'disable token automount' \
    'non-privileged, non-escalating' \
    'hostPath volumes are not allowed' \
    'Host network, PID and IPC'; do
    printf '%s\n' "$output" | grep -Fq "$expected" || {
      echo "FAIL: expected policy reason not found: $expected" >&2
      exit 1
    }
  done
  echo "PASS: admission rejected the Pod for the intended hardening violations"
fi
~~~

**Không chạy** kubectl apply với manifest vi phạm. Một lỗi RBAC, API timeout hoặc CEL evaluation error không phải bằng chứng policy đã từ chối đúng violation.

### Bước 7. Kiểm tra initContainer cũng bị xét

~~~bash
cat > bad-init.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: denied-init-image
  namespace: admission-enforced
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  initContainers:
    - name: setup
      image: docker.io/library/busybox:latest
      command: ["sh", "-c", "echo setup"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  containers:
    - name: app
      image: registry.example.invalid/team/app@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML

if output="$(kubectl --context "$CTX" create --dry-run=server \
    -f bad-init.yaml 2>&1)"; then
  echo "FAIL: unapproved initContainer image unexpectedly accepted" >&2
  exit 1
else
  printf '%s\n' "$output" | grep -Fq \
    'approved registry and use a full sha256 digest'
  echo "PASS: initContainer image is included in the admission decision"
fi
~~~

### Bước 8. Chứng minh namespace selector là một phần của trust boundary

Một namespace không match label có thể không được Binding áp dụng. Chỉ làm phép thử này bằng dry-run trong cluster lab; nó minh họa vì sao namespace creation/labels phải được quản trị.

~~~bash
kubectl --context "$CTX" create namespace admission-unmatched

# Tạo bản manifest có namespace đích tường minh để không phụ thuộc
# vào việc kubectl xử lý cờ -n so với metadata.namespace.
sed 's/namespace: admission-enforced/namespace: admission-unmatched/' \
  bad-security.yaml > bad-security-unmatched.yaml

# Request sai cấu hình chỉ được dry-run, không tạo Pod.
kubectl --context "$CTX" create --dry-run=server \
  -f bad-security-unmatched.yaml

# Bây giờ gán label do platform quản lý và thử lại.
kubectl --context "$CTX" label namespace admission-unmatched \
  security.example.invalid/admission=enforce

if output="$(kubectl --context "$CTX" create --dry-run=server \
    -f bad-security-unmatched.yaml 2>&1)"; then
  echo "FAIL: labeled namespace did not enforce policy" >&2
  exit 1
else
  printf '%s\n' "$output"
  printf '%s\n' "$output" | grep -Fq 'hostPath volumes are not allowed'
  echo "PASS: Binding now matches and rejects the invalid Pod"
fi
~~~

Nếu lệnh đầu không được chấp nhận vì lý do khác policy scope, ghi rõ. Trong production, không để user tự tạo namespace không có policy label hoặc xóa label để bypass.

### Bước 9. Xác nhận không có Pod vi phạm được lưu

~~~bash
kubectl --context "$CTX" -n admission-enforced get pods
kubectl --context "$CTX" -n admission-unmatched get pods
~~~

Vì các request Pod dùng server-side dry-run, không có Pod nào trong các manifest được lưu. Nếu thấy object cùng tên, dừng và điều tra; không tiếp tục cleanup rộng.

### Bước 10. Cleanup đúng cluster

~~~bash
kind delete cluster --name admission-integrated-lab

printf 'Scratch: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/namespace.yaml" "$LAB_DIR/policy.yaml" \
  "$LAB_DIR/good.yaml" "$LAB_DIR/bad-image.yaml" \
  "$LAB_DIR/bad-security.yaml" "$LAB_DIR/bad-security-unmatched.yaml" "$LAB_DIR/bad-init.yaml"
cd /tmp
rmdir "$LAB_DIR"
~~~

Không dùng kubectl delete pods --all -A, kind delete clusters hoặc docker system prune. Chỉ xóa cluster kind và scratch directory do lab tạo.

**PASS lab A:** VAP API hoạt động trên đúng version; Pod hợp lệ được dry-run chấp nhận; image tag/registry không approved bị chặn; privileged/hostPath/hostNetwork/automount vi phạm bị chặn; initContainer image được xét; namespace selector coverage được minh họa; không tạo Pod vi phạm.
## 13. Lab B — pre-admission CI gate với Conftest/Rego

**Mục tiêu:** Chạy policy-as-code trước khi manifest đến API server. Lab minh họa cùng một ý định bảo vệ image registry/digest và Pod hardening; kiểm manifest hợp lệ (pass) và manifest vi phạm (deny). CI preflight giúp developer nhận feedback sớm, nhưng admission vẫn là enforcement cuối ở cluster.

**Điều kiện:** Bash/Linux/WSL, Conftest hỗ trợ Rego v1 và scratch directory local. Không cần Kubernetes; chỉ kiểm file YAML giả lập. Nếu Conftest không cài hoặc policy parse lỗi, ghi NOT_EXECUTED/FAIL thay vì tự nhận PASS.

### Bước 1. Tạo scratch và policy

~~~bash
set -euo pipefail
command -v conftest
conftest --version
LAB_DIR="$(mktemp -d /tmp/admission-conftest.XXXXXX)"
cd "$LAB_DIR"
mkdir -p policy

cat > policy/container.rego <<'REGO'
package main

import rego.v1

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  not startswith(c.image, "registry.example.invalid/")
  msg := sprintf("image registry is not approved: %s", [c.image])
}

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  not regex.match("^.+@sha256:[a-f0-9]{64}$", c.image)
  msg := sprintf("image must be pinned by full sha256 digest: %s", [c.name])
}

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  sc := object.get(c, "securityContext", {})
  object.get(sc, "privileged", null) != false
  msg := sprintf("privileged must be explicitly false: %s", [c.name])
}

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  sc := object.get(c, "securityContext", {})
  object.get(sc, "allowPrivilegeEscalation", null) != false
  msg := sprintf("allowPrivilegeEscalation must be explicitly false: %s", [c.name])
}

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  sc := object.get(c, "securityContext", {})
  caps := object.get(sc, "capabilities", {})
  drop := object.get(caps, "drop", [])
  not ("ALL" in drop)
  msg := sprintf("capabilities must drop ALL: %s", [c.name])
}

deny contains msg if {
  input.kind == "Pod"
  some v in object.get(input.spec, "volumes", [])
  object.get(v, "hostPath", null) != null
  msg := sprintf("hostPath is not allowed: %s", [v.name])
}
REGO
~~~

Đây là policy đào tạo cho regular containers; production phải mở rộng sang initContainers/ephemeralContainers, Pod-level securityContext, host namespaces, SA/RBAC, RuntimeClass và mọi API types được phép. Nó không verify signatures/provenance/SBOM.

### Bước 2. Tạo manifest pass và fail

~~~bash
cat > good.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: ci-policy-good
spec:
  containers:
    - name: app
      image: registry.example.invalid/team/app@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
YAML

cat > bad.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: ci-policy-bad
spec:
  containers:
    - name: app
      image: docker.io/library/busybox:latest
      securityContext:
        privileged: true
        allowPrivilegeEscalation: true
  volumes:
    - name: host
      hostPath:
        path: /var/log
        type: Directory
YAML
~~~

### Bước 3. Chạy positive và negative tests

~~~bash
conftest test --policy policy good.yaml
echo "PASS: approved manifest passed CI policy"

if conftest test --policy policy bad.yaml > bad-output.txt 2>&1; then
  echo "FAIL: invalid manifest unexpectedly passed" >&2
  exit 1
else
  cat bad-output.txt
  for expected in \
    "image registry is not approved" \
    "image must be pinned by full sha256 digest" \
    "privileged must be explicitly false" \
    "allowPrivilegeEscalation must be explicitly false" \
    "capabilities must drop ALL" \
    "hostPath is not allowed"; do
    grep -Fq "$expected" bad-output.txt || {
      echo "FAIL: missing expected rule: $expected" >&2
      exit 1
    }
  done
  echo "PASS: all intended CI policy denials were reported"
fi
~~~

Nếu Conftest báo parse/import error, không coi đó là policy denial. Ghi version, error, sửa policy rồi chạy lại. Policy này dùng Rego v1; phiên bản Conftest/OPA cũ có thể không hiểu cú pháp.

### Bước 4. Phân biệt CI và admission

| Câu hỏi | CI Conftest | Kubernetes admission |
| --- | --- | --- |
| Khi nào chạy? | Trước deploy, trong pipeline | Khi API nhận request |
| Nguồn manifest | File/rendered chart từ build | Object sau API processing/mutation |
| Chặn kubectl/GitOps manual? | Không nếu request bypass CI | Có nếu policy scope bao phủ |
| Kiểm image signature? | Chỉ khi thêm verifier integration | Chỉ khi admission component hỗ trợ verify |
| Runtime file/process drift? | Không | Không |
| Evidence | CI run, commit, policy version | Admission decision, audit principal/request |

**PASS lab B:** Good manifest pass; bad manifest fail với đúng sáu reasons; người học giải thích được CI gate không thay admission hoặc runtime detection.

### Bước 5. Cleanup

~~~bash
rm -f "$LAB_DIR/good.yaml" "$LAB_DIR/bad.yaml" \
  "$LAB_DIR/bad-output.txt" "$LAB_DIR/policy/container.rego"
rmdir "$LAB_DIR/policy"
cd /tmp
rmdir "$LAB_DIR"
~~~
## 14. Lab C — ký và verify image trong test registry

**Mục tiêu:** Tạo một image tối giản trong registry test riêng, ký đúng digest bằng test key, xác minh bằng public key và hiểu điều kiện để chuyển cùng policy sang admission verifier. Lab không dùng production key hoặc production registry; nếu không có registry test do mình sở hữu, chỉ review các bước và ghi NOT_EXECUTED.

### 14.1. Preflight và giới hạn

Cần Docker, Cosign, registry client như crane (hoặc công cụ resolve digest tương đương), một registry test có quyền push/pull và thư mục scratch. Xác nhận account/registry thuộc lab; không dùng tag/repository đang phục vụ production.

~~~bash
set -euo pipefail
command -v docker
command -v cosign
command -v crane
docker context show
docker version
cosign version

LAB_DIR="$(mktemp -d /tmp/cosign-admission-lab.XXXXXX)"
cd "$LAB_DIR"

TEST_REGISTRY="<TEST_REGISTRY_HOST>"
TEST_REPOSITORY="<TEAM>/admission-lab"
TEST_IMAGE="$TEST_REGISTRY/$TEST_REPOSITORY:training-1"
~~~

Nếu registry chưa được owner cấp hoặc Docker context trỏ daemon không thuộc lab, dừng. Placeholder phải được thay bằng registry test thật do người học quản lý; không gửi credential vào file lesson/ticket.

### 14.2. Tạo một image training tối giản

~~~bash
cat > Dockerfile <<'DOCKER'
FROM busybox:1.36
LABEL org.opencontainers.image.title="admission-policy-training"
LABEL org.opencontainers.image.description="Synthetic image for signature verification practice"
USER 10001:10001
CMD ["sh", "-c", "sleep 3600"]
DOCKER

docker build -t "$TEST_IMAGE" .
docker push "$TEST_IMAGE"

TEST_DIGEST="$(crane digest "$TEST_IMAGE")"
printf 'Pushed image digest: %s\n' "$TEST_DIGEST"
case "$TEST_DIGEST" in
  sha256:????????????????????????????????????????????????????????????????)
    echo "PASS: registry returned a sha256 digest"
    ;;
  *)
    echo "FAIL: unexpected digest format" >&2
    exit 1
    ;;
esac
~~~

Đây là base tag dành cho training; trong production phải pin base image bằng digest và kiểm source/provenance. Digest format hợp lệ chỉ chứng minh chuỗi có dạng phù hợp, không xác nhận artifact được phê duyệt.

### 14.3. Tạo test signing key và ký đúng digest

~~~bash
umask 077
cosign generate-key-pair

# Key pair chỉ dùng cho bài lab. Giữ private key ở scratch có quyền hạn chế.
cosign sign --key cosign.key "$TEST_IMAGE@$TEST_DIGEST"

# Verify bằng public key và đúng digest đã push.
cosign verify --key cosign.pub "$TEST_IMAGE@$TEST_DIGEST" \
  > verification.json
jq -e 'length > 0' verification.json >/dev/null
echo "PASS: signature verified for the pushed digest"
~~~

Cosign có thể hỏi passphrase cho private key. Không echo, paste hoặc ghi passphrase vào shell history. Với keyless signing, thay quy trình này bằng OIDC issuer/subject identity được tổ chức duyệt và kiểm certificate/verification bundle theo đúng trust policy.

### 14.4. Negative tests

**Test sai public key:** Tạo key pair thứ hai trong thư mục tạm riêng, dùng public key sai để verify image đã ký. Trước khi kiểm chữ ký, xác nhận registry vẫn trả digest để loại trừ lỗi pull/availability.

~~~bash
crane digest "$TEST_IMAGE" | grep -F "$TEST_DIGEST"

mkdir wrong-key
cd wrong-key
umask 077
cosign generate-key-pair
WRONG_PUBLIC_KEY="$PWD/cosign.pub"
cd ..

if output="$(cosign verify --key "$WRONG_PUBLIC_KEY" \
    "$TEST_IMAGE@$TEST_DIGEST" 2>&1)"; then
  echo "FAIL: image verified with an unrelated key" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" |
      grep -Eiq 'no matching signatures|signature verification failed|no signatures found'; then
    echo "PASS: wrong key was rejected by signature verification"
  else
    echo "UNKNOWN: inspect output for registry or transparency-log errors" >&2
    exit 1
  fi
fi
~~~

**Test digest khác:** Build/push một image thứ hai có nội dung/label khác và verify nó bằng public key của bài nhưng chưa ký digest thứ hai. Phải xác nhận registry trả digest trước khi phân loại verify failure.

~~~bash
cat > Dockerfile.changed <<'DOCKER'
FROM busybox:1.36
LABEL org.opencontainers.image.title="different-training-image"
USER 10001:10001
CMD ["sh", "-c", "echo changed && sleep 3600"]
DOCKER

docker build -f Dockerfile.changed -t "$TEST_REGISTRY/$TEST_REPOSITORY:training-2" .
docker push "$TEST_REGISTRY/$TEST_REPOSITORY:training-2"
UNSIGNED_DIGEST="$(crane digest "$TEST_REGISTRY/$TEST_REPOSITORY:training-2")"
printf 'Unsigned test digest: %s\n' "$UNSIGNED_DIGEST"

if output="$(cosign verify --key cosign.pub \
    "$TEST_REGISTRY/$TEST_REPOSITORY@$UNSIGNED_DIGEST" 2>&1)"; then
  echo "FAIL: unsigned digest unexpectedly verified" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" |
      grep -Eiq 'no matching signatures|signature verification failed|no signatures found'; then
    echo "PASS: different unsigned digest has no accepted signature"
  else
    echo "UNKNOWN: inspect output for registry or transparency-log errors" >&2
    exit 1
  fi
fi
~~~

Nếu output chỉ ra registry 404, DNS/TLS timeout hoặc transparency-log outage, không tính negative signature test PASS. Khôi phục dependency rồi chạy lại; lỗi hạ tầng không chứng minh chữ ký sai.
### 14.5. Gắn verifier vào admission

Kết quả Cosign CLI chứng minh key/digest pair trong test registry. Để chặn trong cluster, admission verifier phải chạy cùng trust policy: repository allowlist, required signature, digest verification, signer identity/issuer, provenance claims và failure behavior. Ví dụ Kyverno verifyImages ở phần 4.4 là điểm bắt đầu; cấu hình key/attestors phải được cung cấp từ trusted key management và kiểm thử với đúng Kyverno version.

| Trường hợp | Quyết định kỳ vọng |
| --- | --- |
| Digest đã ký bởi key/identity được allowlist | Allow nếu mọi hard gates khác đạt |
| Digest không signature | Deny |
| Signature từ key khác | Deny |
| Signer đúng nhưng provenance builder/source sai | Deny nếu provenance bắt buộc |
| Registry timeout | Fail closed cho hard gate hoặc exception có giới hạn theo policy |
| Digest đã bị revoke/quarantine | Deny dù PodSpec vẫn còn tag cũ |

**Không được kết luận image an toàn chỉ vì verify thành công.** Tiếp tục kiểm SBOM/CVE, build source, runtime config, IAM, node trust và monitoring.

### 14.6. Cleanup

- Xóa/revoke test registry credentials theo hướng dẫn owner.
- Xóa private test keys an toàn sau khi không cần nữa; giữ public key và verification output nếu cần evidence đào tạo.
- Xóa artifacts/tags test theo retention policy của registry; không xóa repository production.
- Xóa scratch directory chỉ sau khi xác minh đúng đường dẫn lab.

~~~bash
rm -f "$LAB_DIR/cosign.key" "$LAB_DIR/cosign.pub" \
  "$LAB_DIR/Dockerfile" "$LAB_DIR/Dockerfile.changed" \
  "$LAB_DIR/verification.json" "$LAB_DIR/wrong-key-result.txt" \
  "$LAB_DIR/unsigned-result.txt" \
  "$LAB_DIR/wrong-key/cosign.key" "$LAB_DIR/wrong-key/cosign.pub"
rmdir "$LAB_DIR/wrong-key"
cd /tmp
rmdir "$LAB_DIR"
~~~

Việc xóa file không thay thế quy trình revoke/destroy key trong secret manager nếu key đã được import vào hệ thống khác. Test image/tag trong registry phải được owner dọn theo retention policy; không xóa repository production.

**PASS lab C:** Image được ký và verify bằng test key trên đúng digest; key sai và digest khác không verify; người học phân biệt signature với provenance/SBOM và nêu được admission verifier cần enforce cùng trust identity.

## 15. Chuỗi gate tích hợp từ commit đến runtime

Một admission policy hiệu quả là một phần của release contract, không phải một YAML đứng riêng trong cluster. Chuỗi kiểm soát nên nối các bằng chứng bằng **release ID và immutable digest**.

### 15.1. Gate trước build

- Source repository/branch/PR có owner, review và bảo vệ quyền merge.
- CI runner được cô lập; untrusted PR không nhận signing key, production token hoặc registry publisher credentials.
- Dependency/base images được pin và lấy từ nguồn có chính sách.
- Dockerfile không chứa secrets trong ARG/ENV/layers; build context không mang credential local.
- Build provenance ghi source commit, builder identity, materials và workflow.

### 15.2. Gate sau build

- Image được push vào registry đã phê duyệt.
- Resolve immutable OCI digest; không promote chỉ bằng tag.
- Sinh SBOM và vulnerability scan gắn với đúng digest.
- Xác minh signature/attestation bằng trust identity đã duyệt.
- Ghi release record gồm commit, digest, platform, signer, provenance, SBOM, scan result và approval.
- Artifact không đạt hard gate bị quarantine, không đẩy sang production repository.

### 15.3. Gate trước API admission

- CI render Helm/Kustomize manifests đúng version/values.
- Static policy tests kiểm registry/digest, Pod hardening, SA, mounts, namespace, RuntimeClass và resources.
- CI dùng server-side dry-run trên cluster test khi cần phát hiện policy/admission conflicts.
- Policy engine kiểm chữ ký/provenance nếu đây là yêu cầu production.
- Người promote không thể tự sửa policy hoặc gán exception cho chính release của mình.

### 15.4. Gate tại admission

Admission kiểm object cuối sau mutation:

1. Image reference nằm trong allowlist và digest được pin.
2. Nếu policy yêu cầu, cryptographic verifier xác nhận signer/attestation.
3. Pod fields đáp ứng profile: non-root, seccomp, capabilities, no privileged, mounts/host namespaces.
4. SA, namespace, node placement và exception scope hợp lệ theo policy.
5. Request có policy binding áp dụng; namespace không thể tự bỏ nhãn enforcement.

### 15.5. Gate sau admission

- Pod được scheduler đặt lên Node pool phù hợp; RuntimeClass/handler thực có mặt.
- Kubelet/runtime báo imageID tương ứng release digest/platform.
- Workload identity/RBAC/IAM chỉ có quyền cần thiết.
- NetworkPolicy được CNI enforce; volume/storage access đúng scope.
- Runtime/FIM/process/network monitoring và API audit có heartbeat.
- Readiness, smoke tests, SLO và data integrity đạt.

**Một admission allow không đồng nghĩa toàn bộ chuỗi đã PASS.** Nó chỉ nói request đáp ứng những validation rules được áp dụng ở thời điểm đó. Runtime trust và business correctness cần kiểm riêng.

## 16. Lab D — kiểm toán read-only một cluster đã được cấp quyền

**Mục tiêu:** Kiểm tra một workload và admission coverage bằng quyền đọc sẵn có, xác định policy có bao phủ namespace hay không, PodSpec có pin digest/hardening hay không và phần evidence nào còn thiếu. Không tạo/sửa/xóa resource, không đọc Secrets, không exec vào Pod.

**Điều kiện:** Kubernetes context/namespace/Pod đã được platform owner cấp quyền; kubectl và jq. Nếu không có cluster-scope permission, ghi NOT_VERIFIED; không xin cluster-admin chỉ để hoàn thành lab.

### Bước 1. Xác minh context và quyền

~~~bash
kubectl config current-context
NS="APPROVED_NAMESPACE"
POD="APPROVED_POD"

kubectl auth can-i get pods -n "$NS"
kubectl auth can-i get deployments -n "$NS"
kubectl auth can-i get namespaces
kubectl auth can-i list validatingadmissionpolicies --api-group=admissionregistration.k8s.io
kubectl auth can-i list validatingadmissionpolicybindings --api-group=admissionregistration.k8s.io
kubectl auth can-i list networkpolicies -n "$NS"
kubectl auth can-i get pods/log -n "$NS"
kubectl auth can-i get secrets -n "$NS"
~~~

Một câu trả lời `no` cho get Secrets là kết quả least privilege hợp lý. Không dùng token của người khác hoặc đổi context để né RBAC.

### Bước 2. Kiểm namespace labels và admission bindings nếu có quyền

~~~bash
kubectl get namespace "$NS" --show-labels
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings
~~~

Nếu không có quyền list policy resources, ghi rõ phạm vi không quan sát được và yêu cầu platform owner cung cấp policy version/binding evidence. Namespace label chỉ là một phần selector; phải xác minh ai được sửa label và policy có match đúng namespace/resource/operation hay không.

### Bước 3. Đọc Pod security fields đã lọc

~~~bash
kubectl get pod "$POD" -n "$NS" -o json |
  jq '{
    name: .metadata.name,
    namespace: .metadata.namespace,
    uid: .metadata.uid,
    ownerReferences: .metadata.ownerReferences,
    node: .spec.nodeName,
    serviceAccount: .spec.serviceAccountName,
    automountServiceAccountToken: .spec.automountServiceAccountToken,
    podSecurityContext: .spec.securityContext,
    containers: [
      .spec.containers[] |
      {name, image, securityContext, volumeMounts}
    ],
    initContainers: [
      .spec.initContainers[]? |
      {name, image, securityContext, volumeMounts}
    ],
    runtimeImageIDs: [
      .status.containerStatuses[]? |
      {name, imageID, ready, restartCount}
    ]
  }'
~~~

Không in env/envFrom, Secret values, token hoặc raw command arguments có thể chứa credential. Image path/SA/Node và mount metadata vẫn có thể nhạy cảm; lưu trong kênh evidence được cấp quyền. ImageID từ runtime là evidence cần đối chiếu với release record; nó không tự chứng minh signature.

### Bước 4. Bảng kết luận có giới hạn

| Câu hỏi | Evidence cần | Kết quả được phép |
| --- | --- | --- |
| Namespace có match policy selector? | Namespace labels + Binding selector | MATCH / NO MATCH / UNKNOWN |
| Policy nào áp dụng cho Pod CREATE/UPDATE? | VAP/Binding hoặc engine policies, version, operations | VERIFIED / NOT VERIFIED |
| Image có registry/digest hợp lệ? | PodSpec image + release catalog | PASS / FAIL / UNKNOWN |
| Image signature/provenance hợp lệ? | Verifier report từ trust root | VERIFIED / NOT VERIFIED / UNKNOWN |
| SecurityContext có đáp ứng? | PodSpec sau admission | MATCH / DRIFT / UNKNOWN |
| Pod thực dùng image nào? | ContainerStatus imageID và platform mapping | OBSERVED; cần correlate |
| Node pool có trusted? | Cloud image/launch template/Node inventory | VERIFIED / UNKNOWN |
| Runtime monitoring có coverage? | Sensor/collector heartbeat và logs | HEALTHY / DEGRADED / UNKNOWN |

**PASS lab D:** Người học tạo bảng evidence và coverage gap mà không chỉnh cluster hoặc đọc dữ liệu bí mật; không suy admission hoạt động chỉ từ một label hoặc một Pod đang Ready.

## 17. Ma trận test policy trước khi enforce

Mỗi policy phải có test cho trường hợp hợp lệ, vi phạm và lỗi phụ thuộc. Một test duy nhất cho “Pod privileged bị chặn” chưa đủ để chứng minh image policy hoặc namespace coverage đúng.

### 17.1. Image reference và trust

| Case | Input | Kết quả |
| --- | --- | --- |
| Approved registry + full digest | Repo allowlisted, sha256 đủ độ dài | Allow nếu signature/provenance gate đạt |
| Approved registry + mutable tag | :latest hoặc :release | Deny nếu policy yêu cầu digest |
| Registry ngoài allowlist | Registry tùy ý | Deny |
| Digest sai format | Thiếu/không đủ SHA-256 | Deny |
| Image có digest nhưng không signature | Có digest, không signature | Deny nếu signature required |
| Signature từ signer khác | Chữ ký hợp lệ nhưng identity không allowlist | Deny |
| Provenance có builder/source sai | Builder/source không approved | Deny nếu provenance required |
| SBOM/scan thiếu hoặc lỗi thời | Không có evidence theo release policy | Deny/Review theo hard gate |
| InitContainer/ephemeralContainer ngoài policy | Một container list có image vi phạm | Deny |
| Registry unavailable | Không thể resolve/verify | Fail behavior theo policy, không im lặng allow |

### 17.2. Pod configuration

| Case | Input | Kết quả |
| --- | --- | --- |
| Non-root + seccomp + drop ALL | Pod/container fields phù hợp | Allow |
| Privileged | privileged true | Deny |
| Privilege escalation | allowPrivilegeEscalation true hoặc thiếu explicit field theo policy | Deny |
| Root identity | runAsNonRoot false hoặc runAsUser 0 | Deny |
| Seccomp unconfined | Pod/container override | Deny |
| Writable rootfs | readOnlyRootFilesystem false | Deny nếu profile yêu cầu |
| hostPath | volume hostPath | Deny hoặc exception hẹp |
| hostNetwork/hostPID/hostIPC | host namespace true | Deny hoặc platform exception |
| hostPort | hostPort khác 0 | Deny nếu policy yêu cầu |
| SA token auto-mount | automountServiceAccountToken true/không khai báo | Deny nếu profile yêu cầu explicit false |
| Node placement bypass | nodeName/toleration/label không được phép | Deny nếu policy có placement control |

### 17.3. Engine, namespace và failure behavior

- Policy không match namespace: có test để phát hiện coverage gap và kiểm soát label.
- Policy engine/webhook unavailable: kiểm fail-open/closed đúng policy.
- CEL evaluation error/cost limit: phải tạo finding, không giả vờ policy pass.
- Mutating webhook thêm sidecar: validating policy vẫn xét sidecar sau mutation.
- Policy/binding bị xóa hoặc đổi mode: audit alert và recovery path.
- Exception hết hạn: request trở lại hard gate; không còn bypass cũ.
- Rollback policy: version/approval/rollback tested, không tắt toàn admission.

### 17.4. Kiểm thử định kỳ

Chạy lại regression tests khi Kubernetes upgrade, PSA/PSS version đổi, policy engine update, admission webhook/CA rotate, registry migration, signer/issuer đổi hoặc Pod schema có field mới. Gắn test result với policy version và release.
## 18. Runbook: xử lý admission denial và policy violation

### 18.1. Phân loại trước khi hành động

| Finding | Ý nghĩa | Owner thường phù hợp |
| --- | --- | --- |
| Image registry/tag/digest không đạt | Release reference không theo policy | App owner + supply-chain team |
| Signature/issuer không hợp lệ | Artifact trust không đạt | Security/CI signing owner |
| Provenance/SBOM/CVE gate fail | Nguồn build hoặc component risk không đạt | DevSecOps/AppSec |
| Pod privileged/hostPath/APE violation | Pod hardening vượt policy | Platform + workload owner |
| Namespace selector không match | Coverage gap hoặc namespace chưa onboard | Platform governance |
| VAP CEL evaluation error | Policy expression/schema/version có vấn đề | Kubernetes platform/policy owner |
| Webhook timeout/unavailable | Admission dependency mất availability | Platform SRE + Security |
| Exception expired | Bypass hết hạn nhưng request vẫn cần | Workload owner + risk owner |
| Admission object bị sửa/xóa | Có thể là policy tampering | Security incident response |

### 18.2. Quy trình điều tra

1. Ghi cluster, namespace, resource kind/name, operation, principal, timestamp, audit ID/request UID và policy version.
2. Lấy deny reason đầy đủ; phân biệt policy violation với RBAC 403, API timeout, CEL error hoặc webhook unavailable.
3. Kiểm change request/PR/release ticket, image digest, registry, signer/issuer và provenance.
4. Kiểm Pod template sau mutation, container/initContainer/ephemeralContainer, volumes, SA và Node placement.
5. Đối chiếu exception record/expiry; không chấp nhận annotation tự khai là approval.
6. Nếu có dấu hiệu source/signer/Node compromise, mở incident và preserve evidence trước khi reconcile/xóa resource.
7. Sửa nguồn ở Git/CI/registry hoặc policy code theo change control; không patch nóng production để lách gate.
8. Re-run positive/negative tests, server-side dry-run trên môi trường test và promotion pipeline.
9. Sau rollout, kiểm live PodSpec/imageID/Node/runtime, readiness, data/network behavior và monitoring coverage.
10. Ghi root cause, residual risk, policy regression test và owner follow-up.

### 18.3. Không khắc phục theo cách làm mất trust

- Không đổi policy Enforce sang Audit chỉ vì một release bị chặn.
- Không đổi registry allowlist sang wildcard để cho image lạ đi qua.
- Không xóa signature requirement khi verifier timeout mà không có decision/exception hợp lệ.
- Không cho app chạy privileged hoặc mount hostPath để vượt Pod policy.
- Không tự gán namespace label để né policy selector.
- Không dùng image tag mutable hoặc ký lại bằng key đang bị nghi compromise.
- Không dùng production credentials trong PR jobs hoặc test registry.

### 18.4. Khôi phục policy engine

Nếu admission webhook/controller gặp lỗi:

1. Kiểm deployment replicas, readiness, service endpoints, TLS certificate/CA bundle, DNS, network và API server logs.
2. Kiểm timeout/error metrics, controller queue, cache/registry connectivity và version compatibility.
3. Giữ hard gates phù hợp; nếu availability bị ảnh hưởng, incident commander/risk owner dùng break-glass có scope/TTL và audit theo quy trình.
4. Không xóa toàn bộ ValidatingWebhookConfiguration/Binding/ClusterPolicy như cách “khôi phục nhanh”.
5. Sau phục hồi, chạy synthetic positive/negative tests và kiểm backlog/rejected requests.

## 19. Lỗi triển khai admission policy thường gặp

### 19.1. Chỉ kiểm image tag hoặc registry

Registry allowlist và digest syntax không xác minh signer, provenance, CVE hoặc source. Dùng verifier riêng cho signature/attestation và scan gate gắn đúng digest.

### 19.2. Chỉ kiểm regular containers

Init containers có thể chạy code trước app; ephemeral containers có thể mở đường debug. Policy cần xét container lists và subresources tương ứng.

### 19.3. Bỏ qua mutation

Mutating webhook có thể inject sidecar, volume, env hoặc securityContext. Validation phải kiểm object cuối; không tin file Git raw là object đã được API nhận.

### 19.4. Dùng namespace selector nhưng không bảo vệ labels

Tenant có thể tạo namespace không match hoặc xóa label. Phải quản trị namespace creation/label updates bằng RBAC, admission và audit.

### 19.5. CEL expression đánh đồng field absent với explicit false

Nếu policy yêu cầu khai báo tường minh, dùng presence checks phù hợp. Hiểu API defaults, pointer/optional semantics và container-level overrides; test với server version thực.

### 19.6. Fail-open ngoài ý muốn

Webhook timeout có thể cho request qua nếu failurePolicy cho phép. Cần lựa chọn theo criticality, HA, timeout và dependency availability; kiểm thử cả tình huống mất webhook.

### 19.7. Fail-closed không có kế hoạch availability

Fail-closed bảo vệ hard gate nhưng nếu verifier/registry outage kéo dài có thể chặn mọi deploy. Cần HA, caching có kiểm, SLO, emergency workflow và policy scope đúng; không mặc định nới gate.

### 19.8. Không test rollback và upgrade

Một policy có thể compile ở cluster version này nhưng lỗi ở version khác. Mỗi upgrade cần policy regression, API compatibility, admission latency và rollback tested.

### 19.9. Xem admission allow là bằng chứng runtime an toàn

Admission không giám sát file/process sau start, Node compromise, PVC tampering hay CNI enforcement. Bổ sung runtime/host/storage monitoring và incident response.

### 19.10. Không bảo vệ policy objects

Người dùng có thể sửa VAP/Binding/ClusterPolicy/Webhook, tắt enforcement hoặc thêm exception. Tách quyền deploy app và quyền quản trị admission, version policy trong Git và audit mọi thay đổi.

## 20. Quản trị thay đổi policy và phân tách trách nhiệm

### 20.1. Một policy có owner và vòng đời

| Thuộc tính | Cần ghi |
| --- | --- |
| Policy ID/version | Tên, version hoặc Git commit |
| Scope | API groups/resources/subresources, namespaces, operations |
| Intent | Threat và control được thực thi |
| Owner | Platform/security team chịu trách nhiệm |
| Dependencies | API version, verifier, registry, certificates, network |
| Failure behavior | Deny/Warn/Audit và timeout semantics |
| Exceptions | Owner, reason, scope, expiry, compensating controls |
| Tests | Positive, negative, evaluation error, outage, bypass tests |
| Rollout | Audit/warn/canary/enforce và change window |
| Rollback | Version trước, approval và verification steps |
| Evidence | Deny records, policy sync, latency, coverage |

### 20.2. Phân tách quyền

- Developer có thể tạo manifest trong namespace được giao nhưng không tự sửa cluster-wide policy.
- CI release identity có quyền publish artifact theo repository scope nhưng không có quyền sửa admission trust roots.
- Signing identity được bảo vệ riêng, không cấp cho untrusted pull-request jobs.
- Platform team quản trị VAP/Binding/webhooks/PSA labels; mọi thay đổi có review/audit.
- Security/supply-chain team quản trị trust policy, signer allowlist và incident response.
- Risk owner phê duyệt residual exception nhưng không tự biến một technical check fail thành verified.

### 20.3. Bảo vệ policy supply chain

Policy code cũng là software: review source, pin tool versions, scan dependencies, protect CI, sign release artifacts, test policy bundle, promote qua environments và audit deployment. Một policy repo bị chiếm có thể biến admission thành cơ chế cho phép attacker.

## 21. Checklist nghiệm thu end-to-end

| Nhóm | Điều kiện PASS | Evidence |
| --- | --- | --- |
| Source/build | Protected commit, builder identity và build provenance | CI run, source approval, attestation |
| Image identity | Immutable OCI digest và platform mapping rõ | Registry manifest/index digest |
| Signature | Signer/issuer đúng trust policy | Verifier output/trust root |
| Provenance | Builder/source/materials đạt yêu cầu | Attestation verification |
| SBOM/CVE | SBOM gắn digest, scan và exception có owner/TTL | Scan report và release record |
| Registry | Push/pull/retag/delete phân quyền | Registry IAM/audit |
| CI manifest gate | Positive/negative policy tests | Conftest/OPA report |
| Admission scope | Đúng resource/operation/subresource/namespace | VAP Binding/engine config |
| Image policy | Registry allowlist, digest pinning và signature gate | Admission test results |
| Pod policy | Privileged/APE/hostPath/host namespaces bị chặn | Deny tests đúng reason |
| Container coverage | Containers/initContainers/ephemeralContainers được xét | Policy test matrix |
| Namespace labels | Tenant không thể bypass selector | RBAC/admission/audit tests |
| Exception | Scope/owner/TTL/compensating controls rõ | Approved exception record |
| Failure behavior | Timeout/evaluation error được kiểm | Fail-open/closed test |
| Policy health | Controller/webhook/cert/latency healthy | Metrics/alerts/heartbeat |
| Audit | Actor/request/policy decision có evidence | API audit/admission event |
| Runtime | ImageID/PodSpec/Node placement được đối chiếu | Pod status/runtime evidence |
| Identity | SA/RBAC/cloud IAM least privilege | Authorization review |
| Network/storage | CNI/CSI thực enforce và đúng scope | Connectivity/storage tests |
| Monitoring | Runtime/FIM/host sensor và log pipeline healthy | Coverage report |
| Availability | Canary, SLO, rollback và break-glass tested | Change record/rollback evidence |
| Privacy | Logs không lộ raw tokens/secrets | Redaction tests |
| Recovery | Có nguồn image/node verified và credential rotation plan | Runbook/drill |

**GO chỉ khi hard gates bắt buộc đạt và evidence đủ tin.** Một bảng checklist được điền PASS bằng lời khai hoặc một Pod Ready không chứng minh policy thực thi đúng.

## 22. Bài tập tình huống tích hợp — release bị admission từ chối

### 22.1. Bối cảnh giả lập

Một đội phát triển chuẩn bị phát hành dịch vụ API thanh toán. CI đã build image, tạo SBOM và scanner báo không có Critical CVE theo database hiện tại. Image được push lên registry nội bộ và manifest tham chiếu bằng tag release. Khi GitOps tạo Deployment, admission từ chối request.

~~~text
Release: payments-api-training-42
Namespace: payments-prod
Desired image: registry.company.invalid/payments/api:release-42
CI result: build PASS, SBOM attached, scan PASS
Signature: present, signer identity not yet verified
Provenance: builder identity missing from release record
PodSpec:
  runAsNonRoot: true
  allowPrivilegeEscalation: true
  capabilities.add: ["NET_ADMIN"]
  hostPath: absent
  automountServiceAccountToken: true
Admission:
  - image reference must be digest-pinned
  - signer identity must be approved
  - allowPrivilegeEscalation must be false
  - capabilities must drop ALL
  - token automount must be false unless approved
GitOps:
  reconciliation reports OutOfSync
~~~

### 22.2. Nhiệm vụ

1. Phân biệt các kết quả đã biết (build, SBOM, scan) với những điều chưa biết (signer identity, provenance, digest immutability).
2. Xác định từng rule admission đã từ chối và field nào vi phạm.
3. Giải thích vì sao scan PASS không làm image tag mutable trở thành hợp lệ.
4. Xác định ai chịu trách nhiệm resolve digest, verify signer/provenance và sửa Pod securityContext.
5. Đề xuất thay đổi ở source/CI/manifest và test trước khi promote.
6. Xác định trường hợp nào cần exception, trường hợp nào phải NO-GO.
7. Đề xuất evidence sau rollout để chứng minh Pod thực dùng đúng digest và policy vẫn enforce.

### 22.3. Đáp án định hướng

- Build PASS/SBOM/scan PASS là bằng chứng ở các lớp build/component, không thay signature identity/provenance hoặc admission config.
- Tag release có thể được retag; resolve digest và gắn vào release record. Không dùng một digest chỉ vì có dạng SHA-256; phải map tới artifact đã duyệt.
- Signature presence chưa đủ: verifier phải kiểm signer/issuer và trust roots; provenance cần builder/source/materials.
- APE true, NET_ADMIN và token automount true vi phạm baseline đã định; app owner cần xác định capability/token có thật sự cần không. Không tự thêm exception.
- CI cập nhật manifest sang immutable digest, securityContext phù hợp và test Conftest/VAP/Kyverno; sau đó promote qua GitOps.
- Nếu API cần token, tạo SA/RBAC scoped và exception/profile riêng có owner; nếu chỉ gọi external service, không mount Kubernetes API token.
- Sau deploy, kiểm Pod UID/imageID/Node, policy decision/audit, ServiceAccount/RBAC, egress, readiness, runtime monitoring và SLO.

### 22.4. Bản ghi decision mẫu

~~~text
CASE: PAYMENTS-ADMISSION-42
DECISION: NO_GO_PENDING_REMEDIATION
KNOWN:
  CI build completed
  SBOM and scanner output exist
  admission denied mutable image reference and Pod security fields
UNKNOWN:
  trusted signer identity
  builder provenance
  approved immutable digest
  need for NET_ADMIN and Kubernetes API token
OWNERS:
  Supply-chain: digest/signature/provenance
  App team: capability/token necessity and PodSpec
  Platform: admission policy/version/namespace scope
  Security: exception review and residual risk
NEXT:
  resolve/pin digest
  verify signer and provenance
  remove unnecessary capabilities/token
  run positive/negative CI and admission tests
  promote with reviewed GitOps change
POST-DEPLOY:
  correlate Pod imageID, release digest, audit and runtime evidence
~~~

**Tiêu chí PASS tình huống:** Người học không hạ policy để cho release qua; tách bạch build/scan/signature/provenance/Pod config; giao đúng owner; có positive/negative tests và post-deploy verification.

## 23. Câu hỏi tự đánh giá

1. Admission nằm ở đâu trong Kubernetes API request lifecycle?
2. Khác biệt giữa authentication, authorization và validating admission?
3. Mutating webhook có thể thay đổi Pod object như thế nào, và validating policy phải kiểm ở thời điểm nào?
4. Vì sao server-side dry-run hữu ích khi test admission?
5. Một policy chỉ match regular containers có thể bị bypass qua loại container nào?
6. Digest pinning giải quyết điều gì và không giải quyết điều gì?
7. Vì sao registry allowlist không chứng minh image được ký bởi publisher đáng tin?
8. VAP/CEL có tự xác minh Cosign signature không? Vì sao?
9. Cần kiểm những claims nào trong signature/provenance verification?
10. SBOM và vulnerability scan có thay chữ ký/provenance không?
11. Vì sao Pod Security Admission không thay image verification?
12. Những Pod security fields nào thường được dùng để giảm privilege?
13. Vì sao phải kiểm cả Pod-level và container-level securityContext?
14. hostPath có thể mở ra những rủi ro nào?
15. Namespace selector trong VAP Binding có thể tạo coverage gap ra sao?
16. Ai nên được quyền sửa ValidatingAdmissionPolicy/Binding hoặc Kyverno ClusterPolicy?
17. Khi nào fail-closed phù hợp và điều gì phải chuẩn bị để không gây outage kéo dài?
18. Khi nào một policy violation có thể được xử lý bằng exception?
19. Vì sao admission allow không chứng minh runtime filesystem không bị thay đổi?
20. Sau khi admission deny, nên sửa policy hay sửa source/manifest trước?
21. Image có chữ ký hợp lệ nhưng signer identity không allowlist thì quyết định thế nào?
22. Một webhook timeout có được tính là policy denial thành công không?
23. Vì sao Pod Ready không chứng minh imageID tương ứng release digest đã duyệt?
24. Trong Lab A, vì sao namespace chưa có selector label có thể không bị Binding áp dụng?
25. Trong Lab B, Conftest pass có chặn được người dùng kubectl gửi request trực tiếp không?
26. Trong Lab C, vì sao cần xác nhận digest thứ hai tồn tại trước khi coi verify failure là do signature?
27. Những bằng chứng nào phải có sau khi rollout policy mới?
28. Vì sao không nên đặt signing private key trong CI variables hoặc repository?

### 23.1. Đáp án gợi ý

1. Sau authentication/authorization và trong admission phase trước khi object được lưu.
2. Authentication xác thực principal; authorization quyết định quyền; admission đánh giá request/object theo policy.
3. Mutator có thể inject sidecar/defaults/labels/fields; validating admission phải kiểm object sau mutation và test thứ tự/reinvocation.
4. Nó đi qua API validation/admission nhưng không lưu object, phù hợp positive/negative tests không tạo workload.
5. InitContainers và ephemeralContainers; cũng cần xét các subresources tạo ephemeral containers.
6. Digest định danh nội dung OCI; không chứng minh signer, provenance, vulnerability-free hoặc runtime/node trust.
7. Registry có thể cho nhiều publisher push/retag; cần signer identity, trust roots và registry access audit.
8. Không; CEL kiểm dữ liệu object, không tự thực hiện cryptographic verification hoặc truy cập registry.
9. Digest, signer/issuer, trust root, source repo/commit, builder identity, materials và predicate claims theo policy.
10. Không; SBOM/scan mô tả components/vulnerabilities, signature/provenance xác minh nguồn và integrity.
11. PSA chỉ áp Pod Security Standards, không kiểm OCI signer, SBOM, CI provenance hay mọi IAM/network controls.
12. runAsNonRoot, allowPrivilegeEscalation, privileged, capabilities, seccomp, readOnlyRootFilesystem, host namespaces/mounts.
13. Container-level fields có thể override Pod-level defaults; init/ephemeral containers cũng có thể mở đường bypass.
14. Đọc/ghi host files, container runtime sockets, credentials/config hoặc tác động Node.
15. Namespace không match label selector có thể không được binding; phải bảo vệ namespace creation và labels.
16. Platform/security policy owners theo RBAC và separation of duties; app developers không tự quản trị cluster-wide trust.
17. Hard gates quan trọng cần fail-closed; chuẩn bị HA, timeout, cache an toàn, SLO, canary, rollback và break-glass có audit.
18. Chỉ khi policy cho phép, scope hẹp, có owner/reviewer độc lập, justification, TTL, compensating controls và exit plan.
19. Admission không giám sát process/filesystem/volumes/host sau khi container chạy; cần runtime/FIM/host telemetry.
20. Sửa source/build/manifest hoặc artifact để đáp ứng policy; chỉ sửa policy khi policy sai, qua review/test/approval.
21. Deny/NO-GO; signature math validity không đủ khi identity không được trust.
22. Không; đó là infrastructure failure, phải phân loại theo failurePolicy và availability plan.
23. Ready là trạng thái vận hành; cần correlate Pod imageID/platform manifest với release digest và verifier report.
24. Binding selector chỉ match namespace có label; không match thì policy không được áp.
25. Không; người dùng có thể bypass CI và gọi API trực tiếp; admission phải enforce tại cluster.
26. Nếu digest không tồn tại hoặc registry timeout, verify failure không chứng minh signature mismatch; cần loại trừ pull/availability error.
27. Policy version, positive/negative test results, binding scope, denied request evidence, PodSpec/imageID/Node, audit/runtime health.
28. Lộ key cho phép attacker ký artifact giả; cần key management, short-lived identity, isolation và rotation.

## 24. Tài liệu tham khảo

### Kubernetes admission và Pod security

- [Kubernetes — Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): admission stages và controllers.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): VAP/CEL API, Binding, failurePolicy và validationActions.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Privileged, Baseline, Restricted.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): namespace labels enforce/warn/audit.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID/GID, capabilities, seccomp, privilege escalation.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role/ClusterRole và quyền quản trị policy.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): API request identity/action evidence.

### Image supply chain và policy engines

- [OCI Image Specification](https://github.com/opencontainers/image-spec): image manifests, indexes và digest.
- [Sigstore Cosign — Verification](https://docs.sigstore.dev/cosign/verifying/verify/): verify signatures và identity.
- [Sigstore Cosign — Signing](https://docs.sigstore.dev/cosign/signing/signing_with_containers/): ký OCI container images.
- [SLSA Specification](https://slsa.dev/spec/): build provenance và supply-chain security.
- [Kyverno — Verify Images](https://kyverno.io/docs/policy-types/cluster-policy/verify-images/): verify image signatures/attestations trong admission.
- [OPA — Rego Policy Language](https://www.openpolicyagent.org/docs/policy-language): policy-as-code.
- [Conftest Documentation](https://www.conftest.dev/): kiểm tra manifest trước deploy.
- [kind Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): Kubernetes cluster local cho lab.

### Security engineering và operations

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): image, registry, orchestrator, container và host risks.
- [NIST SP 800-218 — Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final): secure build/release practices.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final): incident handling và recovery.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): Kubernetes hardening.

**Áp dụng thực tế:** Đối chiếu Kubernetes, Kyverno, Cosign, OPA, Conftest, CRI, registry, CNI/CSI và cloud provider versions trước khi triển khai. Các mẫu policy trong bài được thiết kế để học và review; phải chạy validation trên đúng cluster version, test webhook availability, admission scope và rollback trước production. Không coi lệnh chưa chạy là bằng chứng hạ tầng đã đạt.

---

**Điểm cốt lõi:** Admission policy là **cổng kiểm soát request trước khi workload được tạo**, không phải bằng chứng toàn bộ runtime an toàn. Một chuỗi DevSecOps đầy đủ phải kiểm **registry/digest, chữ ký và provenance bằng verifier đúng, SBOM/vulnerability gate, cấu hình Pod sau mutation, namespace scope và policy health**. Positive/negative tests phải chứng minh request hợp lệ được nhận và request vi phạm bị chặn với đúng lý do; lỗi RBAC, timeout hoặc policy evaluation không được tính là PASS. Sau admission vẫn cần xác minh imageID, Node/identity/network/storage, runtime monitoring và readiness. Bảo vệ policy objects, signer keys, namespace labels và ngoại lệ cũng quan trọng như bảo vệ workload. Chỉ promote khi hard gates có evidence và đường recovery/rollback đã được kiểm chứng.

