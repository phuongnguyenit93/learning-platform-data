# Mongo query object — khi dữ liệu trở thành cấu trúc truy vấn NoSQL

> **Chương:** NoSQL injection  
> **Bài học:** Mongo query object  
> **Phạm vi:** Application Security — Injection Prevention

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Hiểu **MongoDB query object** (filter document) và phân biệt **giá trị dữ liệu** với **toán tử/cấu trúc truy vấn**.
2. Nhận diện lỗ hổng NoSQL injection khi một object từ request, JSON, query string hoặc nguồn bên ngoài được chuyển trực tiếp vào `find`, `findOne`, `updateMany`, `deleteMany` hoặc aggregation pipeline.
3. Giải thích tác động của những toán tử như `$ne`, `$gt`, `$in`, `$regex`, `$or`, `$expr` trong ngữ cảnh **ứng dụng vô tình trao quyền xây query cho client**.
4. Viết API an toàn bằng cách **xác thực kiểu và schema**, tự xây filter phía server, dùng allowlist cho field/operator/projection/sort và giữ điều kiện phân quyền.
5. Kiểm thử query object injection, nested object, cập nhật hàng loạt, aggregation, dữ liệu đã lưu và các kênh rò rỉ lỗi.
6. Phân biệt phòng chống NoSQL injection với các biện pháp bổ sung: **authorization, giới hạn tài nguyên, output encoding, an toàn công cụ AI**.

## 1. Mongo query object là gì?

MongoDB lưu tài liệu (**document**) dưới dạng BSON. Khi truy vấn collection, ứng dụng thường cung cấp một **filter document**: một đối tượng chứa tên trường, giá trị so sánh và đôi khi là các toán tử của ngôn ngữ truy vấn MongoDB.

Ví dụ tài liệu:

```json
{
  "_id": "customer-101",
  "tenantId": "tenant-a",
  "email": "alice@example.test",
  "status": "active",
  "role": "customer"
}
```

Bộ lọc chỉ tìm theo email:

```javascript
const filter = { email: "alice@example.test" };
const customer = await db.collection("customers").findOne(filter);
```

MongoDB cũng hỗ trợ **toán tử truy vấn** được viết dưới dạng các key đặc biệt:

```javascript
const filter = {
  status: { $in: ["active", "pending"] },
  age: { $gte: 18 }
};
```

Trong filter thứ hai, `$in` và `$gte` không phải tên thuộc tính thông thường. Chúng có ý nghĩa **điều khiển cách database so khớp dữ liệu**.

Vì vậy, cùng một cú pháp object của JavaScript/JSON có thể thể hiện hai vai trò khác nhau:

- **Dữ liệu:** `"alice@example.test"`, `18`, `"active"`.
- **Cấu trúc query:** tên field, `$in`, `$gte`, `$or`, `$expr` và cách kết hợp điều kiện.

**NoSQL injection** xuất hiện khi dữ liệu ít tin cậy được trao quyền quyết định **cấu trúc hoặc ý nghĩa truy vấn** trái với hợp đồng API.

### MongoDB không phải "SQL nhưng dùng JSON"

Ngôn ngữ filter của MongoDB không giống SQL string. Một API có thể không nối một ký tự SQL nào nhưng vẫn có query injection vì client gửi vào **object chứa operator**. Vì vậy, tìm các dấu nháy đơn, dấu chấm phẩy hoặc từ khóa `UNION` không đủ để bảo vệ MongoDB.

**Lưu ý về biểu diễn:** ví dụ JSON dùng để giải thích cấu trúc. Trong ứng dụng, MongoDB driver nhận các object/BSON types cụ thể; không nên giả định mọi kiểu Extended JSON hoặc BSON đều có cùng semantics như JSON thuần.

## 2. Vì sao query object là một ranh giới tin cậy?

Giả sử endpoint tìm khách hàng theo email. Hợp đồng nghiệp vụ chỉ cho phép người gọi gửi **một chuỗi email**. Nếu server dùng nguyên giá trị của client làm bộ lọc mà không kiểm tra kiểu, người gọi có thể thay chuỗi bằng một object có toán tử.

```mermaid
flowchart TD
    A[Client JSON / URL params / file / queue] --> B[Server nhận object]
    B --> C{Kiểm tra schema và sở hữu cấu trúc query?}
    C -->|Không| D[find / update / delete / aggregate nhận raw input]
    D --> E[MongoDB diễn giải toán tử và điều kiện]
    E --> F[Có thể mở rộng kết quả hoặc phạm vi thao tác]
    C -->|Có| G[Kiểm tra kiểu từng trường]
    G --> H[Server tự tạo filter cố định]
    H --> I[Thêm tenant / owner từ principal]
    I --> J[DB truy vấn theo quyền và giới hạn]
```

Điểm quyết định **không nằm ở việc object có đi qua JSON parser hay không**. JSON parser thường chỉ tạo dữ liệu có cấu trúc. Rủi ro xuất hiện khi một **API truy vấn** diễn giải chính cấu trúc đó như chương trình tìm kiếm.

### Phân biệt các điểm cần bảo vệ

| Thành phần | Ví dụ | Ai phải sở hữu? |
| --- | --- | --- |
| Giá trị email | `"alice@example.test"` | Client có thể cung cấp; server kiểm tra kiểu/độ dài |
| Tên field lọc | `email`, `tenantId` | Server hoặc tập lựa chọn được phê duyệt |
| Query operator | `$eq`, `$in`, `$ne` | Server quyết định theo tính năng đã cho phép |
| Điều kiện tenant | `tenantId = principal.tenantId` | Server lấy từ thông tin đăng nhập đáng tin |
| Projection | Các field được phép trả về | Server theo chính sách cấp trường |
| Sort | Field và hướng sort | Chọn từ allowlist |
| Update operator | `$set`, `$inc`, `$unset` | Server điều khiển theo hành động nghiệp vụ |
| Aggregation stage | `$match`, `$group`, `$lookup` | Server hoặc DSL hạn chế được kiểm soát |

## 3. Một ví dụ NoSQL injection qua Mongo query object

### 3.1. API dễ mắc lỗi

```javascript
// Ví dụ KHÔNG an toàn: nhận trọn object từ client làm filter.
app.post("/customers/search-unsafe", async (req, res) => {
  const filter = req.body.filter;
  const customers = await db.collection("customers")
    .find(filter)
    .limit(20)
    .toArray();

  res.json({ customers });
});
```

Một request mong đợi có thể là:

```json
{
  "filter": {"email": "alice@example.test"}
}
```

Nhưng client có thể thay đổi toàn bộ filter:

```json
{
  "filter": {
    "email": {"$ne": null}
  }
}
```

Với MongoDB, điều kiện `$ne: null` không mang ý nghĩa "email đúng bằng địa chỉ nào đó". Nó có thể chọn những document có email khác `null`, thay vì chỉ một email. Tập kết quả thực tế còn phụ thuộc kiểu/trường đang có trong collection.

Nếu endpoint không ràng buộc tenant, không có projection và cho phép filter tùy ý, tác động có thể là **mở rộng phạm vi đọc**. Dù `limit(20)` giảm số lượng kết quả, nó **không sửa việc query bị điều khiển trái hợp đồng**.

### 3.2. Không cần dấu nháy SQL

Một object khác có thể sử dụng toán tử logic:

```json
{
  "filter": {
    "$or": [
      {"status": "active"},
      {"role": "administrator"}
    ]
  }
}
```

Nếu ứng dụng chỉ muốn cho tìm theo email, request này vượt hợp đồng dù toàn bộ JSON đều hợp lệ và không có cú pháp SQL. Rủi ro đến từ **các khóa điều khiển truy vấn**, không phải một ký tự cần escape trong chuỗi.

### 3.3. Nếu đã có điều kiện tenant?

Giả sử server thêm điều kiện tenant nhưng vẫn nhận filter bất kỳ:

```javascript
const filter = {
  tenantId: req.auth.tenantId,
  ...req.body.filter
};
```

Cách này có thể bị **ghi đè `tenantId`** nếu object phía sau chứa key cùng tên. Đổi thứ tự spread sẽ tránh trường hợp ghi đè trực tiếp đó, nhưng **không tự làm mọi trường và toán tử trong client filter hợp lệ**.

Kể cả khi server dùng `$and` để ép điều kiện tenant, một filter không giới hạn vẫn có thể cho phép tìm theo trường nhạy cảm, toán tử tốn tài nguyên hoặc hành vi ngoài tính năng. Chính sách an toàn hơn là **không chấp nhận raw filter từ client** khi nghiệp vụ chỉ cần các trường xác định trước.

## 4. Những toán tử cần nhận diện khi review

| Toán tử/cấu trúc | Vai trò hợp lệ khi code chủ động sử dụng | Nguy cơ nếu client tự quyết định |
| --- | --- | --- |
| `$eq` | So sánh bằng | Có thể thay đổi cách so khớp nếu app kỳ vọng scalar |
| `$ne` | So sánh khác | Có thể làm điều kiện rộng hơn dự kiến |
| `$gt` / `$gte` / `$lt` / `$lte` | So sánh khoảng | Có thể vượt khỏi điều kiện khớp chính xác |
| `$in` / `$nin` | Thành viên trong/tách khỏi tập | Danh sách lớn, thay đổi phạm vi lọc |
| `$or` / `$and` / `$nor` | Kết hợp điều kiện | Thay đổi logic của filter nếu client sở hữu |
| `$regex` / `$options` | So khớp biểu thức chính quy | Tải truy vấn lớn; thay đổi ngữ nghĩa tìm kiếm |
| `$exists` | Kiểm tra có trường hay không | Có thể suy luận trường/metadata |
| `$elemMatch` | Khớp điều kiện trong mảng | Đưa cấu trúc điều kiện sâu vào query |
| `$expr` | Biểu thức aggregation trong filter | Cho phép logic tính toán vượt API đơn giản |
| `$where` | Biểu thức JavaScript server-side ở những cấu hình hỗ trợ | Không dùng từ dữ liệu client; có rủi ro nghiêm trọng, phụ thuộc phiên bản và cấu hình |
| `$lookup`, `$group`, `$project` | Stage của aggregation pipeline | Có thể mở rộng dữ liệu/thay đổi xử lý nếu cho điều khiển pipeline |
| `$out` / `$merge` | Stage ghi kết quả aggregation | Tác động ghi dữ liệu; không cho client tự chọn |

**Không phải các toán tử trên đều "xấu"**. Chúng là phần của ngôn ngữ MongoDB, rất hữu ích khi ứng dụng tự định nghĩa. Lỗ hổng xuất hiện khi **người gọi không được phép** quyết định cấu trúc đó.

Không dựa vào một danh sách blacklist các key bắt đầu bằng `$` để thay cho thiết kế schema: cú pháp lồng nhau, tên field, toán tử được hỗ trợ trong tương lai và các vị trí update/aggregation có thể có yêu cầu khác nhau.

## 5. Data và query structure: tránh sai lầm "JSON là dữ liệu an toàn"

Một trình phân tích JSON như `JSON.parse` hoặc middleware JSON parser chỉ tạo giá trị. Ví dụ:

```json
{"email": {"$ne": null}}
```

JSON parser không tự chạy query. **Chỉ khi ứng dụng truyền object đó vào vị trí Mongo filter**, MongoDB driver/engine mới diễn giải `$ne` theo ngữ nghĩa truy vấn.

Do đó:

- `JSON.parse` hoặc `json.loads` giải quyết việc parse JSON, **không xác nhận hợp đồng query**.
- JSON Schema hoặc bộ kiểm tra kiểu giúp đảm bảo `email` **phải là chuỗi**, không phải object.
- Query API phải được gọi với **object do ứng dụng xây dựng**, không phải object nguyên bản của request.
- Authorization phải được áp dụng **độc lập** với việc filter có cú pháp đúng hay không.

Ngay cả một giá trị chuỗi như `"$ne"` cũng không nên bị từ chối chỉ vì có dấu `$` nếu hợp đồng nghiệp vụ cho phép chuỗi đó. Khi được truyền như **giá trị scalar đúng cách**, nó không có quyền tạo một operator mới.

## 6. API Node.js an toàn: schema rồi dựng filter phía server

### 6.1. Hợp đồng request

API chỉ cho phép:

- `email` (tùy chọn): string có độ dài hợp lệ, không phải object.
- `status` (tùy chọn): một trong `active` hoặc `disabled`.
- `limit` (tùy chọn): số nguyên từ 1 đến 100.
- Không nhận `tenantId`, `role`, `filter` hoặc toán tử truy vấn từ client.

Ví dụ dùng Express, MongoDB Node.js driver và Zod:

```javascript
import express from "express";
import { z } from "zod";

const app = express();
app.use(express.json({ limit: "32kb" }));

const SearchSchema = z.object({
  email: z.string().email().max(254).optional(),
  status: z.enum(["active", "disabled"]).optional(),
  limit: z.number().int().min(1).max(100).default(20)
}).strict();

app.post("/customers/search", async (req, res, next) => {
  const parsed = SearchSchema.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({
      error: { code: "INVALID_INPUT", message: "Bộ lọc không hợp lệ." }
    });
  }

  try {
    // req.auth phải được middleware xác thực thiết lập.
    const tenantId = req.auth.tenantId;
    const { email, status, limit } = parsed.data;

    const filter = { tenantId };  // Không cho client ghi đè.
    if (email !== undefined) filter.email = email;
    if (status !== undefined) filter.status = status;

    const customers = await db.collection("customers")
      .find(filter, {
        projection: { _id: 1, email: 1, status: 1 }
      })
      .limit(limit)
      .toArray();

    return res.json({ customers });
  } catch (error) {
    return next(error); // Error middleware phải che thông tin nội bộ.
  }
});
```

Ví dụ giả định `db` và middleware `req.auth` được cấu hình đúng; MongoDB collection và quyền đọc đã được thiết kế theo ứng dụng. Dùng `safeParse` tránh trả nguyên lỗi cấu trúc nội bộ cho client. Trong dự án thực tế, kiểm tra tài khoản có quyền tìm kiếm khách hàng và xác định cách xử lý lỗi database/telemetry riêng.

**Điểm quyết định:** app tạo filter từ các key **được viết cố định trong code**. Mọi giá trị đưa vào `email` và `status` đã được kiểm tra đúng kiểu. Client không được gửi field `$or`, `$ne` hoặc `tenantId` vào query.

### 6.2. Nếu chỉ cần tìm email, còn đơn giản hơn

```javascript
const email = req.body.email;
if (typeof email !== "string" || email.length === 0 || email.length > 254) {
  return res.status(400).json({ error: "Invalid email" });
}

const customer = await db.collection("customers").findOne(
  { tenantId: req.auth.tenantId, email },
  { projection: { _id: 1, email: 1, status: 1 } }
);
```

Giá trị `email` là string, không có cơ hội biến thành operator object. Nếu cần kiểm tra cú pháp email theo nghiệp vụ, sử dụng validator uy tín, không tự tạo regex bảo mật chung.

## 7. API Python/PyMongo: kiểm tra kiểu, từ chối key ngoài schema

### 7.1. Ví dụ validator và filter builder

```python
ALLOWED_STATUS = {"active", "disabled"}
ALLOWED_FIELDS = {"email", "status", "limit"}

def build_customer_filter(payload: object, principal):
    if not isinstance(payload, dict):
        raise ValueError("Body phải là JSON object")
    if set(payload) - ALLOWED_FIELDS:
        raise ValueError("Có trường ngoài hợp đồng")

    email = payload.get("email")
    status = payload.get("status")
    limit = payload.get("limit", 20)

    if email is not None and (
        not isinstance(email, str) or not 1 <= len(email) <= 254
    ):
        raise ValueError("email phải là chuỗi hợp lệ")

    if status is not None and (
        not isinstance(status, str) or status not in ALLOWED_STATUS
    ):
        raise ValueError("status không hợp lệ")

    # type(...) tránh coi True là int trong Python.
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit phải trong 1..100")

    tenant_id = principal.tenant_id
    if not isinstance(tenant_id, str) or not tenant_id:
        raise ValueError("Ngữ cảnh tenant không hợp lệ")

    query = {"tenantId": tenant_id}
    if email is not None:
        query["email"] = email
    if status is not None:
        query["status"] = status

    return query, limit
```

Sau khi validate:

```python
query, limit = build_customer_filter(request_json, principal)

cursor = db.customers.find(
    query,
    projection={"_id": 1, "email": 1, "status": 1},
).limit(limit)

customers = list(cursor)
```

Hàm chỉ nhận một tập field có thể đoán trước và **không đặt raw object của request vào query**. Những giá trị như `{"$ne": None}` ở vị trí email bị từ chối vì không phải string.

### 7.2. Tại sao "chỉ cho key có tên trong danh sách" vẫn chưa đủ?

Nếu application cho field `email` nhưng không kiểm tra kiểu:

```python
# Vẫn nguy hiểm: email là key hợp lệ, nhưng value có thể là operator object.
query = {"email": payload["email"]}
```

Một payload có `payload["email"] == {"$ne": None}` sẽ biến filter thành cấu trúc operator. Do đó cần kiểm tra **tên field, kiểu value, cấu trúc lồng và giới hạn nội dung** theo hợp đồng.

### 7.3. Không dùng regex replace object thành string

Một cách "sửa nhanh" như `str(payload["email"])`, `JSON.stringify(value)` hoặc xóa những ký tự `$` không phải schema validation. Nó có thể làm sai ý nghĩa request, tạo các trạng thái không mong muốn và bỏ sót sink khác. Khi hợp đồng yêu cầu string, **từ chối object**.

## 8. Query string và kiểu parser: không tin vào biểu diễn URL

Một API cũng có thể nhận filter từ URL:

```text
GET /customers?email=alice%40example.test
```

Một số cách parse query string hỗ trợ cú pháp dấu ngoặc nhằm tạo object lồng nhau, ví dụ dạng:

```text
?email[$ne]=x
```

**Không khẳng định mọi framework mặc định parse dạng này thành object.** Hành vi phụ thuộc thư viện, phiên bản và cấu hình query parser. Một nơi có thể trả key nguyên văn `email[$ne]`, nơi khác có thể tạo object lồng.

Điểm bảo vệ không đổi:

1. Xác định hợp đồng của query parser và giá trị thực tại controller.
2. Kiểm tra `email` phải là string, không phải array/object.
3. Không cho nhiều giá trị trùng trường tạo cách hiểu khác nhau giữa gateway và backend.
4. Không đưa trực tiếp object từ `req.query` vào `find`.
5. Kiểm thử bằng **framework/query parser thực tế đang triển khai**.

Một API bảo mật không nên dựa vào việc một bộ phân tích URL "vô tình không tạo được object" làm cơ chế chính. Khi middleware, router hoặc thư viện được nâng cấp, dạng dữ liệu đầu vào có thể thay đổi.

## 9. `$in` và mảng: cho phép tính năng, không trao quyền operator

Nếu nghiệp vụ cần tìm nhiều customer ID, server **chủ động** dùng `$in` với danh sách đã validate.

```python
MAX_IDS = 100

def validate_ids(raw: object) -> list[int]:
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_IDS:
        raise ValueError("ids phải là mảng 1..100 phần tử")
    if any(type(value) is not int or value <= 0 for value in raw):
        raise ValueError("ID không hợp lệ")
    if len(set(raw)) != len(raw):
        raise ValueError("Danh sách ID trùng")
    return raw

ids = validate_ids(payload.get("ids"))
query = {
    "tenantId": principal.tenant_id,
    "customerNumber": {"$in": ids},   # Operator do ứng dụng sở hữu.
}
customers = list(db.customers.find(query).limit(100))
```

`$in` không phải một lỗ hổng tự thân. Nó trở nên nguy hiểm khi client được điều khiển **toán tử, trường hay danh sách không có giới hạn**.

**Mảng rỗng:** xác định rõ hành vi hợp đồng (trả danh sách rỗng hoặc từ chối). Không xóa bộ lọc khi rỗng rồi vô tình truy vấn toàn bộ collection.

Cũng cần kiểm soát dung lượng body, độ sâu JSON, số phần tử mảng lồng, tổng chi phí truy vấn và rate limiting. Một batch đã giới hạn số item vẫn có thể gây tải nếu mỗi ID kích hoạt công việc đắt đỏ.

## 10. `$regex` và tìm kiếm: pattern không phải string match thông thường

Một ứng dụng có thể hỗ trợ tính năng "tìm tên chứa từ khóa". Nếu truyền nguyên `$regex` từ client, người dùng có thể quyết định pattern, options và độ phức tạp:

```javascript
// Không nên nhận pattern và options raw từ client trong API chỉ cần search text.
const filter = {
  displayName: {
    $regex: req.body.pattern,
    $options: req.body.options
  }
};
```

Nếu nghiệp vụ chỉ cần tìm **chuỗi con nguyên văn**, cân nhắc API tìm kiếm phù hợp hoặc escape ký tự regex bằng **thư viện** theo đúng ngữ cảnh, sau khi giới hạn độ dài.

Ví dụ Python dùng `re.escape` khi thực sự cần regex:

```python
import re

keyword = payload.get("keyword")
if not isinstance(keyword, str) or not 1 <= len(keyword) <= 80:
    raise ValueError("keyword không hợp lệ")

literal = re.escape(keyword)
query = {
    "tenantId": principal.tenant_id,
    "displayName": {"$regex": literal, "$options": "i"},
}
```

**Cảnh báo:** đây là minh họa diễn giải input thành **literal regex pattern**, không bảo đảm mọi truy vấn regex đều hiệu quả. Một regex dạng "chứa" có thể không dùng chỉ mục hiệu quả và tiêu tốn tài nguyên trên collection lớn. Cần đánh giá search index, giới hạn kết quả, timeout và quyền truy cập. `re.escape` theo cú pháp Python có thể không tương đồng tuyệt đối với mọi tính năng regex được engine MongoDB hỗ trợ; chỉ dùng cho mục tiêu literal đơn giản và kiểm thử trên stack thực tế.

Khi người dùng thật sự được quyền nhập regex, phải coi đó là **một ngôn ngữ con** với chính sách riêng về độ dài, toán tử, thời gian xử lý và giới hạn quyền, không chỉ là trường string bất kỳ.

## 11. Filter động: map input sang cấu trúc cố định

Một API cần lọc theo trạng thái hoặc ngày tạo nhưng không nên nhận nguyên object filter.

### Hợp đồng

```json
{
  "field": "status",
  "operation": "eq",
  "value": "active"
}
```

Dùng map hằng số phía server:

```python
ALLOWED_RULES = {
    ("status", "eq"): ("status", "$eq"),
    ("createdAt", "after"): ("createdAt", "$gte"),
}

def make_rule(payload: dict) -> dict:
    if not isinstance(payload, dict) or set(payload) != {
        "field", "operation", "value"
    }:
        raise ValueError("Rule sai schema")

    field = payload["field"]
    operation = payload["operation"]
    if not isinstance(field, str) or not isinstance(operation, str):
        raise ValueError("Field/operation phải là string")

    rule = ALLOWED_RULES.get((field, operation))
    if rule is None:
        raise ValueError("Rule không được hỗ trợ")

    field_name, operator = rule

    if field_name == "status":
        value = payload["value"]
        if not isinstance(value, str) or value not in {"active", "disabled"}:
            raise ValueError("status không hợp lệ")
    else:
        # Cần parse ngày giờ từ hợp đồng JSON và chuyển thành kiểu datetime.
        value = parse_validated_timestamp(payload["value"])

    return {field_name: {operator: value}}
```

`parse_validated_timestamp` là hàm minh họa phải được triển khai theo hợp đồng thời gian thực tế (timezone, range, định dạng). Ví dụ tập trung vào việc **client chỉ chọn trong bộ rule được phép**, không gửi trực tiếp `$gte` hoặc tên field tùy ý.

Ở tầng nghiệp vụ, filter vừa tạo phải được kết hợp với `tenantId`/owner từ principal. Tránh cho client chọn trường như `passwordHash`, `internalFlag` hoặc các toán tử ngoài tính năng dù MongoDB hỗ trợ.

### Không tin vào cấu hình map có thể bị client sửa

Nếu map do client gửi lên hoặc do người dùng thường có quyền chỉnh giá trị, đó **không phải allowlist đáng tin**. Các giá trị operator và field phải được quản lý như code/cấu hình có kiểm soát, được review và test khi mở rộng.

## 12. Projection và sort: cấu trúc query ngoài điều kiện `find`

Rủi ro không chỉ nằm ở filter:

```javascript
// Không nên cho client chọn mọi trường và biểu thức theo cách trực tiếp.
const cursor = db.collection("customers")
  .find(filter, { projection: req.body.projection })
  .sort(req.body.sort);
```

**Projection** quyết định field trả về; **sort** quyết định biểu thức sắp xếp. Một field tồn tại trong database không đồng nghĩa người gọi được phép nhìn hoặc dùng nó trong truy vấn.

Cách giới hạn:

```javascript
const SORT_FIELDS = {
  name: "displayName",
  created: "createdAt",
};
const SORT_DIRECTIONS = {
  asc: 1,
  desc: -1,
};

const sortField = SORT_FIELDS[req.body.sortField];
const sortDirection = SORT_DIRECTIONS[req.body.direction];
if (!sortField || !sortDirection) {
  throw new Error("Sort không hợp lệ");
}

const projection = { _id: 1, email: 1, status: 1 };
const sort = { [sortField]: sortDirection, _id: 1 };

const results = await db.collection("customers")
  .find(filter, { projection })
  .sort(sort)
  .limit(50)
  .toArray();
```

`sortField` và `sortDirection` ở đây là **hằng số của ứng dụng**. Trong code production cần validate đầu vào đúng kiểu và kiểm tra quyền truy cập dữ liệu được trả về. Nếu cho chọn nhiều trường sort, giới hạn số tiêu chí và loại bỏ duplicate.

Một MongoDB driver có thể từ chối projection sai cú pháp, nhưng **báo lỗi parser không phải chính sách phân quyền**.

## 13. Update/delete: query object injection có thể thay đổi nhiều bản ghi

Đọc dữ liệu sai phạm vi đã là vấn đề; ở lệnh ghi, một filter không tin cậy có thể nguy hiểm hơn.

### Anti-pattern

```javascript
// Không an toàn: cả filter và update document do client cung cấp.
await db.collection("customers").updateMany(
  req.body.filter,
  req.body.update
);
```

Nếu API chỉ muốn sửa địa chỉ hiển thị của **một** khách hàng, client không nên có quyền chọn toàn bộ filter hoặc các operator update.

### Ví dụ cấu trúc an toàn hơn

```javascript
const id = req.body.customerId;
const displayName = req.body.displayName;

if (typeof id !== "string" || id.length === 0 || id.length > 64) {
  throw new Error("customerId không hợp lệ");
}
if (typeof displayName !== "string" ||
    displayName.length < 1 || displayName.length > 120) {
  throw new Error("displayName không hợp lệ");
}

const result = await db.collection("customers").updateOne(
  {
    tenantId: req.auth.tenantId,
    customerId: id
  },
  {
    $set: { displayName }
  }
);

if (result.matchedCount !== 1) {
  // Trả thông báo phù hợp với chính sách chống enumeration.
  throw new Error("Không tìm thấy khách hàng được phép sửa");
}
```

Điểm an toàn:

- Dùng `updateOne` theo hợp đồng một đối tượng, không mặc định `updateMany`.
- Filter có `tenantId` từ principal đáng tin và `customerId` đúng kiểu.
- `$set` và tên field `displayName` được cố định ở code.
- Giá trị `displayName` là string, không được biến thành các operator update.
- Cần kiểm tra **quyền sửa riêng với đối tượng**, transaction và các quy tắc nghiệp vụ khác trước khi hoàn tất.

### Không cho người dùng tự chọn tên field để update

Một payload như `{"field": "role", "value": "admin"}` có thể gây **mass assignment** ngay cả khi không có operator injection. Chỉ cho phép các field được phép sửa và **map khóa lựa chọn** sang tên field hằng số. Tên field có dấu chấm hoặc ký tự `$` còn mang ý nghĩa đặc biệt ở một số API path/update; đừng để client xây các update paths tùy ý.

## 14. Aggregation pipeline: danh sách stage là một chương trình truy vấn

Aggregation pipeline là một **mảng các stage có thứ tự**, ví dụ `$match`, `$group`, `$project` và `$sort`. Nó biểu đạt việc biến đổi dữ liệu, không chỉ là dữ liệu JSON trung tính.

### Anti-pattern

```javascript
// Không an toàn khi client không được phép thiết kế pipeline.
const output = await db.collection("orders")
  .aggregate(req.body.pipeline)
  .toArray();
```

Dù từng stage là object hợp lệ, client có thể yêu cầu các phép tính và nguồn dữ liệu không nằm trong tính năng. Một số stage có thể làm truy vấn tốn tài nguyên, truy cập collection khác, hoặc có **tác động ghi** theo cấu hình và quyền của database account.

### Pipeline cố định với tham số đã kiểm tra

```python
status = payload.get("status")
if status not in {"paid", "pending"} or not isinstance(status, str):
    raise ValueError("status không hợp lệ")

pipeline = [
    {
        "$match": {
            "tenantId": principal.tenant_id,
            "status": status,
        }
    },
    {
        "$group": {
            "_id": "$status",
            "orderCount": {"$sum": 1},
        }
    },
]

results = list(db.orders.aggregate(pipeline))
```

Ở đây `$match`, `$group`, `$sum` và các tên field đều do server quyết định. Client chỉ cung cấp một giá trị `status` từ enum. Vẫn phải kiểm tra quyền xem báo cáo và ngân sách truy vấn.

### Không chỉ thêm một `$match` vào pipeline tùy ý

Nếu ứng dụng cho client quyết định toàn bộ các stage rồi chèn điều kiện tenant ở đầu, chưa thể kết luận an toàn: các stage phía sau vẫn có thể tạo phép tính quá đắt, thay đổi projection, liên kết dữ liệu hoặc sử dụng tính năng ngoài hợp đồng. **Điều kiện tenant cần thiết nhưng không thay thế chính sách kiểm soát pipeline**.

## 15. Về `$where`, JavaScript server-side và những cơ chế mạnh

MongoDB từng và trong một số môi trường vẫn hỗ trợ các biểu thức **JavaScript server-side**, ví dụ qua `$where` hoặc những tính năng liên quan. Hành vi và hỗ trợ phụ thuộc phiên bản/cấu hình, vì vậy không nên xây phòng vệ từ giả định chúng luôn có hoặc luôn bị vô hiệu hóa.

Nguyên tắc:

- Không cho client gửi raw `$where`, `$function`, chuỗi mã hoặc các stage có quyền thực thi mạnh.
- Không dùng các cơ chế này chỉ để giải quyết một điều kiện lọc có thể diễn đạt bằng operator có cấu trúc.
- Áp dụng account permission tối thiểu; hạn chế quyền và network egress ở tầng hệ thống phù hợp.
- Kiểm thử rằng các trường hợp operator ngoài allowlist **bị từ chối trước khi truy vấn được gửi tới database**.

**Không cần biết cách khai thác một hàm JavaScript server-side** để phòng thủ một endpoint đơn giản: nếu yêu cầu chỉ là tìm email, thiết kế API chỉ nhận email dạng string và backend tự xây filter là đủ rõ ràng.

## 16. Type confusion: object, array, bool, null và BSON

Một API bảo mật cần kiểm tra **kiểu dữ liệu thực tế**, không chỉ sự tồn tại của field.

| Giá trị nhận được | Vì sao cần lưu ý? | Ví dụ chính sách |
| --- | --- | --- |
| Chuỗi | Có thể là scalar hợp lệ | Kiểm tra độ dài/định dạng |
| Object | Có thể mang query operator | Từ chối nếu hợp đồng yêu cầu string |
| Array | Có thể sai kiểu hoặc dẫn đến semantics khác | Chỉ cho nếu schema quy định rõ |
| `null` | Có ý nghĩa riêng trong truy vấn | Phân biệt thiếu trường và null |
| Boolean | Một số ngôn ngữ coi là subtype của số | Kiểm tra exact type nếu nhận số nguyên |
| Number | Khác biệt precision, giá trị lớn, số thực | Kiểm tra giới hạn và kiểu |
| BSON ObjectId | Định danh có kiểu riêng | Parse theo API của driver, xử lý lỗi |
| Date/BSON datetime | Có semantics thời gian | Parse, kiểm tra timezone/range |
| Extended JSON | Có thể biểu diễn BSON types đặc biệt | Không coi là operator allowlist; kiểm tra kiểu sau parse |

### Ví dụ ID dạng ObjectId

```python
from bson import ObjectId
from bson.errors import InvalidId

def parse_object_id(raw: object) -> ObjectId:
    if not isinstance(raw, str):
        raise ValueError("ID phải là string")

    try:
        return ObjectId(raw)
    except (InvalidId, TypeError):
        raise ValueError("ID không hợp lệ") from None
```

Dùng constructor của driver thay vì tự viết một parser ngầm dựa trên regex. Một ID hợp lệ về cú pháp **không chứng minh người gọi được phép truy cập document**; vẫn cần điều kiện owner/tenant.

**Lưu ý:** một object có key mở đầu bằng `$` hoặc chứa dấu chấm có thể có ý nghĩa khác nhau tùy vị trí trong MongoDB, update path và phiên bản lưu trữ field. Không áp dụng một quy tắc tự viết chung cho mọi ngữ cảnh; ưu tiên mô hình dữ liệu và schema cố định.

## 17. Bảo vệ cả tài nguyên: query object hợp lệ vẫn có thể gây DoS

Không phải mọi lạm dụng query đều là injection. Một filter được thiết kế hợp lệ có thể quá tốn tài nguyên nếu ứng dụng cho:

- Mảng `$in` rất lớn.
- Nhiều lớp `$or`/`$and` và predicate lồng sâu.
- Regex phức tạp hoặc quét toàn bộ collection.
- Aggregation nhiều stage, `$lookup` trên collection lớn hoặc tính toán không có giới hạn.
- Sort field không có index trên tập dữ liệu lớn.
- Truy vấn có phạm vi thời gian quá rộng hoặc `limit` quá cao.

Biện pháp phòng vệ gồm:

1. **Body size limit** và giới hạn độ sâu/shape của JSON.
2. **Schema validation** cho số lượng predicate, list length, độ dài string và field enum.
3. **Giới hạn kết quả** với `limit` phù hợp và projection tối thiểu.
4. **Index và query plan** theo các truy vấn được phép; không cho client tự viết query vượt dự kiến.
5. **Timeout/maxTimeMS** khi phù hợp, rate limit, concurrency limit và quota.
6. **Database account có quyền tối thiểu**, mạng và hành động được cấp quyền rõ ràng.

`maxTimeMS` và `limit` là các lớp kiểm soát hữu ích nhưng không tự bảo đảm mọi phép truy vấn đều rẻ hoặc an toàn. Việc giới hạn request phải được xét cùng chi phí xử lý trước khi kết quả được gửi lại.

## 18. Kiểm thử Mongo query object injection

### 18.1. Ma trận kiểm thử

Giả sử endpoint chỉ hỗ trợ `email` string, `status` enum và `limit` 1–100; các điều kiện tenant do server sở hữu.

| Đầu vào / tình huống | Kết quả mong đợi |
| --- | --- |
| Email string hợp lệ | Truy vấn khớp email trong tenant đã xác thực |
| `email: {"$ne": null}` | Từ chối sai kiểu; không gọi DB |
| `email: {"$regex": ".*"}` | Từ chối object operator |
| `email: ["a", "b"]` | Từ chối array thay string |
| `email: null` | Theo hợp đồng: bỏ qua nếu optional, hoặc từ chối nếu yêu cầu field hiện diện phải là string |
| Root chứa `$or` | Từ chối trường ngoài schema |
| Root chứa `tenantId` từ client | Từ chối; principal quyết định tenant |
| Root chứa `filter` tùy ý | Từ chối; server tự dựng filter |
| `status: "administrator"` | Từ chối ngoài enum |
| `limit: -1`, `limit: 1000000` | Từ chối ngoài phạm vi |
| Mảng `$in` rỗng/quá dài | Hợp đồng rõ, giới hạn số phần tử |
| Sort field `passwordHash` | Từ chối ngoài allowlist |
| Projection yêu cầu field bí mật | Không trả field ngoài quyền |
| Update object chứa `$unset` | Từ chối nếu endpoint chỉ cho sửa `displayName` |
| Aggregation pipeline từ client | Từ chối nếu API không công bố tính năng này |
| Client cố ghi đè tenant bằng JSON object | Filter cuối vẫn giữ tenant từ principal |
| Giá trị string chứa `"$ne"` | Vẫn chỉ là string; không thành operator |
| Bản ghi thuộc tenant khác có cùng email | Không xuất hiện trong kết quả |
| Dữ liệu đã lưu chứa object operator | Không được tái sử dụng trực tiếp làm query ở worker |
| Database error | Không trả raw query, schema hay stack trace công khai |

### 18.2. Unit test với pytest cho filter builder

```python
import pytest

class Principal:
    tenant_id = "tenant-a"

@pytest.mark.parametrize("invalid_email", [
    {"$ne": None},
    {"$regex": ".*"},
    ["alice@example.test"],
    123,
    True,
])
def test_email_must_be_string(invalid_email):
    with pytest.raises(ValueError):
        build_customer_filter(
            {"email": invalid_email},
            Principal(),
        )

@pytest.mark.parametrize("unexpected", [
    {"filter": {"$or": [{"status": "active"}]}},
    {"tenantId": "tenant-b"},
    {"$or": [{"email": "alice@example.test"}]},
])
def test_raw_query_structure_is_rejected(unexpected):
    with pytest.raises(ValueError):
        build_customer_filter(unexpected, Principal())

def test_query_structure_is_owned_by_server():
    query, limit = build_customer_filter(
        {"email": "alice@example.test", "status": "active", "limit": 10},
        Principal(),
    )

    assert query == {
        "tenantId": "tenant-a",
        "email": "alice@example.test",
        "status": "active",
    }
    assert limit == 10

def test_operator_text_as_string_is_not_operator():
    query, _ = build_customer_filter(
        {"email": "$ne"},
        Principal(),
    )
    assert query["email"] == "$ne"
```

Các test này xác nhận **cấu trúc query được dựng từ code**. Chúng không tự chứng minh hành vi của MongoDB driver, database, authorization hay các endpoint khác; cần bổ sung integration test.

### 18.3. Integration test với MongoDB thực

Trong môi trường test được cấp quyền, tạo dữ liệu giả:

```text
tenant-a:
  alice@example.test   active
  bob@example.test     disabled
tenant-b:
  alice@example.test   active
  admin@example.test   active
```

Kiểm thử:

1. Tìm `alice@example.test` dưới principal `tenant-a` chỉ trả bản ghi tenant-a.
2. Truyền `{"email":{"$ne":null}}` bị chặn **trước DB**.
3. Test status/filter hợp lệ không thay đổi tenant scope.
4. Test projection không bao gồm secret/internal fields.
5. Test updateOne chỉ thay đúng document thuộc quyền; thử user/tenant không có quyền.
6. Test limit, sort, mảng `$in` và regex theo giới hạn.
7. Test error handler không gửi Mongo query object, stack trace hoặc connection string ra client.

Với các hành vi phụ thuộc phiên bản MongoDB hoặc driver, dùng **database/driver production-compatible**. Một mock in-memory có thể đủ cho filter builder nhưng **không mô phỏng đầy đủ semantics của MongoDB**.

## 19. Second-order injection và object từ database/queue

Một số hệ thống lưu bộ lọc hoặc cấu hình báo cáo:

```text
HTTP nhận savedFilter
    ↓
Lưu JSON vào database (có thể rất bình thường)
    ↓
Worker đọc savedFilter vài giờ sau
    ↓
db.collection.find(savedFilter)
    ↓
MongoDB diễn giải các operator không được phê duyệt
```

Lỗi xuất hiện tại **thời điểm sử dụng object làm query**, không nhất thiết ở thời điểm lưu.

Cách phòng vệ:

- Lưu **DSL/hợp đồng giới hạn** (ví dụ `field=status, operation=eq, value=active`), không lưu một pipeline raw để tái sử dụng.
- Khi worker đọc lại, **validate schema một lần nữa** vì dữ liệu có thể đến từ phiên bản ứng dụng cũ, migration hoặc nguồn khác.
- Map lựa chọn sang hằng số và xây query mới; principal/tenant phải được xác định từ **ngữ cảnh job đáng tin**, không lấy tùy ý từ saved object.
- Kiểm thử luồng tạo bộ lọc, lưu, chạy theo lịch, export kết quả và thông điệp lỗi.

Điều tương tự áp dụng với dữ liệu đến từ webhook, queue, service response, tệp cấu hình và nội dung do AI tạo. Nơi lưu trữ không tự động nâng độ tin cậy cho một query object.

## 20. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| "MongoDB không có SQL nên không có injection." | Cấu trúc filter, update document và aggregation pipeline là ngôn ngữ điều khiển cần bảo vệ. |
| "JSON parser đã parse thành object nên an toàn." | Parser chỉ tạo object; MongoDB query API diễn giải operator và cấu trúc. |
| "Chỉ cần chặn dấu nháy và dấu chấm phẩy." | Operator injection thường không cần cú pháp SQL truyền thống. |
| "Chặn key bắt đầu bằng `$` là đủ." | Cần kiểm soát schema, type, field/path, update, aggregation và quyền. |
| "Tên field đúng allowlist thì value kiểu nào cũng được." | `email` là key được phép nhưng object `{"$ne":null}` có thể đổi semantics. |
| "Thêm tenant bằng object spread là không thể bị ghi đè." | Thứ tự merge có thể ghi đè key; đừng merge raw filter từ client. |
| "Thêm một `$match` tenant đầu pipeline là đủ." | Các stage sau vẫn có thể vượt hợp đồng hoặc quá tốn tài nguyên. |
| "`limit(20)` ngăn mọi truy xuất trái phép." | Nó chỉ giới hạn số kết quả, không xác định bản ghi nào được phép xem. |
| "Regex đã escape thì query chắc chắn rẻ." | Chi phí regex/index và số lượng request vẫn cần kiểm soát. |
| "Chỉ cần kiểm tra input lúc lưu saved filter." | Dữ liệu có thể được dùng lại như query ở bước sau; validate tại sink. |
| "Ẩn MongoDB error là đã hết injection." | Query có thể chạy thành công với phạm vi rộng; cần test kết quả và quyền. |
| "Schema validation thay cho authorization." | Một truy vấn hợp lệ về kiểu vẫn có thể yêu cầu đọc/sửa dữ liệu không thuộc quyền. |

## 21. Tình huống tổng hợp: tìm kiếm và cập nhật khách hàng đa tenant

Một ứng dụng quản lý khách hàng cung cấp tìm kiếm và cập nhật hồ sơ.

**Luồng tìm kiếm an toàn:**

1. HTTP middleware giới hạn body và thiết lập principal đã xác thực.
2. Schema chỉ nhận `email` string, `status` enum, `limit` và sort key hợp lệ.
3. Server tự tạo `{"tenantId": principal.tenantId}`, thêm các điều kiện có field cố định.
4. Operator `$in`/`$gte` chỉ được dùng nếu tính năng tương ứng được cấp phép.
5. Projection chỉ trả `_id`, `email`, `status`; phân quyền với bản ghi và field vẫn được áp dụng.
6. Truy vấn có limit, index phù hợp và giới hạn thời gian/tài nguyên.
7. Response lỗi không lộ raw filter, connection string, stack trace hoặc dữ liệu của tenant khác.

**Luồng cập nhật an toàn:**

1. Client chỉ gửi `customerId` và `displayName`.
2. Server kiểm tra kiểu, độ dài và quyền sửa khách hàng.
3. Backend gọi `updateOne` với điều kiện tenant/owner và update object `{"$set":{"displayName": value}}` do code tự dựng.
4. Kiểm tra `matchedCount`, trạng thái nghiệp vụ và xử lý concurrency/idempotency nếu cần.
5. Không nhận raw `filter`, raw `update` hoặc tên field tùy ý từ client.

**Kiểm thử:** một object `{"email":{"$ne":null}}` phải bị từ chối; một chuỗi `"$ne"` phải được coi là dữ liệu; tenant-b không xuất hiện trong kết quả của tenant-a; cập nhật chỉ tác động đúng đối tượng được cấp quyền.

## 22. Checklist khi review Mongo query object

- [ ] Đã xác định source của mọi filter/update/pipeline object chưa?
- [ ] Có API nào gọi `find(req.body)`, `findOne(req.query)`, `aggregate(req.body.pipeline)` hoặc tương tự mà không xác thực schema không?
- [ ] Mỗi trường scalar có được kiểm tra **kiểu dữ liệu**, không chấp nhận object/array nếu hợp đồng không cho phép?
- [ ] Tên field, operator, sort, projection và update paths có đến từ **allowlist hằng số** phía server không?
- [ ] Điều kiện tenant/owner có được lấy từ principal đáng tin, không bị input ghi đè không?
- [ ] Có giới hạn số phần tử `$in`, độ sâu filter, regex, body size và query timeout không?
- [ ] Các lệnh `updateMany`/`deleteMany` có thật sự được nghiệp vụ cho phép và kiểm tra tác động không?
- [ ] Aggregation stages có được server kiểm soát và không cho client chèn stage ghi dữ liệu không?
- [ ] Saved filter, queue, worker và config có được validate lại khi dùng làm query không?
- [ ] Response/log/APM có bảo vệ thông tin query/schema/bí mật không?
- [ ] Đã kiểm thử trên database/driver đúng phiên bản và tập dữ liệu nhiều tenant chưa?
- [ ] Các kết quả được đưa sang HTML, shell, template hay AI tool có phòng vệ riêng theo ngữ cảnh không?

## 23. Ghi nhớ

**Mongo query object** là cấu trúc mà MongoDB **diễn giải để thực thi truy vấn**. Một JSON object có thể chứa dữ liệu bình thường nhưng cũng có thể chứa **toán tử và điều kiện** như `$ne`, `$in`, `$or` và `$regex`. Nếu ứng dụng đưa nguyên object từ nguồn không tin cậy vào `find`, `update`, `delete` hay `aggregate`, client có thể được trao quyền thay đổi logic truy vấn ngoài hợp đồng.

Giải pháp cốt lõi là **không nhận raw Mongo query object khi nghiệp vụ chỉ cần giá trị**. Hãy kiểm tra **schema/kiểu**, dùng **field và operator cố định do server xây**, giới hạn **projection/sort/aggregation**, áp dụng **tenant authorization**, ngân sách tài nguyên và kiểm thử behavior thực tế. Giống các dạng injection khác, mục tiêu luôn là **giữ dữ liệu không tin cậy ở vai trò dữ liệu, còn cú pháp thực thi do thành phần đáng tin kiểm soát**.
