# Row-level security: kiểm soát quyền truy cập đến từng hàng dữ liệu

Trong ứng dụng SaaS đa tenant, Lan làm việc tại tenant `T1` và Bình thuộc tenant `T2`. Cả hai cùng dùng API `GET /documents/:id` và cùng truy cập một bảng `documents`. Nếu backend chạy câu SQL `SELECT * FROM documents WHERE id = :id` mà quên điều kiện tenant, một người biết ID của tài liệu thuộc tenant khác có thể nhận dữ liệu không được phép, dù giao diện không hề hiển thị tài liệu ấy.

**Row-level security (RLS)** bổ sung một ranh giới tại **hệ quản trị cơ sở dữ liệu**: các hàng có thể đọc, sửa hoặc xóa được lọc theo **policy áp cho vai trò database và ngữ cảnh thực thi**. Trong PostgreSQL, RLS có thể thêm điều kiện lên `SELECT`, `UPDATE`, `DELETE` và điều kiện chấp nhận **hàng mới** của `INSERT/UPDATE`. Nhờ đó, một truy vấn nghiệp vụ quên `WHERE tenant_id = ...` vẫn có thể bị DB chặn truy cập chéo tenant — **nếu vai trò truy vấn thực sự chịu RLS và policy/ngữ cảnh đã được cấu hình đúng**.

RLS không phải hệ thống tự động nhận biết user SaaS nào đang gọi. Nếu mọi request dùng chung database role `app_api`, DB chỉ biết `app_api` trừ khi ứng dụng có cơ chế truyền ngữ cảnh principal/tenant đáng tin cậy. Chính **sự kết hợp** giữa authentication, authorization tại server và RLS mới tạo được lớp phòng vệ nhiều tầng.

Bài **Row-level security** nằm trong chương **Data access** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Mục tiêu của module là nắm nền tảng phân quyền theo **chủ thể, hành động, tài nguyên và ngữ cảnh**, phân biệt xác thực với cấp quyền, thực hành RBAC, ABAC, quyền theo đối tượng và tenant, thực thi tại server, quản lý policy, kiểm toán và kiểm thử lỗ hổng truy cập. Ta sẽ dùng PostgreSQL để minh họa cụ thể, đồng thời rút ra nguyên tắc áp dụng cho các hệ thống có khả năng lọc truy cập từng hàng.

> **Nguyên tắc:** **RLS là một lớp thực thi authorization gần dữ liệu, không phải “lá bùa” thay thế PEP/PDP ở ứng dụng.** Muốn an toàn phải thiết kế đúng policy, DB role không bypass RLS, ngữ cảnh tenant/subject không bị giả mạo, truy vấn/transaction không rò state giữa request và các action nhạy cảm vẫn được kiểm tra ở server.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **RLS**, sự khác nhau giữa quyền truy cập bảng/cột và quyền truy cập **hàng**, và khi nào RLS giúp ngăn lỗi BOLA/IDOR hoặc cross-tenant.
2. Diễn giải `USING` và `WITH CHECK` trong PostgreSQL cho `SELECT`, `INSERT`, `UPDATE` và `DELETE`.
3. Thiết kế policy dựa trên **tenant**, **subject**, owner, membership và ngữ cảnh có integrity, đồng thời phân biệt **permissive** với **restrictive policy**.
4. Cấu hình **database role có đặc quyền tối thiểu**, `ENABLE/FORCE ROW LEVEL SECURITY`, transaction-scoped context và connection pooling.
5. Viết mẫu SQL và TypeScript kết hợp **server-side PEP**, RBAC/ABAC, field-level restriction và query RLS.
6. Nhận diện các đường bypass như table owner, superuser, `BYPASSRLS`, view/`SECURITY DEFINER` và service account có quyền cao.
7. Kiểm thử nhiều tenant, nhiều role, `WITH CHECK`, lộ dữ liệu qua count/error, revoke, race, cache và các đường truy cập không đi qua RLS.

## 2. RLS nằm ở đâu trong mô hình authorization?

Một yêu cầu cấp quyền có thể được biểu diễn:

```text
subject  = Lan (user đã xác thực)
action   = document:read
resource = D42 (row trong documents)
context  = tenant T1, session, membership, classification, trạng thái

PDP ứng dụng -> Lan có quyền đọc D42 không?
PEP server -> chặn hoặc chuyển đến data-access layer đúng action
RLS tại DB -> database role này được nhìn thấy hàng D42 không?
```

### 2.1. Ba mức quyền thường gặp

| Mức | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Table-level** | DB role có được đọc bảng `documents` không? | `GRANT SELECT ON documents TO app_api` |
| **Column-level** | DB role có được đọc/sửa cột `secret_note` hay `tenant_id` không? | `GRANT UPDATE (title, body)`, không cho sửa `tenant_id` |
| **Row-level** | DB role được nhìn thấy hoặc sửa **hàng nào**? | Tenant T1 không được thấy row thuộc T2 |

Các lớp này **bổ sung**, không thay thế nhau. Một policy RLS `USING (tenant_id = T1)` có thể cho phép nhìn thấy hàng T1, nhưng **không tự lọc cột** `bank_account` hoặc `internal_secret`. Ngược lại, cột có thể được grant đọc nhưng row RLS không visible thì vẫn không trả về row ấy.

### 2.2. RLS hỗ trợ RBAC và ABAC ra sao?

- **RBAC** tại DB có thể dùng database role hoặc role/membership ứng dụng để cho nhóm actor thực hiện một loại thao tác.
- **ABAC** dùng thuộc tính hàng/ngữ cảnh như `tenant_id`, `owner_id`, `classification`, `status`, `department` hoặc trạng thái một grant.
- **Object-level permission** có thể dựa trên owner hoặc bảng share/ACL cho từng row.
- **Deny by default**: bảng có RLS bật nhưng không có policy permit áp dụng cho một operation/role thường không cho hàng đó được sử dụng.

Một role `tenant_admin` ở tầng ứng dụng **không tự tương đương** role PostgreSQL `postgres`; nếu ánh xạ như vậy, hệ thống có thể vô tình bỏ qua RLS.

### 2.3. Luồng tổng quát

```mermaid
flowchart TD
  A[Browser hoặc API client] --> B[Authentication: principal thật]
  B --> C[PEP service: action, tenant, object, field]
  D[PIP: membership, ACL, resource attributes] --> C
  E[PAP: versioned authorization policy] --> C
  C -->|DENY / lỗi| X[Không thực thi]
  C -->|PERMIT| T[Transaction DB: context được xác minh]
  T --> R[PostgreSQL role app_api + RLS]
  R --> P{Row policies cho operation}
  P -->|Không khớp| X
  P -->|Khớp| Q[Query/conditional write trong scope]
  Q --> L[Result field-filtered và audit]
```

**Điểm cốt lõi:** nếu query dùng database role không chịu RLS, ranh giới màu “RLS” trong sơ đồ không tồn tại. Nếu context do client tự gán, policy RLS có thể lọc theo **tenant do kẻ tấn công chọn** và mất giá trị.

## 3. PostgreSQL RLS hoạt động như thế nào?

PostgreSQL áp policy ở mức row khi `ALTER TABLE ... ENABLE ROW LEVEL SECURITY` và role truy vấn **không thuộc ngoại lệ bypass**. Policy có thể định nghĩa cho `SELECT`, `INSERT`, `UPDATE`, `DELETE` hoặc `ALL`, có danh sách DB role được áp dụng.

### 3.1. `USING`: hàng nào được nhìn thấy hoặc chọn để thao tác?

`USING (<biểu thức boolean>)` quyết định **hàng hiện có** nào đủ điều kiện cho operation:

- `SELECT`: hàng trả về phải đạt policy.
- `UPDATE`: hàng cũ được phép cập nhật phải đạt điều kiện.
- `DELETE`: hàng cũ được phép xóa phải đạt điều kiện.

Ví dụ:

```sql
CREATE POLICY document_tenant_read
ON app.documents
FOR SELECT
TO app_api
USING (tenant_id = app.current_tenant_id());
```

Nếu request được ràng buộc vào tenant T1 và role chịu RLS, `SELECT * FROM app.documents` chỉ có thể trả các hàng thỏa tenant T1. Policy không tự quyết định user trong T1 có quyền xem **mọi** tài liệu private hay không nếu chưa bổ sung owner/ACL.

### 3.2. `WITH CHECK`: hàng được ghi **sau** thao tác có hợp lệ không?

`WITH CHECK (<biểu thức boolean>)` kiểm tra giá trị **hàng mới** của `INSERT` và `UPDATE`. Đây là cơ chế quan trọng để ngăn tạo/chuyển hàng sang tenant khác:

```sql
CREATE POLICY document_tenant_insert
ON app.documents
FOR INSERT
TO app_api
WITH CHECK (tenant_id = app.current_tenant_id());
```

Nếu context là T1, một `INSERT` với `tenant_id=T2` **bị từ chối**, kể cả actor gửi được request tạo document.

Đối với `UPDATE`, cần hiểu cả hai thời điểm:

```text
USING:
  Hàng CŨ có được chọn để update không?

WITH CHECK:
  Hàng MỚI sau update có còn đáp ứng policy không?
```

Chỉ kiểm tra hàng cũ mà không bảo vệ hàng mới có thể để một thao tác thay đổi tenant/owner/scope sai chính sách. PostgreSQL có quy tắc mặc định cho `WITH CHECK` trong một số policy khi không khai báo; **nên viết tường minh** cho policy update/insert để reviewer dễ xác minh.

### 3.3. Bảng hành vi

| SQL command | Điều kiện thường dùng | Nếu không đạt |
| --- | --- | --- |
| `SELECT` | `USING` trên từng hàng hiện có | Hàng không xuất hiện trong kết quả |
| `INSERT` | `WITH CHECK` trên hàng muốn tạo | Lệnh insert bị lỗi RLS/không commit |
| `UPDATE` | `USING` trên hàng cũ và `WITH CHECK` trên hàng mới | Hàng cũ không được chọn, hoặc update bị chặn khi row mới sai |
| `DELETE` | `USING` trên hàng muốn xóa | Hàng không được chọn để xóa |

**Cẩn thận với status HTTP:** nếu RLS che row khỏi `SELECT`, API có thể trả `404` thay vì `403` để hạn chế lộ sự tồn tại. Nhưng `UPDATE 0` không chứng minh row không tồn tại: có thể do RLS, version, trạng thái hoặc WHERE khác. Không leak thông tin qua thông báo lỗi chi tiết cho client.

### 3.4. Bật và ép RLS

```sql
ALTER TABLE app.documents ENABLE ROW LEVEL SECURITY;

-- Chủ sở hữu bảng mặc định thường bypass RLS.
-- FORCE yêu cầu owner chịu RLS đối với bảng này.
ALTER TABLE app.documents FORCE ROW LEVEL SECURITY;
```

Trong PostgreSQL, **superuser** và database role mang thuộc tính **`BYPASSRLS`** có thể vượt RLS. Table owner thường cũng bypass trừ khi `FORCE ROW LEVEL SECURITY`. `FORCE` **không** bắt superuser hoặc `BYPASSRLS` chịu policy.

Một API thường nên truy vấn bằng database role **không sở hữu bảng, không phải superuser và không có BYPASSRLS**; hãy kiểm chứng hiệu lực bằng test thực, đừng chỉ nhìn SQL DDL.

### 3.5. Permissive policy và restrictive policy

PostgreSQL có hai cách kết hợp:

- **Permissive** (mặc định): nhiều policy áp dụng cùng operation có thể được kết hợp bằng logic **OR**.
- **Restrictive**: điều kiện restrictive kết hợp với các policy áp dụng bằng logic **AND**.

```text
Đối với các policy cùng áp dụng:
ALLOW row nếu
  (ít nhất một permissive policy cho phép)
  AND (mọi restrictive policy phù hợp đều đạt)
```

Phải có một policy permissive phù hợp để row được cấp quyền; **chỉ restrictive policies không tự cấp quyền**. Một policy permissive thêm để “chữa lỗi không thấy dữ liệu” có thể mở quá rộng nếu không gắn ranh giới tenant.

Ví dụ:

```sql
-- Giả sử đã có permissive read policy cấp cho đúng user.
-- Restrictive guard bổ sung điều kiện cứng về tenant.
CREATE POLICY hard_tenant_guard
ON app.documents
AS RESTRICTIVE
FOR ALL
TO app_api
USING (tenant_id = app.current_tenant_id())
WITH CHECK (tenant_id = app.current_tenant_id());
```

**Lưu ý:** phân tích tổ hợp `SELECT`, `INSERT`, `UPDATE`, `DELETE` **riêng**. Một permissive policy cấp `SELECT` không tự cấp `UPDATE`. Với schema sau, ta sẽ viết policy cụ thể thay vì chỉ dựa vào một “global admin flag”.

## 4. Ví dụ xuyên suốt: tài liệu đa tenant

Giả sử hệ thống có:

| Subject | Tenant membership | Quan hệ với document | Yêu cầu |
| --- | --- | --- | --- |
| **Lan** | Active trong T1; role `editor` | Owner `D42` | Đọc/sửa D42 |
| **An** | Active trong T1; role `viewer` | Không phải owner D42 | Đọc document public-to-tenant; không sửa D42 |
| **Bình** | Active trong T2; role `editor` | Owner `D99` | Không được đọc/sửa D42 của T1 |
| **Support operator** | Role vận hành nền tảng | Không có membership T1 mặc định | Không được bypass tenant bằng platform role |

Tài liệu có trường:

```text
documents:
  id             UUID
  tenant_id      UUID
  owner_id       UUID
  title          TEXT
  body           TEXT
  visibility     private | tenant
  status         draft | published | archived
  locked         BOOLEAN
  version        BIGINT
```

Trong minh họa, các ID `T1`/`T2` và `D42`/`D99` là **nhãn dễ đọc**, còn SQL dùng UUID thật. Resource ID là dữ liệu để tra cứu, **không phải bằng chứng ownership**.

### 4.1. Các bất biến bảo mật

1. User không thuộc tenant T1 không thể đọc, sửa, tạo hoặc xóa hàng T1.
2. User trong T1 chỉ đọc hàng được policy cho phép: owner hoặc tài liệu `visibility=tenant`; tài liệu private không thuộc quyền thì bị chặn.
3. User chỉ cập nhật tài liệu khi đồng thời là owner, có role editor hiện hành, tài liệu `draft` và không bị khóa.
4. Client không được tự chuyển `tenant_id`, `owner_id` hoặc các trường nhạy cảm qua endpoint sửa title/body.
5. Server giữ quyền quyết định các action khác như `document:share`, `document:delete`, `document:export`, field-sensitive read và approve workflow.
6. Event, job, export, view và bảng dẫn xuất không được tự dùng quyền cao để vượt scope.

### 4.2. Schema dữ liệu ví dụ

```sql
CREATE SCHEMA IF NOT EXISTS app;

CREATE TABLE app.documents (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  owner_id UUID NOT NULL,
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  visibility TEXT NOT NULL
    CHECK (visibility IN ('private', 'tenant')),
  status TEXT NOT NULL
    CHECK (status IN ('draft', 'published', 'archived')),
  locked BOOLEAN NOT NULL DEFAULT FALSE,
  version BIGINT NOT NULL DEFAULT 1,
  CHECK (version > 0)
);

CREATE INDEX documents_by_tenant_id
  ON app.documents (tenant_id, id);

CREATE INDEX documents_by_tenant_owner
  ON app.documents (tenant_id, owner_id);
```

**Schema chỉ minh họa.** Production cần thiết kế foreign key tenant/owner phù hợp, trạng thái membership, bảo vệ tính toàn vẹn giữa resource và user, audit/version, retention và phân loại dữ liệu. **RLS không thay thế ràng buộc toàn vẹn** hoặc nghiệp vụ tại service.

## 5. Thiết kế policy RLS theo tenant và owner

Mục tiêu ở ví dụ này là **DB enforce tenant và quyền object cơ bản**, trong khi **PEP nghiệp vụ còn kiểm tra role editor, action, field và điều kiện bổ sung**. Không dùng role database `app_api` để suy rằng user cuối đã là editor.

### 5.1. Vai trò database có quyền tối thiểu

```sql
-- Chạy dưới tài khoản migration/DBA được kiểm soát; KHÔNG chạy
-- các lệnh quản lý role này bằng credential API hàng ngày.
CREATE ROLE app_api LOGIN
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

-- app_api không được là owner bảng app.documents.
-- Owner bảng và vai trò migration phải tách khỏi ứng dụng runtime.
REVOKE ALL ON app.documents FROM PUBLIC;
GRANT USAGE ON SCHEMA app TO app_api;
GRANT SELECT ON app.documents TO app_api;

-- API minh họa chỉ được sửa title/body và tăng version.
-- Không cấp quyền UPDATE trực tiếp tenant_id, owner_id, visibility,
-- status hoặc locked cho role runtime.
GRANT UPDATE (title, body, version) ON app.documents TO app_api;
```

Không cấp `DELETE`, `TRUNCATE`, `ALTER TABLE`, `CREATE POLICY` hoặc khả năng sửa schema cho runtime role. Nếu sản phẩm cần tạo document, hãy định nghĩa luồng `INSERT` riêng với `WITH CHECK` và quyền insert tối thiểu; đừng mở `GRANT ALL` chỉ để sửa lỗi 403.

**Chi tiết bảo mật:** quyền cập nhật `version` ở DB role là quyền thực tế; service phải sử dụng SQL cố định, parameterized và kiểm tra concurrency. Một bug SQL injection cho phép gọi SQL tùy ý có thể lợi dụng mọi quyền đang GRANT cho `app_api`. RLS không chống hoàn toàn SQL injection; việc truyền custom session variable cũng không an toàn trước SQL injection tùy ý.

### 5.2. Tạo hàm đọc context với mặc định chặn

Ví dụ sử dụng hai biến PostgreSQL dành cho request:

```sql
CREATE FUNCTION app.current_tenant_id()
RETURNS UUID
LANGUAGE sql STABLE
SET search_path = pg_catalog
AS $$
  SELECT NULLIF(current_setting('app.tenant_id', true), '')::uuid;
$$;

CREATE FUNCTION app.current_subject_id()
RETURNS UUID
LANGUAGE sql STABLE
SET search_path = pg_catalog
AS $$
  SELECT NULLIF(current_setting('app.subject_id', true), '')::uuid;
$$;
```

Nếu biến chưa được đặt, hàm trả `NULL` (hoặc báo lỗi nếu giá trị không phải UUID). Với phép so sánh `tenant_id = NULL`, kết quả **không phải TRUE**, nên row không được permit; dữ liệu lạ/bị lỗi cần được xử lý **fail closed**. Đừng dùng fallback như `COALESCE(current_tenant_id(), tenant_id)` — điều đó sẽ biến thiếu context thành “mọi hàng đều hợp lệ”.

Hàm mặc định là **SECURITY INVOKER**; không thêm `SECURITY DEFINER` không cần thiết. Việc đọc GUC không tự tạo trust boundary: một vai trò DB có thể thay giá trị biến tùy chỉnh `app.tenant_id` nếu có khả năng chạy SQL tùy ý. **Chính API có nhiệm vụ xác minh actor/tenant, ngăn SQL injection và kiểm soát mọi SQL statement**.

### 5.3. Bật RLS và định nghĩa tenant guard

```sql
ALTER TABLE app.documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.documents FORCE ROW LEVEL SECURITY;

-- Điều kiện bắt buộc: ngay cả nếu sau này có thêm một policy
-- permissive khác, không được nới sang tenant của người khác.
CREATE POLICY documents_tenant_guard
ON app.documents
AS RESTRICTIVE
FOR ALL
TO app_api
USING (tenant_id = app.current_tenant_id())
WITH CHECK (tenant_id = app.current_tenant_id());
```

Đây là **restrictive policy**, chưa tự cấp quyền đọc/sửa. Nếu chỉ có policy này, đối với `app_api` sẽ không có permissive policy phù hợp, do đó không nên kỳ vọng nhận được hàng.

**Quan trọng:** các DB role khác nhau có thể có policy khác nhau; các operation cần được xét riêng. Trong thiết kế nhiều role, kiểm tra role membership PostgreSQL và policies thực sự áp vào role truy vấn, không suy ra từ tên bảng.

### 5.4. Cho phép đọc owner hoặc tài liệu hiện thị trong tenant

```sql
CREATE POLICY documents_select
ON app.documents
AS PERMISSIVE
FOR SELECT
TO app_api
USING (
  tenant_id = app.current_tenant_id()
  AND (
    owner_id = app.current_subject_id()
    OR visibility = 'tenant'
  )
);
```

Với context Lan/T1:

- Document D42 có `tenant_id=T1`, `owner_id=Lan` → có thể visible.
- Document của An ở T1 có `visibility=tenant` → có thể visible theo policy ví dụ.
- Document private của An ở T1 → không visible.
- Document bất kỳ thuộc T2 → không visible dù visibility là `tenant`.

Policy này **không** tra tenant membership trực tiếp từ database; nó tin request context đã được PEP xác minh trước đó. Trong hệ thống thực, **một user không còn là member T1 phải bị chặn tại API**, kể cả context cũ vẫn ghi `T1`. Để tăng defense in depth có thể thêm điều kiện membership từ DB, nhưng phải thiết kế quyền đọc bảng membership và tránh vòng lặp policy (xem mục nâng cao).

### 5.5. Chỉ cho owner cập nhật tài liệu draft chưa khóa

```sql
CREATE POLICY documents_update
ON app.documents
AS PERMISSIVE
FOR UPDATE
TO app_api
USING (
  tenant_id = app.current_tenant_id()
  AND owner_id = app.current_subject_id()
  AND status = 'draft'
  AND locked = FALSE
)
WITH CHECK (
  tenant_id = app.current_tenant_id()
  AND owner_id = app.current_subject_id()
  AND status = 'draft'
  AND locked = FALSE
);
```

**USING** chặn cập nhật một hàng T2 hoặc hàng không thuộc owner. **WITH CHECK** chặn hàng mới vi phạm tenant/owner/status/lock. Thêm quyền cột ở mục 5.1 còn chặn việc `app_api` trực tiếp đổi `tenant_id`, `owner_id` hoặc trạng thái từ endpoint này.

Giới hạn của ví dụ: người dùng là owner vẫn **chưa chắc có role editor hiện hành**. PEP/service phải kiểm tra role editor trước khi cập nhật. Nếu cần enforcement tại DB mạnh hơn, có thể mã hóa điều kiện membership/permission qua nguồn đáng tin, nhưng phải giải quyết access tới membership và revocation nhất quán, **không tự tin vào một claim trong request body**.

### 5.6. Không tạo policy cho delete/insert nghĩa là gì?

Trong ví dụ, runtime role **không được GRANT DELETE hay INSERT**, đồng thời không có permissive policy tương ứng. Một `DELETE FROM app.documents` hoặc `INSERT` do `app_api` thử thực hiện sẽ không được phép theo quyền SQL/RLS thích hợp. Nếu API cần một workflow xóa/khôi phục, hãy định nghĩa permission, policy, audit và transaction **riêng**, không mượn quyền `document:update`.

**Sai lầm thường gặp:**

```sql
-- SAI: policy mở toàn bộ hàng vì "app đã kiểm tra rồi".
CREATE POLICY unsafe_allow_all
ON app.documents
FOR ALL
TO app_api
USING (true)
WITH CHECK (true);
```

Trong một cấu hình chỉ có policy permissive, `USING (true)` là **cho phép mọi row phù hợp với GRANT**, không phải “chờ API tự kiểm tra”. Nếu thêm policy permissive rộng này vào bảng không có restrictive tenant guard, nó có thể phá toàn bộ ranh giới tenant. Ví dụ trên **không được áp vào production**.

## 6. Truyền context request vào PostgreSQL an toàn

### 6.1. Ngữ cảnh phải xuất phát từ server đã xác minh

Một request có thể chọn `tenantId=T1` qua URL, nhưng **không được** chọn tenant bằng cách tự viết:

```http
X-Tenant-Id: T2
X-User-Id: usr_admin
X-Is-Admin: true
```

Server cần:

1. Xác thực principal/session/access token.
2. Xác minh principal active và có membership/permission phù hợp tại tenant được yêu cầu.
3. Xác định **action** cố định từ route/service method.
4. Đọc/mở resource theo tenant scope phù hợp và kiểm tra object policy.
5. Chỉ sau đó truyền `tenantId` và `subjectId` **đã xác minh** vào database transaction.

Một client có thể yêu cầu đổi tenant, nhưng server phải xác minh lại membership và token/tenant binding theo policy. Nếu membership của Lan ở T1 bị revoke, **không được** đặt context T1 cho query nhạy cảm chỉ vì Lan còn biết ID tenant.

### 6.2. Dùng transaction-scoped settings, không đặt context toàn phiên tùy tiện

Khi dùng connection pool, **session-level `SET app.tenant_id=...` có thể tồn tại trên connection sau khi request kết thúc**, khiến request kế tiếp nhận nhầm tenant. Thay vào đó, đặt context qua `SET LOCAL` hoặc `set_config(..., true)` trong **transaction hiện hành**.

```sql
BEGIN;

-- Hai UUID được server xác minh từ authn + tenant membership.
SELECT
  set_config('app.tenant_id', :verified_tenant_uuid, true),
  set_config('app.subject_id', :verified_subject_uuid, true);

-- Query với database role chịu RLS.
SELECT id, title, body, version
FROM app.documents
WHERE id = :document_uuid;

COMMIT;
```

Tham số `true` của `set_config` đặt giá trị **local trong transaction**, không phải session lâu dài. Sau `COMMIT/ROLLBACK` giá trị local không còn áp dụng cho transaction kế tiếp. Nếu xảy ra lỗi, phải rollback và **trả connection về pool trong finally**, tránh transaction mở lâu hoặc query ngoài scope.

**Không chạy `SET LOCAL` trên một connection rồi thực hiện SQL trên connection khác**; với pool hoặc transaction pooling, cả việc set context và query phải sử dụng **cùng transaction/connection logic**.

### 6.3. TypeScript wrapper cho transaction có RLS context

```ts
// Pseudocode TypeScript với pg, không chạy độc lập.
import type { Pool, PoolClient } from "pg";

type VerifiedRequestScope = Readonly<{
  actorId: string;    // UUID từ identity service đã xác minh.
  tenantId: string;   // UUID đã xác minh membership/token binding.
}>;

async function inRlsTransaction<T>(
  pool: Pool,
  verified: VerifiedRequestScope,
  work: (client: PoolClient) => Promise<T>,
): Promise<T> {
  // verifyScope() phải lấy thông tin từ nguồn đáng tin cậy,
  // không tự tạo VerifiedRequestScope từ req.body.
  const client = await pool.connect();
  try {
    await client.query("BEGIN");
    await client.query(
      "SELECT set_config('app.tenant_id', $1, true), " +
      "set_config('app.subject_id', $2, true)",
      [verified.tenantId, verified.actorId],
    );

    const result = await work(client);
    await client.query("COMMIT");
    return result;
  } catch (error) {
    try {
      await client.query("ROLLBACK");
    } catch (rollbackError) {
      reportRollbackFailure(rollbackError);
    }
    throw error;
  } finally {
    client.release();
  }
}
```

Hàm trên **giả định** pool kết nối bằng role `app_api` không bypass RLS và các UUID đã qua validation. `reportRollbackFailure` là hàm minh họa. Với một transaction chứa nhiều operation, **mọi truy vấn phải đi qua đúng client đã đặt context**, không gọi `pool.query()` ở giữa transaction rồi để một kết nối khác chạy query không scope.

### 6.4. Cảnh báo: custom GUC không phải một credential có chữ ký

Đây là một giới hạn rất quan trọng:

```sql
-- Đoạn này minh họa điều không được cho attacker thực hiện.
SELECT set_config('app.tenant_id', 'some-other-tenant-uuid', true);
```

PostgreSQL custom settings không tự xác minh rằng user SaaS được cấp tenant ấy. Nếu SQL injection cho phép kẻ tấn công gọi `set_config` hoặc chạy SQL tùy ý dưới cùng DB role, họ có thể đổi context, và các policy phụ thuộc context có thể bị vượt. Không khẳng định RLS với GUC tự chặn mọi SQL injection.

Các biện pháp giảm rủi ro gồm:

- **Parameterized queries**, không nối SQL từ ID, filter, order hoặc client fragments không tin cậy.
- Không lộ API cho phép người dùng chạy SQL tùy ý dưới `app_api`.
- Role DB có quyền tối thiểu; hạn chế raw SQL/debug console, function và quyền schema.
- Dùng data-access layer chuẩn hóa, kiểm thử tenant context trên mọi entry point.
- Với rủi ro cao, cân nhắc **DB role per tenant/principal**, isolation vật lý hoặc cơ chế xác minh context bằng nguồn mà caller tùy ý không sửa được.
- Kiểm soát connection pool, statement caching và cách chạy trusted functions.

RLS ở đây là **defense in depth** cho lỗi quên tenant predicate, không phải thay thế việc ngăn mã độc/SQL injection thực thi với quyền DB ứng dụng.

### 6.5. Transaction pooling và truy vấn ngoài transaction

Nếu dùng PgBouncer ở chế độ transaction pooling, **session state không bảo đảm nằm trên cùng backend connection giữa các transaction**. Không đặt tenant context bằng session `SET` ở một request rồi dựa vào nó ở request kế tiếp. Dùng `BEGIN` + `set_config(..., true)` + các truy vấn trong cùng transaction; kiểm thử kỹ với driver/ORM và pool thực.

Một query chạy ngoài transaction sau khi context local đã hết hiệu lực có thể **không thấy hàng nào hoặc lỗi fail closed**, thay vì âm thầm lấy lại context request trước. Đó là hành vi đáng mong muốn hơn rò tenant. Đừng “sửa” bằng cách bỏ RLS hoặc đặt default tenant toàn cục.

## 7. Kết hợp RLS với PEP tại API/service

RLS có thể chặn những hàng vượt tenant và owner, nhưng **không biết đầy đủ ý nghĩa business** của `PATCH /tenants/T1/documents/D42/rename`. Chẳng hạn thao tác đổi tiêu đề có thể cần role editor, tài liệu chưa archived, một số hạn mức, MFA mới hoặc approval — đây là phần PEP/PDP ứng dụng phải kiểm tra.

### 7.1. Action theo route, không theo dữ liệu tự khai

| Endpoint | Action ở server | RLS hỗ trợ | PEP nghiệp vụ phải bổ sung |
| --- | --- | --- | --- |
| `GET /tenants/:t/documents/:id` | `document:read` | Hàng visible theo tenant/owner | Membership active, field policy, classification |
| `PATCH /tenants/:t/documents/:id/rename` | `document:update-title` | Chặn update sai tenant/owner/status | Role editor, kiểm tra input, version, revoke |
| `POST /tenants/:t/documents` | `document:create` | `WITH CHECK` bảo vệ hàng mới | Quyền create, quota, owner/tenant từ server |
| `DELETE /tenants/:t/documents/:id` | `document:delete` | `USING` có thể giới hạn hàng bị xóa | Role/action, object state, audit, approval |
| `GET /tenants/:t/documents/export` | `document:export` | Lọc row theo tenant | Export permission, data classification, artifact lifetime |
| `POST /tenants/:t/documents/:id/share` | `document:share` | Không đủ nếu ACL ở bảng khác | Share permission/ACL transaction/SoD |

Một endpoint mới không có action mapping hoặc policy rõ phải **deny by default**; không cho quyền `document:read` tự mở quyền `document:export`.

### 7.2. Quyết định RBAC/ABAC trước khi ghi

Một hàm authorization thuần (PDP nhỏ) cho thao tác đổi tiêu đề:

```ts
type Role = "viewer" | "editor" | "tenant_admin";

type VerifiedActor = Readonly<{
  id: string;     // UUID nhận từ authentication và IAM
  active: boolean;
  authenticated: boolean;
}>;

type CurrentMembership = Readonly<{
  tenantId: string;
  subjectId: string;
  roles: readonly Role[];
  active: boolean;
  version: number;
}>;

type DocumentRow = Readonly<{
  id: string;
  tenant_id: string;
  owner_id: string;
  status: "draft" | "published" | "archived";
  locked: boolean;
  version: number;
}>;

type Decision =
  | { effect: "PERMIT"; action: "document:update-title" }
  | { effect: "DENY"; reason: string };

function authorizeTitleUpdate(
  actor: VerifiedActor | null,
  membership: CurrentMembership | null,
  document: DocumentRow | null,
  tenantId: string,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!actor?.authenticated || !actor.active) {
    return deny("INVALID_ACTOR");
  }
  if (!membership?.active ||
      membership.subjectId !== actor.id ||
      membership.tenantId !== tenantId ||
      !membership.roles.includes("editor")) {
    return deny("ROLE_OR_MEMBERSHIP_INVALID");
  }
  if (!document || document.tenant_id !== tenantId ||
      document.owner_id !== actor.id) {
    return deny("RESOURCE_OUTSIDE_SCOPE");
  }
  if (document.status !== "draft" || document.locked) {
    return deny("DOCUMENT_NOT_EDITABLE");
  }
  return { effect: "PERMIT", action: "document:update-title" };
}
```

Đây là **policy ví dụ**: hệ thống khác có thể cho collaborator editor sửa title thay owner. Quan trọng là logic được quyết định **tại server**, không tin `req.body.role`, `req.body.ownerId` hay danh sách quyền hiển thị trên frontend.

### 7.3. HTTP handler phải thực thi đúng transaction và row scope

```ts
// Pseudocode Express-like; các hàm identity/policy/repository
// và audit là phần tích hợp mà ứng dụng phải triển khai.
app.patch(
  "/tenants/:tenantId/documents/:id/rename",
  requireVerifiedSession,
  async (req, res) => {
    try {
      const actor = await identity.currentActor(req.auth);
      if (!actor?.authenticated || !actor.active) return res.sendStatus(401);

      const tenantId = parseUuid(req.params.tenantId);
      const documentId = parseUuid(req.params.id);
      const newTitle = parseStrictRenameBody(req.body).title;
      const expectedVersion = parseIfMatchVersion(req.headers["if-match"]);
      if (expectedVersion === null) return res.sendStatus(400);

      // PIP xác minh membership hiện hành từ nguồn đáng tin,
      // không lấy tenantId như quyền từ path/body.
      const membership = await membershipPip.currentFor(
        actor.id, tenantId
      );
      if (!membership?.active ||
          !membership.roles.includes("editor")) {
        return res.sendStatus(403);
      }

      const result = await inRlsTransaction(
        pool,
        { actorId: actor.id, tenantId },
        async (db) => {
          const loaded = await db.query<DocumentRow>(
            "SELECT id, tenant_id, owner_id, status, locked, version " +
            "FROM app.documents WHERE id = $1",
            [documentId],
          );
          const doc = loaded.rows[0] ?? null;
          const decision = authorizeTitleUpdate(
            actor, membership, doc, tenantId
          );
          if (decision.effect !== "PERMIT") {
            return { outcome: "DENY" as const, decision };
          }

          // UPDATE vẫn bị RLS + WHERE + optimistic version chặn.
          const updated = await db.query(
            "UPDATE app.documents " +
            "SET title = $1, version = version + 1 " +
            "WHERE id = $2 AND tenant_id = app.current_tenant_id() " +
            "AND owner_id = app.current_subject_id() " +
            "AND status = 'draft' AND locked = FALSE AND version = $3 " +
            "RETURNING id, version",
            [newTitle, documentId, expectedVersion],
          );
          if (updated.rowCount !== 1) {
            return { outcome: "CONFLICT" as const };
          }
          await auditOutbox.addWithinTransaction(db, {
            actorId: actor.id, tenantId, documentId,
            action: "document:update-title",
            result: "COMMITTED",
          });
          return { outcome: "UPDATED" as const };
        },
      );
      if (result.outcome === "DENY") return res.sendStatus(403);
      if (result.outcome === "CONFLICT") return res.sendStatus(409);
      return res.sendStatus(204);
    } catch (error) {
      reportAuthorizationOrDatabaseFailure(error);
      return res.sendStatus(503);
    }
  },
);
```

Đoạn code là **pseudocode tích hợp**, không phải một ứng dụng có thể chạy ngay. Các hàm `parseUuid()`, `parseStrictRenameBody()`, `membershipPip.currentFor()` và `auditOutbox.addWithinTransaction()` phải được hiện thực và kiểm thử. Đối với cookie-authenticated endpoint thay đổi trạng thái, cần thêm **CSRF defense** theo kiến trúc; `requireVerifiedSession` không tự xử lý CSRF.

**Hai lớp khóa chính:** PDP ứng dụng có thể từ chối vì user không phải editor, còn RLS từ chối hàng ngoài tenant/owner. Ngay cả khi developer quên `AND tenant_id` trong câu `SELECT`, RLS vẫn có cơ hội chặn row của T2 khi app role chịu RLS. Tuy nhiên **RLS không biết** `membershipPip` có còn active đúng tại thời điểm commit hay không; đây là vấn đề TOCTOU cần giải quyết theo hợp đồng ở mục 10.

### 7.4. Không có row không đồng nghĩa user không tồn tại

Với `SELECT ... WHERE id=:id`, nếu RLS lọc tài liệu private D99 hoặc tài liệu tenant T2, kết quả có thể là `0 rows`. Application không nên gọi một API quyền cao để “kiểm tra xem thật sự có tồn tại không” rồi trả thông báo `403: D99 thuộc Bình` cho caller chưa được phép.

Theo sản phẩm, có thể trả `404` cho resource ngoài scope, hoặc một lỗi chung; tránh khác biệt body/status/timing làm lộ sự tồn tại, classification hay owner ngoài quyền.

## 8. RLS không thay field-level, membership và quyền object phức tạp

### 8.1. Chặn row không đồng nghĩa chặn mọi cột

Giả sử bảng `documents` bổ sung `secret_api_key`, `billing_account`, `internal_note`. RLS có thể cho phép Lan đọc row T1/D42, nhưng không nên mặc nhiên cho mọi viewer ở T1 đọc các field đó.

```sql
-- Ví dụ: thay vì GRANT SELECT toàn bảng cho mọi DB role,
-- có thể chỉ cấp các cột mà endpoint projection thực sự cần.
GRANT SELECT (
  id, tenant_id, owner_id, title, visibility, status, version
) ON app.documents TO app_readonly;
```

Đoạn GRANT này giả định role `app_readonly` **đã được DBA tạo và cấu hình RLS policy tương ứng**; không phải lệnh áp vào vai trò `app_api` ở ví dụ trước. Một DB role được cấp `SELECT` toàn bảng vẫn có thể đọc những cột bị coi là sensitive nếu policy không hạn chế cột.

Các chiến lược:

1. **Column-level GRANT/REVOKE** cho DB roles tách theo mục đích.
2. **Field-level serializer/PDP tại service**: chỉ trả những thuộc tính được phép, kể cả khi row RLS visible.
3. **View/projection ít cột** và role đọc view riêng, kiểm tra semantics SECURITY INVOKER/DEFINER.
4. **Tách bảng dữ liệu cực nhạy cảm** với grant, RLS, encryption và policy truy cập riêng.

Trong mọi trường hợp, đừng đọc `SELECT *` rồi trả nguyên object database ra JSON nếu cần field-level protection.

### 8.2. Membership theo tenant phải đến từ nguồn thẩm quyền

RLS ở phần trước tin `app.current_tenant_id()` và `app.current_subject_id()`. Nếu membership đổi giữa request, điều kiện DB có thể không tự biết. Có thể thêm kiểm tra membership trong policy:

```sql
-- Ý tưởng mở rộng, CHƯA áp dụng trực tiếp:
-- SELECT 1 FROM app.tenant_memberships m
-- WHERE m.tenant_id = app.current_tenant_id()
--   AND m.subject_id = app.current_subject_id()
--   AND m.state = 'ACTIVE'
--   AND m.role IN ('viewer', 'editor', 'tenant_admin')
```

Nhưng cách làm này có các câu hỏi bảo mật/kỹ thuật thực tế:

- DB role có **quyền SELECT** bảng membership không? Nếu có, có làm lộ thành viên tenant khác không?
- Bảng membership cũng có RLS không? Policy truy vấn nó có gây **vòng lặp/recursion** với policy của bảng documents không?
- Policy phụ thuộc role/ACL có cần **lock/version** khi job hoặc transaction đang ghi không?
- Một function `SECURITY DEFINER` để kiểm tra membership có dùng role quá cao hoặc cho SQL injection qua `search_path` không?
- Membership stale trong cache có làm PEP chấp nhận người đã bị revoke không?

Để production an toàn, cần kiến trúc rõ cho **PIP membership**, quyền truy cập DB và nguồn sự thật. RLS có thể kiểm tra tenant/owner, còn PDP nghiệp vụ kiểm tra membership; hoặc DB cũng kiểm tra membership bằng các cơ chế được review riêng. Không chép một `EXISTS` vào RLS rồi giả định mọi vấn đề đã được giải quyết.

### 8.3. ACL và collaborator cần ràng buộc tới đúng resource

Một policy owner-only chưa mô tả collaborator:

```text
document: D42, tenant T1, owner Lan
collaborator:
  user An
  relation editor
  expiresAt 2026-11-30T00:00:00Z
  state ACTIVE
```

Nếu thêm `document_collaborators`, phải kiểm tra **tenant_id, document_id, user_id, relation, state, expiry** và có thể inherited membership. Quan hệ trên D42 không cho quyền trên D43 hoặc tài liệu giống ID nhưng tenant khác. Nếu dùng ACL trong RLS, phải thiết kế index, RLS cho bảng quan hệ và chống subquery race; quyền theo object không thể rút gọn thành `role='editor'` toàn tenant.

### 8.4. RLS không tự chặn mass assignment

Một endpoint gọi:

```ts
// SAI: SQL/ORM nhận mọi field client gửi.
const patch = req.body;
await repository.update(documentId, patch);
```

có thể cho kẻ tấn công thử thay `owner_id`, `tenant_id`, `locked`, `visibility` hoặc cột nhạy cảm. `WITH CHECK` có thể chặn một số thay đổi row-scope, nhưng không tự xác định **field nào operator được phép thay** nếu hàng mới vẫn thỏa policy.

Hãy dùng **field allowlist theo action**, DB column grants và audit đúng. Với PATCH gồm một field hợp lệ và một field trái quyền, policy minh họa có thể yêu cầu **từ chối cả request** thay vì ghi nửa chừng.

### 8.5. RLS không tự phân biệt mọi action nghiệp vụ

Cùng một lệnh SQL `UPDATE documents` có thể tương ứng đổi title, chuyển trạng thái, chia sẻ tài liệu, đánh dấu đã phê duyệt hoặc chuyển chủ sở hữu. Policy RLS row-level không tự nhận biết nghĩa vụ **SoD, hạn mức, approval, MFA** của từng operation business.

Nên tạo service methods và permission tường minh như `document:update-title`, `document:share`, `document:change-owner` thay vì một endpoint `update-any-field`. RLS bảo vệ phạm vi hàng, còn PEP/PDP business bảo vệ **ý nghĩa hành động**.

## 9. Những đường bypass và giới hạn quan trọng của PostgreSQL RLS

Việc có một policy `USING (tenant_id = ...)` trong schema không có nghĩa mọi đường truy cập đều chịu policy ấy. Cần rà soát **database role thực đang query**, dạng SQL, view/function, job, export và cách vận hành.

### 9.1. Table owner, superuser và `BYPASSRLS`

| Actor/DB role | Mặc định PostgreSQL đối với RLS | Kiểm soát |
| --- | --- | --- |
| Runtime role thường, không bypass | Chịu RLS của bảng khi RLS bật | Dùng cho API thông thường |
| Table owner | Thường bypass RLS trên bảng sở hữu | `FORCE ROW LEVEL SECURITY` và không dùng owner cho API |
| Superuser | Có thể bypass RLS | Không dùng credential superuser cho ứng dụng |
| Role có `BYPASSRLS` | Có thể bypass RLS | Không cấp cho runtime/service worker không cần thiết |
| Migration/DBA role | Có thể thay schema và policy | Tách khỏi API, giám sát và approval |

Nếu ứng dụng chạy bằng table owner hoặc superuser, một bài test RLS dưới chính credential API đó có thể trả tất cả hàng. Đừng chỉ kiểm thử bằng `postgres` rồi kết luận policy hoạt động cho role thực.

### 9.2. `row_security = off` không phải quyền cho role thường vượt policy

PostgreSQL có setting `row_security`. Với role không có quyền bypass, đặt `row_security=off` **không đơn giản bỏ qua lọc row để mở dữ liệu**: nó có thể dẫn tới lỗi khi query cần chịu RLS. Đây là một lựa chọn hỗ trợ phát hiện việc bị lọc (chẳng hạn trong một số quy trình backup), **không** phải biện pháp để tắt enforcement tại API.

Đừng viết fallback:

```text
Query lỗi do RLS -> retry bằng owner/superuser connection.
```

Điều đó phá chính lớp bảo vệ định dùng. Nếu cần thao tác bảo trì đặc quyền, phải có **workflow, service identity, tenant/data scope, approval và audit riêng**.

### 9.3. View có thể thực thi với quyền người tạo view

Một view thông thường có thể truy cập các bảng cơ sở với quyền của **view owner** theo semantics của PostgreSQL. Nếu owner view có thể bypass RLS trên bảng, người dùng đọc view có nguy cơ thấy những hàng mà họ không thấy khi query bảng trực tiếp.

Với PostgreSQL có hỗ trợ **security-invoker views** (PostgreSQL 15 trở lên), có thể sử dụng:

```sql
-- Minh họa cho các phiên bản PostgreSQL hỗ trợ security_invoker.
CREATE VIEW app.document_catalog
WITH (security_invoker = true)
AS
SELECT id, tenant_id, title, visibility
FROM app.documents;
```

Khi `security_invoker=true`, quyền và RLS ở bảng cơ sở được áp theo **invoking user** thay vì quyền view owner theo cơ chế tương ứng. Cần kiểm tra PostgreSQL version và các privilege trên view/bảng, nhất là nếu framework tự tạo view.

**Không tự cho rằng view chỉ liệt kê ít cột nên an toàn.** View có thể lọc đúng field nhưng lại chạy dưới một role đọc được hàng của tenant khác; cả **row-level và field-level** đều phải đúng.

### 9.4. `SECURITY DEFINER` function cần được xem như một API đặc quyền

Một function `SECURITY DEFINER` thực thi với quyền của **owner function**. Nếu owner đó có thể bypass RLS, function có thể trở thành đường vòng truy xuất dữ liệu ngoài scope.

```sql
-- Pseudocode có rủi ro: KHÔNG dùng trực tiếp.
-- CREATE FUNCTION app.get_any_document(...)
-- RETURNS ...
-- SECURITY DEFINER
-- AS $$ SELECT * FROM app.documents WHERE id = input_id $$;
```

Nếu business cần function đặc quyền để đọc membership/ACL, phải thiết kế riêng: owner quyền tối thiểu, `search_path` cố định, không dùng dynamic SQL không được validate, parameterize, revoke EXECUTE khỏi vai trò không cần, kiểm tra tenant/action/object và audit. **Quyền EXECUTE trên function là một quyền truy cập dữ liệu cần review**, không phải chi tiết triển khai vô hại.

### 9.5. Privileges mà RLS không bảo vệ theo cách tương tự

RLS chủ yếu liên quan **truy cập hàng** qua DML thích hợp; không nên giả định nó bảo vệ mọi thao tác:

- `TRUNCATE` và nhiều thao tác DDL không tuân theo bộ lọc hàng RLS như `DELETE`; chỉ role có privilege tương ứng mới được dùng, vì vậy **không GRANT các đặc quyền ấy** cho API.
- Kiểm tra **unique constraint, primary key và foreign key integrity** có thể xảy ra độc lập với visibility theo RLS để bảo đảm toàn vẹn. Thông báo lỗi có thể tạo **existence oracle**.
- Function, trigger, background maintenance, extension, replication/backup và service role đặc quyền có thể truy cập dữ liệu dưới quyền khác; cần threat model và phân quyền riêng.
- Index, constraint và database metadata có thể tiết lộ một số thông tin gián tiếp nếu API hiển thị lỗi hoặc số lượng/trạng thái không phù hợp.

### 9.6. Unique constraint và lỗi tồn tại chéo tenant

Ví dụ nếu `documents.external_code` có unique constraint **toàn bảng**, user T1 cố tạo code trùng với document T2 có thể nhận lỗi unique, dù RLS chặn xem row của T2. Điều này có thể tiết lộ rằng code ấy tồn tại.

Khi semantics nghiệp vụ cho phép, cân nhắc constraint theo tenant:

```sql
-- Ví dụ minh họa sau khi đã thiết kế trường external_code.
-- UNIQUE (tenant_id, external_code)
```

Không phải mọi uniqueness đều phải tách tenant (ví dụ định danh toàn cục bắt buộc duy nhất), nhưng phải đánh giá **thông báo lỗi và nguy cơ suy đoán dữ liệu**. API nên trả lỗi nhất quán, không lộ tên hàng hoặc owner của tenant khác.

### 9.7. Chạy truy vấn qua nhiều schema, bảng và storage

Nếu một API join `documents` với `document_collaborators`, `tenant_memberships` và `attachments`, chỉ bật RLS cho `documents` chưa chắc đủ. Một query trực tiếp vào bảng attachments có thể trả dữ liệu mà route GET document đã được bảo vệ.

Các kho ngoài PostgreSQL như Redis, Elasticsearch, object storage, data warehouse, CDN, search index, analytics projection hay exported CSV **không tự thừa hưởng policy RLS** của database nguồn. Với mỗi đường, phải có authorization theo tenant/object/field tương ứng.

### 9.8. Partitioned tables, materialized views và bản sao dữ liệu

Khi có partition hoặc materialized view, phải kiểm tra **đường query thực tế**:

- Policy trên **partitioned parent** phải được thử khi truy vấn qua parent và khi ai đó có quyền truy cập **trực tiếp partition**; không giả định mọi đường đều giống nhau.
- **Materialized view** chứa dữ liệu vật hóa riêng, không tự là các row động của bảng gốc; quyền đọc nó phải được thiết kế riêng, kể cả khi nguồn có RLS.
- Backup, replication, ETL/export hoặc cache đưa dữ liệu sang môi trường khác cần scope và retention phù hợp; không thể nói “nguồn có RLS nên file export an toàn”.

Một bài integration test chỉ gọi một repository method chưa đủ để bảo đảm mọi read path đều enforce đúng.

## 10. Tính nhất quán, thu hồi quyền, concurrency và hiệu năng

### 10.1. RLS không tự giải quyết TOCTOU ở business policy

Giả sử:

```text
t1: Lan còn membership editor T1; service PDP -> PERMIT.
t2: Admin thu hồi role editor của Lan.
t3: Service cập nhật document T1/D42 với context Lan/T1.
```

Policy RLS ví dụ kiểm tra **tenant + owner + draft/lock**, nhưng không tra editor role từ DB. Nếu service dùng membership snapshot cũ, update tại t3 **có thể vẫn thành công**. Đây là một lỗ hổng **Time-of-check to time-of-use (TOCTOU)** nếu hợp đồng revocation yêu cầu chặn trước t3.

Các cơ chế giảm rủi ro:

1. **Membership/ACL version**: quyết định PEP gắn version; commit từ chối nếu version đã đổi.
2. **Transaction và row lock** thích hợp: giữ các bản ghi quyền/tài nguyên liên quan nhất quán trong phạm vi thao tác.
3. **Conditional update/SQL predicate**: kiểm tra tenant, owner, status, document version tại DB.
4. **Quyền hiện hành trong DB policy**: nếu được thiết kế đúng, RLS có thể đọc membership hiện tại; vẫn phải xét race và snapshot isolation.
5. **Policy/grant epoch**: không dùng cached PERMIT sau khi quyền đã bị thu hồi.

**Chỉ kiểm tra `document.version` chưa đủ để phát hiện role bị revoke** nếu role ở bảng khác và không làm tăng version của document. Hợp đồng consistency phải xác định **mốc quyền có hiệu lực** và cơ chế chặn đúng mức rủi ro.

### 10.2. Policy dùng bảng phụ có thể gặp race

Trong PostgreSQL, nếu RLS policy chứa subquery đọc bảng role/membership, policy được đánh giá trong **snapshot và transaction semantics của query**. Khi cập nhật quyền và tài nguyên diễn ra đồng thời, có thể có tình huống subquery thấy phiên bản cũ trong khi một phần dữ liệu khác đã đổi.

Để triển khai an toàn cần hiểu isolation level, lock ordering, tránh deadlock và kiểm tra trong một biên nhất quán. Một số lựa chọn dùng locking read trong trusted function hoặc serializable transaction cho thao tác quan trọng, nhưng **không tự thêm `FOR UPDATE` vào policy tùy tiện**: nó có thể thay performance, yêu cầu privileges và gây deadlock.

### 10.3. Snapshot của ORM và identity map

Một ORM có thể cache entity ở scope request/session hoặc dùng identity map. Một hàng được đọc trước khi role/tenant đổi không tự biến mất khỏi memory khi RLS sau đó chặn query mới.

Không dùng entity cached của tenant T1 khi request/service context đổi sang T2. Không giữ DB transaction/customer context dài qua nhiều tenants, và không dùng một session ORM đa tenant mà không có isolation rõ. RLS chỉ kiểm soát các lần đọc/ghi **thực sự đi qua DB**, không xóa dữ liệu đã tải sẵn trong ứng dụng.

### 10.4. Cache phải phân biệt principal, tenant, action và field

Một cache key `documentId` có thể nguy hiểm nếu cùng object có projection khác nhau theo user hoặc tenant. Ví dụ:

```text
cache["D42"] = fullDocumentForOwnerLan
An (viewer) requests D42 -> service returns cache["D42"]
=> lộ cột private dù DB RLS/field policy đúng.
```

Cần cache key, version/invalidation hoặc field projection phù hợp: `tenantId + subjectId/permission context + resourceId + action + policyVersion + field-level view + relevant grant epochs`. Không nhất thiết liệt kê mọi thuộc tính thô trong key; phải bảo đảm mọi yếu tố ảnh hưởng quyết định được phản ánh.

Cache không thể được tin là nguồn quyền hiện hành khi role/relation bị revoke mà chưa invalidated. Với thao tác nhạy cảm, ưu tiên recheck tại PEP và commit.

### 10.5. Query plan và index khi policy phức tạp

RLS có thể thêm predicate vào mỗi query, làm tăng chi phí nếu policy đọc bảng membership, gọi function đắt, hoặc thiếu index theo tenant/resource. Để kiểm soát:

- Index theo `(tenant_id, id)`, `(tenant_id, owner_id)` và các cột relation/status được truy vấn thường xuyên.
- Với bảng ACL, index theo `(tenant_id, resource_id, subject_id)` cùng trạng thái liên quan.
- Đo bằng `EXPLAIN (ANALYZE, BUFFERS)` trong môi trường test an toàn, với **role/runtime context thực**.
- Tránh function policy có side effect, dynamic SQL hoặc gọi mạng theo từng hàng.
- Test cả tenant có vài hàng và tenant rất lớn, phân trang/sort/search, join nhiều bảng và batch update.

**Không giải quyết vấn đề hiệu năng bằng cách tắt RLS hoặc cho runtime `BYPASSRLS`.** Hãy tối ưu policy, index, data layout và query; nếu không thể đáp ứng SLA, thay đổi kiến trúc phải trải qua đánh giá bảo mật.

### 10.6. Điều gì xảy ra khi RLS hoặc PIP lỗi?

Các trường hợp `current_setting` thiếu, context UUID hỏng, role app không có GRANT, policy function lỗi, policy store/PIP không trả dữ liệu hoặc connection pool không giữ transaction đúng phải **fail closed**.

```text
Không có context đáng tin cậy -> không PERMIT.
Policy evaluation lỗi -> không fallback SELECT bằng DB admin.
SELECT trả 0 row -> không tự query bằng quyền cao để tìm row ẩn.
UPDATE tác động 0 row -> không báo thành công.
Audit bắt buộc lỗi -> tuân thủ contract transaction/outbox; không
  tuyên bố không ghi nếu DB thực tế đã commit.
```

HTTP có thể trả `403`, `404`, `409` hoặc `503` tùy nguyên nhân và hợp đồng, nhưng **không được tiết lộ dữ liệu hoặc side effect trái quyền**.

## 11. Kiểm thử RLS với database role và request context thật

RLS là **điều kiện thực thi ở DB**, nên test chỉ gọi hàm PDP ở ứng dụng là chưa đủ. Cần kết hợp:

1. **Database tests:** kết nối bằng role app thực sự không bypass RLS, đặt tenant/subject context như production, chạy `SELECT/INSERT/UPDATE/DELETE` và kiểm tra hàng.
2. **Service/API integration tests:** gửi HTTP request dưới user/session thật, PIP membership, policy, connection pool, ORM và audit.
3. **Concurrency tests:** thu hồi membership, thay status/owner hoặc context khi request đang chạy.
4. **Cross-entrypoint tests:** REST, GraphQL, worker, export, view, search, admin console và materialized view.

### 11.1. Test role thực, không chỉ chạy dưới DBA

Ví dụ lệnh kiểm tra trong **database test riêng**, với bảng và policy ở phần trên:

```sql
-- Ví dụ giả định các UUID test được provision trước:
-- 11111111-1111-4111-8111-111111111111: tenant T1
-- 22222222-2222-4222-8222-222222222222: tenant T2
-- aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa: subject Lan
-- bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb: subject Bình
--
-- Chạy kết nối bằng chính database role app_api trong test;
-- không được là superuser/owner/BYPASSRLS.
BEGIN;
SELECT
  set_config(
    'app.tenant_id', '11111111-1111-4111-8111-111111111111', true
  ),
  set_config(
    'app.subject_id', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', true
  );

SELECT id, tenant_id, owner_id, title
FROM app.documents
ORDER BY id;

ROLLBACK;
```

Expected: chỉ những row **T1** mà Lan là owner hoặc `visibility=tenant` được trả. Row T2 phải vắng mặt ngay cả khi query không có `WHERE tenant_id=...`. **Nếu test chạy bằng superuser hoặc table owner không chịu RLS, kết quả có thể không đại diện production.**

### 11.2. Test không có context để xác minh fail closed

```sql
BEGIN;

-- Không đặt app.tenant_id hoặc app.subject_id.
-- Môi trường test phải bảo đảm connection không mang session context cũ.
SELECT id, title FROM app.documents;

ROLLBACK;
```

Expected: **không nhìn thấy hàng**, hoặc query thất bại an toàn do context/policy, không trả mọi row. Để chắc chắn không có session-level state cũ, dùng kết nối sạch hoặc làm sạch session theo test harness. Không dùng một test duy nhất rồi khẳng định connection pooling đã an toàn.

### 11.3. Test tenant T1 không thể giả kết quả T2 qua URL

```text
HTTP authenticated subject Lan
  GET /tenants/T1/documents/D99  (D99 thật thuộc T2)
  -> PEP/rule/DB RLS: không trả row T2

HTTP authenticated subject Lan
  PATCH /tenants/T2/documents/D99
  Body: {"ownerId":"usr_lan","title":"Attacker"}
  -> membership T2 không hợp lệ: DENY
  -> không đổi DB T2
```

Test này phải kiểm tra cả response và trạng thái DB **trước/sau**. Một API trả `403` nhưng vẫn cập nhật row vì code quên `return` là **enforcement failure** dù policy DB trông đúng.

### 11.4. Test `WITH CHECK` đối với hàng mới

Nếu một workflow create có `INSERT` policy phù hợp và DB role được grant insert, kiểm tra:

```text
Context T1:
  INSERT row tenant_id=T1  -> có thể qua RLS, còn cần business policy.
  INSERT row tenant_id=T2  -> RLS WITH CHECK phải chặn.

Context T1, row cũ T1:
  UPDATE tenant_id=T2     -> WITH CHECK / column GRANT chặn.

Context T1, row cũ T2:
  UPDATE row T2           -> USING chặn row cũ.
```

Vì ví dụ ở mục 5 **không cấp INSERT** và không khai báo permissive INSERT policy, không thể chạy test insert “hợp lệ” trực tiếp dưới `app_api` nếu chưa xây policy riêng. **Không nới permission cho production chỉ để test**, hãy tạo database test setup/role phù hợp.

### 11.5. Test policy combination

Để xác nhận OR/AND đúng:

```text
Permissive SELECT A: owner = current_subject.
Permissive SELECT B: visibility = tenant.
Restrictive ALL G: tenant_id = current_tenant.

T1 owner        -> A=true, G=true  => visible.
T1 tenant row   -> B=true, G=true  => visible.
T1 private other owner -> A=false, B=false => hidden.
T2 tenant row   -> B=true, G=false => hidden.
No permissive policy for UPDATE -> không có quyền update,
  dù restrictive G=true.
```

Kiểm thử một policy permissive mới được thêm vào bảng không vô tình **OR mở rộng** mọi tenant. Nếu kết quả một query đổi sau khi migration thêm policy, cần điều tra policy composition trước khi deploy.

## 12. Ma trận kiểm thử Row-level security

Kiểm thử dưới nhiều danh tính và tenant. Với `DENY`, assert **không lộ row/field, không thay DB, không phát job/export hoặc log nhầm kết quả**.

| Ca kiểm thử | Bối cảnh | Kết quả mong đợi |
| --- | --- | --- |
| RLS bật, có policy | Runtime `app_api` đọc bằng context Lan/T1 | Chỉ row visible theo policy |
| RLS bật, không policy permissive | Role không có policy cho action | **Default deny** |
| Role không GRANT SELECT | Có RLS SELECT policy nhưng thiếu SQL privilege | Không được SELECT |
| Role thiếu UPDATE privilege | Policy UPDATE có nhưng SQL GRANT thiếu | Không update |
| Role superuser | Query bằng admin database role | Test chỉ ra bypass; không dùng role này cho API |
| Owner thiếu FORCE | Table owner query bảng own | Test phát hiện bypass owner |
| FORCE nhưng role BYPASSRLS | Runtime lỡ mang BYPASSRLS | Vẫn có khả năng bypass; cấu hình phải loại bỏ |
| Context T1 owner Lan | D42 thuộc T1, owner Lan | Có thể thấy D42 |
| Context T1 viewer An | D42 private của Lan | Không thấy D42 |
| Context T1 viewer An | D42 visibility tenant | Có thể thấy D42 nếu PEP membership đạt |
| Cross-tenant T2 | Lan/T1 truy vấn D99/T2 | Không thấy T2 |
| Context thiếu tenant | `app.tenant_id` không đặt | Không trả row/không permit |
| Context tenant không phải UUID | Giá trị rác | Lỗi an toàn, không fallback all rows |
| Context subject thiếu | Private row cần owner match | Không thấy private row |
| Wrong subject in GUC | Client cố khai `actorId=Bình` | API không cho đặt trusted context theo body |
| Header tenant giả | Client `X-Tenant-Id:T2` | Không tự tạo quyền tenant |
| Request đổi tenant | Lan không còn member T1 | PEP không đặt context T1 cho action nhạy cảm |
| RLS chỉ có restrictive policy | Không permissive policy | Không tự permit |
| Thêm permissive OR rộng | Policy `USING (true)` vô tình xuất hiện | Review/test phát hiện scope nới |
| Restrictive tenant guard | Permissive select cho tài liệu tenant | Không mở tenant khác |
| UPDATE owner draft | Lan/T1 owner D42, role editor active | Có thể update theo contract |
| UPDATE không phải owner | An/T1 editor nhưng không có owner | RLS UPDATE từ chối theo policy mẫu |
| UPDATE archived | Lan owner nhưng document archived | **DENY** |
| UPDATE locked | Lan owner, document locked | **DENY** |
| UPDATE version cũ | If-Match không khớp | 0 rows/conflict, không ghi |
| UPDATE tenant_id | Client cố chuyển T1 row sang T2 | Column grant/`WITH CHECK` chặn |
| UPDATE owner_id | Client cố đổi owner | Column grant/policy chặn |
| UPDATE field forbidden | PATCH chứa `classification`/`acl` | Field-level policy chặn |
| INSERT T2 từ context T1 | Workflow insert có `WITH CHECK` | RLS chặn hàng mới sai tenant |
| UPDATE 0 rows | Resource bị RLS che hoặc đổi version | Không báo sửa thành công |
| DELETE không được GRANT | API `app_api` gọi DELETE | Không xóa được |
| TRUNCATE dưới runtime | Không cấp TRUNCATE | Không được xóa cả bảng |
| SELECT * leak field | Row visible nhưng có cột secret | Field policy/GRANT chặn dữ liệu trái quyền |
| RLS trên bảng chính, thiếu ở attachment | Request tải file theo attachment ID | Integration test phát hiện/chặn đường vòng |
| View owner bypass | View được tạo dưới role quyền cao | Test phát hiện row ngoài scope |
| security_invoker view | View PostgreSQL hỗ trợ option này | Quyền/RLS theo invoker, đúng cấu hình |
| SECURITY DEFINER function | Function owner đọc không hạn chế | Test phát hiện/giới hạn quyền EXECUTE |
| RLS với ACL subquery | Bảng membership cũng có RLS | Không recursion/rò membership |
| Grant collaborator D42 | Relation editor trên D42, không D43 | D43 không được tự cập nhật |
| Policy cache cũ | Role editor bị revoke | Không tiếp tục permit theo revocation contract |
| Revocation trước commit | Membership đổi giữa check/update | Fence/transaction chặn trái quyền |
| Document chuyển tenant | Resource đổi T1→T2 trước query | Chỉ một scope đúng, không leak |
| Connection pool request A/B | A là Lan/T1, B là Bình/T2 | Không tái dùng tenant context |
| Query ngoài transaction | `SET LOCAL` đã hết hạn | Không có context nên fail closed |
| PgBouncer transaction pooling | Query và set context cùng transaction | Không mất/mượn ngữ cảnh |
| ORM dùng connection khác | Transaction context ở A, query ở B | Test phát hiện lỗi và chặn |
| Policy version thay đổi | Rule thu hẹp quyền | Không dùng policy cũ rộng hơn làm fallback |
| SQL injection attempt | Input giả câu SQL hoặc `set_config` | Param binding ngăn thực thi SQL tùy ý |
| Constraint global uniqueness | Value trùng row tenant khác | Không trả thông tin chủ sở hữu; review oracle |
| FK/unique error | Error có thể biết row tồn tại | Public response không leak metadata |
| Read-only report | Một report dùng database read role đặc quyền | Áp authz cho báo cáo và role |
| Search/index | Elasticsearch chứa row T2 | Scope tenant/object tương đương, không tin RLS nguồn |
| Export/CSV | User xem list T1 và tải CSV | Không có row/field ngoài quyền trong file |
| Materialized view | Data warehouse dùng snapshot mọi tenant | Authorization riêng cho view/export |
| GraphQL resolver | Query nested field từ bảng khác | RLS/field PEP không bị bypass |
| Background job | Worker credential quyền cao | Worker scope/service auth và job authz riêng |
| Audit DB commit | PDP PERMIT, update fail do version | Audit phản ánh conflict, không ghi commit giả |
| Database dependency lỗi | Policy function/context/query lỗi | Fail closed, không retry bằng superuser |
| Side-channel count | User đọc `COUNT(*)`/stats bị rò T2 | Không trả count ngoài quyền |
| Payload lỗi/unknown field | Entity mapper nhận ownerId từ client | Validation, GRANT và RLS phòng vệ |

**Test matrix là bộ ca gợi ý**, không phải bảo đảm an ninh tự động. Cần triển khai assertions cụ thể bằng connection có quyền thực, schema/test seed đủ dữ liệu và integration path giống production.

### 12.1. Kết hợp unit và integration

```ts
// Pseudocode test runner có môi trường DB với RLS bật.
const lan = await loginAs("lan", "T1");
const binh = await loginAs("binh", "T2");

const beforeT2 = await adminTestFixture.readDocument("D99");

const crossTenant = await apiAs(lan).get("/tenants/T1/documents/D99");
expect([403, 404]).toContain(crossTenant.status);
expect(crossTenant.body).not.toContain("T2 secret");

const unauthorizedUpdate = await apiAs(lan).patch(
  "/tenants/T2/documents/D99/rename",
  { title: "changed", ownerId: "lan" }
);
expect([403, 404]).toContain(unauthorizedUpdate.status);
expect(await adminTestFixture.readDocument("D99")).toEqual(beforeT2);

const own = await apiAs(binh).get("/tenants/T2/documents/D99");
expect(own.status).toBe(200);
```

Test fixture dùng database admin để **quan sát dữ liệu trước/sau** là một đường kiểm thử được kiểm soát, không phải credential được phép dùng trong API production. Bộ test cần verify app thật dùng role `app_api` (không owner/BYPASSRLS) khi xử lý HTTP.

### 12.2. Test transaction scope với hai request liên tiếp

```text
Request A:
  actor = Lan, tenant = T1
  BEGIN -> set_config(T1/Lan, local=true) -> SELECT D42 -> COMMIT

Request B dùng lại physical connection:
  actor = Bình, tenant = T2
  BEGIN -> set_config(T2/Bình, local=true) -> SELECT D99 -> COMMIT

Assert:
  B không thấy private D42.
  A không thấy private D99.
  Không có sự phụ thuộc vào thứ tự arrival, pool size hoặc retry.
```

Lặp lại với connection pool nhỏ, concurrency lớn, transaction rollback, exception giữa chừng và cả query ngoài transaction để phát hiện context leakage.

## 13. Bài tập tình huống và lời giải

Ứng dụng SaaS có bảng `documents` bật RLS:

```sql
-- Minh họa chính sách thiếu một điều kiện.
CREATE POLICY docs_read
ON app.documents
FOR SELECT TO app_api
USING (
  visibility = 'tenant'
  OR owner_id = app.current_subject_id()
);
```

Trong hệ thống có:

- Lan: user active tenant T1, role editor, owner D42.
- An: user active tenant T1, role viewer.
- Bình: user active tenant T2, role editor, owner D99.
- D42: tenant T1, `visibility='tenant'`.
- D99: tenant T2, `visibility='tenant'`.
- Backend dùng role `app_api`, đặt `app.subject_id` và `app.tenant_id` theo request, **không có restrictive tenant guard ở policy này**.

### Câu hỏi

1. Với policy trên, khi Lan chạy `SELECT * FROM app.documents`, D99 của T2 có thể visible không?
2. Vì sao `owner_id = current_subject_id()` chưa đủ nếu thiếu tenant guard?
3. Cần thêm điều kiện nào để chỉ cho user xem owner/tenant-public row **trong tenant hiện tại**?
4. Nếu API chạy bằng superuser, việc thêm `ENABLE ROW LEVEL SECURITY` có giải quyết lỗi không?
5. Khi Lan được đọc D42, có tự được sửa `owner_id` hoặc `secret_api_key` không?
6. Nếu token của Lan đã được xác thực nhưng membership editor bị revoke trước PATCH, service có thể dùng cached role cũ không?
7. Nếu một SQL exception làm transaction rollback, request kế tiếp trên cùng connection có được dùng `app.tenant_id` cũ không?
8. Nếu thêm một permissive policy `USING (true)`, điều gì có thể xảy ra?

### Đáp án và giải thích

1. **Có thể visible.** D99 có `visibility='tenant'`, policy chỉ kiểm tra visibility mà **không kiểm tra tenant**, nên một runtime role chịu RLS vẫn có thể nhìn thấy row T2.
2. Owner không phải điều kiện tenant. Với row public-to-tenant, nhánh `OR visibility='tenant'` mở hàng của tenant khác. Với các schema dùng ID/owner quan hệ phức tạp, thiếu tenant guard còn tăng nguy cơ nhầm scope.
3. Tối thiểu:

   ```sql
   USING (
     tenant_id = app.current_tenant_id()
     AND (
       owner_id = app.current_subject_id()
       OR visibility = 'tenant'
     )
   )
   ```

   Với policy mới, phải test cả các policy permissive khác và cân nhắc restrictive tenant guard. Server vẫn cần xác minh membership T1.
4. **Không.** Superuser vẫn có khả năng bypass RLS; `FORCE ROW LEVEL SECURITY` cũng không ép superuser/BYPASSRLS chịu policy. API phải dùng DB role privilege tối thiểu.
5. **Không tự động.** RLS quyết định hàng visible; field-level permission và column GRANT kiểm soát cột được đọc/sửa, còn action `document:change-owner` cần policy riêng.
6. **Không** nếu hợp đồng revoke đã có hiệu lực. Token và RLS tenant/owner có thể vẫn cho phép ghi nếu role chỉ được check ở service; cần permission/epoch/version/transaction fence tại commit.
7. **Không được phép dựa vào context cũ.** Dùng `SET LOCAL`/`set_config(..., true)` trong transaction; sau commit/rollback context phải hết hiệu lực. Test reuse connection để bảo đảm.
8. Policy permissive thường kết hợp với các permissive policy khác bằng `OR`, có thể mở rộng visibility thành mọi row **nếu không có restrictive guard thích hợp**; phải review composition.

### Bài tập thực hành có kiểm chứng

Hãy dựng dataset với T1, T2, hai owner và một viewer. Thực hiện lần lượt:

1. Tạo bảng và hai runtime/test DB roles khác nhau, không có quyền bypass.
2. Bật RLS, viết `SELECT` policy và `UPDATE` policy có `USING` cùng `WITH CHECK`.
3. Thiết lập tenant/subject context bằng transaction local.
4. Chạy trực tiếp truy vấn `SELECT` không có `WHERE tenant_id`; assert không có row khác tenant.
5. Thử cập nhật owner/sai tenant/archived và ghi nhận row count/lỗi.
6. Dùng HTTP API tạo một request cập nhật sai role nhưng token/session hợp lệ; assert DB không đổi.
7. Dùng connection pool có reuse để test hai tenant luân phiên, sau đó revoke membership giữa lúc request chạy.
8. Thêm một view và test xem view áp đúng RLS theo invoker hay bất ngờ trả nhiều row.

Mục tiêu không phải làm cho mọi test đều trả `403`, mà là **chứng minh không có side effect hoặc dữ liệu ngoài quyền** ngay cả khi request đi qua các đường khác nhau.

## 14. Checklist triển khai và ghi nhớ

Trước khi đưa RLS vào production, hãy kiểm tra:

1. **Định nghĩa phạm vi:** Bảng nào cần RLS? Tenant, owner, collaborator, classification và action nào quyết định quyền?
2. **DB privileges:** Runtime không phải owner/superuser/BYPASSRLS; không GRANT DDL/TRUNCATE/ALL không cần thiết.
3. **Bật RLS thật:** `ENABLE` và `FORCE` khi phù hợp, kiểm tra với **credential runtime thực**.
4. **Policy semantics:** `USING` bảo vệ hàng cũ; `WITH CHECK` bảo vệ hàng mới; phân biệt `SELECT/INSERT/UPDATE/DELETE`.
5. **Policy composition:** Hiểu permissive `OR`, restrictive `AND` và deny-by-default khi thiếu permissive policy.
6. **Trusted context:** Principal và tenant từ authentication/IAM/PIP; client header/body không phải grant.
7. **Transaction local:** Đặt context và query trong cùng transaction; rollback/release pool an toàn, không leak giữa tenants.
8. **Chống SQL injection:** Query có tham số, SQL cố định và quyền DB tối thiểu; custom GUC không phải context có chữ ký.
9. **Business PEP/PDP:** Role, action, MFA, SoD, ACL/field, object status, approval/expiry phải được kiểm tra ở server theo policy.
10. **TOCTOU/revocation:** Membership/ACL/policy có thể đổi; có consistency/version/lock/fence phù hợp trước commit.
11. **Bypass audit:** View, function SECURITY DEFINER, DB owner, privileged job, report, materialized view và storage dẫn xuất không được mở đường vòng.
12. **Leak prevention:** Constraint errors, counts, existence checks và API response không vô tình tiết lộ row ngoài quyền.
13. **Hiệu năng:** Index theo tenant/object/ACL, đo query plan dưới role và context thực; không tắt RLS để chạy nhanh.
14. **Kiểm thử:** Cả SQL trực tiếp, HTTP, GraphQL, worker, pool, revoke, insert/update, side effects và audit với nhiều tenant/user.

**Ghi nhớ trọng tâm:**

- **RLS kiểm soát quyền nhìn thấy/tác động lên từng hàng tại database**, hỗ trợ mạnh cho tenant isolation và object-level access khi được triển khai đúng.
- **RLS không phải authentication và không thay business authorization.** Đúng DB row không có nghĩa user được gọi mọi action hoặc đọc mọi field.
- **`USING` và `WITH CHECK` khác nhau**, cùng với policy permissive/restrictive và GRANT quyết định quyền DML thực.
- **Chủ sở hữu bảng, superuser, `BYPASSRLS`, view/function đặc quyền** có thể là đường vòng; phải kiểm tra dưới runtime role thật và áp least privilege.
- **Ngữ cảnh tenant/subject phải từ nguồn đã xác minh và được gắn trong transaction**, không lấy trực tiếp từ client, không leak qua connection pool.
- **RLS không thay thế SQL injection defense, column grant, revocation fence, audit và policy trên dữ liệu dẫn xuất**. Khi không chứng minh được quyền, phải **deny by default/fail closed**.

**Kết luận:** Một hệ thống phân quyền đáng tin không chỉ có câu `WHERE tenant_id = ?` ở API và cũng không chỉ có policy RLS trong database. Nó kết hợp **principal xác thực**, **action/resource/context được PDP xét đúng**, **PEP ở server**, **DB role chịu RLS**, **truy vấn trong tenant scope**, **field-level policy**, **transaction/thu hồi nhất quán** và **kiểm thử các đường vòng** để ngăn truy cập dữ liệu trái quyền.
