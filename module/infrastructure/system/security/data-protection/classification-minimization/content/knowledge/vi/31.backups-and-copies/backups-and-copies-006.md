# Snapshot classification – Phân loại mức nhạy cảm của snapshot và mọi bản sao

**Snapshot classification** là quá trình xác định, ghi nhận, kiểm chứng và duy trì **mức phân loại dữ liệu cùng các yêu cầu xử lý tương ứng** cho một snapshot tại thời điểm chụp, trong suốt quá trình lưu, sao chép, chia sẻ, khôi phục và xóa. Snapshot có thể là ảnh chụp trạng thái database, volume, máy ảo, filesystem, object store hoặc một tập dữ liệu phục vụ backup và phân tích. **Snapshot không tự trở thành dữ liệu ít nhạy cảm hơn chỉ vì nó không còn nằm trong hệ thống nguồn đang hoạt động.**

Ví dụ, production database có bảng đơn hàng mức INTERNAL, địa chỉ khách hàng mức CONFIDENTIAL và giấy tờ xác minh mức RESTRICTED. Một snapshot toàn database chứa cả ba nhóm. Gắn nhãn INTERNAL vì phần lớn bảng là dữ liệu đơn hàng có thể khiến backup copy được phục hồi vào môi trường QA, cấp quyền cho nhiều kỹ sư và vô tình để lộ hồ sơ RESTRICTED. Ngược lại, nếu xuất **một tập con đã được che và được xác minh** chỉ chứa dữ liệu phục vụ bài test, tập dẫn xuất đó có thể được đánh giá riêng theo phạm vi, rủi ro liên kết và người nhận; không được hạ nhãn bằng cách đổi tên file.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chương **Backup và bản sao**, bài học này nối **data inventory, phân loại và gắn nhãn, tối thiểu hóa thu thập/xử lý/chia sẻ, masking, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử** thành một chuỗi kiểm soát có thể truy vết. Mục tiêu không phải chỉ “thêm tag classification vào bucket”, mà là bảo đảm **snapshot được nhận biết như một tài sản dữ liệu độc lập có nguồn gốc, quyền, mục đích, vòng đời và bằng chứng phân loại**.

> **Nguyên tắc cốt lõi:** khi tạo snapshot chứa nhiều loại dữ liệu, **mức bảo vệ mặc định của bản chưa được biến đổi/xác minh không thấp hơn mức nhạy cảm cao nhất của dữ liệu nằm trong phạm vi có thể truy cập**. Nếu không xác định được đầy đủ nội dung hoặc nhãn nguồn, áp trạng thái bảo vệ bảo thủ và review. Chỉ hạ phân loại dựa trên **bằng chứng về nội dung thực tế, phép biến đổi, nguy cơ tái nhận diện và bối cảnh sử dụng**, không dựa trên tên, định dạng hay ý định của người tạo.

## 1. Snapshot classification giải quyết vấn đề gì?

Trong nhiều hệ thống, chính sách truy cập production đã được thiết kế chặt, nhưng snapshot hoặc restore test lại nằm ở tài khoản đám mây, region, backup vault hoặc môi trường CI khác. Nếu nhãn và chính sách không đi theo bản sao, đội vận hành có thể **áp sai quyền, chia sẻ không đúng người nhận, giữ lâu hơn cần thiết hoặc xóa nhầm một snapshot đang có nghĩa vụ lưu**.

| Tình huống | Lỗi phân loại thường gặp | Hậu quả |
| --- | --- | --- |
| Snapshot DB toàn bộ được gắn nhãn theo ứng dụng | Bỏ sót một bảng RESTRICTED | Bản sao dễ được dùng trong QA/analytics không phù hợp. |
| Volume snapshot chứa file ẩn và credentials | Chỉ xét tên folder visible | Secret có thể đi sang DR account hoặc môi trường restore. |
| Snapshot object store có nhiều versions | Chỉ phân loại current version | Noncurrent version chứa thông tin nhạy cảm vẫn tồn tại. |
| Ảnh máy ảo có swap và disk cache | Coi “chỉ là OS backup” | Dữ liệu cá nhân hoặc token phiên nằm trong snapshot. |
| Snapshot bị mã hóa nhưng share sang đối tác | Gán nhãn PUBLIC vì encrypted | Người có decrypt grant có thể đọc plaintext. |
| Label nguồn tăng từ INTERNAL lên RESTRICTED | Không rà soát snapshot đã chụp | Bản sao cũ giữ handling policy quá yếu. |
| Snapshot restore vào QA | Bỏ qua classification trước mở quyền | Người thử nghiệm đọc dữ liệu production thật. |
| Backup giữ vì legal hold | Không có metadata scope/retention | Xóa trái hold hoặc giữ mọi bản vô thời hạn. |
| Replication không truyền label | Bản region B thiếu tag | DLP, IAM và retention rules không được áp đúng. |

**Phân loại snapshot là điều kiện đầu vào cho xử lý, không thay thế xử lý**. Một nhãn RESTRICTED chỉ hữu ích khi được nối với các biện pháp tương ứng như IAM/ABAC, KMS, egress control, restore gate, retention và kiểm kê các bản sao.

## 2. Snapshot khác backup, replica và export như thế nào?

| Tài sản | Bản chất | Điều cần phân loại |
| --- | --- | --- |
| **Database snapshot** | Trạng thái dữ liệu DB tại một thời điểm/transaction boundary theo sản phẩm | Bảng, rows, indexes, logs liên quan, quyền và nguồn. |
| **Volume/block snapshot** | Trạng thái blocks của volume, có thể copy-on-write | Filesystem, dữ liệu còn trong block, swap, secrets, deleted remnants tùy cơ chế. |
| **VM image/snapshot** | Disk state và đôi khi memory/device state | OS config, app state, session tokens, memory dumps nếu có. |
| **Filesystem snapshot** | Point-in-time file tree/metadata | Files, ACLs, hidden files, hardlinks, attributes và alternate streams tùy nền tảng. |
| **Object snapshot/version set** | Tập object versions tại một thời điểm hoặc manifest | Current/noncurrent versions, file content, object metadata, linked documents. |
| **Full backup** | Tập phục hồi đầy đủ theo backup engine | Nội dung nguồn, scope restore và key/access. |
| **Incremental/differential backup** | Tập biến đổi hoặc thay đổi theo base | Dữ liệu cũ mới, base dependencies và chain effective content. |
| **Replica** | Bản được đồng bộ gần thời gian thực hoặc theo lô | Mức dữ liệu tại đích và quyền của vùng nhận. |
| **Logical export** | CSV/SQL/Parquet hoặc serialized dataset | Những row/field thực xuất và copies sau export. |
| **Masked/synthetic fixture** | Bản dữ liệu phục vụ test sau transform | Kết quả đã kiểm chứng, risk linking và chức năng cần giữ. |

Không được đồng nhất **snapshot với backup hoàn chỉnh**: một snapshot volume riêng có thể không đủ để khôi phục nhất quán DB đa volume, trong khi một backup chain có thể gồm nhiều artifact. Tuy vậy, **cả hai đều là tài sản chứa dữ liệu cần classification**.

## 3. Các câu hỏi cốt lõi trước khi gán nhãn

1. **What:** snapshot chụp từ nguồn nào, có dữ liệu gì và có thể đọc/khôi phục được gì?
2. **When:** snapshot phản ánh thời điểm nào? Data labels, schema và quyền nguồn tại thời điểm đó ra sao?
3. **Who:** owner/custodian và subject/tenant scope là ai? Ai có quyền snapshot, export, restore, share?
4. **Why:** mục đích đã duyệt là recovery, DR, forensic, analytics, migration hay test?
5. **Where:** location/account/region/backup vault/media/recipient nào sẽ lưu bản snapshot?
6. **How:** snapshot có encryption, scan coverage, metadata, provenance, restoration capability và key custody ra sao?
7. **How long:** record class/retention trigger/hold của tài sản; bản copy có lifecycle nào?
8. **Changed what:** source classification thay đổi sau lúc chụp hoặc dữ liệu được transform như thế nào?
9. **What evidence:** có đủ manifest để kết luận, hay chỉ là thông tin người dùng tự khai?

Nếu không thể trả lời một câu hỏi quan trọng ở phạm vi ảnh hưởng cao, **không tự hạ mức bảo vệ để thuận tiện triển khai**. Ghi trạng thái chưa đủ bằng chứng và hạn chế những thao tác tăng rủi ro như share, export hoặc restore vào mạng ít được bảo vệ.

## 4. Mối đe dọa đối với snapshot chưa được phân loại đúng

| Threat / failure mode | Ví dụ | Biện pháp gắn classification |
| --- | --- | --- |
| **Mislabeling** | Snapshot full DB bị gắn INTERNAL | Inherit upper bound từ data inventory đáng tin; review mixed classes. |
| **Privilege escalation** | Backup operator tự cấp plaintext read cho QA | Tách backup metadata access khỏi data decrypt/restore. |
| **Shadow copy** | Kỹ sư tải snapshot về laptop | Inventory/copy lineage, kiểm soát egress và endpoint. |
| **Cross-tenant leakage** | Snapshot tenant A được mount trong workspace tenant B | Tenant-scoped resource identity và restore authorization. |
| **Cross-region policy drift** | Label và ACL không được propagate sang DR | Replication-aware policy reconciliation. |
| **Restore resurrection** | Snapshot cũ chứa record đã xóa | Apply deletion/correction/label ledger trước phục vụ. |
| **Version mismatch** | Scan bản v2, chia sẻ bản v3 | Bind classification/scan result với immutable version/content identity. |
| **Secret exposure** | VM snapshot chứa credential cũ còn dùng được | Secret scanning/rotation và access review. |
| **Unknown content** | Encrypted ZIP không quét được | Coverage UNKNOWN và protection floor theo nguồn/risk. |
| **Excessive retention** | Snapshot QA giữ mãi sau project | Purpose-specific retention/disposition với owner. |
| **Invalid deletion** | Xóa base snapshot trong recovery chain | Dependency graph và approval trước disposal. |

Một snapshot vẫn có thể **rò qua tài khoản backup hợp lệ** nếu người nhận được grant restore hoặc KMS quá rộng. Vì vậy classification phải đi vào **effective permissions và đường phục hồi**, không chỉ phần Data Classification của dashboard.

## 5. Nguyên tắc kế thừa nhãn từ nguồn

Với **snapshot toàn phần, không áp phép giảm dữ liệu đã kiểm chứng**, quy tắc khởi đầu thường là **kế thừa mức bảo vệ cao nhất có trong phạm vi**. Cần lưu cả **các nhãn thành phần** để tránh mất thông tin về record classes, mục đích và retention.

### Ví dụ hỗn hợp

| Dataset trong cùng snapshot | Phân loại minh họa | Lý do |
| --- | --- | --- |
| order.status và SKU phổ biến | INTERNAL | Thông tin nghiệp vụ theo scope. |
| customer.contact, deliveryAddress | CONFIDENTIAL | Dữ liệu liên hệ và địa chỉ. |
| identityVerification.document | RESTRICTED | Có thể chứa giấy tờ định danh. |
| system.settings | INTERNAL hoặc cao hơn tùy secrets | Config có thể chứa credentials nên cần scan. |

Nếu snapshot chứa tất cả, **mức bảo vệ snapshot mặc định phải bao phủ RESTRICTED**. Không lấy trung bình mức nhạy cảm theo số dòng; một file nhỏ chứa secret production có thể làm thay đổi policy của toàn snapshot.

### Vì sao dùng khái niệm mức bảo vệ thay vì chỉ một tag?

Các hệ thống có thể dùng **một thang nhãn tổng quát** hoặc **nhiều chiều độc lập**: độ nhạy, nguồn gốc pháp lý, residency, tenant, purpose, export control, data subject category. Ví dụ dữ liệu tài chính nội bộ và hồ sơ định danh có thể cần kiểm soát khác nhau dù cùng một tên mức nhạy cảm. **Không giả định mọi label vocabulary đều có thứ tự tuyến tính**.

### Quy tắc bảo thủ

- **Full snapshot:** kế thừa các ràng buộc bảo vệ của mọi data scope có trong snapshot.
- **Partial snapshot:** chỉ được xét nhãn thấp hơn nếu scope thực tế được chứng minh, không giữ blocks/files ngoài tập được duyệt.
- **Derived/masked copy:** đánh giá lại kết quả biến đổi và rủi ro trong bối cảnh người nhận; không hạ nhãn chỉ vì có bước hashing.
- **UNKNOWN data:** áp handling hạn chế thích hợp cho đến khi có bằng chứng, không tự coi PUBLIC.
- **New highest-sensitivity component:** phải nâng handling snapshot nếu chưa thể phân lập thành phần đó.

## 6. Mô hình nhiều chiều và quan hệ hợp thành nhãn

Giả sử tổ chức quy ước thang mức độ nhạy cảm **PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED**. Đây là **ví dụ nội bộ** cho minh họa, không phải chuẩn chung. Nếu chỉ xét chiều nhạy cảm và các thành phần có nhãn chuẩn, có thể lấy mức cao nhất:

\[
L_{\text{snapshot}} = \max\{L_1,L_2,\ldots,L_n\}
\]

Với nhiều chiều policy, hãy xét **tập nghĩa vụ và ràng buộc hợp thành**:

~~~text
snapshotHandling = {
  confidentialityFloor: RESTRICTED,
  allowedPurposeRefs: [RECOVERY, FORENSIC_REVIEW_IF_APPROVED],
  tenantScopeRefs: [TENANT_A, TENANT_B],
  requiredRegions: [APPROVED_STORAGE_REGIONS],
  exportState: RESTRICTED_BY_DEFAULT,
  retentionPolicyRefs: [SUPPORT_BACKUP_POLICY, REGULATED_RECORD_POLICY],
  legalHoldRefs: [HOLD_SCOPE_17],
  scanCoverage: PARTIAL
}
~~~

Ví dụ này **không cho phép** suy rằng tập mục đích được phép là union vô hạn của mọi field. Một snapshot mixed-purpose có thể cần **intersection/deny-by-default** cho thao tác xuất, hoặc phân vùng để consumer chỉ lấy đúng subset. Retention cũng không thể lấy mốc ngắn nhất hay dài nhất một cách mù quáng khi snapshot chứa hồ sơ có nghĩa vụ khác nhau.

### Cẩn thận với các chiều không so sánh được

Nếu nhãn A yêu cầu giữ trong region X và nhãn B yêu cầu giữ trong region Y mà hai điều kiện không tương thích, **không có một nhãn đơn giản tự giải quyết mâu thuẫn**. Có thể phải tách dữ liệu, thay mục tiêu snapshot, chọn đích khác hoặc không cho tạo/chia sẻ snapshot chung.

## 7. Phạm vi snapshot quyết định kết quả classification

**Phạm vi kỹ thuật** có thể khác tên gọi nghiệp vụ:

| Tên được yêu cầu | Nội dung kỹ thuật thực có thể chứa | Cần xác minh |
| --- | --- | --- |
| “Chỉ bảng orders” | Index, temporary table, audit, transaction log nếu chụp toàn DB | Snapshot logical hay physical? Scope thực tế? |
| “Chỉ home directory” | Hidden files, cache, SSH keys, symlinks | Filesystem semantics và excluded paths. |
| “Chỉ volume hệ điều hành” | Swap, local DB dump, env file, secrets | Disk layout, mount points và image content. |
| “Chỉ 1000 khách test” | Backup chụp toàn database trước khi SQL filter | Transform có thực hiện trước snapshot hay sau? |
| “Chỉ tài liệu hiện tại” | Object versions và abandoned uploads | Phiên bản và manifest nào được bao gồm? |
| “Chỉ dữ liệu tháng 11” | Incremental có block chứa nhiều record/cũ | Backup engine có lọc ở mức record được không? |

Không hạ nhãn dựa trên **SQL SELECT dùng sau khi đã restore** nếu snapshot gốc vẫn chứa toàn bộ các hàng và có thể được người nhận đọc qua đường khác. Dữ liệu chỉ trở thành scope nhỏ hơn khi **bản dẫn xuất được tách biệt, kiểm chứng và không đưa bản gốc kèm theo**.

## 8. Thời điểm chụp và version của phân loại

Một snapshot lưu **nội dung tại mốc lịch sử**, trong khi data classification và policy có thể thay đổi theo thời gian. Cần ghi cả:

- **Snapshot time/consistent point:** lúc dữ liệu được chụp hoặc restore point có hiệu lực.
- **Source schema version:** bảng/field/path nào tồn tại ở mốc đó.
- **Source label vocabulary version:** định nghĩa các nhãn tại thời điểm chụp.
- **Observed label revision:** phân loại nguồn đã biết lúc tạo.
- **Current effective handling:** yêu cầu bảo vệ hiện tại theo dữ liệu thực và những thay đổi đã được phê duyệt.
- **Reassessment triggers:** phát hiện PII/secret mới, nhãn tăng, purpose/recipient/region thay đổi.

### Ví dụ lịch sử nhãn

~~~text
T0: 2026-11-01
  support database snapshot S1 được tạo.
  Field customerMessage đang được ghi nhãn INTERNAL.

T1: 2026-11-10
  Data owner phát hiện customerMessage có thể chứa hồ sơ ID.
  Nhãn field được nâng RESTRICTED; label vocabulary được cập nhật.

T2: 2026-11-12
  Một nhóm yêu cầu restore S1 vào QA.

Quyết định đúng:
  S1 có thể vẫn chứa nội dung thuộc RESTRICTED dù metadata T0 thấp.
  Đánh giá lại S1 và enforce handling hiện hành trước restore.
~~~

**Đóng băng nhãn lịch sử để audit không có nghĩa giữ mãi quyền cũ.** Catalog nên tách **classificationAtCapture** và **currentHandlingDecision** để giải thích vì sao snapshot từng được gắn nhãn gì và hiện phải được xử lý ra sao.

## 9. Classification manifest và bằng chứng nguồn gốc

Một **snapshot classification manifest** giúp ghi quyết định phân loại tách khỏi raw snapshot. Không nên chứa plaintext dữ liệu cá nhân, secrets hoặc full object URLs.

| Nhóm | Metadata nên có |
| --- | --- |
| **Identity** | snapshotRef, artifactRef, immutable version/generation, createdAt. |
| **Source** | sourceSystemRef, sourceDatasetRefs, sourceSchemaRef, sourceRevision. |
| **Capture** | captureType, consistentPointRef, included/excluded scopes, snapshotMethodRef. |
| **Classification** | labelVocabularyRef, labelsAtCapture, currentEffectiveHandlingRef, owner. |
| **Content evidence** | Registry coverage, scan policy/version, parser coverage, unresolved fields. |
| **Context** | PurposeRef, tenantScope, approvedRegion, recipient scope, dataCategories. |
| **Protection** | IAM policyRef, encryptionKeyRef, export/share restrictions, restore role. |
| **Lifecycle** | RetentionPolicyRef, trigger, hold refs, copy lineage và deletion state. |
| **Audit** | PolicyDecisionRef, reviewerRef, approvedAt, evidence references. |

### Chứng cứ đáng tin và chứng cứ yếu

**Mạnh hơn:** dữ liệu nguồn từ trusted registry, snapshot provider API có version, schema inventory đã được xác minh, test scan coverage, chain manifest và policy decision từ authority. **Yếu hơn:** file được đặt tên safe-snapshot, một người tự chọn tag PUBLIC, encrypted=true, scanner báo không có finding nhưng không giải mã được, hoặc một trang wiki có mô tả đã cũ.

**Manifest là bản ghi quản trị**, không phải bằng chứng tuyệt đối về nội dung nếu snapshot có những blocks/file chưa kiểm tra. Phải ghi rõ **độ bao phủ và phần chưa biết**.

## 10. Workflow classification khi tạo snapshot

1. **Xác minh principal/action:** ai được tạo snapshot từ nguồn này, trong tenant/purpose nào?
2. **Resolve nguồn và phạm vi:** data inventory, data map, records, label vocabulary, source revision.
3. **Kiểm tra destination:** account, region, vault, key, class of consumers, allowed recipients.
4. **Tính protection floor:** hợp thành nhãn và obligations; UNKNOWN thì hạn chế quyền.
5. **Tạo snapshot trong vùng private:** không tự public/share ngay sau khi API create trả success.
6. **Ràng buộc artifact identity:** immutable snapshot ID, version/generation, capture point, manifest.
7. **Thực hiện inspection nếu phù hợp:** content scan theo quyền, chỉ trên phiên bản chính xác.
8. **Review exceptions:** mixed classifications, secrets, unsupported files, external sharing, long retention.
9. **Đánh giá policy xuất và restore:** chỉ mở cho role/purpose/recipient sau khi đủ bằng chứng.
10. **Đăng ký lineage/retention:** replicas, incremental chain, test restore, expiry/hold.
11. **Giám sát drift:** nhãn nguồn, ACL/IAM/KMS, schema, region, retention và copy thay đổi.
12. **Disposition cuối vòng đời:** xóa theo eligibility/hold/dependencies và kiểm chứng từng bản.

**Tạo snapshot thành công ≠ classification hoàn tất ≠ được phép restore.** Các trạng thái đó phải được lưu và thực thi độc lập.

## 11. Kiến trúc tham chiếu snapshot classification

~~~mermaid
flowchart TD
    A["Source SoR + data inventory"] --> B["Trusted label/purpose/owner registry"]
    A --> C["Snapshot creation gateway"]
    B --> D["Classification policy decision point"]
    C --> E["Private snapshot artifact + immutable identity"]
    E --> F["Metadata extractor / scoped scanner"]
    F --> G["Coverage + content findings"]
    B --> D
    G --> D
    E --> D
    D --> H{"ALLOW / RESTRICT / REVIEW / BLOCK"}
    H -->|ALLOW| I["Approved vault + scoped IAM/KMS"]
    H -->|RESTRICT| J["Private storage + restricted restore"]
    H -->|REVIEW/BLOCK| K["Quarantine / owner review"]
    I --> L["Copy and lineage registry"]
    J --> L
    K --> L
    L --> M["Retention/hold/dependency controls"]
    L --> N["Restore gate + current deletion/label decisions"]
    M --> O["Approved disposal + per-copy verification"]
    N --> P["Isolated recovery / QA environment"]
~~~

Sơ đồ là **mô hình logic**, không khẳng định một cloud provider hỗ trợ trực tiếp đầy đủ các nút. Có thể dùng backup catalog, cloud IAM/organizations, event bus, scanners, labels registry, workflow approval và policy engine. Quan trọng là **các đường export, copy và restore thực tế phải qua điểm kiểm soát**, không chỉ hiển thị nhãn trên dashboard.

### Những biên tin cậy

- **Nguồn dữ liệu:** SoR và phân loại có thẩm quyền, không dựa cờ label do client gửi.
- **Snapshot creation:** workload quyền hẹp, được phép tạo nhưng không mặc định được đọc plaintext toàn bộ.
- **Inspection:** scanner có quyền đọc/giải mã đúng scope, không xuất payload tới vendor ngoài policy.
- **Distribution:** bản copy/region/vault chỉ nhận khi chính sách nhãn và recipient được thực thi.
- **Restoration:** quyền restore khác quyền download, kiểm tra lại classification/deletion hiện hành.

## 12. Database snapshot: schema, bảng, rows và dữ liệu dẫn xuất

Database snapshot có thể chụp nhiều loại nội dung hơn các bảng được quảng bá:

- **Tables và materialized views:** dữ liệu nguồn và bản dẫn xuất có thể chứa PII/secret.
- **Indexes:** chứa indexed values, keys, text fragments tùy DB/storage.
- **Transactions/WAL/PITR:** có thể ghi lại giá trị trước một cập nhật hoặc xóa.
- **Temporary/internal tables:** có thể giữ dữ liệu được import ở thời điểm snapshot.
- **Audit/history:** dữ liệu đã bị sửa ở bảng chính vẫn còn trong history.
- **Stored procedures/config:** credentials, connection strings hoặc dynamic payloads.
- **Replication slots/logical changes:** sự kiện được lưu để phát cho consumer khác.

### Ví dụ snapshot mixed DB

| Data scope | Classification đầu vào | Có trong physical full snapshot? | Hướng quản trị |
| --- | --- | --- | --- |
| orders | INTERNAL | Có | Mức thấp hơn không quyết định nhãn chung. |
| delivery_address | CONFIDENTIAL | Có | Restricted read, encrypt, restore owner. |
| identity_document | RESTRICTED | Có | Nâng protection floor toàn snapshot. |
| order_audit_log | Có thể CONFIDENTIAL | Có | Xem giá trị trước chỉnh sửa và retention riêng. |
| payment_service_tokens | Secret category có policy riêng | Nếu cùng DB/vault | Xem rotation và key handling, không chỉ PII label. |

### Khi chỉ cần subset cho test

Nếu QA chỉ cần schema và một số case, **ưu tiên synthetic fixture** hoặc **logical extract đã giới hạn rows/fields và static masking được kiểm chứng**. Không tạo full production snapshot rồi trao cho QA với niềm tin rằng họ “chỉ SELECT vài cột”. Bản snapshot chưa giảm dữ liệu vẫn giữ mức bảo vệ của toàn content.

## 13. VM và block snapshot: dữ liệu nằm ngoài bảng nghiệp vụ

VM hoặc volume snapshot có thể chứa **filesystem, swap, crash dumps, temporary files, caches, application secrets và deleted remnants tùy cơ chế**. Không phân loại theo mô tả “system disk” rồi tự cho rằng không có customer data.

### Các dấu hiệu dễ bỏ qua

| Artifact | Ví dụ | Nguy cơ |
| --- | --- | --- |
| **Environment/config** | API key, DB URL, TLS private material | Credential lộ và truy cập hệ thống khác. |
| **Swap/pagefile** | Fragment của nội dung plaintext đang dùng | Dữ liệu không nằm trong file ứng dụng chính. |
| **Crash/core dump** | Memory có access token, email, thông tin cá nhân | Lộ qua debug restore. |
| **Local database/cache** | SQLite, Redis dump, search index | Bản copy dữ liệu SoR không được inventory. |
| **Logs** | Request body, signed URLs, session identifiers | Dữ liệu thừa do observability. |
| **Hidden files** | Dotfiles, private keys, support exports | Bỏ sót nếu chỉ scan folder hiển thị. |
| **Container layers** | Build artifacts, cache trong VM/container host | Dữ liệu từ môi trường trước có thể còn. |

### Giới hạn của content scanning

Block snapshots không nhất thiết có **filesystem mountable** hoặc có thể được scanner đọc đầy đủ khi encrypted/unsupported. Việc không tìm thấy pattern trên block ảnh **không chứng minh dữ liệu vô hại**. Cần ghi rõ parser coverage, quyền giải mã, hệ điều hành/filesystem được hỗ trợ và các vùng không thể kiểm tra. Khi không đủ bằng chứng, giữ protection floor theo nguồn và risk.

### Image cloning và test

Nếu dùng VM snapshot làm bản mẫu cho developer, phải làm sạch hoặc thay **credentials, machine identities, logs, caches, local user data và secrets**, và kiểm chứng bản dẫn xuất. Hủy/rotate credentials có thể cần ngay cả khi snapshot đã được đưa vào vùng private, vì một bản sao có secret vẫn có thể bị truy cập sai về sau.

## 14. Object store, versions và snapshot manifest

Object storage thường có **bucket/container, object key, version/generation, metadata, ACL, lifecycle và replication**. Một “snapshot” có thể là manifest liệt kê các object versions hoặc một bản copy của bucket tại một mốc; ngữ nghĩa cụ thể tùy hệ thống.

| Đối tượng | Cần phân loại theo | Lỗi hay gặp |
| --- | --- | --- |
| **Current object version** | Nội dung phiên bản hiện hành + metadata | Chỉ gắn nhãn bucket, không ghi versionRef. |
| **Noncurrent version** | Nội dung cũ có thể còn khôi phục/truy cập | Giả định DELETE key đã loại mọi version. |
| **Delete marker** | Trạng thái logic và các version còn lại | Coi marker là bằng chứng bytes đã mất. |
| **Multipart/uncommitted object** | Các phần chưa hoàn tất và lifecycle | Temporary fragments còn nhạy cảm. |
| **Object metadata/EXIF** | Tên tệp, tác giả, GPS, tags hoặc custom properties | Scanner chỉ nhìn body text. |
| **OCR/thumbnail/preview** | Nội dung suy ra từ ảnh/PDF | Derived object ít bảo vệ hơn source. |
| **Replication destination** | Actual content, version, ACL, key/region | Copy label không tự đồng bộ. |

### Chú ý đường truy cập

Snapshot private ở source không bảo đảm một **presigned URL, CDN cache hoặc cross-account grant** cũ không còn truy cập được. Classification policy nên áp vào **READ, SHARE, EXPORT, COPY, RESTORE** riêng theo identity và purpose. Nếu phải thu hồi link lập tức, xác minh cơ chế provider; không mặc định một metadata tag có thể hủy ngay bearer URLs đã phát.

## 15. Incremental và differential: nhãn cho artifact so với restore point

**Một incremental artifact có thể chỉ chứa một số blocks đã đổi**, nhưng khả năng khôi phục cả hệ thống tại thời điểm T cần base + các artifact liên quan. Vì vậy phải phân biệt:

- **Artifact classification:** dữ liệu thực nằm trong từng file/segment tại thời điểm chụp.
- **Restore-point classification:** dữ liệu có thể được phục hồi nếu ghép cả chuỗi tới T.
- **Backup-set handling:** quyền và lifecycle áp cho toàn chuỗi/phạm vi snapshot.

### Ví dụ

~~~text
F0 full snapshot:
  orders = INTERNAL
  customerContact = CONFIDENTIAL
  identityDocument = RESTRICTED
  effectiveRestoredLabel = RESTRICTED

I1 incremental:
  only orders.status changed
  contentOfI1 may be INTERNAL
  restorePoint(F0 + I1) remains RESTRICTED

I2 incremental:
  identityDocument record deleted at source
  I2 may store deletion metadata, not full record
  restorePoint at I2 requires actual content/engine verification
  F0 may still hold RESTRICTED content and remains protected
~~~

**Không giảm quyền trên cả backup chain vì incremental mới không chứa thêm PII.** Một bản base vẫn giữ nhãn và nội dung của nó, kể cả khi trạng thái logic của record đã bị xóa trong điểm khôi phục mới. Đối với selective deletion, cần đánh giá chain dependencies và khả năng xóa vật lý riêng; bài toán classification không tự giải quyết nó.

### Snapshot merge/synthetic full

Khi engine merge incremental vào synthetic full, đầu ra có thể khác nội dung từng artifact và phải được **gán manifest mới, kiểm chứng source/labels và cập nhật lineage**. Không sao chép nhãn thấp từ một incremental nhỏ sang synthetic full có khả năng phục hồi toàn DB.

## 16. Scanner, parser và coverage: phát hiện không đồng nghĩa phân loại hoàn chỉnh

Một DLP/content scanner có thể giúp xác định email, tài liệu ID, secrets, cấu trúc dữ liệu hoặc nội dung free text. Nhưng **no findings** không tự chứng minh snapshot chỉ chứa PUBLIC data nếu nội dung chưa được đọc.

| Scan state | Ý nghĩa | Handling đề xuất |
| --- | --- | --- |
| **NOT_STARTED** | Chưa kiểm tra nội dung | Inherit protection floor từ nguồn; hạn chế export. |
| **IN_PROGRESS** | Scanner chưa hoàn tất | Không dùng kết quả tạm để hạ nhãn. |
| **COMPLETE_WITH_FINDINGS** | Phát hiện loại dữ liệu có nghĩa | Review category/labels và policy tương ứng. |
| **COMPLETE_NO_FINDINGS_WITH_COVERAGE** | Detector không thấy finding trong phạm vi đọc được | Còn phải xét nguồn, policy và false negatives. |
| **PARTIAL_COVERAGE** | Một số files/blocks/versions chưa scan | Không tự coi phần chưa biết là không nhạy cảm. |
| **UNSUPPORTED_FORMAT** | Không đọc được định dạng | UNKNOWN/review, giữ protection floor. |
| **DECRYPT_UNAVAILABLE** | Không có quyền/khóa giải mã hợp lệ | Không nới quyền vì không thấy PII. |
| **SCAN_ERROR/TIMEOUT** | Lỗi tạm hoặc giới hạn tài nguyên | Retry có giới hạn, không fail-open. |
| **RESULT_STALE** | Scan result không còn khớp version/policy | Re-evaluate hoặc re-scan. |

### Những giới hạn thực tế

**Nested archives, password-protected files, huge tables, sparse blocks, proprietary databases, compressed pages và encrypted filesystems** có thể khiến inspection không đầy đủ. Nếu công cụ chỉ scan sample, phải ghi **sampling coverage và giới hạn thống kê**; không báo “100% snapshot clean”.

### Scanner cũng là vùng xử lý nhạy cảm

Scanner có thể **mount snapshot hoặc giải mã dữ liệu production**. Cần quyền đọc/giải mã vừa đủ, môi trường cô lập, giới hạn network egress, retention của temp files, metadata-only logs, xóa workspace sau scan và bảo vệ reviewer. Không gửi raw snapshot tới model AI/vendor chưa được duyệt chỉ để gán nhãn tự động.

## 17. Free text, PDF, ảnh, OCR và secret trong snapshot

Snapshot của storage hoặc application database có thể chứa nhiều nội dung phi cấu trúc. Mức nhạy cảm không thể xác định chỉ bằng **extension PDF/JPEG**.

### Ma trận kiểm tra

| Loại | Thành phần cần xét | Cách xử lý |
| --- | --- | --- |
| **PDF** | Text layer, attachments, annotations, form fields, hidden content | Trích xuất theo parser được duyệt, review coverage; không chỉ render trang. |
| **Ảnh** | Pixel, EXIF GPS, thumbnails, metadata | OCR/metadata scan và review theo risk. |
| **Free text** | Support notes, tickets, comments đa ngôn ngữ | Scanner + classification context, không dựa một regex. |
| **ZIP/tar** | Nested files, archive bombs, encrypted members | Giới hạn tài nguyên và UNKNOWN cho phần không đọc được. |
| **Audio/video** | Giọng nói, hình ảnh người, caption/transcript | Parser chuyên biệt hoặc giữ bảo vệ cao khi chưa kiểm tra. |
| **Keys/secrets** | Tokens, private keys, password files | Secret handling và incident rotation; mã hóa snapshot không thay secret hygiene. |
| **Dữ liệu mô hình** | Embeddings, vector indices, feature metadata | Có thể liên kết cá nhân hoặc chứa thông tin suy diễn; review purpose. |

### Vấn đề double protection

Ví dụ ảnh giấy tờ nằm trong object storage và OCR text được lưu vào database. Snapshot object và snapshot database **cùng chứa dữ liệu có thể liên kết**, dù mỗi bản có cấu trúc khác. Cần gắn **lineage** để classification/label upgrade, correction, restriction hoặc deletion request được đánh giá với cả hai, không chỉ file gốc.

## 18. Snapshot sau masking, redaction, tokenization hoặc aggregation

**Derived snapshot** được tạo bằng phép biến đổi có thể có mức bảo vệ khác snapshot nguồn, nhưng **không hạ nhãn chỉ vì một bước xử lý xuất hiện trong pipeline**. Cần chứng minh dữ liệu đầu ra, người nhận, rủi ro tái nhận diện và mối liên hệ với key/mapping gốc.

| Phép biến đổi | Điều có thể giảm | Điều chưa tự giải quyết |
| --- | --- | --- |
| **Drop field/row** | Bỏ thuộc tính và đối tượng ngoài purpose | Có thể còn trong staging, raw snapshot, indexes và logs. |
| **Masking tĩnh** | Thay email/phone/name bằng synthetic values | Quasi-identifiers và free text có thể vẫn nhận diện được. |
| **Redaction** | Xóa nội dung nhạy cảm trong một bản tài liệu | Hidden text/metadata/attachments có thể còn nếu redaction không đúng. |
| **Tokenization** | Giảm lộ plaintext cho consumer | Token vault, mapping và cross-domain linking vẫn nhạy cảm. |
| **Hashing identifier** | Thay chuỗi gốc | Giá trị ít entropy dễ đoán; cùng hash cho phép link chéo. |
| **Aggregation** | Giảm dữ liệu row-level theo purpose | Nhóm nhỏ, differencing và multiple releases vẫn có thể suy luận. |
| **Synthetic generation** | Tạo bộ test không cần đưa raw records | Phải kiểm tra memorization, key/seed, quá giống cá nhân thật và provenance. |

### Yêu cầu để đánh giá lại nhãn

1. Có **transform manifest** nêu input snapshotRef và output artifactRef/identity.
2. Chỉ sử dụng **field/row scope được duyệt**; không giữ raw staging trong bản phát hành.
3. Kiểm chứng **structured và unstructured content** theo khả năng, ghi UNKNOWN rõ.
4. Đánh giá **uniqueness, linkability, inference, recipient auxiliary data** và mục đích.
5. Xác minh **schema/FK/utility** nếu bản dẫn xuất dùng cho test, tránh quay lại raw vì thiếu dữ liệu.
6. Bảo vệ **mapping/token vault, salt/key, secret** và không chuyển sang đích ngoài scope.
7. Gắn **classificationDecisionRef mới** cho output, giữ lineage đến source.
8. Cập nhật IAM/retention/exposure rules tương ứng; không tự đổi nhãn source.

### Hai bản khác nhau, hai quyết định khác nhau

Raw snapshot S1 giữ RESTRICTED; bản synthetic fixture S2 được tạo trong vùng tin cậy và đã được review cho QA có thể có **handling riêng** theo dữ liệu S2 và người nhận. **S1 không được tự hạ nhãn** và đường tạo S2 cũng không được cấp cho QA quyền restore S1.

## 19. Multi-tenant snapshots và isolation

Một snapshot có thể chứa **một tenant, nhiều tenants hoặc dữ liệu shared infrastructure**. Mức nhạy cảm tổng thể không tự phản ánh **quyền của từng tenant**.

### Các kiểu snapshot

| Kiểu | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Single-tenant** | DB riêng cho tenant A | Có thể share nhầm snapshot A sang account B. |
| **Multi-tenant shared DB** | Một DB với tenantId từng row | Một snapshot chứa nhiều tenants dù requester chỉ quản lý A. |
| **Shared services** | Logs, notification queue, auth cache | Snapshot có identifiers và secrets của nhiều tenants. |
| **Cross-tenant analytics** | Aggregate/export đa tenant | Recipient không có quyền xem chi tiết từng tenant. |

**Một nhãn RESTRICTED không thay thế tenant binding.** Principal thuộc tenant A không tự được phép đọc snapshot RESTRICTED chứa dữ liệu tenant B chỉ vì người đó có clearance tương đương.

### Kiểm soát

- **Trusted tenantScopeRef** phải đến từ source inventory và authoritative resource relationships, không từ input tự khai.
- Khi snapshot chứa nhiều tenants, **không cấp nguyên bản cho một tenant** nếu không có điều kiện xử lý rõ.
- Nếu cần self-service backup/restore cho tenant, ưu tiên **tenant-scoped logical export hoặc isolated backup** được kiểm chứng.
- Mỗi restored environment phải có **network/IAM/secret isolation**, giới hạn egress và current tenant ownership check.
- Cần kiểm tra **bảng shared, logs, cache, metrics và session state** thay vì chỉ lọc cột tenantId.
- Cross-tenant reclassification/correction/deletion phải được nối qua lineage; **không cho một tenant xóa bản phục hồi đang chứa bản ghi của nhiều tenants** mà không xét nghĩa vụ khác.

### Ví dụ sai phạm vi

Admin của tenant A yêu cầu snapshot “tài khoản của tôi”, nhưng một backup engine chụp **toàn bộ shared database**. Nếu xuất bản full snapshot theo yêu cầu đó, system có thể cấp dữ liệu B/C. Cần kiểm tra **scope của engine thật**, không chỉ API request name.

## 20. Cross-region, cross-account và third-party snapshots

Khi snapshot được chia sẻ hoặc copy, classification cần được **giữ vững hoặc đánh giá lại** theo trust boundary mới; copy destination phải đáp ứng policy source.

| Đường di chuyển | Rủi ro | Điều kiện cần |
| --- | --- | --- |
| **Cùng account, khác vault** | Vault có IAM và retention yếu hơn | Verify vault/access/key/owner và label inheritance. |
| **Cross-account** | KMS grant và external principal quá rộng | Recipient identity, resource/action, key scope, owner approval. |
| **Cross-region** | Residency, backup retention, access khác | Vùng được duyệt, replication metadata và lifecycle. |
| **Vendor-managed backup** | Không có quyền kiểm tra trực tiếp mọi object | Contract scope, attestation, copy inventory, disposal path. |
| **DR rehearsal environment** | Raw dataset mở cho nhiều tester | Isolated restore và data minimization/masking. |
| **Offline media** | Khó cập nhật nhãn sau khi gửi đi | Media catalog, custody, label/evidence và review khi restore. |
| **External forensic support** | Vendor cần truy cập một phần bằng chứng | Case/purpose-limited access, restricted extracts, retention. |

### Nhãn nguồn không phải quyền cho destination

Một bản snapshot được tạo để **DISASTER_RECOVERY** không tự được phép dùng cho **PRODUCT_ANALYTICS** khi copy sang data lake. Hai mục đích có thể có tập người nhận và thời hạn khác nhau; việc source snapshot có label INTERNAL hay CONFIDENTIAL không tự tạo quyền reuse.

### Replication lag và nhãn mới

Nếu source được nâng RESTRICTED sau khi copy sang DR, cần kiểm tra **label revision tại destination** và effective IAM. Đừng mặc định asynchronous replication của bytes đồng thời truyền mọi security metadata, legal hold hoặc policy engine outcome. Có thể cần **out-of-band control-plane reconciliation**.

### Không tự tuyên bố đã thu hồi bản gửi đi

Nếu vendor đã tải snapshot, thay đổi tag hoặc revoke link ở source **không xóa được bản vendor giữ**. Copy lineage nên ghi recipient, location theo mức cho phép, transferRef, expected deletion/disposition và evidence của bên nhận.

## 21. IAM, KMS và quyền truy cập dựa trên classification

Mã hóa snapshot khi lưu bảo vệ một số rủi ro, nhưng **người có quyền restore/decrypt vẫn có thể thấy dữ liệu**. Cần tách quyền **CREATE, LIST, COPY, SHARE, RESTORE, DECRYPT, EXPORT và DELETE**.

### Ma trận vai trò

| Vai trò | Quyền cần thiết minh họa | Không tự được cấp |
| --- | --- | --- |
| **Source data owner** | Duyệt phạm vi, category, purpose, classification | Truy cập plaintext mọi snapshot trong tổ chức. |
| **Backup creator workload** | Create snapshot đúng source/vault | Share public/cross-account hoặc cấp KMS rộng. |
| **Classification scanner** | Read/decrypt tạm theo approved scope, ghi findings an toàn | Export raw và giữ lâu scan samples. |
| **Backup operator** | Theo dõi job, lịch và recovery status | Download/decrypt toàn dữ liệu chỉ vì vận hành. |
| **Recovery engineer** | Restore đúng plan vào isolated environment | Mở traffic hoặc bỏ qua current deletion/ACL decisions. |
| **QA engineer** | Bản synthetic/masked được phê duyệt cho test | Raw snapshot và secret vault. |
| **Security auditor** | Metadata manifest, policy/evidence, access decision | Nội dung backup hoặc key material. |
| **Vendor** | Bản scope nhỏ theo contract/recipient | Toàn snapshot hoặc quyền chia sẻ tiếp vô hạn. |
| **Deletion executor** | Dispose đúng artifact/version khi đủ eligibility | Bypass hold, xóa shared KMS key hoặc phá restore chain. |

### Quyền tạo không phải quyền chia sẻ

Ví dụ service A được cấp CREATE_SNAPSHOT cho operational recovery. Không suy service A có COPY_TO_EXTERNAL_ACCOUNT. Với dữ liệu RESTRICTED, có thể cần **approval riêng, destination allowlist, key grant giới hạn và audit** nếu xuất qua boundary.

### Key scope và khả năng đọc

**EncryptionKeyRef** là một phần của manifest nhưng **không tự quyết định classification**. Key shared giữa nhiều backups tạo blast radius; DEK/KEK/rotation/key backup và KMS grants cần được quản lý riêng. Không hủy shared key chỉ để giảm nhãn một snapshot hoặc xử lý một record, vì có thể làm mất khả năng khôi phục những bản còn nghĩa vụ.

### Kiểm tra effective access

Tag/label và IAM policy mong muốn có thể khác **quyền hiệu lực thực** do inherited roles, bucket policies, object ACL, KMS grants, break-glass accounts hoặc public URLs. Kiểm thử phải thực hiện dưới các identities đại diện, không chỉ đọc file YAML.

## 22. Snapshot restore: bảo vệ nhãn và mục đích tại điểm khôi phục

Một snapshot được phân loại đúng lúc lưu vẫn có thể bị lộ **khi restore vào một hệ thống có đường đọc rộng**. Restore là một hoạt động xử lý dữ liệu mới, cần authorization, purpose, classification và retention.

### Quy trình gợi ý

~~~mermaid
flowchart TD
    A["Restore request with identity/purpose"] --> B["Resolve snapshot manifest and current policy"]
    B --> C{"Tenant, recipient, region & purpose allowed?"}
    C -->|No| D["Deny / owner review"]
    C -->|Yes| E["Restore to isolated private environment"]
    E --> F["Verify snapshot identity & integrity"]
    F --> G["Reapply deletion/correction/hold ledger"]
    G --> H["Reapply current label, IAM and secrets"]
    H --> I["Rebuild/restrict caches, indexes and derived copies"]
    I --> J{"Policy and access validation pass?"}
    J -->|No| K["Keep isolated; remediate"]
    J -->|Yes| L["Scoped promotion or masked extract"]
    L --> M["Register new copy lineage, owner & retention"]
~~~

### Những điều phải kiểm tra sau restore

- **Snapshot time khác hiện tại:** người dùng đã xóa hoặc correction dữ liệu sau snapshot?
- **Nguồn phân loại thay đổi:** field đã nâng nhãn/label revision kể từ lúc chụp?
- **Credentials/keys cũ:** có secrets/token được revoke nhưng xuất hiện trong image?
- **Tenant/account state:** user bị vô hiệu hóa hoặc assignment bị thay đổi?
- **Index/cache/queue:** bản dẫn xuất cũ có được phục vụ lại?
- **Recipient/purpose:** production recovery khác test/analytics; có quyền tương ứng?
- **Network egress:** restored system có gửi email/SMS/webhook tới người thật hay không?
- **New copies:** backup restore, dump tạm, log và test fixtures có owner/TTL?

**Restore PASS về checksum không phải privacy PASS.** Không được mở web/API/service cho người dùng trước khi các quyết định dữ liệu hiện hành được áp hoặc có giải pháp bảo vệ tương đương đã được phê duyệt.

## 23. Reclassification khi schema, nội dung hoặc label thay đổi

Classification snapshot là **quá trình có vòng đời**, không phải một tag gán một lần lúc tạo rồi không đổi.

| Trigger | Ví dụ | Hành động |
| --- | --- | --- |
| **Source label upgrade** | Free text trước đây INTERNAL, nay phát hiện giấy tờ RESTRICTED | Tìm snapshots chứa field/period, nâng handling/review. |
| **Schema drift** | Bảng thêm recipientIdentityNumber | Cập nhật inventory, nhãn và scan policies cho snapshots mới. |
| **Detection discovery** | Scanner mới tìm secret trong VM dump cũ | Đánh giá lại snapshots hiện có, nguy cơ credential, remediation. |
| **New consumer** | QA xin restore production snapshot | Review purpose/least data/recipient, không dùng nhãn cũ để approve. |
| **New region/vendor** | DR copy sang account khác | Residency, trust boundary, key custody, retention và permissions. |
| **Transformation policy change** | Static masking bỏ sót field | Quarantine derived copies, đánh giá lại output label. |
| **Deletion/correction event** | Record được xóa ở source | Đánh giá restore safety và disposition/hold, không tự hạ nhãn. |
| **Key rotation/incident** | Khóa giải mã lộ hoặc bị revoke | Đánh giá access exposure và recovery, không coi rotation là classification. |
| **Legal hold/retention change** | Hold mới trên subset thuộc snapshot | Review lifecycle, không tự suy dùng nhãn cao làm lý do giữ mãi. |

### Tìm các snapshot có thể chịu ảnh hưởng

Muốn trả lời “snapshot nào chứa field đã đổi nhãn?”, cần **data map/lineage giữa source dataset, includedScope, snapshotId và copies**. Nếu chỉ biết snapshotRef theo bucket nhưng không biết source schema hoặc thời gian, phải ghi gap và tiến hành discovery phù hợp.

### Không hạ nhãn do source hiện tại đã sạch

Ví dụ SoR đã xóa identityDocument, nhưng snapshot từ tháng trước còn nội dung. **Current source label** có thể giảm trong một vài scope, nhưng **historical snapshot vẫn phản ánh dữ liệu cũ**. Phải dựa snapshot content/manifest và ràng buộc thực tế, không đơn giản đồng bộ mọi bản lịch sử về nhãn hiện tại thấp hơn.

## 24. Retention, legal hold và deletion cho snapshot

Nhãn nhạy cảm giúp chọn **mức bảo vệ**, nhưng **retention trigger và eligibility** đến từ purpose, record class, backup/recovery policy, nghĩa vụ và sự kiện nghiệp vụ có thẩm quyền. Không mặc định “RESTRICTED = giữ lâu” hoặc “INTERNAL = xóa ngay”.

| Loại snapshot/copy | Quyết định vòng đời cần xét |
| --- | --- |
| **Production recovery snapshot** | Backup retention, recovery objectives, restore chain và owner. |
| **Forensic snapshot** | Incident purpose, scoped hold, approval và review schedule. |
| **QA restore copy** | Test cycle, synthetic/masking review, TTL, CI artifacts và cleanup. |
| **Migration snapshot** | Mốc migration/rollback được duyệt, không giữ sau khi hết nhu cầu. |
| **DR region copy** | Phụ thuộc source snapshot, residency, lifecycle đồng bộ và failover. |
| **Vendor export** | Recipient contract, onward sharing, disposal evidence, location. |
| **Archived snapshot** | Recordkeeping/lifecycle riêng nếu archive không chỉ là backup. |
| **Noncurrent object versions** | Version-aware access, retention/hold và delete semantics. |

### Legal hold không tự đồng nhất với label

Một snapshot RESTRICTED có thể **không thuộc hold**, trong khi snapshot INTERNAL có thể chứa một record đang thuộc valid hold. Decision phải theo **scope, authority và rule**, không theo một giá trị label duy nhất.

### Xóa snapshot không đồng nghĩa xóa record ở mọi nơi

Khi snapshot có dữ liệu đã đủ điều kiện xóa, cần phân biệt **xóa snapshot set**, **xóa chọn lọc record** (không phải mọi engine hỗ trợ), **hạn chế sử dụng bản lưu cũ**, **expiry theo retention** và **áp lại deletion ledger khi restore**. Xóa primary snapshot chưa đủ nếu replica, noncurrent version, vendor copy hoặc QA clone vẫn tồn tại.

### Không phá recovery chain

Với full + incremental/PITR, xóa base có thể phá restore points còn cần thiết. Trước disposition phải xét dependency graph, hold, legal conditions và verify remaining recovery objectives, không chỉ so createdAt với số ngày TTL.

## 25. Ví dụ policy-as-data cho Snapshot classification

YAML bên dưới là **mô hình logic để review và triển khai**, không phải cú pháp đã được cloud provider hỗ trợ sẵn. Cần ánh xạ vào IAM, backup platform, label registry, policy engine, scanner và lifecycle APIs thật.

~~~yaml
snapshotClassificationPolicy:
  policyId: SNAPSHOT_CLASSIFICATION_BASELINE
  version: "3.0"
  approvalState: APPROVED
  ownerRole: data_protection_governance
  backupOwnerRole: recovery_platform_team
  labelVocabularyRef: DATA_LABELS@2.0

  trustedSources:
    inventoryRef: AUTHORITATIVE_DATA_INVENTORY
    sourceClassificationRef: TRUSTED_FIELD_LABEL_REGISTRY
    purposeRegistryRef: APPROVED_PROCESSING_PURPOSES
    tenantScopeRef: AUTHENTICATED_SOURCE_RESOURCE
    clientProvidedClassificationTrusted: false

  creation:
    requireSourceScopeManifest: true
    requireSnapshotTypeAndVersion: true
    createPrivateByDefault: true
    requireSnapshotOwner: true
    recordCapturedLabelRevision: true
    recordSourceSchemaRevision: true
    prohibitUnapprovedExternalCopy: true

  classification:
    confidentialityFloorRule: HIGHEST_INCLUDED_SENSITIVITY
    combineNonConfidentialityConstraints: true
    missingLabelAction: RESTRICT_AND_REVIEW
    mixedTenantDefault: DENY_TENANT_SCOPED_RAW_EXPORT
    requireEffectiveHandlingDecision: true
    preserveHistoricalAtCaptureLabels: true
    scannerCoverageRequiredForDowngrade: true
    prohibitDowngradeFromEncryptionAlone: true

  handling:
    highSensitivityLabels: [CONFIDENTIAL, RESTRICTED]
    requireApprovedVault: true
    requireScopedKmsPermissions: true
    prohibitPublicOrAnonymousRead: true
    separateCreateReadShareCopyRestoreDeleteActions: true
    protectManifestAndAuditMetadata: true
    denyUnverifiedRestoreToQa: true

  derivedSnapshots:
    requireTransformManifest: true
    requireSourceToDerivedLineage: true
    requireSensitiveContentReview: true
    requireReidentificationRiskReview: true
    requireRecipientPurposeSpecificApproval: true
    doNotAutoDowngradeMaskedOrTokenized: true

  replication:
    requireCopyRegistry: true
    requireApprovedAccountsAndRegions: true
    verifyEffectiveIamAndKeyAtDestination: true
    verifyLabelAndRetentionPropagation: true
    reclassifyOnNewRecipientOrPurpose: true

  restore:
    requirePrivateIsolatedRestore: true
    requireLatestApprovedHandlingDecision: true
    requireDeletionAndCorrectionReconciliation: true
    requireCurrentSecretsAndAccessReview: true
    preventServiceBeforeSecurityVerification: true
    registerNewRestoredCopy: true

  lifecycle:
    retentionRegistryRef: APPROVED_SNAPSHOT_RETENTION
    holdRegistryRef: APPROVED_SCOPED_HOLDS
    requireBackupDependencyCheckBeforeDelete: true
    requirePerCopyVersionAwareDisposalEvidence: true
    prohibitInfiniteRetentionByLabelAlone: true

  reviewTriggers:
    - source_label_or_schema_change
    - detection_of_previous_unknown_sensitive_content
    - scan_coverage_decrease
    - new_snapshot_type_or_version_semantics
    - recipient_tenant_region_or_kms_change
    - new_masking_transformation
    - restore_into_new_environment
    - deletion_correction_hold_or_retention_change
~~~

**Không dùng YAML để tuyên bố đã bảo vệ thành công** nếu không có enforcement. Quy tắc mới chỉ có giá trị thực tế khi các API create/copy/share/restore/export/delete, quyền KMS và các đường bypass được kiểm chứng.

## 26. Ví dụ JSON: manifest snapshot có classification và scan coverage

Manifest sau minh họa **một snapshot database hỗn hợp**. Nội dung không chứa raw hồ sơ hoặc vật liệu khóa; các giá trị chỉ là ví dụ để người học thiết kế metadata.

~~~json
{
  "snapshotRef": "snap-opaque-240",
  "snapshotArtifactVersionRef": "ver-opaque-18",
  "snapshotType": "DATABASE_FULL",
  "sourceSystemRef": "commerce-platform-db",
  "sourceManifestRef": "src-manifest-41",
  "sourceSchemaVersion": "18",
  "consistentPointRef": "db-lsn-opaque-81",
  "capturedAt": "2026-11-30T09:30:00Z",
  "ownerRef": "commerce-data-owner",
  "purposeRef": "DISASTER_RECOVERY",
  "tenantScopeRef": "MULTI_TENANT_APPROVED_RECOVERY",
  "includedScopes": [
    "orders",
    "delivery_address",
    "identity_document",
    "support_history"
  ],
  "labelVocabularyRef": "DATA_LABELS@2.0",
  "classificationAtCapture": {
    "observedSourceLabelRevision": 84,
    "confidentialityFloor": "RESTRICTED",
    "sourceRecordClassRefs": [
      "ORDER_RECORD",
      "CONTACT_LOCATION",
      "IDENTITY_DOCUMENT"
    ]
  },
  "currentHandlingDecision": {
    "decisionRef": "snapshot-handling-146",
    "decisionState": "RESTRICTED_PENDING_COVERAGE_REVIEW",
    "effectivePolicyRef": "SNAPSHOT_CLASSIFICATION_BASELINE@3.0",
    "prohibitExternalSharing": true,
    "prohibitGeneralQaRestore": true
  },
  "inspection": {
    "scanPolicyRef": "SNAPSHOT_CONTENT_SCAN@4",
    "scanState": "PARTIAL_COVERAGE",
    "unsupportedComponentCount": 2,
    "unresolvedCategoryCount": 1,
    "inspectionEvidenceRef": "scan-evidence-54"
  },
  "protection": {
    "storageRef": "primary-private-backup-vault",
    "encryptionKeyRef": "recovery-key-opaque-ref",
    "iamPolicyRef": "SCOPED_RECOVERY_ACCESS",
    "externalCopyPolicyRef": "DENY_BY_DEFAULT"
  },
  "lifecycle": {
    "retentionPolicyRef": "RECOVERY_SNAPSHOT_RETENTION",
    "retentionTriggerRef": "SNAPSHOT_CREATION_EVENT",
    "holdScopeRefs": [],
    "copyLineageRef": "backup-copies-240",
    "restoreDependenciesRef": "backup-chain-240",
    "dispositionState": "ACTIVE"
  }
}
~~~

### Đọc đúng ý nghĩa của manifest

- **RESTRICTED** là mức bảo vệ minh họa do nội dung có phạm vi RESTRICTED, không phải khẳng định mọi trường đều thuộc mức đó.
- **PARTIAL_COVERAGE** không được chuyển thành CLEAN chỉ vì scanner không thấy thêm finding.
- **DecisionState** nêu trạng thái hiện hành, có thể thay đổi khi source label được cập nhật.
- **ScopeRefs** không phải quyền tự động: danh tính gọi restore/copy vẫn phải được xác thực và đối chiếu action.
- **RetentionPolicyRef** không tự chứng minh đã được phép xóa tại ngày hiện tại.
- **EncryptionKeyRef** là reference, không chứa key material hoặc plaintext credentials.

### Manifest phải gắn với đúng artifact

Một số môi trường hỗ trợ mutable snapshots, re-tags hoặc object versions theo semantics khác nhau. Không chỉ dùng snapshot filename; hãy ràng buộc manifest với **immutable snapshot ID, artifact version/generation và content identity/backup catalog reference phù hợp**. Khi nội dung/nguồn đã thay đổi, không dùng kết quả scan/approval của version trước để công bố bản mới.

## 27. SQL: xây catalog để đối soát nhãn và bản sao

Ví dụ PostgreSQL dưới đây là **mô hình catalog metadata**, không đọc hay thay đổi raw snapshot. Khóa chính và constraints chỉ minh họa; production cần quyền, consistency và references đến registry có thẩm quyền.

~~~sql
CREATE TABLE snapshot_catalog (
    snapshot_ref              text PRIMARY KEY,
    artifact_version_ref      text NOT NULL,
    source_system_ref         text NOT NULL,
    source_manifest_ref       text NOT NULL,
    snapshot_type             text NOT NULL,
    captured_at               timestamptz NOT NULL,
    source_schema_version     text NOT NULL,
    label_vocabulary_ref      text NOT NULL,
    observed_label_revision   bigint NOT NULL,
    confidentiality_floor     text NOT NULL,
    current_handling_state    text NOT NULL,
    handling_policy_ref       text NOT NULL,
    scan_state                text NOT NULL,
    scan_policy_ref           text,
    purpose_ref               text NOT NULL,
    tenant_scope_ref          text NOT NULL,
    owner_ref                 text NOT NULL,
    retention_policy_ref      text NOT NULL,
    copy_lineage_ref          text NOT NULL,
    updated_at                timestamptz NOT NULL
);

CREATE TABLE snapshot_included_scope (
    snapshot_ref              text NOT NULL
        REFERENCES snapshot_catalog(snapshot_ref),
    source_dataset_ref        text NOT NULL,
    record_class_ref          text NOT NULL,
    label_at_capture          text NOT NULL,
    label_source_revision     bigint NOT NULL,
    PRIMARY KEY (snapshot_ref, source_dataset_ref, record_class_ref)
);

CREATE TABLE snapshot_physical_copy (
    snapshot_copy_ref         text PRIMARY KEY,
    snapshot_ref              text NOT NULL
        REFERENCES snapshot_catalog(snapshot_ref),
    artifact_version_ref      text NOT NULL,
    storage_ref               text NOT NULL,
    region_ref                text NOT NULL,
    account_ref               text NOT NULL,
    key_ref                   text,
    effective_access_state    text NOT NULL,
    effective_label_ref       text NOT NULL,
    retention_policy_ref      text NOT NULL,
    verified_at               timestamptz,
    copy_state                text NOT NULL
);

CREATE TABLE snapshot_classification_decision (
    decision_ref              text PRIMARY KEY,
    snapshot_ref              text NOT NULL
        REFERENCES snapshot_catalog(snapshot_ref),
    policy_ref                text NOT NULL,
    source_revision_checked   bigint NOT NULL,
    decision_state            text NOT NULL,
    review_reason_code        text,
    reviewer_ref              text,
    evidence_ref              text,
    decided_at                timestamptz NOT NULL
);
~~~

### Kiểm kê không thay thế nguồn sự thật

Bảng catalog không tự chứng minh snapshot thực có những files nào hoặc region B không còn object cũ. Cần **đối soát định kỳ với backup provider/cloud APIs**, source schema/label registry và copy lineage. Dòng trong catalog có timestamp cũ phải được xem là có thể stale, không dùng trực tiếp để mở quyền public.

### Phân loại nhiều record classes

Một snapshot có thể chứa nhiều record classes với retention khác nhau; bảng snapshot_included_scope giữ chi tiết để audit nhưng **không tự quyết định bằng cách lấy một ngày thấp nhất/cao nhất**. Cần eligibility engine xét source scope, hold và mục đích với khả năng xử lý của backup engine.

## 28. Truy vấn phát hiện classification drift và copies thiếu bảo vệ

Các câu SQL chỉ tạo **danh sách cần điều tra**, không tự đổi nhãn hoặc quyền. Các giá trị ordinal bên dưới theo ví dụ PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED; production phải lấy mapping từ trusted vocabulary có version.

~~~sql
-- Snapshot chứa scope nhạy cảm nhưng handling thấp hoặc chưa review.
SELECT DISTINCT s.snapshot_ref,
       s.confidentiality_floor,
       s.current_handling_state,
       i.source_dataset_ref,
       i.label_at_capture
FROM snapshot_catalog AS s
JOIN snapshot_included_scope AS i
  ON i.snapshot_ref = s.snapshot_ref
WHERE i.label_at_capture = 'RESTRICTED'
  AND s.confidentiality_floor <> 'RESTRICTED';

-- Snapshot đã tạo nhưng scanner chưa cung cấp coverage đủ cho downgrade.
SELECT snapshot_ref, scan_state, current_handling_state
FROM snapshot_catalog
WHERE scan_state IN (
    'NOT_STARTED',
    'PARTIAL_COVERAGE',
    'UNSUPPORTED_FORMAT',
    'DECRYPT_UNAVAILABLE',
    'SCAN_ERROR'
);

-- Bản copy của RESTRICTED snapshot đang có exposure không phù hợp.
SELECT s.snapshot_ref, c.snapshot_copy_ref,
       c.storage_ref, c.region_ref, c.effective_access_state
FROM snapshot_catalog AS s
JOIN snapshot_physical_copy AS c
  ON c.snapshot_ref = s.snapshot_ref
WHERE s.confidentiality_floor = 'RESTRICTED'
  AND c.effective_access_state = 'PUBLIC_OR_ANONYMOUS';

-- Một số bản copy có label khác nhau (cần đánh giá sự khác biệt).
SELECT snapshot_ref, count(DISTINCT effective_label_ref) AS distinct_labels
FROM snapshot_physical_copy
GROUP BY snapshot_ref
HAVING count(DISTINCT effective_label_ref) > 1;

-- Catalog thiếu thời điểm kiểm chứng hiệu lực gần đây.
SELECT snapshot_copy_ref, snapshot_ref, storage_ref, verified_at
FROM snapshot_physical_copy
WHERE verified_at IS NULL
   OR verified_at < now() - interval '30 days';
~~~

**Ngưỡng 30 ngày chỉ để minh họa một truy vấn**, không phải tiêu chuẩn kiểm tra bắt buộc. Một snapshot chứa dữ liệu rủi ro cao hoặc đang có sự cố chia sẻ có thể cần kiểm tra sớm hơn. Ngoài ra **label copy khác nhau có thể có lý do hợp lệ** với bản dẫn xuất đã biến đổi: phải đối chiếu artifact identity và transform manifest, không tự kết luận vi phạm chỉ từ COUNT DISTINCT.

### Khi source label đã tăng sau capture

Muốn phát hiện thay đổi nhãn, nên join với **trusted source classification registry** có thời điểm/version phù hợp, thay vì chỉ so sánh các giá trị trong snapshot catalog. Nếu registry không có lịch sử nhãn theo data scope hoặc snapshot thiếu includedScope, phải ghi gap trong lineage và review thủ công.

## 29. Mã giả: quyết định classification khi tạo snapshot

~~~text
function classifyNewSnapshot(request, principal):
    actor = trustedIdentity.authenticate(principal)
    source = trustedSourceRegistry.resolve(request.sourceRef)

    assertAuthorized(
        actor,
        action = "CREATE_SNAPSHOT",
        source = source,
        purpose = trustedPurposeRegistry.verify(request.purposeRef)
    )

    inventory = trustedInventory.resolveSourceAndIncludedScopes(
        source, request.captureMode, request.requestedScope
    )
    if inventory.incomplete:
        return DENY_OR_PRIVATE_REVIEW("SOURCE_SCOPE_UNKNOWN")

    labels = trustedLabels.resolveEffectiveLabels(
        inventory.includedDatasets,
        inventory.schemaRevision
    )
    if labels.unknownOrUnresolvable:
        protection = trustedPolicy.conservativeProtectionFloor(source)
        labelDecision = "REVIEW_REQUIRED"
    else:
        protection = trustedPolicy.combineSensitiveLabelsAndObligations(labels)
        labelDecision = "PROVISIONAL"

    destination = trustedDestinationRegistry.verify(
        request.storageRef, request.regionRef, request.accountRef
    )
    if not trustedPolicy.canStore(protection, destination, request.purposeRef):
        return DENY("DESTINATION_POLICY_VIOLATION")

    snapshot = trustedSnapshotEngine.createPrivate(
        source = source,
        captureMode = request.captureMode,
        artifactVersionBinding = true
    )
    manifest = trustedManifest.buildFromActualSnapshotAndSource(
        snapshot, inventory, labels, protection,
        purpose = request.purposeRef,
        owner = source.ownerRef
    )

    if requiresContentInspection(manifest):
        scan = trustedScopedScanner.inspectExactVersion(
            snapshot.ref, snapshot.versionRef,
            policy = trustedScannerPolicy.getCurrent()
        )
        manifest = trustedManifest.attachCoverageAndFindings(manifest, scan)

    decision = trustedClassificationEngine.evaluate(
        snapshot, manifest, destination,
        currentHandlingPolicy = trustedPolicy.getCurrent()
    )

    trustedCatalog.registerAtomicOrCompensated(
        snapshot, manifest, decision,
        retentionRef = trustedRetention.resolve(source, request.purposeRef)
    )
    if decision.allowsApprovedStorageOnly:
        trustedPublisher.enableScopedAccessForExactVersion(
            snapshot.ref, snapshot.versionRef, decision
        )
    else:
        trustedPublisher.keepPrivateAndCreateReviewTask(snapshot, decision)

    return returnMetadataWithoutRawSnapshotOrSignedUrl(snapshot, decision)
~~~

### Các giả định không được bỏ qua

**Gọi Create API thành công không phải lúc nào đã có snapshot hoàn tất**: nhiều provider trả về trạng thái pending. Cần đợi trạng thái completion thích hợp, bind version/content identity và xử lý timeout/retry. Nếu **manifest registration thất bại sau khi snapshot đã tồn tại**, snapshot phải vẫn private và có compensation/cleanup có kiểm chứng; không tạo bản mồ côi đang được đọc.

### Không tự tin client-provided label

Các giá trị như label=PUBLIC, purposeRef, tenantRef hoặc storageRef trong request chỉ là **claim từ caller**. Policy engine phải xác thực qua inventory/identity/registry và không lấy chúng làm bằng chứng clearance. Điểm chặn quan trọng nhất là **không cho copy/share/restore trước khi có quyết định từ nguồn tin cậy**.

## 30. Mã giả: kiểm soát copy và restore bằng snapshot classification

~~~text
function authorizeSnapshotTransfer(snapshotRef, exactVersionRef, recipient, purpose):
    snapshot = trustedCatalog.loadVersion(snapshotRef, exactVersionRef)
    currentLabels = trustedLabels.resolveNow(snapshot.includedSourceScopes)
    decision = trustedClassificationEngine.reEvaluate(
        snapshot.classificationAtCapture,
        snapshot.currentHandlingDecision,
        currentLabels,
        recipient,
        purpose
    )

    if not decision.allows("COPY_OR_EXPORT"):
        return DENY("RECIPIENT_OR_LABEL_POLICY")
    if not trustedDestinationRegistry.isAllowed(recipient.destination, decision):
        return DENY("DESTINATION_NOT_APPROVED")
    if not trustedAccessVerifier.canEnforcePolicyAtDestination(decision):
        return DENY("DESTINATION_CONTROLS_UNAVAILABLE")

    copy = trustedCopyGateway.copyExactArtifactVersion(
        snapshot, recipient.destination,
        enforcedLabel = decision.label,
        enforcedAccess = decision.accessScope,
        approvedKeyRef = decision.destinationKeyRef
    )
    if not trustedVerifier.validateTransferredVersionAndControls(copy):
        return RESTRICT_AND_REVIEW("COPY_VERIFICATION_FAILED")

    trustedLineage.registerCopyWithOwnerPurposeAndRetention(copy, decision)
    return APPROVED_SCOPED_COPY(copy.opaqueReference)


function authorizeSnapshotRestore(snapshotRef, versionRef, restoreRequest):
    snapshot = trustedCatalog.loadVersion(snapshotRef, versionRef)
    assertAuthorizedIdentityActionPurpose(restoreRequest, "RESTORE_SNAPSHOT")

    handling = trustedClassificationEngine.reEvaluateForRestore(
        snapshot,
        destination = restoreRequest.destination,
        currentLabels = trustedLabels.getCurrent(),
        currentHoldAndDisposition = trustedLifecycle.getCurrent()
    )
    if not handling.canRestoreToDestination:
        return DENY_OR_REVIEW("RESTORE_POLICY")

    restored = trustedRestoreService.restoreToPrivateIsolation(snapshot)
    if not restored.integrityAndIdentityChecksPass:
        return BLOCK_PROMOTION("RESTORE_INTEGRITY")

    trustedDataDecisionLedger.reapplyEligibleCorrectionsAndDeletions(restored)
    trustedAccessControls.reapplyCurrentRestrictions(restored)
    trustedSecrets.revokeOrReplaceDeprecatedSecrets(restored)
    trustedDerivedCopies.reconcileCacheAndSearch(restored)

    if not trustedVerifier.verifyCurrentHandlingAndTenantIsolation(restored):
        return BLOCK_PROMOTION("DATA_PROTECTION_GATE")

    trustedLineage.registerRestoreCopy(
        restored, owner = restoreRequest.owner,
        purpose = restoreRequest.purpose,
        retention = restoreRequest.approvedRetention
    )
    return AUTHORIZE_SCOPED_PROMOTION(restored.reference)
~~~

Đây là **mã giả mô tả ranh giới**, không phải API chạy được của một cloud. Với system thật cần xử lý **transaction/outbox**, race giữa label change và publish, replication lag, idempotent operations, khả năng hủy copy bị lỗi và việc register lineage không thành công. Nếu không bảo đảm một trong các obligations, **không phát hành bản sao ra ngoài vùng private**.

## 31. Trạng thái phân loại và bằng chứng đủ để mở quyền

Một snapshot không nên chỉ có một thuộc tính classification=RESTRICTED. Có thể dùng **hai lớp trạng thái**: mức nhạy cảm/handling và tình trạng đã kiểm chứng.

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| **CAPTURED_PRIVATE** | Artifact mới tạo, chưa đủ metadata | Chỉ staging/private, không share/export. |
| **SOURCE_INHERITED** | Có protection floor từ inventory nguồn | Bảo vệ theo floor, chưa tự cho hạ nhãn. |
| **INSPECTION_PENDING** | Chờ quét/đối chiếu nội dung | Giữ private, có owner và deadline. |
| **INSPECTION_INCOMPLETE** | Parser/scan không đủ coverage | REVIEW/RESTRICT theo chính sách. |
| **CLASSIFICATION_REVIEW_REQUIRED** | Nhãn/purpose/tenant obligations xung đột hoặc thiếu nguồn | Không cấp quyền vượt floor. |
| **CLASSIFIED_APPROVED_FOR_STORAGE** | Đủ điều kiện lưu tại vault cụ thể | Chưa tự cho phép share/restore mọi đích. |
| **APPROVED_FOR_SCOPED_RESTORE** | Có plan/recipient/purpose cho restore cụ thể | Chỉ restore đến đích đã duyệt. |
| **CLASSIFICATION_STALE** | Label/scan/manifest không còn khớp trạng thái hiện hành | Tái đánh giá trước tác vụ nhạy cảm. |
| **RESTRICTED_DUE_TO_INCIDENT** | Phát hiện exposure, secret hoặc under-classification | Siết effective access và điều tra copies. |
| **PENDING_DISPOSITION** | Đến giai đoạn xem xét xóa/retention | Kiểm tra hold/dependencies, không xóa tự động trái policy. |
| **DISPOSED_WITH_EVIDENCE** | Artifact/copies được xử lý trong scope xác định | Ghi phạm vi và giới hạn, không tự nói mọi bytes toàn hệ thống biến mất. |

### Decision evidence nên có

**Snapshot identity/version**, nguồn và thời điểm chụp, label/policy version, các source scopes, scan coverage, owner, destination, tenant/purpose, reasonCode, approvalRef, effective access verification và thời gian. Không ghi plaintext sample hoặc credentials vào decision log.

### Phân biệt các loại PASS

- **Source inventory PASS:** đã lấy được data map/labels từ registry.
- **Inspection PASS:** scanner đã kiểm tra theo coverage định nghĩa; không chứng minh tuyệt đối không có PII.
- **Classification PASS:** đã quyết định floor/obligations cho artifact version.
- **Destination PASS:** vault/region/IAM/KMS phù hợp với quyết định.
- **Restore PASS:** dữ liệu thực được phục hồi có current deletion/correction/ACL chính xác.

Không dùng **một boolean verified=true** để thay cho tất cả các trạng thái trên.

## 32. Exceptions, incident response và under-classification

Khi phát hiện snapshot có nội dung nhạy cảm hơn nhãn hiện tại, phải ưu tiên **giảm exposure trước khi mở rộng điều tra**. Không nên xóa vội mọi snapshot nếu còn recovery dependencies hoặc hold.

### Quy trình xử lý

1. **Triage:** xác minh snapshot ID/version, nguồn, nhãn hiện hành, finding/scan coverage và độ tin cậy.
2. **Restrict access:** chặn public/export/shared links, hạn chế role/kms grant và pause restore mới trong scope khi phù hợp.
3. **Discover copies:** primary vault, DR, archive, cross-account, vendor, offline media, QA restores và manual downloads.
4. **Classify impact:** những loại dữ liệu nào có thể lộ, có source change, tenant mix hoặc secrets không.
5. **Assess actual access:** phân biệt cấu hình public, evidence đọc/tải và confirmed exfiltration; vắng log không chứng minh không có truy cập.
6. **Reclassify/propagate:** cập nhật currentHandlingDecision và các bản copy, không sửa mất lịch sử capture label.
7. **Remediate:** đổi quyền, rotate credentials bị lộ khi cần, thay raw test copy bằng synthetic/approved masked.
8. **Review lifecycle:** retention/hold/deletion theo scope, không dùng incident làm cớ giữ mọi bản vô hạn.
9. **Verify:** effective permissions, version binding, DR metadata, restore gates và scope của quyền vendor.
10. **Postmortem:** bổ sung test case, detector, registry/lineage và owner/action thresholds.

### Ví dụ exception hợp lệ

Một forensic team cần restore snapshot chứa RESTRICTED data để điều tra sự cố. Có thể có **approved exception theo caseRef, mục đích, phạm vi, role, vùng cách ly, thời gian, restrictions và disposal**. Không hạ nhãn snapshot xuống INTERNAL để cho thao tác chạy qua policy. **Exception mở một hành động có điều kiện, không xóa classification của dữ liệu.**

### Khi scanner không thể đọc

Một snapshot encrypted filesystem có DECRYPT_UNAVAILABLE. Nếu data owner chứng minh nguồn RESTRICTED, vẫn có thể **lưu private trong recovery vault đáp ứng RESTRICTED policy** theo quyết định được duyệt, nhưng **không xuất ra môi trường QA như đã quét sạch**. Cần ghi lý do inspection chưa đủ và điều kiện để dùng về sau.

## 33. Monitoring và metrics cho Snapshot classification

| Metric | Ý nghĩa | Điều cần điều tra |
| --- | --- | --- |
| **Inventory coverage** | Tỷ lệ snapshots/copies có manifest, owner và sourceRef | Orphaned snapshots/vault ngoài registry. |
| **Label coverage** | Tỷ lệ snapshots có current handling decision | Tài sản chỉ có tag mặc định/không rõ nhãn. |
| **Source scope completeness** | Included/excluded datasets đã được xác minh | Full DB bị mô tả nhầm thành subset. |
| **Unknown or incomplete scan share** | Snapshot không đủ độ bao phủ nội dung | Unsupported formats, scanner outage, KMS access. |
| **Mixed-label handling violations** | Bản hỗn hợp có effective permissions thấp hơn floor | Under-classification hoặc lỗi inherited policy. |
| **Source-to-snapshot label drift** | Snapshot bị stale so với source classification | Label upgrade không propagate. |
| **Snapshot-to-copy label drift** | Region/account copy khác effective handling | Replication metadata/ACL/KMS mismatch. |
| **Unapproved restores** | Restore vào tenant/QA/region không đúng purpose | Bypass policy gate, role quá rộng. |
| **External share exposure** | Bản nhạy cảm có link/recipient không duyệt | Public bucket/presigned URL/cross-account access. |
| **Stale approval count** | Quyết định share/restore dùng label/policy version cũ | Thiếu pre-operation re-evaluation. |
| **Derived reclassification evidence** | Output đã mask có scan/risk review và lineage | Auto-downgrade không kiểm chứng. |
| **Key grant risk** | Snapshot RESTRICTED có decrypt grants rộng | Secret/key privilege creep. |
| **Cross-tenant snapshot exposure** | Snapshot đa tenant được cấp cho một tenant sai | Tenant isolation gap. |
| **Restore reapplication pass rate** | Sau restore còn đúng deletion/correction/labels/ACL | Hồi sinh dữ liệu hoặc quyền cũ. |
| **Retention/hold coverage** | Bản sao có rule, trigger và owner | Backup/test copy không hết vòng đời. |
| **Orphaned temp copy age** | Bản restore/scan staging tồn tại ngoài lịch | Cleanup/compensation failure. |
| **Incidents from snapshot leaks** | Các sự cố có nguyên nhân liên quan copy/restore | Root cause và biện pháp phòng ngừa. |

### Chọn ngưỡng phù hợp

Không áp một số ngày/chỉ số cố định cho mọi loại snapshot. Snapshot RESTRICTED dự kiến share sang vendor có thể yêu cầu kiểm tra ngay **trước cấp quyền**. Một DR artifact private, immutable và đã có manifest đầy đủ có thể được rà theo tần suất do policy phê duyệt.

**Thời gian scan nhanh không đồng nghĩa bảo vệ tốt** nếu hệ thống phát hành snapshot trước scan hoặc copy sang region ngoài scope. Đo đồng thời **coverage, pre-release exposure window, effective access, label drift và correction/deletion restore safety**.

## 34. Ma trận kiểm thử từ tạo snapshot tới disposition

| Test scenario | Kết quả mong đợi |
| --- | --- |
| Full snapshot có INTERNAL + RESTRICTED tables | Protection floor bao phủ RESTRICTED. |
| Snapshot chỉ có INTERNAL nhưng inventory thiếu một bảng | UNKNOWN/REVIEW, không mặc định INTERNAL cho toàn bản. |
| Client gửi label=PUBLIC | Không được tin nhãn client để nới quyền. |
| Snapshot logical subset chỉ có dữ liệu được duyệt | Chỉ xét mức thấp hơn khi scope/transform được kiểm chứng. |
| Volume snapshot chứa swap/core dump | Handling theo source/risk; scanner coverage không bỏ qua. |
| VM image có credential production | Secret category được phát hiện/xử lý theo policy. |
| Object snapshot có noncurrent versions nhạy cảm | Các versions cần đánh giá, không chỉ current object. |
| Multipart upload chưa hoàn tất | Không được coi scan trên một chunk là hoàn tất snapshot. |
| Incremental I1 chỉ đổi status INTERNAL, full base có RESTRICTED | Restore-point classification vẫn bảo vệ RESTRICTED. |
| Synthetic full được tạo từ incremental chain | Có manifest/label mới phản ánh nội dung có thể restore. |
| Schema thêm field giấy tờ định danh | Snapshot mới được phân loại bằng schema revision hiện hành. |
| Scanner không đọc encrypted archive | Không có finding không thành CLEAR/PUBLIC. |
| DLP scan PARTIAL_COVERAGE | Không được downgrade vì chưa quét đủ. |
| Parser không hỗ trợ PDF hidden layer | Có coverage gap và review/giữ mức bảo vệ. |
| Static masking còn free-text PII | Privacy review không duyệt hạ nhãn tự động. |
| Hash token giống nhau ở nhiều snapshots | Đánh giá linkability và key/mapping scope. |
| Customer data xóa ở SoR sau snapshot | Historical snapshot vẫn cần classification và restore suppression. |
| Nhãn nguồn nâng sau capture | Current handling được nâng/đánh giá lại, không mất audit history. |
| QA yêu cầu restore multi-tenant full snapshot | Deny hoặc tạo scoped synthetic/approved masked output. |
| User tenant A xin copy snapshot A+B | Tenant policy chặn unauthorized data. |
| Cross-region copy không chuyển tag | Reconciliation phát hiện label/ACL drift. |
| Cross-account copy có KMS grant quá rộng | Destination enforcement fail, không phát hành. |
| Backup operator có CREATE nhưng không SHARE | Share action bị DENY. |
| Presigned download link vẫn dùng sau label upgrade | Thử revoke semantics, chặn đường đọc theo policy. |
| Restore snapshot cũ vào production | Reapply deletion/correction/ACL/current label trước serving. |
| Restore snapshot vào CI | Không cho production secrets/outbound endpoints và raw profile tới CI. |
| Scan ledger/manifest ghi raw PII | Privacy control từ chối/thông báo. |
| Retention đến hạn nhưng base còn incremental phụ thuộc | Không xóa phá chain; có dependency review. |
| Active legal hold trên một record | Disposition review theo scope, không tự xóa cả set. |
| Vendor đã tải snapshot trước khi bị revoke | Không báo bản vendor đã biến mất, cần lineage/attestation. |
| Backup file đổi artifact version trong lúc quét | Scan result không được dùng cho version mới. |
| Source label registry unavailable | RESTRICT_AND_REVIEW, không fail-open. |
| Restore trong trạng thái ledger unavailable | Promotion bị chặn nếu không thể chứng minh current decisions. |
| Cleanup scan staging thất bại | Alert/owner/retention và quyền không mở rộng. |

### Ba cấp kiểm thử

**Unit tests:** label composition, unknown handling, purpose/tenant predicates, version checks, retention decision. **Integration tests:** snapshot APIs, metadata extraction, IAM/KMS, replication, scanner, restore/quarantine gates, catalog lineage. **End-to-end drills:** dùng **synthetic sources** để xác minh effective identities, restore safety, copy reconciliation và cleanup.

Không tạo snapshot public chứa hồ sơ thật để chứng minh DLP/ACL chặn. Dùng synthetic fixtures có phân loại giả nhưng workflow tương đương, tránh tạo rủi ro mới từ chính quá trình kiểm thử.

## 35. Bài tập tình huống: phân loại snapshot phục vụ DR và QA

Một nền tảng thương mại điện tử sử dụng kiến trúc sau:

~~~text
customer-db (multi-tenant shared database):
  accountRef, tenantRef, email, phone, address
  accountContact: CONFIDENTIAL
  identityDocuments: RESTRICTED

order-db:
  orderRef, customerRef, orderStatus, orderItems
  order records: INTERNAL / selected fields CONFIDENTIAL

support-service:
  ticketRef, customerRef, message, attachmentRefs
  message was initially labeled INTERNAL
  later review found ID numbers and sensitive free-text content

VM and storage:
  support VM has a local PDF cache, crash dumps and old API keys
  PDFs stored in versioned object storage bucket
  OCR text and thumbnails stored in derived bucket

backup platform:
  weekly full backup F0 of shared customer database
  daily incremental backups I1 through I6
  snapshot S1 of support VM volume
  object-version snapshot O1 of the attachment bucket

copy targets:
  primary vault in region A
  asynchronous DR replication to region B
  separate analytics account
  vendor-managed archive vault
  QA restore environment

key/access:
  backup operator has CREATE, COPY and RESTORE
  KMS grants differ between region A and region B
  a broad service account can read DR vault

changes after initial backup:
  support.message label raised from INTERNAL to RESTRICTED
  one customer contact record was legitimately deleted
  identity document noncurrent version remains in bucket
  CI team requests a snapshot to regression-test ticket search

observed issue:
  F0 tagged INTERNAL because orders are the largest table
  I6 tagged INTERNAL because it contains only status changes
  team assumes F0 + I6 restore point is safe for QA
  S1 marked SYSTEM_IMAGE and excluded from data classification
  DR copy kept the old tag but did not inherit source IAM policy
  OCR derived bucket is broadly readable
  the team wants to keep the QA snapshot indefinitely

proposed quick fix:
  encrypt all snapshots;
  set every tag to INTERNAL;
  grant QA restore access;
  delete snapshots after the project only when storage is full
~~~

**Nhiệm vụ của người học:** thiết kế một cơ chế snapshot classification dựa trên dữ liệu thực, mục đích và quyền, không chỉ thay tag thủ công.

### Yêu cầu thực hành

1. **Data map:** liệt kê customer DB, order DB, support VM, object versions, OCR, F0/I1–I6, DR, archive, vendor và QA.
2. **Classification manifest:** xác định nguồn, includedScope, snapshot version/capture point, label tại lúc chụp và hiện hành, owner/purpose/retention.
3. **Mixed-sensitivity:** giải thích vì sao F0 không được gắn INTERNAL nếu chứa RESTRICTED data.
4. **Backup chain:** phân biệt label của I6 artifact và effective label của restore point F0+I1+...+I6.
5. **Under-classification:** xử lý việc support.message được nâng nhãn sau thời điểm chụp.
6. **Unstructured/VM:** đánh giá S1, PDFs, OCR text, thumbnails, API keys, crash dumps và noncurrent versions.
7. **Cross-region/access:** xử lý label drift và broad IAM/KMS grant ở region B.
8. **QA purpose:** xác định test có cần raw snapshot không, phương án synthetic/masked.
9. **Restore safety:** xử lý record đã xóa hợp lệ và secrets/permissions cũ sau restore.
10. **Lifecycle:** thiết kế retention theo purpose, legal hold, recovery dependency và copies.
11. **Evidence/verification:** nêu test, metrics và điều kiện để đóng finding.
12. **Exceptions:** nếu forensic team cần raw S1, đưa ra scope/time/approval thay vì hạ nhãn.

## 36. Hướng giải tham khảo cho tình huống

### Bước 1 – Xác định phạm vi từng artifact

F0 chứa nhiều data categories, trong đó có RESTRICTED identity documents; floor RESTRICTED. I6 chỉ chứa một số status updates có thể có **artifact-specific label khác**, nhưng restore point ghép F0 tới I6 vẫn cần bao phủ dữ liệu RESTRICTED còn thực sự có thể đọc trong trạng thái phục hồi hoặc các artifact trong chain. S1 không thể tự gắn SYSTEM_IMAGE=SAFE vì chứa file cache, crash dumps và secrets.

Object snapshot O1 cần gồm **versions được manifest tham chiếu**. Nếu một noncurrent version còn ID document thì phải tính trong phạm vi được bảo vệ. OCR text và thumbnails là derived copies riêng, không tự hạ nhãn theo destination bucket.

### Bước 2 – Gắn metadata có thể kiểm chứng

Tạo manifest cho F0/I6/S1/O1 nêu sourceRef, includedScopes, capture time, source schema/label revision, content coverage, keyRef, owner, purpose, tenant scope, policyRef, retention và copies. Lưu **classificationAtCapture** và **currentHandlingDecision** riêng, giữ audit của lần nhãn support.message bị điều chỉnh.

### Bước 3 – Giữ protection floor và chặn đường bypass

Đưa các snapshots chưa đủ inspection vào private vault với restricted restore/export. Không để backup operator dùng quyền CREATE để suy ra quyền COPY_TO_ANALYTICS hoặc RESTORE_TO_QA. Điều chỉnh IAM/KMS region B và chạy **effective access tests**, không chỉ đồng bộ tag.

### Bước 4 – Phương án QA ít dữ liệu nhất

Nếu QA chỉ kiểm thử ticket search, dùng **synthetic ticket corpus** hoặc tạo tập records đã chọn và che, kiểm tra free text, metadata, linkability và test utility. Không trao full F0/S1/O1 cho QA. Nếu vẫn cần một bản snapshot sau masking, **output có manifest/decision riêng và không chuyển source snapshot hoặc mapping vault**.

### Bước 5 – Cập nhật nhãn lịch sử và nguồn dẫn xuất

Source label support.message được nâng; kiểm kê S1, các backup DB có support text, OCR index và snapshots khác theo provenance/time window. Không phải mọi snapshot chắc chắn chứa field đó, nên **tìm theo lineage + coverage** trước khi quyết định scope. Với bản chưa thể xác minh, giữ mức bảo vệ bảo thủ và owner review.

### Bước 6 – Thiết kế restore gate

Khi DR thật sự cần restore, kiểm tra snapshot/version, recovery plan, IAM/KMS và tính toàn vẹn; restore vào vùng cô lập. Đọc current deletion/correction/label ledger từ nguồn đáng tin độc lập backup cũ, áp lại xóa/contact restrictions, secrets, tenant isolation và derived index permissions trước khi mở traffic.

### Bước 7 – Retention và các bản copy

Production DR snapshot giữ theo recovery/record policies và legal hold scope nếu có, không theo nhãn đơn thuần. QA fixture hết vòng đời theo test cycle; scan staging và debug dumps có thời hạn riêng. Region B, vendor archive và object versions phải có **copy registry, chủ sở hữu, kiểm chứng label/IAM/retention và disposition evidence**.

### Bước 8 – Bằng chứng chấp nhận

Một bài kiểm thử nên chứng minh: **F0 floor RESTRICTED**, I6 không hạ nhãn restore point, S1 không bị bỏ khỏi inventory, copy DR không có broad access, OCR bucket được hạn quyền, QA dùng synthetic/masked data, restored deleted contact không được phục vụ, mọi bản sao có owner/retention và các trạng thái UNKNOWN không bị đổi thành APPROVED. Không dùng scan result của version cũ để mở quyền bản mới.

## 37. Anti-pattern và sai lầm thường gặp

| Anti-pattern | Vì sao nguy hiểm | Hướng cải thiện |
| --- | --- | --- |
| Snapshot của ứng dụng nào thì lấy nhãn chung ứng dụng đó | Ứng dụng chứa nhiều loại data với mức khác nhau | Included scopes và mức bảo vệ hợp thành. |
| Lấy nhãn phổ biến nhất trong database | Một record nhạy cảm có thể làm thay đổi policy toàn snapshot | Không average/majority-vote cho protection floor. |
| Dùng một thang nhãn cho mọi nghĩa vụ | Residency/tenant/hold/purpose không quy về một mức | Multi-dimensional handling obligations. |
| Snapshot encrypted nên coi là PUBLIC | Người có key/restore grant vẫn đọc plaintext | Classification theo nội dung, encryption là control. |
| Backup operator được quyền CREATE nên cũng được RESTORE/EXPORT | Tăng blast radius và bypass review | Tách action và least privilege. |
| Gắn tag nhãn xong coi như IAM đã cập nhật | Permissions/KMS không tự enforce nhãn tùy platform | Reconcile effective access. |
| Chỉ nhìn current database schema | Snapshot cũ chứa field đã bị xóa | At-capture scopes + current reassessment. |
| Source hiện không còn PII nên hạ nhãn mọi backup cũ | Historical snapshots có thể giữ dữ liệu trước khi xóa | Snapshot content/lineage/period review. |
| Incremental mới chỉ có INTERNAL nên toàn chain INTERNAL | Full base có thể chứa RESTRICTED | Tách artifact và restore-point classification. |
| SQL SELECT sau restore đủ chứng minh bản source đã giảm dữ liệu | Raw snapshot vẫn có thể đọc qua đường khác | Tạo derived copy scoped và verified trước sharing. |
| Copy masked dataset thì auto-downgrade | Quasi-ID, free text và mapping vẫn liên kết | Scan, utility/risk review theo recipient/purpose. |
| Hash email/phone là anonymous | Low entropy và global linkability | Không giữ identifier nếu không cần, scope-aware controls. |
| VM system image không cần data classification | Chứa swap, dumps, logs, credentials | Volume/VM content inventory và protection floor. |
| Scanner không thấy finding nghĩa là dữ liệu sạch | Parser unsupported hoặc KMS decrypt failed | Ghi coverage và UNKNOWN state rõ. |
| DLP chạy trên filename là đủ | Hidden/embedded files và metadata có thể lộ | Content + metadata + source context. |
| Chỉ phân loại object current version | Noncurrent versions còn nội dung cũ | Version-aware manifest/lifecycle. |
| Copy DR sẽ tự truyền IAM/tag/hold chính xác | Propagation tùy engine/provider | Copy-level verification và reconciliation. |
| Một tenant có quyền xem dữ liệu cùng nhãn của tenant khác | Label không thay tenant isolation | AuthN/ABAC tenant/object ownership. |
| Bật KMS shared key cho mọi region/vendor | Key grants có thể mở rộng quyền đọc | Least privilege, key scope và recipient validation. |
| Tag backup thấp rồi cấp cho QA để tiết kiệm | Raw production ra khỏi trust boundary | Synthetic/approved static masked extract. |
| Restore xong chỉ check checksum và mở production | Dữ liệu đã xóa/quyền cũ được hồi sinh | Isolated restore + current decision ledger. |
| Gắn nhãn rồi giữ mọi snapshot vô hạn | Nhãn không quyết định thời hạn | Purpose/record class/retention trigger + hold. |
| Xóa snapshot base chỉ theo createdAt | Làm hỏng backup chain hoặc record retention | Dependency/eligibility review. |
| Xóa primary object nghĩa là đã xóa mọi copy | DR/vendor/archive/versions có thể còn | Per-copy lifecycle and evidence. |
| Coi policy YAML là bằng chứng enforcement | Quyền thực có thể bị bypass | Test storage/COPY/RESTORE/KMS APIs. |
| Scanner giữ raw samples để giải thích finding | DLP trở thành kho nhạy cảm thứ hai | ReasonCode/evidence metadata và scope. |
| Exception bằng cách hạ nhãn chung | Mở quyền cho người không nằm trong exception | Action/recipient/time-bound exception. |

## 38. Checklist tự đánh giá

- Tôi giải thích được **snapshot classification** khác backup scheduling, encryption, masking và retention?
- Tôi có biết snapshot thực sự chứa gì: **database tables, indexes, logs, object versions, filesystem, swap, OCR, cache**?
- Tôi có thể phân biệt **full snapshot, partial extract, incremental artifact và restore point**?
- Tôi biết vì sao **một field RESTRICTED có thể nâng protection floor của cả snapshot chưa biến đổi**?
- Tôi có xét **các chiều tenant, purpose, residency, recipient, legal hold và record class**, không chỉ một nhãn?
- Tôi không dùng **nhãn phổ biến nhất, filename, encryption=true hoặc customer-free current source** làm bằng chứng hạ nhãn?
- Snapshot có **sourceRef, sourceSchemaVersion, labelVocabularyVersion, capturedAt, includedScope và owner**?
- Có phân biệt **classificationAtCapture** và **currentEffectiveHandling**?
- Nếu source label/schema thay đổi, có **reclassification triggers và copy lineage** để tìm snapshot bị ảnh hưởng?
- Snapshot mới được tạo **private** trước khi có manifest/approval, không tự xuất ra vùng consumer?
- Scanner có **coverage, parser/version, errors và UNKNOWN state** rõ?
- Tôi không coi **không tìm thấy PII** là scan chứng minh dữ liệu anonymous?
- Bản PDF/ảnh/free text/archive/VM cache có được đánh giá theo khả năng thực tế của scanner?
- Có xử lý **secret/credential exposure** và quyền đọc/giải mã của chính scanner?
- Snapshot đa tenant có **tenant binding và separation** theo trusted source?
- Có phân biệt CREATE, READ, COPY, SHARE, RESTORE, EXPORT, DELETE và KMS decrypt?
- IAM/ACL/KMS ở **mỗi copy/region/account** được xác minh effective permissions?
- Nếu chuyển snapshot sang vendor, có **recipient contract, purpose, lineage, quyền và disposal**?
- Một bản synthetic/masked chỉ được **reclassify sau transform/risk/utility verification**, không tự downgrade?
- Restore vào QA có **mục đích được duyệt, isolation, masking và TTL**, không dùng raw bản production tùy tiện?
- Có **restore gate** áp current deletion/correction/labels/permissions và bí mật đã thu hồi?
- Một bản ghi đã xóa ở source có thể xuất hiện trong snapshot cũ, tôi có cách chặn **data resurrection**?
- Incremental chain có dependency, có xét cả **artifact label và restore-point handling**?
- Các bản copy trong **DR, archive, vendor, test, offline, snapshots versions** đều có inventory?
- Retention/disposition có theo **record class, purpose, trigger, hold và recovery dependencies**?
- Có test **schema drift, label upgrade, unsupported parser, cross-tenant, version mismatch, KMS grant drift**?
- Có evidence cho **classification, scan, destination, restore và disposition** riêng?
- Metrics theo dõi **coverage, stale labels, unauthorized copies, effective access và restore safety**?
- Tôi có thể giải thích vì sao việc **gắn nhãn snapshot đúng lúc tạo và đánh giá lại khi sử dụng** là điều kiện để kiểm soát dữ liệu trong toàn bộ vòng đời?

**Kết quả học tập mong đợi:** người học có thể **thiết kế và vận hành Snapshot classification** dựa trên nguồn dữ liệu, thời điểm chụp và phạm vi thực; kế thừa và hợp thành các nhãn nhạy cảm cùng ràng buộc xử lý; phân biệt artifact của chuỗi backup với nội dung có thể phục hồi; kiểm chứng nội dung/độ bao phủ scanner và giới hạn của masking; bảo vệ snapshots DB/VM/object versions qua IAM/KMS, copy/region/tenant; theo dõi reclassification, retention và deletion; và xây dựng **manifest, policy, SQL catalog, restore gate, test/evidence** để mọi snapshot chỉ được lưu, chia sẻ, khôi phục hoặc xử lý **đúng loại dữ liệu, đúng mục đích, đúng người nhận và đúng mức bảo vệ**.
