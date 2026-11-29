# Accept và các trường biểu thị khả năng tiếp nhận

Trong một hành trình HTTP request–response, client thường **không cần nhận mọi định dạng hoặc mọi cách mã hóa** mà server có thể tạo. Một ứng dụng gọi API có thể muốn JSON, trình duyệt có thể ưu tiên HTML, client có thể giải nén gzip nhưng không hỗ trợ một content coding khác, hoặc người dùng ưu tiên nội dung tiếng Việt. **Content negotiation (thương lượng nội dung)** cho phép bên nhận biểu đạt khả năng và ưu tiên đó bằng các trường HTTP, nổi bật là `Accept`, `Accept-Encoding` và `Accept-Language`.

Bài này thuộc chương **Trường HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, phục vụ mục tiêu hiểu URL, method, status code, header, body, phiên bản giao thức, kết nối và các tình huống cache, redirect, negotiation, lỗi truyền tải. Câu hỏi trọng tâm là: **client nói có thể tiếp nhận điều gì, server thực tế gửi điều gì, và làm sao để cả hai phía không hiểu sai?**

Sau bài học, bạn có thể:

- Phân biệt **khả năng/ưu tiên nhận response** với **metadata của content đã gửi**.
- Đọc media range, wildcard, tham số và trọng số `q` trong `Accept`.
- Phân tích `Accept-Encoding`, kể cả `identity`, `*` và trường hợp không có header.
- Hiểu `Accept-Language`, language range và các giới hạn của việc chọn ngôn ngữ.
- Nhận diện `Accept-Charset` và lý do không nên gửi danh sách charset chi tiết theo thói quen cũ.
- Phân biệt các trường có tên “Accept” khác với thương lượng content, ví dụ `Accept-Ranges` và `TE`.
- Liên hệ negotiation với `Content-Type`, `Content-Encoding`, `Content-Language`, `Vary`, `406`, `415`, cache và proxy.

## 1. Sơ đồ tư duy: đề nghị từ client và lựa chọn của server

Ví dụ một request:

~~~http
GET /guides/42 HTTP/1.1
Host: docs.example
Accept: text/html, application/json;q=0.7
Accept-Encoding: br, gzip;q=0.8
Accept-Language: vi, en;q=0.5

~~~

Client đang nói:

1. “Tôi ưu tiên **HTML**, nhưng cũng nhận **JSON** với mức ưu tiên thấp hơn.”
2. “Tôi có thể nhận content mã hóa **Brotli** hoặc **gzip** với trọng số tương ứng.”
3. “Tôi ưu tiên bản **tiếng Việt**, có thể nhận **tiếng Anh** với trọng số thấp hơn.”

Server có thể chọn một response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Encoding: br
Content-Language: vi
Vary: Accept, Accept-Encoding, Accept-Language
Cache-Control: public, max-age=120
~~~

Đây là **phần status và header** của response, chưa có body Brotli hoặc cách xác định ranh giới dữ liệu. `Content-Type`, `Content-Encoding` và `Content-Language` mô tả **biểu diễn server đã chọn**; `Accept*` mô tả **khả năng hoặc ưu tiên mà client khai báo**. `Vary` cho cache biết những request field nào đã ảnh hưởng đến lựa chọn response.

| Client đề nghị bằng request field | Server mô tả kết quả bằng response field | Ý nghĩa |
|---|---|---|
| `Accept` | `Content-Type` | Media type muốn nhận ↔ media type đã gửi |
| `Accept-Encoding` | `Content-Encoding` | Content coding chấp nhận ↔ coding đã áp dụng |
| `Accept-Language` | `Content-Language` | Language range ưu tiên ↔ ngôn ngữ của biểu diễn |
| `Accept-Charset` (ít dùng) | Charset theo định nghĩa media type/`Content-Type` | Charset client có thể xử lý ↔ quy tắc mã ký tự của content |

Các cặp này **không phải phép ánh xạ 1–1 bắt buộc**. Server có thể không hỗ trợ tất cả lựa chọn; có thể chọn một phương án ít ưu tiên hơn hoặc ứng xử theo chính sách của ứng dụng và ngữ nghĩa HTTP. `Accept-Language` không làm một server không có bản tiếng Việt tự sinh ra bản dịch.

## 2. `Accept`: client có thể nhận media type nào?

`Accept` là request field cho biết **các media type của response mà client chấp nhận hoặc ưu tiên**, thường dùng trong **proactive content negotiation**: server lựa chọn trước một biểu diễn dựa trên thông tin từ request.

Ví dụ:

~~~http
Accept: application/json
Accept: text/html, application/json;q=0.6
Accept: image/avif, image/webp, image/*;q=0.8, */*;q=0.5
~~~

Những dòng trên minh họa **ba trường hợp giá trị độc lập**, không phải khuyến nghị client gửi cả ba dòng cùng lúc. Khi một request thật có nhiều dòng `Accept`, trường đó cho phép danh sách và phải được kết hợp/xử lý theo định nghĩa của nó, giữ thứ tự giá trị.

### 2.1. Media range và wildcard

| Giá trị trong `Accept` | Nghĩa |
|---|---|
| `application/json` | Chấp nhận media type JSON |
| `text/html` | Chấp nhận HTML |
| `text/*` | Chấp nhận mọi subtype của type `text` theo quy tắc media range |
| `image/*` | Chấp nhận các media type thuộc nhóm `image` |
| `*/*` | Chấp nhận mọi media type, trừ những loại bị điều chỉnh bởi điều kiện/ưu tiên cụ thể |
| `application/problem+json` | Chấp nhận media type Problem Details JSON; không đồng nghĩa mọi schema JSON |

**Wildcard là cú pháp media range**, không phải dấu sao được đặt tùy ý vào giữa tên. Ví dụ `application/*` là một media range wildcard, còn một chuỗi chế tác như `application/j*son` không phải cú pháp wildcard hợp lệ của `Accept`.

Nếu `Accept` **không xuất hiện**, ngữ nghĩa HTTP giả định client có thể chấp nhận mọi media type. Nhưng một thư viện hoặc ứng dụng cụ thể vẫn có thể chỉ biết parse vài định dạng — vì vậy client nên khai báo rõ khi cần một hợp đồng response nhất định. Nếu `Accept` xuất hiện nhưng không có biểu diễn nào phù hợp, server có các lựa chọn theo chuẩn, trong đó có trả `406 Not Acceptable`.

### 2.2. `q`: trọng số chất lượng, không phải xác suất

~~~http
Accept: application/json;q=1.0, text/html;q=0.5, application/xml;q=0
~~~

`q` (*quality value*) là giá trị từ **0 đến 1**, tối đa **ba chữ số thập phân** theo cú pháp HTTP. Khi không có `q`, mặc định trọng số là **1**. Trong ví dụ:

- `application/json;q=1.0`: JSON được chấp nhận với mức chất lượng cao nhất.
- `text/html;q=0.5`: HTML được chấp nhận nhưng ít ưu tiên hơn.
- `application/xml;q=0`: XML bị đánh dấu không chấp nhận trong phạm vi quy tắc `Accept`.

Không diễn giải `q=0.5` là “50% request sẽ nhận HTML”. Nó biểu diễn **mức ưu tiên tương đối**, không phải xác suất bốc thăm. Cũng không phải cứ có `q=1` là server bắt buộc phải có biểu diễn đó.

Cú pháp hợp lệ thường gặp: `q=0`, `q=0.2`, `q=0.875`, `q=1`, `q=1.000`. Các giá trị như `q=1.2` hay `q=0.1234` không hợp lệ theo giới hạn chuẩn. Việc làm tròn hoặc từ chối là trách nhiệm parser theo cách nó tuân thủ ngữ pháp; ứng dụng không nên tự bỏ qua lỗi.

### 2.3. Độ cụ thể của media range và ưu tiên

Xét:

~~~http
Accept: text/*;q=0.3, text/html;q=0.7, text/html;level=1, */*;q=0.5
~~~

Các media range cụ thể hơn có thể quyết định trọng số hiệu lực của một biểu diễn:

| Biểu diễn dự kiến | Media range phù hợp cụ thể nhất trong ví dụ | Trọng số minh họa |
|---|---|---|
| `text/html;level=1` | `text/html;level=1` | 1 (mặc định) |
| `text/html` | `text/html;q=0.7` | 0.7 |
| `text/plain` | `text/*;q=0.3` | 0.3 |
| `image/jpeg` | `*/*;q=0.5` | 0.5 |

Bảng thể hiện **cách gán quality theo media range phù hợp nhất** theo ví dụ trong HTTP Semantics; nó không phải thuật toán duy nhất quyết định response. Server có thể cân nhắc khả năng tạo nội dung, chính sách ứng dụng, độ ưu tiên của tài nguyên và các yếu tố khác. Độ cụ thể của media range, trọng số và tham số đều có ý nghĩa: **không chọn chỉ bằng cách tìm q lớn nhất ở bất kỳ mục nào trong chuỗi**.

### 2.4. Tham số của media type không phải lúc nào cũng là `q`

~~~http
Accept: text/html;level=1;q=0.8, application/json
~~~

Ở đây `level=1` thuộc **tham số media type** (trong ngữ cảnh media type/định nghĩa tương ứng), còn `q=0.8` thể hiện trọng số của lựa chọn đó. Parser cần hiểu dấu chấm phẩy, dấu ngoặc kép và cú pháp tham số để tách được thành phần đúng; không thể dùng quy tắc `split(";")` tùy tiện cho mọi giá trị.

Việc ghi media type `APPLICATION/JSON` so với `application/json` không làm thay đổi danh tính media type; tên media type không phân biệt chữ hoa–thường. Nhưng các giá trị tham số có thể có ngữ nghĩa riêng và không được hạ lowercase vô điều kiện.

### 2.5. `Accept` không mô tả request body

Đây là một trong những lỗi quan trọng nhất:

~~~http
POST /convert HTTP/1.1
Host: api.example
Content-Type: text/csv; charset=utf-8
Accept: application/json
Content-Length: 7

id,name
~~~

Ví dụ giả định body là chính xác **7 byte ASCII** `id,name`, không bao gồm một ký tự xuống dòng ở cuối; nếu body thực có CRLF hoặc LF thì phải tính thêm byte tương ứng.

- `Content-Type: text/csv`: client **đang gửi CSV**.
- `Accept: application/json`: client **muốn nhận JSON response**.

Hai media type khác nhau hoàn toàn hợp lệ. Nếu server từ chối CSV trong request, đó là vấn đề **kiểu request content** (có thể trả `415`), không phải vấn đề client mong nhận JSON (`406` liên quan lựa chọn response).

## 3. `Accept-Encoding`: client giải mã được content coding nào?

`Accept-Encoding` là request field nói client có thể chấp nhận **content coding** nào khi nhận response:

~~~http
Accept-Encoding: gzip, br;q=0.8
~~~

Các content coding tiêu biểu:

| Coding | Ý nghĩa | Liên hệ với response |
|---|---|---|
| `gzip` | Định dạng gzip | Server có thể gửi `Content-Encoding: gzip` |
| `br` | Brotli | Server có thể gửi `Content-Encoding: br` |
| `deflate` | Content coding DEFLATE theo HTTP | Không đồng nhất với gzip |
| `zstd` | Zstandard | Server chỉ dùng khi có khả năng/điều kiện phù hợp |
| `identity` | Không áp dụng content coding | Response thường **không gửi** `Content-Encoding` |
| `*` | Các content coding không được liệt kê trực tiếp | Trọng số wildcard theo quy tắc trường |

Các tên coding được nhận diện theo quy tắc case-insensitive của token; tuy nhiên, dữ liệu gzip/Brotli thực tế là byte nhị phân, không được biến đổi chữ hoa–chữ thường.

### 3.1. Không có, có nhưng rỗng, và có danh sách

Đây là ba trường hợp cần phân biệt:

| Trường hợp | Ý nghĩa cơ bản |
|---|---|
| Không gửi `Accept-Encoding` | Theo HTTP, **mọi content coding được coi là chấp nhận được** ở cấp negotiation; server vẫn cần cân nhắc tương thích thực tế |
| `Accept-Encoding:` với giá trị rỗng | Client không muốn content coding nào; biểu diễn không mã hóa là lựa chọn phù hợp |
| `Accept-Encoding: gzip, br` | Client nêu gzip và Brotli; `identity` vẫn có thể được chấp nhận theo quy tắc mặc định |

Trường hợp **không có header** không đồng nghĩa với “server bắt buộc nén” hay “client chắc chắn có codec mọi định dạng”: đó là quy tắc giao thức để xử lý sự vắng mặt của ràng buộc. Khi client thực tế chỉ hỗ trợ gzip, nó nên khai báo đúng khả năng của mình.

### 3.2. `identity` và các cách từ chối nén

Theo quy tắc `Accept-Encoding`, biểu diễn **không áp dụng content coding** được chấp nhận theo mặc định, trừ khi bị loại trừ một cách rõ ràng:

~~~http
Accept-Encoding: gzip
~~~

Trong ví dụ, client có thể nhận gzip; điều đó **không có nghĩa** response nhất thiết phải gzip. Một response không có `Content-Encoding` vẫn có thể phù hợp nhờ `identity`.

Ngược lại:

~~~http
Accept-Encoding: gzip;q=0, identity;q=0, *;q=0
~~~

Client đánh dấu gzip, dạng không nén và các coding khác là không chấp nhận, nên server rất khó chọn biểu diễn phù hợp (trong hoàn cảnh thông thường, `406` có thể là kết quả).

Một ví dụ khác:

~~~http
Accept-Encoding: gzip;q=1, identity;q=0, *;q=0
~~~

Client chỉ chấp nhận gzip theo các giới hạn được khai báo. Đừng suy “không thấy `identity` thì identity bị cấm” nếu không có ràng buộc `q=0` phù hợp.

### 3.3. `Accept-Encoding` khác `Content-Encoding`

~~~http
GET /data HTTP/1.1
Host: api.example
Accept-Encoding: gzip, br

~~~

Server chọn:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
~~~

`Accept-Encoding` là **khả năng của client**, `Content-Encoding` là **coding đã áp dụng lên biểu diễn response**. Nếu server chọn gzip, byte body thực phải là dữ liệu gzip hợp lệ. Client giải nén gzip trước khi parse JSON.

Ngoài ra, `Content-Encoding` **cũng có thể xuất hiện trong request** khi client gửi body đã mã hóa. `Accept-Encoding: gzip` không chứng minh server cũng chấp nhận **gzip request body**. Server có thể từ chối content coding không hỗ trợ bằng `415 Unsupported Media Type`.

### 3.4. Nhiều coding trong Content-Encoding

Nếu response thực sự mang:

~~~http
Content-Type: application/json
Content-Encoding: gzip, br
~~~

thì content coding được **áp dụng theo thứ tự** gzip rồi br; bên nhận phải giải mã **br trước, gzip sau**. Danh sách trong `Accept-Encoding` không có nghĩa là server phải áp dụng tất cả coding được chấp nhận; nó chỉ cung cấp **những lựa chọn được chấp nhận** cho thương lượng.

### 3.5. Nén không làm `Content-Length` bằng số byte sau giải nén

Nếu JSON gốc dài 1.000 byte, gzip tạo ra 370 byte (số giả định), và response HTTP/1.1 có `Content-Length` hợp lệ cho content đã gửi, giá trị phải tương ứng **370 byte** thực truyền dưới dạng content, không phải 1.000.

`Content-Length` đếm byte của content trong ngữ cảnh message framing. Nó không trực tiếp trả lời câu hỏi client hỗ trợ codec nào; cũng không chứa tên mã hóa hoặc ngôn ngữ.

## 4. `Accept-Language`: client ưu tiên ngôn ngữ gì?

`Accept-Language` cho biết **language ranges** mà client ưu tiên khi nhận representation:

~~~http
Accept-Language: vi-VN, vi;q=0.9, en;q=0.7
~~~

Trong ví dụ, client ưu tiên tiếng Việt theo nhãn `vi-VN`, sau đó các biến thể tiếng Việt theo `vi`, và cuối cùng tiếng Anh. Các nhãn sử dụng quy tắc **language tags** BCP 47 và matching tương ứng với language ranges của HTTP.

| Language range | Cách hiểu cơ bản |
|---|---|
| `vi` | Tiếng Việt |
| `vi-VN` | Tiếng Việt với nhãn vùng Việt Nam |
| `en` | Tiếng Anh |
| `en-GB` | Tiếng Anh vùng Vương quốc Anh |
| `fr-CA` | Tiếng Pháp vùng Canada |
| `*` | Các ngôn ngữ không được chỉ ra cụ thể, theo thuật toán matching |

`q` có ý nghĩa trọng số tương tự `Accept`, nhưng phần tử của danh sách là **language range**, không phải media range.

### 4.1. Không đồng nhất ngôn ngữ với quốc tịch hoặc vị trí

`Accept-Language: vi` không chứng minh người gọi là công dân Việt Nam, đang ở Việt Nam hoặc muốn giao diện vĩnh viễn ở tiếng Việt. Giá trị này có thể đến từ cài đặt trình duyệt, hệ điều hành, cấu hình app, người dùng hoặc request tự tạo.

Server nên cân nhắc cài đặt tài khoản, lựa chọn ngôn ngữ rõ ràng của người dùng và các bản dịch có sẵn. Không dùng `Accept-Language` như authentication/authorization hoặc bằng chứng một thực thể thuộc quốc gia cụ thể.

### 4.2. Language range khác Content-Language

Request:

~~~http
GET /help HTTP/1.1
Host: docs.example
Accept-Language: vi, en;q=0.5

~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language
~~~

`Accept-Language` nêu **ưu tiên client**, còn `Content-Language` mô tả **ngôn ngữ của biểu diễn server chọn**. Việc server trả nội dung tiếng Anh dù client ưu tiên tiếng Việt có thể hợp lệ khi không có bản tiếng Việt hoặc chính sách chọn biến thể khác; nó không tự chứng minh lỗi giao thức/truyền tải.

### 4.3. Matching ngôn ngữ không đơn giản là so sánh chuỗi

Server có thể hỗ trợ `vi`, `vi-VN`, `en` và `en-US`, còn client gửi `vi-VN`. Việc server chọn đúng tag hay fallback sang `vi` phụ thuộc thuật toán **language matching** và nguồn biểu diễn thực tế, không chỉ `String.equals()`.

BCP 47 xác định cú pháp tag; RFC 4647 định nghĩa các cơ chế matching, ví dụ **Basic Filtering** hoặc **Lookup**. Các thuật toán không hoàn toàn giống nhau; không mặc định `vi-VN` là một “ngôn ngữ mới” tách biệt tiếng Việt, cũng không tự bỏ mọi subtags để so sánh sơ sài.

### 4.4. Quyền riêng tư

Danh sách rất chi tiết các language ranges và trọng số có thể góp phần vào việc **fingerprinting** trình duyệt khi kết hợp các tín hiệu khác. Browser có thể rút gọn hoặc không gửi danh sách chi tiết; người dùng cũng có thể không muốn tiết lộ ngôn ngữ ưu tiên trên mỗi request.

Vì vậy, không ép khách hàng gửi thông tin cá nhân không cần thiết. Nếu server có lựa chọn ngôn ngữ trong tài khoản hoặc URL, hãy thiết kế cơ chế đó minh bạch, cân nhắc cache key và chính sách bảo vệ dữ liệu.

## 5. `Accept-Charset`: khả năng charset và vì sao ngày nay ít dùng

`Accept-Charset` từng được dùng để nêu **character encodings** client chấp nhận:

~~~http
Accept-Charset: utf-8
~~~

Nó khác với:

- `Accept`: media type như `text/html`, `application/json`.
- `Accept-Encoding`: content coding như gzip/Brotli.
- `Accept-Language`: ngôn ngữ như tiếng Việt hoặc tiếng Anh.
- Tham số `charset` của `Content-Type`: mô tả character encoding của content đã chọn khi media type định nghĩa tham số đó.

Tuy nhiên, trong HTTP hiện đại, `Accept-Charset` **không phải trường mà client web nên tự thêm theo thói quen**. RFC 9110 khuyến nghị user agent **SHOULD NOT gửi `Accept-Charset`** vì danh sách charset hỗ trợ chi tiết góp phần nhận diện client (fingerprinting), và phần lớn trao đổi web hiện đại dùng UTF-8.

Nếu không có `Accept-Charset`, không được suy rằng client “không chấp nhận UTF-8”. Với JSON truyền giữa các hệ thống, RFC 8259 quy định UTF-8; `application/json` không định nghĩa tham số charset làm thay đổi quy tắc mã hóa JSON. Hãy tuân thủ đặc tả từng media type thay vì tự sinh danh sách charset cho mọi request.

### 5.1. Charset và language không cùng tầng

Một response có:

~~~http
Content-Type: text/plain; charset=utf-8
Content-Language: vi
~~~

`utf-8` là quy tắc biến byte thành ký tự, còn `vi` là ngôn ngữ của biểu diễn. Dù đều xuất hiện trong nội dung có chữ viết, chúng xử lý **hai vấn đề độc lập**. Không có cơ chế “dịch tiếng Việt” chỉ bằng cách đổi `charset`.

## 6. Những trường khác dễ nhầm với Accept

Không phải header nào có chữ `Accept` hoặc `Allow` cũng là request field thương lượng media type.

| Field | Bên thường gửi | Điều nó nói | Khác gì `Accept`? |
|---|---|---|---|
| `Accept` | Client request | Media type response chấp nhận | Trường trọng tâm về media type |
| `Accept-Encoding` | Client request | Content coding response chấp nhận | Nói về nén/coding, không phải media type |
| `Accept-Language` | Client request | Language ranges được ưu tiên | Nói về ngôn ngữ, không phải encoding byte |
| `Accept-Charset` | Client request (ít dùng) | Character encodings chấp nhận | Không nên gửi thường quy trong user agent hiện đại |
| `TE` | Client request trong bối cảnh kết nối | Transfer coding/trailer được chấp nhận theo quy tắc giao thức | **Không phải** content coding của representation |
| `Accept-Ranges` | Server response | Server hỗ trợ loại range request nào, ví dụ `bytes` | Là tín hiệu **khả năng của server** đối với request phạm vi |
| `Allow` | Server response | Các HTTP method được hỗ trợ cho resource trong ngữ cảnh tương ứng | Không liên quan danh sách media type |
| `Accept-Patch` | Server response khi được hỗ trợ | Các media type của patch document mà resource có thể xử lý | Khả năng nhận **request PATCH**, không phải kiểu response ưu tiên |
| `Access-Control-Allow-Headers` | Server response trong ngữ cảnh CORS | Những request header được phép dùng trong CORS theo quy tắc | Cơ chế chính sách CORS, không phải content negotiation |

### 6.1. `TE` không phải `Accept-Encoding`

~~~http
TE: trailers
Accept-Encoding: gzip
~~~

`TE: trailers` nói client chấp nhận sử dụng trailer theo ngữ nghĩa `TE`; `Accept-Encoding: gzip` nói client có thể nhận content mã hóa gzip. Chúng **không thay thế nhau**.

Trong HTTP/1.1, `TE` có phạm vi theo kết nối và phải được xử lý cùng `Connection` theo yêu cầu của giao thức. HTTP/2 và HTTP/3 cấm các field connection-specific của HTTP/1.1; ngoại lệ giới hạn cho `TE` là request chỉ mang giá trị `trailers`. Không copy `TE` tùy tiện qua proxy đổi phiên bản.

### 6.2. `Accept-Ranges` và `Range`

Response:

~~~http
HTTP/1.1 200 OK
Accept-Ranges: bytes
Content-Type: application/pdf
~~~

`Accept-Ranges: bytes` gợi ý server hỗ trợ range requests theo đơn vị byte. Client sau đó có thể gửi:

~~~http
GET /book.pdf HTTP/1.1
Host: files.example
Range: bytes=0-99

~~~

Nếu server chấp nhận và trả phần được yêu cầu, response có thể là `206 Partial Content` và `Content-Range`. **`Accept-Ranges` là khả năng server hỗ trợ**, không phải khai báo client chấp nhận `application/pdf`. Một client vẫn có thể gửi `Range` dù chưa nhìn thấy `Accept-Ranges`, và server có quyền xử lý theo quy tắc range requests.

### 6.3. `Accept-Patch` nói về input của PATCH

Với một resource có hỗ trợ `PATCH`, server có thể công bố:

~~~http
Accept-Patch: application/json-patch+json, application/merge-patch+json
~~~

Đây là thông tin về **loại patch document server nhận** khi client dùng PATCH, không phải ngôn ngữ hay media type của response. Nó bổ sung cho `Allow` và hợp đồng API; không coi nó như `Accept` ở request.

## 7. Mã lỗi 406 và 415: không tìm được response hay không đọc được request?

Hai status liên quan đàm phán kiểu dữ liệu nhưng ở hai phía khác nhau.

### 7.1. `406 Not Acceptable`: vấn đề chọn response

Client yêu cầu:

~~~http
GET /reports/7 HTTP/1.1
Host: api.example
Accept: application/xml

~~~

Nếu server chỉ có JSON, không cung cấp XML và quyết định tôn trọng ràng buộc trong `Accept`, nó có thể trả:

~~~http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json
~~~

Đây là đoạn status/headers minh họa, chưa có body. `406` nói server **không có biểu diễn được chọn đáp ứng điều kiện negotiation** theo quyết định của nó. HTTP cũng cho phép origin trong một số ngữ cảnh **không dùng 406**, mà phản hồi theo cách không bị ràng buộc bởi negotiation; không coi “không match → luôn bắt buộc 406” là quy tắc cứng tuyệt đối.

Đối với API, nên thiết kế tài liệu hợp đồng để client hiểu rõ media type được hỗ trợ thay vì thử nghiệm mù.

### 7.2. `415 Unsupported Media Type`: vấn đề request content

Client gửi một kiểu body server không hỗ trợ:

~~~http
POST /reports HTTP/1.1
Host: api.example
Content-Type: application/x-private-binary
Content-Length: 3

abc
~~~

Server có thể từ chối bằng:

~~~http
HTTP/1.1 415 Unsupported Media Type
Content-Length: 0

~~~

`415` liên quan **request content** (media type hoặc content coding không hỗ trợ). Nó khác `406`, vốn xuất hiện khi không chọn được **response representation** phù hợp với sở thích/khả năng client. `415` cũng không tự chứng minh body có cú pháp sai: media type có thể hợp lệ nhưng server không hỗ trợ.

### 7.3. Khi status không giống bạn dự đoán

| Triệu chứng | Kiểm tra đầu tiên |
|---|---|
| `406` khi gọi GET | Request `Accept`/`Accept-Encoding`/`Accept-Language` và các biến thể server thực có |
| `415` khi gọi POST/PATCH | Request `Content-Type` và `Content-Encoding`, khả năng parser/coding của endpoint |
| `400` với request JSON | Body có đúng cú pháp JSON/schema không? Media type có thể được hỗ trợ nhưng payload sai |
| `200` nhưng Content-Type không như mong muốn | Server có lựa chọn khác theo negotiation? Có đang bỏ qua `Accept`? Client có nên kiểm tra contract? |
| `200` với `Content-Encoding: gzip` nhưng body lỗi | Có nhận đủ byte, giải nén đúng, trung gian có thay body/header không? |
| `304` khi gửi `If-None-Match` | Response không mang content; cache/validator đang được xác nhận |

**Content negotiation không phải authorization**. `Accept: application/json` không cấp quyền đọc API; server vẫn kiểm tra `Authorization`, cookie và chính sách truy cập riêng.

## 8. `Vary`: làm sao để cache giữ đúng các biến thể?

Giả sử cùng URL `/manual` có:

- HTML tiếng Việt nén gzip.
- HTML tiếng Việt không nén.
- HTML tiếng Anh nén gzip.
- HTML tiếng Anh không nén.

Client A:

~~~http
GET /manual HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

Client B:

~~~http
GET /manual HTTP/1.1
Host: docs.example
Accept-Language: en
Accept-Encoding: identity

~~~

Nếu server thực sự chọn biến thể dựa vào hai field request, response nên chỉ ra:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=300
~~~

Đây là phần header minh họa. Cache đọc `Vary` để xét **giá trị request field** liên quan trước khi tái sử dụng response. Cache không nên lấy bản tiếng Việt gzip và trả nguyên cho client B không nhận gzip hoặc cần bản tiếng Anh.

### 8.1. Phân biệt `Vary` và `Content-Language`

`Content-Language: vi` mô tả **biểu diễn đã được gửi**; `Vary: Accept-Language` nói rằng **request field này ảnh hưởng cách chọn biểu diễn**. Cả hai không tương đương.

Nếu origin luôn gửi một bản tiếng Việt độc lập với giá trị `Accept-Language`, chỉ riêng việc có `Content-Language: vi` **không buộc** nó phải đặt `Vary: Accept-Language`. Ngược lại, nếu media type thay đổi do `Accept`, nên đưa `Accept` vào `Vary` khi cần để cache lựa chọn đúng.

### 8.2. Trọng số q và hiệu quả cache

Hai request:

~~~http
Accept-Language: vi, en;q=0.8
Accept-Language: vi, en;q=0.7
~~~

có giá trị request header khác nhau, dù server có thể trả cùng một bản tiếng Việt. Một cache phải tuân thủ quy tắc so khớp `Vary` và các cơ chế chuẩn hóa được phép; không được tự biến mọi danh sách thành chuỗi viết thường/bỏ q để tăng hit rate mà chưa xét ngữ nghĩa field.

Khi một website đưa quá nhiều thông tin chi tiết vào các `Accept*`, khả năng cache reuse cũng có thể giảm do số biến thể. Thiết kế negotiation nên cân bằng khả năng tương thích, hiệu quả cache và quyền riêng tư.

### 8.3. Entity tag của các biến thể mã hóa

`Content-Encoding: gzip` làm **representation data** khác byte của bản không nén. Nếu dùng strong `ETag`, origin phải đảm bảo hai biểu diễn có byte khác nhau không bị coi là cùng một strong validator. Có thể dùng strong ETag riêng cho từng dạng nén hoặc validator yếu khi phù hợp với định nghĩa của nó.

Client có thể gửi `If-None-Match` để kiểm tra lại bản đã lưu; nếu điều kiện đúng với `GET`, server có thể trả `304 Not Modified` **không mang response body**. Đọc metadata của cache và validator cùng request `Accept*` để tránh dùng nhầm biến thể.

## 9. Quy trình negotiation ở server: không chỉ so chuỗi

Khi ứng dụng có nhiều biểu diễn, một quy trình hợp lý:

1. **Xác định tài nguyên và quyền truy cập** từ method, URL, authentication và business rules. Không nhầm `Accept` với quyền sử dụng tài nguyên.
2. **Liệt kê các biến thể thực tế có thể cung cấp**, ví dụ JSON/HTML, tiếng Việt/Anh, nén/không nén.
3. **Phân tích request `Accept*` đúng ngữ pháp**: media range, language range, content coding, `q`, wildcard, giá trị mặc định.
4. **Loại hoặc hạ mức các lựa chọn không chấp nhận được** theo từng trường; giữ ngữ nghĩa đặc biệt của `identity` và trường hợp header không có.
5. **Chọn biểu diễn** theo các giới hạn của giao thức cùng chính sách nghiệp vụ, chi phí tạo response và khả năng server.
6. **Tạo content thực tế** và các metadata chính xác: `Content-Type`, `Content-Language`, `Content-Encoding` nếu áp dụng.
7. **Thiết lập `Vary` khi phù hợp** để cache biết những request field nào ảnh hưởng lựa chọn; bổ sung cache policy/validator theo thực tế.
8. **Đóng khung body đúng phiên bản HTTP**, kiểm tra độ dài content sau coding và không kết hợp sai `Content-Length` với framing HTTP/1.1.

### 9.1. Ví dụ thuật toán mức khái niệm

~~~text
Input:
  availableVariants = [
    { mediaType: "application/json", language: "vi", encoding: "identity" },
    { mediaType: "text/html", language: "vi", encoding: "gzip" },
    { mediaType: "text/html", language: "en", encoding: "gzip" }
  ]
  Accept: text/html, application/json;q=0.5
  Accept-Language: vi, en;q=0.5
  Accept-Encoding: gzip, identity;q=0.6

Evaluate:
  - Parse từng field; xác định quality áp dụng cho mỗi biến thể.
  - Loại biến thể có quality = 0 theo ràng buộc tương ứng.
  - So sánh các biến thể còn lại theo chính sách lựa chọn.
  - Chọn HTML tiếng Việt + gzip nếu chính sách ưu tiên đúng ví dụ.

Output fields (minh họa):
  Content-Type: text/html; charset=utf-8
  Content-Language: vi
  Content-Encoding: gzip
  Vary: Accept, Accept-Language, Accept-Encoding
~~~

Đây **không** phải thuật toán chấm điểm bắt buộc của HTTP. Tiêu chuẩn quy định cú pháp và ngữ nghĩa, còn server có không gian chọn phương án trong phạm vi đó. Vì vậy, không nên xây một hàm chỉ nhân `q` của các field rồi coi đó là thuật toán negotiation duy nhất áp dụng cho mọi hệ thống.

## 10. Java: tạo request nêu rõ khả năng tiếp nhận

Ví dụ Java 11+ dùng `HttpRequest` để tạo request với các `Accept*` và `HttpHeaders` mô phỏng response. **Không thực hiện cuộc gọi mạng**; mục đích là phân biệt yêu cầu của client với kết quả mô tả bởi server.

~~~java
import java.net.URI;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.util.List;
import java.util.Map;

public class AcceptNegotiationDemo {
    public static void main(String[] args) {
        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://docs.example/guides/42"))
            .header("Accept", "text/html, application/json;q=0.7")
            .header("Accept-Encoding", "gzip, br;q=0.8")
            .header("Accept-Language", "vi, en;q=0.5")
            .GET()
            .build();

        // Header của request: khả năng/ưu tiên client khai báo.
        System.out.println(request.headers()
            .firstValue("accept").orElse("(not set)"));
        System.out.println(request.headers()
            .firstValue("ACCEPT-ENCODING").orElse("(not set)"));
        System.out.println(request.headers()
            .firstValue("Accept-Language").orElse("(not set)"));

        // Header giả lập của response: biểu diễn server đã chọn.
        HttpHeaders response = HttpHeaders.of(
            Map.of(
                "Content-Type", List.of("text/html; charset=utf-8"),
                "Content-Encoding", List.of("gzip"),
                "Content-Language", List.of("vi"),
                "Vary", List.of("Accept, Accept-Encoding, Accept-Language")
            ),
            (name, value) -> true
        );

        String type = response.firstValue("content-type").orElseThrow();
        String coding = response.firstValue("CONTENT-ENCODING").orElse("");
        String language = response.firstValue("content-language").orElse("");
        String vary = response.firstValue("vary").orElse("");

        System.out.println("Media type: " + type);
        System.out.println("Coding: " + coding);
        System.out.println("Language: " + language);
        System.out.println("Vary: " + vary);
    }
}
~~~

Điểm quan trọng:

- Phương thức tra cứu tên field của `HttpHeaders` không phân biệt chữ hoa–chữ thường.
- `Accept: text/html, application/json;q=0.7` **không** mô tả request body; request `GET` này không gửi content.
- Một response chọn HTML/gzip/tiếng Việt là **giả định để minh họa**, không phải kết quả được chương trình tự thương lượng với server.
- Khi dùng `HttpClient.send` thật, cần biết thư viện có tự giải nén response hay không, kiểm tra status và content bytes; đừng giải nén hai lần hoặc tin `Content-Type` mà bỏ qua byte thực.
- Đoạn code không có parser `Accept` tổng quát. Nếu cần chọn biến thể tại server, dùng parser tuân thủ RFC (bao gồm dấu ngoặc kép, danh sách, trọng số, wildcard) thay vì tách chuỗi thủ công theo dấu phẩy.

### 10.1. Vì sao không dùng `String.split(",")` để parse mọi Accept?

Trong HTTP, một dấu phẩy có thể là dấu phân cách danh sách, nhưng cũng có thể xuất hiện **bên trong một tham số được đặt trong dấu ngoặc kép**. Với các field khác, dấu phẩy thuộc cú pháp ngày HTTP hoặc dữ liệu opaque. Tách mọi field value bằng dấu phẩy rồi trim là một cách viết parser dễ sai.

Tương tự, tên media type hoặc content coding có các quy tắc case-insensitive riêng; không hạ lowercase **toàn bộ giá trị**, vì tham số và dữ liệu opaque ở vài ngữ cảnh có thể phân biệt chữ hoa–chữ thường.

## 11. Các lỗi thực tế khi client–server bất đồng về khả năng nhận

| Triệu chứng | Khả năng xảy ra | Hướng chẩn đoán và xử lý |
|---|---|---|
| Client JSON nhận HTML rồi parse lỗi | Server không tôn trọng hoặc không hỗ trợ `Accept: application/json`; response là trang lỗi HTML | Đọc status, `Content-Type` và body, kiểm tra hợp đồng endpoint |
| `406 Not Acceptable` khi yêu cầu XML | Server không có biến thể XML hoặc chính sách không chấp nhận lựa chọn | Kiểm tra `Accept`, biểu diễn có sẵn và negotiation |
| `415 Unsupported Media Type` khi POST | Request `Content-Type`/`Content-Encoding` không được server hỗ trợ | Đổi định dạng request content hoặc cập nhật server |
| Byte body trông như rác thay vì JSON | Response `Content-Encoding: gzip` nhưng client chưa giải nén | Phân biệt content coding với media type, xử lý giải mã |
| Browser nhận lỗi `ERR_CONTENT_DECODING_FAILED` | Proxy bỏ/sửa `Content-Encoding` hoặc byte nén sai | So sánh header/body ở mỗi hop, tránh nén/giải nén hai lần |
| Gửi `Accept-Encoding: gzip` nhưng response không nén | `identity` vẫn có thể chấp nhận; server chọn không nén | Không mặc định gzip là bắt buộc; đọc response metadata |
| Bản tiếng Anh xuất hiện dù client ưu tiên `vi` | Server thiếu bản dịch, matching hoặc chính sách khác | Kiểm tra `Accept-Language`, `Content-Language`, nguồn biến thể |
| Cache trả HTML gzip cho client không hỗ trợ gzip | `Vary: Accept-Encoding` thiếu hoặc cache xử lý sai | Kiểm tra cache key và request field được dùng chọn biến thể |
| Cache trả sai ngôn ngữ | `Vary: Accept-Language` thiếu hoặc proxy chuẩn hóa sai | Xác định cơ chế chọn language và cấu hình `Vary` |
| Client bị nhận diện/fingerprint quá chi tiết | Gửi `Accept-Charset` và nhiều language ranges không cần thiết | Giảm header không cần thiết, chỉ khai báo khả năng cần thiết |
| Chọn biểu diễn chỉ dựa trên `User-Agent` | Giá trị tự khai báo, không phản ánh chính xác codec/media types | Ưu tiên `Accept*` hoặc cơ chế khai báo capability rõ ràng |

Một quy trình debug:

1. **Xác định URL, method và status** trước khi kết luận body có tồn tại hay không (`HEAD`, `204`, `304` có quy tắc riêng).
2. **Ghi nhận request `Accept*`** nguyên vẹn, nhưng tránh log credentials (`Authorization`, `Cookie`).
3. **Đọc response `Content-*`**, `Vary` và cache metadata; ghi chú response đi qua CDN/proxy nào.
4. **Kiểm tra byte content theo phiên bản HTTP**, giải mã `Content-Encoding` rồi mới parse theo `Content-Type`.
5. **Đánh giá lựa chọn ngôn ngữ**, thuật toán matching và chính sách fallback, không chỉ so sánh hai chuỗi tag.
6. **Thử lại với yêu cầu tối giản** (`Accept: application/json` và một codec được hỗ trợ), rồi bổ sung từng điều kiện để phân lập nguồn lỗi.

## 12. Những hiểu nhầm cần loại bỏ

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “`Accept` là kiểu dữ liệu tôi đang gửi lên server” | `Accept` nói response client mong nhận; `Content-Type` mô tả content đang gửi |
| “Client gửi `Accept-Encoding: gzip` thì server bắt buộc gzip” | `identity` vẫn có thể hợp lệ; server lựa chọn coding phù hợp |
| “Không có `Accept-Encoding` nghĩa là chỉ nhận identity” | Theo quy tắc HTTP, vắng header có ý nghĩa khác với một header rỗng |
| “`q=0.5` nghĩa là server trả kiểu này 50% số lần” | Đây là trọng số preference, không phải xác suất |
| “Mọi mục `Accept` đều có trọng số hiệu lực bằng q ngay cạnh media type gần nhất trong chuỗi” | Cần xét **media range phù hợp cụ thể nhất**, tham số và ngữ pháp |
| “`Accept-Language: vi` chứng minh người dùng ở Việt Nam” | Đó là thông tin ưu tiên tự khai báo, không xác thực quốc tịch/vị trí |
| “`Accept-Charset` là header luôn cần cho UTF-8” | RFC 9110 khuyến nghị user agent không thường xuyên gửi do privacy |
| “`TE: trailers` tương đương `Accept-Encoding: gzip`” | `TE` nói về transfer/trailer; `Accept-Encoding` nói về content coding |
| “`Accept-Ranges` là client yêu cầu JSON/HTML” | Đó là server công bố hỗ trợ range requests |
| “`Content-Language` tự động tạo cache key theo `Accept-Language`” | Phải xét `Vary` và các trường request ảnh hưởng lựa chọn |
| “`406` và `415` cùng có nghĩa body response sai định dạng” | `406`: không chọn được response phù hợp; `415`: request content không được hỗ trợ |

## 13. Bài tập có lời giải

### Bài A — `Accept` so với `Content-Type`

~~~http
POST /imports HTTP/1.1
Host: api.example
Content-Type: text/csv
Accept: application/json
Content-Length: 3

a,b
~~~

**Hỏi:** Client gửi kiểu nào và muốn nhận kiểu nào?

**Lời giải:** Client gửi **CSV** (3 byte ASCII `a,b`, không tính newline) và muốn server trả **JSON**. Hai field ở hai hướng ngữ nghĩa khác nhau; không có xung đột.

### Bài B — q và wildcard

~~~http
Accept: application/json;q=0.9, text/*;q=0.5, text/html;q=0
~~~

**Hỏi:** HTML có được chấp nhận nhờ `text/*;q=0.5` không?

**Lời giải:** **Không** theo ví dụ này: `text/html;q=0` cụ thể hơn `text/*` và có quality bằng 0, nên HTML bị loại. `text/plain` có thể được chấp nhận ở mức 0.5; JSON ở mức 0.9. Không lấy trọng số cao của wildcard để ghi đè lựa chọn cụ thể bị cấm.

### Bài C — gzip có bắt buộc không?

~~~http
Accept-Encoding: gzip
~~~

**Hỏi:** Response không có `Content-Encoding` có thể phù hợp không?

**Lời giải:** Có. Theo quy tắc `identity`, content không mã hóa vẫn có thể chấp nhận nếu không bị loại trừ rõ ràng. Header trên chỉ nói client có thể chấp nhận gzip, không ép server phải nén.

### Bài D — Thiếu Accept-Encoding

Client không gửi `Accept-Encoding` và server trả `Content-Encoding: br`.

**Hỏi:** Có thể kết luận server vi phạm HTTP chỉ vì thiếu header yêu cầu không?

**Lời giải:** Không. Ngữ nghĩa HTTP khi `Accept-Encoding` vắng mặt không cấm mọi content coding. Dù vậy, khả năng giải mã thực tế của client và tính tương thích vẫn cần được cân nhắc. Client có thể gửi ràng buộc cụ thể nếu chỉ hỗ trợ một số codec.

### Bài E — Trả sai ngôn ngữ hay lỗi truyền tải?

Request:

~~~http
Accept-Language: vi, en;q=0.5
~~~

Response:

~~~http
Content-Language: en
Content-Type: text/html; charset=utf-8
~~~

**Hỏi:** Có thể kết luận lỗi network hoặc HTTP framing không?

**Lời giải:** Không. Đây là lựa chọn **ngôn ngữ biểu diễn**; server có thể thiếu bản tiếng Việt hoặc dùng chính sách khác. Kiểm tra quy tắc negotiation và nguồn nội dung, không đồng nhất với lỗi truyền byte.

### Bài F — Cache và Vary

Server chọn HTML tiếng Việt hoặc tiếng Anh tùy `Accept-Language`, nhưng chỉ trả:

~~~http
Content-Type: text/html
Content-Language: vi
Cache-Control: public, max-age=300
~~~

**Hỏi:** Thiếu thông tin quan trọng nào cho shared cache?

**Lời giải:** Nên có `Vary: Accept-Language` nếu việc chọn response thực sự phụ thuộc request field đó; nếu không cache có thể tái sử dụng bản tiếng Việt cho request tiếng Anh.

### Bài G — `406` khác `415`

**Tình huống 1:** Client GET gửi `Accept: application/xml`; server không có biểu diễn XML.

**Tình huống 2:** Client POST gửi `Content-Type: application/x-custom`; server không biết xử lý loại body này.

**Lời giải:** Tình huống 1 có thể dẫn tới **406 Not Acceptable** do negotiation cho **response**. Tình huống 2 có thể dẫn tới **415 Unsupported Media Type** do **request content**.

### Bài H — Ba field Accept* cùng xuất hiện

~~~http
GET /manual HTTP/1.1
Host: docs.example
Accept: text/html
Accept-Encoding: gzip, br
Accept-Language: vi

~~~

Server trả:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Encoding: gzip
Content-Language: vi
Vary: Accept-Encoding, Accept-Language
~~~

**Hỏi:** Response có phù hợp không? Có nhất thiết phải thêm `Accept` vào `Vary`?

**Lời giải:** Các trường cho thấy server đã chọn HTML, gzip và tiếng Việt, phù hợp với các ưu tiên được gửi. Cần thêm `Accept` vào `Vary` **nếu việc chọn media type thực tế phụ thuộc `Accept`** và response có thể được tái sử dụng từ cache; không máy móc liệt kê mọi field chỉ vì chúng xuất hiện trong request.

### Bài I — TE so với Accept-Encoding

~~~http
TE: trailers
Accept-Encoding: gzip
~~~

**Hỏi:** Field nào nói client có thể giải nén gzip?

**Lời giải:** `Accept-Encoding`. `TE: trailers` liên quan trailer/transfer theo quy tắc giao thức, không phải content coding gzip. Khi dùng HTTP/2/3, cần tuân thủ hạn chế `TE` chỉ được mang `trailers` trong request.

### Bài J — Request nén, response không nén

~~~http
POST /events HTTP/1.1
Host: api.example
Content-Type: application/json
Content-Encoding: gzip
Accept-Encoding: identity
~~~

**Hỏi:** Có mâu thuẫn không?

**Lời giải:** Không. Client gửi **request content đã gzip**, nhưng khai báo muốn nhận **response không mã hóa**. Server vẫn phải hỗ trợ đọc gzip request để xử lý; việc client không muốn response nén là một vấn đề độc lập. Đây chỉ là header minh họa, chưa có body/framing của POST.

## 14. Ghi nhớ và tài liệu tham chiếu

Hãy đọc bộ trường theo hai phía:

~~~text
CLIENT REQUEST                            SERVER RESPONSE
Accept                  ---------------> Content-Type
Accept-Encoding         ---------------> Content-Encoding (nếu áp dụng)
Accept-Language         ---------------> Content-Language (nếu được công bố)
                                      +-> Vary (khi lựa chọn phụ thuộc request fields)
                                      +-> Cache-Control / ETag (khi phù hợp)
~~~

Các mũi tên biểu diễn **mối liên hệ negotiation**, không phải cam kết một field response bắt buộc phải có cho mỗi field request. Server có thể có nhiều biến thể, một biến thể hoặc không có biến thể phù hợp; các điều kiện HTTP và chính sách ứng dụng quyết định cách phản hồi.

Quy trình ngắn khi debug:

1. Đọc **method, URL, status** và xác định chiều dữ liệu.
2. Đọc `Accept`, `Accept-Encoding`, `Accept-Language` cùng `q`, wildcard, giá trị mặc định.
3. Đọc `Content-Type`, `Content-Encoding`, `Content-Language` của response thực nhận.
4. Kiểm tra body bytes, thứ tự giải nén và parser media type.
5. Nếu có cache/proxy, kiểm tra `Vary` và validator; nếu lỗi lựa chọn, phân biệt `406` với `415`.

**Ý chính:** `Accept*` mô tả **khả năng hoặc sở thích của bên nhận**, còn `Content-*` mô tả **biểu diễn thực tế của bên gửi**. Chúng phải được hiểu cùng request/response, body, status, cache và phiên bản giao thức — không phải một bộ nhãn độc lập.

### Tham chiếu quy phạm

- [RFC 9110 — HTTP Semantics, mục 12: Content Negotiation](https://www.rfc-editor.org/rfc/rfc9110.html#section-12): proactive/reactive negotiation và vai trò của các field.
- [RFC 9110 — Accept, mục 12.5.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.1): media ranges, wildcard, q-values và độ cụ thể.
- [RFC 9110 — Accept-Charset, mục 12.5.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.2): khả năng charset và khuyến nghị về quyền riêng tư.
- [RFC 9110 — Accept-Encoding, mục 12.5.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.3): content codings, `identity` và trường hợp thiếu/rỗng.
- [RFC 9110 — Accept-Language, mục 12.5.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.4): language ranges và `q`.
- [RFC 9110 — Vary, mục 12.5.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.5), [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): lựa chọn biến thể, cache reuse và validators.
- [RFC 9110 — Content-Type, Content-Encoding, Content-Language](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.3): representation metadata (xem tiếp mục 8.4 và 8.5).
- [RFC 9110 — 406 Not Acceptable, mục 15.5.7](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.7) và [415 Unsupported Media Type, mục 15.5.16](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.16): phân biệt thương lượng response với request content không được hỗ trợ.
- [RFC 9110 — Accept-Ranges, mục 14.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-14.3) và [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html): khả năng range/PATCH của server.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html), [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html), [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): `TE` và khác biệt về kết nối/framing.
- [RFC 4647 — Matching of Language Tags](https://www.rfc-editor.org/rfc/rfc4647.html), [RFC 5646 — Language Tags](https://www.rfc-editor.org/rfc/rfc5646.html): language ranges và BCP 47.
- [RFC 8259 — JSON](https://www.rfc-editor.org/rfc/rfc8259.html): UTF-8 cho JSON trao đổi giữa các hệ thống.
