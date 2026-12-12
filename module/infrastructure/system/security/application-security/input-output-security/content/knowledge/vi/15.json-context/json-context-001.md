# Content-Type application/json và charset phù hợp

## Mục tiêu và phạm vi

API JSON trao đổi dữ liệu dưới dạng byte qua HTTP. Để hai phía diễn giải cùng một nội dung, server phải khai báo đúng media type trong `Content-Type`, tạo body theo encoding được giao thức quy định và để client parse bằng JSON parser. Một header nói `application/json` không thể biến byte sai encoding thành JSON hợp lệ; ngược lại, body JSON đúng nhưng bị khai báo là `text/html` hoặc `text/plain` có thể bị framework, proxy hay trình duyệt xử lý theo cách khác dự kiến.

Bài học thuộc chương **JSON context** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này tập trung thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Việc cấu hình `Content-Type` và charset đúng là một phần của ranh giới dữ liệu: nó giúp parser chọn đúng cách diễn giải, giảm lỗi chuyển mã, ngăn một số tình huống content sniffing và giữ nhất quán giữa gateway, ứng dụng và client.

Trong bài này, cần phân biệt:

- **Media type**: loại nội dung được gửi, ví dụ `application/json`.
- **Character encoding**: cách các ký tự được biểu diễn thành byte. JSON trao đổi giữa các hệ thống phải dùng UTF-8.
- **Content-Type**: metadata HTTP mô tả kiểu nội dung thực tế của message body, có thể gồm media type và các parameter được định nghĩa cho media type đó.
- **Accept**: header client dùng để nêu loại response có thể nhận; nó không mô tả encoding hoặc loại của request body.
- **Content-Encoding**: cách biểu diễn body ở tầng content coding, ví dụ gzip; đây không phải charset.

Điểm quan trọng về chuẩn: đăng ký media type `application/json` không định nghĩa parameter `charset`. RFC 8259 quy định JSON trao đổi giữa các hệ thống phải được mã hóa UTF-8; thêm `charset` vào `application/json` không thay đổi cách diễn giải của recipient tuân thủ chuẩn. Một số framework vẫn phát `application/json; charset=utf-8` vì tương thích hoặc quy ước triển khai. Điều quyết định vẫn là byte body thực sự phải là UTF-8 và hai phía phải có hợp đồng nhất quán.

## 1. JSON là văn bản được truyền bằng byte

JSON định nghĩa cú pháp dữ liệu như object, array, string, number, boolean và `null`. Khi gửi qua HTTP, nội dung đó trở thành byte. Trước khi JSON parser đọc cú pháp, byte phải được giải mã thành văn bản theo encoding phù hợp.

Ví dụ JSON text:

```json
{
  "displayName": "Nguyễn An",
  "active": true,
  "count": 3
}
```

Chuỗi `Nguyễn An` chứa ký tự ngoài ASCII. Nếu producer mã hóa bằng UTF-8, các byte của ký tự tiếng Việt được biểu diễn theo UTF-8. Nếu producer lại chuyển sang một bảng mã legacy nhưng header và client vẫn giả định UTF-8, chuỗi có thể bị lỗi dấu, bị từ chối hoặc bị diễn giải thành nội dung khác.

Phải phân biệt hai cách biểu diễn trong JSON:

- **UTF-8 bytes**: encoding của toàn bộ JSON text khi truyền qua HTTP.
- **JSON escape**: cú pháp bên trong JSON string, ví dụ `\u00E9`, biểu diễn một code point bằng sáu ký tự ASCII trong JSON text.

JSON escape không phải charset. Một JSON document có thể biểu diễn một ký tự bằng byte UTF-8 trực tiếp hoặc bằng JSON escape tương ứng; cả hai vẫn là JSON text được truyền bằng UTF-8. Không cần escape toàn bộ tiếng Việt thành `\uXXXX` để “đổi charset”.

## 2. Content-Type: khai báo đúng media type

`Content-Type` mô tả định dạng của message body. Với API trả JSON, response thường khai báo:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"message":"Xin chào"}
```

Với request JSON, client cũng nên gửi media type phù hợp:

```http
POST /api/profiles HTTP/1.1
Content-Type: application/json
Accept: application/json

{"displayName":"Nguyễn An"}
```

Không khai báo JSON body là `text/plain`, `text/html` hoặc `application/x-www-form-urlencoded` chỉ vì body được gửi dưới dạng byte hoặc có thể đọc như chuỗi. Media type cần mô tả nội dung thực tế để middleware và parser áp dụng đúng quy tắc.

### 2.1. Content-Type khác Accept

| Header | Hướng truyền | Ý nghĩa | Ví dụ |
| --- | --- | --- | --- |
| `Content-Type` | Mô tả body của message hiện tại | Body này thực sự thuộc loại nào? | Request body là `application/json`; response body là `application/json`. |
| `Accept` | Client gửi tới server | Client có thể nhận loại response nào? | `Accept: application/json`. |

`Accept: application/json` không biến request body thành JSON và cũng không cho server biết charset của request. Một request có thể gửi JSON và mong response JSON, nên có cả hai header. Nếu server không hỗ trợ media type client yêu cầu, nó có thể trả `406 Not Acceptable` theo chính sách content negotiation. Nếu server không hỗ trợ media type của request body, phản hồi phù hợp thường là `415 Unsupported Media Type`.

### 2.2. application/json và các media type liên quan

`application/json` là media type phổ biến cho JSON. Một số API dùng media type có hậu tố cấu trúc `+json`, ví dụ:

- `application/problem+json` cho lỗi theo định dạng Problem Details.
- `application/vnd.example.profile+json` cho một định dạng JSON riêng của nhà cung cấp.

Không nên kiểm tra header bằng phép tìm chuỗi con như `contentType.includes("json")`. Hãy parse media type và so sánh chính xác theo chính sách endpoint. Nếu endpoint hỗ trợ một tập media type JSON, liệt kê rõ các loại được phép, bao gồm các subtype `+json` nếu thực sự hỗ trợ.

Không tự động chấp nhận mọi media type chỉ vì tên có chữ `json`. Một endpoint chỉ nhận `application/json` có thể từ chối `text/json` hoặc loại tùy chỉnh không nằm trong hợp đồng.

### 2.3. Xử lý header thiếu, sai hoặc mơ hồ

Ở ranh giới API:

- Quy định endpoint có bắt buộc `Content-Type` hay không. Với endpoint nhận JSON, thường nên yêu cầu media type JSON được hỗ trợ.
- Parse header theo cú pháp HTTP; media type không phân biệt chữ hoa/thường, nhưng không dùng so khớp chuỗi thô thiếu kiểm soát.
- Từ chối media type không được hỗ trợ bằng `415` trước khi gọi JSON parser.
- Xử lý rõ parameter không được hỗ trợ. Nếu hợp đồng chỉ nhận UTF-8, không cho client chọn một charset legacy khác.
- Từ chối header `Content-Type` trùng lặp hoặc mâu thuẫn nếu proxy và ứng dụng có thể diễn giải khác nhau.
- Không đoán media type từ nội dung body hoặc phần mở rộng file khi endpoint đã có hợp đồng cố định.

Nếu endpoint nhận nhiều loại body, dùng parser riêng cho từng media type và chỉ bật loại thật sự cần. Không thử JSON, XML, form và text lần lượt cho tới khi một parser thành công; cách fallback tùy tiện có thể tạo khác biệt giữa các tầng.

## 3. Charset của application/json

### 3.1. UTF-8 là encoding cho JSON trao đổi

RFC 8259 quy định JSON được trao đổi giữa các hệ thống phải được mã hóa UTF-8. Do đó:

- Producer cần serialize JSON thành UTF-8 bytes.
- Consumer cần đọc JSON theo UTF-8, không phụ thuộc encoding mặc định của hệ điều hành hoặc locale.
- Không dùng `ISO-8859-1`, Windows-1252, Shift_JIS hoặc charset tùy ý cho JSON API liên hệ thống.
- Không tự suy đoán encoding bằng cách thử nhiều bảng mã cho tới khi văn bản trông có vẻ đọc được.

Định dạng JSON có thể biểu diễn ký tự Unicode trực tiếp hoặc bằng escape `\uXXXX`; điều đó không thay đổi yêu cầu encoding của JSON text trên wire. Một JSON document chỉ chứa ASCII do escape toàn bộ ký tự Unicode vẫn nên được truyền theo hợp đồng UTF-8.

### 3.2. Có nên thêm charset=utf-8 vào Content-Type?

Đăng ký `application/json` không định nghĩa parameter `charset`. Theo RFC 8259, thêm parameter này không có tác dụng đối với recipient tuân thủ chuẩn. Vì vậy, response gọn và đúng hợp đồng có thể là:

```http
Content-Type: application/json
```

Nhiều framework hoặc hệ thống cũ phát:

```http
Content-Type: application/json; charset=utf-8
```

Đây là quy ước tương thích phổ biến, nhưng không được dùng parameter này để cho phép JSON API chuyển sang encoding khác. Nếu framework tự thêm `charset=utf-8`, hãy xác minh body thật sự là UTF-8 và client xử lý ổn định. Nếu thiết kế API mới, ưu tiên media type `application/json` và ghi rõ trong tài liệu rằng body dùng UTF-8.

Nếu client gửi `charset=iso-8859-1` trong khi endpoint yêu cầu JSON UTF-8, không chuyển byte sang Latin-1 chỉ để làm theo header. Hãy áp dụng hợp đồng nhất quán: có thể từ chối parameter không hỗ trợ hoặc chấp nhận parameter UTF-8 theo quy ước tương thích; tuyệt đối không để một tầng dùng UTF-8 còn tầng khác dùng charset khác.

### 3.3. Charset của JSON khác charset của HTML

HTML thường khai báo encoding trong HTTP `Content-Type` hoặc metadata của tài liệu HTML, ví dụ `text/html; charset=utf-8`. Quy tắc charset của HTML không nên được áp dụng máy móc cho `application/json`.

Ví dụ:

```http
Content-Type: text/html; charset=utf-8
```

là một khai báo có ý nghĩa cho HTML. Còn JSON API nên dùng `application/json` với byte UTF-8. Không dùng `text/html; charset=utf-8` để gửi JSON chỉ vì nội dung có dấu tiếng Việt; browser có thể xử lý body như HTML và tạo thêm rủi ro khi hiển thị.

## 4. BOM và byte sequence không hợp lệ

### 4.1. UTF-8 BOM

UTF-8 BOM là ba byte `EF BB BF` ở đầu file. RFC 8259 quy định generator không được thêm BOM vào JSON text được truyền qua network. Parser có thể bỏ qua BOM vì lý do tương tác, nhưng ứng dụng không nên dựa vào việc mọi parser đều xử lý giống nhau.

Đối với API JSON:

- Serializer nên phát JSON UTF-8 không có BOM.
- Consumer nên dùng JSON parser hoặc decoder theo chuẩn; không tự cắt ba byte đầu của mọi payload một cách mù quáng.
- Nếu hệ thống cần chấp nhận BOM từ file import legacy, chỉ làm trong luồng import có hợp đồng riêng và kiểm thử rõ; không tự mở rộng quy tắc đó cho API network.

### 4.2. UTF-8 không hợp lệ

Byte sequence không hợp lệ theo UTF-8 không tạo thành JSON text hợp lệ theo encoding bắt buộc. Ví dụ sequence bị cắt, continuation byte đứng riêng, overlong encoding hoặc byte biểu diễn surrogate cần được xử lý rõ ràng.

Với request JSON, nên từ chối dữ liệu UTF-8 không hợp lệ thay vì âm thầm thay bằng `U+FFFD` rồi tiếp tục xác thực hoặc ghi dữ liệu. Việc thay thế có thể làm hai payload byte khác nhau trở thành cùng một chuỗi, gây sai khác ở tên tài khoản, khóa, đường dẫn hoặc log.

Không dùng fallback charset tùy tiện. Nếu decoder báo lỗi, trả lỗi request có cấu trúc, ghi log đã redacted và không để stack trace hoặc byte payload thô lộ ra client.

### 4.3. Phân biệt lỗi encoding và lỗi JSON

Đây là hai bước khác nhau:

1. **Decode bytes**: chuyển byte UTF-8 thành Unicode text. Nếu byte không hợp lệ, đây là lỗi encoding.
2. **Parse JSON**: kiểm tra text có tuân theo cú pháp JSON hay không. Nếu dấu ngoặc, dấu nháy hoặc token sai, đây là lỗi JSON.

Ví dụ body có byte UTF-8 hợp lệ nhưng chứa `{name: 'An'}` là lỗi cú pháp JSON vì tên key và string dùng dấu nháy đơn. Ngược lại, body có JSON-looking bytes nhưng một sequence UTF-8 sai phải bị từ chối ở bước decode trước khi JSON parser xử lý.

Phân biệt lỗi giúp API trả mã lỗi phù hợp, telemetry có nguyên nhân rõ và test bao phủ đúng parser boundary.

## 5. Content-Encoding không phải charset

HTTP có header `Content-Encoding` để mô tả content coding được áp dụng lên body, ví dụ gzip hoặc br. Đây là lớp nén/biến đổi payload, khác với encoding ký tự.

Ví dụ:

```http
Content-Type: application/json
Content-Encoding: gzip
```

Body được nén bằng gzip nhưng nội dung sau khi giải nén vẫn là JSON UTF-8. Luồng xử lý tổng quát:

```text
HTTP bytes
   │
   ▼
Giải content coding (gzip/br) nếu có
   │
   ▼
Byte JSON theo UTF-8
   │
   ▼
UTF-8 decode nghiêm ngặt
   │
   ▼
JSON parse
   │
   ▼
Schema validation + authorization
```

Đặt `charset=utf-8` không giải nén gzip; `Content-Encoding: gzip` cũng không thay đổi charset. Không dùng nhầm hai header.

Nén cũng tạo rủi ro tài nguyên: body nhỏ sau nén có thể giải nén thành payload lớn. Giới hạn cả kích thước truyền, kích thước sau giải nén, thời gian xử lý và độ sâu/độ lớn cấu trúc JSON. Đừng chỉ dựa vào `Content-Length` của body nén.

## 6. Xử lý request JSON an toàn

Một pipeline nhận JSON nên có thứ tự và giới hạn rõ ràng:

1. **Giới hạn ở gateway/server**: giới hạn tổng byte, tốc độ đọc, thời gian và kích thước sau giải nén.
2. **Kiểm tra media type**: xác nhận `Content-Type` thuộc tập JSON được endpoint hỗ trợ.
3. **Xử lý content coding**: chỉ giải nén các coding được hỗ trợ và giới hạn output.
4. **Decode UTF-8**: dùng decoder nghiêm ngặt hoặc parser framework bảo đảm hành vi tương đương.
5. **Parse JSON**: từ chối cú pháp sai, cấu trúc quá sâu hoặc payload vượt giới hạn.
6. **Validate schema**: kiểm tra kiểu, trường bắt buộc, trường dư, độ dài, miền giá trị và quan hệ giữa các trường.
7. **Authorization**: kiểm tra actor đã xác thực có quyền thao tác trên tài nguyên và tenant đích.
8. **Business logic**: chỉ ghi các trường được phép qua DTO/parameterized query và transaction phù hợp.

Ví dụ Express/Node.js minh họa:

```ts
app.post("/api/profiles", async (req, res) => {
  // Middleware trước route phải giới hạn body và parse đúng JSON UTF-8.
  if (!req.is("application/json")) {
    return res.status(415).json({ error: "unsupported_media_type" });
  }

  const actor = requireAuthenticatedPrincipal(req);
  const input = validateProfileRequest(req.body);
  await authorize(actor, "profile:update", input.profileId);

  const result = await updateProfile(actor, input);
  return res.status(200).type("application/json").json(result);
});
```

`req.is()` và middleware body parser phụ thuộc phiên bản/cấu hình Express; đây là ví dụ về luồng, không phải cấu hình parser đầy đủ. Trong production, cấu hình parser chỉ nhận JSON, giới hạn `limit`, xác minh UTF-8 theo hành vi parser và xử lý lỗi parse ở error middleware. Không cho middleware đọc cùng body theo các charset khác nhau.

### 6.1. Mã lỗi và phản hồi

API có thể phân biệt các lỗi ở ranh giới:

| Tình huống | Phản hồi thường dùng | Ý nghĩa |
| --- | --- | --- |
| Media type không hỗ trợ | `415 Unsupported Media Type` | Endpoint không nhận loại body được gửi. |
| Body quá lớn | `413 Content Too Large` | Request vượt giới hạn kích thước. |
| UTF-8 không hợp lệ hoặc JSON sai cú pháp | `400 Bad Request` | Body không thể được parse theo hợp đồng. |
| JSON hợp lệ nhưng schema sai | `400` hoặc `422` theo hợp đồng API | Cấu trúc/giá trị không thỏa quy tắc endpoint. |
| Actor không có quyền | `403 Forbidden` hoặc phản hồi che giấu tài nguyên theo policy | Dữ liệu hợp lệ không đồng nghĩa thao tác được phép. |

Không trả lại body thô, byte lỗi, đường dẫn file nội bộ, stack trace hoặc chi tiết parser cho client. Dùng mã lỗi ổn định và log chi tiết đã redacted.

## 7. Tạo response JSON an toàn

Server nên dùng JSON serializer của framework thay vì tự nối chuỗi. Serializer tạo JSON text; lớp response phải phát byte UTF-8 và khai báo đúng `Content-Type`.

```ts
res
  .status(200)
  .set("Content-Type", "application/json")
  .set("X-Content-Type-Options", "nosniff")
  .send(JSON.stringify({ message: "Xin chào", active: true }));
```

Ví dụ dùng `JSON.stringify()` để minh họa; trong ứng dụng thực tế ưu tiên API `res.json()` hoặc response serializer chính thức để giữ thống nhất header, encoding và lỗi serialize. Cần xác minh framework không chuyển body sang charset khác.

Với response JSON:

- Chỉ serialize DTO có các trường được phép công khai; không serialize trực tiếp session, ORM entity hoặc object nội bộ.
- Phát `Content-Type: application/json` và byte UTF-8.
- Không HTML-escape toàn bộ JSON trước khi serialize.
- Không nối JSON bằng chuỗi hoặc dùng JSONP để né CORS.
- Đặt cache policy phù hợp; response chứa dữ liệu cá nhân hoặc theo user thường cần `Cache-Control: private` hoặc `no-store` tùy nghiệp vụ.
- Cân nhắc `X-Content-Type-Options: nosniff` để giảm việc browser diễn giải response theo loại khác.
- Nếu response lỗi dùng `application/problem+json`, khai báo đúng media type đó và serialize theo cùng quy tắc UTF-8.

`nosniff` là lớp bảo vệ bổ sung cho cách browser xử lý nội dung; nó không sửa body sai encoding, không validate JSON và không thay thế authorization hay output encoding.

### 7.1. JSON response không phải HTML

Không trả JSON với `Content-Type: text/html` chỉ để trình duyệt dễ hiển thị. Khi response được khai báo là HTML, browser có thể parse nội dung như markup. Nếu người dùng cần xem JSON, dùng viewer hoặc client parse JSON; không thay đổi media type để tiện debug.

Ngược lại, không nghĩ rằng `Content-Type: application/json` làm dữ liệu an toàn khi ứng dụng lấy một field rồi gán vào `innerHTML`. JSON chỉ xác định format của response; khi dữ liệu được dùng trong DOM, JavaScript, URL, SQL hoặc log, sink đó vẫn cần API an toàn riêng.

### 7.2. JSON nhúng trong HTML là trường hợp khác

JSON API response riêng thường không được HTML parser xử lý như một tài liệu HTML. Nhưng nếu server chèn JSON text trực tiếp vào thẻ `script` trong HTML, HTML parser sẽ xử lý document trước và có thể nhận diện `</script>` ngay trong JSON string.

Với dữ liệu bootstrap nhúng trong HTML, cần script-safe JSON serialization để escape ký tự có thể kết thúc script element; `Content-Type: application/json` của endpoint riêng không giải quyết trường hợp inline script. Ưu tiên API JSON riêng, hoặc dùng helper serialization dành riêng cho script context.

## 8. Client gửi và nhận JSON

Client nên khai báo `Content-Type` khi gửi body JSON và `Accept` khi muốn nhận JSON:

```js
const response = await fetch("/api/profiles", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Accept": "application/json"
  },
  body: JSON.stringify({ displayName: "Nguyễn An" })
});

if (!response.ok) {
  throw new Error(`API request failed: ${response.status}`);
}

const profile = await response.json();
```

`fetch()` không tự thêm `Content-Type: application/json` chỉ vì body là một chuỗi JSON. Hãy đặt header rõ ràng. Nếu body là `FormData`, để browser tự đặt multipart boundary; không gắn `application/json` cho form data.

`response.json()` parse response body theo quy tắc Fetch. Nếu API trả sai media type hoặc byte encoding, client có thể parse lỗi hoặc hành vi khác giữa môi trường. Client có thể kiểm tra `Content-Type` để phát hiện contract mismatch, nhưng server vẫn là nơi phải bảo đảm response đúng.

Không đọc `response.text()`, đoán charset theo locale rồi tự decode bằng nhiều bảng mã. Nếu API tuân thủ JSON, response body phải là UTF-8. Với API cần hỗ trợ định dạng khác, dùng endpoint/media type riêng với parser và hợp đồng riêng.

## 9. Content-Type, browser và các kiểm soát bảo mật

### 9.1. Content sniffing

Một số client hoặc browser có thể cố đoán định dạng nội dung khi header thiếu hoặc không rõ. Việc đoán sai có thể khiến nội dung bị xử lý theo cách ngoài dự kiến. API cần phát đúng `Content-Type`; browser-facing response có thể bổ sung `X-Content-Type-Options: nosniff` để yêu cầu browser không tự sniff trong các ngữ cảnh được chuẩn hóa.

Không dựa vào `nosniff` để chấp nhận header sai. Nếu body là JSON, khai báo JSON. Nếu body là HTML, khai báo HTML. Nếu endpoint không nhận media type, từ chối trước khi parse.

### 9.2. CORS và CSRF là kiểm soát khác

`Content-Type: application/json` có thể ảnh hưởng tới việc một request cross-origin có cần preflight CORS hay không, nhưng không phải cơ chế xác thực hoặc authorization. CORS kiểm soát việc browser cho phép JavaScript ở origin khác đọc response; nó không thay thế CSRF defense cho endpoint dùng cookie.

Với endpoint xác thực bằng cookie, cần chính sách CSRF phù hợp, SameSite, kiểm tra Origin theo allowlist và token khi cần. Với token bearer, bảo vệ token, kiểm tra audience/scope và phân quyền ở server. Không cho phép mọi origin hoặc tin `Origin` như danh tính.

### 9.3. Không dùng media type để quyết định quyền

Client có thể tự đặt `Content-Type` và `Accept`. Các header này mô tả format, không chứng minh ai gửi request. Không dựa vào `Content-Type: application/json`, `Accept: application/json` hoặc một header tùy chỉnh để cấp quyền truy cập. Authentication và authorization phải dựa trên credential đã xác minh và policy phía server.

## 10. Kiểm thử Content-Type và charset

Kiểm thử nên bao phủ header, byte body, parser và phản hồi cuối. Một bộ test gợi ý:

| Request/response | Kỳ vọng |
| --- | --- |
| `Content-Type: application/json`, body UTF-8 hợp lệ | Parse JSON thành công. |
| `Content-Type: application/json; charset=utf-8`, body UTF-8 hợp lệ | Chấp nhận nếu hợp đồng/framework hỗ trợ parameter tương thích; body vẫn phải là UTF-8. |
| Charset khai báo legacy như `iso-8859-1` | Từ chối theo policy API UTF-8; không đổi decoder theo header đó. |
| Thiếu `Content-Type` trên endpoint chỉ nhận JSON | Trả lỗi media type theo hợp đồng, thường `415`. |
| `Content-Type: text/plain` nhưng body trông giống JSON | Không tự parse như JSON nếu endpoint không hỗ trợ text/plain. |
| JSON text có UTF-8 byte sai | Từ chối, không âm thầm thay bằng `U+FFFD`. |
| JSON có cú pháp sai nhưng byte UTF-8 hợp lệ | Trả lỗi parse JSON. |
| JSON body có BOM | Producer test phải không phát BOM; consumer xử lý theo chính sách parser nhất quán. |
| Body gzip có JSON UTF-8 sau giải nén | Giải nén theo coding được hỗ trợ, giới hạn output rồi parse UTF-8. |
| Response JSON | Header `Content-Type` chính xác, body UTF-8 và chỉ có DTO được phép. |

### 10.1. Kiểm thử byte thực

Đừng chỉ tạo test từ string trong source rồi tin rằng đã kiểm tra encoding wire. Runtime thường tự mã hóa string thành UTF-8 trước khi gửi. Để test decoder, tạo byte array cụ thể:

```ts
const validUtf8 = new Uint8Array([
  0x7B, 0x22, 0x6E, 0x61, 0x6D, 0x65, 0x22, 0x3A,
  0x22, 0xE1, 0xBA, 0xBF, 0x22, 0x7D
]);

const invalidUtf8 = new Uint8Array([
  0x7B, 0x22, 0x6E, 0x61, 0x6D, 0x65, 0x22, 0x3A,
  0x22, 0xC0, 0xAF, 0x22, 0x7D
]);

const decoder = new TextDecoder("utf-8", { fatal: true });
const validText = decoder.decode(validUtf8);
// invalidUtf8 phải làm decoder ném lỗi.
```

Đoạn byte hợp lệ minh họa JSON chứa ký tự `ế` theo UTF-8. Byte `C0 AF` trong ví dụ thứ hai là overlong sequence và strict decoder phải từ chối. Trong integration test, gửi các byte đó qua HTTP client có khả năng truyền raw body để xác minh gateway và framework không tự thay đổi dữ liệu trước parser.

### 10.2. Kiểm thử nhất quán giữa các tầng

Kiểm tra cùng request qua CDN/gateway, reverse proxy, framework và service:

- Tất cả các tầng có cùng cách diễn giải media type và parameter không?
- Header duplicate hoặc mâu thuẫn có bị từ chối không?
- Có tầng nào tự fallback sang charset mặc định không?
- Có tầng nào giải nén body nhưng bỏ giới hạn kích thước sau giải nén không?
- Gateway và backend có cùng kết quả khi gặp BOM, invalid UTF-8 hoặc JSON sai cú pháp không?
- Error response có khai báo đúng media type và không làm lộ nội dung request không?

## 11. Lỗi triển khai thường gặp

| Lỗi | Tác động | Cách khắc phục |
| --- | --- | --- |
| Gửi JSON UTF-8 nhưng khai báo `text/html` | Browser hoặc middleware có thể xử lý body như HTML. | Khai báo `application/json`. |
| Khai báo `application/json` nhưng encode body theo charset legacy | Ký tự ngoài ASCII bị hỏng hoặc các tầng diễn giải khác nhau. | Serialize UTF-8; không dựa vào charset tùy ý. |
| Nghĩ `charset=utf-8` là thứ làm body thành UTF-8 | Header không chuyển đổi byte. | Cấu hình serializer/encoder phát UTF-8 thực tế. |
| Dùng `Accept` thay cho `Content-Type` | Server không biết chính xác media type của request body. | Gửi `Content-Type` cho body và `Accept` cho response mong muốn. |
| Tự parse header bằng `includes("json")` | Chấp nhận nhầm media type hoặc parameter không hỗ trợ. | Parse media type và so sánh allowlist chính xác. |
| Fallback sang Windows-1252 khi UTF-8 lỗi | Có thể biến byte sai thành giá trị khác giữa các hệ thống. | Strict UTF-8 decoding và từ chối input lỗi. |
| Thêm BOM vào JSON API | Không tương thích với yêu cầu JSON network; parser có thể xử lý khác nhau. | Producer không phát BOM. |
| Bỏ qua Content-Encoding | JSON nén bị parse như text sai hoặc bị xử lý sai thứ tự. | Giải content coding trước, rồi decode UTF-8 và parse JSON. |
| Không giới hạn body sau giải nén | Payload nén nhỏ có thể mở rộng rất lớn. | Giới hạn bytes truyền, bytes giải nén, thời gian và cấu trúc. |
| Tin Content-Type để cấp quyền | Client tự đặt header được và có thể giả mạo. | Authentication/authorization độc lập ở server. |
| Trả JSON dưới `text/html` để dễ xem | Có thể kích hoạt HTML parsing hoặc content sniffing. | Giữ đúng media type và dùng công cụ xem JSON. |

## 12. Checklist review

- [ ] Endpoint quy định media type được phép và phát/nhận đúng `application/json` hoặc subtype `+json` được hỗ trợ.
- [ ] `Content-Type` được dùng để mô tả body; `Accept` được dùng cho content negotiation, không nhầm hai header.
- [ ] JSON body được serialize thành UTF-8 bytes; không phụ thuộc locale hoặc charset mặc định của máy.
- [ ] Không dùng charset legacy cho JSON trao đổi; parameter `charset` không được xem là cách thay đổi encoding JSON.
- [ ] Nếu framework phát `charset=utf-8`, byte body thực tế vẫn là UTF-8 và client tương thích.
- [ ] Producer không thêm UTF-8 BOM vào JSON network body.
- [ ] Invalid UTF-8 bị từ chối ở ranh giới; không tự fallback hoặc âm thầm thay ký tự trong dữ liệu nghiệp vụ.
- [ ] UTF-8 decode và JSON parse là hai bước có lỗi/telemetry riêng.
- [ ] Media type sai hoặc thiếu được xử lý trước parser; không sniff hoặc thử nhiều parser tùy tiện.
- [ ] Content-Encoding được xử lý riêng với charset; có giới hạn kích thước sau giải nén.
- [ ] Body size, độ sâu JSON, số phần tử, thời gian parse và số trường được giới hạn.
- [ ] Response dùng JSON serializer, DTO allowlist, `Content-Type` chính xác và byte UTF-8.
- [ ] Cân nhắc `X-Content-Type-Options: nosniff`; không xem nó là thay thế cho header đúng hoặc validation.
- [ ] CORS, CSRF, authentication và authorization được cấu hình độc lập với media type.
- [ ] Có test cho UTF-8 hợp lệ/sai, BOM, charset parameter, media type thiếu/sai, body nén, header duplicate và response JSON.

## Kết luận

`Content-Type: application/json` cho biết body là JSON; nó không tự chuyển đổi byte hoặc xác thực dữ liệu. JSON trao đổi giữa các hệ thống phải được truyền bằng UTF-8. Đăng ký `application/json` không định nghĩa parameter `charset`, vì vậy `charset=utf-8` chỉ là quy ước tương thích ở một số framework và không thay thế việc tạo byte UTF-8 thực tế. Hãy phân biệt `Content-Type`, `Accept` và `Content-Encoding`; từ chối media type không hỗ trợ, decode UTF-8 nghiêm ngặt, parse JSON rồi validate schema và authorization. Response cần JSON serializer, DTO allowlist và header chính xác; `nosniff`, CORS và CSRF là các lớp riêng cần cấu hình theo đúng mục đích.
