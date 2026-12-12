# Không double encode khi đi qua nhiều lớp

## Mục tiêu và phạm vi

Một giá trị văn bản có thể đi qua nhiều lớp trước khi tới người dùng: HTTP handler, service, database, API, template engine, trình duyệt, logger hoặc một dịch vụ tích hợp. Mỗi lớp có trách nhiệm riêng. Nếu nhiều lớp cùng mã hóa giá trị cho một ngữ cảnh, ký tự đã được escape có thể bị escape lần nữa; người dùng nhìn thấy chuỗi như `&amp;lt;` thay vì nội dung mong muốn. Ngược lại, nếu một lớp giải mã để “sửa” dữ liệu mà không biết nó đã được mã hóa theo quy tắc nào, dữ liệu có thể trở lại thành cú pháp có ý nghĩa và gây injection hoặc XSS.

Bài học thuộc chương **Output encoding** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này hướng dẫn thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Mục tiêu ở đây là giữ một biểu diễn dữ liệu nhất quán qua các lớp và chỉ mã hóa theo đúng ngữ cảnh tại điểm xuất dữ liệu.

Điểm cần nhớ:

- Lưu và truyền dữ liệu nghiệp vụ ở dạng văn bản/giá trị đã parse theo hợp đồng, không lưu một bản đã HTML-escape chỉ để dùng cho mọi nơi.
- Mỗi sink chịu trách nhiệm chọn encoder hoặc API an toàn cho ngữ cảnh đích.
- Mỗi ngữ cảnh chỉ được mã hóa đúng số lần cần thiết. Một giá trị nằm trong ngữ cảnh lồng nhau có thể cần nhiều lớp mã hóa khác nhau; đó không phải double encode nếu mỗi lớp bảo vệ một grammar riêng.
- Không giải mã tùy tiện để đảo ngược encoding. Chỉ decode tại ranh giới giao thức đã xác định và đúng một lần theo hợp đồng.

## 1. Hiểu đúng double encoding

Output encoding chuyển dữ liệu thành biểu diễn mà parser của ngữ cảnh đích hiểu là dữ liệu thay vì cú pháp. Ví dụ, trong HTML text, dấu `<` thường được mã hóa thành `&lt;`; trong URL query component, dấu cách được percent-encode; trong JSON, dấu nháy và ký tự điều khiển được serializer biểu diễn theo cú pháp JSON.

**Double encoding** xảy ra khi cùng một phép mã hóa cho cùng một ngữ cảnh được áp dụng lặp lại lên kết quả đã mã hóa. Ví dụ:

| Giá trị | Kết quả |
| --- | --- |
| Dữ liệu gốc: `<` | Một lần HTML encoding: `&lt;` |
| Đưa kết quả trên qua HTML encoder lần nữa | `&amp;lt;` |

Trình duyệt hiển thị `&amp;lt;` dưới dạng văn bản `&lt;`, thay vì hiển thị dấu `<` như mong đợi. Đây thường là lỗi hiển thị, nhưng cũng có thể khiến các lớp ứng dụng bất đồng về việc dữ liệu đang ở dạng thô hay đã escape.

Double encoding thường xuất hiện khi:

- Controller tự gọi HTML escape rồi template engine lại tự động escape.
- Service lưu chuỗi đã escape vào database, sau đó một màn hình khác escape lại.
- API trả dữ liệu đã HTML-escape dù client có thể dùng dữ liệu trong JSON, mobile UI hoặc một ngữ cảnh khác.
- Một middleware, helper và component cùng áp dụng một encoder mà không có hợp đồng về trách nhiệm.
- Developer encode URL component ở service, rồi một lớp khác encode lại chính component đó.

Không phải mọi chuỗi có nhiều ký tự escape đều là lỗi. Nếu một giá trị được đặt trong query component của URL rồi URL đó được đặt trong thuộc tính `href` của HTML, ứng dụng cần bảo vệ cả cú pháp URL component và cú pháp HTML attribute. Hai encoder khác nhau bảo vệ hai ngữ cảnh lồng nhau; đây là encoding theo ngữ cảnh, không phải áp dụng lặp cùng một encoder.

## 2. Tách biệt dữ liệu gốc, chuẩn hóa và output encoding

Để tránh mơ hồ, phân biệt các dạng dữ liệu:

| Dạng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Byte đầu vào | Byte từ HTTP/file/queue trước khi decode | Byte UTF-8 của nội dung request. |
| Giá trị đã parse | Giá trị Unicode hoặc kiểu dữ liệu sau parser và validation | Chuỗi tên hiển thị `An & Bình`. |
| Giá trị canonical | Biểu diễn thống nhất theo quy tắc nghiệp vụ, nếu cần | Username đã chuẩn hóa NFC theo chính sách. |
| Giá trị đã encode | Biểu diễn dành riêng cho một sink | HTML text `An &amp; Bình`. |

Canonicalization không phải output encoding. Chuẩn hóa Unicode, chuẩn hóa URL hoặc chuẩn hóa đường dẫn nhằm thống nhất cách diễn giải trước khi so sánh/kiểm tra. Output encoding nhằm bảo vệ cú pháp của nơi dữ liệu được đưa vào. Sanitization là biến đổi nội dung có cấu trúc theo allowlist, chẳng hạn rich text HTML. Không dùng lẫn các kỹ thuật này.

Luồng xử lý thường nên là:

```text
Byte đầu vào
    │ decode theo giao thức một lần
    ▼
Parse + validation
    │
    ▼
Canonicalize nếu nghiệp vụ yêu cầu
    │
    ▼
Giá trị nghiệp vụ (lưu/truyền ở dạng chuẩn)
    │
    ├── HTML text      → HTML text encoder / textContent
    ├── HTML attribute → attribute encoder / template auto-escape
    ├── URL component  → URL API / percent-encode component
    ├── JSON           → JSON serializer
    ├── SQL            → prepared statement
    └── Log            → structured logger + redaction
```

Không gắn nhãn dữ liệu chung chung như `safeString` hoặc `alreadyEncoded` nếu không ghi rõ ngữ cảnh. Một chuỗi an toàn trong HTML text chưa chắc an toàn trong HTML attribute, JavaScript, URL, CSS, SQL hoặc shell.

## 3. Quy tắc trách nhiệm qua nhiều lớp

### 3.1. Decode ở ranh giới, encode ở sink

Ở đầu vào, parser của giao thức chịu trách nhiệm decode byte thành giá trị theo encoding được khai báo. Ví dụ, framework parse query string hoặc JSON body theo quy tắc HTTP/API. Ở đầu ra, lớp thực sự tạo HTML, URL, JSON hoặc lệnh truy vấn chịu trách nhiệm bảo vệ ngữ cảnh đó.

Quy tắc thực hành:

1. Xác định giao thức và encoding đầu vào; decode đúng một lần bằng parser chuẩn.
2. Validate và canonicalize theo ngữ nghĩa trường trước khi lưu hoặc dùng trong logic.
3. Lưu dữ liệu nghiệp vụ ở dạng canonical, không gắn encoding của một giao diện cụ thể.
4. Khi xuất, xác định chính xác sink và dùng encoder hoặc API dành riêng cho sink đó.
5. Kiểm tra xem framework đã tự động encode chưa; tránh gọi thêm encoder thủ công nếu template hoặc serializer đã làm việc đó.
6. Không decode đầu ra để “gỡ escape” trước khi đưa sang một sink khác. Quay về giá trị canonical từ nguồn đáng tin cậy hoặc chuyển qua hợp đồng dữ liệu rõ ràng.

### 3.2. Mỗi lớp chỉ làm phần việc đã định

| Lớp | Trách nhiệm | Không nên làm |
| --- | --- | --- |
| HTTP/parser | Parse giao thức, decode theo charset/encoding quy định, từ chối dữ liệu sai | Đoán encoding hoặc decode lặp dữ liệu đã parse. |
| Validation/domain | Kiểm tra kiểu, miền giá trị và quy tắc nghiệp vụ | HTML-escape tất cả string trước khi lưu. |
| Service/repository | Xử lý và lưu giá trị nghiệp vụ canonical | Trả chuỗi đã escape cho một giao diện cụ thể như hợp đồng dùng chung. |
| API serializer | Serialize object thành JSON theo chuẩn | Tự escape JSON rồi gọi serializer lần nữa. |
| Template/view | Encode theo HTML context hoặc dùng DOM API an toàn | Escape thủ công rồi lại dựa vào auto-escaping mà không hiểu cấu hình. |
| Client UI | Render text bằng text API hoặc component có escaping | Gán dữ liệu không tin cậy vào `innerHTML` để “giải mã entity”. |
| Logging | Ghi field có cấu trúc, escape control characters và redact | Ghi chuỗi đã HTML-escape hoặc token thô như một bản ghi an toàn chung. |

Ranh giới trách nhiệm phải được ghi trong kiến trúc và code review. Nếu một ứng dụng dùng template engine auto-escaping, quy ước có thể là controller luôn trả giá trị chưa HTML-escape và template tự encode. Nếu một component cần HTML đã sanitize, kiểu dữ liệu và API của component phải thể hiện rõ đây là rich text đã qua sanitizer.

## 4. HTML: tránh escape hai lần

Trong HTML, vị trí dữ liệu quyết định encoder cần dùng. HTML text node, quoted attribute, URL nằm trong attribute và JavaScript trong thẻ `script` là các ngữ cảnh khác nhau.

### 4.1. HTML text node

Với văn bản thông thường, dùng template engine auto-escaping hoặc DOM API như `textContent`:

```js
const message = "An & Bình";
messageElement.textContent = message;
```

Trình duyệt hiển thị `An & Bình` như văn bản. Không cần gọi HTML escape trước khi gán vào `textContent`; API tự xử lý việc đưa nội dung vào text node.

Nếu dùng template engine:

```html
<p>{{ displayName }}</p>
```

Trong ví dụ, giả sử `{{ ... }}` là cú pháp auto-escape của template engine đã được cấu hình. Controller truyền `displayName` ở dạng giá trị nghiệp vụ. Nếu controller đã biến `&` thành `&amp;`, template có thể escape dấu `&` thêm lần nữa và kết quả thành `&amp;amp;`.

Không tắt auto-escaping chỉ để sửa một màn hình bị double encode. Trước hết hãy tìm lớp nào encode trùng và sửa hợp đồng ở lớp đó. Tắt auto-escaping có thể biến lỗi hiển thị thành lỗ hổng XSS.

### 4.2. HTML attribute

Giá trị đặt trong attribute phải được quote và encode theo HTML attribute context. Dùng template engine auto-escape hoặc DOM API:

```js
linkElement.setAttribute("title", displayName);
```

Không nối chuỗi để tạo markup:

```js
// Tránh cách ghép chuỗi markup từ dữ liệu không tin cậy.
const markup = '<span title="' + displayName + '">...</span>';
```

Đặt giá trị vào attribute cố định qua API giúp trình duyệt xử lý ranh giới attribute. Không cho input quyết định tên attribute, thêm attribute sự kiện như `onclick`, hoặc tự tạo markup tùy ý.

### 4.3. URL nằm trong HTML attribute

Đây là ví dụ quan trọng về encoding nhiều lớp hợp lệ. Giả sử cần tạo link tìm kiếm với query do người dùng cung cấp. Trước tiên URL API phải encode query component; sau đó, khi URL được đặt trong HTML `href`, template phải encode HTML attribute.

```js
const url = new URL("/search", "https://app.example");
url.searchParams.set("q", searchTerm);
const href = url.toString();
```

Template có thể render:

```html
<a href="{{ href }}">Tìm kiếm</a>
```

Ở đây `URLSearchParams` xử lý query component. Template auto-escape xử lý HTML attribute. Ví dụ URL chứa dấu `&` giữa các query parameter sẽ được biểu diễn trong HTML source bằng `&amp;`; khi HTML parser đọc attribute, giá trị URL được khôi phục đúng dấu `&`. Hai lớp encoding bảo vệ hai grammar khác nhau.

Không gọi HTML encoder trước khi đưa `href` vào template auto-escaping. Cũng không dùng HTML encoder để thay thế URL component encoding. Tránh `encodeURIComponent()` trên toàn bộ URL vì nó sẽ mã hóa cả dấu phân cách cấu trúc như `:`, `/`, `?` và `&`.

### 4.4. Rich text HTML

Nếu sản phẩm cho phép người dùng viết rich text, HTML sanitizer theo allowlist có thể biến đổi nội dung để chỉ giữ thẻ, thuộc tính và giao thức được phép. Đây là sanitization, không phải output encoding.

Quy trình nên là:

- Parse và sanitize bằng thư viện chuyên dụng được duy trì, với allowlist cụ thể.
- Lưu nội dung rich text đã qua sanitizer theo một hợp đồng riêng nếu cần tái sử dụng.
- Khi render, dùng đúng API/template slot dành cho sanitized HTML và không trộn với text thông thường.
- Không tự gọi sanitizer nhiều lần như một cách thay cho quản lý trạng thái dữ liệu; cũng không tin nhãn “đã sanitize” nếu nội dung bị chỉnh sửa sau đó.

Template engine có thể escape toàn bộ rich text thành văn bản nếu dùng slot text thông thường. Muốn render HTML đã sanitize cần một API có chủ đích, dễ nhận diện trong code review. Không dùng `innerHTML` cho string thông thường chỉ để tránh hiển thị entity.

## 5. URL và percent-encoding

URL encoding áp dụng cho từng thành phần theo quy tắc URL, thường là path segment hoặc query parameter. Percent-encoding chuyển byte của thành phần thành dạng `%HH`. Nó không giống HTML encoding và không nên được áp dụng lặp.

Ví dụ, chuỗi `A&B` khi dùng làm query value phải được biểu diễn sao cho dấu `&` không trở thành dấu phân cách giữa hai tham số. Dùng URL API:

```js
const url = new URL("https://app.example/search");
url.searchParams.set("q", "A&B");
console.log(url.toString());
```

URL API chịu trách nhiệm serialize query parameter. Không gọi `encodeURIComponent()` trước rồi đưa chuỗi đã encode vào `searchParams.set`, vì `%` có thể bị encode thành `%25` và tạo double encoding.

### 5.1. Encode từng component

Không encode toàn bộ URL như một chuỗi. Một URL có cấu trúc gồm scheme, authority, path, query và fragment. Dùng URL parser/builder để đặt từng thành phần:

- Path segment: encode segment riêng, không encode dấu `/` phân tách các segment.
- Query parameter: dùng `URLSearchParams` hoặc API tương đương.
- Fragment: encode theo quy tắc component phù hợp nếu dữ liệu được đưa vào fragment.
- Scheme và host: parse và kiểm tra theo allowlist; percent-encoding không chứng minh URL an toàn để redirect.

### 5.2. Không decode lặp

Framework thường đã parse và percent-decode query/path parameter trước khi đưa giá trị cho handler. Nếu ứng dụng gọi decode thêm lần nữa, một chuỗi chứa `%25` hoặc dạng mã hóa có thể thay đổi thành ký tự khác sau bước kiểm tra ban đầu.

Ví dụ về lỗi quy trình:

```text
Raw URL component
    │ framework parse/decode
    ▼
Application value
    │ decode thêm lần nữa (không đúng hợp đồng)
    ▼
Giá trị khác với giá trị đã validate
```

Chỉ decode tại ranh giới giao thức, theo đúng parser và một lần. Nếu một API nhận literal `%2F` như dữ liệu văn bản, hãy giữ nó là giá trị văn bản sau parse theo hợp đồng; đừng tự diễn giải thêm thành dấu `/`.

## 6. JSON: để serializer chịu trách nhiệm

JSON serializer chuyển object thành JSON text và escape các ký tự cần thiết theo chuẩn JSON. Không tự gọi JSON escape cho từng field rồi mới đưa object vào `JSON.stringify()` hoặc serializer của framework.

```js
const payload = {
  displayName: "An & Bình",
  note: "Dòng thứ nhất\nDòng thứ hai"
};

const json = JSON.stringify(payload);
```

Client nhận JSON nên parse bằng JSON parser. Nếu server đã lưu `&amp;` trong `displayName`, JSON serializer sẽ serialize nguyên chuỗi entity đó; client hiển thị qua text component có thể cho người dùng thấy `&amp;` thay vì `&`.

JSON encoding không phải HTML encoding. Một JSON response được trả với `Content-Type: application/json` không nên được HTML-escape toàn bộ trước khi serialize. Khi client đưa một field JSON vào DOM, client phải dùng text API hoặc template auto-escaping ở vị trí hiển thị.

Tránh nhúng JSON thô vào thẻ `script` bằng cách nối chuỗi. Nếu cần truyền dữ liệu từ server sang trang, ưu tiên endpoint JSON hoặc cơ chế framework đã thiết kế an toàn cho script context. `JSON.stringify()` bảo đảm JSON syntax nhưng không tự giải quyết mọi rủi ro khi kết quả được đặt trực tiếp trong HTML `script` context.

## 7. JavaScript và CSS context

Không đưa dữ liệu không tin cậy trực tiếp vào mã JavaScript hoặc CSS. Output encoding của HTML không tự bảo vệ những ngữ cảnh này.

Ưu tiên:

- Truyền dữ liệu qua JSON/API rồi dùng JavaScript như dữ liệu.
- Gán text bằng `textContent`, thuộc tính cố định bằng DOM API và URL bằng URL API.
- Không ghép input vào inline event handler, script source, CSS selector hoặc style string.
- Nếu một kiến trúc cũ bắt buộc nhúng dữ liệu vào script, dùng serializer/encoder chuyên dụng cho đúng script context và kiểm thử các trường hợp kết thúc thẻ, dấu nháy, dấu gạch chéo và ký tự Unicode đặc biệt. Giải pháp tốt hơn thường là loại bỏ việc nhúng trực tiếp.

Ví dụ, thay vì tạo script từ chuỗi:

```js
// Tránh: dữ liệu trở thành một phần của source code.
const script = "showName('" + displayName + "')";
```

hãy giữ dữ liệu tách biệt khỏi source code:

```js
showName(displayName);
```

CSS cũng có grammar và parser riêng. Không nối dữ liệu client vào CSS rule hoặc selector. Nếu cần chọn một class, map giá trị đầu vào qua enum/allowlist sang class cố định.

## 8. SQL, shell và log: không dùng HTML encoder

Double encoding thường xuất hiện khi một helper “escape mọi thứ” được dùng ở nhiều nơi. Cách này sai vì mỗi sink có một cơ chế riêng:

| Sink | Cách làm đúng | Tránh |
| --- | --- | --- |
| SQL | Prepared statement/parameterized query; allowlist tên cột/chiều sắp xếp | HTML-escape hoặc nối chuỗi SQL. |
| Shell/process | API chuyên biệt; truyền executable và đối số riêng, không gọi shell nếu có thể | URL/HTML encode rồi ghép thành command string. |
| Log | Structured logger, escape control characters và redact secrets | HTML-escape toàn bộ log hoặc ghi trực tiếp token/cookie. |
| HTTP response header | API đặt header, validate giá trị và từ chối CR/LF không được phép | Dùng HTML encoder hoặc nối header thủ công. |

Ví dụ SQL:

```ts
await db.query(
  "SELECT id, display_name FROM users WHERE email = ?",
  [email]
);
```

Tham số query được driver truyền như dữ liệu. Không HTML-escape `email` trước khi parameterize; làm vậy có thể thay đổi dữ liệu lưu trữ hoặc khiến so sánh không khớp.

Với log, dùng field có cấu trúc như `actorId`, `requestId`, `validationErrorCode`; redact `Authorization`, cookie session, mật khẩu, token và dữ liệu cá nhân nhạy cảm. Logger phải xử lý newline/control characters để một giá trị không tạo bản ghi giả. HTML entity không phải cơ chế bảo vệ log.

## 9. Lưu trữ và truyền dữ liệu qua nhiều service

### 9.1. Lưu giá trị nghiệp vụ, không lưu phiên bản đã escape cho một màn hình

Giả sử tên hiển thị là `An & Bình`. Nếu tầng API escape HTML rồi lưu `An &amp; Bình`, các client khác sẽ nhận dữ liệu đã gắn với HTML. Mobile app có thể hiển thị nguyên `&amp;`; email template có thể escape lần nữa; một tác vụ export CSV có thể ghi sai nội dung.

Hãy lưu giá trị nghiệp vụ theo encoding lưu trữ chuẩn, thường là Unicode trong database, sau khi đã parse, validate và canonicalize theo quy tắc trường. Khi hiển thị trong HTML, encode HTML; khi serialize JSON, dùng JSON serializer; khi tạo CSV, áp dụng quy tắc CSV; khi ghi log, dùng structured logger.

Không dùng database như nơi lưu “HTML đã an toàn” trừ khi cột đó được định nghĩa rõ là nội dung rich text đã sanitize theo một policy cụ thể. Ngay cả khi đã sanitize, cách render vẫn phải theo đúng API dành cho HTML đã sanitize.

### 9.2. Hợp đồng giữa các service

Service nội bộ cũng cần hợp đồng rõ ràng. Một service nên trả giá trị nghiệp vụ qua JSON, không trả `htmlEscapedName` trừ khi API thực sự cung cấp HTML. Service nhận không nên decode entity HTML theo phỏng đoán.

Định nghĩa rõ:

- Encoding wire format, ví dụ JSON UTF-8.
- Trường nào là plain text, trường nào là rich text đã sanitize, trường nào là URL hoặc mã định danh.
- Service nào chịu trách nhiệm parse/validate và canonicalize.
- Lớp nào tạo HTML/URL/JSON cuối cùng và encoder nào được dùng.
- Cách version hóa khi thay đổi schema hoặc policy sanitizer.

Nếu dữ liệu được truyền qua nhiều service, giữ kiểu và ý nghĩa của trường trong schema. Đừng dùng tên field chung như `safeValue` mà không nêu rõ safe trong ngữ cảnh nào.

### 9.3. Không “gỡ escape” bằng decode tổng quát

Khi giao diện hiển thị `&amp;lt;`, phản xạ gọi HTML entity decoder có thể che triệu chứng nhưng tạo rủi ro. Nếu giá trị đến từ nguồn không rõ, decoder có thể biến entity thành ký tự cú pháp rồi dữ liệu được đưa vào một sink không an toàn.

Để sửa:

1. Xác định lớp đầu tiên đã encode giá trị.
2. Xác định lớp nào đang encode lại và vì sao.
3. Sửa hợp đồng để dữ liệu nghiệp vụ được lưu/truyền ở dạng canonical.
4. Để đúng sink encode một lần theo ngữ cảnh.
5. Chỉ chuyển đổi dữ liệu cũ bằng migration có hiểu biết về nguồn và trạng thái của từng bản ghi; không decode hàng loạt tất cả chuỗi vì có thể làm thay đổi nội dung người dùng nhập hợp lệ.

## 10. Ví dụ end-to-end

Giả sử một người dùng nhập tên tìm kiếm `Cà phê & trà`. Ứng dụng cần lưu lịch sử tìm kiếm, trả API JSON và hiển thị link kết quả.

```ts
// 1. Request parser đã decode query theo HTTP.
const query = parseSearchQuery(request);

// 2. Validate và canonicalize theo quy tắc tìm kiếm.
const term = validateSearchTerm(query.q);

// 3. Lưu giá trị nghiệp vụ chưa HTML/URL encoded.
await historyRepository.save({ actorId: actor.id, term });

// 4. Tạo URL bằng API; query parameter được encode theo component.
const resultUrl = new URL("/search", PUBLIC_BASE_URL);
resultUrl.searchParams.set("q", term);

// 5. API trả object qua JSON serializer của framework.
return response.json({ term, resultUrl: resultUrl.toString() });
```

Ở client:

```js
// JSON parser của client đã tạo object.
searchTermElement.textContent = response.term;
resultLinkElement.setAttribute("href", response.resultUrl);
```

Ở đây `textContent` hiển thị tên tìm kiếm như văn bản; `URLSearchParams` xử lý query component; DOM API đặt thuộc tính link. Nếu server render HTML thay vì trả JSON, template auto-escape phải xử lý HTML text và `href` attribute. Không HTML-escape `term` trước khi lưu hoặc trả JSON.

## 11. Kiểm thử double encoding và encoding theo ngữ cảnh

Kiểm thử nên xác nhận cả giá trị nghiệp vụ và biểu diễn cuối tại từng sink. Chỉ nhìn một chuỗi output có thể không biết nó đã encode đúng hay lặp lại.

### 11.1. Test theo lớp

- Unit test parser: byte/query được decode theo hợp đồng; không có decode lặp.
- Unit test domain/service: giá trị lưu và trả về giữ nguyên nội dung nghiệp vụ sau canonicalization.
- Unit test template/renderer: HTML text và attribute được encode tự động đúng một lần.
- Integration test API: JSON được serialize đúng; `Content-Type` chính xác; field không bị HTML-escape trước khi serialize.
- Browser test: nội dung hiển thị như văn bản; URL được điều hướng đúng; dữ liệu không được diễn giải thành markup.
- Test log: newline/control characters không tạo bản ghi giả; bí mật được redact.

### 11.2. Bộ dữ liệu kiểm thử gợi ý

| Input nghiệp vụ | HTML text kỳ vọng trong source | Điều cần xác nhận |
| --- | --- | --- |
| `An & Bình` | `An &amp; Bình` | Hiển thị đúng dấu `&`, không thành `&amp;`. |
| `A < B` | `A &lt; B` | Hiển thị như text, không tạo phần tử HTML. |
| `"Xin chào"` | Dấu nháy được encode phù hợp khi ở attribute | Attribute vẫn nằm trong dấu quote và không bị phá vỡ. |
| `&lt;` (người dùng nhập literal) | `&amp;lt;` | Hiển thị đúng literal `&lt;`, không tự decode thành `<`. |

Trường hợp người dùng nhập literal `&lt;` rất quan trọng. Encoder phải coi đây là dữ liệu gốc và escape dấu `&`; nó không được giả định mọi entity-looking string đều là kết quả encode trước đó. Nếu ứng dụng tự decode entity trước khi render, nội dung người dùng có thể thay đổi.

Với URL component, test giá trị có dấu cách, `&`, `=`, `%`, `#`, `?`, dấu tiếng Việt và Unicode. Kiểm tra URL được parse lại thành đúng query value ban đầu một lần. Kiểm tra rằng không có `%25` thừa do encode lặp và không decode thêm sau khi framework đã parse.

### 11.3. Phát hiện encoding bị lặp trong dữ liệu cũ

Nếu hệ thống đã lưu chuỗi HTML-escaped từ trước, không thể an toàn kết luận mọi giá trị có `&amp;` đều đã bị encode. Người dùng có thể thực sự nhập chuỗi `&amp;` như văn bản. Cần xem xét nguồn ghi, phiên bản code, thời điểm và loại field; dùng migration có kiểm kê, backup, mẫu kiểm chứng và khả năng rollback. Không chạy một lệnh decode toàn bộ database.

## 12. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Escape ở controller và template auto-escape lần nữa | Entity bị encode hai lần, hiển thị sai. | Chọn một lớp sở hữu HTML encoding và truyền dữ liệu canonical tới template. |
| Lưu HTML-escaped string vào database | Mọi consumer khác ngữ cảnh phải xử lý entity; dễ double encode hoặc hiển thị sai. | Lưu dữ liệu nghiệp vụ; encode khi xuất. |
| HTML-escape trước JSON serialization | Client nhận entity HTML như dữ liệu thật. | Dùng JSON serializer; client render bằng text API hoặc template phù hợp. |
| Gọi `encodeURIComponent` rồi `URLSearchParams.set` | Dấu `%` bị encode lại, query value sai. | Đưa giá trị thô vào URL API để API encode component một lần. |
| Encode toàn bộ URL | Phá cấu trúc scheme/path/query và tạo URL không đúng. | Parse URL và encode riêng từng component. |
| Decode entity để sửa giao diện | Có thể biến dữ liệu thành cú pháp ở sink tiếp theo. | Sửa lớp encode trùng; không decode phỏng đoán. |
| Tắt auto-escaping để sửa double encode | Có thể mở đường cho XSS. | Giữ auto-escape; loại bỏ encoder dư ở lớp trước. |
| Dùng một hàm `escape()` cho mọi sink | Encoder không đúng ngữ cảnh, có thể vừa làm hỏng dữ liệu vừa không bảo vệ được sink. | Dùng API chuyên biệt cho HTML, URL, JSON, SQL, shell và log. |
| Gọi sanitizer nhiều lần hoặc xem sanitizer là encoder | Nội dung thay đổi khó dự đoán; vẫn có thể render sai ngữ cảnh. | Tách sanitization khỏi output encoding và quản lý rõ kiểu rich text. |

## 13. Checklist review

- [ ] Dữ liệu được decode ở ranh giới giao thức theo encoding đã định nghĩa và không decode lặp.
- [ ] Validation và canonicalization được thực hiện trước khi dùng dữ liệu trong logic nghiệp vụ.
- [ ] Database và service lưu/truyền giá trị nghiệp vụ, không lưu phiên bản HTML-escaped cho một giao diện.
- [ ] Mỗi sink xác định rõ ngữ cảnh: HTML text, attribute, URL component, JavaScript, JSON, SQL, shell hoặc log.
- [ ] Framework auto-escaping/serializer đã được xác minh; không có encoder thủ công trùng với encoder tự động.
- [ ] URL được parse/build bằng API chuẩn; encode từng component và không encode toàn bộ URL.
- [ ] Với ngữ cảnh lồng nhau, từng lớp dùng encoder đúng cho grammar tương ứng (ví dụ URL component rồi HTML attribute).
- [ ] JSON dùng serializer đúng; client parse JSON và render text bằng API an toàn.
- [ ] Rich text chỉ được render qua luồng sanitizer allowlist và API dành riêng; text thường không đi vào `innerHTML`.
- [ ] Không decode để “gỡ escape” nếu không biết chính xác nguồn, encoding và số lần encode.
- [ ] SQL dùng parameterized query; process dùng API truyền đối số; log có cấu trúc và redact bí mật.
- [ ] Có test cho `&`, `<`, dấu nháy, literal entity string, `%`, `#`, Unicode và dữ liệu qua nhiều lớp.
- [ ] Dữ liệu cũ đã bị encode được xử lý bằng migration có kiểm kê và rollback, không decode hàng loạt theo phỏng đoán.

## Kết luận

Tránh double encoding bằng cách giữ dữ liệu nghiệp vụ ở dạng canonical qua parser, service và storage; chỉ mã hóa tại sink theo đúng ngữ cảnh. Template engine và JSON serializer thường đã có cơ chế tự động, vì vậy cần hiểu rõ trách nhiệm của framework trước khi thêm encoder thủ công. Khi dữ liệu nằm trong ngữ cảnh lồng nhau, có thể cần nhiều lớp encoding khác nhau, chẳng hạn URL component rồi HTML attribute; điều cần tránh là lặp cùng một phép mã hóa hoặc decode tùy tiện để đảo ngược nó. Quy tắc rõ ràng giữa các lớp giúp giao diện hiển thị đúng, API nhất quán và giảm nguy cơ XSS, injection cùng lỗi diễn giải.
