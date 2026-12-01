# Deletion verification

## 1. Tình huống mở đầu: API trả 204, dữ liệu đã biến mất chưa?

Một học viên yêu cầu xóa thông tin tài khoản khỏi nền tảng đào tạo. Ứng dụng Spring Boot gọi `DELETE /api/account`, xóa một hàng trong PostgreSQL và trả HTTP `204 No Content`. Bộ phận hỗ trợ cập nhật ticket thành “Đã xóa hoàn toàn”.

Sau đó, nhóm vận hành phát hiện:

- Email học viên còn trong công cụ gửi email và support ticket.
- Dữ liệu điểm còn trong data warehouse và file CSV xuất hàng quý.
- File chứng từ tồn tại trong object storage dưới một phiên bản cũ.
- CDN còn cache ảnh preview.
- Kafka consumer chưa xử lý event xóa vì dead-letter queue.
- Search index vẫn trả snippet của ghi chú hỗ trợ.
- Backup có thể phục hồi snapshot trước thời điểm xóa.
- Một SaaS vendor vẫn giữ bản sao theo hợp đồng và retention riêng.

HTTP `204` chỉ cho biết **một thao tác tại một điểm kết thúc theo ngữ nghĩa của API**. Nó không chứng minh mọi bản sao đã bị xóa hoặc không thể truy cập. Tương tự, nhận được `DeleteObject: success` từ cloud provider có thể chỉ chứng minh **control-plane/data-plane operation đã được chấp nhận**; trong storage có versioning, delete marker, replication và cache, câu hỏi về kết quả thực cần xác minh cụ thể.

**Deletion verification** là quá trình có cấu trúc để xác định **mục tiêu xóa nào đã được thực thi, điều kiện sau xóa nào đang đúng, các bản sao/đường truy cập nào còn tồn tại, bằng chứng nào hỗ trợ kết luận và những giới hạn nào chưa thể kiểm tra**. Nó không phải lời hứa rằng có thể chứng minh tuyệt đối mọi bit dữ liệu trên mọi thiết bị đã bị tiêu hủy.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, bài **Deletion verification** thuộc chương **Data deletion**. Phạm vi của module là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu, quản lý mục đích và phạm vi chia sẻ, masking, retention, xóa và bảo vệ log/bản sao/dữ liệu kiểm thử trong suốt vòng đời. Xác minh xóa là mắt xích nối **retention/deletion policy** với **kết quả quan sát thực tế**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt `REQUESTED`, `AUTHORIZED`, `EXECUTED`, `NOT_ACCESSIBLE`, `VERIFIED_WITHIN_SCOPE` và `EXCEPTION/UNKNOWN`.
2. Xác định **đối tượng dữ liệu, chủ thể, tenant, nguồn, bản sao, data lineage và phạm vi cần xóa** trước khi đưa ra kết luận.
3. Phân biệt **soft delete, hard delete, logical deletion, purge, secure erase, cryptographic erasure, revoke access và retention expiry**.
4. Thiết kế **deletion graph**, tombstone/anti-resurrection, idempotency, retries, outbox và reconciliation across services.
5. Kiểm chứng các loại kho: relational DB, object versioning, cache/CDN, search index, stream/queue, analytics, logs, backups, test clones, RAG/model artifacts và vendor.
6. Quản lý yêu cầu còn bị **legal hold, retention obligation, dispute, security evidence** hoặc ràng buộc khác, không xóa thiếu thẩm quyền.
7. Viết policy YAML, SQL, Java/Spring Boot, sơ đồ Mermaid, manifest và evidence record có thể audit nhưng không tạo bản sao PII mới.
8. Lập chiến lược **positive/negative tests, read-after-delete probes, eventual consistency windows, restore testing** và xử lý trạng thái không xác định.
9. Đánh giá kết quả theo **verification scope, time, evidence quality và residual limitations**, không tự tuyên bố “đã xóa 100%”.

## 2. Deletion khác deletion verification

### 2.1. Bảng trạng thái

| Giai đoạn | Bằng chứng điển hình | Chưa chứng minh điều gì? |
| --- | --- | --- |
| `REQUEST_RECEIVED` | Có yêu cầu hợp lệ được tiếp nhận | Yêu cầu đã được chấp thuận hoặc dữ liệu đã xóa |
| `SCOPE_RESOLVED` | Có subject/asset refs và data inventory | Mọi bản sao đều đã được phát hiện |
| `AUTHORIZED` | Quyết định của policy, giữ lại các ngoại lệ hợp lệ | Mọi backend sẵn sàng thực thi |
| `DELETE_DISPATCHED` | Lệnh/event đã được gửi | Consumer đã thực hiện |
| `DELETE_ACKNOWLEDGED` | Provider trả acknowledgment | Tất cả phiên bản/cache/bản sao đã biến mất |
| `LOGICALLY_DELETED` | Ứng dụng ẩn record hoặc đặt tombstone | Physical bytes và backups không còn |
| `ACCESS_REVOKED` | Principal không thể truy cập ở đường đã thử | Mọi anonymous/alternate access và bản copy đã bị xóa |
| `VERIFIED_WITHIN_SCOPE` | Các checks cần thiết đã pass cho scope/version/epoch đã định | Không còn bản sao ngoài scope hoặc tương lai không phục hồi |
| `PARTIAL/UNKNOWN/EXCEPTION` | Có chặng chưa xong hoặc ràng buộc giữ dữ liệu | Không thể ghi là hoàn tất toàn bộ |

**Một HTTP 200/202/204 không phải chứng nhận end-to-end deletion.** Kết luận đúng phải gắn với **cấp độ và phạm vi**.

### 2.2. Ba câu hỏi tách biệt

1. **Dữ liệu còn tồn tại ở đâu?** Trạng thái vật lý và logic của các bản gốc, bản dẫn xuất, phiên bản và backup.
2. **Ai còn đọc được?** Khả năng truy cập thông qua ứng dụng, API, object URL, admin console, search, cache hoặc recipient đã tải.
3. **Bằng chứng xác minh có mức độ nào?** Query/probe, provider evidence, audit events, restore test hay chỉ acknowledgment.

Đáp án “API trả 404” chỉ giải quyết một phần câu hỏi 2 trên một đường.

### 2.3. Không lẫn “xóa quyền” với “xóa dữ liệu”

Thu hồi quyền download có thể ngăn lượt đọc mới. Tuy nhiên dữ liệu có thể vẫn:

- Ở object gốc hoặc versions.
- Trong backup và snapshot.
- Trong file đối tác đã tải.
- Trong mailbox, screenshot hoặc cache.

**Access revocation** là biện pháp containment quan trọng nhưng không tự thay deletion/purge.

### 2.4. Không lẫn “xóa khỏi UI” với “xóa khỏi backend”

`deleted_at`, `is_active=false` hoặc filter `WHERE deleted_at IS NULL` làm record không xuất hiện trong UI, nhưng DB còn giữ dữ liệu. Có thể đây là thiết kế đúng nếu cần retention/restore có điều kiện; phải gọi là **soft/logical delete**, không mô tả thành physical erase.

### 2.5. “Xóa hoàn toàn” cần định nghĩa ở chính sách

Một phát biểu kiểm chứng tốt:

> “Các bản ghi tài khoản thuộc phạm vi request R đã được purge khỏi primary store và các downstream stores thuộc inventory phiên bản v3; các API đã được kiểm tra không trả lại nội dung. Backup immutable chưa hết vòng đời vẫn đang được hạn quyền và chịu quy trình restore reconciliation. Vendor X đang xác nhận theo điều khoản đã phê duyệt.”

Không đủ:

> “Đã xóa vĩnh viễn ở mọi nơi.”

## 3. Loại bỏ gì: object, subject, purpose hay toàn tài khoản?

### 3.1. Đối tượng cần định nghĩa chính xác

Một yêu cầu có thể nhắm:

- Một user account.
- Một trường cụ thể (email/phone cũ).
- Một file hoặc attachment.
- Một record học tập sai.
- Một dataset đã hết mục đích.
- Một toàn bộ purpose/campaign.
- Một phiên bản dữ liệu.
- Một authorization grant hoặc signed URL.

Chỉ biết `user_id=123` thường chưa đủ để quyết định xóa mọi dữ liệu liên quan. Kết quả học tập có thể chịu nghĩa vụ lưu khác với marketing preference; cần policy và đúng authority.

### 3.2. Phạm vi có thể phân chia theo purpose

| Data product | Ví dụ | Quyết định xóa cần xem |
| --- | --- | --- |
| `learner_profile` | Email, phone, địa chỉ | Mục đích quản lý tài khoản, thời hạn và yêu cầu |
| `assessment_results` | Điểm, hồ sơ hoàn thành | Nghĩa vụ hồ sơ/giải quyết tranh chấp và quyền |
| `verification_documents` | Bản scan giấy tờ | Mục đích xác minh, retention, bản phụ |
| `notification_preferences` | Consent/opt-out | Hủy xử lý và bằng chứng compliance phù hợp |
| `support_tickets` | Nội dung hỗ trợ, screenshot | Case lifecycle, yêu cầu giữ evidence |
| `analytics_events` | IP/session/user refs | Pseudonymization/aggregate và retention |
| `audit_events` | Actor/action/result | Nghĩa vụ bảo vệ audit và dữ liệu cá nhân tối thiểu |
| `backups` | Snapshots qua các kỳ | Restore policy, rotation/expiry |
| `vendor_export` | Báo cáo chuyển đối tác | Contract, recipient, onward copies |

Các quyết định phụ thuộc pháp luật và nghĩa vụ áp dụng; **không có quy tắc một lần xóa là phải purge mọi loại record ngay lập tức**, cũng không được lấy lý do backup để giữ vô hạn mọi nguồn dữ liệu.

### 3.3. Xóa một phần và dữ liệu tham chiếu

Xóa email có thể vẫn giữ `learner_ref` vì mục đích hợp lệ khác. Nhưng nếu email đã copy vào `display_name`, support notes, event payload hoặc logs, các bản sao đó cần nằm trong scope. Việc chỉ update cột `email=NULL` không đủ để chứng minh **không còn cùng dữ liệu ở field khác**.

### 3.4. Tenant isolation và identity resolution

Lệnh xóa phải xác minh actor, tenant, subject/asset và purpose:

```text
DELETE tenant A learner L-101
  != DELETE every record with external-id "L-101" in all tenants
```

Không dùng email thô từ query string làm khóa duy nhất nếu có thay đổi, alias hoặc nhiều accounts. Cần stable internal reference với data lineage, nhưng **stable identifier phục vụ điều phối xóa cũng là dữ liệu có thể liên kết**, phải bảo vệ.

### 3.5. Các trạng thái conflict cần kiểm soát

- Request yêu cầu xóa tài liệu đang có preservation hold.
- Một bản ghi thuộc hai purposes với thời hạn khác nhau.
- Một actor không được quyền xóa hồ sơ người khác.
- Vendor không có delete API hoặc gửi ack chậm.
- Dữ liệu đã được tổng hợp/được đánh giá anonymized.
- Một bằng chứng audit bắt buộc lưu trong thời hạn.

Đừng “xóa tất” hay “giữ tất” bằng default. Ghi **disposition** từng data category/asset và người có thẩm quyền quyết định.

## 4. Dữ liệu gốc và các bản sao: dựng deletion graph

### 4.1. Data lineage cho một học viên

```mermaid
flowchart LR
    API["Learning app"]
    DB[("Primary PostgreSQL")]
    OBJ[("Document object store")]
    EVT["Outbox / event bus"]
    WH[("Analytics warehouse")]
    SEARCH[("Search / RAG index")]
    CACHE[("Redis / CDN preview")]
    LOG[("Audit, app logs, APM")]
    BAK[("Snapshots / DR")]
    VENDOR["Email / vendor / partner"]
    API --> DB
    API --> OBJ
    DB --> EVT --> WH
    EVT --> SEARCH
    API --> CACHE
    API --> LOG
    DB --> BAK
    OBJ --> BAK
    API --> VENDOR
```

Sơ đồ là ví dụ; quan hệ thực tế phụ thuộc kiến trúc. Một hệ thống có thể thêm mobile cache, workstation download, BI extracts, local notebook, third-party webhook, backups hoặc preview files.

### 4.2. Lập inventory theo data asset, không chỉ tên database

| Trường metadata | Dùng để |
| --- | --- |
| `asset_ref` | Định danh nguồn hoặc bản dẫn xuất |
| `source_ref` / `lineage_ref` | Truy vết xuất xứ |
| `tenant_ref` / `subject_ref` | Phạm vi thực thi có kiểm soát |
| `data_category`, `classification` | Chọn policy và mức xác minh |
| `processing_purpose_ref` | Xóa khi hết mục đích, exceptions |
| `store_ref` / `region_ref` | Kho/vị trí chịu trách nhiệm |
| `object_version_ref` | Xử lý object versions |
| `retention_policy_ref` | Lịch giữ/xóa áp dụng |
| `hold_ref` | Có hạn chế xóa hợp lệ không |
| `deletion_capability` | API xóa, purge batch, TTL, key revocation... |
| `owner_ref` | Ai xác nhận implementation |
| `verification_method` | Query, probe, evidence, restore check |
| `last_observed_at` | Độ mới của inventory |

Không đưa raw email hoặc số giấy tờ vào dashboard inventory nếu không cần; reference và metadata vẫn cần quyền và retention.

### 4.3. Bản dẫn xuất và thay định dạng

Một file chứng từ PDF có thể sinh:

- Thumbnail JPEG/PNG.
- OCR text.
- Search snippet.
- Vector embedding và chunk.
- ZIP export.
- Email attachment.
- Download trong trình duyệt/mobile.

**Xóa file gốc không tự xóa các bản dẫn xuất.** Lineage phải ghi ít nhất chặng do tổ chức kiểm soát và external transfer có thể xác định.

### 4.4. Xóa dữ liệu đã được tổng hợp

Một public report chỉ chứa `completed_count` theo khóa/kỳ có thể không còn liên kết được với cá nhân theo đánh giá thích hợp, nhưng:

- Cần xem mức độ khử định danh/threat model thực tế.
- Nhóm nhỏ hoặc các bản báo cáo chồng lấn có thể làm lộ membership.
- Không thay đổi count tùy tiện nếu nghĩa vụ về báo cáo chính xác vẫn tồn tại.
- Có thể phải cập nhật báo cáo khi nguồn bị sửa hoặc record không còn hợp lệ theo business rules.

Không tự kết luận mọi aggregate cần xóa theo subject hoặc mọi aggregate đều vĩnh viễn vô danh.

### 4.5. Bản sao không thể kiểm soát trực tiếp

Đối tác từng tải một file có thể giữ bản trên thiết bị riêng. Tổ chức có thể có hợp đồng, yêu cầu xác nhận, hạn truy cập hoặc nghĩa vụ phối hợp, nhưng **không có kỹ thuật đơn giản nào chứng minh tất cả bản sao bên ngoài đã bị tiêu hủy**. Ghi rõ `EXTERNAL_CONFIRMATION_PENDING` hoặc giới hạn kiểm chứng.

## 5. Các hình thức xóa và ý nghĩa xác minh

### 5.1. Logical/soft delete

```sql
UPDATE learner_profile
SET deleted_at = NOW(),
    processing_state = 'DELETION_PENDING'
WHERE tenant_id = :verified_tenant_id
  AND learner_ref = :verified_learner_ref
  AND deleted_at IS NULL;
```

Điều này có thể phục vụ ngăn sử dụng ngay lập tức, nhưng bytes vẫn tồn tại trong DB. Read models, caches và event consumers phải tôn trọng trạng thái; không ghi `PHYSICALLY_DELETED` chỉ vì update thành công.

### 5.2. Hard delete

```sql
DELETE FROM learner_profile
WHERE tenant_id = :verified_tenant_id
  AND learner_ref = :verified_learner_ref;
```

Lệnh minh họa **không được thực thi trên production** chỉ từ bài học này. Trong MVCC database như PostgreSQL, xóa hàng làm nó không còn hiển thị theo ngữ nghĩa transaction/query, nhưng tuple và bytes có thể tồn tại tạm trong pages/WAL, replicas, storage snapshots hoặc backups. **SQL DELETE không phải secure erase vật lý.**

### 5.3. Purge và lifecycle expiry

`PURGE` thường diễn đạt việc loại bỏ có kiểm soát khỏi một kho, có thể gồm nhiều versions/derivatives. Một TTL scheduler xóa bản ghi hết hạn là **cơ chế thực thi**, vẫn cần:

- Deadline/retention rule.
- Liveness/queue execution.
- Handling backlog và errors.
- Xác minh dữ liệu không còn accessible/retained quá phạm vi.
- Evidence của outcome.

Đồng hồ `expires_at` tự trôi qua không chứng minh garbage collector hoặc object lifecycle đã xử lý.

### 5.4. Secure erase và media sanitization

Khi cần tiêu hủy dữ liệu trên thiết bị lưu trữ, có thể cần phương pháp sanitize được kiểm chứng theo loại media và rủi ro. Với SSD/flash, overwrite một file có thể không chạm mọi physical blocks do wear leveling/snapshots. Quy trình cần dựa trên thiết bị, hệ điều hành, storage provider và tiêu chuẩn sanitization được áp dụng, thay vì cho rằng một lệnh xóa file bảo đảm mọi bit không còn.

### 5.5. Cryptographic erasure

**Cryptographic erasure (crypto-erasure)** nhằm làm dữ liệu mã hóa không thể giải mã bằng cách hủy khóa phù hợp, dưới các giả định đã kiểm chứng. Chỉ có ý nghĩa mạnh khi:

1. Dữ liệu được mã hóa đúng bằng khóa thích hợp.
2. Không còn plaintext copies nằm ngoài phạm vi khóa.
3. Không còn các bản sao khóa có thể khôi phục từ vault, backup hoặc cache.
4. Key scope không quá rộng khiến hủy khóa phá dữ liệu cần giữ.
5. Hệ thống đã kiểm tra key destruction và tính khả dụng của decryption thực tế theo phương pháp an toàn.

**Xóa key ID trong metadata không chứng minh key material đã bị tiêu hủy.** Crypto-erasure thường là một phương án kỹ thuật cho một số storage/backup; không tự chứng minh toàn bộ data lifecycle đã xóa.

### 5.6. Revoke token/link không thay purge

Một signed URL bị thu hồi/hết hạn làm giảm khả năng đọc trong tương lai theo provider semantics, nhưng origin object, CDN cache và bản đã tải có thể còn. Phân biệt `ACCESS_REVOKED` với `CONTENT_PURGED` và `OUTSIDE_COPIES_UNKNOWN`.

### 5.7. De-identification hoặc anonymization không đồng nghĩa xóa

Ẩn/loại identifiers có thể giảm rủi ro sử dụng của dataset, nhưng:

- Vẫn có khả năng tái nhận diện qua quasi-identifiers.
- Original source có thể còn.
- Mapping/token vault còn.
- Dữ liệu đã được xử lý theo mục đích khác.

Chỉ ghi trạng thái `ANONYMIZED_FOR_SCOPE` sau một assessment có căn cứ, không coi nó mặc nhiên đáp ứng mọi deletion obligation.

## 6. Retention, hold và các trường hợp không được xóa ngay

### 6.1. Không có “xóa luôn” là câu trả lời cho mọi request

Một record điểm/chứng chỉ có thể cần lưu theo nghĩa vụ hồ sơ; một security event có thể đang thuộc investigation/preservation hold; một dữ liệu marketing không còn purpose có thể cần xóa sớm hơn. Phải đánh giá:

- Mục đích thu thập/xử lý và khi nào kết thúc.
- Retention policy đã được phê duyệt.
- Quyền/yêu cầu xóa theo phạm vi pháp luật/hợp đồng áp dụng.
- Nghĩa vụ bảo quản hoặc tranh chấp/kiểm toán.
- Độ nhạy cảm của dữ liệu và nhu cầu lưu bằng chứng tối thiểu.

**Không tự đặt số ngày pháp lý chung** trong hệ thống; owner/legal/privacy cần xác định dựa trên quy định/thỏa thuận cụ thể.

### 6.2. Hold là exception có scope

```yaml
deletion_hold:
  hold_ref: HOLD-TEST-026
  asset_scope_ref: assessment-records-in-scope
  purpose_ref: approved-record-preservation
  authority_ref: designated-data-owner
  effective_at: "2026-11-30T00:00:00Z"
  review_due_at: "2026-12-15T00:00:00Z"
  status: ACTIVE
  handling:
    restrict_nonessential_processing: true
    prohibit_public_release: true
    allow_deletion_after_review_only: true
```

Ví dụ YAML không phải legal instrument. Người có quyền tạo/giải hold cần được phân tách và audit; không dùng “hold” vô hạn để giữ mọi PII mà thiếu căn cứ hoặc owner.

### 6.3. Retain vs restrict vs delete

Một request có thể dẫn đến:

| Data scope | Quyết định | Tình trạng cần xác minh |
| --- | --- | --- |
| Marketing preference | Delete/stop processing | Không tiếp tục campaign, copies theo policy |
| Account profile không còn purpose | Purge | Source và managed copies được xử lý |
| Assessment record có căn cứ giữ | Retain + restrict | Không bị dùng cho purpose khác; hold/expiry có owner |
| Security audit event cần bảo toàn | Retain minimal | Payload tối thiểu, access và expiry review |
| Anonymous aggregate đã đánh giá | Có thể giữ theo policy | Không còn identifiers/linkability vượt scope |
| External export | Request/contractual disposition | Confirmation và giới hạn kiểm chứng |

Một ticket có thể có kết quả **phân nhánh** thay vì một Boolean `deleted=true`.

### 6.4. Xóa từng bản sao phải tôn trọng retention riêng

Log/audit, backup và legal records có thể có thời hạn khác nhau. Nêu rõ danh mục nào:

- Đã purge.
- Đã hạn chế truy cập, chờ retention expiry.
- Đang bị hold hợp lệ.
- Đã bàn giao cho vendor để xử lý.
- Chưa quan sát được.

### 6.5. Không biến exception thành đường truy cập rộng

Một record được giữ vì legal hold không được tiếp tục dùng cho marketing hoặc analytics ngoài mục đích hợp lệ. Dùng purpose-based restrictions, least privilege, review và audit, không để “retained” đồng nghĩa “available to everyone”.

### 6.6. Yêu cầu xóa phải có kiểm tra thẩm quyền

Không cho người gọi nặc danh xóa record của người khác chỉ vì biết `email` hay `learner_ref`. Khi hỗ trợ yêu cầu của chủ thể dữ liệu, phải có xác minh danh tính/quyền đại diện theo chính sách nhưng **không thu thập thêm giấy tờ dư thừa không cần**.

## 7. Tính đúng đắn: consistency, race và phục hồi

### 7.1. Xóa phân tán là một workflow, không phải một lệnh

```mermaid
sequenceDiagram
    participant U as Authorized requester
    participant P as Deletion policy
    participant O as Orchestrator/outbox
    participant D as Primary DB
    participant S as Object/search/analytics stores
    participant V as Verifier
    U->>P: Request deletion (scope)
    P->>P: Resolve purpose/hold/authority
    P-->>O: Approved per-asset plan
    O->>D: Restrict/purge source
    D-->>O: DB stage result
    O->>S: Dispatch tombstone/delete for copies
    S-->>O: Per-store ack
    O->>V: Verify source/copies/paths
    V-->>O: Verified/partial/unknown + evidence
    O-->>U: Scoped status, exceptions and next actions
```

Các hệ thống thường không chia sẻ một transaction ACID từ DB đến Kafka, cache, cloud storage và vendor. Thiết kế cần state machine/reconciliation và chấp nhận trạng thái `PARTIAL` thay vì trả “tất cả xong” quá sớm.

### 7.2. Eventual consistency

Ngay sau delete, một replica/index/cache có thể còn dữ liệu trong thời gian nhất định. Verification phải nêu:

- Deadline/SLA theo policy.
- Những replicas/read paths cần thử.
- Cơ chế retry và backoff.
- Thời điểm kiểm tra cuối.
- Điều kiện để đánh dấu verified.
- Cách xử lý nếu quá deadline.

Không xem một lần probe quá sớm trả bản cũ là chứng minh xóa thất bại vĩnh viễn; cũng không chấp nhận vô hạn mọi stale read là “eventual consistency” mà không có time bound/owner.

### 7.3. Xóa và ghi đồng thời

Ví dụ:

1. Consumer A nhận tombstone xóa user L-101.
2. Một delayed event `ProfileUpdated(L-101)` đến sau.
3. Consumer B upsert profile và **tái tạo record đã xóa**.

Phòng tránh có thể dùng:

- Deletion epoch/generation/tombstone có retention đủ lâu.
- Event version và monotonic ordering rules.
- Kiểm tra active purpose/authorization trước upsert.
- Không dùng `last-write-wins` mù để hồi sinh dữ liệu.
- Reconciliation và negative tests cho out-of-order events.

**Tombstone không phải lúc nào cũng được giữ mãi**; cần retention hợp lệ và design chống resurrection khi tombstone hết hạn.

### 7.4. Backup restore có thể phục hồi dữ liệu cũ

Một database restore từ snapshot ngày trước có thể mang lại record đã purge sau đó. Quy trình restore phải:

1. Giữ môi trường restore trong vùng hạn chế/chưa mở serving.
2. Khôi phục dữ liệu trong phạm vi quyền.
3. Replay/reconcile deletion ledger/tombstones còn hiệu lực.
4. Áp policy retention/holds và access restrictions mới.
5. Kiểm tra các subject/asset đã xóa không sống lại.
6. Chỉ sau đó mới bật các endpoints phục vụ.

Không restore một snapshot cũ ra môi trường staging public rồi hy vọng batch deletion sẽ chạy sau.

### 7.5. Điều phối idempotent

Một delete event có thể được gửi nhiều lần do retry. Các handler nên có ngữ nghĩa **idempotent hoặc tương đương**: thực hiện lại không gây lỗi nghiêm trọng, không purge sai tenant, không tái phát hành dữ liệu. `already absent` có thể là kết quả hợp lệ nếu xác định đúng object/scope, nhưng cần phân biệt:

- Chưa bao giờ có dữ liệu.
- Đã xóa trước đó.
- Không đọc được do quyền lỗi.
- Sai vùng hoặc sai object key.

Không coi mọi `404` là “xóa thành công” nếu key/tenant/route chưa được xác minh.

### 7.6. Partial failure là trạng thái bình thường phải quản lý

Nếu primary DB đã purge nhưng data warehouse task timeout, case không được báo completed. Có thể là `PRIMARY_VERIFIED, WAREHOUSE_PENDING` với owner, next attempt và deadline. Nếu vendor không thể xác minh, ghi `EXTERNAL_UNKNOWN` thay vì “đã xóa theo yêu cầu”.

## 8. Bằng chứng của deletion verification

### 8.1. Evidence mạnh hơn một dòng log

Một lần kiểm chứng có thể gồm:

| Loại bằng chứng | Ví dụ | Giới hạn |
| --- | --- | --- |
| Command acknowledgment | DB/provider trả success | Không bao trùm copies/versions |
| Query postcondition | Scoped query không trả record | Có thể query sai tenant/table/replica |
| Object version enumeration | Không còn versions mục tiêu theo provider | Pagination/permissions/version semantics |
| Access probe | Authorized/anonymous read path không trả dữ liệu | Không chứng minh raw bytes đã bị purge |
| Cache/index query | Search/preview không trả snippet | Không bảo đảm mọi edge/cache/query variant |
| Event consumer receipt | Handler đã commit outcome | Handler có thể lỗi logic hoặc thiếu asset |
| Restore rehearsal | Snapshot restore áp deletion ledger đúng | Không chứng minh mọi backup vật lý đã xóa |
| Vendor confirmation | Có status/certificate/attestation được kiểm tra | Phụ thuộc scope, chất lượng evidence và thỏa thuận |
| Media/key sanitization evidence | KMS/device/provider reports | Phải xác minh assumptions/key copies |

### 8.2. Bốn điều kiện của evidence đủ dùng

1. **Target:** Đúng subject/asset, tenant, object version, store và dữ liệu cần xử lý?
2. **Action:** Đã thực hiện thao tác nào (purge/revoke/cryptographic erase/restrict)?
3. **Observation:** Postcondition nào đã được kiểm tra bằng phương pháp gì?
4. **Limitations:** Có bản sao/route/backup/provider nào chưa quan sát được?

Nếu thiếu một thành phần, không tự ghi `VERIFIED_ALL`.

### 8.3. Evidence không nên chứa dữ liệu phải xóa

Một audit event tốt ghi opaque refs, policy, actor/authority, store/capability, outcome, timestamps và verification refs. Không chép email đầy đủ, ảnh giấy tờ, điểm, signed URLs hoặc raw payload vào ticket để “chứng minh đã xóa”, vì như vậy tự tạo bản sao mới.

### 8.4. Kiểm chứng được lặp lại và có thời điểm

Một kết quả verified hôm nay không loại trừ ngày mai bị resurrection do restore/replay. Đối với flow có nguy cơ:

- Kiểm tra ngay sau delete.
- Kiểm tra sau propagation window.
- Kiểm tra định kỳ hoặc event-driven khi restore/reindex.
- Giữ deletion ledger/tombstones trong phạm vi cần và hợp lệ.

**Deletion verification không chỉ là snapshot; còn là bảo đảm không tái xuất hiện trong lifecycle đang kiểm soát.**

## 9. Xác minh trong relational database và PostgreSQL

### 9.1. Phạm vi dữ liệu có thể nằm ngoài một bảng

Một user account có thể xuất hiện trong:

- `learner_profile`, `course_enrollment`, `assessment_result`.
- `support_ticket`, `audit_event`, `notification_preference`.
- JSONB payload, free-text notes hoặc file refs.
- Materialized views và summary/read models.
- Partition tables, replicas, WAL, logical replication.
- CDC connectors, data warehouse, backups và snapshot clones.

Không được thực hiện `DELETE FROM learner_profile` rồi kết luận đã xóa mọi dữ liệu liên quan tới user. **Schema/inventory và purpose policy** quyết định coverage.

### 9.2. Xác minh postcondition bằng scoped query

```sql
-- Truy vấn minh họa; tên bảng/cột giả định.
-- Dùng tài khoản xác minh chỉ đọc trong phạm vi được duyệt.
SELECT COUNT(*) AS remaining_profiles
FROM learner_profile
WHERE tenant_id = :verified_tenant_id
  AND learner_ref = :verified_learner_ref;
```

Nếu count bằng 0, đó là bằng chứng **không còn rows khớp trong table và snapshot/connection đã truy vấn**. Phải kiểm tra các tables/data products khác, transaction visibility, database/read replica và paths. Không logging raw `learner_ref` vào audit rộng.

### 9.3. Kiểm tra transaction commit

Một transaction trả kết quả execute nhưng bị rollback không xóa record. Verification nên chạy **sau commit có xác nhận**, trên connection/snapshot mới và read route phù hợp. Với replica có lag, cần xác minh trạng thái replication đã bắt kịp hoặc retry theo deadline.

### 9.4. Cascade và foreign keys

`ON DELETE CASCADE` có thể xóa records liên quan nhưng cũng có thể xóa nhiều hơn business policy dự định; `ON DELETE RESTRICT` có thể chặn thao tác. Khi thiết kế:

- Chỉ định mapping giữa purpose và quan hệ tham chiếu.
- Kiểm tra số bản ghi/quan hệ dự kiến.
- Không dựa vào cascade mù với hồ sơ pháp lý cần giữ.
- Dùng deletion plan theo data category.
- Kiểm tra downstream materialized/denormalized copies.

Không khẳng định cascading đủ cho object storage hoặc broker; chúng nằm ngoài cùng transaction SQL.

### 9.5. MVCC, WAL và physical erasure

PostgreSQL sử dụng MVCC, nên một row bị xóa khỏi logical snapshot không có nghĩa bytes được overwrite ngay lập tức. Các vùng cần xem:

- Dead tuples trên heap/index.
- Write-ahead log.
- Replication slots và standby servers.
- Base backups, PITR archives.
- Snapshots ở tầng storage/hypervisor.
- Extracts/materialized views.

Các cơ chế vacuum, checkpoint, WAL retention có vai trò quản trị lưu trữ, **không phải cam kết secure erase theo từng record**. Việc xóa bytes vật lý có thể đòi hỏi chiến lược lưu trữ, key management và device lifecycle riêng.

### 9.6. Read replicas và nhiều cluster

Một `COUNT(*)=0` trên primary không chứng minh replica hoặc disaster recovery đã nhận thay đổi. Verification contract nên liệt kê:

```yaml
db_verification_scope:
  cluster_ref: grades-primary-prod
  tenant_ref: approved-scope-ref
  checks:
    - primary_committed_postcondition
    - read_replica_convergence
    - cdc_consumer_reconciliation
    - materialized_view_invalidation
  declared_out_of_scope:
    - immutable_backup_bytes_before_expiry
  backup_restore_policy_ref: deletion-replay-required
```

YAML là ví dụ, không phải schema PostgreSQL. `Declared out of scope` cần có owner, handling và đánh giá rủi ro; không dùng để âm thầm bỏ qua những bản sao đang hoạt động.

### 9.7. Xóa cột trong JSONB và dữ liệu tự do

Một bảng có `payload JSONB` có thể chứa email hoặc ID ở nhiều key, thậm chí chuỗi tự do. Nếu policy yêu cầu xóa một trường, phải xác định key paths/data contract và quét hợp lệ. Dùng search query phù hợp trong vùng restricted; tránh chạy pattern scan quá rộng gây ảnh hưởng hiệu năng hoặc log raw matches.

### 9.8. DB row count bằng 0 không đủ chứng minh đúng subject

Một truy vấn sử dụng tenant sai có thể trả 0 ngay cả khi dữ liệu mục tiêu còn. Cần bảo đảm:

- Identity mapping từ nguồn tin cậy.
- Tenant/subject scope đúng.
- Store/cluster/environment đúng.
- Deleted data category đúng.
- Permissions của verifier đủ để quan sát scope.

Nếu verifier bị Row-Level Security lọc mất rows, kết quả 0 có thể là **không thấy** chứ không phải **không tồn tại**. Thiết kế verification principal với quyền hợp lệ và rõ coverage, không cho một verifier thiếu quyền tự gắn `VERIFIED`.

## 10. Object storage, files và nhiều phiên bản

### 10.1. Object versioning thay đổi ý nghĩa “delete”

Trong một số object stores có versioning, thao tác xóa theo key có thể tạo delete marker hoặc làm phiên bản hiện tại không truy cập qua URL thông thường, trong khi versions cũ còn tồn tại. Một verification plan cần xem:

- Bucket/container/project.
- Object key **và version ID** nếu có.
- Delete markers và non-current versions.
- Replicas/cross-region replication.
- Legal/object lock, retention controls.
- Access points và alternate URLs.
- Thumbnail/OCR/conversion copies.
- Backups/export bundles.

**HEAD/GET trả 404 cho key hiện tại chưa chứng minh tất cả versions đã purge.** Tùy provider/versioning và policy, cần enumerate và xử lý theo capability thích hợp.

### 10.2. Không đoán từ status code

`403 Forbidden` có thể là permission denied; một số provider có thể dùng 403 thay vì 404 để tránh tiết lộ sự tồn tại object. Tương tự, `404 Not Found` có thể do key sai, region sai hoặc route khác. Verification cần:

- Đúng object identity và API semantics.
- Principal có quyền quan sát phù hợp.
- Đúng version/region/container.
- Đã xử lý pagination và continuation tokens.
- Không nhầm lỗi auth/timeout với kết quả absent.

`INCONCLUSIVE` là kết quả hợp lệ khi không thể quan sát đầy đủ.

### 10.3. Deletion manifest cho object

```yaml
object_deletion_manifest:
  deletion_case_ref: DEL-TEST-2026-041
  dataset_ref: verification-documents
  tenant_scope_ref: verified-tenant
  subject_scope_ref: opaque-subject
  objects:
    - asset_ref: verification-original-ref
      store_ref: restricted-document-store
      version_refs:
        - v-current
        - v-older
      required_postconditions:
        - inaccessible_by_approved_read_paths
        - targeted_versions_absent_or_valid_hold
        - replicas_reconciled
    - asset_ref: verification-thumbnail-ref
      store_ref: restricted-previews
      required_postconditions:
        - preview_absent
  manifest_state: EXECUTION_PENDING
```

Không chứa full signed URL, raw object bytes hoặc ID giấy tờ ở manifest. Các version refs là placeholder; trên thực tế cần binding với source/catalog và quyền.

### 10.4. File system và snapshots

Xóa file bằng API trên máy chủ có thể:

- Gỡ directory entry nhưng còn open file handles.
- Để bản trong trash/recycle bin.
- Giữ dữ liệu trong snapshots hoặc backup.
- Để bản tạm trong app/workspace hoặc download folder.
- Để nội dung trong RAM/pagefile/core dumps.

Mức xác minh cần tương ứng threat model và loại file/media. Nếu cần media sanitization, dùng cơ chế được đánh giá với thiết bị/provider cụ thể, không dùng đơn giản `rm` hoặc `Delete-Item` như chứng cứ xóa vật lý an toàn.

### 10.5. Object lock và retention

Object có thể đang chịu immutability/object lock hợp lệ. Deletion job phải:

1. Nhận diện trạng thái này.
2. Xác minh authority của hold/retention.
3. Không lách compliance control bằng quyền quản trị trái quy trình.
4. Đặt trạng thái `DEFERRED_UNTIL_RETENTION` hoặc `HOLD_ACTIVE`.
5. Hạn chế truy cập/mục đích xử lý nếu cần.
6. Lên lịch re-evaluation và có bằng chứng sau hết hạn.

“Không xóa được” không được im lặng bỏ qua; cũng không tự hạ retention để hoàn tất ticket.

### 10.6. Cryptographic erasure và key scope

Nếu backup được mã hóa bằng một key chung của cả cohort, hủy key để xóa một học viên có thể phá dữ liệu của hàng nghìn người khác. Key granularity và lifecycle phải được thiết kế trước. Đối với envelope encryption, cần xác minh data keys/wrapped keys, plaintext copies, replicas và key backups; không hứa xóa một KMS alias là đủ.

## 11. Cache, CDN, browser và link chia sẻ

### 11.1. Cache có thể phục vụ dữ liệu đã xóa ở origin

Các lớp cache có thể gồm:

- Application in-memory.
- Redis/Memcached hoặc distributed cache.
- API gateway/proxy cache.
- CDN edge/preview/image conversion.
- Browser HTTP cache/service worker.
- Mobile offline cache.
- BI query cache.

Một request tới origin trả 404 trong khi CDN còn bản cũ là **deletion verification chưa hoàn tất ở download path đó**.

### 11.2. Thiết kế cache invalidation

Khi xóa nguồn:

1. Xác định cache keys theo subject/asset/version/tenant.
2. Invalidate/expire keys ở các layers có kiểm soát.
3. Chặn cache repopulation từ stale events/replicas.
4. Kiểm tra read bằng đúng audience và các key variants.
5. Nếu CDN, xác định purge/invalidation status và edge coverage.
6. Theo dõi remaining TTL/propagation window.

Không giả định xóa Redis key chính làm xóa local caches trong mọi service instance.

### 11.3. CDN purge không thu hồi bản đã tải

Một CDN có thể xác nhận purge xong, nhưng browser/offline downloads, external mirrors và recipient devices không thuộc quyền kiểm soát trực tiếp. Kết luận chuẩn: **các cache/edge paths được kiểm tra không còn phục vụ nội dung**, không phải “Internet đã quên dữ liệu”.

### 11.4. Signed URL, link token và TTL

Thu hồi/hết hạn một signed URL làm giảm khả năng đọc theo semantics của provider. Nếu object vẫn còn, một link khác hoặc role khác có thể đọc. Vì vậy:

- Xóa/revoke resource access là một postcondition.
- Purge data bytes/versions là postcondition khác.
- External offline copies là một phạm vi khác.

Một link có bearer token không nên được đưa vào verification logs.

### 11.5. Browser storage và mobile clients

Nếu app dùng IndexedDB/localStorage/offline sync hoặc service worker cache, dữ liệu có thể còn trên thiết bị. App có thể phát lệnh xóa local profile/cache khi user logout/delete, nhưng **không thể xác minh tất cả thiết bị offline đã nhận lệnh**. Cần device sync semantics, revocation và công bố giới hạn của client-side deletion.

### 11.6. Trạng thái truy cập sau delete

```text
Primary DB postcondition: PASS
Object current key: INACCESSIBLE
Old object version: PENDING
CDN purge: ACCEPTED_NOT_VERIFIED
Mobile offline copy: OUTSIDE_DIRECT_CONTROL

Overall: PARTIAL_VERIFICATION
```

Đây là trạng thái mô phỏng để nhấn mạnh rằng mỗi đường cần verdict riêng.

## 12. Search indexes, analytics warehouse và RAG

### 12.1. Dữ liệu có thể tồn tại dưới hình thức khác

Một hồ sơ học viên có thể được phân tích thành:

- Search document với text và metadata.
- OCR chunks trong vector store.
- Embeddings từ ghi chú hỗ trợ.
- Data warehouse tables/partitions.
- BI extracts hoặc dashboard cache.
- Feature store, model checkpoints.
- Report CSV/PDF và file công bố.

Xóa row trong OLTP DB không thể tự suy ra những bản này đã biến mất.

### 12.2. Search index tombstone và query verification

Một delete request có thể được engine index xử lý bất đồng bộ. Cần xác minh:

- Index/document ID được resolve từ lineage.
- Delete event đã được consumer xử lý.
- Refresh/replica semantics của index.
- Search query không trả document/snippet trong phạm vi.
- Bản index cũ, aliases, snapshots và reindex pipelines.

Không chỉ tìm theo tên hoặc email sau delete; document có thể còn dưới pseudonym/metadata khác. Dùng internal asset refs trong protected verifier.

### 12.3. Vector index và embeddings

Embeddings có thể chứa thông tin liên kết hoặc suy luận từ nguồn. Nếu chính sách yêu cầu xóa nội dung của một support ticket:

- Xóa chunks/vector entries liên quan.
- Kiểm tra vector IDs được truy vết đúng.
- Xóa text cache, retrieval snippets và prompt/context logs theo scope.
- Chặn pipeline re-ingest từ source/backup đã xóa.
- Xem downstream model artifacts theo năng lực và nghĩa vụ.

Không giả định xóa văn bản gốc khỏi bucket đã xóa vector embedding hoặc các model weights từng train trên nó.

### 12.4. Data warehouse và incremental ETL

Warehouse có thể lưu:

- Bản tổng hợp có khả năng tái nhận diện.
- Historical partitions.
- Snapshot tables.
- CDC-based copies.
- Materialized views.
- Time-travel/retention.

Deletion job cần reconcile scope và policy với warehouse operator; nếu dữ liệu đã thực sự được anonymized và vẫn được giữ hợp lệ, ghi riêng quyết định này. Không áp `DELETE WHERE user_id = ...` cho một bảng đã aggregate nhưng không có user ID rồi mặc định đã xử lý.

### 12.5. Model weights và “unlearning”

Khi dữ liệu đã tham gia training, việc “xóa đóng góp” khỏi model không đơn giản như xóa một row. Tùy mô hình và quy định, có thể cần:

- Đánh giá ảnh hưởng và khả năng extraction/membership inference.
- Data unlearning technique được kiểm chứng cho use case.
- Retraining từ nguồn đã loại dữ liệu.
- Hạn chế/retire model artifact.
- Xử lý checkpoints, training logs, eval datasets.
- Ghi giới hạn kiểm chứng.

**Không khẳng định một cờ `unlearned=true` chứng minh model đã quên hoàn toàn từng record** nếu không có bằng chứng và tiêu chí chấp nhận phù hợp.

### 12.6. Public report và aggregate

Một bảng công bố đã qua đánh giá anonymization có thể không còn gắn cá nhân, nhưng vẫn cần đánh giá:

- Nhóm nhỏ và nguy cơ suy luận.
- Các bản công bố liên kỳ.
- Business correctness sau sửa/xóa nguồn.
- Mục đích và quyền công bố còn hiệu lực.

Không tự động xóa mọi thống kê khi một học viên yêu cầu xóa, cũng không mặc định mọi thống kê đều vô danh.

## 13. Events, message queues, CDC và outbox

### 13.1. Một event đã publish có thể nằm trong nhiều queue

Ví dụ luồng:

```mermaid
flowchart LR
    DB[("Primary DB")]
    OUT[("Outbox")]
    TOPIC["Kafka topic / event stream"]
    DW["Warehouse consumer"]
    IDX["Index consumer"]
    MAIL["Notification consumer"]
    DLQ[("Dead-letter queue")]
    DB --> OUT --> TOPIC
    TOPIC --> DW
    TOPIC --> IDX
    TOPIC --> MAIL
    TOPIC -.-> DLQ
```

Nếu delete event đã được outbox commit nhưng consumer index đang bị lỗi, một acknowledgment ở producer không chứng minh index đã xóa. Xác minh cần **per-consumer outcome**, không chỉ `eventPublished=true`.

### 13.2. Event payload tối thiểu

```json
{
  "eventType": "DataDeletionRequested",
  "deletionCaseRef": "DEL-TEST-2026-041",
  "tenantRef": "tenant-opaque",
  "subjectRef": "subject-opaque",
  "assetCategory": "LEARNER_CONTACT",
  "deletionEpoch": 42,
  "policyRef": "deletion-policy-v3",
  "requestedAt": "2026-11-30T08:00:00Z"
}
```

Tất cả refs/giá trị là ví dụ. Không đưa full profile, email, điểm, token, PDF hoặc “record before delete” vào deletion event. Refs vẫn phải có bảo vệ IAM/retention.

### 13.3. Idempotency và ordering

Trong hệ thống at-least-once:

- Cùng event có thể tới nhiều lần.
- Các events từ producers khác nhau có thể đến không cùng thứ tự.
- Consumer có thể thành công rồi lỗi khi ghi acknowledgment.
- DLQ có thể giữ payload ngoài retention nếu không quản trị.

Giải pháp có thể gồm deterministic `deletionCaseRef + assetRef + epoch`, monotonic version checks và idempotent handlers. Khi event cũ `ProfileCreated` tới sau `DataDeleted`, hệ thống không được tự upsert dữ liệu lại nếu epoch/authorization không cho phép.

### 13.4. Không dùng tombstone sai lifecycle

Kafka compaction tombstone và ứng dụng deletion ledger là hai khái niệm khác nhau:

- Kafka tombstone có semantics và retention riêng của broker.
- Deletion ledger lưu trạng thái nghiệp vụ, phạm vi và evidence.
- Một consumer có thể lỡ event khi offline quá lâu.
- Một source snapshot re-import có thể phát sinh record cũ.

Cần reconciliation trong restore/new consumer bootstrap và quản lý tombstone retention phù hợp.

### 13.5. DLQ và retry payload

Một DLQ có thể lưu nguyên message cũ chứa PII. Nếu gỡ người học khỏi DB nhưng DLQ bị xử lý lại ngày sau, payload có thể tái nhập dữ liệu. Cần:

1. Inventory DLQ/retry stores.
2. Không copy raw payload trong deletion events.
3. Có TTL và policy cho events cũ.
4. Chặn replay khi tombstone/deletion epoch đã có.
5. Kiểm tra restored queues và archived topics.

### 13.6. Xác minh receipt vs postcondition

`ConsumerProcessedDeletion` chỉ là một tín hiệu. Mạnh hơn là **consumer kiểm tra store của mình không còn dữ liệu đúng scope**, có event/correlation ID và verification method. Đối với warehouse/search, thường cần một bước probe sau refresh/commit.

## 14. Logs, audit evidence và quyền được giữ bằng chứng

### 14.1. Xóa có thể xung đột với audit integrity

Một hệ thống audit có thể cần lưu **ai yêu cầu xóa, theo policy nào, action và kết quả** để giải trình. Nhưng audit không cần copy toàn email hoặc chứng từ cần xóa. Phân biệt:

- **Event metadata:** opaque refs, timestamps, policy, outcome.
- **Raw payload:** PII/documents/tokens, chỉ giữ khi có mục đích và thẩm quyền rõ.
- **Protected incident evidence:** phạm vi có hold/review.
- **Operational logs:** retention ngắn và hạn raw fields.

### 14.2. Safe audit event

```json
{
  "eventType": "deletion_verification_completed",
  "deletionCaseRef": "DEL-TEST-2026-041",
  "tenantScopeRef": "TENANT-OPAQUE",
  "assetScopeRef": "LEARNER-CONTACT-CATEGORY",
  "policyRef": "deletion-policy-v3",
  "verificationPlanRef": "VER-PLAN-v2",
  "verifiedStages": [
    "PRIMARY_DB",
    "SEARCH_INDEX",
    "ACTIVE_CACHE"
  ],
  "unresolvedStages": [
    "THIRD_PARTY_CONFIRMATION"
  ],
  "overallState": "PARTIAL_VERIFICATION",
  "verifiedAt": "2026-11-30T09:00:00Z"
}
```

Event này chỉ là ví dụ. Không dùng `COMPLETED` khi còn unresolved stages bắt buộc.

### 14.3. Immutable audit và dữ liệu cá nhân

“Audit log immutable” không tự cho phép ghi PII vô hạn. Thiết kế cần data minimization ngay từ khi tạo event, phân quyền, mã hóa, retention theo policy và điều kiện hold. Khi có yêu cầu xóa, xem những raw fields đã lọt vào log, khả năng xử lý và giới hạn công nghệ thay vì giả định mọi log có thể purge từng event ngay.

### 14.4. Tránh vòng lặp tự tạo PII mới

Một verifier có thể quét record rồi lưu screenshot “sau xóa” hoặc in matched values vào CI log để chứng minh. Việc này có nguy cơ tạo bản sao phải tiếp tục xóa. Dùng **boolean/count/postcondition và encrypted protected evidence refs** với phạm vi tối thiểu.

### 14.5. Bằng chứng chống sửa phải tương xứng

Evidence có thể cần integrity protection (append-only log, signed status, hash-chain hoặc tương đương) để chống việc người vận hành sửa kết quả sau này. Nhưng hash/reference của một tài sản nhạy cảm không mặc nhiên vô danh; cần access và retention.

## 15. Backup, disaster recovery và định nghĩa khả năng phục hồi

### 15.1. Vì sao backup khó xóa theo từng subject?

Backup thường là snapshot lớn hoặc immutable object được giữ theo chính sách. Xóa một record trong snapshot có thể không khả thi mà không thay toàn snapshot, gây rủi ro integrity/restore. Các cách kiểm soát có thể gồm:

- Giới hạn quyền truy cập backup, phân vùng, encryption.
- Lifecycle expiry có kiểm chứng.
- Restore-time deletion ledger reconciliation.
- Tách khóa/crypto-erasure khi architecture cho phép.
- Không dùng backup để tiếp tục business processing ngoài purpose.

Không hứa xóa ngay mọi physical backup copy nếu hệ thống không hỗ trợ; cần quyết định có thẩm quyền và thông tin trung thực về lịch xử lý.

### 15.2. Restore-time reconciliation

```mermaid
flowchart TD
    B["Restore approved backup into isolated environment"]
    C["Load authoritative deletion ledger + holds"]
    D["Reapply post-backup deletion/tombstones"]
    E["Reconcile active source and derivatives"]
    F["Verify deleted subjects are absent or restricted"]
    G{"All required checks passed?"}
    H["Open serving with controlled cutover"]
    I["Keep isolated, investigate and retry"]
    B --> C --> D --> E --> F --> G
    G -->|"Yes"| H
    G -->|"No / unknown"| I
```

Tình huống thực tế còn liên quan backup của chính deletion ledger, đồng hồ/epochs, phục hồi key, legal holds và data contracts. Không để backup có phiên bản ledger quá cũ làm mất những yêu cầu xóa đã được phê duyệt sau thời điểm backup.

### 15.3. Kiểm thử restore bằng dữ liệu synthetic

1. Tạo subject giả `SYNTH-L-101` trong môi trường thử.
2. Tạo snapshot trước khi delete.
3. Thực hiện delete event/ledger update.
4. Restore snapshot trong vùng cô lập.
5. Replay deletion ledger.
6. Xác minh active records và routes không còn subject giả.
7. Xác minh records không liên quan vẫn đúng.
8. Ghi evidence về scope và giới hạn bài test.

Không chạy thử nghiệm này bằng dữ liệu production ngoài quyền; không mở restore snapshot công khai.

### 15.4. Backup expiry không có nghĩa tiêu hủy vật lý tức thì

Provider có thể xử lý deletion theo lịch, replication và media lifecycle. Cần đánh giá **cam kết/dịch vụ/bằng chứng** của provider, không suy diễn từ cờ `expired=true` rằng mọi disk block đã bị overwrite ngay.

### 15.5. Crypto-erasure của backup

Nếu thiết kế dùng per-dataset/per-tenant keys, key destruction có thể tạo phương án giảm khả năng đọc mạnh mà không rewrite snapshot. Nhưng phải kiểm chứng **không còn key copies và plaintext copies**, phạm vi key đúng, cùng điều kiện lưu giữ cần thiết. Không coi đây là câu trả lời chung cho mọi retention/hold.

### 15.6. Backup không được dùng như bản nguồn ngầm

Một team không nên trích hồ sơ cũ từ backup để chạy analytics/marketing sau khi active data đã xóa đúng policy. Backup cần purpose hẹp: resilience/recovery; mọi restore phải có access/reconciliation guardrails.

## 16. External vendors, partners và dữ liệu đã bàn giao

### 16.1. Bên nhận có thể có lifecycle riêng

Một nền tảng có thể chia sẻ dữ liệu với:

- Email/SMS provider.
- CRM/helpdesk SaaS.
- Identity verification vendor.
- Analytics/monitoring provider.
- Payment/invoicing providers theo purpose.
- Đối tác đào tạo/kiểm định.
- Cloud storage và backup vendors.
- Người nhận đã tải file trong portal.

Không có một API `DELETE /account` của ứng dụng nội bộ nào tự xóa các bản sao này nếu không có integration, contract và nghĩa vụ xử lý thích hợp.

### 16.2. Data processor vs độc lập xử lý dữ liệu

Trách nhiệm xóa và mức chứng nhận phụ thuộc **vai trò pháp lý, hợp đồng và mục đích sử dụng** thực tế của bên nhận. Không tự suy tất cả vendors đều phải thực hiện một lệnh delete giống nhau. Xác định:

1. Dữ liệu nào đã chuyển.
2. Chủ thể và scope có thể đối chiếu.
3. Mục đích và thời hạn của vendor.
4. API hoặc kênh yêu cầu xóa.
5. Nội dung acknowledgment.
6. SLA/khả năng xác minh và escalation.
7. Backups và onward transfer theo thỏa thuận.

### 16.3. Vendor deletion confirmation

```yaml
external_deletion_confirmation:
  case_ref: DEL-TEST-2026-041
  processor_ref: approved-notification-vendor
  exported_dataset_ref: notification-contact-export
  requested_subject_scope_ref: opaque-subject
  requested_action: DELETE_OR_RESTRICT_PER_AGREEMENT
  request_submitted_at: "2026-11-30T09:00:00Z"
  provider_ticket_ref: VENDOR-CASE-TEST-017
  acknowledgement_state: ACCEPTED
  verification_state: AWAITING_SCOPE_CONFIRMATION
  stated_limitations:
    - backup_retention_subject_to_contract
  owner_ref: vendor-data-governance-owner
```

Không gắn `VERIFIED_VENDOR_DELETION` khi provider chỉ xác nhận đã nhận email. Một attestation cần đánh giá **scope, nội dung, người có thẩm quyền, ngày và giới hạn**, không lấy số ticket làm bằng chứng tuyệt đối.

### 16.4. Downstream transfers

Nếu vendor đã chuyển dữ liệu cho subprocessor, phải xem contractual data flow và cơ chế yêu cầu xử lý tiếp theo. Không tự đưa dữ liệu cho vendor mới để “scan xem đã xóa chưa”, vì điều đó là một transfer mới cần authority.

### 16.5. Bản đã tải khỏi phạm vi kiểm soát

Với đối tác độc lập hoặc end user đã tải bản sao, không có biện pháp kỹ thuật phổ quát buộc một thiết bị bất kỳ xóa sạch dữ liệu. Có thể:

- Thu hồi link và permission cho access mới.
- Yêu cầu/xác nhận xử lý theo hợp đồng khi thích hợp.
- Đánh giá log và bản phân phối đã biết.
- Ghi residual copies/assumptions.
- Bảo vệ source và ngăn share tiếp trong phạm vi kiểm soát.

Không báo “100% all external copies deleted” khi không có căn cứ.

## 17. State machine: từ yêu cầu đến verified completion

### 17.1. Không dùng một Boolean

Một biến `deleted=true` không biểu đạt được:

- Đã phê duyệt nhưng chưa chạy.
- Một hệ thống thành công, hệ thống khác thất bại.
- Có legal hold hợp lệ.
- Backup chờ expiry.
- Vendor chưa gửi xác nhận.
- Trạng thái kiểm chứng không xác định.

Cần một **workflow per store/asset** và một **overall state** được tính từ các điều kiện rõ ràng.

### 17.2. State machine đề xuất

```mermaid
flowchart TD
    R["REQUEST_RECEIVED"]
    S["SCOPE_RESOLVING"]
    P["POLICY_REVIEW"]
    A["AUTHORIZED"]
    H["ON_HOLD / RESTRICTED"]
    D["DELETE_IN_PROGRESS"]
    V["VERIFICATION_IN_PROGRESS"]
    C["VERIFIED_WITHIN_SCOPE"]
    PART["PARTIAL / RETRY / ESCALATE"]
    DENY["DENIED_WITH_REASON"]
    R --> S --> P
    P -->|"Approved"| A --> D --> V
    P -->|"Retention/hold"| H
    P -->|"Unauthorized"| DENY
    V -->|"All required postconditions pass"| C
    V -->|"Unresolved"| PART --> D
    H -->|"Hold ends and re-evaluated"| P
```

Đây là state machine khái niệm. Nếu mixed disposition (xóa một số categories, giữ hợp lệ các categories khác), case có thể có verdict `VERIFIED_FOR_APPROVED_DELETION_SCOPE_WITH_EXCEPTIONS`, với exceptions **được chấp thuận, có owner, expiry/review**; không làm mất tính minh bạch.

### 17.3. Per-target state

```text
deletionCaseRef: DEL-TEST-2026-041

primary-db:
  action: PURGE
  state: VERIFIED

object-original:
  action: DELETE_ALL_TARGETED_VERSIONS
  state: VERIFIED

search-index:
  action: DELETE_DERIVED_DOCUMENTS
  state: RECHECK_AFTER_REFRESH

warehouse:
  action: PURGE_OR_RECONCILE
  state: RETRY_PENDING

immutable-backup:
  action: RETAIN_RESTRICTED_UNTIL_EXPIRY
  state: APPROVED_EXCEPTION_RESTORE_RECONCILIATION_REQUIRED

external-vendor:
  action: REQUEST_DELETION
  state: CONFIRMATION_PENDING
```

Không được cộng tất cả thành “COMPLETED” nếu mandatory target còn pending, trừ khi policy được duyệt xác định rõ disposition và kết luận chỉ cho một subset.

### 17.4. Monotonic state và stale acknowledgments

Nếu deletion case epoch mới hơn đã có, một ack cũ không được overwrite kết quả mới. State transitions cần:

- Version/epoch.
- Valid transitions.
- Actor authority.
- Idempotency.
- Timestamps.
- Immutable evidence link.

Một retry sau timeout không được xóa nhầm dữ liệu mới được thu thập hợp lệ trong một subject scope khác; phải xem data purpose/generation và chính sách thực.

### 17.5. Điều kiện đóng case

Một case có thể đóng khi:

1. Yêu cầu và identity/scope được xác minh.
2. Disposition của mọi target bắt buộc rõ.
3. Mandatory deletes đã thực thi và postconditions pass.
4. Exceptions giữ dữ liệu có authority và deadline/review.
5. Vendor/copies chưa chứng minh được ghi đúng giới hạn.
6. Restore/anti-resurrection controls đã kiểm tra theo phạm vi.
7. Evidence có thể audit và privacy-safe.
8. Người có thẩm quyền chấp nhận residual conditions/communicates đúng.

Không biến `closure` thành bằng chứng không còn dữ liệu ngoài mọi storage.

## 18. Deletion verification plan và policy YAML

### 18.1. Plan tách từng loại target

```yaml
deletion_verification_plan:
  plan_ref: learner-deletion-verification-v3
  owner_ref: data-lifecycle-governance
  required_inputs:
    - verified_actor_or_authorized_request
    - trusted_subject_and_tenant_scope
    - approved_data_category_disposition
    - lineage_and_store_inventory_version
    - holds_and_retention_review
  targets:
    - target_ref: primary-profile
      store_type: relational_db
      action: PURGE_ELIGIBLE_ROWS
      expected_postconditions:
        - transaction_committed
        - subject_scoped_query_absent
        - replica_converged
    - target_ref: verification-documents
      store_type: versioned_object_storage
      action: DELETE_APPROVED_VERSIONS
      expected_postconditions:
        - current_and_target_versions_handled
        - preview_derivatives_handled
        - provider_object_state_verified
    - target_ref: search
      store_type: search_index
      action: REMOVE_INDEX_DOCUMENTS
      expected_postconditions:
        - index_refresh_processed
        - scoped_search_absent
    - target_ref: analytics
      store_type: data_warehouse
      action: RECONCILE_APPROVED_DISPOSITION
      expected_postconditions:
        - copy_scope_reconciled
        - derived_products_reviewed
    - target_ref: cached-paths
      store_type: cache_and_cdn
      action: INVALIDATE
      expected_postconditions:
        - managed_keys_and_paths_checked
    - target_ref: backups
      store_type: immutable_backup
      action: RESTRICT_AND_EXPIRE_BY_POLICY
      expected_postconditions:
        - backup_retention_documented
        - restore_replay_test_passed
  unknown_or_error_handling: PARTIAL_VERIFICATION
  evidence:
    raw_payload_capture: false
    per_target_verification_ref: true
    verification_scope_and_time: required
    manual_exception_owner: required
  anti_resurrection:
    deletion_epoch_required: true
    restore_reconciliation_required: true
```

Đây là **schema học tập**, không phải lệnh chạy tự động, không phải cấu hình Spring, Kubernetes hay cloud provider thực tế.

### 18.2. Định nghĩa postcondition trước khi chạy

Một kiểm thử xóa nên xác định expected outcome từ trước:

```text
Target: learner contact email in primary database
Precondition: scoped record exists (authorized verification)
Action: purge by approved policy
Postcondition: no matching live row in scope after commit
Additional: dependent read models/cache verified after propagation
Out of scope: immutable backups pending approved lifecycle
Evidence: query count, route result, timestamps, policy/version refs
```

Đừng đợi delete fail rồi mới đổi điều kiện để báo đã pass. Nếu có hold, define explicit exception trước dispatch.

### 18.3. Quản lý deadline

Mỗi target nên có deadline theo policy:

- Phát hiện/giải quyết scope.
- Ngăn xử lý tiếp nếu có yêu cầu.
- Primary deletion.
- Downstream convergence.
- Vendor confirmation.
- Backup expiry/reconciliation.
- Final review và communication.

Không lấy một deadline công khai làm ngưỡng mặc định cho mọi loại dữ liệu; cần xem pháp lý/hợp đồng/mục đích và năng lực hạ tầng.

### 18.4. Unknown không phải success

Nếu storage API timeout, verifier thiếu quyền, tài nguyên ở region không truy cập hoặc vendor không phản hồi, verdict nên là `UNKNOWN/RETRY/ESCALATE` theo policy. **Không biến lỗi kiểm thử thành count=0 hoặc status=DELETED**.

## 19. Mô hình dữ liệu cho deletion ledger và evidence

### 19.1. Vì sao cần ledger?

Một ledger tối thiểu giúp:

- Đối soát lệnh xóa qua nhiều hệ thống.
- Xác định deletion epoch để chống upsert từ event cũ.
- Rà soát incomplete targets và retries.
- Reconcile sau backup restore.
- Cung cấp evidence mà không cần lưu raw payload.
- Hạn chế việc operator báo success không có postcondition.

**Ledger cũng là một data asset nhạy cảm** nếu chứa subject reference hoặc liên hệ case, nên cần classification, access control, retention và data minimization riêng.

### 19.2. Schema PostgreSQL minh họa

```sql
-- Chỉ để đào tạo; không chạy trực tiếp trên production.
CREATE TABLE deletion_case (
    case_ref           VARCHAR(160) PRIMARY KEY,
    tenant_ref         VARCHAR(160) NOT NULL,
    subject_scope_ref  VARCHAR(160) NOT NULL,
    policy_ref         VARCHAR(160) NOT NULL,
    request_auth_ref   VARCHAR(160) NOT NULL,
    inventory_version  VARCHAR(100) NOT NULL,
    deletion_epoch     BIGINT NOT NULL,
    overall_state      VARCHAR(80) NOT NULL,
    requested_at       TIMESTAMPTZ NOT NULL,
    next_review_at     TIMESTAMPTZ,
    updated_at         TIMESTAMPTZ NOT NULL,
    revision           BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE deletion_target_state (
    case_ref          VARCHAR(160) NOT NULL
        REFERENCES deletion_case(case_ref),
    target_ref        VARCHAR(160) NOT NULL,
    store_ref         VARCHAR(160) NOT NULL,
    action_code       VARCHAR(80) NOT NULL,
    target_state      VARCHAR(80) NOT NULL,
    attempt_count     INTEGER NOT NULL DEFAULT 0,
    verification_ref  VARCHAR(160),
    required_by       TIMESTAMPTZ,
    verified_at       TIMESTAMPTZ,
    unresolved_reason VARCHAR(160),
    updated_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (case_ref, target_ref)
);

CREATE TABLE deletion_verification_evidence (
    evidence_ref       VARCHAR(160) PRIMARY KEY,
    case_ref           VARCHAR(160) NOT NULL,
    target_ref         VARCHAR(160) NOT NULL,
    verifier_ref       VARCHAR(160) NOT NULL,
    method_code        VARCHAR(80) NOT NULL,
    outcome            VARCHAR(80) NOT NULL,
    scope_version_ref  VARCHAR(160) NOT NULL,
    observed_at        TIMESTAMPTZ NOT NULL,
    limitations_code   VARCHAR(160),
    FOREIGN KEY (case_ref, target_ref)
        REFERENCES deletion_target_state(case_ref, target_ref)
);
```

Schema chưa bao gồm đầy đủ audit append-only, row-level security, tenant partitioning, index, event deduplication hay API; các refs cần **opaque/restricted**, không lưu direct PII vào primary keys nếu tránh được.

### 19.3. Tìm target chưa verified

```sql
SELECT
    t.case_ref,
    t.target_ref,
    t.store_ref,
    t.target_state,
    t.required_by,
    t.unresolved_reason
FROM deletion_target_state AS t
WHERE t.target_state NOT IN (
    'VERIFIED',
    'APPROVED_RETAINED_EXCEPTION'
)
ORDER BY t.required_by NULLS LAST;
```

Không xem mọi `APPROVED_RETAINED_EXCEPTION` như đã xóa; chỉ là disposition khác được duyệt. Dashboard cần phân loại riêng và có owner/review.

### 19.4. Tìm quá hạn

```sql
SELECT
    case_ref, target_ref, store_ref, target_state
FROM deletion_target_state
WHERE required_by < NOW()
  AND target_state NOT IN (
      'VERIFIED',
      'APPROVED_RETAINED_EXCEPTION'
  );
```

Query chỉ đúng nếu `required_by` được lập theo policy có authority. Khi NULL, phải có workflow xử lý thiếu deadline, không mặc định không có quá hạn.

### 19.5. Xác minh không thiếu target

Một nguy cơ lớn là ledger chỉ có DB và Redis vì không biết dữ liệu nằm ở warehouse. Cần **đối soát inventory-version plan với actual store graph**:

```text
requiredTargets = resolveFromTrustedDataLineage(caseScope, inventoryVersion)
recordedTargets = ledger.targetsFor(caseScope)
missingTargets = requiredTargets - recordedTargets

if missingTargets not empty:
    overallState = SCOPE_INCOMPLETE
    do not mark VERIFIED_WITHIN_SCOPE
```

Lưu ý một inventory stale có thể không biết bản sao mới; cần event/change review và coverage metrics, không xem `missingTargets=0` chứng minh inventory toàn diện.

### 19.6. Evidence integrity và quyền

Kiểm soát:

- Quyền ghi case/decision tách quyền xác minh.
- Không cho sửa evidence lịch sử tùy tiện.
- Audit khi đổi state/retention/exception.
- Hạn truy cập subject links.
- Không copy record đã xóa vào bằng chứng.
- Retention có lý do và nguồn điều chỉnh rõ.

## 20. Java/Spring Boot: orchestration và verification hợp lệ

### 20.1. Request model không được tự quyết định quyền

```java
package com.example.learning.deletion;

public record DeletionRequest(
        String subjectScopeRef,
        String requestedPurposeRef,
        String requestedDataCategory
) {}
```

`DeletionRequest` là ý định. Server phải xác minh requester/tenant từ authentication context, authority, legal/retention holds, data catalog và scope. Không nhận `isAuthorized=true`, `hold=false` từ browser.

### 20.2. Kết quả target đủ thông tin

```java
package com.example.learning.deletion;

import java.time.Instant;

public record DeletionTargetVerification(
        String targetRef,
        String storeRef,
        VerificationOutcome outcome,
        String methodCode,
        String evidenceRef,
        Instant observedAt,
        String limitationsCode
) {}
```

Enum có thể gồm `VERIFIED`, `PENDING`, `UNKNOWN`, `HOLD`, `FAILED`. Các types là domain design riêng; **không gộp empty data/result thành verified** khi verifier không đủ quyền.

### 20.3. Engine skeleton minh họa

```java
package com.example.learning.deletion;

import java.util.List;
import java.util.Objects;

public final class DeletionVerificationService {
    private final TrustedDeletionPolicy policy;
    private final DeletionInventory inventory;
    private final DeletionLedger ledger;
    private final List<StoreDeletionHandler> handlers;
    private final DeletionEvidenceVerifier verifier;

    public DeletionVerificationService(
            TrustedDeletionPolicy policy,
            DeletionInventory inventory,
            DeletionLedger ledger,
            List<StoreDeletionHandler> handlers,
            DeletionEvidenceVerifier verifier) {
        this.policy = Objects.requireNonNull(policy);
        this.inventory = Objects.requireNonNull(inventory);
        this.ledger = Objects.requireNonNull(ledger);
        this.handlers = List.copyOf(handlers);
        this.verifier = Objects.requireNonNull(verifier);
    }

    public DeletionCaseStatus start(
            String authenticatedActorRef,
            DeletionRequest request) {
        var disposition = policy.authorizeAndResolveDisposition(
                authenticatedActorRef, request);
        if (!disposition.isAuthorized()) {
            return DeletionCaseStatus.DENIED;
        }

        var plan = inventory.resolveTrustedTargetPlan(disposition);
        if (!plan.isComplete()) {
            return DeletionCaseStatus.SCOPE_INCOMPLETE;
        }

        var caseRef = ledger.beginOrResumeIdempotently(plan);
        for (var target : plan.targetActions()) {
            var handler = handlers.stream()
                    .filter(h -> h.supports(target))
                    .findFirst();
            if (handler.isEmpty()) {
                ledger.recordUnresolved(caseRef, target, "NO_HANDLER");
                continue;
            }
            try {
                handler.get().executeIdempotently(caseRef, target);
                var evidence = verifier.verifyPostcondition(
                        caseRef, target);
                ledger.recordVerification(caseRef, target, evidence);
            } catch (Exception ex) {
                ledger.recordRetryableFailure(caseRef, target,
                        "TARGET_EXECUTION_OR_VERIFY_FAILED");
            }
        }
        return ledger.deriveScopedStatusFromAllRequiredTargets(caseRef);
    }
}
```

Các interfaces/types và enums trong skeleton **chưa được cung cấp**, không thể copy chạy production trực tiếp. Trong hệ thống thật còn cần transactional outbox, bounded retries, resource locking, durable worker queue, backpressure, timeout, cancellation, policies cho legal hold và raw evidence, **không xử lý toàn bộ distributed delete đồng bộ trong HTTP request**.

### 20.4. Không log exception chứa raw data

Trong skeleton, `catch (Exception ex)` cố ý chỉ ghi reason code. Production cần error handling phân loại/triage mà không đưa raw payload/credentials vào logs. Không vì muốn debug mà chuyển `ex.getMessage()` hay raw object vào nơi lưu audit rộng.

### 20.5. Verified status không phụ thuộc HTTP API response

Controller có thể trả `202 Accepted` và một `caseRef` cho workflow async. Endpoint `GET /deletion-cases/{caseRef}` phải kiểm tra quyền requester và trả state/scope đã xử lý với thông tin tối thiểu; không gửi toàn các refs/bản sao nhạy cảm cho caller không có quyền.

### 20.6. Revalidation tại thời điểm mutation

Nếu hold, subject scope hoặc inventory đổi giữa lúc authorize và worker thực thi:

- Re-evaluate policy/epoch khi cần.
- Không purge asset đang chịu hold mới hợp lệ.
- Không phát hành dữ liệu hoặc tái nhập từ event cũ.
- Không dùng approval stale cho target mới.

**TOCTOU** không chỉ xảy ra khi share dữ liệu, mà còn khi xóa; một quyết định cũ có thể dẫn tới xóa sai record hoặc bỏ sót bản copy mới.

### 20.7. Sự khác nhau giữa “đã chạy xóa” và “đã verify”

Một handler xóa row nên trả execution acknowledgment, còn verifier có phương pháp riêng để quan sát postcondition. Tránh:

```java
// Sai về mặt bằng chứng:
boolean verified = deleteRepository.deleteById(id) != null;
```

Một repository method có thể trả void/count hoặc lỗi, và `deleteById` không tự chứng minh downstream copies. Hãy lưu trạng thái `EXECUTED` trước rồi `VERIFIED` chỉ sau probe đã định nghĩa.

## 21. Tự động hóa đối soát và chứng minh không tái tạo

### 21.1. Read-after-delete probes phải chọn đúng đường

Với một hồ sơ thuộc tenant A, có thể cần:

1. Query primary database sau commit.
2. Query read replica sau khi đạt điều kiện convergence.
3. Gọi application API với actor hợp lệ có quyền thử.
4. Gọi API với anonymous/tenant B để bảo đảm không còn đường lộ.
5. Query search/index bằng asset refs.
6. Kiểm tra object/download URL theo versions và quyền.
7. Kiểm tra CDN/cache variants.
8. Đối soát consumer state, DLQ, warehouse và vendor.

**Không dùng một tài khoản admin để kết luận user khác không thể đọc**; và không dùng user thường bị RLS chặn để kết luận data bytes đã được purge.

### 21.2. Định nghĩa các mức độ verification

| Level | Kết luận chính xác |
| --- | --- |
| L0 — `REQUESTED` | Đã tiếp nhận yêu cầu |
| L1 — `EXECUTION_ACK` | Có acknowledgment từ một thao tác |
| L2 — `STORE_POSTCONDITION` | Kho mục tiêu đạt postcondition theo verifier |
| L3 — `ACCESS_PATH_VERIFIED` | Những đường đọc được kiểm tra không phục vụ dữ liệu |
| L4 — `DOWNSTREAM_RECONCILED` | Các bản sao do tổ chức quản lý trong plan được xử lý |
| L5 — `RECOVERY_GUARDED` | Restore/replay không tái tạo dữ liệu trong các bài test đã định |
| E — `EXTERNAL_CONFIRMATION` | Vendor/recipient xác nhận trong phạm vi chứng cứ |

Các level là **taxonomy học tập**, không phải chuẩn ngành được công bố hay “điểm bảo đảm” tự động cộng dồn. Một operation có thể đạt L3 nhưng không đạt physical purge L2 cho backup đúng nghĩa, nên cần ghi **phương thức, target và hạn chế** thay vì gộp thành số duy nhất.

### 21.3. Negative test chống resurrection

```text
Given:
  tenant = SYNTH-TENANT-A
  subject = SYNTH-LEARNER-101
  original_profile_event_epoch = 17
  approved_deletion_epoch = 18

When:
  deletion event is processed
  then an old ProfileUpdated(epoch=17) is replayed

Then:
  no live learner profile is recreated
  no search index document is recreated
  no personal-data notification is sent
  deletion ledger remains consistent
```

Một implementation thật có thể dùng sequence, epoch, event time, aggregate version hoặc state machine khác. Quan trọng là **stale events không được vượt deletion decision có hiệu lực**.

### 21.4. Thử lại khi delete chạy giữa các transaction

Nếu delete command commit nhưng response/ack bị mất, retry không được tạo dữ liệu mới hoặc xóa nhầm record khác. Cần idempotency case + target + epoch và check postcondition. Trạng thái `already absent` nên xử lý một cách kiểm chứng, không tạo case mới vô hạn.

### 21.5. Scan theo hành động và theo thời gian

Có thể thiết kế:

- **Event-driven:** Khi source change hoặc delete event, trigger verifier.
- **Scheduled reconciliation:** Định kỳ tìm target overdue/unverified.
- **Restore-gated:** Bắt buộc kiểm tra khi DR/new cluster bootstrap.
- **Policy-change:** Recompute scope khi data inventory/retention/hold đổi.
- **Incident-driven:** Rà soát khi phát hiện data resurrection.

Không cần làm một full-content scan liên tục gây copy raw PII; dùng lineage/metadata và targeted queries trong restricted environment.

### 21.6. Phân biệt transient state và systemic gap

Một replica lag vài giây có thể là trạng thái transient; một search index còn dữ liệu nhiều ngày vì consumer bị tắt là systemic gap. Sử dụng **bounded window, retry budget, deadline và escalation** thay vì để mọi pending vô thời hạn.

### 21.7. Không dùng “event delivered” làm bằng chứng read model đã cập nhật

Đã publish `DeleteSubject` lên Kafka là bước transport. Verifier cần kiểm tra consumer xử lý và postcondition ở DB/index/warehouse. Ngay cả `consumer offset committed` cũng không chắc action đã đúng nếu handler logic sai, nên test store output thực.

## 22. Verification evidence: chất lượng, provenance và ranh giới bảo mật

### 22.1. Một evidence record đủ kiểm toán

```yaml
deletion_verification_evidence:
  evidence_ref: DEL-EVID-TEST-041-SEARCH
  deletion_case_ref: DEL-TEST-2026-041
  asset_scope_ref: approved-search-document-scope
  store_ref: search-index-prod
  verification_method: SCOPED_POST_REFRESH_QUERY
  verifier_identity_ref: authorized-verifier-service
  policy_ref: deletion-verification-v3
  inventory_version_ref: inventory-v12
  observed_outcome: VERIFIED_ABSENT_IN_TESTED_INDEX
  verified_at: "2026-11-30T09:20:00Z"
  related_operation_ref: INDEX-DELETE-ACK-026
  declared_limitations:
    - archived_index_snapshot_review_separate
    - external_search_caches_not_covered
  retained_raw_personal_payload: false
```

Không chứa raw learner ID/email/score trong record. Trong thực tế cần integrity/access controls cho refs và kiểm tra timestamp theo đồng hồ tin cậy.

### 22.2. Evidence provenance

Một báo cáo thủ công “đã kiểm tra” có mức tin cậy khác với output của automated verifier có code/version, principal, request scope và logs traceable. Evidence tốt nên có:

- Verifier identity/owner.
- Method/version.
- Input scope/version digest nếu có.
- Operation/command reference.
- Result và error code.
- Time, region, environment.
- Coverage, limitations và reviewer.

Không đòi lưu nội dung record vào evidence để “tái lập” nếu có phương pháp kiểm chứng bằng safe metadata.

### 22.3. Kiểm thử verifier để tránh false success

Một verifier cần được test khi:

- Query sai tenant và trả 0.
- Principal thiếu quyền và chỉ thấy empty view.
- API bị timeout hoặc proxy trả HTML login.
- Provider trả `403` thay `404`.
- Pagination bỏ sót object version cuối.
- Search refresh chưa hoàn tất.
- CDN có alternate cache key.
- Backup restore thiếu deletion ledger.

Nếu verifier trong các tình huống này vẫn trả `VERIFIED`, chính verifier không đáng tin.

### 22.4. Ngưỡng nhận bằng chứng

Có thể quy định:

| Data class | Coverage ví dụ cần xem |
| --- | --- |
| PUBLIC content | Correct removal và version/access controls |
| INTERNAL | Source, internal copies và search/cache |
| CONFIDENTIAL | Source + active replicas + derivatives + managed backups/restore plan |
| RESTRICTED | Tăng independent review, versions/keys/copies, high-risk egress/processor confirmations |

Đây là **định hướng theo rủi ro**, không phải ngưỡng chuẩn bắt buộc. Thông tin PUBLIC vẫn có thể cần xóa đúng yêu cầu/retention; nhãn chỉ là một trong các yếu tố.

### 22.5. Evidence retention khác source retention

Audit evidence có thể cần giữ trong thời hạn khác để chứng minh tuân thủ, nhưng phải **tối thiểu hóa để không giữ lại dữ liệu cần xóa**. Một opaque case ID vẫn có thể là dữ liệu cá nhân khi liên kết tới người, nên áp security/purpose/expiry đúng.

### 22.6. Độ mạnh của vendor attestation

Một email của vendor “we deleted” có thể chưa nói:

- Những data products nào.
- Active vs backup.
- Các subprocessors.
- Thời điểm thực hiện.
- Scope phiên bản/tenant.
- Các ngoại lệ retention.
- Phương pháp xác minh.

Không gắn level cao hơn nội dung attestation chứng minh. Ghi `VENDOR_REPORTED_COMPLETED_WITH_LIMITATIONS` nếu phù hợp.

### 22.7. Không thể chứng minh phủ định tuyệt đối

Không có cách thực tiễn tổng quát để kiểm tra mọi bản sao đã từng tồn tại ở mọi endpoint, mạng, thiết bị và thời điểm. Mục tiêu chuyên nghiệp là **scope completeness có căn cứ, postconditions được kiểm thử, đối soát dữ liệu dẫn xuất, restoration guards và minh bạch residual uncertainty**, không phải khẩu hiệu “xóa tuyệt đối”.

## 23. Tích hợp verification với retention/deletion policy

### 23.1. Data deletion bắt đầu từ purpose kết thúc

Một event `purpose_expired` có thể trigger:

1. Xác định data products thuộc purpose.
2. Check record-level retention/hold exceptions.
3. Stop new processing/collection nếu không còn purpose.
4. Resolve deletion graph/version.
5. Purge/restrict theo plan.
6. Verify.
7. Store safe evidence và close/update case.

Không đợi một chủ thể gửi yêu cầu nếu retention policy đã có nghĩa vụ tự động xóa khi hết hạn.

### 23.2. Điều kiện dữ liệu đã anonymous

Một analytics dataset đã được đánh giá anonymized có thể có disposition khác identifiable dataset, nhưng phải kiểm tra:

- Có còn mapping table/pseudonyms không?
- Có khả năng link qua auxiliary data không?
- Data product đang được dùng cho purpose nào?
- Retention/scope có được phê duyệt không?
- Các source và raw intermediate copies đã xử lý chưa?

Đừng dùng nhãn `anonymized` do một job tự gắn như lý do bỏ toàn bộ deletion verification.

### 23.3. Masking và restricted access khi chờ purge

Nếu data đang thuộc retention hold hoặc distributed deletion chưa xong, có thể:

- Tắt marketing/secondary processing.
- Ẩn khỏi UI và kết quả search.
- Thu hồi exports/links.
- Mask ở views.
- Hạn quyền read raw và audit.

Đây là **containment/restriction** trong lúc thực hiện quyền/nghĩa vụ, không phải proof of physical deletion.

### 23.4. Rủi ro thu thập lại sau xóa

Nếu form đăng ký hoặc third-party webhook tiếp tục đồng bộ email mới cho subject đã xóa, dữ liệu có thể được tái tạo. Cần xác định:

- Người dùng đăng ký lại mới có hợp lệ không?
- Consent/purpose mới có tồn tại không?
- Các connectors nhận data có bị vô hiệu hoặc reauthorized không?
- Tombstone/epoch có ngăn replay cũ nhưng không chặn nghiệp vụ mới hợp pháp không?

**Anti-resurrection không nên biến thành cấm sử dụng dịch vụ mãi mãi**; nó phải phân biệt dữ liệu quá khứ bị xóa với hoạt động mới có căn cứ được thu thập sau này.

### 23.5. Tối thiểu hóa để dễ xác minh xóa

Khi thiết kế hệ thống:

- Không collect dữ liệu thừa.
- Không để raw profile trong every event.
- Không copy API payload vào logs.
- Không tạo export raw nếu purpose chỉ cần aggregate.
- Không dùng production data ở staging nếu synthetic đủ.
- Giới hạn số data stores và retention của bản phụ.

**Dữ liệu ít bản sao và lineage rõ thì xóa và xác minh dễ hơn**, đồng thời giảm nguy cơ rò trước deletion.

## 24. Security của chính deletion workflow

### 24.1. Xóa là privileged operation

Nếu attacker có thể phát lệnh xóa tài khoản người khác, đó là mất availability/integrity. Cần:

- Identity verification và authorization theo subject/tenant/action.
- CSRF/session/request security phù hợp kênh.
- Quyền tách giữa request, approve, execute, verify, override hold.
- Rate limit và abuse detection theo mục đích.
- Audit thay đổi scope/epoch/exception.
- Protected credentials cho DB/storage/KMS.
- Không cho caller tự đặt đối tượng bằng raw email đoán được nếu thiếu authority.

### 24.2. Delete vs erase evidence

Không để operator có thể vừa xóa source vừa tự sửa status/verification evidence để che lỗi. Phân quyền evidence append-only hoặc equivalent integrity controls; reviewer có thể kiểm tra nhưng không mặc định đọc raw PII.

### 24.3. Over-deletion gây mất dữ liệu hợp lệ

Một lệnh `DELETE WHERE email LIKE '%@example.test'` có thể ảnh hưởng ngoài scope. Khi xóa dữ liệu thật, cần:

1. Authorize và scope rõ.
2. Estimate/preview target counts an toàn.
3. Bảo vệ tenant và purpose.
4. Transaction/logging tối thiểu.
5. Confirm plan hoặc staged execution khi có tác động cao.
6. Verify expected preserved records vẫn tồn tại.

Không tạo “an toàn deletion” bằng cách xóa quá mức dữ liệu cần giữ hợp lệ.

### 24.4. Privacy leak trong response của API

Một endpoint xác minh trả “không tìm thấy email abc@...” có thể trở thành user-enumeration oracle. Trả state/case reference theo actor authorization, không tiết lộ raw identity hoặc các target nội bộ cho caller không được phép.

### 24.5. Độc lập của verifier

Nếu cùng code có bug trong delete và check (ví dụ cùng dùng sai tenant) thì cả hai có thể “pass”. Với high-impact data, cân nhắc **independent verification implementation/query/role** hoặc đối soát inventory khác nguồn, trong phạm vi quyền phù hợp. Không nhầm độc lập với “cho mọi auditor xem toàn dữ liệu”.

### 24.6. Supply-chain và thư viện xóa

Các SDK/driver update có thể thay behavior của object versioning, DB transactions hoặc cache invalidation. Regression tests sau upgrade và kiểm tra provider semantics quan trọng hơn việc chỉ dựa trên code comment “hard delete”.

### 24.7. Logs của deletion service

Anti-pattern:

```java
// Không ghi bản ghi đang xóa hoặc request DTO nếu có PII:
log.info("Deleting user {}", rawLearnerProfile);
```

An toàn hơn:

```java
log.info(
        "deletion targetAttempt caseRef={} targetRef={} result={}",
        caseRef,
        targetRef,
        resultCode);
```

Ngay cả opaque refs cần retention và quyền. Không đưa API credentials, signed URLs hay raw doc keys chứa ID cá nhân vào log.

## 25. Metrics và vận hành deletion verification

### 25.1. KPI thực sự đo được

| Metric | Ý nghĩa | Không nên suy luận |
| --- | --- | --- |
| `deletion_requests_received` | Số yêu cầu | Không phải số đã xóa |
| `authorized_deletion_cases` | Đã review authority | Không phải completed |
| `targets_resolved_count` | Số kho/bản sao trong plan | Không chứng minh inventory đủ |
| `targets_executed_count` | Các lệnh được chạy | Không chứng minh postcondition |
| `targets_verified_count` | Postcondition pass | Chỉ theo phạm vi từng target |
| `cases_verified_within_scope` | Case đạt điều kiện được định nghĩa | Không bao gồm unknown external copies |
| `partial_cases_count` | Còn target chưa hoàn tất | Không được che trong completed rate |
| `verification_unknown_count` | Không quan sát được | Không phải zero remaining data |
| `hold_active_count` | Giữ hợp lệ có quản trị | Không phải deletion failure mặc định |
| `backup_replay_verification_due` | Restore tests cần làm | Không tự là backup purge |
| `tombstone_resurrection_findings` | Dữ liệu tái xuất hiện sau xóa | Cần triage incident/root cause |
| `deletion_deadline_missed` | Quá SLA của target | Xem exceptions và risk |
| `vendor_confirmation_overdue` | Bên ngoài chưa xác nhận | Không nên ghi “vendor deleted” |
| `unmanaged_copy_findings` | Bản sao chưa nằm inventory | Cập nhật scope/coverage |
| `verification_false_positive_rate` | Verifier báo pass sai trong test | Cần ground truth |
| `data_copy_count_per_category` | Mức nhân bản dữ liệu | Không đo hết ngoài scope |
| `retry_exhaustion_count` | Worker đã hết khả năng retry | Cần escalation, không tự success |

### 25.2. Deadline và thời gian propagation

Một flow nên ghi:

```text
request_received_at
authorization_completed_at
source_execution_completed_at
downstream_execution_completed_at
verification_completed_at
external_confirmation_at (when applicable)
next_review_at (when exceptions exist)
```

Từ đó tính processing delay và SLA theo policy, không lấy `first_delete_ack` làm thời gian hoàn tất khi downstream chưa xong. Các bản hold/backup có thể có lịch khác; phải phân nhóm rõ.

### 25.3. Phân biệt coverage và success

Nếu inventory chỉ có 3/7 kho của một data product nhưng cả 3 đều verify, báo `3/3 verified in known scope; 4 stores unassessed` nếu có bằng chứng biết 4 kho còn lại. Không báo “100% deleted” từ mẫu số do registry thiếu.

### 25.4. SLO theo rủi ro

Không dùng một SLO chung cho:

- Immediate access revocation.
- Primary record purge.
- Search/index propagation.
- Immutable backup expiry.
- External vendor confirmation.

Đặt mục tiêu riêng phù hợp data class, purpose và nghĩa vụ; có escalation khi vượt ngưỡng. Đừng sử dụng SLO nội bộ để thay quyền/yêu cầu có hiệu lực pháp lý.

### 25.5. Review incomplete cases

Một dashboard cần:

- Case/target refs, owners.
- Reason code của failed/unknown/hold.
- Last attempted time và next action.
- Deadline.
- Evidence coverage.
- External/vendor scope.
- Anti-resurrection/restore test state.

Không hiển thị tên/email của toàn bộ những người yêu cầu xóa cho mọi SRE.

### 25.6. Đo sai lệch sau restore

Một tập canary synthetic có thể kiểm tra restore không tái tạo dữ liệu cũ. Việc test pass cho canary cho bằng chứng về cơ chế, **không là chứng minh từng record production đã được xử lý nếu không có reconciled ledger/verification scope**.

## 26. Case study A: yêu cầu xóa hồ sơ học viên qua nhiều hệ thống

### 26.1. Bối cảnh

Nền tảng học trực tuyến có các thành phần:

| Thành phần | Data categories | Đặc điểm |
| --- | --- | --- |
| Spring Boot API | Thông tin tài khoản | API, request handlers |
| PostgreSQL primary | Profile, enrollment, assessment | Transactions, MVCC |
| Redis | Caches user profile | TTL và invalidation |
| Object store | Chứng từ, avatars, preview | Versioning, thumbnails |
| Kafka | Profile events và deletion commands | At-least-once, DLQ |
| Search index | Support tickets, learning catalog metadata | Async indexing |
| Warehouse | Analytics và exports | Scheduled ETL |
| Email provider | Contact data và notification history | Vendor lifecycle |
| Backup/DR | DB/object snapshots | Retention và restore |
| Audit/logs | Metadata vận hành | Access/retention riêng |

Một học viên được xác minh yêu cầu xóa các dữ liệu thuộc mục đích **quản lý profile không còn sử dụng**. Điểm/chứng chỉ và một số hồ sơ có thể cần review retention/hold theo policy và nghĩa vụ áp dụng; case này không tự giả định tất cả đều xóa ngay.

### 26.2. Preflight xác định scope

```yaml
deletion_case:
  case_ref: DEL-TEST-2026-041
  authenticated_request_ref: VERIFIED-REQUEST-041
  tenant_scope_ref: TENANT-TEST-07
  subject_scope_ref: LEARNER-OPAQUE-041
  requested_categories:
    - learner_contact
    - verification_uploads
    - marketing_preferences
  special_dispositions:
    - category: assessment_results
      state: RETENTION_REVIEW_REQUIRED
  inventory_version: v12
  actor_authorization: VERIFIED
  release_to_orchestrator: PENDING_DISPOSITION
```

Các ID và trạng thái giả lập. Không đưa email/số giấy tờ thật vào case. Lệnh xóa chỉ chạy khi đã có quyết định từng category.

### 26.3. Bảng target plan

| Target | Action | Postcondition dự kiến |
| --- | --- | --- |
| Profile primary | Purge eligible contact rows/fields | Commit + scoped query absent |
| Redis | Invalidate subject keys và cached projections | Read path không trả giá trị |
| Object uploads | Xóa targeted versions/derivatives | Version enumeration và access checks |
| Kafka consumers | Dispatch deletion epoch | Receipt và downstream postconditions |
| Search | Xóa support/contact indexed docs | Search/query không trả chunk |
| Warehouse | Xóa/reconcile identifiable copies theo disposition | Tables/partitions/copies check |
| Email provider | Request delete theo agreement | Vendor confirmation có scope |
| Backup | Restrict/lifecycle + restore guard | Restoration rehearsal + review |
| Audit | Giữ metadata tối thiểu được phép | Raw payload không lưu thừa |

### 26.4. Workflow

```mermaid
sequenceDiagram
    participant U as Authorized requester
    participant API as Spring Boot API
    participant P as Policy + inventory
    participant O as Deletion orchestrator
    participant D as Primary/managed stores
    participant E as External processor
    participant V as Verifier
    U->>API: Deletion request
    API->>P: Verify identity, scope, retention and holds
    P-->>API: Per-category disposition
    API->>O: Start approved case
    O->>D: Execute per-target deletion/restrictions
    D-->>O: Acknowledgments
    O->>E: Request vendor disposition
    E-->>O: Accepted, final confirmation pending
    O->>V: Verify active postconditions
    V-->>O: Per-target PASS/PENDING/UNKNOWN
    O-->>API: Scoped status and exceptions
    API-->>U: Status without raw internal data
```

### 26.5. Tình huống lỗi

Primary DB báo đã xóa, Redis đã invalidate. Tuy nhiên:

- Search consumer bị crash trước update.
- Warehouse có bản snapshot cũ.
- Một object version không được liệt kê vì pagination bug.
- Email vendor chỉ xác nhận nhận request.

Kết luận đúng:

```json
{
  "deletionCaseRef": "DEL-TEST-2026-041",
  "overallState": "PARTIAL_VERIFICATION",
  "verifiedTargets": [
    "PROFILE_PRIMARY_DB",
    "ACTIVE_REDIS_CACHE"
  ],
  "unresolvedTargets": [
    "SEARCH_INDEX",
    "WAREHOUSE_COPY",
    "OBJECT_OLD_VERSION",
    "VENDOR_CONFIRMATION"
  ],
  "retainedExceptions": [
    "ASSESSMENT_RECORDS_UNDER_APPROVED_REVIEW"
  ],
  "caseOwnerRef": "data-lifecycle-owner",
  "nextAction": "RETRY_VERIFY_AND_REVIEW_EXCEPTIONS"
}
```

Không biến case này thành “Completed” chỉ vì user-facing API đã trả 204.

### 26.6. Remediation

1. Search: replay delete event và kiểm tra post-refresh search.
2. Warehouse: đối soát snapshot/read model và xử lý theo disposition.
3. Object: kiểm tra đầy đủ pages/versions, xử lý hold/retention nếu có.
4. Vendor: yêu cầu confirmation với scope, deadline và owner.
5. Backup: đảm bảo restore sẽ replay deletion ledger.
6. Audit: ghi cập nhật outcomes không raw content.
7. Case: thay trạng thái khi từng target đạt postcondition.

### 26.7. Kết luận được phép thông báo

Một thông báo phù hợp có thể nói: các dữ liệu profile/caches trong phạm vi đã được xử lý, một số bản sao/nhà cung cấp đang hoàn tất và có những categories được giữ hợp lệ theo chính sách. Thông báo phải theo rights/process áp dụng nhưng **không nói đã xóa tất cả khi còn unresolved targets**.

### 26.8. Bài học

Deletion verification là **một quy trình theo data lineage, target postconditions và nghĩa vụ**, không phải một DB transaction duy nhất. Việc giữ đúng hồ sơ có căn cứ cũng phải được phân biệt với bỏ sót xóa.

## 27. Case study B: backup restore làm dữ liệu đã xóa xuất hiện trở lại

### 27.1. Kịch bản

Ngày T1, học viên L-TEST-101 (dữ liệu giả lập) được xóa khỏi primary PostgreSQL và search. Một deletion case có ledger epoch 42. Ngày T2, môi trường production xảy ra lỗi hạ tầng, đội vận hành phục hồi snapshot tại thời điểm trước T1. Snapshot chứa profile L-TEST-101.

Nếu mở API ngay sau restore mà không reconcile, profile **tái xuất hiện** dù ticket deletion trước đó đã ghi `VERIFIED_WITHIN_SCOPE`.

### 27.2. Root cause

- Restore runbook không có bước replay deletion ledger.
- Ledger nằm cùng snapshot, nên cũng bị khôi phục về trạng thái cũ.
- Index rebuild từ dữ liệu snapshot cũ.
- Không có stage cách ly trước mở phục vụ.
- Test DR trước đây chỉ kiểm tra app health và số bảng, không kiểm tra subject đã xóa.

### 27.3. Thiết kế an toàn

```mermaid
flowchart TD
    A["Backup restore request"]
    B["Restore to isolated environment"]
    C["Load trusted deletion ledger newer than snapshot"]
    D["Reapply authorized deletions and holds"]
    E["Rebuild/reconcile indexes, caches and warehouse"]
    F["Verify known deleted synthetic canaries and scope"]
    G{"Postconditions pass?"}
    H["Promote serving / controlled cutover"]
    I["Remain isolated; investigate missing evidence"]
    A --> B --> C --> D --> E --> F --> G
    G -->|"Yes"| H
    G -->|"No/unknown"| I
```

Ledger phải có recovery strategy độc lập phù hợp: nếu backup của ledger quá cũ và không có nguồn thay thế, không thể biết đầy đủ những deletion decisions từ sau snapshot.

### 27.4. Giải quyết “deletion ledger cũng chứa reference”

Ledger cần giữ đủ **opaque subject scope, deletion epoch, asset categories, policies** để chống resurrection, nhưng không ghi toàn hồ sơ. Retention và quyền của ledger phải được thiết kế theo compliance; không tạo một bản sao PII thô vĩnh viễn chỉ để phục hồi.

### 27.5. Test restore với canary synthetic

```text
Given:
  backupSnapshotAt = T0
  case deletion at T1 for SYNTH-L-101
  restore happens at T2
  T0 < T1 < T2

When:
  backup is restored into isolated environment
  authoritative deletion ledger newer than T0 is replayed
  sources, indexes and caches are reconciled

Then:
  SYNTH-L-101 is not visible via verified active read paths
  unrelated synthetic subject remains usable
  release gate permits serving only after verification passes
```

### 27.6. Kiểm tra sau cutover

Với các đường high-risk, có thể cần recheck sau cutover để phát hiện stale replica hoặc connector chưa được reconcile. Nếu event cũ được replay sau cutover, tombstone/epoch và consumer policy phải chặn upsert. Trạng thái verified cần gắn **restore generation**, không dựa vào evidence từ trước restore.

### 27.7. Kết luận

Một xóa được xác minh ở T1 không tự bảo đảm T2 khi restore/replay có thể tái tạo. **Anti-resurrection và restore verification** là một phần của data deletion lifecycle.

## 28. Incident response: deletion verification thất bại

### 28.1. Các dấu hiệu

- User vẫn nhìn thấy dữ liệu sau khi nhận thông báo xóa.
- Search/RAG trả snippet của record đã purge.
- Public CDN trả preview dù origin không còn.
- Vendor chưa xác nhận hoặc còn gửi email sau opt-out.
- Event cũ làm user profile xuất hiện lại.
- Backup restore tái tạo record bị xóa.
- Verifier trả PASS dù không có quyền quan sát.
- Metrics/BI extracts còn chứa source IDs sau retention deadline.

Không phải mọi tìm thấy dữ liệu đều là data breach; cần phân loại **sai policy, potential exposure, actual unauthorized access và nghĩa vụ đáp ứng**.

### 28.2. Quy trình xử lý

```mermaid
flowchart TD
    A["Detect deletion verification failure"]
    B["Confirm subject/asset/tenant and policy scope"]
    C["Contain inappropriate new access/processing"]
    D["Preserve minimum scoped evidence"]
    E["Identify remaining copies and root cause"]
    F["Remediate source/cache/index/replication/restore paths"]
    G["Re-run verification with correct authority"]
    H["Review obligations, holds and external confirmations"]
    I["Update state, tests, owner, deadline and user communication"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

Khi còn đường lộ công khai với dữ liệu nhạy cảm, containment có thể cần thực hiện sớm, song song xác minh chi tiết, theo incident runbook.

### 28.3. Phân biệt sự thật và điều chưa biết

| Nhận định | Bằng chứng cần |
| --- | --- |
| “Có đối tượng còn được lưu” | Scoped query/probe đúng store/identity |
| “Có thể truy cập trái quyền” | Access path và policy verification |
| “Có người ngoài đã tải” | Delivery/access evidence riêng |
| “Chỉ là cache stale” | Cache/origin/expiry evidence cụ thể |
| “Đã purge tất cả managed copies” | Inventory coverage và per-target postconditions |
| “Không có external copies” | Rất khó chứng minh toàn diện; nêu limits |
| “Restore không tái tạo” | Reconciliation policy và test trên scope tương ứng |

### 28.4. Không xóa bằng chứng trái nghĩa vụ

Trong một sự cố, cần giữ evidence tối thiểu có bảo vệ/hold nếu được yêu cầu, tránh “xóa log đi cho sạch” vì có thể phá khả năng điều tra. Mặt khác, không giữ raw PII ngoài scope chỉ vì chưa có quy trình evidence minimization.

### 28.5. Corrective action

- Sửa data lineage/inventory.
- Sửa handler/consumer/queue retry.
- Sửa SQL scope/tenant/RLS verification.
- Sửa object versioning pagination.
- Sửa CDN/cache invalidation.
- Sửa vendor integration/contract management.
- Bổ sung restore gate/ledger recoverability.
- Thiết lập independent negative tests cho verifier.
- Review retention/hold exception và data minimization.

### 28.6. Trường hợp xóa nhầm

Nếu deletion job ảnh hưởng record không thuộc scope, đó là incident khác về **integrity/availability**. Cần containment, phục hồi có quyền (không làm tái tạo các subject đã xóa hợp lệ), root-cause review và kiểm chứng lại. Không tự restore nguyên backup production rồi bỏ qua deletion ledger vì muốn khôi phục nhanh.

### 28.7. Đóng incident

Chỉ đóng khi root cause/affected scope rõ ở mức có thể, remediation được xác minh trong phạm vi, owner/next steps/risks được ghi; các ngoại lệ hoặc external copies chưa kiểm chứng phải được trình bày minh bạch.

## 29. Ma trận kiểm thử chấp nhận Deletion verification

### 29.1. Source database

| Test | Đầu vào | Kết quả kỳ vọng |
| --- | --- | --- |
| Đúng tenant và subject | Delete approved record | Commit + scoped query absence |
| Sai tenant | Caller yêu cầu record tenant khác | Deny trước mutation |
| Wrong subject scope | ID alias/email sai | Không xóa nhầm |
| Transaction rollback | Query đã chạy nhưng rollback | Không đánh dấu executed/verified |
| Replica lag | Read replica còn stale | PENDING tới convergence/deadline |
| Verifier thiếu quyền | RLS lọc rows | UNKNOWN, không VERIFIED |
| DB unavailable | Connection timeout | RETRY/ESCALATE, không zero remaining |
| JSONB field copy | Email nằm trong payload | Data-specific verification phát hiện |
| Foreign key cascade | Related table delete | Chỉ targets đúng policy bị xóa |
| Restricted retained record | Hold còn hiệu lực | Restrict và đúng exception |
| MVCC/WAL | Row không còn trong logical snapshot | Không tuyên bố physical overwrite |

### 29.2. Object storage và cache

| Test | Đầu vào | Kết quả kỳ vọng |
| --- | --- | --- |
| Current object deleted | Versioned storage | Check old versions/delete markers |
| Multiple versions | Object v1/v2/v3 | Targeted versions handled |
| Paginated listing | Nhiều object versions | Không bỏ trang cuối |
| Permission denied | Provider returns 403 | Không coi absent |
| Key sai | Provider returns 404 | Scope validation chặn false success |
| Old preview | Original PDF deleted | Preview/thumbnail review |
| CDN still cached | Origin 404 but edge 200 | PARTIAL until cache path resolved |
| Signed URL expired | Origin object exists | Access vs deletion tách biệt |
| Browser offline | Device chưa sync | OUTSIDE_DIRECT_CONTROL/next action |
| Object lock | Retention active | Approved deferred handling, không bypass |
| Crypto-erasure | Key copies còn trong backup | Không VERIFIED_KEY_DESTROYED |
| Storage region mismatch | Check wrong region | UNKNOWN/scope mismatch |

### 29.3. Event pipelines, search, analytics

| Test | Đầu vào | Kết quả kỳ vọng |
| --- | --- | --- |
| Kafka event published | Index consumer chưa chạy | Không mark index verified |
| Consumer ack success | Store row vẫn còn do bug | Postcondition fails |
| DLQ contains stale event | Replay cũ sau delete | Không tái tạo data |
| Duplicate deletion event | At-least-once delivery | Idempotent outcome |
| Search refresh pending | Query còn old snippet | PENDING theo window |
| Other index alias | Alias còn old document | Scope includes alias/copy |
| Warehouse snapshot | Raw data còn trong partition | Approved disposition/reconcile |
| RAG vector chunk | Source deleted | Remove or restrict chunk/index |
| Model checkpoint | Training data used | No false simple claim of unlearning |
| Analytics aggregate | Record no longer identifiable? | Separate identifiability/purpose review |

### 29.4. Backup, vendor và recovery

| Test | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Restore old backup | Old profile still present | Replay deletion ledger before serving |
| Ledger backup too old | Missing deletion decisions | Restore remains isolated |
| Backup hold | Legal retention | Restrict and review after expiry |
| Backup lifecycle expired | Provider may process asynchronously | Evidence scope, not instant physical erase |
| Vendor accepted request | No final confirmation | Pending |
| Vendor final attestation | Scope excludes backups | State captures limitation |
| External offline copy | Recipient downloaded | Not fully verifiable; documented |
| Signed URL logged | Token in audit | Fail privacy-safe logging |
| Retained record under hold | Subject request | Retain limited purpose; audit |
| Release after new valid enrollment | New purpose and identity | Do not resurrect old data; authorize new records separately |

### 29.5. Verification engine và audit

| Test | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Missing target in inventory | Warehouse not listed | SCOPE_INCOMPLETE |
| Handler not registered | No delete method | UNRESOLVED, no success |
| Probe times out | No answer | UNKNOWN |
| False empty query | Wrong tenant/read role | Verifier detects invalid scope |
| Partial completed targets | DB pass, vendor pending | PARTIAL_VERIFICATION |
| Approved retained exception | Hold with owner/deadline | Classified separately from deletion |
| Stale approval | Hold/version changed | Revalidation |
| Raw PII in audit | Full email/document stored | Fail data minimization |
| Evidence tampered | Outcome changed without authority | Audit integrity alert |
| Duplicate case request | Same authorized request | Idempotent/resume |
| Deadline exceeded | Required target pending | Escalation/owner |
| Backup restore cutover | Verifier failed | Do not expose serving |
| Over-deletion | Wrong related records purged | Integrity incident and stop |

### 29.6. Positive tests

Negative tests chưa đủ; phải xác minh:

- Các account khác vẫn hoạt động bình thường.
- Những hồ sơ cần giữ hợp lệ vẫn toàn vẹn và bị hạn chế đúng purpose.
- Dữ liệu được phép dùng sau khi subject đăng ký mới theo purpose mới không bị chặn sai.
- Backup restore bảo toàn những record không cần xóa.
- Authorized users vẫn truy cập đúng tài liệu không thuộc deletion scope.
- Analytics aggregate được phép giữ nếu qua review vẫn chính xác.

### 29.7. Chỉ dùng synthetic fixture cho lab

```json
{
  "tenantRef": "SYNTH-TENANT-07",
  "subjectRef": "SYNTH-LEARNER-101",
  "sourceRef": "SYNTH-PROFILE",
  "deletedAt": "2026-11-30T09:00:00Z",
  "deletionEpoch": 42,
  "expectedRemainingLiveRows": 0,
  "expectedUnrelatedRecordsPreserved": true
}
```

Không lấy danh sách PII production để test anonymous endpoints hoặc đưa vào CI logs. Phải đánh giá việc sử dụng dữ liệu thật cho verification trong phạm vi có quyền và phương pháp bảo vệ thích hợp.

## 30. Những nhầm lẫn và anti-pattern thường gặp

| Nhầm lẫn | Tại sao sai | Thiết kế phù hợp |
| --- | --- | --- |
| “HTTP DELETE trả 204 là đã xóa hết.” | Chỉ là kết quả theo API endpoint | Xác minh per-target postconditions |
| “Đã xóa row trên primary thì mọi bản sao hết.” | Replicas, cache, warehouse, object files, backups | Deletion graph và reconciliation |
| “Soft delete là physical deletion.” | Row vẫn nằm trong DB | Phân loại logical vs physical state |
| “Hard delete chắc chắn overwrite ổ cứng.” | MVCC/WAL/snapshots/SSD semantics | Media/crypto-erasure review riêng |
| “Chạy `DELETE` là transaction đã commit.” | Có thể rollback | Verify committed state |
| “Không thấy trong UI là không tồn tại.” | API/storage direct paths còn | Test actual read paths |
| “404 ở một URL là xóa thành công.” | Sai key, route, cache, permissions | Verify identity, store, versions và alternate paths |
| “403 cũng nghĩa là đã xóa.” | Có thể do denied permissions | Không coi unauthorized probe là absent |
| “Query count=0 chứng minh purge.” | RLS, wrong tenant, replica, snapshot | Verified scope/role/read path |
| “Storage delete marker xóa các versions.” | Versions cũ có thể còn | Enumerate/delete targeted versions theo provider |
| “Xóa original thì thumbnail/OCR tự mất.” | Derived assets có lifecycle khác | Lineage và delete derived copies |
| “CDN purge xong, mọi thiết bị mất bản sao.” | Browser/offline copies còn | Ghi giới hạn kiểm chứng |
| “Link hết hạn nghĩa là dữ liệu bị hủy.” | Object/replicas có thể tồn tại | Tách access revocation và data purge |
| “Kafka tombstone nghĩa là mọi consumer đã xóa.” | Out-of-order, DLQ, lag, replay | Per-consumer postconditions |
| “Published event là job hoàn tất.” | Handler có thể chưa chạy/lỗi logic | Store-level verification |
| “Warehouse không có email nên không còn PII.” | Stable IDs/rare QIs còn | Classification và residual identifiability review |
| “Embedding/model không chứa dữ liệu gốc.” | Có thể link/suy ra/ghi nhớ | Index/model artifact risk assessment |
| “Không có secret trong log thì không cần review.” | Other PII/timestamps/references còn | Data minimization và retention |
| “Cần log toàn record để chứng minh đã xóa.” | Tạo một bản sao nhạy cảm mới | Safe metadata và protected evidence |
| “Backup không active thì bỏ qua.” | Restore có thể tái tạo dữ liệu | Backup lifecycle và restore reconciliation |
| “Snapshot expired nghĩa là bytes đã overwrite tức thì.” | Provider/media processing khác | Evidence đúng phạm vi/semantics |
| “Xóa KMS alias là crypto-erase.” | Key material/copies có thể còn | Key destruction verification theo design |
| “Một key chung hủy để xóa một người.” | Phá dữ liệu cần giữ của người khác | Thiết kế key granularity |
| “Vendor nhận ticket tức là vendor đã xóa.” | Chỉ acknowledgment | Scoped confirmation và escalation |
| “Một email xác nhận vendor chứng minh mọi subprocessor.” | Scope/limitations chưa rõ | Contract/flow inventory và evidence |
| “Dữ liệu đã gửi ra ngoài có thể thu hồi tuyệt đối.” | Offline copies nằm ngoài quản trị | Ghi giới hạn/hợp đồng/response |
| “Hold là lý do giữ mọi PII mãi mãi.” | Hold cần authority, scope, review | Narrow hold + restricted processing |
| “Yêu cầu xóa của ai cũng phải chạy ngay.” | Có quyền, retention và holds cần review | Authorized scoped disposition |
| “Giữ hồ sơ nghĩa là không cần hạn xử lý.” | Retained record vẫn cần purpose limits | Restrict access và review |
| “Đã xóa một lần thì không thể xuất hiện lại.” | Event replay, restore, reindex | Tombstone/epoch và restore gates |
| “Idempotent delete nghĩa là không cần verifier.” | Handler có thể consistently wrong | Independent postcondition |
| “Không có target missing trong ledger nghĩa là inventory đủ.” | Catalog có thể stale | Inventory coverage và lineage review |
| “Báo 100% nếu 3/3 targets pass.” | Có thể còn kho ngoài inventory | Ghi known/unknown coverage |
| “Trạng thái UNKNOWN có thể tính là success.” | Không có evidence | Retry/escalate/partial |
| “Đóng ticket tức là xóa tuyệt đối.” | Closure là quyết định nghiệp vụ có scope | Scoped conclusion + exceptions |
| “Không có log truy cập nghĩa là không ai đã xem.” | Logs thiếu/truncated | Evidence levels và residual uncertainty |
| “Chỉ kiểm tra bằng admin token.” | Không chứng minh user/public denial | Multi-principal access probes |
| “Chỉ kiểm tra bằng user thường.” | RLS có thể che rows vẫn còn | Authorized store verifier |
| “Một SQL DELETE mọi bảng theo email là an toàn.” | Có thể xóa nhầm tenant/case | Trusted scope, plan, preserved-record tests |
| “Legal hold yêu cầu giữ source access rộng.” | Hold chỉ bảo toàn trong phạm vi | Access restriction và SoD |
| “Sau khi xóa thì không cần cảnh báo drift.” | Resurrection có thể xảy ra | Reconciliation sau restore/replay |

## 31. Câu hỏi thường gặp

**Q1. Deletion verification khác deletion như thế nào?**

Deletion là hành động loại bỏ, hạn chế hoặc làm dữ liệu không còn được sử dụng theo một policy. Verification kiểm tra **điều kiện hậu xóa đã đúng ở đúng target, thời điểm và phạm vi** hay chưa, có bằng chứng và giới hạn.

**Q2. API trả 204 có đủ để trả lời người yêu cầu “đã xóa hoàn toàn” không?**

Không tự động. Trạng thái đó phản ánh semantics API; cần xem workflow, downstream stores, bản sao, retention/holds và evidence trước khi thông báo kết quả phù hợp.

**Q3. Soft delete có phải xóa thật?**

Soft delete thường chỉ chuyển trạng thái/ẩn record. Nó có thể là bước hạn sử dụng hữu ích, nhưng raw data thường còn trên storage cho đến purge/retention xử lý.

**Q4. Hard delete trong PostgreSQL có loại bytes vật lý ngay?**

Không bảo đảm. MVCC, WAL, replicas và backups có vòng đời khác. SQL DELETE hỗ trợ logical row deletion; secure erasure đòi hỏi phương pháp/scope khác.

**Q5. Tại sao count=0 không luôn là bằng chứng đã xóa?**

Có thể verifier dùng sai tenant, thiếu quyền, đọc replica/snapshot khác hoặc query sai key. Kết quả cần được ràng buộc đúng data/role/store.

**Q6. Object storage đã trả 404, còn cần kiểm tra không?**

Có thể cần. Đặc biệt với versioned buckets, delete marker, aliases, alternate paths, CDN và signed links. Cần hiểu provider semantics và scope được kiểm tra.

**Q7. 403 có nghĩa là không còn object?**

Không. 403 có thể phản ánh thiếu quyền. Một số provider không tiết lộ sự tồn tại của object cho principal thiếu quyền; muốn chứng minh physical/logical absence phải dùng cách kiểm tra có thẩm quyền.

**Q8. Hết hạn link có thay cho xóa dữ liệu?**

Không. Link/capability hết hạn có thể ngăn lượt truy cập mới, nhưng source, versions và offline copies vẫn còn.

**Q9. CDN purge có bảo đảm browser đã xóa cache?**

Không. Hệ thống kiểm soát được các edge/paths trong phạm vi, nhưng browser/service workers/downloaded copies có thể nằm ngoài quyền.

**Q10. Có thể xóa một cá nhân khỏi immutable backup ngay không?**

Phụ thuộc kiến trúc/provider/retention. Có thể áp hạn quyền, lifecycle expiry, restore-time reconciliation hoặc crypto-erasure nếu phù hợp và được kiểm chứng. Không hứa công cụ nào cũng hỗ trợ xóa theo record trong snapshot.

**Q11. Crypto-erasure có phải chỉ cần xóa key khỏi database?**

Không. Phải xét key material thật, bản sao keys, plaintext copies, scope mã hóa và đường khôi phục. Xóa metadata/alias chưa đủ chứng minh.

**Q12. Nếu đối tác đã nhận CSV, hệ thống còn xác minh xóa được không?**

Có thể yêu cầu confirmation/attestation, kiểm tra hợp đồng và known copies. Tuy nhiên thường không chứng minh được mọi bản offline ở hệ thống ngoài quyền trực tiếp; cần báo đúng giới hạn.

**Q13. Vì sao phải giữ deletion ledger sau khi xóa source?**

Ledger tối thiểu có thể cần để chống resurrection khi restore/replay, đối soát các targets và giải trình. Nhưng nó phải có retention/purpose/access phù hợp, không lưu toàn raw payload.

**Q14. Tombstone được giữ mãi có phải giải pháp?**

Không mặc định. Tombstone có thể chứa linkable refs và có retention/capacity. Thiết kế retention và reconciliation theo threat model, không giữ raw PII vô hạn.

**Q15. Một event deletion đã được Kafka publish là hoàn tất chưa?**

Chưa. Consumer, DLQ, search, warehouse có thể chưa xử lý. Cần per-target postcondition và xử lý lag/error.

**Q16. Nếu source đã xóa nhưng search index còn snippet?**

Deletion chưa được xác minh hoàn tất ở search/read path. Cần xử lý document/chunks/index cache và re-ingestion; chỉ ghi verified khi scoped checks pass.

**Q17. Data warehouse không chứa email, có cần xử lý không?**

Tùy thuộc dataset còn linkable/identifiable và purpose/retention policy. Stable pseudonyms hoặc nhóm nhỏ có thể vẫn liên kết; cần review chứ không tự loại khỏi scope.

**Q18. Audit logs có phải xóa mọi thứ khi nhận deletion request không?**

Không có quy tắc universal. Audit có thể có nghĩa vụ giữ metadata tối thiểu theo scope. Cần loại raw PII không cần, giới hạn quyền và review retention/hold thay vì ghi vô hạn.

**Q19. Dữ liệu subject vừa xóa nhưng user đăng ký lại thì sao?**

Cần phân biệt event cũ gây resurrection với **thu thập mới hợp pháp theo purpose mới**. Deletion epoch/version giúp ngăn replay cũ, không tự cấm mọi hoạt động tương lai.

**Q20. Phải làm gì nếu một target không thể quan sát do lỗi quyền?**

Đánh dấu UNKNOWN, sửa quyền/method của authorized verifier hoặc escalation. Không coi empty response là bằng chứng đã xóa.

**Q21. Cách kiểm chứng không tạo bản sao dữ liệu mới?**

Dùng opaque refs, counts, booleans, state codes và protected evidence, không log raw record hoặc screenshot chứa PII. Các exceptions cần scope/retention.

**Q22. Có thể dựa vào email từ vendor “đã xóa” không?**

Là một bằng chứng theo phạm vi vendor nêu, nhưng phải xem dữ liệu, thời gian, phương pháp, backups/subprocessors và hạn chế. Không suy rộng hơn nội dung attestation.

**Q23. Có thể kiểm chứng an toàn xóa vật lý trên SSD bằng overwrite file không?**

Không bảo đảm cho mọi media do remapping/wear leveling/snapshots. Cần phương pháp sanitization phù hợp thiết bị/provider và tiêu chuẩn áp dụng.

**Q24. Có nên chạy full dataset scan để chứng minh xóa?**

Không mặc định. Có thể tăng copy/PII exposure và tốn tài nguyên. Dùng trusted lineage, targeted scoped queries, metadata và verifier có quyền. Nếu cần content scan, phải bảo vệ dữ liệu quét và evidence.

**Q25. Một lần xác minh pass thì sau restore còn đúng?**

Không tự động. Restore hoặc event replay có thể phục hồi data. Cần restore-gated deletion ledger reconciliation và regression tests.

**Q26. Khi nào đánh dấu case COMPLETED?**

Khi disposition và các postconditions bắt buộc đạt theo policy, ngoại lệ hợp lệ có owner/review, unknown limitations được ghi rõ và conclusion chỉ nói trong scope đã được kiểm chứng. Không dùng COMPLETED để che những targets còn pending.

**Q27. Có phải tất cả aggregate statistics đều phải xóa theo user?**

Không có kết luận chung. Phụ thuộc việc aggregate còn nhận diện được, mục đích, quyền và retention; cần privacy/domain review.

**Q28. Khi phát hiện đã báo xóa nhưng dữ liệu xuất hiện lại, xử lý sao?**

Containment, xác định stores/epochs và copies, root cause, sửa replay/restore/handler, re-run verification, đánh giá nghĩa vụ và cập nhật user/case theo sự thật đã xác minh.

**Q29. Có cần kiểm tra người dùng khác vẫn hoạt động sau xóa?**

Có. Xóa sai phạm vi có thể gây mất dữ liệu người khác; preserved-record positive tests quan trọng ngang negative tests cho người cần xóa.

**Q30. Xác minh xóa có thể đưa ra bảo đảm tuyệt đối không còn bit nào trên Internet không?**

Không có cơ sở để cam kết chung. Cần bằng chứng theo scope, target và phương pháp, cùng quản trị external copies/retention/khả năng phục hồi và residual uncertainty.

## 32. Bài tập thực hành

Nền tảng học tập có Spring Boot API, PostgreSQL primary + replica, Redis, Kafka, object storage có versioning, CDN, search/RAG, data warehouse, backup và một provider email. Data products gồm `learner_profile`, `assessment_results`, `verification_documents`, `support_tickets`, `security_audit` và `completion_summary`. Tổ chức có chính sách phân loại `PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED`, các mục đích xử lý và lịch retention khác nhau.

### 32.1. Khái niệm và phạm vi

1. Phân biệt delete request, policy authorization, execution acknowledgment và postcondition verification.
2. Giải thích vì sao HTTP 204 không đủ chứng minh mọi bản sao đã xóa.
3. So sánh soft delete, hard delete, purge, secure erase và cryptographic erasure.
4. Xác định sự khác nhau giữa access revocation và content deletion.
5. Lập data inventory cho người học có profile, điểm, chứng từ và support tickets.
6. Vẽ deletion graph gồm DB, object store, search, warehouse, cache, vendor và backup.
7. Phân biệt data categories có thể xóa ngay với record đang chịu hold hợp lệ.
8. Đề xuất cách xác minh actor/tenant mà không thu thập thêm PII quá mức.
9. Xác định khi nào dữ liệu đã aggregate có thể cần review riêng thay vì xóa từng người.
10. Mô tả ít nhất ba nguồn có thể tạo bản sao dữ liệu sau khi app đã xóa chính.

### 32.2. Cơ sở dữ liệu và object storage

11. Viết SQL kiểm tra subject scoped count sau commit.
12. Thiết kế verifier không báo pass khi Row-Level Security che records.
13. Giải thích vì sao PostgreSQL `DELETE` không là physical overwrite guarantee.
14. Liệt kê WAL, replication slot, read replica và backup trong verification plan.
15. Đề xuất cách xử lý dead tuple/retention mà không lẫn với logical deletion.
16. Thiết kế xóa object có nhiều versions và delete markers.
17. Kiểm thử scanner xử lý pagination không bỏ sót phiên bản cuối.
18. Phân biệt HTTP 403/404 với provider version enumeration có thẩm quyền.
19. Thiết kế kiểm tra object lock/retention hold trước purge.
20. Giải thích điều kiện cần của crypto-erasure và vì sao key alias không đủ.
21. Thiết kế xóa file tạm sau xử lý thành công/thất bại.
22. Xác định các thư mục download, preview và thumbnail cần được kiểm kê.

### 32.3. Event, cache, search và restore

23. Thiết kế deletion event dùng opaque refs và epoch, không mang profile payload.
24. Kiểm thử Kafka consumer nhận delete event hai lần.
25. Kiểm thử một `ProfileUpdated` cũ được replay sau tombstone.
26. Thiết kế trạng thái `PARTIAL` khi DB verified nhưng search còn pending.
27. Kiểm tra dữ liệu trong dead-letter queue và old outbox messages.
28. Xác minh cache Redis và CDN có nhiều keys/variants.
29. Phân biệt CDN purge thành công với external offline copies.
30. Lập plan xóa search documents, snippets và RAG vectors.
31. Đánh giá model checkpoints khi dữ liệu đã dùng cho training.
32. Thiết kế restore-time deletion ledger reconciliation.
33. Kiểm thử rằng bản backup cũ không phục hồi learner đã xóa vào production serving.
34. Kiểm thử hồ sơ của người không thuộc deletion scope vẫn nguyên vẹn sau restore.
35. Nêu cách chống một backup của ledger quá cũ làm mất deletion decisions.

### 32.4. Governance, evidence và vendor

36. Viết YAML deletion verification plan với target-specific postconditions.
37. Thiết kế schema ledger và evidence metadata tối thiểu.
38. Phân biệt vendor request acceptance với deletion attestation.
39. Nêu câu hỏi cần hỏi vendor về backup và onward processors.
40. Thiết kế case status khi một target đang legal hold.
41. Thiết kế deadline, retry và escalation khi warehouse verifier timeout.
42. Xây tiêu chí đóng case có approved exceptions nhưng không che pending targets.
43. Viết safe audit event không lưu raw email/grade/identity document.
44. Thiết kế quyền request/approve/execute/verify và SoD.
45. Lập metric target coverage và phát hiện missing stores.
46. Phân biệt known scope completion và claim về tất cả external copies.
47. Thiết kế process khi vendor xác nhận nhưng không nói đến backup.
48. Đưa ra plan xử lý khi signed URL đã hết hạn nhưng object vẫn còn.
49. Phân tích một trường hợp xóa nhầm dữ liệu tenant khác và cách tránh.
50. Thiết kế incident response khi account được thông báo xóa lại xuất hiện sau reindex.

### 32.5. Mini-lab synthetic data

Thực hiện trong môi trường được cấp phép và chỉ dùng records giả:

1. Tạo subject `SYNTH-LEARNER-101` thuộc tenant `SYNTH-TENANT-A`.
2. Tạo profile, điểm, document ref, cache entry và search index entry.
3. Tạo một bản backup snapshot hoặc mô phỏng snapshot được kiểm soát.
4. Phê duyệt deletion scope chỉ cho profile/contact và document; giữ điểm theo disposition giả lập có owner.
5. Chạy delete handler, ghi `EXECUTED` nhưng **chưa** ghi `VERIFIED`.
6. Dùng trusted read-only verifier kiểm tra primary/replica/object versions/cache/search.
7. Cho một consumer giả timeout; kiểm tra case trả `PARTIAL_VERIFICATION`.
8. Khôi phục consumer, retry idempotently và verify lại.
9. Replay một event cũ; chứng minh không re-create profile.
10. Restore snapshot vào môi trường cô lập; replay ledger trước khi mở API.
11. Kiểm tra unaffected subject vẫn hoạt động và held records được hạn chế đúng.
12. Ghi evidence refs, timestamps, method, limitations, không lưu raw profile.
13. Xử lý các copies synthetic và review case state.

Không gọi các lệnh SQL DELETE hoặc storage purge trên tài khoản production nếu không có authority và plan riêng; đây là **lab mô phỏng kỹ thuật**, không phải hướng dẫn xóa dữ liệu thật ngoài phạm vi đã được phê duyệt.

### 32.6. Tiêu chí đánh giá bài làm

Một bài làm tốt:

- Có **scope theo subject/tenant/category/purpose**, không chỉ email hoặc ID mơ hồ.
- Có **disposition per target** và xử lý hold/retention đúng authority.
- Phân biệt các loại xóa và mức bằng chứng.
- Có lineage source/derivatives/backup/external.
- Không dùng một acknowledgment để đại diện mọi store.
- Có idempotency, tombstone/epoch, retries và anti-resurrection.
- Có postcondition thực theo từng store/route/replica.
- Có unknown/partial và deadline/escalation.
- Có restore rehearsal và kiểm chứng affected/unaffected subjects.
- Có safe audit với metadata tối thiểu.
- Nêu được giới hạn của external copies/physical sanitization.
- Không tuyên bố verified ngoài scope, không làm mất dữ liệu cần giữ.

## 33. Checklist triển khai Deletion verification

### A. Yêu cầu và policy

- [ ] Đã xác minh requester/authority và tenant/subject scope.
- [ ] Đã xác định data categories, purpose, source and derived assets.
- [ ] Đã review retention, legal/preservation holds và nghĩa vụ khác.
- [ ] Có disposition riêng cho delete/restrict/retain/hold/anonymize khi phù hợp.
- [ ] Không tự xóa records cần giữ hợp lệ hoặc giữ vô hạn dữ liệu hết purpose.
- [ ] Có owner, policy version và target deadlines.
- [ ] Không nhận field `isApproved` tự khai từ caller làm authority.
- [ ] Có phương án thông báo kết quả phù hợp mà không overclaim.

### B. Data inventory và deletion graph

- [ ] Inventory primary DB, replica, materialized views, partitions và warehouse.
- [ ] Đã tìm object versions, previews, thumbnails, OCR và export bundles.
- [ ] Đã tính Redis/local caches, API gateway, CDN, browser/mobile offline.
- [ ] Đã tính search index, RAG chunks, embeddings và model artifacts nếu có.
- [ ] Đã tính Kafka/outbox/DLQ/retry logs và archived events.
- [ ] Đã review backup/DR snapshots và restore paths.
- [ ] Đã biết dữ liệu nào xuất sang email/vendor/partner và những giới hạn xác minh.
- [ ] Data lineage có đủ thông tin để resolve targets/asset versions.
- [ ] Có kết quả `SCOPE_INCOMPLETE` khi inventory thiếu hoặc stale.

### C. Thực thi xóa

- [ ] Mỗi target có action và postcondition rõ trước execution.
- [ ] Có safe transaction boundary và idempotency/retry.
- [ ] Không tạo public temp copies hoặc log raw payload khi xóa.
- [ ] Không coi soft delete là physical purge.
- [ ] Đã xử lý object versioning và retention locks theo provider.
- [ ] Không cho old events/restore tái tạo dữ liệu đã xóa.
- [ ] Có deletion epoch/generation hoặc cơ chế chống replay tương đương.
- [ ] Có giới hạn quyền của worker/handler và rollback/recovery strategy.
- [ ] Không xóa nhầm các records ngoài scope hoặc phá legal holds.

### D. Verification

- [ ] Đã xác minh commit và read-after-delete bằng đúng subject/tenant/store.
- [ ] Verifier có quyền quan sát đúng nhưng chỉ trong scope được phê duyệt.
- [ ] Query trả 0/HTTP 404 không được tin khi thiếu target identity/coverage.
- [ ] Timeout, auth failure và inconclusive đều trả UNKNOWN/RETRY, không pass.
- [ ] Có kiểm tra replica/index/cache convergence theo deadline.
- [ ] Có kiểm tra object versions/delete markers và pagination.
- [ ] Có kiểm chứng API/download/read paths theo principal phù hợp.
- [ ] Có kiểm tra per-consumer outcomes, không chỉ event published.
- [ ] Có kiểm thử against stale upsert, replay và data resurrection.
- [ ] Có backup restore reconciliation trước cutover.
- [ ] Có đánh giá crypto-erasure/sanitization riêng nếu được sử dụng.
- [ ] Có review vendor attestation về scope, thời gian và limitations.

### E. Evidence, logging và lifecycle

- [ ] Evidence ghi case/target/method/time/scope/outcome/policy.
- [ ] Không lưu raw learner PII, document, signed URL hoặc credentials vào audit.
- [ ] Có integrity/access control và retention cho deletion ledger/evidence.
- [ ] Có phân biệt `REQUESTED/EXECUTED/VERIFIED/PARTIAL/EXCEPTION`.
- [ ] Có owner và next action cho mọi target failed/unknown.
- [ ] Có logic xử lý hold hết hạn và backup lifecycle.
- [ ] Có monitor overdue targets và vendor confirmations.
- [ ] Có review khi data flow/provider/retention policy/backup changes.
- [ ] Không claim bản sao offline ngoài quyền đã biến mất.
- [ ] Có tình huống phục hồi sau over-deletion mà không resurrect dữ liệu bị xóa hợp lệ.

### F. Kiểm thử vận hành

- [ ] Positive tests bảo đảm unaffected records và legally retained records vẫn đúng.
- [ ] Negative tests chống wrong tenant, stale approval, missing target và RLS false success.
- [ ] Negative tests cho replica lag, search stale, CDN cache, object old versions.
- [ ] Negative tests cho DLQ replay, consumer retry, restore ledger missing.
- [ ] Negative tests cho vendor ack chưa đủ scope, verifier thiếu quyền.
- [ ] Test data synthetic, không tải hồ sơ production để “chứng minh xóa”.
- [ ] Có diễn tập incident khi dữ liệu tái xuất hiện sau khi báo đã xóa.
- [ ] Có tiêu chí closure theo verified scope và residual limitations.

## 34. Ghi nhớ

**Deletion verification là khả năng chứng minh bằng bằng chứng có phạm vi rằng một deletion policy đã được thực thi đúng trên những dữ liệu, kho lưu trữ và đường truy cập được xác định — không phải chỉ một thông báo HTTP thành công hoặc một câu “đã xóa vĩnh viễn”.** Kiểm tra phải phân biệt **logical delete, physical purge, access revocation, cryptographic erasure, retention expiry và data copy outside control**.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, quy trình cốt lõi là **xác minh yêu cầu và purpose → kiểm kê nguồn, bản sao, lineage và các ngoại lệ giữ dữ liệu → lập per-target deletion plan → thực thi idempotent qua đúng quyền → kiểm tra postconditions trên DB, object versions, cache, index, warehouse, queue và vendor → đối soát backup/restore và chống resurrection → lưu evidence an toàn → ghi PARTIAL/UNKNOWN khi chưa đủ → theo dõi deadlines, retention và re-verification**.

Một hệ thống được thiết kế tốt sẽ **không tạo thêm raw copies để chứng minh xóa**, không xóa sai các record phải giữ, không âm thầm bỏ qua kho chưa thấy và không báo hoàn tất trước khi kiểm tra đúng các điều kiện bắt buộc. Khi một số bản sao bên ngoài hoặc lưu trữ bất biến chưa thể xác minh, kết luận cần nói rõ **đã kiểm tra ở đâu, bằng phương pháp nào, khi nào và còn giới hạn gì**.

**Tài liệu tham khảo định hướng:** NIST Privacy Framework và các khái niệm data lifecycle/minimization; NIST SP 800-88 về media sanitization và các cập nhật tiêu chuẩn áp dụng; OWASP Authorization, Logging và Data Protection Cheat Sheets; tài liệu chính thức của PostgreSQL về MVCC/WAL/backup/replication, tài liệu object versioning/lifecycle của cloud provider đang sử dụng, Kafka event/compaction semantics, cache/CDN/search/index APIs và Spring Boot/Spring Data cho integration. Các ví dụ SQL, Java, JSON, YAML, Mermaid, ID synthetic, trạng thái và deadline trong bài **chỉ nhằm đào tạo**, không tự là cơ chế xóa production, chứng nhận sanitization hay kết luận pháp lý. Cần đối chiếu phiên bản phần mềm, hợp đồng, retention/hold, quyền truy cập, quy trình vận hành và nghĩa vụ áp dụng trước triển khai.
