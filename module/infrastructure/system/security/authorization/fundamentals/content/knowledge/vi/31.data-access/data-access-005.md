# Repository authorization: kiểm soát quyền ngay tại tầng truy cập dữ liệu

Trong hệ thống nhiều người dùng và nhiều tổ chức (multi-tenant), việc đăng nhập thành công chỉ xác nhận **ai đang gọi**. Trước khi đọc hoặc sửa một bản ghi, hệ thống còn phải xác định **người đó có được thực hiện hành động này với bản ghi cụ thể hay không**. **Repository authorization** đưa các ràng buộc truy cập vào những thao tác đọc/ghi dữ liệu, giúp kết quả truy vấn chỉ bao gồm đối tượng mà chủ thể được phép xử lý.

Bài này thuộc phần **Data access** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Trọng tâm là kết hợp quyền theo vai trò (RBAC), thuộc tính bản ghi và ngữ cảnh (ABAC), quyền sở hữu đối tượng và ranh giới tenant; thực thi tại server, kiểm toán và kiểm thử các lỗi truy cập như IDOR/BOLA.

## 1. Bài toán: biết ID không đồng nghĩa có quyền

Giả sử một ứng dụng quản lý tài liệu có endpoint:

~~~http
GET /tenants/{tenantId}/documents/{documentId}
PATCH /tenants/{tenantId}/documents/{documentId}
~~~

Mỗi tài liệu lưu **tenant_id**, **owner_id**, **visibility** (private/tenant), **status** (draft/published) và **deleted_at**. Người dùng được gán vai trò reader, editor hoặc admin trong từng tenant.

Cách triển khai sau có lỗ hổng nếu thiếu kiểm tra quyền:

~~~typescript
const document = await documentRepository.findById(req.params.documentId);
return res.json(document);
~~~

Một người đã đăng nhập chỉ cần đoán hoặc thu được ID của tài liệu người khác để yêu cầu đọc. Đây là kiểu lỗi **Broken Object Level Authorization (BOLA)**, thường được gọi là IDOR trong trường hợp tham chiếu đối tượng qua ID. Middleware kiểm tra token, việc che nút trên giao diện, hay việc dùng UUID khó đoán đều không giải quyết được lỗi này.

Ngay cả đoạn mã dưới đây cũng chưa đủ an toàn:

~~~typescript
const document = await documentRepository.findById(req.params.documentId);
if (document.tenantId !== req.params.tenantId) throw new Error("Forbidden");
~~~

Giá trị tenantId trên URL do người gọi cung cấp; nếu ứng dụng chưa xác minh tư cách thành viên trong tenant, so sánh trên không chứng minh được quyền. Ngoài ra, một nhánh xử lý khác có thể quên kiểm tra này. Một repository dành cho thao tác của người dùng nên biểu diễn **phạm vi truy cập trong điều kiện truy vấn**, cùng với quy tắc nghiệp vụ ở tầng service khi cần.

## 2. Xác định chính sách trước khi viết truy vấn

Một quyết định cấp quyền có bốn thành phần:

| Thành phần | Ví dụ trong ứng dụng tài liệu | Nguồn đáng tin cậy |
|---|---|---|
| **Subject** (chủ thể) | userId, tư cách thành viên, vai trò tenant | Phiên đăng nhập đã xác thực và bảng membership phía server |
| **Action** (hành động) | document:read, document:update | Endpoint hoặc use case do server định nghĩa |
| **Resource** (tài nguyên) | tenant_id, owner_id, visibility, status | Bản ghi thực trong cơ sở dữ liệu |
| **Context** (ngữ cảnh) | tenant đang thao tác, thời điểm, trạng thái phiên | Ngữ cảnh đã xác minh phía server |

Ví dụ ta thống nhất chính sách:

| Hành động | Điều kiện bắt buộc | Ai được phép? |
|---|---|---|
| Đọc một tài liệu | Membership đang active; cùng tenant; chưa xóa mềm | Chủ sở hữu; hoặc admin trong tenant; hoặc mọi thành viên active nếu visibility = tenant |
| Sửa tiêu đề | Membership đang active; cùng tenant; chưa xóa mềm; status = draft | Admin trong tenant; hoặc editor **đồng thời là chủ sở hữu** |
| Đọc danh sách, tìm kiếm, đếm | Mỗi tài liệu phải thỏa chính sách đọc | Chỉ tính trên tập tài liệu được phép đọc |

Từ đây có thể viết điều kiện đọc như sau:

~~~text
allowRead =
  activeMembership(user, document.tenantId)
  AND document.tenantId = selectedTenantId
  AND document.deletedAt IS NULL
  AND (
    userIsTenantAdmin
    OR document.ownerId = userId
    OR document.visibility = "tenant"
  )
~~~

Quyền được đánh giá **theo từng tài nguyên và hành động**. Một admin của tenant A không tự động có quyền đọc tenant B. Một editor không được sửa mọi tài liệu: trong ví dụ này họ chỉ sửa bản nháp do mình sở hữu. Nếu chính sách sản phẩm khác, cần thay điều kiện một cách có chủ đích và cập nhật cả kiểm thử.

**Deny by default:** thiếu membership, không rõ tenant, không tìm thấy bản ghi hoặc không chứng minh được điều kiện thì từ chối. Không lấy role, ownerId hoặc quyền truy cập do client tự khai làm căn cứ cấp quyền.

## 3. Tầng nào chịu trách nhiệm?

Dòng xử lý điển hình:

~~~mermaid
flowchart TD
    A[HTTP / API / Job] --> B[Authentication: xác định chủ thể]
    B --> C[Service: chọn action, kiểm tra đầu vào]
    C --> D[Repository: truy vấn gắn điều kiện quyền]
    D --> E[(Database)]
    E --> D
    D --> C
    C --> F[Response]
~~~

- **Authentication** xác thực danh tính. Nó không quyết định quyền đối với từng tài liệu.
- **Service / policy layer** biểu diễn hành động nghiệp vụ, kiểm tra đầu vào và các điều kiện cần phối hợp nhiều thành phần. Service không nên tự tin rằng bất kỳ ID nào cũng an toàn để truy xuất.
- **Repository** nhận ngữ cảnh chủ thể, áp dụng điều kiện tenant, membership và thuộc tính đối tượng vào thao tác dữ liệu. Với các hành động quan trọng, điều kiện cấp quyền có thể nằm ngay trong câu lệnh ghi để tránh khoảng trống giữa kiểm tra và cập nhật.
- **Database** có thể thêm Row-Level Security (RLS), ràng buộc khóa ngoại và giao dịch làm lớp phòng vệ bổ sung.

Không phải mọi dự án cần đặt toàn bộ chính sách trong repository. Điều bắt buộc là **không có đường truy cập dữ liệu được phơi ra cho người dùng mà bỏ qua chính sách**. Các hàm truy vấn thô nếu vẫn cần cho tác vụ hệ thống phải được giới hạn người gọi, đặt tên rõ và tách khỏi API truy cập theo người dùng.

## 4. Triển khai truy vấn đọc có kiểm tra quyền

Giả sử PostgreSQL có hai bảng:

~~~sql
-- Khóa (tenant_id, user_id) là duy nhất.
tenant_memberships(
  tenant_id, user_id, role, status
)

documents(
  id, tenant_id, owner_id, title,
  visibility, status, deleted_at, updated_at
)
~~~

Một cách thực thi là **JOIN với membership active** và lọc trực tiếp bản ghi được đọc. Mã TypeScript dưới đây minh họa API truy cập PostgreSQL có tham số; tên bảng/cột chỉ là giả định của ví dụ:

~~~typescript
type Principal = {
  userId: string;    // Lấy từ phiên đã xác thực
  tenantId: string;  // Tenant đang yêu cầu truy cập
};

type DocumentRow = {
  id: string;
  tenant_id: string;
  owner_id: string;
  title: string;
  visibility: "private" | "tenant";
  status: "draft" | "published";
};

interface Database {
  query<T>(sql: string, params: readonly unknown[]): Promise<{ rows: T[] }>;
}

async function findReadableDocument(
  db: Database,
  principal: Principal,
  documentId: string
): Promise<DocumentRow | null> {
  const sql = `
    SELECT d.id, d.tenant_id, d.owner_id,
           d.title, d.visibility, d.status
    FROM documents AS d
    JOIN tenant_memberships AS m
      ON m.tenant_id = d.tenant_id
     AND m.user_id = $3
     AND m.status = 'active'
    WHERE d.id = $1
      AND d.tenant_id = $2
      AND d.deleted_at IS NULL
      AND (
        m.role = 'admin'
        OR d.owner_id = m.user_id
        OR d.visibility = 'tenant'
      )
  `;

  const result = await db.query<DocumentRow>(sql, [
    documentId,
    principal.tenantId,
    principal.userId
  ]);
  return result.rows[0] ?? null;
}
~~~

Với truy vấn này, việc sửa tenantId trong URL không giúp vượt quyền: người gọi phải có một dòng membership active ứng với **chính tenant của tài liệu**. Vai trò được đọc từ dữ liệu phía server tại thời điểm chạy câu lệnh; hệ thống không cần tin vào một role lưu lâu trong JWT.

Điểm cần hiểu rõ:

1. **id = $1** xác định bản ghi được hỏi, nhưng chưa đủ để cấp quyền.
2. **tenant_id = $2** giới hạn tenant đang thao tác, còn JOIN membership xác nhận người gọi thuộc tenant đó.
3. **deleted_at IS NULL** loại bản ghi xóa mềm khỏi tập kết quả.
4. Nhánh OR thực thi quyền admin, quyền sở hữu và quyền đọc tài liệu có visibility = tenant.
5. Placeholder **$1, $2, $3** được truyền qua tham số SQL; nối chuỗi từ input sẽ làm tăng rủi ro SQL injection.

Khi không có kết quả, API thường trả **404 Not Found** để không tiết lộ liệu tài liệu tồn tại nhưng thuộc quyền người khác. Với hành động bị từ chối vì quyền chức năng đã biết (chẳng hạn người dùng không được dùng chức năng xuất dữ liệu), API có thể trả **403 Forbidden**. Chọn quy ước nhất quán và không để phản hồi, thời gian xử lý, log công khai hay thông báo lỗi làm lộ dữ liệu nhạy cảm.

## 5. Cập nhật an toàn: kiểm tra quyền và ghi trong cùng câu lệnh

Một lỗi dễ gặp là:

~~~text
1. SELECT tài liệu
2. Kiểm tra owner, role, status
3. UPDATE documents SET ...
~~~

Giữa bước 2 và 3, tài liệu có thể đổi chủ sở hữu, đổi trạng thái hoặc membership bị thu hồi. Đây là vấn đề **time-of-check/time-of-use (TOCTOU)**. Với thao tác cập nhật một bản ghi, đưa điều kiện quyền và trạng thái vào chính câu lệnh UPDATE:

~~~typescript
async function updateDraftTitle(
  db: Database,
  principal: Principal,
  documentId: string,
  nextTitle: string
): Promise<{ id: string; title: string } | null> {
  const sql = `
    UPDATE documents AS d
       SET title = $2,
           updated_at = NOW()
      FROM tenant_memberships AS m
     WHERE d.id = $1
       AND d.tenant_id = $3
       AND d.deleted_at IS NULL
       AND d.status = 'draft'
       AND m.tenant_id = d.tenant_id
       AND m.user_id = $4
       AND m.status = 'active'
       AND (
         m.role = 'admin'
         OR (m.role = 'editor' AND d.owner_id = m.user_id)
       )
    RETURNING d.id, d.title
  `;

  const result = await db.query<{ id: string; title: string }>(sql, [
    documentId,
    nextTitle,
    principal.tenantId,
    principal.userId
  ]);
  return result.rows[0] ?? null;
}
~~~

Kết quả **0 dòng được cập nhật** có thể vì tài liệu không tồn tại, không đủ quyền, đã bị xóa hoặc không còn ở trạng thái draft. Không suy diễn lý do rồi tiết lộ cho client nếu chưa được phép; có thể dùng cùng một phản hồi 404 cho các trường hợp này.

Nhớ kiểm tra hợp lệ và giới hạn độ dài **nextTitle** ở tầng ứng dụng trước khi gọi repository. Nếu nghiệp vụ yêu cầu cập nhật đồng thời nhiều trường hoặc nhiều bảng, đặt các lệnh trong giao dịch và xem xét khóa hàng hay optimistic locking (cột version) để xử lý xung đột. Một câu lệnh UPDATE với điều kiện quyền giảm cửa sổ TOCTOU cho chính thao tác đó, nhưng không thay thế mọi yêu cầu về nhất quán giao dịch.

## 6. Danh sách, đếm, tìm kiếm và quan hệ cũng phải có phạm vi quyền

Repository authorization không chỉ áp dụng cho endpoint lấy một bản ghi. Một truy vấn có thể làm rò rỉ thông tin ngay cả khi không trả về toàn bộ dữ liệu.

| Thao tác | Cách thiết kế phạm vi quyền |
|---|---|
| **GET by ID** | Chỉ trả về bản ghi thỏa tenant, membership và quyền đọc |
| **List / Search** | Lọc quyền **trong SQL trước** khi sắp xếp, phân trang; không tải toàn bộ rồi lọc tại ứng dụng |
| **Count / Aggregate** | Đếm, thống kê, tổng hợp trên cùng tập bản ghi mà người gọi được đọc |
| **Export / Report** | Dùng lại phạm vi quyền của đọc danh sách; không tạo truy vấn “đặc biệt” bỏ điều kiện |
| **Update / Delete / Bulk** | Mọi bản ghi bị tác động phải thỏa điều kiện cho hành động tương ứng; đo số dòng ảnh hưởng |
| **Nested resource** | Kiểm tra quyền đối với tài nguyên cha và quan hệ giữa cha–con, đồng thời giữ tenant nhất quán |
| **Create reference** | Xác minh ID của tài nguyên được liên kết thuộc tenant hợp lệ và người gọi có quyền liên kết |

Ví dụ, nếu chỉ được xem 10 tài liệu, trả **count = 12.000** từ toàn tenant có thể tiết lộ quy mô dữ liệu ngoài quyền. Nếu phân trang bằng cách lấy 100 bản ghi trước rồi lọc trong code, kết quả trang có thể thiếu hoặc bỏ sót tài liệu; bộ lọc quyền cần nằm trước LIMIT/OFFSET hoặc cursor.

Một thiết kế thực tế nên có **một cách dùng lại bộ lọc quyền** (scope builder, query specification, policy SQL hoặc database view có kiểm soát). Khi thay chính sách, cần bảo đảm các đường truy cập đơn lẻ, danh sách, thống kê và xuất dữ liệu không lệch nhau. Cẩn thận với ORM khi dùng eager loading, JOIN, subquery, count riêng hoặc raw SQL: các đường truy cập này vẫn phải có scope thích hợp.

Với quan hệ đa tenant, có thể gia cố ở cơ sở dữ liệu bằng khóa ngoại ghép chứa **tenant_id** nếu mô hình dữ liệu cho phép. Không dựa vào một ID hợp lệ để suy ra tài nguyên liên quan cũng được phép đọc.

## 7. Row-Level Security như một lớp phòng vệ

Nếu dùng PostgreSQL, **RLS** có thể bắt buộc một ranh giới tenant ngay ở cơ sở dữ liệu. Ví dụ sau chỉ minh họa **tenant isolation**, chưa thay thế chính sách owner/visibility/role trong các truy vấn ở trên:

~~~sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_scope ON documents
FOR ALL
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
~~~

Ứng dụng thiết lập ngữ cảnh tenant đã xác minh **trong giao dịch** trước khi truy vấn:

~~~sql
BEGIN;
SELECT set_config('app.tenant_id', $1, true); -- $1: tenant đang xử lý
-- Thực thi SELECT / UPDATE có policy theo chủ thể và bản ghi.
COMMIT;
~~~

Tham số **true** của set_config giới hạn cài đặt trong giao dịch hiện tại, giúp tránh ngữ cảnh tenant rò sang request khác khi tái sử dụng kết nối. Khi không có ngữ cảnh tenant hợp lệ, biểu thức kiểm tra sẽ không khớp, tức là từ chối theo mặc định.

Một số điều kiện triển khai cần kiểm tra:

- Tài khoản ứng dụng không được có quyền **BYPASSRLS**; superuser vẫn có thể vượt RLS. **FORCE ROW LEVEL SECURITY** xử lý trường hợp chủ sở hữu bảng thông thường.
- Không dùng thẳng tenantId do client gửi để thiết lập RLS nếu chưa kiểm tra thành viên/quyền. Biến phiên ở database chỉ đáng tin khi quy trình thiết lập nó được kiểm soát.
- Các job nền, tác vụ quản trị, migration và truy vấn qua connection pool phải có ngữ cảnh phù hợp. Chính sách quyền cho các tài khoản hệ thống đặc biệt cần được định nghĩa riêng và kiểm soát chặt.
- RLS bảo vệ ở mức hàng; việc lọc cột, phân quyền action, kiểm soát nội dung xuất ra và nghiệp vụ trạng thái vẫn cần thiết.

Nếu dùng ORM hoặc một hệ quản trị cơ sở dữ liệu khác, có thể triển khai tương đương bằng query scopes và quyền tài khoản database, đồng thời kiểm tra thực tế các giới hạn của công cụ.

## 8. Những lỗi thường gặp và cách phát hiện

| Lỗi | Hậu quả | Cách sửa hoặc kiểm chứng |
|---|---|---|
| Chỉ kiểm tra đã đăng nhập | Người dùng đọc/sửa bản ghi người khác | Kiểm tra action + đối tượng + tenant tại server |
| Lấy ownerId, role hoặc tenantId từ body rồi tin ngay | Leo thang quyền hoặc giả mạo tenant | Lấy userId từ phiên; kiểm tra membership và vai trò phía server |
| Hàm findById không có scope được gọi từ API người dùng | IDOR/BOLA | Dùng API repository có ngữ cảnh chủ thể và bộ lọc quyền |
| List có scope nhưng count/export không có | Rò rỉ dữ liệu gián tiếp | Dùng chung policy đọc ở mọi phép truy vấn |
| Kiểm tra quyền trước, ghi sau mà thiếu điều kiện ở UPDATE | Sửa dữ liệu đã đổi trạng thái/quyền | Thực thi điều kiện quyền trong câu lệnh ghi hoặc giao dịch có cơ chế đồng bộ thích hợp |
| Cache theo documentId mà thiếu tenant/scope | Trả dữ liệu lưu từ ngữ cảnh người khác | Cache key theo phạm vi phù hợp; vô hiệu hóa khi quyền/thuộc tính đổi |
| Job nền dùng tài khoản toàn quyền mà thiếu tenant context | Truy vấn vượt ranh giới tenant | Truyền tenant và principal hệ thống theo quyền được cấp, audit job |
| Tin giao diện đã ẩn nút sửa | Client gọi trực tiếp API vẫn thành công | Test bằng HTTP/API trực tiếp với nhiều principal |

Không ghi dữ liệu bí mật vào log khi từ chối truy cập. Bản ghi kiểm toán nên bao gồm **userId / service principal, tenantId, action, resourceId, kết quả, thời điểm và correlationId**, có chính sách lưu trữ và quyền xem phù hợp. Tùy mức độ nhạy cảm, cần hạn chế cả việc ghi ID tài nguyên không thuộc quyền người gọi ra kênh log ít bảo vệ.

## 9. Ma trận kiểm thử cho repository authorization

Với chính sách ở mục 2, tạo các tài khoản và dữ liệu mẫu ở ít nhất hai tenant. Kiểm thử tại API **và** tầng repository/database để bắt được đường truy cập quên scope.

| Chủ thể | Tài liệu | Hành động | Kỳ vọng |
|---|---|---|---|
| Chưa xác thực | Bất kỳ | Read | 401 |
| Reader tenant A, active | Tài liệu private do chính mình sở hữu ở A | Read | Cho phép |
| Reader tenant A, active | Tài liệu tenant-visible ở A của người khác | Read | Cho phép |
| Reader tenant A, active | Tài liệu private ở A của người khác | Read | Từ chối / không tìm thấy |
| Admin tenant A, active | Bất kỳ tài liệu chưa xóa ở B | Read | Từ chối / không tìm thấy |
| Thành viên tenant A bị thu hồi | Tài liệu tenant-visible ở A | Read | Từ chối |
| Editor tenant A, active | Bản nháp do mình sở hữu ở A | Update title | Cho phép |
| Editor tenant A, active | Bản nháp của người khác ở A | Update title | Từ chối |
| Admin tenant A, active | Bản nháp của người khác ở A | Update title | Cho phép |
| Admin tenant A, active | Tài liệu published ở A | Update title | Từ chối |
| Reader tenant A, active | Tài liệu đã xóa mềm ở A | Read | Từ chối / không tìm thấy |

Ngoài từng dòng, cần kiểm tra:

1. **Tham chiếu trực tiếp:** thay documentId, tenantId, ID tài nguyên con trong URL/body; bảo đảm không đi qua được scope.
2. **Đường truy vấn khác:** list, search, sort, pagination, count, aggregate, export, eager loading, raw SQL và bulk update đều trả đúng tập quyền.
3. **Thay đổi đồng thời:** thu hồi membership, chuyển trạng thái từ draft sang published hoặc đổi owner trong lúc cập nhật; xác nhận kết quả phù hợp quy tắc nhất quán.
4. **Kiểm thử tích hợp DB:** với RLS, chạy bằng **đúng database role của ứng dụng**, kiểm tra ngữ cảnh tenant bị thiếu và connection pool tái sử dụng; không chỉ chạy bằng superuser.
5. **Phản hồi và audit:** dữ liệu nhạy cảm không xuất hiện trong error, log công khai hoặc cache; sự kiện cho phép/từ chối được ghi nhận vừa đủ.

Một bài kiểm thử tốt không chỉ gọi hàm policy với dữ liệu tự tạo mà còn thực thi truy vấn thật trên các tenant và principal khác nhau. Nó phát hiện lỗi JOIN, điều kiện OR sai ngoặc, thiếu bộ lọc ở subquery hoặc khác biệt khi ORM sinh SQL.

## 10. Checklist khi thiết kế một repository mới

- Mọi hàm đọc/ghi có nguồn **principal** đáng tin cậy và xác định **action** rõ ràng.
- Chính sách xét ít nhất tenant, membership và thuộc tính bản ghi liên quan; mặc định từ chối.
- Đọc, danh sách, đếm, xuất dữ liệu và cập nhật dùng phạm vi quyền nhất quán.
- Việc cập nhật có điều kiện quyền ngay trong SQL hoặc bảo đảm tương đương bằng giao dịch phù hợp.
- Repository truy vấn thô chỉ dành cho đường gọi được kiểm soát; hạn chế bypass qua ORM/raw query.
- Có kiểm thử phủ người cùng tenant, khác tenant, role khác, tài nguyên người khác, membership bị thu hồi và thay đổi đồng thời.
- Kết quả lỗi và audit phục vụ điều tra mà không làm lộ dữ liệu ngoài quyền.

**Tự kiểm tra:** (1) Vì sao so sánh document.tenantId với tenantId trong URL chưa đủ? (2) Điều gì xảy ra nếu list đã lọc theo quyền nhưng count chưa lọc? (3) Vì sao điều kiện quyền nên nằm trong UPDATE khi trạng thái bản ghi có thể thay đổi? (4) RLS theo tenant giải quyết được phần nào, và phần nào vẫn cần policy theo hành động/tài nguyên?

Khi policy được chuyển thành các điều kiện truy cập dữ liệu có thể kiểm thử và sử dụng nhất quán, repository trở thành một điểm thực thi quyền hiệu quả. Nó giúp bảo vệ cả những luồng ít được chú ý như tìm kiếm, export, xử lý hàng loạt và tác vụ nền, bên cạnh các API lấy/sửa một bản ghi.
