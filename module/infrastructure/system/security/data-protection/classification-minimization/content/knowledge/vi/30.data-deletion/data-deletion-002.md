# Soft delete

## 1. Soft delete là gì, và vì sao cần hiểu chính xác?

**Soft delete** (xóa mềm) là kỹ thuật **đánh dấu một bản ghi hoặc tài sản là đã bị xóa ở cấp logic** mà chưa nhất thiết loại bỏ ngay dữ liệu vật lý khỏi hệ thống lưu trữ. Thay vì thực hiện lệnh xóa hàng ngay lập tức, ứng dụng có thể ghi **deleted_at, deletion_state, deleted_by_safe_ref, deletion_reason_code** hoặc một bản ghi trạng thái tương đương. Những thao tác thông thường sau đó không còn trả tài sản ấy cho người dùng, trong khi quy trình được cấp quyền có thể xem trạng thái, hoàn nguyên hoặc thực hiện xóa vật lý theo chính sách.

Ví dụ: khách hàng yêu cầu xóa một địa chỉ giao hàng cũ. Hệ thống chuyển địa chỉ sang **SOFT_DELETED**, không còn cho tài khoản thông thường xem, chỉnh sửa hoặc chọn địa chỉ. Tuy nhiên, nếu record vẫn nằm trong database, backup, search index hay cache, **dữ liệu chưa biến mất về mặt vật lý**. Soft delete có thể phục vụ giai đoạn **ngăn sử dụng và điều phối xóa**; nó **không tự đáp ứng mọi yêu cầu xóa dữ liệu cá nhân** hoặc yêu cầu retention/disposition.

Bài **“Soft delete”** thuộc chương **Data deletion** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến mục đích sử dụng và phạm vi chia sẻ. Người học áp dụng **masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời**. Vì vậy, bài này xét soft delete từ góc nhìn **data governance, authorization, quyền riêng tư, kiến trúc hệ phân tán và kết thúc vòng đời dữ liệu**, không chỉ cú pháp SQL.

**Thông điệp then chốt:** **“Không thấy dữ liệu trong giao diện” không đồng nghĩa “dữ liệu đã được xóa”.** Soft delete là một trạng thái có mục đích, chủ sở hữu, quyền và thời hạn; xóa vật lý, bản sao dẫn xuất, backup, legal hold và thông báo hoàn tất phải được quản trị riêng.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **soft delete, hide/archive, logical deactivation, tombstone, hard delete, purge, anonymization, crypto-erasure và right-to-erasure workflow**.
2. Xác định soft delete có phù hợp với **record class, purpose, retention, legal hold và loại dữ liệu** hay không.
3. Thiết kế **state machine** có điều kiện, quyền truy cập và thời hạn chuyển trạng thái.
4. Tạo **schema, indexes, unique constraints và query filters** đúng khi có bản ghi đã xóa mềm.
5. Kiểm tra **subject/action/resource/tenant** cho delete, read, restore và permanent purge.
6. Bảo đảm **idempotency, concurrency, transactional outbox và chống dữ liệu sống lại** qua retry/replay.
7. Đồng bộ trạng thái với **cache, search, event streams, analytics, AI/RAG, file object, export, logs và backup**.
8. Xây quy trình xóa có **retention anchor, hold, downstream acknowledgment và evidence**.
9. Viết **policy YAML, SQL minh họa, pseudocode**, API contract và test matrix.
10. Đo **time to stop serving, deletion backlog, downstream purge, restore correctness** mà không tuyên bố quá mức.

## 2. So sánh soft delete với các khái niệm gần nhau

| Khái niệm | Điều xảy ra | Có thể còn dữ liệu gốc? | Lưu ý |
| --- | --- | --- | --- |
| **UI hide** | Chỉ ẩn khỏi màn hình | Có; API/search có thể vẫn trả | Không phải deletion control nếu backend không enforce |
| **Deactivation** | Tài khoản/tài sản không hoạt động | Có | Có thể cần giữ nghiệp vụ theo purpose khác |
| **Archive** | Chuyển sang storage/quyền/lifecycle ít sử dụng | Có | Archive không mặc nhiên là xóa |
| **Soft delete** | Mark trạng thái bị xóa và hạn truy cập thường lệ | Có | Phải định nghĩa phục hồi, TTL, quyền và purge |
| **Tombstone** | Marker về việc tài sản đã bị xóa/không còn hợp lệ | Có thể chỉ còn marker; các copy khác có thể còn | Thường dùng chống replay/replication |
| **Hard delete** | Xóa hàng/object khỏi một nơi lưu cụ thể | Có thể còn logs, replicas, snapshots, files | Phạm vi xóa phụ thuộc hệ thống |
| **Purge** | Dọn dữ liệu thật theo chính sách, có thể gồm nhiều hệ | Có thể còn bản hợp lệ theo exception | Cần evidence và phạm vi rõ |
| **Anonymization** | Biến đổi để không còn xác định cá nhân trong bối cảnh đánh giá | Không nhất thiết xóa bytes; chuẩn đánh giá chặt | Hash/mask đơn giản không chắc vô danh |
| **Pseudonymization** | Thay direct identifier, vẫn có thể liên kết | Có; thường vẫn cần quản trị | Không tự đồng nghĩa erased |
| **Crypto-erasure** | Làm ciphertext không thể giải mã bằng cách loại key thiết yếu khi điều kiện thỏa | Ciphertext/copy plaintext có thể còn | Đòi key granularity và dependency evidence |
| **Deletion request accepted** | Đã nhận yêu cầu xóa | Có | Không đồng nghĩa đã thực hiện |
| **Verified disposition** | Đã chứng minh các hành động trong scope đạt | Có thể có residual lawful copies được công bố | Phải báo rõ limits/holds |

### 2.1. Soft delete là chuyển trạng thái, không phải phương pháp xóa vật lý

Một câu lệnh **UPDATE status = 'DELETED'** vẫn giữ byte dữ liệu trong row, indexes, WAL/binlog và snapshot tùy hệ quản trị. Những đường query có thể tiếp tục đọc nếu không kiểm tra trạng thái. Tổ chức cần quyết định **khi nào xóa vật lý hoặc xử lý retention khác**, chứ không dừng ở một boolean.

### 2.2. Soft delete có thể hữu ích nhưng không phải lúc nào cũng cần

Trong một số use case, soft delete cho phép **undo do thao tác nhầm**, hỗ trợ quá trình kiểm tra và đồng bộ hệ phân tán. Nhưng với thông tin không cần giữ, lưu soft-deleted quá lâu có thể **tăng rủi ro, đi ngược data minimization hoặc nghĩa vụ erasure**. Không tạo “thùng rác” mặc định vô hạn cho mọi record.

### 2.3. Đừng gọi soft delete là “đã xóa vĩnh viễn”

Thông báo nên phân biệt **“đã ẩn/không còn sử dụng trong giao diện”**, **“đã lên lịch xóa sau khi kiểm tra điều kiện”**, **“đã xóa khỏi nguồn”** và **“đã hoàn tất disposition trong phạm vi xác minh”**. Ngôn ngữ thông báo phải khớp hành vi thật và nghĩa vụ áp dụng.

## 3. Khi nào nên chọn soft delete?

Soft delete phù hợp khi có **một nhu cầu cụ thể cho giai đoạn chuyển tiếp** giữa sử dụng và disposition.

| Tình huống | Soft delete có thể hữu ích? | Điều kiện cần |
| --- | --- | --- |
| User vô tình xóa draft | Có | Cửa sổ restore ngắn theo policy, không chứa dữ liệu quá hạn |
| Xóa địa chỉ giao hàng cũ | Có điều kiện | Ngừng dùng ngay; purge đúng thời điểm, copy propagation |
| Xóa tài khoản | Có thể là một bước | Phân biệt chấm dứt dịch vụ, nghĩa vụ giữ và erasure |
| Hủy một bài đăng công khai | Có | Unpublish/search/CDN invalidation; purge theo policy |
| Revoke tài liệu có chữ ký | Có | Audit/legal obligations có thể buộc giữ bản gốc riêng |
| Xóa token bị lộ | Soft delete thường **không đủ** | Revoke/disable credential thực tế và kiểm copies |
| Xóa tài liệu định danh nhạy cảm | Cẩn trọng | Restrict ngay, quyết định hold/retention và purge nhanh nếu cần |
| Hủy đơn có giao dịch tài chính | Có thể cho record nghiệp vụ, nhưng không tự xóa nghĩa vụ | Separately scoped legal/records retention |
| Xóa test data | Có thể không cần | Synthetic fixtures và disposable environment; tránh giữ vô hạn |
| Xóa log raw secret | Thường cần source suppression và disposition | Soft delete ở UI không chặn log reader |
| Làm sạch một object archive | Tùy mô hình | Object version, replicas, retention lock và key dependencies |

### 3.1. Phải có mục đích cho bản soft-deleted

Nếu vẫn giữ row sau khi ứng dụng ngừng phục vụ, hãy ghi mục đích: **recovery window được duyệt, xử lý tranh chấp, bảo tồn hợp lệ, đồng bộ hậu xử lý hay xóa có thể kiểm chứng**. Không giữ với lý do chung “để phòng khi cần”.

### 3.2. Cửa sổ undo khác retention bắt buộc

Một draft có thể được restore trong khoảng thời gian do product quyết định và policy duyệt; một tài liệu kế toán có thể chịu nghĩa vụ giữ riêng; dữ liệu thuộc yêu cầu xóa cá nhân có thể có thời hạn/điều kiện khác. **Không suy “mọi record xóa mềm được giữ 30 ngày” như quy tắc pháp lý chung.**

## 4. Đặt soft delete trong data lifecycle và data minimization

Soft delete thường diễn ra sau **Collect → Use/Process/Share → Store → Retention review**, nhưng có thể được kích hoạt bởi user, owner, automation hoặc yêu cầu pháp lý được xác minh. Mọi thao tác phải có **record class, owner, purpose, classification, lineage và disposition rule**.

~~~mermaid
flowchart TD
    COLLECT[Collect tối thiểu với purpose] --> STORE[Approved storage + classification]
    STORE --> USE[Use/share theo quyền]
    USE --> TRIGGER[User or lifecycle deletion trigger]
    TRIGGER --> VALIDATE[Validate actor, scope, hold, obligations]
    VALIDATE -->|Reject/invalid| ACTIVE[Remain ACTIVE with safe response]
    VALIDATE -->|Accept| MARK[SOFT_DELETED + stop ordinary access]
    MARK --> EVENT[Minimal idempotent state-change event]
    EVENT --> CACHE[Invalidate cache and read models]
    EVENT --> INDEX[Remove/restrict search, vector, AI context]
    EVENT --> EXPORT[Stop exports, notify authorized processors]
    MARK --> REVIEW[Restore eligibility and retention review]
    REVIEW -->|Authorized restore in window| RESTORE[Revalidate + restore]
    REVIEW -->|Disposition due, no hold| PURGE[Hard purge source and eligible copies]
    REVIEW -->|Hold/obligation| RESTRICT[Scoped preservation, no normal use]
    PURGE --> VERIFY[Reconcile evidence, backups, recipients, replay]
    VERIFY --> STATE[Verified disposition with disclosed residual scope]
~~~

### 4.1. Vòng đời không kết thúc ở database

Một row soft-deleted có thể vẫn xuất hiện trong **Redis, search index, data warehouse, event replay, email export, mobile offline, logs và backups**. Tất cả những bản này cần **đường ngừng sử dụng, cập nhật trạng thái hoặc xóa** theo purpose và khả năng thực tế.

### 4.2. Không giữ bản đã xóa để “dạy AI tốt hơn”

Nếu user xóa một hồ sơ khỏi use case ban đầu, không được tự tái sử dụng hồ sơ soft-deleted cho một purpose mới như training, analytics hoặc marketing. **Mục đích mới cần đánh giá độc lập**, không được dựa trên việc raw data “vẫn còn trong DB”.

## 5. Data classification, category và quyền riêng tư

Tài sản soft-deleted **không tự giảm mức nhạy cảm**. Một ảnh giấy tờ RESTRICTED vẫn cần bảo vệ tương xứng khi nằm trong thùng rác, snapshot, cache hoặc log.

| Loại dữ liệu | Soft delete phải xử lý gì? | Cần tránh |
| --- | --- | --- |
| PUBLIC/published content | Unpublish, search/CDN cache, version | Bản gốc/draft có thể khác nhãn |
| INTERNAL/operational record | Ngừng normal read, hạn admin restore | Không tự mở cho toàn bộ nhân viên |
| CONFIDENTIAL/personal_contact | Trạng thái ngừng sử dụng, contact ref/caches, purge | Soft-deleted contact vẫn gửi marketing |
| CONFIDENTIAL/financial_record | Giữ đúng chứng từ bắt buộc, hạn user access | Xóa nghĩa vụ kế toán chỉ vì user bấm delete |
| RESTRICTED/identity_document | Restricted evidence store, object versions, OCR/preview | Dữ liệu nguyên bản trong search/screenshot vẫn hiện |
| RESTRICTED/authentication_secret | Revoke/rotate/disable thực sự, kiểm copies | Chỉ đổi deleted_at của secret |
| AI/derived-sensitive | Propagate tới vector/chunks/prompt cache | Coi embedding là vô danh |
| UNKNOWN/REVIEW_REQUIRED | Bảo vệ tạm, điều tra dữ liệu/copies | Cho phép restore/public lại không kiểm tra |

### 5.1. Label không quyết định retention

Một hồ sơ RESTRICTED có thể cần xóa sớm hơn record INTERNAL phục vụ nghĩa vụ lưu hợp lệ. **Record class, processing purpose, retention anchor, obligation, legal hold và quyền của chủ thể** mới xác định thời hạn; classification chủ yếu quyết định **mức bảo vệ**.

### 5.2. Thay nhãn khi đang soft-deleted

Nếu classification nâng từ CONFIDENTIAL lên RESTRICTED trong lúc record đã bị xóa mềm, vẫn phải **review key domain, grants, backup/index/derived copies và quyền reviewer**. Khôi phục không được dùng label cũ chỉ vì trạng thái tại thời điểm delete từng khác.

### 5.3. Không đặt PII vào tombstone metadata

Một tombstone có thể chỉ cần **opaque asset ref, tenant scope, deletion version/event ID, policy reason code và timestamp**; không cần số điện thoại, địa chỉ hay chứng từ đang muốn xóa. Deletion event cũng là data asset phải có retention và IAM riêng.

## 6. State machine: ACTIVE, SOFT_DELETED, HOLD và PURGE

Một boolean **is_deleted** dễ tạo nhầm lẫn khi record có nhiều tình huống: bị ẩn, đang có hold, chờ downstream, có thể restore hay đã disposition. Với domain phức tạp, nên định nghĩa **lifecycle states** rõ ràng.

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> SOFT_DELETED: Authorized delete
    SOFT_DELETED --> RESTORE_REVIEW: Restore request during allowed window
    RESTORE_REVIEW --> ACTIVE: Approved restore and revalidation
    RESTORE_REVIEW --> SOFT_DELETED: Denied or expired
    SOFT_DELETED --> PRESERVATION_HOLD: Scoped legal/records hold
    PRESERVATION_HOLD --> SOFT_DELETED: Hold released, reevaluate
    SOFT_DELETED --> PURGE_PENDING: Retention/disposition due
    PURGE_PENDING --> SOURCE_PURGED: Primary removed
    SOURCE_PURGED --> DOWNSTREAM_PENDING: Copies still reconciling
    DOWNSTREAM_PENDING --> DISPOSED_VERIFIED: Evidence complete for defined scope
    DOWNSTREAM_PENDING --> DOWNSTREAM_PENDING: Retry/exception
    DISPOSED_VERIFIED --> [*]
~~~

### 6.1. Trạng thái phải tách “có thể phục hồi” và “có thể phục vụ bình thường”

**SOFT_DELETED** thường có nghĩa **user bình thường không đọc/chỉnh sửa/bán hàng/tìm kiếm nữa**, nhưng chưa chắc được phép restore. Tính restore eligibility phụ thuộc **policy, thời hạn, quyền, hold và rủi ro hiện tại**. Nếu người dùng đã có yêu cầu erasure hợp lệ hoặc đã hết retention, restore có thể bị cấm.

### 6.2. Những trạng thái cần phân biệt

| State | Trả cho user thường? | Ý nghĩa vận hành |
| --- | --- | --- |
| ACTIVE | Theo authorization | Đang dùng hợp lệ |
| SOFT_DELETED | Không | Đã ngừng phục vụ, chưa chắc xóa vật lý |
| RESTORE_REVIEW | Không | Có yêu cầu restore, chờ kiểm tra |
| PRESERVATION_HOLD | Không trừ workflow có quyền | Bảo tồn phạm vi bắt buộc, hạn sử dụng |
| PURGE_PENDING | Không | Đủ điều kiện disposition, đang chờ job |
| SOURCE_PURGED | Không | Nguồn đã xử lý; downstream chưa chắc |
| DOWNSTREAM_PENDING | Không | Chưa đủ evidence tất cả bản liên quan |
| DISPOSED_VERIFIED | Không | Đã xác minh xử lý trong phạm vi báo cáo |
| RESIDUAL_COPY_DECLARED | Không bình thường | Còn bản có căn cứ/giới hạn cụ thể |

### 6.3. Không ép tất cả record qua cùng state machine

Một token bị lộ có thể phải **revoke ngay** trước workflow dữ liệu, rồi purge secret references theo policy. Một record có nghĩa vụ giữ hợp lệ có thể chuyển thẳng sang **restricted archive/hold** mà không có cửa sổ undo. State machine phải được **áp theo record class và rule**, không biến biểu đồ minh họa thành chuẩn bắt buộc.

## 7. Metadata tối thiểu cho soft delete

Một schema phổ biến sử dụng **deleted_at**, nhưng trong hệ phân tán cần nhiều thông tin hơn để kiểm chứng và chống lặp.

| Field/metadata | Mục đích | Lưu ý bảo mật |
| --- | --- | --- |
| asset_safe_ref | Định danh bản ghi/copy | Opaque, không encode PII |
| tenant_ref | Chặn truy cập chéo tenant | Lấy từ identity và record scope |
| lifecycle_state | Trạng thái logic | Enum/state machine có version |
| deleted_at | Thời điểm được chuyển trạng thái | Không tự là retention deadline |
| deletion_request_ref | Liên kết yêu cầu hoặc trigger | Không ghi full request/body |
| deleted_by_safe_ref | Actor/service có thẩm quyền | Không nhúng raw email |
| deletion_reason_code | Lý do đã được chuẩn hóa | Không raw free-text PII |
| state_version | Concurrency và event ordering | Tăng đơn điệu per asset |
| policy_version | Rule dùng khi quyết định | Cần review khi policy thay |
| label_version | Classification có hiệu lực | Revalidate ở restore/purge |
| retention_anchor | Business event bắt đầu tính hạn | Không luôn là deleted_at |
| restore_eligibility_ref | Quy tắc cửa sổ undo/đối tượng | Không là quyền tự động |
| hold_ref | Hold có phạm vi | Chỉ lưu safe reference |
| purge_eligible_at | Mốc ứng viên disposition | Không bỏ qua review/hold |
| downstream_state | Còn bản nào đang xử lý | Hỗ trợ evidence và retries |

### 7.1. Lựa chọn NULL hay enum

Một schema đơn giản có thể dùng **deleted_at IS NULL** để biểu diễn ACTIVE; một schema phức tạp hơn dùng **state enum + timestamp**. Không được để **deleted_at không null nhưng state=ACTIVE** không có ý nghĩa rõ; cần constraints và migration/tests. Cột timestamp một mình không diễn tả **hold, purge, restore review hay downstream status**.

### 7.2. Tách metadata vòng đời khỏi business payload

Với dữ liệu nhạy cảm, có thể giữ **deletion ledger** chứa safe refs và policy action ngay cả khi payload đã bị purge, nhưng ledger phải có **purpose, authorization và retention riêng**, tránh tạo một “thùng rác raw PII” mới trong bảng audit.

## 8. Authorization: ai được soft delete và ai được xem bản đã xóa?

**Delete** là một action khác với **read, update, restore, export hoặc purge**. Có quyền sở hữu tài khoản không có nghĩa được xóa hồ sơ tài chính của tổ chức; là DBA không có nghĩa được restore chứng từ RESTRICTED ngoài vụ việc.

| Action | Kiểm soát cần |
| --- | --- |
| Soft delete own draft | Authenticated actor, ownership, purpose, policy |
| Delete shared workspace record | Scope, role, dependency/owner review |
| Delete customer record | Verified request, identity/authority, obligations and conflicts |
| Restore soft-deleted record | Separate authorization, current need/purpose và time window |
| Inspect deleted payload | Restricted operational/evidence role, audit |
| Force purge | Scoped lifecycle principal, hold check, separation khi cần |
| Apply/release hold | Approved records/legal authority, traceability |
| Export deleted record | DENY bình thường; explicit authorized evidence use |
| Bulk delete | Purpose, scope, two-person review hoặc limits theo risk |
| Rebuild/replay | Must respect latest deletion state and tombstone ledger |

### 8.1. Object-level authorization trước khi thay trạng thái

Không cho user xóa asset khác chỉ bằng cách thay **record_id trong URL**. Backend phải kiểm **identity → tenant → record relationship → action delete → purpose/constraint**, không chỉ xác minh JWT đã hợp lệ.

### 8.2. Deletion endpoint không phải “GET rồi UPDATE tùy ý”

Một API chấp nhận mọi id để set is_deleted có thể trở thành **phá hoại dữ liệu hàng loạt** nếu không có scope, rate limits, conflict checks và audit. Với thao tác nhạy cảm, cân nhắc **step-up, owner approval, batch guards và dry-run review** theo policy.

### 8.3. Restore là một quyền khác

Người từng tạo record có thể **không còn được phân công** hoặc purpose đã kết thúc. Restore phải **dùng authorization và classification hiện tại**, không đơn giản UPDATE deleted_at=NULL vì người gọi từng có quyền trước kia.

## 9. Query scoping: soft-deleted row phải vô hình ở mọi read path

**Nguy cơ phổ biến nhất của soft delete** là một số truy vấn lọc deleted_at nhưng các đường khác quên filter. Cần kiểm kê **single-record GET, list, search, count, aggregation, joins, admin/reporting, GraphQL resolvers, background jobs, CDC consumers, BI và AI tools**.

### 9.1. Query thông thường

~~~sql
-- SQL mang tính minh họa.
SELECT shipment_ref, status
FROM shipments
WHERE tenant_ref = :authorized_tenant
  AND shipment_ref = :authorized_shipment
  AND deleted_at IS NULL;
~~~

Chỉ thêm **deleted_at IS NULL** là chưa đủ nếu thiếu **tenant/record authorization**. Cũng không nên để frontend lọc deleted_at sau khi backend đã trả raw row.

### 9.2. Mẫu SELECT bị bỏ sót

| Đường | Kịch bản lỗi | Cách phòng |
| --- | --- | --- |
| GET /records/:id | Quên filter deleted_at | Repository/query policy và negative test |
| Search index | Result index chưa xóa | Tombstone propagation/invalidate |
| Count/aggregate | Soft-deleted records vẫn được cộng | Định nghĩa metrics và query scope |
| JOIN tables | Child rows còn active và lộ PII | Referential and lifecycle joins |
| GraphQL resolver | Direct lookup qua id | Field/object authorization và query scope |
| Export | Dùng SQL khác UI | Export action và deleted-state filter |
| ORM raw SQL | Bỏ bypass global filter | Repository conventions và code review |
| Admin panel | Quyền admin quá rộng | Separate restricted workflow |
| BI warehouse | Snapshot cũ không biết delete | CDC/state propagation và rebuild guards |
| AI RAG | Vector retrieval không lọc state | Delete/invalidate trước model |
| Cache | Return response cũ sau delete | Invalidate/TTL/state check |
| Mobile offline | Bản cache tiếp tục hiện | Revocation sync và limits |

### 9.3. ORM global filter không phải bằng chứng tuyệt đối

Một ORM có thể hỗ trợ **default scope/soft-delete annotation**, nhưng raw SQL, administrative queries, join tables và reporting có thể bypass. Cần **tests trên mọi đường đọc và defense in depth** ở repository, database policy khi phù hợp và API authorization. Không coi filter global là thay cho tenant/row-level security.

### 9.4. Physical row còn tồn tại nên backup/log cũng còn

Dù mọi API đều lọc đúng, privileged DB reader và backup restore có thể truy cập row. Vì thế soft delete phải đi cùng **storage encryption/IAM, log minimization, retention deadline và eventual disposition**.

## 10. SQL mẫu: schema và soft-delete constraint

Ví dụ PostgreSQL-like minh họa những vấn đề thường phát sinh. Không chạy trực tiếp vào production nếu chưa điều chỉnh schema, index migration, RLS, transaction, query plans và quyền.

~~~sql
CREATE TABLE saved_delivery_addresses (
    tenant_ref         TEXT NOT NULL,
    address_ref        TEXT NOT NULL,
    recipient_ref      TEXT NOT NULL,
    purpose_ref        TEXT NOT NULL,
    effective_label    TEXT NOT NULL,
    label_version      TEXT NOT NULL,
    lifecycle_state    TEXT NOT NULL DEFAULT 'ACTIVE',
    deleted_at         TIMESTAMPTZ NULL,
    deleted_by_ref     TEXT NULL,
    delete_reason_code TEXT NULL,
    state_version      BIGINT NOT NULL DEFAULT 1,
    retention_ref      TEXT NOT NULL,
    retention_anchor   TIMESTAMPTZ NULL,
    PRIMARY KEY (tenant_ref, address_ref),
    CONSTRAINT address_lifecycle_consistency CHECK (
      (lifecycle_state = 'ACTIVE' AND deleted_at IS NULL)
      OR
      (lifecycle_state <> 'ACTIVE' AND deleted_at IS NOT NULL)
    )
);

-- Chỉ ACTIVE rows mới được coi là tên hiển thị còn hiệu lực.
-- Index này không thay tenant/object-level authorization.
CREATE UNIQUE INDEX uniq_active_recipient_address
ON saved_delivery_addresses (tenant_ref, recipient_ref, address_ref)
WHERE deleted_at IS NULL;

-- Atomic update: chỉ soft-delete tài sản đang ACTIVE trong tenant được phép.
UPDATE saved_delivery_addresses
SET lifecycle_state = 'SOFT_DELETED',
    deleted_at = CURRENT_TIMESTAMP,
    deleted_by_ref = :actor_safe_ref,
    delete_reason_code = :approved_reason_code,
    state_version = state_version + 1
WHERE tenant_ref = :authorized_tenant_ref
  AND address_ref = :authorized_address_ref
  AND lifecycle_state = 'ACTIVE'
  AND deleted_at IS NULL
  AND state_version = :expected_state_version
RETURNING address_ref, state_version, deleted_at;
~~~

### 10.1. Vì sao cần state_version?

Nếu đồng thời có thao tác **update, restore và delete**, một **compare-and-swap hoặc optimistic locking** giúp tránh việc request stale ghi đè trạng thái mới. Nếu UPDATE trả 0 rows, cần phân biệt **đã delete idempotently, sai version, asset không tồn tại hoặc không có quyền**, nhưng không nên làm lộ sự tồn tại của object ngoài quyền.

### 10.2. Unique constraints và reuse key

Một constraint unique thông thường trên email/slug có thể cản tạo mới khi row cũ đã soft-deleted. **Partial unique index** trên ACTIVE rows là một lựa chọn khi nghiệp vụ cho phép dùng lại giá trị; nhưng **không phải mọi khóa đều nên tái sử dụng**. Stable business identifiers, chứng từ hoặc tham chiếu audit có thể phải giữ uniqueness qua toàn bộ vòng đời. Khi cho reuse, phải kiểm conflict khi restore.

### 10.3. Index và foreign key còn cần xem xét

Soft delete parent không tự cascade sang child như **DELETE vật lý**. Nếu parent soft-deleted nhưng child vẫn active, các API có thể lộ dữ liệu hoặc tạo orphan logic. Dùng **domain lifecycle policy** cho quan hệ parent–child và các bản dẫn xuất; không mặc định mọi child cũng phải xóa nếu có purpose/obligation riêng.

### 10.4. SQL minh họa chưa đủ cho hold

Schema trên chưa có đầy đủ **hold scope và purge workflow**. Điều kiện soft-delete có thể cho phép ngừng phục vụ trong lúc hold, còn việc **hard purge** phải kiểm hold ở nguồn thẩm quyền. Không tự thêm WHERE hold_id IS NULL theo một cột có thể stale mà không có consistency model.

## 11. Partial unique indexes và phục hồi bị xung đột

Khôi phục một row soft-deleted có thể **vi phạm uniqueness** nếu trong lúc row bị ẩn, người dùng đã tạo record khác có cùng email, slug, tên hiển thị hoặc ràng buộc nghiệp vụ.

### 11.1. Ví dụ

- Customer A xóa mềm địa chỉ có nhãn “Nhà”.
- Sau đó tạo địa chỉ mới cũng có nhãn “Nhà”.
- Một admin cố restore địa chỉ cũ.
- Nếu unique chỉ áp trên ACTIVE (tenant, customer, label), restore phải **kiểm xung đột và xử lý rõ**.

Không nên tự xóa bản mới hoặc overwrite dữ liệu chỉ để restore thành công. Có thể **DENY_CONFLICT, yêu cầu đổi nhãn/merge qua quy trình có thẩm quyền** hoặc khôi phục sang một định danh khác nếu domain cho phép.

### 11.2. Identity reuse có thể gây vấn đề bảo mật

Khi email/user handle được phép tái sử dụng, một record soft-deleted cũ có thể chứa **token, quan hệ, ACL, pending invitations hoặc credential references**. Restore hoặc reuse không được tự gắn quyền cũ vào người mới. Kiểm tra **account linking, session revocation, auth factors và tenant identity lifecycle** độc lập với soft delete.

## 12. API contract: “xóa thành công” phải nói đúng trạng thái

API thường dùng **DELETE /resource/{id}**, nhưng kết quả HTTP chỉ mô tả xử lý yêu cầu, không tự chứng minh payload đã purge khỏi mọi nơi.

| Response/tiến độ | Cách diễn giải có thể phù hợp |
| --- | --- |
| 204 No Content | Thao tác delete ở API đã được xử lý theo contract; phải nêu rõ là soft/hard |
| 202 Accepted | Đã nhận yêu cầu, xử lý downstream đang chạy |
| 404 Not Found | Không tồn tại hoặc không thể thấy theo authorization, tránh enumeration |
| 409 Conflict | Có xung đột lifecycle/version/obligation cần xử lý |
| 403 Forbidden | Không đủ quyền theo policy, tránh tiết lộ dữ liệu không cần |
| 429 Too Many Requests | Bulk abuse/rate control theo policy |
| Safe operation reference | Client có thể hỏi tiến độ tác vụ mà không thấy raw PII |
| Restore request accepted | Chưa chắc restore thành công; cần check eligibility và state |

### 12.1. Idempotency và tính lặp của DELETE

Một request **DELETE lặp** nên có semantic ổn định theo contract: nếu đã SOFT_DELETED, không tạo nhiều audit events, không gia hạn cửa sổ undo vô hạn và không kích hoạt downstream xóa trùng gây hại. Cần **idempotency key/operation ref** và tenant scope, tránh lưu raw request body để chống trùng.

### 12.2. Không lộ existence qua error messages

Một API có thể trả cùng thông báo an toàn cho **record chưa tồn tại hoặc ngoài quyền**, tránh người dùng đoán resource ID để biết người khác có hồ sơ. Nội bộ có thể lưu reason code chính xác trong **audit được hạn quyền**.

### 12.3. Operation status cần rõ ràng

Phản hồi nên dùng khái niệm như **SOFT_DELETED**, **DOWNSTREAM_PENDING**, **HOLD_REVIEW_REQUIRED**, **PURGE_COMPLETED_IN_SCOPE**, kèm hướng dẫn phù hợp. Không dùng text “permanently erased” khi mới set deleted_at.

## 13. Transactional integrity: ghi trạng thái và phát sự kiện

Trong hệ phân tán, cần bảo đảm **row được chuyển trạng thái và event cần thiết được tạo nhất quán**. Nếu database update thành công nhưng event không phát, search/cache còn dữ liệu; nếu event phát trước DB commit, consumer có thể xóa một record vẫn ACTIVE.

### 13.1. Transactional outbox

~~~mermaid
sequenceDiagram
    participant U as User/API caller
    participant S as Deletion service
    participant DB as Primary DB
    participant O as Outbox
    participant B as Event broker
    participant C as Consumers
    U->>S: DELETE asset ref with authorized task
    S->>S: Authz + scope + policy/hold review
    S->>DB: BEGIN: CAS ACTIVE -> SOFT_DELETED
    S->>O: In same transaction: minimal state-change event
    DB-->>S: COMMIT
    O->>B: At-least-once publish
    B->>C: Delivery of deletion event/version
    C->>C: Idempotent invalidate/purge state
    C-->>S: Status/evidence by safe ref
    S-->>U: Soft-deleted; downstream status tracked
~~~

### 13.2. At-least-once delivery đòi idempotency

Broker có thể gửi một event nhiều lần, consumer có thể retry hoặc reorder. Với một event loại **AssetSoftDeleted**, nên có **asset_safe_ref, tenant_safe_ref, state_version, event_id, action, effective_at, policy/version refs**; không nhúng raw payload của record. Consumer dùng **state_version hoặc monotonic sequence** chống một event UPDATE cũ làm dữ liệu sống lại sau delete.

### 13.3. Đừng lưu full payload trong outbox/DLQ

Một outbox chứa nguyên customer record để “debug khi xóa” là **bản copy PII mới**. Dùng **safe identifiers và policy refs**, người tiêu thụ có quyền truy cập catalog/lineage cần thiết. Retention cho outbox, retry, DLQ và event replay phải riêng, bảo vệ payload/headers và không vô tình sao chép thông tin đang xóa.

### 13.4. CQRS và event sourcing có semantics riêng

Trong một event-sourced system, soft delete có thể là **aggregate state bị đóng** hoặc event tombstone, không có nghĩa có thể xóa một sự kiện lịch sử bất biến ngay. Cần **data minimization ở event contracts ngay từ đầu, retention/erasure strategy cho event log và projection rebuild guards**; không chọn “append-only” để bỏ nghĩa vụ xử lý dữ liệu.

## 14. Cache invalidation và read-after-delete

**Cache có thể tiếp tục trả raw record** sau khi DB đã soft-deleted, đặc biệt khi TTL dài hoặc invalidation event bị trễ. Điều này làm soft delete không đạt mục tiêu ngừng sử dụng ngay.

### 14.1. Thiết kế phòng thủ

1. Delete action cập nhật **authoritative state** trong giao dịch.
2. Các read path nhạy cảm kiểm tra **version/state/authorization hiện tại** hoặc cơ chế tương đương trước serve khi policy yêu cầu.
3. Phát **invalidation event có version**, không raw payload.
4. Cache key dùng đúng **tenant, record, scope/purpose và version**, tránh cross-tenant reuse.
5. Định nghĩa **staleness/SLO** hợp lệ cho loại dữ liệu, không dùng một TTL chung cho mọi thứ.
6. Redis snapshots/persistent cache cũng là **copies** phải có vòng đời.
7. Khi purge, xóa/invalidate key và reconciling evidence.
8. Có negative tests cho **event delayed, duplicate, out-of-order và cache restore**.

### 14.2. TTL không bảo đảm ngừng phục vụ đúng hạn

Một cache có TTL 24 giờ vẫn có thể trả dữ liệu trong 24 giờ sau delete, trái một chính sách yêu cầu ngừng phục vụ ngay. Nếu yêu cầu nghiêm, phải dùng **state-aware reads hoặc synchronous gate** thay vì chỉ chờ TTL.

### 14.3. Không coi soft delete là data minimization của cache

Nếu cache giữ một full customer profile nhưng UI không hiển thị deleted rows, rủi ro vẫn tồn tại khi cache bị truy cập. Nên cache **tập trường tối thiểu** ngay từ đầu và có encryption/IAM theo nhãn.

## 15. Search index, CDN, browser cache và dữ liệu hiển thị

Một record soft-deleted thường phải **biến mất khỏi kết quả tìm kiếm, autocomplete, preview, recommendation và nội dung phục vụ qua CDN**, không chỉ khỏi SELECT ở primary DB.

| Hệ | Điểm cần xử lý |
| --- | --- |
| Search index | Remove/restrict document, snippet và autocomplete |
| Vector index | Xóa/invalidate chunk embeddings và metadata linked to asset |
| CDN | Invalidate cache/key, hạn signed URLs, xem edge copies |
| Browser cache | Cache headers, session-scoped storage, offline TTL |
| Mobile local DB | Revocation sync, app policy và bản offline |
| Analytics materialized view | Không tiếp tục xuất dữ liệu ngoài purpose, rebuild safeguards |
| API gateway response cache | Invalidation và tenant/authorization scoping |
| Recommendation store | Không dùng item bị xóa để gợi ý hoặc inference |
| Object preview service | Thumbnail/OCR text/preview file có life cycle riêng |
| BI report export | File đã phát cho đối tác có yêu cầu xử lý theo scope |

### 15.1. “Xóa khỏi search” chưa phải “xóa khỏi storage”

Index có thể được **ẩn trên query** trong khi raw text/segment vẫn tồn tại, và object source/backup còn đó. Ghi **search invisible** là một bước trong soft delete, không phải chứng nhận data erasure.

### 15.2. Browser offline và external copies khó thu hồi

Nếu user đã tải file về thiết bị trước soft delete, không thể chắc chắn xóa mọi byte đó từ server. Những kênh trong phạm vi quản lý có thể nhận revoke/sync/purge; với đối tác bên ngoài cần **request, agreement và evidence**, báo phần chưa xác minh.

## 16. File/object storage và versioned soft delete

Một ứng dụng có thể soft-delete **metadata row** tham chiếu tới PDF/ảnh nhưng object gốc vẫn ở bucket. Hệ thống object storage cũng có thể có **delete markers, object versions, retention locks** với semantics khác nhau theo nhà cung cấp. Cần phân biệt **ứng dụng ẩn file** với **storage đã xử lý mọi version**.

### 16.1. Ví dụ hồ sơ ảnh giấy tờ

- Metadata file được chuyển **SOFT_DELETED**.
- API preview/download từ chối ordinary access.
- Signed URL còn hợp lệ trước đó có thể vẫn truy cập trong thời hạn hoặc theo cách thực thi thực tế; cần đánh giá revoke và endpoint controls.
- OCR transcript, thumbnail, CDN, search và AI chunks phải bị hạn/truyền signal.
- Object versions/noncurrent versions có thể còn được backup.
- Disposition scheduler quyết định **purge những version không còn căn cứ giữ**, kiểm hold và key dependencies.

### 16.2. Object delete marker không nhất thiết xóa version

Trong một versioned bucket, thao tác DELETE có thể **tạo delete marker** nhưng không xóa noncurrent versions ngay. Không dùng tên API như bằng chứng xóa hoàn toàn. Luôn xác minh **object key, version IDs, replicas, storage tiers, policies và backup** theo semantics của nền tảng đang dùng.

### 16.3. Không lộ object qua direct URL

Một URL có chữ ký hoặc object public link có thể vẫn hoạt động dù metadata row soft-deleted. Hạn **TTL, method, object scope, IAM và đường cung cấp access**, cân nhắc gateway kiểm authorization cho các trường hợp cần thu hồi tức thời. **URL hết hạn không có nghĩa object hết thời hạn lưu**.

## 17. Referential integrity và cascading soft delete

Quan hệ giữa parent/child có thể không còn nhất quán khi parent bị soft-delete còn child vẫn ACTIVE, đặc biệt trong mô hình tài khoản → địa chỉ → đơn hàng, ticket → file đính kèm → OCR transcript.

### 17.1. Các lựa chọn

| Quan hệ | Quy tắc cần cân nhắc |
| --- | --- |
| Account → saved address | Địa chỉ có thể ngừng sử dụng khi account đóng |
| Account → financial invoice | Chứng từ có thể phải giữ theo nghĩa vụ riêng |
| Ticket → attachments | File có thể cần giữ để xử lý tranh chấp/hold |
| Evidence file → OCR/thumbnail | Derived data theo nguồn và purpose |
| Product → active orders | Không thể xóa lịch sử đơn chỉ vì sản phẩm bị ngừng |
| User → comments | Ẩn danh/cắt link hoặc giữ theo moderation/legal obligations |
| Shipment → event log | Minimal historical status có thể giữ; raw contact không cần |
| Customer → analytics aggregate | Aggregate có thể còn hợp lệ nếu không nhận dạng |

### 17.2. Cascading không phải luôn xóa con

Một **ON DELETE CASCADE** ở database chỉ chạy khi hard DELETE parent; soft delete chỉ UPDATE nên không tự kích hoạt. Và nếu kích hoạt thủ công, **không được xóa hóa đơn bắt buộc** chỉ vì tài khoản chủ thể xóa mềm. Cần **purpose/retention của từng record class**, rồi xác định hành động riêng.

### 17.3. Nguy cơ zombie child

Child vẫn được phục vụ qua direct ID dù parent bị xóa. Ví dụ một tài khoản đã soft-delete nhưng attachment API vẫn trả ảnh. Negative test phải kiểm **parent lifecycle state** hoặc authorization condition, không chỉ deleted_at của child.

## 18. Retention, legal hold và quyền xóa dữ liệu

**Soft delete thường là bước đầu trong vòng đời xử lý**, nhưng việc xóa vật lý, giữ hợp lệ hoặc ngăn sử dụng phải xuất phát từ **record class, purpose, retention trigger, legal hold và nghĩa vụ áp dụng**. Không gắn một thời hạn cố định cho mọi người hoặc suy từ nhãn.

### 18.1. Những yếu tố của retention rule

| Thuộc tính | Ý nghĩa |
| --- | --- |
| record_class | Loại hồ sơ: draft, contact, invoice, identity evidence... |
| purpose | Vì sao dữ liệu được giữ trong trạng thái soft-deleted |
| anchor | Sự kiện như ticket closed, delivery completed hoặc request accepted |
| restore_window | Nếu có, thời gian user có thể yêu cầu khôi phục hợp lệ |
| purge_eligible_at | Khi nào xét purge, không phải auto-delete bypass hold |
| hold/obligation | Nghĩa vụ giữ có phạm vi và người quyết định |
| disposition_action | Delete, archive có căn cứ, verified aggregate hoặc review |
| copy_scope | Source, replica, cache, index, exports, backup, vendor |
| policy_version | Rule nào áp ở thời điểm quyết định |
| reviewer/owner | Ai chịu trách nhiệm và xác minh |

### 18.2. Legal hold không cấp quyền sử dụng lại dữ liệu

Một record đang soft-deleted nhưng có legal hold có thể phải **bảo tồn một phạm vi** mà không phục vụ ở ứng dụng thông thường. Hold chỉ áp cho asset/fields/versions thuộc thẩm quyền; không tự giữ toàn bộ tenant vô hạn. Khi gỡ hold, cần **tính lại disposition từ policy hiện hành**, không tự restore về ACTIVE.

### 18.3. Right to erasure không được mô phỏng bằng một nhãn UI

Tùy luật, hợp đồng và hoàn cảnh, yêu cầu xóa có thể có ngoại lệ/điều kiện. **Privacy/Legal/Records** xác định xử lý trong từng trường hợp; kỹ thuật phải thực thi **đúng quyết định, ngừng processing sai mục đích và báo tiến độ trung thực**. Không trả lời “đã xóa” khi hệ thống chỉ set deleted_at mà vẫn giữ/tiếp tục xử lý raw PII không có căn cứ.

### 18.4. Không dùng retention của một nơi để suy tất cả nơi khác

Audit metadata, backup, event log, partner export và source record có thể có **purposes/anchors** khác nhau. Mỗi bản cần xác định hành động khi nguồn bị soft-deleted, và có thể hạn use trước khi tới hạn purge vật lý.

## 19. Purge scheduler và chuyển từ soft delete sang hard disposition

Một **purge scheduler** nên chủ động tìm record đến hạn, kiểm tra điều kiện, xử lý bản sao và ghi evidence. Không dùng một job quét đơn giản **DELETE FROM table WHERE deleted_at < now() - N** cho mọi loại dữ liệu vì **retention anchor, hold, dependencies, version và quyền** có thể khác.

### 19.1. Workflow đề xuất

1. **Select candidate** từ registry theo record class và disposition policy; không chỉ dựa vào deleted_at.
2. **Resolve current classification, retention, purpose và hold** từ nguồn có thẩm quyền.
3. **Verify authority và snapshot consistency**: không xóa record đang được restore hoặc đang cập nhật hợp lệ.
4. **Mark PURGE_PENDING**, ngừng phục vụ data ở normal readers và chặn tạo bản mới ngoài scope.
5. **Purge primary payload** trong transaction/batch phù hợp; giữ metadata tối thiểu của lifecycle nếu cần.
6. **Publish deletion event/tombstone** có safe refs và state version; bảo đảm retry/idempotency.
7. **Purge hoặc hạn sử dụng ở downstream**: cache, index, vector, preview, export, staging và consumer stores.
8. **Handle backup/DR** theo lifecycle/restore safeguards, không giả xóa tức thời mọi immutable backup.
9. **Reconcile acks và readbacks** từ các hệ có thẩm quyền.
10. **Report disposition state và residual copies** theo phạm vi, có owner cho exceptions.
11. **Monitor backlog, stale jobs, DLQ và retries**; không để PURGE_PENDING vô thời hạn.

### 19.2. Tại sao cần state_version và fencing?

Khi một worker lấy danh sách purge candidates rồi bị chậm, trong lúc đó một request restore hợp lệ có thể khiến record ACTIVE trở lại. Worker cũ **không được purge bản mới**. Cần check **expected state_version / lifecycle epoch** ngay trước delete; khi phiên bản không khớp phải ngừng và reevaluate.

### 19.3. Chạy purge theo batch

Batch nên có **bounded size, rate limits, checkpoint, idempotency, transaction isolation và retry policies** phù hợp. Nếu xóa lượng lớn gây lock contention hoặc ảnh hưởng replication, cần lập lịch và điều chỉnh throughput, nhưng **không lặng lẽ kéo dài retention** mà không có owner/exception. Dữ liệu nhạy cảm tới hạn cần được ưu tiên dựa trên risk và nghĩa vụ.

### 19.4. Không xóa ledger an toàn quá sớm

Một tối thiểu hóa ledger/tombstone có thể cần tồn tại đủ lâu để ngăn **backup restore, event replay, ETL backfill** làm sống lại record. Thời gian giữ ledger phải có **purpose/retention hợp lệ**, không lưu raw PII; không tự giữ vô thời hạn chỉ vì muốn đơn giản hóa kiến trúc.

## 20. Hard delete ở database: những gì thực sự bị xóa?

Lệnh **DELETE** loại hàng khỏi tập dữ liệu logic của database theo semantics của hệ quản trị; việc xóa byte vật lý khỏi data files, WAL, replicas, snapshots, SSD/volume và backups **không nhất thiết diễn ra ngay**. Cần phân biệt hai câu hỏi:

- **Access:** hàng còn truy xuất được qua query/API bình thường không?
- **Physical disposition:** các bản và dấu vết vật lý đã được xử lý như thế nào, trong phạm vi nào và khi nào?

### 20.1. MVCC và dữ liệu cũ

Một số database dùng **Multi-Version Concurrency Control (MVCC)**: version cũ có thể tồn tại vật lý cho đến khi cơ chế vacuum/compaction/garbage collection xử lý. Không diễn giải “SQL DELETE thành công” thành bảo đảm forensic erasure khỏi mọi media.

### 20.2. WAL, CDC và replication

Trạng thái trước/sau delete có thể được ghi vào **write-ahead log, binlog, change-data-capture, audit hoặc replication stream**; những nơi này có retention và IAM riêng. Nếu CDC từng phát raw PII, xóa row không xóa mọi event đã phát.

### 20.3. Object storage và tombstone vật lý

Trong object/version store, thao tác DELETE có thể chỉ tạo marker hay xóa một version cụ thể. **Không tự chọn lệnh “delete bucket” hoặc xóa key chung** làm giải pháp nếu còn dữ liệu hợp lệ, backup hoặc hold. Thực thi disposition phải theo **object/version inventory, quyền và chính sách**.

### 20.4. Bảo đảm hợp lệ phải dựa vào lớp phù hợp

Storage encryption/crypto-erasure/secure deletion có thể hỗ trợ rủi ro vật lý nhưng có điều kiện. Báo cáo nên mô tả cụ thể **primary record no longer queryable, object versions purged where feasible, backup aging schedule, key dependencies và downstream status** thay vì khẳng định một câu “không còn byte nào trên đĩa”.

## 21. Backup, snapshots và restore sau soft delete

Backup là **bản sao có mục đích phục hồi**; nó có thể chứa row trước khi soft-delete hoặc trước purge. Các bản backup có thể immutable, có retention khác primary và key version riêng.

| Tình huống | Rủi ro | Biện pháp |
| --- | --- | --- |
| Restore snapshot trước delete | Record đã xóa sống lại | Reapply deletion ledger trước mở dịch vụ |
| Restore trước label upgrade | Quyền truy cập theo nhãn cũ | Reapply current label và policy |
| Backup chỉ chứa primary DB | Cache/index có thể rebuild từ source cũ | Rebuild guards và new deletion replay |
| Key version cũ bị destroy | Không restore được bản phải giữ | Key dependency mapping và restore drill |
| Backup vẫn giữ raw PII | Soft delete ở primary không bao phủ backup | Policy backup retention, encryption, IAM |
| Backup được phục hồi lên staging | Raw sensitive dataset được copy sang nơi yếu | DR environment controls và cleanup |
| Snapshot với deleted_at NULL | Record bị coi ACTIVE dù đã purge ở prod | Restore reconciliation và serving gate |
| Retention lock/immutability | Không xóa từng record ngay được | Time-bound protection, expiry, residual declaration |

### 21.1. Trình tự restore an toàn

1. Restore vào **khu vực cô lập**, không kết nối ngay vào đường phục vụ.
2. Kiểm tra **quyền restore và key version** theo approved DR plan.
3. Đồng bộ **current deletion/hold/correction/classification ledger** từ nguồn có thẩm quyền.
4. Replay/cập nhật **soft-deleted và hard-purged states**, chống phục hồi dữ liệu đã disposition.
5. Đánh giá indexes, caches, object references và các materialized views.
6. Kiểm tra **authorization hiện hành**, không tái cấp grant cũ chỉ vì snapshot có.
7. Chỉ sau **verification** mới cho traffic/workload sử dụng bản restore.
8. Ghi **restore drill outcome**, gaps và residual copies.

### 21.2. Backup không tự cho phép giữ vô hạn

Một backup giữ hợp lệ để phục hồi vẫn phải có **retention policy, owner, encryption, access limitations và key lifecycle**. Nếu có nghĩa vụ xóa, cần thiết kế phương thức đáp ứng phù hợp với quy định áp dụng, như **giới hạn sử dụng và reapply deletion khi restore, xóa bản backup khi đến hạn**. Không tự tuyên bố đã xóa khỏi backup nếu chưa thực hiện hoặc chưa thể xác minh.

### 21.3. RPO/RTO khác retention

**Recovery Point Objective** và **Recovery Time Objective** định nghĩa mục tiêu phục hồi, không phải thời hạn phải giữ raw personal data. Chỉ vì hệ thống backup mỗi giờ không có nghĩa phải giữ từng bản lâu dài.

## 22. Crypto-erasure: khi nào là một phần của disposition?

**Cryptographic erasure** có thể khiến ciphertext không thể được giải mã khi khóa thiết yếu bị hủy an toàn theo mô hình được thiết kế. Nhưng soft delete **không tự kéo theo** crypto-erasure, và key destruction sai có thể phá các dữ liệu còn hợp lệ.

### 22.1. Những câu hỏi bắt buộc

- DEK/key được dùng **riêng cho record/domain nào**, có lẫn data cần giữ không?
- Có bản sao **plaintext** trong logs, caches, exports, screenshots hoặc AI provider không?
- Có **wrapped DEK copies, old KEK versions, backup key material, imported keys** nào?
- Key provider báo **disabled, scheduled-for-deletion hay destroyed**? Semantics có được xác minh không?
- Đang có **hold, legal obligation hoặc recovery dependency**?
- Hủy key có làm **mất dữ liệu của tenant khác** không?
- Đã có **approved destruction workflow, evidence, rollback limitations** chưa?

### 22.2. Phản ví dụ

Một KEK chung bảo vệ toàn bộ 50.000 hồ sơ; user muốn xóa một record. Hủy KEK sẽ làm **50.000 record mất khả năng giải mã**, trong khi một file CSV đã gửi bên ngoài vẫn còn raw record của user. Đây **không phải erasure đúng scope**.

### 22.3. Key rotation không là disposition

Rotation có thể tạo key material mới cho dữ liệu mới; bản cũ vẫn dùng version trước. Rewrap chuyển DEK sang KEK khác không nhất thiết xóa raw payload. **Không báo “xóa an toàn vì đã rotate key”** trừ khi toàn bộ key/ciphertext/plaintext lineage đã được kiểm chứng theo kiến trúc thực.

## 23. Event replay, backfill và chống dữ liệu “sống lại”

Một record có thể đã được soft-delete rồi hard purge nhưng được tạo lại do **consumer replay, ETL backfill, restored archive, delayed event, retry worker hoặc offline sync**. Đây là rủi ro trọng tâm của deletion trong hệ phân tán.

### 23.1. Ví dụ thứ tự lỗi

1. Consumer nhận **CustomerCreated v1** và lưu record.
2. Source phát **CustomerSoftDeleted v5**; consumer ẩn/xóa theo policy.
3. Một job import cũ chạy lại **CustomerCreated v1**.
4. Nếu consumer chấp nhận event cũ vô điều kiện, record **ACTIVE trở lại**.

### 23.2. Version-aware tombstone

Một metadata tombstone có thể ghi **asset safe ref, tenant, latest deletion state_version, event timestamp, lifecycle epoch và policy reference**. Consumer từ chối hoặc bỏ qua event có version nhỏ hơn/không hợp lệ. Trong kiến trúc có event ordering phức tạp, có thể cần **source authority lookup, fencing tokens hoặc monotonic sequence riêng cho aggregate**, không tin timestamp client.

### 23.3. Tombstone retention phải xét horizon

Nếu hệ thống cho phép replay dữ liệu từ nhiều năm trước nhưng tombstone chỉ giữ vài giờ, nguy cơ hồi sinh tăng. Retention của tombstone/deletion ledger phải **phù hợp thời gian replay/restore được phép, data minimization và nghĩa vụ xóa**, với cơ chế kiểm soát thay thế nếu không thể giữ lâu.

### 23.4. Consumer phải xác nhận kết quả, không chỉ nhận event

Một ACK ở broker nghĩa là consumer **đã nhận/commit message** theo semantics của broker, không tự chứng minh **search index đã purge, export đã thu hồi hoặc provider đã xử lý yêu cầu**. Cần **application-level outcome/evidence** và reconciliation, tách network success khỏi data disposition.

## 24. AI/RAG, search, vector store và dữ liệu dẫn xuất

Một hồ sơ soft-deleted vẫn có thể tồn tại dưới dạng **OCR text, embeddings, chunks, prompt context, generated summary, meeting transcript, model feedback hoặc evaluation set**. Vì vậy ứng dụng có AI phải giữ **source-to-derived lineage và người chịu trách nhiệm xử lý**.

### 24.1. Các điểm cần hành động

| Derived asset | Sau soft delete cần gì? |
| --- | --- |
| OCR transcript | Hạn retrieval, purge/retention theo policy và source |
| Vector chunks | Delete/invalidate theo document/tenant version; kiểm retrieval |
| Embedding metadata | Không còn raw identifiers ngoài scope, purge/correction |
| AI prompt cache | Retention/recipient policy, không tiếp tục reuse |
| Conversation memory | Ngừng dùng theo scope, disposition khi phù hợp |
| Tool output | Không để raw soft-deleted payload vào logs và tool traces |
| Search snippets | Xóa/ẩn snippet, autocomplete và cached results |
| Summarized report | Đánh giá lại mức nhận dạng, purpose và retention |
| Training/evaluation dataset | Purpose và nghĩa vụ riêng; không mặc định được giữ |
| Third-party AI provider | Contract, data use, deletion request và evidence limitations |

### 24.2. Retrieval phải lọc trước model

Không gửi soft-deleted chunks vào model rồi yêu cầu “đừng hiển thị”. **Authorization, lifecycle state và classification** phải được áp **trước khi dữ liệu vào context**. Model instruction không thay retrieval ACL hoặc data deletion.

### 24.3. Vẫn có residual memory hoặc sản phẩm dẫn xuất

Không khẳng định có thể “xóa kiến thức” khỏi một model đã được huấn luyện bằng cách xóa một chunk ở vector DB. Đánh giá riêng **provider/training use, fine-tune artifacts và quyền xử lý**, nêu trung thực giới hạn của kỹ thuật và hợp đồng.

## 25. Partner, SaaS và bản copy ngoài tổ chức

Khi dữ liệu đã xuất sang **đối tác giao hàng, thanh toán, analytics, support SaaS, AI provider hoặc file share ngoài tổ chức**, soft delete trong primary DB không thể tự thu hồi bản đó.

### 25.1. Chuỗi hành động có thể cần

1. Xác định **recipient, tenant/account, purpose, dataset/fields và contract**.
2. Ngừng **các lần xuất mới** của asset soft-deleted.
3. Phát **request cập nhật/ngừng xử lý/xóa** theo contract và chính sách được duyệt.
4. Phân biệt **acknowledgment đã nhận yêu cầu** với **confirmation đã xử lý**.
5. Ghi trạng thái **SENT, ACKNOWLEDGED, CONFIRMED, REJECTED, UNKNOWN** có safe reference.
6. Với bên nhận có nghĩa vụ giữ riêng, đánh giá scope/retention theo thẩm quyền, không đòi hủy trái nghĩa vụ.
7. Đánh giá **backup/derived copies** bên nhận khi hợp đồng cho phép.
8. Escalate khi quá hạn hoặc không thể xác minh, ghi residual risk.
9. Không tái xuất bản gốc qua retry trong thời gian xử lý deletion.

### 25.2. Notification không chứng minh đã xóa bên nhận

Một HTTP 200 từ webhook hoặc email “đã tiếp nhận” **không là evidence xóa mọi bản**. Báo cáo trạng thái phải dựa trên **loại acknowledgment cụ thể**, scope và thời điểm.

### 25.3. Không tạo thêm bản sao để chứng minh xóa

Bản chứng cứ nên dùng **safe asset ref, policy ref, recipient status và audit metadata**, không gửi raw PII trong email hỏi đối tác “còn dữ liệu này không?” nếu không cần.

## 26. Observability, audit log và data minimization của deletion

Deletion workflow cần đủ evidence để điều phối retries, incident và quyền dữ liệu, nhưng không nên trở thành **kho lưu raw PII thứ hai**.

| Sự kiện | Nên ghi | Tránh mặc định |
| --- | --- | --- |
| Deletion request | Request safe ref, actor role/ref, time, scope | Full user document, địa chỉ |
| Policy decision | Rule/version, record class, status, reason code | Raw body hoặc matched text |
| Soft delete commit | Asset safe ref, new state version, timestamp | Before/after full record |
| Outbox delivery | Event id, subscriber, transport status | Payload khách hàng |
| Downstream purge | Copy ref, action, observed outcome | Bản copy PII trong log |
| Hold applied/released | Hold ref, authority, scope, dates | Chi tiết vụ án trong telemetry chung |
| Restore request | Actor/purpose/ref, decision, version | Raw restored content |
| Backup reconciliation | Snapshot ref, policy version, verification | Chụp màn hình PII production |
| Partner deletion | Recipient ref và trạng thái có căn cứ | Raw personal data gửi qua alert |
| Deletion verified | Scope, evidence refs, residual declaration | Tuyên bố 100% khi chưa biết copies |

### 26.1. Deletion ledger cũng có retention

Những tombstones, operation logs và audit metadata chứa **mối liên hệ tới một cá nhân** vẫn phải có purpose, access và thời hạn phù hợp. Có thể dùng **opaque references hoặc dữ liệu đã giảm**, nhưng không mặc định hash/opaque ID làm chúng hoàn toàn ẩn danh.

### 26.2. Không xóa audit bắt buộc chỉ để đơn giản

Trong một số use case phải giữ **bằng chứng tối thiểu về việc nhận/xử lý yêu cầu hoặc hồ sơ giao dịch** trong thời hạn hợp lệ. Phân biệt **payload mục tiêu xóa** với **audit metadata có purpose riêng**, không giữ full raw payload chỉ vì được gọi audit.

## 27. Policy-as-code: quy tắc Soft delete theo record class

YAML dưới đây là **mẫu nội bộ giả định**, không phải cú pháp chính thức của database, cloud/KMS hoặc một luật cụ thể. Những reference mang tên approved/reviewed phải được thực sự xác nhận trước khi vận hành.

~~~yaml
policy_id: classification-soft-delete-policy-v3
version: 3
state: APPROVED_POLICY
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Data deletion
topic: Soft delete

registries:
  asset_inventory_ref: trusted-data-catalog
  classification_ref: verified-effective-labels
  purpose_ref: approved-processing-purposes
  record_retention_ref: reviewed-record-class-retention
  legal_hold_ref: authorized-scoped-holds
  recipient_ref: approved-processor-and-copy-registry

defaults:
  no_verified_label: RESTRICT_AND_REVIEW
  no_approved_purpose: DENY_RESTORE_AND_NORMAL_USE
  no_record_relationship: DENY
  client_claimed_deleted_state: IGNORE
  unresolved_hold: NO_PURGE_UNTIL_REVIEW
  policy_engine_unavailable: FAIL_SAFE_NO_UNAUTHORIZED_RESTORE
  unknown_downstream_copy: REPORT_PENDING_NOT_COMPLETE

states:
  - ACTIVE
  - SOFT_DELETED
  - RESTORE_REVIEW
  - PRESERVATION_HOLD
  - PURGE_PENDING
  - SOURCE_PURGED
  - DOWNSTREAM_PENDING
  - DISPOSED_VERIFIED
  - RESIDUAL_COPY_DECLARED

controls:
  - id: DEFAULT_READ_EXCLUSION
    for_states:
      - SOFT_DELETED
      - RESTORE_REVIEW
      - PRESERVATION_HOLD
      - PURGE_PENDING
    require:
      - backend_record_state_filter
      - object_and_tenant_authorization
      - cache_index_invalidation
      - derived_retrieval_scope

  - id: DELETION_AUTHORIZATION
    action: soft_delete
    require:
      - authenticated_actor
      - authorized_tenant_and_record_relationship
      - approved_action_purpose
      - expected_state_version
      - safe_audit_reference

  - id: RESTORE_AUTHORIZATION
    action: restore
    require:
      - independent_restore_permission
      - current_purpose_and_relationship
      - restore_window_eligibility
      - effective_label_and_access_policy
      - uniqueness_and_dependency_checks
      - no_incompatible_erasure_or_hold

  - id: PURGE_ELIGIBILITY
    action: hard_purge
    require:
      - authoritative_record_class_retention
      - business_event_anchor
      - legal_hold_resolution
      - expected_state_version
      - downstream_disposition_plan

record_classes:
  - id: user.saved_address
    label_categories:
      - CONFIDENTIAL
      - personal_contact
      - delivery_address
    soft_delete:
      stop_normal_reads_immediately: true
      prohibit_new_business_use: true
      restore_rule_ref: approved-user-address-recovery-window
      purge_rule_ref: address-disposition-after-business-need
    downstream:
      - recipient_contact_cache
      - address_search_index
      - shipping_reference_views
      - backups_and_restore_ledger

  - id: support.identity_evidence
    label_categories:
      - RESTRICTED
      - identity_document
    soft_delete:
      stop_normal_reads_immediately: true
      key_domain_ref: approved-restricted-evidence-domain
      restore_requires_review: true
      purge_rule_ref: restricted-evidence-record-rule
    downstream:
      - document_object_versions
      - ocr_and_thumbnails
      - case_search
      - vector_retrieval
      - approved_backup_copies

  - id: financial.invoice
    label_categories:
      - CONFIDENTIAL
      - financial_record
    soft_delete:
      allow_user_hide: true
      preserve_required_accounting_record_by_separate_rule: true
      do_not_infer_erasure_from_ui_state: true
      purge_rule_ref: finance-records-authoritative-retention

  - id: service.credential
    label_categories:
      - RESTRICTED
      - authentication_secret
    soft_delete:
      require_immediate_credential_revocation_when_compromised: true
      secret_manager_workflow_required: true
      raw_secret_in_log: prohibited
      ordinary_restore: prohibited

events:
  type: AssetLifecycleChanged
  minimal_fields:
    - asset_safe_ref
    - tenant_safe_ref
    - state_version
    - lifecycle_epoch
    - operation_ref
    - action
    - effective_at
    - policy_version
  raw_payload_in_event: prohibited
  idempotency_required: true
  reject_stale_state_version: true
  deletion_guard_applies_to_replay_and_backfill: true

downstream:
  require_inventory_and_owner: true
  destinations:
    - cache_and_materialized_view
    - search_index
    - vector_index_and_ai_memory
    - object_versions_and_previews
    - broker_dlq_and_cdc
    - analytic_exports
    - processors_and_partners
    - backup_and_dr
  acknowledgment_not_equal_disposition_verified: true
  reconciliation_required: true

evidence:
  allowed:
    - safe_asset_and_operation_refs
    - state_and_version
    - effective_label_version
    - policy_and_retention_rule_refs
    - downstream_status
    - verification_method_and_time
    - scoped_residual_copy_reason
  prohibited:
    - raw_personal_contact
    - plaintext_credential
    - full_document
    - raw_ai_prompt
    - unredacted_deleted_payload

review_triggers:
  - changed_record_class_or_data_category
  - classification_or_purpose_update
  - retention_or_hold_change
  - added_cache_index_ai_or_export_copy
  - changed_restore_window_or_access_policy
  - new_provider_or_backup_region
  - deletion_incident_or_replay_resurrection
  - policy_or_evidence_expiry
~~~

### 27.1. Policy YAML không tự bảo đảm xóa

Một rule **stop_normal_reads_immediately: true** mới diễn tả mong muốn. Cần **application PEP, database/query filters, event outbox, index/cache consumer, backup safeguards và verification**. Nếu thực tế GET vẫn trả soft-deleted row, policy là chưa được thực thi.

### 27.2. Không dùng label để đặt số ngày xóa tùy ý

Các mục **restore_rule_ref/purge_rule_ref** phải được resolve tới retention registry đã được thẩm quyền duyệt. Không tạo một số ngày cố định cho RESTRICTED hoặc CONFIDENTIAL nếu chưa có căn cứ theo record class và nghĩa vụ.

## 28. Schema bổ sung: audit metadata và partial uniqueness

Ví dụ PostgreSQL-like sau minh họa **unique trên bản ACTIVE** và một bảng operation status tối thiểu. Không dùng như migration production chưa review.

~~~sql
-- Bảng ví dụ có tenant, business handle và lifecycle.
CREATE TABLE document_drafts (
  tenant_ref         TEXT NOT NULL,
  draft_ref          TEXT NOT NULL,
  owner_ref          TEXT NOT NULL,
  public_slug        TEXT NOT NULL,
  state              TEXT NOT NULL DEFAULT 'ACTIVE',
  state_version      BIGINT NOT NULL DEFAULT 1,
  deleted_at         TIMESTAMPTZ NULL,
  retention_rule_ref TEXT NOT NULL,
  label_version      TEXT NOT NULL,
  PRIMARY KEY (tenant_ref, draft_ref),
  CHECK ((state = 'ACTIVE' AND deleted_at IS NULL)
      OR (state <> 'ACTIVE' AND deleted_at IS NOT NULL))
);

-- Cho phép reuse slug sau soft delete nếu nghiệp vụ CHO PHÉP.
CREATE UNIQUE INDEX uniq_active_draft_slug
ON document_drafts (tenant_ref, public_slug)
WHERE deleted_at IS NULL;

-- Soft delete có optimistic locking, tenant scope và trạng thái.
UPDATE document_drafts
SET state = 'SOFT_DELETED',
    deleted_at = CURRENT_TIMESTAMP,
    state_version = state_version + 1
WHERE tenant_ref = :authorized_tenant_ref
  AND draft_ref = :authorized_draft_ref
  AND state = 'ACTIVE'
  AND state_version = :expected_version
RETURNING draft_ref, state_version, deleted_at;

-- Restore theo rule: vẫn phải thực hiện app authorization,
-- restore eligibility, hold and conflict checks trước transaction.
UPDATE document_drafts
SET state = 'ACTIVE',
    deleted_at = NULL,
    state_version = state_version + 1
WHERE tenant_ref = :authorized_tenant_ref
  AND draft_ref = :authorized_draft_ref
  AND state = 'SOFT_DELETED'
  AND state_version = :expected_version
RETURNING draft_ref, state_version;

-- Ledger không chứa bản sao raw document.
CREATE TABLE lifecycle_operations (
  operation_ref    TEXT PRIMARY KEY,
  tenant_ref       TEXT NOT NULL,
  asset_safe_ref   TEXT NOT NULL,
  lifecycle_epoch  BIGINT NOT NULL,
  operation_type   TEXT NOT NULL,
  policy_version   TEXT NOT NULL,
  status           TEXT NOT NULL,
  requested_at     TIMESTAMPTZ NOT NULL,
  updated_at       TIMESTAMPTZ NOT NULL
);
~~~

### 28.1. Restore UPDATE có thể lỗi unique constraint

Nếu một draft mới chiếm slug đã được giải phóng trong lúc draft cũ SOFT_DELETED, câu lệnh restore bị chặn bởi **partial unique index**. Ứng dụng phải trả **RESTORE_CONFLICT/REVIEW** và hướng giải quyết được duyệt; không xóa draft đang ACTIVE hoặc bỏ unique constraint vô điều kiện.

### 28.2. Không để application raw SQL bypass

Dù repository default luôn lọc state, direct SQL, admin reports và ORM scopes khác có thể không. Cần **tenant scope và lifecycle filter trong từng data path hoặc policy được kiểm chứng**, cùng negative tests. Trên hệ quản trị hỗ trợ, row-level security có thể bổ sung nhưng không thay checks theo purpose.

### 28.3. Vì sao retention rule không có duration hardcoded?

Để tránh gắn sai thời gian pháp lý vào code. Rule ID được resolve từ **record-class retention registry** và phải xét **anchor/hold** tại thời điểm disposition. Thời hạn có thể thay theo jurisdiction/contract/record type trong thực tế.

## 29. Pseudocode: yêu cầu soft delete có authorization và idempotency

Đoạn sau là **Python-like pseudocode minh họa**, với các services trừu tượng, không thực hiện truy cập dữ liệu thực. Production cần transaction isolation, input validation, rate controls, event versioning, retry semantics và audit privacy rõ.

~~~python
def request_soft_delete(actor, asset_ref, task_ref, request_ref, services):
    identity = services.identity.require_authenticated(actor)
    record = services.catalog.current_record(asset_ref)

    # Không tiết lộ sự tồn tại của record ngoài quyền.
    if record is None or not services.authz.can_delete(
        identity, record, task_ref
    ):
        return {"status": "NOT_AVAILABLE"}

    policy = services.lifecycle.active_rule(
        record.record_class,
        services.classification.verified_label(record),
        action="soft_delete",
    )
    if policy is None:
        return {"status": "REVIEW_REQUIRED", "reason": "missing_policy"}

    # Current purpose/hold/obligations là input của decision.
    decision = services.lifecycle.evaluate_delete(
        record, identity, policy, current_hold_registry=True
    )
    if not decision.may_mark_deleted:
        services.audit.metadata_only("delete_denied", record.safe_ref)
        return {"status": "REVIEW_REQUIRED", "reason": decision.safe_code}

    # Dedupe theo tenant + asset + action + operation ref.
    existing = services.operations.find_idempotent(
        tenant=record.tenant_ref,
        asset=record.safe_ref,
        action="soft_delete",
        operation_ref=request_ref,
    )
    if existing is not None:
        return services.responses.safe_operation_status(existing)

    # Giữ row state + minimal outbox event trong cùng transaction.
    with services.db.transaction() as tx:
        updated = services.repository.compare_and_set_state(
            tx=tx,
            asset=record.safe_ref,
            expected_version=record.state_version,
            from_state="ACTIVE",
            to_state="SOFT_DELETED",
            actor_ref=identity.safe_ref,
            policy_version=policy.version,
        )
        if not updated:
            return {"status": "CONFLICT_OR_ALREADY_DELETED"}

        operation = services.operations.record_metadata_only(
            tx=tx,
            asset_ref=record.safe_ref,
            request_ref=request_ref,
            new_state_version=record.state_version + 1,
            status="SOFT_DELETED",
        )
        services.outbox.append_minimal_lifecycle_event(
            tx=tx,
            event_type="AssetLifecycleChanged",
            asset_safe_ref=record.safe_ref,
            tenant_ref=record.tenant_ref,
            state_version=record.state_version + 1,
            lifecycle_epoch=record.lifecycle_epoch,
            operation_ref=operation.safe_ref,
        )

    # Consumers sẽ invalidate copies; không tự đánh dấu purge complete.
    services.audit.metadata_only("soft_delete_committed", operation.safe_ref)
    return {
        "status": "SOFT_DELETED",
        "operation_ref": operation.safe_ref,
        "downstream_state": "PENDING",
    }
~~~

### 29.1. Điều mã giả chưa tự giải quyết

- Database transaction/operation ID có thể có race, cần **unique constraints, isolation, idempotent receiver**.
- Nếu outbox/operation và source ở **nhiều databases**, phải dùng kiến trúc nhất quán hoặc reconciliation.
- Soft delete có thể được phép ngay trong hold nhưng **physical purge bị cấm**; rule là theo record class.
- Nếu DELETE request lặp lại, không gia hạn thời hạn undo hoặc tạo event trùng.
- Audit phải tránh serialize cả record/decision vì có thể chứa raw PII.
- Status SOFT_DELETED chưa chứng minh **cache/index/recipient** đã dừng phục vụ.
- Cần xử lý **concurrent update và restore**, stale operations và external recipients.

## 30. Pseudocode: restore có kiểm tra purpose, rights và conflict

~~~python
def restore_soft_deleted(actor, asset_ref, task_ref, services):
    identity = services.identity.require_authenticated(actor)
    record = services.catalog.load_restricted_lifecycle_view(asset_ref)

    if record is None or record.state != "SOFT_DELETED":
        return {"status": "NOT_RESTORABLE"}

    policy = services.lifecycle.active_rule(
        record.record_class,
        services.classification.verified_label(record),
        action="restore",
    )
    if policy is None or not services.authz.can_restore(
        identity, record, task_ref, current_relationship=True
    ):
        return {"status": "NOT_RESTORABLE"}

    if not services.lifecycle.within_approved_restore_window(record, policy):
        return {"status": "NOT_RESTORABLE"}
    if services.holds.prohibits_restore_or_new_use(record):
        return {"status": "REVIEW_REQUIRED", "reason": "preservation"}
    if services.erasure.already_requires_irreversible_disposition(record):
        return {"status": "NOT_RESTORABLE"}

    if not services.uniqueness.no_conflict_on_restore(record):
        return {"status": "RESTORE_CONFLICT"}

    with services.db.transaction() as tx:
        updated = services.repository.compare_and_set_state(
            tx=tx,
            asset=record.safe_ref,
            expected_version=record.state_version,
            from_state="SOFT_DELETED",
            to_state="ACTIVE",
            clear_deleted_marker=True,
        )
        if not updated:
            return {"status": "CONFLICT"}

        services.outbox.append_minimal_lifecycle_event(
            tx=tx,
            event_type="AssetLifecycleChanged",
            asset_safe_ref=record.safe_ref,
            tenant_ref=record.tenant_ref,
            state_version=record.state_version + 1,
            lifecycle_epoch=record.lifecycle_epoch + 1,
            action="RESTORED",
        )

    # Re-index dưới quyền/label hiện hành, không dùng bản stale.
    services.reconciliation.schedule_approved_rebuild(record.safe_ref)
    return {"status": "RESTORED_PENDING_RECONCILIATION"}
~~~

### 30.1. Đừng restore bằng cách sửa deleted_at từ admin console

Hành động UPDATE deleted_at=NULL không kiểm **current purpose, retention/erasure, uniqueness, grants, record ownership, child dependencies và downstream**. Restore phải có workflow và audit, chỉ trả nội dung sau khi các nghĩa vụ bảo vệ hiện tại được áp.

### 30.2. Restore không đồng nghĩa tái xuất bản cũ

Nếu một bài viết từng public bị xóa, restore có thể đưa nó về **draft/restricted review**, không tự publish ra web. Nếu dữ liệu khách từng bị xóa theo request hợp lệ, restore có thể không được phép ngay cả khi còn physical copy.

## 31. Pseudocode: purge với hold, fencing và reconciliation

~~~python
def process_purge_candidate(candidate_ref, worker, services):
    candidate = services.lifecycle.load_current_candidate(candidate_ref)
    if candidate is None or candidate.state != "SOFT_DELETED":
        return "SKIP_NOT_ELIGIBLE"

    retention = services.retention.current_rule_and_anchor(candidate)
    hold = services.holds.current_scoped_hold(candidate)
    if retention is None or hold.is_active_or_unknown:
        return "REVIEW_HOLD_OR_POLICY"

    if not services.retention.disposition_due(candidate, retention):
        return "SKIP_NOT_DUE"

    expected_version = candidate.state_version
    if not services.authz.lifecycle_worker_can_purge(worker, candidate):
        return "DENY"

    with services.db.transaction() as tx:
        locked = services.repository.acquire_versioned_purge_fence(
            tx=tx,
            asset=candidate.safe_ref,
            expected_state="SOFT_DELETED",
            expected_version=expected_version,
        )
        if not locked:
            return "RETRY_REEVALUATE"

        # Một recheck tránh xóa asset vừa được hold/restore.
        if services.holds.current_scoped_hold(candidate).is_active_or_unknown:
            return "REVIEW_HOLD"

        services.repository.purge_payload_or_apply_approved_disposition(
            tx=tx, candidate=candidate, rule=retention
        )
        op = services.ledger.record_minimal_purge_event(
            tx=tx,
            asset_ref=candidate.safe_ref,
            last_state_version=expected_version,
            lifecycle_epoch=candidate.lifecycle_epoch,
            outcome="SOURCE_PURGED",
        )
        services.outbox.append_minimal_lifecycle_event(
            tx=tx,
            event_type="AssetLifecycleChanged",
            asset_safe_ref=candidate.safe_ref,
            tenant_ref=candidate.tenant_ref,
            action="PURGED",
            lifecycle_epoch=candidate.lifecycle_epoch + 1,
            operation_ref=op.safe_ref,
        )

    services.downstream.schedule_purge_from_lineage(op.safe_ref)
    services.audit.metadata_only("source_purge_completed", op.safe_ref)
    return "DOWNSTREAM_PENDING"


def reconcile_purge(operation_ref, services):
    op = services.ledger.load(operation_ref)
    copies = services.lineage.required_copies_at_operation(op)
    outcomes = services.downstream.verified_outcomes(copies, operation_ref)

    if services.verification.all_required_completed(outcomes):
        services.ledger.mark_verified_in_defined_scope(operation_ref)
        return "DISPOSED_VERIFIED"

    services.ledger.record_residual_or_pending(outcomes)
    services.alerts.notify_owner_if_overdue(op, outcomes)
    return "DOWNSTREAM_PENDING"
~~~

### 31.1. Atomicity và external work

Không thể đưa việc xóa bên ngoài cloud/vendor vào một transaction database nội bộ thông thường. Vì vậy dùng **transactional state transition + outbox + idempotent consumers + retries + reconciliation**, và chấp nhận **eventual completion có theo dõi**, không giả có atomic all-or-nothing trên toàn internet.

### 31.2. Ledger và tombstone phải sống đủ lâu

Sau hard purge, dữ liệu nguồn không còn để kiểm event cũ. Consumer cần một **safe deletion guard/ledger** được quản trị để từ chối rebuild sai. Bản ledger phải nhỏ, không giữ raw PII và có retention được thiết kế cùng **maximum replay/restore horizon**.

### 31.3. Không hủy dữ liệu đang hold

Hệ thống hold có thể thay đổi sát thời điểm purge; cần policy/locking/decision authority phù hợp để tránh race. Nếu không xác minh được hold, **không purge theo phương thức phá hủy không thể đảo ngược**; báo REVIEW thay vì đoán là “không có hold”.

## 32. Negative tests và positive tests cho Soft delete

| Kiểm thử | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| User sai tenant soft-delete | Thay asset_ref tenant B | DENY/not-available, không đổi state |
| User có quyền xem nhưng không quyền delete | Role read-only | DENY |
| Client giả nhãn PUBLIC | Source RESTRICTED | Effective label thắng |
| Invalid record relationship | Ticket không còn assigned | DENY |
| Request DELETE lặp | Gửi cùng operation ID hai lần | Idempotent, không tăng version/TTL tùy tiện |
| Update và DELETE đồng thời | Stale state_version | Một hành động thắng, hành động còn lại conflict/retry |
| Restore khi đã hết cửa sổ | Record soft-deleted lâu | NOT_RESTORABLE |
| Restore sai purpose | Caller không còn nhiệm vụ | DENY |
| Restore khi có hold/erasure conflict | Hold cấm use hoặc erasure irreversible | REVIEW/DENY |
| Restore trùng unique slug | Slug đã được record mới dùng | RESTORE_CONFLICT |
| Restore kéo theo admin grants cũ | Quyền trước kia đã thu hồi | Không tái cấp quyền trái policy |
| GET detail bỏ filter | deleted_at non-null | API không trả raw |
| List có filter, GraphQL không có | Truy xuất qua resolver | Negative test FAIL nếu trả dữ liệu |
| Search index stale | Document vẫn được tìm | Remove/restrict trước serving |
| Redis stale cache | Cache giữ raw sau delete | Invalidate hoặc state gate chặn |
| CDN signed URL còn sống | Asset row soft-deleted | Tuyên bố đúng giới hạn; chặn/revoke khi policy yêu cầu |
| Child attachment vẫn active | Parent soft-deleted | Parent lifecycle guard và domain rule |
| Event từ outbox đến trễ | Consumer chưa xử lý | DOWNSTREAM_PENDING, monitor |
| Delete event bị duplicate | Broker at-least-once | Consumer idempotent |
| Old event sau delete | Version nhỏ hơn tombstone | Không recreate record |
| ETL replay sau purge | Snapshot cũ rebuild warehouse | Ledger/replay guard chặn hồi sinh |
| Purge worker stale | Record được restore trước batch | Fencing/check version ngăn purge |
| Soft-delete row có hold | Xóa khỏi UI nhưng bảo tồn hợp lệ | Ngừng normal use, không purge trái hold |
| Missing hold registry | Không kiểm được nghĩa vụ | REVIEW, không irreversible purge |
| Purge source xong index chưa xóa | Worker report success | Không gắn DISPOSED_VERIFIED |
| Backup trước delete được restore | Snapshot có ACTIVE row | Reapply deletion ledger |
| Key cũ bị destroy sớm | Backup cần version cũ | Dependency check chặn |
| Object versioned delete marker | Noncurrent version vẫn còn | Báo residual, không claim all erased |
| Signed URL hết hạn | Physical object còn | Lifecycle test phát hiện |
| Log raw before/after PII | ORM audit logs | Negative privacy test FAIL |
| DLQ chứa full deleted payload | Consumer failure | Data minimization test FAIL |
| AI RAG retrieval sau soft delete | Chunk còn trong vector DB | Không đưa vào model context |
| Partner chỉ ACK request | Chưa xác nhận xóa | Trạng thái acknowledged, không verified |
| Mobile offline stale | Thiết bị không sync | Giới hạn/owner, không khẳng định đã thu hồi byte |
| Soft delete credential | Token vẫn hợp lệ | Test fail; phải revoke đúng hệ |
| Soft delete invoice | Accounting hold vẫn cần | Ngừng user view, không xóa nghĩa vụ |
| Bulk delete không có limits | Hàng nghìn record ngoài task | DENY/approval, rate controls |
| Wrong retention anchor | Dùng deleted_at thay closing event | Purge rule test FAIL |
| Policy changed after delete | Record class rule mới | Reevaluate disposition và versions |
| Scanner API lỗi | Chưa thể xác minh copy | UNKNOWN/PENDING, không PASS |
| Orphan tombstone | Marker giữ vô thời hạn không owner | Retention/audit review |
| Anonymous aggregate sau xóa | Nhóm quá nhỏ | Re-identification risk review |

### 32.1. Positive tests

- User đúng quyền soft-delete một draft và **không còn thấy nó trong UI/API/search** trong điều kiện chính sách yêu cầu.
- User được cấp quyền khôi phục trong cửa sổ cho phép, dữ liệu trở lại đúng version, label và tenant, không ghi đè record mới.
- Record tài chính có nghĩa vụ giữ được **ngừng hiển thị thường lệ** nhưng có thể phục vụ audit hợp lệ.
- Purge hoàn tất với source, cache, index và partner trong scope; evidence được cập nhật đúng.
- Backup restore đúng dữ liệu phải giữ và **không hồi sinh record đã disposition**.
- Một event trùng/reorder không tạo bản mới; một lỗi worker được retry có kiểm soát.
- Metadata deletion ledger còn đủ chứng minh và không lộ raw PII.
- Nghiệp vụ hợp lệ không bị gián đoạn vượt ngưỡng đã duyệt.

### 32.2. Synthetic fixtures

Kiểm thử deletion nên dùng **dữ liệu tổng hợp**, không copy raw production profiles vào test logs/CI artifacts. Có thể tạo các record giả có label/category và tenancy đa dạng, không dùng credential thật. Điều tra với production phải có scope/approval và evidence tối thiểu.

## 33. Metrics và dashboard cho Soft delete

| KPI | Cách đo | Lưu ý |
| --- | --- | --- |
| **Time to stop serving** | Từ delete commit đến các read paths không trả record | Khác physical purge |
| **Soft-delete policy coverage** | Record classes có delete/restore/purge rules / classes cần | Rule được khai báo không chứng minh enforce |
| **Normal-read exclusion** | API/search paths pass tests / paths trong inventory | Shadow paths còn thiếu |
| **Downstream invalidation latency** | Từ soft delete event tới caches/index pass | Tách receipt và actual effect |
| **Restore eligibility accuracy** | Restore decisions đúng theo policy/hold/current rights | Không chỉ số restore thành công |
| **Purge backlog** | Assets đủ điều kiện nhưng chưa purge, theo age/risk | Hold hợp lệ báo riêng |
| **Source disposition coverage** | Source assets verified purged / assets due | Không gộp downstream |
| **End-to-end deletion verification** | Operations verified all required copies / due operations | Báo residual/unknown riêng |
| **Tombstone replay protection** | Backfill/replay tests không resurrect data | Test max replay horizon |
| **Backup restore safety** | Restore drills reapply current erasure/ACL/label | Encrypted backup có thể vẫn leak |
| **Data copy amplification** | Physical copies per logical asset/record class | Không coi mọi replica là thừa |
| **Partner deletion latency** | Request tới confirmed status trong hợp đồng | ACK không bằng confirmed |
| **Legal hold scope accuracy** | Holds được review có đúng assets/policy | Hold không tự giữ vô hạn |
| **PII in lifecycle logs** | Detection tests cho raw PII/secret | Không thấy pattern không chứng minh không có |
| **Soft-delete orphan age** | Rows soft-deleted không có owner/disposition plan | Không giữ “thùng rác” vĩnh viễn |
| **Unauthorized restore attempts** | Access decisions và investigation | Không tự kết luận mọi attempt là tấn công |
| **Version conflict rate** | Restore/delete concurrency conflicts | Cần phân biệt lỗi với bảo vệ đúng |
| **User task completion** | Xóa/undo/nhận kết quả hợp lệ theo use case | Deny-all không phải thành công |
| **Evidence freshness** | Các verifications còn hiệu lực | Snapshot cũ không chứng minh hiện tại |

### 33.1. Ví dụ đo kết quả

Một đợt xử lý có 1.000 requests soft delete: tất cả 1.000 được đánh dấu SOFT_DELETED và không còn trong API; 700 đã hoàn tất purge/copy verification trong scope, 150 còn backup theo retention được duyệt và áp restore safeguards, 100 đang chờ partner confirmation, 50 pending do lỗi consumer.

**Không nên báo “100% đã xóa hoàn toàn”.** Báo: **1.000/1.000 ngừng phục vụ trong scope đã test; 700 verified disposition, 150 residual backup có căn cứ, 100 partner pending, 50 downstream issues**. Nếu nhóm 150 được định nghĩa và báo riêng như exception hợp lệ, không tự gộp thành byte đã xóa.

### 33.2. Mẫu số phải rõ

Tỷ lệ verified phải có **scope, population, snapshot/time, unit và evidence requirement**. Không bỏ các UNKNOWN/EXCEPTION khỏi mẫu số required để KPI đẹp hơn. Phân tách **logical assets, physical copies và deletion operations**; nếu không, việc một asset có 10 bản sao dễ làm đếm sai.

## 34. Governance, ownership và change management

| Vai trò | Trách nhiệm |
| --- | --- |
| **Business/Product owner** | Xác định nhu cầu undo, hành vi UI/API và purpose |
| **Data owner** | Record classes, quyền xóa/khôi phục, dữ liệu cần giữ |
| **Data steward** | Inventory, verified labels, lineage và quality |
| **Privacy/Legal/Records** | Yêu cầu/ngoại lệ erasure, hold, retention, preservation |
| **Security architect** | Threat model, access controls và disposition assurance |
| **Application/API team** | Query scoping, idempotency, state machine, restore |
| **DBA/Storage team** | Schema, indexes, compaction và physical purge |
| **Messaging/platform team** | Outbox, retry, broker, DLQ, replay guard |
| **Cache/search/AI teams** | Invalidation, vector/search purge, derived copies |
| **KMS/crypto owner** | Key grants, rotation, crypto-erasure dependencies |
| **SRE/DR** | Scheduler, incident, monitoring và backup restore drills |
| **Partner/processor owner** | Deletion contracts, acknowledgments và evidence |
| **Audit/control assessor** | Kiểm chứng operation scope, limitations và evidence |

### 34.1. Những thay đổi cần review

- Thay **record class, purpose, classification label/category hoặc retention/hold rule**.
- Thêm **API, GraphQL resolver, search query, cache, analytics export, AI/RAG index hoặc new consumer**.
- Cho phép **recycle email/slug/user handle** hoặc thay unique constraints.
- Thay **object storage versioning, CDN, signed URL, backup/DR, key domain hoặc event retention**.
- Thêm **partner SaaS, region, tenant model hoặc processor**, thay contract xóa dữ liệu.
- Thay **soft-delete UI semantics, restore window, purge scheduler, idempotency keys hoặc event schema**.
- Có sự cố **resurrection, stale cache, unauthorized restore, data leakage hoặc hold conflict**.
- Evidence hết hiệu lực hoặc discovery thấy shadow copies.

### 34.2. Exception cần time-bound và minh bạch

Hệ thống legacy có thể không hỗ trợ purge từng record trong immutable snapshot. Exception phải có **asset/copy scope, owner, risk acceptance authority, lý do, compensating controls, expiry/review, kế hoạch migration và tình trạng yêu cầu xóa**. Không dùng exception để **tuyên bố xóa hoàn tất** hoặc vượt nghĩa vụ bắt buộc.

### 34.3. Bộ chỉ số quản trị không thay kiểm tra thực địa

Một policy YAML approved, framework soft-delete annotation hoặc dashboard xanh không tự đảm bảo **mọi route, backup, object version, vector chunk và recipient** đã chấp hành. Cần **runtime evidence, negative tests và reconciliation** theo phạm vi khai báo.

## 35. Case study: xóa địa chỉ giao hàng nhưng dữ liệu vẫn xuất hiện

**Bối cảnh:** nền tảng thương mại điện tử có CustomerService, ShipmentService, Support, Billing, Redis cache, PostgreSQL, Search, Kafka, data warehouse, AI assistant và backup. Khách hàng yêu cầu xóa một địa chỉ cũ. API CustomerService xử lý bằng cách:

~~~sql
UPDATE customer_addresses
SET deleted_at = CURRENT_TIMESTAMP
WHERE address_ref = :address_ref;
~~~

Sau đó frontend bỏ địa chỉ khỏi danh sách. Nhóm sản phẩm hiển thị thông báo “Địa chỉ đã bị xóa vĩnh viễn”. Hai tuần sau, khách vẫn thấy địa chỉ trong gợi ý giao hàng; Support AI trả đúng địa chỉ cũ trong hội thoại; một export CSV còn chứa bản ghi ấy.

### 35.1. Data map thực tế

~~~mermaid
flowchart TD
    UI[Delete address request] --> API[CustomerService]
    API --> DB[(PostgreSQL: deleted_at set)]
    DB --> CACHE[(Redis cached address profile)]
    DB --> SEARCH[(Address search/autocomplete index)]
    DB --> KAFKA[(Kafka change stream + DLQ)]
    KAFKA --> SHIP[(ShipmentService saved delivery view)]
    KAFKA --> WH[(Warehouse + CSV exports)]
    SEARCH --> RAG[(Support vector chunks/context)]
    DB --> BACKUP[(Snapshot/DR backups)]
    WH --> PARTNER[Partner copy if approved]
    CACHE --> RECOVERY[Outdated normal read]
    SEARCH --> RECOVERY
    RAG --> RECOVERY
~~~

### 35.2. Những sai lệch cần nhận diện

| Thành phần | Hiện trạng | Gap |
| --- | --- | --- |
| API DELETE | UPDATE deleted_at không kiểm tenant/ownership | IDOR/bulk modification risk |
| Database | Row vẫn tồn tại | Soft delete, chưa hard purge |
| API response | “Đã xóa vĩnh viễn” | Sai sự thật về disposition |
| Redis | Cache có TTL dài, không invalidate | Data tiếp tục được phục vụ |
| Search | Autocomplete không biết deleted_at | Stale index |
| Kafka | Full customer profile trong event/DLQ | Data minimization và retention gap |
| ShipmentService | Copy raw address sau giao hàng | Purpose/retention gap |
| Support AI | Chunk cũ vào model context | Retrieval/deletion propagation gap |
| Warehouse/CSV | Export vẫn dùng soft-deleted row | Oversharing và derived copy gap |
| Backup/DR | Snapshot trước delete | Resurrection risk |
| Partner | Chưa rõ bản nào đã phát và đã xóa | Recipient evidence gap |
| Logs | Raw address nằm trong error trace | Secondary copy gap |
| Restore | Có thể set deleted_at=NULL trực tiếp | Current authorization/hold bypass |

### 35.3. Thiết kế lại

1. **Xác định asset scope:** địa chỉ cụ thể thuộc tenant/user nào, có đơn giao chưa hoàn tất hoặc nghĩa vụ giữ riêng không.
2. **Phân loại dữ liệu:** CONFIDENTIAL/personal_contact và delivery_address trong taxonomy minh họa; verified label ở registry.
3. **Server-side authorization:** chỉ đúng chủ thể/workflow có quyền xóa; dùng request ref và state version.
4. **Soft-delete commit:** chuyển ACTIVE → SOFT_DELETED atomically, ghi minimal outbox event.
5. **Ngừng dùng ngay:** API read/search/checkout không còn phục vụ địa chỉ; cache invalidation + state gate.
6. **Chặn tạo copy mới:** exports, BI, RAG và event consumer chỉ dùng dữ liệu đủ purpose.
7. **Gửi downstream events:** version-aware tombstone tới search, Redis, ShipmentService, AI index và các bản sao trong scope.
8. **Review obligation:** địa chỉ có thể vẫn cần cho giao dịch đang thực hiện hoặc chứng từ khác, nhưng quyền dùng phải theo purpose đó, không tự khôi phục vào danh bạ.
9. **Retention/purge:** dùng authoritative anchor và hold registry; đến hạn thì purge source và derived copies theo scope.
10. **Restore:** nếu sản phẩm có cửa sổ undo hợp lệ, kiểm current actor/purpose/uniqueness/label và state trước khi phục hồi.
11. **Backup safeguards:** DR restore vào quarantine, apply deletion ledger trước serve.
12. **Evidence:** phân biệt SOFT_DELETED, DOWNSTREAM_PENDING và DISPOSED_VERIFIED; không báo xóa vĩnh viễn sớm.
13. **Incident assessment:** nếu raw data đã ra ngoài quyền, Security/Privacy điều tra và phối hợp nghĩa vụ liên quan.
14. **Regression tests:** kiểm mọi route, cache, exports, AI retrieval và replay/backfill.

### 35.4. Hai trường hợp phải xử lý khác nhau

**Trường hợp A – địa chỉ lưu trong sổ địa chỉ để dùng cho đơn tương lai:** có thể ngừng dùng và purge theo policy khi không còn căn cứ giữ. **Trường hợp B – địa chỉ nằm trên một chứng từ giao dịch còn nghĩa vụ lưu hợp lệ:** có thể hạn hiển thị và bảo tồn record chứng từ riêng, không xóa bằng thao tác xóa địa chỉ cá nhân nếu trái nghĩa vụ. Một address string xuất hiện ở hai record classes có thể có **purpose và retention khác nhau**; đừng áp một DELETE toàn cục thiếu phạm vi.

### 35.5. Báo cáo kết quả mẫu

Một báo cáo có trách nhiệm có thể viết: “Địa chỉ đã ngừng xuất hiện ở các API và cache thuộc phạm vi kiểm tra. Search và RAG được cập nhật theo deletion event. Dữ liệu nguồn đang trong giai đoạn lưu hạn chế theo retention rule; bản backup còn tới thời hạn đã duyệt, và mọi restore sẽ áp deletion ledger. Bản export ở partner đang chờ xác nhận.” Không dùng câu **“mọi byte đã xóa khỏi mọi nơi”** khi chưa xác minh.

## 36. Bài tập thực hành có đáp án định hướng

### 36.1. Đề bài

Một hệ thống quản lý hội viên có:
- **A:** Saved address, CONFIDENTIAL/personal_contact, có thể được soft-delete.
- **B:** Bản ghi thanh toán, CONFIDENTIAL/financial_record, có nghĩa vụ lưu riêng.
- **C:** Ảnh định danh cho dispute, RESTRICTED/identity_document.
- **D:** API token dùng cho webhook, RESTRICTED/authentication_secret.
- **E:** Bản tổng hợp có khả năng liên kết lại tới một hội viên, derived_sensitive.
- **F:** Bài đăng công khai được người dùng gỡ khỏi diễn đàn.

Hạ tầng gồm PostgreSQL, Redis, object versioning, Kafka/DLQ, Elasticsearch, vector DB, warehouse, signed URL cho ảnh, backup immutable và service AI của đối tác. Các team đang dùng cùng **is_deleted boolean**, mọi truy vấn thông thường không kiểm tenant, RESTORE chỉ set is_deleted=false và scheduler xóa row theo is_deleted=true sau một khoảng cố định. Dữ liệu B/C có legal hold đôi lúc; partner chưa hỗ trợ endpoint xác nhận xóa.

**Yêu cầu:**

1. Phân loại những tài sản cần **soft delete, immediate revoke, restricted preservation, hard purge hoặc separate retention**, nêu vì sao.
2. Thiết kế state machine cho A/F và các nhánh khác nhau cho B/C/D.
3. Đề xuất schema chứa **deleted_at, state_version, retention_ref, safe operation refs**, không lưu raw PII trong tombstone.
4. Xác định các **READ paths** cần lọc lifecycle state ở primary, index, cache, exports và AI tools.
5. Viết logic tenant/record authorization cho DELETE và RESTORE; phân biệt hai action.
6. Giải quyết xung đột partial unique index khi user tạo address mới trong lúc A soft-deleted.
7. Thiết kế **transactional outbox + idempotent event** với state_version và replay guard.
8. Viết workflow **purge batch** kiểm retention anchor, hold, version fencing và downtime.
9. Mô tả cách xử lý backup immutable và restore snapshot trước delete.
10. Phân biệt **source purged, downstream pending, residual lawful copies, verified disposition**.
11. Nêu ít nhất **15 negative tests**, gồm cross-tenant, GET bỏ filter, signed URL, AI index, delayed event, hold và partner ACK.
12. Đề xuất KPI đánh giá **time to stop serving, purge backlog, resurrection rate, downstream completion và user task completion**.

### 36.2. Đáp án định hướng

**Câu 1–2:** A có thể soft-delete rồi purge theo purpose/retention; F cần unpublish/index/CDN invalidation, có thể phục hồi theo rule; B có retention riêng theo chứng từ; C có hold/restricted evidence workflow; D cần **revoke/rotate ở credential manager** khi không còn hoặc bị lộ, không chỉ is_deleted; E phải đánh giá linkability/purpose và xử lý theo lineage.

**Câu 3–4:** Metadata cần owner/tenant, state + version, safe refs, label/policy/retention, hold và downstream statuses. Tất cả **GET/list/search/GraphQL/export/AI RAG** không được trả soft-deleted asset theo normal use. Lọc ở server, không chỉ UI.

**Câu 5–6:** DELETE kiểm current actor/action/resource/tenant/purpose; RESTORE kiểm độc lập current rights, window, hold, erasure và uniqueness. Nếu address mới chiếm cùng unique business key, **RESTORE_CONFLICT** và giải quyết có thẩm quyền; không overwrite.

**Câu 7–8:** DB transaction ghi state + outbox minimal event. Consumer idempotent, từ chối stale versions. Purge chọn candidate theo authoritative retention trigger, kiểm hold, version fence, xử lý source/derived copies và reconcile; không được coi event sent là done.

**Câu 9:** Restore phải **vào vùng cô lập**, reapply deletion/ACL/label/correction ledger rồi verify trước serving. Key cũ còn cần cho backup hợp lệ phải có dependency review, không hủy mù quáng. Immutable backup có thể tồn tại theo lịch đã duyệt nhưng không tự có quyền tiếp tục use raw data.

**Câu 10:** Trạng thái phải đúng phạm vi. Soft-deleted nghĩa là ngừng sử dụng bình thường; source purged chưa xóa mọi physical copies; partner ACK chưa là confirmation; final verified chỉ khi các bước bắt buộc đã được chứng minh hoặc có residual exceptions được công bố.

**Câu 11–12:** Test gồm client spoof tenant/label, unauthorized delete/restore, stale version, missing hold, unique conflict, parent-child, cache/index, signed URL, AI retrieval, replay, backup resurrection, raw logs, credential still valid, late partner ack, scheduler outage. Đo KPI cùng scope/time/denominator và phân tách valid holds/unknowns.

## 37. Những hiểu lầm thường gặp

| Hiểu lầm | Vì sao không đúng | Cách sửa |
| --- | --- | --- |
| “Soft delete là xóa dữ liệu vật lý.” | Row/object thường còn | Lifecycle/purge và evidence |
| “Ẩn khỏi UI nghĩa không còn dữ liệu.” | API/cache/search vẫn có thể trả | Server read-path enforcement |
| “deleted_at là đủ.” | Không diễn tả hold/restore/downstream | State/version và policy metadata |
| “Tất cả record có cùng TTL xóa.” | Purpose/retention khác nhau | Record class và anchor riêng |
| “Label RESTRICTED bắt buộc giữ lâu hơn.” | Label chỉ mức bảo vệ | Retention/obligation riêng |
| “Đã xóa mềm là đáp ứng erasure.” | Raw payload vẫn tồn tại và có thể dùng | Validate requirement, purge/disposition |
| “Có TDE nên giữ soft-deleted vô hạn.” | Encryption không tạo purpose | Time-bound retention |
| “ORM global filter bao phủ mọi query.” | Raw SQL/export/GraphQL bypass | Path inventory và negative tests |
| “Delete parent tự xóa child.” | UPDATE không chạy hard FK cascade | Domain lifecycle và lineage |
| “Chỉ cần cache TTL.” | Dữ liệu có thể phục vụ sai trong TTL | Invalidation/state-aware gate |
| “Xóa khỏi search nghĩa đã xóa hết.” | Primary/backup/versions còn | Multi-copy state tracking |
| “DELETE object đồng nghĩa mọi version gone.” | Versioned bucket có markers | Object/version evidence |
| “Signed URL hết hạn nghĩa file đã biến mất.” | URL và storage lifecycle độc lập | Expiry + object disposition |
| “Restore chỉ cần set deleted_at NULL.” | Current rights/hold/unique có thể đổi | Restore workflow độc lập |
| “Được đọc thì được khôi phục.” | Read/restore là quyền khác | Action-specific authorization |
| “At-least-once event luôn đến đúng thứ tự.” | Retry/reorder xảy ra | State version và idempotency |
| “Tombstone giữ ít thôi vì không có raw.” | Replay cũ có thể hồi sinh | Replay horizon và ledger policy |
| “Đã phát xóa event nghĩa downstream đã xóa.” | ACK không chứng minh outcome | Application-level reconciliation |
| “Source purge là mọi nơi đã xóa.” | Cache/AI/export/partner/backup còn | Disposition states theo scope |
| “Backup encrypted chắc không hồi sinh.” | Snapshot cũ có thể có ACTIVE | Restore safeguards |
| “Key rotation là crypto-erasure.” | Old keys/ciphertext/plaintext còn | Key dependency verification |
| “Xóa KEK chung là xóa đúng một người.” | Có thể hỏng dữ liệu nhiều người | Granular key/purpose review |
| “Hold nghĩa toàn bộ dữ liệu không cần xóa.” | Hold có scope/time/authority | Scoped preservation |
| “Partner HTTP 200 là họ đã xóa mọi copy.” | Có thể chỉ nhận request | Delivery/ACK/confirmed phân biệt |
| “Không ai yêu cầu restore nên giữ mãi cũng được.” | Retention/necessity còn áp | Purge scheduling và monitoring |
| “Báo cáo 100% bằng cách loại UNKNOWN.” | Méo mẫu số | Báo đầy đủ pending và exceptions |
| “Dữ liệu AI/embedding không cần xóa.” | Derived copies có thể nhạy cảm | Source lineage và retrieval/purge |
| “Đã xóa record nên có thể log full before/after.” | Log là bản copy PII mới | Metadata-only evidence |
| “Soft delete mọi token là đủ an toàn.” | Token có thể vẫn hoạt động | Revoke/rotate ở secret manager |

## 38. Checklist triển khai Soft delete

- [ ] Phân biệt **soft delete, archive/hide, hard delete, purge, crypto-erasure và verified disposition**.
- [ ] Mỗi record class có **owner, purpose, verified label/category, retention rule và legal hold logic**.
- [ ] Có quyết định rõ tại sao **cần giai đoạn soft-deleted** trước disposition.
- [ ] Không giữ bản ghi soft-deleted vô hạn nếu không có căn cứ.
- [ ] Metadata có **tenant, safe asset ref, state, state_version, operation ref, time, policy/label version**.
- [ ] Tombstone/ledger không giữ raw PII hoặc secret.
- [ ] State machine có đường **ACTIVE, SOFT_DELETED, RESTORE_REVIEW, HOLD, PURGE_PENDING, VERIFIED** phù hợp.
- [ ] DELETE được authorize theo **subject/action/resource/tenant/record/purpose**, không chỉ role.
- [ ] RESTORE dùng quyền và điều kiện khác DELETE.
- [ ] User thường không còn đọc/đưa soft-deleted record vào nghiệp vụ sau commit.
- [ ] GET/list/search/count/GraphQL/export/BI/AI paths có lifecycle filters và tenant guards.
- [ ] Không rely chỉ vào ORM global filter hoặc frontend CSS.
- [ ] Cache có invalidation/state gate phù hợp với SLO ngừng phục vụ.
- [ ] Search/vector indexes và autocomplete có xử lý deletion event.
- [ ] CDN, browser/offline caches và signed URLs được đánh giá như bản sao có limits.
- [ ] Child records, attachments, OCR, previews có domain cascade/retention riêng.
- [ ] API DELETE idempotent; repeated requests không gia hạn undo vô hạn.
- [ ] Ghi state và minimal outbox event trong một transaction khi có thể.
- [ ] Consumer idempotent, version-aware và chịu được duplicate/reorder events.
- [ ] Replay/backfill/restore có deletion guards để tránh zombie records.
- [ ] Partial unique indexes và restore conflicts được test theo business identifiers.
- [ ] Restore recheck current actor, purpose, label, hold, time window và uniqueness.
- [ ] Restore không tự tái public nội dung trước kia đã bị unpublish.
- [ ] Purge scheduler chọn candidate theo **retention anchor và policy**, không chỉ deleted_at.
- [ ] Worker purge có expected version/fencing để không xóa record vừa restore.
- [ ] Hold có thẩm quyền, phạm vi, review và không tự cấp quyền read/export.
- [ ] Khi có legal erasure/request, không tự tuyên bố hoàn thành chỉ vì soft delete.
- [ ] Hard purge/compaction/storage semantics được xác định theo provider.
- [ ] Object versions, noncurrent copies, replica và backups được inventory.
- [ ] Backup restore áp current deletion, ACL, label và correction ledger trước serving.
- [ ] Key/DEK/KEK dependencies được kiểm tra trước rotation/destroy.
- [ ] Crypto-erasure chỉ áp khi scope/key/material/copies đã được xác minh.
- [ ] Bản copy partner/SaaS có status và evidence, phân biệt ACK với confirmed.
- [ ] AI/RAG chunks, tool outputs, prompts và indexes có lineage/deletion policy.
- [ ] Raw source payload không xuất hiện thêm trong outbox/DLQ/logs sau delete.
- [ ] Deletion evidence có retention, IAM và metadata minimization riêng.
- [ ] Có positive tests cho delete/restore hợp lệ, availability và DR.
- [ ] Có negative tests cross-tenant, stale version, orphan children và read-path bypass.
- [ ] Có negative tests cache/index, signed URL, partner, backup, key và AI retrieval.
- [ ] Report rõ **SOFT_DELETED, SOURCE_PURGED, DOWNSTREAM_PENDING, DISPOSED_VERIFIED, residual copies**.
- [ ] KPI gồm time-to-stop-serving, purge backlog, downstream verification và replay protection.
- [ ] UNKNOWN/EXCEPTION được nêu rõ, không gộp như đã hoàn tất.
- [ ] Review khi thêm API/tenant, schema, storage copy, AI/partner, retention/hold hoặc restore flow.

## 39. Tổng kết: Soft delete là điểm khởi đầu của disposition có kiểm soát

Soft delete giúp ứng dụng **ngừng cho sử dụng một record mà chưa lập tức phá bỏ dữ liệu vật lý**, tạo điều kiện cho **undo hợp lệ, đồng bộ trạng thái và điều phối xóa**. Nhưng càng có nhiều copies, events, caches, backups, derived data và recipients, việc “đánh dấu deleted” càng dễ tạo **ảo giác an toàn** nếu các đường đọc vẫn phục vụ dữ liệu cũ hoặc dữ liệu có thể sống lại sau restore.

Một thiết kế đủ trách nhiệm cần đồng thời:
- **Data minimization:** trước khi lưu, giảm trường và bản sao không cần thiết.
- **Trusted classification và purpose:** biết mức bảo vệ và quyền sử dụng thật.
- **Authorization theo action:** DELETE, RESTORE, READ, EXPORT và PURGE là các quyền khác nhau.
- **State/version và idempotency:** chống race, duplicate/out-of-order event.
- **Downstream lineage:** cache, search, AI, exports, file versions và partner.
- **Retention/hold:** quyết định thời điểm xóa dựa trên record class/obligations.
- **Backup/restore safeguards:** không hồi sinh dữ liệu đã disposition.
- **Evidence:** xác minh từng bước và nêu giới hạn/residual copies.

**Ghi nhớ:** **Soft delete không đồng nghĩa đã xóa dữ liệu.** Nó là **một trạng thái lifecycle hạn chế sử dụng**, phải được theo sau bởi **retention review, purge thích hợp, propagation đến mọi bản sao và verification theo scope** khi điều kiện cho phép. Chỉ nên thông báo “đã xóa hoàn tất” khi trạng thái và bằng chứng thực tế hỗ trợ; không lấy một cột deleted_at, một HTTP 204 hay một event ACK để khẳng định **mọi dữ liệu đã biến mất**.


