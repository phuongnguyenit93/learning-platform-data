# Read replica exposure: Ngăn lộ dữ liệu qua bản sao cơ sở dữ liệu phục vụ đọc

Một nền tảng đặt lịch sử dụng PostgreSQL làm cơ sở dữ liệu giao dịch. Để giảm tải truy vấn báo cáo, đội vận hành tạo **read replica** và trỏ dashboard, dịch vụ tìm kiếm cùng một số API đọc sang replica. Những truy vấn trở nên nhanh hơn, nhưng đội bảo mật phát hiện một tài khoản BI có thể đọc cả bảng khách hàng, email và ghi chú hỗ trợ; replica nằm trong một mạng có nhiều người dùng hơn primary. Khi khách hàng yêu cầu cập nhật hoặc xóa dữ liệu, replica có độ trễ nên vẫn có thể trả nội dung cũ trong một khoảng thời gian. Một bản snapshot từ replica còn được dùng để khởi tạo môi trường kiểm thử.

Vấn đề không nằm ở việc replication là công nghệ xấu. Vấn đề là **mỗi bản sao tạo thêm một nơi dữ liệu có thể bị đọc, chụp snapshot, chuyển đi hoặc được khôi phục**, trong khi quyền, phân loại, mục đích, độ mới và vòng đời tại nơi ấy không được kiểm soát tương đương nguồn.

**Read replica exposure (rủi ro phơi lộ dữ liệu tại bản sao chỉ đọc)** là tập hợp các nguy cơ **truy cập, suy luận, sao chép, chia sẻ hoặc phục vụ dữ liệu không đúng quyền/mục đích** qua một cơ sở dữ liệu hay endpoint phục vụ truy vấn đọc được đồng bộ từ nguồn. Rủi ro có thể xuất hiện do quyền SELECT quá rộng, phân cách tenant sai, connection routing nhầm, reporting/ETL đọc raw PII, snapshot và WAL, replication lag, failover hoặc vùng cloud/đối tác nằm ngoài phạm vi đã đánh giá.

Bài thuộc chương **Database** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**: thiết kế kiểm kê, phân loại, tối thiểu hóa dữ liệu; xác định mục đích và phạm vi chia sẻ; áp dụng masking, retention, xóa, bảo vệ logs, bản sao và dữ liệu thử nghiệm trong toàn bộ vòng đời. Chủ đề trực tiếp là **Read replica exposure**, không chỉ tối ưu truy vấn hoặc high availability.

Sau bài học, người học có thể:

- Phân biệt **primary, physical read replica, logical subscriber, analytical copy, cache, backup và snapshot**.
- Giải thích vì sao **read-only không đồng nghĩa least privilege, masked data hoặc an toàn trước rò rỉ**.
- Vẽ trust boundaries và data lineage của replica, replication connections, read endpoints, query clients, backup, analytics và cloud regions.
- Xây inventory gồm **data classification, purpose, tenant/record/field scope, owner, roles, region, retention và deletion/correction propagation**.
- Thiết kế **database grants, row-level security (RLS), projection/view, per-workload identity, network boundaries, TLS và audit**, không đặt toàn bộ niềm tin vào application code.
- Phân biệt **read freshness, read-your-writes, bounded staleness, snapshot consistency, eventual consistency** và quyết định khi nào phải đọc primary.
- Đánh giá **replica lag đối với sửa/xóa PII, quyền bị thu hồi, legal hold, tombstones, replication backlog và restore**.
- Hiểu giới hạn của PostgreSQL physical replication: replica có thể mang **toàn bộ dữ liệu**, không tự biến thành bản đã giảm nhạy cảm.
- Viết SQL PostgreSQL, policy YAML, metadata JSON, Java/Spring Boot và pseudocode để bảo vệ luồng đọc.
- Thiết kế kiểm thử âm tính, runbook sự cố, KPI và checklist nghiệm thu mà không lưu raw PII vào evidence.

> **Phạm vi và giới hạn:** Ví dụ chủ yếu dùng PostgreSQL và Spring Boot để minh họa. Những hệ quản trị khác có replication, permission, RLS, snapshot và consistency semantics khác; cần kiểm tra tài liệu và cấu hình phiên bản đang triển khai. Không có một thời gian replication lag, retention hoặc yêu cầu vùng dữ liệu “đúng cho mọi mục đích”. Các policy, SQL và mã mẫu chỉ mang tính đào tạo; cần review chuyên môn, vận hành và thẩm quyền dữ liệu trước khi sử dụng production.

## 1. Read replica là gì?

Read replica là một cơ sở dữ liệu hoặc endpoint được duy trì từ dữ liệu của hệ nguồn để **phục vụ truy vấn đọc, tăng khả năng mở rộng, giảm tải primary hoặc hỗ trợ một số nhu cầu HA/DR**. Tùy nền tảng, replication có thể vật lý hoặc logic; không phải mọi hệ đều có cùng chế độ chỉ đọc hay cùng giới hạn dữ liệu.

### 1.1. Vì sao dùng read replica?

- Chuyển reporting queries nặng khỏi primary.
- Phục vụ nhiều truy vấn đọc với độ trễ chấp nhận được.
- Phân bố workload theo khu vực trong những kiến trúc được phép.
- Bảo vệ availability của primary trước một số truy vấn phân tích.
- Là một thành phần trong khả năng chuyển đổi vai trò/failover.
- Tạo nguồn dữ liệu đọc cho search/ETL theo thiết kế.

**Lợi ích hiệu năng không tự hợp thức hóa việc nhân bản mọi trường dữ liệu nhạy cảm tới mọi nơi.**

### 1.2. Read-only giải quyết điều gì và không giải quyết điều gì?

| Thuộc tính | Có thể giúp | Không giải quyết |
|---|---|---|
| Không cho ứng dụng ghi trực tiếp | Giảm lỗi ghi dữ liệu trên standby | Người có SELECT vẫn đọc/sao chép PII |
| Replica endpoint riêng | Phân tải query | Không tự bảo đảm tenant isolation |
| Replication tự động | Dữ liệu cập nhật từ source | Có lag và trạng thái chưa được replay |
| Database authentication | Nhận diện user/role | Không bảo đảm mỗi role chỉ thấy đúng field |
| Network isolation | Hạn reachability | Không thay field/row authorization |
| TLS | Bảo vệ kênh truyền | Không thay quyền truy vấn |
| Encryption at rest | Giảm rủi ro với storage media | Không ngăn authorized-but-overbroad SELECT |
| Backup/restore | Phục hồi khi có sự cố | Tạo bản sao và rủi ro reappearance |

Một truy vấn SELECT có thể xuất **hàng triệu bản ghi**, không cần INSERT/UPDATE/DELETE để gây lộ dữ liệu.

## 2. Phân biệt physical replica, logical replica và analytical copy

| Kiểu | Cơ chế khái quát | Điều cần lưu ý về minimization |
|---|---|---|
| **Physical streaming replica** | Sao chép thay đổi vật lý/WAL của database cluster | Thường mang toàn bộ nội dung cluster tương ứng; không tự lọc cột/PII theo ứng dụng |
| **Logical replication subscriber** | Đồng bộ thay đổi theo publication/subscription | Một số phiên bản/hệ hỗ trợ lọc bảng, cột, dòng; phải kiểm chứng semantics và schema |
| **Managed cloud read replica** | Nhà cung cấp vận hành hạ tầng replication và endpoint | Kiểm tra quyền, region, snapshots, failover, log, networking và service-specific semantics |
| **Analytics replica/copy** | ETL/CDC chuyển dữ liệu sang reporting DB/warehouse | Dữ liệu có thể được chiếu/lọc, nhưng cũng có thêm copies, DLQ, staging và quyền khác |
| **Materialized view** | Lưu kết quả query đã tính | Có thể chứa aggregate hoặc raw fields; không tự anonymous |
| **Database cache** | Giữ subset/query results để giảm tải | TTL, invalidation, persistence/replicas |
| **Backup/snapshot** | Khôi phục trạng thái theo thời điểm | Retention, encryption, restore và quyền vận hành riêng |
| **Failover standby** | Duy trì bản có thể được promote thành primary | Quyền, routing, ACL và data lifecycle phải xét cả lúc promote |

### 2.1. Cần phân biệt tên marketing và thực tế lưu trữ

Một sản phẩm gọi endpoint là **reader**, **follower** hoặc **analytics node** không đủ để kết luận nó chỉ mang dữ liệu ít nhạy cảm hơn. Hãy kiểm tra **topology, sync mechanism, source scope, role privileges và actual data paths**.

### 2.2. Physical replica không phải nơi phù hợp để “chỉ sao chép ba cột”

Trong PostgreSQL physical replication thông thường, standby được tạo từ bản vật lý của cluster, theo WAL. Không thể dùng riêng quyền SELECT để làm dữ liệu vật lý của các cột nhạy cảm biến mất khỏi replica. **Hạn chế quyền đọc** là cần thiết, nhưng nếu yêu cầu **không chuyển PII sang vùng đích**, cần cân nhắc **logical projection hoặc curated data product** và đánh giá pipeline đó.

### 2.3. Logical replication không tự đầy đủ

Ngay cả khi publication chỉ chuyển một số bảng/cột theo khả năng phiên bản, vẫn cần xét:

- Initial snapshot và backfill.
- Replica identity, UPDATE/DELETE semantics, row filters.
- Schema changes và trường mới.
- Replication lag và error handling.
- Change stream/WAL/queue retention.
- Downstream backups, indexes, temp staging.
- Source authorization/recipient/retention riêng.
- Dữ liệu không mong muốn trong metadata hoặc transformation.

Đừng coi cấu hình publication một lần là bảo đảm không có dữ liệu nhạy cảm từ nay về sau.

## 3. Sơ đồ kiến trúc và những đường tạo bản sao

~~~mermaid
flowchart TD
    A["Applications: authorized reads/writes"] --> P["Primary database"]
    P --> W["WAL/replication channel"]
    W --> R["Read replica / reader endpoint"]
    R --> API["Read APIs"]
    R --> BI["BI/reporting"]
    R --> ETL["Analytics extraction"]
    R --> ADM["DB admin/support tools"]
    R --> SNAP["Snapshots/backups"]
    ETL --> DW["Warehouse/materialized datasets"]
    ETL --> DLQ["Retry/DLQ/log staging"]
    BI --> EXPORT["CSV/PDF/Excel exports"]
    API --> CACHE["Cache/search"]
    SNAP --> RESTORE["Restore/test/DR"]
    EXPORT --> USERS["Devices/vendor recipients"]
    M["Classification/purpose/ACL policy"] --> P
    M --> R
    M --> API
    M --> BI
    M --> ETL
    N["Correction/delete/retention decisions"] --> P
    N --> L["Freshness/replica/derived cleanup controls"]
    L --> R
    L --> DW
    L --> CACHE
    L --> RESTORE
~~~

### 3.1. Những bề mặt ngoài table dữ liệu

- Replication user/slot và WAL/changelog.
- Database read endpoint và proxy.
- DB roles, grant chains, privileges do role inheritance.
- Application connection pools.
- Interactive SQL notebooks, BI tools, dashboards.
- ETL scripts và job service accounts.
- Debug statement logs và query plan traces.
- Query result cache, export file, stored reports.
- DB backups và snapshots của replica.
- Test/staging environments khởi tạo từ replica.
- SaaS managed service administrative/support access.
- Cross-region replication và data egress.
- Restore và promotion/failover procedures.

### 3.2. Data map phải nối người đọc với bản sao

Cùng một replica có thể được API đọc có tenant scope chuẩn, nhưng cũng được BI tool kết nối bằng tài khoản dùng chung có SELECT trên cả bảng. **Phơi lộ thường nằm ở đường truy cập yếu nhất**, không phải đường API được demo đẹp nhất.

## 4. Replication tạo thêm trust boundary

Mỗi bên chuyển tiếp dữ liệu làm thay đổi mặt phẳng trách nhiệm.

1. **Primary → replication channel:** ai được stream, loại dữ liệu nào, qua mạng/vùng nào?
2. **Replication channel → replica storage:** quyền hệ quản trị, mã hóa, snapshot, admin?
3. **Replica → query consumer:** ai được SELECT, xem field/record/tenant nào?
4. **Query consumer → derived store:** dữ liệu nào vào BI/CSV/cache/log?
5. **Replica → recovery/backup:** có hồi sinh bản cũ và mở quyền quá mức không?

### 4.1. Reader endpoint không có quyền nghiệp vụ tự thân

Một endpoint có DNS tên **readonly.db.internal** chỉ nói mục đích routing. Nó không chứa bảo đảm rằng actor chỉ đọc dữ liệu được phép. Business authorization phải đến từ **identity, claims, data owner policy và database enforcement** thích hợp.

### 4.2. “Database ở trong VPN” không đủ

Nếu bất kỳ nhân viên có VPN đều truy vấn được raw customer tables, perimeter vẫn quá rộng. Nên kết hợp per-workload authentication, least privilege, managed secrets, network segmentation, database permissions và monitoring.

### 4.3. Read replica trong SaaS/cloud cũng là một data processor surface

Cloud provider quản nền tảng, nhưng doanh nghiệp vẫn cần hiểu **roles, support access, region, snapshots, retention, logs và cấu hình** theo mô hình trách nhiệm chung phù hợp. Không giả định provider đã tối thiểu hóa nội dung theo mục đích riêng của doanh nghiệp.

## 5. Replica inventory và ownership

Một inventory nên có:

| Metadata | Ví dụ minh họa | Vì sao cần |
|---|---|---|
| replica_ref | db/booking/reader-asia-1 | Định danh bản sao |
| primary/source_ref | db/booking/primary | Lineage |
| replication_mode | PHYSICAL_STREAMING | Hiểu scope dữ liệu |
| source_schema/version | booking-v8 | Kiểm tra schema drift |
| data_classification | CONTACT_PERSONAL + CONFIDENTIAL | Đánh giá bảo vệ |
| approved_purpose | BOOKING_READ_SCALE | Quyền xử lý |
| owner và technical custodian | booking-data / db-platform | Trách nhiệm |
| read_consumers | booking-api, approved-reporting | Ai dùng |
| database roles | api_reader, reporting_reader | Least privilege |
| tenant/row scope | verified tenant and case scope | Cách ly |
| field/data exposure | raw vs projection/aggregate | Minimization |
| region/zone/network | approved private zone | Residency và reachability |
| encryption/key policy | DB_ENCRYPTION_V2 | Storage/transport controls |
| backup/snapshot policy | REPLICA_SNAPSHOT_POLICY_V2 | Copy lifecycle |
| RPO/lag expectation | approved per use case | Freshness |
| correction/deletion guard | POLICY_WATERMARK_V2 | Không đọc dữ liệu cũ trái quyền |
| promote/failover policy | READER_PROMOTION_V2 | Role change |
| audit/log retention | DB_AUDIT_MINIMIZATION_V2 | Evidence |
| status/reviewed_at | ACTIVE / reviewed | Governance |

### 5.1. Asset scope không chỉ là tên database

Một replica có thể copy nhiều schema/tables ngoài use case. Một inventory ghi “có bảng appointments” nhưng bỏ qua **users, support_notes, attachment metadata, credentials, audit logs** sẽ đánh giá thấp risk.

### 5.2. Unknown replica không mặc định có quyền

Nếu tìm thấy read endpoint trong cloud account hoặc một VM chưa có owner, hãy restrict access và review source/classification, không thêm nó vào BI bằng service account có quyền rộng để thử truy vấn.

### 5.3. Owner của replica và owner của dữ liệu có thể khác nhau

Platform team phụ trách availability/lag, còn business data owner xác định purpose/fields/retention, security quản identity/network, privacy/records authority xác định những nghĩa vụ cụ thể. Không dùng việc DBA có quyền admin làm lý do DBA tự phê duyệt mọi export.

## 6. Phân loại và scope: replica kế thừa rủi ro nguồn

Read replica sao chép dữ liệu nguồn, nên cần đánh giá classification theo **nội dung thực**, không theo việc endpoint chỉ-đọc.

| Nguồn | Dữ liệu tại replica/copy | Đánh giá |
|---|---|---|
| Customer table có email/phone | Physical replica chứa cùng content | Vẫn personal/linkable |
| Ticket notes | Same text trên standby | Vẫn có PII ẩn |
| Secret token trong DB | WAL/physical replica | Vẫn secret, nên không tồn nếu tránh được |
| Pseudonymized customer ID | Read model và joins | Có thể tái liên kết |
| Daily aggregate counts | Curated analytical subscriber | Đánh giá group-size/linkability |
| Encrypted columns | Ciphertext tại storage | Keys và plaintext reads vẫn cần kiểm soát |
| RLS-filtered view | Query output đã lọc | Base storage vẫn có raw source |
| Old snapshot | Record tại thời điểm cũ | Có thể chứa data đã sửa/xóa |

### 6.1. Không hạ nhãn khi replication

Không được đặt **replica=INTERNAL** bất chấp source có CONFIDENTIAL hoặc SECRET. Một bản copy có thể còn nhạy cảm hơn nếu tổng hợp nhiều sources và dễ truy vấn hàng loạt.

### 6.2. Chức năng reporting không mặc định cần raw PII

Nếu dashboard chỉ cần tỷ lệ hủy theo ngày, việc replica chứa toàn bộ khách hàng **không đồng nghĩa dashboard nên được grant SELECT bảng customers**. Hãy để reporting query/projected view trả đúng dữ liệu tối thiểu; tốt hơn nữa, cân nhắc một curated reporting store khi raw source replication không phù hợp risk/region.

### 6.3. Free text và semi-structured fields

JSONB, logs, notes hoặc attachments có thể chứa email/secret dù tên cột không biểu hiện. Field allowlist phải xét **nested paths và content**, không chỉ đánh giá kiểu dữ liệu TEXT là ít rủi ro.

## 7. Least privilege trên read replica

Một role chỉ được SELECT vẫn có thể dump dữ liệu. Quyền nên thiết kế theo **consumer/purpose** thay vì chia sẻ một credentials read_all.

### 7.1. Ma trận role gợi ý

| Role/workload | Cần đọc gì | Không nên có |
|---|---|---|
| booking_api_reader | Những record và field cần phục vụ API | Full customer dump không lọc |
| schedule_aggregate_reader | Approved aggregate/reporting view | Raw contacts/notes |
| support_case_reader | Case được giao, thông tin được duyệt | Other tenants/secret raw |
| analytics_projection_reader | Data product/field set đã duyệt | SELECT * trên source tables |
| replica_monitor | Replication health metadata | Business records |
| export_worker | Approved cohort/field với manifest | Arbitrary SQL/recipient |
| backup_operator | Backup theo operational duty | Ad-hoc customer browse |
| db_admin | Quản vận hành có kiểm soát | Không tự có purpose sử dụng dữ liệu |
| auditor | Metadata/evidence theo quyền | Raw PII mặc định |

### 7.2. Không chia sẻ một tài khoản “report_readonly” cho mọi đội

Khi một credential được dùng bởi API, BI và notebook, khó xác định người đã đọc, thu hồi riêng hoặc phân biệt behavior bất thường. Dùng **identity theo workload**, quyền tối thiểu, secrets rotation và short-lived credentials khi phù hợp.

### 7.3. Role inheritance và privileged bypass

Đừng chỉ kiểm tra GRANT trực tiếp. Quyền có thể đến từ group role, owner, PUBLIC grants, default privileges và role có quyền đặc biệt. Một số DB roles có thể bypass RLS, nên cần rà **effective privileges**, không chỉ tên vai trò.

### 7.4. Readonly transaction không phải access control

Trong Spring, một transaction được đánh dấu readOnly hoặc một connection readonly có thể chỉ ảnh hưởng routing/hint/khả năng ghi tùy driver/DB. Nó **không hạn chế trường, tenant hay số lượng records được SELECT**.

## 8. Row-level security và tenant isolation

Ứng dụng multi-tenant không thể chỉ dùng câu WHERE do client chọn. Cần **trusted tenant authorization** và enforcement sát data source.

### 8.1. Những đường bị bypass phổ biến

- API dùng tenant predicate, nhưng BI query bỏ điều kiện.
- Database role báo cáo có quyền SELECT trên toàn bộ bảng.
- Service account dùng chung không biết tenant hiện tại.
- Session/connection pool giữ nhầm tenant context từ request trước.
- Join chỉ theo customer_id mà không gắn tenant_id.
- Security-definer view/functions chạy bằng owner quyền rộng.
- Table owner hoặc BYPASSRLS role không chịu RLS như app role.
- Legacy ETL bỏ qua business authorization.

### 8.2. RLS là một lớp bảo vệ có điều kiện

PostgreSQL RLS có thể lọc rows theo policy và database role. Nhưng cần kiểm tra:

- Table đã ENABLE RLS chưa?
- Role nào thực sự chịu chính sách?
- Owner/BYPASSRLS/superuser có bypass không?
- Security-definer views/functions có thay effective identity không?
- Có FORCE RLS khi cần cho owner không?
- App đang dùng login role nào, có SET ROLE không?
- Các bảng liên quan đã có policy và tenant join chưa?
- Có leak qua aggregate hoặc side-channel phù hợp threat model không?

Không coi bật RLS trên một bảng là đã bảo vệ toàn bộ hệ thống.

### 8.3. Session variable tenant không tự là ranh giới bảo mật

Cách viết policy dựa vào current_setting('app.tenant_id') trong PostgreSQL có thể hữu ích khi **chỉ một trusted backend thiết lập tenant sau khi đã xác thực**. Nhưng session setting do ứng dụng tự tạo **không phải chứng cứ chống một SQL client có quyền tùy ý SET**. Nếu cho user/ad-hoc analyst kết nối trực tiếp, cần ràng buộc bằng authenticated DB identity/policy thích hợp, không tin custom session variable tùy chỉnh.

### 8.4. Connection pooling và context cleanup

Nếu một pool dùng connection cho tenant A rồi tenant B, context phải được thiết lập lại theo transaction/request và **không bị rò qua reuse**. Thử nghiệm cần kiểm tra rollback, nested transactions, async jobs, background tasks và behavior của pool/proxy thật.

## 9. Column-level minimization, views và database permissions

Bảo vệ replica gồm hai câu hỏi độc lập:

1. **Dữ liệu có tồn tại trên disk của replica?**
2. **Consumer có thể truy xuất dữ liệu đó không?**

Views, grants và RLS hạn chế câu 2. Muốn bảo đảm dữ liệu không xuất hiện ở region/storage đích, phải xem replication scope/source projection tại câu 1.

### 9.1. View/projected dataset cho reporting

Một reporting view chỉ trả **report_day, status, count** có thể hữu ích hơn cấp quyền raw appointments cho analyst. Tuy nhiên view cần tenant/record scope, group-size disclosure review và safe privileges.

### 9.2. Không nhầm VIEW với materialized view

View thông thường có thể thực hiện query từ tables khi được đọc. Materialized view lưu kết quả, tạo **một bản copy riêng** với refresh, retention, permission và deletion semantics. Trong cả hai trường hợp, source tables vẫn có thể tồn raw tại physical replica.

### 9.3. Tạo object schema ở đâu?

Với PostgreSQL physical hot standby, DDL trên standby thường không được chấp nhận trong recovery mode. Nếu cần grants/views/policies giống primary, thiết kế trên **primary qua migration được phê duyệt để WAL replay tới standby**. Nếu muốn một sanitized data product độc lập, xây pipeline logical/ETL riêng thay vì giả định sửa table của physical replica để bỏ cột.

### 9.4. RLS và view-owner semantics

Trong PostgreSQL, một view mặc định có thể kiểm tra quyền/RLS theo **view owner** thay vì người đọc, tùy phiên bản và cách định nghĩa. Tính năng security_invoker của các phiên bản hỗ trợ có thể thay behavior, nhưng phải test cả quyền của underlying tables. Không gắn chữ **security_barrier** rồi coi view đã áp quyền tenant của caller; hai khái niệm khác nhau.

### 9.5. Masking không được chỉ là hiển thị

UI có thể hiển thị email đã mask, nhưng một báo cáo đọc raw column từ replica có thể lấy plaintext. Field projection/masking phải được kiểm soát tại query/data layer hoặc curated data product, có test rằng file export/API response không lộ trường thừa.

## 10. Network, authentication, TLS và key management

Một replica có quyền read rộng được đặt trong mạng dễ tiếp cận là bề mặt rủi ro lớn.

### 10.1. Network segmentation

- Private networking và hạn reachability.
- Security groups/firewall theo source workload.
- Không mở DB endpoint công khai nếu không có business justification, controls và approval.
- Không dùng public bastion chung thiếu audit.
- Giới hạn egress từ BI/notebook tới unknown destinations.
- Xác minh cấu hình của reader endpoints, proxies, DNS và failover targets.

### 10.2. Database authentication

- Mỗi workload dùng identity/cấp quyền riêng.
- Quản secrets qua cơ chế an toàn; không commit password trong YAML.
- Cân nhắc short-lived auth hoặc rotation theo khả năng DB/cloud.
- Giới hạn quyền replication role, service role và privileged access.
- Thu hồi credential khi workload/developer không còn được phép.
- Audit logins/role changes ở mức an toàn, không log secret.

### 10.3. TLS và certificate verification

Replication channel, ứng dụng tới replica và admin connections phải theo transport security policy. TLS không thay data authorization; một kênh được mã hóa tới service account có SELECT toàn bộ vẫn có thể export toàn bộ rows.

### 10.4. Encryption at rest

Volume/snapshot/database encryption giúp hạn chế một số rủi ro lộ storage media, nhưng người có quyền SQL thông thường vẫn nhận plaintext nếu DB giải mã. KMS key policies, backups, replicas và restore environment là những dependencies cần review.

### 10.5. Credential của replication user khác reader user

Replication credential có thể có khả năng truy xuất WAL/stream theo protocol và phạm vi quyền riêng; không được tái sử dụng cho BI/API. Bảo vệ slot/subscription credentials và xem chúng như secret có quyền cao trong data flow.

## 11. Replication lag, staleness và dữ liệu đã thay đổi

Read replica có thể **chậm hơn primary**. Một record vừa được sửa/xóa có thể còn được trả về từ replica, tùy lag và loại replication.

### 11.1. Ba thời điểm khác nhau

- **Source change committed:** primary đã commit sửa/xóa.
- **Change transmitted/received:** replica nhận dữ liệu thay đổi.
- **Change replayed/applied:** replica thực sự phản ánh thay đổi trong truy vấn.

Không đánh đồng “network caught up” với “query thấy dữ liệu mới”. Một số hệ có metrics receive lag và apply/replay lag khác nhau.

### 11.2. Vì sao đặc biệt quan trọng với PII?

Ví dụ khách hàng sửa email từ old@example.test sang new@example.test. API đọc primary thấy email mới, còn API đọc replica lag có thể trả email cũ, tiếp tục gửi thông báo hoặc export sai người. Tương tự, xóa/correction/hạn chế truy cập ở source có thể chưa đến replica khi một consumer đọc.

### 11.3. Lag không chỉ đo bằng giây trễ giao dịch gần nhất

Trong PostgreSQL, một số metric như pg_last_xact_replay_timestamp có thể trông “cũ” vì primary không có transaction mới, dù standby đã bắt kịp. Ngược lại một con số health đẹp không chứng minh **policy event, deletion event hoặc downstream copy cụ thể** đã apply. Cần hiểu semantics của WAL LSN, replay position, heartbeat và application watermark trước khi đặt freshness gate.

### 11.4. Không dùng eventual consistency cho mọi quyết định

Đọc dashboard tổng hợp có thể chấp nhận một độ trễ được duyệt. Nhưng **read after revocation, right-to-correct/delete, authentication authorization, consent/purpose checks hoặc delivery tới recipient** có thể đòi dữ liệu hiện hành hơn. Thiết kế có thể **route primary, wait for verified replay position, hoặc fail closed** tùy use case.

## 12. Read consistency và routing theo độ nhạy

Không nên mặc định mọi GET/SELECT đều trỏ replica. Quyết định dựa trên:

| Luồng | Tính nhất quán có thể cần | Gợi ý |
|---|---|---|
| Dashboard aggregate ít nhạy cảm | Bounded staleness theo policy | Replica nếu scope/freshness đạt |
| Reporting nội bộ có delay được duyệt | Snapshot/lag giới hạn | Replica/curated store |
| Ngay sau user sửa contact | Read-your-writes | Primary hoặc read-after-apply gate |
| Kiểm tra quyền tenant/record | Current authorized state | Authoritative policy/primary |
| Phát hành export có PII | Current scope + approval + data version | Recheck source/policy trước export |
| Sau yêu cầu xóa/correction | Freshness và deletion policy | Không dùng stale replica vô điều kiện |
| Đánh giá hold/retention | Current authority, legal holds | Authoritative registry/primary |
| Incident audit xác minh deletion | Per-store, version-aware evidence | Không coi replica 404 là toàn bộ xóa |
| Search/AI-derived data | Asynchronous downstream consistency | Lineage/consumer reconciliation |

### 12.1. Bounded staleness phải theo policy và chất lượng nguồn

Một số luồng hợp lệ khi replication delay nhỏ hơn ngưỡng đã phê duyệt, số khác cần **không phục vụ dữ liệu cũ** sau một lệnh sửa/xóa. Không tự chọn 5 giây hay 1 phút làm chuẩn toàn tổ chức.

### 12.2. Read-your-writes cần bảo đảm thật

Nếu client gửi UPDATE tới primary rồi lập tức SELECT replica, dữ liệu đọc có thể cũ. Có thể:
- Đọc primary trong giai đoạn cần strong consistency.
- Sử dụng một cơ chế watermark/LSN và chờ replica replay đến trạng thái yêu cầu khi nền tảng hỗ trợ.
- Giữ read session consistency token theo thiết kế có kiểm chứng.

Cần test fallback, failover và timeout. **Không dùng sleep cố định** như bảo đảm đồng bộ.

### 12.3. Authorization không được chỉ đọc từ replica lag

Nếu tài khoản vừa bị khóa hoặc grant bị thu hồi, một authorization lookup trên replica cũ có thể tiếp tục cho phép truy vấn. Nên kiểm quyền bằng **source/current identity and policy state**, có khả năng fail closed khi freshness không bảo đảm.

### 12.4. Stale data không tự là breach trong mọi trường hợp

Một dashboard dùng số liệu hôm qua theo hợp đồng có thể đúng, miễn là không có nghĩa vụ cấm phục vụ dữ liệu đã thay đổi tại thời điểm đó. Rủi ro xuất hiện khi **độ trễ không phù hợp mục đích, quyền hoặc yêu cầu xử lý dữ liệu**.

## 13. Replica ở vùng cloud khác và data residency

Một managed database có thể cho tạo replicas ở cùng Availability Zone, khác zone hoặc khác region, tùy sản phẩm. Replica có thể cải thiện latency/DR, nhưng cũng khiến dữ liệu cá nhân xuất hiện ở nhiều vị trí.

### 13.1. Những thay đổi cần được review

- Region của primary và từng replica.
- VPC, network security groups, database endpoints.
- Backup/snapshot và object store sao lưu replica.
- Cross-region replication transport và key handling.
- Cloud provider, subprocessors, support access.
- Data classifications và residency/transfer agreements.
- Read clients ở từng region và khả năng export.
- Failover target và application DNS.
- Lifecycle khi xóa replica, cluster hoặc account.

### 13.2. Một replica không bắt buộc được đặt gần người dùng

Nếu bản sao gần user giúp giảm latency nhưng đưa raw identity documents/health records sang nơi chưa được phép, cần cân nhắc **primary read, sanitized data product, aggregation, tokenization phù hợp hoặc caching với approved scope**, thay vì ưu tiên tốc độ vô điều kiện.

### 13.3. Không hardcode luật

Quy định về dữ liệu lưu/chuyển qua vùng khác phụ thuộc loại dữ liệu, chủ thể, vai trò, hợp đồng và quy định hiện hành. Bài kỹ thuật không tự xác định tất cả yêu cầu pháp lý: dùng **legal/contract review refs** và review theo từng data flow, không mặc định mọi cross-region replica đều bị cấm hoặc hợp lệ.

### 13.4. Khi region được thêm bằng một thao tác cloud console

Infrastructure-as-code, policy checks và cloud posture monitoring nên phát hiện replicas mới, region mới, đổi public accessibility, snapshot grants và role permissions. Một thao tác vận hành không được tự mở rộng purpose xử lý dữ liệu.

## 14. Failover, promotion và replica đổi vai trò

Một standby có thể được **promote thành primary**, hoặc managed service đổi writer/reader endpoints. Đây là thay đổi security posture, không chỉ thay đổi availability.

### 14.1. Điều có thể thay khi promote

- Endpoint vốn chỉ đọc nay cho phép ghi.
- Workloads dùng role quá rộng có thể thực hiện mutation nếu privilege cho phép.
- Route/DNS/proxy trỏ qua cluster khác.
- Replication source/sink và backups đổi.
- Chỉ số lag và consistency assumption khác.
- Job reporting tiếp tục chạy trên node mới với quyền không còn phù hợp.
- Logging/audit/monitoring config chưa theo role mới.

### 14.2. Failover runbook cần data protection gate

1. Xác định writer mới, reader topology và các nguồn authority.
2. Kiểm tra role grants, RLS, identity, security groups và TLS.
3. Xác minh tenant isolation, field projection và endpoint routing.
4. Đối chiếu current deletion/correction/consent/hold decisions.
5. Thử read-after-write/freshness logic.
6. Chặn reporting/exports nếu replica chưa có security controls hợp lệ.
7. Kiểm tra snapshot/backup/region theo topology mới.
8. Ghi topology version, owner, approvals và audit metadata.

### 14.3. Không tin hostname để xác định quyền ghi

Tên DNS có thể thay target. Ứng dụng, DBA và security checks cần xác minh **actual database role/recovery state, privileges và routing**, thay vì chỉ suy từ hậu tố “reader”.

### 14.4. Standby bắt kịp dữ liệu chưa có nghĩa policy mới nhất

Nếu chính sách quyền được quản ngoài DB, replica promote thành primary vẫn có thể phục vụ theo cache policy cũ. Cần đồng bộ authoritative identity/authorization state và fail-closed rules.

## 15. WAL, replication slots, logs, snapshots và backups

Read replica exposure không chỉ qua SELECT. Các artifacts dùng để tạo và vận hành replicas có thể giữ raw data hoặc identifiers.

### 15.1. WAL/change stream

Write-ahead logs chứa thông tin cần để redo database changes và có thể mang dữ liệu nhạy cảm hoặc hình thức mã hóa liên quan. Replication user, slots, archive/WAL backup, streaming endpoints và subscriber connections phải được xem là phần của **data inventory**. Không tự in raw WAL hay logical events vào incident log.

### 15.2. Replication slots và retention

Một replica/subscriber bị chậm hoặc mất kết nối có thể khiến WAL cần giữ lại lâu hơn dự kiến, tùy slot/cấu hình. Điều này gây operational pressure và có thể kéo dài sự tồn tại của change data ở artifacts. Theo dõi lag/slot retention, đặt ownership và remediation; không vô hiệu/cắt slot bừa nếu làm mất recovery requirements.

### 15.3. Query logs và diagnostic tracing

Những luồng vô tình sao chép data:

- SQL statements với literal email/phone.
- Bind parameter logging theo cấu hình.
- Slow-query/EXPLAIN traces có personal predicates.
- Database error messages chứa giá trị.
- APM agent và ORM debug logs.
- CSV rows trong notebook/exceptions.
- Support bundle hoặc heap/core dump của application.

Cần **parameterized queries, redaction, safe error codes, restricted logging và evidence retention**. Query log có thể chứa thông tin nhạy cảm dù database table không bị export.

### 15.4. Backups và snapshots từ replica

Một snapshot replica có thể chứa đầy đủ raw source, thậm chí các trạng thái cũ đã sửa/xóa ở primary. Retention, restore identity, key access, region và third-party handling phải được review. **Xóa replica không tự xóa snapshot độc lập hoặc image đã tạo từ nó.**

### 15.5. Replica là nguồn tạo test data?

Việc clone một replica production sang staging không biến PII thành synthetic data. Nếu test không đòi raw records, ưu tiên **synthetic fixtures** hoặc transformation/curated dataset được đánh giá, có quyền và retention riêng; không dùng môi trường dev làm vùng data dump.

## 16. Analytics, BI, cache và các bản sao dữ liệu dẫn xuất

Một read replica phục vụ reporting có thể mở thêm đường chia sẻ:

~~~mermaid
flowchart TD
    R["Read replica chứa raw source"] --> Q["Reporting SQL"]
    Q --> A["Aggregate đã duyệt"]
    Q --> X["Raw SELECT / SELECT *"]
    A --> BI["Managed BI dashboard"]
    X --> CSV["CSV/Parquet scratch"]
    CSV --> ETL["Analytics warehouse"]
    ETL --> ML["ML feature store"]
    ETL --> RAG["Search/AI embeddings"]
    CSV --> MAIL["Email/vendor export"]
    ML --> B["Model checkpoints/logs"]
    RAG --> C["Prompt/cache/provider"]
    D["Data minimization and recipient policy"] --> Q
    D --> BI
    D --> ETL
~~~

### 16.1. Một reporting dashboard thường không cần toàn bộ table

Nếu mục tiêu là số lịch theo trạng thái và tháng, tạo **aggregate tại query boundary**. Không cấp role reporting SELECT full customer fields rồi yêu cầu notebook drop email ở cuối.

### 16.2. Raw view khác curated data product

Một curated subscriber hoặc warehouse có thể được build từ **allowlisted fields, approved records, restricted purpose** để giảm data sent/retained. Nhưng pipeline vẫn có staging, CDC, DLQ và metadata. Cần inventory ngay cả khi output chỉ là aggregate.

### 16.3. Feature minimization ở hệ thống AI

Nếu model dự đoán vắng mặt chỉ cần time bucket và bounded history count, không cần cho phép model training job đọc nguyên bản replica cùng contact email. Data scientist có quyền dùng dữ liệu cho approved use case không tự được phép giữ raw PII trong experiments, notebooks hay model prompts.

### 16.4. Search/RAG làm tăng rủi ro replay

Search index hoặc embedding từ replica có thể bị stale khi source corrected/deleted. Deletion propagation phải đi qua **source → replica → ETL/index → caches/providers**, có version/lineage và verification theo từng sink. Embeddings không tự anonymous.

### 16.5. Query result cache và materialized views

Một query trả raw data có thể được cache ở BI tool, gateway, Redis hoặc database result cache. Xóa table row ở primary không tự làm những cached results biến mất; cần invalidation, TTL, access/retention và testing.

## 17. PostgreSQL: kiểm tra role và hiệu lực quyền truy cập

Các SQL dưới đây là **mẫu nghiên cứu/giám sát cho role có thẩm quyền**, không chạy tùy tiện trên production, không đưa kết quả có PII vào common logs. Cần kiểm tra tương thích với PostgreSQL đang triển khai.

### 17.1. Roles có thuộc tính quyền cao

~~~sql
-- Cần quyền và phê duyệt vận hành phù hợp.
-- Kết quả chỉ là metadata về roles, không đầy đủ effective privileges.
SELECT
    rolname,
    rolcanlogin,
    rolsuper,
    rolreplication,
    rolbypassrls,
    rolinherit
FROM pg_roles
WHERE rolname IN (
    'booking_api_reader',
    'booking_reporting_reader',
    'replication_streamer'
);
~~~

Lưu ý quyền có thể đến từ group membership, database/schema/table privileges, object ownership và functions; kiểm tra một số flags chưa đủ để kết luận role không có quyền đọc raw PII.

### 17.2. Xem effective SELECT privilege trên một table

~~~sql
-- Dùng trong môi trường được phép; role/table names là giả định.
SELECT
    has_table_privilege(
        'booking_reporting_reader',
        'booking.appointments',
        'SELECT'
    ) AS can_select_raw_appointments;
~~~

Hàm trả TRUE không nói role có thể nhìn **những rows nào** dưới RLS, và FALSE trên table không nhất thiết chứng minh role không thể thấy nội dung qua view/function có quyền khác. Cần test **đúng principal và query path**.

### 17.3. Inventory các bảng và sơ đồ dữ liệu

~~~sql
SELECT
    table_schema,
    table_name,
    column_name,
    data_type
FROM information_schema.columns
WHERE table_schema IN ('booking', 'reporting')
ORDER BY table_schema, table_name, ordinal_position;
~~~

Schema inventory không tự phát hiện PII ẩn trong free-text/JSON; cần data classification process và có quyền trước khi inspect content. Tránh quét/dump toàn bộ rows để “tìm PII” nếu không cần.

### 17.4. Kiểm tra RLS metadata

~~~sql
SELECT
    n.nspname AS schema_name,
    c.relname AS table_name,
    c.relrowsecurity AS rls_enabled,
    c.relforcerowsecurity AS force_rls
FROM pg_class AS c
JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE n.nspname = 'booking'
  AND c.relkind IN ('r', 'p')
ORDER BY n.nspname, c.relname;
~~~

Các flags chỉ nói configuration, **không chứng minh policy đúng** hoặc role thật chịu RLS. Phải đánh giá policies, ownership, bypass roles, joins và negative cross-tenant tests.

## 18. PostgreSQL: projected reporting view

Ví dụ tạo **view aggregate** ở primary thông qua migration đã review; thay đổi được replay tới physical standby. Tất cả identifiers là giả định.

~~~sql
-- MINH HỌA trên hệ thử nghiệm/quy trình migration đã duyệt.
-- Không chạy trực tiếp trên hệ thực khi chưa review impact.

CREATE SCHEMA IF NOT EXISTS reporting;

CREATE VIEW reporting.appointment_daily_counts
WITH (security_barrier = true) AS
SELECT
    tenant_id,
    DATE_TRUNC('day', appointment_start_at)::date AS report_day,
    status,
    COUNT(*) AS appointment_count
FROM booking.appointments
GROUP BY
    tenant_id,
    DATE_TRUNC('day', appointment_start_at)::date,
    status;

-- Quyền dùng role nhóm để minh họa; không đưa password vào script.
GRANT USAGE ON SCHEMA reporting TO booking_reporting_reader;
GRANT SELECT ON reporting.appointment_daily_counts
    TO booking_reporting_reader;
~~~

### 18.1. View này *chưa tự* giới hạn tenant cho một BI user

Nó trả tenant_id và có thể cho thấy aggregate của nhiều tenants nếu role được grant SELECT. Một ứng dụng có verified tenant scope có thể query:

~~~sql
SELECT report_day, status, appointment_count
FROM reporting.appointment_daily_counts
WHERE tenant_id = :verified_tenant_id
  AND report_day >= :start_day
  AND report_day < :end_day;
~~~

Nhưng **chỉ thêm WHERE do service gắn** không chặn một interactive SQL client có quyền query view khỏi bỏ WHERE. Nếu cho direct DB access, cần **tenant-specific role/data product/RLS được thiết kế và kiểm chứng** phù hợp, không trao quyền chung này cho tất cả tenants.

### 18.2. Security barrier không phải RLS

Tùy PostgreSQL version/config, security_barrier có liên quan đến một số khía cạnh đánh giá điều kiện, **không gắn caller identity và không tự enforce tenant isolation**. SQL cần được kiểm thử với actual DB role, view-owner privileges và RLS semantics.

### 18.3. Base table privileges vẫn phải hạn chế

Nếu reporting role vẫn có quyền SELECT trên booking.appointments (trực tiếp hoặc kế thừa), view chỉ là lựa chọn tiện dụng, không phải ranh giới bảo mật. Muốn enforce, thiết kế migration giảm quyền raw table với **REVOKE/GRANT có kiểm soát**, kiểm tra ảnh hưởng các application jobs trước khi deploy. Không làm bulk REVOKE trên production bằng ví dụ chưa review.

### 18.4. Không đồng nghĩa không có raw PII tại physical standby

Dù view trả aggregate, physical replica vẫn giữ các bảng/cột nguồn trên storage. Nếu data residency/purpose cấm nhân raw PII sang region/zone đó, phải thay **replication architecture**, không chỉ thêm view.

### 18.5. Small-group aggregation

Một nhóm có count=1 hoặc kết hợp nhiều filters có thể tiết lộ cá nhân. Report cần output disclosure control và permission phù hợp; group-by aggregate không tự làm dữ liệu anonymous.

## 19. PostgreSQL: RLS policy và session context — cảnh báo đúng cách

Cú pháp ví dụ ở đây cho **trusted backend-only access model**. Không áp dụng nguyên trạng cho người dùng được cấp arbitrary SQL access.

~~~sql
-- Ví dụ về cơ chế, cần thiết kế authz/role thực trong production.
ALTER TABLE booking.appointments ENABLE ROW LEVEL SECURITY;

CREATE POLICY booking_tenant_read_policy
ON booking.appointments
FOR SELECT TO booking_api_reader
USING (
    tenant_id =
        NULLIF(
            current_setting('app.verified_tenant_id', true),
            ''
        )::uuid
);
~~~

### 19.1. Ràng buộc tenant phải đến từ server

Một backend đã xác thực actor và kiểm tra tenant có thể thiết lập tenant context trong **transaction scope**, reset khi transaction kết thúc. Nhưng PostgreSQL custom setting như app.verified_tenant_id không tự được bảo vệ khỏi người có quyền SQL tùy ý; một role kết nối trực tiếp có thể thay setting. **Không dùng session setting làm security boundary duy nhất** khi threat model gồm untrusted SQL clients.

### 19.2. Những việc không được thiếu trong triển khai thật

- Verified tenant/record scope từ identity/authorization service đáng tin.
- Không có direct access tùy ý vào role này cho ad-hoc analysts.
- Hạn quyền raw tables và direct SQL.
- Connection pool set/reset hoặc transaction-local context đúng.
- Không dùng superuser/BYPASSRLS/table owner ngoài thiết kế.
- Test policy composition trên SELECT và joins.
- Evaluate view owner, security_invoker (nếu version hỗ trợ) và functions.
- Audit chính sách, role grants và source version.
- Test cross-tenant, missing context, null/invalid context, pool reuse.

### 19.3. RLS fail-closed khi context thiếu

Với policy minh họa, nếu app.verified_tenant_id không tồn tại, kết quả so sánh tenant_id với NULL không đúng cho rows thông thường. Nhưng cần xem parsing/error handling, function execution và quyền role thật; không được tuyên bố RLS sẽ bảo vệ mọi path chỉ từ một query test pass.

### 19.4. Owner và BYPASSRLS

Theo semantics PostgreSQL, superusers/roles có BYPASSRLS không chịu row-level security bình thường; table owner có thể bypass trừ khi FORCE ROW LEVEL SECURITY (với những ngoại lệ quyền cao). Nên dùng login roles tối thiểu, kiểm tra effective permissions, và tránh để app connect bằng table owner/superuser.

## 20. PostgreSQL: quan sát replication lag đúng ý nghĩa

### 20.1. Từ primary: vị trí WAL đã gửi và replay

~~~sql
-- Chạy trên PRIMARY với monitoring identity phù hợp.
SELECT
    application_name,
    client_addr,
    state,
    sync_state,
    sent_lsn,
    write_lsn,
    flush_lsn,
    replay_lsn,
    pg_wal_lsn_diff(
        pg_current_wal_lsn(),
        replay_lsn
    ) AS replay_bytes_behind
FROM pg_stat_replication;
~~~

**replay_bytes_behind** là chênh WAL position theo bytes, không phải số giây chậm bảo đảm cho mọi query/record. Có thể có NULL hoặc subscriber không xuất hiện ở view này tùy loại replication/topology.

### 20.2. Từ standby: trạng thái recovery và replay

~~~sql
-- Chạy trên physical STANDBY.
SELECT
    pg_is_in_recovery() AS is_standby,
    pg_last_wal_receive_lsn() AS last_received_lsn,
    pg_last_wal_replay_lsn() AS last_replayed_lsn,
    pg_last_xact_replay_timestamp() AS last_replay_commit_time;
~~~

Một timestamp cũ có thể xuất phát từ **primary nhàn rỗi**, không nhất thiết replica lag; chỉ số này không nên được dùng đơn lẻ để quyết định có phục vụ PII sau deletion hay không.

### 20.3. Freshness gate đáng tin hơn một sleep cố định

Ví dụ khi cần bảo đảm thay đổi PII đã được áp ở replica:

1. Hệ thống nhận một source change/policy event đã commit.
2. Một trusted component ghi **required version/watermark** gắn với change/transaction theo semantics được xác minh.
3. Trước khi đọc replica, freshness gate kiểm tra replica đã áp đủ required version chưa.
4. Nếu chưa, đọc primary với quyền hợp lệ hoặc fail closed theo policy.
5. Không dùng đo lag toàn cluster để suy rằng một sink khác (BI/cache/vendor) đã được cập nhật.
6. Ghi metadata kết quả, không log raw email hay row content.

**Chú ý:** Chỉ lấy WAL LSN trước khi commit rồi xem là post-commit fence có thể sai. Thiết kế watermark phải dựa trên cơ chế bảo đảm thứ tự/commit thật của nền tảng hoặc barrier row cùng transaction; cần test race, failover và promotion.

### 20.4. Monitor role không cần đọc business records

Một monitoring identity chuyên dụng có thể xem replication health metadata với quyền được cấp đúng cách mà không cần SELECT bảng customers. Không dùng superuser credentials trong metrics collector chỉ vì tiện.

## 21. Spring Boot: route truy vấn theo purpose và freshness

Một hệ Spring Boot có thể có DataSource cho writer/primary và DataSource cho replica. **Đặt annotation readOnly=true không tự xác định kết nối sẽ trỏ replica** nếu ứng dụng không cấu hình routing thực tế. Quan trọng hơn, routing chỉ là lựa chọn hạ tầng, không thay authorization.

### 21.1. Đường đọc được phê duyệt

~~~mermaid
sequenceDiagram
    participant U as User/API client
    participant G as Spring authorization gate
    participant A as Current policy/primary
    participant F as Replica freshness gate
    participant R as Read replica
    participant P as Primary read
    U->>G: GET authorized booking summary
    G->>A: Verify actor/tenant/record/purpose
    A-->>G: Verified scope and required version
    G->>F: Evaluate freshness for scoped read
    alt Replica meets approved consistency
        F-->>G: Safe for replica route
        G->>R: Minimal projected query
        R-->>G: Authorized summary
    else Replica stale or unknown
        F-->>G: Stale/unknown
        G->>P: Primary scoped query if authorized
        P-->>G: Current summary
    end
    G-->>U: Minimal response
~~~

### 21.2. Java skeleton: tách quyền, nguồn và output

Đoạn sau là **mã kiến trúc minh họa**. VerifiedScope, PermissionGate, ReplicaFreshnessGate và repositories là interfaces giả định cần được triển khai; không phải chương trình có thể chạy độc lập.

~~~java
public record SafeBookingSummary(
        String appointmentRef,
        String status,
        String dayBucket
) {}

@Service
public final class BookingSafeReadService {

    private final PermissionGate permissions;
    private final ReplicaFreshnessGate freshness;
    private final SafeBookingReplicaRepository replica;
    private final SafeBookingPrimaryRepository primary;

    public BookingSafeReadService(
            PermissionGate permissions,
            ReplicaFreshnessGate freshness,
            SafeBookingReplicaRepository replica,
            SafeBookingPrimaryRepository primary) {
        this.permissions = permissions;
        this.freshness = freshness;
        this.replica = replica;
        this.primary = primary;
    }

    @PreAuthorize("hasAuthority('booking:safe-summary:read')")
    public SafeBookingSummary getSummary(
            Authentication principal,
            String appointmentRef) {

        // Check theo nguồn quyền hiện hành, không dựa vào state
        // replica có thể đang lag.
        VerifiedScope scope = permissions.requireCurrent(
                principal,
                appointmentRef,
                "BOOKING_SUMMARY_READ"
        );

        // Chỉ dùng replica nếu policy và required data version đạt.
        if (freshness.mayReadReplica(
                scope.requiredSourceVersion(),
                scope.consistencyPolicyRef(),
                scope.verifiedTenantRef())) {

            return replica.findMinimalAuthorizedSummary(scope);
        }

        // Fallback cũng phải có quyền, không được bypass field/row policy.
        if (scope.allowsPrimaryFallback()) {
            return primary.findMinimalAuthorizedSummary(scope);
        }

        // Stale data không được trả chỉ để cải thiện availability.
        throw new DataFreshnessUnavailableException(
                "APPROVED_FRESHNESS_NOT_SATISFIED");
    }
}
~~~

### 21.3. Vai trò của repository

Cả primary và replica repository cần:

- DataSource/credentials phù hợp, tách khỏi privileged DBA roles.
- Query projection rõ: không SELECT * hoặc full customer DTO.
- Tenant/record authorization đã được verified; có DB-level defense-in-depth.
- Parameterized queries và không log raw bound values.
- Cùng contract/correctness tests cho nguồn đọc.
- Ràng buộc source version, read timeout và retry behavior.
- Không gửi raw PII ra metrics/log khi connection fail.

### 21.4. Không fallback tùy tiện sang replica lag

Nếu primary timeout khi một người vừa thay đổi quyền/correction PII, không được âm thầm chuyển sang replica cũ để “có dữ liệu trả về”. Fallback phải dựa trên **điều kiện business và consistency đã duyệt**; nếu không đạt, trả lỗi an toàn/đợi theo policy.

### 21.5. Context ở async và connection pool

Thread-local security context có thể không được propagation tới async jobs nếu không có cơ chế thích hợp. Phải mang trusted scope theo một định danh nội bộ được ký/kiểm tra lại và không dùng tenant ID do client gửi. Test connection pool recycle, transaction boundaries và failover khi dynamic routing.

### 21.6. ReadOnly annotation và database routing

Không suy luận rằng Spring Transactional(readOnly=true) sẽ luôn cấp replica connection. Transaction manager, routing DataSource, open session in view, nested transactions và driver behavior có thể khác. Luôn **integration test actual destination** và khả năng fallback theo workload.

## 22. YAML policy cho Read replica exposure

Đây là **schema khái niệm phục vụ bài học**; không phải PostgreSQL configuration, Spring YAML sẵn dùng hay cloud-managed DB setting.

~~~yaml
policy_id: DATABASE_READ_REPLICA_EXPOSURE_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Database
topic: Read replica exposure
policy_version: 1
state: APPROVED_EXAMPLE

governance:
  data_owner_ref: team/booking-data
  platform_owner_ref: team/database-platform
  application_owner_ref: team/booking-api
  security_reviewer_ref: team/security
  privacy_retention_authority_ref: team/privacy-records
  approved_purposes_registry_ref: BOOKING_PROCESSING_PURPOSES_V3
  on_unknown_owner: RESTRICT_AND_REVIEW

replica:
  source_ref: db/booking-primary
  replica_ref: db/booking-read1
  replication_kind: PHYSICAL_STREAMING
  source_schema_registry_ref: BOOKING_SCHEMA_V8
  source_classification_registry_ref: BOOKING_DATA_LABELS_V4
  require_copy_inventory: true
  require_region_and_vendor_approval: true
  no_public_endpoint: true
  snapshot_and_backup_policy_ref: DB_REPLICA_BACKUP_V2
  replication_credential_policy_ref: DB_REPLICATION_IDENTITY_V2
  lifecycle_review_on_promotion: true

access:
  require_workload_specific_identity: true
  shared_read_all_credentials: FORBIDDEN
  least_privilege_database_grants: true
  require_verified_tenant_and_record_scope: true
  require_field_level_projection: true
  require_db_level_defense_in_depth: true
  prohibit_default_raw_dump_permission: true
  prohibit_bypass_rls_for_app_roles: true
  unsafe_adhoc_sql_access: DENY_OR_REVIEW
  missing_authorization_context: FAIL_CLOSED
  restrict_support_access: true

consumers:
  - consumer_ref: booking-api-safe-read
    purpose_ref: BOOKING_SAFE_SUMMARY_READ
    data_contract_ref: BOOKING_SAFE_SUMMARY_FIELDS_V2
    approved_consistency_ref: BOOKING_SAFE_READ_FRESHNESS_V2
    current_authorization_required: true
  - consumer_ref: booking-aggregate-report
    purpose_ref: BOOKING_MONTHLY_AGGREGATE
    data_contract_ref: BOOKING_AGGREGATE_FIELDS_V3
    approved_consistency_ref: REPORTING_BOUNDED_STALENESS_V2
    small_group_review_required: true
  - consumer_ref: replica-monitoring
    purpose_ref: DB_REPLICATION_HEALTH
    data_contract_ref: REPLICA_HEALTH_METADATA_ONLY
    business_rows_access: false

consistency:
  define_read_your_writes_requirements: true
  define_lag_or_version_bounds_per_purpose: true
  source_policy_and_revocation_checks: AUTHORITATIVE
  source_correction_or_deletion: REQUIRE_VERSION_GATE
  stale_or_unknown_replica: PRIMARY_OR_FAIL_CLOSED
  never_assume_health_timestamp_means_event_applied: true
  no_fixed_sleep_as_consistency_guarantee: true

network_and_crypto:
  network_segmentation_ref: DB_PRIVATE_NETWORK_V3
  transport_tls_policy_ref: DB_TLS_V2
  storage_encryption_policy_ref: DB_ENCRYPTION_V2
  key_access_policy_ref: DB_KEY_ACCESS_V2
  credential_rotation_policy_ref: DB_IDENTITY_LIFECYCLE_V2

data_minimization:
  allowed_business_fields_registry_ref: BOOKING_READ_PROJECTIONS_V3
  no_full_customer_dto_for_reporting: true
  no_select_star_for_sensitive_workloads: true
  sanitize_derived_reporting_copies: true
  raw_free_text_requires_review: true
  prohibit_replica_to_unapproved_ai_provider: true
  test_and_staging_use_synthetic_when_possible: true

lifecycle:
  source_retention_registry_ref: BOOKING_RETENTION_V3
  correction_and_delete_propagation_required: true
  downstream_sinks_inventory_required: true
  old_snapshots_restore_guard_required: true
  backups_and_wal_retention_ref: DB_LOG_BACKUP_RETENTION_V2
  no_unapproved_unbounded_replica_storage: true
  legal_hold_registry_ref: DB_DATA_HOLDS_V2

monitoring:
  replica_lsn_and_lag_monitoring: true
  privilege_drift_detection: true
  schema_and_field_drift_detection: true
  public_endpoint_and_region_drift_alert: true
  anomalous_bulk_select_and_export_alerts: true
  cross_tenant_negative_tests: true
  read_after_revoke_tests: true
  restore_reappearance_tests: true

evidence:
  store_raw_pii_in_audit: false
  store_tokens_or_credentials_in_audit: false
  record_replica_and_policy_versions: true
  record_scoped_query_and_freshness_decisions: true
  record_per_sink_correction_deletion_results: true
  missing_replica_evidence: PARTIAL_OR_UNKNOWN
  evidence_retention_ref: DB_ACCESS_EVIDENCE_RETENTION_V2

review_triggers:
  - new_replica_or_region
  - new_reader_or_reporting_role
  - db_grant_or_rls_policy_change
  - new_query_or_analytics_consumer
  - source_schema_or_classification_change
  - new_saas_or_etl_destination
  - backup_or_restore_or_promotion
  - change_in_consistency_requirements
  - sensitive_data_correction_or_deletion_flow
  - anomalous_access_or_incident
~~~

### 22.1. YAML không thay database enforcement

Policy ghi require_verified_tenant_and_record_scope=true nhưng SQL của consumer lại SELECT raw bảng thì vẫn rò. Cần database grants/RLS, authentication, source projection, reader routing, application tests và monitoring.

### 22.2. Không có một lag threshold cho mọi dữ liệu

APPROVED_CONSISTENCY_REF liên kết tới policy có thẩm quyền theo use case. Báo cáo dashboard có thể chấp nhận lag được duyệt; quyết định authorization hoặc xem dữ liệu sau xóa có thể yêu cầu nguồn mới nhất.

### 22.3. Policy phải bao gồm physical copies

Ngay cả khi role được hạn raw SELECT, dữ liệu vật lý có thể ở replica snapshot/WAL và trong region khác. Nếu điều kiện xử lý không cho phép bản sao chứa PII ở nơi đó, cần thay architecture, không chỉ phân quyền.

## 23. JSON: inventory replica và bằng chứng đọc an toàn

~~~json
{
  "replicaRef": "db-booking-reader-demo-1",
  "sourceRef": "db-booking-primary-demo",
  "replicationKind": "PHYSICAL_STREAMING",
  "sourceSchemaVersion": 8,
  "classificationRef": "BOOKING_CONFIDENTIAL_PERSONAL",
  "approvedPurposeRefs": [
    "BOOKING_SAFE_SUMMARY_READ",
    "BOOKING_MONTHLY_AGGREGATE"
  ],
  "regionRef": "approved-private-region-demo",
  "endpointRef": "managed-private-read-endpoint",
  "readConsumers": [
    "booking-api-safe-read",
    "approved-reporting"
  ],
  "accessPolicyVersion": 4,
  "retentionPolicyRef": "BOOKING_REPLICA_LIFECYCLE_V2",
  "snapshotPolicyRef": "DB_REPLICA_SNAPSHOTS_V2",
  "freshnessPolicyRef": "READ_FRESHNESS_BY_PURPOSE_V3",
  "readAuditSample": {
    "requestRef": "req-demo-007",
    "useCaseRef": "BOOKING_SAFE_SUMMARY_READ",
    "verifiedTenantScopeRef": "tenant-demo-authorized-scope",
    "readSourceRef": "db-booking-reader-demo-1",
    "requiredDataVersion": 41,
    "observedReplayVersion": 42,
    "policyDecision": "APPROVED_FOR_SCOPE",
    "dataPayloadLogged": false
  },
  "limitations": [
    "read_audit_sample_only",
    "snapshots_and_vendor_sinks_require_independent_evidence"
  ]
}
~~~

### 23.1. Không log danh sách raw customer IDs

Ngay cả metadata có tenantRef hoặc version có thể liên kết tới người dùng. Ghi safe references có quyền/retention; không ghi email, số điện thoại hoặc request bodies làm “bằng chứng” endpoint đã đọc đúng.

### 23.2. Freshness assertion phải có nguồn tin cậy

requiredDataVersion/observedReplayVersion trong ví dụ phải được tạo bởi **cơ chế version/replication fence thực sự**, không phải hai số do client gửi hoặc một boolean tự tính không có semantics.

### 23.3. Evidence về xóa ở replica không chứng minh xóa toàn hệ thống

Một replica có thể được verified for scope, nhưng snapshot, analytics, AI, provider hoặc client exports còn tồn. JSON inventory không thay data lineage/copy inventory.

## 24. Pseudocode: policy-enforced, freshness-aware replica reads

~~~text
readFromDatabase(actor, recordRef, purpose, requestedFields):
    principal = identityProvider.authenticate(actor)

    currentScope = authoritativeAccessPolicy.requireCurrent(
        principal, recordRef, purpose
    )
    dataClass = classificationRegistry.requireCurrent(
        currentScope.sourceRef
    )

    fieldSet = dataContractRegistry.requireApproved(
        purpose, dataClass, currentScope.allowedFields
    )

    if requestedFields not subset of fieldSet:
        return DENY("FIELD_OUT_OF_APPROVED_SCOPE")

    readRequirement = consistencyPolicy.requireCurrent(
        purpose, dataClass, currentScope.recordState
    )

    if readRequirement.requiresAuthoritativeRead:
        return primaryRepository.queryAuthorizedProjection(
            currentScope, fieldSet
        )

    replica = replicaRegistry.requireApprovedLocationAndIdentity(
        readRequirement, purpose, dataClass
    )

    if not replicaFreshnessGate.hasAppliedRequiredState(
        replica, currentScope.requiredVersion
    ):
        if readRequirement.allowsPrimaryFallback:
            return primaryRepository.queryAuthorizedProjection(
                currentScope, fieldSet
            )
        return DENY("REPLICA_FRESHNESS_UNVERIFIED")

    result = replicaRepository.queryAuthorizedProjection(
        replica, currentScope, fieldSet
    )

    return outputPolicy.validateAndMinimize(
        result, fieldSet, purpose
    )

onSourceCorrectionOrDeletion(change):
    verifySourceAuthorityAndScope(change)
    commitSourceMutationAndTrustedVersionBarrier(change)
    notifyReplicaFreshnessGate(change.requiredVersion)
    notifyOtherSinkOwnersForLineageCleanup(change.sourceRef)
    denySensitiveStaleReadsUntilRequiredStateObserved()
    recordMetadataOnlyOutcomes()
    if anySinkUnknownOrFailed:
        reportPartialWithOwnerAndRemediation()
~~~

### 24.1. Nếu policy engine không truy cập được

Không tự chuyển sang đọc raw replica vì service phân quyền đang unavailable. Có thể trả lỗi an toàn hoặc hạn chế chức năng theo risk, trong khi reporting ít nhạy cảm có policy riêng. **Fail safely**, không fail open.

### 24.2. Không dùng raw query from caller

Caller chỉ có thể chọn từ **allowed operations/fields** sau authorization; không nhận SQL text, table name, arbitrary ORDER BY hoặc row limit do client tự mở rộng để chạy với privileged replica role.

### 24.3. Recheck vẫn cần sau authorization

Nếu một luồng đọc kéo dài (streaming/report export) và quyền đổi giữa chừng, phải có consistency/permission policy cho snapshot và re-evaluation. Không dùng approval vĩnh viễn gắn với cursor token.

## 25. Correction, deletion, retention và legal hold

Đối với data protection, sự kiện thay đổi dữ liệu có thể là:

- Sửa một giá trị sai.
- Xóa một field không còn cần.
- Xóa record đủ điều kiện theo retention policy.
- Thu hồi quyền/ngừng một purpose.
- Hạn chế tiếp tục xử lý khi còn nghĩa vụ giữ (retention-only).
- Khóa/disable user và revoke data access.
- Sửa classification hoặc consent/processing policy.
- Giới hạn chia sẻ với vendor/analytics.

### 25.1. “Đã xóa ở primary” không đủ

Một DELETE đã commit có thể chưa replay trên replica, và còn:

- Cache/query results.
- CDC/ETL consumers.
- BI materializations.
- Search/RAG index và prompt logs.
- Backup/snapshot.
- CSV exports đã tải.
- Vendor/third-party copies.

Phải đánh giá **các sink đúng lineage và purpose**, không kết luận từ số rows bị xóa ở primary.

### 25.2. Read safety ngay sau deletion/correction

Nếu một user vừa xóa PII theo workflow có thẩm quyền, API không nên trả lại bản cũ từ replica do lag trong những use cases mà chính sách không cho phép. Có thể route primary, block read, hoặc dùng reliable version fence. Cần xác định rõ **thời điểm hiệu lực, điều kiện lag và phạm vi bảo đảm**.

### 25.3. Retention và legal holds

Một database copy có thể được giữ theo nghĩa vụ đang hiệu lực; không được phá snapshot hoặc WAL cần bảo toàn chỉ để “xóa ngay”. Tuy nhiên, **retention-only** là giảm mục đích/quyền xử lý, không cho phép BI/AI tiếp tục phân tích dữ liệu đã chỉ được phép giữ làm evidence.

### 25.4. WAL và snapshots không đồng nghĩa immediate per-row erasure

Với PostgreSQL physical replication và backups, không nên tuyên bố tất cả old bytes được xóa vật lý ngay khi DELETE replay. Storage, snapshots và logs có lifecycle/retention riêng; theo dõi restore safeguards và quản lý key/media phù hợp.

### 25.5. Restore guard

Trước khi mở một bản DB/replica được restore:

1. Cách ly môi trường với người dùng/exports.
2. Đọc current authorization, correction, deletion và holds từ nguồn tin cậy.
3. Đối chiếu snapshot timestamp và source version.
4. Áp các decisions còn hiệu lực, tránh replay jobs/payload cũ.
5. Verify tenant/row/field permissions và negative reads.
6. Kiểm tra cache, analytics và downstream connectors.
7. Ghi scope/limitations và reviewer signoff.
8. Chỉ mở phục vụ sau khi thỏa điều kiện đã duyệt.

### 25.6. Không nhầm evidence “không tìm thấy” với xóa vật lý

Một SELECT trả 0 rows có thể do RLS, transaction snapshot cũ/mới, sai tenant, quyền bị từ chối hoặc record không tồn. Muốn xác minh deletion tại replica, cần **đúng identity/quyền và scope, source version, replay position và phương pháp kiểm chứng**. Kết quả ở replica không tự chứng minh backup/vendor sạch.

## 26. Logging, metrics và evidence bảo vệ dữ liệu

Một hệ thống quan sát replica có thể cần:

- Replica identity/topology version.
- Region và source reference.
- Workload identity và query use-case class.
- Approval/policy/version refs.
- Effective role/grant drift alerts.
- RLS/schema drift detection.
- WAL receive/replay health.
- Query error/timeout/replica fallback counts.
- High-volume SELECT/export anomalies.
- Authorized negative tenant tests.
- Source correction/deletion propagation status.
- Snapshot/backup/restore status.

**Không cần** ghi toàn bộ SQL literals, raw records, customer emails, session tokens hoặc full SELECT results vào common logs để làm metric.

### 26.1. Giới hạn độ chi tiết

Nếu metric mang tenant/customer ID chi tiết, nó có thể tạo data linkability mới. Nên dùng safe aggregated counters, controlled references, ACL và retention thích hợp; thông tin phục vụ security incident chi tiết hơn cần quy trình hạn quyền riêng.

### 26.2. Không kết luận success chỉ vì WAL replay healthy

Một lag chart đẹp không chứng minh application reader role đúng, không có public endpoint, không có snapshot bị chia sẻ và downstream ETL đã xóa dữ liệu. Cần **đa lớp evidence và negative tests**.

### 26.3. Phân biệt exposure event và incident

Một tài khoản BI đã được cấp quyền SELECT quá rộng là **exposure risk** ngay cả khi chưa có bằng chứng dữ liệu bị tải. Xem query/audit/access metadata để đánh giá thực tế, không suy luận chắc chắn đã có breach hoặc khẳng định không có breach chỉ vì thiếu log.

## 27. Threat model: những cách read replica làm lộ dữ liệu

Mô hình đe dọa phải xét **asset, actor, nguồn quyền, đường dữ liệu, khả năng sao chép, tính nhất quán và giới hạn điều tra**.

| Kịch bản | Nguyên nhân | Tác động | Kiểm soát |
|---|---|---|---|
| Reporting role có SELECT all customers | Grant rộng/inheritance | Dễ trích xuất PII hàng loạt | Least privilege, projection |
| Reader endpoint public | Security group sai | Tăng bề mặt truy cập | Private network, audit |
| DB read-only bị coi an toàn | Nhầm không ghi với không đọc | Không phát hiện export risk | Data classification + read threat review |
| BI notebook dùng tài khoản chung | Shared credential | Khó gán trách nhiệm | Per-workload identity |
| API đọc tenant khác | Thiếu trusted tenant scope | Cross-tenant disclosure | ABAC/RLS, negative tests |
| RLS context bị giả | Custom GUC từ arbitrary SQL | Bypass tenant policy | Trusted DB identity, no direct SQL |
| View chạy bằng owner rộng | Security-definer semantics | Bypass RLS/ACL | View security review |
| Table owner có quyền bypass | Role cấu hình sai | Raw reads ngoài policy | Separate login, FORCE RLS when apt |
| Query có SELECT * | Schema drift | Email mới vào report | Explicit source projection |
| JSON nested raw PII | Chỉ kiểm tra top-level | Over-sharing | Recursive schema/content checks |
| UI masking nhưng replica raw | Sai control boundary | API/report leak | Data-layer masking/allowlist |
| Replica lag sau DELETE | Delayed replay | Đọc record đã hết quyền | Current state gate, primary fallback |
| Replica lag sau UPDATE contact | Read-your-writes không bảo đảm | Trả/gửi email cũ | Read consistency policy |
| Permission revoke chưa replay | Authz query stale | User cũ còn quyền | Authoritative authz |
| PG health timestamp cũ lúc idle | Misread pg_last_xact_replay_timestamp | False outage/unsafe fallback | LSN + heartbeat semantics |
| LSN lấy trước COMMIT | Fence sai thời điểm | Stale data được phép đọc | Validated commit barrier |
| Fallback từ primary lỗi sang replica | Availability-first | Leak stale sensitive data | Fail closed when required |
| Replication stream lộ | Secret/role over-permission | Raw WAL data exposed | Tight replication credentials |
| WAL slot giữ lâu | Subscriber lag | Data/artifacts retention bloat | Slot/WAL monitoring |
| Cross-region replica mới | IaC không qua governance | Unreviewed data transfer | Region policy gate |
| Snapshot được share | IAM/storage policy rộng | Full DB clone ngoài quyền | Snapshot ACL/audit |
| Restore vào staging dùng prod data | Convenience | Non-production data exposure | Synthetic or approved sanitization |
| Admin support có raw read | Operational access rộng | Insider/accidental disclosure | JIT access, auditing |
| Log SQL có email | Literal/bind logging | PII vào observability | Parameterize/sanitize logs |
| Replica report CSV gửi vendor | Recipient không duyệt | Downstream exposure | Export contract/DLP |
| ETL SELECT * sang warehouse | Pipeline convenience | Data duplication | Curated projection |
| Search index giữ stale PII | Missing deletion propagation | Reappearance | Lineage + sink cleanup |
| Cache từ replica key sai tenant | Shared namespace | Cross-tenant results | Scoped keys/invalidation |
| Failover đổi role | Promotion | Writer/reader auth behavior đổi | Post-failover security gate |
| Reader DNS trỏ nhầm cluster | Routing config drift | Query wrong region/data | Endpoint identity checks |
| Replication user tái dùng cho BI | Secret reuse | Excessive privileges | Separate role and secret |
| Materialized view chứa raw PII | Derived data unmanaged | Extra copy không retention | Catalog + lifecycle |
| Query logs lưu mã bệnh/notes | Diagnostic mode | Sensitive telemetry | Access/retention policy |
| Backup giữ deleted data | Snapshot lifecycle | Data reappearance | Restore ledger and retention |
| Object versions còn trong snapshot store | Chỉ delete current copy | Undetected residual | Version-aware inventory |
| “No rows” do RLS | Verifier sai role | False deletion evidence | Independent scoped verification |
| High-volume SELECT vẫn được phép | Thiếu quota/anomaly alert | Bulk exfiltration | Query/rate/volume control |
| AI embeddings from replica notes | Purpose creep | Inferential exposure | Pre-ingest minimization |
| Schema label bị hạ trên reader | Naming assumption | Over-broad access | Source classification inheritance |
| Role grant thêm qua group | No effective privilege review | Access creep | Drift/effective privilege tests |

### 27.1. Lộ quyền khác với lộ dữ liệu đã xác nhận

Nếu role có thể SELECT mọi khách hàng, hệ thống đang có **rủi ro phơi lộ**. Có thực sự bị đọc/tải hay không phải điều tra từ available access/audit/network evidence. Không kết luận chắc chắn có/không có sự cố chỉ dựa trên một dòng GRANT hoặc thiếu log.

### 27.2. Tốc độ replication không đo mức an toàn

Lag gần 0 có thể đi cùng public endpoint, account quyền rộng và export raw. Một replica được kiểm soát tốt vẫn có thể chậm vài giây theo design. Cần security posture và current purpose **bên cạnh** health metrics.

### 27.3. Một replica có thể tạo rủi ro gián tiếp

Đội ML chỉ đọc features ở warehouse nhưng warehouse được load từ raw replica, sau đó notebook snapshot giữ email. Nếu chỉ kiểm tra SQL permissions trên replica mà bỏ data lineage, sẽ không thấy copies quan trọng.

## 28. Ma trận 100 kiểm thử Read replica exposure

Các test sử dụng **synthetic multi-tenant fixtures và test identities** trong môi trường có thẩm quyền. Không truy vấn raw production PII để “kiểm chứng bảo mật” khi không có nhu cầu và phê duyệt. PASS phải gắn môi trường, phiên bản và phạm vi.

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| T01 | Reader endpoint được tạo không có owner | RESTRICT/REVIEW |
| T02 | Replica mới có region chưa duyệt | Policy gate block |
| T03 | Replica là physical nhưng được gắn nhãn PUBLIC | Classification review fail |
| T04 | Physical replica chứa raw contact columns | Inventory phản ánh đúng |
| T05 | Logical publication thêm bảng ngoài contract | Block/review scope drift |
| T06 | Logical subscriber thiếu DELETE semantics | Propagation test fail |
| T07 | Replica endpoint mở public network | Network posture fail |
| T08 | DB listener cho source IP không duyệt | Firewall deny |
| T09 | Connection thiếu TLS theo policy | Reject |
| T10 | TLS không xác minh server identity | Connection policy fail |
| T11 | Service secret hardcode trong repository | Secret scanning fail |
| T12 | Reader và replication dùng chung credential | Role separation fail |
| T13 | Replica monitor dùng superuser | Least privilege review |
| T14 | BI và API chia sẻ login role read-all | Identity policy fail |
| T15 | Reporting role được GRANT full customer table | Effective privilege check fail |
| T16 | Role kế thừa SELECT qua group | Effective rights discovered |
| T17 | PUBLIC được GRANT SELECT trên sensitive view | Privilege drift alert |
| T18 | App role có BYPASSRLS | Fail |
| T19 | Table owner bypasses tenant RLS | Negative test fail |
| T20 | View chạy bằng owner rộng hơn caller | View/RLS review triggered |
| T21 | security_barrier view bị coi auto tenant-safe | Reject false assumption |
| T22 | RLS policy chưa bật trên bảng quan trọng | Fail |
| T23 | RLS tenant context không có | No rows/deny safely |
| T24 | Untrusted SQL client tự SET tenant GUC | Security design không được cho phép |
| T25 | Connection pool dùng context tenant trước | Cross-tenant test fail |
| T26 | Direct SQL client bỏ tenant WHERE | DB-level guard phải hoạt động hoặc access denied |
| T27 | Booking API đọc appointment tenant khác | Deny |
| T28 | Join customers/tickets thiếu tenant predicate | Cross-tenant query test fail |
| T29 | API user có quyền read một case, query bulk all cases | Deny |
| T30 | Reporting view trả aggregates toàn tenants | Scope enforcement review |
| T31 | Readonly transaction được dùng thay authorization | Security test fail |
| T32 | SELECT * vào BI ETL | Source minimization fail |
| T33 | Schema thêm secondary_email | Projection không tự mở rộng |
| T34 | JSONB nested field có raw phone | Recursive field policy catches |
| T35 | UI masked nhưng API replica trả full email | Response test fail |
| T36 | Raw support notes vào search pipeline | Purpose/content review |
| T37 | Materialized view giữ PII không inventory | Lifecycle review fail |
| T38 | Report aggregate nhóm một người | Small-group disclosure review |
| T39 | User tải 100k rows qua read-only role | Rate/export controls alert |
| T40 | Query có token literal trong DB logs | Audit minimization fail |
| T41 | ORM debug logs full result rows | Logging test fail |
| T42 | APM collector nhận raw query params | Data-flow review |
| T43 | Replica query cache trả dữ liệu tenant cũ | Scoped cache test fail |
| T44 | Redis keys không phân tách tenant | Isolation test fail |
| T45 | User sửa email ở primary, đọc replica ngay | Read-your-writes policy satisfied |
| T46 | User xóa PII, replica chưa replay | Gate primary/fail closed |
| T47 | Quyền revoked, authz lookup trên replica cũ | Deny via authoritative state |
| T48 | Replica lag chưa rõ trạng thái | Không phục vụ sensitive read vượt policy |
| T49 | Replica healthy nhưng deletion event chưa apply | Version gate nhận ra |
| T50 | pg_last_xact_replay_timestamp cũ vì primary idle | Không false interpret lag |
| T51 | WAL bytes behind nhỏ nhưng policy từ system khác chưa sync | Không claim globally current |
| T52 | Fence LSN lấy trước COMMIT | Test fail khi transaction chưa visible |
| T53 | Replication stream reconnect sau timeout | Consistency state re-evaluated |
| T54 | Routing policy fallback primary không có quyền | Deny, không bypass |
| T55 | Primary lỗi, replica lag nhưng API vẫn trả raw | Fail closed sensitive read |
| T56 | Reporting use case cho bounded staleness | Chỉ dùng lag trong approved bound |
| T57 | Availability requirement khác privacy guarantee | Policy decision phân biệt |
| T58 | User mở transaction lâu trên replica | Check snapshot freshness semantics |
| T59 | Read query bắt đầu trước deletion commit | Claim theo transaction snapshot, không false delete |
| T60 | Replication backlog tăng đột biến | Alert và owner |
| T61 | Replication slot giữ WAL quá lâu | Retention/operational review |
| T62 | WAL archive chuyển tới region khác | Data transfer review |
| T63 | Managed cloud replica mới được tạo bằng console | IaC/config drift alert |
| T64 | Replica được share snapshot cho account không duyệt | IAM/snapshot guard |
| T65 | Backup từ replica chứa old deleted row | Restore policy review |
| T66 | Restore snapshot trước deletion | Current deletion ledger reapplied |
| T67 | Restore mở API trước revalidation | Test fail |
| T68 | Production replica clone sang dev trực tiếp | Test data governance fail |
| T69 | Synthetic dataset dùng cho test tương đương | Test no raw prod export |
| T70 | Reader DNS đổi target sau failover | Endpoint identity and grants rechecked |
| T71 | Standby được promote thành writer | Role/access/topology review |
| T72 | Failover làm bypass masking view | Integration test fail |
| T73 | Failover làm policy watermark mất hiệu lực | Read gate fails safely |
| T74 | Replica health monitor đọc raw customer rows | Excess permission fail |
| T75 | New application read consumer không đăng ký | Inventory/approval review |
| T76 | Analyst dùng generic shared SQL account | Attribution/least privilege fail |
| T77 | Service account mất quyền nhưng pool còn connection | Recheck/termination behavior tested |
| T78 | Table RLS policy thay trên primary chưa replay | Sensitive read blocked until applied |
| T79 | Data classification hạ nhãn không có review | Reject |
| T80 | Export từ replica sang external BI không có data schedule | Deny/review |
| T81 | AI embedding model nhận raw notes từ replica | Data minimization gate |
| T82 | Source corrected nhưng vector index stale | Downstream cleanup test fail |
| T83 | CDC replay tạo lại record deleted | Version/tombstone guard |
| T84 | One delete event thiếu ở data warehouse | PARTIAL with owner |
| T85 | Backup object version vẫn chứa raw snapshot | Không claim all copies erased |
| T86 | Filesystem delete trên standby bị coi physical erasure | Reject false claim |
| T87 | SELECT 0 rows vì RLS deny | Không coi là deletion verified |
| T88 | Verifier role không được phép query scope | Verification UNKNOWN |
| T89 | Vendor attest “done” không có scope | Assurance limitations required |
| T90 | Replica region có support admin khác | Access/vendor review |
| T91 | TLS encryption được dùng thay row permissions | Security design fail |
| T92 | Storage encryption được dùng thay export policy | Fail |
| T93 | Source thêm JSONB sensitive field, reporting view không đổi | No raw field in output |
| T94 | Query plan/error message chứa PII literal | Log minimization check |
| T95 | Role drift sau emergency grant | Post-incident revocation test |
| T96 | Test chỉ chạy trên one replica, cluster có nhiều reader | Coverage limit reported |
| T97 | Snapshot restore đưa back old role grants | Security gate before opening |
| T98 | User tải CSV sau permission revocation | Current delivery auth required |
| T99 | Replica status RUNNING nhưng role/field scope chưa verified | No blanket COMPLIANT |
| T100 | Mô hình chỉ cần aggregate nhưng raw replica đặt ở vùng không duyệt | Design phải đổi hoặc restrict |

### 28.1. Phân lớp kiểm thử

**Unit/policy tests:** purpose, classification, approved region, role, field set, consistency requirement, routing decisions.

**Database integration tests:** actual roles/grants, RLS, view-owner semantics, tenant joins, reader endpoints, connection pools, read-only behavior.

**Replication/freshness tests:** replay lag, source correction/delete, read-your-writes, commit/version fences, idle-primary metrics, failover.

**Downstream/lifecycle tests:** ETL, BI exports, cache/search/AI, WAL/slots, snapshot/backup/restore, data reappearance.

**Security/governance tests:** network, credentials, role drift, vendor transfers, logs, incident evidence và contract.

### 28.2. Một kết quả PASS phải nói đúng điều đã kiểm chứng

~~~text
TEST_ID: T46
ENVIRONMENT: isolated-postgres-replication-fixture
SOURCE_VERSION: source-demo-12
REPLICA_REF: replica-test-1
TENANT: tenant-demo-a
OPERATION: delete synthetic contact field at primary
REPLICA_STATE: intentionally delayed WAL replay
EXPECTED: sensitive API does not serve stale field
OBSERVED: authoritative permission + version gate routed primary
RESULT: PASS_FOR_TEST_SENSITIVE_READ_GATE
LIMITATIONS: real production network, snapshots and BI are not covered
~~~

Không nâng kết quả test một replica/sandbox thành tuyên bố mọi dữ liệu đã xóa vật lý tại tất cả storage.

### 28.3. Test không được tự tạo một bản rò rỉ

Dùng email giả **contact.demo@example.test**, synthetic tenant records và test support notes. Không chạy negative test bằng cách query/ghi hàng triệu PII records thật vào CI logs, screenshots hoặc query traces.

### 28.4. Mức độ bảo đảm của kiểm thử âm tính

Nếu một user được DENY trên replica, điều đó chứng minh **đường truy cập kiểm thử** đã chặn theo scope. Không chứng minh privileged DBA, backup operator, vendor snapshot hay BI connector khác bị chặn. Coverage cần được khai báo rõ.

## 29. Incident runbook: khi read replica phơi lộ dữ liệu

### 29.1. Sự cố A — Reporting role đọc được toàn bộ bảng khách hàng

**Tình huống:** Một service account ban đầu chỉ dùng cho dashboard được phát hiện có SELECT trên toàn bộ booking.customers, bao gồm email và support notes.

**Containment:**

1. Xác định actual role, inherited grants, active sessions và các workloads dùng role.
2. Hạn hoặc thu hồi quyền quá mức qua change/incident workflow có thẩm quyền.
3. Nếu có dấu hiệu truy cập trái phép, cô lập affected endpoint/credential theo risk.
4. Không dump thêm raw customer table để “chứng minh role có quyền”.
5. Bảo toàn audit metadata và access traces đã tồn tại theo policy.

**Investigation:**

1. Xác định permission từ direct grant, group, owner hay BYPASSRLS.
2. Tìm ai/ứng dụng sử dụng credential theo available evidence.
3. Xác minh vùng replica, snapshot, BI/ETL/export và downstream copies.
4. So sánh quyền business thực với field/row scope đã cấp.
5. Đánh giá tác động và nghĩa vụ incident với security/privacy/legal.

**Remediation:**

1. Tạo consumer-specific identities, giới hạn raw SELECT.
2. Chuyển dashboard sang approved aggregate view/data product.
3. Test RLS, view permissions, client query paths và tenant isolation.
4. Review cached credentials, session pooling và scheduled jobs.
5. Thêm privilege drift monitoring và periodic access review.
6. Ghi rõ exposure risk, actual access evidence và limitations; không gọi mọi khách đã bị truy cập nếu chưa có chứng cứ.

### 29.2. Sự cố B — API trả email cũ sau khi khách hàng sửa

**Tình huống:** User thay email ở primary nhưng API đọc từ replica delayed. Hệ thống có nguy cơ sử dụng thông tin cũ để liên lạc sai recipient.

1. Tạm route các read paths nhạy cảm sang primary hoặc deny stale reads theo approved policy.
2. Xác định commit/source version, required consistency và replay state.
3. Kiểm tra client/API cache, background jobs và các send operations đã dùng email cũ.
4. Đánh giá khả năng dữ liệu cũ đã gửi tới người nhận sai; không suy từ lag đơn thuần.
5. Kiểm tra watermark/fence design, không dùng sleep như guarantee.
6. Sửa freshness gate/read-your-writes logic và build negative tests.
7. Test khi primary timeout, replica lag, failover và user sửa liên tiếp.
8. Ghi evidence và owner, tránh log old/new raw emails trong incident.

### 29.3. Sự cố C — Replica vùng cloud chưa duyệt chứa dữ liệu cá nhân

1. Xác minh replica identity, source, region, replication scope và business classes.
2. Hạn khả năng truy cập/replication theo incident approval, cân nhắc availability/DR impact.
3. Không tự xóa dữ liệu có legal hold/retention obligation.
4. Kiểm tra snapshots, backups, monitoring data, support access và cross-region copies.
5. Đánh giá transfer/legal/contract requirements với authority.
6. Thiết kế kiến trúc được phép: relocate, stop copy, sanitized subscriber hoặc xử lý theo policy.
7. Xác minh deletion/decommission với scope và evidence cụ thể.
8. Cập nhật IaC/policy guard ngăn tự tạo replica vùng chưa duyệt.

### 29.4. Sự cố D — Restore từ snapshot làm tái xuất dữ liệu đã xóa

1. Cách ly restore environment; không mở SQL/export API cho người dùng.
2. Lấy current data-correction/deletion/hold/authorization ledger từ nguồn tin cậy.
3. Xác định snapshot source version/time và tập dữ liệu cũ liên quan.
4. Áp current decisions theo thứ tự phù hợp; không phá hold.
5. Kiểm tra các bản cùng lineage trong cache, ETL, BI, search/AI và background jobs.
6. Chạy negative read tests với actor đúng quyền và replica replay/freshness tests.
7. Không coi query 0 rows bởi một role thiếu quyền là deletion verified.
8. Reopen chỉ khi đáp ứng approved restore gate; lưu owner, evidence, limitations và DR follow-up.

### 29.5. Sự cố E — Failover làm BI kết nối vào writer mới với quyền rộng

1. Xác định actual primary/read endpoints sau promotion.
2. Hạn các BI/export jobs đang dùng credentials/role có quyền không phù hợp.
3. Review effective grants, RLS, view-owner/definer semantics, authentication và network.
4. Kiểm tra connection pools/proxies/DNS TTL và failover automation.
5. Test query routes qua synthetic cross-tenant cases và field allowlists.
6. Sửa IaC, workload roles, failover hooks và monitoring topology.
7. Kiểm tra audit/events để xác định có mutations hoặc raw exports không, không suy đoán.
8. Chỉ đưa workload lại vận hành sau security signoff theo policy.

### 29.6. Sự cố F — AI/ETL copy raw support notes từ replica

1. Dừng hoặc restrict pipeline truyền raw data ngoài purpose khi có quyền.
2. Lập lineage: replica → staging → warehouse/notebook → embeddings → provider/logs.
3. Xác định data class/record/tenant scope và recipients thực.
4. Đánh giá legal/contract/vendor processing theo thẩm quyền.
5. Tạo source-side projection/allowlisted fields và purpose-bound feature contract.
6. Xử lý raw staging, experiments, backups, provider copies theo deletion/retention policy.
7. Không hứa provider/model đã quên dữ liệu từ việc xóa một local file.
8. Thêm tests cho new fields, PII in prompts, cross-tenant retrieval và feature store cleanup.

### 29.7. Sự cố G — Verification tuyên bố đã xóa nhưng query chạy sai role

1. Dừng phát hành deletion certificate có scope bị ảnh hưởng.
2. Kiểm tra identity, grants/RLS, tenant context, query plan và source version của verifier.
3. Xác định tại sao query trả 0: thật sự không có data, hay thiếu quyền/RLS/lag?
4. Dùng approved independent verification method với quyền và scope phù hợp.
5. Đối chiếu primary, replica replay và downstream stores.
6. Sửa evidence schema: actor, policy, source version, method, timestamp, limitations.
7. Reissue corrected claim nếu có căn cứ, giữ provenance của claim cũ.
8. Thêm regression tests cho RLS-denied/404/empty query scenarios.

### 29.8. Mẫu closure có trách nhiệm

> **Đã giảm quyền reporting role, kiểm tra quyền effective trên primary và replica trong vùng A, xác minh API tenant isolation trên test scope. Replica snapshot ở vùng B và dữ liệu tại BI vendor vẫn đang được review. Không có kết luận chắc chắn về việc tải dữ liệu ngoài scope nếu audit không đủ. Incident status: PARTIAL_WITH_OWNER_AND_REVIEW.**

Tránh kết luận kiểu “đã an toàn hoàn toàn” khi snapshot/vendor/copies còn UNKNOWN.

## 30. Case study: replica PostgreSQL của hệ thống đặt lịch đa tenant

**Kiến trúc giả định:** Spring Boot, PostgreSQL primary và một physical standby, Redis, Kafka/CDC, data warehouse, BI, support SaaS, object backups, AI/RAG search và notification vendor.

Dữ liệu được phân loại nội bộ theo những nhãn ví dụ:

~~~text
appointments(
    appointment_id,
    tenant_id,
    customer_ref,
    appointment_start_at,
    status,
    contact_email,
    phone_number,
    free_text_notes
)

appointment_events(
    event_id,
    tenant_id,
    appointment_id,
    event_type,
    occurred_at,
    available_at
)

support_tickets(
    ticket_id,
    tenant_id,
    customer_ref,
    description,
    attachment_ref,
    status
)
~~~

### 30.1. Kiến trúc ban đầu có điểm yếu

- Physical replica chứa đầy đủ ba bảng.
- BI account **report_readonly** có SELECT cả raw appointments và support_tickets.
- Dịch vụ Spring Boot chuyển mọi GET sang replica, kể cả ngay sau user sửa email.
- Tenant filtering chỉ có ở controller, các ETL queries riêng không có filter.
- Support ticket notes chứa email nhưng được gắn nhãn “technical logs”.
- Một backup snapshot từ replica được khôi phục ở môi trường test.
- Analytics export CSV chứa customerRef và contact_email.
- Data owner chưa biết BI vendor giữ file ở region nào.
- Mức replication lag thay đổi khi batch updates nặng.

### 30.2. Bước 1 — Mục đích trước topology

| Consumer | Mục đích được xem xét | Thực sự cần data gì? |
|---|---|---|
| Booking UI | Hiển thị lịch cho user có quyền | Approved booking summary và record scope |
| Reporting BI | Tổng số lịch theo tháng | Month/status/count, group-size safeguards |
| Support team | Xử lý case được giao | Case-specific fields đã review |
| Notification worker | Gửi email theo current contact | Authorized current email, không cần full BI export |
| Monitoring | Theo dõi replica health | WAL/lag/role metadata, không business rows |
| AI/RAG | Truy xuất tài liệu được phép | Source ACL, approved context, không raw all notes |

### 30.3. Bước 2 — Phân quyền database và output

- API dùng role đọc hạn, chỉ query approved fields và verified tenant/record scope.
- BI dùng aggregate view/data product thay vì raw tables.
- Monitoring dùng identity riêng có quyền metadata.
- ETL chỉ có approved source projection, external recipient contract.
- Không dùng role table owner, superuser hoặc BYPASSRLS cho general app read.
- Test view/RLS/current_user semantics đúng phiên bản PostgreSQL.
- Redis/search caches tách tenant và có invalidation khi correction/deletion.
- Credentials và database access được review theo workload thay vì theo người đã tạo replica.

### 30.4. Bước 3 — Tối thiểu hóa tại nguồn

Một monthly report chỉ cần:

~~~sql
SELECT
    DATE_TRUNC('month', appointment_start_at) AS report_month,
    status,
    COUNT(*) AS appointment_count
FROM appointments
WHERE tenant_id = :verified_tenant_id
  AND appointment_start_at >= :from_time
  AND appointment_start_at < :to_time
GROUP BY DATE_TRUNC('month', appointment_start_at), status;
~~~

Đây là query minh họa, **chưa tự bảo vệ row scope vượt tenant hoặc small-group inference**. Backend/DB policy phải enforce actor/record scope, và nếu BI role có direct arbitrary SQL thì không chỉ tin WHERE tham số.

### 30.5. Bước 4 — Correctness ngay sau sửa dữ liệu

Giả sử user vừa thay contact email. Nền tảng:

1. Commit thay đổi ở primary.
2. Tạo current source/version barrier có semantics được kiểm tra.
3. Notification worker đọc authoritative contact theo quyền.
4. Booking UI dùng primary/read-after-apply nếu cần read-your-writes.
5. Replica reporting có thể chấp nhận bounded staleness cho aggregate nếu approved.
6. API không chuyển fallback sang stale replica khi primary lỗi nếu policy cấm.
7. Monitor replay lag, endpoint actual target và outcome.
8. Test với WAL replay intentionally delayed trong test fixture.

### 30.6. Bước 5 — Xóa và restore

Khi một khách yêu cầu xử lý dữ liệu theo policy:

1. Data owner xác định purpose/retention/hold scope.
2. Source mutation thực thi qua trusted authority.
3. Replica freshness guard chặn đọc cũ khi policy đòi current state.
4. ETL, BI, Redis, RAG, provider và exports được rà theo lineage.
5. Snapshots/WAL/backup theo lifecycle được duyệt, không tự xoá bừa.
6. Restore test áp current deletion/correction ledger trước mở API.
7. Evidence per-sink ghi VERIFIED_FOR_SCOPE, PARTIAL hoặc UNKNOWN.
8. Không tuyên bố model/backup đã xóa toàn bộ vì primary DELETE xong.

### 30.7. Bước 6 — Khi mở replica ở region mới

- Kiểm tra region/transfer/contract authority.
- Có snapshot và KMS policy phù hợp classification không?
- Roles, network, support access và DB endpoint có được review không?
- Consumer nào thực sự cần đọc tại region này?
- Có thể dùng curated aggregate thay vì physical raw copy không?
- Failover/promote sẽ thay privileges/data lifecycle ra sao?
- IaC policy và monitoring phát hiện replica mới thế nào?
- Nếu không đáp ứng, không tự cho raw physical replica vào region chỉ vì latency.

### 30.8. Trạng thái đúng của một báo cáo an toàn

~~~json
{
  "scopeRef": "booking-reader-demo-review",
  "primaryRoleReview": "VERIFIED_FOR_TESTED_ROLES",
  "replicaReadPathReview": "VERIFIED_FOR_TESTED_QUERIES",
  "tenantIsolation": "PASSED_SYNTHETIC_TESTS",
  "sourceCorrectionFreshnessGate": "PASSED_STAGED_LAG_TEST",
  "reportingDataProjection": "APPROVED_AGGREGATE_ONLY",
  "snapshotAndRestoreEvidence": "PARTIAL",
  "biVendorCopies": "UNKNOWN_PENDING_VENDOR_OWNER",
  "overallStatus": "PARTIAL",
  "limitations": [
    "No claim of physical erasure for all WAL or snapshots",
    "No direct assessment of every external recipient copy"
  ]
}
~~~

### 30.9. Giá trị của cải tiến

Thiết kế tốt không nhất thiết “xóa read replica”. Nó **giới hạn lý do, nơi và quyền đọc**, chọn consistency theo purpose, giảm raw fields rời DB, có correction/deletion lineage và dừng ở trạng thái trung thực khi evidence chưa đầy đủ.

## 31. KPI và trách nhiệm quản trị Read replica exposure

| Chỉ số | Ý nghĩa | Không nên kết luận |
|---|---|---|
| Replica inventory coverage | Có bao nhiêu replicas/regions được biết | Zero unknown không bảo đảm discovery đầy đủ |
| Unapproved region count | Replica ngoài vùng được duyệt | Không đánh giá luật bằng tên region đơn lẻ |
| Public/reachable endpoints | Bề mặt mạng | Private không thay RBAC |
| Raw-table SELECT privileges | Roles có thể đọc PII trực tiếp | SQL permissions không phải toàn bộ exposure |
| Privilege drift events | GRANT/RLS/role thay đổi | Không quy kết hành vi xấu tự động |
| App roles with BYPASSRLS | Rủi ro bypass tenant policy | Owner/definer cũng cần xét |
| Workload identity coverage | Per-service credentials | Tên role riêng vẫn có thể quá rộng |
| Tenant isolation negative tests | RLS/join/API có chặn chéo tenant | Test một client không kiểm mọi path |
| Field minimization coverage | Query/projection chỉ lấy cần thiết | Physical copy vẫn raw |
| Replica LSN replay delay | Freshness/operational health | Không chứng minh policy event applied |
| Sensitive read primary-fallback count | Đường an toàn khi lag | Cao có thể chỉ do design cần consistency |
| Stale sensitive read incidents | Rủi ro với correction/deletion | Không chỉ đo average lag |
| Read-your-writes pass rate | Consistency đáp ứng contract | Test phải đúng transaction semantics |
| Unbounded reporting exports | Bulk-read risk | Không đồng nhất volume với intent |
| Query/raw PII log exposure | Observability minimization | Metric cũng có retention |
| Replica role/snapshot access review | IAM/DB permission đầy đủ | Review trên giấy chưa là enforcement |
| Backup/restore reappearance tests | Current decisions sau restore | Không chứng minh physical erasure |
| WAL/slot retention anomalies | Extended copy lifetime/operational risk | Không tự xóa slot để tối ưu dashboard |
| Downstream correction propagation | BI/cache/AI cập nhật kịp policy | Replica healthy chưa đủ |
| Unknown copy/recipient backlog | Khoảng trống data map | Đếm 0 có thể do thiếu quan sát |
| Failover security test coverage | Promotion không thay phạm vi quyền | Pass sandbox không tự pass production |
| Curated reporting adoption | Giảm raw SELECT cho BI | Count có thể lộ nhóm nhỏ |
| Vendor/region approval freshness | Mục đích/vùng còn hợp lệ | Approval cũ không vĩnh viễn |
| Unowned replicas | Không có người chịu trách nhiệm | Owner phải gắn authority thực |

### 31.1. Phân trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Data owner | Định mục đích/field/record scope và retention |
| Database/platform team | Topology, network, roles, lag, backups, failover |
| Application team | Tenant authorization, safe queries, routing/freshness |
| Analytics/BI owner | Report projection, export, recipient copy lifecycle |
| Security | Effective permissions, RLS bypass, egress, incident |
| Privacy/legal/records | Nghĩa vụ xử lý/chia sẻ/giữ dữ liệu theo bối cảnh |
| Cloud/vendor owner | Region, processor/subprocessor, snapshots, agreements |
| SRE/DR | Monitoring, failover, restore guard, incident exercises |
| AI/Search team | Derived features/index/prompt copies, deletion lineage |
| QA | Negative multi-tenant tests, lag/restore/role regression |
| Auditor | Kiểm tra scope/evidence, không tự phê duyệt raw access |

### 31.2. Review triggers

Thực hiện review khi thêm replica/region, đổi reader role, grant/RLS/view, ORM query, consumer/connector, schema/field label, data purpose, backup/restore, failover/promotion, API egress, vendor, cloud IAM policy hoặc khi phát hiện bulk read bất thường.

### 31.3. Không tối ưu lag bằng cách nới lỏng quyền

Một yêu cầu dashboard phải nhanh không cho phép chuyển sang role có SELECT toàn bộ. Performance tuning, indexed aggregate hoặc curated data product có thể là phương án thay thế; quyết định cần data owner và security review theo scope.

## 32. Những sai lầm phổ biến với read replica

1. **Gọi database read-only là database an toàn** mà không xét SELECT bulk.
2. **Tạo replica mới mà không có data owner/phân loại/purpose.**
3. **Chỉ ghi chú replica phục vụ BI, không inventory bảng raw được copy.**
4. **Tin DNS tên “reader” nghĩa là luôn ở chế độ read-only.**
5. **Không đánh giá quyền sau failover/promotion.**
6. **Đặt replica ở region khác chỉ để giảm latency, không review data transfer.**
7. **Kết nối DB qua mạng nội bộ nhưng cấp shared read-all credential.**
8. **Không xem inherited grants, PUBLIC, owner hoặc BYPASSRLS.**
9. **Tin RLS sẽ hoạt động nếu role hiện tại là superuser.**
10. **Tin current_setting tenant từ untrusted SQL client là căn cứ quyền.**
11. **Quên reset tenant context giữa các pooled connections.**
12. **Cho rằng WHERE tenant_id của API kiểm soát mọi ad-hoc SQL clients.**
13. **Làm view aggregate nhưng role vẫn SELECT raw table.**
14. **Coi security_barrier view là tự áp quyền tenant của caller.**
15. **Không review view-owner/security-definer behavior.**
16. **Đánh dấu application readOnly transaction là field/row access control.**
17. **Mở reporting role cho analyst nhưng không hạn export/volume.**
18. **Để BI dùng SELECT * từ bảng khách hàng.**
19. **Không xử lý trường mới phát sinh sau source schema change.**
20. **Chỉ đánh giá top-level columns, bỏ JSONB/free text/attachments.**
21. **Tin masking ở UI bảo đảm SQL replica query đã mask.**
22. **Gắn classification thấp hơn cho replica chỉ vì không được ghi.**
23. **Coi hash/pseudonym tự nhiên là anonymous.**
24. **Không xem small-group disclosure trong aggregate report.**
25. **Không phân biệt source storage content với view/query output.**
26. **Đặt raw physical replica ở vùng không được duyệt rồi chỉ sửa GRANT.**
27. **Không kiểm soát replication credentials và WAL stream.**
28. **Không theo dõi WAL archives/replication slots/retention.**
29. **Cho rằng pg_last_xact_replay_timestamp cũ luôn là replica lag.**
30. **Cho rằng lag=0 bảo đảm mọi policy/BI/cache/vendor đã cập nhật.**
31. **Dùng WAL LSN lấy trước COMMIT làm fence đáng tin tuyệt đối.**
32. **Dùng sleep vài giây thay read-after-write consistency.**
33. **Sau UPDATE/DELETE nhạy cảm vẫn đọc replica cũ không có gate.**
34. **Khi primary lỗi thì tự động dùng stale replica để đảm bảo availability.**
35. **Đọc authorization từ một replica không bảo đảm freshness.**
36. **Không test một user bị revoke quyền giữa request và job execution.**
37. **Không kiểm tra source/replica read behavior khi failover.**
38. **Không đánh giá snapshots và backups từ replica.**
39. **Clone replica production vào dev/test rồi gọi dữ liệu “test”.**
40. **Cho rằng xóa replica cũng xóa mọi snapshot và WAL.**
41. **Đọc 0 rows từ một role bị RLS chặn và tuyên bố data erased.**
42. **Không phân biệt per-replica verified với all-copies deleted.**
43. **Không xử lý cache/ETL/BI/search/AI derived data sau source deletion.**
44. **Dùng API/export từ replica với approval cũ cho mục đích mới.**
45. **Truyền raw PII từ replica sang external model provider ngoài scope.**
46. **Log SQL literals, email hoặc full query results vào observability.**
47. **Dùng superuser role cho monitoring vì tiện.**
48. **Không theo dõi role drift khi emergency GRANT.**
49. **Chỉ test một replica rồi khẳng định mọi reader endpoints được bảo vệ.**
50. **Gộp availability, performance và privacy compliance thành một KPI xanh.**

## 33. Bài tập thực hành: kiểm soát Read replica exposure

**Đề bài:** Một doanh nghiệp có primary PostgreSQL, hai physical read replicas (một nội vùng, một ngoài vùng), ứng dụng Spring Boot đa tenant, BI/analytics, Redis, Kafka, object backups và AI/RAG. Một reporting user có SELECT rộng, các API GET mặc định đọc replica, một số người dùng vừa sửa/xóa thông tin liên hệ, và analytics đang lưu CSV chứa email ở object storage. Hãy thiết kế lại mà không tự đặt thời gian retention hoặc lag threshold chung.

### Nhiệm vụ 1 — Định nghĩa và topology

Giải thích primary, physical/logical replica, curated analytics store, cache và backup. Vẽ Mermaid với đường dữ liệu, người đọc, vùng lưu, snapshots và downstream sinks.

### Nhiệm vụ 2 — Data classification

Liệt kê tables/fields nhạy cảm có thể tồn trong physical replica. Gán data owner, classification, purpose và các recipient cần thiết. Giải thích vì sao replica chỉ-đọc vẫn chứa raw PII.

### Nhiệm vụ 3 — Read user threat model

Một credential reporting_reader có SELECT toàn bộ booking customers. Nêu khác biệt giữa read privilege, export capability và authorized business use. Thiết kế ma trận role với effective privileges.

### Nhiệm vụ 4 — Tenant isolation

Thiết kế authorization path theo principal, tenant/record scope, column projection và database roles/RLS. Test việc user tenant A truy vấn tenant B, connection pool reuse và arbitrary SQL bỏ WHERE.

### Nhiệm vụ 5 — RLS caveat

Giải thích RLS bypass của superuser/role có BYPASSRLS/table owner và vai trò FORCE ROW LEVEL SECURITY. Nêu vì sao custom session variable không tự là bảo đảm khi SQL client không đáng tin.

### Nhiệm vụ 6 — View và dữ liệu thực trên disk

Tạo reporting aggregate view chỉ trả day/status/count. Nêu vì sao view không ngăn physical replica chứa raw table và không tự kiểm tenant khi role có thể bỏ điều kiện.

### Nhiệm vụ 7 — Data minimization

Nếu BI chỉ cần count theo tháng, viết query source-side projection. So sánh việc xuất full CSV rồi drop contact_email với việc không materialize raw fields ngay từ đầu.

### Nhiệm vụ 8 — Freshness contract

Định nghĩa các use cases: dashboard daily, GET ngay sau sửa email, kiểm quyền sau revoke, export nhạy cảm và deletion verification. Chỉ rõ trường hợp bounded staleness được phép và trường hợp cần authoritative read.

### Nhiệm vụ 9 — Lag metrics

Sử dụng các truy vấn pg_stat_replication/pg_last_wal_replay_lsn để minh họa health. Giải thích tại sao pg_last_xact_replay_timestamp có thể “cũ” khi primary idle và vì sao time lag không chứng minh particular deletion event đã apply.

### Nhiệm vụ 10 — Version fence

Thiết kế source commit/version watermark và freshness gate. Tạo test cho việc lấy LSN trước COMMIT, replica delay, primary timeout và read fallback; không dùng sleep cố định làm guarantee.

### Nhiệm vụ 11 — Spring Boot

Viết skeleton service có PermissionGate, ReplicaFreshnessGate, primary/replica repositories và SafeBookingSummary DTO. Không chuyển CustomerDTO chứa raw notes/email cho reporting khi không cần.

### Nhiệm vụ 12 — Replication credentials

Thiết kế database roles riêng cho API, reporting, monitoring và replication. Nêu kiểm soát secret, TLS, inherited grants, direct SQL và role rotation.

### Nhiệm vụ 13 — Cross-region governance

Replica ngoài vùng mới tạo có đầy đủ raw contacts. Xác định approval/contract/data transfer review, cloud support, snapshot/KMS, recipient và lựa chọn curated data product thay raw physical replica khi cần.

### Nhiệm vụ 14 — Failover runbook

Giả lập standby được promote. Viết checklist kiểm writer/read endpoint, topology, role/RLS, source authority, connection pools, current deletion decisions và export jobs trước khi reopen.

### Nhiệm vụ 15 — Backup và restore

Khôi phục replica từ snapshot trước khi dữ liệu bị xóa. Thiết kế sandbox restore, current deletion ledger replay, negative tests và nguyên tắc không tự phá dữ liệu đang có nghĩa vụ giữ.

### Nhiệm vụ 16 — CDC/analytics/AI

Vẽ lineage replica → ETL → BI CSV → feature store/RAG → vendor. Nêu cách ngăn raw PII thừa, bảo vệ DLQ/log và xử lý correction/deletion trong các sinks.

### Nhiệm vụ 17 — Policy YAML

Viết policy có purpose-bound readers, data classes, source/replica inventory, region restrictions, effective grants, consistency, encryption, backup/retention, failover, evidence và review triggers.

### Nhiệm vụ 18 — Security tests

Chọn ít nhất 25 tests từ 100 tình huống, bắt buộc có cross-tenant, RLS bypass, view owner, schema drift, lag after delete, read-your-writes, old snapshot, failover role drift, BI raw export và no-PII audit.

### Nhiệm vụ 19 — Incident communication

Viết một thông báo về reporting role over-privileged: quyền đã giảm, copy nào đã điều tra, có/không có evidence download, những vùng/vendor nào còn UNKNOWN. Không tuyên bố tất cả khách đã bị lộ hoặc không có sự cố nếu thiếu dữ liệu chứng minh.

### Nhiệm vụ 20 — KPI và owner

Đề xuất metric về replica inventory, effective SELECT privileges, lag/replay, stale sensitive reads, region approval, restore reappearance, raw fields in ETL và unknown downstream copies. Gán người chịu trách nhiệm thực thi và phê duyệt.

### Nhiệm vụ 21 — Kiểm tra một lựa chọn “không dùng replica”

Với dashboard chỉ cần monthly aggregate, so sánh phương án primary aggregate API, materialized/reporting data product đã giảm trường hoặc physical replica toàn bộ. Đánh giá business utility, risk, retention và copies.

### Hướng dẫn chấm bài

| Tiêu chí | Điều cần có |
|---|---|
| Scope | Đúng primary/replica/copies và mục đích |
| Classification | Không hạ nhãn replica vì readonly |
| Authorization | Workload role + tenant/row/field controls |
| RLS | Nêu role bypass, session context và view-owner limitations |
| Minimization | Aggregate/projection trước materialization |
| Consistency | Freshness contract và post-commit guarantees |
| Lifecycle | Source correction/delete, WAL, backup, restore |
| Downstream | BI/cache/search/AI/vendor copy inventory |
| Audit | Metadata tối thiểu, không raw PII |
| Tests | Negative cross-tenant, lag/failover/restore regression |
| Claims | VERIFIED_FOR_SCOPE vs PARTIAL/UNKNOWN |
| Business decision | Có cân nhắc giải pháp không tạo raw replica mới |

## 34. Checklist nghiệm thu Read replica exposure

### 34.1. Inventory, purpose và classification

- [ ] Mọi reader endpoint/standby/subscriber có source, owner và approved purpose.
- [ ] Phân biệt physical, logical, managed reader, curated store, cache và backup.
- [ ] Inventory gồm source tables/schemas, raw fields, classification, metadata và derivatives.
- [ ] Physical replica không bị xem là sanitized chỉ vì readonly.
- [ ] Region, network, cloud vendor/support và subprocessors được review.
- [ ] Replica/snapshot mới tạo kích hoạt data transfer/permission review.
- [ ] Không nhân raw PII sang vùng không được duyệt để chỉ tối ưu latency.
- [ ] Data owner và technical owner có trách nhiệm rõ.
- [ ] Recipient/analytics/AI use cases được liệt kê theo scope.

### 34.2. Database access và tenant isolation

- [ ] Per-workload identities, không chia sẻ generic read-all credential.
- [ ] Database roles/grants được kiểm theo effective privileges và inheritance.
- [ ] Không có app reader role dùng superuser/BYPASSRLS vô lý.
- [ ] Table-owner/RLS FORCE behavior được review theo version.
- [ ] RLS policy được test với actual DB login role và views/functions.
- [ ] Không dựa vào client-supplied tenant hoặc custom GUC có thể giả để cấp quyền.
- [ ] Connection pool tenant context không rò giữa requests/jobs.
- [ ] Tenant/record/field authorization được enforce server-side và ở DB khi thích hợp.
- [ ] Không dùng application readOnly transaction làm authorization.
- [ ] Reporting role không có raw SELECT ngoài purpose.
- [ ] View projection không bị bypass bởi quyền raw underlying table.
- [ ] Security-barrier/view-owner semantics được hiểu và kiểm thử.
- [ ] Ad-hoc SQL access và exports có chính sách riêng.
- [ ] Negative tests cross-tenant/cross-record chạy ở primary và replica theo scope.

### 34.3. Network, replication và consistency

- [ ] Reader endpoints nằm trong network được phê duyệt, không public sai policy.
- [ ] Transport TLS, server identity, storage encryption và keys được review.
- [ ] Replication credential tách khỏi business reader role.
- [ ] WAL/replication slot/log/archive lifecycle có owner và retention.
- [ ] Lag metrics dùng đúng receive/replay/LSN semantics.
- [ ] Không đánh giá idle-primary replay timestamp thành lag mặc định.
- [ ] Có consistency policy theo từng use case, không một threshold chung.
- [ ] Read-after-write và permission-revoke paths không tự dùng stale replica.
- [ ] Sensitive reads có primary/verified-replay/fail-closed gate.
- [ ] Watermark/commit fence được kiểm chứng, không dùng pre-commit LSN vô điều kiện.
- [ ] Primary failure không tự làm ứng dụng bỏ security/freshness constraints.
- [ ] DNS/proxy/DataSource routing được test đúng destinations.
- [ ] Failover/promotion kích hoạt revalidation role/RLS/ACL/topology.

### 34.4. Minimization, lifecycle và downstream

- [ ] SQL/reporting dùng field projection; không full-table dump khi không cần.
- [ ] JSON/free text/attachments được xét classification và hidden PII.
- [ ] Aggregate outputs được review small-group/linkability khi cần.
- [ ] BI/ETL/CSV export và vendor copies có purpose/recipient policy.
- [ ] Cache và materialized views có TTL/invalidation và owner.
- [ ] Feature stores, search/RAG embeddings và prompts có lineage.
- [ ] Source correction/deletion decisions được propagate theo approved workflow.
- [ ] Legal hold và retention-only chặn destructive operations sai.
- [ ] Replica replay được kiểm tra trước khi phục vụ sensitive stale reads.
- [ ] Backup/snapshot có ownership, access, encryption và retention.
- [ ] Restore áp current deletion/authorization ledger trước reopen.
- [ ] Test/staging dùng synthetic data khi có thể, không clone raw production tùy tiện.
- [ ] Decommission replica không tự coi snapshots/WAL/vendor copies đã xóa.
- [ ] Không gọi SELECT 0 rows do RLS là physical deletion verified.

### 34.5. Audit, testing và governance

- [ ] Audit lưu role/use-case/scope/version/decision metadata phù hợp.
- [ ] Không log raw SQL bound PII, result rows, tokens hoặc full exports.
- [ ] Có cảnh báo public endpoint, privilege drift, raw bulk reads và lag anomalies.
- [ ] Có owner cho UNKNOWN/PARTIAL/failed downstream outcomes.
- [ ] Unit tests kiểm purpose, scope, projection và routing.
- [ ] DB integration tests kiểm actual role/RLS/view semantics.
- [ ] Replication tests kiểm post-commit freshness và stale data behavior.
- [ ] Chaos/failover tests không làm bypass authorization.
- [ ] Backup restore tests không phục hồi data cũ trái purpose.
- [ ] Downstream BI/ETL/AI cleanup/reappearance tests có coverage.
- [ ] Test PASS ở sandbox được mô tả đúng scope, không nâng thành production global.
- [ ] Incident runbooks có containment, evidence, remediation và review.
- [ ] DBA/platform, data owner, security, privacy và QA có trách nhiệm rõ.
- [ ] Review lại khi có replica, role, schema, region, consumer, vendor hoặc retention policy mới.
- [ ] QA chuyên môn và yêu cầu pháp lý/hợp đồng thực tế được kiểm tra ở bước review riêng.

**Ghi nhớ:** *Read replica exposure* không chỉ là vấn đề có ai được ghi vào standby hay không. **Read-only vẫn có thể chứa và cho SELECT toàn bộ PII**, đặc biệt khi replica là bản sao vật lý. Để giảm phơi lộ, phải quản **classification, approved purpose, per-workload database roles, RLS/tenant isolation, field projection, private networking, credentials, replication lag và source correction/deletion semantics**. Một API chạy readOnly hoặc một reporting view đẹp không thay được kiểm tra **effective privileges và actual data at rest**. Khi dùng read replica cho truy vấn nhạy cảm, **freshness phải được chứng minh theo use case**, không giả định từ một biểu đồ lag. Và vì snapshot, WAL, ETL, BI, cache, RAG, vendor và restore còn có thể giữ bản dữ liệu khác, kết luận phải gắn với **phạm vi, người có quyền, phương pháp kiểm chứng và giới hạn**; nếu chưa đủ bằng chứng, **PARTIAL/UNKNOWN** là trạng thái có trách nhiệm hơn tuyên bố an toàn hoặc xóa sạch tuyệt đối.
