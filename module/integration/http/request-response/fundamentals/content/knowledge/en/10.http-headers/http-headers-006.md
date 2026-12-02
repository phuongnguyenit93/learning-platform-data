# Content-Type, Content-Encoding và Content-Language

Khi client gửi request hoặc server trả response, **body không tự mô tả đầy đủ cách phải hiểu các byte bên trong**. Có những byte là JSON, có byte là ảnh, có content đã được nén bằng gzip, và có biểu diễn được viết cho người đọc tiếng Việt. Ba trường HTTP — `Content-Type`, `Content-Encoding` và `Content-Language` — trả lời **ba câu hỏi khác nhau** về content và biểu diễn (*representation*).

Đây là bài thuộc chương **Trường HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, với mục tiêu hiểu hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối. Nắm vững bộ ba field này giúp xử lý đúng body, thương lượng nội dung, cache, redirect và các lỗi truyền tải khi client, server hoặc proxy không thống nhất ý nghĩa của thông điệp.

Sau khi học, bạn có thể:

- Phân biệt **media type**, **content coding**, **ngôn ngữ của biểu diễn** và **character encoding (charset)**.
- Đọc và tạo các giá trị `Content-Type` với media type/subtype và tham số như `charset` hoặc `boundary`.
- Hiểu thứ tự áp dụng và giải mã `Content-Encoding`, tính `Content-Length` trên byte thực và phân biệt với `Transfer-Encoding`.
- Phân tích `Content-Language` theo language tag; liên hệ nó với `Accept-Language` và một body có nhiều ngôn ngữ.
- Kết hợp `Accept`, `Accept-Encoding`, `Accept-Language` với `Vary` và status `406`, `415` khi debug.
- Viết Java đọc các trường và giải mã một biểu diễn gzip mà không tự đoán định dạng từ URL hoặc tên file.

## 1. Ba trường, ba câu hỏi độc lập

Xem phần header của một response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Encoding: gzip
Content-Language: vi
Vary: Accept-Encoding, Accept-Language
~~~

Đây chỉ là **status line và header fields** để minh họa; chưa gồm ranh giới kết thúc header, cách đóng khung content và dữ liệu gzip.

| Trường | Câu hỏi chính | Cách diễn giải ví dụ |
|---|---|---|
| `Content-Type` | **Đây là dữ liệu loại gì?** | Nội dung là HTML, văn bản dùng bảng mã UTF-8 |
| `Content-Encoding` | **Biểu diễn đã được áp dụng content coding nào?** | Byte content được mã hóa/nén bằng gzip; cần giải mã gzip để lấy HTML |
| `Content-Language` | **Biểu diễn hướng tới người đọc/ngôn ngữ nào?** | Biểu diễn chủ yếu hướng đến đối tượng đọc tiếng Việt |

Ba thông tin này **không thay thế nhau**. `gzip` không nói rằng nội dung là HTML hay JSON. `vi` không nói byte được mã hóa bằng UTF-8. Và `text/html` không tự chứng minh nội dung là tiếng Việt.

Một biểu diễn hoàn toàn có thể là **JSON + gzip + tiếng Anh**, hoặc **HTML không nén + tiếng Việt**. Ngay cả khi không có `Content-Encoding`, request/response vẫn có thể dùng `Content-Type` và `Content-Language`.

### 1.1. Các tầng xử lý body

Về mặt tư duy, quá trình nhận response chứa nội dung có thể hình dung:

~~~text
Byte đã đến client theo framing của giao thức
  → xác định ranh giới thông điệp / thu thập content bytes
  → giải mã Content-Encoding (nếu có)
  → xác định media type và charset theo Content-Type
  → diễn giải cấu trúc dữ liệu: HTML, JSON, XML, ảnh...
  → sử dụng Content-Language như metadata ngôn ngữ
~~~

**Thứ tự xử lý không thể đảo tùy tiện.** Ví dụ, cố parse JSON trực tiếp từ byte gzip sẽ thất bại. Ngược lại, không phải cứ thấy `Content-Language: vi` là có thể giải mã byte bằng một “bảng mã tiếng Việt” nào đó; phải xem media type và charset.

### 1.2. Bộ ba này thuộc nhóm nào?

Theo ngữ nghĩa HTTP, đây là những **representation metadata fields**. Chúng mô tả biểu diễn gắn với content của message trong ngữ cảnh hiện tại và có thể được sử dụng ở **cả request lẫn response**:

~~~http
POST /documents HTTP/1.1
Host: api.example
Content-Type: text/plain; charset=utf-8
Content-Language: vi
Content-Length: 5

Chào
~~~

Body ví dụ là đúng bốn ký tự `Chào` nhưng dài **5 byte UTF-8** (C: 1, h: 1, à: 2, o: 1), với giả định không gửi thêm byte xuống dòng. Trong request, hai field mô tả **content đang gửi lên server**. Response sau đó có thể có `Content-Type` và `Content-Language` khác để mô tả **content được trả về**.

> **Nguyên tắc:** Đừng gọi cả ba là “response headers”. Chúng mô tả biểu diễn ở chiều đang mang content, dù thông điệp đi từ client sang server hay ngược lại.

## 2. Content-Type: media type của biểu diễn

`Content-Type` khai báo **media type** của biểu diễn. Media type thường có cấu trúc:

~~~text
type "/" subtype *( ";" parameter )
~~~

Ví dụ:

~~~http
Content-Type: application/json
Content-Type: text/html; charset=utf-8
Content-Type: image/png
Content-Type: application/problem+json
Content-Type: multipart/form-data; boundary=----LessonBoundary7
~~~

Trong mỗi thông điệp cụ thể, `Content-Type` thông thường chứa **một media type**, không phải danh sách các media type như `Accept`. Nhiều dòng `Content-Type` mâu thuẫn không phải cách hợp lệ để nói rằng một body “vừa là JSON vừa là HTML”.

### 2.1. Type và subtype

| Ví dụ | Loại dữ liệu được khai báo | Gợi ý xử lý |
|---|---|---|
| `text/plain` | Văn bản thuần | Có thể hiển thị như text, cần xét charset |
| `text/html` | HTML | Parser/render HTML theo chính sách bảo mật |
| `application/json` | JSON | JSON parser, không dùng HTML parser |
| `application/xml` | XML | XML parser có cấu hình an toàn |
| `image/png` | Ảnh PNG | Bộ giải mã ảnh PNG |
| `application/pdf` | PDF | Bộ đọc PDF |
| `application/octet-stream` | Chuỗi byte chung | Không tự suy đoán kiểu cụ thể |
| `application/problem+json` | Chi tiết lỗi dạng JSON theo Problem Details | JSON parser và schema tương ứng |

Subtype có thể dùng **structured syntax suffix** như `+json`. Điều này cho phép nhận diện cấu trúc JSON cơ bản của media type `application/problem+json`, nhưng **không** có nghĩa mọi subtype kết thúc `+json` có cùng schema nghiệp vụ.

Media type không phải định dạng nén: `Content-Type: application/json` có thể cùng xuất hiện với `Content-Encoding: gzip`. Media type vẫn là JSON sau khi giải mã content coding.

### 2.2. Không phân biệt chữ hoa–thường cho tên media type, nhưng phải giữ tham số đúng quy tắc

~~~http
Content-Type: TEXT/HTML; CHARSET=UTF-8
~~~

Về media type, `TEXT/HTML` tương đương `text/html`; tên tham số `CHARSET` tương đương `charset`. Với charset, `UTF-8` cũng là cùng tên mã hóa với `utf-8`. Nhưng giá trị tham số của *mọi* media type **không** đồng nhất về cách so sánh; một tham số có thể chứa định danh phân biệt hoa–thường.

Ví dụ `boundary` của multipart:

~~~http
Content-Type: multipart/form-data; boundary=----LessonBoundary7
~~~

Body của multipart phải sử dụng **đúng giá trị boundary** đã khai báo (thêm dấu `--` theo cú pháp multipart khi tạo dòng phân cách). Không chuyển toàn bộ giá trị `Content-Type` sang chữ thường, vì như vậy có thể làm sai boundary và khiến server không thể phân tích các phần.

### 2.3. Charset là gì? Khác ngôn ngữ như thế nào?

`charset` là một tham số của **một số media type** để mô tả cách biểu diễn ký tự thành byte. Nó không phải một HTTP field riêng và **không phải ngôn ngữ**.

~~~http
Content-Type: text/plain; charset=utf-8
Content-Language: vi
~~~

- `charset=utf-8`: byte cần được giải mã theo UTF-8 để nhận được ký tự văn bản.
- `Content-Language: vi`: văn bản dành cho người đọc tiếng Việt.

Một tài liệu tiếng Việt cũng có thể là ảnh PNG với chữ được vẽ thành pixel, khi đó `charset` không có ý nghĩa cho byte ảnh. Ngược lại, một tài liệu UTF-8 có thể chứa tiếng Anh, tiếng Việt, Nhật hoặc nhiều ngôn ngữ cùng lúc.

Với **`application/json`**, dữ liệu JSON trao đổi giữa các hệ thống cần được mã hóa UTF-8 theo RFC 8259. Không mặc định có thể dùng mọi charset tùy ý cho JSON; định nghĩa media type `application/json` cũng không định nghĩa tham số `charset` làm thay đổi cách hiểu nội dung. Với các media type khác, phải theo quy tắc của chính media type đó.

### 2.4. Content-Type không đủ để bảo đảm content hợp lệ

Một server có thể gửi:

~~~http
Content-Type: application/json
~~~

nhưng body thực lại là HTML lỗi hoặc byte không phải JSON. Header là **khai báo loại nội dung**, không phải bằng chứng các byte đã hợp lệ theo schema hoặc ngữ pháp. Client vẫn cần kiểm tra status, content coding, parse nội dung và validate dữ liệu đầu vào.

**Không suy đoán media type chỉ từ đuôi URL.** `/data.json` có thể trả error HTML, `/download` có thể trả PDF, và một response `204 No Content` có thể không có body. Tránh giả định dựa trên filename extension mà bỏ qua header/status và byte thực.

Trong trình duyệt, việc đoán media type (*content sniffing*) có thể gây vấn đề an toàn khi nội dung không đáng tin được xem là HTML/script. Với những response phù hợp, server nên khai báo `Content-Type` chính xác và có thể dùng `X-Content-Type-Options: nosniff` để hạn chế một số hành vi sniffing của browser. Trường `nosniff` không thay thế chính sách kiểm soát dữ liệu và xử lý output.

## 3. Content-Encoding: content coding áp dụng lên biểu diễn

`Content-Encoding` chỉ ra content coding đã được áp dụng cho dữ liệu của biểu diễn. Content coding thường được dùng để **nén** hoặc biến đổi biểu diễn trước khi truyền.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
~~~

Đây mới là các field ví dụ; nếu có body thực, sau phần header sẽ là byte gzip tương ứng với JSON, **không phải JSON text thô**.

### 3.1. Những content coding thường gặp

| Giá trị | Ý nghĩa | Ghi chú |
|---|---|---|
| `gzip` | Định dạng gzip dựa trên DEFLATE | Phổ biến cho nội dung văn bản và API |
| `br` | Brotli content coding | Thường dùng cho asset web và các client có hỗ trợ |
| `deflate` | DEFLATE theo định nghĩa content coding HTTP | Không đồng nhất với gzip dù cùng liên quan thuật toán nén |
| `zstd` | Zstandard content coding | Cần bảo đảm cả bên gửi và nhận hỗ trợ |

Tên content coding được nhận diện không phân biệt chữ hoa–thường theo định nghĩa HTTP. Tuy nhiên, **byte đã mã hóa** không phải chuỗi text để tự sửa hoa–thường.

Khi **không áp dụng content coding**, thông thường **không gửi `Content-Encoding`**. `identity` xuất hiện đặc biệt trong ngữ pháp `Accept-Encoding` để biểu thị không mã hóa; không dùng `Content-Encoding: identity` như một lựa chọn mặc định cho mọi response.

### 3.2. Nếu có nhiều lớp coding, thứ tự rất quan trọng

~~~http
Content-Type: application/json
Content-Encoding: gzip, br
~~~

Theo ngữ nghĩa HTTP, các coding được liệt kê theo **thứ tự áp dụng** lên biểu diễn: trước tiên gzip, sau đó Brotli. Bên nhận phải **giải mã theo thứ tự ngược**:

~~~text
JSON bytes
   └─ áp dụng gzip
         └─ áp dụng br
               └─ gửi content bytes qua HTTP

Byte nhận được
   └─ giải mã br
         └─ giải mã gzip
               └─ lấy JSON bytes để parse
~~~

Nếu client đọc `gzip, br` rồi giải mã gzip trước, nó sẽ cố giải mã sai lớp ngoài cùng. Hỗ trợ nhiều coding cũng không có nghĩa phải tự ghép các byte hay đảo thứ tự header theo thứ tự ưu tiên yêu thích.

Trong thực tế, server thường chọn một coding phù hợp. Ví dụ `gzip, br` ở trên chủ yếu để làm rõ **quy tắc thứ tự**, không phải đề xuất nén lồng nhau trong mọi ứng dụng.

### 3.3. Content-Encoding có thể xuất hiện trong request

Client có thể gửi body đã nén:

~~~http
POST /uploads HTTP/1.1
Host: api.example
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 37

[37 byte gzip giả định, không phải dòng chữ này]
~~~

Đoạn trên là **sơ đồ minh họa, không phải request thô có thể gửi trực tiếp**: phần body trong ngoặc vuông là chú thích, không phải 37 byte gzip thật. Trong triển khai, client phải tạo byte gzip thực, đo độ dài sau nén và chỉ gửi khi server hỗ trợ content coding này.

Nếu server không hỗ trợ media type hoặc content coding của **request content**, nó có thể trả `415 Unsupported Media Type`. Client không nên tự suy luận rằng vì mình chấp nhận gzip response thì endpoint cũng tự động chấp nhận gzip request.

### 3.4. Content-Encoding khác `Transfer-Encoding`

Đây là lỗi rất thường gặp khi đọc HTTP:

| Khía cạnh | `Content-Encoding` | `Transfer-Encoding` |
|---|---|---|
| Mô tả | Coding gắn với **biểu diễn** | Transfer coding gắn với **cách truyền thông điệp HTTP/1.1** |
| Ví dụ | `gzip`, `br` | `chunked` |
| Vai trò | Client giải mã để lấy dữ liệu biểu diễn | HTTP parser xác định framing/chunk và phục hồi content |
| Qua proxy | Là metadata của biểu diễn, không mặc nhiên bị bỏ | Transfer coding của từng chặng phải được xử lý theo giao thức |
| HTTP/2, HTTP/3 | Vẫn có thể có `Content-Encoding` | Không dùng `Transfer-Encoding: chunked` |

Ví dụ minh họa ở HTTP/1.1:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked
~~~

Không có mâu thuẫn: **JSON được gzip thành byte**, rồi byte gzip được **đóng khung theo chunked** trên HTTP/1.1. Đoạn trên chưa gồm phần chunk body; một response hoàn chỉnh cần body chunked hợp lệ. Bên nhận phải loại bỏ framing của chunk, giải nén gzip rồi mới parse JSON.

`Transfer-Encoding` là cơ chế của HTTP/1.1, không được copy nguyên `Transfer-Encoding: chunked` sang HTTP/2/3; hai giao thức đó dùng DATA frame/stream để vận chuyển content.

## 4. Content-Language: ngôn ngữ dự kiến của biểu diễn

`Content-Language` mô tả **natural language(s) của đối tượng mà biểu diễn hướng tới**. Nó thường dùng **language tag** theo BCP 47, chẳng hạn:

~~~http
Content-Language: vi
Content-Language: vi-VN
Content-Language: en-US
Content-Language: fr, en
~~~

Một giá trị gồm nhiều language tag có thể chỉ rằng biểu diễn hướng tới nhiều nhóm người đọc. **Đừng mặc định** mỗi tag tương ứng một bản dịch riêng biệt đang nằm trong cùng body, cũng đừng cho rằng có một tag thì body không thể chứa câu ở ngôn ngữ khác.

### 4.1. Mã ngôn ngữ và mã vùng không phải charset

| Giá trị | Cách đọc |
|---|---|
| `vi` | Tiếng Việt nói chung |
| `vi-VN` | Nhãn tiếng Việt với vùng Việt Nam |
| `en` | Tiếng Anh nói chung |
| `en-GB` | Nhãn tiếng Anh vùng Vương quốc Anh |
| `fr-CA` | Nhãn tiếng Pháp vùng Canada |

Language tag không phải định dạng byte. Một response có `Content-Language: vi-VN` vẫn có thể dùng `Content-Type: text/html; charset=utf-8`; và byte nội dung vẫn có thể được gzip nén nếu có `Content-Encoding: gzip`.

Không đoán content language từ host `.vn`, địa chỉ IP người dùng, timezone hay charset; server có thể trả nội dung quốc tế, đa ngữ hoặc theo cấu hình tài khoản.

### 4.2. Nếu không có Content-Language?

Sự **vắng mặt** của `Content-Language` không có nghĩa chắc chắn nội dung bằng tiếng Anh. Nó có thể cho thấy tác giả chưa chỉ ra ngôn ngữ đích, hoặc nội dung được thiết kế không gắn với một nhóm ngôn ngữ cụ thể.

Đừng tự động tạo `Content-Language: en` chỉ vì client không gửi `Accept-Language`. Ngôn ngữ **server chọn** và ngôn ngữ **client mong muốn** là hai khái niệm khác nhau.

### 4.3. Content-Language khác lang trong HTML

~~~http
Content-Type: text/html; charset=utf-8
Content-Language: vi
~~~

~~~html
<!doctype html>
<html lang="vi">
  <body><p>Xin chào!</p></body>
</html>
~~~

Header `Content-Language` mô tả đối tượng/ngôn ngữ dự kiến của **toàn bộ biểu diễn**. Thuộc tính `lang` ở HTML giúp mô tả ngôn ngữ của **nội dung trong cây tài liệu**, có thể chi tiết tới từng phần tử như `<span lang="en">Hello</span>`. Hai cơ chế bổ sung cho nhau, nhưng không nên xem header là công cụ thay thế hoàn toàn các annotation bên trong tài liệu.

Đối với API JSON, trường `Content-Language` có thể mô tả một biểu diễn thông điệp bằng tiếng Việt, nhưng **không tự động chuyển tên key** hay dịch mọi string của JSON. Hợp đồng API mới xác định key/schema và các trường dữ liệu địa phương hóa.

## 5. Bốn khái niệm thường bị nhầm

| Khái niệm | Ví dụ | Câu hỏi |
|---|---|---|
| **Media type** | `application/json` | Dữ liệu là định dạng gì? |
| **Charset** | `utf-8` | Byte văn bản được chuyển thành ký tự ra sao? |
| **Content coding** | `gzip` | Biểu diễn đã qua bước mã hóa/nén nào? |
| **Natural language** | `vi` | Biểu diễn hướng tới ngôn ngữ/người đọc nào? |

Chúng là các lớp khác nhau. Một body có ký tự `à`:

~~~http
Content-Type: text/plain; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
~~~

được gửi đi dưới dạng **byte gzip**, không thể nhìn một đoạn byte rồi đếm ký tự UTF-8 trực tiếp. Sau khi giải nén mới giải mã UTF-8 thành text; từ metadata ngôn ngữ, ứng dụng biết biểu diễn được viết cho người đọc tiếng Việt.

Nếu ứng dụng đảo ngược trình tự (`UTF-8 decode` trước `gzip decode`) hoặc dùng `Content-Language` để chọn bảng mã, dễ xuất hiện lỗi ký tự, lỗi parser hoặc thông điệp không đọc được.

## 6. Liên hệ với Accept, Accept-Encoding và Accept-Language

Ba field `Content-*` mô tả **biểu diễn thực tế**. Ba field `Accept*` trong request thường diễn đạt **ưu tiên hoặc khả năng client chấp nhận đối với response**.

| Request: mong muốn của client | Response: mô tả server đã chọn |
|---|---|
| `Accept: application/json, text/html;q=0.5` | `Content-Type: application/json` |
| `Accept-Encoding: gzip, br;q=0.8` | `Content-Encoding: gzip` |
| `Accept-Language: vi, en;q=0.6` | `Content-Language: vi` |

Trong các `Accept*`, `q` thường là **quality value** từ 0 đến 1; `0` chỉ một lựa chọn không được chấp nhận trong phạm vi quy tắc của trường. Server xét loại biểu diễn có sẵn, quy tắc thương lượng và ưu tiên client để lựa chọn. Không có bảo đảm máy chủ sẽ luôn chọn đúng lựa chọn đầu tiên.

### 6.1. Một vòng content negotiation

Client gửi:

~~~http
GET /guides/7 HTTP/1.1
Host: docs.example
Accept: text/html, application/json;q=0.6
Accept-Encoding: br, gzip;q=0.8
Accept-Language: vi, en;q=0.5

~~~

Giả sử server có HTML tiếng Việt và có thể nén bằng Brotli, nó chọn:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Encoding: br
Content-Language: vi
Vary: Accept, Accept-Encoding, Accept-Language
Cache-Control: public, max-age=120
~~~

Đây là **phần status và header**; response hoàn chỉnh còn cần cơ chế xác định ranh giới và byte Brotli. `Vary` cho cache biết lựa chọn biểu diễn đã phụ thuộc các request field `Accept`, `Accept-Encoding` và `Accept-Language`.

Quan hệ được diễn giải như sau:

1. Client **chấp nhận** HTML hoặc JSON, với HTML được ưu tiên trong ví dụ.
2. Client **chấp nhận** Brotli hoặc gzip, với Brotli có mức ưu tiên cao hơn.
3. Client **ưu tiên** tiếng Việt, chấp nhận tiếng Anh ở mức thấp hơn.
4. Server **chọn** HTML tiếng Việt và content coding Brotli.
5. Cache không được dùng lại bản tiếng Việt nén Brotli cho một request không phù hợp mà bỏ qua các điều kiện `Vary`.

### 6.2. Nếu server không có lựa chọn đáp ứng?

Giả sử:

~~~http
GET /reports/7 HTTP/1.1
Host: api.example
Accept: application/xml

~~~

Nếu server chỉ có biểu diễn JSON và không sẵn sàng cung cấp XML, nó **có thể** trả `406 Not Acceptable` theo ngữ nghĩa negotiation. Không nên khẳng định rằng server luôn bắt buộc trả `406`: HTTP cho phép một số lựa chọn khác tùy ngữ cảnh và khả năng xử lý.

Ngược lại, client **gửi lên** một media type hoặc content coding server không hỗ trợ:

~~~http
POST /reports HTTP/1.1
Host: api.example
Content-Type: application/x-example
Content-Length: 3

abc
~~~

Server có thể từ chối bằng `415 Unsupported Media Type`. Đây là lỗi **định dạng/coding của request content**, khác với `406` là không tìm được biểu diễn **response** chấp nhận được.

Nếu request khai báo `application/json` nhưng body là JSON sai cú pháp, lỗi thông dụng có thể là `400 Bad Request` hoặc lỗi validation tương ứng, chứ không mặc nhiên là `415` — vì media type có thể được hỗ trợ dù nội dung bên trong không hợp lệ.

### 6.3. `Accept-Encoding` khác `Content-Encoding` của request

~~~http
POST /events HTTP/1.1
Host: api.example
Accept-Encoding: gzip
Content-Type: application/json
Content-Encoding: br
~~~

Đây chỉ là **phần header minh họa**, chưa bao gồm framing/body.

`Accept-Encoding: gzip` nói client muốn nhận **gzip response**. `Content-Encoding: br` nói **request content đã được mã hóa Brotli**. Chúng có thể khác nhau vì mô tả **hai chiều và hai loại quyết định**. Server vẫn phải hỗ trợ giải mã Brotli request nếu muốn xử lý body đó.

## 7. Cache, Vary và validator khi có nhiều biến thể

Content negotiation ảnh hưởng trực tiếp tới cache. Ví dụ origin có:

- HTML tiếng Việt và HTML tiếng Anh.
- Mỗi ngôn ngữ có bản không nén, gzip và Brotli.
- Cùng đường dẫn `/manual` nhưng các biến thể khác metadata và byte.

Một response có thể là:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Encoding, Accept-Language
ETag: "manual-vi-gzip-v3"
Cache-Control: public, max-age=600
~~~

Nếu response được tạo khác nhau theo `Accept-Encoding` và `Accept-Language`, cache cần xét các request field này khi tái sử dụng response. `Vary` phải phản ánh **đúng những trường request thực sự ảnh hưởng lựa chọn**; nếu `Accept` cũng ảnh hưởng media type, nên khai báo nó khi phù hợp.

### 7.1. ETag của các biến thể nén

Giả sử một biểu diễn JSON được gửi ở hai hình thức:

~~~text
Biến thể A: Content-Encoding: gzip
Biến thể B: không có Content-Encoding
~~~

Byte dữ liệu biểu diễn của hai biến thể **khác nhau**. Khi dùng **strong entity tag**, origin phải bảo đảm cùng strong ETag không nhận diện hai representation data khác nhau như vậy. Một triển khai có thể dùng strong ETag riêng cho gzip và không nén, hoặc dùng validator yếu khi phù hợp với ngữ nghĩa của nó.

Điều này quan trọng cho cache và range request: không được giả định hai biến thể có cùng byte hoặc cùng `Content-Length` chỉ vì sau giải nén cho ra text giống nhau.

### 7.2. `304 Not Modified` không gửi lại body

Client có thể gửi:

~~~http
GET /manual HTTP/1.1
Host: docs.example
Accept-Encoding: gzip
Accept-Language: vi
If-None-Match: "manual-vi-gzip-v3"

~~~

Nếu điều kiện `If-None-Match` phù hợp theo ngữ nghĩa `GET`, server có thể trả:

~~~http
HTTP/1.1 304 Not Modified
ETag: "manual-vi-gzip-v3"
Cache-Control: public, max-age=600
Vary: Accept-Encoding, Accept-Language

~~~

`304` **không chứa response content** dù có các field metadata cho cache và validator. Cache có thể cập nhật metadata cho biểu diễn đã lưu theo chuẩn, chứ không phải cố giải nén một body mới từ response `304`.

Tương tự, response của `HEAD` không mang response body, và `204 No Content` không mang content. Chỉ vì nhìn thấy `Content-Type` trong một số response không có body không được kết luận byte đã được gửi; cần xét **method, status và quy tắc HTTP**.

### 7.3. `Content-Language` không thay `Vary`

Nếu server trả `Content-Language: vi`, điều đó mô tả **biểu diễn đã chọn**. Nó **không tự động cho cache biết** rằng response khác nhau theo request `Accept-Language`. Muốn cache phân biệt request dựa trên field ảnh hưởng lựa chọn, hãy khai báo `Vary` phù hợp.

Ngược lại, nếu hệ thống luôn phục vụ một biểu diễn độc lập với `Accept-Language`, không nhất thiết phải đặt `Vary: Accept-Language` chỉ vì response có `Content-Language: vi`. `Vary` phản ánh **cơ chế lựa chọn biến thể**, không đơn thuần liệt kê metadata response.

## 8. Content-Length và số byte sau nén

`Content-Length` mô tả số byte content trong những ngữ cảnh HTTP cho phép. Khi `Content-Encoding` được áp dụng, cần phân biệt:

~~~text
Nội dung UTF-8 ban đầu: 1200 byte
      └─ áp dụng gzip
Byte gzip thực gửi: 430 byte (số giả định)
~~~

Nếu một HTTP/1.1 response gửi 430 byte gzip và dùng `Content-Length` để xác định độ dài, giá trị phù hợp là **430**, không phải 1200:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Encoding: gzip
Content-Length: 430
~~~

Các con số chỉ minh họa một phép nén giả định; không thể biết kích thước gzip thực của một chuỗi chỉ bằng cách nhìn media type.

Nếu HTTP/1.1 truyền bằng `Transfer-Encoding: chunked`, `Content-Length` không được dùng đồng thời để quyết định framing như một lựa chọn ngang hàng. HTTP/2/3 dùng stream framing, nhưng `Content-Length` (nếu có) vẫn phải phù hợp với số byte content theo quy tắc của giao thức.

**Không nhầm kích thước với độ dài ký tự:** `Chào` có 4 ký tự nhưng là 5 byte UTF-8; nếu tiếp tục gzip thì số byte thực gửi lại thay đổi. Không được tự cộng kích thước header, chunk marker hoặc CRLF của framing vào `Content-Length`.

## 9. Lỗi bảo mật và độ bền liên quan bộ ba field

### 9.1. Media type sai dẫn đến nội dung bị diễn giải nguy hiểm

Nếu ứng dụng cho người dùng tải một tệp text không tin cậy nhưng trả `Content-Type: text/html`, browser có thể xử lý nội dung dưới dạng HTML thay vì text; tùy bối cảnh, việc này có thể gây rủi ro injection/XSS. Phải chọn media type đúng và escape/sanitize output theo cách nó được sử dụng.

Đừng chỉ thêm `X-Content-Type-Options: nosniff` rồi bỏ qua việc quản lý content không tin cậy. Một endpoint tải xuống có thể cần `Content-Disposition: attachment`, kiểm soát kiểu tệp, giới hạn quyền truy cập và chính sách CSP phù hợp.

### 9.2. Giải nén an toàn

Byte gzip/Brotli có thể nhỏ nhưng sau giải nén trở nên rất lớn. Server hoặc client xử lý content từ nguồn không tin cậy cần áp dụng:

- Giới hạn kích thước byte nén, kích thước **sau giải nén** và tỷ lệ nở hợp lý theo nghiệp vụ.
- Giới hạn thời gian/tài nguyên CPU, bộ nhớ và các tầng nén lồng nhau.
- Kiểm tra coding hỗ trợ, thứ tự coding và lỗi CRC/định dạng khi áp dụng.
- Không parse JSON/XML trước khi có dữ liệu đã giải mã đúng.

Sai khác `Content-Encoding` và byte thực có thể gây lỗi `incorrect header check`, `unsupported content encoding` hoặc thông điệp bị cắt/tràn kích thước. Đây là lỗi **xử lý biểu diễn**, dù người dùng có thể mô tả đơn giản là “request bị lỗi”.

### 9.3. Nén và dữ liệu nhạy cảm

Trong một số kiểu phản hồi, việc nén chung **bí mật và dữ liệu do kẻ tấn công kiểm soát** có thể tạo kênh rò rỉ thông tin dựa trên kích thước. Không cần tắt gzip cho tất cả website một cách máy móc, nhưng các luồng phản hồi có token/bí mật nhạy cảm và dữ liệu có thể điều khiển cần được đánh giá nguy cơ compression side channel theo bối cảnh.

### 9.4. Language tag không phải chính sách phân quyền

`Content-Language: vi` không chứng minh người nhận là người Việt, không xác thực vùng địa lý và không tạo quyền đọc tài nguyên. Đừng dùng language tag làm bằng chứng pháp lý hoặc làm quy tắc kiểm soát truy cập duy nhất; nó là **metadata của biểu diễn**.

## 10. Ví dụ Java: tạo byte JSON UTF-8, gzip rồi giải mã

Để thấy rõ ba lớp khác nhau mà không phụ thuộc server thật, ví dụ Java 11+ dưới đây tự tạo JSON UTF-8, nén gzip, rồi mô phỏng header của response. Sau đó chương trình giải nén và decode UTF-8:

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.net.http.HttpHeaders;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;

public class RepresentationMetadataDemo {
    public static void main(String[] args) throws IOException {
        // 1) Dữ liệu logic: JSON có ký tự tiếng Việt, mã hóa UTF-8.
        String json = "{\"message\":\"Xin chào\"}";
        byte[] original = json.getBytes(StandardCharsets.UTF_8);

        // 2) Content-Encoding: gzip biến original thành byte nén.
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip = new GZIPOutputStream(buffer)) {
            gzip.write(original);
        }
        byte[] transmittedContent = buffer.toByteArray();

        // 3) Metadata đi kèm biểu diễn, không phải nội dung JSON tự thân.
        HttpHeaders responseHeaders = HttpHeaders.of(
            Map.of(
                "Content-Type", List.of("application/json"),
                "Content-Encoding", List.of("gzip"),
                "Content-Language", List.of("vi"),
                "Content-Length",
                    List.of(Integer.toString(transmittedContent.length))
            ),
            (name, value) -> true
        );

        // 4) Tên header tra cứu không phân biệt hoa/thường.
        String mediaType = responseHeaders
            .firstValue("content-type").orElseThrow();
        String coding = responseHeaders
            .firstValue("CONTENT-ENCODING").orElse("");
        String language = responseHeaders
            .firstValue("content-language").orElse("(unspecified)");

        // 5) Gỡ Content-Encoding trước khi diễn giải JSON text.
        if (!coding.equalsIgnoreCase("gzip")) {
            throw new IllegalStateException("Ví dụ chỉ hỗ trợ gzip");
        }
        byte[] decoded;
        try (GZIPInputStream in = new GZIPInputStream(
                new ByteArrayInputStream(transmittedContent))) {
            decoded = in.readAllBytes();
        }

        String receivedJson = new String(decoded, StandardCharsets.UTF_8);
        System.out.println("Media type: " + mediaType);
        System.out.println("Language: " + language);
        System.out.println("Byte gốc: " + original.length);
        System.out.println("Byte gzip: " + transmittedContent.length);
        System.out.println(receivedJson);
    }
}
~~~

Điểm cần nhận thấy:

1. `application/json` cho biết cách đọc dữ liệu **sau khi giải mã content coding**.
2. `gzip` cho biết phải giải nén byte đã truyền; con số `Content-Length` được lấy từ **byte gzip thực tế**, không đoán trước.
3. `vi` mô tả ngôn ngữ biểu diễn; nó **không** tham gia phép giải nén hay UTF-8 decode.
4. Chương trình giả lập `HttpHeaders`, **không gửi HTTP request**. Khi dùng `HttpClient` thật, cần đọc hợp đồng của thư viện và tránh giải nén lần hai nếu một tầng đã tự giải mã content.
5. Ví dụ chỉ chấp nhận gzip và dùng `readAllBytes()` cho dữ liệu nhỏ đáng tin. Với byte không tin cậy, phải **giới hạn dung lượng sau giải nén**, không nạp không giới hạn vào RAM.

### 10.1. Khi gọi API thật bằng HttpClient

Một request có thể dùng:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example/guides/7"))
    .header("Accept", "application/json")
    .header("Accept-Encoding", "gzip")
    .header("Accept-Language", "vi, en;q=0.5")
    .GET()
    .build();
~~~

Đây là đoạn minh họa cách **tạo request**; không thực thi kết nối mạng. Khi nhận `HttpResponse<byte[]>`, cần kiểm tra status, header của response, coding được hỗ trợ và body thực. Việc một client library có tự giải nén hay không cần được xác định theo API/phiên bản và cấu hình; đừng giả định tất cả HTTP client đều có hành vi giống nhau.

## 11. Cách debug theo triệu chứng

| Triệu chứng | Những field cần kiểm tra | Nguyên nhân có thể có | Hướng xử lý |
|---|---|---|---|
| JSON parser báo ký tự lạ ngay byte đầu | `Content-Type`, `Content-Encoding` | Body thực là gzip hoặc HTML error, chưa decode/đọc sai kiểu | Kiểm tra status, decompress đúng, sau đó parse đúng media type |
| Chữ tiếng Việt thành ký tự lỗi | `Content-Type` với `charset`, byte đã giải nén | Charset sai, decode quá sớm hoặc dữ liệu gốc lỗi | Xác định coding trước, rồi dùng charset theo media type |
| Browser tải xuống thay vì render | `Content-Type`, `Content-Disposition` | Media type hoặc chính sách tải xuống khác kỳ vọng | Kiểm tra hai field và chính sách browser |
| Response ghi `gzip` nhưng không giải nén được | `Content-Encoding`, byte body | Body không thực sự là gzip hoặc đã bị giải nén/biến đổi ở proxy | So sánh header với byte tại từng hop; sửa trung gian |
| API trả `415` | Request `Content-Type`, `Content-Encoding` | Endpoint không hỗ trợ media type hoặc coding của body | Gửi định dạng được chấp nhận hoặc cập nhật khả năng server |
| API trả `406` | Request `Accept`/`Accept-Encoding`/`Accept-Language` | Không có response chấp nhận được theo lựa chọn/khả năng hiện có | Kiểm tra negotiation và các biến thể |
| Nội dung tiếng Anh dù đã gửi `Accept-Language: vi` | Request `Accept-Language`; response `Content-Language` | Server không có bản Việt hoặc quy tắc chọn biến thể khác | Kiểm tra tài nguyên, thuật toán matching và `Vary` |
| Cache trả bản ngôn ngữ hoặc coding sai | `Vary`, `Content-Language`, `Content-Encoding` | Cache key không xét request field ảnh hưởng lựa chọn | Cấu hình cache và `Vary` đúng theo negotiation |
| `Content-Length` không khớp sau khi nén | `Content-Length`, `Content-Encoding`, framing | Đã dùng kích thước chưa nén hoặc proxy thay body mà không cập nhật metadata | Đo byte thực và xử lý framing đúng phiên bản |
| `304`/`HEAD` “không có JSON” | Method/status, `ETag`, `Content-Type` | Đây là response không mang content | Không cố đọc body; dùng metadata theo HTTP |

Quy trình phân tích đề xuất:

1. **Đọc method, URL, status code trước.** Xác định body có được phép có mặt hay không.
2. **Xác định byte content thực nhận** theo giao thức HTTP/1.1, HTTP/2 hoặc HTTP/3; không trộn framing với representation data.
3. **Kiểm tra `Content-Encoding`** và giải mã các coding theo thứ tự ngược.
4. **Kiểm tra `Content-Type`**, media type, tham số/charset; parse body theo định dạng đã biết và kiểm tra schema.
5. **Đối chiếu `Content-Language` với request `Accept-Language`** nếu nghiệp vụ phụ thuộc ngôn ngữ.
6. **Kiểm tra `Vary`, cache và proxy** nếu cùng URL cho kết quả khác nhau giữa người dùng, trình duyệt hoặc các lần gọi.
7. **Không tin header một cách mù quáng**: xác thực byte, giới hạn tài nguyên giải nén và không suy quyền truy cập từ language tag.

## 12. Bài tập tình huống có lời giải

### Bài A — JSON hay gzip?

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
~~~

**Câu hỏi:** Byte content đầu tiên chắc chắn phải là dấu `{` hay `[` không?

**Lời giải:** Không. Byte content là dữ liệu gzip. Client phải giải nén gzip rồi mới parse nội dung JSON theo `Content-Type`. Hai trường mô tả hai lớp khác nhau.

### Bài B — Tiếng Việt và UTF-8

~~~http
Content-Type: text/plain; charset=utf-8
Content-Language: vi
~~~

**Câu hỏi:** Trường nào quyết định giải mã byte thành ký tự, trường nào nói đến ngôn ngữ?

**Lời giải:** `charset=utf-8` trong `Content-Type` liên quan cách giải mã ký tự. `Content-Language: vi` mô tả ngôn ngữ biểu diễn. Không thay thế hai giá trị này cho nhau.

### Bài C — Cùng đường dẫn, hai lựa chọn ngôn ngữ

~~~http
GET /help HTTP/1.1
Host: docs.example
Accept-Language: vi

~~~

Server trả:

~~~http
HTTP/1.1 200 OK
Content-Language: vi
Vary: Accept-Language
~~~

**Câu hỏi:** Vì sao `Vary` cần thiết nếu server chọn bản khác cho request `Accept-Language: en`?

**Lời giải:** Cache cần biết rằng lựa chọn response phụ thuộc request `Accept-Language`. `Content-Language` chỉ mô tả bản đã chọn; tự nó không thiết lập điều kiện so khớp cache.

### Bài D — Hai content codings

~~~http
Content-Encoding: gzip, br
~~~

**Câu hỏi:** Byte nhận được phải giải mã bằng gzip hay Brotli trước?

**Lời giải:** **Brotli trước, gzip sau**. Danh sách ghi thứ tự áp dụng, nên giải mã phải đi ngược từ lớp ngoài cùng vào trong.

### Bài E — Tính Content-Length

Client gửi body text `Chào` bằng UTF-8, không có byte xuống dòng hoặc content coding khác.

**Câu hỏi:** `Content-Length` bằng 4 hay 5?

**Lời giải:** **5 byte**. `Chào` có 4 ký tự, riêng `à` chiếm 2 byte trong UTF-8. HTTP đếm byte content chứ không đếm số ký tự hiển thị.

### Bài F — `415` khác `406`

**Tình huống 1:** Client `POST` body với `Content-Type: application/x-unknown` nhưng server chỉ chấp nhận JSON.

**Tình huống 2:** Client `GET` với `Accept: application/xml` nhưng server chỉ có JSON và không cung cấp biểu diễn XML.

**Lời giải:** Tình huống 1 có thể dẫn tới **`415 Unsupported Media Type`** do request content không được hỗ trợ. Tình huống 2 có thể dẫn tới **`406 Not Acceptable`** do không chọn được response theo negotiation. Không lẫn loại body client **gửi** với loại response client **muốn nhận**.

### Bài G — Nhìn thấy metadata trong `304`

~~~http
HTTP/1.1 304 Not Modified
ETag: "manual-vi-gzip-v3"
Vary: Accept-Encoding, Accept-Language

~~~

**Câu hỏi:** Có thể đọc một body gzip mới từ response này không?

**Lời giải:** Không. `304` không mang content. Nó cho phép xác nhận/cập nhật metadata của một biểu diễn được lưu trong cache theo chuẩn, không gửi lại gzip bytes.

### Bài H — Content-Type có charset nhưng là JSON

~~~http
Content-Type: application/json; charset=iso-8859-1
~~~

**Câu hỏi:** Client có nên mặc định đọc JSON bằng Latin-1 theo chuỗi này không?

**Lời giải:** Không. JSON trao đổi giữa các hệ thống dùng UTF-8 theo RFC 8259; media type `application/json` không định nghĩa tham số charset có hiệu lực như vậy. Parser cần tuân thủ đặc tả JSON, đồng thời xử lý tín hiệu không phù hợp theo chính sách ứng dụng.

## 13. Các nguyên tắc ghi nhớ

| Câu hỏi | Trường trả lời | Không nên nhầm với |
|---|---|---|
| “Nội dung là HTML, JSON hay PDF?” | `Content-Type` | `Accept` — loại client muốn nhận |
| “Byte content đã được gzip/Brotli hóa?” | `Content-Encoding` | `Accept-Encoding` — coding client chấp nhận |
| “Biểu diễn dành cho người đọc tiếng Việt?” | `Content-Language` | `Accept-Language` — ngôn ngữ client ưu tiên |
| “Text được giải mã bằng bảng mã nào?” | Tham số `charset` của media type (khi được định nghĩa) | `Content-Language` |
| “Body HTTP/1.1 dài bao nhiêu byte?” | `Content-Length` hoặc quy tắc message framing áp dụng | Số ký tự hoặc kích thước trước nén |
| “Response có đổi theo Accept* không?” | `Vary` nêu các request field ảnh hưởng lựa chọn | Chỉ nhìn `Content-*` của một biến thể |
| “Chunked có phải gzip không?” | **Không**: `Transfer-Encoding` khác `Content-Encoding` | Nhầm framing và content coding |

**Công thức tư duy:** Để đọc body đúng, xác định **method/status → byte content/framing → Content-Encoding → Content-Type/charset → ứng dụng xử lý dữ liệu**; song song, dùng **Content-Language** để hiểu ngôn ngữ của biểu diễn và **Accept*/Vary** để hiểu tại sao server chọn biến thể ấy.

## 14. Tài liệu chuẩn để tra cứu

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): representation metadata, content, media type, content coding, language, content negotiation, status code và validator.
- [RFC 9110 — Content-Type, mục 8.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.3), [Content-Encoding, mục 8.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.4), [Content-Language, mục 8.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.5).
- [RFC 9110 — Accept, mục 12.5.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.1), [Accept-Encoding, mục 12.5.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.3), [Accept-Language, mục 12.5.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.4).
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): message framing, `Content-Length` và `Transfer-Encoding`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html), [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): field block và stream framing thay cho chunked.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Vary`, cache key, validators và freshness.
- [RFC 8259 — JSON Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html): UTF-8 của JSON trao đổi giữa các hệ thống và định nghĩa media type.
- [RFC 5646 — Tags for Identifying Languages](https://www.rfc-editor.org/rfc/rfc5646.html): cú pháp và cách dùng language tag (BCP 47).
- [IANA Media Types Registry](https://www.iana.org/assignments/media-types/media-types.xhtml) và [IANA HTTP Content Coding Registry](https://www.iana.org/assignments/http-parameters/http-parameters.xhtml): tra cứu đăng ký type/subtype và content coding.
