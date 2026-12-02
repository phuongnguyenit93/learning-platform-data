# Reject unexpected operator: từ chối toán tử NoSQL ngoài hợp đồng

> **Chương:** NoSQL injection  
> **Bài học:** Reject unexpected operator  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi. Phạm vi module gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện tình huống **NoSQL operator injection**: một object bên ngoài được trình điều khiển hoặc DB hiểu như một toán tử truy vấn thay vì dữ liệu.
2. Phân biệt **toán tử do ứng dụng chủ động tạo** với **toán tử do client tự đưa vào**, kể cả khi tên toán tử nhìn có vẻ hợp lệ.
3. Thiết kế quy tắc **reject unexpected operator** trên toàn bộ cấu trúc đầu vào: trường được phép, kiểu dữ liệu, độ sâu, toán tử, phạm vi và ngữ nghĩa.
4. Viết API MongoDB dùng **schema/DSL có giới hạn**, trong đó server dựng filter, sort, projection và update từ lựa chọn đã kiểm tra.
5. Hiểu những điểm rủi ro khác nhau ở filter, update document, aggregation pipeline, regular expression và dữ liệu được lưu rồi sử dụng lại.
6. Kiểm thử giá trị hợp lệ, object có toán tử ngoài dự kiến, sai kiểu, parser bất đồng, phân quyền, hiệu năng và hành vi ở database thật.

## 1. Reject unexpected operator nghĩa là gì?

Trong nhiều NoSQL database, bộ lọc truy vấn có thể được biểu diễn bằng một **cấu trúc dữ liệu** như object JSON/BSON. Tên trường và cấu trúc lồng nhau được DBMS diễn giải để xác định phép so sánh, nhóm điều kiện, biểu thức hoặc thao tác cập nhật.

Ví dụ với MongoDB, một filter do **server chủ động xây dựng**:

```javascript
const filter = {
  tenantId: authorizedTenantId,
  status: "paid",
  totalCents: { $gte: 10000 }
};

const orders = await db.collection("orders")
  .find(filter)
  .toArray();
```

Trong filter trên, `$gte` là toán tử “lớn hơn hoặc bằng”, và vì do ứng dụng tạo ra theo một chức năng đã định, **việc tồn tại toán tử không tự động là lỗ hổng**.

Nguy cơ xuất hiện khi server cho phép dữ liệu ngoài quyết định **tên toán tử hoặc cấu trúc query không được hợp đồng API cho phép**. Ví dụ API yêu cầu `username` là chuỗi, nhưng lại chấp nhận một object có `$ne` rồi gửi object ấy vào filter.

**Reject unexpected operator** nghĩa là **từ chối toàn bộ request** nếu có toán tử, trường điều khiển hoặc cấu trúc ngoài tập được phép trong ngữ cảnh đó. Không chỉ xóa vài key bắt đầu bằng `$` rồi cho phần còn lại đi tiếp, vì phép xóa âm thầm có thể đổi ý nghĩa yêu cầu và bỏ sót đường diễn giải khác.

Ở lớp API, câu hỏi cần trả lời là: **client được phép gửi dữ liệu gì, còn DB query language phải do ai kiểm soát?** Mặc định, câu trả lời an toàn là client gửi **giá trị và những lựa chọn hữu hạn**, còn ứng dụng xây **cấu trúc truy vấn**.

## 2. Bối cảnh: toán tử NoSQL không giống ký tự SQL

SQL injection truyền thống thường được minh họa bằng phép nối chuỗi vào SQL. NoSQL injection có thể xuất hiện **ngay cả khi code không nối chuỗi câu truy vấn nào**.

```text
HTTP JSON / query parameter / file import
                    |
                    v
          Parser tạo string/object
                    |
                    v
           Service tạo DB filter
                    |
          +---------+----------+
          |                    |
          v                    v
  Dùng object client      Server xác định field/operator
  làm query structure     và dùng giá trị đã validate
          |                    |
          v                    v
 NoSQL parser có thể      DB chỉ nhận DSL do server
 hiểu $ne/$or/...         kiểm soát
          |                    |
          v                    v
 Logic truy vấn ngoài     Logic truy vấn đúng hợp đồng
 phạm vi mong muốn
```

Vì nhiều API database nhận object cấu trúc thay vì một câu SQL string, **operator injection** có thể là một dạng *structure injection*: dữ liệu đi qua JSON parser vẫn là object “hợp lệ về cú pháp”, nhưng khi được truyền tới database, các key của object lại được hiểu như chỉ thị truy vấn.

Hệ quả quan trọng:

- **JSON.parse không thực thi JavaScript**, nhưng object nó tạo ra có thể bị một API khác hiểu như filter DSL.
- **Cấm dấu nháy hoặc dấu chấm phẩy** không phải biện pháp chính chống NoSQL operator injection.
- **Một giá trị đã qua parse** chưa chắc là giá trị đúng kiểu mà chức năng cần. Nếu đòi username là string, object lồng `$ne` không được chấp nhận.
- Các DBMS “NoSQL” có grammar rất khác nhau. Bài dùng **MongoDB** làm ví dụ trung tâm; không suy rằng mọi toán tử hoặc API tồn tại giống hệt ở Redis, Elasticsearch, CouchDB, Cassandra hay graph database.

## 3. Tình huống mẫu: username phải là string, không phải query object

Giả sử endpoint chỉ có nhiệm vụ tìm thông tin hồ sơ công khai theo một `username`.

### 3.1. Mẫu code dễ bị lỗi kiểu và operator injection

```javascript
// req.body nhận dữ liệu JSON đã parse từ client.
const user = await db.collection("users").findOne({
  username: req.body.username
});
```

Nếu người gửi cung cấp:

```json
{
  "username": "alice"
}
```

thì filter tương đương:

```javascript
{ username: "alice" }
```

Đó là ý nghĩa nghiệp vụ được mong đợi.

Nhưng nếu người gửi được phép đưa object vào `username`:

```json
{
  "username": { "$ne": null }
}
```

thì một query engine hỗ trợ toán tử MongoDB có thể hiểu cấu trúc này như điều kiện **không bằng null**, thay vì tìm đúng một username có giá trị string. Kết quả có thể mở rộng phạm vi tìm kiếm ngoài ý định. Đây là ví dụ minh họa trong môi trường giáo dục, không phải hướng dẫn thử trên hệ thống không được phép.

Điểm cần chú ý: lỗ hổng không nhất thiết nằm ở việc database chấp nhận `$ne`; nó nằm ở việc API **đã nhận object tại nơi chỉ được nhận string** và trao nó cho query engine.

### 3.2. Sửa bằng kiểm tra kiểu ở boundary

```javascript
function validateUsername(value) {
  if (typeof value !== "string") {
    throw new Error("username must be a string");
  }
  if (value.length < 1 || value.length > 64) {
    throw new Error("username length is invalid");
  }

  // Có thể bổ sung pattern nghiệp vụ nếu thật sự cần.
  return value;
}

const username = validateUsername(req.body.username);

const user = await db.collection("users").findOne({
  username
});
```

Giờ `username` luôn là string, không thể tự biến thành object `{ $ne: ... }` tại chỗ gọi này. Nếu giá trị string là `"$ne"`, nó chỉ là một chuỗi username; không tự trở thành operator.

Vẫn cần ràng buộc quyền với dữ liệu được truy cập, giới hạn projection và cách response được tạo. **Validation chống operator injection không đồng nghĩa với kiểm soát truy cập đầy đủ.**

## 4. Phân loại toán tử MongoDB cần có chính sách

Để “reject unexpected operator” đúng, phải hiểu **cấu trúc nào có quyền điều khiển database**. Không nên chỉ nhớ mỗi `$ne`.

| Nhóm | Ví dụ | Ý nghĩa/rủi ro khi để client tự chọn |
|---|---|---|
| So sánh | `$eq`, `$ne`, `$gt`, `$gte`, `$lt`, `$lte`, `$in`, `$nin` | Có thể mở rộng/đổi điều kiện lọc |
| Logic | `$and`, `$or`, `$nor`, `$not` | Cho phép thay cấu trúc boolean hoặc phạm vi truy vấn |
| Kiểm tra trường/kiểu | `$exists`, `$type` | Có thể thăm dò đặc tính dữ liệu |
| Pattern | `$regex`, `$options` | Thay cách match, tăng chi phí truy vấn |
| Expression | `$expr` và các expression lồng nhau | Có thể cho client tạo biểu thức tính toán tùy ý |
| JavaScript server-side, khi có hỗ trợ | `$where`, `$function` ở những ngữ cảnh/phiên bản nhất định | Khả năng diễn giải mã hoặc biểu thức mạnh; cần chính sách rất nghiêm |
| Geospatial | `$geoWithin`, `$near`... | Điều khiển loại truy vấn không gian và chi phí |
| Update | `$set`, `$unset`, `$inc`, `$push`, `$pull`... | Có thể thay trường và hành vi ghi dữ liệu |
| Aggregation | `$match`, `$group`, `$lookup`, `$project`, `$sort`, `$merge`, `$out`... | Cho client chi phối pipeline, join, nội dung xuất hoặc side effect |

Các ví dụ phụ thuộc **vị trí cú pháp**: `$set` trong update document không có nghĩa giống một toán tử lọc ở `find()`; `$match` là stage của aggregation pipeline, không phải field dữ liệu thường. Không có một danh sách “mọi toán tử nguy hiểm cần cấm” đủ cho mọi use case hoặc phiên bản.

Trong phần lớn API công khai, chính sách tốt nhất là **không nhận tên toán tử MongoDB trực tiếp từ client**. Thay vào đó, thiết kế một tập toán tử nghiệp vụ nhỏ như `eq/gte/lte`, rồi server tự ánh xạ sang toán tử DB.

## 5. Reject thay vì strip: vì sao từ chối toàn bộ request?

Giả sử API nhận payload:

```json
{
  "username": "alice",
  "filter": { "$or": [] }
}
```

Có hai cách xử lý một trường ngoài hợp đồng:

1. **Strip:** tự xóa `filter` rồi tiếp tục xử lý.
2. **Reject:** trả lỗi validation cho toàn bộ yêu cầu và **không thực thi query**.

Với security boundary, **reject thường dễ kiểm toán và nhất quán hơn**:

- Người gửi biết chính xác contract bị vi phạm; không hiểu nhầm rằng filter của họ được áp.
- Không có tình huống chỉ xóa key ở tầng ngoài nhưng bỏ sót operator lồng sâu hoặc key khác.
- Không vô tình chuyển một truy vấn có điều kiện thành truy vấn rộng hơn do đã xóa điều kiện.
- Không cho phép sự khác biệt giữa bộ lọc và database parser làm lệch ý nghĩa yêu cầu.
- Test có thể khẳng định *request bị từ chối trước khi DB query được gọi*.

Điều này không có nghĩa mọi API không bao giờ bỏ qua trường lạ; có giao thức được thiết kế cho compatibility. Tuy nhiên, ở **vùng nhận cấu trúc truy vấn, cập nhật quyền hoặc dữ liệu nhạy cảm**, nên chọn chính sách **fail closed** với trường/toán tử không được hỗ trợ.

**Không nên “làm sạch” object bằng cách chỉ xóa key bắt đầu bằng `$` rồi truyền toàn bộ phần còn lại vào DB.** Vấn đề còn bao gồm field ngoài quyền, dot notation, pipeline, kiểu bất ngờ và đường code bỏ qua sanitizer.

## 6. Quy tắc từ chối phải định nghĩa theo ngữ cảnh

Một operator `$gte` có thể hợp lệ trong **query nội bộ do server tạo** nhưng không hợp lệ trong một JSON field mà client phải gửi số nguyên.

Ví dụ ba hợp đồng khác nhau:

| API contract | Input hợp lệ | Input cần từ chối |
|---|---|---|
| Tìm username chính xác | `{"username":"alice"}` | `{"username":{"$ne":null}}` |
| Lọc số tiền tối thiểu | `{"minTotalCents":10000}` | `{"minTotalCents":{"$gte":10000}}` |
| DSL bộ lọc có chọn toán tử | `{"field":"total","op":"gte","value":10000}` | `{"field":"total","op":"$gte","value":10000}` nếu hợp đồng chỉ cho `gte` |
| Cập nhật tên hiển thị | `{"displayName":"An"}` | `{"$set":{"role":"admin"}}` |
| Danh sách đơn hàng | `{"sort":"newest"}` | `{"sort":{"$natural":1}}` |

Từ chối toán tử không có nghĩa “toán tử MongoDB luôn là dữ liệu nguy hiểm”. Nó có nghĩa **client không được quyền quyết định ngôn ngữ truy vấn vượt contract**. Nếu ứng dụng chủ động dựng `{ totalCents: { $gte: value } }` sau validation, cấu trúc này là một phần triển khai hợp lệ.

Hai tầng cần phân biệt:

1. **API-level schema:** giá trị, field và lựa chọn mà client được phép gửi.
2. **Database-level query AST:** cấu trúc chính xác mà server cho phép database thực hiện.

Dùng tên khác nhau như `op="gte"` thay vì cho client gửi raw `"$gte"` giúp duy trì ranh giới rõ hơn.

## 7. Ví dụ API Node.js: tạo filter từ các trường có kiểu

Giả sử endpoint `POST /orders/search` hỗ trợ lọc theo trạng thái, tổng tiền tối thiểu, sort và giới hạn số dòng. Người dùng không được gửi một MongoDB filter bất kỳ.

### 7.1. Hợp đồng request

```json
{
  "status": "paid",
  "minTotalCents": 10000,
  "sort": "newest",
  "limit": 50
}
```

Các trường được phép:

- `status`: một trong `pending`, `paid`, `cancelled`.
- `minTotalCents`: số nguyên an toàn không âm, trong khoảng nghiệp vụ.
- `sort`: `newest` hoặc `largestTotal`.
- `limit`: số nguyên 1–100.
- Trường lạ hoặc object ngoài định dạng: **reject**.

### 7.2. Validator và query builder

```javascript
const ALLOWED_FIELDS = new Set([
  "status", "minTotalCents", "sort", "limit"
]);

const ALLOWED_STATUSES = new Set([
  "pending", "paid", "cancelled"
]);

function isRecord(value) {
  return value !== null &&
         typeof value === "object" &&
         !Array.isArray(value) &&
         (Object.getPrototypeOf(value) === Object.prototype ||
          Object.getPrototypeOf(value) === null);
}

function parseOrderSearch(body, authorizedTenantId) {
  if (!isRecord(body)) {
    throw new Error("Expected a JSON object");
  }

  const keys = Object.keys(body);
  if (keys.length > 4) {
    throw new Error("Unexpected fields");
  }

  for (const key of keys) {
    if (!ALLOWED_FIELDS.has(key)) {
      throw new Error("Unknown search field");
    }
  }

  // Lấy identity/tenant từ hệ thống xác thực, không từ body.
  const filter = { tenantId: authorizedTenantId };

  if (Object.hasOwn(body, "status")) {
    if (typeof body.status !== "string" ||
        !ALLOWED_STATUSES.has(body.status)) {
      throw new Error("Invalid status");
    }
    filter.status = body.status;
  }

  if (Object.hasOwn(body, "minTotalCents")) {
    if (!Number.isSafeInteger(body.minTotalCents) ||
        body.minTotalCents < 0 ||
        body.minTotalCents > 1_000_000_000) {
      throw new Error("Invalid minTotalCents");
    }

    // $gte do server tạo, không lấy tên operator từ request.
    filter.totalCents = { $gte: body.minTotalCents };
  }

  const sortKey = Object.hasOwn(body, "sort")
    ? body.sort
    : "newest";

  let sort;
  if (sortKey === "newest") {
    sort = { createdAt: -1, _id: 1 };
  } else if (sortKey === "largestTotal") {
    sort = { totalCents: -1, _id: 1 };
  } else {
    throw new Error("Unsupported sort");
  }

  const limit = Object.hasOwn(body, "limit")
    ? body.limit
    : 50;

  if (!Number.isSafeInteger(limit) || limit < 1 || limit > 100) {
    throw new Error("Invalid limit");
  }

  return { filter, sort, limit };
}

// Trong handler: tenant đã được xác thực/ủy quyền từ server.
const request = parseOrderSearch(req.body, authorizedTenantId);

const orders = await db.collection("orders")
  .find(request.filter)
  .sort(request.sort)
  .limit(request.limit)
  .project({
    _id: 1,
    status: 1,
    totalCents: 1,
    createdAt: 1
  })
  .toArray();
```

Điểm đáng chú ý:

1. Không có `db.find(req.body)` hoặc merge object request vào filter.
2. Mọi key top-level đều được kiểm tra trước khi tạo query.
3. `status`, `sort`, `limit` và `minTotalCents` có kiểu và miền giá trị cụ thể; một object chứa `$ne` hoặc `$gte` tại vị trí scalar sẽ bị từ chối.
4. Toán tử `$gte` được **server tạo** sau khi kiểm tra số; client không kiểm soát tên toán tử.
5. `tenantId` đến từ ngữ cảnh quyền đáng tin; không nhận `tenantId` từ request body.
6. Projection chỉ trả các trường đã công bố thay vì trả mọi field nhạy cảm của document.

Ví dụ sử dụng `Object.hasOwn` của JavaScript hiện đại. Với runtime cũ, có thể thay bằng `Object.prototype.hasOwnProperty.call(body, "field")`. Với dữ liệu HTTP thực tế, nên dùng thư viện schema validation đáng tin và kiểm thử phiên bản đang triển khai; ví dụ này nhằm minh họa **quyết định bảo mật**, không phải thay thế toàn bộ validation production.

## 8. Vì sao kiểu dữ liệu là lớp chặn quan trọng?

Một lỗi NoSQL operator injection thường bắt đầu từ **type confusion**: developer nghĩ một field là string/number nhưng parser lại đưa tới một object.

Ví dụ:

```text
API contract: username = string
Thực nhận:   username = { "$ne": null }
                   |
                   v
App không kiểm tra kiểu
                   |
                   v
MongoDB hiểu object là query operator
```

Các kiểu cần xét:

- **String**: tên người dùng, email, mã sản phẩm, slug.
- **Number**: giá, số lượng, giới hạn kết quả; kiểm tra integer/finite/range phù hợp.
- **Boolean**: trạng thái đã xác thực, cờ cho phép; không tự coi string `"false"` là boolean.
- **Array**: danh sách ID; giới hạn số phần tử, kiểm tra **kiểu từng phần tử**.
- **Object**: dùng khi schema cho phép cấu trúc cụ thể; không chấp nhận object tùy ý.
- **Null/missing**: có ý nghĩa khác nhau; quy định rõ field được phép thiếu, được phép null hay phải có giá trị.

Một thư viện ODM có thể có quy tắc casting và nhận object ở một số vị trí. Không đặt giả định “driver sẽ tự đổi object thành string” làm cơ chế phòng vệ.

**Kiểm tra kiểu trước khi đưa giá trị vào filter.** Việc chỉ kiểm tra `value != null` không đủ để xác định `value` có phải string hay number theo contract.

## 9. Nếu cần bộ lọc nâng cao: DSL nhỏ thay vì raw operator

Một số ứng dụng thật sự cần cho người dùng lựa chọn toán tử. Ví dụ trang báo cáo cần `eq`, `gte` và `lte` cho hai field dạng số. Giải pháp không phải là cho client tự gửi MongoDB query object; có thể xây **DSL có schema cố định**:

```json
{
  "rules": [
    {"field": "total", "op": "gte", "value": 10000},
    {"field": "itemCount", "op": "lte", "value": 5}
  ]
}
```

Ở đây, `gte`/`lte` là **khóa của hợp đồng ứng dụng**, không phải một mảnh query được client tự viết.

### 9.1. Compiler DSL có kiểm soát

```javascript
const FILTER_FIELDS = Object.freeze({
  total: "totalCents",
  itemCount: "itemCount"
});

const FILTER_OPERATORS = Object.freeze({
  eq: "$eq",
  gte: "$gte",
  lte: "$lte"
});

function ownValue(mapping, key) {
  if (typeof key !== "string" ||
      !Object.prototype.hasOwnProperty.call(mapping, key)) {
    return undefined;
  }
  return mapping[key];
}

function compileNumericRules(body, authorizedTenantId) {
  if (!isRecord(body) ||
      Object.keys(body).length !== 1 ||
      !Object.hasOwn(body, "rules") ||
      !Array.isArray(body.rules) ||
      body.rules.length < 1 ||
      body.rules.length > 5) {
    throw new Error("Invalid rules request");
  }

  const clauses = [{ tenantId: authorizedTenantId }];

  for (const rule of body.rules) {
    if (!isRecord(rule) ||
        Object.keys(rule).length !== 3 ||
        !Object.hasOwn(rule, "field") ||
        !Object.hasOwn(rule, "op") ||
        !Object.hasOwn(rule, "value")) {
      throw new Error("Invalid rule object");
    }

    const field = ownValue(FILTER_FIELDS, rule.field);
    const operator = ownValue(FILTER_OPERATORS, rule.op);
    const value = rule.value;

    if (!field || !operator ||
        !Number.isSafeInteger(value) ||
        value < 0 || value > 1_000_000_000) {
      throw new Error("Unsupported rule");
    }

    // field và operator được chọn từ constant mapping.
    clauses.push({ [field]: { [operator]: value } });
  }

  return { $and: clauses };
}
```

Đoạn này giả định `isRecord` đã được định nghĩa ở phần trước. `$and` là toán tử **server tạo**, chỉ nối các điều kiện đã qua kiểm tra. Dùng một mảng `clauses` cũng tránh lỗi ghi đè khi người dùng cần nhiều điều kiện trên cùng một field.

**Nếu ứng dụng có field kiểu khác**, cần validator riêng: `itemCount` có thể chỉ từ 0 đến một giới hạn nhỏ; tiền tệ có thể được lưu theo đơn vị nhỏ nhất; timestamp cần parser ngày giờ cụ thể. Đây là ví dụ minh họa nguyên lý, không có nghĩa mọi field phải dùng chung một khoảng số.

### 9.2. Tại sao không giữ tên MongoDB operator trong API?

Một DSL có `op="gte"` giúp tách lựa chọn nghiệp vụ và cách triển khai database. Server có thể thay đổi database, schema hoặc query builder mà client không cần biết `$gte`.

Nếu vì tương thích sản phẩm mà client đã gửi tên `"$gte"`, vẫn có thể **allowlist chính xác** những tên được phép và xử lý như enum, nhưng không chuyển toàn bộ input thành raw operator tree. Cần ràng buộc từng toán tử với **field, kiểu, độ sâu và quyền** tương ứng.

## 10. Nested filters: từ chối toán tử không được phép ở mọi độ sâu

Một lỗi phổ biến là chỉ quét các key top-level, trong khi cấu trúc query có thể lồng nhiều tầng.

```json
{
  "filters": {
    "status": "paid",
    "customer": {
      "name": {
        "$ne": null
      }
    }
  }
}
```

Nếu API không cho client tự dựng filter lồng nhau, **toàn bộ `filters` phải bị từ chối**. Nếu API cho phép nested filter, schema phải khai báo **chính xác** object nào được phép, key nào hợp lệ, kiểu của lá và giới hạn độ sâu.

Không nên tự viết “recursive sanitizer” cố gắng xóa mọi key nguy hiểm rồi giữ nguyên các key khác. Các điểm cần xử lý nếu DSL có cấu trúc lồng:

- Chỉ có các node hợp lệ như `and`, `or`, `comparison`.
- Số node tối đa, độ sâu tối đa, số nhánh mỗi node tối đa.
- Mỗi comparison có field/operator/value thuộc một hợp đồng cụ thể.
- Không có chỗ nào client được gửi query fragment thô hoặc tên stage của aggregation.
- Các node không hỗ trợ bị **reject trước khi query được gửi**.
- Logic phân quyền tenant/owner do server tạo và không được client vô hiệu hóa.

Ví dụ một AST do API quy định:

```json
{
  "kind": "and",
  "rules": [
    {"kind": "eq", "field": "status", "value": "paid"},
    {"kind": "gte", "field": "total", "value": 10000}
  ]
}
```

Ứng dụng có thể duyệt AST với giới hạn độ sâu, ánh xạ mỗi node sang bộ lọc đã xác định. **Độ phức tạp query** là vấn đề riêng: một AST hợp lệ nhưng quá lớn vẫn có thể gây truy vấn chậm hoặc tiêu tốn tài nguyên.

## 11. Update operator injection: không nhận toàn bộ update document

Một API cập nhật hồ sơ chỉ cho đổi `displayName` và `timezone`, nhưng code lại chuyển thẳng update object từ client:

```javascript
// Rủi ro: client kiểm soát update operator và field.
await db.collection("profiles").updateOne(
  { _id: profileId },
  req.body.update
);
```

Nếu client có thể tự gửi toán tử cập nhật, logic ghi DB có thể vượt xa “đổi tên hiển thị”, tùy method/driver và quyền DB. Các toán tử như `$set`, `$unset`, `$inc` hoặc `$push` có nghĩa cập nhật khác nhau, nên không thể xem request là “dữ liệu thuần” khi đưa thẳng tới `updateOne`.

### 11.1. API an toàn hơn: server tự tạo $set

```javascript
const EDITABLE_FIELDS = new Set([
  "displayName", "timezone"
]);

function buildProfileUpdate(body) {
  if (!isRecord(body)) {
    throw new Error("Expected object");
  }

  const fields = Object.keys(body);
  if (fields.length < 1 || fields.length > 2) {
    throw new Error("Invalid update fields");
  }

  for (const field of fields) {
    if (!EDITABLE_FIELDS.has(field)) {
      throw new Error("Unsupported update field");
    }
  }

  const changes = {};

  if (Object.hasOwn(body, "displayName")) {
    if (typeof body.displayName !== "string" ||
        body.displayName.length < 1 ||
        body.displayName.length > 80) {
      throw new Error("Invalid displayName");
    }
    changes.displayName = body.displayName;
  }

  if (Object.hasOwn(body, "timezone")) {
    if (typeof body.timezone !== "string" ||
        !new Set(["UTC", "Asia/Ho_Chi_Minh"])
          .has(body.timezone)) {
      throw new Error("Unsupported timezone");
    }
    changes.timezone = body.timezone;
  }

  return { $set: changes };
}

const update = buildProfileUpdate(req.body);

await db.collection("profiles").updateOne(
  { _id: authorizedProfileId, tenantId: authorizedTenantId },
  update
);
```

Ở đây `$set` là **toán tử do server chủ động dùng**. Dù request body có chứa `"$set"`, `"role"` hoặc `"tenantId"` thì `EDITABLE_FIELDS` sẽ từ chối.

Điều kiện `authorizedProfileId` và `authorizedTenantId` phải được xác thực theo quyền người gọi. Một update an toàn trước injection vẫn có thể là **mass assignment/IDOR/BOLA** nếu cho thay đổi field nhạy cảm hoặc đối tượng ngoài quyền.

### 11.2. Update pipeline và array filters

MongoDB còn hỗ trợ các dạng update có pipeline hoặc tùy chọn như `arrayFilters` trong một số API. Nếu ứng dụng chuyển một array hoặc object phức tạp do client cung cấp thẳng vào update command, nguy cơ không giới hạn ở toán tử `$set`.

Hãy xác định **chỉ một dạng update mà use case cần** và tạo nó ở server. Với cập nhật nested array hoặc cấu trúc chuyên biệt, xây AST/DSL hữu hạn, xác thực schema, quyền và số phần tử; không để client tự cung cấp pipeline không kiểm soát.

## 12. Aggregation pipeline: stage cũng là operator

MongoDB aggregation nhận danh sách stage. Một số stage dùng để lọc, nhóm hoặc xuất dữ liệu; một số stage có thể join collection khác hoặc ghi kết quả, tùy quyền, DBMS version và ngữ cảnh.

Ví dụ không nên làm:

```javascript
// Client tự quyết định toàn bộ pipeline.
const result = await db.collection("orders")
  .aggregate(req.body.pipeline)
  .toArray();
```

Khi cần báo cáo tổng tiền theo trạng thái, thay bằng pipeline do ứng dụng xây:

```javascript
function buildStatusSummaryPipeline(authorizedTenantId) {
  return [
    { $match: { tenantId: authorizedTenantId } },
    {
      $group: {
        _id: "$status",
        totalCents: { $sum: "$totalCents" },
        orderCount: { $sum: 1 }
      }
    },
    { $sort: { _id: 1 } }
  ];
}

const pipeline = buildStatusSummaryPipeline(authorizedTenantId);

const summary = await db.collection("orders")
  .aggregate(pipeline)
  .toArray();
```

Ở ví dụ này, `$match`, `$group`, `$sum` và `$sort` là **cấu trúc cố định do server tạo**, không phải lựa chọn tùy ý từ request.

Nếu sản phẩm cần chọn loại báo cáo, dùng enum như `summaryByStatus`, `summaryByMonth` và map tới pipeline template đã kiểm soát. Cho phép tùy chỉnh field hoặc khoảng thời gian thì **bind/validate giá trị**, giới hạn thời gian và độ phức tạp, không chuyển một pipeline raw vào driver.

Chú ý: ràng buộc tenant có thể bị vô hiệu nếu một pipeline do client tự tạo có khả năng thay nguồn dữ liệu hoặc thêm những stage ngoài dự kiến. Vì vậy, việc “tự thêm `$match` tenant ở đầu rồi nối pipeline của client” **không phải một cơ chế phân quyền đầy đủ**.

## 13. $regex và ngôn ngữ biểu thức chính quy

`$regex` là một toán tử truy vấn hữu ích, nhưng nhận pattern regex từ client có thể gây:

- Kết quả ngoài nghĩa “tìm chuỗi literal” nếu input chứa metacharacter regex.
- Truy vấn không dùng được index hiệu quả hoặc quét nhiều bản ghi.
- Tốn CPU với một số mẫu/engine/đường thực thi, dẫn đến rủi ro từ chối dịch vụ.
- Sai khác về tùy chọn regex, Unicode và phiên bản giữa client, driver và DBMS.

Nếu chức năng chỉ cần tìm tên theo văn bản thông thường, **không cho client tự cung cấp `$regex` hoặc `$options`**. Có thể sử dụng phép tìm chuỗi thích hợp, search index hoặc API tìm kiếm chuyên dụng; nếu thực sự dùng regex, server phải tự tạo pattern sau khi escape literal, giới hạn độ dài và kiểm soát loại truy vấn.

Đừng dùng `new RegExp(input)` rồi nghĩ rằng mọi mẫu từ client đều an toàn chỉ vì không có mã SQL. Regex là **một ngôn ngữ con** có thể khiến ứng dụng/DB diễn giải dữ liệu thành cú pháp tìm kiếm.

Nếu API thật sự cung cấp regex nâng cao, cần chỉ định rõ grammar, engine, option, hạn mức tài nguyên và phân quyền; đây là một **tính năng mạnh có contract riêng**, không phải mở mặc định cho mọi ô tìm kiếm.

## 14. $where, $expr và các dạng biểu thức mạnh

Trong một số DBMS/ngữ cảnh, các operator hỗ trợ biểu thức có năng lực lớn hơn phép so sánh đơn giản.

Ví dụ MongoDB:

- `$expr` cho phép sử dụng aggregation expressions trong query.
- `$where` liên quan đến biểu thức JavaScript server-side trong các phiên bản/ngữ cảnh hỗ trợ.
- `$function` và các cơ chế JavaScript trong aggregation có hành vi phụ thuộc phiên bản; một số chức năng bị hạn chế hoặc có cảnh báo deprecation ở các phiên bản mới.

Không dựa vào việc “driver hiện tại có thể không hỗ trợ” để bỏ qua validation ở API. Nếu nghiệp vụ chỉ có `status` và `minTotalCents`, hãy **reject tất cả expression object do client tự viết**, không dành ngoại lệ cho `$expr` hay JavaScript query.

Ngay cả toán tử được phép như `$in` cũng cần ràng buộc:

- Phải là danh sách các giá trị đúng kiểu.
- Số phần tử nằm trong giới hạn.
- Mỗi giá trị có phạm vi hợp lệ và được phép theo quyền.
- Không cho một phần tử là object hoặc biểu thức ngoài hợp đồng.
- Không cho số lượng lớn gây tiêu tốn tài nguyên.

Bảo vệ đúng là **xác định grammar và capability của API**, không chỉ dựng blacklist các tên operator nghe nguy hiểm.

## 15. Key chứa dấu chấm, tên đặc biệt và dữ liệu BSON

Một số cú pháp MongoDB sử dụng dấu chấm trong field path, ví dụ `"profile.name"`. Dấu `$` thường được dùng để biểu diễn operator trong query language, nhưng **các quy tắc về tên field trong document lưu trữ không hoàn toàn trùng quy tắc của query syntax**; chúng còn thay đổi theo phiên bản và API.

Vì thế, không nên thiết kế bảo mật chỉ bằng quy tắc “mọi key có `$` là xấu, mọi key không có `$` là tốt”. Một field path lạ như `"profile.role"` có thể gây thay đổi tài nguyên ngoài quyền dù không có dấu `$`.

Đối với API nhận bản ghi:

- Đặt tên các trường được phép trong schema, hạn chế dot notation nếu không cần.
- Đừng gộp/flatten một object ngoài nguồn thành filter hoặc update trực tiếp.
- Không cho input chọn tên key nội bộ như `tenantId`, `role`, `passwordHash` chỉ vì key không chứa toán tử.
- Với giá trị BSON đặc biệt như `ObjectId`, `Date`, `Decimal128` hoặc Extended JSON, parse/validate theo **hợp đồng kiểu cụ thể** và kiểm soát độ sâu/kích thước.
- Chỉ chuyển ID string thành `ObjectId` bằng API chuyên dụng sau khi kiểm tra dạng hợp lệ; không để client gửi object tùy ý rồi coi đó là ID hợp lệ.

Có những cơ chế khác như **prototype pollution** trong JavaScript khi merge object có key đặc biệt. Đây là rủi ro riêng, nhưng cùng dẫn đến khuyến nghị: **không deep-merge dữ liệu ngoài vào query/config object có quyền**, và chỉ tạo object đích từ những field được khai báo.

## 16. Parser ở HTTP boundary: không phải lúc nào input là string

Một endpoint có thể nhận dữ liệu từ JSON body, form-encoded body, query string, path parameter hoặc một adapter framework. Parser khác nhau có thể tạo **kiểu dữ liệu khác nhau** từ những biểu diễn nhìn có vẻ giống nhau.

Ví dụ:

```text
JSON body:
  {"username": "alice"}          -> username là string
  {"username": {"$ne": null}}   -> username là object

Query/form parser:
  Tham số có cú pháp bracket hoặc key lồng nhau
  có thể được parser cấu hình để tạo nested object.
```

Không nên giả định `req.query.username` chắc chắn là string hoặc `req.body.search` chắc chắn là object thuần. Hành vi thực tế phụ thuộc framework, bộ parse, tùy chọn cấu hình, version và content type.

Quy trình đề xuất:

1. Xác định những content type endpoint chấp nhận; từ chối loại không được hỗ trợ.
2. Giới hạn payload size, số parameter và độ sâu lồng ngay ở tầng parse nếu framework hỗ trợ.
3. Dùng schema validation kiểm tra **kiểu sau khi parse**, field, enum, array, range và null.
4. Có chính sách rõ với duplicate keys/parameters, giá trị trùng lặp và biểu diễn mơ hồ.
5. Chỉ sau khi validation PASS mới gọi query builder.
6. Không có nhánh fallback “nếu parse lỗi thì thử biến body thành MongoDB filter”.

**Tính an toàn được quyết định ở object thực sự đi vào database**, không chỉ ở byte ban đầu của HTTP request.

## 17. Framework/ODM có sanitizer: hữu ích nhưng không thay hợp đồng

ODM như Mongoose và một số thư viện database cung cấp casting, schema validation hoặc tùy chọn kiểm soát query selector. Có những tính năng giúp giảm nguy cơ một phần query selector injection, nhưng hành vi có thể thay đổi theo phiên bản, đường gọi, hình dạng query và cách ứng dụng sử dụng API.

Vì vậy, không nên kết luận rằng:

- “Có Mongoose schema là mọi operator sẽ bị chặn.”
- “Bật một option sanitize thì có thể nhận raw filter.”
- “Driver parse JSON thành công nên mọi object đều an toàn.”
- “Phía client đã validation thì server không cần.”
- “Chỉ tìm và xóa key `$ne` là đủ.”

Bảo vệ bền vững hơn:

- **Schema validation server-side** cho input hợp đồng.
- **Tự xây query/update/pipeline** từ field và toán tử được phép.
- **Authorization** theo caller và object.
- **Least privilege** trong credential DB, tách quyền đọc/ghi nếu kiến trúc hỗ trợ.
- **Integration test** với chính ODM/driver/DB version đang chạy.

Sanitizer có thể là một lớp phụ trợ để **giảm rủi ro**, nhưng không được dùng làm lý do bỏ qua thiết kế ranh giới dữ liệu/cấu trúc.

## 18. Authorization và phân tách tenant

Giả sử một API chỉ cho xem hóa đơn thuộc tenant đang đăng nhập. Dù filter dùng những toán tử hợp lệ, nếu client có quyền chọn `tenantId` hoặc làm thay đổi điều kiện tenant, hệ thống vẫn có thể trả dữ liệu ngoài quyền.

Mẫu an toàn hơn:

```javascript
const query = {
  tenantId: authorizedTenantId,
  status: validatedStatus
};

const invoices = await db.collection("invoices")
  .find(query)
  .project({ _id: 1, status: 1, totalCents: 1 })
  .toArray();
```

Mẫu không nên dùng:

```javascript
// Không nên: input có thể ghi đè điều kiện tenant hoặc thêm operator.
const query = {
  tenantId: authorizedTenantId,
  ...req.body.filter
};
```

Ngay cả khi client không dùng operator nguy hiểm, nó có thể truyền field `tenantId` khác; phép spread có thể ghi đè giá trị trước đó. Đây là ví dụ một rủi ro **authorization và query structure** có thể cùng tồn tại.

Với filter phức tạp, hãy tạo điều kiện tenant bằng cấu trúc **server kiểm soát**, không cho client tự gửi toàn bộ `$and`/`$or` rồi tin rằng quyền tenant không thể bị thay đổi.

Phân biệt:

- **Operator injection:** dữ liệu đổi cách DB hiểu điều kiện.
- **Mass assignment:** caller tự chọn field không được phép cập nhật.
- **IDOR/BOLA:** caller truy cập đối tượng nằm ngoài phạm vi quyền.
- **Data exposure:** projection hoặc aggregation trả trường nhạy cảm.
- **Denial of service:** query/filter quá phức tạp hoặc tốn tài nguyên.

Các vấn đề có thể đi cùng nhau nhưng cần **cơ chế kiểm soát riêng**.

## 19. Dữ liệu đã lưu và second-order NoSQL injection

Một request đầu tiên có thể lưu cấu hình filter, tên field hoặc quy tắc báo cáo dưới dạng document:

```text
Client gửi cấu hình báo cáo
            |
            v
Server lưu document bằng thao tác insert thông thường
            |
            v
Scheduled job đọc cấu hình
            |
            v
Job gọi collection.find(config.filter)
            |
            v
DB diễn giải cấu trúc filter đã lưu
```

Ngay cả khi bản ghi được lưu thành công và nằm trong collection nội bộ, **cấu trúc của nó vẫn có nguồn gốc không tin cậy**. Khi job dùng nó làm filter, operator ngoài contract có thể được thực thi ở một giai đoạn khác (*second-order injection*).

Cách khắc phục:

1. Lưu **DSL nghiệp vụ hữu hạn** thay vì raw MongoDB query.
2. Validate khi ghi để phản hồi lỗi sớm và bảo đảm dữ liệu lưu có contract.
3. Validate/compile lại khi đọc và trước khi query chạy, đặc biệt nếu có dữ liệu legacy hoặc nhiều writer.
4. Không mặc định tin document cũ nếu chính sách field/operator đã đổi.
5. Có kế hoạch migration cho cấu hình lưu dưới dạng raw filter; không giữ nhánh fallback unsafe cho bản ghi không chuyển được.

Điểm này tương tự SQL, OS command hoặc template injection: “đã lưu vào DB” **không tự nâng cấp độ tin cậy** của dữ liệu.

## 20. Kiểm thử Reject unexpected operator

Một bộ test tốt cần xác nhận **input ngoài contract bị từ chối** trước DB call và **input đúng contract** tạo ra đúng query do server định nghĩa.

### 20.1. Ma trận test

| Tình huống | Kết quả kỳ vọng |
|---|---|
| Username là string hợp lệ | Chỉ tìm đúng username |
| Username là object `{"$ne":null}` | Từ chối sai kiểu, không gọi DB |
| Username là array hoặc null | Từ chối nếu contract yêu cầu string |
| `minTotalCents` là số nguyên hợp lệ | Server tạo `$gte` với đúng giá trị |
| `minTotalCents` là object chứa `$gte` | Từ chối sai kiểu |
| Root body chứa `$or` ngoài schema | Từ chối trường lạ |
| Có nested operator dưới trường không cho object | Từ chối trước query |
| `op="gte"` trong DSL | Ánh xạ sang `$gte` do server tạo |
| `op="$gte"` hoặc `op="ne"` ngoài DSL | Từ chối nếu không thuộc enum |
| `sort` là object cấu trúc tùy ý | Từ chối; chỉ nhận enum đã định |
| Update document có `$unset` hoặc field `role` | Từ chối, không gửi update tùy ý |
| Pipeline do client tự gửi | Từ chối nếu API chỉ có các loại report cố định |
| Filter có key chứa dấu chấm hoặc field path ngoài hợp đồng | Từ chối |
| Danh sách `IN` chứa object hoặc quá nhiều phần tử | Từ chối theo schema |
| Query string được parser biến thành nested object | Server vẫn phát hiện sai kiểu/schema |
| Một tenant cố dùng filter tenant khác | Không có truy vấn ngoài quyền |
| Cấu hình đã lưu chứa operator ngoài hợp đồng | Scheduled job không thực thi raw filter |
| Filter hợp lệ nhưng quá lớn hoặc tốn chi phí | Bị giới hạn độ sâu/số node/timeout |
| Truy vấn hợp lệ và dữ liệu có giá trị `"$ne"` dạng string | Chuỗi được xem là dữ liệu, không tự là operator |

### 20.2. Unit test cho validator

Ví dụ Node.js, giả sử có hàm `parseOrderSearch` từ phần 7:

```javascript
const assert = require("node:assert/strict");

const tenantId = "tenant-123";

const good = parseOrderSearch({
  status: "paid",
  minTotalCents: 10000,
  sort: "newest",
  limit: 20
}, tenantId);

assert.deepEqual(good.filter, {
  tenantId: tenantId,
  status: "paid",
  totalCents: { $gte: 10000 }
});

assert.deepEqual(good.sort, { createdAt: -1, _id: 1 });
assert.equal(good.limit, 20);

for (const bad of [
  { status: { $ne: null } },
  { minTotalCents: { $gte: 1 } },
  { $or: [{ status: "paid" }] },
  { sort: { $natural: 1 } },
  { limit: "20" },
  { status: "paid", tenantId: "someone-else" }
]) {
  assert.throws(() => parseOrderSearch(bad, tenantId));
}
```

Đây là **unit test về contract và mapping**, không tự chứng minh quyền trên toàn bộ hệ thống. Cần thêm integration test xác minh query thực sự được gửi và kết quả chỉ nằm trong tenant được phép.

### 20.3. Integration test tại sink

Với database thử nghiệm, tạo fixture gồm nhiều tenant và các giá trị string có ký tự đặc biệt. Sau đó kiểm tra:

- Request bị reject **không gọi** `find`, `updateOne`, `aggregate` hoặc bất kỳ API DB nào.
- Query hợp lệ chỉ có field/toán tử trong cấu trúc server cho phép.
- Đổi `status` hay `minTotalCents` chỉ thay **giá trị**, không thêm toán tử ngoài contract.
- Projection không tiết lộ field riêng tư.
- Update chỉ tác động field được phép trên đúng object/tenant.
- Aggregation không chạy stage ngoài danh sách báo cáo đã định.
- Query có giới hạn page size, runtime và độ phức tạp phù hợp.
- Dữ liệu đã lưu được consumer/job kiểm tra lại trước khi truy vấn.

Nếu mock query builder, vẫn nên có một lớp test với **driver và database version thực tế** vì casting, dot notation, Extended JSON và parser behavior có thể khác giữa môi trường.

## 21. Sai lầm thường gặp khi chống NoSQL operator injection

### “Chỉ cấm mọi key bắt đầu bằng $ là đủ”

Việc cấm mọi key `$` có thể chặn một số object không mong đợi, nhưng không đảm bảo đúng **hợp đồng field, độ sâu, kiểu và quyền**. Một field như `role` hoặc `tenantId` không có dấu `$` vẫn có thể sai phạm vi. Nếu API cần filter phức tạp, hãy xây DSL có giới hạn thay vì một hàm quét ký tự dùng chung.

### “Chỉ cần JSON.parse”

`JSON.parse` tạo ra object dữ liệu, nhưng nếu object được truyền vào MongoDB query API, **key của nó có thể trở thành cấu trúc truy vấn**. Parse phải đi cùng schema validation và query building tại server.

### “Xóa toán tử lạ rồi tiếp tục query”

Sanitization dạng xóa key có thể bỏ sót nested key, làm thay đổi điều kiện, và khó test. Với endpoint an ninh nhạy cảm, **reject toàn bộ yêu cầu** thường rõ ràng và an toàn hơn.

### “Toán tử $gte luôn nguy hiểm”

`$gte` do server tạo sau validation là thao tác hợp lệ. Nguy cơ là **nguồn không tin cậy được quyền chỉ định toán tử/field/vị trí** mà contract không cho phép.

### “Giá trị có kiểu object thì cứ gửi vào filter”

Không đúng nếu field nghiệp vụ chỉ yêu cầu string, number hoặc boolean. Object có thể chứa query selector. Phải kiểm tra đúng kiểu ở điểm dữ liệu được nhận.

### “ODM đã sanitize rồi nên không cần review”

Casting/sanitizer có phạm vi cụ thể và phụ thuộc phiên bản. Vẫn cần schema validation, allowlist và kiểm thử đường gọi DB thực tế.

### “Chỉ cần giới hạn quyền của DB user”

Least privilege giảm tác động nhưng không chữa lỗi cho phép filter vượt contract hoặc truy vấn chéo tenant trong những dữ liệu DB role đang được phép xem. Cần query scoping và authorization riêng.

### “Filter được lưu trong DB là đáng tin”

Second-order injection xảy ra khi consumer lấy document lưu từ trước và chuyển thành query mà không validate. Mỗi nơi sử dụng cần giữ ranh giới dữ liệu/cú pháp.

### “Mọi NoSQL database đều dùng $ne và $or”

Không đúng. Các sản phẩm NoSQL có DSL, query parser và API khác nhau. Nguyên tắc chung là **không cho input bên ngoài tự định nghĩa ngôn ngữ truy vấn mạnh**, còn chi tiết thực thi phải theo DBMS.

## 22. Checklist triển khai và review

- [ ] Mỗi endpoint xác định field, kiểu, enum, range, null/missing và nesting được phép.
- [ ] Những field chỉ nhận scalar **không** nhận object/array có operator lồng nhau.
- [ ] Toán tử/tên stage MongoDB do server tạo; client không gửi raw filter, update hoặc aggregation pipeline nếu chức năng không yêu cầu.
- [ ] Với filter DSL, field và operator được chọn từ allowlist, có giới hạn số rule, độ sâu và chi phí.
- [ ] Unknown field/operator bị **reject toàn bộ** thay vì âm thầm strip ở boundary bảo mật nhạy cảm.
- [ ] Query builder không merge/spread object không tin cậy lên filter có sẵn.
- [ ] Tenant/owner/user scope đến từ nguồn xác thực và không thể bị input ghi đè.
- [ ] Update dùng `$set` hoặc thao tác đã kiểm soát với tên field nằm trong allowlist sửa đổi.
- [ ] Aggregation chỉ chạy pipeline do server xây, có projection và giới hạn tài nguyên.
- [ ] Regex, expression operators và các API có script/capability mạnh không được mở tùy tiện.
- [ ] Payload size, nested depth, array length, duplicate key và kiểu sau parse được quản lý theo contract.
- [ ] Có chính sách key dot notation, BSON types và Extended JSON phù hợp ngữ cảnh.
- [ ] Không lấy sanitizer/ODM casting làm biện pháp duy nhất.
- [ ] Authorization, least privilege, projection và giới hạn hiệu năng được kiểm tra độc lập với operator validation.
- [ ] Test cả string hợp lệ như `"$ne"` và object không hợp lệ như `{"$ne":null}` để xác nhận phân biệt dữ liệu/toán tử.
- [ ] Có integration test trên driver/ODM/DB version thực tế và regression test cho second-order data.
- [ ] Không xuất lỗi query/stack trace/secret ra response; log an toàn và giới hạn dữ liệu nhạy cảm.

## 23. Liên hệ với các loại injection khác

Mẫu **Reject unexpected operator** phản ánh nguyên tắc xuyên suốt của module: ứng dụng phải xác định ngôn ngữ điều khiển, còn giá trị không tin cậy được giữ đúng vai trò dữ liệu.

| Ngữ cảnh | Thành phần có thể thành “chỉ thị” | Phòng vệ tương ứng |
|---|---|---|
| **NoSQL injection** | Query selector, update operator, pipeline stage, field path | Schema/DSL allowlist; server tạo query/update; reject toán tử ngoài contract |
| **SQL injection** | SQL fragment, identifier, keyword | Prepared statements/bind values; allowlist cấu trúc động |
| **OS command injection** | Shell metacharacter, option hoặc command string | API argv cấu trúc, executable cố định, kiểm soát option |
| **LDAP injection** | Cú pháp filter hoặc DN | Escape đúng grammar, API tạo filter đáng tin |
| **XPath injection** | XPath expression và predicate | Bind biến XPath; expression cố định |
| **Template injection** | Template source/biểu thức template | Mẫu đáng tin, biến dữ liệu, capability giới hạn |
| **XSS** | HTML/DOM/JavaScript được browser diễn giải | Output encoding theo ngữ cảnh, `textContent`, sanitizer khi cần rich text |
| **Prompt injection** | Nội dung web/RAG bị hiểu thành chỉ thị điều khiển agent | Tách nguồn dữ liệu/chỉ thị; tool schema, quyền và action validation server-side |

Không có một hàm “sanitize mọi loại injection” dùng chung. Một object MongoDB cần validation theo schema; một giá trị SQL cần binding; dữ liệu HTML cần encoding; một LLM tool action cần kiểm tra quyền. Trong mọi trường hợp, **chỉ thị và quyền phải thuộc phần cấu trúc đáng tin của ứng dụng**.

## 24. Kết luận

**Reject unexpected operator** là nguyên tắc quan trọng để ngăn **NoSQL operator injection**: khi endpoint chỉ nhận username string, giá trị số hoặc một tập lựa chọn nghiệp vụ, nó phải **từ chối object và toán tử ngoài hợp đồng**, không chuyển nguyên dữ liệu đầu vào cho query parser.

Phòng vệ mạnh nhất là **thiết kế schema/DSL hẹp, kiểm tra kiểu ở boundary, reject trường/toán tử không được phép, để server tự dựng filter/update/pipeline, và ràng buộc quyền trên tài nguyên thực tế**. Với ứng dụng cần truy vấn linh hoạt, mỗi toán tử phải có ý nghĩa nghiệp vụ được định nghĩa, kiểu dữ liệu tương ứng và giới hạn tài nguyên. Kiểm thử phải xác nhận **dữ liệu không thể tự trở thành cú pháp truy vấn**, kể cả khi dữ liệu đi qua parser, ODM, queue, database lưu trữ hoặc job nền.
