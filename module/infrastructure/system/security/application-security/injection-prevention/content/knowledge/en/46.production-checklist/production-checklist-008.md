# Checklist production: Đã có least privilege — kiểm chứng quyền tối thiểu trước khi triển khai

> **Chương:** Checklist production  
> **Bài học:** Đã có least privilege  
> **Mô-đun:** SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION  
> **Phạm vi:** Kiểm chứng nguyên tắc đặc quyền tối thiểu (least privilege) trong ứng dụng production nhằm giới hạn tác động của SQL/NoSQL injection, OS command injection, LDAP/XPath, template injection, XSS, SSRF, path traversal và prompt injection. Bài học kết nối quyền ở API, database, hệ điều hành, container, cloud IAM, mạng, secrets, CI/CD, worker và LLM tools với bằng chứng kiểm thử, release gate, giám sát và ứng phó sự cố.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Diễn giải **least privilege** theo **chủ thể – hành động – tài nguyên – điều kiện – thời hạn** thay vì chỉ nói “dùng account không phải admin”.
2. Phân biệt **ngăn lỗ hổng injection** với **giảm mức thiệt hại khi một injection bị khai thác**.
3. Xây dựng ma trận quyền theo workload/API/worker, bao gồm DB roles, host UID, container, IAM service principal, outbound network và tools.
4. Kiểm tra quyền **thực sự có hiệu lực ở runtime**, không suy từ tệp cấu hình hoặc tên role.
5. Nhận diện các anti-pattern như dùng DB superuser, credential chung, cluster-admin, quyền ghi mọi bucket, quyền shell từ dữ liệu người dùng, IAM wildcard hoặc tool executor không kiểm authorization.
6. Áp dụng ràng buộc theo **resource/tenant/ownership**, tránh nhầm quyền của service với quyền của người dùng cuối.
7. Thiết kế quyền tách biệt giữa read-only endpoints, mutation workflows, migrations, background jobs và incident/break-glass.
8. Hiểu vì sao **default deny, scoped credentials, short-lived tokens, isolation, egress controls và independent AuthZ** cần cùng tồn tại.
9. Viết kiểm thử tích cực/tiêu cực để chứng minh tác vụ hợp lệ chạy được và thao tác vượt quyền bị từ chối tại tầng có thẩm quyền.
10. Tạo release checklist, bằng chứng ký duyệt, theo dõi drift và playbook thu hẹp quyền khi phát hiện injection.

## 1. “Đã có least privilege” phải chứng minh điều gì?

Trong production, **least privilege** nghĩa là mỗi principal (người dùng, service, workload, job, tool hay pipeline) chỉ được thực hiện **những hành động cần thiết** trên **đúng tài nguyên** trong **đúng ngữ cảnh** và **khoảng thời gian** phù hợp.

Không đủ khi chỉ trả lời:

> “Ứng dụng không chạy bằng root” hoặc “DB dùng user riêng”.

Câu hỏi đúng là:

> “Nếu một input chưa tin cậy đến được SQL interpreter, shell, file API hoặc LLM tool executor, **quyền hiệu lực của principal thực thi** có cho phép hành động nào ngoài nhiệm vụ được duyệt không?”

Một kiểm tra production đạt cần có **policy**, **danh sách principal**, **grants/permissions hiệu lực**, **test cả hành động được phép và bị từ chối**, **telemetry**, **owner** và **quy trình đổi quyền**.

**Least privilege là biện pháp phòng vệ theo chiều sâu**, không thay thế parameterized queries, output encoding, kiểm tra input hay quyền đối tượng ở tầng nghiệp vụ.

## 2. Nguyên tắc quyền tối thiểu theo năm trục

| Trục | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Subject** | Ai thực sự thực thi? | `api-search-sa`, `report-worker`, DB role |
| **Action** | Được làm gì? | `SELECT`, `INSERT`, read object, enqueue job |
| **Resource** | Trên đối tượng nào? | Bảng được phép, bucket prefix, queue, API method |
| **Condition** | Trong điều kiện nào? | Tenant, identity, environment, network, approval |
| **Lifetime** | Quyền tồn tại bao lâu? | Per-request scoped token, job lease, JIT elevation |

Một quyền “read storage” nhưng áp dụng cho **mọi bucket trong tài khoản cloud** không còn tối thiểu nếu tác vụ chỉ cần một object prefix. Một role “DB reader” nhưng có `SELECT` mọi bảng chứa secrets cũng không tối thiểu.

**Đánh giá phải gắn với công việc thực**, không chỉ dựa vào tên role có vẻ ít quyền.

## 3. Least privilege và injection liên quan nhau như thế nào?

Injection xuất hiện khi dữ liệu không đáng tin bị interpreter hiểu thành cú pháp hoặc hành động ngoài dự định. Least privilege có thể giới hạn hậu quả của việc đó.

```mermaid
flowchart TD
  A[Untrusted input] --> B{Safe API / validation / encoding?}
  B -->|Correct| C[Data remains data]
  B -->|Missing or bypassed| D[Interpreter executes unintended syntax]
  D --> E{Effective principal permissions}
  E -->|Minimal| F[Restricted resource/action scope]
  E -->|Excessive| G[Wider data access / writes / network / tools]
  H[AuthZ, sandbox, egress, audit] --> E
```

Ví dụ:

- SQL injection vào service chỉ có `SELECT` trên bảng product catalog vẫn là **lỗ hổng SQL injection**, nhưng quyền đó có thể ngăn các lệnh `UPDATE` hay đọc bảng ngoài phạm vi.
- Command injection trong worker chạy non-root, read-only filesystem, không có secret mount và chặn egress có thể hạn chế tác động; **không biến command injection thành an toàn**.
- Prompt injection khiến model đề xuất gửi email không đồng nghĩa công cụ được phép gửi; một backend policy có thể chặn lệnh khi không thuộc quyền người dùng.

**Đừng báo “SQLi đã sửa” chỉ vì DB user bị giảm quyền.** Sửa gốc bằng parameterization, đồng thời duy trì least privilege.

## 4. Quyền tối thiểu không phải không có quyền

Quyền quá ít có thể làm dịch vụ lỗi hoặc phá workflow. Quyền quá nhiều làm tăng blast radius. Thiết kế tốt cân bằng:

1. Liệt kê nghiệp vụ bắt buộc.
2. Xác định API/data resources mà nghiệp vụ chạm tới.
3. Cấp đúng action và phạm vi.
4. Kiểm positive test: công việc hợp lệ hoàn tất.
5. Kiểm negative test: thao tác không được phép bị từ chối.
6. Kiểm drift khi business contract đổi.
7. Có kế hoạch escalation khi cần sửa/restore, không gắn quyền cao cố định.

**Không nên “harden” bằng cách tước mọi quyền ngẫu nhiên khiến hệ thống không chạy**, rồi khôi phục quyền wildcard vì áp lực tiến độ. Dựa trên thực tế và kiểm thử.

## 5. Phân biệt authentication, authorization và least privilege

**Authentication (AuthN)** xác minh principal. **Authorization (AuthZ)** quyết định principal đó được làm gì trên resource cụ thể. **Least privilege** là nguyên tắc thiết kế các permissions cần cấp.

```text
Client request
  → authenticate principal
  → authorize action + resource + tenant
  → enforce data access via scoped service identity
  → call safe interpreter API
  → record decision/outcome
```

Một user đã đăng nhập **không được tự chọn tenant ID** để truy cập object khác. Một service account có quyền DB `SELECT` trên bảng orders cũng không tự bảo đảm app chỉ trả orders của tenant đó.

Phải có cả:

- **API/object-level AuthZ** trước truy cập.
- **Server-enforced tenant scope** trong query/storage path.
- **Service account grants** chỉ cho phép thao tác cần thiết.
- **Parameterized/bound query values** chống SQL injection.

Các lớp này bổ sung nhau nhưng không thay nhau.

## 6. Nguyên tắc default deny và positive allowlist

Một permission policy nên định nghĩa rõ **những gì được phép**; mặc định các hành động khác bị từ chối.

Ví dụ:

```text
Workload: public-catalog-api
Allowed:
  DB SELECT on catalog.products_public
  Read public catalog media objects
  Outbound connect to primary DB only
Denied:
  DB ALTER/DROP/CREATE/GRANT
  Read customer payment data
  Write admin audit records
  Spawn arbitrary shell commands
  Fetch arbitrary external URLs
```

Đây là một profile **minh họa**, không phải câu lệnh có thể áp cho mọi nền tảng. Muốn chứng minh hiệu lực, phải kiểm cả **explicit grants**, **inherited grants**, **group membership**, **default permissions**, **resource policies** và **đường truy cập khác**.

**Deny-by-default có giá trị khi mọi đường đến tài nguyên đều phải đi qua enforcement thực**, không chỉ ở UI hoặc tài liệu.

## 7. Phân rã quyền theo chức năng thay vì một credential chung

Một ứng dụng có nhiều tuyến nghiệp vụ:

| Workload | Nhu cầu thực | Anti-pattern |
| --- | --- | --- |
| Public search | Đọc catalog public | Dùng DB owner/superuser |
| Order API | Đọc/ghi orders theo user và tenant | Dùng role đọc mọi tenant không AuthZ |
| Report generation | Đọc tập dữ liệu đã duyệt, ghi output riêng | Vừa đọc PII, vừa xóa bucket |
| Image conversion | Đọc source blob, ghi derivative | Full host filesystem + Internet |
| Schema migration | DDL theo quy trình release | API runtime giữ DDL privilege |
| Notification sender | Gửi qua template/recipient policy | LLM hoặc web input chọn arbitrary recipients |
| Support/admin | Hành động được kiểm toán/JIT | Permanent admin token dùng chung |
| CI/CD | Deploy đúng environment/artifact | Cloud account admin dài hạn |

**Chia theo identity thực, không chỉ chia thư mục source code.** Nếu mọi service cùng dùng một credential mạnh thì ranh giới code-level không giảm được blast radius.

## 8. Source–interpreter–authority: bản đồ quyền

Một cách review trực tiếp:

```mermaid
flowchart LR
  A[HTTP / file / webhook / LLM tool args] --> B[Business validation]
  B --> C[SQL / NoSQL / OS / LDAP / XPath / template / URL]
  C --> D[Runtime principal]
  D --> E[(Database role)]
  D --> F[Filesystem / process UID]
  D --> G[Cloud IAM]
  D --> H[Network egress]
  D --> I[Tool action policy]
  J[AuthZ per user/tenant/resource] --> B
  K[Audit effective permissions] --> D
```

Chọn một endpoint nhạy cảm và **đi dọc từ input đến principal thực thi**. Đặt câu hỏi:

- API gọi bằng credential nào?
- Có đổi principal khi chuyển vào queue/worker không?
- Có privilege escalation qua wrapper/proxy không?
- Database có thực thi function `SECURITY DEFINER` hay stored procedure với role khác không?
- Tool chạy bằng quyền của user, service hay admin?
- External URL/request có dùng instance role hoặc shared secret không?

**Principal ở cuối đường thực thi quyết định rất nhiều tác động tiềm tàng**, không nhất thiết là principal ở đầu request.

## 9. Identity inventory: điểm bắt đầu của kiểm tra production

Một bảng kiểm kê tối thiểu:

| Principal ID | Kind | Owner | Resource | Allowed actions | Credential lifetime | Review date |
| --- | --- | --- | --- | --- | --- | --- |
| `catalog-api-prod` | Workload | Catalog team | Product view | Read | Short-lived | Theo policy |
| `order-api-prod` | Workload | Order team | Orders tables | Scoped CRUD | Short-lived | Theo policy |
| `report-job-prod` | Worker | Analytics | Report dataset/output | Restricted read/write | Job-bounded | Theo policy |
| `schema-migrator` | Deploy job | Platform | DDL/migration scope | Temporary DDL | Job lifetime | Mỗi release |
| `incident-breakglass` | Human/JIT | Security | Emergency actions | Approved elevation | Time-bounded | Mỗi activation |

Tên và scope ở đây là **giả định**. Trong triển khai thật, bổ sung environment, tenant, cloud account/project, rotation owner, service binding, trust policy và log nguồn kiểm chứng.

Một checklist chưa đạt nếu còn **principal không xác định owner** hoặc credentials được chia sẻ quá rộng.

## 10. Chứng minh “effective privilege”, không chỉ xem policy trong Git

Policy trong repo chỉ mô tả **ý định**. Runtime có thể khác vì:

- Role inheritance/group membership.
- Legacy grants còn tồn tại.
- Default schema/table privileges.
- Wildcard resources.
- Cloud role assumption hoặc permission boundary.
- Kubernetes service account mặc định.
- Mounted secrets và instance metadata credentials.
- Runtime fallback connection string.
- Emergency elevation chưa thu hồi.
- Secondary database/replica dùng credentials khác.
- Queue consumer hoặc background job có identity khác.

**Bằng chứng tốt:** Effective permissions lấy từ authority thực, kết hợp positive/negative test có kiểm toán trong môi trường được phép.

## 11. Ma trận quyền theo môi trường

Không dùng cùng credentials cho development, staging, production.

| Environment | Nguyên tắc | Vì sao |
| --- | --- | --- |
| Local dev | Tài nguyên giả hoặc disposable, grants tối thiểu | Tránh vô tình chạm production |
| CI tests | Test DB/bucket riêng, credentials vòng đời ngắn | Không làm rò prod secret |
| Staging | Gần đúng production roles nhưng dữ liệu tổng hợp | Kiểm policy và feature compatibility |
| Production | Service-specific restricted identity | Giới hạn blast radius |
| Incident investigation | Read-only hoặc JIT theo approval | Không làm đổi chứng cứ |
| Migration/release | Tách runtime identities và temporary DDL grants | Không để schema privilege trong API |

**“Staging giống production” không có nghĩa staging được giữ production secrets và PII.** Đối chiếu cấu trúc policy, nhưng dữ liệu và credentials phải tách biệt.

## 12. Runtime principal khác deployment principal

Một anti-pattern thường gặp:

```text
CI/CD deployment role:
  may create infrastructure and update schema

Application runtime:
  reuses same credential/role
```

Khi đó một lỗi SSRF, command injection, template injection hoặc tool misuse trong API có thể kế thừa quyền **triển khai hạ tầng**.

Thiết kế tốt:

- Build/deploy principals chỉ dùng trong pipeline đã được phê duyệt.
- Runtime principals chỉ phục vụ nghiệp vụ.
- Migration account tách khỏi runtime DB role.
- Secrets CI/CD không được bake vào image/container.
- OIDC/workload federation hoặc short-lived credentials khi hỗ trợ.
- Runtime không được assume deployment admin role qua trust policy rộng.
- Role-assumption events được audit.

## 13. SQL injection: giới hạn blast radius bằng DB role

SQL injection là rủi ro **cú pháp truy vấn**, và DB privilege xác định phạm vi dữ liệu/thao tác nếu payload được interpreter chấp nhận.

Ví dụ một service tìm kiếm chỉ cần đọc bảng sản phẩm được duyệt:

```text
SELECT catalog.products_public        ALLOW
SELECT finance.payment_methods        DENY
INSERT/UPDATE/DELETE products         DENY
CREATE/DROP/ALTER schema              DENY
EXECUTE privileged routines           DENY
GRANT roles                            DENY
Copy to external file/network         DENY where applicable
```

Bảo vệ ở hai tầng:

1. **Parameterized queries** để user text không thành SQL grammar.
2. **Restricted DB role** để giảm tác động nếu có raw SQL escape hatch hoặc lỗi khác.

**Không cấp DB admin cho application “để khỏi lỗi permission”**. Thay vì mở quyền toàn DB, tìm tác vụ thật cần thêm quyền gì và thu hẹp scope.

## 14. SQL grants phải được review theo chiều sâu

Một database role có thể được cấp quyền qua:

- Explicit grants trực tiếp trên table/view/sequence.
- Default privileges cho objects tạo về sau.
- Membership trong role khác.
- Schema usage/create privileges.
- Execute privileges trên functions/procedures.
- Ownership, security-definer/execute-as logic.
- Database-level privileges.
- Read/write trên replication, maintenance hoặc file/external extensions.
- Access qua views không được lọc đúng tenant.
- External foreign data wrappers hoặc linked databases.

**Không chỉ kiểm `GRANT SELECT ON products` rồi khẳng định role không đọc được gì khác.** Effective grants có thể rộng do inheritance hoặc routine chạy với quyền cao.

## 15. PostgreSQL: tách role runtime và migrator

Ví dụ **minh họa cho một database/schema đã quản lý**:

```sql
-- Chạy với quản trị viên được phép, không chạy trong API request.
CREATE ROLE catalog_reader LOGIN NOINHERIT PASSWORD 'replace-in-secret-manager';

REVOKE ALL ON SCHEMA catalog FROM PUBLIC;
GRANT USAGE ON SCHEMA catalog TO catalog_reader;

GRANT SELECT ON TABLE catalog.products_public
TO catalog_reader;

-- Không cấp CREATE/ALTER/DROP, không grant trên payment tables.
-- Quản trị viên còn phải kiểm inherited roles,
-- public/default privileges, routine execution và future objects.
```

**Không copy nguyên câu lệnh vào production**: default roles, database permissions, view ownership, `NOINHERIT`/role membership semantics, schema grants, privileges mặc định và PostgreSQL version phải được đánh giá theo hệ thống thật. Password literal chỉ là placeholder trình diễn; khi triển khai dùng credential management và provisioning bảo mật.

Trước khi cấp quyền, hãy kiểm yêu cầu nghiệp vụ và những grants hiện có. **REVOKE trên schema** có thể ảnh hưởng các principal khác; thực hiện qua migration có review và kiểm compatibility.

## 16. PostgreSQL: tránh đưa DDL vào runtime

Những quyền không nên thường trực ở API role nếu chỉ cần CRUD:

- `CREATE DATABASE` hoặc superuser.
- `CREATE` trong schema nghiệp vụ không cần.
- `ALTER`/`DROP` table, sequence, schema.
- Quyền đổi owner/role.
- Thực thi extensions hoặc procedures có side effects ngoài nhiệm vụ.
- Quyền đọc mọi schema hoặc hệ thống chứa secret.
- Quyền truy cập replication/backup nếu không dùng.

Schema migrations nên chạy bằng **principal riêng**, giới hạn theo environment, pipeline approval, change review và thời hạn. Kết thúc migration phải xác minh API vẫn hoạt động với quyền thấp.

**Nếu ứng dụng tự migrate schema khi khởi động, đó là một quyết định quyền cao phải review đặc biệt**, không nên vô tình duy trì vĩnh viễn vì tiện.

## 17. SQL SECURITY DEFINER và stored routines: có thể vượt role gọi

Một role không có direct `SELECT` trên bảng nhạy cảm vẫn có thể gọi function/procedure được chạy bằng quyền của owner hoặc security definer, tùy DB.

Với PostgreSQL:

- `SECURITY DEFINER` function chạy với quyền function owner.
- `search_path` và objects referenced cần khóa/cấu hình an toàn.
- `EXECUTE` grants phải hạn hẹp.
- Function arguments vẫn cần validation và SQL parameterization.
- Dynamic SQL trong stored procedure vẫn có thể bị injection.
- Ownership/revocation/default execute privileges cần review.

**Least privilege phải xem cả quyền gián tiếp qua routines, views và delegations**. “DB account chỉ có SELECT” có thể không đúng về quyền hiệu lực nếu có role membership/routines.

## 18. Row-level security (RLS) và tenant isolation

Một ứng dụng multi-tenant cần bảo đảm query không đọc dữ liệu tenant khác, kể cả khi code quên filter. RLS ở một số DB có thể hỗ trợ như **một lớp bổ sung**, nhưng cấu hình phức tạp.

Phải kiểm:

- Tenant identity đến từ authenticated backend context, **không dùng raw request field**.
- Session-level variables/connection pooling không làm rò scope giữa requests.
- Role có quyền bypass RLS không.
- Table owner/privileged role có hành vi đặc biệt theo DB.
- Policies áp cho cả read/write, `USING` và `WITH CHECK` khi cần.
- Views/functions có thể đổi quyền thực thi.
- Background/reporting tasks có auth context hợp lệ.
- Tests cross-tenant đọc, sửa, insert và error paths.

**Không nói “đã bật RLS” là xong** nếu API vẫn dùng superuser/bypass role hoặc gửi tenant ID do client tự khai.

## 19. Kiểm “được đọc gì?” bằng view và policy theo nghiệp vụ

Một service báo cáo doanh số có thể cần **tổng số đơn** nhưng không cần email, địa chỉ hay token. Thay vì cấp `SELECT` trên toàn bảng, cân nhắc:

- View chỉ đưa ra các cột cần thiết.
- Row-level filters và role-specific grants theo DB.
- Stored query/service API trả kết quả tổng hợp.
- Data minimization và access audit.
- Đánh giá khả năng suy luận dữ liệu từ các phép tổng hợp.
- Giới hạn query cost và số record trả về.
- Column privilege nếu DB hỗ trợ và có thể vận hành an toàn.

Một view không tự ngăn attacker khai thác SQL injection trên những **cột vẫn còn trong view**. Phải có safe queries và quyền tối thiểu cùng nhau.

## 20. Positive/negative DB permission tests

Một bộ test phải chứng minh:

```text
Runtime credential:
  SELECT allowed catalog view      -> success
  SELECT restricted finance table   -> permission denied
  UPDATE catalog record             -> permission denied
  ALTER catalog table               -> permission denied
  EXECUTE unapproved routine        -> permission denied
```

Ví dụ Python/DB-API minh họa mô hình kiểm thử trên **test database**:

```python
import pytest

def test_catalog_reader_can_read(test_catalog_connection):
    cur = test_catalog_connection.cursor()
    cur.execute(
        "SELECT id FROM catalog.products_public LIMIT 1"
    )
    assert cur.description is not None

def test_catalog_reader_cannot_modify(test_catalog_connection):
    cur = test_catalog_connection.cursor()
    with pytest.raises(Exception) as excinfo:
        cur.execute(
            "UPDATE catalog.products_public "
            "SET name = name WHERE id = -1"
        )
    # Trong suite thật, assert SQLSTATE/permission error cụ thể.
    assert excinfo.value is not None
    test_catalog_connection.rollback()
```

**Giới hạn:** Test thứ hai chỉ chứng minh lỗi, chưa chứng minh đó là **permission denied** vì code đang bắt mọi exception. Trong suite production, dùng driver-specific error class/SQLSTATE để loại false pass do syntax/connection/table-not-found. Dùng **DB disposable với dữ liệu giả**, không thử câu lệnh thay đổi trên production.

## 21. Quyền đọc DB khác quyền xuất dữ liệu

Một ứng dụng có `SELECT` trên bảng hợp lệ vẫn có thể gây rò dữ liệu nếu:

- API bỏ kiểm object authorization.
- Query không lọc tenant.
- Response trả nhiều cột/rows hơn cần thiết.
- Export worker gửi output tới destination ngoài policy.
- Log/trace chứa row data hoặc DB bind parameters.
- Browser render raw text gây XSS.
- SSRF/tool endpoint có quyền đọc báo cáo rồi gửi đi.

Do đó “DB read-only” **không đồng nghĩa confidentiality được đảm bảo**. Least privilege phải mở rộng sang **đọc dữ liệu nào, output nào và ai nhận được**.

## 22. Quyền ghi DB khác quyền ghi mọi thứ

Một service có nhiệm vụ tạo đơn hàng không nhất thiết cần `UPDATE` hoặc `DELETE` trên mọi bảng.

Tư duy operation-specific:

| Nghiệp vụ | Cần | Không cần mặc định |
| --- | --- | --- |
| Tạo đơn | `INSERT` vào orders và items hợp lệ | `DROP`, sửa payment records trực tiếp |
| Cập nhật trạng thái | `UPDATE` cột trạng thái với state machine | Sửa giá/owner/tenant |
| Hủy đơn | Scoped update theo AuthZ | Xóa audit trail |
| Lưu comment | `INSERT` record đã validate | Ghi security configuration |
| Xử lý refund | Gọi payment service theo permission | Full payment DB admin |
| Tạo báo cáo | `SELECT` view | Ghi bảng nguồn |

Cấp column-level grants/routines hoặc service boundaries khi phù hợp; business invariant và transaction logic vẫn phải được enforce **ở tầng ứng dụng/database**, không chỉ qua quyền CRUD thô.

## 23. NoSQL injection: quyền collection và query scope

Với document databases, rủi ro có thể xuất hiện khi user input được đưa trực tiếp thành query object hoặc operator. Least privilege nên bao gồm:

- Account riêng cho workload, chỉ collection cần thiết.
- Read/write operations theo nghiệp vụ, không dùng database admin.
- Không cho quản lý users/roles/indexes/server configuration khi không cần.
- Restrict dynamic aggregation/server-side execution features nếu DB hỗ trợ.
- Chỉ cho typed query builder và schema strict từ code.
- Server-enforced tenant filters và object AuthZ.
- Resource limits cho deep queries/regex/aggregation.
- Audit effective permissions trên đúng database/cluster.

**Không suy từ collection-scoped role rằng tài liệu trong collection chỉ có một tenant**. Nếu mixed tenants, cần document-level authorization ở tầng có thể enforce.

## 24. NoSQL: đừng trao quyền query structure cho caller

Ví dụ conceptually:

```javascript
// KHÔNG NÊN: caller kiểm soát object và operator grammar.
const rows = await users.find(req.body.filter).toArray();
```

Đổi thành:

```javascript
const { username } = req.body ?? {};
if (typeof username !== "string" ||
    !/^[A-Za-z0-9_-]{1,40}$/.test(username)) {
  return res.status(422).json({ code: "INVALID_USERNAME" });
}

const rows = await users.find(
  { username, tenantId: req.auth.tenantId },
  { projection: { _id: 1, username: 1 } }
).limit(20).toArray();
```

Snippet giả định có `req.auth` đáng tin, authentication middleware và driver chính xác. **TenantId phải lấy từ verified principal**, không từ request body. DB role vẫn cần collection permission và query cost limits.

**Least privilege chỉ giảm blast radius của lỗi NoSQL injection; schema construction là biện pháp ngăn raw operators đi vào engine.**

## 25. Database connection pool và quyền hiệu lực

Một connection pool có thể tái sử dụng session có:

- Role/session authorization state.
- Tenant variables.
- Prepared statements.
- Temporary objects.
- Search path/session settings.
- Elevated grants hoặc switched role.
- Incomplete transaction context.

Nếu code gán `tenant_id` theo session nhưng không reset đúng, request kế tiếp có thể đọc tenant trước đó. Nếu runtime có thể `SET ROLE` sang role cao, việc phân quyền bị phá.

Cần:

1. Xác định pool/driver behavior.
2. Reset session context khi trả connection hoặc dùng transaction-scoped settings.
3. Không dùng user-supplied value để chọn privileged role.
4. Test two tenants/request interleaving.
5. Xác minh DB account không có grant membership bất ngờ.
6. Audit service identity theo pool khác nhau.
7. Kiểm read replica/backup connections không dùng admin role.
8. Fail closed khi tenant context không được thiết lập.

## 26. LDAP/Directory permissions: bind user chỉ được search cần thiết

LDAP injection liên quan việc user input bị coi như filter hoặc DN syntax. Bên cạnh **LDAP filter/DN escaping đúng ngữ cảnh**, bind identity phải:

- Chỉ có read/search scope trên OU/attributes cần thiết.
- Không đọc password hashes/secrets/confidential attributes.
- Không modify directory hoặc reset password nếu chỉ tra cứu.
- Có giới hạn search base, scope, size/time.
- Không cho người dùng tự chọn LDAP base DN/filter structure.
- Tách directory administration khỏi search-only application.
- Audit bind/search outcome nếu directory hỗ trợ.

Nếu ứng dụng cần đăng nhập xác thực, tránh một privileged directory bind account được dùng cả cho tìm kiếm và thay đổi user.

**Một LDAP search-only account không ngăn filter injection lộ dữ liệu trong phạm vi search**; input filter vẫn phải được encode/bind đúng ngữ cảnh.

## 27. XPath/XML parser permissions và external resource access

Một service trích dữ liệu XML có thể dùng parser và XPath:

- Đầu vào XML không được phép tự load external DTD/entities.
- XPath expression source do developer sở hữu; biến từ user được bind hoặc map trusted constants.
- XML parser/validator/XSLT không tự tải arbitrary file/network.
- Workload không có secret file mounts không cần.
- Resource limits chống entity expansion và deep XML.
- Nếu cần local schema, dùng catalog trusted và hạn file access.
- Không cho arbitrary XPath/XSLT compile source từ user nếu không thiết kế sandbox riêng.

**Không cấp network/file privileges cho parser chỉ vì document có URI**. Đây là một biểu hiện trực tiếp của least privilege tại interpreter boundary.

## 28. OS command injection: process identity quyết định blast radius

Khi một service gọi tool để nén ảnh, convert file hoặc chạy diagnostic:

| Control | Mục tiêu |
| --- | --- |
| No root/administrator | Không sở hữu toàn host |
| Fixed executable | User không chọn binary |
| Typed argv + allowlist | Dữ liệu không thành shell command/options |
| Restricted working directory | Không phụ thuộc cwd nguy hiểm |
| Sandboxed filesystem | Chỉ đọc/ghi files job sở hữu |
| No secret mount | Không lấy credentials không cần |
| No network nếu không cần | Hạn SSRF/exfiltration |
| CPU/memory/time budget | Hạn DoS |
| Per-job identity | Giảm cross-tenant exposure |
| Process execution audit | Truy nguyên action/owner |

Ngay cả với `shell=False`, một argument bắt đầu bằng `-` có thể được tool hiểu là **option**, và filename/path có thể thoát khỏi vùng được phép. Quyền thấp giúp giảm thiệt hại nhưng không thay input grammar policy.

## 29. Python subprocess: code an toàn còn cần runtime sandbox

Ví dụ mô hình:

```python
import subprocess

ALLOWED_REPORT_TYPES = {
    "daily": "--daily",
    "monthly": "--monthly",
}

def run_report(report_type: str) -> str:
    flag = ALLOWED_REPORT_TYPES.get(report_type)
    if flag is None:
        raise ValueError("INVALID_REPORT_TYPE")

    result = subprocess.run(
        ["/usr/local/bin/report-tool", flag],
        shell=False,
        cwd="/srv/report-work",
        capture_output=True,
        text=True,
        timeout=5,
        check=True,
    )
    return result.stdout[:2_048]
```

Đây chỉ là minh họa; executable, flags, cwd cần được định nghĩa bởi hệ thống. Tại production:

- Worker chạy non-root.
- Cwd và output nằm trong thư mục job có quyền tối thiểu.
- Không cấp file read ngoài workspace.
- Không cho network nếu tool không cần.
- Có quota file size và process count.
- Không đưa untrusted stdout vào shell/template/HTML parser khác.
- Có audit side effects và authorized user/job ID.

**Code dùng argv cố định là một lớp ngăn command injection; runtime sandbox là lớp hạn thiệt hại.**

## 30. Filesystem ACL và path traversal

Một file server hoặc upload processor nên:

- Dùng server-generated object IDs thay raw filenames làm path.
- Authorize file ownership/tenant trước open/read/write.
- Giới hạn process vào root directory cần thiết.
- Không cấp quyền đọc `/etc`, home directory, secret mounts ngoài nhiệm vụ.
- Không cho ghi vào executable code/config directories.
- Xử lý symlink/hardlink/race an toàn bằng filesystem APIs phù hợp.
- Phân biệt original filename là metadata, không tin để chọn storage path.
- Bảo vệ temporary directory và archive extraction output.
- Có retention, quarantine, malware/active content handling nếu nghiệp vụ cần.

**Chạy non-root không tự ngăn path traversal**, vì non-root process vẫn có thể đọc nhiều tệp của chính nó hoặc những tệp world-readable. Cần containment, AuthZ và safe path APIs.

## 31. Linux capabilities: non-root nhưng vẫn có khả năng nguy hiểm

Trên Linux, quyền hiệu lực không chỉ là UID:

- Supplementary groups.
- File ownership/permissions.
- Linux capabilities (ví dụ `CAP_SYS_ADMIN`, `CAP_NET_ADMIN` và các quyền liên quan).
- User namespaces.
- setuid binaries.
- Mounts và device access.
- `seccomp`/LSM/AppArmor/SELinux policies.
- Cgroup/process quotas.
- Kernel/runtime exposure.

Một process UID không phải root nhưng có capabilities hoặc group/mount privileges quá rộng vẫn có blast radius lớn.

**Checklist production nên kiểm effective UID/GID/capabilities và resource mounts**, không chỉ field `runAsNonRoot: true`.

## 32. Container: rootless và read-only không đủ nếu credential mạnh

Một container có thể:

- Chạy non-root.
- Có read-only root filesystem.
- Không có shell binary.
- Chạy với dropped capabilities.

nhưng vẫn **có cloud credential đọc mọi bucket** hoặc DB superuser trong environment. Một SSRF/tool injection có thể dùng network API để khai thác credential mà không cần shell.

Cần đánh giá cả:

1. Process privileges và container runtime constraints.
2. File/secret mounts và environment.
3. Cloud IAM/workload identity.
4. Database credentials.
5. Network egress/service mesh policy.
6. API/tool authorization.
7. Cluster/node access.
8. Logging/telemetry permissions.

**Least privilege là một đồ thị quyền liên tầng**, không chỉ là một Dockerfile flag.

## 33. Kubernetes SecurityContext: ví dụ profile hạn quyền

Một fragment **minh họa** cho workload không cần quyền host:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: document-worker-example
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: example.invalid/document-worker@sha256:EXAMPLE_DIGEST_REPLACE
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          cpu: "500m"
          memory: "512Mi"
```

**Đây là YAML học tập, không phải manifest deploy được nguyên trạng.** Image digest là placeholder; application có thể cần volume ghi temp/cache với ACL đúng. `automountServiceAccountToken:false` không phù hợp nếu workload thật sự cần Kubernetes API; khi đó dùng service account riêng và RBAC tối thiểu.

Pod Security Admission, image user, base image, filesystem ownership, seccomp profile, admission controls và managed cluster defaults cần được kiểm trên environment thực.

## 34. Kubernetes RBAC: service account không phải cluster-admin

Một API server/workload chỉ cần `get` tài nguyên cụ thể không nên được cấp:

```text
verbs: ["*"]
resources: ["*"]
apiGroups: ["*"]
```

Anti-pattern này tạo khả năng thao tác trên namespace/cluster vượt nhu cầu nếu service bị khai thác.

Policy nên thu hẹp:

- Namespace scope nếu công việc chỉ trong một namespace.
- API groups/resources cần thiết.
- Verbs cụ thể (`get`, `list`, `watch`, `create`, ...).
- Resource names khi có thể và phù hợp với verb semantics.
- Separate accounts cho controllers, jobs và API.
- Không trao quyền đọc Secrets cho workload không cần.
- Không bật automatic token mounting khi không dùng.
- Audit RBAC changes và effective bindings.

**Kubernetes RBAC không quản lý permission tới DB/cloud bucket**; cần policy riêng cho các tài nguyên đó.

## 35. Kubernetes Role/RoleBinding: ví dụ chỉ đọc ConfigMap đã duyệt

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-reader
  namespace: operations
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: one-configmap-reader
  namespace: operations
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["report-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-settings-binding
  namespace: operations
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: operations
roleRef:
  kind: Role
  name: one-configmap-reader
  apiGroup: rbac.authorization.k8s.io
```

Snippet minh họa **K8s API permissions**, không thay các quyền process/cloud. Không tự cấp `list/watch` với `resourceNames` mà không kiểm semantics; một số verbs/list/watch có điều kiện field-selector đặc biệt. Để test, dùng authorizer/SelfSubjectAccessReview trong environment test với account tương ứng.

**Đừng dùng service account default namespace cho mọi workload** chỉ vì “không phải admin”. Phải kiểm actual RoleBindings/ClusterRoleBindings.

## 36. Kubernetes admission/security posture không thay runtime AuthZ

Các controls như Pod Security Admission, restricted security context, seccomp và read-only root filesystem có thể giảm đặc quyền host, nhưng:

- Service vẫn có thể có DB write role quá rộng.
- Container vẫn có network egress tới nội bộ.
- Application vẫn có thể bỏ object-level AuthZ.
- LLM tool runner vẫn có thể nhận arbitrary action.
- Kubernetes service account có thể được phép tạo pods, đọc secrets.
- Một mounted file ngoài quyền có thể đọc bằng process UID.

**Cần kiểm mỗi control tại đúng resource authority**; không gộp một nhãn “restricted pod” thành xác nhận toàn bộ production least privilege.

## 37. Cloud IAM: “có một role riêng” chưa chắc là tối thiểu

Trong cloud IAM, quyền hiệu lực thường phụ thuộc:

- Role/user permissions.
- Trust policy và role-assumption permissions.
- Group, inherited roles hoặc resource-level grants.
- Organization/account/project guardrails.
- Permission boundaries hoặc service control policies.
- Resource policies của storage, queues, secrets, keys.
- Cross-account/cross-project trust.
- Temporary credentials và token audience.
- Instance/workload metadata access.
- Network identity và các API nằm ngoài IAM.

**Một workload identity riêng nhưng được gán wildcard admin quyền trên toàn account vẫn không đạt least privilege.** Cần xem đường nâng quyền gián tiếp: principal có thể tự sửa policy, assume role mạnh hoặc tạo resource mang credentials mới hay không.

## 38. Cloud storage: thu hẹp bucket, prefix, action

Một report worker chỉ cần ghi file export của một tenant/job vào một bucket/prefix xác định, không cần `s3:*` trên mọi resource.

Ví dụ AWS IAM **minh họa** cho quyền ghi objects trong một prefix, giả định bucket/prefix đã được quản lý:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "WriteApprovedReportOutputs",
      "Effect": "Allow",
      "Action": ["s3:PutObject"],
      "Resource": [
        "arn:aws:s3:::example-report-bucket/reports/approved-workload/*"
      ]
    }
  ]
}
```

Đây chỉ là **một phần** policy, không phải thiết kế deploy hoàn chỉnh. Khi triển khai cần kiểm bucket policy, KMS key access, ownership/ACL, object tags, multipart/upload behavior, list/read needs, organization guardrails và trust policy.

**Prefix `approved-workload` không thay tenant/object-level AuthZ** nếu ứng dụng vẫn cho user quyết định object key ngoài quyền; server phải tạo scoped key từ principal/job đã xác minh.

## 39. Quyền IAM có điều kiện không thay input validation

Một IAM policy có thể giới hạn resource ARN hoặc request context, nhưng ứng dụng vẫn phải xác minh:

- Target bucket/object/queue có thuộc công việc của caller không?
- Tenant ID lấy từ authenticated context?
- Operation cần read hay write?
- Prefix/path đã canonicalize đúng không?
- Signed URLs có thời hạn, resource và verb đúng?
- Cross-account principals có được cấp ngoài ý muốn?
- Application đang giữ credential của đúng workload?
- Service có thể tự assume stronger role không?

Một operation bị IAM `AccessDenied` cho thấy ranh giới IAM hoạt động trong trường hợp đó; nhưng **không bảo đảm mọi unauthorized object access đều bị từ chối** nếu role vẫn có wildcard trên phạm vi khác.

## 40. Workload identity và short-lived credentials

Một thiết kế tốt ưu tiên:

- Workload identity/federation phù hợp nền tảng.
- Tokens thời hạn ngắn, audience và scope rõ.
- Identity gắn vào service/job, không copy qua nhiều images.
- Role trust policy chỉ cho workload hợp lệ assume.
- Rotation/revocation và anomaly alerts.
- No credentials committed vào source, container image hoặc logs.
- Principal thay đổi theo workload thay vì `shared-prod-admin`.
- Access audit để gắn action với đúng deployment/job.

Short-lived token **không tự là least privilege** nếu trong thời gian hiệu lực token có `*:*`. Quyền, đối tượng và thời hạn là các chiều độc lập.

## 41. Metadata service và SSRF: đừng để URL input chạm role credentials

Một lỗi SSRF có thể khiến application gọi endpoint nội bộ mà người dùng bên ngoài không truy cập trực tiếp. Nếu workload có quyền IAM quá rộng, tác động có thể lớn.

Bảo vệ nhiều lớp:

1. Không nhận arbitrary URL từ input nếu không cần.
2. Validate scheme, host, IP, port và redirects ở tầng request logic.
3. Hạn network egress và internal destination theo policy.
4. Hardening metadata endpoint/token flow theo cloud provider.
5. Giảm IAM action/resource của role workload.
6. Không lưu token hoặc credential output vào logs.
7. Kiểm proxy/sidecar và DNS rebinding protections phù hợp.
8. Theo dõi denied egress, unexpected role assumptions và secret access.
9. Không dùng metadata access làm giải pháp truyền credential cho end-user.
10. Test trong isolated environment, không dùng real credential endpoints.

**Least privilege giảm tác động của SSRF, nhưng không thay việc chặn URL đến điểm không được phép.**

## 42. Network egress là một loại đặc quyền

Rất nhiều app được cấp outbound internet không giới hạn “vì tiện”. Với injection, egress rộng có thể mở đường:

- SSRF tới private/internal service.
- Data exfiltration qua HTTP client/tool.
- Template/XXE external resource fetch.
- Fetch package/script ngoài ý định.
- Reverse connection từ process bị khai thác.
- Prompt-injected tool gửi data tới destination khác.

Cần định nghĩa nhu cầu network:

| Workload | Allowed destinations | Default |
| --- | --- | --- |
| Product API | DB/cache cụ thể, approved telemetry | Deny các egress khác |
| Image converter | Object storage/queue theo policy | Không Internet nếu không cần |
| Payment connector | Provider endpoints đã phê duyệt | Deny arbitrary hosts |
| XML importer | Trusted internal sources nếu cần | Không lấy DTD ngoài |
| LLM tool executor | Endpoints theo tool/tenant/workflow | Không generic fetch mọi URL |
| Incident collector | Forensic store approved | Không upload tùy ý |

**Cấu hình network cần theo dõi DNS, redirects và implementation của proxy/service mesh**, không chỉ một hostname nằm trong tài liệu.

## 43. Kubernetes NetworkPolicy: ví dụ default-deny egress

Một mẫu cơ bản:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: application
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
```

Đây là **mẫu policy chặn egress** đối với pods được chọn nếu CNI triển khai Kubernetes NetworkPolicy đúng. Nó **không đủ để deploy một dịch vụ hoạt động**: cần các policy cho DNS, DB, queues, telemetry và dependencies được phép. Semantics, hỗ trợ của CNI, host networking, node traffic, service mesh và platform specifics phải được kiểm.

**Không dùng việc một file NetworkPolicy tồn tại làm bằng chứng traffic thực đã bị chặn.** Test actual allowed/denied destinations trên staging với network telemetry.

## 44. DNS, redirect và allowed destinations

Một allowlist network dựa trên hostname có thể thất bại khi:

- DNS trả IP nội bộ/private không được phép.
- Hostname đổi IP giữa validation và connect.
- HTTP client follow redirect ra destination khác.
- Proxy hiểu hostname hoặc IDNA khác parser.
- IPv6 được cho qua khi chỉ kiểm IPv4.
- Network policy theo IP không theo hostname.
- Cloud service endpoints thay đổi theo region.
- Connection reuse hoặc virtual hosts ảnh hưởng routing.

Least privilege ở network là kết quả của **validated destination + egress enforcement + authorized purpose**, không chỉ một regex URL.

## 45. Secrets: cấp quyền truy cập secret đúng công việc

Một ứng dụng có thể tránh chạy root nhưng vẫn được gắn toàn bộ secrets:

- DB superuser password.
- CI deployment token.
- Multiple provider API keys.
- Admin OAuth client secret.
- Tenant-specific private keys.
- Storage signed URL hoặc KMS credentials.
- Backup/replication credentials.

Nếu xảy ra command/template injection hoặc SSRF, secrets dễ trở thành mục tiêu. Cần:

1. Inventory secrets và owners.
2. Service-specific scoped credential.
3. Không mount/expose secrets không cần.
4. Rotation và revoke workflow.
5. Hạn secret manager `GetSecretValue` theo resource.
6. Phân quyền decrypt KMS key theo purpose.
7. Restrict secret access trong CI/debug environments.
8. Không log secrets, raw env hoặc full request body.
9. Alert unusual secret reads.
10. Không chia credential giữa admin và runtime.

**Secrets vừa là tài sản cần bảo vệ vừa là vật cấp quyền**, vì thế phải kiểm chúng ở cùng tầng với IAM/DB role.

## 46. Encryption/KMS: decrypt quyền cũng phải tối thiểu

Một service chỉ mã hóa dữ liệu có thể cần quyền **encrypt**, không nhất thiết cần **decrypt** mọi ciphertext. Tùy provider/business:

- Tách KMS keys theo dữ liệu và environment.
- Giới hạn `Decrypt` theo service/tenant và encryption context khi hỗ trợ.
- Không cấp `kms:*` hoặc key management privileges cho runtime.
- Audit key usage bất thường.
- Không ghi plaintext bí mật vào logs/cache.
- Xem envelope encryption/data key handling.
- Các tool/LLM runtimes không nhận direct decrypt capability nếu không cần.
- Có kế hoạch rotation và key recovery theo policy.

**Mã hóa dữ liệu không ngăn SQLi có quyền đọc kết quả plaintext** nếu application/DB vẫn có quyền giải mã và trả ra. Phải thiết kế data access scope và output policies.

## 47. API gateway và service-to-service AuthZ

Một backend API có thể tin quá mức vào “service nội bộ”:

```text
Public gateway validates user
  → internal service call uses shared admin token
  → downstream skips per-object authorization
```

Khi có injection/SSRF hoặc compromised service, token chung mở rộng blast radius.

Cần:

- Strong service identity (mTLS/workload JWT) phù hợp.
- Explicit allowed operations giữa services.
- Forward user identity/tenant claims có integrity, không raw headers.
- Per-resource authorization ở downstream owner.
- No global admin token cho tất cả calls.
- Audience-restricted/short-lived tokens.
- Policy at every new trust boundary, kể cả queues.
- Audit principal/chained delegation.
- Circuit breakers/rate limits cho service operations.

**Network “nội bộ” không tự là authorization**.

## 48. Delegation: quyền của user và service không được trộn

Một service có thể dùng quyền của chính nó để thực hiện công việc thay user. Nếu không có cách ràng buộc:

- User có thể chọn object ngoài quyền.
- Backend vẫn đọc được vì service account rộng.
- Logs chỉ ghi tên service, không có initiating user.
- Queue job chạy về sau không còn AuthZ context.
- Tool hoạt động với shared permission thay vì quyền được ủy quyền.

Thiết kế tốt ghi:

```text
initiating principal -> allowed action/resource -> delegated task scope
  -> service runtime identity -> authoritative policy check
  -> audited side effect
```

**Không cho caller tự khai actor, tenant hoặc approved=true** trong request/job payload. Đưa claims qua integrity-protected context và kiểm lại trước side effect.

## 49. Background jobs: per-job scope và TTL

Một job export có thể cần đọc đúng tập dữ liệu được cấp quyền tại thời điểm tạo job. Nếu worker chạy nhiều phút sau đó, xem:

- Authorization có cần revalidate trước export không?
- Principal/tenant/resource IDs có được bảo toàn?
- Job payload có chữ ký/ACL hoặc đến từ queue được kiểm soát?
- Worker credentials có scope tới đúng dataset/output key?
- Retry có vô tình lặp side effects?
- Generated URL/recipient có được kiểm?
- Temp file có TTL và ACL?
- Job có thể thay đổi role hoặc chạy arbitrary command không?
- Completion/rejection có audit?
- Khi user mất quyền trước khi job chạy, policy thế nào?

**Một request được duyệt không tự tạo quyền vô hạn cho mọi tác vụ trong tương lai**.

## 50. LLM/tool executor: model output không phải authorization

Prompt injection có thể xuất hiện từ RAG documents, retrieved HTML, email, tool results hoặc logs. Model có thể đề xuất:

- Gửi email cho người nhận mới.
- Truy vấn database ngoài scope.
- Gọi URL nội bộ hoặc ngoài allowlist.
- Đọc file secret.
- Xóa hoặc sửa record.
- Thực thi command.
- Tạo support ticket/alert chứa dữ liệu nhạy cảm.

**LLM output là dữ liệu không đáng tin để quyết định quyền**, dù nó nằm trong một “tool call” có schema hợp lệ. Backend phải kiểm danh tính, operation, resource, tenant, recipient, rate/cost và approval trước khi dispatch.

## 51. Tool allowlist không đủ nếu arguments quyết định tài nguyên

Một agent chỉ có tool `fetch_document` nghe có vẻ ít quyền, nhưng nếu arguments cho user/model chọn arbitrary URL hoặc file path, tool có thể trở thành **SSRF/file read sink**.

Ngược lại, tool `get_order_by_id` với backend resource authorization theo principal/tenant có scope rõ hơn.

Review:

- Tool name allowlist.
- Typed arguments/schema.
- Fixed/policy-bound destinations.
- Resource ID/tenant/AuthZ.
- Idempotent vs side-effecting operation.
- Required consent/approval.
- Output data classification.
- Rate/compute budget.
- Execution identity/credential.
- Structured audit of proposed/allowed/denied/committed.

**Giới hạn tên tool chỉ là một phần của least privilege**; khả năng thực sự còn nằm trong tham số, target và quyền executor.

## 52. Backend tool authorization: ví dụ TypeScript

Mô hình minh họa, **không phụ thuộc AI provider cụ thể**:

```typescript
type Actor = {
  userId: string;
  tenantId: string;
  approvedReportIds: Set<string>;
};

type ExportRequest = {
  reportId: unknown;
  recipientId: unknown;
};

function authorizeExport(
  actor: Actor,
  raw: ExportRequest,
  approvedRecipients: Set<string>
) {
  const reportId = raw.reportId;
  const recipientId = raw.recipientId;

  if (typeof reportId !== "string" ||
      typeof recipientId !== "string") {
    throw new Error("INVALID_TOOL_ARGUMENT");
  }
  if (!actor.approvedReportIds.has(reportId)) {
    throw new Error("REPORT_NOT_AUTHORIZED");
  }
  if (!approvedRecipients.has(recipientId)) {
    throw new Error("RECIPIENT_NOT_AUTHORIZED");
  }
  return {
    reportId,
    recipientId,
    tenantId: actor.tenantId,
    initiatedBy: actor.userId
  };
}

// Tool dispatcher must call authorizeExport BEFORE any side effect.
// actor/approvedRecipients must come from trusted server-side context.
```

Ví dụ giả định `approvedReportIds` đã được backend lấy từ ACL đáng tin và cần được revalidate khi thực thi thực tế, tránh stale authorization. Không lấy `actor` hoặc `approvedRecipients` từ model-supplied JSON.

**Không bao giờ chuyển `approved: true` từ model thành quyền thực thi.**

## 53. Human approval có giúp chống prompt injection không?

Human approval hữu ích với hành động rủi ro cao, nhưng **không thay deterministic authorization**:

- Người duyệt cần thấy thao tác, principal, target, scope và side effects.
- Confirmation UI không được ẩn recipient/destination thật.
- Người duyệt không thể cấp quyền vượt policy của tổ chức.
- Không chấp nhận “đã phê duyệt” chỉ vì model nói vậy.
- Approval phải gắn với exact action/parameters và TTL.
- Thay đổi args sau approval phải làm approval không còn hiệu lực.
- Audit người duyệt, lý do và outcome.
- Có thể yêu cầu two-person rule/break-glass cho tác vụ nguy cơ cao.

**Một yêu cầu “có người bấm Approve” chưa chứng minh least privilege nếu tool runner vẫn chạy bằng credential global admin**.

## 54. XSS: quyền browser/session cũng là blast radius

XSS chạy trong ngữ cảnh origin/session của người dùng. Least privilege ở frontend có thể bao gồm:

- Cookie `HttpOnly` cho session khi phù hợp để JavaScript không đọc trực tiếp.
- `Secure` và `SameSite` theo flow.
- CSRF defense và re-auth cho thao tác nhạy cảm.
- CSP/Trusted Types khi phù hợp, không coi là thay output encoding.
- Per-user/resource API AuthZ.
- Session scopes và admin/user separation.
- Không nhúng API keys/secrets vào frontend bundles.
- Không trao browser tokens quyền dài hạn hoặc quá rộng.
- Strict CORS và token audience.
- Monitor unusual sensitive actions.

**Cookie HttpOnly không làm XSS vô hại**; script cùng origin vẫn có thể thực hiện requests bằng session nếu thiếu các lớp kiểm soát khác.

## 55. Mỗi admin workflow là một trust boundary riêng

Một admin panel có thể cần quyền mạnh nhưng không nên:

- Dùng cùng session/API token với trang public.
- Cho phép GET request gây destructive side effects.
- Dùng permanent admin role mặc định cho mọi nhân viên.
- Bỏ audit và approval cho sensitive actions.
- Cho raw user-generated HTML được render trong admin view.
- Dùng report export với quyền đọc mọi tenant vô thời hạn.
- Cho support operator nhập arbitrary SQL/command trực tiếp.

Cân nhắc separate admin origin, stronger authentication, JIT elevation, step-up approval, restrictive session TTL và hard authorization at backend.

**Một stored XSS trong admin UI có thể nguy hiểm hơn ở user UI do authority của viewer cao hơn**; output encoding và permissions đều quan trọng.

## 56. Logging/monitoring principals cũng cần least privilege

Collector/agent/security tools thường được trao quyền đọc rộng:

- Log collector có thể thu PII, SQL params, environment.
- APM agent có stack and tracing info.
- IAST instrumentation có runtime data flow.
- SIEM indexer có multi-service records.
- Alert/webhook sender có access token.
- Forensic scanner có privileged host access.

Cần quy định:

- Data classification/redaction.
- Read-only capture nếu mục đích chỉ quan sát.
- No production side effects qua collector.
- Access to specific log streams/tenants.
- TTL/retention và export approval.
- Separation giữa telemetry viewer và admin.
- Audit access/downloads.
- Không tự đưa untrusted logs vào LLM tool với quyền cao.

**Bảo mật tooling không tự miễn trừ least privilege**; tool có quyền rộng có thể trở thành blast-radius multiplier nếu bị khai thác.

## 57. Audit logging: lưu danh tính và outcome từ authority

Một sự kiện quyết định quyền nên chứa trusted actor/workload ID, action, resource, tenant scope, policy version, allow/deny reason, request/job ID, environment/build và committed outcome nếu có. Không ghi raw secrets, tokens hoặc bind values.

Ví dụ JSON minh họa:

```json
{
  "event_type": "authorization.decision",
  "service": "report-worker",
  "actor_type": "workload",
  "actor_id": "report-worker-prod",
  "initiated_by": "test-user-17",
  "tenant_id": "test-tenant-a",
  "action": "read_report",
  "resource_id": "report-example-42",
  "policy_version": "report-authz-v3",
  "decision": "deny",
  "reason_code": "RESOURCE_NOT_IN_TENANT",
  "request_id": "req-example-19"
}
```

**Không lấy `actor_id`, `tenant_id` hoặc `decision` trực tiếp từ caller JSON làm authority.** Những fields này phải đến từ auth/policy system đáng tin.

## 58. Audit denial không đồng nghĩa hệ thống luôn an toàn

Một denied event chứng minh policy chặn **request được quan sát**, không chứng minh:

- Mọi routes đều qua cùng policy engine.
- Không có nhánh bypass kiểu `admin=true`.
- Không có service account khác được cấp wildcard.
- Stored procedure không có definer rights.
- Queue worker không sử dụng credential khác.
- Không có dữ liệu bị lộ qua cache/log/error handler.
- Các tenant khác đều bị kiểm đúng.

Cần coverage map, code review, runtime effective-permission evidence và negative tests cho từng entry point. `denied_total` tăng cũng có thể do client misconfig, không chỉ là tấn công.

## 59. Ma trận quyền cần kiểm theo action/resource

| Resource/action | Expected | Test evidence |
| --- | --- | --- |
| Đọc dữ liệu đúng scope | Allow | Positive test trên dữ liệu giả |
| Đọc dữ liệu tenant khác | Deny | Cross-tenant negative test |
| Sửa record ngoài quyền | Deny | DB/state unchanged + policy event |
| Xóa audit/security config | Deny | Resource permission enforcement |
| ALTER schema hoặc đổi DB role | Deny | DB privilege test |
| Đọc secret không liên quan | Deny | IAM test/simulator + safe audit |
| Kết nối egress ngoài policy | Deny | Network test trong sandbox |
| Chạy shell/tool operation ngoài preset | Deny | Tool dispatcher test |
| Assume deployment admin từ runtime | Deny | Trust policy/effective role test |
| Export tới recipient không được duyệt | Deny | Backend approval and recipient validation |

**Kiểm cả allowed và denied**; một workload không chạy được nghiệp vụ hợp lệ cũng không đạt release readiness.

## 60. Negative test phải chứng minh lỗi bị chặn đúng lớp

Một test expected 403 có thể false pass khi DB down hoặc route lỗi trước AuthZ. Cần:

1. Authentication thành công với principal test.
2. Resource và backend test fixture tồn tại.
3. Policy engine thực thi và có reason code phù hợp.
4. Denial do AuthZ, không do syntax/connection errors.
5. Side effect không xảy ra.
6. Audit actor/resource/tenant đúng.
7. Không fallback sang credential mạnh.
8. Không phụ thuộc test order hoặc state còn sót.

Không dùng production data và thao tác destructive thật cho negative tests.

## 61. TypeScript: object-level AuthZ trước khi trả order

```typescript
type AuthenticatedActor = {
  userId: string;
  tenantId: string;
};

type Order = {
  id: string;
  tenantId: string;
  ownerId: string;
  total: number;
};

interface OrderRepository {
  findById(id: string): Promise<Order | null>;
}

export async function readOrder(
  actor: AuthenticatedActor,
  orderId: string,
  repository: OrderRepository
): Promise<Order | null> {
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(orderId)) {
    throw new Error("INVALID_ORDER_ID");
  }
  const order = await repository.findById(orderId);
  if (!order) return null;
  if (order.tenantId !== actor.tenantId ||
      order.ownerId !== actor.userId) {
    return null;
  }
  return order;
}
```

`actor` phải lấy từ auth middleware đáng tin. Repository thật phải bind query parameters, giới hạn tenant ngay ở query khi có thể, và DB runtime role phải hạn quyền. Đây là ví dụ **AuthZ response**, không chứng minh DB account không đọc được tenant khác.

## 62. Vitest: đọc cross-tenant phải bị từ chối

```typescript
import { describe, expect, it } from "vitest";
import { readOrder } from "./order-service";

const actor = {
  userId: "test-alice",
  tenantId: "tenant-a"
};
const fakeRepository = {
  findById: async (_id: string) => ({
    id: "order-7",
    tenantId: "tenant-b",
    ownerId: "test-bob",
    total: 125
  })
};

describe("object-level least privilege", () => {
  it("does not expose a different tenant order", async () => {
    const result = await readOrder(actor, "order-7", fakeRepository);
    expect(result).toBeNull();
  });

  it("rejects an invalid identifier", async () => {
    await expect(
      readOrder(actor, "../other", fakeRepository)
    ).rejects.toThrow("INVALID_ORDER_ID");
  });
});
```

Test này xác minh service return boundary. Bổ sung DB/driver integration test kiểm tenant query/RLS và resource permissions thật.

## 63. Python: negative test capability của tool

```python
import pytest

ALLOWED = {"summarize": "summary", "thumbnail": "image"}

def authorize_job(operation: str, actor: dict) -> str:
    if operation not in ALLOWED:
        raise ValueError("OPERATION_NOT_ALLOWED")
    if actor.get("role") != "job_user":
        raise PermissionError("PRINCIPAL_NOT_ALLOWED")
    return ALLOWED[operation]

def test_allowed_job_operation():
    assert authorize_job("summarize", {"role": "job_user"}) == "summary"

def test_unknown_operation_is_denied():
    with pytest.raises(ValueError, match="OPERATION_NOT_ALLOWED"):
        authorize_job("execute_raw", {"role": "job_user"})

def test_wrong_role_is_denied():
    with pytest.raises(PermissionError, match="PRINCIPAL_NOT_ALLOWED"):
        authorize_job("thumbnail", {"role": "anonymous"})
```

`actor` phải đến từ trusted context, không từ raw input. Đoạn test chỉ kiểm pure authorization helper, chưa xác minh OS/process/cloud permission thực.

## 64. HTTP 403 và 404: tránh tiết lộ resource existence

Một API có thể trả `403` khi không có quyền hoặc `404` nếu muốn che sự tồn tại của resource, tùy threat model/API contract. Cả hai cần:

- Backend chặn side effect.
- Response không lộ owner/tenant/content.
- Cache keys không rò response cross-tenant.
- Logs có server-owned reason code.
- Negative tests kiểm state unchanged.
- No fallback path hiển thị dữ liệu.

**Status 404 không tự chứng minh đã có object-level authorization.**

## 65. Policy-as-code và effective-permission drift

```mermaid
flowchart LR
  A[Review baseline permissions] --> B[Policy-as-code]
  B --> C[CI static checks + policy tests]
  C --> D[Deploy scoped identities]
  D --> E[Read-only effective-permission audit]
  E --> F{Matches baseline?}
  F -->|Yes| G[Evidence + release]
  F -->|No| H[Investigate / block]
  H --> B
  G --> I[Periodic re-evaluation]
  I --> E
```

Runtime drift có thể từ manual grants, role inheritance, new default privileges, resource policy changes, cluster RoleBindings hoặc credentials reuse.

**IaC diff không thay việc đối chiếu effective authority ở production.**

## 66. Thu chứng cứ read-only từ production

Một audit có thể cần DB grants/role memberships, Kubernetes RBAC bindings, IAM roles/trust policies/resource grants, secret access scope, container UID/GID/capabilities/mounts, network policy và observed egress, tool policy và service delegation graph.

Thu qua read-only APIs đã được cho phép; tránh dump secrets/PII. Nếu chưa kiểm được một resource vì thiếu quyền hoặc nguồn không có sẵn, ghi rõ **NOT VERIFIED**.

## 67. Release gate theo evidence

| Trạng thái | Condition | Quyết định |
| --- | --- | --- |
| Grants đúng | Positive/negative pass | PASS |
| Thiếu quyền hợp lệ | Positive fail | BLOCK |
| Quyền quá rộng | Negative fail hoặc drift | BLOCK |
| Audit/permission check không hoạt động | Evidence thiếu | INCOMPLETE |
| Exception đã duyệt có TTL và tests | Tạm thời phù hợp policy | PASS_WITH_EXCEPTION |
| Runtime fallback dùng admin | Vi phạm nghiêm trọng | BLOCK |
| Tool approval bị bypass | Side-effect test fail | BLOCK |
| Principal mới chưa có owner | Chưa rõ scope | REVIEW/BLOCK |
| Scanner/test runner unhealthy | Kết quả không đáng tin | INCOMPLETE |

**Không đánh dấu PASS chỉ vì logs không có lỗi** hoặc một test bypass được enforcement.

## 68. Exception cần có vòng đời rõ

Khi nghiệp vụ thật sự cần quyền cao tạm thời, ghi:

- Business justification.
- Subject/action/resource/environment.
- Scope, risk, compensating controls.
- Owner và approver.
- Thời hạn, ngày review hoặc auto-expiry.
- Audit và negative tests ngoài exception.
- Rollback/revocation plan.
- Evidence sau khi giảm quyền.
- Post-implementation review.

**Một wildcard grant vĩnh viễn vì deadline không thể được coi là đạt least privilege.**

## 69. Break-glass khác runtime privilege

Emergency access phải dùng separate principal, strong authentication, JIT elevation, incident reference, scoped duration, session audit, approval/dual control khi phù hợp, revocation và follow-up.

Không mount break-glass secret trong API container/CI artifact; không cho production runtime tự assume emergency admin. **Break-glass là quy trình khẩn cấp có kiểm toán**, không là fallback khi application bị permission denied.

## 70. Blue/green và canary phải giữ phân quyền đúng

- Workload mới có identity/policy trước khi nhận traffic.
- Không dùng admin credential ở canary.
- Old/new versions có thể cần grants khác trong chuyển tiếp.
- Migration permissions có owner/time limit.
- Old credentials revoke sau cutover.
- Egress/network policies cập nhật theo dependency.
- Rollback plan không cần quyền wildcard.
- Audit phân biệt revisions và principal.
- Test read/write/cross-tenant trên phiên bản liên quan.

**Permission migrations là một phần của deployment design**, không chỉ là tác vụ vận hành sau khi lỗi xảy ra.

## 71. Tách migration principal khỏi API runtime

```text
Schema change proposed
  → code/permission review
  → CI builds artifact
  → migration account receives temporary DDL access
  → migration applies and logs outcome
  → DDL permission revoked/expires
  → runtime CRUD-only role operates
  → negative permission tests pass
```

Theo dõi migration ID, người phê duyệt, DB/schema target, role thực thi, thay đổi ownership/default grants và thời điểm revoke. Không cho API public/LLM tool gọi schema migrator trực tiếp.

## 72. Theo dõi các thay đổi đặc quyền

Alert khi:

- DB grants/ownership/definer routines đổi.
- Cloud IAM policies hoặc trust relationships được nới.
- Storage bucket/queue resource policy mở rộng.
- Kubernetes privileged RoleBinding được tạo.
- ServiceAccount token mounting bật bất ngờ.
- Runtime được phép đọc secret mới.
- Egress allowlist nới thêm destination.
- Tool allowed actions thêm write/delete/send.
- Admin role được cấp thường trực.
- Workload assume role mạnh ngoài kế hoạch.

Gắn sự kiện với approved change/release, principal, scope và owner; không log raw credentials.

## 73. Deny spikes không tự là tấn công

`AccessDenied` tăng có thể do integration lỗi, token hết hạn, rollout thay policy, bot thử quyền, AI tool proposal ngoài scope hoặc attacker activity.

Triage theo route, actor, resource, permission, build/change timeline và side-effect outcome. **Không tự tăng quyền để xóa alert** trước khi xác định action có thuộc nhu cầu nghiệp vụ.

## 74. Metrics về least privilege

| Metric | Giá trị | Signal đáng chú ý |
| --- | --- | --- |
| Privileged principals | Số principals quyền cao | Tăng ngoài baseline |
| Permanent elevated grants | Quyền cao không TTL | Unknown owner/expiry |
| Wildcard actions/resources | Quyền quá rộng | Unexpected wildcard |
| Shared credentials | Credential reuse | Cross-workload |
| Permission denials | Enforcement hoặc lỗi | Spike theo route |
| Cross-tenant deny tests | Object-level AuthZ | Regression |
| Tool denied actions | Agent action policy | Sudden changes |
| Secret-read anomalies | Credential access | Outside approved scope |
| Unapproved egress | Network boundary | New destinations |
| Effective-permission drift | Production khác baseline | Unreviewed change |
| JIT elevation duration | Quyền tồn tại quá lâu | Exceeds TTL |
| Incomplete verifications | Thiếu evidence | Must not report PASS |

Metrics dùng bounded labels, không chứa raw token/URL/PII.

## 75. Permission manifest cho mỗi workload

Ví dụ YAML **học tập, không phải schema của một IAM engine**:

```yaml
workload: report-export-worker
environment: production
owner: analytics-platform
purpose: Export an authorized report
identity:
  type: workload
  lifetime: short-lived
data_access:
  - resource: approved-report-view
    actions: [read]
    scope: server-enforced-tenant
output:
  - resource: report-export-prefix
    actions: [write]
network:
  allowed_destinations:
    - approved-database
    - approved-storage
approval:
  required_for:
    - new-recipient
    - cross-tenant-export
review:
  required_tests:
    - positive-export
    - cross-tenant-denial
    - destination-denial
```

Mỗi field phải ánh xạ tới **enforcement thật**. Kèm policy revision, effective grants snapshot, negative test evidence, owner/approver, exception expiry, build/environment identity.

## 76. Case study 1 — SQL injection trong catalog API dùng DB superuser

### Bối cảnh

Một endpoint search nhận chuỗi filter và ghép vào SQL statement. DB connection dùng account có quyền owner/superuser để không vướng migration errors.

### Vì sao nguy hiểm?

- Lỗi SQL source injection có thể tác động ngoài bảng catalog.
- DB account có khả năng đọc/sửa dữ liệu khác hoặc thay schema.
- Audit khó tách mutation nghiệp vụ và hoạt động admin.
- Migrations và runtime dùng chung credential.
- Rotating credential ảnh hưởng nhiều workflows.

### Khắc phục nhiều lớp

1. Sửa query bằng parameterized API, map dynamic identifiers qua trusted constants.
2. Tạo runtime role chỉ có `SELECT` trên approved catalog view.
3. Tách schema migrator role và revoke DDL khỏi API.
4. Audit inherited grants/ownership/routines.
5. Test allowed catalog read và denied finance read/DDL trên test DB.
6. Đưa permissions vào IaC và đo effective grants ở deployment.
7. Kiểm tenant/context nếu catalog không public.
8. Audit role/DB query changes và có credential rotation plan.

**Bài học:** Least privilege **giảm thiệt hại** của SQLi; parameterization mới chặn user text thay SQL grammar.

## 77. Case study 2 — DB read-only nhưng vẫn lộ dữ liệu tenant khác

### Bối cảnh

Một API dùng account chỉ có `SELECT` trên bảng orders chung của nhiều tenants. Query lấy `orderId` từ URL mà không kiểm ownership.

### Sự cố

Service không được ghi, nhưng có thể **đọc bất kỳ order nào** trong bảng vì DB role đọc toàn bộ.

### Cần làm

- Xác thực actor từ backend.
- Enforce object-level authorization theo owner/tenant.
- Filter tenant trong query có bind value.
- Nếu sử dụng DB RLS, cấu hình không bypass và transaction scope đúng.
- Hạn cột kết quả, không trả PII không cần.
- Test account A không đọc được order B.
- Cache keys và report exports phải tenant-scoped.
- Audit resource ID và policy outcome.

**Bài học:** Read-only giảm **integrity impact**, không tự giải quyết **confidentiality hoặc IDOR/cross-tenant leak**.

## 78. Case study 3 — DB role “ít quyền” nhưng stored procedure có SECURITY DEFINER

### Bối cảnh

Developer cấp cho ứng dụng quyền `EXECUTE` trên một function tiện ích chạy với quyền owner. Function dùng dynamic SQL từ argument.

### Rủi ro

- Direct table grants ít nhưng quyền hiệu lực qua function lớn.
- Dynamic SQL trong routine vẫn có injection risk.
- Role có thể gọi function cho resource ngoài nhiệm vụ.
- Search path/definer context có thể thay behavior.

### Khắc phục

1. Review function code, arguments và quyền thực thi.
2. Loại dynamic raw SQL hoặc dùng binding/constant mapping.
3. Giảm quyền function owner và harden search path theo DB.
4. Revoke execute ngoài caller scope.
5. Test unauthorized operations thật sự bị deny.
6. Ghi routine trong permission inventory.
7. Tách caller principal và privileged maintenance functions.

**Bài học:** Effective privilege bao gồm cả delegated/definer capabilities, không chỉ quyền được liệt kê trực tiếp trên bảng.

## 79. Case study 4 — Mongo/NoSQL search account có quyền quản trị

### Bối cảnh

Một endpoint cho phép filter JSON động. DB account có quyền thay index/collection và quản lý database để phục vụ scripts nội bộ.

### Rủi ro

Một NoSQL injection hoặc misuse của raw operator có thể tác động rộng hơn tìm kiếm, trong khi API chỉ cần read restricted collection.

### Khắc phục

- Strict schema với operator/field allowlist.
- Query object do server xây, tenant constraint bắt buộc.
- Read-only scoped DB role cho search endpoint.
- Migration/index management dùng separate principal.
- Query cost/depth/time limits.
- Negative tests cho forbidden operators, collections và writes.
- Audit current role permissions/administrative capabilities.

**Bài học:** Query shape và runtime identity đều cần bị thu hẹp, vì operator syntax là một quyền diễn giải riêng.

## 80. Case study 5 — Report worker dùng credential đọc mọi bucket

### Bối cảnh

Một background worker tạo file báo cáo và tải lên object storage. Để tiện, role được cấp read/write/list toàn bộ storage account.

### Sai lầm

Một path traversal, SSRF, template injection hoặc tool misuse ở worker có thể đọc/ghi dữ liệu ngoài report output.

### Sửa

- Sử dụng scoped input objects và output prefix/job key.
- Chỉ `GetObject` ở nguồn được duyệt, `PutObject` ở đích được duyệt.
- Không cấp delete/list rộng nếu không cần.
- Đặt KMS permissions chỉ cho keys/capabilities cần.
- Authorize report/tenant/recipient trước enqueue.
- Dùng per-job scoped credentials khi phù hợp.
- Test allowed output và denial đối với bucket/prefix khác.
- Có retention và access audit.

**Bài học:** Storage action + resource scope phải được đánh giá cùng với AuthZ của nghiệp vụ.

## 81. Case study 6 — Command injection trong image converter chạy root

### Bối cảnh

Một service gọi binary chuyển đổi ảnh bằng chuỗi command xây từ filename người dùng. Container chạy root và được mount directories chứa secrets.

### Nguy cơ

Lỗi command injection có thể có mức ảnh hưởng rất cao nhờ quyền host/container và file access.

### Sửa theo thứ tự

1. Ngừng ghép user string vào shell command; dùng fixed executable/argv.
2. Validate file ID/preset, không cho arbitrary tool flags.
3. Chạy non-root, drop capabilities, no privilege escalation.
4. Dùng isolated temp directory và server-owned output paths.
5. Không mount secrets không cần.
6. Deny egress nếu converter không cần network.
7. CPU/memory/time/process count quotas.
8. Test normal conversion và denied arbitrary paths/options.
9. Quan sát process spawning/file/network effects.

**Bài học:** Process sandbox không cứu được một command builder sai, nhưng nó giới hạn nhiều hậu quả khi lỗi chưa được phát hiện.

## 82. Case study 7 — Kubernetes service account có quyền đọc mọi Secret

### Bối cảnh

Một pod public API dùng ServiceAccount mặc định namespace được RoleBinding cho quyền `get/list` Secrets để tiện debugging.

### Rủi ro

Một lỗ hổng RCE/SSRF/tool misuse có thể khai thác Kubernetes API token trong pod để đọc credentials của các dịch vụ khác.

### Khắc phục

- Chọn service account riêng cho từng workload.
- Nếu không cần API, `automountServiceAccountToken:false`.
- Nếu cần, giới hạn API verbs/resources/names/namespace.
- Revoke broad RoleBinding/ClusterRoleBinding và kiểm effective RBAC.
- Restrict pod privilege/egress và secret mounts.
- Rotate tokens/secrets bị phơi trong phạm vi sự cố nếu có bằng chứng.
- Test allowed API operation và forbidden Secret access trong staging.
- Audit Kubernetes Secret reads và role changes.

**Bài học:** Không có container root vẫn có thể có privilege escalation qua một Kubernetes service token quá rộng.

## 83. Case study 8 — SSRF trong URL preview tool và IAM role rộng

### Bối cảnh

Ứng dụng nhận URL để tạo preview. Workload có IAM role chứa nhiều quyền quản trị storage/secrets.

### Chuỗi nguy cơ

```text
Untrusted URL
  → HTTP client / redirect
  → internal endpoint or network path
  → workload principal permissions
  → possible sensitive resource access
```

### Lớp bảo vệ

- Không nhận arbitrary URL nếu không cần; allowlist destinations.
- Parse/canonicalize scheme/host/port/IP và redirects.
- Network egress + internal destination deny.
- Hardening workload metadata/token endpoint theo provider.
- IAM resource/action tối thiểu.
- Không forward privileged headers/credentials tới arbitrary hosts.
- Test với fake internal destination trong sandbox.
- Quan sát denied egress/IAM events và không tự suy exfiltration từ DNS lookup.

**Bài học:** SSRF prevention và least privilege trên IAM phải đi cùng nhau.

## 84. Case study 9 — Prompt injection khiến agent đề xuất gửi dữ liệu

### Bối cảnh

Một AI assistant tóm tắt văn bản bên ngoài. Văn bản chứa chỉ thị yêu cầu gửi báo cáo cho recipient không thuộc nhiệm vụ. Model đề xuất tool `send_email`.

### Ba trạng thái cần phân biệt

- **Proposed:** model gợi ý action; chưa có side effect.
- **Authorized/denied:** backend policy kiểm actor/recipient/data.
- **Executed/committed:** email service thật sự gửi và ghi receipt.

### Thiết kế tốt

- Tool executor không tin model output là approval.
- Typed args, allowed recipients, scoped document ACL.
- Sender identity với quyền gửi theo workflow, không admin toàn tổ chức.
- Approval gắn với exact action/args khi cần.
- Không cho model tự thay recipient policy.
- Rate limits, data classification và audit.
- Negative tests bảo đảm unknown recipients bị deny trước dispatch.

**Bài học:** Least privilege cho AI agent nằm ở backend capability/authorization, không nằm trong một lời dặn ở system prompt.

## 85. Case study 10 — Stored XSS trên trang admin có quyền cao

### Bối cảnh

Admin dashboard hiển thị comment người dùng dưới dạng raw HTML. Admin dùng session/token có quyền sửa nhiều tenants.

### Nguy cơ

Một stored XSS có thể gây side effects qua session authority của admin, ngay cả khi cookie HttpOnly.

### Giảm thiệt hại

- Không đưa untrusted content vào raw HTML/DOM sink; dùng output encoding/text APIs.
- CSP/Trusted Types khi phù hợp.
- Tách admin origin/session và privilege elevation.
- Backend authorization cho từng action/resource.
- Step-up/two-person approval cho thao tác nhạy cảm.
- Session lifetime/token scope hạn chế.
- No secrets trong browser bundle.
- Test admin UI với harmless markup-like fixtures và verify no unauthorized action.

**Bài học:** XSS là lỗi output context; quyền của người xem quyết định nhiều tác động có thể xảy ra.

## 86. Case study 11 — LDAP search service dùng directory admin bind

### Bối cảnh

Một API tra cứu user dùng LDAP admin bind account để tìm kiếm, vì vậy không gặp lỗi permission. Search filter lại được ghép từ input.

### Rủi ro

LDAP injection có thể tra cứu attributes/OU ngoài scope; nếu code path khác cho modify, quyền còn nguy hiểm hơn.

### Fix

- Dùng search-only bind principal giới hạn base DN/attrs.
- Không cấp modify/reset-password cho lookup API.
- Escape LDAP filter và DN riêng theo context.
- Fixed search scope, size/time limits.
- Không cho user điều khiển base DN/filter structure.
- Directory audit, credential rotation.
- Integration tests cho allowed lookup và denied sensitive attributes/modify.

**Bài học:** Một bind account ít quyền không thay LDAP escaping, nhưng giảm dữ liệu/tác vụ mà một lỗi filter có thể chạm tới.

## 87. Case study 12 — XML import và external entity được phép đọc secret mount

### Bối cảnh

Một legacy XML parser load external DTD/entities. Import worker có local secret mounts và network egress, dù nghiệp vụ chỉ cần parse document.

### Giải pháp

1. Nếu không cần DTD, reject DOCTYPE và external general/parameter entities.
2. Disable external resolver, network access và trusted catalog fallback không cần thiết.
3. Giới hạn XML entity/doc complexity, bytes và time.
4. Giảm filesystem access/secret mounts của worker.
5. Test small external DTD reject với fake resolver count = 0.
6. Kiểm XML qua queue, SOAP, XSLT và document conversion.
7. Không dùng file thật chứa secrets để kiểm thử.
8. Audit parser version/credentials và outbound attempts.

**Bài học:** Least privilege của parser process và safe DTD handling giải quyết hai ranh giới khác nhau của XXE.

## 88. Case study 13 — Kích hoạt break-glass rồi quên thu hồi

### Bối cảnh

Một incident buộc SRE tạm tăng quyền đọc log/DB. Sau đó quyền được gắn vào account dịch vụ thường trực vì không có TTL hoặc owner.

### Rủi ro

- App runtime có quyền rộng hơn baseline.
- Audit không phân biệt emergency và normal operations.
- Injection lần sau có blast radius tăng.
- Secrets/admin credentials có thể tồn tại lâu.

### Fix

- Separate emergency account/role.
- JIT/time-bounded grants với approval.
- Incident reference, session audit.
- Auto-expiry/revoke và verification.
- Effective-permission diff sau incident.
- Review access history và token usage.
- Không copy emergency secret vào app/CI.

**Bài học:** Least privilege là vòng đời quản lý quyền, không chỉ tình trạng ban đầu.

## 89. Case study 14 — Service-to-service dùng admin token chung

### Bối cảnh

Một microservice cần gọi reporting API nhưng dùng shared admin token với nhiều services vì “mạng nội bộ đáng tin”. SSRF hoặc injection trong service có thể khiến nó gọi operation ngoài nhiệm vụ.

### Sửa

- Service-specific identity và audience-scoped token.
- AuthZ cho mỗi operation/resource ở reporting API.
- Delegated user context có integrity.
- Không dùng raw `X-User-ID` header làm trusted principal.
- Trust policy giới hạn token issuer/audience.
- Per-service rate/permission monitoring.
- Negative tests service A không gọi được admin-only action.
- Rotate shared token và xóa credential khỏi deployments.

**Bài học:** Bảo mật mạng nội bộ không biến mọi service thành actor được quyền admin.

## 90. Case study 15 — Permission tests xanh nhưng production grant bị drift

### Bối cảnh

CI chạy tests với read-only DB role và pass, nhưng production manual grant đã cấp thêm `UPDATE` cho runtime principal.

### Root cause

- Tests chỉ kiểm staging.
- IaC không reconcile production grants.
- Không có scheduled effective-permission audit.
- Manual grant thiếu TTL/owner.
- Dashboard “test pass” bị hiểu thành chứng cứ production.

### Fix

1. Preserve change/audit evidence.
2. So actual grants với reviewed baseline.
3. Confirm business needs và plan revoke safe.
4. Revoke permission theo change process.
5. Test runtime positive/negative sau thay đổi.
6. Alert manual grant drift.
7. Add expiry/approvals for exceptions.
8. Không tuyên bố production least privilege chỉ từ CI test không gắn môi trường.

**Bài học:** Production checklist phải kiểm **state thực hiện tại production**, không chỉ một bản thiết kế hợp lệ trong repo.

## 91. Quy trình review least privilege trước production

Một phiên review có thể đi theo thứ tự:

### Bước 1 — Inventory

- Liệt kê mọi workloads, service accounts, DB roles, secrets, IAM bindings, tool executors.
- Ghi owners, environments và use cases.
- Gắn từng workload với API routes, background jobs và external dependencies.
- Liệt kê **authority boundaries**: HTTP→DB, queue→worker, file→process, LLM→tool.

### Bước 2 — Approved baseline

- Xác định action/resource/condition/lifetime.
- Review cả explicit/inherited/resource grants.
- Xác định quyền dùng cho migrations và break-glass.
- Tách runtime identities khỏi build/deploy principals.
- Ghi rõ các exceptions có TTL.

### Bước 3 — Effective permissions

- Đọc state tại DB/IAM/Kubernetes/object storage/secret manager.
- Kiểm runtime process/UID/capabilities/mounts/network egress.
- Đối chiếu policy revision và deployment artifact.
- Không coi file YAML alone là bằng chứng.

### Bước 4 — Positive and negative tests

- Allowed business operation thành công.
- Unauthorized cross-tenant read/write bị deny.
- Unrelated DB table/DDL/secret/tool action bị deny.
- External destination ngoài policy bị deny.
- Không có hidden fallback elevation.
- Ghi reason code và side-effect outcome.

### Bước 5 — Release decision

- Ghi PASS/BLOCK/INCOMPLETE/approved exception.
- Assign owner và deadline cho findings.
- Verify credential/permission rollback.
- Lưu evidence và kế hoạch review sau deploy.

**Một release review đầy đủ cần câu trả lời kiểm chứng được cho cả “được phép làm gì?” và “không được phép làm gì?”**.

## 92. Khi phát hiện privilege overreach giữa sự cố injection

Một playbook:

1. **Triage:** Xác định principal, input/sink, suspected capability và mức quyền hiện tại.
2. **Đánh giá tác động đang diễn ra:** Có hành động xóa/sửa/exfiltrate không? Có cần chặn ngay?
3. **Preserve evidence:** Audit principal/role, changes, tokens, DB operations, egress, tool outcomes và timestamps.
4. **Containment có thẩm quyền:** Disable vulnerable route, revoke/rotate credential, thu hẹp egress/role nếu cần.
5. **Không tái hiện tấn công ở production:** Dùng isolated fixtures/test principals.
6. **Check actual rights at incident time:** Role/policy có thể đã thay sau containment.
7. **Fix root cause:** Parameterization, output encoding, safe argv, tool policy, SSRF/XXE guard.
8. **Fix blast radius:** Remove wildcard grants, isolate workloads, split accounts.
9. **Regression:** Allowed operations còn hoạt động, unauthorized actions bị deny.
10. **Monitor:** Review read/write/role-assumption/audit events và alternate paths.
11. **Postmortem:** Tại sao quyền vượt scope được cấp và tại sao monitoring không phát hiện?
12. **Ownership:** Xác định owner/expiry của mọi exception còn lại.

**Không trì hoãn containment cấp bách chỉ để thu một bộ chứng cứ hoàn hảo**, nhưng ghi thay đổi và tác động lên việc điều tra.

## 93. Evidence package để ký duyệt “Đã có least privilege”

Một package có thể có:

```text
Release: build-204
Environment: production
Workload: document-export-worker
Owner: document-platform

Approved capabilities:
  DB read only on approved export views
  Storage read on approved input prefix
  Storage write on approved output prefix
  Network only to DB/storage/telemetry endpoints

Denied capabilities:
  DB DDL, unapproved collections/tables
  Other tenants' objects
  Arbitrary shell operations
  Metadata/internal endpoints
  Secret manager unrelated keys
  Tool actions outside approved workflow

Verification:
  Policy revision + effective grants snapshot
  Positive and negative integration tests
  Network deny evidence in safe environment
  Secrets mounting/runtime identity inspection
  Build/run identity and audit correlation

Exceptions:
  None / or explicit approved time-bounded record

Decision:
  PASS / BLOCK / INCOMPLETE / PASS_WITH_EXCEPTION
```

Đây là mẫu giả định, không phải kết quả đánh giá một hệ thống có thật. **Bằng chứng phải có nguồn, timestamp, environment và phương pháp kiểm**, không chỉ checklist đã tick.

## 94. Checklist production — danh tính và quyền hiệu lực

### Principal inventory

- [ ] Mọi API/worker/job/tool có identity riêng và owner?
- [ ] Không dùng shared admin credential giữa nhiều services?
- [ ] Runtime identity khác build/deploy/migration identity?
- [ ] Break-glass principal riêng, không mount vào runtime?
- [ ] Default privileges là deny theo resource/action?
- [ ] Chỉ có actions thật sự cần cho use case?
- [ ] Permission scopes giới hạn đúng database, collection, bucket, namespace, host, tool?
- [ ] Không còn wildcard resources/actions không được phê duyệt?
- [ ] Conditional access và service trust policies đã được review?
- [ ] Không có đường role assumption/privilege escalation ngoài ý định?
- [ ] Short-lived credentials hoặc rotation hợp lý theo environment?
- [ ] Mọi permission exception có owner, lý do và expiry?
- [ ] Effective permissions được lấy từ hệ thống thực, không chỉ IaC?
- [ ] Production state được so với approved baseline?
- [ ] Không có principal vô chủ hoặc credentials nằm ngoài inventory?

### AuthN, AuthZ và tenant scope

- [ ] Actor lấy từ verified auth context, không từ raw input?
- [ ] Object-level AuthZ thực hiện ở backend có authority?
- [ ] Tenant ID không do client tùy ý chọn?
- [ ] API chỉ trả fields/records phù hợp quyền?
- [ ] Cache keys và exports không trộn tenants?
- [ ] Queue jobs giữ được initiating actor và task scope?
- [ ] Authorization được kiểm lại trước side effects khi cần?
- [ ] Service delegation/audience/role được kiểm ở downstream?
- [ ] Cross-tenant negative tests có reason code và state unchanged?
- [ ] Admin operations có step-up/approval/audit phù hợp?
- [ ] Temporary/delegated permissions không sống mãi sau task?
- [ ] Một response 403/404 có bằng chứng policy enforcement thật?

### Database và dữ liệu

- [ ] API không dùng DB owner/superuser nếu chỉ cần CRUD?
- [ ] DB runtime role có table/column/view/collection grants tối thiểu?
- [ ] Schema owner, migrations và runtime roles được tách?
- [ ] DDL/grant/role management không trong app runtime?
- [ ] Inherited/default grants và role membership được kiểm?
- [ ] Functions/procedures/definer rights được review?
- [ ] Search path, extensions và foreign/linked data access được hạn?
- [ ] Dynamic SQL identifiers lấy từ trusted constant map?
- [ ] Values được bind qua driver/ORM safe APIs?
- [ ] NoSQL query structure được build từ strict schema/allowlist?
- [ ] LDAP bind identity chỉ có OU/attribute/search scope cần?
- [ ] LDAP filter và DN escaping/binding đúng grammar?
- [ ] XML/XPath external resource resolution được giới hạn?
- [ ] Nếu có RLS, DB runtime role không bypass ngoài chủ ý?
- [ ] Tenant session context/connection pool không leak giữa requests?
- [ ] Các query/report/export có row/size/time/authorization budgets?
- [ ] DB permission-denied tests phân biệt với syntax/connection error?
- [ ] Confidential data read permissions phù hợp business purpose?

## 95. Checklist production — hệ điều hành, container, cloud và network

### Process, filesystem, execution

- [ ] Runtime process non-root/non-admin nếu chức năng cho phép?
- [ ] UID/GID/groups và effective capabilities thực sự tối thiểu?
- [ ] No arbitrary setuid/privileged escape path trong workflow?
- [ ] Container privilege escalation disabled khi phù hợp?
- [ ] Root filesystem read-only và volumes writable được cấp đúng scope?
- [ ] Không mount secrets hoặc host paths không cần?
- [ ] File access theo resource ID và owner/tenant?
- [ ] Path normalization/symlinks/TOCTOU được xử lý bằng safe APIs?
- [ ] Shell command không nối raw input thành source?
- [ ] Process executable fixed và argv flags allowlisted?
- [ ] Working directory, temp storage và output paths nằm trong sandbox?
- [ ] CPU/memory/time/process/concurrency limits tồn tại?
- [ ] Worker không được tự chạy arbitrary scripts/binaries?
- [ ] Logs/stdout/stderr không được đưa tới interpreter khác không kiểm?

### Kubernetes/cloud IAM

- [ ] Không có cluster-admin hoặc wildcard Kubernetes RBAC ngoài policy?
- [ ] ServiceAccount token automount bị tắt khi không cần?
- [ ] RoleBinding/ClusterRoleBinding effective đã được audit?
- [ ] Pod SecurityContext và admission có hiệu lực ở cluster thực?
- [ ] Cloud IAM wildcard actions/resources được giảm?
- [ ] Trust policy role assumption chỉ cho principals được duyệt?
- [ ] Storage object prefix/verbs và KMS access đúng nghiệp vụ?
- [ ] Runtime không có deployment admin hoặc backup credentials?
- [ ] CI/CD secrets không nằm trong image, logs hoặc runtime mount?
- [ ] Secrets manager quyền read theo key/resource?
- [ ] Secret rotation/revocation và suspicious-read alerts sẵn sàng?
- [ ] Cross-account/resource policies được kiểm ngoài identity policy?
- [ ] Policy changes/role assumptions được audit và có owner?

### Network/SSRF

- [ ] Chỉ cho outbound destinations cần thiết?
- [ ] Egress deny-by-default được kiểm trên actual network platform?
- [ ] DNS/IPv4/IPv6/redirects và proxy behaviors được tính?
- [ ] URL input có scheme/host/IP/port/redirect policy?
- [ ] Internal metadata/admin endpoints không truy cập tùy ý?
- [ ] XML external DTD/entities và XSLT/XInclude resource access bị giới hạn?
- [ ] File converter/previewer không có Internet nếu không cần?
- [ ] Không forward privileged headers/credentials tới arbitrary URLs?
- [ ] Tool network actions có target-scoped authorization?
- [ ] Network-deny tests không gọi tài nguyên nhạy cảm thật?
- [ ] Egress logs chứa metadata đủ điều tra nhưng không leak secrets?

## 96. Checklist production — LLM tools, browser và các điểm giao quyền

### AI/tool actions

- [ ] Model output và retrieved documents luôn được xem là untrusted?
- [ ] Tool allowlist do backend quản lý, không do document tự tạo?
- [ ] Tool arguments được parse thành typed values/schema?
- [ ] Tool name không cho quyền implicit trên mọi resources?
- [ ] Backend kiểm AuthN/AuthZ/tenant/recipient trước dispatch?
- [ ] Principal tool có scope theo task/job và TTL?
- [ ] File/URL/tool operations có safe APIs và destination policy?
- [ ] Side-effecting tool actions có approval được gắn exact args khi cần?
- [ ] Model không thể tự khai `approved=true` hoặc thay trusted actor?
- [ ] Audit tách model proposal, deny, execution và commit outcome?
- [ ] Tool output không được nạp lại như instructions có authority?
- [ ] Negative tests prompt injection không gọi được unapproved tools?
- [ ] Không có admin tokens hoặc secrets trong model context ngoài scope?
- [ ] Có quota compute/rate/actions cho tool executor?

### Browser/XSS/admin

- [ ] Untrusted text render bằng context-aware encoding/safe DOM APIs?
- [ ] HTML raw rendering phải có sanitizer/threat model rõ?
- [ ] Admin UI có permissions/session boundary khác public flows?
- [ ] Sensitive actions được backend kiểm lại, không dựa vào UI hide?
- [ ] Session cookies/tokens scope, lifetime và storage phù hợp?
- [ ] CSP/Trusted Types và CSRF/step-up có mặt khi phù hợp?
- [ ] Browser bundle không chứa privileged API keys/secrets?
- [ ] Stored/reflected/DOM XSS tests kiểm browser outcome?
- [ ] Admin user có least privilege theo nhiệm vụ, không permanent superuser?
- [ ] Unauthorized writes/exports bị deny dù session có quyền hạn chế?

### Observability và build lifecycle

- [ ] IAST/APM/log collectors có quyền dữ liệu tối thiểu?
- [ ] Evidence/telemetry classified và redacted theo policy?
- [ ] Scanner failures được báo INCOMPLETE, không tự PASS?
- [ ] Runtime/deploy principals và policy revisions gắn với build ID?
- [ ] Permission exceptions không kéo dài sau rollback/canary?
- [ ] Drift detection và privilege change alerts có owner?
- [ ] Positive and negative tests được chạy sau nâng dependency/policy?
- [ ] Release gate phân biệt PASS/BLOCK/INCOMPLETE/approved exception?
- [ ] Có playbook containment/revoke khi phát hiện injection hoặc credential leak?
- [ ] Bằng chứng review đủ để một người khác tái kiểm tra kết luận?

## 97. Những hiểu lầm phổ biến

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Không chạy root tức là least privilege.” | Còn IAM, DB, network, secrets, capabilities và service-level quyền |
| “DB chỉ SELECT nên không có SQLi.” | SQL source injection vẫn tồn tại; read-only chỉ giới hạn writes |
| “Read-only DB không lộ dữ liệu.” | Có thể đọc rộng/cross-tenant nếu scope sai |
| “ORM luôn ngăn injection.” | Raw queries/dynamic structure có thể bypass safe APIs |
| “Có RLS là không cần AuthZ.” | Phải kiểm tenant context, bypass roles và routes |
| “Một role có tên `reader` là ít quyền.” | Cần xem inherited/effective grants |
| “Password/secret ngắn hạn là đủ.” | Scope vẫn có thể wildcard trong lúc token sống |
| “Dùng một service account cho mọi việc dễ quản lý.” | Mở rộng blast radius và giảm attribution |
| “Kubernetes RBAC bảo vệ cả DB.” | RBAC chỉ quản Kubernetes API, các tài nguyên khác có authority riêng |
| “Read-only root FS ngăn exfiltration.” | Cloud/network/secrets có thể vẫn rộng |
| “NetworkPolicy tồn tại nghĩa đã enforce.” | Cần CNI support và observed allowed/denied tests |
| “IP allowlist URL là đủ chống SSRF.” | Redirect/DNS/IPv6/proxy behavior còn nguy cơ |
| “Có AuthN thì user được phép mọi object.” | Cần object-level AuthZ |
| “Tenant ID trong JSON là bằng chứng tenant.” | Phải lấy từ trusted actor context |
| “Có HTTP 403 nghĩa test AuthZ pass.” | Có thể lỗi khác hoặc side effect đã xảy ra |
| “Không có AccessDenied là quyền đúng.” | Có thể không test hoặc quá rộng nên mọi call allow |
| “Policy trong Git đúng nghĩa production đúng.” | Có thể drift/inherited/resource grants |
| “Một unit test mock là đủ cho production IAM.” | Cần effective permission evidence |
| “Admin tool có approval thì an toàn.” | Approval phải gắn args và không vượt policy |
| “LLM tool không có shell nên ít quyền.” | Tool fetch/write/export có thể rất mạnh |
| “Model gọi function thành công nghĩa người dùng có quyền.” | Backend authorization phải quyết định |
| “System prompt có thể thay backend AuthZ.” | Prompt injection có thể thao túng model output |
| “Cookie HttpOnly làm XSS hết nguy hiểm.” | Script cùng origin vẫn có thể gọi actions |
| “Migrations có thể dùng API runtime role.” | Tách DDL và CRUD principals |
| “Temporary permission không cần expiry.” | Không có lifecycle sẽ thành grant thường trực |
| “Break-glass role dùng trong runtime là tiện.” | Phải tách human emergency và service runtime |
| “Bắt nhiều deny alerts là lỗi của bảo mật.” | Có thể đang chặn hành động sai quyền |
| “Hạ tầng bảo mật được phép đọc mọi secret.” | Security tooling cũng cần privacy/least privilege |
| “Không có findings nghĩa least privilege đã đạt.” | Phải kiểm coverage, health, effective grants và tests |
| “Least privilege đã có thì không cần sửa injection.” | Cần fix root cause và defense-in-depth |

## 98. Từ điển thuật ngữ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Least privilege** | Chỉ cấp quyền cần thiết trong scope và thời hạn phù hợp |
| **Principal/subject** | User, service, workload, role hoặc agent thực hiện action |
| **Action/verb** | Thao tác được cho phép như read, write, execute, deploy |
| **Resource** | Table, object, API, secret, host, endpoint hoặc tool |
| **AuthN** | Authentication, xác thực chủ thể |
| **AuthZ** | Authorization, kiểm quyền trên resource/action |
| **RBAC** | Role-Based Access Control |
| **ABAC** | Attribute-Based Access Control |
| **RLS** | Row-Level Security ở database hỗ trợ |
| **DB role/grant** | Identity/permission ở database |
| **DDL/DML** | Schema definition operations / data manipulation operations |
| **SECURITY DEFINER** | Routine thực thi theo quyền owner trong một số DB |
| **IAM** | Identity and Access Management của cloud/platform |
| **Workload identity** | Danh tính dành cho service/job chạy phần mềm |
| **Role assumption** | Nhận quyền từ role khác qua trust policy |
| **JIT elevation** | Cấp quyền cao khi cần và trong thời hạn ngắn |
| **Break-glass** | Truy cập khẩn cấp được phê duyệt và audit |
| **Service account** | Identity dành cho workload |
| **Kubernetes RBAC** | Kiểm verbs/resources của Kubernetes API |
| **SecurityContext** | Runtime security settings cho pod/container |
| **Linux capabilities** | Quyền kernel chi tiết ngoài UID truyền thống |
| **Egress policy** | Giới hạn kết nối outbound |
| **SSRF** | Server-Side Request Forgery |
| **SQL/NoSQL injection** | Input được diễn giải thành query/operator grammar |
| **OS command injection** | Input đi vào command/shell source ngoài ý định |
| **XSS** | Input dẫn đến browser script execution ngoài ý định |
| **XXE** | XML external entity access ngoài chính sách |
| **Prompt injection** | Untrusted content cố biến thành instructions cho model/tool |
| **Tool executor** | Backend thực thi hành động được model/app yêu cầu |
| **Blast radius** | Phạm vi hệ thống/dữ liệu chịu tác động khi lỗi xảy ra |
| **Default deny** | Mặc định từ chối nếu chưa được allow rõ |
| **Scope** | Giới hạn theo resource, tenant, action, context |
| **Short-lived credential** | Token/secret có vòng đời ngắn |
| **Policy-as-code** | Quyền và rules được version/review như code |
| **Effective permission** | Quyền thực sau inherited/explicit/resource policies |
| **Drift** | Production state sai lệch baseline được duyệt |
| **Positive test** | Xác minh action hợp lệ được phép |
| **Negative test** | Xác minh action vượt quyền bị từ chối |
| **Evidence package** | Bằng chứng policy, runtime, tests và audit |
| **Release gate** | Điều kiện để cho phép hoặc chặn triển khai |
| **INCOMPLETE** | Không đủ evidence để kết luận an toàn |
| **Defense-in-depth** | Nhiều lớp kiểm soát bổ sung cho nhau |

## 99. Ghi nhớ

**Đã có least privilege** không phải một hộp kiểm hình thức. Đây là kết luận chỉ nên đưa ra sau khi xác minh **ai thực sự thực thi, có thể làm gì, lên tài nguyên nào, với điều kiện và thời hạn nào**, kể cả quyền kế thừa và ủy quyền gián tiếp.

Mười nguyên tắc cốt lõi:

1. **Sửa injection ở gốc:** Prepared queries, safe APIs, context-aware encoding, input validation và tool authorization vẫn là bắt buộc.
2. **Giới hạn blast radius:** DB/OS/container/IAM/network/secret/LLM tool permissions thu hẹp tác động khi có lỗi.
3. **Xem effective quyền, không chỉ declared policy:** Kiểm inherited grants, resource policies, role trust và runtime identity.
4. **Phân tách chức năng:** API runtime, migration, admin, CI/CD và incident/break-glass không dùng chung quyền cao.
5. **Bảo vệ dữ liệu theo resource/tenant:** Read-only không tự bảo đảm confidentiality nếu chưa có object-level AuthZ.
6. **Giảm quyền của interpreter:** SQL, NoSQL, LDAP, XML, process, filesystem và network đều có authority riêng.
7. **Backend quyết định quyền tool:** Model output, user payload và retrieved document không phải approval.
8. **Kiểm cả hai chiều:** Tác vụ hợp lệ phải pass, tác vụ ngoài scope phải deny với reason và state unchanged.
9. **Quản lý vòng đời:** Short-lived credentials, exception expiry, drift detection, audit và rollback.
10. **Chỉ PASS khi có evidence:** Policy revision, effective permissions, tests, người chịu trách nhiệm và môi trường phù hợp.

**Bất biến quan trọng nhất:** **Dữ liệu đầu vào chưa tin cậy không được biến thành quyền thực thi. Mỗi hành động tới database, file, process, network, cloud resource hoặc AI tool phải chịu một quyết định authorization độc lập, dựa trên principal và resource có thẩm quyền; principal thực thi chỉ giữ đúng quyền cần thiết. Least privilege giúp chặn hoặc giới hạn tác động của injection, nhưng không thể thay việc ngăn dữ liệu trở thành mã lệnh hay cú pháp thực thi ngay tại sink.**






