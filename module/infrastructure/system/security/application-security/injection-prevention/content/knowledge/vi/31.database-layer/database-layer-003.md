# Write scope: giới hạn phạm vi dữ liệu được phép ghi ở database layer

## 1. Write scope là gì?

Trong một hệ thống sử dụng database, **write scope** là ranh giới quy định **thao tác ghi nào được phép thực hiện, trên bảng/tập dữ liệu nào, lên hàng nào, vào cột nào, dưới danh tính và điều kiện nghiệp vụ nào**. Các thao tác ghi bao gồm `INSERT`, `UPDATE`, `DELETE`, `UPSERT`, bulk writes và những lời gọi stored procedure, trigger hoặc job có tác dụng thay đổi dữ liệu.

Ví dụ một người dùng đang chỉnh tiêu đề tài liệu của tenant mình:

~~~json
{
  "document_id": "9f07876b-03cd-4f7e-9033-fcbf798ac745",
  "title": "Kế hoạch phát hành"
}
~~~

Hệ thống cần bảo đảm yêu cầu này chỉ thay đổi **đúng tài liệu** mà người dùng được sửa, chỉ thay **cột `title`**, không cho sửa `tenant_id`, `owner_id`, `is_admin_approved` hay mọi hàng khác.

Một câu SQL sử dụng parameter binding nhưng thiếu phạm vi tenant vẫn có thể không an toàn:

~~~sql
-- Parameterization đúng cú pháp, nhưng thiếu phạm vi quyền.
UPDATE documents
SET title = $1
WHERE id = $2;
~~~

Nếu `id` được đoán hoặc lấy từ tài liệu tenant khác, câu lệnh có thể sửa bản ghi ngoài quyền khi ứng dụng và database không áp thêm kiểm soát. **Chống SQL injection chưa đồng nghĩa write authorization đúng.**

Đặt phạm vi bắt buộc ngay trong câu ghi:

~~~sql
UPDATE documents
SET title = $1,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = $2
  AND tenant_id = $3
  AND owner_id = $4
  AND version = $5
RETURNING id, version;
~~~

Trong mô hình này:

- `$1` là tiêu đề mới đã validate.
- `$2` là ID tài liệu từ request, nhưng chỉ là **đối tượng được đề nghị**.
- `$3` là tenant ID lấy từ **authenticated context** hoặc chính sách trusted backend.
- `$4` là user ID/owner được xác minh theo role và nghiệp vụ.
- `$5` là version dùng kiểm soát ghi đồng thời.
- `RETURNING` chỉ trả fields được cho phép; không công bố thông tin nhạy cảm không cần thiết.

Ví dụ trên chỉ áp dụng cho tác vụ “chủ sở hữu được sửa tiêu đề”. Quy tắc admin, editor được ủy quyền hoặc các tình huống khác có thể có policy khác, nhưng không được tự cho client viết lại predicate bắt buộc.

Bài **“Write scope”** thuộc chương **“Database layer”** trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module tập trung vào việc dữ liệu không tin cậy bị diễn giải thành truy vấn, lệnh hoặc cú pháp thực thi — gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection — cùng phòng vệ bằng parameterization, output encoding, validation và kiểm soát theo ngữ cảnh. Ở database layer, bài này kết hợp hai yêu cầu: **không cho input thay đổi cú pháp câu ghi** và **không cho một thao tác hợp cú pháp vượt quá phạm vi dữ liệu được cấp quyền**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định write scope theo **operation, table, row, column, tenant, actor, thời gian và tác dụng phụ**.
2. Phân biệt **SQL injection prevention**, **write authorization**, **database privileges** và **row-level security**.
3. Viết `INSERT`, `UPDATE`, `DELETE` và `UPSERT` có phạm vi rõ ràng, dùng bound parameters.
4. Ngăn client điều khiển các fields hệ thống như `tenant_id`, `owner_id` và trạng thái phê duyệt.
5. Thiết kế dynamic updates bằng **field allowlist** thay vì tự ghép identifier/operator từ request.
6. Dùng transaction, optimistic locking, affected-row checks và audit để giữ tính đúng đắn.
7. Biết giới hạn của ORM, stored procedure, RLS và `RETURNING`.
8. Kiểm thử cross-tenant writes, bulk operations, race conditions, quyền database và tác dụng phụ.

## 2. Write scope có những chiều nào?

Write scope không chỉ là mệnh đề `WHERE`. Một thao tác ghi có thể vượt quyền theo nhiều chiều:

| Chiều | Câu hỏi bảo mật | Ví dụ sai |
| --- | --- | --- |
| **Operation** | Actor được `UPDATE`, `DELETE` hay chỉ đọc? | Viewer gọi endpoint xóa |
| **Table/collection** | Service được thay bảng nào? | API sửa profile nhưng ghi bảng billing |
| **Row/object** | Được sửa bản ghi nào? | `WHERE id = ?` thiếu tenant |
| **Tenant/organization** | Có giới hạn không gian dữ liệu? | Một tenant sửa record tenant khác |
| **Owner/role** | Ai được thay tài liệu trong tenant? | Member sửa tài liệu chỉ admin được sửa |
| **Column/field** | Cột nào client được điều khiển? | Mass assignment `is_approved=true` |
| **Value/domain** | Giá trị mới có hợp lệ? | Chuyển `paid` về `pending` trái workflow |
| **Temporal** | Có được sửa ở trạng thái hiện tại? | Sửa hóa đơn đã khóa hoặc archived |
| **Quantity** | Bao nhiêu hàng được sửa? | UPDATE toàn bộ bảng khi ID rỗng |
| **Transaction** | Những thay đổi nào phải cùng thành công/thất bại? | Chỉ ghi một nửa chuỗi công việc |
| **Side effects** | Trigger/job/outbox sẽ làm gì? | UPDATE một hàng kích hoạt gửi thông báo hàng loạt |
| **Execution identity** | DB role có quyền nào? | API đọc báo cáo dùng DB superuser |

Một thiết kế đúng thường áp nhiều lớp độc lập: **schema + authZ + scoped query + DB permissions/RLS + transaction/monitoring**. Không có một câu “chúng tôi dùng prepared statements” đủ để chứng minh mọi chiều.

## 3. Injection prevention và write scope không giống nhau

**SQL injection** xảy ra khi dữ liệu bên ngoài bị diễn giải như SQL syntax. Ví dụ:

~~~python
# ANTI-PATTERN: request data trở thành SQL source.
sql = (
    "UPDATE documents SET title = '" + new_title +
    "' WHERE id = '" + document_id + "'"
)
cursor.execute(sql)
~~~

Một `new_title` chứa dấu nháy có thể làm câu SQL đổi nghĩa. **Parameterized query** giữ giá trị bên ngoài là data:

~~~python
cursor.execute(
    "UPDATE documents SET title = %s WHERE id = %s",
    (new_title, document_id),
)
~~~

Tuy nhiên câu SQL thứ hai dù được parameterize vẫn có thể sửa **document ID ngoài tenant**. Cần ràng buộc actor/tenant/role:

~~~python
cursor.execute(
    """
    UPDATE documents
    SET title = %s
    WHERE id = %s
      AND tenant_id = %s
      AND owner_id = %s
    """,
    (
        new_title,
        document_id,
        actor.tenant_id,
        actor.user_id,
    ),
)
~~~

**Hai câu hỏi phải kiểm tra riêng:**

1. *Dữ liệu có thể biến thành SQL source không?* → parameterization, query builder, allowlist identifiers.
2. *Câu SQL hợp lệ có thể ghi quá những hàng/cột/operation được phép không?* → authorization, scope predicates, DB privileges và RLS.

Đây là hai hàng rào bổ sung. Không nên nhầm lỗi thiếu tenant filter với SQL injection, nhưng cả hai đều có thể làm kẻ tấn công **thay đổi dữ liệu trái quyền**.

## 4. Mô hình trust boundary cho thao tác ghi

~~~mermaid
flowchart TD
    A["HTTP / webhook / job / GraphQL mutation"] --> B["Untrusted input"]
    C["Authenticated actor & tenant context"] --> D["Authorization policy"]
    B --> E["Typed schema validation"]
    E --> D
    D --> F["Server-owned write contract<br/>table, fields, operation"]
    F --> G["Parameterized SQL + scoped predicates"]
    G --> H["DB role grants / RLS / constraints"]
    H --> I["Transaction + affected-row/RETURNING check"]
    I --> J["Audit + bounded output / side effects"]
    K["Raw SQL fragments / arbitrary fields"] -. "Không nhập trực tiếp" .-> G
    L["Client tenant_id / role / owner_id"] -. "Không là nguồn quyền" .-> D
~~~

**Quyền của một yêu cầu không được tính bằng dữ liệu mà caller tự khai.** Các giá trị định danh cần phân biệt:

- `requested_document_id`: client có thể gửi, cần kiểm tra quyền trên object.
- `actor.user_id`: lấy từ xác thực phía server.
- `actor.tenant_id`: lấy từ session/identity/tenant membership đã xác minh.
- `new_title`: giá trị nghiệp vụ, được validate type/length.
- `database_role`: identity DB tối thiểu cho service hoặc tác vụ.

Một `WHERE tenant_id = $3` vô dụng nếu `$3` cũng được lấy từ `request.body.tenant_id` mà không xác minh.

## 5. Mô hình bảng để theo dõi các ví dụ

Ta xét bảng PostgreSQL minh họa:

~~~sql
CREATE TABLE documents (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    owner_id UUID NOT NULL,
    external_ref TEXT,
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft',
    version INTEGER NOT NULL DEFAULT 1,
    is_approved BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT documents_version_positive CHECK (version >= 1),
    CONSTRAINT documents_status_known
      CHECK (status IN ('draft', 'review', 'published', 'archived')),
    CONSTRAINT documents_tenant_external_ref_unique
      UNIQUE (tenant_id, external_ref)
);

CREATE INDEX documents_tenant_owner_idx
ON documents (tenant_id, owner_id, id);
~~~

Đây là schema dạy học, không phải migration bắt buộc cho mọi project.

**Các trường có mức tin cậy khác nhau:**

| Field | Nguồn/ý nghĩa | Ai được sửa? |
| --- | --- | --- |
| `id` | ID do backend tạo | Không đổi sau khi tạo |
| `tenant_id` | Tenant đã xác minh | Không do payload tự chọn |
| `owner_id` | Creator/owner được backend xác định | Chỉ workflow chuyển chủ sở hữu được phép |
| `external_ref` | Business external ID | Chỉ theo policy riêng và uniqueness |
| `title` | Dữ liệu nhập của user | Editor hợp quyền |
| `status` | Trạng thái workflow | Transition handler có quyền |
| `version` | Concurrency token | Server tăng, client chỉ gửi expected version |
| `is_approved` | Quyết định phê duyệt | Approver với workflow riêng |
| `deleted_at` | Soft-delete metadata | Server-managed deletion flow |
| `updated_at` | Dấu thời gian | DB/server xác định |

**Mass assignment** xảy ra khi code nhận mọi field trong request rồi cập nhật thẳng object/database, kể cả fields mà client không được quyền quyết định.

## 6. Anti-pattern: UPDATE không có phạm vi đủ chặt

~~~sql
-- 1) Vượt tenant nếu id có thể tham chiếu record toàn hệ thống.
UPDATE documents
SET title = $1
WHERE id = $2;

-- 2) Không kiểm quyền owner/role, dù có tenant.
UPDATE documents
SET title = $1
WHERE tenant_id = $2;

-- 3) Không có WHERE; thay mọi record được DB role nhìn thấy.
UPDATE documents
SET status = 'archived';
~~~

Câu thứ hai còn tệ hơn trong nhiều tình huống: nó sửa **mọi documents của tenant**, dù request chỉ muốn sửa một tài liệu. Đừng coi predicate chỉ có tenant là đủ cho thao tác **single-object update**.

### 6.1. Scope tối thiểu cho một update

~~~sql
UPDATE documents
SET title = $1,
    updated_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = $2
  AND tenant_id = $3
  AND owner_id = $4
  AND deleted_at IS NULL
  AND status <> 'archived'
  AND version = $5
RETURNING id, version, updated_at;
~~~

Một policy mẫu yêu cầu đồng thời:

- **Đúng document ID**.
- **Đúng tenant**.
- **Đúng owner** theo actor hoặc policy đã tính.
- **Chưa bị xóa**.
- **Không archived**.
- **Không có ghi đồng thời** kể từ expected version.

Nếu role quản trị tenant được phép sửa tất cả documents trong tenant, hãy có **code path và policy riêng**. Không sửa bằng cách nhận `is_admin` từ client rồi bỏ `owner_id`.

### 6.2. Fallback “thử lại không có tenant” là nguy hiểm

~~~python
# ANTI-PATTERN: bỏ rào tenant khi lần đầu không tìm thấy.
updated = update_with_tenant_scope(...)
if updated == 0:
    update_by_id_only(...)
~~~

Không tìm thấy hàng trong phạm vi actor phải là **kết quả an toàn** (not found, forbidden hoặc stale version theo policy), không phải tín hiệu để query rộng hơn.

## 7. Bound parameters bảo vệ values, không thay identifier policy

Một query thường có hai phần:

- **SQL structure:** tên bảng, tên cột, toán tử, danh sách fields cập nhật, mệnh đề `WHERE`.
- **Data values:** title, ID, tenant ID, expected version.

Driver parameters như `$1` của PostgreSQL hoặc `%s` của psycopg chỉ đại diện cho **values**. Không dùng chúng cho một tên cột:

~~~python
# Không có nghĩa "bind tên cột" như mong muốn.
cursor.execute(
    "UPDATE documents SET %s = %s WHERE id = %s",
    ("title", new_title, document_id),
)
~~~

Nếu có động lựa chọn cột, cần **allowlist identifiers** ở server và dùng query builder/identifier quoting đúng driver, không chèn raw field từ JSON.

### 7.1. Không dùng string escaping như thay thế parameterization

~~~python
# ANTI-PATTERN: tự thay dấu nháy không phải SQL binding.
safe_title = new_title.replace("'", "''")
sql = "UPDATE documents SET title = '" + safe_title + "'"
~~~

Ngay cả khi tránh được một lỗi quoting cụ thể, câu SQL vẫn dễ thiếu tenant/owner predicates hoặc có các cấu trúc động khác. Dùng parameter binding qua driver.

### 7.2. Scope không được chọn bằng SQL fragment từ client

~~~json
{"filter": "tenant_id = '...' OR 1=1"}
~~~

Không nhận raw `WHERE`, `ORDER BY`, `SET` hoặc tên bảng từ request. Nếu sản phẩm cho lọc động, xây **typed DSL** rồi chuyển thành SQL do code sinh.

## 8. Python psycopg 3: scoped update không lấy quyền từ body

Ví dụ giả định có connection PostgreSQL đã cấu hình và một `actor` từ hệ thống xác thực:

~~~python
from dataclasses import dataclass
from uuid import UUID

@dataclass(frozen=True)
class Actor:
    user_id: UUID
    tenant_id: UUID

class NotFoundOrForbidden(Exception):
    pass

class Conflict(Exception):
    pass

def update_document_title(
    conn,
    *,
    actor: Actor,
    document_id: UUID,
    expected_version: int,
    new_title: str,
) -> dict:
    if type(new_title) is not str or not (1 <= len(new_title) <= 200):
        raise ValueError("Invalid title")
    if type(expected_version) is not int or expected_version < 1:
        raise ValueError("Invalid expected version")

    query = """
        UPDATE documents
        SET title = %s,
            version = version + 1,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = %s
          AND tenant_id = %s
          AND owner_id = %s
          AND deleted_at IS NULL
          AND status <> 'archived'
          AND version = %s
        RETURNING id, version, updated_at
    """
    with conn.transaction():
        row = conn.execute(
            query,
            (
                new_title,
                document_id,
                actor.tenant_id,
                actor.user_id,
                expected_version,
            ),
        ).fetchone()

        if row is None:
            # Không thử lại với phạm vi rộng hơn.
            # Cùng thông báo có thể che existence ngoài quyền.
            raise NotFoundOrForbidden()

        return {
            "id": row[0],
            "version": row[1],
            "updated_at": row[2],
        }
~~~

**Điểm chính:**

- `document_id` và `new_title` là request data; **không điều khiển SQL source**.
- `actor.tenant_id`, `actor.user_id` là server-authenticated context.
- Cột được thay đổi cố định: `title`, `version`, `updated_at`.
- `expected_version` bảo vệ khỏi một số dạng lost update.
- `row is None` không kích hoạt broad fallback.
- `RETURNING` chỉ công bố ba fields theo contract.
- Transaction giúp kết quả và side effects liên quan được quản lý nhất quán.

Ví dụ không tự giải quyết toàn bộ permission matrix; một hệ thống có phân quyền editor theo nhóm cần áp rule nghiệp vụ tương ứng, có thể qua bảng membership hoặc authorized subquery. `Actor` phải do trusted authentication context xây, không lấy trực tiếp từ JSON body.

### 8.1. Phân biệt không tồn tại, không được phép và version conflict

Với một `UPDATE ... WHERE ... RETURNING` trả 0 hàng, có thể là:

- Document không tồn tại.
- Document thuộc tenant khác.
- Actor không phải owner.
- Document bị archive/delete.
- Expected version đã cũ.

Không nên **mặc định SELECT unscoped để giải thích lỗi chính xác** rồi trả chi tiết existence cho caller. Nếu business cần hiển thị `CONFLICT` thay vì `NOT_FOUND`, hãy truy vấn bổ sung **trong phạm vi actor được phép**, theo transaction/snapshot policy và không làm lộ tài nguyên ngoài quyền.

## 9. UPDATE một cột an toàn khác với PATCH tùy ý

Một endpoint PATCH có thể nhận:

~~~json
{
  "title": "Tiêu đề mới",
  "is_approved": true,
  "tenant_id": "another-tenant"
}
~~~

Nếu code tự động map JSON keys sang DB columns, client có thể vượt **column-level write scope**.

Anti-pattern:

~~~javascript
// ANTI-PATTERN: ORM data được trải từ request body.
await orm.document.update({
  where: { id: req.params.id },
  data: { ...req.body },
});
~~~

Ngay cả nếu ORM parameterize SQL đúng, payload có thể tác động các field server-managed.

### 9.1. Dùng schema cho từng operation

~~~text
PATCH /documents/:id/title
  Allowed data:
    title: string(1..200)

POST /documents/:id/submit-review
  Allowed data:
    expected_version: positive integer

POST /documents/:id/approve
  Allowed data:
    expected_version: positive integer
  Required role:
    APPROVER

Never client-writable in generic PATCH:
  tenant_id, owner_id, is_approved, deleted_at, updated_at
~~~

Một endpoint “cập nhật mọi field” khó audit hơn các commands thể hiện **ngữ nghĩa nghiệp vụ**.

### 9.2. Không nên dùng denylist vài field nguy hiểm

~~~javascript
// ANTI-PATTERN: field mới về sau có thể vô tình được sửa.
delete payload.is_admin;
delete payload.tenant_id;
await orm.update(payload);
~~~

Denylist phụ thuộc vào việc biết trước **tất cả** field phải chặn. Allowlist chỉ nhận các field đã định nghĩa cho thao tác này và **reject unknown fields** theo contract.

## 10. Dynamic SET: xây từ field allowlist và SQL identifiers chuẩn

Một số API thực sự cần hỗ trợ cập nhật nhiều field tùy chọn. Hãy giữ tập fields trong code:

~~~python
from psycopg import sql

ALLOWED_PATCH_COLUMNS = {
    "title": "title",
    "external_ref": "external_ref",
}

def make_scoped_patch_query(patch: dict):
    if type(patch) is not dict or not patch:
        raise ValueError("Empty or invalid patch")
    if set(patch) - ALLOWED_PATCH_COLUMNS.keys():
        raise ValueError("Unsupported patch field")

    assignments = []
    values = []

    for field_name in ("title", "external_ref"):
        if field_name in patch:
            value = patch[field_name]
            if type(value) is not str or len(value) > 200:
                raise ValueError("Invalid field value")

            assignments.append(
                sql.SQL("{} = %s").format(
                    sql.Identifier(ALLOWED_PATCH_COLUMNS[field_name])
                )
            )
            values.append(value)

    statement = sql.SQL("""
        UPDATE documents
        SET {}, version = version + 1,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = %s AND tenant_id = %s AND owner_id = %s
          AND deleted_at IS NULL AND version = %s
        RETURNING id, version
    """).format(sql.SQL(", ").join(assignments))

    # Caller phải thêm:
    # document_id, trusted actor.tenant_id, actor.user_id,
    # expected_version đúng thứ tự cuối, rồi execute trong transaction.
    return statement, values
~~~

### 10.1. Bảo đảm gì trong ví dụ?

- `ALLOWED_PATCH_COLUMNS` có **keys và column mappings do code định nghĩa**.
- Không lấy raw user key trực tiếp làm SQL fragment.
- `sql.Identifier` thực hiện quoting cho identifier theo psycopg.
- Values vẫn được truyền qua `%s` parameters, không render bằng string concatenation.
- Scope predicates là **cấu trúc tĩnh**, không bị tùy chọn request loại bỏ.
- Caller vẫn phải kiểm role/tenant và execute cùng thứ tự parameters.

### 10.2. Chú ý khi triển khai

Ví dụ `make_scoped_patch_query` chỉ **xây câu SQL**, chưa tự thi hành; không nên lấy output của nó rồi mở thêm dynamic `WHERE` từ user.

Đối với production, mỗi field nên có validator riêng: `title` và `external_ref` không nhất thiết cùng max length hoặc nullability. Nếu client được phép xóa giá trị `external_ref` bằng `null`, phải định nghĩa semantics và validator tường minh.

Với PostgreSQL có constraint `UNIQUE(tenant_id, external_ref)`, update external_ref có thể gây duplicate; phải xử lý lỗi unique constraint theo business policy. **Allowlist columns không thay database constraints.**

## 11. ORM đúng cách: Prisma updateMany với scope

Ví dụ Node.js/TypeScript với Prisma; giả định `actor` từ authentication:

~~~typescript
type Actor = {
  userId: string;
  tenantId: string;
};

async function updateTitle(
  prisma: any,
  actor: Actor,
  documentId: string,
  title: string
) {
  if (typeof title !== "string" ||
      title.length < 1 || title.length > 200) {
    throw new Error("INVALID_TITLE");
  }

  const result = await prisma.document.updateMany({
    where: {
      id: documentId,
      tenantId: actor.tenantId,
      ownerId: actor.userId,
      deletedAt: null,
      status: { not: "archived" },
    },
    data: {
      title,
      updatedAt: new Date(),
      // version/optimistic locking có thể triển khai
      // thêm bằng where expectedVersion và atomic increment.
    },
  });

  if (result.count !== 1) {
    throw new Error("NOT_FOUND_OR_FORBIDDEN");
  }

  return { updated: true };
}
~~~

Đoạn code dùng tên fields **theo Prisma model camelCase giả định**, không nhất thiết giống tên cột SQL ở mục 5. Đây là ví dụ về **scope-aware ORM update**; không phải một schema Prisma đầy đủ.

### 11.1. `updateMany` có thể trả count khác 1

Nếu API là single-object update và scope đúng, kỳ vọng là **1 row**. Kết quả `0` có thể là thiếu quyền/không tồn tại. Kết quả lớn hơn 1 thể hiện sai contract hoặc data model; phải kiểm tra vì đã có thể ghi nhiều hàng.

Với một PK `id` duy nhất, phạm vi update thường tối đa một row; nhưng vẫn nên có **affected-row assertion** để bắt các thay đổi schema/query nguy hiểm. Nếu API cần trả dữ liệu mới, có thể dùng transaction/query hỗ trợ `RETURNING` và bảo vệ race.

### 11.2. ORM parameterization không tự thêm tenant filter

Một ORM giúp giảm nguy cơ tự ghép SQL sai cú pháp khi dùng API đúng, nhưng không biết mọi chính sách owner/tenant/role của sản phẩm. Developer phải **thể hiện phạm vi** trong API gọi ORM hoặc áp một cơ chế được enforce ở database.

### 11.3. Không tin middleware “tự động lọc tenant” nếu chưa kiểm chứng

Tenant middleware/scopes có thể không áp cho mọi operation (raw SQL, bulk update, nested writes, upsert, deleteMany, relation update, migration, background job). Cần test từng code path được sử dụng và có defense-in-depth ở DB nếu phù hợp.

## 12. DELETE và soft delete cũng cần phạm vi ghi

~~~sql
-- Nguy hiểm nếu thiếu tenant/owner.
DELETE FROM documents WHERE id = $1;
~~~

Một lệnh xóa phải áp cùng nguyên tắc:

~~~sql
DELETE FROM documents
WHERE id = $1
  AND tenant_id = $2
  AND owner_id = $3
  AND status = 'draft'
RETURNING id;
~~~

Nếu nghiệp vụ dùng **soft delete**, đây vẫn là một ghi:

~~~sql
UPDATE documents
SET deleted_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND owner_id = $3
  AND deleted_at IS NULL
  AND version = $4
RETURNING id, version;
~~~

### 12.1. Không nhầm soft delete với bảo mật data

Soft delete không xóa vật lý row. Những truy vấn sau đó phải scope `deleted_at IS NULL` phù hợp; raw admin/export/search APIs vẫn có thể đọc dữ liệu cũ. Quyền truy cập, retention và purge là những chính sách riêng.

### 12.2. Foreign keys, cascades và triggers

Một `DELETE` chỉ nhắm một parent row có thể kích hoạt **ON DELETE CASCADE** trên nhiều child rows hoặc triggers. Write scope thực tế phải tính cả **tác động bắc cầu**, không chỉ số rows trực tiếp trong câu SQL.

Khi xóa dữ liệu nhạy cảm, review quan hệ, triggers, audit/outbox và các bản sao downstream; **affected row count ở parent không mô tả toàn bộ hậu quả**.

## 13. INSERT: tenant và owner không do client quyết định

Một `INSERT` không có `WHERE`, nhưng vẫn có write scope theo:

- Được phép thêm vào bảng/collection nào?
- Bản ghi mới thuộc tenant/owner nào?
- Những columns nào caller được cung cấp?
- Có đúng workflow/business constraints không?
- Có tác động triggers/outbox/defaults nào?

Anti-pattern:

~~~python
# ANTI-PATTERN: request cho tự đặt tenant và owner.
cursor.execute(
    """
    INSERT INTO documents (id, tenant_id, owner_id, title)
    VALUES (%s, %s, %s, %s)
    """,
    (
        body["id"],
        body["tenant_id"],
        body["owner_id"],
        body["title"],
    ),
)
~~~

Hướng tốt hơn:

~~~sql
INSERT INTO documents (
    id, tenant_id, owner_id, title, status,
    version, is_approved
)
VALUES (
    $1, $2, $3, $4, 'draft',
    1, FALSE
)
RETURNING id, version;
~~~

Trong đó `$1` là UUID server-generated, `$2` và `$3` lấy từ trusted actor context, `$4` là title đã validate.

### 13.1. DB defaults không thay kiểm nguồn

Có thể thiết kế `DEFAULT` cho `id`, `status`, `version`, thời gian. Nhưng nếu API cho client **explicitly override** những cột đó thì defaults không bảo vệ. Hãy chọn columns insert cụ thể.

### 13.2. Foreign keys không xác minh quyền theo tenant nếu thiếu thiết kế

Một `owner_id` có thể tham chiếu user tồn tại nhưng thuộc tenant khác. Foreign key thông thường chỉ kiểm **tham chiếu tồn tại**, không tự kiểm membership/authorization.

Trong schema đa tenant, cân nhắc composite keys/foreign keys có `tenant_id`, DB policies và application checks để ngăn cross-tenant references theo threat model.

## 14. UPSERT: conflict target cũng là một phần write scope

`INSERT ... ON CONFLICT DO UPDATE` (PostgreSQL) hoặc các lệnh tương tự trong DB khác có thể **ghi vào row đã tồn tại**. Do đó một API tưởng là “tạo mới” thực tế có thể sửa dữ liệu của người khác.

### 14.1. Vấn đề khi external ID unique toàn hệ thống

Giả sử `external_ref` là định danh do partner gửi. Nếu table đặt `UNIQUE(external_ref)` trên toàn bộ tenants, một tenant có thể va chạm với record tenant khác. Một upsert dựa vào unique toàn cục có thể cập nhật nhầm hoặc làm lộ tình trạng tồn tại.

Cần quyết định namespace của key: nếu external ref chỉ unique **trong tenant**, constraint phải thể hiện `UNIQUE(tenant_id, external_ref)`.

### 14.2. PostgreSQL upsert có ràng buộc tenant

~~~sql
INSERT INTO documents (
    id, tenant_id, owner_id, external_ref,
    title, status, version
)
VALUES (
    $1, $2, $3, $4,
    $5, 'draft', 1
)
ON CONFLICT (tenant_id, external_ref)
DO UPDATE SET
    title = EXCLUDED.title,
    updated_at = CURRENT_TIMESTAMP,
    version = documents.version + 1
WHERE documents.tenant_id = EXCLUDED.tenant_id
  AND documents.owner_id = EXCLUDED.owner_id
  AND documents.status = 'draft'
  AND documents.deleted_at IS NULL
RETURNING id, version;
~~~

**Giả định:** `$2` và `$3` là tenant/actor đã xác minh, `$1` server-generated UUID; constraint `UNIQUE(tenant_id, external_ref)` đã tồn tại. Nên dùng một workflow riêng cho việc sửa existing row nếu yêu cầu authorization/expected version khác với insert.

### 14.3. Những gì upsert không tự bảo đảm

- Conflict target và unique constraint có đúng phạm vi tenant không?
- Predicate `DO UPDATE WHERE` có kiểm owner/workflow không?
- RLS/grants có chặn update không được phép không?
- Client có được sửa các trường trong `SET` không?
- Khi conflict nhưng predicate `WHERE` false, `RETURNING` có thể không trả row; code phải xử lý.
- Trên DB khác, semantics của `MERGE`/`ON DUPLICATE KEY UPDATE` khác nhau, cần kiểm theo engine.

**`UPSERT` là thao tác có hai nhánh write**, vì vậy phải audit cả nhánh create lẫn update.

## 15. Bulk update/delete: phạm vi không được suy từ số ID do client gửi

Một request có thể chọn nhiều records:

~~~json
{
  "document_ids": [
    "8ed01836-38b2-4965-9b2a-16fc7ddf8b09",
    "6ea3ad3e-c26f-407a-89cf-4e1c8a3a6e28"
  ],
  "operation": "archive"
}
~~~

Dù danh sách ID hợp lệ về cú pháp, một ID vẫn có thể thuộc tenant khác.

### 15.1. PostgreSQL bulk write scoped

~~~sql
UPDATE documents
SET status = 'archived',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = $1
  AND id = ANY($2::uuid[])
  AND owner_id = $3
  AND status = 'draft'
  AND deleted_at IS NULL
RETURNING id;
~~~

**`tenant_id` và `owner_id` đến từ authenticated context.** `$2` là danh sách UUID đã validate, giới hạn số phần tử và tổng bytes.

### 15.2. Đếm số hàng để phát hiện partial fulfillment

Nếu client yêu cầu sửa 10 document IDs nhưng chỉ 7 rows hợp quyền:

- Nếu contract yêu cầu **all-or-nothing**, dùng transaction, so sánh số IDs unique với tập `RETURNING id`, **rollback** khi thiếu.
- Nếu contract cho phép **partial success**, chỉ báo IDs thành công mà caller có quyền biết; không tiết lộ metadata các IDs ngoài tenant.
- Với duplicates trong danh sách, cần deduplicate/định nghĩa semantics trước so count.
- Không kết luận “0 rows = tài liệu chắc chắn không tồn tại”; có thể không được phép hoặc state không cho ghi.

### 15.3. Hard caps cho bulk operations

Giới hạn tối đa số IDs, tổng bytes, rows affected, transaction duration và concurrency. Bulk write có scope đúng nhưng quá lớn vẫn có thể gây lock contention, replication lag hoặc resource exhaustion.

## 16. Read-check-then-write và TOCTOU ở database

Một flow trông hợp lý:

~~~text
SELECT owner_id, status FROM documents WHERE id = ?;
Kiểm owner/status ở application code;
UPDATE documents SET status = ? WHERE id = ?;
~~~

Nếu dữ liệu bị thay đổi giữa kiểm tra và cập nhật, code có thể ghi dựa trên **điều kiện đã lỗi thời**. Đây là race kiểu **time-of-check to time-of-use (TOCTOU)**.

### 16.1. Giữ điều kiện trong câu UPDATE nguyên tử

~~~sql
UPDATE documents
SET status = 'review',
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND owner_id = $3
  AND status = 'draft'
  AND version = $4
RETURNING id, version;
~~~

Lệnh này kiểm các điều kiện ở **thời điểm update** theo transaction/isolation semantics, không chỉ dựa vào một SELECT cũ.

### 16.2. Khi cần transaction và khóa hàng

Một workflow phức tạp có thể cần:

~~~sql
BEGIN;

SELECT id, status, version
FROM documents
WHERE id = $1
  AND tenant_id = $2
  AND owner_id = $3
FOR UPDATE;

-- Kiểm transition và dữ liệu bổ sung, chỉ khi có row hợp quyền.
-- Ghi với scoped predicate và constraints.

COMMIT;
~~~

`SELECT ... FOR UPDATE` hữu ích cho một số transaction workflows; **không thay tenant/owner authorization trong UPDATE** nếu câu ghi cuối có thể bị gọi từ code path khác. Mức cô lập transaction, lock duration và deadlock/retry cần được đánh giá theo database.

## 17. Optimistic locking và version guard

Hai client cùng đọc version 5, rồi cùng muốn sửa title:

~~~text
Client A: expected_version = 5
Client B: expected_version = 5
A UPDATE ... WHERE version = 5 -> success, version = 6
B UPDATE ... WHERE version = 5 -> 0 rows
~~~

Điều này giúp tránh **lost update**.

### 17.1. Version không phải quyền

Client có thể biết `version=5` của một document ngoài tenant, nhưng không vì thế mà có quyền sửa nó. `WHERE version = $n` là **concurrency guard**, còn tenant/owner/role predicates là **authorization guard**.

### 17.2. Không fallback bỏ version khi conflict

~~~python
# ANTI-PATTERN: tự ghi đè khi version mismatch.
if rows_updated == 0:
    update_without_expected_version(...)
~~~

Một conflict phải được xử lý theo policy: báo stale data, yêu cầu reload, hoặc merge có kiểm soát. Không âm thầm bỏ guard.

### 17.3. Version cần tăng nguyên tử

`SET version = version + 1` trong chính câu `UPDATE` giúp atomic increment. Tránh đọc version hiện tại ở app rồi tính/ghi mà không có `WHERE version = expected`.

## 18. Transactions: atomicity khác authorization

Một transaction bảo đảm tập thay đổi được commit/rollback theo database semantics. Nhưng:

~~~sql
BEGIN;
UPDATE documents SET is_approved = TRUE;
COMMIT;
~~~

vẫn có thể ghi sai phạm vi dù đã có transaction.

**Transactions không tự bảo vệ write scope**; chúng giúp bảo đảm **tập các thao tác đã được cho phép** thay đổi cùng nhau.

### 18.1. Transaction trong workflow chuyển trạng thái

~~~text
BEGIN
  -> Lấy document có scope tenant/owner + lock/version
  -> Kiểm transition và policy
  -> UPDATE ... WHERE id AND tenant AND status AND version
  -> INSERT audit/outbox row theo cùng tenant/job
COMMIT
~~~

Nếu audit hoặc outbox write fail và contract yêu cầu đồng nhất, rollback toàn bộ transaction. Với side effects ngoài DB (email, webhook, file), cân nhắc **transactional outbox** thay vì gửi external request ngay trong transaction rồi cố rollback khi service ngoài đã nhận.

### 18.2. Không dùng transaction để “nới quyền tạm thời”

Một privileged connection hoặc service account có thể làm nhiều việc trong transaction, nhưng vẫn cần *least privilege*. Nếu code SQL injection được thực thi trong connection privileged, transaction không tự giới hạn đối tượng mà attacker có thể ghi.

### 18.3. Multi-step workflows cần phạm vi nhất quán

Một workflow ghi `documents`, `document_versions` và `audit_events` phải bảo đảm mọi rows dùng **cùng tenant ID trusted** và cùng business object scope. Đừng lấy tenant từ payload ở bước đầu rồi từ session ở bước cuối.


## 19. Database privileges: giới hạn quyền của service account

Ngay cả khi application code scoped đúng, **database identity** không nên có quyền sửa mọi table/column. Nếu một lỗi injection hoặc một bug khiến câu SQL không như dự kiến, quyền DB role quyết định **mức tác động tối đa**.

~~~text
public-api-reader
    -> SELECT được cấp trên views/tables cần thiết
document-editor-service
    -> SELECT hạn chế + UPDATE một số columns documents
    -> không có DROP/ALTER/TRUNCATE/GRANT
report-worker
    -> đọc dữ liệu được cho phép + INSERT kết quả
migration-runner
    -> quyền DDL cao hơn, chỉ dùng khi deploy
    -> không dùng cho HTTP request thông thường
~~~

**Least privilege:** một connection chỉ có đủ quyền cho chức năng thực sự cần.

### 19.1. PostgreSQL: ví dụ column-level grants

~~~sql
-- DDL minh họa; deployment phải quản lý role và schema grants.
REVOKE ALL ON TABLE documents FROM app_writer;

GRANT SELECT (
    id, tenant_id, owner_id, status,
    version, deleted_at
) ON TABLE documents TO app_writer;

GRANT UPDATE (
    title, version, updated_at
) ON TABLE documents TO app_writer;
~~~

PostgreSQL có thể giới hạn `UPDATE` theo cột. Quyền đọc các cột được sử dụng trong `WHERE` và `RETURNING` cũng cần xét. Ví dụ chưa mô tả đầy đủ `USAGE` trên schema, default privileges, ownership, role inheritance hoặc quyền của objects khác; cấu hình production phải được review qua migrations/IaC.

### 19.2. Không dùng database superuser cho API

Superuser hoặc role có `BYPASSRLS` có thể bỏ qua nhiều kiểm soát RLS. API thường không nên dùng những roles này. Tách role chạy migrations khỏi role runtime.

### 19.3. Column grants không thay row scope

`GRANT UPDATE(title)` có thể cho sửa title ở mọi row mà role được phép cập nhật. Để giới hạn tenant/owner, vẫn cần scoped query, RLS hoặc DB identity model phù hợp.

### 19.4. Functions có thể mở rộng quyền hiệu quả

Một service có thể không được ghi thẳng vào bảng nhưng được `EXECUTE` một function đặc quyền. Cần audit permissions của function, views, triggers và role owner: quyền ghi thực tế không chỉ là grants trực tiếp trên table.

## 20. PostgreSQL Row-Level Security: phòng vệ bổ sung

**Row-Level Security (RLS)** cho phép PostgreSQL áp policy theo từng row. Đối với hệ thống nhiều tenant, RLS có thể giảm rủi ro từ code path quên tenant predicate.

### 20.1. Policy dùng transaction-local tenant context

Ví dụ giả định role `app_writer` phục vụ tenant do trusted backend xác định:

~~~sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_select_tenant
ON documents FOR SELECT TO app_writer
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);

CREATE POLICY documents_insert_tenant
ON documents FOR INSERT TO app_writer
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);

CREATE POLICY documents_update_tenant
ON documents FOR UPDATE TO app_writer
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
)
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);

CREATE POLICY documents_delete_tenant
ON documents FOR DELETE TO app_writer
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);
~~~

Trong ví dụ:

- `USING` kiểm các rows hiện tại có được chọn/đổi/xóa hay không.
- `WITH CHECK` ràng buộc row **mới** của `INSERT`/`UPDATE`.
- Nếu tenant context thiếu thì so sánh không true, không cấp quyền theo policy.
- `FORCE ROW LEVEL SECURITY` ảnh hưởng table owner ở phạm vi phù hợp nhưng **không phủ superuser/BYPASSRLS**.
- Policy `UPDATE` có thể cần một `SELECT` visibility policy tương ứng.
- Policy chỉ kiểm tenant, không tự bảo vệ owner, column và workflow state.

### 20.2. Gắn context trong transaction

Với psycopg 3, ví dụ:

~~~python
def scoped_title_update(conn, actor, doc_id, title, version):
    with conn.transaction():
        conn.execute(
            "SELECT set_config('app.tenant_id', %s, true)",
            (str(actor.tenant_id),),
        )

        return conn.execute(
            """
            UPDATE documents
            SET title = %s,
                version = version + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = %s
              AND tenant_id = %s
              AND owner_id = %s
              AND version = %s
              AND deleted_at IS NULL
            RETURNING id, version
            """,
            (
                title, doc_id, actor.tenant_id,
                actor.user_id, version,
            ),
        ).fetchone()
~~~

`set_config(..., true)` có transaction-local semantics trong ngữ cảnh transaction đúng. Với pooling, tránh để session-level tenant setting của request trước ảnh hưởng request sau. Mọi query cần được chạy trong transaction đúng scope, kể cả error/rollback paths.

### 20.3. Giới hạn: custom GUC không tự là nguồn xác thực

Một **custom session setting** như `app.tenant_id` không tự chứng minh tenant identity. Nếu SQL injection cho phép arbitrary SQL bằng chính role ấy, attacker có thể có khả năng thay đổi custom setting. Vì vậy:

- Không coi custom GUC là secret hoặc cơ chế chứng thực tự thân.
- Không tuyên bố RLS kiểu này chặn mọi SQL injection.
- Dùng parameterization; không để client chọn raw SQL.
- Khi cần cô lập mạnh, cân nhắc DB roles/principals riêng, restricted stored operations hoặc security context không thể bị chính quyền SQL đang sử dụng giả mạo.
- Kiểm tra runtime role, ownership, bypass assumptions và quyền thay context.
- Không lấy `app.tenant_id` trực tiếp từ client body.

RLS là **defense in depth**, không thay authZ hay DB role least privilege.

### 20.4. `USING` khác `WITH CHECK`

Nếu một row đang ở tenant A được đổi thành tenant B, `USING` kiểm row cũ; `WITH CHECK` kiểm row mới. Không grant `UPDATE(tenant_id)` cho API bình thường; việc chuyển tenant là workflow quản trị khác.

### 20.5. Các database khác

Không suy rằng SQL Server, MySQL/MariaDB hoặc document database có API/chính sách RLS giống PostgreSQL. Phải xem đúng engine/version, quyền, views/procedures, cách session tạo context và test thực tế.

## 21. SQL injection có thể mở rộng “blast radius” của ghi dữ liệu

Nếu ứng dụng bị SQL injection, mức tác hại phụ thuộc role đang thực thi.

| DB permission | Tác động tiềm năng | Lớp bổ sung |
| --- | --- | --- |
| Read-only | Đọc sai dữ liệu trong quyền role | Parameterization + read auth/RLS |
| UPDATE một số columns | Sửa dữ liệu ở những cột được cấp | Scoped predicate + RLS |
| INSERT/DELETE rộng | Tạo/xóa nhiều rows | Giảm grants, quotas, audit |
| DDL grants | Thay schema/objects | Không dùng DDL role ở runtime |
| SECURITY DEFINER EXECUTE | Gọi logic đặc quyền | Review function contracts |
| Superuser/BYPASSRLS | Rủi ro rất rộng | Không dùng cho HTTP API |

### 21.1. Một connection dùng chung mọi domain

Nếu một service xử lý profile, billing và migrations với role có mọi quyền, một endpoint lỗi có thể ảnh hưởng **cả domain khác**. Tách quyền theo workload hoặc service khi cần, dù phải quản lý nhiều roles và pools.

### 21.2. Cấm multi-statement không đủ

Ngay cả khi driver chỉ thực thi một statement, một `UPDATE` sai scope hoặc stored procedure rộng quyền vẫn có thể sửa cả bảng. Không dựa duy nhất vào việc ngăn stacked queries.

## 22. UPDATE ... FROM, JOIN và subquery: scope xuyên toàn query

Một hệ thống có bảng `memberships(tenant_id, user_id, role)`. Có thể kiểm quyền trong chính SQL:

~~~sql
UPDATE documents AS d
SET title = $1,
    version = d.version + 1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.deleted_at IS NULL
  AND d.status <> 'archived'
  AND EXISTS (
      SELECT 1
      FROM memberships AS m
      WHERE m.tenant_id = d.tenant_id
        AND m.user_id = $4
        AND m.role IN ('editor', 'admin')
  )
  AND d.version = $5
RETURNING d.id, d.version;
~~~

Ví dụ giả định editor được sửa mọi documents cùng tenant; nếu chỉ owner hoặc owner+editor được quyền, predicate phải được thay theo policy đó.

### 22.1. Subquery phải liên hệ đúng row

~~~sql
-- ANTI-PATTERN: chỉ kiểm actor thuộc BẤT KỲ tenant nào.
UPDATE documents
SET title = $1
WHERE id = $2
  AND EXISTS (
    SELECT 1 FROM memberships WHERE user_id = $3
  );
~~~

Membership của tenant A không chứng minh quyền sửa document tenant B. Cần liên hệ `memberships.tenant_id = documents.tenant_id` và kiểm role thích hợp.

### 22.2. Cardinality trong UPDATE ... FROM

Nếu target row nối với nhiều source rows qua `UPDATE ... FROM`, PostgreSQL có thể dùng một source row không thể dự đoán theo kỳ vọng của app. Với Boolean permission check, dùng `EXISTS` hoặc đặt unique constraints cho join cardinality.

### 22.3. Scope cả nguồn đọc

Một update đúng target row nhưng đọc hoặc trả dữ liệu tenant khác qua subquery/`RETURNING` vẫn có thể lộ dữ liệu. Kiểm tra **mọi data source** trong statement.

## 23. Stored procedures và SECURITY DEFINER không mặc định an toàn

Một function chỉ nhận vài tham số có thể là API ghi dữ liệu hẹp. Nhưng nếu dùng quyền cao và thiếu scope:

~~~sql
-- ANTI-PATTERN nếu không có tenant/actor policy.
UPDATE documents
SET status = p_status
WHERE id = p_document_id;
~~~

caller có thể đổi row ngoài quyền dù chỉ có `EXECUTE` privilege.

### 23.1. Hợp đồng function phải cụ thể

- Operation và target table cố định.
- Params typed, không nhận raw SQL.
- Actor/tenant từ nguồn xác thực hợp lệ.
- Scoped predicates theo row, role và state.
- Allowlist columns và allowed transitions.
- Bound values trong dynamic SQL: PostgreSQL `EXECUTE ... USING`.
- Affected rows/return contract, quotas và audit.
- Quyền `EXECUTE` chỉ cấp roles phù hợp.

### 23.2. SECURITY DEFINER cần search_path đáng tin

PostgreSQL `SECURITY DEFINER` chạy theo quyền owner function; nếu `search_path` chứa schema không tin cậy, có thể bị ảnh hưởng bởi name resolution. Cần cố định trusted schemas, kiểm quyền owner, dynamic SQL, extensions và object references. Không coi function đặc quyền như cách mặc định bypass RLS/authZ cho mọi caller.

## 24. Trigger, cascade và outbox: write scope rộng hơn một hàng

Một `UPDATE documents` có thể kích hoạt:

- Trigger ghi `audit_events`.
- Tạo `document_versions`.
- Change-data-capture hoặc indexing pipeline.
- Outbox event gửi email/webhook.
- Foreign-key cascades.
- Background job khi `status` thay đổi.

### 24.1. Một row có thể có nhiều tác dụng phụ

Sửa `status='published'` có thể gửi thông báo hàng loạt. Nếu user được phép sửa title nhưng không có quyền publish, cho sửa `status` đã vượt **business operation scope** dù database chỉ thay một row.

### 24.2. Transactional outbox và idempotency

Outbox giúp giữ việc ghi business data và event cùng transaction, nhưng consumer vẫn cần kiểm tenant, resource ownership, message origin và idempotency. Triggers/functions có quyền cao phải được review độc lập.

## 25. Audit: ai đã sửa gì, trong scope nào?

Ví dụ structured audit event:

~~~json
{
  "event": "document_title_updated",
  "request_id": "req_123",
  "actor_id": "user_456",
  "tenant_id": "tenant_abc",
  "document_id": "doc_789",
  "field_names": ["title"],
  "old_version": 7,
  "new_version": 8,
  "outcome": "success"
}
~~~

Các IDs chỉ minh họa. Actor/tenant phải lấy từ trusted context.

### 25.1. Cần ghi những kết quả nào?

- Write accepted/completed.
- Validation hoặc authorization denied.
- 0 rows theo scope.
- Optimistic conflict.
- Bulk partial result.
- Constraint violation.
- Job retry/rollback/failure.

Không có nghĩa log mọi SQL statement và parameters; chúng có thể chứa PII, tokens hoặc tài liệu mật.

### 25.2. Log field encoding

Tên document hoặc field do user nhập có thể có CR/LF/control characters. Dùng structured logging với serializer đúng format, kiểm soát độ dài/secrets, retention và quyền đọc audit logs.

### 25.3. Audit không thay enforcement

Biết thay đổi trái quyền đã xảy ra giúp điều tra, không khiến nó được phép. **Prevent trước, detect sau**.

## 26. Error handling: không lộ dữ liệu ngoài scope

Nếu `UPDATE ... RETURNING` trả 0 rows, một public error như “document này thuộc tenant B” có thể làm lộ existence.

Một API có thể trả:

~~~json
{
  "error": "DOCUMENT_NOT_FOUND_OR_NOT_EDITABLE",
  "request_id": "req_123"
}
~~~

Mã lỗi là policy minh họa, không phải chuẩn chung.

### 26.1. Constraint violation có thể là side channel

Một unique constraint toàn hệ thống trên external ref có thể báo record đã tồn tại dù nằm trong tenant khác. Thiết kế unique namespace theo business semantics và mask errors phù hợp.

### 26.2. Không trả raw DB exception

Không gửi stack, SQL source, DB host, full query parameters, tên index nhạy cảm trong public API. Dùng server-owned errors và private logs đã redacted.

### 26.3. 0 rows là kết quả scoped hợp lệ

0 rows không phải cớ cho fallback `UPDATE` không có tenant predicate hoặc bypass RLS.

## 27. Trạng thái workflow: write scope theo transitions

Một tài liệu có workflow:

~~~text
draft -> review -> published -> archived
            |
            +-> draft (trả lại chỉnh sửa)
~~~

Nếu API nhận raw `status` từ client, actor có thể bỏ qua approval.

### 27.1. Transition cố định trong SQL

~~~sql
UPDATE documents
SET status = 'review',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = $1
  AND tenant_id = $2
  AND owner_id = $3
  AND status = 'draft'
  AND version = $4
RETURNING id, status, version;
~~~

`'review'` là literal server-defined của operation submit, không phải giá trị do client tùy ý chọn. Một operation `approve` cần role approver và condition `status='review'` khác.

### 27.2. Điều kiện bổ sung

Publish có thể yêu cầu attachments đã quét, hoặc approve payment cần hạn mức và state hợp lệ. Thực thi các checks theo transaction/workflow để tránh race, không tin client claims.

### 27.3. Chuyển owner/tenant là workflow riêng

Không thêm `tenant_id` vào generic PATCH. Chuyển quyền sở hữu có thể liên quan nhiều rows, audit, approvals và điều chỉnh ACLs.

## 28. Webhook và background job: write identity cần xác minh

Không phải mọi write bắt nguồn từ user session. Một webhook hoặc background job có trust model khác.

### 28.1. Payment webhook

~~~json
{
  "event_type": "payment_succeeded",
  "external_payment_id": "pay_123",
  "tenant_id": "tenant_claimed_by_sender"
}
~~~

Không dùng raw `tenant_id` như authority. Pipeline phù hợp:

1. Xác minh chữ ký/secret/certificate của provider theo integration contract.
2. Kiểm event type, schema và replay protection.
3. Resolve `external_payment_id` bằng mapping nội bộ.
4. Xác định tenant/order từ mapping đã lưu, không từ raw claim.
5. Kiểm state transition, amount/currency theo nghiệp vụ.
6. Chạy scoped update trong transaction, idempotent theo provider event ID.
7. Audit và xử lý duplicate delivery.

**Signature chứng minh nguồn theo giao thức**, không tự cấp quyền lên mọi resource được nhắc trong payload.

### 28.2. Background job

Queue messages tồn tại lâu hơn user session. Consumer cần kiểm origin, tenant context và authorization policy phù hợp lúc chạy. Không tin blind serialized payload hoặc một type/actor field do sender tự gắn.

### 28.3. Service-to-service

Một internal service có thể ghi thay user, nhưng cần operation scopes, trusted resource mapping, database role tối thiểu và audit. “Internal network” không phải authorization.

## 29. GraphQL mutation, REST PATCH và ORM nested writes

### 29.1. GraphQL input object

~~~graphql
mutation UpdateDocument($input: UpdateDocumentInput!) {
  updateDocument(input: $input) {
    id
    title
  }
}
~~~

GraphQL schema validation không tự kiểm resource ownership. Resolver vẫn phải scope actor/tenant, allowlist writable fields, bound query, version guard và output policy.

### 29.2. JSON Patch là một ngôn ngữ thao tác

JSON Patch có operations và dynamic paths như `replace`/`remove`. Không thực thi mọi path do client chọn; allowlist operations/fields và map thành server-defined writes.

### 29.3. ORM nested writes

Một mutation tạo document của tenant A rồi `connect` attachment của tenant B có thể tạo cross-tenant relation. Cần validate **mọi related object** và constraints/FKs theo tenant, không chỉ root row.

## 30. Batch, migrations và admin workflows có scope khác

| Workload | Scope | Kiểm soát |
| --- | --- | --- |
| User-facing API | Một/vài rows theo actor/tenant | Scoped SQL, runtime low-privilege |
| Tenant admin batch | Nhiều rows thuộc một tenant | Approval, row caps, audit |
| Background cleanup | Rows đủ điều kiện retention | Trusted job, bounded batches |
| Migration | Có thể toàn bảng qua kế hoạch | Migration role riêng, rollback |
| Incident repair | Tập IDs đã duyệt | Ticket, review, exact scope |
| Backfill | Tập lớn theo lịch | Scheduling, quotas, safe stop |

### 30.1. Dry run không bảo đảm ghi đúng

`SELECT COUNT(*)` trước `UPDATE` không ngăn dữ liệu đổi giữa hai bước và không chứng minh chính rows được phép. Giữ predicates trong actual write, dùng transaction/locks khi cần và kiểm affected rows.

### 30.2. Scope tài nguyên vận hành

Một update đúng quyền nhưng lớn có thể lock nhiều rows, gây replication lag hoặc I/O saturation. Batch cần row count, rate, lock timeout, transaction duration, scheduling và rollback plan.

## 31. Unit test: SQLite in-memory minh họa scope + parameterization

Ví dụ này minh họa **WHERE bắt buộc** và **giá trị có SQL punctuation vẫn là data**. Nó không thay integration tests trên PostgreSQL/RLS.

~~~python
import sqlite3

def make_db():
    db = sqlite3.connect(":memory:")
    db.execute("""
        CREATE TABLE documents (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            owner_id TEXT NOT NULL,
            title TEXT NOT NULL,
            version INTEGER NOT NULL
        )
    """)
    db.executemany(
        """
        INSERT INTO documents
        (id, tenant_id, owner_id, title, version)
        VALUES (?, ?, ?, ?, ?)
        """,
        [
            ("doc-a", "tenant-a", "alice", "Original A", 1),
            ("doc-b", "tenant-b", "bob", "Original B", 1),
            ("doc-c", "tenant-a", "charlie", "Original C", 1),
        ],
    )
    db.commit()
    return db

def update_title(
    db, *,
    tenant_id, actor_id, doc_id,
    new_title, expected_version
):
    if type(new_title) is not str or not (1 <= len(new_title) <= 200):
        raise ValueError("Invalid title")
    if type(expected_version) is not int or expected_version < 1:
        raise ValueError("Invalid version")

    with db:
        cursor = db.execute(
            """
            UPDATE documents
            SET title = ?, version = version + 1
            WHERE id = ?
              AND tenant_id = ?
              AND owner_id = ?
              AND version = ?
            """,
            (
                new_title, doc_id, tenant_id,
                actor_id, expected_version,
            ),
        )
        return cursor.rowcount

def test_correct_owner_update():
    db = make_db()
    try:
        assert update_title(
            db, tenant_id="tenant-a", actor_id="alice",
            doc_id="doc-a", new_title="Edited A",
            expected_version=1,
        ) == 1
        assert db.execute(
            "SELECT title, version FROM documents WHERE id = ?",
            ("doc-a",),
        ).fetchone() == ("Edited A", 2)
    finally:
        db.close()

def test_cross_tenant_write_rejected():
    db = make_db()
    try:
        assert update_title(
            db, tenant_id="tenant-a", actor_id="alice",
            doc_id="doc-b", new_title="Must not change",
            expected_version=1,
        ) == 0
        assert db.execute(
            "SELECT title FROM documents WHERE id = ?",
            ("doc-b",),
        ).fetchone() == ("Original B",)
    finally:
        db.close()

def test_wrong_owner_rejected():
    db = make_db()
    try:
        assert update_title(
            db, tenant_id="tenant-a", actor_id="alice",
            doc_id="doc-c", new_title="Must not change",
            expected_version=1,
        ) == 0
    finally:
        db.close()

def test_sql_punctuation_is_literal():
    db = make_db()
    try:
        title = "O'Brien'; UPDATE documents SET title='bad' --"
        assert update_title(
            db, tenant_id="tenant-a", actor_id="alice",
            doc_id="doc-a", new_title=title, expected_version=1,
        ) == 1

        assert db.execute(
            "SELECT id, title FROM documents ORDER BY id"
        ).fetchall() == [
            ("doc-a", title),
            ("doc-b", "Original B"),
            ("doc-c", "Original C"),
        ]
    finally:
        db.close()

def test_stale_version_does_not_overwrite():
    db = make_db()
    try:
        assert update_title(
            db, tenant_id="tenant-a", actor_id="alice",
            doc_id="doc-a", new_title="First", expected_version=1,
        ) == 1
        assert update_title(
            db, tenant_id="tenant-a", actor_id="alice",
            doc_id="doc-a", new_title="Stale", expected_version=1,
        ) == 0
    finally:
        db.close()
~~~

### 31.1. Phạm vi của SQLite test

Những test trên **không** chứng minh PostgreSQL RLS/grants, UPDATE FROM/ON CONFLICT, triggers, pool contamination, isolation/locking, ORM nested writes hoặc role authorization trong HTTP API. Cần test trên **đúng DB engine/version và runtime roles**.

## 32. Ma trận kiểm thử write scope nhiều lớp

| Kịch bản | Kỳ vọng |
| --- | --- |
| Owner sửa title | 1 row, chỉ allowed columns đổi |
| Cross-tenant ID | 0 writes, không lộ metadata tenant B |
| Wrong owner trong tenant | Reject |
| Viewer gọi mutation | Reject trước write |
| Body giả tenant/role | Không thay trusted actor scope |
| Body chứa `is_approved` | Reject unknown writable field |
| SQL punctuation trong title | Được lưu literal, không đổi SQL |
| ID thiếu/null | Reject, không bỏ `WHERE` |
| Missing RLS context | Fail closed |
| Pool tenant A rồi tenant B | Không rò context |
| Affected rows 0/1 | Xử lý theo contract |
| Stale version | Không overwrite |
| Archived → draft trái workflow | Reject |
| Bulk IDs trộn tenants | Không ghi ngoài scope |
| Bulk IDs quá lớn | Reject/rate limit |
| Upsert external_ref trùng khác tenant | Không update chéo |
| Runtime DB role thiếu column grant | DB permission denied |
| RLS USING/WITH CHECK | Không move row ngoài tenant |
| Table owner/BYPASSRLS | Không dùng privileged role cho API |
| Custom GUC bị giả | Rà threat model, không coi GUC là auth |
| Stored function quyền cao | Function check actor/scope |
| Trigger/cascade | Side effects nằm trong policy |
| Raw DB error | Mask, private log redacted |
| Duplicate webhook | Idempotent |
| Transaction fail | Rollback đúng scope |
| ORM nested connect | Không tham chiếu object tenant khác |
| API dùng migration account | Không được |
| Hai updates cùng version | Một success nếu concurrent race |
| `RETURNING` | Chỉ public fields đủ quyền |
| Audit event | Actor/tenant có provenance |
| Resource limits | DB lock time, rows và concurrency bounded |

### 32.1. Kiểm DB state sau lỗi

Một endpoint trả HTTP 403 nhưng đã ghi một row trước khi fail là **không đạt**. Test phải kiểm **trước/sau DB state**, triggers, outbox và side effects, không chỉ response status.

### 32.2. Test bằng runtime role thật

Chạy integration tests dưới `app_writer` có grants/RLS như production, không chỉ dùng migration superuser để chuẩn bị fixtures rồi kết luận RLS hoạt động.

### 32.3. Connection-pool contamination

~~~text
Request tenant A
  -> transaction with context A
  -> commit/rollback
  -> connection returns to pool

Request tenant B
  -> transaction with context B
  -> không nhìn/sửa data tenant A
~~~

Test cả exception paths, timeout và rollback; session-level `SET` không được reset có thể làm rò tenant context.

## 33. Case study: chỉnh sửa và publish báo cáo nhiều tenant

### 33.1. Thiết kế ban đầu

~~~javascript
// ANTI-PATTERN: update bằng ID và raw body.
await prisma.report.update({
  where: { id: req.params.id },
  data: req.body,
});
~~~

Payload có thể chứa:

~~~json
{
  "name": "Báo cáo cuối tháng",
  "tenantId": "another-tenant",
  "published": true
}
~~~

Vấn đề: không scope ID theo tenant, mass assignment, tự publish, thiếu version guard, DB role quá rộng, error resource enumeration và trigger gây side effects.

### 33.2. Thiết kế lại bằng commands

~~~text
PATCH /reports/:id/name
  input:
    name, expected_version
  auth:
    editor trong tenant hợp quyền
  write:
    chỉ name/version/updated_at
    WHERE id AND tenant AND editor-policy AND version

POST /reports/:id/publish
  input:
    expected_version
  auth:
    approver
  write:
    published = true do server quyết định
    WHERE id AND tenant AND status = 'review' AND version
  side effect:
    outbox event cùng tenant/job
~~~

### 33.3. Luồng xử lý

~~~mermaid
flowchart TD
    A["Authenticated actor / request"] --> B["Typed validation"]
    B --> C["Role/operation authorization"]
    C --> D["Tenant + target row scope"]
    D --> E["Bound UPDATE + version guard"]
    E --> F["DB grants / RLS / constraints"]
    F --> G{"Affected rows = 1?"}
    G -->|Không| H["Not found / conflict / denied"]
    G -->|Có| I["Audit + outbox transaction"]
    I --> J["Commit + bounded result"]
    K["Raw body / SQL fragments"] -. "Không quyết định scope" .-> E
~~~

### 33.4. Tiêu chí chấp nhận

- Tenant A không sửa báo cáo tenant B dù biết ID.
- Editor không tự publish hoặc đổi tenant.
- Approver chỉ chuyển `review → published` đúng policy.
- Version stale không overwrite ghi đã commit.
- Retry/webhook không phát thông báo trùng ngoài contract.
- API DB role không có quyền DDL hoặc sửa cột ngoài workflow.
- RLS/pooling được test dưới runtime role.
- Không có fallback bỏ tenant/owner/version.
- Audit có actor/tenant từ trusted context.
- Response/`RETURNING` không lộ dữ liệu ngoài quyền.

## 34. Những ngộ nhận thường gặp

**“Prepared statements bảo đảm không sửa được tenant khác.”** Không. Nó bảo vệ SQL syntax; row/tenant authorization độc lập.

**“UUID khó đoán là đủ.”** Không. ID không phải chứng cứ quyền.

**“Một row được update nghĩa là scope đúng.”** Row đó có thể thuộc tenant khác hoặc ở trạng thái không cho phép.

**“Có tenant predicate thì mọi member được sửa.”** Còn owner, role và workflow.

**“SELECT kiểm owner trước là đủ.”** Không nếu write sau thiếu guard hoặc bị race.

**“ORM tự chống mass assignment.”** Không. Raw body spread có thể cập nhật field nhạy cảm.

**“Có transaction sẽ cứu UPDATE sai scope.”** Không nếu query sai được commit.

**“Optimistic version là authorization.”** Không. Nó bảo vệ concurrency.

**“Column grants thay RLS.”** Không. Grants không tự giới hạn tenant rows.

**“RLS chặn mọi injection.”** Không. Còn bypass roles, trusted context và arbitrary SQL có thể sửa custom settings.

**“FORCE RLS áp cho cả superuser.”** Không. Superuser/BYPASSRLS vẫn là vấn đề.

**“RLS USING đủ chặn mọi đổi tenant.”** Cần WITH CHECK cho new row và column grants.

**“Pooling tự reset mọi session setting.”** Không. Test chính xác transaction lifecycle.

**“Stored procedure có parameters đã an toàn.”** Nó vẫn có thể chạy quyền cao và thiếu scope.

**“UPSERT chỉ là INSERT.”** Có nhánh ghi existing row cần quyền riêng.

**“Foreign key bảo đảm cùng tenant.”** Không nếu thiết kế FK không encode tenant relationship.

**“`RETURNING *` không gây leak.”** Có thể trả columns nhạy cảm.

**“Soft delete không phải write.”** Nó thay row và có thể kích hoạt trigger.

**“Audit thay được authorization.”** Audit là detect, không phải prevent.

**“Webhook đã ký khiến mọi tenant claim hợp lệ.”** Cần đối chiếu internal mapping.

**“GraphQL schema validation là authZ.”** Input hợp lệ vẫn có thể chọn resource ngoài quyền.

**“Admin batch dùng chung runtime DB role.”** Privileged jobs phải có identities và approvals tách biệt.

**“SQL injection chỉ nguy hiểm vì đọc.”** Nó có thể INSERT/UPDATE/DELETE và kích hoạt side effects trong phạm vi DB role.

## 35. Checklist code review — Write scope

1. Mỗi entrypoint ghi có operation và business intent rõ không?
2. Actor/tenant đến từ authentication hay raw request body?
3. Role/permission có được kiểm trước write?
4. Target row có **ID + tenant + owner/role** phù hợp?
5. Archived/deleted/locked rows có state guard?
6. Có `UPDATE`/`DELETE` thiếu `WHERE`?
7. Có fallback bỏ predicates khi 0 rows?
8. SQL values có dùng bind parameters?
9. Dynamic identifiers/operators có allowlist và quoting đúng?
10. Client fields có allowlist theo command, không spread body?
11. Tenant/owner/approval/version/time có server-managed?
12. INSERT có lấy tenant/owner từ trusted context?
13. UPSERT conflict target có uniqueness theo tenant?
14. UPSERT DO UPDATE có owner/state/version guard?
15. Bulk operations có cap, dedup và rowcount handling?
16. Read-check-then-write có race; cần guarded update/transaction?
17. Có concurrency token/optimistic lock?
18. Transaction có ghi data/audit/outbox nhất quán?
19. Runtime DB role có table/column/function grants tối thiểu?
20. Có tách migration/admin role khỏi API?
21. DB RLS/constraints có phù hợp threat model?
22. RLS USING/WITH CHECK đúng từng operation?
23. RLS có bypass do owner, superuser, BYPASSRLS, SECURITY DEFINER?
24. Tenant context cho RLS có thể bị arbitrary SQL giả mạo không?
25. Pooling có transaction-local context và cleanup?
26. Joins/subqueries có liên kết tenant của actor với target row?
27. Composite FKs ngăn cross-tenant relationships khi cần?
28. Triggers/cascades/jobs có vượt business scope?
29. Procedures có trusted search_path và no raw dynamic SQL?
30. DB errors có tránh resource enumeration?
31. RETURNING/API response có đúng read scope?
32. Audit có trusted provenance, field encoding và retention?
33. Webhook/retry/jobs có idempotency và origin check?
34. Row counts/locks/bulk sizes có monitor và budget?
35. Tests gồm cross-tenant, wrong owner, field abuse, stale version, SQL punctuation?
36. Integration test dùng đúng production DB role/RLS?
37. Test DB state sau lỗi, không chỉ HTTP code?
38. Có regression tests sau ORM/database/schema migration?

## 36. Bài tập thực hành

### Bài 1 — Bound SQL nhưng thiếu tenant

~~~python
cursor.execute(
    "UPDATE documents SET title = %s WHERE id = %s",
    (title, doc_id),
)
~~~

**Yêu cầu:** giải thích vì sao values không bị SQL injection nhưng ID tenant khác vẫn có thể bị sửa. Viết query có trusted tenant/owner và test cross-tenant.

### Bài 2 — Mass assignment

Endpoint dùng `data: { ...req.body }`.

**Yêu cầu:** tạo allowlist `title`/`external_ref`; xử lý input `is_approved`, `tenant_id`, `owner_id` và unknown fields.

### Bài 3 — Dynamic SET

PATCH nhận `{"field":"title","value":"..."}` rồi nối field vào SQL.

**Yêu cầu:** dùng registry/identifier API; bind value; chứng minh field `status` không được thay qua endpoint title.

### Bài 4 — Bulk nhiều tenant

User gửi 10 IDs, 3 ID ngoài tenant.

**Yêu cầu:** thiết kế contract all-or-nothing hoặc partial success, tenant predicates, input caps, RETURNING checks và error không tiết lộ tenant khác.

### Bài 5 — RLS context leak

Ứng dụng dùng pool với session `SET app.tenant_id` nhưng một số error path không reset.

**Yêu cầu:** phân tích rò tenant A → B; thiết kế transaction-local context, test rollback và giải thích vì sao custom GUC không tự là auth khi có arbitrary SQL.

### Bài 6 — UPSERT conflict target

Hai tenant có cùng external ref `INV-2026-001`.

**Yêu cầu:** dùng `UNIQUE(tenant_id, external_ref)`, mô tả nhánh DO UPDATE và guard owner/state.

### Bài 7 — Optimistic concurrency

Client A và B cùng thấy version 4.

**Yêu cầu:** thiết kế WHERE version=expected, atomic increment, xử lý 0 rows, không fallback bỏ version.

### Bài 8 — SECURITY DEFINER

Một DB function update bằng document ID mà không check tenant.

**Yêu cầu:** phân tích effective privileges, trusted search_path, role execution grants và policy.

### Bài 9 — Payment webhook

Provider gửi event có chữ ký, `external_payment_id` và `tenant_id`.

**Yêu cầu:** xác định nguồn tin cậy, map order/tenant từ DB nội bộ, state transition và idempotency.

### Bài 10 — Nested ORM relations

Mutation tạo document tenant A rồi connect attachment tenant B.

**Yêu cầu:** kiểm quyền từng related object, composite FK nếu phù hợp, transaction và integration tests.

## 37. Tổng kết

**Write scope** là hợp đồng xác định **ai được thay đổi điều gì, trên bao nhiêu bản ghi, trong phạm vi tenant/owner và trạng thái nào, với những tác dụng phụ nào**. Lệnh SQL parameterized vẫn có thể ghi trái quyền nếu thiếu row/column predicates; ngược lại, câu SQL có business scope đúng vẫn có thể bị injection khi tự nối raw SQL syntax.

Phòng vệ kết hợp **typed input, field/operation allowlist, actor/tenant context đáng tin, SQL parameter binding, scoped UPDATE/DELETE/INSERT/UPSERT, transactions và optimistic concurrency**, cùng **database grants/RLS/constraints** khi phù hợp. Không lấy quyền từ `tenant_id` client tự khai, không fallback sang query rộng hơn, không tin ORM tự kiểm mọi relationship và không dùng connection đặc quyền cao cho request thường.

Write scope phải được kiểm tra **end-to-end** qua triggers, cascades, outbox, background jobs, webhook, bulk writes, logging, errors và responses. Regression tests cần xác minh **database state và side effects**, trên runtime role thật và nhiều tenants. Nguyên tắc xuyên suốt module phòng chống injection: **dữ liệu không tin cậy không được quyết định cú pháp truy vấn hoặc vượt quá quyền thao tác mà hệ thống đã cấp cho actor**.
