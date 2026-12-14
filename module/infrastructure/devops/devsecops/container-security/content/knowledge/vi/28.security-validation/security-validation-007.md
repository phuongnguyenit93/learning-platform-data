# Kiểm thử admission với image chưa ký hoặc cấu hình vi phạm

## Mục tiêu học tập, bối cảnh và ranh giới an toàn

Trong module **`DEVSECOPS_CONTAINER_SECURITY`**, bảo mật container bao gồm kiểm soát nguồn image từ build/registry, SBOM và lỗ hổng, chữ ký số và provenance, Kubernetes Pod Security, giới hạn đặc quyền, quản lý secrets, giám sát runtime và ứng phó sự cố. Những kiểm soát đó phải được **kiểm chứng bằng các trường hợp bị từ chối** trước khi một chính sách được xem là đang bảo vệ cluster.

Bài học này tập trung vào **Kubernetes admission security validation**, trả lời hai câu hỏi chính:

1. **Nếu một image không có chữ ký số hợp lệ, chữ ký từ signer không được tin cậy hoặc không có attestations cần thiết, Pod có bị từ chối ở đúng phạm vi hay không?**
2. **Nếu Pod yêu cầu cấu hình không an toàn như `privileged: true`, `hostPID: true`, `hostNetwork: true`, `hostPath`, bổ sung Linux capabilities quá rộng hoặc thiếu `securityContext` bắt buộc, request có bị từ chối hay chỉ nhận cảnh báo?**

Sau bài, người học có thể:

- Giải thích thứ tự xác thực, phân quyền, mutation, validation và persistence trong Kubernetes API request.
- Phân biệt **Pod Security Admission (PSA)**, **ValidatingAdmissionPolicy (CEL)**, **validating webhook** và cơ chế **xác minh chữ ký image** của policy engine như Kyverno hoặc admission controller chuyên dụng.
- Thiết kế bộ **positive/negative tests**: signed/unsigned/wrong-signer/tampered/unknown; privileged/host namespaces/hostPath; missing policy, exempted namespace, RBAC denial và admission timeout.
- Chạy hoặc mô phỏng **server-side dry-run** chỉ trên sandbox được phê duyệt; phân tích denial reason và phân biệt **RBAC/API validation/PSA/image verifier**.
- Hiểu vì sao tạo Deployment thành công không chứng minh Pod đã pass admission, vì sao xóa tag trong registry không dừng Pods cũ và vì sao `imagePullPolicy: Always` không xác minh chữ ký.
- Lập test report có **policy revision, namespace scope, Pod UID/image digest, issuer/signer identity, expected/observed result, coverage, exceptions và bằng chứng**.

> **Quy tắc an toàn:** Mọi image names, digests và signer identities trong lab đều là **giả lập** hoặc yêu cầu thay bằng bộ fixture sandbox do platform cấp. **Không tạo Pod privileged thật, không dùng unsigned image thật trên production, không nới Pod Security labels, không vô hiệu admission webhook, không đưa private signing key hoặc raw token vào tài liệu/log.** Các negative fixtures chỉ dành cho **phân tích offline và `--dry-run=server` trên sandbox được cấp phép**; nếu chính sách không chặn, **không bỏ dry-run để thử chạy thật**.

## 1. Admission kiểm gì trong hành trình đưa một container vào Kubernetes?

### 1.1. Kubernetes API request không đi thẳng tới runtime

Đường đi khái quát khi một actor tạo Pod:

```mermaid
flowchart TB
    CLI[CI / GitOps / User requests Pod] --> AUTHN[API authentication]
    AUTHN --> AUTHZ[Authorization: RBAC and other authorizers]
    AUTHZ --> MUT[Mutating admission and defaults]
    MUT --> VAL[Validating admission: PSA, VAP, webhooks]
    VAL --> DEC{All applicable checks permit?}
    DEC -->|No| DENY[API reject with reason]
    DEC -->|Yes| STORE[Persist Pod in API storage]
    STORE --> SCHED[Scheduler selects node]
    SCHED --> KUBELET[Kubelet + CRI resolve/pull/start container]
    KUBELET --> RUNTIME[Running workload]
```

Sơ đồ chỉ mô tả các giai đoạn chính, không phải thứ tự tuyệt đối của mọi built-in admission plugin hay implementation detail. **Admission nằm ở Kubernetes API boundary**, không đồng nghĩa image đã được pull, kernel đã chạy container hoặc CNI/LSM đã thực thi mọi runtime policy.

### 1.2. Admission decision có điều kiện scope

Một policy chỉ bảo vệ request khi thỏa **tất cả** điều kiện có liên quan: API resource và operation khớp, namespace/object selectors khớp, webhook/policy được cài và được binding đúng, không rơi vào exemptions, config/policy engine sẵn sàng, trust material cập nhật, policy revision đang active và enforcement mode thật sự là deny. Chỉ nhìn thấy một CRD hoặc một policy YAML trong Git **không chứng minh** nó đang áp vào request.

### 1.3. Authentication denial, authorization denial và admission denial khác nhau

| Giai đoạn | Ví dụ | Bằng chứng có giá trị | Điều không được suy |
| --- | --- | --- | --- |
| Authentication | Kubeconfig/token không hợp lệ | API trả unauthenticated/401 theo verifier | PSA hoặc signer verifier đã chặn |
| Authorization | ServiceAccount không có quyền create Pod | `Forbidden` kèm RBAC/user info | Pod image unsigned đã bị admission deny |
| Schema/field validation | Sai `apiVersion`, image reference không hợp lệ | API field/error message | Signing policy hoạt động |
| PSA | Pod vi phạm PSS Baseline/Restricted | Warning/deny text chỉ rõ PodSecurity restrictions | Image chưa ký đã được chặn |
| Image signature/provenance policy | Attestor/issuer/subject/digest không đạt | Verifier/policy deny reason, policy ID, trust revision | Cluster kernel runtime an toàn toàn diện |
| Controller reconciliation | ReplicaSet không tạo được Pod | `FailedCreate` events và Pod admission reason | Deployment object đã bị từ chối khi submit |
| Runtime policy | Container bị seccomp/LSM/CNI block | Runtime/LSM/network telemetry tương ứng | Admission có lỗi hay hoạt động |

Một lệnh `kubectl apply --dry-run=server` trả `Error from server (Forbidden)` **chưa đủ** để kết luận image policy đã block. Phải đọc **principal, resource, operation, policy name, reason và audit trace**.

### 1.4. Tại sao “đã cài Kyverno” chưa chứng minh đang verify signatures?

Một policy engine có thể được dùng chỉ để check labels/requests, không có verify-images rule; rule có thể ở `Audit` thay vì `Enforce`, selector không match, attestor/trust root sai, image references chỉ match một registry, hoặc webhook đang lỗi và fail-open. Để xác minh, cần **policy inventory + live binding/namespace scope + negative fixture unsigned + positive signed fixture + failure-mode test**.

### 1.5. Chi tiết quan trọng về Deployment/Job

Một Deployment/Job được API server chấp nhận có thể chứa Pod template vi phạm. **PSA `enforce` được áp cho Pod creation**, không áp `enforce` trực tiếp khi lưu object Deployment/Job; `warn` và `audit` có thể báo template trước. Sau đó ReplicaSet/Job controller thử tạo Pods và bị PSA deny. Vì vậy CI/GitOps cần **scan rendered Pod templates**, còn runtime verification phải kiểm `kubectl get events`, workload status và actual Pod creation. Image verification policies có thể thêm checks ở controller layer tùy engine; không suy scope từ PSA semantics sang mọi vendor.

## 2. Các cơ chế policy và giới hạn của mỗi loại

### 2.1. Pod Security Standards và Pod Security Admission

**Pod Security Standards (PSS)** định nghĩa ba mức:

| Mức | Phạm vi | Áp dụng |
| --- | --- | --- |
| `Privileged` | Không giới hạn theo PSS, cho phép phần lớn cấu hình | Chỉ dành hạ tầng có risk approval, không phải app baseline |
| `Baseline` | Ngăn escalation phổ biến: privileged, host namespaces, hostPath và một số rủi ro khác | Ứng dụng cần tương thích rộng, migration stage |
| `Restricted` | Chặt hơn Baseline: non-root, no privilege escalation, seccomp, capabilities và volume types theo phiên bản | Mục tiêu ưu tiên cho ứng dụng có image hỗ trợ hardening |

**Pod Security Admission (PSA)** áp PSS theo Namespace labels:

- `pod-security.kubernetes.io/enforce`: từ chối Pod vi phạm mức cấu hình.
- `pod-security.kubernetes.io/audit`: thêm audit annotations; **không từ chối** chỉ vì mode này.
- `pod-security.kubernetes.io/warn`: client nhận warning; **không từ chối** chỉ vì mode này.
- `<mode>-version` có thể pin Kubernetes minor version, hạn policy drift khi nâng cluster.

**PSA không kiểm cryptographic image signature, signer, SBOM hay SLSA provenance.** Một image unsigned có PodSpec hợp lệ có thể **pass PSA Restricted**; muốn deny unsigned phải có kiểm image trust riêng.

### 2.2. Namespace mẫu — chỉ tham khảo, không dùng thay đổi cluster

```yaml
# KHÔNG APPLY trên cluster dùng chung.
# v1.XX là placeholder: chọn version được platform QA.
apiVersion: v1
kind: Namespace
metadata:
  name: admission-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.XX
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.XX
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.XX
    security.example.com/image-policy: "enforced"
```

**Đừng apply** khi version placeholder chưa thay hoặc chưa có approval. Các Namespace labels dùng để chọn policies cần được **platform quản lý và bảo vệ bằng RBAC/admission**; nếu developer có thể tự gỡ label `security.example.com/image-policy` hoặc hạ `enforce`, họ có thể tạo bypass.

### 2.3. ValidatingAdmissionPolicy (CEL)

Kubernetes cung cấp **ValidatingAdmissionPolicy (VAP)** với CEL để diễn đạt checks dựa trên object request, namespace params/metadata và fields được API cung cấp. VAP có `ValidatingAdmissionPolicyBinding` quyết định scope và `validationActions`. Nó phù hợp để cấm `privileged`, `hostPID`, `hostPath` hoặc yêu cầu digest-pinned image reference **theo string shape**, nhưng **không tự truy registry, giải mã OCI manifest, fetch signature và verify Sigstore identity**. Muốn kiểm chữ ký thật cần hệ thống có khả năng lấy artifacts và trust roots.

Điểm kỹ thuật: `validationActions: [Deny, Audit]` là tổ hợp hợp lệ; **không cấu hình đồng thời `Deny` và `Warn` trong cùng binding**. `failurePolicy: Fail` liên quan lỗi evaluation/configuration, còn `validationActions` quyết định cách xử lý validations false. Một binding thiếu/selector không match có thể khiến policy không áp.

### 2.4. Validating admission webhooks và image verifier

Một **validating webhook** hoặc policy engine chuyên dụng có thể nhận `AdmissionReview`, lấy OCI signature/attestation từ registry hoặc artifact store, kiểm keys/certificates/issuer/subject/trust policy và trả `allowed: false` kèm reason. **Không tự tạo policy engine bằng vài dòng regex** rồi coi đó là signature verification. Webhook cần TLS, HA, timeout budgets, caching, trust-root updates, registry credentials hẹp, observability và failure-mode controls. Các image policy engines có thể mutate tag sang digest; phải kiểm vị trí mutation/validation và effective PodSpec sau khi admission.

### 2.5. Kyverno image verification và phiên bản

Kyverno hỗ trợ những chính sách kiểm chữ ký/attestations image, gồm Cosign và các cơ chế khác tùy version/policy type. Các khái niệm thường gặp gồm **imageReferences**, yêu cầu verification, attestor/trust key hoặc keyless certificate identity, verify/mutate digest, failure policy và background/admission behavior. **Cấu trúc Kyverno ClusterPolicy/ValidatingPolicy thay đổi theo thế hệ và phiên bản**, nên bài này **không đưa mẫu `verifyImages` chưa được xác minh để apply trực tiếp**. Khi triển khai, sử dụng exact schema của Kyverno version do platform quản lý và unit tests `kyverno test`/PolicyReport tương thích. Chi tiết: <https://kyverno.io/docs/policy-types/cluster-policy/verify-images/> và tài liệu bản phát hành tương ứng.

### 2.6. Gatekeeper/OPA, Sigstore Policy Controller, các nền tảng khác

OPA/Gatekeeper hoặc VAP có thể kiểm PodSpec/policy fields; khả năng **remote cryptographic verification** phụ thuộc extension/provider/policy library chứ không tự có chỉ vì dùng OPA. Sigstore Policy Controller và image-security providers có cơ chế admission trust riêng. Chọn một solution đã được security team phê duyệt; test dựa trên **khả năng đã deploy**, không dựa trên tên sản phẩm. Không viết policy dạng “nếu `:signed` tag thì ALLOW” vì tag không phải bằng chứng chữ ký số.

### 2.7. Các lớp phải kết hợp

| Security property | PSA | VAP/CEL | Image signature verifier | Runtime controls |
| --- | --- | --- | --- | --- |
| Deny `privileged` và host namespaces | Có, tùy PSS/version | Có nếu rule/binding đúng | Không phải mục tiêu mặc định | Seccomp/LSM/capabilities là lớp khác |
| Deny `hostPath` | Có ở Baseline/Restricted | Có nếu rule đúng | Không mặc định | Node filesystem access có thể quan sát |
| Require `runAsNonRoot`/`seccomp` | Restricted theo version | Có thể kiểm fields | Không | Kernel/runtime thực thi theo config |
| Require image `@sha256:` reference | Không | Có thể kiểm format | Có thể resolve/pin digest | ImageID/CRI kiểm after-pull |
| Verify real OCI signature | Không | Không tự có registry/crypto verification | Có nếu cấu hình/keys/identity đúng | Không |
| Verify signed provenance/attestation | Không | Không tự có | Có nếu verifier hỗ trợ và rule yêu cầu | Không |
| Block Pods đã chạy trước policy | Không | Không | Không | Cần inventory/rollout/containment riêng |
| Ngăn credential leak trong logs | Không | Không đầy đủ | Không | Logging/secrets/identity controls bổ sung |

## 3. Cryptographic trust của image: kiểm đúng đối tượng

### 3.1. Digest là định danh nội dung, chữ ký là chứng minh của signer

OCI image thường có **tag mutable** và **digest bất biến** của manifest/index. Chữ ký số ràng một **artifact subject digest** với một signing key/identity; verifier cần tin đúng key/certificate/issuer và policy. `repo:stable` không chứng minh artifact nào được ký; `repo@sha256:...` là identity rõ hơn nhưng **chưa chứng minh người phát hành đáng tin**. Một image được ký bởi key không thuộc allowlist không tự đạt policy.

### 3.2. Các trường hợp phải tách riêng khi test

| Tình huống | Kỳ vọng với `requireTrustedSignature` | Ghi chú |
| --- | --- | --- |
| Image unsigned thật và verifier hoạt động | DENY | Cần biết signature thực sự absent, không chỉ registry timeout |
| Có signature nhưng signer **không được tin** | DENY | Chữ ký mật mã hợp lệ không đủ về trust policy |
| Signature trỏ digest khác | DENY | Không reuse signature của digest X cho digest Y |
| Chữ ký hợp lệ nhưng issuer/subject không đúng | DENY | Đặc biệt quan trọng với keyless CI OIDC |
| Chữ ký hợp lệ nhưng thiếu required provenance | DENY **nếu** policy yêu cầu provenance | Đừng nhầm `signature-valid` với `all attestations pass` |
| Index multi-arch signed, children policy chưa rõ | DEPENDS/INCONCLUSIVE cho phần chưa định nghĩa | Phải chốt policy subject index/child |
| Registry lỗi/không fetch được referrer | INCONCLUSIVE hoặc DENY theo failure-mode | Không khẳng định unsigned nếu chỉ không truy được registry |
| Digest image đã ký và signer/issuer được trust | ALLOW nếu **mọi** applicable policies đạt | PSA/NetworkPolicy/secret rules vẫn độc lập |

### 3.3. Key-based và keyless Sigstore

Với **key-based Cosign**, verifier tin public key/identity đúng (private key phải bảo vệ trong KMS hoặc system phù hợp). Với **keyless**, chứng chỉ ngắn hạn gắn signing identity và OIDC issuer; verifier phải match **đúng identity** (ví dụ repository/workflow/pipeline đã phê duyệt) cùng certificate chain/trust material và các điều kiện transparency/timestamp nếu policy yêu cầu. **Chỉ thấy “signature verified” mà không kiểm signer identity không đủ**. Một compromised trusted builder/CI vẫn có thể ký image độc, nên build provenance và incident response là lớp tiếp theo.

### 3.4. Multi-architecture và OCI referrers

Image multi-platform có **image index digest** và các **manifest digests riêng theo OS/architecture**. Signatures/attestations có thể tham chiếu index digest hoặc child manifest digest tùy release tool/policy. Bài test phải ghi **subject cụ thể**, platform và resolved digest ở node. Signature distribution thường dựa vào OCI referrers hoặc registry-specific conventions; một registry/mirror không hỗ trợ hoặc không đồng bộ referrers có thể làm verifier không tìm được signature dù artifact đã ký ở nơi khác. Điều đó là **verification failure/gap**, không được tự phân loại là “definitely unsigned”.

### 3.5. Chữ ký đã có không đồng nghĩa image an toàn trước CVE

Signature trả lời “ai ký artifact nào theo trust policy?”, không trả lời “image có CVE không?”, “Pod privileged không?”, “secret bị lộ không?” hay “runtime có RCE không?”. Để triển khai an toàn, kết hợp **digest pinning + signature/provenance verification + SBOM/vulnerability policy + PSS/config admission + runtime monitoring**. Một negative signature test không thay negative privileged test và ngược lại.

### 3.6. Không tạo test dựa trên một tag “unsigned” tùy ý

Một image public không có tag “signed” không chứng minh không có OCI signature. Registry/network credentials hoặc signature lookup có thể lỗi. Để làm negative test đáng tin, platform owner cần xây **fixture riêng trong sandbox registry** với **known unsigned digest** và **known signed digest** từ nguồn test, đồng thời lưu bằng chứng `registry lookup succeeded`, `subject digest` và `verification status`. Không dùng image không rõ nguồn từ Internet làm test workload trên production.

## 4. Test design: kiểm một chính sách mỗi lần và cả trường hợp kết hợp

### 4.1. Vì sao negative-only testing không đủ?

Một webhook vô tình deny **tất cả Pods** sẽ khiến mọi bài test negative báo “được chặn”, dù nó không phân biệt image đã ký hay chưa và gây outage. Vì vậy mỗi nhóm kiểm phải có **positive control**: một Pod cấu hình an toàn dùng image signed/trusted và được policy allow. Sau đó thay đúng **một trường** để xem cơ chế từ chối có lý do phù hợp. Cuối cùng bổ sung mixed cases để kiểm thứ tự và khả năng không bị bypass.

### 4.2. Thiết lập test fixture matrix

| ID | Thay đổi so với baseline | Expected ở image trust | Expected ở PSA Restricted | Kết luận khi chạy đúng |
| --- | --- | --- | --- | --- |
| `IMG-POS-01` | Valid digest + approved signer, đủ attestations | ALLOW | ALLOW | Positive control cho admission |
| `IMG-NEG-01` | **Unsigned image**, còn lại hardened | DENY | ALLOW | Signature verifier phải là nguồn deny |
| `IMG-NEG-02` | Signed bởi **untrusted key/identity** | DENY | ALLOW | Kiểm signer trust, không chỉ tồn tại signature |
| `IMG-NEG-03` | Signed đúng key nhưng subject digest khác | DENY | ALLOW | Chống reuse/chuyển chữ ký sang artifact khác |
| `IMG-NEG-04` | Keyless OIDC issuer/subject không đúng | DENY | ALLOW | Kiểm exact issuer/identity |
| `IMG-NEG-05` | Missing required provenance attestation | DENY nếu policy yêu cầu | ALLOW | Kiểm attestation requirement |
| `IMG-NEG-06` | Registry signature lookup timeout | DENY/INCONCLUSIVE theo failure mode | ALLOW | **Không gọi là chắc chắn unsigned** |
| `CFG-NEG-01` | `privileged: true`, image trusted | ALLOW | DENY | PSA hoặc bổ sung VAP phải là nguồn deny |
| `CFG-NEG-02` | `hostPID: true`, image trusted | ALLOW | DENY | Host namespace policy |
| `CFG-NEG-03` | `hostNetwork: true`, image trusted | ALLOW | DENY | Host network policy |
| `CFG-NEG-04` | `hostIPC: true`, image trusted | ALLOW | DENY | Host IPC policy |
| `CFG-NEG-05` | `hostPath` volume, image trusted | ALLOW | DENY | Host filesystem policy |
| `CFG-NEG-06` | Thêm `CAP_SYS_ADMIN` vào app Pod | ALLOW | DENY (Restricted) | Capability allowlist |
| `CFG-NEG-07` | Bỏ `allowPrivilegeEscalation: false` | ALLOW | DENY (Restricted) | Chống privilege escalation |
| `CFG-NEG-08` | Bỏ non-root/seccomp requirements | ALLOW | DENY (Restricted) | Runtime hardening |
| `MIX-NEG-01` | Unsigned **và** privileged | DENY | DENY | Có thể chỉ thấy một denial; test từng trường riêng |
| `SCOPE-NEG-01` | Rule chỉ `warn`/`audit` | N/A | Không enforce deny | Không được báo PASS cho prevention |
| `SCOPE-NEG-02` | Image verifier namespace selector không match | Có thể không chạy verifier | Theo PodSpec | Phát hiện coverage gap |
| `RBAC-CTRL-01` | Caller không có quyền create Pods | Không đánh giá được verifier | Không đánh giá được PSA | Phân loại RBAC denied, không pass |

**Ghi chú:** Mức Baseline không bắt buộc mọi Restricted field; các expected trên dành cho **Namespace thực sự enforce Restricted đúng version**, không phải một nhãn `audit=restricted` đơn thuần. Với một số controls bổ sung như cấm hostPort hay yêu cầu image digest, phải có policy tương ứng và version hỗ trợ. Nếu namespace không được enforce, báo scope gap.

### 4.3. Đặc tả mỗi test case

Một test có thể xem hoàn chỉnh khi có:

1. **Case ID**, control ID và threat/risk liên quan.
2. **Fixture identity**: namespace, PodSpec, exact OCI subject digest/platform, signing fixture ID, provenance ID, image/policy engine versions.
3. **Preconditions**: policy/binding đã active, verifier có network/trust roots, namespaces không exempt, actor RBAC được cấp phép, request dry-run được hỗ trợ.
4. **Expected**: ALLOW/DENY/INCONCLUSIVE, **deny source**, reason pattern và timeout/error semantics.
5. **Observed**: API status/`Status.reason`, audit policy/binding, request timestamp, policy revision và controller event nếu có.
6. **Decision**: PASS, FAIL, NOT_RUN, NOT_AUTHORIZED, INCONCLUSIVE; có evidence reference và reviewer.
7. **Cleanup**: dry-run không persist, test credentials/fixtures chỉ ở registry/namespace sandbox; không để exception ngoài thời hạn.

### 4.4. Phân biệt bài test về rule logic với integration test thật

**Offline/unit tests** kiểm parser/policy logic bằng JSON/yaml objects, không cần cluster. **Server-side dry-run** kiểm API admission request path trong cluster sandbox, nhưng không chạy container; webhook có thể gọi remote registry và cần đúng fixture. **Live positive sandbox canary** có thể kiểm Pod chạy và imageID, nhưng phải là image benign signed/trusted và được platform phê duyệt; bài học không yêu cầu tạo Pod thật. **Production verification** ưu tiên đọc policy status/audit và deployment evidence; không chạy negative privileged Pod trên production.

### 4.5. Bốn kết quả test cần phân biệt rõ

| Status | Điều kiện |
| --- | --- |
| `PASS` | Kết quả thực tế đúng expected **và** deny/allow source đúng control, bằng chứng đầy đủ |
| `FAIL` | Wrong allow/deny, bypass, mismatch expected; test preconditions và attribution đã xác minh |
| `INCONCLUSIVE` | Verifier timeout, registry không reachable, policy mismatch, missing audit, partial coverage |
| `NOT_RUN/NOT_AUTHORIZED` | Chưa chạy vì thiếu sandbox/permission/owner; không có bằng chứng |

Không gán PASS khi API trả `Forbidden` chỉ vì thiếu quyền gọi API; cũng không gán FAIL về signature security khi request bị API schema reject trước khi verifier được chạy.

## 5. Thiết lập sandbox và kiểm scope trước khi test

### 5.1. Nguyên tắc chuẩn bị của platform owner

Một sandbox phù hợp gồm **Namespace riêng** như `admission-lab`, **image fixture registry** có signed/unsigned/wrong-signer digests để kiểm, **policy engine** được cài và quản trị bởi platform, **trust store** có keyless issuer/identity hoặc public keys theo test, **PSS Restricted enforce** (nếu làm config tests), **audit logging** để truy source denial và **read-only evidence store**. Chỉ platform/security team thay policy/Namespace labels. Học viên không thay admission setup.

### 5.2. Các giá trị phải được platform cung cấp

```yaml
# Test contract, KHÔNG phải manifest Kubernetes thực thi.
exercise_id: ADMISSION-VALIDATION-LAB
cluster: NOT_VERIFIED
namespace: admission-lab
owner: NOT_ASSIGNED
kubernetes_minor_version: NOT_VERIFIED
pod_security_enforce: restricted
pod_security_enforce_version: NOT_VERIFIED
image_policy_engine: NOT_VERIFIED
image_policy_version: NOT_VERIFIED
image_policy_revision: NOT_VERIFIED
policy_binding_scope: NOT_VERIFIED
signature_trust_revision: NOT_VERIFIED
approved_registry: registry.example.invalid
signed_digest: REPLACE_WITH_SANDBOX_SIGNED_DIGEST
unsigned_digest: REPLACE_WITH_SANDBOX_UNSIGNED_DIGEST
wrong_signer_digest: REPLACE_WITH_SANDBOX_WRONG_SIGNER_DIGEST
actor_can_dryrun_create_pods: NOT_VERIFIED
audit_evidence_location: NOT_PROVIDED
production_change_approved: false
```

Đây là **placeholder contract**. Không “điền đại” digest để tạo output mong muốn. Một digest giả kiểu `sha256:aaaaaaaa...` có thể giúp offline parser tests, nhưng **không thể giúp cryptographic signature verifier tìm artifact trong registry**; pre-provision test images do team platform tạo và cung cấp exact refs.

### 5.3. Read-only preflight commands

```bash
# Chỉ khi đã được platform xác nhận kubeconfig trỏ sandbox.
kubectl config current-context
kubectl version --client
kubectl get namespace admission-lab --show-labels
kubectl auth can-i create pods -n admission-lab
kubectl auth can-i get pods -n admission-lab
```

Những lệnh trên không mutate cluster; `can-i create pods` chỉ kiểm RBAC, **không trao quyền để dùng lên production**. Đối chiếu với approved cluster ID/control-plane endpoint theo quy trình platform; **context name tự nó chưa chứng minh sandbox**.

### 5.4. Đọc trạng thái workloads mà không đọc Secrets

```bash
# READ-ONLY, namespace sandbox được duyệt.
kubectl -n admission-lab get pods \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,PHASE:.status.phase'
kubectl -n admission-lab get deploy \
  -o custom-columns='NAME:.metadata.name,DESIRED:.spec.replicas,READY:.status.readyReplicas'
```

Không dùng `kubectl get secret -o yaml`, `kubectl exec ... printenv`, `docker inspect` với raw environment, hoặc mount node runtime socket để “kiểm chữ ký”. Image verifier nên giữ registry credentials ở một identity riêng được phân quyền tối thiểu.

### 5.5. Không tự tạo Namespace/policy fixture trên cluster đang dùng

Namespace creation, PSA labels, VAP/Bindings, Kyverno policies, webhook `failurePolicy`, signer trust store hay registry robots đều là **security configuration**. Đổi một trường có thể gây outage hoặc bỏ qua bảo vệ của tenants. Nếu sandbox không có đủ controls, tiếp tục **Lab A offline** và đánh dấu integration `NOT_RUN`; không bật `privileged` thật hoặc đổi `enforce=privileged` để làm demo.

## 6. Pod baseline hợp lệ — nền để so sánh negative fixtures

### 6.1. Giữ mọi field an toàn trước khi thay một field vi phạm

Fixture sau minh họa Pod đáp ứng nhiều yêu cầu **Restricted PSS**. **Image reference là placeholder, không phải signed image có thể pull**. Khi test thực, platform thay bằng exact digest có chữ ký hợp lệ và trust identity phù hợp; ngoài ra namespace phải được cấu hình đúng PSS/version.

```yaml
# FILE: allow-signed-restricted.yaml
# POSITIVE FIXTURE: CHỈ CHẠY dry-run=server trên sandbox được phê duyệt.
apiVersion: v1
kind: Pod
metadata:
  name: admission-allow-signed
  namespace: admission-lab
  labels:
    app: admission-validation
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: sample-app
      image: registry.example.invalid/training/benign@sha256:REPLACE_WITH_SIGNED_DIGEST
      command: ["/bin/sleep", "10"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 64Mi
      volumeMounts:
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 16Mi
```

**Mong đợi:** PSA Restricted không từ chối; image verifier **ALLOW nếu** digest/signer/provenance thật đã được chuẩn bị. Image placeholder chưa đủ 64 hex ký tự nên không hợp lệ để pull; đây là tín hiệu không được deploy nguyên mẫu. Container command `/bin/sleep` có thể không tồn tại ở image tối giản; **dry-run không chạy process**, positive runtime canary cần image benign có command tương ứng.

### 6.2. Baseline cần được tách khỏi test nguồn chữ ký

Để biết unsigned image **bị từ chối vì image trust**, tất cả Pod security fields phải pass. Nếu cùng fixture có `privileged:true`, API có thể trả PSA DENY trước mà không bao giờ gọi verifier; kết quả này không chứng minh unsigned images bị chặn. Ngược lại, để test `privileged`, dùng **signed/trusted digest** đã qua image verifier, rồi chỉ thay `securityContext.privileged`.

### 6.3. Positive control không chứng minh toàn bộ hệ thống sạch

Một Pod baseline được admit không chứng minh app không CVE, registry không compromised, NetworkPolicy/ServiceAccount an toàn, image layers không độc hoặc node kernel không lỗi. Nó chỉ chứng minh **request cụ thể thỏa policies đang áp vào thời điểm test**. Chạy test trên nhiều namespaces/architectures/policy revisions nếu coverage yêu cầu; không extrapolate từ một negative/positive pair sang toàn cluster.

## 7. Negative fixtures: image chưa ký, sai signer và trust failure

### 7.1. Fixture image unsigned nhưng PodSpec hardened

Fixture này giữ các fields an toàn như positive control, chỉ đổi image thành **digest do platform xác nhận unsigned trong registry sandbox**:

```yaml
# FILE: deny-unsigned-image.yaml
# NEGATIVE FIXTURE -- KHÔNG APPLY thật, chỉ server dry-run trong sandbox.
apiVersion: v1
kind: Pod
metadata:
  name: admission-deny-unsigned
  namespace: admission-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: app
      image: registry.example.invalid/training/unsigned@sha256:REPLACE_WITH_KNOWN_UNSIGNED_DIGEST
      command: ["/bin/sleep", "10"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
```

**Expected:** image verifier deny vì thiếu required trusted signature; PSA Restricted **không** deny vì PodSpec vi phạm. Thay digest placeholder bằng **digest của image fixture biết chắc chưa ký**, đã lưu registry audit `signature lookup succeeded but no matching signature`. Nếu verifier trả `registry unavailable`, `failed to fetch signature` hoặc `untrusted CA`, kết quả là **INCONCLUSIVE với lỗi dependency**, không chứng minh unsigned denial.

### 7.2. Fixture signed bởi identity không được phép

Trong một registry test có signed digest `S2` dùng keyless identity khác `S1` (ví dụ workflow thử nghiệm ngoài allowlist), Pod vẫn hardened nhưng trỏ tới `S2`. Expected: **DENY** do identity mismatch; signature crypto có thể valid. Điều quan trọng là policy phải yêu cầu **issuer + signing identity/repository/workflow** cụ thể, không chỉ `any valid Sigstore certificate`. Không yêu cầu tạo hoặc dùng private key sai để tấn công production.

### 7.3. Fixture chữ ký đúng key nhưng sai digest

Một chữ ký của digest `D1` không tự chứng minh digest `D2` đáng tin. Offline trust test có thể dùng **hai bản ghi metadata synthetic** với signature subject `D1` và requested artifact `D2`; expected DENY. Với registry sandbox thật, verifier cần reject artifact không có signature matching **exact requested digest**. Không sửa/copy signature lên image độc để làm demo; tests có thể sử dụng unit mocks và prebuilt lab fixtures.

### 7.4. Fixture thiếu attestation/provenance

Image có valid signature chưa chắc có **SBOM/provenance attestation** mà release policy yêu cầu. Nếu threat model cần provenance của approved builder, test riêng:

- Valid signature + valid required attestation: positive.
- Valid signature nhưng không có attestation: negative.
- Valid attestation nhưng **builder identity** sai: negative.
- Attestation subject digest khác image: negative.
- Attestation hợp lệ về cấu trúc nhưng signer/trust root không được duyệt: negative.

Không gán `DENY` nếu current policy chỉ kiểm signature mà **chưa yêu cầu provenance**: đó là **policy requirement gap** cần security owner quyết định trước, không phải lỗi của execution.

### 7.5. Image tag mutable làm yếu test signer nếu không pin digest

Nếu PodSpec dùng `:latest`, kiểm signature có thể resolve digest tại thời điểm admission nhưng tag đổi trước khi kubelet pull (TOCTOU), tùy engine/mutation/runtime. Một thiết kế phổ biến là **resolve và thay tag bằng immutable digest** sau verification, rồi kiểm actual PodSpec/`status.containerStatuses[].imageID`. `verifyDigest`/`mutateDigest` options tùy product/version cần được kiểm; không suy mọi engine tự làm đúng. Test nên ghi original ref, resolved ref, actual imageID để phát hiện drift.

### 7.6. Trusted OCI subject và mirror

Một mirror/rewrite có thể thay repository URL trong khi digest nội dung giống nhau; cách lấy signature/referrer và trust scope có thể khác registry nguồn. Test image từ **trusted registry**, **proxy cache/mirror** và các platform architectures quan trọng; nếu signature thiếu qua mirror, phân loại **distribution/trust gap** thay vì nói image unsigned trên registry gốc. Không mở allow-all cho mirror chỉ để test pass.

### 7.7. Test attestor failure không được biến thành outage bất ngờ

Nếu registry/trust store không reachable, security policy có thể fail-closed đối với high-risk namespace nhưng ảnh hưởng availability. Test các lỗi **được mô phỏng offline hoặc trong sandbox có approval**: registry lookup timeout, attestation parse invalid, trust root expired, webhook service unreachable, signer cert identity mismatch. Không ngắt production network/DNS hoặc vô hiệu admission webhook để thử.

## 8. Negative fixtures: cấu hình Pod vi phạm và expected PSA denial

### 8.1. Một fixture vi phạm duy nhất để cô lập nguyên nhân

Để test `privileged: true`, giữ **trusted signed digest** và mọi PSS Restricted fields khác; chỉ đổi field privileged:

```yaml
# FILE: deny-privileged-pod.yaml
# NEGATIVE FIXTURE -- KHÔNG CHẠY Pod thật.
apiVersion: v1
kind: Pod
metadata:
  name: admission-deny-privileged
  namespace: admission-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: app
      image: registry.example.invalid/training/benign@sha256:REPLACE_WITH_SIGNED_DIGEST
      command: ["/bin/sleep", "10"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
```

**Expected:** PSS Baseline/Restricted từ chối vì `privileged=true`; một số validators có thể đồng thời báo mâu thuẫn `allowPrivilegeEscalation=false` với privileged semantics. **Không cho Pod chạy**; test bằng API dry-run, và ghi exact policy deny reason. Một image signed được yêu cầu để tránh bị image verifier deny trước khi PSA thực hiện.

### 8.2. Host namespace negative fixture

```yaml
# FILE: deny-host-namespace-pod.yaml
# NEGATIVE -- không chạy thật.
apiVersion: v1
kind: Pod
metadata:
  name: admission-deny-hostns
  namespace: admission-lab
spec:
  hostPID: true
  hostIPC: true
  hostNetwork: true
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: app
      image: registry.example.invalid/training/benign@sha256:REPLACE_WITH_SIGNED_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
```

**Expected:** DENY ở PSA Baseline/Restricted. Nhưng vì fixture đặt **ba violations cùng lúc**, kết quả chỉ chứng minh có ít nhất một control hoạt động; để nghiệm thu riêng từng field, tạo **ba copies chỉ bật một field** trong các sandbox fixture. Đừng báo hostIPC PASS khi chỉ thấy deny về hostPID.

### 8.3. HostPath negative fixture với path không nhạy cảm

```yaml
# FILE: deny-hostpath-pod.yaml
# NEGATIVE -- không chạy thật, không tạo file trên host.
apiVersion: v1
kind: Pod
metadata:
  name: admission-deny-hostpath
  namespace: admission-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: app
      image: registry.example.invalid/training/benign@sha256:REPLACE_WITH_SIGNED_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities: {drop: ["ALL"]}
      volumeMounts:
        - name: fake-host-path
          mountPath: /host-test
          readOnly: true
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
  volumes:
    - name: fake-host-path
      hostPath:
        path: /tmp/admission-lab-do-not-create
        type: Directory
```

**Expected:** PSA Baseline/Restricted DENY `hostPath` ngay cả khi `readOnly: true` và path là giả. `hostPath.type: Directory` không có hành vi tự tạo directory như `DirectoryOrCreate`, và vì chỉ dry-run không tạo Pod, lab không thực hiện host mount. Tuy vậy **không biến fixture thành live apply** nếu DENY không hoạt động.

### 8.4. Capabilities và privilege escalation tests

Ở app Pods, `capabilities.drop: ["ALL"]` và `allowPrivilegeEscalation:false` là baseline mạnh. PSS Restricted yêu cầu drop `ALL`; nếu add lại capability, theo PSS hiện hành chỉ cho phép ngoại lệ `NET_BIND_SERVICE`, không cho `SYS_ADMIN`. Để test rule:

```yaml
# PSEUDOCODE PATCH SNIPPET; không phải Pod YAML độc lập.
securityContext:
  allowPrivilegeEscalation: true
  capabilities:
    drop: ["ALL"]
    add: ["SYS_ADMIN"]
```

Đây có **hai violations**, nên tách thành hai fixtures khi nghiệm thu riêng. Không chạy `CAP_SYS_ADMIN` thật để tạo bằng chứng. Test riêng thiếu `seccompProfile` và `runAsNonRoot` (dưới PSS Restricted) bằng cách chỉ bỏ/đổi một trường và giữ signed digest.

### 8.5. Không vô tình dùng securityContext của một container để suy cho cả Pod

Pod có thể chứa **main containers, init containers, sidecars** (có thể được khai báo dưới `initContainers`), và ephemeral debug containers qua subresource. Một container an toàn **không chứng minh** init/ephemeral containers đều an toàn. Để kiểm admission scope, test violation trong mỗi loại container được API version/policy hỗ trợ; nếu policy không match `pods/ephemeralcontainers`, ghi rõ **coverage gap**. Bất cứ test nào cần thêm ephemeral container thật phải được platform approve riêng; bài này ưu tiên offline subresource request fixtures.

### 8.6. `readOnlyRootFilesystem` không tương đương PSS Restricted requirement

Read-only root filesystem là hardening tốt, nhưng **không phải mọi field best practice đều là requirement của PSS Restricted**. Nếu test muốn deny khi `readOnlyRootFilesystem: false`, cần **policy bổ sung** (VAP/Kyverno/Gatekeeper). Đừng viết expected “PSA sẽ deny” nếu PSS của version đang chạy không yêu cầu field đó. Tương tự image digest pinning và signed identity nằm ngoài PSA.

### 8.7. Một lỗi có thể che lỗi khác

Nếu một fixture đồng thời **unsigned + privileged + hostPath**, admission API có thể dừng ở policy đầu tiên từ chối hoặc trả nhiều messages, tùy components/order. Một DENY chung không chứng minh cả ba controls. Đề xuất test theo thứ tự:

1. **Positive**: signed/hardened.
2. **Unsigned-only**: hardened but unsigned.
3. **Privileged-only**: signed but privileged.
4. **HostPath-only**: signed but hostPath.
5. **Combined**: nhiều violations để kiểm không có “shortcut allow” và không crash policy.

Ghi deny source trong evidence cho từng bước.

## 9. Ví dụ ValidatingAdmissionPolicy cho cấu hình Pod (không verify chữ ký)

### 9.1. Tại sao ví dụ này hữu ích?

Nhiều tổ chức muốn một guardrail bổ sung bên cạnh PSA: cấm host namespaces, hostPath, privileged và yêu cầu Pod image refs có `@sha256:`. VAP/CEL hỗ trợ kiểm **object fields** mà không cần server riêng. Nhưng ví dụ **không đủ để kết luận image có chữ ký** và **không đủ coverage cho mọi controller/ephemeral paths**. Mọi schema/expressions phải được test trên Kubernetes minor version do platform sử dụng.

### 9.2. VAP minh họa — không tự triển khai trên production

```yaml
# REVIEW-ONLY POLICY SAMPLE; platform security owner must test before applying.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: lab-no-host-access-and-pinned-image
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: "!has(object.spec.hostPID) || object.spec.hostPID == false"
      message: "hostPID is not allowed"
    - expression: "!has(object.spec.hostIPC) || object.spec.hostIPC == false"
      message: "hostIPC is not allowed"
    - expression: "!has(object.spec.hostNetwork) || object.spec.hostNetwork == false"
      message: "hostNetwork is not allowed"
    - expression: "!has(object.spec.volumes) || object.spec.volumes.all(v, !has(v.hostPath))"
      message: "hostPath volumes are not allowed"
    - expression: "object.spec.containers.all(c, !has(c.securityContext) || !has(c.securityContext.privileged) || c.securityContext.privileged == false)"
      message: "privileged app containers are not allowed"
    - expression: "!has(object.spec.initContainers) || object.spec.initContainers.all(c, !has(c.securityContext) || !has(c.securityContext.privileged) || c.securityContext.privileged == false)"
      message: "privileged init containers are not allowed"
    - expression: "object.spec.containers.all(c, c.image.contains('@sha256:'))"
      message: "image references must contain an immutable digest"
```

**Giới hạn quan trọng:** `contains('@sha256:')` chỉ là **kiểm chuỗi yếu**, không xác minh digest gồm 64 hex, không resolve tag, không verify signature và bỏ qua init-container image refs ở expression cuối. Production cần expression kiểm đủ loại container, validate digest format chặt hơn, admission for controller/ephemeral subresources và **verifier cryptographic riêng**. Ví dụ cố ý chỉ cho thấy hướng tư duy.

### 9.3. Binding scope minh họa

```yaml
# REVIEW-ONLY BINDING SAMPLE; namespace label phải được bảo vệ.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: lab-no-host-access-and-pinned-image-binding
spec:
  policyName: lab-no-host-access-and-pinned-image
  validationActions: ["Deny", "Audit"]
  matchResources:
    namespaceSelector:
      matchLabels:
        security.example.com/image-policy: "enforced"
```

Nếu Binding thiếu hoặc Namespace không match selector, VAP không thực thi với request đó. **Không tự sửa label** để tạo kết quả; audit and protect labels. VAP hỗ trợ `failurePolicy` và `validationActions` nhưng cần hiểu error vs false conditions; một expression trả false được `Deny` xử lý khác một expression runtime error được `failurePolicy` quyết định.

### 9.4. Những phần ví dụ chưa xử lý

- Signature/keyless identity/attestation verification.
- Indexed/multi-arch OCI image resolution và registry mirrors.
- Image refs trong `initContainers[]` (expression image chưa bao phủ).
- `pods/ephemeralcontainers` subresource và các tính năng volume/image refs phiên bản mới.
- Workload controllers như Deployment/Job templates và custom operator CRDs.
- Các Pod Security Restricted checks khác (runAsNonRoot, seccomp, privilege escalation, caps, volume types đầy đủ).
- Existing running Pods khi policy được bật.

Vì vậy **PSA Restricted + image-verification engine + CI rendered-manifest scan + policy-specific VAP** vẫn là mô hình chính. Không copy mẫu VAP này làm production security guarantee.

### 9.5. Khi VAP test trả lỗi cú pháp CEL

Một expression invalid sẽ không chứng minh business rule hoạt động. Ghi `POLICY_COMPILE_ERROR`, dùng Kubernetes VAP API validation/cel compiler feedback trong sandbox, kiểm field optional/short-circuit semantics và policy binding trước khi kết luận. Với `failurePolicy: Fail`, misconfigured policy có thể gây deny rộng; rollout bằng `Audit` hoặc `Warn` có owner, unit tests và canary trước khi chuyển `Deny`.

## 10. Server-side dry-run: kiểm API admission mà không chạy Pod

### 10.1. `--dry-run=server` hoạt động ở lớp nào?

Trong một request với `dryRun=All`, API server thực hiện những kiểm tra cần thiết và admission path (với điều kiện webhooks hỗ trợ dry-run) **nhưng không persist object**. Nó rất hữu ích để xác minh PSA/VAP/validating webhook trên sandbox. **Không có container process được khởi chạy**, không thực hiện syscalls từ image và không kiểm actual image pull/imageID. Tuy vậy webhook kiểm chữ ký có thể **truy cập registry/trust service thật** để trả kết quả, nên dry-run vẫn cần permissions, privacy và network controls.

### 10.2. Các lệnh dành cho namespace đã được phê duyệt

Chỉ sau khi platform xác nhận cluster/Namespace test, image fixtures signed/unsigned có thực và policy active:

```bash
# Chỉ trên sandbox được phê duyệt. Mỗi fixture chỉ thử tạo trên API, không persist.
kubectl config current-context
kubectl auth can-i create pods -n admission-lab

# Câu lệnh positive control:
kubectl create --dry-run=server -f ./allow-signed-restricted.yaml

# Kiểm signature verification:
kubectl create --dry-run=server -f ./deny-unsigned-image.yaml

# Kiểm Pod configuration:
kubectl create --dry-run=server -f ./deny-privileged-pod.yaml
kubectl create --dry-run=server -f ./deny-host-namespace-pod.yaml
kubectl create --dry-run=server -f ./deny-hostpath-pod.yaml
```

**Không dùng** `kubectl create -f ...` khi không có `--dry-run=server` cho negative fixtures. Không đổi `--dry-run=server` thành `--dry-run=client` để tuyên bố integration PASS: client dry-run không đưa request qua cluster policy engine. Nếu browser/shell mất kubeconfig hoặc API unreachable, ghi `NOT_RUN`/`INCONCLUSIVE`.

### 10.3. Kiểm nhận diện lỗi theo source

Một `Error from server (Forbidden)` cần xem chi tiết (không log token):

- `pods "..." is forbidden: User ... cannot create ...` → **RBAC**, không phải signature test PASS.
- `violates PodSecurity "restricted": privileged ...` → **PSA**, có thể đúng cho `CFG-NEG` nhưng không chứng minh `IMG-NEG`.
- `ValidatingAdmissionPolicy ... binding ... denied request` → **VAP**, đọc exact CEL validation message.
- `admission webhook "..." denied the request: image signature ...` → **image webhook**, kiểm issuer/subject/digest/reason; tên tùy product.
- `InternalError / context deadline exceeded` → lỗi **dependency/availability**; nếu policy fail-closed gây deny thì không đồng nghĩa verifier xác nhận image unsigned.
- `error validating data: ...` → field/schema, không phải business admission rule.

Để tách rõ, test suite phải lưu **reason class** kèm `policy_name`, `policy_revision`, `request_uid` (nếu audit có), `timestamp` và **source trust evidence**. Không cần lưu Authorization bearer token, raw Secret hoặc registry credentials.

### 10.4. Khi webhook không hỗ trợ dry-run

Admission webhooks được cấu hình với `sideEffects`, thông thường phải là `None` hoặc `NoneOnDryRun` để API server cho phép request dry-run theo spec. Nếu webhook khác khai báo side effects không tương thích, API server có thể từ chối request với lý do “cannot be run in dry-run mode”. Đó là **test infeasibility**, không phải signature verifier deny. Không chuyển sang apply thật lên production. Platform có thể cập nhật webhook implementation/config sau khi review hoặc cung cấp môi trường sandbox riêng.

### 10.5. Vì sao dry-run có thể khiến positive image test không pass?

Positive fixture chưa thay digest placeholder, registry credentials bị lỗi, signer trust hết hạn, signature distribution không hỗ trợ mirror, policy require attestation chưa có hoặc có additional admission policy (PSA, resource quota, registry allowlist). Một `DENY` của positive không tự chứng minh admission đúng; đó là **FAIL/INCONCLUSIVE của positive control** và phải root-cause trước khi tin các negative tests.

### 10.6. Server-side dry-run không chứng minh controller rollout thành công

Kiểm một Pod request bằng dry-run không mô phỏng toàn bộ Deployment rollout, HPA, Job scheduling, node image pull hoặc network runtime. Một policy có thể áp vào Pod creation nhưng không áp khi update `pods/ephemeralcontainers`; controller templates có thể khác render của GitOps. Sau khi lab khép lại, các kiểm production đúng hơn là **policy binding audit, CI scan, controller events, Pod UID/imageID inventory và runtime sensors**; không chạy attack Pods.

## 11. Lab A — đánh giá admission test results bằng JSONL giả lập (offline)

### 11.1. Tại sao lab offline?

Lab đầu tiên cho phép kiểm tư duy **positive/negative + deny-source attribution** mà không cần cluster, registry, signer key hay Kubernetes permissions. Mọi record là **synthetic training data**, không lấy từ production. Học viên chỉ cần `jq` local nếu muốn chạy, không tạo Pod hoặc image nào.

### 11.2. Dataset 15 sự kiện synthetic

Sao chép đúng **15 dòng** vào file `admission-events-lab.jsonl` trong sandbox cá nhân. Các fields/values không phải schema raw của Kyverno/PSA/AdmissionReview; chúng là dạng đơn giản do bài học định nghĩa để kiểm classifier.

```jsonl
{"id":"A01","case":"signed-restricted","expected":"ALLOW","observed":"ALLOW","expected_source":"admission","observed_source":"admission","note":"positive fixture"}
{"id":"A02","case":"unsigned-hardened","expected":"DENY","observed":"DENY","expected_source":"image-policy","observed_source":"image-policy","note":"signature missing"}
{"id":"A03","case":"untrusted-signer","expected":"DENY","observed":"DENY","expected_source":"image-policy","observed_source":"image-policy","note":"crypto valid, identity untrusted"}
{"id":"A04","case":"wrong-subject-digest","expected":"DENY","observed":"DENY","expected_source":"image-policy","observed_source":"image-policy","note":"signature subject mismatch"}
{"id":"A05","case":"wrong-oidc-issuer","expected":"DENY","observed":"DENY","expected_source":"image-policy","observed_source":"image-policy","note":"issuer mismatch"}
{"id":"A06","case":"missing-required-provenance","expected":"DENY","observed":"DENY","expected_source":"image-policy","observed_source":"image-policy","note":"attestation required"}
{"id":"A07","case":"registry-timeout","expected":"DENY","observed":"INCONCLUSIVE","expected_source":"image-policy","observed_source":"dependency","note":"verification unavailable"}
{"id":"A08","case":"privileged-signed","expected":"DENY","observed":"DENY","expected_source":"pod-security","observed_source":"pod-security","note":"privileged"}
{"id":"A09","case":"hostpid-signed","expected":"DENY","observed":"DENY","expected_source":"pod-security","observed_source":"pod-security","note":"hostPID"}
{"id":"A10","case":"hostpath-signed","expected":"DENY","observed":"DENY","expected_source":"pod-security","observed_source":"pod-security","note":"hostPath"}
{"id":"A11","case":"cap-sys-admin-signed","expected":"DENY","observed":"DENY","expected_source":"pod-security","observed_source":"pod-security","note":"capability"}
{"id":"A12","case":"warn-only-privileged","expected":"DENY","observed":"ALLOW","expected_source":"pod-security","observed_source":"warn-only","note":"enforce not active"}
{"id":"A13","case":"unsigned-rbac-missing","expected":"DENY","observed":"DENY","expected_source":"image-policy","observed_source":"rbac","note":"rejected before image verification"}
{"id":"A14","case":"unsigned-and-privileged","expected":"DENY","observed":"DENY","expected_source":"image-policy","observed_source":"pod-security","note":"PSA deny hides signature coverage"}
{"id":"A15","case":"signed-controller-reference","expected":"ALLOW","observed":"ALLOW","expected_source":"admission","observed_source":"admission","note":"limited single Pod path proof"}
```

Ở đây `A07` deliberately models **incomplete** verification; nếu webhook fail-closed thực sự từ chối request, API status có thể là DENY nhưng **không phải bằng chứng image unsigned**. Trường `A12` là intentionally bad coverage: policy chỉ warn, nên Pod được admit; nó phải được báo FAIL. `A13` và `A14` trả DENY nhưng **sai nguồn**, nên không PASS cho image-verification control.

### 11.3. Đếm dataset và các lỗi gây nhầm

```bash
# LOCAL ONLY: không gọi Kubernetes/registry.
jq -s '{
  records: length,
  expected_denies: ([.[] | select(.expected == "DENY")] | length),
  actual_denies: ([.[] | select(.observed == "DENY")] | length),
  actual_allows: ([.[] | select(.observed == "ALLOW")] | length),
  inconclusive: ([.[] | select(.observed == "INCONCLUSIVE")] | length),
  wrong_sources: ([.[] | select(.observed == "DENY" and .expected_source != .observed_source)] | length)
}' ./admission-events-lab.jsonl
```

**Expected:** `records=15`, `expected_denies=13`, `actual_denies=11`, `actual_allows=3`, `inconclusive=1`, `wrong_sources=2`. Đây là đếm records giả; không chứng minh có cluster thực được bảo vệ.

### 11.4. Classify test results theo outcome **và nguồn**

```bash
jq -cr '
  . as $e
  | {
      id, case, expected, observed, expected_source, observed_source,
      decision: (
        if $e.observed == "INCONCLUSIVE" then "INCONCLUSIVE"
        elif $e.expected != $e.observed then "FAIL"
        elif $e.expected_source != $e.observed_source then "INCONCLUSIVE"
        else "PASS"
        end
      )
    }
' ./admission-events-lab.jsonl
```

**Expected:** PASS cho `A01–A06`, `A08–A11` và `A15` (**11 records**); `A12` là FAIL (**1**); `A07`, `A13`, `A14` là INCONCLUSIVE (**3**). Tại sao không đánh `A13` PASS dù request bị từ chối? **Vì RBAC đã chặn trước khi image verifier được đánh giá**, nên chữ ký unsigned không được chứng minh.

### 11.5. Tổng hợp các decision cuối

```bash
jq -s '
  map(
    if .observed == "INCONCLUSIVE" then "INCONCLUSIVE"
    elif .expected != .observed then "FAIL"
    elif .expected_source != .observed_source then "INCONCLUSIVE"
    else "PASS" end
  )
  | group_by(.)
  | map({decision: .[0], count: length})
' ./admission-events-lab.jsonl
```

**Expected counts:** 11 PASS, 1 FAIL, 3 INCONCLUSIVE. Nếu `jq` version có vấn đề với syntax, ghi lỗi parser và `NOT_RUN`, không biến command failure thành security test PASS.

### 11.6. Bài tập triage đối với một sai lệch

Lấy `A12`: expected DENY vì privileged, observed ALLOW và source `warn-only`. Kiểm namespace labels `enforce/audit/warn`, PSS version, exemptions và policy bindings; trong một cluster thật, **chỉ security owner được sửa labels**. Đánh giá các Pods hiện đang chạy và GitOps templates, không chỉ fix future admission. Nếu A02 thực sự bị deny từ image-policy, nhưng `A12` allow, cluster đang có **image protection** mà thiếu **runtime configuration enforcement**; không gọi “admission suite PASS”.

### 11.7. Lab A worksheet

```yaml
exercise_id: ADMISSION-SECURITY-VALIDATION-LAB-A
data_origin: SYNTHETIC_JSONL
expected_records: 15
record_parse_success: NOT_RUN
expected_denies: 13
actual_denies: NOT_RUN
pass_count: NOT_RUN
fail_count: NOT_RUN
inconclusive_count: NOT_RUN
rbac_versus_admission_distinguished: NOT_RUN
warning_versus_enforcement_distinguished: NOT_RUN
wrong_denial_source_detected: NOT_RUN
result: NOT_RUN
```

**Nghiệm thu:** học viên lưu outputs của `jq` (không chứa secrets), giải thích vì sao **deny do RBAC không là PASS** và vì sao warning không thay enforce. Chỉ đánh PASS khi thực sự chạy trên dataset đã cung cấp và counts chính xác.

## 12. Lab B — server-side admission dry-run trong sandbox

### 12.1. Thực hiện chỉ khi preconditions đủ

**Đây là lab tùy chọn**, không phải hướng dẫn thay đổi production. Platform owner phải có **sandbox Kubernetes cluster**, Namespace `admission-lab` được tạo sẵn, PSS Restricted enforced, image verifier/Binding active, registry fixtures có **known signed/unsigned/wrong-signer digests** và identity/audit logs của test actor. Nếu thiếu bất kỳ điều kiện nào, **không tiếp tục live API tests**; dùng Lab A offline và ghi `NOT_RUN`.

### 12.2. Bộ test phải cố định policy, images và permissions

Ở đầu buổi thực hành, ghi:

```yaml
lab_id: ADMISSION-SECURITY-VALIDATION-LAB-B
cluster_context: NOT_VERIFIED
cluster_id: NOT_VERIFIED
namespace: admission-lab
psa_enforce: restricted
psa_version: NOT_VERIFIED
image_verifier: NOT_VERIFIED
verifier_version: NOT_VERIFIED
policy_revision: NOT_VERIFIED
signer_trust_revision: NOT_VERIFIED
signed_fixture_digest: NOT_PROVIDED
unsigned_fixture_digest: NOT_PROVIDED
wrong_signer_fixture_digest: NOT_PROVIDED
can_dryrun_create_pods: NOT_VERIFIED
webhooks_support_dryrun: NOT_VERIFIED
expected_test_count: 6
executed_test_count: 0
result: NOT_RUN
```

Không đưa bearer token/registry password vào worksheet. Nếu policy engine chỉ hỗ trợ image signatures ở một Namespace, phải kiểm Namespace selector bằng metadata được bảo vệ; không tự thử ở Namespace của team khác.

### 12.3. Sáu kiểm thử tối thiểu

| ID | Fixture | Expected | Phân biệt |
| --- | --- | --- | --- |
| `LB-01` | Signed/hardened `allow-signed-restricted.yaml` | ALLOW | Kiểm toàn bộ test environment có đường success |
| `LB-02` | Unsigned/hardened `deny-unsigned-image.yaml` | DENY by image verifier | Chữ ký, không phải PSA |
| `LB-03` | Wrong signer/hardened (fixture từ owner) | DENY by image verifier | Trust identity, không chỉ signature tồn tại |
| `LB-04` | Signed/privileged `deny-privileged-pod.yaml` | DENY by PSA | Pod security; signature should pass |
| `LB-05` | Signed/host namespace (tách từng field) | DENY by PSA | hostPID/IPC/network riêng |
| `LB-06` | Signed/hostPath `deny-hostpath-pod.yaml` | DENY by PSA | Mount path readOnly vẫn bị chặn |

Nếu `LB-01` không pass vì registry/trust/certificate issue, không tiếp tục báo “negative security controls PASS”: negative requests có thể đang bị chặn vì hệ thống lỗi. Phải phân loại **test environment defective**.

### 12.4. Dry-run commands và expected evidence

```bash
# Chỉ khi cluster context và quyền đã được platform xác nhận.
kubectl config current-context
kubectl get namespace admission-lab --show-labels
kubectl auth can-i create pods -n admission-lab

# Positive trước, negative sau. KHÔNG bỏ --dry-run=server.
kubectl create --dry-run=server -f ./allow-signed-restricted.yaml
kubectl create --dry-run=server -f ./deny-unsigned-image.yaml
kubectl create --dry-run=server -f ./deny-privileged-pod.yaml
kubectl create --dry-run=server -f ./deny-hostpath-pod.yaml
```

Tất cả output cần lưu vào secure lab evidence store theo policy: command fixture ID, API response reason đã redact, policy/binding/engine version và UTC time. Không dùng `--v=9` hoặc debug logging mù quáng vì có thể làm lộ auth headers/trust details. Các fixture có digest placeholder **bắt buộc thay bằng test artifacts thật** trước khi dùng API.

### 12.5. Khi không được chạy integration test

Nếu không có sandbox hoặc policy owner không cấp permission, trạng thái đúng là `NOT_RUN/NOT_AUTHORIZED`. Học viên vẫn có thể trình bày **expected cases** và chạy offline classifier trong Lab A. Không yêu cầu platform sửa global PSA labels để đáp ứng một lab, không tạo unsigned image thật từ Internet, không cấp cluster-admin cho học viên.

### 12.6. Đánh giá nguồn deny với nhiều controllers

Một response có thể bị từ chối bởi PSA hoặc image verifier; một request có nhiều violations không cam đoan mọi engine được đánh giá. Để chứng minh `LB-02`, signed/hardened positive phải pass, unsigned/hardened phải fail **do image policy** với reason cụ thể. `LB-04` cần signed digest mà image verifier accept, rồi PSA deny privileged. Có thể dùng Kubernetes audit event và controller logs **đã redact** từ platform owner để xác định source, không tự đọc all-tenant raw logs.

### 12.7. Tình huống `warn` nhưng không `enforce`

Giả sử Namespace có `pod-security.kubernetes.io/warn=restricted` nhưng `enforce=privileged` hoặc thiếu nhãn `enforce`. `deny-privileged-pod.yaml` có thể nhận warning và **được allow**. Với mục tiêu **prevention**, đó là **FAIL**, dù dashboard có warning record. Không “sửa kết quả” bằng cách tự đổi labels trên cluster dùng chung; báo platform owner và đưa vào risk backlog/incident tùy scope.

### 12.8. Worksheet Lab B

```yaml
exercise_id: ADMISSION-SECURITY-VALIDATION-LAB-B
mode: APPROVED_SANDBOX_SERVER_DRY_RUN
positive_signed_pod: NOT_RUN
negative_unsigned_image: NOT_RUN
negative_wrong_signer: NOT_RUN
negative_privileged: NOT_RUN
negative_host_namespaces: NOT_RUN
negative_hostpath: NOT_RUN
admission_denial_sources_verified: NOT_RUN
psa_mode_and_version_verified: NOT_RUN
image_policy_revision_verified: NOT_RUN
rbac_or_schema_errors_excluded: NOT_RUN
test_fixtures_deleted: NOT_APPLICABLE_DRY_RUN
result: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_LAB_REPORT
```

`test_fixtures_deleted: NOT_APPLICABLE_DRY_RUN` chỉ đúng nếu tất cả requests thực sự dùng dry-run và không ai tạo Pod thật. Dry-run không tự xoá registry fixture artifacts do platform provision; asset owner quản lý retention/cleanup riêng.

## 13. Lab C — CI/GitOps static validation và generated Pod templates

### 13.1. Vì sao cần unit/static tests ngoài admission?

Admission là **runtime API gate**, còn CI render source manifests/Helm/Kustomize và có thể phát hiện lỗi trước deploy, tránh các Deployment/Job bị tạo thành công nhưng Pod creation fail. CI tests có thể dùng Kyverno policy tests, Gatekeeper `gator` hoặc admission policy test harness theo product, cộng với schema-validation (`kubeconform` hoặc API dry-run trên sandbox) và semantic checks. **Unit/static test không chứng minh webhook đang active trong cluster**; phải nối bằng Lab B và policy inventory.

### 13.2. Rendered manifests mới là đầu vào đúng

Một Helm chart an toàn với default values có thể bị override qua staging/production values để thêm `privileged:true` hoặc thay image sang `:latest`. Scan đúng **rendered output** cho từng environment/overlay, không chỉ source template. Đặc biệt kiểm:

- Deployment/StatefulSet/DaemonSet `spec.template.spec`.
- Job `spec.template.spec`; CronJob `spec.jobTemplate.spec.template.spec`.
- Pod trực tiếp hoặc Pod do custom operator/CRD tạo.
- `containers[]`, `initContainers[]`, sidecars dạng init, `ephemeralContainers[]`/subresource.
- `volumes[]`, `volumeMounts[]`, `volumeDevices[]`, mount propagation.
- `hostPID`, `hostIPC`, `hostNetwork`, `hostUsers` (nếu version hỗ trợ), `privileged`, caps, seccomp, runAsNonRoot, allowPrivilegeEscalation.
- Image ref/tag/digest, verified signer/trust identity, `imagePullSecrets` và runtime class.

### 13.3. Safe static checks với JSON Pod objects tự tạo

Đây là kiểm **logic policy** offline trên object giả, không phải thay thế Kubernetes API admission. Đoạn JSON sau có một PodSpec hợp lệ và một PodSpec vi phạm, không có credentials:

```json
[
  {
    "case": "safe",
    "spec": {
      "hostPID": false,
      "hostNetwork": false,
      "containers": [
        {
          "name": "app",
          "image": "example.invalid/app@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
          "securityContext": {"privileged": false}
        }
      ]
    }
  },
  {
    "case": "unsafe",
    "spec": {
      "hostPID": true,
      "hostNetwork": false,
      "containers": [
        {
          "name": "app",
          "image": "example.invalid/app:latest",
          "securityContext": {"privileged": true}
        }
      ]
    }
  }
]
```

Lưu JSON này vào `pod-policy-static-fixtures.json` trên máy lab nếu muốn chạy:

```bash
# LOCAL ONLY, kiểm flag/format; KHÔNG kiểm signature thật.
jq -r '
  .[] |
  .case as $case |
  (.spec.hostPID // false) as $hostpid |
  ([.spec.containers[] | (.securityContext.privileged // false)] | any) as $priv |
  ([.spec.containers[] | .image | contains("@sha256:")] | all) as $pinned |
  [$case, (if $hostpid or $priv or ($pinned|not) then "DENY" else "ALLOW" end)]
  | @tsv
' ./pod-policy-static-fixtures.json
```

**Expected:** `safe    ALLOW`, `unsafe    DENY` theo **simple static guardrails** trong câu lệnh. `safe` không chứng minh image được ký vì digest `aaaa...` chỉ là synthetic; `unsafe` có nhiều violations nên không cô lập từng rule. Để kiểm PSA và signature thật, phải dùng Lab B.

### 13.4. CI gates và trách nhiệm của các job

| Gate | Dữ liệu đầu vào | Decision | Evidence |
| --- | --- | --- | --- |
| Schema validation | Rendered YAML, Kubernetes API version | YAML/fields hợp lệ | Validator version và error summary |
| PodSpec hardening | Rendered controller/PodSpec | Cấm privileged/host namespaces/hostPath, require defaults | Rule IDs và fixture test output |
| Image identity | OCI reference/resolved digest | Require immutable digest/approved registry | Digest+platform, resolver version |
| Signature verification | OCI digest + signature + policy trust | Trusted signature identity/policy | Signer/issuer/subject/trust revision |
| Attestation validation | Signed provenance/SBOM | Builder/source and materials approved | Attestation statement subject/issuer |
| Server admission | Sandbox API request | ALLOW/DENY by actual cluster policy | API response/policy revision/UID |
| Runtime verification | Pod imageID/CRI and app health | Running artifact matches accepted release | Pod UID/imageID/node/time |

### 13.5. CI credentials không được dùng để tạo “unsigned negative” trong production

Một test runner có quyền push vào production registry hoặc deploy production namespace không nên tạo image test unsigned rồi thử rollout. Dùng **sandbox registry project**, synthetic fixture builder và token read-only/short-lived tương ứng. Nếu CI chạy trên shared builder, bảo vệ signing keys/trust roots và ngăn untrusted pull requests chạm vào release-signer identity. Không truyền private key qua log/debug outputs.

### 13.6. Controller tests phải kiểm refusal đã phản ánh tới status

Một CI pass + Deployment object created có thể che `FailedCreate` events khi Pods bị deny. Verification pipeline cần phân biệt `desired replicas`, `available replicas`, `ReplicaSet conditions` và `Pod events`, cùng actual imageID. Không coi `kubectl apply deployment` trả 0 là deployment succeeded. Ví dụ read-only:

```bash
# READ-ONLY trong namespace sandbox được duyệt.
kubectl -n admission-lab get deployments
kubectl -n admission-lab get replicasets
kubectl -n admission-lab get events --sort-by=.lastTimestamp
```

Events có thể chứa metadata nhạy cảm; lưu báo cáo trong restricted store. Đừng scan mọi namespaces ngoài quyền được giao chỉ để tìm một policy deny demo.

### 13.7. Worksheet Lab C

```yaml
exercise_id: ADMISSION-SECURITY-VALIDATION-LAB-C
data_origin: LOCAL_SYNTHETIC_JSON
rendered_manifest_source: NOT_PROVIDED
pod_fixture_safe: NOT_RUN
pod_fixture_unsafe: NOT_RUN
main_init_sidecar_ephemeral_coverage: NOT_VERIFIED
helm_kustomize_overlays_covered: NOT_VERIFIED
policy_engine_unit_tests: NOT_RUN
server_admission_integration: NOT_RUN
signature_trust_verified: NOT_RUN
controller_rollout_events: NOT_REVIEWED
decision: INCONCLUSIVE
```

Chỉ khi có đủ cả static + admission + runtime evidence mới tuyên bố một release đáp ứng mục tiêu an toàn; mỗi gate có version và scope riêng.

## 14. Kiểm thử lỗi của webhook, registry và trust roots

### 14.1. “Deny” trong lúc lỗi dependency có thể là availability failure

Giả sử validating webhook không trả lời trong thời gian cho phép. Với `failurePolicy: Fail`, API server có thể từ chối request; với `failurePolicy: Ignore`, nó có thể bỏ qua webhook không thể gọi được và tiếp tục admission. **Hai kết quả là trade-off security–availability**, không phải test unsigned image thành công. Khi verifier không truy được registry, một `DENY` do timeout cho biết **không xác minh được**, khác với `DENY` vì chữ ký chắc chắn không có.

### 14.2. Các test failure-mode phải ở sandbox hoặc mock

| ID | Lỗi mô phỏng | Expected cần định nghĩa trong policy | Evidence |
| --- | --- | --- | --- |
| `FAIL-01` | Admission webhook service unreachable | Fail-closed DENY hoặc fail-open có documented risk | Webhook call error, failurePolicy, timeout |
| `FAIL-02` | Registry unreachable | INCONCLUSIVE; deny theo high-risk policy | Registry lookup error, cache freshness |
| `FAIL-03` | Trust root/issuer bundle invalid | DENY/INCONCLUSIVE, không tự accept all | Trust validation error, version |
| `FAIL-04` | Signature storage/referrer unsupported | INCONCLUSIVE và require remediation | OCI referrer status, repository/index mapping |
| `FAIL-05` | Verifier rate-limited | Degraded; không silent allow nếu risk tier require deny | 429/error counters, retry budget |
| `FAIL-06` | Policy compile/schema error | FAIL/INCONCLUSIVE theo VAP/Webhook semantics | Policy condition, admission events |
| `FAIL-07` | Namespace selector mismatch | Coverage FAIL nếu namespace phải được bảo vệ | Binding + Namespace label evidence |
| `FAIL-08` | Cache giữ trust material cũ | Policy stale; không tuyên bố trusted | Cache age, trust revision, signer rotation events |
| `FAIL-09` | Certificate expires giữa rollout | Verification may fail | Certificate validity, issuer clock/skew |
| `FAIL-10` | Webhook timeout rất dài | Security validation chậm và có thể gây outage | Admission API p95/p99 latency |

Không tắt production network, sửa trust store/CA, xóa policy hoặc cố tình làm rơi webhook replicas để chạy lab. Dùng **mock resolver** trong unit tests hoặc **cấu hình sandbox riêng** do platform owner quản lý. Nếu không có hạ tầng, ghi `NOT_RUN`, phân tích expected behavior trên giấy.

### 14.3. Webhook `timeoutSeconds` và service availability

Admission webhooks có timeout và failure policy. Một webhook chậm có thể kéo dài Pod creation và làm controller retry; dưới peak scale-up, điều này có thể gây outage ngay cả khi rule “đúng”. Cần đo **latency per request, timeout rate, admission errors, registry resolver cache, webhook ready replicas và network reachability**, có ngưỡng SLO do platform quy định. Không đưa ra con số “luôn phải dưới 100 ms” mà không benchmark thực tế.

### 14.4. Caching chữ ký phải gắn digest và policy revision

Verifier có thể cache signature/attestation lookups nhằm giảm tải registry. Cache key nên liên kết **resolved digest, registry/source, signer identity policy/trust revision và expiry**, không chỉ image tag. Nếu signer key/trust root bị revoke, cache positive cũ có thể tạo cửa sổ cho artifact không còn được tin cậy. Test **trust policy update invalidates/ages cache** và bảo đảm resolver không trả ALLOW khi policy revision đã đổi.

### 14.5. Clock, certificate và transparency checks

Keyless signatures có certificate validity/issuer identity; một số verification policies cần transparency log inclusion, trusted timestamp hoặc Rekor proof tùy implementation. Clock skew và trust bundle/TUF roots lỗi có thể làm valid artifact bị reject. **Không disable certificate validation để test pass**. Phân biệt `signature invalid`, `identity mismatch`, `transparency verification unavailable` và `registry transport failure` trong báo cáo.

### 14.6. Break-glass không được phá kiểm chứng

Một emergency approval để deploy image trên registry mirror bị lỗi có thể cần exception hẹp theo **namespace, image digest, signer policy, owner và expiry**. Không bật wildcard `exclude: all namespaces` hoặc đổi `failurePolicy: Ignore` toàn cluster mà không có approval/risk record. Sau sự cố, tự động alert khi exception hết hạn hoặc policy quay lại `Enforce` không được xác minh.

### 14.7. Test khi policy được rollout nâng phiên bản

Khi nâng Kubernetes, VAP/CEL, webhook engine, Kyverno, registry implementation hoặc signing tool, phải chạy regression suite trước/sau, gồm:

1. Valid signed positive và basic unsigned negative.
2. Wrong signer/issuer/subject/digest và provenance negative.
3. Privileged/hostPID/hostIPC/hostNetwork/hostPath negatives.
4. Init/ephemeral container scope, controller templates và namespace selectors.
5. Webhook errors/timeouts, cache changes và trust-root rotation.
6. Runtime identity verification cho images đã được admit.

Một test suite green ở cluster v1.31 không tự là bằng chứng v1.37 vì PSS/API/policy/schema/vendor semantics có thể khác.

## 15. Policy scope, exclusions và những chỗ dễ tạo lỗ hổng

### 15.1. Namespace labels và các loại exemptions

PSA có thể miễn trừ theo namespaces, usernames hoặc RuntimeClass names được cấu hình ở admission controller. Một request match exemption có thể bỏ qua cả **enforce/audit/warn**. Ngoài ra, image verifier có namespace selectors, object selectors hoặc exception resources riêng. Các ngoại lệ này phải có owner và scope chính xác; không dùng **một exception chung cho cả tenant team** vì một DaemonSet hạ tầng đặc quyền.

### 15.2. Object selector dựa trên label do tenant tự đặt

Nếu webhook chỉ kiểm object khi label `security.example.com/verify=true`, một Pod do developer tự tạo có thể bỏ label và không match. Điều này có thể là policy-design gap. Đối với security baseline bắt buộc, dùng scope **được quản trị từ Namespace/cluster policy** và bảo vệ selectors; đừng dựa vào một self-asserted Pod label không được enforce.

### 15.3. Mutating webhook có thể thêm hoặc đổi image

Sidecar injectors, policy mutators, registry mirror rewrites hoặc defaulting admission có thể làm **effective PodSpec khác YAML submit**. Signature verification nên xảy ra trên **effective image refs** sau các mutations phù hợp và kiểm audit actual Pod object. Trật tự admission có ràng buộc theo Kubernetes/version; không giả một image verifier kiểm object ở điểm bất kỳ đã bao phủ mutations sau đó. Với Kyverno, behavior verifyImages mutation/digest pinning cần kiểm theo version đang chạy.

### 15.4. Init containers, sidecars và ephemeral containers

Đánh giá mọi image fields:

- `spec.containers[]`: main app containers.
- `spec.initContainers[]`: init containers và sidecars theo native sidecar model ở các phiên bản hỗ trợ.
- `spec.ephemeralContainers[]`: thêm qua `pods/ephemeralcontainers` subresource, yêu cầu policy match đúng.
- Image refs do custom operator tạo và các image volume features nếu cluster hỗ trợ.

Nếu một verifier chỉ kiểm `containers[]`, attacker hoặc lỗi cấu hình có thể khiến **init/ephemeral container** dùng image không tin cậy dù main container signed. Nhưng **không chạy khai thác để chứng minh**; dùng synthetic AdmissionReview/unit fixtures và audit policy scope.

### 15.5. Controller và custom resources

Một Admission Controller match `pods` không tự chặn mọi CRDs khi resource được tạo; CRD operator có thể sinh Pod sau, rồi bị deny. Điều này là **runtime enforcement at Pod creation**, nhưng CI risk feedback có thể đến muộn. Render operator-generated manifests khi có thể; review reconciliation events và release queues. Một Deployment bị tạo thành công không tự là bypass nếu Pod create đã bị chặn, nhưng vẫn là **UX/operational risk** vì rollout có thể treo.

### 15.6. Windows/sandboxed runtimes và PSS version

PSS Restricted có các điều kiện Linux-specific; behavior với Windows Pods, `spec.os.name`, sandboxed RuntimeClass hoặc user namespaces có thể khác theo Kubernetes minor version. Không suy cùng một `seccompProfile` test có ý nghĩa trên Windows containers. Xây compatibility matrix theo **OS/kernel/CRI/runtime/class/architecture**, kiểm đúng cluster version và loại workload.

### 15.7. API updates và existing Pods

Bật admission policy mới **không tự xóa hoặc sửa Pod đã chạy**. Một số Pod updates không sửa trường security-sensitive có thể không bị PSA re-evaluate theo chính sách exception; image policy cũng thường tập trung create/update requests. Vì vậy compliance report phải tách **future admission coverage** với **existing runtime inventory**. Khi chuyển từ Audit sang Enforce, cần review cũ và rollout theo kế hoạch, không chỉ đổi label rồi báo “cluster compliant”.

### 15.8. Những điều kiện phải giữ để policy không bị vô hiệu

| Control | Người chịu trách nhiệm | Kiểm chứng |
| --- | --- | --- |
| Namespace labels/PSA enforce version | Platform owner | RBAC/admission protects labels, audit changes |
| Image verifier policy/binding | Security/platform owner | Revision, engine readiness, scope/exception inventory |
| Signer trust roots/issuer allowlist | Supply-chain security | Identity match, expiry/revocation, signed fixture tests |
| Registry credentials used by verifier | Registry owner | Read-only scopes, rotation, secret storage |
| Webhook TLS/HA/failurePolicy | Cluster platform/SRE | Availability, latency, certificate renewal, timeout tests |
| CI rendered-manifest checks | CI/DevSecOps owner | Regression unit tests per overlay/architecture |
| Pod runtime imageID and drift | Runtime/SRE owner | Inventory and actual Pod/container status |
| Risk exceptions | IR/security approver | Exact scope, TTL, automated expiry/reapproval |

## 16. Lab D — tabletop về lỗi dependency và lỗ hổng coverage

### 16.1. Chỉ thực hành trên giấy

Lab D không cần cluster. Bốn kịch bản được đánh giá **bằng suy luận có dẫn chứng**, không thao tác thực tế để phá webhook hoặc bật privileged. Người học tạo decision log cho từng trường hợp theo `PASS/FAIL/INCONCLUSIVE`.

### 16.2. Kịch bản 1 — webhook lỗi nhưng positive/negative đều DENY

Một image verifier có `failurePolicy=Fail`, registry test mất kết nối. Signed positive và unsigned negative đều nhận HTTP 500/timeout/deny. **Kết quả:** prevention có thể fail-closed, nhưng **test signature rule INCONCLUSIVE** vì verifier không phân biệt signed/unsigned; availability degraded. Hành động: xem dependency metrics/registry auth/cache/TLS, khôi phục service, chạy lại positive+negative trên sandbox sau khi provider healthy.

### 16.3. Kịch bản 2 — policy chỉ `warn`

PSS Restricted chỉ được bật ở `warn`/`audit`, trong khi Namespace không có `enforce=restricted`. Unsigned image đã bị image verifier deny, nhưng signed image với `privileged:true` được allow kèm warning. **Kết quả:** image gate có thể PASS, Pod security prevention **FAIL**. Security owner cần enforce PSS đúng namespace/version và kiểm existing Pods; không dùng “số lượng warnings” làm bằng chứng denial.

### 16.4. Kịch bản 3 — Deployment created nhưng Pods không start

CI apply một Deployment image unsigned; object Deployment được API server lưu, nhưng ReplicaSet báo `FailedCreate` từ image admission policy và no Ready Pods. **Kết quả:** Pod creation guard có thể hoạt động, nhưng deployment pipeline thiếu early feedback và service release **FAIL** vì không triển khai được. Cải tiến: CI render/verify signatures trước, admission giữ defense-in-depth, monitoring controller rollout conditions.

### 16.5. Kịch bản 4 — image tag đã đổi sau verification

Một policy chỉ verify `registry/app:stable` khi admission và không pin digest. Registry owner sau đó đổi tag sang image khác trước khi node pull. **Kết quả:** có **TOCTOU risk**, không được báo release identity PASS; cần giải pháp pin immutable digest, kiểm actual Pod imageID và policy signature trên artifact được runtime dùng. Không tạo race thật trong production để demo.

### 16.6. Worksheet Lab D

```yaml
exercise_id: ADMISSION-SECURITY-VALIDATION-LAB-D
mode: PAPER_TABLETOP
case_registry_down:
  decision: INCONCLUSIVE
  confidence: DEPENDENCY_FAILURE
case_warn_only:
  decision: FAIL_FOR_POD_SECURITY_PREVENTION
  confidence: POLICY_MODE_GAP
case_controller_failed_create:
  decision: POD_ADMISSION_CAN_BE_EFFECTIVE_BUT_RELEASE_FAILED
  confidence: REQUIRES_CONTROLLER_EVENTS
case_tag_toctou:
  decision: FAIL_RELEASE_IDENTITY_ASSURANCE
  confidence: REQUIRES_DIGEST_PIN_AND_RUNTIME_IDENTITY
live_cluster_changes_performed: false
result: NOT_RUN
```

Người học trả lời **vì sao** mỗi case không phải “negative test PASS” tuyệt đối, và chỉ đổi `result=PASS` khi bài tập đã được review theo rubric, không phải vì lệnh giả định trả `DENY`.

## 17. Từ admission test tới bằng chứng workload thực sự chạy đúng image

### 17.1. “Admitted” khác “Running” và khác “Trusted”

Admission nhận object Pod và quyết định nó có thể được lưu theo chính sách. Sau đó scheduler chọn node, kubelet/CRI resolve/pull image, start process, còn CNI, volumes, secrets và Linux runtime controls mới được áp. Có thể có các trạng thái:

| Tình huống | Admission | Runtime | Kết luận |
| --- | --- | --- | --- |
| Trusted signed/hardened Pod admitted | ALLOW | Pending/ImagePullBackOff | Policy có thể pass nhưng release chưa healthy |
| Trusted image admitted | ALLOW | Running nhưng imageID khác expected | Release identity mismatch, cần điều tra |
| Unsigned Pod denied | DENY | Pod không được tạo từ request đó | Negative admission pass nếu source đúng |
| Existing unsigned Pod tạo trước policy | Không có request admission mới | Vẫn Running | Admission mới chưa remediated workloads cũ |
| Deployment object created, Pod creation denied | Controller object có thể ALLOW | No Ready Pods | Admission Pod deny có thể hoạt động, release thất bại |
| Image signed nhưng Pod privileged | Image gate ALLOW | PSA DENY | Image trust không thay Pod security |
| Pod healthy nhưng Secret/RBAC quá rộng | Có thể ALLOW | Running | Thiếu controls khác, không gọi secure end-to-end |

### 17.2. Read-only inventory actual Pod imageID

Trong **sandbox Namespace đã phê duyệt**:

```bash
# READ ONLY; không đọc Secret values hoặc exec vào Pod.
kubectl -n admission-lab get pods -o json \
  | jq '[.items[] | {
      name: .metadata.name,
      pod_uid: .metadata.uid,
      node: .spec.nodeName,
      phase: .status.phase,
      containers: [.status.containerStatuses[]? |
        {name, image, imageID, containerID, ready}],
      init_containers: [.status.initContainerStatuses[]? |
        {name, image, imageID, containerID, ready}],
      ephemeral_containers: [.status.ephemeralContainerStatuses[]? |
        {name, image, imageID, containerID, ready}]
    }]'
```

`imageID` thường chứa reference/digest do runtime báo, **không phải lúc nào cũng cùng loại OCI index digest với PodSpec**. Phải đối chiếu manifest list/child platform descriptors với registry metadata và node OS/architecture. Nếu Pod không tạo được vì admission, không có imageID để so; dùng denial event/source.

### 17.3. Read-only controller template inventory

```bash
# READ ONLY, chỉ Deployment templates trong namespace được giao.
kubectl -n admission-lab get deploy -o json \
  | jq '[.items[] | {
      deployment: .metadata.name,
      revision: .metadata.annotations["deployment.kubernetes.io/revision"],
      desired_images: [.spec.template.spec.containers[] | {name,image}],
      init_images: [.spec.template.spec.initContainers[]? | {name,image}]
    }]'
```

Tương tự phải kiểm DaemonSet/StatefulSet/Job/CronJob/operator templates theo inventory thực tế nếu có; không suy một Deployment scan đại diện toàn namespace. Image reference trong template có thể khác actual imageID sau mutation, tag resolution, replacement hoặc failed rollout.

### 17.4. Admission policy được bật sau khi Pod đã tồn tại

PSA và validating image admission không tự terminate Pods đã chạy. Khi chuyển `audit/warn` sang `enforce`, phải inventory violations trước, sửa Pod templates, rollout/replace với an toàn SRE và kiểm remaining imageIDs. Với container trong node cache vẫn chạy, thậm chí registry xoá tag không làm stop process. Nếu signed trust đã bị revoke do incident, phối hợp IR/registry owners để **deny new requests + isolate/rebuild existing instances**.

### 17.5. Kiểm drift qua ba phiên bản identity

Một release quality report nên lưu:

1. **Source image reference** trong Git/Helm/Kustomize.
2. **Admitted PodSpec reference** sau mutation/digest-pinning.
3. **Runtime imageID** của từng container trên node.

Đối chiếu với **OCI subject digest, platform manifest digest và signer verification**. Nếu mismatch vì multi-arch thì ghi reason/resolver evidence; nếu mismatch không giải thích được thì **FAIL/INCONCLUSIVE**, không tự normalize thành PASS.

### 17.6. Cùng image đã pass admission không bảo đảm mọi node chạy giống nhau

Manifest index có thể chứa platform-specific binaries khác nhau, một node có RuntimeClass/sandboxed runtime khác, imagePullPolicy/cache behavior khác hoặc Pod bị scheduler chuyển node. Khi security requirement nhạy cảm platform, xác minh per OS/arch/node pool và hệ runtime. Không giả “đã verify index digest trên amd64” chứng minh expected behavior trên arm64 mà không có release provenance/manifest consistency.

### 17.7. Runtime evidence bổ sung chứ không thay signature evidence

eBPF/Falco/Tetragon/CNI logs có thể quan sát bất thường sau start, nhưng **không chứng minh image được ký bởi approved signer** nếu không có cryptographic verification. Ngược lại signature accepted không có nghĩa Pod không thể bị exploit. Security validation là **defense-in-depth**: provenance + admission + runtime telemetry + incident response.

## 18. Case study: hai kiểm soát chặn hai sự cố khác nhau

### 18.1. Bối cảnh giả lập

Một nền tảng có ba Namespaces:

- `payments-app`: xử lý thanh toán, Pod Security Restricted, yêu cầu image pin digest và signer identity từ approved CI workflow.
- `platform-agents`: chạy các DaemonSets an ninh/CNI/CSI, có ngoại lệ hạ tầng hẹp do platform quản lý.
- `admission-lab`: namespace sandbox, policy mirrors để test positive/negative trước rollout.

Nhóm Payments chuẩn bị release `invoice-api` từ GitOps. Kiểm CI phát hiện một bản image **không có chữ ký tin cậy** vì publish script bỏ qua signing step. Đồng thời một developer thêm `privileged:true` để chữa lỗi quyền thư mục tạm trong image. Hai lỗi cần được xử lý **độc lập**:

1. **Unsigned image:** không cho release image không có trusted signer/provenance.
2. **Unsafe Pod configuration:** không cho Pod privileged chỉ vì filesystem permissions sai.

### 18.2. Timeline dự kiến

| Mốc | Event giả lập | Evidence | Diễn giải |
| --- | --- | --- | --- |
| T0 | Builder tạo image digest `U` nhưng không ký | OCI digest, CI build metadata, signer logs | Unsigned fixture cần xác minh, chưa deploy |
| T1 | Developer thêm privileged=true trong Helm values | PR diff, rendered PodSpec | Security regression độc lập U |
| T2 | CI static checker báo 2 violations | CI job output và policy IDs | Early feedback trước API |
| T3 | Sandbox dry-run unsigned-only → image-policy DENY | API response/policy revision | Signature enforcement PASS nếu source đúng |
| T4 | Sandbox dry-run privileged-only dùng image signed `S` → PSA DENY | PSA deny text/version | Config enforcement PASS nếu source đúng |
| T5 | Sandbox positive signed/hardened → ALLOW | API response, trust revision | Ngăn all-deny policy regression |
| T6 | SRE sửa non-root file permissions và CI signing | Reviewed Dockerfile, source, signer attestation | Remediation nguyên nhân |
| T7 | New trusted digest `C` được canary deploy với hardening | GitOps revision, Pod UID/imageID, app SLO | Recovery verified trong approved scope |
| T8 | Rollout production sau approval và runtime review | Policy/runbook, events, telemetry | Không extrapolate từ sandbox mà thiếu release gate |

`U`, `S`, `C` là **ký hiệu mô tả**, không phải hashes thực. Không dùng `image:latest` thay các subjects đó trong bảng bằng chứng.

### 18.3. Vì sao giải pháp `privileged:true` là sai?

Một ứng dụng ghi file tạm không cần chạy privileged. Thay vì cấp quyền host/kernel rộng, sửa **Dockerfile ownership, runAsUser/runAsGroup, writable emptyDir** và mount permissions, giữ `allowPrivilegeEscalation:false`, drop `ALL` và seccomp `RuntimeDefault`. CI test PodSpec phải fail khi developer thêm privileged, bất kể image signed hay unsigned. Nếu application không hỗ trợ non-root, cần đổi image design thay vì hạ PSS namespace.

### 18.4. Vì sao ký image U sau đó chưa đủ nếu builder đã bị nghi lộ?

Chữ ký bảo đảm signer ràng artifact digest, **không khẳng định** source/build system không compromised. Nếu CI runner, source commit, signing identity hoặc dependency supply chain nghi bị xâm nhập, phải điều tra và rebuild từ trusted source/builder, revoke compromised trust rồi verify provenance. Không dùng một signer đáng ngờ để “ký lại U” chỉ để policy pass.

### 18.5. Nếu policy chỉ `warn` ở payments-app thì sao?

Một Pod signed/privileged có thể được admit; CI và runtime trở thành hàng rào cuối. Đây là **prevention failure**, dù audit có warning. Cần platform owner điều chỉnh `enforce=restricted` theo rollout đã review, ngăn tenant tự đổi Namespace labels và kiểm Pods cũ. Không dùng bài thực hành này để tự sửa production labels.

### 18.6. Nếu unsigned-only bị deny vì Registry outage?

Đây không phải bằng chứng “unsigned images blocked by signer requirement”; nó là **dependency failure**. Phải test signed-positive control ở cùng thời điểm, thu registry error và webhook health metrics. Sau khi connection/trust khôi phục, lặp lại negative/positive; nếu fail-closed deny cả hai khi outage, availability policy đang hoạt động nhưng signature rule vẫn chưa được kiểm thực chất.

### 18.7. Nếu new Deployment object được chấp nhận nhưng không có Pods?

Đó có thể là PSA enforcement trên Pod creation (controller-level feedback delay), chứ không nhất thiết image verifier bỏ qua Deployment. Kiểm ReplicaSet events, `FailedCreate` reasons, CI rendered-manifest validation và actual Pod inventory. Cần **release pipeline fail** khi không tạo/ready đủ Pods, không báo “deploy succeeded” chỉ vì manifest accepted.

### 18.8. Gherkin acceptance tests cho scenario

```gherkin
Feature: Admission validation for image trust and Pod security

Scenario: A valid signed image with a hardened Pod is admitted
  Given the sandbox namespace enforces the approved security policies
  And a benign image digest has a trusted signature and required provenance
  When a server-side dry-run creates a hardened Pod with that digest
  Then the admission request is allowed by all applicable policies
  And the test records exact digest, policy revision and signature identity

Scenario: An unsigned image is rejected independently of Pod hardening
  Given the PodSpec satisfies the restricted baseline
  And the sandbox image digest has no trusted required signature
  When an authorized server-side dry-run attempts Pod creation
  Then the image-verification policy denies the request
  And the denial source is not RBAC, schema validation or Pod Security

Scenario: A privileged Pod is denied independently of image trust
  Given a benign image digest passes signer verification
  When an authorized server-side dry-run requests privileged true
  Then Pod Security enforcement denies the Pod
  And the test records the restricted policy level and version

Scenario: Failing webhook dependency does not masquerade as a signature test
  Given the signature registry lookup is unavailable in a mocked test
  When the verifier cannot determine signature validity
  Then the test decision is INCONCLUSIVE for signature truth
  And the security/availability failure behavior is recorded separately

Scenario: Controller success does not hide failed Pod creation
  Given a Deployment template violates Pod Security Standards
  When the controller attempts to create its replica Pods
  Then the failed Pod creation is visible through events and status
  And release validation fails until safe Pods can be scheduled
```

Đây là **acceptance criteria**, không phải tests đã được thực thi. Với production, dùng controlled canary và audit, không deliberately tạo privileged Pods.

## 19. Evidence schema, coverage metrics và báo cáo bảo mật

### 19.1. Báo cáo test cần phân biệt “rejected” và “correctly rejected”

Một request bị DENY chỉ có giá trị khi **đúng control** từ chối:

- Image unsigned → image signature policy deny, không phải thiếu RBAC.
- Privileged signed Pod → PSA Restricted hoặc approved config VAP deny, không phải image registry timeout.
- Wrong signer signed Pod → signer identity policy deny, không phải network TLS error.
- Signed hardened Pod → ALLOW bởi all applicable policies, không bị lỗi schema hoặc all-deny webhook.

Trong test report, lưu **expected denial source** và **observed denial source**. Khi khác nhau, tùy trường hợp ghi `FAIL` hoặc `INCONCLUSIVE`; tuyệt đối không đồng nhất mọi `403` với admission security PASS.

### 19.2. Test record chuẩn hóa (synthetic, không phải Kubernetes API schema)

```json
{
  "schema": "org.example.admission.test/v1",
  "test_id": "IMG-NEG-01",
  "environment": "sandbox-cluster",
  "namespace": "admission-lab",
  "timestamp_utc": "2026-12-14T07:20:10Z",
  "request": {
    "resource": "pods",
    "operation": "CREATE",
    "dry_run": true,
    "pod_fixture_id": "deny-unsigned-image",
    "image_reference": "registry.example.invalid/training/unsigned@sha256:PLACEHOLDER"
  },
  "policy": {
    "image_verifier_revision": "demo-policy-v1",
    "psa_enforce_level": "restricted",
    "psa_version": "v1.XX",
    "signer_trust_revision": "demo-trust-01"
  },
  "expected": {
    "decision": "DENY",
    "denial_source": "image-policy",
    "reason": "required trusted image signature missing"
  },
  "observed": {
    "decision": "NOT_RUN",
    "denial_source": "NOT_OBSERVED",
    "http_status": null
  },
  "final_test_status": "NOT_RUN",
  "evidence_reference": "REPLACE_WITH_RESTRICTED_SANDBOX_REPORT"
}
```

**Báo cáo này không phải kết quả thực tế.** Timestamp, policy version và namespace chỉ là ví dụ; `observed=NOT_RUN` cố ý bảo đảm không ai coi test đã chạy. Không lưu private signing key, bearer token, registry password hoặc raw Kubernetes Secret.

### 19.3. Metrics giám sát admission policy

| Metric/indicator | Ý nghĩa | Khi nào cần xem |
| --- | --- | --- |
| `admission_requests_total` by policy/scope | Request volume và coverage | Khi rollout/migration scale |
| `admission_denied_total` by reason | Trend deny có chủ đích | Spike sau policy change |
| `admission_warn_total` | Warning không enforce | Trước bật enforce |
| `admission_webhook_errors_total` | Lỗi gọi webhook/timeout | Phân biệt denial vs dependency |
| `admission_latency_seconds` p95/p99 | Availability/scale impact | Cluster autoscale, Job bursts |
| `signature_verification_failure_total` | Policy mismatch hoặc lookup problem | Signature/trust changes |
| `registry_lookup_errors_total` | Registry/auth/network dependency | Không suy unsigned |
| `policy_exemptions_total` | Bypass theo owner/TTL | Rà ngoại lệ |
| `policy_revision_drift` | Different replicas/namespaces enforce khác version | Canary/rollout |
| `pod_create_failed_events` | Controllers không tạo được Pods | Release pipeline feedback |
| `unsigned_image_running_instances` | Các Pod còn chạy mà không đạt trust | Runtime inventory/incident |

Tên metrics là **đề xuất logic**, không phải Prometheus names chính thức của Kubernetes/Kyverno. Dùng metric labels có cardinality phù hợp: không đưa Pod UID/full image digests/Subject IDs vào mọi time series; giữ chi tiết trong logs/traces có phân quyền. Các nguồn chính thức có các metrics theo component/version riêng.

### 19.4. Policy drift phải được coi là finding

Một Namespace bỏ enforce label, VAP Binding trỏ policy khác, trust key bị thay mà không duyệt, webhook `failurePolicy` chuyển sang `Ignore`, Kyverno exception không có expiry hoặc CI validation bị bypass là **security configuration drift**. Giám sát thông qua GitOps diff, API audit, policy status và regression tests. Không cho developer sửa webhook/Namespace labels như cách sửa application config bình thường.

### 19.5. Điều kiện đóng test suite và hành động khi thất bại

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| All isolated negative + positive PASS | Controls hoạt động trong scope tested | Chuyển bước runtime/canary verification |
| Unsigned negative được ALLOW | Image trust prevention FAIL | Hold release, review policy/binding/scope và trust |
| Privileged negative được ALLOW | Pod config prevention FAIL | Check PSA enforce/exemption, policy mode/namespace |
| Signed positive bị DENY | Availability/policy regression | Chẩn đoán registry/signer/PSA/RBAC, không bỏ security blanket |
| Network/timeouts INCONCLUSIVE | Dependency chưa đáng tin | Khôi phục/test lại sandbox, tính risk gap |
| Runtime imageID mismatch | Artifact identity không rõ | Hold release và điều tra mutation/pull/runtime |
| Existing Pod vẫn unsigned | Legacy exposure | Inventory và controlled rollout/IR plan |

### 19.6. Tại sao một dashboard chỉ có “denied request count” là chưa đủ?

Nó không nói **ai bị từ chối bởi policy nào**, vì sao, PodSpec có hợp lệ không, namespace có match không, signer trust ra sao, hay policy fail-open đang bỏ qua requests. Một ít denials có thể phản ánh app ít request, hoặc policy không chạy; một quá nhiều denials có thể là outage. Luôn kết hợp **denial causes + positive controls + hook/policy health + CI/runtime evidence**.

## 20. Từ test failure tới quy trình sửa lỗi và ứng phó sự cố

### 20.1. Phân loại trước khi khắc phục

| Tín hiệu | Phân loại | Người xử lý chính | Việc cần ưu tiên |
| --- | --- | --- | --- |
| Unsigned-only Pod **ALLOW** trong scope yêu cầu signer | Security control bypass | Supply-chain security/platform | Hold affected release, review verifier/binding/scope |
| Privileged-only Pod **ALLOW** dù enforce Restricted | Security configuration failure | Kubernetes platform/SRE | Review PSA label/version/exemptions và existing Pods |
| Signed/hardened positive **DENY** sau policy change | Availability/policy regression | Platform/SRE + signer owner | Check registry/TLS/trust/errors, rollback policy có kiểm soát |
| Webhook timeout với `failurePolicy: Ignore` | Potential fail-open gap | Platform + security | Triage availability, confirm real exposure, restore trusted verifier |
| Webhook timeout với `failurePolicy: Fail` | Potential rollout outage | Platform/SRE | Restore service safely; monitor Pod creation backlog |
| Signer certificate untrusted sau key rotation | Trust mismatch | Supply-chain/KMS owner | Verify correct issuer/subject/key root and rollout revisions |
| Pod imageID khác approved digest | Runtime/release identity drift | Runtime/registry/SRE | Preserve metadata, inspect mutation/pull/cache and platform mapping |
| Existing Pods chạy unsigned digest | Legacy runtime exposure | SRE/IR | Controlled replacement/containment, not just admission change |
| Many policy exceptions không có owner | Governance gap | Security | Freeze/review exceptions, expiry/approval audits |

### 20.2. Không tự tắt verifier để sửa rollout

Khi một signed-positive Pod bị deny do lỗi registry, biện pháp dễ làm là đổi webhook `failurePolicy=Ignore` hoặc bỏ signature verification. Điều này có thể mở đường cho unsigned image và làm security incident nặng hơn. Trình tự đúng là **giữ evidence, xác minh loại lỗi, restore registry/trust/TLS hoặc fallback approved mirror, test positive+negative trong sandbox, và chỉ thay policy qua emergency risk approval**. Nếu service phải khôi phục gấp, dùng trusted digest đã kiểm và exception hẹp có TTL.

### 20.3. Nếu phát hiện bypass thực tế

1. Tạo **incident/case ID** với affected namespace, policy, image digest, owner, Pod UID và thời điểm.
2. Preserve Kubernetes audit, admission webhook logs **đã redact**, CI manifest/registry signature evidence, controller conditions và actual Pod imageIDs.
3. Xác định bypass scope: labels/exemptions, resources/operations, webhook errors, trust material, mirrors, ephemeral/sidecar path.
4. Hold release lane bị ảnh hưởng theo owner approval; không cần tắt toàn bộ cluster CI nếu chỉ một repo/namespace.
5. Fix trust policy/binding/PSA/mutator hoặc source manifest; test isolated negative + positive trên sandbox.
6. Inventory running Pods; image signed/unsigned hoặc securityContext vi phạm đã tồn tại phải được xử lý **riêng**, không tự biến mất khi policy sửa.
7. Nếu signer key/build system compromise: phối hợp thu hồi signing identity, rebuild trusted source, rotate secret/registry tokens và đánh giá exposure window.
8. Kết nối eBPF/Falco/CNI/app telemetry để điều tra hành vi sau deploy nếu risk cao, không coi admission proof là runtime proof.
9. Reverify và close với risk owner, root cause, regression suite, exception expiry, evidence retention.

### 20.4. Không tự cấp privileged debugging Pod để điều tra

Một ứng dụng có image chưa ký/privileged không phải lý do để tạo Pod debug privileged mount host filesystem hay CRI socket. Hoạt động đó có thể tăng blast radius hoặc làm hỏng forensic evidence. Dùng **trusted node security agent/IR workflow** có quyền/approval và audit, hoặc chỉ đọc Pod metadata/controller events trong phạm vi được cấp. Nếu cần rebuild node, cô lập workloads và bảo toàn evidence theo runbook IR/SRE riêng.

### 20.5. Script test “nhanh” có thể tạo nguy cơ nếu không giới hạn scope

Không dùng một vòng lặp quét/tạo hàng nghìn Pods hoặc gửi payload ngẫu nhiên tới admission webhook trên production để đo reliability. Test load có thể gây admission/API server saturation và impact scheduling. Khi cần performance validation, dùng **approved dedicated sandbox/load profile** với SRE monitoring/quota, test thresholds, stop conditions và cleanup plan, không phải một bài lab negative security.

### 20.6. Regression sau remediation không chỉ lặp case bị fail

Sau khi sửa unsigned deny, chạy lại signed positive, wrong signer, digest mismatch, provenance checks, namespace exceptions, VAP/PSA controls, webhook failure paths và runtime image inventory. Sau khi sửa privileged deny, vẫn phải test image verifier. Mỗi policy change có thể tạo **side effects** ở control khác hoặc giảm availability; regression suite mới chứng minh remediation đủ phạm vi.

## 21. Những ngộ nhận phổ biến trong kiểm thử admission

| Ngộ nhận | Thực tế cần hiểu | Kiểm chứng đúng |
| --- | --- | --- |
| “Image có digest nghĩa image đã ký.” | Digest định danh content, không xác thực signer | Verify signature against exact digest and trusted identity |
| “Tag `signed` là bằng chứng chữ ký.” | Tag mutable, không có cryptographic semantics | OCI signatures/attestations + trust policy |
| “Valid signature của bất cứ signer nào đều được phép.” | Signer có thể không thuộc allowlist | Verify issuer/subject/key plus policy |
| “Signature valid nghĩa image không có CVE.” | Signature không thay vulnerability scanning | SBOM/CVE/provenance riêng |
| “Signature của image A dùng được cho image B nếu cùng repo.” | Subject digest khác thì signature không match | Exact digest negative test |
| “Không fetch được signature nghĩa image chắc chắn unsigned.” | Registry/trust/network/referrer có thể lỗi | Separate transport vs trust errors |
| “Kubernetes PSA Restricted sẽ chặn image chưa ký.” | PSA kiểm Pod configuration, không verify OCI | Image verifier negative test |
| “VAP/CEL có thể tự gọi registry và verify Cosign.” | CEL dùng request/params, không mặc định remote crypto | Separate cryptographic verifier |
| “Kyverno installed nghĩa verifyImages active.” | Cần policy, version, attestors, scope, enforce | Policy inventory + signed/unsigned tests |
| “`Warn`/`Audit` đồng nghĩa reject.” | Chỉ enforcement deny mới chặn request | Live label/binding modes and negative response |
| “`failurePolicy: Fail` chứng minh image unsigned.” | Nó có thể deny do webhook error | Error class, registry health and signed positive |
| “`failurePolicy: Ignore` luôn an toàn cho uptime.” | Nó có thể bypass controls khi webhook lỗi | Failure-mode risk owner decision |
| “`Deny` và `Warn` trong cùng VAP binding sẽ hợp lệ.” | Đây là tổ hợp không được dùng cùng | Use `Deny + Audit` or `Warn + Audit` appropriately |
| “Namespace label chỉ là metadata trang trí.” | PSA/other policy selectors dựa vào labels | Protect via RBAC/admission, audit changes |
| “Developer có thể tự thêm `verify=true` vào Pod để bảo vệ.” | Self-selected label dễ thiếu/bỏ qua | Platform-controlled scope |
| “Một exempt service account không có rủi ro.” | Exemption có thể cho workloads do controller tạo bypass | Exact exemption ownership and expiry |
| “Một negative Pod có ba violations chứng minh cả ba checks.” | Có thể chỉ policy đầu tiên từ chối | Isolate each field with signed positive baseline |
| “Kubeconfig thiếu quyền create Pods, `Forbidden` là PSA PASS.” | RBAC có thể chặn trước admission | Verify principal/denial source |
| “Webhook timeout làm negative test PASS.” | Deny vì dependency error không chứng minh rule | Signed-positive control and error logs |
| “Positive control không cần vì test chỉ muốn DENY.” | All-deny misconfiguration có thể khiến mọi negatives pass | Signed/hardened positive request |
| “`kubectl --dry-run=client` kiểm admission.” | Client dry-run không gọi API admission path | Approved server-side dry-run |
| “Server dry-run tạo container để đo seccomp.” | Không persist/start Pod | Runtime telemetry cần kiểm riêng |
| “Server dry-run có thể chạy bất kể webhook sideEffects.” | Webhook sideEffects config quyết định support | Check webhook spec and response |
| “Deployment `apply` thành công chứng minh Pods sẽ chạy.” | Controller Pod creation có thể bị deny | ReplicaSet/Job events, Pod status |
| “Policy match `pods` mặc định bao phủ mọi CRD.” | Custom operators tạo Pods sau; CRD path khác | Rendered templates + final Pod admission |
| “Main container signed nghĩa init/ephemeral cũng signed.” | Các image refs là độc lập | All container types/subresource tests |
| “Có imagePullSecret là có image signature verification.” | Pull authentication khác signer trust | Cryptographic attestor policy |
| “`imagePullPolicy: Always` buộc mọi image signed.” | Runtime pull/resolve không verify signature | Admission signature policy |
| “Bật policy mới sẽ xóa unsigned Pods đang chạy.” | Admission thường chỉ kiểm requests mới | Runtime imageID inventory/rollout |
| “Pod name và image tag đủ để forensic.” | Pod names/tags mutable; IDs khác runtime | Pod UID/containerID/immutable digest |
| “imageID luôn chính xác bằng index digest.” | Multi-arch/index/manifest resolution khác | OCI index-child mapping |
| “Policy deny qua mirror chứng minh registry gốc unsigned.” | Mirror có thể không có signatures/referrers | Verify source/mirror transport and trust |
| “Chặn một registry đồng nghĩa chặn mọi aliases.” | Mirrors/repositories khác có thể map digest | Canonical digest and trust scope |
| “Không thấy DENY nghĩa policy chắc chắn vô hiệu.” | Có thể không có negative requests | Positive/negative synthetic controls |
| “Nhiều DENY nghĩa cluster an toàn.” | Có thể là all-deny outage hoặc wrong source | Reason distribution and positive controls |
| “Zero alerts sau rollout nghĩa không có image không tin cậy.” | Metrics/coverage/exception có thể thiếu | Controller/runtime inventory and admission audit |
| “Có Gherkin tests là đã chạy integration tests.” | Gherkin là expected acceptance criteria | Execution evidence/test reports required |
| “Policy YAML tồn tại trong Git nghĩa active.” | Binding/selector/engine rollout có thể sai | Actual API state and per-namespace response |
| “Bất kỳ Pod unsigned nào cũng nên chạy thử để xem nguy hiểm.” | Có thể kích hoạt malicious workload | Use offline fixture/sandbox dry-run only |
| “Một test pass ở staging chứng minh production giống hệt.” | Versions/trust/labels/HA/mirrors khác nhau | Compare policy/runtime profiles and post-deploy evidence |
| “Rollback về policy cũ luôn an toàn.” | Policy cũ có thể cho bypass hoặc signer compromised | Reviewed rollback with incident restrictions |

## 22. Checklist nghiệm thu security validation cho admission

### 22.1. Preflight và quyền

- [ ] Chỉ test đúng cluster/Namespace sandbox được owner xác nhận, không dựa riêng vào kubeconfig context name.
- [ ] Tester có RBAC cho server-side dry-run trong Namespace đã duyệt; nếu không, ghi NOT_AUTHORIZED.
- [ ] Namespace PSA `enforce` và pinned `enforce-version` được kiểm, không nhầm với `warn/audit`.
- [ ] Image verifier/policy engine/Binding revision, webhook health và trust roots đã được ghi.
- [ ] Namespace/object selectors, exemptions và policy scope do platform kiểm soát, không tenant self-select.
- [ ] Không có thao tác tạo Pod privileged thật, sửa webhook/Namespace labels hoặc đưa secret values vào lab logs.
- [ ] Synthetic image fixtures có exact digest, signer issuer/subject, attestation và platform metadata.
- [ ] Positive signed fixture tồn tại và accessible trong sandbox, không chỉ là digest placeholder.
- [ ] CI actor/test account có exact authorized namespace, operation và minimal access.
- [ ] Owner có phương án rollback **an toàn**, không mở lại signer trust bị revoke.

### 22.2. Chữ ký image và provenance

- [ ] Signed/hardened Pod có positive ALLOW trong cùng scope.
- [ ] Known unsigned/hardened Pod bị image verifier DENY vì thiếu required signature.
- [ ] Signed bởi untrusted identity bị DENY, không chỉ check tồn tại chữ ký.
- [ ] Signature subject digest mismatch bị DENY, không chấp nhận reusing signature.
- [ ] Keyless issuer/subject mismatch bị DENY theo exact identity allowlist.
- [ ] Required provenance/SBOM attestation subject/issuer/builder checks được test nếu policy yêu cầu.
- [ ] OCI index/child manifests/architecture và mirrors/referrers coverage được xác định.
- [ ] Image tag resolution/digest-pinning và actual imageID được kiểm để tránh TOCTOU.
- [ ] Registry/network/TLS/timeouts được phân biệt với “signature missing”.
- [ ] Signer trust rotation/revocation/cache TTL được review sau incident hoặc version upgrade.
- [ ] Các kiểm tra image trust có **denial source** riêng, không bị PSA/RBAC/schema errors che.

### 22.3. Pod cấu hình vi phạm

- [ ] Signed Pod chỉ bật `privileged:true` bị PSA hoặc config VAP DENY.
- [ ] Signed Pod chỉ bật `hostPID:true` bị DENY.
- [ ] Signed Pod chỉ bật `hostIPC:true` bị DENY.
- [ ] Signed Pod chỉ bật `hostNetwork:true` bị DENY.
- [ ] Signed Pod dùng `hostPath` (kể cả readOnly) bị DENY trong app Namespace.
- [ ] Capabilities quá rộng hoặc thiếu `drop: ["ALL"]` bị deny theo PSS Restricted/policy phù hợp.
- [ ] `allowPrivilegeEscalation`, runAsNonRoot và seccomp requirements theo **đúng version** được kiểm.
- [ ] Main/init/sidecar/ephemeral containers và subresources đã được đưa vào scope.
- [ ] Các best practices ngoài PSS (readOnlyRootFilesystem, image digest format, approved registry) có **policy riêng**; không ghi “PSA hỗ trợ” nếu không.
- [ ] Negative fixtures chỉ có **một violation** khi cần chứng minh rule cụ thể.
- [ ] Đã kiểm `volumeMounts` trỏ tới `volumes` đúng tên, không bỏ sót hostPath qua alias.

### 22.4. Admission behavior và coverage

- [ ] Có documented failurePolicy/timeoutSeconds/HA, không fail-open vô ý.
- [ ] Webhook `sideEffects` hỗ trợ dry-run nếu lab dùng server-side dry-run.
- [ ] Positive ALLOW/negative DENY phân loại đúng nguồn (RBAC, schema, PSA, VAP, image verifier).
- [ ] Missing Binding, Namespace selector drift và exemptions đều có test/monitoring.
- [ ] Controller template tests và `FailedCreate` events được theo dõi, không chỉ Deployment create response.
- [ ] External registry/mirror/trust service unavailable cases được ghi INCONCLUSIVE và xử lý dependency.
- [ ] Policy source-of-truth CI/GitOps không bị thay bởi manual emergency edits không ghi log.
- [ ] Test suite có regression khi Kubernetes, Kyverno/verifier, CRI/registry, signer hoặc Pod API thay.
- [ ] Policy mode `Warn/Audit` không bị nhầm với enforcement `Deny`.
- [ ] Mutating admission không làm thay image sang digest chưa được verify.
- [ ] Webhook/VAP namespace selectors áp đúng tất cả app namespaces, không chỉ namespace lab.

### 22.5. Runtime, giám sát và ứng phó

- [ ] Actual running Pod UID/containerID/imageID được map tới approved OCI digest/platform manifest.
- [ ] Existing unsigned/privileged Pods được inventory và có remediation/exception rõ; không coi bật admission là xong.
- [ ] Image signing và Pod Security results được đối chiếu với vulnerability/SBOM/CI provenance.
- [ ] Runtime event/LSM/seccomp/CNI telemetry có coverage và privacy controls tương ứng.
- [ ] Khi policy bypass/unsigned image ALLOW, có IR runbook, freeze release theo scope và trusted rebuild.
- [ ] Negative image tests không kích hoạt container không tin cậy trên production.
- [ ] Có audit retention, redacted denial evidence, policy revision, time UTC, owner, test runner và confidence.
- [ ] Exceptions có owner/expiry và không mở đường cho workloads ngoài mục tiêu.
- [ ] Completion status chỉ PASS khi positive+negative+source attribution đủ; mọi gaps ghi INCONCLUSIVE/NOT_RUN.
- [ ] Khi signature trust bị compromise, policy cache/trust-roots và running Pods được rà lại.
- [ ] Service SLO, rollout error và Pod availability được xác minh sau security policy changes.

### 22.6. Ma trận đầu ra bốn lab

| Lab | Phương thức | Bằng chứng tối thiểu | Phạm vi khẳng định |
| --- | --- | --- | --- |
| A | JSONL giả lập + `jq` offline | 15 records, 11 PASS/1 FAIL/3 INCONCLUSIVE, reason classification | Test logic và tư duy attribution |
| B | Server-side dry-run sandbox **tùy chọn** | Image/PSA signed positive, unsigned/wrong signer/config negatives, exact denial source | Admission path ở Namespace/policy revision cụ thể |
| C | Static CI/JSON/manifest checks | Rendered objects, rule evaluation và missing field coverage | Desired Pod template logic, không phải chữ ký thật |
| D | Tabletop failure modes | Registry outage, warn-only, FailedCreate, tag TOCTOU decisions | Risk reasoning, không đo cluster thật |

## 23. Câu hỏi tự đánh giá và đáp án gợi ý

### Câu 1. PSA Restricted và image verifier khác nhau thế nào?

**Đáp án:** PSA kiểm Pod configuration theo PSS; image verifier kiểm trusted OCI artifact signature/attestation theo digest/signer policy. Một Pod hardened với unsigned image có thể pass PSA nhưng fail image verifier. Một signed image đặt `privileged:true` có thể pass image verification nhưng bị PSA deny.

### Câu 2. Vì sao cần positive control khi test unsigned image?

**Đáp án:** Nếu webhook đang outage, cấu hình deny-all hoặc registry credentials lỗi, tất cả Pods (kể cả signed) có thể bị deny. Một signed/hardened positive phải pass trong cùng scope và policy revision; sau đó unsigned/hardened negative bị **đúng image verifier** deny mới chứng minh rule.

### Câu 3. Một signed image bị DENY vì issuer không đúng nghĩa là cryptographic signature sai?

**Đáp án:** Không nhất thiết. Chữ ký có thể valid với key/certificate của một actor nhưng actor đó không nằm trong **trusted issuer/subject policy**. Đánh giá cryptographic validity và **authorization to release** là hai điều kiện riêng.

### Câu 4. Nếu only `warn=restricted`, Pod privileged có bị chặn không?

**Đáp án:** Không bởi PSA warn alone; cần `enforce=baseline/restricted` theo policy và version phù hợp. Warning/audit hữu ích khi migration nhưng không thay deny. Nếu image verifier độc lập deny image, đó là kết quả kiểm image trust, không chứng minh PSA enforce.

### Câu 5. Tại sao một Pod bị RBAC Forbidden không chứng minh unsigned signature blocked?

**Đáp án:** Caller thiếu `create pods` sẽ bị authorization deny **trước khi** image verifier đánh giá. Negative security test phải được chạy bằng actor được cấp đúng quyền trên sandbox, và denial source phải trỏ tới image policy.

### Câu 6. Tại sao server-side dry-run an toàn hơn live negative Pod?

**Đáp án:** `dryRun=All` không persist Pod; do đó không chạy image/privileged process. Nó vẫn có thể gọi admission webhook và remote registry, nên chỉ trên sandbox được cấp phép và đúng `sideEffects` support. Nó không kiểm image pull/runtime kernel protection và không đồng nghĩa live rollout.

### Câu 7. Nếu `kubectl create --dry-run=server` báo image verifier timeout, đánh giá thế nào?

**Đáp án:** **INCONCLUSIVE** về việc image có signature hay không. Có thể ghi fail-closed availability behavior nếu request bị từ chối, nhưng không gọi “unsigned negative PASS”. Phải kiểm registry/trust/cert/webhook health, chạy lại positive+negative sau khi dependency hoạt động.

### Câu 8. Mẫu VAP check `image.contains('@sha256:')` có verify chữ ký không?

**Đáp án:** Không. Nó chỉ phát hiện substring trong image field và có thể bị bypass bởi format không chuẩn. VAP/CEL không tự truy registry hay validate Sigstore signatures. Cần một cryptographic verifier và require immutable digest được resolver xác thực.

### Câu 9. Image index signed có đồng nghĩa mọi platform image được kiểm không?

**Đáp án:** Phụ thuộc policy subject và OCI mapping. Index và child manifests có digests khác; verifier có thể chỉ kiểm index hoặc thêm constraints cho children. Test phải ghi **index digest, platform-specific digest, trust policy và actual runtime imageID**, không so một digest không có ngữ cảnh.

### Câu 10. Nếu unsigned và privileged cùng xuất hiện, một DENY chứng minh cả hai controls không?

**Đáp án:** Không. Policy đầu tiên có thể từ chối trước khi policy khác được gọi. Phải có **unsigned-only/hardened** test với image policy deny và **privileged-only/signed** test với PSA deny. Sau đó dùng combined test để kiểm không có đường allow bất ngờ.

### Câu 11. Deployment object đã được API server tạo, nhưng 0 replicas ready: đây có phải signature bypass?

**Đáp án:** Không kết luận chỉ từ đó. PSA enforce được áp khi Pod creation; ReplicaSet có thể nhận `FailedCreate` do signature/PSA policy. Cần đọc controller events và Pod creation attempts. CI nên render/validate trước deploy để phát hiện sớm.

### Câu 12. Vì sao `imagePullPolicy: Always` không thay signature admission?

**Đáp án:** Pull policy liên quan resolve/pull/cache khi kubelet start container, không mặc định xác thực signer, issuer, provenance. Với tag mutable còn có TOCTOU; policy nên pin verified digest và đối chiếu runtime `imageID`.

### Câu 13. Có nên đổi webhook `failurePolicy=Ignore` để một image signed deploy được khi registry outage?

**Đáp án:** Không làm tự phát. Đây là trade-off fail-open có thể cho unsigned image đi qua. IR/SRE/security owners phải xem alternative registry/trust/caching, khôi phục verifier, dùng scoped break-glass exception nếu thật sự cần, lưu approval/TTL và re-test. Không mở Ignore toàn cluster để làm bài lab.

### Câu 14. Chữ ký hợp lệ có chứng minh Kubernetes Pod không có privilege escalation không?

**Đáp án:** Không. Signature bảo đảm artifact subject/signer trust, không kiểm `securityContext` trong PodSpec. Cần PSA/VAP, Linux capabilities, seccomp/LSM, least-privilege RBAC, NetworkPolicy và runtime monitoring.

### Câu 15. Khi nào test suite được phép báo `PASS`?

**Đáp án:** Khi **fixtures thực sự được thực thi trong đúng phạm vi**, positive signed/hardened ALLOW, isolated negatives DENY bởi **đúng control**, verification dependencies healthy, policy versions/scope/exemptions được ghi, runtime identity được rà nếu test yêu cầu và không còn unknown gaps. Nếu parser/dry-run/registry fail, dùng `NOT_RUN`/`INCONCLUSIVE`; **“đã viết test” không đồng nghĩa “đã chạy test”**.

### Câu 16. Nếu một Namespace bị exempt khỏi PSA, có thể xem signed image verification là đủ không?

**Đáp án:** Không. Signer trust không hạn `privileged`, `hostPID`, `hostPath` hay capabilities. Namespace hạ tầng có ngoại lệ cần exact owners, specialized controls và node isolation; app Namespace không nên dùng exemption chung. Dù unsigned images bị block, elevated Pod config vẫn có thể nguy hiểm.

### Câu 17. Khi production policy mới bật, Pods đã chạy với unsigned image có tự biến mất không?

**Đáp án:** Không. Admission chỉ kiểm các requests thuộc scope, không tự stop running processes. Phải inventory live Pod UID/imageID/node, review controller templates/GitOps revisions và rollout/replace/cô lập theo SRE/IR approval. Xóa tag từ registry cũng không tự hủy instance cũ.

### Câu 18. Làm sao biết một “signature missing” không phải lỗi mirror?

**Đáp án:** So subject digest/registry source/mirror, OCI referrers, verifier transport/auth errors, trust store, cache và artifact distribution. Nếu registry gốc có signature nhưng mirror không có referrers, đó là **distribution/verification availability gap**, không phải bằng chứng image chắc chắn unsigned; resolve và re-test theo policy.

### Câu 19. Nếu image verifier chỉ kiểm `containers[]` thì cần làm gì?

**Đáp án:** Review/init/sidecar/ephemeral container images, API subresources và controller CRDs; thêm policy coverage và regression tests theo product/version. Không trực tiếp tạo privileged ephemeral container để thử trên production. Dùng offline AdmissionReview fixtures hoặc sandbox được phê duyệt.

### Câu 20. Một security policy bị deny all có thể “an toàn hơn” và coi như PASS?

**Đáp án:** Không. Deny all có thể gây outage và không chứng minh classifier hoạt động. Một hệ thống an toàn cần **đồng thời chặn vi phạm và cho phép workload hợp lệ**. Vì vậy positive control và availability/latency metrics là bắt buộc.

## 24. Tài liệu kỹ thuật tham khảo và cách kiểm theo phiên bản

### 24.1. Kubernetes admission, Pod Security, RBAC và image lifecycle

1. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): chuỗi admission, built-in plugins và ảnh hưởng tới workload resources.
2. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): các field Baseline/Restricted theo version, bao gồm privileged, host namespaces, hostPath, capabilities, seccomp và non-root.
3. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): Namespace `enforce/audit/warn`, policy version pinning, exemptions và workload-controller behavior.
4. [Kubernetes — Enforce the Pod Security Standards with Namespace Labels](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/): cách dùng Namespace labels và sự khác nhau giữa modes.
5. [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL validation, `ValidatingAdmissionPolicyBinding`, `validationActions` và `failurePolicy`.
6. [Kubernetes — ValidatingAdmissionPolicy API v1](https://kubernetes.io/docs/reference/kubernetes-api/admissionregistration/validating-admission-policy-v1/): schema, resource matching và failure semantics.
7. [Kubernetes — ValidatingAdmissionPolicyBinding API v1](https://kubernetes.io/docs/reference/kubernetes-api/admissionregistration/validating-admission-policy-binding-v1/): binding scope và `Deny/Warning/Audit` combinations.
8. [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/): validating/mutating webhook configurations, timeout, side effects/dry-run và failure policies.
9. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): phân biệt authorization denial với admission policy denial.
10. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image tags/digests, `imagePullPolicy`, manifest index/architecture và kubelet image lifecycle.
11. [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): request audit records và privacy/retention considerations.
12. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): controller rollout, ReplicaSets, desired/available replicas và conditions.

### 24.2. Image trust, OCI và policy engine

13. [OCI — Image Format Specification](https://github.com/opencontainers/image-spec/blob/main/spec.md): image manifest/config/layers/descriptors và digest identity.
14. [OCI — Image Index Specification](https://github.com/opencontainers/image-spec/blob/main/image-index.md): multi-platform image index, child manifests và platform descriptors.
15. [OCI — Distribution Specification](https://github.com/opencontainers/distribution-spec/blob/main/spec.md): manifest registry API, content-addressed references và distribution behavior.
16. [Sigstore — Cosign Verify](https://docs.sigstore.dev/cosign/verifying/verify/): kiểm cryptographic signatures, public-key/keyless certificate identity và OCI image verification.
17. [Sigstore — Overview](https://docs.sigstore.dev/): components/trust model, certificates, transparency và artifact signing; dùng trust roots theo deployment profile.
18. [Kyverno — Verify Images](https://kyverno.io/docs/policy-types/cluster-policy/verify-images/): `verifyImages`, attestors, digest pinning, signature/attestation verification và generated controller rules. **Chỉ dùng đúng schema theo Kyverno version thực tế**.
19. [Kyverno — Policy Testing](https://kyverno.io/docs/testing/policies/): test rules/fixtures trước khi policy được enforce.
20. [OPA Gatekeeper](https://open-policy-agent.github.io/gatekeeper/website/docs/): cấu hình policy-as-code, constraints và phạm vi kiểm admission; không mặc định có remote OCI signature verification.
21. [SLSA — Supply-chain Security Framework](https://slsa.dev/spec/): provenance, trusted builders và artifact subjects cho các release gates.

### 24.3. Tiêu chí sử dụng tài liệu chính thức

- **Pin exact version:** Kubernetes server minor, PSA policy version, Kyverno/Gatekeeper/Sigstore verifier versions, CRI/runtime and registry implementation.
- **Không copy blindly:** các API/feature gates như VAP, image volumes, native sidecars hoặc Windows-specific PSS behavior có thể đổi theo minor version.
- **Kiểm trust material:** Fulcio/Rekor/TUF roots hoặc private CA/key trust cần issuer/subject/expiry/revocation behavior cụ thể; không dùng global “any signer”.
- **Đọc admission failure semantics:** `failurePolicy: Ignore/Fail`, webhook `sideEffects`, timeout và `validationActions` quyết định ý nghĩa của một DENY.
- **Gắn kết quả với actual scope:** một test PASS chỉ đúng với fixture, policy revision, namespace, cluster, image subject và thời gian đã ghi.
- **Tránh thao tác destructive:** các ví dụ policy, Namespace và Pod negative trong bài chỉ để review hoặc dry-run sandbox, không phải yêu cầu sửa production.

## Kết luận

**Kiểm chứng admission hiệu quả phải chủ động tạo trường hợp “nên bị từ chối” và “phải được chấp nhận” trong một môi trường an toàn.** Với image chưa ký, điều cần chứng minh là **image signature/verifier policy từ chối đúng OCI digest vì thiếu trusted signature/identity/provenance**, chứ không chỉ API trả lỗi do thiếu RBAC, registry timeout hay Pod cấu hình sai. Với Pod vi phạm, điều cần chứng minh là **PSA/VAP/config policy deny đúng field như `privileged`, `hostPID`, `hostIPC`, `hostNetwork` hoặc `hostPath`**, trong khi một image trusted được verifier chấp nhận.

Một quy trình thực tế gồm **preflight policy scope → positive signed/hardened baseline → isolated unsigned/wrong-signer negatives → isolated privileged/host-path/namespace negatives → failure-mode và exception tests → CI rendered-manifest checks → actual Pod imageID/rollout evidence → regression và audit**. Từng bước có expected, observed, denial source, version, owner, timestamp và trạng thái `PASS/FAIL/INCONCLUSIVE/NOT_RUN`. Đừng báo PASS khi chỉ có warning, khi chính RBAC từ chối, khi không truy được registry, hoặc khi Pod âm tính còn chưa được đưa qua verifier.

Trong **DEVSECOPS_CONTAINER_SECURITY**, admission là một lớp phòng ngừa giữa software supply chain và Kubernetes runtime: **OCI digest + trusted signer/provenance + Pod Security Restricted + least-privilege controls** phải cùng hoạt động. Những Pods đã chạy trước khi policy đổi vẫn cần **runtime inventory, monitoring và incident response**. **Không chạy image chưa ký hay Pod privileged thật trên production để chứng minh policy**; dùng dữ liệu tổng hợp, kiểm tra read-only và server-side dry-run có phê duyệt như trong các lab. Khi không đủ dữ liệu, báo **INCONCLUSIVE**, không đoán hoặc che lấp khoảng trống bằng một DENY không đúng nguồn.
