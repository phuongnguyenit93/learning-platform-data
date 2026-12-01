# Content-type validation: xác thực kiểu nội dung cho API và JSON để ngăn parser confusion

> **Chương:** API và JSON  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Chủ đề:** Content-type validation — kiểm tra và cưỡng chế định dạng body mà API thực sự hỗ trợ, nhất quán giữa gateway, middleware, parser và xử lý nghiệp vụ; phòng tránh việc dữ liệu không tin cậy bị phân tích bởi một interpreter không mong muốn. Đây là một lớp phòng vệ trong injection prevention, **không thay schema validation, parameterization, authorization hoặc kiểm soát tài nguyên**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **HTTP `Content-Type`**, **`Accept`**, **`Content-Encoding`**, **MIME/media type**, **charset**, định dạng bytes thực tế và schema nghiệp vụ.
2. Giải thích cách một API chấp nhận quá nhiều media type hoặc tự động “đoán” parser có thể tạo **parser confusion**, ngầm mở XML/YAML/form/multipart decoder, hoặc bypass những chốt kiểm tra đầu vào.
3. Thiết kế allowlist media type **theo endpoint**, parse header đúng grammar, quy định rõ cách xử lý parameter, vendor `+json`, duplicate/malformed `Content-Type` và body vắng mặt.
4. Trả mã lỗi theo hợp đồng: `415 Unsupported Media Type` khi không hỗ trợ representation của request; `400` với JSON lỗi cú pháp; `413` cho body quá lớn; `422` khi schema/semantic validation không đạt nếu API chọn quy ước đó.
5. Đặt kiểm tra media type **trước bộ parser và xử lý side effect**, phối hợp body-byte limit, decompression policy và JSON parsing an toàn.
6. Áp dụng ví dụ bằng **Node.js/Express**, **Python/FastAPI** và **Java/Spring**, hiểu chính xác phạm vi an toàn của từng mẫu.
7. Xử lý các luồng đặc biệt: JSON webhooks, HMAC raw body, JSON Patch, GraphQL over HTTP, multipart file upload, HTML/form clients, legacy `text/plain` và compressed requests.
8. Phân biệt request Content-Type validation với **response Content-Type/nosniff**, **CORS/CSRF** và **file signature/type inspection**.
9. Viết ma trận kiểm thử end-to-end qua reverse proxy/framework gồm header phân biệt chữ hoa/thường, parameters, charset, duplicate values, missing headers, wrong bytes, decompression và parser mismatch.

## 1. Content-Type là gì?

HTTP header `Content-Type` mô tả **media type của representation** được gửi trong message body. Ví dụ:

```http
POST /api/orders
Content-Type: application/json

{"productId":"p-1001","quantity":2}
```

Header nói rằng client **khai báo** body là JSON. Nó không chứng minh bytes thực sự có JSON hợp lệ, càng không chứng minh các field hợp lệ hoặc người gọi được phép tạo đơn hàng.

### 1.1. Bốn câu hỏi khác nhau

| Câu hỏi | Lớp kiểm soát | Ví dụ |
|---|---|---|
| Client muốn server hiểu body theo **định dạng nào**? | `Content-Type` và endpoint media-type allowlist | `application/json` |
| Bytes có **đúng cú pháp của định dạng đó** không? | JSON/XML/form parser | `JSON.parse` |
| Dữ liệu có **đúng schema/kiểu/giới hạn nghiệp vụ** không? | Runtime schema validation | `quantity` là số nguyên trong khoảng cho phép |
| Caller có **được quyền thực hiện thao tác** không? | Authentication/authorization | User thuộc tenant của `productId` |

Mỗi lớp bắt một nhóm lỗi khác nhau. Một chuỗi JSON có syntax hợp lệ không tự chứng minh nó an toàn để ghép vào SQL, render thành HTML, dùng làm filename hoặc biến thành shell command.

### 1.2. HTTP header là lời khai của client, không phải tín hiệu tin cậy

Một caller có thể tự gửi:

```http
POST /api/orders
Content-Type: text/plain

{"productId":"p-1001","quantity":2}
```

Body nhìn giống JSON nhưng header nói `text/plain`. Nếu endpoint chỉ nhận JSON, ứng dụng nên **từ chối request không hỗ trợ media type**, thay vì cố sniff bytes và parse như JSON để “thân thiện”.

Ngược lại:

```http
POST /api/orders
Content-Type: application/json

productId=p-1001&quantity=2
```

Header khai báo JSON nhưng bytes là dữ liệu giống form. Server **không nên fallback sang form parser** khi JSON parsing lỗi. Phản hồi phù hợp là lỗi cú pháp JSON theo hợp đồng.

### 1.3. MIME type và media type

Media type thường có cấu trúc:

```text
type "/" subtype *( ";" parameter )
```

Một số ví dụ:

- `application/json`: JSON thông thường.
- `application/problem+json`: định dạng JSON cho problem details.
- `application/merge-patch+json`: JSON Merge Patch, **semantics khác** JSON object thường.
- `application/json-patch+json`: JSON Patch, chứa danh sách thao tác, không phải request update object bất kỳ.
- `application/x-www-form-urlencoded`: dữ liệu form được URL-encode.
- `multipart/form-data; boundary=...`: multipart, cần boundary để tách parts.
- `text/plain; charset=utf-8`: plain text.
- `application/xml` hoặc `text/xml`: XML nếu endpoint thật sự hỗ trợ.

**Mỗi media type được chấp nhận cần gắn với parser và schema riêng**, không chỉ vì mọi định dạng đều “có thể chứa các field tương tự”.

## 2. Content-Type khác Accept và Content-Encoding

### 2.1. `Content-Type` mô tả representation của request

Ví dụ `POST /api/orders` nhận JSON:

```http
Content-Type: application/json
```

Nếu gửi `application/xml` vào cùng endpoint mà không hỗ trợ XML, phản hồi có thể là `415 Unsupported Media Type`.

### 2.2. `Accept` nói về response mà client muốn nhận

```http
Accept: application/json
```

`Accept` **không phải** bằng chứng rằng request body là JSON. Client có thể gửi form data nhưng yêu cầu response JSON:

```http
POST /api/login
Content-Type: application/x-www-form-urlencoded
Accept: application/json

username=demo&password=example
```

Nếu response negotiation không có representation phù hợp, một server có thể dùng `406 Not Acceptable` theo hợp đồng. **Không dùng 406 cho mọi Content-Type request không hỗ trợ** — đó là trách nhiệm của 415.

### 2.3. `Content-Encoding` mô tả chuyển đổi bytes như gzip

```http
POST /api/orders
Content-Type: application/json
Content-Encoding: gzip
```

Ở đây body được nén gzip, và **sau giải nén** representation là JSON. Server cần:

1. Chỉ chấp nhận các encoding có chính sách (ví dụ `identity` hoặc `gzip` nếu hỗ trợ).
2. Giới hạn **compressed bytes** lẫn **decompressed bytes**; phòng decompression bombs.
3. Không parse compressed bytes thành JSON.
4. Không để proxy giải nén một lần, app lại giải nén lần nữa mà không thống nhất thông tin.
5. Nếu không hỗ trợ encoding, từ chối theo hợp đồng; `415` có thể dùng cho unsupported content coding, và một số ứng dụng có thể thêm `Accept-Encoding` trong response theo chuẩn/phạm vi hỗ trợ.

**Lưu ý:** `Accept-Encoding` của client nói về content coding mong muốn cho **response**; không được dùng nó để quyết định request body đã được nén hay chưa.

### 2.4. Content-Type không phải tên file, extension hay body sniffing

Một filename `invoice.json` không chứng minh dữ liệu JSON. Magic bytes hoặc detector có thể giúp nhận biết một số file format nhưng **không thay** kiểm tra Content-Type của HTTP endpoint, parser và schema.

Đối với upload multipart, outer Content-Type thường là `multipart/form-data`, từng part còn có thể có Content-Type riêng. Không so sánh `req.headers["content-type"] === "image/png"` để quyết định ảnh upload vì outer representation không phải ảnh đơn lẻ.

## 3. Threat model: server sai ở đâu khi tin Content-Type?

### 3.1. Endpoint “tự hỗ trợ mọi định dạng” để tiện

Một controller tự chọn:

```text
if JSON parsing fails -> try XML
if XML parsing fails -> try YAML
if YAML parsing fails -> try form
```

Mỗi parser có grammar, kiểu dữ liệu, resource behavior và nguy cơ riêng. Việc fallback dựa trên bytes thay vì contract có thể mở các đường ngoài ý định:

- XML với DTD/entity resolution nếu parser không harden.
- YAML với object tags/constructors nếu loader không an toàn.
- Form decoder có thể có semantics riêng về duplicate keys và array/object notation.
- Một parser có thể tự chuyển dữ liệu thành kiểu khác, cho phép bypass validation ở tầng khác.
- Parser có thể phát sinh side effect trước khi một parser khác kết luận lỗi.

**Đúng:** endpoint khai báo đúng những media types được hỗ trợ, map từng type tới **một parser đã cấu hình** và schema cụ thể; không thử lần lượt những parser khác khi syntax lỗi.

### 3.2. Gateway và application thấy các header khác nhau

Reverse proxy, API gateway, WAF, CDN và application framework có thể:

- Gộp, bỏ hoặc từ chối duplicate `Content-Type`.
- Chuẩn hóa chữ hoa/thường khác nhau.
- Xử lý parameters, whitespace, quoted strings khác nhau.
- Giải nén body hoặc thay header trước khi chuyển tiếp.
- Áp middleware body parser theo thứ tự khác với custom validation.

Nếu gateway xem request là `text/plain` nhưng app lại parse như JSON, **hai lớp kiểm soát không nhìn cùng representation**. Rủi ro được gọi chung là *parser differential* hoặc *parser confusion*. Nó không đồng nhất với HTTP request smuggling (vốn liên quan chủ yếu đến bất đồng thông điệp/framing), nhưng các sai lệch tầng HTTP có thể kết hợp nhau.

### 3.3. “Valid Content-Type” vẫn không bảo vệ khỏi injection sink

Ngay cả khi có:

```http
Content-Type: application/json
```

và body JSON hợp lệ:

```json
{"search":"name' OR '1'='1"}
```

thì resolver/database layer **vẫn phải dùng parameterized query**. Content-Type validation không biến một string thành SQL-safe, HTML-safe, shell-safe hay prompt-safe data.

### 3.4. Mass assignment, type confusion và polyglot data

Một ứng dụng có thể nhận JSON object với các field bất ngờ:

```json
{
  "displayName": "Mai",
  "isAdmin": true,
  "tenantId": "other-tenant"
}
```

Không có vấn đề Content-Type trong mẫu này. Lỗi xảy ra nếu code **mass-assign** object vào model có field đặc quyền hoặc không validate schema/projection. Content-Type chỉ là một lớp ngoài cùng của pipeline.

### 3.5. Content-Type không phải authentication/authorization

Nếu user được phép POST JSON nhưng không được phép cập nhật bản ghi ngoài tenant, **Content-Type đúng không có nghĩa request được cấp quyền**. Cần xác thực caller, kiểm tra object-level authorization và quyền trên từng field/hành động.

## 4. Định nghĩa contract theo endpoint, không theo “mọi JSON”

### 4.1. Ma trận media type phù hợp

| Endpoint | Request media types cho phép | Parser/schema được chọn |
|---|---|---|
| `POST /api/orders` | `application/json` | JSON parser + CreateOrder DTO |
| `PATCH /api/profile` | `application/merge-patch+json` nếu thiết kế theo JSON Merge Patch | Merge Patch semantics + authorization riêng từng field |
| `PATCH /api/documents/:id` | `application/json-patch+json` nếu hỗ trợ JSON Patch | Operation list, path/operation allowlist, authz |
| `POST /api/attachments` | `multipart/form-data` | Multipart parser, parts/bytes/filename/file-type limits |
| `POST /api/webhook/provider-x` | Media type được hợp đồng đối tác chỉ định | Raw bytes HMAC verification + parser/schema tương ứng |
| `POST /api/graphql` | `application/json` và các lựa chọn transport được triển khai có chủ đích | GraphQL request DTO và operation validation/cost budget |
| `POST /api/events/raw` | `application/octet-stream` **chỉ nếu** nghiệp vụ thực sự cần binary | Bounded byte parser + signature/schema riêng |

Không chấp nhận `application/octet-stream` ở một JSON endpoint chỉ vì “bytes nào rồi cũng thử decode thành JSON”.

### 4.2. Phân biệt “JSON syntax” và “JSON semantics”

`application/merge-patch+json` và `application/json-patch+json` cùng có thể được parse bằng JSON parser, nhưng **không có cùng kiểu dữ liệu và hành động**:

- Merge Patch phân biệt property vắng mặt với `null` theo semantics patch.
- JSON Patch chứa các operations như `add`, `remove`, `replace` với `path`; nếu không allowlist field paths, một client có thể sửa field ngoài quyền.
- Một API tạo đơn hàng chỉ nhận object theo CreateOrder schema, không nên xử lý JSON Patch list như một object thông thường.

**Parser giống nhau không đồng nghĩa endpoint contract giống nhau.**

### 4.3. Vendor media type `+json`

Structured syntax suffix `+json` cho biết representation có nền JSON, ví dụ `application/vnd.example.order+json`. Nhưng điều đó **không chứng minh API hỗ trợ semantics của mọi subtype kết thúc bằng `+json`**.

Chính sách an toàn:

- Chấp nhận `application/json` nếu contract như vậy.
- Chỉ thêm vendor media types **được liệt kê cụ thể** khi API hỗ trợ.
- Không viết `if (subtype.endsWith("+json")) accept all` chỉ vì cùng dùng JSON parser.
- Nếu hỗ trợ một họ `+json` có chủ đích, phải có validation và schema mapping rõ, không coi chúng là tất cả những kiểu tương đương CreateOrder.

### 4.4. Endpoint không có request body

Một số endpoint `GET` hoặc `DELETE` không dùng body. Một lựa chọn an toàn là **không dựa vào Content-Type để suy ra body có hay không**, mà quy định rõ:

- Body có được phép theo contract không?
- Nếu không, request có body sẽ bị từ chối theo policy hoặc bị bỏ qua có kiểm soát theo framework semantics.
- Không cố parse JSON dựa trên `Content-Type` chỉ vì header hiện diện trong một request không có body.
- Khi body bắt buộc, xử lý body rỗng bằng lỗi contract sau khi đã xác định media type/required body.

Có thể có HTTP messages mang Content-Type nhưng không có content; **không mặc định sự tồn tại của header chứng minh bytes khác rỗng**.


## 5. Kiểm tra Content-Type đúng cú pháp và nhất quán

### 5.1. Media type so sánh không phân biệt chữ hoa/thường

Theo quy tắc media type, type/subtype và parameter names thông thường **không phân biệt chữ hoa/thường**:

```http
Content-Type: Application/JSON
Content-Type: application/json
Content-Type: application/json; charset=UTF-8
```

Đây là **ba cách biểu diễn khác nhau trong ba request minh họa**, không phải ba header đồng thời. Nếu hợp đồng chấp nhận JSON UTF-8 thì có thể xử lý chúng tương đương về media type; nhưng phải dùng một media type parser đúng, không tự viết parser thiếu xử lý quoted parameter/whitespace.

### 5.2. Không so sánh raw header bằng string equality

```js
// KHÔNG ĐỦ cho một API cho phép charset parameter.
if (req.headers["content-type"] !== "application/json") {
  return res.status(415).end();
}
```

Một client gửi `application/json; charset=utf-8` có thể hợp lệ theo chính sách API nhưng sẽ bị từ chối bởi so sánh trên. Ngược lại, dùng `includes("json")` có thể nhận nhầm kiểu không phải JSON, hoặc các header malformed.

Nên parse `Content-Type` thành:

```text
mediaType = application/json
parameters = { charset: "utf-8" }
```

Sau đó kiểm tra **allowlist media type** và **parameters được endpoint hỗ trợ**.

### 5.3. Tránh `startsWith("application/json")`

```js
// KHÔNG NÊN:
if (header.startsWith("application/json")) {
  parseAsJson(body);
}
```

Nó có thể nhận nhầm các chuỗi chứa hậu tố không thuộc media type đã đăng ký, đồng thời không xử lý chữ hoa/thường, quoted parameters hoặc cú pháp lỗi. Một phép kiểm tra text thủ công dễ tạo khác biệt giữa middleware và parser thật.

**Mẫu tốt:** dùng media-type parser thư viện/framework, so sánh type/subtype sau khi parse, rồi áp policy cho từng parameter.

### 5.4. JSON và `charset`

Các JSON được trao đổi giữa các hệ thống không thuộc hệ sinh thái đóng phải dùng **UTF-8** theo quy định của JSON hiện hành. Đăng ký media type `application/json` **không định nghĩa `charset` parameter làm cơ chế chọn encoding** như một số media types khác.

Do tương thích legacy, một số client gửi:

```http
Content-Type: application/json; charset=utf-8
```

Một API có thể chọn **chấp nhận duy nhất parameter `charset=utf-8`** hoặc chỉ chấp nhận header không parameter, rồi giải mã JSON UTF-8. Điều quan trọng là **tuyên bố và kiểm thử policy**, không tự chuyển nội dung sang Latin-1/UTF-16 chỉ vì client gửi một `charset` tùy ý.

Nếu client gửi `charset=iso-8859-1`, một API JSON UTF-8 có thể từ chối bằng 415 theo hợp đồng. Nếu nhận UTF-8 có BOM, quyết định accept/reject phải nhất quán: JSON generators không được thêm BOM; parsers có thể chấp nhận BOM, nhưng không nên suy rằng mọi JSON parser sẽ có hành vi giống nhau.

### 5.5. Parameter lạ, sai định dạng hoặc trùng nhau

Ví dụ cần test:

```text
application/json; profile="https://example.invalid/schema"
application/json; charset=utf-8; charset=utf-16
application/json; boundary=abc
application/json; charset="UTF-8"
application/json; charset=
application/json; nonsense
```

Đừng tự phân tách bằng `header.split(";")` và đoán parameter value vì các dạng quoted-string có thể chứa những ký tự có ý nghĩa đối với phép tách. Một media-type parser cần thực sự xử lý grammar và trả lỗi khi malformed.

Với API JSON chặt, policy có thể là:

- Cho phép không có parameters hoặc đúng một `charset=utf-8`.
- Từ chối `charset` mâu thuẫn, duplicated parameters hoặc không xác định.
- Từ chối media type syntax lỗi.
- Với `application/json`, không dùng `boundary` như một chỉ thị parser multipart.
- Một số endpoint có thể hỗ trợ `profile` hoặc `version` nếu contract thực sự định nghĩa; không tự thêm dynamic parser theo giá trị client.

**Lưu ý:** trạng thái lỗi malformed header có thể được API/gateway phân loại 400 hoặc 415; điều quan trọng là **không chọn parser khác để tiếp tục xử lý**.

### 5.6. Duplicate Content-Type headers

Một message HTTP chỉ nên có **một lựa chọn representation rõ ràng** cho request body. Ví dụ hai dòng `Content-Type` mâu thuẫn:

```http
POST /api/orders
Content-Type: application/json
Content-Type: application/x-www-form-urlencoded

{"productId":"p-1001","quantity":2}
```

Một số proxy/framework có thể từ chối, chỉ giữ một giá trị hoặc nối thành một header string. Nếu gateway kiểm tra giá trị A nhưng application xử lý giá trị B, policy bị **bypass do differential interpretation**.

Cách xử lý bảo thủ:

1. Cấu hình edge/proxy từ chối header lặp hoặc không rõ nghĩa.
2. Kiểm tra hiện trạng header **trước bước gộp/normalize nếu có thể**.
3. Không dùng quy tắc “lấy giá trị đầu tiên ở WAF, giá trị cuối ở app”.
4. Không coi `application/json, text/plain` là một media type hợp lệ chỉ vì đó là một string.
5. Test cùng một request **qua full HTTP path**; kiểm tra behavior sau reverse proxy chứ không chỉ unit test parser.

Nếu HTTP library đã loại bỏ duplicates trước khi ứng dụng thấy chúng, bảo vệ phải được đưa đến **gateway/lớp nhận request**; application middleware một mình có thể không phát hiện được thông tin đã mất.

## 6. HTTP status và error taxonomy

Một bảng lỗi rõ giúp client sửa đúng vấn đề, đồng thời tránh phản chiếu exception hoặc nội dung nhạy cảm.

| Tình huống | Status thường dùng | Lý do |
|---|---:|---|
| `Content-Type` không nằm trong allowlist của endpoint và có body | **415** | Unsupported Media Type |
| JSON được khai báo nhưng malformed | **400** | Syntax của request body sai |
| JSON hợp lệ nhưng sai schema/giá trị | **422** hoặc **400** theo contract | Validation failed |
| Request body vượt giới hạn bytes | **413** | Content/Payload Too Large |
| Header `Content-Type` malformed/không nhất quán | **400** hoặc **415** theo API policy | Không chọn parser mơ hồ |
| Content coding không hỗ trợ | **415** theo content-coding policy | Không thể xử lý representation hiện có |
| `Accept` không cho phép loại response mà server có | **406** khi API chọn strict negotiation | Not Acceptable |
| Authentication thiếu hoặc sai | **401** nếu phù hợp | Không xác thực |
| Actor thiếu quyền trên tài nguyên | **403** hoặc **404** theo policy | Authorization |
| Body không cần thiết ở endpoint bodyless | Theo API contract (ví dụ 400) | Unexpected body |
| Server parser/config lỗi | **5xx**, fail closed | Không fallback sang parser yếu |

Status là **một phần của hợp đồng**, không phải chứng minh về side effects. Một request bị 400 sau khi parser hoặc resolver đã gọi DB vẫn là một lỗi kiến trúc nếu contract yêu cầu từ chối trước side effects.

### 6.1. Thông điệp lỗi công khai

Ví dụ response tối giản theo phong cách problem details:

```json
{
  "type": "https://example.invalid/problems/unsupported-media-type",
  "title": "Kiểu nội dung của yêu cầu không được hỗ trợ",
  "status": 415,
  "code": "UNSUPPORTED_MEDIA_TYPE",
  "requestId": "req-demo-001"
}
```

`example.invalid` chỉ là domain minh họa, không phải một endpoint thực. Không cần trả raw Content-Type chứa toàn bộ client string, parser stack trace, cấu hình nội bộ hoặc đường dẫn file trong response.

### 6.2. Tránh leak ở log

Ghi metadata có giới hạn như:

```json
{
  "event": "api_input_rejected",
  "requestId": "req-demo-001",
  "route": "POST /api/orders",
  "phase": "content_type",
  "code": "UNSUPPORTED_MEDIA_TYPE",
  "accepted": false
}
```

Không đưa giá trị header do client chọn vào metric labels không giới hạn (high cardinality), cũng không ghi nguyên request body/authorization token để “debug”. Nếu cần theo dõi media type, normalize thành **enum/bucket được phép**, không lưu raw value chưa kiểm soát.

### 6.3. Đặt đúng lỗi theo thứ tự kiểm tra

Một request có thể sai cả media type, authentication và body bytes. **Thứ tự phản hồi** tùy threat model/API/framework; thường:

- Edge giới hạn bytes/framing trước khi cấp phát vô hạn.
- Authn/rate limit có thể được thực hiện rất sớm.
- Media type được kiểm tra trước khi parser phù hợp chạy.
- Parser và schema validation chạy trước business action.
- Authz object/field chạy trước read/write/execute nhạy cảm.

Đừng chạy một parser có side effect rồi mới trả 415 vì media type sai. Nhưng cũng không được lộ chi tiết “API hỗ trợ định dạng nào” khi một endpoint yêu cầu authentication đặc biệt, nếu chính sách bảo mật yêu cầu che giấu thông tin.

## 7. JSON parser phải được harden sau khi Content-Type PASS

Khi `Content-Type` đúng, ranh giới tiếp theo là **bytes → JSON syntax tree**.

### 7.1. JSON không nhất thiết là object

Các JSON values hợp lệ về syntax có thể gồm:

```json
null
```

```json
[1, 2, 3]
```

```json
"hello"
```

Nếu API `POST /orders` yêu cầu root object, cần runtime check để từ chối null, array hoặc scalar. Một JSON parser “parse thành công” chưa chứng minh request đúng schema.

### 7.2. Duplicate JSON keys

Ví dụ:

```json
{"role":"user","role":"admin"}
```

JSON có thể biểu diễn object có tên property lặp, nhưng hành vi xử lý duplicate names khác nhau giữa parsers. Nhiều thư viện giữ giá trị cuối, một số giữ giá trị đầu hoặc có thể từ chối/giữ duplicates. Nếu gateway/security validator và application dùng **khác quy tắc**, có thể tạo bypass.

- Nếu threat model nhạy cảm, dùng **JSON parser có chế độ reject duplicate keys** hoặc một bước pre-parse có hành vi được xác minh.
- Không chỉ kiểm tra object **sau khi** parser đã làm mất thông tin duplicate keys rồi khẳng định duplicates không tồn tại.
- Dùng cùng parser/behavior qua validation và execution; test cụ thể trên runtime.
- Không biến duplicate property khác nhau về case thành “một key” trừ khi schema định nghĩa.

### 7.3. Prototype pollution và special keys

Trong JavaScript, `JSON.parse` tạo dữ liệu; key `"__proto__"` trong JSON không tự chứng minh prototype đã bị thay đổi. Tuy nhiên, nếu raw object được đưa qua **recursive merge hoặc property assignment không an toàn**, có thể phát sinh prototype pollution hoặc mass assignment.

Ưu tiên:

1. Runtime schema reject unknown keys hoặc tạo DTO mới từ allowlisted fields.
2. Không `Object.assign`/deep merge raw object vào objects có prototype/capabilities nhạy cảm.
3. Xác minh thư viện merge/validation có patch bảo mật.
4. Không cho input quyết định tên method/class/template/source.

Content-Type validation **không sửa** lỗi này; nó chỉ quyết định parser ban đầu.

### 7.4. Giới hạn depth, collection size và string length

Một JSON body có thể nhỏ vừa nhưng chứa nested arrays/objects sâu; body lớn có thể tiêu tốn CPU/RAM trước khi validation. Cần kết hợp:

- Max request bytes.
- JSON parser depth/token/node count nếu thư viện hỗ trợ.
- Schema validation về số item, độ dài text, miền giá trị.
- Request processing timeout/concurrency/rate limits.
- Không tạo object graph/class arbitrary trong deserialization.
- Không log raw body khi lỗi.

### 7.5. Không sửa charset bằng cách chuyển byte tùy tiện

Không thực hiện chuỗi xử lý kiểu:

```text
Content-Type: application/json; charset=latin-1
  → decode arbitrary
  → re-encode UTF-8
  → JSON.parse
```

nếu endpoint không có contract hỗ trợ transcoding. Parser/canonicalization tại nhiều tầng có thể dẫn đến **validation trên representation khác với execution**. Với JSON web APIs thông thường, chọn UTF-8 và enforce nhất quán dễ review hơn.


## 8. Node.js/Express: kiểm tra Content-Type trước JSON parser

Ví dụ dùng `express`, package `content-type` để phân tích header và `zod` để validate DTO. Mẫu sử dụng CommonJS, chỉ minh họa **đường kiểm tra request**, chưa thực hiện thao tác database hay authentication đầy đủ.

### 8.1. Không dùng một parser “thử mọi thứ”

```js
// KHÔNG NÊN:
// Nếu JSON lỗi thì thử XML/YAML/form rồi tiếp tục xử lý.
function parseAnything(raw) {
  return tryJson(raw) || tryXml(raw) || tryYaml(raw);
}
```

Mỗi parser có grammar và rủi ro riêng. Hãy gắn mỗi endpoint với một allowlist chính xác.

### 8.2. Middleware kiểm tra media type

```js
const express = require("express");
const mediaType = require("content-type");
const { z } = require("zod");

const app = express();

function reject(res, status, code) {
  return res.status(status).json({
    code,
    message: "Yêu cầu không hợp lệ.",
  });
}

function enforceJsonType(req, res, next) {
  // Header duplicates phải được chặn ở edge nếu proxy
  // đã gộp/bỏ giá trị trước khi chúng đến Node.
  let count = 0;
  for (let i = 0; i < req.rawHeaders.length; i += 2) {
    if (req.rawHeaders[i].toLowerCase() === "content-type") {
      count += 1;
    }
  }
  if (count > 1) {
    return reject(res, 400, "AMBIGUOUS_CONTENT_TYPE");
  }

  const raw = req.headers["content-type"];
  if (typeof raw !== "string" || raw.length === 0) {
    return reject(res, 415, "UNSUPPORTED_MEDIA_TYPE");
  }

  let parsed;
  try {
    parsed = mediaType.parse(raw);
  } catch {
    return reject(res, 400, "INVALID_CONTENT_TYPE");
  }

  if (parsed.type.toLowerCase() !== "application/json") {
    return reject(res, 415, "UNSUPPORTED_MEDIA_TYPE");
  }

  const keys = Object.keys(parsed.parameters);
  if (keys.length > 1 ||
      keys.some((key) => key.toLowerCase() !== "charset")) {
    return reject(res, 415, "UNSUPPORTED_MEDIA_PARAMETER");
  }
  if (keys.length === 1 &&
      String(parsed.parameters[keys[0]]).toLowerCase() !== "utf-8") {
    return reject(res, 415, "UNSUPPORTED_CHARSET");
  }

  // Endpoint demo chỉ cho Content-Encoding identity.
  const coding = req.headers["content-encoding"];
  if (coding && String(coding).toLowerCase() !== "identity") {
    return reject(res, 415, "UNSUPPORTED_CONTENT_CODING");
  }

  next();
}

const orderSchema = z.object({
  productId: z.string().min(1).max(80),
  quantity: z.number().int().min(1).max(100),
}).strict();

app.post(
  "/api/orders",
  enforceJsonType,
  express.json({
    type: "application/json",
    strict: true,
    inflate: false,
    limit: "64kb",
  }),
  (req, res) => {
    const input = orderSchema.safeParse(req.body);
    if (!input.success) {
      return reject(res, 422, "INVALID_ORDER_SCHEMA");
    }

    // Demo: chưa ghi DB. Phải bổ sung authentication,
    // authorization/tenant, rate limit và transaction.
    return res.status(200).json({
      accepted: true,
      productId: input.data.productId,
      quantity: input.data.quantity,
    });
  }
);

app.use((err, req, res, next) => {
  if (err?.type === "entity.too.large") {
    return reject(res, 413, "REQUEST_BODY_TOO_LARGE");
  }
  if (err?.type === "entity.parse.failed") {
    return reject(res, 400, "MALFORMED_JSON");
  }
  if (err?.type === "charset.unsupported" ||
      err?.type === "encoding.unsupported") {
    return reject(res, 415, "UNSUPPORTED_BODY_ENCODING");
  }
  return next(err); // Global 5xx handler phải không leak stack.
});
```

### 8.3. Đọc đúng phạm vi bảo vệ của ví dụ

- `Content-Type` được phân tích bởi một library thay vì so sánh raw string. Policy chỉ cho `application/json`; `application/*+json` không tự được chấp nhận.
- Parameter có thể là `charset=utf-8` hoặc không có; những parameter khác bị từ chối theo **API contract của ví dụ**.
- `express.json` chạy **sau** `enforceJsonType`, có byte limit và không giải nén request; production cần byte limit sớm hơn ở gateway và test parser syntax/duplicate parameters.
- `strict: true` của Express hạn chế top-level JSON values theo behavior của parser, nhưng `orderSchema` mới kiểm soát đúng DTO và field types.
- `req.rawHeaders` chỉ chứa headers **sau các upstream hops**. Nếu proxy gộp duplicate Content-Type thành một string trước khi chuyển đến Node, chỉ lớp proxy/edge còn đủ thông tin để chặn tình huống ban đầu.
- Nếu codebase có `app.use(express.text({ type: "*/*" }))` hoặc middleware đã đọc/parse body toàn cục **trước** route, custom check này có thể được áp quá muộn. Cần kiểm tra middleware ordering.
- Ví dụ không có authentication, authorization và database actions; không sử dụng nguyên mẫu để triển khai production.

### 8.4. Không vô ý parse lại thành định dạng khác

Một code path nguy hiểm có thể là:

```js
// KHÔNG NÊN:
// JSON parse failed -> try urlencoded -> continue operation.
try {
  req.input = JSON.parse(rawBody);
} catch {
  req.input = parseQuerystring(rawBody);
}
```

Một JSON body malformed nên trả lỗi cú pháp JSON, không được được xử lý như form data. Nếu một endpoint thật sự nhận cả hai, server phải định nghĩa **hai media types trong allowlist**, chọn parser theo header và validate schema riêng sau đó.

## 9. Python/FastAPI: kiểm tra header và validate JSON nghiêm ngặt

FastAPI rất tiện khi nhận một Pydantic model, nhưng contract strict Content-Type cần được **kiểm thử trên phiên bản/framework thực**. Khi muốn chắc chắn từ chối `text/plain` chứa JSON, có thể kiểm tra trước khi gọi `request.json()`.

### 9.1. Ví dụ endpoint JSON-only

```python
import json
from email.message import Message

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError

app = FastAPI()
MAX_BODY_BYTES = 64 * 1024

class OrderInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    productId: str = Field(min_length=1, max_length=80)
    quantity: int = Field(strict=True, ge=1, le=100)

def no_nonstandard_number(raw: str):
    # json.loads mặc định có thể nhận NaN/Infinity.
    raise ValueError("Nonstandard JSON number")

def no_duplicate_keys(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError("Duplicate JSON key")
        data[key] = value
    return data

def enforce_json_type(request: Request):
    headers = [
        value.decode("latin-1")
        for key, value in request.scope["headers"]
        if key.lower() == b"content-type"
    ]
    if len(headers) != 1:
        raise HTTPException(
            400 if len(headers) > 1 else 415,
            "INVALID_OR_MISSING_CONTENT_TYPE"
        )

    raw = headers[0]
    if "\r" in raw or "\n" in raw:
        raise HTTPException(400, "INVALID_CONTENT_TYPE")

    parsed = Message()
    parsed["Content-Type"] = raw
    parts = parsed.get_params(
        header="content-type", failobj=[], unquote=True
    )
    if not parts or parts[0][0].lower() != "application/json":
        raise HTTPException(415, "UNSUPPORTED_MEDIA_TYPE")

    params = parts[1:]
    if len(params) > 1:
        raise HTTPException(415, "UNSUPPORTED_MEDIA_PARAMETER")
    if params and (
        params[0][0].lower() != "charset" or
        str(params[0][1]).lower() != "utf-8"
    ):
        raise HTTPException(415, "UNSUPPORTED_CHARSET")

    coding = request.headers.get("content-encoding")
    if coding and coding.lower() != "identity":
        raise HTTPException(415, "UNSUPPORTED_CONTENT_CODING")

@app.post("/api/orders")
async def create_order(request: Request):
    enforce_json_type(request)

    chunks = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > MAX_BODY_BYTES:
            raise HTTPException(413, "REQUEST_BODY_TOO_LARGE")
        chunks.append(chunk)

    try:
        text = b"".join(chunks).decode("utf-8", "strict")
        data = json.loads(
            text,
            parse_constant=no_nonstandard_number,
            object_pairs_hook=no_duplicate_keys,
        )
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(400, "MALFORMED_JSON")

    try:
        order = OrderInput.model_validate(data)
    except ValidationError:
        raise HTTPException(422, "INVALID_ORDER_SCHEMA")

    # Demo không thực hiện database writes.
    # Sau validate còn phải có authentication và authz.
    return {
        "accepted": True,
        "productId": order.productId,
        "quantity": order.quantity,
    }
```

### 9.2. Những điểm giới hạn cần ghi rõ

- `request.scope["headers"]` giữ thông tin mà ASGI server đã nhận, không khôi phục duplicates mà proxy đã bỏ/gộp.
- `email.message.Message` là parser MIME/email có thể **khoan dung với cú pháp lỗi**; dùng ví dụ này để minh họa phân tích parameter, nhưng production nên dùng HTTP media-type parser nghiêm ngặt, giới hạn raw header length và reject malformed/duplicate parameter values tại gateway/layer thích hợp.
- `request.stream()` giới hạn dữ liệu đọc ở application layer; edge/reverse proxy còn phải hạn chế body trước khi buffer. Không dùng `await request.body()` rồi mới kiểm tra kích thước để kỳ vọng chống cấp phát lớn.
- `json.loads` của Python có thể chấp nhận `NaN`/`Infinity` mặc định; `parse_constant` ở đây từ chối chúng. `object_pairs_hook` giúp phát hiện duplicate object keys **trước khi collapse**.
- `Pydantic` xác minh object/field types, độ dài và unknown fields; vẫn không thay việc kiểm tra product/tenant permission.
- Code chỉ cho `identity` encoding và không làm side effects; nếu sản phẩm hỗ trợ gzip hoặc streaming JSON, cần một pipeline riêng có compressed/decompressed budgets.
- Một dependency FastAPI khai báo `OrderInput` trực tiếp có thể được framework parse tự động với các media-type behaviors khác; không được suy strict Content-Type chỉ từ annotation Pydantic.


## 10. Java/Spring: `consumes`, message converters và DTO validation

Spring MVC/Spring Boot có cơ chế chọn handler và `HttpMessageConverter` dựa trên HTTP method/path, `Content-Type`, kiểu đối tượng đích và cấu hình framework. Với API chỉ nhận JSON, khai báo rõ `consumes` ngay trên route:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record CreateOrder(
    @NotBlank String productId,
    @NotNull @Min(1) @Max(100) Integer quantity
) {}

record OrderAccepted(
    boolean accepted,
    String productId,
    int quantity
) {}

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public OrderAccepted create(@Valid @RequestBody CreateOrder input) {
        // Demo: chưa tạo order thật. Production cần
        // authentication, tenant/product authorization,
        // rate limit, transaction và audit.
        return new OrderAccepted(
            true, input.productId(), input.quantity()
        );
    }
}
```

### 10.1. `consumes` và `produces` không thay nhau

- `consumes` ràng buộc **media type của request** để route/converter không tự nhận arbitrary body types.
- `produces` mô tả **response representation**, gắn với `Accept` của client.
- `@Valid` chạy schema/constraint validation **sau** quá trình message conversion.
- JSON parsing thành DTO vẫn cần authorization và không được gắn với side effects trong constructors/setters/custom deserializers.

Nếu client gửi `application/xml` vào một route chỉ nhận JSON, Spring thường trả **415**, nhưng cần test đúng config/converter/version được triển khai.

### 10.2. Không mặc định unknown fields bị từ chối

Mặc định và behavior với unknown JSON properties phụ thuộc Jackson mapper/Boot config. Nếu yêu cầu reject unknown fields, cấu hình mapper sử dụng bởi HTTP converter; ví dụ property theo một số phiên bản Spring Boot:

```properties
spring.jackson.deserialization.fail-on-unknown-properties=true
```

Đảm bảo setting thực sự tác động mapper dùng tại endpoint; custom converters/ObjectMappers có thể khác. Không tự coi DTO chỉ có `productId`/`quantity` là bảo đảm một raw `isAdmin` key sẽ bị reject.

### 10.3. Map parser/validation errors sang response an toàn

Ví dụ hướng thiết kế cho Spring Framework 6+:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.HttpMediaTypeNotSupportedException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiInputErrors {
    @ExceptionHandler(HttpMediaTypeNotSupportedException.class)
    ProblemDetail unsupportedMedia() {
        ProblemDetail pd =
            ProblemDetail.forStatus(HttpStatus.UNSUPPORTED_MEDIA_TYPE);
        pd.setTitle("Unsupported request media type");
        return pd;
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ProblemDetail malformedJson() {
        ProblemDetail pd =
            ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        pd.setTitle("Malformed request body");
        return pd;
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ProblemDetail invalidFields() {
        ProblemDetail pd =
            ProblemDetail.forStatus(HttpStatus.UNPROCESSABLE_ENTITY);
        pd.setTitle("Invalid request schema");
        return pd;
    }
}
```

Code chỉ minh họa mapping trên Spring 6+, không phải khuyến nghị response 422 bắt buộc; nhiều API dùng 400 cho validation. Không trả raw `exception.getMessage()`, stack trace, SQL hoặc request body trong public response. Nếu cần request ID, gắn qua cơ chế correlation của service.

### 10.4. Review converter và middleware thực tế

Một service có thể cài XML converters, form converters, custom serializers hoặc mapper có polymorphic default typing. Cần kiểm kê **toàn bộ đường parse body**, không chỉ controller method. Test duplicates, malformed headers, charset, byte limits và JSON unknown fields trên embedded server/reverse proxy thật.

## 11. Webhook: raw body verification và Content-Type

Webhook thường được xác thực bằng HMAC/chữ ký do provider tạo trên **một biểu diễn bytes xác định**. Ví dụ:

```http
POST /webhooks/provider-x
Content-Type: application/json
X-Webhook-Signature: <signature-value>

{"event":"order.paid","orderId":"ord-1001"}
```

### 11.1. Tránh parse rồi serialize lại trước signature verification

Một pipeline nguy hiểm:

```text
raw request bytes
  → JSON.parse
  → JSON.stringify (thay whitespace, key order, Unicode escaping)
  → verify signature trên bytes mới
```

Nếu provider ký raw bytes, bytes mới có thể khác dữ liệu đã được ký. Hãy làm theo **chính xác contract của provider**:

```text
bounded raw body + required media type/content coding
  → verify signature/timestamp/replay policy
  → parse theo media type được hỗ trợ
  → validate event type/schema version
  → object/tenant authorization + idempotency
  → thực hiện hành động
```

Nếu provider ký bytes **sau giải nén** hoặc có canonical representation riêng, phải theo contract đó; không giả định mọi webhook ký trên cùng lớp dữ liệu.

### 11.2. Express raw parser có vị trí riêng

Một route webhook có thể cần `express.raw({type:"application/json"})` và một middleware xác minh signature trước `JSON.parse`. Không để global `express.json()` tiêu thụ body trước khi signature verifier nhận bytes. Cần giới hạn kích thước cả ở proxy và route, xử lý Content-Encoding, media-type syntax và replay.

### 11.3. Chữ ký không cấp quyền cho mọi action

Một request có signature hợp lệ vẫn có thể chứa event sai schema, object ID ngoài phạm vi, duplicate delivery hoặc string injection vào database/template downstream. **Content-Type, chữ ký, schema, authz và idempotency** là các hàng rào độc lập.

## 12. Multipart: outer media type và part metadata

Ví dụ upload:

```http
POST /api/attachments
Content-Type: multipart/form-data; boundary=demo-boundary
```

Part file có thể khai báo:

```http
Content-Disposition: form-data; name="file"; filename="invoice.pdf"
Content-Type: application/pdf
```

- Outer `multipart/form-data` chọn **multipart parser**.
- `boundary` được parser sử dụng để tách các parts; malformed/missing boundary phải bị từ chối.
- Part `Content-Type` và `filename` là dữ liệu **do client khai báo**, không chứng minh bytes là PDF hoặc caller được phép chọn storage path.
- File data vẫn cần byte limits, file-type validation/decoding và security scan theo threat model.

### 12.1. Pipeline upload có kiểm soát

```text
Authentication + transport body limit
  → allowlist multipart media type
  → parse multipart với quota part-count/byte-size
  → validate part names và part schema
  → inspect file type + nội dung theo contract
  → sinh private storage key phía server
  → kiểm tra quyền + scan + transaction
  → lưu metadata và audit
```

Không dùng raw `filename` để mở/ghi tệp. Nếu file là XML/SVG/Office/PDF, những processor sau còn cần giới hạn external resources, depth/size, URI loading và sandbox khi cần; chặn traversal hoặc Content-Type đúng **chưa giải quyết parser vulnerabilities downstream**.

### 12.2. JSON trong một multipart part

Nếu file upload có part `metadata` chứa JSON, hãy:

1. Chỉ nhận tên part đã khai báo.
2. Giới hạn độ dài/bytes của metadata.
3. Xác định part Content-Type và một JSON parser cụ thể theo contract.
4. Validate metadata schema, role/tenant, no unknown privileged fields.
5. Không cho client override `storageKey`, `tenantId`, `isAdmin` hoặc file path.
6. Chỉ commit file/DB sau khi mọi bước validate/scan/authz cần thiết đạt.

### 12.3. MIME đúng không chứng minh nội dung an toàn

Một file có header `image/png` có thể không phải PNG hợp lệ; một file có magic bytes hợp lệ vẫn có thể chứa metadata nguy hiểm hoặc polyglot content. Với upload binary, cần decoder/file-format validation, giới hạn resource, antivirus/scanning nếu cần, private storage và response headers đúng khi phục vụ file.

## 13. Content-Type, CORS và CSRF: không được lẫn lộn

### 13.1. Vì sao fallback `text/plain` có thể làm lộ một đường CSRF

Browser có thể gửi một số cross-origin requests dạng **simple request** mà không cần CORS preflight, trong đó Content-Types safelisted gồm các form types và `text/plain` trong điều kiện cụ thể.

Nếu server coi `text/plain` chứa bytes giống JSON là JSON hợp lệ, một API dùng cookies/session có thể vô tình nhận những request cross-origin mà nhà phát triển kỳ vọng browser sẽ preflight đối với `application/json`.

**Không chấp nhận `text/plain` như JSON chỉ để né CORS preflight.** Hãy sửa CORS configuration đúng origins/credentials/methods/headers và giữ API contract.

### 13.2. Content-Type validation không phải CSRF protection

Còn cần:

- Anti-CSRF token hoặc cơ chế tương đương theo threat model khi authentication dùng cookies.
- SameSite cookie configuration hợp lý.
- Origin/Referer verification phù hợp cho sensitive actions.
- Không cho credentials đi qua các origins ngoài danh sách được duyệt.
- Object/action authorization không phụ thuộc origin.

CORS chủ yếu kiểm soát **khả năng truy cập response và một số điều kiện gửi request từ scripts trong browser**, không phải xác thực người dùng hay chống CSRF đầy đủ.

### 13.3. Không dựa vào request Content-Type để xác minh nguồn

`Content-Type: application/json` có thể được gửi bởi mọi HTTP client, không chỉ ứng dụng frontend của bạn. Nó **không có giá trị xác thực** nguồn gửi hoặc quyền trên resource. Một attacker dùng công cụ HTTP có thể tạo header tùy ý.


## 14. Request nén, body framing và sự nhất quán giữa các parser

### 14.1. Giới hạn cả compressed và decompressed bytes

```http
POST /api/import
Content-Type: application/json
Content-Encoding: gzip
```

Nếu ứng dụng hỗ trợ gzip, một compressed body nhỏ có thể bung thành dữ liệu rất lớn. Chỉ giới hạn `Content-Length` của dữ liệu nén là chưa đủ.

Cần:

- Giới hạn **compressed bytes** trước giải nén.
- Giới hạn **decompressed bytes** ngay trong quá trình giải nén.
- Giới hạn CPU/time/concurrency và compression ratio nếu threat model cần.
- Tránh proxy giải nén một lần rồi middleware giải nén lần nữa vì không thống nhất `Content-Encoding`.
- Xác minh chữ ký webhook trên đúng bytes theo hợp đồng provider.
- Khi gzip/coding invalid, **fail closed**, không thử parser/decoder khác.
- Nếu không cần gzip, từ chối unsupported content coding và tắt auto inflate ở parser.

### 14.2. Content-Length/Transfer-Encoding là tầng khác

`Content-Length` và `Transfer-Encoding` mô tả HTTP message framing, **không phải** media type. Chỉ kiểm tra Content-Type không tự chống HTTP request smuggling/desync khi gateway và backend hiểu khác nhau về ranh giới request.

Cần dùng HTTP server/proxy được cập nhật, từ chối framing mâu thuẫn theo chuẩn, xem xét HTTP/2 → HTTP/1.1 translation, và kiểm thử trên edge. **Media type validation chỉ bảo vệ parser selection**, không thay HTTP framing hardening.

### 14.3. Nested parsing là một trust boundary mới

Ví dụ một form field chứa JSON string:

```text
outer request: application/x-www-form-urlencoded
  -> form parser
  -> field "payload" chứa JSON text
  -> JSON.parse(field)
  -> business action
```

Nếu API thực sự hỗ trợ “JSON bên trong form”, cần schema, byte limit và parser riêng cho nested field, sau đó authz. Không vô tình cho client “đi vòng” vào một parser khác chỉ vì field có vẻ chứa JSON.

### 14.4. Thiếu Content-Type phải được kiểm thử

Một số framework có thể parse JSON khi header vắng mặt hoặc body có hình dạng JSON. Nếu contract yêu cầu JSON media type tường minh, **missing header phải bị reject** ở middleware. Đừng dựa vào behavior của official frontend client.

## 15. Response Content-Type và `nosniff`

Đến đây chúng ta tập trung vào **request** Content-Type. **Response** Content-Type cũng có vai trò riêng vì browser có thể xử lý response trong HTML/script/style contexts.

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Content-Type-Options: nosniff
Cache-Control: private, no-store

{"accepted":true}
```

`X-Content-Type-Options: nosniff` giúp hạn chế browser tự đoán loại response trong một số ngữ cảnh (đặc biệt script/style), nhưng **không validate request Content-Type** và không thay XSS phòng vệ.

Nếu server phản chiếu nội dung do user tạo ra dưới `Content-Type: text/html`, browser có thể parse thành markup/script. Nếu chỉ cần text, dùng `text/plain`; với file download, dùng `Content-Disposition: attachment` và tách private storage/origin phù hợp. Với HTML thực sự, dùng **contextual output encoding/sanitization**.

Đừng nhầm `Content-Type` của request với `Accept` của response. Ví dụ một JSON POST có thể kèm `Accept: application/problem+json` để muốn nhận lỗi theo problem details; điều đó không biến request sang JSON Patch hoặc XML.

## 16. JSON Patch, GraphQL, form và protocol-specific semantics

### 16.1. JSON Patch không phải CreateOrder JSON

```http
PATCH /api/profile
Content-Type: application/json-patch+json

[
  {"op":"replace","path":"/displayName","value":"Mai"}
]
```

JSON Patch chứa các operation names và JSON Pointer paths. Cần allowlist `op` và `path`, tránh cho user sửa `/isAdmin`, `/tenantId` hoặc field ngoài quyền, giới hạn số operations, kiểm tra transaction/atomicity và validate schema. **Một JSON parser bình thường không tự bảo vệ patch semantics**.

### 16.2. JSON Merge Patch có ngữ nghĩa riêng

```http
PATCH /api/profile
Content-Type: application/merge-patch+json

{"displayName":null}
```

`null` và missing field có ý nghĩa riêng với JSON Merge Patch. Không tự coi các subtype `+json` có cùng business contract chỉ vì đều được parse thành JSON values.

### 16.3. GraphQL nằm bên trong JSON transport

```http
POST /graphql
Content-Type: application/json

{"query":"query Viewer { viewer { id } }"}
```

Content-Type ở đây chọn JSON parser cho HTTP envelope; field `query` còn chứa **GraphQL language** cần GraphQL syntax/schema validation, depth/complexity/aliases/variables budgets và field/object authorization. Không tự cho phép mọi vendor media type hay `application/graphql` nếu transport không hỗ trợ.

### 16.4. Form-urlencoded có nhiều semantics khác JSON

```http
POST /api/login
Content-Type: application/x-www-form-urlencoded

username=demo&password=example
```

Khi hỗ trợ form, xác định duplicate keys, nested notation theo thư viện, percent decoding, charset, parameter counts và CSRF. Không dùng form parser như fallback cho JSON syntax lỗi.

### 16.5. Những parser khác có ranh giới riêng

- **XML:** ngăn external entities/DTD/resource loading khi không cần.
- **YAML:** dùng safe loader, không cho object constructors tùy ý.
- **CSV:** có dialect/quoting, kích thước, schema; khi xuất sang spreadsheet còn có formula injection.
- **JSON:** không cho polymorphic `@class`/`$type` chọn arbitrary runtime classes.
- **Tất cả:** parsed values vẫn không được đưa vào SQL/NoSQL, LDAP, XPath, shell, template hoặc HTML mà thiếu bảo vệ theo sink.

## 17. Case study: API đặt hàng hỗ trợ JSON sai cách

Hệ thống có API:

```http
POST /api/orders
Content-Type: application/json

{"productId":"p-1001","quantity":2}
```

Do một client cũ gặp lỗi, developer thêm fallback:

```js
// KHÔNG AN TOÀN: fallback parser không phụ thuộc media type.
let data;
try {
  data = JSON.parse(rawBody);
} catch {
  data = parseForm(rawBody);
}
createOrder(data);
```

**Vấn đề:** JSON malformed có thể bị parse thành form; `text/plain` có thể được sniff như JSON; các parsers xử lý duplicate keys/numeric coercion khác nhau; authz/schema có thể được áp sai đường.

### 17.1. Luồng thay thế

```mermaid
flowchart TD
    A["Incoming HTTP"] --> B["Gateway: bytes/rate/framing"]
    B --> C["Authn"]
    C --> D{"Request Content-Type?"}
    D -->|"application/json"| E["Bounded JSON parser"]
    D -->|"Other/missing"| X["415/400 reject"]
    E --> F{"Valid JSON?"}
    F -->|"No"| Y["400 reject"]
    F -->|"Yes"| G["Typed CreateOrder schema"]
    G --> H{"Field/type validation?"}
    H -->|"No"| Z["422/400 reject"]
    H -->|"Yes"| I["Product/tenant authz"]
    I --> J["Transaction + business limits"]
```

Nếu thật sự cần form client, dùng **route riêng** hoặc allowlist hai media types một cách tường minh, mỗi type có parser/schema riêng rồi map tới DTO chung, không dùng fallback khi parse thất bại.

### 17.2. Kiểm tra side effects

Với các request sai media type/syntax/schema, test phải xác minh **không có DB write, payment request, queue publish hoặc email send** xảy ra. Trả `415` sau khi đã enqueue order là lỗi dù public response đúng mã.

Các counters `dbWrites=0`, `paymentCalls=0`, `queuePublishes=0` chỉ có ý nghĩa nếu được đo bằng instrumentation thật, không phải gán cố định trong fake log.

### 17.3. Tình huống upload cùng hệ thống

Endpoint `POST /api/orders/:id/attachments` chỉ nhận multipart, trong đó file part `application/pdf` vẫn phải được kiểm tra bytes, file limits và server-generated storage key; metadata JSON part không được override `tenantId`, `isAdmin` hoặc `orderId` đã xác thực.

**Kết luận:** mỗi endpoint có một hợp đồng media type, parser, schema và quyền độc lập; dữ liệu chỉ được thực thi thành business action **sau khi mọi ranh giới cần thiết đạt yêu cầu**.


## 18. Ma trận kiểm thử Content-type validation

Mỗi ca thử cần quan sát **HTTP response**, **parser đã được chọn**, **side effects** và **hành vi thực tế qua gateway/framework**. Không chỉ test một hàm xử lý header.

| Trường hợp | Request minh họa | Kỳ vọng cho `POST /api/orders` JSON-only |
|---|---|---|
| Header chuẩn | `Content-Type: application/json` + JSON hợp lệ | Parse JSON, validate DTO, tiếp tục authz. |
| Chữ hoa/thường | `Application/JSON` | Theo media type case-insensitive policy. |
| Charset UTF-8 | `application/json; charset=utf-8` | Chấp nhận nếu contract cho phép parameter này. |
| Charset có quote | `charset="UTF-8"` | Parse đúng parameter; chấp nhận nếu policy. |
| Charset không hỗ trợ | `charset=iso-8859-1` | 415; không transcoding tùy ý. |
| Parameter lạ | `application/json; boundary=abc` | Từ chối theo strict contract. |
| Trùng parameter | `charset=utf-8; charset=utf-16` | Không chọn một giá trị mơ hồ. |
| Content-Type malformed | Không có subtype hoặc quote sai | 400/415 theo contract, không parse fallback. |
| Duplicate Content-Type | Hai giá trị mâu thuẫn | Reject tại edge/gateway hoặc app khi còn thông tin. |
| Header thiếu | Có JSON bytes nhưng không có Content-Type | Reject nếu endpoint đòi khai báo media type. |
| Media type `text/plain` | JSON-looking bytes | 415, không sniff thành JSON. |
| Media type `application/xml` | XML bytes | 415; XML parser không được chạy. |
| Form-urlencoded | `productId=p&quantity=2` | 415; không dùng form parser. |
| Multipart | `multipart/form-data` | 415 ở JSON-only endpoint. |
| Vendor JSON lạ | `application/vnd.unknown+json` | 415 nếu không trong allowlist. |
| JSON Patch type | `application/json-patch+json` | 415 ở CreateOrder; không chạy patch processor. |
| Problem JSON type | `application/problem+json` | 415 ở CreateOrder nếu không hỗ trợ request type đó. |
| Octet stream | `application/octet-stream` | 415; không đoán JSON từ bytes. |
| JSON syntax lỗi | `application/json` + `{` | 400, không retry form/XML parser. |
| JSON root array | `[]` | 422/400 schema theo contract. |
| JSON root null | `null` | 422/400 schema, không tạo object. |
| JSON field sai kiểu | `quantity: "2"` | Reject nếu schema strict integer. |
| JSON unknown field | `isAdmin: true` | Reject theo DTO policy; không mass-assign. |
| JSON duplicate key | Hai `quantity` khác nhau | Reject nếu parser policy yêu cầu, không collapse âm thầm. |
| Nonstandard JSON token | `NaN` hoặc `Infinity` | Reject theo chuẩn JSON parser strict. |
| JSON invalid UTF-8 | Byte sequence sai UTF-8 | 400, không Latin-1 fallback. |
| JSON UTF-8 BOM | BOM ở đầu body | Behavior được quy định và kiểm thử, không tự suy. |
| Empty body | Content-Type JSON nhưng không có bytes | Lỗi thiếu/invalid body nếu route yêu cầu. |
| Body quá lớn | Vượt request byte quota | 413, không cấp phát vô hạn. |
| JSON nesting quá sâu | Array/object quá sâu | Depth/node/time/resource limits. |
| Gzip không hỗ trợ | `Content-Encoding: gzip` | 415; không tự inflate. |
| Gzip được hỗ trợ | Compressed bytes đúng format | Caps compressed/decompressed, parse JSON sau decode. |
| Compression bomb nhỏ test | Decompression vượt quota thấp | Từ chối trước memory blowup. |
| Proxy đã gộp headers | Duplicate upstream bị normalize | Edge từ chối, app không nhìn bản khác. |
| HTTP framing mâu thuẫn | `Content-Length`/framing sai | HTTP server/gateway reject theo protocol. |
| Webhook signature | Provider ký raw bytes | Signature verify trên đúng representation. |
| File upload PDF part | Part `Content-Type: application/pdf` | File bytes/type validation độc lập. |
| Cross-origin `text/plain` | Client gửi JSON-looking body | Không mở CSRF bypass do sniff. |
| Cross-tenant resource | JSON hợp lệ với ID tenant khác | Authz từ chối, không ghi DB. |
| SQL injection trong field | JSON string chứa cú pháp SQL | Database query vẫn parameterized. |
| Error message | Header/body có dữ liệu nhạy cảm | Không lộ raw body/stack/path. |
| Parser upgrade | Framework/plugin đổi semantics | Regression tests trên full HTTP path. |

### 18.1. Bộ kiểm thử phải tách nhiều tầng

**Unit:** media-type parser, charset/parameter allowlist, Pydantic/Zod/Jackson schema, JSON duplicate-key behavior.

**Integration:** gửi request qua HTTP adapter thật; đo response và xác minh parser/controller/DB không được gọi khi sai media type hoặc JSON syntax.

**End-to-end:** gửi qua chính gateway/CDN/reverse proxy đang chạy, kiểm tra duplicate headers, content coding, body size, CORS, request authentication, response content type và monitoring.

Một unit test khẳng định `"APPLICATION/JSON".toLowerCase() === "application/json"` không đủ để chứng minh ứng dụng từ chối duplicate Content-Type tại proxy.

## 19. Python tests: media type, JSON syntax và schema

Dùng FastAPI route `/api/orders` ở mục 9. Những ví dụ sau dùng `pytest` và `TestClient` để minh họa, **không được chạy trong bước viết Markdown này**.

### 19.1. Request hợp lệ và những media types không hỗ trợ

```python
import pytest
from fastapi.testclient import TestClient

from app import app, MAX_BODY_BYTES

client = TestClient(app)

VALID = b'{"productId":"p-1001","quantity":2}'

@pytest.mark.parametrize(
    "content_type,expected",
    [
        ("application/json", 200),
        ("Application/JSON", 200),
        ("application/json; charset=utf-8", 200),
        ("text/plain", 415),
        ("application/xml", 415),
        ("application/octet-stream", 415),
        ("application/problem+json", 415),
        ("application/json-patch+json", 415),
        ("application/json; charset=iso-8859-1", 415),
        ("application/json; boundary=abc", 415),
    ],
)
def test_media_type_policy(content_type, expected):
    response = client.post(
        "/api/orders",
        content=VALID,
        headers={"Content-Type": content_type},
    )
    assert response.status_code == expected

def test_missing_content_type_rejected():
    response = client.post(
        "/api/orders",
        content=VALID,
    )
    assert response.status_code == 415
```

**Lưu ý:** `TestClient`/HTTP client có thể tự thêm headers tùy cách truyền `data`/`json`; dùng `content=bytes` và kiểm tra thực tế request headers khi test missing header. Với end-to-end, cần raw HTTP fixture hoặc test runner không tự thêm media type.

### 19.2. JSON malformed, duplicate keys và schema

```python
@pytest.mark.parametrize(
    "body,expected",
    [
        (b"{", 400),
        (b"", 400),
        (b"not json", 400),
        (b'{"productId":"p-1","quantity":NaN}', 400),
        (b'{"productId":"p-1","quantity":2,"quantity":3}', 400),
        (b'{"productId":"p-1","quantity":"2"}', 422),
        (b'{"productId":"p-1","quantity":2,"isAdmin":true}', 422),
        (b"[]", 422),
        (b"null", 422),
    ],
)
def test_invalid_json_or_schema(body, expected):
    response = client.post(
        "/api/orders",
        content=body,
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == expected

def test_invalid_utf8_is_not_transcoded():
    response = client.post(
        "/api/orders",
        content=b"\xff",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 400

def test_body_limit():
    response = client.post(
        "/api/orders",
        content=b" " * (MAX_BODY_BYTES + 1),
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 413
```

Các test trên kiểm tra **body parser + schema policy** ở endpoint mẫu. Một library có behavior khác với duplicates/nonstandard numbers có thể cần cấu hình tương ứng trước khi các assertion đúng; đừng điều chỉnh expected thành “thành công” chỉ để test xanh mà không xem threat model.

### 19.3. Parser side effects phải bằng 0 khi bị từ chối

Trong một service thực, tạo fake DB/payment/queue counters:

```python
# Pseudocode integration test; cần harness thực:
response = send_request(
    content_type="text/plain",
    body=b'{"productId":"p-1","quantity":2}',
)

assert response.status_code == 415
assert fake_db.write_count == 0
assert fake_payment.call_count == 0
assert fake_queue.publish_count == 0
```

Một HTTP 415 đơn lẻ **không chứng minh** middleware chưa ghi DB. Đặt instrumentation tại downstream business actions và gửi request qua full route.

### 19.4. Integration test duplicate headers và HTTP framing

Một high-level HTTP client có thể tự chuẩn hóa hoặc gộp header, khiến **không thể tạo chính xác request có duplicate Content-Type** trong unit test. Trong môi trường test được cấp phép, dùng công cụ HTTP fixture/proxy test phù hợp để xác minh edge xử lý và backend nhận gì.

Mục tiêu là chứng minh **reject hoặc thống nhất representation**; không cần thử kỹ thuật khai thác request smuggling trên production. Với framing ambiguity, dùng bộ kiểm thử giao thức an toàn trên staging và kiểm tra HTTP server/proxy vendor guidance.

### 19.5. Test webhook riêng

- Signature hợp lệ trên raw bytes có whitespace/key order khác nhau.
- Signature sai hoặc timestamp hết hạn.
- Duplicate event ID / retry delivery.
- Gzip/coding theo hợp đồng provider.
- Content-Type không nằm trong danh sách đối tác công bố.
- Body/schema lỗi, không có DB/queue side effect.
- Không log raw secrets/signature hoặc payload PII.

## 20. Observability và vận hành

Một dashboard có thể phân biệt:

| Metric | Ý nghĩa |
|---|---|
| `api_requests_total{route,result}` | Số request và kết quả theo route. |
| `api_input_rejected_total{code}` | Số request bị từ chối theo lỗi chuẩn hóa. |
| `api_media_type_rejected_total{route}` | Mức độ client gửi sai media type. |
| `api_json_parse_error_total` | Tần suất malformed JSON. |
| `api_body_too_large_total` | Số request vượt byte quota. |
| `api_request_body_bytes` | Phân phối kích thước input. |
| `api_decompression_rejected_total` | Lỗi compressed/decompressed budget. |
| `api_schema_rejected_total` | Data sai schema sau parse. |
| `api_parser_configuration_failure_total` | Parser/hook security config lỗi. |

Không dùng raw `Content-Type`, `Content-Disposition`, arbitrary filename, exception text hoặc request body làm metric labels vì dễ tạo high cardinality và data leakage.

### 20.1. Khi lỗi 415 tăng sau deploy

- Kiểm tra official client có thêm `charset` hoặc vendor media type mới không.
- Xác minh proxy có thay header hoặc middleware ordering không.
- So sánh với **media type contract** đã công bố.
- Cập nhật allowlist **chỉ nếu nghiệp vụ thực sự hỗ trợ parser/schema tương ứng**.
- Không bật sniffing/fallback để “làm cho dashboard xanh”.
- Nếu parser feature không hỗ trợ security config, **fail closed** và alert.

### 20.2. Khi JSON parse errors tăng

- Kiểm tra encoding và charset policy, không auto convert tùy ý.
- Xem có client gửi form/XML nhưng khai báo JSON không.
- Kiểm tra body limit và request framing.
- Không log toàn bộ raw payload để debug; chỉ log metadata/correlation ID, dùng môi trường kiểm thử riêng khi cần nội dung mẫu.
- Không retry vô hạn malformed JSON ở queue; phân biệt lỗi input cố định với lỗi hạ tầng tạm thời.


## 21. Những hiểu lầm thường gặp

### “Header application/json là bằng chứng body an toàn”

Không. Header chỉ là lời khai của client. JSON có thể malformed, sai UTF-8, root sai schema, chứa duplicate keys hoặc dữ liệu gây injection ở SQL/template/shell downstream.

### “Accept application/json kiểm tra được request JSON”

Không. `Accept` liên quan response. `Content-Type` mới mô tả request representation; `Content-Encoding` mô tả content coding như gzip.

### “Đọc được bằng JSON parser là đủ”

Không. Một JSON value có thể là `null`, array, number hoặc string, không phải DTO mong muốn. Một object có thể chứa unknown privileged keys hoặc ID ngoài tenant.

### “Đếm body bytes dựa Content-Length là đủ”

Không. Chunked requests, gateway buffering hoặc gzip decompression có thể khiến memory/CPU vượt mức. Cần giới hạn trong quá trình nhận và khi giải nén.

### “Có thể chấp nhận mọi subtype +json”

Không. Syntax JSON không đảm bảo cùng semantics: JSON Patch, Merge Patch và vendor documents có các hành động khác nhau.

### “Thêm text/plain fallback chỉ là cải thiện UX”

Không. Đây có thể là một đường bypass content-type policy, tạo parsing differential, và trong browser/cookie-based API có thể làm tăng bề mặt CSRF qua simple requests.

### “Pydantic/Jackson/Express tự đảm bảo strict Content-Type”

Không nhất thiết. Cần kiểm tra media-type handling của framework/converter và thứ tự middlewares, đặc biệt khi request không có header hoặc app bật các parser khác.

### “CORS hoặc nosniff thay Content-Type validation”

Không. CORS là chính sách browser cross-origin, `nosniff` chủ yếu liên quan response; cả hai không phải request parser allowlist.

### “Webhook HMAC có nghĩa dữ liệu hợp lệ và được phép”

Không. Chữ ký có thể chứng minh nguồn/integrity theo protocol, nhưng không tự xác minh schema, object permissions, rate limit hoặc replay.

### “415 thì chắc chắn không có side effect”

Không thể khẳng định nếu không đo. Một middleware có thể đã parse/ghi DB trước khi router trả lỗi. Cần test tại chỗ thực hiện side effects.

## 22. Bài tập tự đánh giá

### Bài A — JSON bytes dưới text/plain

```http
POST /api/orders
Content-Type: text/plain

{"productId":"p-1","quantity":2}
```

**Câu hỏi:** endpoint JSON-only nên làm gì?

**Đáp án:** Từ chối `415`, không sniff bytes rồi tự coi là JSON. Nếu hỗ trợ text/plain thật sự phải có contract/parser/schema riêng.

### Bài B — UTF-8 có parameter

```http
Content-Type: Application/JSON; charset="UTF-8"
```

**Đáp án:** Đây có thể là header phù hợp nếu policy chấp nhận `charset=utf-8`. Media type type/subtype không phân biệt chữ hoa/thường; quoted parameters cần được parse đúng. Không làm raw string equality đơn giản.

### Bài C — Hai Content-Type khác nhau

Request gửi hai dòng, một `application/json` và một `application/x-www-form-urlencoded`; proxy và backend không nhìn cùng giá trị.

**Đáp án:** Từ chối ambiguous headers ở edge, thống nhất parser/normalization giữa các tầng, test đường request thật. Không tự “chọn cái đầu hoặc cuối” ở mỗi tầng một cách khác nhau.

### Bài D — JSON Patch vào CreateOrder

```http
POST /api/orders
Content-Type: application/json-patch+json

[{"op":"replace","path":"/isAdmin","value":true}]
```

**Đáp án:** CreateOrder chỉ nhận `application/json`, nên không chấp nhận type này. JSON Patch nếu được dùng ở PATCH endpoint cần operation/path allowlist, resource authorization và atomicity.

### Bài E — Multipart PDF

Part có `Content-Type: application/pdf` và `filename="invoice.pdf"`.

**Đáp án:** Đó là metadata chưa tin cậy. Cần kiểm tra file bytes/format, giới hạn bytes, tạo storage key phía server, không dùng filename làm path hoặc quyền.

### Bài F — Webhook ký raw body

Server parse JSON rồi serialize lại trước khi HMAC verification.

**Đáp án:** Bytes có thể đã thay đổi. Hãy xác minh chữ ký trên đúng bytes/representation theo provider contract, rồi parse, validate event, kiểm tra replay/idempotency/quyền.

### Bài G — Gzip và byte quota

Một body gzip 40 KB có thể giải nén thành vài MB, nhưng gateway chỉ có quota compressed 100 KB.

**Đáp án:** Cần thêm quota decompressed bytes **trong quá trình inflate**, time/CPU/concurrency budget và không double decompress.

### Bài H — JSON đúng nhưng query SQL sai

```json
{"search":"name' OR '1'='1"}
```

**Đáp án:** Content-Type validation và JSON parsing không thay parameterized SQL. Resolver phải bind value và kiểm tra query structure/tenant.

### Bài I — Header thiếu nhưng framework vẫn parse

Một API FastAPI dùng model annotation và nhận JSON khi request không có Content-Type, trái hợp đồng công bố.

**Đáp án:** Thêm explicit media-type guard trước parse, kiểm thử trên framework/runtime thực, không chỉ xem frontend official client.

### Bài J — Data ngoài tenant

Caller gửi body JSON hợp lệ với `orderId` thuộc tenant khác.

**Đáp án:** Phải từ chối theo object-level authorization. Content-Type đúng không cấp quyền hành động.

## 23. Checklist code review: Content-type validation

### Hợp đồng header

- [ ] Mỗi endpoint khai báo media-type allowlist riêng; không dựa vào parser `*/*`.
- [ ] Đã phân biệt request `Content-Type`, response `Accept` và request `Content-Encoding`.
- [ ] Dùng media-type parser có kiểm thử, không dùng substring/`startsWith` raw header.
- [ ] Case-insensitive type/subtype và quoted parameters được xử lý theo contract.
- [ ] Chính sách `charset=utf-8` được định nghĩa rõ; không tự transcoding tùy ý.
- [ ] Vendor `+json` chỉ được hỗ trợ khi có schema/semantics cụ thể.
- [ ] Missing, malformed, duplicate headers được từ chối nhất quán ở edge/app.
- [ ] Proxy và framework không chọn parser khác nhau cho cùng request.
- [ ] Bodyless/empty-body requests có hợp đồng riêng.
- [ ] Không fallback sang form/XML/YAML khi JSON syntax lỗi.

### Parser, schema và quyền

- [ ] JSON được validate syntax, UTF-8, root type và DTO fields/constraints.
- [ ] Duplicate keys, nonstandard numbers và unknown properties có policy/test rõ.
- [ ] Không mass-assign raw JSON vào model có privileged fields.
- [ ] Không cho metadata `@class`/`$type` chọn arbitrary object constructors.
- [ ] XML/YAML/multipart/file parsers được harden và có resource limits.
- [ ] Request được xác thực; object/field/action authorization áp trước side effects.
- [ ] Webhook chữ ký được xác minh trên đúng bytes theo contract, có replay/idempotency.
- [ ] Parsed data khi đi vào SQL/NoSQL/LDAP/XPath/shell/template/HTML/AI có bảo vệ theo sink mới.

### HTTP và vận hành

- [ ] Có byte limits ở gateway và application, không dựa riêng Content-Length.
- [ ] Nếu hỗ trợ gzip, có compressed/decompressed/time/CPU quotas.
- [ ] HTTP framing/duplicate headers và proxy upgrades có test riêng.
- [ ] CORS không được “sửa” bằng cách chấp nhận `text/plain` như JSON.
- [ ] Có CSRF protection phù hợp khi dùng cookie-based authentication.
- [ ] Response có Content-Type đúng; `nosniff`/download headers khi cần.
- [ ] Upload part metadata không thay content validation, storage confinement và authz.
- [ ] Error response có mã ổn định, không leak exception/body/stack trace.
- [ ] Metrics dùng enum/code ổn định thay raw Content-Type/user-controlled labels.

### Kiểm thử và thay đổi

- [ ] Unit tests bao phủ media-type case/charset/parameters/missing/unknown.
- [ ] Integration tests bao phủ JSON/form/multipart/unknown media parser selection.
- [ ] Test JSON malformed, duplicate keys, invalid UTF-8, wrong types và oversized bodies.
- [ ] Test Content-Encoding mismatch và compressed/decompressed limits.
- [ ] Test authenticated/non-authenticated và cross-tenant permissions.
- [ ] Test rejected requests không gây DB/queue/payment/network side effect.
- [ ] Có full-path tests qua reverse proxy, gateway/CDN và client transports được hỗ trợ.
- [ ] Khi nâng framework/converter/proxy, chạy lại content-type/security regressions.
- [ ] Không tắt kiểm tra để giảm lỗi 415 mà chưa đánh giá yêu cầu client và bề mặt parser mới.

## 24. Cách triển khai chính sách theo từng giai đoạn

1. **Kiểm kê:** endpoints, business actions, body formats, parser middlewares, gateway và clients đang dùng.
2. **Định nghĩa hợp đồng:** với từng route, allowlist media types, charset/parameters, coding, body required và response taxonomy.
3. **Cưỡng chế ở edge:** request size, duplicates, framing, timeout/rate, TLS và proxy policy.
4. **Cưỡng chế ở application:** kiểm tra Content-Type trước parser, chọn đúng parser theo endpoint, không sniff/fallback.
5. **Validation:** strict JSON/schema, unknown keys, field bounds, nested formats và object authorization.
6. **Resource protection:** compressed/decompressed quotas, parser depth/nodes/parts, connection/CPU budgets.
7. **Test toàn tuyến:** malformed bodies, wrong media type, absent/duplicate headers, compression, parser mismatch, side effects.
8. **Migrate clients:** sửa official clients hoặc cung cấp endpoint/format riêng có kiểm soát, không nới wildcard parser.
9. **Observe:** rejection metrics, client errors, policy health và regression tests sau upgrade.

Luồng tổng quát:

```text
HTTP framing + body/rate limits
  -> authentication khi cần
  -> Content-Type / Content-Encoding allowlist
  -> parser đã được chọn theo media type
  -> schema/business validation
  -> object/field/action authorization
  -> transaction/side effects
  -> response output encoding + audit
```

Thứ tự giữa authentication và media-type checking có thể thay đổi theo threat model, nhưng **không để parser có capability hoặc business side effect chạy trước các điều kiện bảo vệ bắt buộc**.

## Ghi nhớ

**Content-type validation là việc giới hạn đầu vào theo đúng hợp đồng representation của API.** `Content-Type` là lời khai của client về body, **không chứng minh bytes hợp lệ hoặc dữ liệu an toàn**. Một JSON endpoint nên chỉ đưa body tới JSON parser sau khi header/media type được kiểm tra, không tự sniff/fallback sang XML/YAML/form khi parse lỗi.

Cần phân biệt request `Content-Type` với response `Accept` và body `Content-Encoding`; xử lý charset, vendor `+json`, duplicate headers và compression nhất quán qua gateway/framework. `nosniff` chỉ bổ sung chính sách response; CORS và CSRF là các ranh giới khác.

**Sau khi media type PASS, vẫn cần JSON/schema validation, authentication, object-level authorization, parameterized downstream operations và resource quotas.** Webhook signature, multipart metadata và file MIME đều cần kiểm soát bổ sung theo protocol tương ứng.

**Bất biến cần kiểm chứng:** một request có media type không được hỗ trợ hoặc body không hợp lệ **không được chọn parser khác, gây side effect, bỏ qua phân quyền hoặc biến dữ liệu chưa tin cậy thành cú pháp thực thi ngoài ý định.**












