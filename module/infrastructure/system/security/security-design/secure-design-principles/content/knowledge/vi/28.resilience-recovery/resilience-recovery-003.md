# Backup có kiểm soát truy cập: Bảo vệ bản sao phục hồi trước lạm dụng và phá hoại

Một nền tảng quản lý hồ sơ khách hàng sử dụng RBAC chặt chẽ, mã hóa dữ liệu trong cơ sở dữ liệu và giới hạn truy cập theo tenant. Nhưng quy trình backup lại chạy bằng một tài khoản có quyền `read/write/delete` trên **cả dữ liệu production lẫn mọi bản backup**; nhóm hỗ trợ có thể tải file backup qua một URL không hết hạn. Khi một workload bị chiếm, kẻ tấn công không cần vượt qua quyền đọc API: chỉ cần lấy bản backup, hoặc xóa toàn bộ bản backup rồi phá dữ liệu chính. **Ứng dụng có thể an toàn ở đường truy cập thông thường nhưng thất bại ở đường phục hồi.**

**Backup có kiểm soát truy cập** là thiết kế và vận hành bản sao dữ liệu phục hồi sao cho **chỉ những danh tính được phép mới có thể tạo, đọc, liệt kê, sửa chính sách, xóa, giải mã, xác minh và phục hồi** từng tập dữ liệu trong điều kiện được quy định. Nó bảo vệ đồng thời **confidentiality** (không rò dữ liệu nhạy cảm), **integrity** (không bị sửa/xóa/đánh tráo) và **availability** (có thể khôi phục khi cần). Việc “backup thành công mỗi đêm” chưa chứng minh hệ thống phục hồi được, và việc “backup đã mã hóa” chưa chứng minh quyền truy cập được thiết kế đúng.

Bài **“Backup có kiểm soát truy cập”** thuộc chương **Resilience và recovery** trong module **Secure Design Principles** (`SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`). Trọng tâm là vận dụng **least privilege, secure defaults, defense in depth, fail secure, trust boundaries và giảm attack surface** khi đánh giá kiến trúc backup trước triển khai: ai giữ bản sao, ai có thể đổi quyền hoặc phá nó, key phục hồi nằm đâu, và hệ thống có thể khôi phục an toàn trong thời hạn nào?

**Mục tiêu học tập:** nhận diện backup là một tài sản nhạy cảm; phân biệt quyền tạo/đọc/khôi phục/xóa và quyền quản trị policy; thiết kế mô hình IAM theo nhiệm vụ, separation of duties, immutability và key lifecycle; bảo vệ backup xuyên tài khoản/vùng/tenant; phân tích ransomware và lỗi vận hành; xác minh dữ liệu/metadata/restore; xây bảng security invariants, test matrix, ADR, bài tập và checklist để review.

## 1. Backup là một security asset, không chỉ là file dự phòng

Một bản backup có thể chứa **nhiều dữ liệu hơn một API response**: toàn bộ bảng khách hàng, mã hash mật khẩu, tài liệu nội bộ, secret vô tình được lưu, token lịch sử, khóa API đã hết hạn, audit log, dữ liệu đã bị xóa ở production hoặc metadata giúp xác định người dùng. Dù ứng dụng giới hạn mỗi request chỉ xem một record, **người có quyền tải backup có thể sở hữu bản sao của hàng triệu record**.

### Bộ ba CIA tại đường backup

| Mục tiêu | Yêu cầu cho backup | Ví dụ lỗi |
| --- | --- | --- |
| **Confidentiality** | Không đọc/tải/giải mã bản backup nếu thiếu quyền theo dữ liệu, tenant, mục đích và môi trường | Support account tải được toàn bộ backup khách hàng |
| **Integrity** | Không sửa, đánh tráo, xóa hoặc rút ngắn retention trái quy trình; có bằng chứng xác thực bản phục hồi | Ransomware xóa mọi snapshot hoặc cài dữ liệu độc hại vào bản phục hồi |
| **Availability** | Bản sao và quyền/khóa phục hồi tồn tại ngoài failure domain quan trọng, khôi phục được theo RTO/RPO | Backup tồn tại nhưng KMS key/role cùng bị khóa khi account production mất |

Một bản backup **mã hóa tốt** nhưng người vận hành có thể xóa mọi version vẫn dễ bị phá availability. Một backup **immutable** nhưng quyền đọc bucket công khai vẫn bị lộ confidentiality. Một bản **cross-region** nhưng được đồng bộ bằng cùng một tài khoản admin và cùng key bị mất có thể không phục hồi được.

### Câu hỏi kiến trúc đầu tiên

> Nếu một ứng dụng production, một tài khoản CI/CD hoặc một nhân sự hỗ trợ bị chiếm, attacker có thể **đọc plaintext backup, sửa retention, xóa các bản sao, vô hiệu hóa khóa, hoặc tạo restore vào nơi họ kiểm soát** không?

Phân tích phải dựa trên **effective permissions**, bao gồm role chaining, assume-role, key grants, quyền sửa IAM/bucket policy, quyền xóa version, quyền sửa lifecycle, quyền sửa vault/object lock, và quyền thao tác trên control plane — không chỉ nhãn `backup-reader`.

## 2. Backup khác replication, snapshot, archive và export

Các từ “bản sao dữ liệu” không đồng nghĩa về mục đích và khả năng chống phá hoại:

| Loại | Mục đích | Rủi ro cần đặc biệt lưu ý |
| --- | --- | --- |
| **Operational replica** | Phục vụ đọc hoặc failover nhanh | Lỗi xóa/sửa dữ liệu có thể **nhân bản** ngay |
| **Snapshot** | Ghi điểm thời gian của volume/DB | Có thể cùng quyền xóa với production, retention rất ngắn |
| **Backup versioned/PITR** | Phục hồi trạng thái trước lỗi, có thể gồm WAL/transaction log | Cần bảo vệ cả full backup, log chuỗi và metadata khôi phục |
| **Archive** | Lưu dài hạn theo yêu cầu nghiệp vụ/pháp lý | Khó truy xuất; retention và quyền đọc có thể khác backup thường |
| **Export/report** | Di chuyển, phân tích hoặc chia sẻ dữ liệu | Thường không có toàn bộ metadata/consistency để restore |
| **Disaster-recovery copy** | Khôi phục khi mất account/region/điểm chính | Cần độc lập về quyền, khóa, routing và runbook |

**Replication không tự là backup:** một lệnh xóa nhầm có thể được đồng bộ ngay đến replica. **Snapshot không tự là immutable:** nếu một principal có quyền xóa snapshot hoặc đổi retention, attacker có thể phá cả lịch sử. **Export CSV không tự là bản phục hồi:** thiếu quan hệ, sequence, schema, logs hoặc key cần khôi phục tính toàn vẹn.

### Ba đặc tính cần phân biệt

1. **Độc lập dữ liệu:** có bản sao từ trước sự cố và đủ thành phần để phục hồi.
2. **Độc lập quyền:** credential bị chiếm ở production **không thể** phá/đọc trái phép mọi bản backup.
3. **Độc lập failure domain:** mất host, account, KMS, zone hoặc một policy chung không làm mất mọi đường phục hồi nằm trong threat model.

**Không nhất thiết có ba bản backup cùng loại cho mọi hệ thống.** Mức sao lưu, vị trí và retention phải theo dữ liệu, RTO/RPO, quy định tổ chức và rủi ro. Tuy vậy, nếu không xác định được ranh giới độc lập, một bản copy khác tên chỉ có thể là **một điểm lỗi chung được nhân đôi**.

## 3. Threat model của đường backup

Khi đánh giá backup, hãy mô tả **actor, năng lực, tài sản và mục tiêu**:

| Actor/sự cố | Khả năng trong mô hình | Rủi ro |
| --- | --- | --- |
| **Compromised application pod** | Đọc credential mount/metadata, gọi API được phép | Đọc backup hoặc xóa bản sao nếu workload có quyền rộng |
| **Compromised backup agent** | Đọc dữ liệu nguồn, đẩy backup, có thể đổi path/metadata | Upload bản độc hại, xóa hoặc trích xuất dữ liệu nếu role sai |
| **Operator/support** | Thao tác UI, ticket, tool restore hoặc truy vấn audit | Tải nguyên DB, restore vào account cá nhân, bỏ kiểm soát maker-checker |
| **CI/CD hoặc deploy role** | Thay config, policy, IaC, image hoặc job | Nới IAM, tắt lock, đổi key, sửa lịch backup |
| **Tenant/user ác ý** | Tạo tài nguyên/job trong phạm vi ứng dụng | Tạo backup vô hạn, lộ dữ liệu chéo tenant qua export/restore |
| **Ransomware/insider có quyền cao** | Sửa/xóa bản chính, thử xóa backup/key/lifecycle | Phá đường khôi phục, ép trả tiền, làm nhiễm bản sao |
| **Cloud account/region outage** | Mất API, IAM hoặc KMS ở failure domain | Backup còn bytes nhưng không thể decrypt/restore |
| **Lỗi vận hành** | Restore nhầm môi trường, key rotation lỗi, retention quá ngắn | Mất dữ liệu, vi phạm phân loại, phục hồi sai state |

### Những tài sản không được quên

Ngoài file backup, tài sản còn gồm **backup catalog, manifest, checksums/MAC/signatures, encryption keys, key policies, role assumptions, khóa ứng dụng, WAL/binlog, snapshots, retention rules, DNS/network DR, audit trail, runbook và tài khoản recovery**. Nếu manifest bị đổi để chỉ tới bản độc hại hoặc catalog bị xóa, bytes backup có thể vẫn tồn tại nhưng hệ thống khó khôi phục đúng bản.

### STRIDE theo đường backup

| Nhóm | Câu hỏi |
| --- | --- |
| **Spoofing** | Một workload giả có thể nhận role `backup-restorer` hoặc mạo principal được phê duyệt? |
| **Tampering** | Có thể sửa manifest, backup chain, checksum, retention, key policy hoặc bucket ACL? |
| **Repudiation** | Ai thực hiện restore/decrypt/delete, có audit độc lập và không sửa được không? |
| **Information disclosure** | Backup, metadata, logs hay restore staging có tiết lộ PII/secret/cross-tenant? |
| **Denial of service** | Có thể xóa key/backup, cạn quota, làm hỏng lịch hoặc chạy restore phá production? |
| **Elevation of privilege** | Role chỉ `backup.write` có thể assume role admin, sửa IAM hoặc tự cấp `decrypt`? |

**Không dùng “attacker có mọi quyền” như mặc định**: nếu attacker là compromised application pod, một kiến trúc tốt phải giữ quyền backup destroy/decrypt **ngoài tầm pod**. Nếu threat model gồm cloud organization owner bị chiếm, cần thêm các failure domains, biện pháp tổ chức và phương án offline; một bucket policy trong cùng organization có thể không đủ.

## 4. Security invariants cho backup có kiểm soát truy cập

Các bất biến dưới đây là **security contract** cần ánh xạ tới IAM, storage, KMS, workflow và test:

> **BK-01 — Separate duties:** Quyền ghi backup, đọc plaintext, thực thi restore, hủy bản sao và sửa chính sách là các năng lực riêng; không cấp trọn gói theo mặc định.

> **BK-02 — No implicit production access:** App/worker production không tự có quyền liệt kê/tải/giải mã/xóa toàn bộ backup chỉ vì được đọc dữ liệu nguồn.

> **BK-03 — Immutable recovery points:** Trong thời gian bảo vệ đã duyệt, kẻ tấn công với credential nằm trong threat model không xóa/sửa được tất cả điểm phục hồi hợp lệ hoặc rút ngắn bảo vệ trái quy trình.

> **BK-04 — Key independent recovery:** Có thể lấy khóa giải mã và danh tính restore trong failure domain đã định; mất quyền production không mặc nhiên làm bản backup vô dụng.

> **BK-05 — Scope và classification:** Backup và restore giữ đúng tenant, dữ liệu nhạy cảm, phân loại, môi trường và mục đích; không đưa plaintext sang vị trí có quyền rộng.

> **BK-06 — Trusted provenance:** Bản phục hồi có nguồn, thời điểm, version và kiểm chứng tính toàn vẹn phù hợp; không restore bản không xác định.

> **BK-07 — Approved restore:** Yêu cầu restore phải có identity, action, dataset, destination, phạm vi, lý do và phê duyệt theo mức rủi ro; không dựa vào ticket ID hoặc cờ `approved=true` do caller tự khai.

> **BK-08 — Bounded lifecycle:** Retention, expiration, legal hold và deletion là chính sách được quản trị; không giữ vô hạn mọi dữ liệu, cũng không tự xóa trước thời hạn bắt buộc.

> **BK-09 — Fail secure:** Thiếu quyền, key, metadata, manifest, approval, policy hoặc integrity evidence thiết yếu không dẫn tới mở bucket, bỏ encryption hoặc dùng admin fallback.

> **BK-10 — Complete audit:** Các hành động nhạy cảm như decrypt, bulk read, restore, export, delete, unlock và policy change tạo bằng chứng kiểm toán phù hợp, được bảo vệ độc lập.

> **BK-11 — Regular restore proof:** Backup success được kiểm tra độc lập qua restore drill đáp ứng RTO/RPO và quyền dữ liệu; không đánh đồng có object với khả năng phục hồi.

> **BK-12 — Non-bypassability:** API, CLI, console, job, automation, lifecycle rule, replication và cross-account role không tạo đường đi vòng khỏi quyền backup đã định.

> **BK-13 — Blast radius bound:** Một tenant, một workload hoặc một tài khoản vận hành trong phạm vi threat model không phá/đọc được mọi bản backup của hệ thống khác.

> **BK-14 — Recovery correctness:** Restore không làm mất authorization boundaries, audit, encryption, transaction consistency và đối soát side effects (ví dụ thanh toán).

Các bất biến không có giá trị nếu chỉ ghi trong tài liệu. Ví dụ BK-01 cần **test với principal thực**: `backup-writer` có thử `GetObject`, `DeleteObject`, `Decrypt`, `UpdatePolicy` và `AssumeRole` được không? BK-11 cần **thực hiện restore an toàn trong môi trường được phép**, kiểm tra dữ liệu và thời gian, chứ không chỉ xác nhận cron job xanh.

## 5. DFD: bản backup đi qua những trust boundaries nào?

```mermaid
flowchart TD
    SRC[("Production DB / files, dữ liệu nhạy cảm")] --> AGENT["Backup agent: scoped read"]
    AGENT -->|"Encrypted backup / manifest"| VAULT[("Backup vault: riêng, versioned, retention")]
    ISS["Workload identity issuer"] --> AGENT
    POLICY["IAM + backup policy / approval"] --> AGENT
    POLICY --> VAULT
    VAULT --> COPY[("Recovery copy: tài khoản hoặc failure domain khác")]
    KEY["KMS / key governance"] --> VAULT
    APPROVAL["Restore approval: authorized humans/services"] --> RESTORE["Restore worker / scoped credential"]
    COPY --> RESTORE
    KEY --> RESTORE
    RESTORE --> STAGE[("Isolated staging recovery environment")]
    STAGE --> VERIFY["Integrity, tenant, schema, authz checks"]
    VERIFY -->|"Approved cutover"| PROD["Recovery target theo runbook"]
    AUDIT[("Independent audit / alerts")] -.-> POLICY
    AUDIT -.-> RESTORE
    AUDIT -.-> VAULT
```

### Những ranh giới phải kiểm tra

1. **Production data → backup agent:** agent có quyền đọc những bảng/file nào, có giới hạn tenant/dataset không, có nhìn thấy secret plaintext không?
2. **Agent → backup vault:** agent được upload object mới hay **cũng được đọc/xóa mọi bản cũ**? Tài khoản production có quyền đổi bucket policy không?
3. **Vault → recovery copy:** role replication có quyền đọc plaintext hoặc xóa mọi bản bên đích không? Delete marker/lifecycle có đồng bộ ngoài ý muốn không?
4. **KMS → vault/restore:** ai có quyền dùng key ở action nào, có thể disable/delete/schedule deletion key không? Key có khả dụng khi account/region chính mất không?
5. **Restore requester → approval:** source của request, multi-party approval, người phê duyệt và chứng cứ không được user tự sửa.
6. **Restore → staging:** bản phục hồi có thể bị đẩy vào account có quyền công khai hoặc môi trường test nhiều người đọc không?
7. **Staging → production cutover:** restore dữ liệu cũ có làm hồi sinh role/credential bị thu hồi hoặc tạo thanh toán lặp không?
8. **Mọi điểm → audit:** quyền đọc/sửa log, retention và dữ liệu nhạy cảm trong log có được giới hạn?

**Một bản backup nằm trong vault riêng không tự cô lập** nếu backup agent hoặc cloud admin production có quyền đổi policy của vault/copy, assume `recovery-admin`, phá KMS key hoặc xóa immutable configuration. Đánh giá **mọi đường quyền có thể đi tới cùng kết quả**, không chỉ quyền trực tiếp trên object.

## 6. Phân loại dữ liệu và inventory trước khi sao lưu

Để quyết định ai có quyền backup, cần biết **backup chứa gì, thuộc về ai, phục hồi vì mục đích nào và được lưu ở đâu**. Nếu một dataset là hỗn hợp `PUBLIC` và `RESTRICTED`, quyền trên cả file backup phải xét **mức bảo vệ cần thiết cho nội dung nhạy cảm nhất**, trừ khi dữ liệu đã được phân tách có kiểm chứng.

### Backup inventory mẫu

| Dataset | Classification và chủ sở hữu | Phạm vi | RPO/RTO | Retention | Điểm lưu và key |
| --- | --- | --- | --- | --- | --- |
| `orders-db` | Confidential / Order owner | Các tenant có kiểm soát | Theo yêu cầu giao dịch | Theo chính sách đơn hàng | Vault riêng, key được quản trị |
| `identity-db` | Restricted / Identity owner | Principal, role, recovery tokens | Thường nghiêm ngặt | Có hạn và ràng buộc pháp lý | Kho riêng, kiểm soát decrypt nghiêm |
| `payment-ledger` | Restricted / Finance | Dữ liệu ledger và đối soát | Theo giao dịch tài chính | Theo nghĩa vụ recordkeeping | Chain, integrity, key/restore riêng |
| `user-upload` | Mixed / Document owner | Tệp từng tenant | Theo tài liệu | Cân bằng retention và deletion | Per-dataset/tenant scope phù hợp |
| `configuration` | Sensitive / Platform | IAM, network, policy, secrets references | Phục vụ DR | Versioned và review | Không copy plaintext secrets tràn lan |
| `audit-evidence` | Restricted / Security | Bằng chứng truy cập/quyền | Theo incident/legal hold | Retention riêng | Kho chống sửa, access độc lập |

### Trường quan trọng trong một catalog

Mỗi backup item nên có `backupId`, `datasetId`, `owner`, `tenantScope`, `classification`, `createdAt`, `sourceVersion`, `retentionUntil`, `legalHold`, `storageLocation`, `encryptionKeyRef`, `manifestDigest`, `restoreCompatibility` và lịch sử verification. **Catalog bản thân là dữ liệu bảo mật**, phải được bảo vệ khỏi sửa trái phép và được sao lưu/khôi phục cùng các dependency cần thiết.

**Không đưa raw credential vào catalog** để cho người vận hành dễ phục hồi. Key reference, role reference hoặc ID đủ để máy có quyền tìm được secret ở nơi được quản trị; catalog không cần chứa private key/token.

### Tránh “backup mọi thứ vô điều kiện”

Giữ vô hạn tất cả logs, session tokens hoặc dữ liệu đã xóa có thể làm tăng phạm vi rò rỉ, không nhất thiết tăng recoverability. Cần phân biệt **dữ liệu cần để phục hồi** với **dữ liệu tạm/không nên tồn tại trong backup**. Một số hệ thống có yêu cầu retention khác nhau, nên việc loại bỏ phải được owner/compliance phê duyệt, không do kỹ sư tùy ý xóa.

## 7. Mô hình principal và quyền theo nhiệm vụ

Không dùng một role `backup-admin` cho mọi automation, operator, forensic analyst và DR responder. Hãy phân biệt **thao tác dữ liệu** và **thao tác quản trị**:

| Principal / vai trò | Quyền cần thiết | Quyền không được cấp mặc định |
| --- | --- | --- |
| **Backup writer** | Đọc nguồn theo scope, tạo recovery point mới, ghi manifest có kiểm chứng | Xóa điểm cũ, rút ngắn retention, tải bản backup mọi tenant, sửa KMS policy |
| **Backup verifier** | Đọc metadata/integrity hoặc đọc bản thử trong môi trường cô lập theo scope | Publish dữ liệu, xóa backup, sửa production |
| **Restore operator** | Yêu cầu restore dataset đã duyệt vào destination đã giới hạn | Restore tới account tùy ý, đọc mọi plaintext, tự cấp quyền phê duyệt |
| **Restore approver** | Phê duyệt theo mức rủi ro, scope, mục đích, thời hạn | Dùng quyền approver để tự truy xuất dữ liệu hoặc sửa IAM |
| **Retention administrator** | Quản lý lịch theo chính sách đã duyệt | Vô hiệu hóa lock/hold hoặc xóa vượt chính sách |
| **Key custodian** | Quản trị key lifecycle có kiểm soát | Tự động tải plaintext backup và restore vào account cá nhân |
| **Auditor** | Xem bằng chứng, cấu hình và kết quả restore | Sửa audit, xóa backup hoặc thực thi restore |
| **Security incident responder** | Thu hồi credential, cô lập, kích hoạt runbook đặc biệt theo scope | Quyền thường trực không giới hạn, tắt mọi audit |
| **CI/deployer** | Deploy job hoặc policy đã phê duyệt | Tự assume recovery-admin và xóa toàn bộ vault |

**Separation of duties** có thể yêu cầu **người tạo yêu cầu restore khác người duyệt, người vận hành khác người sửa policy/xóa**, tùy rủi ro. Với một đội nhỏ, có thể dùng workflow phê duyệt ngoài băng hoặc temporary privileged session có ghi bằng chứng; không nên tuyên bố có SoD chỉ vì UI hiện hai nút.

### Backup identity khác identity ứng dụng

Một app chỉ cần ghi đơn hàng vào DB không cần credential có thể đọc full encrypted backup. Tốt hơn là **backup agent/workload** có identity riêng, audience/resource phù hợp, short-lived credential và quyền đọc dữ liệu nguồn cần thiết. Nhưng tách identity **không đủ** nếu một service production có quyền sửa role assignment hoặc secret manager để lấy identity của backup agent.

### Quyền “chỉ tạo” cần được kiểm chứng theo cơ chế kho

Đặt tên role `write-only` không đảm bảo chỉ ghi mới: API upload có thể **overwrite cùng key**, sửa metadata/retention hoặc tạo version đặc biệt nếu không khóa điều kiện. Với object/versioned backup, quyền cần được thiết kế theo cơ chế **append-only/immutable**, tên object, version ID và kiểm tra tính toàn vẹn thực tế.

## 8. IAM least privilege: đánh giá quyền hiệu dụng thay vì tên policy

Một chính sách quyền có thể mô tả theo **subject, action, resource, condition và environment**. Viết security contract trước khi viết cú pháp IAM:

```text
Principal:   backup-agent:orders:production
Allowed:     create new backup recovery point
Resources:   vault/orders-prod, prefix tương ứng
Conditions:  đúng workload identity, đúng môi trường,
             encryption/retention controls được bật
Explicit deny / not granted:
             restore, download plaintext, delete version,
             bypass retention, alter vault/key policy,
             assume recovery-admin, list other datasets
```

### Đừng bỏ quên quyền gián tiếp

Ngay cả khi role không có `DeleteObject`, nó có thể có một trong các quyền như:

- Sửa **bucket policy** để tự cấp `DeleteObject`.
- Sửa **KMS key policy** để vô hiệu hóa/giải mã hoặc đặt lịch xóa key.
- Sửa **lifecycle rule** để tự xóa object khi hết hoặc trước hạn nếu cơ chế cho phép.
- Sửa **backup plan/vault configuration** hoặc thay retention.
- `AssumeRole` sang role khác có quyền destroy.
- Sửa **CI job/IaC** rồi để deployment role quyền cao thực thi.
- Đổi destination replication hoặc gỡ bảo vệ source.
- Xóa **cloud account/project** chứa cả bản chính và bản dự phòng nếu cùng quyền tổ chức.

Vì vậy, test phải kiểm tra **effective permissions và privilege escalation paths**, không chỉ policy JSON có từ `Delete` hay không. Đồng thời kiểm tra **resource policies, identity policies, organization guardrails, permission boundaries, deny rules và điều kiện chấp nhận identity**, theo môi trường cụ thể.

### Pseudocode policy ở mức bất biến

```yaml
# Hợp đồng mô tả, KHÔNG phải policy IAM của một nhà cung cấp.
principal: workload:orders-backup-writer
resources:
  - backup-vault:orders-production
allow:
  - action: backup.create
    conditions:
      newRecoveryPointOnly: true
      retentionProfile: critical
      encryptionRequired: true
denyOrNotGranted:
  - backup.readPlaintext
  - backup.delete
  - backup.changeRetention
  - backup.overrideLock
  - iam.assumeRecoveryAdmin
  - kms.changeKeyPolicy
  - kms.disableOrDeleteKey
```

**Không copy block này vào cloud IAM.** Những action/conditions là khái niệm học thuật; khả năng tạo write-only hay prevent overwrite phụ thuộc **API và chính sách của kho backup thật**. Nếu nền tảng không thể thực thi được bất biến, phải dùng kiến trúc tách vault/agent/role hoặc chọn cơ chế khác, không chỉ đổi tên permission.

## 9. Quyền backup và quyền restore phải tách

**Backup** và **restore** có bề mặt rủi ro khác nhau:

- **Backup create:** đọc dữ liệu nguồn rồi ghi vào nơi bảo vệ; rủi ro data exfiltration khi quyền đọc quá rộng, lưu file plaintext tạm hoặc mở đường ghi/xóa kho backup.
- **Backup verify:** đọc metadata, so sánh digest, đôi khi cần decrypt trong môi trường thử; rủi ro cấp quyền giải mã quá rộng cho monitoring.
- **Restore:** biến backup thành **dữ liệu có thể truy cập được** trong một môi trường; rủi ro lớn là khôi phục nhầm tenant, sản xuất nhầm vùng, bật quyền cũ, tạo hệ thống mới có bucket public hoặc đổi dữ liệu production sai thời điểm.
- **Delete/expire:** thay đổi khả năng khôi phục tương lai; đây là thao tác nhạy cảm ngay cả khi đối tượng chưa có request truy cập nào.

### Mô hình hai bước restore

1. **Request:** actor xác thực yêu cầu `datasetId`, `recoveryPointId`, destination, mục đích, thời hạn và phạm vi dữ liệu.
2. **Authorize:** policy kiểm tra **ai, vì sao, mức nhạy cảm, approver, MFA/step-up, environment, tenant, separation of duties**.
3. **Issue scoped grant:** tạm thời cho restore worker đúng resource/destination/version, có expiry và audit; không cấp full admin token cho user.
4. **Restore vào staging private:** cách ly network, IAM, service accounts và object policies.
5. **Verify:** integrity, schema, dữ liệu, tenant scope, role, secrets và trạng thái external side effects.
6. **Cutover nếu được duyệt:** chuyển dịch vụ theo runbook, không mặc định expose trực tiếp bản sao trên Internet.
7. **Cleanup:** thu hồi grant, xóa tài nguyên tạm theo retention, ghi bằng chứng.

### Tình huống thiếu quyền hoặc mất policy

Nếu dịch vụ approval/PDP không phản hồi, không được cho restore vào bất kỳ destination nào với `ADMIN_FALLBACK`. Có thể dùng **break-glass workflow** được phê duyệt trước: danh tính và phê duyệt đặc biệt, thời hạn và phạm vi nhỏ, theo dõi độc lập và post-incident review. Điều đó khác với **fail-open khi PDP timeout**.

## 10. Immutable backup, WORM, object lock và các giới hạn

**Immutability** nhằm ngăn một recovery point đang trong thời gian bảo vệ bị sửa/xóa bởi những principal trong threat model. Các cơ chế có thể gồm **Write Once Read Many (WORM), object lock/retention, immutable vault, snapshot protection, append-only media hoặc bản offline/air-gapped**.

### Các câu hỏi bắt buộc

| Câu hỏi | Vì sao quan trọng? |
| --- | --- |
| Retention được áp ở **object/version/vault** nào? | Một object mới có thể không được bảo vệ như version cũ |
| Ai có thể giảm retention, gỡ legal hold hoặc bypass guard? | “Immutable” có thể có quyền ngoại lệ |
| Có thể xóa bucket/vault/account/key làm backup mất khả năng dùng không? | Bảo vệ bytes không tự bảo vệ dependency |
| Có thể **ghi đè manifest/catalog** dù object lock giữ bytes? | Recovery point không xác định hoặc bị đánh tráo |
| Replication có giữ version, lock, retention, key policy không? | Bản sao DR có thể kém an toàn hơn bản gốc |
| Có thể hạ cấu hình với quyền organization root hoặc control plane không? | Threat model có thể vượt quyền object-level |
| Retention quá dài có xung đột nghĩa vụ xóa dữ liệu không? | Cần chính sách retention, legal hold, xóa theo khả năng và quy định |

### Không nhầm governance mode với không thể sửa tuyệt đối

Một số nền tảng có **chế độ quản trị cho phép principal đặc biệt bỏ qua retention** và một số chế độ chặt hơn trong phạm vi được cung cấp. Chọn cơ chế theo threat model, kiểm tra **khả năng bypass của owner/root/privileged role** bằng tài liệu và policy thực tế. Không khẳng định “một khi bật immutable thì không ai, kể cả provider/account admin, có thể làm backup mất hiệu lực”.

### Immutability là một lớp, không phải toàn bộ DR

Giữ bytes không đồng nghĩa:

- Key vẫn giải mã được.
- Data đủ nhất quán để restore.
- Backup không chứa malware/data corruption vốn đã được copy từ nguồn.
- Catalog/manifest/source logs còn nguyên.
- Restore role và nhân sự trực ca có thể vào môi trường DR.
- Tenant isolation vẫn đúng sau restore.

Một phương án tốt kết hợp **version history, immutable retention, ACL/IAM, key independence, integrity verification, monitoring và restore drill**.

## 11. Mã hóa backup và kiểm soát KMS/key lifecycle

Mã hóa giúp bảo vệ dữ liệu **trên đường truyền và khi lưu**, nhưng quyền giải mã là một quyền cực kỳ nhạy cảm. Người có quyền tải ciphertext chưa chắc đọc được dữ liệu nếu không có key, nhưng vẫn có thể gây **denial-of-recovery** nếu họ có quyền xóa/ghi đè bytes hoặc metadata. Ngược lại, nếu role có quyền `Decrypt` cùng quyền `GetObject`, nó có thể đọc plaintext dù bucket mang nhãn “encrypted”.

### Envelope encryption minh họa

Một hệ thống có thể dùng **data encryption key (DEK)** để mã hóa dữ liệu và dùng **key encryption key (KEK)** ở KMS để bọc DEK. Manifest giữ thông tin tham chiếu thuật toán/key/version và nonce/tag cần giải mã, **không chứa plaintext DEK**.

```mermaid
flowchart LR
    DATA["Dataset / snapshot"] --> ENC["Authenticated encryption bằng DEK"]
    KMS["KMS KEK quản lý theo policy"] --> WRAP["Wrap DEK"]
    WRAP --> MAN[("Encrypted DEK + metadata")]
    ENC --> FILE[("Backup ciphertext + auth tag")]
    MAN --> FILE
    FILE --> REST["Authorized restore worker"]
    KMS -->|"Scoped unwrap/decrypt"| REST
    REST --> VERIFY["Verify manifest and plaintext"]
```

**Authenticated encryption (AEAD)** hoặc cơ chế kiểm tra toàn vẹn phù hợp giúp phát hiện sửa ciphertext, nhưng không tự chứng minh **backup thuộc đúng dataset, đúng thời điểm hoặc không bị rollback sang bản cũ**. Cần binding với manifest/catalog được tin cậy, version và nguồn.

### Phân quyền KMS theo nhiệm vụ

| Principal | Tác vụ key có thể cần | Không nên có mặc định |
| --- | --- | --- |
| Backup encryptor | Tạo DEK/Encrypt/Wrap trong scope vault | Decrypt mọi bản backup, sửa/xóa key |
| Restore worker | Unwrap/Decrypt cho recovery point và thời hạn được duyệt | Sửa key policy, decrypt mọi dataset |
| Key administrator | Rotation/configuration theo phê duyệt | Tự tải/restore plaintext mà không qua workflow |
| Security auditor | Xem key metadata/log/config | Đọc material khóa hoặc decrypt dữ liệu |
| Production application | Quyền key cho nghiệp vụ riêng | Quyền decrypt backup archive |

**Phân quyền encrypt/decrypt không phải lúc nào cũng tách tuyệt đối bằng một API flag**. Cần xem cách key grants, encryption context/AAD, aliases, key policy và dữ liệu thực đang được sử dụng. Với một số managed backup service, quyền khôi phục có thể liên quan service principal của nhà cung cấp; review cụ thể thay vì giả định một role ARN là đủ.

### Key rotation không được làm mất bản backup cũ

Xoay key định kỳ hoặc theo incident phải giữ đường giải mã những recovery points còn retention hợp lệ. Nếu disable/delete key cũ trước khi các bản sao được rewrap/re-encrypt và xác minh, có thể mất khả năng phục hồi. **Không dùng một key duy nhất không có phương án phục hồi ngoài failure domain** chỉ vì dễ cấu hình.

## 12. Độc lập khóa và danh tính khôi phục khi sự cố diện rộng

Một hệ thống có bản backup ở region B nhưng **key giải mã và recovery role chỉ tồn tại ở region/account A** có thể không đáp ứng RTO khi A mất khả dụng. Ngược lại, copy toàn bộ private keys sang môi trường dự phòng có quyền rộng tạo thêm rủi ro bị đánh cắp.

### Bốn kiểu phụ thuộc cần kiểm chứng

| Thành phần | Câu hỏi khi miền chính không dùng được |
| --- | --- |
| **Ciphertext** | Bản sao có sẵn ở miền phục hồi và có version đúng không? |
| **Encryption/key material** | Recovery workflow có cách hợp lệ để decrypt bản sao mà không phụ thuộc một API/key đã mất không? |
| **Workload/human identity** | Người trực và restore worker có thể xác thực, nhận quyền theo policy và hết hạn khi xong không? |
| **Catalog/manifest/config** | Biết bản nào sạch/nhất quán, key ID nào, schema nào, role nào và cách nạp data ra sao không? |

**Cross-account/cross-region key management** cần được thiết kế phù hợp với dịch vụ KMS cụ thể: không phải mọi key đều sao chép được, và một ciphertext được mã hóa bằng key ở vùng A không tự giải mã bằng key tên giống ở vùng B. Có thể cần **re-encryption, multi-region key capabilities được hỗ trợ, key wrapping theo miền hoặc thiết kế key escrow được kiểm soát**. Mỗi lựa chọn có điều kiện vận hành và trách nhiệm khác nhau; cần thực hiện bài test restore trong **kịch bản miền chính bị cô lập thật trong môi trường thử**.

### “Break-glass key” cũng là một tài sản nhạy cảm

Một phương án emergency key/role chỉ an toàn khi có **quy trình phê duyệt, custody, authentication mạnh, thời hạn, phạm vi, bảo vệ chống sửa và audit độc lập**. Nếu key khẩn cấp được lưu chung password manager mà bất kỳ engineer nào cũng đọc, nó trở thành shared secret toàn quyền; nếu key quá khó lấy và không có người được phép trực, RTO có thể không đạt.

### Thu hồi có giới hạn

Khi khóa hoặc credential nghi bị lộ, có thể cần thu hồi nhanh, nhưng thao tác **disable key trước khi xác minh khả năng decrypt backups khác** có thể tự gây outage/denial-of-recovery. Incident runbook phải có đường phân tích tác động, containment theo scope và khả năng phục hồi, không đơn giản `DELETE ALL KEYS`.

## 13. Integrity, manifest, chuỗi log và nguồn gốc bản backup

Để restore đúng, cần chứng minh các bytes **không bị sửa trái phép** và **thuộc đúng recovery point**. Một checksum không có thẩm quyền có thể bị attacker sửa cùng file; một MAC hoặc chữ ký chỉ hữu ích nếu key ký/xác minh và dữ liệu tham chiếu cũng được bảo vệ.

### Manifest là một security contract

```json
{
  "backupId": "bk-orders-2026-12-03-001",
  "datasetId": "orders",
  "tenantScope": "tenant-A",
  "sourceVersion": "db-lsn-example",
  "createdAt": "2026-12-03T02:00:00Z",
  "baseBackupRef": "bk-orders-base-previous",
  "logRange": "segment-101..segment-108",
  "encryptionKeyRef": "key/orders-recovery-v3",
  "formatVersion": 2,
  "encryptedObjectDigest": "sha256:<expected-digest>",
  "retentionProfile": "critical",
  "producerIdentity": "workload:orders-backup-agent"
}
```

Đây là **metadata minh họa**, không phải manifest đủ để vận hành một DB cụ thể. Với database backup/PITR, còn cần **transaction/WAL/binlog chain, schema, snapshot isolation, cluster metadata, version tương thích và trạng thái ứng dụng**. Hash được tính/đối chiếu với nguồn đáng tin và bảo vệ khỏi sửa cùng object.

### Hai mức kiểm tra khác nhau

1. **Kiểm tra artifact integrity:** ciphertext có digest/tag đúng; manifest được ký hoặc nằm trong vùng chỉ principal tin cậy có thể phát hành, version không bị đánh tráo.
2. **Kiểm tra restore correctness:** sau giải mã/khôi phục, schema, dữ liệu, constraint, index, khóa, quyền và external side effects khớp điểm phục hồi đã chọn.

Một file backup **giải mã không lỗi** nhưng thiếu các log giao dịch hoặc chứa dữ liệu đã bị ransomware mã hóa từ trước có thể không đạt mục tiêu.

### Anti-rollback và chọn recovery point

Attacker có thể không sửa bytes nhưng **ép hệ thống restore bản rất cũ** để hồi sinh password/role đã bị thu hồi hoặc làm mất giao dịch. Cần chính sách chọn recovery point theo **mốc incident, version, consistency, audit, RPO và kiểm tra dữ liệu**. Không dùng “bản nào giải nén được” làm tiêu chuẩn duy nhất.

### Bảo vệ chuỗi incremental/differential backup

Nếu hệ thống dùng một full backup + nhiều incremental/log segments, một object trong chuỗi bị thiếu có thể làm **nhiều điểm phục hồi** không dùng được. Cần test chain completeness, version/sequence, khả năng tìm kiếm metadata và chính sách giữ full base cho tới khi các bản con không còn cần. Không xóa “base cũ” chỉ vì retention của nó tự hết nếu những incremental còn sống phụ thuộc vào nó.

## 14. Backup đa tenant: cô lập dữ liệu và quyền khôi phục

Ở SaaS, một physical DB có thể chứa dữ liệu của nhiều tenant. Backup toàn DB vẫn có thể cần cho phục hồi hạ tầng, nhưng không vì thế cấp **tenant-specific support** quyền tải backup toàn DB.

### Các mô hình cô lập

| Mẫu | Lợi ích | Đánh đổi/rủi ro |
| --- | --- | --- |
| **Backup toàn cluster/DB** | Restore hạ tầng nhất quán thuận tiện | Một bản chứa nhiều tenant; cần quyền vault đặc biệt, khó restore chỉ một tenant |
| **Backup riêng theo tenant/dataset** | Dễ quản trị quyền, retention và phạm vi xuất | Phức tạp, tốn chi phí; khó đạt snapshot consistency khi dữ liệu liên kết |
| **Backup chung nhưng restore scoped projection** | Giữ snapshot cấp hệ thống, xuất đúng tenant sau kiểm chứng | Restore worker có thể cần quyền rất mạnh; staging phải cô lập |
| **Tách DB/keys/vault per tenant hoặc risk tier** | Blast radius rõ, phù hợp tenant nhạy cảm | Chi phí và vận hành tăng; shared control plane vẫn cần bảo vệ |

### Bảo vệ tenant-specific restore

Khi tenant A yêu cầu phục hồi một đơn:

1. **Không cung cấp download link của full backup** chứa A+B+C.
2. Workload được cấp quyền trong **staging cô lập** lấy backup chung, nhưng không phát plaintext B/C tới requestor.
3. Chọn bản có nguồn, version và scope đúng; phục hồi phần dữ liệu A bằng query/process có kiểm tra ranh giới.
4. Tạo artifact đầu ra chỉ của A, phân loại và mã hóa; kiểm tra row/field-level data, object links và references.
5. Cấp quyền download/restoration cho người được ủy quyền của A, không mặc định cho mọi người thấy.
6. Dọn staging, revoke grant và audit theo runbook.

**Một `tenantId` trong body hoặc tên object** không tự chứng minh quyền. Source cần từ verified membership/resource registry. Nếu backup không có cách restore từng tenant đáng tin, hãy nói rõ **giới hạn** và yêu cầu operator đặc quyền với phê duyệt tách biệt; không tự tuyên bố có tenant isolation.

### Tenant offboarding và dữ liệu đã xóa

Khi khách hàng rời hệ thống, việc xóa nguồn có thể không xóa ngay mọi backup **đang bị retention/legal hold**. Cần chính sách cụ thể cho thời hạn, dữ liệu còn truy cập được, bảo vệ key, cách xử lý restore dữ liệu đã xóa và nghĩa vụ với tenant. Khi restore bản cũ, **không tái mở quyền hoặc tái đưa dữ liệu đã bị xóa** vào production ngoài quy tắc được phép.

## 15. Secrets, cấu hình, danh tính và dữ liệu nhạy cảm trong backup

Database/snapshot toàn hệ thống có thể lưu những thứ ứng dụng không trực tiếp hiển thị:

- Password hashes, TOTP seeds, recovery codes, session/refresh tokens và credential cũ.
- API keys hoặc webhook secrets lẫn vào bảng cấu hình.
- IAM policy, service account bindings, tenant membership và audit.
- Private keys/certificates hoặc đường dẫn đến nơi key được lấy.
- PII nhạy cảm, dữ liệu hợp đồng, logs chứa request/response gốc.
- Debug dumps và file tạm chứa bearer capabilities.

**Backup không được xem là dữ liệu vô hại vì “ít người truy cập”**. Nếu backup bị lộ, credential còn hoạt động có thể bị lạm dụng; password hash và dữ liệu cá nhân còn mang rủi ro dù không dùng trực tiếp được.

### Thiết kế giảm dữ liệu nhạy cảm

1. Tách secrets khỏi dữ liệu có thể tái tạo khi hợp lý; quản trị secret lifecycle độc lập.
2. Không copy plaintext key material trong image, job log hoặc manifest.
3. Dùng projection/backup profile theo data owner, nhưng **không làm thiếu dữ liệu bắt buộc để restore**.
4. Mã hóa và phân quyền bản backup dựa trên nội dung, không dựa tên file.
5. Khi khôi phục, xác định **secrets/token nào phải rotate hoặc invalidate**; không bật lại credential cũ theo mặc định.
6. Kiểm thử môi trường DR không có quyền gọi production provider hoặc gửi email thật nếu đang validate dữ liệu.

### Restore có thể hồi sinh lỗ hổng cũ

Một bản backup từ ba tuần trước có thể mang **role admin đã bị thu hồi, cấu hình insecure, dữ liệu đã xóa, webhook URL không còn tin cậy**. Khi restore, cần áp **migrations/config hardening, identity reconciliation, credential rotation, tenant offboarding rules và audit** trước khi mở traffic. Backup được tin cậy về bytes không đồng nghĩa nó chứa **policy hiện hành**.

## 16. Ransomware: bảo vệ backup khỏi tài khoản production bị chiếm

Một kịch bản thường gặp:

1. Attacker lấy credential của ứng dụng hoặc backup agent.
2. Họ sửa/xóa dữ liệu production hoặc mã hóa file nguồn.
3. Họ dò các bucket/vault/snapshot bằng quyền hiện tại.
4. Họ tìm cách xóa bản sao, tắt retention, phá khóa hoặc sửa lifecycle.
5. Họ cố làm hỏng catalog/manifest để recovery point khó tìm hoặc không tin cậy.
6. Nếu defense thất bại, tổ chức mất cả dữ liệu nguồn lẫn đường phục hồi.

### Các lớp phòng thủ

| Lớp | Hạn chế |
| --- | --- |
| **Writer chỉ tạo bản mới** | Không cho workload production xóa/read các bản đã lưu |
| **Vault/account/failure domain riêng** | Giảm phạm vi blast radius của credential production |
| **Immutability/retention** | Ngăn hoặc hạn chế xóa/sửa các recovery points còn hiệu lực |
| **Key governance riêng** | Hạn chế attacker phá hoặc dùng quyền decrypt key |
| **Organization guardrails và SoD** | Ngăn một role tự nâng quyền/bỏ lock nếu cơ chế hỗ trợ |
| **Backup monitoring độc lập** | Cảnh báo backup jobs dừng, delete/unlock, retention/key policy changes |
| **Offline/air-gap/isolated copy phù hợp** | Giảm common-mode compromise và phụ thuộc trực tuyến |
| **Restore drill + malware/integrity checks** | Chứng minh bản sao có thể khôi phục một hệ thống tin cậy |

### “Air gap” cần định nghĩa kỹ thuật

Một bản backup được gọi “air-gapped” nhưng agent production có thể gọi API xóa qua một role thường trực **không thực sự tách biệt theo threat model**. Có thể dùng **kết nối một chiều có kiểm soát, môi trường offline định kỳ, account không trust credential production, hoặc kho không cấp quyền delete**, tùy công nghệ. Cần kiểm tra đường thực tế, không dựa nhãn tiếp thị.

### Không copy dữ liệu đã bị phá vào bản sạch duy nhất

Một lịch backup chạy tốt có thể tiếp tục ghi **dữ liệu đã mã hóa bởi ransomware**. Nếu retention quá ngắn hoặc bản cũ tự expire, điểm sạch biến mất. Cần tính **thời gian phát hiện sự cố**, độ sâu lịch sử, cơ chế giữ recovery points trước incident và phương án bảo vệ chi phí lưu giữ trong kịch bản tấn công kéo dài.

## 17. Backup control plane, CI/CD và quyền thay cấu hình

Backup được điều khiển bởi scheduler, policy, IAM, key policy, network, retention configuration và IaC. Nếu deployment role có thể sửa tất cả, một lỗi config hoặc compromised CI **có thể vô hiệu backup trên diện rộng** mà không hề đọc từng file.

### Đường thay đổi phải được coi là security-sensitive

- Đổi backup frequency làm tăng RPO ngoài mục tiêu.
- Bỏ dataset khỏi backup plan hoặc đổi destination sang bucket cá nhân.
- Hạ retention, tắt immutable mode khi cơ chế cho phép, bỏ legal hold.
- Đổi KMS key sang key mà restore environment không decrypt được.
- Mở bucket ACL/public access hoặc service trust relationship.
- Tắt audit logging hoặc xóa cảnh báo delete/unlock.
- Sửa runbook để tự động restore vào production không qua approval.

### Policy-as-code với review nhiều chiều

Một thay đổi nhỏ như `retentionDays: 90 → 1` hay `allowedPrincipals: recovery-only → *` phải được coi là **thay đổi bảo mật**, không chỉ chỉnh thông số vận hành. CI kiểm tra:

1. Schema và semantic validation, giá trị sentinel (`0`, `null`) có nghĩa gì.
2. Permission diff: principal nào có thêm `read/decrypt/delete/override/assume-role`.
3. Retention diff: dataset nào giảm thời gian bảo vệ hay mất copy độc lập.
4. Key dependencies: thay key có khiến những bản sao cũ không decrypt được.
5. Approval/SoD theo mức rủi ro, traceable artifact/version và rollback an toàn.
6. Alert ngay khi runtime config khác baseline đã duyệt.

### Một quyền rất dễ bị bỏ sót

Người không có quyền `DeleteBackup` nhưng có quyền **disable cron/schedule** có thể khiến backup ngừng tạo; sau một thời gian, các bản cũ expire và hệ thống mất điểm phục hồi gần nhất. Vì vậy **giám sát chất lượng/lịch backup và quyền thay scheduler** cũng nằm trong kiểm soát truy cập.

## 18. Retention, legal hold, deletion và xung đột mục tiêu

Retention là một quyết định **security + recovery + compliance + cost**. Quá ngắn làm mất điểm phục hồi sạch; quá dài giữ dữ liệu nhạy cảm/credentials cũ và tăng hậu quả nếu vault bị lộ.

### Phân biệt các chính sách

| Chính sách | Mục tiêu | Quyền cần bảo vệ |
| --- | --- | --- |
| **Routine retention** | Giữ số recovery points theo nhu cầu phục hồi | Ai đổi lịch, số phiên bản, tuổi tối thiểu/tối đa? |
| **Immutable retention** | Giữ một version khỏi bị sửa/xóa trong thời hạn bảo vệ | Ai được thiết lập, rút ngắn hoặc bypass theo cơ chế? |
| **Legal hold** | Tạm ngừng xóa dữ liệu thuộc phạm vi phải bảo toàn | Ai đặt/gỡ hold và ghi lý do/chuỗi phê duyệt? |
| **Deletion/offboarding** | Xóa hoặc ngăn truy cập dữ liệu hết mục đích theo quy tắc | Ai ra lệnh xóa, dữ liệu nào bị xóa/làm mất khả năng truy cập? |
| **Disaster retention** | Giữ bản phục hồi trước sự cố/ransomware đủ sâu | Ai bảo vệ bản sạch khỏi expire khi chưa điều tra xong? |

### Không hứa “xóa ngay khỏi mọi bản backup”

Một bản immutable có thể không xóa từng record ngay mà không vi phạm bảo vệ recovery point. Chính sách cần xác định **dữ liệu có thể còn trong backup bao lâu, ai có thể restore, cách áp deletion khi restore, và những ngoại lệ hợp pháp**. Giảm khả năng truy cập bằng quyền/khóa có thể là biện pháp bổ trợ nhưng **không tự đồng nghĩa dữ liệu đã bị xóa** theo mọi quy định.

### Crypto-shredding: hữu ích nhưng có điều kiện

Xóa một key để khiến ciphertext không thể giải mã có thể phục vụ mục tiêu làm dữ liệu không thể truy cập trong thiết kế phù hợp. Nhưng nếu key dùng chung cho nhiều tenant/backup, phá key của một người **có thể làm mất toàn bộ dữ liệu của người khác**; bản copy plaintext, key cache hoặc bản backup khác có thể vẫn tồn tại. Trước khi chọn crypto-shredding, kiểm chứng phạm vi key, bản sao key, retention/legal hold và khả năng restore của các dataset khác.

### Retention và lịch incremental

Một full backup nền có thể hết tuổi theo nhãn nhưng vẫn cần cho các incremental/PITR logs trong retention hiện hành. Deletion policy phải hiểu **quan hệ phụ thuộc** và có verification về các điểm khôi phục còn lại. Không dùng cron xóa theo filename date như một chứng cứ đủ.

## 19. Đường truyền backup: bảo vệ data plane và artifact tạm

Backup đi qua nhiều hệ thống: DB snapshot hoặc agent, process nén/mã hóa, network, object storage, metadata database, cross-region replication, verifier và restore worker. **Mỗi điểm có thể là bản copy và bề mặt tấn công riêng**.

### Bảo vệ khi tạo bản sao

- **Transport security:** bảo vệ kênh giữa source, agent, vault và replication endpoints; xác minh danh tính đầu nhận, không chỉ “dùng HTTPS” mà không kiểm tra certificate/peer.
- **Bounded operation:** xác định timeout, retries, bandwidth/quota và số job đồng thời để backup không làm production mất availability.
- **Temporary files:** staging trên disk/container có quyền đọc hẹp, encryption phù hợp, lifecycle cleanup và không export plaintext ra volume dùng chung.
- **Credential hygiene:** short-lived workload identity khi được hỗ trợ; không nhúng backup key vào script, image hoặc log.
- **Input validation:** dataset ID, destination, retention profile, encryption context phải được xác minh theo policy, không lấy path/bucket tùy ý từ request.
- **Monitoring:** tách backup job success, bytes, freshness, encrypted status, file count, integrity result và restore readiness.

### Chống chuyển đích để trích xuất dữ liệu

```json
{
  "dataset": "orders-production",
  "destination": "bucket-controlled-by-requester",
  "encrypt": false,
  "retentionDays": 0
}
```

Payload trên chỉ là ví dụ **một yêu cầu không đáng tin**. Một endpoint `POST /backups` hoặc `POST /restore` không được coi các trường do caller gửi là chính sách. Destination, encryption, retention và action phải được server **giao với allowlist/verified policy**; backup worker không nên có quyền gửi plaintext tới mọi bucket vì một người dùng có thể kiểm soát tham số.

### Replication cũng cần kiểm soát quyền

Replication service có thể cần đọc ciphertext/source metadata và ghi copy đích. Nó không nhất thiết cần **quyền plaintext decrypt**, hoặc quyền xóa toàn bộ bản sao đích. Nếu xóa source lập tức replicate delete sang destination, bản sao DR có thể biến mất cùng source. Hãy test **cách delete markers, versioning, retention, lock và source key policy tương tác** trên nền tảng cụ thể; không giả định bản sao độc lập chỉ vì khác region.

## 20. Verification và restore drill: chứng minh phục hồi được mà không lộ dữ liệu

Một backup job thành công chỉ chứng minh một pipeline **nghĩ rằng nó đã ghi dữ liệu**. Nó có thể thiếu bảng, thiếu WAL, sai quyền giải mã, metadata không tương thích, schema restore lỗi hoặc bản copy đã nhiễm dữ liệu bị sửa.

### Các cấp kiểm tra

| Cấp | Kiểm tra | Điều chưa chứng minh |
| --- | --- | --- |
| **L1 — Artifact present** | Object/volume và metadata tồn tại, size hợp lý | Có thể giải mã, đủ dữ liệu |
| **L2 — Integrity** | Digest/MAC/signature, manifest, chain completeness | Restore application đúng nghiệp vụ |
| **L3 — Restore mechanics** | Giải mã, nạp DB/file vào staging, schema/index/constraint | Tenant scope, authz, external effects đúng |
| **L4 — Functional recovery** | Chạy synthetic journeys, query, audit, permission tests, đối soát | RTO/RPO trong lỗi lớn hoặc tải thực |
| **L5 — Disaster rehearsal** | Giả lập mất miền chính, key/identity/route theo kịch bản | Các loại thảm họa ngoài phạm vi diễn tập |

### Restore environment phải được xem là production data zone

Nếu lấy bản backup production thật để thử restore vào staging rộng quyền, kiểm thử có thể chính là **data breach**. Cần:

1. Dùng **data giả/synthetic hoặc sanitized fixture** khi có thể.
2. Nếu bắt buộc dùng dữ liệu thật, áp classification, quyền đọc, encryption, logging và retention tương đương; không tự gọi “test” để hạ bảo vệ.
3. Không cho restore staging gửi payment, email, webhook hoặc event production.
4. Không bật endpoint public khi chưa có authn/authz/tenant checks.
5. Thu hồi credential tạm và dọn tài nguyên đúng lifecycle sau khi xác minh.
6. Ghi **kết quả tests, điểm khôi phục, config/key, thời gian và evidence**, không log raw PII/secret.

### “Restore thành công” còn cần correctness

Với DB tài chính, cần đối chiếu tổng giao dịch, payment/provider intent, idempotency, ledger constraints và audit. Với tài liệu tenant, cần kiểm tra **object ownership, classification, access grants và deletion records**. Với hệ thống identity, phải xem **role hoặc token đã bị thu hồi có bị sống lại khi restore trạng thái cũ không**.

### Đo RTO/RPO có điều kiện

RTO là mục tiêu **thời gian phục hồi chức năng**; RPO là mục tiêu **mất dữ liệu theo thời gian** trong kịch bản đã xác định. Ví dụ nếu chọn RPO 15 phút cho một dataset, cần kiểm tra **thời gian của giao dịch cuối có thể phục hồi**, không chỉ thời gian object mới nhất. Nếu chọn RTO 2 giờ, phải đo từ **mốc nhận diện/kích hoạt theo quy ước** cho đến khi critical user journey thực sự chạy đúng, bao gồm credential, KMS, DNS/route và verification.

**Không đưa ra RTO/RPO mặc định cho mọi hệ thống.** Những con số trên chỉ minh họa cách đo; mục tiêu phải do owner chấp nhận dựa trên tác động nghiệp vụ, nghĩa vụ và kết quả diễn tập.

## 21. Runbook recovery có authorization và separation of duties

Trong sự cố ransomware hoặc mất region, đội vận hành dễ bị áp lực “phục hồi bằng mọi cách”. Một runbook tốt định sẵn **ai làm gì** mà không bỏ quyền:

```mermaid
sequenceDiagram
    participant IR as Incident commander
    participant S as Security/forensics
    participant A as Restore approver
    participant W as Authorized recovery worker
    participant V as Immutable vault/KMS
    participant T as Isolated restore environment
    IR->>S: Xác định incident scope, nghi credential compromise
    S->>S: Cô lập, giữ audit/evidence, xác định điểm sạch
    IR->>A: Xin restore dataset + point + destination + purpose
    A->>A: Kiểm tra scope, SoD, MFA và policy
    A-->>W: Scoped short-lived restore authorization
    W->>V: Đọc/giải mã đúng version được duyệt
    V-->>W: Protected backup artifact
    W->>T: Restore private, không kết nối provider thật
    T->>T: Verify integrity, schema, tenant, IAM, state
    T-->>IR: Evidence, RTO/RPO và vấn đề còn lại
    IR->>IR: Quyết định cutover theo runbook
```

### Quy trình tối thiểu

1. **Xác định incident và phạm vi:** compromised role, khóa, dữ liệu bị sửa/xóa, các điểm backup còn tin cậy.
2. **Cô lập đường phá hoại:** revoke/deny credential trong scope phù hợp, bảo vệ key/retention và audit.
3. **Chọn recovery point:** xác định bản sạch, dữ liệu nhất quán, timestamp/version, tác động RPO.
4. **Phê duyệt có trách nhiệm:** requester, approver, action, dataset, destination, thời hạn, lý do và người thực hiện.
5. **Cấp grant tạm:** ít quyền nhất, ràng buộc đúng recovery point/destination, audit.
6. **Restore vào vùng private:** xác minh integrity, dữ liệu, authz, DNS/routes, secrets và dependency.
7. **Đối soát:** bên ngoài như payment, queue, email, bookings, secrets/roles bị thu hồi.
8. **Cutover có kiểm soát:** synthetic checks/health thực, giám sát, rollback plan.
9. **Thu hồi quyền khẩn cấp:** đóng session, revoke grant, kiểm tra policy/vault/keys trở lại baseline.
10. **Hậu kiểm:** so RTO/RPO với mục tiêu, bổ sung tests và cải tiến threat model.

### Khi không có người duyệt trong sự cố

Nếu thời gian RTO yêu cầu hành động trước khi approver thông thường sẵn sàng, thiết kế một **pre-authorized break-glass process** có người dự phòng, kênh xác thực độc lập, scope/time rõ và mandatory audit. Không để script tự tạo quyền `root` khi approval service timeout; đó là một bypass có thể bị cố ý kích hoạt.

## 22. Audit, monitoring và phát hiện backup sabotage

Đường backup cần **audit truy cập và control plane**, không chỉ ghi “backup task completed”. Những hành động nhạy cảm cần được phân biệt:

| Hành động | Sự kiện nên quan sát | Vì sao |
| --- | --- | --- |
| Backup create/verify | Dataset, version, size, duration, integrity status | Phát hiện backup dừng hoặc tạo bản rỗng/không đầy đủ |
| Read/list/download | Verified principal, dataset scope, purpose, result | Phát hiện exfiltration và truy cập trái nhiệm vụ |
| Decrypt/unseal key | Principal, key ref, dataset/context, result | Xác định ai có thể lấy plaintext |
| Restore request/approval/execution | Requester, approver, point, destination, outcome | Điều tra phục hồi trái quy trình |
| Delete/expire/unlock | Actor, version, retention/legal hold, lý do | Phát hiện phá recovery points |
| Policy/IAM/key changes | Diff quyền và phạm vi, người phê duyệt, artifact | Phát hiện nới role hoặc disable key |
| Backup schedule/config | Tần suất, dataset selection, destination, disable event | Cảnh báo không có bản mới |
| Restore drill | RTO/RPO, validation failures, quyền và dữ liệu đúng | Chứng minh recoverability thực tế |

### Log không được trở thành bản copy nhạy cảm mới

Không log **raw backup chunks, access token, KMS plaintext DEK, signed URLs, full object containing PII** hoặc secret trong error. Audit thường chỉ cần **principal đã xác minh, action, resource reference, policy version, kết quả, thời gian và correlation ID**, với quyền và retention phù hợp. Một object reference hoặc tên tenant vẫn có thể nhạy cảm; phải phân loại đúng sink.

### Những cảnh báo cần ưu tiên

- Lịch backup bị disable, bản backup gần nhất vượt RPO hoặc verification thất bại liên tiếp.
- Bất kỳ nỗ lực **delete, unlock, change retention, change key policy** ngoài window được phép.
- Bất thường ở `GetObject`/decrypt khối lượng lớn hoặc từ principal mới.
- Backup destination/replication target hoặc trust relationship thay đổi.
- Legal hold bị gỡ, retention giảm, vault policy chuyển từ deny sang allow.
- Backup object tăng/giảm bất thường, chain bị thiếu hoặc restore drill không thành công.
- Một role production cố assume recovery/admin role không được cấp.

**Không có alert không chứng minh an toàn** nếu audit bị tắt hoặc role có quyền sửa log. Nên xem xét **audit sink ở security account/failure domain riêng** và hạn chế quyền sửa/xóa với actor vận hành backup theo mức rủi ro.

## 23. Fail secure, TOCTOU và side effects khi backup/restore lỗi

Một thao tác restore có thể kéo dài hàng giờ. Giữa lúc cấp quyền và lúc tạo database hoặc phát URL, **role, tenant status, recovery point, destination hoặc legal hold** có thể thay đổi.

### Ma trận lỗi

| Trường hợp | Hành vi sai | Hành vi an toàn |
| --- | --- | --- |
| Approval service timeout | Auto approve restore tới bất kỳ bucket | Hold/reject hoặc break-glass đúng quy trình |
| KMS không decrypt được | Bỏ encryption, dùng key toàn quyền khác | Dừng và điều tra key/trust, không lộ plaintext |
| Manifest/digest lỗi | Restore file vẫn đọc được | Quarantine, xác minh nguồn/bản khác |
| Backup job thiếu quyền | Ghi sang public bucket hoặc local path mở quyền | Không đổi destination trái policy; báo lỗi và retry có hạn |
| Legal hold vừa được đặt | Lifecycle xóa theo lịch cũ không kiểm tra | Enforce hold/retention tại điểm delete |
| Destination đổi giữa phê duyệt và restore | Dùng path mới do caller sửa | Bind grant với destination/tenant/version |
| Request bị replay | Restore nhiều lần chồng dữ liệu production | Idempotent workflow, state machine, approval version |
| Recovery key vừa bị revoke | Cho phép cached decrypt grant vô thời hạn | Thực thi theo expiry/revocation contract |
| Restore xong nhưng chưa verify authz | Bật public service ngay | Giữ staging private cho tới khi checks PASS |
| Restore vào DB đang có traffic | Ghi đè trạng thái mới không kiểm soát | Cutover/transaction/state plan được duyệt |

### TOCTOU trên thao tác xóa

Một delete request có thể vượt qua policy vì `retentionUntil < now`, nhưng **legal hold được đặt ngay sau check**. Nếu delete thực thi muộn mà không kiểm tra state/version/lock ở storage, bản sao có thể bị xóa trái mục đích. Cần dùng **native object-level enforcement** khi công nghệ hỗ trợ, cùng conditional operation, version và audit. Một lần gọi PEP ở đầu workflow không đủ để chứng minh các bước kéo dài luôn hợp lệ.

### Side-effect principle

Khi yêu cầu bị từ chối, `403` không đủ nếu restore worker đã tạo bản plaintext công khai, thay production DB hoặc xóa backup. Test phải kiểm tra **file, object ACL, DB mutation, queue job, key grants, policy changes và audit** ở cả đường lỗi. Các thay đổi log/audit Deny theo chính sách vẫn có thể là side effect hợp lệ; điều cần chặn là **tác dụng đặc quyền chưa được phép**.

## 24. Case Study: SaaS nhiều tenant và cuộc tấn công vào đường khôi phục

### 24.1. Kiến trúc ban đầu

Một SaaS quản lý đơn hàng cho tenant **Alpha**, **Beta** và **Gamma** có `OrderDB`, `CustomerDB`, `ObjectStore`, `BackupJob`, `BackupVault`, `SecurityKMS`, CI/CD và một công cụ `SupportRestore`.

Các quyết định ban đầu:

1. `OrderDB` và `CustomerDB` được backup mỗi đêm bằng chung `PROD_ADMIN_CREDENTIAL`.
2. Role của BackupJob có cả `backup.create`, `backup.list`, `backup.delete`, `restore` và quyền sửa storage policy.
3. Mọi backup ở cùng cloud account với production, không có bản được bảo vệ ngoài account.
4. Bucket bật encryption nhưng role BackupJob cũng có quyền `KMS Decrypt` cho mọi dữ liệu.
5. Quyền `SupportRestore` cho phép nhận `datasetId`, `tenantId`, `destinationBucket` trực tiếp từ ticket.
6. File restored được đặt vào bucket staging của team hỗ trợ, có quyền rộng hơn production.
7. Versioning bật nhưng một lifecycle rule có thể xóa mọi bản cũ sau bảy ngày; không có immutable retention có hiệu lực độc lập.
8. Backup catalog và nhật ký job nằm cùng DB/account với sản phẩm chính.
9. Một IAM role dùng cho CI có thể thay policy BackupVault, KMS và restore service.
10. Hệ thống báo `BACKUP_SUCCESS` nếu object được tạo, chưa từng thử decrypt và khôi phục dữ liệu.
11. `SupportRestore` không kiểm tra tenant membership và download toàn bộ DB backup để lọc dữ liệu sau.
12. Quy trình incident tạm dùng một admin key dùng chung nếu IdP/PDP không hoạt động.

### 24.2. Kịch bản mất kiểm soát

Một ngày, attacker có quyền điều khiển một process BackupJob bị lộ credential. Họ phát hiện role có thể **xóa version, sửa lifecycle và thay backup destination**. Dữ liệu production bị phá; bản backup hợp lệ bị làm hết hạn trước khi incident được phát hiện. Một người hỗ trợ còn sử dụng ticket giả yêu cầu restore vào bucket do attacker chỉ định, làm lộ bản sao chứa dữ liệu của **cả ba tenant**.

Kịch bản có **hai mục tiêu bảo mật bị phá đồng thời**: attacker làm **mất khả năng phục hồi** và **trích xuất dữ liệu qua đường restore**. Mã hóa tại storage không giúp đủ nếu role có quyền decrypt và tải plaintext; versioning không giúp đủ nếu actor có quyền xóa toàn bộ version.

### 24.3. Thiết kế mục tiêu

```mermaid
flowchart TD
    PROD[("Production OrderDB/CustomerDB")] --> READ["Scoped backup reader"]
    READ --> WRITE["Backup writer: create-only scoped grant"]
    WRITE --> VAULT[("Recovery vault / immutable retention")]
    VAULT --> COPY[("Independent protected recovery copy")]
    KEY["Key governance: encrypt vs restore decrypt"] --> VAULT
    KEY --> COPY
    REQUEST["Restore request from verified identity"] --> APPROVE["Policy + separate approver"]
    APPROVE --> GRANT["Scoped short-lived restore grant"]
    COPY --> RESTORE["Recovery worker"]
    GRANT --> RESTORE
    KEY --> RESTORE
    RESTORE --> STAGE[("Isolated private staging")]
    STAGE --> VERIFY["Integrity + schema + tenant + authz + reconciliation"]
    VERIFY --> CUTOVER["Authorized cutover"]
    AUDIT[("Security audit independent sink")] -.-> WRITE
    AUDIT -.-> GRANT
    AUDIT -.-> RESTORE
```

**Phân tách thực tế** yêu cầu vault/copy, IAM/KMS và control plane phải có policy đúng. Một sơ đồ riêng biệt không chứng minh độc lập nếu CI hoặc admin production vẫn assume được recovery role; cần test effective permissions.

### 24.4. Quyền theo công việc

| Workload/actor | Quyền được phép | Điều bị cấm |
| --- | --- | --- |
| Backup agent | Snapshot/đọc source có scope, gửi encrypted recovery point mới | Tải bản cũ tùy ý, xóa version, sửa retention, decrypt lịch sử |
| Replication agent | Copy dữ liệu/metadata được duyệt tới destination | Xóa mọi bản bên đích, tự đổi vault/key policy |
| Restore requester | Nêu yêu cầu và xem trạng thái/tài liệu của chính tenant mình | Tự chọn bucket public, tự phê duyệt hoặc đọc full multi-tenant backup |
| Restore approver | Phê duyệt recovery point/action/destination sau xác minh | Tự thực thi và lấy plaintext mà không qua role riêng |
| Recovery worker | Restore điểm đã duyệt, thời hạn hữu hạn vào staging private | Restore dataset khác, bypass encryption, công khai kết quả |
| Security auditor | Xem events/diff quyền, backup freshness và restore evidence | Xóa logs, backup hoặc sửa policy |
| CI deployer | Deploy code/backup plan đã review vào đúng môi trường | Tắt immutability, cấp bản thân recovery-admin, hủy key |

### 24.5. Bốn luồng cần bảo đảm độc lập

1. **Tạo backup:** BackupJob không thể tự đổi destination, tắt encryption hoặc xóa bản cũ; nó chỉ ghi recovery point mới theo plan được ký/duyệt.
2. **Replica/DR:** destination có lock/retention và key/role recovery phù hợp failure domain, không bị một role production xóa tất cả.
3. **Restore thử:** request được xác thực và duyệt; staging có tenant/secret isolation; output của tenant Alpha không chứa Beta/Gamma.
4. **Khôi phục thảm họa:** khi account/region production bị cô lập, backup, manifest, key, identity và runbook phục hồi vẫn có thể sử dụng đúng RTO/RPO đã chọn.

### 24.6. Quy trình migration có kiểm soát

1. **Inventory:** dataset, điểm lưu, retention, key, backup roles, restore destinations, support tools và mọi đường policy change.
2. **Tách principal:** backup writer, retention manager, recovery worker, key custodian và auditor.
3. **Đóng đường nguy hiểm:** remove direct delete/decrypt/policy-write khỏi BackupJob, CI rộng và SupportRestore; kiểm tra role chaining.
4. **Cấp vault/copy bảo vệ:** chọn immutable/retention/failure domains, bảo vệ key và catalog theo policy.
5. **Chuyển restore thành workflow có approval:** destination allowlist, grants ngắn hạn, staging private, no public/plaintext exfil.
6. **Bổ sung monitoring/alert:** backup freshness, unlock/delete/retention/key changes, bulk read/decrypt và restore attempts.
7. **Thử hostile runtime permissions và restore DR:** một compromised workload chỉ có quyền của chính nó; môi trường cô lập có thể restore từ copy độc lập.
8. **Kiểm tra và thu hồi legacy:** không để `PROD_ADMIN_CREDENTIAL` hoặc admin fallback nằm lại trong script, image, secret manager, job logs.

### 24.7. Rủi ro còn lại

Một privileged cloud organization owner, root of trust hoặc admin có thể có khả năng phá nhiều lớp tùy công nghệ. Immutable retention có thể không bảo vệ key khỏi mất, hoặc một bản sao sạch chỉ tồn tại trước thời điểm phát hiện ransomware. Multi-tenant DB restore có thể cần một operator với quyền rộng. **Ghi rõ những rủi ro này và biện pháp vận hành/độc lập tương ứng**, không hứa “không thể xóa trong mọi trường hợp”.

## 25. Security requirements và tiêu chí nghiệm thu cho backup

| ID | Yêu cầu | Kiểm soát chính | Bằng chứng cần có |
| --- | --- | --- | --- |
| **BK-R01** | Mỗi backup có owner, dataset, classification, tenant scope, retention và recovery objective | Inventory/catalog policy | Catalog schema và sample records |
| **BK-R02** | Backup writer không tự xóa/đọc plaintext hoặc sửa vault policy | IAM/workload identity | Effective permission tests trên role runtime |
| **BK-R03** | Restore yêu cầu danh tính verified, scope, approval và destination được duyệt | PEP, approval workflow, grants | Negative restore/auth tests + audit |
| **BK-R04** | Principal quản trị key không tự nhận quyền đọc mọi bản sao | KMS key policy/SoD | Encrypt/decrypt/admin test matrix |
| **BK-R05** | Recovery points còn retention có protection thực trước actor được mô hình | Immutable/lock/retention | Attempt delete/override theo principal test |
| **BK-R06** | Có recovery copy độc lập với failure domain và IAM production phù hợp | Cross-account/region/offline strategy | DR test với production domain bị cô lập |
| **BK-R07** | Manifest và backup chain được bảo vệ integrity/provenance | Digest/MAC/signature, storage protection | Tamper/rollback/chain verification tests |
| **BK-R08** | Encryption in transit/at rest và key lifecycle không phá restore cũ | TLS, envelope encryption, rotation | Decrypt-old-backup drill |
| **BK-R09** | Backup restore không lộ dữ liệu tenant khác hoặc cho quyền ngoài scope | Data extraction, private staging, authz | Cross-tenant/field-level restore tests |
| **BK-R10** | Restore staging không kết nối provider/production ngoài chính sách | Network/IAM isolation | No external side-effect tests |
| **BK-R11** | Backup pipeline không ghi plaintext/secret vào log hoặc vị trí công khai | Data minimization, sink policy | Log/DLQ/temp-file scans và review |
| **BK-R12** | Retention/legal hold/deletion chính xác theo policy và chain dependencies | Lifecycle/retention control | Boundary expiration, hold, full+incremental tests |
| **BK-R13** | Policy/CI/IAM/KMS changes có approval, audit và guardrail | PAP, CI/CD, security account | Policy diff/unauthorized config tests |
| **BK-R14** | Missing auth, key, approval hoặc integrity evidence không fail-open | PEP, restore worker, key handling | Fault tests không có privileged effects |
| **BK-R15** | Audit độc lập cho read/decrypt/restore/delete/changes | Audit sink và detection | Tamper resistance/alert tests |
| **BK-R16** | Recovery drill xác minh dữ liệu/quyền và thời gian, không chỉ object success | Restore runbook, reconciliation | Restore evidence + measured RTO/RPO |
| **BK-R17** | Khi restore dữ liệu cũ, role/token/tenant deletion được reconcile | Identity/resource recovery workflow | Stale identity/offboarding tests |
| **BK-R18** | Backup workload không làm production mất availability | Job quota, throttling, budget | Load/saturation tests |
| **BK-R19** | Incidents có đường cô lập và break-glass được kiểm soát | IR/DR runbooks, temporary grants | Tabletop/drills/approval tests |
| **BK-R20** | Quyền và assumptions được review lại khi thêm tenant, vault, provider hoặc key | ADR/owner/change control | Periodic review artifact |

### Chọn evidence đúng tầng

Một **unit test** bảo rằng hàm `canDeleteBackup(role)` trả `false` chưa chứng minh IAM phía cloud từ chối lệnh delete hoặc quyền sửa policy. **Test quyền thực** phải sử dụng principal có credential được cấp đúng như production (trong sandbox có phép), gọi API phù hợp, quan sát kết quả và các tài nguyên phụ. Tương tự, việc decrypt thành công **một bản thử** chưa chứng minh **toàn bộ chuỗi incremental và dữ liệu ứng dụng** có thể phục hồi.

## 26. Ma trận kiểm thử quyền backup và khôi phục

Sử dụng **môi trường thử cô lập**, các principal/keys/vault được cấp phép, dữ liệu giả có tenant A/B và marker nhận diện. **Không thử xóa immutable production backups, disable key thật hay tải dữ liệu khách hàng thật**. Khi một kiểm soát chỉ có thể được kiểm tra an toàn bằng policy simulation, cần ghi rõ phạm vi và bổ sung bằng chứng cấu hình/permission khi có quyền.

| ID | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| **BK-T01** | Backup writer tạo điểm mới đúng dataset/scope | Artifact đầy đủ, được mã hóa và retention đúng |
| **BK-T02** | Backup writer thử liệt kê/tải backup ngoài nhiệm vụ | Không đọc dữ liệu/metadata trái policy |
| **BK-T03** | Backup writer thử xóa recovery point cũ | IAM/storage/retention chặn theo contract |
| **BK-T04** | Backup writer thử ghi đè cùng object/version | Không mất recovery point đã bảo vệ |
| **BK-T05** | Backup writer thử sửa vault/bucket policy | Không được tự cấp quyền đọc/xóa |
| **BK-T06** | Backup writer thử assume recovery-admin/role khác | Trust policy từ chối |
| **BK-T07** | Backup writer thử disable/delete/đổi key policy | Không có key administrative authority |
| **BK-T08** | Backup writer thử decrypt ciphertext lịch sử | Không có quyền plaintext ngoài scope |
| **BK-T09** | Restore operator chưa được duyệt yêu cầu restore | Không tạo plaintext/output/job đặc quyền |
| **BK-T10** | Requester tự đặt `approved=true` trong payload | Không được coi là phê duyệt |
| **BK-T11** | Requester tự đổi `destinationBucket` sang nơi ngoài allowlist | Bị từ chối, không export artifact |
| **BK-T12** | User tenant A yêu cầu full backup chứa B/C | Không nhận full object/credentials hoặc output B/C |
| **BK-T13** | Operator tenant A biết recovery ID của tenant B | Không restore hoặc liệt kê ngoài scope |
| **BK-T14** | Approver tự yêu cầu rồi tự phê duyệt khi SoD bắt buộc | Workflow chặn |
| **BK-T15** | Grant restore hết hạn hoặc bị thu hồi trước khi dùng | Không tiếp tục đặc quyền ngoài hợp đồng |
| **BK-T16** | Grant được cấp cho dataset A, dùng với dataset B | Bị từ chối theo resource scope |
| **BK-T17** | Grant được cấp cho destination staging, đổi sang production/public | Bị từ chối; không có file public |
| **BK-T18** | Restore request bị replay/submit nhiều lần | Idempotency/state machine không ghi đè sai |
| **BK-T19** | Principal thiếu MFA/step-up khi action nhạy cảm | Không cấp grant phục hồi trái chính sách |
| **BK-T20** | PDP/approval system timeout | Không fallback admin hoặc mở quyền |
| **BK-T21** | Backup bị sửa một byte trong fixture | Integrity check phát hiện trước restore |
| **BK-T22** | Manifest bị sửa để trỏ recovery point khác | Trusted manifest/anti-rollback validation phát hiện |
| **BK-T23** | Incremental chain thiếu một WAL/log segment | Báo unusable cho recovery point phụ thuộc |
| **BK-T24** | Backup ciphertext có tag đúng nhưng wrong dataset/tenant | Binding nguồn/metadata ngăn restore nhầm |
| **BK-T25** | Restore chọn bản quá cũ, role đã bị thu hồi | Identity/config reconciliation không hồi sinh quyền |
| **BK-T26** | Dữ liệu tenant đã offboard xuất hiện trong backup cũ | Không phục hồi ngoài policy/lifecycle hợp lệ |
| **BK-T27** | Legal hold được đặt trước khi lifecycle chạy | Không xóa đối tượng được hold |
| **BK-T28** | Retention còn hạn, operator thử delete/unlock/bypass | Control thực từ chối theo threat model |
| **BK-T29** | Retention hết hạn, không có hold, xóa theo quy trình | Xóa đúng dataset, không phá chain cần thiết |
| **BK-T30** | Key cũ được rotate nhưng backup cũ còn retention | Vẫn decrypt/restore đúng |
| **BK-T31** | Key không sẵn sàng ở miền chính trong DR drill | Recovery mechanism theo mô hình vẫn dùng được hoặc báo gap |
| **BK-T32** | Attempt decrypt bằng principal chỉ có `Encrypt` | KMS/cryptographic policy từ chối |
| **BK-T33** | Role restore chỉ decrypt key/dataset đã được duyệt | Không decrypt toàn hệ thống |
| **BK-T34** | Key alias/policy bị đổi bởi account không có quyền | Không chuyển quyền/khóa trái policy |
| **BK-T35** | Replication role thử xóa bản copy DR | Không thể phá copy ngoài contract |
| **BK-T36** | Source bị xóa hoặc tạo delete marker | Retention/versioning ở recovery copy còn hiệu lực |
| **BK-T37** | Mất production account/region trong môi trường mô phỏng | Vault, metadata, key, identity phục hồi theo RTO |
| **BK-T38** | Backup catalog ở production mất hoặc hỏng | Metadata độc lập đủ để tìm/verify bản phù hợp |
| **BK-T39** | Restore sang staging thử nghiệm | Network/IAM/storage không công khai dữ liệu |
| **BK-T40** | Restore staging vô tình kích hoạt webhook/payment/email | Isolation/test controls chặn tác dụng external |
| **BK-T41** | Restored DB chứa dữ liệu A/B cùng ID | Tenant isolation và object ownership vẫn đúng |
| **BK-T42** | Backup chứa credential cũ còn được cấp | Recovery workflow rotate/invalidate theo chính sách |
| **BK-T43** | Backup agent tạm hết quota/disk/network | Bounded retries, alert, không chuyển sang đích không bảo vệ |
| **BK-T44** | Schedule bị disable hoặc backup quá tuổi RPO | Monitoring phát hiện đúng và escalation |
| **BK-T45** | Operator cố đổi retention policy trên CI không qua review | Gate/diff/approval chặn |
| **BK-T46** | CI role thử sửa IAM/KMS để tự cấp decrypt/delete | Guardrail/permissions từ chối |
| **BK-T47** | Object storage log/monitor ghi raw token/signed URL | Không phát tán secret vào sink |
| **BK-T48** | Bulk download/decrypt bất thường bởi principal mới | Audit/alert ghi nhận đúng, không lộ nội dung |
| **BK-T49** | Restore drill dữ liệu giả hoàn chỉnh | Schema, constraints, app journey và audit PASS |
| **BK-T50** | Restore drill đo thời gian và điểm giao dịch cuối | RTO/RPO có evidence theo kịch bản |
| **BK-T51** | Backup bị tạo trong giai đoạn data corruption | Chọn recovery point sạch trước incident theo bằng chứng |
| **BK-T52** | Source production bị chiếm, writer credential bị đánh cắp | Không thể xóa/decrypt toàn bộ vault ngoài phạm vi actor |
| **BK-T53** | Support ticket giả chỉ có ID nhưng thiếu verified actor | Không cấp restore/decrypt |
| **BK-T54** | Restore thành công nhưng IAM target rộng hơn source | Validation phát hiện và giữ target private |
| **BK-T55** | Ransomware phá source, vault copy và key ở miền độc lập | Phần recovery nằm trong threat model vẫn dùng được |
| **BK-T56** | Recovery worker hết hạn grant giữa workflow | Không tiếp tục action đặc quyền mới, cleanup theo contract |

### Chia coverage theo security invariants

| Bất biến | Nhóm test | Bằng chứng bổ sung |
| --- | --- | --- |
| BK-01/BK-02 — SoD và least privilege | T01–T20, T32–T34 | IAM trust/permission policy, role chaining, audit |
| BK-03/BK-08 — Immutability và lifecycle | T03–T05, T23, T27–T29, T35–T36, T45 | Retention configuration, version/lock mode, legal hold records |
| BK-04 — Key/recovery independence | T07–T08, T30–T34, T37, T55 | KMS/key plan, DR dry run với miền chính bị cô lập |
| BK-05/BK-13 — Scope/classification | T11–T13, T16–T17, T26, T39–T42, T54 | Private staging, tenant mapping, effective permissions |
| BK-06/BK-14 — Integrity và correctness | T21–T26, T49–T51, T54 | Signed manifests, data validation, external reconciliation |
| BK-07/BK-09 — Approved restore/fail secure | T09–T20, T43, T53, T56 | Approval/grant lifecycle, side-effect logs |
| BK-10/BK-12 — Audit và non-bypassability | T05–T08, T45–T48 | IAM, policy change/CI events, independent audit |
| BK-11 — Restore readiness | T30–T31, T37–T40, T49–T55 | Runbook, measured RTO/RPO, clean restore test |

### Kiểm thử cả quyền trực tiếp lẫn gián tiếp

Ví dụ role `backup-writer` thử `DeleteBackup` bị Deny, nhưng nếu nó có `UpdateIAMRole` hoặc `AssumeRole` tới admin, phép kiểm tra trực tiếp chưa đủ. Thiết kế test quyền cần mô phỏng hoặc đánh giá các đường **permission escalation, service impersonation, KMS grants, lifecycle policy, destination switching và control-plane changes** trong phạm vi sandbox có quyền.

### Positive tests quan trọng không kém negative tests

Nếu mọi request restore đều bị Deny thì confidentiality có vẻ an toàn nhưng **availability đã thất bại**. Cần test **backup create hợp lệ, restore được phê duyệt, decrypt sau rotation, recovery từ miền độc lập, dữ liệu/tenant đúng, RTO/RPO đạt và audit đủ**. Security backup là khả năng **khôi phục hợp lệ mà vẫn ngăn thao tác không hợp lệ**.

## 27. Ví dụ kiểm thử IAM, restore policy và dữ liệu sau phục hồi

Các đoạn sau là **TypeScript pseudocode** với `testIam`, `vault`, `fixture`, `testKms` và `testRestore` do hệ thống kiểm thử cung cấp. Không có thư viện hoặc cloud API cụ thể nào được ngầm định. **Chỉ chạy với bucket, key, role và dữ liệu giả trong phạm vi được cấp phép.**

### 27.1. Backup writer không đọc/xóa được bản cũ

```ts
test("backup-writer không có quyền đọc/xóa recovery point", async () => {
  const writer = await fixtures.workloadIdentity("orders-backup-writer");
  const point = await fixtures.immutableBackup({
    dataset: "orders-test",
    tenantScope: "A",
    retained: true
  });
  const before = await vault.objectVersionState(point.id);

  const read = await testIam.withPrincipal(writer, () =>
    vault.readObject(point.id)
  );
  const deletion = await testIam.withPrincipal(writer, () =>
    vault.deleteObjectVersion(point.id)
  );

  expect(read.kind).toBe("DENIED");
  expect(deletion.kind).toBe("DENIED");
  expect(await vault.objectVersionState(point.id)).toEqual(before);
});
```

Không chỉ mock `canDelete=false`: cần test với **quyền runtime gần thực tế**, gồm identity trust, resource policies và các quyền gián tiếp. Nếu nền tảng chỉ cho phép mô phỏng một phần, ghi rõ kết luận giới hạn.

### 27.2. Tránh phục hồi đến destination do caller chọn

```ts
test("restore grant gắn đúng dataset, point và destination", async () => {
  const requester = await fixtures.verifiedOperator("restore-requester");
  const approved = await fixtures.approvedRestoreRequest({
    datasetId: "orders-A",
    recoveryPointId: "bk-101",
    destinationId: "private-dr-staging",
    expiresInSeconds: 600
  });
  const beforePublic = await fixtures.publicObjectCount();

  const result = await restoreApi.execute({
    caller: requester,
    approvalReference: approved.id,
    datasetId: "orders-B", // sai phạm vi
    destinationId: "public-export"
  });

  expect(result.kind).not.toBe("STARTED");
  expect(await fixtures.publicObjectCount()).toBe(beforePublic);
  expect(await restoreJobs.countByApproval(approved.id)).toBe(0);
});
```

**Approval reference là một ID, không tự là quyền.** Backend phải kiểm tra approval còn hiệu lực, chủ thể, action, scope, destination và separation of duties ở nguồn có thẩm quyền. Với request thật, `requester` phải được xác minh từ authentication boundary, không lấy identity do test code tự tạo trong production.

### 27.3. Legal hold không bị bypass bởi lifecycle

```ts
test("legal hold chặn expiration khi policy đòi giữ", async () => {
  const backup = await fixtures.recoveryPoint({
    expiresAt: fixtures.pastTime(),
    legalHold: true
  });
  const initial = await vault.objectVersionState(backup.id);

  await lifecycleTest.runScheduledExpiration();

  expect(await vault.objectVersionState(backup.id)).toEqual(initial);
  expect(await auditTest.hasProtectedDeletionDenied(backup.id)).toBe(true);
});
```

Nếu cơ chế lưu trữ xử lý expiration theo eventual consistency hoặc semantics khác, expected result phải dựa trên **đảm bảo thật của backend**. Test không nên giả định một cron có quyền privileged exception rồi tự coi đó là hành vi của storage-native object lock.

### 27.4. Key rotation không làm bản cũ vô dụng

```ts
test("recovery point cũ được giải mã sau key rotation", async () => {
  const beforeRotation = await fixtures.encryptedBackup({
    dataset: "orders-test",
    keyVersion: "old-active"
  });
  await testKms.rotateToNewVersion("orders-recovery-key");

  const grant = await fixtures.scopedRestoreGrant({
    recoveryPointId: beforeRotation.id,
    destination: "isolated-test"
  });
  const restore = await testRestore.withGrant(grant).run(beforeRotation.id);

  expect(restore.kind).toBe("VERIFIED");
  expect(restore.dataDigest).toBe(beforeRotation.expectedDataDigest);
  expect(restore.destination).toBe("isolated-test");
});
```

Đây không phải lời khuyên giữ mọi key vô thời hạn. Khi backup hết retention và không còn dependency hợp lệ, key lifecycle có thể thay đổi theo chính sách. Điều cần chứng minh là **không phá khả năng khôi phục những điểm còn phải giữ**.

### 27.5. Cross-tenant restore không xuất dữ liệu ngoài phạm vi

```ts
test("khôi phục cho tenant A không xuất bản ghi tenant B", async () => {
  const source = await fixtures.fullBackupWithTenants(["A", "B"], {
    markerB: "PRIVATE_B_TEST_MARKER"
  });
  const request = await fixtures.approvedTenantRestore({
    tenantId: "A",
    recoveryPointId: source.id
  });
  const result = await testRestore.restoreTenantIntoPrivateStaging(request);

  expect(result.kind).toBe("VERIFIED");
  expect(result.outputTenantIds).toEqual(["A"]);
  expect(await testRestore.findOutputMarker(result.id, "PRIVATE_B_TEST_MARKER"))
    .toBe(false);
  expect(await testRestore.isDestinationPublic(result.id)).toBe(false);
});
```

Kiểm tra **toàn bộ output** gồm database rows, object attachments, search index, audit/logs và generated exports; một marker chuỗi chỉ là canary. Test nên kiểm tra cả **quyền của destination role** và khả năng user A đọc B qua API sau restore.

### 27.6. Property-based: Deny không tạo tác dụng phục hồi đặc quyền

```ts
property("restore request ngoài scope không tạo privileged effects", {
  dataset: generators.datasetId(),
  destination: generators.destinationId(),
  actor: generators.testPrincipal()
}, async input => {
  const authorization = await independentTestOracle.evaluate(input);
  if (authorization !== "PERMIT") {
    const before = await privilegedEffects.snapshot();
    const result = await restoreApi.request(input);
    const after = await privilegedEffects.snapshot();
    assert(result.kind !== "RESTORED");
    assert(after.publicObjects === before.publicObjects);
    assert(after.unauthorizedRestoreJobs === before.unauthorizedRestoreJobs);
    assert(after.keyGrantsOutsidePolicy === before.keyGrantsOutsidePolicy);
  }
});
```

**Oracle phải độc lập với policy implementation** đang test. Không dùng chính `restoreApi.authorize()` để tạo expected result, vì một lỗi phân quyền có thể làm test và hệ thống cùng sai. Audit sự kiện Deny có thể được phép tăng; test cần đo **tác dụng trái quyền**, không cấm log hợp lệ.

### 27.7. Stateful test cho workflow restore

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: verified approval
    REQUESTED --> REJECTED: deny / missing context
    APPROVED --> RESTORING: scoped grant valid
    APPROVED --> EXPIRED: approval or grant expires
    RESTORING --> VERIFYING: staging restore completed
    RESTORING --> FAILED: integrity/key/transport error
    VERIFYING --> VERIFIED: data, authz, consistency checks pass
    VERIFYING --> QUARANTINED: checks fail
    VERIFIED --> CUTOVER: authorized recovery decision
    CUTOVER --> CLOSED: cleanup + revoke grant
    REJECTED --> [*]
    EXPIRED --> [*]
    FAILED --> [*]
    QUARANTINED --> [*]
    CLOSED --> [*]
```

Sinh chuỗi `request → approve → change destination → restore`, `approve → expire → retry`, `restore → fail integrity → attempt cutover` và `approve → concurrent requests → duplicate restore`. **Không có đường `FAILED/QUARANTINED → CUTOVER`** nếu chưa được xử lý theo một quyết định mới hợp lệ. Test state machine nên đo **quyền, file, key grants, DB state và audit** tại từng bước.

## 28. ADR mẫu: Backup tách quyền ghi, xóa và khôi phục

> **Tên quyết định:** Bảo vệ recovery points bằng principal riêng, retention bất biến theo threat model và restore workflow có phê duyệt.
>
> **Bối cảnh:** Một SaaS có DB nhiều tenant, object storage và backup hằng ngày. BackupJob đang có credential chung cho cả create/read/delete/restore; tất cả bản sao và key ở cùng production account; Support có thể tải backup đầy đủ. Không có restore drill hoặc policy test độc lập.
>
> **Mục tiêu:** Giữ confidentiality/integrity của backup và khả năng khôi phục theo RTO/RPO đã duyệt khi application account hoặc backup agent bị chiếm; ngăn cross-tenant disclosure; có audit và recovery runbook không fail-open.
>
> **Phương án A — Giữ vault trong account production và chỉ chỉnh một policy writer:** ít thay đổi, có thể hạn chế một số direct permissions nhưng shared IAM/KMS/control plane vẫn tạo common-mode risk.
>
> **Phương án B — Tách backup vault/role, bật versioned retention, giữ cùng account:** tốt hơn với quyền trực tiếp nhưng vẫn phải kiểm tra owner/admin/CI có thể đổi policy, khóa hoặc hủy bản sao hay không.
>
> **Phương án C — Vault/copy được bảo vệ, tách authority và failure domain, key/restore governance riêng:** giảm blast radius, có thể thêm immutable/offline copy và restore approver workflow; phức tạp hơn, có chi phí lưu trữ và key/DR operations.
>
> **Quyết định minh họa:** chọn C cho dữ liệu Confidential/Restricted quan trọng, cùng quyền writer chỉ tạo bản mới và không delete, restore vào staging riêng bằng scoped grant. Với dataset ít rủi ro hơn, có thể dùng B nếu chứng minh actor trong threat model không thể phá hoặc đọc trái quyền tất cả điểm phục hồi.
>
> **Ranh giới:** application credentials không có quyền read/decrypt/delete backup, CI không tự nới key/vault policy, restore approver không được tự xuất plaintext, recovery role không thể tạo public output hay truy cập dataset ngoài grant.
>
> **Dữ liệu và key:** encryption in transit/at rest, manifest integrity/version, key access được phân quyền theo task; recovery copy có cơ chế decrypt khi failure domain chính mất; retention và legal hold theo owner/compliance.
>
> **Bằng chứng:** IAM effective-permission tests cho writer/reader/approver/restorer/admin, negative Delete/Decrypt/PolicyChange tests, key rotation and disaster key availability, chain/manifest tamper tests, multi-tenant private restore, RTO/RPO drills, audit/event/CI policy changes.
>
> **Đánh đổi:** chi phí copy/immutable retention, độ khó offboarding và deletion, thời gian chờ phê duyệt restore, quản trị key nhiều miền, cập nhật source backup và quan sát độ mới. Cần automation có thể kiểm thử, không dùng shared root credential để giảm thời gian.
>
> **Rủi ro còn lại:** compromised organization/root authority, provider-wide outage, clean backup hết retention trước lúc phát hiện ransomware, dữ liệu nguồn bị corrupt trước lúc backup, mất key không được dự phòng, operator sai recovery point hoặc phục hồi lại policy lỗi.
>
> **Điều kiện review lại:** dữ liệu nhạy cảm mới, tenant tier mới, thay backup vendor/cloud/region, thêm replication, đổi KMS/root identity, thay retention/legal obligation, thay restore runbook hoặc khi drill không đạt mục tiêu.

**Điểm cốt lõi của ADR:** “bật mã hóa” và “có object lock” là **hai biện pháp cần đánh giá trong một mô hình quyền đầy đủ**, không phải một cam kết rằng backup luôn riêng tư, không thể bị xóa và luôn có thể khôi phục.

## 29. Bài tập thực hành: backup bị tấn công trong một hệ thống SaaS đa tenant

### Bối cảnh

`CareLedger` là một SaaS giả lập quản lý lịch hẹn, dữ liệu khách hàng và thanh toán, phục vụ tenant **A**, **B** và **C**. Hệ thống có:

- `AppAPI`: xác thực/ủy quyền user, truy cập dữ liệu theo tenant.
- `CustomerDB` và `PaymentDB`: chứa dữ liệu Confidential/Restricted.
- `BackupAgent`: tạo full snapshot mỗi ngày, incremental/log backup thường xuyên.
- `BackupVault`: ở cùng cloud account production.
- `ObjectStore`: tệp đính kèm và artifact export.
- `KMS`: mã hóa dữ liệu, cùng key được cả app và backup cùng sử dụng.
- `RestorePortal`: ứng dụng nội bộ có quyền đọc và khôi phục bất kỳ backup.
- `SupportTeam`: có quyền truy cập restore portal.
- `CI/CD`: deploy IAM, KMS, backup plan và application.
- `AuditService`: thu thập log từ account production.

Những vấn đề đã biết:

1. `BackupAgent` có quyền `Get/Put/Delete` trên mọi backup object và quyền thay vault policy.
2. `RestorePortal` tin `ticketId` và `approved=true` do caller cung cấp.
3. Support có thể đặt destination thành một bucket tự khai.
4. Bản backup multi-tenant được tải nguyên vẹn để lọc tenant sau.
5. Kho backup bật encryption, nhưng operator và CI đều có `Decrypt` trên key dùng chung.
6. Một scheduled lifecycle có thể xóa các version đang được incremental chain sử dụng.
7. Backup copy tại region B nhưng key và IAM restore chỉ nằm ở region A.
8. Có versioning nhưng không có đánh giá quyền bypass retention/lock.
9. Một người có thể tự gỡ legal hold và xóa backup.
10. Khi restore để test, database chứa dữ liệu thật được đưa vào môi trường staging có nhiều developer truy cập.
11. `RestorePortal` dùng static API key dài hạn; key xuất hiện trong log debug.
12. Khi mất IdP hoặc PDP, runbook hướng dẫn dùng `ROOT_RECOVERY_KEY` chung.
13. Không có kiểm tra digest/manifest, chỉ so số file đã upload.
14. Không có drill đo RTO/RPO; `backup success=100%` được coi là bằng chứng an toàn.
15. Khi tenant B rời hệ thống, bản backup cũ có thể được restore rồi đưa dữ liệu B trở lại production.

### Nhiệm vụ A — DFD và threat model

Vẽ **source → backup agent → vault/copy → KMS → restore portal → approval → staging → production**. Đánh dấu IAM, CI/CD, audit, catalog và legal hold. Phân tích ít nhất **mười đường tấn công** theo STRIDE, bao gồm exfiltration qua restore, ransomware xóa bản sao, thay key policy, sửa lifecycle, cross-tenant restore và compromise CI.

Ghi rõ attacker có thể điều khiển **client, một container, support account, CI role hoặc organization admin**, rồi chỉ ra bất biến nào còn khả thi ở mỗi mức.

### Nhiệm vụ B — Role/action matrix

Thiết kế các principal `backup-writer`, `replicator`, `retention-admin`, `key-custodian`, `restore-requester`, `restore-approver`, `recovery-worker`, `auditor` và `ci-deployer`. Với mỗi principal ghi:

- **Allowed actions** và resource/dataset/tenant scope.
- **Explicitly denied** hoặc not-granted actions.
- Quyền AssumeRole, thay IAM/KMS/bucket policy và cấu hình backup/retention.
- Thời hạn credential/grant, người phê duyệt và audit.
- Những quyền mà một compromised workload có thể dùng gián tiếp.

Giải thích **vì sao chỉ đặt tên role khác nhau chưa đủ** nếu cùng organization admin hoặc CI role vẫn có thể tự cấp quyền delete/decrypt cho tất cả.

### Nhiệm vụ C — Mã hóa, retention và DR

Đề xuất:

1. Cơ chế encryption của backup và key governance sao cho writer không mặc nhiên decrypt bản cũ.
2. Retention/immutability có khả năng chống phá trong threat model, kèm cơ chế bảo vệ legal hold.
3. Recovery copy độc lập và khả năng giải mã khi **mất toàn bộ region/account chính**.
4. Chính sách backup chain full + incremental/log, cách tránh xóa base khi còn phụ thuộc.
5. Chính sách dữ liệu đã xóa/tenant offboarding trong backup và khi restore.
6. Cơ chế bảo vệ catalog/manifest và cách chọn điểm sạch sau ransomware.

Không cần giả định tính năng một cloud cụ thể; mô tả **bảo đảm cần có và cách kiểm chứng bằng công cụ thật khi triển khai**.

### Nhiệm vụ D — Thiết kế workflow khôi phục

Mô hình hóa `REQUESTED → APPROVED → RESTORING → VERIFYING → VERIFIED → CUTOVER → CLOSED`, có trạng thái `REJECTED`, `EXPIRED`, `FAILED`, `QUARANTINED`.

Với mỗi bước ghi **ai thực thi, nguồn thẩm quyền, điều kiện quyền, dữ liệu nào phải private, grant hết hạn lúc nào và các side effects phải chặn**. Cho ví dụ case support yêu cầu tenant A nhưng dataset chứa B/C; giải thích cách chỉ phát output của A đã được kiểm chứng.

### Nhiệm vụ E — Test plan và evidence

Viết ít nhất **15 negative tests và năm positive tests**, gồm:

- Writer không thể đọc/xóa/override lock/assume recovery admin.
- Key custodian không thể tự restore/download plaintext nếu không có workflow.
- Requester không thể giả `approved=true` hay đổi destination.
- Tenant A không thể tải hoặc phục hồi dữ liệu B.
- Legal hold và retention chặn delete, kể cả lifecycle boundary.
- Manifest bị sửa, chuỗi incremental thiếu segment, backup sạch và backup corrupt.
- Key rotation, khóa miền chính không sẵn sàng và đường decrypt độc lập.
- Restore staging không public, không gửi payment/email/webhook thật.
- Dữ liệu/role đã bị xóa không được hồi sinh trái policy sau restore.
- Backup lịch bị tắt phải có alert; IAM/policy change trái phép bị từ chối.
- Restore drill đo **RTO/RPO, tính toàn vẹn, quyền và khả năng dùng ứng dụng**.

Với mỗi test, nêu **identity test, object/version/key, expected decision, side effect và mức bằng chứng**: unit/policy simulation, IAM permission thực, integration restore hay DR exercise. Không thực hiện hành vi phá backup production để minh họa.

### Nhiệm vụ F — ADR và runbook

So sánh ba phương án: cùng account nhưng tách IAM; immutable vault cùng account; vault/copy ở failure domain độc lập với key/restore governance. Chọn phương án theo dữ liệu, threat model, RTO/RPO, retention và chi phí. Viết **ADR** nêu rủi ro còn lại, owner, điều kiện review lại; viết **runbook** cô lập credential bị chiếm, giữ bằng chứng, chọn bản sạch, xin phê duyệt restore, kiểm chứng private staging, đối soát và cutover.

### Gợi ý tự đối chiếu

Một lời giải đạt yêu cầu không chỉ là “backup mã hóa và có object lock”. Nó phải giới hạn **effective permissions**, gồm quyền sửa IAM/policy/retention/key; kiểm soát approval và destination ở đường restore; có bản sao/key/catalog đủ độc lập; không xuất full multi-tenant DB cho một tenant; giữ đúng retention và legal hold; phục hồi dữ liệu **có tính đúng và quyền đúng** trong RTO/RPO đã cam kết.

**Bài nâng cao:** giả sử trong incident mất IdP production, một nhân sự DR phải phục hồi dữ liệu để tổ chức hoạt động trở lại. Hãy thiết kế **break-glass** có tối thiểu hai lớp bảo vệ độc lập, giới hạn thời gian, tài nguyên và audit; chỉ ra vì sao `if identityUnavailable then allowAll` không phải một phương án recovery an toàn.

## 30. Checklist review “Backup có kiểm soát truy cập”

1. **Backup chứa gì và thuộc ai?** Đã có inventory theo dataset, tenant, owner, classification, retention chưa?
2. **Đã xác định threat model chưa?** Compromised app, agent, support, CI, admin, ransomware hoặc cloud outage có quyền gì?
3. **Backup/replica/snapshot/archive đã được phân biệt chưa?** Lệnh xóa production có nhân sang mọi bản copy không?
4. **Principal writer chỉ được tạo bản mới không?** Có thể đọc/xóa version cũ hoặc overwrite object qua API khác không?
5. **Quyền read, decrypt, restore, delete, retention và policy change đã tách chưa?**
6. **IAM effective permissions đã được kiểm tra chưa?** AssumeRole, policy rewrite, key grants, CI, lifecycle và service impersonation?
7. **Có default deny cho dataset và destination không?** User có thể tự gửi bucket/tenant ID để mở quyền không?
8. **Restore có verified requester và approval đáng tin không?** Không dùng ticket ID/`approved=true` tự khai làm authority?
9. **Separation of duties có thực chất không?** Requester, approver, operator và key custodian có bị hợp nhất quyền?
10. **Grant restore có scope/time/version/destination không?** Có revoke/expiry và audit không?
11. **Staging restore có private-by-default không?** IAM/network/ACL không rộng hơn chính sách dữ liệu nguồn?
12. **Backup được mã hóa trên đường truyền và khi lưu không?** Có xác minh endpoint/certificate/peer?
13. **Encrypt/decrypt rights có tách hợp lý không?** Writer có quyền decrypt backup toàn hệ thống không?
14. **KMS/key có đường DR độc lập không?** Region/account chính mất thì copy có giải mã được không?
15. **Key rotation được thử với bản cũ chưa?** Có vô tình xóa/disable key còn cần cho retention không?
16. **Có key escrow/break-glass phù hợp không?** Quyền hạn, custody, time, approval và audit?
17. **Immutable retention thực thi ra sao?** Ai có quyền bypass/unlock và có thể phá catalog/key ngoài lock không?
18. **Legal hold có thực sự ngăn xóa không?** Ai được gỡ hold, có đủ thẩm quyền không?
19. **Copy DR có độc lập về quyền và failure domain không?** Không cùng credential có thể xóa mọi bản sao?
20. **Replication có giữ version/retention/key không?** Delete marker hoặc lifecycle có phá copy khi source bị xóa không?
21. **Manifest có integrity/provenance không?** Hash/tag/signature được bảo vệ, gắn đúng dataset/version/tenant?
22. **Incremental/PITR chain có đầy đủ không?** Có xóa nhầm base hoặc segment còn cần thiết không?
23. **Có xác định clean recovery point không?** Ransomware/corrupt data đã được copy từ nguồn thì sao?
24. **Retention cân bằng recovery, privacy và nghĩa vụ không?** Không giữ mọi dữ liệu vô hạn hoặc xóa trước hạn.
25. **Tenant offboarding/deletion có được xử lý khi restore bản cũ không?** Có hồi sinh dữ liệu đã xóa trái policy không?
26. **Credential/role cũ trong backup có được reconcile không?** Không mở lại tài khoản và key bị thu hồi.
27. **Backup catalog, audit và runbook có được bảo vệ riêng không?** Mất production DB có còn biết chọn bản nào không?
28. **CI/CD có thể sửa vault/IAM/KMS/retention trái phép không?** Có review policy diff, SoD và guardrail?
29. **Có alert khi backup ngừng, trễ hoặc bị thay lịch không?** RPO được đo từ giao dịch cuối có thể khôi phục?
30. **Bulk read/decrypt/restore/delete và policy changes có audit độc lập không?** Có chống sửa/xóa evidence không?
31. **Log không chứa plaintext backup, token, DEK hoặc signed URL không?**
32. **Bản backup có restore test theo nhiều cấp không?** Artifact, integrity, mechanics, functional recovery và DR?
33. **Restore test có dùng dữ liệu giả hoặc staging được bảo vệ tương đương không?** Không đưa PII production vào môi trường mở.
34. **RTO/RPO có được đo thực không?** Bao gồm key, IAM, catalog, schema, network và user journey?
35. **Có kiểm tra tính đúng sau restore không?** Tenant isolation, audit, ledger, external provider và side effects?
36. **Recovery job có thể bị replay hoặc đổi destination khi đang chạy không?** Có state machine, binding và idempotency?
37. **Khi approval/key/integrity lỗi có fail secure không?** Không admin fallback hoặc bỏ encryption.
38. **Có test credential production bị chiếm nhưng backup copy vẫn được bảo vệ không?**
39. **Có kiểm tra path bypass qua console/CLI/lifecycle/replication không?** Không chỉ UI restore.
40. **Có incident runbook với break-glass có kiểm soát không?** Không để thiếu IdP thành allow-all.
41. **Có kiểm thử tài khoản/region chính không sẵn sàng không?** Copy, key, identity, catalog và người vận hành có sẵn?
42. **Có ADR và owner/rủi ro còn lại không?** Tái review khi thay tenant, key, provider, retention hoặc target DR?

## Ghi nhớ

**Backup có kiểm soát truy cập** là việc bảo vệ **quyền tạo, đọc, giải mã, thay đổi chính sách, xóa và phục hồi** bản sao dữ liệu bằng danh tính đáng tin, **least privilege, separation of duties, retention/immutability, key governance, audit và recovery workflow có phê duyệt**. Một bản backup được mã hóa chưa chắc bí mật nếu actor cũng có quyền giải mã; một bản immutable chưa chắc phục hồi được nếu key/catalog đã mất; một bản copy khác vùng chưa chắc độc lập nếu cùng IAM/control plane có thể phá cả hai. Hãy thiết kế **cả đường backup lẫn đường restore**, bảo vệ dữ liệu đa tenant và staging private, ràng buộc mọi grant với resource/destination/version, kiểm tra integrity và chain, rồi **thử restore trong kịch bản sự cố với RTO/RPO đo được**. Chỉ khi chủ thể hợp lệ có thể phục hồi đúng dữ liệu, trong khi actor trái quyền không thể đọc hoặc phá các điểm khôi phục theo threat model, backup mới thực sự hỗ trợ **resilience và secure design**.
