# Database audit: ghi nhận, đối chiếu và điều tra hành vi truy cập dữ liệu trong phòng ngừa injection

> **Chương:** Database layer  
> **Bài học:** Database audit  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Nội dung liên hệ SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt **database audit** với query log thông thường, transaction log/WAL, change data capture (CDC), application audit và metrics.
2. Xác định **ai, làm gì, trên tài nguyên nào, khi nào, từ đâu, kết quả ra sao** cần được chứng minh sau sự cố SQL injection, NoSQL injection hoặc lạm dụng quyền truy cập.
3. Thiết kế taxonomy sự kiện cho **authentication, authorization, schema/role changes, truy cập dữ liệu nhạy cảm, ghi dữ liệu, truy vấn rủi ro, audit-policy changes và lỗi kiểm soát**.
4. Thiết lập liên kết giữa **principal từ ứng dụng**, **database login/service account**, **request/trace ID**, **transaction ID** và **tenant/resource scope**, đồng thời nhận ra trường nào có thể bị giả mạo.
5. Hiểu lựa chọn và giới hạn của PostgreSQL logging/pgAudit/triggers, SQL Server Audit, MySQL auditing, Oracle Unified Auditing và MongoDB auditing theo phiên bản/edition.
6. Thiết kế thu thập, chuyển tiếp, bảo vệ và lưu trữ audit records **không thể bị ứng dụng thường xuyên sửa/xóa tùy ý**.
7. Kiểm soát rò rỉ PII/secrets/parameter values trong log, cân bằng độ bao phủ với hiệu năng, chi phí và nghĩa vụ lưu giữ.
8. Viết kiểm thử positive/negative, kiểm chứng **evidence thực tế** khi có hoặc không có sự kiện, kể cả trường hợp rollback, connection pool, batch jobs và lỗi pipeline.
9. Áp dụng audit như một **detective control** trong chiến lược defense-in-depth, không nhầm với kỹ thuật ngăn injection tại source.

## 1. Database audit là gì?

**Database audit** là việc ghi nhận có chủ đích những hoạt động liên quan hệ quản trị dữ liệu nhằm hỗ trợ **truy vết, phát hiện bất thường, điều tra và kiểm chứng việc tuân thủ**.

Một audit record có thể trả lời:

- Hệ thống hay danh tính nào gửi yêu cầu?
- Kết nối bằng database role/user nào?
- Có thao tác đọc, cập nhật, xóa, thay đổi schema hay quyền nào?
- Đối tượng liên quan là bảng, collection, row/resource hoặc role nào?
- Thao tác được thực hiện lúc nào và kết quả thành công/thất bại ra sao?
- Yêu cầu nào, tenant nào và transaction nào liên quan?
- Bằng chứng này có được bảo vệ khỏi sửa/xóa ngoài ý định không?

Ví dụ nghiệp vụ:

```text
Một dịch vụ hỗ trợ chỉ được đọc hóa đơn của đúng khách hàng.
Sau một lỗi kiểm tra quyền, xuất hiện nhiều truy vấn hóa đơn khác tenant.
Database audit giúp điều tra: DB role nào thực hiện truy vấn, khi nào,
trên bảng nào, có bao nhiêu hoạt động bất thường, và yêu cầu ứng dụng
nào có thể tương quan với chúng.
```

Audit **không khẳng định chắc chắn người cuối đã truy cập** nếu mọi request đều dùng một tài khoản DB chung và log không có correlation đáng tin. Thiết kế audit phải nói rõ **điều biết được** và **điều không thể suy ra từ dữ liệu hiện có**.

## 2. Vai trò trong Injection Prevention

Một hệ thống chống injection tốt cần các lớp:

```text
Untrusted input
      |
      v
Schema / type / authorization
      |
      v
Parameterized SQL / safe query builder
      |
      v
Least-privilege database role
      |
      v
Database engine / row security / constraints
      |
      v
Audit events + monitoring + investigation
```

**Preventive controls** gồm parameter binding, allowlist identifiers, cố định cấu trúc truy vấn, least privilege và policy kiểm soát tài nguyên. **Database audit** chủ yếu là một **detective và forensic control**: quan sát điều đã xảy ra, kiểm chứng policy được thực thi và tạo dấu vết khi một kiểm soát khác bị vượt qua.

Ví dụ: nếu ứng dụng vô tình ghép `ORDER BY` từ query parameter thành SQL syntax, audit có thể cho thấy loại truy vấn hoặc database permission failures tăng đột biến. Nhưng audit **không làm cho chuỗi SQL ghép động trở nên an toàn**. Cần sửa query construction tận gốc.

Ngoài SQL injection, database audit còn giúp điều tra NoSQL operator injection, misuse của stored procedures, mass assignment, nested authorization errors, exfiltration qua quyền SELECT hợp lệ nhưng sai phạm vi và thay đổi quyền bất thường.

## 3. Không đánh đồng audit với logging nói chung

| Cơ chế | Mục đích chính | Giới hạn thường gặp |
|---|---|---|
| **Database audit** | Truy vết hành động/quyền/đối tượng phục vụ điều tra | Phải định nghĩa scope, cấu hình, chuyển tiếp, retention |
| **Application log** | Lỗi, luồng nghiệp vụ, request/trace correlation | App bị xâm nhập có thể bỏ hoặc sửa log |
| **General/statement query log** | Quan sát SQL/requests được xử lý | Có thể rất ồn, chứa dữ liệu nhạy cảm, không đầy đủ actor business |
| **Error log** | Database/runtime faults | Chỉ ghi lỗi; truy vấn nguy hiểm thành công có thể không xuất hiện |
| **WAL/transaction log** | Khôi phục, tính nhất quán, replication | Không phải hồ sơ đầy đủ về đọc dữ liệu và ai đã đọc |
| **Binlog/redo/CDC** | Sao chép hoặc theo dõi thay đổi dữ liệu | Thường không bao quát SELECT/failed attempts hoặc principal cuối |
| **Metrics** | Thống kê tỷ lệ/latency/volume | Không tự đủ dữ kiện forensic cho một request |
| **Row-change audit table** | Lưu trước/sau của những field thay đổi | Thường không ghi SELECT; có thể rollback cùng transaction |

**WAL không phải database audit log.** Một giao dịch chỉ đọc dữ liệu nhạy cảm có thể không tạo record row change mà hệ thống CDC nắm được. Ngược lại, audit statement có thể không ghi chính xác row values đã trả về.

## 4. Mô hình ranh giới tin cậy

```text
End user / external client
          |
          v
API gateway / auth / session
          |
          v
Application service
  - user/tenant principal
  - request ID
  - validated action
          |
          v
Connection pool (shared DB role)
          |
          v
Database
  - session identity
  - SQL command / object
  - statement/transaction metadata
          |
          +---------------------+
          |                     |
          v                     v
DB audit/statement logs     App security events
          |                     |
          +----------+----------+
                     |
                     v
         Trusted ingest / correlation
                     |
                     v
          Protected audit storage
                     |
                     v
          Alerting / investigation
```

Có hai danh tính cần phân biệt:

1. **End-user/business principal**, được ứng dụng xác thực và phân quyền.
2. **Database principal**, chẳng hạn `orders_api_rw` hoặc `reporting_ro`, thực hiện truy vấn qua connection pool.

Database thường chỉ nhìn thấy database principal và SQL/context được truyền xuống. Nếu ứng dụng đặt `app.user_id` vào session metadata, giá trị đó hữu ích để tương quan **nhưng không tự có giá trị xác thực độc lập** khi cùng database role có thể tự đặt metadata.

Một báo cáo điều tra cần chỉ rõ: database quan sát trực tiếp trường nào, application khẳng định trường nào và bằng chứng nào có integrity độc lập.

## 5. Xác định mục tiêu kiểm toán trước khi bật logging

Trả lời năm câu hỏi:

1. **Tài sản quan trọng?** Customer PII, payment metadata, secrets, bảng phân quyền, dữ liệu đa tenant, schema và credentials.
2. **Hành vi cần nhận biết?** SELECT nhạy cảm, export hàng loạt, DDL, privilege changes, failed access, login bất thường, sửa hồ sơ audit.
3. **Ai là actor?** User, service account, operator, migration job, DBA, automation, provider.
4. **Cần truy vết tới mức nào?** Database object, statement class, statement identifier, transaction, record ID, affected row count, request ID.
5. **Làm gì khi có sự kiện?** Alert, investigation, revoke credentials, stop job, kiểm chứng blast radius, lưu evidence.

Một bảng audit “ghi tất cả mọi thứ” có thể tạo quá tải, lộ dữ liệu và khiến security team không phân biệt tín hiệu quan trọng. Một bảng audit “chỉ ghi lỗi ứng dụng” có thể bỏ qua toàn bộ thao tác sai đã thành công.

**Audit policy là sản phẩm của threat model, quyền truy cập và khả năng điều tra**, không chỉ một tham số logging.

## 6. Taxonomy sự kiện đề xuất

| Nhóm | Sự kiện ví dụ | Lý do |
|---|---|---|
| Authentication | DB login thành công/thất bại, certificate/auth config changes | Nhận biết credential misuse |
| Authorization | Access denied, policy violation, role changes | Tìm đường vượt quyền |
| Read operations | SELECT nhạy cảm, bulk exports | Điều tra truy cập dữ liệu |
| Write operations | UPDATE/DELETE/INSERT trên bảng quan trọng | Theo dõi thay đổi |
| Privilege management | GRANT/REVOKE, role memberships | Phát hiện privilege escalation |
| Schema changes | CREATE/ALTER/DROP, security policy changes | Nhận diện thay đổi cấu trúc |
| Stored procedures | EXECUTE trên thủ tục đặc quyền | Kiểm tra function call surface |
| Data access policy | RLS policy change, encryption setting, network controls | Theo dõi security posture |
| Audit configuration | Disable/modify audit settings, retention/pipeline changes | Phát hiện audit evasion |
| Infrastructure | Backup, restore, snapshot export, key rotation | Các đường truy cập dữ liệu khác |
| Incident signals | Query anomaly, unusual result volume, denied statements | Kích hoạt triage |
| Workflow | Tenant-wide export approved/rejected | Tương quan business intent |

Hệ quản trị khác nhau hỗ trợ các loại events và mức độ chi tiết khác nhau. Không được nói mọi database sẽ tự log row-level reads, affected rows hoặc true end user.

## 7. Cấu trúc một audit event chuẩn hóa

Một sự kiện do pipeline trung tâm chuẩn hóa có thể có:

```json
{
  "eventType": "db.data_access",
  "eventVersion": 1,
  "occurredAt": "2026-11-30T08:00:00Z",
  "observedAt": "2026-11-30T08:00:01Z",
  "environment": "production",
  "service": "orders-api",
  "databaseSystem": "postgresql",
  "dbPrincipal": "orders_api_rw",
  "action": "SELECT",
  "object": {
    "database": "commerce",
    "schema": "app",
    "relation": "orders"
  },
  "outcome": "success",
  "requestId": "server-generated-opaque-id",
  "traceId": "server-generated-trace-id",
  "tenantScope": "tenant-token",
  "statementFingerprint": "query-shape-token",
  "collectorSource": "db-server-log",
  "collectorEventId": "source-sequence-token"
}
```

Đây là **schema tham khảo do hệ thống chuẩn hóa**, không phải payload mặc định của PostgreSQL/pgAudit hay sản phẩm cụ thể.

Mỗi field cần có **provenance**:

- `dbPrincipal` và action/object có thể đến từ DB log theo cấu hình.
- `requestId`/`tenantScope` có thể do application cung cấp, mức tin cậy khác.
- `statementFingerprint` có thể do một bộ chuẩn hóa tin cậy sinh, không được tin từ caller.
- `outcome` phải định nghĩa “thành công” là parse/permission/statement success hay transaction commit.
- `observedAt` là thời điểm collector nhìn thấy, có thể khác `occurredAt`.
- `collectorEventId` hỗ trợ dedup, nhưng có thể không đại diện một thứ tự toàn cục.

Không lưu payload raw, số thẻ, mật khẩu hoặc secrets chỉ để làm audit “chi tiết hơn”.

## 8. Event nào là bằng chứng, event nào chỉ là tín hiệu?

Các loại dữ liệu audit có mức chứng minh khác nhau:

| Dữ liệu | Có thể chứng minh | Không tự chứng minh |
|---|---|---|
| DB statement SELECT | Một statement được DB quan sát theo policy | Những row cụ thể đã được app/client nhận |
| Permission denied | DB từ chối thao tác được ghi | Không có thao tác khác thành công |
| DB role change | Thay đổi role/privilege được quan sát | Ai là người dùng cuối nếu role dùng chung |
| App request ID | Tương quan với request log | ID đó không thể bị giả nếu nhận từ header client |
| Row trigger event | Một row-change được ghi trong transaction thành công | Không có failed UPDATE hoặc SELECT |
| CDC record | Một thay đổi đã được phản ánh trong change stream | Đầy đủ mọi attempt hay read |
| SIEM alert | Điều kiện detection được thỏa | Một vụ tấn công đã được xác nhận |
| Object storage integrity proof | Dữ liệu audit không đổi so với checkpoint/trust root | Sự kiện bị thiếu từ đầu không tồn tại |

**Audit là evidence có phạm vi**, không phải camera toàn năng. Một kết luận forensic đáng tin cần đối chiếu nhiều nguồn và ghi rõ gaps.

## 9. Audit scope theo mức độ nhạy cảm

Không phải mọi query đều cần cùng độ chi tiết.

Ví dụ policy:

- **Mức cao:** bảng users/roles, payment references, credentials metadata, tenant mapping, bulk export, DDL, GRANT/REVOKE, audit configuration. Theo dõi với mức độ cao và bảo vệ log nghiêm ngặt.
- **Mức vừa:** CRUD các bảng nghiệp vụ quan trọng, stored procedures được phép chạy rộng, cross-tenant access checks; có sampling/aggregation khi phù hợp với yêu cầu forensic.
- **Mức thấp:** health checks, reads của catalog công khai, metadata rỗng và hệ thống test; ưu tiên metrics.
- **Ngoại lệ cần ghi rõ:** migration/backup/admin jobs có lịch trình, quyền và danh tính riêng, không đơn giản tắt audit cho mọi admin.

Khi có nghĩa vụ chứng minh mọi truy cập một nhóm dữ liệu, **sampling có thể không đáp ứng yêu cầu**. Phải lựa chọn scope dựa trên threat model, nhu cầu pháp lý/hợp đồng và hiệu năng, đồng thời ghi rõ phần không được bao phủ.

## 10. Tương quan actor: user, service và database

Một request có thể đi qua nhiều lớp:

```text
User U-42, tenant T-7
      |
      v
API action: GET /invoices/INV-99
      |
      v
Service: billing-api
      |
      v
Pool connection: db user=billing_ro
      |
      v
SELECT ... WHERE id = $1 AND tenant_id = $2
```

Để điều tra, cần kết hợp:

- Principal đã được authentication middleware xác minh.
- Tenant context thực sự được authorization service quyết định.
- Request/trace ID **server-generated**.
- Database role/connection identity.
- Statement fingerprint hoặc object access.
- DB transaction/statement timestamps.
- Authorization decision và policy version.

**Không tin `X-Request-ID` từ Internet như bằng chứng duy nhất**. Nếu chấp nhận header để liên kết tracing, ghi nguồn và dùng ID server-generated độc lập cho security correlation.

Một connection pool thường dùng chung DB role cho rất nhiều users. Đừng ghi “database login = U-42” khi thực tế DB chỉ biết `billing_ro`.

## 11. Session metadata và nguy cơ giả mạo

Một ứng dụng PostgreSQL có thể đặt request context vào transaction:

```sql
BEGIN;
SET LOCAL app.request_id = 'srv-req-7d3e';
SET LOCAL app.tenant_id = 'tenant-7';
SELECT id, status
FROM app.orders
WHERE tenant_id = $1 AND id = $2;
COMMIT;
```

Ở đây `$1` và `$2` tượng trưng **bind parameters do driver truyền riêng**; đây là ví dụ SQL minh họa, không phải một query string chứa literal `$1` bị nối từ request.

Cần phân biệt:

1. `SET LOCAL` giới hạn giá trị trong transaction, giảm rò rỉ context giữa các requests qua connection pool.
2. `app.request_id` là custom setting; một session có quyền đặt setting có thể tự thay đổi nó.
3. **Không xem `app.tenant_id` là authority của Row-Level Security nếu caller không đáng tin và có thể tự `SET` tùy ý.** Kiến trúc RLS phải kiểm soát danh tính, truy cập DB trực tiếp và cách gán session context.
4. Dùng parameterized queries cho dữ liệu nghiệp vụ; đừng nối text `request_id` vào câu `SET LOCAL` từ client.
5. Kiểm tra transaction cleanup trên success/rollback/cancellation.
6. Nếu pooler dùng transaction pooling, session state outside transaction không đáng tin như connection-local state thông thường.

Custom session metadata là **correlation hint** hữu ích, không tự biến thành danh tính được DB chứng nhận.

## 12. Prepared statements có audit được không?

**Có thể**, nhưng chi tiết event phụ thuộc database, log settings, driver và cơ chế audit.

Với:

```sql
SELECT id, total
FROM app.orders
WHERE tenant_id = $1 AND customer_id = $2;
```

nên ưu tiên audit về **statement shape/fingerprint**, database object, role, thời gian, outcome và quyền — không nhất thiết lưu toàn bộ bind values.

**Đừng bật log parameter values mặc định chỉ để “tìm SQL injection”.** Bind values có thể chứa passwords, session tokens, PII, free-text messages hoặc payload nhạy cảm. Một log statement với placeholders và một log chứa bind values có rủi ro bảo mật khác nhau.

Một số hệ quản trị có thể log query text kèm literals khi ứng dụng vẫn dùng SQL string concatenation. Khi đó redaction cần được thực hiện an toàn và không làm mất evidence quan trọng. Tuy nhiên, **redaction sau khi ghi raw SQL vào kho log khác đã là quá muộn đối với kho đó**.

## 13. SQL injection có thể biểu hiện thế nào trong audit?

Những dấu hiệu **có thể** liên quan injection:

- Tăng đột biến lỗi SQL syntax từ một endpoint.
- Nhiều truy vấn có hình dạng khác baseline do input ảnh hưởng cấu trúc SQL.
- Một service role xuất hiện câu `UNION`/DDL/DML ngoài tập queries đã duyệt.
- Truy cập bảng hệ thống/metadata từ role thông thường.
- Nhiều permission denied liên tục trên các bảng không thuộc workflow.
- Tăng đột biến query fanout, result volumes hoặc export actions.
- Khác biệt bất thường giữa user/API action và DB objects accessed.
- Stored procedure thực thi dynamic SQL ngoài intent.
- DB role được đổi privilege hoặc một connection truy cập dữ liệu khác tenant.

**Không kết luận chỉ vì có chữ `UNION`, quote, semicolon hoặc comment marker trong một SQL text.** Chúng có thể xuất hiện trong queries hợp lệ, dữ liệu văn bản, migration hoặc operation của DBA.

Audit hỗ trợ **bằng chứng hành vi**, còn phân loại có injection hay không cần code review, query construction analysis, request correlation và xác minh quyền.

## 14. Detection dựa trên query fingerprint

Một cách giảm nhiễu là nhóm câu SQL theo **cấu trúc đã chuẩn hóa**, thay vì tạo một rule tìm các chuỗi tấn công trong raw payload.

Ví dụ application có các query families:

```text
billing.list_by_tenant
billing.detail_by_id
billing.update_status
billing.count_pending
```

Một detection có thể theo dõi:

1. Query fingerprints thuộc tập được deploy/chấp thuận.
2. DB object types và role permissions.
3. Query families theo service/endpoint.
4. Tần suất và cardinality thay đổi theo baseline.
5. Row counts/latency khi engine/driver cung cấp và logging policy cho phép.
6. Thao tác bất thường như DDL hoặc cross-schema reads.
7. Những queries mới xuất hiện sau release hoặc config change.

**Fingerprint là khái niệm/thuật toán cần định nghĩa rõ**: có thể bị collision, chuẩn hóa literals/identifiers khác nhau và không luôn tương đương một truy vấn an toàn. Một query injection có thể nằm cùng một nhóm fingerprint với query hợp lệ nếu normalization quá thô.

Một query mới cũng có thể do **release hợp lệ**; detection phải phân biệt thay đổi dự kiến với hành vi bất thường.

## 15. Bẫy của rule “phát hiện chuỗi SQL injection”

Một rule kiểu:

```text
Alert nếu log có dấu nháy đơn hoặc chuỗi UNION SELECT
```

thường có nhiều false positives và false negatives:

- App có thể log text từ user dưới dạng dữ liệu, không phải SQL syntax.
- SQL hợp lệ có `UNION` hoặc literals.
- Queries được parameterize vẫn có query syntax phức tạp.
- App có thể xây SQL sai theo cách không có các chuỗi phổ biến.
- Một số DB logs cắt/truncate statement text.
- Encodings/normalization/proxy làm chuỗi hiện ra khác.
- Query fingerprint có thể giống nhau dù authorization khác nhau.

Ưu tiên kết hợp:

- Prepared-statement compliance.
- Static/code review cho dynamic SQL construction.
- Privilege/RLS checks.
- Role-object-action anomaly detection.
- Correlation với authorization failures.
- Query family baseline và giới hạn về kết quả/truy cập.

**Audit detection là lớp bổ sung; không nên tạo một “SQL injection WAF” chỉ dựa trên log text.**

## 16. Audit về hành vi bị từ chối cũng quan trọng

Một attempted operation bị từ chối có thể là dấu hiệu reconnaissance hoặc một ứng dụng cấu hình sai.

Cần quan sát:

- Authentication failure.
- Permission denied.
- RLS violations theo khả năng được lộ qua hệ thống.
- Attempts to access unknown relations/collections.
- Repeated malformed statements nếu engine log.
- Invalid role switching/privilege changes.
- Repeated attempts to disable logging/audit.

Tuy nhiên, **lỗi 403 ở API không tương đương database permission denied**. Một ứng dụng authorize request và reject trước khi tạo query có thể chỉ ghi application security event, không có DB statement event tương ứng. Đó là **hành vi tốt**, không phải “audit bị thiếu”.

Thiết kế điều tra cần liên kết cả **application-level deny** và **database-level reject**, với nguồn chứng cứ được mô tả trung thực.

## 17. Audit SELECT khác với audit UPDATE/DELETE

Một `AFTER UPDATE` trigger trên bảng có thể lưu:

```text
order_id=42
old_status=pending
new_status=paid
occurred_at=...
```

Nhưng **row trigger không bao quát SELECT** — việc đọc dữ liệu không kích hoạt DML row triggers thông thường.

Nếu threat model có “user đọc trộm dữ liệu khác tenant”, audit cần khả năng theo dõi **read access** ở database engine/query/statement layer và authorization logic của ứng dụng, chứ không thể chỉ dùng change-history table.

Ngược lại, statement-level audit của `UPDATE` có thể không chứng minh từng giá trị cột trước/sau. Nếu cần **bằng chứng thay đổi field cụ thể**, dùng row-change audit với chính sách bảo mật/retention riêng và lưu tối thiểu dữ liệu cần thiết.

Không có một giải pháp audit duy nhất trả lời tất cả câu hỏi về **đọc, ghi, quyền và lịch sử giá trị**.

## 18. PostgreSQL: các nguồn dữ liệu audit liên quan

PostgreSQL có nhiều cơ chế có thể phục vụ các mục tiêu khác nhau:

- Server logs với thông tin connection/disconnection, statements, duration/errors theo settings.
- `log_statement` cho các lớp SQL statement theo cấu hình.
- `log_min_duration_statement` cho các statements vượt latency threshold.
- `log_line_prefix`/structured logging formats để có timestamp, PID, DB user, database, application name và correlation fields theo khả năng.
- `pgAudit` extension để có session/object audit logging theo nhóm hành động, khi được cài đặt và cấu hình thích hợp.
- Trigger tables cho thay đổi row/field quan trọng.
- WAL/logical decoding/CDC cho replication/change streams, không thay session/query audit.
- Catalog/monitoring views như `pg_stat_activity` hoặc thống kê query, không phải immutable forensic history.

**Tính năng nào đã khả dụng còn tùy version, quyền, deployment và nhà cung cấp managed PostgreSQL.** Không giả định mọi managed service cho phép mọi extension hoặc custom logging option.

## 19. PostgreSQL: logging configuration minh họa

Một số tham số PostgreSQL liên quan:

```text
log_connections = on
log_disconnections = on
log_statement = 'ddl'
log_min_duration_statement = '500ms'
log_line_prefix = '%m [%p] %u@%d %a '
```

Đây là **ví dụ cấu hình để thảo luận**, không phải baseline bắt buộc cho mọi production:

- `log_statement='ddl'` ghi một số DDL, không bao phủ SELECT/DML thông thường.
- `log_min_duration_statement` lấy mẫu những queries chậm theo threshold, **không phải audit tất cả truy vấn**.
- `log_line_prefix` mang thông tin session/process, không tự có verified end-user principal.
- Logging statement text có thể chứa literals hoặc thông tin nhạy cảm.
- Logs có thể bị rotate, truncate, mất hoặc bị actor có quyền sửa nếu không chuyển tiếp ra nơi bảo vệ.
- Quyền bật/tắt và tác động hiệu năng phụ thuộc quyền/quy trình vận hành.

Nếu chính sách yêu cầu “mọi truy cập bảng nhạy cảm”, một cấu hình chỉ dựa vào latency threshold **không đáp ứng yêu cầu**.

## 20. PostgreSQL pgAudit: phạm vi và cấu hình

`pgAudit` là một extension phổ biến bổ sung logging phục vụ kiểm toán vào PostgreSQL khi được build/cài và cấu hình đúng với phiên bản. Nó có thể giúp ghi nhận nhóm hành động như **READ, WRITE, FUNCTION, ROLE, DDL, MISC** tùy phiên bản/cấu hình.

Minh họa (cần xác minh version và policy trước triển khai):

```text
# postgresql.conf / managed-service parameter set (minh họa)
shared_preload_libraries = 'pgaudit'
pgaudit.log = 'write,ddl,role'
pgaudit.log_parameter = off
```

Một triển khai thường cần:

1. Extension binary có sẵn và tương thích server.
2. Cấu hình `shared_preload_libraries` phù hợp; thay đổi thường cần **restart**.
3. `CREATE EXTENSION pgaudit;` được thực hiện trong database liên quan, với quyền phù hợp, theo hướng dẫn của extension/version.
4. Chọn nhóm events theo threat model, không bật tất cả blindly.
5. Xác định nơi PostgreSQL server log đi tới và ai có quyền truy cập.
6. Kiểm tra captured fields, events bị bỏ qua, statement truncation và performance.
7. Chuyển tiếp log ra collector được bảo vệ; retention và quyền đọc riêng.

**Không coi `pgAudit` là “trình ngăn SQL injection”.** Nó là một công cụ quan sát; parameterized queries và least privilege vẫn là phòng vệ chính.

## 21. pgAudit và việc ghi bind parameters

Đối với dữ liệu nhạy cảm, cấu hình logging parameter values cần được xem là quyết định security/privacy riêng.

Tại sao?

- Query bind values có thể chứa email, số điện thoại, token, mã xác thực hoặc nội dung người dùng.
- Một người đọc log có thể không được phép xem toàn bộ data trong database.
- Log thường được chuyển tới nhiều dịch vụ/agents; mỗi bản sao tăng bề mặt lộ.
- Một parameter rất dài có thể tăng storage và làm khó điều tra.
- Redaction từ phía application có thể không ảnh hưởng raw logs của DB.

Mẫu audit an toàn hơn thường ưu tiên **query class, object, outcome, database principal, request/transaction correlation** và lưu *giá trị tối thiểu* khi thực sự cần cho điều tra được ủy quyền.

Tùy version, pgAudit và PostgreSQL có options về parameter logging; phải xác minh tên/tác dụng theo bản chạy. **Không suy rằng đặt một tham số trong file cấu hình là đủ nếu extension chưa được load hoặc setting chưa có hiệu lực**.

## 22. PostgreSQL: row-change audit dùng trigger có giới hạn

Một case cụ thể: cần theo dõi thay đổi `status` của đơn hàng; không cần lưu toàn bộ customer PII.

Giả sử đã có:

```sql
-- Ví dụ bảng nghiệp vụ hiện hữu (không phải migration bắt buộc).
-- app.orders(id bigint PRIMARY KEY, status text NOT NULL, ...)
```

Một bảng audit riêng:

```sql
CREATE SCHEMA IF NOT EXISTS audit;

CREATE TABLE audit.order_status_events (
    event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id bigint NOT NULL,
    old_status text,
    new_status text,
    occurred_at timestamptz NOT NULL
        DEFAULT clock_timestamp(),
    db_session_user name NOT NULL,
    request_id text,
    tx_id bigint NOT NULL
);
```

Giữ schema `audit`, bảng audit và migration quyền thuộc **role quản trị/migration tin cậy**; application role không được tùy ý `UPDATE`/`DELETE` các audit records.

Ví dụ này **chỉ ghi một số field đã lựa chọn**. Nếu sản phẩm cần theo dõi dữ liệu nhạy cảm khác, phải xét legal basis, masking, encryption và retention trước khi mở rộng.

## 23. PostgreSQL: function/trigger ghi thay đổi status

Ví dụ dành cho DBA/repository migration được review:

```sql
CREATE OR REPLACE FUNCTION audit.record_order_status()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, audit
AS $$
BEGIN
    INSERT INTO audit.order_status_events (
        order_id,
        old_status,
        new_status,
        occurred_at,
        db_session_user,
        request_id,
        tx_id
    ) VALUES (
        OLD.id,
        OLD.status,
        NEW.status,
        clock_timestamp(),
        session_user,
        current_setting('app.request_id', true),
        txid_current()
    );

    RETURN NEW;
END;
$$;

CREATE TRIGGER audit_order_status_change
AFTER UPDATE OF status ON app.orders
FOR EACH ROW
WHEN (OLD.status IS DISTINCT FROM NEW.status)
EXECUTE FUNCTION audit.record_order_status();
```

Điểm quan trọng:

- `AFTER UPDATE OF status` theo dõi các statements cập nhật cột status; `WHEN` bỏ qua trường hợp old/new giống nhau trong phạm vi trigger này.
- `SECURITY DEFINER` chỉ dùng khi cần ghi vào audit schema mà application role không có quyền INSERT; **owner của function phải là role tin cậy có đặc quyền tối thiểu**, không superuser nếu không cần.
- `search_path` được cố định nhằm giảm nguy cơ gọi objects bị shadow; table reference có schema rõ.
- `session_user` là session database identity, không phải business user cuối.
- `current_setting('app.request_id', true)` là correlation hint và có thể bị app/session có quyền đặt giả mạo.
- `txid_current()` giúp tương quan transaction trong PostgreSQL; không phải event ID toàn cục hoặc commit marker.
- Function/trigger này là **minh họa**, cần áp quyền EXECUTE/DDL, ownership, migrations, test và overhead trong môi trường thật.

Nếu business logic update status gián tiếp qua một trigger khác mà cột không xuất hiện trong SET list, semantics `UPDATE OF status` có thể không bao phủ mọi ý định. Review kỹ các đường thay đổi dữ liệu.

## 24. Hạn chế của row-trigger audit

Một row trigger:

- Chỉ ghi được những DML và object/column mà trigger được gắn.
- Không ghi SELECT.
- Thường chạy **trong cùng database transaction** với thao tác nghiệp vụ.
- Audit row có thể **rollback** cùng transaction; failed/aborted attempts không còn trong bảng audit.
- Người có quyền đủ cao có thể disable trigger, đổi function, sửa audit table hoặc can thiệp dữ liệu.
- Bulk updates có thể tạo rất nhiều audit rows, tăng latency/storage/locking.
- Một trigger `SECURITY DEFINER` viết không an toàn lại tạo bề mặt privilege escalation.
- Nếu trigger lỗi, ghi dữ liệu nghiệp vụ có thể cũng thất bại; cần định nghĩa fail behavior.
- Logical replication, maintenance pathways, trigger settings và các hoạt động DBA có thể có hành vi đặc thù.
- Audit table trong cùng database không phải kho evidence độc lập khi database bị kiểm soát toàn phần.

**Không quảng cáo một audit table có trigger là “immutable log toàn hệ thống”.** Đây là change history có phạm vi, cần bổ sung database statement/audit logging và collector độc lập.

## 25. Ghi nhận rollback và attempts

Vì row audit trigger thường chung transaction, giả sử:

```text
BEGIN
  UPDATE order.status
  trigger INSERT audit event
  business validation FAIL
ROLLBACK
```

Cả row change và row audit event đều bị rollback. Điều này hợp lý cho **lịch sử các thay đổi đã commit**, nhưng không trả lời câu hỏi “đã có attempts bị từ chối nào?”.

Nếu cần attempts:

- Ghi **application security event** khi request bị từ chối, với metadata an toàn và độ tin cậy phù hợp.
- Dùng database audit/statement/error logs cho các thao tác DB đã chạy và thất bại, theo khả năng engine.
- Chuyển event ra pipeline độc lập với transaction nghiệp vụ khi yêu cầu forensic.
- Phân biệt trạng thái `attempted`, `statement_success`, `committed`, `rolled_back` theo evidence có thật.
- Tránh tạo một transaction ngoại để tự ghi log trong cùng request nếu mô hình tính nhất quán và quyền chưa được thiết kế kỹ.
- Kiểm tra retry/idempotency để không đếm cùng một attempt nhiều lần thành nhiều incidents.

**Một audit entry vắng mặt trong bảng transaction-bound không có nghĩa chưa từng có request hoặc truy vấn.**

## 26. SQL Server Audit: nhóm audit server và database

Microsoft SQL Server có cơ chế **SQL Server Audit** để tạo audit destination và chọn hành động/nhóm hành động cần kiểm toán qua **server audit specification** và **database audit specification**, theo edition/version và deployment.

Ý tưởng cấu hình:

```text
1. DBA tạo SQL Server Audit trỏ đến destination được bảo vệ.
2. Tạo audit specification cho login/role/permission events
   và các database actions trên object nhạy cảm.
3. Enable audit và specification theo quy trình change control.
4. Xác nhận audit events thật, quyền đọc log và failure action.
5. Chuyển/đọc records bằng phương tiện kiểm soát truy cập.
```

Ví dụ các đối tượng/phân quyền quan trọng có thể cần theo dõi là `SELECT` trên bảng nhạy cảm, `INSERT`/`UPDATE`/`DELETE`, `EXECUTE` trên stored procedures và privilege modifications. Cú pháp cụ thể, nhóm action và destination constraints cần kiểm chứng trong **documentation đúng SQL Server version/edition** trước khi dùng migration production.

**SQL Server Audit không đồng nghĩa SQL Server transaction log, Change Tracking, CDC hay Extended Events**. Các công cụ có mục tiêu, retention và khả năng liên kết actor khác nhau; có thể kết hợp chứ không thay thế lẫn nhau.

## 27. MySQL/MariaDB: audit plugin và log phải phân biệt

Trong hệ sinh thái MySQL/MariaDB, khả năng **audit** phụ thuộc distribution, edition, version và nhà cung cấp managed database.

Cần phân biệt:

- **MySQL Enterprise Audit**: tính năng/plug-in audit trong các môi trường được cấp quyền phù hợp.
- **MariaDB Server Audit Plugin** và các cơ chế riêng tương ứng.
- **Cloud/managed database audit facilities** theo provider.
- **General query log / slow query log**: phục vụ giám sát/diagnostics nhưng chưa chắc có cấu trúc kiểm toán hoặc retention như một audit service.
- **Binary log**: dùng cho replication/recovery/change stream, không tự cung cấp mọi SELECT và actor business.
- **Performance Schema**: thống kê/quan sát nội bộ, không tự là kho audit bất biến.

Với một môi trường cụ thể, hỏi:

1. Có audit plugin nào thực sự được hỗ trợ/cấp phép?
2. Có thể ghi loại statement nào và outcome ra sao?
3. Có bao gồm parameters/literals/secrets không?
4. Log chuyển về đâu, quyền đọc/ghi/disable thuộc ai?
5. Có bắt kịp read-only replicas/failover không?
6. Có bản ghi cho DDL/GRANT/REVOKE và truy vấn nhạy cảm không?
7. Có retention/rotation/protection phù hợp không?

Không viết “bật binary log là đủ database audit” vì nó không đáp ứng nhiều yêu cầu điều tra truy cập đọc.

## 28. Oracle Unified Auditing

Trong Oracle Database, **Unified Auditing** hỗ trợ chính sách audit cho những nhóm hành động/privileges/object access nhất định, với cách cấu hình và phạm vi phụ thuộc version/deployment.

Các câu hỏi thiết kế:

- Những **unified audit policies** nào được enable?
- Có giám sát thay đổi quyền, DDL, logon/logoff, truy cập bảng nhạy cảm và admin operations không?
- Có phân biệt database user, proxy/application user và session identifier đáng tin không?
- Có ghi quá nhiều SQL text/bind values hoặc dữ liệu nhạy cảm không?
- Ai đọc/export/purge audit records và có cơ chế bảo vệ độc lập không?
- Kết quả theo audit policy được định nghĩa là statement attempt, success/failure hay transaction outcome?
- Có thống nhất giữa primary/standby và cơ chế database-as-a-service không?

Một số chế độ/phiên bản lịch sử có khác biệt giữa auditing truyền thống và unified audit. **Không copy một script cài audit Oracle cũ sang môi trường mới nếu chưa kiểm tra compatibility**, quyền DBA và sự thay đổi của audit subsystem.

Trong điều tra, kết hợp audit policies với application authorization events và dữ liệu monitoring; không mặc định một bản ghi audit SELECT cho biết những row nào được trả tới client.

## 29. MongoDB auditing và NoSQL-specific controls

MongoDB có cơ chế auditing trong những **edition/hosting offerings hỗ trợ**; khả năng, cấu hình và event types cần xác minh theo MongoDB Server/Atlas version và kế hoạch triển khai.

Các hành vi đáng quan sát:

- Authentication/authorization events.
- Thay đổi users, roles và privileges.
- Thao tác thay đổi cấu hình security.
- Những data-access operations được audit policy bao phủ.
- Những hoạt động đọc/xuất dữ liệu bất thường theo telemetry của dịch vụ.
- Thao tác với collections vượt business permission.

**NoSQL operator injection** xảy ra khi caller kiểm soát cấu trúc query/filter, không chỉ values. Ví dụ anti-pattern:

```javascript
// Không an toàn nếu req.body.filter do user chọn toàn bộ cấu trúc.
const results = await db.collection("orders")
  .find(req.body.filter)
  .toArray();
```

Một thiết kế tốt giữ operator keys trong mã:

```javascript
const filter = {
  tenantId: verifiedTenantId,
  status: validatedStatus
};

const results = await db.collection("orders")
  .find(filter, { projection: { _id: 1, status: 1 } })
  .limit(100)
  .toArray();
```

Audit có thể giúp phát hiện query shapes/capabilities bất thường, nhưng **schema allowlist, server-owned operators, authorization và limits** mới là lớp phòng vệ trước khi truy vấn.

Không giả định MongoDB auditing tự liên kết mọi thao tác với user cuối nếu application dùng chung database account.

## 30. Managed/cloud databases: audit coverage không tự đồng nhất

Với database quản lý bởi cloud provider, người vận hành có thể có nhiều nguồn:

```text
Application logs
        |
        v
Managed DB query/audit facility
        |
        v
Cloud control-plane audit
        |
        v
Cloud object storage / log service
```

**Control-plane audit** có thể ghi việc tạo cluster, thay firewall rules, restore snapshot, rotate key hoặc thay cấu hình. Nó **không tự thay data-plane audit** ghi truy vấn SELECT/UPDATE trong DB.

Cần lập coverage matrix:

| Hành vi | App logs | DB audit | Cloud control plane | Backup/access logs |
|---|---|---|---|---|
| Một user được API cho xem đơn | Thường có nếu app ghi | DB role/query nếu bật | Thường không | Không |
| GRANT/REVOKE trong DB | Có thể thiếu | Có thể audit | Tùy provider | Không |
| Thay firewall/security group | Có thể thiếu | Không phải mọi DB log | Thường là nguồn chính | Không |
| Tạo snapshot/export | App có thể thiếu | Tùy engine | Có thể quan sát | Storage logs tùy cấu hình |
| DBA đọc dữ liệu trực tiếp | Không đi qua app | Cần DB audit/read policy | Không đủ chi tiết | Không |
| Mất hoặc tắt log pipeline | Có thể phát hiện health | Tùy DB | Có thể ghi thay đổi config | Theo pipeline |

Khi failover/scale replicas/upgrade service, xác minh **policy audit được kế thừa và collector vẫn nhận records**. Không suy rằng vì một dashboard có tên “Audit” thì mọi nguồn đã được bật.

## 31. Stored procedures, functions và dynamic SQL

Stored procedure đôi khi được xem là “an toàn vì truy vấn ở database”, nhưng có thể tự dựng SQL động bằng string concatenation.

Ví dụ cần review:

```sql
-- Ví dụ khái niệm, không dùng trong production:
-- EXECUTE 'SELECT ... ORDER BY ' || caller_selected_column
```

Khi audit, có thể thấy:

- Application gọi một function/procedure cố định.
- Function chạy một hoặc nhiều statements nội bộ.
- Quyền trên các tables có thể đến từ execution context/definer.
- Truy vấn nội bộ có thể dùng dynamic identifiers hoặc schema resolution.
- Log chỉ thấy top-level call hoặc statement internals tùy engine/config.

Phòng vệ:

1. Với data values, parameter binding.
2. Với dynamic column/table/order identifiers, **strict server-owned allowlist**.
3. Tránh đưa raw client SQL source vào stored procedure.
4. Quyền EXECUTE tối thiểu và definer rights có kiểm soát.
5. Audit DDL/permission/EXECUTE và những objects quan trọng theo khả năng.
6. Regression tests khi thay procedure definition hoặc database role grants.

**Một event “EXECUTE procedure thành công” không chứng minh mọi dynamic SQL bên trong đều an toàn.** Cần phân tích code/procedure và quyền database.

## 32. SELECT và dữ liệu bị lộ: audit gì để không log quá mức?

Giả sử cần phát hiện đọc dữ liệu khách hàng quá rộng. Có thể cần:

- Statement/query fingerprint.
- Tên relation/collection.
- DB principal/service.
- Request ID đã được tạo bởi backend.
- Tenant scope theo context tin cậy.
- Số lượng rows được trả khi telemetry/API có dữ liệu.
- Số bytes/records của **business export job**.
- Authorization decision từ application.
- Result destination/object storage key ID (không log signed URL/token).

**Không nhất thiết phải log toàn bộ các rows đã SELECT**. Việc ghi mọi kết quả sẽ nhân đôi kho PII và có thể tạo một đường exfiltration mới qua hệ thống log.

Để xác nhận có rò rỉ dữ liệu thật hay không, phối hợp:

- DB audit: hoạt động theo role/object.
- Application/service access events: user/action/response size.
- Egress/provider logs: truyền dữ liệu ra đâu.
- Business export/attachment logs: file nào đã được tạo.
- Snapshots/retention evidence cho giai đoạn điều tra.

Nhận định về mức độ lộ dữ liệu phải dựa trên evidence có thật, không ước lượng tùy ý từ số statements.

## 33. Least privilege cho database roles và audit system

Ví dụ phân lớp database roles:

```text
orders_api_ro       SELECT subset tables/views
orders_api_rw       SELECT/INSERT/UPDATE subset tables
reports_export_ro   restricted read-only export views
migration_role      DDL under change control
audit_collector     access to audit collection/stream
audit_admin         configure and protect audit policies
```

Chính sách:

- Application role không được `CREATE EXTENSION`, `ALTER ROLE`, `DROP TABLE`, `DISABLE TRIGGER` nếu không cần.
- Không dùng admin/root/superuser account cho HTTP request handling.
- Read-only role vẫn có thể **đọc trộm** nhiều dữ liệu nếu quyền quá rộng.
- Audit tables/log destinations không writable/deleteable bởi application user thông thường.
- Audit policy changes cần approval/tách nhiệm vụ.
- Role cho backup/export phải có scoped permissions và lịch hoạt động rõ.
- Service accounts được rotate credentials và giám sát auth failures.
- Nếu có row-level security, kiểm tra role bypass capabilities và policy ownership.

**Least privilege giúp giảm blast radius của injection; audit giúp phát hiện việc quyền được dùng sai hoặc bị thay đổi.** Hai cơ chế bổ trợ nhau.

## 34. Row-Level Security (RLS) và thông tin audit

Một DB có row-level security có thể giảm rủi ro cross-tenant access. Nhưng:

- Chính sách RLS chỉ hiệu lực đối với roles/tables và cách truy vấn được cấu hình.
- Một số role/privilege có thể bypass RLS tùy engine.
- Application session variables tự đặt không tự là identity đáng tin.
- Truy vấn dùng role có quyền rộng có thể vô hiệu hóa mục tiêu isolation.
- Một SELECT bị RLS lọc tới không row thường **không tạo “permission denied” event**; nó có thể hoàn thành thành công với kết quả rỗng.
- Audit SELECT statement không tự cho biết những row đã bị filter hoặc đã trả.

Do đó:

1. Kiểm chứng RLS với role và connection pool thực.
2. Test user/tenant boundaries ở application và database.
3. Audit policy/role changes, đặc biệt `BYPASSRLS`-like capabilities theo DB engine.
4. Ghi authorization decision ở app khi cần forensic.
5. Tách business tenant identity khỏi string caller có thể tùy ý đặt.
6. Có regression tests cho import/jobs/DB admin và đường đọc bypass API.

**Không dùng số lượng permission denied bằng 0 làm bằng chứng không có cross-tenant data exposure.**

## 35. Bảo vệ tính toàn vẹn của evidence

Một kẻ có quyền truy cập vào database có thể cố:

- Xóa hoặc sửa audit table.
- Disable trigger hoặc audit policy.
- Thay log destination.
- Rotate/truncate log nhanh bất thường.
- Dừng collector.
- Xóa dữ liệu khỏi storage bucket.
- Tạo flood events che giấu hoạt động.
- Backdate events qua time/settings không tin cậy.

Các lớp phòng vệ:

- Chuyển log từ DB/app sang **collector/namespace bảo mật độc lập**.
- Dùng account ghi log có quyền **append/put** nhưng không tùy ý đọc/xóa.
- Hạn chế quyền update/delete trên audit storage.
- Retention/immutability controls theo khả năng của storage provider.
- Encryption in transit/at rest và key access separation.
- Hash chaining, signed batches hoặc checkpoints khi cần yêu cầu integrity cao.
- Audit cả hành động thay đổi **audit configuration** và quyền truy cập log.
- Giám sát sequence gaps, collector health, drop counters và gaps trong thời gian.

Không có cơ chế nào tự chứng minh **sự kiện không bị bỏ qua ngay lúc phát sinh**; cần coverage tests và theo dõi completeness.

## 36. Hash chain không đồng nghĩa chống mất event

Một chuỗi hash có thể được mô tả:

```text
H0 = trusted checkpoint
H1 = H(H0 || canonical_event_1)
H2 = H(H1 || canonical_event_2)
H3 = H(H2 || canonical_event_3)
```

Nó có thể giúp phát hiện **sửa hoặc đổi thứ tự records đã được đưa vào chain**, nếu checkpoint/keys được bảo vệ độc lập.

Nhưng:

- Một attacker có thể ngăn sự kiện vào chain ngay từ đầu.
- Nếu cả audit store và checkpoint đều do cùng actor kiểm soát, actor có thể tính lại chain.
- Distributed logging cần định nghĩa thứ tự và partition semantics; “một chain toàn cục” không tự có trong nhiều collectors.
- Canonical serialization phải ổn định.
- Lost events, delayed events và duplicates cần xử lý.
- Timestamps có thể sai lệch giữa nodes.

Do đó hash chaining là một thành phần **integrity**, không phải giải pháp duy nhất cho **completeness, availability và authenticity** của audit.

## 37. Thu thập log: async pipeline, backpressure và điểm thất bại

```text
DB audit events
       |
       v
Local sink / agent
       |
       v
Protected log collector
       |
       v
Queue / processing
       |
       v
Encrypted storage + index
       |
       v
Detection / investigation
```

Cần cân nhắc:

1. Buffer có giới hạn.
2. Bảo đảm delivery level: at-most-once, at-least-once hoặc semantics riêng.
3. Dedupe bằng source event identity khi có thể.
4. Backpressure và drop policy.
5. Collector restart/replay.
6. Database failover và log rotation.
7. Network partition.
8. Credential expiry của collector.
9. Sensitive data redaction đúng stage.
10. Monitoring end-to-end ingest lag.

**Audit completeness và latency có thể trade off với availability/performance của business system**. Một pipeline "fail closed" có thể làm request ghi dữ liệu bị từ chối khi audit backend không sẵn sàng; một pipeline "fail open" có thể mất evidence. Chính sách phải chọn rõ theo phân loại hoạt động và nghĩa vụ, không để mặc định ngẫu nhiên.

## 38. Bảo mật thông tin trong audit records

Một audit log có thể chứa:

- SQL literals hoặc bind parameters.
- Tên bảng, schema và cột nhạy cảm.
- Account identifiers, emails, phone numbers.
- IP/network metadata.
- Session IDs, tokens, auth headers nếu ứng dụng log sai.
- Tên file hoặc cloud object keys.
- Free-form JSON content.
- Những markers/tên người gửi có control characters.

Mỗi loại có risk riêng. Nên:

- **Không log secrets, passwords, raw credentials hoặc authentication tokens**.
- Ưu tiên field allowlist và structured events.
- Redact/hash/pseudonymize identifiers theo use case và khả năng điều tra.
- Giới hạn độ dài, escaping control characters trước khi đưa vào log viewer.
- Chia access theo vai trò: vận hành không mặc nhiên được đọc mọi dữ liệu audit nhạy cảm.
- Đặt retention, deletion, legal hold theo quy trình được phê duyệt.
- Chỉ index fields cần truy vấn, tránh đẩy PII dư vào nhiều hệ thống.
- Cẩn trọng với masked SQL: cố chuẩn hóa SQL string bằng regex đơn giản có thể làm lộ literals hoặc sai grammar.

**Audit không được tạo ra một kho dữ liệu nhạy cảm thứ hai không có bảo vệ tương xứng với database gốc.**

## 39. Application audit event: ví dụ Python có cấu trúc

Một backend có thể ghi security event **trước khi gọi DB** hoặc sau khi kiểm tra quyền, theo outcome rõ. Ví dụ minh họa:

```python
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal

@dataclass(frozen=True)
class AccessDecisionEvent:
    occurred_at: str
    request_id: str
    actor_token: str
    tenant_token: str
    action: Literal["order.read", "order.update"]
    decision: Literal["allow", "deny"]
    resource_type: Literal["order"]

def record_access_decision(
    *, request_id: str, actor_token: str,
    tenant_token: str, action: str, allowed: bool,
    audit_sink
) -> None:
    if action not in {"order.read", "order.update"}:
        raise ValueError("Unsupported audit action")

    event = AccessDecisionEvent(
        occurred_at=datetime.now(timezone.utc).isoformat(),
        request_id=request_id,
        actor_token=actor_token,
        tenant_token=tenant_token,
        action=action,
        decision="allow" if allowed else "deny",
        resource_type="order"
    )
    audit_sink.emit(event)
```

Giả định:

- `request_id` được tạo/kiểm tra từ server, không lấy nguyên một chuỗi request tùy ý.
- `actor_token`/`tenant_token` được sinh từ principal đã xác thực và policy privacy; không để request tự chọn.
- `audit_sink.emit` là interface đáng tin, có bounded queue, failure policy và protected storage.
- Những union annotations mô tả typing, nhưng `action` runtime vẫn được kiểm tra.
- Đây là **application authorization audit**, chưa phải chứng cứ trực tiếp từ DB.
- Không log raw query params, response body hoặc order data để có thể điều tra.

App-level audit cần tương quan với DB events để phân biệt “user xin quyền” và “database thực sự chạy câu lệnh gì”.

## 40. Python SQLAlchemy: parameterization và context correlation

Một workflow SQLAlchemy có thể đảm bảo **giá trị dữ liệu được bind** và request ID được đặt trong một transaction:

```python
from sqlalchemy import text

def get_order(engine, request_id, tenant_id, order_id):
    # Hàm gọi phải nhận tenant_id đã được authorize,
    # request_id do server tạo, không lấy làm quyền truy cập.

    with engine.begin() as conn:
        conn.execute(
            text("SELECT set_config('app.request_id', :rid, true)"),
            {"rid": request_id}
        )

        row = conn.execute(
            text("""
                SELECT id, status
                FROM app.orders
                WHERE tenant_id = :tenant_id
                  AND id = :order_id
            """),
            {
                "tenant_id": tenant_id,
                "order_id": order_id
            }
        ).mappings().first()

        return row
```

Điểm quan trọng:

- `set_config(..., true)` đặt setting theo transaction-local scope trong PostgreSQL, phù hợp với việc thu hồi context khi transaction kết thúc.
- `rid` được bind parameter, không ghép vào SQL source.
- `tenant_id` và `order_id` được bind; yêu cầu nghiệp vụ vẫn phải xác minh quyền với tenant/resource.
- Một DB role vẫn có thể tự đặt custom setting, do đó nó **không là bằng chứng danh tính cuối độc lập**.
- Audit row trigger ở ví dụ trước có thể đọc request ID này nếu hoạt động trong cùng transaction.
- Nếu cần read statement audit, phải có DB audit/logging ngoài trigger.
- Thao tác này không tự tạo audit event; nó chỉ đặt **correlation metadata** để cơ chế khác sử dụng.

Không cài `SET LOCAL` toàn cục ở connection pool rồi quên reset state, hoặc dùng request header trực tiếp làm principal.

## 41. Tránh leak dữ liệu qua ORM/debug logging

Một ORM thường có chế độ ghi statements, parameters, query values hoặc detailed exceptions. Khi bật debug quá mức ở production:

- Có thể log tài khoản, token, PII và free text từ request.
- Số lượng log tăng mạnh theo N+1 queries.
- Thông tin truy vấn cùng parameters xuất hiện ở nhiều sinks.
- Các giá trị nguyên gốc có thể bị hiển thị qua traces/exception dumps.
- Log đọc bởi operator không có quyền đọc database.
- Query text có thể chứa user-controlled content, gây log forging nếu không cấu trúc.

Khuyến nghị:

1. Tách **operational debug logs** khỏi **security audit events**.
2. Dùng structured query identifiers/fingerprints khi phù hợp.
3. Bật parameter logging chỉ theo quy trình có phê duyệt và retention ngắn nếu thật sự cần.
4. Mask sensitive fields ở nguồn trước phát tán, không chỉ ở dashboard.
5. Cấm logs chứa secrets bằng tests và detectors.
6. Theo dõi log volume/size/cardinality.
7. Không giữ SQL debug logs vô hạn “để sau này điều tra”.

**Log càng nhiều dữ liệu chưa chắc audit càng hữu ích; evidence phải được thu thập theo câu hỏi cần trả lời.**

## 42. Detection rules theo role, object, time và baseline

Ví dụ hệ thống cho `billing_api_ro`:

- Chỉ đọc views thuộc `billing_public`.
- Hoạt động chủ yếu vào giờ API traffic.
- Không có quyền `ALTER ROLE`/`DROP TABLE`.
- Truy cập số lượng order theo limit có kiểm soát.

Các cảnh báo có thể dựa trên:

| Điều kiện | Độ ưu tiên gợi ý | Giải thích |
|---|---|---|
| Privileged DDL/GRANT từ API role | Cao | Quyền hoặc query construction bất thường |
| Tắt audit/log export hoặc collector | Cao | Giảm khả năng điều tra |
| Role đọc schema nhạy cảm ngoài policy | Cao | Có thể vượt scope |
| Tăng đột biến permission denied | Vừa–cao | Recon, cấu hình lỗi hoặc code mới |
| Query fingerprint mới sau deploy | Vừa | Có thể release hợp lệ hoặc injection |
| Volume SELECT/export bất thường | Vừa–cao | Có thể lạm dụng dữ liệu |
| Query latency tăng đột biến | Vừa | Có thể heavy query/DoS |
| Login thất bại lặp lại | Vừa | Credentials hoặc automation |
| Audit ingestion lag vượt SLO | Cao nếu cần forensic liên tục | Có risk mất evidence |

**Không biến bảng thành luật tự động khóa mọi connection**. Mức độ phụ thuộc baseline, môi trường, approvals, mức nhạy cảm và khả năng false positives. Detection phải có quy trình triage và hậu quả được quản lý.

## 43. Pseudocode detector không lấy raw SQL làm authority

Ví dụ một signal detector cho ứng dụng chỉ được thực hiện một nhóm statements:

```text
on every trusted DB audit event:
    if event.dbPrincipal in APP_ROLES:
        if event.action in {"DDL", "ROLE_CHANGE"}:
            raise_high_severity_alert(event.id)

        if event.object in SENSITIVE_OBJECTS:
            if not approved_workflow(event.service, event.action):
                raise_review_alert(event.id)

        if event.statementFingerprint not in known_fingerprints:
            if not matched_to_approved_release(event.environment):
                raise_query_shape_change_alert(event.id)

    collect event counts/latencies per bounded dimension
    correlate with app auth decisions and request IDs
    do not display raw query parameters in generic alerts
```

Điểm cần thực hiện trong hệ thống thật:

- Mapping action categories theo engine sản sinh events.
- Fingerprint algorithm/version rõ và kiểm soát false positives.
- Source authenticity/provenance.
- Normalization của object identity (schema/table) và identifier case.
- Allowlist/approval exceptions có thời hạn.
- Bounded cardinality khi tổng hợp.
- Dedup/correlation giữa log duplicates.
- Alert status/escalation/severity.
- Kiểm tra các blind spots do audit scope không bao phủ.

**Detector phát hiện hành vi lệch policy; việc xác nhận exploit cần sự kiện, code và diễn biến hệ thống.**

## 44. Audit changes phải tự được kiểm toán

Những sự kiện cần được giám sát đặc biệt:

- Tắt/giảm logging/audit.
- Sửa extension/audit policy.
- Thay destination/retention.
- Cấp quyền xem/xóa audit data.
- Đổi owner của audit schema hoặc functions.
- Disable/drop row triggers.
- Đổi logging level từ production.
- Khởi động lại DB với setting khác baseline.
- Tạo privileged user hoặc thay network access.
- Tắt cảnh báo/collector.

Dùng **control-plane/IaC change logs, DB administrative audit và storage access logs** như các nguồn độc lập khi khả thi. Đừng dựa hoàn toàn vào chính hệ thống audit đang bị tắt để ghi nhận việc nó bị tắt.

Một bài kiểm tra coverage nên chủ động thực hiện **thay đổi cấu hình trong sandbox/staging được phép**, rồi xác nhận hệ thống giám sát có tín hiệu và trạng thái cuối đúng như kỳ vọng.

## 45. Quy trình ứng phó sự cố SQL injection dựa trên audit

Một playbook có thể gồm:

1. **Triage:** cảnh báo gì, nguồn nào, thời gian nào, detector confidence ra sao?
2. **Preserve evidence:** bảo vệ log slices, config snapshots, query fingerprints, auth events; hạn chế thao tác phá hủy.
3. **Scope:** DB principals, bảng/schemas, endpoints, tenants, thời gian và hệ thống liên quan.
4. **Correlate:** request IDs, trace IDs, app releases, account sessions, database event IDs.
5. **Confirm:** phân biệt input là dữ liệu bind với cú pháp SQL bị user điều khiển; đọc code/query construction.
6. **Contain:** giảm quyền/rotate credentials, giới hạn endpoint, chặn đường lỗi hoặc rollback bản phát hành theo quy trình được duyệt.
7. **Assess impact:** hành động nào thực sự được thực hiện, tài nguyên nào có thể bị truy cập, dữ liệu nào có bằng chứng rò rỉ.
8. **Remediate:** parameterized SQL/identifier allowlists, quyền tối thiểu, tests, review stored procs.
9. **Verify:** replay test an toàn trong sandbox, so audit traces và DB behavior.
10. **Postmortem:** gaps trong evidence, missed alerts, logging configuration và thời gian điều tra.

**Không tự suy “tất cả dữ liệu đã lộ” từ một alarm**, cũng không khẳng định “chưa có rò rỉ” khi audit scope không ghi SELECT hoặc log đã bị mất.

## 46. Chain of custody và khả năng chứng minh

Nếu audit logs được dùng cho điều tra chính thức hoặc nghĩa vụ chứng cứ, cần biết:

- Log/event nguồn gốc từ hệ thống nào?
- Ai thu thập, vào lúc nào?
- Dữ liệu có được biến đổi/redact/normalize không?
- Schema/version của sự kiện là gì?
- Có hash/checksum/signature/checkpoint đáng tin không?
- Có bản gốc read-only và bản phân tích riêng không?
- Ai đã truy cập/xuất evidence?
- Clock/timezone và độ lệch thời gian có được ghi lại không?
- Log bị mất/truncated/sampled những chỗ nào?
- Quy trình retention/legal hold đã được tuân thủ không?

Đối với hoạt động kỹ thuật thường ngày, không cần biến mọi log thành bằng chứng pháp lý, nhưng **provenance và integrity** luôn có giá trị trong phân tích sự cố.

## 47. Độ chính xác thời gian, sequence và transaction

Timestamps của app, DB và collector có thể không bằng nhau. Cần phân biệt:

- `occurredAt`: thời điểm sự kiện tại nguồn.
- `observedAt`: thời điểm collector nhận.
- `ingestedAt`: thời điểm pipeline lưu/index.
- Transaction ID: nhóm các statement trong một transaction ở DB có cơ chế tương ứng.
- Commit time/LSN/sequence: có hoặc không tùy engine/settings.
- Query duration: có thể bắt đầu/kết thúc khác event time.
- Request ID: tương quan app-level, không phải thứ tự toàn cục.

Khi điều tra race conditions, **đừng sắp xếp tất cả events theo timestamp rồi tuyên bố chính xác thứ tự thực thi giữa hosts** nếu không có chứng cứ thứ tự mạnh hơn.

Nên dùng clock synchronization, source sequence metadata và transaction boundaries khi có. Audit pipelines cần xử lý late-arriving events và duplicates.

## 48. Audit và hiệu năng

Audit logging có chi phí:

- CPU format/serialize statements/events.
- IO ghi local logs.
- Network egress tới collector.
- Storage/index cost.
- Churn/retention/quota.
- Overhead của triggers khi UPDATE hàng loạt.
- Chi phí read audit với volumetric queries.
- Locking/transaction latency khi audit writes nằm trong cùng transaction.

Một policy ghi tất cả statements kèm full parameters có thể tăng chi phí mạnh và lộ dữ liệu. Một policy chỉ sample 0.01% có thể không đủ điều tra bảng nhạy cảm.

**Đánh giá hiệu năng theo workload thực:**

1. Baseline trước audit.
2. Throughput/latency P50/P95/P99.
3. Audit event volume và bytes/s.
4. Disk/network usage.
5. Collector lag/drops.
6. Database transaction latency.
7. Batch imports/maintenance/peak.
8. Failure behavior khi log destination đầy.
9. Privacy cost và retention/storage cost.

Không giảm audit scope tùy tiện để làm benchmark nhanh; phải xem những events nào là **bắt buộc** và tối ưu collection pipeline cho phù hợp.

## 49. Kiểm thử unit: schema và chuẩn hóa audit events

Với một schema chuẩn hóa, test không chỉ “có object” mà cần:

- `eventType` đúng allowlist và version.
- `occurredAt` là timestamp hợp lệ.
- `dbPrincipal` lấy từ nguồn đáng tin, không từ HTTP body.
- `action` nằm trong tập giá trị chuẩn hóa.
- `outcome` chỉ định đúng semantics (attempt/success/failure/commit).
- `requestId` có kiểu, độ dài và nguồn rõ.
- Không có password, token, raw bind values.
- Trường text có độ dài hợp lý và escape controls.
- Không có arbitrary dynamic keys.
- Không nhận cả raw SQL text làm label metrics.
- Có source event ID/correlation khi hệ thống yêu cầu.

Ví dụ nhỏ theo Python standard library:

```python
def validate_audit_event(event: dict) -> None:
    required = {
        "eventType", "eventVersion", "occurredAt",
        "dbPrincipal", "action", "outcome",
        "collectorSource"
    }

    if not isinstance(event, dict):
        raise ValueError("Audit event must be object")
    if not required.issubset(event.keys()):
        raise ValueError("Missing audit fields")
    if event["action"] not in {
        "SELECT", "INSERT", "UPDATE", "DELETE",
        "DDL", "ROLE_CHANGE"
    }:
        raise ValueError("Unsupported action")
    if event["outcome"] not in {
        "success", "failure", "unknown"
    }:
        raise ValueError("Unsupported outcome")
    if any(
        key.lower() in {"password", "token", "rawsql", "bindvalues"}
        for key in event
    ):
        raise ValueError("Sensitive field not allowed")
```

**Đây chỉ là một subset validator**, chưa phải schema đầy đủ: nó không tự xác thực source, timestamp, các nested fields, unknown keys hoặc provenance. Production cần typed/strict schema và access control riêng.

## 50. Integration test: audit thực sự ghi event không?

Một unit test của audit serializer không chứng minh database có bật audit đúng. Cần test toàn bộ đường:

```text
Test authenticated request
          |
          v
Application authorization
          |
          v
Parameterized database operation
          |
          v
DB audit collector / trigger
          |
          v
Protected test destination
          |
          v
Query by source event ID / trace ID
          |
          v
Assert expected evidence
```

Các tình huống:

1. SELECT bảng nhạy cảm qua service role → có DB read audit nếu scope yêu cầu và công cụ hỗ trợ.
2. UPDATE một status → row-change audit đúng một entry nếu transaction commit.
3. UPDATE rồi ROLLBACK → row-change audit transactional không còn; sự kiện attempt/statement tùy DB logging.
4. Role không có quyền UPDATE → database reject và có deny/error event theo policy.
5. App authorization từ chối trước DB → có app deny event, không bắt buộc có DB SELECT event.
6. Stored procedure chạy dưới role giới hạn → audit những loại action đã cấu hình, không mặc định có từng statement nội bộ.
7. Database migration hợp lệ → event có actor/job identity, change ticket correlation.
8. Collector ngừng hoạt động trong sandbox → alert về pipeline health và retry/drop behavior đúng chính sách.
9. Quyền ứng dụng cố UPDATE audit table → bị DB từ chối.
10. Raw request ID chứa control characters → không trở thành log forging/metric label.

**Test phải thực hiện trong database/test environment được phép** và không ghi nhận dữ liệu khách hàng thật. Mẫu log của pgAudit/SQL Server Audit hay provider cụ thể phải được parser riêng của deployment kiểm tra.

## 51. Kiểm thử negative và privacy-sensitive cases

Một bộ negative tests cần bao quát:

| Ca | Phạm vi | Kỳ vọng |
|---|---|---|
| Caller ngoài tenant | Authorization + app audit | Deny event và không đọc dữ liệu sai quyền |
| DB role SELECT ngoài scope | DB privilege | Permission denied; có event nếu audit policy bao phủ |
| Service role DDL | Least privilege | Không có quyền thực hiện |
| App role DELETE audit table | Integrity | Denied |
| Tắt trigger không có quyền | Integrity/DDL | Denied và có change attempt signal phù hợp |
| Query parameter chứa text đặc biệt | Prepared statement | Vẫn là data; không trở thành SQL structure |
| Statement shape khác baseline | Detection | Signal + triage, không kết luận auto-attack |
| Password/token trong value | Data minimization | Audit sinks không lưu raw secret ngoài policy |
| ROLLBACK | Transactional audit | Không nhầm trigger row history với attempted event |
| Audit collector mất kết nối | Reliability | Bounded buffer, health alert, failure behavior đúng policy |
| Log rotation/failover | Completeness | Không rơi sự kiện ngoài SLO được định nghĩa |
| Nhiều events cùng request ID | Correlation | Không coi cùng request ID là cùng một statement |
| Replay/duplicate audit delivery | Ingest dedup | Không tạo false incident do duplicate |
| SQL parameter cực dài | Privacy/resource | Không ghi toàn payload hoặc làm cạn log storage |
| Custom session metadata giả | Trust boundary | Không dùng làm identity authority |
| Time lệch giữa nodes | Forensics | Dùng event/observed times và sequence sources phù hợp |
| Audit policy bị đổi | Configuration monitoring | Có evidence từ nguồn kiểm soát độc lập |

**Test phải kiểm chứng outcome và nguồn event cụ thể**, không viết assertion “log có từ khóa SELECT” rồi kết luận đủ coverage.

## 52. Bài tập thực hành: định nghĩa audit policy cho API đơn hàng

Cho hệ thống giả định:

- `orders-api` dùng role `orders_api_rw`.
- `reports-job` dùng role `reports_ro`.
- `migration-job` dùng role `schema_migrator`.
- Bảng `app.orders` gồm thông tin giao dịch; `app.customer_secrets` là dữ liệu hạn chế.
- Tất cả queries ứng dụng đều dùng parameter binding, nhưng code có một chỗ dynamic sort field cần review.
- DB ghi logs về collector riêng.

Hãy đề xuất:

1. Những bảng/operations nào cần audit SELECT hoặc DML.
2. Roles nào phải **không** có quyền DDL.
3. Cần log role changes và audit config changes ở tầng nào.
4. Correlation giữa end user và DB session khi dùng connection pool.
5. Cách tránh lưu raw customer secrets trong SQL parameters/logs.
6. Cách phân biệt export được phê duyệt và truy cập bất thường.
7. Điều gì còn không thể biết nếu DB audit chỉ có statement và relation names.
8. Một bộ negative tests cho role privilege, cross-tenant reads và audit integrity.

Một đáp án khả thi:

- `orders_api_rw` chỉ có quyền trên schema/bảng cần thiết, không có quyền thay audit policy.
- `reports_ro` chỉ đọc views/reporting objects giới hạn; exporter có business audit event cho số bản ghi và destination.
- `schema_migrator` sử dụng credentials tách biệt theo change control, với audit DDL/role events.
- DB audit ghi principal/object/action/time; app audit ghi verified user/tenant/action/request ID.
- Query fingerprints không đi kèm raw sensitive bind values mặc định.
- Correlation event được bảo vệ bằng IDs từ server/collector, không tin text do caller khai.
- Những truy vấn SELECT không đủ làm bằng chứng các rows cụ thể đã lộ; cần đối chiếu app export/egress logs.
- Cấu hình collector có kiểm thử ingestion loss và audit configuration change.

Bài tập này yêu cầu **thiết kế evidence và quyền**, không yêu cầu thực thi truy vấn tấn công.

## 53. Case study: truy cập dữ liệu đơn hàng ngoài scope

### 53.1. Bối cảnh

Một API:

```text
GET /orders?sort=<requested-sort-field>
```

cho phép user xem đơn hàng thuộc tenant hiện tại. Query lẽ ra phải:

```sql
SELECT id, created_at, status
FROM app.orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC
LIMIT :page_size;
```

Nhưng một phiên bản cũ tự nối `sort` vào câu SQL mà không có allowlist. Khi chạy với một role có quyền đọc quá rộng, đây là điểm rủi ro **SQL syntax injection**.

### 53.2. Dấu hiệu trong audit

Những tín hiệu có thể quan sát:

- Query fingerprints mới từ `orders-api` ngoài baseline.
- Read events trên relations không liên quan nghiệp vụ, nếu audit SELECT được bật.
- Query text có cấu trúc không đúng các templates được duyệt.
- Tăng permission denials nếu role vẫn còn phần quyền hạn chế.
- App request logs cho thấy một số request sorting có latency/response size bất thường.
- Một vài request IDs tương quan với read operations lệch policy.

**Không giả định tất cả nguồn đều có dữ liệu này**. Nếu DB chỉ log DDL, sự kiện read có thể không tồn tại; nếu application dùng một tài khoản DB chung, audit chỉ thấy service role.

### 53.3. Phân tích nguyên nhân

Điều tra cần xác minh:

1. Query string thực sự được xây thế nào (không đoán từ log).
2. Driver có dùng bind parameters cho values không?
3. `ORDER BY` identifier có được chọn từ server allowlist không?
4. Role có quyền SELECT những bảng nào?
5. Có RLS/tenant scoping thực sự hiệu lực không?
6. Những statements đã chạy thành công là gì?
7. Logs có chỉ ra result volume/exfiltration hay chỉ có statement execution?
8. Có đường xuất dữ liệu khác như background export hoặc object storage không?

### 53.4. Cách sửa

Không truyền raw sort field vào SQL source. Ví dụ Python với SQLAlchemy:

```python
from sqlalchemy import text

SORT_EXPRESSIONS = {
    "created_newest": "created_at DESC",
    "created_oldest": "created_at ASC",
    "status_asc": "status ASC"
}

def list_orders(conn, tenant_id, sort_key, limit):
    if sort_key not in SORT_EXPRESSIONS:
        raise ValueError("Unsupported sort key")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Invalid page size")

    safe_order_by = SORT_EXPRESSIONS[sort_key]

    statement = text(
        "SELECT id, created_at, status "
        "FROM app.orders "
        "WHERE tenant_id = :tenant_id "
        "ORDER BY " + safe_order_by + " "
        "LIMIT :page_limit"
    )

    return conn.execute(
        statement,
        {
            "tenant_id": tenant_id,
            "page_limit": limit
        }
    ).mappings().all()
```

Ở đây chỉ có **SQL fragments do code sở hữu** được ghép; `tenant_id`/`limit` được bind. Production vẫn cần:

- Tenant context đã qua authorization, không lấy tùy ý từ request.
- Pagination quotas và limits.
- DB role chỉ đọc đúng relations.
- Không log values bí mật.
- Audit/detection mapping tới query families mới.
- Kiểm thử mọi sort keys, unknown keys và cross-tenant queries.

### 53.5. Regression test

| Ca | Kỳ vọng |
|---|---|
| `sort=created_newest` | Query có sort fragment hằng được duyệt |
| `sort=status_asc` | Query đúng cấu trúc cho key hợp lệ |
| Sort key ngoài allowlist | Reject trước DB |
| Limit là string/boolean/quá 100 | Reject |
| Tenant scope lấy từ request | Không có quyền tự định tenant |
| Service role cố DDL | Denied |
| Query xuất hiện ngoài baseline | Audit detection sinh signal |
| Audit collector down | Failure behavior đúng policy |
| App request fail vì auth | App deny event, không DB SELECT |
| Query tới view nhạy cảm | DB role bị giới hạn + audit policy bao phủ |

### 53.6. Bài học

**Audit hỗ trợ nhận biết và điều tra hành vi SQL ngoài dự kiến, nhưng biện pháp ngăn chặn gốc là query allowlist + bind parameters + least-privilege role + authorization.** Audit hữu ích nhất khi có khả năng so sánh hành vi thực với **contract truy vấn được phép**.

## 54. Giám sát audit theo SLO và kiểm tra tính đầy đủ

Đặt một số chỉ số mà đội vận hành có thể hành động:

- **Audit ingest lag:** thời gian từ source tới protected storage.
- **Collector health:** process, credentials, network, buffer occupancy.
- **Dropped event count:** số lượng records bị mất hoặc overflow theo nguồn.
- **Unparsed event count:** format/version thay đổi.
- **Audit-policy coverage:** bảng/roles/categories quan trọng có đang được bật?
- **Configuration drift:** runtime settings khác baseline/IaC.
- **Storage integrity/retention:** logs có đúng lớp lưu giữ/protection?
- **Alert-to-triage latency:** thời gian từ sự kiện đến người xử lý.
- **Read/write audit volume:** theo bounded labels, không theo raw SQL/user input.
- **Canary event visibility:** một event thử nghiệm có kiểm soát có xuất hiện theo đường pipeline mong đợi?

**Các SLO phải gắn với phân loại dữ liệu và yêu cầu điều tra**. Một hệ thống phải chứng minh đầy đủ mọi quyền truy cập nhạy cảm có yêu cầu completeness khác một hệ thống chỉ dùng audit làm operational signal.

Canary events nên chạy qua môi trường/đường được phép và không thay đổi dữ liệu khách hàng. Với database production, việc phát canary phải thuộc quy trình thay đổi/monitoring được phê duyệt.

## 55. Chọn fail-open hay fail-closed khi audit gặp lỗi?

Không có một đáp án duy nhất:

- **Fail closed:** không cho một hành động nhạy cảm diễn ra nếu không thể ghi bằng chứng bắt buộc. Có thể bảo vệ compliance nhưng gây gián đoạn nghiệp vụ khi log pipeline lỗi.
- **Fail open:** tiếp tục nghiệp vụ nếu audit backend lỗi, có thể duy trì availability nhưng để lại forensic gap.
- **Buffered/queued:** tiếp tục trong ngưỡng khi buffer còn capacity; khi đầy phải có chính sách dừng/drop/alert đã định.
- **Risk-tiered:** hoạt động đặc biệt nhạy cảm có thể fail closed, còn các hoạt động công khai có thể fail open và alert.

Cần làm rõ:

1. **Điểm bắt buộc ghi audit** là DB commit, application event, hay ingress ở collector?
2. Một event được “acknowledged” nghĩa đã lưu bền hay chỉ vào RAM buffer?
3. Nếu log bị mất, có thể reconstruct từ independent source không?
4. Nếu fail closed, có làm những thao tác cứu hệ thống/migration không thể thực hiện không?
5. Nếu fail open, mức thiếu evidence có vượt policy hay yêu cầu hợp đồng không?
6. Ai có quyền bật chế độ khẩn cấp và hành động đó được ghi ở nguồn độc lập nào?

**Failure mode là một quyết định security/availability**, không phải xử lý exception mặc định.

## 56. Những hiểu nhầm phổ biến

### “Bật audit là đã chống được SQL injection”

Sai. Audit là detective control; code vẫn phải parameterize, allowlist dynamic identifiers, giới hạn quyền và phân quyền dữ liệu.

### “WAL hoặc binlog là đủ để biết ai đã SELECT”

Sai. WAL/binlog/CDC có mục tiêu replication/change history, không ghi đầy đủ người đọc dữ liệu.

### “Có audit trigger thì mọi hành động đều được ghi”

Sai. Row trigger không ghi SELECT và audit rows thường rollback cùng transaction.

### “Thấy một SQL statement thì biết chắc đã lộ những hàng nào”

Không. Statement log không tự chứng minh result sets và dữ liệu được gửi ra client.

### “Có `app.user_id` trong DB session thì DB đã xác minh user đó”

Không. Custom session setting có thể bị service/role tự đặt; cần provenance, app authentication và controls riêng.

### “Ghi toàn bộ SQL parameters giúp điều tra tốt hơn”

Không mặc nhiên. Nó có thể làm lộ credentials, PII và tạo kho nhạy cảm thứ hai.

### “Đã bật pgAudit ở config thì mọi database đều được audit”

Không. Cần xác minh extension loaded, runtime settings, DB scope, event categories, collector và điều kiện provider/version.

### “Database audit storage ở cùng DB luôn chống sửa xóa”

Không. Roles đặc quyền, owner, DBA hoặc sự cố DB có thể tác động log; cần bảo vệ ở tầng độc lập.

### “Log có chữ UNION là SQL injection”

Không. Phải xem query construction, statement structure, source, baseline và behavior thực.

### “Không có alert nghĩa là không có tấn công”

Không. Có thể thiếu audit scope, detection rule, pipeline events hoặc correlation.

### “Chỉ cần request logs là đủ truy vết DB”

Không. Request logs có thể thiếu truy vấn nội bộ, background jobs hoặc các truy cập trực tiếp ngoài API.

### “Audit không ảnh hưởng hiệu năng”

Sai. Audit statements/row triggers/ingest đều có chi phí và cần benchmark.

### “Mỗi log event đều phải có raw SQL hoặc raw row data”

Sai. Dùng evidence tối thiểu phù hợp threat model, bảo vệ dữ liệu và retention.

### “Một alert cũng là bằng chứng đủ để kết luận incident”

Không. Alert là signal, còn xác nhận cần đối chiếu records đáng tin và điều tra.

## 57. Checklist triển khai Database audit

- [ ] Phân biệt audit, diagnostic logging, WAL/binlog, CDC, app audit và metrics.
- [ ] Xác định mục tiêu forensic theo tài sản, threat model và yêu cầu tuân thủ.
- [ ] Định nghĩa cụ thể events: auth, SELECT, DML, DDL, role, audit config, exports.
- [ ] Có ma trận DB object/role/action nào được bao phủ và cái nào không.
- [ ] Không dùng audit như thay thế cho prepared statements hoặc query allowlists.
- [ ] Database roles tuân least privilege; web app không dùng DBA/superuser.
- [ ] Có quyền tách biệt cho migrations, admin, audit collector và audit policy management.
- [ ] Bảo vệ access đến audit schemas, triggers/functions và log destinations.
- [ ] Có log/audit cho việc thay quyền, đổi audit settings và tắt collector.
- [ ] Không nhầm transaction log với audit SELECT.
- [ ] Biết row triggers rollback cùng transaction và không ghi SELECT.
- [ ] Biết query logs không tự có principal cuối nếu DB role được share.
- [ ] Có request/trace IDs server-generated và correlation với auth decisions.
- [ ] Không dùng custom session metadata như verified identity/authorization authority.
- [ ] Với connection pool, context được đặt transaction-locally và cleanup đúng.
- [ ] Có policy về SQL statement/parameter logging và secrets/PII minimization.
- [ ] Không để raw query parameters trở thành log hoặc metric label vô hạn.
- [ ] Query fingerprints và role-object-action baselines được định nghĩa rõ.
- [ ] Detection rules có false positive handling và thay đổi theo deployments.
- [ ] Có monitoring/alerting về DDL, GRANT/REVOKE, privileged access và audit evasion.
- [ ] Audit collection có bounded buffers, backpressure, rotation và source identifiers.
- [ ] Audit pipeline có health/drop/lag metrics và kiểm thử failover.
- [ ] Storage có encryption, access separation, retention và integrity controls.
- [ ] Có cơ chế backup/evidence preservation và chain of custody khi cần.
- [ ] Biết khi nào fail open, fail closed hoặc buffer; chính sách được test.
- [ ] Đã đánh giá cost/performance/latency khi bật auditing trên workload thật.
- [ ] Logging settings/pgAudit/managed-provider options được xác minh theo version/deployment.
- [ ] Tests xác nhận read/write/role/DDL categories theo scope đã chọn.
- [ ] Tests xác nhận SELECT không được suy từ row trigger.
- [ ] Tests xác nhận transactional audit row bị rollback cùng transaction.
- [ ] Tests bảo đảm app role không thể xóa/đổi audit evidence.
- [ ] Tests bảo đảm request bị từ chối không có side effects và có event đúng nguồn.
- [ ] Tests xác nhận raw password/token không được lưu trong audit path.
- [ ] Tests check correlation, connection pool reuse, cross-tenant contexts và background jobs.
- [ ] Tests xử lý collector down, rotate, duplicate, replay, retry và delayed events.
- [ ] Có incident-response playbook dựa trên audit evidence có phạm vi.
- [ ] Có regression suite khi đổi DB/extension/plugin/ORM/managed provider.
- [ ] Các tuyên bố về khả năng audit đều ghi rõ giới hạn và gaps.

## 58. Liên hệ với các nhóm injection khác

Database audit quan trọng nhất ở **database layer**, nhưng một request thường đi qua nhiều interpreter:

| Nhóm | Bề mặt lỗi | Audit/quan sát hữu ích | Phòng vệ trực tiếp |
|---|---|---|---|
| **SQL injection** | Text thành SQL syntax | Query shape/object/role/outcome | Bind values, allowlist dynamic identifiers |
| **NoSQL injection** | JSON operators/filter structure | DB command shape, auth events | Typed DSL/schema, server-owned operators |
| **Stored-procedure injection** | Dynamic SQL trong function | EXECUTE/DDL/object events | Fixed queries, parameter binding, least privilege |
| **Mass assignment** | Request fields thành DB updates | Field/change history + app actions | DTO field allowlist, authorization |
| **BOLA/IDOR** | Đọc/ghi ID khác tenant | App deny/allow + DB read patterns | Per-resource authorization, scoped queries/RLS |
| **OS command injection** | Input thành shell syntax | Process execution audit, not DB-only | No shell concatenation, fixed argv |
| **LDAP/XPath injection** | Input thành filter/expression | LDAP/XML service logs | Variable binding, grammar-aware escaping |
| **Template injection** | User text thành template source | Render/app error events | Trusted template source and data binding |
| **XSS/HTML injection** | Data thành browser markup/script | App/browser security signals | Contextual encoding, safe DOM APIs |
| **HTTP/email header injection** | Data thành metadata syntax | Gateway/mail logs | Structured header APIs |
| **CSV formula injection** | Text thành spreadsheet formula | Export/download audit | Formula-safe CSV export policy |
| **Deserialization/ReDoS** | Input gây tài nguyên bất thường | Parse duration/errors/CPU metrics | Parser/regex limits and isolation |
| **Prompt injection** | Untrusted content thành tool instruction | Tool authorization and action logs | Instructions/data separation, least-privilege tools |

**Một DB audit log không thể phát hiện đầy đủ mọi injection ngoài database**. Audit phải đi cùng monitoring của những interpreters khác khi cần.

Ví dụ: một backend có thể ghi tất cả SQL query an toàn nhưng lại đưa nội dung DB vào HTML mà không encode, dẫn đến XSS. SQL audit sẽ không chứng minh HTML output đã an toàn.

## 59. Kế hoạch triển khai theo giai đoạn

### Giai đoạn 1 — Inventory và bảo vệ quyền

- Lập danh sách databases, roles, schemas, bảng nhạy cảm và endpoints liên quan.
- Kiểm tra parameterized queries/dynamic SQL và privilege grants.
- Định nghĩa audit use cases/required coverage.
- Tách security audit scope với operational debug logging.

### Giai đoạn 2 — Cấu hình và thử nghiệm trên staging

- Cấu hình audit theo engine/version/provider thực.
- Dựng protected collector/storage và IAM.
- Giới hạn log parameters/PII.
- Chạy positive/negative/rollback/permission tests.
- Đo latency, storage và audit event rate.

### Giai đoạn 3 — Correlation và detection

- Bổ sung server-generated request/trace IDs.
- Xác minh pool transaction metadata.
- Liên kết app authorization và DB event theo provenance.
- Tạo baseline query families/roles/object access.
- Thiết lập triage playbook và false-positive review.

### Giai đoạn 4 — Production rollout có kiểm soát

- Bật theo cụm/tài sản được phép và change window.
- Xác minh audit completeness/collector health.
- Theo dõi P95/P99 và chi phí storage.
- Bảo vệ quyền admin/audit changes.
- Có rollback/config recovery khi logging gây sự cố.

### Giai đoạn 5 — Duy trì

- Kiểm tra định kỳ quyền và audit coverage.
- Re-test sau database failover/upgrade/extension change.
- Review retention/privacy.
- Diễn tập điều tra với evidence đã ẩn thông tin.
- Cập nhật tests/detectors theo phát triển ứng dụng.

**Triển khai audit không kết thúc ở việc ghi một tham số config.** Nó chỉ hữu ích khi có data được thu đúng, protected, người xử lý biết dùng và kết luận phù hợp phạm vi bằng chứng.

## 60. Tổng kết

**Database audit** là lớp ghi nhận và đối chiếu hành vi liên quan database, giúp phát hiện bất thường, điều tra truy cập dữ liệu và kiểm chứng rằng quyền, chính sách và workflow đang hoạt động như dự kiến.

Bốn nguyên tắc cần nhớ:

1. **Phân biệt ngăn chặn với quan sát.** SQL/NoSQL injection phải được ngăn bằng parameterization, schema/operator allowlists, least privilege và authorization; audit hỗ trợ phát hiện/điều tra khi có lỗi hoặc hành vi lạm dụng.
2. **Biết chính xác bằng chứng nói gì.** Database statement logs, app events, row triggers, transaction logs, CDC và cloud control-plane logs có scopes khác nhau. Không suy ra end user, row content hoặc transaction commit nếu source không cho phép.
3. **Bảo vệ audit như một tài sản nhạy cảm.** Giảm raw SQL parameters/PII, tách quyền ghi/đọc/xóa, chuyển tới collector độc lập, có retention, integrity, health monitoring và failure policy.
4. **Kiểm thử cả khả năng ghi và khả năng thiếu dữ liệu.** Bao gồm SELECT, DML, DDL, role, rollback, app deny, pool reuse, injection regression, producer/collector outages, duplicates và privacy.

Mục tiêu của Database audit không phải tạo ra thật nhiều log, mà là tạo **dấu vết đủ tin cậy, có phạm vi rõ và có thể hành động**, đồng thời không biến audit pipeline thành bề mặt rò rỉ dữ liệu hoặc DoS mới. Trong phòng ngừa injection, **một truy vấn được xây dựng an toàn phải được bảo vệ ngay từ đầu; audit giúp chúng ta biết khi nào hành vi hệ thống lệch khỏi điều đó và điều tra bằng bằng chứng thay vì phỏng đoán**.


