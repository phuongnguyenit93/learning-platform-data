# Row-level access — Giới hạn quyền truy cập đến từng dòng dữ liệu

## 1. Row-level access là gì?

**Row-level access** (kiểm soát truy cập theo dòng/bản ghi) là cơ chế giới hạn một chủ thể chỉ được **đọc hoặc thay đổi những dòng thuộc phạm vi được cấp quyền**, thay vì mặc định xem tất cả bản ghi trong bảng hoặc dataset.

Trong chương **Minimization truy cập** thuộc module phân loại và tối thiểu hóa dữ liệu, row-level access nhằm giảm **số bản ghi mà mỗi người, dịch vụ và bên nhận có thể tiếp cận**. Nó bổ trợ cho phân loại nhãn nhạy cảm, masking, hạn chế mục đích xử lý, retention và kiểm soát bản sao dữ liệu.

Ví dụ một ứng dụng thương mại đa doanh nghiệp (*multi-tenant*) lưu đơn của tenant A và tenant B trong cùng bảng `orders`. Agent A1 thuộc tenant A có thể xem đơn được phân công cho mình; không được xem đơn của tenant B **kể cả khi biết chính xác `order_id`**. Một người trong cùng tenant A cũng không mặc nhiên được xem mọi đơn của đồng nghiệp nếu nhiệm vụ yêu cầu quyền theo phân công.

~~~text
Tenant A:
  ORD-A-001 -> Agent A1 được phân công -> allow
  ORD-A-002 -> Agent A2 được phân công -> A1 deny

Tenant B:
  ORD-B-001 -> Agent B1 được phân công -> A1 deny

Platform admin:
  Không mặc định được xem mọi nội dung khách hàng.
~~~

**Row-level access là yêu cầu bảo mật tổng quát; PostgreSQL Row-Level Security (RLS) chỉ là một cách triển khai.** Cơ chế còn có thể được thực thi ở service, API, view, data warehouse hoặc search index. Hệ thống cần đánh giá và kiểm chứng cả các đường xuất dữ liệu ra khỏi database.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt truy cập theo dòng, bảng, cột, actor, mục đích và bên nhận.
2. Xây dựng chính sách theo tenant, owner, assignee, team, trạng thái và nhãn dữ liệu.
3. Ngăn **IDOR/BOLA**, truy cập vượt tenant và xuất hàng loạt ngoài phạm vi.
4. Viết và giải thích ví dụ PostgreSQL RLS dùng `USING`, `WITH CHECK` và role không bypass.
5. Nhận biết giới hạn bảo mật của custom DB session context, connection pooling, view và role quản trị.
6. Kết hợp row-level access với field minimization, masking, purpose limitation, data lineage và retention.
7. Kiểm thử CRUD, list, search, export, backup và dữ liệu phái sinh bằng principal/role thật.
8. Thiết kế audit và cơ chế ngoại lệ có trách nhiệm.

## 2. Đặt row-level access trong hệ thống kiểm soát dữ liệu

| Lớp | Câu hỏi | Ví dụ | Giới hạn |
|---|---|---|---|
| **Authentication** | Ai đang gọi? | User đã đăng nhập | Không chứng minh được xem đơn nào |
| **API/action authorization** | Được làm hành động gì? | Quyền `orders.read` | Chưa xác định phạm vi dòng |
| **Table/dataset permission** | Được truy vấn tập nào? | `SELECT` trên view | Có thể chứa nhiều tenant |
| **Row-level access** | Được xem/sửa dòng nào? | Tenant và assignment hợp lệ | Không che trường nhạy cảm |
| **Field/column access** | Được thấy thuộc tính nào? | Agent chỉ thấy `status` | Không xác minh bản ghi thuộc quyền |
| **Purpose/recipient constraints** | Được sử dụng/chia sẻ để làm gì và cho ai? | `order_support` | Phải kiểm tra riêng với quyền tenant |
| **Lifecycle** | Giữ và xóa dữ liệu thế nào? | Retention theo mục đích | Không thay authorization khi truy cập |
| **Monitoring/audit** | Ai đã yêu cầu và kết quả ra sao? | Event `denied` | Cảnh báo không thay thế chặn tại nguồn |

Ví dụ, API chỉ trả ba cột trạng thái nhưng trả đơn tenant khác: **field minimization đúng, row authorization sai**. Ngược lại, trả đúng đơn cho người được phép nhưng kèm địa chỉ, số điện thoại và token không cần: **row scope đúng, field minimization sai**.

### 2.1. Mối quan hệ với classification

Nhãn phân loại giúp xác định độ nhạy cảm nhưng **không tạo ra quyền xem tất cả bản ghi cùng nhãn**:

- **Public:** nội dung đã được duyệt công khai; metadata về người truy cập và lịch sử hoạt động vẫn có thể cần bảo vệ.
- **Internal:** không mặc định mọi nhân viên được xem mọi dòng.
- **Confidential:** thường cần giới hạn theo nhiệm vụ, tenant, đối tác và kết quả biến đổi.
- **Restricted:** có thể cần thêm điều kiện truy cập, masking, phê duyệt và kiểm toán.

Đây là hệ nhãn **tham khảo theo chính sách tổ chức**, không phải chuẩn pháp lý cố định. Người quản trị hạ tầng không tự có quyền đọc dữ liệu cá nhân chỉ vì có vai trò admin, trong khi nhân viên giao vận có thể được phép đọc địa chỉ của **đúng đơn đang giao**.

## 3. Mô hình quyết định truy cập: chủ thể, đối tượng, hành động và ngữ cảnh

Một quyết định truy cập bản ghi có thể dùng những thuộc tính sau:

| Nhóm | Thuộc tính minh họa | Câu hỏi |
|---|---|---|
| Chủ thể (*subject*) | `user_id`, `tenant_id`, role, team, service identity | Ai yêu cầu? |
| Dòng dữ liệu (*resource*) | `row_id`, `tenant_id`, `owner_id`, label, status | Muốn truy cập bản ghi nào? |
| Hành động (*action*) | `read`, `insert`, `update`, `delete`, `export` | Được phép làm gì? |
| Quan hệ | Owner, assignee, membership, hợp đồng | Actor có quan hệ hợp lệ với dòng? |
| Mục đích | `order_support`, `order_delivery`, `financial_reporting` | Tác vụ có được duyệt không? |
| Ngữ cảnh | Thời gian, trạng thái ticket, phiên truy cập, môi trường | Quyền còn hiệu lực không? |
| Bên nhận | API client, carrier, data mart, SaaS | Kết quả sẽ được gửi đến đâu? |

Một quy tắc tư duy:

~~~text
allow(actor, action, record, context)
  = authenticated(actor)
    AND allowed_to_perform(actor, action)
    AND record_within_scope(actor, record)
    AND purpose_is_permitted(actor, record, context)
    AND other_required_controls_hold(record, context)
~~~

Điểm quan trọng: **không lấy `tenant_id`, `user_id`, role hoặc purpose do client tự gửi làm nguồn cấp quyền đáng tin**. Những giá trị đó phải được xác thực và đối chiếu với membership, phân công và chính sách từ backend đáng tin.

### 3.1. Thiếu thông tin phải xử lý thế nào?

Nếu không xác định được tenant, danh tính, assignment hoặc chính sách cần thiết, hành động nhạy cảm nên **deny hoặc đưa vào quy trình review**, không mặc định “cho qua vì thiếu metadata”. Cần phân biệt `missing`, `expired`, `unknown` và `confirmed` để tránh suy luận quá mức từ dữ liệu chưa rõ.

## 4. Các mô hình giới hạn bản ghi phổ biến

### 4.1. Tenant isolation

Dữ liệu nhiều tổ chức có thể nằm chung một bảng; actor chỉ được truy cập bản ghi của tenant thuộc phạm vi đã xác minh:

~~~text
actor.active_tenant_id == record.tenant_id
~~~

Đây thường là **ranh giới cơ bản**, không phải toàn bộ chính sách của một SaaS nhiều tenant.

### 4.2. Ownership

Người sở hữu dòng được phép thao tác trong một số nghiệp vụ:

~~~text
record.owner_id == actor.user_id
~~~

`created_by` không nhất thiết bằng owner hiện tại. Một ticket có thể được chuyển cho nhân viên khác; điều kiện quyền phải bám vào **quan hệ đang có hiệu lực**, không chỉ người tạo ban đầu.

### 4.3. Assignment và team

~~~text
record.tenant_id == actor.active_tenant_id
AND (
  record.assignee_id == actor.user_id
  OR record.team_id IN actor.authorized_team_ids
)
~~~

`authorized_team_ids` phải lấy từ nguồn membership đáng tin, cập nhật khi nhân viên chuyển nhóm hoặc rời tổ chức.

### 4.4. Attribute-Based Access Control (ABAC)

Có thể xét nhãn và các thuộc tính khác:

~~~text
actor_is_assigned
AND classification_is_allowed_for_task
AND action_matches_purpose
AND record_is_in_approved_state
~~~

Mức `Restricted` không có nghĩa mọi người được phép xem Restricted đều có quyền xem **mọi dòng Restricted**. Nhãn chỉ là một điều kiện trong quyết định.

### 4.5. Quyền tạm thời cho vụ việc

~~~text
record.case_id IN actor.approved_case_ids
AND grant.is_active_at(now)
AND request.purpose == incident_investigation
~~~

Một quyền điều tra phải có phạm vi, thời gian, người duyệt và audit; không nên biến thành quyền đọc toàn bảng vô hạn.

### 4.6. Quyền của tích hợp đối tác

Dịch vụ giao hàng chỉ được xem các shipment được phân cho nhà vận chuyển đó, không phải hồ sơ giao dịch của mọi khách hàng:

~~~text
record.shipment_provider_id == authenticated_provider.id
AND record.status IN allowed_delivery_states
AND request.purpose == order_delivery
~~~

Chỉ gửi trường cần để giao đúng đơn, không kèm lịch sử mua, giá chiết khấu hoặc thông tin khách hàng không liên quan.

## 5. Threat model: những cách vượt giới hạn truy cập theo dòng

| Rủi ro | Ví dụ | Kiểm soát |
|---|---|---|
| **IDOR/BOLA** | Đổi `/orders/A` thành `/orders/B` để đọc dữ liệu người khác | Authorization trên bản ghi, không chỉ đăng nhập |
| **Cross-tenant JOIN** | JOIN theo ID nhưng không kiểm tra tenant ở quan hệ | Scope mọi nguồn và xác minh khóa nối |
| **List endpoint không lọc** | View đơn có scope nhưng `GET /orders` trả tất cả | Truy vấn/row policy chung mọi đường đọc |
| **Bulk export không giới hạn** | BI xuất `SELECT *` ra CSV | Row scope, field allowlist, recipient review |
| **DB role bypass** | Runtime dùng superuser hoặc `BYPASSRLS` | Tách runtime/migration/admin, test role thật |
| **Context spoofing** | Client tự khai tenant của doanh nghiệp khác | Tenant lấy từ identity đã xác minh |
| **Context bleed qua pool** | DB session còn tenant từ request trước | Context theo transaction, test connection pool |
| **View/function đặc quyền** | View chạy ngữ cảnh owner rộng hơn caller | Review quyền và hành vi view/definer |
| **Cache dùng chung key** | Cached response tenant A trả cho tenant B | Key theo scope và kiểm tra quyền khi đọc |
| **Search index ngoài scope** | Vector search trả chunk tenant khác | Filter trước retrieval và test result |
| **Replica/QA backup** | Snapshot chứa dữ liệu Restricted nhưng QA có quyền rộng | Kiểm kê bản sao và hạn quyền |
| **Suy luận thống kê** | Đếm nhóm chỉ có một người | Disclosure review và giới hạn truy vấn |

### 5.1. UUID ngẫu nhiên không thay authorization

Ngay cả khi `order_id` không dễ đoán, ID có thể xuất hiện ở email, log, ảnh màn hình hoặc đường dẫn chia sẻ. Một người biết ID **vẫn không được quyền xem bản ghi** nếu không thỏa chính sách. Khả năng khó đoán chỉ giảm cơ hội tìm ID, không tạo quyền hợp lệ.

### 5.2. Kiểm tra mọi đường đi phụ

Một endpoint GET có thể an toàn trong khi CSV export, search API, webhook, SQL trực tiếp, job ETL hoặc dashboard vẫn thiếu scope. Kiểm thử cần bao phủ **mọi cách đọc, biến đổi, tải và gửi dữ liệu**, không chỉ màn hình chi tiết đơn.

## 6. Kiến trúc nhiều tầng cho row-level access

~~~mermaid
flowchart TD
    A["User/service đã xác thực"] --> B["API authentication<br/>trusted principal"]
    B --> C["Application policy<br/>action, purpose, assignment"]
    C --> D{"Authorized?"}
    D -->|"Không"| X["Deny + audit metadata"]
    D -->|"Có"| E["Database RLS / row predicates<br/>theo scope tin cậy"]
    E --> F["Field projection + masking"]
    F --> G["Recipient + output policy"]
    G --> H["API / approved export"]
    C -. "trusted membership" .-> P["Identity + assignment store"]
    E -. "decision metadata" .-> J["Audit không chứa raw PII"]
    G -. "export metadata" .-> J
~~~

Từng lớp có trách nhiệm:

1. **API** xác thực, hiểu tác vụ và quyết định mục đích nghiệp vụ.
2. **Authorization/policy layer** đối chiếu actor–row–action.
3. **Database/RLS** bảo vệ các truy vấn qua role/table chịu policy.
4. **Projection/masking** giảm trường dữ liệu không cần.
5. **Outbound policy** kiểm tra bên nhận, mục đích và file kết quả.
6. **Audit** ghi tham chiếu và kết quả, không tạo thêm bản sao PII không cần.

Không kỳ vọng database một mình hiểu mọi workflow, cũng không kỳ vọng frontend lọc đúng dữ liệu trước khi DB trả về.

## 7. PostgreSQL Row-Level Security — một ví dụ triển khai

PostgreSQL hỗ trợ **Row-Level Security (RLS)** cho các thao tác `SELECT`, `INSERT`, `UPDATE` và `DELETE`. Những ví dụ dưới đây phục vụ **học cơ chế**, cần điều chỉnh theo phiên bản DB, quyền thực tế và ứng dụng.

### 7.1. Bảng và role không có quyền bypass

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    created_by UUID NOT NULL,
    status TEXT NOT NULL,
    order_total NUMERIC(14, 2) NOT NULL,
    placed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- app_runtime chỉ là role quyền ứng dụng,
-- không phải role login, chủ sở hữu bảng hoặc superuser.
CREATE ROLE app_runtime NOLOGIN;

GRANT SELECT, INSERT, UPDATE, DELETE
ON orders TO app_runtime;

ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;
~~~

Trong PostgreSQL:

- Khi bật RLS mà không có policy áp dụng cho một role/action, hành vi thông thường là **không được truy cập các dòng** theo cơ chế default deny của RLS.
- **Superuser** và role mang thuộc tính `BYPASSRLS` có thể bỏ qua chính sách RLS.
- **Table owner** thông thường bỏ qua RLS trừ khi bật `FORCE ROW LEVEL SECURITY`; `FORCE` không vô hiệu được khả năng bypass của superuser hoặc role `BYPASSRLS`.
- `GRANT` quy định role có quyền thao tác mức bảng; RLS giới hạn **dòng** có thể chịu thao tác đó.
- Runtime API không nên sử dụng tài khoản owner/migration hoặc account có quyền bypass.

### 7.2. Chính sách tenant cơ bản

Giả sử backend đã xác thực actor và kiểm tra quyền hoạt động trong tenant. Backend đặt `app.tenant_id` cho transaction được kiểm soát. So sánh mẫu:

~~~sql
tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
~~~

Khi setting không tồn tại, `current_setting(..., true)` trả `NULL`; phép so sánh thông thường không cho ra `TRUE`. Nếu giá trị đặt vào không phải UUID hợp lệ, truy vấn có thể lỗi: backend phải kiểm tra định dạng và không chấp nhận input tùy ý.

~~~sql
CREATE POLICY orders_select_by_tenant
ON orders FOR SELECT TO app_runtime
USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);

CREATE POLICY orders_insert_by_tenant
ON orders FOR INSERT TO app_runtime
WITH CHECK (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);

CREATE POLICY orders_update_by_tenant
ON orders FOR UPDATE TO app_runtime
USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);

CREATE POLICY orders_delete_by_tenant
ON orders FOR DELETE TO app_runtime
USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
~~~

### 7.3. `USING` và `WITH CHECK` khác nhau thế nào?

| Thao tác | Biểu thức | Nghĩa |
|---|---|---|
| `SELECT` | `USING` | Dòng nào hiện ra khi đọc |
| `DELETE` | `USING` | Dòng nào có thể bị xóa |
| `UPDATE` | `USING` | Dòng **hiện tại** nào được phép sửa |
| `UPDATE` | `WITH CHECK` | Dòng **sau cập nhật** phải hợp lệ |
| `INSERT` | `WITH CHECK` | Dòng **mới** phải hợp lệ |

Nếu chỉ kiểm tra dòng hiện tại mà không kiểm tra trạng thái sau cập nhật, một user có thể cố sửa `tenant_id` để chuyển dòng sang tenant khác. `WITH CHECK` giúp ngăn tình huống đó trong policy đã minh họa. Ngoài RLS, nên hạn chế những cột được phép cập nhật theo API/DB permissions.

Trong PostgreSQL, UPDATE/DELETE có thể còn chịu tác động của quyền hoặc policy SELECT trong những cách truy cập liên quan. Khi kiểm thử, hãy phân biệt không thấy dòng, không đủ quyền thao tác và vi phạm điều kiện `WITH CHECK`.

### 7.4. Context theo transaction và ranh giới tin cậy

~~~sql
BEGIN;

-- $1 là UUID tenant được backend xác minh và ủy quyền,
-- không phải giá trị user tự gửi mà được tin ngay.
SELECT set_config('app.tenant_id', $1, true);

SELECT id, status, placed_at
FROM orders
WHERE id = $2;

COMMIT;
~~~

Tham số `true` làm setting tồn tại ở **scope transaction**. Tuy nhiên:

- Context phải được đặt từ **danh tính và membership tin cậy** trước khi query.
- Tất cả query trong request phải dùng transaction/connection đã đặt context đúng.
- Connection pool, ORM và transaction pool không được làm lẫn ngữ cảnh giữa request.
- Phải kiểm tra hoạt động của background job và các đường DB access khác.
- Role này không được để client không tin cậy chạy SQL trực tiếp.

**Rất quan trọng:** `app.tenant_id` chỉ là custom setting; PostgreSQL **không tự chứng thực nó là tenant của người dùng**. Một actor có quyền SQL với role này có thể tự đặt GUC. Đây chỉ là hàng rào phù hợp khi backend giữ độc quyền kết nối SQL và đặt context đúng. Nếu có untrusted direct SQL access, phải dùng mô hình xác thực/ủy quyền ở DB chặt hơn, không dựa vào GUC do caller tự khai.

### 7.5. Tenant-level RLS chưa đủ cho assignment

Chính sách trên mới giới hạn **tenant**, không tự giới hạn nhân viên A1 chỉ đọc những đơn được giao trong tenant A. Quy tắc nghiệp vụ cần bổ sung:

~~~text
same_tenant
AND (
  actor_is_customer_owner
  OR active_support_assignment
  OR approved_team_scope
)
AND purpose_allows_action
~~~

Có thể áp ở service/authorization layer hoặc mở rộng policy database với quan hệ phân công có kiểm soát. Khi đặt điều kiện qua bảng khác trong RLS, cần xem **quyền bảng tham chiếu, hiệu năng, recursion và trạng thái phân công**. Không coi cờ `is_agent=true` do frontend truyền là chứng cứ.

### 7.6. Rủi ro khi thêm nhiều RLS policy

Trong PostgreSQL, các policy permissive phù hợp có thể kết hợp bằng **OR**, trong khi restrictive policy áp dụng theo cơ chế khác. Ví dụ:

~~~text
Policy A: tenant_id == trusted_tenant
Policy B: status == 'SHIPPED'

Nếu B cũng là một permissive policy chung, OR
có thể cho đọc các đơn SHIPPED của tenant khác.
~~~

Không thêm `USING (true)` hoặc policy “tạm cho xem tất cả” để giải quyết lỗi quyền. Cần xem toàn bộ policy hiệu lực, cấu hình role và kiểm thử với nhiều tenant trước khi triển khai.

## 8. Giới hạn của database RLS

RLS là hàng rào mạnh cho đường query chịu policy, nhưng **không tự bảo vệ**:

- File CSV/JSON đã export.
- Data mart, replica hoặc index được truy cập bằng quyền khác.
- Cache trả từ tầng application.
- Dữ liệu gửi tới nhà cung cấp AI/OCR hoặc đối tác.
- Những câu truy vấn chạy bằng superuser, `BYPASSRLS` hoặc view/function có ngữ cảnh quyền khác.
- Trường nhạy cảm nằm trong một dòng được phép đọc.
- Thống kê nhóm nhỏ hoặc query có thể gây suy luận.
- Việc dùng dữ liệu hợp lệ theo row scope nhưng sai mục đích.

### 8.1. View và SECURITY DEFINER cần kiểm tra riêng

View/function có thể thay đổi ngữ cảnh quyền. Với PostgreSQL cần xem người sở hữu view, chính sách của bảng nguồn, thuộc tính `security_invoker` khi phiên bản hỗ trợ, và `SECURITY DEFINER` function. Một function có quyền definer cao có thể đọc khác với caller; phải quản lý quyền thực thi, tham số và `search_path`.

Không mặc định **mọi view tự sử dụng RLS theo user gọi**. Kiểm thử đường truy vấn thật với role ứng dụng.

### 8.2. RLS không che trường dữ liệu

Một agent được xem đúng đơn vẫn có thể nhận `delivery_address` và `phone` nếu query chọn tất cả cột. Cần projection/view/column privileges và masking **trước API response**, không chỉ che trên UI.

### 8.3. Suy luận và side channels

Query thống kê, số lượng bản ghi trong nhóm rất nhỏ, kết quả khác biệt sau một điều kiện lọc, hoặc một số thông báo lỗi constraint có thể tiết lộ thông tin ngoài mục tiêu. RLS không phải giải pháp đầy đủ cho mọi **inference risk**. Cần disclosure review và kiểm tra cả đầu ra tổng hợp.

## 9. Thiết kế API: truy vấn theo scope trước khi trả dữ liệu

Một anti-pattern:

~~~text
order = repository.findById(request.orderId)
if order.tenantId != trustedTenant:
    return DENY
return order
~~~

Cách này đã kiểm tra quyền trước khi trả nhưng vẫn **nạp dòng ngoài phạm vi vào application**, nơi ORM, debug log, cache hoặc trace có thể tiếp cận. Nên đưa điều kiện scope vào truy vấn đáng tin khi có thể và giữ thêm kiểm tra nghiệp vụ ở service.

### 9.1. Đọc đúng tenant

~~~sql
SELECT id, status, placed_at
FROM orders
WHERE id = :requested_order_id
  AND tenant_id = :trusted_tenant_id;
~~~

`trusted_tenant_id` đến từ context được xác thực/ủy quyền, không phải query string tùy ý. Nếu có DB RLS, biểu thức này là **lớp bổ sung**, không thay thế chính sách tại DB.

### 9.2. Đọc theo assignment đang hiệu lực

Giả sử có `support_assignments(tenant_id, order_id, agent_id, assignment_status)`:

~~~sql
SELECT o.id, o.status, o.placed_at
FROM orders AS o
WHERE o.id = :requested_order_id
  AND o.tenant_id = :trusted_tenant_id
  AND EXISTS (
      SELECT 1
      FROM support_assignments AS a
      WHERE a.order_id = o.id
        AND a.tenant_id = o.tenant_id
        AND a.agent_id = :trusted_actor_id
        AND a.assignment_status = 'ACTIVE'
  );
~~~

Đây chỉ là một cách biểu diễn quan hệ; còn cần kiểm tra vai trò, purpose, trạng thái ticket và việc có được xuất dữ liệu hay không. Backend không lấy `trusted_actor_id` từ request body để cấp quyền.

### 9.3. Danh sách, lọc, phân trang

~~~sql
SELECT id, status, placed_at
FROM orders
WHERE tenant_id = :trusted_tenant_id
  AND status = :requested_status
ORDER BY placed_at DESC, id
LIMIT :page_size
OFFSET :page_offset;
~~~

Nếu ứng dụng yêu cầu assignment, query danh sách cũng phải có điều kiện tương ứng. **Không** tải tất cả rồi lọc trong Java sau phân trang: vừa xử lý dữ liệu dư, vừa tạo count/trang sai và tăng rủi ro lộ dữ liệu. Giới hạn `page_size` để tránh người dùng có quyền một số dòng thu thập không cần thiết hàng loạt.

## 10. Kiểm soát CRUD và thao tác nhạy cảm

| Action | Điều phải bảo vệ | Lỗi thường gặp |
|---|---|---|
| SELECT | Dòng được phép + trường cần thiết | Thiếu tenant/assignment |
| INSERT | Dòng mới thuộc tenant và quan hệ hợp lệ | Client tự chọn tenant khác |
| UPDATE | Dòng cũ có quyền, trạng thái mới vẫn đúng | Đổi tenant/owner để chiếm quyền |
| DELETE | Dòng được phép và quy trình retention cho phép | Cho xóa tất cả vì có role hỗ trợ |
| EXPORT | Row scope, field scope, purpose, recipient | Export dùng query riêng không kiểm tra |
| SHARE | Bên nhận và onward transfer được duyệt | Chia sẻ link toàn dữ liệu thay vì một phần |

### 10.1. Thao tác đổi owner, tenant và label

Người được phép cập nhật `status` không tự được sửa `tenant_id`, `created_by`, `owner_id` hoặc `classification`. Nên có endpoint chuyên biệt, field allowlist, kiểm tra trạng thái trước/sau, role có thẩm quyền và audit. Một change thuộc loại phân quyền có thể cần reviewer tách biệt.

### 10.2. DELETE không bỏ qua retention

Có quyền thao tác DELETE không nghĩa dữ liệu được phép xóa ngay trong mọi trường hợp. Cần xét nghĩa vụ giữ hợp lệ, legal hold khi có, bản sao/backup, yêu cầu xóa và bằng chứng xử lý theo vòng đời. Không tự xóa dữ liệu bắt buộc phải giữ, cũng không giữ dữ liệu vô hạn chỉ vì khó xóa ở downstream.

**Quy tắc trung tâm của phần nền tảng:** Giới hạn quyền theo dòng phải được thực thi cùng với quyền theo trường và mục đích; khi dữ liệu rời DB gốc, mỗi điểm nhận cần kiểm soát độc lập.


## 11. Kết hợp row scope với tối thiểu hóa trường, nhãn và mục đích

Một bản ghi được phép đọc **không đồng nghĩa tất cả trường trong bản ghi đó đều cần thiết**. Cần ba quyết định tách biệt:

1. **Row scope:** actor có quyền với bản ghi này không?
2. **Field scope:** tác vụ cần những trường nào; trường nào phải ẩn hoặc masking?
3. **Purpose và recipient:** được sử dụng/đưa đầu ra cho ai, theo mục đích nào?

### 11.1. Ví dụ chính sách cho dịch vụ giao hàng

~~~yaml
contract_id: active-shipment-lookup
source: commerce.orders
recipient: approved_shipping_provider
purpose: order_delivery
row_scope:
  provider_assignment: required
  tenant_isolation: required
  shipment_status_in: [READY_FOR_DISPATCH, IN_TRANSIT]
allowed_output_fields:
  - shipment_ref
  - delivery_contact
  - delivery_address
  - delivery_instructions_if_needed
prohibited_fields:
  - full_order_history
  - payment_reference
  - negotiated_discount
  - unrelated_customer_profile
classification:
  effective_output: restricted
controls:
  row_scope_before_projection: required
  recipient_authorization: required
  raw_payload_logging: prohibited
  onward_transfer_review: required
lifecycle:
  retention_ref: policies/delivery-provider
  deletion_or_restriction_review: after_delivery_purpose
~~~

Đây là **hợp đồng dữ liệu minh họa**, không phải policy engine chạy sẵn. `provider_assignment` phải được xác minh từ cơ sở dữ liệu hoặc hệ thống ủy quyền đáng tin, không chỉ so sánh chuỗi được gửi trong request.

Nếu một đơn đã chuyển sang provider khác, quyền cũ có thể phải được thu hồi. Đồng thời, một provider có quyền xem địa chỉ của shipment cụ thể vẫn **không được tự dùng dữ liệu đó cho quảng cáo hoặc lưu mãi** khi mục đích giao hàng kết thúc.

### 11.2. Masking trước khi truyền dữ liệu

Một agent chăm sóc khách hàng có thể được xem trạng thái đơn nhưng chỉ cần phần cuối số liên hệ, ví dụ `***0321`. Masking phải diễn ra tại service/API hoặc nguồn dữ liệu thích hợp **trước khi bản rõ đi tới client**, không chỉ bằng CSS trên UI.

### 11.3. Dữ liệu phái sinh cũng cần phân loại riêng

Một bảng doanh thu tổng hợp không chứa tên/email có thể ít nhạy cảm hơn các bảng nguồn, nhưng vẫn phải xem xét khả năng suy luận khi một nhóm chỉ có một khách hàng, khả năng JOIN với dữ liệu khác và mục đích/recipient của báo cáo. **RLS trên nguồn không tự quyết định nhãn hoặc quyền của output phái sinh.**

## 12. Row-level access tại các điểm sao chép và chuyển dữ liệu

Một hệ thống có thể kiểm soát tenant ở primary DB rất tốt nhưng vẫn lộ dữ liệu khi đưa sang kho khác.

| Vị trí/luồng | Lỗ hổng thường gặp | Biện pháp kiểm soát |
|---|---|---|
| **BI/warehouse** | Data mart copy nguyên bảng nhiều tenant, không có row filter | Aggregate/projection từ nguồn, quyền trên dataset đích |
| **Search index** | Kết quả tìm kiếm trả chunk của tenant khác | Filter đáng tin trước truy xuất, quyền theo document/chunk |
| **Vector/RAG** | Retrieval không giới hạn tenant, LLM đã nhận context trái quyền | Authorization trước retrieval và kiểm tra output |
| **Cache** | Cache key chỉ theo `order_id` | Scope tenant/actor và revalidate quyền thích hợp |
| **Queue/DLQ** | Event chép cả hồ sơ khách hàng và tồn tại lâu | Payload tối thiểu, consumer scope, retention |
| **API export** | Endpoint CSV dùng query không qua policy của UI | Cùng row authorization, field allowlist và recipient review |
| **SaaS/partner** | Bên nhận giữ bản sao ngoài assignment | Data map, contract, kiểm soát onward transfer và lifecycle |
| **Application log/APM** | Raw response hoặc ID/PII bị ghi khi debug | Log metadata tối thiểu, không log bản rõ |
| **QA/development** | Clone production có toàn bộ tenant | Synthetic data, ngoại lệ có phạm vi và thời hạn |
| **Backup/restore** | Policy/assignment cũ xuất hiện khi khôi phục | Restore gate, tái áp ACL/label và deletion records |

### 12.1. Export là một loại quyền riêng

Một nhân viên có quyền xem 10 đơn để xử lý ticket không tự được quyền tải cả danh sách 10.000 đơn của tenant. Quyền `view`, `bulk_read`, `export` và `share` nên được xem là **những hành động khác nhau**.

Trước khi xuất:

- Xác minh row scope của actor tại thời điểm export.
- Áp projection và masking cần thiết.
- Xác minh purpose và người nhận.
- Xác định nhãn **file đầu ra** và retention.
- Ghi `copy_id`, địa điểm nhận và owner.
- Tránh presigned URL/link công khai dài hạn nếu không phù hợp.

### 12.2. BI cần tổng hợp thay vì bản sao chi tiết khi có thể

~~~sql
SELECT
    DATE_TRUNC('month', placed_at) AS report_month,
    COUNT(*) AS order_count,
    SUM(order_total) AS revenue_total
FROM authorized_orders_for_reporting
WHERE placed_at >= :period_start
  AND placed_at < :period_end
GROUP BY DATE_TRUNC('month', placed_at);
~~~

`authorized_orders_for_reporting` là tên nguồn **đã áp chính sách row scope** cho mục đích báo cáo, không phải bảng được cung cấp sẵn. Cú pháp `DATE_TRUNC` phụ thuộc DB. Với số liệu tổng hợp, vẫn phải đánh giá nhóm nhỏ hoặc các query có thể suy luận trước khi mở cho người nhận rộng hơn.

### 12.3. Không tự động chuyển nhãn Public sau khi export

CSV hoặc file đã mã hóa vẫn có thể chứa thông tin Confidential/Restricted. Cơ chế gắn nhãn và quyền của database nguồn **không tự đi theo file**. Registry/manifest và enforcement ở nơi nhận phải bảo vệ bản sao như dữ liệu thực.

## 13. Service accounts, admin và quyền truy cập khẩn cấp

Một số hoạt động có căn cứ cần scope rộng hơn end user: migrate schema, backup, khôi phục dịch vụ, điều tra bảo mật hoặc job phân tích đã phê duyệt. Nhưng **không nên dùng một tài khoản toàn quyền cho mọi dịch vụ**.

| Vai trò | Phạm vi phù hợp | Điều cần tránh |
|---|---|---|
| End user | Dữ liệu của tài khoản/quan hệ được phép | Xem tất cả chỉ vì biết ID |
| Support agent | Ticket/đơn được phân công | Toàn bộ tenant dù không có nhiệm vụ |
| Supervisor | Nhóm và nghiệp vụ được duyệt | Quyền vô hạn trong mọi hệ thống |
| Finance/BI | Dataset/phạm vi reporting, ưu tiên aggregate | Raw export toàn khách hàng |
| Carrier service | Shipment được phân cho provider | Đọc toàn bộ lịch sử giao dịch |
| DB migration | Schema change có kiểm soát | Tài khoản migration dùng cho API |
| Security responder | Phạm vi vụ việc và thời gian được duyệt | Break-glass không giới hạn |
| Backup service | Snapshot và DR cần thiết | Tài khoản backup thành kênh đọc nghiệp vụ |

### 13.1. Break-glass có kiểm soát

Một quy trình truy cập khẩn cấp nên có:

1. Mục đích, case ID và dữ liệu cần đọc.
2. Thẩm quyền phê duyệt hoặc cơ chế hậu kiểm đúng quy trình khẩn cấp.
3. Phạm vi giới hạn và thời hạn.
4. MFA/kiểm soát danh tính phù hợp với rủi ro.
5. Audit độc lập và cảnh báo sử dụng.
6. Thu hồi quyền và review sau khi hoàn tất.

“Là admin” không đồng nghĩa có mục đích hợp lệ để mở hồ sơ khách hàng. Với dữ liệu nhạy cảm, có thể cần tách người quản trị hạ tầng khỏi người được phép giải mã/đọc dữ liệu.

## 14. Khi quyền thay đổi: tenant membership, assignment và context

### 14.1. User thuộc nhiều tenant

Nếu một user được phép hoạt động trong nhiều tenant, tenant đang chọn phải được xác minh:

~~~text
requested_tenant = request.tenant_context

if requested_tenant not in trusted_memberships_for(actor):
    return DENY

effective_tenant = requested_tenant
scope_all_data_access(effective_tenant)
~~~

`requested_tenant` là **đề nghị của client**, không phải bằng chứng cấp quyền. Chỉ sau khi đối chiếu membership đáng tin, backend mới sử dụng làm context cho request/DB transaction.

### 14.2. Assignment có vòng đời

Khi một agent rời nhóm hoặc ticket được chuyển:

- Kiểm tra lại quyền ở các lần truy cập tiếp theo.
- Xem tuổi thọ của token, membership cache và session.
- Thu hồi hoặc hết hạn links/export được cấp trước đó khi phù hợp.
- Ngừng subscription/notification không còn thuộc quyền.
- Invalidate cache hoặc filter dùng danh sách assignment cũ.
- Giới hạn race giữa thay quyền và thao tác export/update.

Không có một khoảng thời gian thu hồi chuẩn cho mọi hệ thống. Phải xác định mức rủi ro và khả năng vận hành, nhưng **không giữ quyền vô hạn vì đã từng được phân công**.

### 14.3. Bảo vệ transaction context

Khi dùng PostgreSQL RLS với transaction-scoped context, cần kiểm tra:

- Mọi query dùng **đúng connection/transaction** đã đặt tenant.
- Request bị rollback hoặc exception không để context bị dùng sai ở request sau.
- Job nền không dùng tenant mặc định bất cẩn.
- Không trộn kết quả/cache của tenant A vào response tenant B.
- Connection pool và transaction pool đã được thử nghiệm bằng principal khác nhau.
- Nếu thiếu context, dữ liệu không bị trả về như trường hợp mặc định.

Một custom setting có thể bị caller có quyền SQL đặt lại; do đó giải pháp phải giữ ranh giới tin cậy từ identity đến DB và không cho untrusted client dùng role runtime để phát lệnh SQL tùy ý.

## 15. Audit và cảnh báo truy cập theo dòng

Audit nên ghi đủ thông tin để điều tra **ai, hành động gì, bản ghi nào, theo mục đích nào và kết quả ra sao**, đồng thời tránh tạo thêm bản sao PII hoặc nội dung thương mại mật.

~~~yaml
event_id: row-access-evt-0142
occurred_at: 2026-11-30T08:15:00Z
source_service: support-api
actor_ref: opaque-agent-42
tenant_ref: opaque-tenant-A
action: orders.read
resource_ref: opaque-order-1042
purpose_id: order_support
policy_version: row-access-v3
classification: confidential
authorization_outcome: denied
reason_code: no_active_assignment
raw_record_content_in_audit: false
~~~

Các ID tham chiếu và timestamp **vẫn có thể là dữ liệu liên kết cá nhân**; log cần có quyền đọc, retention và chính sách export thích hợp.

### 15.1. Sự kiện đáng cảnh báo

- Nhiều lần cố đọc record ngoài tenant.
- Một actor đọc nhiều bản ghi nhạy cảm vượt baseline hợp lệ.
- Runtime role mới được cấp `BYPASSRLS` hoặc quyền DB quá rộng.
- Chuyển quyền/tenant assignment bất thường trước khi export.
- Search index hoặc warehouse mất filter scope.
- Log hoặc backup bị phát hiện có bản rõ ở môi trường quyền rộng.

Không cần alert High cho **mọi lượt đọc Confidential hợp lệ**; nên kết hợp actor, action, purpose, outcome, volume và sensitivity để giảm cảnh báo nhiễu.

### 15.2. Không đồng nhất alert với sự cố đã xác nhận

Một attempt bị deny chưa chứng minh dữ liệu đã lộ. Nếu thiếu audit hoặc có đường bypass, việc không thấy event cũng không chứng minh không ai từng đọc. Cần ghi rõ trạng thái **đã xác minh**, **có thể ảnh hưởng** hoặc **chưa rõ**.

## 16. Hiệu năng, index và tính đúng đắn của policy

Row-level access có thể làm truy vấn thêm điều kiện hoặc đọc bảng phân công. Nếu thiếu index và cách thiết kế phù hợp, latency tăng khiến đội phát triển dễ muốn bypass. Giải pháp phải cải thiện query **mà không bỏ kiểm soát quyền**.

### 16.1. Index minh họa

~~~sql
CREATE INDEX orders_tenant_status_placed_idx
ON orders (tenant_id, status, placed_at DESC);
~~~

Nếu truy vấn theo tenant và ID, index khác có thể hợp lý. Cần xem `EXPLAIN`, khối lượng đọc, các pattern phổ biến và chi phí ghi/index thực tế. Không thêm index cho mọi cột vô điều kiện.

### 16.2. Chính sách join qua bảng assignment

Một row policy có subquery phức tạp có thể tốn tài nguyên và đôi khi cần quyền trên bảng tham chiếu. Hướng cải thiện:

- Rà lại mô hình quan hệ quyền, bổ sung index cho assignment.
- Lọc theo tenant trước khi đánh giá quan hệ chi tiết.
- Tách phạm vi quyền ổn định với context nghiệp vụ thay đổi nhanh.
- Kiểm soát cache quyền và invalidation khi assignment thay đổi.
- Test concurrency, recursion và transaction isolation khi policy đọc nhiều bảng.

Một bảng ACL đã tính sẵn có thể giúp hiệu năng, nhưng bản thân ACL cũng cần lifecycle khi quyền bị thu hồi; không để cache stale cấp thêm quyền.

### 16.3. Đếm và phân trang

`COUNT(*)` hoặc bộ thống kê có thể tiết lộ số lượng bản ghi của tenant khác nếu query không scope. Kết quả total count, facet và phân trang cần tôn trọng **cùng chính sách dòng** như danh sách kết quả.

### 16.4. Sharding không tự thay authorization

Đặt từng tenant trên shard riêng giúp cô lập ở một mức, nhưng một user trong tenant vẫn có thể không được quyền xem mọi ticket. Ngược lại, shared database không tự không an toàn nếu row-level controls được thiết kế và kiểm chứng tốt. Chọn kiến trúc theo threat model, workload và năng lực vận hành.

## 17. Kiểm thử Row-level access từ database đến API

### 17.1. Ma trận kiểm thử chức năng và bảo mật

| Ca kiểm thử | Actor và tình huống | Kỳ vọng |
|---|---|---|
| Đơn đúng tenant, đúng assignment | Agent A1 xem đơn A1 | Allow trong field scope |
| Đơn đúng tenant, sai assignment | Agent A1 xem đơn A2 | Deny/không có kết quả |
| Đơn khác tenant | Agent A1 xem đơn B1 | Deny, không lộ dữ liệu |
| ID đoán hoặc lấy từ URL khác | Agent A1 thử ID trái phạm vi | Không tiết lộ bản ghi |
| INSERT tenant khác | Tenant A tạo dòng tenant B | Bị chặn |
| UPDATE đổi tenant | Actor sửa `tenant_id` thành B | Bị chặn bởi policy/validation |
| DELETE ngoài phạm vi | Agent A1 xóa đơn không có quyền | Deny |
| List endpoint | API lọc/trang nhiều tenant | Chỉ dòng thuộc quyền |
| CSV export | Agent chỉ có quyền vài ticket | Không export vượt row/field scope |
| Search/vector | Query từ tenant A | Không lấy chunk tenant B |
| Thay assignment | Agent không còn nhiệm vụ | Quyền bị thu hồi theo chính sách |
| Connection pool | Request A rồi request B | Không lẫn tenant context |
| Thiếu tenant context | Role runtime truy vấn | Không trả dòng |
| DB bypass role | Runtime bị cấp `BYPASSRLS` | Kiểm tra cấu hình phát hiện lỗi |
| View/function đặc quyền | Runtime truy vấn đường view | Không vượt quyền kỳ vọng |
| Aggregation nhóm nhỏ | Finance query theo vùng | Không tiết lộ thông tin ngoài mục đích |
| Cache response | Tương tác tenant A/B cùng ID | Không lộ response cache giữa tenant |
| Backup restore | Snapshot chứa ACL cũ | Reapply current policy/deletion trước khi mở |
| Log truy cập | Denied request | Không ghi raw PII, payload hoặc secret |

### 17.2. Test bằng DB role giống production

Không chỉ chạy test bằng superuser, vì superuser có thể bypass RLS. Cần xác nhận:

- Role không có `BYPASSRLS`, không dùng quyền owner ngoài ý muốn.
- Policy đã `ENABLE` và `FORCE` khi thích hợp.
- Kết hợp permissive/restrictive policies không mở scope ngoài dự tính.
- `USING`/`WITH CHECK` được kiểm tra trên đúng CRUD.
- Role có `GRANT` hợp lý, tránh test thất bại vì thiếu quyền bảng thay vì RLS.
- View/function không làm bypass trái kỳ vọng.
- Connection setting/membership được đặt đúng và không chảy giữa transaction.

### 17.3. Bộ dữ liệu giả nhiều tenant

~~~yaml
test_case: cross_tenant_and_assignment
actors:
  agent_a1:
    tenant: tenant_A
    assigned_orders: [order_A1]
  agent_a2:
    tenant: tenant_A
    assigned_orders: [order_A2]
  agent_b1:
    tenant: tenant_B
    assigned_orders: [order_B1]
expected:
  agent_a1_reads_A1: allow
  agent_a1_reads_A2: deny
  agent_a1_reads_B1: deny
  agent_b1_reads_A1: deny
  agent_b1_reads_B1: allow
  missing_tenant_context: deny
  insert_other_tenant: deny
  change_tenant_on_update: deny
  export_outside_assignment: deny
~~~

Bộ test trên mô tả kỳ vọng **toàn hệ thống**. Chính sách RLS tenant-only ở mục 7 **không tự đáp ứng test A1/A2 trong cùng tenant**; để đạt, phải có kiểm soát assignment bổ sung ở database hoặc service và bảo đảm mọi đường đọc/export cùng áp.

## 18. Chọn database RLS hay scoped queries ở application?

| Tiêu chí | Database RLS | Scoped queries ở application |
|---|---|---|
| Bao phủ | Query qua role/table chịu policy | Code path có điều kiện scope |
| Nguy cơ quên filter | Giảm khi DB chịu trách nhiệm | Dễ có endpoint/repository thiếu predicate |
| Ngữ cảnh nghiệp vụ | Cần thiết kế policy/context ở DB | Dễ dùng workflow và permission store |
| Đặc quyền bypass | Owner, superuser, `BYPASSRLS`, view/function | Query trực tiếp bằng role rộng, code path khác |
| Tính di động | Phụ thuộc feature/semantics DB | Dễ dùng đa DB hơn nhưng phải kỷ luật |
| Hiệu năng | Policy và planner cần kiểm tra | ORM/query plan cũng phải kiểm tra |
| Dữ liệu ngoài DB | Không tự bảo vệ export/cache | Cũng cần kiểm soát đích riêng |
| Chứng minh đúng | Test DB role/policy/context | Test API/repository/authorization |

Một giải pháp thường phù hợp là **kết hợp hai tầng**: application hiểu actor và mục đích; DB giữ một hàng rào cách ly tenant/bản ghi; output được giảm cột; export, BI, cache, AI và các bản sao có kiểm soát riêng. Nếu database không hỗ trợ native RLS thích hợp, có thể dùng view hoặc query gateway đáng tin, nhưng phải chứng minh không có đường bypass.

## 19. Tình huống thực hành: SaaS đa tenant

Hệ thống thương mại có:

~~~text
tenants(tenant_id, display_name)

customers(
  customer_id, tenant_id, full_name, email, phone
)

orders(
  order_id, tenant_id, customer_id, created_by,
  status, order_total, placed_at
)

support_assignments(
  tenant_id, order_id, agent_id, assignment_status
)

delivery_shipments(
  shipment_id, tenant_id, order_id, provider_id, status
)

partner_terms(
  partner_id, tenant_id, negotiated_discount
)
~~~

Nhãn mẫu: `customers.email` và `phone` là Restricted; `orders.order_total` và `partner_terms.negotiated_discount` là Confidential; tổng hợp reporting cần đánh giá đầu ra riêng.

### 19.1. Sáu tình huống

**A — Cross-tenant IDOR:** Agent A1 thuộc tenant A gọi `GET /orders/ORD-B-001`. API đã xác thực agent, nhưng repository dùng `findById`.

**B — Cùng tenant, sai assignment:** Agent A1 xem đơn A2 trong tenant A. Tenant-only RLS cho phép truy vấn.

**C — BI export:** Finance chỉ cần tổng doanh thu theo tháng, nhưng job xuất toàn bộ `orders` có `customer_id` ra warehouse và CSV.

**D — DB context bleed:** Request tenant A đặt session-level setting; connection được tái sử dụng cho tenant B nhưng không reset.

**E — Restore:** Backup chứa assignment/label cũ và dữ liệu đã được yêu cầu xóa theo một quy trình hợp lệ. DR restore xong, API phục vụ ngay.

**F — AI retrieval:** Chatbot tìm kiếm trong vector index nhiều tenant, chỉ lọc kết quả sau khi đã gửi chunk cho mô hình.

### 19.2. Yêu cầu người học

1. Lập **ma trận actor × action × row scope × field scope** cho Support, Finance, Carrier và Admin.
2. Tìm lỗi trong mỗi tình huống, nêu rõ điểm **enforcement** cần thực hiện.
3. Thiết kế SQL hoặc RLS để ngăn đọc ngoài tenant, thêm chính sách assignment trong cùng tenant.
4. Giải thích tại sao ID khó đoán không thay thế authorization.
5. Thiết kế đầu ra tổng hợp cho Finance và đánh giá rủi ro nhóm nhỏ.
6. Nêu cách xử lý context trong transaction và test connection pool.
7. Vẽ data flow cho cache, BI, export, index, AI và backup; chỉ rõ nhãn, purpose, recipient và retention.
8. Đề xuất tối thiểu tám test qua CRUD, list, export, role runtime và search.
9. Thiết kế audit không chứa payload thật.
10. Nêu cách reapply policy và deletion records khi phục hồi backup.

### 19.3. Gợi ý giải pháp

| Tình huống | Ranh giới | Hướng xử lý |
|---|---|---|
| A | Tenant + bản ghi | RLS/row predicate và API authorization, deny ngoài scope |
| B | Assignment + purpose | Active assignment/team scope bên cạnh tenant |
| C | Row, field, recipient | Tổng hợp tại vùng được duyệt, giới hạn export và retention |
| D | DB execution context | Context tin cậy theo transaction, kiểm thử pool và đường SQL |
| E | Backup → primary | Restore vào vùng hạn chế, reapply ACL/label/deletion trước khi mở truy cập |
| F | Search/AI | Filter theo quyền trước retrieval, tối thiểu hóa context và kiểm tra output |

**Tiêu chí đạt:** kết quả phải chỉ rõ **người nào được truy cập dòng nào, làm hành động gì, với mục đích nào**, cùng bằng chứng kiểm tra. Một câu “thêm WHERE tenant_id vào mọi truy vấn” là chưa đủ khi chính sách còn assignment, export, quyền đặc biệt và dữ liệu phái sinh.

## 20. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra đăng nhập | Xem dữ liệu người khác | Authorization theo row/action |
| Chỉ xét role `support` | Mọi agent thấy mọi đơn | Tenant + assignment + purpose |
| Tin tenant trong URL/body | Actor tự chọn tenant khác | Identity/membership tin cậy |
| Truy vấn bằng `findById` rồi mới lọc | Dữ liệu trái quyền có thể vào cache/log | Scope tại query/DB và service |
| Runtime dùng superuser/BYPASSRLS | Policy bị bỏ qua | Role separation và test quyền thực tế |
| Bật RLS nhưng owner bypass | Query bằng owner không chịu policy | `FORCE` khi thích hợp, hạn quyền owner |
| Policy OR quá rộng | Lộ một nhóm dòng ngoài tenant | Review composition, test nhiều actor |
| Chỉ `USING` cho UPDATE | Trạng thái mới có thể vượt scope | `WITH CHECK` và field allowlist |
| Tin custom GUC như identity | Direct SQL client giả tenant | Không mở SQL cho caller không tin, auth DB phù hợp |
| Session context dính qua pool | Request B dùng tenant A | Transaction-scoped context và test |
| RLS được xem là masking | Trường dư vẫn lộ | Projection và field policy |
| UI lọc nhưng CSV export không lọc | Bản sao vượt phạm vi | Enforcement ở source và export |
| Search lọc sau retrieval | AI có thể thấy chunk trái quyền | Filter trước retrieval |
| Cache key không có scope | Rò dữ liệu giữa tenant | Scope-aware cache + revalidation |
| Admin được đọc tất cả vô điều kiện | Quá quyền và sai mục đích | Break-glass có thời hạn/audit |
| Bỏ qua quyền khi đổi assignment | Agent cũ tiếp tục truy cập | Revocation và cache invalidation |
| Bỏ kiểm tra thống kê nhóm nhỏ | Có thể suy luận dữ liệu cá nhân | Disclosure review |
| Backup restore dùng quyền cũ | Dữ liệu đã xóa/hạn chế xuất hiện lại | Restore gate và lifecycle |
| Audit ghi raw row | Log thành bản sao nhạy cảm | Chỉ metadata đủ mục đích |
| Test bằng superuser | Không chứng minh runtime RLS đúng | Test theo role, actor và code path thật |
| Bỏ index vì tập trung bảo mật | Policy chậm gây áp lực bypass | Tối ưu query mà giữ quyền |

## 21. Checklist triển khai Row-level access

- [ ] Có định nghĩa subject, resource, action, purpose và tenant scope.
- [ ] Identity, membership, assignment đến từ nguồn đáng tin, không chỉ request body.
- [ ] Thiếu context cần thiết thì deny/review thay vì mặc định cho qua.
- [ ] Quyền dataset/table không được coi là quyền xem mọi dòng.
- [ ] Tenant isolation và assignment/owner/team được kiểm soát riêng.
- [ ] Quyền theo dòng kết hợp với classification, field scope và masking.
- [ ] Các thao tác SELECT, INSERT, UPDATE, DELETE, export/share đều có quy tắc.
- [ ] Có kiểm tra dòng trước và sau UPDATE, đặc biệt với tenant/owner.
- [ ] API/repository lọc row scope trước khi trả dữ liệu hoặc bulk-load.
- [ ] Nếu dùng PostgreSQL RLS: `ENABLE`, policy đúng, `FORCE` khi cần.
- [ ] Runtime role không là superuser/`BYPASSRLS`/owner có thể bypass ngoài ý muốn.
- [ ] Rà kết hợp permissive/restrictive policy, view và `SECURITY DEFINER` function.
- [ ] Transaction context đặt từ nguồn tin cậy và không rò qua connection pool.
- [ ] Không xem custom GUC là xác thực DB độc lập cho caller có quyền SQL.
- [ ] Query list, phân trang, search, count và analytics tuân cùng row scope.
- [ ] Cache, queue, index, BI, AI và các bản sao có scope/retention tại đích.
- [ ] Export có field allowlist, recipient/purpose review và nhãn output.
- [ ] Admin/break-glass có thẩm quyền, giới hạn thời gian và audit.
- [ ] Quyền được đánh giá lại khi assignment, role hoặc mục đích thay đổi.
- [ ] Log/cảnh báo không chứa raw PII, secret hay dữ liệu bản ghi trái quyền.
- [ ] Có kiểm tra performance/index mà không xóa điều kiện authorization.
- [ ] Backup/QA/restore tái áp ACL, nhãn và deletion records theo chính sách.
- [ ] Bộ test có ít nhất hai tenant, nhiều agent cùng tenant, nhiều role và CRUD.
- [ ] Có test chống IDOR/BOLA, lọc list, export, search và view bypass.
- [ ] Quy trình theo dõi lỗi phân quyền và thay đổi policy có owner, version, bằng chứng.

**Điểm cần ghi nhớ:** *Row-level access* biến “có quyền truy vấn bảng” thành **“chỉ tiếp cận đúng những bản ghi phục vụ công việc được phép”**. Cách ly tenant là nền tảng nhưng chưa đủ: cần quan hệ phân công, mục đích, nhãn, masking và tối thiểu hóa trường. PostgreSQL RLS là một hàng rào hiệu quả khi role, policy và context được cấu hình đúng, nhưng các bản sao trong BI, cache, log, export, AI hay backup vẫn cần kiểm soát độc lập. Mục tiêu cuối cùng là **giảm thực chất số người, số dòng, số trường và số bản sao có thể bị truy cập**, với các bài kiểm thử xuyên hệ thống chứng minh điều đó.


