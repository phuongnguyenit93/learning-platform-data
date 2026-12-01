# Backup retention

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **backup retention** (thời hạn lưu giữ bản sao lưu), phân biệt với **business-data retention**, **RPO**, **RTO**, archive, replication, high availability, legal hold và deletion.
- Thiết kế thời gian giữ backup theo **mục đích phục hồi, yêu cầu vận hành, phân loại dữ liệu, nghĩa vụ giữ, mức độ khẩn cấp, chi phí và khả năng kiểm soát bản sao**.
- Phân biệt **full, incremental, differential, snapshot, continuous/PITR, transaction log/WAL, cross-region/offsite và immutable backup**; nhận ra sự phụ thuộc giữa các bản khi xóa.
- Lập **backup inventory** và sơ đồ lineage để tìm các bản sao trong database, object storage, filesystem, SaaS, export, CI/test, OCR/AI/RAG và hệ thống của processor.
- Xây dựng **policy giữ backup có version và owner**, lịch hết hạn, kiểm tra hold, phương pháp cleanup, retention lock, quyền, khóa mã hóa và bằng chứng xử lý.
- Giải thích tại sao **xóa ở primary không lập tức xóa dữ liệu khỏi backup bất biến**, cách hạn chế sử dụng backup và tái áp dụng chính sách xóa khi restore.
- Đánh giá rủi ro **khôi phục dữ liệu đã xóa, snapshot rò PII/secret, bản sao ngoài vùng, tài khoản backup quyền rộng, ransomware, khóa mã hóa bị mất và lưu vô hạn**.
- Thiết kế **workflow tự động, policy YAML, metadata/schema, mã Python/SQL giả lập, sơ đồ Mermaid, evidence matrix, synthetic tests và các chỉ số vận hành**.
- Lập luận về **ngoại lệ hợp lệ, legal hold, processor ACK, immutability, backup chain, verification và audit** mà không khẳng định quá mức.
- Áp dụng nguyên tắc **đúng dữ liệu, đúng mục đích, đúng hạn, đúng nơi lưu và đúng quyền phục hồi** xuyên suốt vòng đời dữ liệu.

Bài thuộc chương **Backup và bản sao** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi mô-đun là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm tới xác định mục đích/phạm vi chia sẻ, masking, hạn chế thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử. **Backup retention** đưa nguyên tắc này vào lớp phục hồi: dữ liệu có thể cần backup để khôi phục sau sự cố, nhưng điều đó **không phải giấy phép giữ mọi snapshot, mọi phiên bản và mọi bản sao vô thời hạn hoặc dùng lại chúng cho bất kỳ mục đích nào**.

## 1. Backup retention là gì?

**Backup retention** là chính sách xác định **bản sao lưu nào được tạo và được giữ tới khi nào, theo sự kiện/mốc nào, ở nơi nào, bởi ai, để phục hồi mục đích nào, trong điều kiện nào có thể gia hạn hoặc hạn chế xóa**, và cách hệ thống thực thi, kiểm chứng việc hết hạn.

Một chính sách hoàn chỉnh phải trả lời:

1. **Phạm vi:** database/table, object store/bucket/prefix, filesystem, VM, application, SaaS, tenant, backup set và version nào?
2. **Căn cứ:** cần phục hồi từ lỗi xóa nhầm, ransomware, thảm họa hay nghĩa vụ lưu có căn cứ?
3. **Phân loại:** backup chứa public, internal, restricted, regulated, secret hay dữ liệu hỗn hợp?
4. **Thời hạn:** tính từ thời điểm tạo bản, kỳ backup, sự kiện workflow hay mốc pháp lý/contract?
5. **Khả năng phục hồi:** cần các recovery points trong bao lâu, với RPO/RTO nào?
6. **Phụ thuộc:** xóa backup nào có làm mất khả năng restore recovery point còn hiệu lực không?
7. **Địa điểm và bản sao:** local/offsite/region/air-gapped/immutable/processor copies nào?
8. **Bảo vệ:** encryption, khóa, quyền đọc/restore, separation of duties, monitoring?
9. **Ngoại lệ:** legal hold, incident preservation, immutable retention lock, outage?
10. **Kết thúc:** bản nào đã expire, eligible, delete requested, purge verified hoặc pending?
11. **Khôi phục:** có tái áp deletion/ACL/classification hiện hành trước khi phục vụ không?
12. **Bằng chứng:** hệ nào ghi quyết định, hành động, kết quả và hạn chế còn lại?

### Một tình huống

Một ứng dụng nhận ảnh giấy tờ, OCR text và hồ sơ hỗ trợ. Ảnh/OCR có thể chỉ cần tồn tại cho một mục đích giới hạn, còn backup database dùng để khôi phục sau sự cố được giữ theo một policy khác. Một snapshot cũ có thể chứa ảnh **đã bị xóa khỏi primary** sau khi snapshot được tạo.

Điều này tạo **sự căng thẳng có thể quản trị**: không nên phá backup đang cần theo một nghĩa vụ/thiết kế phục hồi hợp lệ, nhưng cũng không được mở snapshot cũ để **tiếp tục phục vụ hoặc dùng lại ảnh đã hết mục đích**.

Giải pháp cần **backup retention hữu hạn, giới hạn quyền sử dụng, deletion ledger, restore quarantine/reconciliation và bằng chứng xử lý**, thay vì nói “primary đã xóa, vậy backup cũng đã xóa”.

## 2. Phân biệt retention của dữ liệu nguồn và retention của backup

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Business-data retention** | Record được phép tồn tại/phục vụ vì purpose/nghĩa vụ nào, đến khi nào? | Ảnh xác minh phải xử lý khi hết purpose và căn cứ giữ |
| **Backup retention** | Recovery copy/snapshot nào được giữ bao lâu để khôi phục? | Các recovery points theo lịch được duyệt |
| **Archive retention** | Bản lưu dài hạn có thể được tra cứu vì mục đích cụ thể nào? | Hồ sơ chứng từ cần giữ hạn chế |
| **Log retention** | Sự kiện vận hành/audit nào được giữ? | Authz decision metadata có hạn riêng |
| **Export/copy retention** | CSV/PDF/share link và bản ở recipient tồn tại bao lâu? | File báo cáo tạm hết hạn theo workflow |
| **Processor retention** | Vendor giữ input/output/backup ra sao? | OCR service theo contract |
| **Retention hold** | Phần nào phải tạm giữ vì lý do được phê duyệt? | Một evidence set trong tranh chấp |
| **Deletion** | Phạm vi nào đã không còn căn cứ giữ, cần xử lý thế nào? | Primary delete, derived cleanup, backup lifecycle |

**Không thể suy ra một thời hạn cố định cho backup chỉ từ thời hạn nghiệp vụ của record.** Ngược lại, một hệ có lịch backup dài **không cấp quyền tiếp tục sử dụng dữ liệu nguồn đã hết purpose**.

### Hai bài kiểm tra khác nhau

- **Restore test:** từ các bản backup còn hiệu lực, có khôi phục được service trong mục tiêu kỹ thuật không?
- **Privacy lifecycle test:** sau khi khôi phục, các tài sản đã xóa/revoke có tiếp tục bị hạn chế hoặc xử lý đúng chính sách không?

Một bản backup có thể **khôi phục thành công về mặt kỹ thuật nhưng thất bại về vòng đời dữ liệu** khi tái mở hồ sơ đã xóa.

## 3. RPO, RTO và retention window: ba trục độc lập

**Recovery Point Objective (RPO):** lượng mất dữ liệu tối đa được chấp nhận tính bằng khoảng thời gian giữa trạng thái khôi phục và sự cố, theo mục tiêu đã đặt.

**Recovery Time Objective (RTO):** khoảng thời gian mục tiêu cho việc khôi phục chức năng/dịch vụ sau sự cố.

**Retention window:** bao lâu một recovery point được giữ lại để có thể được lựa chọn khi khôi phục.

| Thuộc tính | Quyết định về | Không tự đảm bảo |
| --- | --- | --- |
| RPO | Tần suất/cơ chế capture, replication/log shipping | Recovery point lịch sử được giữ lâu |
| RTO | Restore process, tốc độ dữ liệu, automation, dependencies | Tất cả dữ liệu cũ nên được phép giữ |
| Retention | Tuổi tối đa/vòng đời của backup/recovery point | Restore nhanh hay RPO nhỏ |
| Restore verification | Recovery point thực sự dùng được | Bản phục hồi đáp ứng privacy/current ACL |
| Privacy deletion reconciliation | Dữ liệu đã xóa không bị tái phục vụ | Recovery nhanh nếu quy trình phục hồi thiết kế kém |

### Ví dụ minh họa, không phải chuẩn mặc định

Một hệ có thể đặt RPO mục tiêu 15 phút, RTO 2 giờ và retention phục hồi 14 ngày. Điều đó không có nghĩa cứ **15 phút tạo một full backup** hoặc phải giữ mọi bản có cùng cấu trúc; có thể dùng snapshot cộng transaction logs/PITR. Thiết kế cần đảm bảo các recovery points thực tế và kiểm toán được, chứ không chỉ ba thông số trên tài liệu.

Không trộn **backup retention** với **replica lag**: replication gần thời gian thực hỗ trợ availability, nhưng lỗi xóa nhầm/ransomware có thể được nhân sang replica. Replica thường không thay một recovery copy cô lập theo yêu cầu.

## 4. Các loại bản sao và hệ quả cho retention

| Loại | Mục đích chính | Rủi ro khi đặt retention |
| --- | --- | --- |
| **Full backup** | Bản dữ liệu đầy đủ tại một thời điểm | Dung lượng lớn, có thể chứa raw/secret |
| **Incremental backup** | Thay đổi kể từ checkpoint được xác định | Có chain dependency, cần đủ base/segments |
| **Differential backup** | Thay đổi so với full baseline | Restore cần full + differential phù hợp |
| **DB snapshot** | Trạng thái hệ lưu trữ tại một mốc | Snapshot metadata/COW layers, delete semantics khác copy hoàn chỉnh |
| **PITR/continuous backup** | Khôi phục tới mốc trong khoảng được hỗ trợ | Cần base + log/WAL còn đủ và đúng thời gian |
| **Transaction log/WAL backup** | Hỗ trợ recovery/replication/PITR | Chứa before/after information, có retention riêng |
| **VM/image backup** | Restore môi trường/host | Có thể chứa disks, secrets, caches và cả backup khác |
| **Filesystem backup** | Khôi phục file/folder | Symlink, permissions, metadata và file versions |
| **Object versioning** | Lấy lại phiên bản object | Delete marker không xóa mọi version |
| **Cross-region/offsite copy** | Khả năng phục hồi vùng/thảm họa | Data residency, bên nhận, khóa, chi phí |
| **Immutable/locked backup** | Giảm rủi ro sửa/xóa trái phép | Có thời hạn khóa, khó đáp ứng xóa chọn lọc |
| **Air-gapped/offline copy** | Giảm khả năng bị tấn công trực tuyến | Inventory, cập nhật trạng thái và expiry có độ trễ |
| **SaaS-native backup/export** | Bảo vệ dữ liệu của ứng dụng bên thứ ba | Cần xác minh hợp đồng/khả năng restore/deletion của provider |

Backup có thể **chứa dữ liệu đa tenant và nhiều phân loại**. Nếu policy được đặt theo backup set có rủi ro cao nhất, cần ghi lý do và tác động; không tự dùng nhãn “internal” cho một snapshot chứa giấy tờ restricted.

## 5. Snapshot và backup không luôn là hai bản dữ liệu giống nhau

**Snapshot** có thể là cơ chế copy-on-write, redirect-on-write, metadata layer hoặc ảnh logic của một volume theo sản phẩm. Nó thường giúp tạo recovery point nhanh nhưng có thể phụ thuộc các blocks/volume và retention của hệ thống nền.

**Backup** thường hàm ý một bản phục hồi được tạo, lưu và quản lý theo lịch/quy trình riêng, đôi khi có thể nằm ở một failure domain khác.

Không thể kết luận chỉ từ tên “snapshot” rằng nó:

- Độc lập với source disk hoặc region.
- Có thể restore khi source mất hẳn.
- Có retention hữu hạn đã cấu hình.
- Không chứa data đã xóa ở source.
- Có thể xóa một record riêng bên trong.
- Được mã hóa bằng key độc lập.
- Không bị tài khoản production admin xóa.

### Câu hỏi đánh giá snapshot

1. Snapshot có cùng failure domain với source không?
2. Bản nào là base, metadata nào tham chiếu blocks chung?
3. Khi xóa snapshot, blocks được giải phóng ngay hay chờ refcount/GC?
4. Có object lock, cross-region copy hoặc snapshot schedule khác không?
5. Có API list snapshots/versions theo asset, tenant, owner và policy không?
6. Source key, snapshot key và restore key có liên hệ thế nào?
7. Snapshot mới có chứa plaintext đã biến đổi nhưng log vẫn giữ bản cũ không?
8. Khả năng restore đã được kiểm chứng ở môi trường cách ly chưa?

**Tên gọi không đủ; phải căn cứ tài liệu và hành vi thực tế của công nghệ được triển khai.**

## 6. Backup chain: không xóa nhầm phần còn cần phục hồi

Một **full + incremental chain** thường có phụ thuộc. Ví dụ:

```text
F0 (full, Chủ nhật)
   -> I1 (incremental, Thứ hai)
   -> I2 (incremental, Thứ ba)
   -> I3 (incremental, Thứ tư)
   -> I4 (incremental, Thứ năm)

Restore Thứ năm cần F0 và các incremental theo cơ chế chain đó.
```

Nếu chỉ giữ I4 mà xóa F0 hoặc I2, recovery point tương ứng **có thể không restore được**. Với differential:

```text
F0 (full)
   -> D1 (diff ngày 1, tính từ F0)
   -> D2 (diff ngày 2, tính từ F0)
   -> D3 (diff ngày 3, tính từ F0)

Restore theo D3 thường cần F0 + D3.
```

Đây là mô hình khái niệm; backup product có thể dùng synthetic full, forever incremental, block-level dedup, chains được tái cấu trúc hoặc snapshot dependency khác.

### Quy tắc expire an toàn

- Xác định recovery points còn được bảo đảm theo policy.
- Lập **dependency graph** cho từng recovery point.
- Không xóa base/segment mà recovery point đang giữ cần tới, trừ khi có cơ chế compact/rebase đã kiểm.
- Kiểm log/WAL window nếu hỗ trợ PITR.
- Chờ hoàn tất copy/verification cần thiết trước khi xóa nguồn cũ.
- Kiểm object lock và snapshot dependencies.
- Ghi evidence các recovery points bị mất hoặc thay thế khi thực hiện pruning.
- Test restore một mẫu điểm khôi phục sau cleanup.

**Backup retention là giữ khả năng khôi phục có kiểm chứng**, không chỉ giữ các file có timestamp chưa quá hạn.

## 7. PITR, WAL và log retention

**Point-in-time recovery (PITR)** thường cần một base backup phù hợp và chuỗi transaction logs/WAL để phát lại tới thời điểm mục tiêu. Do đó:

- Base backup có thể cần được giữ lâu hơn timestamp “đến hạn” nếu các recovery points còn hiệu lực phụ thuộc vào nó.
- Log segments không nên bị prune làm thủng khoảng thời gian cần phục hồi.
- Log shipping/replication lag và archive completeness phải có monitoring.
- Các log có thể chứa nội dung nhạy cảm, trước/sau khi sửa hoặc reference linkable.
- WAL/traces khác nhau; **transaction logs** không được gộp vào operational logs có thể xóa tùy tiện.
- Restore cần xác minh phiên bản engine/schema và compatibility, không chỉ file còn tồn tại.
- Khi backup/restore từ mốc cũ, phải tái áp các quyết định xóa, hạn chế, revoke và chính sách hiện hành trước khi phục vụ.

### Ví dụ logic cửa sổ PITR

```text
Full backup F0: 2026-11-01 00:00
Archived logs: 2026-11-01 00:00 → 2026-11-08 00:00
Target restore: 2026-11-06 11:45

Khả thi về chuỗi thời gian chỉ nếu F0 + toàn bộ log cần dùng
đều tồn tại, nhất quán và được xác minh có thể replay.
```

Một **lỗ hổng log ở giữa** có thể làm mục tiêu PITR không đạt dù bản full vẫn hiện trong inventory.

## 8. Lịch giữ: rolling, tiered và GFS

Một tổ chức có thể có nhiều lớp recovery point:

- Bản gần đây với độ chi tiết cao cho lỗi thao tác.
- Bản thưa hơn cho sự cố phát hiện chậm.
- Bản offsite/isolated cho thảm họa.
- Bản được giữ theo nghĩa vụ cụ thể, nếu có căn cứ.

**Grandfather-Father-Son (GFS)** thường dùng các mốc daily/weekly/monthly như một cách tổ chức tầng giữ. Đây là **mô hình lịch**, không phải yêu cầu phải lưu năm bản sao hoặc áp một số ngày bất biến.

### Ví dụ chính sách minh họa

| Tầng | Lịch chọn recovery point | Thời hạn giữ minh họa | Mục đích |
| --- | --- | --- | --- |
| Near-term | Mỗi ngày hoặc liên tục | 14 ngày | Phục hồi lỗi gần đây |
| Weekly | Mỗi tuần một mốc | 8 tuần | Phát hiện lỗi muộn hơn |
| Monthly | Một mốc mỗi tháng | 6 tháng | Đánh giá sự cố dài hơi |
| Isolated | Theo lịch rủi ro riêng | Theo policy được duyệt | Khả năng phục hồi khi môi trường chính bị ảnh hưởng |

**Tất cả con số chỉ là giả định để minh họa**. Thực tế cần phân tích mục tiêu phục hồi, rủi ro, dữ liệu nhạy cảm, chi phí, hợp đồng, luật và khả năng bảo vệ. Không tự xem sáu tháng là phù hợp với mọi loại ảnh giấy tờ hoặc credential.

### Tránh “accidental long retention”

Một daily backup không còn trong tầng daily có thể vẫn được giữ vì được chọn làm weekly/monthly hoặc bị clone sang offsite. Phải xem **effective expiry của tất cả bản vật lý và derivative copies**, không chỉ lịch trong UI.

## 9. Retention và RPO/RTO trong mô hình phân lớp dữ liệu

| Data class/asset | Tình huống phục hồi | Rủi ro cần đánh giá |
| --- | --- | --- |
| Public assets | Tái triển khai nội dung dễ dựng | Có thể không cần backup raw nhiều lần |
| Internal config | Khôi phục cấu hình | Secret có thể nằm trong file nếu không tách |
| Customer profile | Khôi phục hoạt động dịch vụ | PII và tenant boundaries |
| Restricted identity docs | Xử lý nghiệp vụ nhạy cảm | Backups có ảnh/scan, purpose và hold hẹp |
| Payment-related records | Khôi phục giao dịch | Nghĩa vụ lưu và hạn chế quyền chuyên biệt |
| Credentials/tokens | Khôi phục config | Secret đã rotate vẫn tồn tại trong snapshot |
| Logs/traces | Hỗ trợ điều tra/quan sát | Raw request, prompt, PII bị log ngoài ý muốn |
| AI/RAG index | Tái dựng kết quả tìm kiếm | Index chứa chunk/metadata linkable |
| Synthetic test fixtures | Tái hiện edge cases | Nên ưu tiên dễ tạo lại, tránh production copy |
| Audit metadata | Giải trình quyết định | Evidence liên kết người dùng, retention riêng |

### Không phân loại chỉ theo tên hệ thống

Một bucket `logs` có thể có raw document do lỗi logging. Một dashboard aggregate có thể chứa nhóm nhỏ suy luận cá nhân. Backup policy cần nhận diện **nội dung thực hoặc worst-case trong phạm vi**, kiểm drift và áp bảo vệ tương ứng.

## 10. Backup inventory: tìm mọi bản copy

Một inventory đủ dùng không chỉ có backup job name. Cần ghi:

| Trường | Ý nghĩa |
| --- | --- |
| `backup_set_ref` | Tập backup và quyền quản lý |
| `source_asset_ref` | Nguồn và phiên bản/phạm vi |
| `tenant_scope_ref` | Một tenant, nhiều tenant, shared infrastructure |
| `classification_ref` | Nhãn/compartment cao nhất có căn cứ |
| `processing_activity_ref` | Mục đích cần backup |
| `backup_type` | Full/incremental/diff/PITR/snapshot |
| `recovery_point_ref` | Điểm phục hồi được bảo đảm |
| `base_and_dependency_refs` | Các segment/base bắt buộc |
| `created_at` / `capture_window` | Thời điểm hoặc khoảng chụp |
| `effective_expiry_at` | Hạn theo policy/hold/copy tier |
| `policy_ref` / `version` | Quy tắc đã duyệt |
| `storage_location_ref` | Account, region, vault/volume, media |
| `offsite_replica_refs` | Bản sao ở địa điểm khác |
| `immutability_ref` | Retention lock/legal hold và trạng thái |
| `encryption_key_scope_ref` | Key hierarchy; không lưu secret |
| `restore_workload_ref` | Cơ chế test/khôi phục |
| `verification_refs` | Backup integrity/restore tests |
| `deletion_ledger_ref` | Trạng thái xóa cần replay khi restore |
| `owner_ref` | Ai chịu trách nhiệm |
| `processor_refs` | Bên thứ ba quản lý bản sao |
| `lifecycle_state` | Active/expired/hold/pending/purged... |

### Các điểm dễ bị bỏ quên

- Backup vận hành ở **tài khoản cloud khác** do DR team quản lý.
- Snapshot phát sinh tự động trước migration/upgrade.
- Clone database cho BI/debug, không được coi là backup chính thức.
- Restore drills để lại VM/volume test.
- Exports ra SFTP, email, report hoặc máy laptop.
- KMS key backups và encrypted vault copies.
- SaaS provider backups, audit archives và subprocessor copies.
- Máy chủ log/trace chứa raw request, backup của log collector.
- Object versions, multipart remnants, temporary restore files.
- Backup metadata chứa filename, object path, email hoặc identifiers.

**Không có inventory thì không thể cam kết một backup đã hết hạn được dọn khỏi tất cả những nơi thực sự lưu nó.**

## 11. Backup lineage và copy graph

```mermaid
flowchart TD
  SRC["Primary data: tenant/asset/classification"] --> JOB["Backup jobs + policy version"]
  JOB --> FULL["Full/snapshot base"]
  JOB --> INC["Incremental/differential segments"]
  JOB --> WAL["PITR/WAL archive"]
  FULL --> VAULT["Local backup vault"]
  INC --> VAULT
  WAL --> VAULT
  VAULT --> OFF["Offsite/cross-region vault"]
  VAULT --> IMM["Immutable/air-gapped retention"]
  VAULT --> DR["Restore test environment"]
  DR --> TEMP["Temporary DB, cache, indexes, logs"]
  OFF --> VEN["Provider-managed copies"]
  IMM --> HOLD["Retention lock/hold"]
  SRC --> DEL["Current deletion ledger + revoked grants"]
  DEL --> GATE["Restore reconciliation gate"]
  DR --> GATE
  GATE --> SERVE["Authorized serving only after verification"]
```

Một bản copy có thể sinh nhiều bản phụ. Với mỗi nút hãy hỏi: **nó chứa dữ liệu gì, được tạo để làm gì, hiện còn ở đâu, có khóa/hold gì, được dọn theo schedule nào và ai xác nhận?**

### “Đã xóa ở vault A” không chứng minh vault B đã xóa

Cross-region replication, archive tiering, immutable backup, DR test clone và vendor may tạo **vòng đời riêng**. Mỗi bản cần có evidence và owner; nếu không kiểm được hãy ghi **UNKNOWN/PENDING**, không tự coi kế thừa từ primary.

## 12. Retention policy phải có nguồn sự thật rõ

Chính sách nên khai:

- **Owner/approver** và processing activity.
- Data assets/tenant/classification và mục đích phục hồi.
- RPO/RTO mục tiêu cùng retention windows.
- Backup schedule và loại backup.
- Chain/PITR dependencies, synthetic full/compaction nếu có.
- Offsite/region/provider, encryption, access controls.
- Immutable/locked retention và điều kiện hold.
- Nơi được phép restore và cách kiểm current deletion ledger.
- Cleanup/expiry mechanism và evidence.
- Ngoại lệ, review cadence, version/effective date.
- Residual risks và tình huống provider API không hỗ trợ xóa chọn lọc.

### Không dùng tên policy làm căn cứ duy nhất

Hai backup jobs cùng label “30-day-retention” có thể xử lý khác nhau vì một vault đặt retention lock 90 ngày, một bản cross-region copy không có expiry hoặc một snapshot được đánh dấu hold. **Effective retention** phải đối soát từ cấu hình thực và trạng thái bản sao, không chỉ từ tên job.

## 13. Immutable backup và sự căng thẳng với deletion

**Immutable backup** được thiết kế để ngăn sửa/xóa trong một thời gian bảo vệ, có giá trị trước ransomware và admin mistakes. Tuy nhiên nó có thể giữ dữ liệu đã bị xóa khỏi nguồn sau khi snapshot tạo.

### Phân biệt ba loại “không xóa được”

1. **Không xóa được vì có retention lock hợp lệ:** backup sẽ tiếp tục tồn tại đến hạn đã đặt hoặc điều kiện cho phép.
2. **Không xóa được vì legal hold/obligation:** cần owner/hợp đồng/căn cứ tương ứng, review định kỳ.
3. **Không xóa được vì lỗi kỹ thuật hoặc thiếu quyền:** phải coi là issue cần xử lý, không gắn nhãn “hold”.

### Nguyên tắc thiết kế

- Chọn lock duration dựa trên nhu cầu phục hồi và nghĩa vụ, tránh quá dài theo thói quen.
- Xem mode và khả năng **tăng/giảm/xóa retention lock thực tế** của sản phẩm.
- Không hứa xóa ngay một bản đang nằm dưới immutable retention không thể thay đổi.
- Tách backup vault/roles để người dùng hoặc production admin không dễ sửa/xóa hàng loạt.
- Duy trì **quyền phục vụ bị hạn chế**, không dùng snapshot như data lake cho hoạt động mới.
- Ghi backup copy pending và mốc expiry theo policy, không “đóng mọi bản đã xóa” nếu chưa đủ evidence.
- **Quarantine restore** và áp deletion ledger để ngăn tái xuất dữ liệu cũ.
- Không chuyển dữ liệu bị hold sang môi trường test chỉ để truy cập dễ hơn.

### Một nghịch lý cần xử lý đúng

Nếu đặt retention lock quá ngắn thì bản backup có thể bị ransomware phá trước khi phát hiện; quá dài thì dữ liệu nhạy cảm và chi phí bị giữ quá mức. Không có một con số mặc định tốt cho mọi hệ: phải quyết định bằng **threat model, recoverability tests, classification và nghĩa vụ**, lưu cả lý do lựa chọn.

## 14. Legal hold, điều tra sự cố và các ngoại lệ

Backup có thể thuộc diện giữ phục vụ một vụ việc, cuộc kiểm toán hoặc nghĩa vụ được xác định. Nhưng một hold hợp lệ nên có:

| Trường | Mục đích |
| --- | --- |
| `hold_ref` | Định danh quyết định |
| `authorized_owner_ref` | Người có thẩm quyền |
| `reason_category` | Nhóm căn cứ được quản lý |
| `backup_set_scope` | Backup IDs, time windows, assets/tenants |
| `effective_at` | Bắt đầu khi nào |
| `next_review_at` | Mốc xem xét tiếp |
| `release_criteria` | Khi nào có thể bỏ hold |
| `access_mode` | Quyền bị hạn chế ra sao |
| `retention_exception_ref` | Quan hệ với policy ban đầu |
| `release_evidence_ref` | Bằng chứng giải phóng |
| `onward_copy_restrictions` | Không sử dụng cho mục đích khác |

### Hold theo phạm vi, không vô hạn

Một hold liên quan một tập chứng cứ không tự giữ mọi backup của toàn công ty. Nếu backup gộp nhiều tenants, có thể không xóa chọn lọc được: cần đánh giá **giữ cả physical backup dưới kiểm soát chặt**, điều chỉnh lịch capture/segmentation cho tương lai, và ghi ngoại lệ đúng phạm vi. Cũng không được chủ động phá chứng cứ còn nghĩa vụ giữ để chạy cleanup tự động.

## 15. Data minimization ở thời điểm tạo backup

Cách dễ nhất để không phải giữ raw dữ liệu không cần thiết trong backup là **không đưa nó vào backup ngay từ đầu**, khi điều đó phù hợp yêu cầu phục hồi.

### Những phương án

- Không ghi raw PII vào log, bởi log cũng có backup.
- Tách ephemeral uploads, OCR scratch, export staging khỏi dữ liệu cần phục hồi dài.
- Dùng object lifecycle riêng cho file tạm.
- Chỉ backup field/collection cần để phục hồi chức năng hợp lệ khi công nghệ hỗ trợ.
- Đặt dataset không nhạy cảm và restricted dataset vào những vault/tier phù hợp.
- Tách keys và tenant boundaries cho phép xóa/khôi phục với scope nhỏ.
- Với BI/test, ưu tiên synthetic hoặc aggregate thay backup nguyên production.
- Không đưa cache tái dựng dễ dàng vào long-term backup nếu không có lý do.
- Rà secret: config backup không nên chứa token đang hoạt động không cần thiết.
- Thiết kế trace/log allowlist để event không sao request body.

### Cẩn trọng: không loại dữ liệu bắt buộc để khôi phục nhất quán

Minimization không có nghĩa **cắt bỏ file/transaction logs mà database cần để restore**. Cần thử khôi phục; nếu thiếu thông tin bắt buộc cho consistency, có thể phải chọn retention khác, kiến trúc tách dữ liệu hoặc biện pháp bảo vệ bổ sung thay vì tạo backup không phục hồi được.

## 16. Backup retention theo tenant và compartment

Một database multi-tenant thường backup dưới dạng whole cluster hoặc shared volume. Vấn đề:

- Một tenant có chính sách ngắn, tenant khác dài.
- Một tài sản có legal hold, những tài sản khác đã hết purpose.
- Một khách hàng muốn kết thúc hợp đồng, nhưng snapshot gộp nhiều khách hàng.
- Một restore cho tenant A có thể làm lộ dữ liệu tenant B nếu không kiểm quyền.
- Backup admin có thể đọc dữ liệu mọi tenant dù app đã áp row-level security.
- Incremental chain cross-tenant có dependency phức tạp.

### Cách thiết kế

1. Map **logical tenant/data class** sang **physical backup sets**.
2. Chọn mức tách physical phù hợp rủi ro/chi phí — per-tenant, per-database, per-bucket, per-key, hoặc shared with strict controls.
3. Ghi rõ giới hạn nếu không thể xóa chọn lọc tenant trong shared snapshot.
4. Áp tenant/source authorization khi restore và khi phục vụ dữ liệu đã phục hồi.
5. Không cho người thuộc tenant A chọn restore chứa tenant B vào môi trường họ kiểm soát.
6. Sử dụng encryption/keys theo compartment khi có lợi ích và khả thi.
7. Thiết kế quy trình xóa/khôi phục sau contract termination.
8. Test cross-tenant leakage ở backup, restore, export, log và index.

**Row-level security tại application không tự giới hạn quyền DBA/backup operator**. Cần separation of duties, audited access và môi trường restore cô lập.

## 17. Xóa dữ liệu khỏi primary khi backup vẫn chứa bản cũ

Đây là vấn đề cốt lõi của backup retention trong hệ thống có dữ liệu cá nhân, confidential hoặc restricted.

Giả sử:

```text
T0: backup B0 được tạo, chứa tài liệu DOC-X revision=7
T1: purpose của DOC-X kết thúc, đủ điều kiện xóa theo policy
T2: primary xóa DOC-X và ghi deletion ledger revision=8
T3: B0 còn trong retention window phục vụ khôi phục sự cố
T4: disaster restore từ B0 nếu không kiểm soát → DOC-X tái xuất
```

**Xóa primary không làm nội dung B0 tự biến mất.** Nếu B0 thuộc retention được duyệt hoặc khóa bất biến, hướng xử lý có thể gồm:

- Giữ B0 **cách ly** cho mục đích phục hồi chính đáng, không dùng như nguồn truy cập thường xuyên.
- Giới hạn restore/read permissions và audit mọi truy cập.
- Ngăn phục vụ hoặc export từ bản phục hồi trước khi áp **deletion ledger và current access policy**.
- Theo dõi `backup_copy_pending_expiry` và hết hạn theo schedule/hold.
- Cân nhắc backup architecture có khả năng tách dữ liệu/khóa theo asset trong những use case đòi xóa chọn lọc.
- Chỉ tuyên bố **primary deleted, backup lifecycle pending** khi đúng phạm vi như vậy.
- Kiểm bên nhận/offsite/processor copies riêng, không dùng status của B0 đại diện cho mọi bản.

### Không phải mọi quyền xóa đều tuyệt đối

Yêu cầu xóa, retention và legal hold có thể chịu luật, hợp đồng, nghĩa vụ bảo quản hoặc quyền của nhiều chủ thể khác nhau. Bài này trình bày cách thiết kế kỹ thuật; **không đặt ra hạn lưu pháp lý mặc định** hoặc cho phép xóa chứng cứ còn phải giữ.

## 18. Restore gate: ngăn backup cũ hồi sinh dữ liệu đã xóa

**Restore gate** là điều kiện trước khi một môi trường phục hồi được phép phục vụ dữ liệu hoặc gửi dữ liệu ra ngoài.

```mermaid
flowchart TD
  B["Backup/snapshot cũ"] --> ISO["Restore trong vùng cách ly"]
  ISO --> MAN["Load manifest + snapshot time + source revisions"]
  MAN --> LED["Fetch authoritative deletion ledger + hold + current labels"]
  LED --> APPLY["Reapply delete/restrict, grants revoke, tenant ACL"]
  APPLY --> REBUILD["Rebuild cache/search/BI/RAG và rotate secrets khi cần"]
  REBUILD --> V{"Verification theo asset/tenant/target đạt?"}
  V -- "Không / unknown" --> BLOCK["Không mở serving; review/retry/incident"]
  V -- "Có" --> APPROVE["Owner phê duyệt scope release"]
  APPROVE --> LIVE["Mở API/download/egress đúng quyền"]
  V -. "Evidence" .-> AUD["Audit metadata / restore run"]
  APPROVE -. "Approval" .-> AUD
```

### Trình tự quan trọng

1. Phục hồi vào **environment cô lập**, chưa có public endpoints/unsanctioned outbound.
2. Gắn **backup set, recovery point, policy, tenant và source revision**.
3. Truy xuất quyết định xóa, correction, reclassification, grant revoke phát sinh sau snapshot từ nguồn có thẩm quyền **không phụ thuộc duy nhất vào snapshot đó**.
4. Apply những quyết định này trước khi read APIs, file shares, data pipelines hoặc AI retrieval hoạt động.
5. Rebuild hoặc invalidate caches, materialized views, search index và RAG chunks.
6. Kiểm lại authorization, tenant isolation, required retention holds và secrets cần rotate.
7. Có kiểm thử theo synthetic tombstones và real authorized asset refs trong phạm vi review.
8. Ghi kết quả/unknown, chỉ mở serving khi tiêu chí gate được duyệt.
9. Theo dõi lại trạng thái sau release vì delayed CDC/replay có thể làm dữ liệu tái xuất.

### Một sai lầm nghiêm trọng

Nếu **deletion ledger chỉ lưu trong database được restore**, restore snapshot cũ cũng làm mất các record xóa xuất hiện sau snapshot. Vì vậy cần một **authoritative, durable and appropriately protected ledger** hoặc cơ chế tương đương mà restore workflow có thể tham chiếu, cùng retention/integrity policy phù hợp.

## 19. Deletion ledger và chống stale replay

Một deletion ledger có thể chứa metadata tối thiểu:

| Field | Vai trò |
| --- | --- |
| `deletion_ref` | Quyết định đã được duyệt |
| `tenant_ref`, `asset_ref` | Phạm vi chính xác |
| `source_revision` | Version để chặn stale update |
| `decision_at` / `effective_at` | Mốc ra quyết định và hiệu lực |
| `policy_ref` / `policy_version` | Căn cứ |
| `hold_review_ref` | Chứng cứ đánh giá nghĩa vụ giữ |
| `target_scope_ref` | Primary, derived, export, backup restore |
| `replay_guard_ref` | Tombstone/current revision gating |
| `verification_refs` | Bằng chứng target outcomes |
| `ledger_retention_ref` | Metadata cũng có vòng đời |

### Vì sao cần revision?

- Snapshot cũ chứa `DOC-X revision=7`.
- Quyết định xóa hiện hành tạo tombstone `revision=8`.
- CDC consumer nhận update `revision=7` sau sự cố.
- Nếu indexer chọn “event đến sau thắng” mà không xét revision, dữ liệu cũ **hồi sinh**.
- Nếu indexer bắt buộc revision monotonic và tombstone không bị dọn quá sớm, update revision=7 bị từ chối.

**Không tự coi một timestamp lớn hơn là version mới hơn**, vì clock skew, queue delay hoặc replay có thể làm đảo thứ tự giữa hệ thống.

### Phân loại trạng thái restore

| State | Kết luận |
| --- | --- |
| `RESTORE_STARTED` | Snapshot đang được dựng |
| `ISOLATED_RESTORE_COMPLETE` | Môi trường phục hồi được tạo, chưa release |
| `LEDGER_RECONCILIATION_PENDING` | Đang đối soát source/tenant/deletion |
| `RECONCILIATION_FAILED` | Không mở phục vụ |
| `VERIFICATION_PASSED_WITH_SCOPE` | Các kiểm tra mục tiêu đạt trong phạm vi |
| `RELEASE_APPROVED` | Có phê duyệt mở dữ liệu đúng quyền |
| `POST_RESTORE_MONITORING` | Theo dõi stale replay và copies mới |

Đừng đặt trạng thái `RESTORED_SUCCESSFULLY` làm bằng chứng cả khả năng phục hồi lẫn privacy. Có thể **restore thành công** nhưng dữ liệu chưa được phép phục vụ.

## 20. Backup expiry khác với physical purge

Một backup có thể đi qua nhiều trạng thái:

```mermaid
stateDiagram-v2
  [*] --> CAPTURE_REQUESTED
  CAPTURE_REQUESTED --> CAPTURED
  CAPTURED --> VERIFIED_USABLE
  CAPTURED --> FAILED_CHECK
  VERIFIED_USABLE --> ACTIVE_RETENTION
  ACTIVE_RETENTION --> EXPIRY_ELIGIBLE: Retention due
  ACTIVE_RETENTION --> HOLD_REVIEW: Hold/exception
  HOLD_REVIEW --> ACTIVE_RETENTION: Review keeps copy
  HOLD_REVIEW --> EXPIRY_ELIGIBLE: Released and due
  EXPIRY_ELIGIBLE --> DEPENDENCY_CHECK
  DEPENDENCY_CHECK --> BLOCKED_BY_CHAIN: Needed by retained points
  BLOCKED_BY_CHAIN --> DEPENDENCY_CHECK: Rebase/expire dependents
  DEPENDENCY_CHECK --> PURGE_REQUESTED: Dependencies clear
  PURGE_REQUESTED --> PROVIDER_PROCESSING
  PROVIDER_PROCESSING --> PURGE_VERIFIED: Verified per target
  PROVIDER_PROCESSING --> RETRY_PENDING: Error/unknown
  RETRY_PENDING --> PROVIDER_PROCESSING
  PURGE_VERIFIED --> [*]
  FAILED_CHECK --> [*]
```

### Thuật ngữ

- **Expiry due:** đã đến hạn theo policy; chưa có thao tác.
- **Eligible for purge:** không bị hold, chain dependency đã kiểm.
- **Purge requested:** đã gọi API/lifecycle mechanism.
- **Deleted from listing:** có thể không nhìn thấy current version, chưa biết underlying storage.
- **Purge verified:** đã kiểm theo phương pháp và ngữ nghĩa của target.
- **Physical media sanitization:** tiêu chí khác, không thể suy từ một API success.
- **Backup retired:** bản không còn được dùng phục hồi, có thể vẫn pending archive/lock.
- **Exception/pending:** không có bằng chứng đủ để claim xóa hoàn tất.

Khi provider có **garbage collection/dedup/compaction**, bytes có thể còn được tham chiếu bởi bản khác dù một backup ID đã bị xóa. Chính sách cần xác định **mục tiêu kiểm chứng** và không hứa có thể quan sát mọi byte vật lý.

## 21. Retention tiers và effective expiration

Một bản backup có thể đồng thời được chọn làm daily, weekly hoặc monthly restore point; hơn nữa, nó có thể có **lock_until**, hold và offsite copies.

### Công thức tư duy

```text
Effective expiry of a physical copy
  = thời điểm hợp lệ sau cùng giữa:
    - các retention tiers còn áp dụng,
    - lock/immutability constraints,
    - approved hold hoặc nghĩa vụ giữ,
    - dependency của recovery points cần duy trì,
    - chính sách riêng của bản offsite/processor (nếu có).

Actual purge completion
  != effective expiry timestamp
  (còn scheduler, API, retry, GC và verification).
```

Không dùng biểu thức này như một hàm số chính thức cho mọi hệ. Nó nhấn mạnh **bản sao có thể có nhiều ràng buộc** và yêu cầu xóa thực tế cần xét tất cả.

### Tình huống tier overlap

Backup B0 tạo ngày 01/11, được gắn cả weekly và monthly. Daily tier đã hết hạn 15/11 nhưng monthly tier còn hiệu lực tới mốc policy khác. Cleanup daily **không được làm hỏng monthly recovery point** nếu tổ chức còn nghĩa vụ/nhu cầu giữ nó; cũng không được giữ bản vô hạn chỉ vì thiếu cơ chế tự gỡ nhãn monthly sau khi hết hạn.

## 22. Encryption, KMS và backup key lifecycle

Backup thường chứa các dữ liệu nhạy cảm bị vô tình giữ lại: PII, user profile, token, database credentials, private keys, OCR text hoặc log. Mã hóa backup là lớp quan trọng, nhưng cần quản trị **khóa, quyền giải mã và khả năng phục hồi**.

### Những thành phần

- Encryption at rest và in transit theo môi trường/provider.
- Workload identity và service role chỉ có quyền cần thiết.
- Key vault/KMS/HSM, key hierarchy và quyền unwrap.
- Key rotation, key backup/recovery.
- Access logging cho restore/decrypt.
- Separation of duties giữa admin production, backup retention và key admin.
- Cross-region keys, replicas và regional/contract boundaries.
- Cơ chế phục hồi khi khóa bị mất/đã rotate.
- Kế hoạch xử lý keys khi bản backup được purge.

### Crypto erasure không dễ như xóa một chuỗi key

**Cryptographic erasure** có thể làm ciphertext không giải mã được nếu keys liên quan thực sự không còn dùng/khôi phục được và **không có bản plaintext/khóa thứ cấp khác**. Tuy nhiên:

1. Một key dùng chung cho nhiều backups có thể vẫn cần cho recovery points còn hiệu lực.
2. Key backup, wrapped keys và old key versions có thể cho phép phục hồi.
3. Ứng dụng/restore drill/processor có thể đã tạo plaintext export.
4. Xóa key quá sớm làm mất khả năng restore dữ liệu phải giữ.
5. Destroy một DEK không xóa physical ciphertext bytes.
6. Cần evidence phương thức, phạm vi key và kết quả phù hợp threat model.

Không coi `key_disabled=true` là bằng chứng mọi dữ liệu đã được xóa; và **không destroy key khi còn hold hoặc recovery obligation mà chưa được phê duyệt**.

## 23. Ransomware và retention: phục hồi mà không giữ quá mức

Backup bị ransomware tấn công thường gặp:

- Attacker xóa bản backup qua credential có quyền rộng.
- Snapshot tự động chứa dữ liệu **đã bị mã hóa bởi ransomware**, các recovery points trước đó đã bị expire.
- Cùng account/role quản lý production và backup vault.
- Backups không restore được do mất keys.
- Offsite copy đồng bộ cả thao tác xóa hoặc corruption.
- Retention lock bị cấu hình sai.
- Backup jobs thất bại nhưng dashboard vẫn “green” do chỉ kiểm lịch.
- DR test đã tạo bản plaintext nhưng không cleanup.

### Biện pháp theo rủi ro

- Tách failure domains và quyền quản trị.
- Dùng immutable/offline copies phù hợp và kiểm thực tế.
- Theo dõi khả năng phát hiện incident để chọn recovery window.
- Giữ nhiều recovery points đủ phân biệt các thời điểm corruption.
- Kết hợp validation backup **và restore drills**.
- Kiểm backup key recovery trong môi trường an toàn.
- Thiết kế retention lock hữu hạn theo owner và review.
- Quan sát unauthorized delete/retention-policy edits.
- Dọn DR/test copies, log/credential exposures sau diễn tập.

**Retention dài không tự chống ransomware** nếu attacker vẫn xóa được cả vault hoặc backups đã hỏng. Và **immutability cũng không chứng minh snapshot không chứa PII hết purpose**; vẫn cần privacy lifecycle.

## 24. Offsite, cross-region và data residency

Khi copy backup ra region/provider khác, có thể phát sinh:

- Dữ liệu vượt địa giới hoặc ranh giới trách nhiệm.
- Key và control plane ở account/region khác.
- Retention policy khác source.
- Processor/subprocessor mới.
- Chi phí chuyển/xóa/restore cao.
- Khác biệt về object lock, versioning hoặc restore behavior.
- Snapshot replica còn sau khi source purge.
- Logs về backup chứa resource names/identifiers.

### Checklist trước khi copy

1. Recipient/processor và địa điểm đã được duyệt chưa?
2. Nội dung backup có phân loại và tenant scope phù hợp không?
3. Kênh mã hóa và kiểm soát khóa thế nào?
4. Offsite policy giữ cùng thời hạn hay có **retention contract riêng**?
5. Đối tác có quyền chuyển tiếp đến vùng/subprocessor khác không?
6. Có purge/expiry API, ACK và bằng chứng target không?
7. Khi source delete, offsite/processor copies được đối soát thế nào?
8. Khi khôi phục về nơi khác, quyền/luật/hợp đồng có cho phép xử lý không?
9. Dữ liệu test/restore tại offsite tồn tại bao lâu?
10. Có thể phát hiện drift khi provider hoặc region thay đổi không?

Một bucket nằm trong “tài khoản công ty” vẫn có thể là một **processing boundary khác**. Data residency và chuyển dữ liệu cần được owner/privacy/legal xem theo quy định áp dụng, không suy từ tên dịch vụ.

## 25. Managed backup, SaaS và processor responsibilities

Các dịch vụ SaaS và managed database có thể có backup nội bộ **không được khách hàng trực tiếp xem/xóa từng bản**. Cần tránh hứa quá mức về quyền kiểm soát.

### Những câu hỏi trong contract/architecture review

- Provider định nghĩa backup, snapshot, restore point và retention thế nào?
- Ai quyết định retention và có thể giảm/gia hạn không?
- Có bản cross-region, support export, incident backup hoặc subprocessor không?
- Provider có khóa bất biến hoặc backup không cho xóa chọn lọc không?
- Dữ liệu khách hàng khi xóa source có nằm trong backup tới khi lifecycle expire không?
- Có thể chứng minh **không sử dụng backup cho mục đích khác** không?
- Restore có áp current deletion/access controls và tenant isolation không?
- Thời điểm nào “deleted” trong API là receipt, queue, primary hoặc all scoped targets?
- Contract quy định return/delete, retention exceptions, incident và attestations ra sao?
- Khi chấm dứt hợp đồng, các bản backup còn lại được xử lý và theo dõi thế nào?

### Một ACK không là bằng chứng toàn diện

```text
DELETE /resources/DOC-EXAMPLE-104 -> HTTP 204
```

Phản hồi này **không tự** chứng minh older versions, immutable copies, subprocessor logs hoặc restore snapshots đã xóa. Cần đối chiếu ngữ nghĩa endpoint và bộ evidence theo contract.

## 26. Backup của logs, traces và audit evidence

Một lớp backup có thể nhận toàn bộ operational logs. Nếu ứng dụng từng log raw request, OAuth token, SQL bind values hoặc AI prompt, backup log có thể trở thành **kho dữ liệu nhạy cảm thứ hai**.

### Nguyên tắc

- **Ngăn raw data vào log ngay từ nguồn**: structured allowlist, PII redaction, secret scrubbing.
- Audit event ghi **decision/metadata**, không copy hồ sơ người dùng.
- Phân loại log storage và backups dựa trên nội dung thực, không chỉ tên “telemetry”.
- Có log retention và backup retention riêng, có owner.
- Khi phát hiện raw data trong logs, xử lý như incident/data inventory drift.
- Kiểm trace/span attributes, crash reports, APM vendor, log exports và search indexes.
- Có chính sách cho immutable audit evidence; **không tự xóa chứng cứ còn nghĩa vụ giữ**, nhưng cũng không dùng audit để giữ full raw quá hạn.
- Backup của log collector cũng phải được inventory, bảo vệ và hết hạn.

### Ví dụ logging an toàn hơn

```json
{
  "event": "backup_restore_failed",
  "restoreRunRef": "RESTORE-EXAMPLE-104",
  "backupSetRef": "BACKUP-SET-EXAMPLE-A",
  "reasonCode": "MISSING_REQUIRED_SEGMENT",
  "failureStage": "CHAIN_VERIFICATION",
  "rawPayloadLogged": false
}
```

Không log path chứa email/người thật, full connection string hoặc secret để “dễ debug”. Dùng opaque refs và mapping có quyền phù hợp.

## 27. Test/staging copies từ backup: điểm dễ bị quên

Một bài restore drill có thể nhân bản production snapshot sang:

- VM/server test.
- Temporary DB và object bucket.
- Search index cache.
- CI artifact storage.
- Developer workstation.
- Export CSV phục vụ QA.
- Log/APM của môi trường test.
- AI/RAG test pipeline hoặc vendor sandbox.

**Đây là những bản sao mới**, có purpose, quyền, classification, retention, processing location và chi phí riêng.

### Runbook test có kiểm soát

1. Dùng synthetic dataset cho unit/integration tests khi có thể.
2. Nếu cần production-derived restore drill, có owner phê duyệt và use case cụ thể.
3. Restore trong vùng cách ly, không cấp public endpoints hoặc test emails tới recipient thật.
4. Tái áp current deletion ledger, ACL và secret rotations.
5. Chặn log raw production và test AI egress chưa duyệt.
6. Ghi test copy inventory, owner, `expires_at` và cleanup job.
7. Kiểm chính xác test results về consistency/RPO/RTO, privacy và authz.
8. Hủy/quản lý test snapshots, caches, logs và exports sau test.
9. Đối soát bản backup của chính môi trường test.
10. Lưu metadata evidence hữu hạn, không giữ raw dataset làm chứng minh.

Một restore drill “PASS” **không đạt** nếu tạo một server chứa PII ở tenant/công cụ không được quản lý rồi để tồn tại nhiều tháng.

## 28. Phân biệt backup, archive, export, replication và deduplication

Các khái niệm thường bị gọi chung là “bản sao”, nhưng purpose khác:

| Cơ chế | Use case | Điểm lưu ý |
| --- | --- | --- |
| **Backup** | Khôi phục từ lỗi/sự cố | Retention và restore chain |
| **Archive** | Lưu lịch sử theo căn cứ, có thể tra cứu | Truy cập có kiểm soát, purpose riêng |
| **Replication** | Availability/đồng bộ | Lỗi/xóa có thể truyền sang replica |
| **Export** | Chia sẻ/báo cáo/xử lý ngoài | Recipient, field minimization, TTL |
| **Snapshot** | Điểm chụp trạng thái | Cơ chế phụ thuộc/retention theo nền tảng |
| **Deduplication** | Giảm block trùng | Logical deletion vs shared physical blocks |
| **Cache** | Tăng tốc truy vấn | TTL/invalidation, không phải backup đáng tin |
| **Legal evidence** | Bảo quản chứng cứ có căn cứ | Hold, chain-of-custody, quyền đặc biệt |
| **Test fixture** | Kiểm phần mềm | Synthetic/isolated, cleanup |

Một policy “backup giữ 30 ngày” **không tự áp** cho email attachment, CSV export, file bản sao ở vendor hay test clone. Muốn quản lý chúng, phải có **copy inventory và lifecycle policy của chính chúng**.

## 29. Backup metadata và bảng inventory SQL minh họa

Có thể dùng một catalog metadata:

```sql
CREATE TABLE backup_copy_inventory (
    backup_ref            VARCHAR(80) PRIMARY KEY,
    source_asset_ref      VARCHAR(80) NOT NULL,
    tenant_scope_ref      VARCHAR(80) NOT NULL,
    classification_ref    VARCHAR(80) NOT NULL,
    policy_ref            VARCHAR(80) NOT NULL,
    policy_version        INTEGER NOT NULL,
    backup_type           VARCHAR(32) NOT NULL,
    storage_location_ref  VARCHAR(120) NOT NULL,
    base_backup_ref       VARCHAR(80),
    created_at            TIMESTAMP WITH TIME ZONE NOT NULL,
    scheduled_expiry_at   TIMESTAMP WITH TIME ZONE,
    lock_until            TIMESTAMP WITH TIME ZONE,
    hold_ref              VARCHAR(80),
    lifecycle_state       VARCHAR(40) NOT NULL,
    last_verified_at      TIMESTAMP WITH TIME ZONE,
    owner_ref             VARCHAR(80) NOT NULL
);
```

Đây là **schema minh họa**, chưa có đầy đủ RBAC, row-level security, dependency graph, provider sync, normalization, indexes, FK/cycle checks, retention engine hoặc recovery points. `source_asset_ref` và `tenant_scope_ref` vẫn là metadata có thể liên kết tới người.

### Query candidates để review, không xóa trực tiếp

```sql
SELECT backup_ref, policy_ref, storage_location_ref,
       scheduled_expiry_at, lifecycle_state
FROM backup_copy_inventory
WHERE scheduled_expiry_at IS NOT NULL
  AND scheduled_expiry_at <= :approved_cutoff
  AND lifecycle_state = 'ACTIVE'
  AND tenant_scope_ref = :authorized_scope_ref;
```

**Cảnh báo:** kết quả này chỉ liệt kê **các candidates theo cột inventory**. Chưa xét:

- Hold registry có hiệu lực ngoài bảng.
- Backup chain dependencies.
- Lock/immutability thực tế của provider.
- Offsite/processor copies.
- Policy version thay đổi.
- Concurrency với restore hoặc cleanup.
- Thiếu metadata/schema drift.

Không nối query này thẳng với một `DELETE` command trên backup provider.

## 30. State machine cho hết hạn và purge

Một workflow phù hợp:

1. **DISCOVER:** đồng bộ catalog với provider source of truth.
2. **EVALUATE:** retention policy và effective expiry.
3. **HOLD_CHECK:** căn cứ giữ, exceptions, approver.
4. **CHAIN_CHECK:** khả năng restore của những recovery points còn hiệu lực.
5. **LOCK_CHECK:** provider immutability và phiên bản snapshot.
6. **ELIGIBLE:** candidate đã đạt điều kiện.
7. **PURGE_REQUESTED:** thao tác đã được gửi; chưa chứng minh kết quả.
8. **TARGET_RECONCILING:** local/offsite/version/key/processor checks.
9. **VERIFYING:** kiểm target state theo phương pháp được duyệt.
10. **PURGED_WITH_SCOPE:** có đủ chứng cứ đúng phạm vi.
11. **RETRY/PENDING/EXCEPTION:** còn lỗi hoặc giới hạn; không coi là success.

### Không làm mất khả năng phục hồi

Một backup gần hết hạn nhưng vẫn là base duy nhất cho recovery point còn hiệu lực **không đủ điều kiện xóa ngay**. Có thể cần rebase/synthetic full, đợi retention của các điểm phụ thuộc hết hoặc quyết định thay đổi policy theo thẩm quyền.

### Không tự xóa qua quyền của actor cấp thấp

Chỉ **service/workload identity có quyền theo backup set, tenant và operation** mới được enqueue purge sau policy decision. Người dùng đặt `forceDelete=true` không được tự bypass lock/hold.

## 31. Backup retention policy YAML minh họa

Cấu hình dưới đây là **bản thiết kế để review**, không phải file có thể đưa nguyên vào một sản phẩm backup hoặc cloud provider.

```yaml
backup_retention_policy:
  policy_id: BACKUP-RESTRICTED-CASE-V1
  state: DRAFT_FOR_REVIEW
  owner_role: data-lifecycle-owner
  processing_activity_ref: ACT-CASE-RECOVERY
  classification_ref: RESTRICTED
  tenant_scope: authorized_tenant_sets_only

  purpose:
    - operational_recovery
    - approved_disaster_recovery
  prohibited_uses:
    - unsanctioned_analytics
    - developer_debug_raw_export
    - training_unapproved_ai_models

  targets:
    source_type: production_case_database
    backup_catalog_ref: CATALOG-CASE-DB
    include_test_snapshots: false
    source_schema_version_review: required

  recovery:
    rpo_target_ref: CASE-DB-RPO
    rto_target_ref: CASE-DB-RTO
    restore_test_policy_ref: RESTORE-TEST-CASE-DB
    require_chain_integrity: true
    require_pitr_continuity_when_configured: true

  tiers:
    - name: recent
      example_period: P14D
      selection: daily_recovery_points
    - name: weekly
      example_period: P8W
      selection: weekly_recovery_points
    - name: monthly
      example_period: P6M
      selection: monthly_recovery_points

  location:
    allowed_vault_refs:
      - VAULT-PRIMARY-APPROVED
      - VAULT-DR-APPROVED
    cross_region_review_required: true
    processor_contract_required: true

  protection:
    encryption_required: true
    kms_key_scope_ref: KEY-SCOPE-CASE-DB
    separate_backup_and_production_roles: true
    least_privilege_restore: true
    immutable_retention_ref: LOCK-CASE-DB-APPROVED
    lock_changes_require_owner_review: true

  expiry:
    inventory_sync_required: true
    hold_review_required: true
    check_dependency_graph: true
    check_provider_lock: true
    purge_provider_copies_individually: true
    require_target_verification: true
    fail_closed_on_missing_metadata: true

  restore:
    quarantine_required: true
    authoritative_deletion_ledger_required: true
    current_acl_and_label_reconciliation: true
    cache_search_rag_rebuild_check: true
    release_approval_required: true

  audit:
    metadata_only: true
    no_raw_data_or_credentials: true
    audit_retention_ref: BACKUP-EVIDENCE-RETENTION

  governance:
    reviewer_role: privacy-security-and-recovery
    approved_at: null
    approval_ref: null
    last_restore_test_ref: null
```

### Giải thích

- `P14D`, `P8W`, `P6M` chỉ là **thời hạn minh họa**, không phải đáp án pháp lý hay cấu hình khuyên dùng cho mọi hệ. Cú pháp `P8W` theo biểu diễn duration có hỗ trợ khác nhau giữa hệ; **phải đối chiếu parser và sản phẩm thực tế** trước khi triển khai.
- `RPO/RTO` là **mục tiêu theo reference**, chưa chứng minh restore đã đạt.
- `hold_review_required` phải tham chiếu authoritative hold service, không tin cờ từ client.
- `check_dependency_graph` phải xét full/incremental/PITR chains.
- `quarantine_required` tránh serving dữ liệu cũ trước khi tái áp deletion.
- `approval_ref: null` chứng tỏ chính sách **chưa được phê duyệt**.
- Không có công cụ tự vận hành chỉ vì YAML hợp lệ; cần cụ thể hóa thành **provider APIs, IAM, scheduler, checker và monitoring**.

## 32. Thuật toán đánh giá backup đủ điều kiện expire

Một quyết định `PURGE` cần ít nhất các kiểm tra:

```text
Input: backup_ref và authoritative inventory version

1. Verify actor/service authorization for this backup set.
2. Resolve policy version và processing purpose.
3. Confirm inventory/source/provider metadata are fresh.
4. Determine required recovery points/tier windows.
5. Resolve backup chain and dependent recovery points.
6. Check effective expiry, hold and immutable lock.
7. Check in-flight restore/test/DR operations.
8. Resolve local, offsite, versioned and processor copies.
9. Produce signed/approved purge plan with target references.
10. Execute via least-privilege provider APIs.
11. Collect provider receipts and verify per-target outcome.
12. Reconcile current inventory/recovery capabilities.
13. Report VERIFIED/PENDING/EXCEPTION with evidence.
```

### Điều gì phải xảy ra nếu một kiểm tra thất bại?

- **Inventory không đáng tin:** không purge ngẫu nhiên; review và đồng bộ catalog.
- **Hold service không truy cập được:** không tự xem như không có hold.
- **Recovery point còn phụ thuộc:** không purge base; tính lại chain.
- **Lock còn hiệu lực:** ghi `LOCKED_UNTIL` với bằng chứng.
- **Restore đang chạy:** xét trạng thái thao tác đang diễn ra, không xóa dependency giữa chừng.
- **Offsite copy không thể đọc status:** ghi `UNKNOWN/PENDING`, không tuyên bố toàn bộ bản đã xóa.
- **Provider trả timeout:** có thể thao tác đã nhận; cần **idempotent check/retry**, không blindly tạo nhiều lệnh khác nhau.
- **Current policy vừa đổi:** phải re-evaluate theo version có hiệu lực, không dùng cached approval đã hết hạn.

Một quy trình cleanup fail-safe không đồng nghĩa cứ lỗi là giữ data mãi mãi. **Pending cần owner, escalation và hạn xử lý**, đồng thời không được phá backup cần thiết khi chưa xác minh.

## 33. Python mô phỏng eligibility: chỉ đánh giá, không xóa dữ liệu

Đoạn Python dưới đây dùng **metadata giả lập** để kiểm logic cơ bản cho retention và dependency. Nó không kết nối cloud, không xóa backup thật và không thay review legal hold.

```python
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

class ExpiryResult(str, Enum):
    KEEP = "KEEP"
    HOLD_REVIEW = "HOLD_REVIEW"
    LOCKED = "LOCKED"
    DEPENDENCY_BLOCKED = "DEPENDENCY_BLOCKED"
    ELIGIBLE_FOR_PROVIDER_REVIEW = "ELIGIBLE_FOR_PROVIDER_REVIEW"

@dataclass(frozen=True)
class BackupCopy:
    backup_ref: str
    policy_ref: str
    scheduled_expiry: datetime
    lock_until: datetime | None
    legal_hold_active: bool
    needed_by_active_recovery_point: bool
    inventory_fresh: bool

def decide_purge_candidate(
    b: BackupCopy,
    now: datetime,
) -> ExpiryResult:
    if now.tzinfo is None or b.scheduled_expiry.tzinfo is None:
        raise ValueError("TIMEZONE_REQUIRED")
    if not b.inventory_fresh:
        return ExpiryResult.HOLD_REVIEW
    if b.legal_hold_active:
        return ExpiryResult.HOLD_REVIEW
    if now < b.scheduled_expiry:
        return ExpiryResult.KEEP
    if b.lock_until is not None:
        if b.lock_until.tzinfo is None:
            raise ValueError("TIMEZONE_REQUIRED")
        if now < b.lock_until:
            return ExpiryResult.LOCKED
    if b.needed_by_active_recovery_point:
        return ExpiryResult.DEPENDENCY_BLOCKED
    return ExpiryResult.ELIGIBLE_FOR_PROVIDER_REVIEW

t = datetime(2026, 11, 30, tzinfo=timezone.utc)

synthetic = BackupCopy(
    backup_ref="BACKUP-TEST-001",
    policy_ref="BACKUP-POLICY-TEST",
    scheduled_expiry=datetime(2026, 11, 20, tzinfo=timezone.utc),
    lock_until=None,
    legal_hold_active=False,
    needed_by_active_recovery_point=True,
    inventory_fresh=True,
)

assert decide_purge_candidate(
    synthetic, t
) == ExpiryResult.DEPENDENCY_BLOCKED
```

### Những giới hạn cần nói rõ

- `inventory_fresh` là input demo; production phải xác minh từ catalog/provider với cơ chế nhất quán.
- `legal_hold_active` không được nhận trực tiếp từ client; phải lấy authoritative hold decision có version.
- Boolean `needed_by_active_recovery_point` chỉ thay thế **dependency graph analysis** trong ví dụ nhỏ.
- Không kiểm provider object lock mode, target versions, in-flight jobs, offsite clones hoặc policy supersession.
- `ELIGIBLE_FOR_PROVIDER_REVIEW` **không phải PURGED**, cũng không phải authorization để xóa tự động.
- Dùng thời gian UTC trong code demo không có nghĩa mọi trigger nghiệp vụ dùng UTC; phải thống nhất cách tính event-time/timezone từ policy.
- Không lấy code này làm scheduler production hoặc tuyên bố đã kiểm đúng mọi backup chain.

## 34. Java/Spring Boot: quyết định retention và event orchestration

Một ứng dụng Spring Boot có thể tách ba lớp: **policy evaluation**, **durable purge request** và **target verification**.

```java
package example.backup;

import java.time.Instant;

public record AuthorizedBackupCandidate(
    String backupRef,
    String tenantScopeRef,
    String policyRef,
    int policyVersion,
    Instant scheduledExpiry,
    long inventoryRevision
) {}

public enum BackupRetentionDecision {
    KEEP,
    HOLD_REVIEW,
    LOCKED,
    CHAIN_DEPENDENCY,
    ELIGIBLE_FOR_PURGE_PLAN
}
```

Service minh họa:

```java
package example.backup;

public final class BackupRetentionService {
    private final BackupPolicyEngine policy;
    private final BackupPurgePlanRepository plans;
    private final BackupEventOutbox outbox;

    public BackupRetentionService(
        BackupPolicyEngine policy,
        BackupPurgePlanRepository plans,
        BackupEventOutbox outbox
    ) {
        this.policy = policy;
        this.plans = plans;
        this.outbox = outbox;
    }

    public String evaluateAndPlan(
        VerifiedWorkload actor,
        AuthorizedBackupCandidate candidate
    ) {
        // Policy engine phải xét quyền, inventory, retention,
        // authoritative holds, locks, recovery graph.
        BackupRetentionDecision decision =
            policy.evaluate(actor, candidate);

        if (decision !=
                BackupRetentionDecision.ELIGIBLE_FOR_PURGE_PLAN) {
            return plans.recordReviewDecision(
                actor, candidate, decision);
        }

        // Trong production: transaction và outbox phải nhất quán,
        // idempotency key gắn backup+policy+inventory revision.
        String planRef = plans.upsertIdempotentPlan(
            actor, candidate);
        outbox.enqueuePurgePlanCreated(
            planRef,
            candidate.backupRef(),
            candidate.inventoryRevision());
        return planRef;  // Plan created; không phải đã PURGED.
    }
}
```

Các interface/classes chưa được định nghĩa, mã này **không biên dịch độc lập**. Nó minh họa ranh giới:

- Không cho một controller nhận `forcePurge=true` để vượt hold/lock.
- Không làm provider delete ngay trước khi kiểm quyền và dependencies.
- Không tự khai xóa hoàn tất chỉ khi ghi plan/outbox.
- Thực thi với **workload role giới hạn backup set, tenant và operation**.
- Recheck policy/lock/recovery dependencies ở điểm hành động khi có race.
- Audit metadata, không serialize keys, DB dump hoặc full provider response.
- Dùng durable outcome handling, idempotency và verifier theo target.

## 35. Bằng chứng backup retention: intent, execution và verification

Một YAML với `retention: P14D` là **ý định**, không chứng minh backup đã expire hoặc bị purge.

### Ba lớp bằng chứng

| Lớp | Ví dụ | Giới hạn |
| --- | --- | --- |
| **Policy/decision** | Policy V3, data owner approval, retention due, hold check | Chưa có thao tác |
| **Execution** | Provider delete request, response, retry/outbox event | Có thể chỉ accepted/pending |
| **Verification** | Provider inventory/recovery-point checks, object-version status, restore test | Kết luận theo target, phương pháp và thời điểm |
| **Processor attestation** | Vendor xác nhận theo backup set, contract, copies | Phải xét phạm vi/ngoại lệ |
| **Reconciliation** | Local/offsite/lock/processor matrix | Có thể có pending/unknown |

### Audit metadata YAML ví dụ

```yaml
backup_retention_audit:
  evidence_ref: BACKUP-EVID-EXAMPLE-104
  event_type: backup_retention_eligibility_checked
  event_occurred_at: "2026-11-30T10:00:00+07:00"

  asset:
    backup_ref: BACKUP-EXAMPLE-104
    source_asset_ref: CASE-DB-EXAMPLE-A
    tenant_scope_ref: TENANT-SCOPE-EXAMPLE-A
    classification_ref: RESTRICTED
    backup_type: incremental
    inventory_revision: 12

  policy:
    policy_ref: BACKUP-RESTRICTED-CASE-V1
    policy_version: 1
    retention_due_ref: DUE-EXAMPLE-104
    hold_review_ref: HOLD-CHECK-EXAMPLE-104

  checks:
    chain_dependency_state: BLOCKED_BY_ACTIVE_RECOVERY_POINT
    provider_lock_state: NOT_LOCKED
    remote_copy_state: NOT_ASSESSED

  outcome:
    decision: DEFER_PURGE
    reason_code: REQUIRED_BY_RECOVERY_CHAIN
    execution_state: NOT_STARTED
    verification_state: NOT_ASSESSED

  privacy:
    raw_backup_content_logged: false
    customer_identifier_logged: false
    credential_logged: false
    audit_retention_ref: BACKUP-EVIDENCE-RETENTION
```

**Không lưu raw backup bytes, root credentials, key material, identity documents hay object paths chứa PII trong audit.** Metadata và opaque refs vẫn có thể liên kết tới subject/tenant nên cần classification, quyền và retention riêng.

### Một lời báo cáo trung thực

> “Bản incremental B104 đã đến hạn theo policy, nhưng chưa đủ điều kiện purge vì recovery point R109 còn phụ thuộc. Bản offsite chưa kiểm trạng thái. Chưa có cơ sở xác nhận dữ liệu đã được tiêu hủy.”

Đó là kết luận hữu ích hơn `allBackupsDeleted=true` nếu chỉ dựa vào lịch expire.

## 36. JSON Schema cho event kết quả backup

Một contract có thể chặn producer gửi toàn bộ provider response hoặc raw dataset vào registry.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "BackupRetentionEvidenceV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion", "evidenceRef", "eventType",
    "backupRef", "policyRef", "policyVersion",
    "decision", "executionState", "verificationState"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "evidenceRef": {"type": "string", "maxLength": 80},
    "eventType": {"const": "backup_retention_evaluated"},
    "backupRef": {"type": "string", "maxLength": 80},
    "policyRef": {"type": "string", "maxLength": 80},
    "policyVersion": {"type": "integer", "minimum": 1},
    "inventoryRevision": {"type": "integer", "minimum": 0},
    "decision": {
      "enum": [
        "KEEP", "HOLD_REVIEW", "LOCKED",
        "CHAIN_DEPENDENCY", "ELIGIBLE_FOR_PURGE_PLAN"
      ]
    },
    "executionState": {
      "enum": ["NOT_STARTED", "REQUESTED", "PENDING", "EXECUTED"]
    },
    "verificationState": {
      "enum": ["NOT_ASSESSED", "PENDING", "VERIFIED", "FAILED", "UNKNOWN"]
    },
    "reasonCode": {"type": "string", "maxLength": 80},
    "targetRef": {"type": "string", "maxLength": 80}
  }
}
```

**`additionalProperties: false` chỉ có tác dụng nếu validator được gọi và reject/strip được xử lý theo chính sách**. Schema này chưa kiểm source ID hay authorization, không thay xác thực producer/workload identity. Khi invalid, không log raw event hoặc backup content; log bounded reason code/field name đã lọc.

## 37. Restore verification: tính dùng được và tính đúng quyền

Một backup hợp lệ trong inventory có thể không restore được hoặc restore sai điều kiện.

### Hai bộ tiêu chí

**A. Khả năng phục hồi**

- Recovery point/chain còn đủ segments.
- Dữ liệu có tính toàn vẹn theo cơ chế backup.
- Key để giải mã được khôi phục có quyền.
- Schema/app/runtime tương thích hoặc migration runbook khả dụng.
- RPO/RTO thực tế đo được theo bài test.
- Có bằng chứng checksum/checkpoint/restore log thích hợp.
- Downstream dependencies và networking được thiết lập đúng.
- Backups từ nhiều dịch vụ có consistency point phù hợp.

**B. Chính sách bảo vệ dữ liệu sau restore**

- Restore chạy trong vùng cách ly khi cần.
- Current deletion ledger, holds, corrections, classification và revocations được áp lại.
- Không phục hồi dịch vụ với credentials/token đã bị revoke.
- Tenant access/assignment được kiểm ở thời điểm hiện hành.
- Cache/search/RAG/BI được rebuild từ source đã reconcile.
- Logs/traces không tự sao raw PII khi restore lỗi.
- Test environment copies có TTL, owner, audit.
- Khả năng egress/export chỉ mở sau approval.

### Không biến restore drill thành bằng chứng rò rỉ

Một bài restore đưa production profile vào developer laptop có thể chứng minh DB “phục hồi được” nhưng đồng thời tạo sự cố privacy. Chạy test với **synthetic data hoặc vùng cách ly có thẩm quyền**, kiểm test-copy retention.

## 38. Metrics và monitoring cho backup retention

| Metric | Ý nghĩa |
| --- | --- |
| `backup_inventory_coverage` | Các tài sản có bản backup được inventory đúng owner? |
| `backup_policy_version_drift` | Job/vault không dùng version được duyệt? |
| `recovery_point_coverage` | Có đủ recovery points trong window dự kiến? |
| `restore_success_rate_by_tier` | Test restore đạt theo loại/tầng backup? |
| `restore_rpo_rto_deviation` | Chênh lệch mục tiêu và thực đo? |
| `backup_chain_integrity_failures` | Segment/base/log missing/corrupt? |
| `backup_expired_but_not_purged` | Bản đã eligible nhưng chưa được xử lý? |
| `purge_pending_by_reason` | Hold, lock, chain, provider, unknown? |
| `cross_region_copy_drift` | Bản offsite sai vùng/retention/owner? |
| `immutable_lock_expiry_gaps` | Lock quá dài/ngắn so với policy? |
| `backup_key_access_anomalies` | Truy cập decrypt/restore bất thường? |
| `unapproved_restore_operations` | Restore không có approval/scope? |
| `restore_deletion_reconciliation_failures` | Dữ liệu đã xóa bị phục vụ trở lại? |
| `backup_processor_ack_pending` | Vendor chưa có chứng cứ xử lý? |
| `unmanaged_backup_copies` | Snapshot/exports không có owner/policy? |
| `temporary_restore_copy_overdue` | Test/DR clones tồn tại quá hạn? |
| `raw_sensitive_data_in_backup_logs` | Telemetry backup chứa raw/secret? |
| `backup_retention_exception_age` | Hold/exception không review đúng hạn? |
| `backup_storage_cost_by_purpose` | Chi phí gắn với mục đích/retention tier? |

### Đo tỷ lệ đúng

```text
Expired-but-not-purged rate =
  số bản được xác định eligible nhưng chưa purge verified
  ------------------------------------------------------
  tổng số bản eligible trong phạm vi báo cáo
```

Đừng tính mọi bản quá `scheduled_expiry_at` là “vi phạm” khi chúng đang có **hold/lock/dependency hợp lệ**; hãy phân nhóm rõ và báo số bản **không có lý do chính đáng hoặc không được follow up**.

Một dashboard `backup jobs succeeded=100%` không chứng minh recovery points dùng được hoặc retention/purge đã tuân chính sách.

## 39. Sizing, chi phí và rủi ro giữ quá dài

Backup retention ảnh hưởng storage, restore time, network egress, provider fees, key costs và rủi ro phơi lộ data.

### Ước lượng sơ bộ để so phương án

Với phương án full daily độc lập, không nén và không dedup, dung lượng thô xấp xỉ:

\[
S_{\mathrm{raw}} \approx N \times S_{\mathrm{dataset}}
\]

Với incremental/log-based backup:

\[
S_{\mathrm{raw}} \approx S_{\mathrm{base}} +
\sum_{i=1}^{N} S_{\mathrm{changed},i}
\]

Các công thức chỉ là **ước lượng khái niệm**. Thực tế còn nén, dedup, change rate, versioning, storage overhead, index, object lock và copy ở nhiều nơi. **Không dùng công thức này để xác định dữ liệu nào được phép giữ**; chi phí là một yếu tố, không thay policy và nghĩa vụ.

### Ví dụ giả lập

Một dataset 100 GiB với 30 recovery points không đồng nghĩa cần đúng 3.000 GiB physical storage. Snapshot/dedup/incremental có thể giảm dung lượng, nhưng **backup logical copies vẫn có thể tồn tại tới hết hạn**. Ngược lại, nhiều offsite vaults và retention lock có thể làm tổng chi phí lớn hơn dự đoán.

### Tối ưu đúng cách

- Giảm dữ liệu **không cần thiết từ nguồn**.
- Tách cache/ephemeral/test khỏi backup dài hạn.
- Chọn tầng giữ phục vụ recovery scenarios đã định.
- Rà retention của clones, logs, staging và vendor.
- Giữ backup chains khôi phục được, tránh xóa tùy tiện để giảm bill.
- Đánh giá restore test và privacy gate sau khi thay policy.

## 40. Thay đổi retention policy và migration an toàn

Các tình huống:

- Giảm window từ thời hạn cũ sang ngắn hơn.
- Bổ sung immutable copy hoặc đổi region.
- Tách tenant database thành backup sets riêng.
- Chuyển từ daily full sang incremental/PITR.
- Thay provider hoặc cơ chế encryption/key hierarchy.
- Nâng nhãn một dataset thành restricted.
- Bỏ một loại dữ liệu không còn purpose.
- Tăng/giảm lịch restore drills.

### Checklist change management

1. Xác định backup sets, versions, recovery points và các bản offsite liên quan.
2. So sánh old/new policy và retained dependencies.
3. Kiểm legal hold, retention obligation, change approver.
4. Mô phỏng impact lên recovery window, RPO/RTO và data exposure.
5. Kiểm provider có cho rút ngắn retention lock hiện có không.
6. Nếu không, phân biệt **old locked copies** và **new copies** dưới policy mới.
7. Test backup và restore (cả privacy reconciliation).
8. Rollout theo pha, version catalog và monitoring.
9. Xử lý old snapshots/clones khi eligible, không purge ồ ạt.
10. Ghi audit/rollback plan trong phạm vi có thể.
11. Tái kiểm processor/cross-region policy và keys.
12. Không coi việc sửa console setting là đủ bằng chứng migration đã hoàn tất.

### Đổi policy không đổi mọi bản lịch sử

Một số bản đang bị retention lock hoặc thuộc phiên bản policy/contract cũ có thể không đổi expiry ngay. Phải ghi **thời hạn hiệu lực, đối tượng đã bị ảnh hưởng và phần chưa thay** thay vì báo tất cả backup đã “về 14 ngày” chỉ vì job mới mang label đó.

## 41. Incident response: backup retention sai hoặc không xóa được

Ba nhóm sự cố:

**A. Backup bị xóa quá sớm** làm mất recovery point cần thiết.

**B. Backup tồn tại quá hạn không có căn cứ** dẫn tới dữ liệu nhạy cảm giữ rộng hơn mục đích.

**C. Backup/restore làm lộ hoặc hồi sinh dữ liệu** đã được hạn chế/xóa ở nguồn.

### Runbook

1. Xác định **backup_ref, tenant, source asset, policy version, target vaults, time window**.
2. Dừng/giới hạn thao tác sai đang diễn ra theo quyền; không xóa ngẫu nhiên để “dọn”.
3. Bảo vệ evidence metadata tối thiểu và integrity; tránh log raw backup bytes.
4. Kiểm lý do: retention drift, chain, scheduler, lock, admin action, vendor error, restore clone.
5. Với xóa quá sớm: đánh giá recovery points còn lại, mức ảnh hưởng RPO/RTO, khả năng hợp lệ để khôi phục.
6. Với giữ quá hạn: kiểm hold/lock/obligation, ưu tiên cleanup bản eligible và hạn chế access.
7. Với restore hồi sinh dữ liệu: quarantine environment, áp current deletion ledger/ACL, kiểm cache/index/egress.
8. Kiểm cross-region, offsite, test clones, logs và processor copies.
9. Đánh giá nghĩa vụ thông báo/ứng phó theo dữ liệu và pháp luật áp dụng với người có thẩm quyền.
10. Sửa policy engine, job, IAM, evidence collector hoặc backup architecture; regression test.
11. Báo **scope đã xử lý, bản còn pending/unknown và tác động lên khả năng restore**.

Một backup hoàn nguyên trái chính sách có thể đe dọa privacy; nhưng xóa vội mọi backup đang khóa hoặc có hold cũng có thể làm mất chứng cứ/phục hồi. Cần **data owner, security, privacy, SRE và retention/legal reviewer** cùng quyết định theo phạm vi.

## 42. Ma trận kiểm thử Backup retention

Tất cả test dùng **synthetic fixtures, test vaults và test workload identities**; không xóa backups production chỉ để chứng minh rule.

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Backup chưa đến hạn | `KEEP`, không enqueue purge |
| Backup đến hạn, không hold/lock/dependency | Được đưa tới kế hoạch purge có review |
| Full base còn incremental active phụ thuộc | `DEPENDENCY_BLOCKED` |
| PITR còn recovery window nhưng thiếu log segment | Restore readiness test fail |
| Weekly copy đồng thời thuộc monthly tier | Không purge khi monthly còn hiệu lực |
| Hold còn hiệu lực | `HOLD_REVIEW` / restrict, không xóa |
| Hold service timeout | Không tự coi không hold |
| Immutable lock chưa hết | `LOCKED`, ghi mốc và evidence |
| Bản locked đã quá scheduled expiry | Ghi pending/exception, không giả purge |
| Provider trả 202/204 cho purge | Ghi request/target outcome theo semantics, chưa claim physical wipe |
| Provider timeout sau submit | Idempotent state check/retry, không double-delete ngoài scope |
| Inventory thiếu backup offsite | Coverage gap được phát hiện |
| Cross-region copy không theo policy | Review/incident và remediation |
| Backup chứa dữ liệu tenant khác | Không restore vào nơi tenant A có thể xem |
| Backup admin dùng account chưa duyệt | Deny và audit |
| Key rotation xong nhưng old backup còn cần old key | Restore test và key scope hợp lệ |
| Crypto erase một key dùng chung | Policy chặn nếu làm mất data còn nghĩa vụ |
| Source xóa DOC-X sau snapshot | Bản backup có thể còn theo retention, restore ledger phải áp |
| Restore cũ mở API trước reconciliation | Release gate test fail |
| CDC update cũ đến sau tombstone | Không reinsert |
| RAG index được rebuild từ snapshot cũ | Áp current deletion/ACL trước retrieval |
| Search cache trả old record | Verification fail |
| Restore drill tạo temp DB quá TTL | Cleanup alert, không để raw vô hạn |
| Production data vào CI artifact từ restore test | DLP/log/test control fail |
| AI provider nhận raw test copy chưa duyệt | Egress policy fail |
| Backup logs chứa secret | Incident/privacy finding |
| Deletion audit ghi raw document | Schema/logging test fail |
| Processor ACK nhận request nhưng backup pending | Không mark all copies erased |
| Locked backup hết hiệu lực nhưng cleanup job offline | Pending + alert |
| Backup job “success” nhưng restore không đọc được | Integrity/restore test fail |
| Retention console đổi mà copy cũ không đổi | Drift evidence/report |
| Object delete marker che old version | Version validation fail |
| Replication truyền xóa nhầm sang offsite | Recovery design test phát hiện |
| Offsite copy được xóa, local còn | Target reconciliation chưa complete |
| Backup metadata asset_ref bị trùng giữa tenants | Scope validation bắt lỗi |
| Backup không có owner/policy | Inventory review, không purge tùy ý |
| Deleted source được restore rồi export bởi service cũ | Privacy restore gate chặn |
| Audit evidence hết hạn | Áp retention riêng/hold, không giữ mãi |
| Backup purge verified nhưng physical GC chưa đo được | Báo scope chính xác, không claim overwrite bytes |

### Nhóm kiểm thử

1. **Policy/authorization:** ownership, classification, tenant, purpose, hold.
2. **Retention selection:** tier windows, effective expiry, lock/exception.
3. **Recovery dependency:** full/incremental/diff/PITR/logs.
4. **Provider execution:** API semantics, retries, idempotency, offsite.
5. **Restore/verification:** RPO/RTO, integrity, deletion ledger, ACL.
6. **Privacy lifecycle:** logs, BI/RAG, test clone, processor, backup versions.
7. **Evidence/reporting:** pending, unknown, authorization, per-target receipts.

## 43. Synthetic canary và test phục hồi đúng quyền

Tạo dữ liệu kiểm thử không thật:

```json
{
  "tenantRef": "TENANT-TEST-A",
  "assetRef": "DOC-TEST-104",
  "sourceRevision": 5,
  "fakeContact": "synthetic-backup@example.test",
  "fakeDocumentText": "SYNTHETIC_BACKUP_CANARY_9Q5",
  "fakeToken": "FAKE_BACKUP_TOKEN_9Q5",
  "classification": "RESTRICTED_TEST"
}
```

### Bài test

```text
GIVEN full F0 + incremental I1,I2,I3
 AND restore point R3 còn hiệu lực cần đủ F0..I3
WHEN retention job muốn purge F0 vì timestamp đã cũ
THEN quyết định DEPENDENCY_BLOCKED
 AND restore point R3 vẫn khôi phục được

GIVEN backup B0 được tạo trước khi DOC-TEST-104 bị xóa
 AND deletion ledger có tombstone revision=6
WHEN B0 được restore trong vùng cách ly
THEN apply deletion ledger và current ACL trước serving
 AND DOC-TEST-104 không thể đọc qua API/search/RAG

GIVEN một versioned object store có older backup versions
WHEN xóa current marker
THEN verifier KHÔNG kết luận all versions purged
 AND ghi target pending nếu old versions còn

GIVEN processor xác nhận chỉ RECEIVED deletion request
WHEN reporting job tổng hợp các bản sao
THEN processorState=PENDING
 AND all_copies_deleted != true

GIVEN synthetic backup chứa fakeToken
WHEN restore drill chạy
THEN logs, APM, evidence và CI artifacts
 không được tự sao fakeToken ra sink ngoài contract
```

**Giới hạn:** Không thấy canary ở những sink đã kiểm không chứng minh mọi hệ production hay thiết bị offline đều sạch. Mỗi test cần ghi backup policy/version, source revision, target, verifier và công nghệ triển khai cụ thể.

## 44. Lộ trình triển khai Backup retention

### Pha 1 — Inventory và recovery requirements

1. Liệt kê primary assets, derived data, backup sets, copies, processors.
2. Gắn classification, purpose, owner, tenant và retention obligations.
3. Ghi recovery scenarios, mục tiêu RPO/RTO và window cần thiết.
4. Phân loại full/incremental/PITR/snapshot/immutable/offsite.
5. Xác định current gaps: unknown copies, retention lock drift, raw logs.

### Pha 2 — Policy và kiến trúc

6. Duyệt retention tiers theo risk và chi phí, không chọn số ngày tùy ý.
7. Map logical assets sang physical backup sets/dependency graphs.
8. Thiết kế keys, IAM, vault separation, DR/offsite/processor constraints.
9. Version policy, hold registry, lifecycle state machine và catalog.
10. Thiết kế purge plan, scheduler, retries, per-target evidence.
11. Xây authoritative deletion ledger và restore quarantine/reconciliation.
12. Giới hạn/log backup operations bằng structured metadata, không raw.

### Pha 3 — Kiểm chứng và vận hành

13. Test chain/PITR integrity với synthetic data.
14. Test restore cả recoverability và privacy lifecycle.
15. Rollout retention jobs có dry-run, owner approval khi rủi ro cao.
16. Đối soát inventory với provider copy listings và offsite vaults.
17. Dọn test/DR clones và các bản lịch sử đủ điều kiện.
18. Theo dõi pending/hold/lock/dependency với người xử lý cụ thể.
19. Rà khi dataset, purpose, classification, region, vendor hoặc key thay đổi.
20. Diễn tập sự cố ransomware và restore từ old snapshot.
21. Báo số liệu với ngữ nghĩa outcome chính xác.
22. Không giữ “backup tạm” vĩnh viễn vì không có owner.

### Tránh triển khai cron xóa theo tuổi file

Một câu lệnh “xóa mọi file cũ hơn N ngày” có thể phá incremental/PITR chains, bỏ qua holds, retention lock và copies khác, hoặc xóa nhầm tenant. Cron có thể là **cơ chế kích hoạt đánh giá policy**, không phải toàn bộ logic quyết định.

## 45. Những lỗi thiết kế thường gặp

1. **Dùng RPO làm backup retention** dù chúng khác nhau.
2. **Dùng RTO như thời hạn giữ dữ liệu**, không liên quan.
3. **Coi replica là backup độc lập**, xóa/corruption vẫn lan.
4. **Coi snapshot là full copy offsite**, bỏ failure domain.
5. **Đặt retention theo tên job**, bỏ provider effective state.
6. **Xóa full base khi incremental còn cần**, phá chain.
7. **Prune WAL trước khi PITR window hết**, mất khả năng restore.
8. **Đếm số file backup mà không thử restore**, tạo cảm giác an toàn.
9. **Coi backup job SUCCESS là recoverability PASS**.
10. **Chỉ có một recovery point**, không chịu được corruption phát hiện muộn.
11. **Giữ mọi backup vĩnh viễn “cho chắc”**, trái minimization.
12. **Tạo bản monthly từ daily nhưng không ghi tier overlap**.
13. **Không ghi owner, purpose và classification cho backup set**.
14. **Không inventory offsite/cross-region copies**.
15. **Không xem VM snapshot của migration/upgrade là backup copy**.
16. **Khôi phục production vào laptop/CI không kiểm soát**.
17. **Không dọn test restore environment**, lưu raw quá hạn.
18. **Row-level app authz được coi bảo vệ quyền backup admin**.
19. **Không phân biệt tenant khi restore shared snapshot**.
20. **Khóa backup bằng một key dùng chung rồi destroy để xóa một record**.
21. **Disable key bị coi là physical erase**, còn key backup/plaintext.
22. **Immutable lock được đặt quá dài không review**, tạo retention vượt nhu cầu.
23. **Nhìn quá hạn là cố purge dù có hold hợp lệ**, phá nghĩa vụ giữ.
24. **Hold toàn bộ hệ vô hạn vì một vụ việc**, thiếu scope/review.
25. **Xóa primary rồi báo all copies deleted**, backup còn raw.
26. **Restore snapshot trước deletion nhưng không áp ledger**, hồi sinh dữ liệu.
27. **Ledger cũng nằm trong snapshot cũ**, mất quyết định xóa mới.
28. **Rebuild search/RAG từ snapshot cũ**, lộ dữ liệu đã revoke.
29. **Cho download/export trước restore gate**, quá muộn để ngăn.
30. **CDC replay stale update**, dữ liệu được tạo lại.
31. **HTTP 204 purge được coi mọi physical blocks đã ghi đè**.
32. **Xóa object marker nhưng older versions còn**.
33. **Quên provider GC/dedup**, hiểu sai thời điểm giải phóng.
34. **Backup encryption được coi đủ thay authorization/recipient**.
35. **Quên recovery key**, backup không restore được.
36. **Chỉ một production admin kiểm cả backup và keys**, blast radius lớn.
37. **Không kiểm key access logs**, không phát hiện restore bất thường.
38. **Dùng backup để làm analytics/dev**, đổi purpose ngoài phê duyệt.
39. **Backup logs có raw token/request**, làm tăng rủi ro.
40. **Không xem processor backup retention**, thiếu ACK/contract.
41. **Không có status PENDING/UNKNOWN**, báo cáo xanh giả.
42. **Expiry trigger bị coi purge complete**, bỏ scheduler/verification.
43. **Chính sách mới được coi thay mọi bản cũ**, bỏ retention lock.
44. **Không quản lý IAM của purge**, actor tự force delete.
45. **Không kiểm idempotency/retry**, gây xử lý sai target.
46. **Không gắn source revision/policy version**, phục hồi và audit mơ hồ.
47. **Không tính phần copy data test/DR**, retention thực tế lớn hơn policy.
48. **Không tách backup retention và audit-evidence retention**.
49. **Chỉ đo storage cost**, không đo khả năng phục hồi/privacy.
50. **Báo 100% deleted khi chưa kiểm bản offline/vendor**, thiếu trung thực.

## 46. Bài thực hành tổng hợp: Backup retention cho nền tảng xác minh

Một nền tảng hỗ trợ và xác minh có các tài sản:

- **A — Customer profile:** email, phone, account ref và phân loại nội bộ/hạn chế theo trường.
- **B — Support case:** ticket, assignment, tenant, status.
- **C — Identity document:** ảnh giấy tờ restricted dùng một purpose xác minh.
- **D — OCR text:** dẫn xuất từ C, có thể chứa PII.
- **E — Verification result:** trạng thái được dùng ở workflow khác với retention riêng.
- **F — Transactional DB:** chứa A/B/E, đôi khi references tới C/D.
- **G — Object storage:** ảnh và tài liệu, versioned bucket.
- **H — Search/RAG/BI:** indexes, chunks, aggregates, raw extracts.
- **I — Logs/APM:** request traces, error logs, audit.
- **J — Backups:** full weekly, incremental daily và PITR archived logs.
- **K — DR/offsite vault:** một immutable cross-region copy.
- **L — Processor:** OCR vendor, AI provider và subcontractors.
- **M — Test/restore:** VM/DB clones sau restore drills.
- **N — Governance:** retention policies, holds, deletion ledger, approvals và evidence.

### Tình huống

1. F có full backup F0, incremental I1–I6; recovery point R6 còn hiệu lực cần F0 và các segments.
2. Console báo F0 “đã hết daily retention” nhưng nó được chọn làm base của R6.
3. K giữ một bản F0 với immutable lock dài hơn policy hiện hành.
4. C/D đã hết purpose và đủ điều kiện xóa ở primary; E có purpose/retention độc lập.
5. G có object versions của C; deletion ở primary chỉ tạo delete marker.
6. Backup F0 có C/D, còn deletion ledger chứa quyết định ở revision mới hơn F0.
7. DR team định phục hồi F0 vào M và mở ứng dụng ngay cho người dùng.
8. H chứa raw OCR do logging bug và có backup riêng trong L.
9. Processor OCR trả `RECEIVED` cho yêu cầu xóa nhưng chưa xác nhận backup.
10. Nhóm phát triển muốn giảm bill bằng cách xóa toàn bộ backup cũ hơn 14 ngày.
11. Một bản BI export của H nằm trong shared drive không có expiry.
12. Security muốn dùng immutability chống ransomware nhưng privacy cần giảm giữ dữ liệu dư.

### Nhiệm vụ

1. Lập **inventory/lineage** cho A–N, backup sets, source/derived assets, locations và owners.
2. Phân biệt retention A/B/C/D/E với retention J/K/M/I.
3. Định nghĩa recovery scenarios, RPO/RTO và window khác nhau.
4. Vẽ full/incremental/PITR dependency cho F0/I1–I6.
5. Quyết định có được xóa F0 theo daily tier không; nêu bằng chứng.
6. Mô tả cách xử lý K khi immutable lock chưa hết: protection, evidence và mốc review.
7. Thiết kế backup retention YAML cho F/G cùng policy owner, hold, copies và restore gate.
8. Đề xuất deletion ledger/copy reconciliation cho C/D, không làm mất E đúng purpose.
9. Viết restore runbook từ F0 vào M mà không tái phục vụ C/D bị xóa.
10. Thiết kế test về object versions, CDC, cache, RAG và offsite processor copies.
11. Xử lý log raw tại H và backup log, bảo vệ audit hợp lệ.
12. Lập ít nhất ba test dương, tám test âm, một test restore và một canary.
13. Đề xuất metrics và evidence chứng minh backup vẫn phục hồi được sau pruning.
14. Viết báo cáo trạng thái trung thực, không nói mọi bản đã mất khi K/L còn pending.

### Hướng giải tham khảo

| Vấn đề | Quyết định đúng hướng | Lý do |
| --- | --- | --- |
| F0 quá daily expiry nhưng là base của R6 | `DEPENDENCY_BLOCKED` | Xóa F0 làm hỏng R6 trừ khi đã rebase/kiểm |
| K còn immutable lock | `LOCKED/CONTROLLED_PENDING_EXPIRY` | Không giả claim purge |
| C/D hết purpose | Xử lý primary/derived; kiểm backup lifecycle | Source deletion và backup retention khác |
| E còn purpose | Giữ theo policy E | Không tự xóa kết quả hợp lệ khi C/D hết hạn |
| G có old object versions | Kiểm eligible versions và lock | Delete marker không xóa các version |
| F0 restore | Quarantine + apply authoritative ledger | Không hồi sinh C/D |
| H có raw OCR logs | Incident/data inventory; restrict và cleanup theo policy | Log/backup là bản sao |
| L chỉ `RECEIVED` | `PROCESSOR_ACK_PENDING` | Chưa chứng minh backup/subprocessor xử lý |
| M restore clone | TTL, owner, no public egress, cleanup | Test tạo bản mới |
| BI export không expiry | Copy inventory, recipient, scope và retention review | Không tự thuộc backup retention |
| Security muốn immutable | Lock duration được duyệt theo risk + recovery | Cân bằng phục hồi và minimization |
| Developer muốn xóa tất cả cũ | **Không cho blanket purge** | Có chain, hold, lock, policy khác |

**Ba test dương:** Những recovery points còn hiệu lực restore được sau cleanup; source C/D bị xóa đúng scope mà E được giữ hợp lệ; restore gate từ F0 tái áp deletion và ACL trước serving.

**Tám test âm:** F0 base bị purge; thiếu PITR segment; xóa nhầm tenant khác; provider lock được xem là purge success; delete marker ở G bị coi all versions erased; raw OCR trong restored log được export; RAG rebuild trả C/D; K offsite copy thiếu inventory; L nhận request bị coi completed; M clone quá TTL; audit đính raw tài liệu; restore mở endpoint trước gate.

**Test canary:** Synthetic document/token xuất hiện trong source test và backup test nhưng **không** được leak qua telemetry, test recipients hoặc serving sau khi deletion ledger áp đúng.

### Báo cáo mẫu

```text
Policy scope: RESTRICTED_CASE_RECOVERY
Backup sets reviewed: F0, I1..I6, PITR segments, K offsite
Policy version: BACKUP-RESTRICTED-CASE-V1 (example)

Verified:
- Recovery dependency of R6 includes F0.
- F0 purge deferred under chain requirement.
- Primary C/D deletion decision and source revision recorded.
- Restore gate design requires current deletion ledger.

Pending/unknown:
- K immutable copy expiry and provider verification.
- G old object versions.
- Processor OCR backup/subprocessor confirmation.
- M test clone cleanup evidence.
- H legacy raw log copies.

Conclusion: BACKUP_RETENTION_RECONCILING.
Không có cơ sở tuyên bố ALL_BACKUP_COPIES_PURGED.
```

Đây chỉ là **dữ liệu và báo cáo giả định**, không chứng minh hệ thống thực tế nào đã đạt tuân thủ.

## 47. Câu hỏi tự kiểm tra

1. RPO 15 phút có nghĩa backup retention phải đúng 15 phút không?
2. Snapshot trong cùng storage có mặc nhiên chống được sự cố mất storage không?
3. Full backup hết daily tier có thể xóa dù recovery point còn phụ thuộc không?
4. Backup job báo SUCCESS có chứng minh restore chạy được không?
5. Replica đồng bộ có đủ thay recovery copy trước sự cố xóa nhầm không?
6. Đổi console policy có làm mọi locked copy cũ thay expiry ngay không?
7. Xóa row khỏi primary có tự xóa backup trước đó không?
8. Delete marker ở object store có chứng minh old versions mất không?
9. Disable một KMS key có chứng minh mọi plaintext copies đã bị xóa không?
10. Một processor trả 204 có tự chứng minh subprocessor và immutable backups đã xóa không?
11. Backup restore có cần đối soát current deletion ledger và ACL trước phục vụ không?
12. Test restore trong vùng cách ly với synthetic canary có giúp đánh giá cả khôi phục và privacy không?
13. Có thể giữ audit metadata tối thiểu theo retention riêng mà không giữ raw backup content không?
14. Backup copy có legal hold được duyệt có cần review scope và expiry riêng không?
15. Một event `PURGE_REQUESTED` có phải bằng chứng `PURGED_WITH_SCOPE` không?
16. Việc giữ backup lâu hơn tự động giảm mọi rủi ro an ninh không?

**Đáp án:** Câu 1–10, 15 và 16 là **không**; câu 11–14 là **có**. Điều quan trọng là phân biệt **mục tiêu phục hồi, thời hạn giữ, khả năng thực thi xóa và bằng chứng sau kiểm chứng**.

## Ghi nhớ

**Backup retention là một quyết định vòng đời về recovery copies**, không phải con số ngày mặc định, không đồng nghĩa RPO/RTO và cũng không tự giải quyết việc xóa dữ liệu khi hết mục đích. Hãy bắt đầu bằng **inventory, classification, purpose, owner, tenant scope, recovery scenarios, policy version và chain/PITR dependencies**; sau đó thiết kế **retention tiers, offsite/immutable copies, legal holds, encryption/key lifecycle, least-privilege access và target-level verification**. Bản **đã hết hạn** chưa chắc **đủ điều kiện purge** vì còn dependency/hold/lock, và API **purge accepted** chưa chứng minh bản đã được xử lý mọi nơi. **Primary deletion không tự xóa lịch sử trong backup**; khi restore phải **cách ly, tái áp deletion ledger, classification, ACL, grant revoke, rebuild caches/search/RAG và kiểm chứng trước serving**. Quản lý cả **logs, test clones, object versions, offsite/processor copies và audit evidence** với retention riêng; ghi **PENDING/UNKNOWN/EXCEPTION** trung thực, không tự tuyên bố “all copies deleted”. Mục tiêu là **giữ đúng khả năng khôi phục cần thiết với mức dữ liệu và thời hạn tối thiểu được duyệt, đồng thời ngăn các bản backup trở thành đường vòng để tiếp tục sử dụng thông tin đã hết mục đích**.
