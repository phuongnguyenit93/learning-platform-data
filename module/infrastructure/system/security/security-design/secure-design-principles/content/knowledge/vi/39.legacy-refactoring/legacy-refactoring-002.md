# Ưu tiên giảm blast radius

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa **blast radius** theo tài sản, danh tính, quyền, dữ liệu, tenant, thời gian và phạm vi ảnh hưởng; phân biệt giảm xác suất xâm nhập với **giảm hậu quả khi một thành phần đã bị xâm nhập**.
2. Phân tích legacy architecture bằng **trust boundary, data flow, effective privileges và các đường thực thi có side effect**, không dựa duy nhất trên sơ đồ network hoặc tên service.
3. Ưu tiên các thay đổi làm giảm **quyền dùng chung, phạm vi credential, shared database superuser, cross-tenant data access, khả năng lan truyền lỗi và khả năng xóa backup/logs** trước khi tái cấu trúc toàn hệ thống.
4. Chọn cách **refactor tăng dần**: inventory và quan sát → giới hạn quyền ở nơi thực thi → tách identity/data/resource scope → rollout bằng shadow/canary → loại bỏ đường legacy và đặc quyền cũ.
5. Thiết kế và kiểm thử **least privilege, scoped credentials, network segmentation, tenant isolation, database roles/RLS, queue/job grants, secret/KMS scopes, bulkheads và protected recovery** để ngăn một điểm lỗi biến thành sự cố toàn nền tảng.
6. Hiểu các đánh đổi về **availability, consistency, latency, chi phí vận hành, compatibility, emergency access và độ khó rollback**, tránh thêm pattern “hiện đại” nhưng không giảm rủi ro thực.
7. Xây **ma trận ưu tiên theo risk/evidence/cost**, các security invariants và **negative/integration/fault-injection tests** chứng minh một compromise giả lập chỉ ảnh hưởng đúng phạm vi dự kiến.
8. Viết **Architecture Decision Record (ADR)** cho lộ trình giảm blast radius trong hệ thống legacy nhiều tenant và tiêu chí kiểm chứng sau triển khai.

## 1. Tình huống: một API key bị lộ, toàn bộ nền tảng gặp sự cố

Một nền tảng SaaS đã vận hành mười năm. Application monolith và các batch workers dùng chung một database credential:

```text
Public REST API ----+
Internal Admin UI --+--> Legacy monolith --> shared production DB
Partner webhook ----+          |             (superuser)
                               |
                   +-----------+------------+
                   |           |            |
              Export worker  Report job   Billing job
                   |           |            |
                   +---- same DB username ---+
                   |
             Global object-storage key
                   |
         all tenants' documents + backups
```

Một chức năng export có lỗi SSRF. Attacker dùng SSRF để truy xuất thông tin định danh của workload; trong môi trường giả định này, credential bị lộ có quyền đọc/sửa mọi schema và tất cả tenants. Kẻ tấn công không cần khai thác từng service:

- Đọc dữ liệu từ nhiều tenant ngoài tenant ban đầu.
- Sửa một số bảng quyền và policy.
- Tạo các export jobs làm cạn tài nguyên dùng chung.
- Tiếp cận bucket chứa tài liệu và backup nếu key chung có quyền.
- Khi ứng dụng dùng cùng secret trong nhiều workers, việc thu hồi key đột ngột khiến nhiều chức năng ngừng hoạt động.

Vấn đề không chỉ là **SSRF ban đầu**. Vấn đề kiến trúc là **một foothold mức thấp dẫn tới quyền thao tác gần như toàn hệ thống**.

Hai đội đề xuất:

- **Đội A:** Tách ngay monolith thành 20 microservices, chuyển sang service mesh, gateway và event bus.
- **Đội B:** Trước tiên tách credential export khỏi quyền DB admin, scope object prefixes, kiểm AuthZ theo tenant ở data boundary, giới hạn egress, chia job queues và bảo vệ backup plane; sau đó mới tách modules theo rủi ro và nhu cầu vận hành.

Đội B không mặc nhiên đúng trong mọi bối cảnh. Nhưng trong tình huống này, đề xuất của họ **đánh thẳng vào các đường mở rộng quyền và shared failure domains**; đề xuất A có thể tăng độ phức tạp mà vẫn giữ toàn bộ blast radius nếu 20 services dùng cùng superuser key.

> **Luận điểm của bài:** Refactor legacy vì bảo mật nên bắt đầu bằng câu hỏi **“nếu thành phần này bị chiếm hôm nay, nó có thể tác động đến tối đa những gì, trong bao lâu và bằng quyền nào?”**, rồi ưu tiên thu hẹp phạm vi ấy bằng những thay đổi nhỏ, đo được và có thể rollback.

## 2. Blast radius là gì?

### 2.1. Định nghĩa thực dụng

**Blast radius** là phạm vi tác động tiềm tàng của một lỗi, xâm nhập, thao tác nhầm hoặc mất kiểm soát tại một điểm trong hệ thống — bao gồm số lượng chủ thể/tài sản, mức độ tác động, khả năng lan rộng và thời gian kéo dài.

Có thể khảo sát các chiều sau:

| Chiều | Câu hỏi | Ví dụ phạm vi quá rộng |
| --- | --- | --- |
| **Identity/privilege** | Credential bị chiếm làm được những action nào? | Worker token là cloud account admin |
| **Tenant/customer** | Có thể chạm bao nhiêu tenants? | Full shared database read/write |
| **Data classification** | Những class dữ liệu nào bị lộ? | Hợp đồng, thanh toán, secrets và audit cùng scope |
| **Resource/operation** | Đọc/sửa/xóa/cấp quyền/triển khai được gì? | `SELECT *`, `DROP TABLE`, `kms:Decrypt(*)` |
| **Network reachability** | Có thể kết nối tới đâu? | Compromised pod truy DB/KMS/control plane |
| **Infrastructure plane** | Có sửa policy/backup/logs được không? | App role tắt audit và xóa backup |
| **Availability/failure domain** | Một sự cố làm hỏng bao nhiêu dịch vụ? | Chung queue/DB pool không có quota |
| **Geography/region** | Sự cố có lan qua regions không? | Tất cả replicas cùng key/control plane |
| **Time** | Quyền/side effect tồn tại bao lâu? | Secret không rotate, grant không expiry |
| **Recovery** | Có thể khôi phục độc lập hay không? | Attacker xóa cả primary lẫn backups |

### 2.2. Phân biệt xác suất và hậu quả

Một control có thể giảm **xác suất xảy ra xâm nhập**: patch SSRF, input validation, WAF phù hợp. Một control khác giảm **tác động nếu xâm nhập xảy ra**: worker chỉ đọc một schema/tenant, egress bị giới hạn, KMS key riêng, backup vault độc lập.

```text
Prevention:
  reduce likelihood of initial foothold

Containment:
  reduce permissions, reachable assets and propagation paths

Detection:
  discover inappropriate activity sooner

Recovery:
  limit duration and restore trusted operations
```

**Không thay thế prevention bằng containment.** Cần vá SSRF **và** hạn chế credential. Nhưng khi hệ thống quá lớn để sửa mọi điểm một lúc, containment có thể giảm hậu quả của cả những lỗ hổng chưa biết.

### 2.3. Blast radius không chỉ là “bao nhiêu service”

Một monolith có một process nhưng dùng các DB roles đúng phạm vi, module permissions và workload isolation có thể giới hạn nhiều loại impact. Ngược lại, 50 services cùng dùng một root token và shared database có **blast radius logic** rất lớn.

Do đó phải đo **effective authority và data reachability**, không lấy số boxes, pods, namespaces hoặc subnets làm chỉ số duy nhất.

### 2.4. Một mô hình định tính để ưu tiên

Có thể tư duy:

```text
Potential impact
  ≈ reachable critical assets
    × effective allowed actions
    × duration before containment
    × ability to propagate or persist
```

Đây là **công cụ thảo luận**, không phải công thức xác suất hoặc thang điểm đã hiệu chuẩn. Không nhân tùy tiện các nhãn “cao/trung bình/thấp” để tạo con số có vẻ chính xác. Phải dựa trên asset inventory, authorization tests, incident evidence và threat model.

### 2.5. Ví dụ so sánh sau refactor

| Trước | Sau | Rủi ro còn lại |
| --- | --- | --- |
| Export worker dùng DB superuser | Role chỉ `SELECT` từ view có scope phù hợp | Lạm dụng export đúng scope vẫn có thể xảy ra |
| Một cloud key đọc mọi buckets | Workload identity theo prefix + key class | Compromise IAM admin có thể nới policy |
| Mọi jobs chung một queue/consumer pool | Quota/concurrency theo tenant và action | Backpressure vẫn có thể ảnh hưởng shared DB |
| App role xóa backup và audit | Backup/audit control plane độc lập | Privileged organizational admins vẫn cần SoD |
| Secret tồn tại vô hạn | Short-lived workload credential và revoke/rotation | Tokens trong lifetime vẫn có thể bị lạm dụng |

## 3. Legacy refactoring: giảm rủi ro theo chặng, không “rewrite để an toàn”

### 3.1. Legacy không đồng nghĩa với không an toàn

Một hệ thống cũ có thể ổn định, có những invariants đã được kiểm nghiệm qua nhiều năm. Rủi ro xuất hiện khi:

- Quyền và tài khoản dùng chung tích tụ qua nhiều migrations.
- Security checks rải rác, thiếu owner.
- Backend tin các header/flags từ client cũ.
- Không biết đầy đủ các entry points và side effects.
- Credentials khó rotate vì nhiều consumers cùng phụ thuộc.
- Dữ liệu tenant/sensitivity classes bị gom vào một DB/root role.
- CI/deploy/backup có quyền quá rộng.
- Không có tests và observability để thay đổi an toàn.

### 3.2. Big-bang rewrite có thể làm blast radius lớn hơn

Thay toàn bộ hệ thống một lần dễ:

- Vô tình mất các checks nghiệp vụ cũ.
- Mở legacy route vẫn chạy song song với route mới.
- Chuyển data/permissions sai tenant.
- Tăng số shared credentials tạm thời.
- Khó rollback database schema và external side effects.
- Đưa nhiều thay đổi chưa được kiểm chứng lên production cùng lúc.

**Mục tiêu không phải hiện đại hóa bằng mọi giá**, mà là **thu hẹp phạm vi một lỗi có thể gây hại** trong khi giữ business functionality và khả năng phục hồi.

### 3.3. “Strangler” có kiểm soát

```mermaid
flowchart LR
    CLIENT["Web / partner / CLI"]
    ROUTE["Versioned routing + verified identity"]
    OLD["Legacy domain implementation"]
    NEW["Refactored domain boundary"]
    DATA[("Protected data plane")]
    AUD[("Decision and outcome audit")]

    CLIENT --> ROUTE
    ROUTE --> OLD
    ROUTE --> NEW
    OLD --> DATA
    NEW --> DATA
    OLD -. "events" .-> AUD
    NEW -. "events" .-> AUD
```

Trong chuyển đổi, **đường cũ và mới phải đạt cùng security invariants**. Nếu đường mới có kiểm tenant còn API cũ không kiểm, attacker chỉ cần chọn đường cũ. Routing/chuyển traffic không tự là biện pháp bảo vệ.

### 3.4. Đặt control vào đâu trước?

Ưu tiên các **choke points có thật** mà mọi side effect phải đi qua:

- Domain command handler kiểm action/resource/tenant.
- Data access interface với scoped DB role.
- Job executor kiểm grant tại execution.
- KMS/secret access theo workload.
- Cloud account/bucket policy không cho app role đọc global data.
- Protected deployment artifact/identity.
- Independent audit/backup lifecycle.

Nếu không tồn tại choke point, có thể cần tạo một boundary nhỏ trước khi tách service.

### 3.5. Không cần đợi tách microservice mới tách quyền

Tại một monolith:

- Mỗi background job có thể chạy bằng **riêng workload process và DB role**.
- Các module có typed repositories và authorization policies.
- Một endpoint đọc báo cáo dùng scoped read-only connection.
- Tác vụ migration có time-bound privileged account tách khỏi app runtime.
- CI/deploy/backup accounts có identities độc lập.

Quyền data-plane được giảm trước khi topology thay đổi; sau này tách service sẽ ít rủi ro hơn.

## 4. Bắt đầu bằng bản đồ tài sản, danh tính và side effects

### 4.1. Khảo sát tất cả đường vào

```text
External:
  public REST, GraphQL, partner API, webhooks, SFTP imports

Internal:
  admin UI, CLI, cron, batch jobs, RPC, data migrations

Asynchronous:
  queues, retry DLQs, event consumers, scheduled workers

Operational:
  CI/CD, database maintenance, backup/restore, support impersonation

Data copies:
  DB replicas, object versions, caches, exports, search, analytics, logs
```

Không chỉ vẽ request path thường dùng. **Một cron script dùng root credential** có thể mở blast radius lớn hơn public endpoint mà team tập trung kiểm.

### 4.2. Inventory quyền hiệu lực

| Principal | Entry/usage | Effective permissions | Cần thiết thật? |
| --- | --- | --- | --- |
| `legacy-app-prod` | Web/API process | SELECT/INSERT/UPDATE/DELETE mọi schemas | Thường quá rộng |
| `export-worker` | Background report | DB admin + full object storage | Chỉ cần scoped read/write output |
| `billing-job` | Provider settlement | Read payments + deploy token | Không nên có deploy |
| `support-admin` | Helpdesk | Impersonate, grant roles, decrypt backups | Cần SoD/JIT và scope |
| `ci-build` | Compile/test | Publish package + deploy production | Tách build và release |
| `backup-controller` | Snapshot | Read/decrypt/delete mọi backups | Tách backup write, restore và delete |

**Chú ý:** Bảng trên là ví dụ giả định, không phải thông tin về môi trường của người học.

### 4.3. Phân biệt “permission khai báo” và “permission hiệu lực”

Tên role `readonly` không chứng minh scope nếu:

- Role được inherit từ `db_owner`.
- Credential có quyền `BYPASSRLS`.
- IAM có wildcard qua resource policies, group membership hoặc cross-account trusts.
- Service nhận token của admin thông qua delegated impersonation.
- Privileged CLI có đường truy trực tiếp DB/KMS.
- Secrets được dùng chung giữa môi trường prod/test.

Phải kiểm bằng **permission evaluation và negative tests với principal thực trong sandbox**, không chỉ đọc policy names.

### 4.4. Data-flow map phải có secondary copies

```mermaid
flowchart TB
    USER["Tenant user"]
    APP["Legacy API"]
    WORK["Export worker"]
    DB[("Shared DB")]
    OBJ[("Object storage")]
    SEARCH[("Search / cache")]
    BACKUP[("Backup vault")]
    CI["CI/deploy runner"]
    AUD[("Protected audit")]
    USER --> APP
    APP --> DB
    APP --> WORK
    WORK --> DB
    WORK --> OBJ
    DB --> SEARCH
    DB --> BACKUP
    CI -. "runtime identity/config" .-> APP
    APP -. "decision/outcome" .-> AUD
    WORK -. "execution/outcome" .-> AUD
```

Sơ đồ là giả định; cần điền mọi consumer thực tế. Một ACL tại API không bảo vệ data nếu export worker/DB backup có quyền rộng hơn nhiều.

### 4.5. Những thông tin cần thu thập trước khi ghi

1. Datasets và business operations có impact cao.
2. Principal/workload/role/credential đang dùng và nơi phát hành.
3. Tenant/resource ownership model.
4. Network flows cần thiết và khả năng egress.
5. Side effects bên ngoài (payment, email, file export, deploy).
6. Backup/key/audit control planes và các quyền admin.
7. Current traffic, throughput và error budgets.
8. Lịch sử incidents và các đường access bất thường.
9. RPO/RTO, compliance/retention và data classifications.
10. Các constraints thực tế: legacy clients, migrations, staffing và release process.

Không cần thu thập raw secrets/PII để lập bản đồ. Metadata và **least-privilege read** thường đủ; khảo sát bản thân nó cũng cần approval/audit nếu môi trường nhạy cảm.

## 5. Threat modeling: giả định một thành phần đã bị chiếm

### 5.1. Tư duy “assume foothold”

Để đo blast radius, giả định attacker kiểm soát:

- Một API process.
- Một low-privilege worker.
- Một developer CI runner.
- Một service-account token bị lộ.
- Một tenant admin hợp lệ nhưng có ý định lạm dụng.
- Một support session.
- Một partner webhook producer.

Không cần mô tả kỹ thuật khai thác chi tiết; mục tiêu là **liệt kê authority và reachable assets từ từng foothold**.

### 5.2. Attack-path graph

```mermaid
flowchart LR
    START["Compromised export worker"]
    CRED["Shared DB credential"]
    DB[("All-tenant DB")]
    ADMIN["Privilege tables"]
    STORE[("Global object bucket")]
    AUD["Mutable app audit"]
    BACKUP[("Backups in same account")]
    START --> CRED
    CRED --> DB
    DB --> ADMIN
    START --> STORE
    START --> AUD
    START --> BACKUP
```

Một refactor có giá trị khi **xóa được các cạnh có quyền**, không chỉ thêm proxy giữa các nodes. Ví dụ tách `export-worker` thành role không thể `UPDATE users_roles`, khóa write/delete trên backup và deny egress ngoài destinations được duyệt.

### 5.3. Cùng một foothold, hai hệ thống khác nhau

| Câu hỏi | Legacy mặc định | Sau containment |
| --- | --- | --- |
| Có đọc tenant khác không? | Có, shared SELECT all | Không, scoped tenant grant/view/RLS |
| Có tự cấp admin không? | Có, update auth tables | Không, separate permission/control plane |
| Có xóa backups không? | Có, shared cloud role | Không, independent backup account/role |
| Có gửi dữ liệu ra internet không? | Outbound unrestricted | Scoped egress + monitoring |
| Có tạo job không giới hạn không? | Unbounded shared queue | Per-tenant/action quotas |
| Có duy trì quyền sau incident không? | Long-lived shared secret | Bounded credential/grant + revoke |

### 5.4. Không tối ưu nhầm số lượng footholds

Một network design có thể giảm khả năng xâm nhập pod, nhưng nếu một pod vẫn có quyền root toàn DB thì **blast radius còn lớn**. Phân biệt **attack surface** (có thể vào bao nhiêu điểm) và **blast radius** (sau khi vào một điểm, tác động được đến đâu). Cả hai quan trọng, nhưng yêu cầu của bài là ưu tiên **giảm phạm vi tác động**.

## 6. Ưu tiên theo rủi ro: thay control nào trước?

### 6.1. Một cách phân loại hữu ích

| Trục đánh giá | Thấp | Cao |
| --- | --- | --- |
| Critical asset exposure | Public noncritical data | Payment, identity, sensitive tenant data |
| Effective privileges | Read specific resource | Wildcard admin/create/delete/impersonate |
| Tenant reach | Một tenant/project | Tất cả tenants |
| Persistence | Token hết hạn nhanh | Secrets/vault grants tồn tại vô hạn |
| Lateral movement | Network/resource limits | Unrestricted shared trust domain |
| Recovery capability | Independent backups/logs | Attacker có thể xóa tất cả evidence |
| Control evidence | Negative tests + drift monitoring | Chỉ có policy names/assumptions |
| Change risk | Scoped, reversible, tested | Big-bang schema rewrite thiếu rollback |

### 6.2. Sắp thứ tự theo “khả năng giảm tác hại có thể chứng minh”

Một quyết định cần xét đồng thời:

1. **Hậu quả tối đa** hiện tại: assets, tenants, data classes, irreversible effects.
2. **Độ khả tín của foothold**: exposure, lịch sử, known vulnerabilities, attack paths.
3. **Mức giảm impact kỳ vọng của control**: cắt quyền/cạnh nào trong attack graph?
4. **Chi phí và rủi ro thay đổi**: compatibility, migration, rollback, SLO.
5. **Độ tin cậy của evidence**: có test/rules chứng minh enforcement không?
6. **Thời gian rủi ro tồn tại** khi đợi làm refactor lớn.

Không đặt một điểm số tùy tiện rồi dùng nó thay đánh giá của domain/security owners. Với operations đặc biệt nhạy cảm, **hard constraints** vẫn cần đạt dù một thay đổi chi phí cao.

### 6.3. Ví dụ backlog được ưu tiên

| Ưu tiên tương đối | Thay đổi | Vì sao |
| --- | --- | --- |
| Khẩn cấp | Thu hồi app credential đọc/xóa toàn backup | Một compromise có thể phá recovery |
| Rất cao | Tách quyền `export-worker` khỏi DB admin | Giảm direct cross-tenant/mutation capability |
| Rất cao | Resource/tenant PEP và scoped DB query | Giảm BOLA trên mọi client path |
| Cao | Tách CI build khỏi deploy/prod secrets | Compromised package install không thành prod control |
| Cao | Egress/quota theo workload/tenant | Giảm exfiltration và DoS propagation |
| Cao | Independent audit/immutable evidence phù hợp | Giảm khả năng che dấu và thời gian phát hiện |
| Trung bình tùy bối cảnh | Tách một module nhạy cảm thành service | Có lợi nếu IAM/data boundaries thực sự độc lập |
| Chỉ khi có nhu cầu | Thêm service mesh/event platform toàn hệ thống | Complexity có thể vượt hiệu quả containment hiện tại |

Thứ tự chính xác phụ thuộc threat model: nếu payment token signing key đang lộ rộng, **key custody** có thể phải đứng đầu.

### 6.4. Quick wins không thay thay đổi nền tảng

Giảm wildcard IAM và khóa backup deletion có thể triển khai nhanh trong một số hệ thống, nhưng quyền app DB đang gắn chặt nhiều SQL queries thì cần plan dài. Dùng **compensating controls có thời hạn** trong lúc refactor, ví dụ restrict network và monitor unusual DB access; không đánh dấu thay thế vĩnh viễn cho least privilege.

### 6.5. Chứng minh thay đổi giảm blast radius

Trước và sau, đo:

- Actor/workload bị chiếm có thể truy **bao nhiêu datasets/tenants** trong sandbox.
- Những action đọc/sửa/xóa/cấp quyền/restore bị DENY như mong đợi.
- Lateral network paths có bị chặn thực tế.
- Credentials còn hiệu lực bao lâu và có revoke được không.
- Cross-tenant side effects phát hiện qua integration tests.
- Khả năng audit và restore khi một trust domain bị mất.

Một KPI như “đã tạo 15 services mới” **không đo blast radius**.

## 7. Giảm quyền database: thường là bước có tác động lớn nhất

### 7.1. Đường mở rộng quyền phổ biến của legacy

Một ứng dụng chứa hàng trăm SQL queries có thể đang dùng một tài khoản:

```text
APP_DB_USER=legacy_superuser
Permissions:
  SELECT/INSERT/UPDATE/DELETE all schemas
  CREATE/DROP tables
  ALTER roles
  Read security/audit records
  View tenants' data
```

Một SQL injection hoặc credential leak trong bất kỳ endpoint nào có thể biến thành sự cố **cross-tenant, privilege change và dữ liệu bị sửa/xóa**.

### 7.2. Chia theo hành động và workload trước

Ví dụ role boundaries:

```text
orders-api:
  SELECT/INSERT/UPDATE scoped orders and approved refs
  no role management / no backups

report-reader:
  SELECT specific reporting views
  no UPDATE/DELETE/DDL

export-worker:
  SELECT scoped source dataset + write scoped output
  no identity/payment mutations

schema-migrator:
  DDL during protected deployment window only
  not used by runtime

db-auditor:
  read selected metadata/evidence
  no DDL/APP data mutation
```

Nếu monolith chưa tách được DB login theo module, có thể tách **những jobs rủi ro cao thành processes riêng**, sau đó chuyển từng domain entry point sang connection pools có roles khác nhau.

### 7.3. SQL minh họa tách role

```sql
-- PostgreSQL example for a training sandbox, not full production DDL.
CREATE ROLE export_reader LOGIN NOINHERIT;

REVOKE ALL ON SCHEMA public FROM export_reader;
GRANT USAGE ON SCHEMA reporting TO export_reader;
GRANT SELECT ON reporting.tenant_export_view TO export_reader;

-- Intentionally do not grant:
-- ALTER ROLE, CREATE, DROP, UPDATE users_roles,
-- or access to independent backup/audit planes.
```

**Không nhầm `SELECT` trên một view với tenant scoping.** Nếu view lộ mọi rows và worker có query tùy ý, role vẫn có thể export mọi tenant. Cần **authoritative tenant/grant context**, resource authorization và loại bỏ các đường dùng credential cũ.

### 7.4. RLS có thể tăng defense in depth

Ví dụ minh họa cho PostgreSQL:

```sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_read
ON documents
FOR SELECT
TO app_document_reader
USING (
  tenant_id = current_setting('app.verified_tenant_id', true)
);
```

**Rất quan trọng:** Giá trị `app.verified_tenant_id` ở đây là session setting **có thể bị đặt bởi code có quyền chạy SQL**. Nó **không tự là một credential hoặc ranh giới bảo mật** chống SQL injection/compromised DB principal. Chỉ có tác dụng giảm lỗi scoping khi principal/session setup và SQL execution được kiểm soát; threat model mạnh hơn cần **role/connection scope đáng tin, DB authorization không thể bị caller tự đổi và kiểm BYPASSRLS/owner permissions**.

### 7.5. Giảm quyền DDL và role admin

Production runtime thường không cần `CREATE ROLE`, `ALTER ROLE`, `DROP TABLE` hay quyền thay security schema. Tách migration/admin principal với:

- Short-lived/JIT credentials.
- Protected deployment environment.
- Approval/SoD theo rủi ro.
- Audit độc lập.
- Không tái sử dụng trong API/worker runtime.

### 7.6. Có thể tách theo read/write

Read-only roles giúp hạn chế modification nhưng **không ngăn data exfiltration**. Với dữ liệu nhạy cảm, cần scope theo datasets/tenants/resources và hạn chế export/network egress. Read-only trên toàn database vẫn có blast radius confidentiality lớn.

### 7.7. Negative test quyền DB

```sql
-- Test bằng principal thực trong môi trường thử nghiệm được phép.
-- Expect permission denied cho role export_reader:
UPDATE identity.user_roles
SET role_name = 'admin'
WHERE subject_id = :test_subject;

-- Expect permission denied cho arbitrary backup admin actions.
-- Các thao tác thực tế phải kiểm qua provider IAM/storage API.
```

Đừng chạy thử privileged mutations trên production. Cần xác nhận **effective grants** và object privileges/role inheritance bằng sandbox principals.

## 8. Tenant isolation: thu nhỏ hậu quả của một BOLA thành công

### 8.1. Vấn đề của shared-schema legacy

```ts
// KHÔNG AN TOÀN: authenticated caller có thể đoán ID của tenant khác.
async function getContract(req: AuthenticatedRequest) {
  return db.contracts.findById(req.params.contractId);
}
```

Nhận dạng caller không thay **authorization trên contract**. Nếu DB còn dùng superuser, một handler bị bỏ quên có thể lộ nhiều tenant.

### 8.2. Tách quyết định function và resource

```ts
// Pseudocode; principal do trusted auth layer cung cấp.
async function getContract(
  principal: VerifiedPrincipal,
  contractId: string
): Promise<ContractView> {
  const contract = await contractRepo.findScoped({
    contractId,
    tenantId: principal.tenantId
  });
  if (!contract) throw new NotFoundError();

  await contractPolicy.requireAllowed({
    subject: principal,
    action: "contract.read",
    resource: contract
  });
  return contractProjection.toAuthorizedView(principal, contract);
}
```

**Lưu ý:** `tenantId` trong verified principal phải có nguồn đáng tin; lookup phải dùng authoritative tenant ownership. Với hợp đồng có ACL per-project, tenant equality chỉ là **điều kiện cần**, không là điều kiện đủ.

### 8.3. Đặt guardrails ở nhiều boundary có ý nghĩa

- **HTTP/API/domain handler:** chức năng và resource permission.
- **Repository/query:** tenant/resource scoped filters.
- **Database IAM/RLS:** giới hạn các thao tác không cần thiết.
- **Object storage:** scoped object prefix/grant, không global bucket read.
- **Search/index:** filter theo principal/tenant, không cache chung.
- **Export worker:** execution-time grant và output scope.

Lớp độc lập nên chặn những đường mà lớp khác bị lỗi; không nên tất cả chỉ tin raw `X-Tenant-ID`.

### 8.4. Khi tách database-per-tenant?

Cân nhắc khi:

- Blast radius confidentiality cần giới hạn mạnh giữa khách hàng.
- Khách hàng yêu cầu isolation, encryption-key/backup/retention riêng.
- Một số tenants có data residency hoặc recovery constraints riêng.
- Có khả năng provisioning/migration/observability tự động.

Không mặc định tách DB là giải pháp tức thì: nếu account/cloud root, backup key hoặc admin IAM vẫn dùng chung, **shared control plane** có thể tiếp tục mở rộng blast radius.

### 8.5. Thử nghiệm tenant A/B/C

```text
Tenant A:
  actor A, contract A-1, project A, object A/...

Tenant B:
  actor B, contract B-1, project B, object B/...

Compromised export worker scoped to A:
  read B contract?       DENY
  write B export object? DENY
  list global bucket?    DENY
  modify ACL for B?      DENY
  read A permitted docs? ALLOW only within job scope
```

Đo cả API response và **DB/object/provider side effect**, không chỉ `403`. Một truy vấn SELECT B chạy rồi kết quả bị lọc ở response vẫn tạo rủi ro log/cache/side-channel.

## 9. Credentials: giảm blast radius bằng scope, thời hạn và khả năng thu hồi

### 9.1. Shared secret là ràng buộc nguy hiểm

Nếu năm services cùng một secret:

- Một service bị chiếm lộ quyền của tất cả.
- Không thể rotate từng service độc lập.
- Audit không phân biệt actor thực.
- Secret thường được nhân bản ở CI, tickets, env files, local dev.
- Khi xảy ra incident, revoke gây outage diện rộng.

### 9.2. Lộ trình tách credentials

```text
1. Inventory secret → consumer → permission → owner.
2. Xác định nơi service có thể nhận short-lived workload identity.
3. Cấp identity mới riêng theo workload/environment.
4. Cấp resource grants tối thiểu, kiểm hiệu lực.
5. Chuyển canary consumer sang identity mới.
6. Negative test old/new scopes.
7. Migrate từng consumer khác với telemetry.
8. Revoke old shared credential khi không còn consumer.
9. Remove old secret from configurations, CI, vault aliases.
```

### 9.3. Không tạo secret mới nhưng giữ quyền cũ

Thay `SHARED_DB_ROOT` thành ba secrets cùng grant root chỉ tách **khả năng revoke**, chưa thu hẹp quyền. Cần tách cả **data/resource/action scope**.

### 9.4. Workload identity và audience

Một scoped token/grant nên được kiểm:

```json
{
  "subject": "export-worker-prod",
  "audience": "export-data-api",
  "allowedActions": ["document.export.read"],
  "resourceScope": {
    "tenantRef": "tenant-17",
    "projectRef": "project-91"
  },
  "grantRef": "job-grant-901",
  "expiresAt": "2026-12-03T05:00:00Z"
}
```

Đây là **contract minh họa, không phải JWT/credential hợp lệ**. Không tin JSON do worker tự ghi; token cần trusted issuer, signature/audience verification, expiry, scope/revocation và policy/approval binding.

### 9.5. Rotation phải có tính khả thi

Một “best practice” đổi secret mỗi giờ sẽ phản tác dụng nếu legacy connection pools không hỗ trợ refresh, gây outage và buộc team tắt expiry. Thiết kế:

- Dual-credential transition nếu provider hỗ trợ.
- Short-lived identities từ source đáng tin.
- Grace window **giới hạn**, có telemetry/owner.
- Kill switch thu hồi credential cũ theo incident.
- Phân biệt rotation success với consumer đã thực sự ngừng dùng key cũ.

### 9.6. Không log hoặc scan secrets theo cách làm lộ thêm

Inventory nên lưu reference/fingerprint/owner, **không ghi plaintext secret vào Markdown, CI logs hay ticket**. Các phép kiểm rotation không nên in token để “chắc rằng đang dùng key mới”.

## 10. IAM và cloud control plane: tách runtime khỏi quyền thay kiến trúc

### 10.1. Control plane có thể mở rộng blast radius vượt data plane

Một application token có quyền `iam:PassRole`, thay bucket policies, KMS grants hoặc deployment configs có thể tự nâng quyền. Hạn chế SQL không đủ nếu compromised app còn có thể tự sửa policy infrastructure.

### 10.2. Phân nhóm quyền theo trust plane

| Plane/actor | Quyền cần | Quyền nên loại khỏi runtime |
| --- | --- | --- |
| API runtime | Đọc/ghi tài nguyên nghiệp vụ được phép | IAM policies, backups, signing keys |
| Export worker | Job-scoped read/output write | Global object storage/KMS decrypt all |
| CI validation | Build/test đọc source | Deploy prod, read customer secrets |
| Release deployer | Promote approved artifact | Tự thay signing trust/approval policies |
| Schema migration | DDL có thời hạn | Truy cập mọi secrets/backup khi không cần |
| Backup writer | Tạo backup trong vault policy | Arbitrary decrypt/restore/delete |
| Restore operator | Restore vào isolated approved target | Tùy ý export plaintext ra ngoài |
| Audit reviewer | Đọc evidence theo scope | Sửa/xóa evidence |
| Key administrator | Quản lý key lifecycle | Mặc nhiên đọc mọi PII |

### 10.3. Boundary thực sự cần verify

Với cloud IAM, một policy `Deny S3:GetObject` có thể chưa phản ánh toàn bộ effective permissions qua bucket policy, role trust, cross-account access hoặc admin role. Cần đánh giá **tổng hợp cả identity policies, resource policies, conditions, role inheritance, environment trust và các đường “assume role”**.

### 10.4. Break-glass và privilege escalation

Một emergency admin role có thể cần trong DR nhưng phải:

- Gắn case/incident và verified actor.
- Có action/resource/account scope.
- JIT và TTL, không tự gia hạn.
- Authority/approval hoặc post-review theo policy.
- Audit độc lập, alert sử dụng.
- Không thể tự tắt audit/retention hoặc xóa bằng chứng khi policy cấm.

**Shared root account thường trực** không phải phương án thay thế phù hợp cho một break-glass workflow.

### 10.5. Tách CI thành hai boundary

```text
Untrusted PR/build:
  read-only source + ephemeral runner
  no production secrets/deploy permissions

Protected release:
  reviewed source commit
  verified build artifact digest
  signing and deploy identity scoped
  environment approval / admission policy
```

Một dependency install script bị compromise trong PR build không nên có khả năng chiếm cả production. Đây thường là thay đổi **giảm blast radius rất đáng giá** mà không cần rewrite application.

## 11. Network segmentation và egress: cắt cạnh trong đồ thị tấn công

### 11.1. Network reachability không phải authorization

Nếu export worker không cần truy KMS signing key hoặc identity admin service, network policy có thể chặn đường truy. Tuy nhiên compromised workload có thể dùng **những endpoints vẫn được phép**, nên cần IAM/resource scopes tại destination.

### 11.2. Policy theo data flow thực

```text
export-worker:
  allow -> export-data-api : authenticated mTLS/TLS as appropriate
  allow -> scoped object storage endpoint
  allow -> approved telemetry sink
  deny  -> identity-admin API
  deny  -> backup restore control plane
  deny  -> arbitrary internet destinations
```

Đây là policy concept, không phải cú pháp Kubernetes NetworkPolicy. Thực tế còn DNS, cloud metadata endpoints, sidecars, node-level/host-network bypass và provider-specific egress behavior.

### 11.3. Ưu tiên outbound paths

Không chỉ chặn inbound. Một service có thể bị SSRF và tự gửi dữ liệu ra external endpoint nếu outbound mở rộng. Egress policy kết hợp data-level grants giảm **exfiltration** dù một số code paths bị chiếm.

### 11.4. Beware common infrastructure

Một shared proxy/egress gateway có thể trở thành điểm tập trung quyền nếu nó dùng wildcard credentials thay cho caller. Cần bảo vệ client identity, destination allowlist, TLS verification, log minimization và failure behavior.

### 11.5. Rollout theo observe → enforce

1. Thu thập permitted flows có phân loại (không log raw PII).
2. Xác định business dependencies/critical destinations.
3. Apply policy trong staging/canary.
4. Kiểm allow legitimate and deny prohibited flows.
5. Phát hiện shadow/legacy paths còn phụ thuộc vào wildcard egress.
6. Enforce dần, có rollbacks không mở toàn bộ network.

Không chuyển từ allow-all sang deny-all trên production trong một bước khi chưa biết traffic thực; cũng không để “observe-only” vô thời hạn dù đã xác định high-risk paths.

## 12. Queue, background jobs và quyền tại thời điểm thực thi

### 12.1. Một command đã enqueue không còn tự hợp lệ mãi

Legacy queue messages đôi khi chứa:

```json
{
  "tenantId": "tenant-17",
  "isAdmin": true,
  "approved": true,
  "exportAll": true
}
```

Nếu worker tin fields này, một producer bị chiếm hoặc message replay có thể vượt quyền. Message không tự chứng minh principal/authority.

### 12.2. Job grant phải scoped

Một design phù hợp:

```text
Verified API actor
  -> function/resource AuthZ + quota
  -> persist canonical export intent
  -> issue/record bounded job grant
  -> transactional job/outbox
  -> worker claims authenticated job
  -> revalidate grant/action/tenant/resource at execution
  -> scoped storage write and audit
```

### 12.3. Pseudocode TypeScript

```ts
async function executeExport(jobId: string): Promise<void> {
  const worker = workloadIdentity.requireVerified();
  const job = await jobStore.claimForWorker(worker, jobId);

  await jobGrantAuthority.requireCurrent({
    grantRef: job.grantRef,
    workload: worker,
    action: "document.export",
    tenantRef: job.tenantRef,
    resourceScopeDigest: job.scopeDigest
  });

  const rows = await exportReader.readOnlyWithinScope({
    tenantRef: job.tenantRef,
    verifiedScopeRef: job.scopeRef
  });

  await scopedObjectStorage.writeEncrypted({
    tenantRef: job.tenantRef,
    exportId: job.id,
    rows
  });
  await jobStore.markCompletedAndAudit(job.id);
}
```

**Đây là pseudocode.** Production cần privacy/data classification rules, transaction/outbox, idempotency, TTL, worker crash handling, cancellation, race với revoke, audit delivery semantics và scoped data-layer IAM. Không coi `jobStore.markCompletedAndAudit` là atomic với object storage chỉ vì cùng function.

### 12.4. Duplicate và replay

- Queue thường có **at-least-once delivery** hoặc có thể redeliver.
- Timeout sau side effect có thể làm duplicate.
- Grant có thể hết hạn trong backlog.
- Worker có thể retry sau principal revoke.

Dùng stable command identity, atomic claim/idempotency ledger, provider reconciliation và execution-time policy. Đừng dùng `exactlyOnce=true` trong config như bằng chứng business effect một lần.

### 12.5. Phân tách queue theo rủi ro/tenant

Một shared pool cho email low-risk và export sensitive có thể làm job cost/DoS ảnh hưởng toàn service. Tùy scale:

- Separate workloads/queues theo data class, action/cost.
- Per-tenant concurrency/quota.
- Bounded retry budgets và DLQ retention.
- Scoped worker identities.
- Audited manual replay tools với grant validation.

**Tách queue không đủ** nếu worker consumer group vẫn có global database owner role hoặc retry vô hạn.

## 13. Bulkheads, quotas và resilience: blast radius về availability

### 13.1. Blast radius không chỉ là data breach

Một tenant gửi 30.000 exports nặng có thể:

- Làm cạn DB connections.
- Kéo dài queue backlog của tenant khác.
- Tăng chi phí object storage/CPU.
- Làm timeouts lan sang billing/authentication.
- Buộc vận hành mở resource limits/circuit bypass trong incident.

### 13.2. Bulkhead và quota theo unit có ý nghĩa

```text
Per-tenant export budget:
  max concurrent jobs
  max bytes/documents processed
  bounded job execution time
  queue age limit
  rate by authenticated principal + tenant + action

Shared infrastructure:
  per-pool connection limits
  reserve capacity for critical auth/billing
  admission when overloaded
  controlled DLQ retries
```

### 13.3. Điều kiện không đủ hoặc sai

- Rate limit chỉ theo IP nên actor dùng nhiều IP vượt.
- Premium tenant bỏ hết quota vì một flag do client tự khai.
- Queue memory unbounded, tạo DoS nội bộ.
- Retry storm trên dependency đã quá tải.
- Circuit breaker mở và fallback lại cho toàn quyền AuthZ.
- Backup và audit dùng chung disk pool với exports, hết dung lượng thì mất recovery/evidence.

### 13.4. Bảo vệ critical functions

Tách pool/concurrency/DB credentials cho các chức năng không được ảnh hưởng lẫn nhau:

| Workload | Mục tiêu containment |
| --- | --- |
| Login/AuthN | Không bị export/report làm cạn resources |
| Payment settlement | Không bị retry storm của analytics ảnh hưởng |
| Bulk export | Không ăn hết DB connections và object quota |
| Security audit | Có ingestion budget/retention riêng |
| Backup/restore | Không bị runtime application delete/overload |

### 13.5. Tối ưu availability phải giữ security invariants

Khi quota store/PDP unavailable, không tự biến quota vô hạn hoặc policy ALLOW cho sensitive exports. Có thể dùng **bounded local fallback** theo action class nếu được phê duyệt, hoặc defer operation. Điều quan trọng là xác định trước failure policy và test.

## 14. Cache, replicas và search: blast radius của các bản sao dữ liệu

### 14.1. Thêm một bản sao là thêm một boundary

Legacy có thể phục vụ dữ liệu từ:

- Database read replica.
- Redis/shared cache.
- CDN/public object cache.
- Full-text search.
- Analytics warehouse.
- Browser offline storage.
- Support-generated exports.

Chỉ giới hạn primary DB role không bảo đảm các copies này nằm trong cùng tenant/ACL scope. Một token truy cache có thể có quyền **read toàn bộ session hoặc key-value namespace**, dù app data queries đã được refactor.

### 14.2. Cache key phải tránh cross-tenant leakage

Phản ví dụ:

```ts
// KHÔNG AN TOÀN: key không có actor/tenant/authorization scope.
const key = "contract:" + contractId;
const cached = await cache.get(key);
if (cached) return cached;
```

Một cải thiện:

```ts
// Pseudocode. verifiedTenant/actor không lấy từ raw request headers.
const key = cacheKey({
  tenantRef: verifiedTenant.id,
  actorRef: verifiedActor.id,
  contractRef: verifiedContract.id,
  policyVersion: activePolicy.version,
  aclVersion: verifiedContract.aclVersion
});
```

**Key context đầy đủ không tự thay AuthZ**: vẫn cần kiểm access ở đúng điểm trước khi trả dữ liệu, đặc biệt khi revocation phải có hiệu lực ngay hoặc resource owner thay đổi.

### 14.3. Authorization decision cache

Cache `ALLOW` có thể giảm latency nhưng cũng tạo cửa sổ **stale privilege** sau revoke. Trước khi áp dụng phải biết:

- Đường nào có thể cập nhật/revoke quyền?
- Có ACL version/invalidation từ nguồn đáng tin không?
- TTL tối đa mà business có thể chấp nhận?
- Nếu policy service outage, có được dùng cached ALLOW cho operation nào?
- Cache có tách principal, tenant, action, resource, context và policy version không?

Với admin grant, bulk export hoặc backup decrypt, **không cache ALLOW dài hạn** khi policy đòi kiểm quyền gần execution.

### 14.4. CDN và signed URLs

Một signed URL được share ra ngoài có thể là capability đọc dữ liệu. Nếu TTL dài hoặc cache public không hiểu tenant, thu hồi quyền trong API không thu hồi link ngay. Thiết kế short-lived/scope-bound URLs, object ACL/storage policy và revocation behavior phù hợp classification.

### 14.5. Read replicas và stale ACL

API check ACL trên replica chậm so với primary rồi trả dữ liệu nhạy cảm có thể dùng permission cũ. Tùy risk, dùng primary/revocation authority, version tokens hoặc consistency guarantees ở data boundary. Không giải quyết bằng cách tăng TTL cache vô hạn.

### 14.6. Derived copies có lifecycle riêng

Một user đã xóa khỏi production vẫn có thể tồn tại trong search, analytics, exports và backup. Giảm blast radius privacy cần inventory, retention, delete/correction propagation và restore reconciliation — không chỉ sửa một `DELETE FROM users`.

## 15. Logs, audit và observability: thấy được sự cố mà không tạo kho PII mới

### 15.1. Legacy logs thường có hai vấn đề trái ngược

1. **Thiếu evidence:** không biết ai thực hiện một action nhạy cảm.
2. **Quá nhiều raw data:** request bodies, access tokens, user PII, signed URLs và SQL dumps bị ghi vào log được nhiều người đọc.

Cả hai đều tăng blast radius. Một compromised log-reader có thể trích xuất toàn tenant data nếu logs lưu plaintext, còn attacker sửa/xóa logs thì kéo dài thời gian phát hiện.

### 15.2. Audit decision và business outcome

```json
{
  "eventType": "document.export.executed",
  "actorRef": "user-91",
  "executorRef": "export-worker-prod",
  "tenantRef": "tenant-17",
  "action": "document.export",
  "resourceScopeRef": "project-5",
  "grantRef": "job-grant-901",
  "policyVersion": "policy-v43",
  "enforcement": "ALLOW",
  "outcome": "COMPLETED",
  "caseRef": "export-job-901",
  "occurredAt": "2026-12-03T04:00:00Z"
}
```

**Schema minh họa.** Audit sink phải có trust riêng; các fields `enforcement` và `outcome` do authority/executor đã xác minh phát ra, không tin client tự khai. Không log raw document/body, tokens hay signed download links.

### 15.3. Phân biệt request, decision và side effect

```text
REQUEST_RECEIVED
  -> AUTHENTICATED
  -> POLICY_DENIED / POLICY_PERMITTED
  -> EXECUTION_STARTED
  -> EXECUTION_COMPLETED / FAILED / UNKNOWN
  -> AUDIT_RECEIPT / RECONCILIATION
```

Một log `HTTP 403` **không đủ** chứng minh DB không bị update trước khi trả 403. Test cần quan sát **actual business effects**, provider calls, job creations và storage operations.

### 15.4. Independent audit boundary

Nếu ứng dụng có quyền `DELETE` toàn audit table cùng DB, attacker có thể vừa tác động dữ liệu vừa che dấu. Giảm blast radius bằng:

- App chỉ append theo protected API/identity.
- Audit storage/account/key ownership riêng khi rủi ro cần.
- Restricted reader roles và tamper-evident evidence.
- Retention/minimization riêng cho audit.
- Alerts khi event rate/correlation/heartbeat bất thường.

### 15.5. Log sink cũng có availability risk

Nếu audit là bắt buộc cho privileged operations, lúc sink unavailable cần **durable intent/receipt** hoặc dừng thao tác theo failure policy. Không tự tắt audit hoàn toàn để đạt SLO, cũng không vô hạn retry logs khiến dịch vụ cạn memory.

### 15.6. Metrics giảm blast radius

Theo dõi:

- Access attempts từ workload ngoài expected datasets.
- Cross-tenant DENY/ALLOW bất thường.
- Quyền wildcard mới được cấp.
- Shared credentials còn hoạt động sau migration.
- Egress bất thường hoặc KMS decrypt scope.
- Backup deletion/restore attempts.
- Audit missing-events và privilege-grant drift.
- Time-to-detect/time-to-revoke và kiểm containment.

## 16. Backup, key custody và khôi phục: bảo vệ khả năng tự cứu hệ thống

### 16.1. Recovery plane là mục tiêu quan trọng

Một attacker chiếm application runtime mà có thể **xóa primary data, backup vault và KMS key** sẽ khiến sự cố availability nặng hơn nhiều so với mất một service. Do đó giảm quyền trên recovery plane thường có ROI bảo mật rất cao.

### 16.2. Tách vai trò

```text
application runtime:
  no delete/restore backup
  no change backup retention
  no manage backup encryption keys

backup writer:
  create scoped backup in approved vault
  no arbitrary decrypt/export/delete

restore operator:
  JIT, approval, incident ID, isolated recovery target
  scoped KMS permissions and audit

backup lifecycle:
  delete expired objects according to retention/hold policy
  separate authority from app credentials
```

### 16.3. Immutable backups có điều kiện

WORM/object lock có thể bảo vệ recovery trong một khoảng, nhưng:

- Retention không tự nên vô hạn.
- Cần hiểu exact provider semantics và admin bypass modes.
- Một key deletion có thể khiến ciphertext không restore được.
- Replicas/old object versions cần nằm trong inventory.
- Restore snapshot cũ có thể hồi sinh revoked roles/đã xóa PII.

**Immutability không tự là proof của privacy, integrity, recoverability hoặc key safety.**

### 16.4. Tách dữ liệu nhạy cảm theo class/tenant

Key-per-class/tenant hoặc data segmentation có thể giảm blast radius của một KMS grant. Nhưng nếu DB WAL/backup chứa dữ liệu xen kẽ nhiều tenants, một shared key vẫn có thể cần để phục hồi. Thiết kế theo actual data model, không tuyên bố “per-tenant key” mà mọi bản backup vẫn decrypt bằng global key.

### 16.5. Restore test phải kiểm security state

```text
Selected verified backup
  -> restore into isolated sandbox
  -> reapply current privacy deletions/restrictions
  -> revoke stale sessions/roles/credentials
  -> verify tenant/resource scoping
  -> verify integrity and recovery objective
  -> approved promotion or cleanup test copy
```

Nếu privacy ledger không còn sau restore cùng snapshot cũ, cần một authority độc lập hoặc reconstructable source. Không promote sensitive data khi không biết trạng thái xóa/revocation hiện hành theo policy.

### 16.6. Incident simulation

Thử trong môi trường cho phép:

- Compromised API token xóa được backup không? **Không**.
- Compromised export worker dùng KMS decrypt backup không? **Không**.
- Backup writer có thể thay legal hold không? **Không**.
- DR role có thể restore vào arbitrary external account không? **Không**.
- Một region mất còn backup/key/ledger cần thiết không? **Có theo RPO/RTO được phê duyệt**.

## 17. Refactor authorization không tạo “cổng trung tâm dễ bypass”

### 17.1. Một central PDP không thay final PEP

Khi gom policies vào service mới, nhiều team vô tình:

```text
Gateway checks role
  -> downstream trusts Gateway

CLI/queue/worker
  -> direct DB mutation
  -> no policy check
```

Muốn giảm blast radius phải đặt **PEP tại chính domain/resource boundary** hoặc data boundary, bao gồm direct internal paths.

### 17.2. Chính sách versioned nhưng không bị cache sai

Central PDP/local bundle có thể giúp consistency nếu:

- Verified principal, resource attributes và action từ nguồn đáng tin.
- Policy version/migration rõ.
- TTL và revocation semantics.
- Failure state `INDETERMINATE` khác `PERMIT`.
- Security decision và final business outcome có audit.

### 17.3. Fail securely khi PDP unavailable

```ts
// KHÔNG AN TOÀN:
async function authorize(req: Request) {
  try {
    return await policyClient.check(req);
  } catch {
    return {allowed: true};  // Exposes privileged operations.
  }
}
```

Phương án khái niệm:

```ts
async function requireAuthorization(input: VerifiedPolicyInput) {
  const decision = await policyClient.evaluate(input)
    .catch(() => ({kind: "INDETERMINATE"} as const));
  if (decision.kind !== "PERMIT") throw new AuthorizationDeniedError();
  await obligationGuard.requireSatisfied(decision, input);
}
```

Đây là pseudocode; trong production cần authenticated PDP response, deadline, audit/fail semantics, atomicity/TOCTOU handling và **không tạo side effect trước final check**.

### 17.4. Policy migration bằng shadow evaluation

```text
Legacy policy v1 (effective): PERMIT
New policy v2 (shadow)    : DENY
Observation               : DIVERGENCE
```

Shadow policy không tự enforce. Phân tích sai khác bằng test fixtures và business owners, rồi chuyển từng action sang v2 với canary. Không cho user tự chọn policy version dễ hơn qua header.

### 17.5. Tách decision và enforcement responsibility

Policy service có thể ra quyết định; API/worker/DB boundary phải:

- Chặn unauthorized action.
- Kiểm obligations (approval/MFA/limits).
- Bảo vệ resource owner/tenant/current state.
- Ghi evidence và side effects.

Một `DENY` được log nhưng DB vẫn update là **bypass**, dù policy engine có chính xác.

## 18. Least privilege cho admin và support: containment của insider risk

### 18.1. Helpdesk là đường đặc quyền

Legacy support scripts hay có:

- Một shared `support-admin` credential.
- Truy full DB hoặc object storage để xử lý ticket.
- Impersonation không có case/TTL/audit.
- Tự cấp role mà không cần SoD.
- Khả năng reset MFA của bất kỳ account nào.

Đây là một trust boundary cần kiểm, không chỉ “công cụ nội bộ”.

### 18.2. Thay shared account bằng named session

```text
Verified support agent
  -> ticket/case ID
  -> scoped approved action/resource
  -> short-lived support session
  -> strongly logged impersonation purpose
  -> protected execution + audit
  -> automatic expiry/review
```

Không cho support “trở thành người dùng thật” theo cách audit không phân biệt actor và represented user. Một số operation nhạy cảm như key export, money transfer hoặc role-admin grant có thể cần restriction bổ sung.

### 18.3. Request access thay vì admin vĩnh viễn

Một nhân viên chỉ cần export hai reports không nên được cấp `tenant-superadmin` 30 ngày. Cung cấp scoped request-access flow với actor, tenant, resource, purpose, approver, expiry và revocation. Giảm các grant tồn tại sau công việc.

### 18.4. MFA fatigue cũng là blast-radius issue

Nếu approval/MFA quá khó dùng, nhân viên có thể xin shared account hoặc support bypass, mở rộng blast radius. Thiết kế step-up theo risk, accessible recovery với proofing/audit, và các đường escalation hợp lệ. **Human factors không thay enforcement**, nhưng quyết định liệu controls có được duy trì thực tế không.

### 18.5. Khôi phục quyền trong incident

Break-glass có thể cần nếu IdP/PDP fail, nhưng thiết kế trước:

- Tài khoản/identity đủ assurance.
- Incident scope và phân quyền theo action.
- TTL tự thu hồi.
- Immutable/tamper-evident audit phù hợp.
- Independent post-review.
- Hard constraints không thể override (nếu policy quy định).

Đừng cất một root password dùng chung trong runbook để bất kỳ nhân viên nào đọc được.

## 19. CI/CD và dependency supply chain: ngăn “một build” thành “toàn prod”

### 19.1. Phân ranh giới source và deployment

Một legacy CI job có thể:

```text
checkout untrusted PR
  -> npm install / Gradle plugin
  -> run tests
  -> use production cloud key
  -> deploy image :latest
```

Một compromised package hoặc PR script có thể dùng release credentials. Giảm blast radius bằng **tách identities và runtime isolation** trước khi thay toàn bộ build system.

### 19.2. Build identity khác deploy identity

| Job | Quyền hợp lý | Không cấp |
| --- | --- | --- |
| PR validation | Read source, build/test sandbox | Prod DB/KMS/secrets/deploy |
| Dependency intake | Download artifacts từ trusted registries | Arbitrary publish/deploy |
| Protected release build | Build exact approved source/lock | Tự thay policy/signing trust |
| Artifact signer | Sign known digest theo approved workflow | Đọc all customer data |
| Deploy controller | Promote verified digest | Chạy arbitrary source installer |

### 19.3. Pin artifacts

Lockfile/exact dependency versions, trusted registry routing, verified digests và protected CI actions hạn chế artifact drift. Nhưng **pin không chứng minh code không độc hại**; runtime privileges và build sandbox vẫn cần.

### 19.4. Promote một artifact thay rebuild

```text
Build source + locked dependencies -> Artifact digest D
  -> security tests and SBOM/provenance for D
  -> staging D
  -> canary D
  -> production D
```

Nếu production rebuild lấy dependencies mới thành D2, không thể mượn test evidence của D. Admission policy cần chặn unapproved artifact/version.

### 19.5. Đừng phá rollback

Lưu known-good artifact digest, policy versions và compatibility requirements. Khi rollback, xem xét old vulnerabilities, DB migration và user state; không “phục hồi nhanh” bằng `skipAuthorization=true`.

## 20. Architecture choices: microservice, modular monolith, mesh, segmentation

### 20.1. Đừng giải quyết “shared DB root” bằng “thêm 20 services”

Nếu mỗi service mới vẫn có DB root, broad KMS grants và unrestricted network, **quyền không thay đổi**. Độ phức tạp/number of privileged endpoints còn tăng.

### 20.2. Khi modular monolith phù hợp

- Domain boundaries có thể định nghĩa rõ trong cùng codebase.
- Business transactions chủ yếu trong một DB.
- Team nhỏ hoặc chưa vận hành phân tán trưởng thành.
- Có thể tách worker/DB roles và enforce typed repositories.
- RPO/RTO/scale đáp ứng mà không cần split deployments.

### 20.3. Khi tách service có thể thật sự giảm blast radius

- Domain có dữ liệu/keys rất nhạy cảm nên cần IAM/account riêng.
- Workload cần CPU/network isolation độc lập.
- Incidents cần quarantine một service không ảnh hưởng phần còn lại.
- Data store/credential có thể **thực sự tách**.
- Có team owner, tracing, auth delegation và DR maturity.

### 20.4. Service mesh có thể hữu ích nhưng không thay resource checks

mTLS/workload identity, traffic policy và observability có thể giúp nhiều services. Nhưng:

- mTLS chứng thực workload, không phải end-user ACL.
- Mesh control plane có failure/certificate rotation risks.
- Direct-to-DB/CLI/queue paths có thể bypass network proxy.
- Một shared compromised issuer/CA tạo common-mode failure.

Chọn mesh theo threat/workload maturity, không coi số sidecars là mục tiêu giảm blast radius.

### 20.5. Không tách “security service” thành điểm cấp quyền vô hạn

Một `decryptAny(tenant)` service hoặc “central admin API” với wildcard keys có thể **tập trung blast radius**. Cần scope, identity, approval, purpose, time, audit và enforced per-resource constraints.

### 20.6. Kết luận lựa chọn topology

So sánh bằng **attack-path graph trước/sau**, quyền data plane, failure coupling, cost/SLO và khả năng test. Một topology mới là thành công nếu *thực sự cắt các cạnh nguy hiểm*, không phải vì codebase có thêm folder/repository.

## 21. Fail-secure design khi refactor legacy

### 21.1. Những lỗi thường gặp khi chuyển đổi

| Sự cố | Anti-pattern | Hành vi có kiểm soát |
| --- | --- | --- |
| Identity provider outage | Dùng shared admin token | Chặn privileged action, approved emergency path |
| Policy service timeout | `catch → ALLOW` | Deny/defer hoặc scoped valid capability |
| KMS unavailable | Ghi plaintext export ra disk | Dừng sensitive output, alert |
| DB role migration thiếu grant | Tạm chuyển sang root | Fix grant theo scope, rollback controlled |
| Queue backlog | Tắt job grants vì xử lý chậm | Thêm capacity/quota, grant semantics rõ |
| Network deny phá partner callback | Mở outbound toàn internet | Approved destination exception có TTL |
| Audit collector down | Tắt logging privileged | Durable audit intent hoặc block theo policy |
| Canary error metrics mất | Coi “0 lỗi” và promote | Incomplete evidence, giữ canary |
| Restore old snapshot | Dùng old users/admin grants | Isolated restore + current privacy/security replay |
| Emergency rollback | Deploy unverified image/tag | Known-good digest/policy, review residual risk |

### 21.2. Fail secure không phải cứ trả 403

Với một sensitive export, fail secure có thể là **PENDING** cho đến khi policy/approval có thể được đánh giá. Với thanh toán đã gửi provider, trạng thái có thể là **UNKNOWN_OUTCOME** cần reconcile, không blind retry. Với public static asset, một cache có expiry có thể phù hợp hơn.

### 21.3. Tách lỗi kỹ thuật và quyết định chính sách

```text
PERMIT: policy cho phép và mọi obligations đã kiểm.
DENY: policy từ chối.
NOT_APPLICABLE: không có rule permit phù hợp.
INDETERMINATE: thiếu dữ liệu/quyết định không đáng tin.
UNKNOWN_EFFECT: có thể đã thực hiện external side effect.
```

Một boolean `allowed=false` đơn giản có thể che những trạng thái cần response khác nhau. Không bao giờ chuyển `INDETERMINATE` thành một privileged `PERMIT` chỉ để cải thiện success rate.

### 21.4. Phục hồi không được mở rộng quyền

“Runbook SRE” cần đường khôi phục control planes với quyền tối thiểu, case/TTL/audit. Không dùng recovery như cớ để tắt tenant isolation, audit hoặc bất kỳ hard constraint nào trừ khi policy thật sự xác định exceptions có authority.

### 21.5. Thiết kế theo failure dependencies

Nếu mọi workloads cần remote PDP/KMS/IdP mà ba thành phần ở cùng cluster/account bị xóa trong incident, khả năng phục hồi sẽ kém. Có thể cần **independent recovery domains, protected manifests/keys, bounded offline capability và drills**. Tuy nhiên backup of security state cũng nhạy cảm và cần phân quyền riêng.

## 22. Chọn refactor boundary: cắt quyền trước khi cắt code

### 22.1. Một trình tự có giá trị

```text
Business operation
  -> identify authoritative policy/resource state
  -> define permitted workload actions
  -> restrict data/secret/network scope
  -> verify with direct negative tests
  -> extract module/process if necessary
  -> retire old privileged path
```

Khi tách process trước nhưng không giới hạn quyền, team có thể đã phải chịu distributed failure modes mà blast radius chưa giảm.

### 22.2. Strangler theo capability rủi ro cao

Thay vì thay toàn monolith, có thể chọn **document export**:

```mermaid
flowchart TD
    USER["Verified user"]
    API["Legacy API facade"]
    OLD["Old export implementation"]
    NEW["Scoped export command handler"]
    POLICY["Resource + action PEP"]
    QUEUE[("Durable job/outbox")]
    WORK["Isolated export worker"]
    DB[("Tenant-scoped data")]
    OBJECT[("Scoped output")]
    AUDIT[("Protected audit")]

    USER --> API
    API -. "retired after migration" .-> OLD
    API --> NEW
    NEW --> POLICY
    POLICY --> QUEUE
    QUEUE --> WORK
    WORK --> DB
    WORK --> OBJECT
    NEW -. "request decision" .-> AUDIT
    WORK -. "execution outcome" .-> AUDIT
```

Tách theo **business capability** có thể kiểm đủ admission, execution, data egress và audit, thay vì di chuyển ngẫu nhiên SQL files sang một microservice.

### 22.3. Anti-corruption layer cho legacy

Một adapter có thể chuyển request cũ vào domain command mới:

```ts
type LegacyExportRequest = {
  project_id: string;
  tenant_id: string;  // caller-controlled, untrusted
  export_all?: boolean;
};

async function legacyExportAdapter(
  verifiedActor: VerifiedPrincipal,
  legacy: LegacyExportRequest
) {
  const project = await projects.findAuthoritative(legacy.project_id);
  if (!project) throw new NotFoundError();

  return await exportUseCase.create({
    actor: verifiedActor,
    projectRef: project.id,
    // tenant is derived from project, NOT trusted request tenant_id
    tenantRef: project.tenantRef,
    requestedScope: legacy.export_all
      ? "ALL_PERMITTED_DOCUMENTS"
      : "DEFAULT_PERMITTED_SCOPE"
  });
}
```

**Pseudocode:** Adapter không được tự cho phép `export_all`; domain use case phải validate actual ACL, quotas, approval và data classification. Nếu REST v2 gọi domain handler còn legacy REST v1 đi thẳng DB, migration **chưa đạt**.

### 22.4. Định nghĩa một đường authoritative

Với mỗi sensitive action:

- Có **one authoritative admission policy** hoặc consistent policy contract.
- Có final PEP trước side effect.
- Có typed command/intent rõ ràng.
- Có business invariant được test trong mọi entry point.
- Có audit correlation.
- Không có “trusted internal” shortcut với quyền yếu hơn.

### 22.5. Nếu chưa thể bỏ old path?

Có thể dùng:

- Network/firewall chặn old endpoint từ untrusted networks.
- Restrict old handler DB role.
- Proxy/adapter bắt buộc gọi shared domain authorization.
- Feature flag chọn behavior theo tenant/cohort với security policy chung.
- Audit/alert mọi use old path.
- Deadline/owner để retire.

**Feature flag không phải security boundary** nếu một bypass có thể được bật bởi actor không có authority.

## 23. Data migrations không làm tăng phạm vi truy cập

### 23.1. Migrate dữ liệu là privileged operation

Một migration script thường cần nhiều quyền. Nếu credentials của script được giữ trong application env sau migration, mọi runtime compromise có thể tiếp tục dùng quyền ấy.

Vì vậy:

1. Migration identity độc lập runtime.
2. Scope theo schema/table/tenant batch khi feasible.
3. Protected review và provenance của script/artifact.
4. Time-bound permissions/JIT.
5. Backup/recovery và data validation plan.
6. Audit + revoke sau migration.

### 23.2. Expand-contract pattern

```text
EXPAND:
  add new tables/columns/constraints while keeping old APIs compatible

MIGRATE:
  backfill bounded batches with verified tenant scope
  validate counts/integrity and access policies

SWITCH:
  route selected operations to new guarded path
  monitor outcomes and policy divergences

CONTRACT:
  remove old schema/path/credentials after verification
```

Đừng coi **contract** chỉ là xóa cột: phải xóa cả old permissions, background jobs, shared tokens, bypass routes và copies theo policy.

### 23.3. Dual-write risk

Trong chuyển đổi, ghi đồng thời vào hai stores dễ có partial failure:

```text
Write old DB -> success
Write new DB -> failure
Return HTTP 500
Client retries -> duplicate or diverged state
```

Phải xác định authoritative store, consistency rules, idempotency và reconciliation. Nếu có thể, ưu tiên **single-writer + CDC/outbox/verified backfill** thay vì dual-write mù, nhưng chọn theo nền tảng cụ thể.

### 23.4. Backfill có thể phá tenant isolation

Một script “for every user, update profile” dùng root connection có thể vô tình copy dữ liệu tenant A sang B. Cần:

- Per-tenant batch boundaries, owner, test fixtures.
- Validate source/destination tenant references.
- Idempotent checkpoints theo record/version.
- Bounded concurrency và rate/quota.
- Rollback/compensation nếu output sai.
- Phát hiện attempts ngoài scope qua DB logs và privacy checks.

### 23.5. DB rollback không đảo mọi external effect

Nếu migration đã gửi emails, cấp grants hoặc tạo file exports, rollback schema không xóa các tác động đó. Plan recovery theo side effects thực, không chỉ `git revert`.

### 23.6. Schema compatibility và least privilege

Nếu ứng dụng cũ cần root privilege để chạy sau migration, có thể phải bổ sung **temporary scoped compatibility view/stored procedure** với execution context phù hợp. Nhưng không vô hạn duy trì root role vì “legacy clients chưa nâng”.

## 24. Prioritization worksheet: chấm chất lượng thay đổi bằng evidence

### 24.1. Thẻ đề xuất refactor

Với mỗi candidate, ghi:

```yaml
# Ví dụ contract nội bộ, không phải config tự thi hành.
changeRef: risk-reduction-901
owner: platform-and-security
targetComponent: export-worker
footholdAssumption: worker-process-compromised
currentReach:
  tenants: all
  database: admin
  objectStorage: all-prefixes
  audit: mutable
targetReach:
  tenants: authorized-job-only
  database: scoped-read-only
  objectStorage: designated-export-prefix
  audit: append-only-identity
requiredInvariants:
  - cross-tenant-data-access-denied
  - no-role-management
  - no-backup-deletion
  - no-unapproved-external-egress
rollout:
  mode: staged
  failSafe: true
evidence:
  - direct-permission-negative-tests
  - canary-observability
  - rollback-readiness
```

Các giá trị là minh họa, không là kết quả đo production. “all → scoped” phải được **kiểm bằng effective permissions, side effects và runtime logs**.

### 24.2. Không để low-cost fixes chiếm hết roadmap

Một linter rule dễ áp dụng có thể giảm lỗi mới, nhưng nếu shared root DB role vẫn tồn tại thì rủi ro trọng yếu còn. Có thể phân bổ chương trình:

- **Containment nhanh:** chặn wildcard IAM, protect backups, revoke unused credentials.
- **Foundational:** tenant/AuthZ/domain boundaries và permission ownership.
- **Reliability/observability:** quota, logging, safe recovery.
- **Structural:** tách data/services khi có nhu cầu thực và test coverage.

### 24.3. Một scoring aid không phải quyết định cuối

Một bảng có thể gán mức 1–5 cho:

- Critical asset reach.
- Privilege breadth.
- Likelihood of foothold.
- Expected impact reduction.
- Feasibility/change risk.
- Evidence confidence.

**Không dùng tổng điểm đơn giản để override hard constraints** như “app không được xóa backups”, hoặc so các thang ordinal như số đo vật lý. Security owner phải xem xét các lỗ hổng nghiêm trọng dù implementation cost cao.

### 24.4. Cách đo một experiment

Ví dụ mục tiêu:

```text
Before:
  stolen export-worker credential can read all 120 test tenants
  and mutate user roles; can delete backup objects.

After:
  same credential can only access resources in approved job scope;
  role mutation and backup deletion are denied by DB/IAM.

Verification:
  tested with actual scoped workload identity in sandbox,
  negative probes across tenants,
  no side effects after denied calls,
  audit and runtime policy drift checks.
```

Mọi con số trong ví dụ là dữ liệu giả định để làm bài tập, không phải claim rằng một công ty thực có 120 tenants.

### 24.5. Một thay đổi có thể giảm blast radius mà vẫn tăng risk khác

Tách global DB role thành 100 tenant-specific roles có thể giảm confidentiality impact nhưng làm IAM provisioning và rotation phức tạp. Nếu automation sai, một job có thể không phục hồi đúng. Chọn granularity theo threat/cost, xây **automation, tests và lifecycle** tương ứng.

## 25. Rollout/rollback: security refactor phải chịu được production traffic

### 25.1. Trình tự triển khai

```mermaid
stateDiagram-v2
    [*] --> INVENTORY: Identify real current privileges
    INVENTORY --> DESIGN: Target scopes and invariants
    DESIGN --> SHADOW: Policy/permission dry run
    SHADOW --> SANDBOX: Negative/positive tests
    SANDBOX --> CANARY: Small workload/tenant cohort
    CANARY --> GRADUAL: Metrics and evidence pass
    CANARY --> REVISE: False deny/compatibility issue
    REVISE --> SHADOW: Fix policy, not allow-all
    GRADUAL --> ENFORCED: Broad rollout
    ENFORCED --> RETIRE: Revoke legacy rights and routes
    RETIRE --> MONITOR: Drift and incident drills
    MONITOR --> [*]
```

### 25.2. Shadow mode không phải enforcement

Một service có thể log:

```text
legacyEffective: ALLOW
newPolicyShadow: DENY
wouldBlock: true
```

Người dùng vẫn được phép ở thời điểm đó; không được coi môi trường đã đạt enforcement. Dùng shadow để phát hiện legit flows cần migration, nhưng giữ **compensating controls và deadline** để không kéo dài rủi ro.

### 25.3. Canary nên chọn đúng cohort

Nếu quyền bị tách theo tenant/service, canary phải gồm:

- Common low-risk operations.
- High-risk export/admin workflows qua approved fixtures.
- Internal CLI/batch paths.
- Data có ACL phức tạp.
- Tenant với custom integrations.
- Tình huống cache/replica delay.

Không chỉ test endpoint health trong canary; cần **ALLOW đúng và DENY đúng** theo policy.

### 25.4. Rollback không mở lại quyền cũ vô hạn

Nếu một role mới thiếu `SELECT` của một view hợp lệ, không nên “tạm trả superuser credential” theo mặc định. Khắc phục bằng:

- Bổ sung grant tối thiểu có review.
- Dùng scoped compatibility view/procedure.
- Rollback một policy phiên bản đã duyệt với window/owner.
- Tạm defer một tính năng rủi ro cao nếu an toàn hơn.
- Emergency exception time-boxed có approval và audit.

### 25.5. Dual identity cutover

Để rotate credential cũ sang mới:

```text
T0: Old identity used by all consumers (high risk)
T1: New scoped identity created and validated
T2: First canary consumers switched to new
T3: Observability confirms no unexpected denies
T4: Remaining consumers migrated
T5: Old identity blocked/revoked
T6: Verify no clients use old; remove secrets and policies
```

Từ T1–T5, **quyền cũ vẫn tồn tại**, nên blast radius chưa giảm hoàn toàn. Tối thiểu hóa cửa sổ dual credential và ghi owner/deadline.

### 25.6. Một rollback an toàn cần data

Rollback từ new export service về legacy code có thể phải xử lý:

- Job/outbox state đã enqueue.
- Duplicate jobs/provider effects.
- Output objects đang nằm trong storage.
- Data schema changed.
- Old authz semantics không còn phù hợp.
- New approvals/grants không thể dùng ở old worker.

Vì vậy target rollback phải được test như một **business workflow**, không chỉ “deploy image cũ”.

## 26. Architecture fitness functions: ngăn blast radius phình trở lại

### 26.1. Guardrails thành kiểm tra tự động

Architecture fitness functions là các checks lặp lại để bảo đảm design properties không bị phá bởi thay đổi mới:

```text
No runtime role can ALTER ROLE / DROP critical tables.
No low-risk worker can DecryptBackupKey.
No tenant service can list all customer object prefixes.
No public/worker route can bypass domain resource PEP.
No PR build can read production deploy secrets.
No sensitive action runs after grant expiry.
No privileged changes can disable independent audit.
No deployment uses unapproved artifact digest.
```

### 26.2. Static lint không thay integration

Kiểm rule `no "SELECT *"` hữu ích nhưng không chứng minh row-level security; một query chọn rõ columns vẫn có thể đọc toàn tenant B. Kiểm **effective principal** và side effects thật bằng sandbox tests.

### 26.3. Coverage theo attack paths

Một dashboard hữu ích:

| Boundary | Required proof |
| --- | --- |
| API resource access | Cross-tenant and unauthorized direct calls DENY |
| DB role | Cannot query/mutate outside declared scope |
| KMS | Wrong workload/audience decrypt DENY |
| Queue | Forged/stale/duplicate job cannot exceed scope |
| Storage | Prefix/tenant/list/delete policy enforced |
| Network | Forbidden egress and lateral paths denied |
| CI/deploy | Untrusted build cannot promote unapproved artifact |
| Backup | App/worker cannot delete/restore/archive outside role |
| Audit | Decision/outcome evidence cannot be rewritten by app |

### 26.4. Runtime drift monitoring

Một CI test PASS không đảm bảo cloud IAM/policies về sau không drift. Theo dõi:

- New wildcard grants.
- Unused/long-lived tokens.
- Policy exceptions quá hạn.
- New pathways bypassing proxy/PEP.
- Deployments with unexpected role/image digest.
- Additional copies/replicas of sensitive data.
- Unmonitored privileged sessions.
- Certificate/key rotation failures.

### 26.5. Test SLO và blast radius cùng lúc

Một control làm giảm quyền nhưng khiến mọi requests timeout có thể không khả thi, dẫn tới bypass ngoài quy trình. Đo:

```text
security:
  denied cross-tenant effects
  denied admin/backups/egress attempts
  time-to-revoke compromised credential

availability:
  success rate legitimate operations
  p95/p99 latency
  queue lag and provider retry rate
  RPO/RTO of recovery

operability:
  false-deny and time-to-fix
  approval wait time
  policy drift and alerts
```

### 26.6. Bằng chứng phải gắn đúng phiên bản

“Negative tests đã pass ở v1” không chứng minh v2 vẫn an toàn. Gắn evidence với commit, policy version, deployment artifact digest và workload roles thực. Khi migration giữa policy versions, test compatibility và drift.

## 27. Ma trận kiểm thử âm tính: giả định một foothold đã bị chiếm

**Nguyên tắc kiểm thử:** Chạy trên sandbox/test tenants được ủy quyền, với **effective workload identities và permissions thực** khi có thể. Không tạo truy cập trái phép tới dữ liệu thật, không sửa production IAM hoặc vô hiệu hóa backup/audit để chứng minh lý thuyết. Test phải kiểm **DENY + không có side effect + evidence**, chứ không chỉ HTTP status.

### 27.1. Tài khoản/tenant và dữ liệu

| STT | Tình huống | Bất biến/kết quả cần chứng minh |
| --- | --- | --- |
| 1 | Actor tenant A đọc contract B qua REST | DENY, không đọc dữ liệu tenant B |
| 2 | Actor A gọi GraphQL resolver bỏ route REST | Domain/data PEP vẫn chặn |
| 3 | Partner token của A đoán resource ID B | Không tiết lộ B hoặc existence ngoài policy |
| 4 | Internal authenticated service A gọi resource B ngoài scope | Workload identity không thay ACL |
| 5 | Actor tự khai `X-Tenant-ID=B` | Verified tenant/resolver bỏ claim không đáng tin |
| 6 | Actor tự khai `isAdmin=true` | Permission engine không tin body |
| 7 | API AuthZ DENY nhưng DB query chạy trước | Side-effect/read evidence test phát hiện |
| 8 | Worker scoped A đọc DB tenant B trực tiếp | DB role/view/data PEP chặn |
| 9 | Export worker dùng SQL `UPDATE user_roles` | DB permission denied |
| 10 | Read-only worker cố `DROP TABLE` | Không có DDL privilege |
| 11 | Cross-tenant object key được đoán trong bucket | Storage IAM/resource scope chặn |
| 12 | Worker dùng `ListAllObjects` của global bucket | Không có quyền list toàn kho |
| 13 | Cache contract chỉ dùng contract ID, không tenant | Cache/PEP tests phát hiện leakage |
| 14 | Search index trả B trong kết quả A | Search/data scoping chặn |
| 15 | CDN signed URL sau revoke vẫn dùng quá TTL | Scoped URL expiry/revoke semantics đúng |
| 16 | RLS policy dựa vào session variable do attacker sửa | Threat test phát hiện nếu attacker có SQL execution |
| 17 | DB table owner/bypass role cố bỏ RLS | Runtime role không có quyền bypass |
| 18 | Replica ACL cũ trả ALLOW sau revoke | Consistency/expiry policy chặn |
| 19 | Export A chứa metadata/attachments của B | Output verification FAIL |
| 20 | Tenant A chèn tenantId B vào backfill payload | Migration scope validation chặn |

### 27.2. Credentials, IAM và control planes

| STT | Tình huống | Bất biến/kết quả cần chứng minh |
| --- | --- | --- |
| 21 | Compromised export token dùng KMS signing key | Wrong workload/audience DENY |
| 22 | App runtime cố thay IAM grant cho chính nó | Control-plane policy chặn |
| 23 | App runtime cố sửa backup retention | DENY |
| 24 | App runtime cố xóa backup object/version | DENY |
| 25 | Export worker cố decrypt backup toàn nền tảng | Key policy DENY |
| 26 | Backup writer tự restore ra account bên ngoài | Scope/approval policy chặn |
| 27 | CI PR job thử đọc production deploy token | Token không hiện diện, boundary cách ly |
| 28 | PR install script cố dùng cloud account owner | Không có identity/grant tương ứng |
| 29 | Build job thử publish artifact production | Protected release policy chặn |
| 30 | Deployer dùng image digest chưa verified | Admission policy DENY |
| 31 | Shared credential cũ dùng lại sau cutover | Bị revoke và alert |
| 32 | Token hết hạn vẫn dùng qua cached connection | Enforcement DENY và telemetry |
| 33 | Cross-account role assumption vượt scope | Trust/IAM conditions chặn |
| 34 | Workload identity A dùng token với audience B | Audience validation DENY |
| 35 | Support agent dùng shared admin account ngoài case | Deny named-session/privileged path |
| 36 | Support impersonation cấp role cho chính mình | SoD/restriction chặn |
| 37 | Emergency grant hết TTL nhưng tiếp tục được dùng | Revocation và independent audit |
| 38 | Key admin tự decrypt dữ liệu người dùng | SoD/effective IAM test DENY |
| 39 | Worker đổi region/bucket destination sau approval | Scoped target policy chặn |
| 40 | Admin cố tắt audit trong cùng quyền thay nghiệp vụ | Independent control plane chặn/alert |

### 27.3. Queue, network và operational containment

| STT | Tình huống | Bất biến/kết quả cần chứng minh |
| --- | --- | --- |
| 41 | Queue message `approved=true` giả | Trusted grant check DENY |
| 42 | Job hợp lệ enqueue, grant bị revoke trước execution | Revalidation chặn theo policy |
| 43 | Job cùng command ID được deliver hai lần | Một logical effect |
| 44 | Provider commit nhưng ACK timeout | Reconcile, không duplicate charge |
| 45 | DLQ replay job với scope/tenant cũ | Grant version/expiry recheck |
| 46 | Low-risk worker tạo 50.000 high-cost jobs | Quota/concurrency chặn |
| 47 | Tenant A gây queue saturation | Critical tenant B/workload capacity được bảo vệ |
| 48 | Retry storm khi DB chậm | Bounded retries/backoff và load shedding |
| 49 | Compromised pod gọi identity admin API | Network + IAM chặn |
| 50 | Worker gửi dữ liệu ra arbitrary domain | Egress allowlist chặn/alert |
| 51 | DNS/IP bypass egress proxy | Reachability tests phát hiện |
| 52 | Host-network workload bypass network policy | Test platform-specific controls |
| 53 | Legacy CLI gọi DB trực tiếp ngoài resource PEP | Shared domain/data controls chặn |
| 54 | Gateway AuthN hoạt động nhưng legacy REST v1 bỏ resource check | Security regression FAIL |
| 55 | PDP outage, `catch` trả ALLOW | Deny/defer; không side effect |
| 56 | Audit collector down, privileged change vẫn “success” không evidence | Mandatory audit failure policy chặn hoặc durable record |
| 57 | Log reader tìm thấy raw customer tokens | Redaction/classification checks FAIL |
| 58 | Application cố sửa/delete audit history | Independent permission DENY |
| 59 | Backup restore từ snapshot cũ hồi sinh revoked admin | Security-state reconciliation gate chặn |
| 60 | Restore làm sống lại PII đã xóa | Privacy re-deletion gate chặn |

### 27.4. Migration, rollout và governance

| STT | Tình huống | Bất biến/kết quả cần chứng minh |
| --- | --- | --- |
| 61 | New policy PERMIT, legacy path DENY cho cùng action | Shadow drift được triage, không cho attacker chọn path yếu |
| 62 | Old policy ALLOW, new DENY nhưng new chỉ chạy shadow | Không ghi nhầm là đã enforce |
| 63 | Feature flag tắt AuthZ bị bật bởi runtime actor | Protected control-plane policy chặn |
| 64 | Policy v2 lỗi, rollback thành `ALLOW_ALL` | Rollback gate từ chối |
| 65 | Schema migration backfill A vào partition B | Tenant/data integrity tests FAIL |
| 66 | Dual-write old succeeds/new fails | Reconciliation phát hiện, không mù retry |
| 67 | Old DB root still accepted sau quyền mới rollout | Legacy credential revocation alert |
| 68 | Canary metrics mất nhưng team auto-promote | Promotion gate không chấp nhận thiếu evidence |
| 69 | Quyền IAM đổi ngoài deploy pipeline | Drift alert/approval enforcement |
| 70 | Protected release artifact bị thay bằng mutable tag | Admission kiểm digest |
| 71 | New service dùng lại global cloud key “tạm thời” | Architecture policy test phát hiện |
| 72 | Sensitive route mới không gọi domain PEP | Coverage/mutation test FAIL |
| 73 | Queue worker mới có wildcard object storage grant | Effective IAM tests FAIL |
| 74 | Migration cleanup quên old admin CLI/API | Attack-path inventory/scan phát hiện |
| 75 | Role grants quá hạn do exception vĩnh viễn | TTL/owner review và revoke |

### 27.5. Phân biệt fail secure và business functionality

Một hệ thống an toàn không nên chỉ đạt DENY cho tất cả. Bộ test phải **chứng minh đúng người có quyền vẫn hoàn thành tác vụ hợp lệ** theo SLAs. Nếu người dùng thường xuyên cần bypass để làm việc, chương trình refactor chưa đạt khả năng vận hành.

### 27.6. Test trước/sau cùng một foothold

```text
Foothold: leaked export-worker credential in sandbox

Before:
  can read tenants A/B/C,
  can mutate identity roles,
  can list entire object bucket,
  can delete backup copies.

After:
  can read only approved export job scope,
  cannot mutate identity,
  cannot list outside designated prefix,
  cannot delete backup,
  cannot reach control-plane network paths.

Business path:
  authorized export succeeds within policy budget.
```

Đây là **threat simulation được ủy quyền** trong sandbox. Với production phải dùng telemetry/policy verification không gây dữ liệu thật bị truy trái quyền.

## 28. Positive tests: các thay đổi không phá đường hợp lệ

1. Actor tenant A đọc document A trong ACL và nhận đúng projection dữ liệu.
2. User A gửi export của project được phép; admission ghi đúng canonical intent và grant.
3. Export worker tạo output trong prefix A, TTL và classification đúng.
4. Tenant B vẫn xử lý login/critical requests khi tenant A tạo backlog exports.
5. Report reader đọc đúng view đã phê duyệt mà không có write grant.
6. Security admin thực hiện privileged change qua JIT approved workflow có audit.
7. Support agent xử lý ticket trong scope, sau expiry không còn quyền.
8. New DB role/connection pool phục vụ valid requests với SLO chấp nhận được.
9. Credential rotation chuyển canary consumer và xác nhận old credential ngừng sử dụng.
10. Queue có duplicate delivery nhưng chỉ một logical export/provider effect.
11. Affected worker bị terminate, các workloads khác tiếp tục hoạt động theo SLO.
12. Network segmentation vẫn cho phép đúng KMS/service endpoints cần dùng.
13. Backup controller tạo verified backup, application runtime không có delete permission.
14. Restore hợp lệ trong sandbox đạt recovery objective và privacy/security reconciliation.
15. CI PR builds chạy tests mà không cần production secrets.
16. Protected release deploy artifact digest đã được review/scan/attest.
17. Policy mới chặn unauthorized paths nhưng không deny false positive trên legit resources.
18. App audit ghi final outcome có principal/tenant/job scope mà không chứa raw secrets.
19. DR/break-glass workflow được duyệt cho phép phục hồi trong giới hạn scope/TTL.
20. Legacy path được retire, khách hàng cũ dùng adapter được bảo vệ với cùng security contract.

### 28.1. Vì sao positive tests quan trọng cho containment?

Một permission mới quá hẹp có thể làm billing/restore fail, khiến team khôi phục root credential vào production. Positive tests và operational SLO là **điều kiện để duy trì least privilege trong thực tế**.

### 28.2. Kiểm scope bằng output

Một export trả 200 và có file chưa chứng minh nó đúng scope. Kiểm:

```text
requested tenant/project == approved grant scope
  == DB query/filter scope
  == produced object prefix
  == manifest content classification
  == signed URL recipient/expiry policy
```

### 28.3. Kiểm quyền thực của principal mới

Một unit test mock `dbRole.canWrite=false` không chứng minh cloud/DB IAM. Với sandbox, dùng **actual test identities/roles** và gọi operations được phép/không được phép, kiểm side effects và audit.

## 29. Fault injection: chứng minh containment khi có partial failure

### 29.1. Các điểm lỗi quan trọng

```text
F1: API AuthN thành công nhưng resource ACL lookup timeout
F2: PDP returns INDETERMINATE
F3: Authorization PERMIT, ACL/revocation changes before DB commit
F4: New DB scoped role gets PERMISSION_DENIED on valid path
F5: Shared legacy credential still available to a shadow consumer
F6: New workload identity expires during long-running job
F7: Job queued successfully, enqueue ACK lost
F8: Queue delivers duplicate/reordered command
F9: Export worker creates file, response/outbox commit fails
F10: External provider commits charge, worker sees timeout
F11: Network deny blocks one approved dependency
F12: Network policy enforcer/controller unavailable
F13: Per-tenant quota store unavailable
F14: Cache ALLOW stale after owner revokes rights
F15: Audit collector receives event but durability ACK lost
F16: KMS grant revoked while backup restore runs
F17: Region outage affects DB and policy/backup authorities
F18: Canary policy deployment reaches half the instances
F19: Signing/deploy credential rotates while CI release executes
F20: Emergency JIT permission expires during migration
F21: Backfill script crashes after writing one of two datasets
F22: Legacy endpoint still accepts raw tenant header
F23: Metrics collector down so security alerts show zero
F24: Rollback to old image finds DB schema/data no longer compatible
```

### 29.2. Bốn câu hỏi ở mỗi checkpoint

| Khía cạnh | Kiểm chứng |
| --- | --- |
| **Confidentiality/integrity** | Có dữ liệu/role/secret/side effect nào vượt scope không? |
| **Availability** | Tính năng hợp lệ có degraded behavior theo SLO không? |
| **Reconciliation** | Unknown/partial effects có state và cách xử lý rõ? |
| **Evidence** | Decision, effective identity/policy và actual outcome có audit được không? |

### 29.3. Fault: revoke sau khi cấp phép

```mermaid
sequenceDiagram
    participant U as User
    participant API as API
    participant PDP as AuthZ authority
    participant DB as Database
    participant REV as Resource owner
    U->>API: Change document sharing
    API->>PDP: Check permission at version 7
    PDP-->>API: PERMIT
    REV->>DB: Revoke user's permission / version 8
    API->>DB: Commit change
    Note over API,DB: Nếu không kiểm version/state tại commit, có TOCTOU
```

Có thể xử lý bằng transactional conditional update, version check, scoped grant/ACL serialization hoặc phù hợp với consistency contract. Không mặc định “đã AuthZ một lần ở Gateway” là đủ cho mutation nhạy cảm.

### 29.4. Fault: ambiguous provider outcome

```text
T0: Job grant valid
T1: Worker sends payment command with stable idempotency key K
T2: Provider applies effect
T3: ACK lost
T4: Worker crashes
T5: Restart/reconcile queries outcome using same business identity K
T6: Do not issue duplicate command with a new key
```

Đây là yêu cầu về **integrity blast radius**: một lỗi mạng không được tạo nhiều charges. Outbox hoặc queue retry không tự giải quyết nếu provider key/consumer state không có protocol phù hợp.

### 29.5. Fault: IAM permission quá chặt gây outage

Một role mới `export_reader` thiếu permission cần thiết. Không dùng root credential làm fallback tự động. Có thể:

1. Chuyển affected job sang PENDING.
2. Tìm permission cụ thể bị thiếu và evidence.
3. Cấp **tối thiểu** trong sandbox, chạy positive/negative tests.
4. Đưa reviewed permission version qua canary.
5. Nếu không đạt SLO, xử lý feature-level fallback hoặc emergency policy có authority.

Refactor bền vững cần nhanh chóng sửa **false deny** mà không mở toàn bộ quyền.

### 29.6. Fault: mạng partition và policy authority

Nếu central PDP không khả dụng, kiểm:

- Low-risk reads có thể dùng cached decision với bounded TTL/policy validity không?
- Sensitive writes/role grants có pending/deny?
- Access tokens/grants cũ có giới hạn scope/expiry rõ?
- Drift giữa regions có thể tạo policy disagreement không?
- Recovery/bootstrap authority độc lập có đủ để khôi phục?

Tránh một generic `failOpen=true` cho mọi action.

### 29.7. Test kịch bản giả lập bị chiếm

Một containment drill có thể dùng **test principal sở hữu quyền tương tự một worker**, nhưng không thực sự khai thác môi trường:

```text
Authorized sandbox exercise:
  assume export-worker identity compromised
  probe permitted / forbidden resources
  check IAM/KMS/network responses
  verify no cross-tenant state changes
  measure detection, revoke, recovery
  document unexplained access paths
```

Không chạy thao tác gây hại trên production hoặc thử xâm nhập người khác; mục tiêu là kiểm **security model đã được cấp quyền thử nghiệm**.

## 30. Integration tests: kiểm tác động thật, không chỉ middleware

### 30.1. Test cross-tenant resource isolation

```ts
describe("legacy containment after refactoring", () => {
  it("denies export job from tenant A reading tenant B", async () => {
    const identity = await fixtureScopedWorkerIdentity("tenant-A");
    const job = await fixtureExportJob({
      principal: identity,
      tenantRef: "tenant-B",
      projectRef: "project-B"
    });

    const beforeReads = await dbAudit.countReads("tenant-B");
    const beforeObjects = await objectAudit.countWrites("tenant-B");

    await expect(exportWorker.as(identity).execute(job.id))
      .rejects.toMatchObject({kind: "AUTHORIZATION_DENIED"});

    expect(await dbAudit.countReads("tenant-B")).toBe(beforeReads);
    expect(await objectAudit.countWrites("tenant-B")).toBe(beforeObjects);
  });

  it("cannot use export-worker credentials to change admin roles", async () => {
    const identity = await fixtureScopedWorkerIdentity("tenant-A");
    const before = await dbFixture.roleAssignmentsSnapshot();

    await expect(dbClient.as(identity).setAdminRole({
      subjectRef: "user-91",
      tenantRef: "tenant-A"
    })).rejects.toMatchObject({kind: "PERMISSION_DENIED"});

    expect(await dbFixture.roleAssignmentsSnapshot()).toEqual(before);
  });
});
```

**Đây là pseudocode test**; fixtures và audit APIs giả định. `countReads` chỉ có thể chứng minh chính xác nếu audit đã instrument đầy đủ với correlation/authority; với DB trực tiếp nên test cả permission error và content isolation, không suy từ một counter mock.

### 30.2. Test backup isolation

```ts
it("keeps recovery plane unavailable to a compromised app role", async () => {
  const app = await fixtureRuntimeIdentity("legacy-api-canary");
  const before = await backupVaultSandbox.listSnapshotIds();

  await expect(backupVaultSandbox.as(app).deleteBackup("test-backup-7"))
    .rejects.toMatchObject({kind: "ACCESS_DENIED"});

  expect(await backupVaultSandbox.listSnapshotIds()).toEqual(before);
});
```

Không dùng backup thật của khách hàng. Test nên chạy với **actual provider IAM/resource policies** trong sandbox vì một fake vault mock trả DENY không chứng minh policy production.

### 30.3. Test unauthenticated caller và old endpoint

```ts
it("rejects client-declared tenant on legacy export route", async () => {
  const actorA = await fixtureUser("tenant-A");
  const before = await exportFixture.outputCount("tenant-B");

  const res = await api.as(actorA).post("/legacy/export", {
    tenantId: "tenant-B",
    projectId: "project-B",
    isAdmin: true
  });

  expect([403, 404]).toContain(res.status);
  expect(await exportFixture.outputCount("tenant-B")).toBe(before);
});
```

### 30.4. Test capability grant tại execution

```ts
it("rejects a queued command after grant expiration", async () => {
  const job = await fixtureQueuedJobWithGrant({
    tenantRef: "tenant-A",
    action: "document.export",
    expiresAt: "past-sandbox-time"
  });
  const before = await storageFixture.outputCount("tenant-A");

  await exportWorkerSandbox.execute(job.id);

  expect(await jobStore.get(job.id)).toMatchObject({
    status: "DENIED_EXPIRED_GRANT"
  });
  expect(await storageFixture.outputCount("tenant-A")).toBe(before);
});
```

Những tests này chỉ xác minh một số invariants. Scope còn bao gồm data classification, object URL TTL, privacy deletion/retention và policy/worker identity version.

### 30.5. Test result chưa rõ ràng

Nếu cloud provider/messaging layer trả timeout, test phải kiểm **external state** trước khi kết luận. Không viết:

```ts
// KHÔNG AN TOÀN: timeout có thể xảy ra sau side effect.
catch (err) {
  await provider.charge({newId: randomUUID()});
}
```

Thay bằng **stable business intent**, idempotency/reconciliation và durable state machine. Không có chính sách “retry tối đa 3 lần” nào thay được idempotency.

### 30.6. Mutation testing kiến trúc

Trong sandbox được ủy quyền, cố tình:

- Thay scoped DB role bằng role có `SELECT all tenants`.
- Bỏ final resource PEP ở legacy adapter.
- Bỏ execution-time job grant.
- Chuyển policy `INDETERMINATE` thành `PERMIT`.
- Chuyển cache key từ tenant+actor+resource sang resource ID.
- Cho app role decrypt backup key.
- Cho CI PR job đọc protected deploy secret.
- Cho worker egress tới arbitrary endpoint.
- Tắt audit/missing-event alert.
- Cho support impersonation không case/expiry.

Các architecture fitness tests phải **phát hiện mutation**. Nếu test suite vẫn xanh, bằng chứng containment chưa đủ.

## 31. Case study: thu hẹp phạm vi một compromised Export Worker

### 31.1. Hệ thống bài toán

Một SaaS quản lý hồ sơ có hơn mười năm lịch sử phát triển. Các chức năng: profile, document, billing, search, bulk export, email notification, backup/restore và support impersonation.

```mermaid
flowchart TB
    USER["Web/mobile/partner"]
    GATE["API Gateway"]
    MONO["Legacy monolith"]
    EXPORT["Export worker"]
    BILL["Billing job"]
    ADMIN["Support/maintenance scripts"]
    DB[("Shared DB superuser")]
    OBJ[("Global object bucket")]
    BACKUP[("Backup vault")]
    KMS["KMS / IAM"]
    CI["CI/CD with deploy secret"]
    AUD[("Application-owned logs")]

    USER --> GATE
    GATE --> MONO
    MONO --> DB
    MONO --> EXPORT
    EXPORT --> DB
    EXPORT --> OBJ
    BILL --> DB
    ADMIN --> DB
    EXPORT --> BACKUP
    MONO --> KMS
    CI --> MONO
    MONO -. "events" .-> AUD
```

Hiện trạng giả định:

1. Application và workers dùng chung `LEGACY_DB_ADMIN_PASSWORD`.
2. Export worker đọc toàn tables vì API export hỗ trợ “lọc sau khi lấy dữ liệu”.
3. Object storage access key có quyền list/get/put/delete mọi prefixes.
4. Backup vault trong cùng account và một role runtime được quyền delete snapshots.
5. Queue messages chứa `approved=true` và `tenantId` do producer gửi.
6. Legacy REST v1/GraphQL/internal CLI có các đường kiểm quyền khác nhau.
7. CDN có signed URLs tồn tại quá lâu so với classification.
8. Support có shared admin credential để export khi user bị khóa.
9. CI PR build có production deploy token.
10. Policies bị thay đổi bằng runtime feature flags có thể tắt AuthZ.
11. Audit table nằm cùng DB, application có `DELETE`.
12. Một tenant có thể tạo số lượng export jobs không giới hạn.
13. DB schema migration dùng root credential lưu trong application deployment.
14. Một số services giữ old secrets hơn một năm.
15. Không có inventory rõ về copies trong analytics/index/backup.

### 31.2. Sự cố cần giả định

Trong một red-team/architecture tabletop **được ủy quyền**, nhóm đặt giả thuyết: **export-worker process đã bị chiếm quyền thực thi**. Không cần mô tả exploit path chi tiết, chỉ xem những quyền mà principal hiện có.

```text
Hypothesis:
  attacker controls code running as export-worker-prod

Current reach:
  read/write identity, billing, document and admin tables
  list/download/delete global object buckets
  read backup metadata and possibly delete backups
  create/replay arbitrary queue messages
  egress to public internet
  delete app-owned audit rows

Business consequence:
  confidentiality across all tenants
  integrity of admin/billing state
  availability of DB/backup/queues
  weakened detection and recovery
```

### 31.3. Ba lựa chọn đầu tiên

**Lựa chọn A — Big-bang rewrite thành microservices.** Có thể đem lại ích lợi dài hạn, nhưng thường kéo dài cửa sổ exposed credentials, tăng data migration risk và không trực tiếp cắt các quyền chung nếu triển khai vội.

**Lựa chọn B — Chỉ vá endpoint SSRF, thêm WAF.** Cần làm để giảm initial foothold, nhưng nếu ngày mai một thư viện khác bị compromise, export-worker vẫn có global credentials. Blast radius không đổi.

**Lựa chọn C — Bảo vệ trust planes và worker identity ngay.** Tách DB role, object prefix, KMS access, queue grant, backup control plane, audit identity và egress. Sau đó refactor domain path và chia services nếu metrics chứng minh lợi ích. Trong tình huống này, C trực tiếp thu hẹp hậu quả giả định.

### 31.4. Thiết kế mục tiêu

```mermaid
flowchart TB
    USER["Verified user"]
    API["Domain use case<br/>resource + tenant PEP"]
    JOB[("Idempotent job ledger/outbox")]
    WORK["Export worker<br/>job-scoped identity"]
    DATA[("Read-only tenant-scoped<br/>data access")]
    OUTPUT[("Tenant/job-scoped output")]
    KEY["Purpose-scoped KMS grants"]
    BACKUP[("Independent backup account")]
    AUD[("Independent append-only audit")]
    CI["Protected artifact promotion"]

    USER --> API
    API --> JOB
    JOB --> WORK
    WORK --> DATA
    WORK --> OUTPUT
    WORK --> KEY
    API -. "admission outcome" .-> AUD
    WORK -. "execution outcome" .-> AUD
    CI -. "signed release" .-> WORK
```

Điểm quan trọng không nằm ở số hộp mà ở **các mũi tên bị loại bỏ**:

- Export worker **không** còn kết nối identity role tables với write permission.
- Export worker **không** đọc mọi tenant chỉ vì biết project ID.
- Export worker **không** xóa backup hoặc thay retention.
- Export worker **không** đọc production signing keys.
- Export worker **không** gửi output tới arbitrary external destination.
- Export worker **không** sửa audit evidence.
- Compromised CI PR **không** tự deploy workload có quyền mới.

### 31.5. Phân kỳ theo dependency giữa các thay đổi

| Giai đoạn | Nội dung | Bằng chứng tối thiểu |
| --- | --- | --- |
| Contain | Block backup deletion, CI secrets, global egress | Actual IAM/network deny probes |
| Identity | Issue scoped export-worker identity | DB/KMS/object storage effective policy tests |
| Domain | Centralize verified export intent + resource PEP | Cross-tenant REST/GraphQL/CLI negatives |
| Async | Job grants, idempotency, queues/quotas | Duplicate/revoke/concurrency tests |
| Release | Canary + shadow telemetry + retire old grants | SLO, drift, old-credential denied |
| Verify | DR drill, red-team tabletop, policy ownership | Containment/evidence/recovery report |

### 31.6. Mô tả tiêu chí thành công

Sau triển khai, trong sandbox:

```text
Attacker acting as export-worker:
  - cannot mutate users_roles table
  - cannot read tenant B without bound grant
  - cannot list root customer objects
  - cannot decrypt or delete backups
  - cannot call identity-admin endpoint
  - cannot change release/policy/audit configuration

Legitimate user flow:
  - authorized export completes within accepted SLO
  - scoped output has correct data and TTL
  - revocation/expiry and retries behave according to policy

Evidence:
  - authenticated decision and execution logs
  - actual IAM/DB denies and no unauthorized effects
  - documented residual rights, owner and monitoring
```

### 31.7. Rủi ro còn lại

- Một export worker có scoped authorization vẫn có thể lộ **dữ liệu trong grant hợp lệ** nếu bị compromise.
- Một privileged cloud/DB administrator có thể vượt nhiều lớp nếu organizational control plane chung.
- Resource PEP có bug về ownership/ACL dù role hẹp.
- Backups chứa data cũ và dependent credentials có thể tạo recovery/data privacy tradeoffs.
- Policy rollback hoặc emergency exception có thể mở lại quyền cũ.
- Cross-service dependencies có thể gây outage dù không có global DB root.
- Phát hiện chậm khiến credential trong scope bị lạm dụng lâu; cần monitoring và revoke.

### 31.8. Bài tập phản biện

Một reviewer hỏi: “Tại sao không cấp worker `SELECT` toàn bộ DB nhưng chỉ giới hạn object output prefix?”. Câu trả lời: output prefix giảm một số đường **ghi file**, nhưng compromised process vẫn có thể đọc mọi PII rồi đưa qua logs, external egress hoặc provider API. Cần chặn **read authority ở data boundary** cùng egress/capability restrictions, không chỉ hạn chế kênh output dự kiến.

Reviewer khác hỏi: “Nếu DB connection pool dùng một principal cho mọi tenant, có thể chỉ nhờ `tenant_id` trong WHERE để đảm bảo không đọc ngoài tenant?”. Điều này giảm lỗi code khi kiểm đúng, nhưng **không giới hạn compromised DB client có khả năng chạy arbitrary SQL**. Muốn chống foothold mạnh hơn cần quyền/resource boundary thực sự mà attacker không tự đổi được.

## 32. Roadmap 30/60/90 ngày — khung tham khảo, không phải SLA bắt buộc

Khung dưới đây chỉ minh họa cách chia giai đoạn; thời hạn cụ thể phụ thuộc size, sự cố, compliance, đội ngũ và năng lực triển khai. Với **critical exposure đang có exploit**, không chờ lịch tháng mới containment.

### 32.1. Giai đoạn 1 — Hiểu và chặn tác động nghiêm trọng

**Mục tiêu:** Không cần rewrite mới có thể giảm phạm vi mất quyền nghiêm trọng.

1. Lập inventory workloads, DB/IAM/KMS/storage creds và entry points.
2. Xác định crown jewels và shared control planes.
3. Dùng permission evaluation để xác nhận wildcard grants.
4. Tách backup delete/restore khỏi app runtime nếu currently shared.
5. Tách CI PR/test secrets khỏi production deployment identities.
6. Restrict high-risk arbitrary egress và stale access keys.
7. Thiết lập minimum audit/incident alert và owner.
8. Chọn một capability rủi ro cao để migrate (ví dụ export).
9. Viết invariants và negative tests trước khi thay đường thực thi.
10. Cung cấp emergency rollback/continuity plan không mở wildcard quyền.

### 32.2. Giai đoạn 2 — Tách quyền và domain boundary

**Mục tiêu:** Một foothold không còn có thể đọc/sửa toàn nền tảng.

1. Triển khai scoped DB roles và credential rotation theo consumer.
2. Bổ sung resource/tenant PEP ở domain command handlers.
3. Đưa legacy routes vào shared guarded use case.
4. Scope object storage/KMS/queue grant theo tenant/action/job.
5. Cấu hình bounded retries, quota và worker separation.
6. Dùng shadow/canary, sửa false-denies bằng tối thiểu grants.
7. Loại bỏ old shared credential của cohort đã migrate.
8. Thiết lập backup/audit separation và DR recovery checks.
9. Triaging caches/replicas/analytics copies với sensitivity/retention.
10. Kiểm mức giảm blast radius bằng sandbox compromised-principal tests.

### 32.3. Giai đoạn 3 — Hoàn tất và ngăn tái phát

**Mục tiêu:** Đường cũ không còn tạo bypass và security properties có kiểm soát liên tục.

1. Retire unused legacy endpoints/jobs/scripts.
2. Revoke/grant cleanup và xác nhận no remaining consumers.
3. Architecture fitness functions trong CI + runtime drift detection.
4. Test direct CLI/queue/internal endpoints và RLS/IAM permissions.
5. Chạy incident/tabletop + DR/fault-injection drills.
6. Đo false-deny, task success, SLO/queue lag và approval turnaround.
7. Cập nhật runbooks, IAM ownership, security architecture diagrams.
8. Chuẩn bị phase structural refactor dựa trên số liệu.
9. Review retained exports/logs/backups và policy exception expiry.
10. Ghi ADR/residual risks và revisit triggers.

### 32.4. Exit criteria theo kết quả, không theo thời gian

| Kết quả | Bằng chứng |
| --- | --- |
| Không runtime role nào là DB superuser không cần thiết | Actual effective roles/negative tests |
| Worker bị chiếm không thể truy all tenants | Scoped DB/resource/object probes |
| App không thể xóa backups/audit | Provider IAM/storage/bucket controls |
| Security-critical jobs có execution-time grant | Queue replay/revoke tests |
| Dữ liệu nhạy cảm không bị cache/log cross-tenant | Integration/privacy tests |
| Old credentials/routes đã tắt | Audit traffic/deny probes |
| Legitimate workflows còn sử dụng được | Positive tests, SLO và usability signals |
| Cơ chế phục hồi an toàn | DR/rollback evidence |

### 32.5. Khi business không thể dừng lâu

Có thể triển khai theo **tenant cohort, workload pool, feature partition hoặc deployment slice**. Nhưng nếu một cohort còn dùng shared root credential, phải nhìn nhận rõ **residual platform-wide blast radius vẫn tồn tại**. Không tuyên bố hoàn tất giảm blast radius khi quyền cũ chưa revoke.

### 32.6. Khi có incident giữa chặng

Không nhất thiết đợi migration xong. Một incident runbook:

```text
Detect/triage foothold
  -> identify actual workload identity and effective grants
  -> isolate relevant worker/network/capability
  -> revoke/rotate scoped credentials
  -> preserve independently protected audit/evidence
  -> validate affected tenants/data and external effects
  -> restore service via approved least-privileged path
  -> reconcile, repair and update architecture priorities
```

Tránh cắt shared root credential đột ngột mà không biết mọi consumers nếu điều đó có thể tạo outage lớn; trong sự cố nghiêm trọng có thể vẫn phải thu hồi ngay theo incident authority, nhưng phải có **kế hoạch khôi phục, owner và evidence**.

## 33. Architecture Decision Record (ADR) mẫu

```text
ADR-157: Ưu tiên giảm blast radius trước khi tách legacy monolith

Bối cảnh:
- Nền tảng SaaS đa tenant có monolith, export/billing jobs,
  partner/CLI endpoints, shared database, caches, object storage,
  build/release pipelines và backup/restore workflows.
- Application và background workers từng dùng shared DB superuser
  và global storage/IAM credentials.
- Một foothold ở export worker có thể đọc/sửa dữ liệu nhiều tenants,
  thay privileged roles, tải object data và ảnh hưởng recovery.
- Team đề xuất big-bang microservices/service mesh, nhưng chưa chứng
  minh topology mới tách effective permissions/control planes.
- Business cần duy trì availability, tenant security, audit, DR
  và kiểm soát thay đổi khi phục vụ khách hàng hiện có.

Mục tiêu:
- Một compromised low-privilege workload không thể đọc/sửa mọi
  tenant, thay privileged IAM/roles, xóa backups hoặc audit.
- Chặn side effects ngoài resource/action/tenant scope tại PEP.
- Thực thi least privilege cả ở DB, storage, queue, KMS, network
  và release pipeline, không chỉ ở API Gateway.
- Có khả năng phát hiện, revoke, cô lập và phục hồi độc lập.
- Refactor tăng dần, giữ legitimate workflows và mục tiêu SLO.
- Có evidence của quyền hiệu lực, business outcomes và test results.

Quyết định:
- Ưu tiên containment của quyền dùng chung và blast radius theo
  threat model, không dùng số services/proxies làm KPI.
- Lập catalog asset, principal, effective grants, entry points,
  data/side-effect flows, trust boundaries và downstream copies.
- Bảo vệ recovery/control plane trước: app/worker không có quyền
  xóa/restore backups, thay KMS grants, IAM hoặc audit retention.
- Chuyển runtime/worker khỏi shared root credentials sang scoped
  workload identities, read/write roles và short-lived grants.
- Tại các domain use cases thiết lập function/resource/tenant PEP;
  legacy REST/GraphQL/CLI/queue cùng dùng security contract.
- Execution-time worker grant bind principal, action, tenant,
  resource, purpose, output destination, TTL và policy version.
- Scope DB views/roles, object prefixes, KMS secrets và network
  egress; kiểm effective grants thay vì tên roles.
- Không dựa duy nhất vào client tenant headers, Gateway, mTLS
  hoặc RLS session values có thể được compromised caller tự đặt.
- Bounded per-tenant job quotas, isolated critical pools,
  idempotent commands và provider reconciliation.
- CI untrusted PR/test không có production secrets; protected
  release chỉ promote artifact digest đã được xác minh.
- Security audit độc lập theo risk với verified identity,
  policy decision, final enforcement và execution outcome.
- Caches, analytics/search, exports, logs, backups và DR
  được inventory/retention/tenant-scoped tương ứng.
- Dùng expand-contract, shadow evaluation và canary migration;
  không coi shadow policy đã enforce.
- Revoke old shared credentials/routes/policies sau cutover;
  không bật root/fail-open tự động khi permission/PDP lỗi.
- Có exception/break-glass JIT theo case/TTL/SoD/audit
  và review sau incident, không mở quyền chung vô hạn.
- Architecture fitness tests kiểm quyền thực và side effects,
  kèm fault injection/DR drills và runtime policy drift monitoring.
- Chỉ tách microservices/mesh/PDP khi ranh giới dữ liệu/quyền,
  staffing, SLO và expected containment improvement có evidence.

Phương án không chọn:
- Big-bang rewrite thành hàng chục microservices nhưng giữ
  cùng DB root, IAM wildcard, shared KMS/backup/control plane.
- Chỉ vá SSRF/WAF và coi blast radius đã giảm hoàn toàn.
- Chỉ tách secrets thành nhiều chuỗi cùng quyền superuser.
- Dựa vào tenant_id tự khai trong SQL session hoặc request body.
- Chuyển mọi AuthZ vào Gateway nhưng để direct worker/DB bypass.
- Cache ALLOW dài hạn để che policy service outage.
- Đặt global account admin vào mọi migration/CI/backup jobs.
- Tắt audit hoặc mở network/DB wildcard khi một role bị deny.
- Đánh dấu migration hoàn thành trong khi legacy root routes
  và credentials vẫn hoạt động.

Lý do:
- Đa số đường gây impact lớn trong threat model đi qua shared
  credentials, global data plane hoặc recovery/control plane.
- Cắt các cạnh quyền này có thể giảm hậu quả của nhiều loại
  foothold, kể cả lỗ hổng mới chưa phát hiện.
- Policy/data-layer guards cũng bảo vệ các entry points ngoài
  Gateway, phục vụ defense in depth và complete mediation.
- Refactor theo capability giảm thay đổi đồng thời, giúp đo
  compatibility, SLO, residual risk và rollback thực tế.
- Giữ least-privileged valid workflows làm controls bền vững.

Đánh đổi:
- Role/credential separation tăng policy/identity lifecycle cần
  vận hành, onboarding, rotation và test.
- Narrow privileges có thể gây false-deny/compatibility issues;
  cần instrumentation, canary và scoped repairs.
- Authorization tại domain/data boundary có thể tăng latency;
  cần optimize mà không bỏ resource checks.
- Dữ liệu xen kẽ trong shared DB/WAL/backup làm selective isolation
  phức tạp; data migration có thể cần nhiều giai đoạn.
- Trong cutover còn old credentials nên risk chưa biến mất;
  phải rút ngắn, audit và có ngày revoke.
- Monolith process compromise còn ảnh hưởng modules cùng
  address space; có thể cần structural process separation sau.
- Remote policy/IdP/KMS failures có thể chặn high-risk actions;
  cần recovery path được chuẩn bị và test.

Tiêu chí chấp nhận:
- Cross-tenant read/write trên REST/GraphQL/CLI/internal worker
  bị DENY theo authoritative resource ownership và ACL.
- Export-worker principal không thể UPDATE identity roles,
  SELECT ngoài scoped datasets hoặc quản lý backups.
- Workload KMS/storage/network permissions chỉ trong required
  tenant/job/action scope; privilege escalation probes fail.
- App/PR build không thể sửa IAM/release policy/audit/bucket locks
  hoặc tự deploy unsigned/unreviewed artifact.
- Worker grant hết hạn/revoked, duplicate jobs, provider timeout
  được xử lý theo idempotency/reconciliation và no unauthorized effect.
- Security audit từ protected plane phản ánh decision và actual
  effect, không chứa raw PII/secrets quá scope.
- Backup DR drill phục hồi đúng key/security/privacy state và
  vẫn đạt RPO/RTO đã duyệt.
- Legitimate users và support workflows đạt SLO, false-deny
  được triage mà không trả wildcard quyền.
- Old shared credentials, routes và policy exceptions đã thu hồi,
  kiểm bằng runtime traffic/effective permission evidence.
- CI/security integration và chaos tests phát hiện các regression
  quyền dữ liệu, stale cache, fail-open và pipeline bypass.

Tín hiệu xem lại quyết định:
- Có nhu cầu tenant/data isolation chặt hơn shared DB đáp ứng.
- Nhiều teams cần độc lập deploy/scale và boundaries đủ rõ.
- Containment metrics còn cho thấy một process compromise ảnh
  hưởng nhiều sensitive domains dù IAM đã hẹp.
- Compliance/data residency/backup retention thay đổi.
- Policy complexity cần engine/relation model phân tán hơn.
- Incident mới cho thấy network/control-plane common-mode failure.
- Chi phí vận hành policy roles lớn hơn phương án tách service.

Rủi ro còn lại:
- Compromised workload vẫn lạm dụng dữ liệu và quyền nằm trong
  chính job/grant được phép.
- Root cloud/DB admins hoặc compromised policy/identity issuers
  có thể vượt nhiều kiểm soát; cần SoD và independent evidence.
- Một object-level AuthZ bug có thể tồn tại dù DB role read-only.
- Data copies/caches/exports và provider side effects khó thu hồi
  hoàn toàn sau khi bị lộ.
- Security incident có thể xảy ra trong giai đoạn old/new quyền
  tồn tại song song; cần giám sát và rollback được thiết kế.
- Năng lực RPO/RTO phải được duy trì khi hạn chế privileged access.
```

### 33.1. Cách dùng ADR để phản biện

Một ADR không nên chỉ ghi “chúng ta dùng least privilege”. Cần chứng minh:

- **Quyền nào** bị bỏ và từ principal nào?
- **Trước và sau** compromised foothold có thể chạm assets nào?
- **Test nào** kiểm DENY/no effect?
- **Deadline** nào để tắt quyền cũ?
- **Ai** có thẩm quyền emergency override và hậu kiểm?
- **Rủi ro nào** chưa giải quyết do data/control planes còn dùng chung?

ADR là công cụ ra quyết định và xem lại, không phải chứng nhận hoàn thành Content QA hay security audit.

## 34. Checklist review: ưu tiên giảm blast radius trong legacy

### 34.1. Inventory và threat model

- [ ] Đã liệt kê application modules, background jobs, admin CLI, support scripts và migrations.
- [ ] Đã xác định public/partner/internal endpoints và direct-to-DB/queue paths.
- [ ] Có sơ đồ trust boundaries, identity issuers, data/control/recovery planes.
- [ ] Có asset inventory theo tenant, classification, business criticality.
- [ ] Có data lineage của replicas, caches, object versions, analytics, exports, backups và logs.
- [ ] Mỗi principal/credential có consumer, permission, owner, issue/expiry/revocation path.
- [ ] Có compromised-foothold scenarios cho runtime, worker, CI, admin và partner.
- [ ] Blast radius đo theo actual reachable data/actions/tenants và thời gian, không theo số services.
- [ ] Đã phân biệt threat likelihood, blast radius, detectability và recoverability.
- [ ] Có hard invariants về confidentiality, integrity, availability và privacy.

### 34.2. IAM, secrets và DB privileges

- [ ] Không có runtime credential cần giữ DB superuser mặc định.
- [ ] Application, export, billing, migration và backup roles có effective permissions riêng.
- [ ] Role inheritance, DB ownership, RLS bypass và cloud cross-account trusts được kiểm thực tế.
- [ ] Read-only roles không tự có quyền đọc mọi sensitive tenant data.
- [ ] Data access theo authoritative tenant/resource ownership và ACL.
- [ ] RLS session values không được hiểu là authenticated boundary khi caller có arbitrary SQL execution.
- [ ] Migration/DDL roles có time-bound protected access và không nằm trong runtime env.
- [ ] Shared long-lived secrets được inventory, rotate và có ngày thu hồi.
- [ ] Short-lived identities/grants có subject, audience, action, scope, expiry và revocation policy.
- [ ] Workload KMS keys/prefixes/data classes được giới hạn theo purpose.
- [ ] Runtime không thể tự sửa IAM policies, key grants, audit hoặc backup retention.
- [ ] Support/admin shared accounts được thay bằng named case-scoped sessions khi khả thi.
- [ ] Emergency/break-glass có TTL, approval/SoD, audit và không override hard constraints trái policy.

### 34.3. Entry points và execution

- [ ] REST/GraphQL/RPC/CLI/queue/cron cùng dùng security contract.
- [ ] Function PEP và resource/tenant PEP ở đúng domain/data boundary.
- [ ] Không tin raw client tenant IDs, user headers, `approved` hay `isAdmin` flags.
- [ ] Các privileged obligations (MFA, approval, quota) được enforce trước side effect.
- [ ] Worker xác minh execution-time grant, workload identity và output scope.
- [ ] Job commands có stable identity, atomic claim và idempotent/reconciliation semantics.
- [ ] Grant expiry/revoke/queue delay/cancel semantics được định nghĩa và test.
- [ ] Direct SQL/object/KMS access không bypass business resource restrictions.
- [ ] Policy/cache versioning và consistency với revocation đáp ứng risk level.
- [ ] Legacy adapters được bảo vệ; route cũ chưa được retire có owner/alert.
- [ ] Feature flags không thể tự tắt final AuthZ qua untrusted actor.
- [ ] Denied requests không tạo business/export/provider side effects.

### 34.4. Network, availability và copies

- [ ] Network flows/egress destinations có owner, được allowlist theo yêu cầu thực.
- [ ] Internal/private network không thay workload identity và resource authorization.
- [ ] Direct-IP, host-network, DNS và metadata endpoints được đánh giá với nền tảng thực.
- [ ] Per-tenant/action quotas và shared resource pools hạn chế cross-tenant DoS.
- [ ] Queue lengths, retries, connection pools và backpressure bounded.
- [ ] Critical auth/billing/audit/backups không phụ thuộc vô hạn vào export/report pool.
- [ ] Cache keys và response projection tách actor/tenant/resource/ACL version đúng.
- [ ] Read replicas và distributed policy cache không tạo stale privileged ALLOW trái contract.
- [ ] CDN/signed URLs có TTL/scope và khả năng thu hồi phù hợp classification.
- [ ] Search/analytics/backups/logs có retention, privacy deletion và access controls riêng.
- [ ] Production/CI/proxy không ghi raw secrets hoặc PII không cần thiết vào logs.
- [ ] Independent audit lưu actor, executor, decision, version và actual outcome.
- [ ] App/workers không thể xóa mọi backup hoặc sửa tất cả evidence.
- [ ] DR/restore kiểm key/security/privacy state trước production promotion.

### 34.5. Migration và rollout

- [ ] Thay đổi được chọn theo critical blast radius và measurable risk reduction.
- [ ] Có target scope/permission graph và validation cho mỗi candidate change.
- [ ] Có approved alternative cho các legitimate workflows bị ảnh hưởng.
- [ ] Shadow policy được phân biệt với enforcement thật và có divergence review.
- [ ] Canary gồm valid traffic, sensitive actions, legacy routes và negative probes.
- [ ] Không tự fallback root/wildcard khi new role gặp permission denied.
- [ ] Old/new schema và credentials cùng tồn tại có thời hạn, chủ sở hữu và telemetry.
- [ ] Expand-contract migration xử lý data, roles, secrets, routes, queues và backups.
- [ ] Dual-write/outbox/backfill có idempotency, data integrity và reconciliation strategy.
- [ ] Rollback không mở quyền cũ trái policy hoặc duplicate provider side effects.
- [ ] Known-good artifact/policy rollback được bảo vệ theo version.
- [ ] Legacy privileged identities đã revoke, không chỉ “không thấy được dùng”.
- [ ] Runtime IAM/policy drift và new unguarded routes được cảnh báo.
- [ ] Không tự chuyển sang microservices/mesh trước khi chứng minh trust boundaries thực sự được tách.

### 34.6. Testing và operations

- [ ] Negative tests chạy bằng **actual test principals**, không chỉ mocked permissions.
- [ ] Cross-tenant API/worker/DB/storage denies có side-effect assertions.
- [ ] Test role assignment, backup deletion, KMS decrypt, arbitrary egress bị DENY.
- [ ] Test compromised-build/CI identity không tự deploy/publish prod.
- [ ] Test concurrency/grant revocation/provider UNKNOWN outcomes.
- [ ] Test policy/PDP/cache failures không tự PERMIT.
- [ ] Fault injection cover queue duplicate, audit outage, KMS failure, network partitions, restore.
- [ ] Positive tests chứng minh tasks hợp lệ vẫn đạt availability/latency SLO.
- [ ] Audit event/metric freshness, missing coverage và verifier heartbeat được theo dõi.
- [ ] Có incident runbook để isolate/revoke/recover mà không tắt security toàn cục.
- [ ] Các owner có tài liệu rotate credentials, rollback và emergency JIT.
- [ ] ADR và risk acceptance ghi rõ residual authority/coverage và ngày review.
- [ ] Security QA chuyên môn thực hiện ở giai đoạn phù hợp, không được tuyên bố hoàn tất chỉ từ technical readback.

## 35. Câu hỏi tự đánh giá

1. Blast radius là gì và có những chiều đo nào ngoài số lượng microservices?
2. Blast radius khác attack surface và xác suất xâm nhập như thế nào?
3. Vì sao vá SSRF ban đầu không tự giải quyết hậu quả của credential DB superuser bị lộ?
4. Một compromised worker có thể mở rộng quyền qua những **control planes** nào?
5. Vì sao khả năng xóa backup/audit làm blast radius về availability/recovery nghiêm trọng hơn?
6. Tại sao “tách 20 services” chưa chắc giảm quyền của một foothold?
7. Một modular monolith có thể dùng biện pháp nào để giảm quyền theo module/workload?
8. Một shared database role quá rộng gây rủi ro confidentiality và integrity khác nhau thế nào?
9. Có những loại quyền nào phải loại khỏi ordinary application runtime?
10. Vì sao read-only trên toàn database vẫn có thể là blast radius confidentiality lớn?
11. Data access theo tenantId trong `WHERE` giải quyết vấn đề nào và giới hạn nào?
12. Khi attacker có khả năng thực thi arbitrary SQL dưới cùng role, một session variable RLS có đủ là trust boundary không?
13. PostgreSQL table owner, BYPASSRLS và role inheritance ảnh hưởng effective permission như thế nào?
14. Object storage prefix-scoped permission giảm blast radius của export worker ra sao?
15. Vì sao chặn object output prefix không đủ nếu worker vẫn đọc full DB?
16. KMS grants và signing keys nên được tách theo workload/action/purpose nào?
17. Một backup writer có cần quyền restore/decrypt/delete mọi backup không? Vì sao?
18. Một compromised API process có thể tự tăng quyền thông qua IAM/KMS control plane như thế nào?
19. Bảo vệ backup bằng WORM có thể không đủ khi key/backup admin bị compromise ra sao?
20. Vì sao không nên đặt audit table cho app quyền `DELETE` toàn bộ?
21. Như thế nào là một audit event có thể đối chiếu final policy decision và business outcome?
22. Tại sao HTTP `403` không đủ để chứng minh DENY không có side effect?
23. Một app log chứa raw access tokens có thể tạo blast radius mới như thế nào?
24. Khi dùng CDN/signed URLs, revoke quyền trong app có tự thu hồi file đã share không?
25. Cache key thiếu tenant/actor/resource scope có thể gây cross-tenant leak ra sao?
26. Vì sao authorization cache ALLOW stale sau revoke nguy hiểm?
27. Read replica với ACL chậm có thể tạo policy bypass trong trường hợp nào?
28. Data copies trong search, analytics, backups và exports cần lifecycle gì?
29. Vì sao inventory credential phải ghi consumers và quyền hiệu lực, không chỉ secret name?
30. Tạo nhiều secrets khác nhau cùng quyền root có thực sự giảm blast radius hoàn toàn không?
31. Short-lived workload identity giúp gì cho containment và điều kiện vận hành nào cần?
32. Audience binding của grant/token ngăn loại cross-service misuse nào?
33. Khi rotate shared secret, tại sao cửa sổ dual credential cần được thu hẹp?
34. Vì sao không nên in plaintext secret vào log để kiểm rotation đã thành công?
35. Network segmentation giảm lateral movement nhưng không thay business resource AuthZ ra sao?
36. Tại sao cần egress controls nếu worker chỉ cần gọi internal APIs?
37. Một network proxy dùng wildcard credential chung có thể làm blast radius tăng thế nào?
38. Những bypass network policies như host networking/direct-IP cần được test khi nào?
39. Vì sao queue message chứa `approved=true` không chứng minh có authorization?
40. Admission-time permission khác execution-time job grant như thế nào?
41. Khi job bị dequeue sau khi grant hết hạn, worker cần làm gì?
42. Vì sao một queue message được deliver hai lần có thể gây double payment/export?
43. Stable command ID và canonical business intent giúp idempotency thế nào?
44. Khi external provider timeout sau commit, vì sao không nên retry bằng ID mới?
45. Bulkheads/tenant quotas giúp giảm blast radius về availability ra sao?
46. Rate limiting theo IP có thể thiếu hiệu lực trong threat model nào?
47. Tại sao một tenant có thể làm ảnh hưởng login/billing dù không có quyền data khác tenant?
48. Một central PDP có làm mất trách nhiệm PEP tại domain/worker không?
49. `INDETERMINATE` khác `DENY` và `UNKNOWN_EFFECT` như thế nào?
50. Vì sao `catch { return ALLOW }` nguy hiểm khi policy service gặp sự cố?
51. Khi PDP unavailable, những fallback nào có thể hợp lệ tùy action/risk?
52. Một policy chạy shadow có thực sự enforce DENY không?
53. Nếu REST v2 được bảo vệ nhưng legacy REST v1/CLI còn bypass, phải kết luận migration thế nào?
54. Vì sao một legacy adapter phải derive tenant từ authoritative resource thay vì request tenantId?
55. Feature flag có thể trở thành security bypass nếu actor nào sửa được?
56. Vì sao tách CI untrusted validation và protected release giúp giới hạn một package compromise?
57. Một deployment dùng mutable tag sau staging có thể phá bằng chứng test/digest thế nào?
58. Support shared admin account có thể phá accountability ra sao?
59. JIT/break-glass cần những trường identity, scope, TTL và audit nào?
60. Vì sao MFA fatigue hoặc approval chậm có thể thúc đẩy việc dùng shared admin quyền rộng?
61. Khi nào microservices thực sự giúp security isolation thay vì chỉ tăng số endpoints?
62. Khi nào service mesh/mTLS không giải quyết được BOLA?
63. Vì sao cần test effective DB roles và KMS grants chứ không chỉ đọc tên IAM role?
64. Một migration script có quyền DDL rộng cần được quản lý khác app runtime thế nào?
65. Expand-contract pattern có tác dụng gì và còn những security artifacts nào phải cleanup?
66. Dual-write trong migration có thể gây data integrity risk nào?
67. Backfill trên nhiều tenants cần kiểm source/destination ownership ra sao?
68. Vì sao schema rollback không tự đảo mọi email/payment/external side effect?
69. Khi canary role thiếu permission hợp lệ, vì sao trả lại superuser không phải phương án mặc định?
70. Trong dual identity cutover, lúc nào blast radius mới thực sự giảm đủ?
71. Architecture fitness functions có thể kiểm những invariants nào theo định kỳ?
72. Một static SQL linter có thể thay test cross-tenant DB access thực tế không?
73. Policy drift monitoring cần phát hiện những loại wildcard privileges nào?
74. Vì sao verifier/scanner có zero alerts nhưng heartbeat không hoạt động không chứng minh an toàn?
75. Trong case study, hãy mô tả ít nhất năm cạnh phải cắt khỏi attack-path graph của compromised export worker.
76. Hãy nêu ba thay đổi có thể làm trong monolith mà không cần tách microservice.
77. Trong risk prioritization, tại sao hard constraints không được đổi lấy điểm số cost/impact đẹp?
78. Khi hạn chế quyền gây tăng lỗi/latency, cần đo những metrics nào bên cạnh DENY rate?
79. Khi refactor khiến false-deny, làm thế nào sửa nhanh nhưng vẫn giữ least privilege?
80. Vì sao một refactor đã merge nhưng old shared credentials chưa revoke vẫn có residual platform-wide blast radius?
81. Trong ADR, hãy nêu owners, protected invariants, alternatives, rollout, exit criteria và revisit triggers.
82. Một incident xảy ra giữa migration nên dùng bằng chứng nào để khoanh vùng credentials/tenants bị tác động?
83. Khi khôi phục từ backup cũ, tại sao phải áp dụng lại privacy deletions và revoked roles?
84. Một security control mới làm RTO/RPO không đạt thì phải thiết kế cải tiến nào, thay vì tắt control?
85. Hãy so sánh **giảm attack surface**, **giảm blast radius**, **rút ngắn detection time** và **khôi phục an toàn** trong cùng threat scenario.
86. Vì sao “mọi requests đều qua API Gateway” không bao phủ cron, queue, migrations và backup tools?
87. Khi một package build script bị compromise, quyền gì của CI job quyết định blast radius?
88. Một tenant admin hợp lệ có thể lạm dụng quyền trong scope; cần những quota/audit/rate controls nào?
89. Nếu object-storage key chỉ đọc tenant A nhưng DB role đọc tất cả tenants, blast radius đã giảm ở những chiều nào và còn thiếu ở đâu?
90. Hãy diễn đạt một quyết định ưu tiên như sau: “Chúng ta loại quyền X khỏi principal Y để ngăn tác động Z từ foothold F; bằng chứng là tests T và telemetry M”, thay vì “vì microservices bảo mật hơn”.

## 36. Tổng kết: giảm quyền lan truyền trước khi tái cấu trúc lớn

Trong một legacy system, blast radius thường lớn vì **niềm tin tích lũy không còn được kiểm soát**: mọi tiến trình dùng chung database superuser, jobs tin flags từ queue, support có shared admin, ứng dụng có thể sửa KMS/backup/audit, CI không tách quyền build và deploy, còn dữ liệu người dùng nằm trong nhiều copies chưa kiểm soát.

Để cải thiện theo nguyên tắc secure design:

1. **Giả định một foothold hợp lý đã bị chiếm**, lập bản đồ effective privileges và reachable data/side effects.
2. **Cắt những cạnh có hậu quả lớn nhất**: quyền root/wildcard, cross-tenant access, backup delete, KMS decrypt all, deployment control và arbitrary egress.
3. **Giữ kiểm quyền ở điểm tạo side effect**: domain resource PEP, DB/storage roles, worker execution grant và protected control planes.
4. **Refactor theo capability** qua adapter/strangler/expand-contract, shadow + canary + negative/positive tests; không để old path thành bypass.
5. **Giữ khả năng vận hành** bằng quota/bulkhead, bounded retries, safe failure semantics, independent audit, DR và exception/JIT có scope/TTL.
6. **Thu hồi quyền cũ và theo dõi drift**. Một secret mới, pod mới hoặc microservice mới không làm blast radius nhỏ đi nếu old superuser vẫn còn hoạt động.

**Ghi nhớ:** **Ưu tiên giảm blast radius** không phải “vá ít nhưng chấp nhận breach”; đó là cách làm cho **một lỗ hổng riêng lẻ khó biến thành sự cố toàn nền tảng**, song song với việc phòng ngừa, phát hiện và khôi phục. Hãy đo **những tài sản/tenants/action mà compromised principal thực sự có thể tác động**, không đếm proxy, microservices hay security badges. Một refactor thành công phải chứng minh **quyền thừa đã mất, đường hợp lệ vẫn chạy, các đường bypass bị chặn, recovery vẫn an toàn và old credentials đã bị thu hồi**, với evidence tái kiểm được khi hệ thống tiếp tục thay đổi.
