# Database audit: thiết kế dấu vết truy cập và thay đổi dữ liệu có kiểm soát

## 1. Database audit là gì và giải quyết vấn đề nào?

**Database audit** là khả năng **ghi nhận, bảo vệ, truy vấn và đối soát bằng chứng về những hành động liên quan đến cơ sở dữ liệu**: ai hoặc workload nào đã làm gì, trên đối tượng dữ liệu nào, qua quyền và mục đích nào, vào thời điểm nào, từ đâu, kết quả ra sao và có ảnh hưởng gì tới dữ liệu hoặc cấu hình bảo mật. Audit không chỉ là một bảng có cột created_at và updated_at; nó là **hệ thống bằng chứng có phạm vi, tính toàn vẹn, kiểm soát truy cập và vòng đời riêng**.

Trong chương **Database** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, database audit hỗ trợ chính sách **phân loại và tối thiểu hóa dữ liệu** từ kiểm kê, nhãn nhạy cảm, mục đích xử lý, trường được chia sẻ đến masking, retention, xóa, bản sao, log và dữ liệu thử nghiệm. Ví dụ, khi một vai trò mới được cấp quyền SELECT bảng dữ liệu Confidential, audit phải giúp điều tra **ai phê duyệt và ai thực hiện thay đổi quyền**; khi một bản ghi bị xóa, audit phải cung cấp **bằng chứng hành động** mà không giữ lại nguyên nội dung cá nhân đã xóa.

Ví dụ: dịch vụ đặt lịch đa tenant lưu số điện thoại, giờ hẹn và ghi chú hỗ trợ. Một truy vấn bất thường đọc 100.000 bản ghi ngoài mục đích phục vụ lịch. Audit cần nhận diện **database principal, service/actor/tenant theo nguồn tin cậy, object, operation, outcome, count/limit hợp lý, correlation với request hoặc job** để điều tra; nó **không nên sao chép tất cả phone và notes** vào một kho log với quyền đọc rộng.

> **Nguyên tắc:** Ghi **đủ bằng chứng để chứng minh kiểm soát và điều tra**, nhưng **không ghi quá nhiều dữ liệu nghiệp vụ nhạy cảm**. Phân biệt giữa **hành động được ghi nhận**, **hành động thực sự thành công**, **quyền truy cập tiềm năng** và **những điều chưa quan sát được**; không tuyên bố “mọi truy cập đã được audit” nếu vẫn có đường truy cập không nằm trong phạm vi.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **database audit, application/business audit, change data capture (CDC), transaction log/WAL, access log và observability log**.
2. Xây dựng **threat model và audit policy** theo **data classification, mục đích, tenant, operation, đối tượng và mức rủi ro**.
3. Xác định **những loại sự kiện quan trọng**: SELECT/READ, INSERT/UPDATE/DELETE, DDL, GRANT/REVOKE, login/auth failures, bulk export, privileged access, backup/restore và policy changes.
4. Chọn đúng **nguồn evidence**: native DB audit, trigger, gateway, application service, cloud control plane, CDC và các log/collector liên quan.
5. Thiết kế **audit event schema tối thiểu**, có actor/workload attribution, tenant/object refs, timestamp, transaction/correlation, outcome và evidence source.
6. Biết giới hạn của **trigger trong transaction**, **RLS**, **connection pooling**, **shared accounts** và audit SELECT.
7. Viết ví dụ **SQL PostgreSQL, Java/Spring Boot, JSON/YAML và Mermaid** có kiểm soát bí mật/PII.
8. Quản lý **tamper resistance, encryption, least privilege, SoD, retention, legal hold, deletion và backup/restore** của audit trail.
9. Thiết kế **audit testing, alerting, dashboard, incident investigation và kiểm tra coverage**.
10. Phân biệt **bằng chứng đủ, PARTIAL và UNKNOWN**; không coi một API trả 200 hoặc log có một dòng là chứng minh toàn bộ lifecycle.

## 2. Phân biệt audit với logging, CDC và history table

| Cơ chế | Mục tiêu | Có thể chứng minh | Giới hạn |
| --- | --- | --- | --- |
| **Database audit** | Ghi nhận hành vi trên DB và quyền, nhằm điều tra/accountability. | Ai/role/thao tác/object/outcome trong phạm vi nguồn audit. | Không luôn có business purpose; có thể thiếu actor cuối nếu dùng shared credential. |
| **Application audit** | Ghi nhận hành động nghiệp vụ và quyết định authorization. | Người dùng, purpose, case/ref, policy decision, lý do. | Không thấy truy cập DB ngoài ứng dụng hoặc DBA trực tiếp. |
| **Database query log** | Chẩn đoán lệnh, lỗi, hiệu năng. | SQL/plan/duration theo cấu hình. | Có thể chứa literal/parameters/PII, rất lớn, chưa đủ tính toàn vẹn. |
| **CDC** | Phát stream thay đổi từ WAL/binlog. | Các thay đổi đã commit trong phạm vi cấu hình. | Không ghi SELECT, thất bại bị rollback, actor/business intent có thể thiếu. |
| **History/temporal table** | Xem phiên bản dữ liệu trước/sau thay đổi. | Trạng thái cũ/mới khi có retention. | Bản lịch sử có thể chứa raw PII và không chứng minh ai đã đọc. |
| **WAL/transaction log** | Recovery/replication/atomicity. | Chuỗi ghi phục vụ khôi phục và một số hình thức CDC. | Không phải audit API với actor/purpose đầy đủ; retention khác. |
| **Network/access log** | Lượt kết nối, gateway/middleware. | Client/endpoint/timing theo coverage. | Không tự biết field/row đã đọc hoặc SQL cụ thể. |
| **Security event/SIEM** | Tương quan và cảnh báo. | Bằng chứng đã ingest/correlate, phát hiện bất thường. | Collector có thể bỏ sót, transform sai hoặc lưu data quá lâu. |

**Một hệ thống tốt thường dùng nhiều nguồn và đối soát.** Trigger có thể mô tả thay đổi row, native audit ghi SELECT/DDL/GRANT, application audit ghi **purpose và authorization decision**, còn cloud control-plane log ghi **thay đổi cấu hình/backup/key**. Không có một lớp nào tự nhìn thấy mọi hành động ở mọi lớp.

### Ví dụ khác nhau giữa outcome và intent

- **Application:** “người dùng yêu cầu export báo cáo cho purpose X”, policy ALLOW.
- **Database:** service principal thực thi SELECT trên view Y, có audit event.
- **Export worker:** đã tạo object Z, 5.000 rows theo safe metadata.
- **Recipient:** đối tác tải object Z hoặc nhận thông báo, nếu có evidence.

Chỉ một log ứng dụng **“export requested”** không chứng minh dữ liệu đã đi đến recipient; chỉ một SQL SELECT cũng không chứng minh hợp đồng chia sẻ đã cho phép.

## 3. Mục đích của database audit trong bảo vệ dữ liệu

| Mục tiêu | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Accountability** | Principal nào thực hiện hành động, dưới authority nào? | DBA cấp quyền SELECT tới role mới. |
| **Confidentiality** | Có đường đọc/export ngoài mục đích hoặc ngoài tenant không? | Job marketing đọc contact address ngoài allowlist. |
| **Integrity** | Ai thay/xóa dữ liệu, schema hay security policies? | Một admin sửa retention flags. |
| **Availability/recovery** | Backup/restore hoặc destructive operations có được theo dõi? | Restore snapshot cũ phục hồi record đã hết hạn. |
| **Data minimization** | Query có lấy field/row nhiều hơn cần không? | SELECT * từ bảng Confidential thay vì view tối thiểu. |
| **Purpose limitation** | Lượt truy cập có case/purpose hợp lệ không? | Support xem hồ sơ khách ngoài ticket được giao. |
| **Retention/deletion** | Có bằng chứng yêu cầu/attempt/completion theo target? | Đợt purge chạy, một shard lỗi và còn pending. |
| **Incident response** | Bản ghi/tenant/field nào có thể đã ảnh hưởng? | Credential bị lộ truy cập tập hồ sơ nào. |
| **Control validation** | Enforcement và logs có hoạt động đúng không? | RLS từ chối tenant B và có audit evidence. |

### Điều audit không tự giải quyết

Audit **không thay** authorization, RLS, masking, encryption, retention hoặc kiểm soát egress. Hệ thống chỉ ghi log việc một user tải cả bảng rồi không chặn tải **vẫn có nguy cơ lộ dữ liệu**. Ngược lại, một truy cập có quyền hợp lệ nhưng được logging thô toàn body có thể tạo **bản sao nhạy cảm mới** ngay trong audit pipeline.

### Audit là một processing purpose

Ghi evidence nhằm bảo vệ, điều tra hoặc đáp ứng nghĩa vụ có thể là **mục đích độc lập**, cần **phạm vi, owner, access, retention và điều kiện xử lý** tương ứng. Không giả định vì “là audit” mà được phép thu và giữ tất cả giá trị cá nhân vĩnh viễn.

## 4. Threat model và các nguồn rủi ro

| Tác nhân/tình huống | Rủi ro | Bằng chứng mong muốn |
| --- | --- | --- |
| **Ứng dụng lỗi authorization** | Đọc dữ liệu tenant khác, IDOR. | Verified principal, object, denied/allowed decision, DB access. |
| **Backend shared service account** | Nhiều request cùng DB user, khó truy actor. | Trusted correlation từ app + DB session/connection evidence. |
| **Malicious insider** | Bulk export raw contact. | SELECT/exports/volume/network và role evidence. |
| **Compromised DBA credential** | Xem bảng nhạy cảm, thay role hoặc tắt audit. | Native/control-plane events, protected remote audit path. |
| **Compromised app role** | DML thay mục đích, xóa rows hàng loạt. | DML/operation volume, current policy/tenant scope, alerts. |
| **SQL injection** | Đọc ngoài endpoint dù app đã có audit business event. | DB query/denial events, network/app correlation. |
| **Backup/snapshot admin** | Sao dữ liệu sang account ngoài. | Copy/restore/KMS/control-plane audit, recipient inventory. |
| **Ransomware** | Xóa audit hoặc ghi đè schema/retention. | Tamper-evident records, off-host logs, privilege changes. |
| **Misconfigured collector** | Mất event khi queue đầy hoặc service down. | Collector health, gaps, lag, reconciliation. |
| **Malicious auditor** | Đọc/export audit chứa PII hoặc xóa findings. | Audit-of-audit, SoD, sensitive query evidence. |
| **Old backup restore** | Audit/deletion state và role bị rollback. | Independent immutable evidence/ledger, restore guards. |

**Đối thủ có quyền DBA/superuser và control-plane cao** có thể vượt nhiều database-level controls (bao gồm trigger, row-level security hoặc settings) tùy hệ. Vì vậy cần **protected independent logging plane, privileged action monitoring, key separation và change control**; không hứa trigger chống được superuser.

## 5. Phân loại dữ liệu trước khi thiết kế audit

Mức audit phụ thuộc **tác động của tài sản** chứ không chỉ tên bảng. Taxonomy dưới đây là ví dụ; tổ chức dùng nhãn thực tế của mình.

| Data class | Ví dụ | Hướng audit |
| --- | --- | --- |
| **Public** | Nội dung đã được duyệt công bố. | DDL/admin changes, integrity và operation issues. |
| **Internal** | Cấu hình, team metadata không chứa PII nhạy cảm. | DML/DDL theo rủi ro, actor/correlation. |
| **Confidential** | Contact, lịch hẹn, địa chỉ, support ticket. | SELECT/exports và DML quan trọng, purpose/tenant/field scope, alert. |
| **Restricted** | Secrets, xác thực, payment/security data. | High-risk read/change/privileged access; tối đa hóa kiểm soát, giảm dữ liệu log. |
| **Unknown/unlabeled** | Bảng mới hoặc JSON blob chứa fields chưa phân loại. | Không mặc định Public; hold/review, audit conservative và schema drift. |

### Một câu hỏi phải có đáp án

**Audit events có cần chứa email, phone, medical note hoặc token không?** Thường **không**. Cần **opaque object_ref, changed_field_names, classification labels, action, outcome, actor, timestamp, policy version, case/correlation**. Nếu điều tra cần nội dung, dùng **quy trình truy xuất nguồn có quyền** hoặc evidence store hạn chế riêng, không đổ toàn bộ raw values vào SIEM.

### Composite impact

Một kho audit ghi **mọi truy cập vào tất cả tenant, IP, actor, object, lịch sử sửa đổi** có thể cho thấy hành vi và quan hệ cá nhân ở quy mô lớn. Audit dataset tự nó có thể **Confidential** dù không chứa full business payload.

## 6. Phạm vi thao tác cần xem xét

| Nhóm sự kiện | Các hành động | Tại sao cần |
| --- | --- | --- |
| **READ** | SELECT, view/materialized view query, cursor, COPY TO, read-only API. | Phát hiện đọc/xuất dữ liệu nhạy cảm ngoài scope. |
| **WRITE** | INSERT/UPDATE/DELETE, MERGE/UPSERT, bulk imports. | Chứng minh thay đổi nghiệp vụ và phát hiện xóa/sửa hàng loạt. |
| **DDL** | CREATE/ALTER/DROP table/view/function/policy/trigger. | Theo dõi thay schema hoặc điểm kiểm soát dữ liệu. |
| **DCL/privileges** | GRANT/REVOKE, role membership, RLS policy, permissions. | Xác định ai nới/trói quyền. |
| **Authentication** | Login success/failure, credential use, session escalation. | Điều tra credential compromise và brute force. |
| **Administration** | Audit config change, extension, database parameter, replication slots. | Ngăn/audit việc tắt giám sát hoặc rò dữ liệu qua hạ tầng. |
| **Bulk movement** | COPY, dump, restore, logical replication, exports. | Kiểm tra dữ liệu rời DB sang storage/recipient. |
| **Backups/DR** | Snapshot/backup create/delete/restore, key grants. | Chứng minh recovery path và chống restore stale data. |
| **Security policy** | Masking/RLS/retention/deletion policy changes. | Chống bypass hoặc mục đích bị mở rộng. |
| **Service/job** | Scheduled ETL, materialized view refresh, data migration. | Machine actor có thể đọc/sửa hàng triệu rows. |

### Không thể audit SELECT chỉ bằng DML trigger

**Row trigger** chạy khi INSERT/UPDATE/DELETE theo cấu hình; nó **không quan sát SELECT**, query denial, DDL hoặc phiên đăng nhập. Cần native DB audit, gateway, database proxy, application evidence hoặc các cơ chế phù hợp để quan sát những đường đọc.

### Không phải mọi sự kiện đều cần độ chi tiết bằng nhau

Đối với SELECT từ view thống kê công khai, có thể dùng **aggregated counters** thay vì per-row evidence. Với query bulk trên bảng Confidential, có thể cần **access decision, query fingerprint, object class, row count band và alert**. Tránh **per-row SELECT audit** ở mọi bảng nếu tốn quá nhiều tải, tạo PII mới và không phục vụ một mục đích điều tra rõ.

## 7. Cấu trúc policy: chọn sự kiện theo rủi ro

| Condition | Bật ghi nhận | Mức dữ liệu trong event |
| --- | --- | --- |
| **Restricted table READ** | Audit read attempts/success/failure trong coverage được hỗ trợ. | Actor, role, object/table, operation, query fingerprint, outcome; không raw bind values. |
| **Confidential DML** | Audit row/category and transaction outcome. | Opaque record ref, changed-field names, count, class, correlation. |
| **Sensitive bulk export** | Audit request, authorization, DB action, destination, copy result. | Approved recipient, export_ref, count/size bands, no raw data. |
| **GRANT on sensitive tables** | Audit DCL/admin actions, request/approval. | Grantor/grantee/privilege/object, time, outcome. |
| **DDL changing security rules** | Audit schema/trigger/policy lifecycle. | Object/version, migration/change ref, signed approval. |
| **Failed authorization/access** | Audit denial reasons không tiết lộ raw target. | actor/workload, policy code, resource class/opaque ref. |
| **Retention/deletion** | Audit intent, per-target progress và verified outcomes. | Manifest_ref, target status, hold/purge reason codes. |
| **Backup restore** | Audit copy, key permission, destination và reapply ledger. | Recovery ref, actor, site, current deletion watermark. |

**Policy phải có coverage declaration:** nguồn nào ghi mỗi loại event; ai review; phương pháp evidence; trường nào bị loại khỏi log; gì xảy ra nếu log pipeline thất bại. Không viết “audit all” nếu dịch vụ thực chỉ có update triggers.

## 8. Vòng đời một database audit event

~~~mermaid
flowchart LR
    B["Business request / trusted workload"] --> AUTH["Authentication, purpose and authorization"]
    AUTH --> DB[("Database operations")]
    DB --> NA["Native DB audit / server logs"]
    DB --> CH["DML changes / trigger or CDC"]
    AUTH --> AA["Application business audit"]
    NA --> COL["Protected audit collector"]
    CH --> COL
    AA --> COL
    COL --> SAN["Schema allowlist, redaction and provenance"]
    SAN --> STORE[("Restricted append-oriented audit store")]
    STORE --> DET["Detection, investigation, compliance review"]
    STORE --> LIFE["Retention, hold, expiry and deletion"]
    DET --> FIND["Scoped findings / evidence refs"]
~~~

Các đường có **độ tin cậy và thời điểm khác nhau**. Ví dụ một application audit ALLOW xảy ra trước khi DB transaction commit; native logs có thể ghi một SQL đã chạy nhưng chưa chắc business workflow thành công; trigger audit nằm trong cùng transaction có thể bị rollback. Phải định nghĩa rõ **request/attempt, accepted, committed, verified và externally delivered**.

### Không tin timestamp đơn lẻ

Nhiều service có đồng hồ lệch. Audit schema nên có **source_event_time, collector_received_at, transaction/sequence/LSN khi phù hợp, correlation_ref**. Dùng time synchronization, nhưng khi ghép thứ tự ở nhiều hệ không dựa tuyệt đối vào một timestamp.

## 9. Các thuộc tính cần có của audit event

Audit event tốt phải cho biết **hành động được ghi nhận ở đâu**, mức chắc chắn và các định danh cần thiết mà không biến nó thành bản sao hồ sơ khách hàng.

| Field | Ý nghĩa | Ví dụ giả |
| --- | --- | --- |
| **event_ref / schema_version** | ID sự kiện, định dạng để dedup và parser. | audit-demo-00042, db-audit:v3. |
| **event_type / action** | READ_ATTEMPT, UPDATE, DELETE, GRANT, RESTORE... | DB_ROW_UPDATE_COMMITTED. |
| **source_system/instance** | DB cluster, proxy, ứng dụng hoặc cloud audit source. | booking-db-cluster-demo. |
| **source_event_time** | Thời điểm do nguồn cung cấp. | ISO-8601 có offset/timezone. |
| **collector_received_at** | Khi collector nhận. | Theo clock của collector. |
| **trusted_actor_ref** | Actor người dùng trong context đã xác minh nếu có. | agent-demo-07. |
| **database_principal** | Current DB role/user thực thi. | booking_app_role. |
| **workload/connection_ref** | Service account, client workload/session. | booking-api-demo. |
| **tenant_scope_ref** | Tenant hoặc scope được xác minh. | tenant-demo-A. |
| **purpose/authorization_ref** | Business case/purpose/decision đã duyệt. | appointment-followup:v2. |
| **object_ref/object_class** | Table/view/category/opaque record ID. | appointments / Confidential. |
| **field_set_changed/ref** | Tên field hoặc feature đã sửa/truy cập khi biết. | appointment_status. |
| **operation/outcome** | Attempted, DENIED, COMMITTED, FAILED, UNKNOWN. | COMMITTED. |
| **transaction/correlation_ref** | Nối DB event với request/job/migration. | req-demo-026, tx-demo-212. |
| **query_fingerprint** | Query shape chuẩn hóa thay vì raw SQL. | fingerprint-demo-29. |
| **affected_count/size_band** | Quy mô thao tác hoặc phát hiện bulk. | count=1, count_band=large. |
| **policy/version** | Rule/label/version áp khi quyết định. | database-access-policy:v4. |
| **evidence_source/confidence** | Native, trigger, application; OBSERVED/DECLARED. | NATIVE_DB / OBSERVED. |
| **result/error_code** | Reason code hoặc retry, không raw statement. | ACCESS_DENIED, RETRY_PENDING. |
| **retention_class** | Lịch giữ của chính audit. | restricted-audit-schedule. |

### Phân biệt object ref và personal ID

Một **record_ref** là opaque identifier vẫn có thể liên kết đến cá nhân qua nguồn hoặc nhiều hệ. Không được mặc định mọi UUID là public. Nếu phải điều tra theo subject, sử dụng **scoped mapping** có IAM; đừng tạo global searchable user_email field trong mọi audit event.

### Phân biệt query fingerprint với SQL statement

Fingerprint có thể nhóm các câu lệnh cùng cấu trúc, ví dụ SELECT từ một view theo điều kiện với bind params, để phát hiện bất thường mà không lưu raw literals. Nhưng nếu fingerprint chứa **tên table, field, role hoặc pattern hiếm**, vẫn có thể tiết lộ topology và data category; bảo vệ theo classification.

## 10. Provenance và actor attribution

Một database event có thể chỉ thấy **role do connection pool sử dụng**, ví dụ booking_service, thay vì nhân viên A hoặc customer B. Việc thêm trường application_actor_ref vào log là hữu ích nhưng **không đủ nếu client có thể tự khai giá trị này**.

| Cấp | Nguồn | Độ tin cậy và giới hạn |
| --- | --- | --- |
| **Database principal** | DB authentication, server session. | Xác định role kết nối; shared roles không chứng minh end user. |
| **Workload identity** | mTLS/IAM workload, service account binding. | Chứng minh service process theo hệ hạ tầng, chưa luôn biết user. |
| **Application actor** | IdP/session/JWT đã xác thực, request authorization. | Nối business action, nhưng cần chống spoofing và kiểm soát propagation. |
| **Business purpose/case** | Workflow/approval/case registry. | Chỉ là evidence nếu hệ thực thi và verify hiện hành. |
| **Delegated admin** | JIT/break-glass approval. | Cần incident ref, scope, expiry, independent approval khi policy đòi. |
| **External integration** | Partner client/account và contract. | Có thể là máy và dữ liệu đi tiếp ngoài DB audit. |

### Connection pooling và session context

Nhiều request chia một kết nối. Nếu ứng dụng **SET session variable actor_id** rồi không reset khi trả về pool, event của user sau có thể bị gắn nhầm actor. Với PostgreSQL, có thể dùng **transaction-local context** và ensure cleanup; nhưng **custom GUC do role có quyền SET có thể tự đặt**, nên không coi nó là một nguồn danh tính chống giả mạo trước malicious DB client.

~~~text
trusted authentication and authorization
    -> application-signed/verified request and job context
    -> bounded transaction, scoped DB role
    -> database audit event with session/transaction correlation
    -> protected collector verifies source identity
    -> join with application audit via correlation_ref
~~~

### Khi user truy cập DB trực tiếp

Một DBA dùng psql/query console không có application purpose_ref. Đó là tình huống **không được điền purpose giả**; thay vào đó ghi **database principal, privileged session, approved break-glass/change ticket nếu có, source/connection info và UNKNOWN khi thiếu**. Quản trị viên cần danh tính riêng; **shared admin account** làm giảm accountability.

### Audit event không chứng minh approval đúng

Một chuỗi log chứa purpose_ref không chứng minh purpose đã được duyệt ở thời điểm thao tác. Cần **policy decision evidence** (ID/version, result, issued/expires, scope) và current identity checks; nguyên tắc này quan trọng với DSAR, bulk export và cross-tenant operations.

## 11. Tenant isolation và RLS liên quan audit thế nào?

**Row-Level Security (RLS)** là một cơ chế enforcement trong những database hỗ trợ, không phải hệ thống audit. PostgreSQL RLS có thể giới hạn rows theo role/policy; native audit hoặc application audit vẫn cần ghi **ai thử đọc/ghi, kết quả và những trường hợp bypass**.

| Điều cần tách | Enforcement | Audit evidence |
| --- | --- | --- |
| **Tenant A không đọc tenant B** | Server-side predicate, RLS/authorized views và scoped DB roles. | Request/role/query object/denial outcome/cross-tenant tests. |
| **Field-level privacy** | Projection, column grants, views/masking. | Data product/view đã được truy cập, field contract version. |
| **Purpose check** | Application/PDP/PIP hoặc database policy khi đủ ngữ cảnh. | Trusted purpose/authorization decision cùng correlation. |
| **Bulk export** | Object/row count controls, rate caps, egress approvals. | Count/size band, destination, copy_ref và export outcome. |

### PostgreSQL RLS không phải giới hạn cho mọi superuser

Chủ bảng mặc định có thể bypass RLS (trừ khi FORCE ROW LEVEL SECURITY được áp); superusers và roles có **BYPASSRLS** vẫn có đường vượt chính sách theo chức năng DB. Do đó phải **cách ly privileges, kiểm thử effective roles và theo dõi bypass**, không khẳng định một policy RLS tự khóa được DBA superuser.

### Không nhầm tenant ID trong câu truy vấn với quyền tenant

Một request chứa **tenant_id=A** không chứng minh actor được quyền A. User có thể sửa tham số. Audit phải gắn **verified tenant_scope_ref** từ hệ IAM/policy; event có query value do client nhập chỉ nên được coi là input không tin cậy.

### Multi-tenant audit store

Audit entries của tenant A có thể nằm chung table với tenant B. Reviewer tenant A không mặc nhiên được SELECT log của B; cần **audit access policy**, field masking và ngăn lọc theo arbitrary tenant_ref bằng quyền rộng. Audit store cũng có thể cần phân vùng/khóa theo tenant hoặc dữ liệu khi impact cao.

## 12. Tối thiểu hóa trường dữ liệu trong audit

Mỗi sự kiện nên có **event template** xác định những trường nào được phép. Không dùng **serialize toàn bộ OLD/NEW row** cho các bảng Confidential vì nó tạo **history shadow database** không được quản trị như bản chính.

| Tác vụ | Cách ghi không phù hợp | Cách ghi giảm dữ liệu |
| --- | --- | --- |
| **Update contact phone** | old_phone/new_phone nguyên văn. | opaque record_ref + field phone + action UPDATE + outcome; record hash nếu có justification. |
| **Delete support note** | note text trong OLD snapshot. | note_ref, deleted_version, approval/retention ref, target state. |
| **Read sensitive record** | full SQL có literal email/name, row values. | actor/principal, table/view class, query fingerprint, access decision. |
| **Export customers** | Full exported JSON trong SIEM. | export_ref, data category, recipient, count band, checksum/provenance ref. |
| **Failed login** | Password/token được submit. | principal/account ref, failure category, limited source metadata. |
| **New role GRANT** | Raw auth secrets hoặc admin token. | grantor/grantee/privilege/object and change/approval refs. |
| **Masking rule changed** | Mẫu PII thật làm evidence. | policy ID/version/diff category, synthetic regression ref. |

### Trường nào có thể là dữ liệu cá nhân?

Không chỉ **body**: IP, account ID, session ID, correlation graph, user agent, device ID, query text và timestamps có thể gắn được với người. Một event “metadata only” vẫn cần **classification và retention** theo bối cảnh.

### Redaction phải diễn ra trước khi rời trust boundary

Nếu collector ghi toàn SQL rồi SIEM mới chạy regex xóa phone, raw SQL đã đi qua network/queue/staging. Nên cấu hình **native DB log/audit output phù hợp ngay tại nguồn**, dùng fingerprint/no bind capture, sanitize trước forwarded sinks; những nơi bất khả thi phải có **restricted pipeline, access/retention và review rủi ro**.

## 13. Native database audit và managed-cloud audit

Mỗi engine và dịch vụ DB có khả năng khác nhau. Trước khi chọn, cần xác minh **phiên bản, edition, deployment mode, permissions, extension support, audit category, log destination và overhead**. Không giả định một SQL config áp dụng được cho PostgreSQL, MySQL, SQL Server, Oracle và mọi managed service.

| Nguồn | Có thể quan sát | Điểm cần kiểm tra |
| --- | --- | --- |
| **PostgreSQL server logs** | Kết nối, lỗi, statements theo cấu hình. | log_statement/log_min_duration_statement có thể lộ SQL literals/PII, overhead. |
| **PostgreSQL pgAudit** | Audit theo session/object ở deployment hỗ trợ extension. | Phiên bản, extension cài/loaded, audit classes/roles, log volume và statement text. |
| **MySQL Enterprise Audit hoặc plugin tương ứng** | Sự kiện truy cập và hoạt động theo edition/plugin. | License/capabilities, filtering, destinations, secret capture. |
| **SQL Server Audit** | Server/database audit specifications theo edition/deployment. | Actions/groups, target, roles, retention và performance. |
| **Oracle Unified Auditing** | Unified audit policies/trails theo cấu hình. | Enabled policies, privileges, lifecycle, forensic access. |
| **Cloud DB service/control plane logs** | Instance/config/backup/key/API actions theo provider. | Control plane khác SQL data plane; tính khả dụng tùy service/tier. |
| **Database proxy/gateway** | Ingress SQL/session nếu traffic đi qua proxy. | Bypass direct connection, TLS inspection/capture policy, actor attribution. |

**Đây là phân loại kiến trúc, không phải bảo đảm về tính năng/phiên bản cụ thể.** Khi triển khai cần kiểm tra tài liệu và cấu hình sản phẩm chính xác, kể cả hạn chế trong managed service. Một số audit extensions ghi **statement text** chứa giá trị nhạy cảm; bật audit rộng không đồng nghĩa log đã tối thiểu.

### Các lớp có thể bỏ sót

- **Read replica** dùng credential/host riêng có audit config khác primary.
- **Logical replication/CDC connector** có thể đọc WAL mà không sinh SELECT event trên source.
- **Materialized view/cache** có thể trả dữ liệu mà không query bảng gốc.
- **ETL/bulk COPY và snapshot export** qua control plane có thể cần audit nguồn khác.
- **DBA direct/admin/superuser action** có thể bỏ qua triggers, proxy hoặc application authorization.
- **Read-only transactions** và denial events có thể không tạo DML change record.

Vì vậy **coverage matrix** cần liệt kê tất cả **primary/replica/admin/backup/query** entry points và nguồn evidence tương ứng.

## 14. PostgreSQL: các lựa chọn audit và giới hạn kỹ thuật

PostgreSQL hỗ trợ server logging, grants, RLS, triggers và extensions. Khi dùng ví dụ, cần tách **khả năng do PostgreSQL mặc định** khỏi **pgAudit/managed vendor** và **application custom implementation**.

| Cơ chế | Có ích cho | Không nên kỳ vọng |
| --- | --- | --- |
| **AFTER INSERT/UPDATE/DELETE trigger** | Row mutation metadata khi trigger chạy. | SELECT, DDL, statement denied, rollback attempts hoặc superuser tamper resistance. |
| **Server logs / connection logs** | Connection, errors và SQL events theo config. | Business actor/purpose tự có khi app dùng shared role. |
| **pgAudit (nếu cài và được hỗ trợ)** | SQL audit classes theo policy. | Mọi vendor cloud đều cho cài, hoặc statement logging không lộ literals. |
| **RLS** | Row restrictions theo session/role trong phạm vi. | Hoàn toàn chặn superuser/BYPASSRLS hoặc tự ghi audit. |
| **Role/column grants** | Hạn bảng/cột/truy cập. | Chống được account có quyền superuser hoặc arbitrary export sau read. |
| **Views/projections** | Cho phép app đọc field tối thiểu. | Bảo vệ nếu role vẫn được SELECT bảng gốc; cần hạn grants. |
| **CDC từ logical decoding** | Change stream đã commit. | SELECT và user intent, từng failed attempt. |
| **Dedicated external audit collector** | Tập trung/giữ integrity khi database bị compromise. | Tự biết application purpose nếu không có correlation. |

### Cảnh báo cấu hình log câu lệnh

Cấu hình ghi **tất cả SQL** có thể ghi literal như password, phone, email, access token hoặc chuỗi trong WHERE/INSERT. Dùng **parameterized queries** để giảm injection và chuẩn hóa query; tuy nhiên không tự bảo đảm mọi driver/log sẽ không ghi bind values hoặc error text. Cần **cấu hình logger/driver/cloud audit chính xác và synthetic secret-marker regression tests**.

### Audit-of-audit

Hệ thống phải ghi nhận **thay đổi cấu hình audit, GRANT/REVOKE quyền audit store, thay collector destination, disable/enable extension/trigger, xóa log hoặc đổi retention** từ một **đường evidence độc lập** nếu high-risk. Nếu attacker có thể tắt trigger và xóa dấu vết trong cùng DB mà không có source khác, không được gọi là tamper-resistant.

## 15. Bằng chứng SELECT: biết được điều gì?

SELECT là nhóm khó vì không có row mutation. Các nguồn hỗ trợ đọc có thể **ghi SQL statement hoặc object access**, nhưng không phải hệ nào cũng cung cấp **danh sách từng row được trả về, raw response đã gửi, và actor cuối cùng**.

### Ba cấp evidence

1. **Statement attempted:** câu lệnh/operation xuất hiện ở DB logs hoặc gateway (có thể fail).
2. **Statement succeeded:** DB trả kết quả thành công theo log/server instrumentation; không có nghĩa response đã được gửi hết tới client.
3. **Data delivered/exported:** application/export layer xác minh artifact hoặc bytes/rows gửi tới recipient; cần logs/outcome riêng.

### Query cùng pattern có blast radius khác

Một SELECT theo **order_ref** cho một đơn và một SELECT không filter trên toàn customer table có thể dùng cùng principal nhưng tác động khác. Audit theo rủi ro nên ghi **query fingerprint, object class, scope/limits, observed row count khi có nguồn đáng tin, volume anomaly và business purpose** thay vì full result.

### Điều không thể suy từ native SQL audit

SQL audit có thể không biết **dữ liệu đã được in ra, xuất CSV hay chụp màn hình**, nhất là với DBA có quyền. Database auditing là một lớp **detection/evidence**, cần kết hợp **access minimization, export DLP, gateway, application egress controls và incident workflows**.

## 16. Chính sách cho DDL, GRANT và privileged actions

Một thay đổi DDL hoặc role có thể làm các kiểm soát phân loại/minimization bị vô hiệu mà không sửa row nào:

- **ALTER TABLE** thêm cột raw PII rồi integration SELECT *.
- **GRANT SELECT** bảng gốc cho reporting role thay vì masked view.
- **DROP/ALTER RLS POLICY**, dùng role BYPASSRLS, thay ownership.
- **CREATE SECURITY DEFINER function** với quyền cao nhưng input validation sai.
- **Disable trigger/extension/audit exporter**.
- **CREATE logical replication slot/publication** làm dữ liệu rời DB.
- **Copy snapshot/backup**, cấp quyền decrypt key hoặc đổi destination.

### Ghi nhận đầy đủ cả approval và actual change

Một event DDL nên có **change request/ref, actor DBA, database principal, migration version, object, operation, target environment, timestamp, result, audit source, peer review/approval**. Không để change ticket được phê duyệt thay thế **bằng chứng SQL đã chạy và tác động thực tế**.

### Quyền cao cần SoD

Người được quyền **đổi audit settings** không nên có khả năng **xóa mọi audit copies và sửa retention evidence** mà không bị phát hiện. Có thể dùng **separate logging account, JIT privilege, dual approval cho hành động phá evidence, protected key, independent alerts** theo mức rủi ro. SoD có giới hạn nếu cùng root/control-plane identity kiểm soát tất cả; phải đánh giá failure domain thực.

## 17. SQL: schema audit metadata tối thiểu

Ví dụ sau dùng **PostgreSQL-like SQL**, giả định có actor/workload và purpose mapping ở ứng dụng. Nó minh họa **row change evidence**, không tự trở thành hệ thống audit SELECT/DDL/privileged administration đầy đủ. Cần tách schema audit với business tables và dùng dedicated roles, controls/backup/retention tương ứng.

~~~sql
CREATE SCHEMA IF NOT EXISTS audit_secure;

CREATE TABLE audit_secure.db_change_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_database_ref VARCHAR(120) NOT NULL,
    source_table_ref VARCHAR(160) NOT NULL,
    record_ref VARCHAR(120) NOT NULL,
    tenant_ref VARCHAR(120) NOT NULL,
    operation VARCHAR(16) NOT NULL,
    changed_field_names TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    database_login_role TEXT NOT NULL,
    trusted_request_ref VARCHAR(120),
    policy_ref VARCHAR(120),
    transaction_id BIGINT,
    event_time TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    evidence_source VARCHAR(40) NOT NULL DEFAULT 'ROW_TRIGGER',
    retention_ref VARCHAR(120) NOT NULL,
    CHECK (operation IN ('INSERT', 'UPDATE', 'DELETE')),
    CHECK (evidence_source IN ('ROW_TRIGGER', 'CDC', 'APP_CORRELATED'))
);

-- Audit events are sensitive metadata; application readers
-- should not have arbitrary SELECT or DELETE on this table.
REVOKE ALL ON SCHEMA audit_secure FROM PUBLIC;
REVOKE ALL ON audit_secure.db_change_events FROM PUBLIC;

-- Dedicated roles, GRANTs and protected export are provisioned
-- by a separate approved security/IaC workflow, not by an app user.
~~~

**Record_ref và tenant_ref vẫn có thể liên kết tới cá nhân.** Không đưa raw customer_name, phone, address, ticket body hay full OLD/NEW JSONB vào bảng audit này. Một cột **changed_field_names** cho biết nhóm trường bị sửa mà không lưu giá trị trước/sau.

### Thiết kế durable/append-oriented

Trong ví dụ, **REVOKE FROM PUBLIC** không có nghĩa mọi admin bị chặn: table owner, superuser, BYPASSRLS/control-plane access có đặc quyền khác. Production nên có **collector ngoài database, privileges phân tách, immutable/append-oriented evidence storage, tamper monitoring và retention jobs có authority riêng** nếu threat model yêu cầu.

### Partition và retention

Audit events thường có volume lớn. Có thể dùng **partition theo event_time/retention class**, indexes cho investigation, storage tiering và lifecycle deletion. Partition pruning/expiry phải kiểm tra **legal hold, incident evidence, source refs và cloud copies**, không DROP cả partition chỉ vì một timestamp mà bỏ hold.

## 18. SQL trigger: ghi thay đổi mà không lưu raw OLD/NEW

Giả định business table tên **booking_appointments**, có các field booking_ref, tenant_ref, appointment_status và contact_phone. Trigger minh họa **metadata row changes**, không phải implementation hoàn chỉnh cho tất cả tables.

~~~sql
CREATE OR REPLACE FUNCTION audit_secure.capture_booking_change()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, audit_secure
AS $$
DECLARE
    source_row RECORD;
    fields TEXT[] := ARRAY[]::TEXT[];
BEGIN
    IF TG_OP = 'DELETE' THEN
        source_row := OLD;
    ELSE
        source_row := NEW;
    END IF;

    IF TG_OP = 'UPDATE' THEN
        -- Only column names, never column values.
        SELECT COALESCE(array_agg(k.key ORDER BY k.key), ARRAY[]::TEXT[])
        INTO fields
        FROM jsonb_object_keys(to_jsonb(NEW)) AS k(key)
        WHERE (to_jsonb(OLD) -> k.key)
              IS DISTINCT FROM (to_jsonb(NEW) -> k.key);
    ELSIF TG_OP = 'INSERT' THEN
        fields := ARRAY['<inserted-row>'];
    ELSIF TG_OP = 'DELETE' THEN
        fields := ARRAY['<deleted-row>'];
    END IF;

    INSERT INTO audit_secure.db_change_events (
        source_database_ref, source_table_ref, record_ref,
        tenant_ref, operation, changed_field_names,
        database_login_role, trusted_request_ref,
        policy_ref, transaction_id, retention_ref
    ) VALUES (
        'booking-db-demo',
        TG_TABLE_SCHEMA || '.' || TG_TABLE_NAME,
        source_row.booking_ref,
        source_row.tenant_ref,
        TG_OP,
        fields,
        session_user,
        NULLIF(current_setting('app.request_ref', true), ''),
        NULLIF(current_setting('app.policy_ref', true), ''),
        txid_current(),
        'classified-db-audit-schedule'
    );

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

REVOKE ALL ON FUNCTION audit_secure.capture_booking_change()
    FROM PUBLIC;

CREATE TRIGGER booking_row_change_audit
AFTER INSERT OR UPDATE OR DELETE ON booking_appointments
FOR EACH ROW
EXECUTE FUNCTION audit_secure.capture_booking_change();
~~~

### Đọc code với các giới hạn chính xác

1. **Trigger chạy trong cùng transaction:** nếu transaction rollback, audit INSERT cũng rollback. Do đó nó ghi **row changes của giao dịch commit còn trong DB**, **không giữ lại mọi UPDATE/DELETE attempt đã bị rollback**.
2. **Không thấy SELECT, failed authorization, DDL hoặc thay đổi audit settings.** Những event đó cần nguồn độc lập.
3. **SECURITY DEFINER** làm hàm dùng privilege của owner khi thực thi; phải kiểm soát function owner, search_path, EXECUTE/DDL permissions, input/identifier và ranh giới đặc quyền. Không cấp quyền sửa hàm/trigger cho app role thường.
4. **session_user** là login role ban đầu, không chắc là end user hoặc effective role sau SET ROLE. Trong SECURITY DEFINER function, **current_user** có thể là definer; không dùng nó để suy attribution của request gốc.
5. **app.request_ref, app.policy_ref** là GUC do session đặt được theo quyền; **không phải chứng thư danh tính**. Chỉ correlation với application audit đã xác thực, không tin giá trị để cấp quyền.
6. **changed_field_names** trong UPDATE làm việc trên JSONB của row trong memory của DB; không lưu giá trị, nhưng chi phí serialization có thể lớn với rows nhiều field/JSON/blob. Trên high-volume tables nên chọn **column-specific metadata strategy** đã benchmark.
7. **Trigger có thể sinh nhiều events khi một UPDATE ảnh hưởng nhiều rows.** Cần size/volume budget, batching/CDC lựa chọn khác nếu workload lớn.
8. **Schema đổi** có thể làm trường booking_ref/tenant_ref không tồn tại. Cần migration/contract test, change-control và audit configuration theo table.
9. **Trigger có thể bị disable bởi quyền đủ cao**. Native/control-plane audit phải giám sát điều đó, và evidence nên được xuất khỏi failure domain nguồn.
10. **Câu lệnh INSERT/UPDATE vẫn có thể chứa sensitive literals trong các nguồn log khác**; schema trigger tối thiểu không tự làm sạch toàn logging stack.

### Context transaction-local (chỉ để liên kết, không để ủy quyền)

~~~sql
BEGIN;

-- Values below must come from verified application context.
-- Using true applies only to the current transaction.
SELECT set_config('app.request_ref', :verified_request_ref, true);
SELECT set_config('app.policy_ref', :verified_policy_ref, true);

UPDATE booking_appointments
SET appointment_status = 'CONFIRMED'
WHERE booking_ref = :authorized_booking_ref
  AND tenant_ref = :verified_tenant_ref;

COMMIT;
~~~

Nếu ứng dụng sử dụng pool, phải **bảo đảm transaction boundary, prepared statements, caller authorization, rollback và cleanup**, không để biến session hoặc transaction context bị dùng như security principal đáng tin. Nếu một DB credential bị lộ, kẻ có credential vẫn có thể giả GUC; cần independent actor evidence và scoped DB grants.

### INSERT event không nên liệt kê mọi field giá trị

Trong code, INSERT/DELETE chỉ dùng token mô tả hành động thay vì ghi tất cả names/values. Nếu cần biết schema columns bị thay, có thể lưu **field category allowlist** hoặc data contract version thay vì raw column set cho mọi row.

## 19. PostgreSQL RLS và field-level access: ví dụ kiểm soát, không phải audit

Ví dụ minh họa **tenant-specific DB role** để làm rõ trách nhiệm của RLS và SELECT grants. Đây không phải mô hình provisioning cho một SaaS hàng triệu tenant.

~~~sql
-- Role and grants normally provisioned by privileged IaC.
CREATE ROLE tenant_a_reader NOLOGIN;

ALTER TABLE booking_appointments ENABLE ROW LEVEL SECURITY;
ALTER TABLE booking_appointments FORCE ROW LEVEL SECURITY;

CREATE POLICY booking_tenant_a_select
ON booking_appointments
FOR SELECT
TO tenant_a_reader
USING (tenant_ref = 'tenant-demo-A');

-- Grant only non-sensitive columns required by this read use case.
GRANT SELECT (
    booking_ref,
    tenant_ref,
    appointment_status
) ON booking_appointments TO tenant_a_reader;

-- Do not grant unneeded contact_phone or support_note.
~~~

### Ba điều không nên bỏ qua

- RLS và column GRANT **là enforcement**, không phải bằng chứng ai đã đọc. Thêm **native SELECT audit hoặc app query audit** theo scope.
- Role **tenant_a_reader** không có LOGIN nhưng phải được gán qua flow đã được xác thực; một role có quyền **SET ROLE** hợp lệ vẫn phải được review. Không dựa vào user-supplied tenant_ref.
- **Table owner, superuser, BYPASSRLS**, security definer functions và các đường đi khác cần review; FORCE ROW LEVEL SECURITY **không áp lên superuser/BYPASSRLS**.

### View có thể giảm bề mặt đọc

Một view/projection chỉ gồm booking_ref, status, time bucket có thể hỗ trợ **data minimization**. Nhưng phải kiểm tra **view ownership/security semantics, underlying table grants và RLS behavior của phiên bản PostgreSQL cụ thể**, không mặc định mọi view luôn áp RLS của invoker. Khi có **security_invoker views** trên những phiên bản hỗ trợ, cần kiểm tra privileges và policy thực tế.

### RLS denial và audit logs

Một SELECT bị RLS lọc hết rows thường **không nhất thiết sinh lỗi DENIED**; SQL vẫn có thể thành công với tập kết quả rỗng. Không thể suy từ audit SQL success rằng tenant policy đã cho phép đọc đúng đối tượng hoặc rows thực sự đã trả. Cần **RLS negative tests, application authorization outcomes và query data checks**.

## 20. SELECT audit: nguồn bằng chứng và data access decision

Một API có thể trả **customer profile** từ database, cache, search index hoặc read replica. Nếu chỉ audit SELECT trên primary, nhiều read path sẽ không có event.

~~~mermaid
flowchart TD
    REQ["Authenticated read request"] --> PDP["Purpose + tenant + field authorization"]
    PDP --> ROUTE{"Serving source?"}
    ROUTE --> MAIN["Primary DB query"]
    ROUTE --> REPL["Read replica query"]
    ROUTE --> CACHE["Cache / search / materialized view"]
    MAIN --> DBLOG["Native DB read audit"]
    REPL --> RLOG["Replica read audit"]
    CACHE --> ALOG["Application/cache read evidence"]
    PDP --> DEC["Authenticated access decision"]
    DBLOG --> JOIN[("Protected audit correlation")]
    RLOG --> JOIN
    ALOG --> JOIN
    DEC --> JOIN
    JOIN --> EX["Response/export outcome and alerts"]
~~~

### Đọc qua view cũng cần phân biệt

Audit event có thể ghi tên **view** được query hoặc underlying object tùy engine/audit configuration. Nếu security policy yêu cầu biết **Confidential columns nào có thể đã đi vào response**, mapping phải dựa vào **view definition/data contract/version**, không chỉ một tên view.

### Hạn logging truy vấn nguyên văn

Một câu SQL có thể chứa **email, token, name, note text** ngay trong WHERE hoặc INSERT. Thay vì bật statement logging rộng rồi cho tất cả engineers tìm kiếm, ưu tiên **query fingerprint, relation category, outcome, safe correlation và restricted native audit logs**. Nếu forensic capture cần SQL text thật cho một sự cố cụ thể, phải có **approval, time-limited collection, access controls và cleanup**.

### SELECT count không đồng nghĩa số rows đã được dùng

Query có thể mở cursor, stream nhiều trang, timeout sau một phần response, hoặc driver prefetch/cache. Native logs có thể không chứa chính xác số rows đã gửi. Khi mục tiêu là **bulk export**, cần **export worker receipt, output artifact ref và recipient delivery evidence**, tránh báo con số chính xác khi chỉ là estimate.

## 21. Java/Spring Boot: business-level audit không rò PII

Backend thường biết **ai gửi request, use case, purpose, policy decision và object ownership** rõ hơn database. Vì vậy nên audit **business operation ở boundary đã được xác thực**, dùng **typed metadata event**, không serialize toàn request/response.

### DTO sự kiện an toàn

~~~java
package com.example.audit;

import java.time.Instant;

public record SafeDatabaseAccessEvent(
    String eventRef,
    String operationRef,
    String actorRef,
    String trustedTenantRef,
    String workloadRef,
    String purposeRef,
    String databaseObjectRef,
    String recordRef,
    String action,
    String decision,
    String policyVersionRef,
    Instant occurredAt
) {}
~~~

Không chứa **phone, email, password, note text, old/new row JSON, raw SQL, bearer token hoặc full request body**. Object/actor/record refs có thể vẫn nhạy cảm và cần hạn quyền.

### Service kiểm tra quyền trước khi đọc

~~~java
package com.example.audit;

import org.springframework.stereotype.Service;

@Service
public class ScopedBookingAccessService {

    private final BookingAccessPolicy policy;
    private final MinimalBookingProjectionRepository repository;
    private final ProtectedBusinessAuditWriter auditWriter;

    public ScopedBookingAccessService(
        BookingAccessPolicy policy,
        MinimalBookingProjectionRepository repository,
        ProtectedBusinessAuditWriter auditWriter
    ) {
        this.policy = policy;
        this.repository = repository;
        this.auditWriter = auditWriter;
    }

    public MinimalBookingProjection readBooking(
        TrustedActor actor,
        String bookingRef,
        String purposeRef
    ) {
        // Reject or log a safe denial before any unauthorized DB read.
        VerifiedBookingScope scope = policy.requireReadPermission(
            actor, bookingRef, purposeRef
        );

        MinimalBookingProjection result =
            repository.requireAuthorizedProjection(scope);

        auditWriter.recordSafeReadOutcome(
            scope, "BOOKING_READ", "DATA_RETURNED"
        );
        return result;
    }
}
~~~

**Không biên dịch độc lập:** BookingAccessPolicy, MinimalBookingProjectionRepository, ProtectedBusinessAuditWriter, TrustedActor, VerifiedBookingScope và MinimalBookingProjection là abstractions. Thực tế cần **authentication, current tenant/object access, refusal audit, transaction boundaries, asynchronous backpressure, correlation with native DB logs và safe failure policy**.

### Cần audit cả denial, nhưng denial cũng chứa dữ liệu nhạy cảm

Một request truy cập booking không tồn tại/không được phép không nên ghi raw booking address hoặc SQL error. Log **opaque attempted resource ref, actor/workload, reason code không tiết lộ tồn tại row, correlation**, và bảo vệ chống enumeration. Không ghi user-supplied actor/tenant là verified fact.

### Response đã được đọc bởi client?

Method trả result không chứng minh HTTP client nhận toàn bytes. Audit phải ghi **service-level retrieval completed**; nếu cần evidence delivery, đặt sự kiện **response completed/export delivered** ở gateway/transfer layer, phân biệt rõ trạng thái.

## 22. Transactional outbox, CDC và audit delivery reliability

Một vấn đề: business transaction commit nhưng ứng dụng chết trước khi gửi audit event đến external collector. Nếu audit writer gửi HTTP trực tiếp trước commit, collector có thể nhận **UPDATE event** dù DB rollback. Thiết kế cần cân bằng **atomicity, evidence requirements, throughput và blast radius**.

### Outbox cho committed business changes

~~~mermaid
sequenceDiagram
    participant APP as Authorized application
    participant DB as Business DB
    participant OUT as Protected outbox
    participant REL as Relay/CDC
    participant AUD as Independent audit store
    APP->>DB: Begin transaction, verify current scope
    APP->>DB: Update authorized business state
    APP->>OUT: Insert safe event metadata in same transaction
    APP->>DB: Commit transaction
    DB-->>REL: Committed outbox becomes visible
    REL->>AUD: Idempotent event transfer
    AUD-->>REL: Ack with stored event_ref
    REL->>OUT: Mark delivered after evidence
~~~

**Điểm mạnh:** business change và outbox intent **cùng commit/rollback**, relay có thể retry sau crash. **Giới hạn:** nếu ứng dụng không chạy hoặc DBA truy vấn DB trực tiếp, app outbox có thể không có event; ngoài ra outbox không ghi các attempted/rolled-back operations. Cần native DB/control-plane audit cho những đường này.

### Outbox message tối thiểu

~~~json
{
  "schema": "SafeDbAuditOutbox:v2",
  "event_ref": "db-outbox-demo-041",
  "operation_ref": "booking-update-demo-041",
  "event_type": "BOOKING_STATUS_CHANGED",
  "record_ref": "booking-demo-041",
  "tenant_ref": "tenant-demo-A",
  "changed_field_names": ["appointment_status"],
  "actor_ref": "agent-demo-07",
  "purpose_ref": "appointment-followup",
  "policy_ref": "booking-data-policy:v4",
  "correlation_ref": "request-demo-041",
  "payload_classification": "Confidential",
  "retention_ref": "classified-db-audit-schedule"
}
~~~

### Retry, duplication và event status

Một relay dùng **at-least-once delivery** có thể gửi trùng sau timeout. Collector phải **deduplicate bằng event_ref kết hợp authenticated source** hoặc idempotent key có scope; không tăng count thay đổi chỉ vì nhận lại. Không khẳng định exactly-once xuyên **DB, broker, SIEM và immutable vault** khi không có giao thức thực sự bảo đảm.

### Audit attempts bị rollback

Nếu phải ghi **unauthorized attempt, deadlock, failed query, aborted transaction**, không thể chỉ dùng outbox hoặc trigger trong transaction bị rollback. Dùng **native logs/access decision stream riêng** và bảo vệ kênh đó; phải chấp nhận rằng một số source chỉ có trạng thái ATTEMPTED/FAILED với mức chứng cứ nhất định.

### Audit pipeline lỗi thì làm gì?

Một hệ bắt buộc ghi audit trước thao tác nhạy cảm có thể chọn **fail closed** cho bulk export/admin action khi audit ledger unavailable; các thao tác khác có thể sử dụng **durable local buffer/outbox và alert** theo risk. Không chọn **fail-open toàn bộ** hoặc **chặn mọi truy vấn vô hạn** mà không có thiết kế capacity/availability và approved policy.

## 23. Tính toàn vẹn, tamper evidence và chain of custody

Audit cần chống **xóa/sửa âm thầm**, nhưng “append-only table” do DBA quản lý không tự chứng minh tính bất biến trước DBA có quyền cao.

### Các lớp bảo vệ

| Cơ chế | Vai trò | Giới hạn |
| --- | --- | --- |
| **Restricted INSERT-only service role** | Giảm quyền ghi đè của service account. | Owner/superuser có thể cao quyền hơn. |
| **Independent collector/account** | Tách data plane và logging plane, giảm shared compromise. | Global/root identity có thể ảnh hưởng cả hai nếu không cách ly. |
| **Immutable/WORM storage** | Khóa sửa/xóa trong khoảng retention đã phê duyệt. | Cần kiểm tra lock mode, key retention, admin actions và expiry. |
| **Hash chaining** | Phát hiện thay đổi nếu chain anchor được bảo vệ. | Kẻ tấn công sửa cả chain/anchor vẫn có thể che dấu. |
| **Digital signatures/MAC** | Kiểm chứng event/batch provenance nếu key được bảo vệ. | Key compromise và trust setup vẫn là rủi ro. |
| **External timestamp/anchor** | Giảm khả năng backdate/sửa lịch sử trước mốc anchor. | Chỉ hỗ trợ trong phạm vi assumptions và availability. |
| **Audit-of-audit** | Theo dõi read/export/purge/settings của audit store. | Cần nguồn độc lập không dễ bị cùng actor tắt. |
| **Periodically verified backups** | Khôi phục evidence khi hỏng/mất kho. | Backup cũ có thể thiếu events hoặc key không mở. |

### Hash chain dạng khái niệm

~~~text
event_hash[n] =
  H(canonical_event[n] || event_hash[n-1] || batch_context)

protected_checkpoint[n] =
  Sign_or_MAC_by_independent_key(event_hash[n], trusted_metadata)
~~~

Không dùng phép nối chuỗi tùy ý không có canonicalization, không nhúng raw customer values chỉ để tính hash, và không coi SHA-256 chain đơn thuần là chữ ký. Định nghĩa **canonical schema, ordering, key custody, rotation, audit batch boundaries, verification/recovery** và chống missing-event gaps. Một **signed log** có thể chứng minh nội dung không bị thay trong coverage, **không tự chứng minh mọi hành động ngoài nguồn đã được ghi**.

### Chain of custody trong incident

Investigation cần **evidence_ref, nguồn thu, thời điểm, collector ID, integrity verification, operator/reviewer, các lần export và nơi lưu evidence**. Một ảnh chụp màn hình hoặc copy-paste log vào chat không phải bằng chứng mạnh bằng protected source artifact với provenance và access trail.

## 24. Encryption, storage isolation và quyền đọc audit

| Thành phần | Kiểm soát cần đánh giá |
| --- | --- |
| **Source DB audit logs** | Quyền file/log, serialization settings, transport TLS, rotation. |
| **Collector** | Workload identity, allowlisted source, validate schema, bounded retries. |
| **Broker/queue** | Encrypted transport/rest, retention, DLQ, replay/dedup, safe message bodies. |
| **Audit storage** | Encryption at rest, scoped KMS key, append/write/read separation. |
| **Search/index** | Field masking, query auditing, tenant/risk isolation, query limits. |
| **Investigator role** | JIT approval, case scope, export controls, audit-of-audit. |
| **Backup/DR** | Protected copies, key recovery, immutable window, restore anti-resurrection. |
| **Alerts** | Alert content không chứa raw PII, recipient authorization. |
| **Evidence exports** | Narrow queries, watermarked manifest/receipt, short TTL và cleanup. |

### Không biến SIEM thành data lake của dữ liệu cá nhân

Một log collector có thể index **username, IP, record IDs, SQL literals, exception payload** từ nhiều ứng dụng. Kể cả khi data source có retention ngắn, SIEM có thể giữ lâu. Cần **retention theo audit purpose, masking, tiered storage, controls cho exports, query access reviews và search result minimization**.

### Audit của người xem audit

Ai đã **query audit events về nhân viên/khách**, xuất kết quả, tạo shared link hoặc thay retention? Đây cũng là hành động nhạy cảm. Ghi **audit-of-audit metadata** trong nguồn protected riêng hoặc cùng hệ với control mạnh, tránh **recursion vô hạn** nếu mọi audit query tự ghi thêm audit query.

### KMS/keys

Không log **DEK, KEK, raw key material, API secrets** trong audit. Theo dõi **key grant/rotate/revoke/decrypt operation metadata** từ hạ tầng thích hợp và review quyền. Xóa một shared encryption key để “xóa log một người” có thể phá evidence hợp lệ khác; cần **key scope/retention/legal hold** trước crypto-erasure.

## 25. Evidence levels: audit có thể nói gì một cách chắc chắn?

Không phải sự kiện nào cũng có bằng chứng cùng cấp. Một hệ chỉ dựa vào application log có thể bỏ sót DBA SELECT; một hệ chỉ dựa native DB audit có thể không biết user business action hoặc recipient của export.

| Evidence state | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **OBSERVED_NATIVE** | Sự kiện được ghi tại DB/server/cloud audit source đã cấu hình. | Role chạy một statement trên bảng X. |
| **OBSERVED_APPLICATION** | App ghi decision/outcome có correlation đã xác thực. | Agent có quyền xem lịch hẹn theo ticket_ref. |
| **RECONCILED** | Hai hoặc nhiều nguồn phù hợp, đã đối soát identifiers/transactions. | App export X khớp query, object creation và recipient receipt. |
| **DECLARED** | Statement của owner/vendor về khả năng audit hoặc retention. | Vendor nói audit mọi query trong một plan. |
| **INFERRED** | Suy đoán từ quyền/coverage không có event trực tiếp. | Role có SELECT privilege có thể xem bảng. |
| **PARTIAL** | Quan sát một phần hành động hoặc targets. | Backup copy created nhưng recipient location chưa verified. |
| **UNKNOWN** | Không có đủ evidence hợp lệ. | DB proxy bị bypass hoặc log không được giữ. |
| **NOT_APPLICABLE** | Activity nằm ngoài scope với căn cứ rõ. | Bảng public không có personal data và policy không cần per-read audit. |

### Bốn câu hỏi kiểm chứng

1. **Event type này được nguồn nào capture?** Trigger, native log, application, DDL/control-plane, export service?
2. **Collector còn nhận được đầy đủ không?** Có heartbeat/gap/lag/drop metrics không?
3. **Event đã gắn đúng principal/tenant/purpose chưa?** Nguồn nào là trusted?
4. **Event kết luận điều gì?** Attempt, successful query, transaction commit, bytes delivered, deletion confirmed hay admin approval?

### Tránh sự chắc chắn giả tạo

Một record có **outcome=SUCCESS** chưa đủ nếu không biết **success của bước nào**. Dùng trạng thái tường minh: AUTHORIZED, SQL_ATTEMPTED, QUERY_SUCCEEDED, ROW_CHANGE_COMMITTED, EXPORT_CREATED, EXPORT_DELIVERED, DELETE_ACCEPTED, DELETE_VERIFIED, FAILED, UNKNOWN. Định nghĩa state machine trước khi xây dashboards.

## 26. Retention cho database audit trail

Audit cần đủ lịch sử để phục vụ **security investigation, abuse detection, dispute handling và nghĩa vụ giữ evidence** nhưng không nên có **retention vô hạn do không ai phụ trách**. Lịch giữ phụ thuộc data category, rủi ro, quy định/hợp đồng và bối cảnh; không có một con số ngày áp dụng cho mọi hệ.

| Nhóm audit | Mục tiêu giữ | Hạn chế cần tính |
| --- | --- | --- |
| **Access decision metadata** | Điều tra đọc dữ liệu, policy denial. | IP/actor/object refs có thể liên kết cá nhân. |
| **DML change metadata** | Trace integrity, deletion, data correction. | Record refs có thể chỉ tới dữ liệu đã xóa. |
| **Privilege/DDL/control-plane** | Chứng minh ai sửa quyền/cấu hình. | Audit source critical, tamper monitoring và retention dài theo rủi ro. |
| **Bulk export event** | Điều tra exfiltration hoặc recipient disclosure. | Count/destination, không lưu raw exported payload. |
| **Authentication failures** | Threat detection. | High volume, IP/device user metadata, alert noise. |
| **Temporary raw query capture** | Forensic deep dive đã được duyệt. | TTL ngắn, restricted zone, approval, cleanup. |
| **Immutable audit backups** | Recovery/audit integrity. | Window/hold và key lifecycle, không tự cho phép reuse. |
| **Incident evidence case** | Chứng minh điều tra đã diễn ra. | Scoped hold, chain of custody, expiry/review. |

### Event-level TTL và storage-level retention

Nếu dùng **partition/WORM storage**, có thể không xóa sớm từng event. Vì vậy thiết kế cần làm rõ **audit retention schedule, immutable retention windows, hold exceptions, view restrictions và key scoping** ngay từ đầu. Không chọn WORM window dài tùy tiện rồi khẳng định không thể giảm dữ liệu.

### Lưu bao lâu là “đủ”?

Đánh giá **detection lookback, legal/compliance needs, recovery horizon, security incident latency, business dispute windows, costs và data subject impact**, có owner/rationale. Nếu log high-volume có giá trị điều tra giảm theo thời gian, có thể **tier/archive/aggregate** theo policy; nhưng aggregation phải giữ đủ evidence cần thiết và không vô tình xóa event đang dưới hold.

### Không tạo bản sao để “phòng khi cần”

Một tháng audit logs có thể đã nằm ở **source host, log shipper buffer, queue, SIEM hot index, cold archive và backup**. Mỗi lớp cần **copy registry, encryption, access và expiry**, không chỉ đặt TTL ở một bảng SQL.

## 27. Audit log và yêu cầu xóa dữ liệu cá nhân

Nếu business record bị xóa theo điều kiện hợp lệ, audit log có thể vẫn cần giữ **sự kiện tối thiểu** để chứng minh hành động và bảo vệ hệ thống. Nhưng giữ audit phải có **purpose/retention/authorization riêng**, không tự giữ raw record trước/sau chỉ vì audit.

### Ví dụ vòng đời xóa

~~~text
T0  Bản ghi lịch hẹn R còn active, có một số access events tối thiểu.
T1  Retention hoặc request hợp lệ yêu cầu xóa R khỏi dữ liệu nghiệp vụ.
T2  Service xác minh target/purpose/hold và ghi deletion intent metadata.
T3  Source rows, search/cache/copies được xử lý theo manifest.
T4  Audit ghi target outcomes, không sao chép OLD.contact_phone.
T5  Audit metadata hết retention theo lịch của chính audit,
    nếu không còn valid hold thì được loại theo policy.
T6  Khi backup restore, current deletion ledger chặn hồi sinh R.
~~~

### Phân biệt ba loại deletion

| Loại | Thực chất | Bằng chứng |
| --- | --- | --- |
| **Business record deletion** | Xóa/hạn phục vụ bản ghi tại DB và downstream. | Scoped target receipt/readback/retention state. |
| **Audit event retention expiry** | Xóa/expire event sau thời hạn audit có căn cứ. | Storage/object lifecycle result, hold checks. |
| **Audit correction/annotation** | Bổ sung context cho event sai hoặc thiếu. | Append correction/superseding event, không sửa dấu vết gốc âm thầm. |

### Không sử dụng audit như hồ sơ khách hàng phụ

Nếu một công cụ CRM thiếu dữ liệu sau khi xóa, không được dùng audit warehouse như **“bản backup customer profile”** để tự khôi phục contact. Nếu audit chỉ có metadata opaque, khả năng bị dùng lại cho mục đích ngoài scope giảm đáng kể.

### DSAR/access request không tự tương đương SELECT mọi audit event

Audit có thể chứa **data của nhiều cá nhân, điều tra bảo mật, privileged actors, IP và third parties**. Quy trình cung cấp/giới hạn/xóa thông tin theo quyền thực tế cần **scope, review/redaction, evidence và quy định áp dụng**, không chạy một query trả toàn bộ audit logs của tenant cho bất kỳ caller nào.

## 28. Legal hold và chứng cứ điều tra

**Legal hold/incident hold** có thể yêu cầu bảo toàn một tập evidence liên quan trong thời gian phù hợp; nó **không cho phép mọi analyst đọc raw event hoặc dùng dữ liệu để huấn luyện AI**. Một hold phải có:

1. **Hold_ref và authority** được kiểm chứng theo quy trình.
2. **Target scope:** event IDs, classes, subjects/cases hoặc partitions theo cơ sở xác định.
3. **Reason và start/effective time**, không cần viết toàn bộ sensitive case vào field chung.
4. **Approver, owner và access restrictions**.
5. **Điều kiện review/expiry/release**, tránh hold tồn tại vô hạn do bỏ quên.
6. **Storage targets:** hot index, cold archive, immutable vault, copies và external legal/e-discovery exports.
7. **Protection:** tamper-evidence, encryption, custody, exported evidence receipts.
8. **Release process:** sau khi hold kết thúc, tính lại retention eligibility và cleanup.

### Không giả mọi target có xóa hạt mịn

Nếu hold nằm trên immutable partition chứa cả dữ liệu không liên quan, cần đánh giá **granularity, policy trade-off, access isolation và expiry**; không tự phá storage để xóa một event hoặc giữ mọi partitions mãi mãi.

### Tránh lộ dữ liệu qua incident tickets

Incident report nên dẫn tới **evidence_ref, outcome, time range và case scope**, không chép raw SQL đầy literal hoặc list customer_phone vào bình luận cho một channel rộng. Forensic evidence chứa nội dung thật phải ở **kho restricted**, có chain of custody và retention riêng.

## 29. Backup/restore của database audit và chống mất dấu vết

Audit cũng là dữ liệu cần backup/recovery tùy mục đích, nhưng **restore có thể làm lùi trạng thái audit** nếu chỉ phục hồi cùng snapshot database source. Một attacker có thể muốn restore bản cũ để xóa dấu vết của mình hoặc khôi phục policy cũ.

### Thiết kế theo failure domain

~~~mermaid
flowchart TD
    DB[("Source DB and transactional changes")] --> NAT["Native DB/control-plane audit"]
    DB --> OUT["Application/outbox audit"]
    NAT --> REMOTE[("Independent protected audit store")]
    OUT --> REMOTE
    REMOTE --> BACK[("Protected immutable/backup copies")]
    DEL[("Current deletion/retention decisions")] --> REST["Isolated restore and reconciliation"]
    BACK --> REST
    REST --> VERIFY{"Evidence coverage and integrity valid?"}
    VERIFY -- "No" --> HOLD["Hold, investigate gaps, mark PARTIAL/UNKNOWN"]
    VERIFY -- "Yes" --> LIVE["Approved restricted audit service"]
~~~

### Restore guard

1. Xác minh **copy provenance, manifest, integrity, key availability và retention eligibility**.
2. Phục hồi vào **isolated environment**, không mở audit search hoặc export đại trà ngay.
3. Nạp **current deletion/hold decisions, access policies, reviewer grants và key policies** từ nguồn tin cậy độc lập hoặc tương đương.
4. Đối chiếu **event sequence/watermarks/anchors** để phát hiện gaps/truncation/duplicate.
5. Reapply **revocations và restricted fields**, kiểm tra không tạo lại old raw query logs ngoài retention.
6. Test **audit-of-audit, search permissions, ingestion continuity, alerts và downstream copies**.
7. Chỉ cutover sau khi validation đạt; còn gap thì **PARTIAL/UNKNOWN** và follow-up.

### Không dựa vào read replica làm audit archive

Replica có thể nhận cùng DELETE hoặc role change như primary, log retention có thể không độc lập, credential bị xâm nhập có thể ảnh hưởng cả hai. Cần **separate protected audit sink** nếu muốn có evidence trước privileged tampering/ransomware.

### Audit backups có thể chứa raw sensitive logs cũ

Khi giảm query logging, backups cũ vẫn có thể giữ bản raw literal. Cần **classification, restricted restore, retention, crypto-key lifecycle và cleanup** cho generations cũ; không báo “đã làm sạch audit” chỉ vì collector mới không còn raw statements.

## 30. Kiểm soát thay đổi audit và schema drift

Một hệ đang audit tốt có thể mất coverage sau migration:

- Thêm bảng **customer_private_notes** nhưng không bật read audit.
- Đổi tên/di chuyển bảng sang schema khác làm audit object rule không match.
- Tạo view materialized hoặc read replica mới không đưa vào coverage.
- Bật optimization/caching khiến DB read không còn xuất hiện ở primary.
- Triển khai connection pool dùng role chung và làm mất actor correlation.
- Database upgrade làm audit extension/config không tương thích.
- Thêm field Restricted nhưng row audit ghi full JSON vào error logs.
- Import/migration bulk ghi dữ liệu không qua application audit.

### Change gate

1. **Schema diff/data classification review**: field nào mới hoặc nhạy cảm hơn?
2. **Policy update**: object/operation/role/tenant/purpose coverage thay đổi ra sao?
3. **Native/trigger/app configuration diff**: collector, extension, log destination, audit table và role có hoạt động?
4. **Synthetic tests**: SELECT/UPDATE/DELETE/DDL/GRANT trong môi trường được phép.
5. **No-secret logging test**: marker giả không xuất hiện ngoài restricted stores.
6. **Performance/reliability tests**: audit latency, event drops, queue lag.
7. **Versioned evidence**: change_ref, reviewer, effective time, coverage result.

### Không cập nhật policy theo hướng rộng lên vì test fail

Nếu một bảng mới không được audit, không tự bật **log all statements with full parameter values** để nhanh PASS. Cần chọn **event types, sensitive data handling và collectors** đúng, benchmark overhead và kiểm tra false positives/false negatives.

## 31. Phát hiện bất thường và cảnh báo database audit

Audit có thể giúp phát hiện sự cố bằng **rules, baselines và điều tra correlation**; nhưng anomaly không tự chứng minh hành vi xấu. Alert cần ít dữ liệu và đường xử lý có owner.

| Pattern | Dấu hiệu | Lưu ý |
| --- | --- | --- |
| **Bulk SELECT** | Principal đọc nhiều rows/objects hơn baseline. | Reporting jobs có legitimate bulk, cần purpose/owner. |
| **Cross-tenant access attempts** | Denials hoặc query patterns sai tenant. | RLS empty result không chắc là explicit denial. |
| **Sudden privilege GRANT** | Sensitive table SELECT tới role mới. | Check change ticket/approval và effective scope. |
| **Audit disabled/collector gap** | Ngừng heartbeat, log config changed, queue backlog. | Có thể outage hoặc attack; phải triage nhanh. |
| **Unusual DBA activity** | READ/EXPORT ngoài JIT window. | DBA legitimate maintenance khác insider abuse. |
| **High-volume DELETE/TRUNCATE** | Record count/DDL destructive spike. | Scheduled retention jobs cũng cần expected window/ref. |
| **New copy destination** | Backup/export sang account/location lạ. | Cloud control-plane và KMS logs cần correlation. |
| **Sensitive query at odd time** | Off-hours access từ source chưa biết. | Không dùng thời gian đơn lẻ làm chứng cứ vi phạm. |
| **Multiple failed auth** | Login failures hoặc policy denied spikes. | Rate controls và alert anti-flood. |
| **Audit store accessed in bulk** | Export/search audit về nhiều people/tenants. | Audit-of-audit, restricted access. |
| **Replay of deleted records** | Copy/restore/ETL sau deletion watermark. | Current deletion ledger và version guard. |

### Alert schema tối thiểu

~~~json
{
  "alert_ref": "db-audit-alert-demo-028",
  "rule_ref": "unexpected-confidential-read-volume:v3",
  "source_ref": "db-audit-collector-demo",
  "principal_ref": "reporting-workload-demo",
  "object_class": "Confidential",
  "scope_ref": "tenant-demo-A",
  "observed_window_ref": "window-demo-028",
  "safe_count_band": "UNUSUALLY_HIGH",
  "correlation_ref": "investigation-demo-028",
  "confidence": "REQUIRES_TRIAGE",
  "owner_ref": "security-on-call",
  "evidence_ref": "protected-query-events-demo-028",
  "payload_included": false
}
~~~

Một alert không cần chứa **câu SQL có email, raw row samples hoặc key/token**. Chỉ khi investigator có authority mới truy nguồn restricted theo case và ghi custody evidence.

### Nhiễu cảnh báo

Nếu policy gửi alert cho mọi SELECT hợp lệ, đội vận hành sẽ bỏ qua cảnh báo và chi phí lưu tăng. Dùng **context-aware thresholds theo job/case/tenant/volume**, tuning với synthetic data và incident review; kiểm tra **missed events** chứ không chỉ giảm số alerts.

## 32. Hiệu năng, tính sẵn sàng và ngân sách sự kiện

Audit làm tăng **I/O, CPU, log volume, network, storage và search/index load**; một trigger per-row trên bảng update liên tục có thể ảnh hưởng latency đáng kể.

| Yếu tố | Rủi ro | Biện pháp |
| --- | --- | --- |
| **Per-row trigger** | Đắt khi bulk UPDATE/DELETE, lock và transaction latency. | Benchmark, chọn event metadata, statement-level/CDC khi phù hợp. |
| **Full SQL logging** | I/O nặng, statement literals/PII leak. | Scoped native audit, fingerprint/controls, safe destinations. |
| **Collector outage** | Queue backlog, loss hoặc service blocking. | Durable buffer, DLQ có retention, alert và documented fail behavior. |
| **Peak exports** | Hàng triệu events tạo storm. | Aggregated safe counts + specific high-risk events khi được phê duyệt. |
| **High cardinality IDs** | Index/search lớn và liên kết người dùng. | Partitioning, access-limited targeted indexes, retention. |
| **Audit table locking** | Insert slowdown, race với business transaction. | Capacity planning, protected asynchronous collector nếu hợp lệ. |
| **Large queries** | SQL text capture dài, storage bùng nổ. | Query class, normalized fingerprint, configured truncation khi đúng mục tiêu. |
| **Cloud log ingestion cost** | Overcollection rất đắt; retention kém. | Risk-based event classes, tiering, cost monitoring. |
| **Cross-region shipping** | Latency/data transfer và geographic obligations. | Approved location/recipient, encrypted transport, tested recovery. |

### Không hạ coverage ngầm khi quá tải

Nếu sampling hoặc drop events để chịu tải, cần phân biệt **critical audit classes không được sample** với **performance telemetry có thể aggregate**. Một event **GRANT sensitive role** không nên bị lấy mẫu ngẫu nhiên rồi mất. Coverage policy phải ghi **event priority, overload behavior và proof of dropped-event counts**.

### Fail closed ở đâu?

Một số thao tác high-risk (ví dụ bulk export dữ liệu Restricted) có thể được policy yêu cầu **không thực hiện khi protected audit writer unavailable**. Nhưng chặn mọi transaction của mọi service do audit sink chậm có thể gây outage lớn. Quyết định cần **BIA/threat model**, durable outbox và clear emergency procedure; không tự chuyển fail-open không review.

### Test load không dùng dữ liệu thật

Benchmark có thể dùng **synthetic dataset cùng phân bố kích thước, update rate và key patterns**, đo **p50/p95/p99 latency, I/O, event throughput, collector lag, drop rate và recovery time**. Không copy production PII sang performance lab chỉ để đo trigger.

## 33. Coverage matrix: primary, replica, ETL và cloud control plane

Audit architecture phải liệt kê **đường truy cập thật** trước khi tuyên bố có thể giám sát. Bản đồ này gắn chặt với kiểm kê dữ liệu, copy registry và phân loại tác động.

| Đường truy cập | Ví dụ | Lớp evidence có thể cần | Coverage gap thường gặp |
| --- | --- | --- | --- |
| **Application → primary DB** | REST API đặt lịch. | Business audit + DB read/write + correlation. | Service account chung, không có end user. |
| **Application → read replica** | Dashboard/GET API. | Replica native audit + application access. | Chỉ bật audit trên primary. |
| **Scheduled ETL** | Nightly warehouse sync. | Workload identity, SQL/object audit, output receipt. | Job query qua read-only role không vào app logs. |
| **Data science notebook** | Analyst query customer table. | DB role/session audit + environment/export controls. | Notebook local CSV, shared credentials. |
| **DBA console/maintenance** | Direct SELECT/ALTER/GRANT. | Native audit, control-plane, JIT approval. | Bypass app trigger/correlation. |
| **CDC/logical replication** | Connector đọc WAL. | Replication slot/publication/control log, consumer registry. | Không có SELECT dù dữ liệu rời DB. |
| **Backup/snapshot** | Cloud snapshot/export. | Backup API, IAM/KMS/control-plane, destination. | DB audit chỉ thấy SQL, không thấy storage copy. |
| **Object export** | COPY/download to cloud bucket. | DB action + storage object creation + recipient. | SQL success không đồng nghĩa delivery. |
| **BI/warehouse** | Query derived data. | Warehouse query audit và dataset lineage. | Source DB không thấy downstream read. |
| **Search/cache** | Query PII đã index. | App/cache/search read audit, ACL. | Primary DB không được query. |
| **Migration/deployment** | ALTER table, backfill rows. | Change ID, DDL/native audit, deploy logs. | Migration role privileged tắt trigger. |
| **Disaster recovery restore** | Restore old snapshot. | Cloud backup audit, current deletion ledger, cutover gate. | Old roles/logs/records được phục hồi ngoài policy. |
| **Vendor support/managed DB** | Provider operations. | Vendor/service attestations, support access/contract. | Không có per-action visibility từ phía khách. |
| **External SaaS connector** | CRM sync. | Source query + connector + SaaS receipt/copy. | Không biết downstream exports/vendor backup. |

### Coverage state theo từng cặp source–event

Một bảng coverage nên gồm **source_ref, operation_class, audit_mechanism, enabled_state, last_tested_at, evidence_ref, owner, expected_volume, actual_observation, limitations và review_due**. Không dùng một cờ global **auditing_enabled=true** để suy mọi SELECT/role change/restore đã được bảo vệ.

### Managed DB không đồng nghĩa native audit tuyệt đối

Cloud provider có thể cung cấp control-plane API logs nhưng **không log mỗi SQL SELECT** nếu data-plane audit chưa bật hoặc feature không sẵn. Ngược lại, SQL audit có thể không ghi **snapshot copy, security group change hay key policy update**. Phải phân biệt deployment/service capabilities và đánh giá **documented gaps**; không mặc định vendor nhìn thay cho đội vận hành tất cả thao tác.

### Khả năng xác minh của bên thứ ba

Nếu một phần backup hoặc admin activity do vendor quản lý và người dùng không truy cập được log thô, có thể ghi **DECLARED (contract/vendor evidence)** và review độc lập ở mức rủi ro. Đừng tự gán OBSERVED; đồng thời không đưa full production data cho vendor chỉ để “test audit”.

## 34. SQL: điều tra từ metadata mà không truy raw PII

Những truy vấn dưới đây minh họa dùng **audit_secure.db_change_events** đã định nghĩa. Chúng không kiểm tra được SELECT/GRANT nếu chưa có ingestion bổ sung; cần nguồn native/security audit và schema event khác tương ứng.

### 34.1. DML bất thường theo tenant/object/time

~~~sql
SELECT
    tenant_ref,
    source_table_ref,
    operation,
    database_login_role,
    COUNT(*) AS event_count,
    MIN(event_time) AS first_seen,
    MAX(event_time) AS last_seen
FROM audit_secure.db_change_events
WHERE event_time >= :approved_window_start
  AND event_time < :approved_window_end
  AND source_table_ref = :reviewed_table_ref
GROUP BY
    tenant_ref, source_table_ref,
    operation, database_login_role
HAVING COUNT(*) >= :reviewed_event_threshold;
~~~

**COUNT(*) là số audit row events trong phạm vi trigger**, không phải tự động số người bị ảnh hưởng hoặc số queries thành công. Một DML operation có thể sửa nhiều rows và tạo nhiều events; nếu trigger/collector disabled sẽ có gap.

### 34.2. Các metadata events thiếu correlation

~~~sql
SELECT
    source_table_ref,
    database_login_role,
    COUNT(*) AS uncorrelated_events
FROM audit_secure.db_change_events
WHERE event_time >= :window_start
  AND event_time < :window_end
  AND trusted_request_ref IS NULL
GROUP BY source_table_ref, database_login_role
ORDER BY uncorrelated_events DESC;
~~~

Một event không có request_ref có thể do **DBA, migration, batch job hoặc context propagation lỗi**, không chứng minh độc hại. Trước khi áp mandatory correlation cho mọi role, cần phân loại **human/admin/service/maintenance paths** và quy định cơ chế phù hợp.

### 34.3. Tìm thay đổi trên một object đã xác minh

~~~sql
SELECT
    event_id,
    event_time,
    source_table_ref,
    operation,
    changed_field_names,
    database_login_role,
    trusted_request_ref,
    policy_ref
FROM audit_secure.db_change_events
WHERE tenant_ref = :authorized_tenant_ref
  AND record_ref = :verified_scoped_record_ref
  AND event_time >= :approved_start
  AND event_time < :approved_end
ORDER BY event_time, event_id;
~~~

**Truy vấn điều tra phải có case, verified tenant/object scope và reviewer permission**; không cho user tự thay parameter để xem mọi record. Bản thân hành động query audit phải được audit theo policy.

### 34.4. Không dùng direct SQL để xóa audit khi hết hạn

~~~sql
-- Chỉ tạo danh sách CANDIDATE để lifecycle controller review.
SELECT
    retention_ref,
    source_table_ref,
    MIN(event_time) AS oldest_event,
    MAX(event_time) AS newest_event,
    COUNT(*) AS candidate_count
FROM audit_secure.db_change_events
WHERE event_time < :reviewed_retention_cutoff
GROUP BY retention_ref, source_table_ref;
~~~

**Không DELETE trực tiếp dựa trên truy vấn này.** Controller phải kiểm tra **current retention rules, hold, incident freeze, copy locations, immutable storage và deletion authority**. Nếu records được partition theo event time, cần tránh xóa partition chứa case dưới hold.

### 34.5. Đối soát native SELECT và app audit

Có thể có nguồn normalized audit khác (tên bảng minh họa):

~~~sql
-- Hypothetical normalized audit sources, not tables created above.
SELECT a.correlation_ref, a.actor_ref, a.purpose_ref, n.db_role
FROM app_read_audit AS a
LEFT JOIN native_db_access_audit AS n
  ON n.correlation_ref = a.correlation_ref
 AND n.source_object_ref = a.expected_object_ref
WHERE a.event_time >= :window_start
  AND a.event_time < :window_end
  AND n.event_ref IS NULL;
~~~

Kết quả này là **candidate mismatch**, không tự chứng minh “app đọc mà DB không audit”: dữ liệu có thể đến từ cache, correlation thiếu, replica khác, ingest lag hoặc native audit configured gaps. Investigation cần **source selection và timing semantics** trước khi gắn nhãn failure.

## 35. YAML audit policy: mục đích, coverage và lifecycle

YAML dưới đây là **policy-as-data minh họa**, không phải file config trực tiếp cho PostgreSQL/pgAudit/cloud provider. Nó phải được chuyển thành **DB logging, grants, application audit, collector rules và lifecycle** đã kiểm thử.

~~~yaml
policy_id: classified_database_audit
policy_version: 4
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Database
topic: Database audit
default_audit_decision: require_scoped_evidence
owners:
  data: database_data_owner
  platform: database_platform_owner
  security: security_operations_owner
  privacy: data_protection_governance
  evidence: independent_audit_custodian
scope:
  instances:
    - approved_primary_db
    - approved_read_replicas
    - approved_analytics_copy
  include_admin_and_control_plane: true
  include_application_and_direct_db_paths: true
  unknown_data_classification: review_as_high_risk
event_requirements:
  - operation: SENSITIVE_READ
    sources:
      - native_db_or_equivalent_access_audit
      - verified_application_decision
    fields:
      - actor_or_workload_ref
      - database_principal
      - object_class
      - query_fingerprint_if_safe
      - purpose_and_policy_ref_if_verified
      - event_time_and_correlation
      - scoped_outcome
  - operation: SENSITIVE_DML
    sources:
      - committed_row_change_or_cdc
      - verified_application_audit
    fields:
      - opaque_record_ref
      - tenant_scope_ref
      - changed_field_names
      - transaction_ref
      - safe_event_outcome
  - operation: PRIVILEGE_AND_DDL
    sources:
      - native_database_security_audit
      - change_control_approval
    fields:
      - grantor_and_grantee_refs
      - object_and_privilege_class
      - action_and_outcome
      - approved_change_ref
  - operation: BACKUP_AND_RESTORE
    sources:
      - verified_control_plane_audit
      - protected_recovery_manifest
    fields:
      - copy_ref
      - destination_ref
      - key_access_ref
      - independent_deletion_ledger_watermark
      - restore_validation_ref
prohibited_data_in_general_audit:
  - raw_password_and_api_token
  - private_key_or_dek_material
  - full_customer_record_or_support_note
  - raw_query_literals_and_binds
  - full_export_body_and_document
  - arbitrary_exception_payload
attribution:
  require_verified_workload_identity: true
  correlate_app_actor_from_trusted_source: true
  never_trust_client_declared_role_or_tenant: true
  database_session_context_is_not_authorization: true
protection:
  encrypt_in_transit_and_at_rest: true
  separate_write_read_retention_and_key_roles: true
  restrict_audit_search_and_exports: true
  monitor_audit_configuration_changes: true
  independent_failure_domain_for_critical_evidence: true
  tamper_evidence_design_ref: approved_audit_integrity_plan
retention:
  schedule_ref: classified_database_audit_schedule
  event_class_specific_retention: true
  hold_review_required: true
  raw_forensic_capture_requires_exception: true
  raw_capture_expiry_required: true
  inventory_hot_cold_queue_and_backup_copies: true
restore:
  require_source_integrity_verification: true
  require_current_grants_and_deletion_reconciliation: true
  prevent_unapproved_raw_log_resurrection: true
  require_audit_sequence_gap_checks: true
assurance:
  declare_coverage_by_entrypoint_and_event: true
  synthetic_sensitive_marker_tests: true
  periodic_privilege_change_and_select_tests: true
  monitor_collector_lag_and_drop_count: true
  status_values:
    - OBSERVED
    - RECONCILED
    - DECLARED
    - PARTIAL
    - UNKNOWN
review_triggers:
  - sensitive_schema_or_classification_change
  - new_replica_read_endpoint_or_export_job
  - database_upgrade_or_audit_extension_change
  - new_admin_or_bypass_role
  - change_to_audit_collector_or_retention
  - security_incident_or_bulk_export_anomaly
  - backup_restore_or_service_migration
~~~

### Đây chưa phải enforcement

Một file YAML có **prohibited_data_in_general_audit** không thể tự ngăn Postgres statement logger ghi raw literals, cũng không thể ngăn một DBA SELECT từ read replica. Phải có **source configuration tests, receiver schema validation, role controls và incident evidence**. Nếu không biết engine có hỗ trợ sự kiện nào, ghi **UNSUPPORTED/UNKNOWN** và design compensating control thay vì giả phát sinh native event.

### Phân tách audit policy và data access policy

**database audit policy** quyết định *ghi bằng chứng gì khi có hoạt động*; **access policy/RLS/field projection** quyết định *hoạt động nào được phép*. Chúng bổ sung nhau. Không dùng **audit_enabled** làm lý do cho phép SELECT dữ liệu Restricted.

## 36. KPI và monitoring database audit

| KPI | Điều đo | Giới hạn |
| --- | --- | --- |
| **Critical object coverage** | Bảng/asset Confidential/Restricted có audit source theo yêu cầu. | Asset inventory thiếu làm mẫu số sai. |
| **Entry-point coverage** | Primary, replica, ETL, DBA, backup, export có evidence path. | Có path không đồng nghĩa event thực nhận. |
| **Sensitive operation coverage** | SELECT/DML/DDL/GRANT/DELETE/RESTORE event classes được test. | Trigger alone không phủ SELECT. |
| **Trusted attribution rate** | Events liên kết được DB principal, workload và business actor khi có. | Actor do client khai không được tính verified. |
| **Purpose correlation coverage** | Sensitive operations có policy/case evidence. | Purpose_ref có mặt không chứng minh approval hợp lệ. |
| **Collector integrity/lag** | Độ trễ ingest, sequence gaps, drop count. | Không phát hiện nguồn chưa gửi sự kiện. |
| **Tamper evidence validation** | Audit batches/signatures/anchors hợp lệ. | Không chứng minh coverage mọi action. |
| **Secret/PII leak test coverage** | Synthetic markers không rò vào general audit. | Detector/test có false negatives. |
| **Audit search permission compliance** | Investigators được đúng scope/JIT và bị audit lại. | Không chứng minh không có offline leaked copies. |
| **Retention coverage** | Hot/cold/queue/backup copies có owner/expiry. | Config TTL không chứng minh xóa đã thực thi. |
| **Deletion/hold reconciliation** | Audit copies xử lý đúng retention/valid hold. | Hold có thể chưa có ngày review. |
| **Incident evidence completeness** | Critical case có timeline đa nguồn và gaps rõ. | Con số 100% cases không đảm bảo every fact known. |

### Công thức ví dụ

~~~text
critical_object_audit_coverage =
  discovered_sensitive_db_objects_with_tested_required_event_paths
  / discovered_sensitive_db_objects_in_scope

verified_actor_correlation_rate =
  scoped_events_with_authenticated_business_or_workload_attribution
  / scoped_events_that_require_actor_correlation

audited_entrypoint_coverage =
  discovered_db_data_paths_with_tested_evidence_sources
  / discovered_db_data_paths_in_scope

audit_copy_lifecycle_coverage =
  discovered_audit_copies_with_owner_and_verified_retention_plan
  / discovered_audit_copies_in_scope

critical_event_ingest_rate =
  critical_test_events_verified_in_protected_store
  / critical_test_events_emitted_under_controlled_test
~~~

### Không biến 0/0 thành 100%

Khi mẫu số không có quan sát, báo **NO_DATA/NOT_APPLICABLE** kèm cohort, time window, discovery sources. Mọi KPI cần phân biệt **configured coverage, tested coverage và observed production coverage**. Nếu native source không thu được SELECT trên read replica, đó là **gap**, không tính PASS vì primary có audit.

### Dashboard tối thiểu

Hiển thị **event rate theo class/tenant tier/entry point, ingestion lag, missing heartbeat, privileged actions, number of retention overdue copies, unknown coverage, evidence verification failures và triage ownership**. Không hiện raw SQL literals, personal IDs hoặc sensitive object values vào dashboard chung.

## 37. Ma trận kiểm thử Database audit

Kiểm thử phải chứng minh **có event đúng loại, đúng scope, không lộ raw data, có nguồn tin cậy và không báo quá mức**. Dùng **synthetic fixtures**, fake tokens và test tenants; không ghi dữ liệu thật vào logs chỉ để xác nhận detector.

| Nhóm | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **Asset scope** | Bảng Confidential mới được thêm. | Inventory/map cập nhật; required read/DML paths được review và test. |
| **Unlabeled column** | JSONB field mới có thể chứa PII. | Review classification; không auto log full JSON. |
| **Sensitive SELECT** | Role ứng dụng query view có customer info. | Native/app read evidence theo policy, không raw values. |
| **SELECT via replica** | Reporting SELECT từ read-only replica. | Replica access coverage được chứng minh hoặc gap rõ. |
| **SELECT via cache** | Profile đến từ cache không query DB. | Application/cache read audit phù hợp; không ép tạo fake DB SELECT. |
| **DML single row** | Update appointment_status đúng scope. | Committed row event có record_ref, field name và correlation. |
| **DML bulk** | Update nhiều records trong một statement. | Count/volume evidence chính xác theo mechanism, không duplicate kết luận. |
| **Insert and delete** | New booking, then valid deletion. | Event metadata, no raw OLD/NEW content. |
| **Rollback** | UPDATE rồi ROLLBACK. | In-transaction trigger audit cũng rollback; failed attempt nếu bắt buộc từ nguồn khác. |
| **Deadlock/retry** | Transaction đầu thất bại, lần hai commit. | Tách attempted/retried/committed; event count không tự double count. |
| **Idempotent outbox** | Relay crash sau gửi event trước ack. | Retry được dedup theo event_ref và trusted source. |
| **Failed authorization** | User A hỏi booking tenant B. | Deny trước DB read; safe refusal event, không leak existence. |
| **RLS empty result** | Query SELECT bị RLS lọc hết rows. | Không tự coi SQL success là authorized data delivered. |
| **RLS superuser bypass** | Admin đặc quyền query bảng. | Coverage/threat model ghi bypass và native privileged audit. |
| **Wrong DB role** | App dùng elevated role vô tình. | Privilege/role drift alert và review. |
| **Shared connection** | User A và B dùng cùng pool connection. | Correlation không gán actor A sang B; transaction context cleanup. |
| **Spoofed GUC** | Client đặt app.actor_ref giả. | Không dùng GUC làm authenticated identity/authorization. |
| **Direct DBA SELECT** | DBA đọc bảng bỏ qua application. | Native/privileged evidence hoặc documented gap. |
| **DDL** | ALTER TABLE thêm free text column. | Native DDL event + approval, schema drift review. |
| **DCL** | GRANT SELECT lên bảng Restricted. | Grantor/grantee/object/approval/ref và alert. |
| **Audit disabled** | Privileged user tắt trigger/extension/log shipping. | Independent change evidence, missed heartbeat alert. |
| **Read replica not configured** | Primary log đủ, replica silent. | Coverage dashboard không báo 100%. |
| **Logical replication** | CDC connector lấy rows qua WAL. | Slot/publication/config/consumer evidence, không đòi SELECT giả. |
| **Bulk export** | Worker tạo CSV từ query. | DB query + export artifact + recipient receipts được correlate. |
| **Export canceled** | API nhận request nhưng job fail. | Không báo delivered; trạng thái FAILED/PARTIAL. |
| **Unauthorized recipient** | Export gửi destination URL do user tự điền. | Deny trước query/egress, no materialized copy. |
| **Statement literal** | SQL query có fake email/token trong WHERE. | Không xuất ra general logs/SIEM; restricted capture nếu approved. |
| **Driver exception** | DB error chứa text từ query body. | Error category safe, không raw SQL/credentials. |
| **Changed field audit** | Contact phone được cập nhật. | Log tên field, không old_phone/new_phone. |
| **JSONB change** | Large nested content thay đổi. | Không serialize toàn nested payload ra audit. |
| **Credential leak** | Test fake DB password được truyền vào call. | Native/collector policy không giữ password/token. |
| **Principal identity** | Pool dùng service role. | Business actor liên kết từ authenticated app event; không tự suy. |
| **Privilege escalation** | SET ROLE hoặc grant membership thay effective role. | Role change/control evidence và reviewer attention. |
| **Control-plane backup** | Cloud API tạo snapshot ngoài destination. | Snapshot/IAM/KMS/control-plane audit và alert. |
| **KMS failure** | Audit store key unavailable. | Fail behavior/queued events theo policy, no plaintext fallback. |
| **Collector delay** | Queue backlog tăng. | Lag/heartbeats/alerts, no silent success. |
| **Collector drop** | Queue đầy và bỏ event critical. | Detection/explicit gap, critical audit không sample tùy tiện. |
| **Audit tamper** | Attempt sửa event trong source DB. | Restricted privileges, independent integrity/anchor evidence. |
| **Hash chain validation** | Event bị tráo nhưng anchor giữ nguyên. | Verification fail; key/anchor review. |
| **Audit-of-audit** | Investigator tải báo cáo nhiều tenants. | Recorded reviewer access/export và permission verification. |
| **Audit tenant scope** | Reviewer tenant A query audit tenant B. | Deny hoặc aggregate phù hợp, không leakage. |
| **Retention expiry** | Audit partition đến hạn xóa. | Hold/recovery checks, lifecycle receipt. |
| **Legal hold** | Case giữ selected audit events. | Chỉ scope cần thiết được bảo vệ, không mở quyền đọc chung. |
| **Hold release** | Hold được kết thúc. | Recompute expiry, cleanup theo policy, evidence. |
| **DSAR request** | Người dùng yêu cầu xử lý personal data. | Scope/review protected; không dump all audit records. |
| **Backup restore** | Restore audit snapshot chứa old sensitive logs. | Restricted isolation, current policy/retention apply trước serving. |
| **Deleted record resurrection** | Restore business DB trước legitimate deletion. | Current deletion ledger ngăn phục vụ lại data. |
| **Clock skew** | App và DB timestamps lệch. | Correlation + source/collector timestamps, không dựa timestamp duy nhất. |
| **Event dedup after failover** | Collector nhận same event qua primary và replica. | Bảo toàn source identity/event ID, dedup đúng scope. |
| **Cloud managed limitation** | Provider không xuất SQL SELECT audit. | DECLARED/UNKNOWN hoặc compensating app/proxy audit, không claim full. |
| **Performance pressure** | Bulk UPDATE làm audit trigger tăng p99 latency. | Benchmark, capacity và explicit policy trước tuning. |
| **Service resilience** | Audit sink outage trong high-risk export. | Fail closed hoặc buffered policy theo approved risk; alert. |
| **Training data logs** | Dev dùng audit data để fine-tune AI. | Purpose/recipient gate riêng; không tự reuse. |
| **Test data leakage** | CI log chứa production snapshot. | Deny, synthetic fixture và cleanup. |

### Test ba loại sự kiện trên một action

Với một UPDATE thành công, nên phân biệt **ứng dụng cho phép → DB commit row → collector nhận event**. Với UPDATE fail, có thể có **authorization attempted/denied** và **DB statement failed** nhưng không có **committed row change**. Negative tests phải xác minh **không có unauthorized data read/mutation/egress**, không chỉ kiểm tra HTTP 403.

### Test accuracy của audit status

Một event DML đã xuất hiện trong outbox sau commit nhưng collector chưa nhận có trạng thái **COMMITTED_PENDING_DELIVERY** ở workflow; sự kiện tại protected audit store mới có evidence **INGESTED**. Nếu SIEM rule chạy với partial data, findings nên ghi **coverage gap, lag và confidence**, không trình bày như timeline hoàn hảo.

## 38. Gherkin: tiêu chí nghiệm thu Database audit có trách nhiệm

~~~gherkin
Feature: Minimal, attributable and protected database audit

  Scenario: A sensitive read has trustworthy correlation
    Given an authenticated support agent requests an authorized booking
    And the booking contains confidential contact information
    When the application reads a minimal projection
    Then an application access decision is recorded
    And the configured database read audit is correlated where supported
    And raw contact values are not copied into general audit events

  Scenario: A row update records changed field names only
    Given an authorized agent updates a booking status
    When the database transaction commits successfully
    Then the committed change evidence identifies the booking reference
    And it includes the changed field name
    And it does not contain the old or new customer contact values

  Scenario: A rolled back update is not reported committed
    Given an update trigger records changes inside a transaction
    When the transaction is rolled back
    Then its in-transaction audit rows are not persisted as committed changes
    And required failed-attempt evidence comes from an independent path

  Scenario: A SELECT cannot be audited only with DML triggers
    Given a confidential table has INSERT UPDATE DELETE row triggers
    When a reader issues SELECT against that table
    Then the trigger is not treated as a SELECT audit source
    And required read evidence is tested through an appropriate mechanism

  Scenario: Connection pooling does not misattribute the next actor
    Given actor A and actor B use the same connection pool
    When their requests execute in separate transactions
    Then correlation is scoped and reset for each transaction
    And database session metadata alone is not trusted as end-user identity

  Scenario: Client-supplied tenant and actor values cannot grant access
    Given a caller submits a forged tenant and actor reference
    When the policy enforcement point evaluates a read request
    Then verified authentication and authorization determine the scope
    And the forged values cannot authorize another tenant's data

  Scenario: RLS does not claim an access denial from an empty result
    Given PostgreSQL RLS filters rows outside the reader's tenant
    When the reader executes a syntactically valid SELECT
    Then the test verifies that unauthorized rows are not returned
    And a successful empty SELECT is not mislabeled an explicit DB denial

  Scenario: A DBA bypass of application code remains observable
    Given a privileged DBA can query a sensitive table directly
    When the DBA accesses the database outside application endpoints
    Then native or independent privileged access auditing is checked
    And any unobservable activity is recorded as a coverage gap

  Scenario: A GRANT on a restricted table is recorded
    Given a privileged operator changes SELECT permissions
    When the database applies the GRANT
    Then the object, role, action, approval and outcome have evidence
    And the role change is subject to independent review

  Scenario: Sensitive SQL literals are excluded from general logs
    Given a synthetic query contains a distinctive fake token marker
    When a database statement and error logging path are exercised
    Then general log sinks contain safe metadata only
    And the marker is not copied into unauthorized audit destinations

  Scenario: A collector outage is not silent
    Given a required database audit source is producing critical events
    When the external collector becomes unavailable
    Then delivery backlog or loss is explicitly detected
    And critical operations follow the documented fail or buffer policy

  Scenario: An event is deduplicated after relay retry
    Given a committed safe audit outbox event has a stable event reference
    When its relay retries delivery after a network timeout
    Then the protected audit store accepts an idempotent result
    And the same event is not counted twice as distinct business changes

  Scenario: Audit retention cannot silently erase held evidence
    Given a scoped set of audit events is under an authorized hold
    When the scheduled retention worker evaluates expiry
    Then affected evidence is retained under restricted access
    And other eligible copies follow their approved lifecycle

  Scenario: Restoring an old audit backup does not restore stale permissions
    Given an audit backup contains old viewer grants and raw log versions
    When the backup is restored into an isolated environment
    Then current access and retention decisions are reconciled
    And old raw logs are not automatically republished to general search

  Scenario: Native SQL evidence is not confused with export delivery
    Given a database SELECT completes for a report worker
    But the report export fails before reaching its recipient
    When the audit timeline is reconciled
    Then SQL completion and export failure are recorded separately
    And the system does not claim successful data delivery

  Scenario: A read replica is included in coverage assessment
    Given reporting queries use a read-only replica
    And only the primary database has native auditing enabled
    When the audit coverage report is prepared
    Then the replica is listed as an unverified read entry point
    And read coverage is not reported as complete

  Scenario: Audit access itself is restricted and observed
    Given an investigator requests sensitive audit records
    When the investigator queries the audit store
    Then current incident scope and reviewer permissions are enforced
    And the audit search or export has its own safe evidence

  Scenario: Redaction does not create a new shadow customer database
    Given an audit trigger can inspect OLD and NEW rows in memory
    When a confidential field is updated
    Then the persisted event contains an allowed field-name summary
    And complete OLD and NEW JSON payloads are not retained
~~~

**Các scenarios là acceptance criteria mẫu, chưa phải test đã chạy.** Mỗi scenario cần map đến **nguồn native/app/collector, test fixture, expected evidence, negative side effects, policy version và limitations**. Không thể kiểm chứng một capability engine/vendor không hỗ trợ bằng cách tự tạo event giả rồi đánh PASS.

## 39. Tình huống xuyên suốt: audit truy cập dữ liệu đặt lịch đa tenant

### 39.1. Bối cảnh và dữ liệu nguồn

Một nền tảng hỗ trợ đặt lịch cho nhiều doanh nghiệp có các dịch vụ:

- **Booking API:** đọc, tạo, sửa và hủy lịch.
- **Customer Data Service:** thông tin liên hệ, masked views, retention.
- **Support Console:** nhân viên chăm sóc được gán case, có thể xem dữ liệu theo mục đích.
- **Reporting Worker:** tổng hợp lịch và số lượng hủy theo tenant/location.
- **PostgreSQL Primary:** các bảng booking_appointments, customer_contacts, support_notes, deletion_decisions.
- **Read Replica:** dùng cho dashboard/BI có độ trễ.
- **Redis/Search:** cache lịch, index hỗ trợ.
- **ETL/CDC:** đưa aggregate sang warehouse và đồng bộ data product.
- **KMS/Backup:** mã hóa, snapshot/PITR, restoration.
- **Audit Pipeline:** native DB audit, application outbox, cloud IAM/KMS logs, protected collector.

Các data fields:

~~~text
tenant_ref, booking_ref, customer_ref,
customer_email, customer_phone, address,
appointment_status, appointment_time,
location_code, support_note,
assigned_agent_ref, retention_ref,
deletion_version, updated_at
~~~

**Mục tiêu:** bảo vệ Confidential customer data, theo dõi **ai có quyền xem/sửa, truy vấn lớn, privileged changes, retention/deletion và backup**, đồng thời không biến audit log thành bản sao tất cả email/phone/notes.

### 39.2. Thiết kế audit ban đầu có vấn đề

Nhóm đề xuất:

~~~text
1. Đặt UPDATE trigger lên bảng appointments, log OLD/NEW nguyên JSON.
2. Không audit SELECT vì SELECT không thay đổi dữ liệu.
3. Mọi API dùng cùng database_admin role cho đơn giản.
4. Gắn actor_id vào một session variable trong connection pool.
5. Không reset actor_id sau mỗi request.
6. Enable full statement logs trên primary với bind parameters.
7. Read replica, Redis, warehouse không cần coverage vì primary đã audit.
8. Audit records nằm ngay trong source DB, DBA có thể DELETE.
9. Mọi engineer đọc được audit dashboard để debug.
10. Giữ audit mọi thời hạn vì mục đích an ninh.
11. Khi user deletion, ghi lại full OLD row để chứng minh đã xóa.
12. Xóa audit trigger nếu latency tăng mà không báo reviewer.
13. Xem thành công một SQL SELECT là đã gửi report cho đối tác.
14. Khi DR restore, khôi phục luôn audit view grants và data cũ.
15. Một screenshot trong ticket được coi bằng chứng kiểm toán đầy đủ.
~~~

### 39.3. Phân tích và chỉnh sửa theo risk

| Sai lầm | Hệ quả | Thiết kế đúng hướng |
| --- | --- | --- |
| **Trigger log OLD/NEW full** | Shadow database nhạy cảm, khó xóa, dễ rò. | Record_ref/changed-fields/policy/outcome; raw forensic tách riêng nếu cần. |
| **Không audit SELECT** | Không thấy bulk read/exfiltration. | Native read audit + app read decision + export evidence. |
| **DB admin role cho app** | Overprivilege, bypass RLS/audit tamper. | Scoped roles, column/views grants, privilege monitoring. |
| **Trust session actor_id** | Actor spoof và pool bleed. | Verified app actor + transaction correlation + independent source identity. |
| **Full SQL logs/binds** | PII/tokens trong SIEM. | Fingerprints, scoped native audit, marker tests. |
| **Chỉ primary** | Replica/ETL/cache/backup reads bỏ sót. | Coverage matrix cho mỗi entry point. |
| **Audit chung source DB** | DBA có thể xóa/disable. | Independent protected collector và tamper evidence. |
| **Everyone search audit** | Truy cập dữ liệu nhạy cảm qua logs. | JIT, case scope, audit-of-audit. |
| **Retention forever** | Over-retention và nhiều copies. | Schedule, hold và storage lifecycle. |
| **Ghi full row khi deletion** | Dữ liệu hết hạn lại sống trong audit. | Deletion manifest/target receipt không raw body. |
| **Disable trigger âm thầm** | Mất chứng cứ, không có coverage. | Audit change, review, benchmark và alert. |
| **SQL success = recipient delivery** | Báo sai export thành công. | Correlate export artifact + destination receipt. |
| **Restore stale grants/evidence** | Lộ audit và resurrect deleted data. | Current policy/ledger reconciliation trước serving. |
| **Screenshot-only evidence** | Có thể thiếu provenance/integrity. | Protected source artifact, chain of custody và refs. |

### 39.4. Thiết kế tối ưu theo từng đường

| Use case | Enforcement | Audit source | Event metadata |
| --- | --- | --- | --- |
| **Support đọc booking** | Current case assignment, verified tenant/field-level projection. | App access event + native SELECT on primary/replica. | actor/case, tenant, object/view, policy version, access outcome. |
| **Customer cập nhật lịch** | Object/tenant authorization, optimistic version. | App outbox + DB trigger/CDC. | booking_ref, changed fields, request, committed/retry states. |
| **Reporting aggregate** | Approved reporting view, row/date window. | Native query + ETL/export outcome. | principal, purpose, data product, count band, destination. |
| **Admin GRANT/DDL** | Change control, least privilege, JIT/SoD. | Native DDL/DCL + cloud audit + approval. | grantor/grantee/object, migration ref, outcome. |
| **Retention purge** | Current expiry/hold/deletion manifest. | Application intent/outcome + DML/backup lifecycle. | manifest_ref, per-target status, record class, reason. |
| **Disaster restore** | Isolated restore, current deletion policy, IAM revalidation. | Cloud/key/restore logs + independent audit ledger. | copy_ref, incident, key grant, watermark, test outcome. |

### 39.5. Sơ đồ correlation và independent evidence

~~~mermaid
sequenceDiagram
    actor U as Verified support actor
    participant API as Booking API / PDP
    participant DB as Primary or replica DB
    participant N as Native audit source
    participant A as Safe app audit/outbox
    participant C as Independent audit collector
    participant SIEM as Protected investigation
    U->>API: Read authorized booking by case
    API->>API: Verify tenant, assigned case, purpose
    API->>A: Safe read decision and correlation ref
    API->>DB: Query minimal authorized projection
    DB->>N: Native read activity if configured
    DB-->>API: Scoped record result
    API->>A: Safe service completion outcome
    A->>C: Idempotent metadata delivery
    N->>C: Protected DB audit transport
    C->>C: Validate source and schema, deduplicate
    C->>SIEM: Query fingerprint + actor/purpose correlation
    SIEM-->>U: No privileged audit details sent to end user
~~~

Nếu DB native source không thể ghi SELECT cho một engine/managed plan, collector **không được tự tạo native SELECT evidence giả**. Mark **read source UNSUPPORTED/UNKNOWN** và dùng **application/proxy compensating control** với nêu rõ giới hạn.

### 39.6. Diễn biến sự cố minh họa

1. **09:00:** reporting job bình thường đọc aggregate 20.000 rows trong approved view.
2. **09:05:** một role mới được GRANT SELECT trên bảng raw customer_contacts trực tiếp, không có change_ref phù hợp.
3. **09:07:** từ một read replica, cùng workload identity chạy nhiều SELECT trên bảng raw.
4. **09:08:** access dashboard chỉ ghi role reporting_service; không có business actor.
5. **09:09:** native audit trên replica chưa bật; từ query logs/gateway chỉ thấy một phần activity.
6. **09:11:** external export object được phát hiện trong một bucket khác với region policy.
7. **09:13:** security kiểm tra audit GRANT/control plane, khóa credential/role theo incident process.
8. **09:20:** đối soát exports, recipients, copy inventory và observed vs potential scope.

### Kết quả điều tra trung thực

**Có thể xác minh:** một GRANT trái change workflow; role có quyền đọc thêm; một export object đã được tạo và có destination cụ thể; audit coverage trên replica bị thiếu. **Không thể khẳng định nếu thiếu evidence:** chính xác mọi record đã đọc từ replica hoặc toàn bộ nội dung đã được tải về bên nhận. Báo **observed transfers, maximum potential exposure, confidence, missing logs, responsible owners và next steps**.

### 39.7. Hành động remediation

1. Khống chế **grant/credential/egress** và preserve independent evidence.
2. Rà soát **DB role privileges và table/column grants**, thu về reporting view tối thiểu.
3. Cấu hình/test **read replica native audit** theo engine/vendor capability; nếu không hỗ trợ, design alternative and mark gap.
4. Dùng **verified request/job identity** thay shared admin role cho application.
5. Kiểm tra **log redaction**, loại raw SQL literals/PII khỏi general sinks.
6. Thiết kế **outbox/collector ack, integrity evidence và audit-of-audit**.
7. Khảo sát **downloaded copies, object versions, external recipients và incident obligations** theo scope.
8. Đưa **schema/GRANT/role/config drift** vào change gates và monitoring.

### 39.8. Các phép đo nghiệm thu

Sau cải tiến, kiểm tra **SELECT/GRANT/DDL/UPDATE/DELETE trên cả primary và replica**, đánh giá correlation source, denied access, no-secret logs, collector lag, backup restore và event dedup. Một câu **“DB audit đã bật”** không đủ: phải chỉ ra **operation × entry-point coverage** và các gaps cụ thể.

## 40. Bài tập thực hành: audit một cơ sở dữ liệu giao dịch có nhiều bên nhận

### 40.1. Đề bài

Bạn phụ trách một hệ đặt hàng đa tenant dùng **Spring Boot, PostgreSQL primary/read replica, Redis cache, event broker, warehouse ETL, cloud backup/KMS và CRM SaaS connector**. Database có các cột:

~~~text
tenant_ref, order_ref, customer_ref,
customer_email, customer_phone, shipping_address,
order_status, payment_reference,
support_note, created_at, updated_at,
assigned_agent_ref, retention_ref, deletion_version
~~~

Có các roles:

~~~text
app_api_role, reporting_role, crm_sync_role,
db_migration_role, dba_break_glass_role,
audit_collector_role, audit_reviewer_role
~~~

Trạng thái hiện tại:

~~~text
- app_api_role có SELECT/UPDATE toàn bảng orders.
- Reporting truy read replica nhưng audit chỉ bật trên primary.
- Trigger ghi toàn bộ row OLD/NEW dưới dạng JSON.
- Quản trị dùng shared DBA credential trong giờ khẩn cấp.
- SQL logs ghi bind values và exception messages.
- Audit table nằm cùng DB, app owner có thể DELETE.
- Warehouse export sao toàn customer PII hằng đêm.
- ETL và CRM jobs thiếu purpose_ref/tenant verification.
- Audit dữ liệu giữ vô thời hạn, SIEM cho mọi engineer quyền search.
- Backup restore có thể mở lại data đã legitimate-deleted.
~~~

### 40.2. Nhiệm vụ người học

1. Lập **data inventory và classification** cho orders, contacts, support notes, payments, retention ledger và audit events.
2. Xác định **purpose-to-field matrix** cho order fulfillment, support, reporting, CRM sync và incident investigation.
3. Viết **threat model** gồm compromised app role, DBA direct access, data export, log PII, tamper và backup restore.
4. Lập **operation × entry-point coverage matrix** cho primary, replica, app, cache, ETL, CDC, cloud snapshot và DBA.
5. Phân biệt những event **READ_ATTEMPT, QUERY_SUCCEEDED, DML_COMMITTED, EXPORT_DELIVERED, DELETE_VERIFIED** và nguồn evidence.
6. Thiết kế **safe event JSON schema** có actor/workload/tenant/object/purpose/policy/correlation và không raw PII.
7. Viết **PostgreSQL audit table schema** giữ metadata, retention và object scope.
8. Viết **trigger UPDATE/DELETE** không serialize OLD/NEW values; giải thích rollback và privilege limitations.
9. Thiết kế **SELECT audit** cho primary/replica bằng native/alternative source; không mô tả trigger là read audit.
10. Viết **RLS + column-grant/view strategy** giảm cross-tenant và sensitive field access, kể cả bypass caveats.
11. Thiết kế **Spring Boot business audit** xác minh actor/purpose, dùng typed DTO không chứa raw payload.
12. Thêm **transactional outbox/idempotent relay** với event_ref và per-target outcome; giải thích handling attempts thất bại.
13. Đề xuất **SoD, JIT and privilege-change auditing** cho migration, DBA và audit custodians.
14. Thiết kế **independent collector/tamper evidence** với hash/signature/anchor, nêu threat model và limits.
15. Chọn **encryption/KMS roles, retention schedule, hold procedure và audit-of-audit**.
16. Thiết kế **safe error/logging** để fake token/email không xuất hiện ở general logs.
17. Xây **bulk export evidence chain** từ app decision đến DB query, object creation và recipient delivery.
18. Thiết kế **backup/DR restore guard** cho current deletion ledger, role revocations và audit sequence.
19. Viết **SQL queries** phát hiện bulk mutation, records thiếu correlation và events đã quá review.
20. Lập **ít nhất 20 test cases**, gồm negative tenant, replica SELECT, superuser/bypass, rollback, GRANT, SQL literal, collector outage, key failure và restore.
21. Xây **dashboard KPI** cho audited entrypoints, critical objects, actor correlation, collector drops, secret scan và retention coverage.
22. Thiết kế **incident runbook** cho báo động reporting role đọc raw PII qua replica.
23. Đề xuất **migration plan từ current controls sang target controls** mà không dừng dịch vụ ngoài kế hoạch.
24. Phân biệt **khả năng có quyền truy cập, câu lệnh thực thi, record được trả về, artifact export và bên nhận đã tải**.

### 40.3. Gợi ý đáp án theo từng lớp

| Lớp | Thiết kế đúng hướng | Không nên làm |
| --- | --- | --- |
| **Source DB** | Least-privilege roles, RLS/column projections, native audit cho reads. | Shared DB admin + SELECT *. |
| **Application** | Verified actor/purpose/tenant, safe event DTO, authorization trước truy xuất. | Trust actor_id do client đưa. |
| **DML evidence** | Changed field names + record_ref và transaction result. | Full OLD/NEW JSON PII. |
| **Read evidence** | Native/gateway/app logs với coverage rõ. | Dùng DML trigger để suy SELECT. |
| **Export** | Destination registry, artifact_ref, count bands và receipts. | SQL SELECT success = delivery success. |
| **Audit storage** | Separate protected sink, SoD, encryption, retention. | DBA tự sửa/xóa mọi logs. |
| **Retention** | Event class schedule, scoped hold, copies/backup. | Giữ vĩnh viễn “vì security”. |
| **Delete/restore** | Per-target deletion evidence, current ledger và IAM reconciliation. | Restore raw rows/old grants không review. |
| **Alert** | Risk-based anomalous access và independent config-change alert. | Alert cho mọi SELECT rồi bỏ qua hết. |
| **Test** | Synthetic markers, positive/negative paths, measured overhead. | Copy real customer DB sang CI. |

### 40.4. Tiêu chí đánh giá

Một bài làm tốt có **architecture diagram, policy YAML, safe JSON event, SQL/Java sample, source-to-event coverage, test matrix và retention/deletion runbook**. Quan trọng hơn độ dài, nó phải chứng minh **thông tin nào được ghi, thông tin nào không được ghi, nguồn nào quan sát SELECT, khi rollback phải ghi nhận ra sao, ai có thể thay audit và những khoảng trống nào chưa có evidence**.

### 40.5. Tình huống mở rộng

Hãy giả sử primary DB bị mất và read replica có dữ liệu chậm 15 phút; audit collector vẫn đang chạy nhưng source outbox events chưa được flush hết. Khi DR restore, cần xác định **committed business watermark, outbox replay/dedup, audit sequence gaps, deletion decisions hiện hành, role revocations và encryption key availability**. Báo **UNKNOWN/PARTIAL** đối với event không thể chứng minh, thay vì tự điền timeline hoàn chỉnh.

## 41. Anti-pattern phổ biến khi xây dựng Database audit

| Anti-pattern | Hậu quả | Cải thiện |
| --- | --- | --- |
| **Có bảng updated_at nên đã có audit.** | Không biết actor, purpose, read, quyền hay lịch sử. | Event schema, source coverage và provenance. |
| **Dùng application logs làm audit toàn DB.** | DBA/direct ETL/replica bypass ứng dụng. | Native/control-plane audit bổ sung. |
| **DML trigger được coi là SELECT audit.** | Không thấy các lượt đọc, denial, DDL. | Nguồn audit đúng operation class. |
| **Bật log_statement=all cho mọi nơi.** | Ghi literals, PII/tokens và overload. | Risk-based audit, fingerprints, safe config/test. |
| **Ghi tất cả OLD/NEW row JSON.** | Shadow PII store, không giảm dữ liệu. | Changed field names, opaque refs, metadata allowlist. |
| **Log raw bind parameters và query exceptions.** | Credentials/customer data lọt SIEM. | Driver/logger controls và synthetic marker checks. |
| **Audit không có classification riêng.** | Ai cũng xem event metadata liên kết cá nhân. | Restricted audit data tier, access/retention. |
| **Log dùng shared admin service account.** | Attribution yếu, quá quyền, bypass RLS. | Workload roles, verified correlation và SoD. |
| **Trust app.actor_ref do client khai.** | Attacker gắn audit cho người khác. | Server-trusted identity, correlation cùng auth decision. |
| **SET session actor_id không reset pool.** | Actor bleed giữa requests. | Transaction-local context + cleanup, không coi GUC là security identity. |
| **current_user trong SECURITY DEFINER = end actor.** | Thực ra là definer trong phạm vi hàm. | Hiểu session_user/current_user và trusted app audit. |
| **RLS policy tự là audit.** | Không có history lượt đọc/attempt. | Separate enforcement vs evidence sources. |
| **RLS chặn mọi superuser.** | BYPASSRLS và control plane vượt kiểm soát. | Threat model privileged access, independent audit. |
| **RLS empty result = explicit deny.** | Phân tích event sai trạng thái. | Test actual row visibility và authorization logs. |
| **Chỉ bật audit trên primary.** | Read replica/warehouse/cache bỏ sót. | Entry-point coverage matrix. |
| **CDC ghi được mọi truy cập.** | Không thấy SELECT, failed attempts. | Combine native/app/cloud audit. |
| **SELECT success = dữ liệu đã giao đối tác.** | Thiếu export/delivery evidence. | App/export/outbound receipts và correlation. |
| **Role có SELECT được coi đã đọc mọi rows.** | Potential access nhầm actual activity. | Effective privilege vs observed action tách riêng. |
| **Một event được dedup chỉ theo timestamp.** | Trùng/mất events trong retry/clock skew. | Stable event ID, source scope, idempotent collector. |
| **Không xét rollback.** | Trigger audit bị rollback nhưng báo commit. | Outbox/CDC for committed; native stream cho attempts. |
| **Audit writer gửi HTTP trước DB commit.** | Event có thể nói data changed dù transaction fail. | Transactional outbox hoặc semantic state rõ. |
| **Audit sink outage thì bỏ event âm thầm.** | Timeline thiếu, KPI báo pass giả. | Durable buffers, lag/drop detection và failure policy. |
| **Gửi raw request/response vào audit queue.** | Tạo một bản copy nhạy cảm mới. | Strict schema allowlist, opaque refs. |
| **Trigger owner là app role rộng.** | Có thể sửa/tắt audit hoặc bypass. | Separate ownership, restricted DDL và external audit. |
| **Chỉ REVOKE FROM PUBLIC là tamper-proof.** | Owner/superuser vẫn có quyền. | Independent protected sink, SoD, integrity anchor. |
| **Hash chain tự chứng minh không mất event.** | Không phát hiện nguồn never emitted/anchor bị sửa. | Protected anchors, sequence/gap checks, source coverage. |
| **Dùng SHA-256 raw phone làm bằng chứng anonymous.** | Dictionary/linkability từ hash. | Opaque scoped refs, tránh raw/low-entropy hashes. |
| **Cho mọi engineer xem audit trong SIEM.** | Insider exposure và secondary tracking. | Case-scoped JIT, row/field masking, audit-of-audit. |
| **Forensic ticket chứa toàn SQL và PII.** | Chat/ticket thành bản copy nhạy cảm. | Safe evidence refs, restricted forensic store. |
| **Audit retention vô thời hạn.** | Tăng privacy/cost và số copies. | Schedule, holds, expiry, review. |
| **Giữ toàn bộ query text để có thể “debug”.** | Thu dữ liệu không cần cho audit purpose. | Scoped temporary capture khi có case/approval. |
| **Gắn legal hold lên toàn bộ DB vô hạn.** | Over-retention và quyền truy rộng. | Scope/owner/review/release, archive restrictions. |
| **Xóa customer rồi lưu nguyên OLD row trong audit.** | Dữ liệu đã xóa xuất hiện lại trong logs. | Per-target deletion metadata và safe refs. |
| **Audit record tồn tại nghĩa là business record còn.** | Lẫn evidence với dữ liệu phục vụ. | Separate read paths/purpose, no raw restoration. |
| **Xóa audit để giải quyết mọi privacy request.** | Có thể phá evidence còn nghĩa vụ giữ. | Case-based review, lawful scope/retention và minimization. |
| **Cloud control-plane log = mọi SQL SELECT được audit.** | Nhầm coverage của API hạ tầng và data plane. | Verify engine/service categories và gaps. |
| **Managed vendor tự chịu hoàn toàn audit.** | Không có accountability về account configs. | Contract + runtime evidence + local controls. |
| **Audit mới bật thì backup cũ không còn raw logs.** | Cũ vẫn tồn tại trong snapshots/cold storage. | Copy inventory, restricted restore và expiry. |
| **KMS key của audit không có recovery plan.** | Bằng chứng mã hóa không mở được khi DR. | Approved key recovery test, control-plane audit. |
| **Không audit người xem audit.** | Investigator có thể trích data không để lại dấu. | Audit-of-audit với recursion guard. |
| **Gặp tải cao là sample mọi event.** | Mất GRANT/DELETE critical evidence. | Critical priority, capacity, governed sampling. |
| **Tắt trigger để sửa p99 mà không change control.** | Thất thoát bằng chứng trong window. | Benchmark, rollback plan, independent change alert. |
| **Dashboard coverage=100% vì config đã bật.** | Chưa test event nhận, replica và bypass. | Configured vs tested vs observed coverage. |
| **UNKNOWN bị tính PASS.** | Che lỗ hổng, sai kết luận incident. | Coverage gap owner, evidence status và due date. |
| **SQL login user được coi là end-user identity.** | Shared pool che actor. | Correlate authenticated app/workload, rõ limitations. |
| **Đồng hồ giống nhau được giả định tuyệt đối.** | Event ordering/timeline sai. | Source time, receive time, tx/LSN, causal refs. |
| **Chỉ test happy path.** | Không phát hiện bypass, rollback, denial, collector outage. | Negative/security/resilience tests và no side effects. |
| **Dùng production PII để thử log masking.** | Test tự tạo rủi ro mới. | Synthetic secret/PII marker fixtures. |

## 42. Checklist Database audit triển khai và vận hành

### A. Mục tiêu, phạm vi và phân loại

1. **Đã định nghĩa mục đích audit cụ thể chưa?** Incident, integrity, security control, retention, change trace?
2. **Có owner của data, DB platform, security, privacy và audit evidence không?**
3. **Bảng, view, schema, read replica, warehouse và caches đã được kiểm kê chưa?**
4. **Có classification theo field/asset, kể cả JSON/free-text và unknown data không?**
5. **Có phân biệt record business với audit metadata như một asset riêng không?**
6. **Có threat model cho DBA/superuser, compromised app role, ransomware và insider không?**
7. **Operation classes READ/DML/DDL/GRANT/auth/backup/export/restore có scope rõ không?**
8. **Critical tables và high-impact aggregate impact đã được đánh giá không?**

### B. Evidence và attribution

9. **Mỗi operation × entry point có nguồn audit thật không?**
10. **Có phân biệt configured, tested, observed, declared, partial và unknown không?**
11. **SELECT có nguồn read audit khác DML trigger không?**
12. **CDC/WAL có được hiểu là committed changes, không phải mọi read/attempt không?**
13. **Có ghi DB principal và workload identity, không suy user từ shared role không?**
14. **Actor/tenant/purpose được lấy từ trusted context thay vì client-supplied ID không?**
15. **Connection pool có transaction context/reset và negative tests không?**
16. **GUC/session metadata không được dùng làm authorization principal đúng không?**
17. **Có correlation_ref, operation_ref, source/collector timestamps và transaction semantics không?**
18. **Có phân biệt attempted/denied/succeeded/committed/delivered/verified không?**
19. **Bulk export có artifact/recipient outcome riêng với SQL SELECT không?**
20. **Role GRANT/REVOKE, audit config, RLS/trigger disable có independent evidence không?**

### C. Tối thiểu hóa dữ liệu trong audit

21. **Event schema có allowlist field rõ, không lưu toàn row OLD/NEW không?**
22. **Có cấm raw password/token/private key, query bind literals, full customer payload không?**
23. **Có test exception/ORM/SQL driver/error text không leak fake markers không?**
24. **Record_ref, actor_ref, tenant_ref được coi metadata có thể nhạy cảm không?**
25. **Field-level trace có dùng changed field names/category thay giá trị khi đủ không?**
26. **Query fingerprint được ưu tiên hơn raw SQL ở general audit không?**
27. **Forensic raw capture nếu có được approval, scope, TTL và restricted storage không?**
28. **Audit alerts/tickets/dashboards có dùng safe refs thay PII không?**
29. **Không dùng audit warehouse như customer profile backup hoặc AI training corpus mặc định chứ?**

### D. Security, integrity và access

30. **Audit writer, reader, retention admin, key custodian và DBA có SoD không?**
31. **Có control-plane và privileged admin paths được audit độc lập không?**
32. **Có encryption in transit/at rest và scoped key/KMS recovery plan không?**
33. **Protected independent sink có thật sự tách failure/credential domain theo threat model không?**
34. **Append-only/immutable storage có window, expiry và destructive action review không?**
35. **Hash/signature/anchor được kiểm tra, key và canonicalization có bảo vệ không?**
36. **Có monitoring gaps, drop/lag, collector heartbeat và audit config drift không?**
37. **Người truy xuất audit có JIT/case scope, row/field protections và audit-of-audit không?**
38. **RLS có được test với owner/superuser/BYPASSRLS và security definer pathways không?**
39. **Không có admin shared credential không kiểm soát hoặc root wildcard trên mọi asset chứ?**

### E. Vòng đời và resilience

40. **Audit classes có retention schedule/owner/justification thay vì forever không?**
41. **Hot indexes, queues, staging, DLQ, cold archive và backups có copy registry không?**
42. **Legal/incident hold có đúng scope, authority, review/release process không?**
43. **Retention worker kiểm tra hold và protected copy lifecycle trước destructive purge không?**
44. **Xóa business record không tạo raw historical PII trong audit chứ?**
45. **DSAR và privacy request có review audit obligations theo scope, không bulk dump log không?**
46. **DR restore audit có current policy/role/deletion ledger reconciliation và gap checks không?**
47. **Raw logs trong backup generations cũ có review/expiry/restricted restore không?**
48. **Đã thử outage của audit collector/KMS/storage và failure policy cho high-risk operations chưa?**
49. **Đã benchmark p50/p95/p99, throughput, I/O và event drop trong workloads giả chưa?**
50. **Sampling nếu có không làm mất critical GRANT/DELETE/RESTORE events chứ?**

### F. Verification và governance

51. **Có test SELECT primary/replica, DML commit/rollback, DDL, GRANT và DBA direct access không?**
52. **Có test cross-tenant, no unauthorized data read và RLS empty-result semantics không?**
53. **Có test native/app/outbox correlation, retries và dedup đúng source scope không?**
54. **Có kiểm tra query/exception logs không chứa synthetic phone/token không?**
55. **Có đối soát evidence của export artifact/recipient với SQL, không claim sai delivery không?**
56. **Có test trigger/extension disable và audit-of-audit tamper evidence không?**
57. **Có review triggers cho schema/classification/new replica/role/vendor/backup thay đổi không?**
58. **Dashboard phân biệt configured, tested và observed coverage chưa?**
59. **UNKNOWN/PARTIAL có owner, due date, evidence gaps và mitigation cụ thể không?**
60. **Báo cáo audit có nêu giới hạn của engine, sản phẩm cloud và nguồn quan sát không?**

## 43. Tổng kết

**Database audit** là hệ thống bằng chứng về **quyền và hành động trên cơ sở dữ liệu**, từ **đọc dữ liệu, thay đổi bản ghi và bảng, quyền, cấu hình, xuất dữ liệu tới backup/restore**. Để hỗ trợ **phân loại và tối thiểu hóa dữ liệu**, audit cần đủ chi tiết cho accountability và incident response nhưng không được biến thành một **bản sao mới của toàn bộ dữ liệu cá nhân**.

Một chương trình audit hữu ích kết hợp **native database audit, trigger/CDC, application business audit, cloud control-plane evidence và protected collector** theo đúng loại sự kiện. **DML trigger không thể quan sát SELECT**, **RLS không phải audit**, **database principal không chắc là người dùng cuối**, **outbox/CDC không ghi mọi failed attempt**, và **SQL success không chứng minh dữ liệu đã được gửi đến bên nhận**. Những giới hạn này phải hiện rõ trong policy và coverage matrix.

Các event cần **trusted actor/workload/tenant correlation, purpose và policy refs khi được xác minh, opaque object refs, action, outcome, transaction, time và evidence source**. Giảm thiểu **OLD/NEW values, SQL literals, bind params, secrets và raw forensic payload**, phân quyền chặt cho người đọc audit, bảo vệ event bằng **storage/keys/SoD/tamper-evidence**, và thiết kế **retention, legal hold, copy lifecycle, deletion và DR restore guard** cho chính audit trail.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, tiêu chí thành công không phải là **“bật nhiều log nhất”** mà là có thể **giải thích và kiểm chứng đúng ai làm gì với loại dữ liệu nào, trong phạm vi nào, bằng nguồn evidence nào, đồng thời giữ audit an toàn và đúng thời hạn**. Khi read replica, DBA action, vendor backup hoặc một phần event pipeline chưa thể kiểm chứng, hãy ghi **PARTIAL/UNKNOWN với owner và kế hoạch xử lý**, thay vì tuyên bố mọi truy cập đã được ghi nhận đầy đủ không có bằng chứng.
