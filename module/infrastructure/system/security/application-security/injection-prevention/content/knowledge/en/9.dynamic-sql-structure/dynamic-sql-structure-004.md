# Filter operator allowlist

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **filter operator allowlist**: chỉ cho phép những toán tử lọc được thiết kế trước cho **từng trường**, thay vì đưa toán tử do client gửi trực tiếp vào câu SQL.
- Phân biệt ba thành phần của bộ lọc động: **field (cột được lọc)**, **operator (phép so sánh)** và **value (giá trị)**; nêu biện pháp bảo vệ riêng cho mỗi thành phần.
- Viết một query builder đơn giản bằng JavaScript và PostgreSQL, trong đó phần **cú pháp** đến từ mã máy chủ và **giá trị** đi qua bind parameters.
- Xử lý đúng các trường hợp `=`, `>=`, `<=`, `IN`, `LIKE/ILIKE`, `IS NULL`, `BETWEEN`, `AND/OR`, đồng thời biết khi nào nên **không** cấp quyền dùng một toán tử.
- Kết hợp giới hạn cấu trúc, kiểu dữ liệu, độ phức tạp, điều kiện phân quyền tenant và kiểm thử đối với SQL injection.
- Nhận diện các điểm vẫn nguy hiểm dù ứng dụng dùng ORM, JSON filter hoặc prepared statement.

Bài thuộc chương **SQL cấu trúc động** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Trọng tâm là **SQL injection** tại những vị trí không thể được giải quyết chỉ bằng bind giá trị, đặc biệt khi người dùng được phép chọn trường và phép lọc. Những nguyên tắc này cũng giúp phân biệt SQL injection với lỗi kiểm soát quyền, NoSQL operator injection và các dạng injection khác.

## 1. Vì sao truy vấn lọc động cần allowlist toán tử?

Một trang danh sách giao dịch thường cho người dùng thiết lập bộ lọc:

- Trạng thái **bằng** `paid`.
- Số tiền **lớn hơn hoặc bằng** 100.000 đồng.
- Ngày tạo **trước** một mốc thời gian.
- Email khách hàng **chứa** một cụm từ.

Tính năng không thể chỉ dùng một câu truy vấn tĩnh duy nhất cho mọi tổ hợp. Ứng dụng phải xây một số thành phần SQL khác nhau tùy lựa chọn. Tuy nhiên, **khả năng chọn toán tử của người dùng không đồng nghĩa quyền nhập cú pháp SQL tự do**.

Ví dụ request nghiệp vụ:

~~~json
{
  "filters": [
    { "field": "status", "op": "eq", "value": "paid" },
    { "field": "amountCents", "op": "gte", "value": 100000 }
  ]
}
~~~

Ứng dụng có thể diễn dịch request thành truy vấn:

~~~sql
SELECT id, status, amount_cents
FROM transactions
WHERE tenant_id = $1
  AND status = $2
  AND amount_cents >= $3
ORDER BY created_at DESC
LIMIT 100;
~~~

Các ký hiệu `=` và `>=` trong SQL phải do **server quyết định** sau khi xác nhận rằng `eq` và `gte` là những lựa chọn đã được cấp phép cho từng field. Các giá trị như `paid` và `100000` nằm ở danh sách tham số riêng.

**Filter operator allowlist** là chính sách khai báo **những phép lọc được phép** trên mỗi trường nghiệp vụ, cùng kiểu giá trị và giới hạn tương ứng. Nó không chỉ là danh sách ký tự được cho phép trong chuỗi đầu vào.

## 2. Ranh giới tin cậy: field, operator và value

Một bộ lọc động có ít nhất ba phần, nhưng chúng không cùng vai trò bảo mật:

| Thành phần | Ví dụ client đề nghị | Vai trò khi chuyển sang SQL | Biện pháp chính |
| --- | --- | --- | --- |
| **Field** | `amountCents` | Xác định **cột/biểu thức SQL** | Ánh xạ tên nghiệp vụ sang định danh hoặc biểu thức SQL cố định |
| **Operator** | `gte` | Xác định **cú pháp so sánh**, như `>=` | Allowlist **riêng cho field**; ánh xạ sang cú pháp cố định |
| **Value** | `100000` | Là dữ liệu đem so sánh | Kiểm tra kiểu/miền giá trị và **bind parameter** |
| **Logic kết hợp** | `AND`, `OR` | Thay đổi cách kết hợp mệnh đề | Chính sách logic hoặc AST được giới hạn, ngoặc đúng |
| **Phạm vi quyền** | Không cho client quyết định | Giới hạn tenant, chủ sở hữu, đối tượng | Điều kiện do server tạo và authorization độc lập |

Một đầu vào JSON *có cấu trúc* chưa chắc an toàn. Nếu ứng dụng cho client tự điền giá trị `op: "OR 1=1 --"` hoặc `field: "secret_column"` rồi nối thẳng vào SQL, client vẫn kiểm soát cú pháp.

~~~mermaid
flowchart LR
  C["Client: field / op / value"] --> V["Schema và allowlist phía server"]
  V --> F["Field → SQL fragment cố định"]
  V --> O["Operator → SQL fragment cố định"]
  V --> P["Value → bind parameter"]
  F --> Q["Query builder"]
  O --> Q
  P --> Q
  A["Danh tính và quyền đã xác minh"] --> Q
  Q --> DB["SQL có cấu trúc kiểm soát được"]
~~~

Hãy đặt câu hỏi khi review: *Một chuỗi do client cung cấp có xuất hiện nguyên văn trong SQL text được parser diễn giải như toán tử, tên cột hay mệnh đề logic không?* Nếu có, đó là điểm cần đánh giá lại.

## 3. Anti-pattern: nối toán tử và tên trường từ request

Giả sử client gửi `field`, `op`, `value`. Đoạn code dưới đây có lỗi:

~~~js
// KHÔNG AN TOÀN: field, op và value đều có thể là SQL syntax.
const { field, op, value } = req.body.filter;

const sql =
  "SELECT id FROM transactions WHERE " +
  field + " " + op + " '" + value + "'";

const result = await db.query(sql);
~~~

Ở đây có ba ranh giới bị phá vỡ:

1. `field` trở thành định danh hoặc biểu thức SQL.
2. `op` trở thành toán tử và có thể bị biến thành nhiều thành phần cú pháp khác.
3. `value` bị đặt trong dấu nháy thủ công, nên dữ liệu có thể phá vỡ ranh giới literal.

Ngay cả khi chỉ sửa `value` bằng placeholder nhưng vẫn giữ hai đoạn nối còn lại, code chưa đủ an toàn:

~~~js
// VẪN CÓ RỦI RO: field và op đến nguyên vẹn từ client.
const sql =
  "SELECT id FROM transactions WHERE " +
  req.body.field + " " + req.body.op + " $1";

await db.query(sql, [req.body.value]);
~~~

**Prepared statement chỉ bảo vệ giá trị được bind.** Nó không chứng nhận toàn bộ SQL text là do server kiểm soát. Tên cột, toán tử, hướng sắp xếp và cấu trúc ngoặc phải được xử lý bằng biện pháp riêng.

## 4. Xây ma trận allowlist theo từng field

Không nên tạo một danh sách toán tử chung rồi cho mọi cột sử dụng như nhau. Một số toán tử có thể đúng cú pháp nhưng sai mục đích nghiệp vụ, làm lộ dữ liệu hoặc tạo truy vấn rất tốn tài nguyên.

Ví dụ chính sách cho trang tìm giao dịch:

| Field công khai | Cột SQL nội bộ | Kiểu giá trị | Toán tử được phép | Giới hạn |
| --- | --- | --- | --- | --- |
| `status` | `status` | Enum | `eq`, `in` | `paid`, `pending`, `refunded`; mảng 1–3 giá trị |
| `amountCents` | `amount_cents` | Số nguyên | `gte`, `lte` | 0 đến 10¹² |
| `createdAt` | `created_at` | Timestamp UTC | `gte`, `lt` | Chuỗi thời gian định dạng chuẩn |
| `customerEmail` | `customer_email` | Chuỗi | `eq`, `contains` | 1–254 ký tự |
| `internalNotes` | Không mở ra ngoài | Không áp dụng | **Không toán tử nào** | Không được truy vấn qua API này |

Tính hợp lệ là quan hệ **(field, operator, value)**, không phải ba allowlist độc lập:

- `status + eq + "paid"`: hợp lệ.
- `status + gte + "paid"`: từ chối, vì so sánh thứ tự không có ý nghĩa cho status ở API này.
- `amountCents + gte + 100000`: hợp lệ.
- `amountCents + contains + 100000`: từ chối.
- `internalNotes + eq + "..."`: từ chối ngay cả khi `eq` là toán tử hợp lệ cho field khác.

Tư duy **deny by default**: khi thêm field mới hoặc toán tử mới, phải cập nhật hợp đồng, logic dịch SQL, test quyền và chi phí. Không tự động cho tất cả toán tử hoạt động trên tất cả field.

### Vì sao không cho `ne`, `notIn` hoặc `regex` theo mặc định?

- `ne`/`notIn` có thể mở rộng tập kết quả và tăng chi phí quét dữ liệu; một số trường không nên cho phép tìm theo phủ định.
- `regex` hoặc biểu thức tìm kiếm tùy ý có thể tạo chi phí không dự đoán được, khác biệt theo database và có thể tác động tới khả năng sử dụng index.
- Những toán tử hợp lệ về mặt SQL vẫn có thể không hợp lệ về **nghiệp vụ hoặc quyền**.

Nếu thật sự cần một toán tử mới, hãy cấp quyền có chủ đích, định nghĩa kiểu value, giới hạn chiều dài/độ phức tạp và kiểm thử trên dữ liệu thực tế.

## 5. Định nghĩa một hợp đồng request hẹp

Một thiết kế đơn giản cho `POST /api/transactions/search`:

~~~json
{
  "filters": [
    { "field": "status", "op": "in", "value": ["paid", "pending"] },
    { "field": "createdAt", "op": "gte", "value": "2026-01-01T00:00:00.000Z" }
  ]
}
~~~

Đặt các giới hạn rõ ràng:

1. Body là object có đúng một field `filters`.
2. `filters` là mảng 0–8 phần tử; mảng rỗng có nghĩa **không thêm bộ lọc nghiệp vụ**, không có nghĩa bỏ giới hạn tenant hoặc các điều kiện an ninh.
3. Mỗi phần tử là object có đúng các key `field`, `op`, `value`.
4. Cặp `field/op` phải nằm trong **ma trận allowlist**.
5. `value` phải có kiểu, miền giá trị và giới hạn tương ứng với cặp đó.
6. Các điều kiện trong ví dụ kết hợp bằng **AND**; client không gửi SQL hoặc AST có `OR/NOT` tùy ý.
7. Kết quả được sắp xếp và giới hạn bởi server; mọi truy vấn luôn có điều kiện tenant do server tạo.

JSON Schema có thể mô tả phần cấu trúc chung:

~~~json
{
  "type": "object",
  "required": ["filters"],
  "additionalProperties": false,
  "properties": {
    "filters": {
      "type": "array",
      "maxItems": 8,
      "items": {
        "type": "object",
        "required": ["field", "op", "value"],
        "additionalProperties": false,
        "properties": {
          "field": { "type": "string" },
          "op": { "type": "string" },
          "value": {}
        }
      }
    }
  }
}
~~~

Schema trên **chưa phải toàn bộ validation**. Một schema thực có thể dùng `oneOf`/`if-then` để ràng buộc từng tổ hợp field/op/value, hoặc ứng dụng có thể kiểm tra phần này bằng code. Đặc biệt, `value: {}` trong JSON Schema nghĩa là chưa ràng buộc kiểu: **không được dừng ở schema minh họa này**.

## 6. Ví dụ triển khai với Node.js và PostgreSQL

Ta xây query từ một số trường/toán tử đã khai báo, không có chỗ cho client truyền nguyên văn một biểu thức SQL.

### 6.1. Chính sách field/operator do server sở hữu

~~~js
const OPERATOR_ALLOWLIST = Object.freeze({
  status: new Set(["eq", "in"]),
  amountCents: new Set(["gte", "lte"]),
  createdAt: new Set(["gte", "lt"]),
  customerEmail: new Set(["eq", "contains"])
});

const STATUSES = new Set(["paid", "pending", "refunded"]);

class InvalidFilter extends Error {
  constructor(message) {
    super(message);
    this.name = "InvalidFilter";
  }
}

function reject(message) {
  throw new InvalidFilter(message);
}

function isUtcTimestamp(value) {
  return (
    typeof value === "string" &&
    /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(value) &&
    !Number.isNaN(Date.parse(value)) &&
    new Date(value).toISOString() === value
  );
}

function escapeLikeLiteral(value) {
  // '!' làm ký tự escape cho % và _, đồng thời escape chính '!'
  return value.replace(/[!%_]/g, ch => "!" + ch);
}
~~~

**Lưu ý về bộ thời gian:** Hàm `isUtcTimestamp` là ví dụ kiểm tra một format UTC canonical cố định ở API minh họa; sản phẩm khác có thể chấp nhận offset hoặc độ chính xác khác nhưng phải có quy tắc parse/normalize rõ ràng.

### 6.2. Dựng SQL và danh sách tham số

~~~js
function buildTransactionSearch(filters, tenantId) {
  if (!Array.isArray(filters) || filters.length > 8) {
    reject("invalid filter count");
  }

  // Chính sách tenant luôn được thêm bởi server.
  const clauses = ["tenant_id = $1"];
  const values = [tenantId];

  function bind(value) {
    values.push(value);
    return "$" + values.length;
  }

  for (const f of filters) {
    if (!f || typeof f !== "object" || Array.isArray(f)) {
      reject("filter must be an object");
    }

    const keys = Object.keys(f);
    if (keys.length !== 3 ||
        !["field", "op", "value"].every(k => Object.hasOwn(f, k))) {
      reject("unexpected filter shape");
    }

    if (typeof f.field !== "string" ||
        typeof f.op !== "string" ||
        !Object.hasOwn(OPERATOR_ALLOWLIST, f.field) ||
        !OPERATOR_ALLOWLIST[f.field].has(f.op)) {
      reject("field/operator not allowed");
    }

    // Chỉ các trường và toán tử được phép mới đến được các nhánh sau.
    if (f.field === "status") {
      if (f.op === "eq") {
        if (typeof f.value !== "string" ||
            !STATUSES.has(f.value)) {
          reject("invalid status");
        }
        clauses.push("status = " + bind(f.value));
      } else {
        if (!Array.isArray(f.value) ||
            f.value.length < 1 || f.value.length > 3 ||
            f.value.some(v => typeof v !== "string" ||
                              !STATUSES.has(v))) {
          reject("invalid status list");
        }
        clauses.push("status = ANY(" + bind(f.value) + "::text[])");
      }
      continue;
    }

    if (f.field === "amountCents") {
      if (!Number.isSafeInteger(f.value) ||
          f.value < 0 || f.value > 1000000000000) {
        reject("invalid amount");
      }
      const opSql = f.op === "gte" ? ">=" : "<=";
      clauses.push("amount_cents " + opSql + " " + bind(f.value));
      continue;
    }

    if (f.field === "createdAt") {
      if (!isUtcTimestamp(f.value)) {
        reject("invalid timestamp");
      }
      const opSql = f.op === "gte" ? ">=" : "<";
      clauses.push(
        "created_at " + opSql + " " + bind(f.value) + "::timestamptz"
      );
      continue;
    }

    if (f.field === "customerEmail") {
      if (typeof f.value !== "string" ||
          f.value.length < 1 || f.value.length > 254) {
        reject("invalid email filter");
      }

      if (f.op === "eq") {
        clauses.push("customer_email = " + bind(f.value));
      } else {
        const pattern = "%" + escapeLikeLiteral(f.value) + "%";
        clauses.push(
          "customer_email ILIKE " + bind(pattern) + " ESCAPE '!'"
        );
      }
      continue;
    }
  }

  return {
    text:
      "SELECT id, status, amount_cents, created_at " +
      "FROM transactions WHERE " + clauses.join(" AND ") +
      " ORDER BY created_at DESC LIMIT 100",
    values
  };
}
~~~

Ở đây SQL text chỉ được ghép từ:

- Các **mảnh hằng số** trong mã ứng dụng.
- Toán tử `>=`, `<=` hoặc `<` do nhánh code chọn **sau khi kiểm tra allowlist**.
- Ký hiệu tham số `$n` do hàm `bind` tạo dựa trên chỉ số nội bộ.

Dữ liệu từ client chỉ xuất hiện trong `values`, không có hàm `sql += f.op` hoặc `sql += f.field`.

Các kiểm soát ranh giới cũng có thể được thực thi bằng query builder/ORM tương ứng; điều quan trọng là **ngữ nghĩa bảo mật**, không phải thư viện cụ thể.

### 6.3. Tích hợp với endpoint

~~~js
app.post("/api/transactions/search", requireAuth, async (req, res) => {
  if (!req.auth.permissions.includes("transactions:read")) {
    return res.sendStatus(403);
  }

  const body = req.body;
  if (!body || typeof body !== "object" || Array.isArray(body) ||
      Object.keys(body).length !== 1 ||
      !Object.hasOwn(body, "filters")) {
    return res.sendStatus(400);
  }

  let statement;
  try {
    // req.auth.tenantId đến từ session/token đã được server xác minh.
    statement = buildTransactionSearch(body.filters, req.auth.tenantId);
  } catch (err) {
    if (err instanceof InvalidFilter) {
      return res.status(400).json({ error: "invalid_filter" });
    }
    throw err;
  }

  const result = await db.query(statement.text, statement.values);
  return res.json({ items: result.rows });
});
~~~

Các thành phần `requireAuth`, `app` và `db` là giả định của ứng dụng ví dụ. Trong hệ thống thật, cần thêm giới hạn body ở gateway/parser, xử lý lỗi bất đồng bộ phù hợp framework, timeout database, chính sách phân trang và quyền theo từng đối tượng nếu cần.

### 6.4. Ví dụ kết quả dựng query

Với hai filter sau:

~~~json
[
  { "field": "status", "op": "eq", "value": "paid" },
  { "field": "amountCents", "op": "gte", "value": 100000 }
]
~~~

Kết quả logic là:

~~~sql
SELECT id, status, amount_cents, created_at
FROM transactions
WHERE tenant_id = $1
  AND status = $2
  AND amount_cents >= $3
ORDER BY created_at DESC
LIMIT 100;
~~~

Danh sách tham số tách biệt:

~~~js
[tenantIdFromServer, "paid", 100000]
~~~

Nếu client gửi `op` không có trong allowlist như `"raw"`, `"ne"` hoặc chuỗi mang cú pháp SQL, API trả lỗi trước khi tạo SQL và không tạo truy vấn với đoạn toán tử đó.

## 7. Chọn toán tử theo ý nghĩa, không chỉ theo cú pháp SQL

Dấu bằng `=` có thể dùng với nhiều kiểu, nhưng không phải mọi phép so sánh đều có ý nghĩa cho mọi trường.

### 7.1. Equality: `eq`

- Thích hợp với status, ID, enum và các trường có so khớp chính xác.
- Value phải được validate theo kiểu cụ thể.
- Câu SQL dùng `field = $n`; tên field phải được server chọn.
- Với dữ liệu có thể là `NULL`, `= NULL` không hoạt động như một phép kiểm tra null thông thường.

### 7.2. Range: `gt/gte/lt/lte`

- Thích hợp với số lượng, số tiền, ngày tháng.
- Với tiền, ưu tiên mô hình số nguyên theo đơn vị nhỏ nhất hoặc kiểu decimal phù hợp, không so sánh số thực tiền tệ tùy tiện.
- Timestamp cần quy tắc timezone và format rõ ràng.
- Giới hạn range đủ hẹp hoặc giới hạn số kết quả để tránh truy vấn quét dữ liệu quá lớn.

### 7.3. Membership: `in`

- Value là **mảng giá trị**, không phải một mảnh SQL.
- Kiểm tra số phần tử, kiểu từng phần tử, enum và phần tử trùng nếu chính sách yêu cầu.
- Dùng binding cho danh sách hoặc tham số mảng mà driver hỗ trợ.
- Không ghép `value.join(",")` thành cú pháp `IN (...)`.

### 7.4. Pattern matching: `contains`, `startsWith`, `endsWith`

- Đây là **toán tử nghiệp vụ**, không nên nhận raw SQL `LIKE pattern` từ client nếu sản phẩm chỉ cần tìm chuỗi nguyên văn.
- Server xác định có thêm `%` ở đầu/cuối hay không.
- Bind pattern thành một giá trị.
- Escape ký tự wildcard nếu mục đích là so khớp **chữ nguyên văn**.

Sự tách biệt này cho phép API giữ ý nghĩa ổn định ngay cả khi SQL dialect hoặc thư viện thay đổi.

## 8. `LIKE` và `ILIKE`: hai lớp ngữ nghĩa khác nhau

Có thể viết SQL không bị injection mà vẫn có hành vi tìm kiếm ngoài dự kiến nếu client nhập ký tự wildcard.

Ví dụ:

~~~js
const result = await db.query(
  "SELECT id FROM contacts WHERE name ILIKE $1",
  ["%" + keyword + "%"]
);
~~~

SQL text không thay đổi. Tuy nhiên, nếu `keyword` chứa `%` hoặc `_`, database vẫn hiểu chúng là wildcard của pattern.

Nếu toán tử nghiệp vụ là `containsLiteral` (chứa chuỗi nguyên văn), cần escape theo **cú pháp LIKE**:

~~~js
function escapeLikeLiteral(value) {
  return value.replace(/[!%_]/g, ch => "!" + ch);
}

const pattern = "%" + escapeLikeLiteral(keyword) + "%";

const result = await db.query(
  "SELECT id FROM contacts WHERE name ILIKE $1 ESCAPE '!'",
  [pattern]
);
~~~

Trong PostgreSQL, `ESCAPE '!'` quy định `!` là ký tự escape; ký tự `%`, `_` bên trong input được xử lý như nội dung nguyên văn khi được prefix bằng `!`. Đây là chính sách pattern, **khác với SQL parameterization**.

Nếu sản phẩm cố tình cho phép wildcard hoặc ngôn ngữ tìm kiếm nâng cao, phải định nghĩa cú pháp và giới hạn rõ ràng, không âm thầm coi mọi chuỗi người dùng là mảnh SQL.

## 9. `IN`, `NOT IN` và mảng rỗng

Một bộ lọc `status in [paid, pending]` là một tính năng phổ biến. Với PostgreSQL, có thể dùng:

~~~sql
WHERE status = ANY($1::text[])
~~~

và truyền **mảng giá trị** qua driver:

~~~js
const statuses = ["paid", "pending"];

await db.query(
  "SELECT id FROM transactions WHERE status = ANY($1::text[])",
  [statuses]
);
~~~

Không dùng:

~~~js
// Không an toàn nếu các phần tử đến từ client:
const sql =
  "SELECT id FROM transactions WHERE status IN (" +
  statuses.map(s => "'" + s + "'").join(",") +
  ")";
~~~

Các điểm cần ghi rõ trong hợp đồng:

- Mảng rỗng có được chấp nhận không? Ví dụ API có thể **từ chối** mảng rỗng thay vì tự bỏ điều kiện lọc.
- Có chấp nhận giá trị trùng không? Có thể từ chối để tránh công việc không cần thiết.
- Có giới hạn mảng để quản lý chi phí truy vấn không?
- Có cho phép giá trị `null` không? Cơ chế membership và null trong SQL có quy tắc ba giá trị, không nên giả định giống ngôn ngữ ứng dụng.
- Có cần `NOT IN` không? Phủ định thường mở rộng kết quả, đồng thời `NULL` có thể khiến kết quả khó đoán nếu không xử lý theo đúng SQL semantics.

**Đừng cấp `notIn` chỉ vì triển khai dễ.** Mỗi toán tử mới cần được đánh giá tác động nghiệp vụ, quyền và chi phí.

## 10. `BETWEEN`, thời gian và kiểm tra cặp giá trị

Một giao diện có thể cho chọn khoảng thời gian thay vì hai điều kiện độc lập. API nên biểu diễn khoảng thành dữ liệu có cấu trúc:

~~~json
{
  "field": "createdAt",
  "op": "between",
  "value": {
    "from": "2026-01-01T00:00:00.000Z",
    "to": "2026-02-01T00:00:00.000Z"
  }
}
~~~

Trước khi cấp phép `between`:

1. Kiểm tra value là object có đúng hai trường `from` và `to`.
2. Kiểm tra cả hai là timestamp hợp lệ theo format đã định.
3. Bảo đảm `from < to` và khoảng thời gian nằm trong giới hạn nghiệp vụ.
4. Xác định rõ **có bao gồm ngày kết thúc hay không**.

Câu `BETWEEN $1 AND $2` thường có hai đầu **bao gồm** (inclusive). Với truy vấn theo khoảng thời gian, cách biểu diễn khoảng nửa mở `[from, to)` thường rõ ràng hơn:

~~~sql
WHERE created_at >= $1::timestamptz
  AND created_at <  $2::timestamptz
~~~

Một builder mẫu:

~~~js
const fromBind = bind(value.from);
const toBind = bind(value.to);
clauses.push(
  "created_at >= " + fromBind + "::timestamptz" +
  " AND created_at < " + toBind + "::timestamptz"
);
~~~

Trong builder thực, dùng dấu ngoặc nếu mệnh đề khoảng thời gian được đặt trong tổ hợp điều kiện phức tạp. Ví dụ này là **mở rộng hợp đồng**, không thuộc tập toán tử ban đầu trong phần 6; muốn dùng phải cập nhật allowlist, validation và test tương ứng trước.

## 11. `IS NULL` và khác biệt giữa “thiếu value”, null và chuỗi rỗng

Trong SQL, `NULL` biểu diễn giá trị chưa biết hoặc không có theo ngữ nghĩa SQL. Biểu thức `column = NULL` không tương đương với `column IS NULL`.

Nếu nghiệp vụ cho phép lọc những bản ghi chưa có email, có thể định nghĩa toán tử **`isNull`** riêng cho trường đó:

~~~json
{
  "field": "customerEmail",
  "op": "isNull",
  "value": null
}
~~~

Ánh xạ ở server:

~~~sql
customer_email IS NULL
~~~

Không cho client nhập chuỗi `"IS NULL"` để nối vào SQL. Với `isNull`, API cần định nghĩa liệu field `value` có bắt buộc `null` hay được **bỏ hoàn toàn**, và validator phải kiểm tra chính xác điều đó.

Phân biệt rõ:

| Giá trị trong request | Ý nghĩa có thể có |
| --- | --- |
| Không có field `value` | Trường bị thiếu; có thể là lỗi schema |
| `"value": null` | Client yêu cầu giá trị null theo một toán tử đã cho phép |
| `"value": ""` | Chuỗi rỗng; không tự đồng nghĩa với null |
| `"value": "null"` | Chuỗi chữ “null”, không phải JSON null |

Nếu muốn lọc `IS NOT NULL`, phải đánh giá và cấp phép riêng; đừng tự động tạo biến thể phủ định cho mọi toán tử.

## 12. `AND`, `OR` và ngoặc: toán tử kết hợp cũng phải được kiểm soát

Một lỗi nguy hiểm là cho client tự gửi một đoạn `OR ...`, hoặc ghép các điều kiện không có dấu ngoặc làm thay đổi phạm vi tenant.

Ví dụ điều kiện:

~~~sql
-- Rủi ro logic: OR có thể khiến bản ghi thỏa điều kiện
-- phía sau xuất hiện dù tenant_id khác.
WHERE tenant_id = $1 AND status = $2 OR status = $3
~~~

Theo thứ tự ưu tiên SQL, `AND` được xét trước `OR`. Truy vấn tương đương:

~~~sql
WHERE (tenant_id = $1 AND status = $2) OR status = $3
~~~

Nếu yêu cầu là “lọc hai trạng thái **trong cùng tenant**”, cần ngoặc:

~~~sql
WHERE tenant_id = $1 AND (status = $2 OR status = $3)
~~~

hoặc dùng `ANY` cho danh sách status:

~~~sql
WHERE tenant_id = $1 AND status = ANY($2::text[])
~~~

**Điểm quan trọng:** Phân quyền tenant phải được áp dụng như một ràng buộc bên ngoài biểu thức do client được phép chọn. Không để client tạo mệnh đề `OR` bao phủ hoặc vô hiệu hóa chính sách này.

### Nếu sản phẩm thật sự cần filter tree có AND/OR?

Hãy thiết kế **AST (abstract syntax tree) giới hạn**:

~~~json
{
  "mode": "any",
  "conditions": [
    { "field": "status", "op": "eq", "value": "paid" },
    { "field": "status", "op": "eq", "value": "pending" }
  ]
}
~~~

Server phải:

- Chỉ cho phép những mode cụ thể, ví dụ `all`/`any`.
- Giới hạn độ sâu, số node, độ dài mảng và tổng chi phí.
- Validate từng leaf theo ma trận field/operator/value.
- Tự thêm ngoặc đúng vị trí khi dịch biểu thức.
- **Luôn gắn điều kiện tenant/quyền bên ngoài nhóm do client điều khiển**.
- Bind mọi giá trị và từ chối cấu trúc không được hỗ trợ.

Không nên cung cấp AST SQL tổng quát cho người dùng nếu nghiệp vụ chỉ cần vài bộ lọc cố định.

## 13. `ORDER BY`, `LIMIT` và các phần cú pháp động khác

`ORDER BY` không phải filter operator trong mệnh đề `WHERE`, nhưng nó cùng chia sẻ nguyên tắc: **giá trị có thể bind; tên cột và hướng sắp xếp là cú pháp phải được chọn có kiểm soát**.

~~~js
const SORTS = Object.freeze({
  newest: "created_at DESC",
  oldest: "created_at ASC",
  amountHigh: "amount_cents DESC"
});

const sortKey = req.body.sort;
if (typeof sortKey !== "string" || !Object.hasOwn(SORTS, sortKey)) {
  return res.sendStatus(400);
}

const limit = req.body.pageSize;
if (!Number.isSafeInteger(limit) || limit < 1 || limit > 100) {
  return res.sendStatus(400);
}

const sql =
  "SELECT id, amount_cents FROM transactions " +
  "WHERE tenant_id = $1 ORDER BY " + SORTS[sortKey] +
  " LIMIT $2";

const result = await db.query(sql, [req.auth.tenantId, limit]);
~~~

Không bind chuỗi `"created_at DESC"` rồi nghĩ database sẽ hiểu nó là cú pháp `ORDER BY`; bind parameter chỉ tạo **giá trị**, không tạo định danh hoặc từ khóa SQL.

Với phân trang, định nghĩa thứ tự ổn định (có thể thêm khóa phụ như `id`), cân nhắc cursor pagination và giới hạn giá trị page size. Không cho phép `LIMIT` hoặc `OFFSET` vô hạn dẫn tới truy vấn tốn tài nguyên.

Những nơi khác cũng cần allowlist tương ứng: tên bảng/cột, projection, aggregation, `GROUP BY`, hàm tìm kiếm, hướng join hoặc toán tử JSON/path động. Tuy nhiên, không nên tự xây một ngôn ngữ SQL hoàn chỉnh cho client nếu không thật sự cần.

## 14. Dùng ORM và query builder thế nào cho đúng?

ORM/query builder giúp tách cấu trúc và giá trị, nhưng nhiều thư viện vẫn cung cấp API raw SQL hoặc tên field động.

| Trường hợp | Cần kiểm tra |
| --- | --- |
| `where("status", "=", value)` | Thư viện có bind giá trị không, field/operator có phải hằng số không? |
| `where(request.field, request.op, request.value)` | Có allowlist field/operator, mapping kiểu theo field và binding không? |
| `whereRaw(request.rawWhere)` | **Nguy hiểm** nếu client điều khiển SQL fragment |
| `orderBy(request.column, request.direction)` | API có quote identifier không, nhưng có giới hạn cột nghiệp vụ được phép không? |
| `raw("... " + input)` | Quay lại lỗi nối chuỗi dù ở trong ORM |
| Filter object trực tiếp từ client | Có thể thành AST/query đặc biệt hoặc bỏ điều kiện quyền |

Ví dụ về thiết kế đúng (pseudocode):

~~~js
// Mã minh họa ý tưởng; API thực tế tùy query builder.
const rule = validateAllowedFilter(requestFilter);

query.where(
  serverFieldMap[rule.field],
  serverOperatorMap[rule.field][rule.op],
  rule.value
);
~~~

Tính an toàn phụ thuộc vào cách query builder xử lý tham số, identifier và toán tử. Một API có tên `safeWhere` chưa đủ nếu bên trong dùng chuỗi raw từ client.

Nếu thư viện không hỗ trợ bind phần tên cột hoặc toán tử, đó là điều bình thường: chính những phần ấy cần được **chọn từ cú pháp do ứng dụng kiểm soát**, không phải đưa vào bind values.

## 15. Input validation, authorization và tài nguyên là các lớp độc lập

Allowlist chỉ quyết định **bộ lọc có được phép biểu diễn hay không**. Nó không trả lời người gọi có quyền xem/sửa những bản ghi nào.

Ví dụ một API tìm hóa đơn có thể chấp nhận:

~~~json
{
  "filters": [
    { "field": "status", "op": "eq", "value": "paid" }
  ]
}
~~~

Request hợp lệ nhưng người dùng tenant A không được lấy hóa đơn tenant B. Điều kiện tenant hoặc chính sách kiểm tra quyền cần dựa trên **danh tính được server xác minh**, không lấy một `tenantId` bất kỳ trong filter làm bằng chứng quyền.

Ba cơ chế riêng:

1. **Validation:** field/operator/value và cấu trúc AST phù hợp hợp đồng.
2. **Parameterization:** giá trị không bị đưa vào cú pháp SQL.
3. **Authorization:** kết quả và tác vụ chỉ áp dụng cho tài nguyên người gọi được phép.

Cần thêm kiểm soát tài nguyên:

- Giới hạn số filter, số phần tử trong `in`, độ sâu, chiều dài chuỗi, khoảng thời gian.
- Giới hạn bytes body ở gateway/parser, đặc biệt trước khi tạo object trong bộ nhớ.
- Giới hạn số bản ghi, timeout query, quota và rate limit.
- Tài khoản database có **quyền tối thiểu**; không dùng tài khoản có quyền sửa schema cho một API đọc báo cáo.
- Thống kê latency, query plan và ảnh hưởng khi thêm toán tử mới.

Một truy vấn được tham số hóa và có allowlist đúng vẫn có thể trở nên chậm khi tìm kiếm trên cột không có index, dùng pattern rộng hoặc kết hợp điều kiện không hợp lý.

## 16. Những khác biệt SQL cần nhớ

Ví dụ trong bài dùng **PostgreSQL với thư viện `pg` trên Node.js**. Các cơ chế cụ thể có thể khác ở database khác:

| Chủ đề | PostgreSQL minh họa | Điều cần lưu ý khi đổi hệ |
| --- | --- | --- |
| Placeholder | `$1`, `$2` | MySQL/SQLite/JDBC/Python có thể dùng `?` hoặc kiểu khác |
| Mảng trong điều kiện | `= ANY($n::text[])` | Có hệ phải tạo placeholder cho từng phần tử |
| Không phân biệt hoa/thường | `ILIKE` | Không phải SQL dialect nào cũng hỗ trợ |
| Escape pattern | `ESCAPE '!'` | Cú pháp và quy tắc LIKE cần đối chiếu với engine |
| Timestamp có timezone | `::timestamptz` | Kiểu/cách parse timezone khác nhau |
| Truy vấn JSON/array | Toán tử riêng PostgreSQL | Toán tử JSON/path động có ngữ pháp riêng |
| Xử lý NULL | SQL ba giá trị | Cần xem chi tiết về `IN`, `NOT IN` và `IS NULL` |

Không copy cú pháp placeholder từ một driver sang driver khác mà không kiểm tra. Điều bất biến là: **cấu trúc query do server kiểm soát; giá trị được truyền qua API binding đúng hệ quản trị**.

## 17. Kiểm thử allowlist toán tử

Kiểm thử không chỉ cần “có kết quả” mà còn phải kiểm tra những đường đi từ request tới SQL text. Một filter không hợp lệ phải bị từ chối **trước khi thực hiện query**, và không được tạo mảnh SQL từ chuỗi client.

### 17.1. Ma trận kiểm thử

| Nhóm | Input thử | Kỳ vọng |
| --- | --- | --- |
| Field ngoài allowlist | `"field": "internalNotes"` | Từ chối |
| Toán tử không được phép | `amountCents + contains` | Từ chối |
| Toán tử là chuỗi SQL | `"op": ">= 0 OR 1=1"` | Từ chối, không đưa vào SQL |
| Status enum sai | `status + eq + "unknown"` | Từ chối |
| Giá trị sai kiểu | `amountCents + gte + "1000"` | Từ chối nếu hợp đồng yêu cầu số JSON |
| Timestamp không hợp lệ | Ngày không tồn tại hoặc format sai | Từ chối |
| `IN` rỗng | `status + in + []` | Từ chối theo hợp đồng |
| `IN` vượt max | Mảng 4 phần tử khi max=3 | Từ chối |
| Wildcard | `customerEmail + contains + "%"` | Dấu `%` được xử lý như ký tự nguyên văn |
| Mảng filter quá lớn | 9 filter khi max=8 | Từ chối |
| Object thừa trường | Thêm `rawSql` hoặc `tenantId` | Từ chối theo schema |
| Logic `OR` ngoài hợp đồng | Gửi field `groupMode` tùy ý | Từ chối |
| Thiếu điều kiện quyền | Người dùng tenant A yêu cầu dữ liệu tenant B | Không trả dữ liệu ngoài quyền |
| Dữ liệu đã lưu | Một filter được lưu rồi tái sử dụng ở job nền | Được validate lại và bind khi tạo SQL mới |
| Tài nguyên | Nhiều request hợp lệ và khoảng rộng | Giới hạn timeout, rate/quota và truy vấn |

### 17.2. Unit test trên builder

Ví dụ Node.js sử dụng `node:test`:

~~~js
const { test } = require("node:test");
const assert = require("node:assert/strict");

test("chỉ bind giá trị, không đưa payload vào SQL text", () => {
  const payload = "' OR 1=1 --";
  const q = buildTransactionSearch([
    { field: "customerEmail", op: "eq", value: payload }
  ], 7);

  assert.equal(q.text.includes(payload), false);
  assert.deepEqual(q.values, [7, payload]);
  assert.match(q.text, /tenant_id = \$1/);
  assert.match(q.text, /customer_email = \$2/);
});

test("từ chối toán tử hoặc field ngoài allowlist", () => {
  assert.throws(
    () => buildTransactionSearch([
      { field: "amountCents", op: "contains", value: "123" }
    ], 7),
    InvalidFilter
  );

  assert.throws(
    () => buildTransactionSearch([
      { field: "internalNotes", op: "eq", value: "secret" }
    ], 7),
    InvalidFilter
  );
});

test("status in được bind thành mảng", () => {
  const q = buildTransactionSearch([
    { field: "status", op: "in", value: ["paid", "pending"] }
  ], 7);

  assert.match(q.text, /status = ANY\(\$2::text\[\]\)/);
  assert.deepEqual(q.values[1], ["paid", "pending"]);
});
~~~

Những test trên minh họa đặc tính builder; chúng **không thay thế** kiểm thử tích hợp với driver/database và kiểm tra phân quyền ở API.

### 17.3. Kiểm thử tích hợp và bảo mật

Trong môi trường được phép:

1. Gửi nhiều cặp field/operator/value hợp lệ, xác minh kết quả lọc khớp yêu cầu.
2. Gửi payload sai kiểu, field ngoài schema, toán tử lạ; kiểm tra API trả lỗi và không truy vấn ngoài dự kiến.
3. Xác minh SQL text sinh ra chỉ chứa mảnh cú pháp từ server, danh sách values chứa nguyên dữ liệu đầu vào được bind.
4. Kiểm tra ngữ nghĩa `LIKE`, `NULL`, các biên ngày tháng và mảng `IN`.
5. Giữ bộ lọc hợp lệ nhưng thay vai trò/tenant để kiểm tra quyền.
6. Kiểm tra vòng `lưu bộ lọc → đọc lại → thực thi`: giá trị lưu từ trước không tự trở thành cú pháp.
7. Quan sát thời gian truy vấn và tiêu thụ tài nguyên với tổ hợp filter sát ngưỡng.

Không kết luận an toàn chỉ dựa trên mã HTTP `200` hoặc việc không thấy lỗi SQL. Cần quan sát **cách xây truy vấn** và phạm vi dữ liệu thực tế.

## 18. Lỗi thiết kế phổ biến

1. **Allowlist chung cho mọi field:** Một toán tử hợp lệ ở cột này có thể sai nghĩa hoặc tốn tài nguyên ở cột khác.
2. **Allowlist toán tử nhưng không allowlist field:** Client vẫn có thể trỏ tới cột nhạy cảm hoặc expression bất kỳ.
3. **Bind value nhưng nối raw operator:** SQL injection vẫn có thể xảy ra qua phần cấu trúc.
4. **Tin ORM tự động an toàn:** API raw và filter object có thể nhận cấu trúc không tin cậy.
5. **Tự động cho thêm phủ định:** `ne/notIn` có thể mở rộng kết quả ngoài mục đích và ảnh hưởng chi phí.
6. **Trộn AND/OR không có ngoặc:** Có thể làm điều kiện tenant chỉ áp dụng cho một nhánh.
7. **Ghép từng giá trị `IN`:** Mảng được kiểm tra count không bảo đảm câu SQL ghép chuỗi an toàn.
8. **Dùng `LIKE` nhưng không định nghĩa wildcard:** Query có bind nhưng kết quả rộng hơn yêu cầu.
9. **Trộn `NULL` và chuỗi rỗng:** Dẫn tới hành vi khác nhau do SQL three-valued logic.
10. **Không giới hạn số điều kiện/độ sâu:** Truy vấn quá phức tạp dù không bị injection.
11. **Tin bộ lọc đã lưu:** Bộ lọc từ cache/DB vẫn cần validate ở lần tạo câu SQL mới.
12. **Nhầm hợp lệ với đủ quyền:** Một request đúng schema không chứng minh người dùng được đọc tất cả bản ghi.

## 19. Tình huống tự luyện

**Tình huống A — Đã bind value nhưng nhận raw operator.** API dùng câu SQL `"WHERE amount_cents " + op + " $1"`, trong đó `op` do client gửi. Có an toàn chưa?

**Phân tích:** Chưa. Value đã bind nhưng `op` đi thẳng vào SQL syntax. Cần allowlist cặp field/operator và ánh xạ sang mảnh cú pháp cố định.

**Tình huống B — Tất cả toán tử cho mọi field.** Ứng dụng cho `contains` trên mọi cột, kể cả số tiền và ID. Điều gì chưa ổn?

**Phân tích:** Allowlist phải theo từng field và kiểu giá trị. Một phép lọc có thể hợp lệ về SQL nhưng sai nghĩa, dẫn tới ép kiểu hoặc truy vấn đắt. Cần ma trận field/operator/value.

**Tình huống C — Mảng IN được join.** Ứng dụng giới hạn tối đa 3 status nhưng nối từng status trong `IN ('...', '...')`. Đã chống injection chưa?

**Phân tích:** Count là giới hạn tài nguyên, không tách dữ liệu khỏi SQL. Sử dụng bind mảng hoặc placeholder cho từng phần tử theo driver.

**Tình huống D — OR làm lộ tenant.** SQL là `tenant_id = $1 AND status = $2 OR status = $3`. Tài khoản tenant A thấy bản ghi tenant B. Sửa thế nào?

**Phân tích:** Đưa các nhánh OR vào ngoặc để điều kiện tenant bao trùm toàn bộ, hoặc dùng điều kiện membership đã bind. Đồng thời kiểm tra quyền theo đối tượng/phạm vi và có ca test kết hợp.

**Tình huống E — Wildcard trong contains.** Người dùng nhập `%` và query `ILIKE $1` trả nhiều kết quả. Có phải SQL injection?

**Phân tích:** Không, nếu SQL text không đổi. Đây là ý nghĩa wildcard trong LIKE. Nếu nghiệp vụ là tìm nguyên văn, escape pattern theo cú pháp đúng.

**Tình huống F — Thêm BETWEEN.** Nhóm phát triển thêm toán tử `between` cho ngày tạo và chỉ kiểm tra value là object. Còn thiếu gì?

**Phân tích:** Cần kiểm tra hai timestamp thực sự hợp lệ, thứ tự từ/trước, giới hạn khoảng, ngữ nghĩa inclusive/exclusive, allowlist tương ứng và bind cả hai giá trị.

**Tình huống G — Filter do AI đề xuất.** Trợ lý AI tạo một JSON filter có field `internalNotes`. Vì đầu ra là JSON hợp lệ, API có thể sử dụng trực tiếp không?

**Phân tích:** Không. JSON do mô hình tạo vẫn là dữ liệu bên ngoài hợp đồng. Server phải áp cùng allowlist field/operator/value và quyền đọc như mọi request khác; không cho mô hình quyền mở rộng cú pháp hoặc dữ liệu.

## 20. Checklist khi review dynamic SQL

- [ ] Từng **field** công khai có ánh xạ rõ sang cột/biểu thức SQL do server quản lý.
- [ ] Từng field có **operator allowlist riêng**, không tự động chia sẻ mọi toán tử.
- [ ] Mỗi cặp field/operator định nghĩa **kiểu value, miền giá trị, giới hạn** và cách dịch SQL.
- [ ] Tất cả **giá trị** được bind qua API của driver; không nối values vào SQL text.
- [ ] Tên cột, toán tử, hướng sort, phép kết hợp logic đến từ **hằng số hoặc AST được server kiểm soát**.
- [ ] `IN` có giới hạn mảng, handling rỗng/trùng/null rõ ràng.
- [ ] `LIKE` có quy tắc wildcard; dữ liệu nguyên văn được escape theo ngữ pháp pattern nếu cần.
- [ ] `NULL`/`BETWEEN` có ngữ nghĩa riêng và validation tương ứng khi được hỗ trợ.
- [ ] Các nhóm `AND/OR` có ngoặc và không bao phủ sai điều kiện tenant/quyền.
- [ ] Body, số filter, độ sâu và chi phí truy vấn có giới hạn hữu hạn.
- [ ] Endpoint và worker kiểm tra **authentication, authorization** theo người dùng/tenant/tài nguyên.
- [ ] ORM/query builder được kiểm tra tại các đường raw/literal, identifier và dynamic expression.
- [ ] Có unit/integration test chứng minh SQL text không chứa trực tiếp payload và không truy cập dữ liệu ngoài quyền.
- [ ] Bộ lọc được lưu hoặc đưa qua queue vẫn được kiểm tra tại **lần thực thi**.
- [ ] Log/audit hỗ trợ điều tra mà không lộ nội dung nhạy cảm hay chi tiết SQL không cần thiết.

## 21. Ghi nhớ

- **Filter operator allowlist** là lựa chọn có chủ đích những **phép lọc được phép cho từng field**, không phải danh sách ký tự cấm.
- SQL động an toàn cần tách ba vai trò: **field và operator do server kiểm soát**, **value được validate và bind**.
- **Prepared statements không tự bảo vệ** tên cột, toán tử hoặc biểu thức `ORDER BY` nếu chúng đến từ client.
- Các phép như `IN`, `LIKE`, `BETWEEN` và `IS NULL` có hợp đồng value và ngữ nghĩa riêng; phải kiểm soát rõ khi cấp phép.
- **AND/OR và dấu ngoặc** có thể thay đổi phạm vi dữ liệu; điều kiện tenant/quyền phải nằm ngoài nhánh logic do client được chọn.
- Giới hạn độ phức tạp, kiểm tra quyền, quyền tối thiểu, timeout và kiểm thử là các lớp phòng vệ bổ trợ cho việc giữ ranh giới **dữ liệu → SQL syntax**.
