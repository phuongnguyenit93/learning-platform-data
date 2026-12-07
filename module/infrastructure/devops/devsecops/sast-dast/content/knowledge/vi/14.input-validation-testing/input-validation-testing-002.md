# NoSQL injection và thao tác truy vấn từ dữ liệu không tin cậy

## Mục tiêu bài học

Nhiều ứng dụng web và API lưu trữ dữ liệu trong MongoDB, Elasticsearch, Couchbase, DynamoDB hoặc các hệ quản trị NoSQL khác. Dù không xây dựng câu lệnh SQL truyền thống, ứng dụng vẫn có thể gặp **injection** nếu dữ liệu do client kiểm soát bị sử dụng làm **cấu trúc truy vấn**, toán tử, biểu thức lọc hoặc tên trường mà server không định kiểm soát. Một object JSON vô hại về cú pháp có thể mang ý nghĩa đặc biệt đối với bộ máy truy vấn khi được chuyển thẳng vào driver.

Bài học thuộc chương **Kiểm thử đầu vào** của module **DEVSECOPS_SAST_DAST**. Mục tiêu là hiểu cơ chế **NoSQL injection và thao tác truy vấn từ dữ liệu không tin cậy**, biết kiểm chứng một cảnh báo từ **SAST (Semgrep, CodeQL)** và kiểm thử hành vi bằng **DAST (OWASP ZAP)** trên môi trường được phép. Trọng tâm là kiểm soát **ranh giới dữ liệu và cấu trúc truy vấn**, tránh xem việc ứng dụng dùng NoSQL là bằng chứng nó miễn nhiễm với injection.

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa **giá trị dữ liệu** và **cấu trúc truy vấn do database diễn giải**.
- Nhận diện các source, bước truyền dữ liệu và sink thường gặp trong ứng dụng Node.js/Express kết nối MongoDB.
- Phân biệt **operator injection**, thao túng điều kiện lọc, truy vấn/aggregation động và các rủi ro liên quan như regex quá tốn tài nguyên.
- Đọc ví dụ mã nguy hiểm và viết bản sửa bằng **schema validation, allowlist và điều kiện truy vấn do server quyết định**.
- Lập ma trận kiểm thử DAST an toàn cho input kiểu string/object/array, quyền theo tenant và dữ liệu thử.
- Đánh giá false positive/false negative, giới hạn của rule và độ phủ CI/CD.

## 1. NoSQL injection là gì?

**NoSQL injection** là tình huống đầu vào không đáng tin có thể làm thay đổi logic của một truy vấn hoặc thao tác dữ liệu trong hệ NoSQL vượt ngoài ý định của ứng dụng. Cơ chế cụ thể phụ thuộc **database**, driver, ngôn ngữ và cách ứng dụng xây dựng truy vấn. Không tồn tại một cú pháp injection dùng chung cho mọi hệ NoSQL.

Trong hệ cơ sở dữ liệu document như MongoDB, một truy vấn thường được biểu diễn dưới dạng **object**. Một số khóa bắt đầu bằng dấu **$** được hiểu là toán tử truy vấn khi chúng nằm ở **vị trí cấu trúc của filter**, chẳng hạn $eq, $ne, $in hoặc $or. Nếu ứng dụng dự kiến nhận một chuỗi nhưng lại cho phép client đưa trực tiếp một object chứa operator vào filter, ý nghĩa truy vấn có thể thay đổi.

Ví dụ về hai cấu trúc khác nhau:

~~~javascript
// Giá trị cố định do server đưa vào filter.
const fixedFilter = { status: "active" };

// Cấu trúc query có toán tử; chỉ nên được tạo bởi logic server tin cậy.
const operatorFilter = { status: { $ne: "archived" } };
~~~

Trong ví dụ này, toán tử **$ne** có ý nghĩa “không bằng” khi được driver/database diễn giải trong filter. Đây là chức năng hợp lệ của MongoDB; lỗi bảo mật xuất hiện khi **client tự chọn cấu trúc/toán tử** tại nơi server chỉ định cho client nhập giá trị.

**Điểm mấu chốt:** JSON, NoSQL và toán tử $ không tự thân là lỗ hổng. Rủi ro nằm ở việc ứng dụng **trao quyền điều khiển cấu trúc truy vấn cho dữ liệu không tin cậy** hoặc cho phép thay đổi phạm vi dữ liệu được đọc/ghi.

### Các tác động có thể xảy ra

| Kiểu tác động | Tình huống | Tác hại cần đánh giá |
| --- | --- | --- |
| Nới rộng điều kiện lọc | Client đưa điều kiện không theo quy tắc tìm kiếm | Trả nhiều bản ghi hơn dự định |
| Bỏ qua điều kiện nghiệp vụ | Filter từ client thay điều kiện status/owner cố định | Đọc dữ liệu chưa công bố hoặc không thuộc quyền |
| Lẫn ranh giới tenant | Truy vấn không ràng buộc tenant server-side | Truy cập chéo khách hàng/đơn vị |
| Thay đổi logic xác thực | Dữ liệu cấu trúc đi vào truy vấn chọn principal | Có thể góp phần vào auth bypass nếu toàn bộ luồng xác thực cũng sai |
| Thay đổi thao tác update | Update document hoặc field name do client kiểm soát | Thay đổi field nhạy cảm hoặc nhiều bản ghi |
| Tạo truy vấn tốn tài nguyên | Regex phức tạp, phạm vi tìm kiếm quá rộng | Tăng độ trễ, CPU/memory hoặc gây từ chối dịch vụ |

Không nên đánh đồng mọi trường hợp trên với **thực thi mã từ xa**. Ví dụ, query operator injection thông thường có thể gây **thao túng logic dữ liệu** mà không có bất kỳ khả năng thực thi lệnh hệ điều hành nào. Các tính năng có biểu thức thực thi động, khi được hệ quản trị/phiên bản cho phép, cần xem xét riêng.

## 2. Hiểu ranh giới giữa data và query structure

Xét API tìm tài khoản theo trạng thái. Server muốn chỉ cho người dùng đang đăng nhập tìm các tài khoản có trạng thái trong danh sách đã phê duyệt.

~~~mermaid
flowchart LR
    A["Client gửi JSON body"] --> B["Express parser"]
    B --> C{"Kiểm tra schema và giá trị?"}
    C -->|Không| D["Chuyển object trực tiếp vào MongoDB filter"]
    D --> E["Client có thể điều khiển query structure"]
    C -->|Có| F["Server tạo filter cố định theo principal/tenant"]
    F --> G["MongoDB query với giá trị đã xác thực"]
    E --> H["Finding cần xác minh"]
~~~

Một request có thể được parse thành string, number, boolean, array hoặc object. **Việc dùng JSON parser không tự làm sạch ý nghĩa của dữ liệu**: parser chỉ chuyển cú pháp JSON thành kiểu dữ liệu tương ứng; nó không biết field nào nên là chuỗi, field nào phải nằm trong allowlist hay toán tử nào được phép.

### Từ filter giá trị sang filter có logic

~~~json
{
  "status": "active"
}
~~~

Đây là dạng input thông thường, nếu hợp đồng API cho phép chọn trạng thái bằng chuỗi.

~~~json
{
  "status": {
    "$ne": "archived"
  }
}
~~~

Đây là dữ liệu có **hình dạng khác**: status trở thành một object thay vì string. Nếu ứng dụng xây dựng filter trực tiếp từ request, MongoDB có thể hiểu nó là một toán tử lọc. Trong môi trường thực, không nên thử dạng input này trên tài khoản hoặc dữ liệu ngoài phạm vi; chỉ sử dụng fixture tổng hợp trong staging được phê duyệt.

Đặt cùng một nội dung trong **giá trị string** không đồng nghĩa với việc driver sẽ tự hiểu thành toán tử. Cần phân biệt rõ kiểu dữ liệu và vị trí object được đặt trong truy vấn.

## 3. Những vị trí đưa dữ liệu không tin cậy vào hệ thống

| Source | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| JSON request body | req.body.status, req.body.filter | Schema có kiểm tra kiểu object/array không? |
| Query string | req.query.status, req.query.sort | Query parser có cho phép nested object/array tùy cấu hình không? |
| Path parameter | req.params.id | Có được ép kiểu/xác thực đúng định dạng ID không? |
| HTTP header | header chỉ định tenant, filter hoặc chế độ truy vấn | Header có được xác thực bởi gateway và gắn với principal không? |
| Webhook/queue message | Payload từ đối tác hoặc dịch vụ ngoài | Có chữ ký/xác thực nguồn và schema rõ ràng không? |
| Dữ liệu lưu trữ | Filter lưu trong database từ yêu cầu trước | Có nguy cơ **second-order injection** khi dùng lại không? |
| Configuration/công cụ quản trị | JSON filter hoặc aggregation stage từ UI nội bộ | Người dùng có được ủy quyền điều khiển cú pháp truy vấn không? |

**Lưu ý về Express:** tùy phiên bản và cấu hình query parser, chuỗi tham số URL có thể được parse khác nhau. Không mặc định rằng một cú pháp nested query sẽ thành object ở mọi ứng dụng. Hãy kiểm chứng kiểu dữ liệu **thực sự đến controller** trong cấu hình đang triển khai.

### Những sink cần nhận diện

Trong driver MongoDB cho Node.js, các lời gọi sau cần được xem xét **khi đối số hoặc cấu trúc chứa dữ liệu chưa tin cậy**:

- collection.find(filter) và collection.findOne(filter).
- collection.countDocuments(filter), deleteOne/deleteMany(filter).
- collection.updateOne/updateMany(filter, update) và findOneAndUpdate(...).
- collection.aggregate(pipeline), khi pipeline/stage được xây dựng động.
- .sort(spec), .project(spec) và các trường chọn field/operator được tạo từ input.

Tên API xuất hiện **không có nghĩa đang có injection**. Ví dụ findOne({username: validatedUsername}) sử dụng giá trị chuỗi đã kiểm tra, có cấu trúc filter cố định, khác căn bản với findOne(req.body.filter) cho client quyết định toàn bộ biểu thức.

## 4. Ví dụ không an toàn: nhận nguyên filter từ client

Giả sử một API nội bộ cho phép tìm tài khoản. Đoạn mã Node.js/Express sau **cố ý không an toàn, chỉ để phân tích**, không triển khai với dữ liệu thật:

~~~javascript
// Giả định app đã cấu hình express.json() và db là MongoDB Db hợp lệ.
app.post("/api/accounts/search", async (req, res) => {
  // SOURCE: client có thể kiểm soát object filter.
  const filter = req.body.filter;

  // SINK: filter được dùng trực tiếp làm MongoDB query document.
  const accounts = await db.collection("accounts")
    .find(filter)
    .limit(20)
    .toArray();

  res.json(accounts);
});
~~~

Trong trường hợp này, ứng dụng **không cố định cấu trúc truy vấn, không ràng buộc tenant và không chọn trường dữ liệu trả về**. Client có thể đưa các điều kiện không được hợp đồng API cho phép, thay vì chỉ chọn một trạng thái hoặc tên được kiểm soát.

### Phân tích đường dữ liệu

1. **Source:** req.body.filter nhận object từ request HTTP.
2. **Propagation:** biến filter tham chiếu trực tiếp object đó.
3. **Sink:** .find(filter) diễn giải object thành điều kiện MongoDB.
4. **Khoảng trống:** không có schema validation, allowlist operator/field hoặc ràng buộc tenant tin cậy.
5. **Tác động có thể có:** truy vấn rộng, đọc sai dữ liệu; mức rủi ro cụ thể phụ thuộc phân quyền API, dữ liệu và cách trả kết quả.

Thêm .limit(20) giúp hạn chế số bản ghi trả về mỗi request nhưng **không sửa logic truy vấn**: hai mươi bản ghi thuộc tenant khác vẫn là dữ liệu trái quyền. Limit cũng không mặc nhiên bảo đảm truy vấn không tốn tài nguyên ở database.

### Không chỉ nguy hiểm ở find

~~~javascript
// Cũng là ví dụ nguy hiểm nếu update document do client kiểm soát.
app.patch("/api/accounts/update", async (req, res) => {
  await db.collection("accounts").updateMany(
    req.body.filter, // client quyết định bản ghi bị tác động
    req.body.update  // client quyết định cách cập nhật
  );
  res.sendStatus(204);
});
~~~

Đoạn này nguy hiểm hơn vì có thể gây **thay đổi trạng thái** trên nhiều bản ghi. Việc kiểm tra field nào được sửa, số bản ghi và tenant phải được thực hiện **trên server**. Không dùng ví dụ này để kiểm thử chủ động trên production, kể cả khi đã có tài khoản nội bộ.

## 5. Cách sửa: nhận giá trị, không nhận cấu trúc filter

Thiết kế an toàn hơn là định nghĩa **hợp đồng đầu vào** với các field và kiểu được phép, sau đó tạo filter trong code server. Ví dụ sau minh họa phương pháp, không phải một ứng dụng Express đầy đủ.

~~~javascript
// Giả định req.principal do middleware xác thực đáng tin cậy gắn vào,
// và db.collection("accounts") là collection đã được cấp quyền tối thiểu.
const STATUS_VALUES = new Set(["active", "pending"]);

function parseSearchBody(body) {
  if (body === null || typeof body !== "object" || Array.isArray(body)) {
    return null;
  }

  const allowedKeys = new Set(["status", "email"]);
  if (Object.keys(body).some((key) => !allowedKeys.has(key))) {
    return null;
  }

  if (typeof body.status !== "string" || !STATUS_VALUES.has(body.status)) {
    return null;
  }

  if (body.email !== undefined &&
      (typeof body.email !== "string" ||
       body.email.length < 1 ||
       body.email.length > 254)) {
    return null;
  }

  return { status: body.status, email: body.email };
}

app.post("/api/accounts/search", requireAuthenticatedPrincipal, async (req, res) => {
  const input = parseSearchBody(req.body);
  if (!input) {
    return res.status(400).json({ error: "Invalid search input" });
  }

  // tenantId lấy từ principal đã được xác thực, không lấy từ request body.
  const filter = {
    tenantId: req.principal.tenantId,
    status: input.status
  };
  if (input.email !== undefined) {
    filter.email = input.email;
  }

  const accounts = await db.collection("accounts")
    .find(filter)
    .project({ _id: 0, email: 1, status: 1 })
    .limit(20)
    .toArray();

  return res.json(accounts);
});
~~~

**Vì sao tốt hơn?**

- Body phải là object ở cấp gốc; status phải là **string** nằm trong tập hợp cho phép.
- Nếu client gửi status dưới dạng object chứa operator, điều kiện kiểm tra kiểu thất bại.
- Từ khóa filter **tenantId** được lấy từ principal do server xác minh; client không được quyết định tenant.
- Filter chỉ chứa các field cố định do code server xây dựng.
- Projection chỉ trả lại trường phù hợp với chức năng.
- Truy vấn có giới hạn kết quả; vẫn cần index, timeout/tài nguyên và chính sách dữ liệu thích hợp.

**Giới hạn của ví dụ:** kiểm tra email ở đây chỉ giới hạn kiểu và độ dài, chưa thực hiện chuẩn hóa/hợp đồng email đầy đủ; cần bổ sung yêu cầu nghiệp vụ. Principal middleware, TLS, authorization của từng operation và handling lỗi database phải được triển khai phù hợp. Đây là minh họa ranh giới query, **không phải toàn bộ bộ kiểm soát bảo mật ứng dụng**.

### Tránh đưa lại input vào filter sau validation

Một sai lầm khó thấy là validation status thành công nhưng sau đó vẫn merge nguyên object từ client:

~~~javascript
// KHÔNG AN TOÀN: trường từ client có thể thay điều kiện server.
const filter = { tenantId: principal.tenantId, ...req.body.filters };
~~~

Ngay cả khi có một vài điều kiện kiểm tra ở ngoài, thao tác spread/merge có thể cho phép field không mong muốn ghi đè tenantId hoặc điều kiện cố định. Cách đáng tin cậy là **tạo object từ danh sách field đã kiểm tra** và không merge các key tùy ý vào truy vấn.

## 6. Những biến thể NoSQL injection và thao túng truy vấn

### 6.1. Operator injection trong object filter

Trong MongoDB, các operator truy vấn biểu diễn bằng key đặc biệt ở vị trí cấu trúc. Nếu một field dự kiến là string lại chấp nhận object, client có thể chuyển từ so sánh bằng sang điều kiện logic khác.

**Biện pháp:** xác định schema nghiêm ngặt; đối với string, yêu cầu thực sự là string, giới hạn độ dài và giá trị hợp lệ. Không đơn thuần chuyển mọi object thành string hay xóa mọi ký tự $ rồi coi đã an toàn.

### 6.2. Client điều khiển tên field

~~~javascript
// Rủi ro nếu field chưa được allowlist.
const filter = { [req.body.field]: req.body.value };
~~~

Nếu hệ thống chỉ cho tìm theo email hoặc username, việc cho chọn tên field tùy ý có thể dẫn đến tìm theo field nhạy cảm, nested path hoặc điều kiện không được thiết kế. Giải pháp là ánh xạ lựa chọn hợp lệ của client sang tên field cố định:

~~~javascript
const fieldMap = new Map([
  ["email", "email"],
  ["displayName", "publicProfile.displayName"]
]);

const selectedField = fieldMap.get(req.body.searchBy);
if (!selectedField) {
  return res.status(400).json({ error: "Unsupported search field" });
}
~~~

Sau khi chọn field, vẫn phải kiểm tra **kiểu và giới hạn của value**; field allowlist không thay thế validation giá trị.

### 6.3. Sort, projection và aggregation pipeline

Một API tìm kiếm thường nhận tham số sort, field cần trả về và filter nâng cao. Nếu chuyển nguyên object client cho **sort**, **projection** hoặc **aggregate(pipeline)**, ứng dụng có thể cho client chọn thông tin nhạy cảm, điều kiện tìm kiếm hoặc các stage không mong muốn.

Ví dụ allowlist sort:

~~~javascript
const allowedSort = new Map([
  ["created", "createdAt"],
  ["name", "displayName"]
]);
const field = allowedSort.get(req.body.sortBy);
const dir = req.body.direction === "asc" ? 1 :
            req.body.direction === "desc" ? -1 : null;

if (!field || dir === null) {
  return res.status(400).json({ error: "Invalid sorting options" });
}

const sort = { [field]: dir };
// Server có thể dùng .sort(sort) sau khi đã cố định filter/tenant.
~~~

Nếu cần aggregation phức tạp, **server nên sở hữu danh sách stage và template**. Client chỉ được truyền các giá trị vào vị trí đã được xác thực; không nhận nguyên pipeline JSON tùy ý cho người dùng thông thường.

### 6.4. Regex được tạo từ input

~~~javascript
// Cần review: client quyết định biểu thức regex.
const regex = new RegExp(req.body.q);
const result = await db.collection("items")
  .find({ title: { $regex: regex } })
  .toArray();
~~~

Biểu thức regex không kiểm soát có thể tạo tìm kiếm sai ý định, làm truy vấn tốn tài nguyên hoặc mở rộng số bản ghi. Một giải pháp có thể là **không hỗ trợ regex từ client**, chỉ cho phép tìm chuỗi theo phương pháp/index phù hợp; nếu có yêu cầu regex hợp lệ, phải xác định giới hạn độ dài, ngữ nghĩa, escape/allowlist và ngân sách truy vấn, đồng thời kiểm tra hành vi engine.

Regex injection và regex denial-of-service liên quan nhưng không phải lúc nào cũng đồng nghĩa NoSQL injection theo nghĩa điều khiển toán tử. Triage cần phân loại chính xác.

### 6.5. Truy vấn được ghép thành chuỗi

Không phải NoSQL nào cũng dùng object filter. Một số hệ thống sử dụng **query DSL, N1QL/SQL++ hoặc ngôn ngữ truy vấn đồ thị**. Việc nối trực tiếp giá trị client vào một chuỗi truy vấn có thể tạo lỗ hổng tương tự SQL injection.

**Biện pháp:** dùng tham số hóa theo driver/ngôn ngữ truy vấn được hỗ trợ; cố định cấu trúc câu lệnh, allowlist định danh/operation không tham số hóa được và kiểm tra quyền theo principal.

### 6.6. Đặc điểm riêng của các hệ NoSQL

| Hệ hoặc họ công nghệ | Dạng truy vấn thường thấy | Rủi ro cần đánh giá |
| --- | --- | --- |
| MongoDB | BSON/JSON-like query document, aggregation pipeline | Operator trong filter, field/stage do client kiểm soát |
| Elasticsearch/OpenSearch | JSON Query DSL | Cho phép client gửi DSL tùy ý, tìm rộng, query tốn tài nguyên hoặc truy cập sai dữ liệu |
| Couchbase N1QL/SQL++ | Ngôn ngữ truy vấn dạng câu lệnh | Ghép chuỗi và bỏ qua tham số hóa |
| Neo4j/Cypher | Câu lệnh đồ thị | Ghép chuỗi dữ liệu vào query, dynamic identifiers |
| DynamoDB | ConditionExpression, ExpressionAttributeValues/Names | Xây dựng expression/field từ input không kiểm soát hoặc bỏ điều kiện phân quyền |

Bảng chỉ nêu các **mô hình rủi ro tiêu biểu**. Không giả định MongoDB operator như $ne sẽ có cùng ý nghĩa trong mọi engine. Các API truy vấn/driver, cách parameter binding và mô hình quyền cần được xác minh theo hệ đang dùng.

## 7. Xác thực và phân quyền không được dựa vào filter từ client

Trong ứng dụng đa tenant, mọi truy vấn quan trọng phải bị ràng buộc bởi **principal tin cậy** và quyền với tài nguyên. Schema validation là một phần của kiểm soát input, **không thay thế authorization**.

Ví dụ:

~~~javascript
// Không an toàn về ranh giới tenant nếu client quyết định tenantId.
const rows = await collection.find({
  tenantId: req.body.tenantId,
  status: "active"
}).toArray();
~~~

Ngay cả khi tenantId là string và không chứa toán tử, ứng dụng vẫn có thể đọc tài nguyên của tenant khác nếu server không xác minh quyền. Đây là **broken authorization**, không nhất thiết là NoSQL injection.

Một cách đúng hơn về mặt nguyên tắc:

~~~javascript
const rows = await collection.find({
  tenantId: req.principal.tenantId,
  status: "active"
}).toArray();
~~~

Điều kiện tenantId ở đây được lấy từ principal đã xác thực và kiểm tra trên server. Nếu một principal có quyền nhiều tenant, cần cơ chế chọn và **xác minh tenant được phép**, chứ không mặc định một giá trị nào cũng hợp lệ.

### Cẩn trọng với luồng đăng nhập

Không nên kiểm tra mật khẩu bằng cách ghép cả username/password từ request vào MongoDB filter; đó vừa có nguy cơ operator injection nếu kiểu dữ liệu không được ràng buộc, vừa dễ dẫn đến thiết kế xử lý mật khẩu không đúng. Luồng xác thực nên tìm account theo **định danh đã xác thực kiểu**, rồi kiểm tra **password hash bằng thuật toán chuyên dụng** và áp dụng rate limiting, chống lộ thông tin, MFA khi phù hợp.

**Không kết luận “bypass đăng nhập” chỉ vì tìm thấy $ne trong một request.** Khả năng vượt xác thực còn phụ thuộc cách ứng dụng xác nhận mật khẩu, role và session sau khi truy vấn.

## 8. Thiết kế kiểm thử DAST an toàn cho NoSQL injection

OWASP ZAP có thể quan sát/gửi HTTP request tới API đang chạy. Với NoSQL injection, mục tiêu kiểm thử **không phải chạy những payload phá hủy**, mà là xác minh server **không cho dữ liệu ngoài hợp đồng biến thành cấu trúc truy vấn**, không trả bản ghi sai phạm vi và không gây tải bất thường.

### 8.1. Tiền điều kiện bắt buộc

- Chỉ dùng **staging/test cô lập** có quyền kiểm thử và biết rõ dữ liệu đang dùng.
- Tạo tài khoản **A/B**, tenant và bản ghi giả có trạng thái khác nhau; không dùng dữ liệu khách hàng thật.
- Chọn endpoint tìm kiếm hoặc tra cứu **read-only** để bắt đầu; các endpoint cập nhật/xóa chỉ kiểm thử theo kế hoạch riêng.
- Có bản baseline request hợp lệ và expected result cụ thể.
- Giới hạn số request, RPS, đồng thời, timeout, kích thước body và thời gian tổng.
- Có cơ chế dừng nếu 5xx, 429, độ trễ hoặc tài nguyên database tăng bất thường.
- Ẩn cookie/token, tên người dùng thật và dữ liệu nhạy cảm khỏi request/response được lưu.

### 8.2. Một request hợp lệ và một request sai kiểu

Giả sử hợp đồng API chỉ cho phép status là chuỗi active hoặc pending.

~~~http
POST /api/accounts/search HTTP/1.1
Host: staging-accounts.example.test
Content-Type: application/json
Authorization: Bearer REDACTED_TEST_TOKEN

{"status":"active"}
~~~

Với bản thiết kế đã xác thực đầu vào, request trên có thể trả các bản ghi thử thuộc đúng tenant. Kiểm tra số lượng và field được trả về, không chỉ HTTP 200.

Một **negative test** an toàn trong staging:

~~~http
POST /api/accounts/search HTTP/1.1
Host: staging-accounts.example.test
Content-Type: application/json
Authorization: Bearer REDACTED_TEST_TOKEN

{"status":{"$ne":"archived"}}
~~~

**Kỳ vọng của hợp đồng đã mô tả:** server **từ chối input sai kiểu** (ví dụ HTTP 400), không tự chuyển object đó thành query operator và không trả dữ liệu. Nếu API định nghĩa một kiểu filter khác, phải đánh giá theo hợp đồng thực của nó; không có một status duy nhất đúng cho mọi API.

Không phát những request có khả năng thay đổi dữ liệu hoặc truy vấn tốn tài nguyên lên production hoặc dịch vụ ngoài phạm vi, kể cả khi payload trông nhỏ.

### 8.3. Ma trận kiểm thử

| Trường hợp | Input minh họa | Kỳ vọng |
| --- | --- | --- |
| Chuỗi hợp lệ | status = "active" | Trả đúng dữ liệu test và tenant hiện tại |
| Chuỗi ngoài allowlist | status = "hidden" | Bị từ chối hoặc xử lý theo hợp đồng, không mở rộng dữ liệu |
| Object thay vì string | status = object chứa operator | Không trở thành điều kiện query có quyền thay đổi logic |
| Array thay vì string | status = ["active"] | Bị từ chối nếu schema chỉ nhận string |
| Null hoặc thiếu field | status = null / không có | Hành vi thống nhất theo schema; không tự query toàn bộ ngoài ý định |
| Object lồng quá sâu | JSON nested không theo hợp đồng | Bị từ chối với giới hạn size/depth phù hợp |
| Field ngoài schema | extraFilter hoặc tenantId trong body | Bị từ chối hoặc bị bỏ qua theo chính sách, không vượt ranh giới server |
| Giá trị quá dài | Chuỗi vượt giới hạn | Bị chặn trước khi tạo truy vấn tốn tài nguyên |
| Tenant khác | Key A + ID thuộc tenant B | Không trả dữ liệu B, dù truy vấn hợp lệ về cú pháp |
| Sort field không hợp lệ | sortBy = field ngoài allowlist | Không tạo sort/projection tùy ý |
| Input hợp lệ nhưng quyền thiếu | Tài khoản chỉ đọc gọi operation ghi | Không thay đổi dữ liệu |

**Kết quả kiểm thử phải đánh giá đồng thời response, bản ghi trả về, owner của dữ liệu và side effect**, không chỉ mã trạng thái.

### 8.4. Lập kế hoạch ZAP

Một quy trình thực tế:

1. Import API spec hoặc request hợp lệ được ghi từ browser/client test.
2. Cấu hình context chỉ cho phép host, path và method được duyệt.
3. Cấu hình tài khoản thử và cách duy trì phiên hợp lệ.
4. Xác nhận request baseline đi tới endpoint nghiệp vụ, không bị 401/403 do lỗi scanner.
5. Tạo các negative tests có kiểm soát cho kiểu dữ liệu và filter contract; nếu dùng active scan, chỉ bật nhóm phép thử phù hợp.
6. Giám sát response, latency, số request và tài nguyên database.
7. Xuất bằng chứng đã redacted, kết quả và các trường hợp chưa kiểm thử được.

**Không nên kỳ vọng một bộ active scan mặc định của ZAP tự bao phủ mọi biến thể NoSQL injection.** Khả năng phát hiện phụ thuộc addon/rule, loại nội dung JSON, thao tác thực tế và phiên bản. Kết hợp API contract tests và kiểm tra source là cần thiết.

## 9. Kiểm tra bằng SAST: Semgrep và CodeQL

DAST cho thấy API **thực sự phản hồi như thế nào**, còn SAST giúp tìm nơi ứng dụng xây dựng và gửi query.

### 9.1. Mẫu nguy cơ để review trong mã

~~~javascript
// Đầu vào client được truyền trực tiếp thành MongoDB filter.
collection.find(req.body.filter);

// Truyền trực tiếp một object tùy ý vào aggregation pipeline.
collection.aggregate(req.body.pipeline);

// Đặt tên trường trong query theo input chưa được kiểm soát.
collection.find({ [req.body.field]: req.body.value });

// Cho client điều khiển update document.
collection.updateMany(req.body.filter, req.body.update);
~~~

Đây là những **dấu hiệu cần xem xét**, không phải bằng chứng tự động có lỗ hổng ở mọi nơi. Cần xác minh kiểu của đầu vào, middleware schema, authorization và nhánh gọi.

### 9.2. Ví dụ quy tắc Semgrep cấu trúc

Một rule học tập có thể tìm trực tiếp pattern truyền req.body.filter vào find hoặc findOne:

~~~yaml
rules:
  - id: demo.javascript.mongodb-client-filter
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Phát hiện filter MongoDB nhận trực tiếp req.body.filter.
      Xác minh kiểu dữ liệu và ranh giới tin cậy; nên tạo filter
      từ schema/allowlist và principal được server xác thực.
    pattern-either:
      - pattern: $COLLECTION.find(req.body.filter)
      - pattern: $COLLECTION.findOne(req.body.filter)
    metadata:
      category: security
      confidence: MEDIUM
      cwe: ["CWE-943: Improper Neutralization of Special Elements in Data Query Logic"]
~~~

**Giới hạn:** rule chỉ tìm cấu trúc cụ thể với tên req.body.filter. Nó có thể **bỏ sót** khi giá trị được gán sang biến khác, dùng tên request khác, đi qua helper, hoặc truyền object vào update/aggregate. Ngược lại, nếu middleware trước đó đã chuyển filter thành object được kiểm soát, một match cú pháp có thể chưa phải lỗ hổng. Cần test rule với phiên bản Semgrep và repo thật; không bật làm gate chặn chỉ từ ví dụ.

### 9.3. Tư duy source–sink với CodeQL

Với CodeQL (nếu gói truy vấn và mô hình ngôn ngữ được sử dụng hỗ trợ), có thể phân tích:

- **Source:** req.body, req.query, payload JSON, dữ liệu lưu trước đó.
- **Propagation:** destructuring, object spread, gán biến, helper xử lý filter.
- **Sink:** đối số filter/update/pipeline của driver hay thư viện truy vấn.
- **Barrier:** schema validation, allowlist và việc server tái cấu trúc object vào vị trí dữ liệu.

Một truy vấn luồng dữ liệu phải mô hình hóa đúng **kiểu và cấu trúc**: việc một string từ HTTP đi vào filter dưới dạng giá trị chuỗi không đồng nghĩa operator injection. Ngược lại, object do client quyết định toàn bộ filter là tín hiệu mạnh hơn. Các trường hợp dùng ODM (như Mongoose), wrapper nội bộ, generic query builder hoặc pipeline tùy biến phải được rà khả năng hỗ trợ của rule.

**Không coi sự tồn tại của hàm find(...) là lỗ hổng.** Độ chính xác phụ thuộc rule, source/sink được định nghĩa, phiên bản scanner và bối cảnh code.

### 9.4. SAST và DAST bổ sung nhau

| Câu hỏi | SAST | DAST |
| --- | --- | --- |
| Request object có đi vào query không? | Theo đường dữ liệu trong mã, nếu engine mô hình hóa được | Thấy response khác nhau khi input đổi; không trực tiếp nhìn query |
| Có kiểm tra schema trước sink không? | Có thể xem branch/middleware/validator | Quan sát input sai bị từ chối, không chứng minh mọi path đều được kiểm tra |
| Có filter tenant server-side không? | Đọc mã và đường principal | Dùng tenant A/B để kiểm tra thực tế |
| Truy vấn có gây quá tải không? | Phát hiện regex/aggregation nhạy cảm qua rule/code review | Quan sát latency và tài nguyên ở staging có giới hạn |
| Bản phát hành đang chạy có lỗi không? | Phụ thuộc commit/build đã phân tích | Quan sát đúng bản deploy và API được tiếp cận |
| Đã bao phủ toàn bộ ứng dụng chưa? | Không tự chứng minh | Không tự chứng minh |

## 10. Đọc finding và kiểm chứng kết quả

Giả sử Semgrep báo:

~~~text
Tool       : Semgrep
Rule       : demo.javascript.mongodb-client-filter
File       : src/routes/accounts.js
Line       : 18
Finding    : MongoDB filter may be client-controlled
Severity   : WARNING
Commit     : example-commit-id
~~~

Đừng kết luận ngay là đã có data breach. Thực hiện theo trình tự:

1. **Đúng bản mã?** Kiểm tra repository, commit, file, rule version và trạng thái build.
2. **Đúng source?** req.body.filter có thực sự do client điều khiển, hay middleware server đã thay bằng dữ liệu có schema?
3. **Đúng kiểu?** Input tới sink là string, plain object, array hay object đã được tái tạo?
4. **Đúng sink?** Driver có diễn giải object đó như query operator ở vị trí đang xét không?
5. **Có kiểm soát trước sink?** Schema, allowlist field/operator, tenant, scope, authorization đã áp dụng đúng tất cả đường đi chưa?
6. **Tài nguyên và dữ liệu gì?** Endpoint có trả field nhạy cảm, cho update/delete hay chỉ tài nguyên công khai?
7. **Đường gọi có tiếp cận được?** Route có được deploy, xác thực và phân quyền thế nào?
8. **Có bằng chứng runtime?** Negative test trong staging cho thấy server chấp nhận hay từ chối input sai kiểu, trả dữ liệu thuộc ai?
9. **Phương án sửa?** Cố định cấu trúc query, xác nhận kiểu, ràng buộc principal và giới hạn tài nguyên.
10. **Retest:** chạy unit/integration test và SAST/DAST liên quan trên commit đã sửa.

### Phân loại kết quả

| Kết luận | Tiêu chí minh họa | Hành động |
| --- | --- | --- |
| **True positive** | Client điều khiển operator/filter ngoài hợp đồng và truy vấn trả dữ liệu sai hoặc sai phạm vi | Sửa nguyên nhân; kiểm tra dữ liệu/ủy quyền bị ảnh hưởng |
| **False positive** | Có bằng chứng object đã được kiểm tra nghiêm ngặt rồi server tái tạo query an toàn trước sink | Ghi bằng chứng, cân nhắc cải thiện rule |
| **Needs information** | Không rõ middleware, principal hoặc bản deploy thực tế | Bổ sung mã/trace/test, không đóng vội |
| **Duplicate** | Hai tool báo cùng một source→sink và cùng nguyên nhân | Gộp ticket nhưng giữ cả nguồn báo |
| **Risk accepted** | Rủi ro đã xác minh được chủ sở hữu có thẩm quyền chấp nhận trong thời hạn | Ghi điều kiện, owner, hạn rà soát và giám sát |

Một rule chỉ phát hiện **client-supplied filter** vẫn có thể khớp đúng ở hệ thống được thiết kế như một query API quản trị có phân quyền chặt. Đây là **true match** của rule nhưng mức rủi ro phụ thuộc quyền và giới hạn logic; không nên dán nhãn “bypass auth” nếu chưa chứng minh.

## 11. Kiểm thử hồi quy: đúng dữ liệu và không mở rộng quyền

Sau khi sửa, test cần bao phủ cả **trường hợp hợp lệ** và **trường hợp sai kiểu/ngoài phạm vi**.

### Test hàm kiểm tra schema

~~~javascript
// Ví dụ Jest minh họa cho parseSearchBody ở phần trên.
describe("parseSearchBody", () => {
  test("accepts allowed scalar status", () => {
    expect(parseSearchBody({ status: "active" }))
      .toEqual({ status: "active", email: undefined });
  });

  test("rejects MongoDB operator object", () => {
    expect(parseSearchBody({ status: { $ne: "archived" } }))
      .toBeNull();
  });

  test("rejects arrays and unknown keys", () => {
    expect(parseSearchBody({ status: ["active"] })).toBeNull();
    expect(parseSearchBody({ status: "active", tenantId: "other" }))
      .toBeNull();
  });

  test("rejects missing and invalid status", () => {
    expect(parseSearchBody({})).toBeNull();
    expect(parseSearchBody({ status: "hidden" })).toBeNull();
  });
});
~~~

Đây là unit test mang tính minh họa, giả định hàm parseSearchBody có thể import vào test. **Không cần kết nối database hoặc thực thi bất kỳ payload nào** để xác minh schema từ chối object sai kiểu.

### Integration test theo tenant

Dùng fixture có ít nhất hai tenant:

| Test | Principal | Request | Điều phải xác minh |
| --- | --- | --- | --- |
| IT-01 | A | status=active | Chỉ có bản ghi A được trả |
| IT-02 | A | status chứa object/operator | Bị từ chối; không trả bản ghi |
| IT-03 | A | Body có tenantId=B | Không cho client ghi đè tenant |
| IT-04 | B | status=pending | Chỉ có bản ghi B phù hợp |
| IT-05 | Anonymous | Search yêu cầu auth | Không có dữ liệu trả và không có side effect |
| IT-06 | A | Unknown sort field | Bị từ chối theo schema |

Một test “trả HTTP 400” chưa đủ nếu backend vẫn thực hiện query hoặc ghi log secret trước khi trả lỗi. Nên kiểm tra side effect, audit log an toàn, query instrumentation khi có thể và tài nguyên dịch vụ trên môi trường thử.

## 12. Cấu hình CI/CD và độ phủ kiểm thử

~~~mermaid
flowchart LR
    PR["Commit / Pull request"] --> SAST["Semgrep + CodeQL"]
    SAST --> UNIT["Schema + query builder unit tests"]
    UNIT --> BUILD["Build / deploy staging"]
    BUILD --> DATA["Tạo fixture tenant A/B và tài khoản test"]
    DATA --> BASELINE["API baseline hợp lệ"]
    BASELINE --> NEG["Negative tests kiểu dữ liệu và scope"]
    NEG --> DAST["ZAP passive/active được duyệt"]
    DAST --> REVIEW["Finding + coverage + secret-redacted evidence"]
    REVIEW --> GATE["Security policy gate / retest"]
~~~

| Giai đoạn | Điều cần kiểm chứng |
| --- | --- |
| SAST trên PR | Mã query builder, controller, filter và rule chạy đúng ngôn ngữ/commit |
| Unit test | String/number/object/array/null/unknown key và allowlist |
| Integration test | Filter từ principal tin cậy, tài nguyên theo tenant/scope, không side effect |
| DAST trên staging | Request hợp lệ + negative tests, auth/role, response và độ phủ |
| Monitoring | 429/5xx, thời gian truy vấn, CPU/database, số request trong ngân sách |
| Báo cáo | Tool version, rule ID, commit/deploy, endpoint, bằng chứng đã che bí mật, owner |

**Không coi quét hoàn tất nếu tất cả request chỉ nhận 401/403 do scanner mất phiên.** Đừng coi “không có finding” là an toàn nếu engine DAST không có rule NoSQL phù hợp hoặc chưa chạm tới endpoint xử lý filter.

### Trạng thái cần phân biệt

- **COMPLETED_WITH_FINDINGS:** trong phạm vi đã kiểm tra có dấu hiệu cần triage.
- **COMPLETED_NO_FINDINGS:** không có finding theo rule và dữ liệu thử; không chứng nhận toàn ứng dụng an toàn.
- **INCOMPLETE_AUTH/COVERAGE:** không đủ role, fixture hoặc endpoint.
- **INCOMPLETE_BUDGET:** hết thời gian/request budget trước khi kiểm thử hết.
- **FAILED_TOOL_OR_ENV:** công cụ hoặc môi trường lỗi; không được đánh dấu pass bảo mật.
- **STOPPED_FOR_SAFETY:** dừng vì tác động dữ liệu, quá tải hoặc vượt phạm vi.

Với các finding đã xác minh, policy có thể chặn phát hành khi API cho phép đọc chéo tenant hoặc điều khiển cấu trúc query trái quyền. Severity của tool là tham chiếu ban đầu; quyết định chặn phải dựa vào ảnh hưởng thực tế, độ chắc chắn và chính sách tổ chức.

## 13. Các lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Cho rằng dùng NoSQL thì không có injection | Bỏ qua thao túng query DSL và object filter | Phân biệt data với query structure |
| Coi JSON parser là lớp bảo vệ | Nested object/operator vẫn tới driver | Schema validation và giới hạn kiểu |
| Chỉ lọc ký tự $ trong chuỗi | Không bảo vệ mọi vị trí object hoặc field | Tạo filter server-side từ allowlist |
| Dùng req.body làm nguyên filter/update | Client quyết định phạm vi truy vấn hoặc cập nhật | Chỉ nhận giá trị, không nhận query document tùy ý |
| Merge object client sau filter tenant | Có thể ghi đè ranh giới quyền | Tái tạo filter từ principal và các field đã kiểm tra |
| Cho phép sort/projection tùy ý | Lộ field hoặc truy vấn tốn tài nguyên | Allowlist field, hướng sort và projection |
| Giữ nguyên regex do người dùng gửi | Rủi ro tìm rộng/chi phí cao | Dùng tính năng tìm kiếm an toàn, giới hạn tài nguyên |
| Chỉ kiểm tra HTTP status | Không phát hiện dữ liệu trả sai tenant hoặc side effect | Xác minh body, owner và trạng thái dữ liệu |
| Active scan tràn lan lên update/delete | Thay đổi dữ liệu thử/production ngoài ý muốn | Chỉ kiểm tra endpoint đã duyệt, fixture và dừng an toàn |
| Coi một finding pattern là exploit đã chứng minh | False positive và ưu tiên sai | Trace source→sink, kiểm tra loại rule, tái hiện trên staging |
| Dùng key/tài khoản admin để DAST mọi luồng | Bỏ sót authorization của role thấp | Test matrix theo role/tenant, ít quyền nhất |
| Dùng lỗi DAST scanner như bằng chứng app an toàn | False negative | Báo incomplete và độ phủ thực tế |

## 14. Bài tập thực hành

Một API báo cáo đang chạy trên staging có các yêu cầu:

- Người dùng chỉ tìm các đơn hàng của **tenant đã được xác thực**.
- Client được chọn status trong **paid**, **pending**.
- Client có thể chọn sắp xếp theo ngày tạo theo hai chiều tăng/giảm.
- Server chỉ trả orderId, status và createdAt.

Trong mã hiện tại có đoạn:

~~~javascript
app.post("/api/orders/search", async (req, res) => {
  const filter = { tenantId: req.principal.tenantId, ...req.body.filter };
  const rows = await db.collection("orders")
    .find(filter)
    .sort(req.body.sort)
    .toArray();
  res.json(rows);
});
~~~

### Câu hỏi

1. Vì sao filter trên vẫn rủi ro dù có tenantId ở đầu?
2. Có thể dùng thẳng req.body.sort không?
3. Cần xác thực kiểu dữ liệu nào cho status?
4. Làm thế nào giới hạn dữ liệu trả về và chi phí truy vấn?
5. Bạn sẽ thiết kế những negative test nào để kiểm tra ranh giới tenant và query operator?

### Lời giải tham khảo

1. **Object spread từ client nằm sau tenantId**, nên nếu body chứa field tenantId có thể ghi đè điều kiện server; client còn có thể thêm operator/field ngoài hợp đồng.
2. **Không.** Server nên allowlist field createdAt và hướng asc/desc, sau đó tạo sort object.
3. Status phải là **string** và chỉ thuộc paid/pending; từ chối object, array và giá trị khác.
4. Trả projection {orderId, status, createdAt}, đặt limit/pagination hợp lý, dùng index theo tenant/status và kiểm soát timeout/resource.
5. Kiểm thử tenant A gửi body có tenant B, status là object chứa operator, sort field lạ, status ngoài allowlist, mảng/null và user không xác thực. Mọi kiểm thử dùng fixture tổng hợp, có RPS/timeout và xác minh kết quả thực tế.

Một bản thiết kế tốt sẽ **bỏ hẳn req.body.filter và req.body.sort tùy ý**, thay chúng bằng các tham số nghiệp vụ rõ ràng rồi tạo truy vấn cố định ở server.

## 15. Checklist trước khi đóng finding NoSQL injection

**Đọc mã và dữ liệu**

- [ ] Xác định đúng endpoint, commit, database/driver và lời gọi query.
- [ ] Biết dữ liệu từ HTTP, queue, tệp hay nguồn lưu trữ nào tới sink.
- [ ] Phân biệt client gửi **giá trị scalar** với client điều khiển **operator/field/pipeline**.
- [ ] Đã rà schema, kiểu dữ liệu, nested object, array, null và field ngoài allowlist.
- [ ] Đã kiểm tra tenant/scope/role được ràng buộc bởi server, không lấy tin cậy từ body.
- [ ] Đã đánh giá cả filter, sort, projection, aggregation và update khi có liên quan.

**Kiểm thử và xử lý**

- [ ] Có dữ liệu staging giả, tài khoản thử và quyền kiểm thử rõ ràng.
- [ ] DAST có positive/negative test, giới hạn request/tải và điều kiện dừng.
- [ ] Đã đọc body, quyền sở hữu dữ liệu, trạng thái và side effect, không chỉ HTTP 200/400.
- [ ] Finding được phân loại true positive, false positive, duplicate hoặc needs information có bằng chứng.
- [ ] Bản sửa tái tạo query an toàn, không chỉ làm scanner im lặng.
- [ ] Unit/integration test và SAST/DAST trên commit đã sửa đạt trong phạm vi đã định.
- [ ] Kết quả ghi tool/rule version, endpoint, coverage, owner và artifact đã khử bí mật.

## Ghi nhớ

NoSQL injection thường bắt đầu khi ứng dụng **nhầm dữ liệu không tin cậy với cấu trúc truy vấn có ý nghĩa đối với database**. Với MongoDB, chú ý object chứa query operator, field/pipeline động và thao tác update; với các hệ NoSQL khác, phải hiểu đúng query DSL hoặc cơ chế tham số hóa của từng engine. Biện pháp cốt lõi là **xác thực schema, dùng allowlist, tạo filter ở server, ràng buộc tenant/authorization và giới hạn tài nguyên truy vấn**. Kết hợp SAST để thấy đường truyền dữ liệu trong mã và DAST để kiểm chứng phản hồi trên staging, rồi báo đúng mức độ, độ phủ và bằng chứng khi tích hợp CI/CD.
