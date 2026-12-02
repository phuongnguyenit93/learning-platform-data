# Delete replica: xóa dữ liệu khỏi bản sao và ngừng duy trì replica không còn cần thiết

**Delete replica** trong bảo vệ dữ liệu là việc **xử lý đúng vòng đời của dữ liệu ở các bản sao được tạo từ nguồn**, bao gồm hai bài toán liên quan nhưng không giống nhau: **(1) bảo đảm một record/field đã được quyết định xóa hoặc hạn chế tại nguồn không tiếp tục được phục vụ qua replica** và **(2) ngừng, xóa hoặc hủy một replica/dataset bản sao không còn mục đích sử dụng**. Cả hai đòi hỏi quản lý **quyền, topology, độ trễ đồng bộ, bản dẫn xuất, backup, retention, bằng chứng và phục hồi**.

Bài thuộc chương **Data deletion** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Phạm vi học là **thiết kế chính sách phân loại và tối thiểu hóa dữ liệu**, từ kiểm kê và gắn nhãn nhạy cảm đến xác định mục đích và phạm vi chia sẻ, kết hợp **masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời**. Delete replica thực thi nguyên tắc đó ở nơi một bản ghi dễ bị **nhân ra nhiều vùng, dịch vụ và môi trường**, rồi tiếp tục tồn tại sau khi nơi gốc đã thay đổi.

> **Điểm cốt lõi:** **“Đã xóa ở primary” không tự chứng minh “không thể đọc từ replica”; “đã xóa read replica” không tự chứng minh backup, export, log hay những bản đã sao chép của nó biến mất.** Phải định nghĩa phạm vi xóa, những điểm thực thi, cách ngăn tái xuất hiện và mức bằng chứng đủ để công bố kết quả.

**Mục tiêu học tập:** Phân biệt replica với backup, snapshot, cache, mirror và bản sao ứng dụng; hiểu physical/logical/synchronous/asynchronous replication; thiết kế xóa theo record/field và xóa instance replica an toàn; quản lý tombstone, outbox, CDC, acknowledgement, độ trễ, quorum/failover, legal hold, restore reconciliation; bảo vệ data lineage và log; triển khai policy, mô hình SQL, Java/Spring Boot và các kiểm thử phá vỡ giả định; xây tiêu chí đóng một yêu cầu xóa có thể kiểm chứng.

**Lưu ý:** Các sơ đồ và ví dụ SQL/Java/YAML là **mẫu kiến trúc**, không phải một lệnh xóa production có thể chạy ngay. Tính năng xóa instance, topology, replication semantics, bản sao tự động, backup/PITR, quyền và SLA phụ thuộc công nghệ/provider đang dùng. Không suy thời hạn pháp lý hoặc quyền xóa bắt buộc từ một ví dụ kỹ thuật; áp dụng quy định và chính sách được phê duyệt trong bối cảnh thực tế.

## 1. Delete replica có hai nghĩa cần phân biệt

| Nhiệm vụ | Đối tượng thực sự | Cách thực hiện thường gặp | Điều cần xác minh |
| --- | --- | --- | --- |
| **Propagate record deletion** | Một cá nhân/record/field trên các replica còn phục vụ. | Xóa hoặc hạn chế ở system of record; phát thay đổi an toàn tới replica và consumers. | Không còn đường đọc dữ liệu cũ, event/lag được xử lý. |
| **Delete a replica resource** | Một read replica, materialized copy, dataset clone, mirror hoặc instance không còn được dùng. | Ngừng traffic và replication, tháo dependencies, thực hiện delete có quyền qua control plane. | Không còn endpoint/copy đang chạy, backups/snapshots có trạng thái rõ. |
| **Delete a derived copy** | Warehouse table, search document, cache entry, export artifact. | Xóa/invalidate theo semantics của hệ đích, dựa trên lineage. | Không tái tạo từ job/queue cũ, không còn version đang được phục vụ. |
| **Backup disposition** | Snapshot/PITR/recovery image có dữ liệu cũ. | Quản trị retention, expiry, isolate restore, provider-aware cleanup. | Không phá khả năng phục hồi hợp lệ; sau restore có reconciliation. |

**Một replica instance có thể chứa hàng triệu hồ sơ của nhiều người.** Không được xóa toàn bộ instance chỉ vì một người yêu cầu xóa một record; ngược lại, xóa một row không phải cách ngừng một database replica đã hết nhiệm vụ.

### Ví dụ gốc

Hệ thống bán hàng có PostgreSQL primary, một read replica phục vụ reporting, CDC tới warehouse và search index. Khách A được duyệt xóa số liên hệ giao hàng sau khi hết mục đích, nhưng invoice/transaction của A vẫn phải được xử lý theo lịch giữ riêng.

- **Primary:** thay đổi hoặc loại đúng trường/record theo policy, không xóa invoice tùy tiện.
- **Read replica:** bảo đảm bản thay đổi/xóa được replay và reader không còn thấy contact cũ.
- **CDC/warehouse/search:** consumer phải áp cùng quyết định theo identity/version, không giữ bản raw ngoài purpose.
- **Old backups:** có thể còn trạng thái trước xóa theo cửa sổ phục hồi; phải áp lại trạng thái xóa khi restore.
- **Reporting replica không còn sử dụng:** sau review có thể loại hẳn replica resource, nhưng không coi là xóa tất cả file backup/export.

## 2. Phân biệt replica, replication, backup, snapshot, cache và export

| Thành phần | Mục đích | Mối quan hệ với source | Quy tắc xóa cần chú ý |
| --- | --- | --- | --- |
| **Physical read replica** | Availability, phân tải đọc, DR. | Phát lại thay đổi vật lý/log từ primary theo engine. | Thao tác ghi/xóa trên primary thường được replay; không giả định có thể sửa trực tiếp standby. |
| **Logical replica/subscriber** | Chọn bảng/luồng thay đổi, tích hợp dữ liệu. | Apply insert/update/delete theo publication/consumer config. | DELETE có thể không được publish, apply lỗi hoặc không match key. |
| **Synchronous replica** | Xác nhận theo ngưỡng đồng bộ đã cấu hình. | Chờ một hoặc nhiều mức acknowledgement. | “Commit đồng bộ” không mặc định có nghĩa mọi downstream copy đã xóa và bị chặn đọc. |
| **Asynchronous replica** | Hiệu năng và tính sẵn sàng, vùng xa. | Có độ trễ, có thể mất kết nối. | Phải đo replay lag, read fences hoặc chặn stale reads khi xóa nhạy cảm. |
| **Read-only reporting copy** | Dashboard/analytics. | Có thể dựa trên ETL/ELT thay vì replication gốc. | Không chắc tự nhận row-delete; cần data contract và delete propagation riêng. |
| **Cache** | Giảm latency. | TTL và invalidate theo phiên bản/khóa. | TTL dài có thể tiếp tục phục vụ dữ liệu cũ dù DB đã xóa. |
| **Search index/OCR/vector store** | Tìm kiếm, retrieval, analytics. | Dẫn xuất từ source qua pipeline. | Phải xóa document/chunk/index và ngăn replay; embeddings không tự là anonymous. |
| **Backup/snapshot/PITR log** | Khôi phục lịch sử/điểm thời gian. | Dữ liệu lịch sử độc lập theo chính sách phục hồi. | Không có nghĩa nhận DELETE theo thời gian thực; không tự prune từng record trong immutable snapshot. |
| **Export artifact** | Chia sẻ hoặc xử lý theo một tác vụ. | Một bản chụp dữ liệu được materialize, có recipient. | Link hết hạn khác object deletion, file đã tải khác bản đang lưu. |
| **Development/test clone** | Kiểm thử/tái hiện lỗi. | Có thể copy production một lần và tách rời. | Không tự nhận thay đổi/delete; ưu tiên synthetic, nếu ngoại lệ phải có TTL và cleanup. |

**Replication không phải backup**: replica có thể đồng bộ ngay thao tác xóa lỗi hoặc corruption; backup được thiết kế để phục hồi trạng thái cũ. **Backup không phải replica**: bản backup không tự trở thành bộ đọc production, trừ khi restore/mount vào môi trường phục vụ. Phân loại đúng sẽ quyết định biện pháp xóa, retention và khả năng khôi phục.

## 3. Threat model và mục đích bảo vệ dữ liệu

Một kế hoạch delete replica nên bắt đầu với rủi ro:

- Người dùng có quyền đọc primary không còn thấy PII, nhưng **BI replica vẫn trả bản cũ**.
- Một **replica lag** kéo dài sau khi xóa, mở cửa sổ phục vụ thông tin đã hạn chế.
- Consumer CDC bỏ qua delete event, vì chỉ xử lý `INSERT`/`UPDATE`.
- Search index giữ snippet hoặc embedding dù source record đã bị loại.
- Phía nhận có **CSV export**, replica DB của đối tác hoặc file offline không nhận lệnh xóa.
- Một **DR failover** bật standby có trạng thái cũ hoặc quyền rộng hơn.
- Phục hồi snapshot tạo lại record đã xóa và ứng dụng phục vụ ngay.
- Test database copy production không nối replication nên không bao giờ nhận tombstone.
- Một operator xóa nhầm **replica instance phục vụ DR**, mất RPO/RTO và có thể làm sai topology.
- Một service account có quyền xóa replica cloud trên toàn account, gây availability risk khi automation lỗi.

### Câu hỏi cần trả lời

1. **Dữ liệu gì?** Record type/field/category/label nào, có thông tin cá nhân hoặc secret?
2. **Vì sao đang được lưu?** Purpose nào còn hiệu lực, trigger retention nào, có hold?
3. **Replica nào?** Primary, physical standby, logical subscriber, read pool, analytics, cache, search, DR, test?
4. **Ai có quyền thực tế?** DB role, IAM, KMS, API, BI, đối tác và service account?
5. **Đường xóa?** CDC/WAL, tombstone event, deletion API, TTL/cache invalidation, resource deletion?
6. **Độ trễ?** Khi nào từng nơi ngừng trả dữ liệu cũ, có failover/partition?
7. **Bản sao lịch sử?** Backup/snapshot/logs giữ tới khi nào, restore phải reconcile thế nào?
8. **Bằng chứng?** Scope của kiểm tra và điều chưa thể quan sát phải được ghi trung thực.

**Ranh giới an toàn:** Không nên bảo đảm “xóa tức thì trên mọi replica” nếu hệ thống có async consumers, offline clients hoặc immutable backup. Thiết kế cần phân biệt **commit tại nguồn, propagation, enforcement, verification và residual risk**.

## 4. Data inventory và bản đồ những nơi cần xóa

Một yêu cầu deletion không thể hoàn tất đáng tin chỉ với `DELETE FROM customers WHERE id = ...` nếu dữ liệu đi qua nhiều pipeline.

| Metadata | Vì sao cần |
| --- | --- |
| `source_asset_ref` / `record_type` | Xác định hồ sơ gốc và retention policy, tránh xóa nhầm chứng từ. |
| `tenant_ref` / `stable_subject_ref` | Gắn đúng miền dữ liệu và người/record; chống xóa chéo tenant. |
| `field_id/data_category` | Xóa đúng trường nhạy cảm, không mặc định xóa toàn record. |
| `purpose_ref` | Xác định phần còn được phép giữ và sử dụng. |
| `replica_asset_ref` / `replica_type` | Phân biệt physical, logical, warehouse, search, backup và clone. |
| `owner_ref` / `processing_role` | Ai quyết định, ai thực thi, ai có thể xác minh. |
| `lineage_edge` | Quan hệ source → consumer và những bản dẫn xuất. |
| `replication_cursor` / `schema_version` | Theo dõi thay đổi, replay, key và consumer state. |
| `classification/label` | Quyền và độ ưu tiên khi có PII/secret. |
| `retention_ref` / `hold_ref` | Giới hạn disposition và recovery. |
| `last_seen/accessibility` | Replica còn online, offline, stale, exposed hay đã ngừng? |
| `verification_method` | Query synthetic/metadata/cursor/provider status phù hợp. |

**Các tham chiếu cũng có thể là dữ liệu cá nhân hoặc metadata nhạy cảm**, nên data map và deletion ledger có ACL/retention riêng. Không lưu plaintext tên/địa chỉ/phone trong deletion job chỉ để định danh record.

## 5. Kiến trúc source of truth và deletion propagation

```mermaid
flowchart TD
    REQ["Yêu cầu xóa/hạn chế có xác thực"] --> GOV["Data owner + retention/hold policy"]
    GOV --> PLAN["Scoped deletion plan: tenant/record/field/version"]
    PLAN --> SRC["Primary / system of record"]
    SRC --> O[("Transactional outbox / CDC log")]
    SRC --> PHY[("Physical replica: WAL/replay")]
    O --> LOG["Logical replica / subscriber"]
    O --> DW[("Warehouse / feature copy")]
    O --> IDX[("Search index / OCR / vector")]
    O --> CACHE["Cache invalidation"]
    PLAN --> ART["Export / non-prod / partner workflow"]
    LOG --> ACK[("Ack and reconciliation ledger")]
    DW --> ACK
    IDX --> ACK
    CACHE --> ACK
    PHY --> ACK
    ART --> ACK
    ACK --> VERIFY["Check serving restrictions + scope"]
    VERIFY --> CLOSE["Verified / partial / pending evidence"]
    SRC --> BACKUP[("Backup + PITR retention / DR")]
    BACKUP --> RESTORE["Restore requires deletion/restriction replay"]
```

**Ý nghĩa các nhánh:**

- **Primary** ra quyết định ghi nguồn với version/precondition.
- **Physical replica** thường replay thay đổi từ primary theo cơ chế DB; không nhất thiết nhận outbox event qua message broker.
- **Logical/derived copies** có consumer và mapping riêng, phải xử lý delete/tombstone đúng.
- **Backup** là lịch sử có retention riêng, cần ngăn đưa trạng thái cũ vào serving khi restore.
- **Verification** phải xem trạng thái **có thể phục vụ qua access path**, không chỉ đánh dấu một queue đã consume.

Không có nghĩa một event bus đủ thay database consistency, encryption, entitlement và quản trị retention.

## 6. Phân biệt xóa logic, xóa vật lý, masking và crypto-erasure

| Phương pháp | Kết quả tại nguồn | Giá trị cho replica | Giới hạn |
| --- | --- | --- | --- |
| **Logical/soft delete** | `deleted_at`/`status` đánh dấu, raw data có thể còn. | Có thể ngăn đọc nếu mọi reader filter và state được replicate. | Không phải physical erasure; query/backup/copy bypass có thể thấy. |
| **Hard delete** | Loại row/logical entry khỏi bảng phục vụ. | Replication có thể truyền DELETE; storage/WAL/backup lịch sử có thể còn. | Không tự là secure overwrite mọi byte, không tự xoá downstream độc lập. |
| **Field redaction/nulling** | Loại riêng contact/PII còn không cần, giữ record transaction. | UPDATE/field tombstone phải propagate và được consumers áp. | Cột cũ trong warehouse/export có thể còn; đổi null sai nghĩa nghiệp vụ. |
| **Masking/projection** | Hạn chế giá trị trả cho caller. | Bảo vệ truy cập trong khi xử lý deletion/restriction. | Không xóa ciphertext/plaintext ở storage. |
| **Access restriction** | Ngăn phục vụ cho purpose/action không còn hợp lệ. | Có thể ngăn stale reads ngay cả khi xóa async chưa hoàn tất. | Không thay retention/disposition cuối. |
| **Crypto-erasure** | Tiêu hủy khả năng giải mã qua hủy vật liệu khóa được duyệt. | Có thể bảo vệ nhiều bản mã cùng key. | Phải xét key copies, scope, backup/hold; hủy key chung có thể phá dữ liệu hợp lệ. |
| **Delete replica resource** | Ngừng/xóa một instance/dataset bản sao. | Phạm vi toàn replica, không chỉ record. | Không chứng minh old snapshots, exports và physical media đã được dọn. |

### Cách đặt mục tiêu chính xác

Thay vì yêu cầu chung chung “delete customer everywhere”, định nghĩa:

> Với `SHIPPING_CONTACT` của `customer_ref` được xác minh ở tenant T, sau retention trigger đã duyệt và không còn hold áp dụng: không phục vụ giá trị cũ trên primary/API/read replicas/search/warehouse/caches thuộc phạm vi kiểm soát; xử lý derived artifacts theo lịch và quyền tương ứng; backup tuân recovery retention, khi restore phải áp deletion ledger trước serving; giữ evidence tối thiểu về trạng thái đã xác minh.

**Không áp mục tiêu đó máy móc lên invoice hoặc payment record có retention/obligation khác.**

## 7. Retention, legal hold và data minimization trước khi xóa

Một hồ sơ đa mục đích thường có nhiều phần dữ liệu:

| Loại dữ liệu minh họa | Purpose | Hành động khi hết mục đích |
| --- | --- | --- |
| `shipping_contact` | Giao và liên hệ giao hàng. | Giảm/xóa trường liên hệ và copies khi được duyệt. |
| `invoice_record` | Chứng từ giao dịch. | Giữ theo chính sách/nghĩa vụ áp dụng; không xóa chỉ vì contact hết hạn. |
| `support_note` | Xử lý ticket. | Review nội dung nhạy cảm, xóa/redact hoặc restrict theo lifecycle ticket. |
| `debug_trace` | Vận hành, chẩn đoán. | Tránh raw PII từ đầu; dùng log retention riêng, cleanup sau trigger. |
| `daily_sales_aggregate` | Báo cáo doanh thu. | Có thể lưu dữ liệu tổng hợp khi mục đích còn; đánh giá nhóm nhỏ/tái nhận diện. |
| `export_artifact` | Báo cáo/chia sẻ theo tác vụ cụ thể. | Revoke quyền, cleanup file khi hết nhu cầu, tách khỏi source retention. |
| `backup_recovery_point` | Disaster recovery/PITR. | Giữ/xóa theo chính sách recovery; restore gate với deletion state. |

**Không suy một thời hạn cố định theo ngày/tháng là hợp lệ ở mọi nơi.** Retention phải có owner, trigger, data category, hồ sơ và nghĩa vụ/hold tương ứng.

### Thứ tự quyết định

1. Xác minh yêu cầu hoặc trigger disposition và **đúng subject/record/tenant**.
2. Đối chiếu purpose, record type, legal/contractual obligations và holds.
3. Xác định **phần được xóa**, phần phải giữ nhưng hạn chế dùng.
4. Liệt kê source và replicas/copies/partners theo data map.
5. Chọn cách xóa phù hợp từng nơi, kèm khả năng phục hồi.
6. Kiểm soát đường đọc ngay khi cần, trước khi async physical cleanup hoàn tất.
7. Thực thi có version guard, kiểm tra, báo trạng thái/residual scope.

**DLP finding hoặc yêu cầu xóa không tự cấp quyền xóa dữ liệu tùy ý.** Cần phân biệt xác minh quyết định với thực thi kỹ thuật.

## 8. Physical replication: cơ chế phát lại và ý nghĩa đối với DELETE

Trong **physical streaming replication**, standby thường dựa trên log/thay đổi vật lý được phát từ primary và **không nhận ghi trực tiếp như một bảng độc lập**. Tác vụ `DELETE` hoặc `UPDATE` trên primary được phản ánh trên physical standby khi **replay đã tới điểm log tương ứng**.

Những điều cần biết:

- Một `COMMIT` tại primary không chứng minh **mọi async standby** đã replay và không còn serve bản cũ.
- Cơ chế synchronous replication có nhiều mức xác nhận và có thể chờ một tập standby, **không mặc định chờ mọi replica hoặc mọi downstream**.
- Standby đang lag/offline có thể **chưa nhận/delete**, nhưng nếu bị ngắt theo chính sách có thể không còn đường phục vụ.
- Read routing/load balancer có thể gửi request đến standby chưa kịp replay.
- Trong tình huống failover, phải xác định **primary mới đã chứa deletion transaction** hay chưa, và các replica khác đang ở state nào.
- Replication lag thường được đo bằng **WAL/log positions, replay timestamps, apply cursors**; chỉ kiểm “kết nối xanh” không đủ.

### Read-after-delete barrier

Với dữ liệu nhạy cảm, có thể cần **read fence**:

1. Sau khi commit deletion, ghi nhận một **commit/replay marker** được provider hỗ trợ.
2. Một read replica chỉ được dùng phục vụ scoped query khi **replay đã vượt marker**.
3. Nếu chưa vượt, **route tới nguồn đã cập nhật hoặc deny/đợi theo SLA được duyệt**, thay vì trả stale sensitive field.
4. Trên failover, đánh giá lại membership/marker và lineage; không tin marker phiên cũ không còn tương ứng topology.
5. Đối với consumer không hỗ trợ read fences, áp **central access restriction** để không có đường trả raw trong thời gian chờ.

**Không coi `SELECT COUNT(*) = 0` trên một replica là bằng chứng toàn bộ backup và các bản sao đã xóa**; đó chỉ là kiểm chứng một view/trạng thái tại một thời điểm.

## 9. Logical replication: DELETE có thể bị bỏ qua dù UPDATE vẫn chạy

**Logical replication** có thể chọn bảng, operation và bộ cột/đầu ra theo publication/connector. Một hệ đích có thể xử lý insert/update nhưng **không xử lý delete**, hoặc không có khóa nhận diện row ở subscriber.

Các nguyên nhân:

- Publication/connector không phát hoặc lọc `DELETE`.
- Consumer code chỉ map `INSERT`/`UPDATE`, bỏ `DELETE`.
- Đích dùng index key khác source và không xác định đúng record cần xóa.
- Replication slot/consumer lag, network partition, offset commit trước khi apply.
- Message có tombstone nhưng compaction/consumer semantics không như dự kiến.
- Chuyển đổi schema làm thay đổi field ID hoặc tenant mapping.
- Permission/transaction bị lỗi nhưng hệ thống xử lý như đã thành công.
- Một job backfill cũ **upsert lại row đã xóa** sau khi subscriber apply tombstone.

### Replication identity và khóa bền vững

Hệ đích nên có **stable key** để xác định record, thường gồm tenant + immutable record ID khi multi-tenant. Nếu nguồn thiếu khóa chính phù hợp, một số engine cần cấu hình **replica identity**; ở PostgreSQL, việc sử dụng `REPLICA IDENTITY FULL` trong những tình huống thích hợp có thể đưa nhiều dữ liệu old-row vào luồng logical replication và tăng rủi ro lộ/volume. Không bật “FULL” như cách sửa mặc định mà không review data minimization và replication requirements.

**Khuyến nghị kiến trúc:** Duy trì primary key bền vững, data contract cho `DELETE`/`RESTRICT`, decoder/consumer tests và state reconciliation; không chỉ dựa vào cờ “replication enabled”.

## 10. Tombstone, delete event và anti-resurrection

**Tombstone** là bản ghi trạng thái cho biết một thực thể/field không còn được phục vụ, thường mang **ID, version/sequence và loại hành động** thay vì payload PII. Một tombstone giúp các consumer độc lập **biết phải xóa/invalidate** dù họ không thể đọc row nguồn đã biến mất.

Ví dụ message:

```json
{
  "event_type": "PERSONAL_FIELD_DELETION",
  "event_version": 2,
  "event_ref": "evt_demo_delete_042",
  "tenant_ref": "tenant_demo",
  "record_ref": "customer_demo_027",
  "field_ids": ["delivery_phone", "delivery_address"],
  "source_version": 153,
  "effective_action": "REMOVE_OR_RESTRICT",
  "purpose_ref": "FULFILLMENT_RETENTION_COMPLETE",
  "issued_at": "2026-11-30T11:00:00Z"
}
```

**Đây là schema minh họa**; một thực thi thực cần phân biệt field nào `DELETE` và field nào `RESTRICT`, retention/hold decision và schema validation. Các record refs có thể liên kết cá nhân, vì vậy event cũng cần **encryption/ACL/retention và consumer purpose**.

### Nguyên tắc version-aware

- Một event upsert ở version 152 đến **sau** deletion version 153 **không được resurrect** giá trị cũ.
- Một tombstone trùng version 153 nên **idempotent**.
- Event có tenant/record không khớp nguồn đáng tin **bị từ chối**, không xóa dữ liệu khác.
- Consumer phải lưu **high-water mark/last applied version** hoặc state tương đương cho record.
- Nếu cần hỗ trợ restore/backfill trước đây, một **deletion ledger** hoặc authoritative restriction service phải được kiểm tra trước khi serving.
- Tombstone có thể cần tồn tại qua thời gian các nguồn replay/backfill còn có thể gửi dữ liệu cũ. **TTL quá ngắn** có thể cho phép dữ liệu tái xuất hiện.
- TTL tombstone không được quyết định ngẫu nhiên theo file cleanup; phải phù hợp **event retention/replay horizon, offline consumers và policy**.

### Tombstone không thay xóa bản cũ

Một consumer nhận `DELETE` nhưng vẫn giữ raw payload trong `dead_letter_queue`, S3 staging, snapshots hoặc search cache thì chưa hoàn thành xử lý bản copy. Tombstone điều khiển trạng thái; **cleanup và verification** phải theo từng downstream asset.

## 11. Transactional outbox và sự cố dual-write

Nếu primary xóa record rồi riêng biệt gửi event `DELETE` lên message broker, có thể xảy ra:

1. `DELETE` trong DB commit thành công.
2. Process crash trước khi publish event.
3. Primary không còn record, warehouse/search vẫn còn bản cũ.

Ngược lại, publish event trước khi DB commit rồi transaction rollback có thể khiến consumer xóa nhầm dữ liệu vẫn hợp lệ.

### Transactional outbox

Ghi **thay đổi nguồn và event cần xuất** trong cùng transaction database (nếu kiến trúc hỗ trợ), sau đó một worker/CDC đọc outbox và publish **ít nhất một lần**, với consumer **idempotent**. Điều này giảm cửa sổ “commit xóa nhưng event thất lạc” nhưng **không tự bảo đảm consumer đã xử lý đúng**, vì downstream vẫn có lỗi, lag hoặc schema mismatch.

```mermaid
sequenceDiagram
    participant API as Authorized deletion API
    participant DB as Primary + outbox transaction
    participant P as Outbox publisher
    participant BUS as Event transport
    participant C as Consumer/replica
    participant LED as Acknowledgement ledger

    API->>DB: Commit scoped removal + outbox event
    DB-->>API: Commit + source version
    P->>DB: Read unpublished outbox entries
    P->>BUS: Publish deletion event (retry possible)
    BUS->>C: Deliver event (duplicates/late possible)
    C->>C: Compare version; remove/invalidate
    C->>LED: Ack applied version + outcome
    LED-->>API: Reconciliation state
```

**Không gắn `source committed` với `downstream verified` thành cùng một trạng thái.** Cần job reconcile riêng và evidence theo từng loại replica.

## 12. State machine của một yêu cầu xóa nhiều bản sao

Một deletion workflow nên lưu ít dữ liệu nhưng đủ phân biệt các bước:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATING
    VALIDATING --> REJECTED: invalid scope/authority
    VALIDATING --> ON_HOLD: retention/hold review
    VALIDATING --> APPROVED: permitted scoped disposition
    ON_HOLD --> VALIDATING: authorized release/review
    APPROVED --> SOURCE_APPLYING
    SOURCE_APPLYING --> SOURCE_APPLIED
    SOURCE_APPLIED --> PROPAGATING
    PROPAGATING --> PARTIAL: timeout/lag/failed consumer
    PARTIAL --> PROPAGATING: retry/reconcile
    PROPAGATING --> VERIFYING
    VERIFYING --> PARTIAL: stale read/copy found
    VERIFYING --> VERIFIED: all required checks pass
    VERIFIED --> CLOSED
    REJECTED --> [*]
    CLOSED --> [*]
```

**Không gắn mọi hệ thống vào một cờ boolean `is_deleted`**. Ví dụ `SOURCE_APPLIED` có nghĩa primary đã được xử lý; `PARTIAL` phản ánh tồn tại consumer chưa áp; `VERIFIED` chỉ đúng khi các **điểm trong scope đã được kiểm tra theo yêu cầu**, với sự ghi nhận đầy đủ những bản sao lịch sử hoặc bên ngoài không thể xóa/quan sát tức thì.

Trường hợp chỉ **hạn chế sử dụng** chứ chưa xóa vật lý cần trạng thái riêng (`RESTRICTED`), không trộn với `HARD_DELETED` và không công bố “đã xóa”.

## 13. Deletion ledger: dấu vết tối thiểu để đối soát và chống tái xuất hiện

Một **deletion ledger** là nơi ghi **quyết định xử lý và trạng thái đã áp dụng**, không phải kho sao chép hồ sơ của người dùng. Nó hữu ích khi có nhiều consumer, backup cũ và sự kiện bất đồng bộ.

| Trường logic | Mục đích | Kiểm soát |
| --- | --- | --- |
| `deletion_ref` | ID bất biến cho workflow và idempotency. | Opaque, không nhúng PII. |
| `tenant_ref`, `subject_ref`/`record_ref` | Xác định đối tượng, chống cross-tenant. | Trusted identity, phân quyền chính ledger. |
| `field_ids`/`disposition_scope` | Xóa trường nào hay cả record, có restriction không? | Allowlist và data classification. |
| `record_type`/`purpose_ref` | Lý do xử lý, phân biệt invoice/contact. | Không lấy từ request tự khai. |
| `decision_ref`/`policy_version` | Chứng minh phê duyệt/hold được xét. | Retention riêng, immutable audit hợp lý. |
| `source_version`/`commit_marker` | Điểm thay đổi tại nguồn. | Dùng để chống replay và verify. |
| `replica_target_ref` | Đích nào bắt buộc nhận disposition. | Inventory có owner, loại nguồn và trạng thái. |
| `ack_version`/`ack_outcome` | Consumer đã áp version nào, có xác minh? | Không tin `ACK_SENT` như `ACK_VERIFIED`. |
| `restore_reconcile_state` | Backup/DR phải áp lại disposition khi phục vụ. | Tách với raw backup metadata. |
| `created_at`/`last_verified_at` | SLA và độ mới bằng chứng. | UTC/timezone minh bạch. |
| `residual_risk`/`exception_ref` | Bản còn trong phạm vi retention hoặc ngoài kiểm soát. | Có owner và lý do hợp lệ. |

**Ledger là dữ liệu xử lý có thể liên kết tới cá nhân**. Không lưu raw PII, bản JSON toàn record, full export path có thông tin khách hoặc secret. Quyền xem/ghi ledger nên tách; retention của metadata cần có mục đích và căn cứ riêng, không mặc định giữ vô hạn.

### Hai loại sự thật cần giữ riêng

- **Authoritative decision:** record/field nào phải bị xóa hoặc hạn chế, phiên bản nào.
- **Observed state:** replica/consumer nào báo đã áp, điểm nào có bằng chứng không thể phục vụ dữ liệu cũ.

Một consumer gửi `ACK_APPLIED` chưa đủ khi **đường query khác** còn thấy dữ liệu, search cache vẫn lưu snippet hoặc replica phục vụ snapshot cũ.

## 14. Mô hình PostgreSQL: deletion requests, targets và outbox

Ví dụ schema khái niệm lưu trạng thái xóa, không lưu payload nhạy cảm:

```sql
-- PostgreSQL: mẫu giáo dục, cần migration, quyền, RLS và audit thực tế.
CREATE TABLE deletion_requests (
    deletion_ref UUID PRIMARY KEY,
    tenant_ref TEXT NOT NULL,
    subject_ref TEXT NOT NULL,
    record_ref TEXT NOT NULL,
    record_type TEXT NOT NULL,
    scope_ref TEXT NOT NULL,
    decision_ref TEXT NOT NULL,
    decision_policy_version BIGINT NOT NULL,
    expected_source_version BIGINT NOT NULL,
    disposition TEXT NOT NULL CHECK (
        disposition IN ('FIELD_REMOVE','RECORD_DELETE','RESTRICT_USE')
    ),
    state TEXT NOT NULL CHECK (
        state IN ('REQUESTED','VALIDATING','ON_HOLD','APPROVED',
                  'SOURCE_APPLYING','SOURCE_APPLIED','PROPAGATING',
                  'PARTIAL','VERIFYING','VERIFIED','CLOSED','REJECTED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE deletion_targets (
    deletion_ref UUID NOT NULL REFERENCES deletion_requests(deletion_ref),
    target_ref TEXT NOT NULL,
    target_type TEXT NOT NULL,
    required_for_serving BOOLEAN NOT NULL DEFAULT TRUE,
    apply_status TEXT NOT NULL CHECK (
        apply_status IN ('PENDING','APPLYING','APPLIED','FAILED',
                         'NOT_APPLICABLE','RESTRICTED','UNOBSERVABLE')
    ),
    source_version_seen BIGINT,
    last_ack_at TIMESTAMPTZ,
    verified_at TIMESTAMPTZ,
    PRIMARY KEY (deletion_ref, target_ref)
);

CREATE TABLE deletion_outbox (
    event_ref UUID PRIMARY KEY,
    deletion_ref UUID NOT NULL REFERENCES deletion_requests(deletion_ref),
    source_version BIGINT NOT NULL,
    event_kind TEXT NOT NULL,
    published_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX deletion_targets_pending_idx
    ON deletion_targets (apply_status, last_ack_at);
```

**Giới hạn của schema:**

1. `scope_ref` cần trỏ tới cấu trúc field/tenant/action **được đóng băng theo decision version**, không có mutable scope do client sửa sau approval.
2. `expected_source_version` phải dùng **optimistic concurrency/transaction predicate**, tránh xóa nhầm record đã đổi.
3. `deletion_targets` chưa chứa tenant key trực tiếp; cần constraint/authorization chống join cross-tenant trong thiết kế thật.
4. `deletion_outbox` phải được ghi **cùng transaction với source mutation** nếu muốn tránh dual-write; cần unique operation/version guard và outbox cleanup theo chính sách.
5. Chưa thể hiện hold release, provider actions, audit integrity, thông báo, error taxonomy hay backup/DR ledger.
6. Database metadata không thể đại diện **mọi file đã tải ở đối tác**; trạng thái `UNOBSERVABLE` phải được báo trung thực.
7. Vì state thay đổi nhiều, cần **transition validation**, tránh bất kỳ worker nào sửa trực tiếp `VERIFIED` khi chưa kiểm tra.

Schema chỉ làm rõ thông tin cần có. **Không sao chép y nguyên thành production database** mà thiếu tenancy, role, encryption, retry/ack và reconciliation.

## 15. Transaction xóa source: chọn đúng phạm vi và tránh race

Với nguồn giao dịch, thao tác xóa nên có:

- **Verified subject/tenant/record identity**, không dựa duy nhất vào email hoặc user-supplied ID.
- **Decision ref + policy version** đã được data owner/authority duyệt.
- **Expected row version** để tránh một job cũ ghi đè thay đổi mới.
- **Record type và field allowlist** để không xóa invoice khi chỉ contact hết hạn.
- **Atomic source change + outbox write** khi cùng DB transaction.
- **Audit tối thiểu** và lỗi có phân loại, không log raw field.
- **Quy tắc retry/idempotency** khi worker chạy lại sau timeout.
- **Delete fence** hoặc restriction ngay tại API nếu downstream chưa xóa xong.

### Pseudocode SQL minh họa

```sql
-- Giả định deletion request đã được thẩm định ở tầng nghiệp vụ.
-- Bind :verified_tenant, :record_ref, :expected_version, :event_ref,
-- :deletion_ref, :next_version từ nguồn tin cậy.
BEGIN;

UPDATE shipment_contacts
SET
    delivery_phone = NULL,
    delivery_address = NULL,
    record_version = :next_version,
    updated_at = now()
WHERE tenant_ref = :verified_tenant
  AND record_ref = :record_ref
  AND record_version = :expected_version;

-- Ứng dụng PHẢI kiểm tra đúng một row được thay đổi ở trên
-- trước khi ghi outbox và COMMIT; nếu 0 row, ROLLBACK/re-evaluate.

INSERT INTO deletion_outbox (
    event_ref, deletion_ref, source_version, event_kind
) VALUES (
    :event_ref, :deletion_ref, :next_version, 'FIELD_REMOVED'
);

COMMIT;
```

**Không chạy bản minh họa như script tự động**: cơ chế xác nhận affected rows, rollback/commit và concurrency phải được implement đúng driver/framework; khi 0 rows hoặc sai schema, không commit một event giả.

### Delete vs null semantics

`NULL` có thể nghĩa là “chưa biết”, “không cung cấp” hoặc “đã xóa”. Nếu ứng dụng cần phân biệt, có thể dùng **restricted status/tombstone** ở metadata, không phải giữ raw PII để làm bằng chứng. Nếu source data model không cho null, cần migration domain model với data owner, không ép xóa bằng một giá trị giả có thể bị consumer hiểu nhầm.

## 16. Quản lý acknowledgement: nhận event khác với áp thành công

Một consumer có thể gửi ack ở nhiều điểm:

| Mức ack | Điều chứng minh | Điều chưa chứng minh |
| --- | --- | --- |
| `RECEIVED` | Broker/consumer nhận event. | Chưa áp thay đổi ở storage. |
| `VALIDATED` | Schema, nguồn, version và scope hợp lệ. | Chưa xóa được document/row. |
| `APPLIED` | Hệ đích báo mutation thành công. | Cache/alternate read path có thể chưa cập nhật. |
| `QUERY_VERIFIED` | Điểm đọc được kiểm tra theo policy và snapshot/version. | Backup/partner/offline copy có thể còn. |
| `CONTINUOUS_GUARD_ACTIVE` | Có fence/quyền ngăn stale data phục vụ. | Không đồng nghĩa vật lý đã được xóa. |
| `IRRELEVANT_WITH_REASON` | Target không có dữ liệu phù hợp theo lineage/decision. | Cần bằng chứng và owner, không tự skip lỗi. |
| `UNOBSERVABLE` | Chưa thể kiểm chứng bên nhận hoặc hệ không có telemetry. | Không được đánh dấu clean. |

**Không đặt `VERIFIED` ngay khi broker offset được commit**. Offset có thể được commit trước khi database sink ghi xong; phải thiết kế thứ tự acknowledgement và retry cho từng consumer.

### Quorum và scope

Một replication quorum có thể xác nhận đủ số replica để commit hoặc availability. Nhưng **quorum để vận hành database không phải quorum để tuyên bố xóa trên mọi bản sao bắt buộc**. Nếu kế hoạch deletion yêu cầu 5 hệ đích, ack của 3 hệ không cho phép nói 5 hệ đều đã xóa. Tách hai đại lượng:

- **Operational consistency target:** số node/ack để hệ thống hoạt động theo SLA.
- **Deletion coverage target:** tập đích trong data map phải xử lý hoặc có exception được duyệt.

## 17. Lag, unavailable consumers và chiến lược fail secure

Giả sử xóa contact trên primary lúc T0, nhưng read replica ở vùng khác lag 90 giây. Trong khoảng đó, một API vẫn route `GET /customer/contact` sang replica.

### Lựa chọn bảo vệ

| Chiến lược | Ưu điểm | Trade-off |
| --- | --- | --- |
| **Read routing to updated primary** | Phục vụ kết quả mới ngay nếu primary đã cập nhật. | Tăng tải, phải bảo đảm không có cache stale. |
| **Replica replay fence** | Chỉ cho đọc khi replica đã replay qua commit marker. | Có thể tăng latency hoặc làm request chờ/timeout. |
| **Central restriction/deny** | Chặn disclose khi deletion chưa verified. | Có thể tạm giảm availability của action cần dữ liệu. |
| **Force session/cache invalidation** | Giảm stale data từ các lớp trung gian. | Phải nắm các cache và TTL, không thu hồi file đã tải. |
| **Quarantine unavailable replica** | Không cho replica lag/partition phục vụ sensitive reads. | Giảm capacity và ảnh hưởng routing. |
| **Eventual cleanup with explicit pending** | Cho phép hệ thống xử lý async và theo dõi đầy đủ. | Chỉ phù hợp nếu đường đọc được bảo vệ trong thời gian chờ. |

**Không cho response trả bản dữ liệu cũ rồi ghi `deletion pending` trong audit là đủ.** Nếu policy yêu cầu ngừng cung cấp field, enforcement phải chặn stale serving. Mặt khác, không khóa toàn bộ hệ thống không cần thiết nếu có thể **omit field hoặc route đúng endpoint**.

### Consumer offline lâu ngày

Khi subscriber trở lại, nó có thể nhận một loạt event cũ. Nếu tombstone bị compact/expired hoặc backfill bỏ qua ledger, dữ liệu có thể resurrect. Vì vậy, on-reconnect phải **reconcile authoritative deletion state** với local records, thay vì tin rằng đọc lại event log luôn đầy đủ.

## 18. Reorder, duplicate và late events trong CDC/streaming

Các hệ thống bất đồng bộ có thể giao event:

- **Duplicate:** cùng DELETE hai lần.
- **Out of order:** UPSERT v150 đến sau DELETE v153.
- **Partition out of order:** event của một record đi qua topic/shard khác.
- **Delayed:** sự kiện trước khi xóa đến rất muộn.
- **Replay:** consumer khởi động lại từ offset cũ.
- **Backfill:** job snapshot tạo lại full dataset dựa trên nguồn lịch sử.
- **Schema drift:** event v2 đổi field path, consumer không hiểu tombstone.
- **Reparent/failover:** primary mới phát sequence hoặc cursor khác.

### Quy tắc thiết kế

1. Dùng **monotonic version/sequence per record** hoặc một cơ chế ordering đáng tin theo hệ thống nguồn.
2. So sánh **tenant + record + field/domain + version**, không chỉ raw event timestamp có thể lệch đồng hồ.
3. Khi áp DELETE, giữ **minimum deletion version** hoặc thông tin tương đương đủ chống UPSERT cũ.
4. Event trùng phải **idempotent**; không tạo side effect như xóa nhầm dữ liệu mới.
5. Event mất metadata hoặc sai scope phải đưa vào **quarantine/review**, không đoán và xóa theo key trùng.
6. Định nghĩa rõ khi nào có thể **hồi sinh record hợp lệ bằng một phiên bản mới** sau quyết định/hồ sơ mới; không mặc định mọi upsert mãi mãi bị cấm.
7. Khi recover từ backup, **reconcile ledger** trước khi bật consumer/serving.
8. Nếu versioning không đủ để phân biệt tính nhân quả, cần protocol/source-of-truth phù hợp thay vì vá bằng `last_updated_at` thiếu tin cậy.

**Không dùng wall-clock event time làm tiêu chuẩn duy nhất** nếu nhiều producer có thời gian không đồng bộ. Trong thực tế cần thiết kế ordering/key semantics nhất quán theo domain.

## 19. Java/Spring Boot: consumer áp tombstone có kiểm tra version

Ví dụ dưới là **pseudocode kiến trúc**, không phải Spring component chạy ngay. Nó minh họa một sink/consumer chỉ xóa các bản cũ đúng tenant và ghi acknowledgement sau khi transaction storage thành công.

```java
DeletionAck applyDeletionEvent(
        VerifiedDeletionEvent event, ScopedConsumerIdentity identity) {

    if (!event.signatureAndSchemaValid()
            || !identity.canConsume(event.tenantRef(), event.targetRef())) {
        return DeletionAck.rejected("INVALID_EVENT_OR_SCOPE");
    }

    // Reference the trusted deletion authority; do not trust raw client events.
    DeletionDecision decision = deletionAuthority.loadDecision(
        event.deletionRef(), event.tenantRef(), event.recordRef()
    );

    if (decision == null || !decision.isApprovedFor(
            event.fieldIds(), event.sourceVersion())) {
        return DeletionAck.needsReview("MISSING_TRUSTED_DECISION");
    }

    // This operation must be transactionally atomic in the sink's state model.
    return sinkTransaction.execute(() -> {
        ConsumerRecordState state = sinkRepository.loadForUpdate(
            event.tenantRef(), event.recordRef()
        );

        // A newer unrelated field update must NOT suppress this deletion.
        // This watermark is scoped to the fields/record being removed.
        if (state != null
                && state.deletedScopeWatermark(decision.dispositionScope())
                        >= event.sourceVersion()) {
            return DeletionAck.idempotent(
                event.sourceVersion(), "ALREADY_APPLIED_OR_NEWER"
            );
        }

        // Remove only the approved fields or record; keep valid retained data.
        sinkRepository.applyScopedDisposition(
            event.tenantRef(),
            event.recordRef(),
            decision.dispositionScope(),
            event.sourceVersion()
        );

        sinkRepository.recordDeletedScopeWatermark(
            event.tenantRef(), event.recordRef(),
            decision.dispositionScope(), event.sourceVersion()
        );

        // Persist ack/outbox within the sink transaction where possible.
        sinkAckOutbox.recordApplied(
            event.deletionRef(), event.targetRef(), event.sourceVersion()
        );
        return DeletionAck.applied(event.sourceVersion());
    });
}
```

**Không bỏ qua những giới hạn sau:**

- `VerifiedDeletionEvent` phải được xác thực từ broker/connector với consumer ACL, source authenticity và chống replay/scope mixing phù hợp.
- `deletionAuthority` không nên trả raw PII; chỉ quyết định, version, allowed field IDs và purpose/hold status.
- Trạng thái `deletedScopeWatermark` phải được **giữ bền vững kể cả sau khi xóa row**; nếu không UPSERT cũ có thể tạo lại record khi không còn state. Mốc này chỉ dành cho scope đã xóa, không phải `lastAppliedVersion` chung của mọi field.
- Với field-level delete, **version của record và field** phải được thiết kế nhất quán; một update mới của field không liên quan **không được làm hệ thống bỏ qua quyết định xóa còn hiệu lực**. Nếu một field nhạy cảm được tạo lại có căn cứ mới, cần policy/version và authority mới, không tự hồi sinh từ event cũ.
- `sinkTransaction` phải thực sự bao gồm mutation + checkpoint/ack outbox trong cùng phạm vi atomicity có thể, không chỉ transaction giả.
- Broker offset chỉ được tiến theo giao ước delivery/ack thích hợp, không phải bất cứ khi nào method trả `APPLIED`.
- `APPLIED` không bảo đảm cache, index replicas hoặc export đã hết dữ liệu; cần read-path verification.
- Nếu source version nhỏ hơn trạng thái hiện tại nhưng có conflict về purpose/record ID, cần triage; không xóa bằng rule “mới nhất thắng” thiếu authority.
- Không serialize raw customer entity trong logs, DLQ hoặc exceptions.

## 20. Deletion API và idempotency của yêu cầu ở nguồn

Một API xử lý yêu cầu xóa có thể nhận **reference**, nhưng không nên để người gọi tự quyết policy bằng `force=true`.

```http
POST /v1/data-deletion-requests
Authorization: Bearer <scoped-token>
Content-Type: application/json

{
  "subject_ref": "subject_demo_91",
  "record_type": "SHIPPING_CONTACT",
  "requested_action": "REMOVE_AFTER_RETENTION_REVIEW",
  "purpose_ref": "FULFILLMENT_COMPLETE",
  "idempotency_ref": "request_demo_58"
}
```

**Ví dụ chỉ mô tả hợp đồng dữ liệu**, không phải endpoint production. Server phải:

- Xác minh identity, chủ thể/đại diện hợp lệ, tenant và loại yêu cầu.
- Kiểm tra **record ownership**, authority, purpose, retention/hold; không tin `purpose_ref` do client nói là approved.
- Chuyển yêu cầu qua review khi cần, không cam kết đã xóa ngay khi trả HTTP 202.
- Sinh `deletion_ref` và scope/version được server quyết định; không nhận raw SQL/table path từ client.
- Dùng idempotency theo requester/tenant/request scope, tránh hai yêu cầu giống nhau dẫn tới xóa chéo.
- Trả trạng thái trung thực: `ACCEPTED`/`VALIDATING` không đồng nghĩa `SOURCE_APPLIED` hay `VERIFIED`.
- Có endpoint tra trạng thái dùng authorization, không tiết lộ người/record khác chỉ vì biết `deletion_ref`.

### Sự khác biệt giữa retry request và tái yêu cầu hợp lệ

Một retry cùng idempotency key với payload khác phải bị **từ chối hoặc review**, không “thay scope” ngầm. Một yêu cầu mới sau khi record thay đổi phải được thẩm định lại và tạo version/decision mới, không dùng approval cũ để xóa dữ liệu mới ngoài phạm vi.

## 21. Search index, cache, materialized view và vector store

Các bản dẫn xuất thường **không tự biến mất** vì database primary phát một SQL DELETE.

| Đích | Cần xử lý | Rủi ro còn lại |
| --- | --- | --- |
| **Redis/application cache** | Invalidate key theo tenant/record/field, ngăn cache refill từ stale read. | TTL dài, key aliases, object serialization. |
| **CDN/object cache** | Invalidate/purge theo provider và kiểm tra các URL/versions. | Edge TTL, client offline, bearer URL. |
| **Full-text search** | Delete document/token index và snippet, reindex đúng version. | Search results cache và index refresh lag. |
| **OCR/preview** | Remove derived text/thumbnail/preview theo document lineage. | Source đã xóa nhưng preview còn public. |
| **Vector/embedding store** | Delete vector/chunks và association refs, review backups. | Embeddings có thể tiết lộ nội dung, không tự anonymous. |
| **Materialized view** | Refresh/incremental update có DELETE semantics đúng. | View lưu kết quả cũ, refresh job không chạy. |
| **Data warehouse** | Row/field delete hoặc transform/aggregate rebuild. | Raw landing zone, historical partitions và export. |
| **Feature store** | Delete entity feature keyed đúng identity/version. | Offline training datasets và model artifacts cần đánh giá riêng. |

**Nên có source-to-derived lineage** đủ chỉ ra record/field nào tạo ra document/chunk/index entry; nếu chỉ biết một file name hoặc một hash chung, xóa có thể quá rộng hoặc thiếu. Sau xóa phải kiểm tra **các query paths** phù hợp và quyền đọc/tenant filters.

### Ngăn “cache refill từ replica cũ”

Trình tự nguy hiểm:

1. Primary xóa contact.
2. Cache entry bị invalidate.
3. API đọc read replica đang lag.
4. API ghi lại contact cũ vào cache với TTL mới.

Giải pháp là **read fence/restriction trong thời gian propagation**, hoặc dùng source có marker đã cập nhật; cache invalidation một lần không giải quyết vòng lặp trên.

## 22. Replicas trong analytics, CDC, DLQ và non-production

Một consumer analytics có thể giữ dữ liệu **nhiều hơn mục đích ban đầu** vì đăng ký full row. Sau deletion:

- Warehouse sink phải áp `DELETE` hoặc rebuild projection đúng scope.
- Raw landing zone/ETL staging phải được quản lý riêng, không chỉ sửa final table.
- CDC retention và DLQ có thể còn payload cũ; giảm raw content ở nguồn và xử lý theo policy.
- Consumer mới đăng ký sau này phải nhận **deletion state** trước khi dùng historical backfill.
- Offline training/test artifacts có thể cần quy trình riêng: restrict, recreate synthetic, cleanup có owner.
- BI dashboard có cache/extract riêng và quyền export khác source.
- Data contracts nên khai báo **field allowlist**, purpose, retention và deletion propagation capability.
- Nếu source đã xóa nhưng warehouse aggregate vẫn được giữ, đánh giá khả năng tái nhận diện và purpose; không tự cho rằng mọi aggregate đều phải xóa hoặc đều vô hại.

### Backfill là một deletion boundary

Đừng cho job `snapshot_to_warehouse` khởi chạy từ bản chụp cũ rồi upsert dữ liệu trước ngày xóa. Trước khi publish, phải:

1. Xác định source snapshot/version và processing purpose.
2. Đọc authoritative deletion/restriction state có quyền.
3. Filter/tombstone các record/field không còn được phục vụ.
4. Đảm bảo write versions không thắng deletion mới bằng một timestamp sai.
5. Kiểm tra output allowlist và synthetic markers trước khi mở consumer.

## 23. Xóa toàn bộ replica resource: điều kiện trước khi thực hiện

**Ngừng một read replica hoặc database copy không còn cần thiết** là bài toán infrastructure decommissioning, khác xóa một row.

### Pre-deletion checklist

1. **Owner và purpose**: Ai tạo replica, vì sao, còn nhiệm vụ báo cáo/DR/khả dụng không?
2. **Topology**: Replica là follower của node nào, có child replicas, replication slots, listeners, DNS hay load balancer?
3. **Traffic**: Ứng dụng, BI, connector nào đang đọc? Có alternate route hoặc cutover được duyệt?
4. **Failover/DR**: Replica có nằm trong chiến lược HA, RPO/RTO hoặc vị trí DR bắt buộc không?
5. **Dependencies**: Backup agent, monitoring, alerting, read pool, CDC subscriptions, jobs và pipelines.
6. **Data classification**: Có dữ liệu Restricted/PII, key/IAM/access logging gì?
7. **Retention/hold**: Replica resource và snapshot tạo từ nó có phải giữ vì nghĩa vụ hay điều tra không?
8. **Recovery**: Cần giữ recovery point nào theo policy, restore drill có kết quả?
9. **Permissions**: Ai được `DELETE_REPLICA`? Có JIT, separation of duties, change approval?
10. **Identity/version guard**: Đúng cluster, environment, region và resource ID/version, không dùng tên “prod-replica” mơ hồ.
11. **Cost**: Ước lượng tiết kiệm thực tế, phần backup/snapshot/egress còn tính phí.
12. **Verification**: Sau delete, kiểm provider inventory, DNS/routes, snapshot artifacts, grants và billing.

### Nguy cơ lớn nhất: xóa nhầm bản phục vụ DR

Một runbook “không thấy query 7 ngày → delete read replica” có thể xóa **cold standby chỉ dùng khi thảm họa**. Cần review **vai trò khôi phục, RPO/RTO, các thử nghiệm failover** trước khi đánh giá là bản sao thừa. Không tự suy “không có traffic” = “không có purpose”.

## 24. Workflow xóa replica instance theo control plane

```mermaid
flowchart TD
    A["Inventory: replica resource + owner"] --> B["Dependency and DR impact review"]
    B --> C{"Still needed / hold / recovery obligation?"}
    C -- "Yes" --> KEEP["Keep with scoped access + review date"]
    C -- "Unknown" --> REVIEW["Escalate; do not delete"]
    C -- "No" --> D["Approve exact resource/region/version"]
    D --> E["Drain clients / move traffic / stop writers"]
    E --> F["Detach replication/child dependencies per provider"]
    F --> G["Revoke access + check snapshots/key dependencies"]
    G --> H["Delete via authorized control plane"]
    H --> I["Verify no active replica/endpoints/child copies"]
    I --> J["Track retained backups, residual data and costs"]
    J --> K["Close change with evidence and owner"]
```

**Thứ tự thực thi khác nhau theo engine/provider**: có nơi không cần detach, có nơi không cho delete khi còn children/replication slot, có nơi giữ automated backups hoặc final snapshot. Luôn dùng **runbook đã thử trong staging**, đọc provider-specific API semantics trong deployment thật, có precondition/idempotency và không hứa “delete API 200” đồng nghĩa xóa dữ liệu vật lý lập tức.

### Xóa replica không đồng nghĩa xóa primary

Một read replica của primary có thể được hủy mà primary tiếp tục phục vụ, nhưng phải kiểm tra **replication topology và chức năng failover**; không ra lệnh `DROP DATABASE` hoặc `DELETE PRIMARY` khi mục tiêu chỉ là instance follower.

## 25. Khác biệt giữa replica drop, failover, switchover và scale-in

| Hành động | Mục đích | Điều phải kiểm |
| --- | --- | --- |
| **Drop/delete follower** | Loại bỏ một bản sao không còn cần. | Ownership, traffic, children, backups, DR capacity. |
| **Planned switchover** | Đổi node primary có kiểm soát. | Replication state, application endpoints, transaction continuity. |
| **Unplanned failover** | Đưa standby lên phục vụ khi primary lỗi. | Last applied deletion marker, possible lag/loss, access/retention controls. |
| **Scale-in read pool** | Giảm số replica để tiết kiệm chi phí. | Read latency, SLA, load balancer và sự thay đổi HA. |
| **Regional evacuation** | Di chuyển/hủy các copies ở vùng không còn dùng. | Residency, keys, replication, retained snapshots, routing. |
| **Delete data on all replicas** | Bảo đảm một scope dữ liệu không còn phục vụ. | Transaction/propagation/consumers, không nhất thiết drop instance. |

**Failover không phải sự kiện bảo đảm deletion.** Khi standby được promote, nó có thể chưa áp mọi transaction từ primary cũ tùy kiến trúc và failure mode. Cần **read gate/deletion ledger reconciliation** trước khi trả sensitive data.

## 26. Backup và PITR: lịch sử cũ tồn tại có điều kiện

**Point-in-time recovery (PITR)** có thể phục hồi trạng thái trước một yêu cầu xóa. Backup/snapshot có cơ chế retention riêng, thường **không áp delete realtime** vào ảnh bất biến.

### Phân loại tác vụ

| Tác vụ | Nguyên tắc |
| --- | --- |
| **Source delete** | Xử lý record/field ở nguồn phục vụ theo quyết định. |
| **Replica catch-up** | Replay/cursor/consumer áp source change và read restrictions. |
| **Backup retention** | Giữ/xóa theo DR, policy và nghĩa vụ, không tùy tiện phá chain. |
| **Snapshot lifecycle cleanup** | Prune theo dependencies và chính sách provider; xác minh bản còn. |
| **Restore to isolation** | Khôi phục vào boundary không mở public serving. |
| **Restore reconciliation** | Áp deletion/restriction/permission changes sau recovery point. |
| **Historical data access** | Chỉ người/workload có purpose, review và quyền hạn mới được đọc phục hồi. |

### Khi nào được tuyên bố xóa?

Không thể nói “không còn bất kỳ byte nào ở bất kỳ nơi đâu” chỉ vì source DELETE đã commit. Có thể phát biểu có phạm vi:

> Đã xác minh record/field không còn được phục vụ tại primary, hai read replicas và search index thuộc hệ thống theo scope; warehouse đang đối soát; recovery snapshots vẫn được giữ theo lịch phục hồi có kiểm soát và được yêu cầu reconcile deletion trước khi serving.

Đây là cách nói **trung thực, kiểm chứng được** và phù hợp vận hành hơn.

## 27. Restore reconciliation: không để bản ghi đã xóa sống lại

Giả sử lúc **D0** snapshot được chụp, lúc **D1** contact đã được xóa hợp lệ ở primary và các read replicas, đến **D2** một sự cố buộc DR restore snapshot D0. Nếu hệ thống mở API ngay sau khi database báo `healthy`, contact từ D0 có thể **được phục vụ trở lại**, mặc dù yêu cầu D1 từng được xác nhận hoàn thành.

### Runbook bảo vệ restore

1. **Restore vào môi trường cách ly**: chưa mở đường public/client, credentials và key scopes giới hạn.
2. **Xác minh recovery point**: snapshot/backup ID, timezone, log position, region, schema, data classification.
3. **Nạp authoritative deletion/restriction ledger** được bảo vệ, có version và độ tin cậy độc lập với snapshot cũ.
4. **Đối chiếu mọi quyết định sau recovery point**: xóa, hạn chế xử lý, thay đổi nhãn, role/revocation và thay đổi purpose có liên quan.
5. **Áp disposition** tới restored primary/replicas/consumer targets theo đúng record/field và hold.
6. **Chặn replay cũ** làm upsert raw data từ CDC/ETL/queues hoặc offline clients.
7. **Invalidate search/cache/index** và derived copies được khôi phục từ bản cũ.
8. **Kiểm thử bằng synthetic deleted records** và verify authorized/unauthorized read paths.
9. **Mở phục vụ có điều kiện** sau khi deletion/permission gates đạt, với owner phê duyệt.
10. **Ghi lại verification và residual risks**; không hứa xóa lịch sử backup ngoài policy.

### Sơ đồ phục hồi

```mermaid
flowchart TD
    S["Old snapshot / PITR point"] --> ISO["Restore isolated, serving disabled"]
    LED[("Authoritative deletion/restriction ledger")] --> GATE["Replay decisions after recovery point"]
    ISO --> GATE
    GATE --> CDC["Reconcile CDC / downstream versions"]
    CDC --> IDX["Rebuild or invalidate index/cache"]
    IDX --> CHECK["Synthetic tests + permission/field verification"]
    CHECK --> DEC{"Serving controls verified?"}
    DEC -- "No" --> HOLD["Keep access blocked; investigate"]
    HOLD --> GATE
    DEC -- "Yes" --> READY["Authorized controlled cutover"]
```

**Điểm yếu quan trọng:** Nếu deletion ledger cũng bị restore lùi về D0, các quyết định D1 sẽ mất. Vì vậy phải bảo vệ durability, backup, IAM và khả năng truy nguyên của **authoritative deletion state** độc lập hoặc có cơ chế phục hồi đầy đủ, không lưu nó chỉ trong một bảng cùng bị rollback mà không có kế hoạch.

## 28. Khóa mã hóa và crypto-erasure đối với replicas

Nếu dữ liệu trên các replica được mã hóa, khóa có thể được quản lý theo **tenant, record, field, data domain hoặc cả hệ thống**. Xóa bản mã và hủy khóa là hai việc khác nhau.

| Thao tác | Ý nghĩa | Nguy cơ |
| --- | --- | --- |
| Xóa field ciphertext tại source | Đường phục vụ nguồn không còn giá trị. | Old snapshots, backup, search exports vẫn có thể có copy. |
| Propagate ciphertext deletion | Đích liên quan cập nhật hoặc xóa cùng field. | Consumer/replica lag hoặc không hỗ trợ DELETE. |
| Revoke decrypt permission | Principal không còn quyền dùng key/service. | Key vẫn tồn tại; principal khác có thể decrypt. |
| Disable KEK/key | Cản một số operation theo semantics provider. | Có thể reversible; không bằng tiêu hủy. |
| Destroy per-record DEK | Có thể hỗ trợ crypto-erasure nếu mọi bản key/material bị xử lý. | Phải xác minh wrapped DEK copies, escrow, DR và legal hold. |
| Destroy shared KEK | Ảnh hưởng mọi record mã hóa dưới miền khóa ấy. | Có thể làm mất invoice và dữ liệu hợp lệ; không dùng để xóa một người tùy tiện. |
| Delete database replica instance | Xóa tài nguyên lưu/truy cập một bản sao theo control plane. | Không bảo đảm các snapshot/key backups đã biến mất. |

**Không tuyên bố “xóa key luôn là xóa đúng một hồ sơ”** nếu nhiều record dùng cùng DEK/KEK hoặc còn bản sao khóa. Key lifecycle cần được review cùng data owner, encryption/key owner, DR và retention authority.

### Field-level encryption không thay delete propagation

Một bản encrypted `delivery_phone` vẫn cần **retention, purpose và revoke/deletion semantics**. Nếu warehouse có quyền decrypt hoặc lưu bản plaintext trước khi nguồn mã hóa, việc hủy ciphertext trên replica DB không giải quyết bản warehouse.

## 29. Phân quyền xóa replica và quyền xóa dữ liệu cá nhân

Hai nhóm quyền không nên gộp:

| Quyền | Đối tượng | Ai nên có theo nguyên tắc |
| --- | --- | --- |
| `REQUEST_PERSONAL_DATA_DELETION` | Yêu cầu cho đối tượng dữ liệu đúng thẩm quyền. | Subject/đại diện được xác thực hoặc hệ thống retention scheduler. |
| `APPROVE_DISPOSITION` | Scope và legal/hold/purpose review. | Data owner/authority được phân quyền. |
| `APPLY_SCOPED_SOURCE_DELETE` | Field/record cụ thể. | Workload xử lý deletion theo decision. |
| `PUBLISH_DELETE_EVENT` | Outbox/CDC. | Trusted connector/publisher, không cần raw data bulk. |
| `APPLY_REPLICA_TOMBSTONE` | Đích theo tenant/record/version. | Consumer identity chỉ đúng scope. |
| `VERIFY_DELETION` | Read/path metadata/synthetic tests. | Reviewer có quyền vừa đủ, không được full database export mặc định. |
| `DELETE_REPLICA_RESOURCE` | Cả DB replica/storage copy. | Cloud/DB operator JIT + change approval/SoD. |
| `DELETE_SNAPSHOT_OR_KEY` | Recovery assets và key material. | Authority riêng, guard, không tự đến từ DSAR workflow. |

**Một request xóa dữ liệu của khách không tự cấp quyền `DROP REPLICA INSTANCE`**. Ngược lại, cloud operator có quyền xóa read replica không tự quyết được một hồ sơ khách phải bị hard-delete hay giữ.

### Các guard bắt buộc

- Verified tenant/resource/region/environment.
- Scope và version được owner duyệt, không nhận từ client.
- Separation of Duties khi high-impact hoặc irrecoverable.
- JIT với TTL ngắn cho admin actions.
- Conditional checks để ngăn xóa primary hoặc DR standby cần thiết.
- Provider action ref, audit metadata, hậu kiểm effective resource state.
- Không hardcode key admin/DB root credentials trong automation.

## 30. Monitoring replica lag và dấu hiệu deletion drift

Một dashboard chỉ hiển thị `replica_status=green` không đủ chứng minh delete propagation thành công. Cần đo:

- **Replay/apply lag** theo replica, operation và criticality.
- **Oldest pending deletion** có target vẫn `PENDING`/`FAILED`.
- **Deletion version gap** giữa source và consumer per-record/partition nếu có telemetry phù hợp.
- **Tombstone processing errors** và retry/DLQ backlog.
- **Resurrection detections** sau backfill, restore hoặc failover.
- **Unowned replicas** và consumer không thuộc current data inventory.
- **Dangling replication slots/streams** sau khi remove replica.
- **Stale reads** từ API/search/cache dù source đã xóa.
- **Snapshot/backup retention mismatch** với kế hoạch đã duyệt.
- **Non-production copies** tồn tại quá thời gian ngoại lệ.
- **Cross-region IAM drift** khiến replica bị chia sẻ rộng hơn nguồn.
- **Deletion ledger accessibility** và checksum/integrity sau recovery.

### PostgreSQL quan sát replication (chỉ ví dụ)

```sql
-- Chạy tại primary có quyền giám sát phù hợp.
-- Thống kê phản ánh trạng thái tại thời điểm truy vấn và topology thực.
SELECT
    application_name,
    client_addr,
    state,
    sync_state,
    sent_lsn,
    write_lsn,
    flush_lsn,
    replay_lsn,
    replay_lag
FROM pg_stat_replication;
```

**Quan trọng:** Các cột/thống kê hỗ trợ và cách diễn giải phụ thuộc version/configuration; `replay_lag` hoặc vị trí LSN **không tự chứng minh một deletion transaction cụ thể đã apply trên mọi target**, nhất là với logical replication hoặc downstream khác. Để chứng minh delete đã replay cần **commit marker** đáng tin, mapping tới target và kiểm tra ở điểm đọc tương ứng.

### Đo đúng chất lượng

Nếu scan job không thấy record do permission denied hoặc replica tạm offline, trạng thái phải là **UNKNOWN/UNVERIFIED**, không tự kết luận data đã xóa. Không tạo query đọc raw PII chỉ để làm KPI nếu có thể kiểm bằng metadata, count synthetic, version hoặc role-scoped tests.

## 31. Reconciliation job: kiểm tra định kỳ thay vì tin hoàn toàn vào ack

Event-driven delete có tốc độ tốt, nhưng không miễn trừ reconciliation. Một job định kỳ có thể:

1. Đọc **deletion decisions đang active** từ ledger được ủy quyền.
2. Liệt kê required targets theo **data map/lineage version hiện hành**.
3. Đối chiếu `source_version` với `target_ack_version` hoặc proof tương đương.
4. Kiểm tra API/DB/search/cache có còn **khả năng phục vụ dữ liệu đã hạn chế**.
5. Tìm consumers/copies mới không có trong deletion target list cũ.
6. Đánh dấu `STALE_ACK`, `PARTIAL`, `UNOBSERVABLE` hoặc `VERIFIED` theo từng target.
7. Retry idempotent hoặc mở incident khi vượt SLO.
8. Đối soát **backfill/replay windows** và tombstone retention.
9. Ghi audit metadata tối thiểu, không tạo bảng raw PII để kiểm tra.
10. Sau failover/restore, chạy reconciliation **trước khi mở consumer** khi mục tiêu bảo vệ yêu cầu.

### Reconciliation bằng dữ liệu synthetic

Thay vì đưa một người thật vào test, có thể tạo `customer_demo_027` với contact marker giả trong môi trường được phép, xác nhận dòng thời gian:

- Primary commit deletion version 153.
- Read replica A đã replay qua marker.
- Search document và cache key của record synthetic đã bị xóa.
- Warehouse không phục vụ field sau upsert/backfill.
- Khôi phục snapshot cũ không làm record xuất hiện lại sau reconcile.

**Không suy kết quả synthetic chứng minh mọi record production đã được xóa**, nhưng nó kiểm tra **cơ chế và kênh phục vụ**. Production verification có thể kết hợp target acknowledgements, metadata và kiểm tra ngẫu nhiên có quyền theo rủi ro.

## 32. Policy-as-code cho Delete replica

Ví dụ YAML là **một policy thiết kế**, không tự chạy trên PostgreSQL, cloud hoặc queue:

```yaml
replica_deletion_policy:
  id: commerce_contact_deletion_v4
  status: APPROVED
  owner: data_governance_team
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  trigger:
    record_type: SHIPPING_CONTACT
    purpose: FULFILLMENT_RETIRED
    require:
      - verified_subject_scope
      - approved_retention_decision
      - no_applicable_hold_for_field
      - source_version_check

  disposition:
    type: FIELD_REMOVE
    fields:
      - delivery_phone
      - delivery_address
    preserve_record_types:
      - INVOICE_RECORD
    source_commit:
      require_atomic_outbox: true

  replication:
    targets_from: approved_data_lineage_registry
    physical_read_replicas:
      require_replay_fence_for_sensitive_reads: true
    logical_subscribers:
      require_versioned_tombstone: true
      require_applied_ack: true
    derived_copies:
      - search_index
      - approved_warehouse
      - application_cache
      - export_artifacts
    allow_stale_sensitive_read: false
    unobserved_target: MARK_PARTIAL_AND_ESCALATE
    late_event_strategy: RECONCILE_WITH_DELETION_LEDGER

  backup_and_restore:
    retention_policy_ref: approved_dr_schedule
    do_not_prune_chain_without_dr_review: true
    restore_isolation: REQUIRED
    reconcile_before_serving: true

  resource_decommission:
    delete_replica_instance_as_part_of_record_delete: false
    required_review:
      - infrastructure_owner
      - dr_owner
      - data_owner
    require_exact_resource_and_region: true
    verify_snapshots_and_child_replicas: true

  audit:
    store_raw_pii: false
    evidence_ref_only: true
    retention_ref: deletion_audit_schedule
```

**Không lấy YAML do client gửi làm authority.** Mỗi `tenant_ref`, record ID, field set, target và exception phải xuất phát từ nguồn tin cậy và policy đã được phê duyệt. Bảng `preserve_record_types` chỉ nhắc review: một field vẫn có thể thuộc nhiều nghĩa vụ và cần phân tích mapping trong hệ thống thực.

### Tách policy data deletion và replica infrastructure deletion

Không dùng cùng một rule tự động:

```text
WHEN data_subject_requests_delete(customer)
    => DELETE_REPLICA_INSTANCE
```

Vì instance chứa dữ liệu nhiều đối tượng và có vai trò availability. Đúng hơn:

```text
DATA_DELETE:
  verify scope + retention/hold
  change primary + publish/delete fence
  reconcile all required replicas/copies

REPLICA_DECOMMISSION:
  verify no remaining purpose/dependency/DR obligation
  drain traffic + approved control-plane delete
  verify resource, endpoints, backups and residual copies
```

## 33. SLO và KPI: cần đo khả năng xóa thực, không chỉ số lệnh DELETE

| Chỉ số | Mục đích | Sai lầm cần tránh |
| --- | --- | --- |
| `source_disposition_latency` | Thời gian từ decision hợp lệ tới source mutation. | Không tính từ `REQUESTED` nếu chưa được duyệt. |
| `read_replica_replay_lag` | Độ trễ replay/catch-up. | Không đồng nghĩa mọi consumers đã xóa. |
| `target_ack_coverage` | Số targets đã applied/verified trên total required. | Không bỏ những target offline khỏi mẫu số mà không giải thích. |
| `oldest_pending_delete_age` | Yêu cầu đang chờ lâu nhất. | Không ẩn `PARTIAL` bằng retry status. |
| `stale_sensitive_read_attempts` | Có yêu cầu đọc trên replica chưa qua fence. | Đường đọc bị chặn vẫn cần đánh giá root cause routing. |
| `resurrection_events` | Record đã xóa xuất hiện lại do backfill/restore. | Phải phân biệt upsert hợp lệ tạo record mới. |
| `tombstone_replay_conflicts` | Out-of-order/duplicate/missing key. | Không tự xóa data mới khi conflict. |
| `unknown_replica_count` | Bản sao chưa owner/purpose/lineage. | Số giảm do connector mất quyền không phải cải thiện. |
| `undecommissioned_copy_age` | Replica resource hết purpose nhưng còn tồn tại. | Xác minh DR/cold standby trước delete. |
| `derived_copy_cleanup_coverage` | Index/cache/warehouse/export đã xử lý. | Source zero rows không chứng minh copies. |
| `restore_gate_failures` | Dữ liệu xóa xuất hiện trước kiểm soát serving. | Mọi test phải dùng synthetic, không phục vụ real PII để thử. |
| `replica_delete_change_success` | Decommission đúng scope/version. | API success không bằng mọi backup/snapshot đã xóa. |
| `backup_retention_exceptions` | Retained copies ngoài lịch/hold. | Không tự xóa chain khôi phục. |
| `deletion_audit_privacy_findings` | Log/ledger không tạo PII copies mới. | Không lưu raw values chỉ để đo KPI. |
| `overprivileged_replication_accounts` | Service identities có quyền quá rộng. | “Read only” vẫn có thể dump dữ liệu. |

### Diễn giải đúng biểu đồ

Một ngày có nhiều delete requests hơn không nhất thiết hệ thống xấu; có thể là chiến dịch dọn retention đúng kế hoạch. Một dashboard hiển thị `100% ACK` vẫn đáng nghi nếu các consumer chỉ ack `RECEIVED`, bỏ search cache hoặc chưa đánh giá backup. Cần hiển thị **scope, semantics của ack, freshness và số phần chưa xác minh**.

## 34. Xử lý sự cố: khi delete không propagation hoặc dữ liệu tái xuất hiện

Một sự cố có thể phát hiện qua:

- API trả contact cũ sau khi primary đã remove.
- CDC consumer không hiểu tombstone, warehouse còn record.
- Replica failover promote standby thiếu deletion commit.
- Snapshot cũ được restore trực tiếp vào production.
- Export tiếp tục tạo lại raw rows mỗi đêm.
- Một operator xóa nhầm replica DR.
- Deletion ledger sai tenant/key và xóa nhầm data bên khác.
- Scanner không đủ quyền nên báo clean dù replica chưa đọc được.

### Incident response theo hai nhánh

| Sự cố | Containment | Điều tra/root cause |
| --- | --- | --- |
| **Stale read có PII** | Chặn route/field, đưa read tới nguồn cập nhật, invalidate cache. | Replay lag, pool routing, TTL và ack semantics. |
| **Warehouse resurrect** | Chặn consumer/export, áp authoritative delete fence. | Out-of-order event, backfill, tombstone expiry. |
| **Wrong-tenant delete** | Tạm dừng automation, bảo toàn audit tối thiểu, đánh giá impact. | Identity mapping, tenant predicate, permission/version guard. |
| **DR replica bị xóa nhầm** | Kích hoạt availability/DR incident runbook. | Resource ID, approvals, topology, restore capability. |
| **Backup restore resurrect** | Không mở serving, isolate môi trường. | Recovery-point marker, ledger durability, reconciliation. |
| **Partner copy còn giữ** | Thu hồi shared grant, dùng contract/communication phù hợp. | Recipient evidence, deletion limits và follow-up. |
| **Crypto key bị hủy sai** | Cô lập thay đổi, khởi chạy key/DR recovery theo thẩm quyền. | Shared key scope, approval và recoverability. |

**Phân biệt incident về bảo mật dữ liệu với incident availability:** Xóa nhầm read replica có thể chủ yếu gây mất khả dụng; phục hồi từ replica cũ có thể gây **cả availability và privacy/data deletion regression**. Không cố “sửa” bằng cách restore dữ liệu thật sang staging không được phép.

## 35. Negative tests: kiểm tra xóa theo từng đường đi

Dùng dữ liệu **synthetic** và các principal/tenant giả có quyền rõ. Không cần lấy khách thật để chứng minh lỗ hổng.

| Test case | Kịch bản | Kết quả bắt buộc |
| --- | --- | --- |
| Primary delete, async replica lag | Read sau delete tới standby đang lag. | Không trả field cũ; read fence/route/restrict. |
| Synchronous quorum partial | Chỉ một phần replicas ack replay. | Không kết luận mọi downstream đã xóa. |
| Physical replica offline | Replica chưa replay, sau đó reconnect. | Catch-up/verify trước serving; không giả định clean. |
| Logical publisher ignores DELETE | Upserts đến nhưng delete không phát. | Reconciliation phát hiện và xử lý. |
| Missing replica identity | Consumer không tìm đúng row. | Fail/review, không ack applied. |
| Duplicate tombstone | Cùng delete event gửi nhiều lần. | Idempotent; không xóa nhầm version mới. |
| Old upsert after delete | v152 đến sau delete v153. | Không resurrect contact. |
| Cross-tenant tombstone | Event tenant A trỏ row B. | Deny, audit an toàn. |
| CDC key/schema changed | Consumer không nhận key version. | Quarantine/upgrade, không skip lặng lẽ. |
| Consumer ack before write | Offset commit nhưng DB sink chưa cập nhật. | Reconciliation phát hiện stale data. |
| DLQ raw payload | Message lỗi chứa phone synthetic marker. | Không đưa raw PII vào DLQ ngoài policy. |
| Tombstone expired too early | Replay snapshot cũ sau expiry. | Authoritative ledger ngăn resurrect. |
| Backfill from old snapshot | Job full reload ghi lại record đã xóa. | Filter/guard with deletion state. |
| Search snippet survives | Index doc xóa nhưng cached snippet còn. | Verify query/cache paths. |
| Redis refill from stale replica | Cache invalidated rồi ghi lại data cũ. | Read fence ngăn refill. |
| Warehouse raw landing | Final table sạch, staging còn field. | Trạng thái PARTIAL, cleanup scope. |
| Vector chunks | Source doc xóa, embeddings còn trong store. | Delete/limit derived entries, verify references. |
| Backup old record | D0 backup còn record đã xóa D1. | Không phục vụ trước restore reconcile. |
| Failover behind deletion | Standby promote thiếu last transaction. | Restrict reads and reconcile ledger. |
| Same tenant wrong record | Requester xóa record không sở hữu. | Deny/review; không lộ dữ liệu. |
| Hold active | Contact thuộc hold có phạm vi. | Không hard-delete trước review. |
| Mixed record types | Invoice và contact chung order. | Chỉ xóa field/copy đúng scope. |
| Stale approval | Deletion scope bị sửa sau duyệt. | Version mismatch chặn. |
| Lost outbox publish | DB commit nhưng event chưa publish. | Outbox retry, không mất event. |
| Two concurrent requests | Retry xóa trùng và record update. | Idempotency/optimistic version guard. |
| Decommission wrong region | Resource ID giống tên ở region khác. | Exact resource/region guard. |
| Decommission DR standby | Replica không có traffic nhưng là HA. | DR impact review chặn xóa. |
| Child replication dependency | Replica có cascading child. | Không bỏ tài sản phụ thuộc; safe teardown. |
| Automated final snapshot | Provider giữ snapshot khi xóa instance. | Report backup residual, không nói gone everywhere. |
| IAM privilege drift | Deletion worker có `DELETE_ALL_DB`. | Least privilege/JIT review. |
| KMS key shared | Hủy key làm mất invoice còn giữ. | Reject high-impact destruction. |
| Unknown external copy | Recipient đã tải file và không có telemetry. | UNKNOWN/OUT_OF_CONTROL, owner follow-up. |
| Scanner access denied | Scanner không đọc được replica. | UNVERIFIED, không ZERO_MATCH_CLEAN. |
| Audit payload leak | Ledger/log chứa raw synthetic PII. | Test fail; log metadata tối thiểu. |
| Retry status false success | API DELETE 200 nhưng target còn active. | Not VERIFIED until effective state checked. |

### Bất biến

```text
A. Deletion decisions are authoritative, scoped and versioned.
B. Primary commit does not imply every replica has applied deletion.
C. No stale replica may disclose restricted field after enforcement gate.
D. Out-of-order or duplicate events never resurrect older sensitive data.
E. Consumer acknowledgement is not equivalent to read-path verification.
F. Record deletion never implies deleting the whole replica resource.
G. Dropping a replica cannot be mistaken for removing all retained copies.
H. Backup/PITR requirements and holds govern historical copy disposition.
I. Restored systems reconcile post-snapshot deletions before serving.
J. Deletion metadata, events and evidence avoid unnecessary raw PII.
K. A pending/unknown target is not reported as verified clean.
L. Shared encryption keys are not destroyed to delete one record without review.
M. Every residual replica/copy has owner, purpose, retention and next action.
```

## 36. Khả năng kiểm thử và DR drills

**Unit tests** kiểm tra state machine, scope/tenant validation, version comparison và field allowlist.

**Integration tests** chạy primary + replica/consumer mô phỏng, có thể gây lag, duplicate/out-of-order messages, kết nối rớt và backfill. Dùng synthetic marker và kiểm tra điểm đọc, không chỉ event handler return.

**End-to-end tests** bao phủ API, read routing, warehouse, index, cache, export, logging và quyền IAM.

**Restore drills** khôi phục snapshot chứa dữ liệu giả đã xóa sau snapshot, xác minh barrier và reapply ledger trước serving.

**Chaos tests** có thể mô phỏng failover, mất một AZ/region, KMS/provider unavailable, consumer offline, replication slot backlog và CDC schema change. Không thực hiện thử nghiệm phá hủy trên production khi không có runbook, môi trường và quyền phù hợp.

### Ví dụ tiêu chí kiểm thử có thể kiểm chứng

- Source đã áp decision version 153.
- Tất cả online required replicas có applied marker tương ứng hoặc bị quarantine khỏi sensitive reads.
- API không thể trả contact marker khi caller có role summary và khi replica lag.
- Search/warehouse/cache không trả data cũ ở những query đã xác định trong scope.
- Recovery snapshot trước version 153 được restore vào sandbox, ledger được áp và test pass **trước** mở serving.
- Khi network partition, trạng thái workflow là `PARTIAL` và có owner/escalation chứ không tự `VERIFIED`.
- Một request xóa một customer không làm hỏng invoice của customer khác hoặc mất khả năng DR.

## 37. Case study: xóa thông tin giao nhận trong hệ thống bán hàng đa vùng

**Bối cảnh giả định:** Nền tảng thương mại điện tử nhiều tenant vận hành PostgreSQL primary vùng A, hai read replicas vùng A/B, CDC tới warehouse, search index phục vụ Support, Redis cache và các backup DR. Một reporting replica cũ từ snapshot production đang được cân nhắc loại bỏ.

Data catalog tách các hồ sơ: `ORDER_TRANSACTION`, `INVOICE_RECORD`, `SHIPPING_CONTACT` (phone/address), `SUPPORT_NOTE` và `EXPORT_ARTIFACT`. Contact giao nhận đã hết purpose theo quyết định được duyệt, trong khi invoice vẫn có nghĩa vụ riêng.

**Timeline ngày 30/11/2026 (giả định):**

- 08:00 UTC: decision xóa contact của `customer_demo_027` được duyệt, không có hold cho trường đó.
- 08:02 UTC: primary null đúng phone/address, commit source version 153 và ghi outbox.
- 08:03 UTC: read replica B đang mất kết nối, chưa replay; API cache miss đọc B và **refill contact cũ** vào Redis.
- 08:04 UTC: CDC consumer warehouse bỏ qua DELETE vì chỉ xử lý UPSERT.
- 08:05 UTC: search document bị xóa, nhưng preview cache còn snippet.
- 08:07 UTC: job backfill từ snapshot cũ **upsert lại row** ở warehouse.
- 08:10 UTC: ops dự tính delete replica B để tiết kiệm chi phí vì không thấy traffic.
- 08:20 UTC: DR owner xác nhận B là thành phần recovery topology cần giữ hoặc thay thế có kiểm soát.
- Ngày hôm sau: restore thử snapshot D0 chứa phone, hệ thống chưa áp deletion ledger D1.

### Nhiệm vụ

1. Phân biệt **xóa field qua mọi serving replica** với **decommission resource B**.
2. Xác định source-of-truth, verified tenant/record key, decision/field scope và version.
3. Lập data map primary → physical replicas, outbox/CDC → warehouse, cache/search và backup.
4. Xác định mọi đường còn có thể **trả contact cũ** sau source commit.
5. Đề xuất read fence/route và invalidation để ngăn Redis refill từ B.
6. Sửa consumer xử lý DELETE và UPSERT đến muộn; lưu tombstone/version.
7. Định nghĩa `ACK_APPLIED`, `QUERY_VERIFIED` và `PARTIAL` cho từng target.
8. Phân tích khi nào B có thể được xóa mà không giảm RPO/RTO/HA.
9. Xử lý raw landing, preview/snippet, export artifacts và data contract Analytics.
10. Thiết kế restore gate bảo đảm xóa D1 được áp trước serving snapshot D0.
11. Nêu dữ liệu invoice phải giữ và contact có thể xóa; không trộn retention.
12. Đặt ít nhất 10 negative tests và 5 KPI.
13. Xác định owner cho external/offline copies chưa thể xác minh.
14. Đề xuất cách chứng minh producer không tạo lại raw PII sau release tiếp theo.

### Hướng giải tham khảo

| Thành phần | Vấn đề | Biện pháp |
| --- | --- | --- |
| Primary | Contact đã remove, invoice vẫn còn. | Giữ decision/source version, outbox atomic và audit metadata. |
| Replica A | Có thể đã replay đủ. | Verify replay marker và đường đọc, không chỉ health check. |
| Replica B | Offline/lag, phục vụ contact cũ có rủi ro. | Quarantine khỏi sensitive reads, catch-up/verify trước routing. |
| Redis | API refill dữ liệu từ B sau invalidation. | Delete fence, cache version và re-invalidate sau catch-up. |
| Warehouse | DELETE bị bỏ qua, backfill từ snapshot cũ. | Versioned tombstone + authoritative ledger, cleanup raw copies. |
| Search/preview | Index đã xóa nhưng snippet cache còn. | Delete/expire derived artifacts, query verification. |
| DR/backup | Snapshot cũ vẫn chứa dữ liệu theo policy. | Restore isolation, reconcile decision sau snapshot trước serving. |
| Replica B decommission | B giữ vai trò DR, dù không có traffic. | Không delete trước dependency/DR review và phương án thay thế. |
| Audit/log | Có thể giữ raw phone trong DLQ/traces. | Metadata-only event, cleanup theo policy và hạn chế quyền. |
| Analytics | Chỉ cần tổng hợp, không cần phone/address. | Sửa producer projection/data contract, không tạo bản copy mới. |

**Điều kiện đạt:** Mọi serving path thuộc scope không trả contact ngoài purpose, kể cả khi replica lag, cache refill, backfill hoặc restore; invoice và năng lực DR vẫn được giữ đúng nghĩa vụ. Những phần không thể xác minh có owner và trạng thái thực, không ghi “mọi nơi đã xóa”.

## 38. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập A — xóa ở physical và logical replicas

Primary xóa một record và physical read replica đã bắt kịp WAL, nhưng logical subscriber còn row. Hãy nêu năm nguyên nhân và cách xác minh. **Gợi ý:** publication/connector không phát DELETE, key/replica identity, consumer bỏ event, lag, sai tenant mapping, backfill và offset được ack quá sớm.

### Bài tập B — retention theo record type

`orders` chứa invoice ref, shipping contact và support note. Contact đã hết purpose, invoice còn nghĩa vụ giữ, ticket đang hold. Hãy xác định disposition cho từng field/source/copy và lệnh nào **không** được thực hiện.

### Bài tập C — xóa replica ít traffic

Một read replica không có query 30 ngày. Bạn cần kiểm gì trước khi xóa instance? **Gợi ý:** DR/cold standby, failover topology, cascading children, routing, backup, keys, region, approval, rollback và khả năng phục hồi.

### Bài tập D — replay và idempotency

Consumer nhận UPSERT v17, DELETE v19, UPSERT v18 rồi DELETE v19 lần nữa. Final state nào hợp lệ? **Gợi ý:** v18 không resurrect, duplicate v19 idempotent; giữ deletion watermark đủ lâu qua replay/backfill.

### Bài tập E — consumer offline lâu

Consumer mất mạng 20 ngày, event retention chỉ 7 ngày, deletion xảy ra ngày 10. Có thể chờ broker phát đủ event không? **Gợi ý:** không; cần authoritative ledger/rebaseline, chặn serving cũ cho tới khi reconcile.

### Bài tập F — restore backup trước ngày xóa

DR restore từ snapshot trước deletion, source chính không còn. Viết trình tự lấy lại deletion ledger, apply restrictions, kiểm thử và mở serving, không bỏ qua nghĩa vụ phục hồi.

### Câu hỏi tự kiểm tra

1. Vì sao source commit không chứng minh async replica đã áp DELETE?
2. Có nên chạy DELETE trực tiếp trên physical standby để “sửa” lag không?
3. Khi nào logical subscriber có thể bỏ DELETE?
4. Tombstone khác soft delete ở điểm nào?
5. Vì sao phải có source version thay vì chỉ dựa thời gian event?
6. Quorum cho availability có bằng chứng xóa mọi copies không?
7. `ACK_RECEIVED` khác `QUERY_VERIFIED` thế nào?
8. Vì sao Redis có thể phục hồi data cũ sau khi invalidate?
9. Backfill từ old snapshot tạo resurrection bằng cách nào?
10. Xóa replica instance và xóa record khác nhau thế nào?
11. Vì sao cold standby không có traffic vẫn có purpose?
12. Backup/PITR khác serving replica ở retention và deletion ra sao?
13. Có nên hủy KEK dùng chung để xóa một khách không?
14. Restore D0 sau xóa D1 cần gate gì?
15. Vì sao deletion ledger cũng phải có ACL/retention?
16. Một bản file bên đối tác không còn kiểm soát được phải báo thế nào?
17. Read fence và source-of-truth có vai trò gì khi lag?
18. Data lineage giúp xóa OCR/search/warehouse chính xác ra sao?

**Đáp án nền tảng:** Xóa trên replica là việc **đồng bộ quyết định xóa/hạn chế đúng record/field**, kèm chống stale reads và replay. Xóa cả replica resource là **decommissioning được phê duyệt**, cần review topology/DR/backup. Cả hai đều cần bằng chứng theo từng target và báo trung thực phần không thể xác minh.

## 39. Anti-pattern: những kết luận sai khi Delete replica

**“Primary đã xóa nghĩa là mọi nơi đã xóa.”** Replicas có thể lag, offline hoặc không nhận delete; bản dẫn xuất và backup có vòng đời riêng.

**“Đã gửi tombstone thì đã xong.”** Consumer có thể chưa apply, bị lỗi hoặc cache vẫn trả bản cũ.

**“Broker ack nghĩa là record không thể đọc.”** Ack received/offset khác sink commit và read-path verification.

**“Timestamp event đủ để chống mọi replay.”** Clock skew/out-of-order cần version/ordering đáng tin.

**“Có thể chạy DELETE thủ công trên physical standby.”** Standby thường theo log primary; sửa ở source hoặc replication protocol.

**“Xóa replica instance là hoàn thành DSAR.”** Nhiều hệ khác vẫn có raw data, còn replica chứa dữ liệu nhiều người khác.

**“Read replica ít traffic nên có thể hủy.”** Có thể là DR standby hoặc upstream của child replicas.

**“Read-only replica không gây rò.”** SELECT rộng có thể dump dữ liệu.

**“Tombstone TTL 24 giờ là đủ.”** Replay, offline consumer, backups có horizon lớn hơn.

**“Warehouse chỉ lưu lịch sử nên miễn deletion.”** Purpose, retention và quyền vẫn phải review.

**“Xóa search document cũng xóa preview/embedding.”** Các bản dẫn xuất có thể tồn tại riêng.

**“Cache invalidate bảo đảm không còn stale data.”** Reader có thể refill từ lagging replica.

**“Xóa snapshot không ảnh hưởng backup chain.”** Có thể phá recovery dependencies hoặc nghĩa vụ giữ.

**“Hủy key chung để xóa một field.”** Có thể gây mất cả hồ sơ hợp lệ và key copies vẫn còn.

**“Ledger có thể restore lùi cùng database mà không ảnh hưởng.”** Decision xảy ra sau snapshot có thể mất.

**“Replica healthy nghĩa là replay đã qua delete marker.”** Health không chứng minh transaction cụ thể đã apply.

**“Không scan được replica thì coi clean.”** Phải báo unknown/unverified.

**“Log toàn bộ row trước xóa là audit tốt.”** Tạo thêm kho PII; chỉ giữ metadata/bằng chứng cần.

**“API delete trả 200 thì chuyển VERIFIED.”** Phải xác minh provider/read-path/downstream theo scope.

**“Dọn một lần là đủ dù ETL tiếp tục SELECT *.”** Producer có thể tái tạo dữ liệu mỗi ngày.

## 40. Checklist triển khai Delete replica

- [ ] Phân biệt **xóa record/field xuyên replica** và **decommission replica resource**.
- [ ] Có data inventory/lineage cho primary, physical/logical replicas, cache, index, warehouse, export, backups và clones.
- [ ] Source-of-truth, verified tenant/subject/record/field identity và source version đã xác minh.
- [ ] Decision xét record type, purpose, retention trigger, hold và nghĩa vụ; không xóa invoice vì contact hết hạn.
- [ ] Quyền request, approve, execute, verify và delete infrastructure tách phù hợp; admin JIT/SoD khi cần.
- [ ] Source mutation + outbox atomic hoặc có protocol khôi phục tương đương.
- [ ] Delete/tombstone schema có source version, stable key, scope và consumer authentication.
- [ ] Không ghi raw PII/secret/row vào ledger, outbox, DLQ, audit hoặc monitoring.
- [ ] Logical replication có hỗ trợ/kiểm thử DELETE, replica identity và row-key mapping.
- [ ] Physical replicas theo dõi replay marker/lag, không suy mọi standby đã catch-up ngay lúc commit.
- [ ] Có read fence/deny hoặc route để ngăn stale sensitive data trong thời gian lag.
- [ ] Cache không refill từ replica chưa đủ freshness.
- [ ] Consumer offline có recovery/reconciliation; tombstone không hết trước replay horizon khi không có ledger dự phòng.
- [ ] Upsert cũ/duplicate event không resurrect data và không xóa nhầm version mới.
- [ ] Ack tách RECEIVED, APPLIED, VERIFIED và UNOBSERVABLE.
- [ ] Target list từ trusted data map, không chỉ từ những connector hiện online.
- [ ] Search/OCR/preview/embeddings, cache, warehouse/raw landing, export và test clones có disposition phù hợp.
- [ ] CDC/DLQ/ETL không giữ payload ngoài purpose; backfill từ snapshot cũ áp deletion ledger.
- [ ] API kiểm quyền subject/tenant/record/field/action, không trả raw qua endpoint bypass.
- [ ] Non-prod dùng synthetic; production clone là ngoại lệ có owner, scope, expiry và cleanup.
- [ ] Backup/snapshot/PITR có recovery/retention/key dependencies được duyệt.
- [ ] Restore cách ly và áp post-snapshot deletion/restriction trước khi serving.
- [ ] Deletion ledger có durability/recovery riêng đủ để không rollback mất quyết định.
- [ ] Không hủy shared KEK/DEK cho một record mà chưa review blast radius và nghĩa vụ.
- [ ] Trước delete replica instance, review traffic, topology, children, DR/HA, cutover và backup.
- [ ] Control-plane delete có exact resource/region/version, owner approvals và least privilege.
- [ ] Sau decommission kiểm provider inventory, endpoints, replication slots, backup/snapshot copies.
- [ ] Không báo “đã xóa mọi nơi” nếu còn external/immutable copies chưa thể xác minh.
- [ ] Audit tối thiểu ghi decision, target, source version, status, owner, time và verification method.
- [ ] KPI phân biệt source commit, applied acknowledgement, read verification và residual coverage.
- [ ] Negative tests cho lag, failover, replay, duplicate, wrong tenant, hold, backfill và stale approval.
- [ ] Restore drills xác nhận deletion không resurrect; security context không nới rộng sau failover.
- [ ] Reconciliation định kỳ và khi có sự kiện, có escalation cho PARTIAL/UNKNOWN.
- [ ] Closure criteria có scope, backup limits, retained copies, owner, residual risks và follow-up.
- [ ] Sửa root cause ở collection/CDC/ETL/exports, không chỉ dọn một bản sao.
- [ ] Báo cáo kết quả kỹ thuật không tự suy đã hoàn thành QA chuyên môn hoặc phê duyệt pháp lý.

## 41. Tổng kết

**Delete replica** là bài toán **giữ đúng quyết định xử lý dữ liệu xuyên qua những bản sao và đường đọc**, không đơn giản là chạy một câu `DELETE` hoặc xóa instance trên cloud. Khi primary đã loại dữ liệu, các read replicas vẫn có thể lag; logical consumers có thể bỏ tombstone; cache, search, analytics, exports và backups có thể giữ dữ liệu cũ hoặc tái tạo từ event/backfill/snapshot lịch sử. Cần **tách ngăn stale serving khỏi tiến độ cleanup bất đồng bộ**.

Thiết kế đáng tin kết hợp **classification, purpose, retention, hold, source-of-truth, data lineage, transactional outbox, versioned deletion events, read fences, acknowledgement, reconciliation, controlled resource decommissioning, backup lifecycle và restore gates**. Mỗi replica/derived copy có owner, quyền, phương pháp verify và trạng thái riêng; một consumer offline hoặc bản copy bên ngoài không thể tự biến thành `VERIFIED`.

**Tiêu chí cuối không phải “mọi lệnh xóa đều trả thành công”**, mà là **đúng dữ liệu được xử lý theo quyết định có thẩm quyền; các đường đọc không còn phục vụ giá trị ngoài mục đích; dữ liệu cần giữ và khả năng DR vẫn được bảo vệ; các bản sao không cần được loại bỏ có kiểm chứng; và phần chưa thể xác minh được ghi trung thực cùng người chịu trách nhiệm xử lý tiếp theo**.







