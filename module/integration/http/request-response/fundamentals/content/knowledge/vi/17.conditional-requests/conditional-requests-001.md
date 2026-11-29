# Bộ kiểm chứng (validator) và mục đích tránh truyền hoặc ghi dữ liệu không cần thiết

Khi client gọi `GET /books/7` lần thứ hai, server có cần gửi lại toàn bộ JSON nếu dữ liệu không hề thay đổi? Khi hai người cùng sửa một bản ghi, server có nên chấp nhận một bản cập nhật dựa trên dữ liệu cũ, vô tình ghi đè sửa đổi của người khác? **Yêu cầu HTTP có điều kiện (conditional request)** giải quyết hai tình huống này bằng cách cho client gửi một **điều kiện dựa trên bộ kiểm chứng (validator)**.

Validator là thông tin do server cung cấp để client hoặc cache **nhận diện phiên bản biểu diễn của tài nguyên**. Hai loại thường gặp là **entity tag (ETag)** và **thời điểm sửa đổi cuối (Last-Modified)**. Client sử dụng chúng trong các trường điều kiện như `If-None-Match`, `If-Match`, `If-Modified-Since` hoặc `If-Unmodified-Since`.

Bài học đặt validator vào hành trình HTTP request–response: từ URI, method và status code, qua các header fields và body, tới cache, redirect, content negotiation, kết nối và cách kiểm tra lỗi. Mục tiêu quan trọng nhất là biết **khi nào không cần chuyển lại content** và **khi nào không nên thực hiện một thao tác ghi**.

## 1. Hai vấn đề mà validator giải quyết

| Bài toán | Nếu không có điều kiện | Dùng validator và conditional request | Kết quả thường gặp |
| --- | --- | --- | --- |
| **Tránh truyền lại dữ liệu** | Mỗi lần tải đều trả toàn bộ tài liệu, dù chưa đổi | Client/cache gửi ETag hoặc ngày sửa đổi đã biết để hỏi “có thay đổi không?” | `304 Not Modified`, không gửi lại representation body |
| **Tránh ghi đè bản cập nhật mới** | Client ghi dữ liệu dựa trên bản cũ và có thể xóa mất thay đổi của người khác | Client gửi điều kiện “chỉ ghi nếu phiên bản hiện tại còn là bản tôi đã đọc” | Nếu không khớp: `412 Precondition Failed`, không thực hiện ghi không an toàn |
| **Chỉ tạo khi chưa có tài nguyên** | Hai client cùng tạo một URI, có thể ghi đè dữ liệu hiện hữu | Request ghi dùng `If-None-Match: *` | Nếu tài nguyên đã có biểu diễn hiện tại: `412` |

Hai bài toán khác mục đích nhưng cùng dựa trên một ý tưởng: **để server kiểm tra trạng thái hiện tại trước khi gửi lại hoặc thay đổi tài nguyên**.

```mermaid
flowchart TD
    A["Client đã biết một validator"] --> B{"Mục đích request?"}
    B -->|"Đọc, tránh tải lại"| C["GET + If-None-Match"]
    C --> D{"Biểu diễn hiện tại còn khớp?"}
    D -->|"Có"| E["304: dùng bản đã lưu, không truyền content mới"]
    D -->|"Không"| F["200: gửi representation mới và validator mới"]
    B -->|"Ghi, tránh ghi đè"| G["PUT/PATCH + If-Match"]
    G --> H{"Phiên bản hiện tại có khớp?"}
    H -->|"Có"| I["Xét xử lý cập nhật và trả kết quả"]
    H -->|"Không"| J["412: không thực hiện thao tác ghi đó"]
```

**Lưu ý:** `304` và `412` là **status codes**, không phải giá trị của ETag. Validator nằm trong HTTP fields; status cho biết server đã xử lý điều kiện ra sao.

## 2. Validator mô tả điều gì?

Một URI có thể có nhiều biểu diễn khác nhau: JSON/HTML, tiếng Việt/tiếng Anh, có hoặc không có content coding, hoặc phiên bản thay đổi theo thời gian. Validator được gắn với **biểu diễn được chọn** và có thể được server dùng khi so sánh điều kiện của request.

Ví dụ, client đọc tài nguyên:

```http
GET /books/7 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "book-7-v3"
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Cache-Control: max-age=60
Content-Length: 22

{"id":7,"name":"Book"}
```

Ta đọc như sau:

- **`/books/7`** là request target; `Host` góp phần xác định URI tài nguyên.
- **`200 OK`** báo request `GET` thành công và có biểu diễn được gửi.
- **`Content-Type`** mô tả dạng dữ liệu JSON; body `{"id":7,"name":"Book"}` dài **22 byte ASCII**.
- **`ETag: "book-7-v3"`** là entity tag do server cấp cho biểu diễn được chọn. Client nên **lưu nguyên giá trị**, kể cả dấu nháy kép.
- **`Last-Modified`** nêu thời điểm server cho rằng biểu diễn được sửa đổi lần cuối theo định dạng HTTP-date.
- **`Cache-Control: max-age=60`** cho phép một cache phù hợp coi response còn fresh theo quy tắc liên quan trong một khoảng thời gian; validator vẫn hữu ích khi cần xác thực lại.

Server **không bắt buộc** phải gửi đồng thời `ETag` và `Last-Modified` trong mọi response. Nếu có cả hai, client/cache có thể ưu tiên validator phù hợp với mục đích và quy tắc HTTP.

### 2.1. ETag không phải checksum bắt buộc, mật khẩu hay UUID của tài nguyên

```http
ETag: "book-7-v3"
```

Đây là một giá trị **opaque** đối với client: không tự tách `book`, `7`, `v3` để suy ra thuật toán version hoặc nội dung tài nguyên. ETag có thể được triển khai bằng hash, bộ đếm phiên bản hay cách khác, nhưng HTTP không quy định nó phải là một **checksum mật mã** hay ID nghiệp vụ. ETag cũng **không thay thế** `Authorization` và không được coi là bí mật chứng minh quyền sửa dữ liệu.

Phần opaque tag trong ETag có phân biệt chữ hoa/thường. Ví dụ `"Book-V3"` và `"book-v3"` không được tự coi là giống nhau. Client dùng nguyên cú pháp của entity tag khi điền vào các trường điều kiện.

### 2.2. Last-Modified không phải một khóa phiên bản tuyệt đối

```http
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
```

Ưu điểm là dễ quan sát và áp dụng với hệ thống có thông tin ngày sửa đổi. Hạn chế là độ phân giải thường ở **mức giây**; hai lần sửa nhanh có thể có cùng thời điểm được biểu diễn. Đồng hồ server, quá trình đồng bộ và cách triển khai có thể khiến một mốc thời gian không đủ chính xác để phát hiện mọi xung đột.

Vì vậy, nếu cần **kiểm soát ghi đồng thời**, một **strong ETag** được server quản lý đúng thường đáng tin cậy hơn chỉ dựa vào `Last-Modified`.

## 3. Strong validator và weak validator

HTTP phân biệt validator **mạnh (strong)** và **yếu (weak)**. Với entity tag:

```http
ETag: "book-7-v3"
```

là cú pháp một **strong ETag** (không có tiền tố `W/`), trong khi:

```http
ETag: W/"book-7-v3"
```

là **weak ETag**. Dấu `W/` là một phần có ý nghĩa của cú pháp; không được tự xóa nó.

| Thuộc tính | Strong validator | Weak validator |
| --- | --- | --- |
| Tiêu chí thiết kế | Phải phân biệt thay đổi có ý nghĩa ở cấp dữ liệu biểu diễn theo quy tắc strong validator | Có thể coi những biểu diễn khác byte nhưng tương đương về ngữ nghĩa là cùng một phiên bản |
| Ví dụ entity tag | `"book-7-v3"` | `W/"book-7-v3"` |
| Kiểm chứng cache với `If-None-Match` | Dùng được | Dùng được, theo **weak comparison** |
| Điều kiện ghi `If-Match` | Dùng **strong comparison** | Không khớp trong strong comparison |
| Range/`If-Range` dạng ETag | Cần strong ETag | Không dùng weak ETag làm `If-Range` |

### 3.1. Phép so sánh ETag không phải phép so sánh chuỗi thông thường

| Giá trị A | Giá trị B | Strong comparison | Weak comparison |
| --- | --- | --- | --- |
| `"v3"` | `"v3"` | Khớp | Khớp |
| `W/"v3"` | `"v3"` | **Không khớp** | Khớp |
| `W/"v3"` | `W/"v3"` | **Không khớp** | Khớp |
| `"v3"` | `"v4"` | Không khớp | Không khớp |

Lý do: weak comparison bỏ qua khác biệt strong/weak khi so phần opaque tag; strong comparison đòi **cả hai tag đều strong** và phần opaque giống nhau. Điều kiện dùng phép so sánh nào do **HTTP field cụ thể** quy định, không phải do ứng dụng tự quyết dựa trên tên file.

### 3.2. Content negotiation ảnh hưởng validator thế nào?

Cùng URI có thể trả JSON, HTML hoặc nội dung mã hóa `gzip`. Những biến thể này có thể có **representation data khác nhau**. Nếu server cung cấp strong ETag, nó phải quản lý ETag nhất quán với yêu cầu của strong validator; không được dùng cùng một strong tag để khẳng định các byte biểu diễn khác nhau là đồng nhất theo tiêu chí strong.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
ETag: "book-7-json-gzip-v3"

```

Khối chỉ minh họa **header fields**, chưa phải response hoàn chỉnh có framing. `Vary` cho cache biết lựa chọn representation phụ thuộc `Accept-Encoding`; validator cần gắn đúng biến thể được chọn. Không lấy ETag của bản gzip để suy diễn tùy ý rằng tất cả phiên bản không nén đều có cùng strong validator.

## 4. Conditional GET: tránh truyền lại content không đổi

Giả sử lần đầu client nhận JSON dài 22 byte với `ETag: "book-7-v3"`. Lần sau, khi cần xác thực bản đã lưu, nó gửi:

```http
GET /books/7 HTTP/1.1
Host: api.example.test
Accept: application/json
If-None-Match: "book-7-v3"

```

**`If-None-Match`** nghĩa là: chỉ thực hiện phương thức theo điều kiện **không có biểu diễn hiện tại khớp các entity tag đã cho**. Với `GET` hoặc `HEAD`, nếu điều kiện không thỏa vì biểu diễn chưa đổi, server trả **`304 Not Modified`** thay vì gửi lại content.

### 4.1. Trường hợp chưa thay đổi: `304 Not Modified`

```http
HTTP/1.1 304 Not Modified
ETag: "book-7-v3"
Cache-Control: max-age=60

```

- Response **không có body**. Không có JSON `{"id":7,...}` được gửi thêm.
- `ETag` và `Cache-Control` là metadata cho việc xác thực/cập nhật cache, không phải representation mới dài 0 byte.
- Client/cache có thể **dùng lại bản đã lưu phù hợp**, nếu các điều kiện cache và kiểm chứng được thỏa mãn.
- Header section vẫn được chuyển; tiết kiệm chủ yếu ở phần representation data, không có nghĩa mọi chi phí mạng bằng 0.

### 4.2. Trường hợp đã thay đổi: `200 OK` và biểu diễn mới

Nếu tài nguyên đã đổi thành tên `Revised`, server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "book-7-v4"
Cache-Control: max-age=60
Content-Length: 25

{"id":7,"name":"Revised"}
```

Giá trị `{"id":7,"name":"Revised"}` là **25 byte ASCII**. Cache phải cập nhật bản representation và validator phù hợp nếu được phép lưu. Điều kiện `If-None-Match` không khớp thì `GET` được xử lý và trả kết quả theo ngữ nghĩa thông thường; `200` là ví dụ thường gặp nhưng các status khác vẫn có thể phù hợp tùy tình huống.

```mermaid
sequenceDiagram
    participant C as Client/Cache
    participant S as Origin
    C->>S: GET /books/7
    S-->>C: 200 + ETag "v3" + body
    Note over C: Lưu biểu diễn và validator nếu được phép
    C->>S: GET + If-None-Match "v3"
    alt Chưa thay đổi
        S-->>C: 304 + metadata, không gửi body
        Note over C: Tái sử dụng biểu diễn đã lưu phù hợp
    else Đã thay đổi
        S-->>C: 200 + ETag "v4" + body mới
    end
```

### 4.3. Dùng `If-Modified-Since` khi không có ETag phù hợp

Nếu client chỉ có ngày sửa đổi:

```http
GET /books/7 HTTP/1.1
Host: api.example.test
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT

```

Với `GET`/`HEAD`, khi điều kiện về thời gian cho thấy biểu diễn **chưa được sửa đổi kể từ mốc đó** theo quy tắc áp dụng, server có thể trả `304`. Nếu có thay đổi, server xử lý `GET` và thường trả bản mới.

**Ưu tiên quan trọng:** Nếu request có **cả `If-None-Match` và `If-Modified-Since`**, bên nhận phải **bỏ qua `If-Modified-Since`** theo thứ tự đánh giá precondition chuẩn. ETag là cơ chế được ưu tiên trong tình huống này.

### 4.4. Cache còn fresh thì không nhất thiết phải gửi conditional request

Giả sử response có `Cache-Control: max-age=60` và cache vẫn coi nó là fresh theo các quy tắc áp dụng. Cache có thể **dùng ngay representation đã lưu**, không cần gửi request đến origin. Khi cần xác thực lại (ví dụ bản đã stale, chính sách yêu cầu revalidation hoặc cache directive tương ứng), validator giúp trao đổi bằng request có điều kiện và response `304`.

Phân biệt hai hành vi:

| Hành vi | Trao đổi với origin? | Có gửi lại content? |
| --- | --- | --- |
| Cache dùng bản **fresh** phù hợp | Thường **không cần** | Không truyền lại từ origin |
| Cache **revalidate**, validator còn khớp | Có: conditional request → `304` | **Không** gửi lại representation body |
| Cache revalidate, validator không khớp | Có: conditional request → response mới | Có thể gửi representation mới |

`Cache-Control: no-cache` không đồng nghĩa tuyệt đối với `no-store`: response có `no-cache` có thể được lưu nhưng phải **xác thực lại trước khi tái sử dụng**, còn `no-store` hướng tới việc không lưu theo phạm vi chỉ dẫn.

## 5. Conditional write: tránh ghi đè dữ liệu người khác

Một mục đích quan trọng khác của validator là **optimistic concurrency control**: client không khóa bản ghi trong cả thời gian người dùng chỉnh sửa, nhưng yêu cầu server chỉ ghi nếu phiên bản hiện tại vẫn đúng với phiên bản mà client đã đọc.

### 5.1. Bài toán lost update

Giả sử hai client A và B cùng đọc một bản sách ở phiên bản `"book-7-v3"`:

1. **A** và **B** cùng `GET /books/7`, nhận `ETag: "book-7-v3"`.
2. **A** chỉnh tên sách rồi lưu thành công; server chuyển validator sang `"book-7-v4"`.
3. **B** vẫn làm việc dựa trên dữ liệu `v3`. Nếu gửi `PUT` không có điều kiện, B có thể vô tình **ghi đè** sửa đổi của A.

Thêm `If-Match` vào request của B cho server biết **chỉ xử lý nếu biểu diễn hiện tại còn đúng phiên bản v3**.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Server
    A->>S: GET /books/7
    S-->>A: 200 + ETag "v3"
    B->>S: GET /books/7
    S-->>B: 200 + ETag "v3"
    A->>S: PUT + If-Match "v3"
    S-->>A: 204 + ETag "v4" (ví dụ)
    B->>S: PUT + If-Match "v3"
    S-->>B: 412 Precondition Failed
    Note over B: Tải lại bản hiện tại và xử lý xung đột
```

### 5.2. Ví dụ HTTP cụ thể

Client B đã đọc được ETag `"book-7-v3"` và muốn ghi:

```http
PUT /books/7 HTTP/1.1
Host: api.example.test
If-Match: "book-7-v3"
Content-Type: application/json
Content-Length: 22

{"id":7,"name":"Mine"}
```

Nếu server vẫn có biểu diễn phù hợp với `"book-7-v3"`, điều kiện `If-Match` thỏa và server **có thể** xử lý thao tác `PUT` theo ngữ nghĩa thông thường. Nếu A đã cập nhật thành `"book-7-v4"`, server phải **không thực hiện thao tác ghi mà precondition đã thất bại** và thông thường trả:

```http
HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

Response `412` ở đây có body dài 0 byte; server cũng có thể trả nội dung giải thích lỗi theo hợp đồng API. `412` không phải `409 Conflict`: `412` đặc biệt cho biết **một HTTP precondition đã không thỏa**. `409` có thể mô tả xung đột khác do ứng dụng xác định.

**Không tự động retry thao tác ghi với một ETag mới** mà không xem lại thay đổi của người khác. Cách an toàn thường là tải lại biểu diễn, hiển thị xung đột hoặc hợp nhất dữ liệu theo quy tắc nghiệp vụ, rồi mới gửi một yêu cầu có điều kiện mới.

### 5.3. `If-Match` dùng strong comparison

```http
If-Match: "book-7-v3"
```

Điều kiện này áp dụng **strong comparison** với entity tag hiện tại. Một weak tag như `W/"book-7-v3"` không phù hợp để biểu đạt chính xác điều kiện ghi theo strong comparison. Đừng tự bỏ `W/` để biến weak tag thành strong tag.

`If-Match: *` có thể được sử dụng để chỉ cho phép thao tác nếu tài nguyên đích **có biểu diễn hiện tại**. Tuy nhiên, `*` không chứng minh rằng client đang làm việc trên đúng một phiên bản cụ thể, nên không thay thế việc so sánh strong ETag khi cần chống lost update.

### 5.4. Điều kiện bằng ngày: `If-Unmodified-Since`

Khi không có ETag thích hợp, client có thể dùng:

```http
PUT /books/7 HTTP/1.1
Host: api.example.test
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 21

{"id":7,"name":"New"}
```

Trường này yêu cầu **chỉ thực hiện phương thức nếu biểu diễn không bị sửa đổi kể từ mốc đã nêu** theo quy tắc của HTTP. Nếu đã sửa đổi sau mốc đó, server thường trả `412` và không thực hiện ghi. Tuy nhiên, độ phân giải thời gian và điều kiện về độ tin cậy khiến đây thường là cơ chế yếu hơn một strong ETag quản lý đúng.

Nếu có cả `If-Match` và `If-Unmodified-Since`, server **bỏ qua `If-Unmodified-Since`** theo thứ tự kiểm tra precondition.

## 6. `If-None-Match: *` — chỉ tạo tài nguyên khi chưa tồn tại

Không chỉ có cập nhật. Client có thể muốn tạo URI được biết trước **mà không ghi đè một tài nguyên hiện hữu**, ví dụ tạo hồ sơ cấu hình một lần:

```http
PUT /configs/team-a HTTP/1.1
Host: api.example.test
If-None-Match: *
Content-Type: application/json
Content-Length: 15

{"name":"Book"}
```

`If-None-Match: *` yêu cầu điều kiện **không có biểu diễn hiện tại** cho tài nguyên đích. Với phương thức thay đổi trạng thái như `PUT`:

| Tình trạng tài nguyên tại lúc kiểm tra | Kết quả của điều kiện | Hành vi thường gặp |
| --- | --- | --- |
| Chưa có biểu diễn hiện tại | **Thỏa** | Server có thể tạo tài nguyên, thường `201 Created` |
| Đã có biểu diễn hiện tại | **Không thỏa** | `412 Precondition Failed`, không ghi đè |

Không nhầm với `If-Match: *`: điều kiện đó yêu cầu **có** biểu diễn hiện tại, còn `If-None-Match: *` yêu cầu **không có**. Trên `GET`/`HEAD`, một `If-None-Match` không thỏa thường dẫn tới **`304`**, còn với method khác thường là **`412`**.

**Lưu ý thiết kế:** `If-None-Match: *` bảo vệ một điều kiện tồn tại tại URI cụ thể theo ngữ nghĩa HTTP. Nó không tự giải quyết mọi dạng ràng buộc duy nhất của cơ sở dữ liệu; server còn phải kiểm tra các quy tắc nghiệp vụ và thực thi điều kiện ghi một cách nhất quán.

## 7. Bảng so sánh các precondition quan trọng

| Trường request | Dựa trên | Câu hỏi server cần trả lời | Method hay gặp | Nếu điều kiện không thỏa |
| --- | --- | --- | --- | --- |
| `If-Match: "v3"` | ETag, **strong comparison** | Biểu diễn hiện tại có đúng phiên bản đã biết không? | `PUT`, `PATCH`, `DELETE` | Thông thường `412`; có ngoại lệ chuẩn cho thao tác đã được áp dụng trước đó |
| `If-None-Match: "v3"` | ETag, **weak comparison** | Biểu diễn hiện tại **không khớp** tag đó chứ? | `GET`, `HEAD`; cũng có thể dùng ở method ghi | `304` cho `GET`/`HEAD`; `412` với method khác |
| `If-None-Match: *` | Sự tồn tại của biểu diễn hiện tại | Có thể xác nhận tài nguyên chưa có biểu diễn hiện tại không? | `PUT` tạo nếu chưa có | `412` nếu URI đã có biểu diễn hiện tại |
| `If-Modified-Since: <date>` | Ngày sửa đổi | Biểu diễn đã thay đổi sau thời điểm đó chưa? | `GET`, `HEAD` | `304` nếu chưa đổi theo quy tắc |
| `If-Unmodified-Since: <date>` | Ngày sửa đổi | Biểu diễn chưa thay đổi sau thời điểm đó chứ? | Các method ghi | Thông thường `412` |
| `If-Range: "strong-tag"` | Strong validator hoặc HTTP-date hợp lệ | Range có còn áp dụng trên cùng representation không? | `GET` kèm `Range` | Bỏ qua `Range` và trả full representation thích hợp, không dùng `412` chỉ vì `If-Range` không khớp |

**`If-Range` là trường hợp chuyên biệt** của tải một phần tài nguyên: client muốn tiếp tục tải byte range chỉ khi biểu diễn chưa thay đổi. Nếu validator không khớp, server có thể gửi representation đầy đủ thay vì ghép các byte từ hai phiên bản khác nhau. Weak ETag **không được sử dụng** trong `If-Range`.

### 7.1. Thứ tự ưu tiên khi request có nhiều điều kiện

Theo mô hình kiểm tra precondition của RFC 9110, khi những điều kiện có liên quan cùng xuất hiện, server không được kiểm tra tùy ý rồi chọn một status thuận tiện. Các quy tắc nổi bật:

1. Xét `If-Match` trước; khi field này xuất hiện, `If-Unmodified-Since` bị bỏ qua.
2. Nếu không có `If-Match`, có thể xét `If-Unmodified-Since` theo quy tắc áp dụng.
3. Xét `If-None-Match`; nếu field này có mặt, `If-Modified-Since` bị bỏ qua.
4. Với `GET`/`HEAD`, `If-Modified-Since` được xét khi thích hợp và không có `If-None-Match`.
5. `If-Range` có quy tắc riêng liên quan `Range` và được xét ở bước phù hợp sau các điều kiện trước.

Việc đánh giá precondition còn chịu điều kiện tiên quyết về **kết quả request nếu bỏ các precondition**: server không nhất thiết thực hiện mọi so sánh với mọi request, đặc biệt khi request vốn sẽ thất bại theo các quy tắc khác. Một `412` cũng không bảo đảm client đã được phép sửa tài nguyên; xác thực và ủy quyền vẫn phải được thực thi.

### 7.2. Vì sao khi cập nhật nên chọn `If-Match` thay vì `If-None-Match`?

`If-Match` kiểm tra rằng biểu diễn **vẫn khớp phiên bản** client đã dùng để chỉnh sửa — chính xác cho bài toán chống lost update. `If-None-Match` kiểm tra điều ngược lại: “không khớp”, nên phù hợp cho cache validation hoặc tạo khi chưa tồn tại, **không phải cách thông thường để bảo vệ cập nhật dựa trên một bản đọc cũ**.

## 8. Những điều validator không làm thay ứng dụng

Validator có ích nhưng không phải cơ chế đồng bộ và xác thực toàn năng.

| Điều validator có thể hỗ trợ | Điều validator **không tự đảm bảo** |
| --- | --- |
| Tránh tải lại byte của representation chưa thay đổi | Không bảo đảm không có request/response header, độ trễ hay chi phí mạng |
| Phát hiện ETag không khớp trước cập nhật | Không tự hợp nhất những sửa đổi mâu thuẫn giữa hai người dùng |
| Cung cấp cơ chế conditional create | Không thay thế unique constraint hoặc transaction của hệ thống lưu trữ |
| Hỗ trợ cache revalidation | Không cấp quyền truy cập, không bỏ qua `Authorization` hoặc kiểm tra bảo mật |
| Hỗ trợ đồng nhất byte range khi dùng `If-Range` | Không phải checksum mật mã hay chữ ký xác thực tính toàn vẹn |

### 8.1. Điều kiện phải được kiểm tra gắn với thao tác ghi

Ví dụ, **không an toàn** khi server thực hiện theo lô-gic tách rời:

```text
1. Đọc ETag hiện tại: "v3".
2. So sánh với If-Match: "v3" → khớp.
3. Client khác ghi dữ liệu mới và đổi ETag sang "v4".
4. Server vẫn ghi dữ liệu của request cũ → lost update.
```

Ở tầng lưu trữ/ứng dụng, server cần thiết kế việc kiểm tra điều kiện và cập nhật trạng thái đủ **nguyên tử/nhất quán** theo mô hình đồng thời của mình, ví dụ một thao tác compare-and-swap, cập nhật theo version trong transaction hoặc cơ chế khóa thích hợp. HTTP quy định **ngữ nghĩa điều kiện**, nhưng không tự bảo đảm hệ quản trị dữ liệu thực thi nó đúng.

### 8.2. `428 Precondition Required` khi server bắt buộc client gửi điều kiện

Một API có thể áp dụng chính sách bắt buộc client dùng request có điều kiện để tránh ghi đè. Khi request ghi thiếu điều kiện cần thiết, server có thể trả:

```http
HTTP/1.1 428 Precondition Required
Content-Type: text/plain
Content-Length: 23

Precondition is missing
```

Body `Precondition is missing` dài **23 byte ASCII**, khớp với `Content-Length: 23`. Điều cần nhớ là **`428` = thiếu precondition theo chính sách**, khác với **`412` = precondition đã được gửi nhưng không thỏa**.

> `428 Precondition Required` là status được định nghĩa trong RFC 6585. Không phải server/API nào cũng buộc dùng nó; đây là một lựa chọn chính sách có thể giúp nhắc client dùng `If-Match` khi cập nhật.

## 9. Liên hệ validator với HTTP/1.1, HTTP/2 và HTTP/3

**Ngữ nghĩa validator không đổi theo phiên bản HTTP.** Các trường như `ETag`, `If-None-Match` và `If-Match` có thể dùng trên HTTP/1.1, HTTP/2 và HTTP/3. Điều khác nhau là **cách đóng gói thông điệp**:

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method, target, status | Request/status line dạng text | Pseudo-header như `:method`, `:status` | Pseudo-header tương tự |
| Conditional fields | Dòng `If-None-Match: "v3"` kết thúc CRLF | Field trong HEADERS block, nén HPACK | Field trong HEADERS block, nén QPACK |
| Body khi `200` | Message body theo framing HTTP/1.1 | DATA frames trên stream | DATA frames trên QUIC stream |
| Response `304` | Không có message body | Không có content; stream kết thúc phù hợp | Không có content; request stream kết thúc phù hợp |
| Request `PUT` với `If-Match` thất bại | `412` | `:status: 412` | `:status: 412` |
| Cache validation | HTTP semantics + HTTP caching rules | **Cùng ngữ nghĩa** | **Cùng ngữ nghĩa** |

HTTP/1.1 có `Content-Length`, chunked encoding, CRLF và quy tắc body length; HTTP/2/3 dùng frames và streams. **Không suy từ việc body `304` có độ dài 0 rằng tài nguyên trong cache rỗng**. `304` có nghĩa server không gửi lại representation content vì điều kiện đã khớp.

Một CDN/gateway có thể nhận HTTP/3 từ client, dùng HTTP/2 đến một proxy rồi HTTP/1.1 đến origin. Các chặng có wire format khác nhau nhưng phải **tôn trọng cùng ngữ nghĩa validator** khi xử lý hoặc chuyển tiếp request.

## 10. Thực hành quan sát bằng curl

Các ví dụ sau dùng endpoint minh họa `http://localhost:8080/books/7`. Chúng chỉ chạy khi bạn có một server/API kiểm thử hỗ trợ các điều kiện liên quan.

### 10.1. Lấy validator từ response

```bash
curl --http1.1 -i -v http://localhost:8080/books/7
```

Xem các response fields `ETag` và/hoặc `Last-Modified`. Ghi nhận **nguyên cú pháp** ETag trả về, kể cả `W/` hoặc dấu nháy.

### 10.2. Thử revalidation với `If-None-Match`

```bash
curl --http1.1 -i \
  -H 'If-None-Match: "book-7-v3"' \
  http://localhost:8080/books/7
```

Nếu representation hiện tại còn khớp theo weak comparison, client có thể nhận `304` không có body. Nếu đã đổi, có thể nhận `200` và biểu diễn mới. Lưu ý ETag trong lệnh là **ví dụ**: cần thay bằng validator server thật sự đã gửi.

### 10.3. Thử cập nhật có điều kiện

```bash
curl --http1.1 -i -X PUT \
  -H 'If-Match: "book-7-v3"' \
  -H 'Content-Type: application/json' \
  --data-binary '{"id":7,"name":"Mine"}' \
  http://localhost:8080/books/7
```

Body JSON mẫu có **22 byte ASCII**. Nếu ETag hiện tại khác `"book-7-v3"`, server hỗ trợ điều kiện sẽ thường trả `412`. Không nên dùng lệnh này trên dữ liệu quan trọng nếu chưa có môi trường kiểm thử và quyền thao tác phù hợp.

Trên Windows PowerShell, cú pháp dấu nháy và cách gọi chương trình có thể khác Bash; hãy dùng `curl.exe` và điều chỉnh quoting phù hợp. Không dán log chứa `Authorization`, cookie hoặc dữ liệu cá nhân lên nơi công khai.

## 11. Checklist khi điều kiện trả kết quả bất ngờ

| Triệu chứng | Cần kiểm tra | Cách hiểu đúng |
| --- | --- | --- |
| Client gửi `If-None-Match` nhưng vẫn nhận `200` | ETag có còn khớp? Server/cache chọn representation nào? | Có thể representation đã đổi, hoặc response có điều kiện khác theo ngữ cảnh |
| Client nhận `304` nhưng không thấy JSON | Có bản cache phù hợp không? | `304` **không có content**, phải dùng representation đã lưu nếu hợp lệ |
| Client gửi `If-Match: W/"v3"` rồi nhận `412` | Strong vs weak comparison | Weak ETag không khớp theo strong comparison |
| Client có cả ETag và ngày, kết quả khác kỳ vọng | Thứ tự precondition | `If-None-Match` được ưu tiên hơn `If-Modified-Since` |
| Client PUT bị `412` sau khi người khác sửa | Validator client đã stale | Đọc lại, giải quyết xung đột, không ghi đè mù quáng |
| Client PUT bị `428` | Server có yêu cầu precondition không? | Có thể request thiếu `If-Match` theo chính sách |
| Tài nguyên có HTML và JSON, cache trả sai biến thể | `Vary`, `Accept`, `Accept-Encoding` và ETag tương ứng | Validator thuộc representation được chọn |
| HTTP/2 không có dòng `If-Match: ...\r\n` trên wire | HEADERS frame/pseudo-header | Semantics field không mất, chỉ thay mã hóa |
| Response bị cắt giữa chừng dù có ETag | Framing/stream reset/độ dài body | Validator không thay thế kiểm tra message hoàn chỉnh |

**Tách hai lớp lỗi:** `412` là **precondition không thỏa** theo HTTP; lỗi kết nối, timeout hoặc thiếu byte body là **lỗi truyền tải/framing**. Không gọi mọi lỗi khi tải lại dữ liệu là “cache miss” hoặc mọi xung đột cập nhật là “mất mạng”.

## 12. Bài tập tự kiểm tra

**Câu 1.** Validator dùng cho hai mục đích chính nào trong HTTP?

**Đáp án:** (1) **Xác thực lại bản đã lưu** để tránh truyền lại representation không đổi; (2) **kiểm tra phiên bản trước thao tác ghi** để tránh ghi đè dữ liệu mới ngoài ý muốn.

**Câu 2.** `ETag: W/"v3"` có dùng được với `If-None-Match` không? Có thích hợp cho `If-Match` chống lost update không?

**Đáp án:** Với `If-None-Match`, weak comparison có thể khớp. Với `If-Match`, strong comparison đòi strong tag, nên không dùng weak tag để kiểm tra chính xác phiên bản cho cập nhật.

**Câu 3.** Client gửi `GET` kèm `If-None-Match: "v3"`, server thấy biểu diễn hiện tại vẫn khớp. Status thường là gì và có body không?

**Đáp án:** **`304 Not Modified`**, không có response content; client/cache có thể dùng lại biểu diễn đã lưu phù hợp.

**Câu 4.** Client gửi `PUT` kèm `If-Match: "v3"`, server hiện có ETag `"v4"`. Điều gì thường xảy ra?

**Đáp án:** Điều kiện không thỏa; thông thường server **không ghi** và trả **`412 Precondition Failed`** (trừ ngoại lệ chuẩn liên quan thao tác đã được áp dụng).

**Câu 5.** `If-None-Match: *` trên `PUT` có tác dụng gì?

**Đáp án:** Chỉ cho phép thao tác theo điều kiện **không có biểu diễn hiện tại** ở URI đích; nếu đã có, điều kiện thất bại và thường trả `412`.

**Câu 6.** Request `GET` gửi cả `If-None-Match` và `If-Modified-Since`. Trường nào được ưu tiên?

**Đáp án:** **`If-None-Match`**; khi trường này có mặt, `If-Modified-Since` bị bỏ qua theo quy tắc HTTP.

**Câu 7.** `304 Not Modified` có nghĩa tài nguyên dài 0 byte hay chưa từng tồn tại không?

**Đáp án:** Không. `304` chỉ cho biết điều kiện xác thực lại thỏa theo ngữ nghĩa response; server không gửi lại content. Biểu diễn có thể vẫn tồn tại trong cache và có nhiều byte.

**Câu 8.** `Last-Modified` có thể thay thế strong ETag để chống mọi lost update trong mọi trường hợp?

**Đáp án:** Không. Mốc thời gian có hạn chế về độ phân giải và độ tin cậy. Một strong ETag quản lý đúng thường phù hợp hơn với điều kiện `If-Match` khi cập nhật đồng thời.

**Câu 9.** Hai client cùng gửi `PUT` với `If-Match: "v3"`. Nếu server kiểm tra condition rồi ghi trong hai bước không nguyên tử, lỗi gì có thể xảy ra?

**Đáp án:** Cả hai cùng thấy `v3` rồi ghi, dẫn đến **lost update**. Server phải bảo đảm việc kiểm tra điều kiện và cập nhật dữ liệu nhất quán với cơ chế đồng thời của hệ thống.

**Câu 10.** Có thể kết luận ETag là một giá trị băm bảo mật dùng để xác thực người dùng không?

**Đáp án:** Không. ETag là validator cho biểu diễn, không phải xác thực/ủy quyền và không bắt buộc là hash mật mã.

## Ghi nhớ

- **Validator** giúp trả lời câu hỏi “biểu diễn này đã thay đổi chưa?”, qua đó **tránh truyền lại** representation không đổi hoặc **tránh ghi đè** thay đổi của người khác.
- **ETag** có thể **strong** (ví dụ `"v3"`) hoặc **weak** (`W/"v3"`). `If-Match` dùng strong comparison; `If-None-Match` dùng weak comparison.
- **Conditional GET** với `If-None-Match` hoặc `If-Modified-Since` có thể trả `304 Not Modified` **không có body**, để cache/client dùng bản đã lưu phù hợp.
- **Conditional write** với `If-Match` hoặc `If-Unmodified-Since` giúp tránh lost update; precondition thất bại thường trả **`412 Precondition Failed`**. Dùng `If-None-Match: *` để tạo khi chưa có tài nguyên.
- **`428 Precondition Required`** (khi API áp dụng chính sách này) khác `412`: một bên là **thiếu điều kiện**, bên kia là **điều kiện không thỏa**.
- HTTP/1.1, HTTP/2 và HTTP/3 có **cùng ngữ nghĩa validator**, chỉ khác cách truyền các fields và content; luôn tách **lỗi điều kiện** khỏi **lỗi transport/framing**.

### Tài liệu chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): validator fields, entity tags, strong/weak comparison, conditional request và thứ tự đánh giá precondition (§8.8, §13).
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, cache revalidation, `304` và kết hợp metadata với representation đã lưu.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): header fields, message body, Content-Length và framing.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): biểu diễn các HTTP fields qua HEADERS frames và streams.
