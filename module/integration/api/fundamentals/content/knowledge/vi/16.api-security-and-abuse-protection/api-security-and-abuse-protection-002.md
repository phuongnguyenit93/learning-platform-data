# Kiểm tra đầu vào và hạn chế nguy cơ injection tại các lớp xử lý

Một request có thể chứa JSON đúng cú pháp, kiểu dữ liệu hợp lệ và token xác thực đúng, nhưng vẫn tạo ra lỗ hổng nếu backend đưa một chuỗi do người gọi cung cấp vào SQL, shell, trình duyệt hoặc bộ diễn giải khác như **cú pháp điều khiển**. Đây là bản chất của nhiều dạng **injection**: dữ liệu không đáng tin bị diễn giải thành lệnh hoặc cấu trúc mà người gọi không được quyền quyết định.

Bài thuộc chương **Bảo vệ API trước đầu vào và lưu lượng không tin cậy** của module **INTEGRATION_API_FUNDAMENTALS**. Trong mục tiêu xem API như hợp đồng giao tiếp giữa các hệ thống, bài học kết hợp validation, HTTP, quyền truy cập, xử lý dữ liệu và bảo vệ điểm sử dụng dữ liệu, đồng thời cân nhắc bảo mật, độ tin cậy, hiệu năng và tính tương thích của tích hợp.

Sau bài học, người học có thể: chỉ ra ranh giới tin cậy và điểm tiêu thụ dữ liệu (*sink*); phân biệt schema validation với chống injection; áp dụng kỹ thuật an toàn theo ngữ cảnh SQL, NoSQL, shell, file, HTML, URL, header và log; thiết kế phản hồi lỗi và kiểm thử end-to-end.

## 1. Injection không đơn giản là “ký tự nguy hiểm”

Hãy xem một API tìm đơn hàng theo tên khách hàng:

```http
GET /v1/orders?customerName=An HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Nếu backend ghép giá trị `customerName` vào một chuỗi SQL rồi chạy nguyên chuỗi, các ký tự có ý nghĩa với SQL có thể làm thay đổi câu truy vấn. Nhưng nếu backend **bind giá trị thành tham số**, cùng một tên vẫn chỉ là dữ liệu. Không phải dấu nháy, khoảng trắng hay dấu ngoặc tự nó gây ra lỗ hổng; lỗ hổng xuất hiện khi ứng dụng **đặt dữ liệu vào vị trí cú pháp lệnh**.

Tư duy phòng vệ dựa trên ba khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Source** | Nơi dữ liệu chưa được tin cậy đi vào | Body, query, path, header, webhook, file upload |
| **Transformation** | Cách dữ liệu được parse, chuẩn hóa, biến đổi, lưu hoặc chuyển tiếp | JSON parse, URL decode, mapping sang model, đọc lại từ DB |
| **Sink** | Nơi dữ liệu có thể được diễn giải thành lệnh hoặc cấu trúc | SQL engine, shell, template, browser DOM, URL fetch, file API |

```mermaid
flowchart TD
  A["Nguồn đầu vào không tin cậy"] --> B["Giới hạn byte, parser"]
  B --> C["Validate schema và nghiệp vụ"]
  C --> D["Authentication / authorization"]
  D --> E["Business service"]
  E --> F{"Sink"}
  F --> G["SQL / NoSQL: tham số, API an toàn"]
  F --> H["Shell / filesystem: tránh shell, path policy"]
  F --> I["HTML / CSV / logs: mã hóa đầu ra"]
  F --> J["HTTP client: URL, DNS/IP, egress policy"]
```

Dữ liệu đọc từ DB **không mặc nhiên đáng tin**. Một chuỗi do người dùng lưu hôm trước có thể trở thành dữ liệu gây rủi ro khi hôm nay được render lên trang web, xuất CSV hoặc dùng làm đầu vào cho một query khác. Vì thế cần bảo vệ **tại mỗi sink**, kể cả sink xuất hiện lâu sau request ban đầu.

## 2. Validation và chống injection giải quyết hai bài toán khác nhau

Có ba câu hỏi độc lập:

1. **Hợp đồng dữ liệu:** JSON có đúng kiểu, trường, giới hạn và quy tắc được công bố không?
2. **Quyền và nghiệp vụ:** Người gọi có được thực hiện thao tác với tài nguyên hiện tại không?
3. **Cách sử dụng dữ liệu:** Dữ liệu có thể bị sink diễn giải thành cú pháp điều khiển không?

Ví dụ `displayName` có thể là chuỗi tối đa 200 ký tự, chứa dấu tiếng Việt, dấu nháy và khoảng trắng. Một schema đúng không cần cấm mọi dấu nháy chỉ vì code SQL hiện tại nối chuỗi sai. Cách sửa đúng là **parameterize SQL**, không làm hỏng tên hợp lệ của người dùng.

| Hàng rào | Kiểm tra | Không thể tự bảo đảm |
|---|---|---|
| JSON/HTTP parser | Body có cú pháp hợp lệ | Không bảo vệ câu SQL phía sau |
| JSON Schema | Kiểu, `required`, `enum`, `minLength`, `maxItems` | Không quyết định quyền truy cập |
| Authorization | Quyền đối tượng, tenant, trường và thao tác | Không tự ngăn shell injection |
| SQL parameter binding | Giá trị không được hiểu thành cú pháp SQL | Không kiểm tra quyền tài nguyên |
| Output encoding | Văn bản không thành mã HTML ở ngữ cảnh thích hợp | Không kiểm tra logic nghiệp vụ |
| WAF | Phát hiện/chặn một số mẫu lưu lượng | Không thay thế code và policy ở sink |

**Không có hàm “escape mọi dữ liệu cho mọi mục đích”.** Cách biểu diễn dữ liệu an toàn trong HTML text node khác với HTML attribute, JavaScript, URL, SQL, command-line arguments hay CSV.

## 3. Kiểm tra đầu vào tại ranh giới HTTP

Một quy trình có thể áp dụng:

1. Giới hạn kích thước request, số header, timeout, độ sâu JSON và số phần tử.
2. Kiểm tra `Content-Type` và chọn đúng parser, tránh xử lý cùng một body theo nhiều cách không thống nhất.
3. Validate kiểu và ràng buộc theo schema của **từng operation**.
4. Xác thực người gọi và kiểm tra quyền theo tenant/tài nguyên.
5. Chỉ map các trường được phép ghi vào dữ liệu nội bộ.
6. Sử dụng API an toàn phù hợp với **sink cụ thể**.
7. Kiểm tra response theo tập trường được công bố, không lộ bí mật.
8. Ghi audit/metric có kiểm soát, không lưu nguyên credentials hoặc dữ liệu nhạy cảm.

Thứ tự xác thực và validation có thể khác nhau giữa gateway và ứng dụng. Để tránh tốn tài nguyên và lộ thông tin, xác thực thường nên diễn ra sớm; giới hạn body/parser phải có hiệu lực ngay tại ranh giới tiếp nhận.

### 3.1. Ví dụ JSON Schema

Với thao tác tạo sản phẩm:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["sku", "displayName", "quantity", "category"],
  "properties": {
    "sku": {
      "type": "string",
      "minLength": 3,
      "maxLength": 40,
      "pattern": "^[A-Za-z0-9_-]+$"
    },
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 200
    },
    "quantity": {
      "type": "integer",
      "minimum": 0,
      "maximum": 100000
    },
    "category": {
      "type": "string",
      "enum": ["apparel", "electronics", "home"]
    }
  },
  "additionalProperties": false
}
```

Đây là **schema ví dụ**: `sku` là mã kỹ thuật nên có pattern ASCII; `displayName` là văn bản tự do nên cho phép tiếng Việt và các ký tự hợp lệ theo ngữ cảnh nghiệp vụ; `quantity` phải là integer, không phải chuỗi. `additionalProperties: false` giúp phát hiện trường không công bố, giảm nguy cơ gán dữ liệu ngoài ý muốn.

Một request hợp lệ:

```json
{
  "sku": "SKU-001",
  "displayName": "Áo khoác mùa đông",
  "quantity": 12,
  "category": "apparel"
}
```

Một request sai kiểu:

```json
{
  "sku": "SKU-001",
  "displayName": "Áo khoác mùa đông",
  "quantity": "12",
  "category": "apparel"
}
```

Theo schema này, `"12"` là string, không phải integer. Nếu thư viện tự ép kiểu trước khi validate, cần biết và kiểm soát hành vi đó, không để các lớp backend hiểu sai kiểu dữ liệu.

**Lưu ý:** Schema trên không thể ngăn backend nối `displayName` vào SQL không an toàn, không quyết định quyền tạo sản phẩm và không tự làm dữ liệu an toàn để render HTML. Đây là ba trách nhiệm ở những ranh giới khác nhau.

### 3.2. Kích thước, độ sâu và chi phí cũng quan trọng

Một payload nhỏ vẫn có thể tạo hàng nghìn truy vấn nếu mỗi phần tử kích hoạt nhiều thao tác. Vì thế giới hạn cần bao gồm:

- Byte trên đường truyền và sau giải nén.
- `maxItems`, `maxProperties`, `maxLength`, độ sâu và số token parser.
- Số điều kiện filter, độ sâu biểu thức, giới hạn phân trang và thời gian truy vấn.
- Fan-out, số thao tác ghi, số job, concurrency và rate limit.

Chống injection không thay thế kiểm soát **unrestricted resource consumption**. Một input đúng kiểu và không chứa cú pháp độc hại vẫn có thể vượt ngân sách xử lý.

## 4. Chuẩn hóa dữ liệu và tránh sự không thống nhất giữa các lớp

Một giá trị có thể xuất hiện dưới nhiều dạng: URL encoding, JSON escape, Unicode composed/decomposed hoặc dạng đại diện đặc thù của framework. Nếu gateway kiểm tra một dạng nhưng lớp sau tự giải mã theo cách khác, kết quả kiểm tra trước đó có thể không còn phản ánh dữ liệu thực sự được dùng.

Nguyên tắc thiết kế:

- Dùng parser chuẩn cho từng giao thức, không tự split hoặc decode raw request tùy tiện.
- Xác định khi nào decode, normalize, trim và validate; tránh chuỗi bước giải mã lặp không cần thiết.
- Nếu ID cần canonical form, dùng một quy tắc duy nhất trong toàn hệ thống.
- Phân biệt số byte UTF-8 với độ dài chuỗi Unicode; một ký tự có thể chiếm nhiều byte.
- Cân nhắc giá trị thiếu, `null`, `""`, số âm, số rất lớn, array thay string, object thay string.
- Không tự động thay dữ liệu có ý nghĩa (tên, địa chỉ, mã định danh) thành một dạng khác nếu hợp đồng chưa công bố.

**Không escape đầu vào một lần rồi lưu DB để hy vọng nó an toàn ở mọi nơi.** Dữ liệu có thể được sử dụng trong nhiều ngữ cảnh; escaping/sanitization cần được thiết kế tại điểm tiêu thụ, theo mục đích thực tế.

## 5. SQL injection: dùng parameter binding

### 5.1. Cách làm không an toàn

```javascript
// KHÔNG AN TOÀN: dữ liệu client trở thành một phần của chuỗi SQL.
const sql =
  "SELECT id, status FROM orders WHERE customer_name = '" +
  request.query.customerName +
  "'";
const rows = await db.query(sql);
```

Một tên có dấu nháy có thể gây lỗi cú pháp; một chuỗi giống biểu thức SQL có thể làm thay đổi ý nghĩa câu truy vấn. Việc chặn một số dấu đặc biệt hoặc thêm `maxLength` không sửa được nguồn gốc lỗi.

### 5.2. Cách tốt hơn: bind giá trị

```javascript
// Ví dụ minh họa driver PostgreSQL có parameter binding.
const sql = [
  "SELECT id, status FROM orders",
  "WHERE tenant_id = $1 AND customer_name = $2",
  "ORDER BY created_at DESC, id DESC",
  "LIMIT $3"
].join(" ");

const rows = await db.query(sql, [
  principal.tenantId,
  validated.customerName,
  validated.limit
]);
```

Tham số được truyền tách biệt với cú pháp SQL. Nội dung `customerName` không được diễn giải như một câu lệnh mới. `tenantId` được lấy từ danh tính đáng tin và phải kết hợp với authorization ở mức tài nguyên, không chỉ validation.

**Prepared statement / parameterized query là biện pháp chính đối với giá trị SQL.** Không tự ghép dấu nháy, thay thế ký tự hoặc sử dụng một regex “chống SQL injection” để thay cho binding.

### 5.3. Tên cột, bảng và hướng sort không phải tham số giá trị

Các driver thường không hỗ trợ placeholder cho identifier và từ khóa `ASC`/`DESC`. Nếu client chọn trường sort, backend cần **allowlist**:

```javascript
const ORDER = {
  newest: "created_at DESC, id DESC",
  oldest: "created_at ASC, id ASC",
  name: "display_name ASC, id ASC"
};

const orderBy = ORDER[validated.sort];
if (!Object.prototype.hasOwnProperty.call(ORDER, validated.sort)) {
  throw badRequest("UNSUPPORTED_SORT");
}

const sql = "SELECT id, display_name FROM products " +
  "WHERE tenant_id = $1 ORDER BY " + orderBy +
  " LIMIT $2";

const rows = await db.query(sql, [
  principal.tenantId,
  validated.limit
]);
```

Chuỗi `orderBy` chỉ được lấy từ những hằng do server kiểm soát, **không nối raw tên cột nhận từ client**. Trong triển khai thực, nên dùng cấu trúc map bảo đảm không có key từ prototype, hoặc cấu trúc dữ liệu map chuyên dụng; đoạn code kiểm tra sở hữu key minh họa điều này.

Cần phân biệt thêm:

- **SQL injection:** dùng parameter binding.
- **LIKE wildcard:** ký tự `%`, `_` có thể mở rộng kết quả tìm kiếm dù đã bind; escape wildcard nếu nghiệp vụ cần literal search.
- **Truy vấn đắt:** giới hạn điều kiện, offset, timeout, index và quota.
- **Truy cập trái phép:** áp quyền tenant, object và field.

Một biện pháp không tự giải quyết ba vấn đề còn lại.

## 6. ORM, NoSQL và bộ lọc động

Dùng ORM thường giúp tạo query có tham số, nhưng vẫn có rủi ro nếu gọi raw-query API bằng chuỗi nối từ client hoặc cho client quyết định cấu trúc query tùy ý.

### 6.1. NoSQL operator injection và type confusion

Một API login mong `username` là string:

```json
{
  "username": "partner_01",
  "password": "<example-secret>"
}
```

Không an toàn khi dùng thẳng dữ liệu chưa kiểm tra kiểu làm cấu trúc filter:

```javascript
// KHÔNG AN TOÀN: username có thể là object thay vì string.
const user = await users.findOne({
  username: request.body.username
});
```

Một thư viện có thể hiểu object là biểu thức truy vấn hoặc toán tử thay vì giá trị đơn. Hãy validate kiểu nghiêm ngặt và xây filter từ cấu trúc server kiểm soát:

```javascript
const username = validateUsernameString(request.body.username);
const user = await users.findOne({
  username: { $eq: username }
});
```

Hàm validation phải từ chối object, array, null ngoài hợp đồng và giới hạn độ dài. Với query/filter nâng cao, định nghĩa **ngôn ngữ filter được phép** (field, toán tử, độ sâu, số mệnh đề), rồi chuyển nó thành cấu trúc DB qua API an toàn; không đưa nguyên JSON filter của caller vào driver.

### 6.2. Injection ở các ngôn ngữ xử lý khác

Các bộ diễn giải khác có thể là LDAP, XPath/XQuery, Lucene query string, Elasticsearch DSL, GraphQL filter custom, regular expression, JSONPath hoặc một rule engine. Mỗi ngôn ngữ có cú pháp riêng nên cần:

- API builder/AST có dữ liệu và toán tử tách biệt, hoặc escaping dành riêng cho ngữ cảnh đó khi không có API tốt hơn.
- Allowlist field/operator.
- Giới hạn độ sâu, số điều kiện, tài nguyên CPU và timeout.
- Authorization cho bản ghi và trường trước khi trả kết quả.
- Không cho client gửi “query tự do” nếu endpoint chỉ cần một giá trị đơn giản.

Với regex do client gửi, ngoài kiểm tra cú pháp còn phải xét độ phức tạp và nguy cơ xử lý tốn CPU; chọn engine/giới hạn phù hợp để tránh tình huống *catastrophic backtracking*.

## 7. Command injection: tránh shell

Khi API xử lý tài liệu hoặc ảnh, backend có thể gọi chương trình ngoài. Lỗi nguy hiểm là ghép tên file hoặc tham số do client cung cấp thành chuỗi lệnh để shell phân tích:

```javascript
// KHÔNG AN TOÀN: fileName bị nối vào chuỗi lệnh shell.
await exec("convert-tool /uploads/" + fileName + " /processed/out.png");
```

Cách ưu tiên là **không gọi shell**; dùng thư viện chuyên dụng nếu có. Khi cần process ngoài:

- Gọi chương trình với **argument vector**, không tạo một chuỗi lệnh shell.
- Chọn executable cố định; không cho caller chọn binary hay option tùy ý.
- Lấy input file bằng ID/storage key do server quản lý và kiểm tra quyền.
- Giới hạn timeout, output, số tiến trình và quyền filesystem/process.
- Ngăn **option injection** nếu tên file có thể bị chương trình đích hiểu là option; dùng separator `--` khi công cụ hỗ trợ hoặc dùng đường dẫn cố định.

```javascript
// Mã giả: spawnProcess nhận argv tách biệt và không dùng shell.
const inputPath = await resolveApprovedUpload(uploadId);
const outputPath = await allocateServerOutputPath();

await spawnProcess(
  "/usr/bin/convert-tool",
  ["--input", inputPath, "--output", outputPath],
  { shell: false, timeoutMs: 10000 }
);
```

Đây là mã giả, không phải API Node.js sẵn có tên `spawnProcess`. Truyền argv tách biệt giảm rủi ro shell injection nhưng **không bảo đảm chương trình được gọi không có lỗi**; cần giới hạn quyền và đánh giá dữ liệu file.

## 8. Path traversal và file upload

Một endpoint tải file có thể nhận `fileName`. Nếu server ghép trực tiếp tên này vào đường dẫn trên máy, dữ liệu client có thể điều khiển vùng filesystem được truy cập.

Không an toàn:

```javascript
const filePath = "/srv/documents/" + request.query.fileName;
const bytes = await readFile(filePath);
```

Phương án tốt hơn: client gửi **opaque ID**, ví dụ `doc_81B`; backend tra metadata, xác minh quyền tenant/tài nguyên và lấy storage key do server cấp. Nếu bắt buộc chấp nhận đường dẫn:

1. Cố định root được phép và canonicalize theo filesystem thật.
2. Đảm bảo đường dẫn đích nằm **bên trong** root, không dùng kiểm tra tiền tố chuỗi đơn giản.
3. Xét symlink và thay đổi giữa lúc kiểm tra với lúc mở (TOCTOU); dùng API mở tương đối theo directory handle và các cờ bảo vệ khi nền tảng hỗ trợ.
4. Giới hạn extension/MIME, kích thước, số file và quyền đọc/ghi phù hợp.
5. Không tin tên file từ multipart; sinh tên lưu trữ riêng.

**Chặn một chuỗi cụ thể trong tên file không đủ chống traversal.** Hệ thống còn có đường dẫn chuẩn hóa, ký tự đặc biệt theo nền tảng, symlink và cách giải mã khác nhau. Việc đường dẫn hợp lệ cũng không chứng minh nội dung file upload an toàn.

## 9. HTML, template và XSS ở hệ thống tiêu thụ API

API có thể trả JSON an toàn về mặt cú pháp, nhưng frontend dùng sai cách vẫn bị **cross-site scripting (XSS)**. Một `displayName` do người dùng nhập được lưu DB, sau đó frontend đưa vào `innerHTML` sẽ bị browser hiểu như markup.

Không an toàn:

```javascript
userCard.innerHTML = apiResponse.displayName;
```

An toàn hơn khi mục tiêu là văn bản:

```javascript
userCard.textContent = apiResponse.displayName;
```

Khi thật sự cần hiển thị HTML do người dùng tạo, dùng sanitizer được duy trì và một **chính sách tag/attribute/protocol cho phép** phù hợp. Output encoding phụ thuộc ngữ cảnh: HTML text, HTML attribute, URL, CSS và JavaScript string không dùng chung một cách escape.

Các điểm cần nhớ:

- `Content-Type: application/json` đúng không tự ngăn XSS nếu client render sai.
- Dữ liệu từ DB hoặc API đối tác vẫn có thể là dữ liệu do người ngoài tạo.
- Không dùng API HTML raw khi chỉ cần hiển thị text.
- Content Security Policy (CSP) có thể bổ sung lớp bảo vệ, không thay thế DOM handling an toàn.
- **Server-side template injection** xảy ra nếu dữ liệu client được đưa vào **nguồn template** và template engine cho phép diễn giải biểu thức. Hãy giữ template do server quản lý, chỉ đưa data vào placeholder và giới hạn tính năng động.

## 10. SSRF: URL là dữ liệu nhưng đích kết nối có quyền rộng

Giả sử API nhập ảnh từ URL:

```json
{
  "imageUrl": "https://assets.example.test/images/product-01.png"
}
```

Nếu server tải mọi URL client gửi, caller có thể điều khiển server kết nối tới dịch vụ nội bộ hoặc đích mà client không truy cập trực tiếp được: **Server-Side Request Forgery (SSRF)**. Đây là rủi ro sử dụng dữ liệu ở sink HTTP client, dù chuỗi URL hoàn toàn hợp cú pháp.

Các biện pháp quan trọng:

- Ưu tiên **asset ID** từ kho được kiểm soát hoặc allowlist host/domain rõ ràng thay vì cho phép URL tùy ý.
- Chỉ cho phép scheme/cổng theo nghiệp vụ, thường là HTTPS tới nguồn cụ thể.
- Giải quyết DNS và kiểm tra IP thực sự; chặn các đích private, loopback, link-local, multicast, metadata-service và mạng nội bộ theo chính sách.
- Kiểm tra lại sau redirect và khi DNS/đích kết nối thay đổi, tránh DNS rebinding/TOCTOU.
- Dùng egress firewall/network policy; không dựa hoàn toàn vào regex URL.
- Giới hạn timeout, redirect count, byte tải về và loại nội dung.
- Không tự chuyển tiếp header `Authorization` hoặc bí mật service tới host do client chọn.

`format: "uri"` trong JSON Schema mô tả cú pháp URI khi validator hỗ trợ, **không chứng minh đích an toàn**. Tương tự, kiểm tra hostname chỉ bằng hậu tố chuỗi có thể sai nếu không xử lý đầy đủ cú pháp domain và ngữ cảnh kết nối.

## 11. HTTP header injection, log và CSV export

### 11.1. Header injection/response splitting

Giả sử client gửi tên file download; backend muốn tạo:

```http
Content-Disposition: attachment; filename="report.csv"
```

Nếu tự ghép raw input thành chuỗi header, ký tự điều khiển CR/LF hoặc dấu nháy có thể làm header bị diễn giải sai. Nên:

- Dùng API header của framework thay vì viết byte HTTP thủ công.
- Chặn ký tự điều khiển không hợp lệ và giới hạn độ dài.
- Dùng thư viện xây `Content-Disposition` đúng chuẩn, kể cả tên file Unicode.
- Không tin `X-Forwarded-For`, `X-Forwarded-Proto` hay header nhận diện client nếu không đi qua proxy được tin cậy.

Một giá trị hợp lệ trong JSON vẫn phải được **serialize đúng cú pháp header** khi dùng ở header.

### 11.2. Log injection và lộ dữ liệu nhạy cảm

Không an toàn khi ghép một input chưa kiểm tra vào dòng log thô:

```javascript
logger.info("Login failed for user: " + request.body.username);
```

Ký tự xuống dòng/điều khiển có thể làm log khó phân biệt các sự kiện; giá trị nhạy cảm còn có thể bị lưu lâu dài. Cách tốt hơn:

```javascript
logger.info("login_failed", {
  requestId: trustedRequestId,
  outcome: "invalid_credentials",
  principalId: verifiedPrincipalId ?? null
});
```

Structured logging cần serializer và encoding được kiểm thử, giới hạn độ dài, che bí mật **trước khi ghi**, giới hạn quyền truy cập và thời gian lưu. Không ghi password, token, Authorization header hoặc toàn body chỉ để debug.

### 11.3. CSV/spreadsheet formula injection

Một API export CSV thường lấy dữ liệu người dùng từ DB. Các chương trình bảng tính có thể diễn giải một số giá trị ô bắt đầu bằng ký tự đặc biệt thành **công thức**, dù chúng là text trong DB.

Cần xử lý cả cú pháp CSV (dấu phẩy, dấu nháy, xuống dòng) và **cách phần mềm bảng tính diễn giải nội dung ô**, đặc biệt các cột do người ngoài nhập. Chỉ quote trường CSV không nhất thiết làm mất khả năng diễn giải công thức. Chọn thư viện/phương pháp xuất phù hợp với ứng dụng người dùng và kiểm thử trên phần mềm đích; nếu có thể, dùng định dạng có kiểu ô text rõ ràng.

Cùng một giá trị có thể an toàn khi lưu SQL, nhưng gây nguy cơ khi xuất HTML, CSV hoặc log. Bảo vệ ở sink là yếu tố quyết định.

## 12. XML và parser có khả năng truy cập tài nguyên

Nếu API hoặc dịch vụ tích hợp hỗ trợ XML, phải cân nhắc **XML External Entity (XXE)** và tiêu thụ tài nguyên khi parser xử lý DTD/entity expansion.

Với luồng chỉ cần đọc dữ liệu:

- Tắt DTD/external entity resolution và tính năng truy xuất file/network không cần thiết.
- Dùng thư viện parser được cập nhật, cấu hình byte/depth/entity limits.
- Nếu hỗ trợ XSLT/XPath, giới hạn biểu thức, quyền truy cập tài nguyên và độ phức tạp.
- Không giả định XML đúng XSD đồng nghĩa parser được cấu hình an toàn.

Đối với YAML hoặc các định dạng deserialize có khả năng tạo object tùy ý, chọn **safe loader** và không để dữ liệu bên ngoài kích hoạt class/function nội bộ ngoài ý muốn.

## 13. Thiết kế lỗi HTTP không rò rỉ thông tin

Khi đầu vào bị từ chối, client cần biết cách sửa nhưng không cần biết câu SQL, stack trace, địa chỉ hệ thống nội bộ hoặc giá trị bí mật.

| Tình huống | Mã HTTP thường phù hợp | Ghi chú |
|---|---|---|
| JSON sai cú pháp | `400 Bad Request` | Chưa thể parse body |
| JSON hợp cú pháp nhưng sai schema | `400` hoặc `422 Unprocessable Content` | Quy ước trong hợp đồng từng API |
| Content-Type không hỗ trợ | `415 Unsupported Media Type` | Chọn parser theo media type |
| Body quá lớn | `413 Content Too Large` | Chặn trước khi tiêu tốn quá nhiều tài nguyên |
| Thiếu/sai xác thực | `401 Unauthorized` với challenge phù hợp | Không tiết lộ tài khoản nào tồn tại |
| Không có quyền | `403 Forbidden` hoặc `404` theo visibility policy | Không làm lộ tài nguyên bị che |
| Quá nhiều request | `429 Too Many Requests` | Có thể dùng `Retry-After` |
| Lỗi nội bộ bất ngờ | `500 Internal Server Error` | Không trả raw exception/stack trace |

Ví dụ request tạo sản phẩm có `quantity` vượt phạm vi:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation",
  "title": "Dữ liệu không hợp lệ",
  "status": 422,
  "detail": "Có trường không thỏa ràng buộc.",
  "errors": [
    {
      "pointer": "/quantity",
      "code": "OUT_OF_RANGE",
      "message": "Số lượng phải trong khoảng từ 0 đến 100000."
    }
  ],
  "requestId": "req_82A"
}
```

Cấu trúc nền dựa trên **Problem Details (RFC 9457)**; `errors` và `requestId` là extension do API tự định nghĩa. Không phản chiếu giá trị bí mật hoặc toàn input trong lỗi. Nếu caller không có quyền biết một trường tồn tại, thông báo nên trung tính.

**Đừng chuyển một lỗi xử lý SQL nguy hiểm thành yêu cầu người dùng tránh ký tự hợp lệ.** Cần sửa code tại sink; validation chỉ từ chối những giá trị thực sự trái hợp đồng nghiệp vụ.

## 14. Mẫu kiến trúc phòng vệ theo nhiều lớp

Một API có thể chia trách nhiệm:

| Lớp | Biện pháp cụ thể |
|---|---|
| Gateway | HTTPS, byte/header quota, rate limit, timeout, kiểm soát nguồn |
| Parser | Content-Type rõ, JSON/XML decoder an toàn, giới hạn depth và tài nguyên |
| Schema | Kiểu, enum, giới hạn, cấu trúc trường, không nhận thuộc tính lạ khi phù hợp |
| Identity & policy | Quyền tenant, object, field, thao tác; deny by default |
| Business service | Validation nghiệp vụ, trạng thái, transaction, idempotency |
| DB adapter | Bind parameter, allowlist sort/identifier, DB role tối thiểu |
| File/process adapter | Opaque ID, path policy, argv không shell, sandbox/quota |
| HTTP client adapter | Allowlist URL, DNS/IP, redirect policy, egress restriction |
| Presentation/export | Text binding, output encoding, sanitizer/CSV policy |
| Monitoring | Structured logging, masking, audit, metric và cảnh báo |

WAF giúp phát hiện một số mẫu phổ biến nhưng có thể bỏ sót biến thể encoding hoặc từ chối nhầm nội dung hợp lệ. **Không coi WAF là lý do cho phép code nối dữ liệu client vào SQL hoặc shell.**

Giảm quyền của service, tài khoản DB và process giúp hạn chế hậu quả nếu một hàng rào thất bại. Kiểm tra bản ghi/tenant giúp ngăn rò rỉ ngay cả khi query đã parameterized. Timeouts, quota và egress policy giúp giảm khả năng khuếch đại từ một request nhỏ thành công việc lớn.

## 15. Ví dụ API tìm kiếm với bộ lọc và sort an toàn

Ví dụ mã giả cho endpoint `GET /v1/products`:

```javascript
const ORDER_BY = {
  newest: "created_at DESC, id DESC",
  name: "display_name ASC, id ASC"
};

async function listProducts(request, principal) {
  // Validate query kiểu string/int/enum, giới hạn limit/offset.
  const query = validateProductListQuery(request.query);

  if (!Object.prototype.hasOwnProperty.call(ORDER_BY, query.sort)) {
    throw badRequest("UNSUPPORTED_SORT");
  }

  const sql =
    "SELECT id, sku, display_name, category FROM products " +
    "WHERE tenant_id = $1 AND category = $2 " +
    "ORDER BY " + ORDER_BY[query.sort] + " LIMIT $3";

  const rows = await db.query(sql, [
    principal.tenantId,
    query.category,
    query.limit
  ]);

  return {
    items: rows.map((row) => ({
      id: row.id,
      sku: row.sku,
      displayName: row.display_name,
      category: row.category
    }))
  };
}
```

Các giả định bắt buộc:

- `principal.tenantId` đến từ tầng xác thực đáng tin, không từ query param tùy ý.
- `query.category` và `query.limit` được bind thành giá trị.
- `ORDER_BY` chỉ có chuỗi SQL do server viết và tập sort đã được validate.
- Truy vấn còn phải áp authorization theo bản ghi nếu mô hình quyền yêu cầu.
- Response dùng DTO allowlist, không serialize toàn entity.
- Frontend vẫn phải render `displayName` như text an toàn.

**SQL injection được ngăn bằng parameter binding và allowlist identifier**, không phải do chỉ chặn “chuỗi lạ” ở validator.

## 16. Bộ kiểm thử các trường hợp biên

| Nhóm kiểm thử | Tình huống | Kỳ vọng |
|---|---|---|
| JSON | Sai cú pháp, body rỗng, field lạ | Trả lỗi hợp đồng, không tạo tác dụng phụ |
| Type confusion | Object thay string, string thay integer | Không ép kiểu nguy hiểm |
| Unicode | Chuỗi có dấu, ký tự kết hợp, ký tự control | Xử lý đúng hợp đồng và encoding |
| Byte/depth | Body lớn, mảng dài, object lồng sâu | Quota được thực thi trước công việc đắt |
| SQL value | Tên có dấu nháy hoặc ký tự giống SQL | Được xử lý như dữ liệu, không đổi truy vấn |
| SQL identifier | Sort field không được công bố | Bị từ chối, không ghép raw SQL |
| LIKE | Mẫu tìm kiếm có wildcard | Kết quả đúng theo chính sách literal/wildcard |
| NoSQL | Field username bị gửi thành object | Không trở thành toán tử query |
| Filter DSL | Toán tử lạ, độ sâu rất lớn | Chặn theo allowlist và resource budget |
| Shell | Tên file có ký tự shell/option | Không chạy shell; argv tách biệt |
| File | Path cố vượt storage root, symlink bất thường | Không truy cập ngoài phạm vi |
| HTML | Nội dung chứa markup | Render như text, không thực thi code |
| Template | Text trông như biểu thức template | Không được diễn giải như template source |
| URL/SSRF | URL host ngoài allowlist, redirect vào mạng nội bộ | Không tạo kết nối trái phép |
| Header | CR/LF trong tên file download | Không thể chèn thêm header |
| XML | DTD/entity bên ngoài | Parser không đọc file/network ngoài ý muốn |
| Log | Input có xuống dòng và token | Structured log ổn định, không lộ bí mật |
| CSV | Giá trị ô có thể bị hiểu như công thức | Export tuân thủ chính sách chống formula injection |
| Tenant | Query hợp cú pháp nhưng nhắm sang tenant khác | Không truy cập dữ liệu bị cấm |
| Stored input | Dữ liệu cũ được dùng lại trong HTML/CSV/query | Vẫn an toàn tại sink mới |

### Test một luồng end-to-end

Cho một sản phẩm có tên hợp lệ chứa dấu nháy và ký tự đặc biệt:

1. Client gửi JSON hợp schema.
2. Service kiểm tra tenant và quyền tạo sản phẩm.
3. Backend lưu chuỗi nguyên nghĩa qua query tham số.
4. GET trả dữ liệu đúng quyền, đúng schema.
5. Dashboard hiển thị tên bằng text binding thay vì HTML raw.
6. Export CSV xử lý dữ liệu ở ngữ cảnh bảng tính.
7. Log chỉ chứa mã sự kiện/request ID và metadata cần thiết.

Test này kiểm tra một giá trị **qua nhiều sink** thay vì chỉ kiểm tra xem validator có chấp nhận string hay không.

## 17. Những sai lầm cần tránh

**Cấm toàn bộ dấu nháy hoặc ký tự đặc biệt.** Cách này gây false positive với dữ liệu hợp lệ và không thay thế parameter binding/encoding.

**Cho rằng JSON Schema tự chống SQL injection.** Schema không điều khiển cách backend xây SQL.

**Dùng ORM nhưng vẫn ghép raw query.** Cần kiểm tra API cụ thể có parameterize giá trị hay không.

**Escape đầu vào một lần khi nhận request.** Mỗi sink có quy tắc khác nhau; dữ liệu có thể bị double-escape hoặc sai nghĩa.

**Coi dữ liệu từ DB hoặc webhook nội bộ là trusted.** Nguồn gốc ban đầu vẫn có thể là người dùng ngoài.

**Kiểm tra path bằng một substring duy nhất.** Bỏ sót symlink, chuẩn hóa và thay đổi filesystem.

**Kiểm tra URL chỉ bằng `format: uri`.** URL hợp cú pháp vẫn có thể truy cập đích không cho phép.

**Dựa vào WAF làm hàng rào duy nhất.** WAF chỉ là defense in depth.

**Chỉ bảo vệ request trực tiếp, bỏ quên dữ liệu xuất ra.** Stored XSS, CSV formula injection và log injection thường lộ ra sau khi dữ liệu đã được lưu.

## 18. Bài tập: API nhập sản phẩm đối tác

Một đối tác gửi:

```json
{
  "products": [
    {
      "sku": "SKU-18",
      "displayName": "Áo khoác 'Winter'",
      "imageUrl": "https://assets.example.test/items/18.png",
      "category": "apparel"
    }
  ]
}
```

Hệ thống sẽ lưu vào PostgreSQL, tải ảnh, hiển thị lên dashboard, xuất CSV và ghi log. Hãy kiểm tra từng điểm:

1. **Request:** Giới hạn byte/số phần tử, validate kiểu và trường, xác thực đối tác.
2. **Quyền:** Sản phẩm thuộc tenant nào? Đối tác được quyền tạo trong tenant đó không?
3. **SQL:** Dùng binding; dấu nháy trong tên sản phẩm là dữ liệu hợp lệ, không phải lý do để từ chối.
4. **URL:** Chỉ lấy ảnh từ nguồn được phép, giới hạn DNS/IP, redirect, thời gian và kích thước.
5. **Dashboard:** Render `displayName` bằng text API an toàn.
6. **CSV:** Xử lý delimiter và nguy cơ formula injection theo ứng dụng mở file.
7. **Log:** Không ghi token hay toàn request; dùng metadata và request ID.
8. **Độ tin cậy:** Thiết kế batch, idempotency nếu import retry, timeout và giới hạn fan-out.

Một nhóm chỉ thêm regex cấm dấu nháy cho `displayName` vừa có thể làm sai dữ liệu hợp lệ, vừa chưa xử lý được SSRF, XSS, shell, path hoặc log. Thiết kế phòng vệ cần gắn mỗi rủi ro với **nơi dữ liệu được sử dụng**.

## 19. Checklist trước khi công bố endpoint

- [ ] Đã xác định nguồn dữ liệu không tin cậy, kể cả dữ liệu lưu từ trước và webhook.
- [ ] Có giới hạn body/header, parser, depth, số phần tử, timeout và tốc độ.
- [ ] Parse/normalize/validate theo một quy tắc nhất quán, không ép kiểu ngầm bất ngờ.
- [ ] Schema có kiểu, required, enum, phạm vi và cấu trúc được phép.
- [ ] Có kiểm tra quyền tenant, tài nguyên, trường và hành động độc lập với schema.
- [ ] DB dùng parameter binding; identifier và sort chỉ từ allowlist.
- [ ] NoSQL/search không nhận toán tử/filter tùy ý ngoài hợp đồng.
- [ ] Không ghép raw input vào shell; process có quyền và quota phù hợp.
- [ ] File dùng opaque ID hoặc path policy có bảo vệ symlink/TOCTOU phù hợp.
- [ ] URL fetch có allowlist/DNS/IP/redirect/egress controls chống SSRF.
- [ ] HTML/template dùng text binding hoặc encoding/sanitization đúng ngữ cảnh.
- [ ] Header được xây qua API framework, không đưa CR/LF từ input vào raw header.
- [ ] XML/YAML parser và thư viện nội dung được cấu hình an toàn.
- [ ] Log, tracing, CSV và export có chính sách bảo vệ dữ liệu và định dạng.
- [ ] Error response không chứa stack trace, SQL, dữ liệu cá nhân hoặc credentials.
- [ ] Có test âm tính tại từng sink và test end-to-end cho dữ liệu lưu trữ.
- [ ] Có quan sát, cảnh báo và phương án phản ứng khi phát hiện rủi ro.
- [ ] Các thay đổi validation được đánh giá về tương thích client.

**Kết luận:** Validation giúp API chỉ nhận những dữ liệu phù hợp với hợp đồng; **chống injection đòi hỏi dữ liệu luôn được đối xử như dữ liệu tại mỗi sink**. Parameter binding, allowlist identifier, API file/process an toàn, kiểm soát URL và output encoding theo ngữ cảnh phải phối hợp với phân quyền, resource limit và kiểm thử. Nhờ vậy, hệ thống có thể chấp nhận dữ liệu hợp lệ mà không để người gọi điều khiển cú pháp xử lý.

### Tài liệu tham khảo

- **OWASP Input Validation Cheat Sheet**: https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html
- **OWASP SQL Injection Prevention Cheat Sheet**: https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html
- **OWASP OS Command Injection Defense Cheat Sheet**: https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html
- **OWASP Cross Site Scripting Prevention Cheat Sheet**: https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html
- **OWASP Server Side Request Forgery Prevention Cheat Sheet**: https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
- **OWASP API Security Top 10 (2023)**: https://owasp.org/API-Security/editions/2023/en/0x00-header/
- **JSON Schema Draft 2020-12**: https://json-schema.org/draft/2020-12
- **RFC 9110 — HTTP Semantics**: https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs**: https://www.rfc-editor.org/rfc/rfc9457
