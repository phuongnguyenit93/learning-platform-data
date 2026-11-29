# Nội dung thông điệp và biểu diễn tài nguyên: hai phạm vi cần phân biệt

Khi client gọi một URL, server có thể trả JSON, HTML, hình ảnh hoặc chỉ một status code. Chúng ta thường gọi mọi dữ liệu nhận được là “nội dung của tài nguyên”, nhưng cách gọi đó **không phải lúc nào cũng đúng**. HTTP phân biệt **nội dung của một thông điệp (message content)** với **biểu diễn của một tài nguyên (resource representation)**. Hai khái niệm liên hệ chặt chẽ nhưng ở **hai phạm vi khác nhau**:

- **Message content** trả lời câu hỏi: *Thông điệp HTTP cụ thể này thực sự mang những byte dữ liệu nào, nếu có?*
- **Resource representation** trả lời câu hỏi: *Dữ liệu và metadata nào được dùng để biểu diễn một trạng thái của tài nguyên tại một thời điểm hoặc theo một lựa chọn biểu diễn?*

Chẳng hạn, `GET /books/7` nhận `200 OK` cùng JSON thường là lấy **biểu diễn của tài nguyên sách**. Ngược lại, `POST /orders` nhận `201 Created` với JSON mô tả kết quả, hoặc `404 Not Found` với HTML giải thích lỗi: các response đều có thể chứa **message content**, nhưng content đó **không nhất thiết là biểu diễn của tài nguyên đích trong request**.

Nắm sự phân biệt này giúp hiểu chính xác hành trình HTTP request–response qua URL, method, status code, header, body, các phiên bản giao thức và kết nối; đồng thời tránh nhầm lẫn khi làm cache, redirect, content negotiation hay chẩn đoán lỗi truyền tải.

## 1. Mô hình ba lớp: tài nguyên, biểu diễn, thông điệp

| Lớp khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Resource (tài nguyên)** | URL/URI dùng để xác định **thứ gì**? | Tài nguyên sách ở `https://api.example.test/books/7` |
| **Representation (biểu diễn)** | Trạng thái tài nguyên được thể hiện **bằng metadata và dữ liệu nào**? | JSON tiếng Việt, HTML tiếng Anh, bản nén gzip của một biểu diễn |
| **HTTP message (thông điệp)** | Request/response lần này **chuyển gì qua mạng và báo kết quả gì**? | `GET`, `200 OK`, header fields và các byte content thực tế |

Một URI xác định tài nguyên; nó **không bắt buộc trỏ trực tiếp tới một file bất biến**. Tài nguyên có thể thay đổi theo thời gian. Server có thể có nhiều **biểu diễn** khác nhau của cùng tài nguyên, ví dụ:

- Cùng nội dung dưới `application/json` hoặc `text/html`.
- Nội dung theo ngôn ngữ `vi` hoặc `en`.
- Cùng media type nhưng một phiên bản có `Content-Encoding: gzip`.
- Biểu diễn tại thời điểm trước đó và biểu diễn mới sau cập nhật.

Biểu diễn bao gồm **representation metadata** và **representation data**. Khi representation data được đưa vào một thông điệp HTTP, nó được truyền dưới dạng content của message đó theo những quy tắc của HTTP.

```mermaid
flowchart TD
    A["Resource: /books/7"] --> B["Các biểu diễn có thể cung cấp"]
    B --> C["JSON, tiếng Việt"]
    B --> D["HTML, tiếng Anh"]
    B --> E["JSON, mã hóa gzip"]
    C --> F["Server chọn biểu diễn phù hợp"]
    D --> F
    E --> F
    F --> G["Response: status + header fields + content nếu có"]
    G --> H["HTTP/1.1 message body hoặc HTTP/2/3 DATA"]
```

**Chú ý:** Sơ đồ mô tả lựa chọn biểu diễn của server. Nó không có nghĩa request nào cũng nhận content của tài nguyên. Status, method và điều kiện request có thể khiến server chỉ gửi metadata, một phần dữ liệu hoặc một thông điệp báo lỗi.

## 2. Message content là gì?

Theo ngữ nghĩa HTTP, content (nếu có) là **luồng byte** được mang trong thông điệp sau header section. Content có thể là dữ liệu văn bản, JSON, ảnh, file, dữ liệu đã mã hóa hoặc biểu diễn một trạng thái/lỗi nào đó. **Mục đích của content phụ thuộc ngữ cảnh của message.**

Trong HTTP/1.1, ta thường nhìn thấy:

```text
START-LINE\r\n
Field-Name: value\r\n
...\r\n
\r\n
[MESSAGE BODY nếu có]
```

Ký hiệu `\r\n` là hai byte CRLF; chúng kết thúc dòng cú pháp HTTP/1.1. **Dòng trống** phân cách header và body; nó **không tự nói có bao nhiêu byte content**. HTTP/1.1 còn có transfer coding và quy tắc message framing, nên cần phân biệt **body trên luồng** với **dữ liệu đã loại bỏ transfer coding**. HTTP/2 và HTTP/3 có frame/stream riêng chứ không tuần tự hóa bằng những dòng HTTP/1.1 này.

Một request có content và một response có content hoàn toàn có thể mang **hai loại dữ liệu khác nhau**:

```http
POST /orders HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 20

{"sku":"A1","qty":2}
```

```http
HTTP/1.1 201 Created
Location: /orders/42
Content-Type: application/json
Content-Length: 9

{"id":42}
```

Hai khối trên là **hai thông điệp độc lập** theo hai chiều giao tiếp. Request content `{"sku":"A1","qty":2}` gồm **20 byte ASCII**, là dữ liệu đầu vào cho thao tác tạo đơn. Response content `{"id":42}` gồm **9 byte ASCII**, báo kết quả để ứng dụng biết định danh đơn hàng mới. Không thể coi hai content này là cùng một “biểu diễn tài nguyên”.

### 2.1. Content được diễn giải theo method và status

| Thông điệp | Content, nếu có, thường mang ý nghĩa gì? |
| --- | --- |
| Request `POST` | Thông tin cần được tài nguyên đích xử lý theo ngữ nghĩa `POST` |
| Request `PUT` | Biểu diễn trạng thái mong muốn của tài nguyên đích |
| Request `PATCH` | Tài liệu mô tả cách sửa đổi tài nguyên, theo media type patch |
| Request `GET` | Không có ngữ nghĩa chung được tiêu chuẩn hóa cho request content |
| Response `200` cho `GET` | Biểu diễn của tài nguyên đích |
| Response `200` cho `POST` | Thông tin về trạng thái hoặc kết quả của hành động |
| Response lỗi `4xx`/`5xx` | Có thể chứa biểu diễn mô tả lỗi hoặc tình trạng xử lý, không phải tài nguyên mà client kỳ vọng |

Ví dụ, một response `404` có body `{"error":"not found"}` không khẳng định tài nguyên `/books/7` thực sự có representation là JSON lỗi. Nó là **nội dung phản hồi giải thích tình trạng của request**.

## 3. Resource representation gồm những gì?

Một representation là **thông tin phản ánh hoặc nhằm phản ánh trạng thái của một tài nguyên**. Đó không chỉ là byte JSON/HTML. Nó gồm:

1. **Representation data:** dữ liệu của biểu diễn, ví dụ byte của tài liệu JSON hoặc ảnh đã áp dụng content coding.
2. **Representation metadata:** các field mô tả cách diễn giải dữ liệu đó, như media type, ngôn ngữ hoặc content coding.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
ETag: "book-7-v3"
Content-Length: 22

{"id":7,"name":"Book"}
```

Ở đây, với một request `GET /books/7` phù hợp:

- **Resource:** tài nguyên sách được URI yêu cầu xác định.
- **Representation data:** 22 byte ASCII `{"id":7,"name":"Book"}`.
- **Representation metadata:** `Content-Type: application/json` và `Content-Language: vi` cho biết cách hiểu biểu diễn.
- **Validator:** `ETag: "book-7-v3"` giúp kiểm tra biểu diễn có thay đổi hay không. Validator là thông tin liên quan tới biểu diễn được chọn, nhưng không phải các byte JSON.
- **Message framing:** `Content-Length: 22` giúp xác định độ dài body HTTP/1.1 trong ví dụ; **không phải một field quyết định bản chất dữ liệu**.

### 3.1. Phân loại field để tránh đọc sai

| Field | Vai trò chủ yếu | Cần tránh nhầm với |
| --- | --- | --- |
| `Content-Type` | Representation metadata: media type | Kích thước byte hay lời hứa JSON luôn hợp lệ |
| `Content-Language` | Representation metadata: ngôn ngữ tự nhiên | Yêu cầu ngôn ngữ của client trong `Accept-Language` |
| `Content-Encoding` | Representation metadata: content coding được áp dụng | `Transfer-Encoding: chunked` của HTTP/1.1 |
| `Content-Location` | Representation metadata về URI tương ứng với biểu diễn được gửi | `Location` dùng cho redirect hoặc tài nguyên vừa tạo |
| `ETag` | Validator của biểu diễn được chọn | Chính representation data |
| `Last-Modified` | Validator theo thời gian | Thời gian message truyền trên mạng |
| `Content-Length` | Độ dài byte với ngữ nghĩa/framing theo từng trường hợp | Luôn luôn có body hoặc độ dài sau khi giải nén |
| `Transfer-Encoding` | Transfer coding/framing trong HTTP/1.1 | Media type hoặc content coding của biểu diễn |
| `Vary` | Cho cache biết request fields nào ảnh hưởng tới lựa chọn response | Danh sách kiểu dữ liệu response trả về |

**Hai field có tên gần nhau nhưng khác chức năng:**

```http
HTTP/1.1 303 See Other
Location: /orders/42
Content-Length: 0

```

`Location` chỉ URI tham chiếu cho một hành động liên quan tới status `303` (thường là request truy xuất tiếp theo). Nó **không tự mô tả URI của representation data đang nằm trong body**. Ngược lại, `Content-Location` mang ý nghĩa nhận diện URI ứng với biểu diễn được gửi theo ngữ nghĩa của field đó; nó **không phải chỉ thị tự động redirect**.

## 4. Quan hệ giữa request content và trạng thái tài nguyên

### 4.1. `PUT`: content thể hiện trạng thái *mong muốn*

Client gửi:

```http
PUT /books/7 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 22

{"id":7,"name":"Book"}
```

Theo ngữ nghĩa `PUT`, dữ liệu client gửi là biểu diễn trạng thái mà client muốn server tạo hoặc thay thế tại URI đích, trong các ràng buộc của tài nguyên và server. Điều đó **không có nghĩa** server bắt buộc giữ nguyên mọi byte, header hay cung cấp một response chứa lại chính content này. Server có thể kiểm tra ràng buộc, từ chối dữ liệu hoặc trả metadata phù hợp.

Nếu server trả:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

thì response **không có content**, dù request đã mang một representation data hoàn chỉnh. Không được suy ra tài nguyên sau cập nhật rỗng chỉ vì body của response là rỗng.

### 4.2. `POST`: content là đầu vào xử lý, không mặc định là trạng thái tài nguyên

Ví dụ `POST /orders` với JSON mã hàng/số lượng gửi thông tin để hệ thống tạo đơn. Nó **không nhất thiết là representation đầy đủ của tài nguyên đơn hàng vừa tạo**: server còn có thể sinh ID, trạng thái, thời điểm tạo và giá tiền. Response `201 Created` có thể có `Location` cho tài nguyên mới và response content mô tả kết quả.

Tương tự, request `POST /search` có thể gửi tiêu chí tìm kiếm; response trả danh sách kết quả. Dữ liệu tiêu chí tìm kiếm **không phải** biểu diễn của mọi tài nguyên tìm được.

### 4.3. `PATCH` không đồng nghĩa `PUT`

Một request `PATCH` thường mang **patch document** có định dạng riêng như `application/json-patch+json`: mô tả những thay đổi cần áp dụng. Đây **không phải mặc định là representation đầy đủ** của tài nguyên sau cập nhật. Phải đọc `Content-Type` và ngữ nghĩa method để hiểu các byte content.

### 4.4. `GET`: yêu cầu nhận một biểu diễn

Request:

```http
GET /books/7 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Response `200 OK` với JSON có thể là **biểu diễn hiện tại được chọn**. Nếu client gửi `Accept: text/html` và server có biến thể HTML, cùng URI có thể trả một representation data khác. Vì vậy **URL không đồng nghĩa với một chuỗi byte cố định duy nhất**.

Request content của `GET` không có ngữ nghĩa chung được HTTP chuẩn hóa. Khi phân tích `GET`, đừng mặc nhiên xem body của request là biểu diễn trạng thái của tài nguyên.

## 5. Không phải response nào cũng chuyển representation data

Phân biệt **message không mang content**, **content dài 0 byte** và **representation data rỗng ở cấp ứng dụng**:

| Tình huống | Byte response content | Ý nghĩa |
| --- | --- | --- |
| `HEAD /books/7` → `200 OK` | **Không có** | Trả metadata cho response tương ứng `GET`, không gửi representation data |
| Conditional `GET` → `304 Not Modified` | **Không có** | Không chuyển lại dữ liệu; cache có thể dùng representation đã lưu phù hợp |
| `DELETE /books/7` → `204 No Content` | **Không có** | Thao tác thành công, không có response content |
| `GET /books` → `200 OK`, `Content-Length: 0` | **0 byte** | Response cho phép content nhưng body có độ dài 0; cần xét hợp đồng API |
| `GET /books` → `200 OK`, body `[]` | **2 byte ASCII** | Một JSON array rỗng hợp lệ |
| `GET` với `Range` → `206 Partial Content` | **Một phần dữ liệu** | Server truyền một phần của representation được chọn theo quy tắc range |
| `GET /missing` → `404 Not Found` kèm JSON lỗi | Có thể có | Nội dung mô tả lỗi, không phải biểu diễn được yêu cầu ban đầu |

### 5.1. `HEAD`: representation metadata có thể có dù content vắng mặt

```http
HEAD /books/7 HTTP/1.1
Host: api.example.test

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "book-7-v3"
Content-Length: 22

```

Với response cho `HEAD`, **không đọc 22 byte JSON** sau dòng trống. `Content-Length: 22`, khi được gửi và hợp lệ, mô tả độ dài content mà response `GET` tương ứng sẽ có. Server có thể gửi representation metadata mà **không cần gửi representation data**.

### 5.2. `304`: metadata cho biểu diễn đã lưu, không phải dữ liệu mới

```http
GET /books/7 HTTP/1.1
Host: api.example.test
If-None-Match: "book-7-v3"

```

```http
HTTP/1.1 304 Not Modified
ETag: "book-7-v3"
Cache-Control: max-age=120

```

Response `304` không có content. Nó **không có nghĩa tài nguyên chứa 0 byte** và cũng không thể thay thế bằng cách parse JSON rỗng. Cache có thể dùng representation đã lưu phù hợp sau khi xử lý metadata theo quy tắc.

### 5.3. `206 Partial Content`: content của message chỉ là *một phần* representation

Giả sử representation đầy đủ của một tài nguyên có byte `HelloWorld` (10 byte ASCII). Client yêu cầu 5 byte đầu:

```http
GET /sample.txt HTTP/1.1
Host: files.example.test
Range: bytes=0-4

```

Response:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/plain
Content-Range: bytes 0-4/10
Content-Length: 5

Hello
```

Đây là **5 byte content** trong response hiện tại, nhưng **không phải toàn bộ representation data** dài 10 byte. `Content-Range` mô tả phạm vi đã trả và kích thước của representation đầy đủ. Không lấy `Content-Length: 5` để kết luận rằng tài nguyên đích chỉ dài 5 byte.

Nếu representation được áp dụng content coding (như gzip), phạm vi byte cần được hiểu theo representation data đã mã hóa tương ứng, không tùy ý tính trên chuỗi đã giải nén. Trường hợp nhiều phạm vi còn có định dạng `multipart/byteranges` với cấu trúc nội dung riêng.

### 5.4. `204` và `200` body rỗng không đồng nghĩa

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 0

```

Response `200` này có body 0 byte và **không có JSON document hợp lệ để parse**. Khác với:

```http
HTTP/1.1 204 No Content
ETag: "book-7-v4"

```

`204` quy định không có response content. Theo HTTP/1.1, **không được gửi `Content-Length` trong response `204`**, kể cả `0`. Hai response có thể giống nhau về số byte sau header nhưng khác **ngữ nghĩa status**. JSON `[]`, `{}` hoặc `null` vẫn là content **có byte**, không phải body dài 0.

## 6. Content negotiation: một tài nguyên, nhiều biểu diễn

Content negotiation là cơ chế lựa chọn representation dựa trên khả năng, ưu tiên và chính sách. Các field như `Accept`, `Accept-Language` hoặc `Accept-Encoding` thuộc **request**; các field như `Content-Type`, `Content-Language`, `Content-Encoding` mô tả representation thực tế được chọn ở **response**.

Ví dụ:

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi

```

Server chọn một biểu diễn JSON với metadata tương ứng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept, Accept-Language
ETag: "manual-json-vi-v2"
Content-Length: 16

{"title":"HTTP"}
```

Các byte JSON trên dài **16 byte ASCII**. Giải thích:

1. `/manual` xác định **cùng một tài nguyên đích**.
2. `Accept` và `Accept-Language` nêu **ưu tiên** của client, không phải media type/ngôn ngữ bắt buộc trong mọi trường hợp.
3. `Content-Type` và `Content-Language` mô tả **biểu diễn đã được chọn**.
4. `Vary: Accept, Accept-Language` cho cache biết những request fields ảnh hưởng tới việc chọn response; vì thế các bản JSON/HTML hoặc `vi`/`en` cần được phân biệt đúng khi tái sử dụng.
5. `ETag` giúp xác thực biến thể thích hợp; không nên giả định ETag của mọi representation của cùng tài nguyên là giống nhau.

Nếu server không có representation phù hợp và chọn từ chối thay vì sử dụng lựa chọn khác, nó có thể gửi `406 Not Acceptable`. Response `406` có thể chứa content **giải thích lỗi hoặc lựa chọn**; điều đó không biến message content ấy thành representation mà client đã yêu cầu.

### 6.1. Cache lưu representation chứ không chỉ một URL và body

Để dùng lại response cho request sau, cache phải xét không chỉ URI mà còn cả method, status, freshness, validator và **những field lựa chọn được chỉ bởi `Vary`**. Ví dụ, không được tự lấy JSON tiếng Anh đã lưu để trả cho request yêu cầu tiếng Việt nếu các điều kiện tái sử dụng không thỏa mãn.

Một phản hồi `304` có thể cập nhật metadata cho representation đã lưu; nó không chuyển body mới. Nếu client nhầm `304` thành một “representation rỗng”, cache có thể bị mất dữ liệu hợp lệ.

## 7. Content coding và transfer coding: hai lớp khác nhau

Đây là phân biệt rất quan trọng giữa **representation data** và **cách truyền message**:

- **`Content-Encoding: gzip`** cho biết **content coding của representation data**. Dữ liệu representation được nén theo gzip; muốn đọc JSON hoặc văn bản, bên nhận thường phải giải content coding theo đúng thứ tự.
- **`Transfer-Encoding: chunked`** của HTTP/1.1 là **transfer coding**, thuộc cách đóng khung/truyền message body. Dòng kích thước chunk, CRLF của chunk và trailer không phải dữ liệu JSON hay representation data của tài nguyên.
- **`Content-Length`**, trong thông điệp HTTP/1.1 thích hợp, tính theo **byte body được truyền sau content coding**, không phải độ dài chuỗi giải nén hoặc số ký tự hiển thị. Khi dùng chunked để framing HTTP/1.1, không gửi kèm `Content-Length` cho cùng message.

Ví dụ response có chunked nhưng representation data thực tế là `Wikipedia`:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

4
Wiki
5
pedia
0

```

Byte chunked body được biểu diễn ký hiệu là:

```text
4\r\n
Wiki\r\n
5\r\n
pedia\r\n
0\r\n
\r\n
```

Sau khi bỏ lớp **transfer coding**, representation data của ví dụ chỉ gồm **9 byte ASCII** `Wikipedia`. Các ký hiệu `4`, `5`, `0` và CRLF framing không thuộc dữ liệu biểu diễn.

### 7.1. Tư duy theo thứ tự các lớp khi nhận dữ liệu

```mermaid
flowchart LR
    A["Nhận HTTP/1.1 message body"] --> B["Loại transfer coding / chunk framing"]
    B --> C["Content của thông điệp / representation data nếu phù hợp"]
    C --> D["Giải content coding (ví dụ gzip)"]
    D --> E["Diễn giải theo media type, ví dụ JSON"]
```

Thứ tự này nhấn mạnh ý nghĩa các lớp, không thay thế quy tắc cụ thể cho mọi transfer coding/representation. HTTP/2 và HTTP/3 dùng DATA frame/stream để phân định message thay cho chunked HTTP/1.1; `Transfer-Encoding: chunked` **không được sử dụng** theo cách HTTP/1.1 trong HTTP/2/3. Content coding như gzip vẫn tồn tại ở cấp representation.

### 7.2. Trường `Content-Type` không thể chứng minh content hợp lệ

Nếu response khai báo `Content-Type: application/json` nhưng body là `not-json`, HTTP client có thể đã **đọc message hoàn chỉnh** theo framing, song JSON parser vẫn thất bại. Đó là vấn đề **biểu diễn/nội dung ứng dụng**, không tự động là lỗi ranh giới message.

Ngược lại, nếu response báo `Content-Length: 22` nhưng kết nối bị cắt sau 15 byte, message HTTP/1.1 **chưa hoàn chỉnh**, dù 15 byte đó tình cờ nhìn có vẻ là JSON. Đó là lỗi truyền tải/framing cần phân biệt với lỗi cú pháp JSON.

## 8. HTTP/1.1, HTTP/2 và HTTP/3 khác gì ở lớp truyền tải?

| Điểm so sánh | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Phần điều khiển | Request line/status line dạng text | Pseudo-header như `:method`, `:status` | Pseudo-header tương tự |
| Header fields | Các dòng `Name: value`, CRLF và dòng trống | HEADERS frame, nén HPACK | HEADERS frame, nén QPACK |
| Content được truyền qua | Message body; có framing theo `Content-Length`, chunked hoặc quy tắc khác | DATA frames trên stream | DATA frames trên QUIC request stream |
| Cách xác định kết thúc | Kết hợp method/status và quy tắc framing | Kết thúc stream như `END_STREAM` | Kết thúc request stream (FIN) |
| Ngữ nghĩa representation | Theo RFC 9110 | **Cùng ngữ nghĩa** | **Cùng ngữ nghĩa** |

Không được tìm dòng `GET /x HTTP/1.1` trong HTTP/2/3 hoặc coi một HTTP/2 DATA frame là một representation hoàn chỉnh. Nhiều frame có thể cùng mang dữ liệu của một message; một representation có thể được gửi qua nhiều byte/frame, hoặc không được gửi trong response `HEAD`/`304`.

Khi HTTPS được dùng, dữ liệu HTTP còn được bảo vệ bằng TLS (đối với HTTP/1.1/2) hoặc QUIC/TLS (HTTP/3). DevTools thường dựng lại dạng dễ đọc; đó không nhất thiết là từng byte trực tiếp nhìn thấy trên mạng.

## 9. Kiểm tra thực tế: content đang phản ánh điều gì?

Hãy dùng checklist sau mỗi khi gặp một HTTP message:

1. **Bắt đầu từ URI + method:** xác định tài nguyên đích và thao tác. Request `PUT`, `POST`, `GET` và `PATCH` diễn giải input content khác nhau.
2. **Đọc status của response:** `200` cho `GET` khác `200` cho `POST`; `201`, `204`, `206`, `304` và `4xx/5xx` thay đổi ý nghĩa content.
3. **Xem có content thực tế không:** nhận đủ byte sau framing hay chỉ có metadata? Phân biệt body 0 byte với JSON `[]`/`null`.
4. **Tìm representation metadata:** `Content-Type`, `Content-Language`, `Content-Encoding`, `Content-Location`; không nhầm `Location` với `Content-Location`.
5. **Xem cách chọn representation:** `Accept`, `Accept-Language`, `Accept-Encoding`, `Vary` và validator như `ETag`.
6. **Xác định phạm vi dữ liệu:** `200 GET` thường gửi representation; `206` có thể chỉ gửi một byte range; `304` không gửi lại representation; response lỗi có thể gửi biểu diễn lỗi.
7. **Bỏ đúng lớp truyền tải trước khi parse:** HTTP/1.1 chunk framing, content coding gzip, rồi media type; ở HTTP/2/3 dùng frame/stream thay cho chunked.
8. **Khoanh vùng lỗi:** message thiếu byte là transport/framing; JSON hỏng là biểu diễn/ứng dụng; `415` thường liên quan media type request; `406` liên quan lựa chọn response.

| Triệu chứng | Dễ hiểu nhầm | Nên kiểm tra |
| --- | --- | --- |
| `HEAD` có `Content-Length: 22` | Server đã gửi 22 byte content | `HEAD` chỉ có metadata, không có response body |
| `304` không có JSON | Tài nguyên đã trở thành rỗng | Cache validator và representation đã lưu |
| `206` gửi 5 byte | Tài nguyên chỉ có 5 byte | `Content-Range` và kích thước representation đầy đủ |
| `200 GET` trả HTML thay vì JSON | URI trỏ tới “file khác” | Content negotiation, `Accept`, `Content-Type`, `Vary` |
| `201 POST` trả JSON ID | Đó phải là representation đầy đủ của đơn mới | Ngữ nghĩa `POST` và hợp đồng API |
| `404` có body HTML | Tài nguyên đích là trang HTML lỗi | Status lỗi và content mô tả lỗi |
| Response gzip có kích thước truyền khác kích thước giải nén | `Content-Length` sai | `Content-Encoding` và số byte ở từng lớp |
| Client parse JSON thất bại dù đủ byte | Chắc chắn lỗi mạng | `Content-Type` và cú pháp content thực tế |

### 9.1. Thực hành với curl

Một số lệnh quan sát (kết quả cụ thể phụ thuộc server):

```bash
# Xem request/response bằng HTTP/1.1, gồm headers và content nếu có
curl --http1.1 -i -v -H "Accept: application/json" https://example.org/

# Chỉ lấy response headers theo ngữ nghĩa HEAD
curl --http1.1 -I https://example.org/

# Gửi yêu cầu chọn một khoảng byte của tài nguyên hỗ trợ Range
curl --http1.1 -i -H "Range: bytes=0-4" https://example.org/
```

Địa chỉ chỉ phục vụ minh họa; server có thể bỏ qua `Range` hoặc không trả JSON. Hãy kiểm tra **response status thực tế** (ví dụ `200` hay `206`) trước khi kết luận dữ liệu đã được cắt đúng khoảng. Với HTTPS, output `curl` đã được giải mã/diễn giải; không phải dữ liệu chưa mã hóa trên dây. Khi chia sẻ log, loại bỏ token, cookie và thông tin nhạy cảm.

## 10. Tự kiểm tra

**Câu 1.** Một URI luôn tương ứng chính xác một chuỗi byte representation cố định?

**Đáp án:** Không. URI xác định tài nguyên; server có thể chọn biểu diễn JSON/HTML, `vi`/`en`, content coding khác nhau hoặc trạng thái đã thay đổi theo thời gian.

**Câu 2.** Content của `POST /orders` có bắt buộc là biểu diễn đầy đủ của đơn hàng sau khi tạo?

**Đáp án:** Không. Content có thể là **đầu vào cho hành động**. Server có thể tạo các trường phát sinh và response chỉ mang trạng thái/kết quả.

**Câu 3.** Response `200 GET` có `Content-Type: application/json` nhưng body dài 0 byte; có JSON document hợp lệ không?

**Đáp án:** Không. Body 0 byte không phải JSON document. Cần kiểm tra hợp đồng API và không suy ra JSON `null` hay `[]`.

**Câu 4.** Response `HEAD` có `Content-Length: 22`. Client phải đọc bao nhiêu byte response body?

**Đáp án:** **0 byte.** Field này, nếu hợp lệ, mô tả độ dài content của `GET` tương ứng, không phải dữ liệu `HEAD` gửi.

**Câu 5.** Response `304 Not Modified` có phải một biểu diễn mới dài 0 byte?

**Đáp án:** Không. `304` không chuyển representation content; cache có thể dùng biểu diễn đã lưu phù hợp và cập nhật metadata.

**Câu 6.** Response `206` có `Content-Range: bytes 0-4/10`, body `Hello`. Tài nguyên được biểu diễn dài bao nhiêu?

**Đáp án:** Phạm vi đã chuyển là **5 byte**, còn representation đầy đủ được mô tả dài **10 byte**, trong bối cảnh byte range phù hợp.

**Câu 7.** `Content-Encoding: gzip` và `Transfer-Encoding: chunked` có cùng tác dụng?

**Đáp án:** Không. `gzip` là content coding của representation data; `chunked` là transfer coding/framing của message HTTP/1.1. Chúng thuộc hai lớp khác nhau.

**Câu 8.** Response `404` kèm `{"error":"not found"}` có phải representation của tài nguyên mà client mong đọc?

**Đáp án:** Không mặc định. Đây là content mô tả lỗi của response; nó **không đồng nghĩa** với biểu diễn tài nguyên đích được yêu cầu.

**Câu 9.** Field `Content-Location` trong một response có nghĩa client phải tự động gọi URL đó như redirect?

**Đáp án:** Không. `Content-Location` là representation metadata, còn redirect được xác định theo status `3xx` và `Location` trong ngữ cảnh thích hợp.

## Ghi nhớ

- **Resource** là đối tượng được xác định bằng URI; **representation** là metadata cùng dữ liệu thể hiện trạng thái tài nguyên; **message content** là byte được mang trong một request/response cụ thể.
- Không phải content nào cũng là biểu diễn đầy đủ của tài nguyên đích: request `POST` có thể là đầu vào xử lý, response lỗi có thể chỉ mô tả lỗi, response `206` chỉ mang một phần representation.
- Representation metadata như `Content-Type`, `Content-Language` và `Content-Encoding` giúp hiểu dữ liệu được chọn; `Vary` và validator giúp cache phân biệt/kiểm tra biến thể.
- Response `HEAD`, `204` và `304` không mang content; điều đó **không có nghĩa** tài nguyên rỗng. Body 0 byte cũng khác JSON `[]` hoặc `null`.
- **Content coding không phải transfer coding**. Tách đúng lớp framing, representation và ngữ nghĩa ứng dụng mới giúp phân tích HTTP request–response chính xác.

### Tài liệu chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §6.4 về message content và §8 về representation data/metadata; method, status và content negotiation.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache reuse, `Vary`, freshness và validation.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message body, transfer coding và framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): biểu diễn HTTP message bằng frame và stream.
