# MongoDB query validation: kiểm tra truy vấn để ngăn NoSQL injection

## 1. Tổng quan

**MongoDB query validation** là việc kiểm tra **kiểu dữ liệu, trường, cấu trúc và toán tử được phép** trước khi ứng dụng dùng input để dựng truy vấn MongoDB. Mục tiêu là ngăn dữ liệu từ HTTP request, URL, cookie, API đối tác, file, queue hoặc bản ghi đã lưu bị hiểu thành **cấu trúc điều khiển truy vấn** ngoài ý định của ứng dụng.

Trong MongoDB, filter là một document có các field và giá trị. Nhưng document cũng là hình thức biểu diễn nhiều **query operator**, như `$eq`, `$ne`, `$in`, `$gt`, `$or` hay `$regex`. Vì vậy một chỗ cần nhận chuỗi email nhưng vô tình nhận object có thể khiến truy vấn đổi nghĩa.

```js
// Query do server xây dựng từ dữ liệu đã validate.
const filter = {
  tenantId: verifiedTenantId,
  status: "active",
};
const rows = await db.collection("users").find(filter).toArray();
```

**NoSQL injection** xảy ra khi một input ít tin cậy được đưa vào vị trí mà database hiểu nó như field, operator, expression, update document hay aggregation pipeline thay vì giá trị thông thường. Nó không cần phá chuỗi SQL bằng dấu nháy đơn; rủi ro nằm ở **hình dạng dữ liệu** và các API nhận biểu thức có cấu trúc.

Trong mô-đun **Injection Prevention**, nguyên tắc xuyên suốt từ SQL/NoSQL đến OS command, LDAP, XPath, template, XSS và prompt injection là tách **dữ liệu không tin cậy** khỏi **cú pháp/chỉ dẫn có thẩm quyền**. Với MongoDB, phương pháp chính là schema validation tại runtime, tự dựng filter từ các thành phần cho phép, kiểm tra phân quyền và hạn chế tài nguyên.

Sau bài học, người đọc có thể nhận diện operator injection, kiểm tra đúng scalar/object, bảo vệ các thao tác `find`, `updateOne` và `aggregate`, triển khai Node.js/Zod/MongoDB driver, đồng thời thiết kế kiểm thử xác nhận không lộ dữ liệu ngoài quyền.

## 2. Ranh giới tin cậy của MongoDB query

```mermaid
flowchart LR
    A["HTTP client / file / API ngoài"] --> B["Parser và giới hạn request"]
    B --> C["Schema runtime: type, enum, range"]
    C --> D["Xác thực, phân quyền"]
    D --> E["Server dựng filter, sort, projection, update"]
    E --> F["MongoDB driver"]
    F --> G["MongoDB và quyền tối thiểu"]
```

| Bề mặt | Ví dụ input | Rủi ro nếu dùng thẳng |
| --- | --- | --- |
| Scalar filter | `email`, `status`, `price` | Object chứa operator bị hiểu thành điều kiện thay cho một giá trị. |
| Filter structure | `filter`, `conditions` | Client tự chọn `$or`, `$ne`, field hoặc biểu thức ngoài hợp đồng. |
| Projection | `fields`, `select` | Trả field nhạy cảm như hash mật khẩu hoặc token. |
| Sort | `sortBy`, `direction` | Chọn field chưa được phép, tăng chi phí hoặc làm đổi thứ tự bất ngờ. |
| Update | `changes`, `update` | Sửa field quyền cao, dùng `$set`/`$unset` ngoài ý định. |
| Aggregation | `pipeline`, `stages` | Tự thêm `$lookup`, `$group`, `$out` hay stage có khả năng thay đổi dữ liệu nếu có quyền. |
| Path ID | `/users/:id` | Ép kiểu sai, truy cập bản ghi ngoài tenant. |
| Search pattern | `regex`, `term` | Matching quá rộng, regex tốn CPU, gây lạm dụng tài nguyên. |

Một số query parser có thể hiểu `?email[$ne]=x` thành object `{ email: { "$ne": "x" } }`; **không phải mọi framework/config đều xử lý như vậy**. JSON body có thể biểu diễn operator object trực tiếp. Do đó, không dựa vào cách frontend hiển thị hay hy vọng parser sẽ chỉ tạo string. Mỗi đầu vào đi vào query phải được kiểm tra kiểu thực ở backend.

## 3. Các anti-pattern nguy hiểm

### 3.1. Truyền raw filter từ client

```ts
// KHÔNG AN TOÀN: client kiểm soát cấu trúc MongoDB filter.
const usersFound = await users.find(req.body.filter).toArray();
```

Payload minh họa trong phòng thử nghiệm:

```json
{
  "filter": {
    "email": { "$ne": null }
  }
}
```

`$ne` có nghĩa là “không bằng”. Nếu client dự kiến chỉ được tìm theo một **email cụ thể**, object này đã biến giá trị thành một **điều kiện** khác. Một endpoint xác thực hoặc truy vấn có kiểm soát quyền kém có thể trả về tập dữ liệu rộng hơn dự kiến. Giải pháp là **không chấp nhận raw MongoDB filter**; chỉ nhận các field nghiệp vụ riêng rồi tự dựng query.

### 3.2. Nhận email mà không kiểm tra kiểu

```ts
// KHÔNG AN TOÀN: req.body.email có thể là object, không phải string.
const user = await users.findOne({ email: req.body.email });
```

TypeScript annotation hoặc kiểm tra sự tồn tại của thuộc tính `email` không xác nhận nó là string tại runtime. `z.string()` hoặc validator tương đương phải từ chối array, object và null nếu schema không cho phép. Sau validation, dùng string đúng nghĩa như giá trị bình thường trong filter.

### 3.3. Trộn raw object vào điều kiện tenant

```ts
// KHÔNG AN TOÀN: input có thể ghi đè điều kiện tenant.
const filter = {
  tenantId: tenantIdFromVerifiedSession,
  ...req.body.filter,
};
```

Phép spread đặt input phía client **sau** field đáng tin cậy. Nó có thể ghi đè `tenantId` hoặc thêm logic ngoài hợp đồng. Các kỹ thuật merge object khác cũng không tự an toàn nếu key và operator do client quyết định.

### 3.4. Truyền nguyên update hoặc aggregation pipeline

```ts
// KHÔNG AN TOÀN: caller quyết định operator và field sẽ sửa.
await users.updateOne({ _id: id }, req.body.update);

// KHÔNG AN TOÀN: caller quyết định mọi stage.
const report = await orders.aggregate(req.body.pipeline).toArray();
```

Update ngoài chính sách có thể thay đổi `role`, `tenantId` hoặc các field bí mật. Aggregation stage có thể đọc thêm collection, thay đổi điều kiện lọc, tăng chi phí truy vấn; một số stage như `$out`/`$merge` còn mang ngữ nghĩa ghi dữ liệu khi quyền cho phép. Đặt tên endpoint là “read/report” không khiến một pipeline tùy ý trở nên an toàn.

## 4. Thiết kế hợp đồng input đúng cách

Thay vì gửi **filter MongoDB**, client chỉ được gửi **ý định nghiệp vụ**:

| Trường client | Quy tắc cho phép | Server tự tạo |
| --- | --- | --- |
| `email` | String hợp lệ, tối đa 254 ký tự | `filter.email = email` |
| `status` | Enum `active` / `suspended` | `filter.status = status` |
| `minPrice` | Số hữu hạn trong một khoảng xác định | `filter.price = { $gte: minPrice }` |
| `sortBy` | Enum `created` / `email` | Map sang `createdAt` / `email` |
| `direction` | Enum `asc` / `desc` | Map sang `1` / `-1` |
| `limit` | Số nguyên 1–50 | Query option `limit` |
| `id` | Chuỗi hex 24 ký tự | `new ObjectId(validatedId)` |
| `tenantId` | Không dùng để xác lập quyền từ request | Lấy từ session/token đã xác minh |

Việc server tự tạo `{ price: { $gte: minPrice } }` **không phải lỗ hổng**: tên field và operator do code quyết định, còn giá trị `minPrice` được xác thực là số. Nguy cơ là để input tự quyết định `$gte`, `$or`, field path hoặc document filter.

Một hợp đồng tốt cần:

1. Xác định kiểu dữ liệu **thực ở runtime**, từ chối object/array khi cần scalar.
2. Giới hạn field bằng strict schema; không coi một field bất ngờ là filter hợp lệ.
3. Đặt giới hạn độ dài string, số phần tử, số điều kiện, range, độ sâu document và kích thước body.
4. Dùng enum cho những lựa chọn tác động tới cấu trúc: sort, projection, loại thống kê, update field.
5. Chuẩn hóa và validate theo thứ tự đã định, không decode/normalize lặp sau khi kiểm tra.
6. Lấy user/tenant/role từ nguồn đã xác thực, áp dụng quyền ở từng thao tác.

**Không chỉ chặn ký tự `$`**. Một string chứa `"$ne"` là dữ liệu bình thường nếu được so sánh như string; trong khi key `"$ne"` đặt ở nơi MongoDB phân tích operator lại thay đổi query. Những tên field có dấu chấm hoặc `$` cũng có quy tắc phụ thuộc API/phiên bản, nên ưu tiên **allowlist field và cấu trúc**, không tự xây blacklist ký tự chung.

## 5. Ví dụ TypeScript + Zod + MongoDB driver

Giả sử API `GET /api/users` tìm tài khoản thuộc một tenant đã xác minh, chỉ hỗ trợ `email`, `status`, `sortBy`, `direction` và `limit`. Backend **không nhận** trường `filter` hoặc `pipeline`.

```ts
import { MongoClient, ObjectId, type Filter } from "mongodb";
import { z } from "zod";

type UserDoc = {
  _id: ObjectId;
  tenantId: ObjectId;
  email: string;
  displayName: string;
  status: "active" | "suspended";
  createdAt: Date;
  passwordHash: string;
};

const client = new MongoClient(process.env.MONGODB_URI!);
// Gọi client.connect() lúc khởi động; xác thực config và xử lý lỗi.
const users = client.db("app").collection<UserDoc>("users");

const searchSchema = z.object({
  email: z.string().trim().email().max(254).optional(),
  status: z.enum(["active", "suspended"]).optional(),
  sortBy: z.enum(["created", "email"]).default("created"),
  direction: z.enum(["asc", "desc"]).default("desc"),
  limit: z.string()
    .regex(/^(?:[1-9]|[1-4][0-9]|50)$/)
    .default("20"),
}).strict();

const SORT_FIELD = {
  created: "createdAt",
  email: "email",
} as const;

export async function findUsersForTenant(
  rawQuery: unknown,
  verifiedTenantId: ObjectId,
) {
  const input = searchSchema.parse(rawQuery);
  const filter: Filter<UserDoc> = { tenantId: verifiedTenantId };

  if (input.email !== undefined) filter.email = input.email;
  if (input.status !== undefined) filter.status = input.status;

  const sortField = SORT_FIELD[input.sortBy];
  const direction = input.direction === "asc" ? 1 : -1;

  return users.find(filter, {
    projection: { _id: 1, email: 1, status: 1, createdAt: 1 },
    sort: { [sortField]: direction, _id: 1 },
    limit: Number(input.limit),
    maxTimeMS: 1500,
  }).toArray();
}
```

Tại đây:

- `rawQuery` có kiểu `unknown` để nhấn mạnh cần kiểm tra runtime, bất kể frontend khai báo kiểu gì.
- `strict()` từ chối field như `filter`, `tenantId`, `role` hay `projection` không nằm trong hợp đồng.
- Filter do server tạo, chỉ chứa tenant đã xác minh và các field có tên cố định. Không có object operator từ client đi vào `find`.
- Sort và direction được ánh xạ sang field và số đã biết, không lấy raw expression.
- Projection không trả `passwordHash`; tuy nhiên phải kiểm tra quyền xem danh sách user trước khi gọi service.
- `limit`, `maxTimeMS` chỉ kiểm soát một phần chi phí; cần index, rate limit, concurrency control và chính sách phân trang phù hợp.

Trong Express, `req.query` có thể là string, array hoặc object tùy cấu hình parser. Một request có query parameter trùng hoặc dấu ngoặc vuông phải được xử lý nhất quán với schema. Nếu API yêu cầu scalar, các trường hợp mơ hồ nên bị từ chối thay vì tự động ép sang string.

## 6. ObjectId, truy cập theo ID và phân quyền

`GET /api/users/:id` thường lấy ID dạng chuỗi từ URL. Validate định dạng **trước** khi chuyển sang BSON ObjectId, rồi gắn điều kiện tenant:

```ts
import { ObjectId } from "mongodb";
import { z } from "zod";

const objectIdSchema = z.string().regex(/^[0-9a-fA-F]{24}$/);

export async function getUserById(
  rawId: unknown,
  verifiedTenantId: ObjectId,
) {
  const id = new ObjectId(objectIdSchema.parse(rawId));

  return users.findOne(
    { _id: id, tenantId: verifiedTenantId },
    { projection: { _id: 1, email: 1, status: 1 } },
  );
}
```

Regex chỉ xác thực kiểu ID mà **API này** chọn: 24 ký tự hex. Không phải tất cả hệ thống đều dùng ObjectId. Với UUID hoặc identifier ứng dụng, phải dùng schema khác.

**NoSQL injection không đồng nghĩa BOLA/IDOR.** Câu query hoàn toàn không có operator injection vẫn có thể tiết lộ bản ghi của người khác nếu thiếu kiểm tra owner, tenant, role hoặc quyền đối với từng trường. Nguồn xác thực cho `verifiedTenantId` phải được kiểm chứng, không lấy từ query/body do client tự đặt.


## 7. Update validation: không nhận raw `$set`, `$unset`

Với MongoDB, update document có thể dùng `$set`, `$unset`, `$inc` hoặc update pipeline. API chỉ nên cho thay đổi **những field mà nghiệp vụ cho phép**, không nhận nguyên update document từ client.

Ví dụ service thay đổi trạng thái tài khoản, với điều kiện quyền quản trị đã được kiểm tra ở middleware/service:

```ts
import { ObjectId } from "mongodb";
import { z } from "zod";

const updateStatusSchema = z.object({
  status: z.enum(["active", "suspended"]),
}).strict();

export async function changeStatus(
  rawId: unknown,
  rawBody: unknown,
  verifiedTenantId: ObjectId,
) {
  const id = new ObjectId(objectIdSchema.parse(rawId));
  const input = updateStatusSchema.parse(rawBody);

  const result = await users.updateOne(
    { _id: id, tenantId: verifiedTenantId },
    { $set: { status: input.status } },
  );
  return result.matchedCount === 1;
}
```

`$set` ở đây **do server lựa chọn**, còn `status` là một enum đã được validate. Caller gửi `role`, `passwordHash`, `tenantId` hay `$unset` sẽ bị strict schema từ chối.

Đừng thay mẫu trên bằng `updateOne(filter, req.body)` hay `updateOne(filter, { $set: req.body })`. Cách thứ hai cố định operator nhưng vẫn có thể cho caller sửa **field không được phép**. Với cập nhật nhiều trường, hãy xây object mới gồm những field đã kiểm tra từng cái, quản lý rõ sự khác nhau giữa field bị bỏ qua, `null` và giá trị rỗng.

Nếu nghiệp vụ yêu cầu đảm bảo cập nhật đồng thời, cần thêm version check, transaction hoặc cơ chế optimistic concurrency thích hợp; schema validation không tự giải quyết race condition.

## 8. Aggregation, projection, sort và regular expression

### 8.1. Aggregation pipeline phải do server xây dựng

Pipeline MongoDB là mảng stage như `$match`, `$group`, `$sort`, `$project`, `$lookup`. Không đưa `req.body.pipeline` trực tiếp cho `aggregate()`. Ví dụ tổng hợp số tài khoản theo trạng thái, trong đúng tenant:

```ts
const summary = await users.aggregate([
  { $match: { tenantId: verifiedTenantId } },
  { $group: { _id: "$status", count: { $sum: 1 } } },
  { $sort: { _id: 1 } },
], { maxTimeMS: 1500 }).toArray();
```

Tất cả stage, field path và operator trên do **code server định nghĩa**. Nếu cho client lựa chọn loại báo cáo, hãy ánh xạ enum nghiệp vụ sang những pipeline/fragment được phép, giới hạn kích thước và chi phí. Không mở raw `$lookup`, `$unionWith`, `$out` hoặc `$merge` cho caller tùy ý. Các stage ghi dữ liệu chỉ hoạt động khi quyền/điều kiện cho phép, nhưng đó không phải lý do để trao quyền định nghĩa pipeline từ request.

### 8.2. Projection là một phần của phân quyền

Projection `{ passwordHash: 1 }` từ client không phải một lựa chọn hiển thị vô hại. API `fields=name,email` nên được parse thành **danh sách khóa nghiệp vụ** đã cho phép, rồi server tự tạo projection. Với user role khác nhau, có thể phải có allowlist field khác nhau.

Ngay cả khi projection cố định, filter hoặc count quá linh hoạt vẫn có thể làm lộ thông tin qua tập kết quả, số lượng bản ghi hoặc thời gian phản hồi. Phân quyền phải xét cả dữ liệu được truy vấn, không chỉ các field được trả về.

### 8.3. Regex không phải text search miễn phí

`$regex` là một operator hợp lệ, nhưng cho caller nhập **nguyên regex pattern** có thể khiến kết quả khác ý định hoặc tăng chi phí CPU. Nếu sản phẩm chỉ cần tìm **chuỗi literal**, phải escape regex metacharacter trước khi dựng pattern:

```ts
function escapeRegexLiteral(term: string): string {
  return term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

export async function findByLiteralDisplayName(
  rawTerm: unknown,
  verifiedTenantId: ObjectId,
) {
  const term = z.string().trim().min(1).max(60).parse(rawTerm);
  const literalPattern = new RegExp(escapeRegexLiteral(term), "i");

  return users.find(
    {
      tenantId: verifiedTenantId,
      displayName: { $regex: literalPattern },
    },
    {
      projection: { displayName: 1 },
      limit: 20,
      maxTimeMS: 1500,
    },
  ).toArray();
}
```

Hàm `escapeRegexLiteral` chỉ làm một **từ khóa literal** không còn hoạt động như regex pattern; nó không phải cơ chế “sanitize NoSQL” dùng chung. Regex tìm kiếm không neo hoặc case-insensitive có thể không tận dụng được index và vẫn quét nhiều tài liệu. Cần cân nhắc index, search engine chuyên dụng, rate limit và timeout cho dữ liệu lớn.

Nếu sản phẩm thực sự cần hỗ trợ regex nâng cao, đó phải là tính năng được thiết kế riêng với giới hạn độ phức tạp, thời gian chạy, quyền và nguồn dữ liệu. Không dùng `$where`, `$expr`, server-side JavaScript hay expression động do caller điều khiển như một cách “linh hoạt” thay validation; khả năng/giới hạn phụ thuộc phiên bản database, nhưng nguyên tắc tách dữ liệu khỏi biểu thức vẫn giữ nguyên.

## 9. ODM/Mongoose và các lớp phòng vệ bổ sung

ODM hoặc query builder hỗ trợ schema và API tiện lợi nhưng **không bảo đảm mọi cách dùng đều ngăn NoSQL injection**. Khi dùng Mongoose, nên review:

- `Model.find(req.query)` hoặc `Model.find(req.body.filter)` có truyền raw document vào query không?
- `updateOne(filter, req.body)` có nhận field/update operator ngoài nghiệp vụ không?
- `aggregate(req.body.pipeline)` có mở stage tùy ý không?
- `strictQuery`, `sanitizeFilter` (nếu thư viện/phiên bản có hỗ trợ) được cấu hình thế nào? Chúng là **lớp bổ sung**, không thay schema runtime, allowlist và authorization.
- Có field bị loại bỏ âm thầm khiến filter trở nên rỗng hoặc rộng hơn dự kiến không?
- Có chọn projection theo role, tránh trả `passwordHash`, token hoặc thông tin riêng tư không?

Các giới hạn cần đi cùng query validation: quyền MongoDB role tối thiểu; index theo tập truy vấn được phép; giới hạn body, số điều kiện, mảng `$in`, sort keys và pipeline stages; `limit`, `maxTimeMS`, rate limit; logging có che thông tin nhạy cảm và cảnh báo về query tốn tài nguyên.

Không dùng blacklist operator như cơ chế duy nhất: một key hoàn toàn hợp lệ vẫn có thể trỏ tới field không được phép, và một string chứa ký tự `$` có thể chỉ là dữ liệu. **Chính sách cấp field và cấp hành động** là trọng tâm.

## 10. Ma trận kiểm thử MongoDB query validation

Bộ kiểm thử nên xác nhận **filter, sort, projection, update và pipeline thực sự được tạo**, không chỉ assert HTTP status. Unit test có thể ghi nhận đối số truyền tới repository/driver. Integration test nên có tài khoản và dữ liệu thuộc ít nhất hai tenant cùng các role khác nhau.

| Ca kiểm thử | Input | Kết quả mong đợi |
| --- | --- | --- |
| Scalar hợp lệ | `email="a@example.test"` | Filter dùng email dạng string, gắn tenant đã xác minh. |
| Object operator | `email: { "$ne": null }` | `z.string()` từ chối object trước khi query. |
| Operator `$in` | `status: { "$in": ["active"] }` | Schema enum từ chối object. |
| Raw `$or` | `filter: { "$or": [...] }` | Field `filter` bị strict schema từ chối. |
| Ghi đè tenant | Client thêm `tenantId` | Không làm thay đổi tenant verified; schema từ chối. |
| Query parser ngoặc vuông | `?email[$ne]=x` | Schema từ chối giá trị không hợp đồng, bất kể parser trả cấu trúc nào. |
| Tham số lặp | `?sortBy=email&sortBy=created` | Áp dụng chính sách rõ ràng; không có lựa chọn mơ hồ. |
| Sort ngoài allowlist | `sortBy=passwordHash` | Bị từ chối, không sort theo field bí mật. |
| Direction sai | `direction=-1` hoặc object | Bị từ chối nếu hợp đồng chỉ cho `asc`/`desc`. |
| Limit quá lớn | `limit=100000` | Bị từ chối trước khi gọi database. |
| ObjectId sai | `id="abc"` | Bị từ chối trước BSON conversion. |
| ID thuộc tenant khác | ObjectId hợp lệ của tenant khác | Không trả bản ghi trái quyền. |
| Update field ngoài quyền | `{ "role": "admin" }` | Strict schema từ chối trước `updateOne`. |
| Update operator raw | `{ "$unset": { "tenantId": "" } }` | Không được chuyển nguyên document cho driver. |
| Raw aggregation | Payload có stage `$lookup` / `$out` | Không nhận pipeline tùy ý từ client. |
| Regex metacharacters | Term `a.*b` trong chế độ literal | Escape thành các ký tự literal, không tạo wildcard regex. |
| Chuỗi dài và Unicode | Input vượt limit/codepoint, sai encoding | Validate theo hợp đồng; không tạo truy vấn quá lớn. |
| Phân quyền không đủ | Caller cùng tenant nhưng thiếu role quản trị | Authorization chặn thao tác nhạy cảm. |
| Second-order input | Bản ghi lưu string `"$ne"` | Khi dùng lại vẫn là dữ liệu, không biến thành operator. |

### Kiểm tra cấu trúc thay vì chỉ thử chuỗi tấn công

```ts
// Pseudocode: dependency-inject fake collection/repository.
const calls = [];
fakeUsers.find = (filter, options) => {
  calls.push({ filter, options });
  return { toArray: async () => [] };
};

await findUsersForTenant(
  { email: "a@example.test", sortBy: "email", limit: "10" },
  tenantFromVerifiedSession,
);

expect(calls).toHaveLength(1);
expect(calls[0].filter).toEqual({
  tenantId: tenantFromVerifiedSession,
  email: "a@example.test",
});
expect(calls[0].options.projection.passwordHash).toBeUndefined();
```

Đây là pseudocode: triển khai fake/spies/typing thực tế phụ thuộc framework. Thêm test xác nhận các object operator và field lạ bị từ chối **trước khi gọi DB**. Với update, kiểm tra cả các field thực tế thay đổi và quyền actor. Với aggregation, bảo đảm stage và collection không thay đổi theo raw request.

## 11. Những hiểu lầm phổ biến

- **“Không có SQL thì không có injection.”** MongoDB có operator, expression và pipeline có ngữ nghĩa thực thi riêng.
- **“JSON/BSON driver đã tự escape mọi thứ.”** Driver vẫn thực thi logic của filter nếu caller kiểm soát key/operator.
- **“TypeScript nói string nên HTTP input chắc chắn là string.”** Type annotation không thay runtime schema validation.
- **“Cứ cấm ký tự `$` là đủ.”** Quan trọng là **hình dạng document và ý nghĩa của field**, không phải một ký tự đơn lẻ.
- **“Đã thêm tenantId rồi thì có thể spread raw filter.”** Raw field có thể ghi đè tenant hoặc thay đổi logic query.
- **“Dùng ODM là tuyệt đối an toàn.”** Các API raw filter/update/pipeline vẫn cần kiểm tra theo ngữ cảnh.
- **“Read-only query không nguy hiểm.”** Nó vẫn có thể tiết lộ dữ liệu hoặc làm cạn tài nguyên.
- **“Projection chỉ là tối ưu hiệu năng.”** Projection còn quyết định dữ liệu nào có thể lộ ra response.
- **“Escape regex là xong vấn đề hiệu năng.”** Pattern literal không đồng nghĩa truy vấn sẽ dùng index hiệu quả.
- **“Dữ liệu đã lưu là đáng tin.”** Input second-order có thể trở thành truy vấn mới ở bước xử lý sau.

## 12. Checklist review MongoDB endpoint

1. Đã xác định các nguồn không tin cậy đi vào query từ HTTP, file, queue, API ngoài và dữ liệu đã lưu chưa?
2. Tất cả scalar đã được kiểm tra kiểu thật, độ dài, enum, khoảng giá trị tại backend chưa?
3. Có từ chối object thay string, tham số lặp và field ngoài schema theo chính sách rõ ràng không?
4. Có đoạn nào truyền thẳng `req.query`, `req.body`, raw `filter`, `update` hoặc `pipeline` cho driver/ODM không?
5. Operator như `$eq`/`$gte`/`$set`/`$match` được **code server** chọn thay vì caller tự định nghĩa chưa?
6. Sort, projection, update path, aggregation stage và regex có mapping/allowlist cùng ngân sách tài nguyên phù hợp không?
7. User/tenant/role đến từ nguồn xác minh và được kiểm tra ở từng document, field và hành động không?
8. MongoDB role có quyền tối thiểu; index, timeout, limit và rate limit được cấu hình tương ứng chưa?
9. Log có tránh ghi secret/raw filter nhạy cảm; lỗi có tránh tiết lộ thông tin nội bộ không?
10. Unit/integration test đã kiểm tra operator object, quyền tenant, projection không lộ secret, update không sửa field lạ và pipeline cố định chưa?

**Nguyên tắc cốt lõi:** **không cho dữ liệu không tin cậy trở thành cấu trúc MongoDB query**. Hãy nhận **giá trị nghiệp vụ đã được kiểm tra kiểu**, để server tự chọn **field/operator/stage** được phép, áp dụng phân quyền theo tài nguyên và kiểm soát chi phí truy vấn. Validation cần đi cùng quyền database tối thiểu, projection an toàn và kiểm thử thực tế.
