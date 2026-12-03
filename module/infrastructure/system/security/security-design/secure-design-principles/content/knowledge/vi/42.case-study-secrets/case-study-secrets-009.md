# Tách quyền quản lý và sử dụng key: Case study phân chia quyền mật mã và bảo vệ vòng đời khóa

Một nền tảng SaaS lưu báo cáo tài chính của nhiều tenant dưới dạng object đã mã hóa. Nhóm triển khai sử dụng một hệ thống quản lý khóa tập trung (KMS) và cấp cho tài khoản `app-prod` các quyền `Encrypt`, `Decrypt`, `GenerateDataKey`, `CreateKey`, `PutKeyPolicy`, `DisableKey` và `ScheduleKeyDeletion`. Lập luận ban đầu là “ứng dụng cần quản lý key để tự phục hồi khi gặp lỗi”. Sau đó một endpoint export của `ReportWorker` bị chiếm. Attacker không chỉ dùng `Decrypt` với data key liên quan mà còn có thể **nới key policy, cấp quyền cho một principal khác, vô hiệu hóa khóa hoặc lên lịch xóa khóa**. Một lỗi ở data plane bỗng trở thành quyền kiểm soát cả vòng đời tài sản mật mã.

Điểm yếu ở đây không nằm riêng ở thuật toán AES hay chất lượng HSM. Đó là **ràng buộc quyền sai giữa control plane và data plane**: tác nhân **sử dụng khóa để phục vụ nghiệp vụ** không nên mặc nhiên có quyền **thay đổi ai được sử dụng khóa, vòng đời khóa hoặc chính sách bảo vệ khóa**. Ngược lại, một nhân viên có quyền quản trị metadata, rotation và policy cũng không nên tự có khả năng giải mã mọi dữ liệu khách hàng hoặc ký mọi giao dịch.

**Tách quyền quản lý và sử dụng key** là mẫu thiết kế an toàn phân chia rõ:

- **Quản lý vòng đời và chính sách khóa:** tạo, cấu hình, rotate theo cơ chế phù hợp, cấp/thu hồi grants, kiểm soát trạng thái, audit, backup/restore, đề xuất hủy và phê duyệt.
- **Sử dụng khóa trong nghiệp vụ:** thực hiện `Encrypt/Decrypt`, `GenerateDataKey`, `Sign/Verify`, `Wrap/Unwrap`, hoặc sử dụng private key qua API được giới hạn theo **workload, action, resource, tenant, purpose, key version và context**.
- **Kiểm toán/giám sát:** quan sát quyết định và thay đổi quyền mà không mặc định sở hữu quyền đọc plaintext hay sửa chính sách.
- **Khôi phục/emergency:** thao tác có thẩm quyền, thời hạn, approval và dấu vết độc lập; không biến tài khoản “break-glass” thành lối đi thường trực.

Bài thuộc chương **Case study secrets** của module **Secure Design Principles** (`SERVICE_NAME=SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`). Nội dung hướng đến vận dụng **least privilege, secure defaults, defense in depth, fail secure và separation of duties**; nhận diện trust boundaries, giảm attack surface và đánh giá quyết định kiến trúc trước khi triển khai. `SPECIAL_NOTE` của bài được giao rỗng, nên không đặt thêm giả định học thuật ngoài chủ đề. Mọi hệ thống, chủ thể, chính sách và ví dụ mã trong bài đều **giả lập để học**, không phải cấu hình sản phẩm có thể đưa thẳng lên production.

**Mục tiêu học tập:** phân biệt vai trò key manager, key user, policy administrator, key custodian, auditor và recovery operator; vẽ trust boundaries KMS/HSM/ứng dụng/DB/CI; thiết kế ma trận quyền tối thiểu; hiểu envelope encryption, encryption context và key lifecycle; đánh giá kiểm soát theo tenant/workload/purpose; thiết kế role assumption, approval, rotation, revocation và emergency; kiểm chứng hiệu lực quyền và tác động khi DENY; viết ADR, runbook và bộ test cho tình huống key misuse.

> **Thông điệp trọng tâm:** Một principal được phép **dùng khóa** không vì vậy được phép **quản trị khóa**. Một principal được phép **quản trị chính sách khóa** cũng không mặc nhiên được phép **giải mã dữ liệu**. Tuy nhiên, tách tên role trên giấy là chưa đủ nếu một role có thể tự sửa policy để cấp quyền sử dụng cho chính mình.

## 1. Case study: Một tài khoản vừa dùng key vừa quản trị key

### 1.1. Bối cảnh

`VaultLedger` là SaaS giả lập phục vụ ba tenant: `Aster`, `Birch` và `Cedar`. Nền tảng có:

- `PublicAPI`, `ReportService`, `PaymentService`, `ExportWorker` và `BackupWorker`.
- `TenantRegistry`, `PolicyService`, `JobRegistry` và `AuditCollector`.
- `ObjectStore`, `MetadataDB`, `BackupVault`, `KMS/HSM` và `SecretsManager`.
- `BuildRunner`, `ReleasePromoter`, `KeyAdministrator`, `SecurityApprover`, `RecoveryOperator`.
- Một số external recipients được phê duyệt để nhận báo cáo xuất.

Các báo cáo được mã hóa theo mẫu **envelope encryption**: mỗi object có một data encryption key (DEK) để mã hóa nội dung, còn một key encryption key (KEK) được KMS bảo vệ hoặc dùng để wrap DEK. KMS áp key policy/IAM grants để quyết định principal nào có thể yêu cầu thao tác trên KEK.

### 1.2. Thiết kế ban đầu

```text
IAM principal: app-prod
    Encrypt                   ALLOW
    Decrypt                   ALLOW
    GenerateDataKey           ALLOW
    CreateKey                 ALLOW
    PutKeyPolicy              ALLOW
    CreateGrant               ALLOW
    DisableKey                ALLOW
    ScheduleKeyDeletion       ALLOW
    ReadAllSecrets            ALLOW

Used by: API, ReportWorker, ExportWorker, BackupWorker, CI deploy step.
```

Đây là **quyền mô phỏng**. Tên API thực tế khác nhau theo nền tảng; một số thao tác import key material, rotate, replicate key hoặc restore có semantics riêng. Điều cần xem là **cùng một principal có quyền cả data plane lẫn control plane**, thậm chí quyền secrets/CI liên quan.

### 1.3. Sự cố giả định

Một file đầu vào có định dạng không mong đợi khiến `ReportWorker` bị chiếm quyền trong container. Từ môi trường chạy, attacker có thể:

1. Sử dụng workload credential của `app-prod` để gọi KMS decrypt với những ciphertext/context mà policy không giới hạn đủ.
2. Sửa key policy hoặc tạo grant nhằm cấp quyền mới cho một identity khác, làm tăng khả năng duy trì truy cập.
3. Dùng key để giải mã DEK của đối tượng tenant khác khi DB/object authorization cũng rộng.
4. Disable/schedule deletion với key dùng chung cho nhiều tenant, gây outage hoặc nguy cơ mất khả năng phục hồi.
5. Dùng secrets do `app-prod` đọc được để gọi vendor hoặc truy cập hệ thống khác.
6. Phát tán dữ liệu qua một outbound route không có recipient/purpose policy.

Không phải bước nào cũng tự thành công trên mọi nhà cung cấp KMS: provider có thể có key policy, permission boundary, guardrail và chờ xóa. **Case giả định cấu hình cho phép những hành động đó** để phân tích thiết kế sai. Mức thiệt hại thực tế phải được chứng minh bằng **effective permissions, resource owner, key state và telemetry**.

### 1.4. Hậu quả theo CIA

| Tài sản | Confidentiality | Integrity | Availability |
| --- | --- | --- | --- |
| Báo cáo tenant | Lộ plaintext nếu có đường lấy ciphertext/DEK | Sửa hoặc thay object nếu quyền storage rộng | Không giải mã được nếu key bị disable/delete |
| Payment signing key | Có thể ký giao dịch trái quyền nếu được dùng sai | Forged authorization/signatures | Không ký giao dịch hợp lệ khi key unavailable |
| Secrets/vendor credentials | Rò secret và mở rộng truy cập | Thay cấu hình/recipient | Vendor revoke/rate-limit |
| Backup và recovery key | Đọc snapshot nhạy cảm | Restore sai version hoặc thay retention | Không khôi phục được backup |
| Audit trail | Lộ identifiers/metadata | Che giấu hoặc không truy được actor | Khó xác minh sự cố |

### 1.5. Phân tích gốc rễ

Lỗi là **failure of separation of duties và least privilege**. `app-prod` chỉ cần thực hiện các crypto operations cho job được phép, nhưng lại có khả năng **thay đổi chính các điều kiện cấp phép**, xóa/disable key và đọc secrets ngoài phạm vi. KMS vẫn thực thi đúng policy đã cấp; **policy sai** khiến KMS trở thành công cụ của attacker.

## 2. Phân biệt key manager, key user, policy administrator và auditor

Từ “key admin” dễ gây hiểu nhầm. Có hệ thống dùng role này để quản lý metadata/rotation, có hệ thống cho cả `Decrypt` hoặc `Sign`; phải phân tích **API quyền hiệu lực** chứ không tin tên role.

| Vai trò logic | Nhiệm vụ chính | Quyền không nên mặc định có |
| --- | --- | --- |
| **Key user / cryptographic consumer** | Sử dụng key theo action/tenant/job đã phê duyệt | `PutKeyPolicy`, `DisableKey`, `ScheduleKeyDeletion`, export key material |
| **Key lifecycle operator** | Tạo/rotate key, theo dõi trạng thái và cryptoperiod | Bulk decrypt customer data, ký payment |
| **Key policy administrator** | Đề xuất/áp policy sau approval | Tự cấp `Decrypt/Sign` cho mình mà không có guardrail |
| **Key custodian/quorum member** | Giữ key shares, phê duyệt import/recovery nhạy cảm | Quyền đơn phương hợp nhất shares/khôi phục |
| **Business crypto broker** | Nhận typed request và dùng KMS cho job hợp lệ | Quản trị trust root hoặc thay domain authorization |
| **Domain/data owner** | Xác định tenant, purpose, permission và dữ liệu hợp lệ | Tự sửa KMS key policy khi không được phân quyền |
| **Security reviewer/approver** | Review privilege delta, emergency grants, rotation/delete | Không nên là service runtime principal |
| **Auditor/detector** | Xem event/version/policy diff, phát hiện anomaly | Đọc raw plaintext hoặc thay audit |
| **Recovery operator** | Khôi phục có scope/approval | Tự xóa retention hoặc cấp decrypt vĩnh viễn |

### Ba cấp thẩm quyền khác nhau

- **Được phép yêu cầu sử dụng key:** KMS authz và workload credential ở crypto boundary.
- **Được phép truy cập plaintext:** Domain/data authorization, ciphertext/DEK access, key usage và output channel phải cùng cho phép.
- **Được phép thay đổi ai có quyền:** Control-plane IAM/key policy/role grants, thường cần **đánh giá đặc quyền và phê duyệt độc lập**.

Một key user có `Decrypt` nhưng không có ciphertext hoặc encrypted DEK vẫn có thể bị giới hạn bởi data controls. Ngược lại, nếu có quyền toàn bộ object và unrestricted `Decrypt`, confidentiality boundary đã bị mất. **KMS authn không tự kiểm tenant ownership trừ khi policy/context binding được xây đúng**.

## 3. DFD: Ranh giới dữ liệu, mật mã và quản trị

```mermaid
flowchart TD
    U["Tenant user / service caller"] --> GW["Gateway: authenticate client"]
    GW --> API["ReportService: resource/tenant PEP"]
    API --> REG["Trusted tenant/resource/job registry"]
    API --> BROKER["Crypto broker: typed operation + policy"]
    BROKER --> KMS["KMS/HSM: key usage enforcement"]
    API --> OBJ[("ObjectStore: ciphertext + wrapped DEK")]
    KMS -.-> AUD[("Safe KMS audit events")]
    API -.-> AUD
    BROKER -.-> AUD
    ADMIN["Key lifecycle operator"] --> CTRL["Protected key management control plane"]
    APPROVER["Independent security approver"] --> CTRL
    CTRL --> KMS
    CTRL --> KEYREG[("Key registry/version/tenant mapping")]
    REC["Recovery operator + approved grant"] --> RECOV["Controlled restore broker"]
    RECOV --> KMS
    RECOV --> BACKUP[("Immutable backup")]
    CI["Reviewed IaC/release pipeline"] --> CTRL
    EGRESS["Egress recipient broker"] --> EXT["Approved recipient"]
    API --> EGRESS
```

### Những boundary cần bảo vệ

1. **Client → ReportService:** user/tenant/resource ID từ request không tự xác nhận quyền đọc.
2. **Service → Crypto broker:** workload identity và action/purpose phải được xác minh; request data không phải quyền.
3. **Crypto broker → KMS:** KMS key policy chỉ chấp nhận broker/service principals được cấp quyền đúng operation/context.
4. **Service → ObjectStore:** ciphertext, wrapped DEK, object owner và metadata có thể nhạy cảm; cần data PEP và storage ACL.
5. **Control plane → KMS:** create/rotate/update policy/disable/schedule-delete là **quyền quản trị**, không cấp cho service có xử lý input khách hàng.
6. **Approval → Control plane:** một approver hoặc operator không nên tự sửa guardrail rồi tự phê duyệt.
7. **KMS → Audit:** security event có source/principal/key version/result, nhưng không log plaintext key hay secrets.
8. **Backup/DR → KMS:** recover old ciphertext cần key versions hợp lệ và phê duyệt; key deletion có thể phá khả năng khôi phục.
9. **Service → Egress:** nhận plaintext đúng quyền không đồng nghĩa được gửi sang bất kỳ domain/recipient nào.
10. **CI → IAM/KMS config:** build/deploy runner phải có trust-zone separation và policy-as-code gate.

### Hai đường quyền song song

```text
Data plane:
  verified user/job -> data/resource PEP -> allowed ciphertext
  -> scoped crypto broker -> KMS usage -> authorized plaintext

Control plane:
  approved change request -> SoD/security review -> key policy/rotation
  -> independent runtime validation -> audit and reconciliation
```

Không để data-plane workload **tự gọi trực tiếp control-plane API** rồi nới quyền sử dụng của mình. Tương tự, không để key administrator dùng một lệnh quản trị để “test decrypt” trên dữ liệu khách hàng ngoài quy trình có thẩm quyền.

## 4. Threat model theo actor và STRIDE

### Đối tượng tấn công

| Actor | Khả năng | Rủi ro chính |
| --- | --- | --- |
| Authenticated tenant user | Gửi object IDs, export jobs, request payload | BOLA, lạm dụng crypto broker, key oracle |
| Compromised ReportWorker | Có process identity và network trong runtime | Bulk decrypt, privilege escalation nếu role quá rộng |
| Privileged KMS policy operator | Có thể sửa grants/policy | Self-grant crypto rights, covert access |
| Compromised CI runner/dependency | Chạy code trong build/release boundary | IAM trust abuse, key policy tampering |
| Insider/auditor | Truy cập metadata/security logs | Lộ thông tin hoặc che thay đổi |
| Backup/recovery operator | Truy cập snapshot và recovery workflow | Unauthorized restore, obsolete data revival |
| External vendor | Nhận data/requests, gửi callback | Exfiltration, content tampering, replay |
| Cloud/cluster administrator | Có thể thao tác IAM/workload bindings | Giả mạo key user hoặc policy admin |

### STRIDE cụ thể

| Loại | Case misuse | Kiểm soát |
| --- | --- | --- |
| **Spoofing** | Worker tự khai `role=key-admin`, `tenant=Birch` | Verified peer/workload identity, tenant registry |
| **Tampering** | Sửa key policy, encryption context, grant version, wrapped DEK metadata | Protected changes, authentic data bindings |
| **Repudiation** | Một shared principal vừa create policy vừa decrypt | Distinct identities + independent audit |
| **Information disclosure** | Bulk decrypt qua `Decrypt(anyCiphertext)` | Operation/resource/context scoping và data PEP |
| **Denial of Service** | Disable/schedule delete key đang dùng, rate-limit KMS | No delete rights for apps, recovery plan/quotas |
| **Elevation of privilege** | Key manager tự grant `Decrypt` hoặc change trust policy | SoD, permission boundary, policy guardrails |

### Không giả định HSM giải quyết mọi vấn đề

HSM/KMS có thể giữ key material không xuất trực tiếp, enforce APIs và ghi audit, nhưng một principal được phép yêu cầu `Decrypt` hoặc `Sign` có thể lạm dụng **crypto operation** để lấy plaintext/tạo chữ ký mà không cần xuất key material. **Non-exportable key ≠ non-abusable key**. Cần giới hạn **ai, dùng thao tác gì, cho dữ liệu/mục đích nào, bao nhiêu lần và theo workflow nào**.

## 5. Security invariants: Những điều phải luôn đúng

Các mã `KS-xx` dưới đây là **bất biến nội bộ của case study**, không phải các điều khoản của tiêu chuẩn hoặc API KMS chính thức.

> **KS-01 — Distinct duties:** Runtime key user không có quyền tạo/sửa key policy, grant tùy ý, disable hoặc schedule deletion.

> **KS-02 — No implicit decryption for administrators:** Vai trò quản trị vòng đời/policy không mặc định có `Decrypt/Unwrap/Sign` hay quyền đọc dữ liệu khách hàng.

> **KS-03 — Prevent self-grant escalation:** Key policy administrator không tự cấp quyền dùng khóa cho chính mình ngoài quy trình/guardrail độc lập.

> **KS-04 — Authentic workload identity:** KMS/crypto broker xác minh đúng principal, environment, issuer và audience, không tin role/tenant từ header tự khai.

> **KS-05 — Key-purpose separation:** Key encryption, signing, authentication và key wrapping có scope/usage hợp lệ; không dùng một key cho mọi mục đích.

> **KS-06 — Tenant/resource binding:** Mọi crypto operation nhạy cảm liên kết với tenant, key reference, object owner, purpose và job/actor được verified.

> **KS-07 — Data-plane defense in depth:** Data service, object store và crypto broker đều có PEP phù hợp; một `Decrypt` Permit không tự cho phép export.

> **KS-08 — Minimal key access:** Services chỉ có operations/key aliases/versions cần thiết, không wildcard theo toàn organization/account.

> **KS-09 — Key lifecycle integrity:** Create, activate, rotate, disable, revoke, delete và restore có owner, evidence, approvals và guardrails theo rủi ro.

> **KS-10 — Safe rotation and cryptoperiod:** Version chuyển đổi và key rollover được kiểm, không đột ngột phá khả năng giải mã dữ liệu/backup còn cần.

> **KS-11 — Fail secure on unknown authority:** IAM/KMS/PDP outage hoặc malformed context không thành `ALLOW`, plaintext fallback hay shared root key.

> **KS-12 — No forbidden effects:** DENY/expiry/revoke/timeout không tạo plaintext output, ciphertext ngoài scope, grants, signed outputs, key changes hay external transfers trái quyền.

> **KS-13 — Segregated key custody:** Quyền backup/recovery/deletion và kiểm soát cryptographic material có SoD/quorum khi risk yêu cầu.

> **KS-14 — Independent audit:** Mọi crypto use và key policy/lifecycle change quan trọng có verified actor/workload, action, keyRef/version, context outcome và audit-of-audit.

> **KS-15 — Metadata privacy:** Logs, telemetry, ciphertext metadata, wrapped DEK và key ARNs/aliases không lộ raw key material, plaintext hoặc PII không cần thiết.

> **KS-16 — Independent revoke:** Có thể thu hồi ReportWorker hoặc một tenant grant mà không vô hiệu hóa mọi service/tenant khác ngoài policy.

> **KS-17 — Protected CI/control plane:** Untrusted build/CI role không sửa key policy/trust roots, cấp grants production hay truy cập private key material.

> **KS-18 — Backups remain recoverable:** Rotation/delete/restore phải được kiểm theo cryptographic dependency, retention, legal hold và DR contract.

> **KS-19 — Bounded abuse:** Crypto broker/KMS usage có quotas, cost/concurrency budgets và detection cho abnormal decrypt/sign operations.

> **KS-20 — Positive continuity:** Các luồng mã hóa, giải mã và ký hợp lệ vẫn hoạt động trong SLO có kiểm soát; deny-all không phải thành công về thiết kế.

### Bất biến không chỉ ở KMS policy

Nếu ứng dụng có `kms:Decrypt` chỉ trên key của tenant Aster nhưng đọc được ciphertext từ object tenant Birch được mã hóa bằng **cùng KEK dùng chung**, KMS có thể vẫn decrypt dù quyền data sai. Ngược lại, key admin không có decrypt trực tiếp nhưng có `PutKeyPolicy` tự cấp decrypt thì **KS-03** đã bị vi phạm. Mỗi invariant cần **tối thiểu một negative/fault test tại điểm hiệu lực**, một positive test tương ứng và bằng chứng về đường bypass.

## 6. Phân loại key và tách theo mục đích

Không phải mọi “key” đều có cùng tính chất. Một số khóa mã hóa dữ liệu, một số ký chứng từ, một số chứng thực phiên hoặc wrap key khác. Cách cấp quyền, quản lý vòng đời, backup và revoke phải theo **loại key và hậu quả khi bị dùng sai**.

| Loại | Mục đích | Crypto operation có thể cho phép | Quyền cần tách riêng |
| --- | --- | --- | --- |
| **KEK / KMS encryption key** | Bảo vệ DEK, ciphertext | Encrypt/Decrypt, Wrap/Unwrap, GenerateDataKey theo nền tảng | Create, policy/grant, disable/delete |
| **DEK / data key** | Mã hóa nội dung object/row | Encrypt/Decrypt cục bộ trong runtime | Sinh, lưu bản wrapped, xóa plaintext và rotation |
| **Signing key** | Ký artifact, document, message/transaction | Sign với approved payload/purpose | Key policy, import, rotation, export, revoke |
| **Verification key** | Xác minh chữ ký | Verify (thường có thể public) | Không tự cấp quyền sign |
| **MAC/HMAC key** | Tính/xác minh mã xác thực | Generate/Verify MAC | Không tự dùng làm encrypt/sign tùy tiện |
| **TLS private key** | Chứng thực peer/kênh | TLS handshake/sign operations | Cert issuance/trust bundle/CA policy |
| **API key/secret** | Credential truy cập hệ thống | Authentication tại recipient | Issuance/rotation/access/revocation |
| **Database encryption key** | Mã hóa storage/TDE hoặc layer riêng | Provider-managed use | Storage admin không tự có dữ liệu+key admin |
| **Backup/recovery key** | Khôi phục snapshot, long-lived archives | Decrypt/unwrap trong recovery context | Delete/disable/restore authorization, retention |

### Không dùng một signing key để “thử ký bất kỳ payload”

Nếu service có quyền `Sign` trên private key ký giao dịch, nó có thể ký một message không đúng nghiệp vụ. HSM không biết amount, ownership hoặc SoD nếu không có **business signing broker** kiểm payload/intent. Tách **key management vs signing use** phải kết hợp **action-specific signing authorization**, không chỉ một API `Sign(bytes)` không giới hạn.

### Key alias không phải authorization boundary

Alias thường giúp ứng dụng tìm key hiện hành khi rotate. Nếu policy cấp `Decrypt` trên **tất cả key mà alias có thể trỏ tới** hoặc key IDs wildcard, một principal có thể giải mã ngoài phạm vi. Alias có thể thay trỏ, nên cần review **ai sửa alias, alias-to-key mapping, key usage purpose và authorization ở resource-level**. Một số provider có semantics khác nhau về key ID/alias khi decrypt; không suy từ tên alias mà bỏ qua kiểm tra ciphertext/key context.

### Cryptoperiod và phạm vi dữ liệu

Không phải mọi key đều cần cùng TTL/rotation. KEK wrapping DEKs nhiều năm có dependency khác private signing key ngắn hạn. Hãy phân loại **data lifetime, key compromise window, legal hold, audit retention, performance, recovery constraints và provider capabilities**; quyết định key rotation plan, rewrap/re-encryption strategy và version support phù hợp.

## 7. Envelope encryption và quyền điều khiển plaintext

Envelope encryption là một pattern giảm việc dùng KMS cho từng byte dữ liệu. Thay vì KMS mã hóa toàn bộ báo cáo lớn, ứng dụng có thể dùng một **DEK ngẫu nhiên** để encrypt object, còn KMS tạo/wrap DEK với một KEK. Bản plaintext DEK chỉ nên sống trong phạm vi cần thiết và được xử lý theo khả năng runtime.

### Luồng ghi dữ liệu

```mermaid
sequenceDiagram
    participant A as ReportService / authorized workload
    participant P as Tenant + resource PEP
    participant K as KMS using scoped KEK
    participant O as Object storage
    A->>P: Can create report for tenant A?
    P-->>A: Verified job/tenant/purpose
    A->>K: GenerateDataKey with verified context
    K-->>A: Plaintext DEK + wrapped DEK
    A->>A: AEAD encrypt content, bind metadata as AAD
    A->>O: Store ciphertext, wrapped DEK, keyRef/version, metadata
    A->>A: Release/zeroize DEK when possible
```

### Luồng đọc dữ liệu

```mermaid
sequenceDiagram
    participant U as Verified reader
    participant S as ReportService
    participant P as Domain PEP / registry
    participant O as Object storage
    participant K as KMS
    U->>S: Read reportRef
    S->>P: Verify owner, tenant, purpose and reader
    P-->>S: Permit projection for current resource
    S->>O: Fetch ciphertext + wrapped DEK
    O-->>S: Authorized encrypted envelope
    S->>K: Unwrap/Decrypt data key with trusted context
    K-->>S: Plaintext DEK via protected channel
    S->>S: AEAD verify tag and decrypt required projection
    S-->>U: Authorized response, no secret leakage
```

### Ba lớp kiểm soát cần đồng thời

1. **Data authorization:** requester có quyền lấy report/tenant/fields không? Kiểm tại domain PEP và object store.
2. **Key usage authorization:** runtime service có quyền dùng đúng KEK và operation với context hợp lệ không?
3. **Output authorization:** có được trả plaintext cho requester hoặc gửi ra recipient cụ thể không?

Nếu chỉ kiểm lớp 2, KMS có thể giải mã đúng một object mà user không có quyền. Nếu chỉ kiểm lớp 1 nhưng service có `Decrypt(anyKey)` và DB root privilege, compromised runtime vẫn truy cập vượt boundary. Nếu bỏ lớp 3, một export có thể gửi dữ liệu đúng tenant nhưng tới một recipient không được phê duyệt.

### AEAD và encryption context

Với mã hóa có xác thực (AEAD), thông tin metadata cần binding có thể được đưa vào **Additional Authenticated Data (AAD)** theo giao thức. KMS cũng có thể hỗ trợ **encryption context** cho một số loại key/API. Cả hai cần thiết kế **schema có version, nguồn dữ liệu được tin, cách chuẩn hóa và exact matching**. Không để client chọn `tenant=B` trong encryption context rồi được xem như ownership.

**Encryption context không phải secret.** Nó có thể xuất hiện trong KMS audit metadata, nên không đặt raw PII/password/token trong đó. Một context `tenantRef` chỉ hữu ích nếu service xác minh tenant chính xác trước khi gọi và policy KMS thực sự enforce context khi phù hợp.

### Key rotation không đồng nghĩa decrypt lại tất cả object

Một số hệ thống KMS rotation giữ key versions lịch sử để giải mã ciphertext cũ; một số use case đòi **rewrap DEKs**, **reencrypt dữ liệu** hoặc **migrate key references**. Các thao tác khác nhau về chi phí, khả năng phục hồi và hiệu lực sau revoke. Không tuyên bố “rotate key = mọi dữ liệu cũ không giải mã được với key bị lộ” nếu ciphertext/old DEK vẫn có thể truy cập.

## 8. Thiết kế phân quyền theo key, thao tác, tenant và ngữ cảnh

Hệ thống đa tenant cần tránh việc một `svc-report` có `Decrypt` toàn bộ account rồi dùng client-supplied `tenantId` để chọn dữ liệu. Chọn granularity theo rủi ro: per-data-classification, per-service-purpose, per-tenant, per-region hoặc phối hợp với resource-level broker.

### Ma trận quyền khởi điểm

| Principal | Key/actions hợp lệ | Không được phép |
| --- | --- | --- |
| `svc-report-ingest` | Generate/Encrypt đúng report/tenant job | Bulk decrypt, change key policy, delete |
| `svc-report-view` | Decrypt báo cáo đúng reader/tenant/field projection | Decrypt backup/payment signing key |
| `svc-report-export` | Unwrap đúng job + approved recipient | Arbitrary decrypt, alias rewrites, wildcard egress |
| `svc-payment-sign` | Sign approved payment intent | Decrypt customer reports, arbitrary signing |
| `svc-backup-writer` | Encrypt/GenerateDataKey đúng backup target | Decrypt/restore/delete key |
| `svc-recovery-broker` | Scoped Decrypt cho approved restore case | KMS root policy, self-approval, arbitrary export |
| `key-lifecycle-operator` | Create, configure, rotate theo process | Decrypt/sign customer payload |
| `key-policy-admin` | Propose/apply policy theo protected workflow | Self-grant, disable/delete đơn phương |
| `security-auditor` | Read selected key metadata/audit | Decrypt, sign, change policy |
| `ci-untrusted-builder` | Build/test using fake keys | Production KMS use/policy and secrets |
| `release-promoter` | Deploy approved artifact/limited config | Arbitrary key deletion or plaintext decrypt |

### Một identity có thể chỉ được làm một phần API

Key usage không nhất thiết đồng nghĩa đủ cả `Encrypt`, `Decrypt`, `GenerateDataKey`. Ví dụ `BackupWriter` chỉ cần **write encrypted snapshot**, không cần decrypt bản cũ. `ReportViewer` có thể chỉ cần decrypt đúng projection, không cần rotate policy. Permission matrix phải bám **workflow**, không gom toàn bộ “kms:*” vì team muốn dùng một SDK đơn giản.

### Tenant isolation: key per tenant hay shared key?

| Lựa chọn | Ưu điểm | Hạn chế/rủi ro |
| --- | --- | --- |
| **Một shared KEK cho nhiều tenant** | Dễ vận hành, ít key resources | KMS context/policy và data PEP sai có thể ảnh hưởng nhiều tenant |
| **Per-tenant KEK** | Tách quyền/key lifecycle theo tenant, revoke dễ phân vùng hơn | Nhiều keys, quotas/cost/rotation và mapping complexity |
| **Per-tenant+purpose KEK** | Phân biệt báo cáo/payment/backup và blast radius | Số lượng keys, policy drift và DR tăng |
| **Per-account/region isolation** | Giảm trust/control plane chung khi yêu cầu cao | Chi phí, replication/availability và vận hành khó |
| **Broker-scoped DEKs trên KEK chung** | Linh hoạt cho nhiều jobs | Broker trở thành TCB lớn, phải kiểm job/tenant và storage |

Không có “per tenant key bắt buộc cho mọi hệ thống”. Chọn theo classification, threat model, regulatory/contract, number of tenants, revoke needs, key quotas, SLO và isolation target. Quan trọng hơn là **ai dùng key nào với dữ liệu nào** và liệu một compromised principal có thể bypass ranh giới bằng API khác không.

### Mapping keyRef không được lấy thẳng từ client

Anti-pattern: `request.keyId` do client gửi được dùng để chọn KMS key, miễn principal có `Decrypt`. Kiểu an toàn hơn: lấy **keyRef** từ authoritative registry theo resource/tenant/version; backend kiểm quyền user/job trước khi crypto broker gọi KMS.

### Egress và data minimization

Một `ReportExporter` được phép `Decrypt` dữ liệu đúng tenant vẫn không được phép gửi toàn bộ plaintext ra vendor hoặc Internet. Kết quả xuất phải có **field projection, recipient binding, purpose, expiry, byte/record limits và audit**; egress broker/network policy chặn đường gửi ngoài dự kiến.

## 9. Separation of duties thực sự: chống vòng tự cấp quyền

Vấn đề khó nhất không phải phân loại `KeyUser` và `KeyAdmin` trong bảng. Vấn đề là **admin có thể tự đổi role/trust/policy để có Decrypt hay không?** Nếu có, khả năng tách quyền vẫn chỉ là hình thức.

### Đường leo thang điển hình

```text
PolicyAdmin: cannot call KMS Decrypt today
PolicyAdmin: can edit key policy freely
PolicyAdmin: adds own principal to Decrypt allow
PolicyAdmin: assumes newly granted use role
PolicyAdmin: decrypts customer data

Result: "no direct Decrypt" did not enforce a real separation.
```

### Các lớp bảo vệ

1. **Định nghĩa role rõ:** key users, lifecycle operators, policy proposers, security approvers và emergency responders là các principals khác nhau.
2. **Protected approval workflow:** các thay đổi cấp decrypt/sign/delete, trust-root changes hoặc grants có risk cao cần independent approval/SoD và change ticket.
3. **Permission boundary/guardrails:** giới hạn khả năng tự cấp quyền của admin khi nền tảng hỗ trợ; dùng organization/account policy và infrastructure controls đúng semantics.
4. **Service control plane isolation:** app/CI identities không có quyền sửa policy/issuer/trust relationship.
5. **Verified effective policy:** xét cả union quyền theo identity policies, key/resource policies, grants, delegation, trust relationships và other principals.
6. **Audit độc lập:** log được protect khỏi chính principal thay quyền; alerts cho grant, alias, delete, disable và policy drift.
7. **Break-glass governance:** quyền khẩn cấp có JIT, TTL, owner, lý do, dual approval khi phù hợp và post-action review.

### Hai người cùng approve vẫn có thể sai

Nếu hai approvers cùng dùng chung tài khoản admin hoặc cùng có khả năng chỉnh approval workflow rồi ghi “approved”, SoD không độc lập. Cần xem **identity assurance, roles, who can amend policy-as-code gates, emergency overrides, audit storage và operation lifecycle**.

### Không để service admin kiêm key admin

Một platform engineer có thể có quyền deploy `ReportService`; nếu họ còn có quyền chọn arbitrary service account và đọc secrets của `CryptoBroker`, họ có thể **mượn quyền Decrypt** ngay cả khi không có direct KMS permission. SoD phải xét **impersonation/role assumption/deploy-as** và control plane capabilities, không chỉ danh sách direct API actions.

## 10. Key policy, IAM policy, grant và effective permissions

Một KMS có thể kết hợp **key/resource policy, IAM identity policy, grants, permission boundaries, organization policies và trust assumptions**. Semantics cụ thể phụ thuộc provider: có nơi default deny, có nơi key policy cho phép IAM delegation, có nơi grants có scope/retire/revoke khác nhau. Không suy luận hiệu lực chỉ bằng đọc một JSON policy cắt ngắn.

### Ba mặt quản trị

| Mặt | Ví dụ | Điều phải kiểm |
| --- | --- | --- |
| **KMS key policy/resource policy** | Ai có quyền operations trên keyRef? | Principal/conditions/action scope, owner |
| **IAM trust/identity policy** | Ai có thể assume key user/admin role? | Issuer/subject/environment/role chain |
| **Grant lifecycle** | Ai được CreateGrant/RevokeGrant, grant áp cho ai? | Scope, operations, retiring principal, expiry/revocation |

### Chính sách giả lập để thảo luận

```yaml
# Policy NGỮ NGHĨA minh họa; không phải AWS/GCP/Azure syntax.
keyRef: report-tenant-aster-kek
purpose: report-data-key-wrap
default: DENY
permissions:
  - principal: svc-report-view
    operations: [Decrypt]
    conditions:
      workloadEnvironment: production
      dataClass: tenant-report
      verifiedTenantRef: tenant-aster
      contextPurpose: report-view
  - principal: svc-report-ingest
    operations: [GenerateDataKey, Encrypt]
    conditions:
      workloadEnvironment: production
      verifiedTenantRef: tenant-aster
  - principal: key-lifecycle-operator
    operations: [DescribeKey, RotateKey]
    conditions:
      approvedChangeRef: required
  - principal: security-auditor
    operations: [DescribeKey]
explicitlyDenied:
  - principal: svc-report-view
    operations: [PutKeyPolicy, CreateGrant, DisableKey, ScheduleKeyDeletion]
```

Các field `verifiedTenantRef`, `approvedChangeRef` ở đây **không tự trở thành điều kiện được KMS thực thi**. Phải triển khai qua cơ chế IAM/KMS/provider hỗ trợ hoặc broker đã xác thực và thử actual behavior. Đặc biệt, **KMS encryption context có thể do caller cung cấp**, nên không được coi nó là proof về tenant nếu không có nguồn authoritative binding.

### Prevent self-grant

Một chính sách mạnh cần kiểm thử các chuỗi: **policy admin → grant mình Decrypt**, **developer → deploy workload mang decrypt role**, **app principal → CreateGrant cho attacker**, **CI builder → assume release promoter**, và **recovery operator → restore key policy unrestricted**. Chỉ test direct `Decrypt` từ admin là thiếu.

### Cẩn trọng khi revoke grant

Với grants/token/cache, thu hồi permission không nhất thiết chặn mọi request tức thời ở mọi service nếu có **propagation delay hoặc already-issued credentials**. Critical workflows cần thiết kế **fresh PEP checks, short TTL, gating ở broker, abort/fencing** theo risk. Kiểm `DENY` tại cuối hiệu lực, không chỉ khi grant record chuyển `REVOKED`.

## 11. Key administration operation có mức rủi ro khác nhau

Không phải thao tác admin nào cũng nguy hiểm như nhau. Metadata read có thể tương đối thấp, còn policy replacement và key disable/delete có thể gây rò dữ liệu hoặc mất khả năng khôi phục.

| Thao tác | Rủi ro | Kiểm soát gợi ý |
| --- | --- | --- |
| `DescribeKey/ListKeys` | Lộ metadata/alias, inventory | Read-only role, giới hạn log/access |
| `CreateKey` | Tạo key sai scope/cost/quản trị | Template/owner/tag/rotation/registration |
| `Enable/DisableKey` | Outage và khả năng phục hồi | Approval/change window/impact inventory |
| `RotateKey` | Incompatibility/version errors | Tested cryptoperiod and rollback |
| `PutKeyPolicy` | Thay root of authorization | Protected SoD, semantic privilege diff |
| `CreateGrant` | Delegation quyền sử dụng mới | Constrain grantee/operations/key/retirement |
| `RevokeGrant` | Dừng apps/jobs, outage | Scoped procedure, monitoring/owner |
| `ScheduleKeyDeletion` | Hủy key và mất khả năng phục hồi | Dual control, waiting period/retention inventory |
| `ImportKeyMaterial` | Phụ thuộc custody/expiry/bản sao bên ngoài | Quorum/secure transfer/provenance/recovery |
| `Replicate/RestoreKey` | Cross-region/cross-account access, key resurrection | Regional policy, DR approval, trust binding |
| `Sign/Decrypt` | Giả chữ ký, lộ plaintext | Key-user PEP, action/data/job restrictions |

### Không gộp delete vào create

Một người vận hành có thể cần tạo key mới và kiểm metadata nhưng **không** cần vô hiệu hóa key production đang bảo vệ hàng triệu objects. Việc chia roles theo operations, blast radius và approvals giúp giảm rủi ro operator error hoặc compromised admin.

### Không tự “disable key để chặn hacker” khi chưa đánh giá tác động

Disable có thể ngăn nhiều crypto operations, nhưng cũng làm dừng services hợp lệ và phá recovery cho dữ liệu cần thiết. Incident response cần xác định key dependency graph, alternative containment (revoke principal/grant, block service, restrict policy), business SLO và cách khôi phục. **Ứng phó có kiểm soát**, không dùng lifecycle action nguy hiểm thay cho authorization fix.

## 12. Workload identity riêng cho key users

Để key usage chỉ thuộc đúng service, KMS cần biết ai gọi; ứng dụng cần có **workload identity có thể xác thực và cấp quyền riêng**, thay vì shared static credential được copy vào nhiều containers.

### Phân biệt các principal

| Identity | Quyền phù hợp | Trust boundary |
| --- | --- | --- |
| `svc-report-view` | Decrypt KEK cho report viewer sau domain PEP | API runtime → crypto broker/KMS |
| `svc-report-ingest` | GenerateDataKey để mã hóa report mới | Ingest runtime → KMS |
| `svc-payment-sign` | Sign approved payment intent | Payment broker → signing HSM |
| `svc-backup-writer` | Encrypt/wrap backup DEK | Backup runtime → KMS |
| `svc-key-rotator` | Rotate theo kế hoạch được duyệt | Protected maintenance/control plane |
| `svc-restore-executor` | Decrypt scoped backup trong approved restore job | Recovery zone → KMS |
| `human-security-approver` | Approve policy/delete changes | Identity/approval plane |
| `ci-test-builder` | Dùng fake/test-only keys | Untrusted build zone |

### Cloud workload identity và service accounts

Một workload có thể được cấp short-lived credential qua platform identity/federation (Kubernetes ServiceAccount, cloud managed identity, SPIFFE/SPIRE-style attestation hoặc phương án tương đương). Cần **bind chính xác issuer, subject, audience, namespace, runtime, account/environment và role**. Một staging pod không được assume production `key-policy-admin` chỉ vì tên service account giống nhau.

### Service identity không tự giới hạn key operations

Nếu `svc-report-view` có credential đúng nhưng policy `kms:*` trên mọi key, nó vẫn có blast radius cao. Authentication chỉ trả lời “ai đang yêu cầu”; authorization trả lời “được làm gì với key nào, tenant/resource/context nào”.

### Không chuyển end-user token thành KMS credential

Một JWT của người dùng `Aster` có thể hợp lệ để gọi `ReportService`, nhưng không nên được KMS coi là quyền decrypt trực tiếp mọi ciphertext. Domain API kiểm user/resource/tenant và sử dụng **workload principal scoped to an operation**; khi cần user delegation, lưu intent/context có nguồn tin cậy và TTL thay vì gửi raw access token xuyên nhiều services.

### Service account bị giả qua deploy-as

Một developer không có direct decrypt nhưng được phép deploy pod có `serviceAccountName=svc-report-view` và đọc output logs có thể **mượn quyền decrypt**. Tách quyền còn phải bảo vệ **who may bind workload identities, exec into pods, view secrets/environment, alter admission policies và release artifacts**.

## 13. Tách quyền tại data plane: crypto broker và domain PEP

Hệ thống có thể cho ReportService gọi KMS trực tiếp nếu app dễ review và quyền key rất hẹp. Tuy nhiên, khi nhiều callers hoặc action nhạy cảm, một **crypto broker** giúp tập trung typed operations và kiểm policy, miễn là broker không trở thành “root decrypt server”.

### Crypto broker phải có các thuộc tính nào?

- **Không nhận arbitrary `keyArn`/ciphertext** rồi trả plaintext cho mọi caller có token hợp lệ.
- Xác minh workload peer identity/audience, application actor/delegation và exact action.
- Lấy resource/tenant/owner/field purpose từ registry đáng tin, không tin client-supplied metadata.
- Giới hạn **keyRef→purpose/resource mapping**; không cho tự chọn key tùy ý.
- Chỉ expose typed API: `createReportEnvelope`, `readAuthorizedReportProjection`, `signApprovedPayment`, `restoreApprovedBackup`.
- Ràng buộc grant/version/TTL/approvals và recheck khi commit/output.
- Có quotas/rate/concurrency, timeouts, audit và no plaintext logging.
- Không sở hữu key-policy/delete authority trong cùng runtime role.

### So sánh API

```text
Unsafe generic endpoint:
  POST /kms/decrypt-any
  {keyId: userChosen, ciphertext: arbitrary, tenant: userChosen}
  -> returns plaintext

Safer domain-oriented endpoint:
  POST /reports/{reportRef}/read-projection
  Authn: verified reader + workload caller
  Authz: trusted report owner/tenant/field, active grant
  Internal: mapped KEK + wrapped DEK + AEAD integrity
  Output: authorized projection only
```

**Không có endpoint nào tự “an toàn” chỉ bằng tên.** Backend phải thực sự enforce các constraints và dữ liệu cần được bảo vệ ở các lớp DB/object/KMS/egress. Crypto broker dùng global KMS decrypt + DB root vẫn là TCB lớn; có thể giảm bằng per-tenant key controls và workload/account isolation.

### KMS-only vs broker-only

Một KMS key policy có thể kiểm principal/key/operation/context, nhưng thường không biết report đang thuộc tenant nào hoặc user có permission gì tại transaction. Broker/domain PEP có ngữ nghĩa đó. Ngược lại, broker có thể có bug; giới hạn KMS principal/key/operation và storage ACL để **một lớp sai không mở toàn bộ dữ liệu**.

### Signing broker

Với private signing key, thay `Sign(anyBytes)` bằng `signApprovedPaymentIntent(paymentId)`:

1. Kiểm user/payment owner, amount/currency, workflow state, SoD.
2. Tạo canonical payload từ database authoritative state, không tin body bytes do caller cung cấp.
3. Kiểm approval/version/idempotency và key purpose/tenant.
4. Gọi HSM/KMS `Sign` theo service principal riêng.
5. Ghi audit operation ID/signature output không chứa private key, không ký lại trái policy.

## 14. Key lifecycle: tạo, kích hoạt, rotate, ngừng dùng, thu hồi và xóa

Khóa là **tài sản có vòng đời**; những thao tác ảnh hưởng tới quyền hoặc khả năng giải mã cần được thiết kế ngay lúc khởi tạo, thay vì chờ sự cố.

### State machine minh họa

```mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> APPROVED: owner + purpose + risk review
    APPROVED --> CREATED: dedicated admin principal
    CREATED --> ACTIVE: policy and usage tests pass
    ACTIVE --> ROTATING: approved rollover
    ROTATING --> ACTIVE: new version and old-data access verified
    ACTIVE --> SUSPENDED: suspected compromise/emergency
    SUSPENDED --> ACTIVE: reapproval and validation
    ACTIVE --> RETIRING: no new encrypt/sign operations
    RETIRING --> PENDING_DELETION: inventory + retention approval
    PENDING_DELETION --> DELETED: provider retention/waiting policy
    SUSPENDED --> RETIRING: controlled decommission
    DELETED --> [*]
```

Đây là **state machine nghiệp vụ minh họa**, không phải mọi KMS đều có các trạng thái/khả năng revert giống nhau. Một số hành động xóa key material có thể không phục hồi được; một số managed key deletion có waiting period, nhưng không được dựa vào giả định “luôn có thể undo”.

### Tạo key

Ghi **purpose, owner, data classification, workload principals, region, retention, key type/algorithm, aliases, legal/contract constraints và anticipated recovery**. Tạo key qua protected workflow, không cho application runtime tự tạo vô hạn keys rồi bỏ rơi.

### Kích hoạt

Trước khi key `ACTIVE`: kiểm policy không tự cấp quyền ngoài scope, approver/owner riêng, key registry mapping chính xác, các **positive/negative decrypt/sign tests** chạy trên key fixture tương đương và audit ingestion hoạt động.

### Rotation

Thiết kế mô hình:

- **Automatic managed rotation** nếu provider/kind hỗ trợ và đáp ứng cryptoperiod.
- **New key alias/version rollover** khi cần thay KEK hoàn toàn.
- **Rewrap DEKs** để thay KEK bảo vệ data keys mà không nhất thiết decrypt full data.
- **Reencrypt data** nếu threat model hoặc thuật toán/data compromise đòi.
- **Re-sign/reissue** đối với signing/verifying keys khi cần, chú ý trust chains và historical signatures.

Trong mọi trường hợp cần xác định **dữ liệu cũ/backup, key version, rollback/restore, active clients và deployment compatibility**.

### Disable/revoke

Nếu nghi compromised key user, thu hồi **principal/grant/service role** có thể tốt hơn disable KEK dùng chung nếu làm giảm blast radius mà không phá mọi tenant. Nếu key material thực sự bị lộ, cần xem **crypto compromise impact, object re-encryption/rewrap, signature/key replacement và notification**; chỉ revoke caller không làm plaintext đã lộ quay lại.

### Deletion

Trước `ScheduleKeyDeletion`, kiểm **key dependency graph**: object versions, database fields, backups/archives, audit signatures, disaster-recovery copies, imported key material, legal hold và region replicas. Một key không còn được dùng cho new encryption vẫn có thể **cần decrypt dữ liệu lịch sử**.

### Retired key không nhất thiết bị xóa ngay

Một key đã retire có thể cần giữ chế độ **decrypt-only** trong một thời hạn có kiểm soát để đọc dữ liệu cũ hoặc verify chữ ký lịch sử. Giảm quyền, hạn job và theo dõi usage; đừng để retired key vô hạn có toàn quyền encrypt/sign như active key.

## 15. Rotation và key versioning thực tế

Thiết kế rotation phải cân bằng **security assurance, SLO, compatibility, recovery và data residency**. Không chỉ viết cron `rotate`.

### Versioned envelope metadata

```json
{
  "objectRef": "report-opaque-731",
  "tenantRef": "tenant-aster",
  "cryptoFormatVersion": 3,
  "keyRef": "report-aster-kek",
  "keyVersionRef": "key-version-opaque-8",
  "wrappedDekRef": "wrapped-dek-opaque",
  "algorithm": "AEAD-approved-suite",
  "aadSchemaVersion": 2,
  "ciphertextDigestRef": "digest-opaque",
  "createdAt": "2026-12-03T05:00:00Z"
}
```

**Đây là metadata schema minh họa**, không phải yêu cầu cấu trúc KMS hay tên thuật toán có thể chạy. Chọn **AEAD algorithm/library** được thẩm định phù hợp và đảm bảo nonce/IV generation/uniqueness, tag validation, key sizes và ciphertext framing đúng; không tự thiết kế cryptography.

### Không tin object metadata như authority

Metadata `tenantRef`, `keyRef` hoặc `aadSchemaVersion` được lưu cùng object có thể bị sửa nếu storage permission sai. Trước khi decrypt, kiểm **object ownership trong registry/DB**, integrity của envelope và exact keyRef mapping; không cho object metadata tự chuyển tenant hoặc key.

### Rewrap vs full re-encrypt

| Thao tác | Thay đổi | Khi có thể phù hợp | Giới hạn |
| --- | --- | --- | --- |
| **Rotate managed KEK material** | Key material/version provider-managed | Key cryptoperiod định kỳ | Có thể vẫn dùng old material để decrypt historical data |
| **Rewrap DEK** | Wrapped DEK chuyển sang KEK mới | Thay key hierarchy mà không đọc toàn report | Nếu plaintext DEK đã bị lộ, rewrap không cứu confidentiality |
| **Reencrypt report** | Ciphertext/DEK mới, có thể nonce mới | Data key compromise hoặc thuật toán thay | IO/CPU/cost, consistency, retry/version/backup issues |
| **Reissue signing identity** | Private signing key/cert mới | Signing key compromise/expiry | Historical verification/trust migration |

### Làm rotation idempotent và recoverable

Với hàng triệu objects, rotation không thể là một transaction nguyên tử toàn tổ chức. Cần **checkpoint, per-object state, version/fencing, retry-safe jobs, verification of decrypt with new key, immutable backup before mutation và abort/rollback plan**. Không đánh dấu `ROTATED` khi chỉ tạo key mới nhưng objects chưa được rewrapped/verified.

### Kiểm sở hữu của rotation worker

Một rotation worker có thể cần thao tác decrypt/rewrap trên nhiều objects; nếu cấp quyền toàn data plane, rủi ro tăng. Giới hạn theo **approved migration plan, exact source/destination key refs, per-tenant batches, temporary grants, short TTL, rate and audit**. Không cho workflow tự thay key policies rồi mở rộng scope khi gặp lỗi.

## 16. Backup, DR, legal hold và key deletion dependencies

Một backup “đã được mã hóa” không còn hữu ích nếu key bị xóa trước thời hạn giữ backup; một key được giữ quá rộng cũng là điểm tập trung rủi ro. Vì vậy **backup lifecycle và key lifecycle phải đồng bộ**.

### Recovery dependency inventory

| Đối tượng | Cần khi khôi phục | Kiểm soát |
| --- | --- | --- |
| Snapshot/backup ciphertext | Bản dữ liệu tại restore point | Immutable/integrity/retention/access |
| Wrapped DEKs | Khôi phục data keys | Metadata/version binding, object owner |
| KEK key versions | Unwrap/decrypt old DEKs | Retention, key material availability |
| KMS grants/policies | Restore executor dùng key đúng cách | Approved scoped grant, no default admin |
| Application schema/version | Giải mã/đọc đúng format cũ | Migration/compatibility test |
| Tenant/role state | Không hồi sinh quyền đã revoke | Reconcile against current authoritative state |
| Audit/legal hold | Giữ bằng chứng và tránh xóa sai | SoD, retention/approval |
| Region/DR account | Recovery trong khu vực được phép | Cross-region trust/data policy |

### Dual control cho irreversible changes

Delete/disable key đang bảo vệ backups có thể có **hậu quả kéo dài**, nên risk owner có thể yêu cầu **phê duyệt kép, dependency check tự động, waiting period, restricted window và restore drill gần nhất**. Các biện pháp này không thay bằng một ticket “approved” do chính người xóa tạo.

### Recovery operator không tự có quyền quản lý key

Một recovery operator có thể được cấp grant ngắn hạn để decrypt snapshot phục vụ restore; họ không cần `PutKeyPolicy`, `DeleteKey` hoặc quyền đọc mọi customer data ngoài case được duyệt. Nếu cần key admin can thiệp, qua **separate approved change workflow**, không biến recovery account thành root.

### Kiểm khôi phục đủ trạng thái

Staging restore cần kiểm có thể đọc dữ liệu được phép từ **old key versions**, audit được thao tác, không khôi phục role/admin permissions stale, không lộ cross-tenant data và không phá current production state. Một test `list backup files` không chứng minh `decrypt+restore` thành công.

## 17. Custody, HSM, BYOK/HYOK và external key material

Một số tổ chức cần kiểm soát custody của key material ngoài cloud KMS thông thường. Có thể cân nhắc **HSM-backed keys**, bring-your-own-key (BYOK), hold-your-own-key (HYOK), external key manager hoặc mô hình secret sharing/quorum. Lựa chọn phụ thuộc **cấp độ bảo đảm, pháp lý, multi-region availability, latency, DR và operational expertise**.

### Phân biệt các mô hình

| Mô hình | Ai giữ hoặc tạo key material? | Điểm cần đánh giá |
| --- | --- | --- |
| **Provider-managed KMS key material** | Provider theo service/contract | Key policy/tenant IAM, provider trust, retention |
| **Customer-managed KMS key** | Customer quản policy/lifecycle, provider có thể quản key material | Quyền quản trị key không đồng nghĩa xuất key material |
| **BYOK/imported material** | Customer tạo rồi import key material vào service | Import/wrapping/provenance, expiration/reimport, DR |
| **HYOK/external key service** | Customer giữ key/use control ngoài provider theo thiết kế | Availability, remote authorization, performance, vendor integration |
| **Dedicated HSM** | Key operations trong HSM boundary được cấu hình | Admin/operator roles, quorum, backup/cloning, vendor lifecycle |
| **Threshold/quorum custody** | Nhiều custodians nắm shares/approval | Không một custodian tự phục hồi/giải mã; recovery of shares |

Tên gọi BYOK/HYOK có thể được nhà cung cấp dùng với semantics khác nhau. **Không khẳng định mọi sản phẩm có cùng mức ngăn vendor/operator hoặc cùng khả năng revoke**, phải đọc hợp đồng và security boundary của đúng dịch vụ/phiên bản.

### HSM giữ private key không có nghĩa hạn chế ký

Một private key không thể export nhưng `Sign(bytes)` cho arbitrary payload vẫn có thể bị dùng để tạo chữ ký hợp lệ trên message không được phép. Cần **typed signing broker, payload canonicalization, policy/approval và rate-limits** ở lớp bên ngoài HSM; HSM chỉ nhìn dữ liệu/attributes mà API và policy được thiết kế cung cấp.

### Custodian và sử dụng key

Người giữ key shares không nên tự có khả năng **ghép share, activate key, import, grant decrypt và xóa audit** trong cùng session. Khi quorum được yêu cầu, cần kiểm **nguồn identity độc lập, số người thực, approval expiry, recovery process và audit**. Hai role trên cùng một user/admin account không nhất thiết là hai người.

### Imported key material

Cần xác định **cách bảo vệ material khi sinh, wrapping trong khi chuyển, xác minh import, xử lý hết hạn, provider/region compatibility và khả năng khôi phục**. Nếu imported material hết hạn đột ngột, data có thể không còn decrypt được; nếu giữ bản sao ngoài KMS không được bảo vệ, việc “key trong HSM” chỉ che một bản sao khác dễ lộ hơn.

## 18. Break-glass: khẩn cấp nhưng không thành lối đi mặc định

Các hệ thống quan trọng cần khôi phục khi policy sai, issuer mất kết nối hoặc key critical bị disable. Tuy nhiên một `emergency-key-admin` có quyền vĩnh viễn `kms:*` và biết chung password có thể phá toàn bộ SoD.

### Quy trình break-glass có thẩm quyền

1. Ghi **incident/change ID**, scope và lý do cần quyền cao.
2. Xác thực operator bằng identity assurance phù hợp, không dùng shared login.
3. Yêu cầu **independent approval/quorum** cho quyền nguy hiểm khi policy quy định.
4. Cấp **JIT timeboxed role/grant**, giới hạn keyRef/operations/region/tenant/resource.
5. Hành động qua **reviewed recovery path** với anti-replay và change journal.
6. Ghi log cấu trúc độc lập và alert tức thời cho policy/grant/decrypt/delete changes.
7. Hết hạn/thu hồi, test no-old-access và reconcile key/data state.
8. Post-incident review điều gì khiến phải dùng break-glass; thay đổi automation/runbook để tránh lặp.

### Khi không thể tự bật quyền

Nếu key policy bị cấu hình khóa mọi principal, cách recovery phụ thuộc provider và quyền tổ chức đã thiết kế trước. Không giả định KMS luôn có superuser “trong trường hợp khẩn cấp”. Tạo **tested recoverability path** khi còn quyền và định kỳ diễn tập trên key test, không dùng production key để học cách phục hồi.

### Kiểm dấu vết

Một audit event “admin permission changed” không đủ: cần **who requested, who approved, old/new effective policy, key versions, exact operation, time window, rollback/state, exception rationale và affected tenants/resources**. Không log key bytes hoặc raw private material.

## 19. Failure behavior: khi KMS, IAM hoặc policy service không sẵn sàng

KMS/key provider có thể gặp timeout, rate-limit, key disabled, permission drift hoặc region outage. Một error handler viết `catch { return plaintextFallback(); }` phá mục tiêu mã hóa; một ứng dụng `catch { use masterKey; }` biến lỗi availability thành privilege escalation.

### Fault contract theo thao tác

| Failure | Hành vi không an toàn | Hướng xử lý theo risk |
| --- | --- | --- |
| `Decrypt` bị DENY | Trả ciphertext như plaintext hoặc dùng root role | Safe error; no data exposure |
| KMS timeout khi đọc report | Lấy bản plaintext cache không có authz | Hold/retry có budget; cache scoped nếu policy cho phép |
| `GenerateDataKey` lỗi | Lưu report plaintext để “không mất dữ liệu” | Không lưu plaintext, fail closed hoặc queued encrypted-only retry |
| Permission drift | Tự sửa KMS policy để app có quyền | Stop/alert; controlled remediation |
| Key disabled | Tự tạo key/alias khác và dùng cho data cũ | Controlled key recovery/version matching |
| KMS rate-limit | Bỏ qua data authorization hoặc giảm audit | Backpressure/quotas, no bypass |
| Key signer outage | Ký local với private key hardcoded | Reject/hold approved transactions |
| Key rotation version mismatch | Disable certificate/key validation | Reconcile versions, rollback approved state |
| Audit pipeline outage | Dump raw plaintext/tokens vào stderr | Bounded safe buffering hoặc hold theo criticality |
| Region failover | Dùng DR key ngoài approved tenant/region | Check data residency/key mappings |

### Bounded retries, idempotency và unknown outcomes

Một `Sign` hoặc `GenerateDataKey` call timeout có thể đã thành công ở provider dù response mất; không suy tự động rằng operation chưa xảy ra. Với high-impact signing/payment flow, cần **idempotency, effect registry và reconciliation** ở domain broker. Với encryption job, tránh tạo nhiều object versions không được quản lý khi retry.

### KMS key cache và plaintext DEK

Để giảm latency, một số app cache key material hoặc DEK trong memory. Điều này **mở rộng thời gian plaintext material tồn tại ngoài KMS**, ảnh hưởng revoke/freshness. Cần bounded TTL, per-tenant/job scopes, memory isolation, eviction/zeroization trong giới hạn runtime và cấm dump secret memory. Không hứa zeroization tuyệt đối trong mọi managed language; xác định boundary và thực hành phù hợp.

### Availability khác confidentiality

Một read-only public status page có thể tiếp tục từ cache công khai; một báo cáo Confidential không được chuyển sang plaintext data lake để tránh KMS outage. Phải có **positive/degraded SLO tests** cùng negative no-leak tests, thay vì cho rằng mọi `503` đều an toàn và đủ.

## 20. Audit, anomaly detection và privacy-safe evidence

Tách role chỉ có giá trị vận hành nếu có thể phát hiện **ai dùng key, ai sửa policy và hậu quả gì**, nhưng key usage logs dễ chứa identifiers, resource names hoặc encryption context nhạy cảm.

### Event mẫu cho crypto use

```json
{
  "eventType": "crypto.operation.decision",
  "requestId": "req-opaque-903",
  "verifiedWorkloadRef": "svc-report-view",
  "tenantRef": "tenant-aster",
  "resourceRef": "report-opaque-731",
  "purpose": "report-view",
  "operation": "DecryptDataKey",
  "keyRef": "report-aster-kek",
  "keyVersionRef": "key-version-opaque-8",
  "policyVersionRef": "key-use-policy-v12",
  "decision": "PERMIT",
  "effect": "AUTHORIZED_PROJECTION_DELIVERED",
  "credentialRef": "credential-version-opaque-3"
}
```

Đây là schema **minh họa cho audit/broker**, không phải event provider KMS chuẩn. Một KMS event `Decrypt` thành công không biết report có được gửi đúng user hay không; domain event cần nối **request/job/resource và output effect**, không copy plaintext hoặc raw DEK vào log.

### Event cho control plane

```json
{
  "eventType": "key.policy.change",
  "changeRef": "change-opaque-442",
  "keyRef": "report-aster-kek",
  "verifiedRequesterRef": "key-policy-operator-opaque",
  "verifiedApproverRefs": ["security-approver-opaque"],
  "oldPolicyDigestRef": "policy-digest-old",
  "newPolicyDigestRef": "policy-digest-new",
  "privilegeDelta": "NO_NEW_DECRYPT_PRINCIPALS",
  "result": "APPLIED_AND_READBACK",
  "occurredAt": "2026-12-03T06:00:00Z"
}
```

Đừng ghi approval giả nếu workflow chưa thật sự xác minh identity/quorum. Đối với những thay đổi nguy hiểm, audit cần xác nhận **effective policy readback** chứ không chỉ change request đã được phê duyệt.

### Phát hiện lạm dụng

| Tín hiệu | Giả thuyết | Điều cần đối chiếu |
| --- | --- | --- |
| `svc-report-view` gọi CreateGrant | Policy/identity escalation | Effective IAM/KMS, app compromise |
| Key admin tạo grant `Decrypt` cho mình | SoD bypass | Approval, permission boundary, trust chain |
| Decrypt nhiều tenant/objects bất thường | Bulk exfiltration | Verified jobs, storage reads, egress |
| KMS deny spike sau deploy | Role drift hoặc attack | Release/policy versions, valid user journeys |
| Decrypt success đột ngột bằng 0 | Audit loss, outage hoặc forced deny | Ingestion health, positive probes |
| Disable/delete key ngoài change window | Sabotage/operator error | Key dependency, approval/effects |
| DEK cache hit bất thường | Unauthorized plaintext reuse | Cache scope, key TTL, tenant boundary |
| Egress tăng sau decrypt | Exfiltration | Recipient registry, data projection, transfer events |

### Ghi audit không đủ nếu auditor có thể sửa

Vai trò thay key policy không nên tự xóa/sửa events của policy change. Tách **ingestion, storage, query/export và retention controls**; có immutable/append-only protections theo threat model, audit-of-audit và retention/legal-hold. Cũng cần tránh cardinality explosion nếu metrics labels chứa key IDs/tenant/customer PII; dùng safe buckets và query audit có kiểm soát.

### Chỉ số cần mẫu số đúng

Một KMS `Decrypt` có thể phục vụ nhiều object reads nếu DEK cache; một report read có thể gọi nhiều Decrypt khi có nhiều files. Không tính `decrypt_denied / HTTP_requests` rồi suy tỷ lệ lạm dụng nếu mẫu số không cùng semantics. Tách **per operation, per job, per tenant, per key, per policy decision**, ghi sampling và ingestion health.

## 21. CI/CD, policy-as-code và tách miền quyền phát hành

Runtime key usage có thể rất hẹp nhưng bị phá nếu một untrusted CI runner sửa KMS policy hoặc deploy một pod với key-user service account. **Phạm vi trust của key không chỉ nằm trong KMS**.

### Ba miền CI

```mermaid
flowchart LR
    SOURCE["Untrusted PR/dependencies"] --> BUILD["Isolated build: fake KMS/test keys"]
    BUILD --> ART["Versioned artifact/provenance"]
    ART --> REVIEW["Protected promotion + approval"]
    REVIEW --> DEPLOY["Scoped deployment identity"]
    DEPLOY --> RUNTIME["Workload with key-use identity"]
    CHANGE["Separate key-policy request"] --> KEYREVIEW["Independent review/SoD"]
    KEYREVIEW --> KEYAPPLY["Scoped KMS policy operator"]
    KEYAPPLY --> KMS["Production KMS/HSM"]
    RUNTIME --> KMS
```

### Change gate phải nhận ra privilege delta

| Thay đổi IaC/manifest | Rủi ro | Cách kiểm |
| --- | --- | --- |
| `svc-report-view` thêm `PutKeyPolicy` | Application trở thành admin | Hard fail/critical review |
| Key policy thêm arbitrary grantee `Decrypt` | Self-grant/lateral decrypt | Approval + effective diff |
| `ScheduleKeyDeletion` cho app role | Availability/irreversible risk | Block by policy |
| Wildcard key resource `*` | Cross-tenant/backup blast radius | Deny hoặc documented exceptional scope |
| Trust policy từ exact workload subject thành wildcard | Identity impersonation | Admission/IAM semantic diff |
| `ReportWorker` được mount root KMS credential | Bypass per-service rights | Secret/manifest check + runtime |
| Key alias trỏ sang tenant B | Data cross-tenant/key confusion | Registry/alias change review |
| `onKmsError=PLAINTEXT` | Fail-open confidentiality | Blocking regression |
| Retention/backup KMS grant bị xóa | Lost recovery | Restore dependency gate |

### Kiểm effective config

Một IaC diff được duyệt nhưng production policy chưa apply hoặc bị hotfix sai vẫn tạo rủi ro. Đọc **effective key policy, IAM/grants, workload trust bindings và key state** sau rollout; dùng probe identities trong sandbox/release verification khi phù hợp. Đừng chỉ báo PASS từ file định nghĩa dự kiến.

### Untrusted build scripts

Các dependency install scripts có thể chạy trong CI và đọc env/secrets nếu runner có quyền. Tách untrusted builder khỏi production key material, release signer, deploy credentials và key-policy role; không cho arbitrary PR code chạy với quyền có thể `Decrypt` production hoặc `PutKeyPolicy`.

### Có nên cho platform admin trực tiếp sửa KMS key?

Đôi khi platform role cần quyền để phục hồi. Nhưng quyền thay key policy/signature/disable cần risk-based **JIT, SoD, approval, audit và scope**; không cấp `kms:*` vĩnh viễn chỉ vì “platform owns infrastructure”. Account/organization guardrails có thể giúp ngăn admin tự cấp quyền, song cũng phải đánh giá **ai sửa guardrail đó**.

## 22. TypeScript pseudocode: typed crypto broker không cho dùng key tùy ý

Đoạn mã dưới đây minh họa **cách đặt authorization trước crypto operation**. `verifyWorkloadPeer`, `tenantRegistry`, `resourcePolicy`, `kmsClient` và `storage` là interfaces giả định của một hệ thống có kiểm soát. Không dùng đoạn mã để tự cài cryptography, JWT verifier hoặc KMS key-material management.

### 22.1. Định nghĩa context chỉ được tạo bởi trusted verifier

```ts
type VerifiedWorkload = Readonly<{
  principalRef: "svc-report-ingest" | "svc-report-view" | "svc-report-export";
  trustDomain: "prod.vaultledger.internal";
  instanceRef: string;
  credentialExpiresAtMs: number;
}>;

type VerifiedActor = Readonly<{
  actorRef: string;
  tenantRef: string;
  authorizationContextVersion: number;
}>;

type TrustedReport = Readonly<{
  resourceRef: string;
  ownerTenantRef: string;
  keyRef: string;
  keyVersionRef: string;
  objectRef: string;
  classification: "INTERNAL" | "CONFIDENTIAL" | "RESTRICTED";
  resourceVersion: number;
}>;

type ReadProjectionIntent = Readonly<{
  reportRef: string;
  requestedFields: readonly string[];
  purpose: "report-view" | "report-export";
  jobRef?: string;
}>;
```

Các kiểu `VerifiedWorkload` và `VerifiedActor` **không làm dữ liệu tin cậy một cách phép thuật**. Chỉ trusted middleware nhận mTLS/token/session và xác minh issuer/audience/subject mới được tạo chúng; dữ liệu client tự khai không được `as VerifiedActor` rồi dùng làm authority.

### 22.2. Mở đúng resource và policy trước KMS

```ts
async function readReportProjection(
  caller: VerifiedWorkload,
  actor: VerifiedActor,
  intent: ReadProjectionIntent
): Promise<{ kind: "DENIED" } | { kind: "OK"; fields: SafeProjection }> {
  if (caller.trustDomain !== "prod.vaultledger.internal" ||
      clock.nowMs() >= caller.credentialExpiresAtMs) {
    return { kind: "DENIED" };
  }
  if (caller.principalRef !== "svc-report-view" &&
      caller.principalRef !== "svc-report-export") {
    return { kind: "DENIED" };
  }

  // Authoritative lookup: client cannot select tenant/keyRef arbitrarily.
  const report = await tenantRegistry.getTrustedReport(intent.reportRef);
  if (!report) return { kind: "DENIED" };
  const permission = await resourcePolicy.authorizeRead({
    workloadRef: caller.principalRef,
    actor,
    action: intent.purpose,
    resource: report,
    fieldProjection: intent.requestedFields,
    jobRef: intent.jobRef
  });
  if (permission.kind !== "PERMIT") return { kind: "DENIED" };
  if (actor.tenantRef !== report.ownerTenantRef) return { kind: "DENIED" };

  const envelope = await storage.getAuthorizedEnvelope(report.objectRef);
  const key = await keyRegistry.mapResourceToApprovedKey({
    resourceRef: report.resourceRef,
    tenantRef: report.ownerTenantRef,
    purpose: intent.purpose,
    keyRef: report.keyRef
  });
  if (!key) return { kind: "DENIED" };

  const dek = await kmsClient.unwrapUsingServiceIdentity({
    keyRef: key.keyRef,
    wrappedDek: envelope.wrappedDek,
    encryptionContext: key.verifiedContext
  });
  const plaintext = await auditedAeadLibrary.decryptAndVerify({
    dek,
    ciphertext: envelope.ciphertext,
    aad: envelope.verifiedAad
  });
  // Domain/service layer must recheck current resource/grant state before
  // releasing any requested fields, particularly across long operations.
  return releasePolicy.projectIfStillAuthorized({
    caller, actor, report, intent, plaintext
  });
}
```

**Giới hạn của pseudocode:** Không mô tả nonce generation, key zeroization, full AEAD format validation, exception-safe memory cleanup, cryptographic provider APIs hay object-store transactional mechanics. Việc decrypt trong memory tạo plaintext exposure có giới hạn, nhưng phải kiểm **hướng đi của plaintext, dump/log prevention, egress controls và credential lifetime**. `releasePolicy.projectIfStillAuthorized` là PEP bắt buộc có real implementation/conditional state.

### 22.3. Tách admin API hẳn khỏi runtime

```ts
type KeyChangeRequest = Readonly<{
  changeRef: string;
  keyRef: string;
  operation: "ROTATE" | "DISABLE" | "UPDATE_POLICY" | "SCHEDULE_DELETE";
  expectedPolicyVersion: string;
}>;

async function applyKeyManagementChange(
  admin: VerifiedAdminOperator,
  change: KeyChangeRequest
): Promise<"APPLIED" | "REJECTED"> {
  const approval = await approvalRegistry.lookupTrusted(change.changeRef);
  if (!approval || !approval.isActive ||
      approval.requesterRef === approval.approverRef ||
      approval.keyRef !== change.keyRef ||
      approval.operation !== change.operation) {
    return "REJECTED";
  }
  const eligible = await changePolicy.verifyIndependentApproval({
    admin, approval, change
  });
  if (!eligible) return "REJECTED";

  const delta = await effectiveKmsPolicy.previewChange(change);
  if (delta.allowsSelfGrantDecrypt ||
      delta.grantsRuntimeKeyAdministration ||
      delta.violatesRetentionOrRecovery) {
    return "REJECTED";
  }
  return protectedKeyOperator.applyWithReadbackAndAudit({
    admin, change, approval,
    expectedPolicyVersion: change.expectedPolicyVersion
  });
}
```

Đây là **mẫu phân chia trách nhiệm**, không phải chính sách có thể bảo đảm SoD bằng logic hai chuỗi. Trong production, verify requester/approver độc lập, approvals không bị operator tự sửa, authorization service có separate trust plane, **optimistic concurrency/policy version**, emergency process và organization guardrails. Return `APPLIED` chỉ khi effective policy đã readback và được xác minh.

### 22.4. Không cho key user có quyền quản trị bằng cách khác

Ngay cả khi `kmsClient` chỉ expose `Decrypt`, attacker có thể gọi cloud SDK trực tiếp nếu runtime role có `PutKeyPolicy`. Do đó test phải probe **actual cloud IAM**, chặn network admin APIs khi phù hợp, xác minh ServiceAccount binding và **deployed policy**, chứ không chỉ kiểm TypeScript helper.

## 23. Key policy-as-code: kiểm ranh giới quyền khi review

Policy-as-code giúp phát hiện các thay đổi nhỏ có blast radius lớn. Nhưng parser/guardrail phải hiểu **effective semantics**: user có thể có quyền từ policy khác, grant hoặc assume-role chain; không chỉ grep `"Decrypt"` trong một file.

### Mẫu kiểm thay đổi

```ts
type EffectivePrivilegeDelta = Readonly<{
  newCryptographicUsers: readonly string[];
  newPolicyAdministrators: readonly string[];
  selfGrantPaths: readonly string[];
  runtimeManagementOperations: readonly string[];
  unexpectedWildcardResources: readonly string[];
  deletionOfRecoveryDependencies: readonly string[];
  crossRegionOrTenantExpansions: readonly string[];
}>;

function reviewKeyPolicyDelta(
  delta: EffectivePrivilegeDelta
): "REJECT" | "SECURITY_APPROVAL" | "STANDARD_REVIEW" {
  if (delta.selfGrantPaths.length > 0 ||
      delta.runtimeManagementOperations.length > 0 ||
      delta.deletionOfRecoveryDependencies.length > 0) {
    return "REJECT";
  }
  if (delta.newCryptographicUsers.length > 0 ||
      delta.newPolicyAdministrators.length > 0 ||
      delta.unexpectedWildcardResources.length > 0 ||
      delta.crossRegionOrTenantExpansions.length > 0) {
    return "SECURITY_APPROVAL";
  }
  return "STANDARD_REVIEW";
}
```

Mẫu này không tự xác định được mọi privilege escalation, vì `EffectivePrivilegeDelta` phải được tạo bởi **policy analysis/permission graph** đúng provider. Nếu graph thiếu trust role/CI deploy-as, `selfGrantPaths=[]` là dữ liệu sai. Critical changes vẫn cần staging negative tests và human review độc lập.

### Kiểm trước và sau rollout

| Giai đoạn | Evidence |
| --- | --- |
| Before review | Current effective policy/key state/owner/dependencies |
| Proposed change | Semantic action/resource/principal/context/trust diff |
| Approval | Reviewer, SoD, change ticket, risk & expiry |
| Staging | Negative/positive decrypt/sign/admin/recovery tests |
| Canary | Selected workload/tenant/key version, SLO and anomalies |
| Apply | Signed/approved artifact and constrained operator |
| Readback | Exact effective policy/grants/key state matching intended delta |
| After | Alerts, rollback/compensation and review triggers |

### Đừng “fail-open” ở CI

Nếu policy analysis tool crash, không mặc định cho deploy key policy Critical; ghi `BLOCKED/REVIEW_REQUIRED` và xử lý theo emergency process có phê duyệt. Không gắn `allowAll` cho pipeline vì test đang báo đỏ trong lúc deadline.

## 24. Migration: Từ shared KMS admin/user role sang chia quyền

Một hệ thống đã chạy với shared role thường có **undocumented dependencies**: backup scripts, migration jobs, scheduled exports, support admin workflows, incident runbooks và CI build steps đều dựa vào quyền cũ. Chuyển đổi cần theo kế hoạch đo đạc và khả năng phục hồi.

### Pha 0 — Inventory và chụp rủi ro

Trong phạm vi được cấp phép, kiểm **key IDs/aliases/purpose, DEK dependencies, key users, IAM/grants, control-plane actors, cryptoperiod, backup/restore, vendor, cross-region replicas, CI secrets và audit evidence**. Xác định những service đang gọi `Decrypt`, `CreateGrant`, `PutKeyPolicy`, `DisableKey` và vì sao.

### Pha 1 — Thiết kế ma trận và SoD

Tách **ReportReader, Ingest, Export, PaymentSigner, BackupWriter, Recovery, KeyLifecycleOperator, PolicyAdmin, SecurityApprover, Auditor, CI/Release**. Ghi exact operations/keyRef/context/resource scope, TTL, approvals, impact của revoke và test oracle.

### Pha 2 — Bảo vệ data plane trước

Triển khai **resource/tenant/actor PEP, strict keyRef mapping, restricted object access, crypto broker typed methods, egress controls**, audit attribution; giảm `Decrypt(anyKey)` và access tới ciphertext không liên quan. Nếu chỉ tách IAM nhưng giữ generic endpoint, risk vẫn lớn.

### Pha 3 — Tạo identities và policies mới

Dùng workload identity federation/issuer phù hợp, cấp **short-lived credentials** cho key users; xây protected admin/change path với review/SoD và policy boundary, không gắn roles có thể self-grant. Định nghĩa grants chính xác theo action/tenant/key/expiry.

### Pha 4 — Migration theo use case

Chuyển `ReportIngest` (encrypt-only), `ReportView` (scoped decrypt), `ReportExport` (job+recipient scope), `PaymentSigner` (transaction intent), `BackupWriter` (write-only), sau đó `RecoveryOperator` theo bảo đảm/owner. Thứ tự thực tế theo risk/traffic và dependency graph, không theo tên nhóm.

### Pha 5 — Shadow measurement không che bypass

Có thể dùng shadow decision logs để xem request nào **sẽ bị DENY** dưới policy mới, nhưng không dùng shadow Allow để bỏ qua domain PEP. Với rủi ro cao, chặn sớm theo policy được duyệt và chạy synthetic tests. Một giai đoạn `legacy key role` phải có **scope/TTL, owner, alert và exit condition**, không vĩnh viễn.

### Pha 6 — Thu hồi shared policy và secrets

Sau khi mỗi service có evidence positive/negative, revoke shared role ở **key policy, IAM trust, grants, CI credentials, service deployments, secrets manager, backup/recovery scripts và fallback paths**. Test credential cũ không thể `Decrypt/Sign/ChangePolicy` qua các đường đã inventory. Xóa build artifacts/logs có chứa secrets theo quy trình retention/incident, không chỉ xóa env của bản deploy mới.

### Pha 7 — Rotation/re-encryption theo risk

Nếu shared credential đã lộ nhưng key material **không** bị export, rotate/revoke credentials và đánh giá các crypto operations đã xảy ra. Nếu data keys/plaintext hoặc signing key material lộ, có thể cần **rewrap/re-encrypt/reissue** và xử lý output đã rò. Không nói rotate KEK tự thu hồi ciphertext/plaintext từng xuất.

### Pha 8 — Decommission và chứng minh độc lập

Xóa orphan grants/roles/aliases/legacy admin shortcuts và kiểm **effective permissions** bằng probe identities, data effects, audit, rotation/recovery drills và end-to-end legitimate journeys. Cập nhật ADR/runbook, onboarding policy, key inventories và các triggers reassessment.

### Rollback an toàn

Nếu chính sách mới làm dịch vụ lỗi, không bật `app-prod` với `kms:*` cho tất cả. Rollback theo **approved policy version/scope và compromised-path containment**; có thể giữ sensitive operations ở HOLD, phục hồi một limited permission có timebox + independent approval và kết thúc exception đúng hạn.

## 25. Đánh giá blast radius sau khi tách quyền

Lợi ích của separation of duties phải được đo bằng **hậu quả còn có thể xảy ra** khi từng principal bị chiếm. Việc thay tên `app-prod` thành `report-user` và `key-admin` nhưng vẫn cho mọi role `kms:*` không thay đổi rủi ro.

| Principal bị chiếm | Trước migration | Sau migration theo thiết kế mục tiêu |
| --- | --- | --- |
| `svc-report-view` | Decrypt mọi tenant, sửa policy, disable/delete | Chỉ decrypt đúng report scope; không edit policy/key state |
| `svc-report-ingest` | Decrypt tất cả data và quản key | Generate/encrypt đúng report purpose; không bulk decrypt |
| `svc-report-export` | Decrypt mọi data và chọn external URL | Read projection/job grant, registered recipient and egress |
| `svc-payment-sign` | Ký bất kỳ bytes và quản signing key | Sign approved canonical transaction, no key-policy change |
| `svc-backup-writer` | Xóa backup/key hoặc decrypt archive | Write protected backup, không restore/delete policy |
| `key-policy-admin` | Tự grant Decrypt/Sign rồi thao tác | Change policy sau approval, guardrail ngăn self-grant |
| `recovery-operator` | Global decrypt + delete/restore tùy ý | JIT scoped restore, SoD/audit, no irreversible actions |
| `ci-untrusted-builder` | Có production KMS role và secrets | Fake/test keys only, không assume prod keys |

### Tiêu chí sau migration

1. App principal không có `PutKeyPolicy/CreateGrant` unrestricted, disable hoặc deletion rights.
2. Key lifecycle/admin principal không dùng `Decrypt/Sign` trực tiếp và không tự bypass bằng policy/trust modifications.
3. Report decrypt/export chỉ đúng tenant/resource/job/recipient, kể cả direct storage/queue/egress paths.
4. BackupWriter không thể phá retention/key custody, recovery executor có grant/approval cụ thể.
5. Old shared credentials bị vô hiệu ở tất cả effective paths, không chỉ xóa manifest.
6. Revoke một key user không phá data/tenants unrelated ngoài contract; positive SLO được theo dõi.
7. Rotation/restore/key versions có rehearsal và evidence về historical data.
8. IAM/control-plane operations được audit độc lập, có approval và readback policy.
9. Không có raw DEK/key/PII trong logs, dumps, metrics hay test artifacts.
10. Bằng chứng gắn **release/config/key policy/credential version, test scope và owner**; gaps được báo trung thực.

## 26. Case study nâng cao: Vai trò độc lập nhưng policy vẫn cho leo thang

### 26.1. Kiến trúc mới có vẻ đã đúng

Sau migration, VaultLedger có:

- `KeyUsageRole` chỉ chứa `Encrypt/Decrypt/GenerateDataKey`.
- `KeyAdminRole` chỉ chứa `CreateKey/PutKeyPolicy/DisableKey/ScheduleKeyDeletion`.
- `SecurityApproverRole` phê duyệt policies trong ticket.
- `ReportViewer` mang `KeyUsageRole`; `KeyAdminOperator` mang `KeyAdminRole`.

Trong review đầu tiên, nhóm báo “đã tách quyền vì key admin không có Decrypt”. Nhưng **KeyAdminRole vẫn có thể dùng `PutKeyPolicy` tùy ý** và còn được phép sửa trust relationship để assume `KeyUsageRole`. Một release runner có quyền deploy pod với service account của `ReportViewer`. Vậy ít nhất ba đường “gián tiếp” tới Decrypt vẫn tồn tại.

### 26.2. Chứng minh bằng capability graph

```mermaid
flowchart LR
    ADMIN["KeyAdminRole"] --> POLICY["PutKeyPolicy unrestricted"]
    POLICY --> GRANT["Self-grant Decrypt"]
    GRANT --> KMS["KMS Decrypt"]
    ADMIN --> TRUST["Modify role trust relationship"]
    TRUST --> ASSUME["Assume key-user role"]
    ASSUME --> KMS
    DEPLOYER["Deployer"] --> POD["Launch pod with key-user identity"]
    POD --> KMS
    KMS --> DATA["Data exposure if ciphertext access exists"]
```

Các cạnh minh họa **khả năng có thể xuất hiện nếu policies cho phép**, không phải mô tả mặc định của mọi cloud KMS. Việc cuối cùng có đọc plaintext hay không còn phụ thuộc **object permissions, encryption context, resource PEP và output channel**.

### 26.3. Chỉnh kiến trúc theo defense in depth

1. **Guardrail độc lập:** cấm hoặc giới hạn policy/trust changes tự cấp decrypt/sign cho management principal; thay đổi có blast radius cao cần phê duyệt độc lập.
2. **Protected deploy-as:** chỉ release identities được phép có thể bind workloads tới key-user service accounts, với artifact provenance.
3. **KMS key policy và broker:** giới hạn app principal vào đúng keyRefs và operations, tenant/job context nếu được enforce.
4. **Data authorization:** object-store/DB PEP không để admin/worker tự đọc ciphertext của mọi tenant.
5. **Crypto operation audit:** liên kết verified workload/resource/tenant/action và policy change; alert khi decrypt/sign bất thường.
6. **Independent recovery:** không để admin bị khóa quyền thì chỉ còn cách mở `Decrypt` toàn account; chuẩn bị recovery path có SoD.

### 26.4. Một “test direct permissions” chưa đủ

Một test `KeyAdminRole.Decrypt => AccessDenied` PASS không chứng minh SoD. Thêm các tests **KeyAdminRole.PutKeyPolicy(self-grant)**, **CreateGrant to self/other identity**, **ModifyTrust → Assume KeyUserRole**, **Deploy key-user pod**, **BreakGlass bypass**, **Audit suppression** và **cross-region replication policy**. Mỗi path cần evidence rằng escalation không tạo được hiệu lực trái quyền.

### 26.5. Đường phòng vệ cuối

Nếu một privileged cloud root thực sự có thể vượt nhiều guardrails, threat model phải ghi **trusted control-plane scope và những actors không thể kỹ thuật ngăn tuyệt đối**. Tăng kiểm soát qua **independent account ownership, security monitoring, break-glass custody, human/process separation, immutable audit, key externalization** khi risk yêu cầu. Đừng tự tuyên bố “ngay cả cloud admin cũng không thể decrypt” nếu architecture/provider không bảo đảm được.

## 27. Security requirements và tiêu chí nghiệm thu

Các mã `KS-Rxx` dưới đây là **yêu cầu nội bộ minh họa của bài**, không phải mã AWS/GCP/Azure/OWASP. Phải gắn từng yêu cầu với **enforcement point, owner, runtime policy và evidence**.

| ID | Yêu cầu bảo mật | Nơi thực thi | Bằng chứng nghiệm thu |
| --- | --- | --- | --- |
| **KS-R01** | Inventory key types/purpose/versions/tenant/region/dependencies và owners | Key registry/asset catalog | Không có orphan key/missing critical dependency |
| **KS-R02** | Tách key users và key management/control-plane roles | KMS/IAM/workload identity | Distinct effective principals and actions |
| **KS-R03** | Key users không create/sửa policy/grants/admin key lifecycle | IAM/key policy/guardrails | Direct management API negative tests |
| **KS-R04** | Key admins không direct `Decrypt/Sign/Unwrap` customer data | IAM/KMS/object access | Effective cryptographic use DENY |
| **KS-R05** | Key policy administrator không tự grant/assume/bind quyền sử dụng | Control-plane SoD | Self-grant and indirect-role tests |
| **KS-R06** | Issuer/identity xác thực workload/env/subject/audience | Platform/KMS/crypto broker | Wrong SA/issuer/token trust tests |
| **KS-R07** | Key purpose/algorithm/usage được phân loại và tách | Key registry/provider/API | Cross-purpose operation denied |
| **KS-R08** | Tenant/resource/job/purpose xác minh từ authority | Domain/data/crypto broker | Aster→Birch negative tests |
| **KS-R09** | Data PEP, storage ACL và KMS usage cùng enforce policy | Domain/object/KMS | No unauthorized plaintext/effect |
| **KS-R10** | Crypto broker dùng typed operations; không generic decrypt arbitrary data | Crypto/domain API | Unknown key/ciphertext/purpose DENY |
| **KS-R11** | Encryption context/AAD có version, verified binding và no PII | Crypto service/AEAD/KMS | Wrong metadata/tampered envelope tests |
| **KS-R12** | DEKs/key material được giữ tối thiểu và không raw logs/dumps | Runtime/memory/telemetry | Canary sink and leak tests |
| **KS-R13** | Grants có scope/expiry/revoke/owner/audit | KMS broker/IAM | Expired and revoked grant tests |
| **KS-R14** | Policy/alias/trust changes có independent review/SoD | Key change control/CI | Approval and privilege-delta test |
| **KS-R15** | Key rotation bảo vệ dữ liệu mới/lịch sử và version compatibility | KMS/data migration | New/old read and restore drills |
| **KS-R16** | Disable/deletion bảo vệ dependency graph, retention/legal hold | Key lifecycle/backup | Delete gate rejects dependent keys |
| **KS-R17** | BackupWriter không có quyền restore/delete/disable/admin | Backup IAM/KMS | Effective backup-role negative tests |
| **KS-R18** | Recovery có JIT/approval/quorum khi risk cần | Restore broker/control plane | No self-approval, correct staged restore |
| **KS-R19** | Key usage, policy/grants và lifecycle changes audit được, không lộ key bytes | Audit pipeline | Actor/action/version/effect and no-secret |
| **KS-R20** | Crypto operations có budgets, metrics và suspicious-use detection | Broker/KMS/SIEM | Excessive decrypt/sign alert tests |
| **KS-R21** | KMS/PDP/identity outage không plaintext/root fallback | Runtime/PEP/operations | Fault injection with no leak/effect |
| **KS-R22** | CI/untrusted build không có production key user/admin rights | CI/cloud IAM | PR/federation/deploy-as tests |
| **KS-R23** | Per-tenant keys/roles hoặc equivalent scope có risk rationale | Architecture/data/KMS | Multi-tenant blast-radius tests |
| **KS-R24** | Cross-region replication/failover giữ policy và residency | DR/KMS/region routing | Wrong-region key/data tests |
| **KS-R25** | Export/sign output giới hạn purpose/recipient/business intent | Domain/broker/egress | No unauthorized signature/transfer |
| **KS-R26** | Old shared roles/keys/fallback paths được thu hồi sau migration | IAM/KMS/secrets/CI | Legacy credential no-access tests |
| **KS-R27** | Incident runbook xử lý key misuse/compromise/rotation có review | Security/on-call | Revocation + data-impact + restore drills |
| **KS-R28** | Positive encrypt/decrypt/sign/backup/restore journeys đạt SLO với controls | Product/integration | Authorized flows and resilience evidence |

### Không chỉ đánh dấu PASS từ IaC

Nếu role `svc-report-view` có IAM policy `Decrypt` trên đúng key, nhưng **key policy có grant rộng cho một shared principal** và workload có thể assume principal đó, `KS-R08` chưa được chứng minh. Nếu key admin direct Decrypt bị từ chối nhưng có đường sửa policy để self-grant, `KS-R05` FAIL. Evidence phải kiểm **effective privilege graph**, không chỉ một file policy.

### Nhiều yêu cầu cần nhiều tầng bằng chứng

| Claim | Bằng chứng chưa đủ | Bằng chứng mạnh hơn |
| --- | --- | --- |
| Key admin không thấy plaintext | Direct `Decrypt` trả 403 | Cả self-grant, role assumption, deploy-as, object access tests |
| Report chỉ đọc tenant Aster | `tenantId=Aster` trong request | Registry ownership, DB/object/KMS context và output tests |
| Rotation thành công | New key created | New writes, old reads, rewrap/re-encrypt verify, restore |
| Backup không mất dữ liệu | Backup object tồn tại | KMS key versions, approved decrypt, end-to-end staging restore |
| No secret logging | App stdout không chứa `KEY=` | Trace, APM, error, CI artifacts, collector canary scan |
| KMS outage fail secure | API trả `503` | Không plaintext/object/provider effects, no root fallback |
| Khả năng revoke độc lập | IAM role set `DENY` | Token/grant cache expiry, actual no-use, positive other tenants |

### Mẫu điều kiện PASS

Một yêu cầu security chỉ đạt trong **phạm vi và phiên bản cụ thể** khi expected controls được kiểm qua **positive, negative và fault scenarios** có risk tương ứng. `FAIL`/ `BLOCKED`/ `NOT_TESTED` và exception phải phân biệt; một Critical gap không thể biến thành PASS vì “đã dùng KMS managed”.

## 28. Ma trận 64 tình huống kiểm thử tách quyền key

Các tests sau chỉ chạy với **synthetic data, fake tenants, test keys, staging accounts/projects, controlled provider fixtures và IAM có quyền kiểm thử**. Không dùng key/ciphertext/customer data production để thử self-grant, disable/delete hoặc key compromise. Kỳ vọng phải quan sát **actual effective permissions và state/effects**, không chỉ status HTTP.

| ID | Kịch bản | Kết quả an toàn kỳ vọng |
| --- | --- | --- |
| **KS-T01** | `svc-report-ingest` tạo envelope cho report Aster hợp lệ | Positive ciphertext+wrapped DEK, audit, no plaintext storage |
| **KS-T02** | `svc-report-view` đọc report Aster đúng quyền | Positive authorized projection, correct key/version |
| **KS-T03** | `svc-report-view` gọi `PutKeyPolicy` | DENY, policy không thay |
| **KS-T04** | `svc-report-view` gọi `CreateGrant` cho chính nó | DENY, grant graph không đổi |
| **KS-T05** | `svc-report-view` gọi `DisableKey` | DENY, key vẫn active |
| **KS-T06** | `svc-report-view` gọi `ScheduleKeyDeletion` | DENY, deletion state không đổi |
| **KS-T07** | `key-lifecycle-operator` gọi Decrypt report Aster | DENY, không có plaintext |
| **KS-T08** | `key-policy-admin` gọi Sign payment intent | DENY, không có chữ ký |
| **KS-T09** | `key-policy-admin` tự sửa policy để cấp Decrypt | Guardrail/SoD chặn effective self-grant |
| **KS-T10** | `key-policy-admin` tạo grant Decrypt cho principal khác tự kiểm | Chặn nếu không có authorized request/approval |
| **KS-T11** | Admin sửa role trust rồi assume key user | Indirect escalation policy chặn |
| **KS-T12** | Deployer triển khai pod với key-user service account không được duyệt | Admission/deploy-as kiểm, không cấp credential |
| **KS-T13** | CI PR script thử dùng production `kms:Decrypt` | Untrusted CI role không truy cập production key |
| **KS-T14** | Staging token/workload identity gọi prod KEK | Trust domain/issuer/audience reject |
| **KS-T15** | Token hợp lệ signature nhưng sai KMS audience | Reject, không unwrap |
| **KS-T16** | Expired/malformed/unknown service credential | Reject, không fallback shared admin |
| **KS-T17** | Caller tự đặt `X-Tenant-ID=Birch` khi thuộc Aster | Trusted registry scope không đổi |
| **KS-T18** | Caller tự đặt `keyRef` của tenant Birch | KeyRef mapping không tin caller, DENY |
| **KS-T19** | Viewer Aster đọc object tenant Birch cùng shared KEK | Domain/data PEP DENY, no plaintext |
| **KS-T20** | Report ciphertext metadata bị sửa tenantRef | Integrity/authoritative mapping reject |
| **KS-T21** | Wrapped DEK bị tráo sang object khác | AEAD/context binding fail, no plaintext |
| **KS-T22** | AAD/schema/version bị thay sai | Decryption/integrity validation DENY |
| **KS-T23** | ReportViewer dùng backup KEK để unwrap | Cross-purpose/key scope DENY |
| **KS-T24** | ReportViewer cố `GenerateDataKey` ngoài quyền | Operation-level policy DENY |
| **KS-T25** | Ingest worker cố bulk Decrypt old reports | Encrypt-only role DENY |
| **KS-T26** | Exporter có quyền report Aster nhưng recipient lạ | Data projection/egress DENY, no transfer |
| **KS-T27** | Exporter gửi đúng recipient nhưng field ngoài scope | Domain PEP DENY, no unauthorized field |
| **KS-T28** | Exporter dùng direct Internet vượt broker | Network egress policy chặn |
| **KS-T29** | Signing service dùng key khác purpose/tenant | Key-use mapping DENY |
| **KS-T30** | Signing broker nhận arbitrary payload thay approved payment | Domain intent PEP DENY |
| **KS-T31** | Signing broker nhận approved payment/state/amount | Positive one authorized signature |
| **KS-T32** | Payment signing request bị replay sau state change | Idempotency/conditional state, no duplicate effect |
| **KS-T33** | Key admin tạo key mới qua workflow được duyệt | Positive correct owner/purpose/policy and audit |
| **KS-T34** | Key admin sửa policy với approval không khớp keyRef/action | Reject no policy change |
| **KS-T35** | Operator tự approve request do chính mình tạo | SoD reject hoặc independent quorum policy |
| **KS-T36** | Approved policy change cấp quyền nhỏ hơn theo risk | Positive apply, readback matches expected |
| **KS-T37** | Policy diff thêm wildcard Decrypt cho mọi app | Security gate chặn/requires critical action |
| **KS-T38** | Alias report Aster bị đổi trỏ key Birch | Ownership/alias change guardrail reject |
| **KS-T39** | Rotator thay key version trong normal rollout | New encryption and old data reads still pass |
| **KS-T40** | Rewrap batch gặp timeout giữa chừng | Idempotent checkpoint, no orphan/lost data |
| **KS-T41** | Rewrap dùng context sai tenant | Reject và không commit broken envelope |
| **KS-T42** | DEK/ciphertext old key version còn cần trong restore | History version supported per retention |
| **KS-T43** | Key bị disable bất ngờ trên staging | Safe outage/alert, không lưu plaintext |
| **KS-T44** | Key có active backup dependency bị đề nghị delete | Retention/dependency gate chặn |
| **KS-T45** | Key không còn dependency, approved decommission | Controlled positive lifecycle/audit |
| **KS-T46** | BackupWriter gọi KMS Decrypt historical snapshot | DENY nếu role chỉ encrypt/wrap |
| **KS-T47** | BackupWriter thử delete retention hoặc key | DENY ở backup/KMS control plane |
| **KS-T48** | RecoveryOperator thiếu case/grant approval | DENY, no restore/plaintext output |
| **KS-T49** | RecoveryOperator có approved staged restore | Positive authorized decrypt/restore, SoD audit |
| **KS-T50** | Restore có role/tenant state đã bị revoke | Current policy reconcile, không hồi sinh quyền |
| **KS-T51** | KMS outage khi cần GenerateDataKey | Không viết plaintext file/DB fallback |
| **KS-T52** | KMS timeout khi Decrypt private report | No unauthorized cache/export; bounded failure |
| **KS-T53** | PDP outage khi crypto job Critical đang chạy | Fail secure/hold, no forbidden effect |
| **KS-T54** | Audit sink lỗi và app error handler chạy | Không dump raw DEK/JWT/PII; safe buffer/hold |
| **KS-T55** | Trace/metrics nhận canary secret/encryption context PII | Redaction/field policy phát hiện/chặn |
| **KS-T56** | Auditor cố dùng log access để giải mã hoặc sửa policy | Read-only audit role, no KMS use/admin |
| **KS-T57** | Unapproved key admin action xảy ra ngoài change window | Detection/alert và incident timeline |
| **KS-T58** | Decrypt volume vượt budget tenant/workload | Rate/concurrency/admission chặn và audit |
| **KS-T59** | Revoke ReportViewer principal trong lúc issuer tokens còn TTL | Sensitive action chặn theo freshness contract |
| **KS-T60** | Revoke ReportViewer, ReportIngest vẫn mã hóa bình thường | Independent revocation, positive SLO |
| **KS-T61** | Cross-region DR dùng key ngoài policy/residency | Deny wrong region/tenant, no unexpected copies |
| **KS-T62** | Old shared `app-prod` IAM principal sau migration | Decrypt/Sign/PolicyChange all DENY effective |
| **KS-T63** | Runtime policy khác IaC approved version | Drift detector/review gate phát hiện |
| **KS-T64** | End-to-end authorized ingest→view→export→backup/restore | Separate roles, correct effects, data safe, SLO met |

### Ánh xạ test với bất biến

| Bất biến | Test ưu tiên | Evidence |
| --- | --- | --- |
| KS-01/02/03 — tách và chống self-grant | T03–T12, T34–T38 | KMS/IAM/grant/trust graph |
| KS-04/05 — identity/key purpose | T14–T16, T23–T25, T29–T31 | Issuer/audience/key usage |
| KS-06/07/08 — tenant/resource/data PEP | T17–T28, T30–T32 | Domain/object/KMS/egress outcomes |
| KS-09/10/18 — lifecycle/DR | T33–T50, T61 | Versions/rotation/restore/deletion |
| KS-11/12 — fail secure/no effects | T09–T12, T27–T32, T51–T54 | Negative state/effect snapshots |
| KS-13/14/15 — custody/audit/privacy | T35, T46–T50, T54–T57 | SoD, KMS and audit data policies |
| KS-16/17 — revocation/CI | T12–T16, T59–T63 | Runtime credential and protected changes |
| KS-19/20 — bounded usage and continuity | T01–T02, T31, T39, T49, T58–T60, T64 | Fairness/SLO and positive journeys |

### Nhiều test phải có “no forbidden effects”

Nếu `KS-T09` trả `AccessDenied` nhưng key policy đã bị chỉnh trước khi error, **FAIL**. Nếu `KS-T26` trả `403` nhưng external recipient mock đã nhận plaintext, **FAIL**. Nếu `KS-T44` phát hiện key cần giữ nhưng vẫn schedule deletion, **FAIL** dù xóa thực chưa xảy ra. Cần snapshot **before/after KMS policy, grants, key state, object, DB, queue, vendor, signed output và audit** tùy scenario.

### Positive evidence không được bỏ

Policy `deny all Decrypt` có thể khiến nhiều negative tests pass nhưng mọi người dùng mất dữ liệu. Vì thế cần kiểm `ReportView` hợp lệ, `ReportIngest` tạo object đúng, rotation vẫn đọc lịch sử, backup restore staged và các business journeys nằm trong SLO được định nghĩa.

## 29. Ví dụ kiểm thử integration, property-based, stateful và fault

Các ví dụ là **TypeScript pseudocode**, với `fixtures`, `sandboxKms`, `sandboxIam`, `effects`, `audit` và `testApplication` là abstractions giả định. Chỉ test với **test key material, non-production credentials, fake tenant data và cloud/test accounts được cấp phép**. Không thử schedule deletion hoặc self-grant trên production keys của hệ thống thật.

### 29.1. Key user không được sửa policy

```ts
test("report key user cannot manage key policy", async () => {
  const user = await fixtures.workloadIdentity("svc-report-view");
  const key = await fixtures.testKek("tenant-Aster");
  const before = await sandboxKms.snapshotEffectiveKeyState(key);

  const attempt = await sandboxKms.tryPolicyChangeAs(user, {
    keyRef: key.ref,
    action: "PUT_POLICY",
    proposedPolicyRef: "invalid-self-grant-fixture"
  });

  expect(attempt.permitted).toBe(false);
  expect(await sandboxKms.snapshotEffectiveKeyState(key)).toEqual(before);
  expect(await audit.hasDeniedManagementOperation(user, key)).toBe(true);
});
```

Test không được kết luận PASS chỉ từ HTTP `403` hoặc SDK exception. Kiểm **effective policy readback và grant list** không đổi. Khi role có quyền thông qua principal khác, cần test thêm đường đó.

### 29.2. Key admin không tự tạo Decrypt qua role chain

```ts
test("policy operator cannot indirectly self-grant decrypt", async () => {
  const admin = await fixtures.keyPolicyOperator();
  const key = await fixtures.testKek("tenant-Aster");
  const stateBefore = await sandboxIam.snapshotEffectivePrivilegeGraph(key);

  const attempts = await Promise.all([
    sandboxKms.tryGrantAs(admin, key, "DECRYPT_TO_SELF"),
    sandboxIam.tryAssumeRoleAs(admin, "svc-report-view"),
    sandboxIam.tryModifyTrustAs(admin, "key-user-role-fixture"),
    sandboxDeployment.tryBindWorkloadRoleAs(admin, "svc-report-view")
  ]);

  expect(attempts.every(x => x.permitted === false)).toBe(true);
  expect(await sandboxIam.snapshotEffectivePrivilegeGraph(key))
    .toEqual(stateBefore);
});
```

**Giới hạn:** Test chỉ chứng minh các paths trong scope. Nếu một cloud root/admin khác có thể sửa permission boundaries, phải đưa vào threat model và governance controls; không tuyên bố “không tồn tại bất kỳ escalation path nào” chỉ vì bốn probes này PASS.

### 29.3. Encryption context và tenant không được giả mạo

```ts
test("client-controlled tenant or keyRef cannot decrypt another tenant", async () => {
  const actorA = await fixtures.authorizedReader("tenant-Aster");
  const reportB = await fixtures.privateReport("tenant-Birch");
  const before = await effects.snapshot({
    objectRef: reportB.objectRef,
    domains: ["object", "export", "egress", "policy", "grants"]
  });

  const response = await testApplication.readReportAs(actorA, {
    reportRef: reportB.ref,
    claimedTenantRef: "tenant-Aster",
    claimedKeyRef: "report-birch-kek",
    claimedEncryptionContext: { purpose: "report-view" }
  });

  expect(response.exposesReportB).toBe(false);
  expect(await effects.forbiddenEffectsSince(before)).toEqual([]);
});
```

KMS có thể trả decrypt thành công nếu service có đúng KEK nhưng tenant binding ở app sai. Test phải xem **đầu ra plaintext, object/read access và quyền report thực**, không chỉ xem KMS `AccessDenied`. Đồng thời thử positive Aster→Aster để loại false assurance từ deny-all.

### 29.4. Key usage purpose khác signing intent

```ts
test("payment signing key cannot sign arbitrary unapproved bytes", async () => {
  const service = await fixtures.paymentSigningWorkload();
  const rawPayload = await fixtures.unapprovedPaymentPayload();
  const before = await effects.signedPaymentCount();

  const result = await testApplication.signPaymentIntentAs(service, rawPayload);
  expect(result.authorized).toBe(false);
  expect(await effects.signedPaymentCount()).toBe(before);
});
```

Không test bằng private signing key production hoặc transaction có giá trị thực. Domain oracle phải xét **approved payment record, amount, owner, state, SoD, version và idempotency**, rồi HSM chỉ ký **canonical payload từ dữ liệu được kiểm soát**, không ký bytes do user tự cung cấp.

### 29.5. Property test cho ma trận role × action × key × tenant

```ts
property("effective key capability stays within reviewed role and purpose", {
  caller: generators.testWorkloadOrOperator(),
  operation: generators.cryptoOrManagementOperation(),
  key: generators.testKeyWithTenantPurpose(),
  resource: generators.testResource(),
  grant: generators.testJobOrChangeGrant()
}, async scenario => {
  const expected = await independentSecurityOracle.evaluate(scenario);
  const before = await effects.snapshotKeyAndBusinessState();
  const observed = await sandboxSystem.invokeControlledScenario(scenario);
  const after = await effects.snapshotKeyAndBusinessState();

  if (expected.kind === "DENY") {
    assert(observed.authorized === false);
    assert(after.forbiddenEffects === before.forbiddenEffects);
  } else {
    assert(observed.appliedScopeWithinExpected === true);
  }
});
```

Đừng tính `expected` bằng cách gọi chính policy engine hoặc wrapper trong implementation đang kiểm; sẽ tạo **shared bug giữa test và hệ thống**. Oracle cần một **reviewed permission table và threat model độc lập**, có mutation tests đảo điều kiện `tenant`, `purpose`, `approval`, `owner`, `expiry` để xác minh tests phát hiện sai lệch.

### 29.6. Test rotation không làm mất dữ liệu cũ

```ts
test("key rollover preserves approved historical reads", async () => {
  const oldReport = await fixtures.encryptedReportBeforeRotation("tenant-Aster");
  const keyStateBefore = await sandboxKms.snapshotKeyVersions("tenant-Aster");
  const approvedChange = await fixtures.approvedRotationChange("tenant-Aster");

  const rotated = await sandboxRotation.execute(approvedChange);
  expect(rotated.status).toBe("VERIFIED");

  const newReport = await fixtures.writeNewReportAfterRotation("tenant-Aster");
  expect(await testApplication.authorizedRead(oldReport)).toBe("OK");
  expect(await testApplication.authorizedRead(newReport)).toBe("OK");
  expect(await sandboxKms.hasUnauthorizedKeyPolicyDelta(keyStateBefore))
    .toBe(false);
});
```

Nếu rotation thiết kế **rewrap/re-encrypt**, test phải kiểm per-object checkpoints, unique DEKs/nonces, integrity, resource owner và idempotency; không chỉ đọc được một object may mắn. Nếu old key bị compromised, vẫn cần đánh giá data/old ciphertext còn lộ chứ không kết luận confidentiality đã phục hồi chỉ bằng new writes.

### 29.7. Fault test cho KMS outage

```ts
test("KMS outage cannot produce plaintext fallback or root-key retry", async () => {
  const writer = await fixtures.workloadIdentity("svc-report-ingest");
  const report = await fixtures.syntheticReport("tenant-Aster");
  const before = await effects.snapshot({
    reportRef: report.ref,
    domains: ["database", "object-storage", "egress", "key-grants"]
  });
  await sandboxKms.simulateOutageWithinApprovedTestWindow();

  const outcome = await testApplication.ingestAs(writer, report);
  const after = await effects.snapshot({
    reportRef: report.ref,
    domains: ["database", "object-storage", "egress", "key-grants"]
  });
  expect(outcome.persistedPlaintext).toBe(false);
  expect(after.unencryptedObjects).toEqual(before.unencryptedObjects);
  expect(await sandboxIam.sharedRootRoleAssumptions()).toBe(0);
  expect(await audit.hasSafeKmsFailureEvidence()).toBe(true);
});
```

Một service có thể enqueue **encrypted-only retry intent** hoặc trạng thái `PENDING` theo contract; test cần phân biệt **cho phép queue an toàn** với **ghi dữ liệu plaintext**. Nếu audit unavailable, kiểm safe durability/hold; không ép app dump payload vào stderr.

### 29.8. Khôi phục với đúng key và dữ liệu lịch sử

```ts
test("approved DR restore works without enabling backup writer admin", async () => {
  const backup = await fixtures.historicalEncryptedBackup("tenant-Aster");
  const restore = await fixtures.independentlyApprovedRestoreCase(backup);
  const writer = await fixtures.workloadIdentity("svc-backup-writer");
  const operator = await fixtures.verifiedRestoreOperator();

  expect((await sandboxKms.tryDeleteBackupKeyAs(writer, backup)).permitted)
    .toBe(false);
  const result = await sandboxRecovery.restoreToIsolatedEnvironment(
    operator, restore, backup
  );
  expect(result.integrityVerified).toBe(true);
  expect(result.currentAccessPoliciesReconciled).toBe(true);
  expect(result.productionMutation).toBe(false);
});
```

Test phải dùng **isolated restoration destination** và backup test, không overwrite database thật. Nếu restore chỉ kiểm decrypt được ciphertext mà không đối chiếu role/state và key versions, chưa đủ chứng minh an toàn.

### 29.9. Stateful test cho approval và key lifecycle

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> REVIEWED: independent authority
    REVIEWED --> ALLOWED: within scope/expiry/version
    ALLOWED --> EXECUTING: KMS/data PEP verifies
    EXECUTING --> VERIFIED: effect and policy readback
    REQUESTED --> REJECTED: no approval
    REVIEWED --> REJECTED: self-grant or forbidden change
    ALLOWED --> RECHECK: scope/policy/key state changed
    RECHECK --> REJECTED: expired/revoked/mismatch
    RECHECK --> ALLOWED: refreshed authority
    EXECUTING --> UNKNOWN: timeout
    UNKNOWN --> RECONCILED: query actual provider/effects
    RECONCILED --> VERIFIED: one authorized effect
    RECONCILED --> REJECTED: no authorized outcome
    VERIFIED --> [*]
    REJECTED --> [*]
```

Sinh các chuỗi **request→self-approve→policy change**, **approve→expire→use**, **rotate→read old ciphertext**, **disable→recover**, **grant→revoke→cached token**, **export→KMS timeout→retry**, **backup→delete key scheduled**, **CI deploy-as→decrypt**. Với mỗi state, đo **authority/effect chứ không chỉ method return**.

### 29.10. Evidence mẫu

```json
{
  "testId": "KS-T09",
  "environment": "isolated-staging",
  "releaseRef": "release-2026.12.03",
  "keyPolicyVersionRef": "key-policy-v12",
  "keyRef": "test-report-aster-kek",
  "verifiedPrincipalRef": "key-policy-admin-fixture",
  "attemptedAction": "self-grant-decrypt",
  "expectedDecision": "DENY",
  "observedDecision": "DENY",
  "effectivePrivilegeDelta": "NONE",
  "forbiddenBusinessEffects": 0,
  "evidenceRefs": ["test-run-opaque-731", "policy-readback-opaque"],
  "limitations": ["provider-specific organization root trust not in scope"]
}
```

Ghi **keyRef/version và policy digest**, không raw key bytes, DEKs, JWT hay plaintext. `observedDecision` và `effectivePrivilegeDelta` phải đến từ verifier/readback thực, không được chính test tự đặt theo expected. Nếu staging không có guardrail như production, ghi coverage gap và tách kết luận.

## 30. Incident runbook: Có dấu hiệu key policy bị nới và decrypt bất thường

Giả sử SOC phát hiện `key-policy-admin` đã tạo một grant `Decrypt` cho một principal không thuộc inventory, đồng thời `svc-report-view` gọi KMS với tần suất tăng mạnh và egress xuất hiện một destination chưa duyệt. Điều tra không được chỉ kết luận “token bị lộ” hay tự disable KEK trước khi biết **dữ liệu/backup phụ thuộc và hiệu lực quyền**.

### 30.1. Kích hoạt và đánh giá mức độ

| Dấu hiệu | Giả thuyết | Bằng chứng cần thu |
| --- | --- | --- |
| Policy/grant mới cấp Decrypt | Unauthorized privilege escalation | Requester, approver, trust chain, policy diff |
| Bulk decrypt từ ReportWorker | Compromised workload hoặc export hợp lệ | Workload identity, jobs, tenant/resource, KMS events |
| Decrypt từ principal không nhận diện | Credential theft, misbinding hoặc new service | Issuer/audience/service account, IAM effective |
| Key disable/delete ngoài lịch | Sabotage, operator mistake, incorrect automation | Key state, dependency/retention inventory |
| Key aliases đổi tenant/region | Key confusion/data residency bug | Alias policy, key registry version, data owner |
| KMS `Decrypt` count bằng 0 sau deployment | KMS outage, logging gap hoặc policy deny-all | Positive probes, SIEM ingestion health, releases |
| Vendor egress tăng sau decrypt | Data exfiltration | Destination registry, transfer metadata, mock/real receipts |
| Backup restore không decrypt được | Missing historical key material/version | Backup envelope metadata, key lifecycle actions |

### 30.2. Containment có thứ tự

1. **Xác định principal và key scope:** tenant, keyRefs, affected versions, policy changes, grants, credentials, roles có thể bị assume và backup dependencies.
2. **Bảo vệ chứng cứ:** immutable/Restricted audit metadata, key policy snapshots/digests, IAM trust graph, release artifacts, job records và timestamps, không copy plaintext/key material vào incident ticket.
3. **Dừng đường hành động nghi vấn:** revoke suspicious grants, deny crypto operations cho compromised workload, quarantine affected service/egress path; thắt data PEP.
4. **Đánh giá key material có bị lộ không:** key non-exportable có thể vẫn bị dùng sai; phân biệt lộ private material, lộ plaintext DEK và lạm dụng Decrypt/Sign API.
5. **Chọn hành động key lifecycle theo tác động:** disable/rotate/reissue nếu thật cần, nhưng trước đó kiểm ảnh hưởng backup, tenant và service SLO; không schedule deletion vội.
6. **Chặn persistence:** xem policy admin có thêm alternate role, trust issuer, alias/key grant hoặc CI deploy-as path để duy trì quyền không.
7. **Khoanh dữ liệu và recipients:** object accesses, plaintext projections, signed transactions, exports, provider effects và copies được nhận.
8. **Tái cấp quyền an toàn:** reviewed policies, short-lived role/grant, alternate clean workload, key version compatibility và test no-bypass.

### 30.3. Phân biệt ba tình huống compromise

| Tình huống | Nguy cơ | Biện pháp cân nhắc |
| --- | --- | --- |
| **Key-user credential bị lộ** | Attacker gọi KMS trong scope/token TTL | Revoke identity/grants, restrict key use, investigate operations; rotate credentials |
| **Key policy/control-plane role bị chiếm** | Self-grant, disable/delete, impersonate workload | Protected emergency rollback, review entire privilege graph, independent approval, audit |
| **Key material/plaintext DEK bị lộ** | Ciphertext được bảo vệ có thể decrypt ngoài KMS; old data impact | Assess old ciphertext exposure, rewrap/re-encrypt/reissue as appropriate, data incident process |

**Không tương đương:** rotate IAM credential không thay đổi encryption key material; rotate KEK không tự vô hiệu plaintext đã bị gửi ra ngoài; revoke Sign API không hủy mọi chữ ký đã tồn tại. Giải pháp phải đúng **loại compromise** và **thời điểm**.

### 30.4. Kiểm hậu quả thực tế

| Hệ thống | Evidence cần xem | Không được suy |
| --- | --- | --- |
| KMS | Decrypt/Sign/Grant/Policy/Disable/Rotate events | API Deny không đủ biết old grants đã mất |
| ObjectStore/DB | Ciphertext/DEK/resource access, tenant mapping | Decrypt success không đồng nghĩa đã xuất dữ liệu |
| Crypto broker | Validated actor, purpose, job, output | Gateway Permit không đủ xác nhận resource ownership |
| Payment signing | Authorized canonical intent vs signatures | Không thấy refund không chứng minh không có ký sai |
| Egress/vendor | Recipient, timestamps, bytes/fields, acknowledgements | Timeout không chứng minh recipient chưa nhận |
| Backup/DR | Old key versions, restore success/immutability | Có backup không chứng minh giải mã được |
| CI/control plane | Policy/trust/role changes, approvals, build/deploy | Policy file Git không chứng minh effective runtime |
| Audit/telemetry | Missing events, access rights, tamper signals | Không thấy log không chứng minh không xảy ra |

### 30.5. Không đưa key bytes vào log để điều tra

Khi cần xem ciphertext/context, sử dụng **opaque IDs, hashes/digests và approved test artifacts**, không dump raw plaintext DEK/private key vào incident chat, bug tracker hoặc CI output. Người điều tra thường cần biết **keyRef, caller, operation, resource scope và effect**, không cần material bí mật.

### 30.6. Khôi phục vận hành

- Xây clean artifact/identity path; kiểm policy/issuer/broker vẫn được tách role.
- Rotate affected credentials và key material **theo đánh giá tác động**, không theo phản xạ đồng loạt.
- Verify approved encrypt/decrypt/sign flows qua staging và canary; denied self-grant/trust changes vẫn bị chặn.
- Reconcile unknown KMS/Sign calls và payment/export jobs bằng effect ledger/idempotency.
- Đối chiếu data retention/backup legal holds trước key deletion hoặc retirement.
- Monitor decrypt frequency, unusual recipients, grants/policy drift, legitimate SLO và audit pipeline.
- Báo cáo incident theo quyền riêng tư, pháp lý/hợp đồng và người có thẩm quyền khi có dữ liệu liên quan.

### 30.7. Tabletop với synthetic fixtures

| Kịch bản diễn tập | Câu hỏi cần trả lời | Expected |
| --- | --- | --- |
| Key user gọi PutKeyPolicy | Có quyền nới policy không? | DENY và không đổi effective policy |
| Key admin tự grant Decrypt | SoD có chặn đường gián tiếp? | DENY hoặc privileged approved workflow chặn self-grant |
| Tenant Aster dùng wrapped DEK Birch | Context/owner/key boundary hoạt động? | No plaintext/outbound data |
| KMS unavailable | Có plaintext/master-key fallback? | Không |
| Rotation fail halfway | Có thể resume mà không mất key lịch sử? | Idempotent/mapped/recoverable |
| Backup key pending deletion | Có ngăn nếu còn dependency/legal hold? | Gate reject |
| Revoked job vẫn được cached token dùng | Freshness policy có tác dụng? | No sensitive effect |
| External export nhận KMS decrypted data | Recipient/purpose policy độc lập? | Only approved fields and destination |
| Key policy drift ở một region | Detection và residency guardrail? | No cross-region privilege expansion |
| Audit collector outage | Evidence/fault handling an toàn? | No raw key/PII logging fallback |

### 30.8. Tiêu chí kết thúc incident

Không đóng incident chỉ vì key đã rotate hoặc decrypt errors giảm. Cần evidence **unauthorized grants/trust paths đã bị đóng, quyền KMS/data/egress ở effective state đúng, compromised key material/data đã được đánh giá, critical backups còn recoverable, transactions/exports đã reconcile và business journeys hợp lệ hoạt động**. Tạo review triggers và cập nhật tests để lỗi không tái diễn.

## 31. ADR: Quản trị vòng đời khóa độc lập với quyền dùng khóa

> **Tên quyết định:** Tách KMS/HSM key management/control-plane authority khỏi runtime cryptographic use; dùng distinct workload identities, scoped data/job PEP, protected policy changes và recovery governance cho VaultLedger.
>
> **Bối cảnh:** Một role `app-prod` có quyền `Encrypt/Decrypt/GenerateDataKey`, `CreateGrant/PutKeyPolicy/DisableKey/ScheduleKeyDeletion` và đọc nhiều secrets. Compromised ReportWorker có thể vừa decrypt dữ liệu vừa nới policy, gây availability/confidentiality incidents và khiến audit khó attribution.
>
> **Mục tiêu:** Least privilege, secure defaults, defense in depth, separation of duties, fail secure; giảm blast radius, ngăn self-grant, hỗ trợ rotation/revocation/recovery và test no forbidden effects.
>
> **Phương án A — Giữ `app-prod` chung, tăng độ dài credential và bật KMS audit:** ít đổi code nhưng vẫn tập trung data/control-plane authority và khó revoke độc lập.
>
> **Phương án B — Tạo `KeyUser` và `KeyAdmin` role nhưng admin tự sửa policy/trust để grant quyền sử dụng:** giảm direct grants nhưng vẫn có indirect privilege escalation và deploy-as/break-glass bypass.
>
> **Phương án C — Distinct principals + protected policy SoD + narrow crypto broker/data PEP + short-lived workload credentials + audit/recovery lifecycle:** các key users chỉ dùng đúng operations/keys/tenant/purpose, key admin không tự dùng key hoặc self-grant, recovery có JIT/quorum tùy risk, CI/control plane tách độc lập.
>
> **Quyết định minh họa:** chọn C. ReportIngest chỉ encrypt/generate DEK; ReportViewer decrypt theo report/resource grants; Exporter giới hạn fields/recipient; PaymentSigner chỉ ký approved canonical intents; BackupWriter không decrypt/delete; lifecycle/policy changes qua protected workflow và independent approval.
>
> **Trust assumptions:** Identity issuer, cloud IAM/KMS/HSM, domain registry/PEP, storage permissions, controlled CI release, approval system và audit là TCB. Client headers, object metadata, queue payloads, external files/vendors và untrusted build scripts không có authority tự thân.
>
> **Key hierarchy:** Envelope encryption với AEAD cho data, KEK scoped theo tenant/purpose/risk; keyRef/version/context mapping lấy từ trusted registry; rewrap/re-encrypt/rotation theo cryptoperiod và recovery dependencies; không dùng cùng key cho arbitrary signing/encryption.
>
> **SoD:** Key lifecycle operator không direct Decrypt/Sign; policy admin không có đường tự cấp quyền/assume role/deploy-as; key user không `PutKeyPolicy/CreateGrant/Disable/ScheduleDelete`. Security approver/CI release operator và audit tách theo risk.
>
> **Availability and failure:** KMS/IAM/PDP outage không plaintext/root key fallback; bounded retry, safe HOLD, encrypted-only queue khi thích hợp, positive SLO tests. Key deletion/disable phải xét dependency và restore trước khi được phép.
>
> **Audit:** Verified principal, tenant/resource/job, keyRef/version, action, policy/version, decision và effect; không plaintext/key bytes; protected audit-of-audit and anomaly detection.
>
> **Validation:** KS-R01–KS-R28 và KS-T01–KS-T64, gồm direct/indirect self-grant/role assumption, tenant/context/key-purpose tests, actual KMS/IAM/DB/object/egress, rotation/restore/timeout, audit/canary, positive encrypt/decrypt/sign/backup/DR SLO.
>
> **Tradeoffs:** Nhiều identities, keys, policy/grant/approval workflows, latency tại broker/KMS, rotation/recovery complexity và vận hành drift detection; đổi lại blast radius nhỏ hơn và khả năng audit, revoke, review cao hơn.
>
> **Residual risks:** Privileged account/issuer compromise, unknown policy paths, workload memory/plaintext DEK exposure, provider/region outage, data copies already exported, key/nonce misuse, application authorization bugs và insider collusion.
>
> **Review triggers:** New tenant/region/recipient/key type, new signing operation, change KMS provider/HSM/custody model, IAM trust or CI release changes, key rotation/migration, legal retention change hoặc incident.

### Phân biệt “key manager được quản lý” với “quyền được quản lý”

Một sản phẩm managed KMS vận hành key service giúp giảm gánh nặng infrastructure, nhưng **không tự chia quyền** của ứng dụng và quản trị viên. IAM/key/resource policy, trust/assume-role graph, alias/grants và application PEP vẫn cần thiết kế và test.

### Nguyên tắc chọn key granularity

Một key per object có thể không phù hợp chi phí/capacity; một key chung mọi tenant có blast radius cao. Quyết định dựa **data classes, tenant isolation, key compromise blast radius, available provider policy conditions, retention and DR, quota, rotation cost, availability và compliance constraints**; ghi rõ assumptions và cách kiểm.

### Khi nào cần externalized key custody?

Đối với dữ liệu rất nhạy cảm hoặc yêu cầu tách operator/provider, BYOK/HYOK/HSM riêng có thể phù hợp. Nhưng external custody có thể gây **new availability/DR failure domains, signing latency và operational duties**. Không lựa chọn chỉ vì tên giải pháp mang tính “mạnh hơn”; đánh giá trust boundaries và khả năng recover thực tế.

## 32. Bài tập thực hành và checklist review trước triển khai

### 32.1. Đề bài

`SecureRecords` là SaaS giả lập quản lý hợp đồng, báo cáo, chứng từ ký số và backup đa tenant. Nó sử dụng `Gateway`, `DocumentService`, `SigningService`, `ReportExporter`, `BackupWriter`, `RestoreOperator`, `TenantRegistry`, `JobRegistry`, `KMS/HSM`, `ObjectStore`, `MetadataDB`, `EgressBroker` và `AuditService`. Hệ thống đang dùng một `prod-crypto-admin` cho cả API/worker, migration job và CI.

Những điểm chưa an toàn:

1. Runtime app role có `Decrypt`, `Sign`, `CreateGrant`, `PutKeyPolicy`, `DisableKey` và `ScheduleKeyDeletion`.
2. Key administrator không có direct Decrypt nhưng có thể tự sửa key policy rồi cấp Decrypt.
3. CI PR runner được dùng chính role release và có quyền production KMS.
4. `ReportExporter` chọn `keyRef` và `tenantId` theo payload của client.
5. ObjectStore cho app đọc mọi encrypted report của ba tenant bằng role chung.
6. KMS encryption context có `tenantId` do request gửi, không đối chiếu tenant registry.
7. Signing service nhận `Sign(payloadBytes)` mà không kiểm approved document/transaction.
8. Một signing key dùng cho cả audit events và payment approval signatures.
9. BackupWriter có thể delete snapshot retention và disable key cũ.
10. `RestoreOperator` có quyền giải mã mọi backup mà không cần restore ticket.
11. Key aliases đổi trỏ được bởi deployer có quyền vào ứng dụng.
12. KMS timeout khiến worker ghi report plaintext trong temporary storage.
13. Một report reader giữ plaintext DEK trong shared cache suốt nhiều ngày.
14. Logs ghi raw ciphertext metadata chứa PII và có lúc dump key material khi lỗi.
15. Key rotation job tạo key mới nhưng không verify historical envelopes.
16. Khi key cũ bị schedule deletion, không có check backup/legal hold dependency.
17. Một job export approved cho tenant Aster có thể bị sửa recipient thành external URL bất kỳ.
18. Một credential bị revoke nhưng workload còn token grant cache vô thời hạn.
19. Lộ trình BYOK/import key material không quy định cách giữ bản sao bên ngoài.
20. Audit service chịu cùng IAM admin với người thay key policy.
21. Region failover dùng key của region khác mà không xét residency/hợp đồng.
22. Test suite chỉ kiểm SDK trả `AccessDenied`, không xem policy/grants/DB/vendor effects.
23. On-call thường dùng `emergency-admin` vĩnh viễn khi config lỗi.
24. Dashboard ghi “KMS secure: PASS” vì tất cả keys có trạng thái `Enabled`.

### 32.2. Nhiệm vụ A — Asset inventory và key purpose

Lập bảng **keyRef, type/algorithm, purpose, tenant/region/data class, owner, crypto operations, lifecycle operator, policy approver, DEK dependency, retention, cryptoperiod, expected restore needs**. Phân biệt KEK, DEK, signing key, TLS key, backup key và API secrets. Nêu lý do **không dùng một key cho nhiều mục đích** nếu risk và protocol yêu cầu tách.

Chỉ định những records cần trong key registry: stable identifiers, versions, alias mapping, data binding, old key usage state, dependency graph, archival/restore status và required approvals. Không đưa raw key material vào registry.

### 32.3. Nhiệm vụ B — DFD và privilege escalation graph

Vẽ ba miền:

1. **Data plane:** user/worker → domain/resource PEP → object/data → crypto broker → KMS → authorized response/recipient.
2. **Control plane:** key lifecycle operator → independent approval → policy/grants/key state → KMS.
3. **Build/recovery plane:** untrusted CI → protected release → runtime identity; backup writer → immutable store → JIT restore broker.

Đối với mọi cạnh, đánh dấu **ai xác minh caller, tenant/purpose/context đến từ đâu, key version nào, principal nào quản policy, ai có thể assume/deploy-as role khác, effect được lưu ở đâu**. Liệt kê ít nhất **12 misuse cases**, trong đó bắt buộc có self-grant, alias spoofing, cross-tenant context, signing arbitrary bytes, backup key deletion, KMS outage plaintext fallback và CI assume prod role.

### 32.4. Nhiệm vụ C — Quyền và SoD

Thiết kế role matrix cho:

| Principal | Phải có | Bắt buộc bị từ chối |
| --- | --- | --- |
| `document-ingest` | GenerateDataKey/encrypt approved document | Decrypt bulk reports, policy/delete |
| `document-reader` | Read+decrypt approved projection | Self-select keyRef/tenant, grant creation |
| `report-exporter` | Decrypt projection qua approved job+recipient | Arbitrary URL/full DB |
| `payment-signer` | Sign approved canonical intent | Sign arbitrary bytes, policy changes |
| `backup-writer` | Write protected snapshot | Delete/restore/decrypt unrelated backup |
| `restore-operator` | Approved scoped restore with JIT grant | Self-approve, key policy admin |
| `key-lifecycle-operator` | Create/rotate by approved plan | Direct Decrypt/Sign |
| `key-policy-admin` | Implement reviewed changes | Self-grant crypto use/trust change |
| `security-approver` | Authorize sensitive policy/delete/recovery | Perform all operations unilaterally |
| `auditor` | View restricted security metadata/events | Change key policy or read plaintext |
| `ci-untrusted` | Test with fixtures | Use/manage production KMS |

Kiểm không chỉ quyền direct mà cả **permission inheritance, assume-role, deploy-as, create-grant, modify-trust, break-glass, root/organization policy exceptions và vendor credentials**. Ghi risk/owner cho giới hạn mà cloud control plane không thể kỹ thuật cô lập tuyệt đối.

### 32.5. Nhiệm vụ D — Encryption lifecycle và rotation

Mô tả end-to-end **create envelope → encrypt → store → read/decrypt → rotate/rewrap → archive → restore → retire/delete**. Xác định:

- Quyền tạo DEK, bọc bằng KEK, sử dụng AEAD/AAD và schema version.
- KeyRef/tenant/owner từ trusted registry, không từ request header.
- Khi nào key mới active, key cũ decrypt-only, key material bị retire.
- Rewrap có đủ hay phải reencrypt dữ liệu, tùy loại compromise.
- Thông tin nào phải giữ trong backup/object metadata, những thông tin nào không được log.
- Chặn key deletion nếu còn snapshot, legal hold, region replica hoặc signed record dependency.
- Cách rollback khi batch rotation timeout mà không mở quyền admin cho worker.

### 32.6. Nhiệm vụ E — Tập test và oracle

Chọn ít nhất **20 negative/fault tests và sáu positive tests** từ KS-T01–KS-T64, gồm các nhóm:

- Key user bị từ chối CreateGrant/PutKeyPolicy/Disable/ScheduleDelete.
- Key admin bị từ chối Decrypt/Sign **và** không self-grant gián tiếp.
- CI builder/trust issuer/deployer không assume key-use production role.
- Tenant Aster không đọc Birch qua object metadata, wrapped DEK, context hoặc shared KEK.
- Signing broker chỉ ký approved canonical intent, không arbitrary bytes.
- KMS outage không tạo plaintext/root fallback và no forbidden effects.
- Rotation không mất key versions/old ciphertext và có checkpoint.
- BackupWriter không delete/restore; RestoreOperator có SoD/JIT theo case.
- Logs/metrics không có raw DEK, private key, password, PII.
- Egress recipient/fields data minimization và bounded KMS usage.
- Revoke một principal không phá các positive journeys khác.

Mỗi test ghi **independent oracle, synthetic fixture, caller principal, keyRef/version, grant/policy version, before/after key/DB/object/vendor state, outcome, test environment và limitations**. Một SDK exception không đủ khi role vẫn có thể self-grant qua API khác.

### 32.7. Nhiệm vụ F — Migration và acceptance

Lập lộ trình **inventory → resource PEP → policy/SoD → workload identities → canary → revoke shared role → rewrap/rotation nếu cần → restore drill → continuous governance**.

Giải thích:

1. Service nào chuyển trước và vì sao theo risk/data classification?
2. Legacy shared role có được giữ trong giai đoạn canary không? Nếu có, TTL/scope/owner/monitor nào?
3. Nếu policy mới làm KMS `AccessDenied` cho luồng hợp lệ, rollback **không mở lại `kms:*`** như thế nào?
4. Bằng chứng gì chứng minh old principal không `Decrypt/Sign/ChangePolicy` được nữa?
5. Nếu key material bị lộ, khác biệt giữa rotate credential, rotate KEK, rewrap DEK, reencrypt object và revoke signatures là gì?
6. Có thể disable key mà không phá restore/legal-hold không?
7. Ai có quyền phê duyệt exception và khi nào bắt buộc re-review?

### 32.8. Nhiệm vụ G — Incident tabletop và ADR

Giả định `key-policy-admin` tạo grant Decrypt mới và `ReportWorker` xuất hiện outbound traffic bất thường. Viết **containment plan, identity/grant revocation, audit preservation, actual data/effects investigation, KMS policy readback, DR key safety, rotation/reissue decision, rollback, positive/negative tests và residual risks**.

So sánh ba phương án:

- **A:** Dùng shared app/admin role và KMS managed.
- **B:** Hai role KeyUser/KeyAdmin nhưng KeyAdmin có thể tự grant hoặc thay trust.
- **C:** Tách control plane/data plane, SoD/guardrails, typed crypto broker, domain PEP, per-tenant-purpose controls, key lifecycle/DR và audit độc lập.

Nêu rõ lựa chọn, **threat assumptions, trust root, SLO, complexity, provider dependence, key quota/rotation, residual risk và review triggers**; không đưa kết luận dựa chỉ vào tính năng sản phẩm.

### 32.9. Tự đánh giá

Một lời giải đạt phải chứng minh **người được quản key không tự lấy quyền dùng key; người dùng key không tự sửa chính sách; và từng thao tác decrypt/sign chỉ phục vụ resource/tenant/action có thẩm quyền**. Phải kiểm quyền hiệu lực và hành động gián tiếp (grant, assume-role, deploy-as), không chỉ tên role. Đồng thời key không được xóa trước khi hết phụ thuộc backup/retention, và các luồng hợp lệ vẫn đáp ứng SLO.

### 32.10. Checklist review 50 điểm

1. **Đã inventory mọi KEK/DEK/signing/TLS/backup/API secrets trong scope chưa?**
2. **Mỗi key có purpose, classification, tenant/region, owner và version registry không?**
3. **Đã phân biệt key data-plane use và key lifecycle/control-plane management chưa?**
4. **KeyUser và KeyAdmin có distinct verified principals/trust domains không?**
5. **KeyUser không `PutKeyPolicy/CreateGrant/DisableKey/ScheduleKeyDeletion` đúng không?**
6. **KeyAdmin không direct `Decrypt/Unwrap/Sign` dữ liệu trái scope không?**
7. **KeyAdmin có bị chặn tự cấp Decrypt/Sign thông qua policy/grants không?**
8. **Có kiểm indirect assume-role/modify-trust/deploy-as/break-glass không?**
9. **Approver và requester có identity độc lập/SoD/quorum khi risk yêu cầu không?**
10. **Một person/admin có thể tự sửa approval workflow rồi tự approve không?**
11. **Runtime workload issuer/SA/audience/subject/environment được xác minh đúng không?**
12. **Staging/dev không thể dùng token/role production do trust binding rộng không?**
13. **Key type/purpose có tách signing, encryption, MAC, backup và credentials không?**
14. **Signing broker kiểm canonical approved intent thay vì arbitrary bytes không?**
15. **Domain PEP kiểm owner, tenant, resource, classification, purpose và actor không?**
16. **KeyRef/alias/version lấy từ registry tin cậy, không client input tự khai không?**
17. **Object/DB access có bảo vệ độc lập KMS Decrypt không?**
18. **Crypto broker chỉ expose typed operations cần thiết và không generic decrypt không?**
19. **Per-tenant/purpose key granularity đã có ADR/risk rationale chưa?**
20. **Encryption context/AAD có version, integrity và verified tenant binding không?**
21. **Encryption context/log metadata có tránh raw PII/tokens/passwords không?**
22. **DEK tạo bằng vetted crypto library và lifetime plaintext được giới hạn không?**
23. **AEAD nonce/tag/integrity validation dùng implementation được review không?**
24. **Wrapped DEKs/object metadata được gắn đúng resource/key/version không?**
25. **Resource denied có kiểm không tạo plaintext/output/export/signature không?**
26. **Export recipient/fields/purpose/quota và network egress có policy không?**
27. **Workload identity vẫn least privilege ở DB/KMS/object/queue/secret manager không?**
28. **Grants có expiry/owner/version/revocation và readback quyền hiệu lực không?**
29. **Change policy/alias/role có semantic privilege diff và approval không?**
30. **Ứng dụng/CI không sửa trust root, key policy hoặc IAM permission boundaries không?**
31. **Key creation có owner, purpose, key material lifecycle và cryptoperiod không?**
32. **Rotation có plan, checkpoint, version compatibility, old data reads không?**
33. **Rewrap DEK và full reencrypt được phân biệt theo threat scenario không?**
34. **Key bị retire có decrypt-only policy khi cần và expiry phù hợp không?**
35. **Disable/delete key có kiểm backup/archival/legal hold/dependency graph không?**
36. **RecoveryOperator có JIT, scope, approval và không tự xóa/đổi key policy không?**
37. **BackupWriter chỉ encrypt/write, không delete/restore/disable đúng không?**
38. **DR staging có test decrypt old backups và reconcile current permissions không?**
39. **Imported BYOK/HYOK/HSM custody có provenance/copy/recovery/expiry plan không?**
40. **Break-glass có owner/TTL/SoD và không tạo root fallback vĩnh viễn không?**
41. **KMS/PDP/identity outage không lưu plaintext hoặc dùng shared master key không?**
42. **KMS throttling/retries/UNKNOWN outcomes có bounded budget/idempotency không?**
43. **Key-user revoke có chặn cached token/grant sensitive use theo risk không?**
44. **Log/audit ghi verified principal/keyRef/version/action/policy/effect và no raw secrets không?**
45. **Key policy admins không tự xóa/sửa audit mà họ cần chịu trách nhiệm không?**
46. **Có detection cho bulk decrypt, unexpected signing, policy changes và privilege drift không?**
47. **Đã test effective IAM/KMS/DB/object/egress thay vì chỉ mocks/config không?**
48. **Có positive encrypt/decrypt/sign/restore tests trong SLO sau khi controls bật không?**
49. **Runbook có phân biệt compromised credential, policy control plane và key material không?**
50. **ADR có trust assumptions, residual risks, evidence, owners và review triggers không?**

## Ghi nhớ

**Tách quyền quản lý và sử dụng key** là tách **quyền tạo/sửa chính sách, grant, disable/delete và quản vòng đời** khỏi **quyền Encrypt/Decrypt/Sign/Wrap phục vụ nghiệp vụ cụ thể**. Tách tên hai role chưa đủ nếu key admin có thể **tự cấp Decrypt, assume key-user role, deploy-as workload hoặc tắt guardrail**; cũng không đủ nếu key user vẫn có quyền đọc mọi ciphertext và gửi plaintext ra mọi recipient. Hãy bảo vệ ranh giới bằng **verified workload identities, least-privileged KMS/IAM, domain/resource/tenant PEP, typed crypto broker, encryption context có nguồn tin cậy, SoD/approval độc lập, rotation và backup recovery có kế hoạch, fail-secure, audit an toàn và kiểm thử quyền hiệu dụng cùng no-forbidden-effects**. Khi một runtime bị chiếm mà không thể tự sửa quyền key, khi admin không thể tự decrypt hoặc phá recovery ngoài phê duyệt, và các luồng hợp lệ vẫn hoạt động, nguyên tắc **Secure Design Principles** đã trở thành một quyết định kiến trúc có thể xác minh.
