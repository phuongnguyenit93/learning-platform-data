# JSON input: tiếp nhận, phân tích và xác thực dữ liệu an toàn

JSON (JavaScript Object Notation) là định dạng trao đổi dữ liệu phổ biến trong API, webhook, cấu hình và các dịch vụ web. Một request JSON có thể chứa thông tin hồ sơ, đơn hàng, quyền truy cập, bộ lọc tìm kiếm, cấu hình hoặc chỉ dẫn cho một workflow. Vì dữ liệu đến từ trình duyệt, ứng dụng mobile, đối tác hay một dịch vụ khác, máy chủ phải coi toàn bộ nội dung JSON là dữ liệu không đáng tin cậy cho đến khi được phân tích và xác minh theo hợp đồng.

**JSON input** là một phần của input attack surface: nơi dữ liệu bên ngoài đi vào ứng dụng và có thể ảnh hưởng đến quyết định, truy vấn, tệp, URL, tác vụ nền hoặc trạng thái hệ thống. JSON hợp lệ về cú pháp vẫn có thể chứa giá trị sai kiểu, trường không được phép, dữ liệu quá lớn, cấu trúc quá sâu hoặc tham số dẫn đến hành động ngoài quyền. Một parser thành công chỉ chứng minh rằng nội dung có thể được đọc theo cú pháp JSON; nó không chứng minh dữ liệu an toàn hay hợp lệ về nghiệp vụ.

Trong module `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE`, cần kiểm kê các endpoint nhận JSON, nguồn gửi, schema, ranh giới tin cậy, các bước biến đổi và hệ thống tiêu thụ dữ liệu. Mục tiêu là xác định dữ liệu nào được chấp nhận, ai được phép cung cấp, nó có thể tác động đến tài nguyên nào và cách phát hiện thay đổi bất thường.

## 1. JSON là định dạng dữ liệu, không phải bằng chứng về độ tin cậy

JSON có một số kiểu dữ liệu cơ bản: object, array, string, number, boolean và null. Ví dụ:

```json
{
  "customerId": "cus_12345",
  "quantity": 2,
  "active": true,
  "note": null,
  "items": [
    {"sku": "BOOK-01", "quantity": 1},
    {"sku": "PEN-02", "quantity": 1}
  ]
}
```

Đây là một cấu trúc JSON hợp lệ về cú pháp. Tuy nhiên, ứng dụng vẫn phải xác minh rằng `customerId` thuộc người dùng hiện tại, `quantity` là số nguyên trong giới hạn nghiệp vụ, SKU tồn tại và người gọi được phép đặt mua các mặt hàng đó. JSON không có kiểu dữ liệu riêng cho ngày giờ, tiền tệ, UUID, số nguyên lớn hay danh tính; các giá trị này thường được biểu diễn bằng string hoặc number và cần quy ước rõ trong API.

Một số nguyên tắc cơ bản:

- Dữ liệu từ client không tự trở thành đáng tin chỉ vì được gửi qua HTTPS hoặc đến từ ứng dụng chính thức.
- JSON parse thành công không thay thế schema validation, authorization hay business validation.
- Trường không được client gửi lên không nên tự động được suy ra từ dữ liệu khác nếu điều đó ảnh hưởng đến quyền hoặc chủ sở hữu.
- Dữ liệu sau khi xác thực vẫn cần được xử lý an toàn khi đưa vào SQL, shell, HTML, template, URL, đường dẫn tệp hoặc hệ thống khác.
- Mỗi bước biến đổi có thể làm thay đổi ý nghĩa dữ liệu; cần giữ rõ nguồn, kiểu và trạng thái xác thực của trường.

## 2. Xác định điểm tiếp nhận JSON và ranh giới tin cậy

JSON có thể đi vào ứng dụng qua nhiều đường khác nhau:

- REST API nhận `application/json` từ trình duyệt hoặc ứng dụng mobile.
- Webhook nhận payload từ nhà cung cấp hoặc đối tác.
- GraphQL mutation, RPC hoặc API gateway chuyển tiếp JSON.
- Message queue, event bus và worker xử lý message JSON.
- Tệp cấu hình, import/export, upload JSON hoặc dữ liệu migration.
- Dịch vụ nội bộ nhận JSON từ workload khác.

Một endpoint có thể nhận dữ liệu qua nhiều lớp: CDN/WAF, reverse proxy, API gateway, framework HTTP, JSON parser, middleware, controller, domain service, database và queue. Cần biết lớp nào giới hạn kích thước, lớp nào parse, lớp nào xác thực và lớp nào có thể ghi dữ liệu.

### 2.1. Lập danh mục endpoint nhận JSON

Với mỗi endpoint hoặc consumer, ghi nhận tối thiểu:

| Trường | Nội dung cần ghi |
|---|---|
| Endpoint/consumer ID | Định danh route, queue consumer hoặc chức năng import |
| Nguồn gửi | Người dùng, ứng dụng, webhook provider, service account hoặc hệ thống nội bộ |
| Method và content type | HTTP method, media type, version hoặc định dạng message |
| Schema | Schema/version được chấp nhận và quy tắc tương thích |
| Authentication | Cơ chế nhận diện caller |
| Authorization | Quyền đối với hành động, tenant và tài nguyên |
| Size/depth limits | Giới hạn byte, số phần tử, độ sâu và thời gian parse |
| Parser/runtime | Framework, thư viện và cấu hình parser |
| Downstream | Database, queue, file, URL fetcher, template hoặc service được gọi |
| Data classification | Loại dữ liệu và mức độ nhạy cảm |
| Owner | Nhóm sở hữu API hoặc consumer |
| Evidence | Cấu hình, schema, log đã redacted và ngày xác minh |

Không chỉ kiểm kê route public. Một message queue nội bộ cũng có thể nhận dữ liệu từ nhiều producer; nếu một producer bị xâm phạm, consumer có thể trở thành đường lan truyền đến hệ thống khác. “Nội bộ” là thông tin về vị trí mạng, không phải bằng chứng dữ liệu đã được xác thực.

### 2.2. Vẽ luồng dữ liệu

Với các endpoint quan trọng, mô tả đường đi từ nguồn đến tác động:

```mermaid
flowchart LR
    Client["Client / Partner"] --> Gateway["API Gateway\nTLS, size limit, rate limit"]
    Gateway --> Parser["JSON parser"]
    Parser --> Schema["Schema + type validation"]
    Schema --> Authz["Authorization + business rules"]
    Authz --> Service["Application service"]
    Service --> DB["Database"]
    Service --> Queue["Message queue"]
    Service --> External["External API / file / URL"]
    Gateway --> Telemetry["Redacted logs and metrics"]
    Service --> Telemetry
```

Đánh dấu nơi dữ liệu được tin cậy hơn, nơi quyền được kiểm tra, nơi dữ liệu được chuẩn hóa và nơi có thể tạo tác động. Nếu dữ liệu JSON được chuyển tiếp sang queue hoặc service khác, cần bảo đảm consumer tiếp tục xác thực hợp đồng và quyền phù hợp; không mặc nhiên tin mọi message chỉ vì nó đến từ queue nội bộ.

## 3. Kiểm tra media type, encoding và cú pháp

Trước khi parse, ứng dụng cần xác định đúng loại nội dung và giới hạn dữ liệu đầu vào.

### 3.1. Content-Type

API nhận JSON nên quy định rõ media type được hỗ trợ, thường là `application/json` và có thể cho phép tham số charset theo hợp đồng. Không nên parse bất kỳ body nào như JSON chỉ vì client gửi header tùy ý. Nếu endpoint chỉ hỗ trợ JSON, hãy từ chối media type không phù hợp bằng phản hồi lỗi rõ ràng và nhất quán.

Header `Content-Type` do client gửi không chứng minh body thực sự có định dạng tương ứng. Parser phải xác minh cú pháp. Đồng thời, không nên dựa vào sniffing hoặc tự động thử nhiều parser cho cùng một body nếu điều đó tạo khác biệt hành vi giữa các lớp.

### 3.2. UTF-8 và dữ liệu văn bản

JSON trao đổi trên mạng thường được mã hóa UTF-8. Hãy dùng parser tuân thủ chuẩn, từ chối chuỗi byte không hợp lệ theo hợp đồng và tránh các bước chuyển mã mơ hồ. Không tự sửa dữ liệu lỗi theo cách làm hai hệ thống hiểu khác nhau.

Unicode cho phép một số ký tự được biểu diễn bằng nhiều chuỗi code point tương đương về mặt hiển thị. Nếu trường dùng làm định danh, tên người dùng, tên tài nguyên hoặc khóa tra cứu, cần xác định chính sách normalization và so sánh nhất quán. Không áp dụng normalization tùy tiện cho mật khẩu, chữ ký, token hoặc dữ liệu mà byte-level representation có ý nghĩa.

### 3.3. Không dùng eval để parse JSON

JSON phải được phân tích bằng parser JSON của ngôn ngữ hoặc framework, ví dụ `JSON.parse` trong JavaScript hay `json.loads` trong Python. Không dùng `eval`, `Function` hoặc cơ chế thực thi biểu thức để đọc nội dung JSON. Việc thực thi dữ liệu đầu vào có thể biến dữ liệu thành mã chạy với quyền của ứng dụng.

Parser chuẩn chỉ chuyển văn bản JSON thành cấu trúc dữ liệu; nó không tự xác minh quyền, kiểu nghiệp vụ hoặc nội dung. Các bước đó phải được thực hiện riêng sau parse.

## 4. Schema validation: xác minh cấu trúc và kiểu dữ liệu

Schema định nghĩa cấu trúc được phép của một request: các trường bắt buộc, kiểu, giới hạn, enum, cấu trúc lồng nhau và chính sách đối với trường không biết. JSON Schema là một cách phổ biến để mô tả hợp đồng, nhưng có thể dùng validator tương ứng trong framework hoặc ngôn ngữ.

Ví dụ schema đơn giản cho request tạo đơn hàng:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["items"],
  "properties": {
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 50,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["sku", "quantity"],
        "properties": {
          "sku": {"type": "string", "minLength": 1, "maxLength": 40},
          "quantity": {"type": "integer", "minimum": 1, "maximum": 20}
        }
      }
    },
    "note": {"type": "string", "maxLength": 500}
  }
}
```

Schema này giới hạn cấu trúc và kiểu cơ bản. Nó chưa chứng minh SKU tồn tại, người dùng có quyền mua mặt hàng đó, giá là hợp lệ hoặc kho còn hàng. Những điều kiện đó thuộc business validation và authorization.

### 4.1. Kiểu dữ liệu phải chính xác

Không nên tự động ép kiểu mọi giá trị. Ví dụ, `"quantity": "5"` là string, không phải integer. Nếu API yêu cầu integer, hãy từ chối thay vì tự chuyển đổi âm thầm. Ép kiểu có thể tạo khác biệt giữa parser, validator và logic nghiệp vụ.

Kiểm tra rõ:

- String: độ dài tối thiểu/tối đa, định dạng, encoding và tập giá trị cho phép.
- Number: số nguyên hay số thực, giới hạn min/max, giá trị hữu hạn và độ chính xác.
- Boolean: chỉ chấp nhận `true` hoặc `false` theo schema; không coi string `"false"` là boolean.
- Array: số phần tử tối đa, kiểu từng phần tử và có cho phép trùng lặp hay không.
- Object: field bắt buộc, field tùy chọn, field không biết và độ sâu lồng nhau.
- Null: có được phép hay không và khác gì với việc bỏ qua field.

### 4.2. Trường không biết và mass assignment

Một lỗi phổ biến là ánh xạ toàn bộ object JSON trực tiếp vào model/database entity. Client có thể gửi thêm các trường như `role`, `isAdmin`, `ownerId`, `balance`, `tenantId` hoặc `approved` dù API không định cho phép. Nếu ứng dụng tự động bind các trường này, người dùng có thể sửa thuộc tính mà họ không được phép kiểm soát. Đây là mass assignment hoặc over-posting.

Hãy dùng request DTO hoặc allowlist field cho từng thao tác. Ví dụ, endpoint cập nhật tên hiển thị chỉ nhận `displayName`; nó không nhận toàn bộ object User. Các trường do server quản lý như owner, role, tenant, trạng thái thanh toán và quyền cần được lấy từ danh tính đã xác thực hoặc logic nghiệp vụ phía server.

Đối với field không biết, chọn chính sách rõ ràng:

- Từ chối request nếu hợp đồng yêu cầu schema nghiêm ngặt.
- Hoặc bỏ qua field không được hỗ trợ trong một API có chiến lược tương thích đã xác định.
- Không âm thầm ánh xạ field lạ vào model nội bộ.
- Ghi metric hoặc log an toàn về schema mismatch để phát hiện client cũ, lỗi tích hợp hoặc hành vi dò thử.

`additionalProperties: false` trong ví dụ schema là một lựa chọn strict. Với API cần mở rộng theo phiên bản, có thể cho phép extension object riêng, có namespace và giới hạn rõ ràng, thay vì cho phép mọi field tùy ý ở cấp gốc.

## 5. Phân biệt thiếu trường, null, chuỗi rỗng và giá trị mặc định

Các trạng thái này có thể mang ý nghĩa nghiệp vụ khác nhau:

| Dạng JSON | Ý nghĩa có thể có | Cần quy định |
|---|---|---|
| Không có field | Caller không cung cấp hoặc không yêu cầu thay đổi | Giữ nguyên, dùng default hay từ chối? |
| `"field": null` | Caller chủ động gửi giá trị null | Xóa giá trị, biểu thị chưa biết hay không hợp lệ? |
| `"field": ""` | Chuỗi rỗng | Có được chấp nhận không? |
| `"field": 0` | Số không | Là giá trị hợp lệ hay bị nhầm với thiếu dữ liệu? |
| `"field": false` | Boolean false | Có phải giá trị chủ động cần giữ không? |

Không dùng kiểm tra truthy/falsy chung để xác định field có được gửi hay không. Trong JavaScript, `0`, `false`, `""`, `null` và `undefined` có hành vi khác nhau; trong các ngôn ngữ khác cũng có thể có quy tắc riêng. Hãy kiểm tra sự hiện diện của key trước, rồi kiểm tra kiểu và giá trị.

Điều này đặc biệt quan trọng với PATCH. Theo hợp đồng API, field bị bỏ qua có thể có nghĩa “không thay đổi”, còn `null` có thể có nghĩa “xóa giá trị”. Với JSON Merge Patch, `null` thường biểu thị xóa member; với JSON Patch, thao tác được biểu diễn bằng một danh sách operation riêng. Không tự áp dụng một quy tắc cho mọi endpoint; hãy tài liệu hóa semantics và kiểm tra quyền cho từng field.

## 6. Các trường hợp mơ hồ trong JSON cần xử lý nhất quán

### 6.1. Duplicate object keys

Một object JSON có thể được gửi với tên member trùng lặp, ví dụ:

```json
{
  "role": "user",
  "role": "admin"
}
```

Tên member trong object JSON nên là duy nhất. Khi có key trùng, parser khác nhau có thể giữ giá trị đầu, giá trị cuối, từ chối hoặc xử lý theo cách khác. Nếu WAF, gateway, validator và ứng dụng không thống nhất, cùng một request có thể được hiểu khác nhau ở các lớp.

Với dữ liệu nhạy cảm, nên dùng parser hoặc bước kiểm tra có thể phát hiện và từ chối duplicate keys trước khi dữ liệu được chuyển tiếp. Không dựa vào thứ tự field hoặc giả định mọi thư viện đều giữ giá trị giống nhau.

### 6.2. Số lớn và độ chính xác

Một số runtime JavaScript biểu diễn JSON number bằng kiểu `Number` dạng floating point. Số nguyên lớn hơn giới hạn chính xác an toàn (2^53 − 1) có thể bị làm tròn khi parse. Nếu API dùng số nguyên 64-bit, ID lớn hoặc giá trị tài chính, cần quy định cách biểu diễn phù hợp, thường là chuỗi có định dạng rõ ràng hoặc kiểu số chính xác ở cả hai phía.

Không dùng floating point nhị phân thông thường để tính tiền nếu độ chính xác thập phân là yêu cầu. Có thể biểu diễn số tiền bằng integer đơn vị nhỏ nhất (ví dụ số xu) hoặc decimal string theo hợp đồng và dùng thư viện decimal phù hợp. Server phải kiểm tra giới hạn, currency và quy tắc làm tròn.

### 6.3. Unicode và ký tự nhìn giống nhau

Hai chuỗi có thể trông giống nhau nhưng khác code point, ví dụ chữ Latin và ký tự Cyrillic tương tự, hoặc ký tự có dấu ở dạng tổ hợp và dạng dựng sẵn. Điều này có thể gây nhầm lẫn trong tên tài khoản, hostname, tên file và khóa tra cứu.

Với định danh, hãy chọn bộ ký tự được phép, quy tắc normalization và quy tắc so sánh nhất quán. Với hostname, dùng parser/validator theo chuẩn tên miền và xử lý IDN rõ ràng. Không tự động chuyển mọi chuỗi thành lowercase hoặc normalize nếu hợp đồng không cho phép, vì có thể thay đổi dữ liệu hoặc chữ ký.

### 6.4. Kiểu lồng sâu và cấu trúc bất thường

JSON cho phép object và array lồng nhau. Một body có cấu trúc cực sâu, nhiều node, nhiều field hoặc chuỗi rất dài có thể tiêu thụ CPU, bộ nhớ và stack của parser/validator. Giới hạn byte body là cần thiết nhưng chưa đủ; một payload nhỏ có thể chứa nhiều tầng lồng nhau hoặc rất nhiều phần tử ngắn.

Đặt giới hạn cho độ sâu, số node, số phần tử, số field, độ dài string, số lượng key và thời gian xử lý. Dùng parser có giới hạn phù hợp hoặc kiểm tra streaming khi payload lớn. Từ chối cấu trúc vượt ngưỡng trước khi đưa vào các bước xử lý tốn tài nguyên.

## 7. Prototype pollution và thao tác object trong JavaScript

JSON.parse tạo object JavaScript từ dữ liệu đầu vào. Khi ứng dụng gộp object không tin cậy vào object khác bằng các hàm merge không an toàn hoặc xử lý đặc biệt các key như `__proto__`, `constructor` và `prototype`, có thể phát sinh prototype pollution. Hậu quả phụ thuộc thư viện và cách ứng dụng sử dụng object bị ảnh hưởng; có thể làm thay đổi hành vi kiểm tra thuộc tính hoặc mở đường đến lỗi phân quyền và thực thi mã trong một số chuỗi khai thác.

Ví dụ một payload cần được xem là dữ liệu không tin cậy:

```json
{
  "__proto__": {
    "isAdmin": true
  },
  "constructor": {
    "prototype": {
      "isAdmin": true
    }
  }
}
```

Các biện pháp phòng ngừa:

- Không merge object JSON tùy ý vào object cấu hình hoặc prototype-sensitive object.
- Dùng schema allowlist và chỉ sao chép những field được phép.
- Khi phù hợp, dùng object không có prototype (`Object.create(null)`) cho map chứa key do người dùng kiểm soát.
- Từ chối hoặc xử lý rõ các key nguy hiểm như `__proto__`, `constructor` và `prototype` ở những cấu trúc có nguy cơ.
- Cập nhật thư viện merge, template và utility theo bản vá của nhà cung cấp.
- Không dùng `in` hoặc kiểm tra property kế thừa thay cho kiểm tra own property khi logic quyền phụ thuộc vào sự hiện diện của field.
- Kiểm thử cả đường parse, merge, clone và serialize; lỗi có thể xuất hiện sau khi parse chứ không phải trong `JSON.parse`.

Không phải mọi lần xuất hiện `__proto__` trong JSON đều tự động gây prototype pollution. Rủi ro xuất hiện khi ứng dụng hoặc thư viện xử lý object theo cách không an toàn. Cần kiểm tra luồng dữ liệu và thao tác object cụ thể.

## 8. Giới hạn tài nguyên và chống từ chối dịch vụ

Một endpoint JSON có thể bị lạm dụng bằng body lớn, cấu trúc lồng sâu, array rất dài, string cực lớn, regex validation tốn kém hoặc số lượng request cao. Việc parse thành công không có nghĩa xử lý payload đó là an toàn về tài nguyên.

Các giới hạn nên được thiết kế theo nhu cầu nghiệp vụ:

- **Body size:** giới hạn số byte ở gateway và ứng dụng; không chỉ tin `Content-Length` vì request có thể dùng chunked transfer hoặc đi qua proxy.
- **Depth:** giới hạn độ sâu object/array.
- **Node/member count:** giới hạn tổng số phần tử và field.
- **String length:** giới hạn từng trường và tổng dữ liệu văn bản.
- **Array length:** giới hạn danh sách, batch size và số object con.
- **Numeric range:** giới hạn giá trị để tránh tràn số hoặc thao tác quá lớn.
- **Parse/validation time:** timeout và giới hạn CPU phù hợp.
- **Request rate/concurrency:** giới hạn theo client, danh tính, endpoint và toàn hệ thống.
- **Downstream work:** giới hạn số truy vấn, tác vụ queue, URL fetch, tệp và dịch vụ được gọi.

Không đặt một giới hạn body chung cho mọi API nếu nhu cầu khác nhau. Endpoint upload metadata, webhook nhỏ và import batch có kích thước hợp lệ khác nhau. Mỗi endpoint nên có giới hạn dựa trên trường hợp sử dụng, có cảnh báo khi gần ngưỡng và có cách xử lý client vượt giới hạn.

Đối với batch, xử lý theo lô có giới hạn và backpressure thay vì nạp toàn bộ payload vào bộ nhớ rồi tạo hàng triệu tác vụ. Nếu hỗ trợ streaming, vẫn cần giới hạn tổng byte, số phần tử và thời gian để tránh một stream không kết thúc.

## 9. JSON input và injection ở hệ thống phía sau

JSON không tự gây SQL injection, command injection hay XSS. Rủi ro xuất hiện khi ứng dụng dùng giá trị trong JSON để tạo câu lệnh, truy vấn, markup, đường dẫn hoặc request mà không dùng cơ chế an toàn.

### 9.1. SQL/NoSQL injection

Không nối chuỗi từ field JSON vào câu SQL. Dùng parameterized query hoặc prepared statement; tên bảng, cột và hướng sắp xếp động cần được chọn từ allowlist vì không phải mọi vị trí trong câu SQL đều có thể bind như value.

Với NoSQL, tránh chuyển trực tiếp object do client gửi thành query filter. Một payload như `{"$ne": null}` có thể mang ý nghĩa toán tử trong một số query API. Xây dựng query từ các field được phép và kiểu dữ liệu đã xác thực, không để client tự định nghĩa operator tùy ý.

### 9.2. Command và template injection

Không đưa chuỗi từ JSON vào shell command, expression evaluator hoặc template như mã thực thi. Nếu cần gọi chương trình bên ngoài, dùng API thực thi có tham số tách biệt, allowlist lệnh và đối số, đồng thời giới hạn quyền tiến trình. Với template, giữ dữ liệu tách khỏi biểu thức và dùng cơ chế escaping theo ngữ cảnh.

### 9.3. XSS và output encoding

Một field JSON chứa HTML hoặc chuỗi có ký tự đặc biệt có thể được lưu rồi hiển thị trên trang quản trị hoặc trang người dùng. Việc parse JSON không loại bỏ XSS. Khi hiển thị, dùng output encoding theo ngữ cảnh HTML, attribute, URL hoặc JavaScript; tránh đưa dữ liệu vào `innerHTML` hoặc inline script không an toàn. Nếu cho phép HTML có chủ đích, dùng sanitizer phù hợp với allowlist và chính sách rõ ràng.

### 9.4. Path traversal và thao tác tệp

Nếu JSON chứa `fileName`, `path`, `template` hoặc object key, không nối trực tiếp giá trị đó vào đường dẫn hệ thống. Chuẩn hóa đường dẫn, giới hạn vào thư mục gốc được phép, từ chối traversal và kiểm tra symlink/race condition theo môi trường. Tốt hơn, dùng ID tài nguyên nội bộ thay vì cho client chọn đường dẫn tuyệt đối.

### 9.5. SSRF qua URL trong JSON

Một trường như `callbackUrl`, `imageUrl` hoặc `importUrl` có thể khiến backend gửi request đến địa chỉ do caller kiểm soát. Nếu không giới hạn, ứng dụng có thể truy cập loopback, mạng private, link-local hoặc metadata service. Chỉ cho phép scheme/host cần thiết, kiểm tra DNS và redirect, giới hạn cổng, thời gian, kích thước và thực hiện fetch trong môi trường có egress policy.

Đối với từng trường JSON có thể kích hoạt hành động phía sau, hãy ghi nhận hệ thống tiêu thụ và kiểm soát tương ứng. Validation cú pháp hoặc regex định dạng URL không đủ để ngăn SSRF.

## 10. Authorization phải gắn với tài nguyên và hành động

Schema validation trả lời “dữ liệu có đúng cấu trúc không”; authorization trả lời “caller có quyền thực hiện hành động này trên tài nguyên này không”. Hai bước không thay thế nhau.

Ví dụ request:

```json
{
  "accountId": "acct_9002",
  "ownerId": "user_77",
  "role": "admin",
  "displayName": "Lan"
}
```

Nếu người dùng chỉ được phép đổi `displayName` của chính họ, server nên lấy account/user identity từ session hoặc access token đã xác minh, kiểm tra quyền trên tài nguyên, rồi chỉ cập nhật field được cho phép. Không tin `ownerId` hoặc `role` trong body để xác định quyền.

Các câu hỏi cần kiểm tra:

- Caller đã được xác thực chưa và danh tính được lấy từ đâu?
- Caller có quyền với đúng tenant, account hoặc object này không?
- Field nào do caller kiểm soát và field nào chỉ server được sửa?
- Có kiểm tra trạng thái hiện tại trước khi chuyển trạng thái không?
- Một ID hợp lệ nhưng thuộc người dùng khác có bị từ chối không?
- Có thể sửa giá, số dư, trạng thái thanh toán hoặc quyền bằng cách thay field trong JSON không?
- Quyền có được kiểm tra lại trong worker khi message được xử lý bất đồng bộ không?

Không dùng ID khó đoán thay cho authorization. UUID hoặc ID ngẫu nhiên vẫn có thể bị lộ, chia sẻ hoặc đoán được trong một số bối cảnh; server luôn phải kiểm tra quyền trên tài nguyên.

## 11. JSON Patch, Merge Patch và cập nhật một phần

API cập nhật một phần thường dùng `PATCH`. Hai định dạng phổ biến có semantics khác nhau:

- **JSON Patch** (`application/json-patch+json`) biểu diễn một danh sách operation như `add`, `remove`, `replace`, `move`, `copy` và `test` trên đường dẫn JSON Pointer.
- **JSON Merge Patch** (`application/merge-patch+json`) biểu diễn object thay đổi; member có giá trị `null` thường mang ý nghĩa xóa member tương ứng.

Vì patch có thể thay đổi nhiều trường và đường dẫn, nó cần kiểm soát chặt:

- Allowlist operation và path được phép.
- Từ chối thay đổi field server-managed như owner, role, tenant, balance hoặc trạng thái phê duyệt nếu caller không có quyền đặc biệt.
- Kiểm tra quyền trên cả object gốc và từng path/field bị thay đổi.
- Giới hạn số operation, độ dài path, kích thước patch và độ sâu.
- Xác định rõ semantics của `null`, field bị bỏ qua và array replacement.
- Xử lý `test` và kiểm soát cạnh tranh để tránh ghi đè cập nhật mới hơn.
- Áp dụng transaction hoặc optimistic concurrency khi nhiều client có thể cập nhật cùng tài nguyên.

Không áp dụng patch tùy ý trực tiếp lên object domain hoặc ORM entity. Hãy chuyển patch thành các thay đổi được phép, kiểm tra quyền và quy tắc nghiệp vụ trước khi lưu.

## 12. Xử lý lỗi và phản hồi an toàn

Khi JSON không hợp lệ hoặc không đáp ứng schema, trả lỗi có cấu trúc, nhất quán và không tiết lộ chi tiết nội bộ. Có thể cung cấp tên field và loại lỗi đủ để client sửa request, nhưng tránh trả stack trace, đường dẫn hệ thống, tên bảng, câu truy vấn, secret hoặc dữ liệu của người khác.

Một phản hồi minh họa:

```json
{
  "error": {
    "code": "VALIDATION_FAILED",
    "message": "Request không đáp ứng cấu trúc được yêu cầu.",
    "details": [
      {"field": "items[0].quantity", "reason": "must_be_integer"}
    ],
    "requestId": "req_example_01"
  }
}
```

Thông tin lỗi cần phù hợp với mức công khai của API. Với lỗi xác thực hoặc phân quyền, không tiết lộ sự tồn tại của tài nguyên nhạy cảm nếu chính sách yêu cầu phản hồi chung. Ghi chi tiết kỹ thuật ở log nội bộ đã kiểm soát, gắn request ID để điều tra.

Phân biệt các nhóm lỗi ở mức hợp đồng:

- Cú pháp JSON không hợp lệ.
- Media type hoặc encoding không được hỗ trợ.
- Kích thước hoặc cấu trúc vượt giới hạn.
- Schema/type validation thất bại.
- Caller chưa xác thực hoặc không có quyền.
- Dữ liệu hợp lệ về cấu trúc nhưng vi phạm quy tắc nghiệp vụ.
- Lỗi tạm thời ở hệ thống phụ thuộc.

Không dùng thông báo lỗi khác nhau để vô tình tiết lộ dữ liệu nhạy cảm hoặc cho phép dò schema nội bộ. Tuy nhiên, phản hồi cần đủ rõ để client hợp lệ có thể sửa lỗi mà không cần biết chi tiết triển khai.

## 13. Logging và giám sát JSON input

Log giúp phát hiện request bất thường, schema drift và tấn công. Tuy nhiên, JSON body có thể chứa mật khẩu, access token, API key, thông tin cá nhân, dữ liệu thanh toán hoặc nội dung riêng tư. Ghi toàn bộ body mặc định có thể tạo một kho dữ liệu nhạy cảm mới.

Nên ghi ở mức metadata cần thiết:

- Request ID, endpoint, method, content type và thời điểm.
- Caller/client ID đã xác thực ở dạng phù hợp.
- Kích thước body, độ sâu, số field hoặc số phần tử nếu cần.
- Schema version và kết quả validation.
- Mã lỗi, field path đã chuẩn hóa và loại lỗi.
- Kết quả authorization và loại hành động, không ghi dữ liệu bí mật.
- Tín hiệu rate limit, parse time, queue latency và downstream error.
- Phiên bản parser/schema và thay đổi cấu hình liên quan.

Không ghi mặc định mật khẩu, token, cookie, API key, secret, dữ liệu cá nhân nhạy cảm hoặc toàn bộ payload. Nếu cần giữ một phần body để điều tra, hãy redaction theo schema, mã hóa, giới hạn quyền truy cập, đặt retention và kiểm soát xuất dữ liệu. Không chỉ redaction ở ứng dụng; kiểm tra gateway, WAF, APM, distributed tracing, crash report và công cụ replay request.

Các tín hiệu nên theo dõi:

- Tăng đột biến JSON parse error hoặc schema validation failure.
- Nhiều field lạ, duplicate keys hoặc kiểu dữ liệu bất thường.
- Payload vượt giới hạn byte, depth, array length hoặc parse time.
- Tỷ lệ request bị từ chối do authorization tăng.
- Một client gửi field nhạy cảm không thuộc hợp đồng.
- Một endpoint bắt đầu nhận schema version hoặc content type mới.
- Tăng request làm phát sinh downstream query, URL fetch hoặc queue task bất thường.

Một request lỗi không nhất thiết là tấn công; có thể là client cũ hoặc lỗi triển khai. Kết hợp tần suất, danh tính, nguồn và tác động để ưu tiên điều tra.

## 14. Quy trình review JSON input có kiểm soát

Một đợt review có thể triển khai theo các bước sau:

1. **Chốt phạm vi:** xác định API, webhook, queue consumer, file import và môi trường được phép rà soát.
2. **Thu thập hợp đồng:** lấy OpenAPI, JSON Schema, DTO, parser config và tài liệu versioning từ nguồn chính thức.
3. **Vẽ luồng dữ liệu:** xác định parser, validator, authorization, domain service, database, queue và hệ thống ngoài được gọi.
4. **Kiểm tra parser:** xác minh thư viện, phiên bản, UTF-8, duplicate-key behavior, number handling và giới hạn tài nguyên.
5. **Kiểm tra schema:** field bắt buộc, kiểu, range, length, enum, nested depth, array count và unknown field policy.
6. **Kiểm tra quyền:** thử các trường server-managed, ID của tenant khác, field nhạy cảm và patch path ngoài allowlist trong môi trường được phép.
7. **Kiểm tra downstream:** xác minh parameterized query, output encoding, path/URL allowlist và xử lý object an toàn.
8. **Kiểm tra lỗi và telemetry:** xác nhận response không lộ nội bộ, log không chứa secret và cảnh báo có thể nhận biết hành vi bất thường.
9. **Ưu tiên và khắc phục:** gắn phát hiện với tài sản, owner, tác động, bằng chứng và thời hạn xử lý.
10. **Xác minh lại:** kiểm tra cả request hợp lệ lẫn request bị từ chối sau khi cập nhật schema hoặc code.

Chỉ thực hiện active testing trên endpoint và dữ liệu thuộc phạm vi đã được cho phép. Dùng tài khoản thử nghiệm, payload không chứa dữ liệu thật và giới hạn tốc độ. Không gửi payload làm thay đổi dữ liệu production nếu chưa có phê duyệt và phương án khôi phục.

## 15. Ví dụ: endpoint cập nhật hồ sơ người dùng

Một API nhận request:

```json
{
  "displayName": "Mai Anh",
  "email": "mai@example.test",
  "role": "admin",
  "tenantId": "tenant-02",
  "isVerified": true
}
```

Endpoint được thiết kế để người dùng cập nhật tên hiển thị. Nếu controller bind toàn bộ JSON vào đối tượng User, các field `role`, `tenantId` và `isVerified` có thể tạo lỗ hổng mass assignment. Nếu email có thể thay đổi, thao tác đó còn cần quy trình xác minh riêng. Nếu `tenantId` được tin từ body, người dùng có thể tìm cách ghi vào tenant khác.

Thiết kế an toàn hơn:

- Schema của endpoint chỉ cho phép `displayName` (và các field thực sự thuộc chức năng này).
- Server lấy user ID và tenant ID từ danh tính đã xác thực.
- Server kiểm tra caller có quyền cập nhật hồ sơ tương ứng.
- Backend tạo DTO cập nhật chỉ chứa field được phép và áp dụng giới hạn độ dài/ký tự.
- Các field `role`, `tenantId`, `isVerified` được quản lý qua workflow riêng có quyền cao hơn.
- Nếu email được cập nhật ở endpoint khác, hệ thống đặt trạng thái chờ xác minh và không dùng email mới làm kênh khôi phục trước khi xác minh.
- Log ghi request ID, caller ID, field đã thay đổi và kết quả; không ghi dữ liệu nhạy cảm không cần thiết.

Ví dụ này cho thấy một request JSON có thể hợp lệ về cú pháp và schema tổng quát nhưng vẫn không được phép thực hiện mọi thay đổi. Hợp đồng cần gắn với mục đích của từng endpoint, không phải một schema User lớn dùng chung cho mọi thao tác.

## 16. Checklist kiểm thử

Thực hiện trên môi trường thử nghiệm và endpoint thuộc phạm vi:

| Trường hợp | Kết quả mong đợi |
|---|---|
| JSON hợp lệ theo schema | Được tiếp nhận nếu caller có quyền và dữ liệu hợp lệ về nghiệp vụ |
| JSON sai cú pháp hoặc encoding | Bị từ chối trước khi xử lý nghiệp vụ |
| Content-Type không được hỗ trợ | Bị từ chối theo hợp đồng |
| Field sai kiểu hoặc ngoài range | Schema validation thất bại |
| Field server-managed được gửi thêm | Bị từ chối hoặc bỏ qua theo chính sách rõ ràng; không thay đổi quyền/tài nguyên |
| Duplicate object key | Bị từ chối hoặc xử lý nhất quán theo parser policy đã công bố |
| Số nguyên vượt độ chính xác an toàn của runtime | Không bị làm tròn âm thầm; được xử lý theo kiểu dữ liệu quy định |
| Body quá lớn hoặc cấu trúc quá sâu | Bị giới hạn trước khi gây cạn tài nguyên |
| Array/string vượt giới hạn | Bị từ chối có kiểm soát |
| `null`, field thiếu, `false`, `0` và chuỗi rỗng | Có semantics đúng theo hợp đồng |
| `__proto__` hoặc key đặc biệt trong object | Không gây thay đổi prototype hoặc quyền ngoài dự kiến |
| ID thuộc tenant khác | Authorization từ chối |
| Giá trị JSON được dùng trong SQL/HTML/path/URL | Được xử lý bằng cơ chế an toàn theo ngữ cảnh |
| JSON Patch path ngoài allowlist | Bị từ chối |
| Log và trace | Không chứa secret hoặc payload nhạy cảm ngoài chính sách |

Lưu lại request mẫu đã loại bỏ dữ liệu nhạy cảm, schema version, endpoint, thời điểm và kết quả. Kiểm tra cả trường hợp hợp lệ để bảo đảm biện pháp bảo vệ không làm hỏng chức năng cần thiết.

## 17. Sai lầm thường gặp

- **Coi JSON parse thành công là dữ liệu an toàn:** parser chỉ xác nhận cú pháp.
- **Dùng eval để đọc JSON:** biến dữ liệu thành mã có thể thực thi.
- **Chỉ kiểm tra Content-Type:** header không chứng minh body đúng định dạng.
- **Không có schema hoặc schema quá rộng:** ứng dụng nhận field và kiểu không được dự kiến.
- **Bind toàn bộ object vào model:** tạo nguy cơ mass assignment và sửa field server-managed.
- **Dùng truthy/falsy để kiểm tra field:** nhầm lẫn `false`, `0`, `null`, chuỗi rỗng và field bị thiếu.
- **Bỏ qua duplicate keys:** gateway và ứng dụng có thể hiểu cùng request theo cách khác nhau.
- **Không xử lý số lớn chính xác:** ID hoặc giá trị tiền có thể bị làm tròn.
- **Chỉ giới hạn byte body:** vẫn có thể bị payload sâu hoặc nhiều node làm cạn tài nguyên.
- **Merge object không tin cậy:** có thể tạo prototype pollution trong một số thư viện/cách sử dụng.
- **Tin schema thay cho authorization:** dữ liệu đúng kiểu vẫn có thể thuộc tài nguyên của người khác.
- **Nối dữ liệu vào query, command, HTML hoặc URL:** tạo injection ở hệ thống phía sau.
- **Ghi toàn bộ body vào log:** tạo nơi lưu token, mật khẩu và dữ liệu cá nhân.
- **Chỉ kiểm tra API đồng bộ:** bỏ qua queue consumer và message nội bộ có thể nhận dữ liệu từ nguồn bên ngoài.

## 18. Tự kiểm tra

1. Vì sao JSON hợp lệ về cú pháp vẫn có thể dẫn đến lỗi bảo mật hoặc vi phạm quy tắc nghiệp vụ?
2. Schema validation và authorization trả lời hai câu hỏi khác nhau như thế nào?
3. Mass assignment xảy ra khi nào và vì sao DTO/allowlist field giúp giảm rủi ro?
4. Duplicate keys và số nguyên lớn có thể tạo khác biệt giữa các parser hoặc runtime ra sao?
5. Vì sao giới hạn kích thước body cần đi cùng giới hạn depth, node count và array length?
6. Prototype pollution phụ thuộc vào bước xử lý object nào sau khi parse JSON?
7. Một trường `callbackUrl` trong JSON có thể tạo rủi ro SSRF như thế nào?
8. Khi review một endpoint PATCH, cần xác minh những gì về path, field, `null`, quyền và tính cạnh tranh cập nhật?

Khi trả lời được các câu hỏi này, bạn có thể kiểm kê các điểm nhận JSON, mô tả đường đi dữ liệu, xác minh cú pháp và schema, xử lý các trường hợp mơ hồ, giới hạn tài nguyên và bảo vệ những hệ thống tiêu thụ dữ liệu. JSON input an toàn cần kết hợp parser phù hợp, validation rõ ràng, authorization theo tài nguyên, xử lý downstream an toàn và giám sát có kiểm soát để giảm bề mặt tấn công của ứng dụng và API.
