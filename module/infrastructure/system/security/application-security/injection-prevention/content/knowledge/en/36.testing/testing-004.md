# Parameterized query test: kiểm thử sự tách biệt SQL syntax và dữ liệu đầu vào

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **parameterized query test** là gì: kiểm tra ứng dụng thực sự truyền **cấu trúc truy vấn cố định** và **giá trị ràng buộc riêng** cho database driver, thay vì ghép đầu vào không tin cậy vào cú pháp SQL.
2. Phân biệt **SQL parameter binding**, **prepared statement**, **server-side named preparation**, **ORM query parameterization** và escaping bằng tay.
3. Xây dựng **unit tests** trên lớp repository/DB adapter để assert đồng thời SQL text, placeholders, argument list, types và thứ tự tham số.
4. Viết **integration tests** trên một cơ sở dữ liệu thử nghiệm có dữ liệu kiểm soát để chứng minh các ký tự đặc biệt được xử lý như **giá trị**, không làm thay đổi cấu trúc truy vấn hoặc phạm vi kết quả.
5. Bao phủ các nhóm input: dấu nháy, backslash, ký tự xuống dòng, Unicode, wildcard, input rỗng, NULL, số/boolean/date, arrays/batch và kích thước lớn theo schema.
6. Phát hiện các trường hợp **parameterization bị bỏ qua**: raw SQL fragments, dynamic identifiers, `ORDER BY`, `IN (...)` xây sai, `LIKE` wildcard, API `raw/unsafe` của ORM và SQL do stored procedure tạo.
7. Tách biệt **test chống SQL injection** với **test authorization**: query được bind đúng vẫn có thể đọc dữ liệu sai tenant hoặc đối tượng ngoài quyền.
8. Nhận diện sự khác biệt giữa **mock-only tests**, **database integration tests**, **end-to-end API tests**, **property-based tests** và **static analysis**.
9. Thiết lập test environment, fixtures, cleanup, CI và telemetry an toàn: không làm hỏng dữ liệu thật, không log thông tin nhạy cảm hoặc biến tests thành công cụ gây tải.
10. Xây dựng test matrix và checklist cho thay đổi repository/query builder, driver, ORM, schema, database version hoặc filter/search API.

## 1. Parameterized query test là gì?

Trong lập trình ứng dụng, một truy vấn SQL thường có hai phần mang ý nghĩa khác nhau:

- **Cấu trúc SQL** do developer kiểm soát: `SELECT`, `WHERE`, tên bảng/cột, toán tử, thứ tự, các biểu thức đã được cho phép.
- **Giá trị dữ liệu** có thể đến từ client, cơ sở dữ liệu, file nhập, job queue hoặc API khác: `orderId`, `email`, `status`, `minPrice`, `tenantId`.

**Parameterized query** dùng cơ chế binding của database driver để truyền giá trị vào những **vị trí dữ liệu** đã được xác định trong statement, chẳng hạn:

```sql
SELECT id, status, total_cents
FROM sales.orders
WHERE tenant_id = $1 AND status = $2
ORDER BY created_at DESC
LIMIT $3;
```

Các giá trị, ví dụ một tenant UUID, `"paid"` và số `20`, đi theo **kênh tham số riêng** trong API driver, thay vì được nối vào đoạn source SQL.

**Parameterized query test** là phép kiểm tra có hệ thống rằng đường đi đó được bảo toàn: một input dù chứa ký tự giống cú pháp SQL cũng **không trở thành toán tử, comment, chuỗi SQL mới hoặc tên object**.

Nó không chỉ là “gửi một payload rồi thấy API không lỗi”; muốn có độ tin cậy phải kiểm cả **cấu trúc query**, **giá trị parameter**, **kết quả database** và **các policy ngoài SQL syntax**.

## 2. Vì sao testing chủ đề này quan trọng trong injection prevention?

SQL injection xảy ra khi dữ liệu không tin cậy bị diễn giải thành **một phần của SQL source/grammar**. Đây là một dạng của họ injection lớn hơn: NoSQL, LDAP, OS command, XPath, template, XSS và prompt injection cũng có điểm chung là nhầm dữ liệu với chỉ thị/cú pháp.

Mẫu mã dễ mắc lỗi:

```javascript
// KHÔNG AN TOÀN: dữ liệu chưa tin cậy đi thẳng vào SQL text.
const sql =
  "SELECT id FROM sales.orders WHERE status = '" +
  req.query.status + "'";

const rows = await db.query(sql);
```

Đoạn mã khác an toàn hơn về **SQL value binding**:

```javascript
const sql =
  "SELECT id FROM sales.orders WHERE status = $1";
const rows = await db.query(sql, [req.query.status]);
```

Nhưng code review rất dễ bỏ sót một đường **fallback**, một API raw của ORM hoặc đoạn SQL động ở một endpoint khác. Tests giúp biến yêu cầu “không nối input vào query” thành **hợp đồng có thể kiểm chứng và chạy lại khi code thay đổi**.

**Mục đích test không phải chế tạo một SQL payload nguy hiểm**; mục đích là xác nhận dataflow: **untrusted value → argument binding**, và chỉ server-owned constants được tạo thành SQL syntax.

## 3. Parameterization khác escaping bằng tay thế nào?

Một số code tạo SQL bằng cách escape dấu nháy:

```javascript
// KHÔNG NÊN dựa vào escaping thủ công.
const value = userInput.replaceAll("'", "''");
const sql = "SELECT id FROM users WHERE name = '" + value + "'";
```

Vấn đề:

- Escape rule thay đổi theo **SQL dialect, string mode, encoding và query context**.
- Escape đúng cho string literal không áp dụng cho tên bảng/cột, số, `ORDER BY` hay SQL fragments.
- Một code path thiếu `replace` sẽ đưa dữ liệu trở lại cú pháp.
- Double escaping và mismatch giữa client/server có thể làm thay đổi giá trị.
- Test với vài input bình thường có thể không phát hiện thiếu sót.

Với **driver parameter binding**, chính driver/database phụ trách biểu diễn dữ liệu thành giá trị theo contract. Developer không cần tự “chèn ký tự nháy” vào SQL.

```text
UNSAFE:
  SQL source = "... WHERE name = '" + rawValue + "'"

EXPECTED:
  SQL source = "... WHERE name = $1"
  params     = [rawValue]
```

**Đây là điểm then chốt của test:** assert input vẫn nằm trong `params` và statement text **không thay đổi theo giá trị**.

## 4. Prepared statement có nhiều cách thực thi

Thuật ngữ liên quan nhưng không đồng nghĩa tuyệt đối:

| Thuật ngữ | Điều cần kiểm tra |
| --- | --- |
| **Parameterized API** | Driver nhận query template + values dưới dạng đối số riêng |
| **Prepared statement** | SQL được prepare/execute theo semantics của thư viện/DB |
| **Named server-side prepared statement** | Một statement được database cache/định danh để dùng lại, nếu engine/driver hỗ trợ |
| **Driver-side binding/emulated preparation** | Driver có thể biến đổi/escape trước khi truyền sang DB; mức bảo đảm phụ thuộc implementation |
| **ORM query API** | ORM có thể tạo query với parameters, nhưng raw SQL/unsafe APIs vẫn có rủi ro |
| **Stored procedure** | Caller có thể bind parameters vào procedure, nhưng bên trong procedure vẫn có thể ghép **dynamic SQL** |

Không nên viết test đòi **mọi driver đều xuất hiện một server-side `PREPARE` statement**: cơ chế wire protocol, cached preparation và logging khác nhau theo driver, version, dialect.

Mục tiêu chung của bài này là chứng minh **data không ảnh hưởng SQL syntax ở toàn bộ đường thực thi**, đồng thời xác minh API đã dùng binding đúng.

**Một dòng log database hiển thị giá trị đã được render** không tự chứng minh app dùng nối chuỗi; logger có thể hiển thị statement sau khi format. Ngược lại, một code path có dấu `?` hoặc `$1` trong source chưa đủ nếu developer vẫn nối raw input vào phần khác của SQL.

## 5. Quy trình test theo các lớp

```mermaid
flowchart TD
    A["Untrusted input / API request"] --> B["Validation + authorization"]
    B --> C["Repository / ORM query builder"]
    C --> D["Database adapter: SQL text + bound params"]
    D --> E["Database SQL parser / planner"]
    E --> F["Rows / mutation / errors"]
    F --> G["DTO + response"]
    H["Unit tests: SQL shape + parameters"] -.-> C
    I["Integration tests: DB semantics"] -.-> E
    J["E2E tests: API + policy"] -.-> G
    K["Static review, CI, mutation/property tests"] -.-> C
```

Mỗi lớp bắt một loại lỗi khác:

- **Unit test repository:** phát hiện SQL text bị xây từ raw input, placeholder thiếu hoặc sai thứ tự, dynamic identifier ngoài allowlist.
- **Integration test database:** phát hiện khác biệt dialect, type casting, driver binding, behavior của `LIKE`/`IN`/NULL và sai semantics.
- **E2E/API test:** phát hiện endpoint/call path không gọi repository đúng, thiếu tenant policy, lỗi mapping và đường fallback.
- **Static analysis/code review:** tìm các đường tạo raw SQL mà test chưa chạm tới.
- **Property-based/fuzz test:** tạo nhiều values, kiểm invariant về query shape, row scope và value round-trip.

**Một lớp test không thay được mọi lớp.** Mock có thể chứng minh code gọi `db.query(text, params)`, nhưng không chứng minh database xử lý kiểu dữ liệu đúng; integration test một đường happy path có thể không thấy một nhánh debug dùng raw interpolation.

## 6. Thiết lập một query contract rõ ràng

Ví dụ service danh sách đơn hàng có input:

```json
{
  "status": "paid",
  "sortBy": "createdAt",
  "direction": "desc",
  "limit": 20
}
```

Một contract thích hợp:

- `status` là enum `open`, `paid`, `cancelled`.
- `tenantId` đến từ authenticated principal/authorized tenant context, không tin `req.query.tenantId`.
- `sortBy` là enum ánh xạ tới **server-owned column identifier**.
- `direction` là enum chuyển thành literal `ASC` hoặc `DESC`.
- `limit` là số nguyên từ 1 đến 100, truyền qua binding.
- Repository chỉ truy vấn `sales.orders`, trong scope tenant.
- Response có các fields đã được cho phép; không trả `internal_note` hay toàn bộ ORM entity.

**Test phải bắt cả trường hợp cấu trúc query cố định lẫn khi cấu trúc thay theo enum được phép.** Mục tiêu không phải một SQL text duy nhất cho mọi yêu cầu nếu business có hai sort directions; mục tiêu là **tập biến thể do server định nghĩa**, không phải SQL source do client viết.

## 7. Node.js/pg: repository có prepared value binding

Ví dụ JavaScript dùng driver `pg` của PostgreSQL:

```javascript
const ORDER_COLUMNS = Object.freeze({
  createdAt: "created_at",
  total: "total_cents",
  id: "id",
});

const DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC",
});

const STATUSES = new Set(["open", "paid", "cancelled"]);

function buildListOrdersQuery(input, trustedTenantId) {
  if (typeof trustedTenantId !== "string" ||
      trustedTenantId.length === 0) {
    throw new TypeError("Missing authorized tenant");
  }

  if (!STATUSES.has(input.status)) {
    throw new TypeError("Invalid status");
  }
  if (typeof input.sortBy !== "string" ||
      !Object.hasOwn(ORDER_COLUMNS, input.sortBy)) {
    throw new TypeError("Invalid sort field");
  }
  if (typeof input.direction !== "string" ||
      !Object.hasOwn(DIRECTIONS, input.direction)) {
    throw new TypeError("Invalid sort direction");
  }
  if (!Number.isInteger(input.limit) ||
      input.limit < 1 || input.limit > 100) {
    throw new TypeError("Invalid limit");
  }

  const column = ORDER_COLUMNS[input.sortBy];
  const direction = DIRECTIONS[input.direction];
  const text =
    `SELECT id, tenant_id, status, total_cents, created_at
      FROM sales.orders
      WHERE tenant_id = $1 AND status = $2
      ORDER BY ` + column + " " + direction +
    `, id ASC
      LIMIT $3`;

  return {
    text,
    values: [trustedTenantId, input.status, input.limit],
  };
}

async function listOrders(db, input, trustedTenantId) {
  const query = buildListOrdersQuery(input, trustedTenantId);
  return (await db.query(query.text, query.values)).rows;
}
```

Điểm an toàn:

1. `text` chỉ ghép **các lựa chọn đã ánh xạ từ enum sang literal do code sở hữu**.
2. `status`, `tenantId` và `limit` được binding như data.
3. Validation diễn ra **trước** khi `db.query` được gọi.
4. `Object.hasOwn` tránh việc inherited property của object bị hiểu nhầm là key allowlisted.
5. `ORDER BY` có secondary stable sort `id ASC` để pagination dễ kiểm thử.
6. `trustedTenantId` chưa phải một bằng chứng phân quyền chỉ vì được đặt tên như vậy; caller của hàm phải xác minh nó.

**Thực tế production:** Dùng typed DTO (TypeScript/Zod/Ajv...) và authorization service có contract rõ thay vì truyền raw `req.query` vào repository; query này chỉ là ví dụ phù hợp để test.

## 8. Unit test 1: assert SQL text và parameter positions

Với `node:test` và `node:assert`, dùng fake database chỉ ghi nhận query:

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("listOrders binds values in the expected order", async () => {
  const calls = [];
  const fakeDb = {
    query: async (text, values) => {
      calls.push({ text, values });
      return { rows: [] };
    },
  };

  const input = {
    status: "paid",
    sortBy: "createdAt",
    direction: "desc",
    limit: 20,
  };

  await listOrders(fakeDb, input, "tenant-a");

  assert.equal(calls.length, 1);
  assert.match(calls[0].text,
    /WHERE tenant_id = \$1 AND status = \$2/);
  assert.match(calls[0].text,
    /ORDER BY created_at DESC, id ASC/);
  assert.match(calls[0].text, /LIMIT \$3/);
  assert.deepEqual(calls[0].values,
    ["tenant-a", "paid", 20]);
});
```

Vì fake `db.query` chỉ ghi calls, test **không thực thi SQL**. Nó xác nhận ứng dụng truyền **template có placeholder** và **mảng values đúng thứ tự**.

Để tăng độ chặt, thay regex `assert.match` bằng `assert.equal(text, expectedSQL)` đã chuẩn hóa whitespace nếu codebase kiểm soát định dạng; tránh một regex quá rộng có thể PASS dù developer đã thêm raw fragment ở một vị trí khác.

**Không test placeholder đơn thuần**. Một statement có thể vừa có `$1` vừa có `"... " + req.query.sort`; cần assert mọi vùng cấu trúc động đều nằm trong trusted allowlist.

## 9. Unit test 2: giá trị giống cú pháp SQL vẫn nằm ở params

Tạo các chuỗi thử nghiệm **vô hại trong test fixture**, không cần cố gắng tác động dữ liệu thật:

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("untrusted values never enter SQL text", () => {
  const values = [
    "O'Reilly",
    'quoted "value"',
    "backslash \\ value",
    "line 1\nline 2",
    "paren()",
    "dash--marker",
    "semicolon;marker",
    "unicode: Nguyễn / 漢字",
  ];

  for (const value of values) {
    // Dùng một repository/query helper chấp nhận free-text filter
    // thay vì enum status, để data lạ vẫn hợp contract.
    const q = buildSearchByDisplayNameQuery(
      "tenant-a", value
    );

    assert.equal(q.text,
      `SELECT id FROM app.people
       WHERE tenant_id = $1 AND display_name = $2`);
    assert.deepEqual(q.values, ["tenant-a", value]);
    assert.equal(q.text.includes(value), false);
  }
});
```

`buildSearchByDisplayNameQuery` là **hàm mục tiêu do ứng dụng phải triển khai**, không phải built-in. Hợp đồng kỳ vọng của nó là dùng SQL cố định và `values=[tenantId, displayName]`.

**Vì sao không dùng `status` enum ở ví dụ này?** Một status validator đúng sẽ reject `"O'Reilly"` trước khi đến database. Muốn kiểm tra “special characters vẫn là data”, cần một **field thực sự cho phép text tự do** theo contract; đồng thời giữ riêng test validation cho các enum.

Chú ý `assert.equal(q.text.includes(value), false)` hữu ích như một chỉ báo, nhưng chưa đủ cho những giá trị rất ngắn tình cờ xuất hiện trong SQL cố định. **Quan trọng hơn là đối chiếu toàn bộ statement với template approved và mảng params.**

## 10. Unit test 3: query không được thực thi khi validation thất bại

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("invalid sort is rejected before database call", async () => {
  let called = false;
  const fakeDb = {
    query: async () => {
      called = true;
      return { rows: [] };
    },
  };

  await assert.rejects(
    listOrders(
      fakeDb,
      {
        status: "paid",
        sortBy: "unapproved",
        direction: "desc",
        limit: 20,
      },
      "tenant-a"
    ),
    TypeError
  );

  assert.equal(called, false);
});

test("non-integer limit is rejected", () => {
  assert.throws(
    () => buildListOrdersQuery({
      status: "open",
      sortBy: "id",
      direction: "asc",
      limit: "20",
    }, "tenant-a"),
    TypeError
  );
});
```

Test này có ý nghĩa vì **query shape có một số phần không thể binding** (ví dụ column identifiers, sort direction). Các phần đó phải đến từ approved enum. Input sai contract phải bị từ chối **trước** khi gửi SQL.

Ngoài những giá trị lạ, test **array/object/null/undefined** từ HTTP parser: `sortBy=["id"]` không nên bị ép chuỗi thành một identifier, và `limit={...}` không nên được đưa vào SQL builder.

## 11. Unit test 4: invariant của query shape trước mọi input

Một nguyên tắc mạnh:

> Với cùng một lựa chọn cấu trúc đã allowlist, thay đổi giá trị dữ liệu **không được làm thay đổi SQL text**.

Mô hình:

```text
Fixed structural options:
  sortBy = createdAt
  direction = desc

Data values:
  tenantId = A/B
  status = open/paid
  limit = 1..100

Invariant:
  queryText(A, open, 1) == queryText(B, paid, 100)
  queryValues      có thể khác
```

Ví dụ:

```javascript
test("SQL shape does not change with bound values", () => {
  const a = buildListOrdersQuery(
    { status: "open", sortBy: "createdAt",
      direction: "desc", limit: 1 },
    "tenant-a"
  );

  const b = buildListOrdersQuery(
    { status: "paid", sortBy: "createdAt",
      direction: "desc", limit: 100 },
    "tenant-b"
  );

  assert.equal(a.text, b.text);
  assert.notDeepEqual(a.values, b.values);
  assert.deepEqual(a.values, ["tenant-a", "open", 1]);
  assert.deepEqual(b.values, ["tenant-b", "paid", 100]);
});
```

Nếu đổi `sortBy` từ `createdAt` sang `total`, SQL text được phép thay trong **tập các fragments server sở hữu**. Test nên assert danh sách các query shapes cho phép, thay vì yêu cầu một text bất biến cho mọi tham số, kể cả tham số điều khiển cấu trúc đã được validated.

## 12. Khi nào cần integration test với database thật?

Mock chỉ quan sát calls; nó không bắt được:

- Driver không hỗ trợ binding cho một vị trí SQL cụ thể.
- Database type casting sai giữa text/UUID/integer/date.
- ORM dialect tạo SQL ngoài dự kiến.
- `LIKE` và wildcard semantics.
- `IN`/array binding khác nhau giữa engines.
- NULL dùng `= NULL` thay vì `IS NULL`.
- Hành vi transaction/locking/constraint khi có mutation.
- Stored procedure dynamic SQL bên trong.
- Privileges, RLS và query scope trên schema thật.
- Ký tự Unicode/control được driver encode/round-trip.
- Legacy driver hoặc wrapper âm thầm dùng emulated escaping.

Vì vậy một bộ test quan trọng nên chạy trên **DBMS, driver version và SQL dialect tương thích production**, trong **database test cô lập** với dữ liệu giả.

**Không chạy injection-looking test payload lên production data**. Mục tiêu là test value handling và quyền trong môi trường được cấp phép, không phải thực hiện truy vấn phá hoại.

## 13. Dựng fixture database cô lập cho test

Một fixture nên **nhỏ, xác định được kết quả và không chứa dữ liệu thật**:

```text
Tenant A:
  id=1, username=alice, status=active
  id=2, username=O'Reilly, status=active
  id=3, username=star*name, status=inactive

Tenant B:
  id=4, username=alice, status=active
  id=5, username=bob, status=active
```

Fixture này cho phép kiểm tra hai thuộc tính:

1. **SQL value semantics**: username có dấu nháy/dấu sao vẫn được so khớp như dữ liệu.
2. **Authorization/scope semantics**: cùng tên `alice` ở tenant A và B không cho phép lộ record của tenant khác.

Để test mạnh hơn, thêm các giá trị có khoảng trắng, newline, Unicode, dấu chấm phẩy và comment-looking text nhưng **không đòi server thực thi câu lệnh ngoài tập query đã được kiểm soát**.

Cần cô lập database thử nghiệm:

- Instance/schema riêng cho CI, không lấy production secrets.
- Credential test role với quyền hạn cần thiết, không dùng superuser cho mọi test.
- Transaction rollback hoặc dữ liệu được tạo/xóa bởi setup/teardown đáng tin.
- Không phụ thuộc ID hoặc dữ liệu còn sót từ lượt test trước.
- Không cho test suite ghi vào schema production.
- Hạn chế statement timeouts, số rows và chi phí.
- Giữ phiên bản DB/driver/dialect tương ứng với code deploy.
- Có kiểm tra bằng kết quả thực tế, không chỉ in ra SQL text.

**Tệp test không nên là script tạo dữ liệu tấn công trên hệ thống thật.** Những chuỗi trông như SQL syntax ở đây chỉ là fixture text trong một DB cô lập.

## 14. Ví dụ hoàn chỉnh: Python sqlite3 kiểm tra binding

`sqlite3` của Python hỗ trợ parameter binding với dấu `?`. Đây là một ví dụ tự chứa để học **nguyên tắc kiểm thử**, không thay thế integration test trên PostgreSQL/MySQL nếu production dùng các engines đó.

```python
import sqlite3
import pytest


@pytest.fixture
def db():
    conn = sqlite3.connect(":memory:")
    conn.executescript("""
        CREATE TABLE people (
          id INTEGER PRIMARY KEY,
          tenant_id TEXT NOT NULL,
          username TEXT NOT NULL,
          UNIQUE(tenant_id, username)
        );

        INSERT INTO people(id, tenant_id, username)
        VALUES
          (1, 'tenant-a', 'alice'),
          (2, 'tenant-a', 'O''Reilly'),
          (3, 'tenant-a', 'star*name'),
          (4, 'tenant-b', 'alice'),
          (5, 'tenant-b', 'bob');
    """)
    try:
        yield conn
    finally:
        conn.close()


def get_person(conn, tenant_id: str, username: str):
    cursor = conn.execute(
        """
        SELECT id, tenant_id, username
        FROM people
        WHERE tenant_id = ? AND username = ?
        """,
        (tenant_id, username),
    )
    return cursor.fetchone()


def test_regular_value(db):
    assert get_person(db, "tenant-a", "alice") == (
        1, "tenant-a", "alice"
    )


def test_quote_is_data(db):
    assert get_person(db, "tenant-a", "O'Reilly") == (
        2, "tenant-a", "O'Reilly"
    )


def test_sql_looking_value_is_not_sql_syntax(db):
    sql_looking = "unknown' OR 1=1 --"
    assert get_person(db, "tenant-a", sql_looking) is None


def test_same_username_other_tenant_is_not_returned(db):
    assert get_person(db, "tenant-a", "bob") is None
    assert get_person(db, "tenant-b", "bob") == (
        5, "tenant-b", "bob"
    )
```

**Phép chứng minh chính:** nếu input `"unknown' OR 1=1 --"` được bind qua `?`, nó là **một username string**. Test mong không có entry nào khớp, thay vì bất ngờ trả danh sách người dùng.

**Cẩn trọng khi đánh giá test:** Một số query sai vẫn có thể trả 0 rows do dữ liệu fixture hoặc lỗi khác; vì vậy cần test đồng thời **đường binding unit-level** và **kết quả integration-level**. Test này không chứng minh mọi endpoint khác cũng parameterized.

## 15. Python psycopg: placeholder của PostgreSQL khác sqlite3

Với **psycopg phiên bản 3**, placeholder cho values thường viết `%s`, truyền params ở argument riêng:

```python
def find_customer(conn, tenant_id: str, email: str):
    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, tenant_id, email
            FROM app.customers
            WHERE tenant_id = %s AND email = %s
            """,
            (tenant_id, email),
        )
        return cursor.fetchone()
```

Điểm cần test:

- Chữ `%s` ở đây là placeholder của psycopg, **không phải phép format chuỗi Python bằng operator `%`**.
- Tránh `f"...{email}..."`, `"... % email"` hoặc `"...".format(email)` để sinh SQL có input trực tiếp.
- Psycopg binding **giá trị**, không thay SQL identifiers.
- Nếu cần tạo dynamic table/column identifier, dùng safe composition API như `psycopg.sql.Identifier` **kết hợp allowlist và authorization** theo contract.
- Test dùng kết nối tới **PostgreSQL test database** để xác minh types, null, encoding và RLS.

Mẫu sai:

```python
# KHÔNG AN TOÀN: f-string xây SQL từ email raw.
cursor.execute(
    f"SELECT id FROM app.customers WHERE email = '{email}'"
)
```

Một kiểm thử nên tìm mọi code path gọi `cursor.execute` với một SQL string đã được format từ raw input, không chỉ các hàm tên `find_customer`.

## 16. PostgreSQL integration test: đối chiếu với server thật

Đối với Node.js `pg`, một test có thể dùng **test connection string** được cấp riêng, tạo bảng temporary và rollback. Ví dụ minh họa:

```javascript
import test from "node:test";
import assert from "node:assert/strict";
import pg from "pg";

const { Client } = pg;

test("PostgreSQL binds a SQL-looking value as data", async () => {
  if (!process.env.TEST_DATABASE_URL) {
    throw new Error("Require dedicated TEST_DATABASE_URL");
  }

  const client = new Client({
    connectionString: process.env.TEST_DATABASE_URL,
  });
  await client.connect();

  try {
    await client.query("BEGIN");
    await client.query(
      `CREATE TEMP TABLE people_test (
        tenant_id text NOT NULL,
        username text NOT NULL
      )`
    );

    await client.query(
      "INSERT INTO people_test(tenant_id, username) VALUES ($1,$2)",
      ["tenant-a", "alice"]
    );
    await client.query(
      "INSERT INTO people_test(tenant_id, username) VALUES ($1,$2)",
      ["tenant-b", "bob"]
    );

    const sql =
      `SELECT username FROM people_test
       WHERE tenant_id = $1 AND username = $2`;

    const trickyValue = "unknown' OR 1=1 --";
    const unexpected = await client.query(sql, [
      "tenant-a", trickyValue,
    ]);
    assert.deepEqual(unexpected.rows, []);

    const expected = await client.query(sql, [
      "tenant-a", "alice",
    ]);
    assert.deepEqual(expected.rows, [{ username: "alice" }]);
  } finally {
    try {
      await client.query("ROLLBACK");
    } finally {
      await client.end();
    }
  }
});
```

Chú ý:

- Không chạy test này nếu `TEST_DATABASE_URL` trỏ production. Pipeline phải **cưỡng chế dùng môi trường test** qua credentials/network/CI configuration, không chỉ dựa vào tên biến.
- Bảng `TEMP` thuộc connection, nên ví dụ dùng **cùng một client**, không dùng pool query mỗi lần rồi vô tình chuyển connection.
- `ROLLBACK`/`end` cleanup sau test; môi trường test vẫn nên có job timeout.
- Input `"unknown' OR 1=1 --"` là dữ liệu, không làm thay đổi phần `WHERE`.
- Test không kiểm tra phân quyền trên bảng `sales.orders` của ứng dụng; cần suite riêng cho repository/role/tenant.

Nếu production dùng một driver khác, cần test tương ứng với driver đó; **một SQLite smoke test không chứng minh PostgreSQL-specific behavior**.

## 17. Kiểm tra giá trị Unicode và ký tự điều khiển

Một test tốt không chỉ dùng dấu nháy ASCII:

| Loại giá trị | Ví dụ | Mục tiêu |
| --- | --- | --- |
| Dấu nháy đơn | `O'Reilly` | Không kết thúc SQL literal |
| Dấu nháy kép | `say "hi"` | Không ảnh hưởng quoting |
| Backslash | `path\folder` | Driver/DB không đổi giá trị |
| Newline | `first\nsecond` | Không sinh SQL statement mới |
| CR | `first\rsecond` | Không phá query/log format |
| Unicode | `Nguyễn, 東京, 😊` | Encode/decode UTF-8 đúng |
| SQL-looking tokens | `--marker`, `;` | Giữ nguyên data value |
| Wildcard | `%`, `_`, `*` | Phân biệt SQL `LIKE` với exact match |
| NUL | U+0000 | Driver/schema có thể reject; không bypass |
| Input rỗng | `""` | Theo business schema |
| Rất dài | 4K/64K ký tự có kiểm soát | Length quotas/driver behavior |
| Mixed normalization | NFC/NFD | Schema/collation semantics rõ |

**NUL đặc biệt:** một số DB/driver/text types không chấp nhận ký tự NUL, hoặc có semantics khác. Test mong đợi **controlled reject** nếu contract không cho phép, không ép mọi database phải lưu được nó.

**Unicode normalization và collation** ảnh hưởng equality/sorting nhưng khác injection. Nếu user A/B có tên tương tự nhau dưới collation, cần test business uniqueness/identity policy riêng.

## 18. NULL và missing value: binding an toàn không đồng nghĩa đúng logic

Trong SQL, biểu thức `column = NULL` thường không đúng với ý định kiểm tra NULL do three-valued logic.

Ví dụ nếu API có filter `deletedAt` tùy chọn:

```sql
-- Không dùng cách này để tìm những hàng deleted_at IS NULL:
WHERE deleted_at = $1
```

Với `$1 = NULL`, predicate có kết quả **UNKNOWN** trên nhiều DBMS, không phải true. Cách đúng tùy business:

```sql
-- Điều kiện tĩnh khi cần các hàng chưa bị xóa:
WHERE deleted_at IS NULL
```

Hoặc dùng một trong các biến thể **SQL đã được allowlist**:

```javascript
const QUERY_ACTIVE =
  "SELECT id FROM records WHERE tenant_id = $1 AND deleted_at IS NULL";

const QUERY_DELETED =
  "SELECT id FROM records WHERE tenant_id = $1 AND deleted_at IS NOT NULL";
```

Test các trường hợp:

1. Parameter thiếu hoàn toàn.
2. `null` được gửi có chủ đích.
3. Empty string so với NULL.
4. Undefined ở runtime và serialization của driver.
5. Boolean/số 0 là giá trị hợp lệ, không bị nhầm với “không có input”.
6. Collation/type casting đúng.

**Parameterized query chỉ bảo đảm separation of data/syntax; nó không tự chữa logic predicate sai.**

## 19. Test `LIKE`: binding không ngăn wildcard semantics

Đây là một lỗi hay bị nhầm là SQL injection:

```sql
SELECT id
FROM app.people
WHERE display_name LIKE $1;
```

Nếu caller truyền `"%"` như parameter, database vẫn diễn giải `%` là **wildcard của LIKE**, dù input không thay đổi **cú pháp statement**. Query đã chống SQL injection nhưng có thể **tìm nhiều kết quả hơn kỳ vọng**.

Nếu ứng dụng muốn tìm **literal substring** và tự thêm wildcard ngoài dữ liệu, escape wildcard characters theo dialect:

```javascript
function escapeLikeValue(value) {
  if (typeof value !== "string" || value.length > 100) {
    throw new TypeError("Invalid search text");
  }
  return value.replace(/[!%_]/g, (char) => "!" + char);
}

function buildLiteralContainsQuery(tenantId, searchTerm) {
  const pattern = "%" + escapeLikeValue(searchTerm) + "%";

  return {
    text:
      `SELECT id FROM app.people
       WHERE tenant_id = $1
         AND display_name LIKE $2 ESCAPE '!'`,
    values: [tenantId, pattern],
  };
}
```

Ý nghĩa:

- `ESCAPE '!'` là một literal cố định của SQL source.
- `%` và `_` trong user value được chuyển thành **literal match**.
- Hai dấu `%` ngoài cùng do server thêm để hỗ trợ “contains”.
- Query vẫn dùng binding cho `pattern`.
- Test cần chạy trên DB dialect đang dùng vì collation/case sensitivity/LIKE behavior khác nhau.
- Nếu ý định business là cho phép user dùng wildcard, phải thiết kế một **query DSL/contract** với resource quotas, không tự gọi mọi wildcard input là injection.

**Phân biệt rõ hai bug:** `LIKE` wildcard broadening là **query semantics/authorization/resource-policy issue**; SQL injection là input trở thành source syntax.

## 20. Test dynamic `ORDER BY` và identifiers

Một SQL parameter thường **không thể thay column identifier hoặc keyword**. Query kiểu:

```sql
ORDER BY $1
```

không thể được xem là một cách chung để chọn cột `created_at` khi `$1` chứa string `"created_at"`; ở nhiều DBMS, đó là một constant expression hoặc semantics không mong đợi.

Cách đúng: map enum sang **trusted SQL fragments**:

```javascript
const SORT_FIELDS = {
  newest: "created_at",
  price: "total_cents",
};

function makeSortClause(field, direction) {
  if (typeof field !== "string" ||
      !Object.hasOwn(SORT_FIELDS, field)) {
    throw new TypeError("Invalid sort");
  }
  if (direction !== "asc" && direction !== "desc") {
    throw new TypeError("Invalid direction");
  }

  return "ORDER BY " + SORT_FIELDS[field] + " " +
    (direction === "asc" ? "ASC" : "DESC");
}
```

Test nên assert:

- Chỉ hai cột được hỗ trợ.
- `asc`/`desc` được biến thành literal do code sở hữu.
- Không chấp nhận array/object/null hoặc string lạ.
- Không thực thi DB query khi input bị reject.
- Mọi SQL statement shape sinh được đều nằm trong **finite approved set**.
- Value parameters ở các phần `WHERE`/`LIMIT` vẫn bind riêng.

**Không cố bind tên bảng/cột bằng cách quote nó như string literal**. Khi dynamic identifier thực sự cần thiết, hãy dùng API quote identifiers của driver **sau khi authorization và allowlist**.

## 21. Test `IN` và arrays/batch queries

Lỗi phổ biến khi lọc theo nhiều IDs:

```javascript
// KHÔNG AN TOÀN: nối string từ client vào SQL list.
const sql =
  "SELECT id FROM orders WHERE id IN (" +
  req.query.ids.join(",") + ")";
```

Một cách cho PostgreSQL:

```sql
SELECT id, tenant_id
FROM sales.orders
WHERE tenant_id = $1
  AND id = ANY($2::bigint[]);
```

Giá trị `$2` là một **array được driver binding theo PostgreSQL contract**. Điều kiện phải được test:

- Array có 0, 1 hoặc nhiều IDs.
- Mỗi phần tử đúng kiểu bigint/range; reject objects/invalid strings.
- Per-request count cap, ví dụ tối đa 100 IDs.
- Không có string interpolation của IDs.
- ID dù hợp lệ vẫn không cho đọc ngoài tenant.
- Duplicate IDs và result order được định nghĩa rõ.
- Query performance/batch work nằm trong budget.

Với driver/DBMS không hỗ trợ bind array vào `ANY`, dùng **query builder tạo đúng số placeholders** từ độ dài list đã giới hạn và bind từng giá trị. Đừng nối các giá trị IDs đã serialize thành chuỗi SQL.

**Empty list** có thể được trả trực tiếp thành `[]` theo contract mà không gọi DB; test case này phải rõ, không tạo `IN ()` sai cú pháp rồi fallback sang query không filter.

## 22. Test numeric, date/time và boolean binding

Một số bug SQLi được che bởi việc client gửi text nhưng code kỳ vọng số:

```json
{"limit": "20", "minTotal": "1000"}
```

Nếu API contract yêu cầu numbers, server nên parse/validate trước:

```javascript
function requirePageSize(input) {
  if (!Number.isInteger(input) || input < 1 || input > 100) {
    throw new TypeError("Invalid page size");
  }
  return input;
}
```

Test nên xem:

- `"20"` (string) có bị reject hay được parse minh bạch?
- `NaN`, `Infinity`, số âm, phân số, quá lớn bị reject?
- Timestamp có timezone/precision rõ ràng?
- String date bất thường không bị nối vào SQL text?
- Values kiểu boolean không bị nhầm thành `"true"` string nếu business không cho?
- `0` và `false` có được giữ khi cần, không bị default `||` làm mất?

**Đúng type là input validation; đúng parameter binding là chống injection**. Cả hai cùng bảo vệ, nhưng test phải nêu rõ assertion tương ứng.

## 23. Test stored procedures và dynamic SQL bên trong

Một lời gọi stored procedure có thể có **bind parameters**:

```sql
CALL app.search_orders($1, $2);
```

Nhưng implementation của procedure có thể nhận `$2` và ghép nó vào dynamic SQL, ví dụ một filter hoặc tên bảng, khiến injection xuất hiện **bên trong database**.

Khi review/test procedure:

1. Xem source/contract của procedure trong phạm vi được phép.
2. Phân biệt static SQL, `EXECUTE ... USING` (trong dialect hỗ trợ), dynamic identifiers và string interpolation.
3. Test từ caller tới **effects bên trong procedure**, không chỉ assert caller dùng placeholders.
4. Kiểm tra permissions của procedure owner/definer và role của caller.
5. Giới hạn cho phép dynamic identifiers bằng allowlist/quoting.
6. Thử nhiều code paths của procedure (conditional branches, sort modes).
7. Xác minh unauthorized rows/side effects không xuất hiện.

Ví dụ PostgreSQL PL/pgSQL cho **dynamic query với value binding**:

```sql
-- Ví dụ bên trong PL/pgSQL, tham số đầu vào phải có kiểu phù hợp.
EXECUTE
  'SELECT id FROM sales.orders WHERE tenant_id = $1 AND status = $2'
USING trusted_tenant_id, requested_status;
```

`USING` ở đây là cơ chế binding **giá trị** trong dynamic statement của PL/pgSQL, khác với việc nối `requested_status` vào string SQL.

**Không kết luận “procedure an toàn vì caller đã parameterize”.** Test phải bao phủ sink cuối cùng bên trong procedure và security context của nó.

## 24. ORM: đường an toàn và đường thoát raw SQL

Một ORM có thể hỗ trợ query APIs an toàn:

```typescript
// Pseudocode ORM; API thực tế phụ thuộc ORM/version.
const orders = await repository.findMany({
  where: {
    tenantId: authorizedTenantId,
    status: validatedStatus,
  },
  take: validatedLimit,
});
```

Nhưng nhiều ORMs cũng có **raw SQL methods**. Những rủi ro cần test:

- `queryRawUnsafe` hoặc tương đương nhận string đã nối từ input.
- ORM template tag có semantics khác khi được dùng đúng tag hay chuyển qua string sớm.
- Dynamic field/column/ORDER BY được thêm bằng raw fragment.
- Value binding bị bỏ qua ở một code path export/report.
- Scope tenant/soft-delete/default filters bị tắt.
- N+1 relation/lazy loading phát query khác không áp policy.
- ORM versions/dialects thay behavior khi upgrade.

Không thể khẳng định một API raw nào đó **luôn** unsafe trong mọi cách gọi; cần đọc contract của thư viện cụ thể. Trong lesson này, nguyên tắc kiểm thử là assert **SQL/parameter interface của adapter thực sự dùng** và chạy integration trên dialect production.

**ORM không thay object authorization**. Một method an toàn về SQL syntax có thể vẫn leak customer records nếu repository filter sai.

## 25. NoSQL và các query builders không dùng SQL placeholders

Bài này tập trung **SQL parameterized query tests**, nhưng cùng mục tiêu “data không trở thành query structure” áp dụng cho nhiều công nghệ khác — **với API phòng vệ khác nhau**.

Ví dụ một API MongoDB có thể nhận:

```json
{"status":"paid"}
```

Nếu app đưa raw object từ request vào filter:

```javascript
// KHÔNG AN TOÀN về query shape nếu client được gửi operators.
const orders = await collection.find(req.body.filter).toArray();
```

thì client có thể điều khiển operator/query shape. Đây không phải SQL string injection, và không khắc phục bằng SQL placeholder `$1`.

Mẫu tốt hơn:

```javascript
const status = req.body.status;
if (!["open", "paid", "cancelled"].includes(status)) {
  throw new TypeError("Unsupported status");
}

const rows = await collection.find({
  tenantId: authorizedTenantId,
  status: status,
}).limit(100).toArray();
```

Tests tương ứng:

- `status` phải là string enum, không nhận object chứa operator.
- Query object keys do server tạo; client không chọn `$where`/query operators.
- Tenant scope lấy từ trusted principal.
- NoSQL client serialization và index/work limits được test thực tế.
- Dynamic projections/sort keys theo allowlist.
- Data khỏi bị đưa vào JavaScript eval/aggregation expressions.

**Đừng dùng “test có SQL placeholder” để chứng minh NoSQL/LDAP/XPath/OS command đã an toàn.** Mỗi sink có grammar và safe API riêng.

## 26. LDAP/XPath/OS command là các bài kiểm thử khác, không dùng nhầm SQL binding

Họ injection lớn hơn có một mẫu chung: **dữ liệu không tin cậy bị diễn giải thành cú pháp**. Tuy nhiên, API bảo vệ **không có cùng tên** ở mọi nơi.

| Sink | Kiểm soát ưu tiên | Test trọng tâm |
| --- | --- | --- |
| **SQL** | Prepared/parameterized values; identifier allowlist | SQL template + values tách biệt |
| **MongoDB/NoSQL** | Typed query objects, operator allowlist | User không điều khiển query operators |
| **LDAP filter** | Assertion-value escaping theo LDAP filter grammar | Input không đổi filter operator/shape |
| **XPath/XQuery** | Variable binding/parameterized evaluator nếu engine hỗ trợ | Input không thành XPath expression |
| **OS command** | `execFile`/argv, không shell, option/path policy | Input không thành shell syntax/extra options |
| **HTML/JS** | Contextual output encoding và safe DOM APIs | Input không trở thành markup/source script |
| **Template engine** | Data bindings, không compile user templates | Input không thành template expression |
| **LLM/tool output** | Trust-boundary/policy enforcement | Untrusted text không được nâng quyền thành instruction |

Một test suite có thể **dùng chung cách lập ma trận trust boundaries**, nhưng **không tái sử dụng kết luận “SQLi test PASS”** để chấm an toàn cho LDAP hoặc XSS.

Với `LIKE` hay NoSQL operators, thậm chí cùng database cũng cần phân biệt **syntax injection** với **business query semantics**.

## 27. Property-based testing: kiểm invariant thay vì vài chuỗi mẫu

Bên cạnh bảng input mẫu, **property-based testing** tạo nhiều values từ một generator, rồi kiểm các invariant chung.

Ví dụ dùng `fast-check` (cần thêm dependency vào dự án test nếu chưa có):

```javascript
import { test } from "node:test";
import assert from "node:assert/strict";
import fc from "fast-check";

function buildSearchByDisplayNameQuery(tenantId, displayName) {
  if (typeof tenantId !== "string" ||
      typeof displayName !== "string" ||
      displayName.length > 200) {
    throw new TypeError("Invalid input");
  }

  return {
    text:
      `SELECT id FROM app.people
       WHERE tenant_id = $1 AND display_name = $2`,
    values: [tenantId, displayName],
  };
}

test("any accepted free-text value remains a bound parameter", () => {
  const expectedSQL =
    `SELECT id FROM app.people
     WHERE tenant_id = $1 AND display_name = $2`;

  fc.assert(
    fc.property(fc.string({ maxLength: 200 }), (value) => {
      const query = buildSearchByDisplayNameQuery(
        "tenant-a", value
      );

      assert.equal(query.text, expectedSQL);
      assert.deepEqual(query.values,
        ["tenant-a", value]);
      assert.equal(query.values.length, 2);
    }),
    { numRuns: 300 }
  );
});
```

Trong ví dụ:

- Generator có thể tạo Unicode/control characters theo khả năng phiên bản library, nhưng **không bảo đảm bao phủ mọi encoding/Unicode case**.
- Test kiểm source invariant, không xác nhận database behavior.
- `fc.assert` chạy test trong process, không gửi các input đến production.
- Nếu generator tạo một value nằm ngoài business schema, test nên mong **reject có kiểm soát**, thay vì mong tất cả values đều hợp lệ.
- Seed, số runs và shrink output nên được ghi để tái hiện bug, nhưng không log data thật.

**Đừng để fuzz tests tạo hàng triệu queries trên database chung.** Dùng unit generators cho phần lớn số lần thử, integration runs với sample/budget phù hợp.

## 28. Mutation testing: test có thực sự bắt lỗi nối chuỗi không?

Một test thường trông đáng tin vì đã gửi một chuỗi SQL-looking và thấy response 200. Nhưng nếu test không assert query text hoặc returned rows, nó có thể PASS dù code đã nối input.

**Mutation testing** kiểm tra sức mạnh của test bằng cách tạm thay một chi tiết trong code ở môi trường test:

```text
Original:
  db.query(
    "SELECT id FROM people WHERE username = $1",
    [username]
  )

Mutation:
  db.query(
    "SELECT id FROM people WHERE username = '" + username + "'"
  )
```

Test **nên FAIL** khi mutation làm mất separation. Đây là cách đánh giá tính nhạy của test, không phải triển khai code dễ bị injection.

Các mutations khác:

- Xóa `AND tenant_id = $2`.
- Chuyển `ORDER BY` từ allowlist sang raw input.
- Dùng `SELECT *` thay column allowlist.
- Đổi params order.
- Bỏ validation `limit` hoặc sort field.
- Thay typed DB adapter bằng raw query method.
- Cho một branch fallback dùng `queryRawUnsafe`.

**Mutation runner chỉ chạy trên code/test environment được cấp phép**, không để mutation thay đổi production artifact hoặc database. Nếu test không bắt một mutation đáng nguy hiểm, hãy tăng assertion hoặc tạo test mới cho code path đó.

## 29. Query-shape fingerprint: tín hiệu phụ, không là chứng cứ duy nhất

Một số hệ thống ghi **query fingerprints** nhằm nhóm các statements có cùng cấu trúc, chẳng hạn chuẩn hóa whitespace và placeholder positions.

Ví dụ:

```text
SELECT ... WHERE email = $1
SELECT ... WHERE email = $1
  => cùng shape cho mọi email

SELECT ... WHERE email = 'alice@example.test'
SELECT ... WHERE email = 'bob@example.test'
  => có thể tạo nhiều shapes nếu raw values bị inline
```

Nhưng một fingerprint/normalizer có thể:

- Loại giá trị literal khỏi cả raw-string SQL, vô tình gộp **unsafe interpolation** vào cùng shape.
- Thay alias, whitespace hoặc dialect formatting giữa versions.
- Bỏ qua dynamic table/column names.
- Không phân biệt một câu SQL hợp lệ nhưng sai authorization.
- Không nhìn thấy dynamic SQL bên trong stored procedures hoặc ORM thứ cấp.
- Ghi nguyên SQL vào logs gây lộ PII nếu cấu hình sai.

Vì vậy:

**Primary assurance:** review code/adapter interface + tests text/params + DB integration.

**Supplemental signal:** query fingerprint baselines, dynamic query count, error categories và regressions sau release.

Không khẳng định “fingerprint không đổi nên không có injection” nếu app có nhánh chưa được thực thi hoặc monitor đã chuẩn hóa quá mạnh.

## 30. Kết quả database là một phần của test oracle

Một test cần định nghĩa **kết quả đúng** trước khi gọi database. Ví dụ:

```text
Fixture:
  tenant A: alice, bob
  tenant B: alice, carol

Query:
  (tenant=A, username=alice)

Expected:
  đúng 1 row của tenant A

Query:
  (tenant=A, username=carol)

Expected:
  0 rows

Query:
  (tenant=A, username="unknown' OR 1=1 --")

Expected:
  0 rows, không có side effect
```

**Không chỉ assert “không exception”**. Một query không lỗi có thể đã trả tất cả rows. **Không chỉ assert “số rows ít hơn 100”** vì dữ liệu test không đủ lớn để thấy một condition bị bỏ.

Nên kiểm tra:

- Row IDs và tenant IDs đúng.
- Không có extra rows.
- Không có mutation nếu endpoint chỉ đọc.
- Không có stored procedure/trigger side effect ngoài contract.
- Kết quả type/collation/NULL đúng.
- Error code phù hợp cho invalid value.
- Đối với update, `rowCount` và state sau transaction đúng.
- Không có dữ liệu nhạy cảm lọt vào output/logs.

**Test oracle** là kỳ vọng được xác định bằng business contract và fixture, không phải chỉ copy kết quả đang có từ implementation rồi chấp nhận.

## 31. Test tenant authorization khác với SQLi test

Một query sau chống SQLi:

```sql
SELECT id, tenant_id, status
FROM sales.orders
WHERE id = $1;
```

Giá trị `$1` vẫn được bind chính xác. Nhưng nếu client A biết một `id` của tenant B, database có thể trả record B. Đây là **BOLA/IDOR**, không phải SQL injection.

Test chống injection:

```text
Input chứa dấu quote/comment-looking text
  -> SQL text không thay
  -> params chứa input như data
```

Test authorization:

```text
Principal A + ID thuộc tenant B
  -> không nhận row B
  -> không sửa row B
  -> không có side effect/cache leak
```

Một repository thích hợp:

```sql
SELECT id, tenant_id, status
FROM sales.orders
WHERE id = $1
  AND tenant_id = $2;
```

`$2` phải lấy từ **trusted tenant context** đã authorize. Nếu quyền phức tạp hơn tenant-level (owner/team/group), cần thêm object-level policy.

**Kiểm thử tốt viết riêng assertions cho cả hai tính chất**; không dùng một kết quả “API trả 404” để khẳng định cả SQLi lẫn access control đã được giải quyết.

## 32. Test giới hạn privileges của database role

Dù ứng dụng parameterized, một database role quá đặc quyền có thể làm tăng hậu quả của bug khác hoặc leak qua đường code chưa kiểm tra.

Một integration suite nên:

- Kết nối bằng **runtime application role**, không chỉ migration admin.
- Kiểm tra role chỉ có `SELECT`/`INSERT`/`UPDATE` cần thiết.
- Thử truy vấn direct table nhạy cảm mà runtime role **không nên** được phép.
- Review `SECURITY DEFINER` functions và stored procedures.
- Xác minh RLS/tenant policy áp dưới đúng role, ownership và connection settings.
- Kiểm tra view owner/invoker semantics nếu app query qua view.
- Không bypass role switching/tenant context do test chạy bằng superuser.

Một test setup bằng superuser có thể tạo schema fixtures; **nhưng request path đang được kiểm thử** nên dùng identity và quyền giống production để phát hiện effective privilege mismatch.

Đây là **defense in depth** và authorization test, không thay primary SQL parameterization test.

## 33. Test transaction và rollback khi query mutation

Đối với `UPDATE`, `DELETE` hoặc `INSERT`, chỉ kiểm tra statement text chưa đủ. Cần quan sát database side effects trong **transaction test**:

```sql
UPDATE sales.orders
SET status = $1
WHERE id = $2 AND tenant_id = $3;
```

Một test contract:

```text
Given:
  order 101 belongs tenant A, status=open
  order 201 belongs tenant B, status=open

When:
  user A updates order 101 to paid

Then:
  exactly one row changed
  order 101 status=paid
  order 201 still open

When:
  user A attempts update order 201

Then:
  zero rows changed / forbidden
  no unauthorized event/job generated
```

Ngoài binding, test:

- `rowCount` phù hợp business rule.
- Fields không nằm trong patch allowlist không bị đổi.
- Transaction rollback khi constraint/authz error.
- Audit/log không chứa secrets/raw SQL input.
- Concurrency/correctness khi owner/tenant của object thay đổi.
- Không có fallback chạy query thiếu `tenant_id` để “sửa lỗi không tìm thấy”.

**Một query parameterized hoàn toàn vẫn có thể xóa nhiều rows nếu `WHERE` viết sai hoặc thiếu.** Đó là lỗi logic/quyền mà test cần phát hiện song song.

## 34. Kiểm thử SQL error handling và response privacy

Một input sai kiểu hoặc SQL constraint có thể gây lỗi database. Một service nên map lỗi thành **mã công khai ổn định**, không trả raw query text/params/stack.

Ví dụ anti-pattern:

```javascript
// KHÔNG AN TOÀN cho public error response:
catch (error) {
  return res.status(500).json({
    message: error.message,
    query: sql,
    params: values,
    stack: error.stack,
  });
}
```

Điều cần test:

1. Input sai kiểu bị reject bằng error code theo schema.
2. Constraint violation không làm lộ SQL internals hoặc PII.
3. Query timeout được map thành lỗi phù hợp và cancellation theo policy.
4. Không serialize `error.query`, `error.detail`, `error.parameters` hoặc stack.
5. Có request ID do server tạo và safe operation ID.
6. Không log raw values ở hệ thống telemetry có quyền rộng.
7. Unexpected exceptions không đi qua debug middleware để lộ thông tin.

**SQLi test PASS không chứng minh error handling an toàn.** Một prepared statement có thể vẫn làm lộ email/token trong exception hoặc query logs nếu ứng dụng serialize raw arguments.

## 35. Độ nhạy của logs, traces và query capture

Trong quá trình test, developer thường bật SQL logging để quan sát statement. Nhưng query logs có thể chứa:

- Emails, usernames, phone numbers.
- Search terms và dữ liệu tenant.
- Session identifiers, secrets nếu design sai.
- Full SQL text chứa literal values ở legacy code path.
- Trace attributes do ORM tự tạo.
- `bind values` được formatter hiển thị trong log.

Khuyến nghị:

- Unit test dùng fake adapter để assert text/params **trong memory của test process**, không cần log ra console.
- Integration test chỉ dùng synthetic markers.
- CI artifact không lưu raw DB query values nếu không cần.
- Với logging ở production, dùng operation ID/query shape/cost metrics thay vì full parameters.
- Redaction là lớp phụ, không phải lý do cho phép mọi secret vào logs.
- Khi báo lỗi test, cung cấp case ID, assertion và context tối thiểu.
- Không snapshot toàn bộ user object hay connection config.
- Xem retention và quyền đọc CI/APM/logging platform.

**Param binding không làm data bí mật biến mất khỏi query thực thi**. Database vẫn nhận value để so sánh; chỉ có ranh giới **ngữ pháp** được bảo vệ.

## 36. Test schema migrations và version thay đổi

Một lần nâng cấp driver/ORM hoặc schema có thể ảnh hưởng:

- Kiểu `id` từ integer sang UUID.
- Enum `status` hoặc nullable columns.
- Index/collation của text search.
- Query builder sinh placeholders khác dialect.
- ORM chuyển method safe sang raw SQL.
- Stored procedure signature/implementation.
- RLS/policy và runtime role grants.
- Caching/preparation behavior.
- Logging của bound values.
- `LIKE`/`ILIKE` semantics và collation.
- Array/batch binding.
- Session/transaction handling.

Do đó regression suite cần chạy khi:

1. Sửa repository hoặc filter API.
2. Sửa database connection/driver configuration.
3. Upgrade ORM/SQL builder/DBMS.
4. Thêm `ORDER BY` hoặc tìm kiếm mới.
5. Thêm report/export/analytics route.
6. Sửa stored procedure/view hoặc DB role.
7. Chuyển `raw` queries sang prepared API và ngược lại.
8. Đổi serialization/type-validation library.
9. Thay tenant/ACL policy.
10. Cập nhật database proxy/pooler.

**Một test PASS trên SQLite không thay integration test của PostgreSQL** nếu production phụ thuộc các tính năng như `ANY($1::uuid[])`, RLS hoặc dialect-specific casting.

## 37. Test performance và DoS dù query đã parameterized

Một query an toàn về syntax vẫn có thể tốn nhiều tài nguyên:

```sql
SELECT id
FROM app.audit_events
WHERE tenant_id = $1 AND details ILIKE $2
ORDER BY created_at DESC
LIMIT $3;
```

Nếu `$2` là pattern với leading wildcard, database có thể phải scan rất nhiều rows. Parameterization **không bảo đảm index được dùng hoặc response nhanh**.

Nên test:

- Query deadline và timeout.
- `LIMIT`/max page size.
- Search text length bounds.
- Number of queries per request.
- `IN`/array size caps.
- Query plan regressions và index coverage trong môi trường performance test.
- DB connection pool saturation.
- Pagination (đặc biệt deep OFFSET).
- Caching và per-tenant rate limits.
- Behavior khi query bị hủy.
- Không log/capture khối lượng lớn dữ liệu trong error path.

**Performance/availability test không cần dùng payload khai thác SQLi**. Nó cần giá trị hợp lệ ở trường hợp biên và datasets đủ để tạo workload đại diện, trên môi trường có quyền.

## 38. CI pipeline: kiểm thử lặp lại, không phụ thuộc người nhớ

Một pipeline phù hợp:

```text
Commit / pull request
  -> lint/static analysis for unsafe SQL construction
  -> unit tests: text + params + validation
  -> property-based tests (bounded runs)
  -> integration: dedicated DB/schema/role
  -> API authorization/response tests
  -> dependency/driver version checks
  -> release gate with test artifacts & owners
```

Những yêu cầu chính:

- Unit suite chạy nhanh, deterministic.
- Integration DB được khởi tạo từ schema migrations đã review.
- Không dùng production data/credentials.
- Database tests được cô lập, cleanup chắc chắn.
- CI permissions giới hạn; untrusted PR code không nhận secrets production.
- Test labels phân biệt SQLi, authorization, input validation, output privacy và performance.
- Flaky tests được điều tra, không tắt security assertions để qua build.
- Cần coverage các repository methods, không chỉ một endpoint mẫu.
- Bản vá lỗ hổng phải thêm regression test vào đúng lớp bị lỗi.

**Test và static scanner là công cụ đánh giá**, không thay code review/risk acceptance của thay đổi có khả năng ảnh hưởng nhiều dữ liệu.

## 39. Xác định đủ test cases bằng cách đi ngược từ sinks

Không phải chỉ xét route `GET /orders`. Hãy inventory toàn bộ nơi application tạo truy vấn:

- Login/user lookup và password reset.
- Detail/list/search/count.
- Reports, export CSV/PDF.
- GraphQL field resolvers.
- Admin tooling và support dashboards.
- Background jobs từ queue.
- Scheduled ETL/import tasks.
- Stored procedures và database functions.
- ORM raw queries.
- Migration utilities nhận dynamic identifiers.
- Tenant-specific schema/table mapping.
- Notification rules, audit log filters.
- Webhook-triggered search/updates.
- Saved queries được lưu từ trước (second-order input).
- API fallback/retry/error recovery paths.

Đối với mỗi sink, trả lời:

1. SQL source đến từ đâu?
2. Những phần nào được phép thay đổi cấu trúc?
3. Những dữ liệu nào bắt buộc phải bind?
4. Query có bao nhiêu branches?
5. Nếu request không hợp lệ, DB có được gọi không?
6. Nếu caller không được quyền, query có lộ/đổi rows không?
7. Có đường thứ cấp tái sử dụng raw input sau khi lưu không?
8. Đã có unit/integration tests nào kiểm đúng contract này?

**Coverage theo HTTP endpoint chưa chắc tương đương coverage theo SQL sink** vì một endpoint có thể gọi nhiều repositories hoặc một repository có thể được dùng bởi jobs không qua HTTP.

## 40. Java JDBC: test cơ chế `PreparedStatement` đúng API

Trong Java, `PreparedStatement` cho phép đặt parameter values bằng các setters có kiểu:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class CustomerRepository {
    public boolean existsByEmail(
        Connection connection,
        String tenantId,
        String email
    ) throws SQLException {
        final String sql =
            "SELECT 1 FROM customers " +
            "WHERE tenant_id = ? AND email = ?";

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {
            statement.setString(1, tenantId);
            statement.setString(2, email);

            try (ResultSet rows = statement.executeQuery()) {
                return rows.next();
            }
        }
    }
}
```

**Điểm nên kiểm tra bằng test:**

- `connection.prepareStatement` nhận SQL **cố định**.
- `statement.setString(1, tenantId)` và `setString(2, email)` nhận dữ liệu, không format vào SQL.
- Mọi path execution đều dùng `executeQuery()` trên statement đã bind.
- Null/type handling đúng nếu dùng `setNull` và SQL types.
- Không có fallback sang `Statement.executeQuery("..."+email)`.
- Query scope có tenant/object/ACL theo contract.
- Errors không log hoặc trả raw PII/SQL text ngoài policy.

Một **unit test** có thể spy/mock `Connection` và `PreparedStatement` để assert lời gọi `prepareStatement(sql)` và `setString(index, value)`. Một **integration test** trên JDBC driver/DBMS production-compatible xác nhận query behavior.

**Không coi việc class có tên `PreparedStatement` là bằng chứng đủ** nếu phần SQL truyền vào constructor đã chứa một fragment ghép từ raw input, ví dụ dynamic `ORDER BY`.

## 41. Go `database/sql`: query với variadic args

Trong Go, package `database/sql` cho phép truyền arguments riêng:

```go
package repository

import (
    "context"
    "database/sql"
)

type Person struct {
    ID int64
    TenantID string
    Username string
}

func FindPerson(
    ctx context.Context,
    db *sql.DB,
    tenantID string,
    username string,
) (*Person, error) {
    // Ví dụ PostgreSQL driver dùng $1/$2.
    const query = `
      SELECT id, tenant_id, username
      FROM app.people
      WHERE tenant_id = $1 AND username = $2
    `

    var p Person
    err := db.QueryRowContext(
        ctx, query, tenantID, username,
    ).Scan(&p.ID, &p.TenantID, &p.Username)

    if err == sql.ErrNoRows {
        return nil, nil
    }
    if err != nil {
        return nil, err
    }
    return &p, nil
}
```

**Chú ý:** Trong ví dụ ở trên, dấu `` bao quanh multiline SQL là **Go raw string literal**. Cú pháp placeholder `$1`/`$2` dành cho driver PostgreSQL phù hợp; MySQL/SQLite drivers thường dùng quy ước khác.

Test:

1. Query string constant không nhận raw username.
2. Arguments truyền đúng thứ tự.
3. Context deadline hoạt động trên driver thật.
4. `sql.ErrNoRows` được xử lý đúng contract.
5. Không trả raw DB error details ra client.
6. Tenant object scope và privilege vẫn được bảo đảm.

Có thể dùng SQL mock library phù hợp hoặc test container/database riêng; **đừng chỉ kiểm tra chuỗi source code bằng regex**.

## 42. Ma trận kiểm thử Parameterized query test

| ID | Kiểm thử | Kỳ vọng chính |
| --- | --- | --- |
| P01 | Giá trị thông thường | Đúng rows, params đúng |
| P02 | Dấu nháy đơn `O'Reilly` | Data không phá string literal |
| P03 | Dấu nháy kép | Value được giữ nguyên |
| P04 | Backslash | Không tự escape sai/double-escape |
| P05 | Newline và carriage return | Data không đổi SQL statement |
| P06 | Dấu chấm phẩy/comment-looking text | Không tạo thêm statement/comment |
| P07 | Unicode đa ngôn ngữ | Round-trip hoặc controlled reject |
| P08 | NUL | Reject/handle theo driver contract |
| P09 | Empty string | Rõ khác NULL |
| P10 | NULL | Predicate đúng SQL three-valued logic |
| P11 | Boolean true/false | Type mapping và defaults đúng |
| P12 | Số nguyên 0/âm/quá lớn | Contract numeric/range |
| P13 | Date/time/time zone | Correct type/canonical semantics |
| P14 | Very long text | Length quota, no SQL shape change |
| P15 | Many different inputs | SQL text invariant cho same structure |
| P16 | Placeholder count | Khớp đúng số values |
| P17 | Parameter order | `tenantId`/`status`/`limit` đúng vị trí |
| P18 | Missing parameter | Controlled validation/driver error |
| P19 | Extra parameter | Không silently ignore ngoài contract |
| P20 | Unknown sort column | Reject trước DB call |
| P21 | Sort direction lạ | Reject, không nối raw fragment |
| P22 | Allowed sort choices | Chỉ SQL source variants từ registry |
| P23 | Dynamic table/view name | Server allowlist + proper identifiers |
| P24 | `LIKE "%"` | Wildcard được hiểu theo business policy |
| P25 | Literal `%` và `_` trong search | Escape LIKE nếu search literal |
| P26 | `ILIKE`/collation | Dialect behavior và scope |
| P27 | Empty `IN` list | Trả empty theo policy, không fallback unfiltered |
| P28 | Huge `IN` list | Count cap và bounded SQL/params |
| P29 | Array binding | Đúng dialect `ANY`/placeholder expansion |
| P30 | ORM safe query API | Driver thực nhận bound values |
| P31 | ORM raw SQL branch | Không dùng raw interpolation |
| P32 | Stored procedure | Dynamic SQL bên trong cũng bind |
| P33 | Multiple repository methods | Không bỏ sót sink |
| P34 | Queue/saved-search input | Second-order values vẫn được bind |
| P35 | Invalid input type | Reject trước query |
| P36 | User không xác thực | Không gọi DB privileged method |
| P37 | Tenant A query ID của B | Không trả row B |
| P38 | Tenant A update ID của B | Không đổi row/emit side effect |
| P39 | Field-level data | DTO không chứa field chưa được phép |
| P40 | RLS role context | Chính sách có hiệu lực trong DB test |
| P41 | Database privilege | Runtime role không đọc bảng ngoài grant |
| P42 | SQL error/exception | Không leak SQL text/params/stack |
| P43 | Query timeout | Cancel/budget theo policy |
| P44 | Database unavailable | Safe retry/fail closed, không raw fallback |
| P45 | Dependency upgrade | Cùng query contract sau upgrade |
| P46 | Schema migration | Columns/types/null/constraints đúng |
| P47 | Query performance | Không tạo expensive unbounded query |
| P48 | Logging/APM | Không lưu raw user data/test secrets |
| P49 | Test cleanup | Không còn dữ liệu/side effect sau test |
| P50 | Mutation: remove parameterization | Security tests phải FAIL |
| P51 | Mutation: remove tenant scope | Authorization tests phải FAIL |
| P52 | Property-based input generator | Fixed SQL syntax vs changing values |
| P53 | Cross-request DB pooling | Params/tenant context không lẫn |
| P54 | Pagination | Không bỏ LIMIT hoặc trả quá scope |
| P55 | Soft delete filter | Không bất ngờ trả records đã xóa |
| P56 | Readonly API | Không phát DML hay side effect |

**Không cần chạy mọi biến thể payload không giới hạn**. Mỗi case phải có mục tiêu rõ, ít nhất một **expected query/parameter shape** hoặc **expected database state**, và test suite có giới hạn thời gian/tài nguyên.

## 43. Case study: sửa endpoint tìm kiếm khách hàng trong SaaS

Một SaaS phục vụ nhiều tenant có endpoint:

```http
GET /api/customers?search=O%27Reilly&sortBy=createdAt
Authorization: Bearer [token]
```

Phiên bản cũ nhận `search` từ query parameter và ghép vào SQL.

### 43.1. Code cũ

```javascript
// KHÔNG AN TOÀN: cả search và sort đều raw interpolation.
const sql =
  "SELECT * FROM customers " +
  "WHERE name LIKE '%" + req.query.search + "%' " +
  "ORDER BY " + req.query.sortBy;
const rows = await db.query(sql);
```

Các lỗi:

1. `search` làm thay đổi SQL source khi chứa dấu nháy hoặc meta-characters.
2. `sortBy` là dynamic SQL identifier không được allowlist.
3. Không có tenant filter.
4. `SELECT *` có thể trả PII/internal fields.
5. Không limit query, risk scan.
6. Error handling có thể trả SQL/driver exception raw.
7. Một query có LIKE wildcard vẫn có thể broad, kể cả sau binding.
8. Không có unit/regression tests cho repository.
9. Report/export code path có thể sử dụng lại helper sai.
10. DB connection role có thể có quyền rộng hơn cần thiết.

### 43.2. Thiết kế mới

```text
Authenticated request
  -> derive tenant from principal
  -> validate text length + sort enum + page size
  -> escape LIKE wildcard semantics if literal search
  -> build approved SQL source with sort mapping
  -> bound params for tenant, pattern and limit
  -> scoped DB role / RLS if designed
  -> minimal customer DTO
  -> JSON response with safe error contract
```

Ví dụ Node.js:

```javascript
function buildCustomerSearchQuery(
  trustedTenantId,
  searchText,
  sortBy,
  pageSize
) {
  if (typeof searchText !== "string" ||
      searchText.length > 100) {
    throw new TypeError("Invalid search");
  }
  if (!Number.isInteger(pageSize) ||
      pageSize < 1 || pageSize > 100) {
    throw new TypeError("Invalid page size");
  }

  const sortColumns = Object.freeze({
    createdAt: "created_at",
    name: "name",
  });
  if (typeof sortBy !== "string" ||
      !Object.hasOwn(sortColumns, sortBy)) {
    throw new TypeError("Invalid sort");
  }

  const pattern =
    "%" + searchText.replace(/[!%_]/g, (char) => "!" + char) +
    "%";

  return {
    text:
      `SELECT id, name, created_at
       FROM app.customers
       WHERE tenant_id = $1
         AND name LIKE $2 ESCAPE '!'
       ORDER BY ` + sortColumns[sortBy] + ` ASC, id ASC
       LIMIT $3`,
    values: [trustedTenantId, pattern, pageSize],
  };
}
```

`trustedTenantId` trong ví dụ là một argument phải được service lấy từ identity đã authorize. Đối với search, cần xác định **collation/case-sensitivity** theo database và business contract. Query không dùng `SELECT *`; fields output được chọn rõ ràng.

### 43.3. Test kế hoạch mới

**Unit tests:**

- `searchText` khác nhau, SQL text giữ nguyên khi `sortBy` không đổi.
- `values=[trustedTenantId, pattern, pageSize]` đúng thứ tự.
- Input có `'`, `\`, `%`, `_` vẫn nằm ở `values`.
- `sortBy` lạ bị reject trước khi gọi DB.
- `pageSize > 100` bị reject.
- User query parameter `tenantId` không được ghi đè trusted tenant context.
- `escapeLike` giữ literal text semantics.
- Mọi approved `sortBy` chỉ tạo một trong hai SQL identifiers cố định.

**Integration tests:**

- Tenant A có customer `O'Reilly` và tenant B có customer cùng tên.
- Query tenant A chỉ trả customer A; query B chỉ trả customer B.
- `unknown' OR 1=1 --` được bind, không làm thay result set.
- Search ký tự `%` và `_` khớp đúng literal theo policy.
- Không có cột email/private note trong DTO.
- Query performance bounded và chạy dưới runtime DB role.
- Permission denial và driver errors không tiết lộ SQL/PII.
- DB state không bị thay bởi read-only requests.

**E2E tests:**

- Browser/API hiển thị user-visible text đúng context.
- API clients không dùng URL encoding để bypass authorization.
- Cache/search/export sử dụng cùng tenant/field scope.
- Thay query sort/filter versions không phá regression suite.

### 43.4. Vì sao chỉ thêm `$1` chưa đủ?

Một developer có thể sửa:

```javascript
// VẪN KHÔNG ĐỦ.
const sql =
  "SELECT * FROM customers WHERE name LIKE $1 " +
  "ORDER BY " + req.query.sortBy;
await db.query(sql, ["%" + req.query.search + "%"]);
```

`search` đã được bind, nhưng `sortBy` vẫn đi trực tiếp vào **SQL syntax**; không có tenant scope, limit hoặc field minimization. Đây là lý do **test tổng hợp phải kiểm mọi thành phần của query contract**, không chỉ có bao nhiêu dấu `$1`.

### 43.5. Điều kiện chấp nhận khi review

- Repository không có raw SQL interpolation từ untrusted source.
- Test chứng minh SQL text/parameters đúng cho cả value và structural options.
- Integration test PostgreSQL hiện tại PASS với fixture nhỏ.
- Tenant A/B negative tests PASS.
- ORM/driver layer không có alternate unsafe route.
- Logs/errors không chứa raw user inputs hoặc exception internals.
- Search wildcard semantics được ghi rõ và được test.
- Migrations/indexes không làm query chi phí vượt budget.
- Test được giữ trong CI để chống regressions.
- Phần SQLi và authz được ghi là **hai properties riêng** trong mô tả PR.

## 44. Một “test oracle” tốt và một oracle đánh lừa

**Oracle yếu:**

```text
Request trả HTTP 200.
Không hiện "SQL syntax error".
Không có alert WAF.
```

Những điều đó **không chứng minh** input đã được bind. Một code path có thể bị injection mà vẫn trả 200, hoặc WAF không log gì vì payload chưa đến WAF.

**Oracle mạnh hơn:**

```text
1. Repository receives untrusted string.
2. DB adapter receives approved SQL text.
3. DB adapter receives same string as one bound value.
4. Integration database returns exactly expected row IDs.
5. Unauthorized tenant rows are not returned.
6. No unexpected DB side effect exists.
7. Response, errors and logs obey field/privacy policy.
```

Một test bộ ba **SQL text + params + DB result** thường có độ tin cậy cao hơn chỉ dựa vào text, bởi nó bắt được cả lỗi parameter ordering lẫn driver semantics. Bổ sung negative authz test để tránh nhầm an toàn cú pháp với quyền.

**Không biến payload string thành oracle duy nhất**. Nếu fixture vô tình trùng với data có sẵn, test có thể cho kết luận sai; kiểm tra cả row IDs và selected fields.

## 45. Runbook khi test phát hiện SQL được ghép từ input

Nếu một test chỉ ra raw user value xuất hiện trong SQL text:

1. **Khoanh vùng sink**: repository method, ORM raw API, stored procedure hay migration builder?
2. **Xác nhận trust boundary**: input từ HTTP/DB/queue/file/third-party hay trusted constant?
3. **Xác định vị trí**: value position hay identifier/operator/fragment position?
4. **Nếu value:** thay bằng parameter binding; không chỉ thêm escape function.
5. **Nếu identifier:** dùng enum-to-identifier allowlist, quote identifier API theo dialect nếu cần.
6. **Nếu cấu trúc phức tạp:** chuyển raw strings thành typed DSL/AST/query builder có kiểm soát.
7. **Đánh giá business scope:** tenant/owner/action/field authorization có còn thiếu không?
8. **Test DB behavior** với fixture synthetic, kiểm chính xác returned rows/side effects.
9. **Kiểm tra lỗi/logs:** raw SQL/parameters có bị công bố không?
10. **Kiểm tra alternate paths:** export, admin, debug, queue, fallback, stored procedure.
11. **Tạo regression test** ở unit, integration và E2E khi phù hợp.
12. **Review quyền DB** và giảm blast radius nếu role quá rộng.
13. **Kiểm tra data exposure có thể đã xảy ra** bằng audit hợp lệ; không tự kết luận chỉ từ một failed test.
14. **Deploy có theo dõi** và rollback plan phù hợp.
15. **Ghi nhận nguyên nhân** và cập nhật coding standards để giảm lặp lỗi.

Nếu phát hiện dữ liệu thật có thể đã bị lộ, làm theo incident-response process của tổ chức. Không đưa raw SQL chứa credentials/PII vào ticket hoặc chat công khai để minh họa.

## 46. Những ngộ nhận phổ biến

| Ngộ nhận | Điều đúng |
| --- | --- |
| “Query có `$1` nên đã an toàn” | Có thể vẫn nối raw ORDER BY/filter fragment |
| “Thử một chuỗi SQL-looking không lỗi là PASS” | Cần assert SQL text, params và DB result |
| “Dấu `?` nghĩa server dùng named PREPARE” | Driver binding và server preparation không đồng nhất |
| “Escape dấu nháy bằng `replace` tương đương binding” | Sai theo dialect/context và dễ bỏ sót |
| “SQLite test đủ cho mọi PostgreSQL behavior” | Cần integration trên DBMS production-compatible |
| “ORM tự bảo vệ mọi raw query” | API unsafe/raw vẫn có thể đưa input thành source |
| “JDBC PreparedStatement đảm bảo mọi `ORDER BY` an toàn” | Identifier/keyword thường không bind như values |
| “Có thể bind tên bảng bằng `$1`” | Value parameter không thay SQL identifier |
| “`LIKE` có param thì ký tự `%` không còn wildcard” | LIKE vẫn có pattern semantics |
| “Input bị validation reject nên không cần test binding” | Còn các fields nhận free text/branches khác |
| “`IN ($1)` tự hiểu danh sách mọi dialect” | Array/list binding và placeholder syntax khác |
| “Stored procedure được gọi bằng params thì internal SQL an toàn” | Procedure có thể ghép dynamic SQL |
| “Một query trả 0 rows tức không có injection” | Có thể là fixture/collation/logic khác |
| “Có mock test nên driver chắc hoạt động” | Mock không thực thi SQL dialect |
| “Có integration test nên không cần unit query contract” | Kết quả có thể đúng tình cờ dù SQL build sai |
| “Parameterization bảo đảm chỉ thấy tenant của mình” | Authorization/RLS/ACL là yêu cầu độc lập |
| “Parameterization bảo vệ khỏi DoS query” | Query hợp lệ vẫn có thể rất đắt |
| “SQL log hiện values nghĩa app ghép string” | Logger/driver có thể render params để hiển thị |
| “Không có SQL syntax errors nghĩa code an toàn” | Injection có thể tạo câu lệnh hợp lệ |
| “Payload càng nguy hiểm thì test càng tốt” | Quan trọng là controlled fixture, invariant, không gây hại |
| “CI test có thể chạy trên production miễn read-only” | Không nên dùng data/credentials thật; còn rủi ro tải/rò dữ liệu |
| “Chặn SQLi là xong data exposure” | Query DTO, permissions, logging, cache vẫn cần bảo vệ |
| “Một test suite PASS nghĩa mọi endpoint đã được cover” | Cần inventory sinks và branch coverage |
| “Thay driver mà không đổi source thì tests không cần chạy” | Placeholder/type/protocol behavior có thể đổi |

## 47. Checklist code review dành cho Parameterized query test

1. Mỗi repository/query path có **SQL template do server kiểm soát** không?
2. Values từ HTTP/DB/queue/file có được **binding** thay vì interpolation không?
3. Unit tests có assert **full SQL text/approved shape** và bound parameter list không?
4. Có kiểm parameter count, order và data types không?
5. Có test một **field free-text thực sự được phép chứa ký tự đặc biệt**, thay vì chỉ enum bị reject không?
6. Có test quote/backslash/newline/Unicode/semicolon/comment-looking text trong dữ liệu synthetic không?
7. Có test NULL/empty/missing/boolean/numeric/date values đúng business semantics không?
8. Có test `LIKE` wildcard vs literal semantics riêng không?
9. `ORDER BY`/direction/table/column names có enum/allowlist và negative tests không?
10. Có test arrays/`IN` empty, one, many và size cap không?
11. Có đảm bảo invalid input **không gọi database** và không kích hoạt fallback raw query không?
12. Có property-based query-shape invariant tests cho nhiều accepted values không?
13. Có integration tests trên DBMS/driver/dialect tương thích production không?
14. Có dùng fixtures synthetic, database riêng, runtime-like credentials, teardown/rollback không?
15. Có test query returns **đúng row IDs**, không chỉ HTTP 200/zero exception không?
16. Có test insert/update/delete side effects, rowCount và transaction rollback không?
17. Có negative tenant/object/field authorization tests độc lập SQLi không?
18. Có kiểm tra RLS/views/DB privileges bằng actual application role không?
19. Có bao phủ ORM raw/unsafe paths, nested resolvers và reports/exports không?
20. Có xem dynamic SQL trong stored procedures/functions không?
21. Có các test cho saved filters/queue payloads là **second-order input** không?
22. Có test error contracts để không lộ SQL strings, params, stack, secrets không?
23. Có giới hạn query time/cost/rows, paging và retries không?
24. Có tránh log test payload nhạy cảm hoặc production connection strings không?
25. Có static scan/code review để phát hiện sinks chưa có test không?
26. Có đánh giá mutation coverage cho lỗi bỏ binding hoặc bỏ tenant filter không?
27. Có CI gate sau schema/driver/ORM/library upgrades không?
28. Có test alternate code branches như debug/fallback/retry/admin và background worker không?
29. Có test rằng SQL text không bị thay bởi values sau canonicalization/decoding ở các tầng khác không?
30. Có test SQL identifiers được quote đúng dialect khi thực sự dynamic không?
31. Có phân biệt input validation fail với SQL parameterization fail trong reports không?
32. Có kiểm thử kết quả khi DB/driver ném lỗi hoặc timeout không?
33. Có bảo vệ secret/PII trong database query traces và test artifacts không?
34. Có lộ trình xử lý khi một test mới phát hiện unsafe query construction không?
35. Có ownership rõ cho query builder, security tests và database authorization policy không?

## 48. Bài thực hành tự đánh giá

Một ứng dụng có yêu cầu:

```text
GET /orders?tenantId=tenant-a&status=paid
              &sortBy=createdAt&direction=desc&limit=20
```

Backend dùng:

```javascript
const sql =
  "SELECT * FROM orders WHERE tenant_id = $1 " +
  "AND status = '" + req.query.status + "' " +
  "ORDER BY " + req.query.sortBy + " " +
  req.query.direction +
  " LIMIT " + req.query.limit;

await db.query(sql, [req.query.tenantId]);
```

### Yêu cầu

1. Chỉ ra ít nhất **năm vấn đề** độc lập.
2. Viết một **query contract** cho phép sort enum, bind các values và lấy tenant từ trusted context.
3. Nêu **bốn unit assertions** ở lớp DB adapter.
4. Nêu **ba integration assertions** trên database test.
5. Giải thích tại sao một test với input có dấu nháy chỉ nhận `400 Bad Request` không đủ chứng minh SQLi đã được ngăn.
6. Đề xuất một **negative authorization test** cho tenant B.

### Gợi ý tự kiểm tra kết quả

Các vấn đề gồm:

- `status` được nối raw string.
- `sortBy` và `direction` điều khiển SQL syntax.
- `limit` được ghép raw mà không đảm bảo integer bound.
- `tenantId` có thể là input client chưa được authorize.
- `SELECT *` có thể trả fields không cần.
- Không có max pagination hoặc query cost budget.
- Chỉ có `$1` chưa chứng minh các fragments còn lại an toàn.
- Không có field/object authorization, scope cho tenant B.
- Error logging hoặc cache có thể rò data nếu không kiểm soát.

Một hướng sửa: `WHERE tenant_id=$1 AND status=$2 ... LIMIT $3`; `$1` lấy từ authorized context; sort field/direction từ enum-to-SQL registry. Unit assertions: SQL text không chứa raw status, đúng placeholders, values đúng thứ tự, invalid sort reject trước DB. Integration: giá trị có dấu nháy không đổi result set, tenant A không thấy rows B, pagination/limit đúng. Negative authz: caller A yêu cầu order ID thuộc B, vẫn bị từ chối kể cả ID là string hợp lệ và đã URL-encode.

**Hãy tự xác minh từng assertion trên query/driver thực tế**, không chỉ chép mẫu SQL rồi bỏ phần tests.

## 49. Ghi nhớ

**Parameterized query test** là kiểm thử một ranh giới: **SQL source là cấu trúc do ứng dụng kiểm soát; giá trị bên ngoài phải đi qua binding API của driver/database**. Một dấu `$1` hoặc `?` trong source chỉ là dấu hiệu ban đầu. Cần xác minh đầy đủ:

```text
Untrusted input
  -> validate type/length/enum
  -> authenticate + authorize tenant/object/action
  -> approved SQL structure / trusted identifier allowlist
  -> DB adapter receives text + bound parameters
  -> database evaluates values as data
  -> correct scoped rows/side effects
  -> minimal output + safe error handling
```

**Ba loại kiểm thử cần bổ sung cho nhau:**

- **Unit:** đối chiếu SQL text, placeholders, parameters, invalid-input rejection và allowed structural choices.
- **Integration:** chạy trên database test thật để xác nhận quote/Unicode/NULL/LIKE/IN/types và kết quả chính xác.
- **E2E/authorization:** đảm bảo endpoint thực tế không đọc/sửa sai tenant, không lộ fields, không bỏ qua policy qua cache, report hay background job.

Các kỹ thuật như property-based testing, mutation testing, static analysis và query-shape monitoring giúp phát hiện regressions và những đường chưa được bao phủ, nhưng không thay thế review dataflow và database policy.

**Parameterized query ngăn một dạng injection chứ không phải mọi lỗi bảo mật.** Một SQL query được bind đúng vẫn có thể có `WHERE` sai, `LIKE` quá rộng, DB role quá đặc quyền, xử lý lỗi làm lộ secrets hoặc truy vấn tốn tài nguyên. Mục tiêu cuối cùng là **đúng ngữ pháp, đúng dữ liệu, đúng quyền và đúng chi phí**, được thể hiện bằng các assertions cụ thể có thể chạy lại trong CI.







