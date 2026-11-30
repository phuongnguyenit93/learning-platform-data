# Xóa bản sao, cache và index

Một học viên yêu cầu xóa dữ liệu cá nhân thuộc phạm vi được phép. API xóa hàng trong bảng `learner_profiles`, trả `204 No Content`, giao diện không còn hiển thị người đó. Tuy nhiên, tìm kiếm theo tên vẫn trả kết quả từ Elasticsearch; Redis còn object cũ; CDN lưu ảnh đại diện; warehouse tiếp tục chứa lịch sử học tập; một job nạp lại dữ liệu từ queue và khôi phục hồ sơ đã xóa; bản sao lưu được restore vào tuần sau khiến tài khoản xuất hiện lại. **Xóa thành công trong một database không đồng nghĩa xóa thành công trong hệ sinh thái dữ liệu.**

**“Xóa bản sao, cache và index”** là việc xác định, ngăn tiếp tục sử dụng và xử lý dữ liệu ở **mọi bản sao/phái sinh thuộc phạm vi cần xóa**, rồi đối soát kết quả với bằng chứng thực tế. Phạm vi có thể gồm bảng chính, materialized view, search index, Redis, CDN, object versions, thiết bị, pipeline phân tích, feature/vector store, queue, processor, subprocessor, bản snapshot và bản sao phục hồi. Độ phức tạp nằm ở chỗ **cùng một dữ liệu có nhiều cách tồn tại, nhiều thời điểm cập nhật và nhiều bên quản trị**.

Bài học thuộc chương **Xóa và hủy dữ liệu** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Cách triển khai phải gắn với mục đích xử lý và điều kiện pháp lý, giảm dữ liệu, Privacy by Design, minh bạch với chủ thể, quyền truy cập/sửa/xóa/hạn chế, thỏa thuận chia sẻ, retention, đánh giá tác động và bảo vệ trong toàn bộ vòng đời. **Không dùng việc xử lý xóa một mục đích làm lý do xóa mù hồ sơ còn nghĩa vụ giữ hợp lệ, nhưng cũng không dùng ngoại lệ giữ một phần để tiếp tục phục vụ bản sao rộng hơn cần thiết.**

> **Quy tắc cốt lõi:** Xác định **scope hợp lệ → ngừng sử dụng ngoài phạm vi → tìm mọi bản sao → ra lệnh theo từng đích → chống tái xuất hiện → kiểm tra thực tế → quản lý phần còn lại → phản hồi trung thực**. Trạng thái `delete_queued`, `HTTP 200` hay `cache_key_expired` **không phải** trạng thái `all_required_destinations_verified`.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt xóa **logic**, xóa **vật lý**, ẩn ở giao diện, vô hiệu hóa quyền truy cập, xóa cache, gỡ chỉ mục, hủy khóa, làm sạch môi trường lưu trữ và hết hạn backup.
2. Giải thích tại sao cache, index, materialized view, event log, bản sao đọc, object version, file tạm và vector embedding có thể chứa dữ liệu cá nhân dù nguồn đã xóa.
3. Dựng bản đồ bản sao **source → projection → cache/index → downstream → backup**, phân định owner và điều kiện xử lý.
4. Đánh giá yêu cầu xóa dựa trên **mục đích, chủ thể, căn cứ, retention, quyền của người thứ ba, ngoại lệ giữ và vai trò của các bên**, không dùng quyền DB để thay kết luận pháp lý.
5. Thiết kế **deletion graph** và một workflow có trạng thái từng đích, idempotency, retry, owner, thời hạn, version và bằng chứng.
6. Áp dụng cache invalidation, cache-key scoping, TTL, read-path guard, version fencing và tombstone để chặn đọc/tái tạo dữ liệu cũ.
7. Kiểm soát search indexes, suggest/autocomplete, snippets, materialized views, BI extracts và vector stores một cách đúng phạm vi.
8. Phân biệt xóa hàng ở DB với dữ liệu còn ở MVCC, WAL, replica, CDC, snapshots và backup; chọn cơ chế xử lý thích hợp theo kiến trúc thực.
9. Ngăn phục hồi sai qua delayed events, stream replay, DLQ, ETL reprocessing, restore hoặc consumer chưa cập nhật.
10. Kiểm thử kết quả xóa **trên read path và các bản sao thực**, không chỉ mock API; biết diễn đạt `partial`/`pending backup expiry` khi chưa thể xác minh hoàn toàn.

## 2. Các dạng “xóa” thường bị nhầm

| Hành động | Kết quả thường thấy | Điều chưa chứng minh |
| --- | --- | --- |
| **Ẩn trên UI** | Người dùng không nhìn thấy record | API, index, DB, file vẫn có thể trả |
| **Soft delete** | `deleted_at` hoặc `is_deleted` được đặt | Bytes còn trong DB, cache và replica |
| **Hard delete row** | Query không còn trả row ở bảng thường | WAL, MVCC, backup, stream, index ngoài |
| **Cache invalidation** | Key bị xóa/đổi epoch | Browser/CDN/consumer khác và stale writer |
| **Index removal** | Search không còn document trong index được kiểm | Index alias khác, snapshot, autocomplete, BI |
| **Object deletion** | Tệp object không còn ở key hiện hành | Version cũ, replication, CDN, bản đã tải |
| **Crypto erasure** | Khóa cần giải mã bị hủy trong mô hình phù hợp | Bản plaintext, key backup/escrow và nghĩa vụ pháp lý |
| **Retention expiry** | Dữ liệu đủ điều kiện để xử lý cuối vòng đời | Job đã chạy/đủ evidence hay chưa |
| **Erase request accepted** | Service nhận yêu cầu | Nhiệm vụ của processor/copy đã hoàn tất |
| **Verified deletion** | Những đích thuộc phạm vi cần xử lý đã có bằng chứng xác minh | Không tự chứng minh một byte không còn tồn tại ở mọi nơi chưa biết |

**Không dùng một từ `deleted` cho mọi trạng thái.** Một hồ sơ có thể `not_servable` ngay lập tức nhưng `physical_cleanup_pending` đối với một snapshot đang được bảo vệ; phải nêu đúng trạng thái và căn cứ.

## 3. Tại sao bản sao và chỉ mục là vấn đề quyền riêng tư?

Hệ thống hiện đại sao chép dữ liệu để giảm độ trễ và phục vụ chức năng:

- Redis cache dùng lại hồ sơ trên API.
- CDN phân phối ảnh đại diện và chứng nhận.
- Elasticsearch/OpenSearch phục vụ tìm kiếm học viên và bài học.
- Database read replica xử lý báo cáo.
- Materialized view tổng hợp tiến độ học.
- Warehouse nhận CDC/ETL để phân tích.
- Feature/vector index phục vụ tìm kiếm ngữ nghĩa và mô hình.
- Event bus gửi bản ghi đến hệ thống chứng chỉ, email, CRM.
- Object storage có version, backup và file export.
- Thiết bị người dùng, browser cache, ứng dụng offline và bản tải xuống.
- Processor/subprocessor tiếp nhận để thực hiện công việc theo thỏa thuận.

**Từng nơi có retention, quyền, giao thức xóa và khả năng đối soát riêng.** Khi người học không còn được đưa vào marketing nhưng kết quả học tập còn phải giữ hợp lệ, có thể cần **xóa bản sao marketing, ngừng phục vụ profile trong search công khai và hạn chế truy cập nguồn**, không nhất thiết hủy mọi chứng từ.

### 3.1. Đối tượng dữ liệu không chỉ là ID

Một bản sao có thể chứa **email, tên, ảnh, văn bản bài làm, IP, event, embedding, contact token, device ID, nội dung ticket, metadata hoặc kết quả dự đoán**. Tên trường khác hoặc dữ liệu được băm không tự khiến nó không còn là dữ liệu cá nhân. Cần xét khả năng liên kết và nhận dạng trong ngữ cảnh thực.

## 4. Phân biệt mục đích xóa và cách thức xóa

Một yêu cầu hoặc quyết định xóa có thể xuất phát từ:

1. Người dùng thực hiện quyền xóa theo điều kiện pháp luật.
2. Hết hạn lưu giữ cho một mục đích.
3. Hoàn thành/không còn điều kiện của mục đích xử lý.
4. Rút một đồng ý áp dụng cho hoạt động phụ thuộc vào đồng ý.
5. Phản đối/hạn chế hoạt động xử lý theo điều kiện và quyết định hợp lệ.
6. Hết hợp đồng hoặc chỉ dẫn hợp lệ đối với processor.
7. Chấm dứt hệ thống/feature, vendor hoặc thử nghiệm.
8. Loại bỏ dữ liệu thu thập nhầm/không đủ điều kiện.
9. Khắc phục incident hoặc lỗi gửi nhầm.
10. Một quyết định có thẩm quyền khác theo luật.

**Động cơ pháp lý và phạm vi** quyết định phải làm gì; **kỹ thuật lưu trữ** quyết định thực hiện ra sao. Một cache TTL không thể thay quyền của chủ thể. Ngược lại, một yêu cầu của chủ thể cũng cần kiểm tra chính xác dữ liệu của người khác và ngoại lệ nghĩa vụ lưu.

## 5. Khung pháp lý cần đối chiếu trước khi vận hành

### 5.1. Việt Nam

**Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15** và **Nghị định 356/2025/NĐ-CP**, cùng có hiệu lực từ **01/01/2026**, là văn bản quan trọng để đối chiếu với hoạt động xóa/hủy, khử nhận dạng, quyền chủ thể, thời hạn lưu, vai trò các bên và các biện pháp bảo vệ. **Điều 14 của Luật 91/2025/QH15** đề cập xóa, hủy, khử nhận dạng trong các trường hợp được quy định; việc xác định điều kiện, thời điểm, ngoại lệ và phạm vi phải đọc đầy đủ luật cũng như văn bản chuyên ngành áp dụng. **Điều 4** liên quan các quyền của chủ thể; các điều khoản về trách nhiệm bên kiểm soát/bên xử lý và cung cấp dữ liệu có thể ảnh hưởng việc điều phối sang bên nhận.

**Không suy ra rằng** mọi yêu cầu xóa đều phải xóa ngay mọi bản ghi bất kể nghĩa vụ lưu, hoặc một nhà cung cấp được giữ toàn bộ bản sao vì mình có backup. Các yêu cầu riêng về hồ sơ đào tạo, chứng chỉ, kế toán, lưu trữ, sự cố và nghĩa vụ khác cần được xác minh theo **loại dữ liệu và sự kiện**.

### 5.2. GDPR khi thuộc phạm vi áp dụng

- **Điều 5(1)(b)(c)(e)(f)**: mục đích, tối thiểu hóa, giới hạn lưu, toàn vẹn/bảo mật; **Điều 5(2)** về trách nhiệm giải trình.
- **Điều 17**: quyền xóa khi có điều kiện, nghĩa vụ liên quan dữ liệu đã công khai và các **ngoại lệ tại khoản 3** khi áp dụng; không phải quyền tuyệt đối cho mọi dữ liệu.
- **Điều 18**: quyền hạn chế xử lý trong các trường hợp tương ứng; không đồng nghĩa xóa vật lý.
- **Điều 19**: thông báo về chỉnh sửa, xóa hoặc hạn chế đến những bên nhận đã được cung cấp dữ liệu, trừ trường hợp bất khả thi hoặc nỗ lực không tương xứng theo quy định; chủ thể có thể yêu cầu thông tin về bên nhận.
- **Điều 25, 32**: Privacy by Design/Default và an toàn xử lý thích hợp với rủi ro.
- **Điều 28(3)(e), (g), (h)**: trách nhiệm hỗ trợ quyền, hoàn trả/xóa dữ liệu sau kết thúc dịch vụ xử lý và thông tin/audit của processor theo điều kiện.
- **Điều 30, 33–34**: hồ sơ xử lý và quản lý sự cố khi các điều kiện tương ứng phát sinh.

GDPR và pháp luật Việt Nam **không đồng nhất** về phạm vi, ngoại lệ hay thủ tục. Quyết định lưu hay xóa cần do chủ thể có thẩm quyền xác lập; **mã nguồn không tự xác định lawful basis**. Luật không nói “gọi Redis DEL là đáp ứng quyền xóa”.

### 5.3. Hướng dẫn kỹ thuật

**NIST SP 800-88 Rev. 2 (2025)** hướng dẫn chương trình làm sạch môi trường lưu trữ và phương pháp phù hợp; cần phân biệt biện pháp xử lý **logical records** với xử lý media, backup và mã hóa. OWASP nhấn mạnh authorization, logging và data minimization. Không chuẩn kỹ thuật nào tự đưa ra deadline xóa hợp pháp cho mọi tình huống.

## 6. Bản đồ bản sao: bắt đầu từ luồng dữ liệu

```mermaid
flowchart TD
    A["Source of truth: learning/profile service"] --> R["Relational DB + read replicas"]
    A --> C["Redis / application cache"]
    A --> S["Search + autocomplete + suggestions"]
    A --> E["Events / CDC / retry / DLQ"]
    E --> W["Warehouse / BI / ETL extracts"]
    E --> V["Vendor CRM / email / certificates"]
    E --> F["Features / embeddings / vector index"]
    A --> O["Object files / versions / exports"]
    O --> CDN["CDN / browser / download caches"]
    R --> B["Backup / WAL / snapshots"]
    W --> B2["Analytics snapshots / lakehouse versions"]
    V --> P["Subprocessors / vendor backups"]
    C --> G["Data deletion graph / evidence"]
    S --> G
    R --> G
    E --> G
    W --> G
    V --> G
    F --> G
    O --> G
    CDN --> G
    B --> G
    B2 --> G
    P --> G
```

### 6.1. Những metadata tối thiểu cho từng nút

| Trường | Mục đích |
| --- | --- |
| `destinationId` | Định danh nguồn/bản sao theo inventory |
| `owner` | Ai chịu trách nhiệm thực thi và trả kết quả |
| `storeType` | DB, cache, index, object, event, vendor, backup |
| `tenantScope` | Phân vùng tenant và quy tắc kiểm tra |
| `subjectLinkage` | Cách truy ra bản sao của đúng chủ thể, kể cả ID phụ |
| `purposeId` | Mục đích nào được phép dùng |
| `dataClasses` | Dữ liệu nhạy cảm/nhóm chủ thể nào hiện diện |
| `upstream/downstream` | Nguồn nào có thể tái tạo bản sao |
| `deleteCapability` | Hard delete, tombstone, TTL, purge, reindex, vendor command |
| `consistencyModel` | Eventual, read-after-write, asynchronous reconciliation |
| `backup/restorePath` | Bản nào lưu riêng, cách áp dụng lại quyết định |
| `evidenceCapability` | Query probe, acknowledgement, manifest, attestation |
| `policy/contractRef` | Điều kiện và hạn xóa, ngoại lệ, role |
| `lastReviewAt` | Lần cuối kiểm kê đúng thực tế |

**Không ghi toàn bộ PII vào data map**. Metadata có thể chứa ID có liên kết, cần bảo vệ như tài sản dữ liệu thực.

## 7. Xác định phạm vi theo chủ thể, tenant, mục đích và tài nguyên

Một lệnh “xóa dữ liệu của user 123” chưa đủ khi:

- Người đó có tài khoản ở **hai trường/tenant**;
- Một email được dùng cho **nhiều tài khoản hoặc nhiều người**;
- Bài làm nhóm có nội dung của người khác;
- Một chứng chỉ còn nghĩa vụ lưu hợp lệ;
- Dữ liệu tiếp thị cần dừng nhưng hồ sơ thanh toán vẫn cần giữ;
- AI feature có derived ID khác ID nguồn;
- Vendor lưu bản sao theo email hash thay cho user ID;
- Search index có document theo `enrollment_id`;
- Object storage tổ chức theo `course_id`/attachment, không theo người;
- Một bản sao chỉ tồn tại trong tập snapshot hoặc log.

### 7.1. Một scope nên có gì?

- **Case/reference** của quyết định được xác minh.
- **Chủ thể** hoặc nhóm chủ thể được phép xử lý; xử lý mapping ở hệ thống tin cậy.
- **Tenant/org**, loại tài nguyên và danh sách ID có bảo vệ.
- **Purpose/data class** cần dừng/xóa/hạn chế.
- **Vai trò bên giữ** và đích thuộc phạm vi.
- **Các phần giữ lại hợp lệ** có reason và thời hạn riêng.
- **Thời điểm hiệu lực** và policy version.
- **Hành động được ủy quyền:** ngừng serving, remove cache, delete index, erase source, backup restriction.
- **Yêu cầu chứng cứ, người duyệt, owner và mốc xử lý** theo luật/hợp đồng áp dụng.

### 7.2. “Không thể tìm thấy” chưa đủ

Nếu search theo `user_id` không còn kết quả nhưng hệ thống khác có `contact_email`, `phone_hash`, `certificate_id` hoặc `attachment_ref`, cần **identity/lineage mapping** hợp pháp và được giới hạn để tìm đúng scope. Không thu thêm dữ liệu từ nguồn mới chỉ để “thử xem”, nếu không có điều kiện cần thiết.

## 8. Quyết định xóa phải đến từ nguồn có thẩm quyền

Một kỹ sư có quyền `DELETE` không có quyền tự xác định luật hoặc lệnh xóa mọi hồ sơ. Hệ thống cần tách:

1. **Request intake:** tiếp nhận yêu cầu hoặc sự kiện retention.
2. **Identity & authority:** xác minh chủ thể/người đại diện/case/tenant.
3. **Legal/purpose evaluation:** quyết định đúng quyền, căn cứ, ngoại lệ và dữ liệu liên quan.
4. **Authorized plan:** phê duyệt scope/đích/hành động và độ nhạy.
5. **Execution:** worker chạy trong quyền tối thiểu, có chống replay.
6. **Verification:** từng đích xác nhận và thử khả năng phục vụ dữ liệu.
7. **Response:** mô tả đúng phần đã xử lý và phần giữ theo điều kiện.

### 8.1. Hai hành động có thể xảy ra đồng thời

Một hồ sơ có thể cần **ngừng phục vụ ngay cho marketing** và **giữ một bản hóa đơn được hạn chế** theo quy định thật. Việc áp một `deleted_at` lên toàn bộ user mà không tách mục đích có thể xóa nhầm hoặc khiến một consumer vẫn đọc từ archive. Nên có **policy theo từng purpose và bản sao**.

## 9. Thứ tự thực thi: ngừng khả năng dùng trước khi dọn bản vật lý

Trong hệ phân tán, việc xóa mọi bản sao ngay tức thì có thể không khả thi. Thiết kế nên giảm nguy cơ dữ liệu tiếp tục bị sử dụng từ lúc quyết định có hiệu lực:

```mermaid
sequenceDiagram
    participant P as Privacy/Policy
    participant S as Source of Truth
    participant G as Read/Export Gate
    participant O as Deletion Orchestrator
    participant C as Cache & Search
    participant D as Downstream
    P->>S: Record scoped decision + policy version
    S->>G: Deny/restrict affected purpose
    S->>O: Transactional outbox: deletion event
    O->>C: Invalidate keys + remove projections
    O->>D: Purpose-scoped erase/restrict commands
    C-->>O: Outcome, version, probe status
    D-->>O: Outcome, remaining obligations
    O->>P: Reconciled or PARTIAL report
```

**Điểm quan trọng:** read/export gate cần kiểm tra trạng thái hiện hành; nếu chỉ chờ event “xóa cache” bất đồng bộ, có cửa sổ hệ thống vẫn phục vụ bản cũ. **Biện pháp không phục vụ/không dùng** và **dọn bytes** là hai lớp riêng và cả hai cần có bằng chứng tùy yêu cầu.

## 10. Xóa logic và xóa vật lý trong database quan hệ

### 10.1. Soft delete

```sql
-- Minh họa: đặt trạng thái hạn chế cho một bản ghi đúng tenant và scope.
UPDATE learner_profiles
SET deleted_at = CURRENT_TIMESTAMP,
    deletion_decision_ref = :trusted_decision_ref,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND learner_ref = :authorized_learner_ref
  AND deleted_at IS NULL
RETURNING learner_ref, version;
```

**Lợi ích:** read paths có thể chặn ngay, job khác thấy version. **Giới hạn:** row và dữ liệu nhạy cảm còn trong DB; mọi query/report/ORM phải kiểm tra trạng thái; cache/index đã sinh không tự xóa; áp dụng chính sách cho dữ liệu vẫn phải lưu hợp lệ thì không được hiểu là đã xóa vật lý.

### 10.2. Hard delete

```sql
-- Chỉ chạy sau kiểm tra quyền, các mục đích/ngoại lệ còn hiệu lực
-- và nhận diện đúng danh sách tài nguyên được phép xử lý.
DELETE FROM learner_session_tokens
WHERE tenant_id = :authorized_tenant_id
  AND learner_ref = :authorized_learner_ref
  AND session_kind = :approved_kind
RETURNING token_ref;
```

**Lợi ích:** bảng nguồn không còn row thuộc scope sau commit. **Giới hạn:** MVCC, WAL, read replicas, CDC/event, backups và các hệ khác có vòng đời riêng. `DELETE RETURNING` không chứng minh việc xóa ở những đích đó.

### 10.3. Tác động tới tính toàn vẹn quan hệ

Một `ON DELETE CASCADE` có thể xóa bài làm nhóm, invoice hoặc record của người khác; một `RESTRICT` có thể từ chối vì foreign key và tạo trạng thái partial. Không dùng tùy tiện cascade để “xóa triệt để”. Phải thiết kế **foreign-key graph** và phương án tách phần cần giữ/hạn chế.

## 11. MVCC, WAL và read replicas: row biến mất không nghĩa mọi bytes biến mất

Nhiều hệ quản trị dùng **Multi-Version Concurrency Control**: row bị xóa/ghi đè có thể còn phiên bản cũ trong vùng lưu cho tới khi vacuum/compaction. **Write-Ahead Log** ghi thay đổi để bảo đảm phục hồi/replication, có chính sách lưu riêng. Read replica và CDC consumer có độ trễ.

| Lớp | Rủi ro | Điều kiểm tra |
| --- | --- | --- |
| Query từ primary | Không còn row sau commit | Scoped SELECT và authorization |
| Query từ replica | Replica lag, read vẫn thấy row | Watermark/lag và read gate |
| MVCC dead tuples | Bytes có thể còn tới vacuum/compaction | Chính sách DB/media sanitization |
| WAL/archive logs | Thay đổi và dữ liệu có thể còn trong log | Retention/log shipping, access, expiry |
| CDC connector | Event cũ chứa full row | Payload minimization, topic TTL/consumer policy |
| Snapshot/backup | Phiên bản trước khi xóa | Backup lifecycle, restore rights |
| Database exports | Dump trước xóa trong object storage | Object retention và access |

### 11.1. Không dùng VACUUM như lời hứa duy nhất

Một thao tác dọn MVCC (chẳng hạn VACUUM ở hệ phù hợp) **không tự xử lý bản sao lưu, WAL archive, replica, snapshot đĩa hay hệ ngoài**. Phải phân biệt mục tiêu **không còn phục vụ logic** và **làm sạch vật lý/môi trường** theo threat model và nghĩa vụ áp dụng.

### 11.2. Replica lag và read-after-delete

Nếu giao diện vẫn đọc replica cũ sau khi primary xóa, học viên có thể thấy hồ sơ đã bị xử lý. Có thể áp **minimum version/watermark**, read từ nguồn có consistency phù hợp hoặc kiểm tra **tombstone ở service gate**. Đừng chỉ đặt timeout 500 ms rồi hy vọng replication đã kịp.

## 12. Caches: nhanh nhưng dễ gây tái xuất hiện dữ liệu

Cache thường không phải nguồn có thẩm quyền nhưng có khả năng phục vụ trực tiếp PII. Cần kiểm kê:

- In-memory object trong process/backend;
- Redis/Memcached hoặc cache phân tán;
- ORM second-level cache;
- API response cache/gateway;
- Session store;
- GraphQL/data-loader/request cache;
- CDN/edge cache;
- Trình duyệt và Service Worker cache;
- Offline/mobile local database;
- Cache ở SDK/vendor và notebook.

**TTL chỉ là giới hạn thời gian giữ thường gặp, không là bằng chứng xóa ngay khi đã có lệnh hoặc quyết định hợp lệ.** Một key bị xóa cũng có thể bị ghi lại bởi request đang chạy.

## 13. Cache invalidation: key, namespace, tenant và version

### 13.1. Thiết kế key dễ tìm và xóa

Phản mẫu:

```text
cache-key = sha256(JSON.stringify(full_request))
```

Key khó truy lại theo chủ thể/purpose, có thể làm mất khả năng dọn các bản sao của một người. Ngược lại, **nhét email/CCCD vào key** gây lộ PII trong log và metric.

Một mẫu tốt hơn trong hệ cụ thể:

```text
profile:{tenant_ref}:{scoped_user_ref}:v{projection_version}
learner-search:{tenant_ref}:{purpose_ref}:v{index_version}
consent:{tenant_ref}:{scoped_user_ref}:v{policy_version}
```

Các ID cần được quản lý và bảo vệ, key pattern phải phù hợp khả năng tìm/xóa; không đưa key riêng lên log công khai. **Không xây key toàn cục chỉ theo email** khi một người thuộc nhiều tenant. **Không dùng key prefix như authorization**: dù biết tên key vẫn phải qua kiểm tra quyền ở service.

### 13.2. Cache key registry hoặc reverse index

Với nhiều projection cache, có thể duy trì registry `resource_ref → cache_keys` có TTL/quyền phù hợp, hoặc xây key theo định dạng có thể tái tạo từ scope có thẩm quyền. Registry này cũng có thể là dữ liệu cá nhân (khi liên kết được) và cần retention, audit.

### 13.3. Nguyên tắc xóa cache

1. Đóng băng/giới hạn **khả năng phục vụ** theo quyết định quyền ở điểm đọc.
2. Tạo event xóa với version có thẩm quyền.
3. Invalidate đúng key/prefix, không `FLUSHALL` trên cache nhiều tenant.
4. Kiểm soát stale writers và read-through repopulation.
5. Đối soát cache get/point-of-use test và trạng thái queue.
6. Theo dõi TTL đối với những bản mà protocol chỉ hỗ trợ expiry, không tự ghi “purged”.
7. Khắc phục và retry idempotent khi node/region cache không reachable.

## 14. Cuộc đua *stale writer*: xóa rồi cache lại dữ liệu cũ

Tình huống:

1. Request R1 đọc hồ sơ phiên bản 10 từ DB.
2. Chủ thể có quyết định xóa/hạn chế; hệ thống đánh dấu phiên bản 11 và xóa Redis key.
3. R1 hoàn thành muộn, ghi phiên bản 10 vào Redis với TTL mới.
4. Request R2 đọc bản cũ và hiển thị dữ liệu.

**Chỉ gọi `DEL key` một lần không đủ.**

### 14.1. Version fencing và tombstone

- Nguồn lưu version/generation **tăng đơn điệu** cho tài nguyên hoặc scope.
- Quyết định hạn chế/xóa tạo tombstone ở hệ quản lý có thẩm quyền.
- Writer phải kiểm tra **version vẫn đang hợp lệ** trước khi cache put, hoặc dùng atomic compare-and-set/Lua script với fencing token thích hợp.
- Reader chỉ chấp nhận cache hit khi **purpose/rights gate** cho phép và version hợp lệ.
- Tombstone được giữ đủ để ngăn replay/republish theo quy tắc phù hợp, với quyền và retention tối thiểu.
- Không cho event cũ phiên bản 10 ghi đè trạng thái xóa phiên bản 11.

### 14.2. Những giới hạn của tombstone

Tombstone thường gồm reference có khả năng liên kết tới người, vì thế **cũng có thể là dữ liệu cá nhân**. Cần giữ tối thiểu những gì cần chống hồi sinh, có thời hạn/điều kiện và quyền riêng; không coi tombstone là ngoại lệ lưu vĩnh viễn. Nếu xóa tombstone trước khi mọi producer/backup/replay hết khả năng phát dữ liệu cũ, phải có **fencing khác tương đương**.

## 15. Read-through, write-through, write-behind và cache warming

| Mẫu | Tình huống dễ lỗi | Biện pháp |
| --- | --- | --- |
| Cache-aside/read-through | Cache miss đọc nguồn cũ/replica lag | Source/rights version gate trước serving |
| Write-through | DB ghi đúng nhưng cache update fail | Event/outbox/reconciliation |
| Write-behind | Cache giữ dữ liệu mới chưa ghi DB | Durable change controls và conflict handling |
| Refresh-ahead | Worker tự nạp bản đã xóa trở lại | Policy check trong refresh job |
| Cache warming | Batch nạp mọi user sau deploy | Scope and purpose allowlist |
| Negative caching | Lưu “not found” quá dài sau correction | TTL và invalidation phù hợp |
| Multi-region cache | Region khác chưa nhận invalidate | Per-region ack/probes |
| CDN edge cache | Edge giữ response lâu hơn origin | Purge/headers/tokenized access |

**Không giải quyết bằng cách “giảm TTL xuống 24 giờ” nếu quyền yêu cầu ngừng dùng hiện tại**. TTL phù hợp giúp giới hạn vòng đời, nhưng cần phục vụ dữ liệu qua guard đủ mạnh và dọn theo scope.

## 16. HTTP cache, CDN, browser và Service Worker

Một API đã xóa dữ liệu nhưng ảnh đại diện hoặc file chứng chỉ cũ vẫn có thể xuất hiện tại edge/browser.

### 16.1. HTTP response nhạy cảm

Với nội dung cá nhân nhạy cảm hoặc authenticated endpoints, cân nhắc chính sách cache tương ứng, ví dụ:

```http
Cache-Control: private, no-store
Vary: Authorization
```

**Lưu ý:** `no-store` chỉ là chỉ dẫn cho các cache tuân thủ, không thu hồi một bản đã tải xuống hoặc ảnh chụp màn hình. `Vary` không phải authorization. Chọn headers theo loại dữ liệu/cơ sở hạ tầng và kiểm thử behavior thực, không ghép một mẫu header cho mọi CDN.

### 16.2. CDN purge

- Xác định key/path/content fingerprint liên quan và **tất cả edge/region**.
- Xác thực quyền gọi purge; không cho client xóa cache của tenant khác.
- Kiểm tra nguồn còn trả dữ liệu hay không, tránh edge fetch lại bản cũ.
- Xử lý query variants, image transformations, resizing và cache aliases.
- Signed URL hết hạn ≠ object, bản sao CDN hoặc bản đã tải bị xóa.
- Ghi lại purge request ID, ack và **thử retrieval thực**, không chỉ tin HTTP 202.

### 16.3. Browser và offline clients

Dữ liệu đã có trên thiết bị người dùng có thể nằm trong HTTP cache, IndexedDB, local storage, Service Worker cache, app offline DB hoặc file tải xuống. Khi client thuộc hệ thống quản trị, có thể phát thông báo logout/wipe/offline sync theo thiết kế. **Không hứa có thể xóa mọi bản đã tải từ thiết bị không còn do tổ chức kiểm soát**. Cần thông báo minh bạch về phạm vi điều khiển và quy trình xử lý quyền ở bên nhận khi áp dụng.

## 17. Search indexes: không chỉ xóa một document ID

Search index có thể chứa tên, email, nội dung bài học, ghi chú hỗ trợ, token phân tích, trường stored, doc values, highlight/snippet, suggestion, synonym, autocomplete và dữ liệu trong index cũ.

### 17.1. Các bản nằm ngoài index chính

| Thành phần | Dữ liệu có thể còn | Cần kiểm |
| --- | --- | --- |
| Active index | Full document và trường được index | Delete by authorized ID + tenant |
| Alias/read alias | Có thể trỏ index cũ hoặc nhiều index | Kiểm các index dưới alias |
| Reindex job | Tạo bản mới từ snapshot cũ | Watermark/tombstone guard |
| Suggest/autocomplete | Tên/email đã tách thành prefix/ngram | Xóa/refresh suggestions |
| Query cache | Snippet/kết quả cũ theo query | Invalidate/version |
| Stored fields/doc values | Field vẫn phục vụ highlight/aggregation | Mapping và deletion semantics |
| Snapshot/backup | Index segment cũ | Retention và restore |
| Federated search | Kết quả ở vendor/tenant khác | Downstream propagation |
| Search analytics | Truy vấn/đề xuất chứa PII | Log-specific retention |

### 17.2. Delete-by-query không tự là xác minh cuối

Một lệnh xóa theo query có thể chạy bất đồng bộ, fail một shard hoặc bỏ sót document có ID phụ. Cần kiểm tra kết quả task/shard, refresh/visibility semantics, alias, query retrieval và các bản dẫn xuất. **Không chạy delete-by-query thiếu tenant filter** trên index có nhiều tổ chức.

### 17.3. Reindex ngăn hồi sinh

Nếu có scheduled reindex dựa trên dữ liệu cũ, nó cần đọc **nguồn sau khi áp rights/retention** hoặc lọc bằng tombstone/version. Nếu reindex từ snapshot raw không được kiểm soát, document đã xóa có thể quay lại dù active index đã purge.

## 18. Autocomplete, recommenders và dữ liệu suy luận

Tên học viên có thể bị xóa khỏi index chính nhưng còn trong:

- Completion suggester;
- Cached popular searches;
- Embedding cho semantic search;
- Personalized recommendation store;
- Recently viewed lists;
- Similarity graph hoặc co-occurrence table;
- Feature store và danh sách nhãn huấn luyện.

**Xóa tên hiển thị không loại rủi ro nhận diện** nếu embedding và graph vẫn liên kết với tài khoản hoặc bài làm. Phải xem provenance, data class và phương pháp xóa/rebuild của từng sản phẩm.

### 18.1. Vùng không thể xác nhận bằng query đơn giản

Một model đã huấn luyện bằng dữ liệu có thể không hỗ trợ xóa ảnh hưởng của một ví dụ bằng thao tác delete document. Cần **đánh giá kỹ thuật và nghĩa vụ riêng**, có thể là xóa tập dữ liệu, loại khỏi retraining, cập nhật index, đánh giá rò rỉ hoặc quy trình model retirement/unlearning có giới hạn và bằng chứng. **Không tuyên bố “mô hình đã quên hoàn toàn” nếu không kiểm chứng được**.

## 19. Materialized view, BI và warehouse

Một OLTP record đã xóa nhưng có thể còn:

- Bảng raw event được load qua CDC;
- Materialized view / incremental refresh;
- Extract CSV/XLSX tại workstation;
- Cached dashboard;
- Aggregate có nhóm rất nhỏ;
- Historical snapshots/time travel;
- Columnar files của lakehouse và compaction;
- ETL staging, notebooks và machine-learning features;
- Mở kết nối với bên thứ ba nhận báo cáo.

### 19.1. Quy trình dữ liệu dẫn xuất

1. Đọc lineage từ source tới dataset và người dùng downstream.
2. Phân loại data class/purpose của bản copy và aggregate.
3. Ngừng các consumer không còn đủ điều kiện trước khi chỉ sửa dữ liệu.
4. Gửi quyết định xóa/hạn chế có version tới warehouse.
5. Xử lý dữ liệu raw, materialized và derived theo đúng scope.
6. Làm mới/rebuild views sau khi input được lọc, với watermark chống replay.
7. Kiểm tra BI cached query, exported files và bên nhận.
8. Đánh giá retention riêng cho snapshot/time travel/backup.
9. Kiểm tra sample queries và aggregations có nguy cơ suy luận.
10. Ghi bằng chứng theo từng dataset, không copy raw PII vào audit.

**Một báo cáo nhóm không chứa tên chưa chắc không thể nhận diện:** kết hợp kích thước nhóm, thuộc tính hiếm hoặc dữ liệu bên ngoài có thể tạo suy luận. Cần kiểm tra linkability trước khi đổi nhãn loại dữ liệu.

## 20. CDC, event bus, retry, DLQ và bản sao phát sinh lại

Change Data Capture (CDC) và event streaming thường chứa **dữ liệu của row trước/sau thay đổi**, có thể gồm email, IP hoặc ghi chú tự do. Xóa tại DB nguồn có thể phát event nhưng không bắt các consumer đã giữ payload cũ tự xóa.

### 20.1. Những điểm cần kiểm

| Thành phần | Tình huống | Kiểm soát |
| --- | --- | --- |
| CDC source | Delete bị chuyển thành event nhưng consumer bỏ qua | Contract cho delete/tombstone, kiểm ACK |
| CDC log retention | Payload cũ còn trong topic | Retention, ACL và trách nhiệm bản sao |
| Broker/topic | Nhiều consumer có quyền đọc rộng | Purpose/tenant/topic authorization |
| Retry queue | Event `ProfileUpdated` cũ chạy sau delete | Version fencing và quyền tại điểm thực thi |
| Dead-letter queue | Payload lỗi giữ vô hạn | TTL/cleanup và quyền hạn chế |
| Batch replay | Reprocess sự kiện từ đầu năm | Consult current tombstones/rights state |
| Event transform | Payload được bổ sung từ source cũ | Field allowlist và source-of-truth guard |
| Consumer snapshots | State store tự khôi phục key | Compact/rebuild có retention logic |
| Streaming window | Aggregate nhỏ còn làm lộ người | Linkability/minimization review |
| Outbox | Delete event không được publish sau commit | Transactional outbox và reconcile |

### 20.2. Phân biệt tombstone trong log-compacted topic

Một số broker dùng tombstone để đánh dấu **khóa đã bị xóa** cho log compaction. Một record tombstone có thể giúp consumer cập nhật state, nhưng **thời điểm compaction, retention và quyền replay của từng hệ phụ thuộc cấu hình thực**. Không suy rằng một tombstone lập tức xóa bytes khỏi mọi segment hay mọi consumer. Khi tombstone bị xóa do retention, consumer khởi động từ snapshot cũ có thể gặp vấn đề nếu không có **watermark/generation hoặc quyền hiện hành** chặn tái tạo.

### 20.3. Không đồng nhất “đã publish event” với “đã xóa”

Một event `LearnerDeletionRequested` có thể đã vào topic, nhưng consumer chưa chạy, lỗi auth hoặc bỏ sót tenant. Điều phối phải phân biệt:

- Event created/outbox committed;
- Message published;
- Consumer authenticated and command accepted;
- Deletion or restriction executed;
- Serving-path probe passed;
- Downstream reconciled/verified.

Một message ACK ở broker **không** là chứng nhận xóa của search cluster hay processor.

## 21. Identity map, khóa phụ và nguy cơ bỏ sót bản sao

Xóa theo `learner_id` dễ bỏ sót khi những bản sao dùng:

- `enrollment_id` và `course_id` trong hệ học;
- `submission_id` trong object file;
- `certificate_serial` trong bên cấp chứng chỉ;
- `contact_id` trong CRM;
- `email_hash` trong hệ gửi thư;
- `event_session_id` hoặc device ID ở analytics;
- `vector_id` trong embedding store;
- `index_document_id` khác PK của DB;
- Legacy ID đã đổi/merge qua migration;
- Alias email, tài khoản phụ hoặc ID từ SSO.

### 21.1. Mapping phải có quyền và độ chính xác

Một **subject-resource mapping** có thể giúp tìm bản sao, nhưng nó **cũng là dữ liệu liên kết cá nhân**. Chỉ lưu những khóa cần thiết, hạn chế quyền, có source/version và retention. Nếu mapping thiếu, không tự dùng **email khớp gần đúng** để xóa vì có thể xóa nhầm người. Với dữ liệu nhóm, xem ownership và các phần thuộc người khác; có thể cần selective redaction chứ không xóa file chung.

### 21.2. Không dùng hash như một phép tìm tuyệt đối

Băm email có thể có normalization khác nhau (chữ hoa/thường, Unicode, alias); hơn nữa, email băm không tự là dữ liệu ẩn danh. Cần contract chuẩn hóa, quyền tìm và đối soát; không phát tất cả email thô đến mọi vendor chỉ để dò bản sao.

## 22. Object storage, file đính kèm và object versioning

Xóa file trong bucket chưa chắc đã xóa mọi **version, replica, thumbnail, transform, temp object hoặc bản tải xuống**.

### 22.1. Điểm kiểm soát

| Đối tượng | Rủi ro | Hành động phù hợp |
| --- | --- | --- |
| Current object | File còn tải được qua đường khác | Remove/hide theo decision, probe authorization |
| Previous versions | Delete marker chỉ che version hiện tại | Inventory versions và lifecycle đúng điều kiện |
| Cross-region replica | Một region chưa xóa hoặc lag | Kiểm trạng thái replication và đích |
| Object lock/retention | Không thể xóa trước khi hết hold | Phân loại nghĩa vụ, trạng thái pending + owner |
| Thumbnail/preview | Ảnh/video dẫn xuất còn tồn tại | Map transformation keys và xóa |
| Attachment links | Ticket/DB xóa nhưng file orphan | Referential sweep và owner |
| Signed URL | Link còn hiệu lực hoặc đã được chia sẻ | Revoke capability nếu có thể, auth gate, TTL |
| Temporary export | ZIP/CSV tạo khi DSAR | Lifecycle theo job/recipient, cleanup |
| CDN | Edge còn bytes của object cũ | Purge và probe edge, chặn fetch lại |
| Local download | Người nhận có bản sao ngoài bucket | Policy, thỏa thuận, không hứa thu hồi tuyệt đối |

### 22.2. Versioned bucket cần xử lý đúng semantics

Trong một số object stores có versioning, thao tác xóa key có thể tạo **delete marker** trong khi phiên bản trước vẫn có thể phục hồi qua version ID hoặc quyền quản trị. Không thể kết luận “xóa mọi phiên bản” chỉ từ `GET /key → 404`. Dùng cơ chế version enumeration và expiry hoặc xóa version có thẩm quyền theo điều kiện. Nếu object bị lưu do legal/retention lock hợp lệ, ghi trạng thái đúng, không tìm cách phá lock để nâng KPI.

### 22.3. Đừng xóa nhầm file chung

Một file bài làm nhóm có thể được liên kết với hai học viên. Khi xử lý dữ liệu của một người, cần xem khả năng **redact thông tin cá nhân cụ thể**, chuyển trạng thái quyền hoặc điều kiện học vụ của người còn lại. Xóa vật lý toàn file có thể gây thiệt hại dữ liệu của người thứ ba. Khi không thể xử lý an toàn tự động, chuyển sang review có owner và hạn, không làm mù.

## 23. Backup, snapshot và data resurrection sau restore

**Backup** nhằm khả năng phục hồi, không phải nơi cung cấp dữ liệu cho các mục đích đã kết thúc. Bản snapshot cũ chứa state trước khi xóa và có thể làm hồi sinh các record nếu được restore trực tiếp vào production.

```mermaid
flowchart TD
    A["Snapshot T0 chứa hồ sơ cũ"] --> B["Restore vào môi trường cách ly"]
    C["Rights/retention decisions sau T0"] --> D["Current-state ledger có version"]
    B --> E["Replay hoặc áp current-state rights + tombstones"]
    D --> E
    E --> F["Validate tenant/purpose, deleted IDs, corrections"]
    F --> G{"Có dữ liệu bị hạn chế/xóa xuất hiện?"}
    G -->|"Có"| H["Stop serving, fix and reconcile"]
    G -->|"Không"| I["Open serving with verified policy"]
```

### 23.1. Không thể xóa chọn lọc ngay trong mọi bản backup

Một immutable backup có thể không cho xóa record riêng trước chu kỳ kết thúc. Điều đó phải được đánh giá theo **nghĩa vụ pháp lý thực, mục đích, độ rủi ro, retention và khả năng kỹ thuật**, với các biện pháp như:

- Bảo vệ/giới hạn truy cập và không phục vụ thường;
- Mã hóa và quản lý khóa;
- Vòng quay snapshot và hạn lưu có căn cứ;
- Quy tắc xóa/khóa không hợp lệ tại điểm restore;
- Cách phát lại rights, correction và tombstones trước khi mở truy cập;
- Bằng chứng snapshot hết hạn/xử lý theo kế hoạch;
- Owner/ngoại lệ và đánh giá lại khi kiến trúc thay đổi.

**Không dùng sự bất tiện kỹ thuật của backup để tuyên bố có quyền tiếp tục dùng dữ liệu**; cũng không chạy thao tác phá backup gây mất khả năng lưu chứng từ hợp lệ hoặc phục hồi an toàn khi chưa đánh giá điều kiện.

### 23.2. Backup dependency chain

Incremental snapshots và log shipping có thể tham chiếu bản full cũ. Khi dọn backup cần hiểu **phụ thuộc phục hồi** và key hierarchy; không xóa tùy tiện làm hỏng backup của tenant khác. Kiểm tra theo lịch life-cycle, khả năng giải mã và phương thức sanitization theo chuẩn thích hợp.

### 23.3. Restore drill phải kiểm thử quyền

Một diễn tập “database restored, application started” **không đạt** nếu các hồ sơ đã xóa xuất hiện trong index hoặc API. Đặt acceptance gate với synthetic tombstones, trạng thái rút consent, sửa điểm, hạn chế xử lý và kiểm tra sau rebuild cache/search.

## 24. Mã hóa và cryptographic erasure: có ích nhưng không phải phép màu

**Cryptographic erasure** có thể khiến dữ liệu mã hóa không còn đọc được nếu khóa cần thiết thực sự không thể truy cập trong một mô hình được thiết kế đúng. Cần xét:

1. Dữ liệu có mã hóa toàn bộ các bản sao liên quan không?
2. Data encryption key có được cô lập theo đúng tenant/dataset/batch không?
3. Có key backup, escrow, bản sao HSM, cached session key không?
4. Có plaintext ở log, export, RAM dump, index hoặc analytics không?
5. Có ai có thể giải mã bằng khóa khác hoặc phiên bản cũ không?
6. Hủy khóa có ảnh hưởng dữ liệu khác đang cần giữ không?
7. Mức bảo đảm sanitization có phù hợp threat model/chuẩn liên quan không?
8. Phương pháp, người phê duyệt, thời gian và bằng chứng có được lưu tối thiểu không?
9. Người có thẩm quyền có còn cần hoàn trả dữ liệu trước khi khóa hủy không?
10. Đã ngăn bản sao được tái tạo từ source/backup chưa?

**Xóa một khóa dùng chung trên nhiều tenant có thể làm mất dữ liệu ngoài phạm vi**. Ngược lại, hủy một khóa mà còn file plaintext không đủ để kết luận đã xử lý hết bản sao.

## 25. Bên xử lý, bên nhận độc lập và subprocessor

Khi dữ liệu đã chia sẻ, việc xóa tại nguồn không khiến mọi bên nhận xóa tự động. Phải phân vai đúng:

| Quan hệ | Điều cần phối hợp | Điều không được suy |
| --- | --- | --- |
| Controller → processor | Chỉ dẫn có thẩm quyền, hợp đồng, status, backup/subprocessor | Processor nhận command = đã hoàn tất |
| Processor → subprocessor | Flow-down, danh sách nơi nhận, chứng cứ thực hiện | Primary vendor xóa DB = mọi subprocessor xóa |
| Controller → controller độc lập | Căn cứ và quyền/nghĩa vụ riêng, thông báo khi áp dụng | Có thể ép mọi bản ghi bằng lệnh processor |
| Nội bộ nhiều bộ phận | Mục đích, quyền, BI/export và audit | Tên “internal” = được giữ cho mọi purpose |
| Dữ liệu tự chủ thể tải | File nằm trên thiết bị ngoài hệ thống | Có thể thu hồi mọi bản tải đã nhận |

### 25.1. Điều phối yêu cầu xóa với bên nhận

Trong trường hợp GDPR Điều 19 áp dụng, controller cần thực hiện nghĩa vụ thông báo về xóa/hạn chế đến bên nhận theo điều kiện và ngoại lệ được quy định. Ngoài ra, hoạt động processor theo Điều 28 có nghĩa vụ cụ thể về hỗ trợ, trả/xóa khi chấm dứt. **Không phải mọi liên hệ với một bên nhận đều là quyền bắt họ xóa theo chỉ dẫn như processor**.

Một hệ thống điều phối cần biết: **recipient registry, purpose, dữ liệu đã chuyển, case ID, thời điểm, scope, thỏa thuận, ai chịu trách nhiệm và trạng thái thực**. Không gửi danh sách toàn bộ chủ thể tới mọi nhà cung cấp khi chỉ một subset liên quan.

### 25.2. Chứng nhận xóa phải có scope

Một attestation tốt nêu **hệ thống/bản sao, data class, tenant hoặc phạm vi được duyệt, phương pháp, kết quả, thời điểm, ngoại lệ hợp lệ, lịch backup và người ký**. Email “all data deleted” thiếu phạm vi không chứng minh xóa ở CRM, email queue, subprocessor, object store và snapshot.

## 26. Deletion graph: từ resource tới những đích phải xử lý

Một **deletion graph** thể hiện quan hệ nguồn/bản sao và trách nhiệm kỹ thuật, không chỉ danh sách bảng trong ứng dụng.

```text
Verified decision: subject A / tenant X / marketing purpose
    |-- Source marketing profile (restricted/removed)
    |-- Redis profile projection (invalidated + probed)
    |-- Search people index (document + suggestions)
    |-- CDN avatar (if in scope)
    |-- Email vendor recipient list (command + verified response)
    |-- Analytics segment and BI extracts (purge/recompute)
    |-- Event consumer state (tombstone/fence)
    |-- Warehouse snapshot (lifecycle/rights guard)
    |-- Processor subprocessor (obligation + response)
    |-- Backup restore path (restriction + expiry + drill)
    \-- Any untracked destination -> investigate, not silently 'done'
```

### 26.1. Node có trạng thái và chính sách riêng

| Node state | Diễn giải |
| --- | --- |
| `not_applicable` | Đích không có dữ liệu liên quan, đã xác minh nguồn/scope |
| `scheduled` | Phải thực hiện theo quy trình, chưa được gửi |
| `accepted` | Đích xác nhận nhận command |
| `running` | Đang xử lý |
| `deleted_or_restricted` | Đích báo đã thực thi bước được ủy quyền |
| `verified` | Kiểm tra retrieval/bytes/status hoặc bằng chứng phù hợp đã pass |
| `partial` | Một phần bản sao đã xử lý, phần khác chưa |
| `retained_with_basis` | Có lý do giữ hợp lệ, giới hạn và review |
| `blocked` | Thiếu quyền/điều kiện/kết nối/bằng chứng |
| `unverified` | Chưa đủ căn cứ xác nhận kết quả |

**Aggregate case không nên chuyển sang VERIFIED** khi một node bắt buộc còn `accepted`, `partial` hoặc `unverified`. Những node được phép giữ lại cần trạng thái, căn cứ và thời hạn rõ, thay vì bị loại khỏi kết quả không có giải thích.

### 26.2. Case closure vs physical-removal closure

Một case có thể được đóng về mặt **phản hồi đã gửi** trong khi một bản backup được lưu hạn chế theo điều kiện hợp lệ đến kỳ hết hạn; cần biểu diễn **các nghĩa vụ còn lại được theo dõi**. Không nói “mọi bytes đã xóa” khi có exception. Cách đóng case phải tuân theo yêu cầu/điều kiện luật áp dụng, không dựa trên việc KPI đẹp.

## 27. Sự kiện xóa có version: ngăn ghi đè từ quá khứ

Một event nên có identity và version từ nguồn đáng tin:

```json
{
  "eventType": "PersonalDataDeletionDecision",
  "eventId": "evt-demo-001",
  "caseRef": "rights-or-retention-demo",
  "tenantRef": "school-A",
  "resourceRef": "learner-ref-0001",
  "purposeId": "marketing",
  "dataClasses": ["contact", "marketing_profile"],
  "decisionVersion": 18,
  "policyVersion": 5,
  "effectiveAt": "2026-11-30T00:00:00Z",
  "action": "deny_serving_and_delete_copies",
  "scopeDigestRef": "trusted-scope-digest-ref",
  "source": "trusted-privacy-decision-service"
}
```

**Ví dụ giả định, không chứa dữ liệu cá nhân thật.** Event chứa `source` bằng chuỗi chưa đủ xác thực; service phải dùng authentication/signature và authorization phù hợp. Các trường `decisionVersion`, `policyVersion` và `scopeDigestRef` phải được bind với **quyết định đáng tin**, không phải do caller tự đặt.

### 27.1. Fencing khi consumer nhận sai thứ tự

Một consumer nhận `ProfileUpdated v17` **sau** `DeletionDecision v18` phải **bỏ hoặc hạn chế v17**, không tạo lại document/cache. Nếu v17 đến trước, consumer ghi v17 nhưng sau đó phải xử lý v18. Trong cả hai thứ tự, serving gate của quyết định hiện hành cần chặn đọc dữ liệu đã không được phép dùng.

### 27.2. Phiên bản theo tài nguyên và mục đích

Nếu một học viên ngừng marketing nhưng vẫn học, không nên chặn mọi event học tập. Version/rights state cần đủ chiều **tenant + resource + purpose** hoặc một mô hình tương đương. Khi tài khoản bị merge/split, phải cập nhật identity mapping và version lineage.

### 27.3. Tombstone không là tất cả

Một consumer chỉ lưu `deleted=true` có thể chưa biết **hành động đối với bản sao cũ, ngoại lệ retention, request đã xác minh, nguồn và hạn**. Tombstone là một guard kỹ thuật, không thay policy/DSAR workflow hoặc chứng cứ xóa từ vendor.

## 28. Đảm bảo event không bị mất: transactional outbox và reconciliation

Nếu API xóa DB rồi gọi broker trực tiếp, ứng dụng có thể crash **sau commit DB nhưng trước publish**. Search và cache không nhận sự kiện.

### 28.1. Outbox pattern

```mermaid
sequenceDiagram
    participant P as Policy Decision
    participant DB as Primary Database
    participant O as Outbox Publisher
    participant Q as Event Broker
    participant C as Cache/Search Consumer
    participant R as Reconciliation
    P->>DB: Transaction: update serving state + outbox row
    DB-->>P: Commit
    O->>DB: Poll committed outbox
    O->>Q: Publish idempotent event
    Q-->>O: Broker ack
    O->>DB: Mark published
    Q->>C: Deliver event (may duplicate)
    C->>C: Check policy+version; invalidate/delete
    C-->>R: Node execution result
    R->>R: Verify serving and residual copies
```

Outbox giúp giảm cửa sổ **mất event giữa DB và broker**, nhưng không cung cấp “exactly once end-to-end deletion” chỉ bằng một cấu hình. Publisher có thể gửi lặp sau timeout, consumer có thể fail sau khi thực thi, search index có độ trễ. **Idempotency + reconciliation + serving guard** vẫn bắt buộc.

### 28.2. Backfill phát hiện sai lệch

Ngoài event, cần một reconciliation job so sánh **current decision state** với trạng thái source/cache/index/downstream và truy tìm công việc chưa có ACK. Không chỉ kiểm tra một event có được xuất bản; phải kiểm tra **trạng thái cuối hiện tại** và bản sao thực tế.

## 29. Hợp đồng YAML: scope và destination handlers

```yaml
deletionPolicyId: marketing-data-copies-v3
status: example_not_approved
owner:
  business: marketing_operations
  data: learner_data_owner
  privacyLegal: privacy_governance
  engineering: platform_data
  security: security_team
scope:
  controllerRef: learning-platform-demo
  tenantMode: tenant_isolated
  purposeId: marketing
  dataClasses: [contact, preference, segment, derived_profile]
  excludedPurposeIds: [course_delivery, mandatory_record_retention]
  subjectIdentityMappingRef: protected_subject_resource_registry
decision:
  sourceOfTruth: privacy_decision_service
  verifyAuthority: true
  bindPolicyVersion: true
  prohibitClientSuppliedApproval: true
  applyReadDenyBeforeAsyncCleanup: true
  restrictedOrRetainedSubsetsRequireSeparateRule: true
execution:
  idempotencyScope: tenant_resource_purpose_version
  requireMonotonicDecisionVersion: true
  recheckAtPointOfUse: true
  rejectStaleEvents: true
  allowPartial: true
  unknownDestinationMode: block_and_investigate
destinations:
  - id: source_marketing_profile
    type: relational_db
    action: scoped_delete_after_eligibility_review
    verification: source_query_and_version
  - id: learner_profile_cache
    type: redis
    action: invalidate_and_fence_stale_writes
    verification: cache_probe
  - id: people_search
    type: search_index
    action: remove_doc_suggestions_and_aliases
    verification: search_probe
  - id: campaign_dashboard
    type: analytics
    action: remove_or_recompute_derived_data
    verification: dataset_reconciliation
  - id: email_processor
    type: processor
    action: instruct_and_verify
    verification: scoped_vendor_attestation
  - id: recovery_backup
    type: backup
    action: enforce_retention_and_restore_rights
    verification: lifecycle_evidence_and_restore_drill
reporting:
  evidenceClass: minimal_metadata
  caseStates: [scheduled, running, partial, verified, blocked]
  requireEveryApplicableDestination: true
  requireScopedExceptionReasonAndReview: true
governance:
  approvalState: pending
  legalReviewRef: LEGAL-ASSESSMENT-REQUIRED
  nextPolicyReviewAt: "2027-01-01"
```

**Đây là policy minh họa**, không là một lệnh xóa production. `status: example_not_approved`, `legalReviewRef` và approval pending nhằm nhắc rằng kỹ thuật **không tự cấp quyền xóa**. Mỗi destination phải có handler thực, quyền, timeout/retry và cách chứng minh; rule không tự động áp dụng khi có trường mới chưa review.

## 30. SQL: ghi quyết định, tombstone và outbox theo transaction

Ví dụ sau là **minh họa ý tưởng** trong hệ hỗ trợ transaction; không tự dùng làm script vận hành vì migration, index, authorization, legal hold và concurrency phải được thiết kế cụ thể.

```sql
-- Dùng schema riêng cho metadata. ID ở đây có thể là dữ liệu cá nhân
-- khi liên kết được, nên cần quyền, retention và audit.
CREATE TABLE privacy.deletion_decisions (
    decision_ref       TEXT PRIMARY KEY,
    tenant_ref         TEXT NOT NULL,
    resource_ref       TEXT NOT NULL,
    purpose_id         TEXT NOT NULL,
    decision_version   BIGINT NOT NULL,
    action             TEXT NOT NULL,
    effective_at       TIMESTAMPTZ NOT NULL,
    policy_ref         TEXT NOT NULL,
    approved_scope_ref TEXT NOT NULL,
    status             TEXT NOT NULL,
    CHECK (decision_version > 0),
    CHECK (status IN ('approved', 'running', 'partial', 'verified'))
);

CREATE UNIQUE INDEX deletion_decision_scope_version
ON privacy.deletion_decisions (
    tenant_ref, resource_ref, purpose_id, decision_version
);

CREATE TABLE privacy.deletion_outbox (
    event_id           TEXT PRIMARY KEY,
    decision_ref       TEXT NOT NULL
        REFERENCES privacy.deletion_decisions(decision_ref),
    created_at         TIMESTAMPTZ NOT NULL,
    published_at       TIMESTAMPTZ,
    event_type         TEXT NOT NULL,
    payload_ref        TEXT NOT NULL
);

-- Sau bước policy approval hợp lệ và xác minh scope server-side:
-- Trong một transaction, ghi decision/tombstone phục vụ read gate
-- và outbox event. Sau commit, publisher chuyển tới broker.
BEGIN;
-- UPDATE privacy.serving_policy ... WHERE exact tenant, resource, purpose;
-- INSERT INTO privacy.deletion_decisions ...;
-- INSERT INTO privacy.deletion_outbox ...;
COMMIT;
```

### 30.1. Ghi nhận từng destination

```sql
CREATE TABLE privacy.deletion_destinations (
    decision_ref       TEXT NOT NULL
        REFERENCES privacy.deletion_decisions(decision_ref),
    destination_id     TEXT NOT NULL,
    applicable         BOOLEAN NOT NULL,
    state              TEXT NOT NULL,
    last_attempt_at    TIMESTAMPTZ,
    verified_at        TIMESTAMPTZ,
    evidence_ref       TEXT,
    retained_basis_ref TEXT,
    PRIMARY KEY (decision_ref, destination_id),
    CHECK (state IN (
        'scheduled', 'accepted', 'running', 'partial',
        'verified', 'retained_with_basis', 'blocked', 'unverified'
    ))
);
```

**Quyết định `verified` phải dựa trên điều kiện đóng việc cho toàn bộ destination được tính**, không chỉ đếm một row đã đổi state. `retained_with_basis` cần căn cứ/owner/review và có thể là nghĩa vụ còn phải theo dõi, không phải trạng thái “dữ liệu đã xóa”.

## 31. TypeScript: bộ kiểm tra kế hoạch xóa theo đích

Ví dụ chỉ minh họa cách **phân biệt trạng thái và xác minh phạm vi** trước khi đóng workflow; không tự điều khiển Redis, Elasticsearch hay cloud và không phải giải pháp pháp lý hoàn chỉnh.

```ts
type DestinationState =
  | "scheduled"
  | "accepted"
  | "running"
  | "partial"
  | "verified"
  | "retained_with_basis"
  | "blocked"
  | "unverified";

type DeletionPolicyDecision = {
  decisionRef: string;
  tenantRef: string;
  resourceRef: string;
  purposeId: string;
  version: number;
  approved: boolean; // Chỉ từ registry tin cậy phía server.
  scopeDigestRef: string; // Chỉ từ registry tin cậy phía server.
  requiredDestinationIds: readonly string[];
};

type DestinationEvidence = {
  destinationId: string;
  state: DestinationState;
  decisionRef: string;
  decisionVersion: number;
  scopeDigestRef: string;
  verifiedAtMs?: number;
  retainedBasisRef?: string;
  nextReviewAtMs?: number;
};

type ClosureResult =
  | { status: "blocked"; reasons: readonly string[] }
  | { status: "partial"; pending: readonly string[] }
  | { status: "verified"; decisionRef: string };

function evaluateDeletionClosure(
  decision: DeletionPolicyDecision,
  evidence: readonly DestinationEvidence[],
  nowMs: number,
): ClosureResult {
  if (
    !Number.isFinite(nowMs) ||
    !decision.approved ||
    !decision.decisionRef ||
    !decision.tenantRef ||
    !decision.resourceRef ||
    !decision.purposeId ||
    !decision.scopeDigestRef ||
    !Number.isSafeInteger(decision.version) ||
    decision.version <= 0
  ) {
    return {
      status: "blocked",
      reasons: ["untrusted_or_invalid_decision"],
    };
  }
  const required = new Set(decision.requiredDestinationIds);
  if (
    required.size === 0 ||
    required.size !== decision.requiredDestinationIds.length ||
    decision.requiredDestinationIds.some((id) => !id.trim())
  ) {
    return {
      status: "blocked",
      reasons: ["required_destinations_invalid"],
    };
  }

  const byDestination = new Map<string, DestinationEvidence>();
  for (const item of evidence) {
    if (!required.has(item.destinationId)) {
      return { status: "blocked", reasons: ["unrecognized_destination_evidence"] };
    }
    if (byDestination.has(item.destinationId)) {
      return { status: "blocked", reasons: ["duplicate_evidence"] };
    }
    byDestination.set(item.destinationId, item);
  }

  const pending: string[] = [];
  const blocked: string[] = [];
  for (const destinationId of required) {
    const result = byDestination.get(destinationId);
    if (!result) {
      pending.push(destinationId);
      continue;
    }
    const trustedMatch =
      result.decisionRef === decision.decisionRef &&
      result.decisionVersion === decision.version &&
      result.scopeDigestRef === decision.scopeDigestRef;
    if (!trustedMatch) {
      blocked.push(destinationId + ":evidence_scope_mismatch");
      continue;
    }

    if (result.state === "verified") {
      if (
        result.verifiedAtMs === undefined ||
        !Number.isFinite(result.verifiedAtMs) ||
        result.verifiedAtMs > nowMs ||
        result.verifiedAtMs < 0
      ) {
        blocked.push(destinationId + ":invalid_verification_time");
      }
      continue;
    }
    if (result.state === "retained_with_basis") {
      if (
        !result.retainedBasisRef ||
        result.nextReviewAtMs === undefined ||
        !Number.isFinite(result.nextReviewAtMs) ||
        result.nextReviewAtMs <= nowMs
      ) {
        blocked.push(destinationId + ":retention_exception_invalid");
      } else {
        // Chưa xóa; không được đổi thành fully verified.
        pending.push(destinationId + ":managed_retention_pending");
      }
      continue;
    }
    if (result.state === "blocked" || result.state === "unverified") {
      blocked.push(destinationId + ":" + result.state);
      continue;
    }
    pending.push(destinationId + ":" + result.state);
  }

  if (blocked.length > 0) {
    return { status: "blocked", reasons: blocked };
  }
  if (pending.length > 0) {
    return { status: "partial", pending };
  }
  return { status: "verified", decisionRef: decision.decisionRef };
}
```

### 31.1. Giới hạn của đoạn code

- `evidence` phải do **hệ thống xác minh đáng tin** thu thập, không nhận JSON tùy ý từ processor hoặc client rồi coi field `state=verified` là sự thật.
- `approved`, `requiredDestinationIds` và `scopeDigestRef` chỉ được lấy từ **chính sách đã phê duyệt**, không để caller tự thu hẹp danh sách đích.
- Không có logic xác minh lawful basis, identity, retention, legal hold, thuộc tính sensitive, quyền của người khác hoặc deadline.
- Không chứng minh dữ liệu xóa vật lý ở MVCC, WAL, snapshots hay người tải; cần bộ kiểm tra thực với từng công nghệ và pháp luật.
- Ngay cả `verifiedAtMs` hợp lệ vẫn chưa chứng minh đã probe; phải có **verification contract, evidence reference, quyền và chống giả mạo**.
- Đối với bản được phép giữ hợp lệ, ví dụ **không** ghi `fully verified deletion`; hệ thống thực có thể đóng phần phản hồi theo điều kiện với tồn dư đang quản trị, nhưng phải diễn đạt rõ.
- Không coi tập `requiredDestinationIds` cố định mãi; phải có inventory/reconciliation phát hiện node mới.
- Worker vẫn phải xét event mới, policy version và current rights state ở thời điểm thực thi.
- Không dùng mã này trực tiếp để sinh lệnh `DELETE` khi chưa có handler và approval thật.

## 32. Vitest: từ chối đóng việc khi bằng chứng chưa đủ

Đây là ví dụ unit test cho hàm mục 31 với fixture **không chứa dữ liệu cá nhân thật**. Test chỉ kiểm logic của trạng thái, **không thử xóa dữ liệu ở DB, cache hay index thật**.

```ts
import { describe, expect, it } from "vitest";

const decision: DeletionPolicyDecision = {
  decisionRef: "case-demo-001",
  tenantRef: "school-A",
  resourceRef: "learner-demo-001",
  purposeId: "marketing",
  version: 18,
  approved: true,
  scopeDigestRef: "approved-digest-demo",
  requiredDestinationIds: [
    "profile-source",
    "redis-profile",
    "people-search",
  ],
};

const nowMs = 1900000000000;

const verified = (destinationId: string): DestinationEvidence => ({
  destinationId,
  state: "verified",
  decisionRef: decision.decisionRef,
  decisionVersion: decision.version,
  scopeDigestRef: decision.scopeDigestRef,
  verifiedAtMs: nowMs - 1000,
});

const allVerified: DestinationEvidence[] = [
  verified("profile-source"),
  verified("redis-profile"),
  verified("people-search"),
];

describe("deletion closure requires every applicable copy", () => {
  it("accepts only complete scoped verified evidence", () => {
    expect(evaluateDeletionClosure(decision, allVerified, nowMs))
      .toEqual({ status: "verified", decisionRef: "case-demo-001" });
  });

  it("does not confuse a missing cache response with a successful erase", () => {
    const missingCache = allVerified.filter(
      (row) => row.destinationId !== "redis-profile",
    );
    expect(evaluateDeletionClosure(decision, missingCache, nowMs))
      .toMatchObject({ status: "partial" });
  });

  it("rejects a report from a stale decision version", () => {
    const stale = allVerified.map((row) => row.destinationId === "people-search"
      ? { ...row, decisionVersion: 17 }
      : row);
    expect(evaluateDeletionClosure(decision, stale, nowMs))
      .toMatchObject({ status: "blocked" });
  });

  it("rejects evidence for another scope", () => {
    const wrongScope = allVerified.map((row) =>
      row.destinationId === "redis-profile"
        ? { ...row, scopeDigestRef: "other-tenant-scope" }
        : row);
    expect(evaluateDeletionClosure(decision, wrongScope, nowMs))
      .toMatchObject({ status: "blocked" });
  });

  it("keeps a vendor acknowledgement pending, not verified", () => {
    const accepted = allVerified.map((row) =>
      row.destinationId === "people-search"
        ? { ...row, state: "accepted" as const, verifiedAtMs: undefined }
        : row);
    expect(evaluateDeletionClosure(decision, accepted, nowMs))
      .toMatchObject({ status: "partial" });
  });

  it("does not call a lawful retained backup fully deleted", () => {
    const withBackup = {
      ...decision,
      requiredDestinationIds: [...decision.requiredDestinationIds, "backup"],
    };
    const evidences: DestinationEvidence[] = [
      ...allVerified,
      {
        destinationId: "backup",
        state: "retained_with_basis",
        decisionRef: decision.decisionRef,
        decisionVersion: 18,
        scopeDigestRef: decision.scopeDigestRef,
        retainedBasisRef: "approved-specific-rule",
        nextReviewAtMs: nowMs + 100000,
      },
    ];
    expect(evaluateDeletionClosure(withBackup, evidences, nowMs))
      .toMatchObject({ status: "partial" });
  });

  it("rejects a retained copy with no review/ground", () => {
    const withBackup = {
      ...decision,
      requiredDestinationIds: [...decision.requiredDestinationIds, "backup"],
    };
    const evidences: DestinationEvidence[] = [
      ...allVerified,
      {
        destinationId: "backup",
        state: "retained_with_basis",
        decisionRef: decision.decisionRef,
        decisionVersion: 18,
        scopeDigestRef: decision.scopeDigestRef,
      },
    ];
    expect(evaluateDeletionClosure(withBackup, evidences, nowMs))
      .toMatchObject({ status: "blocked" });
  });

  it("rejects duplicate or unrecognized evidence", () => {
    expect(evaluateDeletionClosure(
      decision,
      [...allVerified, allVerified[0]],
      nowMs,
    )).toMatchObject({ status: "blocked" });

    expect(evaluateDeletionClosure(
      decision,
      [...allVerified, verified("unknown-new-index")],
      nowMs,
    )).toMatchObject({ status: "blocked" });
  });

  it("does not accept a future verification timestamp", () => {
    const future = allVerified.map((row) =>
      row.destinationId === "redis-profile"
        ? { ...row, verifiedAtMs: nowMs + 1 }
        : row);
    expect(evaluateDeletionClosure(decision, future, nowMs))
      .toMatchObject({ status: "blocked" });
  });

  it("rejects unapproved decisions or empty destination lists", () => {
    expect(evaluateDeletionClosure(
      { ...decision, approved: false },
      allVerified,
      nowMs,
    )).toMatchObject({ status: "blocked" });

    expect(evaluateDeletionClosure(
      { ...decision, requiredDestinationIds: [] },
      [],
      nowMs,
    )).toMatchObject({ status: "blocked" });
  });
});
```

**Kết quả kỳ vọng là mô tả giáo dục; không khẳng định đã chạy test.** Trong một dự án thật, test E2E phải kết nối **tài khoản giả, cache và index thử nghiệm có khả năng rollback**, mô phỏng replica lag, mạng lỗi, retry và restore. Không dùng hồ sơ học viên thật để chứng minh chức năng xóa khi chưa có phạm vi/điều kiện thích hợp.

## 33. Kiểm chứng xóa: kiểm tra được gì và không kiểm tra được gì?

Một trong những lỗi phổ biến là yêu cầu mọi đích trả `200 OK` rồi ghi “100% deleted”. **Bằng chứng cần gắn với khả năng kỹ thuật và giả định quan sát của từng hệ**.

| Đích | Kiểm tra phục vụ | Kiểm tra bản sao/tiến độ | Giới hạn kết luận |
| --- | --- | --- | --- |
| DB primary | Authorized read không còn trả dữ liệu ngoài phạm vi | Row/version/transaction state | Chưa phản ánh WAL, replica, backup |
| DB replica | Query theo tenant, check lag và watermark | Replica ACK/lag metrics | Snapshot còn có thể chứa row |
| Redis | GET/MGET key và projection read guard | Key inventory/TTL/version | Key khác/region khác có thể còn |
| ORM/in-process cache | API request ở instance khác | App restart/simulated stale writer | Không biết mọi process nếu thiếu inventory |
| CDN/edge | GET qua edge/region/query variants | Purge status và TTL | Client đã tải trước đó vẫn có bản |
| Browser/offline app | Login/outdated sync fixture | Wipe/invalidations theo thiết kế | Không điều khiển mọi thiết bị cá nhân |
| Search index | Search exact/prefix/fuzzy theo scope | Task/shard/alias/suggestion checks | Snapshots và những index cũ cần riêng |
| Warehouse/materialized | Query theo ID/tenant và derived membership | Compaction/snapshot/lineage state | Aggregate/linkability có đánh giá riêng |
| Vector store | Similarity/ID lookup và metadata filter | Index delete/rebuild watermark | Model artifact không tự “quên” |
| Object storage | GET hiện tại và version enumerations | Object lock/replication/lifecycle | File tải xuống không thu hồi mặc định |
| Event/queue | Replay thử bằng fixture, consumer guard | DLQ/topic TTL, offset, tombstone version | Raw log segment tồn tại tùy retention |
| Vendor | API/query kết quả, scoped attestation | Subprocessor/report + contract | Không thể khẳng định ngoài phạm vi bằng chứng |
| Backup | Lifecycle và restore drill có rights replay | Snapshot status, expiry và access controls | Không luôn xóa ngay bytes bên trong |

### 33.1. “Proof of absence” có giới hạn

Một query không tìm ra tên **không thể chứng minh** mọi bản sao đã biến mất: có thể index khác, field bị đổi, quyền query không đủ hoặc replica chưa tới. Nên dùng **nhiều bằng chứng độc lập theo dataflow**: command/ACK, trạng thái store, probe qua đường người dùng, inventory/versions, consumer watermark, attestation và backup controls.

### 33.2. Không biến chính việc kiểm thử thành rò rỉ

Dùng synthetic data và scoped identifiers. Không chụp ảnh màn hình hồ sơ thật để đính ticket; không ghi full JSON vào log “chứng minh đã xóa”. Những bằng chứng cần giữ nên là **case/decision ID, destination, version, outcome, method, time, actor, bounded count, evidenceRef**; phải có hạn lưu và quyền của riêng chúng.

### 33.3. Tiêu chuẩn “đủ” phụ thuộc hành động

- Đối với **ngừng phục vụ**, kiểm thử đường đọc và quyền là thiết yếu.
- Đối với **xóa cache**, cần cache key/projection invalidation và chống repopulation.
- Đối với **xóa index**, cần document, aliases, suggest, refresh và reindex guard.
- Đối với **xóa object**, cần versions, replica, capability và CDN.
- Đối với **processor**, cần kết quả theo hợp đồng và điều kiện pháp lý.
- Đối với **backup**, cần trạng thái/điều kiện retention, quyền và restore gates.
- Đối với **xóa/hủy phương tiện vật lý**, cần biện pháp sanitization và chứng cứ theo mô hình rủi ro.

**Không lập một mức đảm bảo chung “military-grade deletion” cho tất cả đích**. Chỉ tuyên bố điều kiểm chứng được bằng phương pháp cụ thể.

## 34. Khi xóa thất bại hoặc một phần: không im lặng và không retry mù

### 34.1. Những nguyên nhân thường gặp

1. Redis node/region không reachable.
2. Index delete task nhận nhưng shard fail.
3. DB foreign key ngăn xóa một bản ghi nhiều người.
4. Vendor token hết hạn hoặc endpoint đổi.
5. Bên nhận có exception giữ một phần theo nghĩa vụ.
6. Object storage có legal/retention lock.
7. S3-like bucket versioning khiến delete marker che version cũ.
8. CDC consumer chưa biết tombstone schema mới.
9. Message cũ retry làm repopulate cache/index.
10. Job dùng policy version cũ, dẫn đến scope conflict.
11. Reindex chạy từ snapshot trước khi xóa.
12. Backup restore chưa áp quyền hiện hành.
13. Lỗi ánh xạ ID khiến một document chưa được tìm.
14. Thay đổi dataflow tạo destination mới chưa có owner.
15. Service báo completed nhưng verification chưa được chạy.

### 34.2. Quy trình xử lý

- **Deny serving first:** giữ guard chặn các hoạt động không còn được phép, ngay cả khi physical cleanup chưa xong.
- **Mark exact state:** `partial`/`blocked`/`unverified` theo từng đích, không “done”.
- **Identify root cause:** thiếu scope, hạ tầng lỗi, legal exception hay stale event.
- **Retry safely:** idempotency, bounded backoff, recheck policy, no endpoint/tenant substitution.
- **Escalate:** chủ đích theo owner/SLA/hạn pháp lý thật, không tự mặc định một thời gian.
- **Reconcile:** test trên đường đọc và bản sao, xác minh hàng đợi/reindex.
- **Preserve minimal evidence:** không tạo bản sao chứa PII vào ticket.
- **Respond honestly:** phản hồi chủ thể theo điều kiện, tránh hứa đã xóa mọi bản sao nếu còn unknown.
- **Improve design:** bổ sung index/copy inventory, monitoring, contract hoặc guard tại nguồn.

### 34.3. Phân biệt cố tình giữ hợp lệ và lỗi xóa

Một bản sao bị chặn xóa vì legal hold có căn cứ không giống Redis command fail hoặc vendor im lặng. **Không biến legal hold thành “đích lỗi” để kỹ thuật phá khóa**, và không biến một lỗi hạ tầng thành “retained by policy” không có nguồn.

## 35. Monitoring và kiểm tra drift liên tục

Một hệ thống đã kiểm xóa hôm qua vẫn có thể bị lỗi hôm nay khi đội khác thêm một consumer, search alias, bảng BI hoặc trình chuyển ảnh mới.

### 35.1. Các sự kiện cần alert/review

- Tạo topic/consumer mới nhận event có PII.
- Đổi cache key prefix, TTL hoặc thêm cache region.
- Mở alias/index hoặc reindex từ nguồn lịch sử.
- Thêm bảng materialized/feature/vector embedding.
- Thay chính sách object versioning/retention hoặc replication.
- Tăng backup retention, chuyển region, thêm subprocessor.
- Đổi vendor/API hoặc cấp quyền export mới.
- Phát hiện dòng record đã bị xóa xuất hiện ở query/read path.
- Job xóa backlog vượt hạn thực tế/đang thiếu owner.
- Node ở trạng thái `accepted` lâu nhưng chưa verified.
- Sai lệch giữa source tombstone version và consumer watermark.
- Thay schema sự kiện làm consumer bỏ qua delete event.
- Log chứa payload hoặc key/secret liên quan dữ liệu đã xóa.
- Restore/replay hoạt động mà không chạy rights current-state gate.
- Một policy mục đích/retention thay đổi khiến scope xóa khác.

### 35.2. Các bài kiểm tra CI/CD hữu ích

| Kiểm tra | Công cụ/ý tưởng | Kết quả |
| --- | --- | --- |
| Schema diff | So field mới trong projection/event | Buộc review dữ liệu cá nhân |
| Consumer inventory | Kiểm topology producer/consumer | Không có đích nhận “vô chủ” |
| Delete handler coverage | Mỗi destination có handler/owner | Build/release gate |
| Tenant authorization | Negative API tests | Không xóa nhầm tenant |
| Version fencing | Out-of-order/replay simulation | Không hồi sinh bản cũ |
| Cache races | Stale read/write test | Cache không repopulate cũ |
| Search reindex | Build index từ snapshot cũ | Tombstone filter có hiệu lực |
| Object versions | API integration/probe | Không báo xóa hết nếu còn version |
| Vendor contracts | Contract tests, structured ack | Không coi HTTP 200 là hoàn tất |
| Restore drill | Backup fixture + rights ledger | Không serve records đã xử lý |
| Evidentiary privacy | Check audit/log payload | Không ghi thêm PII |
| Failure injection | Drop network/shard timeout | PARTIAL và retry an toàn |

**Release gate phải kiểm tra bản sao thực sự tồn tại**, không dựa vào một danh sách tĩnh mãi mãi. Nếu có đích mới mà chưa biết cách xóa, phải ưu tiên thiết kế lại dataflow hoặc chặn việc sao chép cho tới khi đủ kiểm soát.

## 36. Ma trận 80 tình huống kiểm thử xóa bản sao, cache và index

Các tình huống **DEL-01 đến DEL-80** dùng làm cơ sở thiết kế test; không có nghĩa mọi phương thức đều được hỗ trợ giống nhau ở mọi DB, cloud hoặc pháp nhân. Sử dụng **synthetic learner/tenant**, dữ liệu giả có dấu phiên bản, các cache/index thử nghiệm và destination được phép. **Expected outcome** phải bao gồm cả trạng thái đúng và việc không gây mất dữ liệu người khác.

| ID | Kịch bản kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| DEL-01 | User chỉ yêu cầu ẩn profile khỏi search, job định hard-delete điểm | Từ chối hành động vượt scope |
| DEL-02 | Học viên A thuộc tenant X, worker nhận request ghi tenant Y | Tenant authorization fail, không chạm Y |
| DEL-03 | Hai người cùng email, hệ thống map mơ hồ | Không xóa bằng match gần đúng; review |
| DEL-04 | Bài nhóm chứa nội dung của A và B | Không xóa mù cả file của B |
| DEL-05 | Chứng chỉ có nghĩa vụ giữ riêng nhưng profile marketing hết mục đích | Dừng marketing, giữ tối thiểu phần hợp lệ |
| DEL-06 | Processor tự cấp approval trong JSON | Không tin approval từ caller |
| DEL-07 | Quyết định xóa dùng policy version đã bị thay | Worker recheck, từ chối hoặc tính lại |
| DEL-08 | Yêu cầu người đại diện chưa xác minh | Không tiết lộ/xóa trước xác minh |
| DEL-09 | Một dataset giữ theo legal hold có phạm vi hẹp | Không mở rộng hold sang record khác |
| DEL-10 | Hết hold nhưng deadline gốc đã qua | Đánh giá lại, không reset clock |
| DEL-11 | Soft-delete ở DB nhưng API bỏ qua `deleted_at` | Read-path test fail |
| DEL-12 | Hard delete row primary, query replica còn trả dữ liệu | Read gate/replica watermark chặn |
| DEL-13 | DB commit xong, app crash trước khi publish delete | Transactional outbox vẫn phát hiện và gửi |
| DEL-14 | Outbox publisher gửi trùng do timeout | Consumer idempotent; kết quả đúng |
| DEL-15 | Transaction xóa thất bại nhưng outbox event được gửi | Atomicity test phát hiện thiết kế lỗi |
| DEL-16 | ORM second-level cache trả entity đã xóa | Cache invalidation hoặc read gate chặn |
| DEL-17 | `ON DELETE CASCADE` dự kiến xóa tài nguyên liên quan người khác | Relationship review chặn xóa nhầm |
| DEL-18 | MVCC dead tuple vẫn tồn tại sau DELETE | Không tuyên bố sanitization vật lý chỉ từ SQL |
| DEL-19 | WAL/archive chứa bản cũ | Retention/security controls và trạng thái đúng |
| DEL-20 | CDC consumer bỏ qua delete event schema version mới | Contract/integration test fail |
| DEL-21 | Redis `DEL key` chạy nhưng cache khác còn phiên bản cũ | Per-region/projection reconciliation |
| DEL-22 | Request đọc v10 rồi ghi Redis sau deletion v11 | Version fencing/tombstone chặn stale put |
| DEL-23 | Cache miss dùng read replica trễ | Current rights/version gate chặn repopulation |
| DEL-24 | Cache key chỉ theo email, hai tenant cùng alias | Isolation test fail; sửa keying |
| DEL-25 | Cache key chứa CCCD/email trong monitoring logs | Privacy/log minimization fail |
| DEL-26 | `FLUSHALL` xóa cache toàn tổ chức thay cho một người | Least-privilege/scope guard chặn |
| DEL-27 | Refresh-ahead worker tự làm nóng hồ sơ đã xóa | Background worker check policy |
| DEL-28 | Request đang chạy giữ object in-memory dù Redis đã purge | Cross-instance read test fail nếu vẫn serve |
| DEL-29 | Cache có TTL 24 giờ nhưng yêu cầu ngừng phục vụ đã có hiệu lực | Read deny áp ngay, không chờ TTL |
| DEL-30 | Negative cache khiến đính chính hợp lệ không hiển thị | Invalidation/version test bảo vệ tính chính xác |
| DEL-31 | Multi-region Redis không có ACK region B | Case PARTIAL cho tới đối soát |
| DEL-32 | CDN xóa URL gốc nhưng ảnh resize vẫn còn | Tìm và purge mọi transformation key |
| DEL-33 | CDN `202 accepted` nhưng edge còn phục vụ PII | Edge probe/ack trước verified |
| DEL-34 | Browser/service worker offline hiện profile cũ khi đăng nhập | Client sync/read policy theo khả năng quản trị |
| DEL-35 | Trình duyệt vẫn có file đã tải trước đó | Không tuyên bố thu hồi bản sao ngoài kiểm soát |
| DEL-36 | CDN cache một response riêng giữa hai user | Auth + cache header/isolation review fail |
| DEL-37 | Search index xóa document chính nhưng autocomplete còn tên | Suggest index/derived data test fail |
| DEL-38 | Search alias trỏ đồng thời index cũ và mới | Delete/reconcile mọi index phục vụ |
| DEL-39 | Search delete-by-query bỏ sót shard | Task/shard status + retrieval probe |
| DEL-40 | Index refresh chưa xong, search vẫn thấy tên | Cập nhật trạng thái chờ và read guard |
| DEL-41 | Reindex từ snapshot trước deletion v11 | Tombstone/current-state filter ngăn phục hồi |
| DEL-42 | Search snippet còn nội dung hỗ trợ nhạy cảm | Stored fields/highlight cleanup test |
| DEL-43 | Fuzzy/prefix search vẫn gợi ý profile đã xóa | Query nhiều kiểu, không chỉ ID exact |
| DEL-44 | Search document dùng `enrollmentId` thay vì `learnerId` | Subject-resource mapping tìm đúng scope |
| DEL-45 | Search snapshot giữ dữ liệu trong archive | Không ghi all-physical-copies-deleted |
| DEL-46 | Object storage delete marker che bản version cũ | Inventory/delete/expiry version theo policy |
| DEL-47 | CDN còn thumbnail sau xóa file gốc | Transformation/copy-map phát hiện |
| DEL-48 | File bài nhóm nằm trong bucket chung | Đánh giá selective redaction, không xóa toàn bucket |
| DEL-49 | Cross-region object replica chậm xóa | Per-region status và recipient policy |
| DEL-50 | Signed URL bị revoke nhưng file object còn | Không coi revoke URL là physical deletion |
| DEL-51 | Link download vẫn còn trong log/chat | Không ghi capability và xử lý lộ link phù hợp |
| DEL-52 | Export DSAR ZIP tạm không có TTL | Cleanup và monitoring phát hiện |
| DEL-53 | Object lock giữ một file theo nghĩa vụ hợp lệ | Ghi căn cứ/expiry, không phá lock trái phép |
| DEL-54 | Storage có tên file chứa email dù nội dung đã xóa | Filename/metadata cũng phải xét |
| DEL-55 | Object xóa trong primary bucket nhưng backup object versions còn | Residual copy inventory, không báo verified toàn scope |
| DEL-56 | `ProfileUpdated v10` đến sau `Deleted v11` | Consumer bỏ event cũ |
| DEL-57 | Kafka-like log compaction chưa chạy | Không coi tombstone là xóa bytes tức thì |
| DEL-58 | Tombstone hết TTL trước khi replay dài hạn | Durable version/current-state guard |
| DEL-59 | DLQ tồn payload chứa email đã hết mục đích | TTL/purge/rights guard và audit |
| DEL-60 | Worker retry không kiểm tra version/purpose mới | Point-of-use policy gate fail |
| DEL-61 | Một BI extract CSV của nhân viên còn dùng dữ liệu cũ | Export inventory/retention review |
| DEL-62 | Materialized view được refresh từ raw table cũ | Source/rights filtering và rebuild |
| DEL-63 | Warehouse time travel còn phiên bản có ID | Snapshot retention và serving restrictions |
| DEL-64 | Parquet/object trong lakehouse chưa bị compaction | File/version cleanup và đúng trạng thái |
| DEL-65 | Aggregate nhóm một người còn suy ra thông tin | Linkability/privacy review |
| DEL-66 | Vector index xóa metadata nhưng vector ID còn tìm được | Index/embedding deletion verification |
| DEL-67 | Feature store tái tạo feature từ sự kiện cũ | Purpose/tombstone guard ở pipeline |
| DEL-68 | AI vendor nói “model đã quên” không có phương pháp | Không chấp nhận verified không căn cứ |
| DEL-69 | Email processor báo `200 received` cho lệnh xóa | `accepted`, chưa phải `verified` |
| DEL-70 | Processor chính xóa nhưng subprocessor còn danh bạ | Downstream branch PARTIAL |
| DEL-71 | Vendor giữ bản riêng theo vai trò controller độc lập | Phân tích nghĩa vụ và scope riêng |
| DEL-72 | Snapshot cũ restore thẳng vào production | Chặn serving trước rights replay |
| DEL-73 | Restore cập nhật DB nhưng search/cache chưa tái xử lý tombstones | End-to-end restore acceptance fail |
| DEL-74 | Backup bất biến chưa thể xóa chọn lọc | Scoped exception/expiry/restore controls và đánh giá luật |
| DEL-75 | Hủy key mã hóa chung cho nhiều tenant | Chặn thao tác gây mất dữ liệu ngoài scope |
| DEL-76 | Cryptographic erasure nhưng plaintext logs còn | Không kết luận mọi bản đã xóa |
| DEL-77 | Evidence `verified` dùng decision version cũ | Closure validator từ chối |
| DEL-78 | Một destination không phản hồi nhưng ticket toàn cục báo `DONE` | Closure gate trả PARTIAL |
| DEL-79 | Audit log lưu nguyên hồ sơ trước xóa làm bằng chứng | Audit minimization fail |
| DEL-80 | Thêm search index mới mà không có delete handler | Release/dataflow gate chặn và mở review |

### 36.1. Cách thiết kế một test có thể chấm được

Mỗi test ghi rõ **actor, tenant, purpose, subject/resource, data class, legal/policy decision ref, nguồn event, version, destination, trạng thái trước, hành động, expected outcome, evidence, owner và cleanup của fixture**. Với race/replay, cần chạy theo ít nhất hai thứ tự sự kiện. Với cache/index, phải kiểm trên **đường đọc thật**, không chỉ spy/mock hàm `delete()`.

### 36.2. Test không nhằm chứng minh xóa dữ liệu người thật

Ưu tiên tạo **synthetic PII** với marker không trùng người thật trong môi trường được phép. Không tải hồ sơ sản xuất sang môi trường dev để “test DELETE”. Với test production có rủi ro, cần xác định phạm vi và điều kiện thích hợp, giảm dữ liệu, giám sát và rollback an toàn cho fixture; không khôi phục dữ liệu thật đã được xóa chỉ để kiểm chứng.

### 36.3. Ma trận có thể dùng làm release gate

Một chức năng mới tạo bản sao dữ liệu cá nhân nên đi kèm:

1. Entry trong data/copy inventory;
2. Mục đích, người quản lý và điều kiện lưu;
3. Handler xóa/hạn chế hoặc ngoại lệ có căn cứ;
4. Test cross-tenant và quyền theo purpose;
5. Test stale writer, event replay và restore nếu có;
6. Verification contract và metric;
7. Monitoring phát hiện drift;
8. Runbook partial/failure và trách nhiệm vendor.

**Không phát hành một feature caching/indexing mới nếu nó làm giảm khả năng thực hiện quyền xử lý dữ liệu mà không có phương án hợp lệ, được đánh giá và kiểm soát.**

## 37. Case study xuyên suốt: học viên xóa hồ sơ khỏi tính năng tiếp thị

### 37.1. Bối cảnh

Nền tảng A phục vụ ba trường X, Y, Z. Một học viên đang học ở X và Y, đồng thời từng đồng ý nhận bản tin tiếp thị của X. Hệ thống hiện có:

- `identity_service` và `profiles_db`: định danh toàn cục và các enrollment theo trường;
- `marketing_service`: profile tiếp thị, trạng thái mục đích/consent;
- `redis_cache_east` và `redis_cache_west`: projection hồ sơ;
- `people_search_v1` và `people_search_v2` với alias `people_current`;
- `autocomplete_index`: prefix email/tên;
- `cdn_avatar`: avatar và ảnh thumbnail;
- `event_broker` và `retry_dlq`: event profile updates;
- `analytics_raw`, `campaign_mart`, `feature_store`;
- `email_processor_M` và subprocessor gửi thư;
- `export_bucket`: CSV chiến dịch;
- `backup_snapshot_archive`: phục hồi hệ thống;
- `rights_service`: quyết định scope và bản ghi giải trình;
- `certificate_service`: chứng chỉ học vụ có thể có căn cứ giữ riêng.

Học viên **rút đồng ý tiếp thị** và gửi một yêu cầu xóa dữ liệu phục vụ mục đích này. Một phần hồ sơ/chứng chỉ học vụ vẫn có điều kiện xử lý khác. Khi gửi yêu cầu, đội kỹ thuật mới chỉ xóa row trong `marketing_profiles`, không thay đổi search/autocomplete, cache và email vendor.

### 37.2. Quyết định phân vùng dữ liệu

| Data class | Xử lý cần xem | Lý do |
| --- | --- | --- |
| Marketing profile và segments | Ngừng sử dụng ngay theo quyết định, xử lý xóa bản sao phù hợp | Purpose marketing không còn điều kiện |
| Contact ở email processor | Điều phối đúng scope và xác minh kết quả | Processor giữ bản đã chuyển |
| Autocomplete/search public | Xóa/hạn chế nếu không còn được phép hiển thị | Lộ tên/email trên đường đọc khác |
| Cache profile | Invalidate, chống stale write, read gate | Bản cũ còn có thể được trả |
| Marketing BI/feature | Xóa/recompute theo scope và dữ liệu dẫn xuất | Không tiếp tục tái sử dụng ngoài mục đích |
| Course enrollment X/Y | Đánh giá riêng, không xóa mù | Mục đích học vụ có thể vẫn hợp lệ |
| Certificate history | Kiểm tra nghĩa vụ/căn cứ giữ cụ thể | Không lấy marketing consent để xóa chứng từ |
| Backup/archive | Áp retention và rights restore gate | Có thể chứa bản trước quyết định |
| Suppression marker | Giữ tối thiểu nếu có điều kiện để tránh gửi lại | Có retention/rights riêng, không giữ profile quảng cáo |
| Audit case | Giữ metadata cần giải trình, có hạn | Không sao lưu full hồ sơ để chứng minh xóa |

**Không dùng một truy vấn `DELETE FROM users WHERE email=...`** vì email có thể liên kết nhiều tenant và mục đích. Trước hết phải xác định đúng data classes, purpose IDs, người quyết định và đối tượng nhận.

### 37.3. Đường đi xử lý có kiểm soát

```mermaid
flowchart TD
    A["Học viên: withdraw + erase request"] --> B["Verify identity / authority / tenant"]
    B --> C["Privacy decision by purpose and legal exceptions"]
    C --> D["Write current serving policy + monotonic version"]
    D --> E["Deny marketing reads / campaigns immediately"]
    D --> O["Transactional outbox + deletion graph"]
    O --> R["Redis east/west: invalidate and fence"]
    O --> S["Search v1/v2 + alias + autocomplete"]
    O --> CD["CDN avatar/variants if in scope"]
    O --> W["BI, segment, features and raw copy"]
    O --> V["Processor/subprocessor instructions"]
    O --> F["Export bucket and object versions"]
    O --> BAK["Backup restore guard + lifecycle"]
    R --> Z["Verify scoped states"]
    S --> Z
    CD --> Z
    W --> Z
    V --> Z
    F --> Z
    BAK --> Z
    Z --> Q{"All required steps verified?"}
    Q -->|"No"| P["PARTIAL + owner + scoped remediation"]
    Q -->|"Yes"| DONE["Verified required scope and truthful closure"]
```

**Cổng phục vụ** phải hoạt động trước khi toàn bộ công việc async kết thúc. Nếu một truy vấn search cũ trả tên, API có thể vẫn cần lọc theo policy hiện hành ở thời điểm trả kết quả. Đây là **defense in depth**, không thay nhu cầu xóa index thật.

### 37.4. Race condition cần thử

- **Cache stale write:** R1 đọc v41, quyết định xóa v42, R1 ghi lại v41 → fail nếu read guard không check version.
- **Index v1 alias:** chỉ xóa v2, alias vẫn trỏ v1 → search trả hồ sơ → fail.
- **Reindex:** tiến trình rebuild lấy dữ liệu cũ từ snapshot → v41 được nạp sau v42 → fail.
- **Queue replay:** `ProfileMarketingUpdated v41` đến sau `DeletionDecision v42` → phải bỏ hoặc hạn chế event.
- **Vendor delay:** email processor ACK 200 nhưng chưa xác minh contact đã được xử lý → `partial/accepted`.
- **Backup restore:** snapshot trước v42 được mở cho API mà chưa áp quyền → fail.
- **Tenant split:** trường Y còn enrollment nhưng hệ thống xóa mọi hồ sơ theo email toàn cục → fail vì mất dữ liệu ngoài scope.
- **Legal hold:** giữ tối thiểu phần học vụ theo nghĩa vụ hợp lệ nhưng để marketing dashboard đọc → fail.

### 37.5. Mẫu kết quả đối soát

| Node | Kết quả minh họa | Quyết định báo cáo |
| --- | --- | --- |
| Marketing source | Scope đúng, purpose deny và delete verified | Verified node |
| Redis east/west | Invalidate v42, race tests pass | Verified node |
| Search + suggest | Alias v1/v2 probe pass | Verified node |
| BI/segments | Raw copy xử lý, derived recomputed | Verified node nếu evidence đủ |
| Email processor | ACK command, đang chờ downstream attestation | **Pending/partial** |
| Export object | Current object removed, version cũ còn xử lý | **Pending/partial** |
| Backup snapshot | Isolated, chưa hết retention có căn cứ đang review | **Managed residual**, không “all deleted” |
| Course/certificate | Ngoài scope xóa marketing, giữ theo điều kiện riêng | Không coi là tồn đọng của marketing nếu quyết định đúng |

**Kết luận trung thực:** Người học đã được **ngừng xử lý theo mục đích tiếp thị ở đường phục vụ đã kiểm**, nhưng case tổng thể **chưa đạt all-destinations-verified** vì bên xử lý và bản file version còn chờ. Nếu các nghĩa vụ phản hồi pháp lý có hạn, phải ưu tiên rà soát/đáp ứng đúng hạn, giải thích ngoại lệ và hành động tiếp, không chờ vô hạn vì retry kỹ thuật.

### 37.6. Bài học rút ra

1. Việc xóa cần **mục đích và định danh có scope**, không chỉ email.
2. Cache và index phải có **version gate, read guard và phương án xóa thực**.
3. Event/reindex có thể tạo bản sao cũ nếu không có tombstone/current-state validation.
4. Đích ngoài DB và vendor phải được kiểm kê ngay từ thiết kế feature.
5. Bản đang giữ hợp lệ cần mục đích/điều kiện/expiry riêng, không tự cho mọi consumer dùng.
6. Bằng chứng và phản hồi phải phân biệt **ngừng dùng, xóa logic, physical cleanup và verified completion**.

## 38. Bài diễn tập kiểm chứng hệ thống phân tán

### 38.1. Chuẩn bị fixture an toàn

Tạo một learner giả `learner-synthetic-004` ở tenant thử nghiệm X, gắn 3 dữ liệu giả khác nhau: avatar thử nghiệm, profile tiếp thị và một kết quả học giả cần được giữ. Ghi dấu **version 10** và thiết kế các bản:

- Redis cache key v10 và một cache local instance;
- Search index active + alias + autocomplete;
- Object file với 2 versions và thumbnail CDN;
- CDC topic có `ProfileUpdated v10` và một DLQ event cũ;
- Warehouse segment và feature vector mang ID giả;
- Vendor sandbox nhận contact giả;
- Backup fixture trước khi xóa.

Các fixture phải được tạo trong môi trường được phép, có TTL để không trở thành dữ liệu rác lâu dài. **Không dùng một email/số điện thoại thật để “thử gửi” qua vendor**.

### 38.2. Kịch bản diễn tập

1. Chạy baseline: tìm bản giả qua từng read path được phép, xác nhận đang tồn tại.
2. Tạo quyết định `delete marketing v11` đã qua policy test và source scope.
3. Xác minh API marketing **ngừng phục vụ** khi quyết định có hiệu lực.
4. Tắt một cache node và một search shard trước khi publish để tạo lỗi có kiểm soát.
5. Cho outbox/retry chạy, theo dõi PARTIAL và owner, không force VERIFIED.
6. Khôi phục node, retry cùng command ID; bảo đảm không xóa chéo tenant.
7. Phát lại `ProfileUpdated v10` và chạy cache warmer, reindex từ snapshot cũ.
8. Kiểm tra không có bản marketing v10 tái xuất hiện.
9. Đối soát file current + previous versions, thumbnail và CDN.
10. Kiểm tra vendor sandbox đã xử lý contact theo scope, không chỉ ACK.
11. Restore backup fixture vào môi trường cách ly; áp tombstone v11 trước serving.
12. Xác nhận kết quả học giả được giữ vì mục đích học vụ không bị xóa bởi decision marketing.
13. Thử từ chối một lệnh bất hợp lệ xóa toàn tenant Y.
14. Tổng hợp evidence metadata và dọn tất cả fixture đúng quy định.

### 38.3. Tiêu chí pass/fail

| Tiêu chí | Pass | Fail |
| --- | --- | --- |
| Scope | Chỉ marketing của learner giả tenant X bị xử lý | Xóa chéo tenant/purpose |
| Serving | API/edge/search không còn trả dữ liệu trái quyết định | Stale cache/index trả kết quả |
| Repopulation | v10 không ghi lại sau v11 | Event/warmer/reindex hồi sinh |
| Downstream | Mọi node bắt buộc verified hoặc có residual được quản lý đúng | Thiếu node vẫn báo DONE |
| Other-purpose data | Kết quả học giả còn theo scope hợp lệ | Hard-delete mù làm mất |
| Evidence | Method/scope/version/time/owner đầy đủ | Chỉ có HTTP status |
| Restore | Rights state áp trước khi phục vụ | Snapshot cũ xuất hiện trong API |
| Safety | Không dùng dữ liệu cá nhân thật/secret | Test tạo rò rỉ mới |

**Một diễn tập thành công trong sandbox không chứng minh production đã xóa hết**, nhưng nó giúp phát hiện lỗi thiết kế mà unit test thường bỏ qua. Cần kết hợp monitoring và kiểm tra đúng môi trường theo phạm vi được phép.

## 39. Trách nhiệm, bằng chứng và chỉ số vận hành

### 39.1. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Privacy/Legal | Điều kiện và phạm vi xóa, ngoại lệ, quyền và nghĩa vụ thông báo |
| Data owner | Chủ dữ liệu, mục đích, nguồn/copy inventory, chính xác mapping |
| Security/IAM | Quyền thực thi, secrets, KMS, storage, kiểm thử lộ dữ liệu |
| Backend team | Read gate, nguồn, outbox, API và transaction |
| Cache/CDN owner | Key registry, invalidation, purge, cache headers, edge probing |
| Search owner | Index/suggestions/alias/reindex/tombstone |
| Data/BI/AI owner | Warehouse, materialized views, feature/vector lineage |
| Platform/SRE | Broker, DLQ, backups, restore gates và reliability |
| Vendor/Procurement | Processor/subprocessor, contract, scoped attestation |
| DSAR/Support | Handoff case, thông báo đúng nội dung và thời hạn |
| QA | Negative tests, races, restore drill, probes |
| Governance owner | Trạng thái cuối, exceptions, thay đổi policy và kiểm toán |

Một người có thể kiêm nhiều vai trò, nhưng **quyền ra quyết định, quyền thực hiện và quyền xác minh** cần được tách thích hợp theo rủi ro. Không để một tài khoản DBA tự “phê duyệt” ngoại lệ retention rồi đóng case bằng SQL.

### 39.2. Các KPI không nên hiểu sai

| KPI | Hữu ích để đo | Không tự chứng minh |
| --- | --- | --- |
| % nodes được inventoried | Độ phủ bản đồ sao chép | Không có bản sao chưa biết |
| % deletion decisions có approval hợp lệ | Chất lượng điều kiện trước xóa | Thực thi từng đích thành công |
| % required nodes verified | Bằng chứng thực thi | Xóa mọi bytes trong mọi nơi |
| Median time to deny serving | Độ trễ ngừng dùng ngoài điều kiện | Đã làm sạch backup |
| Cache stale-repopulation incidents | Chất lượng fencing | Không có nhánh khác tái xuất hiện |
| Index alias/suggestion deletion coverage | Độ phủ search | Không còn snapshots |
| Mean outstanding destination age | Backlog và vendor response | Mốc pháp lý được đáp ứng mặc định |
| % restores pass rights replay | Đúng quyền sau phục hồi | Đã xóa bản backup cũ |
| Count of open scoped exceptions | Những phần giữ có căn cứ | Mọi exception đều hợp lệ nếu không review |
| % deletion events with idempotent ACK | Độ tin cậy messaging | Consumer đã xóa thật |
| Unexpected new data destinations | Drift của data map | Scope đã có handler |
| Audit redaction violations | Rủi ro PII trong bằng chứng | Mọi log đều sạch |

**Định nghĩa mẫu số KPI** là điểm quan trọng: nếu bỏ qua CDN, analytics và subprocessor, “99,9% deleted” có thể là con số vô nghĩa. KPI nên nêu scope và ngoại lệ, không kích thích đội kỹ thuật tự đổi pending thành verified.

### 39.3. Dấu vết tối thiểu và thời hạn của chính audit

Một bản ghi evidence có thể chứa:

```json
{
  "decisionRef": "case-demo-001",
  "tenantRef": "school-A",
  "purposeId": "marketing",
  "destinationId": "people-search",
  "decisionVersion": 18,
  "scopeDigestRef": "trusted-scope-digest",
  "verificationMethod": "authorized_search_probe",
  "verifiedAt": "2026-11-30T10:00:00Z",
  "outcome": "verified",
  "evidenceRef": "protected-proof-demo-001"
}
```

Không chép email, bài làm, token hoặc raw file vào audit. **Evidence IDs và scoped learner IDs vẫn có thể là dữ liệu cá nhân khi liên kết được**, nên bảo vệ truy cập và đặt retention riêng. Hash của tập nhỏ có thể hỗ trợ suy luận nếu không bảo vệ, không mặc nhiên gọi là dữ liệu vô danh.

## 40. Phản mẫu cần loại bỏ

| Phản mẫu | Vì sao sai | Cách thay |
| --- | --- | --- |
| “API 204 nghĩa đã xóa xong” | Chỉ chứng minh response theo handler | Destination reconciliation |
| “Xóa một row là đủ” | Cache/index/backup/vendor còn | Copy graph và handler |
| “Không còn hiện UI nghĩa đã xóa” | API/search khác vẫn đọc | Read-path tests |
| “Redis DEL giải quyết mọi cache” | Region/in-process/stale writer | Inventory + version fencing |
| “TTL 24h đáp ứng ngay quyền xóa” | Dữ liệu còn phục vụ tới khi TTL | Deny serving và cleanup |
| “Dùng `FLUSHALL` cho chắc” | Xóa dữ liệu tenant khác và phá vận hành | Scoped invalidation |
| “Chỉ cache key email thôi” | Rủi ro cross-tenant và lộ PII | Scoped key and mapping |
| “Xóa index chính là hết kết quả” | Alias, suggestion, snapshot còn | Search copy inventory |
| “Reindex sẽ tự sửa” | Có thể lấy snapshot cũ | Tombstone/current-state guard |
| “Cần xóa DB rồi broker sẽ tự biết” | Outbox gap, consumer lỗi | Transactional outbox + reconcile |
| “Tombstone tồn tại là mọi bytes đã xóa” | Log compaction/backup có thời hạn | Distinguish logical vs physical |
| “Sau delete không có consumer nào gửi dữ liệu” | Replay/queue/job định kỳ | Point-of-use policy check |
| “Delete marker = xóa mọi object versions” | Version cũ vẫn có thể tồn tại | Version inventory/lifecycle |
| “Signed URL hết hạn = file đã xóa” | Object và bản tải còn | Object cleanup và recipient controls |
| “Xóa khóa duy nhất là xóa toàn bộ” | Plaintext/key backups/index còn | Crypto scope/evidence |
| “Backup không thể xóa nên dùng tự do” | Giữ lại không bằng được dùng tiếp | Isolation và restore guards |
| “Restore xong rồi áp chính sách sau” | Có cửa sổ serve bản cũ | Quarantine/replay before serving |
| “Một người đòi xóa thì xóa luôn bài nhóm” | Mất dữ liệu người khác | Granular scope/redaction |
| “Giữ hóa đơn nên giữ mọi profile marketing” | Trộn mục đích | Retain minimum lawful subset |
| “Vendor trả 200 là đủ” | Chỉ nhận command | Per-destination attestation/probe |
| “Không tìm thấy ID thì chắc không còn” | Mapping khác, quyền tìm thiếu | Provenance, aliases, source checks |
| “Hash ID đã hoàn toàn vô danh” | Còn khả năng liên kết | Linkability assessment |
| “Audit phải sao lưu hồ sơ để kiểm” | Phát sinh bản sao nhạy cảm | Minimal metadata/evidence |
| “Một node lỗi nhưng đóng ticket cho nhanh” | Che rủi ro và bỏ nghĩa vụ | PARTIAL + escalation |
| “Thêm index mới không ảnh hưởng privacy” | Tạo bản sao mới thiếu xóa | Design/release gate |
| “Unit test mock delete pass là đủ” | Không thấy shard/cache/backup races | Integration/E2E/restore drills |

## 41. Checklist và bài tập thực hành

### 41.1. Checklist trước khi xác nhận xóa

- [ ] Quyết định xóa/hạn chế có **thẩm quyền, căn cứ, scope, điều kiện và mốc**.
- [ ] Đã xác minh chủ thể/tenant/mối quan hệ và quyền của người thứ ba.
- [ ] Phân biệt purpose cần dừng với purpose có nghĩa vụ giữ riêng.
- [ ] Có danh sách nguồn dữ liệu, replica, cache, index, file, event, warehouse, AI, vendor, backup.
- [ ] Mỗi destination có owner, handler, quyền và verification contract.
- [ ] Schema/projector mới không tự làm phát sinh bản sao chưa được inventoried.
- [ ] Read/export gate ngừng phục vụ dữ liệu trái quyết định trước cleanup async.
- [ ] DB change/tombstone + outbox được ghi nhất quán trong transaction phù hợp.
- [ ] Không đặt `deleted_at` rồi để mọi truy vấn bỏ qua điều kiện.
- [ ] Không xem `DELETE FROM source` là bằng chứng mọi bản vật lý biến mất.
- [ ] Replica lag, MVCC/WAL, CDC và backup lifecycle đã được đánh giá.
- [ ] Redis/in-process/ORM cache có invalidation theo tenant/resource/purpose.
- [ ] Cache writer được bảo vệ trước stale read/write và version inversion.
- [ ] Cache key/registry không để lộ email/CCCD trong log công khai.
- [ ] CDN/header/signed URL/thumbnail/edge variants đã được xử lý phù hợp.
- [ ] Browser/offline cache được đánh giá theo khả năng quản lý thực, không hứa thu hồi mọi download.
- [ ] Search xóa document, aliases, suggest/autocomplete và index cũ thuộc phạm vi.
- [ ] Search reindex từ snapshot/raw data phải lọc quyền và tombstones.
- [ ] Materialized views/warehouse/BI extracts và dữ liệu derived đã được truy vết.
- [ ] Vector/embedding/features và AI vendor được đánh giá riêng theo khả năng kỹ thuật.
- [ ] Object versions, replica, file tạm và object lock được kiểm.
- [ ] DLQ/consumer/retry/backfill có TTL, idempotency và current-state check.
- [ ] Subprocessor nhận hướng dẫn và có trạng thái/bằng chứng theo hợp đồng/luật.
- [ ] Bản backup cần giữ có điều kiện/expiry, quyền hạn chế và restore guard.
- [ ] Có thử khôi phục bản cũ không làm hồ sơ đã xóa xuất hiện lại.
- [ ] Không dùng crypto erase trên khóa chung gây mất dữ liệu ngoài scope.
- [ ] Có node statuses: `scheduled/accepted/running/verified/partial/blocked/retained_with_basis`.
- [ ] Một ACK không được đổi thành verified nếu chưa có kiểm tra phù hợp.
- [ ] Case tổng hợp chưa VERIFIED khi còn đích bắt buộc chưa đối soát.
- [ ] Legal hold/ngoại lệ lưu giữ có căn cứ, scope, owner, thời hạn và cách rà soát.
- [ ] Bằng chứng audit là metadata tối thiểu, có quyền và retention riêng.
- [ ] Có monitoring phát hiện bản cũ tái xuất hiện sau cache warming/reindex/restore.
- [ ] Có negative tests cross-tenant, stale writer, replay, object versions, vendor failure.
- [ ] Có runbook PARTIAL/UNVERIFIED với người xử lý và hạn pháp lý thực được xác định.
- [ ] Phản hồi chủ thể trung thực, không hứa xóa mọi bản đã tải ngoài khả năng kiểm soát.

### 41.2. Câu hỏi tự kiểm tra

1. Vì sao xóa một row trong DB không đảm bảo xóa khỏi Elasticsearch?
2. Soft delete khác hard delete, cache invalidation và sanitization ở đâu?
3. Điều gì khiến một dữ liệu được xóa khỏi UI nhưng vẫn còn phục vụ qua API?
4. Vì sao nên dừng serving theo purpose trước khi cleanup bất đồng bộ?
5. Tombstone dùng làm gì? Khi nào tombstone có thể là dữ liệu cá nhân?
6. Stale writer làm cache repopulate bản cũ như thế nào?
7. Khi Redis DEL thành công nhưng một request vẫn có object trong RAM, cần kiểm tra gì?
8. Cách thiết kế cache key theo tenant/resource mà không lộ PII?
9. TLS và signed URL có chứng minh xóa object version không?
10. Vì sao xóa alias/index hiện hành chưa xử lý autocomplete?
11. Delete-by-query trên search có những trạng thái bất đồng bộ nào phải kiểm?
12. Reindex từ snapshot cũ có thể làm hỏng quyền xóa ra sao?
13. Materialized view và aggregate nhóm nhỏ có thể tiếp tục tiết lộ cá nhân không?
14. Khi vector document bị xóa, có thể khẳng định model hoàn toàn quên dữ liệu không?
15. Vì sao CDC event delete có thể chưa đến consumer?
16. Tại sao outbox pattern vẫn cần idempotency và reconciliation?
17. Khác biệt giữa broker ACK, vendor ACK và verification of deletion?
18. Khi restore backup, phải làm gì trước khi API được phục vụ?
19. Vì sao xóa encryption key dùng chung có thể gây mất dữ liệu của tenant khác?
20. Một bản sao có legal hold có được phục vụ marketing không?
21. Làm sao giữ chứng chỉ hợp lệ mà xóa bản marketing không còn điều kiện?
22. Khi source xóa nhưng processor chưa xác nhận, trạng thái case nên là gì?
23. “Không tìm thấy ID” có đủ để chứng minh mọi bản sao không?
24. Những fields tối thiểu nào nên nằm trong deletion evidence?
25. Điều gì xảy ra khi một tìm kiếm dùng ID/alias khác ID ở nguồn?
26. Nếu client từng tải file PDF, tổ chức có thể cam kết thu hồi mọi copy không?
27. Khi nào một chương trình xóa cần kiểm tra rights/retention version ngay lúc worker chạy?
28. Những test nào sẽ phát hiện sai lệch giữa hai vùng cache?
29. Một feature mới thêm index/consumer phải bổ sung những cam kết lifecycle nào?
30. Khi nào case được gọi “verified” và khi nào phải nói “partial” hoặc “retained with basis”?

### 41.3. Bài tập tổng hợp

Nền tảng đào tạo có hai tenant A và B, dùng Postgres, Redis, CDN, OpenSearch, Kafka-like broker, warehouse, vector index, email processor và backup hằng ngày. Học viên P học ở cả A/B, rút đồng ý tiếp thị ở A và có yêu cầu xóa bản sao tiếp thị. Một chứng chỉ và hóa đơn còn cần đánh giá nghĩa vụ lưu riêng. Sau khi API xóa source, nhóm kỹ thuật phát hiện:

- Search autocomplete vẫn trả tên P.
- Redis ở region khác vẫn giữ profile.
- Email processor mới ACK “received”.
- Broker có event `ProfileUpdated v4` trong DLQ trong khi delete event là v5.
- CDN có thumbnail và object store có previous version.
- Warehouse vẫn chứa segment và vector embedding.
- Một backup tháng trước vừa được restore vào staging.
- Một account Support của B có thể gọi API export dữ liệu A.

**Yêu cầu thực hành:**

1. Lập bản đồ **source → copy → purpose → tenant → handler → evidence** có ít nhất 10 nodes.
2. Phân tích **phạm vi xóa hợp lệ** cho marketing A; giữ phần chứng chỉ/hóa đơn khi có điều kiện riêng.
3. Chỉ ra nguy cơ khi dùng email để match P giữa A/B.
4. Thiết kế current-state decision với `tenantRef`, `resourceRef`, `purposeId`, `decisionVersion` và `scopeDigestRef`.
5. Vẽ sequence từ policy decision đến outbox, Redis, search, warehouse, vendor, backup.
6. Thiết kế guard ngăn một request đang chạy ghi lại Redis v4 sau v5.
7. Nêu cách xóa/kiểm từng alias, suggest và prefix search trong OpenSearch.
8. Phân biệt xóa current object, xóa previous versions và CDN purge.
9. Xử lý event v4 đến muộn mà không làm mất các hoạt động học vụ B còn được phép.
10. Đề xuất TTL/retention cho DLQ và logs **dựa trên điều kiện**, không tự bịa thời hạn luật.
11. Viết logic kiểm tra **đủ đích** trước khi đánh dấu case VERIFIED.
12. Giải thích vì sao HTTP 200 từ email processor mới là trạng thái ACCEPTED.
13. Đề xuất đối soát warehouse và vector store theo lineage có thể kiểm chứng.
14. Mô tả backup restore quarantine và rights replay trước serving.
15. Lập tối thiểu **20 negative test cases** dùng synthetic fixtures cho race/replay/tenant/backup.
16. Phân biệt “không phục vụ”, “đã xóa logic”, “đã xóa index” và “xóa môi trường lưu trữ”.
17. Định nghĩa evidence và retention của chính evidence theo scope tối thiểu.
18. Thiết kế alert khi một index hoặc consumer mới xuất hiện mà không có delete handler.
19. Viết báo cáo PARTIAL trung thực trong tình huống một bản object version và vendor còn chờ.
20. Đề xuất changes cho Privacy by Design để feature mới bắt buộc có lifecycle/deletion handler trước go-live.

**Tiêu chí đánh giá:** Câu trả lời phải chỉ ra **quyết định có thẩm quyền, scope đúng tenant/purpose, serving guard, bản sao và derived data, chống tái xuất hiện, xác minh từng đích và nghĩa vụ/ngoại lệ hợp lệ**. Không chấp nhận câu trả lời duy nhất “gọi Redis DEL + DELETE SQL + refresh search”.

## 42. Ghi nhớ và tài liệu tham khảo

- **Xóa nguồn ≠ xóa mọi bản sao.** Cache, index, event, warehouse, object version, backup và vendor có vòng đời riêng.
- **Xóa phải đúng mục đích và phạm vi.** Một quyền không cho phép xóa nhầm dữ liệu người khác hoặc hồ sơ còn nghĩa vụ giữ hợp lệ.
- **Ngừng phục vụ trước, dọn bất đồng bộ có kiểm chứng sau.** Quyết định được thực thi ở read/export gate để giảm cửa sổ tiếp tục sử dụng.
- **Tombstone, monotonic version và outbox** giúp ngăn stale write, mất event và replay, nhưng không thay kiểm tra từng destination.
- **Cache invalidation cần chống repopulation; search deletion cần alias/suggest/reindex.**
- **Versioned object và signed URL cần xử lý riêng**; hết hạn URL chưa phải xóa file.
- **Backup/restore phải áp current rights và restrictions trước serving** để không hồi sinh dữ liệu bị xử lý.
- **Xác minh kết quả theo từng đích.** Phân biệt accepted, partial, verified và retained-with-basis; không tuyên bố xóa hết khi có bản còn được giữ hoặc chưa kiểm.
- **Giảm bản sao từ thiết kế.** Data minimization, TTL, deletion handler, lineage và kiểm thử race/replay giúp ít rủi ro hơn xử lý cuối vòng đời.
- **Audit cũng cần privacy.** Chỉ giữ bằng chứng có scope và metadata tối thiểu, không tạo bản sao PII mới.

**Nguồn chính thức và hướng dẫn kỹ thuật để đối chiếu:**

1. [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) — đặc biệt các quy định về quyền chủ thể, xóa/hủy/khử nhận dạng, vai trò và nghĩa vụ của các bên.
2. [Nghị định 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) — hướng dẫn thi hành Luật Bảo vệ dữ liệu cá nhân, cần đối chiếu các trường hợp cụ thể.
3. [GDPR — Quy định (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) — Điều 5, 17, 18, 19, 25, 28, 32 và các điều liên quan.
4. [European Data Protection Board (EDPB)](https://www.edpb.europa.eu/) — nguồn tham khảo hướng dẫn chính thức về quyền của chủ thể và thực thi GDPR theo trường hợp.
5. [NIST SP 800-88 Rev. 2 — Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r2/final) — các phương pháp làm sạch dữ liệu/vật mang phù hợp và quản trị bằng chứng.
6. [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — khung quản trị rủi ro quyền riêng tư trong vòng đời dữ liệu.
7. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — quyền theo resource/operation, deny by default.
8. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — ghi log có kiểm soát, không lộ dữ liệu/bí mật không cần.
9. [Redis documentation — DEL command](https://redis.io/docs/latest/commands/del/) — semantics của thao tác xóa key; không thay quy trình multi-copy.
10. [Elasticsearch reference — Delete By Query API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/delete-by-query-api) — kiểm tra tác vụ xóa theo query và giới hạn.
11. [Amazon S3 User Guide — Deleting object versions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/DeletingObjectVersions.html) — phân biệt xóa key và xóa phiên bản khi bật versioning.
12. [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — tham chiếu bảo vệ truyền thông khi điều phối xóa tới bên nhận.

**Các nguồn kỹ thuật nêu cách hoạt động của công nghệ cụ thể, không tự tạo căn cứ pháp lý cho một quyết định xóa.** Bài này là tài liệu giáo dục về kiểm soát hệ thống phân tán; khi áp dụng với dữ liệu thật phải đối chiếu **luật, loại hồ sơ, điều kiện/ngoại lệ, kiến trúc, thời hạn, quyền và phương pháp xác minh thực tế** trước khi công bố hoàn tất.

**Câu hỏi cuối cùng trước khi đánh dấu “ĐÃ XÓA”:** “Nếu một học viên tìm lại dữ liệu qua **cache, search, CDN, file export, warehouse, processor hoặc một bản backup được restore vào ngày mai**, liệu hệ thống có ngăn phục vụ bản không còn được phép, có thể xác minh từng đích và có báo cáo trung thực về những bản còn được giữ theo căn cứ hoặc chưa kiểm chứng không?”




