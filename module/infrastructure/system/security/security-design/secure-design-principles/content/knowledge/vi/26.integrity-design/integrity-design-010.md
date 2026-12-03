# Khôi phục dữ liệu mà không phá integrity

> **Chương:** Integrity design  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Mục tiêu của module:** Vận dụng nguyên tắc thiết kế an toàn như **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu** và **xử lý lỗi theo hướng bảo vệ hệ thống**; thực hành xác định **ranh giới tin cậy**, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai.  
> **Trọng tâm bài:** Thiết kế quá trình khôi phục dữ liệu sau sự cố, lỗi ứng dụng hoặc tấn công sao cho **khôi phục được dữ liệu hợp lệ mà không tạo dữ liệu sai, tái cấp quyền, phát lại side effect hoặc làm mất dấu vết**.

## 1. Tình huống mở đầu: restore thành công nhưng tài khoản và giao dịch sai

Một SaaS xử lý đơn hàng, thanh toán và báo cáo cho nhiều khách hàng. Lúc 10:00, một lỗi triển khai chạy lệnh cập nhật sai khiến trạng thái đơn hàng của tenant A bị thay đổi hàng loạt. Đội vận hành có bản sao lưu database lúc 09:00 và quyết định restore toàn bộ production về thời điểm đó.

Lệnh phục hồi kết thúc không lỗi; checksum backup đúng; database khởi động và API trả HTTP 200. Nhưng sau khi mở hệ thống, xảy ra những vấn đề:

- Một khoản hoàn tiền đã gửi tới nhà cung cấp thanh toán lúc 09:40 **vẫn đã thực hiện ở hệ thống ngoài**, trong khi database được đưa về trạng thái chưa hoàn tiền.
- Một user bị thu hồi quyền lúc 09:30 lại có role `tenant-admin` từ bản backup 09:00.
- Hai tác vụ xuất báo cáo đã hoàn thành lại xuất hiện trong queue ở trạng thái `PENDING` và worker gửi file thêm lần nữa.
- Metadata của object storage và database không ở cùng mốc, khiến report chỉ tới một object đã bị xóa hoặc tới object sai phiên bản.
- Bản sao search index mới hơn database được phục hồi tiếp tục hiển thị tiêu đề báo cáo không còn đúng quyền.
- Audit log cho biết ai đã thu hồi quyền và gửi thanh toán **không được giữ liên tục** khi database chính bị đưa về quá khứ.

**Restore database không đồng nghĩa restore trạng thái hệ thống đúng.** Phải tách **khôi phục byte**, **khôi phục ràng buộc logic**, **khôi phục state machine nghiệp vụ**, **quyền và dữ liệu hiện hành**, **tác động ngoài hệ thống**, cùng **nguồn gốc bằng chứng**.

Một quy trình an toàn cần trả lời trước khi thao tác:

1. **Khôi phục cái gì?** Một bảng, một tenant, một document version, một giao dịch hay cả hệ thống.
2. **Khôi phục về lúc nào?** Bản snapshot, mốc log/WAL, event sequence hoặc version đã chứng minh đáng tin.
3. **Giữ lại cái gì xảy ra sau mốc đó?** Payments, quyền đã thu hồi, xóa dữ liệu hợp pháp, sự kiện gửi đối tác, audit.
4. **Ai được thực hiện?** Identity của recovery operator, approval, vùng khôi phục và phạm vi key/backup.
5. **Kiểm chứng thế nào?** Integrity bytes, schema, quan hệ, tiền, trạng thái, quyền, event offsets và side effects.
6. **Khi nào được đưa vào production?** Chỉ sau khi đạt các cổng kiểm chứng và có kế hoạch chuyển đổi/rollback an toàn.

### Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt **integrity** với availability, confidentiality và tính đúng của một trạng thái nghiệp vụ.
- Đặt ra **bất biến** cho dữ liệu, transaction, audit, quyền và các hệ thống phụ thuộc trước khi restore.
- Lựa chọn snapshot, point-in-time recovery (PITR), event replay hoặc selective restore theo phạm vi/rủi ro.
- Xác minh **provenance**, tính toàn vẹn mật mã và tính nhất quán của backup mà không nhầm checksum với chữ ký.
- Thiết kế **quarantine/staging restore**, reconciliation, cutover có fencing và đường quay lại.
- Tránh duplicate side effects khi replay queue, event stream, webhook, email hoặc thanh toán.
- Xử lý tenant isolation, khóa mã hóa, quyền đã thu hồi, retention, legal hold và dữ liệu bị xóa.
- Viết test/ADR và runbook cho một quy trình khôi phục có thể kiểm chứng, giám sát và giảm blast radius.

## 2. Integrity trong phục hồi nghĩa là gì?

**Integrity** là thuộc tính dữ liệu và xử lý không bị sửa, tráo, tạo, xóa hoặc diễn giải trái với các quy tắc bảo vệ đã đặt. Trong recovery, cần đồng thời xem xét nhiều lớp:

| Lớp integrity | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| **Byte-level integrity** | Byte được phục hồi có giống bản sao đáng tin? | File backup bị cắt, block lỗi hoặc thay nội dung |
| **Cryptographic authenticity** | Ai tạo/xác nhận manifest và ciphertext; có bị tráo không? | Attacker thay backup cùng checksum tự tính lại |
| **Schema/structural integrity** | Kiểu dữ liệu, index, foreign key và format có hợp lệ? | Document tham chiếu project không tồn tại |
| **Transactional integrity** | Một transaction được commit nguyên tử/nhất quán? | Có ledger debit mà thiếu credit tương ứng |
| **Temporal integrity** | Các thành phần có phản ánh quan hệ trước/sau đúng? | DB 09:00 nhưng event stream 10:00 |
| **Business integrity** | Những bất biến nghiệp vụ vẫn đúng? | Refund bị ghi nhận hai lần, tồn kho âm trái policy |
| **Authorization integrity** | Người dùng có đúng quyền hiện hành? | Restore làm sống lại role bị thu hồi |
| **Audit integrity** | Bằng chứng ai làm gì có đầy đủ và không bị viết lại tùy ý? | Phục hồi đè audit của sự cố |
| **Cross-system integrity** | DB, object, queue, search, external provider được đối soát? | Record trỏ tới object đã xóa; payment provider đã xử lý |

**Đúng checksum** chỉ kiểm tra một phần tính nhất quán byte so với một giá trị tham chiếu. Nếu người tấn công kiểm soát cả file và checksum, hai thứ có thể khớp nhưng nguồn vẫn không đáng tin. **Decrypt thành công** cũng không khẳng định dữ liệu khôi phục là phiên bản đúng hoặc principal được phép sử dụng.

### 2.1. Availability khác integrity

- **Availability:** Hệ thống trả lời, dữ liệu truy cập được.
- **Integrity:** Dữ liệu/trạng thái đáp ứng bất biến và nguồn tin cậy.
- **Confidentiality:** Chỉ bên có quyền thấy nội dung.
- **Authenticity/provenance:** Có bằng chứng về nguồn và đường biến đổi dữ liệu.
- **Durability:** Dữ liệu đã commit còn tồn tại qua lỗi theo hợp đồng hệ thống.

Khôi phục nhanh có thể cải thiện availability nhưng phá integrity nếu phục hồi một trạng thái sai. Ngược lại, từ chối mở dịch vụ trong khi chưa xác minh backup có thể tạm giảm availability để **fail secure**.

### 2.2. RPO và RTO không phải tiêu chuẩn đúng dữ liệu

- **RPO (Recovery Point Objective):** Mức mất dữ liệu theo thời gian được tổ chức chấp nhận theo bài toán.
- **RTO (Recovery Time Objective):** Mục tiêu thời gian phục hồi chức năng.

Hai chỉ số này quan trọng nhưng **không đủ**: RPO 15 phút không có nghĩa có thể xóa mọi quyền bị thu hồi trong 15 phút cuối; RTO 30 phút không cho phép replay thanh toán tùy ý. Cần thêm **data correctness SLO**, mức chấp nhận bất nhất và điều kiện xử lý các side effects không thể rollback.

## 3. Bất biến phải có trước khi chọn bản backup

Một **invariant** là điều phải đúng trong mọi trạng thái phục hồi được phép đưa vào khai thác. Ví dụ:

```text
I1. Mỗi đơn hàng thuộc đúng một owning tenant đáng tin.
I2. Một payment capture/refund không được tạo hai side effect ngoài.
I3. Số dư ledger được suy từ giao dịch bất biến, không ghi đè tùy tiện.
I4. Object reference khớp object/version/checksum có thể đọc hợp lệ.
I5. User bị revoke không được phục hồi quyền truy cập trái chính sách.
I6. Export job chỉ chạy nếu authority còn hợp lệ theo execution policy.
I7. Audit của sự cố và quá trình restore phải được giữ/ghi bổ sung.
I8. Cross-tenant data không được xuất hiện trong response của tenant khác.
I9. Không có ciphertext được giải mã bằng key ngoài mục đích/tenant.
I10. Restore không kích hoạt thông báo, webhook, charge hoặc refund tự phát.
```

Mỗi invariant cần chỉ ra **nguồn dữ liệu**, **cách kiểm tra**, **người sở hữu** và **hành vi khi không đạt**. Chẳng hạn `I2` có thể cần tra hệ thống thanh toán bên ngoài; chỉ đếm các hàng trong database backup là không đủ.

### 3.1. Danh mục bất biến theo loại tài sản

| Tài sản | Bất biến minh họa | Nguồn kiểm chứng |
|---|---|---|
| Tenant/customer record | ID/owner/region đúng và không tái sử dụng ngoài policy | Tenant directory, resource metadata |
| Document | Content hash, version, ACL và object reference khớp | DB metadata + object storage + version manifest |
| Ledger | Tổng debit/credit phù hợp, event append-only | Ledger + provider reconciliation |
| Payment/refund | Một business operation tương ứng trạng thái thực ở provider | Provider receipts + idempotency reference |
| Membership | Revoke/disable mới vẫn được thực thi | IAM/directory hiện hành và audit |
| Export job | State transition hợp lệ, không tạo kết quả ngoài scope | Job log/DB/queue/result storage |
| Backup manifest | Provenance, time/sequence, component refs và integrity proofs | Backup catalog + độc lập key/audit |
| Search index | Dữ liệu dẫn xuất từ source được chấp nhận, ACL đúng | Rebuild/versioned index metadata |
| Audit | Không bị xóa hoặc thay thế lịch sử tùy ý | Append-only sink/retention chính sách |

### 3.2. Không đồng nhất khôi phục “giá trị cũ” với “trạng thái đúng”

Một record `order.status=PAID` lúc 09:00 có thể đã được refund ở provider lúc 09:45. Phục hồi status về `PAID` không biến tiền thành chưa refund. Nên khôi phục **bằng chứng đã xảy ra** và thực hiện reconciliation/compensating actions theo nghiệp vụ thay vì tưởng có thể tua ngược thế giới bên ngoài.

## 4. Mô hình đe dọa: lỗi vận hành và attacker đều có thể phá recovery

Không phải mọi dữ liệu sai đều do attacker. Tuy nhiên, khi ransomware hoặc tài khoản vận hành bị chiếm, **bản backup cũng là tài sản mục tiêu**.

| Đe dọa/lỗi | Khả năng | Ảnh hưởng | Phòng vệ |
|---|---|---|---|
| Deploy lỗi dữ liệu | Ghi/xóa hàng loạt sai logic | Hỏng business state | PITR, scoped restore, validation |
| Backup không đầy đủ | Copy thiếu object/manifest/log | Mất tham chiếu, khôi phục nửa vời | Backup catalog, coverage và restore rehearsal |
| Corruption âm thầm | Bit rot, lỗi storage hoặc bug | Bản hỏng bị sao chép vào các thế hệ backup | Scrub, versioning, independent validation, good-point selection |
| Ransomware | Xóa/mã hóa dữ liệu và backup truy cập được | Mất cả nguồn phục hồi | Immutable/offline copies, tách IAM và trust domain |
| Attacker sửa backup | Thay record hoặc malware trong artifact | Restore dữ liệu giả, thực thi nội dung độc hại | Signed manifests/verified provenance, isolation |
| Key bị mất/disable | Không decrypt được backup hợp lệ | Mất khả năng restore | Key lifecycle, controlled escrow/DR tests |
| Admin quá quyền | Sửa retention, backup, audit, IAM | Xóa bằng chứng và tự cấp quyền | Separation of duties, approval và audit độc lập |
| Queue replay | Event cũ được giao lại | Double charge/email/export | Idempotency, outbox/inbox, external reconciliation |
| Restore sai tenant | Copy dữ liệu A vào namespace B | Cross-tenant leak và ACL nhầm | Tenant-scoped selectors, resource policy verification |
| Region failover lệch | DB/object/event log có mốc khác | Dangling references và missing events | Recovery consistency contract và reconciliation |

### 4.1. Ranh giới tin cậy trong đường phục hồi

```text
Production runtime         Backup control plane
  App/DB/Queue ----------> Snapshot/stream collector
        |                         |
        |                         v
        |                 Backup repository/manifest
        |                         |
        v                         v
Incident/Restore Admin --> Isolated restore workspace
                                  |
                           Validation/reconciliation
                                  |
                           Approved controlled cutover
```

Mỗi mũi tên cần có identity, TLS/kênh phù hợp, IAM, key operation, provenance và audit. Một operator có quyền **restore** không mặc nhiên có quyền sửa chính sách backup retention hoặc đọc toàn bộ plaintext mọi tenant.

## 5. Backup đáng tin cần nhiều hơn một file “có thể đọc”

Một bản backup an toàn gồm **nội dung, metadata và bằng chứng** cho phép phục hồi một trạng thái được xác định:

- Resource/dataset/tenant scope và nguồn snapshot.
- Thời gian snapshot và **logical position** (WAL/LSN, event offset, transaction ID tùy hệ).
- ID/versions của các component đi kèm: DB, object store, schema, index hoặc stream.
- Checksum/digest, manifest, cơ chế xác minh provenance và integrity.
- Key reference/algorithm/encryption context cần thiết để decrypt.
- Retention, trạng thái immutable/legal hold và vùng lưu.
- Backup job identity, quyền tạo, lần kiểm tra khôi phục gần nhất.
- Quan hệ giữa full/incremental backup và log segments cần để PITR.

```json
{
  "backup_id": "backup-a-2026-12-03T02:00Z",
  "scope": {"tenants": ["tenant-A"], "datasets": ["documents", "metadata"]},
  "db_position": "verified-log-position-123",
  "object_snapshot_ref": "object-generation-778",
  "schema_version": 14,
  "key_ref": "backup-archive-key-v5",
  "manifest_digest": "<digest-placeholder>",
  "created_by": "backup-controller-principal",
  "validation_state": "UNVERIFIED"
}
```

Ví dụ trên là **metadata minh họa**, không phải manifest đã ký hoặc bảo đảm được hệ thống hỗ trợ atomic snapshot của nhiều thành phần. `validation_state` chỉ nên đổi sau kiểm tra có bằng chứng; một chữ `VERIFIED` trong JSON do caller tự khai không tạo tin cậy.

### 5.1. Backup immutable và tách quyền

Versioning, write-once/immutable retention hoặc bản offline có thể giúp ngăn xóa/sửa ngoài ý muốn và ransomware. Nhưng một backup immutable **vẫn có thể chứa dữ liệu đã sai trước thời điểm snapshot**. Cần nhiều restore points, kiểm tra sớm và khả năng chọn **last known good**.

Backup producer không nên có quyền tự xóa mọi generations; production runtime không nên có quyền sửa retention; recovery role nên được cấp khả năng đọc/restore có thời hạn và phạm vi. Cần xem các quyền quản trị tối cao/khả năng bypass retention trong mô hình cụ thể.

### 5.2. Backup mã hóa không thay kiểm chứng nguồn

Mã hóa bảo vệ confidentiality theo key/algorithm và deployment. Một bản mã được đọc ra thành plaintext không chứng minh dữ liệu đúng version hoặc backup được tạo bởi collector được ủy quyền. Ưu tiên AEAD/integrity controls, manifest tin cậy, verified backup lineage và đối soát nguồn.

## 6. Quy trình tổng thể: phục hồi vào vùng cách ly rồi xác minh

```mermaid
flowchart TD
    INC["Incident detected / scope confirmed"] --> HOLD["Containment: freeze risky writes / preserve evidence"]
    HOLD --> CATALOG["Choose last known good snapshot + log position"]
    CATALOG --> PROV["Verify backup provenance, manifest, key and scope"]
    PROV -->|"Invalid/uncertain"| REJECT["Quarantine backup / no production cutover"]
    PROV -->|"Verified"| STAGE["Restore to isolated staging environment"]
    STAGE --> VALID["Structural + cryptographic + business integrity tests"]
    VALID --> RECON["Reconcile events, external effects and active permissions"]
    RECON --> GATE{"All critical invariants pass?"}
    GATE -->|"No"| FIX["Investigate / new candidate / approved repair"]
    FIX --> VALID
    GATE -->|"Yes"| APPROVE["Authorized cutover plan + fencing + checkpoint"]
    APPROVE --> CUT["Atomic/controlled routing cutover"]
    CUT --> MON["Post-cutover verification + monitoring + independent audit"]
    MON --> DONE["Recovery accepted"]
```

**Không mở staging cho user thật ngay khi database server start.** Trong vùng phục hồi, application workers, cron, notification senders, billing jobs và external webhooks cần được **disable hoặc sandbox** cho đến khi reconciliation xác định side effect nào được phép chạy.

### 6.1. Gate trước khi mở traffic

| Gate | Điều kiện PASS ví dụ |
|---|---|
| **G0 Scope** | Đúng tenant/dataset/region, được owner phê duyệt |
| **G1 Provenance** | Backup chain, manifest và keys được kiểm tra theo trust policy |
| **G2 Structure** | Schema compatible, constraints và references hợp lệ |
| **G3 Business** | Ledger/tồn kho/trạng thái tuân bất biến và đối soát hệ ngoài |
| **G4 Authorization** | Không resurrect quyền/credential bị thu hồi, đúng tenant/ACL |
| **G5 Async** | Job offsets, idempotency, outbox và external effects đã đối soát |
| **G6 Operational** | Quota/health/latency/keys/monitoring và cutover fencing đạt |
| **G7 Audit** | Incident và recovery actions có dấu vết độc lập |

Thiết kế cần xác định rõ gate nào là bắt buộc để **fail secure** và gate nào cho phép sai lệch được phê duyệt có biện pháp bù. Không nên rút mọi gate thành một tín hiệu `database is healthy`.

## 7. Xác minh provenance: checksum, MAC, chữ ký và trust anchor

Một backup có thể bị hỏng ngẫu nhiên, bị thay bởi attacker hoặc được tạo **đúng cách nhưng đã chứa dữ liệu độc hại**. Mỗi vấn đề cần bằng chứng khác nhau.

### 7.1. Checksum/hash không tự xác thực nguồn

```text
backup.data       -> SHA-256 digest D
backup.manifest   -> records D and metadata
```

Nếu backup block thay đổi ngẫu nhiên, recompute digest và so với D có thể phát hiện. Nhưng nếu attacker sửa **cả backup và manifest**, họ có thể tính digest mới. Digest chỉ đáng tin khi **giá trị tham chiếu và đường lấy nó** không bị attacker thao túng.

### 7.2. MAC và chữ ký dùng trong trường hợp nào?

| Cơ chế | Có thể chứng minh | Giới hạn quan trọng |
|---|---|---|
| Checksum không bí mật | Phát hiện lỗi byte khi digest tham chiếu tin cậy | Attacker có thể tự tính lại nếu kiểm soát cả manifest |
| Cryptographic hash | Phát hiện thay đổi với tính chất chống va chạm phù hợp | Không tự xác thực ai tạo backup |
| HMAC/MAC | Tính toàn vẹn và tính xác thực với các bên cùng giữ secret | Bất kỳ bên giữ shared secret cũng có thể tạo MAC |
| Digital signature | Manifest được ký bằng private key tương ứng với trust anchor được phép | Verifier phải kiểm tra signer, algorithm, key lifecycle và context |
| AEAD authentication tag | Ciphertext/AAD không bị thay đổi ngoài ý muốn trong phạm vi key/nonce đúng | Không chứng minh backup là snapshot nghiệp vụ đúng hoặc file còn mới |
| Immutable/object-lock retention | Ngăn một số hành vi sửa/xóa trong thời hạn | Không ngăn backup bị nhiễm dữ liệu sai trước khi lưu |

Ví dụ một backup manifest có chữ ký của backup-controller đã được đăng ký tin cậy có thể bảo vệ provenance trước bên chỉ sửa được storage. Nhưng nếu signer key hoặc chính backup controller bị chiếm, bằng chứng có thể không còn đủ; cần phân tách quyền, log độc lập và kiểm soát cấp/thu hồi signer.

### 7.3. Manifest phải bao trùm đúng tập dữ liệu

Một manifest hữu ích cần bind *backup_id*, dataset, tenant, snapshot position, file object IDs, cryptographic digests, format/schema version, chain của incremental backups và vùng lưu. Nếu chữ ký chỉ ký file DB nhưng không ký đường dẫn object backup hay metadata ACL, attacker có thể tráo các thành phần ngoài phạm vi chữ ký.

```text
signed_manifest_payload = canonical_encode({
  backup_id, tenant_scope, source_identity,
  db_snapshot_id, log_position,
  object_versions_and_digests,
  schema_version, crypto_format_version,
  created_at, previous_manifest_reference
})

verify_signature(
  signed_manifest_payload,
  signature,
  approved_backup_signer_public_key
)
```

Đây là **pseudo-protocol để giải thích**, không phải lời khuyên tự viết chuẩn chữ ký/encoding mới. Dùng cơ chế backup/manifest có khả năng xác minh được duy trì và trust policy rõ; canonicalization sai có thể phá chữ ký hoặc làm hai biểu diễn khác nhau mang nghĩa không đồng nhất.

### 7.4. Chống rollback tới backup cũ nhưng hợp lệ

Một snapshot đã ký thật có thể vẫn quá cũ để khôi phục an toàn. **Authenticity ≠ freshness**. Cần một **trusted recovery catalog/last-known-good marker** hoặc quy trình phê duyệt phiên bản để ngăn attacker ép dùng backup cũ nhằm làm sống lại ACL, token, dữ liệu đã xóa hoặc cấu hình yếu.

Chọn backup cần đối chiếu thời điểm sự cố, business events, policy changes và giá trị hiện hành ngoài phạm vi snapshot. Một backup “hợp lệ về mật mã” vẫn phải trải qua authorization và business reconciliation.

## 8. Chọn recovery point: snapshot, PITR, event replay hay selective repair

**Không có một điểm thời gian “đúng” chung cho toàn hệ thống phân tán** trừ khi kiến trúc đã thiết kế và kiểm chứng cơ chế snapshot/coordinated checkpoint cho nhiều thành phần.

### 8.1. Các phương án phổ biến

| Phương án | Khi phù hợp | Rủi ro cần giải quyết |
|---|---|---|
| Full snapshot restore | Database/storage bị phá nghiêm trọng; cần phục hồi một tập lớn | Mất sự kiện sau mốc, quyền cũ, cross-system mismatch |
| Incremental/differential backup | Khôi phục nhanh và giảm chi phí bản sao theo thiết kế | Thiếu một mắt xích có thể làm chain không khả dụng |
| Point-in-time recovery (PITR) | Muốn phục hồi database tới một log position trước corruption | DB point không tự đồng bộ object/queue/provider |
| Selective row/object restore | Một nhóm resource hỏng nhưng hệ thống chính còn tốt | Khó bảo toàn foreign keys, ACL, version, audit |
| Event-log replay | Có log append-only đủ tin cậy và state có thể dựng lại | Duplicate side effects, event schema evolution, missing events |
| Compensating transaction | Hành động đã xảy ra ở hệ ngoài, không thể tua ngược | Không thể xóa lịch sử; cần business approval và audit |
| Rebuild derived data | Search/index/cache có thể tái tạo từ source | Rủi ro đọc source sai quyền, tạm giảm availability |

Chọn phương án bằng cách cân nhắc **phạm vi corruption**, ranh giới tenant, độ dài log còn lại, yêu cầu retention, số bản sao bên ngoài và chi phí reconciliation. Đừng restore toàn database nếu chỉ cần sửa một tập nhỏ và restore toàn cục sẽ làm hỏng các dữ liệu đang đúng.

### 8.2. Last known good không luôn là “backup gần nhất”

Lỗi dữ liệu có thể tồn tại nhiều ngày trước khi được phát hiện. Snapshot mới nhất có thể đã mang lỗi. Cần tìm:

```text
T_good: điểm cuối đã biết đủ bất biến đúng
T_bad:  điểm đầu phát hiện bất biến sai
T_restore: điểm được phê duyệt nằm trong khoảng có bằng chứng
```

Nếu không tìm được T_good với độ tin cậy đủ cao, không nên tự nhận một backup là sạch chỉ vì chưa báo lỗi. Có thể dùng một **candidate restore** trong staging, kiểm tra dữ liệu mẫu/phạm vi lớn và truy vết change logs.

### 8.3. WAL/LSN và nhất quán giao dịch

Với database hỗ trợ PITR qua WAL/log, cần chọn **log position/transaction boundary** phù hợp với hành vi sản phẩm. Timestamp trên đồng hồ không luôn ánh xạ hoàn hảo sang một transaction commit, đặc biệt khi đồng hồ khác nhau và log replication có độ trễ.

Các hệ DB khác nhau có khả năng transaction-consistent snapshot và PITR khác nhau; không giả định khôi phục một tập file database được copy thủ công giữa lúc ghi sẽ tự nhất quán. Dùng công cụ/khả năng backup được hỗ trợ và kiểm thử với version thực tế.

### 8.4. “Global timestamp” không đồng nghĩa global atomic snapshot

DB restore lúc 09:30, object snapshot lúc 09:29 và queue offset lúc 09:31 có thể cùng biểu diễn một timestamp “gần nhau”, nhưng vẫn sai **quan hệ nhân quả**:

```text
09:29: object C1 uploaded
09:30: DB committed reference -> C1
09:31: event exported to partner
```

Nếu object snapshot trước upload C1 còn DB snapshot sau commit, DB sẽ trỏ tới object thiếu. Phải dùng **commit protocol hoặc reconciliation** để xác định trạng thái hợp lệ trên nhiều resource, không chỉ timestamp.

## 9. Isolation/quarantine: không để staging gây side effects thật

Khôi phục một snapshot có thể tự kích hoạt scheduler, trigger, listener, background consumer, notification sender hoặc tích hợp thanh toán. Vì vậy **môi trường restore phải được cô lập đủ để không thể chạm production ngoài ý muốn**.

### 9.1. Biện pháp thiết kế

- Network egress chỉ tới những endpoint cần cho validation và backup/KMS được phê duyệt.
- Staging sử dụng workload identity riêng, không tái sử dụng runtime admin credential production.
- Disable cron, queue consumers, webhook/email/payment dispatch, tự động tạo signed URL hoặc export production.
- Dùng endpoint sandbox/mocks cho external provider; nếu cần hỏi trạng thái thực, dùng **read-only channel** được cấp quyền.
- Database và bucket restore nằm trong namespace riêng, mặc định private và hạn quyền đọc.
- Các file restore có thể chứa dữ liệu/record không tin cậy; không tự chạy code, SQL migration scripts hoặc artifact từ backup ngoài quy trình review.
- Mọi luồng cần quyền decrypt backup được ràng buộc purpose/tenant và audit; không phát key cho mọi developer.

### 9.2. Staging có thể chứa dữ liệu thật rất nhạy cảm

Không xem environment đặt tên `staging` là an toàn để cấp quyền cho toàn đội. Nếu restore dữ liệu production, staging phải được bảo vệ **tương ứng độ nhạy của dữ liệu**, hoặc áp dụng data minimization/masking được phê duyệt trước khi mở rộng truy cập.

### 9.3. Các mục kiểm tra trước phục hồi

```text
RESTORE_ENVIRONMENT:
  isolated_identity: true
  production_write_access: denied
  external_side_effect_dispatch: disabled
  backup_source: authenticated
  key_scope: approved_restore_only
  network_egress: reviewed_allowlist
  audit_log_sink: separate_append_only
  data_retention_cleanup: defined
```

Đây là checklist logic; từng triển khai phải xác minh thực tế quyền IAM, network, secrets và dependency. Tên biến `production_write_access: denied` trong config không có tác dụng nếu runtime credential vẫn có quyền ghi production.

### 9.4. Không vượt qua kiểm soát bằng “emergency superuser”

Recovery có thể cần quyền đặc biệt để đọc backup hoặc điều phối dữ liệu, nhưng đó phải là **break-glass flow** có phạm vi, thời hạn, approval/audit và hạn chế dữ liệu. Một credential global superuser được chia sẻ trong chat hoặc script không được xem là bước mặc định của runbook.

## 10. Kiểm tra cấu trúc và quan hệ của dữ liệu

Sau khôi phục, DB có thể mở thành công dù dữ liệu không đáp ứng quan hệ nghiệp vụ. Cần kết hợp **kiểm tra công cụ DB**, **ràng buộc schema** và **invariants domain**.

### 10.1. Structural checks

| Nhóm | Kiểm tra | Điểm cần thận trọng |
|---|---|---|
| Schema version | Schema compatible với app đang triển khai | Mã mới không luôn đọc được schema cũ |
| Primary/unique constraints | Không có ID/identity bị trùng trái policy | Import/merge có thể che lỗi nếu bỏ constraint |
| Foreign keys | Không có orphan reference trái quy tắc | Quan hệ nhiều DB/object store cần check ngoài DB |
| Not-null/type | Các trường bắt buộc phù hợp schema | “Giá trị hợp lệ về kiểu” chưa chắc đúng nghiệp vụ |
| Counts & partitions | Số hàng/phân vùng hợp lý so với manifest | Số lượng khớp không chứng minh nội dung đúng |
| Object reference | Object ID/version tồn tại, checksum/crypto hợp lệ | Object có thể tồn tại nhưng không thuộc tenant/resource |
| Index/sequence | Sequence, index và constraints sau restore đúng | Tránh ID collision khi traffic trở lại |
| Tenant ownership | Resource thuộc đúng tenant, không lẫn namespace | ID client tự khai không phải nguồn đáng tin |

### 10.2. Truy vấn minh họa cho dữ liệu quan hệ

```sql
-- Ví dụ PostgreSQL/SQL định hướng, chạy trên database restore cô lập.
-- Tìm documents tham chiếu project không tồn tại trong cùng tenant.
SELECT d.tenant_id, d.id, d.project_id
FROM restored_documents AS d
LEFT JOIN restored_projects AS p
  ON p.tenant_id = d.tenant_id
 AND p.id = d.project_id
WHERE p.id IS NULL;
```

Một kết quả rỗng chỉ chứng minh **một bất biến đã chọn**, không chứng minh mọi ACL, object version hoặc transaction đã đúng. Các quan hệ cross-tenant được cấp phép có thể cần table grants riêng và policy khác với foreign key cùng tenant.

### 10.3. Integrity constraint không nên tắt rồi quên bật

Trong một số thủ tục restore, việc tạm hoãn constraint có thể phục vụ load dữ liệu lớn. Nhưng một trạng thái có `foreign_keys=off` hoặc trigger kiểm soát nghiệp vụ bị vô hiệu vĩnh viễn **không phải restore thành công**. Phải xác minh constraints được bật, dữ liệu được validate và runtime role không có bypass ngoài thiết kế.

### 10.4. So sánh tập dữ liệu bằng digest

Có thể đối chiếu content digest/row counts của snapshot và kết quả restore, nhưng cần xác định **canonical encoding, thứ tự, normalization, NULL, timestamps và schema version**. Hash cùng một câu SQL với thứ tự hàng không cố định có thể tạo khác biệt giả; digest đúng cũng không phát hiện logic nghiệp vụ đã sai sẵn trong nguồn.

## 11. Business reconciliation: ledger, thanh toán và trạng thái không thể tua ngược

Hệ thống nhận trạng thái từ provider hoặc tạo external side effect cần xem thế giới bên ngoài như **một nguồn bằng chứng độc lập**, không thể thay đổi chỉ bằng restore database.

### 11.1. Phân biệt state và event

```text
Sự kiện:
  order-7 created
  payment-7 captured by provider
  refund-7 accepted by provider

Projection ở thời điểm 09:00:
  order-7 = PAID

Projection sau 10:00:
  order-7 = REFUNDED
```

Khôi phục projection 09:00 rồi tự xử lý lại refund là lỗi nếu provider đã hoàn tiền. Thay vì phát lại yêu cầu, **đối soát provider receipt/operation ID** và tạo correction event nếu cần, tuân theo luật nghiệp vụ và audit.

### 11.2. Ledger bất biến: correction không phải xóa lịch sử

Đối với sổ cái, một thiết kế append-only với double-entry có thể giúp giữ audit trail, nhưng restore vẫn cần kiểm tra:

```text
For each balanced posting batch:
  sum(debit) == sum(credit)

For each external operation:
  internal operation ID <-> provider outcome

For correction:
  append a new reversal/adjustment event under authorization
  do not silently rewrite original committed event
```

Các điều kiện trên chỉ là ví dụ; kiểm tra tiền còn liên quan currency, precision, accounting period, reversal policy, duplicate detection và luật chuyên ngành. Không dùng `float` tùy tiện cho số tiền rồi giải thích lệch cân bằng bằng một “sai số chấp nhận”.

### 11.3. Chống duplicate side effects

| External effect | Dấu hiệu/đối soát | Hành động khôi phục |
|---|---|---|
| Charge/refund | Provider transaction ID, idempotency key, trạng thái cuối | Query provider trước khi gửi lại |
| Email thông báo | Message/campaign ID, delivery receipts nếu có | Không tự gửi lại mọi email vì DB cũ |
| Webhook outbound | Event ID, subscriber delivery log | Replay có đánh dấu, chống duplication |
| Order fulfillment | Shipment/fulfillment ID, đối tác vận chuyển | Không tạo lệnh vận chuyển lần hai |
| Export file | Export job ID, result object/version | Không sinh public link hoặc upload duplicate |
| IAM change | Grant/revoke audit, current directory state | Không khôi phục quyền lỗi thời |

### 11.4. Không có “undo” tổng quát cho bên thứ ba

Một lệnh đã gửi tới đối tác không thể được hoàn tác bằng việc xóa một hàng database. Cơ chế **compensating action** (ví dụ hoàn tiền thay vì xóa charge) phải tuân theo quyền, state machine và chính sách riêng; có những hành động không thể bù hoàn toàn. Recovery plan phải ghi rõ *irreversible effects*.

## 12. Event replay, queue và outbox/inbox: tái dựng không nhân đôi tác vụ

Event sourcing hoặc log append-only có thể hỗ trợ dựng lại **projection** từ sự kiện. Nhưng replay event qua **cùng handler có side effects** là một anti-pattern.

```mermaid
sequenceDiagram
    participant R as Recovery orchestrator
    participant E as Trusted event log
    participant P as Projection builder
    participant D as Restored DB
    participant O as External provider
    R->>E: Read verified events at approved offsets
    E-->>P: Events ordered per stream and schema
    P->>P: Validate identity, schema, version, deduplication
    P->>D: Rebuild projection only
    Note over P,O: No outbound payment/email/webhook during projection replay
    R->>O: Read-only reconcile external operation state
    O-->>R: External receipts/outcomes
    R->>D: Record authorized reconciliation decisions
```

### 12.1. “Exactly once” là hợp đồng, không phải phép màu

Một broker có thể cung cấp những tính chất xử lý nhất định, nhưng việc gửi lệnh tới payment provider bên ngoài thường không nằm trong cùng transaction với DB/queue. Cần **idempotency key có nghĩa nghiệp vụ**, transaction/outbox-inbox, dedupe state và reconciliation để xử lý retry/timeout.

```text
event_id:        ev-991
aggregate_id:    order-7
aggregate_seq:   18
operation_id:     refund-order-7-1
event_type:      RefundAccepted
occurred_at:     source timestamp (không đủ để chứng minh thứ tự)
```

Sequence theo aggregate hoặc log offset có thể giúp phát hiện thiếu/trùng/sai thứ tự trong phạm vi được bảo đảm; **timestamp đơn lẻ không tạo total order trên mọi service**.

### 12.2. Recovery mode phải tách projection handler khỏi command handler

```text
if mode == RECOVERY_REPLAY:
    verify_event_provenance_and_schema(event)
    apply_pure_projection_update(event)
    prohibit_external_dispatch()
else:
    handle_live_command_with_authz_idempotency_and_outbox()
```

Đây là pseudocode. Bảo vệ thực sự phải nằm ở quyền runtime, network egress và cấu hình queue/producers chứ không chỉ một cờ `mode` mà handler có thể quên kiểm tra.

### 12.3. Event log cũng có thể bị hỏng

Nếu event store chứa dữ liệu sai hoặc attacker sửa events, replay trung thực có thể dựng lại **trạng thái sai y như cũ**. Cần kiểm chứng event provenance, schema validation, sequence gaps, chain/hash nếu có trust model phù hợp và phân loại last-known-good. Hash chain không chứng minh bản ghi đầu đã hợp lệ nếu signer/anchor bị chiếm.

### 12.4. Trạng thái queue và consumer offsets

DB ở vị trí T0 trong khi consumer offset ở T1 có thể bỏ qua event mà DB chưa xử lý. Ngược lại, offset cũ có thể khiến event xử lý hai lần. Khi khôi phục:

1. Lập bản đồ stream/partition/consumer group và offset được chứng minh đã materialize.
2. Chọn checkpoint đồng nhất hoặc chuẩn bị dedupe/replay an toàn.
3. Không tự đặt offset về `earliest` và bật dispatch tới mọi đối tác.
4. Chứng minh idempotency khi worker crash giữa DB commit và message acknowledgment.
5. Giữ audit nguồn và đánh dấu recovery-generated actions tách với giao dịch ban đầu.

## 13. Quyền truy cập sau restore: không làm sống lại grant và credential đã thu hồi

Quyền truy cập cũng là dữ liệu có lịch sử, nhưng **không thể đơn giản dùng bản IAM/membership/ACL cũ** làm trạng thái quyền đang có hiệu lực. Một principal bị khóa lúc 09:30 không nên lấy lại quyền vì dữ liệu nghiệp vụ được phục hồi về 09:00.

### 13.1. Tách data restore và authorization state

```text
Restore candidate:
  Document content from T_good
  Metadata version chosen by approved reconciliation

Authority sources:
  Current trusted principal status
  Current tenant membership and revocations
  Resource ownership and approved share grants
  Policy version / emergency restrictions

Access:
  Authorize subject + action + restored resource + context
  Do not use backed-up isAdmin or session as automatic ALLOW
```

Với một số domain, ACL là bộ phận của đối tượng cần khôi phục theo lịch sử. Tuy nhiên phải quy định **thành phần nào thuộc trạng thái lịch sử cần dựng lại** và **thành phần nào phải lấy từ policy/thu hồi hiện hành**. Không có quy tắc “mọi ACL đều mới” hoặc “mọi ACL đều theo snapshot” áp dụng cho mọi sản phẩm.

### 13.2. Ma trận quyền cần đối soát

| Tài sản quyền | Ví dụ thay đổi sau backup | Hành vi cần thiết kế |
|---|---|---|
| User/principal status | User bị disable do rời tổ chức | Không phục hồi user thành active trái chính sách |
| Tenant membership | A đã revoke editor khỏi B | Không cấp lại membership cũ từ snapshot |
| API key/access token | Key/token bị lộ và revoke | Không chấp nhận credential cũ vì cache DB được restore |
| Session/refresh token | User logout hoặc security team revoke | Không tái tạo phiên có authority |
| Document ACL | Chủ tài liệu thu hồi share | Quyết định khôi phục ACL dựa lifecycle/share policy và audit |
| Service account/IAM | Worker bị cắt quyền export | Runtime restore không dùng bản IAM quá khứ |
| Signed URL/capability | Link đã expired hoặc revoke | Không cấp lại URL từ bản backup cũ |
| Break-glass access | Phiên khẩn đã kết thúc | Không mở lại đặc quyền tạm |
| Policy bundle | Rule cũ có lỗ hổng đã vá | Không rollback sang policy cũ chỉ để đọc dữ liệu |

### 13.3. Account/tenant namespace không được trôi

Nếu backup dùng user ID hoặc tenant ID có thể được tái sử dụng, phải xác minh mapping sang principal hiện hành **trong đúng trust domain**. Không map owner chỉ bằng email, display name hoặc short ID có thể trùng realm.

Một thao tác restore tài liệu A trong namespace B chỉ có thể thực hiện nếu có **quy trình chuyển/copy tenant** được phê duyệt với ownership, retention, encryption context và grant policy rõ; không đơn giản sửa cột `tenant_id`.

### 13.4. Không cho restore job tự cấp quyền cao

Restore worker cần quyền đọc backup và ghi vào **staging destination đã duyệt**, không cần role cho phép sửa IAM global hoặc KMS key policy. Thao tác khôi phục ACL/cấp membership phải là hành động riêng, có authorization và hậu kiểm. Đây là một ví dụ thiết kế **separation of duties** giữa người có quyền phục hồi byte và người phê duyệt tác động quyền.

## 14. Multi-tenant integrity: phạm vi phục hồi phải khớp tenant thật

Trong SaaS nhiều khách hàng, việc restore một tenant từ shared DB là khó hơn sao chép một prefix `tenant-A/`. Dữ liệu có thể liên quan:

- Bảng liên kết user–tenant, project, document, ACL.
- Object storage/version history và wrapped DEK.
- Search index, cache, analytics, logs.
- Job, event và external webhook của tenant.
- Hợp đồng cross-tenant share hoặc tổ chức mẹ/con.

### 14.1. Ranh giới tenant xuyên hệ thống

```mermaid
flowchart LR
    P["Verified restore request for tenant A"] --> S["Scope resolver + authorization"]
    S --> DB["DB rows A + allowed shared relations"]
    S --> OBJ["Object refs/versions A"]
    S --> EVT["Events and jobs A"]
    S --> IDX["Derived search/index A"]
    DB --> V["Cross-source consistency validation"]
    OBJ --> V
    EVT --> V
    IDX --> V
    V --> CUT["Controlled tenant-A cutover"]
    B["Tenant B protected resources"] -. "Outside scope unless explicit authorized relation" .-> S
```

Định danh tenant phải dựa vào **resource ownership/mapping từ nguồn được bảo vệ**; không dựa chỉ vào path của file backup do operator gõ hoặc label của object. Nếu một object có liên kết cross-tenant, xác định quyền đọc/copy/restore của cả bên nguồn và bên nhận theo chính sách.

### 14.2. Giao dịch có dữ liệu hai tenant

Một bản ghi invoice có thể được lập cho tenant A nhưng chứa tham chiếu tới đối tác B. Khi selective restore A, không được tùy ý khôi phục record của B hoặc tạo dangling link. Có thể:

- Giữ foreign reference nhưng xác minh nó còn hợp lệ và theo quyền.
- Khôi phục một projection/relationship được phép thay vì bản gốc B.
- Ghi trạng thái cần reconciliation nếu dữ liệu hai bên không đồng bộ.
- Từ chối cutover khi bất biến liên tenant bắt buộc chưa đạt.

### 14.3. Per-tenant backup không tự bảo đảm isolation

Ngay cả khi backup object đặt tên `tenant-A`, restore identity có quyền mở mọi tenant hoặc backup manifest được caller tự tạo thì sự phân tách chỉ là hình thức. Kiểm tra **key scope, effective IAM, manifest provenance và object ownership**.

## 15. Khóa mã hóa và phục hồi: có dữ liệu nhưng không có key vẫn là không khôi phục được

Một backup được bảo vệ bằng mã hóa có thể cần **DEK, KEK, key version, AAD/encryption context và quyền KMS** để giải mã. Khôi phục không đúng context có thể thất bại integrity; đây là hành vi nên được giữ, không bỏ xác minh.

### 15.1. Các tình huống thường gặp

| Tình huống | Nguy cơ | Cách tiếp cận |
|---|---|---|
| KEK cũ đã bị destroy | Wrapped DEK không còn giải bọc được | Inventory/recovery test trước destructive retire; không giả định có thể phục hồi |
| Key disabled do incident | Backup còn phụ thuộc key | Đánh giá rủi ro và quyền theo incident response, không tự enable |
| AAD chứa tenant cũ | Chuyển object sang tenant mới làm tag fail | Migration/re-encryption theo context được duyệt |
| KMS region failover | Key ID/replica/policy chưa đồng nhất | Kiểm chứng region mapping, identity và data residency |
| DEK plaintext bị cache | Runtime bị xâm nhập có thể thấy key | Hạn scope/cache lifetime, không cung cấp key cho mọi worker |
| Backup key escrow không bảo vệ | Attacker có material ngoài KMS | SoD, dual control phù hợp, audit và retention |
| Rotation xảy ra khi snapshot | Backup có nhiều key versions | Manifest/version catalog và read-compatible restore |
| Backup crypto tag sai | Dữ liệu bị sửa hoặc sai context | Quarantine, không trả plaintext “best effort” |

### 15.2. Recovery privilege không phải “decrypt mọi thứ”

Một restore service có thể cần đọc backup ciphertext tenant A để tái dựng staging A, nhưng không nên được cấp `kms:Decrypt` toàn platform hoặc quyền sửa key policy. Nếu cần đặc quyền cao hơn tạm thời, dùng workflow có approval, phạm vi key/dataset, TTL và audit.

### 15.3. Encryption at rest không thay business integrity

Giải mã và xác minh AEAD tag thành công chứng minh ciphertext/AAD phù hợp dưới key và thuật toán trong phạm vi đã chọn. Nó **không** chứng minh dữ liệu đã phản ánh đúng transaction, chưa bị ghi sai trước khi encrypt, hoặc user có quyền đọc sau restore. Phải kết hợp reconciliation và PEP.

## 16. Schema evolution và migration an toàn

Backup có thể được tạo dưới `schema_version=12` khi production đã chạy version 15. Restore v12 trực tiếp vào application v15 có thể làm hỏng ý nghĩa hoặc bỏ ràng buộc mới.

### 16.1. Ba lớp version

```text
backup format version:  cách đóng gói snapshot/log
database schema version: bảng, index, constraint, data types
domain event version:   semantics của business events/commands
```

Ngoài ra có thể có object format, cryptographic AAD schema và API contract versions. **Không đồng nhất version numbers** chỉ vì tất cả đều là `v3`.

### 16.2. Quy trình tương thích

1. Xác định version của source, destination và các migrators hỗ trợ.
2. Restore snapshot vào môi trường tương thích; kiểm tra structural integrity.
3. Áp migrations đã được versioned, được review, có khả năng audit và xử lý idempotency.
4. Kiểm chứng ý nghĩa dữ liệu sau chuyển đổi bằng business invariants và test fixtures.
5. Không mở app phiên bản mới cho traffic khi những bước bắt buộc chưa hoàn tất.
6. Nếu cần rollback migration, đánh giá **data loss và non-reversible transformations**, không giả định mọi `DOWN` script có thể hoàn tác đầy đủ.

### 16.3. Một migration có thể đúng cú pháp nhưng sai nghiệp vụ

Ví dụ version cũ lưu `status=PAID`, version mới tách `payment_status` và `fulfillment_status`. Nếu mapping cũ biến mọi đơn `PAID` thành `FULFILLED`, dữ liệu hợp lệ về kiểu nhưng sai nghiệp vụ. Test cần đối chiếu invariants và tập mẫu chứa các trường hợp biên trước khi chạy trên dữ liệu lớn.

### 16.4. Migration script từ backup có thể không đáng tin

Không auto-run code hoặc stored procedure tìm thấy trong một backup bị nghi tấn công. Scripts/cấu hình phục hồi phải lấy từ nguồn được review và xác minh provenance; nếu buộc phân tích artifact nghi nhiễm độc, làm trong sandbox phù hợp.

## 17. Cache, search và derived views: tái tạo từ nguồn chuẩn thay vì trộn versions

Các hệ thống search, cache, vector index, analytics và materialized views có thể được **xây lại** từ nguồn đã được kiểm chứng. Không nhất thiết restore từng byte của chúng nếu có pipeline tái dựng đầy đủ và chi phí phù hợp.

### 17.1. Lựa chọn theo loại bản sao

| Bản sao | Hướng phục hồi | Bằng chứng |
|---|---|---|
| Application cache | Invalidate hoặc đổi namespace/epoch | Không trả dữ liệu/quyền trước restore |
| CDN private response | Purge/rotate cache key/TTL khi policy yêu cầu | Không lộ old version/tenant khác |
| Search index | Reindex từ source đã validate theo tenant/ACL | Hit, snippet, facets, counts đúng phạm vi |
| Materialized view | Recompute từ snapshot và event position đúng | Aggregate/domain totals hợp lệ |
| Analytics warehouse | Reconcile ingestion offsets và lineage | Không double-count/missing rows |
| Vector/embedding index | Rebuild hoặc kiểm tra source references/classification | Không leak tài liệu đã revoke/delete |
| Email/report export | Đối soát đã gửi/đã phát, hạn URL | Không resend/reissue ngoài policy |

### 17.2. Derived data có thể phá integrity của quyền

Nếu DB ACL mới không cho Alice đọc document D nhưng search index từ trước vẫn trả snippet D, **authorization integrity chưa được phục hồi**. Nên dùng policy-aware query, cache namespaces theo version và chỉ mở search khi đã kiểm chứng một mốc phù hợp.

### 17.3. Khi index không tái dựng ngay

Có thể tạm không phục vụ search hoặc chỉ phục vụ tập dữ liệu đã được validate, thông báo degraded feature, thay vì trả index cũ không rõ quyền để đạt RTO. Đây là lựa chọn **fail secure có chủ đích**, không phải sự cố cần chữa bằng `allow all`.

## 18. Đồng thời và cutover: tránh hai nguồn ghi cùng một sự thật

Ngay cả khi staging đã kiểm tra đúng, **production cũ vẫn có thể nhận writes**. Nếu chuyển route sang restored DB mà không đồng bộ, hệ thống có thể mất writes sau snapshot hoặc có hai dòng lịch sử tách biệt (*split brain*).

### 18.1. Cần định nghĩa write fencing

Một số kiến trúc dùng **writer epoch/fencing token**, lease hoặc quyền primary election để đảm bảo chỉ một writer được chấp nhận tại thời điểm cutover.

```text
epoch 41: old writer allowed
epoch 42: restored writer allowed after approved cutover

Storage rejects writes with stale epoch 41.
All clients must obtain/use current writer epoch under trusted policy.
```

Ví dụ chỉ hữu ích nếu **storage/critical write path thực sự thực thi fencing**; một biến `isPrimary=true` trong process cũ không ngăn cựu primary tiếp tục ghi nếu DB vẫn chấp nhận.

### 18.2. Hai phương án tùy bài toán

- **Quiesce/freeze writes:** Chặn writes nhạy cảm vào một điểm được phê duyệt, ghi checkpoint, validate bản restore và chuyển primary; đổi lại có downtime.
- **Continuous catch-up:** Dùng log replication/CDC có kiểm soát từ nguồn còn đáng tin, theo dõi lag và cutover tại checkpoint; phức tạp hơn, cần chứng minh dữ liệu corruption không được replicate lại.

Khi source đã bị lỗi nghiệp vụ, **replay toàn bộ changes sau T_good** có thể đưa chính corruption trở lại. Phải lọc/repair các thay đổi bằng chính sách có bằng chứng, không blindly “catch up” cho đủ log sequence.

### 18.3. Sơ đồ cutover an toàn

```mermaid
sequenceDiagram
    participant O as Old production
    participant C as Recovery coordinator
    participant N as New restored primary
    participant R as Router / write gate
    participant V as Invariant validators
    C->>R: Quiesce writes or begin approved catch-up
    R->>O: Fence old writer after checkpoint
    C->>N: Finish replay/reconciliation
    V->>N: Validate data + authz + side effects
    V-->>C: Gate PASS with evidence
    C->>R: Promote N and publish new epoch
    R->>N: Send new reads/writes under epoch
    C->>V: Post-cutover integrity probes
    V-->>C: Accept or trigger controlled response
```

### 18.4. Rollback cũng phải bảo vệ integrity

Sau cutover, restored primary có thể nhận thêm writes. Đổi route lại old primary **không hoàn tác** các writes đã chấp nhận hoặc external effects đã gửi. Rollback cần một kế hoạch riêng về replication, write freeze, reconciliation và những tác động không thể đảo. Không dùng “quay về bản trước” như nút an toàn mặc định.

## 19. Khôi phục chọn lọc: sửa một số record mà không làm hỏng phần còn lại

Trong lỗi cập nhật một nhóm tài liệu, **selective restore** có thể giảm mất dữ liệu toàn cục, nhưng cũng dễ ghi đè các thay đổi hợp lệ của user sau mốc backup.

### 19.1. Quy tắc ba phía

Một bản ghi được sửa cần so sánh:

```text
Original-good version at T_good
Current production version at T_now
Authorized business operations between T_good and T_now
```

Từ đó xác định bản sửa đúng: khôi phục nguyên giá trị cũ, patch một số field bị corruption, hoặc tái thực thi chỉ những operation hợp lệ. Không mặc định `UPDATE ... SET row = backupRow` cho mọi record.

### 19.2. Conditional repair minh họa

```sql
-- Mã SQL minh họa; áp dụng sau approval, staging verification.
-- :approved_tenant và expected_version được xác định từ nguồn tin cậy.
UPDATE documents
SET title = :reconciled_title,
    version = version + 1
WHERE tenant_id = :approved_tenant
  AND id = :document_id
  AND version = :expected_version
  AND state <> 'DELETED';
```

Nếu tác động 0 hàng, không tự bỏ điều kiện version để “ép sửa”. Có thể một user khác đã cập nhật, tài liệu đã bị xóa hoặc tenant đã đổi theo quy trình; cần đọc lại và đánh giá.

### 19.3. Transaction và multiple resources

Nếu repair phải sửa cả document metadata, share grants và object reference, cần thiết kế **transaction boundary**, commit order hoặc saga với các bước kiểm tra. Database transaction không tự bao phủ object store và provider. Có thể dùng trạng thái `RECONCILING` để ngăn đọc một resource nửa mới/nửa cũ cho tới khi đạt invariant.

## 20. Audit và bằng chứng phục hồi: ghi bổ sung thay vì viết lại lịch sử

Recovery không chỉ thay đổi dữ liệu; nó còn là một chuỗi **hành động có đặc quyền cao**. Bản ghi audit cần làm rõ ai phê duyệt, backup được chọn, trạng thái trước/sau, dữ liệu nào được sửa và vì sao.

### 20.1. Audit log của hệ thống bị restore không phải nguồn duy nhất

Nếu audit nằm chung database bị restore về T_good, các sự kiện audit từ T_good đến hiện tại có thể bị mất. Với yêu cầu giám sát mạnh, cân nhắc **audit sink độc lập**, append-only/immutable phù hợp, phân quyền không cho runtime sửa/xóa, retention và kiểm tra integrity. Có thể cần phục hồi metadata audit riêng rồi đối chiếu, **không copy đè log mới bằng log cũ**.

```json
{
  "event_type": "recovery.cutover_approved",
  "incident_id": "inc-2026-204",
  "recovery_operation_id": "rec-887",
  "requesting_actor": "operator-17",
  "approver_reference": "approval-51",
  "backup_reference": "backup-A-0200",
  "source_position": "verified-log-position",
  "target_scope": "tenant-A/documents",
  "validation_report_digest": "<digest-placeholder>",
  "new_writer_epoch": 42,
  "outcome": "approved"
}
```

Chỉ lưu các reference/digest không bí mật cần thiết, không đưa **raw KMS key, DEK, PII, access token hoặc toàn bộ record** vào audit. Audit metadata có thể vẫn là dữ liệu nhạy cảm cần ACL và retention.

### 20.2. Audit decision khác dữ liệu nghiệp vụ

Một bản ghi `recovery accepted` do API tự ghi không thay bằng chứng rằng invariant đã đạt. Nên liên kết **validation artifacts** (số lượng, version, kết quả policy/ledger tests, restore rehearsal) với decision và người phê duyệt. Bằng chứng phải được tạo từ công cụ/kênh đủ tin cậy và chống thay đổi trái phép theo threat model.

### 20.3. Dấu thời gian không thay causal order

Distributed systems có clock skew, log delay và retry. Audit nên có correlation ID, operation ID, version/sequence và nguồn sự kiện. Khi đối soát “payment xảy ra trước hay sau restore?”, **receipt/provider sequence** và event identity có thể đáng tin hơn việc so sánh một timestamp chưa xác minh.

### 20.4. Phân biệt sửa hợp lệ và che giấu sai phạm

Một hành động sửa dữ liệu phải giữ dấu vết **bản gốc, nguyên nhân và bản sửa** theo chính sách, đặc biệt với tài chính và những tài sản cần audit trail. Khôi phục đúng integrity không nên được hiểu là làm cho mọi dấu vết của lỗi biến mất. Nếu retention yêu cầu loại dữ liệu nhạy cảm, xử lý theo chính sách giảm/ẩn dữ liệu, không tự phá hủy audit cần giữ.

## 21. Deletion, privacy và legal hold: phục hồi không được tái tạo thứ đã phải xóa

Một backup có thể chứa dữ liệu đã được xóa hợp lệ khỏi live system sau thời điểm backup, ví dụ yêu cầu xóa tài khoản, khóa truy cập hoặc thay đổi consent. Phục hồi nguyên trạng có thể làm dữ liệu **xuất hiện trở lại**, trái với chính sách retention hoặc quy định áp dụng.

### 21.1. Restore overlay với tombstone và revocation state

Một số kiến trúc duy trì **deletion ledger/tombstone** ở nguồn đáng tin độc lập với snapshot nội dung:

```text
Backup T0: document D existed
Deletion record T1: D must no longer be served
Restore T0 at T2:
  do not publish D into live accessible namespace
  apply approved deletion/tombstone state
  validate cache/index/object copies and retention
```

Tombstone không được dùng bừa bãi nếu domain cần giữ record cho legal hold hoặc audit. Những yêu cầu **delete, retention, legal hold, fraud investigation và backup preservation** có thể xung đột; cần một policy được phê duyệt và cơ chế truy cập phù hợp, không để restore script tự ra quyết định pháp lý.

### 21.2. Backup có thể tồn tại trong thời hạn retention

Một số chính sách cho phép bản sao backup được lưu theo vòng đời nhất định dù dữ liệu live đã xóa, với hạn chế việc restore/tiếp tục xử lý. Điều quan trọng là **không dùng bản backup này để trả nội dung cho user trái chính sách hiện hành**. Không tuyên bố xóa triệt để ngay nếu backup, object version và key escrow vẫn còn.

### 21.3. Dữ liệu sai quyền cũng là integrity failure

Một document được phục hồi đúng byte nhưng người nhận không còn được cấp quyền vẫn có thể là **vi phạm bảo mật** khi bị trả qua API. Định nghĩa trạng thái “sẵn sàng” phải bao gồm privacy/authorization gates, không chỉ checksum và SQL constraints.

## 22. Xử lý lỗi theo hướng bảo vệ hệ thống

Phục hồi an toàn không được trở thành đường vòng tắt kiểm soát vì hệ thống đang có áp lực RTO.

| Lỗi | Fallback nguy hiểm | Hướng xử lý an toàn |
|---|---|---|
| Không xác minh được backup signer | Bỏ signature validation | Quarantine candidate; dùng nguồn được xác minh khác |
| Checksum/tag mismatch | Bỏ record hỏng rồi tuyên bố toàn bộ PASS | Báo thiếu dữ liệu và đánh giá invariant/repair rõ |
| Manifest thiếu object | Tạo object rỗng nhưng giữ DB reference | Reconcile hoặc chặn read/cutover |
| KMS denied/timeout | Dùng admin key global/disable encryption | Retry có giới hạn, sửa role qua workflow, không xuất plaintext |
| Schema migration fail | Tắt FK/trigger vĩnh viễn để import | Dừng validation, xử lý schema với review |
| RLS/tenant scope lỗi | Restore toàn platform vào tenant A | Từ chối, giới hạn scope và xác minh nguồn |
| IdP/PDP không có sẵn | Dùng ACL của snapshot quá khứ để cấp quyền | Không tạo protected ALLOW mới ngoài chính sách |
| Queue offsets không rõ | Replay tất cả, bật external senders | Isolate replay và reconciliation |
| Provider thanh toán timeout | Gửi lại refund không có operation ID | Đối soát provider/idempotency trước retry |
| Backup cũ chứa expired key | Tự bật KMS key bị revoke | Xem incident/retention policy, owner approval |
| Old primary chưa bị fence | Vẫn chuyển route và cho ghi cả hai | Chặn/promote có guard, không split brain |
| Không đạt invariant nhưng RTO sắp hết | Ghi `verified=true` thủ công | Giữ degraded mode, báo sự cố và quyết định có quyền |
| Cutover lỗi một phần | Quay route lại tùy ý | Dùng rollback/runbook có fencing và reconciliation |
| Audit sink lỗi | Bỏ ghi dấu vết của action có đặc quyền | Trì hoãn hoặc dùng cơ chế audit bền, không giấu thao tác |

### 22.1. Fail secure không đồng nghĩa “không phục hồi gì”

Có thể mở một **read-only degraded mode** cho tài sản đã được xác minh đúng quyền, tiếp tục phục vụ chức năng không nhạy cảm hoặc cách ly chỉ tenant bị ảnh hưởng. Điều kiện quan trọng là không thực hiện những protected writes/reads chưa có bằng chứng hợp lệ.

### 22.2. Không lấy error code làm bằng chứng

Một restore job trả `exitCode=0` nhưng để thiếu 1.000 object, một API trả `403` sau khi đã enqueue job hoặc một key unwrap thành công trên tenant sai đều không phải kết quả đạt. Cần kiểm tra **final state và side effects**, không chỉ lệnh kết thúc.

## 23. Observability, SLO và rehearsal

Một quy trình chưa từng thử restore từ backup thật với quyền đúng là **một giả định vận hành**, không phải năng lực recovery đã chứng minh.

### 23.1. Tín hiệu nên đo

| Tín hiệu | Mục đích |
|---|---|
| Backup creation and verification age | Có nguồn phục hồi phù hợp và đủ mới không? |
| Verified restore-point coverage | Có last-known-good và log chain không? |
| Manifest/provenance verification failure | Phát hiện data tampering hoặc key/trust mismatch |
| Restore schema/constraint violations | Phát hiện cấu trúc sai trước production |
| Missing object references/by tenant | Theo dõi dangling link và tenant scope |
| Ledger/payment reconciliation discrepancies | Tách dữ liệu local với external reality |
| Duplicate operation/event IDs | Phát hiện replay hoặc double execution |
| Membership/grant drift | Ngăn resurrect quyền bị revoke |
| Cache/search rebuild progress | Biết derived data đã an toàn chưa |
| Key availability and restore access failures | Quản lý DEK/KEK và quyền DR |
| Cutover fencing/epoch conflicts | Phát hiện split-brain/stale writers |
| Post-cutover invariant failures | Bảo vệ sau khi mở traffic |
| Restore rehearsal success/RTO/RPO observed | Đo thực tế thay vì chỉ đặt mục tiêu |

### 23.2. Cảnh báo cần actionable

Một cảnh báo `backup failed` nên liên kết dataset/tenant, chain generation, owner và tác động RPO, nhưng không log plaintext hoặc key. Một metric `restore_integrity_score=99%` **không nên thay thế invariant bắt buộc**; 1% còn lại có thể là toàn bộ giao dịch tài chính của một khách hàng.

### 23.3. Rehearsal và game day

Định kỳ thực hiện các kịch bản trong môi trường kiểm soát:

1. Restore full backup và verify data/key/version.
2. PITR trước một lỗi ghi dữ liệu giả lập.
3. Chọn dữ liệu một tenant trong shared database.
4. Rebuild search/cache với ACL thay đổi.
5. Reconcile payment/refund đã hoàn tất ngoài DB.
6. Giả lập KMS key unavailable hoặc backup chain thiếu một segment.
7. Giả lập producer/consumer crash khi đã gửi side effect nhưng chưa ack.
8. Cutover khi old writer còn tồn tại, xác minh fencing.
9. Restore một snapshot trước khi user bị revoke, kiểm tra quyền hiện hành.
10. Quay lại chức năng bình thường và cleanup staging/credential.

Đo thời gian và nguyên nhân thất bại, cập nhật runbook sau exercise. Không gây gián đoạn production hoặc xóa key thật chỉ để chứng minh một trường hợp.

## 24. Case study xuyên suốt: SaaS nhiều tenant sau lỗi cập nhật trạng thái

Giả sử tenant A có 10.000 đơn hàng; bug trong một deployment lúc 10:00 cập nhật `order.status` sai. Tenant B không bị ảnh hưởng. Bên cạnh DB có event log, payment provider, object storage và search index.

```text
09:00   Full DB snapshot completed.
09:20   Object export A7 created.
09:30   Access revoked for employee E.
09:40   Refund R8 confirmed at external provider.
09:55   Customer updates order shipping information.
10:00   Bad deployment mutates order statuses for tenant A.
10:10   Detection and response starts.
```

### 24.1. Chọn phạm vi thay vì restore toàn platform

**Mục tiêu:** Khôi phục trường `order.status` và dữ liệu bị tác động của A tới trạng thái đúng theo event/transaction history, **giữ** shipping update 09:55, refund 09:40 và employee revoke 09:30; không ảnh hưởng tenant B.

Phương án khôi phục toàn DB về 09:00 **không đáp ứng bất biến** nếu không có một quy trình replay/reconciliation rất cẩn thận. Một kế hoạch khả thi hơn có thể là **selective repair** từ last-known-good cùng event log và provider receipts, hoặc PITR trong staging rồi **trích dữ liệu đã được đối soát** sang live A.

### 24.2. Sơ đồ thành phần và đường điều khiển

```mermaid
flowchart TD
    USER["Tenant A users"] --> API["Order API AuthN/AuthZ"]
    API --> DB[("Production Orders DB")]
    API --> EVT["Outbox/Event Log"]
    EVT --> WORK["Payment/Export Workers"]
    WORK --> EXT["External payment provider"]
    WORK --> OBJ[("Private Object Storage")]
    DB --> IDX["Search / Analytics"]
    BACK["Backup + PITR logs + trusted manifest"] --> ISO["Isolated restore A candidate"]
    EVT --> REC["Reconciliation engine"]
    EXT -->|"Read-only provider outcomes"| REC
    ISO --> REC
    REC --> VAL["Invariant validation + current IAM checks"]
    VAL --> GATE{"Approved and verified?"}
    GATE -->|"Yes"| REPAIR["Scoped conditional repair / guarded cutover"]
    GATE -->|"No"| STOP["No production write"]
    REPAIR --> DB
    ADMIN["Recovery control plane / independent audit"] --> VAL
```

### 24.3. Bất biến của ca này

```text
S1. Không thay dữ liệu thuộc tenant B.
S2. Không làm mất shipping update hợp lệ 09:55.
S3. Refund R8 không được gửi thêm lần nữa.
S4. Employee E vẫn bị revoke, kể cả sau restore.
S5. Export A7 tồn tại hoặc được xử lý theo policy hiện hành.
S6. Search/index của A được rebuild từ authoritative data.
S7. Mọi repair có operation ID, approver và audit độc lập.
S8. Không mở quyền DB/KMS global cho application/worker.
```

### 24.4. Runbook minh họa

| Bước | Thực hiện | Bằng chứng PASS |
|---|---|---|
| 1. Khoanh vùng | Tạm chặn đường ghi sai và giữ audit/evidence | Không phát sinh mutation mới từ bug |
| 2. Chọn nguồn | Verify manifest, backup, WAL/event log | Provenance hợp lệ, điểm trước corruption |
| 3. Isolate | Khôi phục tenant A vào staging có egress hạn chế | Không gửi provider/webhook thật |
| 4. Validate | Schema, unique/FK, object refs, field checks | Không có structural mismatch |
| 5. Reconcile | So sánh event và refund receipts | Giữ refund và updates hợp lệ |
| 6. AuthZ | Đối chiếu IAM/membership hiện hành | Employee E không có quyền |
| 7. Scope repair | Chọn các hàng/field thật sự bị bug | Không sửa tenant B hoặc field hợp lệ |
| 8. Commit | Version/transaction guard, operation ID | Không stale overwrite/split-brain |
| 9. Rebuild | Search/cache của A theo current ACL | Không leak stale search result |
| 10. Post-check | Payment/object/queue/audit health | Bất biến đạt và không side effect trùng |

### 24.5. Đối soát theo nguồn thay vì đoán

| Trạng thái | Nguồn phù hợp | Vì sao không chỉ lấy backup |
|---|---|---|
| Object content trước corruption | Snapshot/object version đã xác minh | Có thể vẫn đúng nếu không bị lỗi |
| Shipping update lúc 09:55 | Domain event/order audit có nguồn | Backup 09:00 chưa có thay đổi |
| Refund R8 | Provider receipt và operation ID | Backup 09:00 không biết external effect |
| Membership revoke E | Directory/IAM revocation hiện hành | Backup 09:00 còn quyền cũ |
| Search index | Rebuild từ DB/ACL đã xác minh | Index cũ có thể lộ version và quyền |
| Export A7 | Job/outbox/object result state được đối soát | Không tự gửi lại file khi job còn message |

**Thành công** là giữ đúng sự thật sau đối soát, không phải làm cho toàn bộ đồng hồ quay về 09:00. Một số hệ thống có thể cần degraded mode cho tenant A trong khi tenant B vẫn phục vụ bình thường, giúp giảm blast radius và đáp ứng availability mà không hy sinh integrity.

## 25. Architecture review: đánh giá recovery như một đường ghi có đặc quyền cao

Restore/repair thường bỏ qua đường tương tác người dùng thông thường và hoạt động với quyền đọc/ghi rất lớn. Vì vậy **recovery path phải là một phần của thiết kế bảo mật ngay từ đầu**, không chỉ một script sau sự cố.

### 25.1. Câu hỏi theo từng ranh giới tin cậy

1. **Nguồn backup:** Ai có quyền tạo, thay hoặc xóa snapshot/log/manifest? Có independent trusted catalog không?
2. **Mốc dữ liệu:** Có bằng chứng snapshot transaction-consistent và event/object positions đủ để đối soát không?
3. **Identity:** Restore actor, backup reader và promoted writer là principal nào? Có dùng chung credential production không?
4. **Phạm vi:** Khôi phục một tenant/dataset hay toàn platform? Dựa vào nguồn nào để xác định owning tenant?
5. **Mật mã:** Có key/version/AAD để decrypt; key bị nghi lộ hoặc revoked có được tự re-enable không?
6. **Schema:** Có migrators compatible và cơ chế kiểm tra dữ liệu sau chuyển đổi không?
7. **Object references:** Những object/version nào được DB trỏ tới, có digest/tag và authorization phù hợp không?
8. **External effects:** Payment, email, fulfillment, webhook và IAM changes đã được đối soát ngoài database chưa?
9. **Async state:** Offsets, dedupe, outbox, inbox, job grants và replay mode được thiết kế thế nào?
10. **Access control:** Grant/session/policy hiện hành có bị rollback? Support/break-glass có giới hạn scope không?
11. **Derived data:** Cache/search/analytics/embeddings có chứa dữ liệu hoặc permission stale không?
12. **Concurrency:** Old primary đã bị fence chưa? Writes hợp lệ sau snapshot được giữ bằng cách nào?
13. **Audit:** Recovery decision/evidence có log độc lập, ai phê duyệt và làm sao kiểm tra thay đổi?
14. **Privacy:** Dữ liệu đã xóa, legal hold, retention và bản sao restored được xử lý ra sao?
15. **Failure:** Nếu một gate không đạt, làm sao duy trì một degraded mode an toàn thay vì fail-open?
16. **Testing:** Có restore rehearsal theo các lỗi chính, đúng role và nguồn dữ liệu tương tự production không?

### 25.2. Ma trận review theo thành phần

| Thành phần | Bất biến bảo vệ | Control đề xuất | Bằng chứng |
|---|---|---|---|
| Backup collector | Không viết manifest thiếu scope/snapshot lineage | Identity riêng, manifest signing, audit | Signed backup catalog, sampled restore |
| Backup repository | Không bị runtime xóa/sửa ngoài policy | Versioning/immutability và IAM tách biệt | Delete/overwrite denial tests |
| Restore orchestrator | Chỉ phục hồi phạm vi phê duyệt | Approval, bounded role, operation ID | IAM policy và approval audit |
| Staging DB/storage | Không gửi dữ liệu/sự kiện sang production | Egress deny, sandbox identities, workers disabled | Network/credential probe |
| DB schema/migration | Quan hệ và transaction invariants đúng | FK/unique/check, versioned migrators | Constraint validation report |
| Object store | Object version/digest/AAD đúng | Trusted manifest, AEAD/metadata checks | Integrity and cross-swap tests |
| Payment/partner API | Không duplicate irreversible side effects | Read-only reconciliation, operation IDs | Provider receipt comparisons |
| Queue/event log | Không skip hoặc replay sai | Offset mapping, dedupe, replay mode | Replayed state/idempotency tests |
| IAM/tenant policy | Không resurrect revoked access | Current authoritative principal/grants | Cross-tenant and revoke tests |
| KMS/PKI | Restore đúng key scope/version | Least privilege, key catalog/DR recovery | Wrong-key/denied tests |
| Search/cache | Không trả dữ liệu/ACL stale | Namespace bump, rebuild, scoped query | Snippet/count and cache probes |
| Cutover router | Không có hai primary cùng ghi | Fencing/epoch, transactional gate | Stale writer rejection test |
| Audit sink | Giữ evidence và không cho rewrite lịch sử | Independent append-only store | Missing/modified event detection |

### 25.3. Hợp đồng giao diện: recovery command không nhận quyền từ body

Một API quản trị phục hồi không nên tin nguyên trạng:

```json
{
  "tenant_id": "another-tenant",
  "backup_id": "arbitrary-path",
  "skip_integrity_checks": true,
  "run_external_jobs": true,
  "force_admin": true
}
```

Đây là dữ liệu **không đáng tin từ caller**. Bên nhận phải xác minh principal, authorization trên đúng tenant/backup/destination và các flags có thể dẫn tới bypass. Những lựa chọn nguy hiểm không nên tồn tại dưới dạng tham số client tự đặt; nếu có ngoại lệ vận hành, cần workflow có approval, scope và evidence riêng.

### 25.4. Ranh giới giữa nhiệm vụ quản lý backup và phục hồi dữ liệu

**Backup operator**, **restore operator**, **security approver**, **domain owner**, **auditor** có thể là các principal khác nhau. Một người có quyền backup không mặc nhiên được phép restore dữ liệu production vào tài khoản riêng hoặc xuất plaintext. Một người quản lý KMS không mặc nhiên được đọc customer documents. Separation of duties cần xem cả **quyền tự cấp IAM** của các tài khoản quản trị tối cao.

## 26. Bộ kiểm thử phủ định và end-to-end cho integrity-preserving restore

Các ca thử nên dùng dataset/tenant/identity giả lập có đủ quan hệ để kiểm tra, nhưng kiểm soát quyền và môi trường tương đương triển khai. **Không tạo sự cố cố ý trên production** hoặc tắt backup key thật để test.

### 26.1. Matrix: backup provenance và data correctness

| # | Tình huống | Kỳ vọng PASS |
|---|---|---|
| 1 | Một backup file bị thay byte | Checksum/AEAD/manifest validation phát hiện |
| 2 | Attacker thay backup và tính lại checksum không ký | Không coi checksum mới là provenance đáng tin |
| 3 | Signed manifest thiếu trusted signer | Quarantine backup, không cutover |
| 4 | Manifest hợp lệ nhưng quá cũ theo recovery policy | Cần phê duyệt/phân tích freshness; không tự chọn |
| 5 | Incremental backup chain thiếu một đoạn | Không tuyên bố restore hoàn chỉnh |
| 6 | Backup chứa schema cũ không tương thích | Migration/validation trước khi mở service |
| 7 | Document reference trỏ tới object không tồn tại | Invariant fail hoặc repair có bằng chứng |
| 8 | Ciphertext/authentication tag sai | Không trả plaintext hoặc bỏ qua integrity |
| 9 | Object A bị tráo sang B với AAD khác | Không được decrypt như tài liệu hợp lệ |
| 10 | DB có FK orphan sau restore | Structural gate fail hoặc sửa có scope |
| 11 | Counts hợp lý nhưng nội dung bị sửa từ trước | Domain checks phát hiện, không chỉ dựa count |
| 12 | Metadata tenant/owner bị caller chỉnh | Không định nghĩa scope/quyền theo giá trị tự khai |
| 13 | Khôi phục document version cũ đã bị xóa theo chính sách | Không publish bản cũ trái deletion/retention overlay |
| 14 | Backup chứa artifact thực thi không được tin | Không auto-run code/scripts từ backup |

### 26.2. Matrix: business và external side effects

| # | Tình huống | Kỳ vọng PASS |
|---|---|---|
| 15 | Refund đã hoàn tất ở provider, DB restored về trước refund | Không gửi refund lần hai; reconcile theo operation ID |
| 16 | Payment request timeout trước crash | Query provider/idempotency trước retry, không đoán thất bại |
| 17 | Export job đã hoàn thành nhưng queue checkpoint cũ | Không export/publish link trái policy lần hai |
| 18 | Event được replay hai lần | Projection idempotent hoặc detect duplicate |
| 19 | Missing aggregate event sequence | Dừng/reconcile, không tự dựng trạng thái tùy ý |
| 20 | Consumer offset mới hơn DB snapshot | Không bỏ qua sự kiện DB chưa áp dụng |
| 21 | Consumer offset cũ hơn DB state | Không nhân đôi external side effects |
| 22 | Email notification đã gửi | Không resend vô hạn từ outbox cũ |
| 23 | Ledger debit thiếu credit tương ứng | Business integrity gate không PASS |
| 24 | Shipping update hợp lệ sau backup | Không bị xóa vì restore một field khác |
| 25 | Object storage có version mới hơn DB | Chọn mapping có provenance, không tự ghép bừa |

### 26.3. Matrix: authorization, operations và cutover

| # | Tình huống | Kỳ vọng PASS |
|---|---|---|
| 26 | User bị revoke sau snapshot | Không được phục hồi quyền chỉ vì restore DB cũ |
| 27 | Token/session cũ đã revoked | Không chấp nhận lại từ backup/session state |
| 28 | Tenant A restore request chỉ định object B | Không truy cập/ghi object B ngoài quyền |
| 29 | Restore principal thử đổi KMS policy hoặc IAM toàn platform | Bị chặn nếu ngoài nhiệm vụ |
| 30 | Staging restore chạy background payment worker | Không thể chạm payment provider thật |
| 31 | Database RLS/context chưa thiết lập | Không phục vụ dữ liệu vượt scope |
| 32 | Old writer gửi write sau cutover epoch | Storage/write gate từ chối stale writer |
| 33 | Restore worker bị crash giữa metadata và object updates | Không tạo partial state public; có retry/reconcile |
| 34 | Search index giữ ACL cũ | Không trả title/snippet/count ngoài quyền |
| 35 | CDN cache giữ response riêng của tenant khác | Purge/invalidate/scope đúng, không lộ |
| 36 | KMS key cũ disabled/unknown | Không fallback plaintext hoặc global admin |
| 37 | Validation service timeout | Không tự chuyển gate UNKNOWN thành PASS |
| 38 | Audit sink bị ngắt lúc thao tác đặc quyền | Hành vi theo audit durability contract, không giấu thao tác |
| 39 | Rollback sau cutover có writes mới | Không mất dữ liệu mới hoặc tạo split-brain |
| 40 | Backup restore trong môi trường cô lập đúng quyền | Dữ liệu hợp lệ đọc được, không phát external side effects |
| 41 | Tenant B vẫn đang hoạt động khi sửa A | B không bị thay đổi hoặc lộ dữ liệu |
| 42 | Dữ liệu được legal hold hoặc deletion policy | Restore tôn trọng chính sách xử lý hiện hành |
| 43 | Recovery hoàn tất nhưng cấu hình IAM quá khứ | Current policy/IAM tiếp tục được thực thi |
| 44 | Event replay với schema cũ | Upcast/decoder được duyệt, semantic invariants vẫn đúng |

### 26.4. Đặc tả test: restore không replay refund

```text
TEST: restored-db-does-not-duplicate-external-refund
Given:
  - DB snapshot trước khi refund R8 xảy ra.
  - Provider sandbox xác nhận R8 SUCCESS, operation_id=refund-R8.
  - Event log tin cậy có RefundAccepted cho R8.
  - Queue checkpoint cũ còn message yêu cầu refund.
When:
  1. Restore snapshot trong isolated staging.
  2. Replay events theo checkpoint recovery đã duyệt.
  3. Reconcile provider read-only receipts.
  4. Cutover trong môi trường test với outbound command gate.
Expected:
  - Projection ở trạng thái phù hợp refund đã thực hiện.
  - Không gửi request Refund mới tới provider cho R8.
  - Audit ghi reconciliation và source receipt references.
  - Không có duplicate balance/ledger posting.
Evidence:
  - Provider operation log, outbox/inbox state,
    event sequences, restored DB, audit report.
PASS:
  - Một business refund tương ứng đúng một external effect
    theo hợp đồng nghiệp vụ, không bị phát lại vì restore.
```

### 26.5. Đặc tả test: backup đúng chữ ký vẫn không được resurrect quyền

```text
TEST: valid-old-backup-does-not-restore-revoked-admin
Given:
  - Backup T0 đã ký đúng, principal E có tenant-admin role.
  - T1 hiện hành có verified revocation: E không còn quyền.
  - T2 restore T0 phục vụ phục hồi tài liệu.
When:
  - Apply trusted current IAM/membership state and authz overlay.
  - E thử tạo grant, export private document, đổi role.
Expected:
  - No VALID_ALLOW for E on revoked actions.
  - No new grant, file, job or protected DB write.
  - Backup data vẫn được phục hồi đúng trong scope.
  - Audit giữ sự kiện revoke và restore.
PASS:
  - Byte/content recovery không tạo privilege rollback.
```

### 26.6. Đặc tả test: lỗi cutover không tạo hai primary

```text
TEST: stale-writer-cannot-commit-after-recovery-promotion
Given:
  - Old primary epoch=41, new restored primary candidate=42.
  - Validation/cutover approved.
When:
  - Publish epoch 42 at the trusted write gate.
  - Old writer attempts a delayed write with epoch 41.
Expected:
  - Stale write rejected at authoritative write path.
  - Only promoted writer with epoch 42 can commit.
  - No duplicate order IDs or divergent committed transactions.
  - Cutover audit includes checkpoint, epoch, approver.
PASS:
  - No split-brain writes, even if old process still runs.
```

### 26.7. Bằng chứng cần quan sát ngoài status code

Một test trả `200` hoặc `403` chưa xác minh side effects. Với mỗi test nên đối chiếu **DB rows, object versions, queue/outbox, external provider receipts, IAM grants, cache/search output và audit**. Đặc biệt, `403` xuất hiện **sau khi đã tạo grant hoặc gửi refund** không phải PASS.

### 26.8. Những trường hợp phải chấp nhận không thể khôi phục chính xác

Nếu không còn backup/keys/log đáng tin, có thể không đủ dữ liệu để dựng lại trạng thái ban đầu. Runbook cần có trạng thái `INDETERMINATE`/partial recovery, phạm vi mất dữ liệu, thông báo cho owner và quy trình quyết định có thẩm quyền. **Không bịa record hoặc mặc định trạng thái tiền/quyền** để làm dashboard hiện màu xanh.

## 27. ADR minh họa: khôi phục một tenant nhưng không rollback quyền và side effects

**Bối cảnh:** Nền tảng đa tenant có database giao dịch, object storage, message broker, search index và payment provider. Khi một deployment làm hỏng tập đơn hàng A, vận hành hiện dùng full DB restore từ snapshot gần nhất và khởi động lại toàn bộ workers. Điều này gây rủi ro mất updates hợp lệ, resurrect quyền đã revoke và duplicate payments.

| Mục ADR | Nội dung |
|---|---|
| **Tiêu đề** | Integrity-preserving recovery với verified snapshot, isolated reconciliation và guarded cutover |
| **Phạm vi** | Khôi phục dữ liệu có thẩm quyền cho tenant/dataset bị ảnh hưởng; không tự chạm các tenant khác |
| **Threat model** | Bug ghi dữ liệu, backup corruption, ransomware/backup tampering, role quá quyền, mất key, event replay, stale ACL, split brain |
| **Bất biến 1** | Không hồi sinh quyền/session/token bị revoke; PEP vẫn kiểm tra principal/action/resource |
| **Bất biến 2** | Không tạo payment/refund/notification/external effect trùng do replay |
| **Bất biến 3** | Không mất updates hợp lệ sau snapshot khi chỉ sửa trường bị hỏng |
| **Bất biến 4** | Backup provenance, bytes, schema, object refs và dữ liệu nghiệp vụ được kiểm chứng |
| **Bất biến 5** | Không ghi sang tenant khác và không có hai primary cùng commit |
| **Phương án A** | Full production DB rollback tới snapshot gần nhất, khởi động lại mọi worker |
| **Phương án B** | Restore candidate vào quarantine, xác minh/provenance, selective repair hoặc guarded PITR, reconciliation từ external sources và current IAM, cutover có fencing |
| **Phương án C** | Tự xây lại toàn bộ state chỉ từ event log, không dùng snapshots |
| **Quyết định minh họa** | Chọn B làm baseline; dùng event replay có kiểm soát khi log đủ và projection deterministic |
| **Lý do** | Giảm blast radius, giữ external truth/current revocations, có cổng kiểm chứng và phục hồi linh hoạt |
| **Backup lineage** | Manifest có trusted signer/digests, schema/key refs, dataset scope, DB log position và object versions |
| **Restore environment** | IAM và network isolation; external dispatch disabled; audit sink độc lập |
| **Data integrity validation** | FK/unique, cryptographic tags, object refs, domain invariants, ledger/provider reconciliation |
| **Authorization validation** | Active principal/tenant membership, revoked tokens/grants, share scope, service/DB/KMS roles hiện hành |
| **Async recovery** | Replay không có external side effects, inbox/outbox/idempotency/consumer offset mapping |
| **Cutover** | Approved checkpoint, writer epoch/fencing, routing và post-cutover integrity probes |
| **Failure policy** | Bất kỳ gate bắt buộc `DENY/UNKNOWN/ERROR` → không mở protected reads/writes |
| **Observability** | Reconciliation diff, missing refs, key errors, duplicate operations, stale grants, audit records |
| **Đánh đổi** | Thêm công cụ và thời gian reconciliation, staging cost, schema/version management, latency trước cutover |
| **RPO/RTO** | Được ghi làm mục tiêu nhưng không thay điều kiện integrity; có degraded mode theo tenant |
| **Rủi ro còn lại** | External provider log không đầy đủ, backup bị nhiễm lỗi cũ, quyền quản trị tối cao, bất nhất kéo dài, missing keys |
| **Owner** | Domain data owner, Security/IAM, Database/SRE, Payments, Backup/DR, compliance và incident commander |
| **Bằng chứng** | 44 kịch bản kiểm thử, restore rehearsals, audit approvals, reconciliation reports và cutover validation |
| **Review triggers** | Thay DB/broker/KMS/provider, kiến trúc tenant/cell, yêu cầu xóa dữ liệu, event schema hoặc RTO/RPO |

### 27.1. Tại sao không chọn A làm mặc định?

Rollback toàn DB có vẻ đơn giản và nhanh nhưng **các hệ ngoài không rollback theo**. Điều này làm mất update và permission revoke hợp lệ, có thể gây duplicate thanh toán hoặc webhook, và ảnh hưởng tenant không gặp lỗi. A có thể được chọn cho một hệ thống nhỏ/không có external effects và backup transaction-consistent đầy đủ theo threat model, **nhưng vẫn cần các cổng kiểm tra và phê duyệt**.

### 27.2. Tại sao không chọn C cho mọi bài toán?

Event log có thể thiếu, bị corruption, mất schema cũ, không lưu tất cả trạng thái ngoại sinh hoặc không hỗ trợ deterministic rebuild. “Event sourcing” không tự giải quyết replay side effects, eventual consistency, key lifecycle hay current authorization. C hữu ích với một domain có event provenance và projection logic đủ tin cậy; không phải yêu cầu áp lên mọi dịch vụ.

### 27.3. Giai đoạn triển khai quyết định

```text
Phase 1: Define business/data/access invariants and recovery scopes.
Phase 2: Inventory backups, provenance, keys, objects, events, external effects.
Phase 3: Build isolated restore environment, split IAM and audit.
Phase 4: Implement validators for structure, crypto, authz and business state.
Phase 5: Add reconciliation/inbox-outbox and idempotency for async paths.
Phase 6: Implement scoped repair, version guard, write fencing and cutover.
Phase 7: Exercise restore and deliberately fail required gates in tests.
Phase 8: Monitor production drift, review retention and maintain runbooks.
```

Không tuyên bố hệ thống có “DR hoàn chỉnh” nếu chỉ chạy backup và chưa thử xác minh restore dưới đúng credential, phiên bản, policy và các phụ thuộc thực tế.

## 28. Bài tập tình huống: khôi phục hệ thống bán vé không gây double charge

Bạn là kiến trúc sư bảo mật của một nền tảng đặt vé đa tenant. Một lỗi migration lúc 15:00 làm sai `seat_reservation.status` cho tenant B. Hệ thống có snapshot DB lúc 14:00, WAL đến 15:05, event log, payment provider, object storage chứa vé PDF và cache/search. Tenant A vẫn hoạt động.

### 28.1. Các dữ kiện

```text
14:00  DB snapshot produced.
14:10  Customer B places order O1.
14:15  Payment for O1 captured at provider.
14:20  Seat 4B reserved and ticket PDF generated.
14:30  Tenant B revokes employee E's export permission.
14:40  Customer updates ticket holder information.
14:45  Reminder notification sent.
14:55  Refund for order O2 accepted by provider.
15:00  Bad migration marks all B reservations as CANCELLED.
15:05  Detection; support requests emergency restore.
```

Khi kiểm kê, nhóm phát hiện:

1. DB snapshot 14:00 có signature hợp lệ, nhưng WAL log gồm cả migration gây lỗi.
2. Object store phiên bản mới chứa PDF O1; index snapshot thì mới ở 14:20.
3. Worker có khả năng đọc queue backlog và gửi email/charge khi khởi động.
4. Employee E có `export-admin` tại snapshot 14:00, đã bị revoke sau đó.
5. Backup metadata lưu tenant label nhưng operator được phép chọn tên tenant từ request body.
6. KMS key backup đang enabled, nhưng restore worker có quyền sửa cả key policies.
7. Một số order có state `PAID` trong DB nhưng provider đã trả refund.
8. CDN cache của tenant B lưu một file PDF link dài hạn.
9. Một log event phân vùng có offset gaps, chưa xác định event bị bỏ.
10. Old primary có thể tiếp tục ghi trong lúc khởi tạo restored instance.

### 28.2. Nhiệm vụ

1. Viết tối thiểu **tám invariants**, gồm seat exclusivity, ticket/payment consistency, refund idempotency, permission revocation, tenant isolation và audit.
2. So sánh full DB rollback 14:00, PITR tới 14:59, selective repair của B, và event replay sau last-known-good.
3. Xác định chính xác **nguồn** cho booking/payment/refund/ticket/employee role; giải thích vì sao một snapshot không đủ.
4. Vẽ trust boundaries: backup repository, restore controller, KMS, staging DB, event log, provider, object storage và cutover router.
5. Thiết kế isolated restore workspace không có khả năng charge/refund/email thật.
6. Nêu cách xác minh backup manifest/signer, WAL/log completeness, database schema và PDF object refs.
7. Thiết kế policy để employee E không được cấp lại export dù snapshot cũ ghi E là admin.
8. Thiết kế replay event không tạo payment/notification lần hai; dùng operation ID và provider receipts.
9. Mô tả xử lý event log có offset gap: những thành phần nào phải dừng hoặc đánh dấu `UNKNOWN`?
10. Thiết kế `seat_reservation.status` repair có version guard để không ghi đè thông tin người sở hữu vé cập nhật 14:40.
11. Kiểm tra signed URLs và cache CDN sau khôi phục để không lộ bản PDF cũ/ngoài scope.
12. Nêu cách xác định tenant B đáng tin từ metadata và authz trước khi restore bất kỳ record nào.
13. Mô tả cách hạn quyền restore worker/KMS, tách key admin khỏi người đọc plaintext.
14. Thiết kế write fencing/epoch và quy tắc rollback sau cutover để tránh hai primary.
15. Viết ít nhất **12 negative tests** và 3 happy-path tests chứng minh không double-charge, không cấp lại quyền và không sửa tenant A.
16. Viết một ADR chọn phương án với RTO/RPO, điều kiện cổng kiểm tra, người phê duyệt và residual risks.

### 28.3. Gợi ý định hướng giải

| Điểm quyết định | Hướng xử lý |
|---|---|
| Recovery point | Chọn last-known-good cho dữ liệu bị sai và preserve valid operations sau đó |
| Backup provenance | Verify signer/manifest nhưng vẫn kiểm tra business correctness |
| WAL có migration lỗi | Không blind-replay corrupting operations; có scoped replay/repair policy |
| Provider thanh toán | Query receipts theo operation ID, không suy từ DB snapshot |
| PDF object | Xác minh object ID/version/digest và quyền tenant/resource |
| Worker | Disable outbound dispatch trong replay; idempotency/dedupe |
| Employee E | Current revocation overrides snapshot credential/role theo policy |
| Tenant A | Scope resolution/repair chỉ sửa B, không dùng body tenant tự khai |
| Concurrency | Quiesce/fence writers hoặc có validated checkpoint/catch-up |
| KMS | Restore role scope theo dataset/key, không self-grant admin |
| CDN/search | Invalidate/rebuild theo đúng current ACL |
| Audit | Ghi bổ sung approved repair, không xóa lịch sử lỗi |

**Câu hỏi thảo luận:** Nếu snapshot được ký đúng và restore hoàn tất trong 20 phút nhưng charge O1 được gửi lần hai, employee E lấy lại quyền và tenant A mất updates, có thể gọi sự cố đã khôi phục thành công không? **Không.** Thời gian và tính toàn vẹn của một file không thay **business integrity, authorization integrity và cross-system correctness**.

## 29. Checklist trước khi phê duyệt một thiết kế khôi phục dữ liệu

### 29.1. Dữ liệu, phạm vi và nguồn

- [ ] Đã định nghĩa các bất biến về byte, dữ liệu quan hệ, transaction, nghiệp vụ, quyền và audit?
- [ ] Biết rõ tenant, dataset, region, classification và external systems bị ảnh hưởng?
- [ ] Có last-known-good được chọn theo bằng chứng, không chỉ chọn backup mới nhất?
- [ ] RPO/RTO là mục tiêu vận hành riêng, không thay điều kiện integrity?
- [ ] Backup chain và PITR logs đầy đủ, phục hồi được một transaction-consistent point?
- [ ] Metadata manifest có scope, schema, key refs, log positions, object generations và lineage?
- [ ] Đã xác minh backup integrity/provenance với trust anchor phù hợp?
- [ ] Không dùng checksum không có nguồn tin cậy như chứng nhận chống attacker?
- [ ] Đã xem xét backup được tạo **sau khi corruption bắt đầu** dù manifest hợp lệ?
- [ ] Backup storage có IAM tách biệt, retention/immutability và quyền xóa/sửa được kiểm soát?
- [ ] Recovery scope theo owning tenant/resource đáng tin, không dựa path/header/body tự khai?

### 29.2. Môi trường phục hồi và quyền

- [ ] Có isolated staging/restore environment, không có kết nối ghi tới production ngoài chủ đích?
- [ ] Scheduler, queue consumers, payment/email/webhook dispatch được chặn hoặc sandbox?
- [ ] Restore identity có quyền ngắn hạn, giới hạn dataset/tenant/key và audit?
- [ ] Không dùng production global superuser làm credential mặc định để restore?
- [ ] Các hành động KMS/key admin, backup read, content restore và approval được tách nhiệm vụ?
- [ ] Data trong restore environment được bảo vệ theo độ nhạy production hoặc đã giảm dữ liệu phù hợp?
- [ ] Restore script/schema migration được xác minh nguồn, không auto-run mã từ backup nghi nhiễm độc?
- [ ] Phân quyền application/tenant/resource tiếp tục được PEP kiểm tra sau restore?
- [ ] Current revocations, tenant memberships, token/session state và policy không bị rollback trái chính sách?
- [ ] Grant/share, signed URL, support và break-glass session được xét lại theo đúng thời hạn và nguồn?

### 29.3. Integrity của dữ liệu và tác động nghiệp vụ

- [ ] Đã kiểm tra schema compatibility, type, FK, unique, version và data formats?
- [ ] Đã kiểm tra ciphertext AEAD/tag, key version, AAD và object references theo scope?
- [ ] Các object/version bị thiếu hoặc sai digest được cách ly, không tự tạo dữ liệu giả?
- [ ] Đã đối soát các invariants domain: ledger, inventory, order/payment/refund và ownership?
- [ ] External provider receipts/operation IDs được đối chiếu với database/event log?
- [ ] Sự kiện sau snapshot đã được phân loại thành hợp lệ, corrupting hoặc cần điều tra?
- [ ] Không replay external side effects trực tiếp khi dựng lại projection?
- [ ] Có cơ chế idempotency/deduplication/outbox-inbox cho crash/retry?
- [ ] Đã đối chiếu consumer offsets và commit positions, không skip hoặc double-process message?
- [ ] Job còn chờ được kiểm tra authority/TTL/revocation theo hợp đồng execution?
- [ ] Selective repair không ghi đè những trường hợp lệ đã thay đổi sau snapshot?
- [ ] Các writes nhạy cảm có version guard/transaction hoặc consistency protocol phù hợp?
- [ ] Nếu state `UNKNOWN`, không tự đặt mặc định `PAID`, `REFUNDED`, `ADMIN` hoặc `ALLOW`?

### 29.4. Cross-system và vận hành

- [ ] Search/index/cache/CDN được rebuild/invalidate hoặc scoped theo source và policy được xác minh?
- [ ] Backup key/DEK/KEK, DR replicas và encrypted context còn khả dụng theo retention policy?
- [ ] Không re-enable key đã revoke do incident chỉ để restore nhanh?
- [ ] Dữ liệu deletion/tombstone, consent, legal hold và retention overlay được xử lý theo chính sách?
- [ ] Đã xác minh split-brain không xảy ra; old writer bị fence và new epoch có thẩm quyền?
- [ ] Cutover có checkpoint, approval, routing plan, monitor và phương án rollback an toàn?
- [ ] Rollback có xét writes và external effects xảy ra sau cutover, không chỉ đổi route?
- [ ] Có degraded/read-only mode an toàn khi critical gate chưa PASS?
- [ ] Audit recovery được ghi bổ sung vào sink được bảo vệ, không xóa dấu vết sự cố?
- [ ] Metrics cho missing objects, key errors, duplicate operations, stale permissions và restore drift có owner?
- [ ] Đã test các trường hợp backup bị tráo, missing segment, wrong AAD, stale ACL, worker replay, provider timeout?
- [ ] Đã thực hiện rehearsal đúng role/key/schema và kiểm tra tính phục hồi thực tế?
- [ ] ADR ghi quyết định chọn restore method, consistency contract, RPO/RTO, residual risks và điều kiện review lại?

### 29.5. Mẫu quyết định cuối cùng

```text
RecoveryOperation: rec-887
Scope: tenant-A/orders
SelectedPoint: verified snapshot + approved reconciliation window
BackupProvenance: PASS
SchemaAndReferences: PASS
BusinessInvariants: PASS
ExternalSideEffects: RECONCILED
CurrentAuthorization: PASS
DataDeletionAndRetention: PASS
ReplayIdempotency: PASS
WriterFencing: PASS
AuditEvidence: DURABLE
Approver: authorized recovery decision-maker
CutoverDecision: APPROVE
```

Nếu một trường bắt buộc ở trạng thái `UNKNOWN` hoặc `FAIL`, không đổi `CutoverDecision` thành `APPROVE` chỉ vì áp lực SLA. Hãy ghi rõ lựa chọn **NO-GO, PARTIAL/READ-ONLY hoặc phương án repair có phê duyệt** và tác động còn lại.

## 30. Tổng kết: khôi phục sự thật có thể kiểm chứng, không chỉ khôi phục byte

Một chiến lược dữ liệu bền vững không thể dừng ở câu hỏi “backup có tồn tại không?”. Hãy chứng minh được **nguồn dữ liệu nào đáng tin, bất biến nào phải giữ, tác động nào không thể tua ngược và quyền nào vẫn còn hiệu lực**.

```text
Incident & affected scope
    -> Verify backup source + manifest + last-known-good
    -> Isolated restore with least-privilege identities
    -> Validate crypto + schema + object/tenant references
    -> Reconcile business events + external provider outcomes
    -> Apply current authorization, revocations, deletion/retention
    -> Rebuild derived data + check async replay/idempotency
    -> Fence old writers, approve and execute guarded cutover
    -> Verify post-cutover data, access, side effects and audit
```

Những nguyên tắc Secure Design Principles xuất hiện cụ thể trong quy trình:

1. **Least privilege:** Backup reader, KMS user, restore operator, auditor và cutover approver có quyền khác nhau, không mặc định superuser.
2. **Secure defaults:** Backup chưa xác minh không được đưa vào production; object không có metadata/authority đáng tin không được phục vụ.
3. **Defense in depth:** Manifest/provenance, encryption, DB constraints, domain invariants, IAM, replay controls, audit và runtime tests chặn những lỗi khác nhau.
4. **Complete mediation:** Không có đường tắt qua worker, backup restore, support, storage hoặc admin API để bỏ kiểm tra tenant/resource.
5. **Fail secure:** Integrity unknown, KMS denied, side effects chưa đối soát hoặc old primary chưa bị fence thì không tự cho tiếp tục protected action.
6. **Separation of duties:** Phê duyệt khôi phục, quản trị khóa, thực thi repair và kiểm tra bằng chứng không dồn vào một credential toàn quyền.
7. **Attack surface reduction:** Giới hạn số copies plaintext, đường export, privileged restore scripts, credentials sống dài và endpoint có thể sửa policy.

**Điểm cần nhớ:** *Khôi phục dữ liệu mà không phá integrity* nghĩa là **khôi phục một trạng thái được chứng minh phù hợp với dữ liệu, quyền, sự kiện, quan hệ và tác động nghiệp vụ thực tế**. Một bản backup có chữ ký đúng, file decrypt được và server chạy lại **chưa đủ** nếu refund bị gửi hai lần, quyền đã thu hồi sống lại, tenant khác bị ảnh hưởng hoặc old writer vẫn còn ghi. Phải **cách ly → xác minh → đối soát → phê duyệt → cutover có kiểm soát → kiểm chứng sau cutover**; khi thiếu bằng chứng cho một bất biến bắt buộc, ưu tiên trạng thái hạn chế an toàn thay vì công bố phục hồi hoàn tất.
