# Restore và kiểm tra integrity

## 1. Vì sao khôi phục xong chưa có nghĩa hệ thống đã an toàn?

Khi hệ thống gặp lỗi, bị tấn công hoặc mất dữ liệu, đội vận hành thường cần **restore** từ snapshot, backup hoặc nhật ký giao dịch. Tuy nhiên, việc một công cụ báo `Restore completed` chỉ chứng minh một bước kỹ thuật nào đó đã kết thúc. Nó **không tự chứng minh** dữ liệu khôi phục đúng, đầy đủ, không bị sửa trái phép, ứng dụng nhất quán, quyền truy cập còn hợp lệ hoặc những lệnh gửi ra hệ thống ngoài sẽ không bị thực hiện lặp.

Hãy tưởng tượng một nền tảng đặt hàng có cơ sở dữ liệu Orders, kho tệp hóa đơn, hàng đợi gửi yêu cầu hoàn tiền và dịch vụ định danh. Snapshot database được chụp vào 09:00; một giao dịch hoàn tiền đã thành công ở nhà cung cấp thanh toán lúc 09:20, tài khoản quản trị bị vô hiệu lúc 09:35, thông tin liên lạc khách hàng được xóa đúng chính sách lúc 09:40. Khi sự cố diễn ra lúc 10:00, khôi phục snapshot 09:00 có thể:

- Khôi phục order record với trạng thái trước khi hoàn tiền và khiến worker **gửi yêu cầu hoàn tiền lần nữa**.
- Làm **xuất hiện lại admin role hoặc session** đã bị thu hồi sau 09:00.
- Hồi sinh một record khách hàng đã bị xóa đúng quy trình.
- Tạo tham chiếu tới hóa đơn không còn trong object storage hoặc file không có record tương ứng.
- Khôi phục chính sách dữ liệu cũ, chưa còn phù hợp với tenant hay quyền hiện hành.

Các bytes có thể hoàn toàn **khớp hash của bản backup** nhưng hệ thống vẫn **sai về nghiệp vụ hoặc bảo mật**. Vì vậy cần phân biệt:

1. **Artifact integrity:** bytes và metadata khôi phục có nguyên vẹn theo bằng chứng đã tin cậy hay không?
2. **Structural integrity:** cấu trúc database, file, indexes, schema và quan hệ dữ liệu có hợp lệ không?
3. **Transactional consistency:** các thay đổi đã commit, nhật ký và mốc khôi phục có tạo trạng thái nhất quán không?
4. **Business integrity:** bất biến về số tiền, tồn kho, trạng thái, giao dịch và quyền phê duyệt còn đúng không?
5. **Security integrity:** identity, authorization, keys, tenant boundaries và chính sách xóa có được đối soát với nguồn thẩm quyền hiện hành không?
6. **Recovery integrity:** quy trình restore và promote có đúng nguồn, đúng đích, đúng quyền, có thể kiểm chứng và không tạo side effect ngoài ý muốn không?

Bài **“Restore và kiểm tra integrity”** thuộc chương **Resilience và recovery** của module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Nội dung gắn với mục tiêu module: vận dụng **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ**; nhận diện **ranh giới tin cậy**, giảm **bề mặt tấn công** và đánh giá quyết định kiến trúc trước khi triển khai.

### Kết quả học tập

Sau bài này, bạn có thể:

- Mô tả **end-to-end restore workflow** với các cổng kiểm tra integrity trước khi đưa hệ thống phục hồi vào phục vụ.
- Xác định **nguồn sự thật và giới hạn bảo đảm** của checksum, hash, chữ ký, manifest, backup chain và các bản sao.
- Phục hồi có kiểm soát database, object storage, queues, identity/authorization state, KMS và những giao dịch ngoài hệ thống.
- Thiết kế **quarantine, read-only validation, re-keying, replay/reconciliation, controlled promotion và rollback** theo threat model.
- Xây **ma trận kiểm thử positive/negative, failure injection, restore drills và acceptance evidence** để không nhầm một job thành công với hệ thống hoạt động đúng.

**Thông điệp chính:** *Restore chỉ được xem là đáng tin khi chứng minh được tính toàn vẹn ở đúng phạm vi và thời điểm, đồng thời kiểm tra các ràng buộc bảo mật, nghiệp vụ trước khi mở lại side effect.*

## 2. Những khái niệm cần phân biệt trong recovery

| Khái niệm | Câu hỏi được trả lời | Không thể tự chứng minh |
| --- | --- | --- |
| **Backup** | Có bản sao của dữ liệu phục hồi không? | Bản sao sạch, đủ dependency, key còn dùng được |
| **Snapshot** | Có ảnh trạng thái volume/DB tại một mốc không? | Ứng dụng đa thành phần nhất quán |
| **Replica** | Có bản dữ liệu đồng bộ hoặc gần đồng bộ không? | Chống xóa nhầm, ransomware hoặc corruption đã replication |
| **PITR** (*point-in-time recovery*) | Có thể dựng dữ liệu ở một thời điểm từ base + log không? | Toàn bộ external systems cùng quay về mốc ấy |
| **Restore** | Dữ liệu/artifacts được dựng lại ở target chưa? | Hệ thống an toàn để nhận production traffic |
| **Recovery** | Năng lực nghiệp vụ được khôi phục theo mục tiêu chưa? | Tự phát hiện mọi sai lệch nếu không có acceptance checks |
| **Verification** | Một bằng chứng/thuộc tính có được kiểm tra không? | Những thuộc tính ngoài phạm vi kiểm tra |
| **Reconciliation** | State giữa các nguồn có được đối chiếu, xử lý khác biệt không? | Không còn race hoặc side effects mới về sau |
| **Promotion/cutover** | Hệ thống đã được phép nhận tải thật chưa? | Quyết định đúng nếu thiếu security/business gates |

Một khôi phục thành công có thể gồm **nhiều bước chỉ thành công có điều kiện**:

~~~text
Recovery point discovered
  -> Manifest and provenance verified
  -> Encrypted objects and log chain available
  -> Data restored into isolated target
  -> Structural integrity checked
  -> Transactional/business consistency checked
  -> Identity, authorization, deletion and secrets reconciled
  -> Safe external effects / queue replay checked
  -> Independent release approvals completed
  -> Traffic switched, monitored and rollback path retained
~~~

**RPO** (Recovery Point Objective) mô tả độ mất dữ liệu tối đa có thể chấp nhận; **RTO** (Recovery Time Objective) là mục tiêu thời gian để phục hồi năng lực đã xác định. Hai giá trị cần được chốt theo tài sản và nghiệp vụ: **backup giữ 30 ngày không tự bảo đảm RPO 30 phút**, và restore DB trong 10 phút không tự chứng minh RTO của ứng dụng 10 phút.

## 3. Chọn phạm vi integrity: bytes, dữ liệu, giao dịch hay hành vi?

Không có một lệnh `verify_integrity()` duy nhất chứng minh mọi lớp. Mỗi loại kiểm tra có **phạm vi, nguồn tham chiếu và false confidence** riêng.

| Lớp | Ví dụ kiểm tra | Bằng chứng cho phép kết luận | Giới hạn |
| --- | --- | --- | --- |
| **Byte integrity** | Hash/chunk checksum so với manifest đáng tin | Payload không đổi theo digest | Digest có thể được tạo từ dữ liệu đã bị sửa |
| **Provenance** | Xác minh chữ ký manifest, issuer, key version | Manifest do nguồn khóa tin cậy ký | Khóa bị lộ hoặc producer ác ý vẫn có thể ký dữ liệu sai |
| **Archive integrity** | Header, object count, decompression, format version | Tệp có cấu trúc hợp lệ theo format | Schema ứng dụng và nghiệp vụ chưa được chứng minh |
| **DB structural integrity** | DB engine consistency check, constraints, indexes | Cấu trúc/quan hệ được kiểm tra theo tool | Ngoại hệ thống, business semantics chưa được chứng minh |
| **Transactional integrity** | WAL/binlog continuity, checkpoint, commit sequence | Mốc DB có thể dựng nhất quán | Payment provider hoặc queue không cùng transaction |
| **Referential integrity** | DB foreign keys, object references, cross-store consistency | Các tham chiếu đã kiểm tra tồn tại/hợp lệ | Dữ liệu có thể đúng cấu trúc nhưng sai nghiệp vụ |
| **Business integrity** | Ledger balance, order state, double-refund checks | Bất biến nghiệp vụ trong tập kiểm tra | Test coverage hữu hạn |
| **Security integrity** | Effective IAM grants, tenant checks, deletion/role revocations | Quyền/data lifecycle đáp ứng policy đã đối soát | Policy/authority itself cũng cần đáng tin |
| **Operational integrity** | Canary, error rate, idempotency, monitoring | Luồng phục hồi hoạt động như kỳ vọng trong quan sát | Không chứng minh mọi tình huống tương lai |

### Hai ví dụ sai về kết luận

**Sai 1 — “SHA-256 khớp, vậy database sạch.”** Hash chỉ so sánh bytes với một tham chiếu. Nếu attacker đã thay dữ liệu *trước lúc backup*, bytes bản backup có thể khớp hoàn toàn với digest hợp lệ của dữ liệu độc hại.

**Sai 2 — “DB CHECK PASS, vậy có thể bật Billing Worker.”** Database có thể có cấu trúc tốt nhưng chưa phản ánh refund đã được provider xử lý khi DB snapshot còn cũ. Bật worker trước **reconciliation và idempotency checks** có thể tạo giao dịch trùng.

### Trình tự kiểm tra

Nên đưa những bước **ít tạo tác động, phát hiện sớm và có chi phí thấp** lên trước, sau đó mới đến kiểm tra sâu và promotion. Nhưng không được bỏ bước security/business chỉ vì hash và schema đã đạt. Một lỗi ở lớp trước có thể **dừng hoặc chuyển hướng** quy trình; không cần restore toàn hệ rồi mới phát hiện thiếu key hay sai manifest.

## 4. Threat model cho restore: đường dữ liệu có thể đi ngược quyền production

Restore là luồng **chuyển dữ liệu và authority qua nhiều trust boundaries**. Ngoài kẻ tấn công ngoài internet, cần xét account admin bị chiếm, nhân viên vận hành sai sót, compromised backup runner, KMS policy lỗi hoặc artifact có mã độc.

| Mối đe dọa | Ví dụ | Bất biến bị phá |
| --- | --- | --- |
| **Poisoned recovery point** | Backup chứa backdoor, user admin giả hoặc order bị sửa | Security/business integrity |
| **Backup tampering** | Object, chunk, manifest, log segment bị thay | Artifact integrity |
| **Rollback attack** | Restore bản rất cũ nhưng chứng từ ký vẫn đúng | Freshness, revocation, deletion |
| **Wrong-target restore** | Copy multi-tenant DB vào staging/public account | Confidentiality, tenant isolation |
| **Privilege reuse** | Restore secrets/keys/roles đã revoke | Identity/authorization integrity |
| **Cross-tenant extraction** | Tenant A yêu cầu “restore riêng A” nhưng đọc full snapshot A/B/C | Data boundary |
| **Partial restore** | DB mới nhưng object file/queue/index thiếu | Structural/business consistency |
| **Replay/double execution** | Worker chạy lệnh provider đã hoàn tất | Financial integrity, idempotency |
| **Audit rollback** | Restore audit storage từ snapshot thiếu sự kiện mới | Evidence integrity |
| **Control-plane compromise** | Operator tự approve, decrypt và promote | Separation of duties |
| **Key unavailability** | Vault còn nhưng KMS decrypt key disabled/destroyed | Availability; restore cannot finish |
| **Availability sabotage** | Xóa/sửa backup chain hoặc làm cạn storage | RPO/RTO, recovery options |

### Những nguồn thẩm quyền cần tách

1. **Backup artifact authority:** manifest, checkpoint, hash, signature, storage metadata và chain dependency.
2. **Current security authority:** identity, IAM/tenant membership, revocation/deletion ledger, policy, key status.
3. **Business authority:** transaction state, approval, inventory/payment ledger, provider receipts.
4. **Recovery/change authority:** ai được chọn điểm phục hồi, target, cutover và ngoại lệ.

**Một snapshot không phải “nguồn sự thật hiện tại” cho mọi lớp.** Nó đại diện trạng thái quá khứ của các thành phần đã sao lưu; không tự ghi đè các quyết định bảo mật, trạng thái giao dịch ngoài hệ thống hoặc nghĩa vụ xóa được ban hành sau thời điểm snapshot.

## 5. Trust boundaries và kiến trúc restore an toàn

~~~mermaid
flowchart LR
    SRC[(Production Data)] -->|B1: protected backup| BK[(Recovery Vault)]
    WAL[(Transaction Logs)] -->|B2: archived chain| BK
    M[Signed Manifest/Anchor] -->|B3: verify reference| VR[Recovery Verifier]
    BK -->|B4: encrypted artifacts| VR
    KMS[Approved Key Service] -->|B5: scoped decrypt| VR
    OP[Recovery Operator] -->|B6: scoped request| AP[Approval / Policy]
    AP -->|B7: target/point grant| R[Isolated Restore Runner]
    VR -->|B8: verified artifacts| R
    R -->|B9: restore| ISO[(Quarantined Environment)]
    CUR[Current IAM / Deletion Authority] -->|B10: reconcile| ISO
    EXT[External Systems / Receipts] -->|B11: compare| ISO
    ISO -->|B12: acceptance evidence| G{Release Gate}
    G -->|Approved| PR[Production Promotion]
    G -->|Denied/Unknown| Q[Investigate or retry]
    R -->|B13: audit evidence| AUD[(Independent Audit)]
    G -->|B14: decision evidence| AUD
~~~

Các B1–B14 là **điểm thay đổi trust** minh họa; sản phẩm và topology thực tế có thể khác. Không suy từ tên **Verifier, Vault hoặc Approval** rằng thành phần đó đã có bảo vệ: phải xác minh **IAM, mạng, storage permissions, key grants, tính độc lập của audit và nguồn policy**.

### Các nguyên tắc kiểm soát đường restore

- **Recovery operator** không tự có quyền tải plaintext/đổi KMS grants/xóa vault hoặc promote.
- **Restore runner** chỉ đọc recovery point và key được phê duyệt, chỉ ghi vào **target cô lập**; không tự thay network policies.
- **Verifier** xác minh manifest/chain/source; không chấp nhận digest do caller tự khai làm bằng chứng.
- **Current authority** cho identity, deletion, tenant và policy phải được đối soát sau restore.
- **Traffic switch** là quyết định riêng với restore; cần approval, readiness và rollback criteria.
- **Audit** chứa cả lựa chọn recovery point, result của từng gate, operator/approver và các ngoại lệ.

## 6. Recovery point inventory và manifest: biết mình đang phục hồi từ đâu

Một recovery point không phải chỉ là tên snapshot. Nó có thể phụ thuộc **base backup, incremental layers, transaction log segments, object versions, application version, KMS key version và service configuration**.

~~~yaml
# Mẫu minh họa metadata, không phải kết quả verify thực tế.
recovery_point:
  id: orders-rp-20261203-0200
  source_asset_ref: orders-production
  source_tenant_scope: multi-tenant
  source_checkpoint_ref: db-checkpoint-881
  consistency_claim: database-transaction-consistent
  backup_created_at: "2026-12-03T02:00:00Z"
  manifest_version: 3
  required_artifacts:
    - base-backup-220
    - incremental-221
    - wal-series-84
  storage_ref: independent-recovery-vault
  encryption_key_ref: recovery-kms-key-v7
  source_build_ref: orders-build-2201
  schema_version_ref: orders-schema-48
  retention_policy_ref: approved-retention-7
  provenance_signature_ref: manifest-signature-113
  last_restored_and_checked: unknown
~~~

**Phân biệt declaration với observation.** Trường `consistency_claim` không tự chứng minh application consistency, `provenance_signature_ref` không tự chứa chữ ký hợp lệ và `last_restored_and_checked: unknown` có nghĩa chưa có bằng chứng diễn tập đủ.

### Inventory cần mô tả dependency graph

| Thành phần | Dependency | Kiểm chứng |
| --- | --- | --- |
| Base backup | Source/format/DB checkpoint | Tồn tại, đúng source, verified payload |
| Incremental backup | Parent/base point, block mapping | Không thiếu segment/nhầm parent |
| WAL/binlog | Continuous log sequence/timeline | Không gap, restore target time trong supported range |
| Object storage | Object keys/versions/multipart dependencies | Đủ file cần cho DB refs và chính sách dữ liệu |
| Config/artifacts | Application build, schema migration, secrets references | Đúng version hoặc migration path được duyệt |
| KMS | Key ID/version, usage permissions, account/region | Decrypt chỉ được phép bằng restore role hợp lệ |
| IAM/tenant | Revocation/relationship/policy mới nhất | Đối soát trước khi cho user truy cập |
| External providers | Receipt/transaction IDs/idempotency | Không replay side effects sai |
| Audit/anchors | Checkpoints, signing keys/verification roots | Không mất chứng cứ mới khi khôi phục snapshot cũ |

Nếu một link trong dependency chain bị thiếu, recovery point có thể **không đầy đủ** dù tất cả object đang thấy trong bucket đều pass checksum. Một inventory hữu ích phải cho phép phát hiện **không có điểm phục hồi có thể kiểm chứng**, thay vì luôn báo “backup xanh” vì có ít nhất một object.

## 7. Kiểm tra bytes và provenance: checksum là bước đầu, không phải kết luận cuối

**Checksum/hash** giúp phát hiện sai khác giữa bytes nhận được và một giá trị tham chiếu. Nhưng câu hỏi quan trọng là **tham chiếu ấy do ai tạo, khi nào, được bảo vệ thế nào và có bao phủ tất cả artifact không?**

### Trình tự xác minh đề xuất

1. **Xác thực nguồn manifest:** issuer/producer có quyền phát hành manifest cho asset/tenant đó; signature/trust root có hiệu lực theo policy xác minh.
2. **Kiểm tra danh tính recovery point:** đúng source, checkpoint, format, thời gian, tenant coverage và environment.
3. **Kiểm tra dependency:** base/incremental/log objects, schema/config/keys; không có artifact bắt buộc thiếu hoặc tham chiếu sai.
4. **Kiểm tra từng payload:** kích thước, format, digest/chunk integrity hoặc authenticated encryption tag theo thiết kế.
5. **Kiểm tra chống rollback:** một manifest ký hợp lệ của tuần trước có thể **cũ không phù hợp** cho yêu cầu hiện tại; so với freshness/retention/sequence anchor mong đợi.
6. **Kiểm tra malware/config integrity khi có dấu hiệu compromise**, không cho thực thi code từ backup chưa được duyệt.
7. **Ghi evidence:** verifier identity, version, input references, kết quả và những giới hạn vẫn chưa được kiểm tra.

### Pseudocode kiểm tra manifest

~~~python
# Pseudocode: không phải một thư viện verification hoàn chỉnh.
def verify_recovery_point(request, inventory, trust_store):
    point = inventory.get_by_id(request.recovery_point_id)
    if point is None:
        return reject("UNKNOWN_RECOVERY_POINT")

    if not trusted_scope_matches(
        point.source_asset_ref,
        request.approved_asset_ref,
        point.tenant_coverage,
    ):
        return reject("WRONG_SOURCE_OR_SCOPE")

    if not verify_manifest_signature(
        manifest=point.manifest,
        trust_store=trust_store,
        required_producer=point.authorized_producer,
    ):
        return quarantine("INVALID_PROVENANCE")

    if not verify_checkpoint_freshness(
        point, request.recovery_policy, inventory.latest_anchor()
    ):
        return quarantine("STALE_OR_ROLLBACK_SUSPECTED")

    for item in point.required_artifacts:
        if not verify_dependency(item, point.manifest):
            return quarantine("MISSING_OR_INVALID_DEPENDENCY")
        if not verify_payload_digest(item, point.manifest):
            return quarantine("CONTENT_INTEGRITY_FAILED")

    return verified_recovery_point_handle(point)
~~~

**Quan trọng:** `verified_recovery_point_handle` là một **khái niệm năng lực hẹp**, không phải bất kỳ chuỗi ID nào cũng được tin. Tool thật cần kiểm tra signature algorithm, key ID/trust anchors, signed fields, canonicalization, expiry/revocation và chống thay đổi giữa verify–use. **Không tải rồi chạy executable/scripts từ artifact chỉ vì SHA-256 khớp**.

### Content-addressed integrity và tính đầy đủ

Một backup chia nhiều chunks có thể dùng **Merkle tree, signed manifest hoặc chunk hashes**. Chúng có thể phát hiện một chunk bị thay nếu cây/root/anchor đáng tin. Tuy nhiên, nếu manifest bỏ quên một object ngay từ lúc tạo, các chunks còn lại vẫn hợp lệ. Vì vậy cần **kiểm tra số lượng, loại artifact, logical schema và dependency graph** ngoài digest.

### KMS/decryption không được bỏ qua khi lỗi

Nếu checksum pass nhưng **KMS key không thể giải mã**, recovery vẫn chưa đạt. Nếu service giải mã lỗi, **không fallback sang plaintext archive hoặc global admin credential** ngoài workflow. Nếu một key dùng được nhưng grant cho phép tenant A decrypt mọi backup multi-tenant, đó là lỗi **authorization** dù artifact integrity tốt.

## 8. Kiểm tra tính nhất quán của database và nhật ký phục hồi

Khôi phục cơ sở dữ liệu cần tuân thủ **cơ chế và phiên bản cụ thể của engine**. Kiểm tra storage bytes chung không thay việc engine xác nhận **WAL, transaction boundaries, indexes, constraints, table structures và log timelines**.

### Những sai lệch có thể gặp

| Sai lệch | Minh họa | Cách phát hiện/ứng phó |
| --- | --- | --- |
| Partial archive | Thiếu file/backup segment | Manifest, chunk count, checksum |
| Log gap | Thiếu WAL sequence 1418 | Chain continuity, không nhận điểm PITR phụ thuộc |
| Wrong timeline | Restore theo log nhánh trước failover | Kiểm tra timeline/epoch metadata |
| Schema mismatch | App version mới không đọc DB schema cũ | Schema compatibility/migration plan |
| Index corruption | DB chạy nhưng query/index lỗi | Engine consistency check và indexed query tests |
| Referential damage | Order trỏ customer ID không tồn tại | FK constraints, domain-level reference checks |
| Transactional mismatch | Refund approval tồn tại nhưng command chưa commit | Ledger/outbox invariants và reconciliation |
| Object references missing | Invoice row trỏ file không có | Cross-store object inventory/validation |
| Malicious data change | Amount bị nâng trước lúc backup | Source comparison, business invariants, forensic timeline |

### Crash consistency khác application consistency

Một storage snapshot có thể là **crash-consistent**: trạng thái tương đương khi máy mất điện ở thời điểm chụp. Một database có thể tự replay WAL/journal và phục hồi về transactionally consistent state nếu cấu hình/dữ liệu phù hợp; nhưng **object store, queue, provider và các application components** có thể không cùng thời điểm.

**Application-consistent recovery** yêu cầu xác định những thành phần nào phải được khôi phục cùng nhau hoặc được đối soát sau. Không gọi toàn bộ SaaS là application-consistent chỉ vì database recovery hoàn tất.

### Ví dụ PITR và sự cố logic

~~~text
00:00  Base backup B0
00:01  WAL archiving begins
10:12  Payment P1 confirmed by provider
10:35  Deployment bug corrupts order states
11:20  Error discovered

Recovery decision:
  Candidate checkpoint at 10:34
  + Required WAL chain from B0 to 10:34
  + Separate provider reconciliation for payment P1
  + Validate data updated after 10:34 through business process
~~~

PITR có thể trả DB về **10:34**, nhưng payment P1 trước đó vẫn đã xảy ra và các thay đổi sau 10:34 cũng cần cách xử lý. **Mốc thích hợp** không nhất thiết là mốc vừa trước lỗi nếu điều đó gây mất quá nhiều dữ liệu; có thể dùng sửa dữ liệu chọn lọc, roll-forward, replay có kiểm soát hoặc phương án khác theo business decision.

### DB integrity cần gồm cả negative và positive tests

- **Negative:** DB role sai/tenant sai không thể đọc dữ liệu; constraints từ chối record bất hợp lệ; app không được phục vụ khi schema mismatch.
- **Positive:** Query nghiệp vụ hợp lệ tìm đúng order/customer; số dư/ledger phù hợp; indexes có thể rebuild; logic chuyển state hợp lệ vẫn hoạt động.
- **Consistency:** Row counts/digests được so theo mốc hợp lệ; không so mọi record restore với primary hiện tại rồi coi khác nhau là corrupt khi đã **cố ý phục hồi thời điểm cũ**.

## 9. Kiểm tra cross-store integrity: DB, object storage, search và queue

Nhiều ứng dụng sử dụng database làm nguồn nghiệp vụ nhưng file, cache, index và events ở hệ khác. Tất cả có thể bị chụp hoặc phục hồi theo **thời điểm khác nhau**.

~~~mermaid
sequenceDiagram
    participant App as Orders API
    participant OBJ as Object Storage
    participant DB as Orders DB
    participant IDX as Search Index
    App->>OBJ: Upload invoice.pdf, object_version=v7
    App->>DB: Commit invoice row -> object_version v7
    DB-->>IDX: CDC event invoice indexed
    Note over DB,IDX: Backups at different checkpoints
    Note over App,IDX: Restore DB and object store separately
    App->>DB: Query invoice reference
    App->>OBJ: Verify required object/version exists
    App->>IDX: Rebuild or reconcile searchable projection
~~~

### Ma trận tham chiếu giữa các kho

| Quan hệ | Integrity check | Cách xử lý lệch |
| --- | --- | --- |
| DB invoice → object | Object key/version/checksum tồn tại, owner và tenant đúng | Quarantine record hoặc khôi phục file/chỉnh metadata theo quyền |
| DB order → search index | Index record tương ứng, version/tenant scope đúng | Rebuild từ nguồn business đã xác minh |
| DB command → queue job | Durable outbox/command ID và state không tạo duplicate | Reconcile command/worker offsets, idempotent replay |
| DB account → IdP/IAM | Membership/grant thực và trạng thái hiện hành | Áp current authority, không tin snapshot cũ |
| DB export → file link | File/URL/recipient/TTL còn phù hợp | Revoke/cleanup link không hợp lệ |
| Data deletion → cache/index | Tombstone/version mới nhất | Không rehydrate dữ liệu đã xóa từ stream cũ |

**Không tự động “sửa” DB khi không có file** bằng cách xóa invoice record nếu đó là chứng từ tài chính cần bảo toàn. Phải có policy, owner và cách bù dữ liệu được phê duyệt; có những sai lệch cần chuyển thành **blocked/manual reconciliation**.

### Rebuild khác restore

Nếu search index có thể dựng lại từ DB, có thể không cần phục hồi từng segment cũ; tuy nhiên rebuild phải sử dụng **schema và PEP/tenant filters hiện hành**, không đánh dấu index cũ là chuẩn dù chứa record đã xóa hoặc tài liệu không còn có quyền. Queue/outbox lại khác: **replay event** có thể gây side effect và phải guard theo idempotency/source authority.

### Danh mục dữ liệu dẫn xuất

Các bản sao như **cache, CDN, analytics warehouse, exports, report files, DLQ và logs** có thể chứa dữ liệu nhạy cảm ngay cả khi không cần phục hồi để ứng dụng hoạt động. Khi promote cần kiểm tra **không còn bản copy trái quyền, stale grants hoặc data lifecycle** trong các sink được khai báo.

## 10. Business invariants: xác định điều gì có nghĩa là dữ liệu đúng

Một DB có thể vượt qua consistency check của engine nhưng **nghiệp vụ vẫn sai**. Điều kiện chấp nhận restore cần bao gồm **bất biến quan trọng** do chủ sở hữu nghiệp vụ xác định.

### Ví dụ ở hệ đặt hàng và tài chính

| Bất biến | Kiểm tra | Sai lệch nào cần xử lý |
| --- | --- | --- |
| Giá trị đơn hàng | Tổng dòng hàng, discount, tax và currency hợp lệ | Tổng khác chi tiết hoặc dữ liệu không đúng đơn vị |
| Hoàn tiền | Tổng refunded không vượt điều được phép theo contract | Duplicate execution, stale command |
| Double-entry ledger | Tổng bút toán debit/credit cân theo chính sách | Missing entry, tampered balance |
| Idempotency | Cùng business operation không tạo nhiều external charges | Replay sau restore |
| Inventory | Stock reservation/fulfilment nhất quán | Bán oversell, reservation bị mất |
| Approval/SoD | Approver đúng subject và approval version | Một user tự đề xuất/tự duyệt trái quy tắc |
| Ownership/tenant | Resource thuộc đúng organization, không cross-tenant | BOLA/IDOR, data leak |
| Version monotonicity | State/version cập nhật theo quy tắc | Out-of-order event, stale snapshot overwrite |
| Deletion obligations | Deleted/suppressed records không phục vụ trở lại | Privacy/retention violation |

### Ví dụ: kiểm tra dữ liệu được phục hồi

~~~python
# Pseudocode: phần kiểm tra phải tùy theo domain và schema thực.
def verify_recovered_order(order, line_items, refund_entries):
    assert order.tenant_id is not None
    assert all(i.order_id == order.id for i in line_items)
    assert sum(i.total for i in line_items) == order.item_total
    assert sum(r.amount for r in refund_entries if r.confirmed) <= (
        order.total_refundable
    )
    assert order.state in allowed_states_for_version(order.schema_version)
    return "STRUCTURE_AND_SELECTED_BUSINESS_CHECKS_PASS"
~~~

Ví dụ này **không tự xử lý tiền tệ/thuế/làm tròn**; dữ liệu thực cần decimal, currency rules và nghiệp vụ đã được chuẩn hóa. Nếu có provider bên ngoài, không thể kết luận tổng đã hoàn chỉ từ nội bộ khi chưa đối chiếu provider receipts.

### Bất biến liên hệ với thời điểm

Một số checks cần so theo **recovery checkpoint** chứ không phải snapshot hiện tại. Ví dụ order được giao lúc 09:20 nên một restore 09:00 **chưa có shipment** là hợp lệ tại mốc ấy; nhưng khi đưa hệ thống vào hoạt động lúc 10:00 cần biết shipment đã phát hành để tránh gửi lại.

Vì vậy tách:

1. **Point-in-time correctness:** DB phản ánh một trạng thái hợp lệ ở mốc đã chọn.
2. **Current-world reconciliation:** trạng thái đó phải được hòa giải với các sự kiện và nghĩa vụ phát sinh **sau mốc backup**.

Không yêu cầu hai mục tiêu này bằng nhau trong mọi hoàn cảnh; mục tiêu là làm rõ **dữ liệu nào có thể mất theo RPO và dữ liệu/hậu quả nào vẫn phải bảo toàn/đối soát**.

## 11. Khôi phục integrity của identity, authorization và trust

Snapshot có thể chứa **users, roles, service accounts, API keys, sessions, policy và trust roots** ở trạng thái quá khứ. Đây là nguy cơ **privilege resurrection**: người đã nghỉ việc hoặc quyền bị thu hồi có thể trở lại khi DB cũ được đặt vào production.

### Cần đối soát những gì?

| Loại | Trạng thái quá khứ có thể chứa | Nguồn hiện hành cần xác minh |
| --- | --- | --- |
| Human accounts | User active trước khi offboarding | IdP/HR/tenant authority, disable/rehire state |
| Role/group grants | GlobalAdmin hoặc export quyền đã revoke | Current IAM/authorization grant store |
| Application sessions | Session cookie hoặc refresh token cũ | Session epoch/revocation policy |
| API keys/PAT | Credential đã rotate hoặc bị phát hiện lộ | Key inventory, revoked version/expiry |
| Workload identity | Service role cũ, trusted issuer/audience cũ | Deployment/CI/IAM trust policy hiện hành |
| KMS grants | Key decrypt cho principal không còn | Key owner/current KMS policy |
| Tenant membership | Guest đã rời tổ chức | Tenant registry và approved sharing |
| Delegated grants | Support impersonation consent cũ | Delegation scope/expiry và owner |
| Authn recovery | Email/phone/passkey binding cũ | Current identity proof/recovery state |

### Nguyên tắc tránh quyền cũ hồi sinh

- Không coi **restored account state** là authoritative nếu đã có sự kiện revoke/disable đáng tin sau checkpoint.
- Trước khi mở traffic, **replay/applied revocation** theo một ledger/authority được bảo vệ hoặc lấy trạng thái hiện hành từ nguồn tin cậy.
- Bảo vệ khả năng **reissue credentials**: thay role DB chưa đủ nếu có old key hoặc session có thể dùng trực tiếp.
- Nếu quyền không thể xác minh vì IdP hoặc policy store unavailable, **không default allow** cho protected actions.
- Nếu cần break-glass để phục hồi chính identity infrastructure, phải dùng **quy trình JIT, giới hạn và audit độc lập**, không bật global admin trên bản snapshot để “cho nhanh”.

### Trường hợp khôi phục identity infrastructure

Khi chính IdP/authorization DB bị hỏng, không thể đơn giản đọc “trạng thái hiện hành” từ dịch vụ đang phục hồi. Cần một **recovery authority độc lập**: bản sao revocation/approval bảo vệ riêng, cloud IAM state, sealed logs, manual incident decision có SoD hoặc những nguồn đã được định nghĩa trong DR plan. Các thành phần này cũng cần kiểm chứng integrity. Không hứa tránh privilege resurrection nếu kiến trúc chỉ lưu mọi thông tin trong một snapshot cũ.

## 12. Dữ liệu đã xóa, retention và restore-time integrity

Một yêu cầu xóa dữ liệu hợp lệ có thể xảy ra **sau thời điểm backup**. Backup còn giữ record vì chính sách retention, nhất là immutable storage. Khi restore, việc đưa record ấy trở lại dịch vụ hoạt động là một lỗi **data lifecycle integrity**, dù bytes snapshot đúng.

### Minh họa

~~~text
T0: Snapshot B chứa contact(customer-41).
T1: Hệ thống xử lý yêu cầu xóa contact(customer-41).
T2: Search/cache/report được purge hoặc suppression.
T3: Incident -> restore snapshot B.
T4: Nếu không có guard, customer-41 bị re-index/re-served.

Yêu cầu:
  Restore isolated;
  load current deletion/retention authority;
  apply suppression/purge/masking theo policy;
  verify downstream index/cache/search/API;
  only then promote.
~~~

### Deletion ledger phải có integrity riêng

Một ledger minh họa:

~~~yaml
deletion_ledger_entry:
  change_ref: deletion-941
  subject_ref: customer-41
  tenant_ref: tenant-A
  applicable_datasets:
    - customer-contact
    - marketing-profile
  authority_version: 92
  effective_at: "2026-12-03T09:45:00Z"
  required_on_restore: true
  status: active
~~~

**Đây chỉ là dữ liệu mô tả.** Caller không thể tự gửi YAML `deletion_ledger_entry` để xóa tùy ý data của tenant khác. Workflow cần xác minh data owner/authority, scope, lifecycle version và provenance; ledger cũng phải bảo vệ khỏi restore ngược cùng snapshot cũ.

### Những trường hợp khó

- Một số dữ liệu cần giữ theo **nghĩa vụ lưu trữ** nhưng không còn được phục vụ qua API thông thường.
- Một immutable backup còn giữ record trong một khoảng thời gian; không thể tuyên bố **“đã xóa mọi bản copy”** khi điều đó chưa đúng.
- Vendor, recipient download, laptop hoặc third-party archive có retention riêng và có thể ngoài quyền xóa tức thời.
- Old CDC/events có thể **rehydrate** dữ liệu đã xóa; cần versioned tombstones, replay safeguards và reconciliation.
- Nếu tenant A offboard nhưng user thuộc tenant B vẫn hoạt động, **không xóa global user** gây mất quyền hợp lệ ở B; đồng thời không cho dữ liệu A xuất hiện lại.

**Deletion và integrity không mâu thuẫn**: mục tiêu là trạng thái sau phục hồi phù hợp với **nguồn thẩm quyền và nghĩa vụ hiện hành**, không đơn thuần giữ nguyên byte của mọi bản sao quá khứ.

## 13. External side effects, queue replay và chống xử lý giao dịch trùng

Một restore database có thể đưa state nội bộ quay về quá khứ, nhưng **không thể bắt dịch vụ thanh toán, hãng vận chuyển, ngân hàng, webhook consumer hoặc mailbox đồng loạt quay ngược thời gian**. Đây là điểm khó nhất khi nói về integrity trong distributed systems.

### Nguyên tắc phân biệt source of truth

| Thao tác | State được restore | Bằng chứng hiện hành cần so | Rủi ro nếu chỉ tin snapshot |
| --- | --- | --- | --- |
| Refund | Command và trạng thái refund trong DB | Provider transaction ID, idempotency, settlement | Trả tiền lần hai |
| Capture payment | Order payment_status | Provider receipt, captured amount | Thu tiền lặp hoặc báo chưa thu |
| Shipment | Order fulfilment state | Carrier tracking/manifest | Gửi hàng hai lần |
| Email/SMS | Notification queue state | Delivery service receipts | Gửi thông báo trùng, làm lộ dữ liệu |
| Webhook | Delivery attempts trong DB | Consumer acknowledgement/sequence | Gửi sự kiện cũ làm hệ nhận sai |
| Identity grants | Local role state | Current IAM/IdP effective entitlements | Hồi sinh admin quyền cũ |
| Export | Report command/file metadata | Actual object storage, signed URL, recipients | Tạo file nhạy cảm mới hoặc mở link cũ |

### Timeline hoàn tiền điển hình

~~~mermaid
sequenceDiagram
    participant U as Human Approver
    participant DB as Billing DB
    participant Q as Queue / Outbox
    participant W as Refund Worker
    participant P as Payment Provider
    participant R as Recovery Controller
    U->>DB: Approve refund F17
    DB->>Q: Committed command (idempotency=F17)
    Q->>W: Execute F17
    W->>P: Refund F17
    P-->>W: Provider receipt confirms success
    Note over DB,R: Snapshot used for restore predates the receipt
    R->>DB: Restore older checkpoint in quarantine
    R->>Q: Pause all outbound delivery and replay
    R->>P: Reconcile F17 by provider reference
    P-->>R: Refund already completed
    R->>DB: Record reconciled outcome
    R->>Q: Resume under versioned replay policy
~~~

Nếu API call tới provider timeout, **không nên giả định failure**: provider có thể đã nhận lệnh và xử lý thành công. Hệ thống phải dựa vào provider query/receipt, transaction ID hoặc **idempotency contract thực sự được provider hỗ trợ**. Không phát một lệnh hoàn tiền mới chỉ vì local database quay về trạng thái “pending”.

### Các điều kiện trước khi replay

1. **Xác định event/command IDs** và mốc cuối cùng đã được thực thi, không chỉ queue offset.
2. **Tách attempted, submitted, accepted, confirmed, unknown và reconciled** trong audit trail.
3. **Đối chiếu provider state** khi thao tác có external effect. Nếu provider không tra được, ghi **Unknown** và dùng quy trình xử lý riêng.
4. **Khóa hoặc tạm dừng executor** trước restore; ngăn cả phiên production cũ lẫn phiên vừa phục hồi cùng xử lý.
5. **Xác minh execution authority**: approval có còn hợp lệ, requester/tenant/resource có đổi không, command có bị sửa sau approval không?
6. **Sử dụng idempotency keys ổn định** gắn business operation, không sinh key mới ở mỗi lần retry.
7. **Ghi audit reconciliation**, gồm nguồn authoritative, phiên bản, quyết định bỏ qua/retry và operator.

### Pseudocode an toàn cho worker sau restore

~~~python
# Pseudocode: không được chạy nguyên trạng trên payment production.
def resume_refund_command(command, recovery_guard):
    if not recovery_guard.outbound_effects_enabled():
        return defer("RECOVERY_QUARANTINE")

    if not command.signature_and_origin_verified():
        return reject("UNTRUSTED_COMMAND")

    if not current_policy.permit_execution(
        command.actor_ref,
        command.approval_ref,
        command.resource_ref,
        command.tenant_ref,
        command.amount,
        command.version,
    ):
        return reject("INVALID_CURRENT_AUTHORITY")

    provider_state = provider.lookup_by_stable_operation_id(
        command.operation_id
    )
    if provider_state == "COMPLETED":
        return reconcile_without_resubmitting(command, provider_state)
    if provider_state in {"UNKNOWN", "UNAVAILABLE"}:
        return halt_and_escalate("OUTCOME_UNCERTAIN")

    return provider.execute_idempotently(
        operation_id=command.operation_id,
        approved_payload=command.immutable_payload,
    )
~~~

Đoạn mã minh họa các cổng bảo vệ, **không chứng minh một provider cụ thể có lookup hoặc idempotency đủ mạnh**. Nếu nhà cung cấp không hỗ trợ, phải bổ sung quy trình đối soát/duyệt thủ công phù hợp; không tự thay bằng một truy vấn giả rồi cho phép.

## 14. Restore trong vùng cách ly: không để dữ liệu cũ trở thành production ngay

**Vùng restore cô lập (recovery quarantine)** cho phép thử artifact mà không trực tiếp mở **internet ingress, production credentials, outbound payments, email hoặc quyền đọc dữ liệu cho người dùng cuối**. Tính cách ly phải được xác minh bằng **IAM/network/runtime controls**, không chỉ qua tên environment “staging”.

### Những gì cần cô lập

| Bề mặt | Control tối thiểu theo threat model |
| --- | --- |
| Network ingress | Không expose DB/API đang phục hồi ra public network; chỉ principals trong recovery workflow |
| Egress | Chặn hoặc allowlist những đích kiểm tra được duyệt; không gửi thanh toán/email/webhooks thật |
| Credentials | Không tự mount production admin/API keys từ snapshot; cấp identity phục hồi riêng |
| KMS/Backup access | Read/decrypt đúng asset/key/point trong thời hạn phê duyệt |
| Data access | Tenant/field scopes, reviewer grants và evidence export được hạn chế |
| Workloads | Workers/schedulers/consumers dừng đến khi có authority bật, tránh job replay |
| Audit | Lưu lại operator, approval, selected point, verification outcomes, exception và promotion |
| Artifacts | Scan/verify binaries/config/IaC trước khi chạy với privilege cao |
| Storage | Restore temporary copies và diagnostic dumps có encryption/retention/cleanup riêng |

### Runbook tách các trạng thái

~~~text
REQUESTED
 -> AUTHORIZED
 -> POINT_VERIFIED
 -> QUARANTINE_READY
 -> RESTORE_RUNNING
 -> RESTORED_UNVERIFIED
 -> DATA_INTEGRITY_VERIFIED
 -> SECURITY_RECONCILED
 -> BUSINESS_RECONCILED
 -> READY_FOR_APPROVAL
 -> PROMOTION_APPROVED
 -> PROMOTING
 -> MONITORING
 -> CLOSED

Các đường không đạt:
  QUARANTINED / PARTIAL / UNKNOWN / REJECTED /
  ESCALATED / ROLLED_BACK
~~~

**RESTORED_UNVERIFIED tuyệt đối không đồng nghĩa READY_FOR_APPROVAL.** Một job trả mã success chỉ là một điểm quan sát; các bước kiểm tra phải dùng evidence lưu lại được. Tình trạng **PARTIAL** có thể hợp lệ nếu đã chủ động giới hạn chức năng ở mức đọc không nhạy cảm, nhưng không được âm thầm mở lại các chức năng có hậu quả lớn.

### Ví dụ promotion checklist riêng

~~~yaml
promotion_request:
  recovery_case_ref: incident-321
  asset_ref: orders-production
  verified_recovery_point_ref: orders-rp-20261203-0200
  target_ref: isolated-recovery-environment
  approvals:
    - business-recovery-owner
    - security-recovery-reviewer
  gates:
    artifact_provenance: passed
    db_consistency: passed
    tenant_boundary: passed
    identity_revocation: passed
    deletion_reconciliation: passed
    external_payment_reconciliation: pending
    outbound_effects_frozen: passed
  status: not_approved
~~~

Giá trị chỉ **minh họa logic điều kiện**. Một YAML được sửa tay không phải bằng chứng approval; runner phải lấy kết quả gates từ các nguồn đáng tin, kiểm tra **case ID, asset/target, actor/approver, version và expiry**. Trong ví dụ trên, **external_payment_reconciliation=pending** nên không được promotion giao dịch thanh toán.

### Khôi phục từ sự cố an ninh khác khôi phục sau lỗi thao tác

Với xóa nhầm có bằng chứng tốt, một bản backup mới có thể đủ. Với compromised production, bản mới nhất có thể đã chứa backdoor/config xấu; cần điều tra **time of compromise**, chọn điểm sạch có căn cứ, xử lý credentials và artifacts, rà soát persistence/identity grants. **Hash pass không chứng minh sạch malware**.

## 15. Release gates phải có semantics và evidence cụ thể

Không nên có một trường tổng hợp **restore_success=true** không rõ những bước đã được kiểm chứng. Thiết kế nên lưu **per-gate decision** cùng nguồn dữ liệu, outcome, reviewer, giới hạn và trạng thái mới nhất.

| Gate | Bằng chứng cần có | Điều kiện từ chối/giữ cách ly |
| --- | --- | --- |
| Source/provenance | Manifest signature, trust root, asset/scope | Sai signer, thiếu anchor, manifest thuộc asset khác |
| Artifact content | Digests, object count/versions, dependencies | Missing/corrupt/unknown-required object |
| KMS/decryption | Key version và scoped restore grant | Không giải mã hoặc phải dùng root/plaintext bypass |
| DB/log consistency | Engine check, WAL chain, checkpoint/timeline | Log gap hoặc schema/engine incompatibility |
| Business invariants | Ledger, totals, constraints, referential checks | State sai, data/outbox không khớp |
| External effects | Provider receipts, idempotency, reconciliation | Unknown duplicate/high-impact side effect |
| Identity/policy | Current revocation, role grants, policy/tenant | Stale admin/token/issuer hoặc cross-tenant permission |
| Deletion/retention | Ledger authoritative, tombstones, data suppression | Hồi sinh bản ghi đã xóa/trả dữ liệu không được phép |
| Security posture | Network/egress, workload IAM, artifacts/secrets | Open target, old credential, unapproved job scheduler |
| Observability/audit | Event coverage, independent logs, detection | Không có chứng cứ theo policy hoặc alerts bị tắt |
| Business readiness | Canaries, critical paths, expected RPO/RTO | Luồng hợp lệ sai, vượt ngưỡng không được chấp nhận |
| Promotion authority | Independent approval đúng target/point | Tự duyệt, hết hạn hoặc sai scope |

### Bản ghi per-gate ví dụ

~~~json
{
  "recovery_case_ref": "incident-321",
  "gate": "identity_revocation",
  "checkpoint_ref": "orders-rp-20261203-0200",
  "authority_ref": "current-identity-state-v92",
  "verifier_workload": "recovery-security-verifier",
  "decision": "PASS",
  "evidence_refs": ["revoke-check-881"],
  "verified_at": "2026-12-03T10:15:00Z",
  "limitations": ["external-vendor-session-status-not-covered"]
}
~~~

Nếu external vendor sessions là **điều kiện bắt buộc**, limitation trong ví dụ có nghĩa gate tổng thể **chưa đủ PASS**, dù identity nội bộ đã đối soát. Gate phải định nghĩa rõ **phạm vi**, không cho mọi kiểm tra tùy ý trả PASS rồi gom thành một biểu tượng xanh.

### Decision tại gate phải rõ trạng thái

- **PASS:** có bằng chứng đúng nguồn, trong phạm vi và độ mới cần thiết.
- **FAIL:** có bằng chứng vi phạm invariant.
- **UNKNOWN:** chưa thể kết luận do thiếu nguồn, timeout hoặc kết quả mơ hồ.
- **NOT_APPLICABLE:** chỉ dùng khi theo contract gate thực sự không áp dụng cho asset/action này, không mặc định bỏ.
- **WAIVED_BY_AUTHORITY:** ngoại lệ có chủ thể/phạm vi/lý do/hạn và biện pháp kiểm soát bù được phê duyệt, **không tự biến FAIL thành PASS**.

**Fail secure** nghĩa là những hành động nguy hiểm không được chạy khi một gate bắt buộc ở trạng thái FAIL/UNKNOWN; đồng thời thiết kế quy trình **escalation, limited recovery hoặc alternate clean point** để không bị mắc kẹt vô thời hạn.

## 16. Kiểm tra quyền restore, separation of duties và nguồn sự thật

Recovery tooling có thể cần quyền đọc bản sao chứa dữ liệu nhiều tenant, tạo database mới, giải mã, sửa DNS hoặc chuyển traffic. Nếu quyền này nằm trong một account thường dùng cho support/CI, vùng restore trở thành **đường truy cập đặc quyền**.

### Phân quyền chức năng

| Principal | Được làm | Không tự được làm |
| --- | --- | --- |
| Recovery requester | Gửi yêu cầu/incident với asset và mục đích | Chọn full vault hoặc tự đọc backup khác tenant |
| Recovery coordinator | Điều phối runbook, owner, timeline | Tự sửa evidence hoặc skip mandatory gates |
| Backup custodian | Quản lý inventory/retention theo policy | Tự decrypt, đọc toàn bộ data, promote production |
| Integrity verifier | Đọc manifests/anchors và chạy checks đúng scope | Bypass validation, sửa recovery point |
| Restore executor | Restore điểm và target đã duyệt với identity JIT | Global delete/retention edit, public exposure |
| Business reviewer | Xác nhận business invariants và trạng thái đối soát | Cấp cloud root hoặc giả receipts |
| Security reviewer | Xác nhận IAM, tenant, secrets, revocation, threat response | Thực thi mọi step bằng shared admin thường trực |
| Promotion operator | Thay traffic/DNS dưới approval riêng | Tự duyệt và tự thay các gates |
| Auditor | Xem evidence đúng phạm vi | Sửa/xóa logs, KMS keys hoặc original backup |

### Kiểm tra quyền gián tiếp

Không dừng ở danh sách role hiển thị. Quyền **assume-role, impersonate workload, sửa IAM trust policies, đổi CI config, key policy/KMS grants, sửa approval record hoặc thay network routing** có thể mở quyền thực tế tương tự restore admin.

**Separation of duties:** người xin khôi phục nhạy cảm không nên tự phê duyệt target chứa PII đa tenant, tự chọn cách bỏ integrity check và tự xóa log. Với emergency, nếu workflow thông thường không sẵn sàng, dùng **break-glass giới hạn theo incident, TTL, strong authentication, independent audit và hậu kiểm**, không dùng shared plaintext admin key làm mặc định.

### Quyền trên restored data khác quyền restore

Một operator cần **tạo bản DB khôi phục** không nhất thiết cần quyền **SELECT mọi row hoặc download plaintext**. Tách storage/snapshot operations khỏi application data access nếu platform hỗ trợ; dùng encrypted copies, restricted queries, field masking và compartmentalization. Khi phải dùng quyền mạnh vì giới hạn công nghệ, ghi nhận blast radius và tăng approval/audit/isolated network.

### Kiểm thử quyền thực tế

Một recovery account có quyền ghi vào **target-A** không được dùng để restore snapshot của **tenant-B** vào **public staging** chỉ bằng cách thay resource ID. Kiểm tra bằng principal thử nghiệm tại **backup API, KMS, data store, IAM và promotion point**, không chỉ xác nhận nút UI bị ẩn.

## 17. Fail secure khi restore hoặc kiểm tra integrity gặp lỗi

Recovery diễn ra đúng lúc nhiều hệ thống có thể không sẵn sàng: production account bị khóa, mạng đứt, KMS gặp sự cố, bản sao thiếu một phần, người phê duyệt không thể đăng nhập. Nhưng một lỗi kỹ thuật không được tự động trở thành **đặc quyền bỏ kiểm tra**.

| Điều kiện lỗi | Anti-pattern | Hành vi nên thiết kế |
| --- | --- | --- |
| Manifest/signature không hợp lệ | Chọn backup vì “vẫn mount được” | Quarantine, dùng trust source khác hoặc recovery point khác |
| Không thể đọc một chunk | Restore partial rồi báo Completed | Đánh dấu MissingDependency, nêu phạm vi không thể khôi phục |
| WAL log gap | Bỏ log thiếu và khai đúng mốc PITR | Chỉ công bố những mốc thực sự dựng được; điều tra chain |
| KMS decrypt timeout | Ghi plaintext ra ổ tạm hoặc dùng admin key | Không hạ encryption; retry có giới hạn/khôi phục key hợp lệ |
| Không có IdP hiện hành | Bật admin trong snapshot, Permit all | Dùng recovery authority/break-glass đã được thiết kế, chặn access nhạy cảm |
| Deletion ledger chưa truy xuất được | Mở API trước rồi xóa sau | Không phục vụ dữ liệu chịu nghĩa vụ chưa được xác minh |
| Provider outcome không rõ | Replay payment/refund với operation ID mới | Unknown/quarantine và reconciliation |
| Target IAM/network sai | Khôi phục vào network mặc định | Không tạo hoặc không expose target |
| Malware scan có cảnh báo | Bỏ qua vì backup signed | Cách ly, điều tra, chọn clean point hoặc remediation |
| Schema migration fail | Tự dùng quyền superuser chạy patch không review | Rollback/quarantine, đổi plan có approval |
| Audit sink lỗi | Bỏ audit và promote luôn | Dùng durable evidence path phù hợp; nếu mandatory không có thì không promote |
| RPO/RTO không đạt | Tự công bố recovery thành công | Ghi chênh lệch, business risk decision, chức năng được phép khi degraded |

### Phân biệt hành động có thể tiếp tục và phải dừng

Một hệ thống có thể vẫn phục vụ **nội dung công khai/đọc không nhạy cảm** trong chế độ suy giảm nếu quyền được xác minh bằng nguồn đáng tin khác; nhưng **refund, export PII, role grant, payment execution, restore-to-production** cần những gate bắt buộc tương ứng. Việc cho phép một nhánh read-only phải có **policy và các phụ thuộc kiểm chứng cụ thể**, không phải bỏ qua chung tất cả check.

### Chính sách retry và thời hạn

- Retry các lỗi **tạm thời và idempotent** trong giới hạn; không tạo 10 database copies hoặc 10 payment requests ngoài ý muốn.
- Khi thời hạn retry hết, giữ trạng thái **Blocked/Unknown/Escalated** với owner; không đổi thành PASS.
- Đảm bảo mỗi attempt có **correlation ID** và outcome. Retry một restore command nên ràng buộc **cùng target/point/version** hoặc thực hiện rollback/cleanup rõ.
- Khi chọn recovery point khác, tạo một **decision event mới** có lý do, reviewer và khác biệt RPO.
- Đừng đánh giá error code đơn lẻ: một provider timeout có thể xảy ra **sau khi thao tác thực sự thành công**.

### Fail secure khác với phá hủy phục hồi

Không đáp ứng integrity check **không** có nghĩa cần xóa ngay bản sao bị nghi vấn. Nó có thể là chứng cứ pháp y hoặc mốc phục hồi cuối. Cần **cách ly, hạn chế quyền đọc/thực thi, giữ log và version**, xác định quyền retention và chọn alternative path. Không thay bản gốc không rõ an toàn để “làm cho verify pass”.

## 18. Verify restore theo hai giai đoạn: kiểm tra dữ liệu rồi mới mở hành động

Một cách thiết kế có hiệu quả là **two-phase recovery**. Pha đầu ưu tiên **read-only validation**, pha sau chủ động phê duyệt và mở side effects đúng thứ tự.

### Pha 1 — Read-only / quarantined validation

~~~text
1. Authentication and authorized restore request
2. Verify recovery-point manifest and object integrity
3. Restore into non-public, egress-restricted target
4. Validate DB/log chain, app schema, object references
5. Run business invariant checks without external writes
6. Reconcile identity/tenant/deletion against current authority
7. Query external provider receipts in read-only manner
8. Record evidence for every gate
~~~

### Pha 2 — Controlled promotion and side effects

~~~text
9. Independent approval of exact recovery point and target
10. Confirm previous production executors are fenced or stopped
11. Activate promotion routing / replacement release
12. Enable workload identities and required app traffic by scope
13. Release selected queues/jobs after idempotency reconciliation
14. Observe customer/business/permission canaries
15. Retire temporary restore privileges and clean temporary copies
16. Complete incident audit and update recoverability evidence
~~~

Không nhất thiết mọi nền tảng đều thực hiện đúng 16 bước theo thứ tự tuyệt đối; hệ thống phức tạp có thể dùng saga, blue/green recovery hay rolling cutover. Nhưng **bằng chứng cho phép mở quyền thực thi** phải đến sau những kiểm tra liên quan, không tự suy từ “DB restored”.

### Tránh split-brain sau promotion

Nếu production cũ vẫn chạy và bản khôi phục mới bắt đầu ghi, hai nguồn có thể đồng thời phát event, cập nhật version, tạo charge hoặc sửa inventory. Cần có **fencing/quorum/lease/leader epoch và khả năng kiểm chứng điểm nhận ghi duy nhất** tùy hệ thống:

| Tình huống | Nguy cơ | Control minh họa |
| --- | --- | --- |
| Cả primary cũ và recovery mới cùng nhận POST | Double write/divergent state | Controlled traffic switch, write fence, epoch |
| Hai Refund Workers dùng cùng queue | Duplicate refund/provider calls | Consumer fencing, stable operation ID, idempotency |
| Old CDC tiếp tục ghi vào index mới | Dữ liệu xóa/tombstone bị đảo ngược | Version/epoch gating, replay boundary |
| API cũ vẫn phát link tải | Expose file/tenant không còn phép | Central policy revoke and signed URL constraints |
| Replica cũ quay lại | Replay stale updates | Rejoin/reshard plan và conflict policy |

### Lựa chọn rollback cần được định nghĩa sớm

Một khi bản phục hồi đã **nhận giao dịch mới**, rollback lại hệ cũ có thể làm mất thêm dữ liệu. Cần quyết định **cutover freeze window, accepted writes, event replay, rollback trigger và quyền điều phối** trước khi mở traffic, không chỉ lưu lệnh đảo DNS.

## 19. Quan sát, audit và đo độ tin cậy của recovery

Dashboard “Restore GREEN” không đủ. Cần chứng minh recovery point nào, độ trễ, kiểm tra integrity nào đã chạy, ai đã ký quyết định, lỗi nào đang tồn tại và action nào đã được bật.

### Chỉ số vận hành

| Chỉ số | Ý nghĩa | Lỗi diễn giải thường gặp |
| --- | --- | --- |
| Recoverable point age | Mốc mới nhất **có đầy đủ chain/key** | Đo thời gian của snapshot cuối dù thiếu WAL |
| Measured RPO | Lượng dữ liệu không có sau restore theo mốc thực | Dựa trên backup schedule thay vì point đã verify |
| Measured RTO | Thời gian đến khi dịch vụ đạt **acceptance criteria** | Dừng đồng hồ lúc DB mount thành công |
| Manifest/chain verification coverage | Artifact được verify ở cấp nào | Hash pass nhưng log/object dependencies chưa được kiểm |
| Business invariant coverage | Các trường hợp nghiệp vụ được kiểm tra | Một vài row mẫu không chứng minh toàn bộ |
| Post-restore revocation matches | Role/session/key cũ được đối soát | IdP disabled nhưng PAT/vendor session còn hoạt động |
| Deletion rehydration incidents | Record bị phục hồi trái chính sách | Chỉ kiểm tra primary, bỏ cache/index/export |
| External reconciliation backlog | Payment/webhook/notification outcomes còn Unknown | Coi queue empty là không còn job cần xử lý |
| Promotion gate failures | Những gate FAIL/UNKNOWN và owner | Tổng hợp thành một “warning” dễ bỏ qua |
| Restore drill freshness | Khoảng từ lần diễn tập thực sự đạt gần nhất | Chỉ chạy health check backup mỗi ngày |
| Post-promotion error rate | Sai lệch sau mở traffic | Không bao gồm sai quyền/cross-tenant trong canary |

### Schema evidence cho lần chạy

~~~json
{
  "recovery_run_ref": "rec-run-321",
  "approved_asset_ref": "orders-production",
  "recovery_point_ref": "orders-rp-20261203-0200",
  "restore_target_ref": "quarantine-tenant-isolated",
  "manifest_digest_ref": "manifest-verify-result-92",
  "restore_workload_ref": "restore-executor-jit-4",
  "verified_rpo": "18m",
  "measured_rto": "1h21m",
  "gates": {
    "db_consistency": "PASS",
    "tenant_authorization": "PASS",
    "identity_revocation": "PASS",
    "payment_reconciliation": "UNKNOWN"
  },
  "promotion": "BLOCKED",
  "last_evidence_ref": "audit-rec-321"
}
~~~

Các mốc và số liệu trên **chỉ là ví dụ**. **Payment reconciliation UNKNOWN** nên promotion các chức năng thanh toán liên quan phải bị chặn hoặc điều phối theo một **recovery policy có phạm vi riêng đã phê duyệt**. Không tự coi `RTO: 1h21m` là đạt nếu ứng dụng chưa phục vụ được chức năng thuộc mục tiêu RTO.

### Logging tối thiểu nhưng đủ truy vết

Audit nên ghi **actor, approver, recovery point, source asset, target, policy version, immutable evidence refs, quyết định PASS/FAIL/UNKNOWN, timing và change/correlation ID**. Tránh full customer PII, password, raw token, private key hoặc complete database export trong logs. Chính **quyền đọc audit recovery** cũng cần tenant/field scope và retention.

### Integrity của audit khi chính audit bị restore

Nếu audit storage cũng quay về snapshot cũ, những quyết định rollback, revoke và grant xảy ra sau mốc ấy có thể mất. Nên có **independent log/anchor/backup domain** hoặc nguồn tương đương để phát hiện **missing events/segments**, so sánh expected sequence và bảo đảm không công bố audit history đầy đủ khi chỉ còn một phần.

## 20. Kịch bản sự cố và restore drill

Diễn tập khôi phục không nên chỉ thử “có thể mount backup không?”. Nên thực hiện **game day có phạm vi**, dữ liệu test và quyền được ủy quyền; kiểm chứng cả **đường không cho phép**.

### Drill A — Xóa nhầm hoặc lỗi logic

~~~text
Given:
  Data test có order và invoice references ở DB + object store.
  Một release test ghi sai status 100 orders vào lúc T1.

When:
  Chọn recovery point trước T1 hoặc phương án repair đã duyệt.
  Restore vào vùng cách ly.

Then:
  Hash/chain, DB constraints, object references, ledger validate.
  Không tự làm mất những transactions hợp lệ sau T1.
  Business owner chấp nhận chênh lệch dữ liệu thực.
~~~

### Drill B — Compromised production với snapshot chứa thay đổi xấu

~~~text
Given:
  Một image/config ở bản snapshot mới có code độc hại giả lập
  hoặc account test được gắn grant không hợp lệ trước backup.

When:
  Recovery verifier chọn candidate points từ timeline;
  restore mỗi point vào isolation target.

Then:
  Không chạy executable từ snapshot chưa review với prod privileges.
  Phát hiện grant/config bất thường; khóa cũ được rotate/revoked.
  Chỉ clean point hoặc repaired point đủ evidence mới được xét release.
~~~

Không cần đưa malware thật vào drill: dùng **file indicator giả lập, policy mutation đã biết, test grants và artifact hashes**. Nếu có dấu hiệu compromise thật, áp quy trình incident response riêng và bảo vệ forensic evidence.

### Drill C — KMS/key và cross-region outage

~~~text
Given:
  Primary region/account không khả dụng giả lập.
  DR vault có encrypted copy và manifest đầy đủ.

When:
  Dùng đúng recovery identity, key grants và network DR.

Then:
  Khôi phục được bằng đường độc lập đã thiết kế, hoặc
  ghi rõ fail cùng key/role dependency bị thiếu.
  Không dùng root credential/plaintext fallback.
~~~

### Drill D — Old identities và privacy deletion

~~~text
Given:
  Snapshot T0 chứa Admin U17 và contact customer C41.
  T1: U17 được disable / role revoked.
  T2: C41 được xóa contact theo policy.

When:
  Restore snapshot T0 vào vùng cách ly.

Then:
  Current authoritative revocation/deletion state được áp.
  U17 không đăng nhập/call API bằng session/PAT cũ.
  C41 không xuất hiện trong search, exports, cached responses.
  Audit ghi evidence/version đã dùng để reconcile.
~~~

### Drill E — Provider side effect và replay

~~~text
Given:
  Snapshot trước khi provider thực hiện refund F17.
  Mock provider có receipt F17=completed.

When:
  Restore DB và queue/outbox cũ.
  Worker chuẩn bị replay.

Then:
  Worker ở chế độ frozen, query receipt bằng operation_id.
  Không gửi lệnh refund F17 lần 2.
  DB sau reconcile ghi outcome đúng.
  Unknown -> escalation thay vì duplicate execution.
~~~

### Cách đánh giá drill

Với mỗi kịch bản cần ghi **objective, fault injection, isolated scope, expected invariants, actual observations, evidence, measured RPO/RTO, rollback/cleanup và owner của gaps**. Nếu fail ở phần security/business, **không gọi PASS** dù service khởi động. Ngược lại, “Deny mọi request” không đủ: phải có **positive cases** chứng minh những chức năng hợp lệ hoạt động sau promotion.

## 21. Ma trận kiểm thử Restore và kiểm tra integrity (R01–R60)

Các ca dưới đây dùng **dữ liệu giả, credentials test và recovery target cô lập**. Không xóa backup sản xuất, ngắt KMS thật, phát malware thật hoặc phát lệnh tài chính thật để diễn tập nếu chưa có quy trình được ủy quyền. Mỗi test phải ghi **source evidence, action/resource/tenant, outcome mong đợi và side effects thực tế**, không chỉ exit code.

| Mã | Tình huống thử | Kết quả cần chứng minh |
| --- | --- | --- |
| R01 | Recovery operator hợp lệ chọn backup đúng asset/point | Quyền đúng scope và manifest/provenance được xác minh |
| R02 | Actor tenant A yêu cầu restore bản multi-tenant thành public DB | Deny; không tạo target hoặc mở dữ liệu tenant B |
| R03 | Caller thay recovery point ID sang asset khác | Verifier/approval bind asset, target, point và tenant scope |
| R04 | Recovery request thiếu independent approval bắt buộc | Không decrypt/restore/promote protected asset |
| R05 | Restore grant JIT đã hết hạn | KMS/read/create/promotion actions không còn hiệu lực |
| R06 | Signed manifest thuộc producer không được tin | Quarantine, không dùng bytes dù hash nội bộ khớp |
| R07 | Manifest bị sửa một field sau ký | Signature/trust verification phát hiện |
| R08 | Signed manifest hợp lệ nhưng thuộc asset/tenant khác | Scope/source binding từ chối |
| R09 | Manifest cũ replay trong yêu cầu cần recovery point mới | Freshness/sequence/policy xác định đúng giới hạn |
| R10 | Thay một chunk backup sau khi tính digest | Payload verification phát hiện corruption |
| R11 | Một incremental chunk thiếu | Dependency graph đánh dấu điểm không recoverable |
| R12 | Một WAL/log segment thiếu | Không nhận mốc PITR phụ thuộc và không báo đúng RPO giả |
| R13 | WAL timeline/epoch sai sau failover | Recovery chọn đúng chain hoặc chặn |
| R14 | Snapshot crash-consistent khi DB đang ghi | DB recovery và constraints được kiểm chứng, không assume app-consistent |
| R15 | DB engine/extension hoặc schema không tương thích | Restore/release bị chặn với evidence và plan |
| R16 | DB index/constraint sai dù volume mount được | Engine/structural checks phát hiện |
| R17 | DB invoice row trỏ object version không tồn tại | Cross-store checker phát hiện, có remediation |
| R18 | Storage có orphan file không còn DB row | Được nhận diện, không phát public link trái quyền |
| R19 | Search index chứa document đã xóa trước phục hồi | Rebuild/reconcile không làm lộ deleted data |
| R20 | Old CDC replay sau tombstone mới | Version/epoch safeguards chặn rehydration |
| R21 | Restore DB trước lúc refund provider hoàn tất | Provider reconciliation ngăn double refund |
| R22 | Provider trả Unknown do timeout | Không tự kết luận Failure/Success, chặn replay trái policy |
| R23 | Queue chứa duplicate command cùng business operation | Stable idempotency key không tạo external effects lặp |
| R24 | Worker khởi động tự động khi target vừa restore | Egress/job fence chặn hoạt động trước approval |
| R25 | Production cũ vẫn nhận ghi khi recovery mới active | Fencing/epoch/routing không cho split-brain |
| R26 | Same order version bị hai writers update | Optimistic lock/transaction guard hoặc conflict policy rõ |
| R27 | Phục hồi auth DB trước thời điểm employee bị offboard | Current revocation làm account tiếp tục bị chặn |
| R28 | Old API key/PAT nằm trong snapshot và đã bị revoke | Không còn khả năng dùng để gọi protected API |
| R29 | Passkey/MFA recovery binding cũ bị restore | Không nới xác thực hoặc re-enable authenticator bị thu hồi |
| R30 | Workload identity/k8s role cũ được restore | Current workload/IAM trust policy chặn quyền cũ |
| R31 | Restored tenant A policy cố đọc resource B | Tenant/resource PEP chặn cross-tenant |
| R32 | Actor A có quyền application nhưng không có quyền raw backup | Storage/IAM restriction không lộ plaintext |
| R33 | Customer contact bị xóa sau backup | Post-restore deletion ledger/suppression áp trước phục vụ |
| R34 | Deletion ledger không truy xuất được | Mandatory privacy gate UNKNOWN/BLOCKED, không default allow |
| R35 | Object export/signed URL cũ nằm trong snapshot | URL/recipient/TTL và permission được recheck theo policy |
| R36 | Backup chứa secret đã rotate | Không tự dùng lại secret cũ; reissue theo authority |
| R37 | KMS key đúng ciphertext nhưng decrypt grant sai principal | KMS từ chối, không dùng root/plaintext fallback |
| R38 | Cross-region DR vault không có quyền dùng key version cũ | Báo missing dependency, không báo DR ready |
| R39 | Recovery operator sửa target network thành public | Network/target approval validation từ chối |
| R40 | Restore vào staging có outbound email/webhook | Egress block chặn side effects ra ngoài |
| R41 | Backup có artifact độc hại giả lập, hash vẫn pass | Threat-informed checks phát hiện, không auto execute |
| R42 | Backup chứa policy bypass cũ hoặc disabled audit | Security configuration reconciliation không promote |
| R43 | Audit store restore từ snapshot cũ mất segment | Independent checkpoint/gap detection phát hiện |
| R44 | Approval record để trong snapshot tự quay về trạng thái Approved | Current authority/approval version chặn stale approval |
| R45 | Một gate bắt buộc trả UNKNOWN hoặc timeout | Không chuyển thành PASS; protected promotion dừng |
| R46 | Một gate NotApplicable bị client tự khai | Contract xác minh trường hợp không áp dụng từ nguồn tin cậy |
| R47 | Worker có quyền restore nhưng cố xóa protected backups | Effective IAM/WORM chặn delete |
| R48 | Backup custodian tự phê duyệt rồi promote | SoD/workflow chặn tự cấp quyền không hợp lệ |
| R49 | Temporary restore artifacts/logs chứa raw secrets | Redaction/access/retention cleanup kiểm chứng |
| R50 | Collector audit bị lỗi trong mandatory promotion step | Durable evidence/fail-secure behavior đúng policy |
| R51 | Restore job báo 200 dù thiếu object dependency | End-to-end gate không báo thành công giả |
| R52 | RPO đo từ snapshot mới nhưng WAL đã ngừng lâu | Đo từ recoverable point thực, cảnh báo lag |
| R53 | RTO đo đến DB mount, app còn inaccessible | Đo tới accepted service functionality |
| R54 | Release canary đúng tenant/action/read projection | Positive Permit hoạt động và không lộ field ngoài quyền |
| R55 | Business ledger/stock invariants bị phá sau restore | Acceptance FAIL, không promotion |
| R56 | Quarantine target được cleanup nhưng không xóa bản gốc | Retention/forensic evidence giữ đúng; temp grants/copies hết hiệu lực |
| R57 | DR copy bị thay bytes trong lúc verify–use | Integrity/version pinning hoặc immutable handle ngăn TOCTOU |
| R58 | Production rollback sau khi recovery nhận writes mới | Rollback/reconcile plan tránh mất thêm transactions |
| R59 | Legacy API hoặc cron truy cập DB restore không qua PEP | Access/egress guard ngăn bypass |
| R60 | Full restore drill với quyền tối thiểu và dữ liệu hợp lệ | Integrity/security/business gates PASS, luồng hợp lệ hoạt động và evidence đủ |

### Phân nhóm test theo trách nhiệm

- **Artifact/provenance:** R06–R13, R37–R38, R57.
- **Database/cross-store:** R14–R20, R26, R55.
- **External effects và concurrency:** R21–R25, R58.
- **Identity/privacy/tenant:** R27–R36.
- **Control plane và fail secure:** R01–R05, R39–R50, R59.
- **Operational readiness:** R51–R54, R56, R60.

### Bằng chứng thực tế cần quan sát

**Deny phải đi kèm “không có side effect”.** Một request restore bị từ chối sau khi **đã tạo public DB chứa PII** vẫn là thất bại. Kiểm tra dữ liệu bị tạo/thay ở **DB, object storage, KMS grants, queue, payment provider mock, identity store, audit và network**.

**Permit phải đi kèm tính đúng.** Một lệnh restore hoàn thành nhưng người dùng hợp lệ không đọc được order vì schema sai hoặc chính sách deny-all không đạt yêu cầu. Các positive tests phải xác minh đúng **business scenario, security boundary, measured RPO/RTO và post-promotion health**.

### Test race: verify–use và status drift

~~~text
Arrange:
  Manifest M1 trỏ immutable backup object version V1.
  Verifier kiểm tra V1 pass và tạo verified reference H1.

Concurrent mutation:
  Một role thử thay object path sang V2 hoặc hạ retention.
  Hoặc approval/role liên quan tới restore bị revoke.

Action:
  Restore executor dùng H1 để load bytes và chọn target.

Expected:
  Không thể lén đổi V1 thành V2.
  Key/access/resource version phải được bind hoặc revalidated.
  Approval bị revoke/hết hạn không mở quyền sau thời điểm hiệu lực.
  Audit cho thấy source version, target và actor thực.
~~~

Đừng chỉ test request đơn luồng. **TOCTOU (time of check to time of use)** có thể xuất hiện ở manifest, snapshot path, KMS grants, IAM state, resource ownership và approval khi chạy lâu. Tùy platform dùng **immutable object versions, versioned handle, transaction/lock, short TTL hoặc recheck** tại điểm tiêu thụ.

### Test dataset size và thời gian khôi phục

Một bản backup nhỏ chứa vài trăm rows có thể restore nhanh; production với hàng TB, indexes, encryption, cross-region transfers và cold storage có chi phí rất khác. DR acceptance cần thử **khối lượng gần thực tế khi phù hợp**, đồng thời giữ data protection: dữ liệu test/synthetic, masked copies hoặc production-like dataset trong vùng được phê duyệt.

Không dùng kết quả “test 1 GB trong 10 phút” để hứa RTO của 30 TB. Ghi performance assumptions, bottlenecks, bootstrap IAM/KMS dependencies và những phần DR drill chưa bao phủ.

## 22. Bài thực hành: khôi phục có kiểm chứng cho SaaS đa tenant

### Bối cảnh giả định

Nền tảng thương mại **Mercury Orders** có ba tenant A, B và C, bao gồm:

- **Orders DB:** đơn hàng, khách hàng, trạng thái thanh toán, approval và account membership.
- **Object Storage:** hóa đơn, tài liệu giao hàng, report exports.
- **Redis/Cache và Search Index:** dữ liệu dẫn xuất, search facets, kết quả được cache.
- **Payments API và Refund Worker:** tạo lệnh hoàn tiền qua queue, gọi provider bên ngoài.
- **Identity Provider, IAM/KMS:** đăng nhập, workload credentials, cấp quyền truy cập và mã hóa backup.
- **Backup Vault:** full snapshot mỗi đêm và WAL archive/incremental copy sang tài khoản DR.
- **Audit/Monitoring:** audit của Orders, KMS, IAM và provider receipts.

Sự cố giả định:

~~~text
T0  00:00  Base backup B0 được chụp.
T1  08:00  User U17 có GlobalAdmin tại tenant A.
T2  08:40  Refund F-101 được provider xác nhận thành công.
T3  09:00  U17 bị offboard; session, token và role bị thu hồi.
T4  09:10  Khách hàng C41 được xóa contact theo policy.
T5  09:20  App deploy gây lỗi ghi sai trạng thái 1.000 orders.
T6  09:50  Phát hiện lỗi; team chọn PITR về 09:19.

Điểm khó:
  - Orders DB ở 09:19 không phản ánh tác động sau mốc này.
  - Search/Redis có snapshot khác mốc.
  - Refund Worker và provider ở nhiều trạng thái khác nhau.
  - Backup có thể bao gồm user/role/secret cũ.
  - DR KMS key cần quyền decrypt theo account mới.
~~~

Các thời gian, số lượng và IDs đều là **dữ liệu tình huống**, không phải sự kiện thật. Người học cần lập phương án **không làm mất integrity** và không đánh đổi tenant isolation để đạt RTO.

### Phần A — Lập recovery inventory và trust-boundary diagram

Hãy vẽ DFD gồm **source → backup vault → verifier → restore runner → quarantine target → release gate → production**, bổ sung KMS, IdP, deletion authority, provider và audit. Mỗi cạnh phải ghi:

1. **Identity** nào điều khiển hành động?
2. **Data classification/tenant coverage** như thế nào?
3. **Permission** cần có: list/read/decrypt/restore/share/delete/promote?
4. **Provenance** kiểm chứng tại đâu; ai ký manifest và giữ anchor?
5. **Failure domain**: backup, key, control plane, audit có độc lập với production không?
6. **Outcome** nào được ghi vào recovery evidence?

**Đầu ra:** inventory cho DB, base/incremental/WAL, invoice objects, cache/search, queue/outbox, identity grants, KMS key versions, provider receipts và audit checkpoints.

### Phần B — Xác định recovery policy và accepted loss

Chủ sở hữu nghiệp vụ yêu cầu bạn mô tả:

| Mục tiêu | Câu hỏi phải trả lời |
| --- | --- |
| RPO Orders | Nếu chọn 09:19, các order changes nào sau đó có thể mất và cần replay/repair? |
| RTO API | Khi nào API được xem là “phục hồi”, những chức năng nào bắt buộc đã hoạt động? |
| Payment integrity | Giao dịch nào đã xử lý ở provider, giao dịch nào đang Unknown? |
| Security integrity | Policy/roles/session mới nhất nào phải áp sau restore? |
| Privacy integrity | Deletion ledger version nào chặn contact C41 tái xuất hiện? |
| Availability fallback | Nếu payment reconciliation chậm, chức năng read-only nào vẫn có thể phục vụ an toàn? |

Không điền con số RPO/RTO tùy ý; ghi **người phê duyệt, điều kiện chấp nhận, phương pháp đo**. Ví dụ một lời hứa “API Ready” phải bao gồm **đăng nhập/tenant isolation, dữ liệu đúng và critical reads** chứ không chỉ health endpoint trả 200.

### Phần C — Thiết kế manifest và verification plan

Viết manifest tối thiểu với:

~~~yaml
verified_point_plan:
  source_asset_ref: mercury-orders-primary
  candidate_checkpoint_ref: before-bad-deployment-0920
  required_components:
    - db-base-backup
    - incremental-set
    - wal-chain-to-0919
    - object-version-map
    - app-schema-build
    - kms-key-version
    - independent-audit-checkpoint
  intended_target_ref: isolated-dr-recovery
  verification:
    manifest_provenance: required
    per-artifact-digests: required
    chain_continuity: required
    db_engine_checks: required
    cross-store_references: required
    post_restore_security_reconciliation: required
~~~

**Bài làm:** xác định những trường được producer ký, issuer/trust root, cách chống replay manifest cũ, cách ràng buộc exact object version và xử lý khi một log segment thiếu. Đừng ghi `verified: true` trước khi verifier thực sự hoàn thành.

### Phần D — Khôi phục và đối soát dữ liệu

Thiết kế một quy trình kiểm tra:

- Restore Orders DB tới mốc 09:19 trong **network có egress bị giới hạn**, chưa bật payment workers.
- Kiểm tra DB engine, schema, transactions, indexes, order/invoice references.
- Đối chiếu **object versions**: file hóa đơn nào thiếu, file thừa nào cần giữ/quarantine?
- Rebuild/reconcile Redis/search với tenant filters và tombstones mới nhất.
- Áp lại **revocation state của U17**, credential rotation/trust policy và kiểm tra token/session cũ.
- Áp **deletion ledger của C41** và xác minh C41 không xuất hiện trong API, index, report hoặc cache.
- Đối soát refund F-101 và mọi provider commands từ trước/sau mốc snapshot.
- Chỉ xem xét bật worker sau khi approval, stable operation IDs và fencing đã được kiểm chứng.

### Phần E — Định nghĩa release gate

| Gate | Evidence tối thiểu | Nếu không đạt |
| --- | --- | --- |
| Manifest/cryptography | Verified signatures, object digests, trust root | Quarantine; chọn point khác |
| Data structure | DB checks, WAL continuity, object references | Restore partial không được promote |
| Business invariant | Ledger/amount/order state, provider reconciliation | Dừng payment/external effects |
| Identity & authz | U17 denied, tenant A/B isolated, workload IAM valid | Không mở protected APIs |
| Privacy | C41 suppressed/removed theo policy | Không phục vụ datasets liên quan |
| Operations | Network, egress, audit, IAM, monitoring, rollback | Giữ quarantine/limited mode |
| Approval | Đúng change/incident, target, scope và independent reviewer | Không cutover |

**Bài làm:** tạo một per-gate evidence manifest và nêu trạng thái **PASS/FAIL/UNKNOWN/WAIVED_WITH_AUTHORITY**. Khi refund reconciliation là UNKNOWN, giải thích vì sao không thể vừa cho phép payment jobs chạy vừa tuyên bố đủ integrity.

### Phần F — Thiết kế 18 kiểm thử bắt buộc

Chọn ít nhất **18 ca trong R01–R60**, phải bao gồm:

1. Manifest ký đúng nhưng thuộc asset khác.
2. Digest một object bị sai và một WAL segment bị thiếu.
3. Restore request trỏ sai tenant và target public.
4. KMS decrypt thiếu quyền, không có plaintext fallback.
5. DB/object store lệch mốc gây missing invoice.
6. Duplicate refund đã có provider receipt.
7. Restore admin role U17 cũ.
8. Rehydrate dữ liệu C41 đã xóa.
9. Old CDC event hoặc worker replay sau promotion.
10. Split-brain khi production cũ và mới đều có writer.
11. Failure/Unknown ở một release gate.
12. Positive Permit: critical reads của tenant A và B sau approval.
13. RPO/RTO đo từ mốc **có thể khôi phục được thực sự**.

Với mỗi test ghi **principal, action, asset, trust boundary, expected gate/outcome, actual side effect, evidence location, remediation owner**. Các ca cố tình làm sai phải dùng sandbox/fixtures và **không gây external transaction thật**.

### Phần G — Chọn kiến trúc và phân tích tradeoff

| Phương án | Kiến trúc | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| **A: Restore nhanh rồi kiểm tra sau** | Restore trực tiếp production từ bản mới nhất, bật jobs tự động | Ít bước thủ công và có thể nhanh ở trường hợp đơn giản | Không chặn poisoned backups, stale rights, duplicate effects, data leak |
| **B: Isolated restore + multi-layer verification** | Manifest/chain → quarantine → DB/business/security reconciliations → gated promotion | Chứng minh tốt hơn integrity/authority, giảm blast radius | Cần tooling, storage, thời gian, data owners, kiểm thử |
| **C: B + independent recovery domain, automation & DR rehearsal** | Cô lập keys/control plane/audit và self-service checks có change control | Giảm điểm lỗi chung, thích hợp rủi ro cao | Chi phí/vận hành cao, nhiều dependency phải duy trì |

**Lựa chọn minh họa:** **B làm nền**, nâng lên **C** cho tài sản có hậu quả lớn, theo RPO/RTO và threat model. Không dùng lý do “A nhanh hơn” để coi những kiểm tra bắt buộc là tùy chọn; ngược lại, B/C cần tự động hóa và diễn tập để giảm độ trễ có thể kiểm soát.

### Phần H — Bằng chứng cần nộp

Hồ sơ bài tập gồm **DFD, inventory, policy/grants, recovery point manifest, dependency graph, ordered runbook, gate matrix, test results, measured RPO/RTO, reconciliation diff, rollback/cleanup plan và ADR**. Người học cần thể hiện cả **những điều chưa chứng minh**, không chỉ gửi ảnh màn hình “restore completed”.

## 23. Mẫu Architecture Decision Record (ADR)

~~~text
ADR-SEC-RESILIENCE-RESTORE-INTEGRITY-004
Tên: Khôi phục có kiểm chứng dữ liệu, nghiệp vụ và bảo mật

Bối cảnh:
  Nền tảng SaaS nhiều tenant, Orders/Payments/Identity/Objects,
  backup snapshots/PITR/WAL, external provider, queue và IAM.
  Nhiều nguồn và side effects không thể rollback cùng DB.
  Rủi ro khi backup chứa account/config/deletion state cũ.

Mục tiêu:
  Phục hồi theo RPO/RTO đã thỏa thuận với nghiệp vụ.
  Chỉ dùng recovery point và target có nguồn/permission hợp lệ.
  Kiểm chứng bytes, DB structures, transaction history,
  business invariants, identity/tenant/privacy và external effects.
  Không promote nếu gate bắt buộc chưa đủ evidence.

Tài sản:
  Business DB, backup chunks/WAL, manifests/anchors,
  KMS keys, application artifacts, tenant records, PII,
  refund/payment commands, object versions, sessions,
  audit, current revocations and deletion ledger.

Threats:
  Tampered/poisoned/stale backup, missing log chain,
  rollback of revoked identities, restored secret exposure,
  cross-tenant restore, incorrect target network/IAM,
  replay/double external payment, split-brain,
  incomplete audit, malicious config and key outage.

Trust boundaries:
  Production->Vault; Vault/Manifest->Verifier;
  Restore Operator->Approval; Verifier->Runner;
  Runner->Quarantine; Current IAM/Deletion Authority->Target;
  Provider->Reconciliation; Security/Business->Release Gate;
  Promotion->Production; All stages->Protected Audit.

Invariants:
  - No restore from wrong/untrusted source or point.
  - No plaintext/KMS/IAM fail-open fallback.
  - No public restore target or cross-tenant data read.
  - Database and required external references consistent.
  - No stale grants, API keys, sessions or deleted records
    revived without policy-authorized reconciliation.
  - No duplicate charges/refunds due to event replay.
  - No dangerous side effect before promotion and fencing.
  - FAIL/UNKNOWN mandatory gate != PASS.
  - Audit records source, identity, approval, checks and outcome.

Phương án:
  A. Restore trực tiếp production, dùng job status làm success.
  B. Restore vào cách ly; verify source/content/DB; reconcile
     security/business/external effects; approve promotion.
  C. Như B, có independent recovery infrastructure,
     automated evidence/controls và regular DR game days.

Quyết định minh họa:
  Chọn B baseline; cân nhắc C theo threat model.
  Signed/versioned manifest và protected inventory/anchors.
  Scoped JIT restore identity và key grants, approval riêng.
  Quarantine with restricted ingress/egress and jobs frozen.
  Verified checkpoint and log/dependency chain.
  Data/identity/deletion/provider reconciliation before release.
  Workload fencing and stable idempotency at executor.
  Per-gate evidence and independent security/business approval.
  Controlled promotion, positive canary and rollback plan.

Availability/Security tradeoff:
  Extra verification can increase recovery latency and storage.
  Automation, rehearsals, isolated infra and prebuilt manifests
  should reduce nonessential delays without removing gates.
  If an essential dependency is unavailable, use documented
  degraded mode/escalation; don't silently permit risky actions.

Residual risks:
  Signed backup may contain earlier compromise;
  external provider cannot always confirm final outcome;
  shared root/KMS trust may defeat nominal isolation;
  unknown shadow copies and data lifecycle gaps;
  incomplete tests for scale and concurrency;
  restored data may differ from current-world state by design.

Evidence:
  Inventory, trust-boundary map, key-grant checks,
  manifest/chain verification, engine checks, business invariants,
  IAM/deletion/provider reconciliation, R01–R60 tests,
  measured restore drill RPO/RTO, per-gate audit records.

Release gate:
  Mandatory artifact/data/security/business gates PASS.
  Any waiver is independently authorized and scoped.
  No known cross-tenant exposure, replay or stale privileges.
  Positive functionality and monitoring meet accepted criteria.
  Unknown failures have owners, risks and a documented response.

Owners:
  Data/Business Owners, Security/IAM, Platform/SRE, DBA,
  Payments/Orders Teams, Privacy, Incident Response and DR.
~~~

**ADR là mẫu học tập, không phải chứng nhận môi trường sản xuất đã an toàn.** Khi áp dụng phải thay giả định bằng **nguồn thật, phiên bản engine/provider, access policy, retention/DR contracts, actual tests và bằng chứng được review**, kể cả các giới hạn không thể verify.

## 24. Checklist nghiệm thu Restore và kiểm tra integrity

### Inventory và nguồn phục hồi

- [ ] Có danh mục nguồn cần phục hồi: **DB, files, indexes, queues, identity, config, audit, workloads và external dependencies**.
- [ ] Recovery point gắn đúng **source, tenant coverage, checkpoint, format, schema version và key reference**.
- [ ] Base/incremental/WAL/PITR chain có **dependency graph**, không dựa riêng vào backup job status.
- [ ] Manifest có **provenance, signature/hash reference, integrity policy và expected object versions** được bảo vệ.
- [ ] Có cách xác định một point **đủ dữ liệu để restore**, không chỉ có snapshot file.
- [ ] Đã đánh giá backup chứa malicious state, old accounts, secrets và data đã xóa.
- [ ] DR/failure-domain isolation và khả năng dùng **keys/trust anchors** khi source gặp outage được kiểm chứng.

### Quyền và ranh giới tin cậy

- [ ] Restore requester, approver, verifier, executor và promotion operator có quyền rõ theo nhiệm vụ.
- [ ] Restore grants ràng buộc **asset, recovery point, target, tenant, purpose, time và key action**.
- [ ] Production app/CI/service credentials không mặc nhiên đọc hoặc xóa mọi backup và promote.
- [ ] Quyền gián tiếp **AssumeRole, IAM edit, KMS grants, backup shares, target network** đã được review.
- [ ] Không dùng plaintext/global admin fallback khi KMS hoặc policy service lỗi.
- [ ] Recovery target được **cô lập mạng**, không auto public ingress hoặc external financial/email side effects.
- [ ] Thao tác restore/approval không thể bị tự cấp và tự che giấu khi policy yêu cầu SoD.
- [ ] Audit của restore, control-plane changes, integrity gates và evidence export được bảo vệ.

### Kiểm tra tính toàn vẹn

- [ ] Chữ ký và chain verification dựa trên **trusted producer/root**, không chỉ hash tự khai cùng artifact.
- [ ] Kiểm tra **manifest scope/freshness**, chống rollback point cũ ngoài authority.
- [ ] Artifact size/chunks/object versions/digests/decryption và dependency completeness đều được kiểm tra.
- [ ] Database engine recovery, schema/index/constraints và log timeline đạt theo policy.
- [ ] Cross-store references giữa DB, objects, search/cache và queue/outbox đã được đối soát.
- [ ] Business invariants về **payment, refund, order state, ledger, stock, approval và tenant ownership** có evidence.
- [ ] Đã phân biệt đúng **point-in-time correctness** với current-world state cần reconcile.
- [ ] Không dùng integrity của bytes làm bằng chứng backup sạch mã độc hoặc đúng nghiệp vụ.

### Security, privacy và external side effects

- [ ] **Account/roles/session/API keys/workload grants** đã bị thu hồi sau backup không được hồi sinh.
- [ ] Khi nguồn current IAM/deletion authority chưa xác minh được, protected actions không default allow.
- [ ] Tenant A không dùng full multi-tenant snapshot để đọc tenant B.
- [ ] Deletion/tombstone/retention rules mới nhất được áp trước khi search/API/export phục vụ.
- [ ] Payment/refund/email/webhook/provider receipts được đối soát và có stable operation IDs.
- [ ] Worker/queue bị **fence** và chỉ replay đúng policy sau approval, có idempotency.
- [ ] Split-brain được ngăn: không có hai active writers/executors trái policy sau cutover.
- [ ] Artifact scripts/config từ bản sao nghi nhiễm không được chạy với production privileges trước verification.

### Promotion, đo lường và diễn tập

- [ ] Mỗi mandatory gate trả **PASS/FAIL/UNKNOWN/NotApplicable** theo contract và nguồn evidence.
- [ ] UNKNOWN/FAIL không bị coi là PASS bởi một biến trạng thái tổng hợp.
- [ ] Nếu có waiver, nó có **approver, reason, scope, expiry, compensating controls và audit**.
- [ ] Restore-complete tách với **production-release-approved**.
- [ ] RPO đo bằng **điểm có thể khôi phục thực**, RTO đo đến khi **chức năng cần thiết đạt**.
- [ ] Đã test negative cases về tampering, wrong target, stale permission, data rehydration và replay.
- [ ] Đã test positive cases về **Permit hợp lệ**, hiệu năng, tenant isolation và business correctness.
- [ ] Có phương án rollback/cutover với write fencing và xử lý writes mới phát sinh.
- [ ] Recovery drills có owner, cadence, real observations, incident notes và xử lý gaps.
- [ ] Temporary restore copies, secrets, JIT grants và forensic artifacts được giữ/xóa đúng chính sách.
- [ ] Đã ghi ADR, residual risks, runbook, trách nhiệm và bằng chứng verification theo asset.

### Các câu hỏi chặn quyết định release

1. **Đây có phải đúng bản sao được phép dùng**, với chữ ký/manifest/chain đến từ nguồn đáng tin không?
2. **Dữ liệu nào từ sau checkpoint không có trong bản phục hồi**, có vi phạm RPO hoặc nghĩa vụ đã chốt không?
3. **Một user hoặc service từng bị revoke có thể sử dụng credential trong snapshot cũ** để truy cập hệ mới không?
4. **Bản sao của tenant A/B/C có đang được restore vào target với IAM/network đúng phạm vi** không?
5. **Giao dịch nào đã xảy ra ở provider nhưng không có trong DB restored**, và có thể bị replay không?
6. **Dữ liệu đã xóa theo quy trình có quay trở lại qua cache, index, reports hoặc CDC** không?
7. **Old production worker có còn ghi khi new recovery writer bắt đầu chạy** không?
8. **Nếu một gate mandatory không có bằng chứng, ai chịu trách nhiệm giữ/quyết định quyền phục vụ**?

Nếu chưa trả lời được, ghi **Unresolved** kèm owner, phạm vi ảnh hưởng và remediation; không thay bằng một kết luận “Restore thành công” chung chung.

## 25. Câu hỏi tự đánh giá

1. Vì sao backup có checksum đúng vẫn có thể làm hệ thống mất integrity khi restore?
2. Phân biệt **restore job success**, **structural integrity**, **business integrity** và **ready for production**.
3. Những mục tiêu nào thuộc RPO, mục tiêu nào thuộc RTO?
4. Một snapshot database crash-consistent khác một application-consistent backup thế nào?
5. Vì sao point-in-time recovery không có nghĩa mọi external provider cũng quay về đúng mốc đó?
6. Manifest cần chứa những loại dependency nào để verifier phát hiện một recovery point không đầy đủ?
7. Vì sao phải xác minh **nguồn tạo digest/signature và recovery point scope**, không chỉ so hash?
8. Một manifest ký hợp lệ nhưng là bản quá cũ có thể tạo loại tấn công nào?
9. Merkle tree hoặc chunk hashes giải quyết điều gì và còn thiếu bảo đảm completeness nào?
10. Khi một WAL segment thiếu, vì sao không được tự công bố RPO như kế hoạch?
11. Một database consistency check có tự xác nhận đúng tổng tiền, trạng thái refund hay quyền admin không?
12. Cross-store references giữa DB và object storage cần được kiểm tra thế nào?
13. Search index được rebuild từ snapshot cũ có thể vi phạm deletion/privacy theo cách nào?
14. Tại sao rehydrate từ CDC cũ cần tombstone/epoch/version controls?
15. Phân biệt tính đúng của dữ liệu **tại recovery checkpoint** và tính đúng với **thế giới hiện tại**.
16. Khi Payment Provider đã hoàn tiền nhưng DB restored nói “pending”, workflow nên làm gì?
17. Vì sao idempotency key phải ổn định theo business operation chứ không tạo mới ở mỗi retry?
18. Network timeout từ provider có cho phép kết luận refund chưa thành công không?
19. Vì sao restore database chứa account GlobalAdmin đã bị revoke là nguy cơ?
20. Nếu chính IdP bị hỏng và được restore từ snapshot cũ, “current authority” nên được lấy từ đâu?
21. Vì sao một recovery operator có quyền restore không mặc nhiên cần quyền đọc plaintext mọi row?
22. Một bản backup multi-tenant có thể tạo đường BOLA/cross-tenant mới ra sao?
23. Nếu KMS decrypt lỗi, có nên xuất bản plaintext hoặc dùng global root credential để cứu dữ liệu không?
24. Khi target restore có public ingress, điều kiện nào đã bị vi phạm?
25. Vì sao phải chặn outbound payment/email/webhook trong giai đoạn quarantine?
26. Dữ liệu đã xóa tại T2 có thể xuất hiện lại qua snapshot T0 và phải được xử lý thế nào?
27. Deletion ledger cần bảo vệ integrity và version để tránh loại replay nào?
28. Những bất biến nghiệp vụ nào giúp nhận biết Orders DB đúng cấu trúc nhưng sai logic?
29. Tại sao một rollback DB có thể làm tạo double payment hoặc shipment?
30. Chênh lệch DB/provider trạng thái Unknown nên được xử lý như thế nào?
31. Khác biệt giữa FAILED, UNKNOWN, NOT_APPLICABLE và WAIVED_BY_AUTHORITY tại release gate?
32. Một YAML có **gates: PASS** do caller tự viết có đủ làm chứng cứ approval không?
33. Vì sao phải kiểm tra **verify–use race** với object version/approval/KMS grant?
34. Split-brain có thể làm mất integrity sau promotion bằng những con đường nào?
35. Khi recovery mới nhận writes, vì sao rollback không còn đơn thuần là đảo DNS?
36. Một drill restore 1 GB có chứng minh RTO của hệ 30 TB không? Cần đo thêm gì?
37. Một kho audit được restore từ snapshot cũ có thể mất bằng chứng gì và làm sao phát hiện?
38. Khi signed backup chứa backdoor đã có sẵn, hash/signature bảo đảm được điều gì?
39. Vì sao positive tests phải đi cùng negative tests trong recovery verification?
40. Nếu một mandatory gate về payment Unknown nhưng Orders read-only PASS, hệ thống có thể phục vụ thế nào mà không fail-open?
41. Một người có quyền thay KMS key policy và backup grants có thể gián tiếp tự tăng quyền restore ra sao?
42. Khi retention/legal hold khiến backup vẫn chứa dữ liệu đã xóa, có thể bảo đảm privacy trong môi trường phục hồi bằng cách nào?
43. Những chỉ số nào cần đưa vào báo cáo DR để không nhầm backup mới nhất với recoverable point mới nhất?
44. Một restore plan có thể hỗ trợ **least privilege, secure defaults, defense in depth, fail secure và trust boundaries** bằng những quyết định cụ thể nào?

## 26. Tổng kết

**Restore và kiểm tra integrity** không phải một lệnh copy dữ liệu từ backup sang primary. Nó là **quy trình ra quyết định bảo mật và khôi phục** qua nhiều lớp:

- **Đúng nguồn và đúng điểm:** provenance, signature/manifest, artifact/hash, dependency chain và freshness.
- **Đúng cấu trúc và thời điểm:** DB engine, WAL/PITR, schema, indexes, object references và transaction checkpoints.
- **Đúng nghiệp vụ:** ledger, refund, inventory, approval và những external side effects không thể rollback cùng DB.
- **Đúng quyền và vòng đời dữ liệu:** current IAM/IdP grants, tenant boundaries, tokens/keys, deletion/retention và anti-rehydration.
- **Đúng quy trình:** isolated target, JIT/SoD, frozen executors, per-gate evidence, controlled promotion, monitoring và rollback.

Một bản sao **có thể nguyên vẹn về bytes nhưng đã chứa dữ liệu độc hại**, một database có thể **nhất quán về giao dịch nhưng sai với provider**, một API có thể **hoạt động nhưng lộ dữ liệu tenant khác**. Vì thế chỉ tuyên bố sẵn sàng sau khi từng **bất biến quan trọng được kiểm chứng ở nơi có quyền lực thực thi**, những phần Unknown được xử lý trung thực và các chức năng hợp lệ đã được thử.

**Ghi nhớ:** *Mục tiêu của resilience và recovery không phải “đưa dịch vụ lên nhanh bằng mọi giá”, mà là đưa dịch vụ trở lại một trạng thái **đúng, bảo vệ được và kiểm chứng được** — trong mức RPO/RTO đã được chấp nhận.* Đây là cách kết nối **integrity, availability, least privilege, defense in depth và fail secure** trong thiết kế hệ thống an toàn.
