# Schema validation cho request và response

Trong module SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, schema validation xác định dữ liệu API có đúng cấu trúc, kiểu và giới hạn mà endpoint công bố hay không. Request schema giúp chặn payload sai hình dạng, trường thừa, kiểu dữ liệu bất ngờ và giá trị vượt giới hạn trước khi dữ liệu đi sâu vào domain. Response schema giúp bảo đảm server chỉ phát ra representation đúng hợp đồng, không vô tình trả thêm field nội bộ hoặc làm lệch kiểu dữ liệu mà client dựa vào.

Schema validation là một lớp kiểm soát ở ranh giới API. Nó không thay authentication, authorization, domain validation, canonicalization, output encoding hay kiểm tra nội dung file. Một request có thể hợp lệ theo JSON Schema nhưng vẫn không được phép thực hiện; một response có thể đúng schema nhưng vẫn chứa dữ liệu bí mật hoặc unsafe string nếu thiết kế schema và projection sai.

Bài học này hướng dẫn xây schema cho cả request và response, xác định thứ tự parse/canonicalize/validate, xử lý field tùy chọn và PATCH, kiểm soát object properties, giới hạn tài nguyên, tạo lỗi validation an toàn, xác thực response trước khi gửi và kiểm thử contract qua các phiên bản API.

## 1. Schema validation giải quyết điều gì

Schema mô tả hình dạng dữ liệu được phép tại một boundary. Với JSON API, schema thường quy định:

- Kiểu gốc: object, array, string, number, integer, boolean hoặc null.
- Các field bắt buộc và field tùy chọn.
- Kiểu và schema lồng nhau của từng field.
- Giới hạn độ dài chuỗi, số phần tử, giá trị nhỏ nhất/lớn nhất.
- Tập giá trị enum hoặc pattern được phép.
- Chính sách với property không được khai báo.
- Cấu trúc dữ liệu con, union/discriminator và tham chiếu schema.
- Các ràng buộc định dạng được validator hỗ trợ.

Ví dụ, endpoint tạo hồ sơ có thể nhận object với displayName, email và bio. Schema có thể yêu cầu displayName là string có độ dài giới hạn, email là string theo format đã cấu hình, bio là string tùy chọn và cấm mọi property khác.

Schema giúp server từ chối payload như displayName là array, email là boolean, object lồng quá sâu hoặc field isAdmin ngoài hợp đồng. Nhờ đó, code xử lý nghiệp vụ không phải đoán kiểu dữ liệu và giảm nguy cơ mass assignment.

Schema không chứng minh dữ liệu là đúng về mặt nghiệp vụ. Một email đúng cú pháp vẫn có thể chưa được xác minh; một accountId đúng định dạng vẫn có thể thuộc tenant khác; một quantity trong giới hạn vẫn có thể vượt quota của người gọi. Những điều này cần domain rule và authorization riêng.

## 2. Phân biệt các lớp kiểm soát ở API boundary

Một request thường đi qua nhiều lớp. Mỗi lớp có mục đích riêng:

| Lớp | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Transport parsing | Bytes có tạo thành request hợp lệ không? | HTTP framing, multipart boundary, JSON syntax |
| Schema validation | Dữ liệu có đúng cấu trúc và kiểu API không? | quantity là integer trong khoảng cho phép |
| Canonicalization | Các biểu diễn tương đương được đưa về dạng chuẩn nào? | Parse URL, normalize Unicode theo field policy |
| Domain validation | Giá trị có hợp lệ trong nghiệp vụ hiện tại không? | Ngày kết thúc sau ngày bắt đầu |
| Authentication | Ai đang gọi? | Session hoặc access token hợp lệ |
| Authorization | Actor có quyền thực hiện thao tác trên resource này không? | User chỉ sửa hồ sơ thuộc tenant của mình |
| Output encoding/serialization | Dữ liệu được biểu diễn an toàn ở sink đích chưa? | JSON serializer, HTML auto-escaping |

Không gộp các lớp thành một hàm validate chung mà không phân biệt kết quả. Ví dụ, schema validation nên báo lỗi INVALID_TYPE; domain layer có thể báo lỗi INSUFFICIENT_QUOTA; authorization có thể báo FORBIDDEN. Mỗi loại có semantics, status và cách hiển thị khác nhau.

Một schema đúng chỉ xác nhận hình dạng. Không dùng việc request pass schema làm bằng chứng rằng người dùng được quyền cập nhật mọi field trong payload.

## 3. Thiết kế schema từ hợp đồng endpoint

Bắt đầu bằng việc mô tả request/response của từng operation, thay vì lấy object persistence hoặc ORM entity làm API contract.

Với mỗi endpoint, ghi rõ:

- HTTP method và route.
- Request media type được hỗ trợ.
- Path parameter, query parameter, header và cookie nào được dùng.
- Request body schema.
- Response status và schema tương ứng.
- Field bắt buộc, tùy chọn, nullable và read-only.
- Giới hạn kích thước, độ dài, số phần tử và độ sâu.
- Các field nhạy cảm không được nhận hoặc không được trả.
- Quy tắc tương thích khi thêm/bỏ field trong phiên bản API.

Một endpoint thường có nhiều schema chứ không chỉ một: CreateProfileRequest, UpdateProfileRequest, ProfileResponse, ValidationProblemResponse và có thể ProfileListResponse. Tách schema theo operation giúp tránh việc một schema rộng cho phép field chỉ hợp lệ ở một luồng được dùng nhầm ở luồng khác.

Không tái sử dụng schema database cho API. Database có thể có field tenantId, ownerId, role, isAdmin, storageKey, passwordHash, createdAt hoặc internal status; những field này không nên tự động xuất hiện trong request/response chỉ vì entity có chúng.

## 4. Kiểm tra mọi phần của request

Request không chỉ có JSON body. Tùy endpoint, cần xác thực từng thành phần:

| Thành phần | Kiểu đầu vào thường gặp | Kiểm soát |
|---|---|---|
| Path parameter | Chuỗi trong route | Parse theo ID/slug format, giới hạn độ dài |
| Query parameter | Chuỗi hoặc nhiều giá trị | Schema theo cardinality, parse số/ngày rõ ràng |
| Header | Chuỗi do client gửi | Allowlist header được dùng, giới hạn độ dài và cú pháp |
| Cookie | Chuỗi hoặc token | Parser riêng, xác thực chữ ký/session |
| JSON body | Object/array/primitive | Parse JSON rồi validate schema |
| Form body | Field string, file part | Schema form và file pipeline riêng |
| Multipart metadata | Field text và file | Giới hạn số part, size, tên field và nội dung file |

Path parameter và query parameter thường đến dưới dạng string, ngay cả khi nghiệp vụ mong đợi integer hoặc boolean. Đừng dựa vào implicit coercion của validator. Hãy parse theo contract, từ chối chuỗi mơ hồ như 12abc, số ngoài range hoặc giá trị lặp nếu endpoint chỉ nhận một giá trị.

Ví dụ, query ?page=2&page=9 có thể được parser biểu diễn thành array, lấy giá trị đầu hoặc cuối tùy framework. Hợp đồng phải quy định cardinality và server phải thực thi thống nhất; không để proxy, router và application hiểu khác nhau.

## 5. Parse JSON trước, validate schema sau

Schema validator làm việc trên giá trị đã được parser tạo ra, không thay parser xử lý bytes. Pipeline cơ bản:

1. Kiểm tra method, route, Content-Type và giới hạn request body.
2. Giải mã transport đúng một lần theo charset/protocol được hỗ trợ.
3. Parse JSON bằng parser chuẩn; từ chối JSON malformed.
4. Nếu cần, dùng parser có khả năng phát hiện duplicate object keys và từ chối chúng.
5. Canonicalize field theo quy tắc đã công bố.
6. Validate schema trên representation được quy định.
7. Chạy domain validation và authorization.
8. Chuyển dữ liệu sang command/DTO có kiểu để xử lý nghiệp vụ.

JSON parser thông thường có thể chấp nhận object chứa tên property trùng và chỉ giữ một giá trị theo quy tắc triển khai. JSON Schema chạy sau parse thường không còn thấy được key trùng. Với các field nhạy cảm như role, amount, signature metadata hoặc policy flag, cân nhắc parser nghiêm ngặt từ chối duplicate member names để tránh các thành phần trong hệ thống hiểu khác nhau.

Không parse JSON bằng regex hoặc tự tách dấu phẩy/dấu ngoặc. Parser phải xử lý escape, Unicode, number và nested structure theo JSON grammar.

## 6. Kiểm soát Content-Type và kích thước trước khi parse

Trước khi đọc toàn bộ body, kiểm tra media type được endpoint hỗ trợ. Nếu endpoint chỉ nhận JSON, không âm thầm parse XML, text hoặc multipart như JSON. Trả status phù hợp theo API contract khi media type không được hỗ trợ.

Giới hạn phải được áp dụng trước và trong quá trình parse:

- Tổng kích thước body sau giải nén.
- Kích thước từng field và string.
- Độ sâu object/array lồng nhau.
- Số phần tử trong array.
- Số property trong object.
- Số part trong multipart.
- Thời gian parse và xử lý.
- Số lượng request theo actor/IP/quota phù hợp.

Giới hạn ở reverse proxy là hữu ích nhưng không thay giới hạn trong application server; request có thể đến qua nhiều ingress path hoặc internal call. Với compressed body, phải kiểm soát kích thước sau giải nén để tránh compression bomb. Không cho phép payload rất lớn chỉ vì schema có thể kiểm tra được.

Schema nên dùng maxLength, maxItems, maxProperties, minimum, maximum và các giới hạn phù hợp. Tuy vậy, application vẫn cần giới hạn bytes và tài nguyên ở transport/parser layer vì validator chỉ chạy sau khi dữ liệu đã được đọc và parse.

## 7. Object schema và property không được khai báo

Một trong những quyết định quan trọng là xử lý property lạ. Với request object, có ba cách thường gặp:

1. **Reject unknown properties:** trả validation error nếu client gửi field ngoài schema.
2. **Ignore unknown properties:** bỏ qua field lạ nhưng không sử dụng.
3. **Strip unknown properties:** validator sửa object, xóa field lạ rồi tiếp tục.

Với các operation ghi dữ liệu hoặc có quyền nhạy cảm, reject thường giúp phát hiện client sai contract và giảm mass assignment. Ignore có thể phù hợp khi API cần khả năng tương thích hoặc forward compatibility, nhưng server phải bảo đảm field lạ không được chuyển xuống domain/persistence. Strip có thể tiện nhưng tạo side effect khó nhận biết; client có thể tưởng field đã được lưu dù thực tế bị xóa.

Không bật chế độ tự động xóa field hoặc tự động coercion mà không hiểu hệ quả. Nếu validator âm thầm đổi true thành 1, hoặc xóa isAdmin, caller có thể không nhận biết rằng dữ liệu đã bị biến đổi.

Ví dụ JSON Schema:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["displayName", "email"],
  "properties": {
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    },
    "email": {
      "type": "string",
      "maxLength": 254,
      "format": "email"
    },
    "bio": {
      "type": "string",
      "maxLength": 2000
    }
  }
}
```

Schema này không cho phép property ngoài ba field đã khai báo. additionalProperties: false cần được dùng có chủ đích; khi kết hợp $ref, allOf hoặc schema composition, hiểu rõ phạm vi đánh giá property. Với JSON Schema 2020-12, unevaluatedProperties: false có thể phù hợp hơn trong một số schema composition, nếu validator hỗ trợ đúng dialect.

Không để request schema nhận tenantId, ownerId, role, isAdmin, storageKey hoặc internal state chỉ vì response/persistence model có chúng. Server tự lấy tenant/owner từ authenticated context và chỉ cho phép field mà operation được quyền thay đổi.

## 8. Required, optional và nullable không giống nhau

Ba trạng thái này cần được phân biệt:

- **Required:** property phải có mặt.
- **Optional:** property có thể vắng mặt.
- **Nullable:** property có mặt nhưng giá trị có thể là null.

Trong JSON Schema, required xác định sự hiện diện của property; type xác định các giá trị được chấp nhận. Một field optional không tự động nullable.

Ví dụ:

```json
{
  "type": "object",
  "properties": {
    "nickname": {
      "type": ["string", "null"],
      "maxLength": 60
    },
    "bio": {
      "type": "string",
      "maxLength": 2000
    }
  },
  "additionalProperties": false
}
```

Với schema trên, cả nickname và bio đều optional vì không có trong required. Nếu nickname có mặt, nó có thể là string hoặc null; bio nếu có mặt phải là string. Nếu nghiệp vụ cần phân biệt “không gửi field” với “xóa field”, cần định nghĩa rõ semantics ở domain layer.

Điều này đặc biệt quan trọng với PATCH:

- Field vắng mặt: giữ giá trị hiện tại.
- Field có giá trị: cập nhật.
- Field là null: có thể xóa/clear nếu contract cho phép.
- Field rỗng: có thể là giá trị hợp lệ hoặc bị từ chối theo field policy.

Không dùng một schema update chung cho PUT và PATCH nếu semantics khác nhau. PUT thường mô tả representation đầy đủ của resource; PATCH mô tả thay đổi một phần theo media type/contract cụ thể. Validation cần phản ánh đúng semantics đó.

## 9. Kiểu dữ liệu và coercion

Schema cần định nghĩa type rõ. JSON có number nhưng không có kiểu date, decimal, UUID hoặc binary riêng. Các giá trị như ngày tháng, tiền, ID và thời điểm thường được biểu diễn thành string hoặc number theo contract.

Một số nguyên tắc:

- ID dạng UUID/ULID: string theo grammar cụ thể; parse thành type nội bộ sau khi validate.
- Timestamp: định nghĩa rõ ISO 8601, timezone và độ chính xác.
- Tiền: dùng integer đơn vị nhỏ nhất hoặc decimal representation có quy tắc; tránh binary floating point cho phép tính tài chính.
- Boolean: chỉ nhận JSON boolean nếu contract yêu cầu; không tự coi "false", "0" hoặc 0 là false.
- Integer: kiểm tra cả giới hạn an toàn của runtime và range nghiệp vụ.
- Enum: định nghĩa tập giá trị rõ, có kế hoạch versioning.
- Array: giới hạn số phần tử, quy định uniqueness và thứ tự nếu quan trọng.

Không bật coerceTypes hoặc cơ chế chuyển kiểu tự động một cách mặc định cho API nhạy cảm. Coercion có thể khiến "0", 0, false và chuỗi rỗng bị hiểu giống nhau ở một tầng nhưng khác ở tầng khác. Nếu query parameter cần parse số từ string, thực hiện một bước parse có chủ đích rồi validate kết quả và trả lỗi khi chuỗi không khớp hoàn toàn.

## 10. String constraints, Unicode và regex

String schema nên giới hạn cả độ dài và ngữ nghĩa. minLength/maxLength thường đếm theo cách validator định nghĩa (thường dựa trên Unicode code points trong JSON Schema), trong khi database, UI và ngôn ngữ runtime có thể đếm bytes, UTF-16 code units hoặc grapheme clusters. Nếu giới hạn có ý nghĩa sản phẩm, cần quy định đơn vị và kiểm thử với tiếng Việt có dấu, ký tự kết hợp, emoji và chuỗi nhiều code point.

Canonicalization cần được thiết kế theo từng field. Ví dụ, có thể chuẩn hóa Unicode NFC cho display name trước khi kiểm tra uniqueness, nhưng không nên tự động normalize mọi chuỗi, password, token, signature hoặc opaque identifier. Với identifier, normalization có thể thay đổi ý nghĩa hoặc làm hai giá trị khác nhau trở thành một.

Regex trong schema phải đơn giản và có giới hạn. Tránh biểu thức có backtracking phức tạp trên chuỗi dài vì có thể gây Regular Expression Denial of Service (ReDoS). Không dùng một regex khổng lồ để xác minh email, URL hoặc HTML; ưu tiên parser/thư viện chuyên dụng, giới hạn chiều dài trước, và áp dụng domain policy riêng.

format như email, date-time hoặc uri có thể chỉ là annotation tùy validator/dialect. Hãy kiểm tra validator có bật format assertion và cài plugin tương ứng hay không. Nếu ứng dụng yêu cầu format phải được thực thi, cấu hình rõ và có test chứng minh; không giả định khai báo format luôn tự động từ chối dữ liệu sai.

## 11. Array, nested object và schema composition

Với array, đặt giới hạn minItems, maxItems, schema của items và uniqueItems khi phù hợp. Với nested object, mỗi cấp cần có schema rõ và giới hạn độ sâu/kích thước tổng thể. Không cho client gửi object tùy ý rồi chuyển thẳng vào ORM.

Ví dụ:

```json
{
  "type": "object",
  "required": ["items"],
  "additionalProperties": false,
  "properties": {
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 50,
      "items": {
        "type": "object",
        "required": ["productId", "quantity"],
        "additionalProperties": false,
        "properties": {
          "productId": {
            "type": "string",
            "minLength": 1,
            "maxLength": 64
          },
          "quantity": {
            "type": "integer",
            "minimum": 1,
            "maximum": 100
          }
        }
      }
    }
  }
}
```

Schema composition (oneOf, anyOf, allOf, not, $ref) cần được thiết kế để tránh nhánh mơ hồ và chi phí validate quá cao. oneOf có thể yêu cầu validator kiểm tra nhiều nhánh để xác định đúng một nhánh; schema đệ quy hoặc nhiều nhánh lớn có thể tăng chi phí. Dùng discriminator hoặc field version/type rõ khi có thể.

Không lấy schema từ URL hoặc request do người dùng cung cấp rồi cho validator tự tải $ref từ mạng. Schema dùng để bảo vệ API phải là artifact được quản lý và triển khai cùng ứng dụng; $ref nên trỏ tới registry/local schema tin cậy. Nếu validator hỗ trợ remote reference, tắt network resolution hoặc giới hạn rõ nguồn, cache và quyền truy cập để tránh SSRF và thay đổi hợp đồng ngoài ý muốn.

## 12. Request schema không thay domain validation và authorization

Ví dụ schema chấp nhận:

```json
{
  "type": "object",
  "required": ["quantity", "productId"],
  "additionalProperties": false,
  "properties": {
    "productId": { "type": "string", "minLength": 1, "maxLength": 64 },
    "quantity": { "type": "integer", "minimum": 1, "maximum": 100 }
  }
}
```

Payload có productId là item-42 và quantity là 3 có thể pass schema. Nhưng server vẫn cần xác minh:

- Product tồn tại và đang được bán.
- Product thuộc catalog/tenant mà actor được phép sử dụng.
- Số lượng còn tồn kho.
- Actor có quyền tạo đơn hàng.
- Giá và discount được tính từ dữ liệu server, không tin giá client gửi.
- Quota, giới hạn giao dịch và trạng thái tài khoản được đáp ứng.

Không đưa price, ownerId, tenantId, approved, role hoặc isAdmin vào request model nếu client không có quyền đặt chúng. Ngay cả khi schema cho phép một field, domain command vẫn phải chỉ nhận các thuộc tính mà operation cần. Tách DTO request khỏi entity là một kiểm soát quan trọng chống mass assignment.

## 13. Canonicalization và validation theo thứ tự có chủ đích

Schema validation cần làm việc trên representation được định nghĩa. Với dữ liệu có nhiều cách biểu diễn, xác định rõ boundary nào decode, parser nào tạo giá trị và canonicalization nào được phép.

Một pipeline tham khảo:

1. Giới hạn bytes và xác nhận media type.
2. Decode transport đúng một lần; từ chối encoding sai hoặc mơ hồ.
3. Parse theo grammar chính thức (JSON, URL, form, multipart).
4. Từ chối duplicate key hoặc representation ambiguity nếu field/operation yêu cầu.
5. Canonicalize những field có policy rõ ràng.
6. Validate schema trên dạng canonical mà domain contract mong đợi.
7. Validate domain invariants và authorization.
8. Lưu dữ liệu theo domain representation, không lưu output-encoded form.

Không decode lặp để “làm sạch” %252e%252e thành .. sau khi một tầng đã validate. Không normalize password, secret hoặc token theo quy tắc không được giao thức cho phép. Với file path, schema có thể giới hạn filename là string và length; path safety vẫn cần storage key nội bộ và path policy riêng.

Nếu canonicalization làm thay đổi giá trị, cần xác định ứng dụng trả lại giá trị canonical nào cho client và audit như thế nào. Đừng để proxy, gateway và application canonicalize khác nhau, vì cùng một request có thể được hiểu theo hai cách.

## 14. Response schema cũng quan trọng như request schema

Request validation bảo vệ dữ liệu đi vào. Response validation bảo vệ hợp đồng dữ liệu đi ra và giúp phát hiện lỗi trong server.

Response schema có thể kiểm tra:

- Field bắt buộc có mặt.
- Kiểu dữ liệu và enum đúng.
- Không trả field ngoài contract.
- Không trả null khi client mong đợi giá trị không-null.
- Nested object và array có cấu trúc đúng.
- Pagination, metadata và error envelope nhất quán.
- Field đã được redacted/projection theo public DTO.
- Response version tương thích với client.

Ví dụ response schema:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["id", "displayName", "createdAt"],
  "additionalProperties": false,
  "properties": {
    "id": {
      "type": "string",
      "minLength": 1,
      "maxLength": 64
    },
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    },
    "createdAt": {
      "type": "string",
      "format": "date-time"
    }
  }
}
```

Response schema có thể phát hiện việc controller vô tình trả passwordHash, internalNotes, storageKey hoặc field debug nếu additionalProperties bị cấm. Tuy nhiên, schema không thay thế projection: hãy tạo response DTO chỉ chứa field công khai trước khi serialize. Nếu lấy entity rộng rồi xóa một số field bằng blacklist, field mới thêm vào có thể bị lộ mà không ai nhớ cập nhật blacklist.

## 15. Response validation không phải output encoding hay authorization

Một response đúng schema vẫn có thể không an toàn hoặc không được phép:

- displayName là string hợp lệ nhưng có thể chứa HTML markup; khi render trong browser, client cần text API/template auto-escaping.
- downloadUrl đúng format URI nhưng có thể trỏ tới host không được phép.
- accountId đúng pattern nhưng response có thể tiết lộ account thuộc user khác.
- message đúng kiểu string nhưng có thể chứa exception detail hoặc secret.
- htmlContent có kiểu string nhưng không có nghĩa là sanitized HTML.

Schema kiểm tra shape và constraint. Output encoding/serialization xử lý cách dữ liệu được biểu diễn tại sink. Authorization quyết định actor có được nhìn thấy dữ liệu hay không. Data minimization quyết định field nào cần có trong response. Không gộp bốn câu hỏi này.

Với response HTML, dùng template auto-escaping và encoder đúng context. Với JSON, dùng JSON serializer; frontend không được đưa field vào innerHTML. Với URL, parse và enforce destination policy nếu URL có thể dẫn tới navigation hoặc server-side fetch. Với log, dùng structured logging và redact secret.

## 16. Response projection và DTO allowlist

Tạo response DTO bằng cách chọn rõ các field công khai:

```typescript
type ProfileResponse = {
  id: string;
  displayName: string;
  createdAt: string;
};

function toProfileResponse(profile: ProfileEntity): ProfileResponse {
  return {
    id: profile.publicId,
    displayName: profile.displayName,
    createdAt: profile.createdAt.toISOString()
  };
}
```

Sau projection, validate DTO bằng response schema trước khi serialize trong môi trường phù hợp. Không serialize trực tiếp ORM entity, object domain hoặc object request. DTO allowlist giúp reviewer nhìn thấy chính xác dữ liệu sẽ rời khỏi service.

Với collection, mỗi item cần qua cùng projection; pagination metadata cũng có schema. Với error response, dùng error DTO riêng và không đưa internal cause vào object. Với streaming/large response, có thể validate từng record/chunk hoặc validate contract ở integration tests tùy đặc tính stream; không buffer toàn bộ dữ liệu lớn chỉ để validate nếu điều đó tạo nguy cơ cạn bộ nhớ.

## 17. Ví dụ triển khai với JSON Schema và Ajv

Ví dụ TypeScript dưới đây minh họa cách cấu hình validator nghiêm ngặt và tách request validation khỏi domain logic. Cú pháp có thể thay đổi theo phiên bản Ajv và dialect đang dùng; cần pin version và test cấu hình trong dự án.

```typescript
import Ajv2020 from "ajv/dist/2020";
import addFormats from "ajv-formats";

const ajv = new Ajv2020({
  strict: true,
  allErrors: false,
  coerceTypes: false,
  removeAdditional: false,
  useDefaults: false
});

addFormats(ajv);

const createProfileSchema = {
  $schema: "https://json-schema.org/draft/2020-12/schema",
  type: "object",
  required: ["displayName", "email"],
  additionalProperties: false,
  properties: {
    displayName: {
      type: "string",
      minLength: 1,
      maxLength: 80
    },
    email: {
      type: "string",
      maxLength: 254,
      format: "email"
    },
    bio: {
      type: "string",
      maxLength: 2000
    }
  }
};

const validateCreateProfile = ajv.compile(createProfileSchema);

function parseCreateProfile(body: unknown) {
  if (!validateCreateProfile(body)) {
    return {
      ok: false,
      code: "VALIDATION_FAILED",
      errors: (validateCreateProfile.errors ?? []).map((error) => ({
        path: error.instancePath,
        code: error.keyword
      }))
    };
  }

  return { ok: true, value: body };
}
```

Điểm cần lưu ý:

- Body có kiểu unknown cho tới khi schema pass; không ép kiểu trước rồi tin kết quả.
- coerceTypes: false tránh validator tự chuyển kiểu.
- removeAdditional: false tránh âm thầm sửa payload.
- useDefaults: false tránh validator tự chèn giá trị mặc định ngoài ý muốn.
- allErrors: false giới hạn công việc tìm lỗi đầu tiên; nếu cần trả nhiều lỗi, giới hạn số lỗi và body size.
- addFormats cấu hình các format cần dùng; format assertion vẫn cần test.
- Không trả nguyên validator message/params nếu chúng chứa dữ liệu input; map thành public code/path đã kiểm soát.
- Trong TypeScript, cần dùng type guard hoặc schema-to-type integration đã kiểm chứng để thu hẹp kiểu sau validation; việc compiler tin body có type không tự xảy ra chỉ vì validator trả true.

Trong production, compile schema một lần khi khởi động hoặc khi module được nạp, không compile lại cho từng request. Schema là artifact tĩnh do ứng dụng quản lý, không lấy từ client.

## 18. Xử lý lỗi validation an toàn

Validation error cần đủ hữu ích để client sửa request, nhưng không phản chiếu dữ liệu nhạy cảm hoặc lộ cấu trúc nội bộ.

Một error response có thể gồm:

```json
{
  "code": "VALIDATION_FAILED",
  "message": "Request chứa trường chưa hợp lệ.",
  "errors": [
    {
      "field": "displayName",
      "code": "TOO_LONG"
    }
  ],
  "correlationId": "req-7f31"
}
```

Nguyên tắc:

- field chỉ được lấy từ schema/path mapping server-side, không echo raw property path vô hạn.
- code là tập mã ổn định do API định nghĩa.
- message là thông điệp công khai, không chứa exception hoặc giá trị sai nguyên văn.
- Giới hạn số lỗi trả về, độ dài message và tổng response size.
- Không trả raw input, token, password, cookie hoặc secret.
- Không trả schema nội bộ đầy đủ nếu schema chứa tên field/logic không công khai.
- Dùng status code theo contract; thường là 400 hoặc 422 cho payload hợp lệ về transport nhưng sai schema.
- Response error cũng phải được serialize bằng JSON serializer và validate theo error schema nếu có.

Không để validator exception rơi thẳng ra default debug page. Lỗi schema do developer cấu hình sai khác với lỗi input của client: schema compile failure là lỗi triển khai/server và cần cảnh báo nội bộ, không trả cho client như validation error.

## 19. Versioning và tương thích schema

Schema là một phần của API contract và cần versioning. Thay đổi schema có thể ảnh hưởng client theo hai hướng:

**Request schema:**
- Thêm required field có thể phá client cũ.
- Siết maxLength hoặc enum có thể từ chối request trước đây được chấp nhận.
- Bắt đầu reject unknown properties có thể ảnh hưởng client gửi field mở rộng.
- Đổi nullable/optional semantics có thể thay đổi hành vi PATCH.
- Đổi coercion/canonicalization có thể khiến dữ liệu cũ bị từ chối.

**Response schema:**
- Xóa hoặc đổi tên field có thể phá client.
- Thay string thành number hoặc nullable thành non-null có thể gây lỗi parse.
- Thêm field thường tương thích với client tolerant, nhưng client strict có thể từ chối.
- Siết enum có thể khiến client không hiểu giá trị mới.
- Bỏ field nội bộ đang vô tình được dùng bởi client có thể cần migration.

Không tự động coi mọi thay đổi schema là backward-compatible. Dùng API versioning, changelog và contract tests. Nếu cần thêm field response, cân nhắc client có bỏ qua unknown properties hay không. Nếu cần request strict, công bố policy và version để client không bị bất ngờ.

Không sửa schema cũ tại chỗ nếu API version cũ vẫn được phục vụ và contract cần giữ ổn định. Lưu schema versioned cùng mã nguồn hoặc artifact release; migration phải có kiểm thử consumer.

## 20. OpenAPI và JSON Schema

OpenAPI giúp mô tả contract endpoint: parameters, requestBody, responses, media types, status codes, schema và security requirements. JSON Schema mô tả cấu trúc dữ liệu. Hai chuẩn có quan hệ nhưng không phải mọi version OpenAPI đều hỗ trợ cùng dialect/keyword.

- OpenAPI 3.1 dựa trên JSON Schema 2020-12 với quy tắc tích hợp riêng.
- OpenAPI 3.0 dùng một subset/schema model khác; không giả định mọi keyword JSON Schema 2020-12 đều hợp lệ.
- format có thể được xử lý như annotation hoặc assertion tùy tooling.
- readOnly/writeOnly giúp mô tả hướng sử dụng nhưng không thay server-side request/response validation.
- Security scheme trong OpenAPI mô tả authentication contract, không tự thực thi authorization.
- Generated client/server code vẫn cần runtime validation tại trust boundary; type compile-time không kiểm tra bytes nhận từ mạng.

Giữ schema và API documentation đồng bộ. Có thể sinh OpenAPI từ schema hoặc sinh validator từ contract, nhưng tránh hai nguồn sự thật được chỉnh sửa độc lập. CI nên phát hiện drift giữa route implementation, schema và tài liệu.

## 21. Upstream response cũng là input không tin cậy

Service gọi service khác không có nghĩa response nhận được là đáng tin. Upstream có thể lỗi, bị compromise, thay version hoặc trả dữ liệu sai contract.

Khi nhận response từ dependency:

1. Xác thực TLS/service identity và endpoint theo cấu hình.
2. Giới hạn response bytes, timeout và decompression.
3. Kiểm tra Content-Type.
4. Parse theo format được hỗ trợ.
5. Validate bằng schema của dependency version đang dùng.
6. Kiểm tra domain invariants và authorization context.
7. Chỉ truyền tiếp field cần thiết qua DTO của service hiện tại.
8. Xử lý lỗi upstream theo public error contract, không chuyển nguyên body/stack trace cho client.

Không dùng response từ upstream để tạo HTML, SQL, command hoặc URL mà không xử lý context. Schema pass chỉ chứng minh cấu trúc theo contract; field redirectUrl vẫn cần URL policy, html vẫn cần sanitizer nếu được phép render, và userId vẫn cần authorization.

## 22. Kiểm thử request và response schema

Bộ test cần kiểm tra cả trường hợp hợp lệ, sai schema, ranh giới và hành vi ngoài ý muốn.

### Request tests

- Payload hợp lệ đúng schema được chấp nhận.
- Thiếu required field bị từ chối.
- Sai type như array thay string hoặc string thay integer bị từ chối.
- Property không khai báo bị reject/ignore theo policy đã chọn.
- String rỗng, quá ngắn, quá dài và Unicode ở ranh giới được xử lý đúng.
- Number âm, fractional, quá lớn và vượt range bị từ chối.
- Enum ngoài danh sách bị từ chối.
- Array rỗng/quá lớn và nested object sai schema bị từ chối.
- null, absent và empty được phân biệt đúng.
- PATCH giữ semantics giữa field vắng mặt và null.
- Query parameter lặp được xử lý theo cardinality contract.
- JSON malformed, duplicate keys (nếu policy reject), Content-Type sai và body quá lớn được xử lý an toàn.
- Coercion/default insertion không xảy ra ngoài thiết kế.

### Response tests

- DTO hợp lệ pass response schema.
- Field ngoài response schema không xuất hiện.
- Field nhạy cảm như password hash, token, internal note và storage key không bị trả.
- Required field luôn có mặt và đúng type.
- Nullability, enum, date/time và pagination đúng contract.
- Error response cũng tuân schema và không chứa exception detail.
- Response schema failure được log nội bộ và client nhận lỗi tổng quát.
- Upstream response sai schema không được truyền nguyên trạng ra ngoài.

### Property-based và fuzz tests

- Sinh giá trị ngẫu nhiên quanh min/max, Unicode, nested arrays và object keys.
- Kiểm tra parser không treo với payload sâu hoặc lớn trong giới hạn.
- Kiểm tra regex không gây backtracking quá mức.
- Thử duplicate key, number boundary và encoded representations mơ hồ.
- Kiểm tra nhiều phiên bản schema không tạo khác biệt ngoài contract.

Test nên assert cả status, Content-Type, error code và side effect. Request sai schema không được ghi dữ liệu hoặc tạo object trước khi validation pass. Response sai schema không được gửi một phần dữ liệu nhạy cảm rồi mới phát hiện lỗi nếu kiến trúc có thể validate trước khi commit response.

## 23. Hiệu năng và vận hành validator

Schema validation là công việc trên mọi request; cấu hình sai có thể tạo CPU hoặc memory pressure.

- Compile schema một lần và reuse validator đã compile.
- Giới hạn body bytes, nesting depth, array length và property count.
- Giữ schema tĩnh; không compile schema do client cung cấp.
- Giới hạn số lỗi trả về.
- Tránh regex phức tạp và schema composition quá sâu.
- Cache schema/reference cục bộ có version rõ; không fetch $ref tùy ý.
- Theo dõi validation failure rate theo endpoint/error code, không log raw payload.
- Alert khi tỷ lệ lỗi tăng bất thường, nhưng tránh ghi dữ liệu nhạy cảm vào metric labels.
- Pin validator version và cập nhật có kiểm soát.
- Test performance với payload lớn nhất được phép và trường hợp schema worst-case.

Nếu schema không compile được, đó là lỗi cấu hình/triển khai. Fail startup hoặc fail readiness tùy kiến trúc để tránh phục vụ endpoint không có validator đúng. Không tự chuyển sang bỏ qua validation khi validator lỗi.

## 24. Lỗi thiết kế thường gặp

- Chỉ validate request body mà bỏ qua path, query, header, cookie và multipart metadata.
- Tin TypeScript/interface hoặc generated type là runtime validation.
- Dùng schema database/entity trực tiếp làm request schema.
- Cho phép additional properties trên object nhạy cảm mà không có policy.
- Bật coercion hoặc removeAdditional rồi không kiểm tra side effect.
- Nhầm optional với nullable; dùng một schema chung cho PUT và PATCH.
- Chỉ kiểm tra format trên giấy mà không cấu hình format assertion.
- Dùng regex phức tạp cho email, URL hoặc chuỗi dài.
- Không giới hạn body size, nesting depth, array length và số property.
- Cho validator tải remote $ref từ input không tin cậy.
- Coi schema pass là authorization hoặc domain validation.
- Serialize ORM entity trực tiếp rồi hy vọng response schema xóa field nhạy cảm.
- Chỉ validate request mà không kiểm tra response/upstream data.
- Trả nguyên validator error, raw input hoặc exception detail cho client.
- Compile schema trên từng request hoặc bỏ validation khi schema compile lỗi.
- Thay schema đang dùng mà không đánh giá compatibility và contract tests.

## 25. Checklist triển khai

- [ ] Mỗi endpoint có request/response contract riêng, gắn với method, route và media type.
- [ ] Path, query, header, cookie, body và multipart metadata được kiểm tra theo contract.
- [ ] Body bytes, decompressed size, nesting depth, array/property count và thời gian xử lý có giới hạn.
- [ ] JSON được parse bằng parser chuẩn; duplicate keys được xử lý theo policy.
- [ ] Schema cố định do server quản lý; không lấy schema hoặc remote $ref từ client.
- [ ] Object schema quy định rõ required, additionalProperties hoặc unevaluatedProperties.
- [ ] Optional, nullable, absent và empty có semantics riêng, đặc biệt với PATCH.
- [ ] Coercion, default insertion và removal of unknown fields không bật ngầm.
- [ ] String, number, array, enum, Unicode và format có giới hạn được test.
- [ ] Domain validation và authorization chạy sau schema validation theo đúng ngữ cảnh.
- [ ] Request DTO không cho mass assignment; server tự gán owner/tenant/role/internal fields.
- [ ] Response DTO được projection bằng allowlist trước khi serialize.
- [ ] Response schema kiểm tra shape; output encoding và authorization vẫn được thực hiện riêng.
- [ ] Error response có schema, mã ổn định, giới hạn số lỗi và không phản chiếu dữ liệu nhạy cảm.
- [ ] Upstream response được giới hạn, parse và validate trước khi sử dụng.
- [ ] Validator compile một lần, version được pin, schema lỗi làm endpoint fail closed.
- [ ] OpenAPI/JSON Schema và implementation được kiểm tra drift trong CI.
- [ ] Contract, boundary, fuzz, performance và backward-compatibility tests được duy trì.

Schema validation cho request và response tạo ra hợp đồng rõ ràng ở cả hai chiều của API. Request schema giới hạn dữ liệu được phép đi vào; response schema kiểm tra dữ liệu được phép rời khỏi service. Hãy parse đúng protocol, giới hạn tài nguyên, canonicalize theo field policy, validate schema, tiếp tục domain/authorization checks, rồi tạo response DTO bằng allowlist và serialize theo đúng context. Không coi schema pass là bằng chứng dữ liệu an toàn tuyệt đối: mỗi boundary tiếp theo vẫn phải áp dụng kiểm soát phù hợp với mục đích sử dụng.
