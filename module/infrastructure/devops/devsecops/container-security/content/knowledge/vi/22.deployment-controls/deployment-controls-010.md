# Ngoại lệ, quyền miễn trừ và xử lý khi bộ kiểm tra không sẵn sàng

Một pipeline CI/CD có thể kiểm tra CVE, SBOM, chữ ký image và provenance trước khi triển khai. Kubernetes còn kiểm tra manifest qua Pod Security Admission, ValidatingAdmissionPolicy hoặc admission webhook. Nhưng có hai tình huống dễ gây nhầm lẫn:

- **Chính sách thực sự phát hiện vi phạm:** image chưa ký, Pod đặc quyền, nguồn registry sai hoặc lỗ hổng vượt ngưỡng.
- **Bộ kiểm tra không đưa ra kết luận:** scanner hết hạn kết nối, registry không phản hồi, webhook timeout, TLS certificate lỗi, hoặc kho bằng chứng provenance không thể truy cập.

Hai tình huống này phải có **quyết định khác nhau**. Không được biến “không quét được” thành “quét xong và an toàn”, cũng không nên cấu hình một webhook ngoại vi làm tê liệt mọi hoạt động cứu hộ của cluster khi bản thân webhook gặp sự cố.

Bài này thuộc chương **Kiểm soát triển khai** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**, kết nối bảo mật container từ build, quét lỗ hổng, SBOM, xác minh image, registry đến bảo vệ workload khi chạy. Trọng tâm là **ngoại lệ có phê duyệt, quyền miễn trừ có phạm vi, lựa chọn fail-open/fail-closed và khả năng phục hồi khi công cụ bảo mật không sẵn sàng**.

> **Nguyên tắc:** Ngoại lệ hợp lệ là một quyết định chấp nhận rủi ro **cụ thể, tạm thời, có người chịu trách nhiệm và có bằng chứng**. Không có kết quả kiểm tra vì lỗi kỹ thuật **không phải** một ngoại lệ đã được phê duyệt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **policy violation**, **checker error**, **unknown/unverified**, **approved exception** và **successful validation** ở các cổng CI, GitOps và Kubernetes admission.
2. Giải thích đúng `failurePolicy: Fail/Ignore` của admission webhook, sự khác biệt giữa **lỗi gọi checker** và **webhook chủ động từ chối**, cùng các chế độ `Deny/Warn/Audit` của ValidatingAdmissionPolicy.
3. Lập hồ sơ ngoại lệ theo đúng image digest, policy ID, workload, namespace, môi trường, thời hạn, người duyệt và biện pháp bù trừ.
4. Nhận diện rủi ro từ Pod Security Admission exemptions, namespace selectors, webhook exclusions, quyền sửa policy và “break-glass” không có kiểm soát.
5. Chọn fail-closed/fail-open **theo mức rủi ro và kiến trúc của từng lớp**, tránh cả bypass bảo mật lẫn outage do vòng phụ thuộc.
6. Thiết kế bộ kiểm tra có tính sẵn sàng, metrics, log, kịch bản khôi phục và rollback; phân tách trách nhiệm CI/platform/security/on-call.
7. Thực hành audit chỉ đọc, kiểm thử Pod Security Admission dương/âm bằng server-side dry-run và mô phỏng tình huống checker offline **không làm hỏng admission production**.
8. Kiểm chứng trạng thái cuối: ngoại lệ hết hạn được thu hồi, policy hoạt động trở lại, các bản phát hành đã được cho qua phải được quét/bổ sung bằng chứng.

## 1. Cổng kiểm soát triển khai nằm ở đâu?

```mermaid
flowchart TD
    S["Source + PR"] --> B["CI build và dependency scan"]
    B --> E["SBOM, provenance và image signature"]
    E --> R["Registry quarantine / promotion"]
    R --> G["GitOps / release approval"]
    G --> A["Kubernetes API admission"]
    A --> W["Workload chạy trên node"]
    W --> O["Runtime telemetry và continuous compliance"]
    X["Exception registry có owner + TTL"] -. "Quyết định có phạm vi" .-> B
    X -. "Quyết định có phạm vi" .-> G
    X -. "Quyết định có phạm vi" .-> A
    H["Incident / recovery process"] -. "Giám sát và khắc phục" .-> X
```

Các cổng có đối tượng và khả năng độc lập:

| Cổng | Dữ liệu cần kiểm chứng | Thất bại có thể do | Người chịu trách nhiệm chính |
| --- | --- | --- | --- |
| PR / CI | IaC/Pod YAML, SAST, dependencies, CVE, secrets | Tool exit lỗi, mất nguồn CVE, timeout, policy violation | Đội CI + app/security |
| Image promotion | Digest, SBOM, chữ ký, attestation, registry ACL | Registry/signature verification service lỗi, signer sai | Release/platform + supply-chain security |
| GitOps | Diff manifest, quyền deploy, phê duyệt ngoại lệ | Git unavailable, drift, thiếu evidence, quyền sai | Platform + release manager |
| API admission | Pod spec, RBAC/PSA, policy CEL/webhook, image trust | Policy deny, webhook lỗi TLS/network, policy eval error | Cluster security + platform |
| Runtime | Thao tác tiến trình, drift, network, filesystem | Thiếu sensor, mất kết nối telemetry, alert thật | SOC + workload owner |

**Không chuyển trạng thái “đã scan ở CI” thành “sẽ luôn được bảo vệ khi deploy”**: image tag có thể đổi, controller có thể tạo Pod mới, và source deploy trực tiếp có thể bỏ qua CI. Nên neo bằng **immutable digest + signed attestations + admission + audit**.

### 1.1 Sơ đồ phân loại kết quả của một checker

```mermaid
flowchart TD
    Q["Nhận yêu cầu kiểm tra"] --> C{"Checker và bằng chứng khả dụng?"}
    C -- "Không" --> U["CHECK_ERROR / UNKNOWN"]
    C -- "Có" --> P{"Policy được đáp ứng?"}
    P -- "Có" --> OK["PASS"]
    P -- "Không" --> V["POLICY_VIOLATION"]
    V --> EX{"Có ngoại lệ hợp lệ, đúng phạm vi?"}
    EX -- "Có" --> AE["APPROVED_EXCEPTION + kiểm soát bù trừ"]
    EX -- "Không" --> BL["BLOCK"]
    U --> H{"Rủi ro + đường khôi phục?"}
    H -- "Cổng bảo mật trọng yếu" --> HOLD["HOLD / không promotion"]
    H -- "Bước không trọng yếu có kiểm soát" --> DEG["DEGRADED + ghi nợ kiểm chứng"]
```

Đồ thị là **quy trình quyết định của tổ chức**, không phải state machine tự động của Kubernetes. Với webhook, xử lý lỗi phụ thuộc `failurePolicy`; với CI, tổ chức phải lập trình rõ hành vi tương ứng.

## 2. Năm trạng thái quyết định không được đánh đồng

| Trạng thái | Ý nghĩa | Thường xử lý tại production |
| --- | --- | --- |
| `PASS` | Checker trả kết quả hợp lệ, đủ bằng chứng, không vi phạm rule áp dụng | Tiếp tục phát hành |
| `POLICY_DENY` | Check hoàn tất và phát hiện vi phạm | Chặn hoặc yêu cầu ngoại lệ hợp lệ |
| `CHECK_ERROR` | Không gọi được checker, timeout, crash, parse lỗi, chữ ký evidence không xác minh được | Giữ bản phát hành; điều tra khả dụng và thử lại có kiểm soát |
| `UNKNOWN` | Kết quả thiếu, bằng chứng quá hạn/không khớp digest, không đủ thông tin | Không gán PASS; theo chính sách có thể HOLD |
| `APPROVED_EXCEPTION` | Vi phạm xác định đã được duyệt theo điều kiện rõ ràng và chưa hết hạn | Cho qua **chỉ** mục tiêu/phạm vi có trong hồ sơ, kèm compensating controls và audit |

Phân biệt thêm:

- **Lỗi kiểm tra** không có nghĩa checker trả về `allowed: false`.
- **Warning** không đồng nghĩa ngoại lệ; người dùng có thể nhận warning nhưng không có bản ghi chấp nhận rủi ro.
- **CI job màu xanh** không đủ nếu scanner bị đánh dấu `continue-on-error` hoặc gate bỏ qua một bước mà không kiểm tra `outcome`.
- **Không có lỗ hổng được báo** khác với **đã kiểm tra đầy đủ** nếu vulnerability DB hoặc SBOM không được cập nhật.
- **Ngoại lệ CVE của một digest** không tự động miễn trừ các lỗi khác như Pod privileged, không có chữ ký hay truy cập Secret trái phép.

### 2.1 Ma trận test tối thiểu

| Case | Checker reachable? | Policy verdict | Có ngoại lệ hợp lệ? | Kỳ vọng |
| --- | --- | --- | --- | --- |
| Positive | Có | PASS | Không cần | ALLOW |
| Negative | Có | DENY | Không | DENY |
| Exception | Có | DENY | Có, đúng scope & TTL | CONDITIONAL ALLOW + audit |
| Exception mismatch | Có | DENY | Không khớp digest/namespace | DENY |
| Scanner down | Không | Không biết | Dù có ticket cũ | HOLD/INCONCLUSIVE đối với gate trọng yếu |
| Evidence stale | Có | Không xác minh được | Không | HOLD |
| Expired approval | Có | DENY | Đã hết TTL | DENY |
| Policy service unavailable | Không | Không biết | Không | Áp `failurePolicy` đã được thiết kế; alert/sự cố |

## 3. Cơ chế Kubernetes: fail-open, fail-closed, Warn và Audit

### 3.1 `failurePolicy` của admission webhook

Webhook động được cấu hình qua `ValidatingWebhookConfiguration` hoặc `MutatingWebhookConfiguration`. Trên webhook:

- `failurePolicy: Fail`: nếu API server **gặp lỗi gọi hoặc xử lý webhook**, yêu cầu admission tương ứng bị từ chối.
- `failurePolicy: Ignore`: nếu webhook **lỗi**, API server bỏ qua kết quả từ webhook đó rồi tiếp tục qua các bước kiểm tra khác; **không** có nghĩa bỏ qua mọi policy hoặc quyền RBAC.
- Mặc định hiện hành trong API webhook là `Fail` khi không khai báo.
- `timeoutSeconds` cho phép giới hạn thời gian chờ trong khoảng **1–30 giây**, mặc định **10 giây**. Timeout được xử lý theo `failurePolicy`.

Điểm rất quan trọng: webhook trả về AdmissionReview hợp lệ với **`allowed: false`** là **chủ động từ chối**. `failurePolicy: Ignore` **không biến kết quả từ chối hợp lệ đó thành được chấp nhận**. `Ignore` chỉ áp dụng cho lỗi/timeout/response không hợp lệ và các lỗi thuộc phạm vi failure policy.

| Webhook | Kết quả | `Fail` | `Ignore` |
| --- | --- | --- | --- |
| Reachable | `allowed: true` | Tiếp tục các policy khác | Tiếp tục các policy khác |
| Reachable | `allowed: false` | DENY | **DENY** |
| Timeout/TLS/network error | Không có verdict hợp lệ | DENY | Bỏ qua webhook lỗi, tiếp tục admission |
| Lỗi HTTP hoặc response không hợp lệ | Không có verdict hợp lệ | DENY | Bỏ qua webhook lỗi, tiếp tục admission |

**Không cấu hình mọi validating webhook thành Ignore chỉ để “cluster luôn deploy được”**: với image signature, SA restrictions hoặc host-access policies, làm vậy có thể tạo cửa sổ deploy nguy hiểm khi checker mất kết nối.

### 3.2 Mutating webhook và validating webhook có mục đích khác

- **Mutating webhook** thay đổi object (thêm default/sidecar/labels). Kubernetes khuyến nghị trong nhiều tình huống cho mutating webhooks fail-open và dùng lớp **validating** để kiểm tra trạng thái cuối, nhằm tránh outage vì thiếu thay đổi không trọng yếu. Đây là gợi ý kiến trúc, **không áp dụng bừa bãi** nếu mutation chính là biện pháp bảo vệ bắt buộc.
- **Validating webhook** kiểm tra và cho phép/từ chối. Với ràng buộc bảo mật cốt lõi, thường chọn fail-closed và thiết kế high availability, dependency-free.
- Nếu mutation tạo ra field bắt buộc để workload an toàn, validating policy phải bảo đảm object cuối **không được chấp nhận** khi field đó thiếu, kể cả mutator timeout.

Ví dụ: webhook A thêm nhãn owner, webhook B xác minh nhãn bắt buộc. Khi A down, một workload không có nhãn không nên được nhận nếu nhãn là control bắt buộc; B phải phát hiện và từ chối.

### 3.3 ValidatingAdmissionPolicy (CEL, in-process)

`ValidatingAdmissionPolicy` đánh giá chính sách CEL trong control plane mà không cần một HTTP webhook riêng cho mỗi request. Hai khái niệm cần tách:

1. `spec.failurePolicy: Fail/Ignore`: cách xử lý **lỗi đánh giá/chính sách/parameter**.
2. `ValidatingAdmissionPolicyBinding.spec.validationActions`: `Deny` (chặn vi phạm), `Warn` (trả HTTP Warning), `Audit` (đánh dấu trong audit event).

Ví dụ binding `validationActions: [Warn, Audit]` **không chặn** một biểu thức trả false; binding `[Deny, Audit]` sẽ chặn khi validation false. Không dùng `Deny` và `Warn` chung trong cùng binding vì API không cho phép tổ hợp đó. Khi đánh giá gặp **lỗi** với `failurePolicy: Fail`, binding actions điều khiển tác động; `failurePolicy: Ignore` bỏ qua lỗi, **không** bỏ qua kết quả false hợp lệ.

Nếu policy tham chiếu `paramRef` thì `parameterNotFoundAction` phải được cấu hình đúng: `Allow` có thể coi thiếu parameter là pass; `Deny` phối hợp `failurePolicy: Fail` có thể chặn. Thiếu đối tượng cấu hình không nên mặc định là cho qua nếu policy chứa rule an toàn cốt lõi.

### 3.4 PSA exemption không phải `failurePolicy`

**Pod Security Admission (PSA)** hỗ trợ mức `privileged`, `baseline`, `restricted` và hành vi namespace label `enforce/warn/audit`. Ngoài ra API server có thể được cấu hình **exemptions** (ví dụ theo authenticated username, RuntimeClassName hoặc namespace). Các request phù hợp với exemption được bỏ qua cả **enforce, warn và audit** của PSA. Đây là ngoại lệ hệ thống mạnh hơn việc nhìn thấy một warning.

Đặc biệt, phần lớn Pod do controller tạo ra; exempt một **end-user** không nhất thiết giúp Pod do Deployment controller tạo ra được exempt. Đừng tự suy luận rằng mọi exemption theo người dùng cũng áp dụng cho workload controller.

## 4. Ngoại lệ, miễn trừ, bỏ qua checker và break-glass khác nhau thế nào?

| Cơ chế | Mục đích đúng | Rủi ro nếu dùng sai |
| --- | --- | --- |
| **Policy exception** | Chấp nhận một vi phạm đã phân tích, phạm vi/TTL rõ | Mở rộng sang digest/namespace khác hoặc không thu hồi |
| **Exemption** | Bỏ một nhóm đối tượng khỏi một policy cụ thể khi có lý do hệ thống | Giảm audit/enforcement trên cả vùng, nhất là PSA static exemptions |
| **Warn/Audit-only** | Quan sát vi phạm trong rollout chính sách trước enforcement | Tưởng có chặn trong khi chỉ ghi nhận |
| **Ignore on error** | Giảm tác động khi checker không sẵn sàng ở lớp phù hợp | Mất bảo vệ trong outage hoặc khi bị cố ý gây timeout |
| **Break-glass** | Phục hồi khẩn cấp, có phê duyệt/giám sát/TTL, rollback | Người vận hành tự sửa policy toàn cluster, không có bằng chứng |
| **Disable scanner** | Không phải cách giải quyết chuẩn cho vi phạm/timeout | CI xanh mà artifact chưa hề được xác minh |
| **Compensating control** | Giảm hậu quả trong thời gian ngoại lệ tồn tại | Dễ chỉ là lời hứa nếu không có người vận hành và test |

### 4.1 Ranh giới ngoại lệ nên hẹp đến đâu?

Một ngoại lệ trưởng thành có thể ràng buộc đồng thời:

- **Rule ID** duy nhất: ví dụ `CVE-HIGH-REVIEW`, không miễn mọi chính sách.
- **Artifact immutable digest**: ví dụ SHA-256 digest của image đã quét, không cho phép mọi tag `latest`.
- **Namespace/môi trường**: `staging` không tự mở đường cho `production`.
- **Workload**: tên Deployment/Job và ServiceAccount cụ thể.
- **Thời gian**: `notBefore`, `expiresAt` theo UTC, không “until further notice”.
- **Người phê duyệt** khác với người yêu cầu, người chịu trách nhiệm thực hiện và người chấp nhận rủi ro.
- **Biện pháp bù trừ**: egress allowlist, quyền API tối thiểu, cách ly node/namespace, tăng giám sát, hạn chế data access.
- **Phương án thu hồi**: sửa code, đổi image, thay policy, revoke access hoặc rollback.

Đừng gom các ràng buộc thành một nhãn `security-exempt=true` mà workload owner tự sửa được. Một nhãn dễ viết nhưng quá rộng có thể biến ngoại lệ có hạn thành khả năng miễn trừ không giới hạn.

### 4.2 Mẫu hồ sơ ngoại lệ — dữ liệu quản trị, KHÔNG phải Kubernetes CRD

```yaml
# MẪU ticket/GitOps record: không kubectl apply.
exceptionId: SEC-2026-042
policyId: CVE-HIGH-REVIEW
scope:
  cluster: staging-cluster
  namespace: invoice-staging
  workloadKind: Deployment
  workloadName: invoice-api
  imageDigest: "sha256:<digest-da-xac-minh>"
reason: "Thư viện chưa có bản vá; chức năng bị ảnh hưởng không được sử dụng"
riskOwner: "application-security-owner"
requestedBy: "invoice-team"
approvedBy:
  - "security-reviewer"
  - "platform-release-approver"
validFrom: "2026-12-14T00:00:00Z"
expiresAt: "2026-12-18T00:00:00Z"
compensatingControls:
  - "Chặn egress ngoài các đích đã duyệt"
  - "Giảm quyền ServiceAccount, không gắn cloud admin role"
  - "Giám sát bất thường theo image digest và namespace"
evidence:
  findingId: "CVE-EXAMPLE-ONLY"
  scannerReportDigest: "sha256:<digest-bao-cao>"
  ticketUrl: "https://tickets.example.invalid/SEC-2026-042"
rollback: "Rollback về digest trước đó nếu điều kiện bù trừ thất bại"
```

Ngày và digest minh họa phải được thay bằng giá trị thực qua quy trình duyệt. Ticket là **record**, không tự động có tác dụng với Kyverno, Gatekeeper, VAP hoặc CI. Để áp dụng, platform phải lập trình/gắn policy controller đúng hệ thống, bảo vệ quyền sửa record, kiểm tra chữ ký/approval và thu hồi tự động khi hết hạn.

### 4.3 Chọn rủi ro nào có thể nhận ngoại lệ?

| Vi phạm | Quy tắc đề xuất | Vì sao |
| --- | --- | --- |
| Image từ registry không tin cậy, sai signer hoặc thiếu provenance bắt buộc | **Block**, chỉ ngoại lệ sau security escalation rất nghiêm ngặt nếu có cơ chế xác minh thay thế | Không xác định được nguồn và tính toàn vẹn |
| Lộ secret/credential còn hiệu lực trong image/log | **Block + rotate/revoke**, không chỉ ghi ticket | Dữ liệu có thể đã bị lộ và còn giá trị |
| Pod privileged/hostPath/host namespaces | **Block** theo PSA/policy; workload hệ thống cần exemption có phạm vi và review | Rủi ro host escape hoặc leo quyền |
| CVE cao nhưng không reachable, có proof và bù trừ | Có thể **ngoại lệ ngắn hạn** theo digest/policy/owner | Rủi ro được đánh giá và kiểm soát |
| Một metric tùy chọn chưa có do sensor lag | Có thể degraded có giám sát và recheck | Không làm mất ràng buộc bảo mật cốt lõi |
| Scanner/KMS/signature verification unavailable | **HOLD** cho cổng xác minh trọng yếu | Không có đủ bằng chứng cho quyết định phát hành |

Không có bảng nào thay thế threat model và chính sách chấp nhận rủi ro của tổ chức.

## 5. Quy trình cấp, kiểm soát và thu hồi ngoại lệ

### 5.1 Chu kỳ xử lý

```mermaid
flowchart TD
    A["Ticket yêu cầu ngoại lệ"] --> B["Kiểm chứng policy finding và image digest"]
    B --> C["Risk assessment + compensating controls"]
    C --> D{"Owner và security/phê duyệt?"}
    D -- "Không" --> R["REJECT"]
    D -- "Có" --> E["Record scope + TTL + audit"]
    E --> F["Phát hành có điều kiện"]
    F --> G["Monitor + tái quét + theo dõi remediation"]
    G --> H{"Hết hạn hoặc điều kiện thay đổi?"}
    H -- "Có" --> I["Revoke exception, re-enforce policy"]
    H -- "Không" --> G
    I --> J["Verify no residual exemption + close ticket"]
```

Người yêu cầu không nên tự phê duyệt ngoại lệ cho chính mình. Đối với quyền sửa exemptions/webhook configuration và bypass GitOps, áp dụng separation of duties, quyền Just-in-Time, ghi nhận approval và audit trail.

### 5.2 Bộ bằng chứng phải có

1. Artifact digest, source commit, builder/provenance, report scanner và policy version.
2. Phân tích mức độ ảnh hưởng đến dữ liệu, host, cloud IAM và mạng; vì sao bản vá/rollback chưa khả thi.
3. Phạm vi exception chính xác, danh tính được phép dùng và chính sách bù trừ đã kiểm chứng.
4. Approval/acceptance gồm người duyệt, thời gian, hiệu lực/hết hạn và ticket.
5. Log admission hoặc CI quyết định `APPROVED_EXCEPTION` và mối liên hệ tới digest/ticket.
6. Kiểm thử dương/âm: artifact được miễn đúng scope được phép; artifact ngoài scope, hết hạn hoặc không còn bù trừ bị chặn.
7. Bằng chứng thu hồi: exception object/record hết hiệu lực, policy quay lại enforcing, workload đã khắc phục.

### 5.3 Những ngoại lệ nguy hiểm cần tránh

- Exception theo toàn namespace `kube-system`/mọi controller mà không giới hạn resource/identity.
- Exempt toàn bộ `system:serviceaccounts` hoặc tài khoản bot CI quyền rộng.
- Chỉ cần label do chính developer tự thêm để bypass image signer/policy.
- Đặt `failurePolicy: Ignore` vĩnh viễn khi chưa có kiểm tra bù trừ.
- Gia hạn tự động không review, không kiểm tra lỗ hổng và chưa thu hồi credential.
- Sửa `ValidatingWebhookConfiguration`, `ValidatingAdmissionPolicyBinding` hoặc PSA exemptions trên production bằng lệnh thủ công, không có change record.

## 6. Thiết kế kiểm soát cho nhiều cơ chế policy khác nhau

| Cơ chế | Phạm vi ngoại lệ / cấu hình | Đặc điểm cần nhớ |
| --- | --- | --- |
| Pod Security Admission | Namespace labels `enforce/warn/audit`; static exemptions theo username, RuntimeClass hoặc namespace | Static exemption bỏ qua cả ba hành vi, cần quyền cluster admin; không phải ticket tự hết hạn |
| ValidatingAdmissionPolicy | `matchConstraints`, `matchResources` trong binding, CEL/parameters, `validationActions` | Giới hạn binding theo namespace/resource; bảo vệ labels/parameter và quyền sửa binding |
| Validating webhook | `rules`, `namespaceSelector`, `objectSelector`, `matchConditions`, `failurePolicy` | Selector có thể mở bypass khi nhãn bị điều khiển; timeout/availability là rủi ro riêng |
| Kyverno | PolicyException hoặc rule-specific exclusion tùy phiên bản/loại policy | Kiểm tra API group/version, flags bật ngoại lệ, namespace được phép và RBAC |
| Gatekeeper/OPA | Constraint/match/exclusion và exception mechanism theo bản cài đặt | Theo dõi policy templates, constraint edits, exemption config và audit |
| CI/GitOps | Approval workflow, evidence attestation, allowlist theo artifact | Không cho developer có quyền sửa gate tự phê duyệt ngoại lệ |

**Ví dụ về Kyverno:** cơ chế `PolicyException` trong các phiên bản mới có thể không bật mặc định; loại CRD, trường policy references và hành vi bù trừ phụ thuộc phiên bản. Đọc tài liệu ứng với bản Kyverno đã cài, và quản lý exception trong namespace riêng có RBAC, thay vì sao chép một mẫu CRD không tương thích vào cluster.

**Đối với PSA:** người dùng có thể hiểu sai rằng `pod-security.kubernetes.io/warn=restricted` là chặn; thực ra warn không chặn. Còn exemption cấu hình ở admission plugin có thể khiến request **không được warn/audit** bởi PSA; cần telemetry từ những lớp khác để bù lại.

## 7. Lựa chọn fail-closed hay fail-open theo lớp

### 7.1 Khi nào cần fail-closed?

Với kiểm soát bảo vệ integrity/identity/trust root, nguyên tắc thường là **không promotion hoặc deploy khi chưa có bằng chứng hợp lệ**:

- Kiểm tra chữ ký image/provenance do tổ chức bắt buộc.
- Chặn image đến từ registry không tin cậy.
- Chặn Pod privileged/hostPath hoặc workload identity sai policy.
- Kiểm tra secret leak hoặc policy chống data exfiltration cốt lõi.
- KMS/cryptographic verification thất bại nên không thể xác định khóa tin cậy.

Fail-closed ở admission có thể ảnh hưởng workload mới/restart; phải đầu tư HA và recovery path, không đơn thuần đặt `Fail` rồi bỏ mặc dependency.

### 7.2 Khi nào có thể fail-open có kiểm soát?

Một số **mutating webhook** chỉ gắn thông tin bổ sung hoặc một telemetry tag không bắt buộc để giữ an toàn; có thể dùng `Ignore` nếu một validating policy khác kiểm tra kết quả cuối quan trọng và có cảnh báo outage. Đối với bước observability không trọng yếu, CI có thể ghi trạng thái `DEGRADED` và tạo ticket recheck.

Điều kiện bắt buộc khi chọn fail-open:

1. Có danh mục rõ **rủi ro còn lại khi checker không chạy**.
2. Có policy/kiểm soát bù trừ độc lập vẫn thực thi.
3. Có cảnh báo và SLO outage; không âm thầm biến “checker down” thành PASS.
4. Có cách truy lại workload/artifact đã đi qua cửa sổ degraded để **revalidate**.
5. Có người chịu trách nhiệm và quy trình quay lại trạng thái bình thường.

### 7.3 Ma trận quyết định mẫu

| Tầng | Thất bại | Xử lý mặc định đề xuất | Lưu ý |
| --- | --- | --- | --- |
| CI image signature | Signer/trust verification không khả dụng | HOLD | Không dùng artifact chưa xác thực để giải quyết outage |
| CI vulnerability DB | DB stale; scan không kết luận được | HOLD hoặc cơ chế báo cáo rủi ro tạm theo chính sách | Tránh claim “0 CVE” |
| CI lint không trọng yếu | Tool cảnh báo format lỗi | DEGRADED có ticket/timebox nếu được phép | Không gộp với security gate |
| Mutating webhook gắn tag | Timeout | Có thể Ignore nếu final state được validate | Cần cảnh báo và kiểm soát điều kiện thiếu tag |
| Validating webhook image trust | Timeout | Fail + HA/recovery | Bảo vệ môi trường trust-critical |
| PSA Restricted | Pod vi phạm | DENY | Không giải quyết bằng tắt PSA |
| VAP `[Deny]` | Validation false | DENY | `failurePolicy` không đổi false hợp lệ |
| GitOps admission outage | Không áp dụng release mới được | HOLD + duy trì workload hiện hữu | Dùng runbook khôi phục trước khi nới policy |

## 8. Tách quyền quyết định khỏi quyền thực thi

Với ngoại lệ, ít nhất bốn vai trò cần rõ:

| Vai trò | Quyền/đầu việc | Không nên tự làm |
| --- | --- | --- |
| Workload owner | Mô tả mục đích, tình trạng khắc phục, phạm vi image/workload | Tự sửa exception controller hoặc policy toàn cluster |
| Security/risk owner | Đánh giá CVE, host/identity risk, chấp nhận bù trừ | Tự triển khai bỏ qua approval/ops |
| Platform/on-call | Cấu hình admission, HA, kiểm tra khôi phục, apply exception đã duyệt | Quyết định chấp nhận mọi rủi ro thay chủ dữ liệu |
| Release manager/CI owner | Bảo vệ gate, pinned tooling, promotion, report evidence | Coi exit status của scanner bị lỗi là thành công |
| Audit/compliance | Kiểm tra scope, TTL, logs, thu hồi ngoại lệ | Thay đổi policy ngầm |

**Break-glass** là luồng khẩn cấp riêng có danh tính JIT/MFA, phê duyệt theo mức độ, giám sát và post-review. Nó không phải việc dùng tài khoản `cluster-admin` chung để sửa wildcard selector, đặt `failurePolicy: Ignore` hoặc tắt scanner vĩnh viễn.

## 9. Bảo đảm tính sẵn sàng của bộ kiểm tra admission

Một validating webhook với `failurePolicy: Fail` và chỉ một replica là **single point of failure** đối với các API request nằm trong phạm vi policy. Vì vậy tính an toàn phải song hành với khả năng vận hành:

### 9.1 Những nguyên nhân checker không sẵn sàng

| Nhóm lỗi | Dấu hiệu thường thấy | Kiểm tra trước khi kết luận |
| --- | --- | --- |
| Không có backend Pod/EndpointSlice | API báo không gọi được service hoặc không có endpoints | Deployment replicas, readiness, Service selector và EndpointSlice |
| Kết nối API server → webhook lỗi | Timeout hoặc connection refused | Đường **API server tới webhook service**, firewall, CNI, DNS và network policy |
| TLS/CA sai hoặc cert hết hạn | x509 / handshake / hostname mismatch | CA bundle, SAN của service DNS, certificate expiry và rotation |
| Webhook xử lý quá chậm | p95/p99 tăng, timeout `timeoutSeconds` | CPU/memory, dependency latency, request fan-out, queue |
| Policy engine crash | Pod OOMKilled/CrashLoopBackOff | Resource sizing, liveness/readiness và logs của checker |
| External dependency down | Scanner gọi registry/KMS/API ngoài cluster bị lỗi | Circuit breaker, cache tin cậy, retry có giới hạn |
| Admission deadlock | Chính policy chặn Pod của chính checker khi checker down | Bootstrap, selectors, minimal dependencies, có recovery channel |
| API server/etcd lỗi | Mọi thao tác API thất bại, không riêng webhook | Status của managed control plane, incident provider |

**Lưu ý:** `kubectl exec` từ một Pod có thể gọi tới Service **không chứng minh API server cũng gọi được**; đường mạng từ API server (đặc biệt managed control plane) tới webhook có thể khác đường từ Pod workload.

### 9.2 Checklist độ tin cậy cho validating webhook

- Ít nhất hai replica/availability zones khi topology và sản phẩm hỗ trợ; readiness probe phản ánh đúng khả năng xử lý.
- `PodDisruptionBudget` và rolling update có `maxUnavailable` phù hợp; không để bảo trì node làm checker biến mất.
- `Service`/EndpointSlices trỏ chính xác Pod sẵn sàng; certificates/CA bundle có chủ sở hữu và rotation.
- `timeoutSeconds` đủ ngắn để không kéo dài admission latency vô hạn, nhưng không thấp đến mức gây timeout liên tục.
- Logic checker chạy nhanh, không tạo request đệ quy tới API server hoặc gọi dịch vụ ngoài theo chuỗi phụ thuộc dài.
- Policy quan trọng được phân tách khỏi webhook không trọng yếu; hạn chế scope `rules` và selectors để giảm blast radius.
- Có dashboards cho errors, failures, admission latency, webhook availability, denied requests và tỷ lệ fail-open.
- Có kịch bản khôi phục đã được **diễn tập trên staging** và đường can thiệp được phê duyệt khi webhook không thể tự khởi động.

### 9.3 Đừng tạo vòng phụ thuộc

Một webhook chặn **tất cả Pod CREATE** kể cả Pod của chính policy controller có thể tạo vòng lặp: backend chết → không tạo được backend mới → webhook tiếp tục chết. Kubernetes khuyến nghị cân nhắc những cách giảm phụ thuộc như dùng ValidatingAdmissionPolicy cho điều kiện đơn giản, tránh webhook tác động lên các webhook khác và xử lý đúng phạm vi các thành phần nền tảng phụ thuộc nhau.

Không tự ý exempt toàn bộ `kube-system` hoặc mọi workload `security-system` mà không có threat model. Hãy thiết kế **phạm vi tối thiểu cần cho bootstrap/recovery**, bảo vệ quyền deploy các thành phần đó và dùng policy độc lập khác để giám sát. Không nên để một team có thể tự dán nhãn namespace của mình thành “bên ngoài policy”.

## 10. Ví dụ cấu hình webhook và VAP: điều gì phải được review?

### 10.1 Trích đoạn webhook quan trọng — KHÔNG phải manifest có thể apply

```yaml
# Chỉ minh họa các trường quan trọng của một webhook.
# Không áp dụng trích đoạn này lên cluster.
webhooks:
  - name: verify-image.security.example.com
    admissionReviewVersions: ["v1"]
    sideEffects: None
    matchPolicy: Equivalent
    failurePolicy: Fail
    timeoutSeconds: 3
    rules:
      - operations: ["CREATE"]
        apiGroups: [""]
        apiVersions: ["v1"]
        resources: ["pods"]
        scope: "Namespaced"
    namespaceSelector:
      matchLabels:
        security.example.com/image-policy: "enforced"
    clientConfig:
      service:
        name: image-trust-webhook
        namespace: policy-system
        path: /validate
        port: 443
      caBundle: "<CA_BUNDLE_DUOC_QUAN_LY_BOI_PKI>"
```

Trong một `ValidatingWebhookConfiguration` thực tế, cần đầy đủ `apiVersion`, `kind`, `metadata` và CA bundle hợp lệ, DNS certificate đúng service, backing Service/Endpoints và đầy đủ RBAC/network. **Không sao chép manifest không hoàn chỉnh hoặc CA placeholder vào cluster.**

Điểm cần kiểm toán:

1. `failurePolicy` có phù hợp mức rủi ro? Có HA và recovery path cho `Fail`?
2. `timeoutSeconds` có hợp lý và metrics chứng minh không timeout dưới peak load?
3. `namespaceSelector` có bao phủ namespace production? Ai được đổi nhãn `security.example.com/image-policy`?
4. `objectSelector` nếu có: user có thể tạo Pod/label để tránh match không?
5. `rules` có gồm cả UPDATE hoặc các đường controller cần thiết không? Pod CREATE do controller có được enforce?
6. `clientConfig` trỏ đúng service/URL và chứng chỉ có được rotate không?
7. `sideEffects` có hỗ trợ dry-run an toàn (`None`/`NoneOnDryRun`) không?
8. Admission controller có dependency loop với chính Pod của nó hoặc các controller phụ trợ không?

### 10.2 Ví dụ VAP giới hạn vào namespace opt-in

**Ví dụ dành cho platform admin đọc/review, không triển khai trong lab này.** Quy tắc yêu cầu Pod có nhãn owner; nó không tạo cơ chế tự động chấp nhận ngoại lệ. Khi policy đúng, một Pod thiếu owner label phải bị từ chối ở namespace được bảo vệ:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: require-pod-owner-label
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: "has(object.metadata.labels) && 'security.example.com/owner' in object.metadata.labels"
      message: "Pod must carry security.example.com/owner label"
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: owner-label-binding
spec:
  policyName: require-pod-owner-label
  validationActions: [Deny, Audit]
  matchResources:
    namespaceSelector:
      matchLabels:
        security.example.com/policy-scope: "enabled"
```

**Cảnh báo phạm vi:** Binding chỉ áp dụng khi namespace match nhãn; nếu workload owner có thể xóa/sửa namespace label, họ có thể tạo lỗ hổng bao phủ. Phải bảo vệ quyền `update namespaces` và quyền sửa `ValidatingAdmissionPolicy(Binding)`. Với môi trường production, cần mở rộng chính sách sang controller templates nếu muốn phát hiện Deployment/Job spec sai ngay tại thời điểm cập nhật controller, đồng thời giữ admission Pod CREATE là lớp enforcement cuối.

Nếu muốn thử VAP thực tế, platform admin cần duyệt tên resource, phiên bản Kubernetes, API feature support, khả năng rollback và kết quả positive/negative trên staging. Không để developer thường có quyền tự cài hoặc vô hiệu hóa policy cluster-scoped.

## 11. Tích hợp CI/CD: lỗi checker không được biến thành pipeline xanh

### 11.1 Mẫu GitHub Actions có bước gate kiểm tra trạng thái

Ví dụ sau **minh họa cấu trúc CI**, giả định repository có script `ci/verify-release.sh` đã được kiểm thử và **chỉ trả exit code 0 khi chứng cứ đầy đủ, policy đạt**. Không có script đó thì workflow chưa chạy được; pipeline production phải pin commit SHA cho bên thứ ba và dùng credential riêng đúng phạm vi.

```yaml
name: Release security gate
on:
  workflow_dispatch:
jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout approved source
        uses: actions/checkout@v4 # Production: pin full commit SHA
      - name: Run trusted supply-chain checks
        id: scanner
        continue-on-error: true
        run: |
          set -euo pipefail
          ./ci/verify-release.sh "${IMAGE_DIGEST:?}"  # verify signature/SBOM/CVE
        env:
          IMAGE_DIGEST: ${{ vars.IMAGE_DIGEST }}
      - name: Enforce gate even when scanner fails
        if: always()
        env:
          SCAN_OUTCOME: ${{ steps.scanner.outcome }}
        run: |
          set -euo pipefail
          if [ "$SCAN_OUTCOME" != success ]; then
            echo "HOLD: scanner failed, denied or did not run" >&2
            exit 1
          fi
          echo "PASS: validated evidence available"
```

Trong GitHub Actions, `continue-on-error: true` có thể khiến `conclusion` của bước là success dù lệnh thất bại. Vì vậy bước gate phải kiểm tra **`steps.scanner.outcome`**, là trạng thái trước khi áp dụng continue-on-error, thay vì chỉ tin pipeline “màu xanh”. Cần đảm bảo job promotion/deploy **phụ thuộc** job gate thành công; không cho đẩy image production trước khi gate hoàn tất.

Đây là khung phòng tránh che lỗi, **không phải verifier production đầy đủ**. Script kiểm tra phải phân biệt:

- kiểm tra thành công và policy đạt;
- kiểm tra thành công nhưng policy vi phạm;
- tool unavailable/timeout/API error;
- evidence thiếu hoặc không khớp digest;
- ngoại lệ được duyệt, đúng scope và chưa hết hạn.

Nhà phát hành không nên kiểm soát toàn bộ quyền sửa script gate, policy bundle, trust roots, image signer và phê duyệt ngoại lệ chỉ bằng một tài khoản.

### 11.2 Chống TOCTOU và replay exception

TOCTOU (*time-of-check to time-of-use*) xảy ra khi image được quét ở digest A nhưng Deployment dùng digest B (ví dụ tag bị đổi). Tương tự, ngoại lệ cho image A không được áp cho B dù dùng cùng tag.

Pipeline nên:

1. Sinh image digest bất biến, SBOM/attestation gắn subject digest.
2. Scan và áp policy đúng digest.
3. Lưu approval/exception ký hoặc lưu trong hệ thống có audit; ràng buộc digest, namespace và workload.
4. Promote chính digest đã kiểm tra qua registry.
5. Admission xác minh image đang deploy thực sự trỏ đúng digest/trust root.
6. Reconcile workload theo GitOps; phát hiện thay đổi ngoài luồng hoặc exception đã hết hạn.

Nếu dịch vụ ký hoặc registry unavailable, không tự chuyển sang deploy tag `latest` hoặc bỏ qua signature verification.

## 12. Khi bộ kiểm tra không sẵn sàng: runbook vận hành

### 12.1 Phát hiện và phân loại

Ghi nhận **phạm vi** (CI scan, registry, admission webhook, VAP, policy engine hay managed API server), ảnh hưởng (chỉ một namespace hay toàn cluster), thời điểm bắt đầu, request IDs, error rate và loại lỗi:

- `POLICY_DENY`: lệnh bị từ chối có reason policy rõ.
- `CHECK_ERROR`: timeout, TLS, DNS, connection error, HTTP 5xx hoặc parse error.
- `RBAC_DENY`: caller không có quyền; không phải checker outage.
- `DRY_RUN_UNSUPPORTED`: một webhook khai báo side effects không tương thích với dry-run.
- `API_UNAVAILABLE`: không kết nối được Kubernetes API, khác webhook.

**Không ghi một lệnh `kubectl apply` lỗi là “webhook fail-closed hoạt động”** nếu lỗi thực chất từ RBAC, admission khác hoặc network.

### 12.2 Quy trình xử lý bảy bước

1. **Giữ nguyên bảo vệ cần thiết:** dừng promotion/deploy mới đối với cổng supply-chain trọng yếu; không xóa/scale down workload production để “kiểm tra”.
2. **Đánh giá blast radius:** những namespace, resource kinds và operations nào match webhook/policy? Workload hiện hữu có tiếp tục phục vụ hay đang bị ảnh hưởng bởi restart/reconciliation?
3. **Kiểm tra nguyên nhân:** controller Pod health, Service/EndpointSlice, TLS CA, API server → webhook network, CPU/latency, provider incidents.
4. **Ưu tiên khôi phục service checker:** sửa certificate, scale/restart đúng runbook, giải dependency loop bằng quy trình được phê duyệt, khôi phục registry/dependency.
5. **Nếu chưa thể khôi phục:** incident commander + security owner đánh giá tùy chọn, kiểm soát bù trừ, TTL, phạm vi và kênh break-glass. **Không tự chuyển failurePolicy sang Ignore toàn cluster.**
6. **Khôi phục admission và validate:** chạy test dương/âm, đo latency, xác minh policy coverage, kiểm tra labels/exemptions/role permissions và CI gate.
7. **Revalidate và thu hồi:** kiểm kê mọi artifact/workload được tạo trong cửa sổ degraded; quét lại, xử lý vi phạm, revoke ngoại lệ, tổng kết sự cố và cập nhật SLO/runbook.

### 12.3 Lựa chọn cứu hộ không gây bypass lâu dài

Khi cần khôi phục checker nhưng chính nó đang chặn Deployment của nó, ưu tiên **kênh phục hồi được thiết kế sẵn**, ví dụ manifest controller đáng tin trong vùng bootstrap được kiểm soát, hoặc policy có phạm vi loại trừ hẹp đã được security review trước. Chỉ khi kế hoạch phục hồi thông thường thất bại mới thực hiện exception/break-glass theo quy trình có phê duyệt, giám sát và rollback xác định.

Nên lưu sự thay đổi ngoại lệ vào GitOps/ticket, chặn người không có quyền mở rộng phạm vi, có thông báo owner và kiểm chứng **thật sự đã quay về enforcing** sau sự cố. Không dựa vào “đã sửa tay xong, mọi thứ chạy” để kết luận hệ thống an toàn.

### 12.4 Điều không nên làm dưới áp lực outage

- Không xóa toàn bộ `ValidatingWebhookConfiguration` hoặc đổi mọi webhook thành `Ignore`.
- Không cấp `cluster-admin` thường trực cho bot CI để tự xử lý.
- Không đổi namespace policy từ `restricted` sang `privileged` chỉ để một Deployment tạo Pod được.
- Không cho phép image chưa xác minh bằng cách bỏ qua checker mà không có risk owner và bằng chứng.
- Không xóa audit logs, ticket, policy exception records hay forensic evidence chỉ để hoàn thành deployment.
- Không làm chaos test bằng cách scale webhook production về 0 hoặc phá CA bundle trong cluster đang dùng chung.

## 13. Kiểm toán trạng thái admission bằng lệnh chỉ đọc

Các lệnh dưới đây dùng **chỉ đọc** và chỉ thực hiện trong cluster được cấp quyền. Không lấy Secret values, raw kubeconfig hoặc certificate private keys:

```bash
kubectl config current-context
kubectl auth can-i list validatingwebhookconfigurations.admissionregistration.k8s.io
kubectl auth can-i list mutatingwebhookconfigurations.admissionregistration.k8s.io
kubectl auth can-i list validatingadmissionpolicies.admissionregistration.k8s.io

kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings
```

Nếu thiếu quyền hoặc API không hỗ trợ một resource type, **ghi `UNKNOWN/INCONCLUSIVE`**, không tuyên bố mọi policy đã tắt hay không tồn tại.

### 13.1 Inventory webhook settings bằng jq (nếu được cấp quyền và có jq)

```bash
# Không dump Secret; chỉ dùng trường cấu hình webhook.
kubectl get validatingwebhookconfigurations -o json |
  jq -r '
    .items[]? |
    .metadata.name as $config |
    .webhooks[]? |
    [
      $config,
      .name,
      (.failurePolicy // "Fail"),
      (.timeoutSeconds // 10 | tostring),
      (.clientConfig.service.namespace // "-"),
      (.clientConfig.service.name // "external-URL-or-unspecified")
    ] | @tsv
  '
```

`failurePolicy: Ignore` là một dấu hiệu cần review **theo vai trò webhook**, không tự kết luận có lỗ hổng: mutating webhook có thể được thiết kế Ignore an toàn với validation cuối; validating webhook trust-critical thì cần xem bù trừ.

### 13.2 Đối chiếu với namespace và controller health

```bash
# Metadata namespace cho biết ý định enforce/warn/audit được gắn bằng labels.
kubectl get namespaces --show-labels

# Chỉ quan sát namespace policy controller mà tổ chức đã công bố.
# Thay <policy-namespace> bằng namespace có thật, được cấp quyền đọc.
kubectl get deployments -n <policy-namespace>
kubectl get pods -n <policy-namespace> -o wide
kubectl get services,endpointslices -n <policy-namespace>
```

Không có namespace PSA label không chứng minh PSA mặc định vô hiệu, vì cluster có thể đặt default policy ở admission controller config. Static PSA exemptions và một số webhook exclusions có thể chỉ được cấp cluster admin biết; khi không thấy đầy đủ, yêu cầu platform cung cấp audit evidence.

### 13.3 Nhật ký chứng cứ mẫu

| Trường | Ví dụ không nhạy cảm |
| --- | --- |
| Context / cluster | staging-cluster |
| Policy engine | validating admission + PSA |
| Webhook name | verify-image.security.example.com |
| Failure policy | Fail |
| Timeout | 3 s |
| Availability | 2/2 ready (quan sát tại thời điểm kiểm tra) |
| Target scope | namespace có policy label |
| Exception count | 1, expires 2026-12-18 UTC |
| Positive/negative tests | PASS/PASS hoặc INCONCLUSIVE kèm reason |
| Owner / evidence location | platform-security / approved report store |

Không ghi `PASS` về tính sẵn sàng chỉ vì hai Pod đang chạy; cần metrics về lỗi webhook, thời gian phản hồi và test API thực tế.

## 14. Lab A — Kiểm chứng Pod Security Admission dương/âm, không tạo Pod thật

**Mục tiêu:** phân biệt yêu cầu hợp lệ, vi phạm policy và lỗi admission không rõ nguyên nhân bằng `server-side dry-run`. Bài này **không tạo Pod chạy**, không yêu cầu miễn trừ PSA và không làm mất tính sẵn sàng của webhook.

### 14.1 Điều kiện và phạm vi an toàn

- Cluster **thử nghiệm** có Kubernetes Pod Security Admission, quyền tạo namespace riêng, sử dụng `kubectl` trong một Bash shell.
- Image `busybox:1.36.1` chỉ được tham chiếu trong Pod manifest; dry-run không pull image.
- Không dùng token, registry credential, Secret hoặc PVC production.
- Nếu cluster có webhook riêng không hỗ trợ server-side dry-run, ghi **INCONCLUSIVE**; không tắt webhook để làm lab.

Kiểm tra context và tạo namespace mới:

```bash
set -euo pipefail
kubectl config current-context

NS="deployment-exception-lab"
if kubectl get namespace "$NS" >/dev/null 2>&1; then
  printf '%s\n' "STOP: namespace $NS already exists; no overwrite" >&2
  exit 1
fi

kubectl create namespace "$NS"
kubectl label namespace "$NS" \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted \
  --overwrite
kubectl get namespace "$NS" --show-labels
```

**Chỉ sử dụng tên này nếu bạn vừa tạo thành công và biết chắc namespace thuộc lab.** Nếu cluster không cho phép tạo namespace, xin cấp namespace riêng từ platform team; không thử trực tiếp trên namespace dùng chung.

### 14.2 Positive test: Pod được chính PSA chấp nhận

Trong **thư mục thực hành của người học**, tạo `safe-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-safe-demo
  labels:
    app: admission-safe-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

```bash
kubectl create --dry-run=server \
  -n "$NS" -f safe-pod.yaml -o yaml
```

**Kỳ vọng:** API server chấp nhận dry-run và trả object dự kiến. Không có Pod thật được tạo và chưa chứng minh scheduling, image pull hay runtime thành công. Nếu bị từ chối bởi policy image allowlist, webhook khác, thiếu RBAC hoặc side-effects không tương thích dry-run, phải ghi nguyên nhân riêng; **không** suy ra PSA không hoạt động.

### 14.3 Negative test: Pod khai báo `hostPID: true`

Tạo `bad-hostpid.yaml`, chỉ khác việc bật host PID và thêm annotation ticket giả không có quyền miễn trừ:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-hostpid-denied
  annotations:
    security.example.com/exception-ticket: "DEMO-NOT-APPROVED"
spec:
  hostPID: true
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

```bash
if kubectl create --dry-run=server \
     -n "$NS" -f bad-hostpid.yaml \
     > psa-result.txt 2>&1; then
  printf '%s\n' 'FAIL: hostPID Pod accepted in restricted namespace' >&2
  exit 1
elif grep -q 'violates PodSecurity' psa-result.txt &&
     grep -Eq 'host namespaces|hostPID' psa-result.txt; then
  printf '%s\n' 'PASS: PodSecurity denied hostPID'
else
  printf '%s\n' 'INCONCLUSIVE: failure not proven to be PodSecurity' >&2
  cat psa-result.txt >&2
  exit 1
fi
```

**Ý nghĩa:** một annotation chứa chữ “exception” tự nó **không** tạo quyền bypass PSA. Nếu thông báo từ chối đến từ một webhook khác, lỗi YAML, RBAC hoặc timeout, testcase không chứng minh PSA; dùng trạng thái `INCONCLUSIVE`, không ghi PASS.

### 14.4 Thu hồi phạm vi lab

```bash
# Chỉ khi namespace do bạn tạo, không còn tài nguyên của ai khác:
kubectl delete namespace deployment-exception-lab
```

Nếu namespace do tổ chức cấp dùng chung, dọn theo quy trình platform team và **không xóa namespace**. Không chạy `kubectl delete namespaces --all`, không sửa PSA default policies hoặc static exemptions trong lab.

### 14.5 Ma trận kỳ vọng

| Trường hợp | Dữ liệu thử | Kỳ vọng | Điều **không** được suy ra |
| --- | --- | --- | --- |
| Positive | Pod non-root/Restricted | ALLOW dry-run | Image đã được quét hoặc Pod chắc chắn chạy |
| Negative | Pod `hostPID: true` | DENY với message PodSecurity | Webhook image signer đã hoạt động |
| Metadata ticket giả | Annotation `DEMO-NOT-APPROVED` | **Vẫn DENY** | Annotation là cơ chế miễn trừ hợp lệ |
| API/RBAC/webhook lỗi | Không nhận được admission verdict đúng | INCONCLUSIVE | Có/không có lỗ hổng |

## 15. Lab B — Mô phỏng fail-closed trong CI không đụng cluster

Lab này chỉ dùng **Bash trên máy thử nghiệm**, không cần network, registry hoặc Kubernetes. Nó tạo một script cục bộ trong thư mục do người học sở hữu và mô phỏng những trạng thái checker. Không tạo ngoại lệ thật, không bỏ qua policy thực tế.

### 15.1 Script quyết định trạng thái

Tạo một thư mục lab cục bộ mới, lưu `gate-sim.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

state="${1:?usage: gate-sim.sh STATE}"

case "$state" in
  PASS)
    printf '%s\n' 'ALLOW: verified policy evidence'
    exit 0
    ;;
  POLICY_DENY)
    printf '%s\n' 'DENY: policy violation'
    exit 42
    ;;
  CHECK_ERROR|TIMEOUT|MISSING_EVIDENCE|UNKNOWN)
    printf '%s\n' 'HOLD: checker did not provide trustworthy verdict'
    exit 75
    ;;
  APPROVED_EXCEPTION)
    # Chuỗi trạng thái không phải approval. Phải xác minh ticket, scope, TTL,
    # digest, signer và compensating controls bằng trusted exception service.
    printf '%s\n' 'HOLD: exception record has not been verified'
    exit 75
    ;;
  *)
    printf 'ERROR: invalid checker state: %s\n' "$state" >&2
    exit 64
    ;;
esac
```

**Lưu ý:** script là **mô phỏng cổng quyết định**, không phải scanner và cũng không kiểm tra chữ ký thật. Trong pipeline production, trạng thái phải đến từ tool/verifier tin cậy, có bằng chứng gắn đúng artifact digest; không nhận một tham số `PASS` do người triển khai tự nhập.

### 15.2 Chạy kiểm thử cả nhánh được phép và phải bị chặn

Trong cùng thư mục:

```bash
set -euo pipefail

for test_case in \
  "PASS:0" \
  "POLICY_DENY:42" \
  "CHECK_ERROR:75" \
  "TIMEOUT:75" \
  "MISSING_EVIDENCE:75" \
  "UNKNOWN:75" \
  "APPROVED_EXCEPTION:75"; do
  state="${test_case%:*}"
  expected="${test_case#*:}"

  if bash gate-sim.sh "$state"; then
    actual=0
  else
    actual=$?
  fi

  if [ "$actual" -ne "$expected" ]; then
    printf 'FAIL: %s returned %s instead of %s\n' \
      "$state" "$actual" "$expected" >&2
    exit 1
  fi
  printf 'PASS: %-20s expected-exit=%s\n' "$state" "$expected"
done
```

**Kết quả mong đợi:** chỉ trạng thái `PASS` có exit code 0. Vi phạm trả 42, còn checker unavailable/missing evidence hoặc một chuỗi “APPROVED_EXCEPTION” **chưa được xác minh** trả 75. Điều này giúp tránh một lỗi thiết kế rất phổ biến: coi thất bại kỹ thuật của scanner là kết quả policy pass.

### 15.3 Mở rộng thành exception có thật phải thêm gì?

Trước khi cho phép `APPROVED_EXCEPTION` thành exit 0, cần có bước tin cậy để kiểm tra:

- Ticket tồn tại trong hệ thống phê duyệt và có chữ ký/audit phù hợp.
- `policyId`, `imageDigest`, cluster, namespace, workload và environment **khớp chính xác**.
- `now_utc < expiresAt` và `now_utc >= validFrom`; không chỉ tin timestamp do người deploy cung cấp.
- Người duyệt có quyền chấp nhận rủi ro, khác người yêu cầu; tài khoản deploy không sửa được approval record.
- Biện pháp bù trừ đã áp dụng và được kiểm chứng (ví dụ NetworkPolicy thực sự enforce).
- Log kết quả có audit correlation ID; revalidation khi ticket hết hạn hoặc thay đổi scope.

**Không sửa script mẫu để cho `APPROVED_EXCEPTION` mặc nhiên exit 0**: như vậy biến tên trạng thái thành công cụ tự miễn trừ. Bài học muốn dạy cách thiết kế lớp xác minh chứ không khuyến khích bypass.

## 16. Lab C — Diễn tập sự cố checker không sẵn sàng bằng tabletop

Không scale webhook về 0, xóa Service, phá CA hoặc làm mất mạng API server trong production. Bài này sử dụng **bảng tình huống**, log giả và checklist; có thể thực hiện trong buổi review giữa platform, app, security và on-call.

### 16.1 Kịch bản giả lập

Lúc 10:15 UTC, CI thấy signer verification API timeout, trong khi cluster cũng báo API create Pod của namespace `payments` bị lỗi `failed calling webhook`. Một ứng dụng quan trọng muốn rollout bản vá khẩn.

| Câu hỏi | Điều tra hợp lệ | Không được tự khẳng định |
| --- | --- | --- |
| Checker nào lỗi? | CI signer và validating webhook là hai thành phần khác nhau; kiểm tra riêng | “Một lỗi chung nên tắt cả hai” |
| Image có đáng tin? | Xem digest, chữ ký đã được xác minh trước đó, thời hạn/trust root | “Registry còn tag tức image an toàn” |
| Webhook trả `allowed: false` hay timeout? | Đối chiếu error message, API audit, metrics webhook | “Cứ lỗi kubectl là policy deny đúng” |
| Ảnh hưởng hiện tại? | Mapping rules/namespaceSelector, ReplicaSet events, Service health | “Toàn cluster chết” nếu chỉ một loại Pod CREATE bị chặn |
| Cần cứu hộ? | Review outage severity, SLA, rollback, recovery path, owner | “Chuyển Fail thành Ignore ngay” |
| Có ngoại lệ hợp lệ? | Ticket, digest, scope, người duyệt, TTL, controls | “Tôi đã nhắn trên chat nên được miễn” |
| Khi dịch vụ trở lại? | Recheck artifact/deployments trong khoảng degraded, thu hồi exception | “Webhook đã Ready là đóng incident” |

### 16.2 Quyết định phải ghi

1. **Severity** và ảnh hưởng theo cluster/namespace/API operation.
2. **Vì sao chọn HOLD hay degraded** cho từng tầng; rủi ro bị mất nếu nới kiểm soát.
3. **Owner** khôi phục signer và owner khôi phục webhook, đường liên hệ provider nếu liên quan managed control plane.
4. **Điều kiện phát hành khẩn**: chỉ artifact/digest đã xác minh bởi kênh độc lập được phê duyệt, không dùng token/Secret ngoài phạm vi.
5. **Thời hạn rollback ngoại lệ** và người chịu trách nhiệm phục hồi `failurePolicy`/selectors/policy.
6. **Bằng chứng đóng incident**: positive/negative tests, audit, metrics và danh sách workload được revalidate.

### 16.3 Ví dụ phân vai trong thời gian sự cố

| Vai trò | Hành động |
| --- | --- |
| Incident commander | Quyết định ưu tiên khôi phục và điều phối, ghi timeline |
| Platform on-call | Kiểm tra admission service/TLS/EndpointSlice và sửa qua runbook |
| Security approver | Đánh giá exception, phạm vi tối thiểu và compensating controls |
| Release owner | Dừng/pause pipeline khi thiếu evidence, xác nhận digest của bản vá |
| SOC | Theo dõi egress, privileged workloads, signer/registry và policy mutation |
| Audit/compliance | Kiểm tra record, TTL, kết quả revalidation và postmortem |

## 17. Kiểm thử hồi quy sau outage hoặc thay đổi exception

Cần kiểm thử **ít nhất** những trường hợp sau:

| Test ID | Input / điều kiện | Kết quả đúng |
| --- | --- | --- |
| `POL-ALLOW` | Workload đúng image, SA, Pod spec | ALLOW |
| `POL-DENY` | Workload sai policy (ví dụ hostPID, unsigned image) | DENY với đúng policy reason |
| `EX-SCOPED` | Vi phạm đã duyệt, đúng digest/namespace/TTL | Conditional allow + audit |
| `EX-MISMATCH` | Cùng ticket nhưng khác digest hoặc môi trường | DENY |
| `EX-EXPIRED` | Ngoại lệ hết hạn | DENY, controller không còn áp exception |
| `EX-OWNER` | Deployer thường cố sửa exception/namespace bypass label | RBAC/admission DENY |
| `CHECK-DOWN` | Scanner unavailable (chỉ mô phỏng trong lab/staging) | HOLD theo policy hoặc degraded có kiểm soát; alert |
| `CHECK-RECOVER` | Checker hoạt động trở lại | Policy deny lại có hiệu lực, revalidation backlog |
| `WEBHOOK-TIMEOUT` | Timeout trong **staging có kế hoạch** | Phù hợp `failurePolicy` đã duyệt, không mất recovery path |
| `GITOPS-DRIFT` | Thay đổi policy ngoài GitOps | Phát hiện drift/audit và khôi phục theo thủ tục |

Lưu **mã lỗi, thời điểm, identity, image digest, policy version, namespace, correlation ID và ảnh chụp trạng thái sau khôi phục**. Không copy secret values, token hay private keys vào test report.

Đối với nơi không thể fault-inject webhook do ảnh hưởng availability, dùng kiểm thử trong cluster staging tương đương và kiểm tra thiết kế bằng policy review; đánh dấu giới hạn coverage thay vì tuyên bố production đã thử outage.

## 18. Metrics và cảnh báo cần có

| Tín hiệu | Gợi ý theo dõi | Tác dụng |
| --- | --- | --- |
| Admission webhook call errors | Tỷ lệ lỗi theo webhook và API operation | Phát hiện checker outage |
| Admission duration p95/p99 | So với `timeoutSeconds` và SLO API | Phát hiện risk timeout |
| Deny rate theo policy | Lỗi vi phạm thực so với checker errors | Phân biệt tấn công/config sai và downtime |
| Fail-open request count | Số request bỏ qua webhook lỗi (nếu có telemetry) | Đo cửa sổ giảm bảo vệ |
| Certificate expiry | Thời gian đến ngày hết hạn | Chủ động rotate CA/cert |
| Webhook replicas/ready endpoints | HA có đáp ứng không | Dò availability gap |
| CI scan outcome/error | Tách PASS, policy deny, scanner error, unknown | Phát hiện pipeline che lỗi |
| Evidence age | CVE DB/SBOM/provenance recency | Tránh verdict trên dữ liệu quá hạn |
| Active exceptions/expired exceptions | Count theo policy, namespace, owner | Thu hồi và giảm exception debt |
| Policy/config mutations | Ai sửa webhook/VAP/PSA labels/exception CRD | Phát hiện bypass trái quy trình |

Tên metric và cách xuất dữ liệu thay đổi theo Kubernetes version, provider và policy engine; hãy chọn metric thực có trong hệ thống. Không biến “không thấy metric” thành giá trị 0 hợp lệ.

### Đề xuất ngưỡng cảnh báo theo nguyên tắc

- Checker trọng yếu không tạo verdict trong cửa sổ ngắn: cảnh báo on-call và **hold promotion**.
- Webhook timeout tăng liên tục: điều tra latency/availability trước khi đạt ngưỡng API outage.
- Namespace production bị đổi từ `enforce` sang `warn/audit`: cảnh báo bảo mật có độ ưu tiên cao.
- Exception gần hết hạn hoặc đã hết hạn vẫn còn active: chặn phát hành mới và tạo yêu cầu xử lý.
- Có image không khớp attestation digest hoặc policy bundle không còn cập nhật: cảnh báo supply-chain.

Không dùng một giá trị % cứng cho mọi workload; đặt SLO dựa trên số lượng admission requests, độ quan trọng của policy và khả năng chấp nhận gián đoạn.


## 19. Tình huống vận hành và cách quyết định

| Tình huống | Không nên làm | Cách xử lý có bằng chứng |
| --- | --- | --- |
| CVE cao chưa có bản vá nhưng scanner chạy hoàn tất | Tắt mọi CVE gate hoặc ngoại lệ theo tag `latest` | Đánh giá reachability, duyệt theo digest/CVE/namespace/TTL và re-scan |
| Scanner unavailable | Coi kết quả là “0 CVE” | HOLD; khôi phục scanner và chạy lại với evidence |
| Webhook lỗi TLS `x509` | Đổi toàn cluster thành `failurePolicy: Ignore` | Khôi phục CA/SAN, Service và test admission dương/âm |
| Pod hệ thống cần host networking | Miễn PSA toàn bộ namespace ứng dụng | Tách workload nền tảng, xét ngoại lệ cực hẹp và bù trừ |
| Exception hết hạn nhưng vẫn có workload | Gia hạn vô thời hạn | Thu hồi, sửa image/manifest, reconcile và revalidate |

## 20. Checklist phát hành và xử lý ngoại lệ

- [ ] Tách `PASS`, `POLICY_DENY`, `CHECK_ERROR`, `UNKNOWN` và `APPROVED_EXCEPTION`; không dùng kết quả lỗi làm bằng chứng đạt.
- [ ] Rule/policy có owner, mức rủi ro và enforcement mode rõ ràng.
- [ ] Ngoại lệ có ticket, cluster/namespace/workload, immutable image digest, TTL UTC, người duyệt độc lập và kiểm soát bù trừ.
- [ ] Không có wildcard exemption vô thời hạn hoặc nhãn bypass do developer tự sửa được.
- [ ] Phân biệt webhook `failurePolicy` với `allowed: false`, và VAP `validationActions`.
- [ ] PSA static exemptions, namespace selectors, policy bindings và quyền đổi policy được kiểm toán.
- [ ] Validating webhook cốt lõi có HA, timeout hợp lý, cert rotation, metrics và recovery path.
- [ ] CI scanner lỗi không làm pipeline màu xanh; promotion phụ thuộc gate thành công.
- [ ] Positive/negative tests xác nhận đúng nguyên nhân; lỗi RBAC/network/side-effects ghi `INCONCLUSIVE`.
- [ ] Break-glass JIT có người duyệt, phạm vi tối thiểu, audit, thời hạn và rollback.
- [ ] Sau outage: revalidate artifact/workload trong cửa sổ degraded, thu hồi ngoại lệ và xác nhận enforcement hồi phục.
- [ ] Audit evidence không chứa Secret, token, private key hoặc dữ liệu khách hàng không cần thiết.

## 21. Câu hỏi tự kiểm tra

1. `POLICY_DENY` khác `CHECK_ERROR` ra sao trong CI release gate?
2. `failurePolicy: Ignore` có bỏ qua AdmissionReview hợp lệ với `allowed: false` không?
3. Webhook timeout thay đổi availability và độ trễ API như thế nào?
4. VAP binding `Deny/Warn/Audit` khác `failurePolicy` ra sao?
5. Vì sao PSA static exemption nguy hiểm hơn ngoại lệ CVE theo digest?
6. Ngoại lệ theo tag `latest` có rủi ro gì?
7. Scanner mất kết nối thì exception CVE cũ có chứng minh image mới an toàn không?
8. Vì sao API server có thể không kết nối webhook dù Pod khác gọi được Service?
9. GitHub Actions `continue-on-error` cần kiểm tra `outcome` hay `conclusion`?
10. Những bằng chứng nào chứng minh policy đã hồi phục enforcing, không chỉ webhook Pod Ready?
11. Ai thu hồi ngoại lệ hết hạn và revalidate artifact sau outage?

## Tài liệu tham khảo

- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/): failurePolicy, timeoutSeconds và webhook errors.
- [Kubernetes — Admission Webhook Good Practices](https://kubernetes.io/docs/concepts/cluster-administration/admission-webhooks-good-practices/): HA, tránh vòng phụ thuộc, fail-open có final validation.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL, Deny/Warn/Audit và policy parameters.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/warn/audit và static exemptions.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted.
- [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): audit evidence.
- [Kyverno — Policy Exceptions](https://kyverno.io/docs/guides/exceptions/): scope và bù trừ.
- [GitHub Actions — Contexts reference](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts): steps.outcome và steps.conclusion.

**Ghi nhớ:** Ngoại lệ là quyết định rủi ro **có phạm vi, có thời hạn, có phê duyệt**, không phải cách biến lỗi checker thành PASS. `failurePolicy: Ignore` chỉ xử lý lỗi gọi webhook, không đảo ngược `allowed: false`. Thiết kế cổng triển khai cần có HA, recovery path, test ALLOW/DENY/ERROR và revalidation sau outage; tuyệt đối không gây lỗi hoặc tắt webhook production để làm bài thực hành.
