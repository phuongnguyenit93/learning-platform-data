# Giảm snapshot: tối thiểu hóa bản chụp lưu trữ mà vẫn khôi phục được dữ liệu

**Giảm snapshot (snapshot minimization)** là việc chủ động giới hạn **số bản chụp, phạm vi dữ liệu, thời điểm tạo, thời gian tồn tại và số nơi sao chép snapshot** theo nhu cầu khôi phục, nghĩa vụ lưu giữ và rủi ro thực tế. Mục tiêu không chỉ là tiết kiệm dung lượng; mục tiêu còn là giảm số bản sao dữ liệu nhạy cảm cần bảo vệ và giảm khả năng dữ liệu đã xóa hoặc hạn chế sử dụng xuất hiện trở lại từ ảnh chụp cũ.

Bài thuộc chương **Minimization lưu trữ** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Trong bối cảnh kiểm kê, gắn nhãn nhạy cảm, xác định mục đích xử lý và phạm vi chia sẻ, snapshot là một loại **data copy** quan trọng: thường chứa cả dữ liệu nguồn, bản ghi tạm, secret hoặc metadata tại một thời điểm. Vì vậy thiết kế snapshot phải gắn với **data inventory, data map, phân loại, quyền truy cập, masking, retention, xóa, bảo vệ log và môi trường kiểm thử** trên toàn vòng đời.

> **Nguyên tắc:** Giữ **ít snapshot nhất nhưng đủ** để đáp ứng mục tiêu khôi phục đã được phê duyệt. Không được xóa tùy tiện bản phụ thuộc, giảm tần suất đến mức không đạt RPO hoặc dùng yêu cầu tiết kiệm làm lý do bỏ qua chứng từ và nghĩa vụ lưu giữ hợp lệ.

## 1. Snapshot là gì và không phải là gì?

**Snapshot** là điểm ghi nhận trạng thái của một tài nguyên lưu trữ hoặc tập dữ liệu tại **một thời điểm logic**. Tùy nền tảng, snapshot có thể là:

- Bản chụp **block volume** hoặc virtual disk dùng cơ chế copy-on-write/redirect-on-write.
- Snapshot của **VM** gồm disk state và, nếu cấu hình hỗ trợ, trạng thái bộ nhớ hoặc cấu hình.
- Snapshot của **database** hoặc công cụ backup nhất quán với giao dịch.
- **VolumeSnapshot** của persistent volume trên Kubernetes thông qua CSI driver.
- Bản ghi phiên bản/điểm khôi phục trong object storage hoặc dịch vụ sao lưu có quản lý.
- Một **recovery point** được nhà cung cấp gọi là snapshot, nhưng cơ chế vật lý có thể khác hoàn toàn nền tảng khác.

Không nên suy từ chữ “snapshot” rằng mọi bản chụp là **một bản sao đầy đủ độc lập**. Nhiều hệ thống chỉ lưu các block đã thay đổi và chia sẻ block với snapshot trước. Một số khác tạo dữ liệu riêng hoặc truyền snapshot sang vùng khác. Chi phí vật lý, quyền xóa và phụ thuộc restore cần được xác minh theo **cơ chế thực tế**.

### Snapshot khác backup, archive và replication

| Cơ chế | Mục đích chính | Điểm cần hiểu |
| --- | --- | --- |
| **Snapshot** | Khôi phục trạng thái tại một recovery point. | Có thể nằm cùng storage/failure domain, phụ thuộc block và metadata của nguồn. |
| **Backup độc lập** | Phục hồi khi nguồn chính hoặc vùng lưu nguồn bị mất/hỏng. | Phải kiểm tra cô lập, quyền, khóa, địa điểm, tính toàn vẹn và khả năng restore. |
| **Replication** | Duy trì bản sao cập nhật để tăng khả dụng hoặc phục vụ đọc. | Lỗi logic/xóa nhầm có thể nhân bản sang replica. |
| **Point-in-time recovery (PITR)** | Khôi phục database tới một điểm thời gian trong khoảng hỗ trợ. | Thường cần base backup/snapshot và log giao dịch liên tục, còn đọc được. |
| **Archive** | Giữ hồ sơ cần truy xuất trong thời gian dài hoặc ít sử dụng. | Không mặc nhiên phục hồi dịch vụ nhanh, không thay thế kế hoạch DR. |
| **Object versioning** | Truy cập các phiên bản object theo lịch sử. | Có thể làm tăng lưu bản cũ, cần lifecycle và bảo vệ xóa theo quy định. |

**Snapshot không tự là một chiến lược backup đầy đủ.** Nếu snapshot, dữ liệu gốc và tài khoản quản trị cùng một ranh giới bảo mật, một lỗi phá hoại hoặc sự cố vùng có thể ảnh hưởng tất cả. Kể cả snapshot được gọi là “immutable”, cần kiểm tra nó thực sự chống được thao tác nào và có độc lập với quyền quản trị nguồn hay không.

## 2. Vì sao số snapshot thường phình to?

Những nguyên nhân thường gặp:

1. **Tạo theo lịch nhưng không có TTL:** job chạy mỗi giờ, bản cũ không được đánh giá để xóa.
2. **Tạo snapshot trước mọi thay đổi:** deploy, patch, migration, release đều tạo bản chụp; bản “tạm” tồn tại lâu dài.
3. **Mỗi nhóm tự tạo bản riêng:** vận hành, DBA, bảo mật, BI và nhà cung cấp cùng giữ một tập dữ liệu.
4. **Clone phục vụ test/debug:** snapshot production được sao ra staging hoặc máy cá nhân rồi quên dọn.
5. **Nhiều vùng/địa điểm:** snapshot đồng bộ hoặc copy cross-region không được ghi trong data map.
6. **Giữ theo tâm lý “biết đâu cần”:** không có mục đích, thời hạn hoặc owner chịu trách nhiệm.
7. **Nhầm snapshot với yêu cầu chứng từ:** giữ toàn bộ ảnh database nhiều năm dù chỉ một tập hồ sơ phải lưu.
8. **Không xóa được vì phụ thuộc kỹ thuật:** incremental chain, clone/volume đang tham chiếu hoặc trạng thái lock.
9. **Quyền không rõ:** không ai được phép phê duyệt xóa, nên cleanup bị trì hoãn vô hạn.
10. **Không đo restore:** đội vận hành không tin bản chụp nào có thể khôi phục, nên giữ tất cả.

Hậu quả là **dung lượng/cost tăng**, số nơi chứa dữ liệu nhạy cảm tăng, thời gian tìm đúng recovery point dài hơn và khả năng lộ dữ liệu cũ trong export, restore hoặc môi trường test cao hơn.

## 3. Bắt đầu từ câu hỏi: snapshot phục vụ mục đích gì?

Mỗi nhóm snapshot phải có **mục đích rõ ràng**, thay vì một chu kỳ sao lưu đồng nhất cho toàn bộ hệ thống.

| Mục đích | Câu hỏi thiết kế | Chính sách có thể khác |
| --- | --- | --- |
| Khôi phục lỗi thao tác gần đây | Cần quay về những điểm nào, trong bao lâu? | Recovery point dày gần hiện tại, thời gian giữ ngắn. |
| Khôi phục lỗi logic phát hiện muộn | Thường phát hiện sau bao lâu? | Một số điểm cũ hơn và khả năng PITR/transaction log. |
| Khôi phục sau ransomware/phá hoại | Nguồn và bản chụp có thể cùng bị chiếm quyền không? | Recovery copy độc lập/được bảo vệ, thử restore. |
| Disaster recovery theo vùng | Có cần khôi phục khi một vùng storage mất? | Bản copy ở vùng/tài khoản/failure domain phù hợp. |
| Hỗ trợ rollback migration | Cần giữ snapshot đến khi nào xác nhận migration thành công? | Snapshot theo release ID với expiry sau giai đoạn xác minh. |
| Kiểm thử phục hồi | Cần bộ dữ liệu có đặc điểm gì? | Synthetic snapshot/test dataset theo kiểm soát, không giữ production đầy đủ mặc định. |
| Đối soát/chứng từ | Dữ liệu nào phải giữ theo nghĩa vụ thực tế? | Có thể lưu **hồ sơ chọn lọc** thay vì full system snapshot. |

Một snapshot phục vụ **recovery** có thể chứa dữ liệu quá mức nếu được tái sử dụng cho **analytics** hoặc **debug** mà không đánh giá lại. Không dùng một snapshot “đang có” như giấy phép cho mục đích mới.

## 4. BIA, RPO và RTO quyết định số điểm khôi phục cần thiết

Trước khi giảm tần suất hoặc thời hạn giữ snapshot, cần làm **Business Impact Analysis (BIA)** cho quy trình phụ thuộc dữ liệu.

- **RPO — Recovery Point Objective:** giới hạn mất dữ liệu mục tiêu, thường biểu diễn như khoảng thời gian giữa điểm dữ liệu có thể khôi phục và sự cố.
- **RTO — Recovery Time Objective:** mục tiêu thời gian để khôi phục dịch vụ đến mức sử dụng được đã định.
- **Maximum tolerable interruption:** khoảng gián đoạn tối đa nghiệp vụ còn chịu được theo tiêu chí tổ chức.
- **Detection delay:** thời gian thông thường cần để phát hiện hỏng dữ liệu/xóa nhầm; ảnh hưởng số điểm cũ phải còn.
- **Restore confidence:** có bằng chứng snapshot, log giao dịch, khóa và công cụ thật sự khôi phục được không?

Ví dụ giả định:

| Quy trình | Yêu cầu minh họa | Ý nghĩa với snapshot |
| --- | --- | --- |
| Tạo đơn đang hoạt động | RPO vài phút theo BIA được phê duyệt. | Snapshot hàng ngày **đơn lẻ** có thể không đủ; cân nhắc transaction log/PITR hoặc cơ chế khác đã kiểm chứng. |
| Báo cáo tổng hợp tái tạo được | Có thể chạy lại trong khung cho phép. | Có thể không cần nhiều bản chụp warehouse riêng nếu nguồn còn và thời gian tái tạo phù hợp. |
| Kho tài liệu hợp đồng | Cần phục hồi khi xóa nhầm và bảo toàn hồ sơ. | Có thể ưu tiên version/recovery copy theo nghĩa vụ, kiểm soát quyền và tài liệu gốc. |
| Cache kết quả tìm kiếm | Tái tạo được từ nguồn trong thời gian phù hợp. | Có thể loại khỏi snapshot nếu năng lực rebuild đã thử. |
| Sổ cái giao dịch | Cần dữ liệu chính xác và đối soát. | Snapshot phải có điểm nhất quán; có thể cần log giao dịch và bằng chứng độc lập. |

**Giảm snapshot mà không chứng minh vẫn đáp ứng RPO/RTO là rút bớt bảo vệ, không phải minimization có kiểm soát.** Ngược lại, giữ nhiều bản chụp không tự giúp RTO nếu phục hồi mất hàng giờ, thiếu key hoặc bản snapshot lỗi.

## 5. Kiểm kê snapshot như một loại data copy

Một inventory hữu ích phải ghi từng snapshot/recovery point quan trọng hoặc ít nhất **nhóm chính sách + danh sách bản thực tế**.

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `snapshot_id` | Định danh không nhầm lẫn. | `snap_orders_20261130_0100` |
| `source_asset_id` | Nguồn nào được chụp? | `orders_primary` |
| `source_version_or_time` | Điểm dữ liệu được ghi lại. | `2026-11-30T01:00:00Z` |
| `purpose` | Khôi phục/rollback/DR/test? | `OPERATIONAL_RECOVERY` |
| `business_owner` | Ai quyết định nhu cầu và retention? | Fulfillment |
| `technical_owner` | Ai vận hành snapshot, restore và xóa? | Platform SRE |
| `classification` / `categories` | Loại và mức bảo vệ dữ liệu trong bản chụp. | `CONFIDENTIAL`, `PERSONAL` |
| `storage_location` | Region/account/bucket/volume/failure domain. | Vùng đã duyệt |
| `snapshot_type` | Full, incremental, COW hoặc cơ chế nhà cung cấp. | `incremental_managed` |
| `dependency_refs` | Phụ thuộc vào base/block/log/clone nào? | Recovery chain reference |
| `retention_policy_id` | Chính sách áp dụng và phiên bản. | `orders_recovery_v3` |
| `expires_at` / `hold_state` | Mốc dọn và trạng thái giữ hợp lệ. | Có ngày hết hạn |
| `access_policy` | Ai có quyền đọc, copy, restore, delete? | Restricted restore role |
| `last_restore_test` | Bằng chứng kiểm thử khả năng phục hồi. | Drill ID |
| `deletion_status` | Đã lên lịch, đang chờ, lỗi, đã xác minh. | `PENDING` |

**Không đưa dữ liệu cá nhân thật vào inventory** chỉ để minh họa. Nếu cần bằng chứng chi tiết, đặt trong kho có quyền và retention riêng. Snapshot có thể chứa secret và thông tin định danh, dù người tạo chỉ ghi tên “test-snap”.

### Metadata policy mẫu

```yaml
snapshot_group_id: orders_primary_recovery
source_asset_id: orders_primary
purpose: OPERATIONAL_RECOVERY
business_owner: fulfillment_team
technical_owner: platform_sre
data_classification: CONFIDENTIAL
category_tags: [PERSONAL, TRANSACTIONAL, FINANCIAL]
recovery_targets:
  rpo: "Theo BIA đã phê duyệt"
  rto: "Theo diễn tập và mục tiêu đã phê duyệt"
strategy:
  snapshot_schedule: "Theo nhu cầu đã đo"
  transaction_log_recovery: "Đánh giá nếu cần PITR"
  independent_recovery_copy: required_by_risk_review
retention_policy_ref: orders_recovery_policy_v3
dependency_handling: provider_aware
hold_state: NONE
inventory_scope:
  - primary_snapshots
  - cross_region_copies
  - restore_test_clones
  - backup_catalog
  - temporary_migration_snapshots
review_triggers:
  - new_sensitive_field
  - new_copy_destination
  - rpo_or_rto_change
  - restore_test_failure
  - retention_requirement_change
```

Đây là **hồ sơ thiết kế**, không phải cấu hình sao lưu chạy được trên cloud hoặc database cụ thể.

## 6. Data map: snapshot không tồn tại đơn độc

Một hệ thống có thể tạo **snapshot nguồn**, **copy sang nơi khác**, **clone để restore/test**, **archive**, **temporary disk** và **backup catalog**. Mỗi bản là một chỗ dữ liệu có thể tồn tại.

```mermaid
flowchart LR
    APP["Order API / nghiệp vụ"] --> DB[("Orders Database")]
    DB --> SN[("Snapshot / recovery points")]
    DB --> LOG[("Transaction logs / WAL")]
    SN --> DR[("Recovery copy khác failure domain")]
    SN --> CL["Restore/clone được duyệt"]
    CL --> TEST[("Môi trường kiểm thử cô lập")]
    SN --> CAT[("Catalog + metadata")]
    DB --> ANA[("Analytics có projection")]
    SN --> EXP["Export/backup sao chép ngoài luồng"]
    EXP --> AUD["Review bản sao ngoài chính sách"]
    DR --> REST["Quy trình restore + reconcile xóa"]
    LOG --> REST
```

Sơ đồ có cả luồng **được kiểm soát** và một đường export cần được phát hiện/kiểm tra; không khuyến nghị tạo toàn bộ bản sao mặc định. Data map phải trả lời: **ai tạo bản, nơi lưu, quyền, dữ liệu chứa, mục đích, thời gian tồn tại, đường xóa và ảnh hưởng khi nguồn bị xóa**.

Nếu một snapshot được copy qua tài khoản cloud khác hoặc dùng để tạo volume mới, việc xóa snapshot gốc **không tự xóa** bản copy hoặc volume đích. Phải theo lineage, tag, audit và hệ thống tài nguyên của nhà cung cấp.

## 7. Giảm số snapshot theo lịch và cửa sổ khôi phục

Mối quan hệ cơ bản giữa tần suất và số recovery point là:

```text
Số điểm được giữ gần đúng = ceil(khoảng thời gian giữ / khoảng tạo)
```

Công thức chỉ có giá trị **ước lượng số điểm** khi lịch đều và không có tiering, manual snapshots, copy hay giữ ngoại lệ. Không thể suy dung lượng vật lý chỉ từ số điểm.

Ví dụ một volume có lịch **mỗi giờ trong 30 ngày** có thể dẫn tới khoảng **720 recovery point** (giả định mỗi giờ thành công và mỗi điểm còn hiệu lực). Một chính sách phù hợp hơn có thể giữ:

- Một số điểm dày **trong khoảng gần hiện tại** để phục hồi lỗi thao tác.
- Điểm thưa hơn **trong khoảng nhiều ngày/tuần** cho lỗi phát hiện muộn.
- Recovery copy dài hạn **chỉ với loại dữ liệu/mục đích có căn cứ**.
- Điểm bổ sung cho migration quan trọng, có **expire sau xác minh**.

Đây là logic **tiering/rotation**, không phải đề nghị số giờ/ngày cố định cho mọi hệ thống.

### Cách tối ưu có căn cứ

1. Lấy lịch sử **đã dùng snapshot nào** khi restore, thời gian phát hiện lỗi và sự cố gần đây.
2. Xác định cần điểm phục hồi **dày đến mức nào** để đạt RPO; PITR có thể hỗ trợ độ mịn khác snapshot.
3. Xác định cần truy ngược **bao xa** để bắt lỗi phát hiện muộn.
4. Thử khôi phục theo lịch đề xuất, kể cả thời điểm gần mép cửa sổ.
5. So sánh hiệu quả và rủi ro trước khi dọn bản cũ.

**Không xóa các điểm chỉ vì “không ai restore trong tháng vừa rồi”** nếu chúng là một phần bắt buộc của kế hoạch DR, nghĩa vụ hoặc chuỗi snapshot cần thiết.

## 8. Giảm phạm vi dữ liệu được chụp: tối thiểu hóa ngay từ nguồn

Một số snapshot quá lớn vì **chụp cả tài sản**, trong khi chỉ một phần cần cho nghiệp vụ phục hồi.

| Nhóm dữ liệu trong hệ thống | Câu hỏi minimization | Phương án cần đánh giá |
| --- | --- | --- |
| Dữ liệu giao dịch còn hợp lệ | Cần những bảng/đối tượng nào để phục hồi? | Bảo vệ bằng giải pháp nhất quán với DB và phụ thuộc. |
| Cache có thể tái tạo | Có thể rebuild trong RTO không? | Có thể không snapshot nếu có phương án và test. |
| File tạm/upload dở | Có cần khôi phục trạng thái tạm? | TTL, tách volume hoặc exclude có căn cứ. |
| Debug dump/log chi tiết | Có mục đích và thời hạn riêng? | Hạn chế log PII; backup phần cần theo chính sách, tránh copy mặc định. |
| Search index | Reindex mất bao lâu, dữ liệu nguồn còn không? | Cân nhắc rebuild thay backup toàn bộ index. |
| Dataset phân tích dẫn xuất | Có thể tái tạo từ nguồn có quyền? | Giảm điểm snapshot nếu thời gian tái tạo chấp nhận được. |
| Secret/khóa/cấu hình | Có đủ dependency để phục hồi không? | Không bỏ khỏi kế hoạch DR; dùng backup bảo vệ riêng theo cơ chế phù hợp. |
| Hồ sơ phải lưu | Phần nào thực sự cần theo nghĩa vụ? | Có thể tách archival records khỏi snapshot vận hành dài hạn. |

**Cẩn trọng:** Exclude một thư mục hoặc bảng không được làm mất khả năng phục hồi nhất quán. Chẳng hạn bỏ transaction log, schema metadata, encryption key hoặc file quan hệ có thể khiến backup “nhẹ” nhưng vô dụng.

Một chiến lược tốt có thể **tách volume theo mục đích và retention** ngay từ thiết kế: dữ liệu hoạt động, cache tái tạo được, bản tạm và hồ sơ có nghĩa vụ giữ được quản lý riêng. Nhưng việc chuyển cấu trúc storage để giảm snapshot cũng cần migration an toàn và kiểm thử restore.

## 9. Full, incremental, copy-on-write và dung lượng thực

Không phải “10 snapshot của volume 1 TB = 10 TB dung lượng” trong mọi nền tảng.

| Cơ chế | Cách sử dụng dung lượng thường gặp | Rủi ro khi tối ưu |
| --- | --- | --- |
| **Full snapshot/backup độc lập** | Lưu phần dữ liệu được chụp theo từng điểm, có thể có nén. | Tốn dung lượng nếu quá nhiều bản trùng; nhưng có thể dễ tách phục hồi. |
| **Incremental backup** | Lưu phần thay đổi kể từ điểm tham chiếu theo thiết kế. | Chuỗi phụ thuộc, catalog và tính toàn vẹn quyết định restore. |
| **Copy-on-write snapshot** | Dùng block chia sẻ; khi nguồn thay đổi, block cũ được giữ lại. | Snapshot lâu không dọn có thể giữ lượng dữ liệu lịch sử lớn. |
| **Redirect-on-write** | Ghi block mới qua cấu trúc dẫn xuất của snapshot. | Hiệu năng/phụ thuộc và yêu cầu compact tùy nền tảng. |
| **Deduplication** | Nhiều điểm tham chiếu cùng block trùng. | Không tự chứng minh giảm dữ liệu logic hoặc đáp ứng chính sách xóa. |
| **Compression** | Lưu byte nén nhỏ hơn. | Không xóa nội dung không cần; còn chi phí CPU và phục hồi. |
| **Synthetic full** | Tái hợp các bản incremental thành điểm full logic. | Cần kiểm chứng khả năng restore và hoạt động catalog/chain. |

**Giảm snapshot và giảm byte là hai mục tiêu khác nhau**. Nén/dedup có thể tiết kiệm dung lượng vật lý nhưng **không giảm số recovery point chứa dữ liệu cũ** hoặc số người có quyền truy cập những điểm đó.

### Ví dụ định lượng có giả định rõ

Giả sử một tập dữ liệu có **base 600 GB**, lượng block thay đổi thực sự cần lưu mỗi ngày trung bình **12 GB**, giữ 30 ngày và không tính metadata, compression, bản copy khác:

```text
30 bản full độc lập (mô hình đơn giản):
    30 × 600 GB = 18.000 GB

1 full + 29 bản incremental, nếu mỗi ngày tạo 12 GB block mới:
    600 GB + 29 × 12 GB = 948 GB
```

**Không suy đây là tiết kiệm thực tế của mọi sản phẩm.** Block thay đổi có thể nhiều hơn dữ liệu nghiệp vụ mới (ví dụ cập nhật/compaction/index), snapshot incremental có thể chia sẻ block khác cách tính, giữ nhiều recovery point có metadata riêng và bản copy đa vùng làm thay đổi tổng dung lượng. Đo thực tế bằng **billed bytes, unique changed blocks, chain và restore test**.

## 10. Phụ thuộc snapshot: xóa một điểm có thể ảnh hưởng điểm khác

Đây là lý do giảm snapshot phải **provider-aware**.

- Với một số nền tảng, xóa snapshot cũ chỉ giảm **reference count**; block vẫn được giữ vì snapshot khác còn dùng.
- Với một số chuỗi incremental truyền thống, xóa một file backup ở giữa **có thể làm mất khả năng restore** nếu không có rebase/synthetic full/merge phù hợp.
- Với snapshot phục vụ clone/volume, bản clone đang hoạt động có thể **giữ tham chiếu hoặc ngăn xóa**.
- Với điểm phục hồi kèm transaction logs, mất một đoạn log liên tục có thể làm **đứt cửa sổ PITR** dù snapshot base còn.
- Với snapshot được bảo vệ bởi lock/legal hold, thao tác xóa có thể bị từ chối và cần được ghi nhận, không “lách khóa” bằng quyền quản trị mạnh hơn.

### Nguyên tắc trước khi xóa

1. Tra **catalog** và dependency graph do nền tảng cung cấp.
2. Xác minh recovery point nào **phải còn phục hồi được**.
3. Kiểm tra các ràng buộc base/incremental/log/clone/retention lock.
4. Ước lượng byte có thể thực sự giải phóng, không giả định bằng kích thước logical.
5. Thử **restore từ một số điểm đại diện** sau mô phỏng cleanup.
6. Sử dụng API/chức năng **retention-aware deletion/pruning** được nhà cung cấp hỗ trợ.
7. Theo dõi trạng thái cuối; yêu cầu xóa thành công chưa chắc nghĩa là mọi byte đã giải phóng ngay.

**Không tự xóa file incremental bằng thao tác filesystem** nếu công cụ backup quản lý chain qua catalog. Xóa “nhanh” ở cấp file có thể làm hỏng những recovery point còn hiệu lực.

## 11. Snapshot rotation và tiered retention

Một chiến lược hay gặp là giữ **điểm dày ở giai đoạn gần**, **điểm thưa ở giai đoạn xa** (thường gọi bằng các họ chính sách daily/weekly/monthly), và bản bảo vệ độc lập theo rủi ro.

| Tầng minh họa | Mục đích | Quyết định cần đo |
| --- | --- | --- |
| **Recent operational** | Phục hồi lỗi mới phát sinh. | Khoảng tạo, RPO, tốc độ restore, thời gian giữ ngắn. |
| **Short historical** | Lỗi được phát hiện sau vài ngày. | Số mốc cần truy ngược và khả năng PITR. |
| **Long historical, nếu có căn cứ** | DR hoặc nhu cầu hợp lệ dài hơn. | Chọn điểm thưa, phụ thuộc chain, nghĩa vụ và chi phí. |
| **Independent recovery copy** | Sự cố mất/hỏng vùng nguồn hoặc ransomware. | Cô lập quyền, vị trí, lock, khóa, test và thời hạn. |
| **Pre-change snapshot** | Rollback một migration/upgrade cụ thể. | Release ID, owner, expiry sau kiểm chứng thành công. |

**Ví dụ chính sách giả định để thảo luận**, không phải khuyến nghị thời hạn mặc định: giữ các điểm ngắn hạn theo yêu cầu phục hồi trong vài ngày, một số mốc đại diện cho các tuần tiếp theo, và không giữ điểm theo tháng nếu không có mục đích rõ. Số lượng/chu kỳ thực tế phải được phê duyệt bằng BIA, tình huống phát hiện lỗi muộn và kết quả restore.

### Tránh retention chỉ dựa vào ngày tạo

Một điểm tạo gần đây vẫn có thể chứa dữ liệu **đã hết mục đích trước khi chụp**. Ngược lại, một điểm cũ có thể thuộc chuỗi khôi phục cần thiết. Chính sách nên xét **mục đích snapshot, source, vòng đời, phụ thuộc, nghĩa vụ và trạng thái bảo vệ**, không chỉ tuổi.

## 12. Database snapshot, transaction log và nhất quán dữ liệu

Một volume snapshot chỉ phản ánh **block ở thời điểm chụp**; để phục hồi database cần xem liệu snapshot có **crash-consistent** hay **application-consistent**.

| Khía cạnh | Điều cần xác minh | Ví dụ hậu quả nếu bỏ qua |
| --- | --- | --- |
| Trạng thái transaction | Database có phục hồi được transaction đang ghi không? | Bản chụp có file dữ liệu nhưng thiếu trạng thái nhất quán. |
| Multi-volume consistency | Data file, WAL/redo log, tablespace ở nhiều volume? | Các volume được chụp lệch thời điểm. |
| PITR window | Base backup và log liên tục trong cửa sổ mục tiêu? | Không thể quay tới phút trước khi xóa nhầm. |
| Encryption keys | Key và metadata giải mã có phục hồi được? | Byte vẫn còn nhưng DB không mở được. |
| Schema/application version | Phiên bản ứng dụng tương thích điểm snapshot? | DB restore xong nhưng service lỗi migration. |
| Cross-service dependencies | Payment, queue, order, ledger có cần đối soát? | Trạng thái liên hệ không đồng nhất hoặc xử lý trùng. |

Nếu mục tiêu RPO là **vài phút**, chỉ tạo snapshot **mỗi ngày** thường không đạt nếu không có cơ chế bổ sung như transaction-log-based recovery. Đồng thời, giảm số snapshot có thể **không cần** làm giảm độ mịn PITR nếu log và base backups vẫn đáp ứng yêu cầu; phải tính tổng chi phí và rủi ro của **cả log**, không chỉ snapshot.

### Không nhầm "restore lên được" với "nghiệp vụ đúng"

Sau restore database, cần kiểm tra giao dịch trùng/mất, số tiền, currency, trạng thái đơn, kết nối nhà cung cấp và backlog. Một snapshot phục hồi thành công về mặt hạ tầng có thể vẫn chưa đáp ứng RTO/RPO hoặc tính toàn vẹn nghiệp vụ.

## 13. VM, Kubernetes VolumeSnapshot và object versioning

### VM và filesystem

Snapshot VM hữu ích cho rollback trước update hoặc migration. Tuy nhiên, giữ nhiều snapshot trong thời gian dài có thể làm tăng chi phí và độ phức tạp I/O tùy hypervisor. Snapshot của **cả VM** có thể chứa memory state, file tạm, secret hoặc dữ liệu cá nhân không cần cho mục đích rollback.

Cần xác định rõ **snapshot nào dùng cho rollback ngắn hạn** và **backup nào là phương án DR**. Sau khi xác minh bản cập nhật ổn định, dọn snapshot tạm bằng quy trình an toàn của hypervisor.

### Kubernetes/CSI

`VolumeSnapshot` thường yêu cầu CSI driver hỗ trợ và liên kết tới `PersistentVolumeClaim`. Snapshot của volume **không mặc nhiên bao gồm** toàn bộ cấu hình ứng dụng, Secret, database-level consistency hoặc các dependency bên ngoài.

Mẫu metadata mô tả mục đích (không phải YAML resource Kubernetes):

```yaml
asset: checkout-db-pvc
snapshot_reason: before_schema_migration
owner: checkout_platform
classification: CONFIDENTIAL
created_for_release: checkout-release-2026-11
expires_after_validation: true
restore_test_ref: migration_rollback_test
dependencies:
  - application_schema_version
  - database_recovery_procedure
  - encryption_key_recovery
```

Nếu cần dùng Kubernetes `VolumeSnapshot` thật, phải kiểm tra snapshot class, deletion policy của snapshot content, storage driver, RBAC, quiescing và khả năng restore thực tế. **Xóa Kubernetes object không nên được diễn giải là mọi block và copy vật lý đã biến mất** nếu provider còn retention/copy độc lập.

### Object storage/versioning

Object versioning giữ các phiên bản trước, có thể phục hồi xóa nhầm nhưng cũng **tăng dữ liệu tồn lưu**. Quy tắc vòng đời phải xét current/noncurrent versions, delete markers, multipart uploads, replication, retention lock và cơ chế archive. Không coi delete marker là bằng chứng dữ liệu của mọi phiên bản đã bị xóa.

Các tài sản này có ngôn ngữ và API riêng; trong data inventory nên tách **volume snapshot**, **object version**, **backup restore point** để tránh áp cùng một job cleanup sai loại.

## 14. Data classification và minimization trong snapshot

Một snapshot có thể **kế thừa mức bảo vệ tương ứng với nội dung nguồn**, nhưng không phải mọi bản chụp đều có cùng tập dữ liệu:

- Snapshot toàn bộ `orders` chứa số điện thoại, địa chỉ và thông tin giao dịch cần bảo vệ.
- Snapshot của báo cáo tổng hợp có thể ít PII hơn, nhưng còn nguy cơ suy luận và bí mật kinh doanh.
- Snapshot của kho mã nguồn/cấu hình có thể chứa **credential**, khóa hoặc file môi trường.
- Snapshot của filesystem có thể chứa **file xóa tạm, swap, export, debug dump hoặc cache** tùy cơ chế.
- Snapshot sinh từ staging có thể vẫn chứa production PII nếu môi trường test từng được copy từ nguồn thật.

### Nhãn không làm giảm dữ liệu trong snapshot

Gắn `RESTRICTED` chỉ định bảo vệ, **không loại dữ liệu thừa**. Minimization thực tế cần:

1. **Giảm dữ liệu nguồn** chưa có mục đích và xóa dữ liệu hết hạn theo quy trình.
2. Tách **vùng có nhu cầu retention khác nhau** để không chụp mọi loại dữ liệu cùng một lịch.
3. Chụp **phạm vi cần phục hồi** đúng nghiệp vụ và dependency.
4. Giảm **số copy, số destination và thời hạn giữ** theo BIA.
5. Không dùng snapshot production làm nguồn mặc định cho BI/test/debug.
6. Kiểm tra bản clone/export dẫn xuất có nhãn và permission riêng.

**Tối thiểu hóa không có nghĩa bỏ dữ liệu cần cho khôi phục**: khóa, schema, metadata hệ thống, transaction logs hoặc bút toán có căn cứ có thể thiết yếu. Quyết định phải cân bằng **confidentiality, integrity và availability**.

## 15. Retention và xóa dữ liệu cá nhân khi có snapshot lịch sử

Snapshot lưu **trạng thái ở thời điểm chụp**, nên có thể chứa dữ liệu người dùng đã được xóa/hạn chế khỏi production về sau.

Ví dụ:

1. Ngày D0, snapshot ghi hồ sơ người dùng còn hợp lệ.
2. Ngày D1, có yêu cầu xóa hợp lệ; production đã thực hiện.
3. Snapshot D0 vẫn giữ bản ghi trong khoảng retention.
4. Ngày D2, hệ thống restore từ D0 vì sự cố.
5. Nếu đưa dịch vụ lên ngay, record đã xóa có thể **tái xuất hiện**.

Vì vậy, việc giảm thời hạn snapshot có thể giảm thời gian tồn lưu bản cũ, nhưng **không thay thế kiểm soát restore**.

### Hai lớp biện pháp

| Lớp | Biện pháp | Giới hạn |
| --- | --- | --- |
| **Lifecycle snapshot** | Giảm thời hạn, số bản và phạm vi theo chính sách đã duyệt. | Một số snapshot có thể phải giữ vì an toàn/ nghĩa vụ và có dependency. |
| **Restore reconciliation** | Áp lại deletion/tombstone, quyền, consent/hạn chế xử lý và cập nhật sau mốc snapshot. | Cần sổ thay đổi đáng tin, phù hợp quy định và không sao chép PII vô hạn. |

Một deletion/change ledger có thể giữ **định danh tham chiếu tối thiểu, phiên bản, thời điểm, loại thao tác** theo mục đích chứng minh và phục hồi. Nó vẫn có thể liên kết tới cá nhân, nên phải có classification, quyền và retention riêng. Không lưu toàn bộ hồ sơ “đã xóa” trong ledger rồi gọi đó là minimization.

### Không hứa xóa tức thời ở mọi nơi nếu không có khả năng thực hiện

Bản snapshot bất biến/locked hoặc bản copy của đối tác có thể có vòng đời riêng. Cần mô tả trung thực **nơi đã xóa, nơi chỉ hạn chế truy cập, nơi còn giữ theo nghĩa vụ, thời hạn xóa dự kiến và quy trình xử lý sau restore**. Thỏa mãn yêu cầu pháp lý thực tế cần được đánh giá theo từng loại dữ liệu và bối cảnh, không mặc định mọi snapshot được miễn trách nhiệm.

## 16. An toàn thông tin của snapshot và quyền restore

Giảm số snapshot giúp giảm bề mặt tấn công, nhưng các điểm còn lại phải đủ an toàn để phục hồi.

| Nguy cơ | Vì sao xảy ra | Kiểm soát cần xét |
| --- | --- | --- |
| Snapshot chứa secret/PII | Chụp toàn bộ volume không lọc field. | Classification, mã hóa và scope đủ dùng; tránh copy ra test. |
| Người có quyền đọc snapshot không cần thiết | Quyền storage quá rộng. | Least privilege, tách quyền create/list/copy/restore/delete. |
| Kẻ tấn công xóa snapshot và dữ liệu nguồn | Cùng account hoặc credential. | Backup isolation, quyền xóa hạn chế, lock/immutability phù hợp. |
| Khóa giải mã mất | Không có quy trình phục hồi key. | Key management và diễn tập restore bảo vệ riêng. |
| Chia sẻ snapshot nhầm account | ACL hoặc resource sharing sai. | Duyệt recipient, kiểm tra destination và audit. |
| Snapshot clone phục vụ test bị bỏ quên | Job tạm không có owner/expiry. | TTL/cleanup, inventory tự động và kiểm tra dữ liệu giả. |
| Cross-region copy thiếu kiểm soát | Vị trí lưu và bên xử lý khác. | Data map, đánh giá địa điểm/quy định, quyền và retention. |
| Lỗi immutable policy | Không xóa được khi hết nhu cầu hoặc không chống xóa như tưởng. | Thiết kế thời hạn/khóa đúng mức, test khả năng xử lý. |

**Quyền DELETE và quyền RESTORE không nhất thiết thuộc cùng vai trò.** Một người vận hành có thể cần tạo snapshot phục vụ rollback nhưng không cần khả năng xuất một bản chụp dữ liệu khách hàng sang môi trường tự quản. Phải bảo vệ cả backup catalog, key, restore destination và audit.

## 17. Tự động hóa lifecycle: chính sách, approval và dry-run

Với nhiều nguồn dữ liệu, automation thường cần; nhưng **một job “delete snapshot older than 30 days” đơn giản có thể nguy hiểm** nếu không xét chain, lock và mục tiêu phục hồi.

Một mô hình policy-as-code **minh họa**:

```yaml
policy_id: orders_snapshot_minimization
version: 3
scope:
  asset_id: orders_primary
  approved_regions: ["region_primary", "region_recovery"]
  environment: production
recovery_requirements:
  rpo_ref: approved_bia_orders
  rto_ref: approved_dr_plan_orders
retention:
  recent_recovery_points: "Giữ theo cửa sổ đã duyệt"
  historical_points: "Giữ các mốc đại diện có căn cứ"
  pre_change_snapshots: "Hết hạn sau khi migration được xác minh"
  independent_recovery_copy: "Giữ theo threat model đã duyệt"
guards:
  require_dependency_validation: true
  require_recent_restore_evidence: true
  require_owner_approval_for_policy_change: true
  respect_legal_hold_and_provider_lock: true
  protect_last_known_good_recovery_point: true
  require_dry_run_before_prune: true
  prevent_cross_account_unapproved_copy: true
outcomes:
  - retained
  - pending_expiry
  - blocked_by_dependency
  - blocked_by_hold
  - deletion_requested
  - deletion_verified
```

Không copy YAML vào bất kỳ công cụ backup nào mà kỳ vọng nó tự chạy. Engine thật phải định nghĩa cách đọc policy, quyền quyết định và tương tác provider.

### Quy trình một đợt dọn snapshot

1. **Discover:** liệt kê snapshot cùng source, owner, loại, clone, copy và dependency.
2. **Classify:** xác định mức nhạy cảm và nhóm recovery policy.
3. **Assess:** kiểm tra RPO/RTO, căn cứ giữ, retention lock và điểm cần phục hồi.
4. **Dry-run:** tạo danh sách **candidate deletion**, danh sách giữ, nguyên nhân và ảnh hưởng dự kiến.
5. **Approve:** owner/SRE/security phê duyệt theo rủi ro, đặc biệt khi thay đổi policy.
6. **Prune qua cơ chế được hỗ trợ:** không phá chuỗi incremental hoặc dữ liệu clone.
7. **Verify:** xác minh catalog, điểm có thể restore, trạng thái xóa thực tế và dung lượng được trả lại.
8. **Reconcile:** cập nhật inventory/data map, exception và những bản còn lỗi.
9. **Review:** theo dõi các bản ngoài chính sách hoặc bản tạm mới xuất hiện.

### Pseudocode deletion có guard

```text
function planSnapshotCleanup(group, policy, approvedContext):
    snapshots = inventory.listAllCopiesAndDependencies(group)
    recoveryPlan = loadApprovedRecoveryRequirements(group)

    candidates = []
    for snapshot in snapshots:
        if snapshot.hasLegalHold or snapshot.hasProviderLock:
            continue
        if snapshot.isRequiredByRecoveryChain:
            continue
        if snapshot.isLastVerifiedRecoveryPoint:
            continue
        if not retentionExpired(snapshot, policy, approvedContext):
            continue
        if not preservesRecoveryTargetsAfterRemoval(
                snapshot, snapshots, recoveryPlan):
            continue
        candidates.append(snapshot)

    proposal = createDryRunReport(candidates, evidenceReferencesOnly=True)
    return proposal  // Chỉ là kế hoạch, chưa xóa

function executeApprovedCleanup(proposal, approver):
    require proposal.hasValidApprovalFrom(approver)
    require proposal.inventoryVersionStillCurrent
    require providerRevalidatesDependenciesAndLocks
    pruneUsingSupportedProviderAPI(proposal)
    verifyRemainingRestorePointsAndUpdateInventory()
```

Pseudocode nhấn mạnh **không xóa** trước khi có review/version và kiểm tra phụ thuộc. Trong hệ thống thật phải xử lý transaction giữa catalog/provider, retry có kiểm soát, race condition với snapshot/clone mới, quyền và tính nhất quán khi job chạy một phần.

## 18. Sơ đồ quyết định khi giảm snapshot

```mermaid
flowchart TD
    A["Khởi tạo review nhóm snapshot"] --> B["Kiểm kê tất cả recovery point và bản sao"]
    B --> C["Xác định BIA, RPO/RTO, thời gian phát hiện lỗi"]
    C --> D["Đối chiếu retention, hold và yêu cầu DR"]
    D --> E{"Có điểm đang giữ vì hold/dependency/last-good?"}
    E -- "Có" --> F["Giữ, gắn lý do và ngày review"]
    E -- "Không" --> G["Mô phỏng chính sách giữ điểm ít hơn"]
    G --> H{"Vẫn đáp ứng recoverability qua thử nghiệm?"}
    H -- "Chưa chứng minh" --> I["Tạm giữ, bổ sung restore test"]
    H -- "Có" --> J["Dry-run danh sách có thể prune"]
    J --> K["Owner/SRE duyệt theo rủi ro"]
    K --> L["Xóa bằng API hỗ trợ và kiểm tra catalog"]
    L --> M["Restore smoke test + đối soát bản sao"]
    M --> N["Cập nhật inventory, metrics và policy"]
```

Một workflow tốt phân biệt **snapshot hết hạn**, **snapshot chưa cần nhưng đang phụ thuộc**, **snapshot không được phép xóa** và **snapshot đã xóa được xác minh**. Nếu câu trả lời không rõ, dừng ở trạng thái review thay vì xóa “cho sạch”.

## 19. Đo chi phí, lợi ích và rủi ro sau tối ưu

**Số snapshot giảm** không nhất thiết khiến **dung lượng lưu giảm tương ứng**. Để đánh giá nên đo trước/sau:

| Chỉ số | Mục tiêu kiểm soát | Diễn giải thận trọng |
| --- | --- | --- |
| `snapshot_count_by_asset` | Phát hiện bản không có mục đích hoặc quá hạn. | Đếm cả manual và cross-region copies. |
| `billed_backup_bytes` | Chi phí dung lượng thực tế. | Bị ảnh hưởng bởi dedup, compression, tiering và billing model. |
| `unique_changed_bytes` | Hiểu tăng trưởng lưu lịch sử. | Khác kích thước database đang sử dụng. |
| `orphan_snapshot_count` | Bản thiếu owner/source/policy. | Không xóa ngay nếu chưa tìm dependency. |
| `snapshot_age_distribution` | Đo thời gian tồn lưu. | Điểm cũ có thể cần do DR hoặc nghĩa vụ hợp lệ. |
| `restore_success_rate` | Có thể phục hồi các điểm giữ lại? | Kèm kiểm tra dữ liệu sử dụng được, không chỉ mount volume. |
| `actual_rto_rpo` | Khả năng phục hồi thực tế sau thay đổi. | Đo trên diễn tập đại diện và sự cố thật khi có. |
| `dependency_blocked_deletes` | Những bản không thể prune do chain/clone. | Hướng tới cấu trúc chain và governance, không xóa cưỡng bức. |
| `pii_snapshot_copy_exposure` | Số vị trí/role có thể tiếp cận dữ liệu nhạy cảm. | Phải kết hợp quyền thực tế và loại nội dung. |
| `temporary_clone_ttl_violations` | Restore/test clone còn sau thời hạn. | Rủi ro bản sao bị bỏ quên. |
| `deletion_reappearance_incidents` | Dữ liệu đã xóa có tái xuất hiện sau restore? | Kiểm tra tombstone/reconciliation và quy trình vụ việc. |
| `policy_compliance_coverage` | Nguồn nào còn snapshot không được quản lý. | Đừng chỉ đo các nguồn đã có tag tốt. |

### Phân tích chi phí minh họa

Giả sử snapshot chiếm **4 TB được tính phí**, trong đó nhóm snapshot tạm phục vụ migration chiếm **0,7 TB** và đã hết nhu cầu sau khi rollback test đạt. Nếu dọn được thật **0,7 TB dữ liệu tính phí**, dung lượng còn lại xấp xỉ **3,3 TB**, chưa tính chuyển đổi tier, shared blocks hoặc cơ chế tính phí khác.

**Nhưng** nếu 0,7 TB là dung lượng logical trong một cấu trúc deduplicated, số byte thực sự giải phóng có thể thấp hơn đáng kể. Dashboard nên ghi **ước tính trước** và **billed bytes thực tế sau** tách biệt, tránh công bố tiết kiệm chưa có bằng chứng.

## 20. Backup/restore drill là điều kiện bảo vệ trước khi cắt giảm

Một đợt giảm snapshot chỉ nên coi là thành công nếu **điểm còn lại vẫn phục hồi được** theo các tình huống đã phê duyệt.

### Diễn tập theo kịch bản

| Kịch bản | Điểm cần thử | Điều không được bỏ qua |
| --- | --- | --- |
| Xóa nhầm bảng hoặc file | Phục hồi trạng thái trước lỗi. | Khả năng chọn đúng recovery point và đối soát thay đổi sau đó. |
| Corruption được phát hiện muộn | Tìm điểm đủ cũ chưa hỏng. | Retention đủ sâu theo detection delay. |
| Database/volume hỏng | Khôi phục dữ liệu và service dependencies. | Key, schema, transaction log và thời gian khôi phục. |
| Mất một failure domain | Restore từ copy độc lập. | Quyền, network, credential, catalog và vị trí được duyệt. |
| Ransomware/xóa ác ý | Khả năng dùng bản chống sửa/xóa phù hợp. | Không chỉ dựa vào snapshot cùng tài khoản bị chiếm. |
| Restore snapshot cũ có PII | Áp lại trạng thái xóa/hạn chế mới nhất. | Không tái phục vụ dữ liệu trái chính sách. |
| Incremental chain/prune | Phục hồi tại các mốc giữ lại sau cleanup. | Base/log/dependency còn đầy đủ. |
| Migration rollback | Khôi phục bản trước migration và kiểm tra ứng dụng. | Snapshot tạm có thể được xóa khi thật sự không còn cần. |

### Tối thiểu những gì phải xác nhận sau restore

1. Snapshot/recovery point **được đọc và giải mã** bằng credential/key dự kiến.
2. Database/filesystem có **trạng thái nhất quán** và khớp schema/app.
3. Dữ liệu quan trọng không bị thiếu, trùng hoặc sai khi **đối soát nghiệp vụ**.
4. **RTO/RPO thực tế** được đo theo định nghĩa BIA, bao gồm bước kiểm tra tính sử dụng.
5. Tenant, quyền, classification, retention và trạng thái xóa được áp lại sau restore.
6. Cache/search/queue/event backlog được đồng bộ đúng.
7. Restore test clone được **xóa đúng vòng đời** và không chứa dữ liệu production thật ngoài phạm vi được duyệt.
8. Đã ghi bằng chứng kết quả, lỗi, owner và điều cần sửa mà **không lưu raw PII** trong log báo cáo.

Nếu chưa thử, ghi **`NOT_VERIFIED`**, không khẳng định khả năng phục hồi chỉ dựa trên ảnh chụp tạo thành công.

## 21. Tình huống xuyên suốt: hệ thống thương mại điện tử

**Hạ tầng giả định:** nền tảng bán hàng có:

- **Orders DB:** đơn đang xử lý, địa chỉ giao hàng, thanh toán được tham chiếu qua PSP.
- **Catalog DB:** sản phẩm đã công bố và bản nháp, giá công khai và giá nội bộ.
- **Search index/cache:** có thể xây lại từ nguồn.
- **Analytics warehouse:** dữ liệu dẫn xuất để báo cáo.
- **Logs:** chẩn đoán, audit theo mục đích.
- **Snapshot:** tạo theo lịch trên database/volume và snapshot trước migration.
- **DR copy:** một số bản copy sang vùng phục hồi được phê duyệt.
- **Staging:** thỉnh thoảng dùng clone snapshot production để tái hiện sự cố.

### 21.1. Kiểm kê vấn đề

| Tài sản | Hiện trạng giả định | Vấn đề cần xử lý |
| --- | --- | --- |
| Orders DB | Snapshot dày, giữ nhiều điểm cũ không có BIA. | Tăng PII lưu lịch sử; chưa chứng minh đủ RPO/RTO. |
| Catalog DB | Snapshot cùng lịch Orders dù nhiều nội dung có thể tái dựng. | Có thể giữ quá mức; bản nháp vẫn cần bảo vệ. |
| Search index | Snapshot toàn bộ dù có thể rebuild. | Trùng dữ liệu nguồn và tốn dung lượng; phải thử thời gian rebuild. |
| Analytics | Snapshot và export lưu vô hạn. | Trùng thông tin giao dịch, phát sinh rủi ro tái nhận diện. |
| Logs | Raw request đôi khi có địa chỉ. | Snapshot có thể giữ PII từ log quá mức. |
| Pre-migration snapshots | Không gắn release ID hoặc expiry. | Bản tạm hóa thành bản lưu lâu dài. |
| Staging clone | Chưa có TTL, quyền ít chặt hơn production. | Copy PII tới môi trường không đúng mục đích. |

### 21.2. Kế hoạch cải tiến

**Bước 1:** Xây BIA riêng cho Orders, Catalog, Search, Analytics và đối soát. Xác định loại dữ liệu cần giữ, mục tiêu phục hồi, detection delay và nghĩa vụ hồ sơ.

**Bước 2:** Kiểm kê snapshot/backup/copy/clone thực tế, bao gồm nơi DR, snapshot migration và backup nội bộ nhà cung cấp nếu nằm trong phạm vi quản trị.

**Bước 3:** Phân tách lifecycle. Với dữ liệu cần phục hồi thời gian gần, đánh giá snapshot + PITR; với search/index có thể rebuild, thử khả năng tái tạo; với chứng từ cần giữ, thiết kế lưu hồ sơ có chọn lọc.

**Bước 4:** Chặn copy production sang staging theo mặc định. Dùng dataset tổng hợp và test restore trong môi trường có kiểm soát; nếu cần dữ liệu thật phải qua phê duyệt, minimization, quyền và thời hạn.

**Bước 5:** Lên phương án giảm snapshot theo tier, kèm kiểm tra dependency/hold và khả năng khôi phục. Tách bản migration khỏi lịch vận hành và đặt expiry sau validation.

**Bước 6:** Thiết kế sổ trạng thái xóa và restore reconciliation để không tái tạo dữ liệu cá nhân đã xóa hợp lệ sau snapshot.

**Bước 7:** Canary policy theo một tập tài sản có rủi ro thấp hơn, đo restore và billed bytes, xử lý lỗi rồi mới mở rộng.

### 21.3. Nhận diện trade-off

- Giảm snapshot có thể **giảm dữ liệu nhạy cảm tồn lưu** nhưng tăng tác động nếu không còn điểm khôi phục đủ sâu.
- Incremental/dedup có thể **giảm chi phí** nhưng làm phụ thuộc chain/catalog phức tạp hơn.
- Tách storage theo lifecycle có thể giúp minimization nhưng cần migration và kiểm tra dữ liệu nhất quán.
- Snapshot clone phục vụ kiểm thử restore có thể cần thiết trong một số tình huống; mục tiêu là **kiểm soát scope, quyền, TTL**, không cấm mọi diễn tập.
- Cross-region recovery copy có thể cần cho DR; mục tiêu là **đủ bản đã phê duyệt, không tùy tiện sao chép nhiều nơi**.

## 22. Anti-pattern thường gặp

**“Xóa tất cả snapshot cũ hơn 7 ngày để tiết kiệm.”** Không đúng nếu BIA, lỗi phát hiện muộn, PITR window, chain hoặc nghĩa vụ cần các điểm cũ hơn.

**“Snapshot incremental thì cứ xóa file giữa chuỗi.”** Có thể làm mất khả năng restore. Phải dùng công cụ quản lý retention/dependency của nền tảng.

**“Giảm số snapshot sẽ giảm byte tương ứng.”** Dung lượng vật lý phụ thuộc shared blocks, compression, dedup và copy khác. Phải đo billed bytes thực tế.

**“Có nhiều snapshot là có DR tốt.”** Nếu tất cả cùng account/vùng và cùng bị xóa, chiến lược vẫn có thể thất bại.

**“Giữ full database snapshot nhiều năm là cách đáp ứng nghĩa vụ chứng từ.”** Có thể dư thừa và rủi ro; cần đánh giá tập hồ sơ thật sự phải giữ, không đồng nhất archive với full operational backup.

**“Tài liệu Public thì snapshot không chứa dữ liệu nhạy cảm.”** Volume có thể gồm bản nháp, metadata, credential, log hoặc file khác. Phân loại phải theo nội dung thực.

**“Snapshot staging không phải production.”** Nếu được clone từ production, nó có thể chứa PII và secret tương đương; phải bảo vệ theo nguồn.

**“Chỉ cần mã hóa snapshot thì được giữ vô hạn.”** Mã hóa không thay thế purpose, retention hoặc xóa; khóa/quyền vẫn tạo rủi ro.

**“Xóa snapshot nghĩa là dữ liệu đã xóa ở mọi nơi.”** Clone, cross-region copy, object version, backup và bản phục hồi đã tạo có lifecycle riêng.

**“Đã xóa tài khoản trong production thì restore backup không ảnh hưởng.”** Snapshot cũ có thể tái tạo record; cần áp lại trạng thái xóa/hạn chế từ nguồn đáng tin.

**“Backup job báo thành công nghĩa là restore đạt RTO/RPO.”** Không có bằng chứng cho đến khi phục hồi thử và đối soát dữ liệu sử dụng được.

**“Chỉ data owner hoặc chỉ SRE quyết định mọi chuyện.”** Mục tiêu nghiệp vụ, kỹ thuật phụ thuộc, bảo vệ dữ liệu và nghĩa vụ giữ cần trách nhiệm rõ ràng và phối hợp theo rủi ro.

## 23. Bài tập thực hành: chọn snapshot cần giữ

**Tình huống giả định:** Một hệ thống có ba asset:

1. **Orders DB:** chứa giao dịch đang hoạt động và dữ liệu giao hàng; RPO mục tiêu ngắn, có log giao dịch; snapshot theo giờ và copy DR.
2. **Search index:** có thể rebuild từ Orders/Catalog; thời gian rebuild cần được đo.
3. **Analytics warehouse:** chứa nhiều bản tổng hợp và các bản export; dùng báo cáo hằng tuần.

Đội vận hành phát hiện **900 recovery point**, nhiều pre-migration snapshot chưa có hạn dùng, clone phục vụ staging còn tồn tại và tài khoản backup có quyền xóa cả nguồn lẫn điểm DR. Đề xuất mới là **giữ đúng một snapshot tuần cho toàn bộ hệ thống**, xóa tất cả bản còn lại và dùng bản snapshot gần nhất restore khi cần.

### Nhiệm vụ

1. Phân biệt mục đích của **snapshot theo lịch, pre-migration snapshot, DR copy, log PITR và clone test**.
2. Chỉ ra vì sao “một snapshot tuần cho tất cả asset” có thể không đáp ứng **RPO và detection delay** của Orders.
3. Đề xuất **policy tiering** dựa trên BIA, không cần đưa ra số ngày cố định nếu chưa có dữ liệu.
4. Xác định dữ liệu nào có thể **tái tạo** thay vì lưu nhiều snapshot; nêu điều kiện để phương án đó an toàn.
5. Thiết kế inventory và sơ đồ phụ thuộc tối thiểu trước khi prune.
6. Nêu cách xử lý pre-migration snapshots và test clones không owner/expiry.
7. Thiết kế kiểm soát dữ liệu cá nhân khi snapshot cũ được restore sau một yêu cầu xóa.
8. Phác thảo quyền tạo, copy, delete, restore và bảo vệ bản DR độc lập.
9. Đưa ra ít nhất **sáu negative tests** và **năm KPI** để chứng minh việc giảm snapshot không làm mất khả năng phục hồi.

### Gợi ý lời giải

- Orders cần **điểm phục hồi đủ gần** theo RPO, có thể dùng base snapshot/backup và transaction logs nếu hệ thống hỗ trợ và đã kiểm thử. Snapshot tuần đơn độc không thể mặc định thay thế tất cả.
- Search index có thể không cần nhiều snapshot **nếu** rebuild từ nguồn đạt thời gian, đầy đủ metadata và quyền; kiểm thử trước khi loại.
- Analytics có thể cân nhắc giữ **kết quả tổng hợp/tập tối thiểu** hoặc tái tính thay vì clone nguyên warehouse; đánh giá thời hạn báo cáo và khả năng tái nhận diện.
- Pre-migration snapshot phải có release ID, owner, ngày review/hết hạn sau kiểm tra rollback; clone staging cần quyền riêng, TTL và synthetic data theo mặc định.
- Catalog/danh sách dependency phải được kiểm tra trước prune; không xóa file incremental hoặc log tùy tiện.
- Dữ liệu đã xóa sau snapshot phải được **áp lại trạng thái xóa/hạn chế** và kiểm tra downstream trước khi hệ thống phục hồi được phục vụ.
- Recovery copy độc lập cần bảo vệ khỏi cùng sự cố/quyền phá hoại; tách quyền xóa, restore, key và audit.
- Negative tests: clone không tag bị phát hiện, snapshot có hold không bị xóa, xóa base bị chặn khi còn phụ thuộc, mất log PITR được phát hiện, phục hồi sai tenant/permission bị chặn, restore không tái tạo record đã xóa, backup key thiếu gây cảnh báo, bản DR không thể bị xóa bằng account vận hành thường.
- KPI: số recovery point theo asset, billed bytes, bản orphan, restore success, RTO/RPO đo được, số copy chứa PII, lỗi dependency, snapshot hết hạn vẫn còn và mức độ hoàn tất deletion reconciliation.

**Tiêu chí đạt:** Phương án không chỉ làm giảm số lượng snapshot mà phải **giải thích được lý do giữ từng nhóm, kiểm chứng cách phục hồi và quản lý đúng dữ liệu nhạy cảm ở những bản còn lại**.

## 24. Checklist trước khi áp dụng chính sách giảm snapshot

- [ ] Đã lập inventory snapshot, copy, clone, version, backup, catalog và các điểm recovery quan trọng.
- [ ] Mỗi nhóm snapshot có **mục đích**, business owner, technical owner và nguồn dữ liệu xác định.
- [ ] Đã đánh giá **classification/data categories**, bao gồm PII, financial data và secret trong snapshot.
- [ ] Đã có BIA và mục tiêu **RPO/RTO**, độ trễ phát hiện lỗi và yêu cầu DR thực tế.
- [ ] Đã phân biệt snapshot, replication, backup độc lập, PITR và archive.
- [ ] Đã xác định loại snapshot và **dependency chain**, clone, base và log cần giữ.
- [ ] Đã xem có thể **tái tạo** cache, search index, warehouse hay dữ liệu dẫn xuất hay không; thời gian rebuild đã được thử.
- [ ] Đã xem xét tách source theo mục đích/retention để giảm dữ liệu chụp không cần thiết.
- [ ] Có chính sách **snapshot rotation/tiering**, không một TTL cố định cho mọi tài sản.
- [ ] Pre-change snapshot và restore-test clone có release/owner/expiry.
- [ ] Có kiểm tra **hold, retention lock, immutability và nghĩa vụ hồ sơ** trước xóa.
- [ ] Không dùng deletion trực tiếp làm hỏng incremental chain; có API prune được nền tảng hỗ trợ.
- [ ] Snapshot và bản DR có phân quyền tối thiểu, mã hóa, quản lý key và biện pháp cô lập phù hợp.
- [ ] Không copy snapshot production sang staging hoặc nhà cung cấp khi không có mục đích/phê duyệt.
- [ ] Có dry-run, approval, kiểm tra inventory version và cách xử lý job cleanup chạy một phần.
- [ ] Có restore drill trước/sau thay đổi; kiểm chứng **dữ liệu và nghiệp vụ**, không chỉ volume mount.
- [ ] Có cơ chế áp lại **deletion, nhãn, quyền và hạn chế sử dụng** sau restore.
- [ ] Inventory/data map cập nhật đủ nơi giữ snapshot, backup, export và downstream.
- [ ] Đã đo cả **số snapshot, byte được tính phí thực tế và mức rủi ro tồn lưu**.
- [ ] Có giám sát bản orphan, snapshot quá hạn, restore failure, dependency và DR copy.
- [ ] Có quy trình review lại khi schema, mục đích, yêu cầu retention, provider, RPO/RTO hoặc kiến trúc thay đổi.

## 25. Tổng kết

**Giảm snapshot** là một bài toán **thiết kế vòng đời bản sao**, không phải thao tác dọn disk đơn giản. Chiến lược có trách nhiệm phải bắt đầu từ **mục đích lưu và khả năng khôi phục cần chứng minh**, sau đó giới hạn **điểm chụp, phạm vi dữ liệu, thời gian tồn tại và nơi sao chép**. Incremental, dedup, tiering và backup chuyên biệt có thể giúp giảm dung lượng, nhưng không thay thế quản trị quyền, retention, xóa và dependency của các recovery point.

Trong hệ thống bảo vệ dữ liệu, snapshot phải được quản lý như **data asset có nhãn, owner, mục đích, người được truy cập và chính sách vòng đời**. Mỗi lần prune hay restore cần bảo vệ tính nhất quán của ứng dụng, bảo toàn khả năng phục hồi theo RPO/RTO, đồng thời ngăn bản chụp cũ **tái phát tán dữ liệu cá nhân đã phải xóa hoặc hạn chế sử dụng**.

Một thiết kế đạt yêu cầu không dừng ở “ít snapshot hơn” hay “chi phí thấp hơn”, mà chứng minh được **ít dữ liệu lưu lịch sử ngoài nhu cầu, ít bản sao nhạy cảm ngoài kiểm soát và vẫn phục hồi đúng, đủ, đúng thời hạn khi có sự cố**.

