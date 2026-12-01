# Typed query builder: Dựng truy vấn NoSQL có kiểu để phòng chống injection

## 1. Typed query builder là gì?

**Typed query builder** là cách chuyển những yêu cầu nghiệp vụ đã được kiểm tra thành cấu trúc truy vấn NoSQL **do ứng dụng kiểm soát**. Thay vì chuyển nguyên một object/filter/pipeline từ phía client vào database, ứng dụng chỉ nhận những lựa chọn có kiểu và ngữ nghĩa được công bố, sau đó tự quyết định field, toán tử, kết hợp điều kiện, cách sắp xếp và những bước thực thi.

Trong MongoDB, truy vấn thường là một **document BSON** hoặc object JavaScript:

```javascript
// Toán tử truy vấn và tên field đều được lập trình viên khai báo.
const filter = {
  status: "open",
  priority: { $gte: 3 }
};

const tickets = await collection.find(filter).toArray();
```

Với truy vấn này, `$gte` có nghĩa “lớn hơn hoặc bằng”. Nó là **toán tử được database diễn giải**, không phải một phần của chuỗi dữ liệu hiển thị.

Nếu client chỉ cần chọn `status=open`, API không nên cho phép họ thay giá trị trạng thái thành một object như sau:

```json
{
  "status": { "$ne": "closed" }
}
```

Object `{"$ne":"closed"}` có ý nghĩa “khác closed” khi được đưa vào vị trí filter mà MongoDB diễn giải như toán tử. Nếu ứng dụng định tìm **chính xác** trạng thái `open` nhưng chấp nhận object này, client đã ảnh hưởng đến **ngữ nghĩa câu truy vấn** ngoài hợp đồng API.

Bài thuộc chương **NoSQL injection** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Phạm vi module là ngăn dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi trong SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, kết hợp parameterization, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Với NoSQL, trọng tâm ở đây là **ranh giới giữa dữ liệu đầu vào và ngôn ngữ truy vấn dưới dạng object**.

### Mục tiêu học tập

1. Phân biệt **giá trị**, **tên field**, **query operator**, **sort**, **projection**, **update operator** và **aggregation stage**.
2. Nhận diện operator injection khi một scalar do API mong đợi bị thay bằng object mang cấu trúc truy vấn.
3. Hiểu vì sao TypeScript types, BSON serialization và generic của driver **không thay thế runtime validation**.
4. Viết validator nhận dữ liệu `unknown` và builder chỉ sử dụng các enum/giá trị đã được kiểm tra.
5. Áp dụng allowlist cho field, operator, pipeline, projection và update; đồng thời kiểm soát quyền, chi phí truy vấn và second-order injection.
6. Thiết kế unit test và integration test xác minh dữ liệu không thể quyết định cấu trúc ngoài ý định.

## 2. NoSQL injection có thể xảy ra dù không ghép chuỗi SQL

Một mẫu code dễ mắc lỗi:

```javascript
// RỦI RO: req.body.status có thể là string, object hoặc array.
const tickets = await collection
  .find({ status: req.body.status })
  .toArray();
```

Với body:

```json
{"status": "open"}
```

ứng dụng có thể truy vấn đúng mong đợi. Nhưng nếu body là:

```json
{"status": {"$ne": "closed"}}
```

thì `status` không còn là một chuỗi scalar. Với API query document của MongoDB, object này có thể trở thành điều kiện toán tử. Không cần dấu nháy đơn, dấu chấm phẩy hay lệnh SQL để chứng minh dữ liệu đã bị nâng thành **cấu trúc truy vấn**.

Một mẫu khác nguy hiểm hơn:

```javascript
// RỦI RO: cho client quyết định toàn bộ filter.
const tickets = await collection.find(req.body.filter).toArray();
```

Lúc này client có thể điều khiển tên field, điều kiện logic, toán tử, phép kết hợp, và thậm chí khối lượng công việc. Việc object được serialize thành BSON đúng cách không làm cho cấu trúc này trở thành chính sách truy vấn do ứng dụng cho phép.

### Những vị trí có thể bị điều khiển

| Vị trí | Ví dụ do code quản lý | Khi client được chọn tùy ý |
| --- | --- | --- |
| Giá trị field | `status: "open"` | Object selector thay thế scalar |
| Toán tử | `$eq`, `$gte`, `$in` | Thay đổi phép so sánh, mở rộng phạm vi |
| Kết hợp điều kiện | `$and`, `$or` | Thay đổi logic nghiệp vụ |
| Tên field | `priority`, `createdAt` | Truy vấn theo field ngoài chính sách |
| Sort | `createdAt: -1` | Thay field/kiểu sắp xếp, ảnh hưởng kết quả/chi phí |
| Projection | Chọn field trả về | Trả dữ liệu nội bộ không được phép |
| Update document | `$set` với key cố định | Thực thi update operator/field ngoài ý định |
| Aggregation pipeline | `$match`, `$group`, `$lookup` | Thực hiện những stage không được thiết kế |

**Không có một cú pháp chung cho tất cả cơ sở dữ liệu NoSQL.** MongoDB, Elasticsearch/OpenSearch, Couchbase, các document database và search DSL khác có parser và API riêng. Bài dùng **MongoDB và TypeScript** làm ví dụ chính, nhưng nguyên tắc chung là không trao quyền viết cú pháp truy vấn cho những đầu vào không đáng tin cậy.

## 3. Typed không có nghĩa đã được validate

TypeScript có thể khai báo:

```typescript
type TicketStatus = "open" | "pending" | "closed";

function searchByStatus(status: TicketStatus) {
  // Trình biên dịch biết những giá trị mong muốn.
}
```

Nhưng dữ liệu nhận từ HTTP, JSON, webhook hoặc database cũ đến tại **runtime**. Type annotations bị loại bỏ khi TypeScript được biên dịch thành JavaScript; chúng không tự kiểm tra request.

```typescript
type TicketStatus = "open" | "pending" | "closed";

// Sai: phép ép kiểu chỉ thay đổi cách compiler nhìn biến.
const status = req.body.status as TicketStatus;
const filter = { status };
```

Nếu `req.body.status` là `{"$ne":"closed"}` thì phép `as TicketStatus` không chuyển object thành string. Tương tự, generic `Filter<Ticket>` trong MongoDB driver giúp mô tả truy vấn, nhưng **bản thân kiểu đó có cho phép các toán tử MongoDB hợp lệ**. An toàn đến từ **ai là người quyết định toán tử**, không chỉ từ việc object có kiểu TypeScript.

Kiến trúc cần hai ranh giới:

1. **Runtime schema validation:** nhận `unknown`, kiểm tra loại object, key được phép, kiểu và giới hạn giá trị.
2. **Typed query builder:** nhận DTO đã validate, rồi dựng object filter/sort/update từ hằng số và các nhánh code server.

```mermaid
flowchart TD
    A["Input HTTP/JSON/webhook: unknown"] --> B["Parse đúng giao thức"]
    B --> C{"Runtime validation"}
    C -->|"Sai loại/key/giới hạn"| D["Từ chối có kiểm soát"]
    C -->|"Hợp lệ"| E["DTO có kiểu"]
    F["Danh tính và phạm vi quyền được xác thực"] --> G["Typed query builder phía server"]
    E --> G
    G --> H["Filter, sort, projection cố định"]
    H --> I["MongoDB driver"]
    I --> J["Chỉ trả dữ liệu được phép"]
```

**Bất biến quan trọng:** handler không được validate `parsed` rồi chuyển lại `req.body` hoặc bản JSON gốc vào database. Tất cả những bước sau phải sử dụng **chính đối tượng đã được xác minh**.

## 4. Hợp đồng API: nhận lựa chọn nghiệp vụ, không nhận MongoDB syntax

Giả sử API tìm kiếm ticket nhận JSON:

```json
{
  "status": "open",
  "minPriority": 3,
  "sortBy": "created",
  "direction": "desc",
  "limit": 20
}
```

Hợp đồng giả định:

| Trường | Kiểu | Quy tắc nghiệp vụ |
| --- | --- | --- |
| `status` | String tùy chọn | `open`, `pending` hoặc `closed` |
| `minPriority` | Number tùy chọn | Số nguyên 1 đến 5 |
| `sortBy` | String tùy chọn | `created` hoặc `priority` |
| `direction` | String tùy chọn | `asc` hoặc `desc` |
| `limit` | Number tùy chọn | Số nguyên 1 đến 50 |
| `tenantId` | Không nhận từ payload | Lấy từ context xác thực |
| `ownerId` | Không nhận từ payload | Chính sách quyền do server quyết định |

API không cho client gửi `filter`, `$or`, `$where`, `pipeline`, `projection` hay `sortExpression` như một ngôn ngữ truy vấn chung. Nếu sản phẩm cần bộ lọc linh hoạt, hãy thiết kế **một ngôn ngữ con** với danh sách field/operator/kiểu và giới hạn rõ ràng.

Dữ liệu đã được parse đúng dạng JSON vẫn phải kiểm tra về **ý nghĩa nghiệp vụ**. Ví dụ `minPriority=999` là number nhưng không phù hợp miền ưu tiên. Việc giới hạn `limit` giảm chi phí trả kết quả, nhưng không tự khiến mọi query có chi phí thấp.

## 5. Ví dụ TypeScript: định nghĩa kiểu và runtime validator

### 5.1. Các kiểu nội bộ

```typescript
import { Collection, Filter, ObjectId, Sort } from "mongodb";

type TicketStatus = "open" | "pending" | "closed";
type SortKey = "created" | "priority";
type SortDirection = "asc" | "desc";

interface Ticket {
  _id: ObjectId;
  tenantId: ObjectId;
  ownerId: ObjectId;
  title: string;
  status: TicketStatus;
  priority: number;
  createdAt: Date;
}

interface TicketSearch {
  status?: TicketStatus;
  minPriority?: number;
  sortBy: SortKey;
  direction: SortDirection;
  limit: number;
}

interface TrustedActor {
  tenantId: ObjectId;
  userId: ObjectId;
}
```

`TrustedActor` chỉ được tạo từ **danh tính/tenant đã được server xác thực**. Không cast `req.body` thành `TrustedActor` hoặc cho client tự chọn `userId`/`tenantId`. Nếu sản phẩm có phân quyền theo nhóm/ACL, context phải mang thông tin có thẩm quyền tương ứng.

### 5.2. Parse dữ liệu không tin cậy từ `unknown`

```typescript
const SEARCH_FIELDS = new Set([
  "status",
  "minPriority",
  "sortBy",
  "direction",
  "limit"
]);

function parseTicketSearch(input: unknown): TicketSearch {
  if (
    typeof input !== "object" ||
    input === null ||
    Array.isArray(input)
  ) {
    throw new Error("Search body must be a JSON object");
  }

  const raw = input as Record<string, unknown>;

  for (const key of Object.keys(raw)) {
    if (!SEARCH_FIELDS.has(key)) {
      throw new Error("Unsupported search field");
    }
  }

  const status = raw.status;
  if (
    status !== undefined &&
    status !== "open" &&
    status !== "pending" &&
    status !== "closed"
  ) {
    throw new Error("Unsupported status");
  }

  const minPriority = raw.minPriority;
  if (
    minPriority !== undefined &&
    (
      typeof minPriority !== "number" ||
      !Number.isInteger(minPriority) ||
      minPriority < 1 ||
      minPriority > 5
    )
  ) {
    throw new Error("Invalid minPriority");
  }

  const sortBy = raw.sortBy === undefined ? "created" : raw.sortBy;
  if (sortBy !== "created" && sortBy !== "priority") {
    throw new Error("Unsupported sortBy");
  }

  const direction =
    raw.direction === undefined ? "desc" : raw.direction;
  if (direction !== "asc" && direction !== "desc") {
    throw new Error("Unsupported direction");
  }

  const limit = raw.limit === undefined ? 20 : raw.limit;
  if (
    typeof limit !== "number" ||
    !Number.isSafeInteger(limit) ||
    limit < 1 ||
    limit > 50
  ) {
    throw new Error("Invalid limit");
  }

  return { status, minPriority, sortBy, direction, limit };
}
```

Đây là một **validator thực sự chạy ở runtime** cho JSON object. Những trường quan trọng:

- `status` chỉ là scalar string nằm trong enum, không được là object `{"$ne":"closed"}`, array, `null` hay number.
- `minPriority` là số nguyên 1–5, không có ép kiểu chuỗi `"3"` thành số.
- `sortBy` và `direction` là những lựa chọn **nghiệp vụ**, chưa phải tên MongoDB field hoặc sort expression.
- `limit` có mức tối đa; giá trị vô hạn, số thập phân, chuỗi hay quá lớn bị từ chối.
- Unknown keys bị từ chối, kể cả key có tên là operator, `ownerId`, `tenantId` hoặc những field không được API công bố.
- Hàm **tạo object mới**; không trả lại nguyên `raw` và không dùng spread để đưa key của client vào query.

Nếu dùng thư viện Zod/Joi/JSON Schema validator thay cho logic thủ công, hãy cấu hình **unknown key handling, coercion, kiểu, null, giới hạn, độ sâu** rõ ràng. Chỉ viết TypeScript interface mà không áp dụng schema tại runtime thì chưa đủ.

### 5.3. Lưu ý về HTTP query string

Ví dụ trên giả định input là body JSON đã được parser chuẩn chuyển thành object JavaScript. Trong URL:

```text
GET /tickets?minPriority=3&limit=20
```

giá trị ban đầu thường là string `"3"` và `"20"`. Nếu nhận query parameters, cần một **adapter riêng** parse chuỗi số nghiêm ngặt, kiểm tra số lượng tham số, rồi tạo DTO. Không dùng `Boolean("false")` hoặc coercion lỏng khiến giá trị mang nghĩa khác với hợp đồng.

## 6. Typed query builder: operator chỉ được chọn bởi server

Sau khi validator trả `TicketSearch`, code không cần đọc request gốc:

```typescript
function buildTicketQuery(
  criteria: TicketSearch,
  actor: TrustedActor
): { filter: Filter<Ticket>; sort: Sort; limit: number } {
  const filter: Filter<Ticket> = {
    tenantId: actor.tenantId,
    ownerId: actor.userId
  };

  if (criteria.status !== undefined) {
    filter.status = criteria.status;
  }

  if (criteria.minPriority !== undefined) {
    // Toán tử do server tạo; dữ liệu đã được kiểm tra kiểu.
    filter.priority = { $gte: criteria.minPriority };
  }

  const field =
    criteria.sortBy === "created" ? "createdAt" : "priority";
  const dir: 1 | -1 = criteria.direction === "asc" ? 1 : -1;
  const sort: Sort = { [field]: dir, _id: dir };

  return { filter, sort, limit: criteria.limit };
}
```

**Tại sao builder này an toàn hơn trước operator injection?**

1. `tenantId` và `ownerId` đến từ principal đáng tin, không từ client.
2. `status` là một chuỗi đã validate; object operator không có đường đi vào `filter.status`.
3. `$gte` được viết **cố định trong code** cho một tính năng nghiệp vụ có chủ đích.
4. `sortBy` chỉ map sang `createdAt` hoặc `priority`, không được nhập tên field bất kỳ.
5. `direction` chỉ map sang số `1` hoặc `-1`.
6. `_id` là tiêu chí phụ để thứ tự ổn định khi nhiều document có cùng giá trị sort.

Đây là một thiết kế **owner-only read** minh họa. Nếu ứng dụng cho nhóm/cộng tác viên cùng đọc ticket, phải thay điều kiện quyền bằng ACL/policy đúng nghiệp vụ. Cùng tenant **chưa chắc** đủ quyền đọc mọi ticket.

### 6.1. Thực thi truy vấn và trả DTO tối thiểu

```typescript
async function searchTickets(
  collection: Collection<Ticket>,
  rawInput: unknown,
  actor: TrustedActor
) {
  const criteria = parseTicketSearch(rawInput);
  const query = buildTicketQuery(criteria, actor);

  const rows = await collection
    .find(query.filter, {
      projection: {
        title: 1,
        status: 1,
        priority: 1,
        createdAt: 1
      }
    })
    .sort(query.sort)
    .limit(query.limit)
    .toArray();

  return rows.map((row) => ({
    id: row._id.toHexString(),
    title: row.title,
    status: row.status,
    priority: row.priority,
    createdAt: row.createdAt.toISOString()
  }));
}
```

Projection và bước map phản hồi giúp tránh đưa `ownerId`/`tenantId` và trường nội bộ không cần thiết vào JSON trả về. Nhưng nếu `priority` hay một field khác là dữ liệu hạn quyền, ứng dụng vẫn cần **field-level authorization**.

Không nên hiểu generic `Collection<Ticket>` hoặc `Filter<Ticket>` như một runtime firewall. Yếu tố quyết định là **nguồn của các field và operator** và việc input được kiểm tra trước khi tạo query.

### 6.2. Mẫu sai và mẫu đúng ở ranh giới dữ liệu

```typescript
// SAI: ép kiểu từ request không phải runtime validation.
const criteria = req.body as TicketSearch;
const query = buildTicketQuery(criteria, actor);

// ĐÚNG HƯỚNG: xác minh input trước khi chuyển sang builder.
const validated = parseTicketSearch(req.body);
const safeQuery = buildTicketQuery(validated, actor);
```

Với dịch vụ thật, handler nên chuyển lỗi validation thành `400` hoặc `422` theo quy ước API, không để stack trace hay query nhạy cảm rơi vào response.

## 7. Không dùng spread hoặc deep merge đối với query từ client

Một thiết kế ngắn gọn nhưng dễ làm mất ranh giới:

```typescript
// RỦI RO: bất kỳ key nào trong filter do client gửi đều được nhập vào query.
const filter = {
  tenantId: actor.tenantId,
  ...req.body.filter
};
```

Nếu việc spread diễn ra sau `tenantId`, client có thể ghi đè key trùng. Đổi thứ tự spread giúp tránh một dạng ghi đè, **nhưng vẫn cho phép key và toán tử khác đi vào query**:

```typescript
// Vẫn sai về thiết kế nếu req.body chưa được kiểm tra.
const filter = {
  ...req.body,
  tenantId: actor.tenantId
};
```

Hãy xây **object mới chỉ với những field server chấp thuận**, như `buildTicketQuery`. Không dùng một hàm `sanitizeMongoObject` tự viết để sửa tùy tiện các key rồi coi cả object đáng tin; việc xóa một vài ký tự có thể làm đổi ý nghĩa và không giới hạn mọi cấu trúc hợp lệ của engine.

### 7.1. Liên hệ với prototype pollution

Các key đặc biệt như `__proto__`, `constructor` và `prototype` có thể nguy hiểm trong một số utility **merge object** không an toàn của JavaScript. Đó là nhóm lỗi **prototype pollution**, khác với NoSQL operator injection nhưng có thể cùng xuất hiện khi ứng dụng tin cấu trúc object từ client.

Nguyên tắc giảm cả hai nguy cơ: validate danh sách key; tránh deep merge object không tin cậy vào query/configuration/authorization context; tạo object dữ liệu nội bộ mới từ những field cụ thể.

## 8. Khi API cần lựa chọn operator: thiết kế ngôn ngữ con có kiểu

Một dashboard có thể cho người dùng chọn lọc `priority >= 3`. Client nên gửi ý định nghiệp vụ:

```json
{
  "field": "priority",
  "operator": "gte",
  "value": 3
}
```

Không nên cho người dùng gửi thẳng cấu trúc MongoDB hay biểu thức không giới hạn:

```json
{
  "field": "priority",
  "operator": "$gte",
  "value": { "$ne": 1 }
}
```

Một builder cố định:

```typescript
type PriorityOperator = "eq" | "gte" | "lte";

interface PriorityRule {
  field: "priority";
  operator: PriorityOperator;
  value: number;
}

function buildPriorityFilter(rule: PriorityRule): Filter<Ticket> {
  if (rule.field !== "priority") {
    throw new Error("Unsupported filter field");
  }
  if (
    typeof rule.value !== "number" ||
    !Number.isInteger(rule.value) ||
    rule.value < 1 ||
    rule.value > 5
  ) {
    throw new Error("Invalid priority");
  }

  switch (rule.operator) {
    case "eq":
      return { priority: { $eq: rule.value } };
    case "gte":
      return { priority: { $gte: rule.value } };
    case "lte":
      return { priority: { $lte: rule.value } };
    default:
      throw new Error("Unsupported operator");
  }
}
```

**Quan trọng:** `PriorityRule` là kiểu **nội bộ**. Nếu rule đến từ HTTP, phải có **runtime validator riêng** kiểm tra `field`, `operator`, `value` trước khi gọi builder; không dùng `req.body as PriorityRule`.

Bất kỳ operator mới nào cũng cần được xét theo: mục đích nghiệp vụ, kiểu hợp lệ, quyền đọc các field liên quan, độ dài/danh sách/độ sâu, chỉ mục và ngân sách truy vấn.

### 8.1. Bộ lọc nhiều trạng thái

Nếu sản phẩm cần điều kiện “trạng thái thuộc một trong ba giá trị”, code có thể tạo `$in`:

```typescript
function statusesFilter(statuses: TicketStatus[]): Filter<Ticket> {
  if (
    statuses.length < 1 ||
    statuses.length > 3 ||
    !statuses.every(
      (s) => s === "open" || s === "pending" || s === "closed"
    )
  ) {
    throw new Error("Invalid status list");
  }

  return { status: { $in: statuses } };
}
```

Hàm vẫn giả định `statuses` đã được parse thành array ở ranh giới API. Nó bổ sung kiểm tra ngữ nghĩa trước khi tạo query. Không để client tự gửi một cây `$and`/`$or` tùy ý, đặc biệt là những cây có độ sâu hoặc số nhánh không kiểm soát.

## 9. Aggregation pipeline là một chương trình xử lý dữ liệu

MongoDB aggregation pipeline nhận nhiều stage, chẳng hạn:

```javascript
const pipeline = [
  { $match: { tenantId: trustedTenantId, ownerId: trustedUserId } },
  { $group: { _id: "$status", count: { $sum: 1 } } },
  { $sort: { _id: 1 } }
];

const counts = await collection.aggregate(pipeline).toArray();
```

Đây là **cấu trúc điều khiển xử lý**, không phải dữ liệu hiển thị. Không nhận nguyên pipeline từ request:

```javascript
// RỦI RO: client có thể tự đặt nhiều stage hoặc expression.
const rows = await collection.aggregate(req.body.pipeline).toArray();
```

Tùy quyền database và những stage được hỗ trợ, pipeline không kiểm soát có thể mở rộng phạm vi dữ liệu, tạo thao tác tốn tài nguyên hoặc sử dụng những collection ngoài dự kiến. **Không mặc định rằng thêm một `$match` ở đầu có thể làm an toàn mọi stage mà client cung cấp sau đó.**

### 9.1. Builder với stage cố định

```typescript
import { Document } from "mongodb";

function buildStatusCountPipeline(
  actor: TrustedActor,
  criteria: TicketSearch
): Document[] {
  const { filter } = buildTicketQuery(criteria, actor);

  return [
    { $match: filter },
    { $group: { _id: "$status", count: { $sum: 1 } } },
    {
      $project: {
        _id: 0,
        status: "$_id",
        count: 1
      }
    },
    { $sort: { status: 1 } }
  ];
}
```

Các stage và field đều do code quyết định. Nếu cho chọn loại thống kê, server nên map enum `countByStatus` hoặc `countByPriority` thành **những pipeline đã được kiểm tra trước**.

Với stage liên quan collection khác như `$lookup`, phải đánh giá quyền đối với **cả dữ liệu được join**. Chỉ lọc tenant ở collection nguồn chưa đủ nếu pipeline có thể đưa dữ liệu nhạy cảm từ nguồn khác vào kết quả.

## 10. Sort và projection cũng cần allowlist

### 10.1. Sắp xếp theo field đã định nghĩa

```javascript
// RỦI RO: trường và chiều sort do client tự xây.
collection.find(filter).sort(req.body.sort);
```

Thay bằng enum `sortBy`/`direction` rồi map sang MongoDB sort:

```typescript
const field =
  criteria.sortBy === "created" ? "createdAt" : "priority";
const direction: 1 | -1 =
  criteria.direction === "asc" ? 1 : -1;
const sort: Sort = { [field]: direction, _id: direction };
```

Tiêu chí phụ `_id` làm thứ tự xác định hơn khi nhiều document có cùng giá trị sort. Với cursor pagination, điều kiện cursor phải nhất quán với **field, chiều, collation và filter**. Không cho phép client gửi nguyên biểu thức sort phức tạp chỉ vì giao diện có nhiều lựa chọn.

### 10.2. Projection và trường nhạy cảm

```javascript
// Không nên nhận tùy ý những field được trả về.
collection.find(filter, { projection: req.body.projection });
```

Nếu cần `view=summary` hoặc `view=detail`, có thể khai báo:

```typescript
const SUMMARY_PROJECTION = {
  title: 1,
  status: 1,
  createdAt: 1
} as const;

const DETAIL_PROJECTION = {
  title: 1,
  status: 1,
  priority: 1,
  createdAt: 1
} as const;

function selectProjection(
  view: "summary" | "detail",
  canSeeDetail: boolean
) {
  if (view === "summary") return SUMMARY_PROJECTION;
  if (view === "detail" && canSeeDetail) return DETAIL_PROJECTION;
  throw new Error("View not authorized");
}
```

`view` phải đi qua runtime validation; `canSeeDetail` phải dựa trên **chính sách server**, không lấy từ payload. Cho phép một field theo allowlist kỹ thuật không tự đồng nghĩa người dùng được xem dữ liệu field đó.

## 11. Update builder: client chỉ gửi giá trị, không gửi update operator

Một mẫu lỗi:

```javascript
// RỦI RO: client quyết định operator/field cần cập nhật.
await collection.updateOne(
  { _id: requestedId },
  req.body.update
);
```

Nếu tính năng chỉ cho đổi tiêu đề, API nên nhận:

```json
{"title": "Tiêu đề mới"}
```

và ứng dụng tự tạo `$set`, không nhận cấu trúc update tùy ý:

```typescript
function parseObjectId(input: unknown): ObjectId {
  if (
    typeof input !== "string" ||
    !/^[0-9a-fA-F]{24}$/.test(input)
  ) {
    throw new Error("Invalid document ID");
  }
  return new ObjectId(input);
}

function parseTitle(input: unknown): string {
  if (
    typeof input !== "string" ||
    input.trim().length === 0 ||
    Array.from(input).length > 100
  ) {
    throw new Error("Invalid title");
  }
  return input;
}

async function renameMyTicket(
  collection: Collection<Ticket>,
  rawId: unknown,
  rawTitle: unknown,
  actor: TrustedActor
) {
  const id = parseObjectId(rawId);
  const title = parseTitle(rawTitle);

  return collection.updateOne(
    {
      _id: id,
      tenantId: actor.tenantId,
      ownerId: actor.userId
    },
    { $set: { title } }
  );
}
```

Kết quả:
- ID và title là **giá trị đã kiểm tra**; ID 24 ký tự hex không mặc nhiên là bằng chứng quyền.
- `$set` và key `title` là **cú pháp cố định trong code**.
- Filter ghi bị giới hạn bởi `tenantId`/`ownerId` từ danh tính đã xác thực.
- Ứng dụng kiểm tra `matchedCount` và xử lý lỗi theo chính sách; nếu có quyền theo nhóm/ACL phải áp dụng logic phù hợp.
- Với state transition hoặc dữ liệu thay đổi đồng thời, cần điều kiện trạng thái/giao dịch để tránh cập nhật trên giả định đã cũ.

Nếu cho đổi field lồng nhau, không nên nhận tùy ý chuỗi `profile.somePath` từ client. Map những lựa chọn nghiệp vụ như `displayName` sang đường dẫn cố định `profile.displayName`; kiểm tra **quyền cập nhật từng field** và kiểu dữ liệu riêng cho field đó.

## 12. Regex, điều kiện phức tạp và availability

Một ứng dụng tìm kiếm có thể để user cung cấp regex:

```javascript
// Không nên nhận mọi regex tự do nếu chức năng chỉ cần tìm chuỗi.
const regex = new RegExp(req.body.pattern);
const rows = await collection.find({ title: { $regex: regex } }).toArray();
```

Ngay cả khi không có operator injection theo nghĩa chèn thêm key MongoDB, regex do client quyết định vẫn có thể tạo **ngữ nghĩa tìm kiếm khác** hoặc tiêu hao tài nguyên. Regex phức tạp, lượng dữ liệu lớn, thiếu chỉ mục và truy vấn có wildcard rộng có thể tác động tới availability.

Nếu chỉ cần tìm văn bản:
1. Ưu tiên tìm kiếm theo trường/chỉ mục và API phù hợp với chức năng.
2. Nếu phải dùng regex, kiểm tra độ dài, escape các metacharacter khi muốn **literal substring**, hạn chế độ phức tạp và đo query plan.
3. Đặt giới hạn số bản ghi, thời gian truy vấn và quota cho chủ thể.
4. Không coi escaping metacharacter là **authorization** hoặc bảo đảm hiệu năng.

Các trường hợp như tìm kiếm không phân biệt hoa/thường, collation theo ngôn ngữ và Unicode cần được xác định rõ theo engine. Không tự lower-case mọi input rồi cho rằng đó là cách chặn NoSQL injection.

## 13. Parser và canonicalization: hai lớp phải hiểu cùng dữ liệu

### 13.1. URL parser có thể tạo object

Một số middleware query-string có thể diễn giải key có dấu ngoặc thành cấu trúc lồng nhau:

```text
?status[$ne]=closed
```

Đây là ví dụ về **nguy cơ sai lệch shape**. Không phải mọi framework tự chuyển URL trên thành một MongoDB operator object: hành vi phụ thuộc parser thực tế và cấu hình. Vì vậy phải kiểm tra **dữ liệu mà handler thực sự nhận được** trước khi đưa vào builder.

### 13.2. Trường lặp, null và kiểu ngầm

```text
?status=open&status=closed
```

Một framework có thể lấy giá trị đầu, cuối hoặc mảng. Nếu validator kiểm tra một biểu diễn còn consumer dùng biểu diễn khác, ranh giới bị suy yếu. Với trường đơn, hãy **từ chối tham số lặp**, hoặc công bố và áp dụng một quy tắc rõ ràng.

Phân biệt **thiếu field**, `null`, chuỗi rỗng, mảng, object và giá trị sai kiểu. Với JSON, `minPriority:3` và `minPriority:"3"` không giống nhau; nếu API cho phép chuyển đổi kiểu, việc đó phải là **bước parse tường minh**.

### 13.3. Không validate một lần rồi dùng input thô

Ví dụ anti-pattern:

```typescript
const validated = parseTicketSearch(req.body);

// SAI: bỏ kết quả đã kiểm tra, chuyển nguyên payload vào driver.
const rows = await collection.find(req.body).toArray();
```

Hãy truyền `validated` sang builder. Tránh tự decode lại query parameter, deep-merge input lưu trữ vào filter hoặc normalize sau validation mà không kiểm tra lại. **Dữ liệu từ database cũng không tự biến thành cấu trúc truy vấn đáng tin cậy.**

## 14. Authorization và quyền database là lớp phòng thủ riêng

Một filter không có operator injection vẫn có thể đọc dữ liệu trái phép nếu thiếu kiểm tra quyền:

```typescript
// ID được parse an toàn nhưng không có kiểm tra owner/tenant.
const rows = await collection.find({
  _id: parseObjectId(req.params.id)
}).toArray();
```

Một chính sách owner-only minh họa:

```typescript
const rows = await collection.find({
  _id: parseObjectId(req.params.id),
  tenantId: actor.tenantId,
  ownerId: actor.userId
}).toArray();
```

Đây là **authorization cấp đối tượng**. Nếu người dùng được chia sẻ quyền trên ticket, cần kiểm tra ACL hoặc nhóm đúng thiết kế, không giới hạn cứng theo owner khi nghiệp vụ cho phép người khác đọc. Các nguyên tắc cần giữ:

- `tenantId`, `ownerId` và role **không được tin từ request** chỉ vì chúng đúng kiểu.
- Quyền `read`, `update`, `delete`, `export` có thể khác nhau.
- Quyền xem ticket không tự cấp quyền xem mọi trường nội bộ.
- Không trả toàn bộ document rồi chỉ ẩn field nhạy cảm ở frontend.
- Tài khoản database runtime cần **least privilege**, không có quyền quản trị hoặc truy cập collection không liên quan.
- Cập nhật phải cưỡng chế quyền/trạng thái tại điểm ghi, xem xét transaction hoặc cập nhật có điều kiện.

**Schema validation, typed builder và database authorization là ba biện pháp riêng**. Một test loại bỏ object `$ne` không chứng minh API có quyền đọc mọi ticket mà query có thể trả về.

## 15. So sánh với SQL parameterization và các injection sink khác

Với SQL, driver thường tách giá trị qua parameter binding:

```python
cursor.execute(
    "SELECT id FROM tickets WHERE status = %s",
    (status,)
)
```

Trong MongoDB, driver nhận **object query** nên một object nằm ở vị trí giá trị có thể đồng thời là **cấu trúc toán tử**. `collection.find({status:value})` không tự bảo đảm `value` là string nếu ứng dụng không kiểm tra runtime.

Typed query builder có **cùng mục tiêu kiến trúc** với parameterized SQL: giữ cấu trúc do ứng dụng kiểm soát và dữ liệu ở vai trò giá trị. Nhưng không được khẳng định chúng có cơ chế bảo đảm giống hệt placeholder SQL.

| Ngữ cảnh | Rủi ro nếu dữ liệu thành cú pháp | Phòng vệ theo ngữ cảnh |
| --- | --- | --- |
| **MongoDB/NoSQL** | Object, operator, pipeline hoặc update ngoài hợp đồng | Runtime schema, typed builder, allowlist |
| **SQL** | Dữ liệu ghép vào câu SQL | Prepared statement cho giá trị, allowlist identifier |
| **OS command** | Chuỗi dữ liệu thành command/shell syntax | Executable cố định, argument array, quyền tối thiểu |
| **LDAP/XPath** | Dữ liệu trở thành biểu thức/filter | Escape/binding đúng cú pháp đích |
| **Template** | Data bị parse như template source | Template cố định, variable binding |
| **XSS/HTML** | Data bị parse thành HTML/JS | Output encoding, DOM API an toàn, sanitizer phù hợp |
| **Prompt injection** | Nội dung ngoài trở thành chỉ thị có thẩm quyền | Phân cấp độ tin cậy, tool authorization bằng code |

Nếu kết quả MongoDB được đưa vào HTML, template, command hoặc workflow LLM, cần tiếp tục bảo vệ tại **sink tiếp theo**. Việc dữ liệu đi qua BSON serialization không khiến nó trở thành HTML an toàn hay chỉ thị đáng tin cậy.

## 16. Kiểm thử typed query builder

### 16.1. Ma trận test

| Tình huống | Kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| `status="open"` | Enum string | Chấp nhận |
| `status={"$ne":"closed"}` | Operator-like object | Từ chối runtime |
| `status=["open"]` | Array thay scalar | Từ chối |
| `status=null` | Null khác thiếu | Từ chối theo hợp đồng |
| JSON có key `$or` | Unknown key/operator | Từ chối |
| JSON có `tenantId` hoặc `ownerId` | Client tự khai phạm vi | Từ chối |
| `minPriority=3` dạng number | Giá trị hợp lệ | Tạo điều kiện `$gte` do server sở hữu |
| `minPriority="3"` dạng string | Không ép kiểu ngầm | Từ chối |
| `minPriority=0` hoặc `6` | Giới hạn 1–5 | Từ chối |
| `sortBy="priority"` | Field allowlist | Chỉ sắp theo `priority` |
| `sortBy="$where"` | Field ngoài allowlist | Từ chối |
| `direction="desc"` | Chiều sort | Dùng `-1` |
| `limit=0` hoặc `100000` | Miền kết quả | Từ chối |
| Query string lặp `status` | Parser consistency | Từ chối hoặc xử lý theo hợp đồng |
| Danh sách `$in` quá dài | Độ phức tạp | Từ chối trước khi query |
| Title chứa dấu `$` như văn bản | Update builder | Lưu giá trị literal qua `$set` cố định |
| User A đọc ticket của B | Object-level authorization | Không trả ticket trái phép |
| View yêu cầu field nội bộ | Field-level authorization | Không trả field không được phép |
| Input đã lưu có operator-like object | Second-order injection | Validate lại, không dùng trực tiếp làm query |
| Regex hoặc pipeline quá phức tạp | Availability | Bị giới hạn theo chính sách |

### 16.2. Ví dụ unit test với Node.js

Giả sử `parseTicketSearch` và `buildTicketQuery` được export từ module triển khai:

```typescript
import test from "node:test";
import assert from "node:assert/strict";
import { ObjectId } from "mongodb";
import {
  parseTicketSearch,
  buildTicketQuery
} from "./ticket-query.js";

test("parses a valid query", () => {
  const parsed = parseTicketSearch({
    status: "open",
    minPriority: 3,
    sortBy: "created",
    direction: "desc",
    limit: 10
  });

  assert.equal(parsed.status, "open");
  assert.equal(parsed.minPriority, 3);
  assert.equal(parsed.limit, 10);
});

test("rejects operator-like and unknown values", () => {
  const badInputs: unknown[] = [
    { status: { $ne: "closed" } },
    { status: ["open"] },
    { status: null },
    { $or: [{ status: "open" }] },
    { tenantId: "another-tenant" },
    { minPriority: "3" },
    { sortBy: "$where" },
    { direction: "desc,extra" },
    { limit: 100000 }
  ];

  for (const input of badInputs) {
    assert.throws(() => parseTicketSearch(input));
  }
});

test("builds only approved fields and operators", () => {
  const actor = {
    tenantId: new ObjectId("507f1f77bcf86cd799439011"),
    userId: new ObjectId("507f191e810c19729de860ea")
  };
  const parsed = parseTicketSearch({
    status: "open",
    sortBy: "created",
    direction: "desc"
  });

  const query = buildTicketQuery(parsed, actor);
  assert.deepEqual(query.filter.tenantId, actor.tenantId);
  assert.deepEqual(query.filter.ownerId, actor.userId);
  assert.equal(query.filter.status, "open");
  assert.deepEqual(query.sort, { createdAt: -1, _id: -1 });
  assert.equal(query.limit, 20);
});
```

Đây là test **logic validation và builder**, chưa phải test MongoDB. Dự án thật cần cấu hình Node/TypeScript/driver và đường import phù hợp. Không nên coi `as TicketSearch` hoặc mock thành công là bằng chứng rằng endpoint đã kiểm tra dữ liệu mạng.

### 16.3. Integration test với MongoDB

Tạo document **giả lập**, gồm ticket của hai tenant, nhiều owner, trạng thái và mức ưu tiên. Kiểm tra rằng:

1. `{"status":{"$ne":"closed"}}` bị từ chối **trước khi** driver nhận filter.
2. Truy vấn hợp lệ `minPriority=3` chỉ dùng `$gte` do server tạo và trả đúng bản ghi.
3. Sort theo `createdAt` hoặc `priority`, kèm `_id`, có thứ tự dự kiến.
4. Một người không thể đọc hoặc sửa ticket ngoài tenant/owner/ACL.
5. Projection và response DTO không lộ field nội bộ.
6. Update chỉ dùng `$set` với key đã định nghĩa, không chấp nhận update document từ client.
7. Aggregation chỉ có những stage được server khai báo.
8. Truy vấn có giới hạn số kết quả, timeout và hiệu năng phù hợp trên dữ liệu test.

Có thể dùng spy/mock để quan sát **filter được truyền vào driver** và test với database thật để kiểm tra **ngữ nghĩa BSON/operator**. Một unit test chỉ kiểm tra lời gọi hàm không đủ chứng minh toàn bộ ranh giới injection và authorization.

### 16.4. Fuzz và property-based testing

Các trường hợp nên sinh tự động: object và array lồng nhau; key `$`, `.__proto__` hoặc dấu chấm; số cực lớn; null/boolean; chuỗi rất dài; danh sách nhiều phần tử; unknown key; khác biệt giữa JSON body và URL query parser.

Bất biến cần chứng minh: **parser hoặc từ chối input, hoặc tạo DTO có kiểu/giới hạn hợp lệ; builder không sinh field/operator/stage nằm ngoài tập server quy định**. Giới hạn tài nguyên của bài test và chạy trên môi trường được phép.

## 17. Vận hành và giới hạn tác động

Ngay cả truy vấn an toàn trước operator injection vẫn có thể tốn tài nguyên hoặc lộ dữ liệu nếu hệ thống thiếu các lớp khác:

- **Index:** thiết kế theo tenant/owner/status và cách sắp xếp; đo bằng query plan/explain.
- **Giới hạn:** `limit`, độ sâu filter, số phần tử `IN`, độ phức tạp aggregation, pagination.
- **Timeout:** dùng cơ chế như `maxTimeMS` khi phù hợp, xác minh rằng truy vấn thực sự bị giới hạn.
- **Quota/rate limit:** tránh một chủ thể lặp lại nhiều truy vấn nặng.
- **Least privilege:** login database chỉ có quyền trên collection và thao tác cần thiết.
- **Observability:** log loại truy vấn và lỗi validation, số kết quả/độ trễ; không ghi bừa dữ liệu nhạy cảm vào log.
- **Data minimization:** trả về ít field cần thiết và kiểm soát cache/export theo quyền.

Một `limit=20` không chứng minh truy vấn nhanh vì engine có thể phải scan/sort nhiều document trước khi trả 20 kết quả.

### Second-order NoSQL injection

Một bộ lọc được người dùng lưu vào database hoặc đến từ webhook vẫn là dữ liệu không tin cậy:

```javascript
const savedFilter = reportConfig.filter;

// RỦI RO nếu savedFilter chứa cấu trúc query chưa được phê duyệt.
const rows = await collection.find(savedFilter).toArray();
```

Nếu sản phẩm cho lưu điều kiện tìm kiếm, hãy lưu **DTO nghiệp vụ có schema/version**, validate lại khi đọc và **biên dịch bằng typed query builder hiện tại**. Đừng lưu một MongoDB filter tự do rồi cho rằng nó an toàn vì đã được database lưu trữ.

## 18. Tình huống vận dụng: báo cáo nhiều tenant

Dashboard cho phép:

```json
{
  "statuses": ["open", "pending"],
  "minPriority": 2,
  "sortBy": "priority",
  "direction": "desc",
  "view": "summary"
}
```

Thiết kế rủi ro:

```javascript
const filter = {
  tenantId: currentUser.tenantId,
  ...req.body.filter
};
const rows = await collection
  .find(filter, { projection: req.body.projection })
  .sort(req.body.sort)
  .toArray();
```

Ở đây, client có thể chi phối cấu trúc filter, sort và projection; ngoài ra không có giới hạn kết quả hay field-level authorization.

Hướng thiết kế phù hợp:

1. **Schema runtime** chỉ nhận những trường `statuses`, `minPriority`, `sortBy`, `direction`, `view`; từ chối key khác.
2. **Enum và miền giá trị:** trạng thái hợp lệ, mảng có số phần tử tối đa, mức ưu tiên là số nguyên đúng miền.
3. **Typed builder:** server tự tạo `$in` và `$gte` trên field cố định.
4. **Authorization:** tenant/owner/ACL lấy từ principal xác thực; không từ payload.
5. **Sort:** map khóa nghiệp vụ sang field/chiều cố định; thêm tie-breaker.
6. **Projection:** map `view` sang cấu trúc được kiểm soát; chỉ cho field thuộc quyền người gọi.
7. **Pipeline báo cáo:** stage được server định nghĩa, không nhận JSON pipeline tùy ý.
8. **Availability:** limit, index, timeout/quota và kiểm soát truy vấn chậm.
9. **Testing:** thử operator-like object, key lạ, người dùng khác tenant, danh sách dài và dữ liệu lưu trữ được tái sử dụng.

**Câu hỏi tự đánh giá:** Vì sao `Filter<Ticket>` không đủ để bảo vệ JSON chưa validate? Nếu client gửi `sortBy=internalNotes` thì ai quyết định field đó có thể dùng? Nếu `$lookup` đưa thêm dữ liệu từ collection khác thì quyền cần kiểm tra ở đâu? Nếu một object operator đã được lưu vào database, nó có tự trở thành truy vấn đáng tin cậy hay không?

## 19. Ghi nhớ

**Typed query builder là cách giữ ngôn ngữ truy vấn NoSQL dưới quyền của ứng dụng.** Khi API chỉ cần scalar, object như `{"$ne":"closed"}` phải bị từ chối ở runtime. Khi API cần phép so sánh, field động, sort, projection hoặc aggregation, hãy định nghĩa **ngôn ngữ con có kiểu và allowlist**, rồi để server tự tạo operator và stage.

Điểm quyết định không phải “có TypeScript”, “đã serialize BSON” hay “đã dùng driver MongoDB”, mà là **runtime validation + cấu trúc do server sở hữu + chỉ dùng DTO đã kiểm tra**.

Typed query builder không thay thế **authorization, least privilege, semantic validation, giới hạn tài nguyên hoặc output encoding**. Mỗi lần dữ liệu đi vào một bộ diễn giải khác như SQL, shell, LDAP/XPath, template, HTML hoặc LLM tool workflow, phải tiếp tục bảo vệ đúng theo ngữ cảnh đích.

Khi review code, hãy hỏi: **“Object này được dựng từ lựa chọn nghiệp vụ đã validate, hay chính nó là một phần ngôn ngữ truy vấn do client cung cấp và được thực thi trực tiếp?”**
