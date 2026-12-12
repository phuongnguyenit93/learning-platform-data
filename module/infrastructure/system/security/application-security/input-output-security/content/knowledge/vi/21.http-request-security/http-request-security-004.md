# Content-Type và body parser tương ứng

`Content-Type` cho biết kiểu dữ liệu của HTTP message body. Server dùng thông tin này để chọn cách đọc và diễn giải body: JSON, form URL-encoded, multipart, XML, văn bản hay byte nhị phân. Nếu endpoint dùng sai parser, chấp nhận media type quá rộng hoặc đoán định dạng theo nội dung, các tầng trong hệ thống có thể hiểu cùng một request theo những cách khác nhau.

Trong kiểm soát dữ liệu không tin cậy khi vào ứng dụng, `Content-Type` là một phần của hợp đồng API. Ứng dụng cần xác định trước endpoint chấp nhận loại body nào, chọn parser tương ứng, giới hạn tài nguyên trong lúc đọc và xác thực cấu trúc sau parse. Header do client gửi không phải bằng chứng rằng nội dung thật sự có định dạng được khai báo.

## 1. Content-Type có vai trò gì?

Một request HTTP thường có header mô tả representation trong body, ví dụ:

~~~http
POST /api/profile HTTP/1.1
Host: app.example.com
Content-Type: application/json; charset=utf-8
Content-Length: 40

{"displayName":"An","notifications":true}
~~~

`Content-Type` chứa media type và có thể có các parameter như `charset` hoặc `boundary`. Media type có dạng `type/subtype`; parameter bổ sung thông tin về cách diễn giải representation.

| Media type | Cấu trúc body | Parser phù hợp |
|---|---|---|
| `application/json` | JSON object, array, string, number, boolean hoặc null | JSON parser |
| `application/x-www-form-urlencoded` | Các cặp key/value theo quy tắc form encoding | URL-encoded form parser |
| `multipart/form-data` | Nhiều part có boundary, mỗi part có header và nội dung riêng | Multipart parser/upload middleware |
| `text/plain` | Văn bản | Text decoder theo charset được chấp nhận |
| `application/xml` hoặc `text/xml` | Tài liệu XML | XML parser được cấu hình an toàn |
| `application/octet-stream` | Byte không có cấu trúc văn bản được giả định | Raw/binary stream handler |
| `application/vnd.example+json` | JSON theo media type riêng của API | JSON parser chỉ khi endpoint cho phép media type này |

Parser phải phù hợp với định dạng mà endpoint công bố. Không dùng một parser tổng quát cho mọi body và không chuyển sang parser khác chỉ vì parser đầu tiên báo lỗi.

## 2. Phân biệt Content-Type, Accept và Content-Encoding

Ba header này có mục đích khác nhau:

- **`Content-Type`:** mô tả định dạng representation đang được gửi trong body của request hoặc response.
- **`Accept`:** client cho biết những định dạng response mà nó có thể nhận. Header này không quyết định parser của request body.
- **`Content-Encoding`:** mô tả cách representation được mã hóa/nén ở tầng truyền tải, ví dụ `gzip` hoặc `br`; nó không thay thế media type.

Ví dụ, request có thể có `Content-Type: application/json` và `Content-Encoding: gzip`. Server phải giải nén theo Content-Encoding rồi parse dữ liệu đã giải nén bằng JSON parser. Cần giới hạn cả byte nhận vào và kích thước sau giải nén; một body nén nhỏ có thể bung ra rất lớn.

Không nhầm `Transfer-Encoding: chunked` với `Content-Encoding`. Transfer-Encoding liên quan đến cách message body được đóng khung trên kết nối HTTP; Content-Encoding mô tả encoding của representation. Content-Type mô tả kiểu dữ liệu sau khi các lớp truyền tải được xử lý.

## 3. Chọn parser theo hợp đồng của từng endpoint

Một endpoint nên công bố rõ body type được hỗ trợ. Ví dụ:

| Endpoint | Content-Type được chấp nhận | Xử lý |
|---|---|---|
| `POST /api/profile` | `application/json` | JSON parser, schema validation |
| `POST /login` | `application/x-www-form-urlencoded` | Form parser, giới hạn số parameter và field length |
| `POST /documents` | `multipart/form-data` | Multipart parser, file/field/part limits |
| `POST /webhooks/provider` | Theo hợp đồng webhook, ví dụ `application/json` | Giữ raw bytes để xác minh chữ ký, sau đó parse JSON |
| `POST /imports/xml` | `application/xml` | Giới hạn byte, XML parser tắt DTD/external entity |
| `PUT /objects/{id}` | `application/octet-stream` | Streaming binary handler và quota |

Không nên chấp nhận `*/*` cho endpoint có cấu trúc dữ liệu cụ thể. Cũng không nên cho mọi endpoint tự động chấp nhận JSON, form và text chỉ để thuận tiện. Mỗi định dạng có quy tắc parse, cách xử lý duplicate field và rủi ro riêng.

Nếu cần hỗ trợ vendor media type như `application/vnd.example.profile+json`, liệt kê rõ loại được chấp nhận hoặc dùng quy tắc suffix `+json` có kiểm soát. Đừng chấp nhận mọi subtype hoặc mọi `application/*` rồi giả định tất cả đều là JSON.

## 4. Content-Type là input không tin cậy

Client có thể tự đặt header `Content-Type`. Vì vậy, header chỉ là khai báo của người gửi, không chứng minh body đúng định dạng. Một request có thể khai báo JSON nhưng gửi dữ liệu hỏng, khai báo text nhưng gửi byte nhị phân, hoặc khai báo multipart mà thiếu boundary.

Server cần thực hiện các bước:

1. Kiểm tra endpoint có yêu cầu body hay không.
2. Kiểm tra Content-Type có tồn tại khi hợp đồng yêu cầu hay không.
3. Parse media type và parameter bằng thư viện chuẩn; không tự tách chuỗi bằng regex đơn giản.
4. So khớp với allowlist media type của endpoint.
5. Kiểm tra parameter bắt buộc như multipart boundary và charset theo hợp đồng.
6. Chọn đúng parser với giới hạn byte, field, part, độ sâu và thời gian.
7. Từ chối lỗi parse; không fallback sang parser khác hoặc đoán định dạng.
8. Validate schema và quy tắc nghiệp vụ sau parse.

Nếu parser không xử lý body vì Content-Type không khớp, một số framework có thể để `req.body` undefined. Không được diễn giải trạng thái đó thành body rỗng hợp lệ nếu endpoint bắt buộc dữ liệu. Hãy kiểm tra media type trước và trả lỗi rõ ràng.

## 5. Xử lý JSON

JSON phù hợp với API trao đổi object và danh sách có cấu trúc. Dùng JSON parser cho endpoint chỉ nhận JSON, đặt giới hạn body và sau parse xác thực schema.

Ví dụ với Express:

~~~js
import express from 'express';

const app = express();

app.post(
  '/api/profile',
  (req, res, next) => {
    if (!req.is('application/json')) {
      return res.status(415).json({ error: 'Unsupported media type' });
    }
    next();
  },
  express.json({
    type: 'application/json',
    limit: '256kb',
    strict: true
  }),
  (req, res) => {
    const profile = validateProfileSchema(req.body);
    return res.json({ ok: true, profile });
  }
);
~~~

Ví dụ dùng parser theo route và chỉ chấp nhận `application/json`. `req.is()` kiểm tra media type của request; trong ứng dụng thực tế cần xác định rõ cách xử lý body rỗng và charset theo hợp đồng. `validateProfileSchema` đại diện cho bước kiểm tra kiểu, field được phép, độ dài, số phần tử và quy tắc nghiệp vụ.

Tùy chọn `strict: true` trong ví dụ Express giới hạn JSON cấp cao nhất ở object hoặc array. Đây là hợp đồng riêng của endpoint này; nếu API cần chấp nhận mọi giá trị JSON hợp lệ ở cấp cao nhất, hãy cấu hình parser và schema tương ứng.

Không coi JSON parse thành công là validation. JSON có thể chứa field không mong đợi, object lồng sâu, mảng rất lớn hoặc giá trị sai miền nghiệp vụ. Tránh merge trực tiếp object không tin cậy vào cấu hình hoặc object đặc quyền; xử lý key đặc biệt như `__proto__`, `constructor` và `prototype` theo thư viện và schema được chọn.

Nếu endpoint hỗ trợ vendor JSON, hãy liệt kê media type cụ thể và cấu hình parser chỉ cho các loại đó. Đừng bật parser cho `*/*` hoặc mọi nội dung văn bản.

## 6. Xử lý form URL-encoded

`application/x-www-form-urlencoded` thường được dùng bởi HTML form truyền thống. Các field được biểu diễn thành cặp key/value; dấu `+` thường biểu diễn dấu cách theo quy tắc form encoding, còn dấu cộng thực sự được percent-encode.

Parser cần giới hạn:

- Tổng byte của body.
- Số parameter.
- Độ dài tên field và value.
- Cách xử lý key lặp.
- Độ sâu object nếu parser hỗ trợ cú pháp field lồng nhau.

Ví dụ:

~~~js
app.post(
  '/login',
  (req, res, next) => {
    if (!req.is('application/x-www-form-urlencoded')) {
      return res.status(415).end();
    }
    next();
  },
  express.urlencoded({
    extended: false,
    limit: '32kb',
    parameterLimit: 50
  }),
  (req, res) => {
    const credentials = validateLoginFields(req.body);
    // Xử lý đăng nhập theo chính sách xác thực.
    res.sendStatus(204);
  }
);
~~~

`parameterLimit` giới hạn số parameter theo parser; nó không thay thế body byte limit hoặc giới hạn độ dài từng field. Nếu cho phép key trùng, cần định nghĩa rõ từ chối hay chuyển thành mảng. Không để proxy, parser và logic nghiệp vụ chọn các giá trị khác nhau.

## 7. Xử lý multipart/form-data và file upload

`multipart/form-data` gồm nhiều part được phân tách bằng boundary. Mỗi part có thể là field văn bản hoặc file, cùng các header riêng. Đây không phải JSON và không nên được xử lý bằng JSON parser.

Multipart parser phải kiểm soát tổng body, số part, số field, số file, kích thước từng field và kích thước từng file. Cần giới hạn tên field, header part và thời gian nhận dữ liệu.

Ví dụ với Multer:

~~~js
import multer from 'multer';
import crypto from 'node:crypto';

const upload = multer({
  storage: multer.diskStorage({
    destination: '/srv/app/quarantine',
    filename: (_req, _file, callback) => {
      callback(null, crypto.randomUUID());
    }
  }),
  limits: {
    fileSize: 10 * 1024 * 1024,
    files: 3,
    fields: 10,
    parts: 13,
    fieldNameSize: 100,
    fieldSize: 16 * 1024
  }
});

app.post('/documents', upload.single('document'), (req, res) => {
  // Tiếp tục xác minh quyền, nội dung và loại file.
  res.sendStatus(202);
});
~~~

Ví dụ giả định route được bảo vệ bằng xác thực và authorization middleware. Thư mục quarantine cần quyền truy cập hạn chế, quota và quy trình dọn file tạm. Tên file lưu do server sinh; không dùng trực tiếp filename do client gửi làm đường dẫn.

MIME type và tên file trong từng part do client khai báo, nên không phải bằng chứng về định dạng thực. Kiểm tra chữ ký file/magic bytes, parse bằng thư viện phù hợp, giới hạn kích thước sau giải nén/chuyển đổi và phục vụ file theo chính sách riêng. `Content-Type: multipart/form-data` chỉ cho biết cấu trúc container, không xác nhận file bên trong an toàn.

### Boundary phải được parse đúng

Multipart cần parameter `boundary` để phân tách part. Nếu boundary thiếu, sai định dạng hoặc body không khớp boundary, parser phải từ chối request. Không tự tách body bằng cách tìm chuỗi boundary trong buffer vì nội dung file có thể chứa cùng chuỗi và cú pháp multipart có quy tắc riêng.

## 8. Xử lý XML và text

Với XML, dùng parser XML được cấu hình an toàn. Không dùng JSON parser hoặc text parser rồi tự xử lý entity bằng regex. Nếu endpoint nhận XML, giới hạn byte trước parse, tắt DTD/external entity và chặn resolver truy cập file/network; sau đó validate root, namespace và schema nghiệp vụ.

Ví dụ route nhận raw XML bytes trước khi chuyển cho XML parser an toàn:

~~~js
app.post(
  '/imports/xml',
  express.raw({
    type: 'application/xml',
    limit: '256kb',
    inflate: false
  }),
  async (req, res) => {
    if (!Buffer.isBuffer(req.body)) {
      return res.status(415).end();
    }

    const result = await parseXmlWithSecureSettings(req.body);
    validateImportSchema(result);
    res.sendStatus(202);
  }
);
~~~

Hàm `parseXmlWithSecureSettings` đại diện cho thư viện XML đã tắt DTD/external entities và có giới hạn tài nguyên. Ví dụ dùng `inflate: false` để từ chối body nén tại parser này; nếu endpoint cần nén, phải bật có chủ đích và giới hạn cả kích thước sau giải nén.

Với `text/plain`, dùng text parser với charset được cho phép và giới hạn body. Với `application/octet-stream`, dùng raw parser hoặc stream để xử lý byte. Không tự đoán JSON từ text chỉ vì nội dung bắt đầu bằng `{` hoặc `[`.

## 9. Raw body và xác minh chữ ký webhook

Một số webhook ký trên byte body nguyên gốc. Nếu JSON parser chạy trước, nó có thể decode, parse rồi làm mất representation byte ban đầu; serialize lại object cũng không bảo đảm tạo ra đúng byte đã được ký.

Với endpoint webhook, giữ raw body để xác minh chữ ký trước, sau đó mới parse JSON:

~~~js
app.post(
  '/webhooks/provider',
  express.raw({
    type: 'application/json',
    limit: '1mb',
    inflate: false
  }),
  (req, res) => {
    if (!Buffer.isBuffer(req.body)) {
      return res.status(415).end();
    }

    if (!verifyWebhookSignature(req.body, req.get('x-signature'))) {
      return res.sendStatus(401);
    }

    let event;
    try {
      const jsonText = new TextDecoder('utf-8', { fatal: true }).decode(req.body);
      event = JSON.parse(jsonText);
    } catch {
      return res.status(400).end();
    }

    validateWebhookSchema(event);
    return res.sendStatus(202);
  }
);
~~~

Đăng ký route raw body trước middleware JSON toàn cục để middleware khác không tiêu thụ stream trước. Ví dụ này từ chối body nén để giữ byte representation mà provider ký; nếu provider có quy tắc khác, hãy làm theo đặc tả chữ ký và bảo đảm byte được xác minh đúng như yêu cầu. Thực tế cần xác minh chữ ký bằng thuật toán và cách so sánh an toàn theo đặc tả provider, kiểm tra timestamp/replay protection và giới hạn kích thước. `TextDecoder` ở chế độ `fatal` từ chối UTF-8 sai định dạng thay vì âm thầm thay byte lỗi. Không log raw body hoặc chữ ký chứa thông tin nhạy cảm.

## 10. Middleware order và route-specific parser

HTTP request body thường là stream chỉ đọc một lần. Middleware đầu tiên đọc hết stream có thể khiến middleware sau không còn raw bytes hoặc không thể parse theo định dạng khác.

Các nguyên tắc:

- Đăng ký parser theo route hoặc nhóm route có cùng hợp đồng.
- Đặt raw-body webhook trước parser JSON tổng quát.
- Không gắn JSON parser toàn cục cho endpoint upload hoặc binary nếu không cần.
- Không chạy nhiều parser cạnh tranh trên cùng một stream.
- Nếu có middleware xác minh chữ ký, đảm bảo nó nhận đúng raw bytes theo đặc tả.
- Kiểm tra kết quả parser trước khi truy cập `req.body`; không coi undefined là object rỗng.

Một cấu hình global như `express.json()` có thể hợp lý cho API JSON thuần, nhưng khi ứng dụng có multipart, XML, webhook raw hoặc binary upload, nên dùng route-specific parser để tránh đọc body sai thứ tự.

## 11. Charset, encoding và Content-Encoding

Media type có thể kèm `charset`. Với API JSON hiện đại, hợp đồng thường yêu cầu UTF-8. Server cần quy định rõ charset chấp nhận, từ chối charset không hỗ trợ hoặc byte sequence sai định dạng, và tránh để proxy cùng ứng dụng decode khác nhau.

Không đếm độ dài bằng số ký tự sau decode để thay cho byte limit. Đặt giới hạn byte khi nhận body, rồi mới decode theo charset được cho phép. Nếu cần giới hạn field theo code point hoặc grapheme, áp dụng sau parse như một quy tắc riêng.

Content-Encoding là lớp khác với charset. Nếu cho phép gzip/deflate/br, hãy kiểm soát kích thước sau giải nén, CPU và thời gian. Nếu endpoint không cần compressed request body, có thể từ chối Content-Encoding ngoài `identity` để giảm bề mặt xử lý.

Không tự động thử nhiều charset hoặc nhiều parser cho đến khi một cách parse thành công. Fallback như vậy dễ tạo parser differential và làm cho WAF, proxy, ứng dụng cùng hiểu request theo cách khác nhau.

## 12. Parser mismatch và rủi ro bảo mật

Parser mismatch xảy ra khi gateway, WAF, framework và logic nghiệp vụ không đồng ý về cách diễn giải body. Ví dụ, gateway chỉ kiểm tra JSON nhưng ứng dụng lại nhận form; hoặc middleware bỏ qua Content-Type sai rồi logic sau dùng một object mặc định.

Các rủi ro thường gặp:

- **Validation bypass:** lớp kiểm tra xác thực một định dạng, nhưng parser downstream diễn giải body theo định dạng khác.
- **Duplicate field ambiguity:** form parser hoặc multipart parser chọn giá trị đầu/cuối khác với logic nghiệp vụ.
- **Mass assignment:** JSON object chứa field ngoài hợp đồng được gán thẳng vào model.
- **Prototype pollution:** key đặc biệt trong JSON/form bị merge vào object có prototype.
- **Resource exhaustion:** body lớn, quá nhiều parameter/part, nesting sâu hoặc giải nén quá mức.
- **Signature mismatch:** raw bytes bị parse hoặc biến đổi trước khi xác minh chữ ký.
- **File type confusion:** Content-Type của upload không khớp nội dung file thực tế.

Để giảm mismatch, định nghĩa một hợp đồng duy nhất cho media type, charset, duplicate field, parser và schema. Gateway và ứng dụng phải thống nhất giới hạn và cách từ chối. Không để parser tự đoán hoặc tiếp tục bằng định dạng dự phòng.

## 13. Giới hạn parser và xử lý lỗi

Mỗi parser phải có giới hạn phù hợp:

| Parser | Giới hạn cần xem xét |
|---|---|
| JSON | Body bytes, nesting depth, số field, array length, string length, thời gian parse |
| URL-encoded | Body bytes, parameter count, field name/value length, nesting |
| Multipart | Total bytes, file size, file count, field count/size, part count, header size |
| XML | Body bytes, DTD/entity policy, depth, node/event count, text size, CPU/time |
| Text | Body bytes, charset, độ dài chuỗi và ký tự điều khiển theo hợp đồng |
| Binary | Stream bytes, quota, thời gian, số kết nối và xử lý sau upload |

Mã lỗi nên nhất quán:

- `415 Unsupported Media Type`: media type hoặc content encoding không được endpoint hỗ trợ.
- `400 Bad Request`: header media type sai cú pháp, body không parse được hoặc boundary/charset không hợp lệ.
- `413 Content Too Large`: body vượt giới hạn byte hoặc giới hạn upload.
- `422 Unprocessable Content`: body parse được nhưng không thỏa schema hoặc quy tắc nghiệp vụ.

Không trả nguyên body hoặc stack trace trong lỗi. Log loại lỗi, endpoint, request ID, kích thước và parser được chọn; tránh ghi token, mật khẩu, dữ liệu cá nhân hoặc file upload.

## 14. Lỗi triển khai thường gặp

| Cách làm sai | Rủi ro | Cách xử lý phù hợp |
|---|---|---|
| Dùng một parser cho mọi endpoint | Body có thể bị diễn giải sai định dạng | Chọn parser theo hợp đồng route |
| Chấp nhận `*/*` hoặc mọi `application/*` | Mở rộng loại input không được thiết kế | Allowlist media type cụ thể |
| Dựa vào Content-Type để tin file | Header do client khai báo và có thể giả mạo | Kiểm tra signature/content và parse an toàn |
| Fallback parser khi parse đầu thất bại | Các tầng có thể hiểu request khác nhau | Từ chối media type/body sai định dạng |
| Chạy JSON parser trước webhook signature | Mất raw bytes cần xác minh | Dùng raw parser riêng và verify trước parse |
| Không kiểm tra `req.body` sau parser | Type mismatch có thể thành body undefined hoặc xử lý mặc định | Guard Content-Type và kiểm tra kết quả parse |
| Chỉ giới hạn Content-Length | Stream/chunked body hoặc body giải nén có thể vượt ngưỡng | Đếm byte thực tế và giới hạn sau giải nén |
| Chỉ kiểm tra MIME type của upload | File có thể giả mạo loại nội dung | Kiểm tra magic bytes, decode/parse và giới hạn xử lý |
| Bỏ qua duplicate form field | Proxy/parser/business logic có thể chọn giá trị khác nhau | Từ chối hoặc định nghĩa semantics thống nhất |

## 15. Checklist thiết kế endpoint

- [ ] Mỗi endpoint khai báo rõ media type được chấp nhận.
- [ ] Phân biệt Content-Type, Accept, Content-Encoding và Transfer-Encoding.
- [ ] Từ chối Content-Type thiếu, sai cú pháp hoặc không thuộc allowlist khi body được yêu cầu.
- [ ] Parse media type và parameter bằng thư viện chuẩn; không tự parse bằng regex.
- [ ] Chọn đúng JSON, URL-encoded, multipart, XML, text hoặc raw parser.
- [ ] Không fallback sang parser khác khi parse lỗi hoặc media type không khớp.
- [ ] Đặt parser theo route; giữ raw body cho webhook cần xác minh chữ ký.
- [ ] Giới hạn body bytes, field, parameter, part, file, độ sâu, thời gian và dữ liệu sau giải nén.
- [ ] Kiểm tra charset và boundary theo hợp đồng.
- [ ] Validate schema, field được phép, duplicate key và quyền nghiệp vụ sau parse.
- [ ] Với upload, coi MIME type/filename do client gửi là không tin cậy; kiểm tra nội dung file.
- [ ] Đồng bộ cách parse và giới hạn giữa gateway, WAF, proxy và ứng dụng.
- [ ] Trả 400/413/415/422 phù hợp và không phản chiếu payload nhạy cảm.
- [ ] Ghi log parser/loại lỗi/kích thước có redaction; không log raw body không cần thiết.
- [ ] Kiểm thử Content-Type thiếu, sai, trùng, vendor type, charset, body mismatch, duplicate fields, malformed JSON, boundary sai và compressed body.

Một endpoint an toàn biết rõ nó nhận representation nào và dùng đúng parser cho representation đó. `Content-Type` là dữ liệu do client khai báo nên phải được kiểm tra; parser phải được cấu hình với giới hạn và không được tự fallback; dữ liệu sau parse vẫn cần schema validation và authorization. Khi gateway, framework và ứng dụng cùng tuân theo một hợp đồng body rõ ràng, hệ thống giảm được parser mismatch, injection và lỗi cạn tài nguyên.
