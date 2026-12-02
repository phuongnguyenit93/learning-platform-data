# Row-level và field-level authorization

> **Chương:** Truy cập và ủy quyền  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ mục đích và tối thiểu hóa dữ liệu tới minh bạch, quyền của chủ thể dữ liệu, Privacy by Design, chia sẻ, lưu giữ, xóa và đánh giá tác động.  
> **Trọng tâm:** Thiết kế và kiểm chứng quyền truy cập **đến từng bản ghi (row-level authorization)** và **từng trường dữ liệu (field-level authorization)**, theo danh tính, nhiệm vụ, mục đích, quan hệ với chủ thể dữ liệu và ngữ cảnh thực tế. Phân quyền phải được thực thi ở các lớp có khả năng trả/truy xuất dữ liệu, không chỉ ở giao diện.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **authentication**, **authorization**, **object-level access**, **row-level access**, **field-/column-level access**, **purpose limitation** và **quyền của chủ thể dữ liệu**.
2. Giải thích vì sao một role như `support` hoặc `instructor` chưa đủ để quyết định nhân viên được xem **bản ghi nào** và **những trường nào**.
3. Xây dựng mô hình **subject–action–resource–context–purpose** cho quyền truy cập ở nền tảng học trực tuyến, kể cả nhiều tenant và nhiều vai trò.
4. Thiết kế mặc định **deny**, **least privilege**, **need-to-know**, **segregation of duties** và quyền nâng cao tạm thời có kiểm soát.
5. Triển khai minh họa **PostgreSQL Row-Level Security (RLS)**, quyền đọc cột và các phép chiếu dữ liệu ở API; hiểu rõ giới hạn của từng lớp.
6. Bảo vệ thao tác **đọc, ghi, sửa, export, tìm kiếm, thống kê, GraphQL, cache, batch và tác vụ bất đồng bộ** mà không rò rỉ qua đường phụ.
7. Nhận diện lỗi **IDOR/BOLA**, cấp quyền quá rộng, `SELECT *`, overposting/mass assignment, filter ở frontend, rò thông tin qua count và trả lỗi.
8. Thiết kế **audit metadata, giám sát, review quyền, break-glass và JIT access** tương xứng với privacy của cả người học và nhân viên.
9. Viết ma trận kiểm thử âm tính (negative tests), kiểm tra cross-tenant và chứng cứ phân quyền trước khi phát hành.
10. Áp dụng mô hình vào một case study end-to-end, liên hệ với data minimization, retention, quyền dữ liệu và đánh giá rủi ro privacy.

## 1. Tình huống: đã đăng nhập nhưng vẫn nhìn thấy điểm của người khác

Một nền tảng học trực tuyến cung cấp API:

~~~http
GET /api/learners/20017/progress
Authorization: Bearer <valid-access-token>
~~~

Người học A đăng nhập hợp lệ và nhận dữ liệu tiến độ của mình. A thử thay `20017` bằng mã tài khoản B trong URL. Nếu API chỉ kiểm tra token hợp lệ mà không kiểm tra **quan hệ giữa A và bản ghi B**, A có thể đọc dữ liệu B. Đó là lỗi **Broken Object-Level Authorization (BOLA)**, thường biểu hiện dưới dạng **Insecure Direct Object Reference (IDOR)**.

Giả sử hệ thống đã sửa: A chỉ đọc được bản ghi của mình. Tuy nhiên API vẫn trả:

~~~json
{
  "learner_id": "learner-A",
  "course_id": "course-101",
  "completion_status": "COMPLETED",
  "last_activity_at": "2026-11-30T02:00:00Z",
  "internal_risk_label": "high",
  "staff_private_note": "Sensitive internal assessment",
  "billing_reference": "invoice-example-7"
}
~~~

A có thể được quyền xem **tiến độ của chính mình**, nhưng không mặc nhiên được xem mọi trường trong bản ghi. Tương tự, giảng viên có thể xem tiến độ học viên **trong lớp được phân công**, nhưng không cần xem thông tin thanh toán hoặc ghi chú hỗ trợ riêng.

> **Bài học:** Quyền truy cập có ít nhất hai chiều độc lập: **bản ghi nào** và **trường nào**. Việc một người được phép xem một bản ghi không có nghĩa họ được phép xem mọi dữ liệu chứa trong bản ghi đó.

Trong quản trị privacy, còn cần hỏi **để làm gì**: một nhân viên hỗ trợ có quyền theo case không được xem dữ liệu người quen chỉ vì tò mò.

## 2. Phân biệt xác thực, ủy quyền và mục đích sử dụng

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Authentication** | Người đang thực hiện yêu cầu là ai hoặc service nào? | Token được xác thực thuộc tài khoản A. |
| **Authorization** | Chủ thể này được thực hiện hành động gì trên tài nguyên nào? | A chỉ xem tiến độ của A. |
| **Row/object-level authorization** | Bản ghi/tài nguyên cụ thể có thuộc phạm vi được phép không? | Giảng viên xem học viên thuộc lớp đang phụ trách. |
| **Field/column-level authorization** | Những trường nào được phép đọc/ghi? | Support thấy trạng thái đồng bộ, không thấy ghi chú tâm lý riêng. |
| **Purpose limitation** | Việc dùng dữ liệu có phục vụ mục đích được tổ chức xác định và cho phép không? | Support tra cứu khi có ticket hỗ trợ hợp lệ. |
| **Data minimization** | Có cần từng trường dữ liệu và mức chi tiết đó không? | API trả mã lỗi và thời điểm sync thay vì toàn bộ hồ sơ. |
| **Data-subject rights** | Cá nhân có quyền yêu cầu/truy cập/sửa/xóa hay phản đối theo điều kiện nào? | Yêu cầu xuất dữ liệu của mình được đánh giá theo luật áp dụng. |

**Authentication thành công không đồng nghĩa authorization thành công.** Một request có token hợp lệ vẫn phải được kiểm tra quyền trên **object, trường, hành động và ngữ cảnh**.

### 2.1. Không đồng nhất các loại quyền

- Quyền của **người học với dữ liệu của mình** khác quyền của nhân viên Support.
- Quyền của **giảng viên với lớp được giao** khác quyền của giảng viên khác.
- Quyền **xem** khác quyền **sửa**, **xuất**, **chia sẻ**, **xóa**.
- Quyền kỹ thuật theo role không tự tạo **căn cứ hợp pháp** để xử lý dữ liệu cho mục đích mới.
- Consent/lựa chọn có thể kiểm soát một mục đích xử lý, nhưng không thay kiểm tra quyền của caller.

### 2.2. Ví dụ hai lớp cùng phải đạt

Một thao tác Support xem tiến độ người học có thể yêu cầu đồng thời:

1. Người thực hiện có role hỗ trợ đang hoạt động.
2. Có ticket hợp lệ được giao cho người đó.
3. Ticket gắn đúng người học cần tra cứu.
4. Hành động là loại được phép cho ticket.
5. Các trường trả về là những trường cần để hỗ trợ.
6. Hoạt động xử lý được thực hiện theo mục đích và điều kiện đã xác định.

Nếu thiếu bất kỳ điều kiện quan trọng nào, kết quả phải bị giới hạn hoặc từ chối phù hợp; không chỉ vì role `SUPPORT` mà trả toàn bộ bản ghi.

## 3. Row-level authorization là gì?

**Row-level authorization** quyết định **bản ghi nào** của một tập dữ liệu có thể được đọc hoặc thay đổi bởi một chủ thể trong một ngữ cảnh.

Ví dụ bảng `learner_progress` gồm:

| tenant_id | learner_id | course_id | status | score |
| --- | --- | --- | --- | --- |
| School-A | L1 | C101 | COMPLETED | 82 |
| School-A | L2 | C101 | IN_PROGRESS | 65 |
| School-B | L3 | C101 | COMPLETED | 91 |

Với tài khoản học viên L1, chỉ hàng tương ứng L1 có thể thuộc phạm vi. Với giảng viên School-A được giao lớp C101, có thể thấy những hàng L1, L2 theo nhiệm vụ được duyệt. Một giảng viên School-B không được dùng cùng tên khóa học `C101` để xem học viên School-A.

### 3.1. Ranh giới row phổ biến

- **Theo chủ sở hữu:** `learner_id == current_user`.
- **Theo tenant:** `tenant_id == current_tenant`.
- **Theo quan hệ:** người học thuộc lớp/khóa được giảng viên phụ trách.
- **Theo phân công công việc:** Support chỉ xem bản ghi gắn ticket còn hiệu lực.
- **Theo vùng hoặc tổ chức:** nhân viên vận hành chỉ phụ trách nhóm được giao.
- **Theo thời điểm:** quyền tạm chỉ có hiệu lực trong cửa sổ được duyệt.
- **Theo trạng thái nguồn dữ liệu:** bản ghi đang được giữ riêng do điều tra/hạn chế xử lý cần rule phù hợp.

**Tenant isolation không đồng nghĩa đủ quyền trong tenant.** Tất cả học viên School-A không đương nhiên được xem dữ liệu của nhau; một role quản trị tenant cũng có thể cần giới hạn theo nhiệm vụ.

### 3.2. Đọc và ghi có chính sách khác nhau

Người học có thể đọc tiến độ của mình nhưng không được tự sửa `score`. Một giảng viên có thể cập nhật kết quả cho lớp được phân công nhưng không thể chuyển học viên sang tenant khác.

Khi triển khai RLS, cần phân biệt:

- `SELECT`: những hàng được nhìn thấy.
- `UPDATE/DELETE`: hàng nào được phép tác động.
- `INSERT`: hàng mới được phép tạo với thuộc tính nào.
- **Kiểm tra giá trị mới sau UPDATE:** không chỉ kiểm tra hàng cũ, mà còn ngăn sửa `tenant_id` hoặc `learner_id` để dịch chuyển dữ liệu sang phạm vi khác.

## 4. Field-level authorization là gì?

**Field-level authorization** quyết định **thuộc tính nào** của một tài nguyên được phép đọc, tạo, sửa, xuất hoặc chia sẻ. Ở database quan hệ, người ta thường nói **column-level privileges** hoặc **column-level security**. Ở API/JSON/GraphQL, một field có thể là thuộc tính lồng nhau hoặc dữ liệu dẫn xuất không tương ứng một cột SQL duy nhất.

### 4.1. Ví dụ theo vai trò

| Trường | Người học sở hữu | Giảng viên đúng lớp | Support đúng case | Finance | Public |
| --- | --- | --- | --- | --- | --- |
| Mã khóa học | Xem | Xem | Xem theo case | Chỉ khi cần | Có thể hiển thị nếu công khai |
| Trạng thái hoàn thành | Xem | Xem đúng lớp | Xem theo case | Thường không cần | Không mặc định |
| Điểm số | Xem khi được công bố phù hợp | Xem theo nhiệm vụ | Không mặc định | Không | Không |
| Email liên hệ | Xem/chỉnh theo quyền | Không mặc định | Có thể chỉ thấy bản che | Chỉ khi cần giao dịch | Không |
| Thông tin hóa đơn | Theo quyền tài khoản | Không | Không | Theo giao dịch được giao | Không |
| Ghi chú hỗ trợ nội bộ | Không tự động | Không | Chỉ team được ủy quyền | Không | Không |
| Mã lỗi đồng bộ | Có thể hiển thị mức phù hợp | Có thể không | Xem theo case | Không | Không |
| Nhãn suy luận nhạy cảm | Theo quyền/điều kiện đã đánh giá, không mặc định | Không mặc định | Không mặc định | Không | Không |

Bảng mang tính minh họa. **Một field trong JSON có thể phải được tính từ nhiều nguồn**; cần xem quyền của tất cả dữ liệu nguồn và mức suy luận của kết quả.

### 4.2. Field-level **read** khác field-level **write**

- `GET /profile` có thể trả `display_name`, `timezone`.
- `PATCH /profile` có thể cho sửa `display_name`, `timezone`.
- Nhưng không được cho client tự gửi `is_admin=true`, `tenant_id=other`, `account_status=APPROVED` hoặc `risk_label=low`.
- Một người được xem điểm số không có nghĩa có quyền **sửa** điểm số.

Đây là lý do cần **allowlist riêng cho trường được đọc và trường được ghi**.

### 4.3. Masking và omitting khác nhau

**Masking:** hiển thị một phần có kiểm soát, ví dụ `t***@example.test`.  
**Omitting:** không trả trường đó trong response.  
**Deny:** từ chối cả thao tác vì người gọi không được phép.

Không có một lựa chọn đúng cho mọi API. Một chuỗi bị che vẫn có thể lộ thông tin nhận diện; phản hồi `null`, `hidden`, `403` hay việc tồn tại field cũng có thể tiết lộ **sự hiện diện** của dữ liệu. Hãy chọn semantics theo quyền và nhu cầu chức năng.

## 5. Tích hợp row-level và field-level: kiểm tra hai chiều

Một kết quả có thể được xem như giao của hai điều kiện:

~~~text
AllowedOutput(request) =
    AuthorizedRows(subject, action, context, purpose)
    projected to
    AuthorizedFields(subject, action, resource, context, purpose)

AND all applicable legal/policy conditions must be satisfied.
~~~

Đây là **mô hình khái niệm**, không phải một phép tính đảm bảo pháp lý. Đối với quyền **ghi**, còn cần kiểm tra các giá trị mới, quan hệ và quy tắc nghiệp vụ.

### 5.1. Ví dụ query an toàn theo ngữ cảnh

Giảng viên `T1` được phụ trách lớp `CLASS-7` trong tenant A, chỉ cần xem tiến độ môn học:

- **Row scope:** học viên có enrollment trong `CLASS-7` của tenant A.
- **Field scope:** mã học viên, mã bài, trạng thái, điểm đã công bố khi nhiệm vụ cho phép.
- **Action:** `VIEW_COURSE_PROGRESS`, không mặc nhiên `EXPORT_ALL` hoặc `EDIT_SCORE`.
- **Purpose:** quản lý hoạt động giảng dạy thuộc lớp được giao.
- **Temporal scope:** khi quyền phụ trách lớp còn hiệu lực.

Nếu giảng viên mất quyền phụ trách lớp, truy vấn kế tiếp phải đánh giá lại quyền chứ không dùng mã phiên dài hạn với danh sách học viên cũ.

### 5.2. Không chỉ lọc sau khi truy vấn đã trả toàn bộ

Một cách nguy hiểm:

~~~text
allRecords = database.selectAllLearners()
visibleRows = allRecords.filter(row => row.tenantId == currentTenant)
return visibleRows.map(row => removeSensitiveFields(row))
~~~

Dù response cuối được lọc, toàn bộ dữ liệu đã đi qua bộ nhớ, telemetry, cache và có thể log của ứng dụng. Hãy ưu tiên **đưa điều kiện quyền vào query/data access layer** và chỉ lấy trường cần thiết ngay từ nguồn, cùng một lớp kiểm tra phía API.

## 6. RBAC, ABAC, ReBAC: kết hợp thay vì chọn một nhãn duy nhất

| Cách tiếp cận | Quyền dựa trên | Điểm mạnh | Giới hạn nếu dùng riêng |
| --- | --- | --- | --- |
| **RBAC** | Vai trò như LEARNER, INSTRUCTOR, SUPPORT | Đơn giản, dễ quản lý quyền chức năng | Không tự xác định hồ sơ nào thuộc lớp/ticket |
| **ABAC** | Thuộc tính chủ thể, tài nguyên, hành động, ngữ cảnh | Biểu đạt tenant, thời điểm, trạng thái, mục đích | Cần thuộc tính đáng tin và policy kiểm thử được |
| **ReBAC** | Quan hệ giữa các thực thể | Quyền theo lớp, team, owner, assignment | Cần kiểm soát graph/quan hệ thay đổi, tránh link giả |
| **PBAC/purpose-based** | Mục đích xử lý được duyệt | Kết nối authorization với purpose limitation | Lý do client khai báo không đủ; cần enforcement và governance |

Thường kết hợp:

**RBAC** kiểm tra loại thao tác được giao → **ReBAC** xác định quan hệ với tài nguyên → **ABAC** xét tenant, trạng thái, thời gian và điều kiện → **field projection** giới hạn dữ liệu → **audit** ghi kết quả phù hợp.

### 6.1. Không biến `purpose` thành một chuỗi do caller tự đặt

Nếu request gửi:

~~~http
X-Access-Purpose: support
X-Case-Id: CASE-999
~~~

Server phải xác minh case tồn tại, còn hiệu lực, được giao cho caller và gắn đúng tài khoản. Nếu không, một người có thể đổi header để vượt giới hạn mục đích.

### 6.2. Authorization có thể cần nhiều nguồn sự thật

Hệ thống có thể cần:

- IAM/SSO xác nhận người dùng và role hiện hành.
- Tenant membership và quyền quản trị tenant.
- Enrollment/teaching assignment.
- Support case/incident registry.
- Purpose policy và danh mục dữ liệu.
- Quyết định quyền dữ liệu/hạn chế xử lý theo điều kiện áp dụng.

Nguồn thuộc tính nào chậm, lỗi hoặc không đồng bộ phải có **quy tắc fail-safe phù hợp**, nhất là truy cập dữ liệu nhạy cảm.

## 7. Kiến trúc quyết định quyền: PDP và PEP

**Policy Decision Point (PDP)** quyết định quyền; **Policy Enforcement Point (PEP)** buộc mọi hành động đi qua quyết định đó.

~~~mermaid
flowchart LR
    U["Người học / Giảng viên / Support"] --> AUTH["Authentication / Session"]
    AUTH --> API["Gateway + API"]
    API --> PEP["Authorization Enforcement"]
    PEP --> PDP["Policy Decision Point"]
    PDP --> IAM["Roles / Tenant Membership"]
    PDP --> REL["Enrollment / Class / Case Relations"]
    PDP --> CTX["Purpose + Context / Time"]
    PDP --> CLASS["Data Classification + Field Rules"]
    PEP -->|"Row predicate + field allowlist"| DB[("Database / RLS / Views")]
    PEP -->|"DENY"| ERR["Restricted Response"]
    DB --> SER["Response Projection"]
    SER --> U
    PEP --> AUD[("Audit Metadata")]
    DB --> SEARCH["Search / Cache / Export Controls"]
    SEARCH --> AUD
~~~

Sơ đồ không yêu cầu phải xây các microservice riêng. Ngay trong một ứng dụng đơn khối, **tách trách nhiệm quyết định quyền, truy vấn nguồn dữ liệu, projection và audit** giúp kiểm thử rõ hơn.

### 7.1. Không được thiếu điểm thực thi

Nếu API được bảo vệ nhưng dashboard BI hoặc job export đọc thẳng database bằng tài khoản quản trị không kiểm tra policy, phân quyền có **lỗ hổng đường vòng**.

Cần kiểm kê toàn bộ entry point:

- REST/GraphQL/gRPC.
- Admin console, support tools.
- Search index và autocomplete.
- BI/dashboard, notebook và data warehouse.
- Background jobs, event consumer, export worker.
- Cache và materialized views.
- Vendor API/console, object storage và pre-signed download links.
- Debug endpoints, logs và incident tooling.

### 7.2. Quyền nên được xác minh trước khi truy xuất

Thông thường luồng an toàn hơn là:

1. Xác thực caller và xác minh session.
2. Xác định resource/tenant từ nguồn tin cậy, không chỉ từ path do client khai.
3. Xác minh action và quan hệ.
4. Tính giới hạn row và field.
5. Truy xuất và project dữ liệu tối thiểu.
6. Ghi audit phù hợp về quyết định/kết quả.

Nếu dữ liệu quan hệ cần query để xác định quyền, thiết kế phải giới hạn truy vấn đó và không vô tình trả dữ liệu chưa được duyệt.

## 8. Triển khai minh họa PostgreSQL Row-Level Security (RLS)

PostgreSQL hỗ trợ **Row-Level Security** bằng chính sách `USING` và `WITH CHECK`, có thể bổ sung một lớp bảo vệ ở database.

### 8.1. Bảng minh họa

~~~sql
CREATE TABLE learner_progress (
    tenant_id uuid NOT NULL,
    learner_id uuid NOT NULL,
    course_id uuid NOT NULL,
    completion_status text NOT NULL,
    score numeric,
    staff_private_note text,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, learner_id, course_id)
);

CREATE INDEX learner_progress_tenant_learner_idx
    ON learner_progress (tenant_id, learner_id);
~~~

### 8.2. Chặn truy vấn ngoài tenant

~~~sql
-- Giả định role app_runtime không là owner, superuser
-- hoặc có thuộc tính BYPASSRLS.
ALTER TABLE learner_progress ENABLE ROW LEVEL SECURITY;

-- Bảo đảm cả table owner chịu RLS trong phạm vi tính năng này;
-- không làm superuser/BYPASSRLS mất quyền bypass.
ALTER TABLE learner_progress FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_progress_select
ON learner_progress
FOR SELECT
TO app_runtime
USING (
    tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
);

-- Chỉ ví dụ quyền đọc những cột cần cho use case này.
GRANT SELECT (
    tenant_id, learner_id, course_id,
    completion_status, updated_at
) ON learner_progress TO app_runtime;
~~~

**Giả định vận hành:** role `app_runtime` đã được quản trị/cấp quyền kết nối/schema thích hợp; nó không được là role có quyền bypass RLS. `GRANT SELECT` cột ở đây *không cấp* quyền xem `score` và `staff_private_note` cho role này. Ví dụ minh họa **tenant boundary**, chưa thể hiện đủ giới hạn **người học chỉ xem bản ghi của mình**.

### 8.3. Đưa tenant context từ server đáng tin cậy

~~~sql
BEGIN;

-- verified_tenant_id phải do tầng server xác định và kiểm tra.
SELECT set_config(
    'app.tenant_id',
    :verified_tenant_id,
    true
);

SELECT learner_id, course_id, completion_status, updated_at
FROM learner_progress;

COMMIT;
~~~

`set_config(..., true)` đặt cấu hình **cục bộ trong transaction**; hữu ích với connection pooling khi thực hiện đúng. Nếu không có context, biểu thức `NULLIF(...)` không tạo điều kiện allow. Tuy nhiên ví dụ **không đủ chống một caller chạy SQL tùy ý trong cùng session**, bởi custom setting có thể bị thay đổi nếu quyền thực thi SQL cho phép.

> **Cảnh báo:** Không dùng `app.tenant_id` do client tự cung cấp làm nguồn tin cậy. Nếu có SQL injection, quyền chạy truy vấn tùy ý hoặc kết nối dùng chung không kiểm soát, một cơ chế chỉ dựa vào custom session variable có thể bị vượt. Cần truy vấn tham số hóa, tầng ứng dụng kiểm tra tenant/quan hệ, role có quyền tối thiểu, an toàn connection pool và khi rủi ro đòi hỏi thì cân nhắc cơ chế ngữ cảnh/role cô lập mạnh hơn.

### 8.4. Một số giới hạn PostgreSQL RLS phải biết

- **RLS lọc hàng**, không tự che các cột: cần column grants, views hoặc API projection riêng.
- Table owner thường có thể bypass trừ khi `FORCE ROW LEVEL SECURITY`; superuser và role `BYPASSRLS` có thể bypass theo quyền đặc biệt.
- Role được dùng để chạy migration/admin không nên đồng thời làm role runtime đọc dữ liệu người dùng.
- Chính sách `SELECT` không thay chính sách `INSERT/UPDATE/DELETE`; cần đánh giá riêng `USING` và `WITH CHECK`.
- View hoặc function có quyền nâng cao cần được kiểm tra vì **ngữ cảnh quyền thực thi có thể thay đổi tác dụng của RLS**.
- Database RLS không bảo vệ dữ liệu **đã được export, cache hoặc sao chép** ở ngoài database.
- RLS theo tenant không thay authorization theo learner/class/case.

### 8.5. Không đặt niềm tin vào một policy duy nhất

Cần kết hợp:

**Tenant RLS** → bảo vệ đường biên khách hàng tổ chức.  
**Object/relationship policy** → chỉ bản ghi liên quan tới người học/giảng viên/case.  
**Column/field rules** → chỉ trả trường cần cho action.  
**API authorization** → kiểm tra đầu vào và ngữ cảnh.  
**Output review** → xác nhận payload, cache và export không rò dữ liệu.

## 9. RLS cho SELECT, INSERT, UPDATE và DELETE

Nhầm lẫn phổ biến là chỉ giới hạn dữ liệu **được đọc** nhưng để client tạo hoặc sửa bản ghi ngoài phạm vi.

### 9.1. Sự khác nhau giữa `USING` và `WITH CHECK`

Trong chính sách PostgreSQL RLS:

- `USING` xác định hàng hiện có được nhắm tới đối với những thao tác áp dụng.
- `WITH CHECK` kiểm tra hàng mới sau INSERT/UPDATE có được phép tạo/thay thành trạng thái đó không.

Ví dụ khái niệm:

~~~sql
CREATE POLICY tenant_progress_write
ON learner_progress
FOR UPDATE
TO app_runtime
USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
~~~

**Đây chỉ minh họa chính sách hàng.** Còn cần quyền `UPDATE` trên cột cụ thể, kiểm tra nghiệp vụ người được sửa điểm/trạng thái, quan hệ học viên và điều kiện tác vụ. Không dùng chính sách trên để mặc nhiên cấp quyền UPDATE rộng.

### 9.2. Ngăn thay khóa sở hữu

Một request kiểu:

~~~json
{
  "completion_status": "COMPLETED",
  "tenant_id": "different-tenant",
  "learner_id": "different-learner",
  "score": 100
}
~~~

không được cho phép cập nhật `tenant_id`, `learner_id`, `score` chỉ vì client gửi các trường ấy. Cần **write allowlist** cùng ràng buộc nguồn sự thật, ngay cả khi response projection đã hạn trường đọc.

### 9.3. Delete khác nghiệp vụ xóa dữ liệu cá nhân

Quyền kỹ thuật `DELETE` trên một row không tự xác định quyền xóa theo pháp luật, retention/ngoại lệ hoặc các bản sao ở warehouse, search index và vendor. Quy trình quyền dữ liệu có thể cần **quyết định được duyệt + tác vụ per destination + đối soát**, chứ không chỉ một câu SQL.

## 10. Column grants, views và API projection

Row-level và field-level cần phối hợp tại nhiều lớp:

| Cơ chế | Phạm vi hỗ trợ | Giới hạn |
| --- | --- | --- |
| **Database column grants** | Cho/không cho role đọc/ghi cột SQL | Khó biểu đạt quyền thay đổi theo từng case/người gọi nếu dùng role chung |
| **Database views** | Chỉ lộ trường/bản ghi được định nghĩa | Cần kiểm tra quyền owner/invoker và cách thực thi RLS; view không tự bảo đảm mọi context |
| **API projection / DTO** | Chọn trường theo use case và policy | Phải bảo vệ tất cả endpoint/serializer và các đường vòng |
| **GraphQL field resolvers** | Kiểm tra đến từng field/nested object | Nếu chỉ kiểm tra root resolver có thể rò qua nested fields |
| **BI semantic layer** | Lộ dataset/cột/tổng hợp phù hợp | Export, custom SQL và raw tables có thể vượt quyền |
| **Encryption/masking** | Giảm khả năng xem nội dung trong một số trường hợp | Không thay authorization, purpose control hoặc giới hạn dữ liệu ở kết quả suy luận |

### 10.1. Nên dùng DTO theo mục đích

Thay vì trả một entity `LearnerProfile` chứa toàn bộ thuộc tính cho nhiều role, thiết kế các đầu ra rõ ràng:

~~~text
LearnerSelfProgressView:
  course_id
  completion_status
  last_activity_at
  released_score_if_eligible

InstructorCourseProgressView:
  learner_display_ref
  course_id
  completion_status
  released_score_if_role_allows

SupportSyncDiagnosticsView:
  learner_reference
  relevant_course_id
  sync_status
  error_code
  last_sync_at

FinanceTransactionView:
  invoice_reference
  payment_status
  amount
~~~

Mỗi view gắn **row scope và field policy riêng**. Trường `released_score_if_eligible` cần xác định điều kiện học vụ; không mặc nhiên mọi giảng viên/tất cả thời điểm đều xem được.

### 10.2. Tránh `SELECT *` khi payload có dữ liệu nhạy cảm

Nếu một cột mới `health_disclosure` hoặc `private_note` được thêm vào entity, serializer dùng `SELECT *` / auto JSON mapping có thể vô tình trả dữ liệu chưa được review. **Allowlist rõ ràng** kết hợp schema regression tests giúp giảm rủi ro.

## 11. Thiết kế API object-level và field-level authorization

### 11.1. Endpoint cho người học

~~~http
GET /v1/me/courses/course-101/progress
Authorization: Bearer <access-token>
~~~

Server dùng danh tính **từ token đã xác minh** để tìm tiến độ của người học, không nhận `learner_id` tùy ý từ client. Dù vậy vẫn phải kiểm tra quyền theo course/tenant và chỉ trả field được phép.

### 11.2. Endpoint cho giảng viên

~~~http
GET /v1/instructor/classes/class-7/learners/learner-24/progress
Authorization: Bearer <access-token>
~~~

Server kiểm tra:

1. Giảng viên thuộc tenant hợp lệ.
2. Giảng viên còn được phân công `class-7`.
3. `learner-24` thật sự thuộc lớp đó theo thời điểm áp dụng.
4. Hành động xem tiến độ được phép theo vai trò.
5. Điểm/nhận xét chỉ hiển thị theo điều kiện được duyệt.
6. Không có thông tin tài khoản/tenant khác bị trả kèm.

### 11.3. Endpoint cho Support

~~~http
GET /v1/support/cases/case-241/sync-diagnostics
Authorization: Bearer <workforce-token>
~~~

Thay vì cho nhập tự do `learnerId`, case chứa tài khoản đã được xác minh; server kiểm tra assignment và trạng thái. Output chỉ gồm những trường cần debug.

### 11.4. Bảo vệ cả ID nằm trong body và query

IDOR/BOLA không chỉ ở URL path. Kiểm tra object-level cũng áp dụng cho:

- `?learner_id=...` và `?tenant_id=...`.
- Request body chứa danh sách IDs.
- Nested GraphQL query.
- Batch export với filter.
- WebSocket subscription.
- Upload/attach liên quan tài nguyên.
- File/object storage key hoặc signed download URL.
- Event consumer hoặc scheduled job.

## 12. Mã giả: kiểm tra quyền trước rồi chỉ lấy trường cần

~~~text
function getSupportDiagnostics(auth, caseId):
    actor = requireActiveWorkforceIdentity(auth)
    case = loadCaseMetadata(caseId)

    decision = authorize(
        subject = actor,
        action = VIEW_SYNC_DIAGNOSTICS,
        resource = case.targetLearner,
        context = {
            tenantId: case.tenantId,
            caseId: case.id,
            caseStatus: case.status,
            assignedStaff: case.assignedStaff,
            purposeId: "learner_support"
        }
    )

    recordMinimalAuthorizationAudit(
        actorReference = actor.auditRef,
        action = VIEW_SYNC_DIAGNOSTICS,
        caseReference = case.id,
        decision = decision.code,
        policyVersion = decision.policyVersion
    )

    if decision is not ALLOW:
        return FORBIDDEN

    data = queryDiagnosticsWithRowScope(
        tenantId = decision.tenantId,
        learnerId = decision.learnerId,
        courseScope = decision.courses
    )

    return projectFields(data, decision.readFieldAllowlist)
~~~

**Điểm quan trọng:** `loadCaseMetadata` tự nó cũng phải được bảo vệ: không để caller dò ID case của người khác để lấy email, tình trạng hỗ trợ hoặc tên người học. Nếu không có quyền đọc case, trả lỗi trung thực nhưng tránh tiết lộ thông tin ngoài phạm vi.

### 12.1. Đừng tin kiểu `isOwner` do client gửi

Client có thể gửi `"isOwner": true` hoặc `"purpose": "support"`; server phải tự kiểm tra quan hệ, nguồn quyền và policy. Các field khai báo tự do chỉ có thể dùng như **yêu cầu cần xác minh**, không phải bằng chứng có thẩm quyền.

### 12.2. Không trả full data rồi che ở frontend

Nếu API đã trả `private_note` và JavaScript chỉ không render field, dữ liệu vẫn hiện trong network, browser state, extension hoặc cache. Cần giới hạn **trước khi serialization** và tốt nhất ngay ở truy vấn.

## 13. Field-level **write**: chặn overposting và mass assignment

Một lỗi nghiêm trọng là dùng trực tiếp JSON do client gửi để cập nhật entity:

~~~text
learner = database.load(auth.userId)
mergeAllFields(learner, request.body)
database.save(learner)
~~~

Client có thể thêm những trường không xuất hiện trong UI như `is_admin`, `tenant_id`, `score`, `internal_note` hoặc `email_verified`.

### 13.1. Ví dụ allowlist

~~~text
function patchMyPreferences(auth, body):
    actor = requireAccountOwner(auth)

    allowed = {
        "display_name",
        "timezone",
        "interface_language"
    }

    rejectIfContainsFieldsOutside(body, allowed)

    sanitized = validateAndNormalize(body, allowed)
    updatePreferencesForAuthenticatedActor(actor.id, sanitized)
    return loadApprovedPreferenceView(actor.id)
~~~

Nên dùng **schema/DTO ghi riêng** và kiểm tra ở server. Chỉ bỏ qua silently những trường trái phép có thể làm khó phát hiện thao tác giả mạo; tùy API, từ chối rõ ràng có thể phù hợp hơn.

### 13.2. Kiểm tra giá trị và quan hệ

Dù field được phép sửa, giá trị vẫn phải hợp lệ:

- `timezone` thuộc tập giá trị phù hợp.
- `teacher_id`, `course_id` không được trỏ ra ngoài tenant/quyền.
- Trạng thái `certificate_published` có thể yêu cầu workflow phê duyệt.
- Điểm số và thông tin học vụ có quy trình riêng.
- Dữ liệu nhạy cảm không được tự đưa vào trường mô tả công khai.

### 13.3. PATCH khác PUT

Một API `PUT` có thể thay toàn bộ resource; nếu caller không được xem/sửa mọi field, nguy cơ **xóa hoặc ghi đè field bị ẩn** rất lớn. Cần tách use case và semantics cập nhật phù hợp; không buộc client gửi lại giá trị trường mà nó không được xem.

## 14. Field-level authorization ở GraphQL và dữ liệu lồng nhau

GraphQL cho client chọn field, vì vậy không thể dựa vào frontend “không hỏi trường nhạy cảm” để bảo vệ.

### 14.1. Truy vấn minh họa

~~~graphql
query {
  learner(id: "learner-24") {
    displayName
    progress {
      courseId
      completionStatus
      staffPrivateNote
    }
    invoices {
      amount
      billingAddress
    }
  }
}
~~~

Phải kiểm tra:

- Root `learner(id)` có được đọc không?
- Nested `progress` có áp row-level cho từng course/class không?
- `staffPrivateNote` có bị chặn dù parent `progress` được phép không?
- `invoices` thuộc scope và quyền riêng hay không?
- DataLoader/batch resolver có cache chứa kết quả người dùng khác không?

### 14.2. Introspection không thay kiểm tra field

Tắt GraphQL introspection có thể giảm khả năng khám phá schema trong một số bối cảnh, **không phải cơ chế authorization**. Người gọi vẫn có thể biết tên field qua client code hoặc tài liệu và gửi truy vấn trực tiếp.

### 14.3. Field error có thể rò dữ liệu

Response `null` kèm lỗi “Invoice exists but access denied” có thể tiết lộ sự tồn tại của hóa đơn. Thiết kế lỗi phải cân bằng **semantics API, khả năng hỗ trợ và hạn chế suy luận** theo rủi ro cụ thể.

## 15. Search, count, aggregate và các đường rò thông tin gián tiếp

Ngay cả khi bản ghi và trường bị chặn, người dùng vẫn có thể suy luận thông tin từ **số lượng, bộ lọc, sort, search suggestion hoặc phản hồi khác nhau**.

### 15.1. Những kênh rò thường gặp

| Kênh | Ví dụ rủi ro | Hướng kiểm soát |
| --- | --- | --- |
| **COUNT** | API trả “có 1 người đạt điểm cao” trong nhóm chỉ một học viên | Áp row scope trước aggregate, giới hạn báo cáo nhóm nhỏ |
| **Search autocomplete** | Gợi ý tên/email học viên ngoài phạm vi | Search index có authorization, không chỉ lọc detail |
| **Sort/filter** | Sắp xếp theo điểm bí mật dù trường điểm bị ẩn | Kiểm soát quyền đối với filter/sort trên field |
| **Existence response** | 403 khác 404 cho ID người khác làm lộ sự tồn tại | Error semantics nhất quán phù hợp |
| **Pagination total** | Tổng số bản ghi toàn tenant dù chỉ vài row được phép | Tính total sau row filter, tránh count ngoài scope |
| **Aggregates** | Báo cáo nhóm 1–2 người bị suy ra cá nhân | Ngưỡng nhóm, hạn truy vấn chênh lệch, quyền export |
| **Join across datasets** | Kết hợp hai bảng hợp lệ riêng để tạo thuộc tính nhạy cảm | Kiểm soát mục đích và quyền ở đầu ra dẫn xuất |
| **Timing/errors** | Thời gian/lỗi khác nhau tùy tài nguyên có tồn tại | Cân nhắc rủi ro side channel và kiểm thử |
| **Metadata file** | Tên file, đường dẫn, kích thước tiết lộ tài khoản | Không lộ object key/metadata ngoài scope |

### 15.2. RLS phải được áp trước aggregation

Query `COUNT(*)` trên một tập được lọc đúng scope có thể phù hợp. Nhưng nếu một endpoint sử dụng role bypass RLS rồi tính tổng toàn bộ dataset và chỉ ẩn chi tiết, **điều đó vẫn tiết lộ thống kê ngoài quyền**.

### 15.3. Tổng hợp không mặc nhiên là ẩn danh

Một dashboard hiển thị số người học một chủ đề đặc biệt tại một lớp chỉ có một người có thể dẫn tới nhận diện lại. Authorization cần kết hợp **data minimization, suppression, hạn truy vấn chênh lệch và giới hạn export** theo mục đích.

## 16. Multi-tenant: phân tách tổ chức và người dùng trong tổ chức

Ứng dụng SaaS có thể cung cấp dịch vụ cho nhiều trường học/doanh nghiệp. Một nguyên tắc quan trọng là **không để dữ liệu tenant A xuất hiện cho tenant B**.

### 16.1. Những lỗi điển hình

- Query có `learner_id` nhưng thiếu `tenant_id`.
- Backend tin `tenant_id` từ path/headers mà không kiểm tra membership.
- Một tài khoản thuộc hai tenant nhưng app dùng tenant đã chọn từ phiên trước.
- Search index lưu chung, filter sai hoặc thiếu ở autocomplete.
- Cache key chỉ có `learner_id` hoặc `course_id`, bỏ tenant và quyền.
- Scheduled export dùng service account có quyền toàn bộ nhưng không ràng buộc tenant job.
- Một GraphQL DataLoader tái sử dụng kết quả qua nhiều request.
- Vendor BI nhận dữ liệu thô của mọi tenant nhưng chỉ lọc trên dashboard.
- Chính sách RLS áp dụng ở DB chính nhưng không áp dụng cho bản sao warehouse.

### 16.2. Phải kiểm tra cả `tenant_id` và quan hệ

Một giảng viên trong School-A chưa chắc được quyền xem mọi học viên School-A. Ranh giới tenant giúp **cô lập tổ chức**, còn chính sách enrollment/assignment giúp **cô lập dữ liệu trong tổ chức**.

### 16.3. Chuyển tenant trong cùng một phiên

Nếu người dùng có nhiều vai trò/tenant, thao tác đổi tenant cần:

- Kiểm tra membership hiện hành.
- Gắn đúng context vào từng request.
- Cập nhật hoặc vô hiệu cache và token/claims khi cần.
- Không để background job của tenant cũ chạy trong context mới.
- Giới hạn session storage và dữ liệu UI còn sót.
- Ghi audit metadata cho thay đổi phạm vi khi cần.

## 17. Cache và materialized views: nơi quyền cũ dễ bị dùng lại

Một API có thể đúng tại thời điểm query DB nhưng trả dữ liệu sai từ cache:

~~~text
cache_key = "learner-progress:" + learnerId
~~~

Nếu learner ID không đủ phân biệt tenant, caller và quyền, nhiều người có thể nhận cùng một response đã được serialize với field nhạy cảm.

### 17.1. Hướng thiết kế

- Ưu tiên cache **dữ liệu thô đã phân loại** trong khu vực kiểm soát và **authorize/project lại** trước khi trả.
- Nếu cache response đã project, cache key phải phản ánh **scope quyền** và chiến lược invalidation thích hợp.
- Khi quyền, membership, case assignment hoặc trạng thái công khai đổi, cần hủy/refresh dữ liệu đã được phép xem trước đó.
- Không sử dụng một cache toàn cục cho các role có field allowlist khác nhau.
- Object storage và pre-signed URL cần TTL, phạm vi và điều kiện truy cập phù hợp; một URL đã phát có thể tiếp tục hoạt động đến khi hết hạn hoặc bị thu hồi theo khả năng hệ thống.

### 17.2. Tránh lưu `policy_version` mà quên hiệu lực

Gắn version vào cache có thể giúp invalidation, nhưng không đủ nếu có **quyền theo quan hệ thay đổi tức thời** hoặc ticket đã đóng. Cần xác định những thay đổi nào phải kiểm tra tại **điểm đọc**.

### 17.3. Materialized view/denormalized store

View báo cáo hoặc search index thường là **bản sao** của database. Nếu quyền row/field thay đổi sau khi đồng bộ, dữ liệu cũ có thể tiếp tục xuất hiện. Cần cập nhật index, áp filter đúng scope hoặc kiểm tra quyền tại response.

## 18. Background jobs, event consumers và service accounts

Một job nền thường chạy bằng service account có quyền rộng vì phải xử lý nhiều người dùng. Nếu không có **phạm vi công việc** rõ, có thể xảy ra lạm dụng hoặc rò dữ liệu ở quy mô lớn.

### 18.1. Job payload nên nêu phạm vi

~~~json
{
  "job_id": "job-example-081",
  "job_type": "GENERATE_CLASS_PROGRESS_SUMMARY",
  "tenant_ref": "school-a",
  "class_ref": "class-7",
  "requested_by_role_ref": "instructor-role-2",
  "authorized_purpose": "course_management",
  "approved_field_set": [
    "course_id",
    "completion_status"
  ],
  "authorization_context_ref": "restricted-decision-081"
}
~~~

Đây là JSON minh họa. `authorized_purpose` và `authorization_context_ref` **không được xem là đã đáng tin chỉ vì xuất hiện trong message**; consumer phải xác minh chữ ký/nguồn, policy, nhiệm vụ và thời hạn hoặc tra cứu lại context đáng tin theo thiết kế.

### 18.2. Kiểm tra quyền khi job thực hiện

Từ lúc người dùng yêu cầu export đến lúc worker chạy, giảng viên có thể đã mất quyền lớp, ticket Support đã đóng hoặc quyền JIT hết hạn. Cần chính sách rõ về **thời điểm quyết định có hiệu lực** và revalidation phù hợp.

### 18.3. Queue, DLQ và replay

Message có thể tồn lâu, bị retry hoặc reprocess. Tránh đưa **full hồ sơ nhạy cảm** vào payload; dùng reference và truy xuất qua policy. Khi replay, kiểm tra quyền/mục đích còn phù hợp, không tự dùng authorization snapshot cũ.

### 18.4. Service-to-service không phải quyền vô hạn

Một consumer được phép đọc bảng để tính gợi ý không được mặc nhiên trả toàn bộ dữ liệu qua endpoint mới. Service identity, action scope, data contract, recipient allowlist và audit phải được quản lý riêng.

## 19. Export, download và chia sẻ là những action độc lập

**Đọc một trang** khác **tải hàng nghìn bản ghi**. Cùng một bảng, nhưng quy mô và khả năng lan truyền dữ liệu khác hẳn.

### 19.1. Ma trận action

| Action | Điều kiện ví dụ | Rủi ro chính |
| --- | --- | --- |
| `VIEW_SUMMARY` | Role + row scope + field projection | Xem ngoài nhiệm vụ |
| `VIEW_DETAIL` | Quan hệ cụ thể, dữ liệu cần biết | Tiết lộ field nhạy cảm |
| `EDIT_PROGRESS` | Giảng viên được phân công, trường được phép ghi | Sửa điểm/trạng thái sai |
| `EXPORT_COURSE_SUMMARY` | Mục đích báo cáo, scope lớp, field allowlist | Tạo bản sao hoặc suy luận cá nhân |
| `EXPORT_PERSONAL_RECORDS` | Phê duyệt cao hơn, phạm vi và lý do rõ | Tập dữ liệu lớn ra ngoài hệ thống |
| `SHARE_CERTIFICATE` | Người dùng/chủ thể có quyền, scope người nhận | Công bố không mong muốn |
| `DELETE_PERSONAL_DATA` | Workflow quyền/retention được duyệt | Xóa nhầm hoặc thiếu bản sao |

### 19.2. Cấp quyền export cần thêm kiểm soát

Có thể cần **just-in-time approval**, giới hạn dòng/trường, TTL file, kiểm tra recipient, watermark/traceability phù hợp, nơi lưu được duyệt và bằng chứng tải. Không nên xem nút export ở UI là hàng rào duy nhất.

### 19.3. File có thể bị sao chép ngoài hệ thống

Sau khi người nhận đã tải một file được phép, việc thu hồi một link không chắc xóa được bản sao. Người dùng và người quản trị phải được thông báo **giới hạn thực tế** của tính năng chia sẻ/thu hồi.

## 20. Mục đích công việc và row-/field-level authorization

Dưới góc độ privacy, câu hỏi không chỉ là “người này có role Support không?” mà còn **“họ truy cập dữ liệu cho nhiệm vụ gì?”**

### 20.1. Gắn dữ liệu với case

Support có thể được phép:

- Xem thông tin lỗi đồng bộ của người học đã gửi case.
- Xem đúng khóa học/bài học được nêu trong case.
- Xem log kỹ thuật tối thiểu phục vụ khắc phục.
- Không xem lịch sử khóa học ngoài case hoặc dữ liệu giao dịch không cần.
- Không export danh sách người học vì mục đích kinh doanh riêng.

### 20.2. Mục đích phải được kiểm chứng, không chỉ được khai báo

Một trường `reason="support"` do nhân viên tự nhập không đủ. Kiểm tra assignment, case status, liên kết case–learner, chính sách và hành vi truy cập. Những trường hợp khẩn phải có workflow thay thế.

### 20.3. Không dùng authorization để thay quy trình quyền dữ liệu

Người học có thể yêu cầu truy cập dữ liệu của mình theo quyền được luật quy định. Nếu `self-service GET` không trả một số trường nội bộ, điều đó **không tự quyết định** những trường ấy có thuộc phạm vi yêu cầu quyền truy cập hay không. Rights workflow cần đánh giá riêng điều kiện, ngoại lệ và cách cung cấp.

## 21. JIT access, break-glass và vai trò quản trị đặc quyền

Một số công việc phải dùng quyền rộng hơn bình thường, nhưng không nhất thiết cần quyền đó **mọi lúc**.

### 21.1. Just-in-time access

Khi cần debug một trường hợp:

1. Tạo yêu cầu quyền gắn case/incident.
2. Xác định dataset và action cụ thể.
3. Có người/cơ chế phê duyệt đủ thẩm quyền.
4. Cấp quyền thời hạn ngắn, tự hết hạn.
5. Ghi audit metadata hành động trong khoảng quyền.
6. Review kết quả và thu hồi quyền sau nhiệm vụ.

### 21.2. Break-glass

Trong sự cố khẩn, role đặc biệt có thể bỏ qua một phần thủ tục thường ngày để bảo vệ hệ thống hoặc cá nhân. Nhưng cần:

- Định nghĩa tình huống khẩn được phép.
- Giới hạn hành động/phạm vi tối đa có thể.
- Yêu cầu lý do và mốc kích hoạt.
- Ghi audit có bảo vệ toàn vẹn.
- Review độc lập sau sự kiện.
- Thu hồi quyền tự động.
- Báo cáo misuse nếu dùng khẩn để tra cứu vì tò mò.

### 21.3. Quản trị viên và superuser

Database superuser hoặc tài khoản break-glass có thể vượt RLS. Phải **tách khỏi đường runtime bình thường**, quản lý credential, giám sát và chỉ sử dụng trong phạm vi có kiểm soát. Không nên chạy toàn bộ application bằng database owner/superuser.

## 22. Audit và bằng chứng kiểm chứng quyền truy cập

Một hệ thống phân quyền phải có khả năng giải thích **vì sao cho phép/từ chối** mà không sao chép toàn bộ dữ liệu cá nhân vào log.

### 22.1. Audit event minh họa

~~~json
{
  "audit_event_id": "authz-example-391",
  "actor_role_ref": "instructor-role-3",
  "actor_identity_ref": "restricted-workforce-identity",
  "action": "VIEW_CLASS_PROGRESS",
  "resource_type": "learner_progress",
  "resource_scope_ref": "class-7",
  "tenant_ref": "school-a",
  "purpose_id": "course_management",
  "decision": "ALLOW",
  "row_scope_policy": "assigned_class_only",
  "field_set_id": "instructor_progress_v2",
  "policy_version": "2026.11",
  "decision_at": "2026-11-30T03:00:00Z",
  "case_or_task_ref": "teaching-assignment-7"
}
~~~

Dữ liệu là ví dụ giả. `actor_identity_ref` và `resource_scope_ref` có thể liên kết tới cá nhân; chúng vẫn cần phân quyền và retention.

### 22.2. Ghi đúng mức, không log full row

Một audit có thể ghi:

- caller/role reference được bảo vệ;
- action, purpose, dataset/row scope;
- field set hoặc data category đã trả;
- policy version, quyết định, lý do có mã;
- mốc server, nguồn request, outcome;
- trường hợp ngoại lệ/JIT.

Không cần ghi nguyên điểm số, tài liệu cá nhân, token, mật khẩu hoặc full response chỉ để chứng minh policy đã kiểm tra.

### 22.3. Audit ALLOW không chứng minh mục đích nhân viên là hợp lệ

Một nhân viên có thể có role đúng nhưng tra cứu người quen không có nhiệm vụ. Cần liên kết case/task và review truy cập bất thường theo quy trình thích hợp. Không nên giám sát vô hạn hoặc tự kết luận sai phạm từ một truy vấn đơn lẻ.

### 22.4. Chứng cứ cần được phân biệt

- **Policy exists:** quy tắc đã được định nghĩa.
- **Policy deployed:** rule đang chạy ở API/DB.
- **Policy evaluated:** request đã qua kiểm tra.
- **Data actually exposed:** những field/bản ghi nào đã trả.
- **Access reviewed:** hành động được đối chiếu với nhiệm vụ khi cần.
- **Issue remediated:** lỗi được sửa và retest.

Một screenshot của trang quyền không chứng minh tất cả các lớp đã hoạt động.

## 23. Hiệu năng và vận hành: không đánh đổi isolation để nhanh hơn

Chính sách RLS và kiểm tra quan hệ có thể tăng chi phí query; tuy nhiên **tắt kiểm tra quyền để tối ưu latency là sai hướng**.

### 23.1. Cải thiện đúng cách

- Index các khóa thường lọc như `tenant_id`, `learner_id`, `class_id` khi có lợi.
- Đưa row scope vào query sớm để giảm số bản ghi phải xử lý.
- Tính trước quan hệ hoặc tạo view được quản trị khi phù hợp.
- Dùng cache an toàn có invalidation theo quyền.
- Test query plan trên dữ liệu đủ lớn nhưng không cần dùng dữ liệu cá nhân thật nếu có thể dùng dữ liệu giả tương đương.
- Giám sát latency và số lượng query bị từ chối theo metadata tối thiểu.
- Kiểm tra quyền khi ứng dụng phục hồi từ lỗi IAM/authorization service.

### 23.2. Tránh kiểu fail-open khi PDP lỗi

Nếu service xác định quyền không hoạt động, không tự mặc định cho phép truy vấn nhạy cảm để “giữ dashboard luôn sẵn”. Có thể trả lỗi tạm, chuyển sang dữ liệu ít nhạy cảm hoặc áp chính sách an toàn đã được phê duyệt. Cơ chế dự phòng cần được thử và ghi rõ.

### 23.3. Consistency và thay đổi quyền

Một giảng viên vừa bị gỡ khỏi lớp có thể tiếp tục nhận dữ liệu nếu cache/membership chưa đồng bộ. Xác định thời gian lan truyền quyền, trigger invalidation, mức chấp nhận và cách xử lý với dữ liệu nhạy cảm. Đối với trường hợp cần thu hồi ngay, không chỉ dựa vào TTL dài.

## 24. Multi-service, data warehouse và vendor

Một API production có thể kiểm tra row/field đúng, nhưng dữ liệu tiếp tục được nhân bản qua event, analytics và vendor.

### 24.1. Data map theo đường xử lý

~~~mermaid
flowchart LR
    APP["Web / Mobile / Admin"] --> API["API Authorization"]
    API --> RLS[("Relational DB + RLS")]
    API --> SER["Field Projection"]
    SER --> CACHE[("Response Cache")]
    API --> EVT["Approved Event Contract"]
    EVT --> BUS["Broker / DLQ"]
    BUS --> WH[("Warehouse / BI")]
    BUS --> REC["Recommendation Consumer"]
    WH --> EXP["Exports / Vendor"]
    REC --> FEAT[("Derived Features")]
    RLS --> SEARCH[("Search Index")]
    CACHE --> USER["Caller"]
    SEARCH --> USER
    EXP --> AUD["Rights / Retention / Audit"]
    FEAT --> AUD
~~~

Bảo vệ quyền truy cập ở một nguồn **không tự lan truyền** tới bản sao. Mỗi dataset và API downstream cần có policy, trường/row scope hoặc giới hạn mục đích phù hợp.

### 24.2. Data warehouse

Data Analyst có thể được phép xem báo cáo hoàn thành khóa học theo nhóm, nhưng không được truy vấn toàn bộ `learner_id` hoặc `staff_private_note`.

Cần quản lý:

- Raw tables và authorized views.
- Row/column policies tại BI.
- Query history, notebook và API tokens.
- Export và chia sẻ dashboard.
- Nhóm thống kê quá nhỏ, join giữa dữ liệu.
- Dữ liệu dẫn xuất có thể nhận diện lại.
- Review quyền khi người dùng đổi vai trò.

### 24.3. Vendor

Vendor có thể nhận dữ liệu từ một luồng do tổ chức phê duyệt, nhưng người dùng/vendor support không vì vậy được truy cập mọi bản ghi. Cần hợp đồng phù hợp, role và tài khoản kỹ thuật giới hạn, kiểm soát truy xuất, retention, hỗ trợ quyền dữ liệu và cơ chế đối soát.

**Thỏa thuận xử lý dữ liệu không thay thử nghiệm quyền ở API và console vendor.**

## 25. Phân quyền và quyền riêng tư của trẻ em, nhân viên, nhóm dễ bị tổn thương

Một dòng dữ liệu của trẻ em hoặc một trường suy luận nhạy cảm có thể gây hậu quả lớn khi lộ. Hãy đánh giá:

- Mức chi tiết và dữ liệu thực sự cần cho từng role.
- Có cần người đại diện hoặc quyền đặc thù theo luật áp dụng không?
- Giảng viên/trường học có quyền nào, quyền nào chỉ thuộc người học/đại diện?
- Nhân viên hỗ trợ có thể được xem thông tin nhạy cảm ở trường hợp nào?
- Cơ chế log/truy vết có thu thêm dữ liệu của người lao động quá mức không?
- Có cần review quyền độc lập hoặc giám sát truy cập nhạy cảm?
- Có chỗ nào dữ liệu nhạy cảm xuất hiện trong search, export, BI hoặc vendor?

Không mặc định dữ liệu của trẻ em phải hiển thị cho mọi người có role `INSTRUCTOR`; quan hệ lớp, chức năng và luật áp dụng rất quan trọng.

### 25.1. Đừng dùng field-level authorization để che thiếu minh bạch

Một hệ thống có thể che `internal_risk_label` với người học, nhưng nếu tổ chức sử dụng nhãn đó để ra quyết định quan trọng, cần đánh giá **mục đích, nghĩa vụ minh bạch, độ chính xác, quyền và biện pháp bảo vệ**. Việc không trả một field ở self-service API không tự giải quyết quyền của chủ thể dữ liệu hoặc nghĩa vụ khác.

## 26. Ma trận kiểm thử row-/field-level authorization

### 26.1. Các tình huống tối thiểu

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Người học A xem tiến độ A | Chỉ hàng và trường self-service được phép |
| A thay path thành learner B | DENY hoặc phản hồi không tiết lộ ngoài scope |
| A gửi `tenant_id` khác trong query/body | Server không tin scope do client tự chọn |
| Giảng viên xem học viên lớp được giao | Chỉ hàng của lớp/tenant phù hợp |
| Giảng viên xem lớp chưa được phân công | Không thấy bản ghi hoặc count ngoài scope |
| Giảng viên lọc/sort theo trường bị cấm | Từ chối/giới hạn theo field policy, không leak qua sort |
| Support đúng case xem diagnostics | Đúng learner, course và field tối thiểu |
| Support dùng case khác để tra learner B | Kiểm tra case–resource binding, từ chối |
| Support đóng case rồi truy vấn lại | Quyền theo case được thu hồi/đánh giá lại |
| Finance xem hóa đơn của giao dịch được giao | Chỉ các hàng/trường nghiệp vụ được phép |
| Một role được đọc nhưng gửi PATCH trường `score` | Reject do write allowlist |
| PATCH chứa `is_admin` hoặc `tenant_id` | Reject/mass-assignment blocked |
| GraphQL truy vấn nested `staffPrivateNote` | Field resolver chặn, kể cả root hợp lệ |
| Search/autocomplete tên learner khác tenant | Không lộ gợi ý/count/preview |
| Pagination trả `total_count` | Chỉ tính trong row scope có quyền |
| Dashboard aggregate nhóm một người | Quyền và kiểm soát suy luận được áp dụng |
| Cache key thiếu tenant/role | Test phát hiện rò, sửa scope/invalidation |
| Instructor mất quyền giữa các request | Request tiếp theo dùng quyền hiện hành |
| JIT hết hạn hoặc break-glass đóng | Không tiếp tục quyền cao, có audit phù hợp |
| Background export chạy sau khi quyền bị rút | Revalidation theo policy và mốc hiệu lực |
| Service account của batch không có context | Không tự mở rộng quyền ngoài scope job |
| RLS chạy bằng owner/BYPASSRLS role | Test phát hiện bypass đường runtime, cấu hình lại |
| SQL context từ client bị thay | Test ngăn arbitrary SQL hoặc giả mạo tenant context |
| Role không được đọc cột `private_note` | Database/API không trả dữ liệu dù client yêu cầu |
| Vendor/BI có bản sao dữ liệu | Kiểm tra phân quyền và data contract ở đích |
| Log lỗi của API DENY | Không ghi full row/token hoặc thông tin người khác |
| Khôi phục backup/cached view | Không làm sống lại quyền và phạm vi cũ |
| Export danh sách học viên | Scope, fields, recipient, TTL, owner và audit được kiểm tra |
| Rights request cho cá nhân | Workflow quyền dữ liệu riêng, không tự đồng nhất với self-service API |

### 26.2. Những bất biến quan trọng

~~~text
INVARIANT 1:
  Authentication success does not imply authorization to
  any arbitrary learner, tenant, class, case or dataset.

INVARIANT 2:
  The set of returned rows is a subset of rows allowed
  for the verified subject, action and context.

INVARIANT 3:
  The set of returned fields is a subset of fields allowed
  for that action and the applicable row scope.

INVARIANT 4:
  Write permissions are checked independently of read permissions,
  including new values and ownership/tenant changes.

INVARIANT 5:
  Search, aggregation, count, pagination, cache and export
  must not bypass the same applicable authorization boundaries.

INVARIANT 6:
  No client-controlled tenant, role, purpose or case value
  is trusted without authoritative server-side verification.

INVARIANT 7:
  Privileged service accounts, migration roles and emergency
  access are explicitly scoped, audited and reviewed.

INVARIANT 8:
  Authorized technical access alone does not authorize
  processing for an unrelated personal or business purpose.
~~~

Đây là các **mệnh đề định hướng kiểm thử**, không phải công thức chứng minh hoàn toàn. Cần kiểm tra cả đường phụ và môi trường thực tế.

## 27. Tình huống xuyên suốt: thiết kế quyền cho LearningHub đa tenant

### 27.1. Bối cảnh giả định

`LearningHub` phục vụ hai khách hàng tổ chức `School-A` và `School-B`. Các nhóm:

- **Learner:** xem tiến độ của chính mình.
- **Instructor:** xem tiến độ học viên thuộc lớp đang phụ trách.
- **Support:** tra cứu dữ liệu đồng bộ ở tài khoản gắn case còn hiệu lực.
- **Finance:** xem dữ liệu giao dịch thuộc nhiệm vụ.
- **Data Analyst:** xem thống kê tổng hợp đã được duyệt.
- **Security Incident Responder:** có thể xin quyền điều tra tạm.
- **Tenant Admin:** quản lý thành viên/phân quyền trong phạm vi tenant, không mặc nhiên xem mọi dữ liệu nhạy cảm.
- **Platform Operator:** vận hành hạ tầng, không mặc nhiên có mục đích xem mọi nội dung học tập.

Dữ liệu nằm trong `learner_progress`, `learner_profile`, `invoices`, `support_cases`, `enrollments`, warehouse và search index.

### 27.2. Lỗi của thiết kế ban đầu

Ứng dụng kiểm tra role ở gateway rồi dùng một database credential có quyền SELECT mọi bảng. API trả full entity, frontend ẩn field tùy role. Search index trả autocomplete toàn bộ học viên. Dashboard tính total trên toàn tenant. Cache chỉ dùng `learner_id`. Một exporter chạy với superuser role rồi ghi CSV lên bucket có link dùng dài hạn.

### 27.3. Phân tích rủi ro

| Lỗi | Rủi ro privacy | Biện pháp cần có |
| --- | --- | --- |
| Query không kiểm tra tenant | Lộ dữ liệu giữa khách hàng | Tenant isolation ở API/DB và test cross-tenant |
| Instructor đọc mọi hàng trong tenant | Lộ tiến độ học viên không thuộc lớp | Quan hệ lớp–giảng viên theo thời gian |
| Full entity trong response | Lộ email, billing, note nội bộ | Field-level projection/column permission |
| Search index toàn cục | Lộ tên, email và existence | Authorization ở search và autocomplete |
| Total count trước row filter | Suy luận dữ liệu ngoài quyền | Scoped aggregation |
| Cache theo learner ID | Response giữa role/tenant bị trộn | Key theo scope hoặc reauthorize khi đọc |
| Exporter dùng superuser | Bỏ qua nhiều chính sách RLS | Service role tối thiểu, job policy và approval |
| Link download sống lâu | Dữ liệu lan truyền sau khi quyền đổi | TTL, giới hạn truy cập, bản sao và retention |
| Không có task audit | Nhân viên có thể tra cứu ngoài nhiệm vụ | Case binding và review tương xứng |

### 27.4. Kiến trúc được thiết kế lại

**Bước 1 — Data inventory:** ghi dữ liệu, tenant, owner, nhóm trường nhạy cảm, mục đích, bên nhận và nơi lưu.

**Bước 2 — Role/action matrix:** xác định rõ những action như `VIEW_SELF_PROGRESS`, `VIEW_ASSIGNED_CLASS`, `VIEW_SUPPORT_DIAGNOSTICS`, `EXPORT_SUMMARY` và `EDIT_SCORE`.

**Bước 3 — Row policies:** tách tenant boundary, learner ownership, instructor assignment và case binding. Không coi tenant admin được xem mọi row.

**Bước 4 — Field policies:** xây field set cho learner, instructor, support và finance; không dùng full entity serializer.

**Bước 5 — Database defense-in-depth:** triển khai RLS cho bảng phù hợp với role runtime và quyền cột; kiểm tra connection context, bypass roles và write policies.

**Bước 6 — API enforcement:** PDP/PEP ở server, xác thực quan hệ, action, scope, context và tham chiếu mục đích được duyệt.

**Bước 7 — Secondary data paths:** search index, GraphQL, cache, warehouse, job, export và vendor cùng phải kiểm tra quyền tương ứng.

**Bước 8 — JIT và break-glass:** cấp quyền nhạy cảm ngắn hạn, review độc lập, audit không chứa full payload.

**Bước 9 — Testing:** negative tests cho IDOR, cross-tenant, overposting, nested field, search/count, cache, stale membership và export.

**Bước 10 — Operational governance:** review khi thêm lớp/role, thay schema, thêm vendor, tăng retention hoặc có sự cố.

### 27.5. Bảng trước và sau

| Khía cạnh | Trước | Sau |
| --- | --- | --- |
| Đăng nhập | Token hợp lệ cho gần như mọi thao tác | Authentication tách khỏi authorization |
| Row access | Kiểm tra role chung | Tenant + owner/assignment/case/context |
| Field access | Ẩn bằng CSS/JS | DB/API field allowlist và DTO |
| Ghi dữ liệu | Map mọi trường từ body | Write schema + business policy |
| Search | Index toàn hệ thống | Scope và metadata an toàn |
| Cache | Key theo resource ID | Reauthorize/scope/invalidation |
| Export | Quyền đọc đồng nghĩa tải CSV | Action riêng, giới hạn và approval |
| Service role | Runtime dùng account quá mạnh | Role tối thiểu, bảo vệ bypass |
| Audit | Chỉ log login | Log quyết định/action/scope/policy có giới hạn |
| Kiểm thử | Test happy path | Cross-tenant, field, async, secondary paths |

### 27.6. Điều gì chưa được phép kết luận?

Dù đã bảo vệ row/field, tổ chức vẫn cần đánh giá:

- **Căn cứ/điều kiện xử lý** từng hoạt động.
- Dữ liệu có được **thu tối thiểu** và dùng đúng mục đích không.
- Người học có được thông báo và thực hiện quyền tương ứng không.
- Retention/xóa, bản sao, vendor và backup đã được quản trị chưa.
- Dữ liệu nhạy cảm hoặc profiling có đòi đánh giá tác động chuyên sâu không.

**Authorization là biện pháp bảo vệ thiết yếu, nhưng không thay thế toàn bộ privacy governance.**

## 28. Bài tập và câu hỏi tự kiểm tra

### Đề bài A — Thiết kế quyền

Một trường học sử dụng ứng dụng có ba lớp `CLASS-1`, `CLASS-2` và `CLASS-3`. Giảng viên T dạy `CLASS-1`; người học L thuộc `CLASS-1`, nhưng T không được xem thông tin thanh toán của L.

Hãy xác định:

1. Row predicate tối thiểu cho T phải dựa trên những quan hệ nào?
2. Cần thêm kiểm tra tenant nào?
3. Những field nào cần cho dashboard giảng dạy?
4. Các field nào có thể bị cấm với T?
5. Nếu T gửi API request tới `CLASS-2`, server cần phản hồi ra sao?
6. Nếu T được chuyển sang dạy `CLASS-2`, quyền thay đổi phải ảnh hưởng cache thế nào?
7. Nếu điểm chưa công bố, field-level authorization có cần điều kiện theo thời gian/trạng thái không?
8. `COUNT(*)` của lớp khác có được trả cho T không?
9. Một exporter dùng service account cần mang và kiểm tra những scope nào?
10. RLS và API kiểm tra quyền có ưu/nhược điểm gì khi kết hợp?

### Đề bài B — Phát hiện lỗ hổng

Một đoạn mã:

~~~text
function getLearner(id, auth):
    requireRole(auth, "INSTRUCTOR")
    row = database.learner.findById(id)
    return JSON.serialize(row)
~~~

Hãy chỉ ra:

- Vì sao role `INSTRUCTOR` chưa đủ?
- Cần kiểm tra tenant, quan hệ lớp và người học ở đâu?
- Những trường nào có nguy cơ rò khi serialize toàn entity?
- Khi thêm một cột nhạy cảm, API có nguy cơ gì?
- Nếu lớp có search/autocomplete riêng, test nào phải thêm?
- Nếu cơ sở dữ liệu có RLS theo tenant, còn thiếu gì?
- Nếu request `PATCH` cho phép sửa `score`, cần kiểm tra thêm gì?
- Cần audit những gì mà không sao chép full dữ liệu học viên?

### Đề bài C — PostgreSQL RLS và trust boundary

Một ứng dụng set `app.tenant_id` từ header `X-Tenant-ID` rồi thực thi query dưới database role có quyền `BYPASSRLS`.

Phân tích:

1. Những giả định của ví dụ RLS đã bị vi phạm?
2. Vì sao client-provided tenant context không được tin?
3. Vì sao role `BYPASSRLS` có thể làm policy vô tác dụng?
4. Cách tách DB runtime role khỏi owner/admin role?
5. Nếu một SQL injection cho phép gọi `set_config`, cần biện pháp gì?
6. Tại sao phải kiểm tra connection pooling và transaction-local context?
7. Quyền đọc cột `staff_private_note` phải được kiểm tra ra sao?
8. Những test negative nào đủ cho một bản release cụ thể?

### Gợi ý đáp án

- **Row-level:** kiểm tra tenant, learner ownership, class/enrollment, case hoặc tài nguyên được phân công; quyền phải được đánh giá tại server.
- **Field-level:** projection/DTO và column grants tương ứng; write allowlist riêng, không dùng UI ẩn field.
- **Database RLS:** tăng defense-in-depth nhưng không thay API/relational authorization; không chạy runtime bằng role bypass, không tin session context do client tự đặt.
- **Đường phụ:** search, count, GraphQL, BI, export, background jobs và cache cũng phải được bao phủ.
- **Governance:** chỉ cấp quyền theo mục đích/nhiệm vụ; JIT, audit tối thiểu và đánh giá lại khi thay đổi quyền/dữ liệu.

## 29. Checklist thiết kế và review row-/field-level authorization

### Mục đích và dữ liệu

- [ ] Có data inventory theo tenant, người sở hữu, nhóm dữ liệu và mức nhạy cảm.
- [ ] Hoạt động xử lý có mục đích, căn cứ/điều kiện và trách nhiệm được xác định.
- [ ] Các role/action và quan hệ owner/class/case được mô tả rõ.
- [ ] Đã xác định trường nào cần cho từng use case; không mặc định trả full entity.
- [ ] Quyền xử lý dữ liệu theo luật được phân biệt với quyền kỹ thuật của caller.

### Row-level và object-level

- [ ] Kiểm tra tenant và quan hệ với từng tài nguyên ở server.
- [ ] Không tin `tenant_id`, `learner_id`, `role`, `purpose` hoặc `case_id` do client tự khai khi chưa xác minh.
- [ ] Các thao tác SELECT/INSERT/UPDATE/DELETE có kiểm tra phù hợp, gồm giá trị mới.
- [ ] Các đường truy cập API, database, search, cache và job không bypass row scope.
- [ ] Runtime role không có quyền superuser/BYPASSRLS không cần thiết.
- [ ] Nếu dùng RLS, đã test owner, view/function privilege, connection pooling và transaction context.

### Field-level

- [ ] Quyền đọc và ghi trường được tách riêng.
- [ ] API dùng DTO/schema allowlist thay vì serialize full database entity.
- [ ] GraphQL nested fields, DataLoader và filter/sort được kiểm tra quyền.
- [ ] Trường nhạy cảm không bị lộ qua search, preview, count, aggregate hoặc lỗi.
- [ ] Không cập nhật trực tiếp toàn bộ entity từ request body (mass assignment).
- [ ] Từng field được xử lý đúng với ngữ cảnh công bố, độ nhạy cảm và quyền áp dụng.

### Vận hành và đường phụ

- [ ] Quyền export, chia sẻ, sửa, xóa tách khỏi quyền view.
- [ ] Cache key/invalidation và materialized views tuân theo scope quyền.
- [ ] Service accounts, event consumers và jobs được kiểm tra quyền/mục đích tại thời điểm phù hợp.
- [ ] Có JIT/break-glass theo phạm vi, hạn, review và audit.
- [ ] Vendor/BI/warehouse/bản sao dữ liệu có policy và data contract riêng.
- [ ] Quyền được thu hồi khi nhân viên đổi vai trò, rời tổ chức, ticket đóng hoặc assignment đổi.
- [ ] Có kiểm soát thông tin khi backup/restore và đồng bộ quyền.
- [ ] Audit metadata giới hạn, không log full payload/secret hoặc giám sát quá mức nhân viên.

### Test và governance

- [ ] Có negative tests BOLA/IDOR, cross-tenant, field leak, overposting và unauthorized export.
- [ ] Test kiểm tra authorization theo role, tenant, learner, class, case, action và field.
- [ ] Test cả truy vấn/search/count/aggregate, cache và job async.
- [ ] Kết quả có build/policy version, môi trường, scope, outcome và giới hạn.
- [ ] Có owner và review khi thêm schema, role, vendor, endpoint, dataset hoặc thay luật.
- [ ] Có quy trình xử lý finding, incident, quyền cá nhân và đánh giá tác động khi cần.

## Tài liệu tham khảo định hướng

- **OWASP API Security Top 10:** tham khảo nhóm rủi ro **Broken Object Level Authorization (BOLA)** và **Broken Object Property Level Authorization**, đặc biệt kiểm tra object ID, field trả về và mass assignment. Xem tài liệu tại [OWASP API Security](https://owasp.org/API-Security/).
- **OWASP Authorization Cheat Sheet:** thực hành deny-by-default, least privilege, kiểm tra quyền tại mỗi request và kiểm thử chính sách. Xem [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/).
- **PostgreSQL documentation:** tìm hiểu [Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) và quyền [GRANT](https://www.postgresql.org/docs/current/sql-grant.html). Kiểm tra phiên bản database, role, view, function và cách pooling trước khi áp dụng SQL ví dụ.
- **NIST Privacy Framework:** tham khảo kết nối quản trị rủi ro privacy, kiểm soát kỹ thuật và phạm vi dữ liệu tại [NIST](https://www.nist.gov/privacy-framework).
- **GDPR — Regulation (EU) 2016/679:** [Văn bản chính thức](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), tham khảo nguyên tắc giới hạn mục đích, tối thiểu hóa và bảo mật theo Điều 5, bảo vệ dữ liệu theo thiết kế và mặc định Điều 25, bảo đảm an ninh xử lý Điều 32, cùng các quyền của cá nhân khi áp dụng.
- **Việt Nam:** Đối chiếu Luật Bảo vệ dữ liệu cá nhân số **91/2025/QH15**, văn bản chi tiết và pháp luật liên quan **đang có hiệu lực tại thời điểm xử lý**. Không tự coi một thiết lập RLS hoặc permission là bằng chứng đã đáp ứng mọi nghĩa vụ pháp lý.

Các nguồn được nêu cho mục đích học tập; **quyền truy cập kỹ thuật, quyền của chủ thể dữ liệu và vai trò controller/processor là những lớp khác nhau**. Việc triển khai production cần đánh giá theo hệ thống, luật áp dụng, cách kiểm soát dữ liệu và yêu cầu kiểm toán thực tế.

## Ghi nhớ

**Row-level authorization trả lời “được truy cập bản ghi nào”; field-level authorization trả lời “được đọc hoặc sửa trường nào”.** Cả hai phải kết hợp với **danh tính đã xác minh, nhiệm vụ và quan hệ với tài nguyên, mục đích xử lý, action, tenant, trạng thái và thời điểm**, được thực thi ở server/database và trên mọi đường truy cập dữ liệu. Dùng **deny-by-default, least privilege, field allowlist, row predicate, kiểm soát INSERT/UPDATE, audit tối thiểu và negative tests**; đừng dựa vào việc ẩn UI hoặc sở hữu token. **Database RLS có giá trị nhưng không thay kiểm soát ứng dụng**, đặc biệt khi có role bypass, session context thiếu tin cậy, cache, search, aggregate, export và service account. Cuối cùng, **phân quyền tốt chưa tự bảo đảm toàn bộ privacy**: vẫn cần tối thiểu hóa, dùng đúng mục đích, minh bạch, đáp ứng quyền dữ liệu, quản lý retention/chia sẻ và đánh giá tác động khi cần.
