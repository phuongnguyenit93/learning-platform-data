# JSON operator injection: Khi dữ liệu JSON điều khiển cấu trúc truy vấn NoSQL

## 1. Tổng quan

**JSON operator injection** là một dạng **NoSQL injection** xảy ra khi ứng dụng nhận dữ liệu JSON từ nguồn không đáng tin cậy rồi chuyển nó vào vị trí mà database hiểu là **toán tử, biểu thức hoặc cấu trúc truy vấn**. Trong hệ MongoDB, các khóa như `$ne`, `$gt`, `$in`, `$regex`, `$or` hoặc `$expr` có ý nghĩa đặc biệt nếu xuất hiện đúng vị trí trong một filter. Khi client kiểm soát những khóa này thay vì chỉ kiểm soát **giá trị cần tìm**, ngữ nghĩa truy vấn có thể thay đổi.

Điều đặc biệt ở đây là injection **không cần dấu nháy đơn hay chuỗi SQL**. JSON phân biệt string, number, boolean, null, array và object. Một thuộc tính mà ứng dụng kỳ vọng là **string** nhưng lại nhận **object** có khóa dạng toán tử có thể vượt ranh giới từ dữ liệu sang cú pháp truy vấn NoSQL.

Bài thuộc chương **NoSQL injection** trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, nghiên cứu rủi ro injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Trọng tâm bài là **cú pháp JSON và toán tử truy vấn NoSQL**, cùng parameterization theo nghĩa xây dựng cấu trúc truy vấn an toàn, input validation, kiểm soát quyền, phòng thủ theo ngữ cảnh và kiểm thử. Không có cú pháp placeholder SQL phổ quát áp dụng nguyên xi cho mọi NoSQL engine.

Sau bài học, bạn có thể:

- Giải thích vì sao **object JSON** khác một **string chứa ký tự `$`**.
- Xác định nơi JSON từ request có thể bị database hiểu thành toán tử filter, update hoặc aggregation.
- Phân biệt **operator injection**, **mass assignment**, **authorization bypass** và **regex-based resource exhaustion**.
- Dùng schema validation và **query shape do server kiểm soát** trong Node.js/MongoDB hoặc Python/PyMongo.
- Thiết kế filter động có giới hạn, kiểm thử dữ liệu sai kiểu và bảo vệ quyền theo tenant.

## 2. JSON là dữ liệu, nhưng object có thể mang ngữ nghĩa truy vấn

Một payload JSON gồm nhiều kiểu dữ liệu:

~~~json
{
  "email": "member@example.test",
  "active": true,
  "page": 2,
  "tags": ["security", "database"],
  "options": {"theme": "dark"},
  "middleName": null
}
~~~

Theo hợp đồng API, `email` có thể phải là string, `active` là boolean, `page` là integer. Những kiểu này là một phần quan trọng của **trust boundary**.

Với MongoDB, một filter do ứng dụng dựng như:

~~~javascript
const filter = {
  email: "member@example.test",
  active: true
};
const user = await db.collection("users").findOne(filter);
~~~

có nghĩa là tìm bản ghi có email bằng giá trị literal và active là true. Nhưng MongoDB cũng dùng **query operators** trong object:

~~~javascript
// Do code phía server định nghĩa: tìm tuổi lớn hơn 18.
const filter = { age: { $gt: 18 } };
~~~

`$gt` là tên khóa JSON hợp lệ và có ngữ nghĩa đặc biệt khi MongoDB diễn giải object này như **query filter**. Một object có thể là dữ liệu thông thường trong ngữ cảnh này, nhưng là **ngôn ngữ truy vấn** ở ngữ cảnh khác.

| Biểu diễn | Kiểu JSON | Khi dùng làm giá trị email trong filter MongoDB |
| --- | --- | --- |
| `"alice@example.test"` | String | So sánh với chuỗi literal. |
| `"$ne"` | String | So sánh với chuỗi có nội dung `$ne`; không phải operator. |
| `{"$ne": null}` | Object | Có thể được hiểu là điều kiện email khác null. |
| `{"$in": ["a", "b"]}` | Object | Có thể được hiểu là điều kiện thuộc tập. |
| `["alice@example.test"]` | Array | Sai kiểu nếu hợp đồng chỉ nhận string. |
| `null` | Null | Khác string và có semantics truy vấn cần xử lý riêng. |

**Không chống NoSQL injection bằng việc cấm mọi dấu `$` trong nội dung string.** Một username hoặc ghi chú có thể chứa ký tự đó. Cần kiểm soát **kiểu**, **vị trí cấu trúc** và **ngữ nghĩa ở sink**.

## 3. Ví dụ cốt lõi: object thay thế string

Giả sử API tra cứu tài khoản nhận body:

~~~json
{
  "email": "alice@example.test"
}
~~~

Một triển khai thiếu kiểm tra kiểu:

~~~javascript
// KHÔNG AN TOÀN: chưa kiểm tra kiểu email.
app.post("/lookup", async (req, res) => {
  const user = await db.collection("users").findOne({
    email: req.body.email
  });
  res.json({ found: Boolean(user) });
});
~~~

Nếu JSON parser biến `req.body.email` thành object:

~~~json
{
  "email": {
    "$ne": null
  }
}
~~~

thì driver có thể chuyển điều kiện từ **so sánh email với string** sang **so sánh khác null**. Nếu truy vấn hoặc logic phía sau không ràng buộc đúng quyền, tập kết quả hoặc bản ghi được chọn có thể khác ý định. Đây là **ví dụ cơ chế trên MongoDB**, không phải khẳng định mọi NoSQL driver/ODM có hành vi như nhau.

### 3.1. Ranh giới bị phá vỡ

~~~mermaid
flowchart TD
    A["HTTP JSON: email được kỳ vọng là string"] --> B["Parser tạo JavaScript value"]
    B --> C{"Có kiểm tra schema?"}
    C -->|"Không"| D["Raw object được đưa vào MongoDB filter"]
    D --> E["MongoDB diễn giải $ne / $in thành operator"]
    E --> F["Truy vấn có nghĩa khác hợp đồng"]
    C -->|"Có: email phải là string"| G["Từ chối object hoặc array"]
    G --> H["Server tự dựng filter cố định"]
    H --> I["Email chỉ là giá trị dữ liệu"]
~~~

JSON parser đang thực hiện đúng nhiệm vụ; lỗi nằm ở **ứng dụng cho phép nguồn không tin cậy quyết định hình dạng query operator**.

### 3.2. Sửa bằng kiểm tra kiểu và filter cố định

~~~javascript
app.post("/lookup", async (req, res) => {
  const email = req.body?.email;

  if (typeof email !== "string" ||
      email.length < 1 ||
      email.length > 254) {
    return res.status(400).json({ error: "Invalid email" });
  }

  // Toán tử $eq do server quyết định.
  const user = await db.collection("users").findOne({
    email: { $eq: email }
  });

  return res.json({ found: Boolean(user) });
});
~~~

Một string chứa `$` hoặc dấu nháy vẫn giữ vai trò dữ liệu nếu đúng hợp đồng. Một object có key `$ne` bị từ chối vì sai kiểu. Cách dùng `{ email: email }` cũng phù hợp sau khi **kiểm tra email là string**. Bọc trong `$eq` làm rõ ý định, không thay thế validation.

## 4. Đường đi dữ liệu: body, query string và parser

Operator injection có thể đi qua JSON body, query string, form, GraphQL variables, WebSocket message, event hoặc file import.

Ví dụ query string:

~~~text
email[$ne]=x
~~~

Tùy **query-string parser** được cấu hình, đầu vào có thể giữ nguyên thành một key string `"email[$ne]"` hoặc trở thành object lồng nhau chứa key `$ne`. **Không phải framework nào cũng parse dấu ngoặc thành object**; phải xác minh middleware/phiên bản đang dùng.

Do đó cần:

1. Xác định media type và parser của từng endpoint.
2. Định nghĩa schema **sau parse**, không dựa vào kiểu mà giao diện client dự định gửi.
3. Từ chối object/array ở trường yêu cầu scalar.
4. Không decode/parse lại nhiều lần nếu hợp đồng không khai báo lớp encoding lồng nhau.
5. Kiểm soát duplicate keys, nested depth, array length và field không khai báo.

**Frontend validation không đủ** vì HTTP client khác có thể gửi request mà không chạy JavaScript validation của giao diện.

## 5. Các toán tử có thể làm thay đổi ngữ nghĩa

Tác động của operator phụ thuộc vị trí: filter, aggregation expression, update document hay pipeline.

| Operator hoặc cấu trúc | Ý nghĩa minh họa | Rủi ro nếu client kiểm soát ngoài hợp đồng |
| --- | --- | --- |
| `$ne` | Khác một giá trị | Thay exact match bằng điều kiện khác. |
| `$gt`, `$gte`, `$lt`, `$lte` | So sánh khoảng | Chuyển exact match sang so sánh phạm vi. |
| `$in`, `$nin` | Thuộc hoặc không thuộc tập | Mở rộng hoặc thay đổi tập bản ghi. |
| `$or`, `$and`, `$nor` | Ghép các điều kiện | Thay logic bộ lọc cấp cao nếu raw query được chấp nhận. |
| `$regex`, `$options` | So khớp biểu thức chính quy | Mở rộng semantics hoặc gây tải tài nguyên. |
| `$exists` | Kiểm tra field tồn tại | Thay kiểm tra nội dung bằng kiểm tra sự hiện diện. |
| `$expr` | Cho phép aggregation expression trong filter | Tạo biểu thức phức tạp ngoài chức năng dự kiến. |
| `$where` | JavaScript server-side ở phiên bản/cấu hình có hỗ trợ | Không cho client kiểm soát code/biểu thức thực thi. |
| `$set`, `$unset`, `$inc` | Toán tử cập nhật | Thay đổi field hoặc hành động cập nhật ngoài hợp đồng. |

**Các operator không tự xấu.** MongoDB dùng chúng hợp lệ hàng ngày. Lỗi là **client được quyền quyết định những operator/field mà API không cho phép**.

Ví dụ ứng dụng có chức năng lọc tuổi tối thiểu: code tự tạo `$gte` nhưng client chỉ điều khiển số tuổi hợp lệ.

~~~javascript
function buildAgeFilter(minAge) {
  if (!Number.isInteger(minAge) || minAge < 0 || minAge > 120) {
    throw new Error("Invalid minAge");
  }
  return { age: { $gte: minAge } };
}
~~~

## 6. Không truyền raw filter hoặc nguyên request body vào database

Anti-pattern:

~~~javascript
// KHÔNG AN TOÀN: client điều khiển toàn bộ query filter.
const records = await db.collection("orders")
  .find(req.body.filter)
  .toArray();
~~~

API chỉ cần `status` và `createdAfter` thì nên dựng filter từ những field này:

~~~javascript
function parseSearchRequest(body) {
  if (body === null ||
      typeof body !== "object" ||
      Array.isArray(body)) {
    throw new Error("Invalid request");
  }

  const { status, createdAfter } = body;
  if (!["NEW", "PAID", "SHIPPED"].includes(status)) {
    throw new Error("Unsupported status");
  }

  let fromDate = null;
  if (createdAfter !== undefined) {
    if (typeof createdAfter !== "string") {
      throw new Error("Invalid createdAfter");
    }
    fromDate = new Date(createdAfter);
    if (!Number.isFinite(fromDate.getTime())) {
      throw new Error("Invalid date");
    }
  }
  return { status, fromDate };
}

const { status, fromDate } = parseSearchRequest(req.body);
const filter = {
  tenantId: authenticatedTenantId,
  status: { $eq: status }
};
if (fromDate !== null) {
  filter.createdAt = { $gte: fromDate };
}
const orders = await db.collection("orders")
  .find(filter, { projection: { _id: 1, status: 1, createdAt: 1 } })
  .limit(100)
  .toArray();
~~~

Trong hệ thống thực tế, hãy dùng validation nghiêm ngặt cho **định dạng ngày**, field dư, phạm vi thời gian, pagination và quyền xem. `Object.assign({}, req.body.filter)` hay spread syntax **không phải sanitizer**, chỉ sao chép cấu trúc chưa tin cậy.

### 6.1. Filter động được phép qua DSL nhỏ

Thay vì chấp nhận cú pháp MongoDB tùy ý, định nghĩa hợp đồng filter:

~~~json
{
  "field": "price",
  "operator": "gte",
  "value": 100
}
~~~

Ánh xạ trường và toán tử từ allowlist do server định nghĩa:

~~~javascript
const allowedFields = new Set(["price", "quantity"]);
const allowedOperators = new Map([
  ["eq", "$eq"],
  ["gte", "$gte"],
  ["lte", "$lte"]
]);

function buildNumericFilter(input) {
  if (!input || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new Error("Invalid filter");
  }

  const field = input.field;
  const op = allowedOperators.get(input.operator);
  const value = input.value;

  if (!allowedFields.has(field) || op === undefined) {
    throw new Error("Unsupported filter");
  }
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new Error("Invalid numeric value");
  }
  return { [field]: { [op]: value } };
}
~~~

Có thể hạn chế operator **riêng theo từng field**. Trường `price` có thể chấp nhận khoảng, trong khi `quantity` chỉ cho phép so sánh bằng. Tránh để filter nested của client làm mất điều kiện tenant ở cấp cao.

## 7. MongoDB Node.js driver: lọc và cập nhật

Driver nhận JavaScript object như **cấu trúc truy vấn**, không biết API nghiệp vụ kỳ vọng email string nếu code không xác nhận.

### 7.1. Tìm tài khoản theo email

~~~javascript
async function getProfileByEmail(collection, email, tenantId) {
  if (typeof email !== "string" ||
      email.length < 1 ||
      email.length > 254) {
    throw new Error("Invalid email");
  }
  if (typeof tenantId !== "string" || tenantId.length < 1) {
    throw new Error("Invalid tenant context");
  }

  return collection.findOne(
    {
      tenantId: { $eq: tenantId },
      email: { $eq: email }
    },
    {
      projection: {
        _id: 1,
        email: 1,
        displayName: 1
      }
    }
  );
}
~~~

`tenantId` phải được lấy từ ngữ cảnh xác thực phía server. Projection hẹp giảm dữ liệu trả về không cần thiết, nhưng không thay thế authorization theo field.

### 7.2. Cập nhật: server sở hữu operator

~~~javascript
// KHÔNG AN TOÀN: update object đến trực tiếp từ client.
await profiles.updateOne(
  { _id: requestedId },
  req.body.update
);
~~~

Một thiết kế phù hợp hơn:

~~~javascript
async function renameProfile(profiles, profileId, tenantId, body) {
  if (!body || typeof body !== "object" ||
      Array.isArray(body)) {
    throw new Error("Invalid body");
  }

  const name = body.displayName;
  if (typeof name !== "string" ||
      name.length < 1 ||
      name.length > 100) {
    throw new Error("Invalid displayName");
  }

  const result = await profiles.updateOne(
    { _id: profileId, tenantId },
    { $set: { displayName: name } }
  );
  return result.matchedCount === 1;
}
~~~

`$set` và field `displayName` do code server xác định; client chỉ có thể chọn tên hiển thị hợp lệ. Nếu một API copy toàn bộ body vào `$set`, client có thể sửa `role`, `ownerId` hoặc `isAdmin`: đó còn có thể là **mass assignment** hoặc **broken access control**. Cần phân biệt các lỗi chứ không gộp mọi cập nhật sai vào operator injection.

## 8. Mongoose/ODM: schema và sanitizeFilter có giới hạn

Mongoose cung cấp schema, casting, validator và tùy chọn xử lý query filter. Hành vi phụ thuộc phiên bản/cấu hình; không nên giả định mọi phiên bản tự chặn object có operator.

~~~javascript
async function findUserByEmail(UserModel, rawEmail, tenantId) {
  if (typeof rawEmail !== "string" ||
      rawEmail.length < 1 ||
      rawEmail.length > 254) {
    throw new Error("Invalid email");
  }

  return UserModel.findOne({
    tenantId,
    email: { $eq: rawEmail }
  }).select("_id email displayName");
}
~~~

Những điểm cần lưu ý:

- **Schema casting** có thể chuyển đổi input; đừng dùng casting làm bằng chứng body JSON đúng hợp đồng. Kiểm tra scalar, object và array tại API boundary.
- Mongoose có tính năng **`sanitizeFilter`** trong những phiên bản hỗ trợ, nhằm hạn chế một số trường hợp selector injection. Cần đọc tài liệu phiên bản/cấu hình thực tế; nó **không thay thế type validation hoặc authorization**.
- **`strictQuery`** liên quan cách xử lý field không có trong schema, **không phải lớp chống operator injection tổng quát**; giá trị mặc định có thể thay đổi giữa các phiên bản.
- Aggregation pipeline và update dùng APIs/semantics riêng; cơ chế filter sanitization không nhất thiết bao phủ toàn bộ.
- Field hỗ trợ `Mixed` hoặc object tự do đòi hỏi một schema kiểm soát riêng nếu sẽ được dùng như query.

ODM giúp giảm một số lỗi, nhưng trách nhiệm quyết định **ai được điều khiển cấu trúc truy vấn và ai được xem/sửa dữ liệu** vẫn thuộc ứng dụng.

## 9. Python/PyMongo: kiểm tra kiểu trước khi tạo dict filter

Khi parse JSON trong Python, object thường trở thành `dict` và array trở thành `list`. Anti-pattern:

~~~python
# KHÔNG AN TOÀN: client cung cấp cả filter.
raw_filter = request.get_json()["filter"]
user = db.users.find_one(raw_filter)
~~~

Giải pháp đơn giản cho field string:

~~~python
def find_user_by_email(users, payload, tenant_id):
    if type(payload) is not dict:
        raise ValueError("Expected JSON object")

    email = payload.get("email")
    if type(email) is not str or not (1 <= len(email) <= 254):
        raise ValueError("Invalid email")

    # tenant_id đến từ phiên/token đã xác thực phía server.
    return users.find_one(
        {"tenant_id": tenant_id, "email": {"$eq": email}},
        {"_id": 1, "email": 1, "display_name": 1}
    )
~~~

Không cần cấm ký tự `$` trong string; cần chặn object `{"$ne": null}` ở field chỉ nhận string. Với ứng dụng lớn, dùng JSON Schema/Pydantic/Marshmallow hoặc validator tương đương có cấu hình rõ về coercion và field dư.

### 9.1. Với số và danh sách, kiểm tra đúng kiểu

~~~python
def parse_page_size(payload):
    value = payload.get("limit", 20)
    # bool là subclass của int trong Python.
    if type(value) is not int or not (1 <= value <= 100):
        raise ValueError("Invalid limit")
    return value
~~~

Với `$in`, server cần xác định operator; client chỉ cung cấp **danh sách giá trị** đã giới hạn kiểu, độ dài và phần tử. Trường hợp danh sách rỗng cần semantics rõ ràng. Không nhận raw object operator thay cho danh sách thông thường.


## 10. $regex: thay đổi semantics và tiêu hao tài nguyên

Một trường tìm kiếm có thể chủ đích hỗ trợ regex. Nhưng cần phân biệt:

1. **Operator injection:** client gửi object `{"$regex": "..."}` trong field vốn chỉ được nhận string exact-match.
2. **Regex pattern semantics:** ứng dụng nhận một string nhưng dùng nó như regex pattern, khiến các ký tự metacharacter đổi nghĩa tìm kiếm.
3. **Resource exhaustion:** pattern phức tạp hoặc truy vấn không sử dụng index thích hợp khiến CPU/IO tăng cao.

Nếu API chỉ yêu cầu tìm tên theo literal text, tránh dùng thẳng string đó như regex:

~~~javascript
// RỦI RO khi hợp đồng chỉ định tìm substring literal.
const result = await products.find({
  name: { $regex: req.body.keyword }
}).toArray();
~~~

Giải pháp tốt nhất có thể là dùng **exact match `$eq`**, full-text search hoặc một search engine phù hợp. Nếu cần substring search bằng regex, hãy escape **ký tự đặc biệt của regex** và giới hạn chiều dài:

~~~javascript
function escapeRegExp(value) {
  const meta = new Set([
    "\\", ".", "*", "+", "?", "^", "$",
    "{", "}", "(", ")", "|", "[", "]"
  ]);
  return [...value].map(ch => meta.has(ch) ? "\\" + ch : ch).join("");
}

function buildLiteralContainsFilter(keyword) {
  if (typeof keyword !== "string" ||
      keyword.length < 1 ||
      keyword.length > 80) {
    throw new Error("Invalid keyword");
  }

  return {
    name: {
      $regex: escapeRegExp(keyword),
      $options: "i"
    }
  };
}
~~~

Hàm escape trên bảo đảm các metacharacter được hiểu là literal trong regex pattern. Tuy nhiên, **tìm substring có thể không dùng index hiệu quả**, nên cần giới hạn số kết quả, timeout/giám sát và lựa chọn index phù hợp. Nếu nghiệp vụ thật sự cho phép client cung cấp regex expression, cần một hợp đồng khác với giới hạn cú pháp và chi phí chặt chẽ.

**Lưu ý:** Regex pattern injection khác với JSON operator injection ở tầng object: cả hai cần được giải quyết, nhưng cách phòng vệ khác nhau.

## 11. $where, $expr và các biểu thức mạnh

Một số hệ MongoDB cho phép biểu thức phức tạp hơn so sánh giá trị. `$expr` hỗ trợ biểu thức aggregation trong query filter; `$where` liên quan JavaScript server-side ở phiên bản/cấu hình có hỗ trợ. Không nên nhận biểu thức đó nguyên vẹn từ client nếu API chỉ phục vụ nghiệp vụ giới hạn.

~~~json
{
  "filter": {
    "$expr": {
      "$gt": ["$total", 100]
    }
  }
}
~~~

Đây là một query shape có thể hợp lệ **nếu server tự định nghĩa**, nhưng cho phép client tự chọn `$expr`, field path, expression và operator có thể vượt ngoài khả năng tìm kiếm được cấp. Không cho client truyền JavaScript expression vào `$where` hoặc API thực thi code phía database.

Các lựa chọn tốt hơn:

- Sử dụng DSL giới hạn với schema, ánh xạ field/operator thành các cấu trúc cho phép.
- Kiểm tra quyền truy cập field, tài nguyên và tenant.
- Giới hạn độ sâu, số điều kiện, số phần tử và kích thước truy vấn.
- Tránh hoặc vô hiệu hóa tính năng thực thi JavaScript server-side nếu hệ thống không cần và DBMS hỗ trợ lựa chọn đó.
- Dùng quyền database tối thiểu, giới hạn thời gian/tài nguyên và giám sát truy vấn tốn chi phí.

Không nên hiểu “có `$expr`” là lỗ hổng: **lỗi phụ thuộc quyền điều khiển cấu trúc biểu thức**.

## 12. Aggregation pipeline và dynamic update là các sink riêng

NoSQL injection không chỉ xuất hiện ở `find`/`findOne`. Nhiều API nhận **mảng các pipeline stage** hoặc **update document**. Nếu nhận nguyên nội dung client, chương trình cho phép client định nghĩa cách database xử lý.

### 12.1. Aggregation pipeline

~~~javascript
// KHÔNG AN TOÀN: client định nghĩa các aggregation stages.
const result = await collection
  .aggregate(req.body.pipeline)
  .toArray();
~~~

Pipeline có thể chứa `$match`, `$group`, `$project`, `$lookup` và các stage khác tùy DBMS/quyền. Đừng cho client tự chọn collection liên kết, field cần xuất, hoặc stage có tác dụng phụ.

Thay bằng pipeline cố định:

~~~javascript
async function countOrdersByStatus(orders, tenantId, status) {
  if (!["NEW", "PAID", "SHIPPED"].includes(status)) {
    throw new Error("Invalid status");
  }

  return orders.aggregate([
    {
      $match: {
        tenantId: { $eq: tenantId },
        status: { $eq: status }
      }
    },
    {
      $group: {
        _id: "$status",
        count: { $sum: 1 }
      }
    }
  ]).toArray();
}
~~~

Server kiểm soát stage, operator và group key. Client chỉ điều khiển status theo enum hợp lệ. Với aggregation lớn, nên có quyền, giới hạn kết quả và giới hạn tài nguyên riêng.

### 12.2. Update operator, field và update pipeline

~~~javascript
// KHÔNG AN TOÀN khi request body chứa update operator tùy ý.
await users.updateOne(
  { _id: requestedId },
  req.body
);

// TỐT HƠN: server quyết định operator/field cần cập nhật.
await users.updateOne(
  { _id: requestedId, tenantId: authenticatedTenantId },
  { $set: { displayName: validatedDisplayName } }
);
~~~

Cần phân biệt:

- **Operator injection:** client điều khiển cấu trúc hoặc phép cập nhật.
- **Mass assignment:** client sửa field không được cấp phép, ví dụ `isAdmin` hay `ownerId`.
- **Broken authorization:** client tác động tới document không thuộc quyền.

Các vấn đề này có thể xuất hiện cùng nhau nhưng phải được review và khắc phục riêng. Không nên giả định filter sanitization tự áp dụng đầy đủ cho update object hoặc update pipeline.

## 13. Bảo vệ tenant: đừng để raw filter ghi đè điều kiện quyền

Một lỗi khi kết hợp filter:

~~~javascript
const filter = {
  tenantId: authenticatedTenantId,
  ...req.body.filter
};
~~~

Nếu raw filter có key `tenantId`, phần spread sau cùng có thể **ghi đè giá trị tenant** do server xác định. Việc kiểm soát query shape vì vậy liên quan trực tiếp tới bảo vệ dữ liệu chéo tenant.

Cách tốt hơn là chỉ lấy những giá trị được phép rồi server tự dựng filter:

~~~javascript
const status = req.body?.status;

if (!["NEW", "PAID"].includes(status)) {
  throw new Error("Invalid status");
}

const filter = {
  tenantId: { $eq: authenticatedTenantId },
  status: { $eq: status }
};
~~~

Với API có filter phức tạp, có thể ghép biểu thức do server tạo bằng `$and` và `$or`, nhưng phải kiểm chứng **mọi nhánh** đều giữ đúng phạm vi tenant. Đưa một raw filter của client vào `$and` chưa làm filter đó an toàn: nó vẫn có thể chọn field nhạy cảm, làm truy vấn rất đắt hoặc yêu cầu điều kiện ngoài nghiệp vụ.

### 13.1. Operator injection không giống IDOR/BOLA

Truy vấn sau có thể hoàn toàn **không bị operator injection**, nhưng vẫn đọc dữ liệu của người khác nếu thiếu điều kiện quyền:

~~~javascript
const doc = await documents.findOne({ _id: requestedId });
~~~

Đây có thể là **broken object-level authorization**. Ngược lại, một query có tenant filter vẫn có thể gặp operator injection ở một field khác nếu client được điều khiển object selector. Hai biện pháp **query-shape control** và **authorization** phải cùng tồn tại.

## 14. Defense in depth cho JSON operator injection

| Lớp | Giúp bảo vệ gì? | Không thay thế được gì? |
| --- | --- | --- |
| JSON parser nghiêm ngặt | Chuyển raw bytes thành giá trị có kiểu; áp giới hạn kích thước/độ sâu. | Không biết operator nào được nghiệp vụ cho phép. |
| Schema/type validation | Từ chối object thay cho string, giới hạn enum/list và field lạ. | Không tự giới hạn quyền truy cập. |
| Query builder do server kiểm soát | Giữ field/operator/pipeline stage trong tập cho phép. | Query hợp lệ vẫn có thể sai tenant. |
| Cấu hình ODM/driver | Sanitization/casting và API phù hợp theo phiên bản. | Không bảo đảm mọi đường query và quyền đều đúng. |
| Authorization | Kiểm tra actor, tenant, target, field và action. | Không biến raw selector của client thành an toàn. |
| Least privilege | Giảm phạm vi quyền đọc/ghi ở database account. | Không ngăn mọi rò rỉ trong phạm vi quyền đã cấp. |
| Rate/size/time limits | Giảm tác động của regex/aggregation/input tốn tài nguyên. | Không sửa nguyên nhân operator injection. |
| Audit/monitoring | Phát hiện truy vấn/cập nhật bất thường và hỗ trợ điều tra. | Không thay thế phòng vệ ở sink. |

### 14.1. Kiểm tra schema tốt hơn blacklist chung chung

Một số ứng dụng lặp qua JSON và xóa mọi key bắt đầu bằng `$`. Cách này có thể giảm rủi ro trong trường hợp cụ thể nhưng **không phải lời giải đầy đủ**: nó dễ làm hỏng object dữ liệu hợp lệ, có thể bỏ sót đường xử lý khác và không kiểm tra quyền đối với field.

Nếu chức năng chỉ yêu cầu email string:

1. Parse JSON theo media type với giới hạn tài nguyên.
2. Xác nhận body là object và kiểm tra schema.
3. Yêu cầu `email` là string, không phải object/array.
4. Xử lý field thừa theo chính sách rõ ràng.
5. Dựng filter cố định, không copy raw input thành query object.
6. Thực thi với ngữ cảnh actor/tenant đã xác thực.

Khi cần nhận object nghiệp vụ, định nghĩa schema cho **từng trường con**, thay vì cấm mọi ký tự `$` trong toàn bộ dữ liệu.

### 14.2. Canonicalization không thay thế query-shape validation

Trim chuỗi, normalize Unicode và URL decode chỉ có ý nghĩa khi được hợp đồng quy định. Chúng **không biến object chứa query operator thành string**. Cần thống nhất giữa proxy/framework/parser và validate đúng **giá trị đã parse mà sink sẽ dùng**.

## 15. JSON Schema và validator ở API boundary

Một schema đơn giản cho API tra cứu theo email:

~~~json
{
  "type": "object",
  "properties": {
    "email": {
      "type": "string",
      "minLength": 1,
      "maxLength": 254
    }
  },
  "required": ["email"],
  "additionalProperties": false
}
~~~

Schema này sẽ loại bỏ `{"email":{"$ne":null}}` vì `email` không phải string, nếu validator thực thi đúng theo cấu hình. Nó cũng từ chối array và field không khai báo. Schema này **không xác minh đầy đủ cú pháp địa chỉ email** và không tự quyết định caller có quyền tra cứu user hay không.

Cần xem xét các tùy chọn của validator:

- Có **type coercion** tự động không?
- Có **remove unknown fields** thay vì từ chối không?
- Đối tượng null hoặc array ở root được xử lý thế nào?
- Có thực sự áp dụng `additionalProperties: false` không?
- Các kiểu số nguyên và giới hạn độ dài có được hiểu giống nhau ở các tầng không?

Một validator được gọi nhưng cấu hình sai chưa phải bảo vệ đáng tin.

### 15.1. Duplicate keys và parser differential

Các điểm nên quy định rõ:

- Nếu JSON có **hai key trùng tên**, parser lấy giá trị đầu/cuối hay báo lỗi?
- Các tầng proxy, service và consumer có nhất quán cách parse không?
- Giới hạn độ sâu nested object, số item của array và tổng request size là bao nhiêu?
- Có bước tự parse một string thành JSON object lần nữa dù hợp đồng không khai báo không?
- Field chưa khai báo bị từ chối hay bỏ qua, có thể làm thay đổi quyết định quyền không?

Những kiểm soát này xử lý **parser mismatch và cạn kiệt tài nguyên**. Root cause của operator injection vẫn là **đưa cấu trúc object chưa tin cậy vào query language**.

## 16. Kiểm thử JSON operator injection

Kiểm thử trong môi trường được phép và với dữ liệu giả lập. Đánh giá cả **filter cuối cùng gửi đến driver** và **dữ liệu thực tế được truy cập/cập nhật**.

| Ca thử | Đầu vào hoặc tình huống | Kết quả mong muốn |
| --- | --- | --- |
| Email string hợp lệ | `{"email":"alice@example.test"}` | Tìm exact value và giữ đúng quyền. |
| String chứa `$ne` | `{"email":"$ne"}` | Xử lý như literal string, không thành operator. |
| Email là object | `{"email":{"$ne":null}}` | Từ chối kiểu không hợp lệ trước DB call. |
| Email là array | `{"email":["alice@example.test"]}` | Từ chối vì sai kiểu. |
| Raw filter | `{"filter":{"$or":[]}}` | Không chấp nhận khi hợp đồng không cho phép. |
| Query-string nested | `email[$ne]=x` | Parser/schema xử lý nhất quán, không đến DB dưới dạng selector. |
| Field lạ hoặc tenant do client tự khai | Body có `role`, `tenantId` | Không ghi đè ngữ cảnh đã xác thực. |
| Regex keyword | String chứa metacharacter | Literal hoặc regex semantics đúng hợp đồng, có giới hạn tài nguyên. |
| Sort/projection tùy ý | Client chọn field nhạy cảm | Chỉ cho phép thuộc tính đã được cấp quyền. |
| Update object | Body có `$set`/`$inc` | Server tự dựng update, không sửa field ngoài quyền. |
| Truy cập chéo tenant | User A chọn tài nguyên B | Không đọc hoặc sửa B trái quyền. |
| Stored/second-order data | Object/string đi qua DB, queue, log | Sink mới vẫn kiểm tra kiểu và query shape. |
| Duplicate JSON key | Hai trường email trùng tên | Theo chính sách parser thống nhất, không bypass schema. |
| Body rất lớn | Array dài, object sâu, regex tốn tài nguyên | Có giới hạn/lỗi được kiểm soát, không side effect. |

### 16.1. Unit test quan sát filter thực tế

~~~javascript
const calls = [];
const fakeUsers = {
  async findOne(filter) {
    calls.push(filter);
    return null;
  }
};

async function safeFindUser(email, tenantId) {
  if (typeof email !== "string") {
    throw new TypeError("Email must be a string");
  }

  return fakeUsers.findOne({
    tenantId: { $eq: tenantId },
    email: { $eq: email }
  });
}

async function runChecks() {
  await safeFindUser("a@example.test", "tenant-a");

  if (calls.length !== 1 ||
      calls[0].email.$eq !== "a@example.test") {
    throw new Error("Wrong safe query");
  }

  try {
    await safeFindUser({ $ne: null }, "tenant-a");
    throw new Error("Object input must be rejected");
  } catch (err) {
    if (!(err instanceof TypeError)) throw err;
  }

  if (calls.length !== 1) {
    throw new Error("Database called for invalid input");
  }
}
~~~

Đây là **unit-test illustration**; trong test suite thật cần gọi `runChecks()` hoặc dùng assertion framework tương ứng. Mock test không thay thế integration test với MongoDB/ODM phiên bản triển khai thật.

### 16.2. Integration test đo side effect

~~~text
Arrange:
  - Tạo tenant A và B, mỗi tenant có tài khoản riêng.
  - Tạo giá trị string hợp lệ chứa ký tự "$" và dấu nháy.
Act:
  - Tra cứu bằng email string đúng schema.
  - Gửi email object có key "$ne" và email array.
  - Thử đọc/sửa tài nguyên tenant B dưới phiên user A.
Assert:
  - String hợp lệ được tìm dưới dạng literal.
  - Object/array sai kiểu bị từ chối trước database.
  - Không đọc/ghi dữ liệu tenant B trái quyền.
  - Audit và trạng thái database phản ánh đúng thao tác hợp lệ.
~~~

Một HTTP 400/403 không chứng minh không có thay đổi nếu DB đã ghi trước khi trả lỗi. Cần kiểm tra **trạng thái sau request**, phạm vi quyền và đường code đã được gọi.

## 17. Tình huống đăng nhập và tra cứu tài khoản

Một số hệ thống cũ có thể dựng filter đăng nhập trực tiếp từ JSON body. Nếu email/password được kỳ vọng string nhưng lại nhận object operator, ý nghĩa query có thể thay đổi. Tuy nhiên, **không khẳng định rằng một object đơn giản tự động vượt được mọi hệ thống đăng nhập**: tác động còn phụ thuộc logic password verification, session và ODM.

Thiết kế tốt hơn:

1. Yêu cầu email/password đúng kiểu string và giới hạn tài nguyên.
2. Tìm tài khoản bằng filter cố định, với giá trị đã kiểm tra kiểu.
3. Xác minh mật khẩu bằng thuật toán hash phù hợp phía server, không dùng raw query object làm phép kiểm tra thay cho password hashing.
4. Chỉ phát session/token sau khi toàn bộ điều kiện xác thực hoàn tất.
5. Áp dụng rate limits và audit mà không tiết lộ dữ liệu nhạy cảm qua lỗi.

Một query `findOne` có selector bị mở rộng có thể lấy document khác dự kiến; vì vậy phải phối hợp **chống operator injection với quy trình xác thực và authorization độc lập**.

## 18. Code review, phát hiện và khắc phục

### 18.1. Dấu hiệu cần tìm

- `find(req.body)` hoặc `findOne(req.body.filter)`.
- `aggregate(req.body.pipeline)`, raw update document hoặc update pipeline do client cung cấp.
- Object spread/`Object.assign` đưa raw field từ client vào filter đã có điều kiện tenant.
- Field kỳ vọng scalar nhưng không có type check trước khi chuyển đến driver.
- Dùng `Mixed`, object/array tùy ý khi không phải yêu cầu nghiệp vụ.
- Chọn field, dotted path, operator, sort hoặc projection bằng raw input.
- Chuyển toàn bộ body vào `$set` và chấp nhận field nhạy cảm.
- `$regex` hoặc `$expr` nhận dữ liệu chưa giới hạn.
- Parser/middleware ở các endpoint có cấu hình nested object khác nhau.
- Worker dùng lại dữ liệu lưu trong DB/queue/log làm query object mà không kiểm tra.

Với ODM, đọc code path thực tế và cấu hình/phiên bản, không suy luận từ tên một tính năng sanitization.

### 18.2. Khi phát hiện lỗ hổng

1. Xác định endpoint, source, parser, sink và query cuối cùng.
2. Đánh giá tác động đọc/ghi, quyền database account và phạm vi dữ liệu liên quan.
3. Sửa root cause bằng **typed schema và server-owned query shape**, không chỉ blacklist vài operator.
4. Rà soát authorization tenant/field/action, cập nhật và aggregation.
5. Thêm regression tests cho object operator, array, nested query, tenant chéo và stored data.
6. Kiểm tra audit, dữ liệu bị thay đổi, truy vấn bất thường và khả năng đối soát.
7. Đảm bảo lỗi không tiết lộ thông tin nội bộ của database.

Lọc tạm ở gateway có thể hữu ích để giảm rủi ro ngay, nhưng **không thay thế việc sửa tại code tạo query**.

## 19. Những ngộ nhận thường gặp

**“NoSQL không có SQL nên không thể injection.”** NoSQL vẫn có query language và interpreter. Injection nằm ở ranh giới dữ liệu–cú pháp, không phụ thuộc tên SQL.

**“Escape dấu nháy đơn là đủ.”** JSON operator injection thường khai thác **object key và type**, không cần dấu nháy SQL.

**“Chặn mọi ký tự $ là an toàn.”** Ký tự `$` trong string là dữ liệu. Phải kiểm tra **kiểu, vị trí và quyền dùng operator**.

**“Có Mongoose schema là miễn nhiễm.”** Schema/casting giúp giảm lỗi nhưng cần kiểm tra config, version, query/filter/update/aggregate APIs và authorization.

**“Sử dụng $eq là có thể tin toàn bộ body.”** `$eq` chỉ hữu ích khi giá trị đúng kiểu và không có đường khác nhận raw object hoặc pipeline.

**“Object không có key bắt đầu bằng $ thì luôn an toàn.”** Field vẫn có thể nhạy cảm, dotted path và nested structure cần chính sách; raw object vẫn có thể ghi đè điều kiện quyền.

**“Một trường options hợp lệ là object thì mọi object đều hợp lệ.”** Object nghiệp vụ cần schema nested riêng. Không được coi nó là MongoDB query object tùy ý.

**“Operator injection cũng chính là mọi lỗi phân quyền.”** Query có thể không bị operator injection nhưng vẫn đọc document ngoài tenant; cần authorization độc lập.

**“Regex được truyền dưới dạng dữ liệu thì không thể gây DoS.”** Pattern có ngữ nghĩa và chi phí riêng, cần giới hạn và tìm kiếm phù hợp.

**“Dữ liệu đọc từ database là nguồn tin cậy.”** Dữ liệu đã lưu có thể vẫn do client kiểm soát, cần được xử lý an toàn ở mỗi sink mới.

## 20. Checklist trước khi merge

1. **Source:** Có nhận JSON từ HTTP, query string, event, file, queue hoặc DB không?
2. **Parser:** Xử lý nested object, duplicate keys, size/depth limits và encoding ra sao?
3. **Schema:** Scalar thật sự là scalar, không nhận object/array ngoài hợp đồng?
4. **Field dư:** Có chính sách từ chối/bỏ qua nhất quán?
5. **Filter:** Server có tự dựng filter thay vì truyền raw object?
6. **Operator:** Tên field/operator được chọn từ allowlist có giới hạn?
7. **Complex query:** `$regex`, `$expr`, `$or` và pipeline có kiểm tra quyền và giới hạn tài nguyên?
8. **Update:** Operator/field cập nhật do server kiểm soát, ngăn mass assignment?
9. **Authorization:** Actor/tenant/target/field/action được kiểm tra tại ranh giới đáng tin?
10. **Driver/ODM:** Cấu hình theo phiên bản và đường raw API có được rà soát?
11. **Least privilege:** DB account chỉ có quyền cần thiết, tách quyền đọc/ghi nếu phù hợp?
12. **Second-order:** Dữ liệu từ DB/queue/log có bị diễn giải thành query object ở worker?
13. **Tests:** Có test object operator, array, nested field, tenant chéo và side effect thực tế?
14. **Monitoring:** Có audit/giám sát mà không log secrets hoặc render log thiếu an toàn?

## 21. Câu hỏi ôn tập

**Câu 1.** Vì sao `{"email":{"$ne":null}}` có thể nguy hiểm nếu API chỉ yêu cầu email string?

**Trả lời:** Vì email trở thành object chứa query operator, có thể thay exact match bằng điều kiện khác khi MongoDB diễn giải filter. Cần từ chối kiểu object và tự xây query shape tại server.

**Câu 2.** Chuỗi `"$ne"` có tự gây operator injection không?

**Trả lời:** Không. Đó là string literal. Nguy cơ chỉ xuất hiện khi cấu trúc object có khóa `$ne` đi vào vị trí MongoDB hiểu như query operator.

**Câu 3.** Có nên nhận raw `{"filter":{"$or":[...]}}` từ client để tăng tính linh hoạt?

**Trả lời:** Không nên với API nghiệp vụ thông thường. Hãy định nghĩa schema/DSL nhỏ, allowlist field/operator, ánh xạ tại server và kiểm tra quyền.

**Câu 4.** Nếu Mongoose hỗ trợ `sanitizeFilter`, còn cần kiểm tra email là string và tenant scope không?

**Trả lời:** Có. Sanitization có giới hạn theo phiên bản/API và không thay thế type validation hoặc authorization.

**Câu 5.** Vì sao truyền nguyên `req.body` vào `updateOne` có thể gây nhiều loại lỗi?

**Trả lời:** Client có thể điều khiển update operator, field được thay đổi và tài nguyên bị tác động. Đó có thể là operator injection, mass assignment và broken access control; cần DTO, field allowlist và server-side authorization.

**Câu 6.** Server cố định `$regex` nhưng pattern do client gửi. Có còn rủi ro không?

**Trả lời:** Có thể còn rủi ro về semantics tìm kiếm và tiêu hao tài nguyên. Cần chọn rõ literal/regex search, escape đúng ngữ cảnh, giới hạn kích thước/chi phí và dùng search index phù hợp.

## 22. Ghi nhớ

**JSON operator injection phát sinh khi object từ nguồn không tin cậy được trao vai trò tạo cú pháp NoSQL.** MongoDB dùng các operator như `$ne`, `$in`, `$or`, `$regex` hoặc `$expr` trong những ngữ cảnh cụ thể; bản thân ký tự `$` trong string không phải injection. Nguyên nhân gốc là ứng dụng **không giữ ranh giới giữa dữ liệu và cấu trúc truy vấn**.

Phòng vệ chính là **xác thực kiểu/schema sau parse, tự dựng filter/update/aggregation do server kiểm soát, allowlist field/operator và kiểm tra quyền actor/tenant/target**. Kết hợp giới hạn tài nguyên, least privilege, monitoring và kiểm thử direct/second-order injection để bảo vệ toàn bộ vòng đời dữ liệu. Tư duy này cũng áp dụng rộng hơn cho injection: mỗi interpreter phải nhận dữ liệu qua API đúng ngữ cảnh, không để nguồn thấp tin cậy tự quyết định cú pháp thực thi.
