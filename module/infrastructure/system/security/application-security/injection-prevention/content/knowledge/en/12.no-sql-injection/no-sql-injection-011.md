# Document filter authorization: bảo vệ phạm vi truy cập trong truy vấn NoSQL

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **document filter authorization** và phân biệt điều kiện truy cập do backend quy định với tiêu chí tìm kiếm do client yêu cầu.
2. Nhận diện NoSQL operator injection, object spread/merge làm ghi đè `tenantId`, sai nhóm `$or` và `$and`, và lỗi truy cập tài liệu chỉ theo ID (BOLA/IDOR).
3. Thiết kế filter MongoDB theo **hành động** (đọc, sửa, xóa), dựa trên danh tính và membership đã được xác thực thay vì những trường do client tự khai.
4. Sử dụng schema allowlist và query builder để giữ `$eq`, `$and`, `$or` cùng mọi toán tử ở phía mã nguồn đáng tin; không đưa object chưa kiểm tra vào query engine.
5. Duy trì kiểm soát quyền cho các thao tác `find`, `findOne`, `updateOne`, `deleteOne`, `countDocuments`, aggregation và công việc nền.
6. Viết unit test và integration test chứng minh dữ liệu của tenant khác, tài liệu private, các trường nhạy cảm và thao tác vượt quyền không thể lọt qua filter.

Bài thuộc chương **NoSQL injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Phạm vi module là phòng ngừa dữ liệu không tin cậy bị diễn giải như truy vấn, lệnh hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, kết hợp tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Đề bài trực tiếp của tài liệu là **Document filter authorization**.

## 1. Document filter authorization là gì?

Trong cơ sở dữ liệu document như MongoDB, một thao tác tìm kiếm nhận filter để chọn tài liệu phù hợp:

~~~javascript
const doc = await documents.findOne({
  _id: documentId,
  tenantId: auth.tenantId
});
~~~

Ở đây:

- `_id` là tài liệu người gọi **yêu cầu** truy cập. Client có thể biết hoặc gửi ID, nhưng biết ID không đồng nghĩa được cấp quyền.
- `tenantId` là điều kiện **giới hạn phạm vi** do backend áp dụng từ ngữ cảnh tenant đã xác minh.

Một sản phẩm quản lý tài liệu có thể định nghĩa quyền như sau:

| Hành động | Điều kiện minh họa |
|---|---|
| Đọc tài liệu private | Cùng tenant, chưa xóa, là owner |
| Đọc tài liệu chia sẻ nội bộ | Cùng tenant, chưa xóa, có `visibility = "tenant"` |
| Sửa | Cùng tenant, chưa xóa; là owner hoặc editor được cấp quyền |
| Xóa | Cùng tenant, chưa xóa; owner hoặc administrator có quyền xóa |
| Xem thống kê | Chỉ tính tài liệu mà người gọi được phép đọc |
| Xem dữ liệu nhạy cảm | Ngoài quyền đọc document, còn kiểm tra quyền theo field |

Document filter authorization là cách chuyển một phần chính sách đó thành **predicate bắt buộc của truy vấn**, sao cho database chỉ lựa chọn tài liệu thỏa quyền cần thiết.

**Authentication** trả lời người gọi là ai; **authorization** trả lời họ được làm gì với tài nguyên nào. Filter là một cách **thực thi** authorization, không thay thế quá trình xác minh danh tính, membership, quyền chức năng hoặc các quy tắc nghiệp vụ phức tạp khác.

## 2. Hai nguồn điều kiện cần tách biệt

Giả sử API nhận:

~~~http
GET /api/documents?status=published&sortBy=recent
~~~

`status` và `sortBy` là **tiêu chí tìm kiếm**. Chúng chỉ được lựa chọn cách lọc hoặc sắp xếp **bên trong tập dữ liệu được cấp quyền**.

~~~text
Kết quả = ACCESS_SCOPE(auth, action)
          AND SEARCH_CRITERIA(validatedClientInput)
~~~

`ACCESS_SCOPE` do backend quyết định từ user, tenant, quyền, owner, ACL và hành động đang làm. `SEARCH_CRITERIA` do backend dựng lại từ các trường client được phép cung cấp.

~~~mermaid
flowchart LR
  A["Request: status, title, sort"] --> B["Parse + schema validation"]
  B --> C["Search predicate từ allowlist"]
  D["Session + membership đã xác minh"] --> E["Access scope theo action"]
  E --> F["Ghép AND đúng ngữ nghĩa"]
  C --> F
  F --> G["MongoDB query / aggregation"]
  G --> H["Kết quả trong phạm vi được phép"]
~~~

Mục tiêu: **client được thu hẹp kết quả, không được tự mở rộng access scope**. Một tên field có trong JSON không tự trở thành quyền truy cập dữ liệu tương ứng.

## 3. Operator injection: giá trị bị thay thành cấu trúc truy vấn

MongoDB filter là một object có các **query operators**. Nếu một trường dự định là string nhưng backend chấp nhận object, giá trị từ client có thể được diễn giải thành điều kiện truy vấn.

Request dự kiến:

~~~json
{
  "username": "alice"
}
~~~

Request có object thay cho string:

~~~json
{
  "username": {
    "$ne": null
  }
}
~~~

Đoạn code có rủi ro:

~~~javascript
// SAI: không xác thực username là scalar string.
const user = await users.findOne({
  username: req.body.username
});
~~~

Với object chứa `$ne`, phần `username` có thể được hiểu như một **điều kiện query** thay vì một username nguyên văn. Đây là một dạng *query selector/operator injection*. Nguồn gốc không nhất thiết là chuỗi SQL có dấu nháy; nguy cơ nằm ở việc **dữ liệu được truyền vào vị trí cú pháp của query object**.

Giải pháp:

~~~javascript
const username = req.body.username;
if (
  typeof username !== "string" ||
  username.length < 1 ||
  username.length > 80
) {
  return res.status(400).json({ error: "Invalid username" });
}

const user = await users.findOne({
  tenantId: { $eq: req.auth.tenantId },
  username: { $eq: username }
});
~~~

Ở đây `$eq` và tên field do **code** chọn; `username` đã được giới hạn là string. Object như `{"$ne": null}` không thể đi qua validation dành cho username.

Không nên xem `$eq` là “phép khử độc” cho mọi kiểu dữ liệu: điểm quan trọng là **schema đúng kiểu, toán tử cố định và access scope đúng quyền**.

## 4. Object spread có thể ghi đè tenant filter

Một pattern thường thấy:

~~~javascript
// SAI: client có thể cung cấp key tenantId.
const filter = {
  tenantId: req.auth.tenantId,
  ...req.body.filter
};
const docs = await documents.find(filter).toArray();
~~~

Trong JavaScript, object spread sau ghi đè các key trùng có trước. Nếu `req.body.filter` có `tenantId` khác, filter cuối có thể không còn bảo vệ tenant hiện tại. Nếu object có cấu trúc truy vấn lạ, client còn có thể thay đổi ngữ nghĩa hoặc chi phí truy vấn.

Đảo thứ tự:

~~~javascript
const filter = {
  ...req.body.filter,
  tenantId: req.auth.tenantId
};
~~~

có thể tránh ghi đè **key top-level** `tenantId`, nhưng không đủ an toàn: ứng dụng vẫn chấp nhận operator/field không có trong hợp đồng, thậm chí regex hoặc `$expr` tùy ý. Không nên biến cơ chế phân quyền thành câu đố về thứ tự spread.

Thiết kế tốt hơn là dựng từng trường được phép:

~~~javascript
const requestedStatus = req.body.status;
if (
  requestedStatus !== undefined &&
  !["draft", "published", "archived"].includes(requestedStatus)
) {
  return res.status(400).json({ error: "Invalid status" });
}

const filter = {
  tenantId: req.auth.tenantId,
  deletedAt: null
};

if (requestedStatus !== undefined) {
  filter.status = { $eq: requestedStatus };
}
const docs = await documents.find(filter).toArray();
~~~

**Lưu ý MongoDB:** `{ deletedAt: null }` thường khớp cả document có giá trị `null` **và document không tồn tại field đó**. Nếu nghiệp vụ cần phân biệt hai trường hợp, hãy quy định schema và predicate tương ứng thay vì dựa vào cú pháp này theo thói quen.

## 5. Điều kiện AND/OR và rủi ro bỏ qua tenant

Chính sách đọc ví dụ:

> Người dùng được đọc document chưa xóa, thuộc tenant hiện tại, **và** (là owner **hoặc** document được chia sẻ cho toàn tenant).

Biểu thức logic:

~~~text
tenant = activeTenant
AND deletedAt = null
AND (owner = currentUser OR visibility = tenant)
AND (điều kiện tìm kiếm hợp lệ)
~~~

Mẫu filter MongoDB tương ứng:

~~~javascript
const accessScope = {
  tenantId: auth.tenantId,
  deletedAt: null,
  $or: [
    { ownerId: auth.userId },
    { visibility: "tenant" }
  ]
};

const search = { status: { $eq: validatedStatus } };
const filter = { $and: [accessScope, search] };

const docs = await documents.find(filter).toArray();
~~~

`$and` bắt buộc cả access scope và search criteria đều đúng. Nó còn hữu ích khi hai nhóm điều kiện dùng các key có thể trùng như `$or`, tránh lỗi ghi đè khi gộp object.

### Cách nhóm sai

~~~javascript
// SAI: nhánh visibility không còn tenant constraint.
const filter = {
  $or: [
    { tenantId: auth.tenantId, ownerId: auth.userId },
    { visibility: "tenant" }
  ]
};
~~~

Ở đây, document có `visibility = "tenant"` **thuộc tenant khác** vẫn có thể khớp nhánh thứ hai. Đúng hơn:

~~~javascript
const filter = {
  tenantId: auth.tenantId,
  $or: [
    { ownerId: auth.userId },
    { visibility: "tenant" }
  ]
};
~~~

Trong MongoDB, các field trong cùng một object filter được kết hợp theo AND ngầm định (khi cấu trúc hợp lệ). Điều kiện tenant ở ngoài `$or` được áp dụng cho mọi nhánh.

**Rất quan trọng:** `$and: [accessScope, userFilter]` không tự xử lý NoSQL injection nếu `userFilter` là object do client kiểm soát. Client có thể yêu cầu những toán tử/query patterns không thuộc tính năng. Phải **validate và dựng search filter an toàn trước khi đưa vào `$and`**.

## 6. Tenant và role phải đến từ ngữ cảnh đã xác thực

Không dùng dữ liệu từ client để tự xác định quyền:

~~~json
{
  "tenantId": "tenant-99",
  "role": "admin",
  "filter": {
    "status": "published"
  }
}
~~~

Một client có thể thay body tùy ý. Việc `tenantId` là UUID hợp lệ hoặc `role` thuộc enum không chứng minh họ là thành viên của tenant hay thật sự có role đó.

~~~javascript
// SAI: client tự khai tenant và role.
const filter = {
  tenantId: req.body.tenantId
};
if (req.body.role === "admin") {
  delete filter.tenantId;
}
~~~

Backend nên tạo context như:

~~~javascript
// Các giá trị từ middleware auth và membership đã được xác minh.
const auth = {
  userId: req.auth.userId,
  tenantId: req.auth.activeTenantId,
  roles: req.auth.effectiveRoles
};
const accessScope = buildReadScope(auth);
~~~

Nếu người dùng được phép chuyển tenant, giá trị `tenantId` họ chọn chỉ là **yêu cầu chuyển ngữ cảnh**. Server phải kiểm tra membership và quyền thực tế rồi mới cấp active tenant context.

Với tính năng chia sẻ **xuyên tenant**, có thể cần scope phức tạp hơn tenant equality. Khi đó quyền mở rộng phải dựa trên grant/ACL có hiệu lực do backend kiểm tra, không dựa vào thao tác xóa tenant constraint theo yêu cầu client.

## 7. Xây read filter bằng schema allowlist

Ví dụ Node.js với MongoDB driver. Giả định:

- `auth.tenantId`, `auth.userId` là string do backend xác minh.
- Read policy là cùng tenant, chưa xóa; owner hoặc `visibility = "tenant"`.
- Search chỉ hỗ trợ `status` và `title`, đều là scalar string.
- Truy vấn `title` là so khớp chính xác, không dùng regex do client tự chọn.

~~~javascript
const ALLOWED_STATUS = new Set(["draft", "published", "archived"]);

function assertPlainObject(value) {
  if (
    value === null ||
    typeof value !== "object" ||
    Array.isArray(value) ||
    Object.getPrototypeOf(value) !== Object.prototype
  ) {
    throw new Error("Expected a plain object");
  }
}

function parseDocumentSearch(rawSearch) {
  assertPlainObject(rawSearch);
  const keys = Object.keys(rawSearch);
  if (keys.some((key) => !["status", "title"].includes(key))) {
    throw new Error("Unknown search field");
  }

  const result = {};
  if (Object.prototype.hasOwnProperty.call(rawSearch, "status")) {
    if (
      typeof rawSearch.status !== "string" ||
      !ALLOWED_STATUS.has(rawSearch.status)
    ) {
      throw new Error("Invalid status");
    }
    result.status = rawSearch.status;
  }

  if (Object.prototype.hasOwnProperty.call(rawSearch, "title")) {
    if (
      typeof rawSearch.title !== "string" ||
      rawSearch.title.length < 1 ||
      rawSearch.title.length > 120
    ) {
      throw new Error("Invalid title");
    }
    result.title = rawSearch.title;
  }
  return result;
}

function buildReadScope(auth) {
  if (
    !auth ||
    typeof auth.tenantId !== "string" ||
    auth.tenantId.length === 0 ||
    typeof auth.userId !== "string" ||
    auth.userId.length === 0
  ) {
    throw new Error("Invalid authenticated context");
  }

  return {
    tenantId: { $eq: auth.tenantId },
    deletedAt: null,
    $or: [
      { ownerId: { $eq: auth.userId } },
      { visibility: { $eq: "tenant" } }
    ]
  };
}

function buildReadFilter(auth, rawSearch) {
  const search = parseDocumentSearch(rawSearch);
  const terms = [buildReadScope(auth)];

  if (search.status !== undefined) {
    terms.push({ status: { $eq: search.status } });
  }
  if (search.title !== undefined) {
    terms.push({ title: { $eq: search.title } });
  }
  return { $and: terms };
}

const filter = buildReadFilter(req.auth, req.body.search ?? {});
const docs = await documents
  .find(filter, {
    projection: { _id: 1, title: 1, status: 1, updatedAt: 1 }
  })
  .limit(50)
  .toArray();
~~~

Tất cả field/operator của query (`$and`, `$or`, `$eq`, `tenantId`, `status`...) được **server viết trước**. Client chỉ chọn giá trị scalar cho những trường đã được phép.

Những giới hạn cần lưu ý:

1. `assertPlainObject` phù hợp với object JSON thông thường; nếu framework có object prototype null hoặc thư viện schema riêng, hãy điều chỉnh kiểm tra đầu vào cho đúng hợp đồng. Không dùng kiểm tra này như một cơ chế bảo vệ nguyên mẫu duy nhất.
2. `deletedAt: null` khớp null và field chưa tồn tại theo ngữ nghĩa MongoDB; dùng schema trạng thái phù hợp.
3. `projection` chỉ giới hạn những field được trả về ở ví dụ. Dữ liệu có phân quyền theo field riêng phải có chính sách thích hợp, không dựa vào việc frontend không hiển thị.
4. Limit 50 cần được thay bằng pagination/limit theo sản phẩm và kết hợp index/timeout khi khối lượng lớn.
5. Mã ví dụ giả định quyền membership và active tenant đã được xác minh từ backend.

## 8. Truy cập theo ID: tránh BOLA/IDOR

Một endpoint `GET /api/documents/:id` thường mắc lỗi:

~~~javascript
// SAI: chỉ biết _id không có nghĩa được xem tài liệu.
const doc = await documents.findOne({ _id: parsedId });
~~~

ObjectId khó đoán không phải biện pháp authorization. ID có thể xuất hiện trong URL, log, link chia sẻ, cache, response của API khác hoặc bị lộ theo nhiều cách.

Nếu collection lưu `_id` dưới dạng MongoDB ObjectId, hãy parse chặt chẽ:

~~~javascript
import { ObjectId } from "mongodb";

function parseDocumentId(raw) {
  if (
    typeof raw !== "string" ||
    !/^[0-9a-fA-F]{24}$/.test(raw)
  ) {
    throw new Error("Invalid document ID");
  }
  return new ObjectId(raw);
}

const id = parseDocumentId(req.params.id);
const filter = {
  $and: [
    buildReadScope(req.auth),
    { _id: { $eq: id } }
  ]
};

const doc = await documents.findOne(filter, {
  projection: { _id: 1, title: 1, status: 1 }
});
~~~

Nếu schema sử dụng ID string hoặc UUID, phải parse và bind đúng kiểu tương ứng. Một string giống ObjectId không tự bằng ObjectId trong database.

Đối với “không có document” và “không có quyền”, nhiều API trả cùng mã `404` để hạn chế tiết lộ sự tồn tại; đó là quyết định thiết kế phản hồi, **không thay thế filter phân quyền**.

## 9. Read scope khác write scope

Document có `visibility = "tenant"` thường được cả tenant đọc. Điều đó không có nghĩa mọi thành viên được phép sửa hoặc xóa.

~~~javascript
// SAI: sử dụng read policy cho thao tác sửa.
await documents.updateOne(
  {
    _id: id,
    tenantId: req.auth.tenantId,
    $or: [
      { ownerId: req.auth.userId },
      { visibility: "tenant" }
    ]
  },
  { $set: { title: req.body.title } }
);
~~~

Nên xây write scope tách biệt:

~~~javascript
function validateTitle(title) {
  if (
    typeof title !== "string" ||
    title.length < 1 ||
    title.length > 120
  ) {
    throw new Error("Invalid title");
  }
  return title;
}

function buildOwnerWriteFilter(auth, id) {
  return {
    _id: { $eq: id },
    tenantId: { $eq: auth.tenantId },
    ownerId: { $eq: auth.userId },
    deletedAt: null
  };
}

const title = validateTitle(req.body.title);
const result = await documents.updateOne(
  buildOwnerWriteFilter(req.auth, id),
  { $set: { title, updatedAt: new Date() } }
);

if (result.matchedCount === 0) {
  // Không tồn tại hoặc không có quyền sửa.
}
~~~

Filter phân quyền nằm **ngay trong câu lệnh update**, tránh chỉ kiểm quyền ở một thao tác đọc trước đó. Nếu làm “đọc tài liệu → kiểm quyền → update chỉ theo ID”, owner hoặc trạng thái có thể đổi giữa hai bước (rủi ro *time-of-check/time-of-use*).

### Mass assignment không phải operator injection, nhưng vẫn phá quyền

~~~javascript
// SAI: body tùy ý có thể sửa tenantId, ownerId, visibility hoặc ACL.
await documents.updateOne(
  buildOwnerWriteFilter(req.auth, id),
  { $set: req.body }
);
~~~

Hãy tạo `$set` từ những field được phép cập nhật. Các thao tác chuyển owner, đổi tenant hoặc cấp editor cần endpoint/quy trình riêng có kiểm tra quyền tương ứng.

## 10. Delete, replace, upsert và optimistic concurrency

### Delete

~~~javascript
const deleted = await documents.deleteOne({
  _id: id,
  tenantId: req.auth.tenantId,
  ownerId: req.auth.userId
});
~~~

Với soft delete, dùng `updateOne` với `$set: { deletedAt: new Date() }` và điều kiện trạng thái phù hợp. Không delete chỉ theo ID.

### Replace

`replaceOne` có thể thay thế nhiều field hơn một thao tác patch. Phải tạo replacement từ schema đã validate và giữ immutable fields như tenant/owner trong phạm vi được phép. Với chỉnh sửa vài field, `updateOne` có `$set` giới hạn thường dễ review hơn.

### Upsert

Khi bật `upsert: true`, `updateOne` có thể **tạo document mới nếu không có match**. Một API chỉ có ý định “sửa tài liệu mình sở hữu” thường không được bật upsert tùy tiện, vì trường hợp tài liệu hiện có nhưng không thuộc quyền có thể dẫn tới nhánh insert ngoài ý định.

Chỉ dùng upsert nếu nghiệp vụ hỗ trợ cả quyền **tạo và cập nhật**. Kiểm tra ID, tenant, owner, field được insert, `$setOnInsert`, unique index và hành vi cạnh tranh.

### Concurrency

Nếu cần kiểm soát việc cập nhật đồng thời, có thể thêm `version` hoặc `updatedAt` vào filter rồi tăng version nguyên tử. Predicate phân quyền và predicate chống ghi đè thay đổi là hai điều kiện độc lập nhưng có thể kết hợp trong cùng một thao tác.

## 11. Count, distinct và export vẫn phải tuân theo scope

Một API bảo vệ danh sách nhưng quên bộ đếm:

~~~javascript
const docs = await documents.find(readFilter).toArray();

// SAI: đếm toàn bộ collection bất kể quyền.
const total = await documents.countDocuments({});
~~~

Thống kê cũng có thể rò rỉ dữ liệu, dù không trả nội dung document. Nên dùng cùng read scope:

~~~javascript
const filter = buildReadFilter(req.auth, parsedSearch);

const [docs, total] = await Promise.all([
  documents
    .find(filter, {
      projection: { _id: 1, title: 1, status: 1 }
    })
    .limit(50)
    .toArray(),
  documents.countDocuments(filter)
]);
~~~

Tương tự cho `distinct`, CSV export, dashboard, notification count, báo cáo định kỳ và API gợi ý. Hai truy vấn trên có thể phản ánh hai thời điểm khác nhau nếu dữ liệu đang thay đổi; nếu cần snapshot nhất quán, dùng transaction/read concern phù hợp. **Tính nhất quán về thời gian** khác với yêu cầu cả hai truy vấn có **phạm vi quyền giống nhau**.

## 12. Aggregation và rủi ro mở lại phạm vi dữ liệu

Ví dụ một pipeline báo cáo:

~~~javascript
const pipeline = [
  { $match: buildReadScope(req.auth) },
  { $group: { _id: "$status", total: { $sum: 1 } } },
  { $sort: { _id: 1 } }
];

const report = await documents.aggregate(pipeline).toArray();
~~~

`$match` đặt access scope ở đầu, và các stage trong ví dụ chỉ tổng hợp trên tài liệu đã được match. Nhưng điều này **không đủ cho mọi pipeline**:

- `$lookup` có thể đưa tài liệu từ **collection khác** vào kết quả; joined documents cũng cần chính sách truy cập tương ứng.
- `$unionWith` hoặc stage thay đổi nguồn đầu vào cần được review vì kết quả có thể không còn là tập con của collection đã scope trước đó.
- `$facet` có nhiều nhánh, cần biết từng nhánh xử lý những nguồn dữ liệu nào.
- Các stage có khả năng ghi dữ liệu hoặc diễn giải biểu thức phức tạp không nên được nhận từ pipeline tùy ý của client.

Không làm:

~~~javascript
// SAI: client được quyền chỉ định cả aggregation pipeline.
const result = await documents
  .aggregate(req.body.pipeline)
  .toArray();
~~~

Nếu sản phẩm thật sự cho phép người dùng định nghĩa một ngôn ngữ truy vấn nâng cao, đó là **một tính năng có mô hình quyền riêng**: cần DSL hạn chế, parser, allowlist stage/operator, hạn mức tài nguyên và chính sách quyền đối với từng collection.

## 13. Regex, expression và những toán tử khác

MongoDB hỗ trợ toán tử có ý nghĩa mạnh như `$or`, `$ne`, `$expr`, `$regex`, và những cơ chế đặc thù khác tùy phiên bản. Một ứng dụng chỉ có chức năng tìm theo title/status thường không có lý do để cho client gửi toàn bộ query object.

### Regex

Không nên lấy input làm mẫu regular expression tùy ý:

~~~javascript
// RỦI RO: q được diễn giải thành cú pháp regex.
const filter = { title: { $regex: req.query.q } };
~~~

Nếu tính năng yêu cầu tìm substring literal, hãy escape regex metacharacters, kiểm tra độ dài và dùng options cố định:

~~~javascript
function escapeRegexLiteral(value) {
  return value.replace(/[.*+?^$(){}|[\]\\]/g, "\\$&");
}

function makeTitleSubstringTerm(raw) {
  if (typeof raw !== "string" || raw.length < 1 || raw.length > 80) {
    throw new Error("Invalid search text");
  }
  return {
    title: {
      $regex: escapeRegexLiteral(raw),
      $options: "i"
    }
  };
}
~~~

Regex đã escape giúp input không quyết định cú pháp pattern, nhưng truy vấn substring có thể tốn tài nguyên và khó dùng index. Với tìm kiếm quy mô lớn, cân nhắc text/search index phù hợp. Đặt giới hạn kết quả, thời gian và chi phí truy vấn; không coi không có injection là đồng nghĩa với không có nguy cơ DoS.

### Chỉ lọc key bắt đầu bằng $ có đủ không?

Không. Một blacklist key có thể bỏ sót cấu trúc lồng nhau hoặc dữ liệu bị parse/giải mã khác nhau ở các tầng. Một object không chứa ký tự `$` vẫn có thể gây authorization bug nếu làm ghi đè `tenantId`, `ownerId` hoặc bị nhóm `$or` sai. **Schema allowlist và server-side query construction** vẫn là cơ chế ưu tiên.

## 14. JSON escape, parser khác nhau và prototype pollution

Một JSON key có thể dùng Unicode escape:

~~~json
{
  "username": {
    "\u0024ne": null
  }
}
~~~

Sau `JSON.parse`, key `"\u0024ne"` trở thành `"$ne"`. Do đó, việc quét raw JSON để tìm literal `"$ne"` không phản ánh chắc chắn object mà query engine nhận. Validate **cấu trúc sau parse**, bao gồm kiểu của `username`.

Các tình huống kiểm thử:

1. **Query string/form parser:** có parser hỗ trợ cách biểu diễn nested keys, có parser không; không mặc định mọi field đều là string.
2. **Duplicate keys:** các tầng có thể chọn giá trị đầu/cuối hoặc đưa thành array. API cần chính sách rõ ràng, nhất quán giữa gateway và handler.
3. **Độ sâu object:** giới hạn nested objects/arrays để tránh xử lý tốn tài nguyên.
4. **Canonicalization:** chỉ decode đúng giao thức; tránh decode lần hai sau validation khiến giá trị đổi nghĩa.
5. **Prototype pollution:** key như `__proto__` nguy hiểm trong một số thao tác merge/gán. `JSON.parse` đơn thuần không tự làm ô nhiễm prototype; điểm rủi ro là cách ứng dụng sử dụng object đã parse.
6. **Kiểu ID:** string, ObjectId và UUID không tự tương đương. Validation phải phù hợp schema lưu trữ.

Một giá trị đã được canonicalize không trở thành dữ liệu có thẩm quyền. Nó vẫn phải được kiểm tra theo schema và authorization.

## 15. ODM như Mongoose không thay thế policy engine

Mongoose và các ODM hỗ trợ schema, casting, query builders, middleware và một số tùy chọn bảo vệ filter. Tuy nhiên:

- Schema casting không xác nhận người dùng có quyền với tenant hoặc document.
- Filter middleware tự thêm tenant có thể không áp dụng cho mọi đường đi: native driver, aggregation, bulk operations hoặc code chạy ngoài model.
- Những tùy chọn hạn chế operator/unknown fields có phạm vi và hành vi phụ thuộc phiên bản; không thể coi chúng là authorization.
- Một `ObjectId` hợp lệ vẫn có thể chỉ tới tài liệu ngoài quyền.
- `populate`, `aggregate` hoặc các phép join phải xem xét quyền trên dữ liệu được nối thêm.

Ví dụ Mongoose:

~~~javascript
const doc = await DocumentModel.findOne({
  _id: validatedId,
  tenantId: auth.tenantId,
  ownerId: auth.userId
})
  .select("title status updatedAt")
  .lean();
~~~

Đây là truy vấn **owner-only**. Nếu ứng dụng có chính sách chia sẻ read, cần thay bằng read scope được thiết kế rõ; không dùng `ownerId` cho mọi use case hoặc bỏ hoàn toàn predicate vì “ODM đã validate”.

## 16. Đưa authorization vào thao tác ghi để giảm TOCTOU

Chính sách: chỉ owner được sửa title khi tài liệu còn `status = "draft"`. Một chuỗi thao tác dễ sai:

~~~javascript
const doc = await documents.findOne({ _id: id });
if (doc.ownerId === auth.userId && doc.status === "draft") {
  // SAI: thao tác thứ hai không còn giữ tenant/owner/status.
  await documents.updateOne(
    { _id: id },
    { $set: { title: validatedTitle } }
  );
}
~~~

Document có thể đổi owner/status giữa lần đọc và lần update; hơn nữa lần đọc ban đầu còn thiếu tenant constraint. Dùng filter bao gồm toàn bộ điều kiện tại lúc ghi:

~~~javascript
const result = await documents.updateOne(
  {
    _id: id,
    tenantId: auth.tenantId,
    ownerId: auth.userId,
    status: "draft"
  },
  {
    $set: { title: validatedTitle, updatedAt: new Date() }
  }
);
~~~

Nếu policy phụ thuộc nhiều document/collection, ví dụ membership nằm ở nơi khác, cần transaction, thiết kế ACL hoặc kiểm tra trạng thái đủ chặt theo mô hình nhất quán của hệ thống. Đưa predicate vào một thao tác update giảm một lớp race nhưng không tự biến mọi policy đa nguồn thành atomic.

### Chỉ mục không thay authorization

Compound index như `{ tenantId: 1, ownerId: 1, updatedAt: -1 }` có thể giúp một dạng truy vấn phổ biến. Nhưng phải đo theo `explain` với dữ liệu đại diện; `$or` owner/visibility có thể cần chiến lược index khác. Index tối ưu hiệu năng, **không xác minh quyền**.

## 17. Ma trận kiểm thử document filter authorization

| Trường hợp | Thiết lập/đầu vào | Kết quả mong đợi |
|---|---|---|
| Owner đọc private | Đúng tenant, đúng owner | Đọc được |
| Người khác đọc private | Cùng tenant, khác owner | Không đọc được |
| Đọc tài liệu tenant-visible | Cùng tenant, khác owner | Đọc được theo policy |
| Tenant-visible chéo tenant | Visibility giống nhau, tenant khác | Không trả về |
| ID tài liệu ngoài quyền | ID thực thuộc tenant khác | Không lộ dữ liệu |
| Client tự gửi tenantId | Body đổi thành tenant khác | Bị từ chối hoặc không được dùng làm scope |
| Client tự gửi role | `role: "admin"` | Không được nâng quyền |
| Operator injection | `title: {"$ne": null}` | Schema từ chối |
| Filter override | `tenantId`, `ownerId`, `$or` do client gửi | Không được dùng làm cấu trúc query |
| Unicode operator key | JSON key `"\u0024ne"` | Không lọt qua schema |
| Duplicate field | Hai giá trị cho `status` | Parser/schema xử lý nhất quán |
| Sort field ngoài allowlist | Tên field nội bộ | Từ chối |
| Regex quá dài/phức tạp | Query không giới hạn | Từ chối/áp giới hạn |
| Read rồi update | Tài liệu shared của người khác | Đọc được nhưng không sửa được |
| Update cross-tenant | ID hợp lệ của tenant khác | `matchedCount = 0` |
| Mass assignment | Body có `ownerId`, `tenantId` | Không đổi field đặc quyền |
| Delete sai quyền | Người chỉ có read | Không xóa |
| Upsert ngoài ý định | Không khớp write scope | Không tạo mới nếu endpoint chỉ có quyền sửa |
| Count/export | Hai tenant có dữ liệu khác nhau | Chỉ thống kê/xuất phạm vi read |
| Lookup/union | Joined documents thuộc tenant khác | Không lộ qua aggregation |
| Job dùng filter đã lưu | Cấu hình cũ hoặc có operator lạ | Revalidate, scope vẫn áp dụng |
| Quyền bị thu hồi | ACL thay đổi trước request mới | Không còn quyền |

### Fixture đặc biệt hiệu quả để phát hiện lỗi OR

~~~text
A: tenant-42, owner=user-7, visibility=private
B: tenant-42, owner=user-8, visibility=tenant
C: tenant-42, owner=user-8, visibility=private
D: tenant-99, owner=user-8, visibility=tenant
~~~

Với `auth = {tenantId: "tenant-42", userId: "user-7"}`, scope đọc minh họa phải trả **A và B**, không trả **C hoặc D**. Nếu developer vô tình đặt tenant constraint chỉ trong nhánh owner của `$or`, tài liệu D có thể bị trả nhầm. Test này kiểm **logic phân quyền**, không cần khai thác một payload phức tạp.

## 18. Unit test cho query builder

Ví dụ Node.js `node:test`; giả định các hàm ở mục 7 đã được định nghĩa trong cùng test file hoặc import từ module dự án:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

const auth = { tenantId: "tenant-42", userId: "user-7" };

test("read filter keeps the server-owned scope", () => {
  const filter = buildReadFilter(auth, {
    status: "published",
    title: "Quarterly plan"
  });

  assert.deepEqual(filter, {
    $and: [
      {
        tenantId: { $eq: "tenant-42" },
        deletedAt: null,
        $or: [
          { ownerId: { $eq: "user-7" } },
          { visibility: { $eq: "tenant" } }
        ]
      },
      { status: { $eq: "published" } },
      { title: { $eq: "Quarterly plan" } }
    ]
  });
});

test("operator object cannot stand in for title", () => {
  assert.throws(
    () => buildReadFilter(auth, { title: { $ne: null } }),
    /Invalid title/
  );
});

test("client cannot define authorization fields", () => {
  assert.throws(
    () => buildReadFilter(auth, { tenantId: "tenant-99" }),
    /Unknown search field/
  );
  assert.throws(
    () => buildReadFilter(auth, { $or: [] }),
    /Unknown search field/
  );
});

test("only allowed statuses can be searched", () => {
  assert.throws(
    () => buildReadFilter(auth, { status: "everything" }),
    /Invalid status/
  );
});

test("scope requires verified identity fields", () => {
  assert.throws(
    () => buildReadFilter({ userId: "user-7" }, {}),
    /Invalid authenticated context/
  );
});
~~~

Các unit test chứng minh **cấu trúc filter được hàm tạo đúng theo contract**. Chúng không chứng minh toàn ứng dụng luôn sử dụng filter này. Cần integration test trên MongoDB test instance, dùng fixture đa tenant và kiểm tra ID kết quả, các field trả về, `matchedCount`, `deletedCount`, số liệu báo cáo và dữ liệu sau update/delete.

### Quy trình integration test

1. Seed fixture A/B/C/D trong collection test.
2. Dựng auth context qua cơ chế test được cho phép (không chỉ đưa `role` vào body).
3. Gửi request với data thông thường, object operator và unknown fields.
4. Kiểm tra **ID/field thực sự được trả về**, không chỉ HTTP status.
5. Thử update/delete với user read-only và ghi nhận bản ghi trước/sau.
6. Kiểm tra count, export và aggregation cùng scope.
7. Thu hồi quyền editor hoặc chuyển owner, kiểm tra request kế tiếp và background job.

Không chạy thử nghiệm trên database sản xuất hoặc dùng tài khoản có quyền quản trị không cần thiết.

## 19. Quan sát vận hành và kiểm soát tài nguyên

Khi điều tra NoSQL injection hay BOLA/IDOR, cần theo dõi:

- Raw request được parser nào xử lý? Kiểu dữ liệu sau parse có còn như schema dự kiến không?
- `tenantId`, `userId`, role, owner và shared grants được lấy từ nguồn nào?
- Có object spread, Object.assign hoặc deep merge nào đưa cấu trúc client vào filter không?
- Các nhánh `$or` được nhóm ra sao? Tenant có được áp dụng cho **mọi nhánh** không?
- Mỗi thao tác read/update/delete có dùng scope theo hành động riêng không?
- Count, aggregation, populate/lookup, export hoặc bulkWrite có đường code bỏ qua policy không?
- Trong kết quả có document thuộc tenant khác hoặc field ngoài quyền không?

Logging nên dùng correlation ID, endpoint, policy name, loại query, số kết quả, số bản ghi ảnh hưởng, độ trễ và mã lỗi. Tránh ghi nguyên dữ liệu cá nhân, token hoặc toàn bộ query chứa thông tin nhạy cảm. Nên giới hạn thời gian, số trang, độ dài string, kích thước array và chi phí regex; một filter không có injection vẫn có thể gây quá tải.

## 20. Các sai lầm phổ biến

| Cách làm sai | Nguy cơ | Biện pháp thay thế |
|---|---|---|
| `find(req.body.filter)` | Client chọn toán tử/query object | Schema + server-side query builder |
| `{tenantId, ...userFilter}` | Ghi đè tenant | Không spread untrusted filter |
| Đảo spread rồi coi an toàn | Vẫn chấp nhận expression/operator lạ | Tạo field được phép rõ ràng |
| Tenant chỉ nằm trong một nhánh OR | Nhánh khác có thể vượt tenant | Tenant là điều kiện AND cho mọi nhánh |
| `findOne({_id})` | IDOR/BOLA | Đưa read scope vào query |
| Dùng read scope để update | Người đọc có thể sửa | Scope theo từng action |
| `$set: req.body` | Mass assignment | Allowlist các field được cập nhật |
| `upsert:true` cho endpoint edit | Tạo document khi không khớp quyền | Policy create/update riêng |
| Count không có filter | Rò rỉ thống kê | Dùng cùng read scope |
| `$lookup` không kiểm quyền | Rò rỉ qua dữ liệu join | Kiểm policy từng nguồn liên quan |
| Dùng regex tùy ý của client | Lạm dụng pattern/chi phí | Escape literal, giới hạn, search index |
| Tin schema ODM tự cấp quyền | Casting không phải authorization | Policy server + integration test |
| Tin cấu hình từ database | Second-order injection/bypass | Revalidate, apply scope lại |
| Kiểm HTTP 200 mà không xem dữ liệu | Không thấy record bị lộ/sửa sai | Assert ID/fields/counts/mutations |

## 21. Checklist code review

1. Chính sách quyền đọc, sửa, xóa và quyền theo field có được mô tả rõ không?
2. Active tenant và roles có được xác minh từ auth/membership thay vì request body không?
3. Có đường query nào dùng nguyên `req.body.filter`, `req.query` hoặc raw pipeline không?
4. Mọi field và operator tìm kiếm có được dựng từ allowlist sau parsing không?
5. Access scope có bắt buộc trong mọi nhánh `$or` và kết hợp đúng với search criteria không?
6. Các endpoint theo `_id` có thêm tenant/owner/ACL đúng hành động không?
7. Update/delete có kiểm quyền ngay trong filter thay vì chỉ ở lần đọc trước không?
8. Các field nhạy cảm `tenantId`, `ownerId`, `editors`, `visibility` có chống mass assignment không?
9. Có dùng upsert, replace, bulkWrite hoặc aggregation và đã review các đường này không?
10. Count, export, report và background jobs có cùng chính sách quyền tương ứng không?
11. Các collection được join có được kiểm tra quyền không?
12. Có test đa tenant, khác owner, ACL thu hồi, operator injection, ID sai kiểu và write vượt quyền không?
13. Có giới hạn query cost, limit, index, projection và logging phù hợp không?

## 22. Bài tập tình huống: hồ sơ chia sẻ trong tổ chức

Ứng dụng có document:

~~~json
{
  "_id": "ObjectId thực của document trong database",
  "tenantId": "tenant-42",
  "ownerId": "user-7",
  "visibility": "private",
  "status": "draft",
  "title": "Project notes",
  "editors": ["user-9"],
  "deletedAt": null
}
~~~

API tìm kiếm nhận:

~~~json
{
  "search": {
    "status": "draft",
    "title": "Project notes"
  },
  "sortBy": "recent",
  "pageSize": 20
}
~~~

Chính sách:

- Thành viên chỉ được hoạt động trong tenant đã xác minh.
- Owner đọc và sửa tài liệu chưa xóa.
- Thành viên cùng tenant có thể đọc tài liệu có `visibility = "tenant"`, nhưng không mặc nhiên sửa.
- Editor trong ACL có thể sửa một tập field được phép, không được đổi tenant/owner.
- Field `internalComments` chỉ dành cho quyền cao hơn.

Hãy thực hiện:

1. Thiết kế schema cho `search`: chỉ `status`, `title` dạng string; từ chối object operators và unknown fields.
2. Viết `buildReadScope` và `buildEditScope` có quyền khác nhau; nêu cách xác minh editor và cách xử lý quyền bị thu hồi.
3. Tạo read filter bằng `$and`; sort key và pageSize đi qua allowlist/giới hạn.
4. Tạo endpoint tra cứu theo `_id` có tenant + read scope. Chọn projection không chứa `internalComments`.
5. Tạo thao tác update nguyên tử, có edit scope và `$set` chỉ field được sửa.
6. Tạo fixture cho hai tenant, nhiều owner/editor/viewer, tài liệu private/tenant-visible và kiểm tra kết quả theo từng role.
7. Kiểm thử count và báo cáo tổng hợp, nhất là pipeline có `$lookup`.
8. Kiểm tra xử lý khi quyền editor bị thu hồi trước lúc background job thực thi.

Đáp án cần thể hiện **nguồn của từng predicate**, phân biệt quyền đọc/ghi, query thực tế và kết quả kiểm thử; chỉ từ chối ký tự `$` là chưa đủ.

## 23. Câu hỏi tự kiểm tra

1. Document filter authorization khác schema validation và authentication ở điểm nào?
2. Tại sao biết một ObjectId hợp lệ không chứng minh quyền đọc tài liệu?
3. Vì sao `{"username":{"$ne":null}}` có thể thay đổi ý nghĩa query?
4. Đảo vị trí object spread có phải giải pháp đủ để chống NoSQL injection không?
5. So sánh `tenant AND (owner OR shared)` với `(tenant AND owner) OR shared`.
6. `$and` có làm một raw user filter trở nên đáng tin không? Vì sao?
7. Đọc được tài liệu có `visibility = "tenant"` có đồng nghĩa được sửa không?
8. Vì sao filter `updateOne` nên chứa quyền và trạng thái thay vì chỉ `_id`?
9. Nguy cơ của `$set: req.body` là gì?
10. Vì sao `upsert: true` cần được review theo quyền tạo?
11. Count và aggregation có thể tiết lộ dữ liệu như thế nào dù không trả raw document?
12. `$match` ở đầu pipeline có bảo vệ mọi `$lookup` không?
13. JSON key `"\u0024ne"` có giá trị gì sau parse?
14. Vì sao filter lấy từ cấu hình đã lưu vẫn phải kiểm tra lại?
15. Kiểm thử nào chứng minh không có kết quả của tenant khác hoặc thao tác sửa sai quyền?

## Kết luận

**Document filter authorization** giữ ranh giới quan trọng của NoSQL: client chỉ được đưa ra tiêu chí tìm kiếm, còn **phạm vi dữ liệu được phép** do backend xây từ danh tính, membership, quyền và hành động đã xác minh. Schema validation giúp chặn object/operator injection; query builder và allowlist ngăn client quyết định cấu trúc; `$and`/`$or` đúng nhóm giữ điều kiện tenant/owner ở mọi nhánh. Các thao tác theo ID, update/delete, count, aggregation, export và job đều phải thực thi phạm vi quyền tương ứng. Kết quả an toàn được chứng minh bằng dữ liệu và tác động thực tế của kiểm thử, không chỉ bởi việc câu truy vấn thực thi thành công.
