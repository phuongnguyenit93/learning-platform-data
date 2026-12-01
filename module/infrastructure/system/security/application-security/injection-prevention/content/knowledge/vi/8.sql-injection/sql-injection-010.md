# SQL injection qua JSON: khi dữ liệu API bị biến thành cú pháp truy vấn

JSON là định dạng phổ biến để trao đổi dữ liệu giữa frontend, mobile app, API, webhook, đối tác và message queue. Một request tìm kiếm có thể gửi tên khách hàng, mã đơn, trạng thái, khoảng thời gian, bộ lọc và cách sắp xếp dưới dạng JSON. Sau khi được parse, các giá trị này thường được dùng để dựng truy vấn database.

**SQL injection qua JSON** xảy ra khi ứng dụng đưa một giá trị hoặc lựa chọn cấu trúc lấy từ JSON vào **cú pháp SQL** theo cách không an toàn. JSON có cấu trúc hợp lệ không có nghĩa dữ liệu bên trong đã an toàn cho SQL. Bộ parser JSON không thể biết ứng dụng sẽ dùng một chuỗi làm giá trị, tên cột, điều kiện WHERE, JSONPath hay một đoạn SQL tùy ý.

Bài học thuộc chương **SQL injection** trong module phòng chống injection. Trọng tâm là đường đi **JSON → dữ liệu đã parse → câu truy vấn**, những lỗi thường gặp với SQL/JSONB và cách phối hợp parameter binding, structural allowlist, kiểm tra quyền và kiểm thử.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao dùng **application/json** hoặc **JSON.parse** không tự ngăn SQL injection.
- Phát hiện chỗ giá trị JSON bị nối vào SQL, chỗ key/operator từ JSON bị biến thành identifier hay cấu trúc truy vấn.
- Dùng prepared statement và query builder để truyền **giá trị** tách biệt khỏi **SQL text**.
- Thiết kế API tìm kiếm có schema chặt, enum cho sort/filter, giới hạn số lượng và authorization theo tenant.
- Phân biệt SQL injection với lạm dụng cú pháp **JSONB**, **JSONPath**, **LIKE** và **NoSQL query operator**.
- Viết kiểm thử có ý nghĩa cho input chứa dấu nháy, sai kiểu, JSON lồng nhau, saved filter và lỗi phân quyền.

## 2. JSON là định dạng dữ liệu, không phải bộ lọc SQL

Request hợp lệ về cú pháp:

~~~json
{
  "email": "customer@example.invalid",
  "statuses": ["paid", "pending"],
  "limit": 20,
  "includeArchived": false,
  "metadata": {
    "region": "south"
  }
}
~~~

JSON parser phân tích dấu ngoặc, dấu phẩy, chuỗi escape và kiểu dữ liệu, sau đó trả object/array/string/number tương ứng. Với Express, **express.json()** thường đặt kết quả trong **req.body**.

Từ đó có ít nhất ba ngôn ngữ/ngữ cảnh khác nhau:

| Ngữ cảnh | Người diễn giải | Thành phần cú pháp | Kiểm soát cần có |
| --- | --- | --- | --- |
| JSON | JSON parser | Object, array, string, escape JSON | Parser chuẩn, giới hạn kích thước, schema |
| SQL | SQL parser của database | SELECT, WHERE, JOIN, dấu nháy SQL, ORDER BY | Bind parameter, SQL text cố định, allowlist identifier |
| Ngôn ngữ con trong giá trị | LIKE, JSONPath, full-text search, filter DSL | Wildcard, toán tử, selector, expression | Grammar/allowlist riêng, giới hạn độ phức tạp |

JSON escaping chỉ giúp biểu diễn chuỗi trong JSON. Sau khi parse, một dấu nháy đơn vẫn là dấu nháy đơn; nếu nối nó vào SQL literal, SQL parser vẫn có thể hiểu nó là cú pháp.

### Ví dụ với dữ liệu hoàn toàn hợp lệ

~~~json
{
  "customerName": "O'Reilly"
}
~~~

Tên khách hàng trên không nên bị từ chối chỉ vì có dấu nháy. Lỗi sẽ xuất hiện nếu lập trình viên đưa chuỗi này vào SQL bằng phép nối, thay vì bind nó như một giá trị.

**Nguyên tắc:** Không phân loại input an toàn dựa trên hình thức truyền JSON. Xác định cách từng field được sử dụng ở **điểm đích (sink)**.

## 3. Trust boundary của JSON → SQL

~~~mermaid
flowchart TD
    A["HTTP, webhook, queue, stored JSON<br/>Nguồn chưa tin cậy"] --> B["Hạn mức body, JSON parser"]
    B --> C["Schema: field, kiểu, enum,<br/>range và độ sâu"]
    C --> D["Authentication / authorization<br/>tenant, owner, role"]
    D --> E["Map lựa chọn cấu trúc<br/>theo allowlist trong code"]
    E --> F["SQL tĩnh hoặc query builder<br/>parameter binding"]
    F --> G["Driver / database<br/>SQL parser"]
    G --> H["Kết quả có giới hạn và<br/>quyền truy cập được kiểm tra"]
~~~

Một trường JSON có thể đi qua nhiều boundary:

1. **Raw body → object:** Parse JSON, giới hạn kích thước, kiểm tra kiểu và schema.
2. **Object → cấu trúc truy vấn:** Chọn field, toán tử, sort, join và aggregation được phép.
3. **Giá trị → SQL:** Sử dụng parameter binding, không nội suy giá trị thành SQL text.
4. **SQL → dữ liệu có quyền truy cập:** Bảo đảm điều kiện tenant/owner không bị thay đổi bởi filter.
5. **Dữ liệu truy vấn → ngữ cảnh khác:** Khi hiển thị phải encode HTML; khi đưa cho shell, template hoặc LLM vẫn phải phòng vệ theo ngữ cảnh mới.

Nếu JSON được lưu vào database rồi ngày sau một worker dùng nó để tạo SQL, điểm bước 2–4 **vẫn tồn tại**. Dữ liệu lưu trước không tự trở thành đáng tin.

## 4. Lỗi điển hình: nối giá trị string từ JSON vào SQL

### 4.1. Mã có lỗi

~~~typescript
// Ví dụ chống mẫu sai; không dùng trong production.
app.post("/api/accounts/search", express.json(), async (req, res) => {
  const sql =
    "SELECT id, email FROM accounts WHERE email = '" +
    req.body.email +
    "'";

  const result = await db.query(sql);
  res.json(result.rows);
});
~~~

**req.body.email** có thể chứa dấu nháy hoặc chuỗi khiến SQL cuối cùng khác ý định. SQL parser không biết phần nào do developer viết và phần nào do client cung cấp; nó nhận một chuỗi SQL đã bị ghép.

### 4.2. Sửa bằng prepared statement

~~~typescript
app.post("/api/accounts/search", express.json(), async (req, res) => {
  const email = req.body.email;

  if (typeof email !== "string" || email.length > 254) {
    return res.sendStatus(422);
  }

  const result = await db.query(
    "SELECT id, email FROM accounts WHERE email = $1",
    [email]
  );

  return res.json(result.rows);
});
~~~

Ví dụ dùng PostgreSQL với driver **pg**. **$1** đại diện cho một **giá trị**, được bind riêng khỏi SQL text. Dấu nháy trong email không thể trở thành dấu kết thúc string literal của câu SQL.

Ví dụ sửa này mới minh họa một phòng vệ; ứng dụng thực tế còn phải áp dụng authentication/authorization, giới hạn body, kiểm soát lỗi và chống lạm dụng endpoint tra cứu tài khoản.

### 4.3. Tại sao không nên tự escape dấu nháy?

Một hàm thay dấu nháy có thể bỏ sót ngữ cảnh, dialect, encoding, kiểu dữ liệu, fragment động và các đường gọi khác. Cấm dấu nháy còn có thể làm hỏng dữ liệu hợp lệ.

Phân biệt:

- **JSON escaping:** bảo đảm JSON parse đúng.
- **SQL literal escaping:** phụ thuộc cú pháp SQL và cấu hình database.
- **Parameter binding:** cho driver/database biết phần nào là giá trị, giúp giữ cấu trúc câu truy vấn cố định.

**Parameter binding** là cơ chế nên ưu tiên cho mọi giá trị động ở SQL sink.

## 5. Dữ liệu JSON dạng object/array và quyền điều khiển cấu trúc

Một lỗi khác xuất hiện khi API nhận object rồi trực tiếp đưa nó vào bộ dựng truy vấn hoặc dùng key của object để tạo SQL.

Ví dụ request:

~~~json
{
  "filters": [
    {"field": "status", "operator": "eq", "value": "paid"},
    {"field": "amount", "operator": "gte", "value": 5000}
  ],
  "sort": "newest"
}
~~~

Đây có thể là hợp đồng hợp lệ nếu server chỉ hỗ trợ các field/operator nhất định. Nhưng cách dựng SQL sau đây là không an toàn:

~~~typescript
// Cả field/operator/value đều được phép quyết định cú pháp SQL.
const condition =
  filter.field + " " + filter.operator + " '" + filter.value + "'";

const sql = "SELECT * FROM orders WHERE " + condition;
~~~

Trong trường hợp này, chỉ sửa **filter.value** thành parameter vẫn chưa đủ nếu **filter.field** và **filter.operator** tiếp tục do client tự định nghĩa. Parameter SQL thông thường đại diện cho **giá trị**, không thay thế an toàn cả tên bảng, cột hoặc toán tử.

| Thành phần JSON | Chỗ dùng | Phương pháp bảo vệ |
| --- | --- | --- |
| **"email"** | Giá trị so sánh | Kiểm tra kiểu, bind parameter |
| **"limit"** | Giới hạn số dòng | Số nguyên có range, API limit hoặc bind giá trị |
| **"sort"** | Tên cột/hướng ORDER BY | Enum → mapping cố định |
| **"operator"** | =, >=, <=, LIKE | Enum hợp lệ theo loại field, map trong code |
| **"table"**, **"join"** | Identifier/cấu trúc SQL | Ưu tiên template/query do server sở hữu |
| **"metadata"** | Object JSONB | Serialize đúng JSON và bind dưới kiểu jsonb |
| **"jsonPath"** | Biểu thức JSONPath | Path/grammar hạn chế và kiểm tra quyền |
| **"rawSql"** | SQL fragment | Không nhận từ client |

Nếu API chỉ yêu cầu **email là string**, payload **{"email":{"value":"x"}}** phải bị từ chối theo schema. Đừng ngầm ép object thành string rồi đẩy vào SQL hoặc giao nguyên object cho query builder.

## 6. API TypeScript/Express: tìm kiếm đơn hàng bằng JSON an toàn hơn

Giả sử ứng dụng đa tenant có bảng PostgreSQL **orders** với các cột **id**, **tenant_id**, **status**, **created_at** và **metadata jsonb**. API cho phép tìm theo trạng thái, cấp khách hàng được lưu trong JSONB và thứ tự ngày tạo.

Request hợp lệ:

~~~json
{
  "status": "paid",
  "customerTier": "premium",
  "sort": "newest",
  "page": 1,
  "pageSize": 20
}
~~~

Hợp đồng được định nghĩa rõ:

| Field | Kiểu | Ràng buộc |
| --- | --- | --- |
| status | Enum tùy chọn | pending, paid, cancelled |
| customerTier | Enum tùy chọn | standard, premium |
| sort | Enum | newest hoặc oldest |
| page | JSON number | Số nguyên 1–50 |
| pageSize | JSON number | Số nguyên 1–100 |
| tenantId | Không nhận trong body | Server lấy từ identity/authorization |

~~~typescript
import express from "express";
import { Pool } from "pg";
import { z } from "zod";

const app = express();
const db = new Pool();

const searchSchema = z.object({
  status: z.enum(["pending", "paid", "cancelled"]).optional(),
  customerTier: z.enum(["standard", "premium"]).optional(),
  sort: z.enum(["newest", "oldest"]).default("newest"),
  page: z.number().int().min(1).max(50).default(1),
  pageSize: z.number().int().min(1).max(100).default(20)
}).strict();

// Mọi SQL fragment trong map đều được viết cố định bởi developer.
const SORT_SQL = {
  newest: "created_at DESC, id DESC",
  oldest: "created_at ASC, id ASC"
} as const;

// Ví dụ giả định middleware authn/authz đã chạy trước endpoint,
// xác minh người dùng và đặt tenantId hợp lệ trong res.locals.
app.post(
  "/api/orders/search",
  express.json({ limit: "16kb", strict: true }),
  async (req, res, next) => {
    const result = searchSchema.safeParse(req.body);
    if (!result.success) {
      return res.status(422).json({ error: "invalid_search_input" });
    }

    const tenantId = res.locals.tenantId as string | undefined;
    if (!tenantId) return res.sendStatus(401);

    const input = result.data;
    const offset = (input.page - 1) * input.pageSize;

    const metadataFilter = input.customerTier === undefined
      ? null
      : JSON.stringify({ customerTier: input.customerTier });

    const sql = [
      "SELECT id, status, created_at, metadata",
      "FROM orders",
      "WHERE tenant_id = $1",
      "AND ($2::text IS NULL OR status = $2)",
      "AND ($3::jsonb IS NULL OR metadata @> $3::jsonb)",
      "ORDER BY " + SORT_SQL[input.sort],
      "LIMIT $4 OFFSET $5"
    ].join("\n");

    try {
      const rows = await db.query(sql, [
        tenantId,
        input.status ?? null,
        metadataFilter,
        input.pageSize,
        offset
      ]);

      return res.json({
        page: input.page,
        pageSize: input.pageSize,
        items: rows.rows
      });
    } catch (error) {
      return next(error);
    }
  }
);
~~~

### Tại sao ví dụ này kiểm soát được injection?

**Schema chặt:** **.strict()** từ chối field lạ. Không có **whereSql**, **rawQuery**, **table** hoặc **sortColumn** từ body. **page/pageSize** được kiểm tra là số nguyên trong range.

**Quyền:** **tenantId** đến từ ngữ cảnh đã xác thực và được giả định là tenant mà user có quyền xem. Nếu user có nhiều tenant, server phải kiểm tra tenant mục tiêu thuộc tập được cấp quyền. Không tin trường **tenantId** do client tự khai báo.

**Giá trị:** **$1 ... $5** nhận giá trị động. Client không thể khiến ký tự trong status hay metadata trở thành fragment SQL.

**JSONB:** Ứng dụng tự tạo object **{ customerTier: ... }** từ enum đã kiểm tra. Hàm **JSON.stringify** tạo văn bản JSON, sau đó driver **bind** như giá trị kiểu **jsonb**. Toán tử **@>** và tên cột metadata được định nghĩa sẵn.

**Sắp xếp:** **SORT_SQL[input.sort]** chỉ có thể chọn một trong hai hằng SQL cố định, vì **sort** đã qua enum. Đây là ví dụ có phần SQL text được xây động nhưng thành phần động là cấu trúc do code sở hữu, không phải giá trị tùy ý do client truyền.

**Tài nguyên:** offset tối đa theo contract là **4.900**. Vẫn cần database index, query timeout, giới hạn result, rate limit và quan sát kế hoạch truy vấn. Dạng điều kiện **OR $n IS NULL** có thể ảnh hưởng đến kế hoạch truy vấn; khi tải lớn có thể dựng các điều kiện tùy chọn với builder từ nhánh cố định.

**Phạm vi:** Đoạn code không cài đặt middleware xác thực, bảng database, connection lifecycle, error handler hoặc chính sách log. Nó minh họa đường bind và structural allowlist, chưa phải một dịch vụ production hoàn chỉnh.

## 7. JSON.stringify không phải SQL sanitizer

Khi chuẩn bị một giá trị JSONB:

~~~typescript
const jsonText = JSON.stringify(req.body.metadata);

// Sai: JSON text được nối trực tiếp vào cú pháp SQL.
const badSql =
  "SELECT id FROM orders WHERE metadata = '" + jsonText + "'";

// Đúng về kỹ thuật parameterization:
const sql =
  "SELECT id FROM orders WHERE metadata = $1::jsonb";

await db.query(sql, [jsonText]);
~~~

**JSON.stringify** chỉ chuyển object sang văn bản JSON. Nó không làm văn bản thành SQL literal an toàn. Cách đúng là truyền văn bản JSON như **giá trị được bind**.

Ngay cả với cơ chế bind đúng, nếu client được phép gửi object metadata tùy ý thì ứng dụng phải kiểm tra các **key được phép truy vấn**, kiểu value, kích thước và tác động nghiệp vụ. Parameter binding bảo vệ SQL syntax; nó không tự quyết định người dùng được lọc theo thuộc tính nào.

## 8. Dựng bộ lọc động từ JSON bằng allowlist

Một ứng dụng báo cáo có thể cần các điều kiện linh hoạt:

~~~json
{
  "filters": [
    {"field": "totalCents", "op": "gte", "value": 5000},
    {"field": "createdAt", "op": "lt", "value": "2026-12-01T00:00:00Z"}
  ]
}
~~~

Thay vì nhận SQL fragment, ứng dụng định nghĩa **cặp field/operator/kiểu value hợp lệ**:

~~~typescript
import { z } from "zod";

const amountFilter = z.object({
  field: z.literal("totalCents"),
  op: z.enum(["gte", "lte"]),
  value: z.number().int().min(0).max(1_000_000_000)
}).strict();

const timeFilter = z.object({
  field: z.literal("createdAt"),
  op: z.enum(["gte", "lt"]),
  value: z.string().datetime({ offset: true })
}).strict();

const filterSchema = z.discriminatedUnion("field", [
  amountFilter,
  timeFilter
]);

const filtersSchema = z.object({
  filters: z.array(filterSchema).max(5)
}).strict();
~~~

Sau parse, code tự map toán tử và cột:

~~~typescript
const SQL_OPERATOR = {
  gte: ">=",
  lte: "<=",
  lt: "<"
} as const;

// query được server tạo với điều kiện tenant từ identity.
for (const filter of parsed.filters) {
  if (filter.field === "totalCents") {
    query.andWhere(
      "total_cents",
      SQL_OPERATOR[filter.op],
      filter.value
    );
  } else {
    query.andWhere(
      "created_at",
      SQL_OPERATOR[filter.op],
      filter.value
    );
  }
}
~~~

Ví dụ dùng API query builder có value binding. **query** phải được khởi tạo bởi ứng dụng, không đến từ request. Nếu hệ thống cần AND/OR lồng nhau, hãy dùng cây biểu thức có **node type, operator, độ sâu, tổng node và quy tắc nhóm** do server định nghĩa.

### AND/OR sai có thể phá ràng buộc quyền

~~~sql
-- Sai: nhánh pending có thể vượt giới hạn tenant.
WHERE tenant_id = $1 AND status = 'paid' OR status = 'pending';

-- Đúng:
WHERE tenant_id = $1
  AND (status = 'paid' OR status = 'pending');
~~~

Hai truy vấn trên có thể đều không có SQL injection, nhưng câu đầu có nguy cơ **authorization bypass**. Query builder phải đặt ngoặc và ràng buộc tenant/owner trên toàn bộ cây filter.

## 9. JSONB trong PostgreSQL: giá trị JSON, key và path

PostgreSQL có kiểu **json/jsonb** cùng các toán tử như **@>**, **->**, **->>** và **#>>**. Chúng làm tăng tính linh hoạt, nhưng ứng dụng phải phân biệt **giá trị JSON** với **cấu trúc đường dẫn, selector và biểu thức SQL**.

### 9.1. JSONB value binding

~~~sql
SELECT id
FROM orders
WHERE tenant_id = $1
  AND metadata @> $2::jsonb;
~~~

Backend truyền:

~~~typescript
const jsonPredicate = JSON.stringify({
  customerTier: validatedTier
});

await db.query(sql, [
  authenticatedTenantId,
  jsonPredicate
]);
~~~

Đây là cách dùng JSONB như **giá trị được bind**, còn tên cột và toán tử thuộc SQL text cố định. Cần tiếp tục kiểm tra quyền lọc theo **customerTier** và hiệu năng của điều kiện JSONB.

### 9.2. Key JSONB do client gửi

Mẫu sai:

~~~typescript
// Không an toàn: jsonKey được nối thành fragment của SQL.
const sql =
  "SELECT id FROM orders WHERE metadata->>'" +
  req.body.jsonKey +
  "' = $1";
~~~

Giải pháp là ánh xạ lựa chọn nghiệp vụ sang key được phép, hoặc dùng API nhận path như giá trị nếu phù hợp:

~~~typescript
const JSON_KEYS = {
  tier: "customerTier",
  region: "region"
} as const;

// key đã qua enum ("tier" | "region").
const pathSegments = [JSON_KEYS[validatedKey]];

const sql = [
  "SELECT id FROM orders",
  "WHERE tenant_id = $1",
  "AND metadata #>> $2::text[] = $3"
].join("\n");

await db.query(sql, [
  authenticatedTenantId,
  pathSegments,
  validatedValue
]);
~~~

Trong PostgreSQL, **#>>** có operand đường dẫn là **text[]**. Ở đây các segment được bind như giá trị, không bị ghép thành SQL text. Allowlist vẫn cần thiết để client không được lọc thuộc tính nhạy cảm hoặc tạo truy vấn ngoài use case.

### 9.3. JSONPath có grammar riêng

Hàm **jsonb_path_exists** và kiểu **jsonpath** cho phép biểu thức điều kiện trên JSON. Nếu client được gửi một chuỗi JSONPath bất kỳ, hệ thống có thể tránh SQL string injection bằng cách bind chuỗi ấy nhưng vẫn trao quyền diễn giải một **ngôn ngữ biểu thức phụ** ngoài chính sách.

Ví dụ ứng dụng sở hữu JSONPath và bind giá trị biến:

~~~sql
SELECT id
FROM orders
WHERE tenant_id = $1
  AND jsonb_path_exists(
    metadata,
    '$.riskScore ? (@ >= $minScore)'::jsonpath,
    jsonb_build_object('minScore', to_jsonb($2::numeric))
  );
~~~

Backend phải xác thực **minScore** là numeric trong range, kiểm tra quyền lọc theo thuộc tính **riskScore**, và đặt hạn mức truy vấn. Trường hợp cần chọn nhiều path, map enum sang các biểu thức JSONPath tĩnh hoặc thiết kế grammar con được giới hạn.

Phân biệt rõ:

- **SQL injection:** Chèn dữ liệu vào SQL text để SQL parser hiểu thành cú pháp.
- **JSONPath expression abuse:** Người dùng điều khiển biểu thức JSONPath được database đánh giá, có thể thay đổi phạm vi/chi phí truy vấn ngay cả khi chuỗi JSONPath được bind dưới dạng một SQL value.

Không dùng một hàm escape chung cho SQL string, SQL identifier, JSON text và JSONPath. Mỗi ngôn ngữ có semantics khác nhau.

## 10. Những ngữ cảnh khác: MySQL, SQL Server, ORM và stored procedure

| Công nghệ | Điểm cần chú ý | Phòng vệ |
| --- | --- | --- |
| PostgreSQL jsonb | Key/path, **@>**, JSONPath | Bind JSON value, allowlist key/path |
| MySQL JSON functions | JSON path và giá trị so sánh | Parameter binding; không nối raw path/SQL từ client |
| SQL Server JSON functions | JSON_VALUE, OPENJSON, path expression | Kiểm tra path/column và quyền; bind value theo driver |
| Query builder/ORM | Raw fragment, literal expression, tên cột động | API có cấu trúc, map identifier/operator |
| Stored procedure | Procedure tự tạo dynamic SQL từ input JSON | Tham số hóa ngay bên trong procedure; không nối chuỗi SQL động |
| Hệ thống báo cáo | Saved JSON filter/metric | Revalidate và compile qua DSL có kiểm soát |

**Một prepared statement ở tầng API không thể sửa lỗi dynamic SQL được tạo không an toàn bên trong stored procedure.** Tương tự, dùng ORM không có nghĩa tất cả đường **raw query** đã an toàn.

~~~typescript
// Sai: ORM raw query vẫn nhận SQL text tự ghép.
db.raw(
  "SELECT * FROM orders WHERE external_id = '" +
  body.orderId + "'"
);

// Đúng: SQL cố định và giá trị bind.
db.raw(
  "SELECT * FROM orders WHERE external_id = ?",
  [validatedOrderId]
);
~~~

Tên bảng/cột không thể được parameterize như giá trị theo cách thông thường. Nếu cần identifier động, phải dùng **allowlist** và API identifier quoting của thư viện, đồng thời đánh giá quyền trên các trường được phép chọn.

## 11. Phân biệt SQL injection qua JSON với NoSQL injection

JSON cũng là định dạng request phổ biến cho MongoDB và các hệ NoSQL. Một payload như:

~~~json
{
  "email": {
    "$ne": null
  }
}
~~~

có thể nguy hiểm nếu backend lấy nguyên **email** object làm điều kiện MongoDB, vì **$ne** là operator của NoSQL query language. Đây là **NoSQL injection**, không phải tự động là SQL injection.

Trong SQL, một object JSON gây rủi ro khi code **chuyển object thành SQL string/expression sai cách**, hoặc đưa các key/operator của nó thành cấu trúc truy vấn. Dù database nào, cách phòng vệ có điểm chung: schema có kiểu rõ, allowlist cấu trúc và API an toàn tại sink.

Không gọi mọi JSON object lạ là SQL injection; cần chỉ ra **ngôn ngữ nào đã bị dữ liệu không tin cậy điều khiển**.

## 12. Sai khác parser, ép kiểu và dữ liệu JSON lồng nhau

### 12.1. Duplicate JSON keys

Một request có thể có key trùng:

~~~json
{
  "role": "viewer",
  "role": "admin"
}
~~~

Nhiều parser giữ giá trị xuất hiện sau; các tầng khác như gateway, WAF, framework hoặc dịch vụ downstream có thể xử lý khác nhau. Nếu lớp validation xem một giá trị mà lớp thực thi xem giá trị khác, quyền và truy vấn có thể lệch nhau.

Nếu hợp đồng cấm key trùng, cần parser hoặc bước phát hiện đủ khả năng từ chối trên dữ liệu gốc. **JSON.parse** của JavaScript thông thường không báo lỗi key trùng.

Một trường **role** do client gửi cũng không tự chứng minh quyền dù JSON có cú pháp hoàn toàn đúng. Role/tenant phải lấy từ identity và dữ liệu server.

### 12.2. Ép kiểu lỏng

~~~javascript
Number("")        // 0
Number("0x10")    // 16
parseInt("12abc")  // 12
~~~

Nếu API yêu cầu JSON number, không âm thầm nhận string rồi ép kiểu bằng các hàm rộng. Sai khác kiểu và phạm vi có thể làm **LIMIT**, **OFFSET**, giá tiền hoặc ID trở thành giá trị không mong muốn.

Cần kiểm tra finite number, integer/safe integer, min/max, decimal precision hoặc BigInt khi nghiệp vụ yêu cầu. JSON không biểu diễn trực tiếp NaN/Infinity theo chuẩn, nhưng những giá trị này có thể xuất hiện từ nguồn khác hoặc kết quả tính toán.

### 12.3. Unicode và nhiều lớp giải mã

Một chuỗi có thể được biểu diễn bằng Unicode escape trong JSON; sau parse, ứng dụng nhận ký tự thật. Đừng để lớp validation kiểm tra bản thô trong khi lớp SQL dùng chuỗi đã decode theo cách khác.

Nếu nhận JSON bên trong một JSON string (double-encoded JSON), cần một contract rõ cho phép parse lần nữa. Không tự động parse hay decode nhiều lần để “làm sạch” input, vì mỗi phép chuyển đổi có thể làm thay đổi ý nghĩa.

### 12.4. Độ sâu và tổng số phần tử

Một request có thể chứa hàng nghìn điều kiện, mảng lồng nhau hoặc chuỗi rất dài. Giới hạn body ở ingress chưa đủ nếu dữ liệu nhỏ vẫn dẫn đến truy vấn cực nặng. Cần giới hạn số filter, depth, tổng node, thời gian xử lý, số row, timeout và rate limit.

Range limit giảm rủi ro tài nguyên; nó **không thay thế parameter binding**. Một chuỗi ngắn vẫn có thể chứa ký tự SQL có ý nghĩa.

## 13. Second-order SQL injection qua JSON đã lưu

Tình huống:

1. Một user lưu cấu hình báo cáo JSON trong database, dùng prepared statement.
2. Một worker định kỳ đọc trường **sortExpression** hoặc **whereSql** từ bản ghi ấy.
3. Worker ghép trường đó vào câu SQL để tạo báo cáo.

Lần ghi an toàn **không bảo vệ** lần dựng SQL tiếp theo. Đây là **second-order injection**: dữ liệu không tin cậy được lưu dưới dạng giá trị rồi về sau mới bị diễn giải như mã truy vấn.

Nên lưu các lựa chọn nghiệp vụ:

~~~json
{
  "reportType": "orders_by_status",
  "sort": "newest",
  "filters": {
    "statuses": ["paid", "pending"]
  }
}
~~~

Worker phải:

1. Kiểm tra schema/version của saved JSON theo hợp đồng hiện hành.
2. Map **reportType/sort** sang query template do code sở hữu.
3. Bind các giá trị trong filter.
4. Kiểm tra lại quyền của chủ báo cáo hoặc principal thực thi.
5. Giới hạn số hàng, timeout, quyền database và side effect.

Một bản ghi ở database, queue hay hệ thống nội bộ **không tự biến thành trusted SQL structure**.

## 14. Phòng vệ nhiều tầng cho API JSON

| Tầng | Trách nhiệm | Biện pháp |
| --- | --- | --- |
| Ingress | Bảo vệ tài nguyên/giao thức | Body limit, Content-Type, rate limit, timeout |
| Parser | Giải mã nhất quán | Parser chuẩn, chính sách key trùng, giới hạn depth |
| Schema | Giữ hợp đồng dữ liệu | Strict field, type, enum, range, max array length |
| Authorization | Hạn chế tài nguyên và hành động | Identity, tenant, owner, role/scope |
| Structural allowlist | Không cho client quyết định grammar | Mapping field/operator/sort/JSON key/path |
| SQL sink | Tách dữ liệu khỏi cú pháp | Prepared statement, driver binding, builder an toàn |
| Database | Giữ bất biến/giảm tác động | Role quyền tối thiểu, constraint, RLS nếu phù hợp |
| Vận hành | Phát hiện và giới hạn sự cố | Query timeout, metrics, structured log |
| Downstream | Ngăn second-order injection | Revalidate saved JSON tại consumer |

Log nên ghi request ID, identity đã xác thực, mã lỗi schema, thông tin thời gian truy vấn và trạng thái xử lý; không ghi nguyên JSON chứa token hoặc PII nếu không có chính sách phù hợp. Trả lỗi có cấu trúc như **400/422** cho input không hợp lệ; kiểm tra quyền riêng và tránh lộ SQL text, thông tin kết nối, stack trace.

Một truy vấn không bị SQL injection vẫn có thể làm lộ dữ liệu khi thiếu tenant filter, nhóm AND/OR sai hoặc dùng tài khoản DB có quyền quá rộng. Các lớp trên phải được thực thi đồng thời.

## 15. Kiểm thử SQL injection qua JSON

### 15.1. Ma trận test đầu vào và cấu trúc

| Nhóm | Dữ liệu/thao tác kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| String có dấu nháy | **email = "O'Reilly@example.invalid"** | Tìm như dữ liệu, không làm đổi SQL syntax |
| Sai kiểu | **email** là object/array | Schema từ chối |
| Số dạng chuỗi | **pageSize = "20"** | Từ chối nếu hợp đồng yêu cầu number |
| Số vượt range | **pageSize = -1** hoặc quá lớn | Từ chối trước query |
| Field lạ | **rawSql**, **whereSql**, **table** | Schema từ chối |
| Sort ngoài enum | **sort = "internal_secret"** | Không sinh ORDER BY từ client |
| Operator lạ | **op = "raw"** | Từ chối |
| JSONB value | **customerTier = "premium"** | Bind JSONB, chỉ lọc key được phép |
| JSON key nhạy cảm | **jsonKey = "internalToken"** | Bị chặn bởi allowlist và quyền |
| JSONPath tự do | Expression chưa công bố | Không biến thành query được phép |
| OR nhiều nhánh | Status paid/pending | Tenant restriction áp dụng cho mọi nhánh |
| Khác tenant | User tenant A truy vấn ID tenant B | Không trả dữ liệu tenant B |
| Key trùng | JSON chứa cùng key hai lần | Xử lý đúng chính sách parser |
| Filter lồng sâu | Nhiều cấp hoặc nhiều phần tử | Chặn theo hạn mức tài nguyên |
| Saved report | JSON có fragment lưu trước | Revalidate và không thực thi raw fragment |
| Driver/database lỗi | JSON hợp lệ nhưng query hỏng ở một nhánh | Lỗi được xử lý, không lộ thông tin nội bộ |

### 15.2. Kiểm tra SQL text và bindings

Với query builder cho phép compile truy vấn:

~~~typescript
const unusualEmail = "O'Reilly@example.invalid";

const query = db("accounts")
  .select("id")
  .where("tenant_id", authenticatedTenantId)
  .andWhere("email", unusualEmail);

const compiled = query.toSQL();

expect(compiled.bindings).toContain(unusualEmail);
~~~

Test này xác minh rằng email được đưa vào binding. Tuy nhiên, cần kiểm thử thêm **SQL structure, điều kiện tenant, grouping AND/OR và kết quả thực tế**. Việc không nhìn thấy input trong SQL text chưa chứng minh ứng dụng có quyền đúng hoặc query rẻ.

### 15.3. Kiểm thử tác động thực

Khi request bị từ chối, xác minh không có side effect: không đọc dữ liệu tenant khác, không ghi/xóa trái phép, không chạy truy vấn quá lớn và không làm hỏng log. Khi request hợp lệ, xác minh chuỗi Unicode, dấu nháy và ký tự đặc biệt được lưu/tìm đúng như dữ liệu.

Có thể kết hợp property-based/fuzz testing để sinh JSON với các loại string, number, null, object, array, key trùng và cấu trúc lồng nhau. Thuộc tính cần chứng minh: **mọi request được chấp nhận chỉ tạo cấu trúc truy vấn trong tập đã định nghĩa, với các giá trị được bind và điều kiện quyền không biến mất**.

## 16. Checklist review

- [ ] Có giới hạn kích thước body, thời gian xử lý, số phần tử và độ sâu JSON.
- [ ] JSON được parse thống nhất; có chính sách cho key trùng và field lạ.
- [ ] Schema kiểm tra đúng loại string/number/object/array, enum và range.
- [ ] Không nối input JSON hay output của JSON.stringify vào SQL text.
- [ ] Mọi giá trị động đi qua prepared statement/parameter binding.
- [ ] Identifier, operator, sort, join, group/aggregate chỉ lấy từ allowlist.
- [ ] JSONB key/path và JSONPath được giới hạn theo use case và authorization.
- [ ] Không truyền nguyên object filter tùy ý vào raw SQL hoặc dynamic query.
- [ ] Điều kiện tenant/owner và quyền trên từng field áp dụng trên mọi nhánh.
- [ ] Phân trang, query timeout, quyền database và giám sát tài nguyên được cấu hình.
- [ ] Stored JSON, webhook và queue consumer được kiểm tra lại tại sink.
- [ ] Có test cho chuỗi đặc biệt hợp lệ, sai kiểu, sort ngoài enum, cross-tenant và second-order injection.

## 17. Câu hỏi tự đánh giá

**Câu 1.** Request JSON parse thành công và có **Content-Type: application/json**. Điều đó có ngăn SQL injection không?

**Trả lời:** Không. JSON parser chỉ xác nhận cú pháp JSON. SQL injection xảy ra khi ứng dụng đưa dữ liệu đã parse thành SQL text thay vì bind giá trị.

**Câu 2.** API nhận tên khách hàng **O'Reilly**. Có nên cấm dấu nháy để chống injection?

**Trả lời:** Không cần. Tên có dấu nháy có thể hợp lệ. Cần kiểm tra kiểu/độ dài và dùng prepared statement để giữ nguyên ý nghĩa dữ liệu.

**Câu 3.** API truyền chuỗi **"created_at DESC"** vào parameter **ORDER BY $1**. Vì sao không thể dùng nó như một cột và hướng sắp xếp?

**Trả lời:** Parameter thông thường là giá trị, không phải SQL identifier/keyword. Phải map enum sort sang SQL fragment cố định do code sở hữu.

**Câu 4.** Hàm **JSON.stringify** đã chuyển metadata thành JSON text. Có thể nối JSON text đó vào SQL string không?

**Trả lời:** Không. JSON serialization không bảo vệ SQL grammar. Cần bind JSON text thành một giá trị, ví dụ **$1::jsonb** ở PostgreSQL.

**Câu 5.** JSONPath được bind bằng SQL parameter. Vì sao vẫn phải kiểm tra quyền và grammar của JSONPath?

**Trả lời:** Binding có thể ngăn phá cú pháp SQL, nhưng biểu thức JSONPath vẫn là một ngôn ngữ có selector và operator riêng. Nó có thể lọc thuộc tính nhạy cảm hoặc tạo công việc vượt phạm vi nghiệp vụ.

**Câu 6.** Prepared statement đã dùng đúng nhưng **OR** làm điều kiện tenant chỉ áp dụng cho một nhánh. Ứng dụng an toàn chưa?

**Trả lời:** Chưa. Đó là lỗi logic/phân quyền. Cần đặt ngoặc và test để tenant restriction áp dụng cho toàn bộ cây filter.

**Câu 7.** Saved report trong database chứa **whereSql**. Vì báo cáo được lưu bằng prepared statement, worker có thể ghép field này vào SQL không?

**Trả lời:** Không. Đây có thể là second-order SQL injection. Worker phải revalidate saved JSON và dựng query từ các lựa chọn được phép, đồng thời bind giá trị.

**Câu 8.** Vì sao **{"email":{"$ne":null}}** không nên được gọi tự động là SQL injection?

**Trả lời:** **$ne** là toán tử phổ biến trong ngôn ngữ truy vấn NoSQL. Rủi ro cụ thể phụ thuộc sink: nếu object được chuyển trực tiếp tới MongoDB filter thì đó có thể là NoSQL injection; nếu SQL text được dựng sai từ JSON thì mới là SQL injection. Phải chỉ rõ ngôn ngữ nào bị điều khiển.

## Kết luận

**SQL injection qua JSON là lỗi chuyển dữ liệu không tin cậy từ một định dạng trao đổi sang cú pháp SQL.** JSON parser và schema giúp xác định dữ liệu đúng hợp đồng; prepared statement tách giá trị khỏi SQL text; allowlist cấu trúc kiểm soát identifier, toán tử, sort và biểu thức; authorization bảo đảm truy cập đúng tenant và tài nguyên. Khi API sử dụng JSONB, JSONPath, filter động hoặc JSON đã lưu, cần kiểm tra thêm ngôn ngữ biểu thức, nguồn gốc dữ liệu và giới hạn tài nguyên tại mỗi điểm sử dụng.
