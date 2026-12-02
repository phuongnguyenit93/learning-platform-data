# Data layer validation: thiết kế lớp dữ liệu kiểm soát tính hợp lệ, quyền và injection

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **data layer validation** là gì và vì sao một request đã được kiểm tra tại controller vẫn cần một hợp đồng rõ ràng ở **domain, repository, database và read-model**.
2. Phân biệt **kiểm tra kiểu/giá trị**, **bảo toàn toàn vẹn dữ liệu**, **phân quyền**, **truy vấn tham số hóa**, **output encoding** và **giới hạn tài nguyên**; không dùng một biện pháp thay cho biện pháp khác.
3. Xác định các **trust boundaries** khi dữ liệu đi qua HTTP, GraphQL, queue, database, cache, file import, sự kiện và các service nội bộ.
4. Thiết kế **typed data contracts**, allowlist cho trường/operation, canonicalization đúng ngữ nghĩa, giới hạn độ dài và xử lý null/absent/empty.
5. Sử dụng **prepared statements, ORM/query builder an toàn** và allowlist cho các phần cấu trúc động không thể truyền qua value binding.
6. Hiểu vai trò và hạn chế của các **database constraints**: `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, data types và transaction isolation.
7. Đặt **object/tenant authorization** ở đúng chỗ; phân tích tình huống SQL query được bind hoàn toàn nhưng vẫn lộ dữ liệu sai quyền.
8. Quản lý **JSON/JSONB, dynamic filter, sort, pagination, batch update, file metadata và second-order inputs** mà không cho dữ liệu trở thành query syntax.
9. Xây dựng **unit, integration, concurrency, migration và security regression tests** cho data layer.
10. Đánh giá hệ quả vận hành: **least-privilege DB roles, RLS, error mapping, logs, schema drift, query budgets, monitoring và CI gates**.

## 1. Data layer validation là gì?

**Data layer validation** là việc xác minh và cưỡng chế các điều kiện để dữ liệu được **truy cập, truy vấn, biến đổi, lưu trữ, phát lại và công bố** đúng hợp đồng ở các thành phần xử lý dữ liệu.

Nó không chỉ là một hàm kiểm xem email có ký tự `@` hay không. Ở lớp dữ liệu, những câu hỏi cốt lõi bao gồm:

- Giá trị truyền vào repository có **kiểu, kích thước và ngữ nghĩa hợp lệ** không?
- Query có chỉ dùng **cấu trúc được ứng dụng kiểm soát** không?
- Caller có quyền đọc/sửa đúng **bản ghi và các trường** được yêu cầu không?
- Data có vi phạm **database constraints** khi ghi không?
- Dữ liệu đọc từ DB/cache/queue có còn đúng với **schema và trust contract hiện tại** không?
- Query/mutation có giới hạn **độ lớn, độ sâu, số bản ghi, latency và tần suất** không?
- Lỗi và logs có tiết lộ thông tin từ query, giá trị nhạy cảm hoặc dữ liệu tenant khác không?

Đặt các câu hỏi này vào kiến trúc giúp ngăn SQL injection, NoSQL operator injection và các dạng lạm dụng truy vấn, đồng thời hạn chế lỗi toàn vẹn và phân quyền.

**Điểm quan trọng:** Validation không thay parameterization; parameterization không thay authorization; cả hai cũng không thay database constraints.

## 2. Vì sao chỉ validation ở controller là không đủ?

Một service có thể có nhiều entrypoints:

```text
HTTP controller ──────┐
GraphQL resolver ─────┤
Queue consumer ───────┤
Cron/ETL job ─────────┼──> Domain service
Internal RPC ─────────┤        │
Admin CLI ────────────┘        ▼
                           Repository
                               │
                               ▼
                           Database
```

Nếu chỉ controller kiểm kiểu và tenant, một worker hoặc admin script có thể gọi repository với dữ liệu không hợp lệ hoặc thiếu phạm vi truy cập.

Ngoài ra:

- Validation đầu vào có thể bị bỏ qua do **code path mới**.
- Schema có thể thay đổi sau khi dữ liệu được lưu.
- Bản ghi trong DB có thể do **legacy importer** tạo với tiêu chuẩn cũ.
- Một giá trị đã hợp lệ ở lúc tạo có thể **không còn được phép** ở thời điểm đọc/thực thi.
- Dữ liệu có thể xuất phát từ webhook hoặc message queue, không hề đi qua cùng middleware.

Kiến trúc tốt đặt **validation tại những ranh giới cần thiết**, với các hợp đồng riêng. Không cần sao chép cùng một regex ở bốn tầng; cần xác định tầng nào chịu trách nhiệm cho từng invariant.

## 3. Bốn nhóm invariant không được trộn lẫn

| Nhóm | Ví dụ | Vị trí enforcement thường gặp |
| --- | --- | --- |
| **Shape/type** | `limit` là integer 1–100, `status` là enum | API, domain DTO, repository input contract |
| **Business/integrity** | Không có đơn hàng mồ côi, trạng thái hợp lệ | Domain service + DB `CHECK`/`FK`/transaction |
| **Security/authorization** | User A không sửa đơn hàng tenant B | Service/repository scope + DB role/RLS khi phù hợp |
| **Query/sink safety** | `status` là bound value; `ORDER BY` chỉ từ allowlist | Query builder/DB adapter |
| **Availability budget** | 100 IDs tối đa, tối đa 100 dòng một trang | Ingress, domain, repository, DB limits |
| **Output/visibility** | Chỉ trả field cần thiết, encode HTML ở view | Read-model/DTO và output sink |

Đây là **những lớp bổ sung cho nhau**, không phải thứ tự mà một lớp thành công khiến lớp khác không cần thiết.

Ví dụ: một `tenant_id` là UUID hợp lệ về cú pháp **không chứng minh caller được truy cập tenant đó**. Ngược lại, caller được phép xem tenant chưa chắc được phép thay tất cả fields.

## 4. Mô hình trust boundaries cho data layer

```mermaid
flowchart TD
    A["HTTP / GraphQL / queue / import"] --> B["Schema decode + bounded input"]
    B --> C["Authentication + authorization context"]
    C --> D["Domain command / query contract"]
    D --> E["Repository: allowed query shape + bound values"]
    E --> F["DB role / RLS / constraints / transaction"]
    F --> G["Database rows"]
    G --> H["Read-model mapping + field policy"]
    H --> I["API DTO / event / cache"]
    I --> J["Context-specific output encoding at consumer"]
    K["Audit / metrics / test enforcement"] -.-> D
    K -.-> E
    K -.-> F
    K -.-> H
```

Có **hai chiều**:

1. **Ghi/command path:** input được xác thực về shape, business rule, quyền, query binding, constraints và atomicity.
2. **Đọc/query path:** caller được authorize cho rows/fields, query không bị mở rộng bằng raw input, results được biến thành DTO có policy và an toàn trước consumer tiếp theo.

**DB rows không tự động trusted.** Một đoạn Markdown được lưu trong DB vẫn là untrusted text nếu về sau nó được đưa vào HTML, template engine, shell hoặc LLM tool command.

## 5. Phân chia trách nhiệm giữa các tầng

Một đề xuất kiến trúc:

| Tầng | Trách nhiệm chính | Không nên đảm nhận thay tầng khác |
| --- | --- | --- |
| **Transport/ingress** | Parse JSON, content type, request size, authn, input schema | Không tự chứng minh database authorization |
| **Domain/application service** | Business state transitions, action permission, tenant/object scope | Không nối raw SQL |
| **Repository/query builder** | Typed query interface, approved SQL structure, value binding, result limits | Không tin raw caller-supplied filter fragments |
| **Database** | Data types, NOT NULL, FK, UNIQUE, CHECK, transaction, least-privilege role/RLS | Không thay toàn bộ API policy và context encoding |
| **Read model/serializer** | Field projection, DTO validation, privacy, versioned representation | Không trả ORM entity nguyên vẹn theo mặc định |
| **Presentation/export sink** | HTML/JSON/CSV/LDAP/shell context encoding | Không dùng output escaping làm SQL injection mitigation |

Ranh giới cụ thể có thể khác theo architecture (monolith, hexagonal, microservices), nhưng **ai sở hữu invariant** phải rõ và được kiểm thử.

Nếu hai tầng cùng enforce một bất biến quan trọng, test phải bảo đảm chúng **đồng nhất**, không âm thầm tự đưa ra định nghĩa trái nhau.

## 6. Tập các câu hỏi để nhận diện validation boundary

Khi review một repository method, hỏi:

1. Ai gọi method này? Có background jobs/CLI không?
2. Input có được truyền qua typed command/query object không?
3. Những trường nào do **caller**, **authenticated principal** hay **server policy** quyết định?
4. Giá trị đã normalize/parse ở đâu và có thể thay đổi representation tiếp không?
5. Phần nào của SQL/NoSQL query được ghép từ input?
6. Sort columns, operators, table names và limit có allowlist không?
7. Query có tenant/object filtering và field-level policy không?
8. DB role có quyền gì và có bảo vệ từ một lỗi app không?
9. Kết quả có thể vượt budget, chứa secrets hoặc bị cache sai scope không?
10. Một failure có làm fallback sang query “ít filter hơn” không?
11. Có thể bị gọi lặp quá nhiều lần hoặc xây batch quá lớn không?
12. Có test nào sẽ FAIL nếu bỏ validation, binding hoặc tenant scope?

**Mục tiêu là evidence trên đường code thực**, không gán nhãn “đã validate” chỉ vì tên function `sanitize` hoặc `safeQuery`.

## 7. Type validation: không ép kiểu ngầm vô tội vạ

Một HTTP JSON value có thể là string, number, boolean, null, array hoặc object. Nếu repository kỳ vọng integer nhưng gọi `Number(input)` không theo policy, có thể có bất ngờ:

```javascript
Number("")        // 0
Number(true)      // 1
Number("  10  ")  // 10
```

Những chuyển đổi này có thể phù hợp ở một API được thiết kế rõ, nhưng **không nên diễn ra âm thầm** ở lớp dữ liệu.

Ví dụ kiểm tra page size:

```typescript
function requirePageSize(input: unknown): number {
  if (typeof input !== "number" ||
      !Number.isInteger(input) ||
      input < 1 || input > 100) {
    throw new TypeError("Invalid page size");
  }
  return input;
}
```

Nếu API cho phép nhận string từ query string, hãy parse ở **transport adapter**, kiểm canonical textual form (ví dụ chỉ digits), kiểm range, rồi chuyển thành domain type.

**Data layer nhận typed values đã được chuẩn hóa**; không nên phải đoán lại kiểu từ mọi dạng JSON representation.

## 8. Null, missing và empty là ba trạng thái khác nhau

Ví dụ một PATCH request:

```json
{
  "displayName": "",
  "phone": null
}
```

Có thể mang nghĩa:

- `displayName: ""`: chủ ý đặt tên rỗng — domain có thể từ chối.
- `phone: null`: chủ ý xóa số điện thoại — nếu field cho phép.
- Không có field `timezone`: giữ giá trị cũ.

**Không dùng default/merge bất cẩn** biến null, false hoặc 0 thành “không có input”. Trong JavaScript, `value || defaultValue` có thể biến `0`, `false` và empty string thành default.

Một contract nên phân biệt:

```typescript
type ProfilePatch = {
  displayName?: string; // absent = no change
  phone?: string | null; // null = clear
  marketingOptIn?: boolean; // false = explicit disable
};
```

Lưu ý `?` trong TypeScript **không tự là runtime validator**; phải kiểm payload thực, các trường không biết, cấu trúc nested và authorization mỗi field.

Ở SQL, `column = NULL` cũng có semantics khác `IS NULL`. Cần test riêng predicate và mutation behavior.

## 9. Data canonicalization: làm rõ ngữ nghĩa trước validation

Canonicalization có thể liên quan:

- Trim khoảng trắng ở fields được cho phép.
- Unicode NFC/NFKC theo business requirements.
- Case folding cho email/domain/identifier nếu policy quy định.
- Decode URL/HTML hoặc percent encoding khi phù hợp transport layer.
- Parse timestamp thành timezone-aware value.
- Parse monetary amount thành integer cents hoặc decimal exact.
- Chuẩn hóa path theo filesystem policy, nhưng không tự biến path thành authorized.

**Thứ tự rất quan trọng**:

```text
Transport bytes
  -> strict decoding
  -> chosen normalization policy
  -> type/length/schema validation
  -> authorization and domain rules
  -> value binding/storage
```

Sau canonicalization, phải kiểm kích thước/ký tự đối với **representation thực sự dùng**. Nếu downstream tiếp tục decode/normalize, validation trước đó có thể không còn đúng.

**Không chuẩn hóa mọi dữ liệu vô điều kiện.** Passwords, cryptographic tokens, case-sensitive IDs và text pháp lý có thể cần giữ nguyên bytes; NFKC có thể thay ý nghĩa ký tự. Canonicalization là quyết định theo **field contract**, không phải một global sanitizer.

## 10. Length: byte, code unit và grapheme

Giới hạn độ dài phải rõ đang đo gì:

- UTF-8 bytes khi dùng database field limits/network payload.
- JavaScript UTF-16 code units qua `string.length`.
- Unicode code points.
- Grapheme clusters khi business nói về ký tự người dùng nhìn thấy.
- Database `VARCHAR(n)` có thể dùng cách tính khác theo engine/collation.

Một value có thể thỏa giới hạn **số code points** nhưng chiếm nhiều bytes do Unicode. Nếu mục tiêu là bảo vệ DB/queue/API budgets, kiểm cả **serialized bytes** và các giới hạn đối với parser/engine thực tế.

Ví dụ:

```javascript
function validateDisplayName(value: unknown): string {
  if (typeof value !== "string") {
    throw new TypeError("Expected string");
  }
  const normalized = value.normalize("NFC");
  if (normalized.length < 1 || normalized.length > 120) {
    throw new RangeError("Invalid name length");
  }
  if (Buffer.byteLength(normalized, "utf8") > 480) {
    throw new RangeError("Name too large");
  }
  return normalized;
}
```

Đây là **policy minh họa**, không phải quy tắc Unicode toàn cục. Việc cấm/cho phép emoji, combining marks hoặc whitespace phải dựa trên yêu cầu nghiệp vụ.

## 11. Enum và state machines: validation mang ý nghĩa domain

Một `order.status` có thể có các giá trị `draft`, `paid`, `cancelled`, nhưng không phải mọi transition đều hợp lệ.

```text
draft -> paid
draft -> cancelled
paid  -> refunded (nếu domain hỗ trợ)
cancelled -> paid  (không được)
```

Một database `CHECK (status IN (...))` chỉ chặn các **giá trị không thuộc enum**; nó không tự chặn chuyển trạng thái sai nếu dùng `UPDATE` trực tiếp.

Nên phân tầng:

- Transport/schema: `status` là enum.
- Domain: transition được phép theo current state và principal/action.
- Repository: query update có **expected current state** để chống race.
- DB: `CHECK` đảm bảo field không nhận string không hợp lệ.
- Transaction: update atomic với optimistic locking hoặc isolation phù hợp.

**Một enum hợp lệ không tương đương một hành động được phép**. Đây cũng là lý do không coi input validation là authorization.

## 12. Parameterization: trung tâm của chống SQL injection tại data layer

Ví dụ không an toàn:

```typescript
// KHÔNG AN TOÀN: raw status tạo thành SQL source.
const sql =
  "SELECT id FROM orders WHERE status = '" +
  requestStatus + "'";
await db.query(sql);
```

Ví dụ với PostgreSQL `pg`:

```typescript
const sql =
  "SELECT id FROM orders WHERE tenant_id = $1 AND status = $2";
const rows = await db.query(sql, [trustedTenantId, validatedStatus]);
```

**Parameterization tách giá trị khỏi cú pháp**; các dấu nháy, dấu chấm phẩy hoặc SQL-looking text trong `validatedStatus` vẫn là data.

Nhưng các phần **không phải value positions** thường không thể bind:

- Column/table identifiers.
- `ASC`/`DESC` directions.
- SQL operators và raw `WHERE` fragments.
- Table partition/schema names.
- SQL function/procedure names.
- Dynamic projection expressions.

Những phần này phải được xây từ **server-owned enum-to-SQL registry**, safe identifier quoting API khi thực sự cần và authorization tương ứng. **Không cố dùng `$1` làm tên cột**.

## 13. Tránh ghép dynamic `ORDER BY` dù query có placeholders

Mẫu sai:

```typescript
// VẪN NGUY HIỂM: sortBy là SQL syntax chưa tin cậy.
const sql = 
  "SELECT id FROM orders WHERE tenant_id=$1 ORDER BY " + sortBy;
await db.query(sql, [tenantId]);
```

Mẫu tốt hơn:

```typescript
const SORT_COLUMNS = Object.freeze({
  createdAt: "created_at",
  total: "total_cents",
  id: "id",
});

const SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC",
});

function buildOrderClause(
  field: string,
  direction: string
): string {
  if (!Object.hasOwn(SORT_COLUMNS, field)) {
    throw new TypeError("Unsupported sort field");
  }
  if (!Object.hasOwn(SORT_DIRECTIONS, direction)) {
    throw new TypeError("Unsupported direction");
  }
  return "ORDER BY " +
    SORT_COLUMNS[field as keyof typeof SORT_COLUMNS] + " " +
    SORT_DIRECTIONS[direction as keyof typeof SORT_DIRECTIONS] +
    ", id ASC";
}
```

Test cần chứng minh SQL text chỉ thuộc **tập biến thể do server định nghĩa**; mọi trường `status`, `tenantId`, `limit` khác vẫn được bind.

**Cần validation và authorization trước khi chọn sort field**: một field không được phép xem cũng có thể rò thông tin qua kết quả sắp xếp nếu API cho phép sort tùy ý.

## 14. Typed repository interface: hạn chế bề mặt query structure

Một repository API hẹp:

```typescript
type OrderStatus = "draft" | "paid" | "cancelled";
type OrderSort = "createdAt" | "total" | "id";
type SortDirection = "asc" | "desc";

type ListOrdersQuery = Readonly<{
  tenantId: string; // do authorization context cung cấp
  status: OrderStatus;
  sortBy: OrderSort;
  direction: SortDirection;
  limit: number;
}>;

interface OrdersRepository {
  list(query: ListOrdersQuery): Promise<ReadonlyArray<OrderSummary>>;
}
```

So với API quá mạnh:

```typescript
// KHÔNG NÊN expose cho domain/transport code:
interface DangerousRepository {
  runRawSql(sql: string, params?: unknown[]): Promise<unknown[]>;
}
```

Ưu điểm của typed repository:

- Callers không tự chọn arbitrary SQL query fragments.
- Operation intent rõ, dễ audit/telemetry.
- Domain authorization dễ gắn vào accepted command/query type.
- Unit tests có thể assert query shape/bound params.
- Chuyển DB engine/ORM ít có nhu cầu sửa mọi controller.
- Data layer chịu trách nhiệm duy nhất cho **query structure policy**.

**TypeScript types không tự enforce runtime**. Data đi từ JSON, queue hoặc external RPC vẫn cần schema parsing và validation. Tránh nhận raw `any` rồi type cast thành `ListOrdersQuery`.

## 15. Node.js/pg: repository vừa validate, vừa bind, vừa giới hạn scope

Ví dụ `pg` với PostgreSQL:

```typescript
type OrderStatus = "draft" | "paid" | "cancelled";
type SortField = "createdAt" | "total";

const SORT_SQL = {
  createdAt: "created_at",
  total: "total_cents",
} as const;

const DIRECTIONS = {
  asc: "ASC",
  desc: "DESC",
} as const;

const VALID_STATUSES = new Set<OrderStatus>([
  "draft", "paid", "cancelled",
]);

function buildListOrdersQuery(input: {
  tenantId: string;
  status: OrderStatus;
  sortBy: SortField;
  direction: "asc" | "desc";
  limit: number;
}) {
  if (!input.tenantId) {
    throw new TypeError("Missing authorized tenant");
  }
  if (!VALID_STATUSES.has(input.status)) {
    throw new TypeError("Invalid status");
  }
  if (!Object.hasOwn(SORT_SQL, input.sortBy) ||
      !Object.hasOwn(DIRECTIONS, input.direction)) {
    throw new TypeError("Invalid sort");
  }
  if (!Number.isInteger(input.limit) ||
      input.limit < 1 || input.limit > 100) {
    throw new RangeError("Invalid limit");
  }

  const sortColumn = SORT_SQL[input.sortBy];
  const direction = DIRECTIONS[input.direction];
  const text =
    "SELECT id, status, total_cents, created_at " +
    "FROM sales.orders " +
    "WHERE tenant_id = $1 AND status = $2 " +
    "ORDER BY " + sortColumn + " " + direction +
    ", id ASC LIMIT $3";

  return {
    text,
    values: [input.tenantId, input.status, input.limit],
  };
}

async function listOrders(db: {
  query: (text: string, values: unknown[]) => Promise<{ rows: unknown[] }>;
}, input: Parameters<typeof buildListOrdersQuery>[0]) {
  const { text, values } = buildListOrdersQuery(input);
  return (await db.query(text, values)).rows;
}
```

**Hợp đồng cần bổ sung ở production:**

1. `tenantId` phải được lấy từ **authenticated/authorized context**, không tin một field có tên `trustedTenantId` do client gửi.
2. Validate UUID/ID type và length tại boundary thích hợp; có thể dùng domain value object.
3. Tách DB rows thành **typed public DTO**, không trả `unknown[]` trực tiếp ra HTTP.
4. Kiểm **owner/action/field authorization** cho những operation phức tạp hơn tenant-level.
5. Query có deadline, connection pool limits và error mapping.
6. Không log raw `values` nếu có PII.
7. Test actual driver/DB semantics trong một integration database.

**Một repository đúng SQL binding vẫn có thể sai quyền** nếu caller truyền tenant của người khác hoặc query filter thiếu một predicate cần thiết.

## 16. Domain value objects và data contracts

Một **value object** giúp hợp nhất validation có ngữ nghĩa:

```typescript
type Brand<T, N extends string> = T & { readonly __brand: N };
type TenantId = Brand<string, "TenantId">;
type OrderId = Brand<string, "OrderId">;

function parseTenantId(value: unknown): TenantId {
  if (typeof value !== "string" ||
      !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value)) {
    throw new TypeError("Invalid tenant ID");
  }
  return value.toLowerCase() as TenantId;
}

function parseOrderId(value: unknown): OrderId {
  if (typeof value !== "string" ||
      !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value)) {
    throw new TypeError("Invalid order ID");
  }
  return value.toLowerCase() as OrderId;
}
```

**Brand chỉ là compile-time signal**, không tồn tại như một security enforcement ở runtime. Mọi untrusted string phải qua parser trước khi ép thành branded type.

Đặc biệt:

- Một UUID đúng định dạng **không chứng minh object tồn tại**.
- UUID hợp lệ **không chứng minh caller có quyền**.
- Một ID dùng làm key có thể cần **canonical text form** phù hợp database lookup.
- Không dùng `parseTenantId(req.query.tenantId)` thay cho xác định active tenant từ authenticated principal.
- Nếu ID do client cung cấp là **target resource ID**, phải check ownership/action trước mutation/response.

Value object có ích vì làm sai lầm về provenance dễ nhận ra hơn khi review.

## 17. Schema validation tại API và tại repository khác nhau thế nào?

Giả sử transport schema nhận:

```json
{
  "status": "paid",
  "sortBy": "createdAt",
  "direction": "desc",
  "pageSize": 20
}
```

**API boundary** phải xử lý JSON parsing, max body bytes, unknown fields, type coercion theo documented contract và descriptive public errors.

**Repository contract** không cần biết HTTP header, nhưng vẫn bảo đảm:

- `pageSize` nằm trong budget.
- `sortBy` chỉ là approved enum.
- `tenantId` là scoped identity value.
- Không nhận raw SQL fragment hoặc arbitrary JSON filter object.
- SQL text/params thuộc accepted shapes.
- Row limit/timeout không bị bypass từ internal caller.

Tuy nhiên, **không phải lặp lại mọi regex ở mọi tầng**. Có thể xây shared validated domain type và thêm assertions ở repository về **security-critical invariants**, với tests chống bypass/unsafe casts.

**Nguyên tắc:** Validation là hợp đồng của một boundary, không phải một function “sanitize” được gọi một lần rồi quên.

## 18. ORM không thay data validation hoặc authorization

ORM có thể hỗ trợ các phương thức filter an toàn, nhưng vẫn tồn tại:

- Raw SQL APIs.
- Dynamic filter dictionaries/objects từ client.
- Include/relationship loading không lọc tenant đúng.
- Dynamic sort/project fields.
- Mass assignment khi map toàn bộ JSON vào entity.
- N+1 queries và unbounded relations.
- Soft-delete filters bị vô hiệu.
- Default scopes bị bỏ khi dùng raw query.
- Nested writes tạo/đổi relationships ngoài quyền.
- Stored procedures/triggers bên trong DB.

Một ORM query có kiểu:

```text
repository.findMany({
  where: { tenantId: authorizedTenantId, status: validatedStatus },
  take: validatedLimit
})
```

có thể an toàn về **query structure** nếu API/driver đúng contract. Nhưng giá trị `authorizedTenantId` vẫn phải đến từ authorization, và projection phải đúng field-level policy.

**Không trả toàn bộ ORM entity theo mặc định**. Một entity có thể chứa internal notes, password hashes, secret metadata hoặc quan hệ chưa được authorize.

## 19. SQLAlchemy: bind values và query bằng API có cấu trúc

Ví dụ Python/SQLAlchemy 2.x theo phong cách `select`:

```python
from sqlalchemy import select

ALLOWED_STATUSES = {"draft", "paid", "cancelled"}

def list_orders(session, tenant_id, status, limit=50):
    if not isinstance(tenant_id, str) or not tenant_id:
        raise ValueError("Invalid tenant scope")
    if status not in ALLOWED_STATUSES:
        raise ValueError("Invalid status")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Invalid limit")

    statement = (
        select(
            Order.id,
            Order.status,
            Order.total_cents,
        )
        .where(Order.tenant_id == tenant_id)
        .where(Order.status == status)
        .limit(limit)
    )
    return session.execute(statement).all()
```

Ở đây `Order` là **ORM mapped class cần định nghĩa trong dự án**, còn `session` là DB session được inject.

Những điểm test:

- `tenant_id` filter hiện diện và lấy từ caller đã authorize.
- `status` là value, không phải SQL string fragment.
- `limit` có cap.
- Query không chọn fields nhạy cảm.
- Không có alternate `text(f"...{untrusted}...")`/raw path.
- Bản ghi A/B được phân biệt bằng fixture.
- Runtime DB role có privileges phù hợp.

**Cẩn trọng:** một expression query builder vẫn có thể tạo truy vấn sai business logic. An toàn về binding không chứng minh owner/tenant policy được enforcement đúng.

## 20. Database constraints là rào cuối về tính hợp lệ dữ liệu

PostgreSQL DDL minh họa:

```sql
CREATE TABLE sales.orders (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    customer_id uuid NOT NULL,
    status text NOT NULL,
    total_cents bigint NOT NULL,
    currency char(3) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    version integer NOT NULL DEFAULT 1,

    CONSTRAINT orders_status_allowed
      CHECK (status IN ('draft', 'paid', 'cancelled')),
    CONSTRAINT orders_total_nonnegative
      CHECK (total_cents >= 0),
    CONSTRAINT orders_version_positive
      CHECK (version >= 1),

    CONSTRAINT orders_customer_fk
      FOREIGN KEY (customer_id)
      REFERENCES sales.customers(id)
);
```

Database ở đây bảo đảm:

- Không có ID/tenant/customer/status/amount rỗng theo `NOT NULL`.
- Status thuộc accepted set ở mọi writer.
- Amount không âm.
- Foreign key trỏ tới customer tồn tại.

Nhưng **không bảo đảm**:

- Caller được phép tạo/sửa đơn đó.
- Customer thuộc cùng tenant nếu FK chỉ tham chiếu `customer_id`.
- Một user được phép chuyển `cancelled → paid`.
- Data không bị lộ qua query khác.
- HTML output của `status` hay `customer_name` được escape.
- Runtime DB role không có quá nhiều quyền.

**Một schema constraint đúng không thay dataflow validation tại repository.**

## 21. Foreign key chưa chắc bảo vệ multi-tenant ownership

Một FK chỉ trên `customer_id` có thể cho phép một order tenant A tham chiếu customer tenant B nếu database không có constraint tương ứng.

Một cách thiết kế **composite foreign key**:

```sql
-- customers phải có key/constraint hỗ trợ (tenant_id, id).
ALTER TABLE sales.customers
  ADD CONSTRAINT customers_tenant_id_id_uk
  UNIQUE (tenant_id, id);

ALTER TABLE sales.orders
  ADD CONSTRAINT orders_customer_same_tenant_fk
  FOREIGN KEY (tenant_id, customer_id)
  REFERENCES sales.customers(tenant_id, id);
```

Đây là ví dụ **schema migration**, cần đánh giá dữ liệu cũ, sự tồn tại của bảng/key và downtime trước khi áp dụng.

Lợi ích: không thể tạo order trỏ tới customer khác tenant bằng **một writer** bất kỳ tuân theo constraint.

Nhưng cần giữ **application-level authorization**: một order trong cùng tenant có thể vẫn thuộc group/owner mà caller không được xem hoặc sửa.

## 22. `CHECK`, `UNIQUE`, `FK` và null semantics

Một số chi tiết khi review constraints:

- `CHECK` có thể coi biểu thức `UNKNOWN` do NULL là không vi phạm; muốn cấm NULL thì thêm `NOT NULL`.
- `UNIQUE` có semantics đối với NULL tùy database/version; không tự thay business uniqueness rule khi field nullable.
- Foreign key bảo đảm reference tồn tại, không nhất thiết đúng tenant/action nếu key không bao gồm scope.
- Collation/case/Unicode normalization có thể khiến hai values được coi là trùng/khác theo policy khác với app.
- DB enum type có migration/version tradeoffs.
- Application cần map constraint violations thành **safe domain error**, không public raw SQL/error details.

Ví dụ nếu username phải duy nhất trong tenant, có thể cân nhắc:

```sql
CREATE UNIQUE INDEX users_tenant_username_unique
ON app.users (tenant_id, username_normalized);
```

Column `username_normalized` phải được tạo bằng policy xác định, không tự hiểu rằng uppercase/lowercase của mọi ngôn ngữ cùng semantics.

**Uniqueness check tại application rồi insert chưa đủ tránh race**; database unique index là lớp bảo vệ atomic.

## 23. Kiểm business invariants dưới concurrency

Pattern rủi ro:

```text
Request A: SELECT count(*) ... = 0
Request B: SELECT count(*) ... = 0
A inserts new row
B inserts new row
=> duplicate invariant
```

Kể cả SQL queries đều parameterized, kiểm “không có duplicate” ở service **trước transaction** có thể bị đua dữ liệu.

Cần dùng database constraint/transaction strategy phù hợp:

- Unique constraint/index cho uniqueness.
- Optimistic concurrency bằng version.
- Row locking khi cần serialize update tới một object.
- Isolation level rõ cho multi-row invariants.
- Atomic compare-and-set updates.
- Idempotency keys và unique constraints để chống retry duplicates.
- Error mapping khi conflict, không coi mọi serialization failure là injection.

Ví dụ optimistic update:

```sql
UPDATE sales.orders
SET status = $1,
    version = version + 1
WHERE id = $2
  AND tenant_id = $3
  AND version = $4
RETURNING id, version, status;
```

Nếu không có row trả về, có thể là **không tồn tại/không có quyền/version conflict**; public API không nhất thiết phải tiết lộ nguyên nhân nội bộ nếu điều đó tạo user enumeration.

## 24. Authorization khác data validation như thế nào?

Một input:

```json
{
  "orderId": "a57f7241-d066-4fa2-91f3-60cdb0fca62d"
}
```

có thể là UUID hoàn toàn hợp lệ, nhưng thuộc tenant B trong khi caller thuộc A.

Kiểm data validation:

```text
orderId:
  string? UUID-shaped? reasonable length?
```

Kiểm authorization:

```text
Can principal A read/update/delete orderId in tenant B?
  -> No
```

Repository query thường có scope:

```sql
SELECT id, status, total_cents
FROM sales.orders
WHERE id = $1 AND tenant_id = $2;
```

Nhưng phải xác minh `$2` đến từ **authorized context**, không phải `req.query.tenantId` do caller tự khai. Nếu quyền theo owner/team phức tạp hơn, `tenant_id` có thể chưa đủ.

**A query that safely binds malicious-looking input is not proof of authorization.** SQL injection và BOLA/IDOR là hai nhóm lỗi cần test riêng.

## 25. PostgreSQL RLS: defense in depth, không là phép màu

Row-Level Security (RLS) có thể cưỡng chế policy ở DB cho những role phù hợp, ví dụ:

```sql
ALTER TABLE sales.orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_select
ON sales.orders
FOR SELECT
USING (
  tenant_id = NULLIF(
    current_setting('app.current_tenant_id', true),
    ''
  )::uuid
);
```

Đây là **policy sketch cho một deployment cụ thể**, không được copy thẳng vào production mà thiếu kiểm tra:

- Setting `app.current_tenant_id` được set **từ trusted authorization context** bởi server, không được client tự cấp.
- Runtime DB role, table ownership, superuser hoặc `BYPASSRLS` có thể ảnh hưởng policy; cần kiểm effective privileges.
- Với connection pooling, tenant context phải được **set/reset trong đúng transaction/connection scope**, tránh rò tenant A sang B.
- `NULLIF(...)::uuid` có thể ném lỗi nếu setting không phải UUID; validate trước, fail closed.
- `FORCE ROW LEVEL SECURITY` và policy cho `INSERT/UPDATE/DELETE` cần cân nhắc riêng.
- RLS không tự tạo field-level authorization hoặc bảo vệ việc chạy raw SQL trên bảng khác.

**Không cho request tự thực thi arbitrary `SET app.current_tenant_id`** trên một SQL endpoint. Runtime role và quyền thực thi query cần hạn chế.

## 26. Connection pooling và tenant context là ranh giới quan trọng

Một lỗi tiềm ẩn trong multi-tenant app:

```text
Request A:
  checkout DB connection #7
  set tenant A in session
  release #7 without reset

Request B:
  checkout same connection #7
  query assumes tenant B
  session retains A
```

Nếu dùng RLS dựa trên session variable, phải test:

1. Tenant context được set bởi trusted middleware/service.
2. Được bind vào **transaction/connection đang dùng**.
3. Không bị một query chạy ngoài transaction đúng context.
4. Reset/cleanup xảy ra cả khi exception.
5. Connection pool không dùng lại context sai.
6. Các background jobs cũng set authorization scope.
7. Có tests concurrency/cross-tenant và failure paths.

Một hướng thiết kế trên PostgreSQL là dùng **transaction-scoped configuration** theo API phù hợp và gắn toàn bộ operations vào một transaction trên cùng connection. Tuy nhiên, cách setting cụ thể và pooled drivers cần kiểm tài liệu/behavior thực tế.

**Chỉ vì code có `SET LOCAL` trong một hàm không chứng minh mọi query dùng đúng connection**. Integration test cần mô phỏng pool reuse và concurrent requests.

## 27. Least-privilege DB role và scoped operations

Một database credential dùng chung có quyền `SELECT, UPDATE, DELETE` mọi bảng làm tăng blast radius nếu validation/authorization lỗi.

Lớp phòng vệ:

- Tách migration/admin identity với runtime service role.
- Grants theo schema/table/operation tối thiểu.
- Views/stored functions chỉ khi semantics và owner security được review.
- RLS/partitioned access nếu phù hợp architecture.
- Không dùng `SECURITY DEFINER` functions vô điều kiện với user input.
- Kiểm database extensions/features mà role được phép gọi.
- Không fallback sang superuser khi permission denied.
- Rotate credentials, giới hạn network access và lưu secrets an toàn.

Kiểm thử phải chạy bằng **application runtime role**; một test với superuser có thể bỏ qua RLS/ACL và cho kết quả an toàn hoặc sai quyền không đại diện.

**Least privilege không sửa SQL injection**, nhưng có thể hạn chế những bảng/operations bị ảnh hưởng khi một defense khác thất bại.

## 28. Mass assignment: validation cần tách fields được sửa

Một API PATCH nhận:

```json
{
  "displayName": "An",
  "role": "admin",
  "tenantId": "another-tenant"
}
```

Anti-pattern:

```typescript
// KHÔNG AN TOÀN nếu patch trực tiếp đến ORM entity:
await userRepository.update(id, request.body);
```

Giải pháp là mapping theo **editable fields** của operation:

```typescript
type ProfilePatch = {
  displayName?: string;
  timezone?: string;
};

function parseProfilePatch(body: unknown): ProfilePatch {
  if (body === null || typeof body !== "object" ||
      Array.isArray(body)) {
    throw new TypeError("Invalid patch");
  }
  const o = body as Record<string, unknown>;
  const allowed = new Set(["displayName", "timezone"]);
  if (Object.keys(o).some(key => !allowed.has(key))) {
    throw new TypeError("Unknown field");
  }

  const result: ProfilePatch = {};
  if (Object.hasOwn(o, "displayName")) {
    if (typeof o.displayName !== "string" ||
        o.displayName.length < 1 ||
        o.displayName.length > 120) {
      throw new TypeError("Invalid displayName");
    }
    result.displayName = o.displayName;
  }
  if (Object.hasOwn(o, "timezone")) {
    if (typeof o.timezone !== "string" ||
        o.timezone.length > 80) {
      throw new TypeError("Invalid timezone");
    }
    result.timezone = o.timezone;
  }
  return result;
}
```

Tùy domain, cần validate timezone bằng **registry thực sự được hỗ trợ** (không chỉ length). Parser ví dụ không giải quyết mọi object prototype/serialization edge case; production nên dùng schema library được duy trì và kiểm runtime.

**Field allowlist không thay action/object authorization**. Caller có quyền update displayName của chính mình chưa chắc có quyền update displayName của người khác.

## 29. Read model validation: kiểm đầu ra của data layer

Phần lớn tài liệu chỉ tập trung **ghi dữ liệu**. Nhưng khi đọc:

- Legacy rows có thể có status ngoài enum mới.
- JSONB fields có thể thiếu keys hoặc kiểu sai.
- Tên người dùng lưu từ thời chưa có Unicode policy.
- Quan hệ/joins có thể tạo duplicate rows.
- ORM mapping có thể trả `null` bất ngờ.
- Một query có thể chọn thêm secrets/internal fields.
- Một field thuộc tenant khác được join nhầm.
- Cache entry cũ có schema version không còn hợp lệ.

Do đó read-model nên:

1. Định nghĩa **typed projection/DTO**.
2. Chọn các columns cần thiết, không mặc định `SELECT *`.
3. Validate cấu trúc khi crossing từ DB row/cache tới domain/public contract nếu dữ liệu có thể sai.
4. Không tự “chữa” dữ liệu sai theo cách làm mất evidence hoặc mở quyền.
5. Có migration/backfill cho legacy data.
6. Gắn explicit schema version cho các payload persisted/queued/cache khi cần.
7. Fail safely nếu dữ liệu vi phạm invariant quan trọng.
8. Kiểm object/field/tenant permissions trước xuất DTO.

**DB là nguồn dữ liệu đã lưu, không phải bằng chứng giá trị đang đúng với mọi consumer về sau.**

## 30. Tránh double-decoding/normalization drift khi đọc lại

Một input có thể được parse/normalize ở ingress rồi lưu. Khi đọc lại, một service khác có thể **giải mã thêm lần nữa**, thay đổi semantics:

```text
HTTP percent-encoded input
  -> decode once
  -> validate/normalize
  -> store value
  -> export worker decodes again
  -> value enters filename/template/URL context
```

Vấn đề không nằm ở DB constraints mà ở **khoảng cách giữa những parser**.

Kiểm soát:

- Chỉ decode khi transport protocol yêu cầu, tránh decode nhiều lần ngoài contract.
- Data model xác định field ở representation nào (raw/decoded/canonical).
- Không lưu một field có lúc URL-encoded, có lúc raw trong cùng column.
- Khi gửi vào sink khác, dùng **encoding/validation dành cho sink đó**.
- Không tin dữ liệu từ DB là safe HTML, safe shell argument hoặc safe template source.
- Test end-to-end các chuỗi có percent escapes, Unicode combining marks, dấu nháy và path separators trong trường hợp hợp lệ.

**Lưu trữ một chuỗi không làm nó an toàn trước mọi interpreter ở tương lai**. Chỉ khi dữ liệu bị đưa vào sink cụ thể mới chọn cơ chế bảo vệ đúng ngữ cảnh.

## 31. JSON/JSONB: schema-on-read vẫn cần runtime validation

Một column `jsonb` cho phép lưu dữ liệu linh hoạt nhưng không tự bảo đảm domain schema:

```sql
CREATE TABLE app.notifications (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  payload jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
```

Hai JSON values đều có thể parse hợp lệ nhưng khác ngữ nghĩa:

```json
{"kind":"invoice_paid","invoiceId":"inv-101","priority":1}
```

```json
{"kind":{"unexpected":"object"},"priority":"high","extra":[1,2,3]}
```

Data layer cần:

- Parse JSON theo **discriminated union** và `schemaVersion`.
- Reject unknown keys khi contract yêu cầu, không silent-coerce object thành string.
- Giới hạn array length, nesting depth và serialized bytes.
- Kiểm ownership của referenced IDs.
- Khi đọc, revalidate nếu có legacy/external writers.
- Không dùng raw JSON như SQL/NoSQL filter object.
- Sử dụng DB `CHECK` cho các invariant nhỏ khi phù hợp; không thay runtime parser.
- Có migration/backfill/version strategy rõ ràng.

**JSON hợp lệ về syntax không đồng nghĩa data hợp lệ về ngữ nghĩa hoặc được phép dùng làm query structure.**

## 32. JSONPath và dynamic fields: chọn cấu trúc qua allowlist

Query có field name cố định:

```sql
SELECT id
FROM app.notifications
WHERE tenant_id = $1
  AND payload ->> 'kind' = $2;
```

Nhưng khi một API cho raw JSONPath hoặc SQL expression từ client, user có thể ảnh hưởng query structure/cost.

Thiết kế thay thế:

```text
Client:
  field = "kind"
  operator = "eq"
  value = "invoice_paid"

Server registry:
  kind     -> payload ->> 'kind'
  priority -> (payload ->> 'priority')::integer

Query builder:
  only approved expression fragments
  + bound values
```

Kiểm thêm:

- Không chấp nhận raw JSONPath/column expressions.
- Không cho user chọn nested sensitive fields.
- Missing hoặc type-mismatched JSON được xử lý có chủ đích.
- Query luôn có tenant scope và result/cost limits.
- Các functions/casts phụ thuộc dialect và version.
- Không fallback bỏ predicate nếu JSON cast gây lỗi.

**JSON.stringify/JSON.parse không phải SQL parameterization**. Chúng chỉ xử lý JSON grammar, không bảo vệ việc nối input vào SQL source.

## 33. NoSQL operator injection: query object cũng là ngôn ngữ

Ví dụ MongoDB-style API:

```javascript
// KHÔNG AN TOÀN: client tự điều khiển query object.
const rows = await collection
  .find(request.body.filter)
  .toArray();
```

Một object có thể chứa operators/expressions thay vì business field values. Mẫu tốt hơn:

```javascript
const ALLOWED_STATUSES = new Set(["open", "paid", "cancelled"]);

function buildOrderFilter(input, authorizedTenantId) {
  if (!input || typeof input.status !== "string" ||
      !ALLOWED_STATUSES.has(input.status)) {
    throw new TypeError("Invalid status");
  }
  if (typeof authorizedTenantId !== "string" ||
      !authorizedTenantId) {
    throw new TypeError("Missing tenant scope");
  }
  return {
    tenantId: authorizedTenantId,
    status: input.status,
  };
}
```

Test:

- `status` là enum string, không object/array.
- Query operators được code tạo, không lấy raw from client.
- Sort/projection/aggregation pipeline thuộc allowlist.
- Tenant scope và field authorization hoạt động.
- Limit, pagination, index và query budget được enforce.
- NoSQL driver serialization và backend behavior được integration-test.

**Không tái sử dụng SQL escaping cho NoSQL**. Mục tiêu giống nhau là tách data khỏi query structure, nhưng safe API và ngữ pháp khác.

## 34. Filter DSL: đừng chấp nhận raw `WHERE`

Một API search có thể cần nhiều điều kiện. Không nhận:

```json
{"where":"status = 'paid' OR 1=1","sort":"created_at DESC"}
```

Định nghĩa typed filter DSL:

```typescript
type OrderFilter =
  | { field: "status"; op: "eq"; value: "draft" | "paid" | "cancelled" }
  | { field: "totalCents"; op: "gte"; value: number }
  | { field: "createdAt"; op: "before"; value: string };

type SearchOrders = {
  filters: ReadonlyArray<OrderFilter>;
  limit: number;
  sortBy: "createdAt" | "total";
};
```

Đối với DSL này:

1. Validate array length, field/op pairs và value types.
2. Mỗi filter tạo một **approved SQL expression** với bound values.
3. Kết hợp bằng explicit grammar (ví dụ AND); OR/NOT nếu cần có AST/depth cap.
4. Tenant/authorization predicate bao quanh **mọi** client-controlled filters.
5. Không nhận raw SQL/JSONPath fragments.
6. Giới hạn number of nodes/OR branches, result rows và query cost.
7. Có semantics test cho precedence và missing values.

**Filter DSL là một ngôn ngữ nhỏ cũng cần parser và test**, nhưng giúp giảm quyền điều khiển query grammar khi thiết kế hẹp.

## 35. Lỗi `AND`/`OR` precedence có thể leak tenant dù binding đúng

Ví dụ query sai:

```sql
SELECT id
FROM sales.orders
WHERE tenant_id = $1 AND status = $2 OR total_cents >= $3;
```

Do precedence, những rows tenant khác vẫn có thể được trả nếu thỏa `total_cents >= $3`.

Truy vấn đúng theo business intent:

```sql
SELECT id
FROM sales.orders
WHERE tenant_id = $1
  AND (status = $2 OR total_cents >= $3);
```

Tất cả giá trị đã parameterized trong **cả hai** query, nhưng chỉ một query giữ đúng scope.

Test cần có tenants A/B, những records chỉ thỏa từng OR branch và assert **không có row B**. Thêm logic OR/NOT mới phải test lại scoped visibility.

**Authorization không phải chỉ đặt `tenant_id` vào đâu đó trong query**; điều kiện scope phải chi phối toàn bộ expression.

## 36. `LIKE` wildcard là vấn đề semantics, không chỉ SQL syntax

Một query an toàn về binding:

```sql
SELECT id FROM app.people
WHERE tenant_id = $1
  AND display_name LIKE $2;
```

Nếu `$2 = "%"`, database sẽ hiểu `%` là wildcard trong `LIKE`. Input vẫn là bound data, nhưng search có thể rộng hơn business yêu cầu.

Khi cần literal substring:

```javascript
function literalLikePattern(text) {
  if (typeof text !== "string" || text.length > 100) {
    throw new TypeError("Invalid search text");
  }
  return "%" + text.replace(/[!%_]/g, ch => "!" + ch) + "%";
}

// Server-owned SQL:
// WHERE tenant_id=$1 AND display_name LIKE $2 ESCAPE '!'
```

**Hai properties độc lập:** parameter binding chống SQL syntax injection; LIKE escaping giữ literal-search semantics. Nếu business cho phép wildcard, cần resource/cost limits và authorization, không gán mọi `%` là injection.

## 37. Arrays, `IN` và batch queries cần caps

Không nối raw IDs:

```javascript
// KHÔNG AN TOÀN:
const sql = "SELECT id FROM orders WHERE id IN (" +
  request.body.ids.join(",") + ")";
```

Một cách PostgreSQL:

```sql
SELECT id, tenant_id
FROM sales.orders
WHERE tenant_id = $1
  AND id = ANY($2::uuid[]);
```

Data layer phải:

- Kiểm `ids` là array, giới hạn số phần tử (ví dụ 100).
- Mỗi ID có type/shape hợp lệ và object scope.
- Empty array trả empty/không match; không bỏ filter.
- Duplicate IDs và order semantics có chủ đích.
- Tổng rows, pagination, timeout và memory có budget.
- Nếu DB không hỗ trợ bind array, generate đủ placeholders từ số lượng item đã giới hạn rồi bind **từng value**, không ghép values thành SQL.

**List là data collection, không phải SQL source fragment**.

## 38. Dynamic projection và field-level visibility

Một request:

```json
{"fields":["id","status","total"]}
```

Không được biến raw list thành một raw `SELECT` expression. Registry:

```typescript
const PUBLIC_COLUMNS = {
  id: "id",
  status: "status",
  total: "total_cents",
  createdAt: "created_at",
} as const;

function selectColumns(fields: string[]): string[] {
  if (!Array.isArray(fields) || fields.length < 1 ||
      fields.length > 4) {
    throw new TypeError("Invalid fields");
  }

  return fields.map(field => {
    if (!Object.hasOwn(PUBLIC_COLUMNS, field)) {
      throw new TypeError("Unsupported public field");
    }
    return PUBLIC_COLUMNS[field as keyof typeof PUBLIC_COLUMNS];
  });
}
```

Registry này chỉ là ví dụ cho **một public read model**; từng principal/operation có thể có field-level authorization khác. Không dùng `SELECT *` hoặc trả ORM entity nguyên vẹn khi output có thể chứa private fields.

**Tính hợp lệ của tên field không đồng nghĩa caller được phép đọc nó**.

## 39. Pagination, sorting và query-cost budget

Một query có syntax hoàn toàn an toàn vẫn gây DoS nếu:

- Page size quá lớn hoặc deep `OFFSET`.
- Sort theo field không có index.
- Free-text search với leading wildcard.
- Aggregation trên toàn bộ tenant history.
- GraphQL resolver tạo N+1 queries.
- JSONB filter depth hoặc array IDs không giới hạn.
- Batch mutation/update quá nhiều rows.

Cần enforce:

1. Maximum page size và total rows.
2. Allowed sort fields/index strategy.
3. Cursor/keyset pagination khi phù hợp.
4. Query deadline/timeout và cancellation.
5. Max filter nodes/depth/OR branches.
6. Max batch size và per-tenant rate/concurrency.
7. Connection pool, output bytes và memory budgets.
8. Metrics phân phối latency/rows/timeouts.

**Parameterization không khiến mọi truy vấn trở nên rẻ**. Availability là một security property độc lập.

## 40. Stored procedures, views và functions cũng cần query validation

Ứng dụng có thể gọi một stored procedure bằng bound values:

```sql
CALL app.export_orders($1, $2);
```

Nhưng bên trong procedure vẫn có thể:

- Build dynamic SQL bằng string concatenation.
- Dùng `SECURITY DEFINER` hoặc database role quyền rộng.
- Tham chiếu object ngoài tenant.
- Tạo file/network side effects.
- Bỏ row limit hoặc thực hiện full-table scan.
- Đổi `search_path`/function resolution ngoài policy.
- Trả raw diagnostics/errors với dữ liệu nhạy cảm.

Với PostgreSQL PL/pgSQL, value binding trong dynamic SQL có thể dùng `EXECUTE ... USING`:

```sql
-- Chỉ minh họa một phần của function PL/pgSQL.
EXECUTE
  'SELECT id FROM sales.orders WHERE tenant_id = $1 AND status = $2'
USING trusted_tenant_id, requested_status;
```

Các identifiers/function names vẫn cần allowlist và quote đúng dialect khi dynamic. Review source của stored functions, owner/definer privileges, grants, RLS interaction và tests thực thi dưới application role.

**Một caller có parameter binding không chứng minh stored procedure bên trong không có injection hoặc access-control bug.**

## 41. Data layer kết nối LDAP, XPath, GraphQL hoặc search engine

Không phải mọi repository đều dùng SQL:

| Data backend | Query structure cần kiểm | Data handling cần thiết |
| --- | --- | --- |
| SQL | Query operators, identifiers, raw fragments | Prepared/bound values |
| MongoDB/NoSQL | Filter object/aggregation operators | Typed query builder, reject raw client operators |
| LDAP | Filter operators, attributes, base DN, scope | Assertion-value escaping theo LDAP filter grammar |
| XPath/XQuery | Expression predicates và paths | Variable binding/safe evaluator, allowlisted expressions |
| GraphQL upstream | Query document, selected fields, arguments | Static documents + typed variables, authz/cost limits |
| Search index | Query DSL, scripts, field selection | Approved query builder, result/cost quotas |
| Filesystem/object storage | Path/object key, operation | Object authorization, canonicalization + OS/storage ACL |

**Không dùng SQL escaping cho LDAP/XPath/OS command**. Tập API an toàn và grammar của từng backend khác nhau. GraphQL variables tách data khỏi query document, nhưng không thay field-level authorization hoặc complexity limits.

Kiến trúc data layer nên cho phép adapter áp **context-specific protection** mà domain không phải nhận raw query strings từ callers.

## 42. Second-order injection: dữ liệu đã lưu vẫn là dữ liệu chưa tin cậy

Một field trong database có thể được nhập từ nhiều năm trước:

```text
User supplies report title / filename / search text
  -> application stores in database
  -> scheduled worker reads
  -> sends to:
      HTML/CSV/PDF renderer
      shell tool
      LDAP/XPath search
      email template
      LLM prompt/tool action
```

Khi dữ liệu đi tới sink mới, cần cơ chế đúng với **parser tiếp theo**:

- HTML/JS/CSS: contextual output encoding.
- CSV: spreadsheet-formula policy, không chỉ CSV quoting.
- Shell: argv separation và option/path policy, không shell concatenation.
- LDAP/XPath: builder/escaping hoặc variables theo grammar.
- Template source: không compile stored user text thành privileged code.
- LLM/tool: không nâng untrusted source content thành trusted instruction.

**Database storage, JSON serialization và input validation ban đầu không tạo ra nhãn “safe for every future interpreter”.**

## 43. Event-driven systems: consumer vẫn phải validate

Một hệ thống event-driven:

```text
Order Service -> message bus -> Billing Worker -> DB
                           -> Notification Worker -> template
                           -> Analytics ETL -> warehouse
```

Event ví dụ:

```json
{
  "eventType": "OrderPaid",
  "schemaVersion": 2,
  "orderId": "123",
  "tenantId": "tenant-a",
  "totalCents": 1999
}
```

Một consumer cần kiểm:

1. Producer authenticity/integrity theo messaging architecture.
2. `eventType`/`schemaVersion` được hỗ trợ.
3. Field types, size, nullability, nested structures.
4. Tenant/source ownership, không chỉ dựa vào `tenantId` tự khai.
5. Idempotency/replay/expiry policy.
6. Authorization cho side effects theo consumer.
7. Limits cho batch, attachments, row count và output.
8. SQL/NoSQL/templating source separation.
9. Dead-letter queue/logs không giữ PII/secrets ngoài policy.
10. Schema migration khi message cũ được phát lại.

**Internal message không tự là trusted**. Producer bị bug, quyền thay đổi hoặc một replay có thể đưa payload vi phạm contract đến data sink.

## 44. Job retries, idempotency và thay đổi quyền

Một queue job có thể xử lý sau thời điểm quyền bị thu hồi:

```text
T0: User được phép export invoice 100.
T1: Job được enqueue.
T2: Quyền xem invoice 100 bị thu hồi.
T3: Worker retry job.
```

Cần định nghĩa:

- Worker có reauthorize ở T3 theo business policy không?
- Payload lưu requester/tenant/action/expiry ra sao?
- Job được phép tạo snapshot tại T1 hay phải xem quyền hiện tại?
- Idempotency key scoped theo tenant/operation không?
- Unique constraint/state machine tránh double side effects?
- Retry có bypass validation hoặc dùng elevated fallback queries?
- Cached artifacts có tự biến thành public link không?
- Job payload có legacy schema version cần validate/migrate không?

Không có một chính sách chung cho mọi sản phẩm, nhưng **phải nêu rõ quyền có hiệu lực tại thời điểm nào** và test mọi retry/cancellation path.

## 45. Cache validation: key, value và scope

Một cache có thể trả DTO trước khi chạm DB:

```text
GET /orders/100
  -> cache "order:100"
  -> cached OrderDTO
  -> API
```

Nếu cache key không tách tenant/scope, cùng key có thể dẫn đến cross-tenant data exposure dù SQL query gốc đã dùng `WHERE tenant_id = $1`.

Review:

- Cache key có scope của resource, tenant/authorization và representation version khi cần?
- Cache value có schema version và revalidation strategy?
- Có kiểm quyền trước cache hit không?
- Permissions/ownership đổi có invalidation đúng không?
- Có private fields bị serialize vào public DTO cache không?
- Negative caches/errors có leak object existence không?
- Cache miss spikes có gây DB thundering herd?
- Có tests hai tenants với IDs trùng hoặc collision scenario không?

**Query an toàn không bù được cache hit bỏ qua access-control boundary.**

## 46. Schema migrations và backward compatibility

Khi schema thay đổi:

- Thêm status enum hoặc field nullable.
- Chuyển `jsonb` sang typed table.
- Thêm multi-tenant composite FK.
- Thay ID type hoặc normalization.
- Thêm `CHECK`/`UNIQUE`/`NOT NULL`.
- Cập nhật stored procedures/views/RLS.
- Thay driver/ORM/database version.

Quy trình nên:

1. Kiểm legacy rows vi phạm target schema.
2. Backfill/migrate với rollback và provenance audit.
3. Áp chiến lược expand → migrate readers/writers → contract khi cần rolling deploy.
4. Đảm bảo HTTP, CLI, cron, ETL và queue consumers dùng hợp đồng mới.
5. Bật database constraints sau khi dữ liệu đáp ứng điều kiện.
6. Test quyền và RLS bằng runtime role.
7. Test app versions cũ/mới khi đồng thời hoạt động.
8. Không disable constraints/authorization “tạm thời” mà thiếu rollback gate.
9. Gắn schema versions cho event/cache nếu representation đổi.
10. Theo dõi DB constraint violations, rollout errors và drift.

**DDL migration hoàn tất không đồng nghĩa mọi writer/reader đã dùng đúng validation contract**.

## 47. Chặn schema drift và silent fallback

Một lỗi thường gặp:

```typescript
// KHÔNG NÊN: lỗi query filter được "sửa" bằng cách bỏ điều kiện.
try {
  return await db.query(scopedQuery, params);
} catch {
  return await db.query("SELECT * FROM orders");
}
```

Đây là một **fail-open path**: lỗi validation/schema/query làm hệ thống trả nhiều records hơn và có thể bỏ authorization.

Nguyên tắc:

- Invalid input → controlled reject, **không query rộng hơn**.
- Unknown enum → không chọn default action có quyền cao.
- Unknown schema version → dead-letter/quarantine hoặc explicit migration.
- RLS context missing → deny, không dùng admin role.
- Cache miss → chạy đúng scoped query, không raw fallback.
- DB constraint violation → map domain conflict, không tắt constraint.
- Migration errors → rollback/stop, không bypass validation vĩnh viễn.
- Unknown JSON filter key → reject, không silently ignore nếu làm thay query meaning.

**Fail-closed phải được test ở data layer**, không chỉ ở HTTP middleware.

## 48. Unit test: kiểm query shape và parameter binding

Với query builder ở mục 15, unit test nên assert cả **statement text** và **values**, không chỉ “không có SQL error”.

Ví dụ `node:test`:

```typescript
import test from "node:test";
import assert from "node:assert/strict";

test("repository query keeps status as a bound value", () => {
  const base = {
    tenantId: "tenant-a",
    sortBy: "createdAt" as const,
    direction: "desc" as const,
    limit: 25,
  };

  const a = buildListOrdersQuery({
    ...base,
    status: "draft",
  });
  const b = buildListOrdersQuery({
    ...base,
    status: "paid",
  });

  assert.equal(a.text, b.text);
  assert.match(a.text, /tenant_id = \$1/);
  assert.match(a.text, /status = \$2/);
  assert.match(a.text, /LIMIT \$3/);
  assert.deepEqual(a.values, ["tenant-a", "draft", 25]);
  assert.deepEqual(b.values, ["tenant-a", "paid", 25]);
});

test("bad sort is rejected by runtime guard", () => {
  assert.throws(
    () => buildListOrdersQuery({
      tenantId: "tenant-a",
      status: "paid",
      sortBy: "unsupported" as never,
      direction: "desc",
      limit: 25,
    }),
    TypeError
  );
});
```

**Điều unit test chứng minh:** thay đổi data value không làm thay SQL source khi các lựa chọn cấu trúc giữ nguyên. `sortBy` được phép đổi source trong **tập fixed fragments** do server định nghĩa.

**Điều unit test chưa chứng minh:** database driver chạy đúng, tenant được authorize, result fields không leak, transaction/RLS hoạt động. Cần integration và E2E tests.

## 49. Unit test: invalid input không được chạm DB

Sử dụng fake DB adapter có thể kiểm enforcement:

```typescript
import test from "node:test";
import assert from "node:assert/strict";

test("invalid limit never triggers a database call", async () => {
  let called = false;

  const fakeDb = {
    query: async () => {
      called = true;
      return { rows: [] };
    },
  };

  await assert.rejects(
    listOrders(fakeDb, {
      tenantId: "tenant-a",
      status: "paid",
      sortBy: "createdAt",
      direction: "desc",
      limit: -1,
    }),
    RangeError
  );

  assert.equal(called, false);
});
```

Mở rộng với:

- Unknown enum/status.
- Empty/missing tenant scope.
- Invalid object/array ở fields cần string.
- Quá nhiều filter nodes hoặc batch IDs.
- Unknown JSON keys.
- Unsupported projection/sort.
- Missing authorization context.

**Validation reject nên xảy ra trước resource-expensive query**. Nhưng một error `400` ở API chưa đủ chứng minh mọi internal caller cũng được bảo vệ; test repository trực tiếp.

## 50. Integration test: SQLite fixture cho nguyên tắc basic

Một ví dụ Python `sqlite3` tự chứa để học **binding + scoped results**; nếu production dùng PostgreSQL/SQL Server/MySQL, phải có suite trên DBMS tương thích.

```python
import sqlite3
import pytest


@pytest.fixture
def database():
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
          (3, 'tenant-b', 'alice'),
          (4, 'tenant-b', 'bob');
    """)
    try:
        yield conn
    finally:
        conn.close()


def find_person(conn, tenant_id, username):
    return conn.execute(
        """
        SELECT id, tenant_id, username
        FROM people
        WHERE tenant_id = ? AND username = ?
        """,
        (tenant_id, username),
    ).fetchone()


def test_literal_quote_remains_data(database):
    assert find_person(
        database, "tenant-a", "O'Reilly"
    ) == (2, "tenant-a", "O'Reilly")


def test_sql_looking_username_does_not_expand_query(database):
    assert find_person(
        database, "tenant-a", "unknown' OR 1=1 --"
    ) is None


def test_cross_tenant_results_are_scoped(database):
    assert find_person(database, "tenant-a", "bob") is None
    assert find_person(database, "tenant-b", "bob") == (
        4, "tenant-b", "bob"
    )
```

**Không suy từ SQLite test này rằng PostgreSQL RLS, `ANY($1::uuid[])` hoặc SQLAlchemy dialect hiện tại đã được kiểm**. Mục tiêu là minh họa cách thiết kế một **expected row set** với dữ liệu tổng hợp.

Test cần assert row IDs và tenant IDs, không chỉ “query chạy mà không ném exception”.

## 51. Integration test concurrency, constraints và runtime privileges

Một môi trường integration cần mô phỏng các điều kiện vượt phạm vi mock:

**Uniqueness race:**

```text
Transaction A: create username same tenant
Transaction B: create same username concurrently
Expected:
  unique constraint prevents duplicate persisted state
  one request receives conflict/controlled error
```

**Optimistic version update:**

```text
A and B read version=1
A updates with expectedVersion=1 -> one row
B updates with expectedVersion=1 -> zero rows/conflict
No lost update
```

**Foreign-key ownership:**

```text
order tenant A references customer tenant B
Expected:
  composite FK or domain+DB ownership policy rejects
```

**Runtime DB role/RLS:**

```text
app role for tenant A:
  SELECT/UPDATE only authorized tenant A rows

app role for tenant B:
  cannot see tenant A rows

admin/migration role:
  used only for schema setup, not request-path test
```

Cần test cả permission-denied, transaction rollback, connection pool reuse và error mapping. Test chạy dưới superuser không thay kiểm chứng effective privileges của runtime role.

## 52. Security test matrix cho Data layer validation

| ID | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| D01 | Input bình thường đúng schema | Accepted typed value |
| D02 | Wrong primitive type | Controlled reject |
| D03 | Nested object thay string | Không bị stringify thành expression |
| D04 | Missing field | Theo absent/null contract |
| D05 | Explicit null | Chỉ cho phép khi business rule cho |
| D06 | Empty string | Phân biệt NULL và absence |
| D07 | Integer zero/false | Không bị default sai |
| D08 | Negative/fraction/infinite numeric | Reject ngoài range/type |
| D09 | Very long string | Bytes/code units quotas |
| D10 | Unicode normalization | Contract rõ, deterministic |
| D11 | SQL-looking value | Bind như data |
| D12 | SQL template với raw fragment | Unit test/code review fail |
| D13 | Parameter count/order | Exactly matches query contract |
| D14 | Dynamic sort unknown | Reject trước DB |
| D15 | Sort direction unknown | Reject |
| D16 | Unknown table/column identifier | Không raw interpolation |
| D17 | Allowed sort choices | Chỉ approved SQL shapes |
| D18 | Query with OR branch | Tenant scope bao mọi nhánh |
| D19 | LIKE wildcard | Business semantics đúng |
| D20 | Literal LIKE search | Pattern escaping đúng dialect |
| D21 | Empty list/IN | Không fallback query rộng |
| D22 | Oversized batch | Reject/cap |
| D23 | JSONB wrong schema | Controlled reject/quarantine |
| D24 | JSONB query path từ client | Typed allowlist/params |
| D25 | NoSQL operator object | Reject as value |
| D26 | NoSQL projection/aggregation | Allowlisted structure |
| D27 | Unknown field in PATCH | Reject; no mass assignment |
| D28 | Attempt to update role/tenant | Unauthorized field unchanged |
| D29 | FK target missing | DB rejects |
| D30 | FK cross-tenant reference | Composite FK/policy rejects |
| D31 | CHECK invariant violation | DB rejects |
| D32 | UNIQUE concurrent insert | No duplicate persisted |
| D33 | State transition invalid | Domain/atomic policy denies |
| D34 | Optimistic locking conflict | No lost update |
| D35 | Tenant A reads B object ID | No row B |
| D36 | Tenant A updates B object ID | Zero mutation/denied |
| D37 | Field-level forbidden attribute | Not returned/updated |
| D38 | RLS runtime role | Policy enforced |
| D39 | Pool tenant context reuse | No scope leak |
| D40 | Missing RLS tenant setting | Deny/error |
| D41 | Stored procedure dynamic SQL | Value binding / identifier allowlist |
| D42 | DB grant denied | No admin fallback |
| D43 | DB exception/log | No raw SQL/PII leakage |
| D44 | Query deadline/timeout | Resource budget works |
| D45 | Large OFFSET/sort/filter | Cost policy |
| D46 | Cache key collision | No cross-tenant hit |
| D47 | Stale cache schema | Validate or invalidate |
| D48 | Queue old schema version | Migrate/reject per contract |
| D49 | Permission revoked after enqueue | Worker policy enforced |
| D50 | Retry duplicate job | Idempotent effects |
| D51 | Data read from old DB row | Read-model validation |
| D52 | Second-order template/HTML output | Contextual safety |
| D53 | CSV/spreadsheet export | Formula policy |
| D54 | Shell/LDAP/XPath downstream | Context-specific safe API |
| D55 | GraphQL nested filters | Depth/field/tenant authorization |
| D56 | Migration from nullable to NOT NULL | Backfill/rollout tested |
| D57 | Multiple writers | Invariants consistent |
| D58 | Driver/ORM upgrade | Query/constraint regression |
| D59 | Failure fallback | Does not broaden query |
| D60 | Cache/DB unavailable | Error mapping fail safe |
| D61 | Concurrent tenant traffic | No context race/cross-read |
| D62 | Logging/metrics cardinality | No raw user data as labels |
| D63 | Projection allowlist | No sensitive columns |
| D64 | Unauthorized export/job | No side effects/artifact |
| D65 | Schema constraint disabled | Release gate detects |
| D66 | Duplicate normalization forms | Uniqueness/identity semantics |
| D67 | Result count beyond cap | Bounded output |
| D68 | Bulk update wrong tenant | No out-of-scope mutation |
| D69 | Unknown filter field/operator | Explicit reject |
| D70 | Dependency/library update | Tests on actual DB engine |

Một unit test **chỉ kiểm binding** không thể thay các tests về **authorization, database integrity, availability và downstream output context**. Tên từng test nên phản ánh property mà nó chứng minh.

## 53. Property-based testing: invariant mạnh hơn vài chuỗi mẫu

Có thể generate nhiều values với length cap, rồi kiểm:

- Với cùng cấu trúc approved, SQL text không thay theo data.
- Values được truyền nguyên theo contract vào bound parameter list.
- Unknown fields/operators bị reject, không được silently ignored.
- IDs/schema được parse hoặc reject deterministically.
- Query luôn chứa authorized tenant scope.
- Các phép biến đổi normalization idempotent khi policy yêu cầu.
- Database rows không vượt expected scope.
- Bound result count ≤ page size.

Ví dụ pseudocode:

```typescript
forAll(arbitraryAcceptedSearchText(maxLength=100), value => {
  const query = buildSearchQuery({
    authorizedTenantId: "tenant-a",
    text: value,
    limit: 20,
  });

  assert(query.sql === APPROVED_SEARCH_SQL);
  assert(query.params[1] === value);
  assert(query.params[0] === "tenant-a");
});
```

`forAll`/`arbitraryAcceptedSearchText` là **test abstractions**, không phải API có sẵn của TypeScript. Khi dùng thư viện như fast-check, cần định nghĩa generator và shrink behavior.

**Không fuzz hàng triệu queries trên production/staging DB dùng chung**. Dùng pure unit generators cho lượng lớn cases và small bounded integration samples trên DB test riêng.

## 54. Mutation testing: test có bắt được việc mất một lớp bảo vệ?

Một mutation trong **test-only environment** giúp đo sức mạnh của security tests:

| Mutation | Test nào phải FAIL? |
| --- | --- |
| Bỏ `WHERE tenant_id = $...` | Cross-tenant read negative test |
| Đổi bound value thành SQL interpolation | Query shape/parameter test |
| Bỏ sort allowlist | Invalid sort unit test |
| Bỏ max page size | Query budget test |
| Bỏ composite FK | Cross-tenant reference DB test |
| Bỏ unique constraint | Concurrent duplicate insert test |
| Bỏ state transition guard | Invalid domain transition test |
| Bỏ RLS tenant setting | Runtime role/tenant test |
| Bỏ field projection | Sensitive DTO test |
| Bỏ retry idempotency | Duplicate side-effect test |
| Bỏ cache tenant key | Cross-tenant cache test |
| Catch DB error và query `SELECT *` | Fail-closed fallback test |

**Không áp mutation vào production database/schema**. Test phải có migration/rollback isolation và outer time/resource budget. Nếu mutation nguy hiểm vẫn PASS, test oracle còn quá yếu.

## 55. CI pipeline: enforcement nhiều tầng

Một pipeline thích hợp:

```text
Pull request
  -> lint/static scan: raw SQL and dynamic filters
  -> unit: input/data contracts + query shapes
  -> property-based bounded checks
  -> integration: actual DB schema/role/RLS/constraints
  -> concurrency/transaction tests
  -> cross-tenant authorization negative tests
  -> cache/queue/read-model schema compatibility
  -> error/log/privacy tests
  -> migrations & dependency-version checks
  -> deployment gate + monitoring
```

Điều kiện vận hành:

1. DB fixture chứa synthetic records của ít nhất hai tenants.
2. Schema được tạo từ migrations hiện hành, không tự viết một fake schema quá khác production.
3. Runtime role được dùng cho request path tests.
4. CI credentials không có quyền production.
5. Mỗi test độc lập, transaction rollback/cleanup rõ ràng.
6. Flaky tests được điều tra, không tắt assertions để pass.
7. Query time/cost limits giữ suite bounded.
8. Schema/ORM upgrades bắt buộc chạy integration regression.
9. Output/exception assertions không công bố PII/secrets.
10. Có owner chịu trách nhiệm cho các security-critical invariants.

**Một CI check green là bằng chứng trong phạm vi test đã định nghĩa**, không là lời bảo đảm mọi data sink không thể bị injection.

## 56. Monitoring: dữ liệu vận hành cần an toàn và có ích

Một event repository-level có thể ghi:

```json
{
  "event": "db.query.completed",
  "operationId": "orders.list",
  "queryShapeId": "orders-list-v3",
  "resultCategory": "success",
  "rowCount": 12,
  "durationMs": 18,
  "tenantScopePresent": true,
  "requestId": "req-a1b2"
}
```

Không nên mặc định log:

```json
{
  "rawSql": "SELECT ... literal customer email ...",
  "params": ["person@example.test", "secret-token"],
  "dbConnectionString": "credentials",
  "fullRow": {"privateNote": "internal"}
}
```

Những signals hữu ích:

- Validation rejects theo operation/category.
- Unexpected query shape hoặc raw query paths.
- Constraint violations, invalid UUID/casts, serialization conflicts.
- RLS/permission denials và missing tenant context.
- Row count/latency p95/p99, timeouts, query budget violations.
- Cache hit/miss, invalidation và cross-tenant anomaly.
- Queue schema-version rejects, dead-letter growth.
- Migration failures và application/database version drift.
- Error rate spikes sau ORM/DB upgrade.
- Cost/rate anomalies theo service/tenant tier.

**Không dùng raw user values làm metric labels**. Monitoring giúp triage, nhưng hard policy phải ngăn query sai/ngoài quyền **ngay ở đường thực thi**.

## 57. Case study: SaaS bán hàng có data layer bị vượt quyền

Một nền tảng SaaS cho nhiều cửa hàng lưu đơn hàng trong cùng PostgreSQL database. API cho phép list/search orders theo trạng thái, khoảng giá và sắp xếp.

### 57.1. Thiết kế ban đầu

Controller nhận:

```http
GET /api/orders?tenantId=store-a&status=paid
               &sort=created_at&limit=10000
Authorization: Bearer [valid-token]
```

Repository:

```javascript
// KHÔNG AN TOÀN: nhiều lỗi độc lập.
async function searchOrders(db, query) {
  const sql =
    "SELECT * FROM orders WHERE tenant_id = '" +
    query.tenantId +
    "' AND (status = '" + query.status + "') " +
    "ORDER BY " + query.sort +
    " LIMIT " + query.limit;

  return (await db.query(sql)).rows;
}
```

Các điểm yếu:

1. `tenantId`, `status`, `sort` và `limit` đều được nối thành SQL source.
2. `tenantId` là claim từ client thay vì trusted authorization context.
3. Dynamic sort/limit không có allowlist/range policy.
4. `SELECT *` trả tất cả columns, kể cả internal fields.
5. Không có query time/result size budgets.
6. Repository không có typed contract, background caller có thể bỏ qua controller validation.
7. Database role có thể đọc mọi tenant.
8. Cache key có thể chỉ dựa vào filter text mà không phân quyền.
9. Errors có thể lộ raw SQL.
10. Không có tests với tenant A/B và dữ liệu near-boundary.

**Một bản vá chỉ escape dấu nháy** không giải quyết toàn bộ các yếu điểm này.

### 57.2. Thiết kế dữ liệu và quyền

Kiến trúc mới:

```text
HTTP/GraphQL/queue
  -> parse trusted schema, reject unknown keys
  -> authenticate principal and choose allowed tenant context
  -> authorize operation + field/row access
  -> typed ListOrdersQuery
  -> bounded filter AST + sort enum
  -> repository builds approved SQL + bound values
  -> PostgreSQL role/RLS/constraints/transaction
  -> scoped rows -> approved public OrderDTO
  -> cache key includes tenant + representation version
  -> serializer / output context-specific encoding
```

Đối với query đơn giản:

```sql
SELECT id, status, total_cents, created_at
FROM sales.orders
WHERE tenant_id = $1
  AND status = $2
ORDER BY created_at DESC, id ASC
LIMIT $3;
```

`$1` là tenant đã authorize; `$2` status đã parse; `$3` bounded limit. Các filter phức tạp khác phải giữ scope tương tự.

### 57.3. Constraints và ownership

Database có thể dùng:

- `NOT NULL` và `CHECK` cho status/amount.
- `UNIQUE(tenant_id, external_order_id)` nếu business yêu cầu.
- Composite FK đảm bảo customer/order cùng tenant.
- Transactional updates kiểm expected version.
- Runtime app role theo least privilege.
- RLS nếu architecture phù hợp và tenant context an toàn.

**Không chuyển object authorization hoàn toàn cho database** nếu quyền phụ thuộc role, team, ownership, contract expiry hoặc field-specific policy chỉ domain service biết.

### 57.4. Những test buộc phải có

**Unit:**

- SQL text không đổi khi đổi status value.
- Không raw sort/limit ngoài approved syntax.
- Invalid enum/limit reject trước DB.
- Tenant context không thể bị request body ghi đè.
- Mỗi update có allowed field set.

**Integration:**

- Input giống SQL syntax được xử lý như một bound value ở free-text field thực sự chấp nhận text.
- Tenant A không thấy row B ngay cả khi filter dùng OR.
- Database constraints chặn invalid state/reference.
- Concurrent updates không tạo lost update/duplicate.
- RLS/runtime role/pool context đúng scope.
- No accidental `SELECT *`/private column leakage.

**E2E/async:**

- Cache hit tôn trọng tenant scope.
- Queued export revalidates quyền trước khi tạo artifact.
- Error và logs không xuất raw query/params.
- Pagination/result count dưới budget.
- Retry không làm side effects trùng.

### 57.5. Acceptance criteria

Chỉ xem kiến trúc đã được cải thiện khi:

1. Không có đường caller-controlled SQL source trong operation.
2. Typed repository contracts có runtime validation/allowlists.
3. Scope được xác định từ trusted principal và enforced trong query/DB policy.
4. Constraints bảo vệ bất biến dữ liệu ở mọi writers.
5. Read DTO giới hạn đúng fields và tenant.
6. Cache, jobs và exporters không bypass quyền.
7. CI regression tests bao phủ các properties riêng.
8. Migration/rollout không làm thay đổi data layer contract âm thầm.

## 58. Case study thứ hai: import dữ liệu từ webhook đến JSONB

Một webhook bên thứ ba gửi dữ liệu cấu hình notification:

```json
{
  "eventType": "notification.rule.changed",
  "tenantId": "tenant-a",
  "rule": {
    "field": "status",
    "operator": "eq",
    "value": "paid"
  }
}
```

Nếu consumer lưu nguyên `rule` vào JSONB rồi một report worker chuyển toàn bộ object thành MongoDB filter/SQL JSONPath, đó là **second-order query structure injection**.

Thiết kế tốt:

1. Xác minh webhook signature/transport authenticity theo provider contract.
2. Kiểm event version và object schema.
3. Xác minh tenant/resource mapping thay vì tin raw `tenantId`.
4. Parse rule vào **typed, bounded DSL**; field/operator allowlist.
5. Lưu **normalized domain representation**, không raw executable expression.
6. Khi đọc lại, revalidate/migrate schema version.
7. Khi build query, tạo structure từ server-owned AST và bind value.
8. Chặn những query vượt size/depth/row/time budgets.
9. Cẩn trọng với logs/dead-letter queues chứa data ngoài hợp đồng.
10. Có tests khi webhook đã bị replay và khi worker cập nhật phiên bản.

**Quan trọng:** Webhook signature chứng minh nguồn gửi theo cơ chế đã thiết lập, không chứng minh payload có dữ liệu hợp lệ, được authorize cho mọi operation hoặc an toàn làm query grammar.

## 59. Runbook khi data layer validation thất bại

**Bước 1 — Xác định triệu chứng.** Có SQL/NoSQL query shape lạ, constraint violation, RLS deny, cross-tenant result, timeout, legacy payload lỗi hay output dữ liệu sai?

**Bước 2 — Khoanh vùng path.** HTTP, GraphQL resolver, queue worker, cron job, ETL, internal RPC, cache hoặc migration script?

**Bước 3 — Trace source.** Input xuất phát từ đâu, đã parse/normalize thế nào, có được lưu từ trước không?

**Bước 4 — Kiểm contract.** Runtime type, enum, field allowlist, null semantics, length/cost bounds có đúng không?

**Bước 5 — Kiểm query builder.** Có raw SQL/NoSQL fragments, dynamic identifiers/operators, OR precedence hoặc unsafe ORM/raw paths không?

**Bước 6 — Kiểm quyền.** Tenant/object/field/action scope, app DB role, RLS, connection context và cache keys.

**Bước 7 — Xem DB state.** Rows/transactions/mutations có vi phạm `CHECK`/`FK`/`UNIQUE`, tạo duplicate, mất dữ liệu hoặc side effect ngoài scope không?

**Bước 8 — Đánh giá exposure.** Dữ liệu đã thực sự rời service qua API/cache/export/notifications chưa? Không khẳng định leak chỉ từ SQL syntax error.

**Bước 9 — Giảm thiểu.** Disable unsafe filter/operation, áp allowlist, tăng quyền kiểm soát scope và limit, rollback code path nguy hiểm nếu cần. Không đơn giản nâng DB role để “fix permission error”.

**Bước 10 — Khắc phục root cause.** Typed DTO/query DSL, value binding, constraints, RLS/runtime roles, transaction policy, safe read-model và output context.

**Bước 11 — Regression tests.** Fixture tenant A/B, status transitions, concurrency, migration, queue, cache và error privacy.

**Bước 12 — Rollout và theo dõi.** Constraint violation rate, unexpected query shapes, latency, denied access, job errors, ownership và migration state.

**Bước 13 — Bảo toàn bằng chứng.** Ghi request/operation IDs, sanitized query-shape IDs, schema version, timeline và corrective action; không đưa SQL chứa PII/secrets vào ticket công khai.

Nếu có bằng chứng lộ dữ liệu hoặc truy cập trái phép, kích hoạt quy trình incident response của tổ chức. **Không khai thác thử trên production để đo tác động**.

## 60. Những ngộ nhận phổ biến

| Ngộ nhận | Sự thật |
| --- | --- |
| “Controller đã validate thì repository không cần kiểm” | Internal caller/queue/cron có thể bypass |
| “Data layer validation = một regex kiểm format” | Còn query shape, integrity, authorization, cost và output |
| “DB `CHECK` bảo vệ khỏi SQL injection” | Query construction vẫn phải parameterize |
| “Parameterized SQL đảm bảo tenant isolation” | Query scope và authorization là properties độc lập |
| “UUID đúng format chứng minh có quyền” | UUID chỉ là syntax/identity candidate |
| “TypeScript interface runtime validate JSON” | TypeScript types bị xóa khi chạy |
| “ORM tự động ngăn mọi SQL injection” | Raw queries/dynamic fragments có thể unsafe |
| “Mọi field từ DB đều trusted” | Legacy/untrusted/second-order data vẫn cần sink-specific protection |
| “JSON.parse làm NoSQL filter an toàn” | Raw object có thể chứa query operators |
| “`SELECT *` không nguy hiểm nếu table được auth” | Field-level privacy và schema drift |
| “Cho client tùy ý sort là harmless” | Identifier, sensitive field/cost policy |
| “`AND tenant_id = $1` có ở đâu cũng đủ” | OR precedence có thể bypass toàn bộ scope |
| “Value bound trong LIKE thì `%` là literal” | LIKE wildcard semantics vẫn hoạt động |
| “Foreign key đến customer đảm bảo cùng tenant” | Cần scoped FK hoặc domain rule |
| “Unique check trước insert là tránh trùng” | Race cần DB unique constraint/transaction |
| “`CHECK (x > 0)` tự cấm NULL” | CHECK/NULL semantics tùy predicate, dùng NOT NULL |
| “DB RLS luôn áp lên superuser/table owner” | Effective role và bypass rules phải kiểm |
| “Pool tự reset mọi tenant context” | Scope/reset cần explicit design và test |
| “Cache result không cần kiểm quyền nữa” | Cache key và authorization still matter |
| “Queue event nội bộ luôn trusted” | Producer bug/replay/legacy version vẫn có thể sai |
| “Retry chỉ tăng reliability, không ảnh hưởng security” | Duplicate side effects/permission revocation |
| “Schema migration thành công nghĩa mọi consumer đã đổi” | Rolling deploy/ETL/queue có thể còn bản cũ |
| “Query chạy thành công tức query an toàn” | Có thể trả quá nhiều rows hoặc sai quyền |
| “Error chứa SQL chỉ là lỗi debug” | Query text/params có thể lộ PII/secrets |
| “Một test SQL injection PASS nghĩa data layer an toàn” | Còn integrity, authz, concurrency, cache, DoS |
| “Escaping ở database đủ cho HTML/CSV/shell output” | Mỗi output sink có grammar riêng |
| “Validation càng lặp nhiều tầng càng chắc” | Lặp sai hoặc không đồng nhất có thể tạo bypass/drift |
| “Database role admin giúp giảm lỗi” | Overprivilege tăng blast radius |
| “Một metric query-shape bình thường chứng minh an toàn” | Normal shape vẫn có thể sai authz/fields |

## 61. Checklist kiến trúc Data layer validation

1. Mọi data entrypoint (API, queue, jobs, imports, RPC) đã được inventory chưa?
2. Có **typed transport schema** với runtime parsing và unknown-field policy không?
3. Có phân biệt missing/null/empty/false/zero theo business semantics không?
4. Có normalize/parse theo field-specific contract, không global sanitizer tùy tiện không?
5. Length limits có tính representation thực, kể cả UTF-8 bytes và Unicode không?
6. Domain commands/queries có value objects/approved enums không?
7. Authorization context có đến từ principal đã xác minh, không raw client tenant claim không?
8. Có object/action/field authorization độc lập data validation không?
9. Repository có API hẹp thay vì raw query strings không?
10. Query values có bound qua correct DB driver API không?
11. Dynamic identifiers/sort/direction/operators có server allowlists không?
12. Có test OR/NOT precedence và tenant scope trên toàn filter tree không?
13. LIKE/regex/full-text semantics có đúng business policy không?
14. Có max filters/nodes/depth/OR branches/ID list/page size không?
15. NoSQL query objects có do server tạo thay vì client cung cấp raw không?
16. JSONB schema/version và runtime validators có rõ không?
17. Database `NOT NULL`/`CHECK`/`UNIQUE`/`FOREIGN KEY` có bảo vệ invariant thiết yếu không?
18. Composite FK/uniqueness có xét tenant identity khi cần không?
19. Business state transitions có atomic/concurrency-safe enforcement không?
20. Có idempotency strategy cho retries/jobs/mutations không?
21. Runtime DB roles có least privilege so với migration/admin không?
22. RLS nếu dùng có test dưới effective app role và ownership/bypass rules không?
23. DB connection pooling có bảo vệ tenant context lifetime/reset không?
24. Stored procedures/views/functions có dynamic SQL/authz review không?
25. Data từ DB/cache/queue có schema/provenance/revalidation khi đọc không?
26. Read model có explicit projection và field-level policy không?
27. Cache keys/TTL/invalidation có tách tenant/representation/permission scope không?
28. Scheduled jobs có reauthorize theo lifecycle policy khi chạy lại không?
29. Second-order output sinks có contextual encoder/safe API riêng không?
30. Có chặn **fail-open fallback** khi validation/query/schema/permission lỗi không?
31. Có resource budgets cho query time, result rows, bytes và concurrency không?
32. Có query-cost/index strategy cho maximum accepted filter không?
33. Có unit tests kiểm SQL text + bound parameters + invalid reject không?
34. Có integration tests trên DBMS/driver/schema production-compatible không?
35. Có fixtures tenant A/B, negative authz và field privacy tests không?
36. Có concurrency/transaction/constraint tests không?
37. Có tests bằng runtime DB role, RLS/pool reuse không?
38. Có queue/cache/migration backward compatibility tests không?
39. Có property/mutation tests phát hiện bỏ binding, tenant filter hoặc constraints không?
40. Có test error/log/APM không công bố raw params/PII/connection secrets không?
41. Có monitoring query-shape/cost/constraint denials với bounded labels không?
42. Có CI gates khi ORM/DB/schema/permission thay đổi không?
43. Có owner cho từng invariant và schema migration/rollout policy không?
44. Có tài liệu hóa unsupported legacy cases và remediation không?
45. Security findings có phân biệt SQLi, BOLA, integrity, DoS và output injection không?

## 62. Bài thực hành tự đánh giá

Một service có logic:

```javascript
async function updateOrder(req, db) {
  const sql =
    "UPDATE orders SET status = '" + req.body.status +
    "' WHERE id = '" + req.params.id + "'";

  return db.query(sql);
}
```

Yêu cầu:

1. Chỉ ra ranh giới nguồn/sink và các điểm có thể SQL injection.
2. Tại sao chỉ kiểm `id` là UUID chưa chứng minh caller có quyền update?
3. Nếu `status` là một enum hợp lệ, có cần business transition rule không?
4. Viết SQL dùng bound values với `WHERE tenant_id`, `id` và optimistic version.
5. Đề xuất database constraints cho status, version và tenant/customer reference.
6. Nêu cách xử lý case `UPDATE` trả zero rows.
7. Đề xuất API DTO và query contract hạn chế mass assignment.
8. Nêu một concurrency test để tránh lost update.
9. Nêu hai negative tests về tenant/field permissions.
10. Nếu request được enqueue và xử lý sau khi quyền bị thu hồi, policy nào phải được định nghĩa?
11. Nếu data read result được đưa vào CSV/HTML, còn cơ chế bảo vệ gì?
12. Nêu ba tín hiệu monitoring giúp phát hiện data layer drift.

Gợi ý thiết kế:

```sql
UPDATE sales.orders
SET status = $1,
    version = version + 1
WHERE id = $2
  AND tenant_id = $3
  AND version = $4
RETURNING id, status, version;
```

- Values `$1..$4` được bind.
- `$3` đến từ trusted, authorized tenant context.
- Transition `draft → paid` phải được domain kiểm tra theo current state và caller action, chống TOCTOU bằng update condition/transaction phù hợp.
- `0 rows` có thể là not found, forbidden hoặc version conflict; error response cần tránh tiết lộ object existence ngoài quyền.
- DB `CHECK`/composite FK/`UNIQUE` và permissions là lớp cuối, không thay API/domain.
- Test A/B và concurrent update; đừng chỉ assert HTTP 200.
- CSV/HTML output cần context-specific handling dù dữ liệu đã được lưu an toàn.

## 63. Ghi nhớ

**Data layer validation** là một phần của **kiến trúc bảo vệ dữ liệu**: dữ liệu chưa tin cậy phải được parse theo hợp đồng, query structure không do caller tùy ý viết, mutations tuân business rules, database constraints giữ invariants, và mọi truy cập/đầu ra phải đúng quyền.

Một pipeline tham khảo:

```text
Untrusted HTTP / GraphQL / queue / stored data
  -> strict schema + normalization + size limits
  -> authenticated identity + authorized tenant/object/action
  -> typed domain command/query with business invariants
  -> repository approved query AST/SQL shapes
  -> bound values; safe identifiers/operators
  -> DB role/RLS + constraints + atomic transaction
  -> scoped rows + validated read DTO / cache policy
  -> sink-specific HTML/CSV/JSON/LDAP/shell protections
  -> safe telemetry, regression and incident response
```

**Sáu điều không được đánh đồng:**

1. **Input validation** trả lời dữ liệu có đúng loại/ngữ nghĩa được chấp nhận hay không.
2. **Parameterization/typed query construction** ngăn input thành SQL/NoSQL query syntax.
3. **Authorization** quyết định caller được thực hiện action với object/field/tenant nào.
4. **Database constraints/transactions** giữ tính toàn vẹn và atomicity giữa nhiều writers.
5. **Resource budgets** tránh một query hợp lệ gây quá tải tài nguyên.
6. **Output-context security** bảo vệ khi persisted data trở thành HTML, CSV, template, shell hoặc interpreter khác.

**Một UUID hợp lệ không tự cho quyền; một SQL query được bind đúng không tự an toàn về tenant; và một row đã được lưu hợp lệ không tự an toàn cho mọi output sink.** Kết hợp typed contracts, approved query shapes, least privilege, scoped authorization, DB invariants và kiểm thử đa tầng để xây dựng data layer chống injection theo ngữ cảnh và bền vững khi kiến trúc thay đổi.











