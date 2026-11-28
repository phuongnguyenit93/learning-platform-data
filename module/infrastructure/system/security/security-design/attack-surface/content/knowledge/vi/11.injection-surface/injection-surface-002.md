# NoSQL injection surface: nhận diện và phòng chống chèn truy vấn

NoSQL là nhóm hệ quản trị dữ liệu không quan hệ, thường được dùng cho tài liệu JSON/BSON, key-value, đồ thị hoặc dữ liệu dạng cột. Ứng dụng có thể dùng NoSQL để lưu hồ sơ người dùng, đơn hàng, phiên, sự kiện, cấu hình hoặc dữ liệu phân tích. Khi API nhận JSON từ client rồi chuyển trực tiếp thành bộ lọc, toán tử, biểu thức hoặc pipeline truy vấn, dữ liệu đầu vào có thể thay đổi ý nghĩa của truy vấn. Đây là một dạng **NoSQL injection**.

NoSQL injection xảy ra khi dữ liệu không đáng tin cậy được diễn giải như một phần cấu trúc hoặc logic truy vấn thay vì chỉ là giá trị dữ liệu. Tác động có thể gồm bỏ qua điều kiện đăng nhập, đọc hoặc sửa dữ liệu ngoài phạm vi, xóa tài liệu, truy cập chéo tenant, làm tăng tải cơ sở dữ liệu hoặc thực thi biểu thức trong những cấu hình hỗ trợ chức năng đó. Một truy vấn có cú pháp hợp lệ vẫn có thể sai về quyền và nghiệp vụ.

Trong module `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE`, cần xem các điểm xây dựng truy vấn NoSQL là một phần của input attack surface. Việc rà soát cần xác định nguồn dữ liệu, lớp parse, nơi tạo query, quyền của database account, tenant boundary, các API có thể kích hoạt thao tác dữ liệu và cách theo dõi truy vấn bất thường. Mục tiêu là giảm khả năng dữ liệu từ bên ngoài thay đổi cấu trúc truy vấn, đồng thời giới hạn tác động nếu một endpoint hoặc workload bị xâm phạm.

## 1. NoSQL và bối cảnh phát sinh injection

NoSQL không phải một sản phẩm hay một ngôn ngữ truy vấn duy nhất. Các hệ thống có mô hình dữ liệu và cách truy vấn khác nhau:

| Nhóm cơ sở dữ liệu | Mô hình dữ liệu | Điểm cần review |
|---|---|---|
| Document database | Document dạng JSON/BSON và truy vấn theo field/operator | Bộ lọc, toán tử, update document, aggregation pipeline và kiểu dữ liệu |
| Key-value store | Giá trị được tra cứu bằng key | Kiểm soát key, namespace, tenant prefix, command và quyền truy cập |
| Wide-column store | Bảng/column family và partition key | Câu lệnh truy vấn, partition, filter, quyền đọc/ghi và giới hạn scan |
| Graph database | Node, edge và traversal | Query language, biến, label, relationship, traversal depth và quyền trên graph |

Các sản phẩm khác nhau có API, cú pháp và cơ chế bảo vệ riêng. Ví dụ dưới đây dùng document database có cú pháp truy vấn kiểu MongoDB để minh họa. Không áp dụng nguyên xi tên toán tử hoặc code mẫu cho hệ thống khác; cần dùng tài liệu chính thức của driver, database và framework đang triển khai.

NoSQL injection thường xuất hiện khi ứng dụng:

- Chuyển nguyên object JSON do client gửi thành query filter.
- Cho phép client cung cấp tên toán tử, field, sort expression hoặc aggregation stage.
- Ghép chuỗi từ input vào query language hoặc biểu thức.
- Dùng kiểm tra kiểu lỏng lẻo khiến string, array hoặc object được hiểu theo cách khác dự kiến.
- Ánh xạ request trực tiếp vào document hoặc update object mà không có allowlist.
- Tạo truy vấn dựa trên ID, tenant hoặc quyền do client tự khai báo.
- Chạy query với database account có quyền rộng hơn nhu cầu của endpoint.

NoSQL không tự động an toàn hơn SQL. Parameterization, query builder và ODM giúp giảm lỗi, nhưng vẫn có thể bị dùng sai nếu cấu trúc truy vấn được điều khiển bởi client hoặc quyền tài nguyên không được kiểm tra.

## 2. Các dạng NoSQL injection thường gặp

### 2.1. Operator injection trong document query

Trong document database, query filter thường là object chứa field và operator. Ví dụ một truy vấn tìm tài khoản có thể có dạng:

```javascript
db.users.findOne({
  email: "mai@example.test",
  status: "active"
});
```

Nếu API nhận một object tùy ý cho trường `email` rồi đưa object đó vào filter, caller có thể gửi một giá trị dạng object chứa toán tử thay vì một địa chỉ email dạng string. Khi đó, truy vấn có thể mang ý nghĩa khác với điều mà endpoint dự định.

Ví dụ về hình dạng dữ liệu cần coi là không hợp lệ đối với một trường email scalar:

```json
{
  "email": {"$ne": null}
}
```

Nếu endpoint yêu cầu email, nó nên từ chối object và chỉ chấp nhận string có định dạng, độ dài phù hợp. Không chuyển object do caller cung cấp thành một phần query filter.

### 2.2. Injection qua điều kiện xác thực

Một lỗi thiết kế thường gặp là xây dựng truy vấn đăng nhập bằng cách dùng trực tiếp object request làm bộ lọc:

```javascript
// Mẫu không an toàn: không dùng request body làm query filter.
const user = await users.findOne(req.body);
```

Endpoint đăng nhập chỉ cần một số trường xác định, chẳng hạn email và mật khẩu. Nếu body được dùng nguyên dạng, caller có thể gửi thêm field hoặc object operator làm thay đổi điều kiện. Thiết kế đúng là xác thực kiểu và giá trị của từng trường, tra cứu theo định danh đã chuẩn hóa, rồi xác minh mật khẩu bằng password hashing phù hợp.

Không để database quyết định đăng nhập chỉ bằng cách kiểm tra một object filter do client điều khiển. Quy trình xác thực phải có các bước rõ ràng: xác định tài khoản, kiểm tra trạng thái, xác minh mật khẩu, áp dụng MFA/risk policy và phát hành session/token sau khi tất cả điều kiện đạt yêu cầu.

### 2.3. Injection qua update document

Một API cập nhật hồ sơ có thể nhận JSON rồi chuyển thẳng vào thao tác update. Nếu caller được phép gửi các toán tử update hoặc field tùy ý, họ có thể thay đổi thuộc tính server-managed như role, owner, tenant, trạng thái thanh toán hoặc cờ xác minh.

Ví dụ, endpoint đổi tên hiển thị không nên dùng toàn bộ request body làm update document. Nó chỉ nên nhận một DTO có field được phép, sau đó backend tự xây dựng thao tác cập nhật. Các toán tử như `$set`, `$unset`, `$inc`, `$rename` hoặc những cơ chế tương đương phải được quyết định bởi logic phía server, không lấy trực tiếp từ input.

### 2.4. Injection qua aggregation pipeline

Aggregation pipeline có thể thực hiện lọc, join, nhóm, tính toán và biến đổi dữ liệu. Nếu API cho caller gửi cả pipeline hoặc stage tùy ý, người dùng có thể yêu cầu database thực hiện thao tác vượt quá mục đích endpoint, đọc tập dữ liệu khác hoặc tiêu thụ tài nguyên lớn.

Hãy tạo pipeline từ các thành phần đã định nghĩa phía server. Caller có thể cung cấp giá trị lọc đã xác thực, khoảng ngày hoặc lựa chọn báo cáo trong allowlist; họ không nên được gửi trực tiếp các stage hoặc biểu thức tùy ý nếu sản phẩm không được thiết kế rõ ràng cho chức năng truy vấn linh hoạt.

### 2.5. Injection qua sort, projection và field path

Các tham số như `sort`, `fields`, `select`, `include`, `groupBy` hoặc `filter` thường trông vô hại nhưng có thể làm thay đổi cấu trúc truy vấn. Nếu endpoint nối trực tiếp chuỗi do client gửi vào field path hoặc expression, có thể phát sinh truy cập field nhạy cảm, lỗi truy vấn hoặc truy vấn tốn tài nguyên.

Dùng allowlist tên field và hướng sắp xếp. Ví dụ API có thể hỗ trợ sort theo `createdAt` hoặc `displayName` với hướng `asc`/`desc`; mọi lựa chọn khác bị từ chối. Không chấp nhận path tùy ý như `credentials.resetToken` hoặc `billing.internalStatus` chỉ vì database cho phép truy vấn field lồng nhau.

### 2.6. Injection qua kiểu dữ liệu và ép kiểu

JSON có thể biểu diễn string, number, boolean, null, array và object. Một field dự kiến là string có thể bị gửi dưới dạng array hoặc object. Framework hoặc ODM có thể tự ép kiểu, bỏ qua giá trị hoặc diễn giải theo quy tắc khác nhau.

Đối với field scalar, hãy xác minh đúng kiểu trước khi tạo query. Không dựa vào coercion tự động để biến dữ liệu thành string/number. Kiểm tra rõ `null`, field bị thiếu, chuỗi rỗng, array một phần tử và object. Đối với ObjectId, UUID hoặc kiểu ngày giờ, parse bằng hàm chuẩn và từ chối giá trị sai định dạng trước khi truy vấn.

## 3. Ranh giới tin cậy và luồng dữ liệu truy vấn

NoSQL injection thường là kết quả của nhiều quyết định trong một chuỗi xử lý. Một luồng phổ biến:

```mermaid
flowchart LR
    Client["Client / Partner"] --> Edge["API Gateway\nTLS, rate limit, size limit"]
    Edge --> Parse["JSON parser"]
    Parse --> Schema["Type + schema validation"]
    Schema --> Auth["Authentication + authorization"]
    Auth --> Builder["Server-side query builder"]
    Builder --> DB["NoSQL database"]
    DB --> Result["Response shaping / projection"]
    Result --> Client
    Builder --> Audit["Redacted query telemetry"]
```

Ở mỗi bước, cần xác định dữ liệu nào đến từ caller, dữ liệu nào do server quản lý và dữ liệu nào đã được xác minh. Một request có thể hợp lệ về schema nhưng vẫn yêu cầu tài nguyên của tenant khác. Một query có thể được tạo an toàn nhưng chạy dưới database account có quyền đọc toàn bộ database. Vì vậy, phòng chống injection cần kết hợp validation, authorization, query construction và least privilege.

### 3.1. Những câu hỏi cần trả lời khi lập bản đồ

- Endpoint nào nhận JSON và có thao tác đọc, ghi, xóa hoặc aggregation?
- Field nào được caller kiểm soát? Field nào được server suy ra từ session hoặc access token?
- Có đường code nào chuyển nguyên object request vào filter, update, sort hoặc pipeline không?
- ODM/driver có tự ép kiểu hoặc diễn giải operator đặc biệt không?
- Query chạy dưới database role nào và role đó có quyền trên collection/database nào?
- Tenant ID và owner ID được lấy từ nguồn tin cậy nào?
- Kết quả có thể trả về field nhạy cảm ngoài nhu cầu endpoint không?
- Có giới hạn thời gian, số bản ghi, số stage, độ sâu và concurrency không?
- Log có thể ghi query, credential hoặc dữ liệu nhạy cảm không?

### 3.2. Kiểm kê điểm xây dựng query

Trong inventory, ngoài route API, cần ghi nhận module hoặc hàm tạo truy vấn, loại thao tác, collection/table/graph liên quan, owner, database role, schema và các dịch vụ tiêu thụ kết quả. Một endpoint có thể gọi nhiều query; một query builder có thể được dùng bởi nhiều endpoint. Cần ghi đủ mối quan hệ để đánh giá tác động khi một nguồn input thay đổi.

## 4. Phòng chống bằng schema và type validation

Validation nên diễn ra trước khi dữ liệu được dùng để tạo truy vấn. Với mỗi endpoint, xác định chính xác field nào được phép, kiểu dữ liệu, độ dài, range, enum và cấu trúc lồng nhau.

Ví dụ hợp đồng cho endpoint tra cứu đơn hàng:

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["orderNumber"],
  "properties": {
    "orderNumber": {
      "type": "string",
      "minLength": 6,
      "maxLength": 32,
      "pattern": "^[A-Z0-9-]+$"
    },
    "includeHistory": {
      "type": "boolean"
    }
  }
}
```

Schema trên chỉ cho phép hai trường đã xác định. Nó không cho caller chỉ định tenant, database operator hoặc field tùy ý. Backend vẫn phải xác minh người gọi có quyền xem đơn hàng tương ứng.

Các nguyên tắc validation:

- Từ chối object hoặc array ở trường được định nghĩa là scalar.
- Từ chối field không được hỗ trợ hoặc bỏ qua theo chính sách tương thích được tài liệu hóa.
- Giới hạn độ dài string, số phần tử array, độ sâu object và kích thước request.
- Kiểm tra range số và tránh ép kiểu không rõ ràng.
- Parse ID/date/enum bằng thư viện chuẩn và quy tắc cố định.
- Chuẩn hóa dữ liệu định danh theo quy tắc nhất quán trước khi tra cứu.
- Không dùng regex phức tạp hoặc backtracking không giới hạn cho input lớn.
- Không cho phép client cung cấp toán tử query chỉ vì schema cho phép object tổng quát.

`additionalProperties: false` phù hợp với endpoint có hợp đồng hẹp. Với API mở rộng, tạo một object extension riêng có namespace, schema và giới hạn, không mở rộng mọi object thành query tự do.

## 5. Xây dựng truy vấn an toàn phía server

### 5.1. Chỉ dùng giá trị đã xác thực trong query builder

Query nên được tạo từ cấu trúc cố định trong code và các giá trị scalar đã xác minh. Ví dụ với MongoDB Node.js driver:

```javascript
// Chỉ nhận email dạng string đã được validate.
const email = validatedInput.email;

const user = await db.collection("users").findOne(
  { email: email },
  {
    projection: {
      _id: 1,
      email: 1,
      passwordHash: 1,
      status: 1
    },
    maxTimeMS: 2000
  }
);
```

Ví dụ minh họa việc backend tự tạo filter, giới hạn thời gian và chỉ lấy field cần thiết cho bước xác thực. Trong ứng dụng thật, không trả `passwordHash` ra response; chỉ dùng nó nội bộ để xác minh thông tin xác thực rồi loại khỏi kết quả bên ngoài. Cần cấu hình projection và quyền dữ liệu phù hợp với từng thao tác.

Đối với đăng nhập, sau khi tra cứu tài khoản, xác minh password hash bằng thư viện phù hợp, kiểm tra trạng thái và các yếu tố xác thực khác. Không tạo filter bằng cách đưa toàn bộ `req.body` vào database.

### 5.2. Không cho client điều khiển operator

Tránh các mẫu như:

```javascript
// Không an toàn: client điều khiển cấu trúc filter.
const filter = req.body.filter;
const records = await collection.find(filter).toArray();
```

Thay vào đó, xác định field và operator mà endpoint hỗ trợ trong code:

```javascript
const filter = {
  tenantId: authenticatedPrincipal.tenantId,
  status: validatedInput.status
};

const records = await collection
  .find(filter)
  .limit(validatedInput.limit)
  .maxTimeMS(2000)
  .toArray();
```

Ví dụ giả định `status` đã được kiểm tra theo enum và `limit` đã được giới hạn. `tenantId` được lấy từ principal đã xác thực, không lấy từ body. Các tên collection, field và operator được backend quyết định.

### 5.3. Allowlist sort và projection

Nếu API cần sort, nhận một giá trị enum như `createdAt` hoặc `displayName`, rồi ánh xạ sang field database trong code. Hướng sort chỉ chấp nhận `asc` hoặc `desc`. Projection nên được backend xác định để loại bỏ password hash, token, secret, thông tin nội bộ và field không cần thiết.

Không chuyển trực tiếp object `sort`, `projection`, `select` hoặc `fields` từ request vào driver. Một allowlist nhỏ giúp hợp đồng API rõ ràng và dễ kiểm thử.

### 5.4. Update bằng field allowlist

Endpoint cập nhật hồ sơ nên tạo update document từ các field được phép:

```javascript
const update = {
  $set: {
    displayName: validatedInput.displayName
  }
};

await db.collection("users").updateOne(
  {
    _id: authenticatedPrincipal.userId,
    tenantId: authenticatedPrincipal.tenantId
  },
  update
);
```

Trong ví dụ này, update operator và field được backend cố định; caller không thể tự gửi `$set`, `$inc`, `$unset`, `role` hoặc `tenantId`. Với chức năng có nhiều field, xây dựng allowlist theo từng hành động và kiểm tra quyền trên từng trường nhạy cảm.

### 5.5. Aggregation pipeline được định nghĩa phía server

Không nhận pipeline tùy ý từ client. Nếu người dùng chọn bộ lọc báo cáo, chuyển lựa chọn thành các giá trị đã xác thực rồi đặt vào stage cố định do server tạo. Giới hạn khoảng ngày, số nhóm, số kết quả, số stage, thời gian và quyền trên collection nguồn. Đối với tính năng báo cáo linh hoạt, cung cấp một DSL giới hạn thay vì phơi bày toàn bộ query language.

## 6. Authorization và tenant isolation

Một query không có injection vẫn có thể làm lộ dữ liệu nếu thiếu authorization. Đây là điểm cần kiểm tra riêng trong mọi API đọc/ghi NoSQL.

### 6.1. Tenant ID phải đến từ danh tính tin cậy

Với ứng dụng multi-tenant, tenant ID nên được lấy từ session/access token đã xác minh hoặc mapping phía server. Không tin `tenantId`, `organizationId`, `ownerId` hoặc `accountId` trong JSON để quyết định phạm vi dữ liệu nếu caller không có quyền tự chọn tenant.

Mọi query đọc, cập nhật hoặc xóa cần bao gồm điều kiện tenant tương ứng, hoặc được thực hiện qua lớp data access tự áp dụng tenant boundary. Không chỉ kiểm tra tenant ở UI hoặc controller rồi bỏ qua ở query.

### 6.2. Kiểm tra quyền ở từng thao tác

Xác định quyền riêng cho read, create, update, delete, export, aggregation và quản trị. Một API key hoặc user session có quyền đọc một object không đồng nghĩa có quyền sửa hay xóa nó. Kiểm tra cả object-level authorization và field-level authorization.

### 6.3. Không để ID khó đoán thay thế kiểm tra quyền

ObjectId, UUID hoặc ID ngẫu nhiên có thể làm khó việc dò đoán, nhưng không thay thế authorization. Người dùng có thể nhận ID qua URL, log, email hoặc chia sẻ. Mỗi request phải xác minh caller có quyền với object được tham chiếu.

## 7. Giảm quyền của database account

Nếu ứng dụng chỉ cần đọc một số collection, database credential của nó không nên có quyền quản trị database hoặc truy cập mọi dữ liệu. Least privilege giúp giới hạn thiệt hại khi injection hoặc lỗi ứng dụng xảy ra.

Các biện pháp:

- Dùng database identity riêng cho từng service hoặc nhóm chức năng có ranh giới tin cậy khác nhau.
- Chỉ cấp quyền read/write trên collection hoặc database cần thiết.
- Tách quyền migration, backup, administration khỏi credential runtime.
- Không dùng tài khoản root/admin trong ứng dụng production.
- Hạn chế quyền tạo user, tạo index, thay đổi schema, chạy lệnh quản trị hoặc đọc system collection.
- Bảo vệ credential database trong secret manager và xoay vòng theo chính sách.
- Giới hạn kết nối mạng đến database theo workload/subnet được phép.
- Theo dõi query bất thường và hành động quản trị.

Database role nên được kiểm tra định kỳ vì quyền có thể tăng dần theo thời gian. Một endpoint dùng query builder an toàn vẫn có thể gây tác động lớn nếu database account có quyền quá rộng và code bị chiếm quyền.

## 8. Giới hạn tài nguyên và ngăn truy vấn tốn kém

NoSQL injection không chỉ dẫn đến truy cập trái phép. Một request có thể yêu cầu truy vấn rất rộng, regex tốn kém, sort trên field không có index, aggregation nhiều stage hoặc scan toàn bộ collection. Tác động có thể là tăng latency, cạn CPU/bộ nhớ, queue backlog và từ chối dịch vụ.

Nên áp dụng:

- Giới hạn request size, array length, filter count và độ sâu object.
- Giới hạn page size và dùng pagination có cursor phù hợp.
- Giới hạn thời gian query (`maxTimeMS` hoặc cơ chế tương đương) và hủy truy vấn khi client đã ngắt kết nối nếu driver hỗ trợ.
- Allowlist field sort/filter và ưu tiên query có index.
- Tránh cho caller cung cấp regex tùy ý; nếu cần tìm kiếm pattern, dùng cú pháp giới hạn, độ dài nhỏ và timeout phù hợp.
- Tắt hoặc hạn chế chức năng thực thi JavaScript phía database nếu không cần, theo hướng dẫn sản phẩm.
- Giới hạn concurrency, rate và tổng công việc do một client tạo ra.
- Kiểm soát aggregation pipeline, join/traversal depth, batch size và kết quả trả về.
- Theo dõi query plan và slow query theo quy trình không làm lộ dữ liệu.

Không giả định `limit` một mình đủ bảo vệ. Một query có limit nhỏ vẫn có thể scan hoặc sort trên tập dữ liệu lớn trước khi trả kết quả. Cần xem execution plan, index và chi phí thực tế.

## 9. Regex và biểu thức truy vấn

Một số API tìm kiếm cho phép regex hoặc biểu thức tương tự. Regex do caller kiểm soát có thể gây tiêu thụ CPU lớn, đặc biệt khi dùng pattern có backtracking phức tạp hoặc trên field dài. Đây là một dạng rủi ro từ input dù không phải lúc nào cũng là injection theo nghĩa thay đổi cấu trúc query.

Nếu chức năng cần tìm kiếm:

- Ưu tiên full-text search hoặc cơ chế tìm kiếm chuyên dụng.
- Giới hạn độ dài query và ký tự được phép.
- Escape metacharacter nếu ý định là tìm chuỗi literal.
- Không cho caller gửi regex hoặc expression tùy ý trừ khi có thiết kế và giới hạn rõ.
- Dùng timeout, rate limit và quan sát query latency.
- Kiểm thử với input dài và pattern có thể gây backtracking trên môi trường thử nghiệm.

Các toán tử hoặc chức năng thực thi biểu thức phía server, chẳng hạn JavaScript expression trong một số sản phẩm/cấu hình, cần được tắt hoặc giới hạn nếu ứng dụng không cần. Không đưa chuỗi từ client vào biểu thức được thực thi bởi database.

## 10. Lỗi, logging và giám sát

Thông báo lỗi database quá chi tiết có thể tiết lộ tên collection, field, index, cấu trúc document, query fragment hoặc phiên bản sản phẩm. API nên trả mã lỗi có cấu trúc, không đưa nguyên exception database ra client.

Ví dụ phản hồi an toàn:

```json
{
  "error": {
    "code": "INVALID_FILTER",
    "message": "Điều kiện tìm kiếm không hợp lệ.",
    "requestId": "req_example_01"
  }
}
```

Ở log nội bộ, ghi metadata cần thiết để điều tra:

- Request ID, endpoint, method và thời điểm.
- Caller/client ID đã xác thực, tenant ID nội bộ và kết quả authorization.
- Tên thao tác/collection ở mức được phép, không ghi toàn bộ document.
- Schema validation failure, field path và loại lỗi đã chuẩn hóa.
- Query duration, số bản ghi đọc/ghi, timeout và trạng thái giới hạn.
- Database role/service identity và phiên bản ứng dụng khi cần.
- Sự kiện thay đổi quyền, index, cấu hình và credential.

Không ghi mật khẩu, API key, session token, secret hoặc toàn bộ document nhạy cảm. Nếu cần ghi query shape, hãy loại bỏ giá trị dữ liệu hoặc dùng query fingerprint đã được thiết kế để không khôi phục nội dung nhạy cảm. Kiểm tra redaction trên driver, ODM, application log, APM, trace và database audit log.

Các tín hiệu cần theo dõi:

- Tăng request có field object/array ở vị trí dự kiến là scalar.
- Nhiều request chứa toán tử hoặc field không thuộc schema.
- Query time, scanned document count hoặc aggregation cost tăng đột biến.
- Tỷ lệ authorization failure hoặc truy cập tenant khác tăng.
- Endpoint bắt đầu dùng sort/filter field chưa được phê duyệt.
- Query timeout, connection pool exhaustion hoặc database CPU tăng.
- Một service identity truy cập collection ngoài baseline.
- Tài khoản ứng dụng thực hiện thao tác quản trị không thuộc chức năng.

Không phải mọi field lạ đều là tấn công; có thể là client cũ hoặc schema drift. Kết hợp nguồn, caller, tần suất, tác động và thay đổi gần đây để phân loại.

## 11. Kiểm kê NoSQL query surface

Inventory cần mô tả đường đi từ input đến query và quyền database. Có thể dùng các trường sau:

| Trường | Nội dung cần ghi |
|---|---|
| Surface ID | Định danh endpoint, consumer hoặc query builder |
| Application/owner | Ứng dụng và nhóm chịu trách nhiệm |
| Input source | Client, webhook, queue, import hoặc service nội bộ |
| Endpoint/operation | Route, method, message type và thao tác CRUD/aggregation |
| Database/collection | Sản phẩm, database, collection/table/graph liên quan |
| Query construction | Driver/ODM, query builder và nơi tạo filter/update/pipeline |
| Accepted schema | Field, kiểu, enum, range và unknown-field policy |
| Caller identity | Cơ chế xác thực và danh tính client/user |
| Authorization | Tenant, owner, object và field-level policy |
| Database role | Quyền read/write/admin và phạm vi tài nguyên |
| Resource limits | Query timeout, page size, depth, rate và concurrency |
| Downstream | Service, queue, file hoặc API nhận kết quả |
| Telemetry | Query duration, error, audit và redaction |
| Evidence | Schema, code path, cấu hình role, test result và ngày xác minh |
| Remediation | Rủi ro, owner, hành động và trạng thái khắc phục |

Không đưa secret hoặc dữ liệu thật vào inventory. Dùng định danh collection, query fingerprint, role name và secret manager reference khi cần.

## 12. Quy trình review NoSQL injection có kiểm soát

Một đợt review nên đi theo luồng từ input đến database:

1. **Xác định phạm vi:** liệt kê API, webhook, queue consumer, import job và database thuộc phạm vi được phê duyệt.
2. **Thu thập schema:** lấy OpenAPI, JSON Schema, DTO, model/ODM schema và hợp đồng dữ liệu.
3. **Tìm điểm tạo query:** xác định các hàm nhận request object, filter, update, sort, projection, regex và aggregation pipeline.
4. **Đối chiếu kiểu:** kiểm tra scalar/object/array/null, ép kiểu tự động, duplicate key behavior và field không được hỗ trợ.
5. **Kiểm tra quyền:** xác minh danh tính, tenant, owner, field-level authorization và quyền của database account.
6. **Kiểm tra giới hạn:** body size, page size, query timeout, regex, pipeline depth, concurrency và rate limit.
7. **Kiểm tra lỗi/log:** xác nhận exception không lộ schema và log không chứa secret hoặc document nhạy cảm.
8. **Kiểm thử trong môi trường được phép:** dùng dữ liệu giả để xác nhận operator-like object bị từ chối, field lạ không thay đổi quyền và tenant boundary được giữ.
9. **Ưu tiên phát hiện:** đánh giá dữ liệu có thể truy cập, thao tác có thể thực hiện, khả năng tiếp cận và phạm vi ảnh hưởng.
10. **Khắc phục và xác minh:** chuyển sang query builder phía server, giảm quyền, cập nhật schema và kiểm tra lại luồng hợp lệ lẫn không hợp lệ.

Không thử payload trên hệ thống của bên thứ ba hoặc production ngoài phạm vi. Không thực hiện truy vấn làm thay đổi hoặc xóa dữ liệu thật khi chưa có phê duyệt và phương án khôi phục. Ưu tiên staging, tenant thử nghiệm và bản ghi giả.

## 13. Ví dụ: API tìm kiếm đơn hàng trong hệ thống multi-tenant

Giả sử một API cho phép người dùng tìm đơn hàng theo trạng thái và ngày tạo. Một thiết kế không an toàn có thể nhận `filter` object từ client và chuyển thẳng vào database. Khi đó caller có thể thay đổi điều kiện, chọn field không dự kiến hoặc cố truy cập dữ liệu ngoài tenant.

Thiết kế an toàn hơn:

1. Xác thực caller bằng session/access token.
2. Lấy `tenantId` từ principal đã xác minh.
3. Chỉ nhận `status`, `fromDate`, `toDate`, `pageSize` theo schema hẹp.
4. Kiểm tra `status` thuộc enum và ngày nằm trong giới hạn nghiệp vụ.
5. Tạo filter phía server gồm `tenantId` và các điều kiện đã xác thực.
6. Chọn sort field từ allowlist, đặt page size tối đa và query timeout.
7. Dùng projection chỉ trả các field cần thiết cho màn hình.
8. Ghi query metadata và request ID, không ghi document nhạy cảm.

Ví dụ query builder:

```javascript
const filter = {
  tenantId: principal.tenantId
};

if (input.status !== undefined) {
  filter.status = input.status;
}

if (input.fromDate !== undefined || input.toDate !== undefined) {
  filter.createdAt = {};
  if (input.fromDate !== undefined) {
    filter.createdAt.$gte = input.fromDate;
  }
  if (input.toDate !== undefined) {
    filter.createdAt.$lte = input.toDate;
  }
}

const pageSize = Math.min(input.pageSize ?? 25, 100);
const orders = await db.collection("orders")
  .find(filter, {
    projection: { orderNumber: 1, status: 1, createdAt: 1 },
    maxTimeMS: 2000
  })
  .sort({ createdAt: -1 })
  .limit(pageSize)
  .toArray();
```

Ví dụ giả định `principal` đã được xác thực và `input` đã qua schema/type validation. Backend tự tạo operator `$gte`/`$lte`, field sort và projection; caller chỉ cung cấp giá trị ngày và trạng thái. Cần kiểm tra thêm giới hạn khoảng ngày, timezone, index và quyền xem từng đơn hàng theo chính sách thực tế.

## 14. Xử lý khi phát hiện NoSQL injection

Nếu phát hiện endpoint cho phép điều khiển query hoặc có dấu hiệu truy cập ngoài phạm vi:

- Xác định endpoint, query builder, database identity, collection và dữ liệu có thể bị ảnh hưởng.
- Giữ lại log/audit cần thiết theo quy trình điều tra, bảo đảm dữ liệu nhạy cảm được kiểm soát.
- Tạm giới hạn route, scope hoặc database role nếu cần để giảm tác động trong khi điều tra.
- Thay query động bằng schema và query builder phía server; loại bỏ field/operator không được phép.
- Kiểm tra tenant isolation và quyền của các thao tác đọc, ghi, xóa, export và aggregation.
- Thu hồi hoặc xoay vòng credential nếu có bằng chứng database/API secret bị lộ.
- Kiểm tra lịch sử truy vấn, truy cập dữ liệu bất thường và thay đổi ngoài dự kiến.
- Khôi phục dữ liệu hoặc trạng thái theo quy trình backup/incident response nếu có thay đổi trái phép.
- Bổ sung test regression, telemetry và cập nhật inventory.

Không chỉ sửa payload cụ thể đã quan sát. Cần tìm tất cả code path dùng chung query builder hoặc cùng kiểu mapping request để xử lý nguyên nhân gốc.

## 15. Checklist kiểm thử

Thực hiện trong staging hoặc database thử nghiệm với dữ liệu giả:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Trường scalar nhận đúng string/number/boolean | Được xử lý nếu schema và quyền hợp lệ |
| Trường scalar nhận object hoặc array | Bị từ chối theo schema |
| Input chứa key/toán tử không thuộc hợp đồng | Bị từ chối hoặc bỏ qua theo policy rõ ràng; không thay đổi cấu trúc query |
| Request gửi field `role`, `owner`, `tenantId` ngoài allowlist | Không thay đổi thuộc tính server-managed |
| Caller truy cập ID của tenant khác | Authorization từ chối |
| Sort/projection field ngoài allowlist | Bị từ chối |
| Update operator do caller cung cấp | Không được chuyển trực tiếp vào update document |
| Aggregation stage tùy ý | Không được thực thi nếu API không cho phép chức năng đó |
| Regex dài hoặc phức tạp | Bị giới hạn hoặc từ chối theo chính sách |
| Query vượt thời gian hoặc page size | Bị giới hạn và có telemetry |
| Database role gọi thao tác quản trị | Bị từ chối nếu role runtime không có quyền |
| Lỗi query | Response không lộ collection/schema/stack trace |
| Log và trace | Không chứa secret hoặc document nhạy cảm không cần thiết |

Ghi lại endpoint, schema version, caller thử nghiệm, query behavior, thời điểm và kết quả. Không lưu payload có secret hoặc dữ liệu thật trong báo cáo.

## 16. Sai lầm thường gặp

- **Coi NoSQL là miễn nhiễm với injection:** query document vẫn có operator, expression và cấu trúc có thể bị điều khiển.
- **Đưa nguyên request body vào filter:** cho caller kiểm soát field và operator.
- **Tin ODM tự bảo vệ mọi trường hợp:** ODM có thể ép kiểu hoặc tạo query động theo cách không phù hợp nếu được dùng sai.
- **Chỉ validate string:** bỏ qua object, array, null, duplicate key và coercion.
- **Cho client gửi sort/projection/pipeline tùy ý:** có thể mở rộng dữ liệu hoặc chi phí truy vấn.
- **Bind request vào document:** tạo mass assignment qua update.
- **Lấy tenant ID từ body:** cho phép caller thử truy cập chéo tenant.
- **Dùng database account quyền admin:** làm tăng phạm vi ảnh hưởng khi code bị khai thác.
- **Chỉ giới hạn số kết quả:** query vẫn có thể scan hoặc sort trên tập dữ liệu lớn.
- **Đưa regex tùy ý vào query:** có thể tạo tải CPU cao.
- **Trả lỗi database nguyên bản:** tiết lộ cấu trúc và thông tin nội bộ.
- **Ghi query/document đầy đủ vào log:** tạo thêm nơi rò rỉ dữ liệu.
- **Chỉ kiểm tra API đồng bộ:** bỏ sót queue consumer và background worker.
- **Sửa một endpoint nhưng bỏ qua query builder dùng chung:** lỗi tương tự tiếp tục tồn tại ở nơi khác.

## 17. Tự kiểm tra

1. NoSQL injection xảy ra khi nào và vì sao JSON hợp lệ vẫn có thể làm thay đổi cấu trúc truy vấn?
2. Vì sao endpoint đăng nhập không nên chuyển nguyên request body thành query filter?
3. Schema validation và query builder phía server bổ trợ nhau như thế nào?
4. Vì sao `tenantId` cần lấy từ danh tính đã xác thực thay vì tin giá trị trong JSON?
5. Những rủi ro nào xuất hiện khi caller được tự chọn update operator, sort field hoặc aggregation stage?
6. Least privilege của database account giúp giới hạn tác động của injection ra sao?
7. Vì sao `limit` và rate limit cần kết hợp query timeout, index và giới hạn regex/pipeline?
8. Inventory cần ghi nhận những điểm nào để nối input source với query builder và database role?

Khi trả lời được các câu hỏi này, bạn có thể xác định nơi dữ liệu không tin cậy đi vào query NoSQL, phân biệt lỗi cú pháp với lỗi quyền, thiết kế schema hẹp và query builder phía server, bảo vệ tenant boundary, giới hạn quyền database và giám sát hành vi truy vấn. Đây là nền tảng để giảm injection surface và kiểm soát tác động khi một API hoặc workload bị xâm phạm.
