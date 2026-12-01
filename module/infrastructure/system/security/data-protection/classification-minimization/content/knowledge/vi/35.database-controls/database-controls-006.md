# View thay vì table: Giới hạn dữ liệu được đọc ngay tại Database

> **Chương:** Database  
> **Chủ đề:** View thay vì table  
> **Ngữ cảnh mô-đun:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ. Người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **database view** là lớp truy vấn có tên, phân biệt với base table, table-valued function, materialized view, database synonym và API response projection.
2. Chỉ ra tại sao **cấp SELECT trên một view được giới hạn** có thể giảm phạm vi dữ liệu so với cấp SELECT trên bảng gốc, nhưng không tự tạo bảo mật nếu effective roles còn quyền đọc bảng, schema hoặc export paths khác.
3. Thiết kế views theo **mục đích, recipient, tenant, cột, hàng, sensitivity label, retention và lifecycle state** thay vì tạo view SELECT * rồi coi là tối thiểu hóa.
4. Viết SQL tạo views, database roles, GRANT/REVOKE và kiểm tra positive/negative authorization trong ví dụ PostgreSQL có ghi rõ giả định.
5. Hiểu sự khác nhau giữa **quyền của view owner và invoker**, đặc thù RLS, security barrier, functions có side effects và các giới hạn thay đổi theo DBMS/phiên bản.
6. Đánh giá rủi ro **bộ lọc tenant sai, view JOIN, aggregation, group nhỏ, error/timing inference, metadata leakage, function execution, schema drift và SELECT ***.
7. Phân biệt **logical views với materialized views**, bộ nhớ cache, replicas, CDC, BI exports và snapshots khi đánh giá retention, xóa và quyền truy cập.
8. Tích hợp database views với **Spring Boot/Java repository, parameterized SQL, authentication, service roles, audit, masking và defense in depth**.
9. Xây dựng **policy-as-code, test matrix, review checklist và kế hoạch triển khai** có bằng chứng quyền hiệu lực, không chỉ dựa vào tên view.
10. Nhận diện khi nào nên dùng view, khi nào cần thêm RLS/column privileges/API authorization, và khi nào một view không đủ để đáp ứng mục tiêu bảo vệ.

## 1. View thay vì table nghĩa là gì?

**Database view** là một đối tượng database có tên đại diện cho một câu truy vấn. Khi ứng dụng hoặc người dùng đọc view thông thường, DBMS thực thi logic truy vấn đó để trả những dữ liệu mà view mô tả. Một view **không nhất thiết tạo bản sao vật lý** của dữ liệu, khác với materialized view.

Ví dụ bảng đơn hàng chứa dữ liệu giao vận:

~~~text
delivery_orders:
  tenant_ref
  order_ref
  customer_ref
  recipient_name
  recipient_phone
  delivery_address
  delivery_note
  status
  delivery_zone
  completed_at
  updated_at
~~~

Một đối tác chỉ cần **order_ref, status, updated_at** của những đơn thuộc phạm vi hợp đồng. Thay vì cấp quyền đọc toàn bảng, ta có thể tạo **partner_delivery_status** trả ba trường đó cùng bộ lọc hàng đã được duyệt.

~~~sql
-- Ví dụ logic, chưa bao gồm role/tenant security đầy đủ.
CREATE VIEW partner_delivery_status AS
SELECT order_ref, status, updated_at
FROM delivery_orders
WHERE tenant_ref = 'TENANT-DEMO-1';
~~~

Mục tiêu của phương pháp **View thay vì table** là **giới hạn bề mặt dữ liệu được phép truy vấn ngay tại lớp lưu trữ**, hỗ trợ nguyên tắc **need-to-know, least privilege và data minimization**.

**Điều cốt lõi:** View chỉ giúp khi người nhận **thực sự bị giới hạn vào view** hoặc các đường khác có chính sách tương đương. Nếu role còn SELECT trên bảng gốc, nó có thể bỏ qua view và đọc phone/address trực tiếp.

### 1.1. View là ranh giới truy cập có điều kiện

Việc tạo view không tự động revoke quyền nào. Cần thiết kế **database grants, schema privileges, function permissions, ownership, RLS và đường kết nối thực**. Với dữ liệu đa tenant, xác minh row-level scope là bắt buộc.

### 1.2. View khác che cột trên giao diện

Ẩn cột ở frontend không ngăn người dùng gọi API khác hoặc query database trực tiếp. View giảm dữ liệu ở **đường SQL** mà role được phép đọc, khi quyền cơ sở được thiết lập đúng.

## 2. Vì sao chủ đề này thuộc data classification và minimization?

Trong mô-đun SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION, việc kiểm kê, phân loại và gắn nhãn dữ liệu dẫn đến câu hỏi thực tế: **mỗi consumer cần đọc bao nhiêu dữ liệu để hoàn thành purpose đã được phê duyệt?**

Một bảng có thể trộn:

- Thông tin nghiệp vụ có độ nhạy vừa phải: trạng thái, mã vùng, thời gian cập nhật.
- Dữ liệu liên hệ: tên, phone, địa chỉ.
- Free text: ghi chú có thể chứa PII bất ngờ.
- Chứng từ nhạy cảm: objectRef, đường tải PDF, OCR/text.
- Khóa nội bộ hoặc dữ liệu định danh có khả năng liên kết.
- Các trường đang chịu hold, correction hoặc deletion decision.

Cấp quyền toàn bảng cho BI, reporting hoặc partner có thể **mở rộng purpose và phạm vi bản ghi** ngoài yêu cầu. View có thể đưa ra contract dữ liệu tối thiểu **theo consumer**, giúp chống over-sharing trong SQL, exports, notebooks và ứng dụng.

### 2.1. Ba lớp tối thiểu hóa

| Lớp | Ví dụ | View hỗ trợ thế nào? |
| --- | --- | --- |
| **Cột / field** | Không trả recipient_phone, address | SELECT danh sách cột rõ ràng |
| **Hàng / row** | Chỉ đơn của tenant/purpose phù hợp | WHERE/RLS có authority đáng tin |
| **Chi tiết / precision** | Chỉ zone thay vì địa chỉ, date band thay timestamp | Trả expression/aggregation có review |

Một view không sửa lại dữ liệu nguồn, và một view đã giảm cột không đồng nghĩa đã giảm dòng.

### 2.2. Không dùng nhãn sensitivity làm giấy phép toàn cục

Role “Confidential reader” vẫn không có nghĩa được xem toàn bộ hồ sơ cùng nhãn Confidential. Phải kiểm tra **actor, tenant, record ownership, purpose, allowed actions và lifecycle**; classification là đầu vào cho policy, không thay authorization.

## 3. Các đối tượng cần phân biệt

| Đối tượng | Lưu dữ liệu? | Quyền/rủi ro cần lưu ý |
| --- | --- | --- |
| **Base table** | Có, trừ ngoại lệ storage engine | SELECT có thể đọc raw fields và toàn row scope |
| **Logical view** | Thường không giữ riêng rows | Quyền SELECT trên view, underlying grants và evaluation semantics |
| **Materialized view** | Có snapshot/kết quả được vật lý hóa | Là bản sao, cần classification, retention, refresh/delete |
| **Stored procedure/function** | Thường không là bảng; có thể thao tác dữ liệu | Quyền EXECUTE, SECURITY DEFINER, dynamic SQL |
| **Table-valued function** | Trả bảng từ code/query | Có thể chạy quyền definer và side effects |
| **Synonym/alias** | Chỉ trỏ object khác | Không mặc định che/giới hạn dữ liệu |
| **Database role/grant** | Không chứa data rows | Xác định effective privileges |
| **Row-level security (RLS)** | Policy lọc rows tại table | Cần trust mapping và bypass analysis |
| **Column privileges** | Quyền trên cột | Cần combine với row restrictions |
| **API DTO projection** | Data chuyển tới app/client | Chỉ bảo vệ API path, không tự chặn SQL direct |
| **Data warehouse secure view** | Theo engine cụ thể | Cần vendor semantics, export/owner/policy review |

### 3.1. View không phải materialized view

Một logical view có thể truy vấn trực tiếp bảng nguồn theo thời điểm request. Materialized view lưu kết quả tại một thời điểm hoặc refresh schedule, có thể **chứa dữ liệu đã phải xóa hoặc sửa** dù nguồn đã thay đổi.

### 3.2. View không tự biến dữ liệu thành anonymous

View trả chỉ ba trường nhưng một **order_ref hoặc delivery_zone kết hợp thời gian** vẫn có thể liên kết tới cá nhân. Cần đánh giá output thực, joinability, group size và recipient context.

## 4. Threat model: Bypass view bằng đường nào?

| Đường rủi ro | Tình huống | Kiểm soát |
| --- | --- | --- |
| Direct SELECT base table | BI role còn quyền bảng | REVOKE/least privilege/effective grant test |
| Shared privileged account | App dùng DBA user cho báo cáo | Tách roles, connection identities |
| Other schema/view | View khác còn SELECT * | Catalog lineage và grant review |
| Function/procedure | EXECUTE hàm trả raw phone | EXECUTE audit/definer review |
| Schema search_path | Object/function name resolution bị thao túng | Qualified identifiers, trusted schemas |
| SQL injection | Query nối string do user | Parameterized SQL + DB grants |
| Tenant filter từ client | Client tự đặt tenant_ref | Server-resolved scope, DB RLS/identity |
| View JOIN | Join với data khác tái nhận diện | Review output/inference và privileges |
| Error/timing leak | Predicate/functions tiết lộ dữ liệu giấu | Security barrier/side-channel analysis |
| Base table export | CDC/backup hoặc ETL đọc raw | Data-plane inventory/contract |
| Materialized/cached copy | Snapshot còn PII cũ | Classification, lifecycle và refresh |
| Security definer misuse | View owner quá nhiều quyền | Dedicated owner, review dependencies |
| Row policy bypass | Owner, superuser, BYPASSRLS | Role graph và FORCE RLS theo engine |
| ORM fallback | Repository tự query base table | SQL logging/tests và code boundaries |
| Database metadata | Names/columns/comments lộ schema | Catalog visibility/control |
| Aggregate differencing | COUNT nhỏ hoặc nhiều truy vấn | Minimum cohort and query governance |

### 4.1. Không kết luận bảo mật chỉ bằng SQL source

Câu view chỉ chứa SELECT ba cột là điểm bắt đầu. Phải kiểm tra **role nào có quyền SELECT/EXECUTE ở mọi đường**, có thể dùng owner bypass hay dynamic SQL không, consumer có thể JOIN thêm dữ liệu từ đâu và PEP tại app hoạt động ra sao.

### 4.2. Threat model theo recipient

- Internal reporting có thể tin identity từ doanh nghiệp nhưng không được xem raw phone.
- Partner BI qua cross-account có trust boundary rõ ràng hơn.
- Web user chỉ thông qua API cần **user/tenant/session authorization**.
- Database admin có quyền cao vẫn cần controls/audit riêng; không hứa view chặn superuser.

## 5. Trước khi thiết kế view: Tạo inventory cột, purpose và người nhận

Một bảng inventory có thể là:

| Field | Data category | Sensitivity ví dụ | Ai cần? | Quyết định |
| --- | --- | --- | --- | --- |
| tenant_ref | tenant boundary | Internal/Confidential metadata | DB policy | Không export tùy tiện |
| order_ref | Business identifier, potentially linkable | Confidential context | Status partner | Pseudonymous/opaque reference |
| customer_ref | Linkable personal metadata | Confidential | Internal case service | Không trả partner |
| recipient_name | Personal identity | Confidential | Courier theo assignment | Không trả status BI |
| recipient_phone | Contact | Confidential | Courier khi đang phục vụ | Loại khỏi status view |
| delivery_address | Location | Confidential | Courier theo assignment | Trả region/zone khi đủ |
| delivery_note | Free text | Needs review / possibly Restricted | Authorized support case | Không trả chung |
| status | Operational state | Internal hoặc hơn theo context | App/partner | Có thể trả scoped |
| delivery_zone | Coarse location | Context-dependent | BI aggregate | Xem small-group risk |
| completed_at | Timestamp | Linkable | Analytics/partner | Coarsen khi cần |
| updated_at | Operational timestamp | Context-dependent | Status consumer | Có thể trả |
| evidence_object_ref | Document pointer | Confidential metadata | Case service | Không trả raw signed link |

Sensitivity labels ở trên **chỉ minh họa**, không là taxonomy pháp lý chuẩn. Data owner cần xem **nội dung thực và use case**.

### 5.1. Contract theo consumer

Thay vì tạo một view “all_safe_orders” cho tất cả, có thể có:

- **api_order_status_v1:** order_ref/status/updated_at theo user/tenant.
- **partner_delivery_summary_v1:** opaque_shipment_ref/status theo hợp đồng.
- **bi_zone_metrics_v1:** aggregates đủ nhóm và time buckets được review.
- **support_case_evidence_v1:** minimal evidence fields, case-bound access.
- **courier_active_assignment_v1:** fields cần để giao hàng, time-bound scope.
- **qa_synthetic_orders_v1:** synthetic data, không clone production.

Mỗi contract cần **owner, purpose, recipient, fields, row policy, access rights, retention và version**. View names không thay những điều kiện này.

## 6. Kiến trúc lớp dữ liệu: Base schema và shared schema

Nên phân tách logical boundaries:

~~~mermaid
flowchart TD
    A[(Private base tables)] --> B[Approved SQL views / projections]
    B --> C[Reporting role]
    B --> D[Authorized API service]
    B --> E[Scoped partner data share]
    F[Classification catalog + data owner] --> B
    G[DB IAM + GRANT + RLS + policies] --> B
    G --> C
    G --> D
    G --> E
    H[Audit/Access verification] --> C
    H --> D
    H --> E
    I[CDC/backup/exports] --> J[Separate downstream controls]
~~~

Một database có thể dùng:

~~~text
app_private:
  delivery_orders
  customers
  delivery_evidence
  sensitive_notes

data_contract:
  api_order_status_v1
  partner_delivery_status_v1
  bi_zone_metrics_v1

roles:
  private_table_owner
  reporting_view_owner
  reporting_readonly
  partner_service_reader
  application_writer
  migration_admin
~~~

### 6.1. Cô lập bằng quyền, không chỉ bằng tên schema

Tên schema **app_private** hoặc **data_contract** không có hiệu lực nếu tất cả roles vẫn là database owner. Cần kiểm tra **USAGE, SELECT, CREATE, EXECUTE, role memberships, object ownership, default privileges và future grants** theo DBMS.

### 6.2. Chỉ expose contract đã duyệt

Không cho phép reporting user tự chạy **CREATE VIEW** trên private schema hoặc cài function dùng quyền nâng cấp. Nếu user tạo view trên một bảng đã có quyền đọc, việc tạo view mới có thể mở rộng sharing. Quyền tạo object và owner cần review.

### 6.3. Kênh ngoài DB

Snapshot restore/CDC service có thể đọc base table để phục hồi hoặc đồng bộ; không có nghĩa dữ liệu đó được mở cho BI. Tách workload identity và purpose.

## 7. PostgreSQL minh họa: Bảng nguồn và view ít cột

Phần SQL sau dùng **cú pháp PostgreSQL** để minh họa. Chạy trong **sandbox**, với tài khoản đủ quyền cho DDL và quản trị role. Không copy nguyên lên production khi chưa review schema, migration order, grants, RLS và dependencies.

### 7.1. Dữ liệu nguồn

~~~sql
CREATE SCHEMA IF NOT EXISTS app_private;
CREATE SCHEMA IF NOT EXISTS data_contract;

CREATE TABLE app_private.delivery_orders (
    tenant_ref        TEXT NOT NULL,
    order_ref         TEXT NOT NULL,
    customer_ref      TEXT NOT NULL,
    recipient_phone   TEXT,
    delivery_address  TEXT,
    delivery_note     TEXT,
    status            TEXT NOT NULL,
    delivery_zone     TEXT,
    updated_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_ref, order_ref)
);
~~~

Không dùng data thật để demo. Có thể insert test fixtures hư cấu trong sandbox riêng:

~~~sql
INSERT INTO app_private.delivery_orders
(tenant_ref, order_ref, customer_ref, recipient_phone,
 delivery_address, delivery_note, status,
 delivery_zone, updated_at)
VALUES
('TENANT-DEMO-1', 'SYN-ORDER-001', 'SYN-CUSTOMER-001',
 NULL, NULL, NULL, 'DELIVERED', 'ZONE-SYN-A',
 '2026-01-01T12:00:00Z'),
('TENANT-DEMO-2', 'SYN-ORDER-001', 'SYN-CUSTOMER-002',
 NULL, NULL, NULL, 'ASSIGNED', 'ZONE-SYN-B',
 '2026-01-02T12:00:00Z');
~~~

### 7.2. Tạo view cụ thể và có row constraint

~~~sql
CREATE VIEW data_contract.partner_tenant_demo_1_v1
WITH (security_barrier = true)
AS
SELECT
    order_ref,
    status,
    updated_at
FROM app_private.delivery_orders
WHERE tenant_ref = 'TENANT-DEMO-1';
~~~

Ở ví dụ này, tenant được **cố định trong định nghĩa do database administrator kiểm soát**. Đây là mô hình học tập để test một partner cụ thể, **không phải phương pháp cấp một view cho mỗi tenant ở mọi hệ thống**. Multi-tenant production cần kiến trúc identity, row policy và provisioning phù hợp quy mô.

### 7.3. Những gì view giảm

- Không trả recipient_phone, delivery_address, delivery_note.
- Không trả các bản ghi TENANT-DEMO-2 theo điều kiện cố định.
- Không trả customer_ref.
- Không tự đưa SQL bind/secret vào output.

Nhưng view không bảo đảm **người truy cập có quyền đọc đơn cụ thể** nếu share cho nhóm quá rộng; nó còn cần recipient/role authorization.

## 8. PostgreSQL minh họa: Tách owner và cấp quyền view

Một pattern thông dụng là role đọc view **không có quyền đọc base table trực tiếp**, trong khi view được quản lý bởi owner đáng tin có quyền vừa đủ để tham chiếu các cột nguồn.

~~~sql
-- Chạy với role quản trị trong sandbox thích hợp.
CREATE ROLE reporting_view_owner NOLOGIN;
CREATE ROLE partner_status_reader NOLOGIN;

-- Role sở hữu view cần đọc được các cột được tham chiếu.
GRANT USAGE ON SCHEMA app_private TO reporting_view_owner;
GRANT SELECT
    (tenant_ref, order_ref, status, updated_at)
ON app_private.delivery_orders TO reporting_view_owner;

-- Sau khi tạo view bởi principal được phép đổi owner:
ALTER VIEW data_contract.partner_tenant_demo_1_v1
OWNER TO reporting_view_owner;

-- Người đọc chỉ được quyền trên schema/view public contract.
GRANT USAGE ON SCHEMA data_contract TO partner_status_reader;
GRANT SELECT ON data_contract.partner_tenant_demo_1_v1
TO partner_status_reader;

-- Đảm bảo không có direct grants từ hệ thống này.
REVOKE ALL ON app_private.delivery_orders
FROM partner_status_reader;
REVOKE ALL ON SCHEMA app_private
FROM partner_status_reader;
~~~

**Đây là một tập DDL minh họa**, không phải bản migration hoàn chỉnh. Lệnh ALTER OWNER có các **điều kiện role membership/ownership/CREATE privilege** theo PostgreSQL; trong deployment thật, cần tạo view dưới đúng owner được quản trị hoặc provision qua migration role có khả năng hợp lệ.

### 8.1. Không suy privilege chỉ từ REVOKE

Một role vẫn có thể kế thừa quyền từ **role memberships, PUBLIC, role khác hoặc ownership**, hoặc đi qua function/procedure. Kiểm tra **effective privilege graph**, không chỉ vì câu REVOKE trả thành công.

### 8.2. NOLOGIN là group role

Role NOLOGIN không tự cho người dùng kết nối. Với account thực tế cần **login/service role** được quản trị, sau đó gán quyền phù hợp và kiểm tra session identity. Không dùng credential DB owner/migration admin làm reporting connection.

### 8.3. Tại sao view owner phải đủ quyền?

Với PostgreSQL mặc định, quyền truy cập quan hệ nguồn qua view thường được kiểm theo **view owner**; do đó owner cần quyền thích hợp ở underlying table. Khi dùng **security_invoker views**, mô hình quyền thay đổi; phần sau sẽ phân tích.

### 8.4. Grant cho future objects

Một migration mới có thể thêm bảng/view mà default privileges cấp quyền rộng bất ngờ. Cần review **ALTER DEFAULT PRIVILEGES, role inheritance và schema CREATE grants** theo cấu hình thực tế. Không để “read all future tables” vô tình mở field Restricted.

## 9. RLS và multi-tenant: View không thay row-level security

Một view chứa WHERE tenant_ref = 'TENANT-DEMO-1' có thể hợp lý để minh họa một đích cố định; nhưng với nhiều nghìn tenants, việc maintain mỗi view riêng khó mở rộng. **Row-level security (RLS)** có thể là lớp bảo vệ theo identity đáng tin, kết hợp với views để giảm columns.

### 9.1. Tenant lấy từ đâu?

Không nên:

~~~sql
-- CẢNH BÁO: KHÔNG xem là tenant authorization.
WHERE tenant_ref = current_setting('app.tenant_ref');
~~~

Nếu bất kỳ session user nào cũng có thể **SET app.tenant_ref** theo ý mình, expression đó chỉ đọc một chuỗi do caller kiểm soát và **không chứng minh tenant**. Ngay cả khi session variable do app set, pool/transaction reuse và SQL injection còn có thể gây lẫn scope nếu không có trust design.

### 9.2. Mô hình có thể phù hợp

- **Một DB role theo tenant/recipient scope** khi quy mô và quản trị cho phép, RLS mapping server-side theo identity đó.
- **Tenant-scoped view cố định** cho một subset recipient đặc biệt, với grant quản trị và no direct table access.
- **Application authorization** dùng authenticated principal và resource owner, truy vấn view có filter được parameterize; DB role không có quyền base table.
- **RLS với trusted identity binding** ở DB layer, có test row access/bypass/connection pooling.
- **Stored procedure có thẩm quyền** nhận context đã xác thực và tự kiểm tra access, không tin client-provided role/tenant.

Mỗi phương án có trade-off; với sản phẩm thực, nên chọn một nơi **chủ trì authorization** và bổ sung các lớp kiểm tra độc lập, không trông chờ các filters tùy chọn do client thêm vào.

### 9.3. Không dựa vào WHERE của truy vấn client

Một BI user có thể quên WHERE hoặc đổi filter. Nếu role có quyền SELECT full table, việc dặn “nhớ lọc tenant” là **governance trên giấy**, không phải enforcement.

## 10. PostgreSQL: security_invoker, owner privilege và RLS

Trong PostgreSQL, cơ chế quyền view có những chi tiết quan trọng và phụ thuộc version.

| Cơ chế | Ý nghĩa tổng quan | Hệ quả thiết kế |
| --- | --- | --- |
| View mặc định | Các quyền referenced relations thường theo view owner | Reader có thể đọc view mà không có direct SELECT trên table |
| View với security_invoker=true | Quyền referenced relations được kiểm như invoking user; có từ PostgreSQL 15 | Nếu reader không có quyền table cần thiết, view có thể không đọc được |
| RLS trên table | Lọc hàng theo policy và role áp dụng | Cần xét table owner/bypass roles và view semantics |
| FORCE ROW LEVEL SECURITY | Buộc table owner chịu RLS trong nhiều trường hợp | Không áp cho superusers/BYPASSRLS; cần review đầy đủ |
| security_barrier=true | Giới hạn một số phép optimizer đưa expression qua điều kiện view | Không thay privilege/RLS hoặc loại mọi side-channel |
| SECURITY DEFINER function | Function có thể chạy với quyền owner | Phải review code, search_path, EXECUTE grants |

### 10.1. Không phối hợp security_invoker và thiếu table grants rồi mong vẫn chạy

Ví dụ:

~~~sql
CREATE VIEW data_contract.invoker_example_v1
WITH (security_invoker = true)
AS
SELECT order_ref, status
FROM app_private.delivery_orders;
~~~

Với invoker view, reader cần quyền trên underlying relations theo semantics engine. Nếu policy của bạn muốn **không cấp bất kỳ quyền đọc trực tiếp nào trên base table cho reader**, cấu hình invoker view ở ví dụ trên có thể mâu thuẫn với mục tiêu. Đây là lý do cần **chọn rõ mô hình owner/invoker, RLS và grant graph**, không chỉ bật một cờ “security” theo tên.

### 10.2. RLS có thể bị bypass bởi owner hoặc privileged roles

Trong PostgreSQL, table owner thường có khả năng bypass RLS trên bảng do mình sở hữu trừ khi FORCE RLS phù hợp; superuser và role có BYPASSRLS có ngoại lệ theo DBMS. View default owner access có thể tương tác với chính sách RLS **theo view owner**, dẫn tới tập hàng khác với dự đoán “theo người gọi”. Vì vậy phải dùng **low-privilege view owner** và kiểm thử actual rows với từng database role.

### 10.3. RLS và quyền SELECT cột khác nhau

Ngay cả khi policy RLS chỉ cho các hàng của tenant A, nếu role có SELECT full table thì vẫn có thể đọc **phone/address của A**. RLS bảo vệ **rows**; view/column grants/masking xử lý **fields**. Cần phối hợp theo mục tiêu.

### 10.4. Không giả định DBMS khác cùng semantics

SQL Server, Oracle, MySQL, PostgreSQL và các cloud warehouses khác nhau về invoker/definer, ownership chaining, RLS, view validity và function permissions. Đừng sao chép PostgreSQL DDL sang DBMS khác mà không đánh giá đúng tài liệu vendor/version và thực thi negative tests.

## 11. View theo cột: Loại bỏ raw fields nhưng vẫn bảo vệ identifiers

Một view có thể trả thông tin trạng thái:

~~~sql
CREATE VIEW data_contract.order_status_v1 AS
SELECT
    tenant_ref,
    order_ref,
    status,
    updated_at
FROM app_private.delivery_orders;
~~~

**View này chưa an toàn cho partner multi-tenant** nếu không có RLS/purpose enforcement đúng. Nó là **column projection**, không phải finished sharing policy.

### 11.1. Reference vẫn có thể nhạy cảm

OrderRef/tenantRef là identifiers có khả năng liên kết với dữ liệu khác. Dùng **opaque recipient-scoped reference** hoặc thực hiện ánh xạ ở tầng đáng tin khi yêu cầu không cần internal ID. Hash nguyên reference không tự là anonymization nếu keyspace nhỏ, có oracle hoặc mapping.

### 11.2. VIEW không hỗ trợ che mọi nội dung ẩn theo mặc định

Một view SELECT delivery_note có thể phát raw text chứa ID/phone không được schema gắn nhãn. Không đưa free text vào “status-only” view; sử dụng **reviewed transformation** và DLP phù hợp khi thật sự cần.

### 11.3. Không lấy mã hóa làm lý do expose cột raw

Cột phone được mã hóa ở DB vẫn là dữ liệu nhạy cảm nếu query layer hoặc service có thể decrypt. Classification theo khả năng sử dụng và nhận diện, không theo bytes được lưu.

## 12. View theo hàng: Scope tenant và lifecycle

Một consumer chỉ có thể được xem những đơn:

- Thuộc tenant đã xác thực.
- Nằm trong case hoặc assignment được duyệt.
- Chưa bị revoked hoặc quá hạn mục đích.
- Không thuộc trạng thái cần ngừng serving.
- Thuộc thời gian, vùng hoặc record subset cần xử lý.

~~~sql
-- Chỉ minh họa bộ lọc theo nhóm và lifecycle,
-- KHÔNG là chính sách tenant động cho multi-tenant.
CREATE VIEW data_contract.demo_active_delivery_v1 AS
SELECT
    order_ref,
    status,
    updated_at
FROM app_private.delivery_orders
WHERE tenant_ref = 'TENANT-DEMO-1'
  AND status IN ('ASSIGNED', 'DELIVERING');
~~~

### 12.1. Lifecycle state cần nguồn tin cậy

Một ứng dụng không thể dùng client-supplied **isDeleted=false** làm quyết định view; trạng thái correction/deletion/hold phải đến từ database/ledger có authority. Nếu privacy decision nằm trong hệ thống khác, view query alone có thể stale; cần serving policy hoặc reconciled state.

### 12.2. Không suy status bằng retention

Một đơn có status DELIVERED có thể vẫn cần giữ chứng từ vì nghĩa vụ hợp lệ; ngược lại, giữ chứng từ không có nghĩa courier tiếp tục được xem địa chỉ. **Retention và permission to process** là hai quyết định độc lập.

### 12.3. Bộ lọc không đúng khi JOIN

Nếu view lọc orders tenant A nhưng JOIN vào customer table chỉ bằng customer_ref không scoped tenant, nó có thể gắn nhầm dữ liệu tenant B. Dùng composite keys/predicates và kiểm thử negative cases, không chỉ xem SQL trả đúng số hàng trong bộ sample nhỏ.

## 13. View để masking/redaction: Giới hạn và nguy cơ suy luận

Một view có thể trả **coarse zone** thay địa chỉ, hoặc một placeholder thay phone:

~~~sql
-- Ví dụ hạn thông tin, không mang nghĩa anonymization.
CREATE VIEW data_contract.demo_zone_summary_v1 AS
SELECT
    order_ref,
    status,
    COALESCE(delivery_zone, 'UNKNOWN') AS zone_code
FROM app_private.delivery_orders
WHERE tenant_ref = 'TENANT-DEMO-1';
~~~

### 13.1. Những điều không nên làm

- Dùng substring(phone, ...) rồi mặc định Public vì chỉ còn vài số cuối.
- Hash email không salt/key rồi mặc định không thể dò.
- Trả postal code/timestamp rất chính xác cho nhóm hiếm.
- Dùng field **masked_phone** nhưng view khác hoặc join vẫn expose phone.
- Materialize view che fields, nhưng retained snapshots cũ vẫn chứa raw.
- Tạo “masked” view bằng SELECT * và thay đúng một field.

### 13.2. Declassification cần review output

Khi purpose đòi hỏi share rộng, một output đã tổng hợp/masking có thể được **đánh giá phân loại lại** dựa nội dung, khả năng liên kết, recipient và approved transformation version. Nhưng view không tự xóa thông tin ở nguồn; classification của base table vẫn cần giữ.

### 13.3. Cần giảm rò cả metadata

Ngay cả tên cột/view hay database comments có thể tiết lộ domain hoặc trường nhạy cảm. Không ghi plain customer name vào view name, materialized view key hoặc trace query metadata.

## 14. GRANT/REVOKE: Quyền hiệu lực quan trọng hơn câu lệnh đã chạy

Khi thiết kế “View thay vì table”, kiểm tra tối thiểu:

1. Reader có **USAGE** trên contract schema cần thiết?
2. Reader có **SELECT** trên đúng views?
3. Reader có quyền **SELECT trên base tables** từ direct/inherited/PUBLIC grants?
4. Reader có quyền **CREATE** trong schema không?
5. Reader có **EXECUTE** functions trả raw hoặc thao tác với underlying tables?
6. Reader có thể assume **higher-privilege roles** không?
7. View owner có bypass RLS hoặc có privilege quá rộng không?
8. Có **default privileges/future grants** mở bảng mới không?
9. Có schema/view khác trỏ raw table không?
10. Service credentials được dùng ở BI/reporting có phải application writer/admin?
11. Có backup/replica/CDC connection ngoài control path không?
12. Khi REVOKE, session/token/connection pool/cached result nào còn sống?

### 14.1. PostgreSQL: Thử thông tin privilege

~~~sql
-- Ví dụ trợ giúp trong PostgreSQL; kiểm tra role memberships
-- và các đường bypass khác theo môi trường thực.
SELECT
  has_table_privilege(
    'partner_status_reader',
    'data_contract.partner_tenant_demo_1_v1',
    'SELECT'
  ) AS can_select_view,
  has_table_privilege(
    'partner_status_reader',
    'app_private.delivery_orders',
    'SELECT'
  ) AS can_select_base_table;
~~~

Kỳ vọng logic cho mô hình không cấp direct table là **true/false**, nhưng đây **không chứng minh toàn bộ security state**. Role NOLOGIN và group inheritance, SECURITY DEFINER functions, RLS, database owner và effective session identity phải được kiểm thử riêng.

### 14.2. Negative probe bằng đúng role

Trong sandbox, kết nối bằng **application login role** (hoặc SET ROLE phù hợp với quyền thực), thử:

~~~sql
SELECT * FROM data_contract.partner_tenant_demo_1_v1;
-- Should return only approved columns and tenant rows.

SELECT recipient_phone
FROM app_private.delivery_orders;
-- Should be denied for a strictly view-only reader.
~~~

Đừng chỉ thử bằng migration/admin account: principal có quyền cao sẽ khiến test bypass sai mà vẫn trả kết quả tốt.

### 14.3. GRANT SELECT trên view không tự revoke access đã có

Nếu đã cấp quyền base table trước đó, thêm view rồi grant view **không làm mất table privileges**. Migration cần plan revoke, compatibility, connection pool state và downstream jobs, với kiểm chứng không phá workflow hợp lệ.

## 15. Security barrier, optimizer và functions có thể làm rò thông tin

Một view có WHERE không có nghĩa mọi engine sẽ luôn thực hiện các bước theo thứ tự nhìn thấy trong SQL text. **Query optimizer** có thể push predicates và sắp xếp các phép toán để tối ưu. Khi người gọi đưa **functions hoặc expressions do họ kiểm soát** vào truy vấn, có thể phát sinh side channel hoặc lỗi chứa thông tin từ các hàng mà view dự định che.

### 15.1. Security barrier trong PostgreSQL

Một view đặt tùy chọn **security_barrier = true** có thể hạn chế một số phép optimizer đẩy non-leakproof expressions trước điều kiện an ninh của view. Tuy nhiên:

- Không phải một bộ lọc all-purpose cho mọi side channel.
- Không thay **tenant authorization, column restriction, RLS hoặc least-privilege role**.
- Có thể ảnh hưởng query plan/performance.
- **Leakproof functions** được optimizer xử lý theo semantics riêng; việc đánh dấu leakproof là vấn đề đặc quyền và correctness.
- Không làm view owner hay functions bên dưới tự an toàn.
- Không ngăn user có direct SELECT trên underlying table.

### 15.2. Functions có lỗi hoặc side effects

Giả sử một UDF tùy biến được gọi trong WHERE và trả error message có nội dung đầu vào. Một truy vấn được tối ưu lại có thể dẫn đến **error/timing behavior** phản ánh giá trị nhạy cảm. Phải review **function volatility, leakproof assumptions, exception messages, search_path, EXECUTE grants và quyền của function owner**.

### 15.3. SECURITY DEFINER function không phải lối tắt

Một function có thể chạy với quyền owner và trả dữ liệu vượt view nếu arguments hoặc dynamic SQL không được validate. Cần:

1. Dedicated owner ít quyền.
2. Validate actor/scope trong nơi có thẩm quyền.
3. Dùng **parameterized dynamic SQL** nếu thực sự cần.
4. Qualify tên object, đặt trusted search_path theo semantics DBMS.
5. Hạn EXECUTE grants.
6. Không gắn raw sensitive values vào errors/logs.
7. Test trực tiếp từ untrusted database role.
8. Review function/source dependencies khi thay migration.

### 15.4. Giới hạn của bài

Không có một tên cờ “secure view” áp cho mọi DBMS và mọi rủi ro. Các hệ thống có cơ chế kiểm soát planner, functions và ownership khác nhau; cần triển khai theo **phiên bản cụ thể** và chứng minh bằng effective access tests.

## 16. JOIN và khả năng tái nhận diện qua views

Một view có thể không chứa phone nhưng JOIN sang bảng khác làm lộ danh tính hoặc thuộc tính nhạy cảm.

Ví dụ:

~~~text
orders_view:
  order_ref, zone, completed_at

courier_assignments_view:
  order_ref, courier_ref, shift_ref

external_directory:
  courier_ref -> identifiable person

Joined:
  zone + exact timestamp + courier_ref
  may reveal work or delivery pattern
~~~

### 16.1. Foreign keys và tenant scope

Nếu hai bảng chứa cùng order_ref ở tenants khác nhau, JOIN chỉ trên order_ref có thể sai dữ liệu và lộ cross-tenant. Dùng **composite tenant-aware keys** và kiểm chứng authorization từ role đáng tin.

~~~sql
-- Minh họa join đúng khóa tenant trong sandbox.
SELECT o.tenant_ref, o.order_ref, o.status
FROM app_private.delivery_orders AS o
JOIN app_private.delivery_assignments AS a
  ON a.tenant_ref = o.tenant_ref
 AND a.order_ref = o.order_ref
WHERE o.tenant_ref = 'TENANT-DEMO-1';
~~~

Bảng delivery_assignments chỉ là **giả định minh họa**, không được tạo trong phần SQL đầu. Trong triển khai thực phải có cấu trúc và constraints phù hợp; không copy snippet chạy như migration hoàn chỉnh.

### 16.2. Inference bằng nhiều views

Một role có thể chỉ SELECT các views “vô hại” riêng lẻ nhưng khi JOIN, tập thông tin kết hợp lại nhận diện người. Review **effective privileges trên tất cả views cùng role**, không chỉ từng output độc lập.

### 16.3. Chia sẻ timestamp quá chính xác

Status, zone và millisecond timestamp có thể tạo một tổ hợp độc nhất. Nếu consumer chỉ cần báo cáo theo ngày, cân nhắc **time bucket** hoặc aggregation, nhưng nhóm nhỏ vẫn cần đánh giá.

### 16.4. Không lạm dụng opaque IDs

Một opaque orderRef không tự bảo vệ nếu có public lookup endpoint hoặc cùng reference được phát cho nhiều recipients. Scope identifiers theo purpose/recipient khi cần, và có mapping tại boundary được kiểm soát.

## 17. Aggregate views và small-group inference

BI có thể cần đếm số đơn theo khu vực thay vì raw orders:

~~~sql
CREATE VIEW data_contract.demo_zone_metrics_v1 AS
SELECT
    delivery_zone AS zone_code,
    COUNT(*) AS order_count
FROM app_private.delivery_orders
WHERE tenant_ref = 'TENANT-DEMO-1'
GROUP BY delivery_zone;
~~~

View này giảm chi tiết row-level, nhưng **chưa mặc định phù hợp để chia sẻ công khai**. Nếu một zone chỉ có một đơn, một phép thống kê có thể làm lộ thông tin; kết hợp nhiều filters/time windows có thể khôi phục dữ liệu cá nhân.

### 17.1. Các rủi ro

- **Small cells:** Nhóm chỉ gồm một/vài record.
- **Differencing:** So một view với view khác để suy một record.
- **Membership inference:** Suy người/đơn có trong tập.
- **Attribute inference:** Suy status/loại giao từ aggregate.
- **Temporal snapshots:** So cùng metric qua hai thời điểm.
- **Joinability:** Kết hợp dashboard với dữ liệu ngoại vi.

### 17.2. Tránh dùng HAVING như bằng chứng đủ

Một threshold số hàng tối thiểu có thể giảm một số rủi ro nhưng **không bảo đảm chống differencing và repeated queries**. Có thể cần cell suppression, coarsening, query budget, rate controls, approved fixed reports hoặc formal privacy mechanism khi phù hợp. Chọn theo threat model và mục đích.

### 17.3. Query quyền động

Nếu BI user được tự thêm tùy ý filters và group-by, họ có thể thực hiện các phép so sánh để suy giá trị. **Static approved aggregate views** hoặc semantic/report layer có policy thường dễ kiểm soát hơn truy vấn SQL tùy ý trên raw data.

### 17.4. Không suy luật pháp từ group size

Không có một số lượng bản ghi “k an toàn và hợp pháp” chung cho mọi quốc gia và data type. Cần **ngữ cảnh, tiêu chuẩn áp dụng, attacker model và data owner review**.

## 18. View schema evolution: Tránh SELECT * và quyền mở rộng ngoài ý muốn

Một view SELECT * phản ánh phụ thuộc vào schema tại thời điểm định nghĩa hoặc có behavior theo DBMS. Khi bảng thêm cột nhạy cảm, kết quả có thể **khác tùy engine và cách view được cập nhật**. Vì vậy, dùng **explicit column projection** để tạo contract ổn định.

### 18.1. Ví dụ schema thay đổi

~~~text
V1: orders(status, updated_at, zone)
V2: orders(status, updated_at, zone, recipient_phone)
V3: orders(status, updated_at, zone, health_delivery_note)
~~~

Nếu một migration tái tạo view theo SELECT * hoặc ORM tự phát SELECT * trên bảng, các cột mới có thể xuất hiện ở output cho BI/partner. Đánh giá **source diff, generated SQL, view definition, effective grants và API serializers**.

### 18.2. Contract versioning

Một thiết kế dễ quản trị:

~~~text
data_contract.partner_delivery_status_v1
data_contract.partner_delivery_status_v2
data_contract.internal_order_case_v1
~~~

- V1 chỉ có fields/semantics được duyệt.
- V2 thêm/đổi fields khi có owner approval và tests.
- Recipient migrate theo plan, không ép đổi trong cùng một transaction mù.
- V1 được deprecate và REVOKE khi không cần.
- Không đồng thời grant V1 và một V2 rộng hơn mà quên review purpose.

### 18.3. Cẩn trọng với CREATE OR REPLACE VIEW

PostgreSQL có giới hạn khi thay danh sách cột/view shape qua CREATE OR REPLACE; một thay đổi không tương thích có thể cần migration khác. Không tự DROP CASCADE view cũ trên production khi đang có consumers/grants/dependencies; xem **dependency graph** và deploy plan.

### 18.4. View name và data contract

Tên view “safe” hoặc “anonymized” là một tuyên bố, không phải bằng chứng. Review chính **SQL definition, data categories, recipient, row policy, transformations và test results**.

## 19. Materialized views: Bản sao phải có lifecycle riêng

**Materialized view** lưu kết quả đã tính, không chỉ đại diện cho truy vấn logic. Nó là một **data asset/replica** có storage, owner, quyền, refresh policy, backup và retention.

### 19.1. Vì sao rủi ro khác logical view?

| Vấn đề | Logical view | Materialized view |
| --- | --- | --- |
| Storage bản riêng | Thường không | Có |
| Data freshness | Theo nguồn/query thời điểm chạy | Theo mốc refresh |
| Xóa source row | Có thể không trả row sau update | Có thể còn cho đến refresh/cleanup |
| RLS/permissions | Phụ thuộc owner/invoker và engine | Access đến materialized object có quyền riêng |
| Backup/copy | Backups của nguồn DB | Bản materialized cũng có thể được snapshot |
| External export | Qua query | Qua query và bản persisted |
| Source classification change | Cần review logic/quyền | Cần review stored contents, label, lifecycle |
| Key/region | Theo source storage | Theo target storage/key/location riêng |

### 19.2. Minh họa PostgreSQL

~~~sql
-- Chỉ dùng sandbox; không tạo từ PII thật để demo.
CREATE MATERIALIZED VIEW data_contract.demo_status_counts_mv
AS
SELECT
    status,
    COUNT(*) AS order_count
FROM app_private.delivery_orders
WHERE tenant_ref = 'TENANT-DEMO-1'
GROUP BY status
WITH DATA;
~~~

### 19.3. Refresh không tự giải quyết mọi thứ

Khi nguồn đã xóa/sửa data, một materialized view cần **refresh/rebuild theo DBMS** để bỏ nội dung cũ. Nhưng còn có **exports, snapshots, caches, CDC, provider copies**. Không đánh dấu deleted cho mọi target chỉ vì refresh thành công.

### 19.4. Quyền trên materialized view

Hãy review **SELECT trên materialized object**, permissions của refresh job/owner, underlying source grants, KMS/IAM, BI direct access và backup lifecycle. Nếu dùng refresh bằng quyền cao, một lỗi SQL có thể materialize thêm cột/row nhạy cảm.

### 19.5. Khi nào nên dùng materialized?

Để tăng performance cho số liệu aggregate đã được duyệt; nhưng phải coi nó là **bản sao có owner, purpose, classification, retention và deletion plan**, không phải biện pháp privacy mặc định.

## 20. Performance: View có thể chậm hoặc khiến query plan khó đoán

View giúp quản trị dữ liệu, nhưng ảnh hưởng hiệu năng tùy truy vấn/engine:

- Projection ít cột có thể giảm bytes được đọc/truyền.
- WHERE có thể đẩy xuống table scan theo optimizer.
- JOIN/aggregation phức tạp có thể tốn CPU/I/O.
- **Security barrier** có thể hạn chế predicate pushdown trong một số trường hợp.
- RLS policies và UDFs có thể làm planning khó hơn.
- Materialized view tăng đọc nhưng phát sinh refresh/copy costs.
- Indexes trên underlying table cần phù hợp với predicates.
- Query plan có thể thay đổi sau migration/index/statistics refresh.

### 20.1. Đo bằng workload đúng

Không đo performance chỉ với 10 rows và admin account. Cần:

1. Dataset synthetic đủ mô phỏng phân phối và cardinality.
2. Role/view thực sự được dùng ở runtime.
3. Truy vấn positive/negative đúng tenant/case.
4. Latency P50/P95, bytes, CPU, I/O, plan stability.
5. Mức thay đổi khi dùng security barrier hoặc RLS.
6. Peak queries và concurrent tenant mixes.
7. Không log raw SQL bind/phone để debug hiệu năng.

### 20.2. Không bỏ filter bảo vệ chỉ vì query chậm

Nếu performance giảm khi thêm tenant WHERE, cần cải thiện index/schema/data design hoặc caching được duyệt, **không đổi service role sang SELECT full table**. Tối ưu hóa phải giữ authorization invariants.

### 20.3. Caching theo tenant và quyền

Một query cache chứa kết quả view tenant A không được tái dùng cho tenant B chỉ vì SQL text giống nhau. Cache key/partition phải thể hiện **effective authorization scope và policy version**, và invalidate khi revoke/deletion/reclassification theo risk.

## 21. Spring Boot: Tách repository đọc view khỏi ghi bảng

Một ứng dụng Java/Spring Boot có thể dùng **write service** có quyền riêng và **reporting/query service** chỉ được SELECT trên view đã duyệt. Đây là một cách bổ trợ least privilege, không thay security ở API.

### 21.1. Thiết kế các lớp

~~~mermaid
flowchart TD
    A[HTTP Controller] --> B[Authenticated principal + policy check]
    B --> C[Status Query Service]
    C --> D[View-only DB connection]
    D --> E[(data_contract approved view)]
    E --> F[(private base tables)]
    G[Write/Command Service] --> H[Separate writer DB identity]
    H --> F
    I[View/version access registry] --> C
    J[Audit/verification] --> B
    J --> D
~~~

### 21.2. DTO chỉ có fields cần

~~~java
import java.time.OffsetDateTime;

public record PartnerOrderStatus(
    String orderRef,
    String status,
    OffsetDateTime updatedAt
) {}
~~~

Đừng cho DTO báo cáo kế thừa một **OrderEntity** có phone, address, note rồi rely trên Jackson ignore annotations để giấu. Nếu ORM đã SELECT toàn bảng và chỉ DTO omit field, database/app vẫn đọc raw fields không cần.

### 21.3. JdbcTemplate query có tham số

~~~java
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;

public final class PartnerStatusRepository {
    private final JdbcTemplate jdbcTemplate;

    public PartnerStatusRepository(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    public List<PartnerOrderStatus> listApprovedStatuses(
            int maxRows) {
        if (maxRows < 1 || maxRows > 100) {
            throw new IllegalArgumentException(
                "maxRows outside approved range");
        }
        return jdbcTemplate.query(
            """
            SELECT order_ref, status, updated_at
            FROM data_contract.partner_tenant_demo_1_v1
            ORDER BY updated_at DESC
            LIMIT ?
            """,
            ps -> ps.setInt(1, maxRows),
            (rs, rowNum) -> map(rs)
        );
    }

    private static PartnerOrderStatus map(ResultSet rs)
            throws SQLException {
        OffsetDateTime updated =
            rs.getObject("updated_at", OffsetDateTime.class);
        return new PartnerOrderStatus(
            rs.getString("order_ref"),
            rs.getString("status"),
            updated
        );
    }
}
~~~

Đây là ví dụ **Java/Spring JDBC minh họa**, không là endpoint production. View được cố định cho tenant DEMO-1; user/request không được tự quyết định đối tượng tenant/view. Với production multi-tenant, cần thiết kế **trusted mapping, server-side auth, DB role/RLS hoặc view provisioning** theo architecture được duyệt.

### 21.4. Kiểm tra API authorization trước DB

DB role hạn SELECT không tự chứng minh một người dùng web được quyền xem dữ liệu trong tenant mà service được quyền đọc. Controller/service cần xác minh **actor, resource ownership, purpose, rate/bulk limit và record scope** trước khi gọi repository.

### 21.5. Connection pool và role context

Nếu pool dùng một service DB account cho nhiều users, database thấy **cùng principal**, trừ khi có cơ chế auth context tin cậy được thiết kế riêng. Không lấy request.tenantId rồi SET session variable tùy ý và coi như đã có RLS an toàn. Test pool reuse sau exception, timeout, rollback và async calls.

## 22. ORM, lazy loading và các đường đọc bảng vô tình

Một ứng dụng có thể tạo view tốt nhưng vẫn dùng ORM entity mapping vào base table ở các code paths khác.

### 22.1. Những tình huống thường gặp

- JPA repository gọi findAll() trên OrderEntity, tải phone/address không cần.
- Lazy loading kéo thêm CustomerEntity khi serialize response.
- EntityGraph hoặc JOIN FETCH làm rộng dữ liệu.
- Pageable query count chạy trên base table quyền rộng.
- Native query trong admin dashboard dùng SELECT *.
- Reporting integration dùng DBA connection thay vì view-only role.
- Một stored procedure trả raw rowset.
- Hibernate SQL logging ghi bind values vào telemetry.
- Flyway/Liquibase migration role bị dùng trong runtime.
- Test chỉ mock repository nên không phát hiện direct table access.

### 22.2. Kiểm tra thực tế

Chạy integration test với **view-only database identity**, bật **safe SQL statement observations không chứa bind values**, và xác minh những code path dự kiến chỉ truy cập contract schema. Những truy vấn direct base phải bị denied ở DB cho role này.

### 22.3. ORM map trên view

Có thể map entity read-only tới một view tùy công cụ, nhưng cần cẩn trọng **primary key, update semantics, caching, dirty checking, schema migrations** và query generation. Với báo cáo nhỏ, DTO + JdbcTemplate/typed SQL có thể minh bạch hơn.

### 22.4. Không tự tạo quyền fallback

Không viết logic “Nếu view SELECT bị denied, thử SELECT bảng gốc bằng admin connection”. Đây là **authorization downgrade**; nên fail closed với error category an toàn và chủ động xử lý migration/permission.

## 23. View và dữ liệu analytics, warehouse, exports

Views thường được dùng để chia sẻ dữ liệu giữa app, BI, warehouse hoặc partner. Cần kiểm tra các đường **vượt khỏi DB**:

| Consumer/path | View giúp gì? | Bẫy |
| --- | --- | --- |
| BI SQL client | Chỉ expose contract fields | Export, direct table roles, nested views |
| Dashboard | Aggregates và filter có thể quản trị | Public link hoặc drill-down raw |
| Scheduled CSV | Query từ view | File copy, email, object storage retention |
| Cloud data share | Expose curated view/dataset | Vendor-specific owner/security semantics |
| CDC connector | Có thể dùng projection riêng tùy hệ | Native CDC thường đọc base log/raw tables |
| Search index | Chỉ index fields cần thiết nếu pipeline dùng view | Stored fields, OCR, embeddings và old versions |
| External API | Serializer đọc limited view | App user-level authorization vẫn cần |
| Test DB | View trên synthetic fixtures | Production snapshots ngoài contract |
| Data lake | Curated result | Underlying raw lake/source vẫn còn |
| AI feature store | Minimal features | Model/feature lineage và leakage |
| Notebook/ETL | Analyst query approved view | Connector dùng broad credential |

### 23.1. SQL view không áp vào CDC một cách thần kỳ

Native CDC thường dựa vào transaction logs/source tables; một view ở DB **không tự lọc payload CDC**. Cần cấu hình connector, producer field projection, recipient contracts và DLQ/retention riêng.

### 23.2. Export là một bản sao vật lý

CSV/Parquet/XLSX lấy từ view cần **owner, classification theo nội dung, recipient, location, retention, encryption và disposal**. Nếu một role được SELECT trên view, còn cần quản trị khả năng **download/export và share onward**.

### 23.3. Dashboard có thể lộ qua cross-filter

Một dashboard aggregate có filter tùy ý có thể bị dùng để suy từng hàng. Review **drill-down, calculated fields, cached extracts, export actions, embedded dashboards và row policies**.

### 23.4. AI/RAG không nhận dữ liệu vượt purpose

Dùng view curated cho features không đồng nghĩa model output, prompts, logs hay vector indexes an toàn. Chỉ export các fields phục vụ purpose; giảm free text/identifiers; kiểm tra provider, region và retention.

## 24. Audit và truy vết quyền đọc views

Một audit phù hợp trả lời:

- Actor/workload DB nào truy vấn view?
- Đường kết nối ở service/role nào?
- View/schema/version và mục đích đã phê duyệt?
- Kết quả ALLOW/DENY ở API/DB?
- Có row/field scope nào bị giới hạn?
- Có bulk export, unusual query rate hay grant changes?
- Người nào tạo/sửa view definition/owner/grants?
- Khi policy đổi, role nào còn stale permissions?
- Có provider/ETL copy dữ liệu ra ngoài không?

### 24.1. Không log raw query parameters

SQL statement với bind values có thể chứa phone, orderRef, customerRef; database logs/APM có thể thu raw params. Dùng **sanitized operation ID, viewRef, query class, result count bands, traceId và auditEventRef**. Bảo vệ audit metadata có thể liên kết người.

### 24.2. Audit database khác audit user

Khi mọi web user truy vấn qua một service DB account, audit database chỉ thấy service identity. Muốn điều tra ai xem order nào cần **application audit có authenticated actor, authorized resource scope và request outcome**, không tin client-supplied IDs.

### 24.3. Sampling traces không phải audit completeness

Application trace có thể sampled và thiếu event. Với truy cập dữ liệu nhạy cảm, thiết kế **audit event pipeline** theo chính sách, lưu metadata tối thiểu và integrity phù hợp; không dựa một span “db.query” để chứng minh mọi truy cập.

### 24.4. Rights to see audit logs

Audit có thể chứa tenant/asset identifiers, query patterns và operational secrets. Cần RBAC, retention, deletion/hold riêng, tránh biến audit dataset thành một bản sao gián tiếp của database.

## 25. Retention, deletion và correction khi dùng views

Logical view không tự tạo một physical table mới, nhưng:

- Base table vẫn chứa raw rows.
- Materialized view có thể giữ rows cũ.
- Exports và BI cached extracts tạo bản sao.
- Read replica/snapshot/backup giữ dữ liệu lịch sử.
- Search/vector indexes có thể chứa fields nguồn.
- CDC event retry/DLQ có bản riêng.
- Logs/audit có metadata hoặc raw values nếu cấu hình sai.

### 25.1. Xóa ở nguồn và view visibility

Khi row được xóa/cập nhật ở source, logical view thông thường phản ánh query tới dữ liệu theo transaction snapshot/consistency của DBMS. Nhưng không suy rằng tất cả caches, replicas hoặc đang mở transaction ngay lập tức không còn nhìn thấy row. Cần xem **isolation, replication lag, active sessions và downstream copies**.

### 25.2. Retention không đồng nghĩa quyền đọc

Một chứng từ cần giữ do preservation hold có thể **không còn được phép serve cho courier/BI**. View dùng cho active work phải loại hoặc hạn record theo purpose, trong khi evidence vault giữ bản đúng scope. Đừng dùng view WHERE deleted_at IS NULL như một lời giải duy nhất cho toàn bộ retention policy.

### 25.3. Soft delete, tombstone và restore

Nếu application đánh dấu xóa mềm, các views cần xem lifecycle state hiệu lực. Nhưng materialized views hoặc CDC replay có thể đưa row trở lại. **Restore phải reapply current deletion/correction/revocation ledger và kiểm chứng effective access trước serving**.

### 25.4. Đổi classification sau khi đã tạo view

Một field trước đây Internal được nâng lên Restricted; các views đang expose nó phải được review ngay cả khi SQL definition không đổi. Có thể cần **revoke grant, thay projection, đổi access role, rotate service credentials hoặc invalidate exports** theo scope.

### 25.5. Data accuracy

Nếu customerRef bị gán nhầm, view status của hai tenants có thể trả nhầm record và tạo tác động ngoài privacy. Correction cần cập nhật **source và các derived copies**; không chỉ sửa label.

## 26. Khi nào không nên chỉ dùng view?

| Vấn đề | Vì sao view alone không đủ | Kiểm soát bổ sung |
| --- | --- | --- |
| Multi-tenant user identity | View không tự biết web user | App auth + RLS/trusted identity binding |
| Direct table privileges | Reader bỏ qua view | Revoke/grant graph và separate identities |
| Row-level dynamic assignments | Assignment thay đổi thường xuyên | Policy decision/row filters có authority |
| Sensitive function errors | Error/timing rò dữ liệu | Function/security barrier review |
| Rich free text | Nội dung không theo schema label | Field minimization, DLP/review |
| Raw CDC connector | Connector đọc transaction log/table | Producer/CDC projection và queue policy |
| Bulk exports | Result được copy ra ngoài | Export controls, DLP, retention |
| Materialized/cached data | Dữ liệu tồn tại sau source changes | Refresh, expire, delete/restore gates |
| DB admin/superuser | Bypass nhiều controls | Privileged access management/audit |
| Multi-source inference | JOIN/aggregate tái nhận diện | Query and recipient privacy review |
| External partner | Data usage ngoài DB control | Contract, location, onward copy governance |
| Breached application credential | Attacker dùng scope của service | Least-privilege scope, rotation/monitoring |
| SQL injection | Query bị thay đổi | Parameterized SQL, safe query patterns |
| View schema drift | New fields được expose khi regenerate | Versioned contracts, CI regression |
| Object/document sharing | SQL view không che PDF text/OCR | Document redaction/ACL |
| AI prompts/model outputs | Có thể tạo thêm copies | Provider/export policy và model governance |

### 26.1. Defense in depth, không chồng controls vô lý

Không nhất thiết mọi database cần 10 lớp policy. Chọn cơ chế theo **threat model**, phân rõ lớp chịu trách nhiệm: data classification, source owner, DB role/RLS, view contract, application auth, export control và lifecycle. Kiểm tra một control thất bại có làm lộ raw không.

### 26.2. Nếu business cần edit/update

Logical view có thể updateable trong một số DBMS/điều kiện, nhưng mục tiêu báo cáo tối thiểu thường nên **SELECT-only**. Với write workflows, dùng **command service riêng** có transaction, input validation và permission. Đừng cấp UPDATE/DELETE trên view chỉ vì nó tồn tại.

### 26.3. Không hứa phòng chống insider toàn diện

Một superuser/backup admin có thể có khả năng đọc source raw ngoài view. Cần **privileged access controls, key separation, audit, time-bound break-glass và organizational controls**; view chủ yếu giảm quyền của readers thông thường.

## 27. Data contract và policy-as-code cho views

Một data contract đi trước SQL migration:

~~~yaml
dataContractRef: partner_delivery_status_v1
sourceAssetRef: delivery_orders
sourceOwnerRef: ORDER_DATA_OWNER
approvedPurposeRef: delivery_status_reporting
recipientRoleRef: partner_status_reader
fieldCategoryRefs:
  - operational.status
  - business.opaque_order_reference
sensitivityRef: Confidential
allowedFields:
  - order_ref
  - status
  - updated_at
forbiddenFields:
  - customer_ref
  - recipient_phone
  - delivery_address
  - delivery_note
tenantScopeMode: fixed_partner_scope_demo
allowedActions: [SELECT]
baseTableDirectSelect: forbidden
viewSecurity:
  ownerRoleRef: reporting_view_owner
  securityBarrier: review_required
  rowPolicyRef: APPROVED_PARTNER_TENANT_SCOPE
  noUntrustedSessionTenant: true
  sqlFunctionReviewRequired: true
resultRestrictions:
  maxRowsPerRequest: 100
  bulkExport: separately_approved
version: 1
lifecycle:
  reviewOnClassificationChange: true
  reviewOnSchemaChange: true
  reviewOnRecipientChange: true
  reviewOnSourceDeletion: true
auditPolicyRef: safe_query_access_audit
~~~

Đây là **mẫu YAML mô tả logic**, không phải DBMS thực thi tự động. Không lấy YAML làm evidence quyền đã được áp nếu GRANT/RLS/queries vẫn có thể bypass.

### 27.1. Chủ sở hữu contract

- **Data owner:** duyệt fields/categories/purpose.
- **DB owner/platform:** thiết kế role, schema, view/owner, RLS và migration.
- **Consumer owner:** mô tả nhiệm vụ, query shape, volume và retention.
- **Security/privacy:** kiểm tra label, inference, cross-tenant và external sharing.
- **Operations/SRE:** monitor, performance, backup/restore và incident.
- **Verifier:** kiểm tra actual effective permissions với principal đúng.

### 27.2. Đừng tự động downgrade vì view trả ít cột

Một output ít cột vẫn có thể định danh qua orderRef hoặc kết hợp với other datasets. Classification của view output cần **actual content and purpose assessment**, không dựa vào số columns.

### 27.3. Bản release có semantics

Contract V2 thêm một field không tự được grant cho mọi recipient của V1. Cần **owner approval, migrations, grants và negative tests** trước khi publish; rollback cũng không được mở quyền cũ sai.

## 28. Kế hoạch chuyển từ SELECT table sang SELECT view

Một hệ thống đang chạy không nên REVOKE ngay mọi quyền bảng mà chưa kiểm tra impact; nhưng cũng không nên giữ quyền bảng vĩnh viễn sau khi đã tạo view. Thực hiện theo các giai đoạn có review và acceptance criteria.

### 28.1. Bước 1 — Inventory đường đọc

- Kết nối DB bằng service/user/role nào?
- Các queries thực tế truy cập bảng nào, cột nào?
- BI/notebook, dashboards, ETL, CDC, backup, migration và cron jobs dùng quyền gì?
- Có prepared queries, stored functions, ORM entity navigation, lazy loading không?
- Có dữ liệu sensitive trong query logs, errors, traces?
- Role nào có direct/inherited SELECT, CREATE, EXECUTE, BYPASSRLS, ownership?
- Mỗi consumer có data owner, purpose và retention rõ không?

Không tạo bản copy raw query/result vào báo cáo audit chỉ để lập inventory; dùng **sanitized SQL fingerprints, object references và privilege graph**.

### 28.2. Bước 2 — Thiết kế contract và view

- Tạo view field/row projection tường minh.
- Phân biệt **reporting, status API, partner, support case, analytics**.
- Dùng **source tenant/purpose decision đáng tin**.
- Đánh giá joins, UDFs, aggregate inference.
- Định nghĩa view owner, RLS/invoker semantics theo DBMS.
- Chọn version name và deprecation plan.
- Đặt mục tiêu response/latency và query budget.
- Không tự chọn Public cho output chưa được review.

### 28.3. Bước 3 — Tạo quyền view-only và chạy song song có kiểm soát

Trong sandbox/staging **không dùng raw production clone nếu không được phép**, tạo role/connection tương đương production và test:

- SELECT view theo recipient hợp lệ thành công.
- SELECT base table cùng identity phải thất bại.
- Không query được cột không có trong contract.
- Wrong-tenant/expired assignment bị chặn.
- Export/API không trả raw fields.
- View owner/role inheritance đã review.
- Performance không vượt giới hạn.
- Query results đúng nghiệp vụ khi không có dữ liệu nhạy cảm thừa.

### 28.4. Bước 4 — Migrate ứng dụng và revoke quyền cũ

- Đổi repository/BI queries sang view version được duyệt.
- Dùng connection role chỉ đọc view.
- Revoke base table grants ngoài mục đích; review inherited grants.
- Đóng hoặc rotate credentials rộng không còn dùng.
- Giới hạn direct access trong console/notebooks.
- Theo dõi errors có kế hoạch xử lý, không tự fallback admin SELECT.
- Chặn future broad grants qua IaC/DB migration CI.

### 28.5. Bước 5 — Effective verification và review

Sau deployment, kiểm tra **thực tế** bằng đúng runtime identities, bao gồm new sessions, pooled sessions và direct database clients. Ghi per-role evidence và unresolved paths. Nếu một recipient còn direct SELECT qua another role, kết luận không thể là FULLY VERIFIED.

### 28.6. Rollback phải an toàn

Nếu view có lỗi hiệu năng hoặc contract, rollback không được tự cấp full table SELECT cho mọi reader. Có thể chuyển về **view version trước vẫn được duyệt**, tắt endpoint tạm thời hoặc áp fallback hạn fields theo owner approval.

## 29. SQL probes: Cách kiểm tra view-only access trong PostgreSQL

### 29.1. Metadata của view và grant graph

Trong sandbox PostgreSQL, có thể kiểm tra:

~~~sql
-- Danh sách views trong contract schema.
SELECT
    table_schema,
    table_name,
    view_definition
FROM information_schema.views
WHERE table_schema = 'data_contract'
ORDER BY table_name;
~~~

Với view security-sensitive, metadata này cũng có thể lộ tên cột/bộ lọc; chỉ dùng dưới **auditor/admin role** được phép. Một query information_schema không luôn bao quát mọi security property và function dependency; dùng system catalogs/tools thích hợp với phiên bản.

### 29.2. Effective table privileges

~~~sql
SELECT
  has_schema_privilege(
    'partner_status_reader',
    'data_contract',
    'USAGE'
  ) AS contract_schema_usage,
  has_table_privilege(
    'partner_status_reader',
    'data_contract.partner_tenant_demo_1_v1',
    'SELECT'
  ) AS can_select_approved_view,
  has_table_privilege(
    'partner_status_reader',
    'app_private.delivery_orders',
    'SELECT'
  ) AS can_select_source_table;
~~~

Kỳ vọng theo mô hình view-only: **true, true, false**. Đây chỉ là một số probes; **role inheritance, object ownership, EXECUTE, RLS, external paths và privileged role** còn cần kiểm tra.

### 29.3. Kết quả không được trả cột nhạy cảm

~~~sql
SELECT
  column_name,
  data_type
FROM information_schema.columns
WHERE table_schema = 'data_contract'
  AND table_name = 'partner_tenant_demo_1_v1'
ORDER BY ordinal_position;
~~~

Expected fields: **order_ref, status, updated_at**. Không có recipient_phone/delivery_address/note; nhưng metadata chỉ xác minh schema, không chứng minh row filter đúng.

### 29.4. Negative test thực tế

~~~text
Run with actual partner reader login:
  SELECT order_ref, status, updated_at
  FROM data_contract.partner_tenant_demo_1_v1;
  EXPECT: only tenant DEMO-1 rows

  SELECT recipient_phone
  FROM app_private.delivery_orders;
  EXPECT: permission denied

  SELECT *
  FROM data_contract.partner_tenant_demo_1_v1;
  EXPECT: only approved projected fields

  SELECT *
  FROM data_contract.some_unreviewed_view;
  EXPECT: denied unless independently approved

  EXPORT/BULK QUERY:
  EXPECT: limits and recipient policy enforced elsewhere
~~~

### 29.5. Test row scope, không chỉ số hàng

Một test chỉ kiểm tra 100 records trả về không đủ. Cần **canary synthetic tenant A/B có trùng orderRef**, cùng record ở states khác nhau, và assert rằng **không record của B** xuất hiện ở response của role A.

### 29.6. Chú ý test account và connection pooling

Một lệnh **SET ROLE** trong test có thể mô phỏng quyền nhưng cần thận trọng với membership và session settings; tốt nhất thêm integration test bằng **đúng database login identity** và actual connection config. Kiểm thử pool sau transaction/exception, tránh session context leak.

## 30. Verification ledger và đo chất lượng

Nên lưu evidence theo view/recipient, không dùng một checkbox isSecure.

~~~json
{
  "reviewRef": "DB-VIEW-REVIEW-DEMO-021",
  "sourceAssetRef": "DELIVERY-ORDERS-DEMO",
  "viewRef": "PARTNER-STATUS-V1",
  "purposeRef": "delivery_status_reporting",
  "recipientRoleRef": "PARTNER-STATUS-READER",
  "classificationDecisionRef": "CLASSIFICATION-DEMO-V4",
  "checks": [
    {
      "checkCode": "VIEW_COLUMNS_ONLY",
      "result": "VERIFIED",
      "evidenceRef": "EVIDENCE-COLS-DEMO"
    },
    {
      "checkCode": "NO_DIRECT_TABLE_SELECT",
      "result": "VERIFIED",
      "evidenceRef": "EVIDENCE-BASE-DENY-DEMO"
    },
    {
      "checkCode": "TENANT_SCOPE_ISOLATION",
      "result": "VERIFIED",
      "evidenceRef": "EVIDENCE-TENANT-DEMO"
    },
    {
      "checkCode": "EXPORT_COPY_LIFECYCLE",
      "result": "PENDING_REVIEW",
      "evidenceRef": null
    }
  ],
  "overallState": "PARTIAL"
}
~~~

Đây là record minh họa, không phải chứng cứ production. **PARTIAL** là kết quả đúng nếu SQL paths đã được kiểm tra nhưng scheduled CSV export còn chưa đối soát.

### 30.1. Các trạng thái phải rõ nghĩa

| Trạng thái | Ý nghĩa |
| --- | --- |
| DESIGNED | Contract SQL/grants đã được đề xuất |
| APPROVED | Owner/policy đồng ý scope |
| DEPLOYED | View/grants được tạo |
| APPLIED | Config/ACL/DBMS báo thay đổi |
| EFFECTIVE_ACCESS_VERIFIED | Probes cho phép và từ chối đúng |
| PRIVACY_REVIEWED | Output/join/inference được xem xét |
| PARTIAL | Một vài target/path chưa kiểm chứng |
| UNKNOWN | Thiếu bằng chứng |
| CONFLICTED | Nhiều owner/policies chưa thống nhất |
| REVOKED | Quyền bị yêu cầu hoặc đã xử lý theo state cụ thể |
| DISPOSED_VERIFIED | Bản sao đã xử lý đúng scope theo evidence |

Không dùng **DEPLOYED** hoặc **GRANT SUCCESS** làm bằng chứng verified.

### 30.2. Metrics nên có

| Metric | Mục tiêu quan sát | Giới hạn |
| --- | --- | --- |
| % consumers view-only | Tiến độ thu hẹp quyền bảng | Không phản ánh đúng tenant nếu RLS sai |
| Direct base SELECT grants | Phát hiện reader quyền rộng | Ownership/bypass/external paths còn khác |
| Views with SELECT * | Schema drift/cột thêm | Không tự kết luận mọi view đều lộ |
| Unknown owner/purpose | Thiếu governance | Cần review theo rủi ro |
| View row-filter coverage | Có policy hàng theo recipient? | Presence WHERE không đủ |
| Sensitive column exposure | Có view chứa PII ngoài purpose? | Scanner có false negative |
| View schema change count | Khi nào nên re-review? | Đổi metadata không luôn tăng exposure |
| Query P95/CPU | Vấn đề hiệu năng sau migration | Không nên bỏ auth để tối ưu |
| Wrong-tenant denied probes | Regression của tenant scope | Synthetic tests không bao phủ mọi failure |
| Materialized refresh lag | Data freshness và stale deletion | Refresh xong không xóa exports |
| Export volume by role | Bulk data leak risk | Legitimate job có thể lớn |
| View permission drift | Grants/role memberships thay đổi | Cần action/owner review |
| Deletion propagation lag | Dữ liệu đã xử lý còn phục vụ? | Source deleted không chứng minh copy sạch |
| Unverified external consumers | Ai còn ngoài visibility? | Inventory không chắc đầy đủ |

### 30.3. Metrics không chứa dữ liệu nhạy cảm

Tránh gắn customer email/orderRef làm metrics labels; dùng **viewRef, role class, policy revision, data category, result code, count band**, và giữ audit quyền cao riêng.

## 31. Xử lý sự cố khi view trả hoặc cho phép đọc quá nhiều dữ liệu

Một sự cố có thể xảy ra khi BI được grant SELECT trên view chứa raw phone do view tái tạo sai, hoặc role có thể trực tiếp query bảng nguồn dù API vẫn hạn fields.

### 31.1. Quy trình response

1. **Phát hiện:** DLP, data audit, direct SQL probe, báo cáo người dùng hoặc query anomaly.
2. **Định vị scope:** viewRef/version, base tables, fields, tenant/records, recipients, time range.
3. **Containment:** revoke role/grant ngoài phạm vi, hạn export, tắt report endpoint nếu cần, không phá service unrelated.
4. **Giữ bằng chứng:** query fingerprints, grants, migrations, policy versions, access logs; không dump raw rows vào ticket.
5. **Đánh giá thực tế:** có quyền nhưng chưa query khác với đã export, downloaded copy hoặc onward sharing.
6. **Review code/DDL:** SELECT *, view owner, RLS, function, other views, ORM fallback.
7. **Review downstream copies:** BI extracts, CSV/XLSX, CDC, S3/object, emails, logs, snapshots.
8. **Xử lý key/credential:** nếu service account hoặc token bị lộ, rotate/revoke theo scope.
9. **Sửa gốc:** contracts, grants, RLS, CI checks, data minimization, role isolation.
10. **Test regression:** wrong tenant, direct table denied, exact fields, bulk export, restore.
11. **Đánh giá thông báo/nghĩa vụ:** theo chính sách, hợp đồng và pháp luật áp dụng; không tự bịa deadline.
12. **Đóng với evidence:** per-path access remediation và per-target copy disposal status; unknowns rõ.

### 31.2. Không đổ lỗi cho một missing WHERE duy nhất

Root cause có thể là **người dùng dùng migration role, group grants kế thừa, DB owner bypass RLS, view definition theo SELECT *, function có đặc quyền hoặc connector dùng raw source**. Điều tra privilege graph, không chỉ sửa WHERE rồi tuyên bố xong.

### 31.3. Khôi phục phải chặn stale grants

Một snapshot từ trước sự cố có thể chứa view/grants cũ. Restore sandbox rồi reapply **current classification, role grants, RLS, revocation/deletion decisions** trước khi mở BI/query traffic. Không cho phép old role fallback truy cập raw.

## 32. Case study: Chỉ dùng view cho đối tác và báo cáo giao vận

### 32.1. Hệ thống

Một nền tảng giao hàng có dữ liệu:

~~~text
delivery_orders(
  tenant_ref,
  order_ref,
  customer_ref,
  recipient_name,
  recipient_phone,
  delivery_address,
  delivery_note,
  status,
  delivery_zone,
  updated_at
)

delivery_assignments(
  tenant_ref,
  order_ref,
  courier_ref,
  assigned_at,
  ended_at
)

delivery_evidence(
  tenant_ref,
  order_ref,
  document_ref,
  pdf_object_ref,
  classification,
  hold_state
)

recipients:
  customer_api
  courier_mobile
  support_case_service
  partner_reporting
  bi_analytics
  backup_restore
~~~

### 32.2. Hiện trạng có vấn đề

1. Reporting role được cấp SELECT trên **delivery_orders** toàn bảng.
2. Dashboard chọn trạng thái nhưng database connector vẫn tải nhiều cột.
3. Partner dùng shared read-only DB login cho nhiều hợp đồng.
4. Tenant filter viết ở client-side BI report, không enforce DB.
5. Free-text delivery_note chứa số điện thoại phụ hoặc ghi chú nhạy cảm.
6. Một view cũ dùng SELECT * và được cấp cho external group.
7. RLS chưa có/owner bypass theo role được dùng.
8. Materialized reporting view chứa snapshot trước correction/deletion.
9. CSV exports tồn tại ở SaaS folder mà owner không biết.
10. CI dùng production DB clone cho test migration.
11. Một backup/DR restore có thể đưa broad grants trở lại.
12. BI export phục vụ partner chỉ cần status và time band, không cần raw contacts.

### 32.3. Data contract theo recipient

| Consumer | Dữ liệu cần | Boundary đúng |
| --- | --- | --- |
| Customer status | Trạng thái của đơn thuộc user | Auth API + trusted record ownership |
| Courier app | Assignment hiện hành, vài thông tin giao hàng | Case/assignment permission, timebound |
| Support case | Một case, chứng cứ được duyệt | Role/case-bound API, raw log protection |
| Partner status | Opaque shipmentRef/status/time | View với recipient/tenant scope, GRANT hẹp |
| BI analytics | Zone/time buckets và count | Aggregate view có inference review |
| DR operator | Backup trong recovery scope | Privileged isolated restore với audit |
| QA | Synthetic orders | Không dùng raw production |

### 32.4. Thiết kế view và quyền

~~~text
app_private.delivery_orders
  |
  +--> data_contract.partner_status_v1
  |      fields: opaque_order_ref, status, updated_at
  |      rows: trusted partner/tenant boundary
  |      grants: partner_status_reader
  |
  +--> data_contract.bi_zone_counts_v1
  |      fields: zone, count, time_bucket
  |      privacy review: small groups / joins
  |      grants: bi_analyst_view_reader
  |
  +--> app support/courier authorized services
         case/assignment scoped; raw only if purpose allows

Separate identities:
  migration_admin != application_writer != partner_reader
  backup_operator != BI_reader
~~~

### 32.5. Kế hoạch thực hiện

1. **Inventory** tables, data categories, current grants, ownership và source copies.
2. Xác định fields business thực sự cần cho partner/BI; giữ customer contact ở private schema.
3. Xác thực tenant/recipient/assignment logic từ nguồn đáng tin.
4. Thiết kế **partner_status_v1** có explicit fields, row-scope policy và no direct table access.
5. Thiết kế **bi_zone_counts_v1** với aggregation và review group inference.
6. Tạo dedicated view owner ít quyền theo DBMS và role đọc view riêng.
7. Review **RLS owner/invoker/security-barrier semantics**; không lấy session variable untrusted làm tenant authorization.
8. Tạo/kiểm thử DDL và grants trong synthetic multi-tenant sandbox.
9. Đổi Spring/JDBC/BI queries chỉ đọc view; hạn logged SQL parameters.
10. Revoke old direct SELECT và broad role memberships.
11. Kiểm tra privileged paths như functions, materialized/legacy views và backup.
12. Thực hiện negative tests bằng đúng runtime logins và SQL clients.
13. Giới hạn/bảo vệ CSV exports, scheduled jobs và SaaS copies.
14. Review materialized refresh/caches và correction/deletion ledger.
15. Diễn tập restore view/grants từ snapshot cũ trước production serving.
16. Ghi evidence riêng cho SQL view, app API, BI export, external recipients và restore.
17. Tạo CI policy lint cho new tables/columns/view grants và schema drift.
18. Theo dõi permission/label drift và định kỳ re-review theo purpose.

### 32.6. Evidence mẫu

~~~json
{
  "reviewRef": "DB-VIEW-ROLL-OUT-DEMO-023",
  "sourceAssetRef": "DELIVERY-ORDERS",
  "policyVersion": "VIEW-ACCESS-POLICY-V5",
  "targets": [
    {
      "targetRef": "PARTNER-STATUS-V1",
      "viewFieldsState": "VERIFIED",
      "baseTableAccessState": "DENIED_VERIFIED",
      "tenantIsolationState": "VERIFIED",
      "evidenceRef": "EV-PARTNER-DEMO"
    },
    {
      "targetRef": "BI-ZONE-COUNTS-V1",
      "viewFieldsState": "VERIFIED",
      "inferenceReviewState": "PENDING",
      "evidenceRef": "EV-BI-DEMO"
    },
    {
      "targetRef": "LEGACY-CSV-EXPORTS",
      "dispositionState": "EXTERNAL_COPIES_UNKNOWN",
      "evidenceRef": null
    },
    {
      "targetRef": "BACKUP-RESTORE-GATE",
      "policyReconciliationState": "PENDING_DR_TEST",
      "evidenceRef": null
    }
  ],
  "overallState": "PARTIAL"
}
~~~

Đây là kết quả minh họa. Không gộp trạng thái toàn chương trình thành VERIFIED khi BI inference hoặc các bản sao còn pending.

### 32.7. Câu hỏi tự kiểm tra

1. Cấp SELECT trên view có tự revoke SELECT trên bảng không?
2. Vì sao dùng SELECT * trong một data contract có rủi ro?
3. View default và security_invoker trong PostgreSQL khác nhau ra sao?
4. RLS có bảo vệ column phone nếu role vẫn SELECT full table không?
5. Vì sao current_setting('app.tenant_ref') có thể là tenant boundary sai?
6. View JOIN hai bảng mà thiếu tenant key có thể gây lỗi gì?
7. Materialized view khác logical view về retention/deletion ra sao?
8. Vì sao export CSV từ một view cần governance riêng?
9. Security barrier có chặn mọi timing leak hay không?
10. Khi DB role NOLOGIN có quyền, app connection nhận quyền qua đâu?
11. Một group role kế thừa quyền bảng khiến REVOKE ở role con không đủ vì sao?
12. Khi dùng một DB account cho nhiều web users, audit cần làm gì?
13. Backup restore có thể hồi sinh grants cũ như thế nào?
14. Tại sao view hạ detail không tự làm output anonymous?
15. Những negative tests nào chứng minh view-only?
16. Nếu view gây chậm, có nên cấp admin table SELECT để “fix” không?

## 33. Bộ kiểm thử end-to-end: View thay vì table

| Test | Kết quả mong muốn |
| --- | --- |
| Reporting role đọc đúng approved view | SELECT thành công |
| Reporting role đọc base table | Permission denied |
| Reporting role đọc sensitive column | Permission denied hoặc cột không có |
| Reader kế thừa group có quyền rộng | Detect effective access drift |
| PUBLIC có direct table grants | Flag and remediate |
| Role được phép CREATE trong private schema | Review/deny theo policy |
| Owner có BYPASSRLS hay superuser | Fail least-privilege review |
| View default dưới owner có RLS khác | Effective rows test theo owner semantics |
| security_invoker=true với thiếu table grants | Test bắt lỗi thiếu quyền theo thiết kế |
| View có security_barrier nhưng UDF leak | Side-channel/function review |
| User tạo SQL function trả raw source | EXECUTE/owner review |
| View SELECT * có thêm field mới | CI schema regression |
| Recreated view mất row predicate | Negative tenant test fail |
| Tenant A và B có cùng order_ref | Không cross-tenant join |
| Client tự truyền tenant_ref=B | Không bypass trusted authorization |
| SET untrusted app.tenant_ref | Không coi đó là DB identity |
| View trả recipient_phone ở status contract | Reject fields |
| Masked last-four và timestamp độc nhất | Privacy/reidentification review |
| Aggregate nhóm một record | Not automatically Public |
| Join hai approved views | Inference review trên combination |
| SQL injection trong filter string | Parameterized SQL + limited DB role |
| ORM findAll() truy cập base table | Runtime denied |
| EntityGraph kéo CustomerEntity | Test detect unexpected raw read |
| JPA lazy load serialize address | API contract test fail |
| SQL bind logging in APM | Raw values không export |
| App query theo view-only connection | Correct role tested |
| App dùng migration credential nhầm | CI/runtime identity test fail |
| Connection pool reuse tenant A→B | Không lẫn scope |
| Report query không có LIMIT | Query budget/consumer scope review |
| View với joins nhiều rows bị duplication | Result correctness check |
| Materialized view stale after deletion | Refresh/cleanup verification |
| CDC producer dùng raw table | Separate minimization/contract review |
| BI CSV export ra shared folder | Copy lineage/permission/retention |
| Search index từ view có thêm OCR fields | Derived classification review |
| Read replica role rộng | Privilege check riêng từng replica |
| View owner bị đổi bởi migration | Owner/grant policy regression |
| Column classification nâng Restricted | Re-review every exposed view |
| Hold trên một chứng từ | Không xóa mù source |
| Deletion decision từ nguồn | Serving view và downstream reconcile |
| Backup restore policy version cũ | Reapply current grants/RLS/deletion |
| Security audit chỉ có sampled traces | Không coi audit đầy đủ |
| Slow view query | Optimize không mở table privilege |
| View output có unknown category | Restrict/review, không default Public |
| User có clearance nhưng sai purpose | Deny at app/contract |
| Partner muốn thêm một cột | New version/approval/verification |
| View version deprecated | Revoke role, check remaining consumers |
| Direct SQL console từ contractor | No unapproved base access |
| Error message chứa raw note | Sanitize error |
| Database function trust/search_path issue | Privilege/code review |
| Schema rename và dropped dependencies | Safe migrations, no broad fallback |
| BI dashboard drill-down raw rows | Restrict export/inference |
| Developer lấy production clone cho test | Synthetic/exception governance |
| Unknown external snapshot | PARTIAL/UNKNOWN, not VERIFIED |

### 33.1. Given–When–Then

~~~text
Given:
  - user partner only needs delivery status
  - role is partner_status_reader
  - base table contains phone/address
When:
  - user queries partner_status_v1
Then:
  - only approved status fields are returned
  - direct SELECT on private table is denied
  - other tenant rows are not visible

Given:
  - app uses pooled DB sessions for tenants A and B
  - client sends tenant_ref manually
When:
  - caller B requests a record belonging to A
Then:
  - server-side authorization denies access
  - DB row scope remains correct
  - log/audit does not leak raw record

Given:
  - table receives new Restricted field after migration
  - view contract version is unchanged
When:
  - schema change CI runs
Then:
  - view field list is compared with approval
  - no new raw field is exposed automatically
  - downstream export/API DTO regression tests pass

Given:
  - source row was deleted or corrected
  - a materialized view and BI CSV already exist
When:
  - lifecycle reconciliation runs
Then:
  - logical serving path reflects approved state
  - materialized/export copies are processed separately
  - overall VERIFIED only after per-target evidence
~~~

## 34. Sai lầm thường gặp

**Sai lầm 1 — “Tạo view là đã chặn table.”** Nếu reader còn SELECT trực tiếp hoặc inherited grant, view bị bypass.

**Sai lầm 2 — “VIEW luôn an toàn hơn bảng dù SQL trả SELECT *.”** View không tự giảm dữ liệu nếu project toàn bộ fields.

**Sai lầm 3 — “WHERE tenant_ref là đủ.”** Tenant lấy từ client hoặc session variable sửa tùy ý không là authority.

**Sai lầm 4 — “RLS luôn chạy theo user của API.”** Với shared DB account hoặc view owner semantics, role được DB nhìn thấy có thể khác user web.

**Sai lầm 5 — “security_invoker=true là bật lên sẽ an toàn.”** Cần underlying privileges, RLS và tests; có thể phá view-only isolation.

**Sai lầm 6 — “security_barrier chặn mọi leakage.”** Nó xử lý một nhóm optimizer behavior, không thay other controls.

**Sai lầm 7 — “Mask phone là anonymous.”** ID/timestamp/zone còn khả năng liên kết.

**Sai lầm 8 — “Aggregate không còn dữ liệu cá nhân.”** Small-group và differencing có thể suy thông tin.

**Sai lầm 9 — “Materialized view không có dữ liệu riêng.”** Nó là physical copy và có lifecycle.

**Sai lầm 10 — “ORM dùng DTO nên không đọc PII.”** ORM có thể load entity trước khi map DTO.

**Sai lầm 11 — “Cấp view cho BI là ngăn export.”** Người đọc vẫn có thể download/query result, cần export governance.

**Sai lầm 12 — “DB audit chỉ thấy service account đã đủ.”** Muốn biết web actor, application audit phải có identity đáng tin.

**Sai lầm 13 — “Đã xóa source thì dashboard sạch.”** Caches, materialized views, CSV và backups cần xử lý riêng.

**Sai lầm 14 — “DROP/REPLACE view mù sẽ sửa nhanh.”** Dependencies/grants/production consumers có thể bị phá.

**Sai lầm 15 — “Schema app_private là bí mật.”** Tên schema không có enforcement nếu quyền rộng.

**Sai lầm 16 — “Revoke role con xong là hết quyền.”** Membership/PUBLIC/owner/definer path có thể còn.

**Sai lầm 17 — “Fix permission denied bằng admin account.”** Đây là bước hạ chuẩn least privilege.

**Sai lầm 18 — “Phân loại view theo tên safe là đủ.”** Phải đánh giá output, purpose và khả năng join.

**Sai lầm 19 — “Một view dùng chung mọi partners.”** Recipient contracts có fields/tenants/actions khác nhau.

**Sai lầm 20 — “Một kết quả SELECT không trả phone chứng minh mọi đường an toàn.”** Cần negative test trực tiếp table, function, export, replica và restore.

## 35. Checklist triển khai trước production

- **Source inventory:** Bảng nguồn, columns, data categories, sensitivity, owner, lineage.
- **Purpose:** Mỗi consumer có task và field/row requirements cụ thể.
- **View contract:** Tên/version, approved fields, row/purpose scope, recipientRef.
- **No SELECT ***: Explicit projection và schema diff checks.
- **Tenant scope:** DB/app identity đáng tin; không tự lấy client-supplied tenant.
- **Database roles:** View-only reader khác writer/admin/backup.
- **Effective grants:** SELECT/USAGE/CREATE/EXECUTE/role membership/PUBLIC được kiểm tra.
- **Owner:** Dedicated limited view owner, không dùng superuser nếu không cần.
- **Invoker/definer:** Có quyết định và test theo DBMS/version.
- **RLS:** Owner/bypass/FORCE RLS và row predicates được review.
- **Functions:** SECURITY DEFINER, search_path, dynamic SQL, errors và privileges.
- **Security barrier:** Xem xét optimizer/UDF/timing, không quảng bá như giải pháp toàn diện.
- **Field classification:** Raw phone/address/free text bị loại theo purpose.
- **Masking:** Transformation không tự đồng nghĩa anonymous.
- **Join/inference:** Small groups, timestamps, cross-tenant keys và aggregate review.
- **Views dependencies:** Other views, stored procedures, roles và schema grants.
- **Read/write split:** Runtime report connection không dùng migration/admin credential.
- **Spring Boot:** Repository queries chỉ view, DTO không chứa raw fields.
- **Pooling:** Session/tenant context không bị lẫn khi tái sử dụng connection.
- **SQL injection:** Bind parameters và query templates cố định.
- **Auditing:** Actor/decision/viewRef/scope được ghi an toàn, không raw bind.
- **Monitoring:** Permission drift, DDL changes, slow queries và export volumes.
- **Performance:** P95/CPU/plans có synthetic load; tối ưu giữ auth.
- **Materialized copies:** Refresh, classification, retention và ACL riêng.
- **Export:** BI CSV/API/webhooks/CDC có recipient và field contract.
- **Replicas:** Read replica/DR roles và source labels được re-evaluate.
- **Retention:** View serving logic tách preservation holds.
- **Deletion:** Source, materialized, index/export/backup có per-target status.
- **Restore:** Reapply current grants, RLS, classification và deletion ledger.
- **CI:** Migration lint, new column review, schema/version tests.
- **Negative tests:** Wrong tenant, direct table denied, hidden fields denied.
- **Revocation:** Old roles/access tokens/legacy views được revoke đúng scope.
- **Evidence:** TEST PASS ghi version, identity, method và timestamp.
- **Unknowns:** External copies hoặc unverified paths vẫn PARTIAL/UNKNOWN.
- **Next review:** Khi source schema, purpose, role, recipient, classification đổi.

## 36. Tổng kết

**View thay vì table** là một kỹ thuật quan trọng để **giảm quyền đọc tại database theo cột, hàng, mục đích và recipient**, thay vì cấp SELECT trên bảng chứa mọi dữ liệu nhạy cảm. Nó phù hợp với định hướng phân loại và tối thiểu hóa dữ liệu của mô-đun SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION: chỉ cung cấp các trường thật sự cần dùng, kiểm soát đường SQL và giới hạn các bản xuất phát sinh.

Chuỗi triển khai đáng tin cậy là **kiểm kê dữ liệu và data categories → xác nhận purpose/tenant/recipient → viết versioned view có explicit fields/row scope → chọn owner/invoker/RLS phù hợp DBMS → cấp role SELECT chỉ trên view, không base table → tích hợp Spring Boot/BI bằng identity ít quyền → test effective allow/deny và inference → giám sát grants/schema drift → quản lý exports, materialized copies, retention, correction/deletion và restore → ghi bằng chứng theo từng đường truy cập**.

Kết quả chỉ được coi là bảo vệ có hiệu lực khi **người nhận đọc được đúng view contract nhưng không thể đọc bảng gốc hoặc dữ liệu của tenant khác qua đường bypass**, và các bản copy ngoài DB vẫn được quản trị độc lập. Một view được tạo thành công không đồng nghĩa dữ liệu đã được ẩn danh, toàn bộ permissions đều an toàn hay mọi bản sao đã được xóa; các phạm vi chưa kiểm chứng cần giữ trạng thái **PENDING, PARTIAL hoặc UNKNOWN**.



