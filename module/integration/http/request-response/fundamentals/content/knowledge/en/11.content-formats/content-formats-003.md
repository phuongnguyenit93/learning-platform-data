# Văn bản thuần, HTML, JSON và XML trong giao tiếp HTTP

HTTP vận chuyển thông điệp giữa client và server, nhưng bản thân HTTP không yêu cầu body luôn là một kiểu dữ liệu cố định. Cùng một endpoint có thể trả về **văn bản thuần**, **HTML**, **JSON** hoặc **XML** tùy mục đích và khả năng hỗ trợ. Bên nhận cần biết mình đang nhận định dạng gì để hiển thị, giải mã hoặc phân tích cú pháp chính xác.

Bài này thuộc chương **Nội dung và định dạng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình HTTP request–response từ URL, method và status code đến header, body, phiên bản giao thức và kết nối, bài học tập trung vào **đặc điểm, cách dùng và cách xử lý bốn định dạng nội dung phổ biến**, đồng thời liên hệ với `Content-Type`, `Accept`, content negotiation, cache, redirect và lỗi truyền tải.

## 1. Định dạng nội dung nằm ở đâu trong HTTP?

Một thông điệp HTTP có phần điều khiển (method, URL hoặc status code), các header và có thể có body. Ví dụ response HTTP/1.1 rút gọn:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"name":"Bình giữ nhiệt"}
```

Đọc theo thứ tự:

1. `HTTP/1.1 200 OK` cho biết phiên bản được trình bày trong dòng trạng thái và kết quả xử lý request.
2. `Content-Type: application/json` cho biết **dạng biểu diễn nội dung** đang gửi là JSON.
3. Dòng trống phân cách header với body.
4. `{"id":42,"name":"Bình giữ nhiệt"}` là body; ứng dụng chỉ nên đọc thành một đối tượng dữ liệu sau khi giải mã và parse JSON thành công.

**Status code và media type trả lời hai câu hỏi khác nhau.** `200 OK` không đồng nghĩa với JSON; `404 Not Found` cũng có thể đi cùng JSON, HTML, XML hoặc text/plain. Một URL như `/products/42` không tự tiết lộ định dạng body của response.

Ở HTTP/2 và HTTP/3, thông điệp không còn được đóng khung trên đường truyền bằng dòng văn bản giống HTTP/1.1, nhưng ngữ nghĩa của `Content-Type` và sự phân biệt bốn định dạng vẫn như nhau.

### Cần phân biệt representation với dữ liệu nghiệp vụ

Một tài nguyên sản phẩm có thể có giá trị nghiệp vụ:

```text
Mã: 42
Tên: Bình giữ nhiệt
Giá: 129000 VND
Còn hàng: có
```

Để gửi qua HTTP, server chọn **representation** thích hợp. JSON có thể biểu diễn những trường có kiểu số/boolean; HTML có thể hiển thị thành trang để người đọc; XML mô hình hóa bằng element/attribute; text/plain có thể dùng câu chữ hoặc quy ước riêng. Chúng là các cách biểu diễn cùng thông tin, không phải bốn loại tài nguyên bắt buộc khác nhau.

## 2. So sánh nhanh bốn định dạng

| Định dạng | `Content-Type` thường gặp | Đặc điểm chính | Thường dùng khi |
|---|---|---|---|
| Văn bản thuần | `text/plain; charset=utf-8` | Chuỗi ký tự; không có cấu trúc máy hiểu chung | Trả thông báo, log, nội dung đơn giản |
| HTML | `text/html; charset=utf-8` | Markup gồm element và attribute; trình duyệt render | Trang web, giao diện để con người đọc |
| JSON | `application/json` | Giá trị có cấu trúc: object, array, string, number, boolean, null | REST API, web/mobile client, trao đổi dữ liệu |
| XML | `application/xml` hoặc `text/xml` | Cây element, attribute, namespace và text | Tích hợp hệ thống, dữ liệu tài liệu, hợp đồng XML |

Không có định dạng nào “tốt nhất” cho mọi bài toán. Chọn dựa trên người nhận, nhu cầu hiển thị, cấu trúc dữ liệu, hợp đồng tương thích và khả năng parse.

Ví dụ câu trả lời `Xin chào`:

```text
Xin chào
```

```html
<p>Xin chào</p>
```

```json
{"message":"Xin chào"}
```

```xml
<message>Xin chào</message>
```

Dù nói đến cùng một thông điệp, bốn body trên **không thể thay thế cho nhau** nếu phía nhận đang chờ cú pháp cụ thể. JSON parser sẽ không đọc trực tiếp `<message>Xin chào</message>` thành JSON; trình duyệt không tự suy ra một API contract chỉ từ câu text/plain.

## 3. Văn bản thuần: `text/plain`

### Văn bản thuần nghĩa là gì?

`text/plain` biểu diễn một chuỗi ký tự mà không gán ý nghĩa markup HTML hoặc cấu trúc dữ liệu JSON/XML cho chúng. Ví dụ một health-check hoặc endpoint trả thông báo:

```http
GET /health HTTP/1.1
Host: api.example.test
Accept: text/plain

```

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

OK
```

Với response này, nội dung `OK` chỉ là văn bản. Nếu hệ thống định nghĩa chính xác `OK` là tín hiệu khỏe mạnh thì đó là **hợp đồng của endpoint**, không phải ngữ nghĩa chung được `text/plain` đảm bảo.

Một ví dụ khác:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

Tên: Bình giữ nhiệt
Giá: 129000 VND
Còn hàng: có
```

Người đọc hiểu được, nhưng chương trình phải tự thỏa thuận cách tìm tên, giá và trạng thái. Chỉ cần thay `Giá:` thành `Giá bán:` hoặc đổi thứ tự dòng là parser viết thủ công có thể hỏng.

### Ưu điểm và giới hạn

- Dễ tạo, đọc bằng terminal, xem log và thử nghiệm thủ công.
- Ít ký hiệu cú pháp; thích hợp với thông báo ngắn hoặc dữ liệu thực sự chỉ là văn bản.
- Không có chuẩn chung về trường, kiểu dữ liệu, nesting hay validation cho mọi tài liệu `text/plain`.
- Ký tự xuống dòng, dấu phân tách và cấu trúc nếu có đều cần quy ước ứng dụng riêng.

**Đừng tự coi text/plain là HTML hoặc JSON.** Nếu body là `<b>Quan trọng</b>` nhưng server gửi `text/plain`, nên hiển thị nguyên văn chuỗi đó theo dạng văn bản; không dùng nội dung để tự suy đoán và render HTML.

## 4. HTML: `text/html`

HTML cung cấp **cấu trúc tài liệu** bằng element, attribute và text. Trình duyệt có thể tạo giao diện từ body HTML:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Thông tin sản phẩm</title>
</head>
<body>
  <main>
    <h1>Bình giữ nhiệt</h1>
    <p>Giá: 129.000 VND</p>
    <p>Còn hàng</p>
  </main>
</body>
</html>
```

Ở đây:

- `<h1>` và `<p>` giúp trình duyệt tổ chức và hiển thị nội dung.
- `lang="vi"` khai báo ngôn ngữ của tài liệu/element; nó không phải chỉ thị charset.
- `<meta charset="utf-8">` khai báo bộ mã ký tự trong HTML; nên thống nhất với `charset=utf-8` ở HTTP header và byte UTF-8 thực tế.
- Body HTML có thể liên kết CSS, JavaScript, ảnh và những tài nguyên khác. Trình duyệt có thể phát sinh **request HTTP tiếp theo** để tải chúng.

### HTML không tương đương JSON API

Client muốn dữ liệu để vẽ một ứng dụng thường cần đối tượng có trường cụ thể. Nếu chỉ nhận HTML, client có thể phải parse DOM rồi tìm phần tử, phương pháp dễ phụ thuộc vào cấu trúc giao diện. Ngược lại, trình duyệt cần trang web để người dùng xem thường dùng `text/html` một cách tự nhiên.

Cũng cần phân biệt:

- **Response HTML:** server gửi một trang `text/html` cho trình duyệt.
- **HTML form submission:** trình duyệt có thể gửi request với `application/x-www-form-urlencoded`, `multipart/form-data` hoặc `text/plain` theo cấu hình form; `Content-Type` của request **không bắt buộc là `text/html`** chỉ vì giao diện viết bằng HTML.

### HTML parser và an toàn nội dung

HTML parser của trình duyệt có các cơ chế phục hồi lỗi markup nên tài liệu thiếu thẻ đóng đôi khi vẫn render được. Đó không phải lý do để bỏ qua kiểm tra hoặc tin tưởng nội dung từ bên ngoài.

Nếu đưa văn bản người dùng vào trang HTML, cần escape/encode đúng ngữ cảnh; gán trực tiếp chuỗi không tin cậy vào `innerHTML` có thể dẫn đến **cross-site scripting (XSS)**. Với giao diện trình duyệt, có thể bổ sung `Content-Security-Policy` và `X-Content-Type-Options: nosniff` phù hợp, nhưng các header này không thay thế xử lý dữ liệu an toàn.

## 5. JSON: `application/json`

JSON là định dạng dữ liệu có cấu trúc gọn, phổ biến giữa backend với frontend, mobile client và service khác. Một response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": 42,
  "name": "Bình giữ nhiệt",
  "price": 129000,
  "currency": "VND",
  "inStock": true,
  "tags": ["gia dụng", "du lịch"],
  "discount": null
}
```

JSON có sáu nhóm giá trị căn bản:

| Kiểu JSON | Ví dụ | Ghi chú |
|---|---|---|
| Object | `{"id":42}` | Tập hợp các cặp tên–giá trị; tên property là string |
| Array | `["a","b"]` | Dãy phần tử có thứ tự |
| String | `"Xin chào"` | Chuỗi trong dấu nháy kép |
| Number | `129000`, `3.5` | Không có kiểu integer/float riêng trong cú pháp JSON |
| Boolean | `true`, `false` | Giá trị logic, không phải string |
| Null | `null` | Giá trị null, khác chuỗi `"null"` |

**Đối tượng JSON không phải lúc nào cũng là cấu trúc gốc.** Một tài liệu JSON hợp lệ có thể là array, string, number, boolean hoặc null, dù hợp đồng của một API cụ thể có thể yêu cầu object ở cấp cao nhất.

### Những quy tắc cú pháp dễ sai

```json
{"name":"Bình giữ nhiệt","inStock":true}
```

Là JSON hợp lệ. Các ví dụ dưới đây **không hợp lệ** theo JSON chuẩn:

```javascript
// Dùng nháy đơn và tên field không nằm trong nháy kép:
{name: 'Bình giữ nhiệt'}

// Dấu phẩy cuối:
{"id": 42,}

// Chèn chú thích trong tài liệu JSON:
{"id": 42 /* mã sản phẩm */}
```

Khi viết JSON, cần phân biệt:

- `"42"` là string, còn `42` là number.
- `"false"` là string, còn `false` là boolean.
- `null` là một giá trị, còn **không có property** là tình trạng khác.
- Thứ tự property của object không nên mang ngữ nghĩa nghiệp vụ; thứ tự phần tử trong array có ý nghĩa.
- JSON chỉ đảm bảo **cú pháp**, không tự xác nhận `price` phải dương, `currency` phải là `VND` hoặc `id` có tồn tại. Những ràng buộc đó thuộc schema và nghiệp vụ.

### Charset của JSON

Khi trao đổi JSON giữa các hệ thống không nằm trong một hệ sinh thái đóng, RFC 8259 yêu cầu **UTF-8**. Media type `application/json` không định nghĩa tham số `charset`, nên cách khai báo điển hình là:

```http
Content-Type: application/json
```

với body thực sự được mã hóa UTF-8. JSON phát ra trên mạng không nên có UTF-8 BOM. Đừng chỉ thêm `charset=utf-8` rồi nghĩ header đã chuyển đổi các byte của body thành UTF-8.

### Các subtype dùng cú pháp JSON

Một số media type có hậu tố `+json`, chẳng hạn:

```http
Content-Type: application/problem+json
```

Nội dung vẫn có thể được JSON parser đọc ở tầng cú pháp, nhưng mang **ngữ nghĩa khác JSON tùy ý**. Ví dụ `application/problem+json` được dùng cho thông tin lỗi có cấu trúc theo Problem Details. Một client cần kiểm tra schema/hợp đồng của subtype cụ thể sau bước parse JSON.

## 6. XML: `application/xml` và `text/xml`

XML biểu diễn dữ liệu bằng cây các element có thể chứa attribute, nội dung văn bản, phần tử lồng nhau và namespace. Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/xml; charset=utf-8

<?xml version="1.0" encoding="UTF-8"?>
<product xmlns="urn:example:catalog" id="42">
  <name>Bình giữ nhiệt</name>
  <price currency="VND">129000</price>
  <inStock>true</inStock>
</product>
```

Đọc nội dung:

- `<product>` là phần tử gốc; các phần tử `<name>`, `<price>` và `<inStock>` lồng trong nó.
- `id="42"` và `currency="VND"` là attribute.
- `xmlns="urn:example:catalog"` khai báo namespace mặc định. Namespace giúp phân biệt các tên element/attribute có thể trùng chữ nhưng thuộc các từ vựng XML khác nhau.
- Dữ liệu bên trong element như `129000` và `true` về mặt XML là **text**; chỉ khi kết hợp schema hoặc logic ứng dụng thì mới xác định kiểu số/boolean.

XML có thể biểu diễn nội dung tài liệu trộn văn bản với markup, và phù hợp với các hệ thống có hợp đồng XML/XSD, namespace hoặc các tiêu chuẩn tích hợp lâu đời.

### Khác biệt thực chất với JSON

| Vấn đề | JSON | XML |
|---|---|---|
| Tổ chức dữ liệu | Object/array/primitive | Cây element/attribute/text |
| Kiểu giá trị nguyên thủy | Có number, boolean, null, string | Giá trị element/attribute thường là text, có thể gán kiểu qua schema |
| Namespace | Không có cơ chế namespace cú pháp tương đương XML | Có namespace bằng URI |
| Kiểm tra cấu trúc | Thường dùng JSON Schema hoặc hợp đồng API | Có thể dùng XSD/Relax NG/hợp đồng XML |
| Nội dung tài liệu có markup lẫn text | Không phải mục tiêu chính | Hỗ trợ mixed content |

Ví dụ, JSON có `"inStock":true` là boolean thật; XML có `<inStock>true</inStock>` chỉ là text theo cú pháp XML. Parser và schema quyết định cách chuyển thành kiểu logic.

### Quy tắc XML cần nhớ

- XML phân biệt chữ hoa/thường ở tên element: `<Name>` và `<name>` không phải cùng một tên.
- XML phải **well-formed**: thẻ lồng đúng, đóng đúng, có một document element, attribute được trích dẫn hợp lệ.
- Ký tự đặc biệt cần escape trong nội dung, như `&amp;` cho `&` và `&lt;` cho dấu `<` khi đó là ký tự dữ liệu.
- Thứ tự element có thể quan trọng theo schema hoặc hợp đồng tích hợp.
- Với XML, bộ xử lý cần tuân thủ các quy tắc encoding của XML kết hợp với metadata truyền tải; tránh để `Content-Type` và prolog `encoding` mâu thuẫn.

**An toàn parser:** với XML nhận từ bên ngoài, cấu hình parser để không tự nạp external entity, tài nguyên mạng hoặc DTD không cần thiết. Nếu xử lý thiếu an toàn, XML có thể dẫn tới lỗi kiểu **XML External Entity (XXE)** hoặc tiêu tốn tài nguyên quá mức.

## 7. Cùng tài nguyên, bốn cách biểu diễn

Giả sử `GET /products/42` có thể cung cấp nhiều representation cho cùng sản phẩm. Các ví dụ sau minh họa **body** tương ứng; mỗi response cần khai báo đúng media type.

### Văn bản thuần

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Vary: Accept

Bình giữ nhiệt
Giá: 129000 VND
Còn hàng
```

### HTML

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Vary: Accept

<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Sản phẩm 42</title></head>
  <body>
    <h1>Bình giữ nhiệt</h1>
    <p>Giá: 129000 VND</p>
    <p>Còn hàng</p>
  </body>
</html>
```

### JSON

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{"id":42,"name":"Bình giữ nhiệt","price":129000,"currency":"VND","inStock":true}
```

### XML

```http
HTTP/1.1 200 OK
Content-Type: application/xml; charset=utf-8
Vary: Accept

<?xml version="1.0" encoding="UTF-8"?>
<product id="42">
  <name>Bình giữ nhiệt</name>
  <price currency="VND">129000</price>
  <inStock>true</inStock>
</product>
```

**Lưu ý:** đây là ví dụ về khả năng cung cấp nhiều representation, không có nghĩa mọi API tự hỗ trợ cả bốn. Nếu server chỉ hỗ trợ JSON, client yêu cầu XML cũng không làm server tự chuyển sang XML.

Trong các response minh họa, `Vary: Accept` có ích khi server thực sự chọn representation dựa trên `Accept`. Nó báo cho cache rằng cùng URL có thể cho kết quả khác tùy header `Accept` của request.

## 8. `Content-Type` và `Accept` làm việc cùng nhau như thế nào?

Hai header rất hay bị nhầm:

| Header | Ai gửi? | Ý nghĩa |
|---|---|---|
| `Content-Type` trong request | Client | **Body tôi đang gửi** theo định dạng nào? |
| `Accept` trong request | Client | **Response tôi muốn nhận** thuộc những media type nào? |
| `Content-Type` trong response | Server | **Body tôi trả về** thuộc định dạng nào? |

Ví dụ gửi dữ liệu JSON và mong nhận HTML:

```http
POST /preview HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: text/html

{"title":"Thông báo"}
```

Nếu endpoint hỗ trợ, server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<h1>Thông báo</h1>
```

Không có mâu thuẫn: request JSON và response HTML là hai hướng truyền khác nhau.

### Media range và thứ tự ưu tiên của `Accept`

```http
Accept: application/json;q=1.0, text/html;q=0.8, application/xml;q=0.5
```

Client nói rằng JSON được ưu tiên hơn HTML, rồi XML. `q` là trọng số chất lượng trong khoảng `0`–`1`; `q=0` có nghĩa không chấp nhận media range tương ứng theo quy tắc chọn phù hợp. Khi không ghi `q`, mặc định là `1`.

Các giá trị `text/*` và `*/*` trong `Accept` là **media range** với ký tự đại diện, không phải định dạng cụ thể của body. Khi trả response thực tế, server vẫn nên khai báo media type cụ thể như `text/html`, `application/json`.

Nếu không tìm được representation đáp ứng yêu cầu, server **có thể** trả `406 Not Acceptable`; HTTP cũng cho phép server bỏ qua sở thích được nêu trong `Accept` trong một số trường hợp. Vì vậy cần xem **response thực tế** thay vì suy đoán chỉ từ request.

Nếu body request có media type mà endpoint không hỗ trợ, ví dụ gửi XML cho một endpoint chỉ nhận JSON, server có thể trả **`415 Unsupported Media Type`**. `406` và `415` là hai vấn đề ở hai chiều giao tiếp khác nhau.

### Content negotiation liên quan đến cache

Nếu server hỗ trợ cả HTML lẫn JSON cho cùng URL và chọn dựa trên `Accept`, hãy xét:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept
Cache-Control: public, max-age=60

{"id":42,"name":"Bình giữ nhiệt"}
```

`Vary: Accept` cho phép cache nhận biết request có `Accept` khác nhau có thể cần representation khác nhau. Nếu bỏ qua điều này khi cache chia sẻ, một client muốn JSON có thể nhận nhầm response HTML đã lưu trước đó. Các điều kiện cache còn phụ thuộc `Cache-Control`, status code và những header khác.

## 9. Method, status code, redirect và body: điều gì không đổi?

Media type không quyết định method hoặc status code:

- `GET` thường lấy representation để đọc; response `200 OK` có thể chứa text, HTML, JSON hoặc XML.
- `POST`/`PUT`/`PATCH` có thể mang body theo định dạng mà endpoint chấp nhận. Method nói lên ngữ nghĩa thao tác, còn `Content-Type` cho biết dạng body.
- `201 Created` có thể trả JSON mô tả tài nguyên mới; `Location` có thể trỏ tới URI của tài nguyên.
- `400 Bad Request` hoặc `404 Not Found` có thể mang trang HTML, đoạn text hoặc cấu trúc lỗi JSON/XML. **Status code là tín hiệu thành/bại**, không phải định dạng.
- `204 No Content` và `304 Not Modified` **không có message body**; response cho request `HEAD` cũng không chứa body. Đừng cố JSON.parse hoặc XML.parse từ body không tồn tại.

### Response lỗi có thể khác định dạng mong đợi

Giả sử một ứng dụng luôn muốn JSON:

```http
GET /api/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Nhưng một reverse proxy gặp lỗi và trả:

```http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html; charset=utf-8

<html><body><h1>Bad Gateway</h1></body></html>
```

Nếu client gọi JSON parser ngay mà không kiểm tra, lỗi “unexpected token '<'” có thể che đi nguyên nhân thật là HTTP `502`. Cần xem cả **status**, `Content-Type` và body thực tế trước khi phân tích dữ liệu.

### Redirect cũng là response HTTP

Ví dụ:

```http
HTTP/1.1 302 Found
Location: /login
Content-Type: text/html; charset=utf-8

<p>Vui lòng đăng nhập.</p>
```

Chức năng redirect được quyết định bởi **status `302` và `Location`**, không phải `Content-Type`. Một client tự đi theo redirect có thể nhận HTML ở `/login` ngay cả khi request ban đầu nhắm tới endpoint JSON. Khi debug “API trả HTML thay vì JSON”, hãy xem cả **chuỗi redirect** và URL cuối cùng.

## 10. Bộ mã ký tự và nén ảnh hưởng thế nào?

Media type chỉ là một phần của cách đọc body. Với văn bản, bên nhận còn phải giải mã byte:

```text
Byte body nhận được
    ↓ nếu Content-Encoding: gzip thì giải nén
Byte của representation
    ↓ giải mã ký tự theo media type/charset và quy tắc định dạng
Chuỗi ký tự Unicode
    ↓ parse theo text/plain, HTML, JSON hoặc XML
Giá trị/tài liệu có ý nghĩa với ứng dụng
```

Ví dụ:

```http
Content-Type: text/html; charset=utf-8
Content-Encoding: gzip
```

Đây là **HTML được mã hóa UTF-8 và nén gzip**. `gzip` không phải charset, và `UTF-8` không phải thuật toán nén.

Những điểm cần nhớ:

- Với `text/plain` và `text/html`, khai báo `charset=utf-8` khi thực sự gửi UTF-8 giúp bên nhận xử lý rõ ràng.
- Với `application/json`, JSON trao đổi qua các hệ thống phải dùng UTF-8 theo RFC 8259; đăng ký media type `application/json` không định nghĩa `charset`.
- XML có quy tắc xác định encoding riêng, có thể sử dụng thông tin HTTP và khai báo `<?xml ... encoding="UTF-8"?>`. Cần tránh mâu thuẫn giữa byte thực tế và khai báo.
- `Content-Length` (nếu áp dụng) đếm **byte**, không đếm số ký tự. Tiếng Việt trong UTF-8 có thể sử dụng nhiều byte cho mỗi code point.
- `Content-Language: vi` mô tả ngôn ngữ nội dung, không phải media type hay charset.

Không có một cơ chế mặc định charset duy nhất để áp dụng tùy tiện cho mọi media type khi `charset` vắng mặt. Muốn giải mã chính xác phải dựa trên đặc tả định dạng, metadata nhận được và hợp đồng tích hợp.

## 11. Chọn định dạng trong thực tế

Xét một vài trường hợp:

| Nhu cầu | Lựa chọn thường hợp lý | Lý do |
|---|---|---|
| Trả chuỗi `OK` cho công cụ quan sát đơn giản | `text/plain` | Dễ đọc, ít cú pháp |
| Phục vụ trang sản phẩm để người dùng xem | `text/html` | Có markup và hành vi render của trình duyệt |
| Cung cấp sản phẩm cho ứng dụng web/mobile | `application/json` | Cấu trúc gọn, hỗ trợ kiểu dữ liệu phổ biến |
| Tích hợp dịch vụ yêu cầu XSD và namespace | `application/xml` | Phù hợp hợp đồng/schema XML |
| Trả lỗi có cấu trúc theo Problem Details | `application/problem+json` | Dùng ngữ nghĩa chuẩn hóa trên cú pháp JSON |

Bảng này thể hiện xu hướng sử dụng, không phải giới hạn của giao thức. Một hệ thống hoàn toàn có thể dùng XML cho API hoặc HTML cho phần thông tin lỗi nếu hợp đồng yêu cầu.

### Tiêu chí lựa chọn

1. **Ai là bên nhận?** Người đọc qua trình duyệt, chương trình gọi API hay hệ thống tích hợp dùng chuẩn ngành?
2. **Có cần cấu trúc có kiểu dữ liệu không?** JSON hỗ trợ number/boolean/null trực tiếp; XML có thể kết hợp schema; text/plain không có schema chung.
3. **Có cần tài liệu và markup phức tạp không?** HTML để trình duyệt render; XML hỗ trợ cấu trúc tài liệu và namespace.
4. **Khả năng tương thích hiện tại là gì?** Bên gửi và bên nhận cần thống nhất media type, encoding, schema và phiên bản hợp đồng.
5. **An toàn và hiệu năng xử lý?** Không format nào miễn nhiễm rủi ro input; cần cấu hình parser, giới hạn kích thước và xác thực dữ liệu đúng cách.

Không nên quyết định chỉ dựa vào độ dài tệp. JSON thường gọn hơn XML trong nhiều trường hợp, nhưng cấu trúc dữ liệu, tên field, whitespace, nén và hợp đồng có thể làm kết quả thực tế khác nhau.

## 12. Thực hành bằng HTTP và `curl`

Các URL `api.example.test` là địa chỉ minh họa, dùng để đọc cú pháp; không phải server thật để gọi.

### Nhận JSON

```bash
curl -i 'https://api.example.test/products/42' \
  -H 'Accept: application/json'
```

Quan sát status code, `Content-Type` và body. Nếu server trả `application/json`, client có thể parse JSON và kiểm tra cấu trúc theo API contract.

### Nhận HTML

```bash
curl -i 'https://api.example.test/products/42' \
  -H 'Accept: text/html'
```

Nếu endpoint hỗ trợ HTML, response có thể chứa tài liệu `text/html`. Cùng URL có thể cho representation khác; `Vary: Accept` cần được cân nhắc khi có cache.

### Nhận XML

```bash
curl -i 'https://api.example.test/products/42' \
  -H 'Accept: application/xml'
```

Nếu server hỗ trợ, kiểm tra media type và parse XML bằng XML parser có cấu hình an toàn. Đừng giả định XML chỉ vì request đã gửi `Accept: application/xml`.

### Gửi JSON

```bash
curl -i 'https://api.example.test/products' \
  -X POST \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"name":"Bình giữ nhiệt","price":129000}'
```

Trong request này:

- `Content-Type` mô tả body bạn đang gửi.
- `Accept` mô tả media type response mong muốn.
- `--data-binary` giúp gửi chính xác các byte của đối số. Với chữ tiếng Việt, môi trường gửi vẫn cần encode dữ liệu đúng UTF-8.
- `-i` hiển thị response header; các tùy chọn curl không biến server thành endpoint hỗ trợ JSON nếu server không hỗ trợ.

### Kiểm tra redirect

```bash
curl -i 'https://api.example.test/products/42'
```

```bash
curl -i -L 'https://api.example.test/products/42'
```

Lệnh đầu hiển thị response ban đầu. `-L` cho phép curl theo redirect; khi so sánh hai cách gọi, có thể phát hiện response HTML của trang đăng nhập xuất hiện sau redirect. Với endpoint thật, cần kiểm tra các yêu cầu xác thực và bảo vệ thông tin đăng nhập.

### Quy trình debug khi client nhận sai định dạng

1. Xem **URL, method, status code** của response cuối cùng và các response redirect trung gian.
2. Đọc `Content-Type` **thực tế** của response, không suy đoán từ URL hoặc header `Accept` đã gửi.
3. Nếu có `Content-Encoding`, xác định công cụ đã giải nén response hay chưa.
4. Giải mã ký tự phù hợp và **chọn parser đúng**: text reader, HTML parser, JSON parser hay XML parser.
5. Kiểm tra cú pháp; sau đó mới kiểm tra schema và giá trị nghiệp vụ.
6. Nếu server trả `406`, `415`, `400` hoặc `5xx`, đọc body lỗi theo **media type được trả về**, vì trang lỗi của proxy có thể khác định dạng thông thường của API.
7. Khi một URL có nhiều representation và cache, kiểm tra `Vary: Accept` cùng các header cache khác.

## 13. Những lỗi phổ biến và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| JSON parser báo ký tự `<` ở đầu | Response là HTML (trang lỗi, redirect đến login, reverse proxy) | Kiểm tra status, URL cuối, `Content-Type` và raw body |
| JSON parser lỗi dấu phẩy cuối | JSON không đúng cú pháp | Sửa tài liệu JSON, không parse như JavaScript object literal |
| XML parser báo không đóng thẻ | XML không well-formed | Xác định vị trí lỗi, sửa markup hoặc dữ liệu được escape |
| Chữ tiếng Việt bị sai | Header charset và byte không khớp; decode sai | Xác minh encoding nguồn, bytes, charset/quy tắc định dạng |
| API trả `415` khi gửi XML | Endpoint không hỗ trợ media type của request | Đổi `Content-Type` và body đúng hợp đồng, không chỉ đổi header |
| API trả `406` khi yêu cầu XML | Server không có representation XML được chấp nhận | Chọn định dạng server hỗ trợ hoặc thay hợp đồng |
| Client cố parse response `204` | HTTP `204` không có body | Xử lý riêng status không có body |
| Dữ liệu số từ XML thành string | Giá trị XML là text trừ khi được diễn giải theo schema | Chuyển kiểu dựa trên schema/hợp đồng |
| Browser hiển thị dữ liệu người dùng thành HTML | Đưa nội dung không tin cậy vào HTML sai ngữ cảnh | Escape đúng ngữ cảnh, tránh `innerHTML` tùy tiện |
| XML parser đọc file hoặc URL ngoài ý muốn | Cho phép external entity/DTD không an toàn | Hạn chế entity resolution, DTD/tài nguyên ngoài theo yêu cầu sử dụng |

### Một response đầy đủ cần được kiểm tra ở nhiều lớp

Ví dụ một ứng dụng nhận:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"price":"một trăm nghìn"}
```

Đây có thể là JSON **đúng cú pháp** nhưng **sai schema** nếu API yêu cầu `price` là number. Ngược lại:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

{"price":100000}
```

Body nhìn giống JSON, nhưng server **khai báo văn bản thuần**. Chương trình không nên lặng lẽ coi đó là JSON chỉ dựa trên ký tự `{`. Nếu hợp đồng thật sự yêu cầu JSON, đây là lỗi không nhất quán giữa header, body hoặc cấu hình server cần được sửa rõ ràng.

## 14. Tự kiểm tra kiến thức

**Câu 1.** Server trả `Content-Type: text/plain; charset=utf-8` với body `<h1>Hello</h1>`. Client nên hiểu nội dung theo định dạng nào?

**Đáp án:** text/plain. Chuỗi `<h1>Hello</h1>` là văn bản, không phải tài liệu HTML theo media type đã khai báo.

**Câu 2.** Client gửi `Accept: application/xml` nhưng server trả `Content-Type: application/json`. Có thể gọi XML parser trực tiếp không?

**Đáp án:** Không. `Accept` chỉ nêu mong muốn. Cần kiểm tra response thực tế; nếu hợp đồng yêu cầu XML, xử lý như trường hợp server không đáp ứng yêu cầu hoặc cấu hình negotiation chưa phù hợp.

**Câu 3.** JSON `{"active":"true"}` và `{"active":true}` có cùng kiểu dữ liệu không?

**Đáp án:** Không. `"true"` là string, `true` là boolean. Kiểm tra schema sau parse để phát hiện lỗi kiểu dữ liệu.

**Câu 4.** XML `<price currency="VND">129000</price>` có thể parse ra số `129000` ngay từ cú pháp XML không?

**Đáp án:** Parser XML đọc nội dung là text; ứng dụng hoặc schema sẽ xác định cách diễn giải thành số.

**Câu 5.** Client được redirect tới trang đăng nhập HTML sau khi gọi API JSON. Lỗi này nằm ở JSON parser hay ở quá trình giao tiếp HTTP?

**Đáp án:** JSON parser chỉ báo không thể đọc body HTML như JSON. Cần điều tra redirect, xác thực, status và `Content-Type`. Nguyên nhân nằm ở luồng HTTP/ứng dụng trả representation khác hợp đồng mong đợi.

**Câu 6.** Một URL trả HTML khi `Accept: text/html` và JSON khi `Accept: application/json`. Header response nào giúp cache phân biệt hai biến thể?

**Đáp án:** `Vary: Accept`. Điều này vẫn phải kết hợp với các quy tắc cache liên quan.

## Ghi nhớ

- **`text/plain`** là văn bản; **`text/html`** là tài liệu markup để trình duyệt render.
- **`application/json`** biểu diễn dữ liệu có cấu trúc với string, number, boolean, null, object và array.
- **`application/xml`** biểu diễn cây XML với element, attribute, text và namespace; kiểu dữ liệu bổ sung thường đến từ schema.
- **`Content-Type` mô tả body thực tế**; **`Accept` mô tả định dạng response mong muốn**. Header không tự chuyển đổi byte hoặc cú pháp body.
- Khi debug, đọc **status, URL cuối, headers và body thực tế**, nhận diện encoding, chọn parser đúng rồi mới kiểm tra schema và nghiệp vụ.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: representation, Content-Type, Accept, status code](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: Vary và cache](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 8259 — JSON Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html)
- [RFC 7303 — XML Media Types](https://www.rfc-editor.org/rfc/rfc7303.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [WHATWG HTML Standard](https://html.spec.whatwg.org/multipage/)
- [W3C Extensible Markup Language (XML) 1.0](https://www.w3.org/TR/xml/)
- [IANA Media Types Registry](https://www.iana.org/assignments/media-types/media-types.xhtml)
