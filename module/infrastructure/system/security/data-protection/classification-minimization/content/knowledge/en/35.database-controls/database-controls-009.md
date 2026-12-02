# Data masking view — Thiết kế lớp truy vấn dữ liệu đã che theo quyền và mục đích

## 1. Data masking view là gì?

**Data masking view** là một **database view** định nghĩa kết quả truy vấn với những trường nhạy cảm được **loại bỏ, che một phần, thay thế hoặc biến đổi** theo quy tắc đã thiết kế, thay vì cho người sử dụng quyền đọc trực tiếp toàn bộ bảng gốc. View có thể cung cấp hợp đồng truy cập dữ liệu ổn định cho ứng dụng, dashboard, support portal, nhóm phân tích hoặc bên nhận khi họ chỉ cần **một phần thông tin**.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, kiến thức này gắn với kiểm kê dữ liệu, nhãn phân loại, mục đích sử dụng, phạm vi bên nhận, nguyên tắc tối thiểu hóa, retention, bảo vệ log và bản sao. Masking view **không làm dữ liệu nhạy cảm biến mất khỏi bảng gốc**: nó là **một đường truy cập có kiểm soát**, nên phải kết hợp quyền truy cập, row-level security (RLS), quản lý export, logging, snapshot/backup và quy trình xóa.

Ví dụ bảng nguồn:

~~~text
customers(
  customer_id, tenant_id, full_name, email, phone,
  government_id, shipping_address, loyalty_tier,
  marketing_opt_in, created_at
)
~~~

Nhân viên hỗ trợ chỉ cần biết khách thuộc tenant nào, tên hiển thị được phép, vài ký tự cuối số điện thoại và tình trạng tài khoản; họ **không cần** số giấy tờ, địa chỉ chính xác hoặc toàn bộ email. Một view hợp đồng có thể trả:

~~~text
customer_ref | display_name | phone_hint | loyalty_tier | account_status
C-1048       | [MASKED]     | ******1234 | GOLD         | ACTIVE
~~~

Kết quả chỉ minh họa; `customer_ref`, `loyalty_tier` và các ký tự còn lại **vẫn có thể là dữ liệu liên kết cá nhân**. Mức che cần dựa trên rủi ro, use case và quyền thực tế, không dựa vào suy nghĩ “che vài ký tự là an toàn”.

### 1.1. Câu hỏi mà masking view giải quyết

- Vai trò nào được thấy trường nào và ở độ chi tiết nào?
- Có thể trả kết quả đủ cho nghiệp vụ mà không lộ raw values không?
- Có cách nào khóa đường truy cập bảng gốc để không đi vòng qua view?
- Có thể kết hợp masking cột với giới hạn **tenant/row/purpose** không?
- Trường dữ liệu mới thêm vào bảng có tự xuất hiện trong view không?
- Masking có làm lộ tín hiệu qua join, filter, sorting, aggregate hoặc lỗi truy vấn không?
- Audit có chứng minh truy cập đúng view, scope và recipient không?

### 1.2. Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt masking view với redaction, tokenization, pseudonymization, hashing, encryption và static masking.
2. Thiết kế **data contract** theo vai trò, mục đích, classification, row/field scope và recipient.
3. Viết PostgreSQL views với projection allowlist, masking expressions, role grants và giới hạn nguồn.
4. Nêu rõ sự khác nhau giữa view owner privilege, invoker semantics, RLS và security barrier.
5. Tìm và ngăn bypass: direct table access, foreign tables, exports, replicas, logs, BI cache và privileged roles.
6. Đánh giá leakage qua predicates, joins, counts, small groups và stable pseudonyms.
7. Quản lý schema changes, testing, migration, rollback và audit khi chính sách thay đổi.
8. Áp dụng masked views cho ứng dụng, hỗ trợ, analytics và dữ liệu thử nghiệm mà không nhầm với dữ liệu đã ẩn danh.
9. Kiểm thử multi-tenant security, retention, deletion và restore.
10. Xây chính sách masking view có thể kiểm tra trong code review và vận hành.

## 2. Masking, redaction, encryption và tokenization khác nhau thế nào?

| Cơ chế | Tác động | Ví dụ | Giới hạn |
|---|---|---|---|
| **Column exclusion** | Không trả cột | Không SELECT `government_id` | Tốt nhất nếu không cần |
| **Partial masking** | Che một phần | `******1234` | Phần còn lại vẫn có thể liên kết |
| **Full masking** | Thay bằng giá trị giả/cố định | `[REDACTED]` | Phải xét type và NULL semantics |
| **Generalization** | Giảm độ chính xác | Ngày sinh → năm sinh | Có thể vẫn là PII |
| **Suppression** | Không trả nhóm/hàng nhạy cảm | Ẩn nhóm chỉ có 1 người | Cần chống suy diễn |
| **Dynamic masking** | Kết quả thay theo quyền/context | Support thấy hint | Phải chống tự khai role/purpose |
| **Static masking** | Tạo dataset bản sao đã biến đổi | QA copy | Bản sao có lifecycle riêng |
| **Tokenization** | Thay giá trị bằng token có mapping | `tok_opaque_42` | Token vault có quyền/retention |
| **Pseudonymization** | Thay identifier giảm nhận diện trực tiếp | Opaque customer ref | Có thể linkable |
| **Hash/HMAC** | Ánh xạ bằng hàm mật mã | Keyed digest | Stable output vẫn join được |
| **Encryption** | Mã hóa dữ liệu bằng key | Ciphertext | Người có key có thể decrypt |
| **Redaction** | Loại thông tin khỏi output | Xóa PII khỏi log | Cần kiểm tra toàn output |

### 2.1. Masking view không thay source data

~~~text
Base table:  customer.email = "demo@example.invalid"
Masked view: "d***@example.invalid"
~~~

Nếu ứng dụng khác có `SELECT email FROM customers`, view **không chặn** truy vấn đó. Phải kiểm soát toàn bộ đường truy cập, nhất là grants, roles, schemas, replication, export và backup.

### 2.2. View không có nghĩa dữ liệu đã ẩn danh

Ngay cả khi không có full name/email, `order_time`, `zip_code`, `loyalty_tier` và `customer_ref` có thể liên kết chéo để nhận diện một người. Bỏ identifier trực tiếp không đủ; cần phân loại output và threat model.

### 2.3. Khi nào không cần mask?

Nếu use case chỉ cần tỷ lệ giao đúng hạn, cách tốt hơn có thể là **aggregate tại DB và không SELECT customer ID**. Che email nhưng vẫn trả row-level lịch sử mỗi người là nhiều dữ liệu hơn nhu cầu. Ưu tiên **không lấy/không trả** trước khi dùng masking.

## 3. Xác định mục đích và phạm vi trước khi viết view

Thiết kế view nên bắt đầu từ purpose statement, không từ danh sách cột có thể mask bằng SQL.

> “Cung cấp màn hình tra cứu trạng thái hỗ trợ cho nhân viên đã được phân công ticket thuộc tenant hiện tại; chỉ hiển thị thông tin nhận diện tối thiểu để xác nhận đúng người, không cho đọc mã định danh nhạy cảm, địa chỉ đầy đủ, dữ liệu thanh toán hay tải hàng loạt.”

### 3.1. Ma trận nhu cầu dữ liệu

| Trường | Support agent | Analyst KPI | Billing auditor |
|---|---|---|---|
| `customer_id` | Opaque ref theo ticket | Không cần trong output | Opaque ref nếu cần |
| `full_name` | Hiển thị rút gọn | Không | Workflow riêng nếu cần |
| `email` | Mặc định không; có thể hint | Không | Không mặc định |
| `phone` | Hint tối thiểu | Không | Không mặc định |
| `government_id` | Không | Không | Chỉ workflow có cơ sở riêng |
| `shipping_address` | Trừ tác vụ được duyệt thì không | Không | Không mặc định |
| `order_total` | Khi ticket có liên quan | Aggregate theo grain | Theo document scope |
| `account_status` | Có | Tổng hợp | Có thể cần |
| `tenant_id` | Dùng authorization | Trusted scope | Theo quyền |
| `created_at` | Giảm precision nếu đủ | Month bucket | Khi thật cần |

Các quyền trong bảng là minh họa, không tự suy là căn cứ pháp lý. Cơ sở xử lý, minh bạch, retention, legal hold và purpose phải được đánh giá theo tổ chức và bối cảnh.

### 3.2. Data contract của view

Một masking view cần `view_ref`, version, owner, purpose, classification; danh sách nguồn/cột cho phép; raw/masked/generalized/omitted theo field; NULL handling; row scope; DB roles; recipient và export rights; audit; copy retention và review triggers.

### 3.3. Masking không cho phép mục đích mới

View đã mask phục vụ support không tự cho phép dùng lịch sử mua sắm để quảng cáo hoặc train AI. Purpose và recipient limitation tiếp tục áp dụng với output đã che.

## 4. Threat model của masking view

### 4.1. Actor và đường truy cập

- Runtime app và service accounts với DB credentials.
- Support/finance/analyst qua API hoặc BI.
- Scheduled export/ETL, CDC, read replicas và backup restores.
- Data engineer, DBA, table owner và privileged roles.
- Attackers với credential bị lộ/SQL injection.
- Người dùng hợp lệ cố query tenant khác hoặc kết hợp nhiều results để suy đoán.

### 4.2. Đường bypass thường bị bỏ sót

| Đường bypass | Vì sao view không tự chặn | Kiểm soát |
|---|---|---|
| Direct table SELECT | Role có grant nguồn | REVOKE/least privilege |
| ORM dùng base table | App connection quá quyền | Runtime role chỉ đọc approved contract |
| Alternate schema/old view | Route dữ liệu ngoài view mới | Inventory và grant review |
| Replica/backups | Copies có quyền khác | Scoped IAM/DB ACL + restore gate |
| ETL/CDC | Đọc nguồn trước masking | Purpose-scoped projection |
| Materialized export | Bản sao đã lưu ngoài view | Copy registry và lifecycle |
| Filter/inference | Predicates/COUNT suy raw value | Predicate restriction/output checks |
| Function side effects | UDF hoặc lỗi có thể tiết lộ | Trusted functions và barrier khi phù hợp |
| RLS/view owner | Owner bypass RLS | Invoker/owner semantics testing |
| Admin/superuser | Bỏ qua nhiều controls | Segregation, break-glass, audit |
| Dynamic role claim | User tự gắn `is_admin=true` | Trusted identity |
| Logs/errors | Raw field nằm trong logs | Logging minimization |
| Download | Masked output bị xuất và lưu | Recipient/export/retention controls |

### 4.3. Ranh giới bảo vệ

View giúp giới hạn giá trị trả về trong một query path; nó không tự bảo vệ physical storage, backups, cross-database joins hoặc người dùng đặc quyền. Cần hiểu trust boundary: user → API authorization → DB role → masked view → source.

## 5. Kiến trúc tham chiếu: dữ liệu gốc riêng, masked interface riêng

~~~mermaid
flowchart TD
  A["Authenticated user / workload"] --> B["API authorization<br/>tenant, purpose, assignment"]
  B --> C["Least-privilege DB role"]
  C --> D["Approved masked view<br/>allowlisted fields"]
  D --> E["Trusted row scope<br/>RLS / secure joins"]
  E --> F["Base tables in protected schema"]
  F -.-> G["Backup / CDC / exports<br/>separate purposes and controls"]
  D --> H["Response contract + audit"]
  H --> I["Approved UI / recipient"]
  I -.-> J["BI cache / CSV / logs<br/>copy and retention"]
~~~

### 5.1. Tách schemas

~~~text
private_data.customers         -- source with PII
private_data.support_assignments
secure_views.support_customers -- masked API
secure_views.delivery_metrics  -- aggregate API
~~~

Không tạo public synonym hay `SELECT *` proxy trỏ trực tiếp nguồn. Source schema chỉ cấp quyền cho identity thực sự cần đọc.

### 5.2. Tách database owner và runtime role

Role sở hữu base tables/views thường có quyền cao hơn role chỉ dùng view. App runtime không nên đồng thời là table owner và có thể `ALTER VIEW`, `CREATE FUNCTION` hoặc `GRANT SELECT` bừa bãi. Dùng non-login owner role, migration identity tách runtime và permission review.

### 5.3. Kiểm soát đường data

DB giữ raw data vì purpose riêng; view chỉ cung cấp projection đã mask cho recipient. Nếu backend query base table rồi mask tại Java, raw bytes đã đi qua app và logging layer: đó là kiến trúc khác, rủi ro khác.


## 6. PostgreSQL thực hành: bảng gốc và role tối thiểu

Ví dụ PostgreSQL sau dùng **dữ liệu giả**. Chúng minh họa từng lớp thiết kế, không phải một script production-ready. Trước khi thực thi phải kiểm tra phiên bản DB, grants/inheritance, role ownership, RLS, search_path, migration privileges và chính sách tenant thật.

### 6.1. Tạo nguồn dữ liệu minh họa

~~~sql
CREATE SCHEMA IF NOT EXISTS private_data;
CREATE SCHEMA IF NOT EXISTS secure_views;

CREATE TABLE private_data.customers (
    customer_id bigint PRIMARY KEY,
    tenant_id bigint NOT NULL,
    full_name text,
    email text,
    phone text,
    government_id text,
    shipping_address text,
    loyalty_tier text,
    account_status text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO private_data.customers
    (customer_id, tenant_id, full_name, email, phone,
     government_id, shipping_address, loyalty_tier, account_status)
VALUES
    (1001, 10, 'Demo User A', 'demo.a@example.invalid',
     '0900001234', 'TEST-ID-A', 'Synthetic Address A', 'GOLD', 'ACTIVE'),
    (1002, 10, 'Demo User B', NULL,
     NULL, 'TEST-ID-B', 'Synthetic Address B', 'SILVER', 'ACTIVE'),
    (2001, 20, 'Demo User C', 'demo.c@example.invalid',
     '0900005678', 'TEST-ID-C', 'Synthetic Address C', 'BASIC', 'ACTIVE');
~~~

### 6.2. Tách quyền source và view consumer

~~~sql
-- Minh họa: chỉ dùng trong môi trường test đã kiểm soát.
CREATE ROLE app_masked_reader NOLOGIN;
REVOKE ALL ON SCHEMA private_data FROM PUBLIC;
REVOKE ALL ON TABLE private_data.customers FROM PUBLIC;
GRANT USAGE ON SCHEMA secure_views TO app_masked_reader;

-- Không GRANT SELECT ON private_data.customers cho app_masked_reader.
~~~

`REVOKE FROM PUBLIC` không thu hồi những grants đã cấp trực tiếp cho roles khác, cũng không xử lý inherited membership, superuser, table owner hay privileges qua function. Cần rà cả database `CONNECT`, schema `USAGE`, default privileges, user mapping, views cũ và role membership.

### 6.3. Một database role không tự biết người dùng cuối

Nếu một web app dùng **một DB connection pool role** cho tất cả khách, PostgreSQL sẽ thấy app role, không tự biết principal/tenant của request. Row restriction phải được thực thi bằng cơ chế đáng tin (ví dụ backend authorize tenant trước khi truy vấn với scope cố định/parameterized, hoặc thiết kế DB roles/secure identity mapping được kiểm chứng). Không lấy `tenant_id` từ request body làm nguồn quyền.

## 7. Mask expressions: định dạng, NULL và dữ liệu quá ngắn

Một hàm mask “giữ bốn ký tự cuối” có thể lộ gần hết giá trị nếu chuỗi chỉ dài bốn ký tự. Phải định nghĩa normalization, độ dài, kiểu dữ liệu, NULL và hiển thị trước.

### 7.1. Phone hint

~~~sql
CASE
  WHEN phone IS NULL THEN NULL
  WHEN length(phone) < 8 THEN '[REDACTED]'
  ELSE '******' || right(phone, 4)
END AS phone_hint
~~~

Đây là expression đơn giản với **giá trị giả**. Số điện thoại thật có nhiều format, tiền tố quốc gia và dấu phân tách; cần normalize/validate ở nguồn đáng tin và chọn hint theo risk. Trong use case không cần phone hint thì **không trả cột**.

### 7.2. Email hint

~~~sql
CASE
  WHEN email IS NULL THEN NULL
  WHEN position('@' in email) < 3 THEN '[REDACTED]'
  ELSE left(email, 1) || '***@' || split_part(email, '@', 2)
END AS email_hint
~~~

Ví dụ vẫn lộ domain và ký tự đầu; domain hiếm có thể định danh. Nếu không cần domain, dùng constant mask hoặc bỏ cột. Đừng gọi `email_hint` là anonymous.

### 7.3. Đừng mask bằng cách lộ độ dài

`repeat('*', length(secret))` vẫn tiết lộ độ dài. Với mật khẩu/token, **không nên có view hiển thị bất cứ phần nào**; token verification phải qua luồng được thiết kế riêng, không query masked secret.

### 7.4. NULL, REDACTED và UNKNOWN

| Output | Có thể diễn giải | Rủi ro |
|---|---|---|
| `NULL` | Không có giá trị, hoặc quyết định ẩn theo contract | Nếu phân biệt rõ có thể lộ existence |
| `[REDACTED]` | Có dữ liệu nhưng không công bố | Tiết lộ có value |
| `[UNAVAILABLE]` | Source hoặc policy chưa xác minh | Có thể lộ trạng thái vận hành |
| Hint dạng `******1234` | Hỗ trợ xác nhận hạn chế | Linkability nếu kết hợp dữ liệu khác |

Chọn semantics nhất quán; không để client dựa vào mask text để ra quyết định nhạy cảm như xác thực danh tính. Không dùng giá trị mask làm email/số điện thoại thật trong downstream.

## 8. Tạo một view có allowlisted columns

### 8.1. View chỉ thực hiện field masking

~~~sql
-- Lưu ý: view này chưa có row/tenant authorization!
CREATE OR REPLACE VIEW secure_views.customer_support_masked AS
SELECT
    customer_id AS customer_ref,
    tenant_id,
    CASE
      WHEN full_name IS NULL THEN NULL
      ELSE '[NAME_REDACTED]'
    END AS display_name,
    CASE
      WHEN phone IS NULL THEN NULL
      WHEN length(phone) < 8 THEN '[REDACTED]'
      ELSE '******' || right(phone, 4)
    END AS phone_hint,
    CASE
      WHEN email IS NULL THEN NULL
      WHEN position('@' in email) < 3 THEN '[REDACTED]'
      ELSE left(email, 1) || '***@' || split_part(email, '@', 2)
    END AS email_hint,
    loyalty_tier,
    account_status
FROM private_data.customers;
~~~

View này **chưa an toàn để cấp quyền cho hệ multi-tenant** vì trả toàn bộ rows và `tenant_id`. Cần áp row scope/tenant authorization trước khi grant. Các ví dụ tách riêng các khái niệm để người học không ngộ nhận mask cột là đủ.

### 8.2. Regular view không tự lưu bản copy vật lý

Một regular view là truy vấn đã định nghĩa, thường không materialize data giống materialized view. Nhưng DB/query result caches, BI tools, logs, export hoặc downstream ETL **có thể tạo bản sao**. Việc dùng view không bảo đảm dữ liệu chỉ tồn tại ở source.

### 8.3. Không dùng SELECT *

~~~sql
-- Anti-pattern: công bố toàn bộ source columns.
CREATE VIEW secure_views.all_customers AS
SELECT * FROM private_data.customers;
~~~

Khai báo explicit projection và review schema drift; tránh một contract không được kiểm tra theo tiêu chí necessity. Khi thêm cột vào source, cần đánh giá cả views hiện có, ORM mappings và export SQL.

### 8.4. Chỉ grant sau khi bảo vệ row scope

Trình tự khuyến nghị: schema → purpose contract → row authorization → role/owner/RLS review → tests với runtime identities → GRANT view read. Một view đã mask fields nhưng trả rows của tenant B cho tenant A vẫn là vi phạm.

## 9. RLS và masking phải đi cùng nhau

Masking bảo vệ **giá trị/cột**, RLS bảo vệ **những rows được nhìn thấy**. Nhân viên tenant A xem loyalty tier hoặc account status của khách tenant B dù đã mask email vẫn là cross-tenant disclosure.

### 9.1. PostgreSQL row policies với database roles

~~~sql
-- Mô hình minh họa; cần quyền và ownership đúng.
ALTER TABLE private_data.customers ENABLE ROW LEVEL SECURITY;

CREATE ROLE tenant_10_reader NOLOGIN;
CREATE ROLE tenant_20_reader NOLOGIN;

CREATE POLICY customer_tenant_10
ON private_data.customers
FOR SELECT TO tenant_10_reader
USING (tenant_id = 10);

CREATE POLICY customer_tenant_20
ON private_data.customers
FOR SELECT TO tenant_20_reader
USING (tenant_id = 20);
~~~

Các policy trên chỉ có tác dụng khi **query đánh giá theo principal và RLS semantics tương ứng**; nếu view được đánh giá theo owner hoặc principal có bypass thì kỳ vọng có thể sai. Database roles chỉ an toàn nếu app không thể tùy ý chuyển sang role tenant khác.

### 9.2. View owner và security invoker trong PostgreSQL

Ở PostgreSQL, truy cập nguồn/RLS thông qua view có thể dùng quyền của **view owner** theo hành vi mặc định. View owner có thể là table owner hoặc role có khả năng bypass RLS; khi đó chính sách kỳ vọng theo end-user bị ảnh hưởng. Với phiên bản PostgreSQL có hỗ trợ `security_invoker=true`, quyền truy cập nguồn và RLS được đánh giá theo invoking user, nhưng caller thường cần quyền phù hợp trên source — có thể **mâu thuẫn với yêu cầu không cho caller đọc bảng gốc**.

Không bật `security_invoker` máy móc hay giả định view mặc định enforce mọi RLS chính xác cho người dùng cuối. Xem owner, grants, role membership, `BYPASSRLS`, `FORCE ROW LEVEL SECURITY`, version và thực tế runtime tests.

### 9.3. Các kiến trúc có thể chọn

| Mô hình | Điểm mạnh | Điều phải chứng minh |
|---|---|---|
| View với tenant filter cố định | Rõ ràng, scoped per-tenant | Grants không cho tenant khác dùng view |
| Trusted API + masked projection | App cấp quyền cho từng request | Không có alternate source path/SQL injection |
| Invoker RLS + security-invoker view | Policies theo DB caller | Caller không thể bypass source hoặc đổi identity |
| Separate tenant schema/database | Isolate tài nguyên | Routing/credentials và shared copies đúng |
| Policy engine và view per purpose | Hợp đồng quyền phong phú | Actor/purpose đáng tin và fail closed |

### 9.4. Đừng tin custom session variable từ client

~~~sql
-- Anti-pattern nếu app cho client tự SET app.tenant_id.
USING (tenant_id = current_setting('app.tenant_id')::bigint)
~~~

Custom session settings có thể được đặt lại từ session trong nhiều mô hình triển khai. Nếu caller có SQL access hoặc app truyền client claims không kiểm tra, họ có thể giả tenant. Connection pooling cũng có rủi ro leak state. **Một custom GUC đơn độc không phải ranh giới bảo mật tenant**. Cần trusted identity và test đối kháng.

## 10. Ví dụ view tách tenant bằng điều kiện cố định

Với mô hình per-tenant database roles và tenant IDs đã được phê duyệt, một view có explicit row filter có thể minh họa ranh giới; tuy nhiên không phù hợp mở rộng vô hạn nếu có hàng nghìn tenants.

~~~sql
-- Demo minh họa: tenant 10, một view chỉ cho role tenant 10.
CREATE VIEW secure_views.tenant10_customer_support AS
SELECT
    customer_id AS customer_ref,
    CASE
      WHEN phone IS NULL THEN NULL
      WHEN length(phone) < 8 THEN '[REDACTED]'
      ELSE '******' || right(phone, 4)
    END AS phone_hint,
    account_status
FROM private_data.customers
WHERE tenant_id = 10;

-- Chỉ sau khi kiểm tra view owner/source privileges và runtime roles:
GRANT USAGE ON SCHEMA secure_views TO tenant_10_reader;
GRANT SELECT ON secure_views.tenant10_customer_support
TO tenant_10_reader;
~~~

**Điều kiện an toàn chưa tự được thiết lập đầy đủ bởi snippet này.** Phải chắc chắn `tenant_10_reader` không có direct source SELECT, không có grants qua memberships, không được đọc tenant20 views hoặc chạy arbitrary elevated function; view owner phải được quản lý an toàn. Policy RLS của ví dụ trước là defense-in-depth nhưng không thay explicit WHERE trong ví dụ này.

### 10.1. Tenant boundary không nằm ở tên role

Role `tenant_10_reader` chỉ có ý nghĩa nếu database credentials/trusted role switching được xác thực và ràng buộc tenant. Nếu một web service login có thể SET ROLE sang cả tenant10/tenant20 tùy input, DB không biết user cuối thật sự thuộc tenant nào.

### 10.2. Thực tế khi số tenant lớn

Thường chọn API authorization và truy vấn scoped qua database role/policy architecture, thay vì tạo một view cho từng tenant không quản trị nổi. Nhưng phải có integration tests đảm bảo không thể chuyển từ một request tenant A sang B bằng query parameter, stale session context hoặc arbitrary SQL.

## 11. Security barrier views và side-channel qua predicates

Trong PostgreSQL, optimizer có thể đẩy một số điều kiện truy vấn và đánh giá expressions theo thứ tự không giống người đọc SQL tưởng tượng. Với các view dùng làm **security boundary để lọc rows**, `security_barrier` có thể cần để ngăn một số biểu thức do caller kiểm soát được đánh giá trên rows đáng lẽ bị che.

### 11.1. Ví dụ khai báo barrier

~~~sql
-- Chỉ minh họa option: xem semantics/version/tác động tới planner.
CREATE VIEW secure_views.tenant10_scoped_orders
WITH (security_barrier = true)
AS
SELECT order_id, total_amount, status
FROM private_data.orders
WHERE tenant_id = 10;
~~~

Bảng `private_data.orders` là giả định chưa được tạo trong script; đoạn này là mẫu cú pháp riêng lẻ. Cần test trên schema thực và kiểm tra quyền source/view. `security_barrier` giúp xử lý một lớp rủi ro liên quan expression evaluation, **không phải công tắc biến view thành hệ thống phân quyền đầy đủ**.

### 11.2. Barrier không thay RLS hoặc grants

`security_barrier` không tự hạn chế user được đọc view, không tự mask cột, không thay role membership, không bảo vệ side channels qua aggregate theo mọi threat model. Các hàm leakproof theo semantics DB và optimizer có quy tắc riêng, phải hiểu trước khi dùng view làm ranh giới dữ liệu nhạy cảm.

### 11.3. Hiệu năng và query plans

Security barrier hoặc các expressions masking có thể ảnh hưởng predicate pushdown, indexes và độ trễ. Đo hiệu năng với datasets tổng hợp và cùng policy, không tắt ranh giới bảo vệ để tăng tốc. Nếu use case cần search hiệu quả, thiết kế authorized search endpoint/index riêng thay vì cho raw predicates trên cột bí mật.

## 12. Dynamic masking theo vai trò hoặc purpose

Một view có thể dùng `CASE` để biểu diễn mức masking theo nhóm quyền, nhưng **quyền phải đến từ nguồn tin cậy**.

### 12.1. Anti-pattern dựa vào tham số người dùng

~~~sql
-- Không an toàn nếu app nhận can_see_email do client tự khai.
CASE
  WHEN :can_see_email THEN email
  ELSE '[REDACTED]'
END
~~~

Nếu người gọi sửa flag và query được chạy bằng role có raw access, họ có thể lấy dữ liệu. Một custom session variable cũng không thể được xem là trusted chỉ vì tên nó là `app.purpose`.

### 12.2. Mô hình an toàn hơn

- Roles riêng cho **masked read**, **approved contact reveal**, **batch analytics** và **export**.
- Việc reveal raw contact phải có **purpose/actor/case/recipient authorization**, có thể dùng dedicated function/service path đã review thay vì mở rộng quyền masked view.
- App service không nên dùng superuser credentials cho mọi request.
- Khi có chức năng reveal, phải audit riêng **decision, execution và output exposure**, không ghi raw email/phone vào audit.

### 12.3. Explicit views thường dễ audit hơn “all-in-one dynamic view”

Một `support_masked_view` chỉ trả hints và một luồng riêng `approved_contact_reveal` đòi case có thể rõ ràng hơn một view `CASE WHEN admin THEN raw_email` mà mọi role cùng dùng. Thiết kế cần cân nhắc số lượng views, kiểm soát rights và độ phức tạp CI/CD.


## 13. Suy luận dữ liệu nhạy cảm qua WHERE, ORDER BY và aggregate

Một view che giá trị trong SELECT chưa chắc chặn việc caller **kiểm tra điều kiện về dữ liệu gốc** hoặc suy ra thông tin bằng cách kết hợp nhiều truy vấn.

### 13.1. Ví dụ lộ thông tin dù output đã mask

Giả sử view cho phép query raw column `email` trong predicate nhưng chỉ hiển thị masked output ở SELECT, hoặc một ứng dụng có endpoint search email trả về kết quả tồn tại/không. Người gọi có thể thử các candidates:

~~~text
Request 1: Does customer 42 have email = "a@example.invalid"?
Response: 0 rows
Request 2: Does customer 42 have email = "b@example.invalid"?
Response: 1 row
~~~

Khi đó, **giá trị bị ẩn trong output nhưng bị lộ qua logic filter**. Một view projection chỉ có `email_hint` không trực tiếp công bố raw column `email` để caller đặt predicate trên cột đó; tuy nhiên các joins/functions khác hoặc API search vẫn có thể tạo đường suy luận tương tự.

### 13.2. Những kỹ thuật suy luận phổ biến

| Kỹ thuật | Cách rò thông tin | Hướng giảm |
|---|---|---|
| Equality/probing | Hỏi một giá trị có khớp không | Search endpoint được authorize, giới hạn query |
| Ordering/range | Sort/filter theo giá trị không hiển thị | Không expose raw sort key |
| Counts | `COUNT` phản ánh membership của cohort | Grouping restrictions, small-group policy |
| Differencing | Trừ hai báo cáo khác 1 subject | Query-budget/output disclosure review |
| Joins | Nối masked ID với bảng khác | Scoped pseudonyms, join permissions |
| Uniqueness | Rare value gần như định danh | Suppression/generalization |
| Timing/errors | Thời gian/error khác khi match | Threat model + safe functions/error handling |
| Row existence | Trả `403`/`404` khác nhau | Không lộ cross-tenant resource existence |

### 13.3. SQL minh họa việc query aggregate chưa đủ riêng tư

~~~sql
-- Minh họa phân tích rủi ro, không khuyến khích mở SQL unrestricted.
SELECT service_region, COUNT(*)
FROM secure_views.customer_support_masked
GROUP BY service_region;
~~~

View ví dụ trước không có `service_region`; query này chỉ minh họa **một view khác có trường vùng**. Nếu nhóm chỉ có một khách, dù không trả email, kết quả vẫn có thể tiết lộ thuộc tính thông qua các dimensions khác. Cần metric contract, row scope, suppression và giám sát lặp truy vấn nếu threat model yêu cầu.

### 13.4. Masking không thay data-disclosure budget

Khi một use case cho phép phân tích tổng hợp, việc cho analyst chạy vô hạn truy vấn tùy ý trên dữ liệu cá nhân có thể tạo khả năng suy ngược. Cân nhắc approved aggregates, giới hạn dimensions, output validation, per-purpose rate/volume controls và review nhóm nhỏ; không coi một masked view là bảo đảm thống kê riêng tư.

## 14. Joinability, pseudonyms và tokenization trong masking views

### 14.1. Opaque ID có thể bị dùng như global tracking key

Một view thay email bằng `customer_ref` cố định trên tất cả tenants/systems giúp joins dễ hơn nhưng cũng cho phép liên kết hành vi xuyên mục đích. **Không lộ email** chưa đồng nghĩa **không thể tạo hồ sơ**. Với analytics chỉ cần counts, tốt hơn là loại identifier khỏi output.

### 14.2. Hash email không phải anonymous

~~~text
email -> SHA-256(email) -> stable digest
~~~

Các emails có miền giá trị dễ đoán, digest có thể bị dò; giá trị deterministic cũng nối được các datasets. HMAC keyed có thể giảm rủi ro đoán khi key được bảo vệ, nhưng output vẫn có thể là dữ liệu liên kết, cần key governance, collision handling và purpose/retention.

### 14.3. Khi tokenization phù hợp

Nếu một workflow cần tra ngược contact trong hệ chuyên trách, token có thể trỏ tới protected token vault. Masked view chỉ trả token có scope; reveal qua service đã được authorize và audit. Token vault không được cấp read cho những role chỉ xem masked view, và tokens không được dùng toàn cục xuyên purposes nếu không cần.

### 14.4. Không gắn raw-to-token mapping vào log

Một audit event dạng `customer_ref=...; email=...` có thể phá lợi ích masking. Lưu actor, purpose, action, resource scope, policy decision và evidence ref, không raw contact.

## 15. SECURITY DEFINER functions, user-defined functions và search_path

Một số hệ thống dùng **stored functions hoặc security-definer procedures** để cấp quyền đọc có điều kiện và che dữ liệu. Đây là bề mặt rủi ro cao hơn một view projection tĩnh.

### 15.1. Phân biệt security definer và invoker

- Hàm/procedure chạy bằng quyền của **invoker** tùy semantics mặc định của DB.
- Một **SECURITY DEFINER** function trong PostgreSQL chạy theo quyền function owner; nếu thiết kế không chặt, người gọi có thể khai thác hàm để đọc source hoặc thực thi hành động cao quyền.
- View ownership/security_invoker là các cơ chế khác; không coi SECURITY DEFINER function là cách “bật view row security” tự động.

### 15.2. Những yếu tố phải review

1. Owner role có những quyền nào; có phải superuser/BYPASSRLS không?
2. Hàm có dùng dynamic SQL, user-supplied identifiers hoặc unsafe concatenation không?
3. `search_path` có cho phép đối tượng do untrusted users tạo được resolve trước không?
4. Hàm có SQL injection hoặc lỗi trả về raw values qua exception không?
5. Có thể gọi function để dò tồn tại của đối tượng khác tenant không?
6. `EXECUTE` được cấp cho role nào, `PUBLIC` có quyền mặc định không?
7. Hàm có mutation/side effects không được log/authorize không?
8. Dữ liệu trả có được validate theo purpose/field scope không?
9. Cần `security_barrier` hoặc protective view semantics ở ngoài không?
10. Việc rotate role/function ownership có thay effective rights không?

### 15.3. Không dùng hàm có đặc quyền như API “giải mã mọi thứ”

Một hàm `reveal_email(any_customer_id)` chạy dưới owner có full table rights và cho mọi DB login gọi sẽ phá hoàn toàn masking view. Nếu nghiệp vụ thật sự cần reveal, thiết kế một **service/operation riêng** với actor purpose, assignment, tenant, case approval, time-limited scope, rate limits và audit.

### 15.4. Parameterized SQL không thay row authorization

Prepared statements giảm rủi ro SQL injection trong query values, nhưng vẫn cần xác minh **caller có quyền truy cập record này không**. Truy vấn `WHERE customer_id = ?` có thể an toàn cú pháp mà vẫn lộ khách của tenant khác.

## 16. Role privilege graph và bypass qua schema/default grants

### 16.1. Các lớp kiểm tra quyền

~~~text
Database login
  -> CONNECT privilege
  -> role membership / inheritance / SET ROLE
  -> schema USAGE/CREATE
  -> view SELECT
  -> source-table SELECT / function EXECUTE
  -> RLS/owner/invoker semantics
  -> result export and copy permissions
~~~

Một reviewer chỉ thấy `GRANT SELECT ON masked_view` có thể bỏ sót rằng role cũng là thành viên `reporting_admin` đã có SELECT trên `private_data.customers`.

### 16.2. Kiểm thử direct source access

~~~sql
-- Chạy bằng actual runtime login trong isolated test,
-- không phải migration superuser.
SELECT customer_id, email
FROM private_data.customers
LIMIT 1;
~~~

Kết quả mong đợi cho masked-reader role là **permission denied** hoặc restriction đúng mô hình. Nhưng việc role không có `USAGE` schema cũng khiến lỗi; phải kiểm tra không có alternate privileges qua function/view khác.

### 16.3. Rà grants và membership theo chu kỳ

Đối với PostgreSQL, role membership, bảng grants, default privileges, object ownership và function execute grants phải được review sau migrations. Nếu có nhiều môi trường (prod/staging/DR), lặp test trên đúng role/runtime permission graph; không dựa vào một file migration chưa xác nhận đã được áp.

### 16.4. Row security không bảo vệ table owner/superuser theo mọi cấu hình

Một số principal có thể bypass RLS; table owner có đặc quyền đặc thù, option `FORCE ROW LEVEL SECURITY` ảnh hưởng owner nhưng không tự chặn superuser/BYPASSRLS. Không dùng một owner login cho ứng dụng hướng khách hàng nếu kỳ vọng row policies bảo vệ nó.

## 17. Masking view cho analytics và BI: view vs materialized view

### 17.1. Ba kiểu output

| Đối tượng | Đặc điểm | Rủi ro |
|---|---|---|
| Regular view | Query nguồn tại thời điểm đọc | Caller/export vẫn phải đúng quyền |
| Materialized view | Lưu kết quả đã materialize | Bản sao có refresh/storage/retention |
| BI cached extract | Lưu ở BI/third-party | Dễ tách khỏi source ACL và deletion |

Một regular masked view có thể được dùng làm nguồn tạo materialized view chứa dữ liệu đã mask. Nhưng dữ liệu đã mask vẫn có thể là PII/linkable; materialized result có quyền/retention riêng và có thể stale khi source changed/deleted.

### 17.2. Aggregate tại nguồn khi mục đích chỉ cần thống kê

~~~sql
-- Giả định bảng có tenant_id, completed_at, order_total, status.
SELECT
  date_trunc('month', completed_at) AS sales_month,
  COUNT(*) AS order_count,
  SUM(order_total) AS total_amount
FROM private_data.orders
WHERE tenant_id = :trusted_tenant_id
  AND completed_at >= :approved_start
  AND completed_at < :approved_end
  AND status = 'COMPLETED'
GROUP BY date_trunc('month', completed_at);
~~~

Đây là **query minh họa** do authorized reporting service thực thi, không phải quyền mở trực tiếp cho mọi analyst. Để hỗ trợ BI, nên cấp một view/metric contract đúng grain và recipient, không chỉ truy cập raw table rồi che tên.

### 17.3. BI drill-through là quyền khác

Một dashboard hiển thị tổng số đơn có nút “Download underlying rows” có thể lộ customer refs dù các thông tin liên hệ đã mask. Cần separate permissions cho `view_aggregate`, `drill_down_approved_scope`, `download_rows` và `share_external`.

### 17.4. Export copies có vòng đời riêng

CSV/XLSX, scheduled email reports, browser downloads, warehouse unload, API responses và BI caches đều có thể tồn tại sau khi view bị sửa hoặc source row bị xóa. Đăng ký recipient, purpose, retention, DLP/egress limits và deletion propagation.

## 18. Masked view cho môi trường QA và dữ liệu thử nghiệm

### 18.1. View khác static masked test dataset

Một masked view trên production có thể phục vụ một workflow read-only được duyệt; nó **không tự an toàn để dump toàn bộ view sang QA**. QA là bản sao mới với người truy cập, debug logs, retention và mục đích riêng.

### 18.2. Những cột còn linkable

Ngay cả khi email hiển thị `d***@example.invalid`, các trường order IDs, tenant IDs, timestamps, geo và rare purchase events có thể nối ngược với nguồn khác. Test data ưu tiên synthetic; nếu phải dùng subset production có phê duyệt, cần static masking/de-identification với validation và copy inventory phù hợp.

### 18.3. Dữ liệu thử nghiệm phải có quality contract

Nếu một test cần email unique để kiểm tra logic ứng dụng, full masking thành `[REDACTED]` trên mọi row sẽ gây unique collisions. Static test data có thể tạo **synthetic unique emails** bằng một quy trình không cần giữ raw mapping ở QA. Không giải quyết bằng cách để raw email thật trong môi trường test.

### 18.4. Không cho QA connection sử dụng production privileged role

App staging, test automation và CI jobs không nên có quyền đọc raw production table chỉ vì một view masked không phục vụ fixture cụ thể. Cần environment separation và có quyền/retention riêng.

## 19. Masking policies cho PII, secrets và dữ liệu phi cấu trúc

### 19.1. Field classification quyết định xử lý

| Category | View outcome phù hợp khi purpose hạn chế | Lưu ý |
|---|---|---|
| Email/phone | Omit hoặc hint rất giới hạn | Khả năng liên kết |
| Government ID | Omit hoặc reveal qua workflow đặc biệt | Thường nhạy cảm cao |
| Payment card/credentials | Omit, không log | Không dùng mask làm bí mật giả |
| Address | Coarsen hoặc omit | Rare locations vẫn nhận diện |
| Date of birth | Year/age bucket khi thật cần | Nhóm nhỏ và inference |
| Medical/legal notes | Omit khỏi view phổ thông | Có thể chứa dữ liệu nhiều người |
| Internal ticket comments | Category/status thay raw text | Free-text chứa PII ngoài ý định |
| Cloud secret/SSH key | Không đưa vào masked view | Truy cập bằng secret manager chuyên biệt |
| User behavior | Aggregate/minimize | Linkability theo time/device |
| ML feature score | Chỉ output được duyệt | Profiling và inference risk |

### 19.2. JSON/array/free text không được “che một cột là xong”

Một `customer_metadata jsonb` có thể chứa email, phone, address, embedded credentials hoặc fields mới. Không dùng `SELECT metadata` nguyên bản trong masked view; trích đúng **keys cho phép** từ JSON đã được kiểm chứng, hoặc bỏ cột. Nested arrays/comments cũng cần contract và tests.

### 19.3. Nội dung tự do cần strategy riêng

Một support ticket có thể nhắc tới nhiều người, số tài khoản hoặc thông tin nhạy cảm. Regex masking trực tiếp trong SQL có thể bỏ sót biến thể, ngôn ngữ, ảnh/OCR hoặc unstructured context. Đối với view phổ thông, tốt hơn là **không công bố raw free text** hoặc dùng pipeline redaction chuyên trách có QA; chỉ trả category/summary được duyệt.

### 19.4. Mức masking không nên dựa tên cột đơn thuần

Cột `note` có thể chứa PII; cột `id` có thể là stable personal identifier. Data inventory, schema contracts, DLP scans và owner review mới xác định classification; không dùng rule “chỉ cần che trường có chữ email/phone”.

## 20. Schema drift và thay đổi hợp đồng masked view

### 20.1. Khi source schema đổi

Một migration thêm `tax_identifier`, `verification_document_ref`, `raw_device_fingerprint` hoặc mở rộng `customer_metadata` có thể tạo dữ liệu nhạy cảm mới. Nếu view dùng explicit projection, cột mới không tự được chọn; tuy nhiên các generic serializers, SQL ad-hoc, ETL copy hoặc JSON wildcard path vẫn có thể làm lộ.

### 20.2. Versioned view contracts

~~~text
secure_views.customer_support_v1
    customer_ref, display_name, phone_hint, account_status

secure_views.customer_support_v2
    customer_ref, display_name, contact_hint, account_status
~~~

Khi thay semantics hint hoặc thêm field, review purpose/recipient/retention và migration path. Một view không tự thành API version ổn định nếu database grants/BI queries cũ vẫn tồn tại. Dùng deprecation/retirement có deadline và copy review.

### 20.3. Không thay logic che mà không kiểm thử người dùng thật

Việc đổi mask từ `[REDACTED]` sang last-4 có thể tạo rò dữ liệu dù không thêm cột. Review output privacy risk theo từng role/use case. Khi đổi raw table owner hoặc view owner, phải chạy lại RLS tests vì semantics có thể đổi.

### 20.4. Rollback về view cũ có thể làm lộ

Một deploy lỗi khiến đội vận hành rollback migration tới phiên bản view trả nhiều trường hơn. Cần security regression gate khi rollback, đặc biệt với view grants hoặc role membership. Không coi rollback code là an toàn mặc định.


## 21. Data masking view policy as code

Một policy rõ giúp các bên business, DBA, security và data governance kiểm tra **trường nào được trả cho ai và vì mục đích gì**. Ví dụ sau là DSL minh họa, **không phải cấu hình được PostgreSQL thực thi tự động**.

~~~yaml
database_masking_view_policy:
  id: support-customer-masked
  version: 2026-11-30-v1
  owner: customer-data-governance
  purpose_ref: assigned_support_case_lookup
  classification:
    source: restricted
    output: confidential_review_required
  source:
    asset_ref: private_data.customers
    owner_ref: customer-data-owner
    requires_approved_table_privileges: true

  view:
    ref: secure_views.customer_support_masked
    schema_contract_ref: contracts/customer-support-view-v1
    explicit_projection_required: true
    reject_unapproved_source_columns: true
    no_unrestricted_json_payloads: true
    no_raw_free_text: true

  fields:
    customer_ref:
      source: customer_id
      operation: opaque_reference_only
      retention_ref: policies/support-case-refs
    display_name:
      source: full_name
      operation: redact_by_default
    email:
      operation: omit
    phone:
      operation: approved_suffix_hint
      max_visible_suffix_characters: 4
      short_or_unparseable: constant_redaction
    government_id:
      operation: omit
    shipping_address:
      operation: omit
    loyalty_tier:
      operation: allow_if_support_case_requires
    account_status:
      operation: allow

  authorization:
    role_ref: app_masked_reader
    direct_source_select: prohibited
    table_owner_or_superuser_app_login: prohibited
    tenant_scope_from_trusted_context: required
    case_assignment_check: required
    purpose_active: required
    enforce_before_query: true
    runtime_owner_invoker_rls_review: required
    forbid_client_self_declared_purpose: true

  access:
    allowed_actions: [view_scoped_record]
    bulk_export: separate_review
    raw_contact_reveal: separate_approved_workflow
    external_sharing: separate_recipient_contract
    detect_cross_tenant_attempts: true

  operations:
    schema_grant_drift_test: required
    runtime_role_negative_test: required
    output_leak_test: required
    predicate_inference_review: required
    review_source_json_changes: required
    review_owner_or_db_version_changes: required
    audit_metadata_only: true
    no_pii_in_query_logs: true

  lifecycle:
    source_retention_ref: policies/customer-data-retention
    masked_result_cache_retention_ref: policies/support-cache
    deletion_restore_gate_ref: policies/customer-deletion
    export_copy_registry_required: true

  review_on:
    - new_source_field
    - source_label_escalated
    - role_membership_changed
    - view_or_source_owner_changed
    - rls_policy_changed
    - security_invoker_or_barrier_changed
    - new_bi_or_partner_recipient
    - reveal_policy_changed
    - export_or_retention_changed
    - regression_or_leakage_incident
~~~

### 21.1. Policy “cấm raw SELECT” cần enforcement thực

Không chỉ đặt `direct_source_select: prohibited` trong YAML. Kiểm soát quyền qua roles, grants, schema ownership và tests. Nếu runtime login vẫn là table owner hoặc member role có SELECT nguồn, policy file chỉ là lời hứa.

### 21.2. Purpose-dependent fields cần được kiểm chứng

Một field `loyalty_tier` được mô tả “allow_if_support_case_requires” không có nghĩa SQL view tĩnh biết case của user. Cần quyết định rõ: đưa field vào **view chuyên cho use case được duyệt** hoặc có trusted API/policy gate; không chỉ trả field cho mọi support agent rồi trông chờ UI ẩn đi.

### 21.3. Masking policy cũng cần kiểm soát export

Một role có thể được phép xem masked record cho case cụ thể nhưng không được phép `SELECT` hàng loạt hoặc CSV unload. Khi cấp trực tiếp DB SELECT, người dùng có thể query số lượng lớn nếu không có additional controls; cân nhắc chỉ expose qua API, rate limits, batch budgets và query audit.

## 22. Spring Boot integration: dùng view nhưng giữ row-level authorization

### 22.1. API service không trả entity gốc

Ví dụ mô hình triển khai:

~~~text
Authenticated principal
  -> support assignment/purpose decision
  -> resolve trusted tenant and customer reference
  -> parameterized query against approved masked view
  -> validate exact response contract
  -> audit actor/action/resource/policy/outcome
  -> response to authorized UI
~~~

Ngay cả khi view đã mask đúng field, app phải kiểm tra **ai có quyền xem bản ghi nào**. Nếu database design chỉ đưa field masking mà không row restriction, query service phải enforce trusted scope trước và trong truy vấn; không trả masked data ngoài assignment.

### 22.2. Java JDBC minh họa

~~~java
// Pseudocode Java, các domain services do ứng dụng tự triển khai.
public Optional<SupportCustomerDto> findAssignedCustomer(
    AuthenticatedPrincipal actor,
    String requestedCustomerRef
) {
    SupportAccessDecision decision = supportAuthorization.checkAssigned(
        actor,
        requestedCustomerRef,
        "support.case_lookup"
    );

    if (!decision.allowed()) {
        securityAudit.recordDenied(
            actor.opaqueRef(), "support.case_lookup",
            decision.reasonCode(), decision.policyVersion()
        );
        throw new AccessDeniedException("Not authorized");
    }

    long trustedTenantId = decision.tenantId();
    long approvedCustomerId = decision.customerId();

    return jdbcTemplate.query(
        """
        SELECT customer_ref, display_name, phone_hint, account_status
        FROM secure_views.customer_support_masked
        WHERE tenant_id = ? AND customer_ref = ?
        """,
        (rs, rowNum) -> new SupportCustomerDto(
            rs.getLong("customer_ref"),
            rs.getString("display_name"),
            rs.getString("phone_hint"),
            rs.getString("account_status")
        ),
        trustedTenantId,
        approvedCustomerId
    ).stream().findFirst();
}
~~~

Đây là **mã minh họa**, giả định `decision` từ nguồn phân quyền đáng tin. Nếu ứng dụng có đường khác cho phép chạy SQL bất kỳ bằng cùng DB role, điều kiện `WHERE tenant_id = ?` trong method này không bảo vệ toàn bộ DB. Cần role restriction hoặc DB row security phù hợp kiến trúc và test alternate paths.

### 22.3. Tại sao không query base entity rồi mask DTO?

~~~java
// Anti-pattern: raw PII đã vào JVM (và có thể vào logs, cache, traces).
CustomerEntity raw = customerRepository.findById(id);
return new SupportDto(mask(raw.getEmail()), mask(raw.getPhone()));
~~~

Nếu service cần truy cập raw cho purpose riêng, đó là workflow khác phải có quyền và data-handling controls tương ứng. Cách dùng masked view giúp tránh truyền raw values vào memory/process của một số services read-only, nhưng không tự bảo đảm mọi truy cập đều đi qua view.

### 22.4. Không serialize object không được review

DTO trả từ masked view cũng phải có explicit response fields, không dùng generic map có thể nhận cột mới. Không `log.info("Support customer {}", dto)` nếu hint và ref không cần xuất vào logs; audit nên chỉ metadata/decision.

## 23. Audit, DLP và cách chứng minh masking được áp dụng

### 23.1. Sự kiện nên ghi

| Event | Mục tiêu | Không ghi |
|---|---|---|
| `data.masking_view.access_allowed` | Actor/purpose/view/row scope được duyệt | Full customer row |
| `data.masking_view.access_denied` | Quyền, tenant hoặc assignment bị từ chối | Raw requested contact |
| `data.masking_view.policy_changed` | View expression/grant/version đổi | Raw snapshots |
| `data.masking_view.schema_drift_detected` | Source field mới chưa review | Giá trị field mới |
| `data.masking_view.export_blocked` | Attempt bulk export bị chặn | CSV payload |
| `data.masking_view.raw_reveal_approved` | Workflow reveal có case/approval | Full email/phone trong audit |
| `data.masking_view.test_failed` | Regression/security test lỗi | Raw production fixture |
| `data.masking_view.role_grant_changed` | Permission boundary thay đổi | Password/token/credential |

### 23.2. Audit event JSON mẫu

~~~json
{
  "event_type": "data.masking_view.access_decision",
  "event_version": 1,
  "occurred_at": "2026-11-30T08:15:00Z",
  "actor_ref": "support-actor-opaque-5",
  "tenant_scope_ref": "tenant-opaque-A",
  "purpose_ref": "assigned_support_case_lookup",
  "view_ref": "secure_views.customer_support_masked",
  "view_version": "v1",
  "operation": "read_scoped_customer",
  "resource_scope_ref": "customer-opaque-42",
  "policy_id": "SUPPORT-MASKING-01",
  "policy_version": "v4",
  "decision": "allow",
  "execution_status": "returned_masked_contract",
  "fields_exposed": ["customer_ref", "display_name", "phone_hint", "account_status"],
  "raw_personal_values_logged": false
}
~~~

Ngay cả opaque ref trong audit có thể là dữ liệu liên kết cá nhân, cần classification, retention và access tương ứng. Không dùng audit như một bảng secondary PII.

### 23.3. Phân biệt decision và actual exposure

Một event `allow` có thể phát sinh trước khi query fail; một event `query_completed` không chứng minh client đã nhận hay tải file. Với bulk exports, cần output classification, recipient và counts có semantics rõ. Đừng nói “chỉ 4 fields đã lộ” nếu một alternate endpoint cũng trả raw fields mà không được inventory.

### 23.4. Logs và query monitoring có thể tạo leak

Một số DB/app/proxy tools có thể log SQL text với literals, result previews, bind values hoặc errors. Nếu logs có raw email trong predicates, SIEM sẽ chứa dữ liệu không được masking view che. Ưu tiên parameterized queries, safe routing, reviewed logging settings và minimal audit fields.

### 23.5. Masked view không thay DLP

Một user có thể chạy `SELECT * FROM secure_views.customer_support_masked` rồi xuất 1 triệu rows; dữ liệu vẫn có thể đủ để suy hành vi hoặc tạo hồ sơ. DLP/egress controls cần volume, purpose, recipient, classification, export permissions và provenance, không chỉ tìm email/phone raw.

## 24. Retention, hard deletion và backups trong hệ có masking view

### 24.1. View không xóa dữ liệu nguồn

Nếu khách yêu cầu xóa dữ liệu hợp lệ, xóa/restrict phải thực hiện trên **source và các bản sao đủ điều kiện**; masking view chỉ có thể là một bề mặt không còn trả dữ liệu khi nguồn bị xóa. Data warehouse, BI extracts, search, archives, backup và vendor copies cần được xử lý riêng.

### 24.2. View có thể được sửa nhưng cached exports còn

Thay expression từ last-4 sang full redaction hôm nay **không sửa các CSV đã tải hôm qua**, materialized views hoặc cached BI reports. Cần copy lineage, egress records, recipient owners, retention và remediation khi có policy change.

### 24.3. Deleted record có thể xuất hiện lại qua restore

~~~mermaid
flowchart TD
  A["Approved subject deletion"] --> B["Source data removed/restricted"]
  B --> C["Source and masking view no longer serve"]
  C --> D["Old backup restored to restricted zone"]
  D --> E["Apply current deletion ledger<br/>and tenant authorization"]
  E --> F["Validate masked views + RLS<br/>and caches under current policy"]
  F --> G{"Restore gate passes?"}
  G -->|"No"| H["Quarantine and review"]
  G -->|"Yes"| I["Controlled cutover"]
~~~

Nếu restore snapshot trước deletion, raw row có thể lại tồn tại. Đừng mở view/app cho traffic trước khi áp lại deletion/hold/ACL/classification mới nhất.

### 24.4. Legal hold và retention không thể bị che bằng masking

Một record đang giữ hợp lệ vì retention/hold vẫn tồn tại dù view ẩn khỏi agent. Ngược lại, khi retention hết và không còn căn cứ giữ, việc tiếp tục bảo vệ bằng mask không thay được yêu cầu disposition. Phân biệt `RETAINED_WITH_REASON` với `DELETED_VERIFIED`.

### 24.5. Materialized masking results là copies

Nếu tạo materialized masked view chứa email hints, nó có backup/storage/versioning/retention; nếu nguồn xóa, phải refresh/invalidate/dispose theo policy. Không coi materialized view là query ephemeral.

## 25. Performance và reliability mà không hạ rào bảo vệ

### 25.1. Mask expressions có chi phí

`CASE`/text functions và security-barrier policies có thể ảnh hưởng CPU, index usage, predicate pushdown và planner choices. Một giải pháp hiệu năng kém dễ bị đội vận hành bypass bằng cách query source trực tiếp; vì vậy phải thiết kế performance đo được **trong đường truy cập đã bảo vệ**.

### 25.2. Những phương án tối ưu có kiểm soát

- Projection chỉ các cột cần, giảm row width từ đầu.
- Index trên **authorized filter keys** (tenant, status, assignment) theo workload.
- Approved denormalization/aggregate views khi use case chỉ cần summary.
- Batch/pagination với giới hạn và stable ordering.
- Tối ưu `EXPLAIN (ANALYZE, BUFFERS)` bằng data synthetic khi có thể, tránh log raw bind values.
- Cache output đã mask với tenant/role/purpose scope và TTL, không cache raw vào shared service.
- Versioned view contracts để tránh từng service tự mask khác nhau.

### 25.3. Plan cache và prepared statements

Prepared statements có thể tái sử dụng query plans nhưng **không mang theo authorization bảo đảm**. Connection pooling và session settings cần được reset/validate đúng; RLS/effective role phải được test cho các request song song và connection reuse.

### 25.4. Fail closed khi policy context không đủ

Nếu không xác định được tenant/assignment hoặc active purpose, không tự fallback sang view không filter hoặc query source. Có thể trả lỗi an toàn/review hoặc service unavailable theo SLA/risk. “Masking service lỗi thì trả raw để không gián đoạn” là fail-open nguy hiểm.

### 25.5. Tối ưu chi phí không thay đổi necessity

Trả 100 fields đã mask qua view có thể tốn kém hơn và lộ nhiều hơn việc SELECT 5 fields cần thiết. Design theo business question trước; không tối đa hóa fields vì muốn ít view definitions.


## 26. Kiểm thử Data masking view: phải có cả trường hợp bị từ chối

Một masking view nên được kiểm thử bằng **runtime principal thực tế**, không chỉ bằng database owner dùng để chạy migration. Kết quả đúng cho một role privileged không chứng minh an toàn cho role bị hạn chế.

### 26.1. Ma trận kiểm thử schema và quyền

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Allowed projection | Support view chỉ trả fields trong contract | Không xuất raw email/ID/address |
| Source table denied | Masked reader chạy SELECT trên bảng nguồn | Permission denied hoặc policy từ chối |
| Old view access | Role còn grant view cũ trả raw | Test phát hiện và thu hồi |
| Inherited grant | Runtime role thuộc nhóm có SELECT source | Bypass được phát hiện trước release |
| PUBLIC grant | Base table/view/function có PUBLIC privileges | Không có đường ngoài policy |
| Table owner app login | App kết nối bằng table owner | Kiến trúc bị từ chối/review |
| Elevated role | User có BYPASSRLS/superuser | Không coi là masked consumer |
| SET ROLE abuse | App role đổi sang tenant khác | Không đọc được tenant khác |
| Schema CREATE | Masked reader tạo function/view ở schema nhạy cảm | Deny nếu không cần |
| Default privileges | Migration tạo table mới được grant rộng | Security regression fail |
| Function EXECUTE | User gọi reveal function không đúng case | Deny |
| Unsafe search_path | Function resolver thấy malicious object | Test/secure configuration |
| Untrusted dynamic SQL | Caller gửi identifier/predicate | Không truy cập arbitrary source |
| security_invoker change | View đổi option trong migration | Runtime test đúng semantics |
| View owner changed | Owner trở thành table owner | RLS regression detection |
| Security barrier removed | View dùng security filtering bị sửa option | Review và regression fail |
| Source renamed | ORM/view mapping đổi | Query không bypass source |
| Schema drift | Thêm `government_id_2` | Không xuất trong view |
| JSON extra property | Source JSON chứa `new_secret` | Không serialize wildcard |
| Raw logging enabled | DB debug log captured literals | Không lộ dữ liệu test |
| Export permission | Viewer có SELECT nhưng không được unload | Export bị chặn theo control architecture |

### 26.2. Ma trận kiểm thử masking content

| Test | Input synthetic | Kỳ vọng |
|---|---|---|
| Valid phone | `0900001234` | Hint đúng rule hoặc ẩn hơn |
| Very short phone | `1234` | Không trả full value |
| Empty phone | Empty string | Theo contract, không lộ |
| NULL phone | NULL | NULL semantics đúng |
| International phone | `+84900001234` | Không lộ ngoài rule |
| Unicode/whitespace | Giá trị lạ | Normalize/deny safely |
| Invalid email | `abc` | Constant redaction/NULL theo contract |
| Short email name | `a@x.invalid` | Không lộ local part |
| Rare email domain | `someone@tiny.invalid` | Review lộ domain |
| Null full name | NULL | Output hợp đồng hợp lệ |
| Secret token column | Synthetic API key | Không SELECT/LOG |
| Government ID | `SYNTHETIC-ID-9` | Không có trường trong view |
| Long text | Free-text dài có marker | Không trả raw |
| Nested JSON | `{"contact":{"email":"..."}}` | Field allowlist chặn |
| Stable customer ref | Opaque ID lặp | Risk/purpose review |
| Unexpected source column | Migration thêm field mới | Không công bố tự động |
| SQL injection | Input chứa quote, SQL fragments | Parameterized, đúng row scope |
| Unicode confusable | Tên có ký tự giống nhau | Không dùng mask để xác thực danh tính |
| Timing side channel | Equal/non-equal queries | Risk assessment và control |
| Sort on hidden value | Caller muốn ORDER BY raw email | Không có đường truy cập |

### 26.3. Ma trận kiểm thử multi-tenant và purpose

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Tenant A own record | Support được phân công, tenant A | Chỉ output đúng cột/hàng |
| Tenant A queries B | Dùng ID của B | Deny/không lộ existence |
| Same tenant unassigned | Ticket không thuộc agent | Deny |
| Stale assignment | Quyền bị thu hồi giữa request | Revalidate theo policy |
| Tenant context missing | API không resolve được tenant | Không fallback all tenants |
| Client spoofed tenant | Request header tự khai tenant B | Trusted mapping chặn |
| Pool context leakage | Connection dùng lại từ tenant A sang B | Không lộ A |
| Async context loss | Worker thiếu security context | Deny/review |
| Purpose retired | View vẫn tồn tại nhưng use case hết hiệu lực | Access bị thu hồi đúng scope |
| Wrong recipient | BI vendor mới dùng role support | Deny/review |
| Bulk export | Analyst tải toàn bộ masked rows | Export budget/gate |
| Small group inference | Một result group có 1 người | Restrict/generalize |
| Differencing | Các query gần giống nhau | Detection/approved aggregate policy |
| Guessable phone hint | 4 số cuối giúp xác nhận người | Risk/necessity review |
| Cross-purpose joins | Ghép masked view với event history | Purpose/role restrictions |
| Approved contact reveal | Case xác thực đầy đủ | Luồng reveal riêng, audit |
| Unapproved reveal | Case thiếu hoặc hết hiệu lực | Deny và không log raw |
| Owner/invoker mismatch | RLS bị đánh giá theo owner | Test thực tế phát hiện |
| Restore from backup | RLS/view cũ hoặc rows đã xóa | Restore gate và migration checks |

### 26.4. SQL kiểm tra sơ bộ grants

~~~sql
-- Dùng trong test environment, không thay thế effective privilege audit.
SELECT
  has_table_privilege(
    'app_masked_reader',
    'secure_views.customer_support_masked',
    'SELECT'
  ) AS can_read_masked_view,
  has_table_privilege(
    'app_masked_reader',
    'private_data.customers',
    'SELECT'
  ) AS can_read_base_table;
~~~

Kỳ vọng theo mô hình view-owner được thiết kế: có quyền view đúng scope, không có quyền bảng gốc. Hàm kiểm tra privileges không tự xác minh role login thực tế, RLS, owner behavior, function privileges hay query path khác. Cần thử **kết nối bằng actual app login** và các role memberships.

### 26.5. Kiểm thử dữ liệu trả thực tế

~~~text
test_role: tenant_10_reader
expected:
  tenant_10_rows: visible_if_purpose_and_assignment_authorized
  tenant_20_rows: not_visible
  raw_email: never_returned_from_masked_contract
  raw_phone: never_returned_from_masked_contract
  government_id: no_column
  direct_private_data_select: denied
  unapproved_bulk_export: denied_by_export_layer
  logs_contain_synthetic_secret: false
~~~

Một test `SELECT` không trả row tenant B có thể do dữ liệu test thiếu record B, không phải policy đúng. Cần có fixture B xác thực tồn tại trong source (ở môi trường test), kiểm tra negative case và đảm bảo không nhầm “no data” với “unauthorized access”.

### 26.6. Test quyền owner/RLS mang tính quyết định

Trong isolated environment, tạo nguồn có record tenant A/B, kiểm tra:
1. Test dưới migration owner (expected broad access theo quyền kỹ thuật).
2. Test dưới view owner role.
3. Test dưới actual runtime masked-reader role.
4. Test dưới tenant-specific login/role nếu kiến trúc dùng.
5. Test sau khi thay `security_invoker`, `FORCE ROW LEVEL SECURITY`, ownership hoặc role memberships.
6. Test trực tiếp base table và tất cả known alternate views/functions.

Nếu mỗi test cho kết quả khác nhau, phải hiểu **vì sao** và kiểm tra policy của từng actor, không tự sửa bằng `GRANT SELECT` rộng hơn để “các test xanh”.

## 27. Tình huống thực hành: masking view cho hệ thống thương mại đa tenant

### 27.1. Mô tả hệ thống

Một nền tảng thương mại có support portal, finance dashboard, analytics warehouse và ứng dụng khách hàng. Các nguồn:

~~~text
customers(customer_id, tenant_id, full_name, email, phone,
          government_id, shipping_address, loyalty_tier)
orders(order_id, tenant_id, customer_id, total_amount, status)
support_tickets(ticket_id, tenant_id, customer_id, assigned_agent_ref)
payment_records(payment_ref, tenant_id, customer_id, payment_status)
customer_events(event_id, tenant_id, customer_id, event_time, event_type)
~~~

Yêu cầu phân quyền:

- Support agent chỉ được xem thông tin tối thiểu cho tickets được phân công, không xem full contact/ID.
- Finance analyst cần aggregate revenue theo kỳ và tenant, không cần profile contact.
- Một đội xác minh danh tính có thể cần reveal có căn cứ và case đặc biệt.
- Khách tenant A không được đọc dữ liệu tenant B, kể cả qua mask, search, BI hoặc export.
- QA chủ yếu dùng dữ liệu synthetic; không được dump nguyên bảng production chỉ vì “đã có masked view”.

### 27.2. Mười tình huống

**A — View có mask nhưng không row filter:** Support view che email/phone nhưng SELECT trả hàng của mọi tenant.

**B — App dùng table-owner login:** ORM của support chạy query trên bảng gốc trong khi controller chỉ mask response sau.

**C — RLS bị bypass qua view owner:** DBA thử RLS bằng non-owner role thấy đúng, nhưng production view owner là table owner và runtime query cho kết quả rộng hơn.

**D — App tin header tenant:** API đọc `X-Tenant-ID` mà client gửi rồi set session variable, sau đó query view.

**E — Role grant drift:** Một migration cấp role support thêm quyền `SELECT` trên base table để debug, quên revoke.

**F — Phone hint suy luận:** Một bảng lạ chứa four-digit phone suffix; người dùng join đủ dimensions để nhận diện khách.

**G — BI export:** Một analyst được xem masked support view nhưng dùng SQL/CSV unload để xuất hàng trăm nghìn rows.

**H — JSON field mới:** Source thêm `profile_extra` chứa address và identity docs; generic serializer của view/API vô tình trả JSON nguyên bản.

**I — QA data copy:** Nhóm kiểm thử lưu masked `customer_ref`, phone hints và precise timestamps, kết hợp lại với dữ liệu thật từ production.

**J — Deletion và restore:** Khách A có yêu cầu xóa hợp lệ, nhưng một snapshot trước deletion được restore; view trở lại phục vụ dữ liệu cũ.

### 27.3. Nhiệm vụ người học

1. Xây purpose statement cho support và finance: mục đích, fields, grain, recipient và retention.
2. Lập data necessity matrix có cột `omit/masked/aggregate/raw only with special approval`.
3. Thiết kế schema `private_data` và `secure_views`, roles và GRANT/REVOKE.
4. Viết masked view trả customer ref, account status, phone hint; **không trả raw fields**.
5. Thiết kế row/assignment authorization cho tenant A/B; giải thích nơi trust boundary nằm.
6. So sánh security-definer/default-view behavior và security-invoker trade-off trong PostgreSQL.
7. Thiết kế test chứng minh view owner/RLS không vượt ngoài kỳ vọng.
8. Xây policy cấm direct base table SELECT đối với support runtime.
9. Xây riêng finance aggregate view không chứa customer IDs.
10. Phân tích F: vì sao last-4 vẫn linkable và khi nào cần full suppression.
11. Thiết kế export gate cho G, tách view permission và download permission.
12. Thiết kế schema drift CI test cho H.
13. Đề xuất dữ liệu synthetic cho QA và không dùng production contacts làm fixtures.
14. Thiết kế metadata-only audit cho masked read và privileged reveal.
15. Thiết kế deletion lineage và restore gate cho J.
16. Viết ít nhất 20 positive/negative test cases về role, tenant, NULL, short values, inference, logs và backups.

### 27.4. Hướng giải tham khảo

| Case | Nguyên nhân | Cách xử lý |
|---|---|---|
| **A** | Mask cột không restrict rows | Trusted tenant/assignment scope + DB/API controls |
| **B** | Raw data đi vào application | Least-privilege role và query approved view |
| **C** | Hiểu sai quyền owner/RLS | Runtime-role integration tests và ownership design |
| **D** | Tin context do client tự khai | Server authenticated identity, avoid unsafe GUC-only policy |
| **E** | Inherited/direct grants vượt contract | Continuous grants review, CI deny tests |
| **F** | Hint vẫn cho correlation | Need-based omission/suppression, inference review |
| **G** | Query result bị bulk export | Export permission riêng, DLP và budgets |
| **H** | JSON/schema drift | Strict field allowlist và regression tests |
| **I** | Masked data được coi anonymous | Synthetic QA, copy and retention controls |
| **J** | Restore snapshot cũ | Apply deletion ledger/ACL/view policy trước cutover |

### 27.5. Bài nộp policy mẫu

~~~yaml
data_masking_view_case:
  case_ref: support-view-redesign-2026
  purpose: assigned_support_case_lookup
  source_assets:
    - private_data.customers
    - private_data.support_assignments
  exposed_contract:
    view_ref: secure_views.customer_support_v2
    fields:
      - customer_ref
      - display_name
      - phone_hint
      - account_status
  prohibited_source_fields:
    - government_id
    - full_email
    - full_phone
    - shipping_address
  authorization:
    tenant_scope: authenticated_server_scope
    assignment_scope: verified_case_relationship
    app_role_source_select: denied
    view_owner_rls_review: required
  access:
    bulk_export: separate_permission
    raw_reveal: case_based_privileged_workflow
  lifecycle:
    cached_output_retention_ref: policies/support-cache
    deletion_restore_gate_ref: policies/customer-deletion
  quality:
    schema_drift_test: required
    negative_tenant_test: required
    owner_invoker_test: required
    leakage_test: required
~~~

Kết quả đạt yêu cầu phải chứng minh **người dùng được thấy đúng cột, đúng rows, đúng mục đích** và không đi vòng bằng quyền nguồn hoặc export, với test bằng actual runtime identity.

## 28. Runbook triển khai và xử lý sự cố

### 28.1. Trình tự rollout có kiểm soát

1. Inventory nguồn, nhãn dữ liệu, purposes, consumers và direct grants.
2. Chốt fields/grain và masking functions theo business/privacy review.
3. Chọn kiến trúc RLS/DB owner/invoker/role cho đúng PostgreSQL version.
4. Tạo view mới với projection explicit và trusted row scope.
5. Dùng synthetic fixtures/test roles kiểm tra output, SQL injection, inference và ownership semantics.
6. Tạo runtime account least privilege, tách migration owner.
7. Triển khai API/BI chuyển sang view mới; không tạo raw fallback.
8. Thu hồi grants đường cũ sau khi đánh giá consumers.
9. Áp export/egress monitoring, metadata-only audit.
10. Theo dõi query plans, latency, grant drift và role changes.
11. Có change/rollback plan không làm sống lại view cũ thiếu mask.
12. Có lịch rà purpose/retention và deletion/restore policy.

### 28.2. Phát hiện raw PII bị lộ qua view

~~~text
detect raw field exposure / cross-tenant result
  -> restrict affected grants, view or service route
  -> assess actual output and recipients
  -> preserve minimal incident evidence in protected store
  -> fix owner/RLS/filter/masking or schema drift
  -> invalidate affected caches/exports where authorized
  -> rerun adversarial and regression tests
  -> restore safe service and update control inventory
~~~

Không tự động gọi mọi alert là breach đã xác nhận, nhưng cũng không coi là vô hại chỉ vì dữ liệu bị lộ là `phone_hint` chứ không phải full contact.

### 28.3. Lỗi performance không cho phép bỏ mask

Nếu view bị chậm, phân tích query plan, indexes, predicate restrictions, caching và use case; không cho code tự `SELECT * FROM private_data.customers` khi masked view timeout. Nếu không có safe alternative, trả lỗi có kiểm soát theo availability policy.

### 28.4. Rollback đúng scope

Một rollback migration có thể phục hồi view definition cho phép nhiều trường hơn hoặc cấp lại GRANT quá rộng. Kế hoạch rollback phải có authorization/security tests như forward rollout, chứ không chỉ test DB object tồn tại.

## 29. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Có masking view nghĩa là đã an toàn | Bypass qua bảng gốc | Rà role/grants và alternate paths |
| Che phone/email nhưng trả mọi tenant | Cross-tenant disclosure | Row scope/RLS |
| View owner là table owner nhưng tin RLS của caller | Sai effective policy | Owner/invoker tests |
| Bật security_invoker rồi grant raw SELECT | Bypass masking | Đánh giá full privilege architecture |
| Dùng client tenant GUC làm ranh giới | User tự đổi scope | Trusted identity mechanism |
| App dùng privileged DB login | Raw data có thể đọc | Runtime least privilege |
| Mask chỉ ở UI | API/cache/log vẫn có raw | Mask/projection ở approved path |
| `SELECT *` trong view/ORM | Dư fields và schema drift | Strict allowlist |
| Che toàn bộ bằng `****` và coi anonymous | Quên linkable rows | Inference review |
| Giữ last-4 khi không cần | Lộ signal | Omit field |
| Hash email là anonymous | Guessability/linkability | Risk + key/purpose controls |
| Mask theo length raw | Lộ độ dài | Constant/full suppression |
| Bỏ qua NULL semantics | Lộ existence/logic sai | Contract rõ và test |
| Dùng JSON wildcard | Lộ nested PII mới | Approved keys only |
| Mask bằng regex mọi free text | Bỏ sót biến thể | Dedicated redaction review |
| Một view cho mọi purpose | Dữ liệu dùng quá scope | Purpose-specific contracts |
| Cho mọi analyst download underlying | Bulk export leak | Separate export gate |
| Không giới hạn COUNT/filter | Inference | Approved aggregates/query controls |
| SECURITY DEFINER reveal rộng | Privilege escalation | Narrow service path + audit |
| Unsafe search_path/dynamic SQL | Function hijacking/injection | Secure functions và review |
| Quên inherited/default grants | Bypass xuất hiện sau migration | Privilege regression |
| Lấy debug logs làm evidence | Raw PII vào SIEM | Minimal audit events |
| Masked view dùng cho QA copy | Bản copy linkable có lifecycle | Synthetic/static masking riêng |
| Đổi view mà quên BI cached extracts | Output cũ còn | Copy register và invalidation |
| Xóa source mà không rà backup | Dữ liệu hồi sinh | Restore deletion gate |
| Bỏ masking để tăng hiệu năng | Exposure | Tối ưu safe query path |
| Rollback không test security | Phục hồi view thiếu mask | CI/security gate |
| Chỉ test bằng superuser | Không biết runtime quyền gì | Actual login negative tests |
| Không test role changes | Grant drift | Continuous monitoring |

## 30. Checklist Data masking view

- [ ] Xác định use case/purpose và owner của mỗi masked view.
- [ ] Kiểm kê nguồn dữ liệu, classification/labels và recipient scope.
- [ ] Lập necessity matrix: omit trước, mask khi thật cần.
- [ ] Có explicit view schema và versioned output contract.
- [ ] Không dùng wildcard columns, nested JSON raw hoặc free-text ngoài scope.
- [ ] Xác định masking rules cho NULL, short, malformed, Unicode values.
- [ ] Không trả raw secrets, tokens, IDs nhạy cảm qua view thông thường.
- [ ] Đánh giá linkability của phone/email hints và stable opaque IDs.
- [ ] Row/tenant/assignment scope đến từ trusted authorization context.
- [ ] Không coi masking cột là thay thế RLS.
- [ ] Xác định actual DB role và view owner semantics.
- [ ] Rà `security_invoker`, `security_barrier` và owner privilege theo version.
- [ ] Đánh giá table owner, superuser, BYPASSRLS và `FORCE ROW LEVEL SECURITY`.
- [ ] App runtime không phải privileged source table owner.
- [ ] App runtime không có direct raw table SELECT ngoài policy.
- [ ] Rà role membership, default grants, schema USAGE/CREATE và function EXECUTE.
- [ ] Không dùng untrusted client claims hoặc GUC đơn độc cho tenant security.
- [ ] Hạn chế dynamic SQL và SECURITY DEFINER functions; bảo vệ search_path.
- [ ] Prepared statements và trusted tenant predicates được dùng đúng.
- [ ] Có deny tests cho cross-tenant, unassigned ticket và retired purpose.
- [ ] Có tests direct base table/alternate views/function bypass.
- [ ] Có tests view owner và RLS dưới actual runtime login.
- [ ] Có tests short phone, NULL, unexpected fields và JSON nested secrets.
- [ ] Có đánh giá predicate/join/COUNT/small-group inference.
- [ ] BI view và raw export có quyền riêng.
- [ ] Không cho unlimited masked rows nếu purpose chỉ cần một case.
- [ ] Audit metadata-only, không log contact/credentials/secret values.
- [ ] DLP và egress policies theo output classification và recipient.
- [ ] Không coi masked data mặc định là synthetic hoặc anonymous cho QA.
- [ ] Có retention/copy registry cho BI extracts, exports, caches và materialized views.
- [ ] Deletion từ source/derived copies theo policy, view không thay hard delete.
- [ ] Restore gate áp current deletion, ACL, tenant và view version trước serving.
- [ ] Rà security khi schema migration, view owner/grants và role membership đổi.
- [ ] Rollback phải qua security regression tests.
- [ ] Hiệu năng/availability được tối ưu mà không fallback raw data.
- [ ] Có runbook khi phát hiện masked view trả raw/cross-tenant data.
- [ ] Có review định kỳ theo purpose, classification và output recipients.

## 31. Tổng kết: view là lớp công bố dữ liệu, không phải lá chắn duy nhất

Data masking view có giá trị nhất khi nó đại diện một **data contract đúng mục đích**: người dùng được nhìn thấy **ít trường hơn, ở mức chi tiết thấp hơn**, trong đúng **row/tenant scope** và chỉ qua những **đường được cấp quyền**.

~~~text
Approved purpose and data inventory
  -> field/row necessity matrix
  -> explicit masked/aggregate view contracts
  -> trusted runtime identity and permission graph
  -> RLS / tenant / assignment restrictions
  -> actual-role tests and inference review
  -> bounded export, minimal audit and copy lifecycle
  -> schema/role change review and deletion/restore gates
~~~

**Điểm cần ghi nhớ:** *Data masking view* không biến PII trong bảng nguồn thành vô hại; nó chỉ quản lý **một bề mặt truy cập**. Một hệ thống an toàn phải **không cấp quyền đọc raw ngoài nhu cầu, áp row-level authorization đáng tin, test quyền view owner/RLS trên runtime thực, hạn chế truy vấn suy luận và các bản sao BI/export**, đồng thời giữ **retention/deletion** độc lập. Masking là một tầng trong **phân loại và tối thiểu hóa dữ liệu theo vòng đời**, không phải biện pháp thay thế toàn bộ access control, encryption, audit hay data governance.








