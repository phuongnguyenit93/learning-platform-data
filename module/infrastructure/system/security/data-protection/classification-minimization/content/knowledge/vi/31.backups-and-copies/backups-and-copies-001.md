# Backup classification

## 1. Backup classification là gì và vì sao quan trọng?

**Backup classification** là quá trình **xác định, gắn nhãn và duy trì mức bảo vệ đối với các bản sao dự phòng, snapshot, restore point, archive phục vụ phục hồi và những bản dữ liệu liên quan**, dựa trên **nội dung thật, nguồn, phạm vi người có thể truy cập, mục đích phục hồi và tác động nếu bị lộ, sửa đổi hoặc không thể khôi phục**. Backup cần được coi là **một tài sản dữ liệu có chủ sở hữu và vòng đời**, không phải sản phẩm phụ vô hại của hạ tầng.

Ví dụ: cơ sở dữ liệu khách hàng chứa email, địa chỉ giao hàng, lịch sử đơn và ảnh giấy tờ thuộc các loại nhạy cảm khác nhau. Một snapshot toàn database có thể giữ **tất cả các loại ấy**, ngay cả khi trên hệ thống production ứng dụng chỉ cho một nhân viên đọc một số trường. Nếu đội vận hành đánh nhãn bản snapshot là “INTERNAL vì chỉ SRE dùng”, nhãn ấy có thể **thấp hơn mức nhạy cảm của dữ liệu thực tế**. Khi backup được copy tới một tài khoản DR hoặc môi trường test, sai nhãn sẽ lan sang IAM, KMS, logging, retention và quyền restore.

Bài **“Backup classification”** thuộc chương **Backup và bản sao** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module đào tạo thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; người học áp dụng **masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời**. Ở đây, phân loại backup là cầu nối giữa **data inventory, storage security, disaster recovery, quyền truy cập, thời hạn lưu và data deletion**.

**Nguyên tắc chính:** **backup chứa dữ liệu nhạy cảm vẫn là dữ liệu nhạy cảm, kể cả khi đã mã hóa, nén, đặt ở môi trường offline hoặc không được dùng thường xuyên**. Phân loại không chỉ nhìn vào tên file backup, loại môi trường hay đội quản trị, mà phải xét **bản dữ liệu có thể khôi phục được** và **các khóa/đường khôi phục có thể khiến bản ấy trở nên đọc được**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **nhãn của dữ liệu nguồn, nhãn của backup artifact, nhãn của backup set và yêu cầu phục hồi (RPO/RTO)**.
2. Xây **backup inventory** có source, tenant, classification, category, copy/restore lineage, owner và retention rule.
3. Áp nguyên tắc **conservative inherited classification** khi một snapshot chứa dữ liệu nhiều nhãn; xác định khi nào sự phân tách thực sự cho phép granular labels.
4. Phân loại **database backup, VM/disk snapshot, object version, file archive, cache persistence, SaaS export, log/event retention và bản DR**.
5. Đánh giá tác động của **encryption at rest, envelope encryption, KMS/DEK/KEK, key grants và key lifetime** lên việc bảo vệ bản backup.
6. Thiết kế **IAM và separation of duties** cho create, list, read, copy, restore, export, delete và thay retention của backup.
7. Không nhầm **RPO/RTO, business criticality, retention, legal hold, immutability và data sensitivity**.
8. Thiết kế **restore vào vùng cách ly, kiểm tra nhãn/quyền/purpose/erasure ledger** trước khi đưa dữ liệu trở lại phục vụ.
9. Xử lý **data deletion, legal hold, crypto-erasure và residual copies** một cách có chứng cứ và giới hạn rõ.
10. Viết policy YAML, mã giả và test matrix cho backup classification, drift và restore.
11. Theo dõi metrics về coverage, label propagation, copy inventory, encryption, key dependencies, retention và restore verification.
12. Trình bày sự khác biệt giữa **backup đã có nhãn** và **backup được kiểm soát đúng trên toàn bộ vòng đời**.

## 2. Backup classification khác backup operation

Backup operation trả lời các câu hỏi: **Sao lưu khi nào? Định dạng gì? RPO và RTO ra sao? Restore được không?** Backup classification trả lời: **Bản backup chứa dữ liệu gì? Nhạy cảm đến mức nào? Ai được đọc/giải mã/restore? Được copy tới vùng nào? Bao lâu phải bảo vệ và disposition ra sao?**

| Câu hỏi | Lớp quản lý chính | Ví dụ |
| --- | --- | --- |
| Chọn dữ liệu nào để backup | Business continuity + data owner | Database đơn hàng và object chứng từ |
| Nhãn và loại nhạy cảm | Classification/data governance | CONFIDENTIAL/personal_contact, RESTRICTED/identity_document |
| Backup ở đâu và có những bản nào | Storage/catalog/DR | Snapshot ở primary region, replica ở recovery account |
| Bao lâu tạo một restore point | RPO và lịch sao lưu | Theo business-approved recovery objectives |
| Bao lâu phục hồi được | RTO và restore process | Thực hiện drill, có key và service dependency |
| Ai có thể giải mã một bản | KMS/IAM và application/data policy | Recovery principal có grant đúng scope |
| Ai được dùng dữ liệu sau restore | Current authorization và purpose | Service user/case/tenant được phép |
| Backup phải giữ đến khi nào | Records/retention/hold | Record class và backup retention schedule |
| Backup được hủy như thế nào | Lifecycle/disposition | Hết retention, hold review, xóa versions/key dependences |
| Backup đã được khôi phục đúng chưa | DR verification | Restore cô lập, kiểm integrity, schema và current controls |

### 2.1. Nhãn CONFIDENTIAL không phải độ ưu tiên phục hồi

Một backup chứa dữ liệu PUBLIC có thể **cực kỳ quan trọng đối với tính sẵn sàng**, trong khi một file RESTRICTED hiếm được sử dụng có thể có RPO khác. **Confidentiality classification** và **availability/criticality tier** là hai chiều độc lập; nên quản lý chúng song song mà không gộp vào một trường “priority”.

### 2.2. Đã mã hóa không làm dữ liệu thành PUBLIC

Mã hóa giảm khả năng đọc nội dung trong một số tình huống, nhưng backup vẫn **chứa dữ liệu nguồn** và có thể được giải mã nếu có key/quyền. Không hạ nhãn từ RESTRICTED xuống INTERNAL chỉ vì **server-side encryption=true**, KMS có rotation, hay file được nén/đổi đuôi.

### 2.3. Backup là nơi lưu, không là vùng miễn trừ

Dữ liệu không cần thu thập hoặc không cần giữ không tự trở thành hợp lệ khi nằm trong backup. Quy tắc **purpose limitation, minimization, retention, copy governance và deletion** vẫn áp dụng, dù cách thực thi trên snapshot immutable có thể khác primary database.

## 3. Thuật ngữ và mô hình tài sản backup

Để phân loại đúng, cần phân biệt các đơn vị:

| Khái niệm | Mô tả | Ví dụ |
| --- | --- | --- |
| **Source asset** | Nguồn dữ liệu được backup | Database khách hàng, bucket chứng từ |
| **Recovery point** | Điểm thời gian có thể khôi phục | Snapshot tại mốc T |
| **Backup artifact** | Đơn vị lưu vật lý/logic | Full backup file, incremental segment |
| **Backup set / chain** | Tập artifact phụ thuộc nhau để restore | Full backup + incrementals + logs |
| **Backup copy** | Bản sao của artifact hoặc chain | Cross-region hoặc offline copy |
| **Backup manifest** | Metadata nguồn, phạm vi, thời điểm, dependencies | File catalog và checksums |
| **Source classification** | Nhãn/category của record hoặc dataset | CONFIDENTIAL / personal_contact |
| **Effective backup classification** | Nhãn bảo vệ áp cho backup artifact/set | RESTRICTED nếu chứa identity_document |
| **Restore target** | Môi trường khôi phục | Isolated restore sandbox hoặc production DR |
| **Derived restored copy** | Dữ liệu mới được tạo bởi restore | DB restored, extracted files, logs |
| **Key dependency** | Key versions cần để đọc chain | Wrapped DEK, KEK/KMS grant |
| **Deletion/tombstone ledger** | Trạng thái xóa/thu hồi áp khi restore | Safe asset refs và version |
| **Retention/hold** | Cơ chế giữ theo policy/nghĩa vụ | Backup retention và scoped preservation |
| **Evidence** | Bằng chứng kiểm tra control | Label manifest, config, scan, restore test |

### 3.1. Một backup set có thể gồm nhiều artifacts

Nếu **full backup** chứa các record từ nhiều nhãn và các incremental logs chứa thay đổi nhạy cảm hơn, **khả năng restore của cả chain** có thể phụ thuộc cả các phần. Không chỉ nhìn tên full backup đầu tiên hoặc một file incremental riêng lẻ để kết luận nhãn của **toàn restore set**.

### 3.2. Một artifact có thể thuộc nhiều restore points

Chunk deduplication, incremental forever và shared backup repositories có thể **dùng chung blocks** giữa các recovery points. Việc xóa một manifest không chứng minh block vật lý đã được thu gom. Metadata classification và deletion phải xét **reachability/dependency graph**, không giả mỗi restore point có một file độc lập.

### 3.3. Metadata của backup cũng cần kiểm soát

Manifest có thể lộ **tên database, tenant, object key, email trong filename, nơi đặt backup, key alias, lịch backup và cấu trúc ứng dụng**. Không đưa full manifest/raw paths vào bảng public chỉ vì payload đã mã hóa.

## 4. Backup classification bắt đầu từ data inventory

Không có **data map và classification đáng tin ở nguồn**, một job backup chỉ nhìn thấy volume/directory khó biết dữ liệu bên trong. Nên nối **business asset catalog → technical source → backup job → recovery point → copies/restore chain → retention/keys**.

| Thuộc tính inventory | Ý nghĩa |
| --- | --- |
| backup_set_safe_ref | Định danh ổn định, không lộ PII |
| source_asset_refs | Dataset, bucket, table, volume, file tree đã được phê duyệt |
| source_owner/steward | Người quyết định purpose/nhãn và chấp thuận backup |
| classification_version | Nhãn có hiệu lực và thời điểm đánh giá |
| category_tags | personal_contact, identity_document, financial_record, authentication_secret... |
| tenant_scope | Single tenant, mixed tenants hoặc UNKNOWN |
| backup_artifact_refs | Full, incremental, WAL/log, snapshots |
| copy_inventory | Cross-account, cross-region, offsite, archive, restore copies |
| storage_domain/region | Nơi lưu và residency scope |
| key_domain/versions | DEK/KEK/KMS grants, encryption profile |
| access_policy_version | Create/read/restore/export/delete role scope |
| purpose_ref | Backup/DR và nghĩa vụ khác có căn cứ |
| backup_retention_rule | Retention/anchor theo backup class và nghĩa vụ |
| source_deletion_ledger_ref | Cách áp các bản xóa/sửa sau restore |
| hold_ref | Hold thuộc phạm vi nếu có |
| restore_capability/status | Test restore và conditions được xác minh |
| verification_time | Khi nào kiểm tra nhãn và cấu hình gần nhất |
| evidence_refs | Kết quả đối chiếu, không raw payload |

### 4.1. Không lấy folder name làm evidence phân loại

Tên như **prod-backup**, **internal-snapshot**, **encrypted-daily** hay **test-copy** không chứng minh nội dung và mức nhạy cảm. Cần metadata có provenance từ **source catalog và phạm vi thực tế**; nếu không đủ thì gắn **UNKNOWN và bảo vệ thận trọng**, lên lịch phân loại lại.

### 4.2. Data catalog có thể sai hoặc thiếu

Một snapshot volume có thể chứa **application logs, temporary dumps, crash reports, secrets, dữ liệu từng xóa và file người dùng tải lên** không có trong bảng phân loại chính thức. Cần kiểm kê các path/buckets/schema của volume, phát hiện drift bằng metadata/content inspection được phê duyệt, và không coi catalog đã đầy đủ là sự thật tuyệt đối.

### 4.3. Nhiều tenant trong một snapshot

Một database multi-tenant khi backup toàn khối tạo artifact **nhiều tenant**. Backup principal có thể thấy tất cả nếu có decrypt và restore quyền rộng. Phải gắn **mixed-tenant** và đánh giá **blast radius, split restore, data residency và access grants**, không coi một tenant-scoped application ACL là đủ cho snapshot cấp volume.

## 5. Nhãn nguồn và nhãn backup: kế thừa nhưng cần kiểm tra phạm vi

Một quy tắc khởi đầu thường phù hợp là: **backup phải được bảo vệ ít nhất tương xứng với dữ liệu nhạy cảm nhất mà nó chứa, trong phạm vi có thể cùng được đọc/restore bởi một quyền**. Đây là một **mặc định bảo thủ** giúp tránh hạ nhãn sai. Tuy nhiên việc gắn “max label” một cách cơ học cho mọi mô hình cũng có thể quá đơn giản nếu dữ liệu được phân tách rõ ràng.

### 5.1. Ví dụ quy tắc kế thừa

| Nội dung backup | Nhãn nguồn | Nhãn bảo vệ khởi tạo |
| --- | --- | --- |
| Public brochure published only | PUBLIC | PUBLIC hoặc nhãn vận hành phù hợp khác nếu có metadata nội bộ |
| Internal operational config không secret | INTERNAL | Ít nhất INTERNAL |
| Customer contact records | CONFIDENTIAL | Ít nhất CONFIDENTIAL |
| Ảnh giấy tờ + contact cùng dump | RESTRICTED + CONFIDENTIAL | RESTRICTED cho dump có quyền đọc chung |
| Authentication secret + unrelated data | RESTRICTED | RESTRICTED; ưu tiên tách secret trước backup |
| File không xác định loại dữ liệu | UNKNOWN | Chưa cho hạ mức, áp bảo vệ tạm và review |
| Bản đã redacted/synthetic được kiểm chứng | Theo content output | Đánh giá lại output, không tự hạ nhãn chỉ vì tên “masked” |

Thang **PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED/UNKNOWN** trong bài là taxonomy minh họa, **không phải chuẩn pháp lý phổ quát**. Tổ chức phải xác định chính sách nhãn, precedence và nghĩa vụ từ thực tế.

### 5.2. Khi nào không cần một nhãn duy nhất cho cả repository?

Nếu repository chứa **các backup sets tách biệt thật sự** theo encryption/key domains, IAM, restore permissions, metadata và lifecycle, có thể quản lý nhãn **ở từng backup set/compartment** thay vì áp nhãn cao nhất lên mọi resource cùng tài khoản. Nhưng nếu một principal có thể **list/read/copy/restore toàn bộ artifacts**, ranh giới ấy có thể không đủ; phải đánh giá quyền và key thực tế trước khi kết luận.

### 5.3. Mã hóa tách biệt không tự chứng minh phân tách

Nếu customer A và customer B dùng các DEK khác nhau nhưng **cùng recovery role có thể giải mã cả hai**, xét blast radius vẫn là mixed-tenant. Ngược lại, nếu data sets được chia dưới **IAM, KMS, physical/logical isolation và restore controls độc lập**, granularity nhãn có thể tinh hơn. Quyết định phải kèm **bằng chứng kỹ thuật và owner approval**.

### 5.4. Backup nhạy cảm hơn nguồn được khai báo

Một bản dump có thể chứa **deleted records, historical columns, raw logs hoặc credentials** mà catalog nguồn hiện tại không còn ghi nhận. Kết quả inspection có thể yêu cầu nâng effective backup classification hoặc khóa cách dùng. Không tự hạ nhãn vì source vừa được đánh giá lại ở mức thấp nếu artifact cũ vẫn chứa nội dung cũ.

## 6. Phân loại đa chiều: confidentiality, integrity, availability và compliance

Một nhãn confidentiality không đủ diễn tả tất cả đặc tính cần bảo vệ backup. Có thể quản lý **nhiều thuộc tính độc lập**:

| Chiều | Câu hỏi | Ví dụ control |
| --- | --- | --- |
| **Confidentiality** | Lộ backup có tiết lộ PII, hồ sơ, secret? | IAM, key domains, encryption, isolation |
| **Integrity** | Backup bị sửa làm khôi phục dữ liệu giả hay nhiễm mã độc? | Checksums, signatures, immutable copies, validation |
| **Availability/recoverability** | Không restore được gây ảnh hưởng gì? | RPO/RTO, copies, DR drill, key recovery |
| **Privacy/processing purpose** | Backup có được giữ/restore cho mục đích này? | Purpose, minimization, processing restrictions |
| **Data residency/transfer** | Backup được phép ở region/processor nào? | Placement policy, approved cloud/account |
| **Retention/disposition** | Giữ đến khi nào, hold nào đang áp? | Record rules, backup lifecycle, expiration |
| **Operational resilience** | Bị ransomware/xóa nhầm có còn bản an toàn? | Immutability, isolated copies, separation of duties |
| **Tenant isolation** | Một restore có thể chứa mấy tenant? | Split restore, access grants, scoped recovery |
| **Evidence quality** | Điều gì đã được xác minh và khi nào? | Inventory reconciliation, restore tests, control scans |

### 6.1. RPO/RTO không quyết định nhãn PII

**RPO (Recovery Point Objective)** là mục tiêu mức dữ liệu chấp nhận mất khi phục hồi; **RTO (Recovery Time Objective)** là mục tiêu thời gian đưa dịch vụ trở lại hoạt động. Một backup RESTRICTED không mặc định cần RPO “0” hay giữ lâu hơn. Những quyết định ấy phải dựa trên **business criticality và nghĩa vụ**, không chỉ mức nhạy cảm.

### 6.2. Thời hạn retention không nằm trong label

Một bản RESTRICTED của hồ sơ kiểm tra có thể cần xóa sớm khi hết mục đích, trong khi chứng từ CONFIDENTIAL có nghĩa vụ giữ dài hơn. **Classification chi phối cách bảo vệ**, còn retention cần **record class, purpose, anchor, luật/hợp đồng áp dụng và hold** đã được duyệt.

## 7. Quy trình xác định effective backup classification

Một luồng thực tế gồm nhiều điểm quyết định và kiểm chứng.

~~~mermaid
flowchart TD
    SOURCE[Source data catalog with versioned labels] --> INVENTORY[Resolve backup source sets and tenants]
    JOB[Backup job config and actual includes/excludes] --> INVENTORY
    INVENTORY --> SCOPE[Determine content scope and recovery dependencies]
    SCOPE --> MIX[Evaluate mixed categories and highest readable risk]
    MIX --> CAP[Validate compartment, IAM, encryption/key boundaries]
    CAP --> DECIDE{Classification evidence complete?}
    DECIDE -->|No| UNKNOWN[UNKNOWN: conservative protection and review]
    DECIDE -->|Yes| LABEL[Effective backup classification + category tags]
    LABEL --> MAP[Placement, IAM, keys, retention and restore obligations]
    MAP --> CREATE[(Create protected backup/recovery point)]
    CREATE --> VERIFY[Read back actual encryption, copy, region, content scope]
    VERIFY --> CATALOG[Versioned backup catalog and lineage]
    CATALOG --> DRIFT[Monitor drift: new fields, logs, tenants, copies]
    DRIFT --> SCOPE
~~~

### 7.1. Bước 1 — Xác minh data sources

Lấy sources từ **backup service và hạ tầng thực tế**, đối chiếu với data catalog. Một backup có thể bao gồm **các tables mới, WAL, hidden files hoặc object versions** ngoài bản thiết kế. Không dựa chỉ vào giao diện cấu hình job mà bỏ qua actual recovery chain.

### 7.2. Bước 2 — Tổng hợp classification và category

Gắn **tập category** và effective classification ở mức artifact/set. Với một snapshot có **RESTRICTED/identity_document và CONFIDENTIAL/personal_contact**, backup cần cơ chế bảo vệ tương xứng RESTRICTED khi hai loại cùng đọc được qua một quyền. Giữ category tags để policy không mất thông tin đặc thù, ví dụ authentication_secret cần xử lý riêng.

### 7.3. Bước 3 — Đánh giá khả năng cô lập

Kiểm tra:
- Có thật sự **separate datasets/partitions/backup artifacts** không?
- Restore của phần A có thể tình cờ truy cập phần B không?
- **KMS decrypt grants** có tách theo team/tenant/key domain không?
- Snapshot/key/metadata có bị copy qua cùng cross-account role không?
- Quyền admin/backup operator có **bypass controls** nào?
- Đường restore có cần data owner approval hoặc chỉ một service token?
- Encryption có **integrity/authentication** trong profile phù hợp không?

Nếu không đủ bằng chứng, áp bảo vệ bảo thủ và báo **UNKNOWN segmentation**, không cố tối ưu nhãn thấp.

### 7.4. Bước 4 — Ràng buộc policy với actual copy

Nhãn phải được gắn với **immutable backup ID, version, source snapshot time, content scope và key/region reference**. Thay đổi nhãn của source hôm nay không tự thay byte trong recovery point được tạo hôm qua.

### 7.5. Bước 5 — Kiểm tra drift định kỳ

Khi có **new table, new data category, new producer, new tenant, cache dump, storage replication hoặc thay retention**, cần phân loại lại những backup bị ảnh hưởng và **reconcile old copies**. Không dùng việc “job chạy thành công” thay cho classification evidence.

## 8. Khi backup trộn nhiều mức nhạy cảm

**Mixed-classification backup** là tình huống một artifact/set có các loại dữ liệu với yêu cầu bảo vệ khác nhau.

| Tình huống | Thiết kế cần xem xét |
| --- | --- |
| Full DB chứa PUBLIC và RESTRICTED | Bảo vệ theo mức cao nhất có thể đọc chung |
| Volume có DB + secrets/config | Xét RESTRICTED/authentication_secret và giảm secret có trong volume |
| Multi-tenant backup | Tenant scope, quyền restore, region và blast radius |
| Data lake snapshots | Table/column labels, query result cache, derived copies |
| Dev environment backup | Không vì tên DEV mà hạ nhãn production PII |
| SaaS backup export | Provider/tenant controls, retention và key domain |
| Incremental chain có record mới nhạy cảm | Đánh giá chain/restore point, không chỉ full base |
| Archive chứa file mã hóa mật khẩu | Không biết content thì **UNSCANNABLE**, cần review bảo thủ |

### 8.1. Vì sao “max label” có ích nhưng chưa đủ?

“Lấy nhãn cao nhất” là cách bảo thủ cho một file dump **không thể tách quyền đọc**. Nhưng hai backup sets độc lập trong cùng service có thể cần **nhãn và lifecycle khác nhau**, tránh lưu RESTRICTED lâu chỉ vì một artifact khác trong repository. Granularity có thể quyết định bằng chứng **separation + access + keys + restore paths**, không chỉ cấu trúc tên folder.

### 8.2. Nên tách backup set khi nào?

Nếu một backup trộn **ảnh giấy tờ ngắn hạn** với **chứng từ tài chính cần giữ dài**, cả hai có thể bị giữ đến ngày dài nhất vì snapshot không xóa một record được. Thiết kế tách **storage domains, backup jobs, encryption/key groups hoặc restore sets** có thể giúp giảm retention overhang và tránh xung đột disposition. Đánh giá trade-off về **transaction consistency, RPO, restore dependencies và chi phí vận hành**.

### 8.3. Nội dung không phân tích được

Backup encrypted bằng key không khả dụng, compressed archive lạ hoặc format proprietary có thể khiến scanner không đọc được. **Không thấy PII ≠ không có PII**. Dùng catalog nguồn, manifest, key/restore provenance và trạng thái **UNSCANNABLE/UNKNOWN**; không yêu cầu hạ nhãn để hệ thống backup chạy tiếp.

## 9. Inventory kiến trúc backup: primary, replica, DR và các bản sao khác

Một sơ đồ giúp nhận rõ ranh giới truy cập/di chuyển dữ liệu.

~~~mermaid
flowchart TD
    APP[Production apps, DB, object store] --> CAT[Source classification and record policies]
    APP --> BA[Primary backup job]
    CAT --> BA
    BA --> P[(Primary backup vault)]
    P --> X[(Cross-region / cross-account copy)]
    P --> I[(Immutable/isolated recovery copy)]
    P --> W[(Backup metadata and catalog)]
    X --> W
    I --> W
    P --> DR[Isolated restore environment]
    X --> DR
    I --> DR
    DR --> CHECK[Integrity, malware, label, erasure/ACL reconciliation]
    CHECK -->|PASS + authorized| SERVE[Approved restored service]
    CHECK -->|FAIL/UNKNOWN| HOLD[Quarantine/review, no serving]
    SERVE --> COPY[New caches, indexes, logs and downstream copies]
    COPY --> W
    W --> LIFE[Retention, hold, deletion and drift monitoring]
~~~

### 9.1. Đếm actual physical copies

Một job backup có thể tạo **full backup, incremental logs, snapshots, cross-region copy, replication, immutable offsite copy và restore test copy**. Chỉ ghi “một backup” trong inventory có thể bỏ sót phần lớn risk surface.

### 9.2. Không phải mọi replica là backup độc lập

Một **synchronous replica** có thể phản ánh xóa nhầm hoặc ransomware gần như ngay lập tức, không giúp khôi phục một mốc cũ. Một backup có **point-in-time recovery/immutability** có thể đáp ứng mục tiêu khác. Phân loại cả hai là data copies nhưng **recovery capability** phải đánh giá riêng.

### 9.3. Backups của secondary systems

Search, vector index, observability store, data warehouse và SaaS integrations có thể có backup riêng. Bản đã dẫn xuất không mặc nhiên PUBLIC. Catalog phải theo **source → derivative → backup của derivative**, tránh chỉ quản lý backup của primary DB.

## 10. Database backups: full, incremental, WAL và logical dumps

| Loại | Chứa gì | Rủi ro classification |
| --- | --- | --- |
| **Logical dump** | Schema, records, đôi khi grants/functions/metadata | Full raw rows, tenant mixing, plain exports |
| **Physical full backup** | Pages/files/metadata ở một thời điểm | Historical/deleted data và file-level scope |
| **Incremental/differential** | Các thay đổi kể từ mốc tham chiếu | Chain phụ thuộc, nhãn có thể thay theo dữ liệu mới |
| **WAL/binlog/CDC segments** | Thông tin ghi/đổi/xóa để replay | Có thể chứa before/after values, PII/secret |
| **Read replica snapshot** | Bản thứ cấp tại một thời điểm | Region, key và grants khác primary |
| **Data warehouse export** | Tập dữ liệu phục vụ phân tích | Kết quả join, nhóm nhỏ và cross-tenant exposure |

### 10.1. Một record đã xóa vẫn có thể còn trong backup cũ

Database primary không còn row nhưng **backup được tạo trước lúc xóa**, physical pages, transaction logs hoặc incremental chain có thể vẫn chứa nó. Classification của bản cũ phải dựa trên **nội dung tại thời điểm backup**, không hạ theo source hiện tại.

### 10.2. WAL/binlog retention cũng là lưu dữ liệu

Log phục vụ PITR có thể giữ **số điện thoại/giá trị cũ, SQL parameter hoặc ảnh chứng từ tùy hệ thống**, nên có quyền, encryption, copy và retention riêng. Không coi WAL “chỉ metadata”, và không công khai transaction logs để debug.

### 10.3. Backup DB có quyền rộng hơn user app

Một DB dump thường bỏ qua **row-level business authorization** vì nó chứa mọi row được backup. Vì vậy, **restore/grant backup** không được dựa chỉ trên policy của web app; yêu cầu dedicated recovery roles, access approval, isolation và masking/minimization khi dùng bản restore cho mục đích khác.

## 11. Object storage, file backups và object versioning

Một backup object có thể chứa **ảnh giấy tờ, PDF, DOCX, ZIP, audio/video, metadata EXIF, thumbnail, OCR và những object versions cũ**. Classification cần bao quát **body + metadata + version + storage tier + replication**.

### 11.1. Object version và delete marker

Với versioned storage, thao tác DELETE có thể chỉ tạo một **delete marker** làm object “biến mất” khỏi GET mặc định nhưng **noncurrent versions còn tồn tại**. Backup classification và deletion inventory phải xét **mọi version nằm trong restore scope**, không chỉ phiên bản hiện hành.

### 11.2. Metadata có thể chứa PII/secret

Tên file, object key, tag, custom metadata, EXIF/GPS, PDF XMP hoặc tài liệu lồng có thể tiết lộ dữ liệu. Đừng gắn label PUBLIC cho một encrypted ZIP chỉ dựa vào filename; cũng không dump full object paths vào logs và tickets.

### 11.3. Staging và snapshot tạm

Quarantine upload, temporary extraction, archive staging và re-encryption intermediate files là các **bản sao** có thể được backup vô tình. Hệ thống nên tránh backup staging nếu không có nhu cầu, hoặc áp classification/TTL/IAM tương xứng khi bắt buộc.

### 11.4. Signed URLs và quyền đọc

Một signed URL giúp truy cập tạm theo object/operation/time nhưng **bearer link có thể được chuyển tiếp**, và TTL của link không đồng nghĩa object đã xóa. Với backup RESTRICTED cần xem khả năng **authorized proxy, deny public access, KMS grants, download limits và audit**; tránh full signed URLs trong logs.

## 12. VM/disk snapshot, Kubernetes và môi trường runtime

Một disk/VM snapshot có thể chứa **nhiều dữ liệu hơn ứng dụng dự định**: filesystem temp, swap, logs, crash dump, SSH keys, environment secrets, databases, app caches và container volumes. Classification không thể dựa vào namespace name.

| Nguồn snapshot | Dữ liệu có thể xuất hiện | Bảo vệ cần xem xét |
| --- | --- | --- |
| VM boot disk | Config, logs, secrets, cached tokens | Image hygiene, keys, access và retention |
| Data disk | Database, files, WAL, deleted pages | Highest relevant category, key/recovery plan |
| Kubernetes PV | Workload files/DB state | Namespace/tenant identity, storage class, snapshot grants |
| Container layer/image | Config và secrets do build sai | Không đưa secrets vào image, scan registry |
| Temporary workspace | Dumps, export files, notebooks | Exclusion hoặc bounded cleanup |
| Memory snapshot | Plaintext, credentials, session data | Trường hợp nhạy cảm; hạn scope/rights |
| CI runner artifact | Test logs, screenshots, coverage, stack traces | Synthetic data và artifact TTL |
| VDI/desktop image | Local cache, profile files, downloads | Device/user data classes, location |

### 12.1. Snapshot block-level không biết data category

Một block snapshot có thể không thể phân tích theo field ngay lúc tạo. Cần **source mapping, application inventory, volume labels và periodic validated restore/inspection** trong môi trường an toàn. Không tự gán INTERNAL chỉ vì backup tool không có chức năng content classification.

### 12.2. Khuyến khích giảm dữ liệu trước khi snapshot

Đừng giữ **raw production dump trong /tmp**, crash dumps chứa secrets hay files xuất tạm rồi kỳ vọng backup classification xử lý mọi rủi ro. **Data minimization ở nguồn** giúp giảm độ nhạy và phạm vi bản sao dài hạn.

## 13. SaaS backups, external processors và địa điểm lưu thực tế

Backup có thể được tạo bởi **nhà cung cấp SaaS, CRM, ticketing, email, managed database, AI service hoặc bên cung cấp backup-as-a-service**, không chỉ do đội SRE trực tiếp vận hành.

### 13.1. Những câu hỏi bắt buộc với provider

- **Provider/entity và tenant** nào giữ bản, có subprocessor không?
- Họ sao lưu **payload, logs, attachments, model inputs, audit, search index** nào?
- Bản sao ở **region/country** nào, có cross-region DR không?
- Ai có **list/read/restore/export/decrypt** và cơ chế hỗ trợ khách?
- Classification của data source được **kế thừa/chuyển** thế nào?
- Có **encryption at rest/in transit**, key custody và KMS grants nào?
- Thời hạn giữ **active, deleted, backup, support snapshots** là gì?
- Khi khách yêu cầu xóa/correction, provider xử lý **backups và restore** thế nào?
- Có **certification/evidence** về cấu hình đúng tenant, không chỉ tính năng chung?
- Có cơ chế **data return/exit và verified disposition** khi chấm dứt hợp đồng không?

### 13.2. Approved domain khác approved tenant

Một nhà cung cấp được duyệt cho CRM không mặc nhiên được phép nhận **một snapshot toàn bộ hệ thống sản xuất** qua workspace cá nhân. Recipient policy cần xét **tenant/account, feature, purpose, data categories và retention**, không chỉ hostname.

### 13.3. Không tự suy luật từ tên mức nhãn

Nhãn RESTRICTED không tự buộc sao lưu tại một country cụ thể nếu chưa có nghĩa vụ/contract áp dụng được xác minh. Ngược lại dữ liệu nhãn INTERNAL có thể bị giới hạn nơi đặt bởi điều khoản hợp đồng. Privacy/Legal/Records xác định **residency và transfer conditions** theo trường hợp thực.

## 14. Encryption at rest: cơ chế bảo vệ, không phải thay nhãn

Encryption của backup giúp giảm nguy cơ đọc byte từ media hoặc repository trong những tình huống nhất định. Nhưng khi một recovery principal có **restore/decrypt grants**, dữ liệu có thể thành plaintext. **Confidentiality label của nội dung không được hạ do encryption**.

| Lớp bảo vệ | Bảo vệ chủ yếu | Không tự bảo đảm |
| --- | --- | --- |
| Storage-side encryption | Object/volume ciphertext theo dịch vụ | Người có quyền read/decrypt vẫn xem dữ liệu |
| Database TDE | Data files/pages theo DB engine | Logical dump, query result và API output |
| Backup-client encryption | Trước khi ghi lên repository | Key storage, plaintext temp, restore role |
| Envelope encryption | DEK cho payload, KEK bảo vệ DEK | Object/tenant/action authorization |
| TLS/mTLS | Data in transit giữa endpoints đáng tin | Payload sau khi đến bên nhận |
| AEAD/integrity | Phát hiện sửa ciphertext nếu dùng đúng | Nội dung nghiệp vụ đúng hay không |
| Immutable storage | Hạn sửa/xóa bản theo chính sách | Không ngăn đọc, copy hoặc sai mục đích |

### 14.1. KMS key policy và IAM đều cần đánh giá

Một backup có thể dùng key alias riêng nhưng cùng role được phép **decrypt mọi bản và copy cross-account**. Cần kiểm **principal → key grants → backup set → restore target**, kể cả emergency/admin paths. Một cột encrypted=true không có nghĩa least privilege đúng.

### 14.2. Key scope và tenant isolation

Tách DEK/KEK theo domain có thể giảm phạm vi sự cố nếu được triển khai đầy đủ; nhưng backup có **mixed-tenant plaintext** và operator có quyền tất cả keys vẫn cần được coi theo rủi ro tổng. Không đặt tin cậy vào alias/path name thay kiểm tra grants thật.

### 14.3. AEAD và metadata có xác thực

Nếu dùng encryption ở lớp ứng dụng, nên sử dụng **cryptographic profile/library được duyệt**, quản trị **nonce uniqueness, authentication tag, AAD/backup identity và key version**. Không tự xây thuật toán mã hóa vì backup quá lớn hoặc muốn tiết kiệm CPU. Backup chain integrity và key recovery phải được **test restore**, không chỉ check config.

## 15. DEK, KEK, key rotation, rewrap và restore dependencies

Backup có thể phải được phục hồi nhiều năm sau khi ứng dụng đã rotate key. Muốn vừa bảo vệ bí mật vừa bảo đảm restore, cần inventory **ciphertext ↔ DEK ↔ wrapped key ↔ KEK version ↔ KMS/backup key store**.

### 15.1. Các thao tác không giống nhau

| Thao tác | Tác dụng chính | Điều không được suy |
| --- | --- | --- |
| **Rotate KEK** | Đưa key version mới vào sử dụng | Ciphertext cũ tự dùng key mới |
| **Rewrap DEK** | Thay KEK bảo vệ DEK mà không thay plaintext | Backup không còn phụ thuộc old key ở mọi nơi |
| **Re-encrypt data** | Tạo ciphertext mới dưới key/cấu hình mới | Các old copies tự biến mất |
| **Disable key** | Hạn thao tác decrypt theo provider semantics | Key material đã bị hủy |
| **Schedule key deletion** | Lên lịch hủy key | Đã thực sự bị xóa trong thời gian chờ |
| **Destroy key material** | Có thể làm ciphertext không đọc được nếu key độc lập và không bản khác | Mọi plaintext/export đã bị xóa |
| **Revoke a role** | Ngăn identity đó decrypt mới | Dữ liệu đã phục hồi/download thu hồi được |

### 15.2. Không hủy key cũ quá sớm

Nếu một immutable backup cần old KEK để restore hợp lệ, hủy key ngay sau rotation có thể biến backup thành **không thể khôi phục**. Trước retirement, cần xem **backup chain, legal hold, retention deadline, DR drills, alternate key copies và recoverability requirements**.

### 15.3. Không giữ key cũ mãi mà không có mục đích

Giữ khả năng decrypt vô thời hạn cũng tạo risk. Key lifecycle phải gắn **mốc hết nhu cầu backup + hold + verified migration**, và có evidence cho việc key no longer referenced. Đừng dùng “backup có thể cần” như lý do giữ mọi key version không hạn định.

## 16. IAM và phân quyền thao tác trên backup

Một backup chứa raw records có thể vượt qua những giới hạn đọc mà ứng dụng đặt ở cấp hàng/trường. Vì vậy cần **separate identities và permissions** cho các hành động khác nhau, không gộp mọi quyền vào role “BackupAdmin”.

| Action | Quyền cần xem xét | Rủi ro nếu quá rộng |
| --- | --- | --- |
| Discover/list | Xem inventory và metadata safe refs | Lộ data map, tenant/secret-related paths |
| Start backup | Chạy job cho source được duyệt | Backup nhầm dataset ngoài purpose |
| Read/download artifact | Tiếp cận ciphertext hoặc payload sau giải mã | Bulk exfiltration qua full snapshot |
| Copy/cross-region | Tạo bản ở domain khác | Residency, unknown processor và key grant |
| Change label/metadata | Cập nhật effective classification | Hạ mức bảo vệ sai làm nới IAM |
| Restore to sandbox | Giải mã và tạo bản production data ở môi trường mới | Raw PII sang dev/test |
| Restore to production | Thay dữ liệu/khôi phục hệ thống thực | Hồi sinh record đã xóa và ACL cũ |
| Change retention | Rút ngắn/kéo dài thời hạn giữ | Xóa chứng cứ hoặc giữ dữ liệu quá hạn |
| Apply/release hold | Giữ/bỏ bảo tồn | Trái nghĩa vụ hoặc không disposition |
| Delete backup | Loại recovery point | Ransomware/insider xóa khả năng phục hồi |
| Manage keys | Cấp decrypt, rotate, retire | Người có quyền hạ tầng đọc mọi backup |
| Audit recovery | Xem metadata/verification | Không cần raw payload để kiểm soát |

### 16.1. Nguyên tắc bốn mắt và least privilege

Với các backup RESTRICTED hoặc shared multi-tenant, cân nhắc **separation of duties** giữa người vận hành job, người duyệt restore, người cấp quyền KMS và người phê duyệt xuất dữ liệu ra ngoài. Một SRE có thể cần restore infrastructure nhưng không cần **đọc trực tiếp ảnh giấy tờ/PII**. Cơ chế break-glass nếu cần phải có **scope, time limit, lý do, audit và review sau sử dụng**.

### 16.2. Thẩm quyền khôi phục không đồng nghĩa thẩm quyền tái sử dụng dữ liệu

Một bản restore để thử DR phải được dùng cho **approved recovery test**, không biến thành data source phục vụ BI/AI training hoặc debug tiện lợi. IAM trên restored database có thể cần **chặn normal users và external integrations** cho đến khi policy kiểm tra xong.

### 16.3. Đừng tin tag tự khai để cấp quyền decrypt

Nếu một restore request có thể tự khai label=INTERNAL hoặc recipient=approved, attacker có thể hạ policy. Classification và recipient phải đến từ **registry/version có thẩm quyền** và kiểm tra trên **đúng backup ID/recovery point**.

## 17. Backup classification điều khiển storage placement và copy policy

Quyết định **nơi được phép đặt backup** dựa trên nhãn/category kết hợp **purpose, tenant, residency, recovery need và processor**.

| Thuộc tính | Chính sách cần trả lời |
| --- | --- |
| Approved account/project | Ai vận hành và có quyền cấp thêm identities? |
| Approved region | Backup/cross-region copy có được đặt ở đó không? |
| Storage class/tier | Tier archive có cho phép retention và restore phù hợp? |
| Network path | Truyền qua private link, TLS/mTLS, hay đường có kiểm soát? |
| Key domain | Khi copy region có giữ/enforce key grant và integrity không? |
| Shared repository | Có trộn nhiều tenants/labels; ai có thể restore tất cả? |
| Offsite/air-gapped | Physical/logical isolation được kiểm chứng ra sao? |
| Immutable vault | Ai có thể đổi lock/retention, kể cả privileged admin? |
| Deletion workflow | Có xóa từng record/version được không? Nếu không, lịch residual? |
| Vendor/subprocessor | Có thẩm quyền, mục đích, hợp đồng, địa điểm và evidence? |
| Monitoring | Copies, retention, access/drift có được phát hiện? |

### 17.1. Cross-region không tự đạt compliance

Một bản ở region thứ hai có thể cải thiện resilience nhưng **vi phạm placement restriction** nếu chưa được duyệt hoặc cần xử lý pháp lý riêng. Không hứa “backup ở trong nước” chỉ vì primary DB ở đúng vùng; kiểm **actual backup vault, replicas, offsite copies, logs, key services và DR restore site**.

### 17.2. Data egress vẫn là sharing

Copy snapshot tới tài khoản bên ngoài hoặc export sang backup service mới là một **data transfer**, cần purpose và recipient approval. **Backup classification** phải được truyền cùng artifact, không chỉ sau khi bên nhận đã tải xong.

### 17.3. Không tự động sao chép toàn bộ backup set

Nếu chỉ có subset cần DR ở region khác, hãy xem **scope tối thiểu và khả năng selective restore**. Tuy nhiên phân mảnh không nên làm mất **consistency giữa các database** hoặc kéo dài RTO vượt nhu cầu; đánh giá trade-off với Product, SRE và Data owner.

## 18. Immutability, offline backup và ransomware

**Immutable/retention-locked backup** có thể giảm nguy cơ backup bị xóa hoặc sửa bởi ransomware/insider trong phạm vi cấu hình hỗ trợ. **Offline/air-gapped copy** có thể giảm một số đường tấn công mạng. Hai tính năng này bổ sung cho khả năng phục hồi, nhưng **không làm backup ít nhạy cảm hoặc tự tuân thủ quyền xóa dữ liệu**.

### 18.1. Phân biệt các loại bảo vệ

| Cơ chế | Mục tiêu | Giới hạn |
| --- | --- | --- |
| Object lock/immutability | Ngăn sửa/xóa version trong thời hạn | Có thể gây residual copies khó xóa từng record |
| Separate backup account | Giảm blast radius từ primary compromise | Shared IAM/KMS roles vẫn có thể nối quyền |
| Offline/air-gap | Hạn truy cập liên tục qua mạng | Restore cần bảo vệ media/transport và keys |
| Write-once media | Bảo vệ integrity trong khoảng thời gian | Không giải quyết oversharing khi phục hồi |
| MFA/delete approval | Hạn xóa backup trái phép | Không giảm sensitivity của content |
| Malware-safe isolated restore | Kiểm tra phục hồi mà chưa phát ra production | Scanner không phát hiện được mọi mã độc |
| Deduplicated backup | Giảm storage footprint | Shared blocks và reference graph phức tạp khi xóa |

### 18.2. Tính bất biến và retention có thể xung đột

Nếu snapshot immutable trộn **dữ liệu identity ngắn hạn** với **hồ sơ pháp lý phải giữ dài**, việc giữ cả snapshot dài có thể làm retention của identity kéo theo không cần thiết. Nên **thiết kế phân đoạn backup theo record class/purpose từ đầu** và chọn lock window trên cơ sở đã duyệt, không đặt một policy mặc định dài nhất cho mọi backup.

### 18.3. Không tự tắt immutability để xử lý một yêu cầu xóa

Một thao tác thay lock có thể phá khả năng khôi phục an toàn khi đang có tấn công hoặc trái hold. Data deletion cần **đánh giá nghĩa vụ, schedule, isolated access, restore safeguards**, cùng owner/risk acceptance cho residual copies. Không coi “hệ thống không hỗ trợ xóa sớm” là lý do giữ mọi bản vô hạn.

### 18.4. Bảo vệ chống ransomware không thay integrity checks

Một backup immutable **có thể đã được tạo sau khi nguồn nhiễm ransomware hoặc dữ liệu bị sửa**. Cần malware/integrity validation, recovery point selection, app consistency và **clean-room restore** trước khi production serve.

## 19. Retention của backup: rule khác nhãn và khác retention nguồn

**Backup retention** là lịch giữ recovery points/copies theo mục đích phục hồi và nghĩa vụ phù hợp. Nó có thể **khác retention của logical source records**, nhưng phải được thiết kế để không tự cho phép sử dụng lại dữ liệu đã hết mục đích.

### 19.1. Thành phần một retention rule

1. **Backup class**: full, incremental, PITR logs, archive, offsite vault.
2. **Source record classes** và mức nhạy cảm tại thời điểm tạo.
3. **Recovery purpose** và RPO/RTO tương ứng.
4. **Retention anchor**: create time, recovery point, business event hoặc quyết định được duyệt.
5. **Duration hoặc review condition** theo policy/contract, không tự suy số ngày pháp lý.
6. **Copy/region applicability**: primary, secondary, immutable, third-party.
7. **Immutability/hold constraints** có phạm vi.
8. **Expiry/disposition action** và xử lý manifest/shared chunks.
9. **Restore safeguards** đối với records đã delete/correct/restrict.
10. **Evidence owner, policy version và verification method**.

### 19.2. Ví dụ minh họa

Một nguồn chứa customer contact có thể cần xử lý dữ liệu khi đơn giao hoàn tất; backup khôi phục hệ thống có recovery points riêng theo chính sách. Điều đúng không phải xóa mọi backup tức thì mà là **có căn cứ giữ, hạn sử dụng, không dùng dữ liệu cũ cho purpose mới, kiểm xóa/correction khi restore và disposition backup theo lịch được duyệt**. Không tự tuyên bố đây là miễn trừ pháp lý; Privacy/Legal/Records quyết định nghĩa vụ áp dụng.

### 19.3. Retention của incremental chain

Nếu một restore point cần **full base + incrementals + logs**, không thể xóa base trước mà vẫn bảo đảm phục hồi các points sau. Lifecycle manager phải biết **dependency graph**; nếu muốn rút ngắn chain, cần synthetic full/compaction được xác minh rồi mới disposition phần cũ.

### 19.4. Deduplication và physical deletion

Một backup set hết hạn có thể chỉ xóa **manifest/reference**, trong khi blocks vẫn được tham chiếu từ set khác. Không khẳng định physical purge đã xảy ra trước khi storage garbage collection có evidence; đồng thời không xóa blocks còn cần cho restore point hợp lệ.

## 20. Legal hold, preservation và scope của backup

Có thể có nghĩa vụ **giữ một số record hoặc recovery points** vì điều tra/tranh chấp/records requirements. Hold phải có **thẩm quyền, phạm vi, mục đích, thời hạn review và quyền truy cập riêng**.

| Yếu tố | Yêu cầu |
| --- | --- |
| Hold reference | Safe ID, không nhét raw subject description vào tag |
| Authority | Người/đơn vị có thẩm quyền áp và gỡ |
| Data scope | Record classes, asset IDs, tenants, versions và timeframe |
| Preservation target | Backup artifact/set/chain nào thật sự chứa scope |
| Read restrictions | Hold không cấp quyền sử dụng hoặc xuất dữ liệu mới |
| Key dependencies | Key versions nào cần giữ để đọc chứng cứ hợp lệ |
| Expiry/review | Mốc review, release và action sau release |
| Evidence | Ai thay đổi hold, khi nào, scope được xác minh |
| Over-preservation | Tập data nào bị giữ rộng hơn scope, giảm thế nào |

### 20.1. Backup granularity ảnh hưởng khả năng giữ đúng phạm vi

Nếu chỉ có bản **full tenant snapshot**, giữ một record có thể kéo theo nhiều dữ liệu không liên quan. Khi đó cần ghi rõ **technical limitation, protection controls, review date và remediation plan**, không tự coi toàn bộ tenant đã có lý do giữ vô hạn.

### 20.2. Gỡ hold không tự phục hồi dữ liệu

Một record từng bị soft-delete trước hold sẽ **không tự trở lại ACTIVE** khi hold được gỡ. Cần đánh giá current retention/deletion state và tiến hành disposition đã bị trì hoãn trong phạm vi thích hợp.

### 20.3. Preservation không là permission để huấn luyện AI

Bản sao được giữ vì nghĩa vụ điều tra không mặc nhiên được khai thác cho analytics hoặc AI. Purpose của **recovery/preservation** khác **reuse/secondary processing**; recipient và quyền phải được duyệt riêng.

## 21. Data deletion và backup classification: xóa nguồn không xóa snapshot cũ

Một record bị xóa ở production có thể còn ở recovery point được tạo trước đó, log PITR, SaaS backup hoặc exports. **Backup classification cần giữ nguyên tính nhạy cảm của bản cũ** cho đến khi nó thực sự được disposition hoặc được biến đổi có kiểm chứng.

### 21.1. Phân biệt các trạng thái

| Trạng thái | Điều đã xảy ra | Điều chưa chắc |
| --- | --- | --- |
| SOURCE_SOFT_DELETED | Primary ngừng normal use theo policy | Payload đã hard-purged |
| SOURCE_PURGED | Nguồn đã xóa theo cơ chế của nó | Backup còn dữ liệu hay không |
| BACKUP_CONTAINS_HISTORICAL_COPY | Recovery point trước mốc xóa vẫn có raw record | Có được phép restore/use hay không |
| BACKUP_PROTECTED_PENDING_EXPIRY | Backup giữ theo policy, hạn quyền | Đã physical deletion |
| BACKUP_EXPIRED | Đến hạn disposition backup | Có thể còn locks/blocks/versions |
| BACKUP_DISPOSITION_PENDING | Đang xóa references/objects/key dependencies | Kết quả đã verified |
| BACKUP_DISPOSED_VERIFIED | Đã xác nhận xử lý trong scope định nghĩa | Mọi bản ngoài phạm vi đều không còn |
| RESIDUAL_COPY_DECLARED | Có copy còn vì hold/immutable/provider/unknown | Đã xóa hoàn tất mọi nơi |

### 21.2. Deletion ledger trước khi restore

Khi khôi phục snapshot từ trước mốc xóa, **không phục vụ ngay restored DB**. Phải đối chiếu **current deletion, correction, classification, consent/purpose restrictions và ACL** rồi xử lý dữ liệu cần hạn/xóa trước khi kết nối ứng dụng. Nếu deletion ledger không thể kiểm tra, recovery environment cần bị **quarantine** hoặc phục vụ theo mode hạn chế đã được duyệt.

### 21.3. Backup có thể còn nhưng không được tái sử dụng

Một backup được phép giữ tạm để phục hồi không tự cho phép **đưa những record đã xóa vào production use**, export sang BI, dùng làm test dataset hay training AI. Phân biệt **existence of protected backup** với **permission to process restored records**.

### 21.4. Không giả xóa mọi bản bằng lệnh revoke token

Hủy signed URL, thu hồi IAM hoặc disable key có thể ngăn một số đường đọc trong khi physical artifacts vẫn tồn tại. Báo trạng thái **access revoked, copy retained, key disabled/deletion pending** cụ thể, tránh ghi “all bytes removed”.

## 22. Crypto-erasure và giới hạn xóa backup bằng key destruction

**Cryptographic erasure** có thể làm ciphertext không thể giải mã nếu **tất cả key material thiết yếu** bị hủy trong một mô hình có độ hạt phù hợp và không có bản plaintext ngoài phạm vi. Nó không phải phím “xóa toàn bộ backup” chung.

### 22.1. Điều kiện trước khi xem xét

- Backup chain có **DEK/KEK riêng** cho record/dataset cần disposition không?
- Có **old key versions, wrapped DEK copies, imported key material, key backups** còn sử dụng?
- Những dữ liệu **hợp lệ khác** có phụ thuộc cùng key không?
- Có **plaintext exports, logs, restored DB, external copies** nào?
- KMS provider định nghĩa **disable, schedule deletion và actual destruction** ra sao?
- Backup đang bị **hold, immutable retention hoặc cần phục hồi theo nghĩa vụ**?
- Có bằng chứng cho **key scope, destroyed state và ciphertext inventory**?
- Có approval từ Data owner/Security/Records khi hủy không thể đảo ngược?

### 22.2. Phản ví dụ về key granularity

Một DEK chung bảo vệ backup của 40.000 tài khoản. Người dùng A yêu cầu erasure; hủy DEK làm **40.000 tài khoản không thể phục hồi**, trong khi raw export của A đã được gửi tới đối tác vẫn tồn tại. Đây **không phải xóa đúng scope**.

### 22.3. Rotation, rewrap, re-encryption khác erasure

- **Rotation** đưa key version mới vào dùng, không tự làm old backups không đọc được.
- **Rewrap** đổi wrapping key cho DEK, không xóa raw copies.
- **Re-encryption** tạo ciphertext mới, nhưng old ciphertext cần disposition.
- **Key destruction** chỉ hỗ trợ erasure khi dependencies và bản sao đã được xác minh.

Không xóa key cũ vì “chúng ta đã rotate” nếu DR restore còn cần nó; cũng không giữ key cũ vô thời hạn nếu mọi dữ liệu phụ thuộc đã hết mục đích.

## 23. Restore: biến backup nhạy cảm thành dữ liệu hoạt động trở lại

**Restore** không chỉ đọc backup; nó **tạo một bản dữ liệu mới** có thể được truy vấn, index, cache, export và chia sẻ tiếp. Một backup đã được phân loại và mã hóa đúng có thể trở nên rủi ro nếu phục hồi vào môi trường có **quyền rộng, logging raw hoặc không cập nhật erasure ledger**.

### 23.1. Quy trình restore an toàn

~~~mermaid
flowchart TD
    REQUEST[Restore request + approved purpose] --> AUTH[Authorize actor, backup set and target]
    AUTH --> LABEL[Resolve backup classification and actual categories]
    LABEL --> DOMAIN[Select isolated restore domain & key access]
    DOMAIN --> VERIFY[Verify chain, integrity and key dependencies]
    VERIFY --> INSPECT[Scan/check consistency and file safety]
    INSPECT --> LEDGER[Apply current deletion, correction, label and access ledger]
    LEDGER --> MIN[Suppress unneeded fields and new copies]
    MIN --> CHECK{Evidence and policy pass?}
    CHECK -->|No or unknown| QUARANTINE[Quarantine/review, no serving]
    CHECK -->|Yes| RELEASE[Controlled cutover or approved test access]
    RELEASE --> REGISTER[Register new DB, cache, index, logs, backup copies]
    REGISTER --> RETAIN[Retention and cleanup of restore environment]
~~~

### 23.2. Các trường hợp phục hồi khác nhau

| Restore purpose | Có thể cho gì? | Không được suy |
| --- | --- | --- |
| Production DR | Khôi phục dịch vụ được duyệt theo current policy | ACL/consent/deletion trong snapshot cũ vẫn hợp lệ |
| Integrity drill | Kiểm chain/records trong isolated environment | Được phép dùng raw data cho development |
| Point-in-time investigation | Chỉ phạm vi chứng cứ có authority | Mọi người có thể xem entire snapshot |
| Data migration | Chuyển schema/service có purpose hợp lệ | Được tạo bản export ngoài retention |
| Test/staging debugging | Ưu tiên synthetic/sanitized data | Backup production được restore tự do |
| Selective record recovery | Khôi phục tài sản theo yêu cầu được duyệt | Được restore record đã erasure hoặc không còn purpose |

### 23.3. Current policy thắng snapshot permission

Một snapshot có thể chứa user role, API tokens, labels và object permissions cũ. Trước serving cần **reconcile current identity/tenant/record authorization**, thu hồi credential cũ nếu cần, không phát dữ liệu dựa trên grant trong snapshot. Với restore vào vùng khác, phải đánh giá **residency và recipient**.

### 23.4. Backup metadata không chứng minh restore success

Một backup job báo SUCCESS có thể vẫn **thiếu incremental logs, mất key cũ, corrupt file, restore target không đủ quyền hoặc không đạt application consistency**. Cần thử restore thật trong scope được duyệt và verify các use cases nghiệp vụ tối thiểu.

## 24. Kiểm thử phục hồi, RPO/RTO và security cùng lúc

### 24.1. Không chỉ test đọc được một file

Một restore drill nên kiểm:

1. **Manifest và chain completeness**: base, increments, logs, object versions.
2. **Key access**: correct KMS domain, wrapped DEK và old versions.
3. **Integrity**: checksums/authentication tags, schema và row counts phù hợp.
4. **Application consistency**: transaction status, relations, event offset theo nghiệp vụ.
5. **Source classification**: labels/categories/version còn bảo vệ đúng sau restore.
6. **Authorization**: current principal, tenant/record scope và field projection.
7. **Erasure/correction**: deleted records không tự sống lại, corrected values được áp.
8. **Secrets**: tokens trong backup cũ không tự trở thành credentials hoạt động.
9. **Malware/ransomware safety**: isolated validation trước cutover.
10. **Location/recipient**: restored data đúng region/project/processor được duyệt.
11. **Logs/APM**: restore tooling không dump raw PII/secret vào trace.
12. **Temporary copies**: bản drill, extracted files và screenshots được dọn đúng thời hạn.
13. **RPO/RTO observed**: đo thực tế, không chỉ đọc tài liệu SLA.
14. **Evidence**: pass/fail/unknown, blockers và owner.

### 24.2. Recovery failure cũng là security risk

Một backup được khóa cực kỳ chặt nhưng **không ai có thể giải mã khi thảm họa** khiến tổ chức mất khả năng phục hồi. Cần cân bằng **least privilege và key continuity** qua tested break-glass/recovery flows, không nới IAM permanent để cho tiện.

### 24.3. Đúng RTO nhưng sai privacy vẫn là thất bại

Nếu restore hoàn tất nhanh nhưng đưa trở lại **PII đã xóa hoặc revoked access**, DR kết quả chưa thể gọi là PASS toàn diện. Nên báo riêng **recovery functional outcome**, **security/privacy conformity** và **residual exceptions**.

## 25. Drift và thay đổi nhãn sau khi backup đã tạo

Nguồn dữ liệu có thể đổi **classification, schema, retention, owner, region và purpose** theo thời gian. Một backup artifact đã tạo không tự cập nhật bytes hoặc policy.

### 25.1. Những tình huống phải đánh giá lại

| Thay đổi | Tác động đến backup |
| --- | --- |
| Cột mới chứa PII | Incremental/full backup mới có category khác |
| File ảnh giấy tờ xuất hiện trong bucket INTERNAL | Tăng effective backup label hoặc tách domain |
| Dataset được hạ nhãn sau redaction | Old backups có raw data vẫn phải bảo vệ theo nội dung cũ |
| Tenant mới vào shared DB | Snapshot chuyển multi-tenant; blast radius tăng |
| KMS grants được mở rộng | Segmentation trước kia có thể không còn thật |
| Cross-region replica mới | Residency/processor/retention thay đổi |
| Thay source retention rule | Old backup copies cần review disposition |
| Erasure request được xử lý | Restore phải áp ledger, backup historical copy vẫn được đánh giá |
| Bật snapshots cho logs/AI | Sinh copy thuộc data category nhạy cảm mới |
| Thay object versioning/dedup | Copy graph và deletion semantics thay đổi |
| Vendor SaaS đổi backup config | Retention và location cần evidence mới |
| OS/container backup thêm secrets | Backup classification và secret governance cần cập nhật |

### 25.2. Label propagation có version

Nhãn backup cần lưu **source classification version, assessed_at, artifact version và reason**. Một source vừa đổi nhãn không đủ để tự đánh dấu mọi old backup là đã được xử lý đúng. **Reclassification job** phải đối chiếu content scope và historical state.

### 25.3. Không tự hạ nhãn backup cũ

Nếu database production đã loại số định danh, backup 6 tháng trước có thể **vẫn chứa số định danh**. Không hạ backup cũ theo nhãn mới trừ khi có **transform/re-encryption/segregation** được kiểm chứng hoặc artifact đã disposition.

### 25.4. Detect drift bằng multiple sources

Dùng **catalog metadata, infrastructure inventory, backup manifests, IAM/KMS policy observations, file/content samples có thẩm quyền và restore tests**. Scanner thấy “no PII” không chứng minh file không có PII do giới hạn parser/OCR/encryption; ghi confidence/coverage.

## 26. Content inspection, sampled verification và quyền riêng tư

Backup classification có thể kết hợp **source metadata** với **content inspection theo phạm vi được cho phép** để phát hiện nhãn sai, hidden secrets, archive nội dung hỗn hợp. Tuy nhiên scanner có thể tạo **bản plaintext tạm, index, OCR và logs**, tăng rủi ro mới.

### 26.1. Quy tắc thiết kế scanner

- Ưu tiên **manifest/source-catalog evidence** khi có độ tin cậy đủ; scan bổ sung để tìm outliers.
- Khi cần scan nội dung, dùng **isolated authorized environment**, không phục hồi vào dev laptop.
- Hạn **CPU/memory/time, archive depth, file count, decompress size** và parser attack surface.
- Với backup mã hóa không có quyền giải mã, không bypass IAM để scan cho đủ KPI; dùng review có thẩm quyền.
- Không lưu **raw matched text, plaintext secret, full filenames chứa PII** trong findings mặc định.
- Đánh dấu **UNSCANNABLE/LOW_CONFIDENCE** riêng với PASS.
- Dùng **synthetic data** cho test detector; không đưa raw production backup vào SaaS “AI classifier” chưa duyệt.
- OCR/text extraction có **lifecycle và delete controls** riêng.
- Bảo vệ fingerprint/index vì vẫn có thể cho phép liên kết tới record/cá nhân.
- Không kết luận “backup sạch” chỉ dựa trên số regex matches bằng 0.

### 26.2. False positives và false negatives

Một dãy số trùng pattern định danh không chắc là định danh thật; một ảnh có giấy tờ nhưng OCR sai có thể không bị detector flag. Với classification rủi ro cao, kết hợp **provenance, category registry, known source schema, scanner confidence và human review có scope**.

### 26.3. Reviewer có cần xem raw backup không?

Trong nhiều trường hợp reviewer chỉ cần **tên data category, backup set ID, policy conflicts, size/regions/key grants và confidence**; quyền xem raw phải được cấp riêng theo vụ việc, không cung cấp restore toàn bộ production để “duyệt nhãn”.

## 27. Test/staging và copy phục vụ development

Một hành vi rủi ro là restore **production backup vào staging/dev** vì dễ debug. Backup classification phải theo nguồn và content, **không tự giảm mức nhạy cảm khi đổi environment**.

### 27.1. Thứ tự ưu tiên dữ liệu thử nghiệm

1. **Synthetic fixtures** đúng schema và edge cases.
2. **Generated pseudonymous data** có đánh giá liên kết và purpose.
3. **Approved de-identified/sanitized dataset** đã được xác minh output thực.
4. **Production backup exception** chỉ khi thật sự cần và có owner, duration, equivalent controls, minimization và cleanup.

### 27.2. Môi trường restore tạm vẫn cần inventory

Khi tạo database restored, temp object, query result cache, search index, notebooks và bug screenshots, đó là **new copies**. Phải đăng ký owner/purpose, label, IAM, region, retention và disposition; cleanup chỉ chạy DELETE database mà bỏ video/log vẫn còn raw data.

### 27.3. Redaction không tự biến thành anonymization

Che email bằng dấu sao, hash số điện thoại hoặc thay tên bằng token có thể vẫn cho phép re-identification khi ghép nguồn. Hãy **đánh giá output thực, metadata, hidden content và linkability** trước khi cho phép snapshot đã sanitize vào môi trường nhãn thấp.

## 28. Policy-as-code cho Backup classification

YAML sau chỉ là **mẫu minh họa policy registry nội bộ**, không phải cú pháp có thể nạp nguyên vẹn vào một sản phẩm cloud/backup cụ thể. Các giá trị approved/reviewed chỉ là **references giả định**; cần owner và bản phê duyệt thực trước production.

~~~yaml
policy_id: classification-backup-coverage-v3
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Backup và bản sao
topic: Backup classification
policy_version: 3
state: APPROVED_POLICY
owner: security-data-governance

sources_of_truth:
  source_catalog: trusted-effective-labels-and-categories
  asset_owner: approved-data-owner-registry
  backup_inventory: verified-backup-job-and-artifact-registry
  purpose: approved-recovery-purpose-registry
  retention: reviewed-record-and-backup-retention-registry
  legal_hold: authorized-scoped-hold-registry
  recipient: approved-processor-tenant-and-region-registry

classification:
  labels:
    - PUBLIC
    - INTERNAL
    - CONFIDENTIAL
    - RESTRICTED
    - UNKNOWN
  unlabeled_source: UNKNOWN_RESTRICTIVE_REVIEW
  unreadable_content: UNKNOWN_UNSCANNABLE
  mixed_unsegmented_backup: PROTECT_AT_HIGHEST_EFFECTIVE_SENSITIVITY
  protected_segments_may_be_classified_individually:
    require:
      - independent_access_enforcement
      - scoped_kms_decrypt_grants
      - isolated_restore_paths
      - demonstrated_content_boundaries
      - classification_evidence_per_segment
  client_claimed_label: IGNORE
  category_specific_controls:
    authentication_secret:
      require_secret_manager_or_approved_vault_workflow: true
      prohibited_in_raw_logs_and_test_copies: true
    identity_document:
      restrict_original_restore: true
      derived_ocr_thumbnails_in_scope: true

backup_artifact:
  manifest_required:
    - safe_backup_set_ref
    - immutable_recovery_point_ref
    - source_asset_refs
    - source_label_versions
    - effective_classification
    - category_tags
    - tenant_scope
    - approved_recovery_purpose
    - approved_storage_domain_and_region
    - actual_key_domain_and_versions
    - backup_chain_dependencies
    - retention_rule_ref
    - hold_refs
    - copy_destinations
    - verification_timestamp
  no_raw_pii_in_manifest: true

controls:
  create:
    require:
      - verified_source_scope
      - approved_necessity_and_purpose
      - authorized_backup_principal
      - storage_and_key_policy
      - bounded_copy_inventory
  copy:
    require:
      - destination_account_tenant_region_approval
      - effective_label_and_category_propagation
      - key_and_grant_review
      - recipient_retention_disposition
  restore:
    require:
      - separate_authorization_for_restore
      - isolated_recovery_environment
      - verified_chain_and_key_dependencies
      - integrity_and_application_consistency
      - current_deletion_correction_label_acl_reconciliation
      - no_unapproved_secondary_processing
      - register_new_restored_copies
  delete:
    require:
      - authoritative_retention_and_anchor
      - scoped_hold_check
      - backup_chain_dependency_check
      - version_and_immutability_semantics
      - deletion_or_residual_copy_evidence

defaults:
  unverified_classification: PROTECT_CONSERVATIVELY_AND_REVIEW
  unknown_recipient_or_region: BLOCK_NEW_COPY
  missing_kms_evidence: NO_UNAPPROVED_RESTORE
  missing_deletion_ledger_on_restore: QUARANTINE
  scanner_failed: DO_NOT_MARK_CLEAN
  provider_ack_only: PENDING_NOT_VERIFIED
  immutable_backup_expiry_blocked: DECLARE_RESIDUAL_AND_ESCALATE

lifecycle:
  purpose_limited_use: true
  legal_hold_scoped: true
  backup_retention_rule_separate_from_label: true
  backup_chain_dependency_graph: true
  key_retirement_requires_restore_dependency_review: true
  restore_reapplies_current_erasure_and_acl: true
  expired_orphan_restore_copy_cleanup: true

audit:
  allowed:
    - safe_backup_set_and_asset_refs
    - effective_label_and_category_tags
    - policy_and_label_versions
    - actual_key_and_region_refs
    - decision_reason_code
    - restore_drill_result
    - copy_and_deletion_evidence_refs
  prohibited:
    - raw_backup_payload
    - plaintext_dek
    - raw_authentication_secret
    - full_unredacted_document
    - full_presigned_url

review_triggers:
  - new_data_category_or_field
  - new_tenant_or_backup_job
  - changed_source_label_or_purpose
  - changed_copies_regions_processors
  - changed_kms_grants_or_key_versions
  - new_snapshot_type_or_dedup_chain
  - retention_hold_or_erasure_change
  - restore_drill_or_security_incident
~~~

### 28.1. YAML là policy intent, không phải attestation

Rule **mixed_unsegmented_backup: PROTECT_AT_HIGHEST_EFFECTIVE_SENSITIVITY** phải được chuyển thành **IAM, KMS, actual encryption, storage placement, network controls, retention và restore approval**. Không coi flag protected=true là chứng minh trên mọi object version.

### 28.2. POLICY_APPROVED khác CONTROLS_APPLIED

Nên ghi các trạng thái: **CLASSIFICATION_ASSESSED, BACKUP_SET_CREATED, COPY_RECONCILED, KEYS_VERIFIED, RESTORE_TESTED, RETENTION_APPLIED, DELETION_VERIFIED**. Một policy YAML approved chưa bảo đảm mọi backup lịch sử tuân thủ.

### 28.3. Quy tắc exception phải hẹp

Exception cho backup legacy cần **backup IDs/region/tenant scope, owner, reason, approver, expiry/review và compensating controls**. Không cho exception tự bỏ nghĩa vụ bắt buộc hoặc lan sang mọi backup mới.

## 29. Pseudocode: tính nhãn hiệu lực và kiểm soát tạo backup

Đoạn Python-like dưới đây là **mã giả để học**, không kết nối hệ thống thật. Nó nhấn mạnh cách **lấy dữ liệu nguồn có thẩm quyền, tổng hợp phạm vi thực, xử lý UNKNOWN/mixed sources và kiểm tra điểm đến trước khi tạo bản sao**.

~~~python
# Ví dụ một taxonomy được tổ chức phê duyệt:
LABEL_RANK = {
    "PUBLIC": 0,
    "INTERNAL": 1,
    "CONFIDENTIAL": 2,
    "RESTRICTED": 3,
}


def classify_backup_set(job_ref, services):
    job = services.backup_jobs.actual_config(job_ref)
    if job is None or not job.enabled:
        return {"decision": "DENY", "reason": "unknown_job"}

    # Không dựa vào tên folder hoặc nhãn do request client tự khai.
    sources = services.discovery.actual_included_sources(job)
    if not sources or not services.discovery.scope_is_complete(sources, job):
        return {"decision": "REVIEW", "reason": "incomplete_source_scope"}

    labels = []
    categories = set()
    tenants = set()
    lineage = []

    for source in sources:
        asset = services.catalog.resolve_verified_asset(source)
        if asset is None:
            return {"decision": "REVIEW", "reason": "uncatalogued_source"}

        label = services.classification.effective_at(
            asset.safe_ref, job.recovery_point_time
        )
        if label is None or label.name not in LABEL_RANK:
            return {"decision": "REVIEW", "reason": "unknown_label"}

        labels.append(label.name)
        categories.update(asset.category_tags)
        tenants.update(asset.tenant_scope_refs)
        lineage.append(asset.safe_ref)

    # Mặc định bảo thủ khi cả set có thể được đọc bằng cùng quyền.
    highest = max(labels, key=lambda name: LABEL_RANK[name])

    if services.segmentation.verified_independent_compartments(job):
        # Trường hợp đặc biệt: phân loại từng compartment riêng.
        return services.segmentation.classify_each_compartment(
            job, sources, categories, tenants
        )

    return {
        "decision": "CLASSIFIED",
        "effective_label": highest,
        "category_tags": sorted(categories),
        "tenant_scope_count": len(tenants),
        "source_refs": lineage,
        "segmentation": "MIXED_OR_UNSEGMENTED",
        "assessment_policy_version": services.policies.active_version(),
    }


def authorize_backup_creation(job_ref, target_ref, services):
    assessment = classify_backup_set(job_ref, services)
    if assessment["decision"] != "CLASSIFIED":
        return {"decision": "REVIEW_REQUIRED", "safe_reason": assessment["reason"]}

    destination = services.recipients.verified_storage_target(target_ref)
    if destination is None:
        return {"decision": "DENY", "safe_reason": "unknown_destination"}

    if not services.backup_policy.permits(
        target=destination,
        label=assessment["effective_label"],
        categories=assessment["category_tags"],
        source_refs=assessment["source_refs"],
        purpose="approved_recovery",
    ):
        return {"decision": "DENY", "safe_reason": "policy_scope"}

    if not services.key_policy.actual_grants_verified(destination):
        return {"decision": "REVIEW_REQUIRED", "safe_reason": "key_evidence"}

    return {
        "decision": "ALLOW_CREATE_BACKUP",
        "assessment": assessment,
        "target_safe_ref": destination.safe_ref,
        "required_evidence": ["manifest", "key_versions", "actual_copies"],
    }
~~~

### 29.1. Vì sao không tính nhãn từ phần trăm RESTRICTED?

Nếu 99,9% records PUBLIC nhưng 0,1% chứa authentication secrets, một restore principal có thể đọc **toàn bộ** và tiết lộ secrets. Không thể coi bản backup là PUBLIC nhờ tỷ lệ trung bình. Nếu dữ liệu được **tách thật sự** và quyền đọc có ranh giới riêng, đánh giá theo compartment có bằng chứng.

### 29.2. UNKNOWN không phải nhãn thấp

Mã giả trả REVIEW khi nguồn không có nhãn/categorization đủ tin cậy; trong vận hành thực tế có thể cho phép **tạo bản sao vào quarantine bảo thủ** để tránh mất khả năng phục hồi nếu policy đã duyệt đường đó. Không tự bỏ qua job như lỗi kỹ thuật không có owner, và không coi unknown bằng PUBLIC.

### 29.3. Không tin scan result một mình

Ngay cả khi scanner có kết quả “sạch”, phải xét **source content scope, hidden data, old versions, labels và parser limitations**. Hạn quyền và key grants phải dựa vào **đúng backup artifact/recovery point**, không dùng một cờ chung của job trong năm trước.

## 30. Pseudocode: kiểm soát restore theo backup classification

Mã giả tiếp theo minh họa **authorization riêng cho restore**, điều kiện vùng cô lập và đối chiếu **deletion/correction/ACL hiện tại** trước khi mở phục vụ.

~~~python
def request_classified_restore(actor, backup_ref, target_ref, reason, services):
    identity = services.identity.require_authenticated(actor)
    backup = services.backup_catalog.load_verified_artifact(backup_ref)
    target = services.targets.load_approved_restore_environment(target_ref)

    if backup is None or target is None:
        return {"decision": "DENY", "reason": "resource_unavailable"}

    if not services.authorization.can_restore(
        identity, backup, target, reason
    ):
        return {"decision": "DENY", "reason": "no_restore_authority"}

    label = services.classification.effective_for_backup_version(
        backup.safe_ref, backup.version
    )
    if label is None or not services.targets.meets_label_policy(target, label):
        return {"decision": "REVIEW", "reason": "classification_or_target"}

    if not services.recipient_policy.approved_restore_purpose(
        backup, target, reason
    ):
        return {"decision": "DENY", "reason": "purpose_or_location"}

    if not services.keys.dependencies_and_grants_verified(backup, target):
        return {"decision": "REVIEW", "reason": "key_dependency"}

    # Restore trước hết vào environment cách ly, không mở production traffic.
    run = services.restore.create_isolated_run(
        backup_ref=backup.safe_ref,
        backup_version=backup.version,
        target_ref=target.safe_ref,
        actor_ref=identity.safe_ref,
        classification=label,
        no_external_serving=True,
    )
    services.audit.metadata_only("restore_approved_for_isolation", run.safe_ref)
    return {"decision": "ISOLATED_RESTORE_ONLY", "run_ref": run.safe_ref}


def release_restored_data(run_ref, services):
    run = services.restore.current_run(run_ref)
    if run is None or not services.restore.completed_with_integrity(run):
        return {"decision": "QUARANTINE", "reason": "restore_incomplete"}

    if not services.security.validate_clean_restore(run):
        return {"decision": "QUARANTINE", "reason": "safety_validation"}

    # Mốc xóa/sửa/quyền phải là hiện hành, không dùng snapshot ledger cũ.
    ledger = services.lifecycle.current_authoritative_ledger(run.source_scope)
    if ledger is None or not services.lifecycle.reconcile_restored_copy(run, ledger):
        return {"decision": "QUARANTINE", "reason": "erasure_or_acl_unknown"}

    if not services.authorization.current_target_policy_passes(run):
        return {"decision": "QUARANTINE", "reason": "new_copy_not_authorized"}

    services.catalog.register_new_derived_restore_copies(run)
    services.restore.release_only_authorized_target(run.safe_ref)
    services.audit.metadata_only("restore_released", run.safe_ref)
    return {"decision": "RELEASED_IN_APPROVED_SCOPE"}
~~~

### 30.1. Production implementation còn gì?

- **TOCTOU/races:** classification, hold, deletion, principal rights và target posture có thể đổi giữa approval và release; cần version binding và revalidation sát điểm mở traffic.
- **Distributed consistency:** dữ liệu phục hồi có thể tạo nhiều DB/index/cache; không thể dùng một giao dịch SQL cho mọi external resources.
- **Data quality:** một backup có integrity hash đúng vẫn có thể chứa record nghiệp vụ sai hoặc ransomware đã được ghi từ trước.
- **Sensitive logs:** restore command, SQL errors, object URLs, debug dumps và alert samples có thể tự tạo raw copies.
- **Access environment:** một sandbox không public chưa chắc có đủ host-level isolation, approved region hoặc key grants hẹp.
- **Cleanup:** xóa tài nguyên restore tạm, temp files, query caches, malware scan products và test screenshots sau drill.
- **Holds/retention:** không xóa bảo tồn hợp lệ hoặc hủy key làm backup còn phải giữ không phục hồi được.

## 31. Manifest và evidence mẫu

Một backup manifest nên chứa **thông tin đủ để kiểm soát, không nhét raw PII/secret**. Ví dụ JSON sau chỉ minh họa **structured metadata**, không phải output của provider thật.

~~~json
{
  "backup_set_ref": "bk-set-72",
  "recovery_point_ref": "rp-204",
  "backup_type": "incremental-chain",
  "source_refs": ["customer-db-safe-ref", "evidence-objects-safe-ref"],
  "content_scope_version": "scope-v8",
  "classification": {
    "effective_label": "RESTRICTED",
    "source_label_versions": ["catalog-v12", "catalog-v19"],
    "categories": ["personal_contact", "identity_document"],
    "tenant_scope": "mixed-tenant",
    "segmentation_verified": false,
    "confidence": "source-catalog-and-restore-review"
  },
  "security": {
    "encrypted_at_rest_verified": true,
    "key_domain_ref": "restricted-recovery-key-domain",
    "key_version_inventory_ref": "keydep-72",
    "read_permission_ref": "approved-backup-read-policy"
  },
  "copy_scope": {
    "primary_location_ref": "approved-primary-recovery-vault",
    "secondary_location_ref": "approved-secondary-vault",
    "unverified_locations": 0
  },
  "lifecycle": {
    "purpose_ref": "approved-business-continuity",
    "retention_rule_ref": "reviewed-recovery-retention",
    "legal_hold_status": "none-verified-at-assessment",
    "source_deletion_ledger_ref": "lifecycle-ledger-current"
  },
  "verification": {
    "assessment_ref": "backup-assessment-204",
    "restore_test_result": "PASSED_WITH_CURRENT_POLICY_RECONCILIATION",
    "copy_inventory_result": "PASS",
    "evidence_freshness": "CURRENT_AT_REVIEW_TIME"
  }
}
~~~

### 31.1. Không đưa timestamps/địa điểm không có bằng chứng

Trong production, các trường **restore_test_result, unverified_locations, encrypted_at_rest_verified** phải được lấy từ **kiểm tra thực tế của đúng backup version và thời điểm**. Không tạo trạng thái PASS bằng cách lấy default của nhà cung cấp hoặc sao chép kết quả backup set khác.

### 31.2. Manifest có thể nhạy cảm

Ngay cả JSON metadata không chứa số điện thoại, nó vẫn hé lộ **có dữ liệu identity_document, kiểu hạ tầng, key dependency và recovery vault**. Manifest cần **IAM, audit và retention** phù hợp; không công bố cho tất cả nhân viên.

### 31.3. Evidence nên phân biệt các lớp

**POLICY_CONFIGURED, ACTUAL_CONFIGURATION_VERIFIED, CONTENT_SCOPE_VERIFIED, RESTORE_TESTED, DELETION_RECONCILED và RECIPIENT_CONFIRMED** là các chứng cứ khác nhau. Một bản mã hóa thành công chưa chứng minh restore pass; một restore pass chưa chứng minh đã xử lý historical erasure.

## 32. Threat model: vì sao backup classification sai gây hại?

| Mối đe dọa/sai lệch | Kịch bản | Control |
| --- | --- | --- |
| **Underclassification** | Snapshot có giấy tờ nhưng gắn INTERNAL | Source+content category propagation, conservative handling |
| **Mixed-tenant exfiltration** | Một role giải mã backup của mọi tenant | IAM/key segmentation, restore scope |
| **Backup read escalation** | DBA có quyền direct full dump ngoài nhiệm vụ | Separation of duties và approval |
| **Copy to unapproved region** | Cross-region job bật mặc định | Destination/transfer approval |
| **Unmanaged vendor backup** | Sao lưu sang tài khoản cá nhân/SaaS | Recipient/tenant inventory và DLP controls |
| **Plaintext temporary dump** | Backup agent để file ở /tmp | Minimize temp, permissions và cleanup |
| **Metadata leakage** | File name/object key chứa customer PII | Safe refs, metadata allowlist |
| **Key sprawl** | Wrapped DEK/key backups không kiểm soát | Key dependencies, grants và lifecycle |
| **Key destruction too early** | Backup còn phải giữ nhưng old KEK bị hủy | Key retirement review và restore drill |
| **Excessive immutability** | Raw PII bị giữ không cần do lock quá dài | Class/purpose-specific backup grouping |
| **Ransomware backup deletion** | Attacker xóa primary và recovery vault | Isolated/immutable copy, privileged access |
| **Immutable contaminated backup** | Backup của dữ liệu đã nhiễm mã độc | Isolated validation, restore point selection |
| **Backup poisoning** | Khôi phục snapshot bị sửa | Integrity/authentication và chain verification |
| **Restore resurrection** | Hồi sinh record đã disposition | Current deletion/correction ledger |
| **Stale ACL** | Role cũ từ snapshot được phục hồi | Current identity/authorization reapplication |
| **Test-data leak** | Production backup phục hồi lên staging | Synthetic default, special approval/cleanup |
| **Hidden derived copies** | Search/vector/log backups bị bỏ khỏi inventory | Source-to-copy lineage và discovery |
| **Misleading delete proof** | Expired manifest còn dedup shared blocks | Dependency/GC verification |
| **Unknown encrypted archive** | Scanner đọc không được và gắn PASS | UNSCANNABLE/REVIEW |
| **Legal hold scope inflation** | Một hồ sơ giữ cả multi-tenant snapshot quá lâu | Scoped preservation, segmentation/expiry plan |
| **Backup chain gap** | Incremental thiếu base hoặc old logs | Restore test và dependency validation |
| **Credential reuse** | Token trong snapshot được khôi phục và vẫn active | Revoke/rotate plus restore secret validation |
| **Wrong label on copied artifact** | Cross-region copy mất metadata label | Copy reclassification/evidence |
| **Observability duplications** | Scanner log full matched PII | Metadata-only audit and temp cleanup |
| **Improper backup minimization** | Snapshot gồm cả debug dumps không cần | Source exclusions/data contract review |

### 32.1. Ưu tiên theo rủi ro thật

Không chấm mọi thiếu sót như nhau. Một full-tenant RESTRICTED backup readable bởi principal ngoài quyền, một DR copy thiếu key phục hồi hoặc backup có chứa credentials sống cần ưu tiên theo **exposure, exploitability, blast radius, recovery impact và nghĩa vụ**. Một missing label của bản test synthetic có thể xử lý qua luồng khác, nhưng vẫn cần evidence.

## 33. Negative tests và positive tests cho Backup classification

| Test | Kỳ vọng |
| --- | --- |
| Snapshot chứa RESTRICTED nhưng tag INTERNAL | Effective label không được hạ |
| Backup mới chứa field PII không có trong catalog | UNKNOWN/REVIEW và phát hiện drift |
| Client tự khai backup_label=PUBLIC | Không tin client metadata |
| Full backup mixed CONFIDENTIAL + RESTRICTED | Bảo vệ theo mức cao nhất khi không tách được |
| Phân tách theo folder nhưng KMS role chung decrypt tất cả | Không xác nhận independent segmentation |
| Một key alias riêng nhưng grants wildcard | Fail key-scope verification |
| Cross-tenant snapshot được chia sẻ với user một tenant | DENY direct read/restore |
| Copy sang region chưa được duyệt | BLOCK/REVIEW dù encrypted |
| Copy sang SaaS personal tenant | BLOCK/REVIEW dù hostname vendor có hợp đồng |
| Backup source label vừa giảm sau sanitization | Old artifact vẫn giữ label phù hợp content cũ |
| Backup job thêm table mới | Reassessment bắt buộc |
| Backup unscannable vì encrypted archive | Không auto-clean/auto-PUBLIC |
| Regex detector thấy 0 matches | Không suy dữ liệu không nhạy cảm |
| Snapshot object version cũ không có encryption profile mới | Actual-version check phát hiện |
| Default bucket encryption bật | Không tự mark toàn history encrypted |
| Backup scanner lưu raw match trong alert | Privacy test FAIL |
| Temporary restore dump nằm trong /tmp không hạn quyền | FAIL; cleanup/encryption/IAM |
| Backup manifest ghi full customer names trong filenames | Metadata minimization FAIL |
| Backup job success nhưng thiếu incremental | Restore drill FAIL |
| Restore thiếu old KEK | Không mark recoverable |
| Key rotate thành công | Không coi old backup đã tự re-encrypt |
| Key destroy khi record đang hold | Chặn irreversible action |
| KMS decrypt granted cho broad admin | Least privilege review FAIL |
| Ransomware xóa backup copy cùng role với production | Separation/immutability resilience test FAIL |
| Snapshot immutable nhưng chứa malware | Isolated validation chặn release |
| Recovered DB có deleted records từ trước deletion | Reapply current erasure ledger |
| Restored DB có stale ACL/admin grants | Không cho serve trước current policy |
| DR restore vào không đúng data residency region | DENY/REVIEW |
| Recovery test tạo new copy nhưng không đăng ký catalog | Copy inventory reconciliation FAIL |
| Restore production vào staging không approval | DENY, synthetic default |
| Content redacted nhưng hidden PDF text chưa xóa | Derived backup vẫn nhạy cảm |
| OCR/transcript có PII nhưng source backup bị giảm nhãn | Derived classification test FAIL |
| Data warehouse backup không thuộc inventory | Coverage UNKNOWN |
| SaaS provider báo xóa nhưng chỉ ACK request | PENDING, không VERIFIED |
| Backup retention hết, dedup block còn referenced | Không claim physical deletion khi chưa đủ evidence |
| Incremental chain base bị xóa sớm | Restore dependency check chặn |
| Object delete marker còn noncurrent versions | Không ghi mọi version purged |
| Signed download URL TTL hết nhưng backup object còn | Không tính đã disposition |
| Legal hold một file nhưng giữ toàn tenant quá lâu | Scope/exception review |
| Restore test successful nhưng raw data nằm trong CI artifacts | Data minimization test FAIL |
| Event replay sau restore làm sống lại record đã xóa | Deletion guard chặn |
| Key alias/region thay giữa approval và restore | Revalidate before release |
| DLP export ngoài purpose từ restored DB | Restore-use controls DENY |
| Audit ghi đầy đủ plaintext backup policy document | Metadata-only evidence test |
| Backup copy bị thiếu label sau cross-account replicate | Copy reconciliation và reapply label |
| Backup device offline không thể kiểm chứng state | UNKNOWN, không tự ghi PASS |
| Job bị tắt do lưu quá nhiều dữ liệu | Availability and business continuity positive test cần phát hiện |

### 33.1. Positive tests để chứng minh khả năng phục hồi

- Backup đúng scope với category/label được xác minh và **đầy đủ manifest**.
- Approved DR role tạo/copy backup theo policy, **không có quyền đọc raw nếu không cần**.
- Mixed data được tách thành artifacts **có IAM/key/restore segregation được test**, cho phép phân loại granular.
- Encryption hoạt động với đúng version, recovery test có **key continuity và application consistency**.
- Tài liệu phải giữ theo legal hold được preserve đúng scope, không vô tình bị purge.
- Backup cũ hết retention được disposition nhưng không phá chain của recovery point còn hiệu lực.
- Restore vào isolated target, reapply current deletion/ACL/label và chỉ phục vụ sau khi PASS.
- Post-drill restore copies, scan outputs và logs được dọn theo purpose/retention.
- Chính sách không ngăn công việc khôi phục hợp lệ vượt SLO chỉ vì thiếu thiết kế review.

### 33.2. Test matrix phải có metadata kỹ thuật

Ghi **backup artifact/version, source scope, category, tenant count, key domain/version, region, restore mode, expected state, actual result và evidence freshness**. Không cần lưu screenshots/raw production PII để chứng minh scanner đã chạy; sử dụng synthetic fixtures hoặc secure evidence theo thẩm quyền.

## 34. Metrics cho Backup classification và mức độ bao phủ

| Chỉ số | Công thức/nguồn | Không nên đánh đồng |
| --- | --- | --- |
| **Classified recovery points** | Artifacts có effective label có provenance / toàn recovery points | Tag client tự khai không là verified |
| **Backup set category coverage** | Sets có category tags đúng scope / sets cần | Label cao không thay data category |
| **Mixed-class risk** | Mixed unsegmented sets được đánh giá / toàn mixed sets | Tách folder không là security segmentation |
| **Physical-copy inventory coverage** | Copies có nơi/owner/lineage xác minh / copies phát hiện | Shadow copies có thể còn UNKNOWN |
| **Sensitive encryption coverage** | Artifacts/versions có actual evidence / scope phải bảo vệ | Default encrypt không bảo đảm quá khứ |
| **KMS grant conformity** | Key grants pass least privilege / grants trong scope | Alias không tương đương quyền |
| **Restore-chain integrity** | Recovery points pass test / points được thử đúng policy | Job success không là restore pass |
| **Restore privacy correctness** | Drills pass erasure/ACL/label reconcile / drills cần | Restore fast không là privacy pass |
| **Region placement compliance** | Verified copies đúng approved region / copies trong scope | Primary location khác backup location |
| **Backup retention compliance** | Copies trong rule/hold được xác minh / copies cần | Immutability không tự hợp thức retention |
| **Copy amplification** | Physical/derived recovery copies per logical backup set | Không coi mọi DR copy là dư thừa |
| **Residual historical data** | Bản chứa deleted records theo policy/age | Không tự suy tất cả vi phạm, cần context |
| **Orphan backup age** | Artifact không owner/retention hoặc hết hạn chưa xử lý | Không chỉ nhìn tổng storage bytes |
| **Key retirement readiness** | Old key versions có dependency assessment / old versions cần review | Rotation không là disposal |
| **Scanner unknown rate** | Unscannable/unknown artifacts / artifacts assessed | Không đưa UNKNOWN vào PASS |
| **Exception aging** | Tuổi/owner của scope chưa đạt controls | Approval hết hạn không hợp lệ |
| **Restore-copy cleanup** | Test copies disposed verified / copies đã tạo | Thoát sandbox không là xóa data |
| **Actual RPO/RTO** | Observed restore results so với objectives | Độc lập label confidentiality |
| **Evidence freshness** | Assessment còn trong review window / assets trong scope | Snapshot evidence không là real time |

### 34.1. Ví dụ báo coverage đúng mẫu số

Giả sử catalog có **120 backup sets**: **90** có effective labels/provenance còn hiệu lực, **15** đang chờ reclassification vì source mới, **10** không thể inspect được nhưng có nguồn/manifest chưa đủ, và **5** chưa tìm được owner. Khi đó **verified classification coverage = 90/120 = 75%**. Không được báo 100% vì chỉ lấy 90 sets đã kiểm làm mẫu số.

Trong số 90 đã phân loại, **20** chứa RESTRICTED, **30** CONFIDENTIAL, **40** INTERNAL/PUBLIC (minh họa). Để biết encryption compliance của 20 RESTRICTED, phải kiểm **actual artifact/version/key grants**, không suy từ 90 nhãn.

### 34.2. Số lượng backup không đồng nghĩa mức rủi ro

Một backup full DB có 500.000 records có thể ảnh hưởng hơn hàng nghìn small test fixtures. Nên phân nhóm theo **classification, categories, tenants, bytes, key grants, accessibility, age và copy locations**, không chỉ đếm số jobs/restore points.

### 34.3. Khi so sánh RPO/RTO

Đừng lấy khả năng khôi phục nhanh của RESTRICTED backup làm chứng minh privacy. Dashboard nên có **recovery posture** và **data protection posture** riêng; có thể cùng màu trạng thái tổng hợp chỉ khi từng điều kiện quan trọng đã kiểm chứng.

## 35. Governance và quyền sở hữu Backup classification

| Vai trò | Trách nhiệm |
| --- | --- |
| **Business/Product owner** | Criticality, RPO/RTO, approved recovery purpose |
| **Data owner** | Source classification/category, phạm vi backup và xử lý exceptions |
| **Data steward** | Inventory/lineage, provenance và reclassification |
| **Security architect/DLP owner** | Threat model, label inheritance, key/copy policy |
| **IAM/KMS owner** | Decrypt grants, key version recovery và retirement |
| **Backup/Storage team** | Artifact/chain inventory, lock, replication, lifecycle |
| **DBA/Application team** | Consistent backups, schemas, data contracts, restore validation |
| **SRE/Disaster Recovery** | Recovery drills, cutover, RPO/RTO và isolated target |
| **Privacy/Legal/Records** | Retention/hold/erasure, placement và external processors |
| **Cloud/Network team** | Cross-account/region access và storage isolation |
| **Data/AI teams** | Derived copies, vector/search backups, raw training/test misuse |
| **Partner/Provider owner** | SaaS contract, tenant, location và deletion evidence |
| **Incident Response** | Ransomware/backup exfiltration, containment, preservation |
| **Control assessor** | Evidence, UNKNOWN classification, remediation và drift |

### 35.1. Approval theo hành động

Có quyền **start backup** không tự có quyền **download/export/restore raw data**. Có quyền chỉnh cloud config không tự có quyền **hạ nhãn, tắt retention lock hoặc hủy old KEK**. Các action nhạy cảm cần **scope, approver, identity, reason, time và audit** phù hợp.

### 35.2. Review triggers

Rà soát khi thêm **data category, field PII, tenant, database, object storage, encryption key, restore region, SaaS processor, dedup algorithm, backup format, new volume, cache/AI index, retention/hold rule**; hoặc có incident, restore failure, drift và orphan copies.

### 35.3. Exception có thời hạn và owner

Backup legacy có thể thiếu column-level classification hoặc giữ immutable archive trộn nhiều data classes. Exception phải chỉ rõ **backup set IDs/versions, categories, destination, missing evidence, protective controls, owner, deadline và remediation**, không trở thành tuyên bố compliant.

## 36. Case study: snapshot hỗn hợp được đánh nhãn quá thấp

**Bối cảnh:** một nền tảng thương mại có CustomerService, ShipmentService, Support, Billing, bucket lưu ảnh định danh, Kafka/DLQ, vector index cho AI Support và backup service. Đội SRE thực hiện **nightly full snapshot** của một VM database và một object storage bucket. Trong đó có:

- **Email/địa chỉ/số điện thoại khách** (CONFIDENTIAL/personal_contact).
- **Ảnh giấy tờ, OCR và chứng cứ khiếu nại** (RESTRICTED/identity_document).
- **Event logs với một số API credentials từng được ghi nhầm** (RESTRICTED/authentication_secret).
- **Backup của Search/vector index**, có chunks liên kết tới source document.
- **Hồ sơ giao dịch** có retention/hold riêng.

Một dashboard cloud hiển thị encryption enabled. Backup được gắn nhãn **INTERNAL** vì “chỉ SRE quản lý”. Backup job tự copy tới cross-region account dùng role chung với staging. Một developer dùng recovery point để tạo test DB; dữ liệu production tiếp tục tồn tại ở test. Khi khách gửi yêu cầu xóa, production source được xử lý nhưng backup từ trước ngày xóa vẫn có records. Hệ thống chưa có deletion ledger trong restore workflow; một lần DR drill khiến records đã xóa xuất hiện lại ở search.

### 36.1. Phân tích nguyên nhân

| Thành phần | Gap | Khắc phục |
| --- | --- | --- |
| Snapshot labeling | Dựa vào người vận hành, không data source | Verified labels và actual content scope |
| Mixed RESTRICTED/CONFIDENTIAL | Một role restore toàn bộ | Bảo vệ theo highest readable sensitivity hoặc tách domain |
| Secrets trong logs | Backup lưu bản sao credentials | Source log minimization, secret revoke và clean backup strategy |
| Shared staging key/grants | Key permission quá rộng | Independent IAM/KMS grant, scoped recovery roles |
| Cross-region copy | Chưa có data placement approval | Recipient/region/contract registry |
| Dev restore | Sao production thành test ngoài purpose | Synthetic fixtures, authorized exception và cleanup |
| AI vector backup | Derived copies không có nhãn/lineage | Classify/index and source deletion propagation |
| Erasure after snapshot | Restore tạo lại hồ sơ đã xóa | Current deletion/correction/ACL reconcile |
| Retention lock | Giữ cả giấy tờ ngắn hạn quá lâu | Backup segmentation/approved lifecycle review |
| Job success = compliance | Không kiểm recoverability và privacy | Isolated restore drill, actual-version evidence |
| Dashboard encrypted | Không kiểm IAM/key grants | Key/version scope audits |
| Missing copy inventory | Không thấy test copies và provider copies | Copy discovery/reconciliation |

### 36.2. Kế hoạch cải thiện theo giai đoạn

1. **Containment:** hạn immediate unnecessary read/copy/restore grants của backup hiện có, không tự phá backup cần cho DR/hold.
2. **Inventory:** liệt kê full/incremental, object versions, cross-region vault, staging, AI/search backup, logs và test restores.
3. **Classification:** liên kết verified labels/categories với từng source, tính effective classification cho backup sets.
4. **Segmentation assessment:** xem có thể tách evidence/credentials, database/contact data và tài sản cần giữ lâu theo storage/key/retention domain hay không.
5. **Source minimization:** ngừng đưa secrets vào logs, raw contact không cần vào events, và test backup của dữ liệu production.
6. **IAM/KMS review:** hạn quyền decrypt/copy/restore; xác minh independent grants và key versions.
7. **Placement:** review approved cross-account/region và bên nhận.
8. **Retention:** thiết kế class-specific schedules, hold và chain-aware expiration; công bố limitations cho immutable copies cũ.
9. **Restore safeguards:** isolated restore, reapply current deletion/correction/ACL/labels, test search/RAG không hồi sinh.
10. **Provider tests:** kiểm backup manifests và actual encryption versions, không chỉ default config.
11. **Evidence/metrics:** các backup chưa xác minh phải ghi UNKNOWN với owner và deadline.
12. **Rollout:** pilot trên representative restore sets, canary, DR tests; không làm mất khả năng khôi phục hoạt động hợp lệ.

### 36.3. Không có một giải pháp cực đoan duy nhất

Xóa tất cả backup để “không còn PII” làm mất khả năng phục hồi và có thể phá nghĩa vụ giữ. Ngược lại giữ mọi snapshot mãi vì “ransomware” tạo retention overhang. Thiết kế tốt **chọn recovery scope, phân loại và phân tách nhãn, kiểm soát key/restore, giữ có căn cứ và disposition có evidence**.

### 36.4. Kết quả báo cáo phù hợp

Có thể nói: “Các backup sets đã được lập danh mục và gắn verified classification theo source; các bản trộn RESTRICTED được bảo vệ ở domain tương ứng. Khôi phục chỉ qua isolated approval; dữ liệu bị xóa được reconcile trước khi phục vụ. Một số immutable recovery points còn tới hạn theo policy và được công bố là residual copies.” Không nên nói “đã xóa mọi byte” khi backup vẫn chứa lịch sử.

## 37. Bài tập thực hành và đáp án định hướng

### 37.1. Đề bài

Một công ty có sáu nguồn:
- **A:** Customer contact database — CONFIDENTIAL/personal_contact.
- **B:** Identity-document bucket — RESTRICTED/identity_document.
- **C:** Financial invoices — CONFIDENTIAL/financial_record với retention riêng.
- **D:** Search/vector index chứa derived customer summaries — nhãn phải đánh giá theo nội dung thực.
- **E:** Application logs có thông tin authentication secret vô tình — RESTRICTED/authentication_secret.
- **F:** Public product catalog — PUBLIC/published.

Backup pipeline gồm **full snapshots, incremental logs, cross-region replicas, immutable copy, deduplication repository và monthly restore test**. Một recovery role có decrypt trên mọi set; DR staging có network mở; nhãn của backup được lấy từ folder. Khi xóa hồ sơ khách, source purge chạy nhưng restore tháng sau làm khách xuất hiện lại trong cache. Backup vault đặt ở region khác chưa được duyệt; đội vận hành định hủy old KEK sau rotation.

**Yêu cầu:**

1. Lập source→backup→copy data map cho A–F, kể cả các bản từ D/E.
2. Xác định effective classification của **unsegmented full snapshot** chứa A+B+C+E và giải thích căn cứ.
3. Nêu khi nào có thể gắn nhãn **per-compartment** thay vì nhãn chung; kiểm quyền KMS/restore.
4. Phân biệt **RPO, RTO, confidentiality, integrity, residency và retention**.
5. Lập metadata manifest có **backup ref, source refs, category, label version, tenant, key/version, region, copies, hold, expiry, evidence**.
6. Thiết kế **backup create/copy/restore authorization** với least privilege.
7. Nêu vì sao **encrypted=true** không đủ để cấp phép staging restore.
8. Viết luồng **isolated restore và current deletion/ACL/label reconciliation** trước production cutover.
9. Giải thích khi nào không được hủy old KEK, sự khác nhau giữa rotation và crypto-erasure.
10. Đề xuất cách giảm **secret-in-logs** và unnecessary backup copies.
11. Thiết kế retention của full/incremental/dedup artifacts có hold và chain dependencies.
12. Viết tối thiểu 15 tests: drift, mixed labels, unknown archive, wrong region, IAM, key, restore, replay, immutability, PII logs.
13. Đặt KPI về **classification coverage, KMS grants, unknown copies, restore correctness, retention và orphan backups**.
14. Viết báo cáo chính xác khi backup chứa deleted records vẫn còn theo lịch.

### 37.2. Đáp án định hướng

**Câu 1–3:** Full snapshot trộn A+B+C+E có thể đọc chung qua một role nên cần bảo vệ **ít nhất RESTRICTED**, với category tags personal_contact, identity_document, financial_record, authentication_secret. F có thể backup riêng. Nhãn per-compartment chỉ hợp lý nếu **content, IAM, keys, restore paths và lifecycle** thật sự tách biệt được, có evidence.

**Câu 4–5:** RPO/RTO là mục tiêu phục hồi, không là confidentiality label. Manifest cần source/copy provenance và backup point version; không nhét raw customer identifiers vào object names hoặc audit metadata.

**Câu 6–8:** Tách quyền tạo backup, copy, decrypt, restore và production release; staging restore dùng restricted isolated target, không cho raw data ra dev/AI. Reapply current deletion/correction/ACL/label ledger, check integrity, key versions và scope trước khi serve.

**Câu 9–11:** Old KEK có thể vẫn cần để giải mã immutable backups; key destruction cần dependency/hold/recovery review. Không giữ logs chứa active secrets; revoke/rotate bị lộ khi cần, scrub ở nguồn, hạn copies. Retention phải biết chain/versions/dedup references và scoped holds.

**Câu 12–14:** Test wrong tenant, missing label, mixed snapshot, unsupported/UNSCANNABLE, wrong region, broad decrypt grants, cached deleted records, replay resurrect, restore old snapshot, key destroy, corrupted incremental, expired manifest, dedup references, logs/AI/traces, staging raw copy và provider acknowledgment. Dashboard ghi verified/unknown/pending riêng; old backups còn có căn cứ phải báo **protected historical copies pending policy expiry**, không khẳng định đã erasure hoàn toàn.

## 38. Những hiểu lầm thường gặp

| Hiểu lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Backup của hệ thống INTERNAL thì backup INTERNAL.” | Nội dung có thể RESTRICTED | Source-derived effective classification |
| “Encrypted backup thì tự giảm một cấp nhãn.” | Người có key vẫn đọc raw | Giữ nhãn và xét KMS/IAM |
| “Chỉ SRE dùng nên không có PII.” | Người quản trị không quyết định content | Data categories + owner |
| “Data catalog có nhãn là đã đủ.” | Snapshot có hidden/deleted/log data ngoài catalog | Actual scope/manifest/inspection |
| “Một folder = một compartment.” | Shared role/key vẫn đọc tất cả | Independence evidence |
| “Backup job PASS là restore PASS.” | Có thể thiếu chain/key/consistency | Restore drill |
| “RPO ngắn nghĩa dữ liệu nhạy cảm cao.” | Availability khác confidentiality | Multi-dimensional classifications |
| “RESTRICTED phải giữ lâu nhất.” | Retention theo purpose/record class | Separate retention rules |
| “Version mới đã mã hóa; bản cũ cũng đạt.” | Old versions có config khác | Actual object-version checks |
| “Key alias riêng là quyền riêng.” | Grants có thể vẫn wildcard | KMS policy review |
| “Rotate key nghĩa đã xóa old data.” | Old copies cần old key | Key dependencies, erasure conditions |
| “Một key hủy là xóa một hồ sơ.” | Shared key có nhiều records | Key granularity và plaintext inventory |
| “Immutable backup an toàn tuyệt đối.” | Có thể chứa mã độc/PII quá hạn | Isolated validation, retention review |
| “Air-gapped backup không cần classification.” | Khi restore vẫn lộ dữ liệu | Access/transport/key controls |
| “Replica luôn là independent backup.” | Có thể đồng bộ xóa nhầm | Recovery-point/immutability testing |
| “Soft delete source đã xóa backup.” | Recovery points lịch sử còn record | Restore erasure ledger + lifecycle |
| “URL hết hạn nghĩa backup đã xóa.” | Object còn tồn tại | Object version disposition |
| “Delete marker xóa mọi version.” | Noncurrent versions vẫn có thể còn | Version inventory |
| “Xóa manifest là xóa dedup blocks.” | Shared chunks còn referenced | Chain/GC evidence |
| “Restore để test không phải tạo data copy.” | Staging có raw PII và logs | New-copy governance/cleanup |
| “AI embeddings chắc không có PII.” | Có thể linkable và chứa metadata | Derived classification và deletion |
| “Scanner thấy 0 match nghĩa sạch.” | OCR/parser/encryption limitations | Multi-signal evidence/UNKNOWN |
| “SaaS được duyệt là mọi tenant được phép.” | Workspace/purpose khác | Recipient/tenant approval |
| “Provider ACK nghĩa đã xóa.” | Có thể chỉ nhận request | Verified disposition state |
| “Mọi backup cùng retention cho tiện.” | Copy trộn purposes/holds | Granular scheduling/segmentation |
| “Chỉ backup production DB là đủ inventory.” | Logs, search, vector, SaaS đều có backup | Copy graph |
| “Bản restore giữ ACL trong snapshot là chính xác.” | User/quyền/deletion có thể đổi | Current policy reconciliation |
| “Một KPI 100% từ các bản đã scan đủ.” | Unknown copies bị loại khỏi mẫu số | Full inventory with unknowns |
| “Policy YAML tức là mọi backup compliant.” | Cấu hình/runtime/historical versions có thể lệch | Adapter + runtime readback/evidence |

## 39. Checklist triển khai Backup classification

- [ ] Mỗi backup source có **owner, steward, verified label/category, purpose và record class**.
- [ ] Backup được quản lý như **data asset riêng**, không chỉ cron job.
- [ ] Inventory phân biệt **full/incremental/WAL/object versions/VM snapshot/SaaS copy/restore tests**.
- [ ] Có source→artifact→chain→copy→restore→derived lineage.
- [ ] Effective backup label phản ánh **nội dung thật tại recovery point**, không tên folder.
- [ ] Mọi backup **UNKNOWN/UNSCANNABLE** có bảo vệ tạm và owner review.
- [ ] Mixed-class unsegmented backup được bảo vệ theo highest readable sensitivity.
- [ ] Nếu phân loại granular, có bằng chứng **IAM/key/restore/content/retention segmentation**.
- [ ] Category tags riêng không bị mất khi chỉ giữ một nhãn tổng hợp.
- [ ] Tenant scope và mixed-tenant blast radius được kiểm chứng.
- [ ] Phân biệt **confidentiality, integrity, availability, residency, purpose và retention**.
- [ ] RPO/RTO theo nghiệp vụ, không suy từ mức RESTRICTED.
- [ ] Các storage domain, region/account/processor được duyệt theo nguồn và bản sao.
- [ ] Copy cross-region/cross-account có revalidation của recipient, key và label.
- [ ] Không tự coi secondary replica là independent recovery point.
- [ ] Actual encryption at-rest và in-transit được kiểm chứng theo **artifact/version**.
- [ ] Key/DEK/KEK versions, wrapping dependencies và grants được inventory.
- [ ] KMS/restore roles không có quyền decrypt wildcard ngoài scope.
- [ ] Tách quyền create, list, read, copy, restore, delete và change retention.
- [ ] Break-glass có thời hạn, reason, approval và post-review.
- [ ] Immutability/air-gap chống ransomware theo capability thật; không gọi là xóa/privacy.
- [ ] Retention của backup có purpose, anchor, version, hold và chain dependencies.
- [ ] Multi-purpose datasets có kế hoạch tách backup sets để giảm over-retention.
- [ ] Legal hold có phạm vi, reviewer, key preservation và action sau release.
- [ ] Xóa source không tự được ghi là backup đã xóa.
- [ ] Object version/delete marker/dedup references có disposition semantics rõ.
- [ ] Deletion/correction/ACL/label ledger luôn áp cho restored copies trước serve.
- [ ] Restore vào **isolated authorized environment**, không đưa raw production sang dev mặc định.
- [ ] Restore test kiểm integrity, chain completeness, key continuity và application consistency.
- [ ] Test quyền, privacy, residency, malware và deletion propagation sau restore.
- [ ] Source/backup label changes kích hoạt reclassification old/new artifacts theo nội dung.
- [ ] Logs, alerts, manifests và key metadata không lộ raw PII/secret.
- [ ] Scanner có parser/resource limits, isolated environment và false-negative handling.
- [ ] Backup unscannable không được tính vào clean/verified labels.
- [ ] AI/RAG, search, observability, analytics và SaaS backups nằm trong copy inventory.
- [ ] Test/staging chủ yếu dùng synthetic, production exception có owner/TTL/cleanup.
- [ ] Restore tạo mới DB/cache/index/temp được đăng ký, có retention và deletion.
- [ ] Old KEK retirement yêu cầu verified dependency review và DR results.
- [ ] Provider confirmation khác nhận request/ACK; chưa chắc mọi bytes đã disposition.
- [ ] Metrics có mẫu số đủ **known, UNKNOWN, expired, orphan, vendor và historical copies**.
- [ ] Không gọi kết quả backup job là verification toàn diện.
- [ ] Positive tests chứng minh recoverability và legitimate business continuity.
- [ ] Negative tests bao phủ wrong label, mixed tenant, IAM/KMS, region, replay, erasure và immutable backup.
- [ ] Exceptions time-bound, scope hẹp và remediation có trách nhiệm.
- [ ] Báo cáo tách POLICY_APPROVED, ACTUAL_CONTROLS_VERIFIED, RESTORE_TESTED, DISPOSITION_VERIFIED.
- [ ] Data owner, Security, Privacy/Records và SRE cùng review khi thêm data/category/storage/provider.
- [ ] Khi chưa thể xác minh, báo **UNKNOWN hoặc residual copy**, không tự tuyên bố đạt.

## 40. Tổng kết: phân loại backup để bảo vệ cả những bản chưa bao giờ được mở

Một backup có thể ít được truy cập nhưng lại chứa **phạm vi dữ liệu rộng nhất, nhiều tenant nhất, lịch sử dài nhất và quyền khôi phục mạnh nhất** của hệ thống. Vì vậy, Backup classification phải xuất phát từ **dữ liệu thực sự nằm trong recovery point và những nguồn/versions tạo nên nó**, rồi dẫn tới **storage placement, IAM, KMS, key lifetime, retention, immutability, restore workflow và deletion assurance**.

Thiết kế đúng không chỉ gắn nhãn RESTRICTED lên một file snapshot. Nó còn phải biết **ai có thể giải mã/copy/restore**, những bản sao ở **region, vault, SaaS, immutable archive và test environment** nào, và cách bảo đảm **record đã xóa, sai hoặc đổi quyền không được phục hồi vào trạng thái sử dụng trái policy**. Nhiệm vụ của người thiết kế là cân bằng **khả năng phục hồi có căn cứ** với **nguyên tắc lưu tối thiểu và kết thúc vòng đời**, không tối ưu một chiều bằng cách giữ tất cả hoặc xóa tất cả.

**Ghi nhớ:** **Backup đã mã hóa vẫn giữ phân loại theo nội dung nhạy cảm của nó.** Với snapshot trộn nhiều dữ liệu, hãy **bảo vệ theo mức nhạy cảm cao nhất có thể đọc chung**, trừ khi sự phân tách theo content/IAM/keys/restore/lifecycle được kiểm chứng. **RPO/RTO, retention, legal hold, encryption và classification là các quyết định khác nhau.** Restore phải diễn ra trong môi trường có quyền và **tái áp deletion/correction/ACL/label hiện hành trước khi phục vụ**. Chỉ khẳng định một backup được bảo vệ hoặc đã disposition trong **phạm vi có bằng chứng thực tế**, không suy từ folder name, policy file, job success hay cờ encrypted=true.


